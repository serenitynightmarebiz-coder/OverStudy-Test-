# Visual review without a browser

`ux-visual` and `ux-walker` are written for web apps: they drive Playwright,
screenshot each surface and measure the DOM. OVERSTUDY is a native raylib game and
this project forbids installing browser automation, so the same loop is done with
the game's own tools. This file records the substitution so the next agent does
not try to install a browser.

| Skill step | Web version | OVERSTUDY version |
|---|---|---|
| Reach a surface | navigate to a URL | `--shot <scene> <frames>`, `OV_STEP=<step>` |
| Screenshot | Playwright screenshot | `xvfb-run … --shot` writes `shot_<scene>.png` |
| See it | the agent looks at the image | `look_at_image` on the PNG (must live under the repo) |
| Measure layout | DOM geometry audit | `Overstudy/tools/probe.c`, `imgstat`, `detail`, `colorcount` |
| Colour/typography | computed styles | `FS_POST` uniforms, `Gfx::TextW`, font sizes in `ui.cpp` |
| Fidelity to the reference | design tokens | `design/PSX-VERIFY.md`, `tools/texprobe.py` (31–32 colours / 64 px) |
| Walk the journeys | click through pages | `--auto <secs> a|b` + `logs/game-*.log` STEP/SCENE lines |

Rules that came out of doing it this way:

- Judge colour only from `OV_COLOR=1` frames: Part 2 drains colour and any capture
  that forces Part 2 reachable (i.e. every `--shot`) would otherwise be grey.
- `OV_NOHUD=1` for art checks, HUD on for UI checks — the title buttons and the
  cover lettering are HUD, so a `OV_NOHUD` title frame shows a blank book.
- Captures are not deterministic (lamp pulse, TV flicker are wall-clock driven),
  so judge lighting from a luminance grid, not a single mean.
