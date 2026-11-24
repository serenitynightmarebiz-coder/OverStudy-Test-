"""Dress a base character per role: the variation is geometry, not a shirt tint.

Recolouring one mesh nine times produced nine twins, which is not a cast. Each
role here gets real silhouette on top of a different base body: a cardigan,
glasses and hair for the teacher, a backpack for the student, a peaked cap and
hi-vis band for the guard, an apron for the shopkeeper, a long coat for the
parent, a skirt and lanyard for the invigilator, a flat cap and cane for the old
man. Garment panels are offset OUTSIDE the measured body bounds - a panel placed
at the body's nominal depth sits inside the mesh and never renders, which is
what the first pass did.

Usage: blender -b --factory-startup --python tools/dress_cast.py -- <base.glb> <out.glb> <role>
"""
import bpy
import os
import sys
import zlib
import mathutils

args = sys.argv[sys.argv.index('--') + 1:]
base, dst, role = args[0], args[1], args[2]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=base)
body = [o for o in bpy.data.objects if o.type == 'MESH']
if not body:
    print('NOMESH')
    raise SystemExit(1)
for x in bpy.data.objects:
    x.select_set(False)
for o in body:
    o.select_set(True)
bpy.context.view_layer.objects.active = body[0]
if len(body) > 1:
    bpy.ops.object.join()
body_obj = bpy.context.active_object

pts = [body_obj.matrix_world @ mathutils.Vector(c) for c in body_obj.bound_box]
H = max(p.z for p in pts) - min(p.z for p in pts)
W = max(p.x for p in pts) - min(p.x for p in pts)
D = max(p.y for p in pts) - min(p.y for p in pts)
FY = min(p.y for p in pts)          # front of the body (glTF -Z is front here)
BY = max(p.y for p in pts)
print('BASE %s h=%.2f w=%.2f d=%.2f' % (os.path.basename(base), H, W, D))

TILE = {}


def _noise_tile(rgb, size=64):
    """A muted cloth tile: a tight ladder around the colour, no loud banding.

    The prop tiles are painted with a wide ladder on purpose; on a garment that
    reads as candy stripes at gameplay distance, so garment tiles keep +-9%.
    """
    key = tuple(rgb)
    if key in TILE:
        return TILE[key]
    out = bytearray()
    for y in range(size):
        for x in range(size):
            n = (mathutils.noise.noise(mathutils.Vector((x / 6.0, y / 6.0, 0.0))) + 1) * 0.5
            k = 0.91 + 0.18 * n
            out += bytes(max(0, min(255, int(ch * k))) for ch in rgb) + b'\xff'
    TILE[key] = bytes(out)
    return TILE[key]


def _png(raw, size=64):
    stride = size * 4
    rows = b''.join(b'\x00' + raw[r:r + stride] for r in range(0, len(raw), stride))

    def chunk(tag, data):
        return (len(data).to_bytes(4, 'big') + tag + data
                + zlib.crc32(tag + data).to_bytes(4, 'big'))

    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', size.to_bytes(4, 'big') + size.to_bytes(4, 'big')
                    + bytes([8, 6, 0, 0, 0]))
            + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b''))


MATS = {}


def cloth(name, rgb):
    if name in MATS:
        return MATS[name]
    path = '/tmp/_dress_%s.png' % name
    open(path, 'wb').write(_png(_noise_tile(rgb)))
    img = bpy.data.images.load(path)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = img
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    for k, v in (('Roughness', 0.95), ('Metallic', 0.0)):
        if k in bsdf.inputs:
            bsdf.inputs[k].default_value = v
    MATS[name] = m
    return m


def box(centre, size, mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=centre)
    o = bpy.context.active_object
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    return o


def cyl(centre, radius, height, mat, verts=8):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=height,
                                        location=centre)
    o = bpy.context.active_object
    o.data.materials.append(mat)
    return o


# Body landmarks, all as a share of measured height, so every base works.
SH = 0.815 * H            # shoulder
WA = 0.575 * H            # waist
HD = 0.885 * H            # head centre
TOP = H
OUT_F = FY - 0.012        # just in front of the chest
OUT_B = BY + 0.012
TORSO_W = 0.30 * H
HEAD_W = 0.19 * H

dark = cloth('dark', (60, 54, 48))
slate = cloth('slate', (56, 60, 70))
linen = cloth('linen', (146, 142, 128))
wool = cloth('wool', (84, 72, 60))
skin = cloth('skin', (150, 136, 116))
accent = cloth('accent', (188, 112, 44))     # the single hot accent the look allows
parts = []


def shell(z0, z1, mat, pad=0.02):
    """Coat/cardigan: four thin panels around the torso, not one block through it."""
    h = z1 - z0
    zc = (z0 + z1) / 2
    parts.append(box((0, OUT_F, zc), (TORSO_W * 1.10, 0.02, h), mat))
    parts.append(box((0, OUT_B, zc), (TORSO_W * 1.10, 0.02, h), mat))
    parts.append(box((-TORSO_W * 0.55 - pad, 0, zc), (0.02, D * 0.92, h), mat))
    parts.append(box((TORSO_W * 0.55 + pad, 0, zc), (0.02, D * 0.92, h), mat))


if role == 'teacher':
    shell(WA - 0.04 * H, SH + 0.02 * H, wool)
    parts.append(box((0, OUT_F - 0.012, SH - 0.10 * H), (0.10 * H, 0.02, 0.20 * H), linen))
    parts.append(box((0, 0.62 * FY, HD + 0.01 * H), (HEAD_W * 0.86, 0.03, 0.025 * H), dark))
    parts.append(cyl((0, 0.55 * BY, HD + 0.055 * H), 0.048 * H, 0.075 * H, dark))
elif role == 'student':
    parts.append(box((0, OUT_B + 0.05, SH - 0.22 * H), (0.26 * H, 0.10 * H, 0.34 * H), dark))
    for sx in (-1, 1):
        parts.append(box((sx * 0.075 * H, OUT_F - 0.010, SH - 0.14 * H),
                         (0.035 * H, 0.02, 0.26 * H), slate))
    parts.append(box((0, OUT_F - 0.010, WA + 0.02 * H), (0.20 * H, 0.02, 0.10 * H), slate))
elif role == 'kid':
    parts.append(box((0, OUT_B + 0.045, SH - 0.20 * H), (0.28 * H, 0.09 * H, 0.30 * H), accent))
    parts.append(box((0, 0, TOP - 0.035 * H), (0.22 * H, 0.21 * H, 0.07 * H), slate))
    parts.append(box((0, FY * 0.72, TOP - 0.055 * H), (0.19 * H, 0.09 * H, 0.02 * H), slate))
elif role == 'parent':
    shell(WA - 0.10 * H, SH + 0.03 * H, dark)
    parts.append(box((0.13 * H, OUT_B / 2, WA - 0.06 * H), (0.09 * H, 0.06 * H, 0.13 * H), wool))
    parts.append(box((0, 0.55 * BY, HD - 0.05 * H), (0.21 * H, 0.11 * H, 0.30 * H), dark))
elif role == 'guard':
    shell(WA - 0.03 * H, SH + 0.03 * H, slate)
    parts.append(box((0, OUT_F - 0.014, SH - 0.09 * H), (TORSO_W * 1.05, 0.02, 0.05 * H), accent))
    parts.append(box((0, 0, TOP - 0.030 * H), (0.21 * H, 0.22 * H, 0.075 * H), slate))
    parts.append(box((0, FY * 0.78, TOP - 0.055 * H), (0.20 * H, 0.10 * H, 0.022 * H), slate))
elif role == 'invigilator':
    parts.append(cyl((0, 0, WA - 0.03 * H), 0.115 * H, 0.20 * H, linen, verts=10))
    parts.append(box((0, OUT_F - 0.014, WA + 0.10 * H), (0.30 * H, 0.02, 0.26 * H), linen))
    parts.append(box((0, OUT_F - 0.030, SH - 0.20 * H), (0.035 * H, 0.02, 0.22 * H), accent))
    parts.append(box((0.02 * H, OUT_F - 0.070, WA + 0.04 * H), (0.14 * H, 0.02, 0.20 * H), dark))
    parts.append(box((0, 0.55 * BY, HD - 0.02 * H), (0.19 * H, 0.10 * H, 0.13 * H), dark))
elif role == 'shopkeeper':
    parts.append(box((0, OUT_F - 0.014, WA + 0.02 * H), (0.28 * H, 0.02, 0.36 * H), linen))
    parts.append(box((0, OUT_F - 0.014, SH - 0.06 * H), (0.16 * H, 0.02, 0.06 * H), linen))
    for sx in (-1, 1):
        parts.append(box((sx * 0.08 * H, OUT_F - 0.012, SH - 0.02 * H),
                         (0.03 * H, 0.02, 0.12 * H), linen))
elif role == 'old_man':
    parts.append(box((0, 0, TOP - 0.025 * H), (0.21 * H, 0.20 * H, 0.07 * H), dark))
    parts.append(box((0, FY * 0.72, TOP - 0.050 * H), (0.19 * H, 0.09 * H, 0.022 * H), dark))
    parts.append(cyl((0.19 * H + 0.06, FY * 0.55, 0.42 * H), 0.014 * H, 0.84 * H, wool))
    parts.append(box((0, 0, SH + 0.015 * H), (0.24 * H, D * 1.06, 0.07 * H), wool))
elif role == 'crowd':
    pass

if not body_obj.data.materials:
    body_obj.data.materials.append(skin)

if parts:
    for x in bpy.data.objects:
        x.select_set(False)
    for o in parts:
        o.select_set(True)
    body_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()

o = bpy.context.active_object
o.data.calc_loop_triangles()
for p in o.data.polygons:
    p.use_smooth = False
bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB', use_selection=True,
                          export_yup=True, export_apply=True)
print('DRESS %-12s parts=%d tris=%d mats=%d' % (
    role, len(parts), len(o.data.loop_triangles), len(o.data.materials)))


# ---------------------------------------------------------------- landmarks
# Bounding-box depth is NOT the chest: arms and hands sit further forward than
# the torso, so a panel placed at the bbox front floats in mid-air. Measure the
# real torso band, the real head and the real arms instead.
SH = 0.815 * H            # shoulder
WA = 0.575 * H            # waist
HD = 0.885 * H            # head centre
TOP = H

verts = [body_obj.matrix_world @ v.co for v in body_obj.data.vertices]


def band(z0, z1, xlim=None):
    sel = [v for v in verts if z0 <= v.z <= z1 and (xlim is None or abs(v.x) <= xlim)]
    if not sel:
        return None
    return (min(v.x for v in sel), max(v.x for v in sel),
            min(v.y for v in sel), max(v.y for v in sel))


core = band(WA, SH - 0.02 * H, xlim=0.09 * H) or band(WA, SH - 0.02 * H)
headb = band(HD - 0.02 * H, TOP) or core
TORSO_W = core[1] - core[0]
HEAD_W = headb[1] - headb[0]
TORSO_FY, TORSO_BY = core[2], core[3]
HEAD_FY, HEAD_BY = headb[2], headb[3]
HEAD_D = HEAD_BY - HEAD_FY
HCY = (HEAD_FY + HEAD_BY) / 2
OUT_F = TORSO_FY - 0.008      # just in front of the chest, not of the hands
OUT_B = TORSO_BY + 0.008

# Arms: outside the torso half-width, at shoulder height.
_arm = [v for v in verts if SH - 0.10 * H <= v.z <= SH + 0.01 * H
        and abs(v.x) > TORSO_W * 0.56]
if _arm:
    ARM_X = sum(abs(v.x) for v in _arm) / len(_arm)
    ARM_Y = sum(v.y for v in _arm) / len(_arm)
    ARM_R = min(0.055 * H, max(0.018 * H, (max(abs(v.x) for v in _arm) - ARM_X) * 1.6))
else:
    ARM_X, ARM_Y, ARM_R = TORSO_W * 0.62, 0.0, 0.042 * H

# Legs: split the lower band by side so trousers/skirts sit on the real legs.
_leg = [v for v in verts if 0.12 * H <= v.z <= 0.30 * H]
if _leg:
    left = [v.x for v in _leg if v.x < -0.005]
    LEG_X = (abs(sum(left) / len(left)) if left else TORSO_W * 0.22)
else:
    LEG_X = TORSO_W * 0.22
LEG_R = max(0.028 * H, LEG_X * 0.75)

print('LAND torso=%.2f head=%.2f arm=%.2f/%.2f leg=%.2f' % (
    TORSO_W, HEAD_W, ARM_X, ARM_R, LEG_X))

parts = []


def hem(z, thickness, mat, grow=1.04):
    """A band of cloth across the torso - the cheapest readable silhouette line."""
    parts.append(box((0, (OUT_F + OUT_B) / 2, z),
                     (TORSO_W * grow, (OUT_B - OUT_F) + 0.012, thickness), mat))


def shell(z0, z1, mat, gap=0.0, width=1.02):
    """Coat or cardigan: a closed sleeve of panels that meets at the seams.

    Panels must join at the sides. Free-floating side plates read as grey
    rectangles hovering beside the figure instead of cloth.
    """
    h = z1 - z0
    zc = (z0 + z1) / 2
    depth = (OUT_B - OUT_F) + 0.012
    if gap:                       # open at the front, the shirt shows through
        w = TORSO_W * 0.42 * gap
        for sx in (-1, 1):
            parts.append(box((sx * (TORSO_W * 0.5 - w * 0.5), OUT_F, zc),
                             (w, 0.02, h), mat))
    else:
        parts.append(box((0, OUT_F, zc), (TORSO_W * width, 0.02, h), mat))
    parts.append(box((0, OUT_B, zc), (TORSO_W * width, 0.02, h), mat))
    for sx in (-1, 1):
        parts.append(box((sx * (TORSO_W * 0.5 + 0.010), (OUT_F + OUT_B) / 2, zc),
                         (0.02, depth, h), mat))


def sleeves(mat, z0=None, z1=None):
    """Tubes over the arms. Positioned from the measured arm band, so they sit
    on every base body rather than at a guessed offset."""
    z0 = SH if z0 is None else z0
    z1 = WA - 0.02 * H if z1 is None else z1
    zc = (z0 + z1) / 2
    for sx in (-1, 1):
        parts.append(cyl((sx * ARM_X, ARM_Y, zc), ARM_R * 1.18, z0 - z1, mat, verts=7))


def collar(mat, height=0.05):
    parts.append(box((0, (OUT_F + OUT_B) / 2, SH + 0.010 * H),
                     (TORSO_W * 0.46, (OUT_B - OUT_F) * 0.9, height * H), mat))


def hair(style, mat, mat2=None):
    mat2 = mat2 or mat
    cap = (0, HCY + 0.006 * H, HD + 0.042 * H)
    capr = (HEAD_W * 0.56, HEAD_D * 0.56, 0.055 * H)
    if style in ('short', 'fringe', 'wavy', 'bun', 'ponytail', 'bob', 'long', 'braid'):
        parts.append(ellip(cap, capr, mat))
    if style == 'short':
        parts.append(ellip((0, HEAD_BY + 0.010 * H, HD + 0.010 * H),
                           (HEAD_W * 0.48, HEAD_D * 0.30, 0.045 * H), mat))
    elif style == 'fringe':
        parts.append(box((0, HEAD_FY - 0.004 * H, HD + 0.036 * H),
                         (HEAD_W * 0.92, 0.030 * H, 0.040 * H), mat))
    elif style == 'bun':
        parts.append(ellip((0, HEAD_BY + 0.022 * H, HD + 0.052 * H),
                           (0.045 * H, 0.040 * H, 0.040 * H), mat))
    elif style == 'ponytail':
        parts.append(cone((0, HEAD_BY + 0.040 * H, HD - 0.030 * H), 0.036 * H,
                          0.020 * H, 0.16 * H, mat, rot=(0.55, 0, 0)))
    elif style == 'bob':
        for sx in (-1, 1):
            parts.append(box((sx * (HEAD_W * 0.50), HCY + 0.004 * H, HD - 0.010 * H),
                             (0.028 * H, HEAD_D * 0.80, 0.12 * H), mat))
        parts.append(box((0, HEAD_BY + 0.012 * H, HD - 0.026 * H),
                         (HEAD_W * 0.98, 0.030 * H, 0.15 * H), mat))
    elif style == 'long':
        parts.append(box((0, HEAD_BY + 0.014 * H, HD - 0.085 * H),
                         (HEAD_W * 0.94, 0.045 * H, 0.30 * H), mat))
        for sx in (-1, 1):
            parts.append(box((sx * HEAD_W * 0.46, HCY + 0.010 * H, HD - 0.040 * H),
                             (0.034 * H, HEAD_D * 0.72, 0.20 * H), mat))
    elif style == 'braid':
        parts.append(cone((0.030 * H, HEAD_BY + 0.026 * H, HD - 0.10 * H), 0.026 * H,
                          0.012 * H, 0.24 * H, mat, rot=(0.25, 0, 0)))
    elif style == 'shaved':
        parts.append(ellip((0, HCY + 0.004 * H, HD + 0.036 * H),
                           (HEAD_W * 0.52, HEAD_D * 0.52, 0.026 * H), mat))
        for sx in (-1, 1):
            parts.append(box((sx * HEAD_W * 0.50, HCY + 0.006 * H, HD - 0.006 * H),
                             (0.020 * H, HEAD_D * 0.45, 0.075 * H), mat2))


def face(style, skin, dark, hairmat):
    """Per-individual face: brow, nose, eyes, mouth, jaw, ears, facial hair.

    The bases carry modelled faces already; these parts re-shape them so two
    people on the same base body are still recognisably different at 240 lines.
    """
    eye_y = HEAD_FY - 0.002 * H
    nose_len = {'round': 0.030, 'long': 0.040, 'square': 0.026,
                'narrow': 0.032, 'wide': 0.024}.get(style, 0.030)
    jaw = {'round': 0.98, 'long': 0.88, 'square': 1.08,
           'narrow': 0.86, 'wide': 1.12}.get(style, 1.0)
    # brow ridge
    parts.append(box((0, HEAD_FY + 0.004 * H, HD + 0.030 * H),
                     (HEAD_W * 0.74 * jaw, 0.016 * H, 0.016 * H), skin))
    # eyebrows (one dark box each so they read at distance)
    for sx in (-1, 1):
        parts.append(box((sx * HEAD_W * 0.20, eye_y, HD + 0.024 * H),
                         (HEAD_W * 0.24, 0.012 * H, 0.010 * H), dark))
    # eyes
    for sx in (-1, 1):
        parts.append(sphere((sx * HEAD_W * 0.19, eye_y - 0.002 * H, HD + 0.010 * H),
                            0.013 * H, dark))
    # nose
    parts.append(box((0, HEAD_FY - nose_len * 0.30 * H, HD - 0.002 * H),
                     (HEAD_W * 0.16, nose_len * H, 0.032 * H), skin))
    # mouth
    parts.append(box((0, HEAD_FY - 0.001 * H, HD - 0.032 * H),
                     (HEAD_W * 0.34 * jaw, 0.010 * H, 0.008 * H), dark))
    # jaw / chin
    parts.append(box((0, HCY - 0.004 * H, HD - 0.055 * H),
                     (HEAD_W * 0.66 * jaw, HEAD_D * 0.72, 0.030 * H), skin))
    # ears
    for sx in (-1, 1):
        parts.append(ellip((sx * HEAD_W * 0.50, HCY + 0.004 * H, HD + 0.002 * H),
                           (0.010 * H, HEAD_D * 0.16, 0.022 * H), skin))
    if style == 'long':
        parts.append(box((0, HCY, HD - 0.070 * H), (HEAD_W * 0.44, HEAD_D * 0.34,
                                                    0.035 * H), skin))     # long chin
    if style == 'wide':
        for sx in (-1, 1):
            parts.append(box((sx * HEAD_W * 0.40, HEAD_FY + 0.010 * H, HD - 0.012 * H),
                             (0.038 * H, HEAD_D * 0.34, 0.052 * H), skin))   # cheeks
    if 'beard' in look.get('face_extra', ()):
        parts.append(box((0, HEAD_FY + 0.004 * H, HD - 0.060 * H),
                         (HEAD_W * 0.86, HEAD_D * 0.80, 0.085 * H), hairmat))
        parts.append(box((0, HEAD_FY - 0.004 * H, HD - 0.042 * H),
                         (HEAD_W * 0.34, 0.012 * H, 0.014 * H), hairmat))
    if 'stubble' in look.get('face_extra', ()):
        parts.append(box((0, HEAD_FY + 0.008 * H, HD - 0.050 * H),
                         (HEAD_W * 0.80, HEAD_D * 0.55, 0.040 * H), dark))


def hat(style, mat, band_mat=None):
    band_mat = band_mat or mat
    if style == 'flatcap':
        parts.append(ellip((0, HCY + 0.006 * H, HD + 0.050 * H),
                           (HEAD_W * 0.60, HEAD_D * 0.62, 0.030 * H), mat))
        parts.append(box((0, HEAD_FY - 0.020 * H, HD + 0.034 * H),
                         (HEAD_W * 0.56, 0.045 * H, 0.010 * H), mat))
    elif style == 'peakcap':
        parts.append(ellip((0, HCY + 0.004 * H, HD + 0.052 * H),
                           (HEAD_W * 0.56, HEAD_D * 0.58, 0.040 * H), mat))
        parts.append(box((0, HEAD_FY - 0.030 * H, HD + 0.030 * H),
                         (HEAD_W * 0.54, 0.062 * H, 0.012 * H), band_mat))
        parts.append(box((0, HCY, HD + 0.038 * H), (HEAD_W * 0.58, HEAD_D * 0.62,
                                                    0.014 * H), band_mat))
    elif style == 'beanie':
        parts.append(ellip((0, HCY + 0.004 * H, HD + 0.062 * H),
                           (HEAD_W * 0.56, HEAD_D * 0.58, 0.060 * H), mat))
        parts.append(box((0, HCY, HD + 0.036 * H), (HEAD_W * 0.60, HEAD_D * 0.64,
                                                    0.024 * H), band_mat))
    elif style == 'kerchief':
        parts.append(ellip((0, HCY + 0.004 * H, HD + 0.046 * H),
                           (HEAD_W * 0.58, HEAD_D * 0.60, 0.034 * H), mat))
        parts.append(box((0, HEAD_BY + 0.020 * H, HD + 0.008 * H),
                         (0.050 * H, 0.045 * H, 0.045 * H), mat))
        parts.append(cone((0.020 * H, HEAD_BY + 0.040 * H, HD - 0.040 * H), 0.024 * H,
                          0.008 * H, 0.10 * H, mat, rot=(0.30, 0, 0)))


def legs(style, mat, mat2=None):
    mat2 = mat2 or mat
    if style == 'trousers':
        for sx in (-1, 1):
            parts.append(box((sx * LEG_X, 0.0, 0.075 * H),
                             (LEG_R * 2.3, LEG_R * 2.5, 0.09 * H), mat))
            parts.append(box((sx * LEG_X, 0.0, 0.34 * H),
                             (LEG_R * 2.1, LEG_R * 2.2, 0.05 * H), mat2))
    elif style == 'trousers_wide':
        for sx in (-1, 1):
            parts.append(box((sx * LEG_X, 0.0, 0.09 * H),
                             (LEG_R * 3.0, LEG_R * 3.0, 0.12 * H), mat))
    elif style == 'skirt':
        parts.append(cone((0, 0, (WA + 0.16 * H) / 2), TORSO_W * 0.58,
                          TORSO_W * 0.44, WA - 0.16 * H, mat, verts=10))
        hem(WA - 0.010 * H, 0.045 * H, mat, grow=1.10)
    elif style == 'shorts':
        for sx in (-1, 1):
            parts.append(box((sx * LEG_X, 0.0, 0.30 * H),
                             (LEG_R * 2.6, LEG_R * 2.6, 0.10 * H), mat))
    elif style == 'dress':
        parts.append(cone((0, 0, (WA + 0.05 * H) / 2), TORSO_W * 0.60,
                          TORSO_W * 0.50, WA - 0.05 * H, mat, verts=10))


def extra(style, mat, dark):
    if style == 'backpack':
        parts.append(box((0, OUT_B + 0.072, SH - 0.24 * H),
                         (TORSO_W * 0.96, 0.13 * H, 0.38 * H), mat))
        parts.append(box((0, OUT_B + 0.135, SH - 0.20 * H),
                         (TORSO_W * 0.60, 0.022, 0.12 * H), dark))
        for sx in (-1, 1):
            parts.append(box((sx * 0.080 * H, OUT_F - 0.006, SH - 0.16 * H),
                             (0.030 * H, 0.014, 0.27 * H), dark))
    elif style == 'satchel':
        parts.append(box((TORSO_W * 0.62, OUT_F + 0.02, WA - 0.02 * H),
                         (0.14 * H, 0.09 * H, 0.16 * H), mat))
        parts.append(box((0.02 * H, OUT_F - 0.008, SH - 0.10 * H),
                         (0.024 * H, 0.012, 0.34 * H), dark))
    elif style == 'handbag':
        parts.append(box((TORSO_W * 0.66, (OUT_F + OUT_B) / 2, WA - 0.10 * H),
                         (0.095 * H, 0.06 * H, 0.13 * H), mat))
        parts.append(box((TORSO_W * 0.52, OUT_F + 0.02, WA + 0.02 * H),
                         (0.014, 0.014, 0.12 * H), mat))
    elif style == 'apron':
        parts.append(box((0, OUT_F - 0.012, WA + 0.06 * H),
                         (TORSO_W * 0.92, 0.022, 0.40 * H), mat))
        for sx in (-1, 1):
            parts.append(box((sx * TORSO_W * 0.24, OUT_F - 0.010, SH - 0.02 * H),
                             (0.030 * H, 0.018, 0.13 * H), mat))
    elif style == 'lanyard':
        for sx in (-1, 1):
            parts.append(box((sx * TORSO_W * 0.16, OUT_F - 0.010, SH - 0.14 * H),
                             (0.012, 0.012, 0.26 * H), dark))
        parts.append(box((0, OUT_F - 0.014, WA + 0.10 * H),
                         (0.055 * H, 0.016, 0.075 * H), mat))
    elif style == 'scarf':
        parts.append(box((0, (OUT_F + OUT_B) / 2, SH + 0.004 * H),
                         (TORSO_W * 0.92, (OUT_B - OUT_F) * 1.10, 0.055 * H), mat))
        parts.append(box((TORSO_W * 0.20, OUT_F - 0.006, SH - 0.13 * H),
                         (0.075 * H, 0.020, 0.20 * H), mat))
    elif style == 'cane':
        parts.append(cyl((TORSO_W * 0.62 + 0.075, (OUT_F + OUT_B) / 2, 0.42 * H),
                         0.014 * H, 0.84 * H, mat, verts=6))
        parts.append(box((TORSO_W * 0.62 + 0.075, (OUT_F + OUT_B) / 2,
                          SH - 0.05 * H), (0.026 * H, 0.026 * H, 0.026 * H), dark))
    elif style == 'hivis':
        parts.append(box((0, OUT_F - 0.010, SH - 0.10 * H),
                         (TORSO_W * 0.98, 0.016, 0.045 * H), mat))
        for sx in (-1, 1):
            parts.append(box((sx * TORSO_W * 0.50, (OUT_F + OUT_B) / 2,
                              SH - 0.10 * H),
                             (0.016, (OUT_B - OUT_F) + 0.02, 0.045 * H), mat))
    elif style == 'clipboard':
        parts.append(box((TORSO_W * 0.34, OUT_F - 0.030, WA + 0.06 * H),
                         (TORSO_W * 0.46, 0.018, 0.20 * H), mat))
        parts.append(box((TORSO_W * 0.34, OUT_F - 0.042, WA + 0.11 * H),
                         (TORSO_W * 0.30, 0.010, 0.10 * H), dark))
    elif style == 'hood_down':
        parts.append(box((0, OUT_B + 0.040, SH + 0.010 * H),
                         (TORSO_W * 0.70, 0.070 * H, 0.075 * H), mat))


def tops(style, mat, dark):
    """The garment over the torso. Style is per individual, not per role."""
    if style == 'tee':
        for sx in (-1, 1):
            parts.append(cyl((sx * ARM_X, ARM_Y, SH - 0.055 * H), ARM_R * 1.30,
                             0.110 * H, mat, verts=7))
        hem(WA + 0.020 * H, 0.030 * H, mat)
        collar(mat, 0.030)
    elif style in ('longsleeve', 'shirt', 'sweater'):
        sleeves(mat)
        hem(WA + 0.010 * H, 0.035 * H, mat, grow=1.06)
        collar(mat, 0.045 if style != 'sweater' else 0.060)
        if style == 'shirt':
            parts.append(box((0, OUT_F - 0.008, (SH + WA) / 2),
                             (0.016, 0.014, SH - WA - 0.03 * H), dark))
    elif style == 'hoodie':
        sleeves(mat)
        hem(WA + 0.015 * H, 0.045 * H, mat, grow=1.08)
        extra('hood_down', mat, dark)
        parts.append(box((0, OUT_F - 0.010, WA + 0.11 * H),
                         (TORSO_W * 0.55, 0.022, 0.13 * H), dark))
        for sx in (-1, 1):
            parts.append(box((sx * TORSO_W * 0.10, OUT_F - 0.014, SH - 0.07 * H),
                             (0.010, 0.010, 0.10 * H), dark))
    elif style == 'cardigan':
        shell(WA - 0.10 * H, SH + 0.02 * H, mat, gap=1.0)
        parts.append(box((0, 0, WA - 0.055 * H),
                         (TORSO_W * 1.06, (OUT_B - OUT_F), 0.07 * H), mat))
        parts.append(box((0, 0, 0.42 * H), (TORSO_W * 1.10, (OUT_B - OUT_F) * 1.15,
                                            0.30 * H), mat))
        sleeves(mat)
    elif style == 'jacket':
        shell(WA - 0.02 * H, SH + 0.03 * H, mat)
        sleeves(mat)
        collar(dark, 0.050)
        parts.append(box((0, OUT_F - 0.010, (SH + WA) / 2),
                         (0.012, 0.014, SH - WA), dark))
    elif style == 'vest':
        shell(WA - 0.02 * H, SH + 0.02 * H, mat, gap=0.55)
        parts.append(box((0,, 0, 0), (0, 0, 0), mat)) if False else None
        hem(SH - 0.02 * H, 0.030 * H, dark)
    elif style == 'coat':
        shell(WA - 0.16 * H, SH + 0.03 * H, mat)
        sleeves(mat)
        for sx in (-1, 1):
            parts.append(box((sx * TORSO_W * 0.20, OUT_F - 0.008, SH - 0.02 * H),
                             (TORSO_W * 0.34, 0.026, 0.20 * H), dark))
        hem(WA + 0.01 * H, 0.045 * H, dark, grow=1.10)
    elif style == 'apron_top':
        parts.append(box((0, OUT_F - 0.012, WA + 0.06 * H),
                         (TORSO_W * 0.92, 0.022, 0.40 * H), mat))
    elif style == 'dress_top':
        shell(WA - 0.02 * H, SH + 0.02 * H, mat)
        collar(dark, 0.035)


# ---------------------------------------------------------------- the look
def rgb(key, fallback):
    v = look.get(key)
    return tuple(int(c) for c in v) if v else fallback


skin = flat('skin%d' % role, rgb('c_skin', (152, 136, 116)))
dark = flat('dark%d' % role, rgb('c_dark', (44, 42, 40)))
hairmat = flat('hair%d' % role, rgb('c_hair', (62, 54, 48)))
top_mat = cloth('top', rgb('c_top', (74, 78, 88)))
leg_mat = cloth('leg', rgb('c_leg', (52, 50, 54)))
acc_mat = cloth('acc', rgb('c_acc', (128, 82, 48)))

tops(look.get('top') or '', top_mat, dark)
if look.get('legs'):
    legs(look['legs'], leg_mat, top_mat)
hair(look.get('hair') or '', hairmat, dark)
face(look.get('face') or 'round', skin, dark, hairmat)
if look.get('hat'):
    hat(look['hat'], acc_mat, dark)
if look.get('extra'):
    extra(look['extra'], acc_mat, dark)

if not body_obj.data.materials:
    body_obj.data.materials.append(skin)

if parts:
    for x in bpy.data.objects:
        x.select_set(False)
    for o in parts:
        o.select_set(True)
    body_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()

o = bpy.context.active_object
o.data.calc_loop_triangles()
for p in o.data.polygons:
    p.use_smooth = False
bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB', use_selection=True,
                          export_yup=True, export_apply=True)
print('DRESS %-14s parts=%d tris=%d mats=%d' % (
    look.get('name', role), len(parts), len(o.data.loop_triangles),
    len(o.data.materials)))
