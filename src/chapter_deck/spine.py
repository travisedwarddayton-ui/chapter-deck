"""The narrative spine — derived from architects-notebook ep01. The STRUCTURE is fixed and
reusable; CONTENT comes from the idea. Each beat carries the per-beat child specialization
shown in design/children.png."""

# Style seed grounded in ep01's real positioning (DESCRIPTION.txt). This is a placeholder for
# the full learned profile (the future learn_style node over Videos/transcripts/ + ep01).
STYLE = (
    "Voice: 'Architect's Notebook' — a senior data architect (15 years, enterprise) teaching one "
    "hard-won lesson, compressed. No hype, no slop, no filler. Plain, declarative, authoritative. "
    "Short punchy sentences. Concrete over abstract. Earns claims from experience, not buzzwords."
)

# Every beat's diagram uses the C4 model (Simon Brown). c4_level picks the zoom; c4_view tells the
# derive step which actors/systems to surface. Narrative beats use a Context-level framing of the
# topic-as-system; FIX = Container; EVIDENCE = Component. Elements always traced to the narration.
BEATS = [
    {"id": "ch1", "name": "HOOK", "role": "The Take",
     "ground_focus": "one hard, surprising, TRUE fact about the topic that sets stakes",
     "draft_intent": "a cold-open provocation that sets the stakes; no preamble, no channel intro",
     "c4_level": "Context", "c4_view": "the actors and the system at stake (who is affected, what system threatens or helps them)"},
    {"id": "ch2", "name": "THESIS", "role": "Core claim",
     "ground_focus": "the single central concept this episode teaches, plus its definition",
     "draft_intent": "state the one core claim plainly and name it",
     "c4_level": "Context", "c4_view": "the core system the claim is about and the people it serves"},
    {"id": "ch3", "name": "CONTEXT", "role": "Problem / stakes",
     "ground_focus": "how the topic fails or is misunderstood today, and the mechanism of failure",
     "draft_intent": "explain why it breaks today and the mechanism behind it",
     "c4_level": "Context", "c4_view": "the current/broken system and the actors strained by it"},
    {"id": "ch4", "name": "REFRAME", "role": "The pivot",
     "ground_focus": "the contrasting mental model that flips how the viewer sees the problem",
     "draft_intent": "flip the viewer's frame with the pivot insight",
     "c4_level": "Context", "c4_view": "the system re-cast under the new frame — same actors, new relationships"},
    {"id": "ch5", "name": "FIX", "role": "Approach",
     "ground_focus": "the concrete architecture or method that solves it, and its components",
     "draft_intent": "lay out the solution and its parts",
     "c4_level": "Container", "c4_view": "the solution's containers/services and how they connect (the money shot)"},
    {"id": "ch6", "name": "EVIDENCE", "role": "Demo / proof",
     "ground_focus": "one concrete worked example with real specifics that proves it works",
     "draft_intent": "walk the concrete example and show it working",
     "c4_level": "Component", "c4_view": "the components of the proven workflow and the data/flow between them"},
    {"id": "ch7", "name": "PAYOFF", "role": "CTA",
     "ground_focus": "the single durable takeaway and a subtle, value-led call to action",
     "draft_intent": "recap the lesson and land the takeaway",
     "c4_level": "Context", "c4_view": "the end-state system the viewer should build, and their place in it"},
]
