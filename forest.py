"""East end of the road: a wide forest with detailed pines, roaming deer, a campsite and ponds."""
import math, random
from aircraft import AircraftMesh, _unit

CELL, TRUNKS, CHUNK = 4.0, {}, 28.0
XMAX, ZMIN, ZMAX = 600, -420, 400
ROAD_END = 536

def _clear(x, z):
    """Keep the road, runway, trail, clearings and hills free of trees."""
    return ((240 < x and 115 < z < 325) or (320 < x < 515 and 80 < z < 150) or (x > 515 and 45 < z < 110) or 71 < z < 83 or (x < 235 and 40 < z < 64) or (x < 228 and z > 92)
            or math.hypot(x-170, z-20) < 17 or math.hypot(x-230, z+55) < 20
            or (167 < x < 173 and 20 < z < 74))

_r = random.Random(11)
TREES, _spots = [], set()
while len(TREES) < 3600:
    x, z = _r.uniform(72, XMAX-15), _r.uniform(ZMIN+15, ZMAX-15)
    key = (int(x//5), int(z//5))
    if not _clear(x, z) and key not in _spots:
        _spots.add(key)
        pine = _r.random() < .72
        TREES.append((x, z, _r.uniform(.75, 1.45), pine))
        TRUNKS.setdefault((int(x//CELL), int(z//CELL)), []).append((x, z))

def blocked(x, z, radius=.3):
    i, j = int(x//CELL), int(z//CELL)
    return any(math.hypot(x-a, z-b) < radius+.35
               for di in (-1, 0, 1) for dj in (-1, 0, 1) for a, b in TRUNKS.get((i+di, j+dj), ()))

# ---------------------------------------------------------------- tree models
def _tri(m, pts, normals, col):
    for p, n in zip(pts, normals):
        m.v.extend((*p, *n, *col))

def _trunk(m, height, r0, sides=9):
    for k in range(sides):
        a, b = k*math.tau/sides, (k+1)*math.tau/sides
        na, nb = (math.cos(a), 0, math.sin(a)), (math.cos(b), 0, math.sin(b))
        p = lambda n, r, y: (n[0]*r, y, n[2]*r)
        col = (.27, .17, .1) if k % 2 else (.33, .22, .13)
        _tri(m, (p(na,r0,0), p(nb,r0,0), p(nb,.04,height)), (na, nb, nb), col)
        _tri(m, (p(na,r0,0), p(nb,.04,height), p(na,.04,height)), (na, nb, na), col)

def build_pine(seed):
    """About 10 m tall: drooping whorls of jagged needle fronds."""
    m, r = AircraftMesh(), random.Random(seed)
    _trunk(m, 9.6, .28)
    for tier in range(15):
        t = tier/14
        y, length = 1.7 + t*8.0, 2.7*(1-t)**.85 + .35
        for k in range(8):
            a = k*math.tau/8 + tier*.83 + r.uniform(-.2, .2)
            ux, uz, L = math.cos(a), math.sin(a), length*r.uniform(.8, 1.12)
            g = r.uniform(-.03, .04) + t*.05
            col = (.035+g*.4, .19+g, .095+g*.4)
            n = _unit((ux*.6, .8, uz*.6))
            def at(f, side, lift=0.0):
                return (ux*L*f - uz*side, y - math.sin(f*2.4)*L*.3 + lift, uz*L*f + ux*side)
            for j in range(3):
                f0, f1 = j/3, (j+1)/3
                wide = L*.27*(1-f0*.65)
                for s in (-1, 1):
                    _tri(m, (at(f0, 0, .06), at(f1+.04, 0, .03), at(f0+.2, s*wide, -.1)), (n, n, n), col)
    for k in range(7):                                                   # crown tip
        a, b = k*math.tau/7, (k+1)*math.tau/7
        m.tri((.35*math.cos(a), 9.3, .35*math.sin(a)), (.35*math.cos(b), 9.3, .35*math.sin(b)), (0, 10.5, 0), (.08,.27,.13))
    return m.v

def build_broadleaf():
    m, r = AircraftMesh(), random.Random(3)
    _trunk(m, 4.6, .3)
    for cx, cy, cz, rad in ((0,5.6,0,2.0), (1.4,4.6,.6,1.3), (-1.3,4.8,-.7,1.4), (.2,4.5,-1.4,1.2), (-.4,4.4,1.4,1.2)):
        for _ in range(int(rad*120)):
            d = _unit((r.gauss(0,1), r.gauss(0,1), r.gauss(0,1)))
            q = rad*r.uniform(.65, 1.05)
            p = (cx+d[0]*q, cy+d[1]*q*.8, cz+d[2]*q)
            g = r.uniform(-.05, .07) + d[1]*.04
            _tri(m, [(p[0]+r.uniform(-.3,.3), p[1]+r.uniform(-.2,.2), p[2]+r.uniform(-.3,.3)) for _ in range(3)],
                 (d, d, d), (.15+g, .34+g, .07))
    return m.v

def _far(m, x, z, s, pine):
    def cone(y, rad, h, col):
        ring = [(x+rad*math.cos(k*math.tau/7), y, z+rad*math.sin(k*math.tau/7)) for k in range(8)]
        for a, b in zip(ring, ring[1:]):
            m.tri(a, b, (x, y+h, z), col)
    m.box(x-.2*s, x+.2*s, 0, (2.2 if pine else 4)*s, z-.2*s, z+.2*s, (.3,.19,.11))
    if pine:
        for y, rad, h in ((1.3, 2.4, 3.6), (3.6, 1.9, 3.3), (5.8, 1.35, 3.0), (7.8, .8, 2.7)):
            cone(y*s, rad*s, h*s, (.055,.22,.11))
    else:
        cone(5*s, 2.4*s, 2.2*s, (.18,.37,.08))
        cone(5*s, 2.4*s, -1.8*s, (.13,.28,.06))

def chunks(extra):
    """Group trees by map square. extra = (x, y, z, size) pines elsewhere."""
    out = {}
    trees = [(x, 0.0, z, s, p) for x, z, s, p in TREES] + [(x, y, z, s, True) for x, y, z, s in extra]
    for t in trees:
        out.setdefault((int(t[0]//CHUNK), int(t[2]//CHUNK)), []).append(t)
    result = []
    for (i, j), members in out.items():
        m = AircraftMesh()
        for x, y, z, s, pine in members:
            start = len(m.v)
            _far(m, x, z, s, pine)
            m.v[start+1::9] = [v+y for v in m.v[start+1::9]]
        result.append(((i+.5)*CHUNK, (j+.5)*CHUNK, members, m.v))
    return result

# ---------------------------------------------------------------- deer
TAN, PALE, BROWN, BLACK = (.56,.36,.18), (.88,.8,.66), (.3,.18,.09), (.06,.05,.04)

def _limb(m, length, r0, r1, col):
    """Tapered bone hanging down from its joint."""
    for k in range(8):
        a, b = k*math.tau/8, (k+1)*math.tau/8
        na, nb = (math.cos(a), 0, math.sin(a)), (math.cos(b), 0, math.sin(b))
        p = lambda n, r, y: (n[0]*r, y, n[2]*r)
        _tri(m, (p(na,r0,0), p(nb,r0,0), p(nb,r1,-length)), (na,nb,nb), col)
        _tri(m, (p(na,r0,0), p(nb,r1,-length), p(na,r1,-length)), (na,nb,na), col)

def build_deer():
    """Returns meshes: body, head with neck, stag head, upper leg, lower leg."""
    body = AircraftMesh()
    body.loft([(-.75,.02,.04,.05), (-.68,.05,.22,.25), (-.4,.04,.29,.31), (0,-.02,.26,.29),
               (.38,.02,.3,.34), (.62,.06,.2,.27), (.72,.08,.03,.05)], TAN, 16)
    body.loft([(-.5,-.1,.02,.02), (-.3,-.1,.22,.22), (.4,-.1,.2,.2), (.55,-.05,.02,.02)], PALE, 12)
    body.loft([(-.86,.22,.01,.01), (-.74,.14,.1,.11), (-.66,.1,.04,.04)], PALE, 8)
    def head(stag):
        m = AircraftMesh()
        neck = [(-.05,0,.14,.19), (.18,.24,.11,.14), (.32,.5,.085,.1), (.38,.62,.05,.05)]
        m.loft(neck, TAN, 12)
        m.loft([(.22,.62,.05,.05), (.34,.66,.13,.13), (.5,.62,.095,.095), (.68,.56,.055,.055), (.72,.55,.02,.02)], TAN, 12)
        m.box(-.045, .045, .515, .585, .68, .745, BLACK)
        for s in (-1, 1):
            m.box(s*.115-.018, s*.115+.018, .665, .7, .43, .47, BLACK)
            a, b, c, d = (s*.07,.73,.32), (s*.2,.86,.27), (s*.27,.98,.25), (s*.1,.9,.3)
            m.tri(a, b, c, BROWN); m.tri(a, c, d, PALE)
            if stag:
                for p, q in (((.07,.76,.36),(.2,1.08,.28)), ((.2,1.08,.28),(.38,1.34,.3)),
                             ((.2,1.08,.28),(.19,1.36,.44)), ((.38,1.34,.3),(.4,1.58,.4))):
                    m.quad((s*p[0]-.022,p[1],p[2]), (s*p[0]+.022,p[1],p[2]), (s*q[0]+.015,q[1],q[2]), (s*q[0]-.015,q[1],q[2]), PALE)
        return m.v
    upper, lower = AircraftMesh(), AircraftMesh()
    _limb(upper, .5, .1, .045, TAN)
    _limb(lower, .48, .045, .03, BROWN)
    lower.box(-.045, .045, -.56, -.47, -.04, .07, BLACK)
    return body.v, head(False), head(True), upper.v, lower.v

class Deer:
    def __init__(self, x, z, seed):
        self.r = random.Random(seed)
        self.x, self.z, self.stag = x, z, seed % 3 == 0
        self.heading = self.r.uniform(0, math.tau)
        self.state, self.timer, self.speed, self.phase, self.neck = "graze", 2.0, 0.0, 0.0, 1.0
        self.down = 0.0

    def update(self, dt, px, pz):
        if self.down > 0:                                # knocked over by Mjolnir
            self.down -= dt
            self.speed = 0.0
            if self.down <= 0:
                self.state, self.timer = "flee", 3.0
            return
        away = math.hypot(self.x-px, self.z-pz)
        self.timer -= dt
        if away < 11:                                    # startled
            self.state, self.timer = "flee", 2.5
            self.heading = math.atan2(self.z-pz, self.x-px)
        elif away < 22 and self.state != "flee":
            self.state, self.timer = "alert", .5
        elif self.timer <= 0:
            self.state = self.r.choice(("graze", "graze", "walk", "alert"))
            self.timer = self.r.uniform(2, 7)
            if self.state == "walk":
                self.heading += self.r.uniform(-1.5, 1.5)
        goal = {"walk": 1.0, "flee": 7.5}.get(self.state, 0.0)
        self.speed += (goal-self.speed)*min(1.0, dt*4)
        if self.speed > .05:
            for turn in (0, .7, -.7, 1.6, -1.6, 3.14):   # steer round trees
                h = self.heading + turn
                x, z = self.x+math.cos(h)*self.speed*dt, self.z+math.sin(h)*self.speed*dt
                ahead = (x+math.cos(h)*1.2, z+math.sin(h)*1.2)
                if 80 < x < XMAX-20 and ZMIN+20 < z < ZMAX-20 and not (x < 232 and (z > 88 or 40 < z < 64)) and not (x > 530 and 55 < z < 100) and not (x > 240 and 115 < z < 325) and not blocked(*ahead, .5):
                    self.heading, self.x, self.z = h, x, z
                    break
        self.phase += dt*(self.speed*3.2 if self.speed > .05 else 0)
        down = {"graze": 1.0, "alert": -.15}.get(self.state, .15)
        self.neck += (down-self.neck)*min(1.0, dt*3)

_d = random.Random(21)
DEER = []
for home in ((182,31), (222,-38), (120,-20), (140,45-80), (300,40), (330,-120), (260,370), (400,0)):
    for k in range(3):
        DEER.append(Deer(home[0]+_d.uniform(-9, 9), home[1]+_d.uniform(-9, 9), len(DEER)))

def build():
    """Ground, road, undergrowth, pond and campsite."""
    m, r = AircraftMesh(), random.Random(5)
    def cone(x, y, z, rad, h, col, n=6):
        ring = [(x+rad*math.cos(k*math.tau/n), y, z+rad*math.sin(k*math.tau/n)) for k in range(n+1)]
        for a, b in zip(ring, ring[1:]):
            m.tri(a, b, (x, y+h, z), col)
    def blob(x, y, z, rad, col):
        cone(x, y, z, rad, rad*.9, col)
        cone(x, y, z, rad, -rad*.6, col)
    m.box(99, XMAX, -.4, -.03, ZMIN, 95, (.2,.33,.11))
    m.box(221, XMAX, -.4, -.03, 95, ZMAX, (.2,.33,.11))
    m.box(3, ROAD_END, -.03, -.004, 74, 80, (.19,.2,.22))
    for x in range(8, ROAD_END-4, 9):
        m.box(x, x+4, -.004, -.001, 76.85, 77.15, (.95,.95,.92))
    m.box(168, 172, -.03, -.013, 20, 74, (.45,.33,.2))
    for _ in range(5000):                                               # grass tufts, bushes, flowers
        x, z = r.uniform(72, XMAX-10), r.uniform(ZMIN+10, ZMAX-10)
        if not _clear(x, z):
            if r.random() < .25:
                blob(x, .15, z, r.uniform(.25, .7), (.12,.3,.08))
            else:
                for k in range(4):
                    a = r.uniform(0, math.tau)
                    m.tri((x-.07, 0, z), (x+.07, 0, z), (x+.35*math.cos(a), r.uniform(.3,.7), z+.35*math.sin(a)), (.27,.47,.13))
            if r.random() < .06:
                m.box(x+.6, x+.72, .15, .27, z, z+.12, r.choice(((.9,.2,.2), (.95,.85,.2), (.7,.4,.9))))
    for _ in range(220):
        x, z = r.uniform(75, XMAX-20), r.uniform(ZMIN+20, ZMAX-20)
        if not _clear(x, z):
            blob(x, .2, z, r.uniform(.4, 1.4), (.42,.42,.4))
    for k in range(32):                                                 # pond
        a, b = k*math.tau/32, (k+1)*math.tau/32
        m.tri((230,.01,-55), (230+15*math.cos(a),.01,-55+11*math.sin(a)), (230+15*math.cos(b),.01,-55+11*math.sin(b)), (.1,.34,.45))
        blob(230+15.5*math.cos(a), .1, -55+11.5*math.sin(a), .6, (.45,.43,.38))
    for x in (163, 175):                                                # tents
        a, b, c, d = (x-2.5,0,14), (x+2.5,0,14), (x,2.6,14), 5
        col = (.8,.35,.08) if x < 170 else (.1,.35,.6)
        m.quad(a, c, (x,2.6,14+d), (a[0],0,14+d), col)
        m.quad(b, c, (x,2.6,14+d), (b[0],0,14+d), col)
        m.tri(a, b, c, (col[0]*.6, col[1]*.6, col[2]*.6))
    for k in range(10):                                                 # campfire and logs
        a = k*math.tau/10
        blob(170+1.1*math.cos(a), .12, 25+1.1*math.sin(a), .28, (.4,.4,.4))
    cone(170, .05, 25, .6, 1.4, (1.0,.45,.05))
    cone(170, .05, 25, .35, 1.9, (1.0,.85,.2))
    for z in (22, 28):
        m.box(167.5, 172.5, 0, .5, z-.3, z+.3, (.4,.25,.12))
    return m.v
