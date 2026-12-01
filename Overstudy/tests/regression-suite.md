# Regression suite — OVERSTUDY

Curated list of gates that collectively cover the game's critical paths and
every bug fixed so far. A bug counts as "covered" only if the gate that guards
it fails when the bug is reintroduced — each row below was red-proved at least
once (watched failing against the broken code, then green).

Run order (fast first):

```sh
cd Overstudy
./build/overstudy --validate            # story: verbatim 24/24, reachable 28/28
python3 tools/roomcheck.py              # furniture fits, no interpenetration
python3 tools/test_face_normals.py      # 70/70 faces face the viewer
python3 tools/test_ship_set.py          # APK ships exactly what the game can load
python3 tools/test_lamp_response.py     # walls answer the lamp (directional pair)
python3 tools/test_study_light.py       # study matches the reference ladder
python3 tools/test_room_exposure.py     # all 26 scenes in their exposure class
python3 tools/test_faces.py             # 8/8 face marks rasterise
sh tools/shots.sh                       # cinematic set (also rebuilds contact sheet)
```

CI runs the first four on every push (`.github/workflows/build.yml`).

## Bug → gate map

| bug (fixed in) | symptom | gate that would have caught it | red-proof |
|---|---|---|---|
| orphan `#endif` in FS_LIT (927cf8d) | no GLB ever lit; walls ignored the lamp | `test_lamp_response.py` | +0.0/+0.6 → FAIL, then +35.1/+9.1 |
| night tint double-dim + no gamma on GLB path (927cf8d) | study luma 6 vs reference 37 | `test_study_light.py` | all 5 regions OUT |
| ambient authored for a dead shader (927cf8d) | day rooms at luma 22 instead of ~110 | `test_room_exposure.py` | 6 scenes OUT |
| hall ambient × gain = 1.27 of white (340fa61) | stairwell clipped, p99 255, no black floor | `test_room_exposure.py` (confession) | revert-run: 120.1/34/255 OUT |
| title desk near-black (340fa61) | menu read as a black rectangle | `test_room_exposure.py` (title) | 9.0 mean OUT |
| classroom highlight clipping (340fa61) | 1% of frame at 255 | `test_room_exposure.py` (day3_school) | p99 255 OUT |
| capture inside opening fades (76c6362) | tuition scenes "black" in gates | `test_room_exposure.py` FRAMES=300 | measured 0.6 → 74.7 |
| street unphotographable mid-scene (76c6362) | cinematic set had two study frames | manual: `shots.sh` forces OV_ROOM; see its header | contact-sheet review caught it |
| `person_crowd_5.glb` never generated (2bb87db) | hallucination figure vanished 1/3 of the time | `test_ship_set.py` (missing) | REACHABLE BUT NOT SHIPPED |
| `person_teacher_2.glb` never generated (2bb87db) | no teacher in day-1 morning + all office beats | `test_ship_set.py` (missing) | REACHABLE BUT NOT SHIPPED |
| 83 unreachable models shipped (2bb87db) | 3.56 MB dead APK weight | `test_ship_set.py` (dead) | 83 × SHIPPED BUT NEVER LOADABLE |
| wardrobe/coat-hook interpenetration (1eb60ef) | models colliding | `roomcheck.py` | 0.28 m too close → FAIL |
| ST_INTERACT had no handler (2026-12-01) | every Inspect() step silently no-oped; the exploration system was fully built and never wired | `test_playthrough.py` (MIN_INTERACT_STEPS) | 0 interact steps → FAIL, then 12+ |
| study dominated the runtime 76% (2026-12-01) | the desk was the game, not a spike | `test_playthrough.py` (STUDY_MAX_SHARE) | 76% → FAIL, then 35.3% |
| lamp gate shot the wrong scene (2026-12-01) | scene renumber moved day1_night 25→27; the gate measured a daylight classroom | `test_lamp_response.py` (scene_index from source) | +0.0 → FAIL, then +35.2/+9.1 |
| hotspot text never drawn (2026-12-01) | players tapped objects and read nothing but a name | vision review (cin_study_night) | no text → Reveal() narration |

## Known gaps (fixed bugs with no gate)

- **CPU/GPU lamp-term divergence** (Shade ×1.25 vs FS_LIT ×2.1): documented in
  `docs/OVERSTUDY-PROJECT-NOTES.md`, no gate — needs a capture with both paths
  side by side under one light before a threshold can be written.
- **`tools/face_diag.py` is not a gate**: it checks that face marks exist, never
  their direction or winding. The real gates are `test_face_normals.py` and
  `test_faces.py`; do not resurrect face_diag as a CI step.
- **Cinematic composition** (is the street actually a street): only catchable by
  looking at the contact sheet. No automated gate; the shots.sh header records
  the trap.

## Coverage drift watch

- A new `Cast("role", N)` needs `person_<role>[_N].glb` generated, or CI fails
  on `test_ship_set.py` — that is the intended tripwire.
- A new scene needs a band in `test_room_exposure.py` BANDS or an explicit CARD
  declaration; the gate fails on undeclared scenes by design.
- A new room shell needs an entry in `ShellGlbName()` AND `roomcheck.py` bounds
  (`World::RoomBounds`).

## Drift-watch additions (2026-12-01)

- **Scene indices shift with every story edit.** Any tool that hardcodes a
  `--shot N` scene number will silently capture the wrong room (the lamp gate
  shot a classroom for a week). Derive indices from `src/story/story.cpp` the
  way `test_lamp_response.py::scene_index` does; `tools/shots.sh` is reindexed
  the same way.
- **Autoplay estimates are game-clock based.** `END clock=` in the AUTO log is
  the 1x duration regardless of OV_SPEED; the gate multiplies wall span by
  speed only because the log lacks the clock line.
- **A vision pass is part of the art gates.** roomcheck cannot see a radio that
  reads as a mug, or a chair seam; the cinematic set is reviewed by a vision
  model after every layout or prop change (3 reads spent on the radio alone).
