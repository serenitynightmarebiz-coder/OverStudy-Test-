"""Fold arms down to the sides on a base body that ships them horizontal.

Two of the CC0 bases are authored with the arms out (the cartoon woman is
straight out at shoulder height, the secretary is a 45-degree A-pose). Standing
in a room like that reads as a T-pose, so the arm vertices are rotated about the
shoulder joint until the arm hangs ~78 degrees below horizontal.

The rotation is measured from the figure itself - shoulder point taken from the
body edge at shoulder height, hand tip from the furthest vertex - so it works on
any base and leaves an already-hanging arm within a couple of degrees of where
it started. Only the arm cluster moves; the pivot sits at the joint, so the
silhouette closes instead of tearing.

Usage: blender -b --factory-startup --python tools/pose_arms.py -- <in.glb> <out.glb> [deg]
"""
import bpy
import math
import sys

args = sys.argv[sys.argv.index('--') + 1:]
src, dst = args[0], args[1]
target = float(args[2]) if len(args) > 2 else 78.0

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
objs = [o for o in bpy.data.objects if o.type == 'MESH']
for o in objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
if len(objs) > 1:
    bpy.ops.object.join()
o = bpy.context.active_object

co = [v.co.copy() for v in o.data.vertices]
zs = [c.z for c in co]
H = max(zs) - min(zs)
z0 = min(zs)

moved = 0
for side in (1, -1):
    # shoulder: outermost point of the body still at shoulder height
    sx = [side * c.x for c in co
          if 0.78 * H + z0 <= c.z <= 0.88 * H and side * c.x > 0.04 * H]
    if not sx:
        continue
    shoulder_x = max(sx) - 0.030 * H
    shoulder_z = 0.845 * H + z0
    # hand: furthest-out vertex of the whole upper body on this side
    up = [c for c in co if c.z >= 0.30 * H + z0 and side * c.x > 0.05 * H]
    if not up:
        continue
    tip = max(up, key=lambda c: side * c.x)
    dx = abs(tip.x) - abs(shoulder_x)
    dz = shoulder_z - tip.z
    if dx <= 0.001:
        print('ARM keep side=%d vertical' % side)
        continue
    ang_now = math.degrees(math.atan2(dz, dx))
    delta = target - ang_now
    if abs(delta) < 4.0:
        print('ARM keep side=%d angle=%.0f' % (side, ang_now))
        continue
    ang = math.radians(delta) * side
    ca, sa = math.cos(ang), math.sin(ang)
    # shoulder_x is a magnitude; the pivot must sit on this side of the body,
    # otherwise the left arm is rotated about the right shoulder and stays out.
    pivot_x, pivot_z = side * shoulder_x, shoulder_z
    sel = [i for i, c in enumerate(co)
           if side * c.x > abs(shoulder_x) * 0.96 and c.z < shoulder_z + 0.02 * H
           and c.z > 0.30 * H + z0]
    for i in sel:
        c = co[i]
        ddx, ddz = c.x - pivot_x, c.z - pivot_z
        c.x = pivot_x + ddx * ca + ddz * sa
        c.z = pivot_z - ddx * sa + ddz * ca
    moved += len(sel)
    print('ARM side=%d angle=%.0f delta=%+.0f verts=%d' % (
        side, ang_now, delta, len(sel)))

for i, v in enumerate(o.data.vertices):
    v.co = co[i]
o.data.update()
bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB', use_selection=True,
                          export_yup=True, export_apply=True)
print('POSE arms moved %d of %d verts' % (moved, len(co)))
