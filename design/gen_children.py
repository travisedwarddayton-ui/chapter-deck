#!/usr/bin/env python3
"""Generate the parent+children swimlane diagram for chapter-deck.
One lane per chapter (parent); each lane flows through its specialized child nodes.
Shared skeleton (c1..c7), beat-specific content. Emits SVG -> rasterized by rsvg-convert."""

W, H = 1840, 1300
COLORS = ["#5B8DEF", "#22D3EE", "#2DD4BF", "#34D399", "#FBBF24", "#FB7185", "#a78bfa"]

BEATS = [
    {"n": "①", "name": "HOOK", "role": "The Take",
     "ground": "one hard, surprising fact —\ndoctors + AI money, 2026\n(cited, real)",
     "draft": "cold-open provocation;\nstakes set — “most will\nget this wrong”",
     "kind": "TENSION / STAKES",
     "derive": "one stark single-idea\nvisual (the sand / cliff)",
     "trans": "“but the real lever isn’t\nwhat you think” →"},
    {"n": "②", "name": "THESIS", "role": "Core claim",
     "ground": "the one central concept\n+ its definition",
     "draft": "state the single claim\nplainly, and name it",
     "kind": "THE DEFINING MODEL",
     "derive": "the hero diagram — the\ncore model (centerpiece)",
     "trans": "“to see why it matters,\nlook at what’s broken” →"},
    {"n": "③", "name": "CONTEXT", "role": "Problem / stakes",
     "ground": "research the current\nfailure mode (heaviest —\nweb + evidence)",
     "draft": "why it breaks today,\nthe mechanism",
     "kind": "FAILURE FLOW",
     "derive": "flow diagram of the\nbroken path",
     "trans": "“there’s a different\nway to see this” →"},
    {"n": "④", "name": "REFRAME", "role": "The pivot",
     "ground": "the contrasting mental\nmodel (the insight)",
     "draft": "flip the frame — “machine\nowns how, you own why”",
     "kind": "BEFORE → AFTER",
     "derive": "split / transform\ncontrast visual",
     "trans": "“so here’s the\narchitecture” →"},
    {"n": "⑤", "name": "FIX", "role": "Approach",
     "ground": "the actual architecture /\nmethod (your system)",
     "draft": "lay out the solution\n& its components",
     "kind": "SYSTEM ARCHITECTURE",
     "derive": "the money shot — labeled\nlayered / graph diagram",
     "trans": "“does it work?\nhere’s proof” →"},
    {"n": "⑥", "name": "EVIDENCE", "role": "Demo / proof",
     "ground": "a concrete example +\nreal numbers (Publix-\nstyle case)",
     "draft": "walk the example,\nshow it working",
     "kind": "COMPARISON / PROOF",
     "derive": "before/after or worked\nwalkthrough visual",
     "trans": "“here’s what to\ntake away” →"},
    {"n": "⑦", "name": "PAYOFF", "role": "CTA",
     "ground": "distill the single\ntakeaway + subtle CTA",
     "draft": "recap the lesson — “build\nsystems people can trust”",
     "kind": "TAKEAWAY CARD",
     "derive": "clean recap card\n(echoes the hero shot)",
     "trans": "↺ close loop · outro"},
]

# column geometry: x, width
LABEL = (50, 200)
GROUND = (270, 250)
DRAFT = (535, 230)
VGATE = (778, 140)
DERIVE = (935, 300)
RGATE = (1250, 140)
TRANS = (1408, 382)

LANE_H = 152
TOP = 196


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def multiline(x, y, lines, size=12.5, fill="#dbe3f4", anchor="start", lh=16, weight="400", mono=False):
    fam = ' font-family="monospace"' if mono else ""
    out = [f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}"{fam}>']
    for i, ln in enumerate(lines.split("\n")):
        dy = 0 if i == 0 else lh
        out.append(f'<tspan x="{x}" dy="{dy}">{esc(ln)}</tspan>')
    out.append("</text>")
    return "".join(out)


def box(x, y, w, h, fill, stroke, sop=0.6, rx=11):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-opacity="{sop}"/>'


def arrow(x1, y1, x2, y2, color, mid="aMute", dash=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<path d="M{x1} {y1} L{x2} {y2}" stroke="{color}" stroke-width="2" fill="none" marker-end="url(#{mid})"{d}/>'


s = []
s.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="\'Segoe UI\',Arial,sans-serif">')
s.append('<defs>')
s.append('<radialGradient id="bg" cx="50%" cy="-8%" r="90%"><stop offset="0%" stop-color="#15203a"/><stop offset="55%" stop-color="#0B1020"/><stop offset="100%" stop-color="#0B1020"/></radialGradient>')
for mid, col in [("aMute", "#8595B5"), ("aCyan", "#22D3EE"), ("aPink", "#FB7185"), ("aGreen", "#34D399"), ("aAmber", "#FBBF24")]:
    s.append(f'<marker id="{mid}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{col}"/></marker>')
s.append('</defs>')
s.append(f'<rect width="{W}" height="{H}" fill="url(#bg)"/>')

# header
s.append('<text x="50" y="54" font-size="29" font-weight="700" fill="#E8EEF9">chapter-deck<tspan fill="#34D399">  ·</tspan><tspan fill="#8595B5" font-weight="500" font-size="21">  parent chapters × their child nodes</tspan></text>')
s.append('<text x="50" y="80" font-size="13.5" font-family="monospace" fill="#5C6A8C">7 parents (linked list) — each runs the same gated child skeleton, specialized per beat. example idea: “make money using AI in 2026 for doctors”.</text>')

# pass band strips above columns
s.append(f'<rect x="{GROUND[0]}" y="120" width="{VGATE[0]+VGATE[1]-GROUND[0]}" height="26" rx="8" fill="#22D3EE" fill-opacity="0.08" stroke="#22D3EE" stroke-opacity="0.3"/>')
s.append(f'<text x="{GROUND[0]+12}" y="138" font-size="12" font-family="monospace" fill="#22D3EE">PASS 1 · TEXT  (Qwen3-30B)</text>')
s.append(f'<rect x="{DERIVE[0]}" y="120" width="{RGATE[0]+RGATE[1]-DERIVE[0]}" height="26" rx="8" fill="#FB7185" fill-opacity="0.08" stroke="#FB7185" stroke-opacity="0.3"/>')
s.append(f'<text x="{DERIVE[0]+12}" y="138" font-size="12" font-family="monospace" fill="#FB7185">PASS 2 · VISUAL  (FLUX)</text>')
s.append(f'<text x="{TRANS[0]+12}" y="138" font-size="12" font-family="monospace" fill="#FBBF24">c6 TRANSITION → next parent (open-loop)</text>')

# column headers
hdr = [(LABEL, "PARENT (chapter)"), (GROUND, "c1 GROUND"), (DRAFT, "c2 DRAFT ¶"),
       (VGATE, "c3 GATE"), (DERIVE, "c4 DERIVE GRAPHIC"), (RGATE, "c5 GATE")]
for (x, w), label in hdr:
    s.append(f'<text x="{x+8}" y="178" font-size="12" font-family="monospace" fill="#8595B5" letter-spacing="0.5">{esc(label)}</text>')

# lanes
for i, b in enumerate(BEATS):
    y = TOP + i * LANE_H
    cy = y + LANE_H / 2
    accent = COLORS[i]
    if i % 2 == 0:
        s.append(f'<rect x="40" y="{y-6}" width="{W-80}" height="{LANE_H-8}" rx="14" fill="#0f1730" fill-opacity="0.5"/>')
    bh = LANE_H - 30
    by = y + 4
    # label
    s.append(box(LABEL[0], by, LABEL[1], bh, "#161F38", accent, 0.7))
    s.append(f'<rect x="{LABEL[0]}" y="{by}" width="6" height="{bh}" rx="3" fill="{accent}"/>')
    s.append(f'<text x="{LABEL[0]+22}" y="{cy-8}" font-size="18" font-weight="700" fill="#E8EEF9">{b["n"]} {esc(b["name"])}</text>')
    s.append(f'<text x="{LABEL[0]+22}" y="{cy+14}" font-size="12" font-family="monospace" fill="{accent}">{esc(b["role"])}</text>')
    # c1 ground
    s.append(box(GROUND[0], by, GROUND[1], bh, "#121A2E", "#22D3EE", 0.32))
    s.append(multiline(GROUND[0]+16, y+44, b["ground"], 12.5))
    # c2 draft
    s.append(box(DRAFT[0], by, DRAFT[1], bh, "#121A2E", "#22D3EE", 0.32))
    s.append(multiline(DRAFT[0]+16, y+44, b["draft"], 12.5))
    # c3 gate
    s.append(box(VGATE[0], by, VGATE[1], bh, "#10231c", "#34D399", 0.6))
    s.append(multiline(VGATE[0]+VGATE[1]/2, cy-6, "VOICE +\nFAITH  ⟲", 12, "#bff0d8", "middle", 16, "600"))
    # c4 derive
    s.append(box(DERIVE[0], by, DERIVE[1], bh, "#1a1320", "#FB7185", 0.5))
    s.append(f'<text x="{DERIVE[0]+16}" y="{y+34}" font-size="11.5" font-family="monospace" fill="#FB7185" letter-spacing="0.5">{esc(b["kind"])}</text>')
    s.append(multiline(DERIVE[0]+16, y+56, b["derive"], 12.5))
    # c5 gate
    s.append(box(RGATE[0], by, RGATE[1], bh, "#10231c", "#34D399", 0.6))
    s.append(multiline(RGATE[0]+RGATE[1]/2, cy-6, "RELE-\nVANCE  ⟲", 12, "#bff0d8", "middle", 16, "600"))
    # c6 transition
    s.append(box(TRANS[0], by, TRANS[1], bh, "#16120a", "#FBBF24", 0.45))
    s.append(multiline(TRANS[0]+16, cy-2, b["trans"], 12.5, "#f0d79a"))

    # intra-lane arrows
    s.append(arrow(GROUND[0]+GROUND[1], cy, DRAFT[0], cy, "#22D3EE", "aCyan"))
    s.append(arrow(DRAFT[0]+DRAFT[1], cy, VGATE[0], cy, "#22D3EE", "aCyan"))
    s.append(arrow(VGATE[0]+VGATE[1], cy, DERIVE[0], cy, "#8595B5", "aMute"))
    s.append(arrow(DERIVE[0]+DERIVE[1], cy, RGATE[0], cy, "#FB7185", "aPink"))
    s.append(arrow(RGATE[0]+RGATE[1], cy, TRANS[0], cy, "#FB7185", "aPink"))
    # refine loops (gate back one box)
    s.append(f'<path d="M{VGATE[0]+20} {by+bh} C {DRAFT[0]+DRAFT[1]-40} {by+bh+18}, {DRAFT[0]+60} {by+bh+18}, {DRAFT[0]+40} {by+bh}" fill="none" stroke="#34D399" stroke-width="1.5" stroke-dasharray="4 3" marker-end="url(#aMute)"/>')
    s.append(f'<path d="M{RGATE[0]+20} {by+bh} C {DERIVE[0]+DERIVE[1]-40} {by+bh+18}, {DERIVE[0]+60} {by+bh+18}, {DERIVE[0]+40} {by+bh}" fill="none" stroke="#34D399" stroke-width="1.5" stroke-dasharray="4 3" marker-end="url(#aMute)"/>')

    # linked-list handoff: transition -> next parent label
    if i < len(BEATS) - 1:
        ny = TOP + (i+1) * LANE_H + 4
        s.append(f'<path d="M{TRANS[0]+TRANS[1]-10} {by+bh} C {W-30} {by+bh+40}, {W-30} {ny-40}, {LABEL[0]+LABEL[1]+10} {ny+10}" fill="none" stroke="#FBBF24" stroke-opacity="0.55" stroke-width="2" stroke-dasharray="2 5" marker-end="url(#aAmber)"/>')

s.append(f'<text x="50" y="{H-26}" font-size="11" font-family="monospace" fill="#5C6A8C">chapter-deck/design/children.svg — suggested per-beat children. skeleton constant (c1–c7), content specialized. green ⟲ = fail-closed refine. amber = open-loop to next parent.</text>')
s.append('</svg>')

open("/mnt/projects/dev/chapter-deck/design/children.svg", "w").write("\n".join(s))
print("wrote children.svg")
