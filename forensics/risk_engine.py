"""Deterministic scoring, WhatsApp auto-calibration, Evidence Lens bullets and audit exports."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from io import BytesIO

import pymupdf as fitz
from fpdf import FPDF
from PIL import Image

HIGH_MIN, MED_MIN = 75, 30
WHATSAPP_OFFSET = 30
STEGO_POINTS = 35

DOC_KEYWORDS = [
    ("Bank Statement", ["statement", "account holder", "closing balance", "opening balance", "a/c", "debit", "credit"]),
    ("Salary Slip", ["salary", "payslip", "pay slip", "net pay", "gross", "earnings", "deductions"]),
    ("Identity Card", ["identity", "dob", "date of birth", "aadhaar", "passport", "pan", "id:", "id number", "licence", "license"]),
    ("Address Proof", ["utility", "electricity", "address proof", "bill"]),
]


def guess_doc_type(filename: str, text: str = "") -> str:
    hay = f"{filename} {text}".lower()
    best, best_hits = "KYC Document", 0
    for label, words in DOC_KEYWORDS:
        hits = sum(w in hay for w in words)
        if hits > best_hits:
            best, best_hits = label, hits
    return best


def tier_for(score: int) -> str:
    return "HIGH" if score >= HIGH_MIN else ("MEDIUM" if score >= MED_MIN else "LOW")


def _has_exif(file_bytes: bytes, filename: str) -> bool:
    try:
        if filename.lower().endswith(".pdf"):
            with fitz.open(stream=file_bytes, filetype="pdf") as doc:
                for page in doc:
                    for info in page.get_images(full=True):
                        with Image.open(BytesIO(doc.extract_image(info[0])["image"])) as im:
                            if im.getexif():
                                return True
            return False
        with Image.open(BytesIO(file_bytes)) as im:
            return bool(im.getexif())
    except Exception:
        return False


def _ascii(v: object) -> str:
    return str(v).encode("ascii", "replace").decode("ascii")


def calculate_risk(file_bytes: bytes, filename: str, diff: dict, ela: dict) -> dict:
    stego = ela["stego"]
    exif_stripped = not _has_exif(file_bytes, filename)
    small = max(ela["img_width"], ela["img_height"]) <= 1600
    raster = diff.get("has_raster", True)  # text-only PDFs are not messaging-app re-compressions
    clean_signals = not diff["has_incremental_edits"] and not ela["localized_tamper"] and not stego["stego_detected"]
    whatsapp = bool(small and exif_stripped and raster and clean_signals)

    factors = [
        {"name": "Hidden PDF edit history", "points": diff["revision_score"], "hit": diff["revision_score"] > 0},
        {"name": "Editing-tool signature", "points": diff["producer_score"], "hit": diff["producer_score"] > 0},
        {"name": "Pixel tamper (ELA)", "points": ela["ela_score"], "hit": ela["localized_tamper"]},
        {"name": "Hidden payload (LSB)", "points": STEGO_POINTS if stego["stego_detected"] else 0, "hit": stego["stego_detected"]},
        {"name": "WhatsApp calibration", "points": -WHATSAPP_OFFSET if whatsapp else 0, "hit": whatsapp},
    ]
    raw = sum(f["points"] for f in factors)
    # A visible-text change hidden in an earlier PDF revision is near-conclusive on its own.
    if diff["has_incremental_edits"] and raw < HIGH_MIN + 5:
        factors.append({"name": "Critical finding: text changed after issuance", "points": HIGH_MIN + 5 - raw, "hit": True})
        raw = HIGH_MIN + 5
    score = int(min(100, max(3, raw)))
    tier = tier_for(score)

    # ---- Evidence Lens: exactly three plain-English findings ----
    if diff["has_incremental_edits"]:
        e1 = ("alert", "Hidden edit history found",
              f"This PDF was saved {diff['revision_count']} times and the visible text changed after the first save "
              f"(tool: {diff['producer_name']}). Compare the two versions in the diff panel.")
    elif diff["suspicious_producer"]:
        e1 = ("warn", "Editing software detected",
              f"The file was last processed by '{diff['producer_name']}', a tool commonly used to alter documents.")
    elif diff["is_pdf"] and diff["revision_count"] > 1:
        e1 = ("warn", "Extra saves, no visible change",
              f"{diff['revision_count']} saved revisions exist, but the visible text is the same in all of them.")
    elif diff["is_pdf"]:
        e1 = ("ok", "PDF history is clean",
              f"One revision only, created by {diff['producer_name']}. Nothing was changed after creation.")
    else:
        e1 = ("info", "Image file - no PDF history",
              "Image uploads carry no hidden revision history, so the decision rests on pixel analysis below.")

    if stego["stego_detected"]:
        e2 = ("alert", "Hidden data inside the image",
              f"The lowest colour bits of this PNG look random (LSB ones ratio {stego['lsb_ones_ratio']:.1%}), "
              "a typical sign that a secret payload was embedded.")
    elif ela["localized_tamper"]:
        e2 = ("alert", "Pasted or edited region found",
              f"One area of the page compresses {ela['spike_ratio']}x differently from the rest, "
              "which usually means text or a photo was pasted in. It is boxed in red on the overlay.")
    elif not ela["ela_reliable"]:
        e2 = ("info", "Pixel check not applicable to PNG",
              "PNG files are lossless, so compression-error analysis cannot reveal pasted regions. "
              "The hidden-data (LSB) probe ran instead and found nothing unusual.")
    else:
        e2 = ("ok", "Pixels look uniform",
              "No area of the page stands out in the compression heatmap, so no localized paste or splice was found.")

    if whatsapp:
        e3 = ("ok", "WhatsApp-style compression recognised",
              f"Small image size, stripped EXIF and no edit traces match a normal WhatsApp share, "
              f"so {WHATSAPP_OFFSET} points of false-alarm risk were removed.")
    elif tier == "HIGH":
        e3 = ("alert", "Recommend manual review / reject",
              "Strong tamper signals are present and none of them can be explained by normal messaging-app compression.")
    elif tier == "MEDIUM":
        e3 = ("warn", "Needs a human look",
              "Some signals are suspicious but not conclusive. Check the highlighted evidence before deciding.")
    else:
        e3 = ("ok", "No calibration needed",
              "The file is low risk on its own merits; no WhatsApp offset was applied.")
    bullets = [e1, e2, e3]

    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sha = hashlib.sha256(file_bytes).hexdigest()
    report = {
        "system": "SatyaTrace Forensic KYC Triage", "timestamp_utc": ts, "filename": filename, "sha256": sha,
        "risk_score": score, "risk_tier": tier, "whatsapp_auto_calibrated": whatsapp,
        "pdf_revisions": diff["revision_count"], "producer": diff["producer_name"],
        "localized_pixel_tamper": ela["localized_tamper"], "steganography_detected": stego["stego_detected"],
        "score_breakdown": [{"factor": f["name"], "points": f["points"]} for f in factors],
        "evidence_lens": [{"status": s, "title": t, "detail": d} for s, t, d in bullets],
        "disclaimer": "Triage aid, not a legal determination of authenticity. Human review required.",
    }
    audit_json = json.dumps(report, indent=2, ensure_ascii=True).encode("utf-8")
    audit_pdf = _build_pdf(report, factors, bullets, score, tier)

    return {
        "risk_score": score, "risk_tier": tier, "whatsapp_calibrated": whatsapp, "factors": factors,
        "evidence": bullets, "sha256": sha, "audit_json_bytes": audit_json, "audit_pdf_bytes": audit_pdf,
    }


def _build_pdf(report: dict, factors: list, bullets: list, score: int, tier: str) -> bytes:
    colors = {"HIGH": (220, 38, 38), "MEDIUM": (217, 119, 6), "LOW": (5, 150, 105)}
    status_col = {"alert": (220, 38, 38), "warn": (217, 119, 6), "ok": (5, 150, 105), "info": (71, 85, 105)}
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    w = pdf.w - pdf.l_margin - pdf.r_margin

    pdf.set_fill_color(11, 17, 32)
    pdf.rect(0, 0, 210, 32, style="F")
    pdf.set_xy(pdf.l_margin, 8)
    pdf.set_text_color(103, 232, 249)
    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(0, 9, "SATYATRACE", ln=True)
    pdf.set_text_color(203, 213, 225)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, "Forensic KYC Audit Certificate", ln=True)
    pdf.set_y(40)

    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Document", ln=True)
    pdf.set_font("Helvetica", "", 9)
    for k, v in [("File", report["filename"]), ("SHA-256", report["sha256"]),
                 ("Analysed (UTC)", report["timestamp_utc"]), ("PDF revisions", report["pdf_revisions"]),
                 ("Producer", report["producer"]),
                 ("WhatsApp auto-calibrated", "Yes" if report["whatsapp_auto_calibrated"] else "No")]:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(w, 5.5, _ascii(f"{k}: {v}"))
    pdf.ln(4)

    r, g, b = colors[tier]
    pdf.set_fill_color(r, g, b)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(w, 13, f"  {tier} RISK   {score}/100", ln=True, fill=True)
    pdf.ln(5)

    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Score breakdown", ln=True)
    pdf.set_font("Helvetica", "", 9)
    for f in factors:
        pdf.set_x(pdf.l_margin)
        pts = f"{f['points']:+d}" if f["points"] else "0"
        pdf.cell(w - 25, 5.5, _ascii(f["name"]), border="B")
        pdf.cell(25, 5.5, pts, border="B", ln=True, align="R")
    pdf.ln(5)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Evidence Lens - why this score", ln=True)
    for i, (status, title, detail) in enumerate(bullets, 1):
        cr, cg, cb = status_col[status]
        pdf.set_text_color(cr, cg, cb)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(w, 6, _ascii(f"{i}. {title}"))
        pdf.set_text_color(51, 65, 85)
        pdf.set_font("Helvetica", "", 9)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(w, 5, _ascii(detail))
        pdf.ln(2)

    pdf.ln(3)
    pdf.set_text_color(100, 116, 139)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(w, 4.5, _ascii(report["disclaimer"]))
    return bytes(pdf.output())
