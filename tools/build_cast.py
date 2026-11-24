"""Assemble the nine-person cast from five distinct bases, dressed per role.

Roles are not tints of one mesh: each is a base body (male, female secretary,
cartoon woman, gramps) plus garments added by dress_cast.py, so silhouette and
build differ as well as colour.

Usage: python3 tools/build_cast.py [--only role]
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_cast
import paint_glb as pg
import texprobe

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = '/tmp/castbuild'
B = os.path.join(TMP, 'bases')

# role, base fbx/blend source, height, shirt hue or None, dress role
SOURCES = {
    'male': ('/tmp/cc0/x_yugg/Male Character PS1_PSX/MaleCharacter.fbx', 1.75),
    'secretary': ('/tmp/cc0/x_secretary/female_secretary.fbx', 1.70),
    'woman': ('/tmp/cc0/x_woman/LowPolyCartoonWoman/FBX/LowPolyCartoonWoman.fbx', 1.66),
    'gramps': ('/tmp/cc0/x_katcho/CharacterSet/Gramps/Gramps.blend', 1.66),
    'granny': ('/tmp/cc0/x_katcho/CharacterSet/Granny/Granny.blend', 1.52),
}
TEXTURES = {
    'woman': '/tmp/cc0/x_woman/LowPolyCartoonWoman/texture/WomanySpyTexture_256.png',
    'gramps': '/tmp/cc0/x_katcho/CharacterSet/Gramps/gramps.png',
    'granny': '/tmp/cc0/x_katcho/CharacterSet/Granny/granny.png',
}

ROLES = [
    # role            base          height  shirt hue  dress role
    ('student',      'male',        1.62,   212.0,   'student'),
    ('teacher',      'secretary',   1.68,   None,    'teacher'),
    ('kid',          'male',        1.28,   118.0,   'kid'),
    ('parent',       'woman',       1.64,   None,    'parent'),
    ('guard',        'male',        1.79,   12.0,    'guard'),
    ('invigilator',  'secretary',   1.70,   None,    'invigilator'),
    ('shopkeeper',   'male',        1.66,   150.0,   'shopkeeper'),
    ('old_man',      'gramps',      1.64,   None,    'old_man'),
    ('crowd',        'male',        1.68,   208.0,   'crowd'),
]


def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    for line in r.stdout.splitlines():
        if line.startswith(('PERSON', 'BASE', 'DRESS', 'CAST', 'ERR')):
            print('  ' + line)
    if r.returncode != 0:
        print('  FAILED %s\n%s' % (cmd[0], r.stderr[-400:]))
        raise SystemExit(1)


def prep_base(key):
    os.makedirs(B, exist_ok=True)
    src, height = SOURCES[key]
    out = os.path.join(B, key + '.glb')
    if not os.path.exists(out):
        sh(['blender', '-b', '--factory-startup', '--python',
            os.path.join(ROOT, 'tools/conv_person.py'), '--', src, out, str(height)])
        if key in TEXTURES:
            subprocess.run([sys.executable, os.path.join(ROOT, 'tools/embed_tex.py'),
                            out, TEXTURES[key]], capture_output=True,
                           check=False, cwd=ROOT)      # embed_tex prints, ignore
    return out


def recolour_copy(src, dst, hue, height, width=1.0):
    """Shift the atlas shirt to `hue` and set the build scale, as make_cast does."""
    js, binc = pg.load_glb(src)
    img = js['images'][0]
    bv = js['bufferViews'][img['bufferView']]
    off = bv.get('byteOffset', 0)
    open('/tmp/_bc.png', 'wb').write(binc[off:off + bv['byteLength']])
    w, h, ch, rows = texprobe.decode_png('/tmp/_bc.png')
    flat = b''.join(rows)
    if ch == 3:
        pixels = bytearray(w * h * 4)
        for i in range(w * h):
            pixels[i * 4:i * 4 + 3] = flat[i * 3:i * 3 + 3]
            pixels[i * 4 + 3] = 255
    else:
        pixels = bytearray(flat)
    n = w * h * 4
    raw = make_cast.recolour(pixels, n, hue, 0.95, None, 1.0)
    stride = w * 4
    png = pg.png_bytes(b''.join(b'\x00' + raw[r:r + stride] for r in range(0, n, stride)), w, h)
    binc = bytearray(binc)
    pad = (4 - len(binc) % 4) % 4
    binc += b'\x00' * pad
    js['bufferViews'].append({'buffer': 0, 'byteOffset': len(binc), 'byteLength': len(png)})
    binc += png
    js['images'].append({'bufferView': len(js['bufferViews']) - 1,
                         'mimeType': 'image/png', 'name': 'atlas'})
    js['textures'].append({'sampler': 0, 'source': len(js['images']) - 1})
    for mat in js['materials']:
        pbr = mat.setdefault('pbrMetallicRoughness', {})
        pbr['baseColorFactor'] = [1.0, 1.0, 1.0, 1.0]
        pbr['baseColorTexture'] = {'index': len(js['textures']) - 1}
    hf = 1.0
    if height:
        hf = height / (max(a['max'][1] for a in js['accessors']
                           if a.get('type') == 'VEC3' and 'min' in a) or 1.0)
    binc = pg.scale_positions(js, bytes(binc), hf, width) if hasattr(pg, 'scale_positions') else bytes(binc)
    js['buffers'] = [{'byteLength': len(binc) + ((4 - len(binc) % 4) % 4)}]
    pg.write_glb(dst, js, binc)


def main():
    only = None
    if '--only' in sys.argv:
        only = sys.argv[sys.argv.index('--only') + 1]
    os.makedirs(TMP, exist_ok=True)
    for role, base_key, height, hue, dress in ROLES:
        if only and role != only:
            continue
        print('CAST %s (%s)' % (role, base_key))
        base = prep_base(base_key)
        staged = os.path.join(TMP, role + '_base.glb')
        if hue is None:
            subprocess.run(['cp', base, staged], check=True)
        else:
            print('  recolour hue %s' % hue)
            recolour_copy(base, staged, hue, None)
        out = os.path.join(ROOT, 'assets/models/person_%s.glb' % role)
        sh(['blender', '-b', '--factory-startup', '--python',
            os.path.join(ROOT, 'tools/dress_cast.py'), '--', staged, out, dress])


if __name__ == '__main__':
    main()
