---
name: qa
description: Testing strategy, headless verification, regression checks, playtest protocol and bug reports.
---

# QA & Verification

How a claim gets proven: the evidence ladder from compile to validate to rendered capture, regression checks for story branches, playtest protocol, and how to write a bug report.

Reach for this skill when before saying something works, after a risky change, or when reproducing and reporting a defect.

## Skills in this aspect

Each entry is a real skill at `.polydev/reference/qa/<dir>/SKILL.md`.
Read only the one you need — the summary is enough to choose.

| Skill | What it does |
| --- | --- |
| `adversarially-validating-game-repairs` | Stress-tests an already-written game bug fix with adversarial cases selected from the state, timing, identity, lifecycle, persistence, and input… |
| `auditing-game-screen-readability` | Audits what a running game's screen shows at the moments that matter, by capturing frames at gameplay events and at forced coincidences and checking… |
| `auditing-gameplay-implementation-coverage` | Audits a stateful game's specification, phase/state machine, implementation, presentation, and tests for scenario-specific omissions such as one… |
| `bug-report` | Creates a structured bug report from a description, or analyzes code to identify potential bugs. Ensures every bug report has full reproduction… |
| `code-review` | Performs an architectural and quality code review on a specified file or set of files. Checks for coding standard compliance, architectural pattern… |
| `critiquing-own-response` | Reviews the agent's own immediately preceding response as an advisory pass, surfacing assumptions, reasoning gaps, alternatives, and unverified… |
| `game-quality-gates` | Game development quality gates and mandatory checks. Activate when building, reviewing, debugging, or deploying any game project… |
| `gate-check` | Validate readiness to advance between development phases. Produces a PASS/CONCERNS/FAIL verdict with specific blockers and required artifacts. |
| `gating-intent-legibility` | Measures whether a player who was never told the rules can read a game's intent off the screen, by sampling scenes from a recorded run and having an… |
| `generating-semantic-game-mutants` | Injects controlled, game-specific semantic defects — timing/order, identity and lifecycle, scoring and economy, persistence/save, RNG/determinism,… |
| `localizing-game-state-divergence` | Localizes a reproducible gameplay defect to the first tick at which game state violates an invariant, by replaying a deterministic repro case and… |
| `perf-profile` | Structured performance profiling workflow. Identifies bottlenecks, measures against budgets, and generates optimization recommendations with priority… |
| `performance-optimization` | The loop: **set a budget, measure, find the one bottleneck, fix it, measure again, report the |
| `the-loop` | The user built or changed something visual — a UI, an animation, a game, a generated video — and wants it verified, or asks "why does my UI look… |
| `verifying-turn-based-games` | Verifies two-player strict-alternating-turn games via a pure-function engine contract and bot-ladder / WP-tension metrics. Use when designing or… |

## How to use

1. Pick the closest row above for the task at hand.
2. Read `.polydev/reference/qa/<dir>/SKILL.md` in full.
3. Apply it to the actual files in `src/`, then say what changed because of it.

Reading a skill is not the deliverable. If nothing here fits, say so instead of
forcing an irrelevant skill onto the problem.
