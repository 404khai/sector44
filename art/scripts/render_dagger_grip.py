"""Close-up proof renders of the Neuromancer's dagger grip, straight from the built blend.

    blender -b art/blender/neuromancer_animations.blend --python art/scripts/render_dagger_grip.py -- \
        --out renders/CAPY-64/dagger_raw --clips Neuromancer_Dagger_Idle --frames 0 \
        --views hand45,side --width 640 --height 640

The dagger object is the same `dagger.glb` the engine attaches to `RightHand` through
`neuromancer_anim_rig.dagger_grip("R")`, so the picture shows the grip the runtime draws.
"""

import argparse
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import neuromancer_anim_rig as NM  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
DAGGER_GLB = os.path.join(ROOT, "game/assets/weapons/dagger/dagger.glb")

# view name: world direction from the grip toward the camera
VIEWS = {
    "hand45": (-0.55, -0.75, 0.36),
    "side": (-0.92, -0.25, 0.30),
    "top": (-0.35, -0.55, 0.76),
    "front": (-0.05, -0.99, 0.12),
}


def _mat(m):
    return Matrix([[float(m[i][j]) for j in range(4)] for i in range(4)])


def setup(scene, res, samples=16):
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = samples
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.03, 0.036, 0.045, 1.0)
        bg.inputs[1].default_value = 1.0
    if "Cam_Grip" not in bpy.data.objects:
        data = bpy.data.cameras.new("Cam_Grip")
        data.lens = 85.0
        cam = bpy.data.objects.new("Cam_Grip", data)
        bpy.context.scene.collection.objects.link(cam)
    for name, energy, loc, rot in (
            ("Light_KeyGrip", 650.0, (-1.4, -1.8, 2.4), (46, 0, -32)),
            ("Light_RimGrip", 380.0, (1.8, 1.4, 2.2), (62, 0, 132))):
        if name not in bpy.data.objects:
            light = bpy.data.lights.new(name, "AREA")
            light.energy = energy
            light.size = 1.8
            obj = bpy.data.objects.new(name, light)
            obj.location = loc
            obj.rotation_euler = tuple(math.radians(a) for a in rot)
            bpy.context.scene.collection.objects.link(obj)
    cam = bpy.data.objects["Cam_Grip"]
    scene.camera = cam
    return cam


def aim(cam, target, direction, dist=0.62):
    view = np.asarray(direction, float)
    pos = np.asarray(target, float) + view / np.linalg.norm(view) * dist
    cam.location = Vector(pos)
    cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/dagger-grip")
    ap.add_argument("--clips", default="Neuromancer_Dagger_Idle")
    ap.add_argument("--frames", default="0")
    ap.add_argument("--views", default="hand45")
    ap.add_argument("--width", default="640")
    ap.add_argument("--height", default="640")
    ap.add_argument("--samples", default="12")
    args = ap.parse_args(argv)

    scene = bpy.context.scene
    cam = setup(scene, (int(args.width), int(args.height)), int(args.samples))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    if bpy.data.objects.get("Dagger") is None:
        bpy.ops.import_scene.gltf(filepath=DAGGER_GLB)
    dagger = bpy.data.objects["Dagger"]
    os.makedirs(args.out, exist_ok=True)
    grip_rel = _mat(NM.dagger_grip("R"))
    grip_local = Vector(NM.DAGGER_GRIP_ORIGIN)

    for clip in [c.strip() for c in args.clips.split(",") if c.strip()]:
        action = bpy.data.actions.get(clip)
        if action is None:
            print("missing action", clip)
            continue
        arm.animation_data.action = action
        if hasattr(arm.animation_data, "action_slot") and action.slots:
            arm.animation_data.action_slot = action.slots[0]
        start, end = int(action.frame_start), int(action.frame_end)
        for f in [int(x) for x in args.frames.split(",") if x.strip()]:
            ff = start + min(max(f, 0), max(end - start, 0))
            scene.frame_set(ff)
            bpy.context.view_layer.update()
            hand = _mat(arm.matrix_world @ arm.pose.bones["RightHand"].matrix)
            world = hand @ grip_rel
            dagger.matrix_world = _mat(world)
            bpy.context.view_layer.update()
            target = np.array(world)[:3, :3] @ np.array(grip_local) + np.array(world)[:3, 3]
            for view in [v.strip() for v in args.views.split(",") if v.strip()]:
                aim(cam, target, VIEWS[view])
                bpy.context.view_layer.update()
                scene.render.filepath = os.path.join(
                    args.out, "%s_%s_%02d.png" % (clip, view, ff))
                bpy.ops.render.render(write_still=True)
            print("rendered", clip, ff)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
