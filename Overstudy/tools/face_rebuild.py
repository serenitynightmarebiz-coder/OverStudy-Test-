#!/usr/bin/env python3
"""Rebuild the painted face on every cast model: five quads, correct proportions.

psxify.py's add_faces() lays two eyes, two brows and a mouth on the head as five
quads. They are correctly wound (face_diag.py: 70/70 outward) and correctly
placed, but the mouth was 0.007 m tall - at a 40 px head that is 1.5 px, so it
could never read, and the eyes at 0.013 m were 2.7 px of near-black. A contact
sheet review found "zero mouths" and 5-8 fully blank faces.

This rewrites each quad as a rectangle of a sane size about its own centre,
keeping the plane's depth and its position on the head, and picks the face
colour so it contrasts with the model's own skin: darker than a light face,
lighter than a dark one. No re-decimation, no Blender, skinning untouched.

Usage: python3 tools/face_rebuild.py [--apply]
"""

import glob
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MODELS = os.path.join(ROOT, 'assets', 'models')

# plate width as a fraction of the face plate's own width, and height in metres
EYE_W, EYE_H = 0.30, 0.018
BROW_W, BROW_H = 0.32, 0.008
MOUTH_W, MOUTH_H = 0.42, 0.015


def lum(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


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
    js = json.loads(data[js_at[0]:js_at[0] + js_at[1]])
    return js, bytearray(data[bin_at[0]:bin_at[0] + bin_at[1]])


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
        return None, None, None
    fi = names.index('c_face')
    for mesh in js['meshes']:
        for p in mesh['primitives']:
            if p.get('material') == fi:
                return fi, p['attributes']['POSITION'], p
    return fi, None, None


def rebuild(path, apply):
    js, binary = read_glb(path)
    fi, pos_acc, prim = face_prim(js)
    if fi is None or pos_acc is None:
        return 'no c_face'
    acc = js['accessors'][pos_acc]
    bv = js['bufferViews'][acc['bufferView']]
    base = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
    stride = bv.get('byteStride') or 12
    n = acc['count']

    def get(i):
        return list(struct.unpack_from('<3f', binary, base + i * stride))

    def put(i, p):
        struct.pack_into('<3f', binary, base + i * stride, *p)

    pts = [get(i) for i in range(n)]
    if n % 4 != 0:
        return 'vertex count %d is not whole quads' % n

    quads = []
    for q in range(n // 4):
        vs = pts[q * 4:(q + 1) * 4]
        cy = sum(v[1] for v in vs) / 4.0
        cx = sum(v[0] for v in vs) / 4.0
        quads.append((cy, cx, q))
    quads.sort()                       # low y = mouth, then eyes, then brows
    if len(quads) < 5:
        return 'expected 5 quads, found %d' % len(quads)

    W = max(v[0] for v in pts) - min(v[0] for v in pts)
    top = max(v[1] for v in pts)
    roles = [(quads[0], MOUTH_W, MOUTH_H), (quads[1], EYE_W, EYE_H),
             (quads[2], EYE_W, EYE_H), (quads[3], BROW_W, BROW_H),
             (quads[4], BROW_W, BROW_H)]
    for (cy, cx, q), wf, h in roles:
        hw = max(0.004, W * wf * 0.5)
        # keep the brow between the eye line and the top of the plate
        y0, y1 = cy - h * 0.5, cy + h * 0.5
        if y1 > top - 0.004:
            shift = y1 - (top - 0.004)
            y0 -= shift
            y1 -= shift
        vs = pts[q * 4:(q + 1) * 4]
        z = [v[2] for v in vs]
        # Follow the quad's own winding. Corner order is NOT the same on every
        # model - rewriting them in one fixed order turned 10 of person_watchman's
        # 10 face triangles inside out (face_diag: "facing away"). The signed area
        # of the original corners gives the direction to emit them in, so the
        # normal keeps pointing out of the head.
        area = 0.0
        for k in range(4):
            x0, y0v = vs[k][0] - cx, vs[k][1] - cy
            x1, y1v = vs[(k + 1) % 4][0] - cx, vs[(k + 1) % 4][1] - cy
            area += x0 * y1v - x1 * y0v
        order = ((-1, -1), (1, -1), (1, 1), (-1, 1))
        if area < 0:
            order = tuple(reversed(order))
        for k, (sx, sy) in enumerate(order):
            put(q * 4 + k, [cx + sx * hw, (y0 if sy < 0 else y1), z[k]])

    # Triangle winding, normalised rather than blindly flipped. As exported the
    # quads are clockwise seen from the front (+Z is the face side), so the GPU
    # culls every one: measured culling on -> 0 magenta px, culling off -> 2160.
    # A blind flip fixes it once and re-breaks it on the next run of this tool, so
    # the orientation is derived per triangle: if the geometric normal disagrees
    # with the stored vertex NORMAL, swap two indices. Idempotent by construction.
    ind = prim.get('indices')
    nrm_acc = prim['attributes'].get('NORMAL')
    if ind is not None and nrm_acc is not None:
        na0 = js['accessors'][nrm_acc]
        nbv0 = js['bufferViews'][na0['bufferView']]
        nbase0 = nbv0.get('byteOffset', 0) + na0.get('byteOffset', 0)
        nstride0 = nbv0.get('byteStride') or 12
        ia = js['accessors'][ind]
        ibv = js['bufferViews'][ia['bufferView']]
        ibase = ibv.get('byteOffset', 0) + ia.get('byteOffset', 0)
        ifmt = {5121: 'B', 5123: 'H', 5125: 'I'}[ia['componentType']]
        istep = struct.calcsize(ifmt)

        def idx(t):
            return struct.unpack_from('<' + ifmt, binary, ibase + t * istep)[0]

        def put_idx(t, v):
            struct.pack_into('<' + ifmt, binary, ibase + t * istep, v)

        def vert(i):
            return struct.unpack_from('<3f', binary, base + i * stride)

        def norm(i):
            return struct.unpack_from('<3f', binary, nbase + i * nstride)

        # The stored normals point -Z, i.e. INTO the head: these plates face +Z
        # and are lit from the front, so the normal is the second half of the
        # same orientation bug. Point them at the viewer, then orient the
        # winding to agree. Both steps are absolute, so re-running is safe.
        for i in range(n):
            struct.pack_into('<3f', binary, nbase0 + i * nstride0, 0.0, 0.0, 1.0)

        na = js['accessors'][nrm_acc]
        nbv = js['bufferViews'][na['bufferView']]
        nbase = nbv.get('byteOffset', 0) + na.get('byteOffset', 0)
        nstride = nbv.get('byteStride') or 12
        for t in range(0, ia['count'] - 2, 3):
            i0, i1, i2 = idx(t), idx(t + 1), idx(t + 2)
            a, b, c = vert(i0), vert(i1), vert(i2)
            u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
            v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
            g = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2],
                 u[0] * v[1] - u[1] * v[0])
            vn = norm(i0)
            if g[0] * vn[0] + g[1] * vn[1] + g[2] * vn[2] < 0.0:
                put_idx(t + 1, i2)
                put_idx(t + 2, i1)

    # contrast: the face must differ from the model's own skin
    mats = {m.get('name'): m for m in js['materials']}
    skin = mats.get('c_skin', {}).get('pbrMetallicRoughness', {}).get('baseColorFactor',
                                                                     [0.4, 0.3, 0.25])
    face = mats['c_face'].setdefault('pbrMetallicRoughness', {})
    # Measured skin luminance runs 0.18-0.50. The first threshold (0.30) left
    # every mid-dark face - the ones a contact sheet still showed as blank - with
    # near-black marks on a dark head. 0.42 catches them: light marks wherever
    # the skin is darker than that, black marks above it.
    if lum(skin) < 0.42:
        col = [0.66, 0.58, 0.52, 1.0]      # light marks on a dark face
    else:
        col = [0.020, 0.016, 0.020, 1.0]   # near-black marks on a light face
    face['baseColorFactor'] = col

    # Push the plate in front of anything that covers it. On the heads the
    # contact sheet showed as blank, the marks were not missing and not dark -
    # they were behind the hair mesh. The face is the front-most plane here
    # (-Z is forward in these exports), so any vertex inside the plate's own
    # footprint that sits nearer the camera is an occluder, and the plate moves
    # just in front of the closest one.
    fx0 = min(p[0] for p in pts) - 0.01
    fx1 = max(p[0] for p in pts) + 0.01
    fy0 = min(p[1] for p in pts) - 0.01
    fy1 = max(p[1] for p in pts) + 0.01
    plate_z = min(v[2] for v in pts)
    front = plate_z      # front is +Z: the largest depth is the nearest to camera
    names = [m.get('name') for m in js['materials']]
    for mesh in js['meshes']:
        for pr in mesh['primitives']:
            if pr.get('material') == fi:
                continue
            aidx = pr['attributes'].get('POSITION')
            if aidx is None:
                continue
            a2 = js['accessors'][aidx]
            b2 = js['bufferViews'][a2['bufferView']]
            off2 = b2.get('byteOffset', 0) + a2.get('byteOffset', 0)
            st2 = b2.get('byteStride') or 12
            for k in range(a2['count']):
                x, y, z = struct.unpack_from('<3f', binary, off2 + k * st2)
                if fx0 <= x <= fx1 and fy0 <= y <= fy1 and z > front:
                    front = z
    # Put all five marks on ONE plane, just in front of the head surface. The
    # plates were not coplanar to begin with: add_faces() left one eye on the
    # BACK of the head on some models (person_teacher_f: quad 0 at z=+0.046 while
    # the rest sat at -0.11..-0.16, so half a face was always missing and every
    # review said "one eye visible"). Shifting the plate as a group preserved
    # that error; setting the depth absolutely removes it and de-occludes the
    # hair at the same time.
    face_z = front + 0.003
    moved = face_z - plate_z
    for i in range(n):
        x, y, _z = get(i)
        put(i, [x, y, face_z])

    new = [get(i) for i in range(n)]
    acc['min'] = [min(p[0] for p in new), min(p[1] for p in new), min(p[2] for p in new)]
    acc['max'] = [max(p[0] for p in new), max(p[1] for p in new), max(p[2] for p in new)]
    if apply:
        write_glb(path, js, binary)
    return 'ok' if moved == 0.0 else 'moved %.3f' % moved


def main():
    apply = '--apply' in sys.argv
    ok = bad = 0
    moved = []
    for f in sorted(glob.glob(os.path.join(MODELS, 'person_*.glb'))):
        r = rebuild(f, apply)
        if r == 'ok':
            ok += 1
        elif r.startswith('moved'):
            ok += 1
            moved.append((os.path.basename(f), r))
        else:
            bad += 1
            print('  %-28s %s' % (os.path.basename(f), r))
    for nm, r in moved:
        print('  pushed forward: %-28s %s' % (nm, r.split()[1]))
    print('%s: %d model(s) rebuilt (%d de-occluded), %d skipped'
          % ('applied' if apply else 'dry run', ok, len(moved), bad))


if __name__ == '__main__':
    main()
