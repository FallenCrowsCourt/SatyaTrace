# 🛡️ SatyaTrace
### Forensic KYC Document Triage & PDF Time-Travel Engine

> **"Catch hidden PDF edits and pixel tampering in under 3 seconds—without falsely rejecting real customers who send documents over WhatsApp."**

---

## 🚨 The Problem
Financial institutions, NBFCs, and digital lenders face a two-sided KYC crisis:
1. **Silent Document Forgery:** Fraudsters edit birthdates, names, and closing balances inside PDFs in seconds. Because the rendered document still *looks* clean, standard OCR and human reviewers pass it.
2. **The WhatsApp False-Positive Trap:** In markets like India, over 80% of customers share Aadhaar cards, PANs, and bank statements via **WhatsApp**. WhatsApp strips EXIF metadata and applies heavy JPEG compression—causing rigid legacy fraud detectors to falsely reject **30–40% of legitimate customers**.

---

## 💡 The Solution
**SatyaTrace** is a 100% offline, deterministic forensic triage engine that inspects the **raw internal structure and pixel compression matrix** of KYC documents before OCR or manual review ever happens.

### Key Capabilities
* **⚡ Live KYC Batch Triage Queue:** Drag and drop dozens of PDFs or images simultaneously. SatyaTrace processes and ranks every file from `0–100` (`HIGH RISK`, `MEDIUM RISK`, `LOW RISK`) in under 3 seconds per document.
* **⏳ PDF Time-Travel Layer Diff:** Every incremental edit saved to a PDF leaves behind historical `%%EOF` revision markers. SatyaTrace splits the raw byte-stream into revisions and displays a side-by-side **Before vs. After** diff exposing tampered fields (e.g., `DOB: 1993 → 2004`).
* **🔬 Visual Tamper Overlay (ELA Heatmap):** Even if a fraudster flattens a PDF or pastes a fake number onto a scanned image, pixel-level **Error Level Analysis (ELA)** and 8x8 spatial variance detection highlight the exact manipulated region.
* **📱 WhatsApp Auto-Calibration:** Recognizes uniform mobile re-encoding and stripped EXIF signatures when no localized tampering exists—suppressing false positives so innocent users aren't blocked.
* **📋 Evidence Lens & Regulator-Ready Exports:** Translates technical byte and pixel anomalies into 3 plain-English compliance bullets with one-click **JSON** and **PDF Audit Certificate** downloads.

---

## 🛠️ Tech Stack
SatyaTrace runs 100% locally on CPU with zero external LLM API calls—ensuring **sub-second latency** and strict **data privacy / RBI localization compliance**.

| Layer | Technologies | Purpose |
| :--- | :--- | :--- |
| **Frontend Dashboard** | `Python 3.10+`, `Streamlit`, `Pandas` | Dark-mode forensic triage queue & side-by-side inspector |
| **PDF Byte Forensics** | `PyMuPDF (fitz)`, `pypdf`, `difflib` | Incremental `%%EOF` revision extraction & metadata producer checks |
| **Pixel Forensics** | `OpenCV (cv2)`, `Pillow (PIL)`, `NumPy` | Error Level Analysis (ELA) heatmaps & 8x8 spatial spike detection |
| **Compliance Reporting** | `fpdf2`, `json` | Automated plain-English Evidence Lens & downloadable PDF/JSON certificates |

---

## 📂 Project Architecture

```text
satyatrace/
├── app.py                      # Main Streamlit dark-mode dashboard & session cache
├── create_demo_files.py        # Generates synthetic tampered & WhatsApp test PDFs
├── requirements.txt            # Minimal, lightweight Python dependencies
├── forensics/
│   ├── __init__.py
│   ├── pdf_diff.py             # Raw byte %%EOF splitter, metadata & text diff engine
│   ├── ela_scanner.py          # OpenCV/Pillow Error Level Analysis heatmap generator
│   └── risk_engine.py          # WhatsApp calibration, scoring, Evidence Lens & PDF/JSON export
└── demo_files/
    ├── tampered_dob_id.pdf         # Multi-revision PDF (DOB edited 1993 -> 2004)
    ├── clean_whatsapp_id.pdf       # Legitimate WhatsApp-compressed ID (Low Risk)
    └── altered_bank_statement.pdf  # Manipulated balance patch (ELA Heatmap trigger)
```

---

## 🚀 Quick Start (Run Locally in 60 Seconds)

### 1. Clone & Install Dependencies
```bash
git clone https://github.com
cd satyatrace
pip install -r requirements.txt
```

### 2. Generate Synthetic Forensic Demo Files
```bash
python create_demo_files.py
```

### 3. Launch SatyaTrace
```bash
streamlit run app.py
```
Click **"Load Demo Batch"** in the top bar (or drag and drop your own `.pdf`, `.jpg`, or `.png` files) to inspect live forensic diffs, ELA heatmaps, and downloadable audit certificates.

---

## 💼 Business Value & Target Market
* **Target Customers:** NBFCs, digital lenders, neo-banks, crypto exchanges, and HR background-verification (BGV) platforms.
* **ROI Impact:** Cuts a **10–15 minute** manual compliance investigation down to **3 seconds** per document while recovering legitimate customer conversions lost to WhatsApp compression false positives.
* **Pricing Model:** B2B usage-based REST API (per-document triaged) + Enterprise compliance dashboard seats.

---

## 🏆 Built For
Hackathon 2026 — RegTech / FinTech & Cybersecurity Track
