"""Fold arms down to the sides on a base body that ships with them horizontal.

The cartoon-woman base is authored with both arms straight out at shoulder
height. Standing in a room like that reads as a T-pose, so the arm vertices are
rotated about the shoulder joint until the arm hangs ~75 degrees below
horizontal. Only the arm cluster moves; the pivot sits at the joint, so the
silhouette closes instead of tearing. Bodies that already hang their arms are
left untouched (detected, not assumed).

Usage: blender -b --factory-startup --python tools/pose_arms.py -- <in.glb> <out.glb> [deg]
"""
import bpy
import math
import sys

args = sys.argv[sys.argv.index('--') + 1:]
src, dst = args[0], args[1]
down_deg = float(args[2]) if len(args) > 2 else 75.0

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

# torso half-width measured low, below the arms and above the hips
low = [c for c in co if 0.30 * H + z0 <= c.z <= 0.45 * H + z0]
torso_half = max((abs(c.x) for c in low), default=0.10 * H)
arm_z0, arm_z1 = 0.50 * H + z0, 0.92 * H + z0

moved = 0
for side in (1, -1):
    sel = [i for i, c in enumerate(co)
           if side * c.x > torso_half * 1.06 and arm_z0 <= c.z <= arm_z1]
    if not sel:
        continue
    xs = [side * co[i].x for i in sel]
    zs_a = [co[i].z for i in sel]
    spread = max(xs) - torso_half
    drop = max(zs_a) - min(zs_a)
    # arms already hang: the cluster is tall and narrow. Leave it alone.
    if spread < 0.16 * H or drop > spread * 1.15:
        print('ARM keep side=%d spread=%.2f drop=%.2f' % (side, spread, drop))
        continue
    # pivot at the shoulder joint: innermost top of the cluster
    pivot = (torso_half * 1.02 * side, sum(co[i].y for i in sel) / len(sel),
             max(zs_a) - 0.01 * H)
    ang = math.radians(down_deg) * side
    ca, sa = math.cos(ang), math.sin(ang)
    for i in sel:
        c = co[i]
        dx, dz = c.x - pivot[0], c.z - pivot[2]
        c.x = pivot[0] + dx * ca + dz * sa
        c.z = pivot[2] - dx * sa + dz * ca
    moved += len(sel)
    print('ARM fold side=%d verts=%d spread=%.2f drop=%.2f' % (side, len(sel), spread, drop))

for i, v in enumerate(o.data.vertices):
    v.co = co[i]
o.data.update()
bpy.ops.export_scene.gltf(filepath=dst, export_format='GLB', use_selection=True,
                          export_yup=True, export_apply=True)
print('POSE arms moved %d of %d verts' % (moved, len(co)))
