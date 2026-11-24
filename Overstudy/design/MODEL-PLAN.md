# OVERSTUDY — complete low-poly model plan

Every model the game needs, derived from the actual script in
`Overstudy/src/story/story.cpp` (26 scenes, 13 rooms), not from memory.

## Read this before generating anything

**The 50k limit is not the real constraint.** Draw calls and triangle budget are.
The game draws each interactable with `DrawModelEx` at `scale = radius * 2.2`
(`src/world/interact.cpp:172`), one call per item. Everything visual — props,
characters, rooms and their shells — ships as `.glb`. A complete, shippable set
for this game is **~141 unique meshes / ~220 files**. Generating 50,000 would make
the game slower and look worse, because the art direction is deliberately crude —
the existing props are 36–208 triangles each.

**The aesthetic is low-poly with flat colour.** No textures, no PBR maps, no
normal maps. Vertex colours or a handful of flat materials. If a model needs
more than 3 materials, it is too detailed. It should copy the design style of the olden days of PS1/PSX models like how games like Pikabuu Home, etc and Bad Parenting 1 game. Remember it's a horror game.

## Hard conventions — a model that breaks these will not load correctly

| Rule | Value | Why |
|---|---|---|
| Units | metres, real-world scale | rooms are 2.6–3.0 m tall |
| Up axis | **+Y** | raylib / glTF convention |
| Facing | **+Z** is front | matches `DrawModelEx` with yaw 0 |
| Pivot | **origin at base centre**, model sits on y=0 | items are placed at floor height |
| Tri budget | 40–400 tris (hero objects up to 800) | see per-model column |
| Materials | 1–3 flat colours, no textures | art direction |
| File format | `.glb`, binary glTF 2.0 | `LoadModel` |
| Filename | `lowercase_snake_case.glb` | loaded by kind name |
| Location | `Overstudy/assets/models/` | `assets/models/%s.glb` |

**Scale note.** Because the game scales by `radius * 2.2`, author every model so
its largest horizontal dimension is about **1.0 unit**. Then a desk with
`radius 0.30` renders at 0.66× — correct for a 0.75 m desk. Do not author a desk
at 0.75 m tall and expect it to be 0.75 m in game.

---

# TIER 0 — Characters (10 models)

The story names these people. All are stylised low-poly, no faces needed beyond
eye sockets, because the camera never gets close.

| ID | Who | H (m) | Tris | Notes |
|---|---|---|---|---|
| `char_simon` | Simon, 14→15, grade 10 | 1.62 | 600 | the protagonist; school uniform, thin, shoulders down |
| `char_simon_mirror` | Simon, mirror variant | 1.62 | 600 | same mesh, paler skin, darker under-eyes — day 1 "borrowed from someone older" |
| `char_mother` | mother | 1.58 | 550 | |
| `char_father` | father | 1.74 | 550 | |
| `char_teacher` | class teacher | 1.66 | 550 | the one who says "do not study too hard" |
| `char_friend` | best friend, 15 | 1.64 | 550 | stairwell scene, sitting pose |
| `char_tuition_teacher` | tuition teacher (female) | 1.60 | 550 | |
| `char_classmate_a` | generic student A | 1.55 | 400 | classroom filler |
| `char_classmate_b` | generic student B | 1.55 | 400 | |
| `char_audience` | assembly silhouette | 1.50 | 150 | seated, no detail, drawn dark and fading |

Simon needs three poses as separate files (or one file with the rig baked):
`char_simon_stand`, `char_simon_sit`, `char_simon_slump`. The slump pose is for
part2b — "the desk holds you like it missed you".

---

# TIER 1 — Hero objects (22 models)

These carry the story. They get the highest triangle budget and the most care,
because they appear in close-up or are named in the verbatim text.

| ID | Object | W×H×D (m) | Tris | Story anchor |
|---|---|---|---|---|
| `hero_book` | the study book, worn | 0.21×0.05×0.30 | 300 | title screen, "The book is always there" |
| `hero_lamp` | desk lamp, warm shade | 0.18×0.45×0.18 | 400 | "The lamp comes on", "The lamp will still be on" |
| `hero_desk` | Simon's study desk | 1.20×0.75×0.60 | 500 | the desk is the story's centre |
| `hero_chair` | study chair | 0.45×0.90×0.45 | 300 | |
| `hero_clock` | wall clock, stopped 03:17 | 0.30×0.30×0.08 | 250 | "reads 03:17 and has stopped" |
| `hero_timetable` | card timetable on wall | 0.30×0.42×0.01 | 120 | "rewritten on proper card now" |
| `hero_page` | single sheet of paper | 0.21×0.001×0.30 | 20 | "empty except for a single sheet" |
| `hero_exam_paper` | exam paper, one red mark | 0.21×0.001×0.30 | 40 | "One red mark" |
| `hero_report_card` | report card | 0.21×0.001×0.15 | 40 | day 18 results |
| `hero_pen` | pen | 0.01×0.14×0.01 | 60 | "nine pens and one clock" |
| `hero_phone` | phone, screen lit | 0.07×0.005×0.14 | 120 | "Your phone buzzes" |
| `hero_glass_water` | glass of water, untouched | 0.07×0.12×0.07 | 90 | "a glass of water, untouched" |
| `hero_tea_cup` | cold tea | 0.08×0.09×0.08 | 90 | "The tea goes cold the way it always does" |
| `hero_plate` | plate | 0.24×0.02×0.24 | 60 | "You eat standing up now" |
| `hero_podium` | assembly podium | 0.60×0.95×0.44 | 250 | prologue |
| `hero_mic` | microphone on stand | 0.10×1.20×0.10 | 180 | prologue speech |
| `hero_trophy` | trophy | 0.14×0.30×0.14 | 200 | "his prizes" |
| `hero_blackboard` | blackboard | 4.60×1.60×0.06 | 150 | classroom |
| `hero_ledge` | rooftop parapet / ledge | 6.00×0.90×0.30 | 200 | day 47, "Walk to the edge" |
| `hero_stairwell` | stairwell steps + rail | 2.00×2.40×1.20 | 500 | confession scene |
| `hero_fridge` | fridge, humming | 0.70×1.70×0.65 | 250 | "the fridge hums in the kitchen" |
| `hero_mirror` | mirror | 0.50×0.70×0.03 | 60 | "In the mirror his face" |

---

# TIER 2 — Interactables (48 models)

These are the items the player walks up to and inspects. `src/world/interact.cpp`
currently registers only 7 kinds across 3 rooms. Each needs to be **visually
distinct at 2 m distance**, because the player must find them by looking.

The 7 existing kinds must keep their filenames (`desk`, `lamp`, `clock`, `chair`,
`bookshelf`, `bed`, `plant`) — `interact.cpp` loads them by name.

## ROOM_STUDY — the room the game lives in

| ID | Object | Tris | Inspect text it must sell |
|---|---|---|---|
| `desk` | study desk | 500 | "The desk is empty except for a single sheet of paper." |
| `bookshelf` | shelf, 3 books | 260 | "One of them has a page dog-eared at day twelve." |
| `lamp` | desk lamp | 400 | "The lamp hums. It has been on since yesterday." |
| `clock` | wall clock | 250 | "The clock reads 03:17 and has stopped." |
| `bed` | bed, dented sheets | 350 | "The sheets are still dented. You did not sleep." |
| `plant` | potted plant | 300 | "the only thing in the flat that is still growing" |
| `chair` | chair | 300 | "A chair pulled out from the table." |
| `schoolbag` | school bag, slumped | 220 | new — for inspect beats |
| `textbook_stack` | stack of textbooks | 180 | new |
| `timetable_wall` | pinned timetable card | 120 | new |
| `lamp_burn` | bright rectangle on wall | 12 | new — "a bright rectangle printed on it" |

## ROOM_LIVING

| ID | Object | Tris | Inspect text |
|---|---|---|---|
| `sofa` | 3-seat sofa | 400 | family scenes |
| `tv` | CRT TV, screen glow | 260 | "murmuring" |
| `tv_unit` | low TV unit | 160 | |
| `coffee_table` | coffee table | 200 | |
| `family_photo` | framed family photo | 80 | new — irony prop |
| `rug` | rug | 24 | new |

## ROOM_CLASSROOM

| ID | Object | Tris | Inspect text |
|---|---|---|---|
| `blackboard` | blackboard | 150 | "The board is full of today's board" |
| `chalk_tray` | chalk + duster | 90 | new |
| `student_desk` | single student desk | 280 | new — distinct from Simon's desk |
| `teacher_desk` | teacher's desk | 320 | new |
| `wall_clock_class` | classroom clock | 250 | new |

## ROOM_EXAM

| ID | Object | Tris | Inspect text |
|---|---|---|---|
| `exam_desk` | exam hall desk | 280 | "nine pens and one clock" |
| `exam_chair` | exam chair | 240 | |
| `invigilator_desk` | invigilator desk | 320 | new |

## ROOM_STAFF — teacher's office

| ID | Object | Tris | Inspect text |
|---|---|---|---|
| `office_desk` | office desk | 340 | day 1 office, day 18 results |
| `filing_cabinet` | filing cabinet | 260 | new |
| `paper_stack` | stack of papers | 120 | new |
| `notice_board` | notice board | 140 | new |
| `office_chair` | office chair | 300 | new |

## ROOM_TUITION

| ID | Object | Tris | Inspect text |
|---|---|---|---|
| `tuition_desk` | tuition desk | 280 | "Words are moving in the book" |
| `whiteboard` | whiteboard | 130 | new |
| `ceiling_fan` | ceiling fan | 220 | new — rotates |
| `tuition_table` | teacher's table | 300 | new |

## ROOM_STREET

| ID | Object | Tris | Inspect text |
|---|---|---|---|
| `street_lamp` | sodium street lamp | 280 | "Sodium light on the pavement" |
| `bin` | dustbin | 140 | new |
| `kerb` | kerb section | 40 | new — tileable |
| `scooter` | parked scooter | 420 | new |
| `shop_shutter` | closed shop shutter | 120 | new |
| `stairwell_step` | stairwell steps | 300 | new — confession scene |

## ROOM_ROOFTOP

| ID | Object | Tris | Inspect text |
|---|---|---|---|
| `water_tank` | rooftop water tank | 300 | new |
| `roof_door` | rooftop door, unlocked | 200 | "The door to the roof was never locked" |
| `antenna` | TV antenna | 180 | new |
| `ac_unit` | AC outdoor unit | 240 | new |
| `clothes_line` | clothes line + pegs | 120 | new |

## ROOM_HALL / ROOM_KITCHEN

| ID | Object | Tris | Inspect text |
|---|---|---|---|
| `hall_clock` | hall clock | 250 | "The clock in the hall ticks twice" |
| `shoe_rack` | shoe rack | 200 | new |
| `coat_hook` | coat hooks | 90 | new |
| `fridge` | fridge | 250 | "the fridge hums" |
| `kettle` | kettle | 160 | new |
| `sink_unit` | kitchen sink + counter | 320 | new |
| `stove` | stove | 280 | new |

## ROOM_AUDITORIUM

| ID | Object | Tris | Inspect text |
|---|---|---|---|
| `podium` | podium | 250 | prologue |
| `trophy` | trophy | 200 | "his prizes" |
| `audience_seat` | auditorium seat | 120 | new — instanced 45× |
| `curtain` | stage curtain | 90 | new |

