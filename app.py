"""SatyaTrace - forensic KYC triage dashboard (Streamlit)."""
from __future__ import annotations

import hashlib
import html
import re
import shutil
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import pymupdf as fitz
import streamlit as st
from PIL import Image

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from forensics.ela_scanner import generate_ela
from forensics.pdf_diff import analyze_pdf_diff
from forensics.risk_engine import calculate_risk, guess_doc_type
from ui_helpers import CSS, TIER, badge, breakdown, empty, evidence_card, ring, side_by_side_diff, stretch
from verification.aadhaar_offline import AadhaarVerificationError, verify_aadhaar_offline_zip

CERT_PATH = ROOT / "certificates" / "uidai_public_certificate.cer"
CERT_URL = "https://backend.uidai.gov.in/get/files/media/document/2026-05/okyc-publickey.cer"

st.set_page_config(page_title="SatyaTrace | Forensic KYC Triage", page_icon="🛡️", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)

ss = st.session_state
ss.setdefault("results", {})        # sha256 -> result dict
ss.setdefault("selected", None)
ss.setdefault("uploader_key", 0)


# ----------------------------------------------------------------- analysis
def analyze(name: str, payload: bytes) -> str | None:
    key = hashlib.sha256(payload).hexdigest()
    if key in ss.results:
        return key
    t0 = time.perf_counter()
    try:
        diff = analyze_pdf_diff(payload, name)
        ela = generate_ela(payload, name)
        risk = calculate_risk(payload, name, diff, ela)
    except Exception as exc:  # corrupt / unsupported file must not break the batch
        st.toast(f"Could not analyse {name}: {exc}", icon="⚠️")
        return None
    ss.results[key] = {
        "key": key, "filename": name, "bytes": payload, "diff": diff, "ela": ela, "risk": risk,
        "doc_type": guess_doc_type(name, diff.get("full_text", "")),
        "uploaded": datetime.now(), "scan_s": time.perf_counter() - t0,
    }
    return key


def ingest(files: list[tuple[str, bytes]]):
    new = [(n, b) for n, b in files if hashlib.sha256(b).hexdigest() not in ss.results]
    if not new:
        return
    with st.status(f"Scanning {len(new)} document(s)…", expanded=False) as status:
        bar = st.progress(0.0)
        for i, (n, b) in enumerate(new, 1):
            status.update(label=f"Scanning {n} ({i}/{len(new)})")
            analyze(n, b)
            bar.progress(i / len(new))
        status.update(label=f"Scanned {len(new)} document(s)", state="complete")


# ----------------------------------------------------------------- header
st.markdown(
    """
<div class="st-hero">
  <div class="st-brand"><div class="st-logo">🛡️</div>
    <div><div class="st-title">SatyaTrace</div>
    <div class="st-sub">Know in 3 seconds whether a KYC document is real or edited</div></div></div>
  <div><span class="chip cyan">🔒 100% local · no cloud</span><span class="chip">⚡ ~3 s / document</span>
       <span class="chip green">📱 WhatsApp-aware</span></div>
</div>""",
    unsafe_allow_html=True,
)
st.write("")

up_col, demo_col = st.columns([3, 1.1], gap="large")
with up_col:
    uploaded = st.file_uploader(
        "Drop KYC documents here — PDF, JPG or PNG. Add many at once for batch triage.",
        type=["pdf", "png", "jpg", "jpeg"], accept_multiple_files=True, key=f"uploader_{ss.uploader_key}",
    )
with demo_col:
    st.markdown('<div class="card"><div class="card-title">No files handy?</div>'
                '<div class="card-hint">Load 7 synthetic documents: tampered, clean, spliced, hidden-payload and WhatsApp cases.</div></div>',
                unsafe_allow_html=True)
    if st.button("⚡ Load demo batch", type="primary", **stretch(st.button)):
        demo = ROOT / "demo_files"
        files = [(p.name, p.read_bytes()) for p in sorted(demo.glob("*")) if p.suffix.lower() in {".pdf", ".png", ".jpg", ".jpeg"}]
        if files:
            ingest(files)
        else:
            st.error("demo_files/ is empty — run `python create_demo_files.py`.")
    if ss.results and st.button("🗑️ Clear all", **stretch(st.button)):
        ss.results, ss.selected = {}, None
        ss.uploader_key += 1
        st.rerun()

if uploaded:
    ingest([(f.name, f.getvalue()) for f in uploaded])

results = sorted(ss.results.values(), key=lambda r: (-r["risk"]["risk_score"], r["filename"]))

if not results:
    st.write("")
    c1, c2, c3 = st.columns(3)
    for col, n, t, d in [
        (c1, 1, "Drop your files", "Single documents or a whole batch of 10–20 PDFs and images."),
        (c2, 2, "Get instant triage", "Every file gets a 0–100 risk score: red, amber or green."),
        (c3, 3, "Inspect & export", "See exactly what changed, then download a JSON/PDF audit report."),
    ]:
        col.markdown(f'<div class="card"><div class="step"><div class="n">{n}</div><div><b>{t}</b><br>{d}</div></div></div>',
                     unsafe_allow_html=True)
    st.stop()

# ----------------------------------------------------------------- summary tiles
counts = {t: sum(1 for r in results if r["risk"]["risk_tier"] == t) for t in TIER}
avg = sum(r["scan_s"] for r in results) / len(results)
wa = sum(1 for r in results if r["risk"]["whatsapp_calibrated"])
tiles = [("Documents scanned", len(results), "#F8FAFC"), ("High risk", counts["HIGH"], TIER["HIGH"]["color"]),
         ("Medium risk", counts["MEDIUM"], TIER["MEDIUM"]["color"]), ("Low risk", counts["LOW"], TIER["LOW"]["color"]),
         ("Avg scan time", f"{avg:.2f}s", "#67E8F9")]
st.markdown('<div class="tiles">' + "".join(
    f'<div class="tile"><div class="v" style="color:{c}">{v}</div><div class="l">{l}</div></div>' for l, v, c in tiles)
    + "</div>", unsafe_allow_html=True)
if wa:
    st.caption(f"📱 {wa} document(s) were recognised as normal WhatsApp compression and auto-calibrated to avoid false alarms.")

# ----------------------------------------------------------------- triage queue
st.markdown("### 📋 Live KYC batch triage queue")
st.caption("Sorted by risk, highest first. **Click a row** to open it in the forensic inspector below.")

rows = []
for i, r in enumerate(results, 1):
    k = r["risk"]; t = TIER[k["risk_tier"]]
    verdict = f"{t['dot']} {k['risk_tier']}" + (" · WhatsApp auto-calibrated" if k["whatsapp_calibrated"] else "")
    rows.append({"#": i, "File name": r["filename"], "Document type": r["doc_type"],
                 "Uploaded": r["uploaded"].strftime("%H:%M:%S"), "Risk score": k["risk_score"], "Verdict": verdict})
df = pd.DataFrame(rows)
keys = [r["key"] for r in results]

preselect = [keys.index(ss.selected)] if ss.selected in keys else [0]
event = st.dataframe(
    df, hide_index=True, on_select="rerun", selection_mode="single-row", key=f"queue_{len(keys)}",
    column_config={
        "#": st.column_config.NumberColumn(width="small"),
        "File name": st.column_config.TextColumn(width="large"),
        "Risk score": st.column_config.ProgressColumn("Risk score (0–100)", min_value=0, max_value=100, format="%d"),
        "Verdict": st.column_config.TextColumn(width="large"),
    },
    **stretch(st.dataframe),
)
sel_rows = event.selection.rows if event and event.selection else []
if sel_rows:
    ss.selected = keys[sel_rows[0]]
elif ss.selected not in keys:
    ss.selected = keys[0]
item = ss.results[ss.selected]
diff, ela, risk = item["diff"], item["ela"], item["risk"]
tier = risk["risk_tier"]; T = TIER[tier]

# ----------------------------------------------------------------- verdict banner
chips = [f'<span class="chip">📄 {html.escape(item["doc_type"])}</span>',
         f'<span class="chip">🧾 {diff["revision_count"]} PDF revision(s)</span>' if diff["is_pdf"] else '<span class="chip">🖼️ Image upload</span>',
         f'<span class="chip">🛠 {html.escape(diff["producer_name"])}</span>',
         f'<span class="chip">⏱ {item["scan_s"]:.2f}s</span>']
if risk["whatsapp_calibrated"]:
    chips.append('<span class="chip green">📱 WhatsApp auto-calibrated</span>')
st.markdown(
    f'<div class="verdict">{ring(risk["risk_score"], tier)}<div class="vtxt"><div class="fn">{html.escape(item["filename"])}</div>'
    f'<div style="margin:6px 0">{badge(tier, T["label"].upper() + " · " + str(risk["risk_score"]) + "/100")}</div>'
    f'<div>{"".join(chips)}</div></div></div>', unsafe_allow_html=True)

# ----------------------------------------------------------------- inspector
st.markdown("### 🔬 Forensic inspector")
left, right = st.columns(2, gap="large")

with left:
    st.markdown('<div class="card-title">Visual tamper overlay</div>'
                '<div class="card-hint">Error Level Analysis: bright areas compress differently from the rest of the page, '
                'a sign that something was pasted or retouched. Works even when PDF history is wiped.</div>', unsafe_allow_html=True)
    mode = st.segmented_control("View", ["Side by side", "Heatmap blend", "Flagged regions"], default="Side by side",
                                key=f"mode_{item['key']}", label_visibility="collapsed") or "Side by side"
    if mode == "Side by side":
        a, b = st.columns(2)
        a.image(ela["original_img"], caption="Original page", **stretch(st.image))
        b.image(ela["ela_heatmap"], caption="ELA heatmap (red = high error)", **stretch(st.image))
    elif mode == "Heatmap blend":
        alpha = st.slider("Heatmap strength", 0.0, 1.0, 0.5, 0.05, key=f"alpha_{item['key']}")
        heat = ela["ela_heatmap"].resize(ela["original_img"].size)
        st.image(Image.blend(ela["original_img"], heat, alpha), caption="Original + ELA overlay", **stretch(st.image))
    else:
        st.image(ela["overlay_img"], caption=(f"{len(ela['boxes'])} suspicious region(s) outlined in red"
                                              if ela["boxes"] else "No suspicious region found"), **stretch(st.image))
    if not ela["ela_reliable"]:
        st.caption("ℹ️ PNG is lossless, so ELA is informational only; the hidden-data probe is used for this file type.")
    else:
        st.caption(f"Strongest area is {ela['spike_ratio']}× the page median · "
                   f"{'⚠️ localized anomaly detected' if ela['localized_tamper'] else 'no localized anomaly'}")

with right:
    st.markdown('<div class="card-title">PDF time-travel layer diff</div>'
                '<div class="card-hint">Every “Save” can leave the old version inside the file. We split at each %%EOF marker '
                'and show Before vs After.</div>', unsafe_allow_html=True)
    if not diff["is_pdf"]:
        st.markdown(empty("Image file — no PDF history", "Time-travel diff applies to PDFs. Use the tamper overlay for this file."),
                    unsafe_allow_html=True)
    elif diff["revision_count"] == 1:
        st.markdown(empty("Clean — one revision only", "Nothing was saved over the original, so there is no hidden edit history."),
                    unsafe_allow_html=True)
    else:
        if diff["has_incremental_edits"]:
            st.error(f"🚩 {diff['diff_summary']}")
        else:
            st.warning(f"⚠️ {diff['diff_summary']}")
        st.markdown(side_by_side_diff(diff["rev1_text"], diff["rev2_text"]), unsafe_allow_html=True)
        if diff["diff_lines"]:
            with st.expander("Unified diff"):
                st.code("\n".join(diff["diff_lines"]), language="diff")

# ----------------------------------------------------------------- evidence lens + export
st.markdown("### 🧠 Evidence Lens — why this score")
e_col, b_col = st.columns([1.5, 1], gap="large")
with e_col:
    st.markdown("".join(evidence_card(s, t, d) for s, t, d in risk["evidence"]), unsafe_allow_html=True)
with b_col:
    st.markdown('<div class="card"><div class="card-title">Score breakdown</div>' + breakdown(risk["factors"]) +
                f'<hr style="border-color:#1F2A44;margin:10px 0"><div class="bd"><div class="nm"><b>Final score</b></div><div class="bar"></div>'
                f'<div class="pt" style="color:{T["color"]}">{risk["risk_score"]}</div></div></div>', unsafe_allow_html=True)

stem = Path(item["filename"]).stem
d1, d2, _ = st.columns([1, 1, 1.4])
d1.download_button("⬇ Audit report (JSON)", risk["audit_json_bytes"], f"{stem}_satyatrace_audit.json", "application/json",
                   key=f"j_{item['key']}", **stretch(st.download_button))
d2.download_button("⬇ Audit report (PDF)", risk["audit_pdf_bytes"], f"{stem}_satyatrace_audit.pdf", "application/pdf",
                   type="primary", key=f"p_{item['key']}", **stretch(st.download_button))


# ----------------------------------------------------------------- Aadhaar cross-check
def _norm_date(s: str) -> str:
    m = re.search(r"(\d{1,4})[-/. ](\d{1,2})[-/. ](\d{1,4})", s or "")
    if not m:
        return ""
    a, b, c = m.groups()
    return f"{a.zfill(4)}{b.zfill(2)}{c.zfill(2)}" if len(a) == 4 else f"{c.zfill(4)}{b.zfill(2)}{a.zfill(2)}"


def _pdf_text(payload: bytes) -> str:
    try:
        with fitz.open(stream=payload, filetype="pdf") as doc:
            return " ".join(p.get_text("text") for p in doc)
    except Exception:
        return ""


st.write("")
with st.expander("🔐 Trusted-source check — Aadhaar Offline e-KYC (optional)"):
    st.write("Cross-check the selected document against the customer's **UIDAI-signed** Offline e-KYC ZIP. "
             "Everything is verified locally; identity fields are shown only after the UIDAI signature passes.")
    ready_cert = CERT_PATH.is_file()
    ready_xml = shutil.which("xmlsec1") is not None
    s1, s2 = st.columns(2)
    s1.markdown(f"{'✅' if ready_xml else '❌'} `xmlsec1` {'installed' if ready_xml else 'not found — install xmlsec1 and add it to PATH'}")
    s2.markdown(f"{'✅' if ready_cert else '⚠️'} UIDAI certificate {'found' if ready_cert else 'not saved yet — upload it below'}")
    st.markdown(f"[Download the official UIDAI public certificate]({CERT_URL})")

    c_a, c_b = st.columns(2)
    zip_file = c_a.file_uploader("Offline e-KYC ZIP", type=["zip"], key="aadhaar_zip")
    cert_file = c_b.file_uploader("UIDAI certificate (.cer) — only if not saved in /certificates", type=["cer", "crt", "pem"],
                                  key="aadhaar_cert", disabled=ready_cert)
    phrase = st.text_input("Share phrase", type="password", help="The phrase chosen when the ZIP was downloaded.")

    if st.button("Verify signature & compare", key="verify_btn"):
        if not zip_file or not phrase:
            st.warning("Upload the ZIP and enter its share phrase.")
        else:
            try:
                cert_path = CERT_PATH
                tmp_dir = None
                if not ready_cert:
                    if not cert_file:
                        raise AadhaarVerificationError("Upload the UIDAI public certificate first.")
                    tmp_dir = tempfile.mkdtemp(prefix="st_cert_")
                    cert_path = Path(tmp_dir) / "cert.cer"
                    cert_path.write_bytes(cert_file.getvalue())
                try:
                    ss["aadhaar"] = verify_aadhaar_offline_zip(zip_file.getvalue(), phrase, cert_path)
                finally:
                    if tmp_dir:
                        shutil.rmtree(tmp_dir, ignore_errors=True)
            except AadhaarVerificationError as exc:
                ss.pop("aadhaar", None); st.error(str(exc))
            except Exception as exc:
                ss.pop("aadhaar", None); st.error(f"Verification could not be completed: {exc}")

    v = ss.get("aadhaar")
    if v:
        st.success(f"✅ {v['verification_status']}")
        m1, m2, m3 = st.columns(3)
        m1.metric("Name", v["name"] or "—"); m2.metric("Date of birth", v["dob"] or "—"); m3.metric("Gender", v["gender"] or "—")
        if v["address"]:
            st.caption("Address: " + v["address"])
        text = _pdf_text(item["bytes"]) if diff["is_pdf"] else ""
        if text:
            norm = " ".join(text.casefold().split())
            name_ok = bool(v["name"]) and " ".join(v["name"].casefold().split()) in norm
            dob_ok = bool(v["dob"]) and _norm_date(v["dob"]) in {_norm_date(x) for x in re.findall(r"\d{1,4}[-/. ]\d{1,2}[-/. ]\d{1,4}", text)}
            x1, x2 = st.columns(2)
            x1.metric(f"Name vs {item['filename'][:24]}", "✅ MATCH" if name_ok else "❌ NOT FOUND")
            x2.metric("DOB vs document", "✅ MATCH" if dob_ok else "❌ NOT FOUND")
            if not (name_ok and dob_ok):
                st.warning("A signed field was not found in the selected PDF. This may be a layout issue or a real discrepancy — human review required.")
        else:
            st.info("The selected file has no extractable text (image upload or scan). OCR comparison is a separate step.")
        st.caption(v["note"])

with st.expander("ℹ️ Technical details & limitations"):
    st.json({"sha256": risk["sha256"], "producer": diff["producer_name"], "pdf_revisions": diff["revision_count"],
             "image_size": f"{ela['img_width']}x{ela['img_height']}", "ela_spike_ratio": ela["spike_ratio"],
             "lsb_probe": ela["stego"], "score_breakdown": {f["name"]: f["points"] for f in risk["factors"]}})
    st.caption("SatyaTrace is a triage aid, not legal proof of fraud. Metadata can be stripped by normal sharing workflows and ELA "
               "can be affected by routine compression, so a human reviewer should make the final call.")
st.markdown('<div class="foot">SatyaTrace · deterministic forensics · files never leave this machine</div>', unsafe_allow_html=True)
