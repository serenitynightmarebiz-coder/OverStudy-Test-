---
name: graphics
description: Low-poly rendering, procedural textures, shaders, camera work, visual direction, plus capture and frame review.
---

# Graphics, Rendering & Vision

How the game looks on screen: geometry and facet shading, procedural surface textures, camera framing and motion, colour and light, the low-poly visual direction, and reviewing a capture or reference image to turn it into concrete art direction.

Reach for this skill when changing how a surface or object renders, adjusting the camera, judging whether the visuals match the intended style, or reviewing a capture or reference image.

## Skills in this aspect

Each entry is a real skill at `.polydev/reference/graphics/<dir>/SKILL.md`.
Read only the one you need — the summary is enough to choose.

| Skill | What it does |
| --- | --- |
| `aesthetic-direction-framework` | The sensory identity of the game. Not "what does it look like?" but "what does every sense experience in service of the core fantasy?" This is MDA's… |
| `asking-with-evidence` | The user asks a question about a video that was already watched or indexed — "what did they say about X", "what error code appears", "what happens at… |
| `asset-audit` | Audits game assets for compliance with naming conventions, file size budgets, format standards, and pipeline requirements. Identifies orphaned… |
| `camera-systems` | A good camera follows smoothly at any frame rate, leads the action, never shows outside the |
| `configuring-vision` | The user wants to connect an LLM or vision provider, already has an API key, asks "can I use OpenAI/Anthropic/Gemini/OpenRouter", wants local Ollama,… |
| `create-game-assets` | Turn a game's visual intent into a consistent, engine-ready asset set. Treat image generation as |
| `directing-game-visuals` | Directs readable, coherent game visuals. Use when defining visual hierarchy, palette roles, screen composition, event feedback, or reducing generic… |
| `extracting-structure` | The user wants structure pulled out of a watched video — "make chapters for this video", "where does the bug appear in this recording", "turn this… |
| `generating-dot-assets` | Generates transparent pixel-art object assets from a subject and target pixel size using a host-provided image-generation tool, chroma-key removal,… |
| `learning-from-mistakes` | The user corrected an answer about a video — "no, it actually says X", "that's the wrong timestamp", "you misread the error code" — or asks why a… |
| `procedural-gen` | Generate levels, terrain and drops from rules and a seed. The property that matters most is |
| `recovering-from-errors` | A Watch Skill command failed, video download broke, ffmpeg or yt-dlp is missing, a provider returned an error, local vision stopped, or the user asks… |
| `shader-programming` | Shaders run per vertex and per pixel on the GPU. The pipeline, coordinate spaces, UV tricks and |
| `sharing-results` | The user wants to share or hand off what was found in a video — "send this analysis to my team", "make a page I can share", "export the findings",… |
| `video-memory` | The user asks about videos watched in the past or across sessions — "have we watched anything about X", "which video showed that error", "what did… |
| `watch` | Watch any video (URL, stream, or local path) via Watch Skill. Downloads, extracts scene-aware deduped frames, OCRs them, transcribes (captions first,… |
| `watching-videos` | The user shared a video URL, a YouTube/TikTok/stream link, a local video file, a screen recording, a meeting recording, or a playlist/folder of… |

## How to use

1. Pick the closest row above for the task at hand.
2. Read `.polydev/reference/graphics/<dir>/SKILL.md` in full.
3. Apply it to the actual files in `src/`, then say what changed because of it.

Reading a skill is not the deliverable. If nothing here fits, say so instead of
forcing an irrelevant skill onto the problem.
