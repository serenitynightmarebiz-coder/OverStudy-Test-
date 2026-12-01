# OVERSTUDY vs `overstudy-master-prompt.txt`

Audit date 2026-11-23. Every row was checked against the source, not against a
previous audit. Evidence is `file:line` in the shipped tree.

Two whole sections are **deliberately overridden by the project owner** and are
not counted as gaps (they are listed at the end as such):

* Section 8 "REALISTIC" art direction — replaced by the PSX/low-poly horror look
  (`design/HANDOFF-PSX.md`, `.polydev/reference/graphics/psx`), user directive.
* Section 10 "browser-first" — this is a native C++17/raylib build. Desktop and
  Android APK, no browser target, user directive.

Everything else in the prompt is in scope, including the parts the project has
already changed for other reasons.

---

## Section 12 — ACCEPTANCE CHECKLIST

| # | Requirement | Evidence | Verdict |
|---|---|---|---|
| 1 | Disclaimer word-for-word, taps to continue | `src/story/story.cpp:69` matches Section 3 exactly (one line, same words) | MATCH |
| 2 | Title screen is the book, cover reads OVER \| STUDY, warps with childish doodles, book opens on start | book rendered in `src/engine/main.cpp:944-948` (`"OVER"` / `"STUDY"` split by a spine), warp + flash every 20-30 s (`:929-935`, 220 ms flash), 6 crayon drawings in `src/engine/gfx.cpp:1008` | MATCH |
| 3 | Prologue: stage, prize, parents' speech, Simon's speech, GRADE 10, piling work montage | `story.cpp:94-110` (walk to podium, both speeches, `Card("GRADE 10")`), trophy prop on the podium (`rooms.cpp` `Scenery("trophy", 0.46, -0.62, …, y 1.06)`), montage of four weekday cards collapsing into 1:40 AM / 2:20 AM (`story.cpp:110-115`) | MATCH (fixed this session: prizes and montage were missing) |
| 4 | Day 1: scolding → A/B where A is overridden → midnight minigame completely peaceful → fatigued morning → surprise test → teacher's office → home scolding and crying | `story.cpp:120-186`; override is `Choice(..., true)` at `:139`, the only forced choice in Part 1 (`--validate` prints `forced overrides: part1=1 part2=8`); `day1_study` hallucination level `0.00` (`systems.cpp:139`); marks `Marks(94, 6)` (`:169`); staff room `day1_office`; `day1_cry` ends on the cry | MATCH |
| 5 | Day 2: gibberish text, `??:?? AM`, the faint, hard black. Day 3: quiet rest, hides it | `Card("??:??", …)` `:152` and `Card("??:?? AM", …)` `:222`; `ST_FAINT` `:226`; gibberish flag `main.cpp:304`; `day2`/`day3` hallucination `0.00` | MATCH |
| 6 | Day 4: first visual hallucinations, refused request, sneak out, warm street, caught, scolded | `day4` level `0.26` = first figure (`systems.cpp:150`), `Room(ROOM_STREET)` `:256`, return + scolding `:261-275` | MATCH |
| 7 | Day 12: exam with the literal edge vignette, name called from nowhere, blank-outs, tuition announced, A→Day 16, B→Day 18 | vignette born here (`main.cpp` `prog = 0.30f` for `day12`, base 0.10 so nothing breathes before it), audio hallucinations `day12` gap 10 s (`systems.cpp:151`), blank-out skips worksheet lines (`ui.cpp`), `Card("DAY 16")` `:297` / `Card("DAY 18")` `:320` | MATCH |
| 8 | Tuition: moving words, the four thoughts verbatim, unfazed under scolding, leave from school; Option A replays the thoughts at home | `Thought()` lines `:305-308` and `:324-327` verbatim; gibberish on the tuition book; both branches converge on the leave | MATCH |
| 9 | Day 18: -30% shown, still passed, teacher's remark, parents' loving denial + public scolding, "dedicate everything to study", END OF PART 1 card | `Marks(70, 30)` `:343`, verbatim `:344-360`, `Card("END OF PART 1", 3.4f)` `:368` | MATCH |
| 10 | Part 2: everything black and white, forced choices A LOT, confession, Day 40 FAIL, Day 47 rooftop cut mid-word at "jum-" | `G.bw` ramps to 1 in `main.cpp:1211` for scenes listed `:176-179`; 8 forced overrides in Part 2 (`--validate`); confession in the stairwell `rooms.cpp` `RoomHall`; `Card("FAIL", 3.2f)` `:437`; `"…and you jum-"` `:468` then `ST_CUT` (fade 1, `StopAll`, `main.cpp:331`) | MATCH |
| 11 | Ending: black, silence, then the title returns and the book opens, no epilogue text | `StartScene` sets `G.fade = 1` for `book` (`main.cpp:182`), `Wait(4.0f)`, `ST_BOOK` clears the fade and plays the page, then `ST_TITLE`; `book` scene has no Say/Card text at all | MATCH |
| 12 | Runs in browser on desktop and mobile, touch + mouse + keyboard, single-player, local save | Desktop native + Android NativeActivity APK (`Overstudy/android/`, CI `android.yml`), touch and mouse and keyboard all bound, one local save, no network code | DEVIATION (approved: no browser build) |

---

## Section by section

### Section 1 — the four pillars
| Pillar | Evidence | Verdict |
|---|---|---|
| Being ignored (adults talk about him, not to him) | parents' scolding staged off-camera; only two adult notices (Day 1 office `day1_office`, Day 18 remark `:350-360`) | MATCH |
| Learned helplessness (choices taken away) | exactly one override in Part 1, eight in Part 2 (`--validate` counter) | MATCH |
| Love that kills (parents are loving, not villains) | Day 18 denial is written as conviction (`:352-360`), never as sneering | MATCH |
| Childish drawings as the only stylised art | `Gfx::Doodle` — 6 crayon drawings (stick boy, house+sun, "10th grade!!", family, …), ragged jittered strokes, flashed at warps and break moments (`ST_DOODLE`, 7 uses in `story.cpp`) | MATCH |

### Section 2 — title screen
Book, spine, split cover, warp flash, two-item menu (NEW GAME / CONTINUE, the
latter showing `CONTINUE (COMPLETE)` once finished), book opens into the game.
MATCH.

### Section 3 — disclaimer
Verbatim, on black, auto-advance on tap. MATCH.

### Section 4 — prologue
Stage, podium, speeches, GRADE 10 card, prizes, montage. MATCH after this
session's fix (trophy model + four-card work montage).

### Section 5 — Part 1
Scenes 5.1-5.6, Days 2-3, 4, 12, tuition branches, Day 18: all present, verbatim
text intact (`--validate`: `verbatim blocks found: 24/24`). MATCH.

### Section 6 — Part 2
`part2`, `part2b`, `confession`, `day40`, `day47`, `book` exist and are
reachable (`reachable: 28/28 unreachable=0 deadEnds=0`). Black and white from
the first Part 2 frame, forced overrides A LOT (10 in Part 2 after the Scene
6.0 grind nights), confession on a stairwell, FAIL card, rooftop cut on the
half-word, black hold, book. MATCH.

**Scene 6.0 addition (2026-12-01, owner-sanctioned pacing work):** two grind
scenes (`day19`, `day22`, days 19-23) slot between Day 18's results and Part
2's DAY 24 breakfast - the stretch the dated scenes skipped. They escalate
existing systems only (study nights at director intensity, forced overrides
inside breakfast/class/sleep/mirror moments), per Scene 6.0's own rule:
"escalate the existing ones rather than inventing new plot". The connective
prose in those scenes and the phase-escalated hotspot texts are new authored
lines in the established voice, flagged here for the owner's review.

### Section 7 — core mechanics
| # | Mechanic | Evidence | Verdict |
|---|---|---|---|
| 1 | Day counter with harsh non-linear skips | `Card("DAY N")` 27 uses; 1→2→3→4→12→16/18→18→40→47 | MATCH |
| 2 | A/B UI + forced-override system | `Choice()` + `ApplyChoiceCost` (`ui.cpp`), override = sound sting then the option locks (`main.cpp` `ST_CHOICE` path) | MATCH |
| 3 | Study minigame: questions vs clock, draining focus, light toggle, food/water needs, gibberish, `??:??` | `ui.cpp` `UpdateStudy`/`DrawStudy` (clock at `:513`, light toggle `:442-445`, needs `:227`, `:550`), `G.study.gibberish` | MATCH |
| 4 | Hallucination director on a per-night curve | `Sys::HalluLevel` table `systems.cpp:128-153`: `0.00` Days 1-3, `0.26` Day 4, `0.46` Days 5-11, `0.80` Day 12, `0.90/1.00` Part 2 | MATCH |
| 5 | Vignette system, born at the Day 12 exam, grows to tunnel vision | `main.cpp:1255-1276` per-scene `prog` 0 → 0.30 (Day 12) → 1.00 (Day 47), breathing term, tilt and headache inputs; resting shade lowered to 0.10 this session so nothing breathes before Day 12 | MATCH (fixed) |
| 6 | Black-and-white filter for all of Part 2 | `G.bw` ramp `main.cpp:1211`, applied in `Gfx::PostUniforms` | MATCH |
| 7 | Marks tracking (94/6, 70/30, 38/62 FAIL) | `Marks()` `story.cpp:45`, uses `:169`, `:343`, `:435`; the `ST_MARKS` UI draws the drop | MATCH |
| 8 | Faint event (tilt, low-pass, hard black) | `ST_FAINT` `story.cpp:226`, tilt + fade-out in `main.cpp` | MATCH |
| 9 | Save / continue, finished save marked complete | `OVST` save in `main.cpp:73-112`, `G.completed` set when scene `book` starts (`:180`), title shows `CONTINUE (COMPLETE)` `:978` | MATCH |

### Section 9 — audio direction
Procedural synthesiser, 14 sounds (`src/engine/audio.cpp`): title theme with
pitch warp, clock tick, heart, applause, wind, pen scratch, page turn, house
creak, whisper, ringing, footsteps, thud, UI click, children's laughter.
| Wanted | Status |
|---|---|
| Sweet-warping title theme that returns at the end | MATCH (`SND_THEME` pitch 0.82 on warp, restarted over the book) |
| Clock tick that grows with focus loss | MATCH (`SND_TICK` scaled by focus) |
| Pen, page, house creaks | MATCH |
| Audio hallucinations (name called, whispers, laughter) | MATCH (`SND_WHISPER`, `SND_LAUGH`, `SND_RING`) |
| Muffled parents' voices over his shoulder | **GAP** — no voice samples; the scolding is read as narration text |
| Fridge hum from the kitchen | **GAP** — not synthesised |
| Exam room tone / Part 2 near-silence scoring | PARTIAL — theme is stopped for the cut, but there is no sustained room tone bed |

Audio was explicitly deferred in `design/HANDOFF-PSX.md`; the gaps above are the
remaining work if that deferral is lifted.

---

## Deliberate deviations (user-approved, not defects)

1. **Section 8 realistic art** → PSX low-poly horror. Props 100-800 tris,
   painted 128 px maps, 15-bit quantise and dither, fog. Documented in
   `design/HANDOFF-PSX.md` and `AGENTS.md`.
2. **Section 10 browser-first** → native raylib on PC and Android. No WebGL
   target exists in this codebase.
3. Rooms are walkable first-person for every beat rather than "close third
   person at the desk"; the camera style (slow, grounded, parents rarely
   centred) is kept.

## Gaps found by this audit

| Gap | Action |
|---|---|
| Prologue had no prizes on stage and no piling-work montage | Fixed: `trophy` GLB on the podium, four-card work montage |
| The vignette had a 0.16 living baseline before Day 12 | Fixed: resting shade 0.10, life begins at `day12` |
| No voice acting for the parents; no fridge hum; no exam room-tone bed | Open — audio deferral |

## Gates run for this audit

```
./build/overstudy --validate        -> verbatim 24/24, reachable 26/26,
                                       unreachable 0, deadEnds 0
python3 tools/roomcheck.py          -> 0 layout problem(s)
```

Screenshots: `recordings/sweep/` (all 26 scenes), `recordings/outdoors/`
(street + rooftop at several angles). Sheets: `recordings/sheets/`.
Full playthrough video: `recordings/rec-*/recording.mp4`.
