"""Assemble the cast as INDIVIDUALS, not role templates.

Each entry in LOOKS is one person: a base body mesh, a body build (height and
width), a shirt hue, and a set of garment/hair/face choices handed to
dress_cast.py. Two pupils in the same room therefore differ in mesh, build,
hair, face and outfit rather than in shirt colour alone - recolouring one body
nine times produced the "everyone is twins" cast.

`person_<role>.glb` is variant 1 of a role; `person_<role>_2.glb` ... are the
others. rooms.cpp picks a variant per NPC slot.

Usage: python3 tools/build_cast.py [--only name] [--list]
"""
import colorsys
import json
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

# base key -> (source, nominal height, skin rgb, hair rgb)
SOURCES = {
    'male': ('/tmp/cc0/x_yugg/Male Character PS1_PSX/MaleCharacter.fbx', 1.75,
             (154, 138, 118), (58, 50, 44)),
    'secretary': ('/tmp/cc0/x_secretary/female_secretary.fbx', 1.70,
                  (160, 142, 122), (196, 178, 140)),
    'woman': ('/tmp/cc0/x_woman/LowPolyCartoonWoman/FBX/LowPolyCartoonWoman.fbx', 1.66,
              (166, 146, 124), (208, 190, 150)),
    'gramps': ('/tmp/cc0/x_katcho/CharacterSet/Gramps/Gramps.blend', 1.66,
               (168, 150, 126), (188, 184, 178)),
    'granny': ('/tmp/cc0/x_katcho/CharacterSet/Granny/Granny.blend', 1.52,
               (176, 158, 136), (200, 198, 192)),
}
TEXTURES = {
    'woman': '/tmp/cc0/x_woman/LowPolyCartoonWoman/texture/WomanySpyTexture_256.png',
    'gramps': '/tmp/cc0/x_katcho/CharacterSet/Gramps/gramps.png',
    'granny': '/tmp/cc0/x_katcho/CharacterSet/Granny/granny.png',
}

ACCENT = (166, 102, 42)          # the one hot accent the look allows


def hsv(h, s, v):
    r, g, b = colorsys.hsv_to_rgb((h % 360) / 360.0, s, v)
    return (int(r * 255), int(g * 255), int(b * 255))


def L(name, base, height, width, hue, **kw):
    """One individual. `kw` are dress_cast look fields."""
    d = dict(name=name, role=name.split('_')[0], base=base, height=height,
             width=width, hue=hue)
    d.update(kw)
    return d


# Every entry is a different person: base mesh, build, height, hair silhouette
# AND hair colour, skin tone, garment cut and garment colour.
HAIR = {'black': (40, 36, 34), 'dkbrown': (62, 48, 38), 'brown': (90, 66, 46),
        'auburn': (108, 60, 36), 'blonde': (186, 164, 118), 'sandy': (150, 132, 98),
        'grey': (168, 166, 162), 'white': (204, 202, 196)}
SKIN = {'pale': (206, 182, 164), 'light': (196, 168, 150), 'mid': (168, 140, 118),
        'tan': (150, 120, 96), 'deep': (120, 94, 74)}

LOOKS = [
    # -- pupils (six builds, mixed bases and heights) ------------------------
    L('student', 'male', 1.64, 1.02, 212.0, top='tee',
      legs='trousers', hair='short', face='round', extra='backpack',
      c_hair=HAIR['black'], c_skin=SKIN['light'],
      c_top=hsv(212, 0.26, 0.42), c_leg=hsv(212, 0.10, 0.26),
      c_acc=hsv(30, 0.14, 0.30)),
    L('student_2', 'male', 1.55, 0.96, 96.0, top='longsleeve',
      legs='skirt', hair='bob', face='narrow',
      c_hair=HAIR['auburn'], c_skin=SKIN['pale'],
      c_top=hsv(96, 0.20, 0.40), c_leg=hsv(240, 0.10, 0.30),
      c_acc=hsv(30, 0.20, 0.34)),
    L('student_3', 'male', 1.59, 0.98, 8.0, top='hoodie',
      legs='trousers', hair='ponytail', face='square', extra='backpack',
      c_hair=HAIR['brown'], c_skin=SKIN['mid'],
      c_top=hsv(8, 0.30, 0.36), c_leg=hsv(220, 0.12, 0.24),
      c_acc=hsv(220, 0.10, 0.28)),
    L('student_4', 'male', 1.70, 1.09, 268.0, top='shirt', legs='trousers',
      hair='fringe', face='wide', c_hair=HAIR['sandy'], c_skin=SKIN['tan'],
      c_top=hsv(268, 0.22, 0.40), c_leg=hsv(30, 0.08, 0.24),
      c_acc=hsv(30, 0.10, 0.30)),
    L('student_5', 'male', 1.50, 1.05, 40.0, top='cardigan', legs='skirt',
      hair='bun', face='round', c_hair=HAIR['black'],
      c_skin=SKIN['light'],
      c_top=hsv(40, 0.16, 0.44), c_leg=hsv(20, 0.10, 0.26),
      c_acc=hsv(20, 0.14, 0.32)),
    L('student_6', 'male', 1.57, 0.94, 176.0, top='hoodie', legs='shorts',
      hair='curls', face='long', extra='backpack', c_hair=HAIR['dkbrown'],
      c_skin=SKIN['deep'],
      c_top=hsv(176, 0.22, 0.36), c_leg=hsv(210, 0.10, 0.30),
      c_acc=hsv(210, 0.08, 0.26)),
    # -- crowd (the exam hall and the street) -------------------------------
    L('crowd', 'male', 1.70, 1.04, 208.0, top='longsleeve', legs='trousers',
      hair='short', face='round', c_hair=HAIR['brown'], c_skin=SKIN['tan'],
      c_top=hsv(208, 0.18, 0.38), c_leg=hsv(210, 0.08, 0.22)),
    L('crowd_2', 'male', 1.66, 0.98, 300.0, top='jacket', legs='skirt',
      hair='bob', face='narrow', c_hair=HAIR['black'], c_skin=SKIN['pale'],
      c_top=hsv(300, 0.14, 0.36), c_leg=hsv(270, 0.08, 0.22)),
    L('crowd_3', 'male', 1.61, 1.02, 28.0, top='coat', legs='dress',
      hair='long', face='round', c_hair=HAIR['auburn'],
      c_skin=SKIN['light'],
      c_top=hsv(28, 0.18, 0.40), c_leg=hsv(28, 0.12, 0.30)),
    L('crowd_4', 'male', 1.77, 1.11, 150.0, top='sweater', legs='trousers',
      hair='shaved', face='square', extra='scarf', face_extra=['stubble'],
      c_hair=HAIR['grey'], c_skin=SKIN['deep'],
      c_top=hsv(150, 0.16, 0.36), c_leg=hsv(120, 0.08, 0.22)),
    L('crowd_5', 'male', 1.67, 0.96, 200.0, top='jacket', legs='trousers',
      hair='short', face='long', c_hair=HAIR['grey'], c_skin=SKIN['tan'],
      c_top=hsv(200, 0.16, 0.34), c_leg=hsv(210, 0.08, 0.24)),
    L('crowd_6', 'male', 1.73, 0.99, 190.0, top='tee', legs='trousers',
      hair='wavy', face='wide', hat='beanie', c_hair=HAIR['dkbrown'],
      c_skin=SKIN['mid'],
      c_top=hsv(190, 0.18, 0.38), c_leg=hsv(210, 0.08, 0.24)),
    # -- staff (two each, different bases and jobs) -------------------------
    L('teacher', 'male', 1.68, 1.00, 32.0, top='cardigan', legs='skirt',
      hair='bun', face='narrow', c_hair=HAIR['brown'], c_skin=SKIN['light'],
      c_top=hsv(32, 0.12, 0.46), c_leg=hsv(30, 0.10, 0.26)),
    L('teacher_2', 'male', 1.75, 1.03, 220.0, top='shirt', legs='trousers',
      hair='short', face='long', face_extra=['stubble'], c_hair=HAIR['black'],
      c_skin=SKIN['mid'],
      c_top=hsv(220, 0.16, 0.40), c_leg=hsv(220, 0.08, 0.22)),
    L('invigilator', 'male', 1.73, 0.98, 32.0, top='dress_top',
      legs='skirt', hair='ponytail', face='square', extra='lanyard',
      c_hair=HAIR['black'], c_skin=SKIN['pale'],
      c_top=hsv(32, 0.10, 0.48), c_leg=hsv(270, 0.08, 0.24),
      c_acc=hsv(32, 0.14, 0.36)),
    L('invigilator_2', 'male', 1.69, 1.01, 210.0, top='shirt', legs='trousers',
      hair='sidepart', face='round', extra='clipboard', c_hair=HAIR['grey'],
      c_skin=SKIN['tan'],
      c_top=hsv(210, 0.14, 0.42), c_leg=hsv(210, 0.08, 0.24),
      c_acc=hsv(30, 0.10, 0.32)),
    L('guard', 'male', 1.81, 1.08, 12.0, top='jacket', legs='trousers',
      hair='short', face='square', hat='peakcap', extra='hivis',
      c_hair=HAIR['black'], c_skin=SKIN['deep'],
      c_top=hsv(12, 0.14, 0.32), c_leg=hsv(220, 0.10, 0.20),
      c_acc=hsv(40, 0.55, 0.62)),
    L('guard_2', 'male', 1.72, 0.99, 12.0, top='jacket', legs='trousers',
      hair='bob', face='long', hat='kerchief', extra='hivis',
      c_hair=HAIR['dkbrown'], c_skin=SKIN['light'],
      c_top=hsv(12, 0.12, 0.34), c_leg=hsv(220, 0.10, 0.22),
      c_acc=hsv(40, 0.55, 0.62)),
    L('shopkeeper', 'male', 1.65, 1.06, 28.0, top='apron_top', legs='trousers',
      hair='short', face='round', extra='apron', face_extra=['beard'],
      c_hair=HAIR['grey'], c_skin=SKIN['tan'],
      c_top=hsv(28, 0.14, 0.38), c_leg=hsv(30, 0.08, 0.24),
      c_acc=hsv(28, 0.10, 0.44)),
    L('shopkeeper_2', 'male', 1.58, 1.00, 28.0, top='apron_top', legs='skirt',
      hair='pigtails', face='narrow', extra='apron', c_hair=HAIR['brown'],
      c_skin=SKIN['light'],
      c_top=hsv(28, 0.12, 0.40), c_leg=hsv(30, 0.12, 0.28),
      c_acc=hsv(28, 0.10, 0.46)),
    L('kid', 'male', 1.23, 1.00, 118.0, top='tee', legs='shorts',
      hair='fringe', face='round', extra='backpack', c_hair=HAIR['brown'],
      c_skin=SKIN['light'], c_top=hsv(118, 0.24, 0.44),
      c_leg=hsv(210, 0.12, 0.28), c_acc=ACCENT),
    L('kid_2', 'male', 1.29, 1.04, 32.0, top='hoodie', legs='shorts',
      hair='curls', face='wide', hat='beanie', c_hair=HAIR['black'],
      c_skin=SKIN['deep'],
      c_top=hsv(32, 0.26, 0.40), c_leg=hsv(210, 0.12, 0.26),
      c_acc=hsv(20, 0.30, 0.30)),
    L('parent', 'male', 1.63, 1.02, 20.0, top='coat', legs='skirt',
      hair='long', face='round', c_hair=HAIR['auburn'],
      c_skin=SKIN['pale'],
      c_top=hsv(20, 0.12, 0.34), c_leg=hsv(270, 0.08, 0.24),
      c_acc=hsv(30, 0.14, 0.34)),
    L('parent_2', 'male', 1.71, 1.05, 20.0, top='jacket', legs='trousers',
      hair='short', face='square', extra='scarf', c_hair=HAIR['dkbrown'],
      c_skin=SKIN['mid'],
      c_top=hsv(20, 0.14, 0.32), c_leg=hsv(220, 0.08, 0.22),
      c_acc=hsv(30, 0.12, 0.36)),
    L('old_man', 'male', 1.63, 0.97, 30.0, top='coat', legs='trousers',
      hair='shaved', face='long', hat='flatcap', face_extra=['beard'],
      c_hair=HAIR['white'], c_skin=SKIN['tan'],
      c_top=hsv(30, 0.14, 0.34), c_leg=hsv(30, 0.08, 0.24),
      c_acc=hsv(30, 0.10, 0.30)),
    L('old_man_2', 'male', 1.54, 0.98, 30.0, top='cardigan', legs='skirt',
      hair='bun', face='round', hat='kerchief', c_hair=HAIR['white'],
      c_skin=SKIN['light'],
      c_top=hsv(30, 0.10, 0.44), c_leg=hsv(270, 0.08, 0.24),
      c_acc=hsv(30, 0.10, 0.34)),
    L('father', 'male', 1.83, 1.06, 26.0, top='sweater', legs='trousers',
      hair='short', face='square', c_hair=HAIR['black'], c_skin=SKIN['tan'],
      c_top=hsv(26, 0.14, 0.36), c_leg=hsv(210, 0.08, 0.22)),
    L('father_2', 'male', 1.76, 1.00, 26.0, top='shirt', legs='trousers',
      hair='sidepart', face='long', extra='scarf', c_hair=HAIR['brown'],
      c_skin=SKIN['pale'],
      c_top=hsv(26, 0.16, 0.40), c_leg=hsv(30, 0.08, 0.24)),
]


# Trousers were all near-black, which made half the cast read as recolours of
# one another in a contact sheet. These are still inside the dark band the
# palette wants, but they give the lower half of each figure its own tone.
# The cast is one male base, so silhouette variety comes from these builds.
BUILD = {
    'student': 'lean', 'student_2': 'slim', 'student_3': 'normal',
    'student_4': 'broad', 'student_5': 'small', 'student_6': 'lean',
    'crowd': 'broad', 'crowd_2': 'slim', 'crowd_3': 'soft', 'crowd_4': 'stocky',
    'crowd_5': 'lean', 'crowd_6': 'normal',
    'teacher': 'slim', 'teacher_2': 'normal', 'invigilator': 'slim',
    'invigilator_2': 'lean', 'guard': 'stocky', 'guard_2': 'normal',
    'shopkeeper': 'broad', 'shopkeeper_2': 'slim', 'kid': 'small',
    'kid_2': 'small', 'parent': 'slim', 'parent_2': 'broad',
    'old_man': 'lean', 'old_man_2': 'small', 'father': 'stocky',
    'father_2': 'normal',
}
# Skull shape: the same mesh reads as a different head at these scales.
HEAD = {
    'student': (1.02, 1.00), 'student_2': (0.96, 1.04), 'student_3': (1.00, 0.96),
    'student_4': (1.06, 1.03), 'student_5': (0.94, 0.98), 'student_6': (1.00, 1.06),
    'crowd': (1.03, 0.97), 'crowd_2': (0.95, 1.05), 'crowd_3': (0.98, 1.02),
    'crowd_4': (1.07, 1.00), 'crowd_5': (0.97, 0.99), 'crowd_6': (1.01, 1.04),
    'teacher': (0.96, 1.00), 'teacher_2': (1.02, 1.03), 'invigilator': (0.95, 1.01),
    'invigilator_2': (1.04, 0.98), 'guard': (1.05, 0.97), 'guard_2': (0.97, 1.02),
    'shopkeeper': (1.03, 1.05), 'shopkeeper_2': (0.94, 1.00), 'kid': (1.06, 1.02),
    'kid_2': (1.02, 1.06), 'parent': (0.96, 1.01), 'parent_2': (1.05, 0.98),
    'old_man': (1.00, 0.97), 'old_man_2': (0.93, 1.03), 'father': (1.08, 1.02),
    'father_2': (0.99, 1.00),
}

TROUSER = {
    'student': (52, 52, 56), 'student_2': (74, 70, 62), 'student_3': (44, 52, 70),
    'student_4': (70, 58, 44), 'student_5': (58, 58, 64), 'student_6': (66, 70, 54),
    'crowd': (48, 46, 50), 'crowd_2': (60, 54, 58), 'crowd_3': (40, 40, 44),
    'crowd_4': (56, 60, 68), 'crowd_5': (70, 64, 54), 'crowd_6': (44, 48, 58),
    'teacher': (62, 56, 60), 'teacher_2': (46, 48, 54), 'invigilator': (54, 52, 62),
    'invigilator_2': (72, 68, 60), 'guard': (38, 40, 46), 'guard_2': (38, 40, 46),
    'shopkeeper': (68, 60, 48), 'shopkeeper_2': (60, 56, 66), 'kid': (48, 52, 64),
    'kid_2': (58, 54, 46), 'parent': (42, 42, 48), 'parent_2': (50, 48, 44),
    'old_man': (66, 62, 54), 'old_man_2': (56, 52, 60), 'father': (44, 46, 52),
    'father_2': (64, 58, 50),
}
for _lk in LOOKS:
    _lk['build'] = BUILD.get(_lk['name'], 'normal')
    _lk['head_w'], _lk['head_d'] = HEAD.get(_lk['name'], (1.0, 1.0))
    if _lk['name'] in TROUSER:
        _lk['c_leg'] = TROUSER[_lk['name']]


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
    src, height, _skin, _hair = SOURCES[key]
    out = os.path.join(B, key + '.glb')
    if not os.path.exists(out):
        raw = out.replace('.glb', '_raw.glb')
        sh(['blender', '-b', '--factory-startup', '--python',
            os.path.join(ROOT, 'tools/conv_person.py'), '--', src, raw, str(height)])
        # Some bases ship with the arms straight out. Fold them down before the
        # garments are measured, so sleeves sit on hanging arms. Two passes:
        # the first rotation moves the bulk of the arm, the second catches the
        # hand a few vertices short of the cluster it selected.
        tmp = out.replace('.glb', '_p1.glb')
        sh(['blender', '-b', '--factory-startup', '--python',
            os.path.join(ROOT, 'tools/pose_arms.py'), '--', raw, tmp])
        sh(['blender', '-b', '--factory-startup', '--python',
            os.path.join(ROOT, 'tools/pose_arms.py'), '--', tmp, out])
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
    raw = (make_cast.recolour(pixels, n, hue, 0.95, None, 1.0) if hue is not None
           else bytes(pixels))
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
    for mat in js.setdefault('materials', []):
        pbr = mat.setdefault('pbrMetallicRoughness', {})
        pbr['baseColorFactor'] = [1.0, 1.0, 1.0, 1.0]
        pbr['baseColorTexture'] = {'index': len(js['textures']) - 1}
    # role heights are given against a 1.75 m nominal adult
    cur = max(a['max'][1] for a in js['accessors'] if a.get('type') == 'VEC3' and 'min' in a)
    binc = pg.scale_positions(js, bytes(binc), height / max(cur, 0.01), width)
    js['buffers'] = [{'byteLength': len(binc) + ((4 - len(binc) % 4) % 4)}]
    pg.write_glb(dst, js, binc)


def main():
    only = None
    if '--only' in sys.argv:
        only = sys.argv[sys.argv.index('--only') + 1]
    if '--list' in sys.argv:
        for lk in LOOKS:
            print('%-14s %-9s %.2fm w%.2f %s/%s/%s/%s' % (
                lk['name'], lk['base'], lk['height'], lk['width'],
                lk.get('top'), lk.get('legs'), lk.get('hair'), lk.get('face')))
        return
    os.makedirs(TMP, exist_ok=True)
    for lk in LOOKS:
        if only and lk['name'] != only:
            continue
        skin, hair = SOURCES[lk['base']][2], SOURCES[lk['base']][3]
        print('CAST %s (%s %.2fm)' % (lk['name'], lk['base'], lk['height']))
        base = prep_base(lk['base'])
        staged = os.path.join(TMP, lk['name'] + '_base.glb')
        recolour_copy(base, staged, lk['hue'], lk['height'], lk['width'])
        look = dict(lk)
        look['c_skin'] = list(lk.get('c_skin') or skin)
        look['c_hair'] = list(lk.get('c_hair') or hair)
        look.pop('base', None)
        look.pop('height', None)
        look.pop('width', None)
        look.pop('hue', None)
        out = os.path.join(ROOT, 'assets/models/person_%s.glb' % lk['name'])
        sh(['blender', '-b', '--factory-startup', '--python',
            os.path.join(ROOT, 'tools/dress_cast.py'), '--', staged, out,
            json.dumps(look)])


if __name__ == '__main__':
    main()
