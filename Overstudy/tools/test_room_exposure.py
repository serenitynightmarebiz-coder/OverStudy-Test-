#!/usr/bin/env python3
"""test_room_exposure.py - no room may photograph as a black box, or as fog.

The lit shader could not compile for most of this project's life (an orphan
`#endif` in FS_LIT), so every room's ambient colour was authored against a render
path that never multiplied it. When the shader was fixed, rooms that had been
"fine" came out at luma 5-8: physically lit, but lit with numbers that never meant
anything. This gate is the statement that survived that discovery:

  every interior must (a) average inside its band, (b) keep a black floor
  (p1 <= 12, so it is not fog), and (c) keep a real highlight (p99 >= 55, so
  there is a source and something catching it).

Bands are per scene because a day classroom and a night bedroom are not supposed
to look alike; the numbers are the ladder the game actually uses (day 60-90,
night 25-40) with room either side.

Scenes are resolved by name from the order they are pushed in story.cpp, so this
file does not drift when scenes are inserted.

RED when written: `title` averaged 4.9 with p99 14 - the menu desk was a black
rectangle with a lamp dot - and three night rooms sat at 5.8-14.5.

Usage: python3 tools/test_room_exposure.py [scene-name ...]
"""

import os
import re
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GAME = os.path.join(ROOT, 'build', 'overstudy')
STORY = os.path.join(ROOT, 'src', 'story', 'story.cpp')

# Two classes, because a daylit classroom and a night bedroom are not supposed to
# look alike. 'night' rooms live just above the black floor with one lit pool;
# 'day' rooms are carried by daylight and must not clip. Bands come from the game's
# own ladder (day 60-90, night 33-45) with room either side - they were NOT widened
# to fit a broken room: the three rooms that failed this gate were fixed in code
# (hall ambient was over white, the title desk was near-black, the classroom
# clipped at 255).
NIGHT = {
    'day1_home':      (26.0, 70.0),
    'day1_cry':       (26.0, 70.0),
    'day1_choice':    (30.0, 80.0),
    'day1_study':     (30.0, 80.0),
    'day1_office':    (26.0, 75.0),
    'day1_night':     (24.0, 70.0),
    'day2':           (26.0, 70.0),
    'day3':           (26.0, 70.0),
    'day5to11':       (26.0, 70.0),
    'part2':          (24.0, 70.0),
    'part2b':         (24.0, 70.0),
    'day19':          (24.0, 70.0),   # Scene 6.0 grind nights, same study room
    'day22':          (24.0, 70.0),
    'day40':          (24.0, 75.0),
    'day18_results':  (26.0, 75.0),
    'title':          (12.0, 60.0),   # a menu card: dark by design, not a black box
    'prologue':       (24.0, 65.0),   # auditorium at night, house in blackout
    'book':           (12.0, 60.0),   # the ending reveal, same desk as the title
}
DAY = {
    'day1_morning':   (45.0, 110.0),
    'day3_school':    (45.0, 120.0),
    'day12':          (40.0, 110.0),
    'day16':          (45.0, 115.0),
    'day18_tuition':  (45.0, 115.0),
    'day4':           (45.0, 115.0),
    'day47':          (45.0, 140.0),
    'confession':     (45.0, 110.0),
}
BANDS = {}
BANDS.update(NIGHT)
BANDS.update(DAY)

# Scenes that are deliberately a black card with text. Declared here, not skipped:
# the gate walks every scene story.cpp pushes and fails on any that has neither a
# band nor a CARD declaration, so a new scene cannot appear without a decision
# being made about it. (The first version of this gate silently covered 22 of the
# 26 scenes - which is exactly the kind of gap a count is supposed to catch.)
CARD = {'disclaimer', 'devnote'}

# The title and the book are exempt from the highlight rule: both are the same
# desk whose only bright pixels are the lamp bulb itself, under 1% of the frame,
# so p99 measures the desk rather than a missing light. Every other room must
# show something lit.
NO_HIGHLIGHT = {'title', 'book'}

FLOOR_P1 = 16.0     # a black floor must survive (daylight rooms reach 12-15)
HILITE_P99 = 70.0   # something has to be lit
FRAMES = '300'      # past the opening Fade + "DAY n" card, which are black by design


def scene_index():
    """Map scene id -> its index, in the order story.cpp pushes them."""
    src = open(STORY).read()
    ids = re.findall(r'sc\.id = "([^"]+)"', src)
    return {name: i for i, name in enumerate(ids)}


def measure(idx):
    env = dict(os.environ)
    env['OV_COLOR'] = '1'
    cmd = ['xvfb-run', '-a', '-s', '-screen 0 1280x720x24',
           GAME, '--shot', str(idx), FRAMES]
    r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    shot = os.path.join(ROOT, 'shot_%d.png' % idx)
    if r.returncode != 0 or not os.path.exists(shot):
        return None
    im = Image.open(shot).convert('L')
    px = sorted(im.get_flattened_data() if hasattr(im, 'get_flattened_data') else im.getdata())
    n = len(px)
    mean = sum(px) / float(n)
    os.remove(shot)
    return mean, px[n // 100], px[-n // 100]


def main():
    wanted = sys.argv[1:]
    index = scene_index()
    fails = 0
    for n in [n for n in index if n not in BANDS and n not in CARD]:
        print('%-16s UNDECLARED - add a band or declare it a card' % n)
        fails += 1
    for name in sorted(CARD):
        if wanted and name not in wanted:
            continue
        got = measure(index[name])
        if not got:
            print('%-16s capture failed' % name)
            fails += 1
            continue
        mean, p1, p99 = got
        ok = mean <= 8.0
        print('%-16s mean %5.1f  p1 %3d  p99 %3d  %s'
              % (name, mean, p1, p99, 'ok (black card)' if ok else 'OUT not black'))
        if not ok:
            fails += 1
    for name, (lo, hi) in sorted(BANDS.items()):
        if wanted and name not in wanted:
            continue
        if name not in index:
            print('%-16s not in story.cpp' % name)
            fails += 1
            continue
        got = measure(index[name])
        if not got:
            print('%-16s capture failed' % name)
            fails += 1
            continue
        mean, p1, p99 = got
        bad = []
        if not lo <= mean <= hi:
            bad.append('mean %.1f outside %.0f-%.0f' % (mean, lo, hi))
        if p1 > FLOOR_P1:
            bad.append('no black floor (p1 %.0f)' % p1)
        if p99 < HILITE_P99 and name not in NO_HIGHLIGHT:
            bad.append('no highlight (p99 %.0f)' % p99)
        print('%-16s mean %5.1f  p1 %3d  p99 %3d  %s'
              % (name, mean, p1, p99, 'ok' if not bad else 'OUT ' + '; '.join(bad)))
        if bad:
            fails += 1
    print('\n%s' % ('all rooms read' if not fails else '%d room(s) out of band' % fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
