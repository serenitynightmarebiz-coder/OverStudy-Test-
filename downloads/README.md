# downloads

Installable builds of OVERSTUDY, taken from the CI run of `8d9d7fc` (the commit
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

Strongest to weakest, judged from the contact sheet: classroom, street, rooftop,
stairwell, auditorium, study night. Study night is weakest on purpose - it is the
accepted warm near-dark - but it is also the one still that needs a second
practical light to hold a cinematic frame; the lamp alone is a small glow.
