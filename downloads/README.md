# downloads

Installable builds of OVERSTUDY, taken from the CI run 46257922834/46257922890 of `76c6362` (the commit
with the fixed faces and effects), so they contain everything shipped today.

| file | platform | how to run |
|---|---|---|
| `overstudy-debug.apk` | Android 8+ (arm64) | copy to the phone, tap it, allow "install unknown apps" for the file manager. Package `ai.overstudy.game`. |
| `overstudy-linux.tar.gz` | Linux x86_64 | `tar xzf overstudy-linux.tar.gz && cd overstudy && ./overstudy` |
| `overstudy-linux-amd64.deb` | Debian/Ubuntu | `sudo apt install ./overstudy-linux-amd64.deb` — installs to `/opt/overstudy` with a desktop entry |
| `overstudy-windows.zip` | Windows x64 | unzip, run `overstudy.exe`. Keep the `assets/` folder beside the exe. |

Android log, if anything goes wrong:
`/sdcard/Android/data/ai.overstudy.game/files/logs/`

## What changed in this build

- **Faces render.** All 70 cast models had their face marks culled (normals
  pointing into the skull, winding backwards). Fixed and covered by two tests.
- **The vignette is born at the Day 12 exam**, not night 1, and grows toward
  tunnel vision by the rooftop.
- **Black and white is Part 2 only.** `day1_night` and the Day 5-11 loop were
  getting the Part 2 filter because Part 2 was decided by scene index.
- Rooms: the street has a far end, the rooftop has mid-ground, doorways have
  door leaves, the classroom corner bin is no longer a blue-and-white street bin.

## Verified before publishing

`--validate` 24/24 verbatim, 26/26 reachable, 0 dead ends · `roomcheck.py` 0 layout
problems · `test_face_normals.py` 70/70 · `test_faces.py` 70/70 · the APK's packed
cast is byte-identical to the fixed assets.

## cinematic stills

`downloads/cinematic/` holds six 1280x720 stills taken with explicit cameras
(`OV_CAM="x,y,z,tx,ty,tz"`), not the default spawn framing, plus a contact sheet:

| still | shot |
|---|---|
| `cin_auditorium.png` | prologue, from the house looking up at the stage |
| `cin_study_night.png` | night desk, lamp as the key light |
| `cin_street.png` | one-point perspective down the night street |
| `cin_stairwell.png` | the confession, looking up the flight |
| `cin_rooftop.png` | day 47, tank and mast against the parapet |
| `cin_classroom.png` | from the back rows toward the board |

Re-shot 2026-11-29 after the lit shader was repaired (an orphan `#endif` had kept
`FS_LIT` from compiling, so nothing in the game had ever actually been lit). These
frames are the first ones where surfaces answer the lamps. Reproduce with
`sh Overstudy/tools/shots.sh` - it captures all six and rebuilds the contact sheet,
so the set is no longer ad hoc.

The street is the one frame that cannot be timed: scene 12 reaches it mid-scene
and the post-jump story race blows past it in under three frames, so the script
forces the room (`OV_ROOM=8`) and pins a camera inside the sodium lamp's pool.
The first version of this set photographed the study there and called it the
street - caught by looking at the contact sheet, not by the numbers, which is
why the check is now part of the script's comment rather than tribal memory.

Measured on the delivered files (mean luma / 1st percentile / 99th percentile):

| still | mean | p1 | p99 | note |
|---|---|---|---|---|
| `cin_auditorium.png` | 37.7 | 0 | 140 | night stage, black house |
| `cin_study_night.png` | 45.0 | 2 | 98 | warm bias +0.141 - the lamp is the key |
| `cin_street.png` | 27.2 | 0 | 81 | night, sodium pool ahead, road to a black vanishing point |
| `cin_stairwell.png` | 78.5 | 15 | 220 | the landing bulb vs daylight |
| `cin_rooftop.png` | 89.3 | 0 | 239 | neutral (-0.009): daylight, no tint |
| `cin_classroom.png` | 90.1 | 8 | 242 | brightest interior, still no clip |

Every frame keeps a black floor and a real highlight, which is the rule the
exposure gate (`Overstudy/tools/test_room_exposure.py`) enforces per scene. The
study and the rooftop differ by 0.15 in red-minus-blue: the palette rule the art
bible asks for - one hot accent against neutral day.

## package provenance

Refreshed 2026-11-30 from the CI run of `2bb87db` and later - the first packages
whose lighting actually works (FS_LIT compiles; see
docs/OVERSTUDY-PROJECT-NOTES.md).

The APK is 5.20 MB, down from 9.19: `tools/test_ship_set.py` found 83 models no
code path can load (54 unused cast variants, 29 unused library props) and the
whitelist now excludes them. The files stay in the repo for story expansion.
The same audit found two figures that had never rendered - the hallucination
crowd cycled a filename that was never generated, and the office scenes asked
for a teacher variant that does not exist. Both fixed; the gate runs in CI on
every push.
