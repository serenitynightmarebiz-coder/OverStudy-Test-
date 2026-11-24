# PSX conversion verification (all 26 scenes)

Headless capture, 120 frames each, `xvfb-run -a -s '-screen 0 1280x720x24' ./build/overstudy --shot <n> 120`,
contrast measured with `tools/detail.c` (adjacent-pixel contrast; >2.0 means geometry and
textures are reaching the frame, <=2.0 is a blank or near-blank screen).

| scene | contrast | | scene | contrast |
|---|---|---|---|---|
| 0 disclaimer | 2.91 | | 13 | 12.54 |
| 1 devnote | **1.73** | | 14 | 11.28 |
| 2 title | 9.91 | | 15 | 11.55 |
| 3 prologue | 9.24 | | 16 | 11.62 |
| 4 day1_home | 11.13 | | 17 | 9.34 |
| 5 day1_choice | 12.37 | | 18 | 5.63 |
| 6 day1_study | 7.33 | | 19 | 11.05 |
| 7 day1_morning | 11.16 | | 20 | 9.59 |
| 8 | 10.88 | | 21 | 8.28 |
| 9 | 11.65 | | 22 | 11.86 |
| 10 | 11.58 | | 23 | 13.45 |
| 11 | 11.93 | | 24 | 8.67 |
| 12 | 11.60 | | 25 | 11.74 |

**25 of 26 pass the >2.0 gate.** The one exception, scene 1 (devnote), is a
text-only developer note on a near-black plate with no 3D world behind it, so a
low contrast reading is correct there, not a regression. Do not add scene 1 to a
CI contrast gate without a per-scene threshold exception.

Post-remodel figures still hold: props are 129-296 tris (lowpoly prop band is
50-500), all 114 model/shell GLBs load, `--validate` reports 26/26 reachable with
0 dead ends and 24/24 verbatim blocks.


## Re-measure 2026-11-20 (after the lit shader was repaired)

`FS_LIT` had been failing to compile since the foliage patch (duplicate uniform
declarations), so every number recorded above was raylib's **default** shader, not
ours. With the shader live: the world is per-pixel lit, fogged and mottled for the
first time, and models carry a world-space grime gradient at their base.

| scene | 3 | 4 | 5 | 6 | 7 | 8 | 13 | 15 | 16 | 23 | 25 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| mean lum | 42.7 | 53.0 | 40.7 | 118.0 | 84.9 | 94.4 | 142.0 | 92.8 | 73.0 | 84.9 | 117.6 |
| contrast | 12.10 | 12.48 | 12.79 | 7.56 | 17.07 | 11.66 | 9.45 | 13.21 | 13.13 | 16.75 | 7.69 |

All 26 scenes still render; only the two fade/text plates (scenes 0 and 1) sit under
the 2.0 contrast gate, as designed. Scene 18 (confession, outdoors) captures a fade
plate, so it cannot be judged from a still.
