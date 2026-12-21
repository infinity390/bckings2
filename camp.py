import math

CAMP_OBSTACLE_RADIUS = 2.85


def camp_obstacle(origin, padding=0.35):
    return (float(origin[0]), float(origin[2]), CAMP_OBSTACLE_RADIUS + padding)


def ensure_dry_camp_origin(origin, water_center=(-6.5, -4.5), water_rx=3.6, water_rz=2.8, margin=1.6):
    """Nudge origin outside the water ellipse if needed."""
    x, y, z = float(origin[0]), float(origin[1]), float(origin[2])
    wx, wz = water_center
    rx = water_rx + CAMP_OBSTACLE_RADIUS + margin
    rz = water_rz + CAMP_OBSTACLE_RADIUS + margin
    dx = (x - wx) / max(1e-6, rx)
    dz = (z - wz) / max(1e-6, rz)
    dist = math.hypot(dx, dz)
    if dist < 1.0:
        if dist < 1e-6:
            dx, dz = 1.0, 0.0
            dist = 1.0
        scale = 1.0 / dist
        x = wx + dx * rx * scale
        z = wz + dz * rz * scale
    return (x, y, z)


def _rot_y_xz(x, z, yaw_deg):
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    return x * c + z * s, -x * s + z * c


def _transform_vert(p, n, origin, yaw_deg):
    ox, oy, oz = origin
    px, pz = _rot_y_xz(p[0], p[2], yaw_deg)
    nx, nz = _rot_y_xz(n[0], n[2], yaw_deg)
    return (px + ox, p[1] + oy, pz + oz), (nx, n[1], nz)


def _emit_tri(out, p0, p1, p2, normal, color, origin, yaw_deg):
    for p in (p0, p1, p2):
        tp, tn = _transform_vert(p, normal, origin, yaw_deg)
        out.extend((*tp, *tn, *color))


def _emit_quad(out, p0, p1, p2, p3, normal, color, origin, yaw_deg):
    _emit_tri(out, p0, p1, p2, normal, color, origin, yaw_deg)
    _emit_tri(out, p0, p2, p3, normal, color, origin, yaw_deg)


def _box_verts(out, cx, cy, cz, sx, sy, sz, color, origin, yaw_deg):
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    x0, x1 = cx - hx, cx + hx
    y0, y1 = cy - hy, cy + hy
    z0, z1 = cz - hz, cz + hz

    _emit_quad(out, (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (0, 0, 1), color, origin, yaw_deg)
    _emit_quad(out, (x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (0, 0, -1), color, origin, yaw_deg)
    _emit_quad(out, (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0), (-1, 0, 0), color, origin, yaw_deg)
    _emit_quad(out, (x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (1, 0, 0), color, origin, yaw_deg)
    _emit_quad(out, (x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0), (0, 1, 0), color, origin, yaw_deg)
    _emit_quad(out, (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (0, -1, 0), color, origin, yaw_deg)


def _cylinder_verts(out, cx, cz, y0, height, r_bot, r_top, segs, color, origin, yaw_deg):
    y1 = y0 + height
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        p0 = (cx + r_bot * c0, y0, cz + r_bot * s0)
        p1 = (cx + r_bot * c1, y0, cz + r_bot * s1)
        p2 = (cx + r_top * c1, y1, cz + r_top * s1)
        p3 = (cx + r_top * c0, y1, cz + r_top * s0)
        nx = (c0 + c1) * 0.5
        nz = (s0 + s1) * 0.5
        n_len = math.hypot(nx, nz) or 1.0
        n = (nx / n_len, 0.25, nz / n_len)
        _emit_quad(out, p0, p1, p2, p3, n, color, origin, yaw_deg)


def _dome_verts(out, cx, cz, y0, radius, height, rings, segs, color, origin, yaw_deg):
    for r in range(rings):
        t0 = r / rings
        t1 = (r + 1) / rings
        a0 = t0 * (math.pi * 0.5)
        a1 = t1 * (math.pi * 0.5)
        r0 = radius * math.cos(a0)
        r1 = radius * math.cos(a1)
        y_a = y0 + height * math.sin(a0)
        y_b = y0 + height * math.sin(a1)
        for s in range(segs):
            p0_ang = 2.0 * math.pi * s / segs
            p1_ang = 2.0 * math.pi * (s + 1) / segs
            c0, s0 = math.cos(p0_ang), math.sin(p0_ang)
            c1, s1 = math.cos(p1_ang), math.sin(p1_ang)
            p0 = (cx + r0 * c0, y_a, cz + r0 * s0)
            p1 = (cx + r0 * c1, y_a, cz + r0 * s1)
            p2 = (cx + r1 * c1, y_b, cz + r1 * s1)
            p3 = (cx + r1 * c0, y_b, cz + r1 * s0)
            n = (c0 * math.cos(a0), math.sin(a0), s0 * math.cos(a0))
            _emit_quad(out, p0, p1, p2, p3, n, color, origin, yaw_deg)


def _cone_verts(out, cx, cz, y0, height, radius, segs, color, origin, yaw_deg):
    apex = (cx, y0 + height, cz)
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        p0 = (cx + radius * math.cos(a0), y0, cz + radius * math.sin(a0))
        p1 = (cx + radius * math.cos(a1), y0, cz + radius * math.sin(a1))
        nx = math.cos((a0 + a1) * 0.5)
        nz = math.sin((a0 + a1) * 0.5)
        _emit_tri(out, p0, p1, apex, (nx, 0.55, nz), color, origin, yaw_deg)


def build_camp(origin=(0.0, 0.0, 0.0), yaw=0.0, t=0.0):
    """BC Kings-inspired Stone Age camp: domed yurt, hide tent, supply rack, and hearth."""
    verts = []

    stone = (0.48, 0.47, 0.44)
    earth_pad = (0.37, 0.29, 0.20)
    log_dark = (0.25, 0.16, 0.10)
    log_mid = (0.43, 0.30, 0.18)
    thatch = (0.65, 0.52, 0.28)
    hide_main = (0.78, 0.66, 0.43)
    hide_trim = (0.62, 0.32, 0.18)
    bone = (0.86, 0.82, 0.72)
    fire_core = (1.00, 0.64, 0.14)
    fire_tip = (1.00, 0.90, 0.36)

    _box_verts(verts, 0.0, 0.08, 0.0, 5.2, 0.16, 4.6, earth_pad, origin, yaw)
    _box_verts(verts, 0.0, 0.16, 0.0, 4.6, 0.16, 4.0, stone, origin, yaw)

    _cylinder_verts(verts, -0.75, -0.55, 0.24, 1.95, 1.72, 1.62, 12, log_mid, origin, yaw)
    _dome_verts(verts, -0.75, -0.55, 2.12, 1.86, 1.55, 5, 12, thatch, origin, yaw)
    _cylinder_verts(verts, -0.75, -0.55, 3.55, 0.50, 0.46, 0.38, 8, stone, origin, yaw)

    for i in range(10):
        ang = 2.0 * math.pi * i / 10
        sx = -0.75 + math.cos(ang) * 1.78
        sz = -0.55 + math.sin(ang) * 1.78
        _cylinder_verts(verts, sx, sz, 0.20, 2.28, 0.12, 0.09, 5, log_dark, origin, yaw)
    _cylinder_verts(verts, -0.75, -0.55, 1.85, 0.34, 1.74, 1.74, 12, hide_trim, origin, yaw)

    _cone_verts(verts, 1.45, -0.45, 0.22, 2.05, 1.22, 7, hide_main, origin, yaw)
    _cylinder_verts(verts, 1.45, -0.45, 2.18, 0.58, 0.10, 0.07, 5, bone, origin, yaw)
    _cylinder_verts(verts, 1.45, -0.45, 0.22, 0.26, 1.24, 1.16, 7, hide_trim, origin, yaw)

    _cylinder_verts(verts, 0.35, 1.65, 0.22, 2.55, 0.10, 0.08, 5, log_dark, origin, yaw)
    _box_verts(verts, 0.65, 2.45, 1.65, 0.65, 0.32, 0.08, hide_trim, origin, yaw)

    for rx in (-1.95, -1.05):
        _cylinder_verts(verts, rx, 1.25, 0.22, 1.05, 0.09, 0.08, 5, log_dark, origin, yaw)
    _box_verts(verts, -1.50, 1.22, 1.25, 1.15, 0.16, 0.48, bone, origin, yaw)

    for i in range(8):
        ang = 2.0 * math.pi * i / 8
        hx = 0.85 + math.cos(ang) * 0.55
        hz = 1.15 + math.sin(ang) * 0.55
        _box_verts(verts, hx, 0.34, hz, 0.24, 0.26, 0.22, stone, origin, yaw)

    flicker = 0.85 + 0.22 * math.sin(t * 9.0)
    _cone_verts(verts, 0.85, 1.15, 0.26, 0.78 * flicker, 0.30, 6, fire_core, origin, yaw)
    _cone_verts(verts, 0.85, 1.15, 0.58, 0.44 * flicker, 0.15, 5, fire_tip, origin, yaw)

    return verts
