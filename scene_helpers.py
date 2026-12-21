import math
from oak import cross, dot, sub, unit
from warrior import LimbPose as WarriorLimbPose, WarriorPose
from worker import LimbPose as WorkerLimbPose, WorkerPose
from camp import CAMP_OBSTACLE_RADIUS


def look_at(eye, tgt, up):
    f = unit(sub(tgt, eye))
    s = unit(cross(f, up))
    u = cross(s, f)
    return [
        s[0], u[0], -f[0], 0.0,
        s[1], u[1], -f[1], 0.0,
        s[2], u[2], -f[2], 0.0,
        -dot(s, eye), -dot(u, eye), dot(f, eye), 1.0,
    ]


def perspective(fov, aspect, near, far):
    q = 1.0 / math.tan(fov * 0.5)
    return [
        q / aspect, 0.0, 0.0, 0.0,
        0.0, q, 0.0, 0.0,
        0.0, 0.0, (far + near) / (near - far), -1.0,
        0.0, 0.0, 2.0 * far * near / (near - far), 0.0,
    ]


def matmul(a, b):
    out = [0.0] * 16
    for col in range(4):
        for row in range(4):
            out[col * 4 + row] = sum(a[k * 4 + row] * b[col * 4 + k] for k in range(4))
    return out


def project_mvp_to_screen(mvp, world_pt, win_size):
    win_w, win_h = win_size
    if win_w <= 0 or win_h <= 0:
        return None
    x, y, z = world_pt
    cx = mvp[0] * x + mvp[4] * y + mvp[8] * z + mvp[12]
    cy = mvp[1] * x + mvp[5] * y + mvp[9] * z + mvp[13]
    cw = mvp[3] * x + mvp[7] * y + mvp[11] * z + mvp[15]
    if cw <= 1e-6:
        return None
    ndc_x = cx / cw
    ndc_y = cy / cw
    return (ndc_x * 0.5 + 0.5) * win_w, (0.5 - ndc_y * 0.5) * win_h


def _ray_sphere_dist(origin, ray_dir, center, radius):
    ox, oy, oz = origin
    dx, dy, dz = ray_dir
    cx, cy, cz = center
    fx, fy, fz = ox - cx, oy - cy, oz - cz
    b = 2.0 * (fx * dx + fy * dy + fz * dz)
    c = (fx * fx + fy * fy + fz * fz) - radius * radius
    disc = b * b - 4.0 * c
    if disc < 0.0:
        return None
    t = (-b - math.sqrt(disc)) * 0.5
    if t < 0.0:
        t = (-b + math.sqrt(disc)) * 0.5
    return t if t >= 0.0 else None


def init_selection_state(camp):
    if not hasattr(camp, "selected_unit_indices"):
        camp.selected_unit_indices = set()
    if not hasattr(camp, "selected_barracks_indices"):
        camp.selected_barracks_indices = set()
    if not hasattr(camp, "selected_tower_indices"):
        camp.selected_tower_indices = set()
    if not hasattr(camp, "selected_camp"):
        camp.selected_camp = False
    if not hasattr(camp, "selected_tree_indices"):
        camp.selected_tree_indices = set()


def clear_all_selection(camp):
    camp.selected_unit_indices = set()
    camp.selected_barracks_indices = set()
    camp.selected_tower_indices = set()
    camp.selected_camp = False
    camp.selected_tree_indices = set()


def only_workers_selected(camp):
    """True only when 1+ units are selected and every single selected unit is a worker."""
    selected = getattr(camp, "selected_unit_indices", ())
    if not selected:
        return False
    if getattr(camp, "selected_barracks_indices", ()):
        return False
    if getattr(camp, "selected_tower_indices", ()):
        return False
    if getattr(camp, "selected_camp", False):
        return False
    if getattr(camp, "selected_tree_indices", ()):
        return False
    for idx in selected:
        if idx < 0 or idx >= len(camp.units):
            return False
        if getattr(camp.units[idx], "role", None) != "worker":
            return False
    return True


def resolve_box_selection(
    camp,
    matched_units,
    matched_barracks,
    matched_towers,
    camp_in_box,
    matched_trees,
    additive=False,
):
    """
    Selection rules (multi-select friendly):
    - Units + any buildings/trees/props -> ONLY the matched units.
    - No units + 1+ non-units -> if additive, toggle/add them; otherwise select that single item (or all if solo box).
    - Empty box -> clear unless additive.
    """
    units = list(dict.fromkeys(matched_units))
    barracks = list(dict.fromkeys(matched_barracks))
    towers = list(dict.fromkeys(matched_towers))
    trees = list(dict.fromkeys(matched_trees))
    non_units = [("barracks", i) for i in barracks]
    non_units.extend(("tower", i) for i in towers)
    if camp_in_box:
        non_units.append(("camp", 0))
    non_units.extend(("tree", i) for i in trees)

    if additive:
        prev_units = set(getattr(camp, "selected_unit_indices", ()))
        if units:
            camp.selected_unit_indices = prev_units | set(units)
            camp.selected_barracks_indices = set()
            camp.selected_tower_indices = set()
            camp.selected_camp = False
            camp.selected_tree_indices = set()
        elif len(non_units) == 1:
            kind, idx = non_units[0]
            camp.selected_unit_indices = set()
            if kind == "barracks":
                s = set(getattr(camp, "selected_barracks_indices", ()))
                s.symmetric_difference_update({idx})
                camp.selected_barracks_indices = s
                camp.selected_tower_indices = set()
                camp.selected_camp = False
                camp.selected_tree_indices = set()
            elif kind == "tower":
                s = set(getattr(camp, "selected_tower_indices", ()))
                s.symmetric_difference_update({idx})
                camp.selected_tower_indices = s
                camp.selected_barracks_indices = set()
                camp.selected_camp = False
                camp.selected_tree_indices = set()
            elif kind == "camp":
                camp.selected_camp = not getattr(camp, "selected_camp", False)
                camp.selected_barracks_indices = set()
                camp.selected_tower_indices = set()
                camp.selected_tree_indices = set()
            elif kind == "tree":
                s = set(getattr(camp, "selected_tree_indices", ()))
                s.symmetric_difference_update({idx})
                camp.selected_tree_indices = s
                camp.selected_barracks_indices = set()
                camp.selected_tower_indices = set()
                camp.selected_camp = False
    else:
        clear_all_selection(camp)
        if units:
            camp.selected_unit_indices = set(units)
        elif non_units:
            kind, idx = non_units[0]
            if kind == "barracks":
                camp.selected_barracks_indices = {idx}
            elif kind == "tower":
                camp.selected_tower_indices = {idx}
            elif kind == "camp":
                camp.selected_camp = True
            elif kind == "tree":
                camp.selected_tree_indices = {idx}

    return camp.selected_unit_indices


def select_in_box_mvp(camp, towers, mvp, win_size, camp_origin, x0, y0, x1, y1, additive=False):
    min_x, max_x = min(x0, x1), max(x0, x1)
    min_y, max_y = min(y0, y1), max(y0, y1)

    def in_box(pt):
        return pt is not None and (min_x <= pt[0] <= max_x) and (min_y <= pt[1] <= max_y)

    matched_units = []
    for idx, u in enumerate(camp.units):
        ux, uy, uz = getattr(u, "center", (u.pos[0], 1.05, u.pos[2]))
        if in_box(project_mvp_to_screen(mvp, (ux, uy, uz), win_size)) or in_box(
            project_mvp_to_screen(mvp, (u.pos[0], 0.2, u.pos[2]), win_size)
        ):
            matched_units.append(idx)

    matched_barracks = [
        idx for idx, b in enumerate(camp.barracks_list)
        if getattr(b, "visible", True)
        and in_box(project_mvp_to_screen(mvp, (b.origin[0], b.origin[1] + 1.2, b.origin[2]), win_size))
    ]
    matched_towers = [
        idx for idx, tw in enumerate(towers)
        if getattr(tw, "visible", True)
        and (
            in_box(project_mvp_to_screen(mvp, (tw.origin[0], tw.origin[1] + 1.2, tw.origin[2]), win_size))
            or in_box(project_mvp_to_screen(mvp, (tw.origin[0], tw.origin[1] + 4.6, tw.origin[2]), win_size))
        )
    ]
    camp_in_box = in_box(
        project_mvp_to_screen(mvp, (camp_origin[0], camp_origin[1] + 1.4, camp_origin[2]), win_size)
    )
    matched_trees = [
        idx for idx, tr in enumerate(camp.trees)
        if getattr(tr, "visible", True)
        and in_box(project_mvp_to_screen(mvp, (tr.origin[0], tr.origin[1] + 1.8, tr.origin[2]), win_size))
    ]
    return resolve_box_selection(
        camp, matched_units, matched_barracks, matched_towers, camp_in_box, matched_trees, additive
    )


def pick_single_entity_ray(camp, towers, ray_origin, ray_dir, camp_origin, additive=False):
    candidates = []
    for idx, u in enumerate(camp.units):
        ux, uy, uz = getattr(u, "center", (u.pos[0], 1.05, u.pos[2]))
        d = _ray_sphere_dist(ray_origin, ray_dir, (ux, uy, uz), 1.05)
        if d is not None:
            candidates.append((d, "unit", idx))
    for idx, b in enumerate(camp.barracks_list):
        if getattr(b, "visible", True):
            d = _ray_sphere_dist(ray_origin, ray_dir, (b.origin[0], b.origin[1] + 1.3, b.origin[2]), max(1.8, b.radius * 0.75))
            if d is not None:
                candidates.append((d, "barracks", idx))
    for idx, tw in enumerate(towers):
        if getattr(tw, "visible", True):
            d_low = _ray_sphere_dist(ray_origin, ray_dir, (tw.origin[0], tw.origin[1] + 1.4, tw.origin[2]), 1.35)
            d_high = _ray_sphere_dist(ray_origin, ray_dir, (tw.origin[0], tw.origin[1] + 4.8, tw.origin[2]), 1.45)
            ds = [x for x in (d_low, d_high) if x is not None]
            if ds:
                candidates.append((min(ds), "tower", idx))
    d_camp = _ray_sphere_dist(ray_origin, ray_dir, (camp_origin[0], camp_origin[1] + 1.4, camp_origin[2]), CAMP_OBSTACLE_RADIUS * 0.85)
    if d_camp is not None:
        candidates.append((d_camp, "camp", 0))
    for idx, tr in enumerate(camp.trees):
        if getattr(tr, "visible", True):
            d = _ray_sphere_dist(ray_origin, ray_dir, (tr.origin[0], tr.origin[1] + 1.9, tr.origin[2]), 1.55)
            if d is not None:
                candidates.append((d, "tree", idx))

    if not candidates:
        if not additive:
            clear_all_selection(camp)
        return None

    candidates.sort(key=lambda item: item[0])
    _, kind, idx = candidates[0]

    if additive:
        if kind == "unit":
            s = set(getattr(camp, "selected_unit_indices", ()))
            s.symmetric_difference_update({idx})
            camp.selected_unit_indices = s
            camp.selected_barracks_indices = set()
            camp.selected_tower_indices = set()
            camp.selected_camp = False
            camp.selected_tree_indices = set()
        elif kind == "barracks":
            camp.selected_unit_indices = set()
            s = set(getattr(camp, "selected_barracks_indices", ()))
            s.symmetric_difference_update({idx})
            camp.selected_barracks_indices = s
            camp.selected_tower_indices = set()
            camp.selected_camp = False
            camp.selected_tree_indices = set()
        elif kind == "tower":
            camp.selected_unit_indices = set()
            s = set(getattr(camp, "selected_tower_indices", ()))
            s.symmetric_difference_update({idx})
            camp.selected_tower_indices = s
            camp.selected_barracks_indices = set()
            camp.selected_camp = False
            camp.selected_tree_indices = set()
        elif kind == "camp":
            camp.selected_unit_indices = set()
            camp.selected_barracks_indices = set()
            camp.selected_tower_indices = set()
            camp.selected_camp = not getattr(camp, "selected_camp", False)
            camp.selected_tree_indices = set()
        elif kind == "tree":
            camp.selected_unit_indices = set()
            s = set(getattr(camp, "selected_tree_indices", ()))
            s.symmetric_difference_update({idx})
            camp.selected_tree_indices = s
            camp.selected_barracks_indices = set()
            camp.selected_tower_indices = set()
            camp.selected_camp = False
    else:
        clear_all_selection(camp)
        if kind == "unit":
            camp.selected_unit_indices = {idx}
        elif kind == "barracks":
            camp.selected_barracks_indices = {idx}
        elif kind == "tower":
            camp.selected_tower_indices = {idx}
        elif kind == "camp":
            camp.selected_camp = True
        elif kind == "tree":
            camp.selected_tree_indices = {idx}

    return kind, idx


def format_selection_log(camp):
    names = [camp.units[i].name for i in sorted(getattr(camp, "selected_unit_indices", ()))]
    names.extend(f"Barracks {i + 1}" for i in sorted(getattr(camp, "selected_barracks_indices", ())))
    names.extend(f"Guard Tower {i + 1}" for i in sorted(getattr(camp, "selected_tower_indices", ())))
    if getattr(camp, "selected_camp", False):
        names.append("Camp")
    names.extend(f"Tree {i + 1}" for i in sorted(getattr(camp, "selected_tree_indices", ())))
    return ", ".join(names) or "none"


def dim_vertices(verts, factor=0.45):
    out = list(verts)
    for i in range(6, len(out), 9):
        out[i] *= factor
        out[i + 1] *= factor
        out[i + 2] *= factor
    return out


def make_tree_model_matrix(origin, fall_angle_deg=0.0, fall_yaw_deg=0.0, scale=1.0):
    ox, oy, oz = origin
    rf = math.radians(fall_angle_deg)
    ry = math.radians(fall_yaw_deg)
    cf, sf = math.cos(rf), math.sin(rf)
    cy, sy = math.cos(ry), math.sin(ry)
    s = scale
    return [
        cy * s, 0.0, -sy * s, 0.0,
        sy * sf * s, cf * s, cy * sf * s, 0.0,
        sy * cf * s, -sf * s, cy * cf * s, 0.0,
        ox, oy, oz, 1.0,
    ]


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def ease_out_cubic(x):
    t = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - t) ** 3


def _phase_window(x, start, peak, end):
    if x <= start or x >= end:
        return 0.0
    return smoothstep(start, peak, x) if x < peak else (1.0 - smoothstep(peak, end, x))


def make_warrior_pose(unit_state, t, moving=False, attack=0.0):
    attack = max(0.0, min(1.0, attack))
    if moving:
        s, c = math.sin(unit_state.walk_phase), math.cos(unit_state.walk_phase)
        bob = abs(s) * 0.06
        l_up, l_low = s * 32.0, max(0.0, -s) * 42.0 + 10.0
        r_up, r_low = -s * 32.0, max(0.0, s) * 42.0 + 10.0
        la_up, la_low = -s * 26.0 + 12.0, -36.0 - max(0.0, s) * 18.0
        ra_up, ra_low = s * 34.0 - 24.0, -55.0 - abs(c) * 20.0
    else:
        idle = math.sin(t * 2.0 + unit_state.walk_phase)
        bob = idle * 0.015
        l_up, l_low = -10.0, 14.0
        r_up, r_low = 10.0, 14.0
        la_up, la_low = 14.0 + idle * 3.0, -42.0
        ra_up, ra_low = -26.0 - idle * 3.0, -62.0

    windup = _phase_window(attack, 0.02, 0.34, 0.46)
    strike_snap = ease_out_cubic(smoothstep(0.35, 0.58, attack))
    follow_hold = _phase_window(attack, 0.45, 0.64, 0.96)
    recover = smoothstep(0.76, 1.0, attack)
    brace = max(windup * 0.65, strike_snap, follow_hold * 0.85) * (1.0 - recover * 0.75)
    yaw_rad = math.radians(unit_state.yaw)
    lunge = 0.14 * strike_snap + 0.06 * follow_hold
    wx, wy, wz = unit_state.pos

    return WarriorPose(
        root=(wx + math.sin(yaw_rad) * lunge, wy + bob - 0.04 * windup - 0.14 * strike_snap, wz + math.cos(yaw_rad) * lunge),
        body_yaw=unit_state.yaw - windup * 34.0 + strike_snap * 58.0 - recover * 14.0,
        torso_lean=(8.0 if moving else 4.0) * (1.0 - brace * 0.5) - windup * 10.0 + strike_snap * 34.0 + follow_hold * 8.0,
        head_yaw=-windup * 10.0 + strike_snap * 20.0,
        head_pitch=-6.0 * windup + 10.0 * strike_snap,
        left_arm=WarriorLimbPose(la_up * (1.0 - brace) + (-18.0 * windup + 36.0 * strike_snap + 12.0 * follow_hold) * brace, 16.0 + 18.0 * strike_snap, la_low * (1.0 - brace) + (-88.0 * windup - 52.0 * strike_snap) * brace),
        right_arm=WarriorLimbPose(ra_up * (1.0 - brace) + (-148.0 * windup + 52.0 * strike_snap + 18.0 * follow_hold) * brace, -18.0 + (-38.0 * windup + 68.0 * strike_snap + 24.0 * follow_hold) * brace, ra_low * (1.0 - brace) + (-102.0 * windup - 8.0 * strike_snap - 22.0 * follow_hold) * brace),
        left_leg=WarriorLimbPose(l_up * (1.0 - brace) + (-38.0 * windup - 42.0 * strike_snap) * brace, 4.0 + 8.0 * strike_snap, l_low * (1.0 - brace) + (26.0 + 22.0 * strike_snap) * brace),
        right_leg=WarriorLimbPose(r_up * (1.0 - brace) + (24.0 * windup + 38.0 * strike_snap) * brace, -4.0 - 8.0 * strike_snap, r_low * (1.0 - brace) + (18.0 + 14.0 * strike_snap) * brace),
    )


def make_worker_pose(unit_state, t, moving=False, gather=0.0):
    gather = max(0.0, min(1.0, gather))
    if moving:
        s, c = math.sin(unit_state.walk_phase), math.cos(unit_state.walk_phase)
        bob = abs(s) * 0.05
        l_up, l_low = s * 28.0, max(0.0, -s) * 36.0 + 8.0
        r_up, r_low = -s * 28.0, max(0.0, s) * 36.0 + 8.0
        la_up, la_low = -16.0 - s * 16.0, -34.0
        ra_up, ra_low = s * 24.0, -26.0 - abs(c) * 12.0
    else:
        idle = math.sin(t * 2.1 + unit_state.walk_phase)
        bob = idle * 0.012
        l_up, l_low = -6.0, 10.0
        r_up, r_low = 6.0, 10.0
        la_up, la_low = -12.0 + idle * 2.5, -36.0
        ra_up, ra_low = 8.0 - idle * 2.5, -24.0
    swing = _phase_window(gather, 0.05, 0.55, 0.95)
    wx, wy, wz = unit_state.pos
    return WorkerPose(
        root=(wx, wy + bob - 0.08 * swing, wz),
        body_yaw=unit_state.yaw,
        torso_lean=(6.0 if moving else 3.0) + 24.0 * swing,
        head_yaw=0.0,
        head_pitch=12.0 * swing,
        left_arm=WorkerLimbPose(la_up - 56.0 * swing, 12.0, la_low - 28.0 * swing),
        right_arm=WorkerLimbPose(ra_up - 32.0 * swing, -12.0, ra_low - 18.0 * swing),
        left_leg=WorkerLimbPose(l_up, 3.0, l_low),
        right_leg=WorkerLimbPose(r_up, -3.0, r_low),
    )


def build_barracks_damage_fire(origin, yaw_deg, t, hp_ratio):
    ox, oy, oz = origin
    rad_yaw = math.radians(yaw_deg)
    cy, sy = math.cos(rad_yaw), math.sin(rad_yaw)
    intensity = max(0.45, min(1.35, 1.45 - hp_ratio))
    verts = []
    normal = (0.0, 1.0, 0.0)
    clusters = (
        (-1.25, 0.35, 0.95, 0.34, 1.35, 0.0),
        (1.35, 0.35, 0.70, 0.30, 1.20, 1.7),
        (0.10, 1.55, -0.25, 0.46, 1.85, 3.1),
        (-0.85, 1.15, -0.95, 0.32, 1.40, 4.4),
        (1.05, 1.05, -0.85, 0.28, 1.25, 5.2),
    )
    for lx, ly, lz, rad, h, phase in clusters:
        flicker = 0.78 + 0.22 * math.sin(t * 11.5 + phase)
        wx = lx * cy + lz * sy
        wz = -lx * sy + lz * cy
        bx, by, bz = ox + wx, oy + ly, oz + wz
        tx = bx + 0.16 * math.sin(t * 7.2 + phase)
        ty = by + h * flicker * intensity
        tz = bz + 0.12 * math.cos(t * 6.4 + phase * 1.3)
        for i in range(5):
            a0 = 2.0 * math.pi * i / 5 + t * 2.5
            a1 = 2.0 * math.pi * (i + 1) / 5 + t * 2.5
            r_cur = rad * flicker
            p0 = (bx + math.cos(a0) * r_cur, by, bz + math.sin(a0) * r_cur)
            p1 = (bx + math.cos(a1) * r_cur, by, bz + math.sin(a1) * r_cur)
            verts.extend((*p0, *normal, 1.0, 0.42, 0.06))
            verts.extend((*p1, *normal, 1.0, 0.72, 0.14))
            verts.extend((tx, ty, tz, *normal, 1.0, 0.92, 0.38))
    return verts
