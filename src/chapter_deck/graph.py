"""chapter-deck first-test flow as a LangGraph.

Structure (matches design/architecture.png + children.png):
  linked list of parent chapter nodes, each with gated child steps, run as TWO PASSES:
    PASS 1 (text model):  ground -> draft -> voice+faithfulness gate (1 refine)   per chapter
    [swap point]          logical model swap text->visual (NOT executed in first test)
    PASS 2 (spec derive): derive graphic spec -> relevance gate (1 refine)         per chapter
  then assemble -> transcript.md + deck.json

First-test honesty: PASS 2 produces the REAL content-derived diagram SPEC (the exact input a
FLUX render consumes). It does NOT fake an image — GPU image render is the next, separate stage
that requires swapping vLLM off the 4090.
"""
from __future__ import annotations
import json, pathlib
from typing import TypedDict
from langgraph.graph import StateGraph, START, END

from . import llm
from .spine import BEATS, STYLE


class DeckState(TypedDict, total=False):
    idea: str
    chapters: list   # one dict per beat, accumulates fields across passes


# ---------- PASS 1 children (text) ----------
def _ground(idea: str, beat: dict, evidence: dict | None):
    """Return (allowed_facts_text, sources). Grounded in CITED web research when available;
    no invention. Sources carried through to deck.json + the review PDF."""
    ev = (evidence or {}).get(beat["id"])
    if ev and ev.get("claims"):
        lines, srcs = [], []
        for c in ev["claims"]:
            val = f"  [{c['value']}]" if c.get("value") else ""
            lines.append(f"- {c['fact']}{val}  (src: {c.get('source_name','')})")
            srcs.append({"name": c.get("source_name", ""), "url": c.get("source_url", "")})
        return "ALLOWED FACTS — cite-grounded; use ONLY these specifics:\n" + "\n".join(lines), srcs
    # no evidence pack for this beat: stay general, mark unsourced (fail-closed downstream)
    txt = llm.chat(
        "Research assistant. Give only GENERAL, non-numeric framing — no invented specifics.",
        f"Video idea: {idea}\nChapter '{beat['name']}' ({beat['role']}): {beat['ground_focus']}.\n"
        f"3-4 general bullets, NO numbers, NO product names, NO studies.",
        max_tokens=250, temperature=0.3,
    )
    return txt, []


def _draft(idea: str, beat: dict, ground: str, prev_hook: str) -> str:
    cont = f"\nThe previous chapter ended on this open loop, pay it off then continue: \"{prev_hook}\"" if prev_hook else ""
    return llm.chat(
        f"{STYLE}\nYou write one chapter of narration at a time.",
        f"Video idea: {idea}\n\nWrite the '{beat['name']}' chapter ({beat['role']}).\n"
        f"Intent: {beat['draft_intent']}.\n\n{ground}{cont}\n\n"
        f"HARD RULE: use ONLY the allowed facts above. Do NOT invent or alter any number, percentage, "
        f"dollar amount, product/company name, or study. If you lack a specific, speak generally — "
        f"never fabricate one. Write 2-4 spoken sentences, end with ONE open-loop line into the next "
        f"chapter. Output only the narration.",
        max_tokens=320, temperature=0.6,
    )


def _voice_faith_gate(beat: dict, ground: str, draft: str) -> dict:
    return llm.chat_json(
        "You are a strict fact-checker and editor. Default to FAIL when unsure.",
        f"ALLOWED FACTS (the only permitted specifics):\n{ground}\n\nNarration:\n{draft}\n\n"
        f"Style target: {STYLE}\n\nReturn JSON: {{\"pass\": bool, \"voice\": 0-1, \"faithful\": 0-1, "
        f"\"uncited\": [list every number, %, $ figure, product/company name, or study in the "
        f"narration NOT supported by the allowed facts], \"feedback\": \"one sentence\"}}. "
        f"Set pass=false if 'uncited' is non-empty or it reads like hype/AI-slop.",
        max_tokens=300,
    )


# ---------- PASS 2 children (visual spec) — C4 model ----------
def _derive_graphic(beat: dict, draft: str) -> dict:
    return llm.chat_json(
        "You model systems with the C4 model (Simon Brown). Derive a C4 diagram FROM the narration only.",
        f"Narration:\n{draft}\n\nBuild a C4 {beat['c4_level']}-level diagram: {beat['c4_view']}.\n"
        f"Identify the people and software systems/containers/components the narration mentions and "
        f"how they relate.\nReturn JSON: {{\"title\": str, \"level\": \"{beat['c4_level']}\", "
        f"\"elements\": [{{\"id\": \"e1\", \"name\": str, "
        f"\"type\": \"person|system|external|container|component\", \"technology\": str, \"description\": str}}], "
        f"\"relationships\": [{{\"from\": \"e1\", \"to\": \"e2\", \"label\": str, \"technology\": str}}]}}. "
        f"3-6 elements. Use 'person' for human actors (e.g. doctors, patients), 'system' for whole "
        f"products/services, 'external' for third parties, 'container'/'component' for parts of one "
        f"system. Every name and relationship MUST come from the narration; 'technology' may be \"\".",
        max_tokens=650,
    )


def _relevance_gate(draft: str, spec: dict) -> dict:
    return llm.chat_json(
        "You verify a C4 diagram depicts the narration. Be strict about groundedness.",
        f"Narration:\n{draft}\n\nC4 spec:\n{json.dumps(spec)}\n\n"
        f"Return JSON: {{\"pass\": bool, \"relevance\": 0-1, \"feedback\": \"one sentence\"}}. "
        f"Fail if any element name, type, or relationship is not supported by the narration.",
        max_tokens=200,
    )


# ---------- node factories ----------
def make_text_node(i: int, beat: dict, evidence: dict | None):
    def node(state: DeckState):
        chapters = state["chapters"]
        ch = chapters[i]
        prev_hook = chapters[i - 1].get("open_loop", "") if i > 0 else ""
        ground, sources = _ground(state["idea"], beat, evidence)
        draft = _draft(state["idea"], beat, ground, prev_hook)
        verdict = _voice_faith_gate(beat, ground, draft)
        for _ in range(2):  # fail-closed: refine until no uncited specifics (bounded)
            if verdict.get("pass", False):
                break
            note = f"Remove/replace these uncited items: {verdict.get('uncited')}. {verdict.get('feedback','')}"
            draft = _draft(state["idea"], beat, ground + f"\n\nEDITOR (must fix): {note}", prev_hook)
            verdict = _voice_faith_gate(beat, ground, draft)
        ch.update(ground=ground, sources=sources, draft=draft, text_gate=verdict,
                  open_loop=draft.strip().split(".")[-2].strip() + "." if "." in draft else draft)
        print(f"  [pass1] {beat['id']} {beat['name']:9} voice={verdict.get('voice')} faithful={verdict.get('faithful')} "
              f"pass={verdict.get('pass')} uncited={len(verdict.get('uncited',[]))} srcs={len(sources)}")
        return {"chapters": chapters}
    return node


def make_visual_node(i: int, beat: dict):
    def node(state: DeckState):
        chapters = state["chapters"]
        ch = chapters[i]
        spec = _derive_graphic(beat, ch["draft"])
        verdict = _relevance_gate(ch["draft"], spec)
        if not verdict.get("pass", False):  # one bounded refine
            spec = _derive_graphic(beat, ch["draft"] + f"\n\n(focus the diagram: {verdict.get('feedback','')})")
            verdict = _relevance_gate(ch["draft"], spec)
        ch.update(graphic_spec=spec, relevance_gate=verdict)
        print(f"  [pass2] {beat['id']} {beat['name']:9} kind={spec.get('kind')} relevance={verdict.get('relevance')} pass={verdict.get('pass')}")
        return {"chapters": chapters}
    return node


def swap_point(state: DeckState):
    print("  [swap] logical model-swap point text->visual (first test: vLLM stays resident, no FLUX render)")
    return {}


def make_assemble(outdir: pathlib.Path):
    def assemble(state: DeckState):
        outdir.mkdir(parents=True, exist_ok=True)
        chapters = state["chapters"]
        # transcript
        lines = [f"# {state['idea']}\n"]
        for ch in chapters:
            lines.append(f"\n## {ch['name']} — {ch['role']}\n\n{ch['draft']}\n")
        (outdir / "transcript.md").write_text("\n".join(lines))
        # deck manifest (the handoff to render / FLUX)
        deck = {"idea": state["idea"], "style": STYLE, "chapters": [
            {"id": c["id"], "name": c["name"], "role": c["role"],
             "narration": c["draft"], "graphic_spec": c.get("graphic_spec"),
             "sources": c.get("sources", []),
             "gates": {"text": c.get("text_gate"), "relevance": c.get("relevance_gate")}}
            for c in chapters]}
        (outdir / "deck.json").write_text(json.dumps(deck, indent=2))
        print(f"  [assemble] wrote {outdir/'transcript.md'} and {outdir/'deck.json'}")
        return {}
    return assemble


def build_graph(outdir: pathlib.Path, evidence: dict | None = None):
    g = StateGraph(DeckState)
    text_ids = [f"text_{b['id']}" for b in BEATS]
    vis_ids = [f"vis_{b['id']}" for b in BEATS]
    for i, b in enumerate(BEATS):
        g.add_node(text_ids[i], make_text_node(i, b, evidence))
        g.add_node(vis_ids[i], make_visual_node(i, b))
    g.add_node("swap", swap_point)
    g.add_node("assemble", make_assemble(outdir))

    g.add_edge(START, text_ids[0])
    for a, b in zip(text_ids, text_ids[1:]):
        g.add_edge(a, b)
    g.add_edge(text_ids[-1], "swap")
    g.add_edge("swap", vis_ids[0])
    for a, b in zip(vis_ids, vis_ids[1:]):
        g.add_edge(a, b)
    g.add_edge(vis_ids[-1], "assemble")
    g.add_edge("assemble", END)
    return g.compile()
