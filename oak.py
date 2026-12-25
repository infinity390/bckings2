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
    return (0.0, 1.0, 0.0) if n < 1e-9 else mul(a, 1.0 / n)


def frame(direction):
    d = unit(direction)
    helper = (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0)
    u = unit(cross(d, helper))
    return d, u, unit(cross(d, u))


def child_direction(parent, theta, elevation):
    d, u, v = frame(parent)
    radial = add(mul(u, math.cos(theta)), mul(v, math.sin(theta)))
    return unit(add(mul(d, math.cos(elevation)), mul(radial, math.sin(elevation))))


class OakMeshBuilder:
    def __init__(self, scale=1.0, bark=BARK_COLOR, leaf_colors=LEAF_COLORS):
        self.scale = scale
        self.bark = bark
        self.leaf_colors = leaf_colors
        self.leaf_index = 0
        self.vertices = []

    def _pt(self, p):
        return (p[0] * self.scale, p[1] * self.scale, p[2] * self.scale)

    def triangle(self, a, b, c, color):
        n = unit(cross(sub(b, a), sub(c, a)))
        for p in (a, b, c):
            self.vertices.extend((*self._pt(p), *n, *color))

    def quad(self, a, b, c, d, color):
        self.triangle(a, b, c, color)
        self.triangle(a, c, d, color)

    def cylinder(self, start, end, r1, r2, color, sides=10):
        axis = unit(sub(end, start))
        helper = (0, 0, 1) if abs(axis[2]) < 0.9 else (1, 0, 0)
        u = unit(cross(axis, helper))
        v = unit(cross(axis, u))
        rings = [
            [
                add(center, add(mul(u, radius * math.cos(2 * PI * k / sides)), mul(v, radius * math.sin(2 * PI * k / sides))))
                for k in range(sides)
            ]
            for center, radius in ((start, r1), (end, r2))
        ]
        for k in range(sides):
            n = (k + 1) % sides
            self.quad(rings[0][k], rings[0][n], rings[1][n], rings[1][k], color)

    def leaf(self, position, direction, size):
        d, u, _ = frame(direction)
        color = self.leaf_colors[self.leaf_index % len(self.leaf_colors)]
        self.leaf_index += 1
        for k in range(16):
            t1, t2 = k / 16, (k + 1) / 16
            w1 = size * 0.32 * (max(0.0, math.sin(PI * t1)) ** 0.7) * (0.72 + 0.38 * math.cos(6 * PI * t1))
            w2 = size * 0.32 * (max(0.0, math.sin(PI * t2)) ** 0.7) * (0.72 + 0.38 * math.cos(6 * PI * t2))
            p1, p2 = add(position, mul(d, size * t1)), add(position, mul(d, size * t2))
            a, b = add(p1, mul(u, w1)), sub(p1, mul(u, w1))
            c, e = sub(p2, mul(u, w2)), add(p2, mul(u, w2))
            self.quad(a, b, c, e, color)
            self.quad(e, c, b, a, color)

    def grow(self, start, direction, length, radius, depth):
        direction = unit(direction)
        end = add(start, mul(direction, length))
        self.cylinder(start, end, radius, radius * 0.68, self.bark)
        if depth == 0:
            d, u, v = frame(direction)
            for k in range(11):
                angle = 2 * PI * k / 11
                radial = add(mul(u, math.cos(angle)), mul(v, math.sin(angle)))
                self.leaf(add(end, mul(radial, 0.09)), unit(add(mul(d, 0.45), radial)), 0.27)
            return
        for theta in (0, PI):
            self.grow(end, child_direction(direction, theta, math.radians(36)), length * 0.70, radius * 0.65, depth - 1)


def build_oak_tree(scale=1.65):
    mesh = OakMeshBuilder(scale=scale)
    mesh.cylinder((0, 0, 0), (0, 3.8, 0), 0.23, 0.12, mesh.bark, 14)
    for level in range(3):
        y = 1.8 + level * 0.65
        length = 1.75 - level * 0.22
        for k in range(8):
            theta = 2 * PI * k / 8 + (level % 2) * PI / 8
            direction = (math.cos(theta) * 0.82, 0.57, math.sin(theta) * 0.82)
            mesh.grow((0, y, 0), direction, length, 0.105 - level * 0.015, 3)
    return mesh.vertices
