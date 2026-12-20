from dataclasses import dataclass
import math

PI = math.pi


@dataclass
class LimbPose:
    upper_pitch: float = 0.0
    upper_roll: float = 0.0
    lower_pitch: float = 0.0


@dataclass
class WorkerPose:
    root: tuple = (0.0, 1.00, 0.0)
    body_yaw: float = 0.0
    torso_lean: float = 4.0
    head_yaw: float = 0.0
    head_pitch: float = 0.0
    left_arm: LimbPose = None
    right_arm: LimbPose = None
    left_leg: LimbPose = None
    right_leg: LimbPose = None

    def __post_init__(self):
        if self.left_arm is None:
            self.left_arm = LimbPose()
        if self.right_arm is None:
            self.right_arm = LimbPose()
        if self.left_leg is None:
            self.left_leg = LimbPose()
        if self.right_leg is None:
            self.right_leg = LimbPose()


def _rot_x(p, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (p[0], p[1] * c - p[2] * s, p[1] * s + p[2] * c)


def _rot_y(p, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (p[0] * c + p[2] * s, p[1], -p[0] * s + p[2] * c)


def _rot_z(p, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2])


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(v):
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if n < 1e-8:
        return (0.0, 1.0, 0.0)
    return (v[0] / n, v[1] / n, v[2] / n)


def _emit_tri(out, p0, p1, p2, col):
    n = _norm(_cross(_sub(p1, p0), _sub(p2, p0)))
    for p in (p0, p1, p2):
        out.extend((p[0], p[1], p[2], n[0], n[1], n[2], col[0], col[1], col[2]))


def _emit_quad(out, p0, p1, p2, p3, col):
    _emit_tri(out, p0, p1, p2, col)
    _emit_tri(out, p0, p2, p3, col)


def _emit_box(out, center, size, col, xform=None):
    cx, cy, cz = center
    sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    corners = [
        (cx - sx, cy - sy, cz - sz),
        (cx + sx, cy - sy, cz - sz),
        (cx + sx, cy + sy, cz - sz),
        (cx - sx, cy + sy, cz - sz),
        (cx - sx, cy - sy, cz + sz),
        (cx + sx, cy - sy, cz + sz),
        (cx + sx, cy + sy, cz + sz),
        (cx - sx, cy + sy, cz + sz),
    ]
    if xform is not None:
        corners = [xform(p) for p in corners]
    faces = (
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (2, 3, 7, 6),
        (0, 4, 7, 3),
        (1, 2, 6, 5),
    )
    for a, b, c, d in faces:
        _emit_quad(out, corners[a], corners[b], corners[c], corners[d], col)


def _emit_tapered_tube(out, p_start, p_end, r0, r1, col, sides=8):
    axis = _sub(p_end, p_start)
    length = math.sqrt(axis[0] * axis[0] + axis[1] * axis[1] + axis[2] * axis[2])
    if length < 1e-6:
        return
    ax = (axis[0] / length, axis[1] / length, axis[2] / length)
    ref = (1.0, 0.0, 0.0) if abs(ax[0]) < 0.8 else (0.0, 0.0, 1.0)
    u = _norm(_cross(ax, ref))
    v = _cross(ax, u)

    ring0, ring1 = [], []
    for i in range(sides):
        ang = 2.0 * PI * i / sides
        ca, sa = math.cos(ang), math.sin(ang)
        dir_xy = (u[0] * ca + v[0] * sa, u[1] * ca + v[1] * sa, u[2] * ca + v[2] * sa)
        ring0.append((p_start[0] + dir_xy[0] * r0, p_start[1] + dir_xy[1] * r0, p_start[2] + dir_xy[2] * r0))
        ring1.append((p_end[0] + dir_xy[0] * r1, p_end[1] + dir_xy[1] * r1, p_end[2] + dir_xy[2] * r1))

    for i in range(sides):
        ni = (i + 1) % sides
        _emit_quad(out, ring0[i], ring0[ni], ring1[ni], ring1[i], col)


def _emit_limb(out, shoulder, pose, upper_len, lower_len, upper_r, lower_r, col, skin_col, xform, tool=None):
    def limb_xf(p, pitch, roll, pivot):
        q = _sub(p, pivot)
        q = _rot_x(q, pitch)
        q = _rot_z(q, roll)
        return xform(_add(q, pivot))

    elbow_local = (shoulder[0], shoulder[1] - upper_len, shoulder[2])
    wrist_local = (elbow_local[0], elbow_local[1] - lower_len, elbow_local[2])

    s_world = xform(shoulder)
    e_world = limb_xf(elbow_local, pose.upper_pitch, pose.upper_roll, shoulder)

    def lower_xf(p):
        q = _sub(p, elbow_local)
        q = _rot_x(q, pose.lower_pitch)
        q = _add(q, elbow_local)
        q = _sub(q, shoulder)
        q = _rot_x(q, pose.upper_pitch)
        q = _rot_z(q, pose.upper_roll)
        return xform(_add(q, shoulder))

    w_world = lower_xf(wrist_local)

    _emit_tapered_tube(out, s_world, e_world, upper_r * 1.06, upper_r * 0.90, col, sides=8)
    _emit_tapered_tube(out, e_world, w_world, lower_r * 0.95, lower_r * 0.78, skin_col, sides=8)

    if tool == "digging_stick":
        tip_local = (wrist_local[0], wrist_local[1] - 0.15, wrist_local[2] + 0.92)
        butt_local = (wrist_local[0], wrist_local[1] - 0.05, wrist_local[2] - 0.25)
        t_world = lower_xf(tip_local)
        b_world = lower_xf(butt_local)
        _emit_tapered_tube(out, b_world, t_world, 0.042, 0.032, (0.42, 0.29, 0.17), sides=6)
        # Flint gathering point
        flint_tip = lower_xf((wrist_local[0], wrist_local[1] - 0.22, wrist_local[2] + 1.08))
        _emit_tapered_tube(out, t_world, flint_tip, 0.055, 0.012, (0.48, 0.50, 0.53), sides=6)


def build_worker(pose: WorkerPose):
    out = []

    skin = (0.74, 0.54, 0.39)
    tunic = (0.58, 0.44, 0.29)
    tunic_hem = (0.40, 0.29, 0.19)
    belt = (0.27, 0.18, 0.12)
    hair = (0.14, 0.11, 0.09)
    bone_tie = (0.83, 0.79, 0.69)

    def body_xf(p):
        q = _rot_x(p, pose.torso_lean)
        q = _rot_y(q, pose.body_yaw)
        return _add(q, pose.root)

    # Pelvis & flared hide skirt (slightly wider hip taper for female silhouette)
    _emit_tapered_tube(
        out,
        body_xf((0.0, -0.05, 0.0)),
        body_xf((0.0, 0.16, 0.0)),
        0.24,
        0.18,
        tunic_hem,
        sides=10,
    )
    _emit_tapered_tube(
        out,
        body_xf((0.0, 0.15, 0.0)),
        body_xf((0.0, 0.23, 0.0)),
        0.195,
        0.195,
        belt,
        sides=10,
    )

    # Torso (narrower waist, gentle chest/shoulder taper)
    _emit_tapered_tube(
        out,
        body_xf((0.0, 0.22, 0.0)),
        body_xf((0.0, 0.54, 0.0)),
        0.17,
        0.22,
        tunic,
        sides=10,
    )
    # Soft chest contour
    _emit_box(out, (0.0, 0.44, 0.12), (0.31, 0.16, 0.14), tunic, xform=body_xf)

    # Neck & head
    neck_base = (0.0, 0.55, 0.0)
    head_center = (0.0, 0.72, 0.02)

    def head_xf(p):
        q = _sub(p, head_center)
        q = _rot_y(q, pose.head_yaw)
        q = _rot_x(q, pose.head_pitch)
        return body_xf(_add(q, head_center))

    _emit_tapered_tube(out, body_xf(neck_base), body_xf(head_center), 0.075, 0.065, skin, sides=8)
    _emit_box(out, head_center, (0.21, 0.23, 0.21), skin, xform=head_xf)

    # Hair crown + back braid + bone/twine tie
    _emit_box(out, (0.0, 0.06, -0.02), (0.235, 0.15, 0.235), hair, xform=lambda p: head_xf(_add(p, head_center)))
    braid_top = head_xf((0.0, 0.68, -0.11))
    braid_mid = head_xf((0.0, 0.46, -0.15))
    braid_tip = head_xf((0.0, 0.28, -0.14))
    _emit_tapered_tube(out, braid_top, braid_mid, 0.075, 0.055, hair, sides=7)
    _emit_tapered_tube(out, braid_mid, braid_tip, 0.055, 0.032, hair, sides=7)
    _emit_box(out, (0.0, 0.46, -0.15), (0.12, 0.035, 0.12), bone_tie, xform=body_xf)

    # Arms (left carries digging stick, right free for gathering/carrying)
    _emit_limb(
        out,
        shoulder=(-0.24, 0.51, 0.0),
        pose=pose.left_arm,
        upper_len=0.25,
        lower_len=0.23,
        upper_r=0.052,
        lower_r=0.044,
        col=tunic,
        skin_col=skin,
        xform=body_xf,
        tool="digging_stick",
    )
    _emit_limb(
        out,
        shoulder=(0.24, 0.51, 0.0),
        pose=pose.right_arm,
        upper_len=0.25,
        lower_len=0.23,
        upper_r=0.052,
        lower_r=0.044,
        col=tunic,
        skin_col=skin,
        xform=body_xf,
        tool=None,
    )

    # Legs (rooted cleanly around y = -1.00 relative to root=1.00)
    for side, sign, lpose in (("L", -1.0, pose.left_leg), ("R", 1.0, pose.right_leg)):
        hip = (sign * 0.105, 0.03, 0.0)
        knee = (sign * 0.105, -0.44, 0.0)
        ankle = (sign * 0.105, -0.90, 0.0)

        def leg_xf(p, hip_p=hip, lp=lpose):
            q = _sub(p, hip_p)
            q = _rot_x(q, lp.upper_pitch)
            q = _rot_z(q, lp.upper_roll)
            return _add(_add(q, hip_p), pose.root)

        def foot_xf(p, hip_p=hip, knee_p=knee, lp=lpose):
            q = _sub(p, knee_p)
            q = _rot_x(q, lp.lower_pitch)
            q = _add(q, knee_p)
            q = _sub(q, hip_p)
            q = _rot_x(q, lp.upper_pitch)
            q = _rot_z(q, lp.upper_roll)
            return _add(_add(q, hip_p), pose.root)

        h_w = _add(hip, pose.root)
        k_w = leg_xf(knee)
        a_w = foot_xf(ankle)
        _emit_tapered_tube(out, h_w, k_w, 0.072, 0.056, skin, sides=8)
        _emit_tapered_tube(out, k_w, a_w, 0.054, 0.042, skin, sides=8)
        _emit_box(out, (0.0, -0.04, 0.06), (0.11, 0.07, 0.21), belt, xform=lambda p, f=foot_xf: f(_add(p, ankle)))

    return out
