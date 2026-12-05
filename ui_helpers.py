"""HTML/CSS building blocks for the SatyaTrace dashboard."""
from __future__ import annotations

import difflib
import html
import inspect

import streamlit as st

TIER = {
    "HIGH": {"color": "#F87171", "bg": "rgba(239,68,68,.14)", "border": "#EF4444", "dot": "🔴", "label": "High risk"},
    "MEDIUM": {"color": "#FBBF24", "bg": "rgba(245,158,11,.14)", "border": "#F59E0B", "dot": "🟠", "label": "Medium risk"},
    "LOW": {"color": "#34D399", "bg": "rgba(16,185,129,.14)", "border": "#10B981", "dot": "🟢", "label": "Low risk"},
}
STATUS = {
    "alert": ("#F87171", "🚩"), "warn": ("#FBBF24", "⚠️"), "ok": ("#34D399", "✅"), "info": ("#67E8F9", "ℹ️"),
}

CSS = """
<style>
.block-container{padding-top:1.4rem;padding-bottom:3rem;max-width:1500px}
#MainMenu,footer{visibility:hidden}
h1,h2,h3,h4{color:#F8FAFC!important;letter-spacing:-.01em}
.st-hero{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;
  padding:18px 22px;border:1px solid #1F2A44;border-radius:16px;
  background:radial-gradient(1200px 200px at 0% 0%,rgba(34,211,238,.12),transparent),#0F172A}
.st-brand{display:flex;align-items:center;gap:14px}
.st-logo{font-size:38px;line-height:1}
.st-title{font-size:28px;font-weight:800;color:#F8FAFC;line-height:1.1}
.st-sub{color:#94A3B8;font-size:14px;margin-top:2px}
.chip{display:inline-flex;align-items:center;gap:6px;padding:4px 11px;border-radius:999px;font-size:12px;font-weight:600;
  border:1px solid #263449;background:#111827;color:#CBD5E1;margin:2px 6px 2px 0}
.chip.cyan{color:#67E8F9;border-color:#155E75;background:rgba(6,182,212,.1)}
.chip.green{color:#34D399;border-color:#065F46;background:rgba(16,185,129,.1)}
.step{display:flex;gap:10px;align-items:flex-start;color:#94A3B8;font-size:13.5px}
.step b{color:#E2E8F0}
.step .n{flex:0 0 26px;height:26px;border-radius:50%;background:#164E63;color:#67E8F9;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:13px}
.tiles{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin:16px 0 6px}
@media(max-width:900px){.tiles{grid-template-columns:repeat(2,1fr)}}
.tile{background:#111827;border:1px solid #1F2A44;border-radius:14px;padding:14px 16px}
.tile .v{font-size:28px;font-weight:800;color:#F8FAFC;line-height:1.1}
.tile .l{font-size:12px;color:#94A3B8;text-transform:uppercase;letter-spacing:.06em;margin-top:2px}
.card{background:#111827;border:1px solid #1F2A44;border-radius:14px;padding:16px 18px;margin-bottom:12px}
.card-title{color:#67E8F9;font-weight:700;font-size:15px;margin-bottom:2px}
.card-hint{color:#94A3B8;font-size:12.5px;margin-bottom:10px}
.verdict{display:flex;align-items:center;gap:22px;flex-wrap:wrap;background:#111827;border:1px solid #1F2A44;border-radius:16px;padding:16px 20px;margin:10px 0 14px}
.ring{--p:0;--c:#34D399;width:92px;height:92px;border-radius:50%;flex:0 0 92px;display:grid;place-items:center;
  background:conic-gradient(var(--c) calc(var(--p)*1%),#1F2937 0)}
.ring::before{content:"";width:72px;height:72px;border-radius:50%;background:#111827;grid-area:1/1}
.ring span{grid-area:1/1;font-weight:800;font-size:24px;color:#F8FAFC}
.ring small{display:block;font-size:10px;color:#94A3B8;font-weight:500;text-align:center;margin-top:-4px}
.vtxt .fn{font-size:18px;font-weight:700;color:#F8FAFC;word-break:break-all}
.badge{display:inline-block;padding:5px 12px;border-radius:8px;font-weight:800;font-size:13px;letter-spacing:.03em;border:1px solid}
.ev{display:flex;gap:12px;background:#111827;border:1px solid #1F2A44;border-left:4px solid var(--c);border-radius:12px;padding:12px 14px;margin:8px 0}
.ev .ic{font-size:20px}.ev .t{font-weight:700;color:#F1F5F9;font-size:14.5px}.ev .d{color:#9CA3AF;font-size:13.5px;margin-top:2px}
.bd{display:flex;align-items:center;gap:10px;font-size:13px;color:#CBD5E1;margin:5px 0}
.bd .nm{flex:0 0 235px}.bd .bar{flex:1;height:8px;background:#1F2937;border-radius:99px;overflow:hidden}
.bd .bar i{display:block;height:100%;border-radius:99px}.bd .pt{flex:0 0 46px;text-align:right;font-variant-numeric:tabular-nums;font-weight:700}
.diff{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.dcol{background:#070D18;border:1px solid #1F2A44;border-radius:10px;overflow:auto;max-height:340px;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12.5px}
.dhead{position:sticky;top:0;background:#0F172A;color:#94A3B8;padding:6px 10px;font-size:11.5px;font-weight:700;letter-spacing:.05em;border-bottom:1px solid #1F2A44}
.dl{display:flex;white-space:pre-wrap;word-break:break-word;color:#CBD5E1;padding:1px 0}
.dl .no{flex:0 0 34px;text-align:right;color:#475569;padding-right:8px;user-select:none}
.dl.del{background:rgba(239,68,68,.16)}.dl.add{background:rgba(16,185,129,.16)}
.dl.del .no{color:#F87171}.dl.add .no{color:#34D399}
mark.d{background:#B91C1C;color:#fff;border-radius:3px;padding:0 2px}mark.a{background:#047857;color:#fff;border-radius:3px;padding:0 2px}
.empty{padding:26px 14px;text-align:center;color:#94A3B8;font-size:13.5px;border:1px dashed #263449;border-radius:12px;background:#0B1325}
.empty b{color:#E2E8F0;display:block;font-size:15px;margin-bottom:4px}
.foot{color:#64748B;font-size:12px;margin-top:22px;text-align:center}
div[data-testid="stFileUploader"] section{border:2px dashed #164E63;border-radius:14px;background:#0B1325}
div[data-testid="stFileUploader"] section:hover{border-color:#22D3EE}
</style>
"""


def stretch(fn) -> dict:
    """Full-width kwargs that work across Streamlit versions."""
    params = inspect.signature(fn).parameters
    if "width" in params:
        return {"width": "stretch"}
    if "use_container_width" in params:
        return {"use_container_width": True}
    return {}


def ring(score: int, tier: str) -> str:
    c = TIER[tier]["border"]
    return f'<div class="ring" style="--p:{score};--c:{c}"><span>{score}<small>/100</small></span></div>'


def badge(tier: str, text: str | None = None) -> str:
    t = TIER[tier]
    return (f'<span class="badge" style="color:{t["color"]};background:{t["bg"]};border-color:{t["border"]}">'
            f'{html.escape(text or t["label"].upper())}</span>')


def evidence_card(status: str, title: str, detail: str) -> str:
    c, icon = STATUS[status]
    return (f'<div class="ev" style="--c:{c}"><div class="ic">{icon}</div><div><div class="t">{html.escape(title)}</div>'
            f'<div class="d">{html.escape(detail)}</div></div></div>')


def breakdown(factors: list[dict]) -> str:
    rows = []
    for f in factors:
        pts = f["points"]
        col = "#34D399" if pts < 0 else ("#F87171" if pts >= 30 else ("#FBBF24" if pts > 0 else "#475569"))
        width = min(100, abs(pts))
        pt = f"{pts:+d}" if pts else "0"
        rows.append(f'<div class="bd"><div class="nm">{html.escape(f["name"])}</div>'
                    f'<div class="bar"><i style="width:{width}%;background:{col}"></i></div>'
                    f'<div class="pt" style="color:{col}">{pt}</div></div>')
    return "".join(rows)


def _inline(a: str, b: str) -> tuple[str, str]:
    """Character-level highlight between two similar lines."""
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    ao, bo = [], []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        sa, sb = html.escape(a[i1:i2]), html.escape(b[j1:j2])
        if tag == "equal":
            ao.append(sa); bo.append(sb)
        else:
            if sa: ao.append(f'<mark class="d">{sa}</mark>')
            if sb: bo.append(f'<mark class="a">{sb}</mark>')
    return "".join(ao), "".join(bo)


def side_by_side_diff(old_text: str, new_text: str) -> str:
    old, new = old_text.splitlines(), new_text.splitlines()
    ops = difflib.SequenceMatcher(a=old, b=new, autojunk=False).get_opcodes()
    dels = [i for t, i1, i2, _, _ in ops if t != "equal" for i in range(i1, i2)]
    adds = [j for t, _, _, j1, j2 in ops if t != "equal" for j in range(j1, j2)]

    # A moved/edited line shows up as delete + insert far apart; pair similar ones so the
    # exact changed characters (e.g. 1993 -> 2004) are highlighted on both sides.
    pair_old, pair_new, free = {}, {}, set(adds)
    for i in dels:
        best, score = None, 0.6
        for j in free:
            r = difflib.SequenceMatcher(a=old[i], b=new[j], autojunk=False).ratio()
            if r >= score:
                best, score = j, r
        if best is not None:
            pair_old[i], pair_new[best] = best, i
            free.discard(best)

    def line(no, content, cls=""):
        return f'<div class="dl {cls}"><span class="no">{no}</span><span>{content or "&nbsp;"}</span></div>'

    left, right = [], []
    for tag, i1, i2, j1, j2 in ops:
        if tag == "equal":
            for k in range(i2 - i1):
                left.append(line(i1 + k + 1, html.escape(old[i1 + k])))
                right.append(line(j1 + k + 1, html.escape(new[j1 + k])))
            continue
        n = max(i2 - i1, j2 - j1)
        for k in range(n):
            i, j = i1 + k, j1 + k
            if i < i2:
                txt = _inline(old[i], new[pair_old[i]])[0] if i in pair_old else html.escape(old[i])
                left.append(line(i + 1, txt, "del"))
            else:
                left.append(line("", ""))
            if j < j2:
                txt = _inline(old[pair_new[j]], new[j])[1] if j in pair_new else html.escape(new[j])
                right.append(line(j + 1, txt, "add"))
            else:
                right.append(line("", ""))
    return (f'<div class="diff"><div class="dcol"><div class="dhead">REVISION 1 · ORIGINAL</div>{"".join(left)}</div>'
            f'<div class="dcol"><div class="dhead">REVISION 2 · EDITED</div>{"".join(right)}</div></div>')


def empty(title: str, body: str) -> str:
    return f'<div class="empty"><b>{html.escape(title)}</b>{html.escape(body)}</div>'
