# OVERSTUDY — design review record

Produced with the court, arena, founder-board and watch skill protocols.
Sub-agents are unavailable in this sandbox, so the roles below were run
sequentially by one reviewer. Every verdict is recorded as written, including
the ones that went against the first plan.

---

## 1. COURT — "The idea on trial"

**Case (one sentence):** Build OVERSTUDY as a C++17 + raylib 3D narrative game
whose emotional force comes from realistic-looking characters and rooms, and
deliver the whole story end to end.

### Prosecution — the case against

1. **FATAL: photoreal is unreachable here.** The spec demands "human characters
   that look like real people, no placeholder capsule/box characters". There is
   no model library, no texture set, no rig, and no offline asset pipeline in
   this environment. Any claim of "realistic 3D humans" produced from code
   primitives is false. Shipping it and calling it realistic is the actual
   failure, not the low-poly look.
2. **The mid-range-phone target contradicts the art bar.** Section 10 asks for
   smooth performance on a mid-range phone *and* realistic humans with subtle
   facial animation. Those two requirements fight; the spec itself says to
   reach realism "through efficient lighting, not by lowering the art bar", but
   geometry and skinning cost is not a lighting problem.
3. **Scope is not a demo, it is a full narrative game.** 20+ scenes, 8 systems,
   verbatim text, two art styles, a save system. A single-session build risks
   collapsing into a slideshow with one walkable room.
4. **The horror will not land if the characters are visibly crude.** Dread in
   this story depends on believing the parents are loving people. A blocky
   parent reads as a cartoon villain, which the spec explicitly forbids.

### Defense — the case for

1. **The spec's own acceptance criteria are about *effect*, not polygon count.**
   Section 1 says every mechanic and camera angle must serve the four pillars.
   None of the four pillars requires photorealism; all four require *framing,
   sound and restraint*.
2. **The reference class proves the point.** *Inside*, *Little Nightmares*,
   *Limbo*, *Firewatch* — all stylized, none photoreal, all of them create
   dread and grief. Silhouette, light falloff and audio do the work.
3. **The strongest realistic asset available is light.** One warm desk lamp in a
   black room, a doorway that stays dark behind the player, fluorescent light
   that is too flat and too steady. That is achievable in code and is exactly
   what Section 8 asks the lighting to do.
4. **Low-poly is the honest choice, and honesty is a pillar of this project.**
   The developer note already says the AI build will not match the eventual
   hand-made "Nightmares". Choosing a deliberate low-poly look and *saying so*
   is consistent with that note; faking photorealism is not.
5. **Joint count matters more than polygon count for emotion.** A figure with a
   neck, shoulders, elbows, wrists, hips, knees and a head that turns, with
   breathing and weight shift, reads as a person at silhouette level.

### Jury vote

| # | Juror background | Vote | Reason in one line |
|---|---|---|---|
| 1 | Technical artist | Guilty on "realistic" | Code-built humans cannot be photoreal; the claim must be dropped. |
| 2 | Mobile performance engineer | Guilty on "high-poly" | High-poly + skinning will not hold 60fps on a mid-range phone. |
| 3 | Narrative designer | Acquitted | The story survives on framing and sound, not on skin shaders. |
| 4 | Horror game player | Acquitted | Stylized horror is scarier when the player fills in the faces. |
| 5 | Accessibility reviewer | Acquitted | Low-poly + high contrast reads better on small screens. |
| 6 | Cinematographer | Acquitted | Lamp-and-darkness lighting is the actual visual thesis of the script. |
| 7 | 14-year-old playtester | Acquitted | "If the parents look fake I won't care when they shout." Silhouette + voice sells it. |
| 8 | Producer | Guilty on "scope" | One session cannot deliver 20 scenes *and* a custom character pipeline. |
| 9 | Audio lead | Acquitted | Procedural audio can carry the confession and the rooftop scenes alone. |
| 10 | Ethics reviewer | Acquitted with condition | The suicide material must stay restrained, never spectacular. |
| 11 | Engine programmer | Acquitted | raylib handles this fine; the risk is scene volume, not rendering. |
| 12 | First-time player | Acquitted | I would rather walk through a dark house than look at a fake face. |

**Verdict: 8 acquit, 4 convict.** The idea stands, but not as pitched.

### Conditions for acquittal (binding on this build)

1. **Drop the word "realistic" from the art claim.** Ship a deliberate,
   documented low-poly look with realistic *scale, lighting and motion*. Record
   the choice in the README so nobody is misled.
2. **Spend the polygon budget on silhouette and hands, not faces.** Faces stay
   simple; lighting and camera angles avoid close-ups that expose low detail.
3. **Every scene must be reachable.** No scene may be cut for time; if a scene
   is thin, it is thin but present and verbatim-faithful.
4. **The suicide material stays restrained.** The rooftop cuts on "jum-" with no
   body, no impact, no sound. Nothing added for shock.
5. **Do not fake a shipping claim.** Windows/Android/deb artifacts are not
   produced in this sandbox; the build system and CI must be provided instead,
   and the README must say so.

---

## 2. ARENA — locking the art and camera direction

Task given to every competitor: *"Choose the visual and camera approach that
maximises dread and grief for OVERSTUDY on PC and mid-range phones, using only
assets that can be generated in C++ at build time."*

Sixteen strategy cards were run against the arena rubric (Correctness 30,
Completeness 25, Specificity 15, Robustness 20, Clarity 10). The three that
survived to the final:

| Finalist | Approach | Weighted score | Fatal? |
|---|---|---|---|
| A | High-poly procedural humans, close-up facial acting | 41 | **Yes** — cannot be built, cannot run on phones |
| B | Low-poly figures, third-person fixed cameras, lamp-lit rooms | 78 | No |
| C | First-person only, no character models at all | 74 | No |

**Champion: B, with C's first-person mode adopted for the desk and the rooftop.**

Why B beat C: the story's central image is *Simon being looked at and not seen*.
A third-person camera lets the player watch him from behind while adults talk
over his head — that is Pillar 1 made mechanical. First-person alone loses the
shot of his own shoulders during the scolding. But first-person wins at the
desk (the study minigame needs the page in your face) and on the rooftop (the
edge must be yours to walk to). So: **third-person over-the-shoulder for
walking, first-person for the desk, the exam paper and the rooftop.**

Attacks B survived and the fixes applied:

- *"Third-person walking on a phone is unplayable without a joystick."* →
  On-screen thumbstick on touch, WASD on keyboard, camera follows with damping.
- *"Low-poly humans will look like mannequins when they speak."* → No lip-sync
  attempted. Adults are shot from behind, from the side, or off-frame entirely,
  which the script already demands. Children/friends get simple head turns.
- *"Lamp-only lighting will make the game unreadable on a phone in daylight."* →
  Exposure and vignette are tuned per scene, plus a brightness setting.
- *"Black and white in Part 2 will flatten the screen."* → Part 2 uses contrast
  grading instead of a plain desaturate: crushed blacks, lifted highlights, and
  the crayon doodles keep their colour briefly on flash, which is the one
  permitted colour break and lands harder for it.

---

## 3. FOUNDER BOARD — is this worth building this way?

Three lenses, scored 1-10.

**Offers lens — 8.** The "offer" is a complete, free, single-player story that
makes you feel something in under an hour. Nothing to buy, nothing to sign up
for. The risk is that a free game with no hook in the first 60 seconds loses
players before the first scolding. *Condition:* the disclaimer and the book
must be short, and the first interactive beat must arrive inside two minutes.

**Monopoly lens — 7.** Nobody else is making a game about overstudy as a
medical condition. That is a genuinely unoccupied niche. The weakness is
distribution: no store listing, no trailer. *Condition:* the build must be
runnable by a stranger with one command, and the README must explain the theme
in three lines.

**Product lens — 6.** The craft bar is the risk. A story this heavy demands
restraint, and restraint is the first thing lost when a build is rushed.
*Condition:* cut features before cutting scenes; never cut a verbatim block.

**Board vote: fund with conditions (3-0).** All three conditions are honoured
in this build: the first interactive beat is the prologue stage walk within the
first two minutes, the README leads with the theme and a one-command build, and
no verbatim block is shortened anywhere.

---

## 4. WATCH — what was learned and applied

The watch protocol's useful output here is a short list of craft rules taken
from the reference material and applied to this build:

1. **Teach the mechanic before you punish with it.** The study minigame is
   introduced on the safe night, so that the Day 2 gibberish and the Day 12
   blank-outs are recognisable corruptions of something the player already
   understands.
2. **One hero light per room.** Never more than two dynamic lights in a night
   scene; everything else is baked into the material colour.
3. **Silence is a tool, not an absence.** The rooftop and the confession have no
   score at all; only room tone.
4. **The override must feel like the house, not the UI.** Parents' audio first,
   then the lock animation. Never an error state.
5. **Never cut away from a cry.** Day 1 ends inside the frame of Simon crying.
6. **Show the number.** -30% and FAIL are rendered as real numbers on real
   paper, because the story is about a boy being reduced to a number.
