import math

PI = math.pi
BARK_COLOR = (0.25, 0.13, 0.065)

LEAF_COLORS = [
    (0.035, 0.22, 0.035),
    (0.055, 0.29, 0.045),
    (0.10, 0.34, 0.055),
    (0.025, 0.16, 0.025),
    (0.16, 0.31, 0.045),
]

# =====================================================
# VECTOR MATHEMATICS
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
        a[0] * b[1] - a[1] * b[0]
    )


def unit(a):
    n = math.sqrt(dot(a, a))
    if n < 1e-9:
        return (0.0, 1.0, 0.0)
    return mul(a, 1.0 / n)


# =====================================================
# LOCAL BRANCH COORDINATE FRAME
# =====================================================

def frame(direction):
    d = unit(direction)
    helper = (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0)
    u = unit(cross(d, helper))
    v = unit(cross(d, u))
    return d, u, v


def child_direction(parent, theta, elevation):
    d, u, v = frame(parent)
    radial = add(mul(u, math.cos(theta)), mul(v, math.sin(theta)))
    return unit(
        add(
            mul(d, math.cos(elevation)),
            mul(radial, math.sin(elevation))
        )
    )


# =====================================================
# MESH BUILDER
# =====================================================

class OakMeshBuilder:
    def __init__(self, bark=BARK_COLOR, leaf_colors=LEAF_COLORS):
        self.bark = bark
        self.leaf_colors = leaf_colors
        self.leaf_index = 0
        self.vertices = []

    def triangle(self, a, b, c, color):
        n = unit(cross(sub(b, a), sub(c, a)))
        for p in (a, b, c):
            self.vertices.extend((*p, *n, *color))

    def quad(self, a, b, c, d, color):
        self.triangle(a, b, c, color)
        self.triangle(a, c, d, color)

    def cylinder(self, start, end, r1, r2, color, sides=10):
        axis = unit(sub(end, start))
        helper = (0, 0, 1) if abs(axis[2]) < 0.9 else (1, 0, 0)
        u = unit(cross(axis, helper))
        v = unit(cross(axis, u))

        rings = []
        for center, radius in ((start, r1), (end, r2)):
            ring = []
            for k in range(sides):
                angle = 2 * PI * k / sides
                offset = add(
                    mul(u, radius * math.cos(angle)),
                    mul(v, radius * math.sin(angle))
                )
                ring.append(add(center, offset))
            rings.append(ring)

        for k in range(sides):
            n = (k + 1) % sides
            self.quad(rings[0][k], rings[0][n], rings[1][n], rings[1][k], color)

    def leaf(self, position, direction, size):
        d, u, _ = frame(direction)
        color = self.leaf_colors[self.leaf_index % len(self.leaf_colors)]
        self.leaf_index += 1

        def point(t, side):
            sin_val = max(0.0, math.sin(PI * t))
            width = size * 0.32 * (sin_val ** 0.7)
            width *= (0.72 + 0.38 * math.cos(6 * PI * t))
            return add(
                add(position, mul(d, size * t)),
                mul(u, width * side)
            )

        for k in range(16):
            t1 = k / 16
            t2 = (k + 1) / 16

            a = point(t1, 1)
            b = point(t1, -1)
            c = point(t2, -1)
            e = point(t2, 1)

            self.quad(a, b, c, e, color)
            self.quad(e, c, b, a, color)

        for k in range(4):
            a = add(position, mul(d, size * k / 4))
            b = add(position, mul(d, size * (k + 1) / 4))
            self.cylinder(a, b, size * 0.009, size * 0.004, (0.38, 0.43, 0.16), 4)

    def grow(self, start, direction, length, radius, depth):
        direction = unit(direction)
        end = add(start, mul(direction, length))
        self.cylinder(start, end, radius, radius * 0.68, self.bark)

        if depth == 0:
            d, u, v = frame(direction)
            for k in range(11):
                angle = 2 * PI * k / 11
                radial = add(mul(u, math.cos(angle)), mul(v, math.sin(angle)))
                leaf_position = add(end, mul(radial, 0.09))
                leaf_direction = unit(add(mul(d, 0.45), radial))
                self.leaf(leaf_position, leaf_direction, 0.27)
            return

        for theta in (0, PI):
            child = child_direction(direction, theta, math.radians(36))
            self.grow(end, child, length * 0.70, radius * 0.65, depth - 1)


def build_oak_tree():
    mesh = OakMeshBuilder()

    # Main trunk
    mesh.cylinder((0, 0, 0), (0, 3.8, 0), 0.23, 0.12, mesh.bark, 14)

    # Primary branches
    for level in range(3):
        y = 1.8 + level * 0.65
        length = 1.75 - level * 0.22

        for k in range(8):
            theta = 2 * PI * k / 8 + (level % 2) * PI / 8
            direction = (math.cos(theta) * 0.82, 0.57, math.sin(theta) * 0.82)
            mesh.grow((0, y, 0), direction, length, 0.105 - level * 0.015, 3)

    return mesh.vertices
