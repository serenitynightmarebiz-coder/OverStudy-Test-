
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
