"""The video-overlay operation as a LangGraph — so it is repeatable, idempotent and resumable.

    transcribe -> chapter -> illustrate -> compose -> host

Each node is idempotent (skips when its artifact already exists unless state['force']), so re-running
the graph on a video repeats the operation cheaply and resumes where it left off. Wraps the proven
functions in video_overlay.py (outputs are graph nodes, not side scripts).

Modality: 'kg' (cumulative knowledge graph — concept relationships) or 'c4' (system diagrams).
Formats:  'wide' (16:9) and/or 'shorts' (9:16 vertical).

Run:  PYTHONPATH=src python -m chapter_deck.video_graph <video> [kg|c4] [wide,shorts]
"""
from __future__ import annotations
import json, os, re, subprocess, pathlib
from typing import TypedDict
from langgraph.graph import StateGraph, START, END

from . import video_overlay as vo

ROOT = pathlib.Path("/mnt/projects/dev/chapter-deck")
HOST = pathlib.Path("/home/deathstar/Videos/chapter-deck/host")
WHISPER_PY = "/mnt/projects/dev/whisper-env/bin/python"
TAILNET_URL = "https://deathstar.tail944d3b.ts.net/"


class VideoState(TypedDict, total=False):
    video: str
    run_dir: str
    modality: str          # 'kg' | 'c4'
    formats: list          # subset of ['wide', 'shorts']
    force: bool
    segments: list
    chapters: list
    dur: float
    outputs: dict          # {f"{fmt}": path}


def _run(rd) -> pathlib.Path:
    return pathlib.Path(rd)


def n_transcribe(state: VideoState):
    rd = _run(state["run_dir"]); seg = rd / "segments.json"
    if state.get("force") or not seg.exists():
        rd.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "HF_HOME": "/mnt/projects/cache/huggingface"}
        subprocess.run([WHISPER_PY, "-m", "chapter_deck.transcribe_vid", state["video"], str(seg)],
                       check=True, env=env)
    segments = json.loads(seg.read_text())
    print(f"[transcribe] {len(segments)} segments")
    return {"segments": segments, "dur": segments[-1]["end"]}


def n_chapter(state: VideoState):
    rd = _run(state["run_dir"]); cj = rd / "chapters.json"
    if not state.get("force") and cj.exists():
        chapters = json.loads(cj.read_text())
    else:
        chapters = vo.chapter(state["segments"])
        for i, ch in enumerate(chapters):
            ch["id"] = f"ch{i+1}"
        cj.write_text(json.dumps(chapters, indent=2))
    print(f"[chapter] {len(chapters)} chapters")
    return {"chapters": chapters}


def n_illustrate(state: VideoState):
    rd = _run(state["run_dir"]); vis = rd / "visuals"; vis.mkdir(parents=True, exist_ok=True)
    mod = state.get("modality", "kg")
    suffix = "_kg" if mod == "kg" else "_diagram"
    chapters = state["chapters"]
    have = all((vis / f"{c['id']}{suffix}.png").exists() for c in chapters)
    if state.get("force") or not have:
        if mod == "kg":
            vo.build_kg(rd, chapters)                      # cumulative concept graph (gated inside)
        else:
            for ch in chapters:                             # per-chapter C4 (fail-closed relevance)
                spec = vo.derive_c4(ch)
                vo.render_diagram(spec, vis / f"{ch['id']}_diagram.png")
    print(f"[illustrate] modality={mod} ({suffix}) ready")
    return {}


def n_compose(state: VideoState):
    rd = _run(state["run_dir"]); mod = state.get("modality", "kg")
    suffix = "_kg" if mod == "kg" else "_diagram"
    outputs = dict(state.get("outputs", {}))
    for fmt in state.get("formats", ["shorts"]):
        out = rd / ("overlay.mp4" if fmt == "wide" else "overlay_shorts.mp4")
        tagged = rd / f"{fmt}_{mod}.mp4"
        if not state.get("force") and tagged.exists():
            outputs[fmt] = str(tagged); continue
        (vo.composite if fmt == "wide" else vo.composite_shorts)(rd, state["video"], state["chapters"], state["dur"], suffix=suffix)
        out.replace(tagged)                                 # stable, modality-tagged name
        outputs[fmt] = str(tagged)
        print(f"[compose] {fmt}/{mod} -> {tagged.name}")
    return {"outputs": outputs}


def n_host(state: VideoState):
    HOST.mkdir(parents=True, exist_ok=True)
    rid = _run(state["run_dir"]).name.replace("run_", "")
    links = {}
    for fmt, path in state.get("outputs", {}).items():
        dst = HOST / f"{rid}_{fmt}_{state.get('modality','kg')}.mp4"
        subprocess.run(["cp", path, str(dst)], check=True)
        links[fmt] = TAILNET_URL + dst.name
    # serve is idempotent (already running points at HOST dir)
    subprocess.run(["tailscale", "serve", "--bg", str(HOST)], check=False)
    print(f"[host] {TAILNET_URL}")
    for f, u in links.items():
        print(f"   {f}: {u}")
    return {"outputs": {**state.get("outputs", {}), "_urls": links}}


def build_video_graph():
    g = StateGraph(VideoState)
    g.add_node("transcribe", n_transcribe)
    g.add_node("chapter", n_chapter)
    g.add_node("illustrate", n_illustrate)
    g.add_node("compose", n_compose)
    g.add_node("host", n_host)
    g.add_edge(START, "transcribe")
    g.add_edge("transcribe", "chapter")
    g.add_edge("chapter", "illustrate")
    g.add_edge("illustrate", "compose")
    g.add_edge("compose", "host")
    g.add_edge("host", END)
    return g.compile()


def main():
    import sys
    video = sys.argv[1]
    modality = sys.argv[2] if len(sys.argv) > 2 else "kg"
    formats = sys.argv[3].split(",") if len(sys.argv) > 3 else ["shorts"]
    slug = re.sub(r"[^a-z0-9]+", "", pathlib.Path(video).stem.lower())
    run_dir = str(ROOT / "data" / f"run_{slug}")
    app = build_video_graph()
    final = app.invoke({"video": video, "run_dir": run_dir, "modality": modality, "formats": formats},
                       {"recursion_limit": 50})
    print("\nURLS:", json.dumps(final.get("outputs", {}).get("_urls", {}), indent=2))


if __name__ == "__main__":
    main()
