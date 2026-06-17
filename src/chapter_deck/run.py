"""First-test runner: idea -> LangGraph -> transcript.md + deck.json (graphic specs).
Usage: PYTHONPATH=src python -m chapter_deck.run "<idea>"
"""
from __future__ import annotations
import sys, re, json, pathlib, time

from .graph import build_graph
from .spine import BEATS

ROOT = pathlib.Path("/mnt/projects/dev/chapter-deck")


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48]


def main():
    idea = sys.argv[1] if len(sys.argv) > 1 else "How to make money using AI in 2026 for doctors"
    evidence_path = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
    evidence = json.loads(evidence_path.read_text()) if evidence_path and evidence_path.exists() else None
    outdir = ROOT / "data" / f"run_{slug(idea)}"
    print(f"IDEA: {idea}\nOUT:  {outdir}\nEVIDENCE: {evidence_path if evidence else 'none (ungrounded)'}\n")
    chapters = [dict(id=b["id"], name=b["name"], role=b["role"]) for b in BEATS]
    app = build_graph(outdir, evidence)
    t0 = time.time()
    app.invoke({"idea": idea, "chapters": chapters}, {"recursion_limit": 100})
    print(f"\nDONE in {time.time()-t0:.0f}s — {outdir}")


if __name__ == "__main__":
    main()
