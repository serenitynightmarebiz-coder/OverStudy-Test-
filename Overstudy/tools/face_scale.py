#!/usr/bin/env python3
"""Enlarge the painted face on every cast model, in place.

The faces are five quads (two eyes, two brows, a mouth) welded to the head bone
and painted with a near-black material. Geometrically they are all correct -
face_diag.py reports 70/70 wound outward - but on a 200 px contact-sheet cell a
head is ~40 px wide, so a 0.02 m eye is four pixels of near-black on a dark
model and reads as a blank face. Widening the marks about the plate centre is
the cheap fix: no re-decimation, no Blender, no change to skinning.

Usage: python3 tools/face_scale.py [--sx 1.35] [--sy 1.15] [--apply]
"""

import glob
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MODELS = os.path.join(ROOT, 'assets', 'models')

FMT = {'VEC3': 'f', 'VEC4': 'f', 'SCALAR': 'f'}


def chunk(data):
    off = 12
    out = {}
    while off < len(data):
        ln, ty = struct.unpack_from('<II', data, off)
        out[ty] = (off + 8, ln)
        off += 8 + ln
    return out


def read_glb(path):
    data = open(path, 'rb').read()
    parts = chunk(data)
    js = json.loads(data[parts[0x4E4F534A][0]:parts[0x4E4F534A][0] + parts[0x4E4F534A][1]])
    boff, blen = parts[0x004E4942]
    return js, bytearray(data[boff:boff + blen])


def write_glb(path, js, binary):
    jb = json.dumps(js, separators=(',', ':')).encode()
    jb += b' ' * ((4 - len(jb) % 4) % 4)
    binary += b'\0' * ((4 - len(binary) % 4) % 4)
    total = 12 + 8 + len(jb) + 8 + len(binary)
    out = struct.pack('<III', 0x46546C67, 2, total)
    out += struct.pack('<II', len(jb), 0x4E4F534A) + jb
    out += struct.pack('<II', len(binary), 0x004E4942) + bytes(binary)
    open(path, 'wb').write(out)


def face_prim(js):
    names = [m.get('name') for m in js['materials']]
    if 'c_face' not in names:
        return None, None
    fi = names.index('c_face')
    for mesh in js['meshes']:
        for p in mesh['primitives']:
            if p.get('material') == fi:
                return fi, p['attributes']['POSITION']
    return fi, None


def scale_face(path, sx, sy, apply):
    js, binary = read_glb(path)
    fi, pos_acc = face_prim(js)
    if fi is None or pos_acc is None:
        return None
    acc = js['accessors'][pos_acc]
    bv = js['bufferViews'][acc['bufferView']]
    base = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
    stride = bv.get('byteStride') or 12
    n = acc['count']

    def get(i):
        o = base + i * stride
        return list(struct.unpack_from('<3f', binary, o))

    pts = [get(i) for i in range(n)]
    cx = (min(p[0] for p in pts) + max(p[0] for p in pts)) * 0.5
    cy = (min(p[1] for p in pts) + max(p[1] for p in pts)) * 0.5
    before = (max(p[0] for p in pts) - min(p[0] for p in pts),
              max(p[1] for p in pts) - min(p[1] for p in pts))
    for i, p in enumerate(pts):
        struct.pack_into('<3f', binary, base + i * stride,
                         cx + (p[0] - cx) * sx, cy + (p[1] - cy) * sy, p[2])
    nx = [cx + (p[0] - cx) * sx for p in pts]
    ny = [cy + (p[1] - cy) * sy for p in pts]
    acc['min'] = [min(nx), min(ny), min(p[2] for p in pts)]
    acc['max'] = [max(nx), max(ny), max(p[2] for p in pts)]
    if apply:
        write_glb(path, js, binary)
    return before, (max(nx) - min(nx), max(ny) - min(ny))


def main():
    apply = '--apply' in sys.argv
    sx = float(sys.argv[sys.argv.index('--sx') + 1]) if '--sx' in sys.argv else 1.35
    sy = float(sys.argv[sys.argv.index('--sy') + 1]) if '--sy' in sys.argv else 1.15
    done = skipped = 0
    for f in sorted(glob.glob(os.path.join(MODELS, 'person_*.glb'))):
        r = scale_face(f, sx, sy, apply)
        if not r:
            skipped += 1
            continue
        b, a = r
        done += 1
        if apply is False and done <= 3:
            print('  %-26s %.3f x %.3f -> %.3f x %.3f m'
                  % (os.path.basename(f), b[0], b[1], a[0], a[1]))
    print('%s: %d face(s) scaled %.2fx / %.2fy, %d without c_face'
          % ('applied' if apply else 'dry run', done, sx, sy, skipped))


if __name__ == '__main__':
    main()
