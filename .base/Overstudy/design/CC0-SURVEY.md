# CC0 model survey (2026-11-20)

Five additional CC0 packs downloaded through itch's own download API and every model
measured headless in Blender (tris, verts, materials, UV set, texture sizes), then the
maps measured with `tools/texprobe.py`. Purpose: find how shipped PSX props are actually
built, rather than guessing from screenshots.

| Pack | Licence | Models | Tris/model | Materials/model | Map | Notes |
|---|---|---|---|---|---|---|
| ZonPSX — *Free Low Poly PSX Building Pack* | CC0 | 14 (7 doubled as 2-sided) | 798 – 3137 | **1** | one atlas per building | brick facades, window ledges, fire escapes |
| Daniel Jurys — *PSX Derelict Furniture* | CC0 | 6 (GLB + FBX + blend) | 12 – 348 | **1** | 128² / 256² | broken chair, stained mattress, rusty fridge, sagging shelf |
| Kkryy — *Retro PSX Street Furniture* | CC0 | 12 (FBX + blend) | 2 – 766 | **1** | 256² | bin, bin bag, barrel, bottles, crowbar, gas mask, lock |
| Lewie — *PSX Retro Props Pack* | CC0 | 86 (one FBX, 46 784 tris total) | ~544 avg | 1 per object (34 total) | 256² | the interior starter kit: bed, desk, lamp, blackboard, vending machine |
| ALEX — *Chairs & Tables PSX* | CC0 | 18 in one .blend (2 292 tris) | ~127 avg | 1 per object (12 total) | 128² | tables, chairs, wardrobes in 3 wood variants |

## What every one of them does

1. **One material, one texture, per prop.** Universal across all five packs and both
   characters measured earlier. Our generator uses 2–5 materials per prop; that is the
   outlier. It buys tiling (each surface family repeats its own map) at the cost of draw
   state — the honest trade, not an oversight, because an atlas cell cannot express a
   repeating tile.
2. **Maps are 128² or 256².** Ours were 64². Bumped to **128²** for all 638 bound
   materials (`gen_models.mjs` `paintedTilePNG(S = 128)`, `paint_glb.py`
   `painted_rgba(s = 128)` plus a new `--upgrade` mode that re-renders the maps already
   embedded in a GLB from the hue recorded in the image name).
3. **Hand-painted maps are flatter than ours, not more detailed.** ALEX's wood maps are
   **8 colours at 15-bit, top shade 17–30 %, luminance 0.34–0.43**; Kkryy's bin map is
   16 colours at 24-bit and collapses to 2 at 15-bit. Our maps sit at 34–40 shades. So the
   earlier worry that our surfaces were "too flat" was wrong in the other direction — we
   are at the detailed end of the shipped range. Do not chase more noise.
4. **Props are small.** Median 130–550 tris; a fridge is 12 tris, a mattress 44, a bin bag
   62. Detail lives in the paint and in the silhouette break, not in geometry.
5. **One UV set, no second channel, base at y = 0, front +Z** — the conventions our own
   pipeline already uses, confirmed rather than changed.

## Adopted into the game

`assets/library/` now carries `derelict_{chair,couch,fridge,mattress,shelf,vase}.glb`
(already GLB with an embedded map, so they were copied unmodified) and
`street_{trashcan,garbagebag,bottles}.glb` (converted from FBX with `conv_scenery.py`,
textures attached by name with `embed_tex.py`).

Placed where a scene actually renders them:

- `RoomClassroom` (scene 23, day 3): bin + bag on the right, mid-room. Confirmed in a
  reviewed capture — "a small cylindrical bin: a blue/teal body with a dark rim … a dark,
  crumpled sack-like shape … their muted colours fit the room".
- `RoomStaff` (scenes 8/16/19): derelict shelf against the wall, derelict chair on the
  floor.
- `RoomTuition` (scenes 14/15): derelict vase.

Note: `ROOM_HALL` and `ROOM_KITCHEN` exist in `rooms.cpp` but are selected by **no scene**,
so props placed there are invisible. Check `story.cpp` for `ROOM_*` usage before placing
anything.

## Attempted and rejected: one material per prop

`tools/atlas_bake.py` collapses a prop to a single 256/1024px atlas the way the packs
are built: join the meshes, Smart UV Project, then a DIFFUSE colour bake of the existing
per-family tiles into one image. It runs headless and works — `desk.glb` goes 3 materials
-> 1, geometry untouched at 180 tris.

Review killed it. At 256px: "coarse, blocky brown and tan patches … obvious dark,
stretched smears … visible UV seams". At 1024px: "coarse blocky patches rather than
convincing wood grain … the pattern feels uneven and patchwork-like". The atlas is bigger
(206 KB vs 56 KB) and the render is worse at both sizes.

Cause: **Smart UV Project gives every face its own island with its own orientation and
scale**, so the wood grain runs in a different direction on each face. The packs get away
with one material because an artist laid the islands out by hand with a consistent
direction. Our per-family tiles (`wood|cloth|metal|...`, planar projection by dominant
normal axis at a fixed ~3 tiles/m) keep the grain directional on every face precisely
because the projection is shared, not per-face. The materials are the price of that.

Verdict: keep N materials per prop. One material buys ~15 draw calls across seven props
and costs the grain. The script stays in the tree as the experiment it is — read its
output before ever wiring it in.

## Licences

All five are CC0 or "free to use, modify, do not resell as standalone assets". Attribution
not required; recorded in `design/refs/README.md` alongside the earlier packs.


## Cast rebuilt from a shipped character (2026-11-20)

The hand-built cast was the weakest art in the game. It is now derived from yugg0's
*Male Character | PS1/PSX* (952 tris, 498 verts, one 256px atlas, 1.726 m, head 1/6.1):
`tools/conv_person.py` stands the figure at the origin in metres and
`tools/make_cast.py` produces the nine roles by recolouring the atlas by colour
classification (dominant saturated hue = shirt, dark desaturated = trousers and hair,
warm midtone = skin) and scaling each build (1.30-1.78 m tall, 0.90-1.10x wide).

Licence: free for personal and commercial use, modification allowed, no redistribution
as a standalone asset pack; the geometry and atlas ship inside the game only.

Furniture: the ALEX *Chairs & Tables PSX* pack (CC0, 18 objects, 20-278 tris, one
material and one 128px map each) is extracted to `assets/library/alex_*` and now seats
the auditorium and classroom, replacing box geometry that read as benches.

## Cast is nine dressed roles, not one mesh recoloured (2026-11-20)

The first cast pass derived all nine `person_*.glb` from one PS1 male by recolouring
his atlas. That is one person with nine shirts: reviewed as "identical twins" with no
women in the game at all. The cast is now assembled from **five different base bodies**
with **garment geometry added per role**:

| role | base | garment added |
|---|---|---|
| student | Male Character (yugg0) | backpack + shoulder straps |
| teacher | Female Secretary (Vinrax) | long cardigan, bun, hem to the knee |
| kid | Male Character, 1.24 m | orange backpack, peaked cap |
| parent | Cartoon Woman (stephrobertgames) | long coat, handbag, gathered hair |
| guard | Male Character | closed jacket, peaked cap, hi-vis band |
| invigilator | Female Secretary | skirt, lanyard, clipboard |
| shopkeeper | Male Character | apron with neck straps |
| old_man | Gramps (katcho) | flat cap, scarf, cane |
| crowd | Male Character | none (auditorium silhouettes) |

- `tools/build_cast.py` builds bases once each (`conv_person.py`), recolours the atlas
  per role where a hue is wanted, sets the role height and calls `dress_cast.py`.
- `tools/dress_cast.py` adds the garments in Blender, then exports one GLB. Garment
  colour is a generated cloth tile (a tight +-9% ladder); the prop tiles' wider ladder
  reads as candy stripes on a shirt.
- Three of the nine roles are women (teacher, parent, invigilator) and the bases differ
  in height and build as well as clothing.

**Traps found building this:**

- **Bounding-box depth is not the chest.** The arms and hands hang in front of the
  torso, so `bbox.min.y` is out at the hands and a panel offset from it floats in
  mid-air in front of the figure. `dress_cast.py` measures the real torso band
  (vertices within a 0.09 m half-width, waist-to-shoulder) and the real head band.
- **Garment panels must meet at the sides.** Four flat plates read as grey rectangles
  hovering beside the figure. The coat/cardigan shell is now a closed sleeve: front,
  back and two side panels whose depths match, so it reads as cloth.
- **Thin spectacle frames do not survive gameplay distance.** At 420 px the lenses
  vanished inside the head and only the bridge showed, as a bar beside the mouth. They
  were dropped for a hemline, which reads in silhouette.
- **A carried prop without a hand pose reads as a pouch.** A book placed at the waist
  reviewed as "a dark rectangular pouch"; silhouette beats a small prop.
- `.blend` sources have no material, so they exported untextured until `conv_person.py`
  gave them a slot for `embed_tex.py` to write into — and `open_mainfile` leaves no
  window context, so selection must use the plain object API, not `bpy.ops`.

Licences: katcho *Free Character* (Gramps/Granny) is CC0; stephrobertgames *Cartoon
Woman Retro PSX* is public domain/CC0; Vinrax *PSX Female Secretary* is "free to use in
your projects, just credit me" and is credited in `README.md`. Only geometry is
rebuilt — no source atlas is shipped for the Vinrax model beyond the recomposited
roles, which stay inside the game.
