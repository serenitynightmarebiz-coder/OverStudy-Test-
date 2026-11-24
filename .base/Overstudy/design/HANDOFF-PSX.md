# HANDOFF → free pi cli — PSX remake, remaining work

Copy-paste everything below the line into the agent. It is self-contained: it
does not see our chat, only this file plus the repo.

---

## Mission

OVERSTUDY (`Overstudy/`) is a C++17/raylib visual novel about study burnout.
We are remaking its look into **PS1-era horror** — the style of *Bad Parenting
101* and the *Pikabuu* games: crunchy low-poly, near-black scenes, small warm
sodium lights, flat colours, fog. The previous look was bright grey-beige
"modern low-poly" and is gone.

**Do NOT start audio.** Audio is the final part and is deliberately reserved —
everything before it is yours.

## Where things stand (verified, do not redo)

- **Palette retint is DONE.** All 97 props in `assets/models/*.glb` and 17 room
  shells in `assets/rooms/*.glb` were fetched from poly.pizza, so they carried
  their authors' bright colours. `Overstudy/tools/retint.py` rewrites every
  material in place: desaturate to 62%, compress luminance into 0.055–0.62,
  warm cast, quantise to 5 bits/channel, force metallic=0/roughness=0.95.
  Idempotent — re-running is safe. 369 materials across 114 files retinted.
- **Glow/emissive is DONE** (`Gfx::Glow`, `Gfx::LightPool`, `EmissiveSphere/Box`
  in `src/engine/gfx.cpp`, applied in `src/world/rooms.cpp`): desk lamp, street
  lamps, lit windows. Verified by A/B capture: 645,792 px changed.
- **Portraits are DONE** (`src/ui/portraits.cpp`, wired in `src/ui/ui.cpp`,
  listed in BOTH CMakeLists). Speaker names exist in `src/story/story.cpp`.
- **Logo is DONE**: `tools/mkicon.c` renders each icon size natively
  (`DrawMark(S)`); 7 sizes in `assets/icon/` + Android mipmaps copied.
- **Lit shader is DONE**: `Gfx::UseLit`/`PushLit` bind `shLit` for GLBs.
- Post-retint verification: build clean, `--validate` OK (26/26 reachable,
  0 dead ends), captures at scenes 0/6/15 all contrast > 2.0 (2.88 / 8.18 /
  12.00). Street scene luminance dropped 81 → 57 — that darkening is intended.

## Style references (read first)

- `.polydev/skills/psx/SKILL.md` — psx-horror-style (Puppet Combo rules).
- `.polydev/skills/psx/lowpoly.md` — lowpoly-style + embedded PS1 aesthetic
  rules: 50–500 tris/prop, flat shading, no bevels/subdiv, 16–64 colour feel,
  fog mandatory, silhouette test before approving an asset.
- Source repo if you need more: `github.com/arjun988/blender-skills` (95
  skills; `psx-horror-style`, `lowpoly-style` are the relevant ones).
- `AGENTS.md` at repo root is the source of truth for build/run/verify. Read it
  before your first build, and update it when you change a convention.

## Your work, in order

### 1. Regenerate the model sheets and eyeball the new palette
`tools/glbsheet.c` (build: `gcc Overstudy/tools/glbsheet.c -o /tmp/glbsheet
-lraylib -lGL -lm -lpthread -ldl`) **OOMs with 64 models per sheet in this
sandbox** — that kill is why the previous session stopped. Render in batches of
**8–12 models** per sheet, or use `tools/glbshot.c` per model. Check: no
material reads as pure white or pure black, props keep internal structure
(wood vs metal distinguishable), overall feel is warm-dark.

### 2. Convert the remaining procedural rooms to GLB ("import everything")
State: 8 rooms already shell via `Shell()` → `assets/rooms/<room>.glb`. The
custom-geometry rooms in `src/world/rooms.cpp` still draw immediate-mode boxes:
`RoomAuditorium` (line ~238), `RoomTitleDesk` (~454), and the outdoor set
`RoomStreet` (~350), `RoomRooftop` (~398), `RoomCourtyard` (~497),
`RoomPlayground` (~531), `RoomBusStop` (~572). GLBs already exist on disk for
street/rooftop/courtyard/playground/busstop but the room functions don't call
`Shell()` — wire them in, matching the loader pattern of the 8 done rooms
(`Shell()` caches per room and falls back to procedural if the file is
missing). For auditorium and titledesk, generate shells first — add recipes to
`tools/room_recipes.py` (outdoor pattern: `outdoor_shell_parts(w, d, kind)`,
real metres, floor top +0.03, walls inset 0.06) and run
`blender -b --python tools/build_models.py` under `xvfb-run` (Blender 4.3 is
installed; the run takes ~1 min and prints `BUILD_MODELS_DONE`).
Keep the procedural functions as fallback — do not delete them.

### 3. Verify every converted room
For each: `cd Overstudy && timeout -k 3 60 xvfb-run -a -s '-screen 0
1280x720x24' ./build/overstudy --shot <scene> 120`, then
`/tmp/detail shot_<n>.png` (build it: `gcc tools/detail.c -o /tmp/detail
-lraylib -lGL -lm -lpthread -ldl`). **Contrast must be > 2.0** — that is the
blank-screen gate CI enforces. Record lum + contrast per scene in your report.
Scene indices: find them with `grep -n 'sc.id = "' src/story/story.cpp`.

### 4. Regression checks
- Friends meter on the choice screen (commit c7d246a) — capture a choice scene.
- Study HUD night blank-outs (commit d69c63b) — capture scene 6.
- Portraits still draw (narration with a named speaker).

### 5. Housekeeping
- Both source lists must stay in sync when adding .cpp files:
  `CMakeLists.txt` and `android/app/src/main/jni/CMakeLists.txt`.
- `--validate` must stay 0 unreachable / 0 dead ends.
- Update `AGENTS.md` (short, 1–2 lines per fact) after each stage.
- Commit per stage with a clear message; the repo is the deliverable.

## Guardrails (project rules — binding)

- C++17, no exceptions across module boundaries, `g_` file-static prefix,
  `PascalCase` types / `camelCase` functions. No raw new/delete.
- `--validate` is the only mode allowed to `exit(1)`.
- Optional subsystems (audio, recorder, fonts) degrade, never abort.
- Never re-scaffold or introduce a framework. Native raylib only.
- Do not touch `game-asset-mcp/` code or `.git`. Note: `game-asset-mcp/
  node_modules` was deleted to free 125MB — restore with
  `cd game-asset-mcp && npm install` ONLY if the 3D-gen MCP server is needed.

## Sandbox facts

- Alpine, root, no sudo. Deps already installed: build-base cmake pkgconf
  raylib-dev xvfb-run mesa-dri-gallium blender nodejs python3.
- Build: `cmake -S Overstudy -B Overstudy/build && cmake --build
  Overstudy/build -j1` (the `-j1` matters — memory is tight).
- Run the binary from inside `Overstudy/` (relative `assets/` paths).
- Disk was cleaned this session: 300MB → 154MB. Stale captures and pre-retint
  sheets were deleted on purpose; regenerate anything you need.
