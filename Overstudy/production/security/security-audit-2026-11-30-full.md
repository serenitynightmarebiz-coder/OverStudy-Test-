# Security Audit Report

**Date**: 2026-11-30
**Scope**: full
**Engine**: raylib 5.0, C++17 (no engine pattern set in docs/engine-reference/raylib/ — see method notes)
**Audited by**: this session — security-engineer not spawned: the harness has no subagent spawner
**Files scanned**: 14 source files under Overstudy/src (full read of save + input surfaces), CMakeLists.txt, assets/ inventory, repo config

---

## Executive Summary

| Severity | Count | Must Fix Before Release |
|----------|-------|------------------------|
| CRITICAL | 0 | — |
| HIGH | 0 | — |
| MEDIUM | 1 | Recommended (environment, not shipped artifact) |
| LOW | 2 | Optional |

**Release recommendation**: CLEAR TO SHIP
(no open CRITICAL or HIGH in the shipped game; SEC-001 is a development-environment
exposure, not part of any shipped artifact)

**Method notes (read before trusting the clean rows):**
- Categories 1 and 3 were assessed by **exhaustive direct read**, not greps: the
  entire save surface is `SaveGame()`/`LoadGame()` in src/engine/main.cpp
  (~40 lines, plain C stdio) and the input surface is `UpdateWalk()`,
  `TapThisFrame()` and the touch handlers in the same file. The surface is small
  enough that reading all of it is stronger than any pattern list. raylib has no
  sourced save/input module in docs/engine-reference/, so a grep-based pass with
  borrowed Godot API names would have been the zero-hit fake-clean scan this
  skill exists to prevent.
- Category 2 skipped: the game is single-player with no online features
  (overstudy-master-prompt.txt; design/DESIGN-BRIEF.md). No network libraries
  are linked (verified against CMakeLists.txt and the dependency inventory).
- Category 4 was grep-based (engine-agnostic patterns apply to C++).

---

## MEDIUM Findings

### SEC-001: GitHub personal access token in the repository's git remote URL
**Category**: Data Exposure (development environment)
**File**: `.git/config` line 7 (`url = https://x-access-token:<PAT>@github.com/...`)
**Description**: The repository's origin URL embeds a GitHub personal access
token in plaintext. Any process that can read the working directory, any backup
of it, or any accidental `git remote -v` screenshot exposes a credential with
push access to the private repository.
**Attack scenario**: A leaked backup or a second malicious tool running in the
same environment reads `.git/config` and gains push access to the repository.
**Remediation**: Rotate the token (it was already flagged for rotation), then
switch the remote to a credential helper (`git config credential.helper store`
or an SSH remote) so no secret sits in the URL.
**Effort**: Low

---

## LOW Findings

### SEC-002: Capture environment hooks are read ungated in release builds
**Category**: Input Validation
**File**: `src/engine/gfx.cpp` lines 495, 672, 740, 988; `src/engine/main.cpp` line 393
**Description**: `OV_PSX_H`, `OV_FOG`, `OV_GAMMA`, `OV_NOPOST` and `OV_AMBIENT`
are read via `getenv` without the `g_captureMode` guard the newer hooks carry
(`OV_LAMP`, `OV_ROOM`, `OV_STEP` are correctly gated on `g_shot`). A player or
third-party launcher that sets these variables changes renderer behaviour in
normal play. No injection is possible (values are `atoi`/`atof`-parsed, never
used as paths), so this is hardening, not an exploit.
**Attack scenario**: None beyond self-inflicted misconfiguration; a hostile
launcher could degrade the renderer (e.g. `OV_PSX_H=2`).
**Remediation**: Gate the five ungated sites on `g_captureMode`, matching the
newer hooks. Effort: Low.
**Status**: Open (optional hardening)

### SEC-003: Save file is magic-checked and bounds-checked but unsigned
**Category**: Save / Cheat
**File**: `src/engine/main.cpp` `SaveGame()`/`LoadGame()`
**Description**: The save carries an `OVST` magic and every field is
bounds-checked on load (scene index within range, step within the scene's
steps, day 1..47, flags ∈ {0,1}, accessibility steps ∈ [0,2]), with short-read
defaults for older saves. There is no checksum or signature, so the file can be
edited by hand.
**Attack scenario**: A player edits `overstudy.sav` to jump to the ending. In a
single-player narrative game this only cheats the player; no leaderboard,
monetisation or shared state exists.
**Remediation**: None required; add a checksum if any online or monetised
feature ever ships. Effort: Low.
**Status**: Accepted Risk (single-player, local-only progress)

---

## Clean results (what was checked and found absent)

- No API keys, secrets, tokens or private keys in `src/` or `assets/`
  (grep, case-insensitive, all release-facing code).
- Save file paths are a fixed constant (`"overstudy.sav"`); no user input ever
  reaches a path.
- No `eval`/dynamic code execution anywhere in the codebase.
- No debug endpoints, no network listeners, no telemetry in the game binary;
  logging goes to local files under `logs/` and contains no player data (the
  game collects nothing).
- Numeric values from the save are bounds-checked before use (see SEC-003).
- Debug `TraceLog`/`printf` calls (95 sites) log engine state only; no
  credentials or player-identifying data.

---

## Dependency Inventory

| Plugin / Library | Version | Source | Known CVEs |
|-----------------|---------|--------|------------|
| raylib | 5.0 | vendored via FetchContent, CMake floor locally patched | none relevant to this usage (offline 2D/3D renderer) |
| Barlow Condensed, Caveat, EB Garamond | (bundled TTFs) | assets/fonts (CC0/OFL per design/CC0-SURVEY.md) | none |
| GLB assets | self-generated | tools/build_cast.py, tools/gen_models.mjs | n/a |
| Python tooling (capture gates) | 3.13 + Pillow | local dev only, not shipped | n/a |

---

## Remediation Priority Order

1. SEC-001 — rotate the GitHub PAT and move it out of the remote URL — Est. effort: Low
2. SEC-002 — gate the five ungated env hooks on capture mode — Est. effort: Low
3. SEC-003 — accepted risk; revisit only if online features ship — Est. effort: Low

## Re-Audit Trigger

Run `/security-audit quick` after remediating SEC-001/SEC-002. This project's
workflow is `minimal` (no `project.yaml` workflow key; the game ships as
direct APK/deb/zip downloads with no store certification), so the Polish →
Release gate does not read this report — the findings still stand on their own.
