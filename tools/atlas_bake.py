"""Collapse a prop's materials into ONE hand-unwrapped 256px atlas.

The CC0 packs this project measures all ship one material and one map per prop,
which is what makes them read as hand-made: a real unwrap, not a tiling
projection. Blender can do that headless - Smart UV Project for the islands,
then a DIFFUSE colour bake of the existing per-family tiles into the atlas - so
the props keep their current appearance and lose their extra materials.

Usage: blender -b --factory-startup --python tools/atlas_bake.py -- in.glb out.glb [px]
"""
import bpy, sys, os

args = sys.argv[sys.argv.index('--') + 1:]
src, dst = args[0], args[1]
size = int(args[2]) if len(args) > 2 else 256

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)

meshes = [o for o in bpy.data.objects if o.type == 'MESH']
if not meshes:
    print('BAKE fail no meshes'); raise SystemExit(1)
before = len({m.name for o in meshes for m in o.data.materials if m})

# join into one object so every island lands in a single atlas
bpy.ops.object.select_all(action='DESELECT')
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
obj = bpy.context.active_object
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.02)
bpy.ops.object.mode_set(mode='OBJECT')

atlas = bpy.data.images.new('atlas', size, size, alpha=False)

# one bake target node per existing material
for slot in obj.material_slots:
    m = slot.material
    if not m:
        continue
    m.use_nodes = True
    nt = m.node_tree
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = atlas
    for n in nt.nodes:
        n.select = False
    tex.select = True
    nt.nodes.active = tex

sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 2
sc.render.bake.margin = 4
bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, use_clear=True)

final = bpy.data.materials.new('atlas')
final.use_nodes = True
nt = final.node_tree
bsdf = nt.nodes.get('Principled BSDF')
tex = nt.nodes.new('ShaderNodeTexImage')
tex.image = atlas
tex.interpolation = 'Closest'
nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
bsdf.inputs['Roughness'].default_value = 0.95
bsdf.inputs['Metallic'].default_value = 0.0

obj.data.materials.clear()
obj.data.materials.append(final)

bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB', export_image_format='AUTO',
                          export_yup=True, export_apply=True)
print('BAKE %s mats %d->1 size %d tris %d' % (os.path.basename(src), before, size,
      sum(len(p.vertices) - 2 for p in obj.data.polygons)))
