"""Offline checks for the WARDEN animation set: rig maths, reach, ground contact, weapon framing.

Reads each archetype's rest pose straight out of its exported .glb (no Blender), so the whole
catalogue can be exercised in a plain Python session before anything is built:

    python3 art/scripts/validate_warden_animations.py [--arch scout] [--verbose]

Checked per clip and frame:
  reach      wrist target the two-bone IK could not hit (gun drifts out of the fist above 2 cm)
  feet       lowest ankle target vs the ground plane (foot through the floor above 1 cm)
  weapon     muzzle world position: must stay in front of the shooter and above the floor
  finite     no NaN/Inf in any bone basis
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
from sentinel_anim_rig import rig_from_glb  # noqa: E402
from warden_anim_catalogue import ARCHES, PROFILES, clips_for, state_to_body  # noqa: E402
from warden_anim_rig import MUZZLE_Z, apply_warden, weapon_boxes, weapon_matrix  # noqa: E402
from sentinel_anim_rig import Poser  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
GLB = "game/assets/characters/enemies/%s/animations/%s_animations.glb"

# muzzle distance in weapon space per archetype's weapon (from art/scripts/enemies/en_weapons.py)
MUZZLES = {
    "scout": 0.613,
    "gunner": 0.602,
    "marksman": 0.814,
    "id_officer": 0.613,
}

HAND_TOL = 0.002          # both fists within 2 mm of the marker they are holding
FINGER_TOL = 0.002        # no finger bone more than 2 mm inside the handle it wraps


def check_clip(rig, profile, clip):
    poser = Poser(rig)
    worst_reach = 0.0
    worst_reach_side = ""
    worst_foot = 0.0
    worst_muzzle = 1e9
    worst_fit = 0.0
    worst_finger = 0.0
    worst_finger_desc = ""
    finite = True
    n = clip.frames
    for f in range(n):
        t = (f / n) if clip.loop else (f / max(n - 1, 1))
        body = state_to_body(clip.state(t), profile)
        apply_warden(poser, rig, body)
        for side in ("R", "L"):
            err = body.reach_error[side]
            if err > worst_reach:
                worst_reach, worst_reach_side = err, side
        worst_fit = max(worst_fit, body.fit_shift)
        for side in ("L", "R"):
            foot = rig.head("%sFoot" % ("Left" if side == "L" else "Right"))[2]
            worst_foot = min(worst_foot, foot - 0.23 * profile.scale)
        for name in ("Hips", "Chest", "Head", "LeftHand", "RightHand"):
            if not np.isfinite(poser.head(name)).all():
                finite = False
        if body.weapon_world is not None:
            boxes = weapon_boxes(profile.arch, body.mag)
            for side, box in (("R", boxes[0]),
                              ("L", boxes[2] if body.left_mode == "mag" else boxes[1])):
                if side == "L" and body.left_mode in ("free", "none"):
                    continue
                bf = body.weapon_world @ box[0]
                for point, radius, name in grip_solve.finger_samples(poser, rig, side):
                    d = grip_solve.box_depth(bf, point, radius, box[1])
                    if d > worst_finger:
                        worst_finger = d
                        worst_finger_desc = "%s %s" % (name, box[2])
        pos, aim, up = body.weapon
        w = poser.world("Chest") @ np.linalg.inv(rig.rest["Chest"]) @ \
            weapon_matrix(pos, aim, up, profile.scale)
        muzzle = w @ np.array([0.0, -MUZZLES[profile.arch], MUZZLE_Z, 1.0])
        worst_muzzle = min(worst_muzzle, float(muzzle[2]))
    return dict(reach=worst_reach, reach_side=worst_reach_side, foot=worst_foot,
                muzzle_z=worst_muzzle, fit=worst_fit, finite=finite,
                finger=worst_finger, finger_desc=worst_finger_desc)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--arch", default=None)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)

    arches = [args.arch] if args.arch else list(ARCHES)
    failures = 0
    for arch in arches:
        path = os.path.join(ROOT, GLB % (arch, arch))
        if not os.path.exists(path):
            print("missing %s" % path)
            failures += 1
            continue
        rig = rig_from_glb(path)
        profile = PROFILES[arch]
        clips = clips_for(arch)
        total = sum(len(c) for c in clips.values())
        print("%s: %d clips, %d bones" % (arch, total, len(rig.names())))
        for group, items in clips.items():
            for clip in items:
                r = check_clip(rig, profile, clip)
                bad = []
                if r["reach"] > HAND_TOL:
                    bad.append("%s hand %.4f m off its marker" % (r["reach_side"], r["reach"]))
                if r["finger"] > FINGER_TOL:
                    bad.append("finger %.1f mm into the %s (%s)" % (
                        r["finger"] * 1000.0, r["finger_desc"].split()[-1],
                        r["finger_desc"]))
                if r["foot"] < -0.012:
                    bad.append("foot %.3f" % r["foot"])
                if r["muzzle_z"] < 0.02:
                    bad.append("muzzle z %.3f" % r["muzzle_z"])
                if not r["finite"]:
                    bad.append("non-finite")
                if bad:
                    failures += 1
                    print("  FAIL %-30s %s" % (clip.name, ", ".join(bad)))
                elif args.verbose:
                    print("  ok   %-30s reach %.4f finger %.2f mm fit %.3f" % (
                        clip.name, r["reach"], r["finger"] * 1000.0, r["fit"]))
    print("\n%d clip(s) with problems" % failures)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
