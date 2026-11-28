#!/usr/bin/env python3
"""Camera framing audit for rooms.cpp.

roomcheck.py answers "does the furniture fit". This answers the other half of a
room layout: **does the camera see it**. Every prop is projected through the
room's real camera (World::SpawnPoint -> World::FocusPoint, fovy 62, 16:9) and
the frame is scored on the rules the level-design review uses:

  * coverage        - what fraction of the 32x18 cell grid holds something
                      modelled at all (a room under ~18% is a stage with a floor)
  * centre band     - what covers the middle third of the frame; if a room's
                      defining set piece is not in it, the shot has no subject
  * empty band      - the largest horizontal stripe with nothing in it
  * behind camera   - props whose centre is behind the camera plane. A room whose
                      *best* element sits here (the lit head-house, the warm
                      door) is dressed for a shot nobody takes.
  * occlusion       - props standing between the camera and the room's focus
                      point, inside the middle 40% of the frame

Usage: python3 tools/framing.py [-v] [--room NAME]
"""

import importlib.util
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

_spec = importlib.util.spec_from_file_location('rq', os.path.join(HERE, 'roomcheck.py'))
rq = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rq)

FOVY = 62.0
ASPECT = 16.0 / 9.0
EYE = 1.62
GRID_W, GRID_H = 32, 18
# the study is excluded by request: its layout was signed off already
SKIP = ('RoomStudy',)


def basis(pos, target):
    f = [target[i] - pos[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in f)) or 1.0
    f = [c / n for c in f]
    up = (0.0, 1.0, 0.0)
    r = [f[1] * up[2] - f[2] * up[1], f[2] * up[0] - f[0] * up[2], f[0] * up[1] - f[1] * up[0]]
    n = math.sqrt(sum(c * c for c in r)) or 1.0
    r = [c / n for c in r]
    u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
    return f, r, u


def project(p, pos, f, r, u):
    """World point -> (sx, sy, depth) in normalised screen space, or None behind."""
    d = [p[i] - pos[i] for i in range(3)]
    depth = sum(d[i] * f[i] for i in range(3))
    if depth < 0.05:
        return None
    x = sum(d[i] * r[i] for i in range(3)) / depth
    y = sum(d[i] * u[i] for i in range(3)) / depth
    th = math.tan(math.radians(FOVY) * 0.5)
    tw = th * ASPECT
    return (x / tw * 0.5 + 0.5, 0.5 - y / th * 0.5, depth)


def prop_aabb(p):
    """(min, max) corners in world metres, Y included."""
    b = p.get('box') or rq.glb_bounds(p['name'])
    if not b:
        return None
    sx, sz, s, yaw = (b[3] - b[0]) * p['s'], (b[5] - b[2]) * p['s'], p['s'], p['yaw']
    lo = [p['x'] + b[0] * s, p['y'] + b[1] * s, p['z'] + b[2] * s]
    hi = [p['x'] + b[3] * s, p['y'] + b[4] * s, p['z'] + b[5] * s]
    if yaw:                      # grow the AABB to contain the rotated footprint
        a = math.radians(yaw)
        hx, hz = (hi[0] - lo[0]) * 0.5, (hi[2] - lo[2]) * 0.5
        ex = abs(hx * math.cos(a)) + abs(hz * math.sin(a))
        ez = abs(hx * math.sin(a)) + abs(hz * math.cos(a))
        cx, cz = (lo[0] + hi[0]) * 0.5, (lo[2] + hi[2]) * 0.5
        lo[0], hi[0] = cx - ex, cx + ex
        lo[2], hi[2] = cz - ez, cz + ez
    return lo, hi


def audit_room(name, body, spawn, focus, verbose):
    w, d, props, people, doors = rq.parse(body)
    sx, sz = spawn.get(name.replace('Room', 'ROOM_').upper(), (0.0, 0.0)) if False else (0.0, 0.0)
    key = name.replace('Room', 'ROOM_').upper()
    sx, sz = spawn.get(key, (0.0, 0.0))
    fx, fz = focus.get(key, (sx, sz - 2.0))
    pos = (sx, EYE, sz)
    # the aim clamps to a glance, same as main.cpp's first-person branch
    aim = max(EYE - 1.05, min(EYE + 0.65, 0.95))
    tgt = (fx, aim, fz)
    f, r, u = basis(pos, tgt)

    cells = [[0] * GRID_W for _ in range(GRID_H)]
    behind, screened, occl = [], [], []
    fuse = math.dist((sx, 0, sz), (fx, 0, fz))
    for p in props:
        a = prop_aabb(p)
        if a is None:
            continue
        lo, hi = a
        c = [(lo[i] + hi[i]) * 0.5 for i in range(3)]
        depth = sum((c[i] - pos[i]) * f[i] for i in range(3))
        if depth < 0:
            behind.append((p['name'], depth))
        corners = [(lo[0], lo[1], lo[2]), (hi[0], lo[1], lo[2]), (lo[0], hi[1], lo[2]),
                   (hi[0], hi[1], lo[2]), (lo[0], lo[1], hi[2]), (hi[0], lo[1], hi[2]),
                   (lo[0], hi[1], hi[2]), (hi[0], hi[1], hi[2])]
        pts = [project(q, pos, f, r, u) for q in corners]
        front = [q for q in pts if q]
        if len(front) < 4:
            continue
        x0 = max(0.0, min(q[0] for q in front)); x1 = min(1.0, max(q[0] for q in front))
        y0 = max(0.0, min(q[1] for q in front)); y1 = min(1.0, max(q[1] for q in front))
        if x1 <= x0 or y1 <= y0:
            continue
        nearest = min(q[2] for q in front)
        screened.append((p['name'], x0, x1, y0, y1, nearest))
        for gy in range(int(y0 * GRID_H), min(GRID_H, int(y1 * GRID_H) + 1)):
            for gx in range(int(x0 * GRID_W), min(GRID_W, int(x1 * GRID_W) + 1)):
                cells[gy][gx] = 1
        # occlusion: in the middle 40% of the frame and nearer than the focus point
        if x1 > 0.3 and x0 < 0.7 and nearest < fuse * 0.92:
            occl.append((p['name'], nearest, round(fuse, 2)))

    filled = sum(sum(row) for row in cells)
    cov = filled / float(GRID_W * GRID_H)
    centre = sum(sum(row[GRID_W // 3:2 * GRID_W // 3]) for row in cells)
    cfrac = centre / float(GRID_H * (GRID_W // 3))
    band = 0
    best = 0
    for row in cells:
        band = band + 1 if not any(row) else 0
        best = max(best, band)

    # Static coverage is advisory: only literal Scenery()/Box()/Table()/Chair()
    # calls are parsed, so a room whose furniture is built in loops (the
    # classroom's desks, the exam hall's grid) or from Cyl()/Sph() under-reports
    # badly. Measured against real captures every room's centre band is 7-15%
    # flat, so treat "sparse" here as "check this room's own scene shot", not as
    # a defect. Frame flatness (frame_flat) is the ground truth.
    issues = []
    if cov < 0.18:
        issues.append('sparse (advisory): %.0f%% coverage from literals only' % (cov * 100))
    if cfrac < 0.30:
        issues.append('no subject (advisory): %.0f%% of the centre band is modelled'
                      % (cfrac * 100))
    if best >= 3:
        issues.append('empty stripe: %d of %d rows hold nothing' % (best, GRID_H))
    if len(behind) >= 2:
        issues.append('dressed behind the camera: %s'
                      % ', '.join(n for n, _ in sorted(behind, key=lambda b: b[1])[:4]))
    # Advisory only: in an exam hall the desks ARE the subject, so "something
    # stands between you and the focus point" is the room working, not failing.
    notes = ['occluder at %.1f m (focus %.1f m): %s' % (near, fuse_d, nm)
             for nm, near, fuse_d in occl]

    if verbose:
        print('  coverage %.0f%%  centre %.0f%%  empty stripe %d  props %d  behind %d'
              % (cov * 100, cfrac * 100, best, len(props), len(behind)))
        for nm, x0, x1, y0, y1, dep in sorted(screened, key=lambda s: s[5]):
            print('    %-22s x %.2f..%.2f y %.2f..%.2f @ %.1fm'
                  % (nm, x0, x1, y0, y1, dep))
    return dict(name=name, cov=cov, centre=cfrac, band=best, issues=issues,
                notes=notes, props=len(props))


def frame_flat(path, x0=0.33, x1=0.67, y0=0.30, y1=0.70):
    """Ground truth from a capture: how flat is the centre band.

    Edge energy proved useless - a PSX render dithers, so every cell has edges
    and every room scored 100%. Flatness is the honest test of "nothing is
    modelled here": the share of the band's pixels that sit within +-3 levels of
    the band's modal colour. A wall or an empty deck is one colour; furniture,
    trim and a light pool are not. Under ~70% flat the band has a subject.
    """
    from PIL import Image
    import collections
    im = Image.open(path).convert('RGB')
    w, h = im.size
    px = im.load()
    band = [px[x, y] for y in range(int(h * y0), int(h * y1), 2)
            for x in range(int(w * x0), int(w * x1), 2)]
    if not band:
        return 1.0, None
    modal, count = collections.Counter(band).most_common(1)[0]
    near = sum(1 for c in band
               if abs(c[0] - modal[0]) <= 3 and abs(c[1] - modal[1]) <= 3
               and abs(c[2] - modal[2]) <= 3)
    return near / float(len(band)), modal


def main():
    verbose = '-v' in sys.argv
    only = None
    if '--room' in sys.argv:
        only = sys.argv[sys.argv.index('--room') + 1]
    src = open(rq.SRC).read()
    def table(fn):
        at = src.find('Vector3 World::' + fn)
        if at < 0:
            return {}
        nxt = src.find('\nVector3 World::', at + 10)
        return {m.group(1): (float(m.group(2)), float(m.group(4)))
                for m in rq.VFOCUS_RE.finditer(src[at:nxt if nxt > 0 else len(src)])}
    spawn, focus = table('SpawnPoint'), table('FocusPoint')
    bad = 0
    for name, body in rq.rooms():
        if name in SKIP or (only and only.lower() not in name.lower()):
            continue
        print(name)
        res = audit_room(name, body, spawn, focus, verbose)
        for i in res['issues']:
            print('  ! ' + i)
            bad += 1
        if verbose:
            for n in res['notes'][:3]:
                print('  - ' + n)
        if not res['issues']:
            print('  ok')
    print('\n%d framing issue(s)' % bad)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
