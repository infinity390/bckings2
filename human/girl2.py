import numpy as np
from OpenGL.GL import *
from .human import Human, SKIN, CLOTH, HAIR, _tint, _trans_mat, _lerp_mat, _build_tube, _draw_tube
from .body import loft, blob


def girl2_init(girl, wear_bra=False):
    """Keep the lingerie setup from human.py with a violet bra, softer build, and high ponytail."""
    girl.outfit = "clothes"
    girl.heading = 0.0
    '''
    girl.wear_bra = bool(wear_bra)
    girl.wear_panty = False
    girl.wear_stockings = True
    girl.bra_color = CLOTH[5]       # violet
    '''
    girl.skin = SKIN[2]
    girl.hair = HAIR[2]             # warmer chestnut/auburn shade
    girl.scale = 0.95
    girl.body_type = "slim"
    girl.shirt = CLOTH[3]
    girl.pants = CLOTH[5]
    return girl


class AthleticGirl(Human):
    """Second female archetype: slightly shorter, softer slim frame, narrower shoulders, high ponytail."""

    def __init__(self, position=(0, 0, 0), wear_bra=False):
        super().__init__(position)
        girl2_init(self, wear_bra=wear_bra)
        # Slightly shorter vertical proportions with softer, less muscular shoulder/hip width
        self.offsets["spine"][1] *= 0.98
        self.offsets["chest"][1] *= 0.98
        self.offsets["neck"][1] *= 0.97
        for s in "lr":
            self.offsets[f"shoulder_{s}"][0] *= 0.96
            self.offsets[f"hip_{s}"][0] *= 0.96
            self.offsets[f"knee_{s}"][1] *= 0.96
            self.offsets[f"ankle_{s}"][1] *= 0.96
        self.update(0)

    def set_top_visible(self, show_bra=True):
        """Toggle between wearing the violet bra (True) or bare chest (False)."""
        self.outfit = "lingerie"
        self.wear_bra = bool(show_bra)

    def _torso_sculpt(self, chest_w, glute_w, mons_w, clavicle_w, crease_w, is_nude):
        base_fn = super()._torso_sculpt(chest_w, glute_w, mons_w, clavicle_w, crease_w, is_nude)

        def sculpt(theta, x, z, t):
            dx, dy, dz = base_fn(theta, x, z, t)
            cos_t = np.cos(theta)
            sin_t = np.sin(theta)
            front = np.clip(sin_t, 0.0, 1.0)
            back = np.clip(-sin_t, 0.0, 1.0)

            # Soft chest projection with a tight, localized nipple bump only on station 6
            if chest_w > 0.0:
                dz += chest_w * 0.010 * front
                if not self.wear_bra:
                    for k in (-1.0, 1.0):
                        cx, cy = k * 0.43, 0.72
                        nip = np.exp(-(((cos_t - cx) ** 2) / 0.0022 + ((sin_t - cy) ** 2) / 0.0022))
                        dz += chest_w * 0.009 * nip * front

            if glute_w > 0.0:
                dx -= glute_w * 0.005 * cos_t * back
                dz += glute_w * 0.005 * back

            # Slight waist taper around mid-torso stations
            if 0.22 < t < 0.55:
                waist = np.exp(-((t - 0.38) ** 2) / 0.015)
                dx -= 0.010 * waist * np.abs(cos_t)
                dz -= 0.007 * waist * np.abs(sin_t)

            return dx, dy, dz

        return sculpt

    def _torso_color_fn(self, mode, zone, station_idx=0):
        """Render a single localized circular areola/nipple spot on chest station 6 (no vertical stroke)."""
        base_fn = super()._torso_color_fn(mode, zone, station_idx)
        if mode != "lingerie" or zone != "chest" or self.wear_bra:
            return base_fn

        skin = np.asarray(self.skin, dtype=np.float32)
        areola = np.asarray(_tint(self.skin, 0.48), dtype=np.float32)
        nipple = np.asarray(_tint(self.skin, 0.24), dtype=np.float32)

        def fn(th, x, z, base):
            # Station 5 stays plain skin so the color never streaks down into a vertical stripe
            if station_idx != 6:
                return np.broadcast_to(skin, (len(th), 3)).copy()

            out = base_fn(th, x, z, base)
            cos_t, sin_t = np.cos(th), np.sin(th)
            cy = 0.72
            for k in (-1.0, 1.0):
                cx = k * 0.43
                d2 = ((cos_t - cx) ** 2) / 0.014 + ((sin_t - cy) ** 2) / 0.014
                mask_a = (sin_t > 0.25) & (d2 <= 1.0)
                mask_n = (sin_t > 0.25) & (d2 <= 0.28)
                out[mask_a] = areola
                out[mask_n] = nipple
            return out

        return fn

    def _torso_stations(self, mode):
        stations = super()._torso_stations(mode)
        # Taper waist (3-4) and keep upper chest/shoulders softer and narrower (6-7)
        scale_map = {
            3: (0.91, 0.93),
            4: (0.94, 0.95),
            6: (1.02, 1.04),
            7: (0.97, 0.98),
        }
        for idx, (sx, sz) in scale_map.items():
            if idx < len(stations):
                stations[idx]["rx"] *= sx
                stations[idx]["rz"] *= sz

        # Bind localized spot color function only on station 6; keep station 5 clean skin
        if mode == "lingerie" and not self.wear_bra:
            for idx in (5, 6):
                if idx < len(stations):
                    stations[idx]["color_fn"] = self._torso_color_fn(mode, "chest", idx)

        # Subtle head/jawline shaping: slightly narrower jaw, softer cheekbones
        head_map = {
            10: (0.92, 0.95),  # lower jaw/chin
            11: (1.03, 1.02),  # cheekbones/mid-face
            12: (0.98, 0.97),  # upper cranium
        }
        for idx, (sx, sz) in head_map.items():
            if idx < len(stations):
                stations[idx]["rx"] *= sx
                stations[idx]["rz"] *= sz
        return stations

    def _build_arm_mesh(self, side, mode):
        """Softer, slimmer arms without the pronounced deltoid cap."""
        is_nude = mode in ("nude", "lingerie")
        pad = 0.0 if is_nude else 0.008
        k = 1.0 if side == "l" else -1.0
        SH, EL, WR, FG = (self.world[f"{p}_{side}"] for p in ("shoulder", "elbow", "wrist", "fingers"))
        thin = 0.86
        c_skin = np.asarray(self.skin, dtype=np.float32)
        c_shirt = np.asarray(self.shirt, dtype=np.float32)

        def col(frac):
            if is_nude or self.sleeves == "none":
                return c_skin
            if self.sleeves == "long":
                return c_shirt if frac < 0.86 else c_skin
            return c_shirt if frac < 0.36 else c_skin

        def palm_sculpt(theta, x, z, t):
            sin_t = np.sin(theta)
            thumb = np.exp(-((np.cos(theta) - k) ** 2) / 0.18) * np.clip(sin_t, 0.0, 1.0)
            dx = k * 0.006 * thumb * (1.0 - 0.5 * t)
            dz = 0.003 * np.clip(sin_t, 0.0, 1.0) * (1.0 - t)
            return dx, np.zeros_like(x), dz

        stations = [
            {"transform": SH @ _trans_mat(0.025 * k, 0.025, 0), "rx": 0.020 * thin, "rz": 0.020 * thin, "color": col(0.0)},
            {"transform": SH @ _trans_mat(0, -0.01, 0), "rx": 0.052 * thin + pad, "rz": 0.050 * thin + pad, "color": col(0.1)},
            {"transform": _lerp_mat(SH, EL, 0.5), "rx": 0.044 * thin + pad, "rz": 0.044 * thin + pad, "color": col(0.3)},
            {"transform": EL @ _trans_mat(0, 0.01, 0), "rx": 0.038 * thin + (pad if self.sleeves == "long" else 0), "rz": 0.038 * thin + (pad if self.sleeves == "long" else 0), "color": col(0.55)},
            {"transform": _lerp_mat(EL, WR, 0.55), "rx": 0.034 * thin + (pad if self.sleeves == "long" else 0), "rz": 0.032 * thin + (pad if self.sleeves == "long" else 0), "color": col(0.75)},
            {"transform": WR @ _trans_mat(0, -0.012, 0.002), "rx": 0.031 * thin, "rz": 0.019 * thin, "color": c_skin, "sculpt": palm_sculpt},
            {"transform": _lerp_mat(WR, FG, 0.55) @ _trans_mat(0, 0.0, 0.003), "rx": 0.036 * thin, "rz": 0.016 * thin, "color": c_skin, "sculpt": palm_sculpt},
            {"transform": FG @ _trans_mat(0, -0.015, 0.002), "rx": 0.031 * thin, "rz": 0.013 * thin, "color": c_skin},
            {"transform": FG @ _trans_mat(0, -0.055, 0.001), "rx": 0.023 * thin, "rz": 0.010 * thin, "color": c_skin},
            {"transform": FG @ _trans_mat(0, -0.082, 0.0), "rx": 0.010 * thin, "rz": 0.008 * thin, "color": c_skin},
        ]
        return _build_tube(stations, n=24, cap_start=True, cap_end=True)

    def _build_leg_mesh(self, side, mode):
        """Softer, less muscular legs with reduced calf bulge."""
        HP, KN, AK = (self.world[f"{p}_{side}"] for p in ("hip", "knee", "ankle"))
        is_nude = mode == "nude"
        is_lingerie = mode == "lingerie"
        pad = 0.0 if (is_nude or is_lingerie) else 0.008
        thin = 0.88
        c_skin = np.asarray(self.skin, dtype=np.float32)
        c_pants = np.asarray(self.pants, dtype=np.float32)
        c_shoes = np.asarray(self.shoes, dtype=np.float32)
        c_stocking = np.asarray(self.stocking_color, dtype=np.float32)

        def col(frac):
            if is_lingerie:
                return c_stocking if (self.wear_stockings and frac >= 0.14) else c_skin
            if is_nude or self.bottom == "skirt":
                return c_skin
            if self.bottom == "pants":
                return c_pants if frac < 0.86 else c_shoes
            return c_pants if frac < 0.36 else c_skin

        def calf_sculpt(theta, x, z, t):
            sin_t = np.sin(theta)
            back = np.clip(-sin_t, 0.0, 1.0)
            front = np.clip(sin_t, 0.0, 1.0)
            calf = np.exp(-((t - 0.50) ** 2) / 0.045) * back
            patella = np.exp(-((t - 0.44) ** 2) / 0.008) * front
            return np.zeros_like(x), np.zeros_like(x), -0.006 * calf + 0.002 * patella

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
            {"transform": HP @ _trans_mat(0, 0.045, -0.004), "rx": 0.036 + pad, "rz": 0.040 + pad, "color": col(0.0)},
            {"transform": HP @ _trans_mat(0, -0.04, -0.005), "rx": 0.066 + pad, "rz": 0.071 + pad, "color": col(0.15)},
            {"transform": _lerp_mat(HP, KN, 0.55), "rx": 0.054 * thin + pad, "rz": 0.058 * thin + pad, "color": col(0.35)},
            {"transform": KN @ _trans_mat(0, 0.01, 0), "rx": 0.044 * thin + (pad if self.bottom == "pants" else 0), "rz": 0.047 * thin + (pad if self.bottom == "pants" else 0), "color": col(0.52), "sculpt": calf_sculpt},
            {"transform": _lerp_mat(KN, AK, 0.58), "rx": 0.042 * thin + (pad if self.bottom == "pants" else 0), "rz": 0.046 * thin + (pad if self.bottom == "pants" else 0), "color": col(0.75), "sculpt": calf_sculpt},
            {"transform": AK @ _trans_mat(0, -0.010, -0.012), "rx": 0.036 * thin + foot_pad, "rz": 0.045 + foot_pad, "color": col(0.88), "sculpt": shoe_sculpt},
            {"transform": AK @ _trans_mat(0, -0.038, 0.025), "rx": 0.045 * thin + foot_pad, "rz": 0.060 + foot_pad, "color": shoe_col, "sculpt": shoe_sculpt},
            {"transform": AK @ _trans_mat(0, -0.046, 0.078), "rx": 0.046 * thin + foot_pad, "rz": 0.050 + foot_pad, "color": shoe_col, "sculpt": shoe_sculpt},
            {"transform": AK @ _trans_mat(0, -0.052, 0.122), "rx": 0.031 * thin + foot_pad, "rz": 0.023 + foot_pad, "color": shoe_col, "sculpt": shoe_sculpt},
        ]
        return _build_tube(stations, n=28, cap_start=True, cap_end=True)

    def _draw_face(self):
        """Softer, blended facial features without blush or harsh nose/lip outlines."""
        skin_t = tuple(float(c) for c in self.skin)
        skin = np.array(skin_t, dtype=float)
        brow_raw = _tint(self.hair, 1.10) if sum(self.hair) < 0.3 else _tint(self.hair, 0.78)
        brow = tuple(float(c) for c in (0.55 * np.array(brow_raw, dtype=float) + 0.45 * skin))
        iris = (.22, .32, .25)
        lip_upper = tuple(float(c) for c in (0.52 * skin + 0.48 * np.array((0.76, 0.43, 0.45))))
        lip_lower = tuple(float(c) for c in (0.45 * skin + 0.55 * np.array((0.84, 0.49, 0.51))))

        for k in (1, -1):
            blob(.029 * k, .085, .094, .0155, .0072, .0055, (.96, .95, .94))
            blob(.029 * k, .085, .100, .0055, .0055, .0025, iris)
            blob(.029 * k, .091, .099, .0165, .0028, .0045, _tint(skin_t, 0.97))
            blob(.030 * k, .106, .099, .021, .0038, .0055, brow)
            blob(.079 * k, .076, .002, .012, .022, .014, _tint(skin_t, 0.96))

        # Blended nose (hashable tuple colors for loft cache)
        blob(0, .076, .098, .0085, .018, .008, skin_t)
        blob(0, .057, .103, .0095, .0075, .007, _tint(skin_t, 0.985))

        # Feather-toned lips
        blob(0, .028, .094, .0165, .0042, .0045, lip_upper)
        blob(0, .021, .093, .0145, .0052, .0048, lip_lower)

    def _draw_hair(self):
        """High ponytail with soft side-parted bangs and a hair tie."""
        hair = tuple(float(c) for c in self.hair)
        tie = (0.18, 0.14, 0.14)

        # Fitted scalp cap
        loft([
            (.205, .016, .016, -.008),
            (.182, .078, .096, -.010),
            (.130, .088, .106, -.012),
            (.072, .084, .098, -.016),
            (.025, .064, .074, -.024),
        ], hair, n=24)

        # Soft side-swept front bangs
        glPushMatrix()
        glTranslatef(-0.015, 0.155, 0.058)
        glRotatef(18, 0, 0, 1)
        loft([
            (.022, .062, .026, .018),
            (-.010, .068, .022, .030),
            (-.042, .054, .016, .038),
        ], hair, n=16)
        glPopMatrix()

        # Subtle face-framing side wisps
        for k in (-1, 1):
            glPushMatrix()
            glTranslatef(0.068 * k, 0.095, 0.025)
            glRotatef(10 * k, 0, 1, 0)
            loft([
                (.03, .016, .016, .000),
                (-.03, .018, .014, .004),
                (-.09, .012, .010, .006),
            ], hair, n=12)
            glPopMatrix()

        # Hair tie at back-upper crown
        glPushMatrix()
        glTranslatef(0.0, 0.135, -0.098)
        glRotatef(-25, 1, 0, 0)
        loft([
            (.018, .028, .028, 0.0),
            (.000, .034, .034, 0.0),
            (-.018, .028, .028, 0.0),
        ], tie, n=16)
        glPopMatrix()

        # High ponytail arching back and down
        glPushMatrix()
        glTranslatef(0.0, 0.135, -0.105)
        glRotatef(22, 1, 0, 0)
        loft([
            (.020, .026, .024, 0.0),
            (-.050, .046, .038, -.035),
            (-.145, .052, .040, -.068),
            (-.255, .042, .030, -.088),
            (-.355, .022, .016, -.098),
        ], hair, n=20)
        glPopMatrix()
