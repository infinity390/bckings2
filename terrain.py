import math

SIZE = 40.0
DIVISIONS = 40
WATER_CENTER = (-6.5, -4.5)
WATER_RX = 3.6
WATER_RZ = 2.8
WATER_LEVEL = -0.14

_LAND_CACHE = {}


def _hash2(ix, iz):
    n = (ix * 374761393 + iz * 668265263) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / float(0xFFFFFF)


def _smooth(t):
    return t * t * (3.0 - 2.0 * t)


def _value_noise(x, z):
    ix = math.floor(x)
    iz = math.floor(z)
    fx = _smooth(x - ix)
    fz = _smooth(z - iz)

    v00 = _hash2(ix, iz)
    v10 = _hash2(ix + 1, iz)
    v01 = _hash2(ix, iz + 1)
    v11 = _hash2(ix + 1, iz + 1)

    a = v00 + (v10 - v00) * fx
    b = v01 + (v11 - v01) * fx
    return a + (b - a) * fz


def _fbm(x, z, octaves=2):
    total = 0.0
    amp = 0.5
    freq = 1.0
    norm = 0.0
    for _ in range(octaves):
        total += _value_noise(x * freq, z * freq) * amp
        norm += amp
        amp *= 0.5
        freq *= 2.03
    return total / norm


def _clamp01(v):
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else v)


def _lerp(a, b, t):
    return a + (b - a) * t


def _lerp3(c0, c1, t):
    return (
        _lerp(c0[0], c1[0], t),
        _lerp(c0[1], c1[1], t),
        _lerp(c0[2], c1[2], t),
    )


def _water_metric(x, z, center=WATER_CENTER, rx=WATER_RX, rz=WATER_RZ):
    cx, cz = center
    dx = (x - cx) / rx
    dz = (z - cz) / rz
    warp = 0.12 * (_fbm(x * 0.22 + 11.3, z * 0.22 - 4.7, octaves=2) - 0.5)
    return math.hypot(dx, dz) + warp


def is_water_cell(x, z, center=WATER_CENTER, rx=WATER_RX, rz=WATER_RZ):
    return _water_metric(x, z, center, rx, rz) <= 1.0


def terrain_height(x, z, center=WATER_CENTER, rx=WATER_RX, rz=WATER_RZ):
    edge_dist = max(abs(x), abs(z)) / (SIZE * 0.5)
    hill_mask = _clamp01((edge_dist - 0.22) / 0.78)
    raw_hill = (_fbm(x * 0.085 + 3.1, z * 0.085 + 7.4, octaves=2) - 0.45) * 2.0 * hill_mask

    camp_dist = math.hypot(x - 2.6, z + 0.8)
    flatten = _clamp01((camp_dist - 4.5) / 5.5)
    y = max(0.0, raw_hill * (0.25 + 0.75 * flatten))

    wm = _water_metric(x, z, center, rx, rz)
    if wm < 1.35:
        t = _clamp01((1.35 - wm) / 0.35)
        basin = -0.78 * (t * t * (3.0 - 2.0 * t))
        y = min(y, basin)
    return y


def _tri_normal(p0, p1, p2):
    ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    n = math.sqrt(nx * nx + ny * ny + nz * nz)
    if n < 1e-8:
        return (0.0, 1.0, 0.0)
    return (nx / n, ny / n, nz / n)


def _land_color(x, z, y, water_center=WATER_CENTER, water_rx=WATER_RX, water_rz=WATER_RZ):
    macro = _fbm(x * 0.11 + 1.7, z * 0.11 - 9.2, octaves=2)
    detail = _value_noise(x * 0.65, z * 0.65)

    grass_dry = (0.36, 0.39, 0.20)
    grass_lush = (0.21, 0.34, 0.15)
    moss_oak = (0.16, 0.27, 0.13)
    dirt_camp = (0.43, 0.35, 0.24)
    sand_shore = (0.54, 0.46, 0.32)
    mud_wet = (0.27, 0.21, 0.15)

    col = _lerp3(grass_dry, grass_lush, _clamp01(macro * 1.25))
    col = _lerp3(col, (col[0] * 0.88, col[1] * 0.92, col[2] * 0.90), (detail - 0.5) * 0.35)

    oak_t = 1.0 - _clamp01(math.hypot(x, z) / 5.2)
    col = _lerp3(col, moss_oak, oak_t * 0.45)

    camp_t = 1.0 - _clamp01(math.hypot(x - 3.6, z + 1.4) / 5.6)
    col = _lerp3(col, dirt_camp, camp_t * 0.52)

    wm = _water_metric(x, z, water_center, water_rx, water_rz)
    if wm < 1.32:
        shore_t = 1.0 - _clamp01(abs(wm - 1.04) / 0.28)
        col = _lerp3(col, sand_shore, shore_t * 0.72)
    if wm < 1.02 or y < WATER_LEVEL:
        wet_t = _clamp01((1.02 - wm) / 0.20)
        col = _lerp3(col, mud_wet, wet_t * 0.85)

    return col


def build_terrain_parts(
    size=SIZE,
    divisions=DIVISIONS,
    water_center=WATER_CENTER,
    water_rx=WATER_RX,
    water_rz=WATER_RZ,
):
    key = (size, divisions, water_center, water_rx, water_rz)
    cached = _LAND_CACHE.get(key)
    if cached is not None:
        return cached

    land_verts = []
    water_cells = []
    half = size * 0.5
    step = size / divisions

    heights = [
        [
            terrain_height(
                -half + ix * step,
                -half + iz * step,
                center=water_center,
                rx=water_rx,
                rz=water_rz,
            )
            for ix in range(divisions + 1)
        ]
        for iz in range(divisions + 1)
    ]

    for iz in range(divisions):
        z0 = -half + iz * step
        z1 = z0 + step
        for ix in range(divisions):
            x0 = -half + ix * step
            x1 = x0 + step

            p00 = (x0, heights[iz][ix], z0)
            p10 = (x1, heights[iz][ix + 1], z0)
            p11 = (x1, heights[iz + 1][ix + 1], z1)
            p01 = (x0, heights[iz + 1][ix], z1)

            c00 = _land_color(x0, z0, p00[1], water_center, water_rx, water_rz)
            c10 = _land_color(x1, z0, p10[1], water_center, water_rx, water_rz)
            c11 = _land_color(x1, z1, p11[1], water_center, water_rx, water_rz)
            c01 = _land_color(x0, z1, p01[1], water_center, water_rx, water_rz)

            n0 = _tri_normal(p00, p11, p10)
            for p, c in ((p00, c00), (p11, c11), (p10, c10)):
                land_verts.extend((*p, *n0, *c))

            n1 = _tri_normal(p00, p01, p11)
            for p, c in ((p00, c00), (p01, c01), (p11, c11)):
                land_verts.extend((*p, *n1, *c))

            cx = (x0 + x1) * 0.5
            cz = (z0 + z1) * 0.5
            if is_water_cell(cx, cz, water_center, water_rx, water_rz):
                water_cells.append((x0, x1, z0, z1, cx, cz))

    _LAND_CACHE[key] = (land_verts, water_cells)
    return land_verts, water_cells


def build_water_vertices(water_cells, t=0.0):
    verts = []
    wn = (0.0, 1.0, 0.0)
    for x0, x1, z0, z1, cx, cz in water_cells:
        ripple = 0.02 * math.sin(t * 2.2 + cx * 1.4 + cz * 1.1)
        wy = WATER_LEVEL + ripple
        w00 = (x0, wy, z0)
        w10 = (x1, wy, z0)
        w11 = (x1, wy, z1)
        w01 = (x0, wy, z1)

        shimmer = 0.5 + 0.5 * math.sin(t * 1.6 + cx * 0.9 - cz * 1.2)
        wc = (0.12 + 0.05 * shimmer, 0.34 + 0.09 * shimmer, 0.46 + 0.11 * shimmer)
        for p in (w00, w11, w10, w00, w01, w11):
            verts.extend((*p, *wn, *wc))
    return verts


def build_terrain(
    size=SIZE,
    divisions=DIVISIONS,
    water_center=WATER_CENTER,
    water_rx=WATER_RX,
    water_rz=WATER_RZ,
    t=0.0,
):
    land_verts, water_cells = build_terrain_parts(size, divisions, water_center, water_rx, water_rz)
    return land_verts + build_water_vertices(water_cells, t=t)
