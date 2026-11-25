# OVERSTUDY - palette_patch.py : rewrite the cast's shirt/trouser/shoe colours
# inside the existing GLBs.
#
# Re-running the Blender body build takes hours on a loaded machine, but the
# palette is just three material factors in the glTF JSON, so the cast sheet can
# be re-coloured in seconds with no mesh work at all. The tables and the index
# strides match tools/pack_body.py so a later rebuild produces the same colours.
import json
import os
import struct
import sys

SHIRTS = [(214, 206, 188), (108, 132, 158), (116, 134, 104), (128, 74, 66),
          (176, 148, 84), (150, 146, 140), (158, 132, 106), (226, 222, 212),
          (96, 110, 124), (150, 96, 70), (96, 126, 120), (140, 132, 148)]
PANTS = [(62, 74, 94), (52, 52, 54), (90, 72, 56), (150, 136, 112),
         (34, 34, 36), (84, 88, 66), (110, 108, 104)]
SHOES = [(30, 28, 26), (58, 48, 40), (22, 22, 24)]


def lin(c):
    return [round((v / 255.0) ** 2.2, 5) for v in c]


def patch(path, order):
    d = open(path, 'rb').read()
    jlen = struct.unpack('<I', d[12:16])[0]
    j = json.loads(d[20:20 + jlen])
    rest = d[20 + jlen:]
    want = {'c_shirt': lin(SHIRTS[(order * 5) % len(SHIRTS)]),
            'c_pants': lin(PANTS[(order * 3) % len(PANTS)]),
            'c_shoe': lin(SHOES[order % len(SHOES)])}
    for m in j.get('materials', []):
        w = want.get(m.get('name'))
        if w:
            m.setdefault('pbrMetallicRoughness', {})['baseColorFactor'] = w + [1.0]
    nb = json.dumps(j, separators=(',', ':')).encode()
    nb += b' ' * ((4 - len(nb) % 4) % 4)
    out = b'glTF' + struct.pack('<II', 2, 12 + 8 + len(nb) + len(rest))
    out += struct.pack('<I', len(nb)) + b'JSON' + nb + rest
    open(path, 'wb').write(out)
    return want


def main():
    models = sys.argv[1]
    names = sorted(os.path.splitext(f)[0] for f in os.listdir(models)
                   if f.startswith('person_') and f.endswith('.glb'))
    for i, n in enumerate(names):
        patch(os.path.join(models, n + '.glb'), i)
    print('PATCHED %d' % len(names))


main()
