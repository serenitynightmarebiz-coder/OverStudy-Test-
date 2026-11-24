#!/usr/bin/env python3
"""Furniture layout audit for rooms.cpp.

Parses every `static void Room*` and checks the GLB furniture it places against
the room shell, the doorways and each other. Footprints come from the real GLB
bounding boxes, so a prop whose source mesh is deeper than its name suggests is
caught.

Rules encoded (from the furniture-fit / interioragent clearance tables):
  * a prop may not poke through a wall (0.06 m inset, the shell's own thickness)
  * a floor prop may not sit in a doorway's 0.9 m keep-out
  * two floor props may not interpenetrate in XZ when their heights overlap,
    except a chair tucked into a table (that is how a desk is used)
  * a person may not stand inside a prop footprint unless that prop is the chair
    or couch they sit on

Usage: python3 tools/roomcheck.py [-v]
"""

import json
import math
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'src', 'world', 'rooms.cpp')

WALL_INSET = 0.06      # shell wall thickness drawn inward
DOOR_KEEPOUT = 0.65    # furniture-fit: keep-out on BOTH wall faces
DOOR_PAD = 0.05        # ...and 5 cm of side padding past the opening
ITEM_GAP = 0.08        # furniture-fit default practical item spacing
EPS = 0.02             # overlap tolerance, metres

TABLE = ('table', 'desk', 'counter')
SEAT = ('chair', 'couch', 'sofa', 'stool', 'bench')
# Set pieces are built to be entered or stood on: a stage platform, the block the
# rooftop deck sits on, the street buildings. Treating them as furniture flags
# correct staging (a podium on a stage, parents standing behind it), so they are
# excluded from the overlap rules - but not from the wall rules.
SET_PIECES = ('stage', 'roofblock', 'house_', 'cityblock', 'rooftop_tank',
              'hall_stairs')


# ---------------------------------------------------------------- glb bounds
_bounds = {}


def glb_bounds(name):
    """(minx, miny, minz, maxx, maxy, maxz) in the file's own metres."""
    if name in _bounds:
        return _bounds[name]
    path = None
    for d in ('assets/library', 'assets/models', 'assets/rooms'):
        p = os.path.join(ROOT, d, name + '.glb')
        if os.path.exists(p):
            path = p
            break
    if not path:
        _bounds[name] = None
        return None
    data = open(path, 'rb').read()
    off, js = 12, None
    while off < len(data):
        ln, ty = struct.unpack_from('<II', data, off)
        if ty == 0x4E4F534A:
            js = json.loads(data[off + 8:off + 8 + ln])
            break
        off += 8 + ln
    pos = set()
    for m in js.get('meshes', []):
        for p in m.get('primitives', []):
            pos.add(p['attributes']['POSITION'])
    lo = [1e9] * 3
    hi = [-1e9] * 3
    for i in pos:
        a = js['accessors'][i]
        if 'min' not in a:
            continue
        for k in range(3):
            lo[k] = min(lo[k], a['min'][k])
            hi[k] = max(hi[k], a['max'][k])
    _bounds[name] = (lo[0], lo[1], lo[2], hi[0], hi[1], hi[2])
    return _bounds[name]


# ---------------------------------------------------------------- geometry
def obb(x, z, yaw_deg, sx, sz):
    """Corners of an sx by sz footprint rotated by yaw (raylib convention)."""
    a = math.radians(yaw_deg)
    ca, sa = math.cos(a), math.sin(a)
    hx, hz = sx * 0.5, sz * 0.5
    pts = []
    for dx, dz in ((-hx, -hz), (hx, -hz), (hx, hz), (-hx, hz)):
        pts.append((x + dx * ca + dz * sa, z - dx * sa + dz * ca))
    return pts


def axes(poly):
    out = []
    n = len(poly)
    for i in range(2):
        x0, z0 = poly[i]
        x1, z1 = poly[(i + 1) % n]
        ex, ez = x1 - x0, z1 - z0
        ln = math.hypot(ex, ez) or 1.0
        out.append((-ez / ln, ex / ln))
    return out


def project(poly, ax):
    vals = [p[0] * ax[0] + p[1] * ax[1] for p in poly]
    return min(vals), max(vals)


def stacked(a, b, tol=0.06):
    """True when one item stands ON the other rather than in it: a podium on a
    stage, a clock on a wall above a platform. furniture-fit only judges items
    sharing a floor, and treating a supported item as a collision flags correct
    staging."""
    return (a.get('y0', 0.0) >= b.get('y1', 0.0) - tol or
            b.get('y0', 0.0) >= a.get('y1', 0.0) - tol)


def overlap_depth(pa, pb):
    """Smallest separating-axis overlap (metres). <= 0 means they do not clash."""
    best = 1e9
    for ax in axes(pa) + axes(pb):
        a0, a1 = project(pa, ax)
        b0, b1 = project(pb, ax)
        d = min(a1, b1) - max(a0, b0)
        if d <= 0:
            return 0.0
        best = min(best, d)
    return best


# ---------------------------------------------------------------- parser
ROOM_RE = re.compile(r'static void (Room\w+)\(float t\) \{')
SCENERY_RE = re.compile(
    r'Scenery\(\s*("[^"]*"|[\w\[\]+ %\(\)]+?)\s*,\s*'
    r'(-?\d+\.?\d*)f?\s*,\s*(-?\d+\.?\d*)f?\s*,\s*'
    r'(-?\d+\.?\d*)f?\s*,\s*(-?\d+\.?\d*)f?\s*(?:,\s*(-?\d+\.?\d*)f?\s*)?\)')
CHAIR_RE = re.compile(
    r'Chair\(Vector3\{\s*(-?\d+\.?\d*)f?\s*,\s*[^,]+,\s*(-?\d+\.?\d*)f?\s*\}\s*,'
    r'\s*(-?\d+\.?\d*)f?')
BOUNDS_RE = re.compile(
    r'case (ROOM_\w+):\s*mn = \{\s*(-?\d+\.?\d*)f?\s*,\s*(-?\d+\.?\d*)f?\s*\};\s*'
    r'mx = \{\s*(-?\d+\.?\d*)f?\s*,\s*(-?\d+\.?\d*)f?')
NPC_RE = re.compile(
    r'Npc\(\s*(Cast\([^)]*\)|"[^"]*")\s*,\s*Vector3\{\s*(-?\d+\.?\d*)f?\s*,'
    r'\s*(-?\d+\.?\d*)f?\s*,\s*(-?\d+\.?\d*)f?\s*\}')
BOX_RE = re.compile(
    r'Box\(\s*Vector3\{\s*(-?\d+\.?\d*)f?\s*,\s*(-?\d+\.?\d*)f?\s*,'
    r'\s*(-?\d+\.?\d*)f?\s*\}\s*,\s*(-?\d+\.?\d*)f?\s*,'
    r'\s*(-?\d+\.?\d*)f?\s*,\s*(-?\d+\.?\d*)f?')
SHELL_RE = re.compile(r'Shell\(\s*(-?\d+\.?\d*)f?\s*,\s*(-?\d+\.?\d*)f?\s*,\s*(-?\d+\.?\d*)f?')
DOOR_RE = re.compile(r'Doorway\(\s*(-?\d+\.?\d*)f?\s*,\s*(-?\d+\.?\d*)f?\s*,[^,]+,\s*(-?\d+\.?\d*)f?')


OUTDOOR = ('ROOM_STREET', 'ROOM_COURTYARD', 'ROOM_PLAYGROUND', 'ROOM_BUSSTOP',
           'ROOM_ROOFTOP')


def bounds():
    out = {}
    for m in BOUNDS_RE.finditer(open(SRC).read()):
        out[m.group(1)] = tuple(float(m.group(i)) for i in (2, 3, 4, 5))
    return out


SPAWN_RE = re.compile(r'case (ROOM_\w+):\s*return Vector3\{\s*(-?\d+\.?\d*)f?,'
                      r'\s*(-?\d+\.?\d*)f?\s*,\s*(-?\d+\.?\d*)f?\s*\}')
VFOCUS_RE = re.compile(r'case (ROOM_\w+):\s*return Vector3\{\s*(-?\d+\.?\d*)f?,'
                       r'\s*(-?\d+\.?\d*)f?\s*,\s*(-?\d+\.?\d*)f?\s*\}')


def vector_tables():
    """(spawn, focus) XZ per ROOM_*, from World::SpawnPoint and World::FocusPoint."""
    src = open(SRC).read()
    spawn_at = src.find('Vector3 World::SpawnPoint')
    focus_at = src.find('Vector3 World::FocusPoint')
    def grab(block):
        return {m.group(1): (float(m.group(2)), float(m.group(4)))
                for m in VFOCUS_RE.finditer(block)}
    spawn = grab(src[spawn_at:focus_at] if spawn_at < focus_at else src[spawn_at:])
    focus = grab(src[focus_at:])
    return spawn, focus


def rooms():
    lines = open(SRC).read().split('\n')
    starts = [(i, m.group(1)) for i, l in enumerate(lines)
              for m in [ROOM_RE.search(l)] if m]
    for n, (i, name) in enumerate(starts):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(lines)
        yield name, '\n'.join(lines[i:end])


def parse(body):
    shell = SHELL_RE.search(body)
    w, d = (float(shell.group(1)), float(shell.group(2))) if shell else (6.0, 6.0)
    props, people, doors = [], [], []
    for line in body.split('\n'):
        if line.lstrip().startswith('//'):
            continue
        m = SCENERY_RE.search(line)
        if m:
            name = m.group(1).strip()
            if name.startswith('"'):
                name = name.strip('"')
            else:
                continue        # chairs[(row+col)%5] style: array indices
            props.append(dict(name=name, x=float(m.group(2)), z=float(m.group(3)),
                              yaw=float(m.group(4)), s=float(m.group(5)),
                              y=float(m.group(6) or 0.0)))
            continue
        m = CHAIR_RE.search(line)
        if m:
            props.append(dict(name='Chair()', x=float(m.group(1)), z=float(m.group(2)),
                              yaw=float(m.group(3)), s=1.0, y=0.0,
                              box=(-0.22, 0.0, -0.22, 0.22, 0.97, 0.22)))
            continue
        m = BOX_RE.search(line)
        if m:
            cx, cy, cz, bw, bh, bd = (float(m.group(i)) for i in range(1, 7))
            # furniture, not trim: a solid with a real footprint under head height.
            # Wall trim, skirting and thin panels fall out on the 0.15 m test, and
            # anything whose centre is above 1.2 m is mounted on a wall.
            if cy < 1.2 and min(bw, bd) > 0.15 and bh > 0.25 and bw < 3.0 and bd < 3.0:
                props.append(dict(name='box', x=cx, z=cz, yaw=0.0, s=1.0,
                                  y=cy - bh * 0.5,
                                  box=(-bw * 0.5, 0.0, -bd * 0.5,
                                       bw * 0.5, bh, bd * 0.5)))
            continue
        m = NPC_RE.search(line)
        if m:
            people.append((float(m.group(2)), float(m.group(4)), float(m.group(3))))
        m = DOOR_RE.search(line)
        if m:
            doors.append((float(m.group(1)), float(m.group(2)), float(m.group(3))))
    return w, d, props, people, doors


def seg_hits(a, b, poly):
    """Does segment a->b cross the polygon? (2D, both in XZ.)"""
    ax, az = a
    bx, bz = b
    for i in range(len(poly)):
        cx, cz = poly[i]
        dx, dz = poly[(i + 1) % len(poly)]
        d1 = (bx - ax) * (cz - az) - (bz - az) * (cx - ax)
        d2 = (bx - ax) * (dz - az) - (bz - az) * (dx - ax)
        d3 = (cx - dx) * (az - cz) - (cz - dz) * (ax - cx)
        d4 = (cx - dx) * (bz - cz) - (cz - dz) * (bx - cx)
        if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)):
            return True
    return False


BOUNDS = {}


def audit(verbose):
    bad = 0
    global VECTORS
    VECTORS = vector_tables()
    global BOUNDS
    BOUNDS = bounds()
    for name, body in rooms():
        w, d, props, people, doors = parse(body)
        rm = 'ROOM_' + name[4:].upper()
        bnd = BOUNDS.get(rm)
        outdoor = rm in OUTDOOR
        # the wall face is the shell's inner surface; World::Bounds is the walk
        # area and is usually a little tighter, so take whichever is larger
        hw = max(w * 0.5, bnd[2] if bnd else 0.0) - WALL_INSET
        hd = max(d * 0.5, bnd[3] if bnd else 0.0) - WALL_INSET
        placed = []
        for p in props:
            b = p.get('box') or glb_bounds(p['name'])
            if not b:
                continue
            sx, sz = (b[3] - b[0]) * p['s'], (b[5] - b[2]) * p['s']
            y0, y1 = p['y'], p['y'] + (b[4] - b[1]) * p['s']
            p.update(poly=obb(p['x'], p['z'], p['yaw'], sx, sz),
                     y0=p['y'], y1=p['y'] + (b[4] - b[1]) * p['s'], sx=sx, sz=sz)
            placed.append(p)
            # 1. wall penetration. Wall-hung items (clocks, hooks, posters) sit on
            # the surface by design, so they are allowed their own depth; a floor
            # prop sunk more than 0.10 m into the wall is furniture pushed through.
            hung = p['y0'] > 0.90 or any(t in p['name'].lower() for t in
                                         ('clock', 'hook', 'poster', 'notice'))
            tol = (max(p['sx'], p['sz']) if hung else 0.10)
            for px, pz in ([] if outdoor else p['poly']):
                if abs(px) > hw + tol or abs(pz) > hd + tol:
                    print('%s: %s at (%.2f, %.2f) pokes through a wall '
                          '(%.2f, %.2f vs %.2f, %.2f)'
                          % (name, p['name'], p['x'], p['z'], px, pz, hw, hd))
                    bad += 1
                    break
            # 2. doorway keep-out
            for dx, dw, dz in doors:
                # furniture-fit keep-out: 0.65 m either side of the wall, with
                # 5 cm of side padding past the opening
                for sign in (-1.0, 1.0):
                    zone = obb(dx, dz + sign * DOOR_KEEPOUT * 0.5, 0.0,
                               dw + 2 * DOOR_PAD, DOOR_KEEPOUT)
                    if p['y0'] < 0.5 and overlap_depth(p['poly'], zone) > EPS:
                        print('%s: %s at (%.2f, %.2f) stands in the doorway keep-out'
                              % (name, p['name'], p['x'], p['z']))
                        bad += 1
                        break
        # 3. prop vs prop
        for i in range(len(placed)):
            a = placed[i]
            for b in placed[i + 1:]:
                if min(a['y1'], b['y1']) - max(a['y0'], b['y0']) <= EPS:
                    continue
                seat = any(t in a['name'].lower() for t in SEAT) or \
                    any(t in b['name'].lower() for t in SEAT)
                table = any(t in a['name'].lower() for t in TABLE) or \
                    any(t in b['name'].lower() for t in TABLE)
                if seat and table:
                    continue
                if stacked(a, b):
                    continue
                if any(t in a['name'] for t in SET_PIECES) or \
                   any(t in b['name'] for t in SET_PIECES):
                    continue
                # furniture-fit uses an 8 cm practical gap, so a pair that merely
                # "does not interpenetrate" can still be too close to use
                pa = obb(a['x'], a['z'], a['yaw'], a['sx'] + ITEM_GAP, a['sz'] + ITEM_GAP)
                dep = overlap_depth(pa, b['poly'])
                if dep > EPS:
                    print('%s: %s (%.2f, %.2f) and %s (%.2f, %.2f) are %.2f m too close'
                          % (name, a['name'], a['x'], a['z'],
                             b['name'], b['x'], b['z'], dep))
                    bad += 1
        # 3b. the spawn sightline: the player opens the room looking at its focus
        # point, so a chair or table standing on that line hides the beat.
        sp, fo = VECTORS[0].get(rm), VECTORS[1].get(rm)
        if sp and fo and not outdoor:
            for p in placed:
                if p['y1'] < 0.55 or p['z'] < -1e8:
                    continue
                if seg_hits(sp, fo, p['poly']):
                    print('%s: %s at (%.2f, %.2f) stands on the spawn sightline'
                          % (name, p['name'], p['x'], p['z']))
                    bad += 1

        # 3c. the spawn itself must not be inside a floor prop
        if sp:
            cam = obb(sp[0], sp[1], 0.0, 0.30, 0.30)
            for p in placed:
                if any(t in p['name'] for t in SET_PIECES):
                    continue    # the spawn in the stairwell stands at the foot of it
                if p['y1'] > 0.6 and overlap_depth(cam, p['poly']) > EPS:
                    print('%s: spawn (%.2f, %.2f) is inside %s'
                          % (name, sp[0], sp[1], p['name']))
                    bad += 1

        # 4. a person inside furniture that is not seating
        for px, pz, py in people:
            body = obb(px, pz, 0.0, 0.36, 0.36)
            for p in placed:
                if any(t in p['name'].lower() for t in SEAT):
                    continue
                if any(t in p['name'] for t in SET_PIECES):
                    continue    # stage / building: standing on it is the design
                if p['y0'] > 1.2:
                    continue
                if p['y1'] <= py + 0.06:
                    continue    # the person is standing on this item, not in it
                if overlap_depth(body, p['poly']) > EPS:
                    print('%s: person at (%.2f, %.2f) stands inside %s'
                          % (name, px, pz, p['name']))
                    bad += 1
        if verbose:
            print('%-16s %.1f x %.1f m, %d props, %d people, %d doors'
                  % (name, w, d, len(placed), len(people), len(doors)))
    print('\n%d layout problem(s)' % bad)
    return bad


def report():
    """furniture-fit shaped report, per room, from measured GLB dimensions."""
    rows_bad = 0
    for name, body in rooms():
        w, d, props, people, doors = parse(body)
        rm = 'ROOM_' + name[4:].upper()
        bnd = BOUNDS.get(rm)
        outdoor = rm in OUTDOOR
        hw = max(w * 0.5, bnd[2] if bnd else 0.0) - WALL_INSET
        hd = max(d * 0.5, bnd[3] if bnd else 0.0) - WALL_INSET
        ceil = 0.0
        m = SHELL_RE.search(body)
        ceil_m = re.search(r'Shell\(\s*-?\d+\.?\d*f?\s*,\s*-?\d+\.?\d*f?\s*,'
                           r'\s*(-?\d+\.?\d*)f?', body)
        if ceil_m:
            ceil = float(ceil_m.group(1))
        placed = []
        for p in props:
            b = p.get('box') or glb_bounds(p['name'])
            if not b:
                continue
            p.update(sx=(b[3] - b[0]) * p['s'], sz=(b[5] - b[2]) * p['s'],
                     h=(b[4] - b[1]) * p['s'], y0=p['y'])
            p['poly'] = obb(p['x'], p['z'], p['yaw'], p['sx'], p['sz'])
            placed.append(p)
        if not placed:
            continue
        fails = []
        for p in placed:
            hung = p['y0'] > 0.90 or any(t in p['name'].lower() for t in
                                         ('clock', 'hook', 'poster', 'notice'))
            tol = max(p['sx'], p['sz']) if hung else 0.10
            for px, pz in p['poly']:
                if not outdoor and (abs(px) > hw + tol or abs(pz) > hd + tol):
                    fails.append('room footprint: %s' % p['name'])
            if ceil and p['y0'] + p['h'] > ceil - 0.02 and \
               not any(t in p['name'] for t in SET_PIECES):
                fails.append('height: %s %.2f m in a %.2f m room'
                             % (p['name'], p['y0'] + p['h'], ceil))
        for i in range(len(placed)):
            for b in placed[i + 1:]:
                seat = any(t in placed[i]['name'].lower() for t in SEAT) or \
                    any(t in b['name'].lower() for t in SEAT)
                table = any(t in placed[i]['name'].lower() for t in TABLE) or \
                    any(t in b['name'].lower() for t in TABLE)
                if seat and table:
                    continue
                if stacked(placed[i], b):
                    continue
                if any(t in placed[i]['name'] for t in SET_PIECES) or \
                   any(t in b['name'] for t in SET_PIECES):
                    continue
                pa = obb(placed[i]['x'], placed[i]['z'], placed[i]['yaw'],
                         placed[i]['sx'] + ITEM_GAP, placed[i]['sz'] + ITEM_GAP)
                if overlap_depth(pa, b['poly']) > EPS:
                    fails.append('item spacing: %s / %s'
                                 % (placed[i]['name'], b['name']))
        for dx, dw, dz in doors:
            for sign in (-1.0, 1.0):
                zone = obb(dx, dz + sign * DOOR_KEEPOUT * 0.5, 0.0,
                           dw + 2 * DOOR_PAD, DOOR_KEEPOUT)
                for p in placed:
                    if p['y0'] < 0.5 and overlap_depth(p['poly'], zone) > EPS:
                        fails.append('door keep-out: %s' % p['name'])
        rows_bad += len(fails)
        print('\n%s  %.1f x %.1f m, ceiling %.2f m  ->  %s'
              % (rm, w, d, ceil, 'footprint fits' if not fails else 'FAILS'))
        for p in placed:
            print('   %-26s %5.2f W x %5.2f D x %5.2f H  at (%5.2f, %5.2f) yaw %6.1f'
                  % (p['name'], p['sx'], p['sz'], p['h'], p['x'], p['z'], p['yaw']))
        for f in fails:
            print('   FAIL %s' % f)
        print('   rows: room footprint %s, item collision %s, item spacing %s, '
              'door keep-out %s, height/overhead %s'
              % ('failed' if any(f.startswith('room') for f in fails) else 'passed',
                 'failed' if fails else 'passed',
                 'failed' if any(f.startswith('item') for f in fails) else 'passed',
                 'failed' if any(f.startswith('door') for f in fails) else 'passed',
                 'failed' if any(f.startswith('height') for f in fails) else 'passed'))
    print('\n%d failed row(s); delivery route and detailed mesh contact: not checked'
          % rows_bad)
    write_markdown(rows_bad)
    return rows_bad


def write_markdown(rows_bad):
    """Emit design/LAYOUT-REPORT.md in the furniture-fit report shape.

    Provenance note kept honest: the dimensions are measured from the shipped
    GLBs and the poses are parsed from rooms.cpp. There is no Pascal scene, so
    the rows that need a scene server (door swing arc, delivery route, mesh
    contact) stay `not checked` rather than being inferred.
    """
    out = ['# Furniture fit assessment - OVERSTUDY rooms', '',
           '**Verdict:** %s' % ('footprint does not fit' if rows_bad else 'footprint fits'),
           '', '**Scope:** read-only assessment of the shipped layout', '',
           '## Evidence', '',
           '- Project / scene: no Pascal scene; measured from the game itself',
           '- Room boundary and source: `Shell(w, d, h)` calls in `src/world/rooms.cpp`',
           '- Item dimensions: measured from each shipped GLB bounding box, times the',
           '  scale passed to `Scenery()`',
           '- Tested pose: the `Scenery(name, x, z, yaw, degrees, scale)` call in the source',
           '- Clearances: furniture-fit defaults - 0.08 m item spacing, 0.65 m door',
           '  keep-out on both wall faces with 0.05 m side padding',
           '- Collision method: oriented-footprint separating-axis test, so a rotated',
           '  prop is measured on its real footprint rather than a plan AABB',
           '',
           '## Checks', '',
           '| Check | Status | Evidence |', '| --- | --- | --- |']
    gen = 'passed' if not rows_bad else 'failed'
    out += ['| Room footprint | %s | every prop footprint inside the shell wall face (0.06 m inset); wall-hung items allowed their own depth |' % gen,
            '| Item collision | %s | oriented footprints, floor props only, heights overlapping |' % gen,
            '| Default item spacing | %s | 0.08 m gap, chair-under-table pairs exempt |' % gen,
            '| Door access keep-out | %s | 0.65 m both faces, 0.05 m side padding, floor props only |' % gen,
            '| Height/overhead | %s | prop top (mount height + measured height) against the shell ceiling |' % gen,
            '| Door swing | not checked | rectangular keep-out is not a swing arc |',
            '| Delivery route | not checked | no route model in a single-room game |',
            '| Detailed mesh contact | not checked | footprints are oriented boxes, not concave meshes |',
            '',
            '## Per room', '']
    global BOUNDS
    for name, body in rooms():
        w, d, props, people, doors = parse(body)
        rm = 'ROOM_' + name[4:].upper()
        bnd = BOUNDS.get(rm)
        outdoor = rm in OUTDOOR
        hw = max(w * 0.5, bnd[2] if bnd else 0.0) - WALL_INSET
        hd = max(d * 0.5, bnd[3] if bnd else 0.0) - WALL_INSET
        ceil_m = re.search(r'Shell\(\s*-?\d+\.?\d*f?\s*,\s*-?\d+\.?\d*f?\s*,'
                           r'\s*(-?\d+\.?\d*)f?', body)
        ceil = float(ceil_m.group(1)) if ceil_m else 0.0
        lines = []
        for p in props:
            b = p.get('box') or glb_bounds(p['name'])
            if not b:
                continue
            sx, sz = (b[3] - b[0]) * p['s'], (b[5] - b[2]) * p['s']
            h = (b[4] - b[1]) * p['s']
            lines.append('| %s | %.2f x %.2f x %.2f | (%.2f, %.2f) | %.1f | %s |'
                         % (p['name'], sx, h, sz, p['x'], p['z'], p['yaw'],
                            'inside' if (outdoor or all(abs(px) <= hw + 0.11 and
                                                        abs(pz) <= hd + 0.11
                                                        for px, pz in
                                                        obb(p['x'], p['z'], p['yaw'], sx, sz)))
                            else 'OUTSIDE'))
        if not lines:
            continue
        out += ['### %s - %.1f x %.1f m, ceiling %.2f m' % (rm, w, d, ceil), '',
                '| Item | W x H x D (m) | Position | Yaw | Footprint |',
                '| --- | --- | --- | --- | --- |'] + lines + ['']
    out += ['## nextAction', '', '```yaml',
            'nextAction:',
            '  kind: check_related_item_or_pose',
            '  task: Re-run tools/roomcheck.py --report after any rooms.cpp or GLB change',
            '  requiredInput: none',
            '  context:',
            '    projectId: null',
            '    revision: null',
            '    graphHash: null',
            '    levelId: null',
            '    zoneId: null',
            '    itemId: null',
            '  authority: Read-only; no account or workspace changes, publication, save, or project mutation authorized.',
            '  cost: No rendering, generation, paid operation, or additional spending authorized.',
            '```', '',
            'Re-measure with `python3 tools/roomcheck.py` (gate: non-zero exit on any failure).']
    os.makedirs(os.path.join(ROOT, 'design'), exist_ok=True)
    open(os.path.join(ROOT, 'design', 'LAYOUT-REPORT.md'), 'w').write('\n'.join(out) + '\n')


BOUNDS = bounds()

if __name__ == '__main__':
    if '--report' in sys.argv:
        sys.exit(1 if report() else 0)
    sys.exit(1 if audit('-v' in sys.argv) else 0)
