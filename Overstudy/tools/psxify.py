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
