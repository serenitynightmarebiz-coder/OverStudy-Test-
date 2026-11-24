# FEEL_TUNING.md — walk-feel and feedback register

Register: **serious/tense** (per `maximizing-game-feel`). Weighty, restrained,
never bouncy. Every effect is presentation-only, clamped, and returns to rest.

## Weak moments found (2026-11-16 pass)

1. Walking — the game's core verb — had zero feedback: no footsteps, no camera
   motion. The player slid silently.
2. Answering a study question flashed text but made no sound, so correct and
   wrong answers felt identical in the hands.

## Effects applied (small tier only; medium/large reserved for story beats
that already carry them: ST_FAINT tilt+thud, forced-choice whisper+thud)

| Event | Bundle | Tuning | Rest state |
|---|---|---|---|
| footstep (each stride half-cycle) | SND_STEP @ 0.26 | stride 7.2 rad/s, scales with analog input (min 0.45) | silent when standing |
| head bob (first person) | sin(phase) * 0.028 m * bobAmt | bobAmt eases 8/s toward 1 moving / 0 standing | camera exactly at eyeH |
| study answer | SND_PEN @ 0.45 + existing flash | one scratch per answer, no layering | none |

## Deliberately rejected

- Look-input smoothing: rejected — "controls remain immediate" outweighs
  smoothness; raw yaw keeps aim honest on mouse and touch drag.
- Camera shake on narrative says/cards: over-juicing routine actions; the
  faint, the override and the cut already own the strong feedback.
- Lateral sway / camera roll: adds nausea risk for little read at 62° fovy.

## Validation thresholds

- Headless: build clean, `--validate` OK, capture contrast > 2.
- By eye (needs a human/cloud device): footsteps sync with stride, bob reads
  as breathing-walk not seasickness, input still registers during any effect.
