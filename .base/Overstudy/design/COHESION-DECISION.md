# Decision: do not split the low-cohesion modules

`src/graphify-out/GRAPH_REPORT.md` flags seven communities as "weakly
interconnected" and asks whether they should be split. Weighed as risk against
quality, the answer is **no** for all of them. The graph is measuring the wrong
thing in most cases, and the one real case (gfx.cpp) does not pay for itself.

## What the numbers actually mean

| Community | Cohesion | What it is | Split verdict |
|---|---|---|---|
| `Game` | 0.03 | a 55-field record type | no — a struct's fields never connect to each other |
| `Step` / `StepKind` / `RoomId` / `Pose` | 0.10–0.29 | enums plus their helpers | no — enum constants are leaves by definition |
| `gfx.cpp` | 0.07 | 1134 lines: textures, shaders, draws | no — see below |
| `main.cpp` | 0.08 | loop, camera, UI, capture, self-check | no — extraction is possible but buys nothing player-visible |
| `interact.cpp` | 0.06 | hotspot table + draw path | no |
| `recorder.cpp` | 0.06 | one self-contained module | no |
| `audio.cpp` (SndId) | 0.07 | synthesis + playback | no |

242 of the "isolated nodes" are the `TEX_*` texture-id enum. Enum constants have
no call edges to give them, so every enum in the codebase lowers cohesion and
inflates the isolated count. Deduct them and gfx.cpp is not an outlier: a 48-node
community containing six shader strings, nine texture generators, a dozen draw
helpers and the render-target lifecycle is a *graphics black box*, which is the
normal shape for a renderer.

## Risk against quality, concretely

- **Quality gain: none visible.** Every one of the flagged files presents one
  public interface (`Gfx::`, `World::`, `Interact::`, `Aud::`, `Rec`). Callers
  cannot tell whether the implementation is one file or four, and no player can.
- **Risk: real and immediate.** The only safety net is `--validate` (story graph,
  not rendering) plus captures. A split of `gfx.cpp` moves the shader strings,
  the light uniforms and the texture table across translation units; the specific
  failure mode already seen twice in this repo is a shader that silently fails to
  compile and falls back to raylib's default, which changes every frame in the
  game while `--validate` still passes. `main.cpp` is worse: 1400 lines holding
  the two input paths, the capture hooks and the auto-play harness that all of
  the evidence depends on.
- **Cost of reversal** is high: a bad split lands as one large commit that is
  hard to bisect against frame diffs that are not deterministic (lamp pulse and
  TV flicker are wall-clock driven).

## What was worth doing instead

The same effort went into things a player can see, each verified by capture:

- Day 10 hallucination beat (a figure he catches and explains away).
- Title screen reachable by keyboard at all (selection + Up/Down/Tab).
- Rooftop landmarks (tank bands and legs, head-house roof slab, lighter coping,
  +4 mean luminance) so the day-47 edge has something to read against.
- A parent pacing the back of the living room on `day1_cry`.
- `docs/ux-paths`, `docs/ux-flow`, `docs/ux-review`.

## If it is ever split

Order, in case a future change makes this worth paying for: `gfx.cpp` first and
alone (textures / shaders / draws, with the shared state behind one internal
header), verified by an A/B frame diff of three scenes plus `OV_DEBUG=1` proving
`LIT locs` and `LITN locs` are still live. Then `main.cpp`. Never the structs and
enums: their cohesion is a property of the language, not of this codebase.
