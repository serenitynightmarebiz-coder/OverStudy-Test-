# HANDOFF PROMPT — paste this into a fresh agent session

You are working on **OVERSTUDY**, a C++17 + raylib narrative game in `/workspace/Overstudy`.
Read this whole brief before touching anything. It exists because a fresh session has
none of the prior conversation, and several things here are load-bearing.

## What the game is

A short first-person narrative game about a student studying for exams while his mental
health deteriorates. 26 scenes, 24 verbatim narrative blocks, branching choices, a
study minigame, an inspect system and a 3-digit code puzzle.

## Hard constraints — violating these is a regression

1. **Never alter or cut the 24 verbatim narrative blocks.** `overstudy --validate`
   reports `verbatim blocks found: 24/24`. That number must never drop.
2. **No pause menu, no quit-to-title, no restart-scene.** This is deliberate and is
   recorded in `Overstudy/design/COURT-VERDICT.md`. The story is about having no exit.
3. **`--validate` must stay at `reachable: 26/26 unreachable=0 deadEnds=0`.**
4. **One source list, two build systems.** If you add a `.cpp`, add it to BOTH
   `Overstudy/CMakeLists.txt` and `Overstudy/android/app/src/main/jni/CMakeLists.txt`.
5. **Never fork a source file for Android.** Use `#if defined(__ANDROID__)`.
6. C++17, no raw `new`/`delete`, `snprintf` not `sprintf`, `PascalCase` types,
   `camelCase` functions, `g_` prefix for file-static state, `G` for the global `Game`.

## How to build and verify — do this every time

```sh
cd /workspace
cmake -S Overstudy -B Overstudy/build          # first time only
cmake --build Overstudy/build -j1              # -j1: the sandbox is memory-tight
cd Overstudy && ./build/overstudy --validate   # must print OK, 0/0, 24/24
```

Headless render check (proves pixels actually reached the frame):

```sh
cd /workspace/Overstudy
timeout -k 3 25 xvfb-run -a -s '-screen 0 1280x720x24' \
  ./build/overstudy --shot 6 12
gcc tools/detail.c -o /tmp/detail -lraylib -lGL -lm -lpthread -ldl
/tmp/detail shot_6.png        # contrast must be > 2.0; <= 2.0 means a blank screen
```

Run the binary from inside `Overstudy/` — fonts load from relative `assets/` paths.

## What was just completed (do not redo)

The study minigame was reworked so it is not the same 4-choice quiz every night:

- **Answers are ruled lines on a worksheet**, not buttons. `G.studyCursor` picks the
  line; tap, ↑/↓ + Enter, or 1–4 writes the answer. Input and draw share one local
  layout struct (`L.Line(i)`) inside `UpdateStudy`/`DrawStudy` so hit-boxes cannot
  drift from the drawn lines.
- **Night escalation now changes what you do, not just what you see:**
  - night ≥ 3 — the clock runs faster: `2 + (night-2)*0.9` minutes per real second
  - blank-out — snaps `G.studyCursor` back to line 0, so the answer is lost
  - night ≥ 4 — the page text fades out after 6s of reading (`g_qAge`), so the
    verb becomes "get it before it disappears" rather than "recall"
- **Choices now cost something.** Two meters: `G.focus` and `G.friends` (new).
  `Choice()` gained four optional delta args. The deltas ride in `Step`'s existing
  unused `f0`/`f1`/`i0`/`target.x` fields so `Step` keeps its size and old saves load.
  `ApplyChoiceCost()` in `ui.cpp` applies them on both the normal and forced paths.

Files touched: `src/ui/ui.cpp`, `src/engine/game.h`, `src/story/story.cpp`.

## What to do next (highest value first)

1. **Nights 4–5 still lack a distinct verb.** The fade helps, but night 5 ("recall" —
   you know the answer, the points are already gone) is still mostly visual.
   Make the last nights play differently, not just look worse.
2. **The `friends` meter is set but never read.** It should affect later scenes or the
   ending, otherwise the trade is cosmetic. This is the cheapest real win.
3. Consider surfacing both meters in the HUD so the player can feel the trade.

## Assets

19 low-poly props were generated procedurally with Kiln at `assets/props/*.glb`
(152 KB total, all QA-accepted). The game loads `assets/models/<kind>.glb` from
`src/world/interact.cpp` for exactly these kinds: `lamp, plant, clock, chair,
bookshelf, desk, bed`. Kiln programs live in `tmp/kiln-install/*.kiln.js` and the
generator is `tmp/gen_props.mjs` — regenerate with `node tmp/gen_props.mjs` then
`sh tmp/render_all.sh`. **Do not** hand-edit the GLBs.

## Style of work expected

- Smallest complete change that works. Reuse existing fields before widening structs.
- No new dependencies.
- Verify with the two harnesses above before claiming anything works.
- If you are stuck on a large read-heavy task, delegate it rather than guessing.
