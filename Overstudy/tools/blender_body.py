"""Author the cast as real humanoid bodies in Blender, from the same spec as
tools/gen_models.mjs.

    blender -b --python tools/blender_body.py -- <outdir> [names...]

Why this exists: the procedural C++/JS cast was an axis-aligned box kit. Every
body was the same torso prism with recoloured slabs, which is what made 70 people
read as one person in 70 shirts. Blender's Skin modifier turns a joint graph into
a single continuous surface, so shoulders slope, waists pinch, jaws taper and
limbs round off - a PS1 body rather than a Roblox one - while still costing only
a few hundred triangles because every ring is 8 sided and the result is
decimated.

The output is an UNRIGGED glb; tools/rig_cast.py then adds the 19-bone armature
and the Walk/Sit/HeadDown/Cry/Fall clips the game asks for by name.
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


# ---------------------------------------------------------------- proportions
def props(p, h):
    """Every number here is in metres and derived from the figure's height, so a
    1.18 m child and a 1.80 m athlete share one code path."""
    sex = p.get('sex') == 'f'
    bulk = p.get('build', 1.0)
    sw = p.get('shoulders', 1.0) * (0.88 if sex else 1.0)
    ww = p.get('waist', 1.0) * (0.86 if sex else 1.0)
    hw = p.get('hips', 1.0) * (1.12 if sex else 1.0)
    lw = p.get('limbs', 1.0) * (0.90 if sex else 1.0)
    hd = p.get('heads', 1.0)
    tl = p.get('torso', 1.0)
    return dict(sex=sex, bulk=bulk, sw=sw, ww=ww, hw=hw, lw=lw, hd=hd, tl=tl,
                stoop=bool(p.get('stoop')))


def joints(p, h):
    """Joint positions and skin radii. z is height from the floor, y is depth
    (Blender -Y is the model's front, which exports to +Z in glTF)."""
    q = props(p, h)
    s = 1.0 if not q['stoop'] else 0.985
    lean = -0.045 * h if q['stoop'] else 0.0        # shoulders forward
    shoulder_z = 0.800 * h * q['tl'] * s
    hip_z = 0.500 * h
    chest_z = 0.715 * h * q['tl'] * s
    waist_z = 0.605 * h * q['tl'] * s
    neck_z = shoulder_z + 0.055 * h
    head_z = neck_z + 0.030 * h
    crown_z = 1.0 * h
    J = []
    # spine chain: 0 hips, 1 waist, 2 chest, 3 shoulders, 4 neck, 5 headbase, 6 crown
    J.append(((0, 0, hip_z), (0.108 * h * q['hw'] * q['bulk'], 0.082 * h * q['bulk'])))
    J.append(((0, 0, waist_z), (0.092 * h * q['ww'] * q['bulk'], 0.072 * h * q['bulk'])))
    J.append(((0, lean * 0.4, chest_z), (0.120 * h * q['sw'] * q['bulk'], 0.082 * h * q['bulk'])))
    J.append(((0, lean, shoulder_z), (0.140 * h * q['sw'] * q['bulk'], 0.080 * h * q['bulk'])))
    J.append(((0, lean * 1.1, neck_z), (0.040 * h, 0.038 * h)))
    J.append(((0, lean * 1.2, head_z), (0.062 * h * q['hd'], 0.066 * h * q['hd'])))
    J.append(((0, lean * 1.2, crown_z), (0.058 * h * q['hd'], 0.062 * h * q['hd'])))
    edges = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6)]
    # arms
    for side, sx in (('L', -1), ('R', 1)):
        ax = 0.115 * h * q['sw']
        J.append(((sx * ax, lean, shoulder_z - 0.008 * h),
                  (0.048 * h * q['lw'] * q['bulk'], 0.048 * h * q['lw'] * q['bulk'])))
        J.append(((sx * (ax + 0.030 * h), lean * 0.7, 0.632 * h),
                  (0.034 * h * q['lw'] * q['bulk'], 0.034 * h * q['lw'] * q['bulk'])))
        J.append(((sx * (ax + 0.045 * h), lean * 0.4, 0.470 * h),
                  (0.026 * h * q['lw'], 0.024 * h * q['lw'])))
        J.append(((sx * (ax + 0.052 * h), lean * 0.3, 0.398 * h),
                  (0.028 * h * q['lw'], 0.020 * h * q['lw'])))
        edges += [(3, len(J) - 4), (len(J) - 4, len(J) - 3),
                  (len(J) - 3, len(J) - 2), (len(J) - 2, len(J) - 1)]
    # legs
    for side, sx in (('L', -1), ('R', 1)):
        lx = 0.055 * h * q['hw']
        J.append(((sx * lx, 0, hip_z - 0.012 * h),
                  (0.060 * h * q['lw'] * q['bulk'], 0.062 * h * q['lw'] * q['bulk'])))
        J.append(((sx * (lx + 0.004 * h), 0, 0.270 * h),
                  (0.042 * h * q['lw'] * q['bulk'], 0.042 * h * q['lw'] * q['bulk'])))
        J.append(((sx * (lx + 0.004 * h), 0, 0.058 * h),
                  (0.032 * h * q['lw'], 0.030 * h * q['lw'])))
        J.append(((sx * (lx + 0.004 * h), -0.030 * h, 0.020 * h),
                  (0.030 * h * q['lw'], 0.030 * h * q['lw'])))
        edges += [(0, len(J) - 4), (len(J) - 4, len(J) - 3),
                  (len(J) - 3, len(J) - 2), (len(J) - 2, len(J) - 1)]
    return [j[0] for j in J], [j[1] for j in J], edges, q


def make_body(p, h):
    co, rad, edges, q = joints(p, h)
    me = bpy.data.meshes.new('body')
    me.from_pydata([Vector(c) for c in co], edges, [])
    me.update()
    ob = bpy.data.objects.new('body', me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)

    sk = ob.modifiers.new('skin', 'SKIN')
    sk.use_smooth_shade = False
    sv = me.skin_vertices[0].data
    for i, r in enumerate(rad):
        sv[i].radius = (r[0], r[1])
    # the pelvis is the root; mark it so the skin does not branch wildly
    sv[0].use_root = True

    sub = ob.modifiers.new('sub', 'SUBSURF')
    sub.levels = 1
    sub.render_levels = 1
    bpy.ops.object.modifier_apply(modifier='skin')
    bpy.ops.object.modifier_apply(modifier='sub')

    # Collapse to a PS1 budget. 70 figures at 3k tris each is 210k tris of
    # background crowd the renderer does not need.
    target = 620 + int(120 * (h - 1.5))
    tris = len(ob.data.polygons) * 2
    if tris > target:
        dec = ob.modifiers.new('dec', 'DECIMATE')
        dec.ratio = max(0.08, target / float(tris))
        bpy.ops.object.modifier_apply(modifier='dec')
    tri = ob.modifiers.new('tri', 'TRIANGULATE')
    bpy.ops.object.modifier_apply(modifier='tri')
    for poly in ob.data.polygons:
        poly.use_smooth = False
    return ob, q


# ------------------------------------------------------------------ materials
def paint(ob, p, h, q):
    """Assign materials by body region. Nearest-segment is what the rig does too,
    so clothes land on the same bones the pose code moves."""
    skin = make_mat('skin', p['skin'])
    shirt = make_mat('shirt', p['shirt'])
    pants = make_mat('pants', p['pants'])
    shoes = make_mat('shoes', shade(p['pants'], 0.55))
    hair = make_mat('hair', p.get('hair') or p['shirt'])
    face = make_mat('face', (38, 32, 30))
    for m in (skin, shirt, pants, shoes, hair, face):
        ob.data.materials.append(m)
    idx = {m.name: i for i, m in enumerate(ob.data.materials)}
    is_dress = bool(p.get('dress'))
    skirt = make_mat('skirt', shade(p['pants'], 0.80)) if is_dress else None
    if skirt:
        ob.data.materials.append(skirt)
        idx['skirt'] = len(ob.data.materials) - 1

    shoulder_z = 0.800 * h * q['tl']
    hip_z = 0.500 * h
    for poly in ob.data.polygons:
        c = poly.center
        r = math.hypot(c.x, c.y)
        arm = abs(c.x) > 0.085 * h and c.z > 0.36 * h
        z = c.z / h
        if z > 0.862 and not arm:
            m = 'skin'
            # eye band: two dark patches either side of the nose, on the front
            if (0.895 < z < 0.925 and 0.008 * h < abs(c.x) < 0.040 * h
                    and c.y < -0.010 * h):
                m = 'face'
        elif arm:
            m = 'skin' if z < 0.545 else 'shirt'
        elif z < 0.075:
            m = 'shoes'
        elif z < 0.560:
            m = 'skirt' if (is_dress and z > 0.300) else 'pants'
        else:
            m = 'shirt'
        poly.material_index = idx[m]
    return idx


def add_hair(ob, p, h):
    """Hair is a shell lifted off the skull (the head faces scaled out 3.5%), not
    a cap balanced on top, so the silhouette follows the head instead of sitting
    on it like a hat."""
    verts, faces = [], []
    centre = Vector((0, 0, 0.918 * h))
    for poly in ob.data.polygons:
        c = poly.center
        if not (c.z > 0.884 * h and abs(c.x) < 0.080 * h):
            continue
        base = len(verts)
        for vi in poly.vertices:
            v = ob.data.vertices[vi].co.copy()
            verts.append(centre + (v - centre) * 1.035)
        faces.append(list(range(base, base + len(poly.vertices))))
    style = p.get('hairStyle', 'short')
    if style == 'bald' or not faces:
        return None

    def slab(w, d, z0, z1, y):
        n = len(verts)
        for zz, ww in ((z0, w * 0.55), (z1, w)):
            for dx, dy in ((-ww, -d), (ww, -d), (ww, d), (-ww, d)):
                verts.append(Vector((dx, y + dy, zz)))
        faces.extend([(n, n + 1, n + 2, n + 3), (n + 4, n + 5, n + 6, n + 7),
                      (n, n + 1, n + 5, n + 4), (n + 1, n + 2, n + 6, n + 5),
                      (n + 2, n + 3, n + 7, n + 6), (n + 3, n, n + 4, n + 7)])

    if style == 'long':
        slab(0.062 * h, 0.022 * h, 0.520 * h, 0.930 * h, 0.062 * h)
    elif style == 'bob':
        slab(0.066 * h, 0.030 * h, 0.640 * h, 0.930 * h, 0.058 * h)
    elif style == 'ponytail':
        slab(0.026 * h, 0.020 * h, 0.770 * h, 0.930 * h, 0.082 * h)
    elif style == 'bun':
        slab(0.036 * h, 0.036 * h, 0.940 * h, 0.995 * h, 0.058 * h)

    me = bpy.data.meshes.new('hair')
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(make_mat('hair', p.get('hair') or p['shirt']))
    for poly in me.polygons:
        poly.use_smooth = False
    hb = bpy.data.objects.new('hair', me)
    bpy.context.collection.objects.link(hb)
    return hb


def add_face(p, h):
    """Eyes and brow as flat plates on the head's front. Material-painting a band
    was not enough: after decimation only two polygons landed in it, so the face
    vanished. Plates cost 4 triangles each and always land where they are put."""
    if not p.get('face', True):
        return None
    hd = p.get('heads', 1.0)
    y = -0.070 * h * hd
    z = 0.905 * h
    x = 0.024 * h * hd
    w, hh = 0.020 * h, 0.014 * h
    verts, faces = [], []
    for sx in (-1, 1):
        n = len(verts)
        verts += [Vector((sx * x - w, y, z - hh)), Vector((sx * x + w, y, z - hh)),
                  Vector((sx * x + w, y, z + hh)), Vector((sx * x - w, y, z + hh))]
        faces.append((n, n + 1, n + 2, n + 3))
        n = len(verts)
        verts += [Vector((sx * x - w * 1.3, y, z + hh * 1.7)),
                  Vector((sx * x + w * 1.3, y, z + hh * 1.7)),
                  Vector((sx * x + w * 1.3, y, z + hh * 2.3)),
                  Vector((sx * x - w * 1.3, y, z + hh * 2.3))]
        faces.append((n, n + 1, n + 2, n + 3))
    me = bpy.data.meshes.new('face')
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(make_mat('face', (38, 32, 30)))
    f = bpy.data.objects.new('face', me)
    bpy.context.collection.objects.link(f)
    return f


def add_dress(p, h):
    if not p.get('dress'):
        return None
    n = 14
    z0, z1 = 0.505 * h, 0.300 * h
    r0, r1 = 0.100 * h, 0.152 * h
    verts, faces = [], []
    for zz, rr in ((z0, r0), (z1, r1)):
        for i in range(n):
            a = 2 * math.pi * i / n
            verts.append((math.cos(a) * rr, math.sin(a) * rr * 0.78, zz))
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    me = bpy.data.meshes.new('dress')
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(make_mat('skirt', shade(p['pants'], 0.80)))
    for poly in me.polygons:
        poly.use_smooth = False
    d = bpy.data.objects.new('dress', me)
    bpy.context.collection.objects.link(d)
    return d


def build_one(name, p, outdir):
    clear_scene()
    h = float(p['height'])
    body, q = make_body(p, h)
    paint(body, p, h, q)
    objs = [body]
    for extra in (add_hair(body, p, h), add_dress(p, h), add_face(p, h)):
        if extra:
            objs.append(extra)
    # join everything into one mesh so the rigger sees a single skin
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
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
