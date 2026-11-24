import bpy, sys, os, glob
args = sys.argv[sys.argv.index('--') + 1:]
root = args[0]
files = []
for pat in ('**/*.fbx', '**/*.obj', '**/*.glb', '**/*.blend'):
    files += glob.glob(os.path.join(root, pat), recursive=True)
for f in sorted(files):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        ext = f.lower().rsplit('.', 1)[-1]
        if ext == 'fbx':
            bpy.ops.import_scene.fbx(filepath=f)
        elif ext == 'obj':
            bpy.ops.wm.obj_import(filepath=f)
        elif ext == 'glb':
            bpy.ops.import_scene.gltf(filepath=f)
        else:
            bpy.ops.wm.open_mainfile(filepath=f)
    except Exception as e:
        print('ERR %s %s' % (os.path.basename(f), e)); continue
    tris = verts = 0; mats = set(); uv = False; imgs = []
    for o in bpy.data.objects:
        if o.type != 'MESH': continue
        m = o.data
        m.calc_loop_triangles()
        tris += len(m.loop_triangles); verts += len(m.vertices)
        for mt in m.materials:
            if mt: mats.add(mt.name)
        if m.uv_layers: uv = True
    for i in bpy.data.images:
        if i.size[0]: imgs.append('%sx%s' % (i.size[0], i.size[1]))
    print('MODEL\t%s\t%dx\t%d\t%d\t%s\t%s' % (
        os.path.basename(f), tris, verts, len(mats), 'uv' if uv else 'nouv',
        ','.join(sorted(set(imgs))) or '-'))
