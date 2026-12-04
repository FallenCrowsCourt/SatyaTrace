import io
import fitz  # PyMuPDF
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

# === FILL YOUR REAL DETAILS HERE ===
TEAM_LEADER = "Your Full Name"
TEAM_MEMBERS = "Member 2, Member 3, Member 4"
COLLEGE_NAME = "Your College Name"
# ===================================

doc = fitz.open("template.pdf")
prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
blank_layout = prs.slide_layouts[6]

WHITE = RGBColor(255, 255, 255)
CYAN = RGBColor(56, 189, 248)
LIGHT_GRAY = RGBColor(226, 232, 240)
CARD_BG = RGBColor(10, 25, 50)
NAVY_CLEAN = (13, 27, 54)

def get_clean_bg_stream(page_idx):
    """Renders the exact PDF page background and masks out the old template text center area."""
    page = doc[page_idx]
    pix = page.get_pixmap(dpi=150)
    img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
    w, h = img.size
    draw = ImageDraw.Draw(img)
    # Cleanly mask out the central text zone while keeping the outer circuit waves intact
    if page_idx == 4:  # Slide 5: keep 'THANK YOU', only clear bottom footer area
        draw.rectangle(((int(w * 0.12), int(h * 0.65)), (int(w * 0.88), int(h * 0.95))), fill=NAVY_CLEAN)
    else:
        draw.rectangle(((int(w * 0.08), int(h * 0.08)), (int(w * 0.92), int(h * 0.92))), fill=NAVY_CLEAN)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf

def add_bg(slide, page_idx):
    bg_stream = get_clean_bg_stream(page_idx)
    slide.shapes.add_picture(bg_stream, Inches(0), Inches(0), width=Inches(13.333), height=Inches(7.5))

def add_title(slide, text, top=0.45, size=36):
    box = slide.shapes.add_textbox(Inches(0.8), Inches(top), Inches(11.7), Inches(0.8))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(size)
    p.font.bold = True
    p.font.color.rgb = WHITE
    p.alignment = PP_ALIGN.CENTER

def add_bullets(slide, items, left=1.15, top=1.55, width=11.0, height=5.4, size=15):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    for i, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(13)
        r1 = p.add_run()
        r1.text = f"• {lead}: " if lead else "• "
        r1.font.size = Pt(size)
        r1.font.bold = True
        r1.font.color.rgb = CYAN
        r2 = p.add_run()
        r2.text = body
        r2.font.size = Pt(size)
        r2.font.color.rgb = WHITE

# --- SLIDE 1: PRESENTATION ---
s1 = prs.slides.add_slide(blank_layout)
add_bg(s1, 0)
add_title(s1, "SATYATRACE", top=1.7, size=56)

sub = s1.shapes.add_textbox(Inches(1.2), Inches(2.8), Inches(10.9), Inches(0.7))
p_sub = sub.text_frame.paragraphs[0]
p_sub.text = "Evidence-Linked Forensic Verification & Document Time-Travel for Digital KYC"
p_sub.font.size = Pt(21)
p_sub.font.color.rgb = CYAN
p_sub.alignment = PP_ALIGN.CENTER

info = s1.shapes.add_textbox(Inches(1.4), Inches(4.0), Inches(10.5), Inches(2.0))
tf_info = info.text_frame
tf_info.word_wrap = True
for idx, (k, v) in enumerate([
    ("Team Leader: ", f"{TEAM_LEADER}  |  Members: {TEAM_MEMBERS}"),
    ("Selected Problem Statement: ", "PS-06 — Automated Forensic Verification Prototype to Detect Visual & Metadata Synthetic Alterations in Digital KYC Credentials")
]):
    p = tf_info.paragraphs[0] if idx == 0 else tf_info.add_paragraph()
    p.space_after = Pt(12)
    r1 = p.add_run()
    r1.text = k
    r1.font.bold = True
    r1.font.size = Pt(17)
    r1.font.color.rgb = CYAN
    r2 = p.add_run()
    r2.text = v
    r2.font.size = Pt(17)
    r2.font.color.rgb = WHITE

# --- SLIDE 2: PROPOSED SOLUTION ---
s2 = prs.slides.add_slide(blank_layout)
add_bg(s2, 1)
add_title(s2, "Proposed Solution")
add_bullets(s2, [
    ("Solution Abstract", "Offline-first forensic KYC triage web app that screens digital credentials (images & e-KYC PDFs) across pixel physics, metadata, and revision layers to generate an interpretable fraud risk report."),
    ("How It Addresses PS-06", "Detects AI-generated deepfake faces, spliced photos, and tampered PDF/EXIF metadata without relying on static ID templates or black-box probability guesses."),
    ("Evidence Lens (USP)", "Links every risk indicator directly to highlighted document regions, detection methods, and explicit confidence boundaries instead of a vague percentage."),
    ("PDF Time-Travel Diffing", "Parses incremental %%EOF binary save blocks in e-KYC PDFs to uncover post-creation edits and reconstruct original pre-tampered text."),
    ("Practical & Team Readiness", "Runs 100% locally in <3 seconds/document with zero GPU training or external cloud APIs (zero citizen PII leakage). Working PoC validated; 4-member team ready for 12-hour delivery.")
], size=15)

# --- SLIDE 3: KEY FEATURES & TECHNOLOGIES ---
s3 = prs.slides.add_slide(blank_layout)
add_bg(s3, 2)
add_title(s3, "Key Features & Technologies")

add_bullets(s3, [
    ("Visual & Pixel Forensics", "Localized ELA heatmaps + 2D FFT expose splices, pasted faces, and screen-photo spoofs."),
    ("Metadata & DQT Fingerprinting", "EXIF/XMP & JPEG quantization tables catch Photoshop/Canva/AI exports even when EXIF is stripped."),
    ("PDF Revision Time-Travel", "Diffs incremental %%EOF layers to show original vs. edited text fields."),
    ("OCR & Audit Dossier", "Sub-pixel font alignment & DOB-age consistency checks; exports 0–100 JSON/PDF audit report.")
], left=1.15, top=1.55, width=5.4, height=5.3, size=14)

add_bullets(s3, [
    ("Technologies Used", "Python 3.11, OpenCV, NumPy (FFT), Pillow (EXIF/DQT), pypdf, EasyOCR, Streamlit / React + FastAPI, ReportLab."),
    ("Benchmarks (Disclosed)", "SIDTD, FantasyID, MIDV-500, Shufti Pro specimen docs (zero-PII calibration)."),
    ("Advantages", "Zero-shot, template-free detection (works on unseen GenAI); local execution supports RBI/DPDP audits."),
    ("Limitations & Mitigations", "Social re-compression (WhatsApp) overwrites DQT—system auto-downgrades metadata weight and prioritizes ELA/OCR. Flags anomalies for human triage, not legal proof.")
], left=6.8, top=1.55, width=5.4, height=5.3, size=14)

# --- SLIDE 4: WORKING MECHANISM & SYSTEM FLOW ---
s4 = prs.slides.add_slide(blank_layout)
add_bg(s4, 3)
add_title(s4, "Working Mechanism & System Flow")

add_bullets(s4, [
    ("1. Zero-PII Ingestion", "Accepts JPG, PNG, and PDF credentials in memory without persistent storage and routes by container."),
    ("2. Parallel Forensic Engine", "Track A: PDF %%EOF layer diff  |  Track B: EXIF & JPEG DQT tables  |  Track C: Localized ELA heatmap, 2D FFT & EasyOCR baseline check."),
    ("3. Evidence Correlator & Output", "Adapts weights for re-compression edge cases and outputs a 0–100 Risk Tier, visual tamper overlay, pre-edit PDF text diff, and downloadable Audit Report.")
], left=1.15, top=1.4, width=11.0, height=2.3, size=14)

steps = [
    ("1. Ingestion", "JPG / PNG / PDF\nIn-Memory Zero-PII"),
    ("2. Parallel Checks", "ELA + FFT | EXIF/DQT\nPDF %%EOF | OCR"),
    ("3. Correlator", "Weighted Risk Scoring\n& Re-compression Adapt"),
    ("4. Triage Report", "0–100 Risk Score\nHeatmap & Audit JSON/PDF")
]
for idx, (st_title, st_desc) in enumerate(steps):
    x = 1.2 + idx * 2.8
    shape = s4.shapes.add_shape(1, Inches(x), Inches(4.3), Inches(2.55), Inches(2.05))
    shape.fill.solid()
    shape.fill.fore_color.rgb = CARD_BG
    shape.line.color.rgb = CYAN
    tf = shape.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = st_title
    p1.font.bold = True
    p1.font.size = Pt(15)
    p1.font.color.rgb = CYAN
    p1.alignment = PP_ALIGN.CENTER
    p2 = tf.add_paragraph()
    p2.space_before = Pt(8)
    p2.text = st_desc
    p2.font.size = Pt(12)
    p2.font.color.rgb = WHITE
    p2.alignment = PP_ALIGN.CENTER

# --- SLIDE 5: THANK YOU ---
s5 = prs.slides.add_slide(blank_layout)
add_bg(s5, 4)

foot = s5.shapes.add_textbox(Inches(1.4), Inches(5.0), Inches(10.5), Inches(1.8))
tf_f = foot.text_frame
tf_f.word_wrap = True
p_f1 = tf_f.paragraphs[0]
p_f1.text = f"SATYATRACE — PS-06 Forensic KYC Verification Prototype  |  Team Leader: {TEAM_LEADER} ({COLLEGE_NAME})"
p_f1.font.bold = True
p_f1.font.size = Pt(15)
p_f1.font.color.rgb = CYAN
p_f1.alignment = PP_ALIGN.CENTER

p_f2 = tf_f.add_paragraph()
p_f2.space_before = Pt(10)
p_f2.text = "Disclosure & Credits: Built with open-source libraries (Python, OpenCV, Pillow, NumPy, pypdf, EasyOCR, Streamlit) & public zero-PII benchmarks (SIDTD, FantasyID, MIDV-500, Shufti Pro Specimens)."
p_f2.font.size = Pt(12)
p_f2.font.color.rgb = LIGHT_GRAY
p_f2.alignment = PP_ALIGN.CENTER

prs.save("SatyaTrace_PS06_OfficialTheme.pptx")
print("Saved SatyaTrace_PS06_OfficialTheme.pptx with the exact circuit-wave template background!")
