"""A drivable sports car: model and handling."""
import math
from aircraft import AircraftMesh, basis, _unit
import arena_building as campus

PAINT, BLACK, GLASS, CHROME = (.85,.04,.06), (.04,.04,.05), (.07,.13,.2), (.8,.82,.86)
WHEELS = [(.93,1.35), (-.93,1.35), (.93,-1.35), (-.93,-1.35)]     # (x, z); first two steer

def shell(m, sections, col, power=4.0, segs=36):
    """Smooth rounded body through (z, half_width, bottom, top) sections."""
    def pt(sec, i):
        z, w, lo, hi = sec
        c, s = math.cos(math.tau*i/segs), math.sin(math.tau*i/segs)
        f = lambda v, e: math.copysign(abs(v)**e, v)
        ry = (hi-lo)/2
        return ((w*f(c, 2/power), lo+ry+ry*f(s, 2/power), z),
                _unit((f(c, 2-2/power)/w, f(s, 2-2/power)/ry, 0)))
    for a, b in zip(sections, sections[1:]):
        for i in range(segs):
            q = (pt(a, i), pt(a, i+1), pt(b, i+1), pt(b, i))
            for k in (0,1,2,0,2,3):
                m.v.extend((*q[k][0], *q[k][1], *col))
    for z, w, lo, hi in (sections[0], sections[-1]):              # end caps
        for i in range(segs):
            m.tri((0,(lo+hi)/2,z), pt((z,w,lo,hi), i)[0], pt((z,w,lo,hi), i+1)[0], col)

def build_car():
    m = AircraftMesh()
    shell(m, [(-2.25,.82,.42,.92), (-1.9,.98,.34,1.02), (-.8,.96,.3,.98), (.7,.95,.3,.94),
              (1.7,.97,.32,.84), (2.15,.85,.34,.66), (2.32,.6,.38,.55)], PAINT)
    shell(m, [(-1.55,.7,.88,1.02), (-.9,.77,.88,1.4), (-.1,.75,.88,1.46), (.95,.73,.85,.95)], GLASS, 3)
    shell(m, [(-.95,.6,1.34,1.43), (-.6,.63,1.38,1.49), (.05,.6,1.38,1.48), (.25,.52,1.34,1.4)], PAINT)
    for x in (-.22, .22):                                          # racing stripes
        for z0, y0, z1, y1 in ((.95,.952,1.7,.855), (1.7,.855,2.15,.675), (-2.2,.935,-1.9,1.035)):
            m.quad((x-.11,y0,z0), (x+.11,y0,z0), (x+.11,y1,z1), (x-.11,y1,z1), (.97,.97,.97))
    for s in (-1, 1):
        m.box(s*.5-.2, s*.5+.2, .5, .6, 2.24, 2.34, (1.0,.97,.75))            # headlights
        m.box(s*.5-.25, s*.5+.25, .7, .82, -2.29, -2.24, (1.0,.05,.02))       # tail lights
        m.box(s*.94-.06, s*.94+.06, .3, .42, -.9, .9, BLACK)                  # side skirts
        m.box(s*.92-.1, s*.92+.1, 1.0, 1.12, .62, .78, PAINT)                 # mirrors
        m.box(s*.7-.05, s*.7+.05, .95, 1.25, -2.0, -1.9, BLACK)               # spoiler legs
        m.box(s*.4-.09, s*.4+.09, .44, .54, -2.34, -2.22, CHROME)             # exhausts
        for z in (-1.35, 1.35):                                               # wheel arches
            m.box(s*.9-.08, s*.9+.1, .76, .84, z-.5, z+.5, BLACK)
    m.box(-.98, .98, 1.23, 1.3, -2.14, -1.82, BLACK)
    m.box(-.45, .45, .38, .48, 2.27, 2.35, BLACK)                             # grille
    return m.v

def build_wheel():
    """Centred on its axle, which runs along x."""
    m = AircraftMesh()
    def disc(x0, x1, r, col, n=24):
        for i in range(n):
            a, b = math.tau*i/n, math.tau*(i+1)/n
            p, q = (r*math.sin(a), r*math.cos(a)), (r*math.sin(b), r*math.cos(b))
            m.quad((x0,*p), (x1,*p), (x1,*q), (x0,*q), col)
            for x in (x0, x1):
                m.tri((x,0,0), (x,*p), (x,*q), col)
    disc(-.15, .15, .42, BLACK)
    disc(-.16, .16, .27, CHROME)
    disc(-.165, .165, .2, (.15,.15,.17))
    for k in range(5):                                             # spokes show the spin
        c, s = math.cos(k*math.tau/5), math.sin(k*math.tau/5)
        for x in (-.172, .172):
            m.quad((x,-.04*s,.04*c), (x,.04*s,-.04*c), (x,.24*c+.02*s,.24*s-.02*c), (x,.24*c-.02*s,.24*s+.02*c), CHROME)
    m.box(-.18, .18, -.05, .05, -.05, .05, (.95,.7,.1))
    return m.v

class Car:
    START = (0.0, 68.0, math.pi/2)

    def __init__(self):
        self.occupied = False
        self.reset()

    def reset(self):
        self.x, self.z, self.yaw = self.START
        self.y = self.pitch = self.roll = self.speed = self.steer = self.spin = 0.0

    def local(self, lx, ly, lz):
        left, up, fwd = basis(self.yaw, self.pitch, self.roll)
        return [(self.x, self.y, self.z)[i] + left[i]*lx + up[i]*ly + fwd[i]*lz for i in range(3)]

    def hits(self, x, z, yaw, obstacles):
        c, s = math.cos(yaw), math.sin(yaw)
        for along in (-1.95, -1.0, 0, 1.0, 1.95):
            for side in (-.7, .7):
                px, pz = x + c*along - s*side, z + s*along + c*side
                if px < -227 and not (px > -267.6 and 74.3 < pz < 79.7):   # keep out of the sea
                    return True
                ground = campus.floor_height(px, pz, self.y + 1.2)    # slopes are not walls
                if campus.blocked(px, pz, ground) or any(math.hypot(px-a, pz-b) < r for a, b, r in obstacles):
                    return True
        return False

    def update(self, dt, gas, turn, handbrake, obstacles=()):
        v = self.speed
        if gas > 0:
            v += (16 if v < 0 else 9*(1-max(v, 0)/38))*dt
        elif gas < 0:
            v -= (18 if v > .2 else 4)*dt
        drag = (20 if handbrake else 1.0 + .012*abs(v))*dt
        v = math.copysign(max(0.0, abs(v)-drag), v) if not gas or handbrake else v
        v -= 5.0*math.sin(self.pitch)*dt if (gas or abs(v) > .3) else 0
        v = max(-8.0, min(36.0, v))
        limit = .6/(1+abs(v)/14)                                   # gentler steering at speed
        self.steer += (turn*limit - self.steer)*min(1.0, dt*7)
        yaw = self.yaw + v*math.tan(self.steer)/2.7*dt
        x = max(-290.0, min(560.0, self.x + math.cos(yaw)*v*dt))
        z = max(-380.0, min(370.0 if self.x > 232 else 233.0, self.z + math.sin(yaw)*v*dt))
        if self.hits(x, z, yaw, obstacles):
            v *= -.25                                              # soft bounce
        else:
            self.x, self.z, self.yaw = x, z, yaw
        self.speed = v
        self.spin = (self.spin + v/.42*dt) % math.tau
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        h = lambda a, b: campus.floor_height(self.x + c*a - s*b, self.z + s*a + c*b, self.y + 1.2)
        front, back, right, left = h(1.35, 0), h(-1.35, 0), h(0, .93), h(0, -.93)
        ease = min(1.0, dt*12)
        self.y += ((front+back)/2 - self.y)*ease
        self.pitch += (math.atan2(front-back, 2.7) - self.pitch)*ease
        self.roll += (math.atan2(left-right, 1.86) - self.roll)*ease
