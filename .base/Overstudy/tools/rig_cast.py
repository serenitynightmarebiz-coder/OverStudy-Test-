"""Rig a dressed cast GLB and give it animation clips.

    blender -b --python tools/rig_cast.py -- <in.glb> <out.glb> [height]

The cast ships as one watertight mesh with garments merged into it, so an
unrigged figure can only be moved as a rigid body: the "sitting" and "walking"
poses in figures.cpp are whole-body drops and bobs, which is why seated people
read as standing inside the furniture.

This script builds a 19-bone humanoid armature sized from the mesh's own bounding
box, skins the mesh to it with automatic weights, and writes six actions
(Idle, Walk, Sit, HeadDown, Cry, Fall) as glTF animations. The game picks a clip
by pose and calls UpdateModelAnimation, so raylib does the skinning on the GPU.

Bones are laid out as fractions of total height, matching the reference the cast
was measured against (head 1/6, feet at 0): root, hips, spine, chest, neck, head,
two shoulders/upper arms/forearms/hands, two thighs/shins/feet.
"""

import math
import sys

import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_glb(path):
    bpy.ops.import_scene.gltf(filepath=path)
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    if not meshes:
        raise SystemExit('no mesh in ' + path)
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = 'CastBody'
    return ob


def measure(ob):
    """Height and the horizontal centre of the figure, in object space."""
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    lo = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    hi = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    return lo, hi, hi.z - lo.z


def build_armature(h, lo):
    """19 bones in metres, as fractions of the figure's own height."""
    arm = bpy.data.armatures.new('CastArm')
    rig = bpy.data.objects.new('CastRig', arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')

    def bone(name, head, tail, parent=None, connected=False):
        b = arm.edit_bones.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent:
            b.parent = arm.edit_bones[parent]
            b.use_connect = connected
        return b

    z0 = lo.z
    # spine chain
    bone('root',   (0, 0, z0),            (0, 0, z0 + 0.06 * h))
    bone('hips',   (0, 0, z0 + 0.50 * h), (0, 0, z0 + 0.58 * h), 'root')
    bone('spine',  (0, 0, z0 + 0.58 * h), (0, 0, z0 + 0.70 * h), 'hips', True)
    bone('chest',  (0, 0, z0 + 0.70 * h), (0, 0, z0 + 0.82 * h), 'spine', True)
    bone('neck',   (0, 0, z0 + 0.82 * h), (0, 0, z0 + 0.87 * h), 'chest', True)
    bone('head',   (0, 0, z0 + 0.87 * h), (0, 0, z0 + 1.00 * h), 'neck', True)

    for side, sx in (('L', 1.0), ('R', -1.0)):
        bone('shoulder.' + side, (sx * 0.03 * h, 0, z0 + 0.80 * h),
             (sx * 0.10 * h, 0, z0 + 0.80 * h), 'chest')
        bone('upperarm.' + side, (sx * 0.10 * h, 0, z0 + 0.80 * h),
             (sx * 0.12 * h, 0, z0 + 0.62 * h), 'shoulder.' + side, True)
        bone('forearm.' + side, (sx * 0.12 * h, 0, z0 + 0.62 * h),
             (sx * 0.13 * h, 0, z0 + 0.44 * h), 'upperarm.' + side, True)
        bone('hand.' + side, (sx * 0.13 * h, 0, z0 + 0.44 * h),
             (sx * 0.13 * h, 0, z0 + 0.38 * h), 'forearm.' + side, True)
        bone('thigh.' + side, (sx * 0.05 * h, 0, z0 + 0.50 * h),
             (sx * 0.06 * h, 0, z0 + 0.27 * h), 'hips')
        bone('shin.' + side, (sx * 0.06 * h, 0, z0 + 0.27 * h),
             (sx * 0.06 * h, 0, z0 + 0.05 * h), 'thigh.' + side, True)
        bone('foot.' + side, (sx * 0.06 * h, 0, z0 + 0.05 * h),
             (sx * 0.06 * h, 0.10 * h, z0 + 0.01 * h), 'shin.' + side, True)

    bpy.ops.object.mode_set(mode='OBJECT')
    return rig


def _seg_dist(p, a, b):
    ab = b - a
    denom = ab.dot(ab)
    t = 0.0 if denom < 1e-9 else max(0.0, min(1.0, (p - a).dot(ab) / denom))
    return (p - (a + ab * t)).length


def skin(body, rig):
    """Rigid skinning by nearest bone segment, up to three influences per vertex.

    Automatic (heat) weights refuse this mesh: it is a body plus a dozen separate
    garment islands, and the solver reports "failed to find solution for one or
    more bones", which silently exports a model with no skin at all. Distance to
    the bone segments always succeeds, and with two blended influences per vertex
    the joints bend without the crease a single rigid weight would give.
    """
    bones = [(b.name, b.head_local.copy(), b.tail_local.copy())
             for b in rig.data.bones if b.name != 'root']

    for name, _, _ in bones:
        if name not in body.vertex_groups:
            body.vertex_groups.new(name=name)

    mw = body.matrix_world
    for v in body.data.vertices:
        p = mw @ v.co
        d = sorted(((_seg_dist(p, a, b), name) for name, a, b in bones))[:3]
        # Three inverse-square influences instead of two. Two is enough to stop a
        # hard crease, but at a joint that bends far - a hip folding 53 degrees
        # for the sit pose, an elbow at 66 - the surface between the two bones
        # still pinched. A third influence, dropped when it is more than 2.4x
        # farther than the nearest bone, spreads that fold over a wider band.
        ws = [(1.0 / (dd * dd + 1e-6), name) for dd, name in d]
        ws = [(w, n) for i, (w, n) in enumerate(ws) if i == 0 or d[i][0] <= d[0][0] * 2.4]
        tot = sum(w for w, _ in ws)
        for w, n in ws:
            body.vertex_groups[n].add([v.index], w / tot, 'REPLACE')

    # Smooth the weights across joints: nearest-bone weights alone make the lap
    # fold into one blocky mass when the hips rotate a long way, because every
    # vertex around the joint belongs to exactly one bone.
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
    bpy.ops.object.vertex_group_smooth(group_select_mode='ALL', factor=0.70, repeat=8)
    bpy.ops.object.mode_set(mode='OBJECT')

    mod = body.modifiers.new('Armature', 'ARMATURE')
    mod.object = rig
    body.parent = rig


def clip(rig, name, frames, poses):
    """One action from (frame, {bone: (rx, ry, rz) radians}) keyframes."""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    act = bpy.data.actions.new(name)
    rig.animation_data_create()
    rig.animation_data.action = act
    act.use_fake_user = True

    for pb in rig.pose.bones:
        pb.rotation_mode = 'XYZ'

    for frame, pose in poses:
        for pb in rig.pose.bones:
            pb.rotation_euler = (0.0, 0.0, 0.0)
            pb.location = (0.0, 0.0, 0.0)
        for bone_name, rot in pose.items():
            pb = rig.pose.bones.get(bone_name)
            if pb:
                if len(rot) == 4:      # (rx, ry, rz, lift) with a root lift
                    pb.rotation_euler = rot[:3]
                    # Pose-bone location is in BONE space, and every bone in
                    # this rig points straight up, so local Y is world up. The
                    # old (0, 0, lift) put the drop on local Z, which is world
                    # -Y: the sit pose slid the figure 0.36 m backwards while
                    # its hips stayed at standing height, so a "seated" body
                    # hovered 0.33 m above the chair.
                    pb.location = (0.0, rot[3], 0.0)
                else:
                    pb.rotation_euler = rot
        for pb in rig.pose.bones:
            pb.keyframe_insert('rotation_euler', frame=frame)
            pb.keyframe_insert('location', frame=frame)

    act.frame_range  # touch so Blender evaluates the range
    bpy.ops.object.mode_set(mode='OBJECT')
    # park it in its own NLA track so every action exports as its own clip
    track = rig.animation_data.nla_tracks.new()
    track.name = name
    track.strips.new(name, int(act.frame_range[0]), act)
    rig.animation_data.action = None
    return act


def build_clips(rig):
    idle = [
        (1,  {'chest': (0.02, 0, 0), 'head': (0.03, 0, 0)}),
        (30, {'chest': (-0.01, 0, 0), 'head': (-0.02, 0, 0), 'root': (0, 0, 0, -0.008)}),
        (60, {'chest': (0.02, 0, 0), 'head': (0.03, 0, 0)}),
    ]
    walk = []
    for i in range(5):
        f = 1 + i * 6
        s = math.sin(i * math.pi / 2.0)
        c = math.cos(i * math.pi / 2.0)
        walk.append((f, {
            # A 0.55 rad swing tore the hip open: the trousers and the coat
            # skirt are separate shells weighted to different bones, so a large
            # fold pulls them apart and the room shows through. 0.38 rad still
            # reads as a stride at 240 lines without opening the seam.
            'thigh.L': (0.38 * s, 0, 0), 'thigh.R': (-0.38 * s, 0, 0),
            'shin.L': (-0.34 * max(0.0, -s), 0, 0), 'shin.R': (-0.34 * max(0.0, s), 0, 0),
            'upperarm.L': (-0.42 * s, 0, 0), 'upperarm.R': (0.42 * s, 0, 0),
            'forearm.L': (-0.25, 0, 0), 'forearm.R': (-0.25, 0, 0),
            'chest': (0.04, 0, 0.05 * s),
            'root': (0, 0, 0, 0.02 * abs(c)),
        }))
    # A 600-tri body has no separate leg masses, so a full 90-degree hip fold
    # collapses the lap into one blocky lump. The seat pose is therefore a
    # shallow sit (about 55 degrees at the hip) and the chair, couch or desk in
    # front of the figure hides everything below it - which is how a body this
    # coarse reads as seated at gameplay distance.
    sit_pose = {
        'thigh.L': (1.45, 0, 0.09), 'thigh.R': (1.45, 0, -0.09),
        'shin.L': (-1.42, 0, 0), 'shin.R': (-1.42, 0, 0),
        'foot.L': (0.20, 0, 0), 'foot.R': (0.20, 0, 0),
        'spine': (0.12, 0, 0), 'chest': (0.07, 0, 0),
        'upperarm.L': (0.26, 0, -0.10), 'upperarm.R': (0.26, 0, 0.10),
        'forearm.L': (-0.55, 0, 0), 'forearm.R': (-0.55, 0, 0),
        'root': (0, 0, 0, -0.36),
    }
    # Every clip needs at least two keyframes: raylib's animation loader divides
    # by (keyCount - 1) when it converts a channel to a pose, so a single-key
    # channel is a crash, not a still. A held pose is therefore keyed twice.
    sit = [(1, sit_pose), (24, sit_pose)]
    head_pose = {'neck': (0.35, 0, 0), 'head': (0.42, 0, 0), 'spine': (0.08, 0, 0)}
    head_down = [(1, head_pose), (24, head_pose)]
    cry_pose = {
        'neck': (0.30, 0, 0), 'head': (0.45, 0, 0), 'spine': (0.16, 0, 0),
        'chest': (0.12, 0, 0),
        'upperarm.L': (0.55, 0, -0.35), 'upperarm.R': (0.55, 0, 0.35),
        'forearm.L': (-1.15, 0, 0), 'forearm.R': (-1.15, 0, 0),
        'root': (0, 0, 0, -0.05),
    }
    cry = [(1, cry_pose), (24, cry_pose)]
    fall = []
    for i in range(4):
        f = 1 + i * 10
        t = i / 3.0
        fall.append((f, {'root': (-1.45 * t, 0, 0.25 * t, -0.55 * t)}))
    for name, poses in (('Idle', idle), ('Walk', walk), ('Sit', sit),
                        ('HeadDown', head_down), ('Cry', cry), ('Fall', fall)):
        clip(rig, name, 60, poses)


def bake_poses(body, rig, outdir, stem):
    """Freeze each pose into its own static GLB.

    raylib 5.0 cannot load a skinned glTF here: LoadModel segfaults on the file
    before any animation code runs (verified with a one-material base mesh, an
    ACTIONS export and an NLA export). Baking the deformed mesh instead keeps the
    joints - each frame is the mesh with the armature applied - and exports a
    plain GLB the engine already loads.
    """
    import os
    os.makedirs(outdir, exist_ok=True)
    deps = bpy.context.evaluated_depsgraph_get()
    made = 0
    only = os.environ.get('RIG_ONLY', '')
    for track in rig.animation_data.nla_tracks:
        act = track.strips[0].action
        if only and act.name not in only.split(','):
            continue
        rig.animation_data.action = act
        for tr in rig.animation_data.nla_tracks:
            tr.mute = (tr is not track)
        f0 = int(act.frame_range[0])
        f1 = int(act.frame_range[1])
        gens = {'Idle': 2, 'Walk': 4, 'Fall': 3}.get(act.name, 1)
        for g in range(gens):
            f = f0 + int((f1 - f0) * (g / max(1, gens - 1))) if gens > 1 else f0
            bpy.context.scene.frame_set(f)
            ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
            me = bpy.data.meshes.new_from_object(ev)
            ob = bpy.data.objects.new('bake', me)
            bpy.context.scene.collection.objects.link(ob)
            for o in bpy.context.scene.objects:
                o.select_set(o is ob)
            bpy.context.view_layer.objects.active = ob
            path = os.path.join(outdir, '%s__%s%d.glb' % (stem, act.name, g))
            bpy.ops.export_scene.gltf(filepath=path, export_format='GLB',
                                      export_animations=False, use_selection=True,
                                      export_yup=True, export_apply=True)
            bpy.data.objects.remove(ob, do_unlink=True)
            made += 1
            print('BAKED', path)
    return made


def export(path):
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format='GLB',
        export_animations=True,
        export_animation_mode=__import__('os').environ.get('RIG_ANIM_MODE', 'ACTIONS'),
        export_nla_strips=True,
        export_skins=True,
        export_apply=False,
        export_yup=True,
        # raylib 5.0 only reads LINEAR animation channels: any channel it sees
        # with STEP interpolation is dropped, which left framePoses translations
        # at (0,0,0) and skinned the whole cast into a 0.5 m blob (bindPose is
        # read separately, so the rest pose still looked right). Forcing a
        # sample on every frame plus no key optimisation makes the exporter
        # write LINEAR T/R/S for all 20 bones, which is what raylib evaluates.
        export_force_sampling=True,
        export_optimize_animation_size=False,
        export_optimize_animation_keep_anim_armature=True,
        export_frame_step=1,
    )


def main():
    args = sys.argv[sys.argv.index('--') + 1:]
    src, dst = args[0], args[1]
    clear_scene()
    body = import_glb(src)
    lo, hi, h = measure(body)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    lo, hi, h = measure(body)
    rig = build_armature(h, lo)
    skin(body, rig)
    build_clips(rig)
    mode = args[2] if len(args) > 2 else ''
    if mode == '--bake':
        import os
        stem = os.path.splitext(os.path.basename(dst))[0]
        outdir = os.path.dirname(dst)
        made = bake_poses(body, rig, outdir, stem)
        print('BAKED_TOTAL', made)
    else:
        export(dst)
    print('RIGGED %s bones=%d actions=%d height=%.2f' %
          (dst, len(rig.data.bones), len(bpy.data.actions), h))


main()
