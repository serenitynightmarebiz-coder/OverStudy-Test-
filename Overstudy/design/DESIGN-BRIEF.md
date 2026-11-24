# OVERSTUDY — design brief (the two open problems)

This is a *design* brief, not a build brief. The build constraints and verify
commands are in `HANDOFF-PROMPT.md` — read that first if you are going to touch
code. This file is about deciding what the game should do, which is the open
question right now.

Read `design/DESIGN-REVIEW.md` and `design/COURT-VERDICT.md` before answering.
The verdict is binding: no pause menu, no quit-to-title, no restart-scene, and
the 24 verbatim narrative blocks are untouchable.

---

## Art pipeline — GLB only

Every visual asset in this game must be a **`.glb` file on disk**. This is a hard
requirement, not a preference.

- **No procedural geometry in C++.** Rooms, furniture, characters and set dressing
  are authored as GLB and loaded at runtime. `src/world/rooms.cpp` currently builds
  rooms from `Gfx::Box()` primitives — that is the legacy path being retired.
- **No CPU-baked vertex colour.** The old `Gfx::Shade()` falloff is legacy. Lighting
  must come from the engine's lit shader over real GLB meshes.
- **Design work must specify GLB deliverables.** When you decide a mechanic, say
  which models it needs, their dimensions, and their pivot. A mechanic that needs
  new art is not designed until that art is named.

The model inventory is `design/MODEL-PLAN.md` (~141 unique meshes) and the room
dimensions are `rooms.json` (13 rooms, real metre dimensions taken from the current
`Shell()` calls). Use those numbers; do not invent new ones.

Migration order matters: the engine must bind the lit shader and load room GLBs
*before* GLB rooms are generated, or the rooms will render flat and unlit. That
migration is tracked separately from this design brief.

---

## Where the game is now

The study minigame was just reworked so it is no longer the same 4-choice quiz
every night. Answers are ruled lines on a worksheet with a pen cursor, and the
night escalates:

| Night | What already happens |
|---|---|
| 1 | plain page, no pressure, verbatim (the "peaceful" rule) |
| 2 | words decay into gibberish |
| 3+ | the clock runs faster — 2 + (night-2)*0.9 minutes per real second |
| 4+ | the page text fades out after ~6s of reading |
| any | blank-outs at low focus snap the cursor back to line 0 |

Two meters exist: `G.focus` and `G.friends`. Choices move them in opposite
directions (skip study: -10 focus / +15 friends; continue: +8 focus / -12 friends).

---

## Problem 1 — nights 4 and 5 have pressure but no new verb

Everything above is *pressure*. None of it is a *new thing the player does*.
Night 1 and night 5 ask for the same action — pick a line — only night 5 asks for
it faster, with less text and a cursor that jumps.

The design doc's own standard is that late-game corruption should be "a
recognisable corruption of something the player already understands." Right now
it is a recognisable corruption of something the player already *does*, which is
weaker: it reads as the same task with the difficulty slider up.

**The question:** what should the player *do* on night 5 that they cannot do on
night 1, using only what already exists in the scene (a page, a pen, a clock,
a question)?

Constraints on any answer:

- It must be teachable by night 2 without new UI, or it fails the "teach before
  you punish" rule.
- It must not add a menu, a button, or a new screen — the fiction is one desk.
- It should cost the player something they can name afterwards.

Some directions that fit the existing parts, to argue with rather than adopt:

- **Inverted recall.** The page shows the answer and the question is missing.
  The player must write the question. Same input, reversed meaning.
- **The pen stops obeying.** The cursor drifts toward the wrong line and the
  player has to fight it. Turns a choice into a contest.
- **Answering from the previous page.** The current page is blank; the answer is
  on the page he just finished, which is gone. Forces memory of *his own* prior
  answers rather than the text in front of him.
- **The clock wins.** At some point the page closes regardless of input, and the
  player has to decide what to spend the remaining seconds on. Triage, not recall.

Pick one, justify it against the doc's standard, and say what the player feels.

---

## Problem 2 — `friends` is set but never read

`G.friends` is written by two choices and read by nothing. So the "skip study"
trade is currently theatre: the branch changes, the meter moves, nothing reacts.

**The trap to avoid:** the obvious fix — make the ending check `friends` — turns
it into a score. If a high `friends` value is clearly better, the player learns
to maximise it and the trade collapses back into a correct answer. The choice
stops being a cost and becomes an optimisation.

**The question:** what should `friends` *do* such that both a high and a low
value are defensible, and neither is simply "the good ending"?

Useful properties to design toward:

- **Different, not better.** High friends and low friends should produce endings
  that are equally true and differently painful.
- **Asymmetric information.** Friends could change what the player *knows* rather
  than what happens — e.g. a scene reads differently because someone told him
  something, or because nobody did.
- **Late cost.** The most honest version is that friends pays off exactly when it
  is too late to have both, which is the game's whole subject.

Also worth deciding: should `friends` be visible in the HUD? `focus` currently
is. Hiding `friends` makes the trade invisible and therefore free; showing it
makes the trade explicit and possibly too game-like. Argue it.

---

## What to deliver

1. A chosen mechanic for night 5, in one paragraph, plus the night-2 teaching beat
   that sets it up.
2. A chosen role for `friends`, with the specific scenes or ending text it touches.
3. A short note on what you rejected and why — the reasoning is more useful than
   the answer, because the next session will have to defend it.
4. No code. A narrative-designer sub-agent can implement the text; the build
   constraints are in `HANDOFF-PROMPT.md`.
