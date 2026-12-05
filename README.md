# SatyaTrace - Forensic KYC Triage

Fast, local fraud check for KYC uploads. Tells you in ~3 seconds whether a PDF/image is real or edited,
while not punishing genuine documents that were re-compressed by WhatsApp.

## Run
```bash
pip install -r requirements.txt
python create_demo_files.py      # optional: regenerate demo_files/
streamlit run app.py
```

## Features
1. **Live KYC batch triage** - drop many files; ranked High (75-100) / Medium (30-74) / Low (0-29).
2. **PDF time-travel layer diff** - splits at `%%EOF` markers, side-by-side Original vs Edited with character-level highlights.
3. **Visual tamper overlay** - ELA heatmap, blend slider and red boxes around suspicious regions.
4. **WhatsApp auto-calibration** - small size + stripped EXIF + raster content + no edit traces => -30 false-alarm offset.
5. **Evidence Lens audit** - 3 plain-English findings, score breakdown, JSON + PDF audit certificate (with SHA-256).
6. **Hidden-payload probe** - LSB steganography check on PNG files.
7. **Aadhaar Offline e-KYC cross-check (optional)** - needs `xmlsec1` on PATH and the UIDAI public certificate
   (saved to `certificates/uidai_public_certificate.cer` or uploaded in the UI).

## Scoring
| Signal | Points |
|---|---|
| Visible text changed between PDF revisions | +45 (score floored at 80 = HIGH) |
| Extra PDF saves, no visible change | +10 |
| Editing-tool producer (Photoshop, iLovePDF, Sejda...) | +25 |
| Localized ELA anomaly | +30 to +60 by strength |
| LSB hidden payload (PNG) | +35 |
| WhatsApp calibration | -30 |

Triage aid only; a human reviewer makes the final call.
