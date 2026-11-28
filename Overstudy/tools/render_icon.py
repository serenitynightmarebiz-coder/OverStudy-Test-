# OVERSTUDY - render_icon.py : render the launcher icon from a 3D scene.
#
# The flat icon drew the lamp and the page as vector shapes; the user asked for
# a 3D one. Rather than inventing a new picture, this renders the game's own
# image - one desk lamp over an open page in a dark room - with Blender's Cycles
# at low samples, so the result has real light falloff, a real shadow and the
# PSX-era look the game itself has. tools/make_icon.py then quantises the render
# through the same 4x4 Bayer matrix and cuts the adaptive layers from it.
#
#     blender -b --python tools/render_icon.py -- <out.png> [size]
import math
import os
import sys

import bpy


def mat(name, rgb, rough=0.9):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = 0.0
    return m


def box(name, size, loc, material):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = size
    o.data.materials.append(material)
    return o


def cyl(name, r1, r2, depth, loc, material, rot=(0, 0, 0), _seg=16):
    bpy.ops.mesh.primitive_cone_add(vertices=_seg, radius1=r1, radius2=r2,
                                    depth=depth, location=loc)
    o = bpy.context.object
    o.name = name
    o.rotation_euler = rot
    o.data.materials.append(material)
    return o


def build_scene():
    for o in list(bpy.context.scene.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    wood = mat("wood", (0.13, 0.09, 0.07))
    paper = mat("paper", (0.97, 0.93, 0.82), 0.6)
    shade = mat("shade", (0.30, 0.19, 0.16), 0.55)
    bulb = mat("bulb", (1.0, 0.93, 0.78), 0.4)
    dark = mat("dark", (0.02, 0.02, 0.03))

    # desk
    box("desk", (2.6, 1.6, 0.08), (0, 0, 0.0), wood)
    # open book: two page slabs meeting at a spine, slight V
    for side, sx in (("l", -1), ("r", 1)):
        p = box("page_" + side, (0.62, 0.9, 0.05),
                (sx * 0.32, 0.02, 0.115), paper)
        p.rotation_euler = (0, sx * math.radians(7), 0)
    box("spine", (0.06, 0.92, 0.06), (0, 0.02, 0.10), shade)
    # lamp: stem, cone shade, bulb
    cyl("foot", 0.10, 0.10, 0.035, (0.72, 0.25, 0.058), mat("footm", (0.45, 0.42, 0.48), 0.4))
    cyl("stem", 0.022, 0.022, 1.00, (0.72, 0.25, 0.54), mat("stemm", (0.45, 0.42, 0.48), 0.4))
    cyl("arm", 0.018, 0.018, 0.56, (0.47, 0.25, 0.99), mat("armm", (0.45, 0.42, 0.48), 0.4),
        rot=(0, math.radians(72), 0))
    s = cyl("shade", 0.30, 0.07, 0.26, (0.22, 0.25, 1.06), shade,
            rot=(0, math.radians(28), 0))
    b = bpy.ops.mesh.primitive_uv_sphere_add(radius=0.075,
                                             location=(0.16, 0.25, 0.95))
    o = bpy.context.object
    o.name = "bulb"
    o.data.materials.append(bulb)
    # emissive: the bulb lights the page
    em = bpy.data.materials.new("glow")
    em.use_nodes = True
    nt = em.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emi = nt.nodes.new("ShaderNodeEmission")
    emi.inputs["Color"].default_value = (1.0, 0.82, 0.55, 1.0)
    emi.inputs["Strength"].default_value = 26.0
    nt.links.new(emi.outputs[0], out.inputs[0])
    o.data.materials.clear()
    o.data.materials.append(em)

    # room: a floor and a back wall catch the falloff
    box("floor", (6, 4, 0.05), (0, -1.2, -0.03), dark)
    box("wall", (6, 0.05, 3), (0, -3.0, 1.5), dark)

    ray = cyl("lightcone", 0.45, 0.10, 0.85, (0.24, 0.25, 0.55), None, _seg=48,
              rot=(0, math.radians(4), 0))
    vol = bpy.data.materials.new("vol")
    vol.use_nodes = True
    nt = vol.node_tree
    nt.nodes.clear()
    outn = nt.nodes.new("ShaderNodeOutputMaterial")
    mixn = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em2 = nt.nodes.new("ShaderNodeEmission")
    em2.inputs["Color"].default_value = (1.0, 0.50, 0.10, 1.0)
    em2.inputs["Strength"].default_value = 0.45
    nt.links.new(tr.outputs[0], mixn.inputs[1])
    nt.links.new(em2.outputs[0], mixn.inputs[2])
    mixn.inputs["Fac"].default_value = 0.10
    nt.links.new(mixn.outputs[0], outn.inputs[0])
    ray.data.materials.append(vol)
    ray.visible_shadow = False

    # key light: warm lamp at the bulb, plus a faint cool fill so the shade reads
    sd = bpy.data.lights.new("pool", type="SPOT")
    sd.energy = 220.0
    sd.color = (1.0, 0.72, 0.40)
    sd.spot_size = math.radians(55)
    sd.spot_blend = 0.6
    sd.shadow_soft_size = 0.05
    so = bpy.data.objects.new("poolLight", sd)
    so.location = (0.20, 0.25, 1.00)
    so.rotation_euler = (math.radians(180), 0, 0)
    sd.spot_size = math.radians(42)
    sd.spot_blend = 0.35
    sd.energy = 760.0
    bpy.context.collection.objects.link(so)
    ld = bpy.data.lights.new("lamp", type="POINT")
    ld.energy = 40.0
    ld.color = (1.0, 0.72, 0.42)
    ld.shadow_soft_size = 0.06
    lo = bpy.data.objects.new("lampLight", ld)
    lo.location = (0.16, 0.25, 0.90)
    bpy.context.collection.objects.link(lo)
    rd = bpy.data.lights.new("rim", type="POINT")
    rd.energy = 26.0
    rd.color = (1.0, 0.62, 0.30)
    rd.shadow_soft_size = 0.02
    ro = bpy.data.objects.new("rimLight", rd)
    ro.location = (0.62, -0.30, 1.10)
    bpy.context.collection.objects.link(ro)
    fd = bpy.data.lights.new("fill", type="POINT")
    fd.energy = 1.2
    fd.color = (0.35, 0.40, 0.55)
    fo = bpy.data.objects.new("fillLight", fd)
    fo.location = (-2.2, -2.0, 2.4)
    bpy.context.collection.objects.link(fo)

    # camera: slightly above, looking down the lamp axis at the page
    cam = bpy.data.cameras.new("cam")
    cam.lens = 48
    co = bpy.data.objects.new("cam", cam)
    co.location = (0.02, -2.15, 1.95)
    bpy.context.collection.objects.link(co)
    co.rotation_euler = (math.radians(60), 0, 0)
    bpy.context.scene.camera = co


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = argv[0] if argv else "/tmp/icon3d.png"
    size = int(argv[1]) if len(argv) > 1 else 512

    build_scene()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 96
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.render.resolution_x = size
    sc.render.resolution_y = size
    sc.render.film_transparent = False
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.008, 0.007, 0.010, 1.0)
    bg.inputs[1].default_value = 1.0
    sc.render.filepath = out
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    print("ICONRENDER %s" % out)


main()
