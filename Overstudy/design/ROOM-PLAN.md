# OVERSTUDY — room & map plan (PS1 horror)

Companion to `MODEL-PLAN.md`. That file covers props and characters; this one
covers the **13 rooms** and how they connect. Same conventions apply.

Read the aesthetic note in `MODEL-PLAN.md` first — PS1/PSX, flat colour, horror.

---

## The constraint that decides the whole approach

**Everything is GLB.** Rooms, shells, furniture, characters, set dressing — all of
it is authored as `.glb` and loaded at runtime. The procedural `Gfx::Box()` path in
`src/world/rooms.cpp` is legacy and is being retired.

### The one thing that must happen first

Rooms are currently lit by `Gfx::Shade(at, base)` (`src/world/rooms.cpp:17-52`), a
**CPU-baked** lamp falloff: each primitive asks "how far am I from the desk lamp"
and gets a darker colour back. That is what makes the study read as one pool of
lamp light with darkness pressing in.

The GPU path does not exist. `src/engine/gfx.cpp:255` says it plainly:

> `VS_LIT never ran, because shLit is loaded but never bound.`

So `shLit` is dead code. A GLB room drawn with `DrawModel` gets **no falloff at
all** — a flat, evenly-bright room. In a horror game whose entire visual language
is "the lamp is the only light", that is the single worst thing that can happen.

### The rule

> **Bind `shLit` before generating room GLBs.** The engine migration is a
> prerequisite, not a follow-up. Generate rooms into a lit engine, or the art
> direction is unrecoverable and every room needs re-authoring.

Migration order:

1. Bind `shLit` in `Gfx::BeginScene()` and push its uniforms each frame
   (`lightPos`, `lightColor`, `lightRange`, `ambientColor`, `fogColor`,
   `fogDensity`, `camPos` — all already located in `gfx.cpp:412-419`).
2. Verify a single test GLB room renders with falloff (contrast check + eyes).
3. Only then generate the 13 room GLBs from `rooms.json`.

Do not run step 3 before step 2 passes.

### A related bug, already fixed

`src/world/interact.cpp:168-176` used to draw every loaded prop with `WHITE`,
which made props ignore the lamp completely. It now tints through
`Gfx::Shade(it.pos, WHITE)` so props darken with the room. This is the interim fix;
once `shLit` is bound, both props and rooms move to real per-pixel lighting and the
CPU tint is removed.

---

## The map

The game is linear with two branches; rooms are not a free-roam map, they are
scenes the story cuts between. Connectivity as the script actually plays:

```
                    ROOM_TITLEDESK  (title, book only)
                            |
                    ROOM_AUDITORIUM (prologue, podium speech)
                            |
        +-------------------+-------------------+
        |                                       |
   ROOM_LIVING  <--->  ROOM_STUDY  --->  ROOM_KITCHEN
        |                   |                   |
   ROOM_HALL            ROOM_ROOFTOP       ROOM_STREET
        |                   |
   ROOM_CLASSROOM      (day 47 ledge)
        |
   ROOM_STAFF (teacher office)
        |
   ROOM_EXAM
        |
   ROOM_TUITION
        |
   ROOM_STREET
        |
   ROOM_ROOFTOP  (ending)
```

`ROOM_BLACK` is the void used for fades and cards — it needs no geometry.

**Reuse matters more than variety.** `ROOM_STUDY` carries the most scenes and
is seen most often; it should get the most dressing. `ROOM_EXAM`,
`ROOM_STAFF` and `ROOM_TUITION` appear briefly and can share a generic
"institutional room" dressing set with different wall colours.

---

## Room dimensions (exact, from `rooms.cpp`)

Do not guess these — the shell is already built and the walker is bounded to it.

| Room | Shell W×D×H (m) | Floor | Notes |
|---|---|---|---|
| `ROOM_STUDY` | 4.2 × 4.6 × 2.6 | wood | hero room, most scenes |
| `ROOM_LIVING` | 6.0 × 5.0 × 2.7 | wood | family scenes |
| `ROOM_AUDITORIUM` | ~12.0 × 10.0 × 6.4 | none | **no `Shell()`** — built from a 12 m stage + backdrop |
| `ROOM_CLASSROOM` | 8.0 × 7.0 × 3.0 | tile | |
| `ROOM_EXAM` | 9.0 × 8.0 × 3.2 | tile | largest interior |
| `ROOM_STAFF` | 5.0 × 4.4 × 2.8 | wood | teacher office |
| `ROOM_TUITION` | 4.6 × 4.2 × 2.6 | wood | |
| `ROOM_HALL` | 2.2 × 9.0 × 2.5 | tile | corridor, narrow |
| `ROOM_KITCHEN` | 4.0 × 3.6 × 2.5 | tile | |
| `ROOM_STREET` | 7.0 wide × 40 long | — | exterior, no shell |
| `ROOM_ROOFTOP` | 16.0 × 14.0 | — | exterior, no shell |
| `ROOM_TITLEDESK` | desk 2.4 × 1.2 | — | title card, no shell |
| `ROOM_BLACK` | — | — | void, no geometry |

Interiors get a **0.6 m clearance ring** — nothing generated may sit closer than
0.6 m to a wall, or the walker clips into it.

---

## What to generate, per room

Each room gets a **dressing set**: the GLB objects placed inside the room shell.
The shell itself is also GLB (see the migration note above). Counts are per unique
model, before instancing.

### `ROOM_STUDY` — the hero room (18 models)

The room the game lives in. Highest detail budget.

`study_bed`, `study_desk_chair`, `bookshelf_tall`, `schoolbag_slumped`,
`textbook_stack`, `timetable_card`, `wall_calendar`, `curtain_window`,
`floor_rug`, `wall_socket`, `cable_tangle`, `wastebasket`,
`glass_water`, `pen_cup`, `paper_stack`, `desk_drawer`, `slippers`, `poster_faded`

### `ROOM_LIVING` (12)

`sofa_3seat`, `crt_tv`, `tv_unit`, `coffee_table`, `family_photo`,
`rug_living`, `ceiling_light`, `side_table`, `magazine_stack`,
`wall_clock_living`, `curtain_long`, `shoe_pair`

### `ROOM_AUDITORIUM` (10)

`podium`, `mic_stand`, `trophy_shelf`, `trophy`, `audience_seat`,
`stage_curtain`, `stage_step`, `banner`, `speaker_cabinet`, `cable_run`

### `ROOM_CLASSROOM` (14)

`blackboard`, `chalk_tray`, `student_desk`, `student_chair`, `teacher_desk`,
`teacher_chair`, `wall_clock_class`, `notice_board`, `map_roll`,
`ceiling_fan`, `fluoro_panel`, `wastebasket`, `door_frame`, `window_bars`

### `ROOM_EXAM` (8) — reuse institutional set

`exam_desk`, `exam_chair`, `invigilator_desk`, `wall_clock_exam`,
`paper_stack`, `pen_lot`, `water_bottle`, `bag_pile`

### `ROOM_STAFF` (9)

`office_desk`, `office_chair`, `filing_cabinet`, `paper_stack`,
`notice_board`, `bookshelf_office`, `desk_lamp_office`, `phone_landline`,
`plant_dead`

### `ROOM_TUITION` (9) — reuse institutional set

`tuition_table`, `tuition_chair`, `whiteboard`, `marker_tray`,
`ceiling_fan`, `book_stack_tuition`, `window_small`, `bag_floor`, `clock_tuition`

### `ROOM_HALL` (7)

`hall_clock`, `shoe_rack`, `coat_hook`, `umbrella_stand`, `wall_frame`,
`light_bulb_hanging`, `doormat`

### `ROOM_KITCHEN` (10)

`fridge`, `kettle`, `stove`, `sink_unit`, `counter_run`, `wall_cabinet`,
`plate_stack`, `cup`, `dish_towel`, `bin_kitchen`

### `ROOM_STREET` (11) — exterior

`street_lamp`, `bin`, `kerb_section`, `scooter`, `shop_shutter`,
`fence_post`, `fence_rail`, `house_block`, `window_lit`, `utility_pole`,
`road_marking`

### `ROOM_ROOFTOP` (9) — exterior

`water_tank`, `roof_door`, `antenna`, `ac_unit`, `clothes_line`,
`parapet_section`, `vent_pipe`, `chair_broken`, `city_block`

### `ROOM_TITLEDESK` (3)

`hero_book`, `desk_surface`, `lamp_title`

**Total unique room models: ~120.** Plus the ~141 props in `MODEL-PLAN.md`,
that is ~260 unique meshes for the whole game — the number in the earlier plan
holds once rooms are included.

---

## PS1 horror — what to actually do

The user's note: *"copy the design style of the olden days of PS1/PSX models
like Pikabuu Home and Bad Parenting 1. Remember it's a horror game."*

Concretely, that means **restraint, not detail**:

| PS1 trait | How it lands here |
|---|---|
| 40–400 tris per object | already the budget; do not raise it |
| Flat colour, 1–3 materials | no textures on models at all |
| Visible facets | **do not smooth-shade**; leave the polygons showing |
| Low-res textures | the game's own `TEX_*` are already 64–128 px, point-filtered |
| Vertex jitter | comes free if we keep vertex density low |
| Fog / draw distance | already in the post shader (`fogDen`) |
| Heavy shadow | the `Shade()` falloff already does this |

**The horror is in the emptiness.** Bad Parenting 1 works because rooms are
under-furnished and the walls are bare. Do **not** fill every room — a room with
four objects reads as more threatening than one with twenty. The counts above
are *maximums*, not targets. `ROOM_STUDY` should feel lived-in; `ROOM_EXAM` and
`ROOM_ROOFTOP` should feel abandoned.

**One deliberate exception:** the study room accumulates. As the game progresses
the same room should get *messier* — more paper, more cups, the chair further
from the desk. That is a per-scene variation of the same dressing set, not new
models.

---

## Generation order

| Batch | Contents | Gate |
|---|---|---|
| **A** | `Gfx::Shade` tint fix in `interact.cpp` | props darken with the lamp |
| **B** | `ROOM_STUDY` set (18) | play the room, nothing clips |
| **C** | Institutional set: `ROOM_EXAM`, `ROOM_STAFF`, `ROOM_TUITION` (26) | shared models reuse cleanly |
| **D** | `ROOM_LIVING`, `ROOM_HALL`, `ROOM_KITCHEN` (29) | |
| **E** | `ROOM_CLASSROOM`, `ROOM_AUDITORIUM` (24) | largest interiors |
| **F** | Exteriors: `ROOM_STREET`, `ROOM_ROOFTOP` (20) | fog hides the far edge |

Batch **A** first, always. It is one line and it decides whether every model you
generate afterwards looks right in context.

---

## Prompt for the generator

> Generate a low-poly PS1-era horror game prop as a single `.glb` (binary glTF
> 2.0). Flat vertex colours only — no textures, no normal maps, no PBR. Use 1–3
> materials. Target 40–400 triangles. Do not smooth-shade; leave facets visible.
> Up axis +Y, front facing +Z. Origin at the **base centre** of the object so it
> sits on y=0. Author the largest horizontal dimension at approximately 1.0 unit
> (the engine rescales by radius × 2.2). Style reference: PS1/PSX survival horror
> — crude, angular, slightly wrong proportions, muted desaturated palette.
> Object: `<id>`. It must read as `<description>` at 2 m distance in dim light.

