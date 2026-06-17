# chapter-deck — build plan

Turn the research into a buildable flow. **Honest framing:** this is an *evidence-aligned*
flow, not an "engagement-maximising" one. The research refuted every fixed count/ordering
rule, so the flow **enforces what verified** (platform mechanics) + **bakes in the one
heuristic that survived** (open loops at boundaries) + **leaves what didn't verify to the
author** (count, ordering). It refuses to fabricate an optimum it can't support.

Each rule below is tagged with its evidence tier:
`[HARD]` = Google/YouTube primary docs (high confidence) · `[SOFT]` = survived 3-vote
verification, vendor-sourced (medium) · `[AUTHOR]` = no optimum in data → author decides.

---

## 0. Architecture (matches the 8 HARD rules + "outputs are graph nodes")

```
data/<video>.json ─▶ LangGraph ───────────────────────────────────────────────▶ build/<video>/
                       │                                                            ├─ ch01.html … chNN.html   (left visual per chapter)
   load_deck ─▶ validate_mechanics ─▶ [ ch_01 ▸ ch_02 ▸ … ▸ ch_N ] ─▶ emit_youtube ─▶ render ─▶ assemble
                       │  (HARD gate,        one NODE per chapter             │          │          │
                       │   fail closed)      = the user's structure           │          │          └─ deck.json (manifest)
                       │                                                       │          └─ description.txt + keymoments.jsonld
                       └─ DeckState carries the CONSTANT face cam + brand, injected into every chapter
```

- **LangGraph-first.** The flow IS the graph; helpers are called from nodes, never standalone scripts.
- **node = chapter.** Chapter nodes are added *dynamically* from the input list, wired linearly
  `ch_01→…→ch_N` in author order. This is literally the structure you specified.
- **face cam = deck constant.** Defined once in `DeckState`, injected into every chapter spec; chapter nodes never mutate it.
- **Idempotent + resumable.** Each chapter node is pure (`input → spec`); render is content-hash cached so re-runs are no-ops. Checkpointer on by default.
- **Fail closed.** `validate_mechanics` is a hard gate — invalid timing → graph halts with a typed error, never a "best effort" render.

---

## 1. Contracts & schema  (`src/chapter_deck/state.py`, `schema.py`)

```python
class BrandSpec(TypedDict):       # deck-level, constant
    wordmark: str                 # "▸ realtimedata · data architecture"
    palette: dict[str, str]       # l0..l5 accent ramp (from the example CSS vars)
    fonts: dict[str, str]

class FaceCamSpec(TypedDict):     # the CONSTANT right region
    name: str                     # lower-third name  e.g. "Travis"
    role: str                     # "· building in public"
    source: str | None            # path to talking-head clip → Remotion <OffthreadVideo>

class LeftVisual(TypedDict):      # the per-chapter UNIQUE visual
    kind: Literal["stack","flow","compare","callout","custom"]   # extensible registry
    title: str                    # on-canvas chapter title
    spec: dict                    # kind-specific payload (e.g. stack = layers[]+nodes[])

class ChapterInput(TypedDict):    # AUTHORED per-video, in data/<video>.json
    id: str                       # "ch01"
    title: str                    # [HARD] searchable, topic-distinct (surfaces in SERP key moments)
    start_s: int                  # [HARD] seconds; ch1 must be 0; ascending; ≥10s to next
    left_visual: LeftVisual       # [AUTHOR] unique per chapter
    hook: str                     # [SOFT] open-loop line carried across the boundary

class ChapterSpec(TypedDict):     # EMITTED by each chapter node (render-ready)
    id: str; index: int
    header: dict                  # {wordmark, chapter_label "ch.02 · <title>"}
    timestamp: str                # "00:02:15" derived from start_s
    left_visual: LeftVisual
    hook: str
    face_cam: FaceCamSpec         # injected deck constant (same object every chapter)

class DeckState(TypedDict):
    video_id: str; brand: BrandSpec; face_cam: FaceCamSpec
    chapters_in: list[ChapterInput]      # author order — NOT reordered by us [AUTHOR]
    specs: list[ChapterSpec]             # accumulated outputs
    errors: list[str]
```

JSON Schema (`schema.py`) validates `data/<video>.json` on load — fail closed on missing/extra fields.

---

## 2. The HARD gate  (`nodes/validate.py`)  `[HARD]`

`validate_mechanics(state)` enforces YouTube's documented floor — chapters won't render on
YouTube otherwise:
- **≥ 3 chapters** (else no chapters feature at all).
- **first `start_s == 0`** (must anchor at 00:00).
- **strictly ascending** `start_s`.
- **each chapter ≥ 10 s** long (gap to next ≥ 10).
- titles non-empty & unique.

Any violation → append to `errors`, route to `END` with a clear message. No silent fixups.

---

## 3. Chapter nodes  (`nodes/chapter.py`, added dynamically in `graph.py`)

`build_graph(deck)` reads the validated input and **adds one node per chapter**:
```python
for i, ch in enumerate(deck["chapters_in"]):
    g.add_node(ch["id"], make_chapter_node(ch, i))   # closure binds this chapter's data
g.add_edge("validate_mechanics", chapters[0])
for a, b in pairwise(chapter_ids): g.add_edge(a, b)  # linear, author order
g.add_edge(chapters[-1], "emit_youtube")
```
Each chapter node is pure: resolves `left_visual` + `hook` + injects the constant `face_cam`
→ appends one `ChapterSpec`. No model call needed in v1 (specs are authored); the `kind`
registry leaves room to *generate* a visual from the transcript later (README option c).

---

## 4. Output nodes (outputs are graph NODES, not side scripts)

- **`emit_youtube`** `[HARD]` → writes `description.txt` (the `00:00 Title` timestamp block,
  ascending, copy-paste ready) **and** `keymoments.jsonld` (schema.org `VideoObject` +
  `Clip`/`hasPart` so Search shows creator key moments, which override Google's auto-guess).
- **`render`** → generalises the example HTML into a Jinja2 template
  (`layout/chapter.html.j2`): the hardcoded `STACK` becomes `left_visual.spec`, header/
  timestamp/lower-third become slots. Emits one `chNN.html` per chapter + reuses the SVG
  wire/packet animation. Content-hash cached.
- **`assemble`** → `deck.json` manifest (ordered chapters, timings, asset paths) — the single
  handoff object a Remotion composition (or the live OBS overlay) consumes.

The **open loop** `[SOFT]` is first-class: `hook` rides in every `ChapterSpec`, rendered as the
boundary tease in the overlay and available to the script/voiceover layer. (Avoids the
"stay tuned every time" over-tease the source flagged.)

---

## 5. Validate on N>1 real videos  (NO OVERFITTING)

Build **two genuinely different** `data/*.json` decks — e.g. the realtimedata architecture
talk *and* a different-shaped video (a build-in-public update with non-stack visuals: `flow`,
`compare`). Flow must produce valid output for both with **zero code changes** — only data
differs. This is the acceptance bar, not a single happy-path demo.

---

## 6. What we deliberately do NOT build  (honesty gates)

- ❌ No hardcoded "optimal" chapter count — refuted (0-3). Count is author input.
- ❌ No imposed ordering (front-load / save-best-for-last) — refuted. We walk author order.
- ❌ No "this maximises engagement" claim or fake retention scores — unverified; would be green theater.
- ❌ No simulated render/preview — real HTML out or an explicit "not wired" state.

---

## Build phases (each ends green & runnable)

| # | Phase | Deliverable | Done when |
|---|-------|-------------|-----------|
| 1 | Contracts | `state.py`, `schema.py` + 1 real `data/realtimedata.json` | schema validates the real deck |
| 2 | HARD gate | `nodes/validate.py` + unit tests | rejects 00:00/ascending/≥10s/≥3 violations, passes valid |
| 3 | Graph + chapter nodes | `graph.py`, `nodes/chapter.py` | `invoke` yields N ordered `ChapterSpec`s with constant face cam |
| 4 | YouTube outputs | `nodes/emit_youtube.py` | valid description block + JSON-LD, mechanics-correct |
| 5 | Renderer | `layout/chapter.html.j2`, `nodes/render.py` | per-chapter HTML matches the example look, data-driven |
| 6 | Assemble | `nodes/assemble.py` → `deck.json` | one manifest consumable downstream |
| 7 | N>1 validation | 2nd unlike `data/*.json` | both decks render clean, no code changes |
| 8 | (later) Remotion | composition reading `deck.json` | face=`<OffthreadVideo>`, left build reveals on transcript |

Stack: Python 3.12, `langgraph`, `pydantic`/`jsonschema`, `jinja2`. Reuses the existing
example HTML/CSS/JS verbatim as the render base. New deps minimal.
