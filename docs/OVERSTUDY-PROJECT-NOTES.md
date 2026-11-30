
# Reference-video watch: Bad Parenting 1 (2026-11-24)
- Watched via watch-skill (39 uniform frames, sheets at `Overstudy/recordings/ref_videos/sheets/bp_*.jpg`); media cache deleted afterwards per user instruction (frames kept).
- **Dialogue presentation**: wide translucent black panel along the bottom, centred uppercase speaker label in pale text above a larger line. Overstudy's bottom plate matches the shape; the speaker label is a differentiator worth keeping.
- **Palette**: murky green/black interiors with ONE saturated accent (red bed cover, red glow behind a character's head). Confirms the one-hot-accent rule: the accent is reserved for story-critical objects, not decoration.
- **Lighting**: dim, uneven, theatrical. Sudden hard rim glows (red behind the child, yellow-white behind the adult) mark possession/reveal beats — a cheaper, stronger device than ambient darkness.
- **Character read**: stiff doll-like bodies with oversized uncanny faces; the uncanny is in the face/proportions, not the rig. Our rigged cast should keep stiff bodies and lean on face/proportion oddity.
- **Contrast cut**: one near-white tiled room frame against otherwise near-black scenes — a single bright "wrong" space reads as horror. Candidate for a future Overstudy beat.

# Reference-video watch: Pikabuu: Home (2026-11-24)
- Watched via watch-skill (39 uniform frames across the full 3h24m playthrough, sheets at `Overstudy/recordings/ref_videos/sheets/ph_*.jpg`). Streamer overlay noted and ignored for design reads.
- **The mundane-task loop IS the horror engine.** Pikabuu's beats are chores with counters ("Setrika baju 5/8", "Telepon nasabah 4/15") in a BRIGHT, flat-lit cream/tiled house. Horror lands because the base world is mundane and well-lit, then cuts to near-black. Overstudy mirrors this already (study/school routines by day, dark nights) — keep day scenes genuinely bright rather than uniformly gloomy, or the contrast device dies.
- **Abrupt visibility cuts are the scare**: hard cuts to near-black close-ups, a "Beberapa menit kemudian" black card, a featureless gray transition frame. Cheap and effective. Overstudy's fades already do the black-card job; the lesson is to keep them ABRUPT, not eased.
- **Choice UI**: black panel, one question line, two large white option buttons ("Tetap tinggal"/"Pindah"). Our choice plates match the shape; the large hit-target styling is the part worth matching visually.
- **Red edge tint at tension**: tense moments tint the frame edges red rather than darkening the whole frame. Candidate (unimplemented): tint our vignette toward red as `Sys::HalluLevel` rises instead of only darkening — a one-line PostUniforms change if wanted.
- **Objectives as top-center black banners with progress counters** — matches our study/marks counters conceptually; no change needed (story text is user-owned).
- **Characters**: angular low-poly bodies, flat faces, stiff poses — same conclusion as Bad Parenting: uncanny lives in face/proportion, not animation. Our rigged cast + painted faces is the right family.
- **Menu**: dark title with New/Continue/Language/Scene-select/Exit. Scene-select exists in Pikabuu but is excluded here by COURT-VERDICT (no restart/scene select).
- Both references agree with the shipped direction: limited palette + one accent, sparse domestic props, dialogue bottom plates with speaker labels, darkness used in pools rather than uniformly.

# The "day47 street colour mystery" was a phantom (2026-11-24)
- The day47 scene has NO street step: it is rooftop-only (`story.cpp` scene 6.3), and the master prompt says "Overcast black-and-white sky". The neutral/bluish `--shot 20` captures were the rooftop rendering correctly; `RoomLight`'s warm street branch was never supposed to run there.
- The two day47 post exemptions added while chasing it (`des = 0.12` and `capBw = 0` at step>=8) fought the master prompt's B&W spec and are removed. Day47 now measures exactly (66,66,66) - equal channels, true black-and-white. Day4 remains the only street scene and still measures warm (68,55,46).
- `recordings/outdoors/street_day47.png` was a mislabeled rooftop frame and is deleted; `rooftop_day47_bw.png` replaces it.


## The 2026-11-24 purge and recovery (2026-11-24)

The whole `/workspace` tree was wiped (only the pristine 15-file skeleton in `.base/` survived, plus `/tmp`). Recovery was done by replaying the pi session transcripts (`~/.free-pi/agent/sessions/--workspace--/`, 4 JSONL files) through `/tmp/recover.py`: every `write`, `edit`, heredoc and py-script edit re-applied in timestamp order (with fuzzy assert matching for drifted anchors). Result: all source, tools, design docs and AGENTS.md restored; assets regenerated (`gen_models.mjs --all` for interact models + rooms + people variants; library batches restored from `/tmp/s_l1..l3` + `/tmp/mb2`); fonts re-downloaded from Google Fonts.

Lessons for the next incident:
- The transcripts are the real backup — never assume the working tree is the only copy.
- py-script edits executed via `bash` are the hardest to replay; prefer the `edit` tool for changes that must survive a purge.
- Post-recovery gates that proved the build: `--validate` (26/26, 24/24 verbatim), `tools/roomcheck.py` (0 problems), `--shot` render reviewed by vision.
- Known losses: the CC0 cast sources (`/tmp/cc0/`) and the Blender-rigged person GLBs — the cast is back to the procedural generator (28 person GLBs, no animation clips). Re-fetching the CC0 packs is the way to restore the rigged cast (see `tools/build_cast.py` SOURCES paths).

## Skills recovery after the purge (2026-11-24)

- `.agents/` (GameStudio: 182 skills, 55 agents, hooks, rules, scripts, docs) restored by
  re-cloning the source repo `github.com/bullish0x/GameStudio` — the original had been copied
  from `/tmp/gamestudio` which was deleted in the disk cleanup. 182 vs the previously counted
  183: the upstream repo ships 182 skill dirs; no local 183rd skill was found in any transcript.
- `.polydev/skills/psx/` (SKILL.md + lowpoly.md + references/) restored byte-for-byte from its
  upstream `github.com/arjun988/blender-skills` (`psx-horror-style`, `lowpoly-style`).
- `.polydev/reference/` rebuilt to 99 rows: the pack rows from
  `github.com/gamedev-skills/awesome-gamedev-agent-skills` (engines/genres/workflows/disciplines,
  same mapping as the original install script), agent rows copied from `/root/.agents/skills`
  and the ponytail git checkout, plus the 6 rows that survived via transcript reads.
- `.polydev/skills/<group>/SKILL.md` group indexes regenerated (agent, audio, engines, graphics,
  narrative, production, qa) from the surviving design template. Groups `ccgs`, `ecc` and
  `founder` had no recoverable rows and are not recreated.
- `Overstudy/design/HANDOFF-PSX.md` reassembled from transcript read fragments (115 lines).
- Lost for good: any `.polydev` reference rows that were only ever copied through temp dirs and
  never read or written inside a captured session.

- Room layouts have two gates now, because they answer different questions.
  `tools/roomcheck.py` says whether the furniture fits (walls, doorways,
  interpenetration); `tools/framing.py` says whether the camera sees it
  (projected coverage, the centre band, empty stripes, props dressed behind the
  camera). A room can pass the first and still photograph as a stage with a
  floor — that is exactly what the rooftop did.
- `OV_ROOM=<id> ./build/overstudy --shot <scene> <frames>` forces the drawn room
  in shot mode. Rooms that only exist mid-scene (the street is three steps into
  day 4, behind two dialogue cards) could not be photographed at all before it,
  so a layout review of them was guesswork. `OV_DEBUG=1` also writes
  `[ROOM] frame N draw R` lines to `logs/`, which is how a capture is attributed
  to a room: "the night street" in one review turned out to be the study.
- Capture comparisons must hold the capture mode constant: `OV_COLOR=1` enables the
  colour-graded post path and lifts luma substantially (study day 38 → 49; study
  night 4.9 → 18.8). A "regression" in night brightness (18.6 → 4.9) was traced to
  comparing a graded capture against an ungraded one — the shader refactor in
  f34a856 changed nothing. Measure like against like, or not at all.

## The lit shader never compiled (2026-11-29)

`FS_LIT` carried a stray `#endif` left behind when the `USE_VNRM` variant was
deleted. With no matching `#if` the fragment shader could not compile:

```
WARNING: SHADER: [ID 5] Compile error: 0:34(1): preprocessor error: #endif without #if
WARNING: SHADER: Failed to load custom shader code, using default shader
```

`LoadShaderFromMemory` fell back to raylib's default program, `UseLit()`
silently no-opped, and every GLB — room shells, props, the cast — was drawn as
`texture * tint` with **no lamp term at all**. Consequences that had been
mistaken for art problems for weeks:

- walls could never answer the lamp: moving it, or changing its range, left them
  at exactly the same value;
- night rooms had to be faked with `Gfx::LightPool`/`Glow` blobs, because the
  real falloff did not exist;
- the per-draw tint in `SetLight` was dimmed to 0.46-of-warm at night to fake
  darkness, and once the shader worked that dimmed the room a second time
  (study luma 6 against the reference's 37).

Fixed, plus the two things that were hidden behind it:

- `FS_LIT` now ends with the **same** contrast curve as `Shade()` (`Gfx::Gamma()`,
  `OV_GAMMA`, 1.45). One curve, one home: otherwise a GLB wall is linear while
  the procedural props in front of it are curved, and one room shows two black
  levels.
- `kAmbGain` (2.8, both paths). The rooms' ambient colours were authored while
  the shader was dead — by day the visible light came from the default shader,
  by night from drawn pools — so no authored ambient value was ever multiplied
  by anything. With real lighting a daytime room authored at 80/255 landed at 22
  instead of ~110. The gain restores daytime; a room with a different intent
  overrides it (the study's night is explicit).

Gates, both written before the fix and watched red:

- `tools/test_lamp_response.py` — moves the lamp across the room and asserts the
  **left wall and back wall move in opposite directions** (≥6 luma each). A global
  exposure change cannot satisfy a directional pair. Red on the old code
  (+0.0 / +0.6), green after (+35.1 / +9.1).
- `tools/test_study_light.py` — the study's regional ladder against the owner's
  reference frame, plus "the bright wall beats the dark corner".

## Never delete `.git/objects/**/.l2s.tmp_*` (2026-11-29)

This filesystem (l2s) stores large files as `<name>` symlinks to
`<name>.0001`. A `git gc` that was interrupted left 238 of them behind and
`git count-objects` reported them as **315.7 MiB of "garbage"** — but they were
the live pack content. Deleting them destroyed the object store (`fatal: bad
object HEAD`). Room was freed by recovering, not by deleting:

1. `git clone --no-checkout --single-branch` into a temp dir (the remote had
   every commit, so nothing was lost);
2. move the new `.git` into place and **rewrite the absolute symlink targets**
   (they point at the temp path after a move): `find .git -type l` →
   replace the temp prefix;
3. `git reset` to rebuild the index the `--no-checkout` clone left empty.

Net: `.git` 225 MB → 54.7 MB with `git fsck` clean. Real space savings that day
came from bun's package cache (946 MB, re-downloadable) and the watch-skill's
video cache (467 MB), taking the disk from 2.2 GB to 3.6 GB free.

## Known lighting divergence (2026-11-30, accepted)

The CPU path (`Shade()`) and the GPU path (`FS_LIT`) agree on ambient (both
multiply by `kAmbGain` 2.8) and on the contrast curve, but their lamp terms
differ: the CPU attenuates at `att * 1.25`, the shader at `wrap * att * 2.1`
with hemispheric ambient shaping the shader adds and the CPU does not. A
procedural box and a GLB prop at the same spot are therefore lit by slightly
different maths. Every capture review so far has read the rooms as cohesive, so
this is recorded as a known imprecision, not churned: unifying the two terms is
a tuning pass that should be driven by a capture where the two paths stand side
by side under the same light, not by the formulas.

## CI now runs the asset gates (2026-11-30)

`desktop.yml` runs `test_face_normals.py` and `test_ship_set.py` on every push.
The second is the one that matters: the office scenes drew no teacher for the
life of the project because `person_teacher_2.glb` was never generated and the
loader fails silent - a static gate fails on that class of bug in two seconds,
on the push that introduces it. The exposure gate (`test_room_exposure.py`)
stays local-only: 22 captures at 300 frames is too slow for per-push CI.

## dsh + free-model lane (2026-11-30)

DeepSeek Harness (`dsh`, npm `@deepseek-ai/dsh@0.2.2-rc.5`) is installed globally
with the `dsh-our-free-model` v2.9.2 plugin mounted into BOTH profiles - the
plugin ships only in `web` by default, and `headless` would never see it. The
headless profile's default model is patched in
`/root/.dsh/profiles/headless/cordis.patch.yml`:

```yaml
- id: agent-default-model        # target the instance id, NOT the package name
  config:
    provider: our-free-model
    model: nemotron-3.5-super-vl-free
```

Notes that cost time to learn:

- dsh shells out to `pnpm` for plugin management; it must be on PATH.
- The web server binds 127.0.0.1:3080 with a token that ROTATES on every boot -
  read the fresh URL from `/root/.dsh/web.log`, never reuse an old one.
- The server runs under `/root/.dsh/web-supervisor.sh` (restart loop, detached),
  so ending an agent turn does not kill it.
- `dsh headless` sits on the first Say of a scene forever without a jump - same
  shape as this game's own `--shot` mode, one tool later.
- The free lane is quota-gated per network egress by OpenCode's gateway. This
  box's egress was already drained (429 past the local cooldown, kimi/glm
  refused outright), so `nemotron-3.5-super-vl-free` is the only served model.
  EAC (GitHub OAuth, done from the web UI's plugin settings) is the account
  lane that does not depend on that shared quota.
- When delegating coding tasks to it: `dsh headless --add-dir /workspace
  "$(cat brief.md)"` - and review what it returns against the gates, the same
  as any subagent's work.
