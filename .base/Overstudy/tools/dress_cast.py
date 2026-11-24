"""Dress ONE cast individual: garments, hair, face and build, in Blender.

This is not a "role template". build_cast.py passes a JSON look per person --
base body, height, width, shirt hue, top, sleeves, legs, hair, face, hat and
extras -- and the parts below compose that look over landmarks measured from
the imported body. Two students therefore differ in body mesh, build, height,
hair, face shape and outfit, not just in shirt colour.

Usage: blender -b --factory-startup --python tools/dress_cast.py -- \
           <base.glb> <out.glb> <look.json>
"""
import bpy
import json
import math
import os
import sys
import zlib

import mathutils

args = sys.argv[sys.argv.index('--') + 1:]
base, dst, look = args[0], args[1], json.loads(args[2])
role = look.get('role', 'crowd')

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
print('BASE %s h=%.2f w=%.2f d=%.2f' % (os.path.basename(base), H, W, D))

# ---- body build ------------------------------------------------------------
# One base mesh drives every individual, so the silhouette has to change too:
# scale the torso band in x/y by a per-person factor, easing from the waist to
# the shoulders so the hips do not step. Legs take the square root of it.
BUILD = {'lean': (0.945, 0.965), 'slim': (0.965, 0.980), 'normal': (1.0, 1.0),
         'broad': (1.06, 1.035), 'stocky': (1.11, 1.05), 'soft': (1.035, 1.075),
         'tall': (0.985, 0.99), 'small': (0.96, 0.97)}
_b = BUILD.get(look.get('build') or 'normal', (1.0, 1.0))
if _b != (1.0, 1.0):
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    fx, fy = _b
    fl = math.sqrt(fx)
    zs = [v.co.z for v in body_obj.data.vertices]
    z0b, Hb = min(zs), max(zs) - min(zs)
    hx = look.get('head_w') or 1.0
    hd = look.get('head_d') or 1.0
    for v in body_obj.data.vertices:
        t = (v.co.z - (z0b + 0.28 * Hb)) / (0.34 * Hb)
        k = 0.0 if t <= 0.0 else (1.0 if t >= 1.0 else t * t * (3.0 - 2.0 * t))
        sx = fl + (fx - fl) * k
        sy = fl + (fy - fl) * k
        # head: a smooth band above the shoulders, so skull shape differs per person
        th = (v.co.z - (z0b + 0.855 * Hb)) / (0.06 * Hb)
        kh = 0.0 if th <= 0.0 else (1.0 if th >= 1.0 else th * th * (3.0 - 2.0 * th))
        v.co.x *= sx * (1.0 + (hx - 1.0) * kh)
        v.co.y *= sy * (1.0 + (hd - 1.0) * kh)
    print('BUILD %s x%.2f y%.2f' % (look.get('build'), fx, fy))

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


def _material(name, rgb, tiled=True):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    if tiled:
        path = '/tmp/_dress_%s.png' % name
        open(path, 'wb').write(_png(_noise_tile(rgb)))
        img = bpy.data.images.load(path)
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = img
        nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    else:
        bsdf.inputs['Base Color'].default_value = (rgb[0] / 255.0, rgb[1] / 255.0,
                                                   rgb[2] / 255.0, 1.0)
    for k, v in (('Roughness', 0.95), ('Metallic', 0.0)):
        if k in bsdf.inputs:
            bsdf.inputs[k].default_value = v
    MATS[name] = m
    return m


def cloth(name, rgb):
    return _material('c_' + name, rgb, True)


def flat(name, rgb):
    return _material('f_' + name, rgb, False)


def box(centre, size, mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=centre)
    o = bpy.context.active_object
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    return o


def sphere(centre, radius, mat):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius, location=centre)
    o = bpy.context.active_object
    o.data.materials.append(mat)
    return o


def ellip(centre, radii, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=centre)
    o = bpy.context.active_object
    o.scale = radii
    o.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(mat)
    return o


def cyl(centre, radius, height, mat, verts=8, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=height,
                                        location=centre)
    o = bpy.context.active_object
    o.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    o.data.materials.append(mat)
    return o


def cone(centre, r1, r2, height, mat, verts=10, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2,
                                    depth=height, location=centre)
    o = bpy.context.active_object
    o.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    o.data.materials.append(mat)
    return o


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
# The face PLANE, not the nose tip: HEAD_FY is the frontmost vertex of the whole
# head, which is the tip of the nose ~4 cm proud of the cheeks. Every hair part
# measured against HEAD_FY therefore sat in front of the actual face and lapped
# over an eye (confirmed by painting all added geometry red - the patch turned
# red). This is the cheek surface at eye height, used as a clip plane.
_cheek = [v.y for v in verts
          if 0.15 * HEAD_W <= abs(v.x) <= 0.45 * HEAD_W
          and HD - 0.03 * H <= v.z <= HD + 0.05 * H]
FACE_Y = min(_cheek) if _cheek else HEAD_FY + 0.03 * H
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
    # The cap sits ON THE CROWN. Its front-bottom surface was still sweeping
    # down over the brow - a grey ellipsoid on a tan face reads as a plate - so
    # the hairline is now pinned above HD + 0.045H, which is 3.5 cm clear of the
    # eyes at HD + 0.010H.
    # HEAD_D is a band measurement and on this base it over-reports (0.225 m on
    # a 1.67 m figure), so "radius = 0.48 * HEAD_D" put the cap's front surface
    # exactly on the face plane: coplanar hair and skin z-fought into pale
    # patches across the eyes. The cap depth is now clamped so its front stays
    # 1.8 cm behind the face plane.
    # ...and it is narrower than the skull, because hair that reaches the
    # head's full width laps over the temples and covers the painted face.
    _cy = HCY + 0.010 * H
    _ry = min(HEAD_D * 0.46, max(0.030 * H, (HCY - 0.030 * H) - HEAD_FY))
    cap = (0, _cy, HD + 0.098 * H)
    capr = (HEAD_W * 0.42, _ry, 0.043 * H)
    if style in ('short', 'fringe', 'wavy', 'bun', 'ponytail', 'bob', 'long', 'braid',
                 'curls', 'pigtails', 'sidepart', 'topknot'):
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
            parts.append(box((sx * (HEAD_W * 0.44), HEAD_BY - 0.030 * H, HD - 0.010 * H),
                             (0.028 * H, HEAD_D * 0.52, 0.12 * H), mat))
        parts.append(box((0, HEAD_BY + 0.012 * H, HD - 0.026 * H),
                         (HEAD_W * 0.98, 0.030 * H, 0.15 * H), mat))
    elif style == 'long':
        parts.append(box((0, HEAD_BY + 0.014 * H, HD - 0.085 * H),
                         (HEAD_W * 0.94, 0.045 * H, 0.30 * H), mat))
        for sx in (-1, 1):
            # side locks run down BESIDE the cheeks, not across them: the boxes
            # used to reach the front of the face and covered a third of it
            parts.append(box((sx * HEAD_W * 0.42, HEAD_BY - 0.020 * H, HD - 0.040 * H),
                             (0.030 * H, HEAD_D * 0.44, 0.20 * H), mat))
    elif style == 'braid':
        parts.append(cone((0.030 * H, HEAD_BY + 0.026 * H, HD - 0.10 * H), 0.026 * H,
                          0.012 * H, 0.24 * H, mat, rot=(0.25, 0, 0)))
    elif style == 'curls':
        for (dx, dy, dz, r) in ((-0.028, -0.010, 0.052, 0.036), (0.030, -0.006, 0.050, 0.034),
                                (0.0, 0.020, 0.064, 0.040), (-0.020, 0.030, 0.030, 0.030),
                                (0.026, 0.030, 0.028, 0.030)):
            parts.append(ellip((dx * H, HCY + dy * H, HD + dz * H),
                               (r * H, r * H * 0.85, r * H * 0.85), mat))
    elif style == 'pigtails':
        # Pigtails hang beside and slightly BEHIND the head. Vanishing them
        # toward the front (HCY - 0.01H) dropped a cone across the face.
        for sx in (-1, 1):
            parts.append(cone((sx * HEAD_W * 0.56, HCY + 0.022 * H, HD - 0.030 * H),
                              0.030 * H, 0.016 * H, 0.16 * H, mat,
                              rot=(-0.16, 0, sx * 0.42)))
    elif style == 'sidepart':
        parts.append(ellip((-0.010 * H, HCY + 0.008 * H, HD + 0.052 * H),
                           (HEAD_W * 0.58, HEAD_D * 0.52, 0.046 * H), mat))
        # The fringe swept down to z = HD + 0.030H and reached 0.021H forward of
        # the face, so on a grey-haired head it read as a plate across the eyes
        # (contact sheet row 1 col 5). It is now a thin sweep at the hairline.
        # No separate fringe sweep: it poked out of the crown as a pale
        # rectangle. The cap plus the base's painted hairline is enough, and
        # the clip plane in the look builder keeps it off the face.
    elif style == 'topknot':
        parts.append(ellip((0, HEAD_BY + 0.010 * H, HD + 0.070 * H),
                           (0.036 * H, 0.034 * H, 0.030 * H), mat))
    elif style == 'shaved':
        parts.append(ellip((0, HCY + 0.004 * H, HD + 0.036 * H),
                           (HEAD_W * 0.52, HEAD_D * 0.52, 0.026 * H), mat))
        for sx in (-1, 1):
            parts.append(box((sx * HEAD_W * 0.50, HCY + 0.006 * H, HD - 0.006 * H),
                             (0.020 * H, HEAD_D * 0.45, 0.075 * H), mat2))


def face(style, skin, dark, hairmat):
    """Facial hair only: the base head is left alone.

    Two passes of "add features" both failed for the same reason. The base
    carries its eyes, brows, nose and mouth as PAINTED texels, and its painted
    skin is dark and mottled (atlas mean luminance 0.27). Any added skin-coloured
    box - a jaw, a chin, a cheek, an ear - therefore arrived as a bright plate
    against a dark painted face: the "mask" the user saw. Removing the eye and
    mouth geometry was not enough; the chin box was the pale shape on the last
    check. Head SHAPE variety now comes from the per-person HEAD scale applied to
    the base mesh in build_cast.py, which cannot mismatch the atlas.
    """
    base_skin = rgb('c_skin', (152, 136, 116))
    base_hair = rgb('c_hair', (62, 54, 48))

    def scal(c, k):
        return tuple(max(0, min(255, int(v * k))) for v in c)

    if 'beard' in look.get('face_extra', ()):
        parts.append(box((0, HEAD_FY + 0.008 * H, HD - 0.060 * H),
                         (HEAD_W * 0.74, HEAD_D * 0.46, 0.072 * H), hairmat))
        parts.append(box((0, HEAD_FY - 0.002 * H, HD - 0.038 * H),
                         (HEAD_W * 0.22, 0.010 * H, 0.011 * H), hairmat))
    if 'stubble' in look.get('face_extra', ()):
        parts.append(box((0, HEAD_FY + 0.006 * H, HD - 0.048 * H),
                         (HEAD_W * 0.62, HEAD_D * 0.30, 0.032 * H),
                         flat('stubble_%s' % role, scal(base_skin, 0.42))))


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
            # trouser knee crease, in trouser cloth: this band used to take the
            # shirt material, which painted two pale patches on the knees
            parts.append(box((sx * LEG_X, 0.0, 0.34 * H),
                             (LEG_R * 2.1, LEG_R * 2.2, 0.05 * H), mat))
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


def shins(leg_mat, shoe_mat):
    """Cover the ankles in cloth and the feet in a shoe.

    Two reasons: a shoe is a readable silhouette at gameplay distance, and the
    base atlases disagree about what colour an ankle is (one has lime-green
    lower legs), which arrives in a dark room as neon feet.
    """
    for sx in (-1, 1):
        parts.append(box((sx * LEG_X, 0.0, 0.185 * H),
                         (LEG_R * 1.60, LEG_R * 1.75, 0.27 * H), leg_mat))
        parts.append(box((sx * LEG_X, -0.010 * H, 0.034 * H),
                         (LEG_R * 1.85, LEG_R * 2.70, 0.068 * H), shoe_mat))


def extra(style, mat, dark):
    if style == 'backpack':
        parts.append(box((0, OUT_B + 0.072, SH - 0.24 * H),
                         (TORSO_W * 0.96, 0.13 * H, 0.38 * H), mat))
        parts.append(box((0, OUT_B + 0.135, SH - 0.20 * H),
                         (TORSO_W * 0.60, 0.022, 0.12 * H), dark))
        for sx in (-1, 1):
            parts.append(box((sx * 0.075 * H, OUT_F - 0.002, SH - 0.15 * H),
                             (0.034 * H, 0.010, 0.26 * H), dark))
    elif style == 'satchel':
        # A bag hangs ALONG the body, not across it: wider in depth than in
        # width, sitting at the hip line. A wide, shallow box at the same spot
        # reads as a stiff triangular flap sticking out sideways.
        parts.append(box((TORSO_W * 0.60, (OUT_F + OUT_B) / 2 - 0.010,
                          WA - 0.07 * H),
                         (0.055 * H, 0.130 * H, 0.130 * H), mat))
        parts.append(box((TORSO_W * 0.56, OUT_F - 0.002, SH - 0.14 * H),
                         (0.018 * H, 0.012, 0.30 * H), dark))
    elif style == 'handbag':
        parts.append(box((TORSO_W * 0.62, (OUT_F + OUT_B) / 2 - 0.010,
                          WA - 0.12 * H),
                         (0.050 * H, 0.110 * H, 0.120 * H), mat))
        parts.append(box((TORSO_W * 0.56, OUT_F + 0.010, WA + 0.01 * H),
                         (0.014, 0.014, 0.11 * H), mat))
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
        # a cane needs a hand around it to read; without one it is a post
        # floating beside the legs, so the coat and cap carry the old man.
        pass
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
    """The garment over the torso.

    Shell-style garments (open coats, cardigans, vests) are drawn as flat panels
    offset from the body. On the shipped male base - whose own atlas already
    paints a shirt - those panels float in front of the chest and read as slabs.
    Every cut therefore hugs the body: a hem at the waist, a collar at the neck,
    and at most a narrow placket. Silhouette variety comes from body build, hair
    and the extras, not from free-floating cloth.
    """
    style = {'coat': 'longsleeve', 'cardigan': 'longsleeve', 'jacket': 'longsleeve',
             'vest': 'tee', 'dress_top': 'longsleeve',
             'sweater': 'longsleeve', 'shirt': 'shirt'}.get(style, style)
    if style == 'tee':
        hem(WA + 0.020 * H, 0.022 * H, mat, grow=1.03)
        collar(mat, 0.026)
    elif style in ('longsleeve', 'shirt'):
        hem(WA + 0.012 * H, 0.026 * H, mat, grow=1.05)
        collar(mat, 0.038)
        if style == 'shirt':
            parts.append(box((0, OUT_F - 0.004, (SH + WA) / 2 + 0.02 * H),
                             (0.011, 0.010, SH - WA - 0.06 * H), dark))
    elif style == 'hoodie':
        hem(WA + 0.015 * H, 0.034 * H, mat, grow=1.06)
        collar(mat, 0.030)
        parts.append(box((0, OUT_F - 0.006, WA + 0.10 * H),
                         (TORSO_W * 0.42, 0.018, 0.10 * H), dark))
    elif style == 'apron_top':
        parts.append(box((0, OUT_F - 0.008, WA + 0.08 * H),
                         (TORSO_W * 0.72, 0.018, 0.34 * H), mat))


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
    if look['legs'] in ('skirt', 'shorts', 'dress'):
        shins(leg_mat, dark)
_parts_before_hair = len(parts)
hair(look.get('hair') or '', hairmat, dark)
_hair_parts = parts[_parts_before_hair:]
if _hair_parts:
    # Nothing made of hair may sit in front of the cheek plane; a fringe or a
    # cap edge that crosses it covers the painted eye.
    _limit = FACE_Y + 0.004 * H
    for _o in _hair_parts:
        for _v in _o.data.vertices:
            if _v.co.y < _limit and _v.co.z < HD + 0.075 * H:
                _v.co.y = _limit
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
print('DRESS %-14s parts=%d tris=%d mats=%d head w=%.3f d=%.3f fy=%.3f by=%.3f H=%.3f' % (
    look.get('name', role), len(parts), len(o.data.loop_triangles),
    len(o.data.materials), HEAD_W, HEAD_D, HEAD_FY, HEAD_BY, H))
