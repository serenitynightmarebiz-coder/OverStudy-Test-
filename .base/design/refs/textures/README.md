# CC0 reference textures

Kenney, *Retro Textures Fantasy* (OpenGameArt, **CC0**), 1.2 MB, 115 textures:
`https://opengameart.org/content/retro-textures-fantasy`. Downloaded and measured
so our procedural surfaces could be matched to a real PS1 texture set rather than
to a description. Eight representative tiles plus the pack's sample sheet are
kept here as the reference; the full archive is not vendored.

Measured with `Overstudy/tools/texprobe.py` over all 117 PNGs in the pack:

| measurement | reference value |
|---|---|
| pixel size | 64x64 or 64x128, no larger |
| colours at 24-bit | ~252-256 |
| colours at PS1 15-bit depth | **exactly 31-32, every file** (median 32) |
| top colour coverage | 1-5% of pixels (no fill dominates) |
| mean luminance | 0.71 (Kenney is a fantasy set; our horror scenes are far darker) |

Reading a sample sheet closely adds: a few main shades plus a lighter highlight
and a shadow, irregular 1px grain rather than an ordered checkerboard, sharp
material edges, and fine repeated detail sitting inside broad blocks of colour.

Applied in `src/engine/gfx.cpp`: `PsxQuantise()` runs inside `Finish()`, so every
generated surface is snapped to 5-bit channels with two octaves of irregular
grain (1px speckle plus a 3px patch). Our six surfaces now measure 13-40 colours
at 15-bit, against the reference's 32 - previously they were continuous 24-bit
gradients.
