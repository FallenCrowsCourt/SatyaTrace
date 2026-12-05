"""Generates synthetic KYC demo files (all fake data) into demo_files/."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path

import numpy as np
import pymupdf as fitz
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "demo_files"
OUT.mkdir(exist_ok=True)


def font(size, bold=False):
    for c in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"]:
        try:
            return ImageFont.truetype(c, size)
        except OSError:
            pass
    return ImageFont.load_default()


def id_card(dob="14-08-1993", size=(1280, 904)):
    im = Image.new("RGB", size, "#e8eef7"); d = ImageDraw.Draw(im)
    d.rounded_rectangle((35, 35, size[0]-35, size[1]-35), radius=28, fill="#ffffff", outline="#24466b", width=5)
    d.rectangle((40, 40, size[0]-40, 180), fill="#173b68")
    d.text((85, 78), "REPUBLIC OF INDIA - DEMO IDENTITY CARD", font=font(38, True), fill="white")
    d.text((85, 220), "SYNTHETIC SPECIMEN - NOT A REAL ID", font=font(24, True), fill="#b42318")
    d.rounded_rectangle((90, 300, 380, 690), radius=18, fill="#dbeafe", outline="#64748b", width=3)
    d.ellipse((185, 365, 285, 465), fill="#9ca3af"); d.rounded_rectangle((145, 485, 330, 650), radius=70, fill="#9ca3af")
    d.text((450, 330), "Name: Rohan Sharma", font=font(34, True), fill="#172554")
    d.text((450, 430), f"DOB: {dob}", font=font(34, True), fill="#172554")
    d.text((450, 530), "ID: IND-8849-2019", font=font(34, True), fill="#172554")
    d.text((90, size[1]-105), "DEMO DATA ONLY  |  SATYATRACE FORENSIC TEST", font=font(22, True), fill="#475569")
    return im


def bank_statement(balance="24,500"):
    W, H = 1400, 1000
    im = Image.new("RGB", (W, H), "#f6f7f9"); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 130), fill="#173b68")
    d.text((60, 42), "SAMPLE BANK - ACCOUNT STATEMENT", font=font(40, True), fill="white")
    d.text((60, 180), "Account Holder: Rohan Sharma     A/C: XXXX-XXXX-9921", font=font(28), fill="#1f2937")
    d.text((60, 235), "Statement Period: 01-11-2026 to 30-11-2026", font=font(26), fill="#1f2937")
    rows = [("02-11-2026", "Salary Credit", "-", "85,000"), ("08-11-2026", "Utility Payment", "4,500", "-"),
            ("12-11-2026", "UPI Transfer - Rent", "18,000", "-"), ("18-11-2026", "Online Transfer", "12,000", "-"),
            ("25-11-2026", "Grocery - POS", "3,200", "-")]
    y = 330
    for r in rows:
        for x, t in zip((60, 260, 800, 1060), r):
            d.text((x, y), t, font=font(26), fill="#334155")
        y += 70
    d.line((60, y + 10, 1340, y + 10), fill="#64748b", width=3)
    d.text((60, y + 50), f"Closing Balance:   INR {balance}", font=font(32, True), fill="#0f172a")
    return im


def jpeg(im, q, size_cap=None):
    b = BytesIO(); im.save(b, "JPEG", quality=q, exif=b""); return Image.open(BytesIO(b.getvalue())).convert("RGB")


def make_whatsapp_id():
    jpeg(id_card(), 75).save(OUT / "2_clean_whatsapp_id.jpg", quality=75)


def make_spliced_statement():
    """Genuine statement (compressed once at q60), then the balance line is re-typed on a
    fresh, never-compressed patch with sensor-like noise and saved at high quality - a classic paste."""
    base = jpeg(bank_statement("24,500"), 60)
    fresh = bank_statement("24,50,000")  # clean render => no prior JPEG history
    box = (40, 735, 1000, 830)
    patch = fresh.crop(box)
    arr = np.asarray(patch).astype(np.float32)
    arr += np.random.default_rng(7).normal(0, 9, arr.shape)  # pasted patch carries fine grain
    patch = Image.fromarray(np.clip(arr, 0, 255).astype("uint8"))
    base.paste(patch, box[:2])
    base.save(OUT / "3_altered_bank_statement.jpg", quality=95)


def make_stego():
    arr = np.asarray(id_card("14-08-1993", (1200, 760)), dtype=np.uint8)
    rng = np.random.default_rng(2026)
    arr = (arr & 0xFE) | rng.integers(0, 2, size=arr.shape, dtype=np.uint8)
    Image.fromarray(arr).save(OUT / "4_stego_hidden_payload.png")


def make_clean_png():
    id_card("14-08-1993", (1200, 760)).save(OUT / "5_clean_scan.png")


def _text_id_pdf(path):
    doc = fitz.open(); pg = doc.new_page(width=612, height=792)
    pg.draw_rect(fitz.Rect(35, 55, 577, 735), color=(.14, .27, .42), width=2, fill=(.94, .96, .98))
    pg.draw_rect(fitz.Rect(35, 55, 577, 170), color=(.09, .23, .4), fill=(.09, .23, .4))
    pg.insert_text((65, 105), "REPUBLIC OF INDIA - DEMO IDENTITY CARD", fontsize=19, fontname="helv", color=(1, 1, 1))
    pg.insert_text((65, 220), "SYNTHETIC SPECIMEN - NOT A REAL ID", fontsize=13, fontname="helv", color=(.7, .1, .1))
    pg.draw_rect(fitz.Rect(65, 270, 190, 445), color=(.4, .5, .6), fill=(.82, .87, .93))
    pg.insert_text((225, 300), "Name: Rohan Sharma", fontsize=17, fontname="helv", color=(.08, .14, .28))
    pg.insert_text((225, 365), "DOB: 14-08-1993", fontsize=17, fontname="helv", color=(.08, .14, .28))
    pg.insert_text((225, 430), "ID: IND-8849-2019", fontsize=17, fontname="helv", color=(.08, .14, .28))
    pg.insert_text((65, 690), "DEMO DATA ONLY | SATYATRACE FORENSIC TEST", fontsize=11, fontname="helv", color=(.25, .32, .4))
    doc.set_metadata({"producer": "SatyaTrace Demo Generator", "creator": "SatyaTrace Demo Generator", "title": path.stem})
    doc.save(path); doc.close()


def make_tampered_pdf():
    path = OUT / "1_tampered_dob_id.pdf"
    _text_id_pdf(path)
    doc = fitz.open(path); pg = doc[0]
    pg.add_redact_annot(fitz.Rect(220, 340, 430, 390), fill=(.94, .96, .98)); pg.apply_redactions()
    pg.insert_text((225, 365), "DOB: 14-08-2004", fontsize=17, fontname="helv", color=(.08, .14, .28))
    doc.saveIncr(); doc.close()
    assert path.read_bytes().count(b"%%EOF") == 2


def make_clean_pdf():
    path = OUT / "6_clean_digital_id.pdf"; _text_id_pdf(path)


def make_batch_whatsapp_pdf():
    im = jpeg(id_card(), 75); b = BytesIO(); im.save(b, "JPEG", quality=75, exif=b"")
    doc = fitz.open(); pg = doc.new_page(width=612, height=612 * im.height / im.width)
    pg.insert_image(pg.rect, stream=b.getvalue())
    doc.set_metadata({"producer": "WhatsApp", "creator": "WhatsApp"}); doc.save(OUT / "7_whatsapp_forwarded_id.pdf"); doc.close()


if __name__ == "__main__":
    for old in OUT.glob("*"):
        old.unlink()
    make_tampered_pdf(); make_whatsapp_id(); make_spliced_statement(); make_stego()
    make_clean_png(); make_clean_pdf(); make_batch_whatsapp_pdf()
    print("Generated:", ", ".join(sorted(p.name for p in OUT.iterdir())))
