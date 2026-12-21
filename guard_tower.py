import math


GUARD_TOWER_RADIUS = 1.25
GUARD_TOWER_COST = 65


def _emit_quad(out, p0, p1, p2, p3, n, col):
    out.extend((*p0, *n, *col))
    out.extend((*p1, *n, *col))
    out.extend((*p2, *n, *col))
    out.extend((*p0, *n, *col))
    out.extend((*p2, *n, *col))
    out.extend((*p3, *n, *col))


def _rot_y(x, z, cy, sy):
    return x * cy + z * sy, -x * sy + z * cy


def build_guard_tower(origin=(0.0, 0.0, 0.0), yaw=0.0, t=0.0):
    """Build a compact-footprint, tall wooden/stone guard tower (9-float stride)."""
    ox, oy, oz = origin
    rad = math.radians(yaw)
    cy, sy = math.cos(rad), math.sin(rad)
    verts = []

    def xform(lx, ly, lz):
        wx, wz = _rot_y(lx, lz, cy, sy)
        return (ox + wx, oy + ly, oz + wz)

    def add_box(x0, y0, z0, x1, y1, z1, col):
        c000 = xform(x0, y0, z0)
        c100 = xform(x1, y0, z0)
        c110 = xform(x1, y1, z0)
        c010 = xform(x0, y1, z0)
        c001 = xform(x0, y0, z1)
        c101 = xform(x1, y0, z1)
        c111 = xform(x1, y1, z1)
        c011 = xform(x0, y1, z1)

        def nrm(lx, ly, lz):
            nx, nz = _rot_y(lx, lz, cy, sy)
            ln = math.hypot(nx, ly, nz) or 1.0
            return (nx / ln, ly / ln, nz / ln)

        _emit_quad(verts, c001, c101, c111, c011, nrm(0, 0, 1), col)
        _emit_quad(verts, c100, c000, c010, c110, nrm(0, 0, -1), col)
        _emit_quad(verts, c101, c100, c110, c111, nrm(1, 0, 0), col)
        _emit_quad(verts, c000, c001, c011, c010, nrm(-1, 0, 0), col)
        _emit_quad(verts, c011, c111, c110, c010, nrm(0, 1, 0), col)
        _emit_quad(verts, c000, c100, c101, c001, nrm(0, -1, 0), col)

    # Compact stone plinth (narrower than barracks/camp)
    add_box(-1.05, 0.0, -1.05, 1.05, 0.55, 1.05, (0.44, 0.42, 0.39))

    # 4 corner timber legs rising tall
    leg_col = (0.36, 0.24, 0.14)
    for sx in (-0.78, 0.56):
        for sz in (-0.78, 0.56):
            add_box(sx, 0.55, sz, sx + 0.22, 4.15, sz + 0.22, leg_col)

    # Cross-bracing bands on shaft
    brace_col = (0.28, 0.19, 0.12)
    for y_band in (1.55, 2.85):
        add_box(-0.85, y_band, 0.72, 0.85, y_band + 0.16, 0.88, brace_col)
        add_box(-0.85, y_band, -0.88, 0.85, y_band + 0.16, -0.72, brace_col)
        add_box(0.72, y_band, -0.85, 0.88, y_band + 0.16, 0.85, brace_col)
        add_box(-0.88, y_band, -0.85, -0.72, y_band + 0.16, 0.85, brace_col)

    # Elevated watch deck
    add_box(-1.18, 4.05, -1.18, 1.18, 4.38, 1.18, (0.48, 0.33, 0.20))

    # Parapet / trim rail (team-color trim picks up higher/saturated bands)
    trim_col = (0.62, 0.50, 0.24)
    add_box(-1.18, 4.38, 1.02, 1.18, 4.86, 1.18, trim_col)
    add_box(-1.18, 4.38, -1.18, 1.18, 4.86, -1.02, trim_col)
    add_box(1.02, 4.38, -1.02, 1.18, 4.86, 1.02, trim_col)
    add_box(-1.18, 4.38, -1.02, -1.02, 4.86, 1.02, trim_col)

    # Tall pitched canopy + spire
    roof_tiers = (
        (1.08, 4.86, 5.28, (0.42, 0.28, 0.17)),
        (0.76, 5.28, 5.72, (0.37, 0.25, 0.15)),
        (0.42, 5.72, 6.18, (0.33, 0.22, 0.14)),
    )
    flutter = 0.04 * math.sin(t * 4.5)
    for half_w, y_bot, y_top, col in roof_tiers:
        add_box(-half_w, y_bot, -half_w, half_w, y_top, half_w, col)
    add_box(-0.10, 6.18, -0.10, 0.10 + flutter, 6.72, 0.10, (0.72, 0.60, 0.28))

    return verts


class GuardTower:
    def __init__(self, origin, team="player", state="active", hp=320.0, max_hp=320.0):
        self.origin = (float(origin[0]), float(origin[1]), float(origin[2]))
        self.team = team
        self.state = state
        self.hp = float(hp)
        self.max_hp = float(max_hp)
        self.radius = GUARD_TOWER_RADIUS
        self.visible = True
        self.burning = False
        self.cooldown = 0.0
