from dataclasses import dataclass, field
import math

# =====================================================
# PALETTE
# =====================================================

SKIN = (0.76, 0.54, 0.38)
SKIN_DARK = (0.64, 0.43, 0.29)
HAIR = (0.18, 0.12, 0.08)
EYE = (0.08, 0.07, 0.07)

LEATHER = (0.38, 0.24, 0.14)
LEATHER_DARK = (0.26, 0.16, 0.09)
FUR = (0.58, 0.50, 0.38)

WOOD = (0.42, 0.27, 0.15)
STONE = (0.48, 0.50, 0.52)
BINDING = (0.72, 0.62, 0.42)


# =====================================================
# POSE DATACLASSES
# =====================================================

@dataclass
class LimbPose:
    upper_pitch: float = 0.0
    upper_roll: float = 0.0
    lower_pitch: float = 0.0


@dataclass
class WarriorPose:
    root: tuple = (0.0, 1.0, 0.0)
    body_yaw: float = 0.0
    torso_lean: float = 0.0
    head_yaw: float = 0.0
    head_pitch: float = 0.0
    left_arm: LimbPose = field(default_factory=LimbPose)
    right_arm: LimbPose = field(default_factory=LimbPose)
    left_leg: LimbPose = field(default_factory=LimbPose)
    right_leg: LimbPose = field(default_factory=LimbPose)
    death: float = 0.0


# =====================================================
# 3D MATH & TRANSFORM STACK
# =====================================================

def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _unit(v):
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if n < 1e-9:
        return (0.0, 1.0, 0.0)
    return (v[0] / n, v[1] / n, v[2] / n)


def _mat4_identity():
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _mat4_mul(a, b):
    out = [[0.0] * 4 for _ in range(4)]
    for r in range(4):
        for c in range(4):
            out[r][c] = sum(a[r][k] * b[k][c] for k in range(4))
    return out


def _mat4_translate(x, y, z):
    m = _mat4_identity()
    m[0][3] = x
    m[1][3] = y
    m[2][3] = z
    return m


def _mat4_rot_x(deg):
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, c, -s, 0.0],
        [0.0, s, c, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _mat4_rot_y(deg):
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return [
        [c, 0.0, s, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [-s, 0.0, c, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _mat4_rot_z(deg):
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return [
        [c, -s, 0.0, 0.0],
        [s, c, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _transform_point(m, p):
    x, y, z = p
    return (
        m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3],
        m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3],
        m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3],
    )


# =====================================================
# PRIMITIVE BUILDERS (9-FLOAT STRIDE)
# =====================================================

def _push_tri(verts, a, b, c, color):
    n = _unit(_cross(_sub(b, a), _sub(c, a)))
    for p in (a, b, c):
        verts.extend((*p, *n, *color))


def _push_box(verts, mat, size, offset=(0.0, 0.0, 0.0), color=SKIN):
    sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    ox, oy, oz = offset

    corners = [
        (ox - sx, oy - sy, oz - sz),  # 0
        (ox + sx, oy - sy, oz - sz),  # 1
        (ox + sx, oy + sy, oz - sz),  # 2
        (ox - sx, oy + sy, oz - sz),  # 3
        (ox - sx, oy - sy, oz + sz),  # 4
        (ox + sx, oy - sy, oz + sz),  # 5
        (ox + sx, oy + sy, oz + sz),  # 6
        (ox - sx, oy + sy, oz + sz),  # 7
    ]
    pts = [_transform_point(mat, p) for p in corners]

    faces = (
        (4, 5, 6, 7),  # front
        (1, 0, 3, 2),  # back
        (0, 4, 7, 3),  # left
        (5, 1, 2, 6),  # right
        (3, 7, 6, 2),  # top
        (0, 1, 5, 4),  # bottom
    )
    for i0, i1, i2, i3 in faces:
        _push_tri(verts, pts[i0], pts[i1], pts[i2], color)
        _push_tri(verts, pts[i0], pts[i2], pts[i3], color)


def _push_tapered_box(verts, mat, bot_size, top_size, height, y_bottom=0.0, color=SKIN):
    bx, bz = bot_size[0] * 0.5, bot_size[1] * 0.5
    tx, tz = top_size[0] * 0.5, top_size[1] * 0.5
    y0, y1 = y_bottom, y_bottom + height

    corners = [
        (-bx, y0, -bz),
        (bx, y0, -bz),
        (tx, y1, -tz),
        (-tx, y1, -tz),
        (-bx, y0, bz),
        (bx, y0, bz),
        (tx, y1, tz),
        (-tx, y1, tz),
    ]
    pts = [_transform_point(mat, p) for p in corners]

    faces = (
        (4, 5, 6, 7),
        (1, 0, 3, 2),
        (0, 4, 7, 3),
        (5, 1, 2, 6),
        (3, 7, 6, 2),
        (0, 1, 5, 4),
    )
    for i0, i1, i2, i3 in faces:
        _push_tri(verts, pts[i0], pts[i1], pts[i2], color)
        _push_tri(verts, pts[i0], pts[i2], pts[i3], color)


# =====================================================
# WARRIOR ASSEMBLY
# =====================================================

def _smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _build_stone_axe(verts, hand_mat):
    # Handle along local +Y/+Z from the fist
    axe_mat = _mat4_mul(hand_mat, _mat4_rot_x(78.0))
    _push_box(verts, axe_mat, (0.065, 0.92, 0.065), (0.0, 0.30, 0.0), WOOD)
    # Leather wrap grip
    _push_box(verts, axe_mat, (0.082, 0.22, 0.082), (0.0, 0.02, 0.0), LEATHER_DARK)
    # Stone axe head
    _push_box(verts, axe_mat, (0.11, 0.19, 0.28), (0.0, 0.68, 0.06), STONE)
    # Wedge blade edge
    _push_tapered_box(
        verts,
        _mat4_mul(axe_mat, _mat4_mul(_mat4_translate(0.0, 0.68, 0.20), _mat4_rot_x(90.0))),
        (0.10, 0.18),
        (0.025, 0.22),
        0.13,
        y_bottom=0.0,
        color=STONE,
    )
    # Rawhide bindings
    _push_box(verts, axe_mat, (0.125, 0.055, 0.125), (0.0, 0.72, 0.0), BINDING)
    _push_box(verts, axe_mat, (0.125, 0.055, 0.125), (0.0, 0.62, 0.0), BINDING)


def _build_arm(verts, shoulder_mat, limb_pose, with_weapon=False):
    upper_mat = _mat4_mul(
        shoulder_mat,
        _mat4_mul(_mat4_rot_x(limb_pose.upper_pitch), _mat4_rot_z(limb_pose.upper_roll)),
    )
    # Shoulder pad / deltoid
    _push_box(verts, upper_mat, (0.17, 0.16, 0.17), (0.0, -0.05, 0.0), SKIN_DARK)
    # Upper arm
    _push_box(verts, upper_mat, (0.14, 0.34, 0.14), (0.0, -0.22, 0.0), SKIN)

    elbow_mat = _mat4_mul(
        upper_mat,
        _mat4_mul(_mat4_translate(0.0, -0.38, 0.0), _mat4_rot_x(limb_pose.lower_pitch)),
    )
    # Forearm
    _push_box(verts, elbow_mat, (0.125, 0.32, 0.125), (0.0, -0.16, 0.0), SKIN)
    # Leather bracer
    _push_box(verts, elbow_mat, (0.142, 0.14, 0.142), (0.0, -0.22, 0.0), LEATHER)
    # Fist
    hand_mat = _mat4_mul(elbow_mat, _mat4_translate(0.0, -0.35, 0.0))
    _push_box(verts, hand_mat, (0.12, 0.12, 0.13), (0.0, 0.0, 0.01), SKIN_DARK)

    if with_weapon:
        _build_stone_axe(verts, hand_mat)


def _build_leg(verts, hip_mat, limb_pose):
    upper_mat = _mat4_mul(
        hip_mat,
        _mat4_mul(_mat4_rot_x(limb_pose.upper_pitch), _mat4_rot_z(limb_pose.upper_roll)),
    )
    # Thigh
    _push_box(verts, upper_mat, (0.19, 0.42, 0.19), (0.0, -0.21, 0.0), SKIN)

    knee_mat = _mat4_mul(
        upper_mat,
        _mat4_mul(_mat4_translate(0.0, -0.42, 0.0), _mat4_rot_x(limb_pose.lower_pitch)),
    )
    # Shin
    _push_box(verts, knee_mat, (0.155, 0.42, 0.16), (0.0, -0.21, 0.0), SKIN_DARK)
    # Fur boot wrap
    _push_box(verts, knee_mat, (0.175, 0.16, 0.18), (0.0, -0.34, 0.0), LEATHER_DARK)
    # Foot
    _push_box(verts, knee_mat, (0.17, 0.09, 0.28), (0.0, -0.44, 0.06), LEATHER)


def build_warrior(pose: WarriorPose):
    """
    Build a Stone Age warrior mesh matching the 9-float stride:
    (x, y, z, nx, ny, nz, r, g, b).
    """
    verts = []
    death = max(0.0, min(1.0, getattr(pose, "death", 0.0)))
    fall_t = _smoothstep(0.0, 1.0, death)

    rx, ry, rz = pose.root
    # Collapse cleanly onto the terrain when death progresses from 0 -> 1
    ry_adj = ry - fall_t * 0.80
    fall_pitch = -fall_t * 88.0

    root_mat = _mat4_mul(
        _mat4_translate(rx, ry_adj, rz),
        _mat4_mul(_mat4_rot_y(pose.body_yaw), _mat4_rot_x(fall_pitch)),
    )

    # Pelvis / loincloth & belt
    _push_box(verts, root_mat, (0.44, 0.22, 0.26), (0.0, -0.02, 0.0), LEATHER)
    _push_box(verts, root_mat, (0.47, 0.075, 0.29), (0.0, 0.06, 0.0), LEATHER_DARK)
    _push_box(verts, root_mat, (0.30, 0.20, 0.28), (0.0, -0.10, 0.02), FUR)

    # Torso pivoted at waist
    torso_mat = _mat4_mul(
        root_mat,
        _mat4_mul(_mat4_translate(0.0, 0.08, 0.0), _mat4_rot_x(pose.torso_lean)),
    )
    _push_tapered_box(verts, torso_mat, (0.40, 0.24), (0.54, 0.30), 0.56, y_bottom=0.0, color=SKIN)
    # Fur chest strap
    strap_mat = _mat4_mul(torso_mat, _mat4_rot_z(-32.0))
    _push_box(verts, strap_mat, (0.14, 0.62, 0.33), (0.02, 0.28, 0.0), FUR)

    # Neck & head
    head_mat = _mat4_mul(
        torso_mat,
        _mat4_mul(
            _mat4_translate(0.0, 0.60, 0.02),
            _mat4_mul(_mat4_rot_y(pose.head_yaw), _mat4_rot_x(pose.head_pitch)),
        ),
    )
    _push_box(verts, head_mat, (0.16, 0.10, 0.16), (0.0, 0.01, 0.0), SKIN_DARK)
    _push_box(verts, head_mat, (0.28, 0.30, 0.28), (0.0, 0.18, 0.0), SKIN)
    # Hair & beard
    _push_box(verts, head_mat, (0.31, 0.12, 0.31), (0.0, 0.30, -0.01), HAIR)
    _push_box(verts, head_mat, (0.26, 0.10, 0.14), (0.0, 0.08, 0.09), HAIR)
    # Eyes
    _push_box(verts, head_mat, (0.045, 0.045, 0.025), (-0.065, 0.20, 0.14), EYE)
    _push_box(verts, head_mat, (0.045, 0.045, 0.025), (0.065, 0.20, 0.14), EYE)

    # Arms
    left_shoulder = _mat4_mul(torso_mat, _mat4_translate(-0.34, 0.48, 0.0))
    right_shoulder = _mat4_mul(torso_mat, _mat4_translate(0.34, 0.48, 0.0))
    _build_arm(verts, left_shoulder, pose.left_arm, with_weapon=False)
    _build_arm(verts, right_shoulder, pose.right_arm, with_weapon=True)

    # Legs
    left_hip = _mat4_mul(root_mat, _mat4_translate(-0.13, -0.10, 0.0))
    right_hip = _mat4_mul(root_mat, _mat4_translate(0.13, -0.10, 0.0))
    _build_leg(verts, left_hip, pose.left_leg)
    _build_leg(verts, right_hip, pose.right_leg)

    return verts
