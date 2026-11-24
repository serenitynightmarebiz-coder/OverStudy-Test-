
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
