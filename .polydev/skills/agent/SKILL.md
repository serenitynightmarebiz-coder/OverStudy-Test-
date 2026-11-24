---
name: agent
description: Agent workflow and meta-skills: how the coding agent plans, reviews, records and hands off its own work.
---

# Agent Skills

How the agent itself works: planning, skill discovery, review gates, record keeping and handoff between sessions.

Reach for this skill when the task falls inside the aspect above and you need a
worked method instead of improvising.

## Skills in this aspect

Each entry is a real skill at `.polydev/reference/agent/<dir>/SKILL.md`.
Read only the one you need — the summary is enough to choose.

| Skill | What it does |
| --- | --- |
| `caveman` | > |
| `caveman-compress` | > |
| `caveman-stats` | > |
| `find-skills` | Helps users discover and install agent skills when they ask questions like "how do I do X", "find a skill for… |
| `fleet-auditor` | "Audits token waste and cost across Claude Code, Codex, OpenClaw, Hermes and OpenCode, with dollar savings. Us… |
| `graphify` | "Use for any question about a codebase, its architecture, file relationships, or project content — especially… |
| `ponytail` | > |
| `ponytail-audit` | > |
| `ponytail-debt` | > |
| `ponytail-gain` | > |
| `ponytail-help` | > |
| `ponytail-review` | > |
| `resume-checkpoint` | Pulls a prior session's checkpoint as fenced, scrubbed recovery context. Use when the user is continuing prior… |
| `reverse-engineer-anything` | Reverse engineer native, managed, Electron/JavaScript, packaged, firmware, and browser targets with REA, and b… |
| `token-coach` | Coaches a token-efficient Claude Code or Codex setup from the user's own usage data. Use when planning a build… |
| `token-dashboard` | Answers what a past session cost ("the Garden session yesterday", a session id) with a priced number, and open… |
| `token-optimizer` | Audits a Claude Code or Codex setup for context-window waste, fixes it with the user's approval, and measures… |

## How to use

1. Pick the closest row above for the task at hand.
2. Read `.polydev/reference/agent/<dir>/SKILL.md` in full.
3. Apply it to the actual files in `src/`, then say what changed because of it.

Reading a skill is not the deliverable. If nothing here fits, say so instead of
forcing an irrelevant skill onto the problem.
