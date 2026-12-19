import math

# =====================================================
# PALETTE (LIGHTER)
# =====================================================

LAND_GRASS = (0.48, 0.68, 0.34)
LAND_GRASS_ALT = (0.42, 0.63, 0.30)
LAND_SHORE = (0.76, 0.68, 0.49)
WATER_DEEP = (0.24, 0.56, 0.72)
WATER_SHALLOW = (0.40, 0.72, 0.82)

# =====================================================
# VECTOR MATH (3D)
# =====================================================

def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def unit(a):
    n = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    if n < 1e-9:
        return (0.0, 1.0, 0.0)
    return (a[0] / n, a[1] / n, a[2] / n)


# =====================================================
# SINGLE WATER AREA MASK
# =====================================================

def is_water_cell(x, z, center=(-6.5, -4.5), rx=3.6, rz=2.8):
    """
    Returns True if (x, z) lies inside the single elliptical water area.
    Everything outside is flat land.
    """
    dx = (x - center[0]) / rx
    dz = (z - center[1]) / rz
    return (dx * dx + dz * dz) <= 1.0


def water_edge_factor(x, z, center=(-6.5, -4.5), rx=3.6, rz=2.8):
    """0.0 at center of the pond, 1.0 at the shoreline."""
    dx = (x - center[0]) / rx
    dz = (z - center[1]) / rz
    return min(1.0, math.sqrt(dx * dx + dz * dz))


# =====================================================
# MESH BUILDER
# =====================================================

def _push_triangle(vertices, a, b, c, color):
    n = unit(cross(sub(b, a), sub(c, a)))
    for p in (a, b, c):
        vertices.extend((*p, *n, *color))


def _push_quad(vertices, a, b, c, d, color):
    _push_triangle(vertices, a, b, c, color)
    _push_triangle(vertices, a, c, d, color)


def build_terrain(
    size=40.0,
    divisions=40,
    water_center=(-6.5, -4.5),
    water_rx=3.6,
    water_rz=2.8,
    water_level=-0.03,
    t=0.0,
):
    """
    Build a flat terrain mesh where each tile is either land (y=0.0) or part
    of a single water area (y=water_level + subtle ripple).
    Returns a flat list of (x, y, z, nx, ny, nz, r, g, b).
    """
    vertices = []
    half = size * 0.5
    step = size / divisions

    for iz in range(divisions):
        z0 = -half + iz * step
        z1 = z0 + step
        zc = 0.5 * (z0 + z1)

        for ix in range(divisions):
            x0 = -half + ix * step
            x1 = x0 + step
            xc = 0.5 * (x0 + x1)

            if is_water_cell(xc, zc, water_center, water_rx, water_rz):
                edge = water_edge_factor(xc, zc, water_center, water_rx, water_rz)
                ripple0 = 0.015 * math.sin(x0 * 2.2 + z0 * 1.7 + t * 3.0)
                ripple1 = 0.015 * math.sin(x1 * 2.2 + z0 * 1.7 + t * 3.0)
                ripple2 = 0.015 * math.sin(x1 * 2.2 + z1 * 1.7 + t * 3.0)
                ripple3 = 0.015 * math.sin(x0 * 2.2 + z1 * 1.7 + t * 3.0)

                p0 = (x0, water_level + ripple0, z0)
                p1 = (x1, water_level + ripple1, z0)
                p2 = (x1, water_level + ripple2, z1)
                p3 = (x0, water_level + ripple3, z1)

                color = (
                    WATER_DEEP[0] * (1.0 - edge) + WATER_SHALLOW[0] * edge,
                    WATER_DEEP[1] * (1.0 - edge) + WATER_SHALLOW[1] * edge,
                    WATER_DEEP[2] * (1.0 - edge) + WATER_SHALLOW[2] * edge,
                )
            else:
                p0 = (x0, 0.0, z0)
                p1 = (x1, 0.0, z0)
                p2 = (x1, 0.0, z1)
                p3 = (x0, 0.0, z1)

                near_water = water_edge_factor(xc, zc, water_center, water_rx * 1.18, water_rz * 1.18) < 1.0
                if near_water:
                    color = LAND_SHORE
                else:
                    color = LAND_GRASS if ((ix + iz) % 2 == 0) else LAND_GRASS_ALT

            _push_quad(vertices, p0, p1, p2, p3, color)

    return vertices
