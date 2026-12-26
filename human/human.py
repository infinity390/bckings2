import math
import json
import numpy as np
from OpenGL.GL import *
from .skeleton import JOINTS, matrix
from .animations import ANIMATIONS
from .body import loft, blob

SKIN = [(.96,.80,.69),(.87,.67,.52),(.72,.52,.38),(.55,.36,.24),(.34,.21,.14)]
CLOTH = [(.15,.35,.65),(.70,.12,.15),(.12,.45,.30),(.90,.90,.88),(.08,.08,.10),(.55,.25,.55),(.75,.60,.35)]
HAIR = [(.05,.03,.02),(.25,.13,.06),(.55,.30,.12),(.85,.70,.40),(.55,.55,.55)]

VULVA_PINK = (0.95, 0.48, 0.60)
VULVA_INNER = (0.76, 0.28, 0.40)
def girl_init(girl):
    girl.outfit = "lingerie"
    girl.heading = 0.0
    girl.wear_bra = True
    girl.wear_panty = False
    girl.wear_stockings = True
    return girl
EXIT_PATH = [
    (-28.75, -10.2),
    (-29.8, -6.0),
]
def update_girl_behavior(h, state, dt, player_x, player_z, player_foot, armed):
    near = armed and abs(player_foot - h.position[1]) < 2.0 and (
        math.hypot(player_x - h.position[0], player_z - h.position[2]) < 4.2
    )
    if state["phase"] == "squat":
        if near:
            state["phase"] = "wave"
            state["wave_timer"] = 0.0
            h.play("wave")
    elif state["phase"] == "wave":
        state["wave_timer"] += dt
        if state["wave_timer"] >= 1.8:
            if state.get("exited"):
                state["phase"] = "done"
                state["reWave_armed"] = False
                h.play("side_leg_raise")
            else:
                state["phase"] = "walk_out"
                state["wp_idx"] = 0
                h.play("walk")
    elif state["phase"] == "walk_out":
        idx = state["wp_idx"]
        if idx >= len(EXIT_PATH):
            state["phase"] = "done"
            state["exited"] = True
            state["reWave_armed"] = False
            h.play("idle")
        else:
            tx, tz = EXIT_PATH[idx]
            dx, dz = tx - h.position[0], tz - h.position[2]
            dist = math.hypot(dx, dz)
            speed = 2.1
            if dist <= speed * dt + 0.05:
                h.position[0], h.position[2] = tx, tz
                state["wp_idx"] += 1
                if state["wp_idx"] >= len(EXIT_PATH):
                    state["phase"] = "done"
                    state["exited"] = True
                    state["reWave_armed"] = False
                    h.play("idle")
            else:
                h.position[0] += (dx / dist) * speed * dt
                h.position[2] += (dz / dist) * speed * dt
                h.heading = math.degrees(math.atan2(dx, dz))
    elif state["phase"] == "done":
        if not near:
            state["reWave_armed"] = True
            h.play("idle")
        elif state.get("reWave_armed", True):
            state["phase"] = "wave"
            state["wave_timer"] = 0.0
            state["reWave_armed"] = False
            h.play("wave")
def _tint(col, k):
    return tuple(float(np.clip(c * k, 0.0, 1.0)) for c in col)

def _trans_mat(dx, dy, dz):
    M = np.eye(4, dtype=np.float64)
    M[:3, 3] = (dx, dy, dz)
    return M

def _lerp_mat(A, B, t):
    M = (1.0 - t) * A + t * B
    U, _, Vt = np.linalg.svd(M[:3, :3])
    R = U @ Vt
    if np.linalg.det(R) < 0:
        U[:, -1] *= -1
        R = U @ Vt
    out = np.eye(4, dtype=np.float64)
    out[:3, :3] = R
    out[:3, 3] = (1.0 - t) * A[:3, 3] + t * B[:3, 3]
    return out

def _build_tube(stations, n=40, cap_start=True, cap_end=True):
    """Build a continuous stitched quad-strip mesh with per-vertex color/sculpt support."""
    theta = np.linspace(0.0, 2.0 * np.pi, n, endpoint=False)
    cos_t = np.cos(theta)
    sin_t = np.sin(theta)

    rings_v, rings_c = [], []
    S = len(stations)
    for idx_s, st in enumerate(stations):
        T = st["transform"]
        rx = st["rx"]
        rz = st.get("rz", rx)
        col_fn = st.get("color_fn")
        base_col = np.asarray(st.get("color", (0.8, 0.8, 0.8)), dtype=np.float32)
        sculpt = st.get("sculpt")

        local = np.zeros((n, 4), dtype=np.float32)
        local[:, 0] = rx * cos_t
        local[:, 2] = rz * sin_t
        local[:, 3] = 1.0

        if sculpt is not None:
            dx, dy, dz = sculpt(theta, local[:, 0], local[:, 2], idx_s / max(S - 1, 1))
            local[:, 0] += dx
            local[:, 1] += dy
            local[:, 2] += dz

        world = (T @ local.T).T[:, :3]
        rings_v.append(world)
        if col_fn is not None:
            rings_c.append(np.asarray(col_fn(theta, local[:, 0], local[:, 2], base_col), dtype=np.float32))
        else:
            rings_c.append(np.broadcast_to(base_col, (n, 3)).copy())

    V = np.asarray(rings_v, dtype=np.float32)
    C = np.asarray(rings_c, dtype=np.float32)
    if S < 2:
        return None

    d_ring = np.roll(V, -1, axis=1) - np.roll(V, 1, axis=1)
    d_axis = np.zeros_like(V)
    d_axis[1:-1] = V[2:] - V[:-2]
    d_axis[0] = V[1] - V[0]
    d_axis[-1] = V[-1] - V[-2]
    N = np.cross(d_ring, d_axis)
    norms = np.linalg.norm(N, axis=-1, keepdims=True)
    N = np.where(norms > 1e-8, N / np.maximum(norms, 1e-8), np.array([0.0, 1.0, 0.0], dtype=np.float32))

    radial = V - V.mean(axis=1, keepdims=True)
    if np.sum(N * radial) < 0.0:
        N = -N

    quads = []
    for i in range(S - 1):
        b0, b1 = i * n, (i + 1) * n
        for j in range(n):
            jn = (j + 1) % n
            quads.append((b0 + j, b0 + jn, b1 + jn, b1 + j))

    V_flat = V.reshape(-1, 3)
    N_flat = N.reshape(-1, 3)
    C_flat = C.reshape(-1, 3)

    if cap_start:
        c_idx = len(V_flat)
        c_pos = V[0].mean(axis=0, keepdims=True)
        c_nrm = -d_axis[0].mean(axis=0, keepdims=True)
        c_nrm /= max(float(np.linalg.norm(c_nrm)), 1e-8)
        cap_col = stations[0].get("cap_color")
        if cap_col is None:
            cap_col = C[0].mean(axis=0)
        V_flat = np.vstack([V_flat, c_pos])
        N_flat = np.vstack([N_flat, c_nrm])
        C_flat = np.vstack([C_flat, np.asarray(cap_col, dtype=np.float32).reshape(1, 3)])
        for j in range(n):
            jn = (j + 1) % n
            quads.append((c_idx, jn, j, c_idx))

    if cap_end:
        e_idx = len(V_flat)
        e_pos = V[-1].mean(axis=0, keepdims=True)
        e_nrm = d_axis[-1].mean(axis=0, keepdims=True)
        e_nrm /= max(float(np.linalg.norm(e_nrm)), 1e-8)
        cap_col = stations[-1].get("cap_color")
        if cap_col is None:
            cap_col = C[-1].mean(axis=0)
        V_flat = np.vstack([V_flat, e_pos])
        N_flat = np.vstack([N_flat, e_nrm])
        C_flat = np.vstack([C_flat, np.asarray(cap_col, dtype=np.float32).reshape(1, 3)])
        base = (S - 1) * n
        for j in range(n):
            jn = (j + 1) % n
            quads.append((base + j, base + jn, e_idx, e_idx))

    return (
        V_flat.astype(np.float32),
        N_flat.astype(np.float32),
        C_flat.astype(np.float32),
        np.asarray(quads, dtype=np.uint32).ravel(),
    )

def _draw_tube(mesh):
    if mesh is None:
        return
    V, N, C, idx = mesh
    for state in (GL_VERTEX_ARRAY, GL_NORMAL_ARRAY, GL_COLOR_ARRAY):
        glEnableClientState(state)
    glVertexPointer(3, GL_FLOAT, 0, V)
    glNormalPointer(GL_FLOAT, 0, N)
    glColorPointer(3, GL_FLOAT, 0, C)
    glDrawElements(GL_QUADS, len(idx), GL_UNSIGNED_INT, idx)

class Human:
    def __init__(self, position=(0,0,0)):
        self.position = list(position); self.heading = 0.0
        self.skin = SKIN[1]; self.hair = HAIR[0]
        self.shirt = CLOTH[1]; self.pants = CLOTH[4]; self.shoes = (.12,.08,.06)
        self.bra_color = CLOTH[1]; self.panty_color = CLOTH[4]; self.stocking_color = (.08,.08,.10)
        self.sleeves = "none"              # short | long | none
        self.bottom = "pants"               # pants | shorts | skirt
        self.outfit = "nude"                # "nude" | "clothes" | "lingerie"
        self.wear_bra = True
        self.wear_panty = False
        self.wear_stockings = True
        self.scale = .96
        self.offsets = {n: np.array(j[1], float) for n, j in JOINTS.items()}
        for s in "lr":
            self.offsets[f"shoulder_{s}"][0] *= .90
            self.offsets[f"hip_{s}"][0] *= .88
        self.manual = {}; self.pose = {}; self.lift = 0; self.shift = 0; self.plant = 0
        self.anim = "idle"; self.time = 0.0
        self.update(0)

    @property
    def dressed(self):
        return self.outfit == "clothes"

    @dressed.setter
    def dressed(self, value):
        self.outfit = "clothes" if value else "nude"

    def set_lingerie(self, bra=None, panty=None, stockings=None, enable=True):
        if bra is not None:
            self.wear_bra = bool(bra)
        if panty is not None:
            self.wear_panty = bool(panty)
        if stockings is not None:
            self.wear_stockings = bool(stockings)
        if enable:
            self.outfit = "lingerie"

    # ---- control API ----
    def play(self, name):
        if name not in ANIMATIONS: raise ValueError(f"unknown animation {name}")
        self.anim, self.time = name, 0.0

    def set_angle(self, joint, x=None, y=None, z=None):
        cur = list(self.manual.get(joint, self.pose.get(joint, (0,0,0))))
        for i, v in enumerate((x, y, z)):
            if v is not None:
                lo, hi = JOINTS[joint][2+i]
                cur[i] = max(lo, min(hi, v))
        self.manual[joint] = tuple(cur)

    def get_angle(self, joint):
        return tuple(self.manual.get(joint, self.pose.get(joint, (0,0,0))))

    def set_offset(self, joint, xyz):
        self.offsets[joint] = np.array(xyz, float)

    def reset(self, joint=None):
        if joint: self.manual.pop(joint, None)
        else: self.manual.clear()

    def save_pose(self, path):
        with open(path, "w") as f:
            json.dump({n: list(self.get_angle(n)) for n in JOINTS}, f, indent=1)

    def load_pose(self, path):
        with open(path) as f:
            for n, a in json.load(f).items(): self.set_angle(n, *a)

    # ---- simulation ----
    def update(self, dt):
        self.time += dt
        target = ANIMATIONS[self.anim](self.time)
        k = 1 - np.exp(-18*dt) if dt else 1
        for n in JOINTS:
            old = np.array(self.pose.get(n, (0,0,0)), float)
            self.pose[n] = tuple(old + (np.array(target.get(n, (0,0,0))) - old)*k)
        self.lift = target.get("_lift", 0)
        self.world = {}
        for n, j in JOINTS.items():
            m = matrix(self.offsets[n], self.get_angle(n))
            self.world[n] = self.world[j[0]] @ m if j[0] else m

        if target.get("_ground_mode") == "side_lie":
            # Ground using torso/hip/shoulder/head/ankle support points so the body rests on the floor
            pts = [
                self.world["hips"] @ (0, -0.09, 0, 1),
                self.world["spine"] @ (0, 0.04, 0, 1),
                self.world["chest"] @ (0, 0.12, 0, 1),
                self.world["head"] @ (0, 0.08, 0, 1),
                self.world["ankle_l"] @ (0, -0.06, 0.04, 1),
                self.world["ankle_r"] @ (0, -0.06, 0.04, 1),
            ]
            min_y = min(p[1] for p in pts)
            # Small clearance above y=0 to match the checkerboard surface
            self.shift = -min_y + 0.06
            self.plant = 0.0
        else:
            feet = [self.world[f"ankle_{s}"] @ (0,-.07,z,1) for s in "lr" for z in (-.05,.16)]
            self.shift = -min(p[1] for p in feet)
            self.plant = -np.mean([p[2] for p in feet])+.055 if target.get("_plant") else 0

    def joint_position(self, joint):
        h = np.radians(self.heading)
        x, y, z = self.world[joint][:3,3] + (0, self.shift + self.lift, self.plant)
        p = np.array([x*np.cos(h)+z*np.sin(h), y, -x*np.sin(h)+z*np.cos(h)])
        return p*self.scale + self.position

    # ---- continuous anatomy sculpting ----
    def _torso_sculpt(self, chest_w, glute_w, mons_w, clavicle_w, crease_w, is_nude):
        def sculpt(theta, x, z, t):
            cos_t = np.cos(theta)
            sin_t = np.sin(theta)
            front = np.clip(sin_t, 0.0, 1.0)
            back = np.clip(-sin_t, 0.0, 1.0)
            dx = np.zeros_like(x)
            dy = np.zeros_like(x)
            dz = np.zeros_like(x)

            if chest_w > 0.0:
                for k in (-1.0, 1.0):
                    cx = k * 0.43
                    cy = 0.70
                    d2 = ((cos_t - cx) ** 2) / 0.13 + ((sin_t - cy) ** 2) / 0.19
                    mound = np.exp(-d2)
                    dz += chest_w * 0.044 * mound * front
                    dy -= chest_w * 0.012 * mound * np.clip(sin_t - 0.35, -1.0, 1.0)
                    if is_nude:
                        nip = np.exp(-(((cos_t - cx) ** 2) / 0.004 + ((sin_t - cy) ** 2) / 0.004))
                        dz += chest_w * 0.008 * nip * front

            if clavicle_w > 0.0:
                ridge = np.exp(-((sin_t - 0.88) ** 2) / 0.06) * (1.0 - 0.35 * np.exp(-(cos_t ** 2) / 0.03))
                dz += clavicle_w * 0.007 * ridge * front
                dy += clavicle_w * 0.004 * ridge * front

            if glute_w > 0.0:
                for k in (-1.0, 1.0):
                    gm = np.exp(-((cos_t - k * 0.46) ** 2) / 0.16 - ((sin_t + 0.76) ** 2) / 0.22)
                    dz -= glute_w * 0.048 * gm * back
                    dx += glute_w * 0.012 * k * gm * back
                if is_nude:
                    cleft = np.exp(-(cos_t ** 2) / 0.012) * back
                    dz += glute_w * 0.014 * cleft

            if mons_w > 0.0:
                mm = np.exp(-(cos_t ** 2) / 0.12 - ((sin_t - 0.82) ** 2) / 0.16)
                dz += mons_w * 0.018 * mm * front

            if is_nude and 0.25 < t < 0.78:
                groove_f = np.exp(-(cos_t ** 2) / 0.008) * front
                groove_b = np.exp(-(cos_t ** 2) / 0.008) * back
                dz -= 0.003 * groove_f
                dz += 0.004 * groove_b

            return dx, dy, dz
        return sculpt

    def _torso_color_fn(self, mode, zone, station_idx=0):
        """Hard-masked per-vertex colors for 'nude', 'lingerie', or flat 'clothes'."""
        skin = np.asarray(self.skin, dtype=np.float32)
        if mode == "clothes":
            col = np.asarray(self.pants if zone == "pants" else self.shirt, dtype=np.float32)
            return lambda th, x, z, base: np.broadcast_to(col, (len(th), 3)).copy()

        bra_col = np.asarray(self.bra_color, dtype=np.float32)
        panty_col = np.asarray(self.panty_color, dtype=np.float32)
        areola = np.asarray(_tint(self.skin, 0.45), dtype=np.float32)
        nipple = np.asarray((0.0, 0.0, 0.0), dtype=np.float32)
        pubic_hair = np.asarray(
            _tint(self.hair, 1.15) if sum(self.hair) < 0.35 else _tint(self.hair, 0.72),
            dtype=np.float32,
        )
        vulva_pink = np.asarray(VULVA_PINK, dtype=np.float32)
        vulva_inner = np.asarray(VULVA_INNER, dtype=np.float32)
        cleft = np.asarray(_tint(self.skin, 0.62), dtype=np.float32)

        def fn(th, x, z, base):
            cos_t, sin_t = np.cos(th), np.sin(th)
            out = np.broadcast_to(skin, (len(th), 3)).copy()

            if mode == "lingerie":
                if self.wear_bra:
                    if zone == "chest" and station_idx == 5:
                        out[:] = bra_col
                    elif zone == "chest" and station_idx == 6:
                        cups = sin_t > 0.15
                        straps = np.abs(cos_t) > 0.55
                        out[cups | straps] = bra_col
                    elif station_idx == 7:
                        straps = np.abs(cos_t) > 0.62
                        out[straps] = bra_col

                if self.wear_panty and zone == "hips":
                    if station_idx == 0:
                        out[:] = panty_col
                    elif station_idx == 1:
                        brief = (sin_t > 0.25) | (sin_t < -0.25) | (np.abs(cos_t) < 0.35)
                        out[brief] = panty_col
                    elif station_idx == 2:
                        out[:] = panty_col

                # Only fall through to nude anatomy for uncovered zones
                if (zone == "chest" and self.wear_bra) or (zone == "hips" and self.wear_panty):
                    return out

            if zone == "chest" and station_idx == 6:
                for k in (-1.0, 1.0):
                    cx, cy = k * 0.43, 0.72
                    d2 = ((cos_t - cx) ** 2) / 0.022 + ((sin_t - cy) ** 2) / 0.022
                    out[(sin_t > 0.25) & (d2 <= 1.0)] = areola
                    out[(sin_t > 0.25) & (d2 <= 0.28)] = nipple

            elif zone == "hips":
                if station_idx in (1, 2):
                    in_cleft = (sin_t < -0.78) & (np.abs(cos_t) <= 0.07)
                    out[in_cleft] = cleft

                if station_idx == 1:
                    in_hair = (sin_t > 0.50) & (np.abs(cos_t) <= 0.36)
                    out[in_hair] = pubic_hair

                if station_idx == 0:
                    in_vulva = (np.abs(cos_t) <= 0.52) & (sin_t >= -0.72) & (sin_t <= 0.48)
                    in_inner = (np.abs(cos_t) <= 0.18) & (sin_t >= -0.58) & (sin_t <= 0.32)
                    out[in_vulva] = vulva_pink
                    out[in_inner] = vulva_inner

            return out
        return fn

    def _torso_stations(self, mode):
        is_nude = mode == "nude"
        is_lingerie = mode == "lingerie"
        sculpt_nude = is_nude or (is_lingerie and not self.wear_bra and not self.wear_panty)
        pad = 0.0 if (is_nude or is_lingerie) else 0.008
        H, S, C, N, HD = (self.world[k] for k in ("hips", "spine", "chest", "neck", "head"))

        if mode == "clothes":
            s0_col = self.pants
        elif is_lingerie and self.wear_panty:
            s0_col = self.panty_color
        else:
            s0_col = VULVA_PINK

        return [
            {"transform": H @ _trans_mat(0, -0.118, -0.014), "rx": 0.036 + pad * 0.3, "rz": 0.048 + pad * 0.3,
             "color": s0_col,
             "cap_color": s0_col,
             "color_fn": self._torso_color_fn(mode, "hips", 0),
             "sculpt": self._torso_sculpt(0, 0.25, 0.35, 0, 0.0, sculpt_nude)},
            {"transform": H @ _trans_mat(0, -0.068, 0.002), "rx": 0.128 + pad, "rz": 0.084 + pad,
             "color_fn": self._torso_color_fn(mode, "hips", 1),
             "sculpt": self._torso_sculpt(0, 0.85, 0.95, 0, 0.0, sculpt_nude)},
            {"transform": H @ _trans_mat(0, -0.005, 0.002), "rx": 0.148 + pad, "rz": 0.092 + pad,
             "color_fn": self._torso_color_fn(mode, "hips", 2),
             "sculpt": self._torso_sculpt(0, 1.0, 0.45, 0, 0.0, sculpt_nude)},
            {"transform": _lerp_mat(H, S, 0.65), "rx": 0.128 + pad, "rz": 0.083 + pad,
             "color_fn": self._torso_color_fn(mode, "torso", 3), "sculpt": self._torso_sculpt(0, 0.2, 0.0, 0, 0.0, sculpt_nude)},
            {"transform": S @ _trans_mat(0, 0.06, 0.003), "rx": 0.136 + pad, "rz": 0.087 + pad,
             "color_fn": self._torso_color_fn(mode, "torso", 4), "sculpt": self._torso_sculpt(0.15, 0, 0, 0.1, 0.0, sculpt_nude)},
            {"transform": C @ _trans_mat(0, 0.05, 0.004), "rx": 0.152 + pad, "rz": 0.098 + pad,
             "color_fn": self._torso_color_fn(mode, "chest", 5), "sculpt": self._torso_sculpt(0.85, 0, 0, 0.2, 0.0, sculpt_nude)},
            {"transform": C @ _trans_mat(0, 0.13, 0.005), "rx": 0.162 + pad, "rz": 0.102 + pad,
             "color_fn": self._torso_color_fn(mode, "chest", 6), "sculpt": self._torso_sculpt(1.0, 0, 0, 0.6, 0.0, sculpt_nude)},
            {"transform": C @ _trans_mat(0, 0.22, 0.0), "rx": 0.148 + pad * 0.6, "rz": 0.082 + pad * 0.6,
             "color_fn": self._torso_color_fn(mode, "torso", 7), "sculpt": self._torso_sculpt(0.25, 0, 0, 1.0, 0.0, sculpt_nude)},
            {"transform": N @ _trans_mat(0, 0.01, 0), "rx": 0.051 + pad * 0.3, "rz": 0.049 + pad * 0.3,
             "color": self.skin},
            {"transform": HD @ _trans_mat(0, -0.01, 0), "rx": 0.048, "rz": 0.048, "color": self.skin},
            {"transform": HD @ _trans_mat(0, 0.025, 0.012), "rx": 0.066, "rz": 0.078, "color": self.skin},
            {"transform": HD @ _trans_mat(0, 0.085, 0.004), "rx": 0.080, "rz": 0.096, "color": self.skin},
            {"transform": HD @ _trans_mat(0, 0.145, -0.006), "rx": 0.074, "rz": 0.090, "color": self.skin},
            {"transform": HD @ _trans_mat(0, 0.192, -0.010), "rx": 0.024, "rz": 0.026, "color": self.skin},
        ]

    def _build_torso_mesh(self, mode):
        return _build_tube(self._torso_stations(mode), n=40, cap_start=True, cap_end=True)

    def _build_arm_mesh(self, side, mode):
        is_nude = mode in ("nude", "lingerie")
        pad = 0.0 if is_nude else 0.008
        k = 1.0 if side == "l" else -1.0
        SH, EL, WR, FG = (self.world[f"{p}_{side}"] for p in ("shoulder", "elbow", "wrist", "fingers"))
        thin = 0.93
        c_skin = np.asarray(self.skin, dtype=np.float32)
        c_shirt = np.asarray(self.shirt, dtype=np.float32)

        def col(frac):
            if is_nude or self.sleeves == "none":
                return c_skin
            if self.sleeves == "long":
                return c_shirt if frac < 0.86 else c_skin
            return c_shirt if frac < 0.36 else c_skin

        def deltoid(theta, x, z, t):
            sin_t = np.sin(theta)
            cap = np.exp(-((sin_t) ** 2) / 0.45)
            return np.zeros_like(x), 0.008 * cap, 0.004 * cap * np.clip(sin_t, 0, 1)

        def palm_sculpt(theta, x, z, t):
            sin_t = np.sin(theta)
            thumb = np.exp(-((np.cos(theta) - k) ** 2) / 0.18) * np.clip(sin_t, 0.0, 1.0)
            dx = k * 0.007 * thumb * (1.0 - 0.5 * t)
            dz = 0.004 * np.clip(sin_t, 0.0, 1.0) * (1.0 - t)
            return dx, np.zeros_like(x), dz

        stations = [
            {"transform": SH @ _trans_mat(0.025*k, 0.025, 0), "rx": 0.022*thin, "rz": 0.022*thin, "color": col(0.0)},
            {"transform": SH @ _trans_mat(0, -0.01, 0), "rx": 0.058*thin + pad, "rz": 0.056*thin + pad, "color": col(0.1), "sculpt": deltoid},
            {"transform": _lerp_mat(SH, EL, 0.5), "rx": 0.048*thin + pad, "rz": 0.048*thin + pad, "color": col(0.3)},
            {"transform": EL @ _trans_mat(0, 0.01, 0), "rx": 0.040*thin + (pad if self.sleeves == "long" else 0), "rz": 0.040*thin + (pad if self.sleeves == "long" else 0), "color": col(0.55)},
            {"transform": _lerp_mat(EL, WR, 0.55), "rx": 0.036*thin + (pad if self.sleeves == "long" else 0), "rz": 0.033*thin + (pad if self.sleeves == "long" else 0), "color": col(0.75)},
            {"transform": WR @ _trans_mat(0, -0.012, 0.002), "rx": 0.032*thin, "rz": 0.020*thin, "color": c_skin, "sculpt": palm_sculpt},
            {"transform": _lerp_mat(WR, FG, 0.55) @ _trans_mat(0, 0.0, 0.003), "rx": 0.038*thin, "rz": 0.017*thin, "color": c_skin, "sculpt": palm_sculpt},
            {"transform": FG @ _trans_mat(0, -0.015, 0.002), "rx": 0.033*thin, "rz": 0.014*thin, "color": c_skin},
            {"transform": FG @ _trans_mat(0, -0.055, 0.001), "rx": 0.024*thin, "rz": 0.011*thin, "color": c_skin},
            {"transform": FG @ _trans_mat(0, -0.082, 0.0), "rx": 0.010*thin, "rz": 0.008*thin, "color": c_skin},
        ]
        return _build_tube(stations, n=24, cap_start=True, cap_end=True)

    def _build_leg_mesh(self, side, mode):
        is_nude = mode == "nude"
        is_lingerie = mode == "lingerie"
        pad = 0.0 if (is_nude or is_lingerie) else 0.008
        HP, KN, AK = (self.world[f"{p}_{side}"] for p in ("hip", "knee", "ankle"))
        thin = 0.93
        c_skin = np.asarray(self.skin, dtype=np.float32)
        c_pants = np.asarray(self.pants, dtype=np.float32)
        c_shoes = np.asarray(self.shoes, dtype=np.float32)
        c_stocking = np.asarray(self.stocking_color, dtype=np.float32)

        def col(frac):
            if is_lingerie:
                if self.wear_stockings and frac >= 0.14:
                    return c_stocking
                return c_skin
            if is_nude or self.bottom == "skirt":
                return c_skin
            if self.bottom == "pants":
                return c_pants if frac < 0.86 else c_shoes
            return c_pants if frac < 0.36 else c_skin

        def calf_sculpt(theta, x, z, t):
            sin_t = np.sin(theta)
            back = np.clip(-sin_t, 0.0, 1.0)
            front = np.clip(sin_t, 0.0, 1.0)
            calf = np.exp(-((t - 0.52) ** 2) / 0.04) * back
            patella = np.exp(-((t - 0.44) ** 2) / 0.008) * front
            return np.zeros_like(x), np.zeros_like(x), -0.012 * calf + 0.004 * patella

        def shoe_sculpt(theta, x, z, t):
            sin_t = np.sin(theta)
            sole = np.clip(-sin_t, 0.0, 1.0)
            taper = 0.16 * max(0.0, t - 0.45)
            dx = -np.cos(theta) * taper * 0.35
            dy = -0.008 * sole * (1.0 - 0.4 * t)
            return dx, dy, np.zeros_like(x)

        if mode == "clothes":
            shoe_col = c_shoes
        elif is_lingerie and self.wear_stockings:
            shoe_col = c_stocking
        else:
            shoe_col = c_skin
        foot_pad = 0.0 if (is_nude or is_lingerie) else 0.006

        stations = [
            {"transform": HP @ _trans_mat(0, 0.045, -0.004), "rx": 0.040 + pad, "rz": 0.044 + pad, "color": col(0.0)},
            {"transform": HP @ _trans_mat(0, -0.04, -0.005), "rx": 0.072 + pad, "rz": 0.077 + pad, "color": col(0.15)},
            {"transform": _lerp_mat(HP, KN, 0.55), "rx": 0.058*thin + pad, "rz": 0.062*thin + pad, "color": col(0.35)},
            {"transform": KN @ _trans_mat(0, 0.01, 0), "rx": 0.046*thin + (pad if self.bottom == "pants" else 0), "rz": 0.049*thin + (pad if self.bottom == "pants" else 0), "color": col(0.52), "sculpt": calf_sculpt},
            {"transform": _lerp_mat(KN, AK, 0.58), "rx": 0.044*thin + (pad if self.bottom == "pants" else 0), "rz": 0.048*thin + (pad if self.bottom == "pants" else 0), "color": col(0.75), "sculpt": calf_sculpt},
            {"transform": AK @ _trans_mat(0, -0.010, -0.012), "rx": 0.037*thin + foot_pad, "rz": 0.046 + foot_pad, "color": col(0.88), "sculpt": shoe_sculpt},
            {"transform": AK @ _trans_mat(0, -0.038, 0.025), "rx": 0.046*thin + foot_pad, "rz": 0.062 + foot_pad, "color": shoe_col, "sculpt": shoe_sculpt},
            {"transform": AK @ _trans_mat(0, -0.046, 0.078), "rx": 0.048*thin + foot_pad, "rz": 0.052 + foot_pad, "color": shoe_col, "sculpt": shoe_sculpt},
            {"transform": AK @ _trans_mat(0, -0.052, 0.122), "rx": 0.032*thin + foot_pad, "rz": 0.024 + foot_pad, "color": shoe_col, "sculpt": shoe_sculpt},
        ]
        return _build_tube(stations, n=28, cap_start=True, cap_end=True)

    def _draw_hair(self):
        hair = self.hair
        loft([
            (.205, .015, .015, -.010),
            (.180, .078, .096, -.012),
            (.130, .090, .108, -.016),
            (.075, .086, .102, -.024),
            (.025, .062, .072, -.036),
        ], hair, n=24)
        for k in (-1, 1):
            glPushMatrix()
            glTranslatef(0.052 * k, 0.06, -0.035)
            glRotatef(10 * k, 0, 1, 0)
            loft([
                (.11, .048, .036, -.015),
                (.01, .054, .032, -.035),
                (-.11, .050, .024, -.055),
                (-.24, .038, .016, -.068),
                (-.36, .022, .010, -.075),
            ], hair, n=16)
            glPopMatrix()
        loft([
            (.12, .092, .052, -.058),
            (.00, .104, .048, -.074),
            (-.12, .098, .042, -.088),
            (-.26, .078, .032, -.096),
            (-.38, .046, .020, -.100),
        ], hair, n=20)

    def _draw_face(self):
        skin = self.skin
        brow = _tint(self.hair, 1.15) if sum(self.hair) < 0.3 else _tint(self.hair, 0.75)
        for k in (1, -1):
            blob(.030*k, .084, .094, .016, .0085, .007, (.95, .95, .93))
            blob(.030*k, .084, .101, .0065, .0065, .003, (.22, .13, .07))
            blob(.030*k, .092, .099, .018, .0035, .006, skin)
            blob(.031*k, .104, .098, .023, .0045, .006, brow)
            blob(.082*k, .074, 0.0, .011, .028, .019, skin)
            blob(.088*k, .078, -0.003, .005, .022, .011, _tint(skin, 0.88))
        blob(0, .072, .102, .009, .018, .012, skin)
        blob(0, .053, .108, .013, .012, .013, _tint(skin, 0.96))
        blob(0, .028, .094, .021, .0055, .007, (.64, .31, .30))
        blob(0, .019, .092, .018, .0065, .007, (.72, .37, .35))

    def draw(self, selected=None):
        glPushMatrix()
        glTranslatef(*self.position); glRotatef(self.heading, 0,1,0)
        glScalef(self.scale, self.scale, self.scale)
        glTranslatef(0, self.shift + self.lift, self.plant)

        _draw_tube(self._build_torso_mesh(self.outfit))
        for s in "lr":
            _draw_tube(self._build_arm_mesh(s, self.outfit))
            _draw_tube(self._build_leg_mesh(s, self.outfit))

        HD = self.world["head"]
        glPushMatrix()
        glMultMatrixf(np.ascontiguousarray(HD.T, dtype=np.float32))
        self._draw_face()
        self._draw_hair()
        glPopMatrix()

        if self.outfit == "clothes" and self.bottom == "skirt":
            H = self.world["hips"]
            glPushMatrix()
            glMultMatrixf(np.ascontiguousarray(H.T, dtype=np.float32))
            loft([
                (.10, .136, .094,  .000),
                (.01, .158, .112, -.008),
                (-.06, .168, .128, -.016),
                (-.20, .182, .142, -.016),
                (-.38, .198, .156, -.014),
            ], self.pants)
            glPopMatrix()

        glPopMatrix()
