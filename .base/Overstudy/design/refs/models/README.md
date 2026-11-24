# CC0 PSX model references

Measured, not vendored, so our geometry can be compared with a real shipped PS1
asset before modelling rather than after.

## Character: *Low Poly PSX Style Medieval Soldier* (OpenGameArt, **CC0**)

`https://opengameart.org/content/low-poly-psx-style-medieval-soldier-rigged-animated`
-> `medieval-soldier.zip` (1.4 MB: `.blend` + `textures/armor.jpg`, `skin.png`).
Inspected headless with `blender -b ... --python`, printing per-object triangle
counts, material counts, UV presence and image sizes:

| object | tris | verts | materials | UVs | shading |
|---|---|---|---|---|---|
| guard (the character) | **866** | 435 | **5** | yes | smooth |
| spear | 22 | 13 | 0 (shares) | yes | flat |
| cube (ground) | 192 | 98 | 1 | none | flat |
| plane (scenery) | 2 | 4 | 1 | yes | flat |

| texture | size | depth |
|---|---|---|
| armor.jpg | **2048x2048** | 24-bit |
| skin.png | 2048x2048 | 32-bit |

Two corrections to the folklore this project was carrying:

1. **PS1 textures were not always <=256px.** This CC0 asset ships 2048x2048
   colour maps. What makes it read as PS1 is the low triangle count and the flat
   faceted shading, not the texture resolution. (Kenney's *retro* texture pack
   is genuinely 64px - both exist, so "small" is a style choice, not a rule.)
2. **A PSX character carries more geometry and more materials than ours.** Our
   `person_*.glb` are 204-216 tris with 4-5 materials, against 866 tris / 5
   materials here, and - the real gap - ours have **no UVs and no colour
   texture at all**, so all surface variation has to come from the engine.

## What that implies for our pipeline

Keep the measured proportions and tri band, but the honest next step for the cast
and props is UVs plus one small painted colour map per model (the engine-side
mottle in `FS_LIT` is a stand-in for exactly that).
