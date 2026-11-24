"""Import a character (FBX/OBJ/BLEND), stand it at the origin in metres, export GLB.

People are the one model class authored in real metres (feet at y = 0) because
DrawPersonGlb draws at Person.scale = 1.0 against a metre world - unlike props,
which are normalised to a 1.0 unit footprint. So this converter only scales by
height and drops the base to the floor; it never rotates a figure on its length
axis the way the scenery converter does for cars.

Usage: blender -b --factory-startup --python tools/conv_person.py -- in.fbx out.glb height_m
"""
import bpy, sys, os, mathutils

args = sys.argv[sys.argv.index('--') + 1:]
src, dst, height = args[0], args[1], float(args[2])

bpy.ops.wm.read_factory_settings(use_empty=True)
ext = os.path.splitext(src)[1].lower()
if ext == '.fbx':
    bpy.ops.import_scene.fbx(filepath=src)
elif ext == '.obj':
    bpy.ops.wm.obj_import(filepath=src)
elif ext == '.dae':
    bpy.ops.wm.collada_import(filepath=src)
elif ext == '.blend':
    bpy.ops.wm.open_mainfile(filepath=src)
else:
    print('UNSUPPORTED', ext); raise SystemExit(1)

meshes = [o for o in bpy.data.objects if o.type == 'MESH']
if not meshes:
    print('NOMESH', src); raise SystemExit(1)
for x in bpy.data.objects:      # plain API: .blend sources may have no window
    x.select_set(False)
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
o = bpy.context.active_object
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
if not o.data.materials:
    # a material-less source exports untextured and embed_tex has nowhere to write
    o.data.materials.append(bpy.data.materials.new('base'))


def extents(ob):
    bb = [ob.matrix_world @ mathutils.Vector(c) for c in ob.bound_box]
    xs = [p.x for p in bb]; ys = [p.y for p in bb]; zs = [p.z for p in bb]
    return ((max(xs) - min(xs)), max(ys) - min(ys), max(zs) - min(zs)), (min(xs), min(ys), min(zs))

(e0, e1, e2), _ = extents(o)
# Blender imports Z-up; if the figure lies along Y the source was Y-up (FBX).
if e1 > e0 and e1 > e2:
    o.rotation_euler[0] = mathutils.radians(90)
    bpy.ops.object.transform_apply(rotation=True)

(ex, ey, ez), mn = extents(o)
s = height / ez if ez > 0 else 1.0
o.scale = (s, s, s)
bpy.ops.object.transform_apply(scale=True)
(ex, ey, ez), mn = extents(o)
o.location = (-(mn[0] + ex / 2), -(mn[1] + ey / 2), -mn[2])
bpy.ops.object.transform_apply(location=True)

o.data.calc_loop_triangles()
for p in o.data.polygons:
    p.use_smooth = False      # PS1 look: flat facets, never smooth shading
print('PERSON %s tris=%d verts=%d w=%.2f d=%.2f h=%.2f' % (
    os.path.basename(src), len(o.data.loop_triangles), len(o.data.vertices),
    ex * s, ey * s, ez * s))
bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB', use_selection=True,
                          export_yup=True, export_apply=True)
