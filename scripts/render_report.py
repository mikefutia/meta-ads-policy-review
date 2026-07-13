#!/usr/bin/env python3
"""Render ./preflight-run/findings.json to a dark-mode dashboard.html (stdlib only)."""
import argparse
import html
import json
import sys
import webbrowser
from pathlib import Path

RUN_DIR = Path("./preflight-run")

VERDICT = {
    "cleared":  ("CLEARED FOR LAUNCH", "#22c55e", "✅"),
    "fix":      ("FIX BEFORE LAUNCH", "#f59e0b", "⚠️"),
    "grounded": ("GROUNDED", "#ef4444", "⛔"),
}
SEVERITY = {
    "grounded": ("#ef4444", "GROUNDED"),
    "fix":      ("#f59e0b", "FIX"),
    "watch":    ("#60a5fa", "WATCH"),
}

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{background:#0b0f14;color:#e5e7eb;font:15px/1.6 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;padding:40px 20px}
.wrap{max-width:960px;margin:0 auto}
h1{font-size:26px;margin-bottom:4px}
.sub{color:#9ca3af;margin-bottom:28px;font-size:14px}
.tiles{display:flex;gap:14px;margin-bottom:32px;flex-wrap:wrap}
.tile{flex:1;min-width:140px;background:#111827;border:1px solid #1f2937;border-radius:12px;padding:18px 20px}
.tile .n{font-size:30px;font-weight:700}
.tile .l{color:#9ca3af;font-size:12px;text-transform:uppercase;letter-spacing:.08em}
.ad{background:#111827;border:1px solid #1f2937;border-radius:14px;margin-bottom:26px;overflow:hidden}
.banner{padding:14px 22px;font-weight:700;font-size:15px;letter-spacing:.04em;display:flex;justify-content:space-between;align-items:center}
.body{padding:20px 22px}
.elements{background:#0b0f14;border:1px solid #1f2937;border-radius:10px;padding:14px 16px;margin-bottom:16px;font-size:14px}
.elements b{color:#9ca3af;font-weight:600;font-size:12px;text-transform:uppercase;letter-spacing:.06em}
.finding{border-left:3px solid;border-radius:0 10px 10px 0;background:#0f1520;padding:14px 18px;margin-bottom:14px}
.sev{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.08em;padding:2px 9px;border-radius:99px;margin-bottom:8px}
.issue{font-weight:600;margin-bottom:6px}
.cite{border-left:2px solid #374151;color:#9ca3af;font-style:italic;padding:6px 12px;margin:8px 0;font-size:14px}
.cite a{color:#60a5fa;text-decoration:none;font-style:normal;font-size:12px}
.rw{background:#052e16;border:1px solid #14532d;border-radius:8px;padding:10px 14px;margin-top:8px;font-size:14px}
.rw b{color:#4ade80}
.safe{background:#052e16;border:1px solid #14532d;border-radius:10px;padding:16px 18px;margin-top:6px}
.safe h4{color:#4ade80;font-size:12px;text-transform:uppercase;letter-spacing:.08em;margin-bottom:8px}
.clean{color:#4ade80;padding:6px 0}
.pols{margin:34px 0 10px;color:#9ca3af;font-size:13px}
.pols a{color:#60a5fa;text-decoration:none}
.cavs{background:#111827;border:1px solid #1f2937;border-radius:12px;padding:16px 20px;color:#9ca3af;font-size:13px}
.cavs li{margin-left:18px;margin-bottom:4px}
.foot{text-align:center;color:#4b5563;font-size:12px;margin-top:30px}
"""


def esc(s):
    return html.escape(str(s or ""))


def render(data):
    ads = data.get("ads", [])
    counts = {k: sum(1 for a in ads if a.get("verdict") == k) for k in VERDICT}
    tiles = f"""
    <div class="tiles">
      <div class="tile"><div class="n">{len(ads)}</div><div class="l">ads checked</div></div>
      <div class="tile"><div class="n" style="color:#22c55e">{counts['cleared']}</div><div class="l">cleared</div></div>
      <div class="tile"><div class="n" style="color:#f59e0b">{counts['fix']}</div><div class="l">fix before launch</div></div>
      <div class="tile"><div class="n" style="color:#ef4444">{counts['grounded']}</div><div class="l">grounded</div></div>
    </div>"""

    cards = []
    for ad in ads:
        label, color, icon = VERDICT.get(ad.get("verdict", "fix"), VERDICT["fix"])
        el = ad.get("elements", {})
        el_html = "".join(
            f"<div><b>{esc(k.replace('_', ' '))}</b> — {esc(v)}</div>"
            for k, v in el.items() if v
        )
        findings = []
        for f in ad.get("findings", []):
            sev_color, sev_label = SEVERITY.get(f.get("severity", "watch"), SEVERITY["watch"])
            url = esc(f.get("policy_url", ""))
            link = f' — <a href="{url}">{esc(f.get("policy",""))} ↗</a>' if url else ""
            findings.append(f"""
            <div class="finding" style="border-color:{sev_color}">
              <span class="sev" style="background:{sev_color}22;color:{sev_color}">{sev_label}</span>
              <div class="issue">“{esc(f.get('issue'))}” <span style="color:#6b7280;font-weight:400">({esc(f.get('element'))})</span></div>
              <div class="cite">“{esc(f.get('citation'))}”{link}</div>
              <div>{esc(f.get('why'))}</div>
              {f'<div class="rw"><b>Rewrite:</b> {esc(f.get("rewrite"))}</div>' if f.get('rewrite') else ''}
            </div>""")
        safe = ""
        sr = ad.get("safe_rewrite")
        if sr:
            rows = "".join(f"<div><b style='color:#9ca3af;font-size:12px;text-transform:uppercase'>{esc(k.replace('_',' '))}</b> — {esc(v)}</div>" for k, v in sr.items() if v)
            safe = f'<div class="safe"><h4>Full safe rewrite</h4>{rows}</div>'
        body = "".join(findings) if findings else '<div class="clean">No policy findings. Ship it.</div>'
        cards.append(f"""
        <div class="ad">
          <div class="banner" style="background:{color}1a;color:{color};border-bottom:1px solid {color}44">
            <span>{icon}&nbsp; {esc(ad.get('label', ad.get('id')))}</span><span>{label}</span>
          </div>
          <div class="body"><div class="elements">{el_html}</div>{body}{safe}</div>
        </div>""")

    pols = " · ".join(
        f'<a href="{esc(p.get("url",""))}">{esc(p.get("title"))}</a>'
        for p in data.get("policies_checked", [])
    )
    cavs = "".join(f"<li>{esc(c)}</li>" for c in data.get("caveats", []))

    return f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ad Preflight — {esc(data.get('brand'))}</title><style>{CSS}</style></head><body>
<div class="wrap">
  <h1>🛫 Ad Preflight — {esc(data.get('brand'))}</h1>
  <div class="sub">{esc(data.get('product_context'))} · Special Ad Category: {esc(data.get('special_ad_category', 'None'))} · {esc(data.get('generated_on'))}</div>
  {tiles}
  {''.join(cards)}
  <div class="pols"><b>Policies checked (live):</b> {pols}</div>
  <div class="cavs"><b>Caveats</b><ul>{cavs}</ul></div>
  <div class="foot">Pre-flight check against Meta's published Advertising Standards — Meta's review is the final gate.</div>
</div></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-open", action="store_true")
    args = ap.parse_args()
    src = RUN_DIR / "findings.json"
    if not src.exists():
        print(f"{src} not found — write findings.json first (schema in SKILL.md)", file=sys.stderr)
        sys.exit(1)
    data = json.loads(src.read_text())
    out = RUN_DIR / "dashboard.html"
    out.write_text(render(data))
    print(f"wrote {out}")
    if not args.no_open:
        webbrowser.open(out.resolve().as_uri())


if __name__ == "__main__":
    main()
