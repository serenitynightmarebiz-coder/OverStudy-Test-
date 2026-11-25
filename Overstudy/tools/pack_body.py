# OVERSTUDY - pack_body.py : build the 70-person cast from the CC0 Quaternius
# modular character meshes instead of authoring bodies from primitives.
#
# The first three attempts at a cast body were shapes I made up: boxes, then a
# Skin-modifier blob, then hand-lofted PSX proportions. All three read as "man
# made of parts" because I was guessing anatomy. The Quaternius pack is a real
# character mesh with real shoulders, elbows, knees and faces, CC0, and the whole
# job here is only: decimate it to a PSX triangle budget, scale it to the cast
# member's height, and repaint it into the cast's palette.
#
# Usage: blender -b --python tools/pack_body.py -- <outdir> <castjson> [names...]
import bpy
import bmesh
import json
import math
import os
import sys

PACK = {
    # 'Punk' is deliberately absent: its hair is a ring of spikes that read as
    # cones on the ten people who drew it, and repainting it as hair made it look
    # like untextured placeholder geometry.
    'm': ['Casual', 'Worker', 'Suit', 'Casual2', 'Farmer'],
    'f': ['Casual', 'Worker', 'Suit', 'Formal'],
}

# The cast palette. The first pass inherited the old per-character colours and
# the 70-up sheet read as a wall of dark navy: most entries were a near-black
# shirt with near-black trousers. These are muted, limited and deliberately
# spread, and the index stride below guarantees that neighbours in the cast
# order never share a shirt.
SHIRTS = [(214, 206, 188), (108, 132, 158), (116, 134, 104), (128, 74, 66),
          (176, 148, 84), (150, 146, 140), (158, 132, 106), (226, 222, 212),
          (96, 110, 124), (150, 96, 70), (96, 126, 120), (140, 132, 148)]
PANTS = [(62, 74, 94), (52, 52, 54), (90, 72, 56), (150, 136, 112),
         (34, 34, 36), (84, 88, 66), (110, 108, 104)]
SHOES = [(30, 28, 26), (58, 48, 40), (22, 22, 24)]
PACK_DIR = '/tmp/qpack'
TARGET_TRIS = 6000  # collapse ratio is clamped to 0.5; the pack's own topology
                    # survives better than any aggressive decimation we tried

SKIN_MATS = {'Skin', 'Skin_Darker'}
EYE_MATS = {'Eye', 'Eyebrows'}


def hair_mat(n):
    return n.startswith('Hair') or n in ('Beard',)


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def join_meshes():
    # The pack scenes ship a stray radius-1 Icosphere at the origin. Joining it
    # blew up the bounding box (the first probe framed the heads and drew a black
    # ball at the feet), so it is dropped before anything measures the body.
    meshes = [o for o in bpy.context.scene.objects
              if o.type == 'MESH' and not o.name.startswith('Icosphere')]
    if not meshes:
        return None
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    # The mesh is parented to the pack's RootNode and carries its scale in the
    # parent chain, which transform_apply ignores. Bake the full world matrix into
    # the vertices instead: measuring without this made every body 5.8 m wide.
    mw = ob.matrix_world.copy()
    for v in ob.data.vertices:
        v.co = mw @ v.co
    ob.parent = None
    ob.matrix_world.identity()
    for o in list(bpy.context.scene.objects):
        if o.type == 'MESH' and o.name.startswith('Icosphere'):
            bpy.data.objects.remove(o, do_unlink=True)
    # the pack's own armature is dropped: rig_cast.py builds the CastRig with the
    # 20 joints and six clips the game expects.
    for o in list(bpy.context.scene.objects):
        if o.type == 'ARMATURE':
            bpy.data.objects.remove(o, do_unlink=True)
    for m in list(ob.modifiers):
        ob.modifiers.remove(m)
    ob.parent = None
    ob.matrix_world.identity()
    return ob


def tris_of(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def decimate(ob, target):
    # Planar dissolve first: it removes the pack's dense coplanar grid without
    # touching the silhouette, so eyes, fingers and shoe edges survive. A plain
    # collapse ratio of 0.23 turned every hand into a point and erased the faces.
    bpy.context.view_layer.objects.active = ob
    tris = tris_of(ob)
    if tris > target:
        mod = ob.modifiers.new('dec', 'DECIMATE')
        mod.decimate_type = 'COLLAPSE'
        # A dissolve pass left pinholes all over the trousers and shoulders (the
        # background showed through), so this is a straight collapse at a gentler
        # ratio than the 0.23 that turned the hands into points.
        mod.ratio = max(target / float(tris), 0.5)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        tris = tris_of(ob)
    return tris


def split_eyes(ob):
    """Eyes and eyebrows are a handful of tiny faces. The decimator deletes them
    (measured: zero polygons left on either material), which is why every face
    came out blank, so they are lifted out, the body is decimated, and they are
    joined back afterwards."""
    names = [m.name if m else '' for m in ob.data.materials]
    keep = set(i for i, n in enumerate(names) if n in EYE_MATS)
    if not keep:
        return None
    # Selection has to be cleared in vertex mode first: switching to face mode
    # with the default all-vertices selection promoted every face and the whole
    # body was separated into the "eye" object (0 tris left to decimate).
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='VERT')
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.object.mode_set(mode='OBJECT')
    for poly in ob.data.polygons:
        poly.select = poly.material_index in keep
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.separate(type='SELECTED')
    bpy.ops.object.mode_set(mode='OBJECT')
    for o in bpy.context.selected_objects:
        if o is not ob and o.type == 'MESH' and len(o.data.polygons):
            return o
    return None


def normalise(ob, height):
    xs = [v.co.x for v in ob.data.vertices]
    ys = [v.co.y for v in ob.data.vertices]
    zs = [v.co.z for v in ob.data.vertices]
    lo = min(zs)
    h = max(zs) - lo
    if h <= 1e-6:
        return
    s = height / h
    for v in ob.data.vertices:
        v.co.x = (v.co.x - (min(xs) + max(xs)) * 0.5) * s
        v.co.y = (v.co.y - (min(ys) + max(ys)) * 0.5) * s
        v.co.z = (v.co.z - lo) * s


def srgb(c):
    return tuple((v / 255.0) ** 2.2 for v in c[:3]) + (1.0,)


def dress(name, p, order):
    """Override the inherited shirt/trouser colours with the cast palette."""
    p['shirt'] = SHIRTS[(order * 5) % len(SHIRTS)]
    p['pants'] = PANTS[(order * 3) % len(PANTS)]
    p['shoe'] = SHOES[order % len(SHOES)]
    return p


def build(name, p, outdir):
    clear()
    sex = p.get('sex', 'm')
    pool = PACK['f' if sex == 'f' else 'm']
    if p.get('dress') and sex == 'f':
        pool = ['Formal', 'Suit', 'Casual']
    base = pool[sum(ord(c) for c in name) % len(pool)]
    path = os.path.join(PACK_DIR, '%s_%s.glb' % ('modular_women' if sex == 'f' else 'modular_men', base))
    if not os.path.exists(path):
        return 'missing base ' + path
    bpy.ops.import_scene.gltf(filepath=path)
    ob = join_meshes()
    if ob is None:
        return 'no mesh'
    eye_obj = split_eyes(ob)
    tris = decimate(ob, TARGET_TRIS)
    if eye_obj is not None:
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        eye_obj.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.join()
        tris = tris_of(ob)
    normalise(ob, p['height'])
    # Read the surviving polygons' slots only now. Reading them before the
    # decimate left the new faces pointing at slots that no longer existed, which
    # is where the white speckle streaks on the legs came from.
    orig = [m.name if m else '' for m in ob.data.materials]
    targets = []
    hh = p['height']
    for poly in ob.data.polygons:
        idx = poly.material_index
        nm = orig[idx] if 0 <= idx < len(orig) else ''
        z = poly.center.z
        if nm in SKIN_MATS:
            targets.append(0)
        elif hair_mat(nm):
            targets.append(1)
        elif nm in EYE_MATS:
            targets.append(2)
        elif abs(poly.center.x) > 0.25 * hh and 0.30 * hh < z < 0.62 * hh:
            # the pack's gloves are separate materials that were landing in the
            # trouser slot and painting blue hands on the tailor
            targets.append(0)
        elif z < 0.085 * hh:
            targets.append(5)
        elif z < 0.50 * hh:
            targets.append(4)
        else:
            targets.append(3)

    palette = [('skin', p['skin']), ('hair', p['hair']), ('eye', (30, 26, 24)),
               ('shirt', p['shirt']), ('pants', p['pants']), ('shoe', p.get('shoe', (26, 24, 24)))]
    ob.data.materials.clear()
    for tag, col in palette:
        mat = bpy.data.materials.new('c_' + tag)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get('Principled BSDF')
        if bsdf:
            bsdf.inputs['Base Color'].default_value = srgb(col)
            bsdf.inputs['Roughness'].default_value = 0.92
            if 'Specular IOR Level' in bsdf.inputs:
                bsdf.inputs['Specular IOR Level'].default_value = 0.05
        mat.diffuse_color = srgb(col)
        ob.data.materials.append(mat)

    for poly, tgt in zip(ob.data.polygons, targets):
        poly.material_index = tgt

    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.mesh.customdata_custom_splitnormals_clear()
    bpy.ops.object.shade_flat()
    # the pack's vertex colour layer multiplies the materials and washed patches
    # of the legs out to white
    while ob.data.color_attributes:
        ob.data.color_attributes.remove(ob.data.color_attributes[0])
    out = os.path.join(outdir, name + '.glb')
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB',
                              use_selection=True, export_apply=True,
                              export_yup=True)
    return 'BODY %-22s base=%-8s tris=%4d h=%.2f' % (name, base, tris, hh)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    outdir = argv[0]
    people = json.load(open(argv[1]))
    only = argv[2:]
    os.makedirs(outdir, exist_ok=True)
    done = 0
    for order, (name, p) in enumerate(sorted(people.items())):
        if only and name not in only:
            continue
        try:
            print(build(name, dress(name, p, order), outdir), flush=True)
            done += 1
        except Exception as e:  # one bad body must not abort the other 69
            print('FAIL %s: %s' % (name, e), flush=True)
    print('BODIES %d' % done, flush=True)


main()
