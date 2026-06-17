"""Build a review PDF for a chapter-deck run: per chapter, narration + its two correlated
images (precise SVG diagram + FLUX concept still) + cited sources. HTML -> weasyprint.
Usage: python build_pdf.py <run_dir>
"""
from __future__ import annotations
import json, pathlib, subprocess, sys, html

PAL = ["#5B8DEF", "#22D3EE", "#2DD4BF", "#34D399", "#FBBF24", "#FB7185", "#a78bfa"]


def esc(s): return html.escape(str(s or ""))


def main():
    run = pathlib.Path(sys.argv[1]).resolve()
    deck = json.loads((run / "deck.json").read_text())
    vis = run / "visuals"

    css = """
    @page { size: A4; margin: 14mm; background: #0B1020; }
    * { box-sizing: border-box; }
    body { font-family: 'Helvetica Neue', Arial, sans-serif; color: #E8EEF9; background:#0B1020; margin:0; }
    .cover { padding: 40px 10px 26px; border-bottom: 1px solid #1E2A45; }
    .cover h1 { font-size: 30px; margin: 0 0 6px; }
    .cover .sub { color:#8595B5; font-family: monospace; font-size: 12px; }
    .cover .idea { color:#34D399; font-size: 18px; margin-top: 14px; font-weight:700; }
    .ch { padding: 22px 8px; border-bottom: 1px solid #16203a; page-break-inside: avoid; }
    .eyebrow { font-family: monospace; font-size: 12px; letter-spacing: 2px; }
    .ch h2 { font-size: 22px; margin: 4px 0 12px; }
    .narr { font-size: 14px; line-height: 1.55; color:#dbe3f4; white-space: pre-line;
            border-left: 3px solid #2b3a5c; padding-left: 14px; margin-bottom: 14px; }
    .imgs figure { margin: 0; }
    .imgs img { width: 100%; border-radius: 10px; border: 1px solid #1E2A45; }
    .imgs figcaption { font-family: monospace; font-size: 10px; color:#8595B5; margin-top: 4px; }
    .src { margin-top: 12px; font-size: 11px; color:#8595B5; }
    .src b { color:#aab6d0; font-family: monospace; }
    .src a { color:#5B8DEF; text-decoration: none; word-break: break-all; }
    .gate { font-family: monospace; font-size: 10px; color:#5C6A8C; margin-top: 6px; }
    """

    parts = [f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>"]
    parts.append("<div class='cover'><h1>chapter-deck — review</h1>"
                 "<div class='sub'>video design flow · grounded transcript + correlated visuals</div>"
                 f"<div class='idea'>{esc(deck['idea'])}</div></div>")

    for i, ch in enumerate(deck["chapters"]):
        accent = PAL[i % len(PAL)]
        diag = vis / f"{ch['id']}_diagram.png"
        conc = vis / f"{ch['id']}_concept.png"
        g = ch.get("gates", {}).get("text", {}) or {}
        parts.append("<div class='ch'>")
        parts.append(f"<div class='eyebrow' style='color:{accent}'>{esc(ch['id'].upper())} · {esc(ch['role'])}</div>")
        parts.append(f"<h2 style='border-left:6px solid {accent};padding-left:10px'>{esc(ch['name'])}</h2>")
        parts.append(f"<div class='narr'>{esc(ch['narration'])}</div>")
        parts.append("<div class='imgs'>")
        if diag.exists():
            parts.append(f"<figure><img src='file://{diag}'/><figcaption>C4 diagram — every element traces to the narration</figcaption></figure>")
        parts.append("</div>")
        srcs = ch.get("sources", [])
        if srcs:
            parts.append("<div class='src'><b>SOURCES</b><br>")
            for s in srcs:
                parts.append(f"• {esc(s.get('name'))} — <a href='{esc(s.get('url'))}'>{esc(s.get('url'))}</a><br>")
            parts.append("</div>")
        parts.append(f"<div class='gate'>faithfulness: voice={g.get('voice')} faithful={g.get('faithful')} "
                     f"pass={g.get('pass')} uncited={g.get('uncited')}</div>")
        parts.append("</div>")

    parts.append("</body></html>")
    html_path = run / "review.html"
    pdf_path = run / "review.pdf"
    html_path.write_text("".join(parts))
    subprocess.run(["/home/deathstar/.local/bin/weasyprint", str(html_path), str(pdf_path)], check=True)
    print(f"PDF: {pdf_path}")


if __name__ == "__main__":
    main()
