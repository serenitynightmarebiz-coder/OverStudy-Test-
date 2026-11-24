# OVERSTUDY — user journey catalog

The `ux-paths` skill reads a codebase and writes the realistic journeys a user can
actually take through it. That is what this file is. It is generated from
`Overstudy/src/story/story.cpp` (the 26 scenes and their 409 steps), not from what
the game is meant to be, and every journey names the command that proves it still
runs.

The whole story is 409 steps: 145 spoken lines, 19 study minigames, 10 choices,
22 timed holds. A first-time player taps through roughly 330 of those in one
sitting (25–40 minutes); the two Part 2 branch pairs account for the rest.

Two journeys are walk-to-a-place journeys, not tap journeys: the rooftop walk on
day 47 and the hallway walk on day 18 are the only beats where the player must
physically cross a room before the story continues. Everything else is read,
answer, or choose.

## Short journeys (single feature)

### J1 — Notice a hallucination (day 10)
New player. Reading the Day 10 card in the study. A person is standing in the
corner; the next line says it is gone; the line after explains it away.
- Start: scene 22 `day5to11`, step 18 (`DAY 10` card).
- Checkpoints: a figure is on screen on the "There is someone standing…" line;
  it is gone on the "You look up…" line; no figure reappears within the scene.
- Friction to watch: the figure must be inside the frame, not behind the camera.
- Prove it: `OV_STEP=19 --shot 22 60`, then `look_at_image`.

### J2 — Answer a worksheet line under time pressure
Any study beat (19 across the story). The clock runs, focus drains, the answer is
a ruled line on the sheet.
- Start: scene 6 `day1_study`.
- Checkpoints: cursor moves between lines; tap writes the answer; a blank-out
  costs the question (`G.marksLost += 3`).
- Friction to watch: hit-boxes must sit on the drawn lines.
- Prove it: `--auto 120 a` and grep `logs/game-*.log` for `STUDY`.

### J3 — Choose a cost, not a branch
Scene 5 `day1_choice` is the first of 11 choices. Every option costs focus or
friends; none is free.
- Checkpoints: both options visible; the choice applies `ApplyChoiceCost`.
- Prove it: `--auto 200 b` (picks B everywhere) reaches the same scene count.

### J4 — Survive the day-47 rooftop walk
The only walk-or-die beat. The story ends on a cut mid-word.
- Start: scene 20 `day47`.
- Checkpoints: parapet edge readable from the spawn; `WalkTo` target reachable
  without clipping the parapet; the cut lands on "jum-".
- Prove it: `--shot 20 120`.

### J5 — Read the marks
Scene 16 `day18_results` prints the result card. It is the one scene with four
cards, and the only one where the player can see what the study beats did.
- Checkpoints: marks match `G.studyRes`; FAIL path is reachable.

### J6 — Change brightness or volume
The only two settings. Three fixed steps each, persisted in the save.
- Checkpoints: F1/F2 change exposure immediately; F3/F4 change volume; both
  survive a save/load.
- Prove it: `--shot 4 30` before and after (exposure delta shows in mean luminance).

## Long journeys (end to end)

### J7 — Full playthrough, A path
`--auto 520 a` → 19 scenes, no errors. Covers prologue → days 1–18 → Part 2 →
confession → day 40 → day 47 → book.

### J8 — Full playthrough, B path
`--auto 520 b`. Must reach the same scene count; if it does not, a `Choice`
branch has a dead index.

### J9 — Continue from a save
Quit on day 12, relaunch, continue. Expect: the saved scene is restored, the
study state is reconstructed, brightness/volume are preserved.
- Known limit: transient study state is rebuilt, not restored (COURT-VERDICT).

### J10 — Open the game for the first time
Title (the book) → disclaimer → developer note → prologue. Three taps of text
before the first room, which is the deliberate cost of the framing.

## What is not a journey
There is no pause menu, no quit-to-title, no restart-scene. Those are narrative
escape hatches and the story is about having no exit — see
`Overstudy/design/COURT-VERDICT.md`. Do not add them.
