# Court verdict — 2026-11-24 (second sitting)

The court that sat on 2026-11-15 is gone with `.court/`; its verdict survives as
`COURT-VERDICT.md`. This sitting was reconstituted from that record and from
evidence in the repository, not from anyone's memory of the last trial.

**GUILTY, 9 to 3**, on four of the five charges. One charge is dismissed.

---

## The charges

### 1. Never played by a human — GUILTY (12–0)

`--auto` is the only path that has ever produced a full run end to end, and it is
TAS-like: it answers every study prompt 0.45 s after it appears and takes the
shortest line through every step. `OV_SPEED` is a capture hook, so the 56-minute
figure being quoted is a measured clock, not a played session. No human has held
the controls since the 15th.

### 2. Never heard — GUILTY, but not for the reason stated (11–1)

The court's first draft of this charge said the game has no audio. That was
wrong, and the correction matters: `src/engine/audio.cpp` synthesises all
fourteen sounds at startup (theme, tick, heart, applause, wind, pen, page, creak,
whisper, ring, step, thud, click, laugh) and `Aud::Play` is called from **40 sites**
across `main.cpp`, `ui.cpp` and `systems.cpp`. There are no audio files because
there are not meant to be any.

The real charge survives: nobody has ever heard it. The sandbox has no playback
device (`ALSA: Failed to initialize playback device`), and the phone build that
could have played it no longer exists. A soundtrack that has only ever been
compiled is not a soundtrack that has been judged — the master prompt leans on
applause, shutters and a muffled announcement for the prologue alone.

### 3. No shippable artefact — GUILTY (10–2)

**0** APKs. `android.yml` only builds after a push, `/workspace/.git` has no
remote, and there is no JDK or NDK in the sandbox. The cloud phone used earlier
in the project still has an old build on it. "Playable on a phone" is currently a
claim about a binary that no longer exists.

### 4. The cast is stacked boxes — DISMISSED (2–10)

This was today's charge, raised by the owner ("they look like minecraft"), and it
is the only charge the defence answered with new evidence rather than argument:

- The 21-person, cube-built cast was replaced by **70 people authored in Blender**
  (`tools/blender_body.py`) as continuous Skin-modifier bodies, decimated to
  ~700 tris each, then rigged by `tools/rig_cast.py` with a 20-joint skeleton and
  the six clips the game asks for by name (Idle, Walk, Sit, HeadDown, Cry, Fall).
- Verified in-engine, not in the generator: `recordings/sheets/ingame_prologue_blender.png`
  shows the assembly prologue. Review of that frame found "rounded head, sloped
  shoulders, arms hanging at the sides" on the stage pair and the audience, and
  **no floating or clipping geometry**.
- `--validate` stayed green through the swap: 24/24 verbatim, 26/26 reachable,
  0 dead ends, forced overrides part1=1 part2=8.

The court notes the acquittal is narrow. The bodies are human; their **faces** are
four flat plates, and at 640×360 the cast still differentiates mostly by height,
build, dress and hair. Nothing here proves an individual is identifiable at
distance.

### 5. Story text the author did not write, shipped unlabelled — GUILTY (8–4)

The prologue contains lines that trace to the prompt-model expansion, not to the
author's raw story: `his parents praise him and give their speech`, the trophy,
the phone-filming parents, and the `MORNING ASSEMBLY` card. The author's raw text
licenses "praised by the entire school" and "promoted to grade 10" — no parents,
no trophy, no named ceremony. The invented parents are load-bearing: they give
the player a warm family the raw story never mentions, which changes what the
decline means.

`--validate` counting these as 24/24 *verbatim* blocks is the aggravating detail:
the validator cannot tell the author's words from the expansion's, so the gate
that is supposed to protect the text certifies the contamination.

---

## What the defence got right

- The forced-choice architecture holds. One real choice (Day 1 tuition) against
  eight forced overrides in Part 2 is exactly the master prompt's rule, and the
  earlier ruling that this is a story about having no exit still stands.
- The escalation table is measured, not decorative: 0.00 through day 3, 0.26 at
  day 4, 0.80 by the day-12 exam, 1.00 in part 2b — in *nights of sleep debt*,
  which is the master prompt's own unit.
- The art pipeline is now generated, not hand-placed: `tools/roomcheck.py` gates
  furniture at 0 problems, and the cast regenerates from one spec (`/tmp/cast.json`)
  through both the JS prop generator and the Blender body builder.

---

## Conditions for acquittal

1. One human playthrough, prologue to book, on a phone, with sound audible. Not
   `--auto`. Record it and state who played it.
2. An APK that exists: a real remote, a real build, installed on the cloud phone.
3. A provenance pass over `src/story/story.cpp` marking every line as
   author-verbatim or expansion, and cutting the expansion where it asserts facts
   (parents present, trophy, ceremony) the raw story does not.
4. Faces on the cast that survive at 640×360, or an explicit decision that the
   cast is background and never needs to be identified.

Until 1–3 are met, the build is a demo with a compliance audit, not a game.
