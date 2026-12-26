"""Rig maths for the WARDEN enemy animation set: weapon-driven hands, torso-carried guns.

Same conventions as Sentinel's set (see `sentinel_anim_rig`): everything works in Blender armature
space, +Z up, the character faces -Y, its left is +X, units are metres and degrees.

The WARDEN cast holds a rifle, a heavy gun or a marksman rifle in both hands, so unlike Sentinel the
arms are not posed by hand: a clip says where the *weapon* sits in chest space and where it points,
and both hands are solved off the weapon's own grip sockets (`Grip`, `Grip_Support`, `Mag_Socket`).
That is what keeps the gun in the fist through every clip, including the reload, where the left hand
follows the magazine out of the well and back in.

Sockets come from the weapon .glb markers (see `art/scripts/enemies/en_weapons.py`): the weapon's
local frame is origin at `Grip`, bore along -Y, up +Z.
"""

import math

import numpy as np

from sentinel_anim_rig import (  # noqa: F401  (re-exported for the catalogue and the builds)
    DEG,
    FPS,
    Body,
    Foot,
    clamp,
    clamp_reach,
    curl_fingers,
    ease,
    ease_out,
    frame,
    lerp,
    mat_to_quat,
    norm,
    project,
    quat_to_mat,
    rx,
    ry,
    rz,
    smooth,
    vec,
    vlerp,
)
from sentinel_anim_rig import Poser  # noqa: F401

# --- weapon sockets -----------------------------------------------------------

# Hand frames in weapon space. A hand's bone frame is X = Y x Z, Y along the fingers, Z out of the
# back of the hand (so the palm normal is -Z). Each socket below is the weapon frame expressed in
# the hand's coordinates: `weapon = hand @ inv(socket)`.
#
#   Grip (right)     fist wraps the pistol grip: fingers point at the muzzle, palm to the body's left
#   Grip_Support(L)  support hand under the fore-end: fingers point forward, palm up
#   Mag_Socket (L)   hand on the magazine: fingers down the mag, palm to the rear
def _rot(x_axis, y_axis, z_axis, origin):
    m = np.eye(4)
    m[:3, 0] = vec(x_axis)
    m[:3, 1] = vec(y_axis)
    m[:3, 2] = vec(z_axis)
    m[:3, 3] = vec(origin)
    return m


def _socket(axes, socket, palm=(0.0, 0.050, 0.0)):
    """Weapon-in-hand transform: the weapon frame in the hand's coordinates, `socket` in the palm.

    The hand's origin is the wrist, its +Y runs down the fingers and its +Z out of the back of the
    hand, so a palm point is ~5 cm along +Y. Placing a socket rather than the origin in the palm is
    what puts the support hand on the fore-end instead of on the pistol grip.
    """
    rot = np.column_stack([vec(a) for a in axes])
    return _rot(axes[0], axes[1], axes[2], vec(palm) - rot @ vec(socket))


GRIP_R = _socket(((0.0, 0.0, -1.0), (0.0, -1.0, 0.0), (-1.0, 0.0, 0.0)), (0.0, 0.0, 0.0))
# The support hand used to sit short of the fore-end's marker to fit the WARDEN's short arms.
# The grip contract now solves it onto the weapon's own `Grip_Support` marker and lets the
# feasibility slide move the weapon instead (see `apply_warden`).
DEFAULT_SUPPORT = 0.125


def support_grip(distance=None):
    d = DEFAULT_SUPPORT if distance is None else distance
    return _socket(((1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, -1.0)), (0.0, -d, 0.010))


GRIP_L = support_grip()
GRIP_BOTH_L = _socket(((1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, -1.0)), (0.012, 0.010, 0.0))
MAG_L = _socket(((-1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, -1.0, 0.0)), (0.0, 0.030, -0.048))

# Socket positions in weapon space (mirrors the markers the weapon build exports).
# Marker positions read out of the shipped weapon .glb files: `Grip` is the origin, the bore runs
# -Y, +Z is up. Each archetype's own weapon has its own fore-end and magazine markers.
SOCKET_MAG = np.array([0.0, -0.055, -0.028])
MUZZLE_Z = 0.030
WEAPON_MARKERS = {
    "scout": {
        "Grip": np.array([0.0, 0.0, 0.0]),
        "Grip_Support": np.array([0.0, -0.260, 0.030]),
        "Mag_Socket": np.array([0.0, -0.055, -0.028]),
        "Muzzle": np.array([0.0, -0.613, 0.030]),
    },
    "gunner": {
        "Grip": np.array([0.0, 0.0, 0.0]),
        "Grip_Support": np.array([0.0, -0.330, -0.004]),
        "Mag_Socket": np.array([0.0, -0.060, -0.024]),
        "Muzzle": np.array([0.0, -0.602, 0.056]),
    },
    "marksman": {
        "Grip": np.array([0.0, 0.0, 0.0]),
        "Grip_Support": np.array([0.0, -0.370, 0.030]),
        "Mag_Socket": np.array([0.0, -0.075, -0.020]),
        "Muzzle": np.array([0.0, -0.814, 0.052]),
    },
}
WEAPON_MARKERS["id_officer"] = WEAPON_MARKERS["scout"]

# The handle a hand closes on at each marker: (frame in weapon space, (half-thickness, half-width)).
# The frame's Z is the handle's long axis, Y the side the back of the hand faces. The sections are
# the modelled cross-sections: the pistol grip 52 x 40 mm, the handguard 62 x 58 mm (pump 86 x
# 62 mm, marksman barrel sleeve 60 x 50 mm), the magazine 40 x 62 mm.
GRIP_SECTION = (0.026, 0.020)
SUPPORT_SECTION = {"scout": (0.031, 0.029), "gunner": (0.043, 0.031),
                   "marksman": (0.030, 0.025), "id_officer": (0.031, 0.029)}
MAG_SECTION = (0.020, 0.031)
# The hand's grip point sits 55 mm down the palm; the grip/fore-end/mag markers are where the
# fist closes, and `hilt_in_hand` from `grip_solve` is the same heel->web contract the sword uses.
HILT_IN_HAND = {}
SOCKET_GRIP = {}
SOCKET_SUPPORT = {}
SOCKET_MAG_HAND = {}


def _handle_frame(origin, axis, bow):
    z = norm(vec(axis))
    y = norm(project(vec(bow), z))
    x = np.cross(y, z)
    return frame(x, y, z, vec(origin))


def grip_handle(arch):
    """Weapon-space handle frame for the firing hand at `Grip`: Z up the grip, back of hand right."""
    return _handle_frame(WEAPON_MARKERS[arch]["Grip"], (0.0, 0.0, 1.0), (-1.0, 0.0, 0.0))


def support_handle(arch):
    """Weapon-space handle frame for the support hand at `Grip_Support`."""
    return _handle_frame(WEAPON_MARKERS[arch]["Grip_Support"], (0.0, -1.0, 0.0), (0.0, 0.0, -1.0))


def mag_handle(arch, t=0.0):
    """Weapon-space handle frame for the support hand on the magazine at reload phase `t`."""
    origin = WEAPON_MARKERS[arch]["Mag_Socket"] + np.array([0.0, 0.030 * clamp(t), -0.145 * clamp(t)])
    return _handle_frame(origin, (0.0, 0.0, 1.0), (0.0, -1.0, 0.0))


def _hand_socket(handle, side):
    """The weapon-in-hand transform for a hand closing on `handle` (mirrors `hand_from_socket`)."""
    from grip_solve import hilt_in_hand

    return hilt_in_hand(side) @ np.linalg.inv(handle)


def warden_hilt(side, section):
    """`grip_solve.hilt_in_hand` with the palm offset opened for this weapon's handle thickness.

    The sword's hilt sits 38 mm into the palm for an 11-12 mm radius; a 30 mm handguard needs the
    palm that much further off its axis or the knuckles and thumb root start inside the steel.
    """
    from grip_solve import hilt_in_hand

    H = hilt_in_hand(side).copy()
    extra = max(max(section) - 0.0125, 0.0) + 0.008
    H[2, 3] -= extra
    return H


def _box_world(center, half, rot=None):
    m = np.eye(4)
    if rot is not None:
        m[:3, :3] = rot
    m[:3, 3] = vec(center)
    return m


# The weapon solids the grip gate measures a finger against: the pistol grip, the fore-end the
# support hand wraps, and the magazine it takes out. (frame in weapon space, half extents, label).
GRIP_BOX = {
    "scout": (_box_world((0.0, 0.0, -0.020), (0.020, 0.026, 0.055), None), (0.020, 0.026, 0.055)),
    "gunner": (_box_world((0.0, 0.0, -0.022), (0.022, 0.028, 0.058), None), (0.022, 0.028, 0.058)),
    "marksman": (_box_world((0.0, 0.0, -0.020), (0.020, 0.026, 0.055), None), (0.020, 0.026, 0.055)),
}
GRIP_BOX["id_officer"] = GRIP_BOX["scout"]
SUPPORT_BOX = {
    "scout": (_box_world((0.0, -0.260, 0.030), (0.031, 0.110, 0.029)), (0.031, 0.110, 0.029)),
    "gunner": (_box_world((0.0, -0.330, -0.004), (0.043, 0.055, 0.031)), (0.043, 0.055, 0.031)),
    "marksman": (_box_world((0.0, -0.370, 0.030), (0.030, 0.095, 0.026)), (0.030, 0.095, 0.026)),
}
SUPPORT_BOX["id_officer"] = SUPPORT_BOX["scout"]
MAG_BOX_REL = (_box_world((0.0, 0.0, -0.067), (0.020, 0.031, 0.065), None),
               (0.020, 0.031, 0.065))


def weapon_boxes(arch, mag_t=0.0):
    """The solids this archetype's weapon presents at reload phase `mag_t`, in weapon space."""
    off = np.eye(4)
    off[:3, 3] = (WEAPON_MARKERS[arch]["Mag_Socket"] + np.array(
        [0.0, 0.030 * clamp(mag_t), -0.145 * clamp(mag_t)]))
    return [
        (GRIP_BOX[arch][0], GRIP_BOX[arch][1], "pistol grip"),
        (SUPPORT_BOX[arch][0], SUPPORT_BOX[arch][1], "fore-end"),
        (off @ MAG_BOX_REL[0], MAG_BOX_REL[1], "magazine"),
    ]


def weapon_matrix(pos, aim, up, scale=1.0):
    """Weapon world matrix from a grip point, a muzzle direction and the weapon's up."""
    y_w = -norm(vec(aim))
    z_w = vec(up) - y_w * float(np.dot(vec(up), y_w))
    if np.linalg.norm(z_w) < 1e-6:
        z_w = np.array([0.0, 0.0, 1.0]) - y_w * y_w[2]
    z_w = norm(z_w)
    x_w = np.cross(y_w, z_w)
    return frame(norm(x_w), y_w, norm(z_w), vec(pos) * scale)


def hand_from_socket(weapon_world, socket):
    """Hand bone world matrix that puts the given socket in the fist."""
    return weapon_world @ np.linalg.inv(socket)


# --- body ---------------------------------------------------------------------


class WBody(Body):
    """A frame of WARDEN animation: the shared Body plus the gun it is carrying."""

    def __init__(self, scale=1.0, arch="scout"):
        super().__init__()
        self.scale = scale
        self.arch = arch
        self.weapon = None          # (pos, aim, up) in upright-torso body space
        self.left_mode = "support"  # support | grip | mag | free | none
        self.mag = 0.0              # 0 = seated in the well, 1 = out and down in the left hand
        self.free_left = None       # (pos, fingers, palm) in armature space
        self.grip_r = 0.9
        self.grip_l = 0.85
        self.thumb_r = 0.75
        self.thumb_l = 0.6
        self.elbow_r = np.array([-0.45, 1.0, -0.35])
        self.elbow_l = np.array([0.55, 0.55, -0.75])
        self.reach_error = {"L": 0.0, "R": 0.0}
        self.fit_shift = 0.0         # metres the weapon had to be pulled in to stay in both hands
        self.wrist = {"L": np.zeros(3), "R": np.zeros(3)}
        self.hilt = {"L": None, "R": None}
        self.free_error = 0.0
        self.residual = {}
        self.markers = {}
        self.weapon_world = None


_chest_inv = {}


def chest_inv(rig):
    key = id(rig)
    m = _chest_inv.get(key)
    if m is None:
        m = np.linalg.inv(rig.rest["Chest"])
        _chest_inv[key] = m
    return m


SPINE_WEIGHTS = (0.34, 0.36, 0.30)


def _limb_names(side):
    pre = "Left" if side == "L" else "Right"
    return "%sUpperLeg" % pre, "%sLowerLeg" % pre, "%sFoot" % pre, "%sToes" % pre


def _arm_names(side):
    pre = "Left" if side == "L" else "Right"
    return "%sUpperArm" % pre, "%sLowerArm" % pre, "%sHand" % pre


def apply_warden(poser, rig, body):
    """Turn a WBody into bone transforms: torso, legs, then the gun and both hands off it."""
    poser.reset()
    s = body.scale

    hips_name = "Hips"
    hr = rz(body.hips[2]) @ ry(body.hips[1]) @ rx(body.hips[0])
    w = np.eye(4)
    w[:3, :3] = hr @ rig.rest[hips_name][:3, :3]
    w[:3, 3] = rig.rest[hips_name][:3, 3] + vec(body.hips_off) * s
    poser.set_world(hips_name, w)

    for i, name in enumerate(("Spine", "Chest", "UpperChest")):
        p, r, y = body.spine
        cp, cr, cy = body.chest_extra
        wt = SPINE_WEIGHTS[i]
        extra = (cp, cr, cy) if i == 2 else (0.0, 0.0, 0.0)
        poser.rotate_about_head(name, rx(p * wt + extra[0]) @ ry(r * wt + extra[1]) @ rz(y * wt + extra[2]))

    for name, lift in (("LeftShoulder", body.shoulders[0]), ("RightShoulder", body.shoulders[1])):
        if abs(lift) > 1e-6:
            side = 1.0 if name.startswith("Left") else -1.0
            poser.rotate_about_head(name, rz(-lift * 2.2 * side))

    for side in ("L", "R"):
        side_sign = 1.0 if side == "L" else -1.0
        upper, lower, foot_b, toes = _limb_names(side)
        f = body.foot[side]
        pole = np.array([0.30 * side_sign, -1.0, 0.0])
        poser.ik2(upper, lower, clamp_reach(poser, rig, upper, lower, f.pos, 0.99), pole,
                  twist=rig.axis(upper, 0))
        ankle = poser.head(lower) + norm(poser.world(lower)[:3, 1]) * rig.length.get(lower, 0.0)
        poser.foot_frame(foot_b, ankle, f.yaw, f.pitch, f.roll)
        if abs(f.toe) > 1e-6:
            poser.bend(toes, pitch=f.toe)

    # the gun rides the chest, so leaning and breathing carry it the way a held rifle does
    weapon_world = None
    if body.weapon is not None:
        arch = body.arch
        pos, aim, up = body.weapon
        pos = vec(pos) * s
        chest_world = poser.world("Chest")
        rot_arm = chest_world[:3, :3] @ chest_inv(rig)[:3, :3]
        M_r = grip_handle(arch)
        H_r = warden_hilt("R", GRIP_SECTION)
        S_r = H_r @ np.linalg.inv(M_r)
        for _ in range(24):
            weapon_world = chest_world @ (chest_inv(rig) @ weapon_matrix(pos / s, aim, up, s))
            hand_r = weapon_world @ S_r
            _place_arm(poser, rig, body, "R", hand_r, body.elbow_r, body.grip_r, body.thumb_r,
                       grip_section=GRIP_SECTION)
            rr = (poser.head("RightHand") - hand_r[:3, 3]).copy()
            # the gun follows the firing hand it is actually in; any shortfall is recorded in
            # `reach_error` and the feasibility slide below gives the hand its reach back
            weapon_world = poser.world("RightHand") @ H_r @ np.linalg.inv(M_r)
            _place_left(poser, rig, body, weapon_world)
            err = body.reach_error["R"]
            if body.left_mode in ("support", "grip", "mag"):
                err = max(err, body.reach_error["L"])
            if err <= 0.0012:
                break
            # shift the weapon by the mean unreachable residual so the hand reaches its marker
            need = [rr] if body.reach_error["R"] > 0.0012 else []
            if body.left_mode in ("support", "grip", "mag") and body.reach_error["L"] > 0.0012:
                need.append(body.residual["L"])
            if not need:
                break
            delta = sum(need) / len(need)
            pos = pos + rot_arm.T @ delta
            body.fit_shift += float(np.linalg.norm(delta))
        body.markers = {
            "Grip": weapon_world @ M_r,
            "Grip_Support": weapon_world @ support_handle(arch),
            "Mag_Socket": weapon_world @ mag_handle(arch, body.mag),
        }
        body.weapon_world = weapon_world
    else:
        _place_left(poser, rig, body, None)

    poser.rotate_about_head("Neck", rx(body.neck[0]) @ ry(body.neck[1]) @ rz(body.neck[2]))
    poser.rotate_about_head("Head", rx(body.head[0]) @ ry(body.head[1]) @ rz(body.head[2]))
    return poser


def _place_arm(poser, rig, body, side, hand_matrix, elbow, grip, thumb, grip_section=None):
    upper, lower, hand_b = _arm_names(side)
    target = clamp_reach(poser, rig, upper, lower, hand_matrix[:3, 3], 0.985)
    poser.ik2(upper, lower, target, elbow, twist=rig.axis(upper, 1))
    wrist = poser.head(lower) + norm(poser.world(lower)[:3, 1]) * rig.length.get(lower, 0.0)
    out = hand_matrix.copy()
    out[:3, 3] = wrist
    body.reach_error[side] = float(np.linalg.norm(hand_matrix[:3, 3] - wrist))
    body.residual = getattr(body, "residual", {})
    body.residual[side] = wrist - hand_matrix[:3, 3]
    body.wrist[side] = wrist
    poser.set_world(hand_b, out)
    if grip_section is not None:
        from grip_solve import grasp

        wrap_section = (grip_section[0] + 0.004, grip_section[1] + 0.004)
        grasp(poser, rig, side, out @ warden_hilt(side, grip_section), wrap=min(grip, 1.0),
              thumb_wrap=thumb, section=wrap_section)
    else:
        curl_fingers(poser, side, grip, thumb)
    return out


def _place_left(poser, rig, body, weapon_world):
    if body.left_mode == "none":
        return
    if body.left_mode == "free" and body.free_left is not None:
        pos, fingers, palm = body.free_left
        hand = poser.hand_frame(vec(pos) * body.scale, fingers, palm)
        _place_arm(poser, rig, body, "L", hand, body.elbow_l, body.grip_l, body.thumb_l)
        body.free_error = body.reach_error["L"]
        return
    if weapon_world is None:
        return
    if body.left_mode == "mag":
        M = mag_handle(body.arch, body.mag)
        section = MAG_SECTION
    elif body.left_mode == "grip":
        M = grip_handle(body.arch)
        section = GRIP_SECTION
    else:
        M = support_handle(body.arch)
        section = SUPPORT_SECTION[body.arch]
    hand = weapon_world @ M @ np.linalg.inv(warden_hilt("L", section))
    _place_arm(poser, rig, body, "L", hand, body.elbow_l, body.grip_l, body.thumb_l,
               grip_section=section)


def _mag_socket(t):
    """Where the left hand holds the magazine: seated, out of the well, or on its way back in."""
    m = np.eye(4)
    m[:3, 0] = (-1.0, 0.0, 0.0)
    m[:3, 1] = (0.0, 0.0, -1.0)
    m[:3, 2] = (0.0, -1.0, 0.0)
    t = clamp(t)
    m[:3, 3] = SOCKET_MAG + np.array([0.0, 0.050 * t, -0.105 * t])
    return m


def mag_transform(t):
    """Magazine frame relative to the weapon for a reload: seated at t = 0, out at t = 1."""
    out = np.eye(4)
    out[:3, 3] = SOCKET_MAG + np.array([0.0, 0.030 * clamp(t), -0.145 * clamp(t)])
    return out


# --- foot helpers -------------------------------------------------------------

SOLE = np.array([[0.075, -0.23], [-0.075, -0.23], [-0.19, -0.23], [0.06, -0.20]])


def ankle_height(pitch):
    """Ankle height that keeps the lowest sole corner on z = 0 for a foot pitched by `pitch`."""
    p = pitch * DEG
    best = 0.0
    for y, z in SOLE:
        best = max(best, -(y * math.sin(p) + z * math.cos(p)))
    return best


def foot_target(side, x, y, pitch=0.0, lift=0.0, yaw=4.0, toe=0.0):
    f = Foot(side)
    f.pos = np.array([x, y, ankle_height(pitch) + lift])
    f.pitch = pitch
    f.yaw = yaw * (1.0 if side == "L" else -1.0)
    f.toe = toe
    return f
