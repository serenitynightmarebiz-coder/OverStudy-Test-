#!/usr/bin/env python3
"""Rewrite JOINTS_0 to node indices so raylib 5.0 skins the cast correctly.

raylib 5.0 does CPU skinning in UpdateModelAnimation() and indexes its own
`model.bindPose[]` array with the raw JOINTS_0 value:

    boneId = mesh.boneIds[boneCounter];
    inTranslation = model.bindPose[boneId].translation;

`model.bindPose[]` is built one entry per glTF *node* (rmodels.c:4737), but glTF
JOINTS_0 holds indices into `skins[0].joints[]`, and Blender writes that array in
its own order - here [19, 18, 11, 10, 1, 0, ...]. So every vertex was skinned to
the wrong bone: the whole cast collapsed into a small blob the moment any clip
played (measured: 26,028 body pixels at rest -> 3,829 with any clip), which is
why the rig looked invisible in-game while Blender rendered it correctly.

Fix: remap each joint slot j to skins[0].joints[j] (the node index). rmodels.c
then finds the right bind translation. The skin array itself is left alone, so
Blender and every other glTF viewer still read the file normally.

Idempotent: the remap is recorded in asset.extras["x-overstudy-jointmap"], so a
second run refuses instead of remapping node indices again.

Usage: python3 tools/fix_joints.py assets/models/person_*.glb
"""
import json
import struct
import sys


def load_glb(path):
    d = open(path, 'rb').read()
    magic, ver, total = struct.unpack_from('<III', d, 0)
    assert magic == 0x46546C67, path
    off, js, binc = 12, None, b''
    while off < total:
        ln, ty = struct.unpack_from('<II', d, off)
        chunk = d[off + 8:off + 8 + ln]
        if ty == 0x4E4F534A:
            js = json.loads(chunk)
        elif ty == 0x004E4942:
            binc = bytearray(chunk)
        off += 8 + ln
    return js, binc


def write_glb(path, js, binc):
    jb = json.dumps(js, separators=(',', ':')).encode()
    jb += b' ' * ((4 - len(jb) % 4) % 4)
    binc = bytes(binc) + b'\x00' * ((4 - len(binc) % 4) % 4)
    out = (struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(jb) + 8 + len(binc))
           + struct.pack('<II', len(jb), 0x4E4F534A) + jb
           + struct.pack('<II', len(binc), 0x004E4942) + binc)
    open(path, 'wb').write(out)


def fix(path):
    js, binc = load_glb(path)
    if js.get('asset', {}).get('extras', {}).get('x-overstudy-jointmap'):
        return 'already remapped'
    skins = js.get('skins') or []
    if len(skins) != 1:
        return 'no single skin, skipped'
    joints = skins[0]['joints']
    if joints == list(range(len(joints))):
        js['asset'].setdefault('extras', {})['x-overstudy-jointmap'] = 1
        write_glb(path, js, binc)
        return 'already node-ordered'
    slots = 0
    for mesh in js['meshes']:
        for prim in mesh['primitives']:
            ai = prim['attributes'].get('JOINTS_0')
            if ai is None:
                continue
            acc = js['accessors'][ai]
            bv = js['bufferViews'][acc['bufferView']]
            if acc['componentType'] != 5121 or acc['type'] != 'VEC4':
                raise SystemExit('%s: JOINTS_0 is not vec4 u8' % path)
            base = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
            stride = bv.get('byteStride') or 4
            n = acc['count']
            for k in range(n):
                o = base + k * stride
                for c in range(4):
                    j = binc[o + c]
                    binc[o + c] = joints[j] if j < len(joints) else j
            slots += n
    js['asset'].setdefault('extras', {})['x-overstudy-jointmap'] = 1
    write_glb(path, js, binc)
    return 'remapped %d vertices' % slots


def main():
    paths = sys.argv[1:]
    if not paths:
        print(__doc__)
        return 1
    for p in paths:
        print('%-46s %s' % (p, fix(p)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
