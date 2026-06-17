"""Apply the chapter-deck overlay to an EXISTING video: chapter its timestamped transcript,
derive a C4 diagram per chapter grounded in what was actually said, then composite the template
(footage RIGHT, C4 diagram LEFT, swapping at chapter timecodes) into an MP4 via ffmpeg.

Usage: python -m chapter_deck.video_overlay <run_dir> <video_path>
  (run_dir must already contain segments.json from transcribe_vid.py)
"""
from __future__ import annotations
import json, subprocess, sys, pathlib, re

from . import llm
from .graph import _relevance_gate
from .render import c4_dot

CANVAS_W, CANVAS_H, FPS = 1920, 1080, 30
# left diagram region / right camera region (≈60:40, like the original template)
LX, LY, LW, LH = 40, 130, 1050, 870
RX, RY, RW, RH = 1130, 130, 760, 760
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
WORDMARK = "realtimedata · the architect's notebook"


def chapter(segments: list) -> list:
    listing = "\n".join(f"{i}\t{s['start']:.0f}s\t{s['text']}" for i, s in enumerate(segments))
    res = llm.chat_json(
        "You segment a spoken transcript into a few coherent TOPIC chapters for an explainer video.",
        f"Numbered transcript segments (idx, start, text):\n{listing}\n\n"
        f"Group consecutive segments into 4-6 topic chapters. Return JSON: "
        f"{{\"chapters\": [{{\"title\": \"3-5 word topic\", \"start_idx\": int}}]}}. "
        f"First start_idx MUST be 0; start_idx strictly ascending; each chapter a genuine topic shift.",
        max_tokens=500,
    )
    chs = sorted(res["chapters"], key=lambda c: c["start_idx"])
    out = []
    for j, c in enumerate(chs):
        s0 = c["start_idx"]
        s1 = chs[j + 1]["start_idx"] if j + 1 < len(chs) else len(segments)
        text = " ".join(segments[k]["text"] for k in range(s0, s1))
        out.append({"title": c["title"].strip(), "start": segments[s0]["start"],
                    "end": segments[s1 - 1]["end"], "text": text})
    return out


def _derive_once(ch: dict, note: str = "") -> dict:
    return llm.chat_json(
        "You model what a transcript chapter explains using the C4 model (Simon Brown). "
        "Derive the diagram FROM the chapter text only — never invent.",
        f"Chapter '{ch['title']}'. Transcript:\n{ch['text']}\n\n"
        f"Pick the most fitting C4 level (Context/Container/Component) for what is described. "
        f"Return JSON: {{\"title\": str, \"level\": \"Context|Container|Component\", "
        f"\"elements\": [{{\"id\": \"e1\", \"name\": str, "
        f"\"type\": \"person|system|external|container|component\", \"technology\": str, \"description\": str}}], "
        f"\"relationships\": [{{\"from\": \"e1\", \"to\": \"e2\", \"label\": str, \"technology\": str}}]}}. "
        f"3-6 elements. Use 'person' for human roles mentioned, 'system'/'container'/'component' for "
        f"concepts, tools, or stages he describes. Every name/relationship MUST come from the chapter text.{note}",
        max_tokens=650,
    )


def derive_c4(ch: dict) -> dict:
    spec = _derive_once(ch)
    verdict = _relevance_gate(ch["text"][:1500], spec)
    for _ in range(2):  # fail-closed refine until the diagram is grounded in the chapter
        if verdict.get("pass"):
            break
        spec = _derive_once(ch, f"\n\nFIX (must): {verdict.get('feedback','')} — keep ONLY elements and "
                                f"relationships explicitly present in the chapter text.")
        verdict = _relevance_gate(ch["text"][:1500], spec)
    spec["_relevance"] = verdict
    return spec


def render_diagram(spec: dict, out_png: pathlib.Path):
    dot = out_png.with_suffix(".dot")
    dot.write_text(c4_dot(spec))
    subprocess.run(["dot", "-Tpng", "-Gdpi=200", str(dot), "-o", str(out_png)], check=True)


# ---------- knowledge-graph modality: a CUMULATIVE concept graph that grows across chapters ----------
def derive_kg(text: str, prior: list) -> dict:
    pri = ", ".join(sorted(set(prior))[:40]) or "(none yet)"
    return llm.chat_json(
        "You build a knowledge graph of CONCEPTS and their RELATIONSHIPS from a transcript chapter, "
        "in the speaker's own terms. Never invent.",
        f"Concepts already on the graph (link to these when the speaker connects ideas): {pri}\n\n"
        f"Chapter transcript:\n{text}\n\n"
        f"Return JSON: {{\"concepts\": [\"label\", ...], \"relationships\": "
        f"[{{\"from\": \"label\", \"to\": \"label\", \"rel\": \"1-3 word relation\"}}]}}. "
        f"4-8 concepts, each a 1-4 word noun phrase the speaker actually used. Relationships may link new "
        f"concepts to each other OR to already-on-graph concepts. Everything grounded in the chapter text.",
        max_tokens=600,
    )


def render_kg(nodes: dict, edges: list, current: int, out_png: pathlib.Path):
    def esc(s): return str(s).replace('"', '\\"')
    L = ["digraph KG {",
         'graph [bgcolor="#0B1020", overlap=false, splines=true, sep="+12", K=0.85, pad=0.4];',
         'node [shape=ellipse, style="filled", fontname="Helvetica", fontsize=13, margin="0.13,0.07"];',
         'edge [fontname="Helvetica", fontsize=10, arrowsize=0.65, penwidth=1.2];']
    for n in nodes.values():
        if n["chapter"] == current:  # this chapter's new concepts: bright
            L.append(f'"{n["id"]}" [label="{esc(n["label"])}", fillcolor="#173a5e", color="#5B8DEF", '
                     f'fontcolor="#FFFFFF", penwidth=2.6];')
        else:                         # earlier concepts: present but dimmed
            L.append(f'"{n["id"]}" [label="{esc(n["label"])}", fillcolor="#10192e", color="#33415e", '
                     f'fontcolor="#8fa0c2", penwidth=1.0];')
    for a, b, rel, _ in edges:
        hot = nodes[a]["chapter"] == current or nodes[b]["chapter"] == current
        col, fc = ("#5B8DEF", "#cdd8f0") if hot else ("#33415e", "#6b7a99")
        L.append(f'"{nodes[a]["id"]}" -> "{nodes[b]["id"]}" [label="{esc(rel)}", color="{col}", fontcolor="{fc}"];')
    L.append("}")
    dot = out_png.with_suffix(".dot"); dot.write_text("\n".join(L))
    subprocess.run(["dot", "-Kneato", "-Tpng", "-Gdpi=140", str(dot), "-o", str(out_png)], check=True)


def build_kg(run_dir: pathlib.Path, chapters: list):
    vis = run_dir / "visuals"; vis.mkdir(parents=True, exist_ok=True)
    nodes, edges = {}, []
    norm = lambda l: re.sub(r"\s+", " ", str(l).strip().lower())

    def add(lbl, i):
        k = norm(lbl)
        if k and k not in nodes:
            nodes[k] = {"id": f"n{len(nodes)}", "label": str(lbl).strip(), "chapter": i}
        return k

    for i, ch in enumerate(chapters):
        spec = derive_kg(ch["text"], [n["label"] for n in nodes.values()])
        for c in spec.get("concepts", []):
            add(c, i)
        for r in spec.get("relationships", []):
            a, b = add(r.get("from", ""), i), add(r.get("to", ""), i)
            if a and b and a != b:
                edges.append((a, b, str(r.get("rel", "")).strip(), i))
        render_kg(nodes, edges, i, vis / f"{ch['id']}_kg.png")
        print(f"  {ch['id']} kg: {len(nodes)} total concepts, {len(edges)} relationships")
    return nodes, edges


def _dt(text: str) -> str:
    return re.sub(r"[':]", " ", text).replace("\\", "")


def composite(run_dir: pathlib.Path, video: str, chapters: list, dur: float, suffix: str = "_diagram"):
    vis = run_dir / "visuals"
    inputs = ["-i", video]
    for ch in chapters:
        inputs += ["-loop", "1", "-i", str(vis / f"{ch['id']}{suffix}.png")]

    # camera region as a framed card (16:9, YouTube-native), vertically centered in the right column
    camw = RW
    camh = int(round(RW * 9 / 16))
    camx = RX
    camy = (CANVAS_H - camh) // 2
    fc = [f"color=c=0x0B1020:s={CANVAS_W}x{CANVAS_H}:r={FPS}:d={dur+1:.0f}[bg]",
          # bounding box: filled backing panel + accent border framing the video
          f"[bg]drawbox=x={camx-14}:y={camy-14}:w={camw+28}:h={camh+28}:color=0x121A2E@1:t=fill,"
          f"drawbox=x={camx-14}:y={camy-14}:w={camw+28}:h={camh+28}:color=0x2b3a5c:t=3,"
          f"drawbox=x={camx-2}:y={camy-2}:w={camw+4}:h={camh+4}:color=0x5B8DEF@0.5:t=2[bgp]",
          f"[0:v]scale={camw}:{camh},setsar=1[cam]",
          f"[bgp][cam]overlay={camx}:{camy}[base0]"]
    cur = "base0"
    for i, ch in enumerate(chapters):
        idx = i + 1  # ffmpeg input index (0 is video)
        nxt = f"v{i}"
        fc.append(f"[{idx}:v]scale={LW}:{LH}:force_original_aspect_ratio=decrease[d{i}]")
        fc.append(f"[{cur}][d{i}]overlay=x={LX}+({LW}-overlay_w)/2:y={LY}+({LH}-overlay_h)/2:"
                  f"enable='between(t,{ch['start']:.2f},{ch['end']:.2f})'[{nxt}]")
        cur = nxt
    # header: static wordmark + per-chapter title (changes on swap)
    fc.append(f"[{cur}]drawtext=fontfile={FONT_B}:text='▸ {_dt(WORDMARK)}':fontcolor=0x8595B5:"
              f"fontsize=26:x={LX}:y=48[wm]")
    cur = "wm"
    for i, ch in enumerate(chapters):
        nxt = f"h{i}"
        title = _dt(f"ch.{i+1:02d}  {ch['title']}")
        fc.append(f"[{cur}]drawtext=fontfile={FONT_B}:text='{title}':fontcolor=0xE8EEF9:fontsize=34:"
                  f"x={LX}:y=84:enable='between(t,{ch['start']:.2f},{ch['end']:.2f})'[{nxt}]")
        cur = nxt

    out = run_dir / "overlay.mp4"
    cmd = ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(fc),
           "-map", f"[{cur}]", "-map", "0:a:0?", "-c:v", "libx264", "-preset", "medium",
           "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac",
           "-movflags", "+faststart", "-shortest", str(out)]  # faststart = progressive streaming
    (run_dir / "ffmpeg_cmd.txt").write_text(" ".join(cmd))
    print("[composite] running ffmpeg…")
    subprocess.run(cmd, check=True)
    print(f"[composite] -> {out}")
    return out


def composite_shorts(run_dir: pathlib.Path, video: str, chapters: list, dur: float, suffix: str = "_diagram"):
    """Vertical 9:16 Shorts cut (1080x1920): TOP half = footage (cover-cropped), BOTTOM half =
    the chapter's illustration (suffix selects modality: _diagram=C4, _kg=knowledge graph)."""
    W, H, TOP = 1080, 1920, 960
    bx, by, bw, bh = 40, 1015, 1000, 855  # bottom illustration region
    vis = run_dir / "visuals"
    inputs = ["-i", video]
    for ch in chapters:
        inputs += ["-loop", "1", "-i", str(vis / f"{ch['id']}{suffix}.png")]
    fc = [f"color=c=0x0B1020:s={W}x{H}:r={FPS}:d={dur+1:.0f}[bg]",
          # top: cover-crop the landscape footage to fill the top half
          f"[0:v]scale={W}:{TOP}:force_original_aspect_ratio=increase,crop={W}:{TOP},setsar=1[cam]",
          f"[bg][cam]overlay=0:0[c0]",
          # divider line + translucent top strip for the wordmark
          f"[c0]drawbox=x=0:y={TOP-4}:w={W}:h=6:color=0x5B8DEF@0.85:t=fill,"
          f"drawbox=x=0:y=0:w={W}:h=52:color=0x0B1020@0.55:t=fill,"
          f"drawbox=x={bx-10}:y={by-8}:w={bw+20}:h={bh+18}:color=0x1E2A45:t=2[base0]"]
    cur = "base0"
    for i, ch in enumerate(chapters):
        idx = i + 1
        nxt = f"v{i}"
        fc.append(f"[{idx}:v]scale={bw}:{bh}:force_original_aspect_ratio=decrease[d{i}]")
        fc.append(f"[{cur}][d{i}]overlay=x={bx}+({bw}-overlay_w)/2:y={by}+({bh}-overlay_h)/2:"
                  f"enable='between(t,{ch['start']:.2f},{ch['end']:.2f})'[{nxt}]")
        cur = nxt
    fc.append(f"[{cur}]drawtext=fontfile={FONT_B}:text='▸ {_dt(WORDMARK)}':fontcolor=0xC9D4EC:"
              f"fontsize=24:x=28:y=15[wm]")
    cur = "wm"
    for i, ch in enumerate(chapters):
        nxt = f"h{i}"
        title = _dt(f"ch.{i+1:02d}  {ch['title']}")
        fc.append(f"[{cur}]drawtext=fontfile={FONT_B}:text='{title}':fontcolor=0xE8EEF9:fontsize=40:"
                  f"x=(w-text_w)/2:y={TOP+22}:enable='between(t,{ch['start']:.2f},{ch['end']:.2f})'[{nxt}]")
        cur = nxt
    out = run_dir / "overlay_shorts.mp4"
    cmd = ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(fc),
           "-map", f"[{cur}]", "-map", "0:a:0?", "-c:v", "libx264", "-preset", "medium",
           "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart",
           "-shortest", str(out)]
    print("[shorts] running ffmpeg (1080x1920)…")
    subprocess.run(cmd, check=True)
    print(f"[shorts] -> {out}")
    return out


def main():
    run_dir = pathlib.Path(sys.argv[1]); video = sys.argv[2]
    segments = json.loads((run_dir / "segments.json").read_text())
    dur = segments[-1]["end"]
    mode = sys.argv[3] if len(sys.argv) > 3 else ""
    if mode in ("recompose", "shorts", "shorts_kg"):  # reuse verified chapters
        chapters = json.loads((run_dir / "chapters.json").read_text())
        if mode == "shorts_kg":
            build_kg(run_dir, chapters)                       # cumulative knowledge graph per chapter
            composite_shorts(run_dir, video, chapters, dur, suffix="_kg")
        elif mode == "shorts":
            composite_shorts(run_dir, video, chapters, dur)
        else:
            composite(run_dir, video, chapters, dur)
        return
    print(f"[chapter] {len(segments)} segments, {dur:.0f}s")
    chapters = chapter(segments)
    (run_dir / "visuals").mkdir(parents=True, exist_ok=True)
    for i, ch in enumerate(chapters):
        ch["id"] = f"ch{i+1}"
        spec = derive_c4(ch)
        ch["spec"] = spec
        render_diagram(spec, run_dir / "visuals" / f"{ch['id']}_diagram.png")
        rel = spec.get("_relevance", {})
        print(f"  {ch['id']} [{ch['start']:6.1f}-{ch['end']:6.1f}] {ch['title'][:34]:34} "
              f"level={spec.get('level')} rel={rel.get('relevance')} pass={rel.get('pass')}")
    (run_dir / "chapters.json").write_text(json.dumps(
        [{k: v for k, v in c.items() if k != "spec"} | {"spec": c["spec"]} for c in chapters], indent=2))
    composite(run_dir, video, chapters, dur)


if __name__ == "__main__":
    main()
