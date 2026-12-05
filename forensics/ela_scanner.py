"""Pixel-level forensics: Error Level Analysis (ELA), tamper boxes and an LSB steganography probe."""
from __future__ import annotations

from io import BytesIO

import cv2
import numpy as np
import pymupdf as fitz
from PIL import Image

GRID = 8  # spatial grid used to look for localized ELA spikes


def load_rgb(file_bytes: bytes, filename: str) -> Image.Image:
    """Render page 1 of a PDF (150 DPI) or open an image as RGB."""
    if filename.lower().endswith(".pdf"):
        with fitz.open(stream=file_bytes, filetype="pdf") as doc:
            if len(doc) == 0:
                raise ValueError("The PDF contains no pages.")
            pix = doc[0].get_pixmap(matrix=fitz.Matrix(150 / 72, 150 / 72), alpha=False)
            return Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    with Image.open(BytesIO(file_bytes)) as image:
        return image.convert("RGB")


def detect_steganography(img: Image.Image) -> dict:
    """LSB bit-plane probe. Only meaningful for lossless sources (PNG); JPEG
    decoding makes the LSB plane look random for every photo, so we skip it there."""
    arr = np.asarray(img.convert("RGB"), dtype=np.uint8)
    lsb = arr & 1
    ones = float(lsb.mean())
    transitions = float(np.mean(lsb[:, :-1, :] != lsb[:, 1:, :]))
    detected = abs(0.5 - ones) < 0.012 and 0.485 <= transitions <= 0.515
    return {
        "checked": True,
        "stego_detected": bool(detected),
        "lsb_ones_ratio": round(ones, 4),
        "lsb_transition_rate": round(transitions, 4),
    }


def _tamper_boxes(block_means: np.ndarray, thresh: float, shape: tuple[int, int]) -> list[tuple[int, int, int, int]]:
    """Merge hot grid cells into at most 3 bounding boxes (x0, y0, x1, y1) in pixels."""
    h, w = shape
    hot = (block_means >= thresh).astype(np.uint8)
    if not hot.any():
        return []
    big = cv2.resize(hot, (w, h), interpolation=cv2.INTER_NEAREST)
    contours, _ = cv2.findContours(big, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:3]:
        x, y, bw, bh = cv2.boundingRect(c)
        boxes.append((x, y, x + bw, y + bh))
    return boxes


def generate_ela(file_bytes: bytes, filename: str) -> dict:
    original = load_rgb(file_bytes, filename)
    is_png = filename.lower().endswith(".png")

    buf = BytesIO()
    original.save(buf, format="JPEG", quality=90)
    buf.seek(0)
    with Image.open(buf) as comp:
        recompressed = comp.convert("RGB")

    a = np.asarray(original, dtype=np.uint8)
    b = np.asarray(recompressed, dtype=np.uint8)
    gray = cv2.cvtColor(cv2.absdiff(a, b), cv2.COLOR_RGB2GRAY)

    # Dynamic amplification so one bright pixel cannot wash out the whole map.
    p99 = float(np.percentile(gray, 99))
    scale = min(12.0, max(4.0, 132.0 / max(p99, 1.0)))
    amplified = np.clip(gray.astype(np.float32) * scale, 0, 255).astype(np.uint8)
    heat = cv2.cvtColor(cv2.applyColorMap(amplified, cv2.COLORMAP_JET), cv2.COLOR_BGR2RGB)
    ela_heatmap = Image.fromarray(heat)

    height, width = amplified.shape
    means = np.zeros((GRID, GRID), dtype=np.float32)
    for r in range(GRID):
        y0, y1 = round(r * height / GRID), round((r + 1) * height / GRID)
        for c in range(GRID):
            x0, x1 = round(c * width / GRID), round((c + 1) * width / GRID)
            blk = amplified[y0:y1, x0:x1]
            means[r, c] = float(blk.mean()) if blk.size else 0.0
    max_block = float(means.max())
    median_block = float(np.median(means))
    spike_ratio = max_block / max(median_block, 0.5)

    # ELA measures JPEG re-compression error, so it is meaningless on lossless PNGs
    # (flat renders/screenshots light up at every edge). PNGs rely on the LSB probe instead.
    ela_reliable = not is_png
    localized = ela_reliable and spike_ratio > 2.8 and max_block > 18
    if localized:
        ela_score = int(np.clip(30 + (spike_ratio - 2.8) * 3 + (max_block - 18) * 0.2, 30, 60))
    else:
        ela_score = int(np.clip(2 + max_block * 0.1, 2, 10))

    boxes = _tamper_boxes(means, max(18.0, median_block * 2.8), (height, width)) if localized else []

    # Overlay image: original with red boxes around flagged regions.
    boxed = np.asarray(original).copy()
    for (x0, y0, x1, y1) in boxes:
        cv2.rectangle(boxed, (x0, y0), (x1, y1), (239, 68, 68), max(3, width // 300))
    overlay = Image.fromarray(boxed)

    # Steganography is only checked on lossless images.
    stego = detect_steganography(original) if is_png else {
        "checked": False, "stego_detected": False, "lsb_ones_ratio": None, "lsb_transition_rate": None,
    }

    return {
        "original_img": original,
        "ela_heatmap": ela_heatmap,
        "overlay_img": overlay,
        "boxes": boxes,
        "ela_score": int(ela_score),
        "ela_reliable": bool(ela_reliable),
        "localized_tamper": bool(localized),
        "spike_ratio": round(spike_ratio, 2),
        "max_block": round(max_block, 1),
        "img_width": int(width),
        "img_height": int(height),
        "stego": stego,
    }
