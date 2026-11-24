# OVERSTUDY — flow audit

The `ux-flow` skill asks, for each core journey, how it could be simpler and
clearer, and measures friction as actual steps against the ideal. This is that
audit for OVERSTUDY, done against the code (`story.cpp`, `main.cpp`, `ui.cpp`) and
against captures, not against a browser.

Friction is counted in player actions: a tap, a walk, a key press.

| Journey | Ideal | Actual | Friction |
|---|---|---|---|
| Start the game | 1 | 4 taps | Title, disclaimer, developer note, prologue card |
| Resume a save | 1 | 2 (Continue, then a tap) | Scene restarts from its first step |
| Read a scene of 10 lines | 10 | 10 taps | None — one tap per line |
| Answer one worksheet question | 1 | 2–3 (move cursor, tap line) | Cursor movement is per-line, not free |
| Pick a choice | 1 | 1 | None |
| Read the marks | tap | ~4 taps | Result cards are separate steps with holds |
| Quit mid-scene | — | — | Not possible by design |

## Findings

### F1 — Keyboard could not reach CONTINUE (fixed)
The title has two entries. Before this pass, Space/Enter always started a NEW
GAME regardless of selection, and there was no way to move a selection with the
keyboard, so a returning player on a keyboard could only start over. Fixed: the
title keeps a selection (`g_titleSel`), Up/Down/Tab/W/S move it, Space/Enter
activate it, the pointer sets it, and the drawn button highlights the selection.
The disabled CONTINUE cannot be selected when no save exists.

### F2 — Four taps before the game starts (accepted)
Title → disclaimer → developer note → prologue card. The framing is deliberate
(the book, the content warning, the author's note). The only cheap win would be
auto-advancing the developer note; that would hide the one page that tells the
player what the game is about. Kept.

### F3 — Continue replays the scene from its first step (accepted, documented)
Saves are written at safe scene boundaries, so a player who quits 25 steps into
the 30-step `day18_results` scene replays those steps. This is a consequence of
the no-pause, no-restart design in `design/COURT-VERDICT.md`; adding mid-scene
checkpoints would let a player skip a beat by quitting. Kept, and mentioned in
the save note in `AGENTS.md`.

### F4 — The study cursor is not free-range (accepted)
The answer is a ruled line on the worksheet, so the cursor moves between lines,
not by dragging. It is one extra action per question on some beats (move, then
tap) and it is the entire point of the minigame: the answer is written on a line.

### F5 — Result cards cost three taps (accepted)
`day18_results` has four cards. Each is a held step and each needs a tap. It is
the scene where the player most wants to keep reading, so the taps are not felt
as friction, but it is the longest tap chain in the game outside Part 2.

## Duplicated paths and information

- **Two ways to advance a line** (tap anywhere, Space/Enter) — one action, two
  bindings. Not redundancy: a touch player has no keyboard and a keyboard player
  has no pointer. Kept.
- **Two ways to start** (mouse click, keyboard) — both now route through the same
  selection, so they cannot disagree.
- **Three places that display the day** (`DAY n` cards, the HUD clock in study
  scenes, the marks card) — each shows a different fact (date, clock, score), so
  this is not duplication. There is no HUD clock outside study scenes by design:
  guidance is by light, not by text.
- **Settings** appear only as two three-step keys with no menu. There is nothing
  to duplicate.

## What was measured, not assumed

- Step counts per scene and total (409 steps, 145 lines, 19 study beats,
  10 choices) come from parsing `story.cpp`.
- `--auto 520 a` reaches 19 scenes; `--auto 520 b` the same. Both exit clean.
- The title capture shows NEW GAME highlighted and CONTINUE enabled with a save
  present (`recordings/sweep/r_2.png`).
