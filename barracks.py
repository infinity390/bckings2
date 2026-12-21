import math

PI = math.pi

# =====================================================
# PALETTE
# =====================================================

DOME_THATCH = (0.48, 0.36, 0.22)
DOME_MUD = (0.38, 0.28, 0.19)
WOOD_POLE = (0.28, 0.17, 0.09)
STONE_BASE = (0.44, 0.45, 0.47)
DOOR_DARK = (0.08, 0.06, 0.05)
HIDE_FLAP = (0.52, 0.37, 0.23)

IRON_BRACKET = (0.25, 0.24, 0.23)
FLAME_OUTER = (0.95, 0.38, 0.08)
FLAME_INNER = (1.00, 0.82, 0.22)
EMBER_GLOW = (0.85, 0.22, 0.05)

# =====================================================
# VECTOR MATH (3D)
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


def rot_y(v, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    x, y, z = v
    return (x * c + z * s, y, -x * s + z * c)


# =====================================================
# MESH BUILDER
# =====================================================

class BarracksMeshBuilder:
    def __init__(self, origin=(0.0, 0.0, 0.0), yaw=0.0):
        self.origin = origin
        self.yaw = yaw
        self.vertices = []

    def to_world(self, p):
        return add(self.origin, rot_y(p, self.yaw))

    def triangle(self, a, b, c, color):
        n = unit(cross(sub(b, a), sub(c, a)))
        for p in (a, b, c):
            self.vertices.extend((*p, *n, *color))

    def quad(self, a, b, c, d, color):
        self.triangle(a, b, c, color)
        self.triangle(a, c, d, color)

    def segment(self, start, end, r1, r2, color, sides=10):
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

    def sphere(self, center, radius, color, stacks=7, sectors=10):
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
                    self.triangle(a, c, b, color)
                if i != stacks - 1:
                    self.triangle(a, d, c, color)

    def box(self, center, size, color):
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5

        def p(sx, sy, sz):
            return self.to_world((center[0] + sx * hx, center[1] + sy * hy, center[2] + sz * hz))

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

    def dome(self, radius=2.1, height=2.2, stacks=10, sectors=20):
        """Hemispherical dome shell resting on y = 0."""
        rings = []
        for i in range(stacks + 1):
            # phi from 0 (apex) to PI/2 (ground)
            phi = (PI * 0.5) * (i / stacks)
            y = math.cos(phi) * height
            r = math.sin(phi) * radius
            ring = []
            for j in range(sectors):
                theta = 2.0 * PI * j / sectors
                ring.append(self.to_world((r * math.cos(theta), y, r * math.sin(theta))))
            rings.append(ring)

        for i in range(stacks):
            color = DOME_THATCH if i < stacks - 2 else DOME_MUD
            for j in range(sectors):
                jn = (j + 1) % sectors
                a = rings[i][j]
                b = rings[i + 1][j]
                c = rings[i + 1][jn]
                d = rings[i][jn]
                if i == 0:
                    self.triangle(a, c, b, color)
                else:
                    self.quad(a, d, c, b, color)

    def wood_ribs(self, radius=2.14, height=2.24, count=8, segs=6):
        """Curved wooden support poles arching over the dome and meeting at the top."""
        for k in range(count):
            theta = 2.0 * PI * k / count
            ct, st = math.cos(theta), math.sin(theta)
            for i in range(segs):
                phi1 = (PI * 0.5) * (i / segs)
                phi2 = (PI * 0.5) * ((i + 1) / segs)
                p1 = self.to_world((
                    math.sin(phi1) * radius * ct,
                    math.cos(phi1) * height,
                    math.sin(phi1) * radius * st,
                ))
                p2 = self.to_world((
                    math.sin(phi2) * radius * ct,
                    math.cos(phi2) * height,
                    math.sin(phi2) * radius * st,
                ))
                self.segment(p1, p2, 0.055, 0.068, WOOD_POLE, sides=6)

        # Apex ring / chimney cap
        cap_bot = self.to_world((0.0, height - 0.08, 0.0))
        cap_top = self.to_world((0.0, height + 0.22, 0.0))
        self.segment(cap_bot, cap_top, 0.34, 0.22, WOOD_POLE, sides=10)

    def stone_foundation(self, radius=2.15, count=14):
        for k in range(count):
            ang = 2.0 * PI * k / count
            # Leave a small gap in front (+Z) for the doorway
            x = math.sin(ang) * radius
            z = math.cos(ang) * radius
            if z > radius * 0.85 and abs(x) < 0.72:
                continue
            pos = self.to_world((x, 0.14, z))
            self.sphere(pos, 0.22, STONE_BASE, stacks=5, sectors=7)

    def doorway(self, radius=2.05):
        """Timber-framed entrance porch facing local +Z."""
        z_front = radius + 0.25
        # Left and right posts
        self.segment(
            self.to_world((-0.56, 0.0, z_front)),
            self.to_world((-0.56, 1.38, z_front)),
            0.09, 0.08, WOOD_POLE, sides=8,
        )
        self.segment(
            self.to_world((0.56, 0.0, z_front)),
            self.to_world((0.56, 1.38, z_front)),
            0.09, 0.08, WOOD_POLE, sides=8,
        )
        # Lintel beam
        self.segment(
            self.to_world((-0.72, 1.38, z_front)),
            self.to_world((0.72, 1.38, z_front)),
            0.09, 0.09, WOOD_POLE, sides=8,
        )
        # Dark interior recess
        self.box((0.0, 0.68, radius - 0.08), (0.98, 1.34, 0.28), DOOR_DARK)
        # Rolled hide flap along the left side of doorway
        self.segment(
            self.to_world((-0.44, 0.10, z_front - 0.06)),
            self.to_world((-0.44, 1.32, z_front - 0.06)),
            0.12, 0.10, HIDE_FLAP, sides=8,
        )

    def attached_fire_lamp(self, radius=2.05, t=0.0):
        """
        Wall-mounted torch/brazier bracket attached next to the doorway (+X, +Z),
        with a simple animated flame driven by time `t`.
        """
        z_wall = radius + 0.22
        mount = self.to_world((0.78, 1.18, z_wall))
        arm_end = self.to_world((0.92, 1.24, z_wall + 0.42))
        bowl_top = self.to_world((0.92, 1.44, z_wall + 0.42))

        # Horizontal bracket arm & vertical support brace
        self.segment(mount, arm_end, 0.042, 0.038, IRON_BRACKET, sides=6)
        brace_base = self.to_world((0.78, 0.90, z_wall))
        self.segment(brace_base, arm_end, 0.032, 0.032, IRON_BRACKET, sides=6)

        # Torch / brazier bowl
        self.segment(arm_end, bowl_top, 0.075, 0.17, IRON_BRACKET, sides=10)
        self.sphere(add(bowl_top, (0.0, 0.01, 0.0)), 0.11, EMBER_GLOW, stacks=5, sectors=8)

        # Flickering flame
        flicker_y = math.sin(t * 11.0) * 0.05 + math.cos(t * 17.0) * 0.025
        flicker_x = math.sin(t * 9.0) * 0.025

        flame_base = add(bowl_top, (0.0, 0.02, 0.0))
        outer_tip = self.to_world((0.92 + flicker_x, 1.92 + flicker_y, z_wall + 0.42))
        inner_tip = self.to_world((0.92 + flicker_x * 0.5, 1.72 + flicker_y * 0.6, z_wall + 0.42))

        self.segment(flame_base, outer_tip, 0.13, 0.015, FLAME_OUTER, sides=8)
        self.segment(flame_base, inner_tip, 0.075, 0.01, FLAME_INNER, sides=6)


def build_barracks(origin=(5.2, 0.0, -3.5), yaw=-35.0, t=0.0):
    """
    Build a Stone Age dome barracks with an attached flickering fire lamp.
    Returns a flat list of (x, y, z, nx, ny, nz, r, g, b).
    """
    mesh = BarracksMeshBuilder(origin=origin, yaw=yaw)
    mesh.dome(radius=2.1, height=2.2, stacks=10, sectors=20)
    mesh.wood_ribs(radius=2.14, height=2.24, count=8, segs=6)
    mesh.stone_foundation(radius=2.15, count=14)
    mesh.doorway(radius=2.05)
    mesh.attached_fire_lamp(radius=2.05, t=t)
    return mesh.vertices
