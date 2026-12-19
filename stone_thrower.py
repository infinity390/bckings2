import math

PI = math.pi

# =====================================================
# STONE AGE THROWER PALETTE
# =====================================================

SKIN_WARM = (0.69, 0.48, 0.35)
SKIN_SHADOW = (0.55, 0.37, 0.27)
PELT_OLIVE = (0.30, 0.28, 0.16)
PELT_DARK = (0.19, 0.14, 0.10)
HIDE_TAN = (0.56, 0.42, 0.27)
RAWHIDE = (0.43, 0.31, 0.19)
BONE_IVORY = (0.86, 0.82, 0.72)
STONE_GRAY = (0.48, 0.50, 0.53)
HAIR_DARK = (0.15, 0.11, 0.08)

# =====================================================
# VECTOR & ROTATION MATH (3D)
# =====================================================

def add(a, b):
    return tuple(a[j] + b[j] for j in range(3))


def sub(a, b):
    return tuple(a[j] - b[j] for j in range(3))


def mul(a, s):
    return tuple(x * s for x in a)


def dot(a, b):
    return sum(a[j] * b[j] for j in range(3))


def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def unit(a):
    n = math.sqrt(dot(a, a))
    if n < 1e-9:
        return (0.0, 1.0, 0.0)
    return mul(a, 1.0 / n)


def rot_x(v, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    x, y, z = v
    return (x, y * c - z * s, y * s + z * c)


def rot_y(v, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    x, y, z = v
    return (x * c + z * s, y, -x * s + z * c)


def rot_z(v, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    x, y, z = v
    return (x * c - y * s, x * s + y * c, z)


def rotate_euler(v, rx=0.0, ry=0.0, rz=0.0):
    """Apply local rotations in X -> Y -> Z order."""
    out = v
    if rx:
        out = rot_x(out, rx)
    if ry:
        out = rot_y(out, ry)
    if rz:
        out = rot_z(out, rz)
    return out


# =====================================================
# RIG PARAMETERS
# =====================================================

class LimbPose:
    def __init__(
        self,
        upper_pitch=0.0,
        upper_roll=0.0,
        upper_yaw=0.0,
        lower_pitch=0.0,
        lower_roll=0.0,
    ):
        self.upper_pitch = upper_pitch
        self.upper_roll = upper_roll
        self.upper_yaw = upper_yaw
        self.lower_pitch = lower_pitch
        self.lower_roll = lower_roll


class ThrowerPose:
    def __init__(
        self,
        root=(-3.4, 1.00, 0.0),
        body_yaw=0.0,
        torso_lean=6.0,
        head_yaw=0.0,
        head_pitch=0.0,
        left_arm=None,
        right_arm=None,
        left_leg=None,
        right_leg=None,
        holding_stone=True,
    ):
        self.root = root
        self.body_yaw = body_yaw
        self.torso_lean = torso_lean
        self.head_yaw = head_yaw
        self.head_pitch = head_pitch
        self.left_arm = left_arm or LimbPose(upper_pitch=20.0, upper_roll=22.0, lower_pitch=-50.0)
        self.right_arm = right_arm or LimbPose(upper_pitch=-75.0, upper_roll=-20.0, lower_pitch=-45.0)
        self.left_leg = left_leg or LimbPose(upper_pitch=-18.0, upper_roll=4.0, lower_pitch=26.0)
        self.right_leg = right_leg or LimbPose(upper_pitch=18.0, upper_roll=-4.0, lower_pitch=26.0)
        self.holding_stone = holding_stone


# =====================================================
# MESH BUILDER
# =====================================================

class ThrowerMeshBuilder:
    def __init__(self):
        self.vertices = []

    def triangle(self, a, b, c, color):
        n = unit(cross(sub(b, a), sub(c, a)))
        for p in (a, b, c):
            self.vertices.extend((*p, *n, *color))

    def quad(self, a, b, c, d, color):
        self.triangle(a, b, c, color)
        self.triangle(a, c, d, color)

    def segment(self, start, end, r1, r2, color, sides=12):
        axis = sub(end, start)
        length = math.sqrt(dot(axis, axis))
        if length < 1e-6:
            return
        d = mul(axis, 1.0 / length)
        helper = (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0)
        u = unit(cross(d, helper))
        v = unit(cross(d, u))

        rings = []
        for center, radius in ((start, r1), (end, r2)):
            ring = []
            for k in range(sides):
                ang = 2.0 * PI * k / sides
                offset = add(mul(u, radius * math.cos(ang)), mul(v, radius * math.sin(ang)))
                ring.append(add(center, offset))
            rings.append(ring)

        for k in range(sides):
            nxt = (k + 1) % sides
            self.quad(rings[0][k], rings[0][nxt], rings[1][nxt], rings[1][k], color)

    def sphere(self, center, radius, color, stacks=8, sectors=12):
        pts = []
        for i in range(stacks + 1):
            phi = PI * i / stacks
            y = math.cos(phi)
            r = math.sin(phi)
            row = []
            for j in range(sectors):
                theta = 2.0 * PI * j / sectors
                row.append((
                    center[0] + radius * r * math.cos(theta),
                    center[1] + radius * y,
                    center[2] + radius * r * math.sin(theta),
                ))
            pts.append(row)

        for i in range(stacks):
            for j in range(sectors):
                jn = (j + 1) % sectors
                a = pts[i][j]
                b = pts[i + 1][j]
                c = pts[i + 1][jn]
                d = pts[i][jn]
                if i != 0:
                    self.triangle(a, b, c, color)
                if i != stacks - 1:
                    self.triangle(a, c, d, color)

    def box(self, center, size, color, rot=(0.0, 0.0, 0.0)):
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        rx, ry, rz = rot

        def p(sx, sy, sz):
            local = (sx * hx, sy * hy, sz * hz)
            return add(center, rotate_euler(local, rx, ry, rz))

        corners = [
            p(-1, -1, -1), p(1, -1, -1), p(1, 1, -1), p(-1, 1, -1),
            p(-1, -1, 1),  p(1, -1, 1),  p(1, 1, 1),  p(-1, 1, 1),
        ]
        self.quad(corners[4], corners[5], corners[6], corners[7], color)
        self.quad(corners[1], corners[0], corners[3], corners[2], color)
        self.quad(corners[0], corners[4], corners[7], corners[3], color)
        self.quad(corners[5], corners[1], corners[2], corners[6], color)
        self.quad(corners[7], corners[6], corners[2], corners[3], color)
        self.quad(corners[0], corners[1], corners[5], corners[4], color)

    def to_world(self, p, pose):
        return add(pose.root, rot_y(p, pose.body_yaw))

    def add_arm(self, shoulder_local, limb_pose, pose, is_throw_arm=False):
        upper_len = 0.34
        lower_len = 0.32

        shoulder = self.to_world(shoulder_local, pose)

        upper_dir = unit(rotate_euler(
            (0.0, -1.0, 0.0),
            rx=limb_pose.upper_pitch + pose.torso_lean * 0.4,
            ry=pose.body_yaw + limb_pose.upper_yaw,
            rz=limb_pose.upper_roll,
        ))
        elbow = add(shoulder, mul(upper_dir, upper_len))

        lower_dir = unit(rotate_euler(
            upper_dir,
            rx=limb_pose.lower_pitch,
            rz=limb_pose.lower_roll,
        ))
        wrist = add(elbow, mul(lower_dir, lower_len))

        self.sphere(shoulder, 0.115, PELT_OLIVE, stacks=8, sectors=10)
        self.segment(shoulder, elbow, 0.088, 0.076, SKIN_WARM, sides=10)
        self.sphere(elbow, 0.072, SKIN_SHADOW)
        self.segment(elbow, wrist, 0.074, 0.060, SKIN_WARM, sides=10)
        self.segment(
            add(elbow, mul(lower_dir, lower_len * 0.75)),
            wrist,
            0.066, 0.064, RAWHIDE, sides=10,
        )
        self.sphere(wrist, 0.058, SKIN_WARM)

        if is_throw_arm and pose.holding_stone:
            stone_pos = add(wrist, mul(lower_dir, 0.08))
            self.sphere(stone_pos, 0.088, STONE_GRAY, stacks=7, sectors=9)
        elif not is_throw_arm:
            # Stone pouch strapped near left hip/hand
            pouch_pos = add(wrist, mul(lower_dir, 0.06))
            self.sphere(pouch_pos, 0.095, PELT_DARK, stacks=7, sectors=9)

    def add_leg(self, hip_local, limb_pose, pose):
        upper_len = 0.48
        lower_len = 0.46

        hip = self.to_world(hip_local, pose)

        upper_dir = unit(rotate_euler(
            (0.0, -1.0, 0.0),
            rx=limb_pose.upper_pitch,
            ry=pose.body_yaw + limb_pose.upper_yaw,
            rz=limb_pose.upper_roll,
        ))
        knee = add(hip, mul(upper_dir, upper_len))

        lower_dir = unit(rotate_euler(
            upper_dir,
            rx=limb_pose.lower_pitch,
            rz=limb_pose.lower_roll,
        ))
        ankle = add(knee, mul(lower_dir, lower_len))

        self.sphere(hip, 0.102, SKIN_SHADOW)
        self.segment(hip, knee, 0.108, 0.088, SKIN_WARM, sides=12)
        self.sphere(knee, 0.084, SKIN_SHADOW)
        self.segment(knee, ankle, 0.085, 0.066, SKIN_WARM, sides=12)
        self.segment(
            add(knee, mul(lower_dir, lower_len * 0.6)),
            add(knee, mul(lower_dir, lower_len * 0.78)),
            0.076, 0.072, RAWHIDE, sides=10,
        )

        foot_dir = unit(rot_y((0.0, -0.15, 1.0), pose.body_yaw + limb_pose.upper_yaw * 0.5))
        toe = add(ankle, mul(foot_dir, 0.23))
        self.segment(ankle, toe, 0.078, 0.056, HIDE_TAN, sides=10)


def build_stone_thrower(pose=None):
    if pose is None:
        pose = ThrowerPose()

    mesh = ThrowerMeshBuilder()

    pelvis = mesh.to_world((0.0, 0.0, 0.0), pose)
    mesh.box(pelvis, (0.43, 0.17, 0.27), RAWHIDE, rot=(pose.torso_lean, pose.body_yaw, 0.0))

    front_flap = add(pelvis, rotate_euler((0.0, -0.22, 0.14), rx=pose.torso_lean, ry=pose.body_yaw))
    back_flap = add(pelvis, rotate_euler((0.0, -0.25, -0.14), rx=pose.torso_lean, ry=pose.body_yaw))
    mesh.box(front_flap, (0.19, 0.32, 0.05), PELT_OLIVE, rot=(pose.torso_lean + 8.0, pose.body_yaw, 0.0))
    mesh.box(back_flap, (0.26, 0.40, 0.06), PELT_DARK, rot=(pose.torso_lean - 10.0, pose.body_yaw, 0.0))

    torso_dir = unit(rotate_euler((0.0, 1.0, 0.0), rx=pose.torso_lean, ry=pose.body_yaw))
    chest = add(pelvis, mul(torso_dir, 0.41))
    mesh.segment(pelvis, chest, 0.19, 0.25, SKIN_WARM, sides=14)
    mesh.box(add(pelvis, mul(torso_dir, 0.24)), (0.44, 0.29, 0.26), SKIN_WARM, rot=(pose.torso_lean, pose.body_yaw, 0.0))

    # Cross-body sling strap
    strap_start = add(pelvis, rotate_euler((-0.16, 0.05, 0.12), rx=pose.torso_lean, ry=pose.body_yaw))
    strap_end = add(chest, rotate_euler((0.18, 0.02, -0.06), rx=pose.torso_lean, ry=pose.body_yaw))
    mesh.segment(strap_start, strap_end, 0.032, 0.032, HIDE_TAN, sides=6)

    neck = add(chest, mul(torso_dir, 0.16))
    head_center = add(neck, rotate_euler((0.0, 0.17, 0.0), rx=pose.head_pitch, ry=pose.body_yaw + pose.head_yaw))
    mesh.segment(neck, head_center, 0.082, 0.088, SKIN_WARM, sides=10)
    mesh.sphere(head_center, 0.15, SKIN_WARM, stacks=10, sectors=12)

    hair_back = add(head_center, rotate_euler((0.0, 0.03, -0.07), rx=pose.head_pitch, ry=pose.body_yaw + pose.head_yaw))
    mesh.sphere(hair_back, 0.142, HAIR_DARK, stacks=8, sectors=10)

    # Headband with bone pin
    band_pos = add(head_center, rotate_euler((0.0, 0.04, 0.0), rx=pose.head_pitch, ry=pose.body_yaw + pose.head_yaw))
    mesh.segment(
        add(band_pos, rotate_euler((-0.16, 0.0, 0.0), ry=pose.body_yaw + pose.head_yaw)),
        add(band_pos, rotate_euler((0.16, 0.0, 0.0), ry=pose.body_yaw + pose.head_yaw)),
        0.025, 0.025, BONE_IVORY, sides=6,
    )

    mesh.add_arm((-0.33, 0.39, 0.0), pose.left_arm, pose, is_throw_arm=False)
    mesh.add_arm((0.33, 0.39, 0.0), pose.right_arm, pose, is_throw_arm=True)

    mesh.add_leg((-0.14, -0.06, 0.0), pose.left_leg, pose)
    mesh.add_leg((0.14, -0.06, 0.0), pose.right_leg, pose)

    return mesh.vertices


def build_thrown_stone(pos, radius=0.095):
    mesh = ThrowerMeshBuilder()
    mesh.sphere(pos, radius, STONE_GRAY, stacks=7, sectors=9)
    return mesh.vertices
