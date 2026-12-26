"""Offline checks for the Neuromancer's dagger grip, no Blender required.

    python3 art/scripts/validate_neuromancer_animations.py [--verbose]

For every clip whose right hand holds the dagger, every frame:
  grip      the hand's grip point sits on the dagger's `Grip` marker inside 2 mm (the authored
            wrist target was reachable, so the arm is not dragging the blade with it)
  fingers   no finger bone is more than 2 mm inside the modelled revolver-style handle
  guard     the bolster and guard ring stay clear of the wrist and forearm
  forearm   in the carry (Dagger_Walk/Jog, Crouch_Dagger) the blade line matches the forearm
"""

import argparse
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import grip_solve  # noqa: E402
from neuromancer_anim_catalogue import all_clips, state_to_body  # noqa: E402
from neuromancer_anim_rig import (  # noqa: E402
    DAGGER_HANDLE,
    Poser,
    apply_body,
    dagger_hilt_in_hand,
    dagger_world,
    frame,
    rig_from_glb,
)

ROOT = os.path.dirname(os.path.dirname(HERE))
GLB = os.path.join(ROOT, "game/assets/characters/neuromancer/animations/neuromancer_animations.glb")

HAND_TOL = 0.002
FINGER_TOL = 0.002
GUARD_TOL = 0.001
ALIGN_TOL = 5.0

GRIP_BOX = frame(np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]),
                 np.array([0.0, 0.0, 1.0]), np.array([0.0, -0.014, -0.022]))
GRIP_HALF = (0.0145, 0.038, 0.020)
GUARD_BOX = frame(np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]),
                  np.array([0.0, 0.0, 1.0]), np.array([0.0, -0.044, 0.0]))
GUARD_HALF = (0.021, 0.016, 0.018)


def check_clip(rig, clip):
    worst = dict(reach=0.0, finger=0.0, guard=0.0, align=0.0, finite=True)
    info = dict(reach=None, finger=None, guard=None, align=None, frames=0)
    H = dagger_hilt_in_hand("R")
    n = clip.frames
    for f in range(n):
        t = (f / n) if clip.loop else (f / max(n - 1, 1))
        body = state_to_body(clip.state(t))
        if body.dagger_grip <= 0.0:
            continue
        poser = apply_body(Poser(rig), rig, body)
        info["frames"] += 1
        if not np.isfinite(poser.head("RightHand")).all():
            worst["finite"] = False
        reach = float(np.linalg.norm(body.hand["R"].pos - poser.head("RightHand")))
        if reach > worst["reach"]:
            worst["reach"] = reach
            info["reach"] = f
        dw = dagger_world(poser)
        gbox = dw @ GRIP_BOX
        for point, radius, name in grip_solve.finger_samples(poser, rig, "R"):
            d = grip_solve.box_depth(gbox, point, radius, GRIP_HALF)
            if d > worst["finger"]:
                worst["finger"] = d
                info["finger"] = "%s f%d" % (name, f)
        guard = dw @ GUARD_BOX
        for name in ("RightHand", "RightLowerArm"):
            d = grip_solve.box_depth(guard, poser.head(name), 0.030, GUARD_HALF)
            if d > worst["guard"]:
                worst["guard"] = d
                info["guard"] = "%s f%d" % (name, f)
        if body.dagger_forearm > 0.0:
            hilt = poser.world("RightHand") @ H
            blade = hilt[:3, 2]
            fore = poser.wrist("R") - poser.head("RightLowerArm")
            fore = fore / max(float(np.linalg.norm(fore)), 1e-9)
            ang = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(blade, fore))))))
            if ang > worst["align"]:
                worst["align"] = ang
                info["align"] = f
    worst["info"] = info
    return worst


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)
    rig = rig_from_glb(GLB)
    failures = 0
    checked = 0
    for clip in [c for group in all_clips().values() for c in group]:
        r = check_clip(rig, clip)
        if r["info"]["frames"] == 0:
            continue
        checked += 1
        bad = []
        if r["reach"] > HAND_TOL:
            bad.append("hand %.1f mm off Grip @f%s" % (r["reach"] * 1000, r["info"]["reach"]))
        if r["finger"] > FINGER_TOL:
            bad.append("finger %.1f mm into handle (%s)" % (r["finger"] * 1000, r["info"]["finger"]))
        if r["guard"] > GUARD_TOL:
            bad.append("guard %.1f mm into %s" % (r["guard"] * 1000, r["info"]["guard"]))
        if r["align"] > ALIGN_TOL:
            bad.append("blade %.1f deg off forearm @f%s" % (r["align"], r["info"]["align"]))
        if not r["finite"]:
            bad.append("non-finite")
        if bad:
            failures += 1
            print("  FAIL %-32s %s" % (clip.name, ", ".join(bad)))
        elif args.verbose:
            print("  ok   %-32s hand %.2f mm finger %.2f mm guard %.2f mm align %.1f deg"
                  % (clip.name, r["reach"] * 1000, r["finger"] * 1000,
                     r["guard"] * 1000, r["align"]))
    print("\n%d dagger clip(s) checked, %d with problems" % (checked, failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
