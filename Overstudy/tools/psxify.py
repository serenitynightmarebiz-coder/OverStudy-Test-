# OVERSTUDY - psxify.py : take the cast from "low-poly" to actually PSX.
#
# The bodies were 5-6k tris with smooth material colours, which is a modern
# low-poly character, not a 1997 one. A PSX character is ~700-1000 tris, every
# face flat, and lighting baked in coarse steps because the console had no
# per-pixel lighting. This decimates with the face and hands protected (they are
# what a blind decimate destroys), then bakes a stepped vertex gradient so the
# facets read as shaded rather than silhouette-only.
#
# Usage: blender -b --python tools/psxify.py -- <indir> <outdir> [target_tris]
import bpy
import bmesh
import math
import os
import sys

TARGET = 900
# One 15-bit-era ramp: quantising the bake to 5 steps is what makes flat facets
# read as banded instead of smoothly shaded.
STEPS = 5


def tris_of(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def split_protected(ob):
    """Lift the eyes and the hands out before decimating.

    A weighted vertex group on the Decimate modifier raised "DeformGroup 'keep'
    not in object" on every model, so the protect region is separated instead:
    the body is decimated, then the face and hands are joined back at full
    resolution. Blind decimation is what erased the eyes and tapered the hands.
    """
    names = [m.name if m else '' for m in ob.data.materials]
    eye = set(i for i, n in enumerate(names) if n in ('c_eye', 'Eye', 'Eyebrows'))
    xs = [v.co.x for v in ob.data.vertices]
    if not xs:
        return None
    half = max(abs(min(xs)), abs(max(xs)))
    # the armature is the active object straight after import, so the mesh has to
    # be selected and made active before any edit-mode operator will poll
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='VERT')
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.object.mode_set(mode='OBJECT')
    for poly in ob.data.polygons:
        c = poly.center
        # Hands are deliberately NOT protected: at 1997 budgets PSX hands are
        # mittens anyway, and holding the full-res fingers back made a 900-tri
        # target unreachable (they were 1.8k tris on their own). Only the face
        # is lifted out, because a blind collapse erases the eyes completely.
        poly.select = poly.material_index in eye
    if not any(p.select for p in ob.data.polygons):
        # some meshes have no separate eye geometry (the women's base shipped
        # without it); separating nothing raises "Nothing selected"
        return None
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.separate(type='SELECTED')
    bpy.ops.object.mode_set(mode='OBJECT')
    for o in bpy.context.selected_objects:
        if o is not ob and o.type == 'MESH' and len(o.data.polygons):
            return o
    return None


def repaint_by_height(ob):
    """Re-derive the garment slot of every face from its height.

    A collapse decimate merges faces that came from different material slots, so
    after `psxify` the cast came out with cream shirt patches sprinkled through
    dark trousers and sleeves - the "speckle holes" on the contact sheet. Height
    is a stable classifier where the merged material indices are not.
    """
    names = [m.name if m else '' for m in ob.data.materials]
    idx = {n: i for i, n in enumerate(names)}
    zs = [v.co.z for v in ob.data.vertices]
    xs = [abs(v.co.x) for v in ob.data.vertices]
    if not zs:
        return
    h = max(zs)
    half = max(xs)
    for poly in ob.data.polygons:
        nm = names[poly.material_index] if poly.material_index < len(names) else ''
        if nm in ('c_skin', 'c_hair', 'c_eye', 'Skin', 'Eye', 'Eyebrows'):
            continue
        c = poly.center
        if abs(c.x) > 0.25 * half:
            poly.material_index = idx.get('c_skin', poly.material_index)
        elif c.z < 0.085 * h:
            poly.material_index = idx.get('c_shoe', poly.material_index)
        elif c.z < 0.50 * h:
            poly.material_index = idx.get('c_pants', poly.material_index)
        else:
            poly.material_index = idx.get('c_shirt', poly.material_index)


def add_faces(ob):
    """Add the eyes, brows and mouth as three small plates on the face.

    Three earlier attempts are the reason this function is so defensive:
    plates placed from the whole body's height landed on hat brims; plates
    wound the wrong way were backfaces and disappeared; and darkening whole head
    facets is worse than nothing, because a low-poly head has 10-20 triangles and
    three of them is half the face. What is left is: facing from the toes, the
    eye line from the crown of the head's *skin* (hats and hair are separate
    materials and cannot drag it up), plates sized off the head rather than the
    body, and every quad wound toward the same front.
    """
    me = ob.data
    names = [m.name if m else '' for m in me.materials]
    if 'c_face' not in names:
        mat = bpy.data.materials.new('c_face')
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get('Principled BSDF')
        if bsdf:
            bsdf.inputs['Base Color'].default_value = (0.012, 0.011, 0.016, 1.0)
            bsdf.inputs['Roughness'].default_value = 1.0
        me.materials.append(mat)
        names.append('c_face')
    slot = names.index('c_face')
    skin = [i for i, n in enumerate(names) if n in ('c_skin', 'Skin')]

    zs = [v.co.z for v in me.vertices]
    if not zs:
        return
    h = max(zs)

    # Facing: the whole pack is authored face-toward +Y (glTF -Z forward), so the
    # constant is the correct answer here. Two attempts to *measure* it failed -
    # the shoe band's mean lands near zero because a heel balances a toe, and the
    # extreme shoe vertex is a heel on half the pairs - and each failed guess put
    # the plates behind the head, which is invisible rather than merely wrong.
    front = 1.0

    face_polys = [p for p in me.polygons
                  if (not skin or p.material_index in skin) and p.center.z > 0.86 * h]
    if not face_polys:
        return
    top = max(p.center.z for p in face_polys)
    band = [v.co for v in me.vertices if v.co.z > 0.80 * h and
            (not skin or True)]
    head_h = max(top - min(p.center.z for p in face_polys), 0.02 * h)
    ez = top - 0.34 * head_h
    near = [v for v in band if abs(v.z - ez) < 0.10 * head_h]
    if not near:
        return
    hw = max(abs(v.x) for v in near) or (0.04 * h)

    def surf_y(x, z):
        win = [v.y for v in band
               if abs(v.x - x) < 0.30 * hw and abs(v.z - z) < 0.12 * head_h]
        if not win:
            win = [v.y for v in band]
        return max(win) + 0.0018 * head_h

    def quad(cx, cz, w, hh):
        x0, x1 = cx - w * 0.5, cx + w * 0.5
        z0, z1 = cz - hh * 0.5, cz + hh * 0.5
        # Sample the surface across the whole footprint, not just the centre. A
        # flat plate on a round head is a chord: placed from one centre sample its
        # corners sink into the skull, and 16 of 70 models ended up with 6 of 10
        # face triangles behind the skin (measured by tools/face_diag.py), which
        # is why those faces rendered blank. The furthest forward sample in the
        # footprint, plus a hair of offset, keeps every corner proud of the head.
        fx = [v.y for v in band
              if x0 - 0.004 < v.x < x1 + 0.004 and z0 - 0.004 < v.z < z1 + 0.004]
        y = ((max(fx) if front > 0 else min(fx)) if fx else surf_y(cx, cz))
        y += front * 0.0016 * head_h
        # Wound counter-clockwise seen from +Y, which after Blender's Y-up export
        # becomes the -Z the rest of the pack faces. The original order produced a
        # -Y normal, i.e. plates lit as though they faced into the skull: all 10
        # triangles of all 70 faces measured back-facing (tools/face_diag.py), and
        # a back-facing plate under the room lamp renders as ambient only - dark
        # markings on a dark head, which reads as no face at all.
        return [(x0, y, z0), (x0, y, z1), (x1, y, z1), (x1, y, z0)]

    quads = []
    ew, eh = 0.26 * hw, 0.13 * hw
    for sx in (-1.0, 1.0):
        quads.append(quad(sx * 0.42 * hw, ez, ew, eh))
        quads.append(quad(sx * 0.42 * hw, ez + 0.20 * hw, ew * 1.15, 0.055 * hw))
    quads.append(quad(0.0, ez - 0.30 * hw, 0.40 * hw, 0.055 * hw))

    bm = bmesh.new()
    bm.from_mesh(me)
    base = max(v.index for v in bm.verts) + 1 if bm.verts else 0
    for q in quads:
        vs = [bm.verts.new(co) for co in q]
        f = bm.faces.new(vs)
        f.material_index = slot
        f.smooth = False
    bm.verts.index_update()
    bm.to_mesh(me)
    bm.free()
    me.update()

    vg = ob.vertex_groups.get('head') or ob.vertex_groups.new(name='head')
    vg.add(list(range(base, len(me.vertices))), 1.0, 'REPLACE')


def vertex_bake(ob):
    """Coarse per-vertex shading: top faces bright, bottom faces dark, snapped to
    five steps. This is the PSX stand-in for the per-pixel lamp the console could
    not afford."""
    me = ob.data
    if not me.color_attributes:
        me.color_attributes.new(name='Col', type='BYTE_COLOR', domain='CORNER')
    layer = me.color_attributes[0]
    for poly in me.polygons:
        n = poly.normal
        # 0.55 .. 1.0, biased so upward faces carry most of the range
        v = 0.55 + 0.45 * max(0.0, n.z * 0.85 + 0.15)
        v = round(v * (STEPS - 1)) / (STEPS - 1)
        for li in poly.loop_indices:
            layer.data[li].color = (v, v, v, 1.0)


def psxify(path, out, target):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    mesh = next((o for o in bpy.context.scene.objects if o.type == 'MESH'), None)
    if mesh is None:
        return 'NOMESH ' + os.path.basename(path)
    before = tris_of(mesh)
    keep_tris = 0
    # The pack meshes keep one island per material, so the seam between, say,
    # shirt and trousers is two coincident open borders. Collapsing an open
    # border opens pinholes (measured: 20 small holes / 774 background pixels
    # enclosed by a 700 px figure, and 45 once the islands were decimated
    # separately). Welding the coincident borders first makes the shell one
    # manifold before anything is collapsed.
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.remove_doubles(threshold=0.001)
    bpy.ops.object.mode_set(mode='OBJECT')
    mod = mesh.modifiers.new('dec', 'DECIMATE')
    mod.decimate_type = 'COLLAPSE'
    mod.ratio = min(1.0, target / float(max(before, 1)))
    bpy.ops.object.modifier_apply(modifier=mod.name)
    # Collapsing a shell that is partly open (the pack meshes have open cuffs and
    # neck seams) widens those openings into pinholes, which show as
    # background-coloured speckles all over the clothes. Close the small ones.
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.fill_holes(sides=4)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.object.shade_flat()
    repaint_by_height(mesh)
    add_faces(mesh)
    vertex_bake(mesh)
    after = tris_of(mesh)

    # export selection off: the armature and its six actions must travel with the
    # mesh or the cast loses Idle/Walk/Sit/HeadDown/Cry/Fall
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB',
                              use_selection=False, export_apply=False,
                              export_yup=True, export_force_sampling=True,
                              export_animations=True)
    return 'PSX %-22s %5d -> %4d' % (os.path.basename(path), before, after)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    indir, outdir = argv[0], argv[1]
    target = int(argv[2]) if len(argv) > 2 else TARGET
    os.makedirs(outdir, exist_ok=True)
    files = sorted(f for f in os.listdir(indir) if f.endswith('.glb'))
    for f in files:
        out = os.path.join(outdir, f)
        if os.path.exists(out):
            continue
        try:
            print(psxify(os.path.join(indir, f), out, target), flush=True)
        except Exception as e:
            print('FAIL %s: %s' % (f, e), flush=True)
    print('PSXDONE %d' % len(os.listdir(outdir)), flush=True)


main()
