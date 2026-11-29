#!/usr/bin/env python3
"""test_face_normals.py - do the face marks face the viewer?

The marks are five quads welded to the front of the head. Two things must hold
for the GPU to draw them, and both were broken:

  1. the stored NORMAL must point at the viewer (+Z on these exports, proved by
     rendering both sides of a head), otherwise the plate is shaded as if it were
     on the back of the skull;
  2. the triangle winding must agree with that normal, otherwise it is culled.

This test reads the GLB directly and checks both, per triangle. It is the test
that should have existed before the normal was flipped.
"""

import glob
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(os.path.dirname(HERE), 'assets', 'models')


def read_glb(path):
    data = open(path, 'rb').read()
    off, js_at, bin_at = 12, None, None
    while off < len(data):
        ln, ty = struct.unpack_from('<II', data, off)
        if ty == 0x4E4F534A:
            js_at = (off + 8, ln)
        elif ty == 0x004E4942:
            bin_at = (off + 8, ln)
        off += 8 + ln
    return json.loads(data[js_at[0]:js_at[0] + js_at[1]]), data, bin_at[0]


def face_report(path):
    js, data, boff = read_glb(path)
    names = [m.get('name') for m in js['materials']]
    if 'c_face' not in names:
        return None
    fi = names.index('c_face')
    prim = None
    for mesh in js['meshes']:
        for p in mesh['primitives']:
            if p.get('material') == fi:
                prim = p
    if prim is None:
        return None

    def acc_info(key):
        a = js['accessors'][prim['attributes'][key]]
        bv = js['bufferViews'][a['bufferView']]
        base = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        return a, base, bv.get('byteStride') or 12

    pa, pbase, pstride = acc_info('POSITION')
    na, nbase, nstride = acc_info('NORMAL')
    ia = js['accessors'][prim['indices']]
    ibv = js['bufferViews'][ia['bufferView']]
    ibase = ibv.get('byteOffset', 0) + ia.get('byteOffset', 0)
    ifmt = {5121: 'B', 5123: 'H', 5125: 'I'}[ia['componentType']]
    istep = struct.calcsize(ifmt)

    def vert(i):
        return struct.unpack_from('<3f', data, boff + pbase + i * pstride)

    def norm(i):
        return struct.unpack_from('<3f', data, boff + nbase + i * nstride)

    def idx(t):
        return struct.unpack_from('<' + ifmt, data, boff + ibase + t * istep)[0]

    bad_norm = bad_wind = tris = 0
    for t in range(0, ia['count'] - 2, 3):
        i0, i1, i2 = idx(t), idx(t + 1), idx(t + 2)
        tris += 1
        if norm(i0)[2] < 0.9:
            bad_norm += 1
        a, b, c = vert(i0), vert(i1), vert(i2)
        u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        gz = u[0] * v[1] - u[1] * v[0]
        if gz < 0:                      # clockwise seen from +Z: culled
            bad_wind += 1
    return tris, bad_norm, bad_wind


def main():
    files = sorted(glob.glob(os.path.join(MODELS, 'person_*.glb')))
    bad = []
    for f in files:
        r = face_report(f)
        if r is None:
            continue
        tris, bn, bw = r
        if bn or bw:
            bad.append((os.path.basename(f), tris, bn, bw))
    for name, tris, bn, bw in bad[:10]:
        print('%-28s %d tris  normals-into-head=%d  culled=%d' % (name, tris, bn, bw))
    print('%d/%d models have face marks that face the viewer'
          % (len(files) - len(bad), len(files)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
