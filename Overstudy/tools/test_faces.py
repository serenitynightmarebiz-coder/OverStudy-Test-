#!/usr/bin/env python3
"""test_faces.py - do the cast's face marks actually render?

The failing-first test for the face work. Each sample model is copied, its
c_face material is painted magenta, and the copy is rendered head-on by
tools/face_render. Magenta pixels must come back. Contrast is deliberately
removed from the question: if the marks are drawn at all, magenta appears even
on a dark face, and if the count is zero the primitive is not being rasterised -
which is a completely different bug from "the mouth is too small".

RED (what this caught): every model returned 0 magenta pixels, so the marks were
never drawn, and all the earlier sizing/contrast work was aimed at nothing.

Usage: python3 tools/test_faces.py [sample_count]
"""

import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MODELS = os.path.join(ROOT, 'assets', 'models')
BIN = '/tmp/face_render'
MAGENTA = (255, 0, 255)
MIN_PIXELS = 40          # 5 marks on a 512 px frame; 40 is deliberately generous


def build():
    r = subprocess.run(['gcc', os.path.join(HERE, 'face_render.c'), '-o', BIN,
                        '-lraylib', '-lGL', '-lm', '-lpthread', '-ldl'],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-800:])
        sys.exit(2)


def paint(src, dst):
    data = open(src, 'rb').read()
    jlen = struct.unpack('<I', data[12:16])[0]
    js = json.loads(data[20:20 + jlen])
    off = 20 + jlen
    binlen = struct.unpack('<I', data[off:off + 4])[0]
    binary = data[off + 8: off + 8 + binlen]
    for m in js['materials']:
        if m.get('name') == 'c_face':
            pbr = m.setdefault('pbrMetallicRoughness', {})
            pbr['baseColorFactor'] = [1.0, 0.0, 1.0, 1.0]
            # Every material in these files points at the same atlas, and the
            # face UVs are a single texel. Left in place, magenta multiplied by a
            # dark texel is black and the test cannot tell "not drawn" from
            # "drawn dark". The rasterisation question needs the texture gone.
            pbr.pop('baseColorTexture', None)
    jb = json.dumps(js, separators=(',', ':')).encode()
    jb += b' ' * ((4 - len(jb) % 4) % 4)
    total = 12 + 8 + len(jb) + 8 + len(binary)
    out = struct.pack('<III', 0x46546C67, 2, total)
    out += struct.pack('<II', len(jb), 0x4E4F534A) + jb
    out += struct.pack('<II', len(binary), 0x004E4942) + binary
    open(dst, 'wb').write(out)


def render(path):
    r = subprocess.run(['xvfb-run', '-a', BIN, path,
                        str(MAGENTA[0]), str(MAGENTA[1]), str(MAGENTA[2]), '40'],
                       capture_output=True, text=True)
    for line in r.stdout.splitlines():
        if line.startswith('PIXELS'):
            return int(line.split()[1])
    return -1


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    build()
    names = sorted(f for f in os.listdir(MODELS) if f.startswith('person_'))[:n]
    tmp = tempfile.mkdtemp()
    fails = []
    try:
        for name in names:
            dst = os.path.join(tmp, name)
            paint(os.path.join(MODELS, name), dst)
            px = render(dst)
            ok = px >= MIN_PIXELS
            print('%-28s magenta=%4d  %s' % (name, px, 'ok' if ok else 'FAIL: marks not drawn'))
            if not ok:
                fails.append(name)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print('\n%d/%d models draw their face marks' % (len(names) - len(fails), len(names)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
