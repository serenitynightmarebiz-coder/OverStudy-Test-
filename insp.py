import bpy
tot_t = tot_v = 0
for o in bpy.data.objects:
    if o.type != 'MESH': continue
    m = o.data
    m.calc_loop_triangles()
    tot_t += len(m.loop_triangles); tot_v += len(m.vertices)
    uv = "UV" if m.uv_layers else "none"
    sm = "smooth" if any(p.use_smooth for p in m.polygons) else "flat"
    print(f"OBJ {o.name:22s} tris={len(m.loop_triangles):5d} verts={len(m.vertices):5d} mats={len(m.materials)} uv={uv} {sm}")
print("TOTAL tris", tot_t, "verts", tot_v)
print("MATERIALS", len(bpy.data.materials))
for im in bpy.data.images:
    if im.size[0]:
        print(f"IMAGE {im.name:24s} {im.size[0]}x{im.size[1]} depth={im.depth} chans={im.channels}")
for mt in bpy.data.materials:
    if mt.use_nodes:
        for n in mt.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image:
                print(f"USES {mt.name} -> {n.image.name} {n.image.size[0]}px")
