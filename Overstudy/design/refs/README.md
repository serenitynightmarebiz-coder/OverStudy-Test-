# Reference frames

Downloaded from the Steam store APIs for the two games the visual target is
named after, so the art direction is grounded in the actual shipped look rather
than in description:

- `bp1.jpg`, `bp2.jpg` — *Bad Parenting 1: Mr. Red Face* (appid 3205080)
- `pikabuu_1..4.jpg` — *Pikabuu: Home* (appid 5372620)

What the frames show, and what it changed in `tools/gen_models.mjs`:

| Observed in the references | Rule now applied to our props |
|---|---|
| Edges are soft, irregular, a little lopsided - not evenly bevelled | Parts are offset and mismatched via `w()` wobble; no uniform chamfer skirt |
| Table sides have wavy, inconsistent bands rather than crisp drawer fronts | Desk pulls are a wavy three-segment lip plus drawers at uneven heights, widths and depths |
| Surfaces are mottled/coarse, not uniform flat colour | Palette crushed through `psi()`; parts differ in tone instead of sharing one flat colour |
| Squat, chunky masses with indistinct small silhouettes | Silhouette-first recipes, details only where they read at gameplay distance |
| Almost everything crushed to near-black, one strong accent glow | Dark value band plus a single warm practical light (and `C.red` kept hot) |

Also recorded: legs, uprights and shelves are deliberately unequal (different
thickness or height, one drawer sitting proud, one shelf sagging) because
symmetric geometry is what makes a model read as modern low-poly instead of PS1.

## Provenance and licensing

Two different things live in this folder and they are not licensed the same way.

**The game frames** (`bp1.jpg`, `bp2.jpg`, `pikabuu_1..4.jpg`) are copyrighted
screenshots from the Steam store pages of *Bad Parenting 1* and *Pikabuu: Home*.
They are here as internal art-direction reference: measurement targets, not
shipped content. Nothing in `assets/` or the APK build is derived from them
pixel-for-pixel - only proportions, value bands and material behaviour were
read off them. They should not be committed to a public repository or shipped;
if this ever goes public, delete these files first (the rules they produced are
already written down in the table above, so dropping the images loses nothing).

**The CC0 material** (`textures/`, `models/`) is genuinely redistributable:
Kenney's *Retro Textures Fantasy* and the *Low Poly PSX Style Medieval Soldier*
are both CC0 from OpenGameArt, so attribution is not required - it is recorded
in each folder's README because knowing where a sample came from is useful when
re-measuring it. CC0 covers these files, not the game built on top of them.

## yugg0, *Male Character | PSX / PS1* (measured 2026-11-20)

A freely available PSX-style human, fetched to check our cast against a real one
rather than against our own assumptions. https://yugg0.itch.io/male — measured
headless in Blender 4.3 after importing the shipped FBX:

| Property | Reference | Ours before | Ours now |
| --- | --- | --- | --- |
| Triangles | 952 (6 parts, 498 verts) | 204 | ~600 |
| Head share of height | 0.283 m of 1.726 m = **1/6.1** | 1/5.8 | 1/5.8 |
| Height | 1.726 m, feet at 0.001 | real metres | real metres |
| Materials / maps | 1 material, **one 256x256 atlas** for everything | 5 materials, 5x 64px | 5 materials, 5x 64px |
| Texture luminance | **0.266** mean, 647 colours at 15-bit | 0.32-0.95 | 0.32-0.95 |

Three things this settled:

1. **Head proportion was right.** 1/6.1 measured on a shipped PSX character
   independently confirms the 1/6 read off Pikabuu — our 1/5.8 needs no change.
2. **Dark albedo is correct.** This character's map averages 0.27 luminance, far
   closer to our deliberate dark band than Kenney's 0.71 bright tiles. So the
   "31-32 colours, 1-5% top shade" statistic belongs to Kenney's *surface tiles*,
   not to PSX characters: this one has 647 distinct colours at 15-bit because it
   is a painted atlas, not a tiling material. Do not apply the tile numbers to
   character textures.
3. **The atlas is deliberately not adopted.** A 256px atlas only works because an
   artist hand-unwraps into regions; our UVs are planar at ~3 tiles/m, which needs
   the texture to *repeat*, and atlas cells cannot express repetition. Adopting
   the atlas would mean writing a real unwrapper for marginal gain on a 64px map.

Geometry lessons actually applied: the parts are separated by function (head 224
tris, body 338, arms 144 each, boots 51 each), so limbs read separately; ours now
splits arms and legs away from the torso with a visible gap and separate boots,
and the student's shirt was darkened from 206 to 150 grey to sit in the reference's
value band.

**Licence:** the author states the character is "completely free to use ... personal
and commercial projects", modification allowed, but "you may not claim the character
or its assets as your own work or redistribute them under your own name"; its
basemesh is by Vinrax. We use it as a measurement reference only - no geometry or
texture from it ships in Overstudy - and the extracted frames are gitignored for
that reason.

## Third-party PSX packs adopted as assets (2026-11-20)

Two free packs supply the street cars and the greenery. Both were downloaded
through itch.io's own download API (POST `/<game>/download_url`, then
`/<game>/file/<upload_id>?source=game_download` to get a signed object-store URL;
the store page itself rate-limits scripted GETs with 429, so wait between packs).

| Pack | Licence | Measured |
| --- | --- | --- |
| *PSX Style Cars* by GGBot (ggbot.itch.io/psx-style-cars) | free to use, credit appreciated | 12 cars, **203-380 tris**, OBJ + 128x128 PNG maps (93 colours at 15-bit, luminance 0.56) |
| *Retro PSX Nature Pack* by Elegant Crow (elegantcrow.itch.io/retro-psx-nature-pack) | **CC0**, credit appreciated; textures from AmbientCG, images from Pixabay | 40 FBX models, **8-370 tris**, 101 textures at 128px, 45% of foliage pixels alpha-cut |

Both land inside the psx skill's 50-500 prop band without any rework, which is the
first time a sourced pack has. Conversions live in `assets/library/` as
`car_*.glb` (4 cars), `tree*.glb` (6) and `bush*.glb` (7), regenerated with
`tools/conv_scenery.py` (Blender: normalise by length for cars, by height for
foliage, base at y = 0, front toward +Z).

Two traps this exposed, both now handled in code:

1. **The nature pack's FBX files bind no textures at all** - every material imports
   with an empty image node, so a plain Blender export gives grey foliage. The
   pack's naming is regular (`tree01_summer.png` for `tree01.fbx`), so
   `tools/embed_tex.py` attaches the map by name.
2. **Foliage maps are 45% transparent**, and `FS_LIT` ignored alpha - leaf cards
   rendered as black rectangles. The shader now discards `texel.a < 0.4`, and the
   foliage materials carry `alphaMode: MASK`.

The cars are in the street (`RoomStreet`), but `ROOM_COURTYARD` and
`ROOM_PLAYGROUND` are **never used by any scene** in the story, so the trees and
bushes are staged and ready but currently appear nowhere - they are a library
asset, not a visible change.
