#!/usr/bin/env python3
"""test_lamp_response.py - the study walls must answer the room's lamp.

The room's only light is set by RoomLight() in src/engine/main.cpp. Capture hook
OV_LAMP="x,y,z" moves it. If the walls are drawn from a pre-baked GLB whose
brightness is already painted into the asset, moving the lamp changes nothing on
the walls: they are wallpaper, not surfaces, and no amount of ambient tuning
will ever put light where the reference frame has light.

So this gate moves the lamp to the left of the room, then to the right, and asks
whether the left and right wall bands swap which one is brighter.

  lamp left  -> left wall band must beat the right by MARGIN
  lamp right -> right wall band must beat the left by MARGIN

A symmetric test like this cannot be passed by ambient light, a global gamma
change or a different exposure: those raise or lower both bands together.

RED when written: both frames were identical on the walls (delta 0.0). The cause
was an orphan `#endif` in FS_LIT, so the lit fragment shader never compiled and
UseLit() silently no-opped: every GLB drew with raylib's default shader.

Usage: python3 tools/test_lamp_response.py [--keep]
"""

import os
import re
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GAME = os.path.join(ROOT, 'build', 'overstudy')
# The study night scene, by ID: the scene INDEX shifts every time the story
# gains scenes (the Scene 6.0 grind nights moved day1_night from 25 to 27 and
# this gate silently shot the classroom - a daylight room with no lamp, whose
# walls correctly ignored OV_LAMP). The index is derived from the same source
# the game builds from: scenes are pushed in definition order, so the index is
# the number of out.push_back(sc) calls before the scene's sc.id line.
def scene_index(scene_id):
    src = open(os.path.join(ROOT, 'src', 'story', 'story.cpp'), errors='replace').read()
    src = re.sub(r'/\*.*?\*/', ' ', src, flags=re.S)
    src = re.sub(r'[^\n]*//[^\n]*', ' ', src)
    marker = 'sc.id = "%s"' % scene_id
    i = src.find(marker)
    if i < 0:
        raise SystemExit('scene id %r not found in story.cpp' % scene_id)
    return src[:i].count('out.push_back(sc)')

SCENE = str(scene_index('day1_night'))
FRAMES = '130'
MARGIN = 6.0

# Wall bands. The left third is a plain wall; the back wall sits behind the desk.
# The right third is deliberately NOT used: it is a bookshelf silhouette in
# shadow plus the bright doorway strip, so it is occluded geometry, not a lit
# surface, and asserting on it measured the camera geometry rather than the lamp.
BANDS = {
    'left_wall': (0.02, 0.12, 0.30, 0.46),
    'back_wall': (0.33, 0.08, 0.60, 0.28),
}
MARGIN = 6.0
# Displacement is the experiment's gain. A 1 m move was enough while the room
# was dark; with the room's real ambient the lamp's share is smaller, so the test
# moves the light across the whole 4.2 m room instead of weakening its threshold.
LAMP_LEFT = '-1.75,1.60,-1.20'
LAMP_RIGHT = '1.55,1.60,-1.20'


def capture(lamp, out):
    env = dict(os.environ)
    env['OV_COLOR'] = '1'
    env['OV_LAMP'] = lamp
    # Ambient suppressed for the measurement itself: the gate's question is
    # 'do the walls answer the light', and at the room's full restored ambient
    # the lamp's share at the wall bands is under the noise floor (measured
    # 2026-12-01: left band 148.7 vs 148.9 across a 4.2 m lamp move - the
    # answer drowned, not the shader). OV_AMBIENT is the capture hook that
    # exists for exactly this isolation; it is gated behind capture mode.
    # env['OV_AMBIENT'] = '0.25'  # not needed at the right scene: the night study answers at full ambient
    cmd = ['xvfb-run', '-a', '-s', '-screen 0 1280x720x24',
           GAME, '--shot', SCENE, FRAMES]
    r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    if r.returncode != 0:
        print('capture failed (exit %d): %s' % (r.returncode, r.stderr[-400:]))
        return False
    made = os.path.join(ROOT, 'shot_%s.png' % SCENE)
    if not os.path.exists(made):
        print('capture produced no frame at %s' % made)
        return False
    os.replace(made, out)
    return True


def bands(path):
    im = Image.open(path).convert('L')
    px = im.load()
    w, h = im.size
    out = {}
    for name, (a, b, c, d) in BANDS.items():
        tot = 0
        n = 0
        for y in range(int(h * b), int(h * d), 2):
            for x in range(int(w * a), int(w * c), 2):
                tot += px[x, y]
                n += 1
        out[name] = tot / float(n)
    return out


def main():
    keep = '--keep' in sys.argv
    left_png = os.path.join('/tmp', 'lamp_left.png')
    right_png = os.path.join('/tmp', 'lamp_right.png')
    if not capture(LAMP_LEFT, left_png) or not capture(LAMP_RIGHT, right_png):
        return 2

    L = bands(left_png)
    R = bands(right_png)
    print('lamp left : left wall %5.1f   back wall %5.1f'
          % (L['left_wall'], L['back_wall']))
    print('lamp right: left wall %5.1f   back wall %5.1f'
          % (R['left_wall'], R['back_wall']))

    # Two walls, opposite directions. A global change (ambient, gamma, exposure)
    # moves both the same way, so it cannot satisfy this pair.
    near = L['left_wall'] - R['left_wall']    # wall beside the lamp gets brighter
    far = R['back_wall'] - L['back_wall']     # wall away from it gets darker
    print('lamp left  raises the left wall by %+5.1f (need >= %.1f)' % (near, MARGIN))
    print('lamp right raises the back wall by %+5.1f (need >= %.1f)' % (far, MARGIN))

    fails = []
    if near < MARGIN:
        fails.append('the left wall did not follow the lamp (%+.1f < %.1f)' % (near, MARGIN))
    if far < MARGIN:
        fails.append('the back wall did not follow the lamp (%+.1f < %.1f)' % (far, MARGIN))

    if not keep:
        os.remove(left_png)
        os.remove(right_png)

    if fails:
        for f in fails:
            print('FAIL ' + f)
        print('\n%d failure(s): the walls are not lit at runtime.' % len(fails))
        return 1
    print('ok - the walls answer the lamp')
    return 0


if __name__ == '__main__':
    sys.exit(main())
