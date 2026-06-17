"""Render stage for a chapter-deck run.

Phase A (vLLM up):  per chapter, synthesize a FLUX concept-art prompt FROM the narration; and
                    render the content-bound graphic_spec as a precise on-brand SVG -> PNG (no GPU).
Phase B (swap):     free the 4090 (kill vLLM), load FLUX.1-dev nf4, render one concept still per
                    chapter from its prompt, restart vLLM. (ep01 render_concepts.py pattern.)

Run under broll-poc/.venv (torch+diffusers). PYTHONPATH=src.
Usage: python -m chapter_deck.render <run_dir>
"""
from __future__ import annotations
import json, os, pathlib, subprocess, sys, textwrap, time
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

from . import llm
from .spine import STYLE

MODEL = pathlib.Path("/mnt/projects/dev/broll-poc/models/FLUX.1-dev")
VLLM_CMD = ("/mnt/projects/dev/local-llm-server/.venv/bin/python "
            "/mnt/projects/dev/local-llm-server/.venv/bin/vllm serve "
            "cyankiwi/Qwen3-30B-A3B-Instruct-2507-AWQ-4bit --host 0.0.0.0 --port 8000 "
            "--quantization compressed-tensors --dtype auto --gpu-memory-utilization 0.90 "
            "--max-model-len 16384 --served-model-name qwen3-30b")
ART = ("dark deep teal and navy background, glowing warm gold and soft cream accents, cinematic "
       "volumetric lighting, premium minimalist editorial concept illustration, elegant high detail "
       "3d render aesthetic, subtle film grain, centered hero composition, "
       "no text, no words, no letters, no captions, no labels, no typography")
N, STEPS, GUID, W, H = 1, 30, 3.5, 1344, 768
PAL = ["#5B8DEF", "#22D3EE", "#2DD4BF", "#34D399", "#FBBF24", "#FB7185", "#a78bfa"]


def log(m): print(m, flush=True)


# ---------- Phase A1: concept prompt from narration (vLLM up) ----------
def concept_prompt(narration: str, brief: str) -> str:
    body = llm.chat(
        "You write concept-art prompts for an explainer video. Visual metaphor only, NEVER literal text.",
        f"Narration:\n{narration}\n\nVisual brief: {brief}.\nWrite ONE vivid concept-art prompt "
        f"(a single image, metaphorical, no text/labels) that captures this chapter's idea. "
        f"40-70 words, comma-separated visual phrases only.",
        max_tokens=180, temperature=0.7,
    )
    return body.replace("\n", " ").strip() + ", " + ART


# ---------- Phase A2: C4 diagram from the content-bound spec, via graphviz dot (no GPU) ----------
# brand-adapted but recognizable C4 element styling: (fill, border, stereotype tag)
C4_STYLE = {
    "person":    ("#16335c", "#5B8DEF", "&#171;Person&#187;"),
    "system":    ("#173a5e", "#4f9be0", "&#171;Software System&#187;"),
    "external":  ("#262c3a", "#8595B5", "&#171;External System&#187;"),
    "container": ("#14324d", "#438DD5", "&#171;Container&#187;"),
    "component": ("#122a40", "#85BBF0", "&#171;Component&#187;"),
}


def _h(s: str) -> str:
    return str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _brwrap(s: str, n: int) -> str:
    return "<br/>".join(_h(line) for line in textwrap.wrap(str(s or ""), n)) or " "


def c4_dot(spec: dict) -> str:
    lvl = spec.get("level", "Context")
    out = [
        "digraph C4 {",
        'graph [bgcolor="#0B1020", rankdir=TB, nodesep=0.55, ranksep=0.85, pad=0.5, fontname="Helvetica"];',
        f'labelloc="t"; label=<<font color="#E8EEF9" point-size="22"><b>{_h(spec.get("title",""))}</b></font>'
        f'<br/><font color="#8595B5" point-size="11">C4 model &#183; {_h(lvl)} level</font>>;',
        'node [shape=box, style="rounded,filled", fontname="Helvetica", margin="0.20,0.14"];',
        'edge [color="#5b6b8c", fontname="Helvetica", fontsize=11, fontcolor="#9fb0d0", penwidth=1.3, arrowsize=0.8];',
    ]
    for e in spec.get("elements", []):
        fill, border, tag = C4_STYLE.get(e.get("type", "system"), C4_STYLE["system"])
        tech = f'<br/><font point-size="9" color="#9fb0d0">[{_h(e["technology"])}]</font>' if e.get("technology") else ""
        desc = f'<br/><font point-size="9" color="#aab6d0">{_brwrap(e.get("description",""), 30)}</font>' if e.get("description") else ""
        label = (f'<<font point-size="9" color="#cbd5e1">{tag}</font>'
                 f'<br/><font point-size="14" color="#E8EEF9"><b>{_h(e.get("name",""))}</b></font>{tech}{desc}>')
        out.append(f'"{_h(e.get("id"))}" [label={label}, fillcolor="{fill}", color="{border}", penwidth=1.7];')
    for r in spec.get("relationships", []):
        lab = _h(r.get("label", ""))
        if r.get("technology"):
            lab += f'<br/><font point-size="9">[{_h(r["technology"])}]</font>'
        out.append(f'"{_h(r.get("from"))}" -> "{_h(r.get("to"))}" [label=<{lab or " "}>];')
    out.append("}")
    return "\n".join(out)


def _wrap(text: str, max_chars: int, max_lines: int) -> list:
    words, lines, line = str(text).split(), [], ""
    for w in words:
        if len(line) + len(w) + 1 > max_chars and line:
            lines.append(line); line = w
            if len(lines) == max_lines - 1:
                line = (line + " " + " ".join(words[words.index(w)+1:])) if False else line
        else:
            line = (line + " " + w).strip()
    if line:
        lines.append(line)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][:max_chars - 1] + "…"
    return lines


def spec_to_svg(spec: dict, accent: str) -> str:
    import math
    nodes = spec.get("nodes", [])[:6]
    edges = spec.get("edges", [])
    W2, H2, M = 1344, 768, 70
    usable = W2 - 2 * M
    cols = min(len(nodes), 3) or 1
    bw = min(384, (usable - (cols - 1) * 64) / cols)
    gap = (usable - cols * bw) / (cols - 1) if cols > 1 else 0
    bh, top, vgap = 156, 232, 76
    cx, cy = [], []
    for i in range(len(nodes)):
        r = i // cols
        row_n = min(cols, len(nodes) - r * cols)
        row_w = row_n * bw + (row_n - 1) * gap
        x0 = (W2 - row_w) / 2
        cx.append(x0 + (i - r * cols) * (bw + gap)); cy.append(top + r * (bh + vgap))

    def esc(s): return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W2}" height="{H2}" viewBox="0 0 {W2} {H2}" font-family="Arial,sans-serif">']
    s.append('<defs><radialGradient id="bg" cx="50%" cy="0%" r="100%"><stop offset="0%" stop-color="#15203a"/><stop offset="60%" stop-color="#0B1020"/><stop offset="100%" stop-color="#0B1020"/></radialGradient>')
    s.append(f'<marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{accent}"/></marker></defs>')
    s.append(f'<rect width="{W2}" height="{H2}" fill="url(#bg)"/>')
    title = esc(spec.get("title", ""))
    s.append(f'<text x="{M}" y="100" font-size="36" font-weight="700" fill="#E8EEF9">{title}</text>')
    s.append(f'<rect x="{M}" y="116" width="120" height="5" rx="2" fill="{accent}"/>')
    # edges first (with a small backing pill behind labels so they never get lost behind a node)
    for e in edges:
        try:
            a, b = int(e[0]), int(e[1]); lab = esc(e[2]) if len(e) > 2 else ""
        except Exception:
            continue
        if a >= len(nodes) or b >= len(nodes) or a == b:
            continue
        x1, y1, x2, y2 = cx[a]+bw/2, cy[a]+bh/2, cx[b]+bw/2, cy[b]+bh/2
        s.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{accent}" stroke-opacity="0.4" stroke-width="2.5" marker-end="url(#ar)"/>')
        if lab:
            mx, my = (x1+x2)/2, (y1+y2)/2
            wpx = 8.5 * len(lab) + 16
            s.append(f'<rect x="{mx-wpx/2}" y="{my-15}" width="{wpx}" height="22" rx="6" fill="#0B1020" opacity="0.82"/>')
            s.append(f'<text x="{mx}" y="{my}" font-size="15" fill="#9fb0d0" text-anchor="middle" font-family="monospace">{lab}</text>')
    # nodes (label + note both wrapped, clamped inside the box)
    cpl_label = max(8, int((bw - 44) / 12))
    cpl_note = max(10, int((bw - 44) / 7.6))
    for i, n in enumerate(nodes):
        x, y = cx[i], cy[i]
        s.append(f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="16" fill="#161F38" stroke="{accent}" stroke-opacity="0.65"/>')
        s.append(f'<rect x="{x}" y="{y}" width="6" height="{bh}" rx="3" fill="{accent}"/>')
        ll = _wrap(n.get("label", ""), cpl_label, 2)
        for li, ln in enumerate(ll):
            s.append(f'<text x="{x+24}" y="{y+40+li*26}" font-size="21" font-weight="700" fill="#E8EEF9">{esc(ln)}</text>')
        ny = y + 40 + len(ll) * 26 + 8
        for li, ln in enumerate(_wrap(n.get("note", ""), cpl_note, 4)):
            if ny + li * 21 > y + bh - 12:
                break
            s.append(f'<text x="{x+24}" y="{ny+li*21}" font-size="15" fill="#aab6d0">{esc(ln)}</text>')
    s.append(f'<text x="{M}" y="{H2-38}" font-size="17" fill="#8595B5" font-family="monospace">{esc(spec.get("caption",""))}</text>')
    s.append('</svg>')
    return "\n".join(s)


def phase_a(run_dir: pathlib.Path, deck: dict, flux: bool):
    """Render the content-bound SVG diagram per chapter (no GPU). Only synthesize FLUX concept
    prompts when flux rendering is actually requested."""
    vis = run_dir / "visuals"; vis.mkdir(parents=True, exist_ok=True)
    from .spine import BEATS
    briefs = {b["id"]: b.get("c4_view", "concept illustration") for b in BEATS}
    prompts = {}
    for i, ch in enumerate(deck["chapters"]):
        accent = PAL[i % len(PAL)]
        if ch.get("graphic_spec"):
            dot = vis / f"{ch['id']}_diagram.dot"
            dot.write_text(c4_dot(ch["graphic_spec"]))
            subprocess.run(["dot", "-Tpng", "-Gdpi=150", str(dot),
                            "-o", str(vis / f"{ch['id']}_diagram.png")], check=True)
        if flux:
            prompts[ch["id"]] = concept_prompt(ch["narration"], briefs.get(ch["id"], "concept illustration"))
        log(f"  [A] {ch['id']} {ch['name']:9} diagram.png ✓")
    if flux:
        (run_dir / "concept_prompts.json").write_text(json.dumps(prompts, indent=2))
    return prompts


def free_gpu():
    log("[swap] stopping vLLM to free the 4090…")
    subprocess.run("pkill -f 'vllm serve' ; pkill -f 'VLLM::EngineCore'", shell=True)
    import torch
    for _ in range(90):
        if torch.cuda.is_available():
            free, total = torch.cuda.mem_get_info()
            if (total - free) / 1e9 < 2.0:
                log(f"[swap] GPU free ({free/1e9:.1f}GB available)."); return
        time.sleep(2)
    log("[swap] WARNING: GPU still busy after 180s; proceeding.")


def restore_vllm():
    log("[restore] restarting vLLM (Qwen)…")
    logf = open("/tmp/vllm_restart_cdeck.log", "w")
    subprocess.Popen(VLLM_CMD, shell=True, stdout=logf, stderr=logf, start_new_session=True)
    log("[restore] vLLM relaunching in background (~1-2 min to warm).")


def phase_b(run_dir: pathlib.Path, deck: dict, prompts: dict):
    vis = run_dir / "visuals"
    free_gpu()
    import torch
    from diffusers import FluxPipeline, FluxTransformer2DModel, BitsAndBytesConfig as DiffBnb
    from transformers import T5EncoderModel, BitsAndBytesConfig as TfBnb
    log(f"[render] loading FLUX.1-dev nf4 … steps={STEPS} {W}x{H}")
    dq = DiffBnb(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16)
    tr = FluxTransformer2DModel.from_pretrained(str(MODEL), subfolder="transformer", quantization_config=dq, torch_dtype=torch.bfloat16)
    tq = TfBnb(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16)
    te2 = T5EncoderModel.from_pretrained(str(MODEL), subfolder="text_encoder_2", quantization_config=tq, torch_dtype=torch.bfloat16)
    pipe = FluxPipeline.from_pretrained(str(MODEL), transformer=tr, text_encoder_2=te2, torch_dtype=torch.bfloat16)
    pipe.vae.enable_slicing(); pipe.vae.enable_tiling(); pipe.enable_model_cpu_offload()
    t0 = time.time()
    for ci, ch in enumerate(deck["chapters"]):
        seed = 7000 + ci * 100
        gen = torch.Generator("cpu").manual_seed(seed)
        try:
            img = pipe(prompt=prompts[ch["id"]], guidance_scale=GUID, num_inference_steps=STEPS, width=W, height=H, generator=gen).images[0]
        except torch.cuda.OutOfMemoryError:
            torch.cuda.empty_cache(); gen = torch.Generator("cpu").manual_seed(seed)
            img = pipe(prompt=prompts[ch["id"]], guidance_scale=GUID, num_inference_steps=STEPS, width=1024, height=576, generator=gen).images[0]
        img.save(vis / f"{ch['id']}_concept.png")
        log(f"  [B {ci+1}/{len(deck['chapters'])}] {ch['id']} {ch['name']:9} concept.png ✓ ({(time.time()-t0)/60:.1f} min)")
    del pipe; torch.cuda.empty_cache()
    log(f"[done] FLUX render complete in {(time.time()-t0)/60:.1f} min")


def main():
    run_dir = pathlib.Path(sys.argv[1])
    deck = json.loads((run_dir / "deck.json").read_text())
    flux = os.getenv("CDECK_FLUX") == "1"   # diagrams-only by default (no GPU swap)
    log(f"=== PHASE A: content-bound SVG diagrams{' + FLUX prompts' if flux else ''} (no GPU) ===")
    prompts = phase_a(run_dir, deck, flux)
    if flux:
        log("=== PHASE B: swap to FLUX, render concept stills ===")
        try:
            phase_b(run_dir, deck, prompts)
        finally:
            restore_vllm()
    log(f"VISUALS: {run_dir/'visuals'}  (diagrams{', concept stills' if flux else ''})")


if __name__ == "__main__":
    main()
