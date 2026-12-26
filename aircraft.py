import math

PI = math.pi


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _scale(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _unit(v):
    n = math.sqrt(_dot(v, v))
    return (0.0, 1.0, 0.0) if n < 1e-9 else _scale(v, 1.0 / n)


def basis(yaw, pitch, roll):
    """Left, up and nose axes. yaw 0 = +x, pitch + = nose up, roll + = right wing down."""
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    fwd = (cy * cp, sp, sy * cp)
    left0, up0 = (sy, 0.0, -cy), (-cy * sp, cp, -sy * sp)
    left = _add(_scale(left0, cr), _scale(up0, sr))
    up = _sub(_scale(up0, cr), _scale(left0, sr))
    return left, up, fwd


class AircraftMesh:
    def __init__(self):
        self.v = []

    def tri(self, a, b, c, col):
        n = _unit(_cross(_sub(b, a), _sub(c, a)))
        for p in (a, b, c):
            self.v.extend((*p, *n, *col))

    def quad(self, a, b, c, d, col):
        self.tri(a, b, c, col)
        self.tri(a, c, d, col)

    def box(self, x0, x1, y0, y1, z0, z1, col):
        self.quad((x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0), col)
        self.quad((x0, y0, z1), (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), col)
        self.quad((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0), col)
        self.quad((x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), col)
        self.quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), col)
        self.quad((x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), col)

    def loft(self, sections, col, segs=28):
        """Smooth-shaded tube through (z, yc, rx, ry) sections."""
        def vert(sec, i, slope):
            z, yc, rx, ry = sec
            c, s = math.cos(2 * PI * i / segs), math.sin(2 * PI * i / segs)
            n = _unit((c / rx, s / ry, slope / max(rx, ry)))
            return (c * rx, yc + s * ry, z), n
        for a, b in zip(sections, sections[1:]):
            dz = b[0] - a[0]
            slope = -(b[2] - a[2]) / dz if abs(dz) > 1e-6 else 0.0
            for i in range(segs):
                q = [vert(a, i, slope), vert(a, i + 1, slope), vert(b, i + 1, slope), vert(b, i, slope)]
                for k in (0, 1, 2, 0, 2, 3):
                    self.v.extend((*q[k][0], *q[k][1], *col))

    def wing_panel(self, x_in, x_out, y_in, y_out, z_le_in, z_le_out, chord_in, chord_out, thick, col):
        p0 = (x_in, y_in + thick, z_le_in)
        p1 = (x_out, y_out + thick, z_le_out)
        p2 = (x_out, y_out + thick, z_le_out - chord_out)
        p3 = (x_in, y_in + thick, z_le_in - chord_in)

        b0 = (x_in, y_in - thick, z_le_in)
        b1 = (x_out, y_out - thick, z_le_out)
        b2 = (x_out, y_out - thick, z_le_out - chord_out)
        b3 = (x_in, y_in - thick, z_le_in - chord_in)

        self.quad(p0, p1, p2, p3, col)
        self.quad(b3, b2, b1, b0, col)
        self.quad(p0, b0, b1, p1, col)
        self.quad(p3, p2, b2, b3, col)
        self.quad(p1, b1, b2, p2, col)


PEARL, NAVY, RED, GOLD = (.95, .96, .98), (.05, .11, .32), (.82, .07, .1), (.98, .72, .16)
DARK, GLASS, CHROME = (.08, .09, .11), (.1, .28, .45), (.75, .78, .82)
BODY = [(4.35, .02, .3, .3), (3.75, .02, .48, .5), (2.4, .06, .68, .72), (.6, .1, .72, .78),
        (-1.4, .12, .66, .72), (-3.3, .24, .36, .42), (-5.05, .42, .11, .15)]


def build_airframe(canopy=True):
    m = AircraftMesh()
    m.loft(BODY, PEARL)
    # belly paint and twin cheat lines, slightly proud of the skin
    m.loft([(z, y - ry * .2, rx * .94, ry * .84) for z, y, rx, ry in BODY], NAVY)
    for dy, h, col in ((.0, .07, RED), (-.13, .035, GOLD)):
        m.loft([(z, y + dy, rx * 1.012, h) for z, y, rx, ry in BODY], col)
    if canopy:
        m.loft([(2.3, .55, .3, .2), (1.35, .88, .55, .46), (.25, .94, .57, .48),
                (-.75, .74, .45, .32), (-1.55, .54, .1, .08)], GLASS)
        for z, w, top in ((1.35, .56, 1.35), (-.2, .55, 1.4)):       # canopy frames
            m.loft([(z, .9, w, top - .89), (z - .08, .9, w, top - .89)], CHROME)
    else:                                                            # cockpit interior
        m.box(-.62, .62, .72, .98, 1.45, 1.75, DARK)
        for x in (-.36, -.12, .12, .36):
            m.box(x - .08, x + .08, .84, .96, 1.43, 1.45, (.2, .75, .85))
    for side in (-1.0, 1.0):
        m.wing_panel(side * .55, side * 6.4, -.05, .32, 1.25, .75, 1.95, 1.18, .09, PEARL)
        m.wing_panel(side * 4.3, side * 6.4, .17, .36, .98, .76, .42, .34, .08, RED)
        m.wing_panel(side * 4.0, side * 4.3, .15, .17, 1.01, .98, .42, .42, .1, GOLD)
        m.wing_panel(side * 6.4, side * 6.75, .34, 1.2, .5, -.1, .95, .45, .05, NAVY)   # winglets
        light = (1.0, .05, .05) if side > 0 else (.05, 1.0, .2)      # red left, green right
        m.box(side * 6.42 - .09, side * 6.42 + .09, .26, .44, .55, .85, light)
        m.wing_panel(side * .2, side * 2.55, .36, .48, -3.95, -4.35, 1.15, .68, .06, PEARL)
        m.wing_panel(side * 2.1, side * 2.55, .46, .49, -4.27, -4.36, .72, .67, .075, RED)
        m.loft([(.9, -.55, .02, .02), (.3, -.55, .1, .1), (-.5, -.55, .02, .02)], CHROME)
        x = side * 1.55
        m.box(x - .05, x + .05, -1.0, .05, .14, .34, CHROME)
        for dx, rx, ry, col, zs in ((0, .17, .26, DARK, (.5, -.1)), (0, .08, .12, CHROME, (.52, -.12))):
            wheel = AircraftMesh()
            wheel.loft([(zs[0], -1.06, rx, ry * .85), (zs[1], -1.06, rx, ry * .85)], col)
            for i in range(0, len(wheel.v), 9):
                wheel.v[i] += x
            m.v += wheel.v
        pant = AircraftMesh()
        pant.loft([(.75, -.9, .02, .02), (.4, -.88, .23, .2), (-.1, -.88, .22, .18), (-.55, -.9, .02, .02)], RED)
        for i in range(0, len(pant.v), 9):
            pant.v[i] += x
        m.v += pant.v
    a, b, c, d = (.35, -3.55), (2.35, -4.85), (2.35, -5.57), (.35, -5.1)   # tail fin (y, z)
    for x in (-.07, .07):
        m.quad(*[(x, y, z) for y, z in (a, b, c, d)], NAVY)
    for u, v, col in ((a, b, RED), (b, c, NAVY), (c, d, NAVY)):
        m.quad((-.07, *u), (.07, *u), (.07, *v), (-.07, *v), col)
    m.box(-.09, .09, 1.45, 1.75, -5.1, -4.6, GOLD)                   # tail badge
    m.box(-.08, .08, 2.34, 2.46, -5.2, -4.9, RED)                    # beacon
    m.box(-.05, .05, -1.08, -.3, 3.1, 3.3, CHROME)
    m.loft([(3.45, -1.08, .02, .02), (3.35, -1.08, .14, .2), (3.05, -1.08, .14, .2),
            (2.95, -1.08, .02, .02)], DARK)
    return m.v


def build_propeller():
    m = AircraftMesh()
    m.loft([(-.05, 0, .32, .32), (.3, 0, .22, .22), (.62, 0, .02, .02)], GOLD)
    for k in range(3):
        c, s = math.cos(2 * PI * k / 3), math.sin(2 * PI * k / 3)

        def r(x, y, z=.04):
            return (x * c - y * s, x * s + y * c, z)

        m.quad(r(-.09, .28), r(.09, .28), r(.15, 1.45), r(-.15, 1.45), DARK)
        m.quad(r(-.15, 1.45), r(.15, 1.45), r(.07, 1.7), r(-.07, 1.7), GOLD)
    return m.v


def build_airfield():
    """Wide grass under the flying area and a marked runway outside the gate."""
    m = AircraftMesh()
    m.box(-224, 700, -.7, -.55, -700, 700, (.3, .48, .22))
    m.box(-60, 220, -.04, -.012, 46, 58, (.2, .21, .23))
    for x in range(-55, 215, 10):
        m.box(x, x + 5, -.012, -.005, 51.85, 52.15, PEARL)
    for z in (46.4, 57.4):
        m.box(-60, 220, -.012, -.005, z, z + .2, GOLD)
    return m.v


# boxes the plane can crash into: (x0, x1, height, z0, z1)
SOLIDS = [(-24.3, 32.3, 11.6, -14.3, .4), (-40.3, -24.7, 3.6, -14.3, .5),
          (32.8, 45.3, 3.6, -14.3, .5), (-5.2, 5.2, 6.1, 39.4, 40.6), (-42, 46, 2.3, 39.8, 40.2),
          (536, 568, 125, 61, 93)]


class Aircraft:
    START = (-20.0, 1.28, 52.0)

    def __init__(self):
        self.ground_y = 1.28
        self.occupied = False
        self.message = ""
        self.reset()

    def reset(self):
        self.pos = list(self.START)
        self.yaw = self.pitch = self.roll = self.speed = self.throttle = 0.0
        self.prop_angle = self.stick_x = self.stick_y = self.rudder = 0.0
        self.ground_y, self.since_hit, self.safe = 1.28, 9.0, tuple(self.START)

    @property
    def on_ground(self):
        return self.pos[1] <= self.ground_y + .03

    def local_to_world(self, pt):
        left, up, fwd = basis(self.yaw, self.pitch, self.roll)
        return tuple(self.pos[i] + left[i] * pt[0] + up[i] * pt[1] + fwd[i] * pt[2] for i in range(3))

    def cockpit_pos(self):
        return self.local_to_world((0.0, 1.38, .55))

    def exit_pos(self):
        import arena_building as campus
        for side in (3.2, -3.2):
            p = self.local_to_world((side, 0.0, .3))
            if not campus.blocked(p[0], p[2], self.pos[1] - 1.28):
                break
        return p[0], p[2]

    def update(self, dt, throttle_delta=0, brake=False, pitch_in=0, roll_in=0, yaw_in=0):
        ease = min(1.0, dt * 6.0)                       # soften key presses
        self.stick_x += (roll_in - self.stick_x) * ease
        self.stick_y += (pitch_in - self.stick_y) * ease
        self.rudder += (yaw_in - self.rudder) * ease
        if self.occupied:
            self.throttle = max(0.0, min(1.0, self.throttle + throttle_delta * .6 * dt))
        else:
            self.throttle = 0.0
        ground = self.on_ground
        self.safe = tuple(self.pos)
        self.since_hit += dt
        if self.since_hit > 3:
            self.message = ""
        accel = self.throttle * 14.0 - .0042 * self.speed ** 2 - 9.0 * math.sin(self.pitch)
        if ground:
            accel -= 14.0 if (brake or not self.occupied) else .8
        elif brake:
            accel -= 6.0                                # air brake
        self.speed = max(0.0, min(60.0, self.speed + accel * dt))
        self.prop_angle = (self.prop_angle + (self.throttle * 40 + self.speed) * dt) % (2 * PI)

        if ground:
            self.roll = 0.0
            self.yaw += (self.stick_x + self.rudder) * min(1.0, self.speed / 6.0) * .7 * dt
            lift = max(0.0, self.stick_y) * .25 if self.speed > 20 else 0.0
            self.pitch += (lift - self.pitch) * min(1.0, dt * 4)
        else:                                           # assisted flight: levels itself
            self.roll += (self.stick_x * .85 - self.roll) * min(1.0, dt * 3.0)
            self.pitch += (self.stick_y * .45 - self.pitch) * min(1.0, dt * 1.8)
            self.yaw += (math.tan(self.roll) * 14.0 / max(self.speed, 18.0) + self.rudder * .5) * dt

        fwd = basis(self.yaw, self.pitch, 0)[2]
        sink = max(0.0, 18.0 - self.speed) * .7         # too slow: settle gently
        climb = fwd[1] * self.speed - sink
        if ground:
            climb = max(0.0, climb)                     # wheels hold a parked plane up
        self.pos[0] += fwd[0] * self.speed * dt
        self.pos[1] = min(200.0, self.pos[1] + climb * dt)
        self.pos[2] += fwd[2] * self.speed * dt
        if not (-1900 < self.pos[0] < 900 and abs(self.pos[2]) < 400):   # edge of the map: turn home
            home = math.atan2(-self.pos[2], -self.pos[0])
            self.yaw += math.atan2(math.sin(home - self.yaw), math.cos(home - self.yaw)) * min(1.0, dt)

        x, y, z = self.pos
        import hills, ice, airport
        snow = ice.height(x, z)
        self.ground_y = 1.28 + (snow or 0.0)
        if ground and snow is not None and self.stick_y <= 0 and abs(y-self.ground_y) < 1:
            self.pos[1] = y = self.ground_y                # follow the slope while rolling
        if x < -228 and snow is None and y <= self.ground_y and not ground:
            self.crash("Skimmed the water. Stabilised.")
            self.pos[1], self.pitch = 5.0, .15
            return
        import sea
        lx, lz = sea.SHIP.local(x, z)
        if -282 < lx < -241 and 84 < lz < 98 and y < 14:
            return self.crash("Bumped the ship. Stabilised.")
        import forest
        if y < 9 and x > 70 and forest.blocked(x, z, 1.5):
            return self.crash("Clipped a tree. Stabilised.")
        roof = 46.6 if 216 < z < 230 and 4 < x - hills.road_x(222) < 18 else 0
        if (roof and y - 1 < roof) or 1 < hills.height(x, z) > y - 1.2 or any(a - 1 < x < b + 1 and c - 1 < z < d + 1 and y - 1 < h for a, b, h, c, d in SOLIDS + airport.SOLIDS):
            self.crash("Bumped something. Stabilised.")
        elif y <= self.ground_y:
            if not ground and (climb < -9.0 or abs(self.roll) > .6):
                self.pos[1], self.pitch, self.roll = self.ground_y, 0.0, 0.0
                self.speed *= .6
                self.since_hit, self.message = 0.0, "Hard landing. Stabilised."
            else:
                self.pos[1] = self.ground_y
                self.pitch = max(0.0, self.pitch)

    def crash(self, why):
        """Step back, level the wings and turn away."""
        grounded = self.safe[1] <= self.ground_y + .5
        self.pos = list(self.safe)
        if self.since_hit < .6 and not grounded:                          # still caught: climb clear
            self.pos[1] += 4.0
        self.yaw += PI
        self.pitch = self.roll = self.stick_x = self.stick_y = 0.0
        self.speed = 0.0 if grounded else 22.0
        self.since_hit, self.message = 0.0, why
