"""Author the cast as PSX humanoids in Blender, from the same spec as
tools/gen_models.mjs.

    blender -b --python tools/blender_body.py -- <outdir> [names...]

Proportions are measured off a PS1 character reference (Silent Hill's Harry
Mason: 608 tris, 332 verts, 0.51 x 0.41 x 1.71 m) and from a turnaround sheet in
images/psx-humanoid-reference-*.jpg, in fractions of total height:

    head with hair 0.13   neck 0.02   shoulder line 0.82   jacket hem 0.53
    crotch 0.45           knee 0.24   ankle 0.05           shoe 0.05
    shoulder span 0.33    chest span 0.23   waist span 0.15
    upper arm 0.055 thick   forearm 0.045   thigh 0.076   shin 0.068

The first Blender pass used fat limbs and narrow shoulders - arms 0.096 h across
against the reference's 0.055 - which is why it read as an inflated doll rather
than a PS1 person. Anatomy is what those numbers fix; the boxy head, mitten hands
and wedge shoes are what make it read as 1999 rather than 2010.

Output is unrigged; tools/rig_cast.py adds the 19-bone armature and the six clips
the game asks for by name.
"""

import json
import math
import os
import sys

import bpy
from mathutils import Vector

SPEC = json.load(open('/tmp/cast.json'))


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, rgb):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = False
    m.diffuse_color = (rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0, 1.0)
    return m


def shade(rgb, f):
    return [max(0, min(255, int(c * f))) for c in rgb[:3]]


def props(p):
    sex = p.get('sex') == 'f'
    return dict(sex=sex,
                bulk=p.get('build', 1.0),
                sw=p.get('shoulders', 1.0) * (0.90 if sex else 1.0),
                ww=p.get('waist', 1.0) * (0.88 if sex else 1.0),
                hw=p.get('hips', 1.0) * (1.10 if sex else 1.0),
                lw=p.get('limbs', 1.0) * (0.92 if sex else 1.0),
                hd=p.get('heads', 1.0),
                tl=p.get('torso', 1.0),
                stoop=bool(p.get('stoop')))


def build_skin_chain(p, h):
    """Torso, arms and legs only. Head, hands and shoes are separate faceted
    parts, because a skin-modifier blob has no flat planes and PSX heads do."""
    q = props(p)
    s = 0.985 if q['stoop'] else 1.0
    lean = -0.030 * h if q['stoop'] else 0.0
    hip_z, waist_z = 0.460 * h, 0.560 * h
    chest_z = 0.670 * h * q['tl'] * s
    sh_z = 0.802 * h * q['tl'] * s
    neck_z = 0.842 * h * q['tl'] * s
    V, E = [], []

    def v(x, y, z, rx, ry):
        V.append(Vector((x, y, z)))
        return len(V) - 1, (rx, ry)

    R = []
    a = v(0, 0, hip_z, 0.085 * h * q['hw'] * q['bulk'], 0.070 * h * q['bulk'])
    b = v(0, 0, waist_z, 0.075 * h * q['ww'] * q['bulk'], 0.065 * h * q['bulk'])
    c = v(0, lean * 0.5, chest_z, 0.115 * h * q['sw'] * q['bulk'], 0.080 * h * q['bulk'])
    d = v(0, lean, sh_z, 0.150 * h * q['sw'] * q['bulk'], 0.078 * h * q['bulk'])
    e = v(0, lean * 1.1, neck_z, 0.025 * h, 0.025 * h)
    E += [(a[0], b[0]), (b[0], c[0]), (c[0], d[0]), (d[0], e[0])]
    for i in (a, b, c, d, e):
        R.append(i)

    for sx in (-1, 1):
        arm = 0.132 * h * q['sw']
        sh = v(sx * arm, lean, sh_z - 0.008 * h, 0.038 * h * q['lw'], 0.036 * h * q['lw'])
        el = v(sx * (arm + 0.016 * h), lean * 0.7, 0.580 * h, 0.026 * h * q['lw'], 0.026 * h * q['lw'])
        wr = v(sx * (arm + 0.026 * h), lean * 0.4, 0.440 * h, 0.019 * h * q['lw'], 0.018 * h * q['lw'])
        E += [(d[0], sh[0]), (sh[0], el[0]), (el[0], wr[0])]
        R += [sh, el, wr]

    for sx in (-1, 1):
        lx = 0.045 * h * q['hw']
        hp = v(sx * lx, 0, hip_z - 0.010 * h, 0.038 * h * q['lw'] * q['bulk'], 0.038 * h * q['lw'] * q['bulk'])
        kn = v(sx * (lx + 0.003 * h), 0, 0.235 * h, 0.034 * h * q['lw'] * q['bulk'], 0.034 * h * q['lw'] * q['bulk'])
        cf = v(sx * (lx + 0.004 * h), 0, 0.150 * h, 0.031 * h * q['lw'] * q['bulk'], 0.031 * h * q['lw'] * q['bulk'])
        an = v(sx * (lx + 0.004 * h), 0, 0.055 * h, 0.024 * h * q['lw'], 0.023 * h * q['lw'])
        E += [(a[0], hp[0]), (hp[0], kn[0]), (kn[0], cf[0]), (cf[0], an[0])]
        R += [hp, kn, cf, an]

    me = bpy.data.meshes.new('body')
    me.from_pydata(V, E, [])
    me.update()
    ob = bpy.data.objects.new('body', me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    sk = ob.modifiers.new('skin', 'SKIN')
    sk.use_smooth_shade = False
    sv = me.skin_vertices[0].data
    for i, r in enumerate(R):
        sv[i].radius = r[1]
    sv[0].use_root = True
    sub = ob.modifiers.new('sub', 'SUBSURF')
    sub.levels = 1
    bpy.ops.object.modifier_apply(modifier='skin')
    bpy.ops.object.modifier_apply(modifier='sub')
    target = 620 + int(90 * (h - 1.5))
    tris = len(ob.data.polygons) * 2
    if tris > target:
        dec = ob.modifiers.new('dec', 'DECIMATE')
        dec.ratio = max(0.10, target / float(tris))
        bpy.ops.object.modifier_apply(modifier='dec')
    return ob, q


def mesh_obj(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(mat)
    for poly in me.polygons:
        poly.use_smooth = False
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def ring(cx, cy, z, w, d, n=8, dz=0.0):
    pts = []
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        pts.append(Vector((cx + math.cos(a) * w, cy + math.sin(a) * d, z + dz)))
    return pts


def loft(rings, cap_bottom=True, cap_top=True):
    n = len(rings[0])
    verts = [v for r in rings for v in r]
    faces = []
    for k in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            a = k * n + i
            b = k * n + j
            c = (k + 1) * n + j
            d = (k + 1) * n + i
            faces.append((a, b, c, d))
    if cap_bottom:
        faces.append(tuple(range(n - 1, -1, -1)))
    if cap_top:
        base = (len(rings) - 1) * n
        faces.append(tuple(range(base, base + n)))
    return verts, faces


def make_neck(p, h):
    """An explicit neck. The skin-modifier chain tapers to a cap that does not
    reach the jaw, so the head read as floating; this cylinder always spans the
    gap and is guaranteed to overlap both the collar and the head."""
    n = 8
    z0, z1 = 0.780 * h, 0.890 * h
    r = 0.030 * h * props(p)['lw']
    verts, faces = [], []
    for zz in (z0, z1):
        for i in range(n):
            a = 2 * math.pi * (i + 0.5) / n
            verts.append(Vector((math.cos(a) * r, math.sin(a) * r * 0.95, zz)))
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    faces.append(tuple(range(n - 1, -1, -1)))
    faces.append(tuple(range(n, 2 * n)))
    return mesh_obj('neck', verts, faces, make_mat('skin', p['skin']))


def make_head(p, h):
    """Boxy PSX head: narrow jaw, wide cheekbones, flat crown, flat face plane."""
    q = props(p)
    hd = q['hd']
    base_z = 0.872 * h
    w = 0.050 * h * hd
    d = 0.053 * h * hd
    rings = [
        ring(0, 0, base_z, w * 0.66, d * 0.74, 8),                     # chin
        ring(0, 0, base_z + 0.030 * h, w * 0.92, d * 0.96, 8),         # jaw
        ring(0, 0, base_z + 0.060 * h, w * 1.00, d * 1.00, 8),         # cheekbone
        ring(0, 0, base_z + 0.090 * h, w * 0.96, d * 0.96, 8),         # brow
        ring(0, 0, base_z + 0.115 * h, w * 0.78, d * 0.80, 8),         # crown
    ]
    verts, faces = loft(rings)
    skin = make_mat('skin', p['skin'])
    return mesh_obj('head', verts, faces, skin)


def make_hair(p, h):
    style = p.get('hairStyle', 'short')
    if style == 'bald':
        return None
    q = props(p)
    hd = q['hd']
    base_z = 0.932 * h
    w = 0.053 * h * hd
    d = 0.057 * h * hd
    rings = [
        ring(0, 0, base_z, w * 0.96, d * 0.96, 8),
        ring(0, 0, base_z + 0.055 * h, w * 1.02, d * 1.03, 8),
        ring(0, 0, base_z + 0.100 * h, w * 0.82, d * 0.84, 8),
    ]
    verts, faces = loft(rings)
    # back mass: the whole occiput, so a back view is not a bald skull
    verts += [Vector((-w * 0.9, d * 0.30, 0.800 * h)), Vector((w * 0.9, d * 0.30, 0.800 * h)),
              Vector((w * 0.9, d * 1.02, 0.800 * h)), Vector((-w * 0.9, d * 1.02, 0.800 * h))]
    n = len(verts) - 4
    faces.append((n, n + 1, n + 2, n + 3))
    if style in ('long', 'bob'):
        z_end = 0.640 * h if style == 'bob' else 0.545 * h
        back_y = d * 1.00
        verts += [Vector((-w * 1.02, d * 0.10, z_end)), Vector((w * 1.02, d * 0.10, z_end)),
                  Vector((w * 1.02, back_y, z_end)), Vector((-w * 1.02, back_y, z_end))]
        n = len(verts) - 4
        faces.append((n, n + 1, n + 2, n + 3))
        faces.append((n - 4, n - 3, n - 1, n))     # bridge to the occiput mass
    elif style == 'ponytail':
        verts += [Vector((-w * 0.30, d * 1.05, 0.760 * h)), Vector((w * 0.30, d * 1.05, 0.760 * h)),
                  Vector((w * 0.34, d * 1.30, 0.760 * h)), Vector((-w * 0.34, d * 1.30, 0.760 * h))]
        n = len(verts) - 4
        faces.append((n, n + 1, n + 2, n + 3))
        faces.append((n - 4, n - 3, n - 1, n))
    elif style == 'bun':
        verts += [Vector((-w * 0.45, d * 0.90, 0.985 * h)), Vector((w * 0.45, d * 0.90, 0.985 * h)),
                  Vector((w * 0.45, d * 1.25, 0.985 * h)), Vector((-w * 0.45, d * 1.25, 0.985 * h))]
        n = len(verts) - 4
        faces.append((n, n + 1, n + 2, n + 3))
        faces.append((n - 4, n - 3, n - 1, n))
    return mesh_obj('hair', verts, faces, make_mat('hair', p.get('hair') or p['shirt']))


def make_face(p, h):
    """Eyes, brows, nose, mouth as shallow wedges on the flat face plane. Small:
    oversized bars turn a head into a mask, which is what the last pass did."""
    if not p.get('face', True):
        return None
    q = props(p)
    hd = q['hd']
    y = -0.050 * h * hd
    z_eye = 0.912 * h

    def quad(cx, cz, w, hh, dy):
        return [Vector((cx - w, y + dy, cz - hh)), Vector((cx + w, y + dy, cz - hh)),
                Vector((cx + w, y + dy, cz + hh)), Vector((cx - w, y + dy, cz + hh))]

    verts, faces = [], []
    for sx in (-1, 1):
        n = len(verts)
        verts += quad(sx * 0.023 * h * hd, z_eye, 0.0075 * h * hd, 0.0055 * h, -0.0005 * h)
        faces.append((n, n + 1, n + 2, n + 3))
        n = len(verts)
        verts += quad(sx * 0.023 * h * hd, z_eye + 0.016 * h, 0.0100 * h * hd, 0.0022 * h, -0.0003 * h)
        faces.append((n, n + 1, n + 2, n + 3))
    # nose: a small protruding wedge, skin coloured, so it catches light
    n = len(verts)
    verts += [Vector((-0.008 * h, y, z_eye - 0.018 * h)), Vector((0.008 * h, y, z_eye - 0.018 * h)),
              Vector((0.006 * h, y, z_eye + 0.004 * h)), Vector((-0.006 * h, y, z_eye + 0.004 * h)),
              Vector((0.0, y - 0.008 * h, z_eye - 0.016 * h))]
    faces += [(n, n + 1, n + 4), (n + 1, n + 2, n + 4), (n + 2, n + 3, n + 4), (n + 3, n, n + 4)]
    n = len(verts)
    verts += quad(0, z_eye - 0.032 * h, 0.013 * h, 0.0028 * h, -0.0006 * h)
    faces.append((n, n + 1, n + 2, n + 3))

    me = bpy.data.meshes.new('face')
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(make_mat('face', (34, 28, 26)))
    me.materials.append(make_mat('hair', p.get('hair') or p['shirt']))
    me.materials.append(make_mat('skin', p['skin']))
    for poly in me.polygons:
        poly.material_index = 1 if poly.index in (1, 3) else (2 if poly.index in (4, 5, 6, 7) else 0)
        poly.use_smooth = False
    ob = bpy.data.objects.new('face', me)
    bpy.context.collection.objects.link(ob)
    return ob


def make_hands(p, h):
    q = props(p)
    objs = []
    y = 0.0
    z_top = 0.452 * h
    for sx in (-1, 1):
        x = sx * (0.158 * h)
        w, d, ln = 0.020 * h * q['lw'], 0.017 * h, 0.060 * h
        verts = [Vector((x - w, y - d, z_top - ln)), Vector((x + w, y - d, z_top - ln)),
                 Vector((x + w, y + d, z_top - ln)), Vector((x - w, y + d, z_top - ln)),
                 Vector((x - w * 0.9, y - d * 0.9, z_top)), Vector((x + w * 0.9, y - d * 0.9, z_top)),
                 Vector((x + w * 0.9, y + d * 0.9, z_top)), Vector((x - w * 0.9, y + d * 0.9, z_top))]
        faces = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)]
        tw, td = 0.009 * h, 0.008 * h
        tx = x + sx * (w * 1.15)
        ty = y - 0.010 * h
        verts += [Vector((tx - tw, ty - td, z_top - ln * 0.70)), Vector((tx + tw, ty - td, z_top - ln * 0.70)),
                  Vector((tx + tw, ty + td, z_top - ln * 0.70)), Vector((tx - tw, ty + td, z_top - ln * 0.70)),
                  Vector((tx - tw, ty - td, z_top - ln * 0.12)), Vector((tx + tw, ty - td, z_top - ln * 0.12)),
                  Vector((tx + tw, ty + td, z_top - ln * 0.12)), Vector((tx - tw, ty + td, z_top - ln * 0.12))]
        faces += [(8, 9, 13, 12), (9, 10, 14, 13), (10, 11, 15, 14), (11, 8, 12, 15),
                  (12, 13, 14, 15), (11, 10, 9, 8)]
        objs.append(mesh_obj('hand', verts, faces, make_mat('skin', p['skin'])))
    return objs


def make_shoes(p, h):
    q = props(p)
    shoe = make_mat('shoes', shade(p['pants'], 0.5))
    objs = []
    for sx in (-1, 1):
        x = sx * 0.048 * h * q['hw']
        w = 0.026 * h * q['lw']
        heel, toe = 0.034 * h, -0.078 * h
        verts = [Vector((x - w, heel, 0)), Vector((x + w, heel, 0)),
                 Vector((x + w, toe, 0)), Vector((x - w, toe, 0)),
                 Vector((x - w * 0.94, heel, 0.058 * h)), Vector((x + w * 0.94, heel, 0.058 * h)),
                 Vector((x + w * 0.92, toe + 0.006 * h, 0.040 * h)), Vector((x - w * 0.92, toe + 0.006 * h, 0.040 * h))]
        faces = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        objs.append(mesh_obj('shoe', verts, faces, shoe))
    return objs


def make_dress(p, h):
    if not p.get('dress'):
        return None
    n = 12
    verts, faces = [], []
    for zz, rr in ((0.500 * h, 0.098 * h), (0.300 * h, 0.150 * h)):
        for i in range(n):
            a = 2 * math.pi * (i + 0.5) / n
            verts.append(Vector((math.cos(a) * rr, math.sin(a) * rr * 0.78, zz)))
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    faces.append(tuple(range(n - 1, -1, -1)))
    faces.append(tuple(range(n, 2 * n)))
    d = mesh_obj('dress', verts, faces, make_mat('skirt', shade(p['pants'], 0.80)))
    d.scale = (1.0, 1.0, 1.0)
    return d


def make_collar_belt(p, h):
    """A collar and a belt are two triangles' worth of geometry that turn a
    single coloured tube into a shirt and trousers."""
    shirt_dk = make_mat('collar', shade(p['shirt'], 0.72))
    pants_dk = make_mat('belt', shade(p['pants'], 0.60))
    objs = []
    for name, zz, ww, dd, mat, height in (
            ('collar', 0.792 * h, 0.062 * h, 0.056 * h, shirt_dk, 0.010 * h),
            ('belt', 0.512 * h, 0.078 * h, 0.068 * h, pants_dk, 0.014 * h)):
        n = 8
        verts, faces = [], []
        for z in (zz, zz + height):
            for i in range(n):
                a = 2 * math.pi * (i + 0.5) / n
                verts.append(Vector((math.cos(a) * ww, math.sin(a) * dd, z)))
        for i in range(n):
            j = (i + 1) % n
            faces.append((i, j, n + j, n + i))
        objs.append(mesh_obj(name, verts, faces, mat))
    return objs


def paint(ob, p, h, q):
    """Clothes by height band; the arm tubes are sleeves all the way to the
    wrist, which is how the reference jacket behaves."""
    mats = [make_mat('skin', p['skin']), make_mat('shirt', p['shirt']),
            make_mat('pants', p['pants'])]
    for m in mats:
        ob.data.materials.append(m)
    idx = {'skin': 0, 'shirt': 1, 'pants': 2}
    neck_z = 0.838 * h
    hem = 0.500 * h
    for poly in ob.data.polygons:
        c = poly.center
        arm = abs(c.x) > 0.095 * h and c.z > 0.35 * h
        if c.z > neck_z:
            m = 'skin'
        elif arm:
            m = 'shirt'
        elif c.z < 0.075 * h:
            m = 'pants'
        elif c.z < hem:
            m = 'pants'
        else:
            m = 'shirt'
        poly.material_index = idx[m]


def build_one(name, p, outdir):
    clear_scene()
    h = float(p['height'])
    body, q = build_skin_chain(p, h)
    paint(body, p, h, q)
    objs = [body]
    for extra in [make_neck(p, h), make_head(p, h), make_hair(p, h), make_face(p, h), make_dress(p, h)]:
        if extra:
            objs.append(extra)
    objs += make_hands(p, h)
    objs += make_collar_belt(p, h)
    objs += make_shoes(p, h)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(outdir, name + '.glb'),
                              export_format='GLB', use_selection=False,
                              export_apply=True, export_yup=True)
    return len(ob.data.polygons)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    outdir = argv[0] if argv else '/tmp/bodies'
    names = argv[1:] or sorted(SPEC)
    os.makedirs(outdir, exist_ok=True)
    made = 0
    for name in names:
        p = SPEC.get(name)
        if not p:
            print('skip (no spec)', name)
            continue
        tris = build_one(name, p, outdir)
        made += 1
        print('BODY %-26s tris=%-4d h=%.2f' % (name, tris, float(p['height'])))
    print('BODIES', made, '->', outdir)


main()
