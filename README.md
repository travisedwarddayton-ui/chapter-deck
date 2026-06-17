# chapter-deck

A LangGraph that produces a **chaptered video overlay**: one node per chapter, each
chapter renders a **unique visual on the left**, while the **face cam on the right is a
constant** shared across the whole video.

The example HTML (`layout/_example_chapter.html`, the architecture-overlay Travis sent)
is the **render target for a single chapter** — the seed we generalise from. It is NOT
the engine; it is the look the engine must reproduce per chapter.

## The model

```
              ┌────────── chapter graph (LangGraph) ──────────┐
   video  ──▶ │  ch.01  ─▶  ch.02  ─▶  ch.03  ─▶ … ─▶ ch.N    │ ──▶ assembled overlay track
              └───────────────────────────────────────────────┘
                  │           │           │
              visual_01   visual_02   visual_03      ← left side: UNIQUE per chapter
                  └───────────┴───────────┴── shared FACE CAM (right side: CONSTANT)
```

- **node = chapter.** Each chapter is a node in the graph. Walking the graph = walking
  the video's chapter timeline in order.
- **left = unique visual.** Every chapter node owns its own visual spec (a diagram, a
  stack, a flow — whatever that chapter is about). No two chapters share a left visual.
- **right = constant.** The face-cam region is defined once at the deck level and is
  identical in every chapter. Chapters never touch it.

## Layout contract (from the example)

The example fixes the layout the engine must honour:

- 16:9 (and 9:16 short) frame, two coexisting regions the whole time.
- **left region** = the swappable diagram canvas (the part that is per-chapter).
- **right region** = the persistent camera feed + lower-third (the constant).
- header shows `wordmark · <topic>` and `ch.NN · <chapter title>` — these change per chapter.
- Remotion target: the feed becomes `<OffthreadVideo>`; the left build reveals against
  the transcript.

## Structure (scaffold — NOT yet implemented)

```
src/chapter_deck/
  state.py          # DeckState: deck-level constants (face cam, brand) + chapter list + cursor
  graph.py          # builds the LangGraph: one node per chapter, linear ch.01→ch.N
  chapters/         # one module per chapter; each exposes its unique left-visual spec
layout/
  _example_chapter.html   # the render target for a single chapter (Travis's overlay)
data/                     # per-video chapter definitions + rendered output land here
```

> Status: directories + this design only. No node logic written yet — deliberately, so we
> don't repeat content-engine's all-stubs-presented-as-working trap. Logic lands once the
> two open decisions below are settled.

## Open decisions (blocking real build)

1. **What does a chapter node DO?** Three honest options:
   - (a) **emit a chapter overlay spec** (JSON: header + left-visual definition) that a
     renderer turns into the HTML/Remotion frame — graph stays pure data, render is downstream.
   - (b) **render the chapter's HTML/frames itself** inside the node (heavier nodes).
   - (c) **generate the left visual** from the chapter's transcript/topic via a model,
     then emit the spec.
   Recommendation: **(a) now, grow toward (c)** — keep nodes emitting specs; add a
   generation step later. Clean, idempotent, testable.

2. **What drives chapter boundaries / switch timing?** transcript timecodes, a hand-authored
   chapters file, or manual cue. (Carried over from earlier — still unanswered.)
