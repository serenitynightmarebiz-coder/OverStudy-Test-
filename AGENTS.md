# OVERSTUDY — Game Studio Agent Architecture

Game development managed through coordinated coding-agent subagents. Each agent owns one
domain, and separation of concerns is enforced by review gates rather than by good intentions.
This file is the common instruction entrypoint for **every** harness.

## Harness compatibility

- Provider-neutral: no model or provider is baked into skills, agents, hooks or docs. The model
  is chosen by whoever runs the session.
- `AGENTS.md` (this file) is the entrypoint.
- `.agents/skills/` is the canonical skill source (182 skills; recovered 2026-11-24 from github.com/bullish0x/GameStudio).
- `.agents/agents/` is the canonical role source (55 agents).
- `.agents/hooks/` + `.agents/hooks.json` are the lifecycle hook source.
- `.agents/rules/` holds path-scoped standards.
- `.agents/docs/` and `docs/` hold the shared reference documents.
- When a skill names a harness tool (`AskUserQuestion`, `Task`, `TodoWrite`), use the active
  harness equivalent and keep the approval semantics.

## Technology stack (this project)

- **Engine**: raylib 5.0 — no engine layer, the game is a native C++17 program.
- **Language**: C++17. PascalCase types, camelCase functions, `g_` file-static, `G` for the
  single global game state. No raw `new`/`delete`, `snprintf` for formatting.
- **Version control**: git, trunk-based.
- **Build**: CMake. `cmake -S Overstudy -B Overstudy/build` then
  `cmake --build Overstudy/build -j1` (one job: the sandbox has little memory).
- **Asset pipeline**: Blender 4.3 headless + generator scripts write GLB; PSX look rules in
  `.agents/skills/psx-*` and `Overstudy/design/HANDOFF-PSX.md`.
- **Targets**: three platforms from one tree — **Linux** (development, Raylib/Alpine +
  Xvfb captures), **Windows** (MSVC, packaged as `overstudy.exe` + `assets/`) and
  **Android** (APK, arm64 only; CI only, no local SDK). CI builds and validates all
  three on every push: `.github/workflows/build.yml` (desktop matrix) and
  `android.yml` (APK, published to Releases).
- **Portability**: OS calls outside raylib go through `src/engine/plat.h` (mkdir,
  popen/pclose, null device). Do not call `system("mkdir -p …")`, `popen`,
  `clock_gettime` or `localtime_r` directly — they do not exist under MSVC.

## Project structure

@.agents/docs/directory-structure.md

## Engine version reference

@docs/engine-reference/raylib/VERSION.md

## Technical preferences

@.agents/docs/technical-preferences.md

## Coordination rules

@.agents/docs/coordination-rules.md

## Context management

@.agents/docs/context-management.md

## Collaboration protocol

**User-driven collaboration.** Every task follows: **Question → Options → Decision → Draft →
Approval.**

- Show the draft or a summary before requesting approval on multi-file changes.
- One changeset, one approval. No commits without an explicit instruction.
- **Standing approvals in this repository** (granted by the owner, do not re-ask):
  - the game lives in `Overstudy/`; workspace tooling (`.polydev/`, `.mcp.json`,
    `game-asset-mcp/`, `.github/`) stays at the repo root;
  - the owner has granted blanket permission to finish the PSX remake, including art-pipeline
    rebuilds, so long as the gates below stay green;
  - PSX art direction replaces the "realistic" spec, and there is no browser target.

## The project brief

OVERSTUDY is a walkable first-person PS1-era horror narrative about a student who studies
himself to death over forty-seven days. 26 scenes, 409 steps, verbatim story text owned by the
author. The master requirement text is `overstudy-master-prompt.txt`; the compliance audit is
`Overstudy/design/MASTER-PROMPT-AUDIT.md`.

## Gates — nothing is "done" until these pass

```sh
cd /workspace
cmake --build Overstudy/build -j1
cd Overstudy
./build/overstudy --validate        # verbatim 24/24, reachable 26/26, 0 unreachable, 0 dead ends
python3 tools/roomcheck.py          # 0 layout problem(s)
xvfb-run -a -s '-screen 0 1280x720x24' ./build/overstudy --shot 6 120   # renders, exit 0
```

Art is judged by looking at it: capture, then review the frame with a vision model. Measure
lighting with `Overstudy/tools/colorcount.c` / `imgstat` rather than trusting one mean
luminance reading. A capture is not deterministic (lamp pulse and flicker use wall-clock time).

## Project notes

@docs/OVERSTUDY-PROJECT-NOTES.md

## Skills and agents

- Group skills (9: agent, audio, design, engines, graphics, narrative, production, psx, qa) live in `.polydev/skills/<group>/SKILL.md`; the reference library (99 rows, rebuilt after the 2026-11-24 purge) is under
  `.polydev/reference/<group>/`.
- The GameStudio skill library (182 skills) lives in `.agents/skills/` and the 55 production
  roles in `.agents/agents/`. Prefer these for process (design review, QA, release) and the
  `.polydev` groups for this project's art and narrative specifics.
- **Superpowers** (`obra/superpowers`, MIT) is installed as harness skills at
  `~/.agents/skills/` — 15 skills covering brainstorming, writing plans, TDD,
  systematic debugging, subagent dispatch, code review and verification. Load
  `using-superpowers` before starting a task: it is the router that decides which
  of the others apply. It is a methodology, not an engine: it changes how work is
  done, never what the game is.
- **Claude Code Game Studios** (`Donchitos/Claude-Code-Game-Studios`, MIT) is
  installed at `.agents/game-studios/` (49 agents, 78 skills, rules, docs,
  scripts). It is the same lineage as the vendored `.agents/skills` library and 73
  of its 78 skill names collide — with different contents. The live library was
  deliberately left untouched; consult the pack for upstream revisions, and adopt
  a file only after diffing it. `.agents/game-studios/` is git-ignored and
  reproducible with
  `git clone --depth 1 https://github.com/Donchitos/Claude-Code-Game-Studios /tmp/gs`.
- Installed harness extensions: `pi-subagents`, `pi-mcp-adapter`, `pi-claude-marketplace`,
  `ponytail`. MCP servers: `blender` (mcp-for-blender addon over socket 9876), `godot`,
  `mobile-mcp`, `mobilerun`, plus `context7`/`deepwiki` in `.mcp.json`.
