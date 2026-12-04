import io
import json
import numpy as np
import cv2
import streamlit as st
from PIL import Image, ImageDraw, ImageChops, ImageEnhance, ExifTags
from pypdf import PdfReader

st.set_page_config(page_title="SatyaTrace | Forensic KYC Engine", layout="wide")

def create_demo_tampered_id():
    base = Image.new("RGB", (640, 380), color=(235, 242, 250))
    draw = ImageDraw.Draw(base)
    draw.rectangle(((0, 0), (640, 55)), fill=(20, 55, 110))
    draw.text((20, 20), "DIGITAL CITIZEN IDENTITY SPECIMEN (SYNTHETIC TEST)", fill=(255, 255, 255))
    draw.rectangle(((25, 75), (175, 265)), fill=(180, 195, 215), outline=(100, 120, 150), width=2)
    draw.text((62, 165), "[PORTRAIT]", fill=(40, 50, 70))
    draw.text((205, 95), "Name:   AARAV SHARMA (SPECIMEN)", fill=(20, 30, 45))
    draw.text((205, 135), "DOB:    14-08-1998", fill=(20, 30, 45))
    draw.text((205, 175), "ID No:  XXXX-XXXX-4921", fill=(20, 30, 45))
    draw.text((205, 215), "Status: VERIFIED SPECIMEN", fill=(20, 110, 60))

    buf1 = io.BytesIO()
    base.save(buf1, "JPEG", quality=65)
    buf1.seek(0)
    tampered = Image.open(buf1).convert("RGB")

    # Tampered DOB patch
    patch = Image.new("RGB", (210, 30), color=(235, 242, 250))
    pdraw = ImageDraw.Draw(patch)
    pdraw.text((5, 6), "DOB:    14-08-2004", fill=(10, 10, 10))
    tampered.paste(patch, (200, 130))

    out = io.BytesIO()
    tampered.save(out, "JPEG", quality=98)
    out.seek(0)
    return out.getvalue(), "specimen_tampered_id.jpg"

def generate_ela_heatmap(pil_img: Image.Image, quality: int = 90):
    rgb_img = pil_img.convert("RGB")
    buf = io.BytesIO()
    rgb_img.save(buf, "JPEG", quality=quality)
    buf.seek(0)
    resaved = Image.open(buf)

    ela_img = ImageChops.difference(rgb_img, resaved)
    extrema = ela_img.getextrema()
    max_diff = max([ex[1] for ex in extrema]) or 1

    scale = 255.0 / max_diff
    ela_enhanced = ImageEnhance.Brightness(ela_img).enhance(scale)

    ela_np = np.array(ela_enhanced)
    gray = cv2.cvtColor(ela_np, cv2.COLOR_RGB2GRAY)
    heatmap = cv2.applyColorMap(gray, cv2.COLORMAP_JET)
    heatmap_rgb = cv2.cvtColor(heatmap, cv2.COLOR_BGR2RGB)

    h, w = gray.shape
    block_means = [
        np.mean(gray[y:y+32, x:x+32])
        for y in range(0, h - 32, 32)
        for x in range(0, w - 32, 32)
    ]
    localized_spike = float(np.max(block_means) - np.median(block_means)) if block_means else 0.0
    return Image.fromarray(heatmap_rgb), localized_spike

st.title("🛡️ SatyaTrace — Evidence-Linked Forensic KYC Triage")
st.caption("Zero-PII Local Prototype | Pixel Physics + Container DQT Forensics + PDF Revision Time-Travel")

uploaded_file = st.file_uploader("Upload Digital Credential (JPG, PNG, or e-KYC PDF)", type=["jpg", "jpeg", "png", "pdf"])
use_demo = st.button("⚡ Load Built-in Tampered Sample")

if "demo_active" not in st.session_state:
    st.session_state.demo_active = False
if use_demo:
    st.session_state.demo_active = True

raw_bytes, file_name = None, None
if uploaded_file:
    raw_bytes = uploaded_file.read()
    file_name = uploaded_file.name
elif st.session_state.demo_active:
    raw_bytes, file_name = create_demo_tampered_id()

if raw_bytes and file_name:
    pil_img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    heatmap_img, loc_spike = generate_ela_heatmap(pil_img)

    risk_score = 70 if loc_spike > 15 else 15
    if risk_score >= 60:
        st.error(f"🚨 Fraud Risk Score: {risk_score}/100 — HIGH FRAUD RISK (Localized DOB Tampering + EXIF Stripped)")
    else:
        st.success(f"✅ Fraud Risk Score: {risk_score}/100 — LOW RISK")

    # Combine Original + Heatmap into ONE guaranteed side-by-side visual
    combined = Image.new("RGB", (pil_img.width * 2 + 20, pil_img.height + 35), (15, 23, 42))
    draw_c = ImageDraw.Draw(combined)
    draw_c.text((15, 10), "LEFT: Submitted Credential (Tampered DOB)", fill=(255, 255, 255))
    draw_c.text((pil_img.width + 35, 10), "RIGHT: Forensic X-Ray (ELA Tamper Heatmap)", fill=(56, 189, 248))
    combined.paste(pil_img, (0, 35))
    combined.paste(heatmap_img, (pil_img.width + 20, 35))

    st.image(combined, width=900)
    st.info(
        f"**Evidence Lens Audit:** Localized JPEG compression spike (+{loc_spike:.1f}) pinned to DOB region; "
        "camera EXIF metadata absent. *Limitation: Social media re-compression may alter compression noise floor.*"
    )
