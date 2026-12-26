"""West coast: road, beach, pier, lighthouse, sea and a ship you can board."""
import math
from aircraft import AircraftMesh

SHORE, DECK = -227.0, 2.4
WALLS = []

_parts = []
def _b(x0, x1, y0, y1, z0, z1, col, solid=False):
    _parts.append((x0, x1, y0, y1, z0, z1, col))
    if solid:
        WALLS.append((x0, x1, y0, y1, z0, z1))

WHITE, RED, WOOD, DARK, NAVY = (.95,.95,.94), (.75,.1,.08), (.5,.34,.18), (.12,.12,.14), (.06,.1,.24)

_b(-212, -88, -.5, -.03, -70, 220, (.33,.52,.24))                      # land
_b(-224, 3, -.03, -.002, 74, 80, (.19,.2,.22))                         # coast road
for x in range(-220, -6, 9):
    _b(x, x+4, -.002, .001, 76.85, 77.15, WHITE)
for k in range(46):                                                    # pier planks and posts
    x = -268 + k
    _b(x, x+.94, -.2, .004, 74, 80, WOOD if k % 2 else (.44,.29,.15))
    if k % 6 == 0:
        for z in (74, 79.7):
            _b(x, x+.3, -1.5, .9, z, z+.3, (.3,.2,.1), True)
G0 = len(_parts)
for k in range(12):                                                    # gangway steps
    _b(-255.7, -252.3, -.2+k*.2, k*.2+.15, 80+k*5/12, 80+(k+1)*5/12, (.6,.62,.66))
for x in (-255.8, -252.2):
    for k in range(6):
        _b(x-.05, x+.05, k*.45, k*.45+1.1, 80+k, 80.1+k, WHITE)
S0, W0 = len(_parts), len(WALLS)
for y in (DECK+.55, DECK+1.05):                                        # deck rails
    for a, b in ((-268, -255.8), (-252.2, -242)):
        _b(a, b, y, y+.08, 85, 85.12, WHITE, True)
    _b(-268, -242, y, y+.08, 96.88, 97, WHITE, True)
    for x in (-268, -242.12):
        _b(x, x+.12, y, y+.08, 85, 97, WHITE, True)
for x in range(-268, -241, 2):
    for z in (85, 96.9):
        if not -256 < x < -252:
            _b(x, x+.1, DECK, DECK+1.1, z, z+.1, WHITE)
_b(-250, -244, DECK, DECK+3, 87.5, 94.5, WHITE, True)                  # cabin and bridge
_b(-249.5, -245, DECK+3, DECK+5.2, 88.5, 93.5, WHITE)
for y, a, b in ((DECK+1.4, -249.5, -244.5), (DECK+3.8, -249.2, -245.3)):
    for k in range(4):
        x = a + k*(b-a)/4
        _b(x, x+.8, y, y+.8, 87.45 if y < DECK+3 else 88.45, 87.5 if y < DECK+3 else 88.5, (.2,.45,.65))
for z in (89.3, 91.8):                                                 # funnels
    _b(-247.5, -246, DECK+5.2, DECK+7.8, z, z+1, RED)
    _b(-247.55, -245.95, DECK+7.8, DECK+8.3, z-.05, z+1.05, DARK)
_b(-262.1, -261.8, DECK, DECK+10, 90.9, 91.2, DARK, True)              # mast and flag
_b(-261.8, -259.3, DECK+8.6, DECK+10, 91, 91.05, (.95,.55,.1))
for i, x in enumerate((-266, -259, -257)):
    _b(x, x+1.6, DECK, DECK+1.2, 93.5, 95.3, ((.1,.35,.6),(.65,.3,.1),(.15,.45,.25))[i], True)

S1, W1 = len(_parts), len(WALLS)
_b(-222, -217, -.03, 1.2, 40, 45, (.45,.43,.4), True)                  # lighthouse
for k in range(8):
    r = 1.7 - k*.1
    _b(-219.5-r, -219.5+r, 1.2+k*1.8, 3+k*1.8, 42.5-r, 42.5+r, RED if k % 2 else WHITE)
_b(-220.5, -218.5, 15.6, 17.2, 41.5, 43.5, (1.0,.9,.4))
_b(-221, -218, 17.2, 17.7, 41, 44, DARK)

SHIP_WALLS = WALLS[W0:W1]          # in moored coordinates: they travel with the ship
del WALLS[W0:W1]
HOME = (-258.0, 91.0)
PLAN = [(-242,86.5), (-242,95.5), (-243.5,97), (-268,97), (-275,95.2), (-280,93),
        (-283,91), (-280,89), (-275,86.8), (-268,85), (-243.5,85)]        # hull, bow to sea

class Ship:
    def __init__(self):
        self.occupied = False
        self.dock()

    def dock(self):
        self.x, self.z = HOME
        self.heading, self.speed, self.rudder = math.pi, 0.0, 0.0

    @property
    def docked(self):
        return (self.x, self.z, self.heading) == (*HOME, math.pi)

    def world(self, lx, lz, heading=None, pos=None):
        d = (self.heading if heading is None else heading) - math.pi
        c, s, x, z = math.cos(d), math.sin(d), *(pos or (self.x, self.z))
        dx, dz = lx-HOME[0], lz-HOME[1]
        return x + c*dx - s*dz, z + s*dx + c*dz

    def local(self, x, z):
        d = self.heading - math.pi
        c, s, dx, dz = math.cos(d), math.sin(d), x-self.x, z-self.z
        return HOME[0] + c*dx + s*dz, HOME[1] - s*dx + c*dz

    def aboard(self, x, z, foot):
        lx, lz = self.local(x, z)
        return foot > 1.3 and -268 < lx < -242 and 85 < lz < 97

    def matrix(self):
        d = self.heading - math.pi
        c, s = math.cos(d), math.sin(d)
        return [c,0,s,0, 0,1,0,0, -s,0,c,0,
                self.x-(c*HOME[0]-s*HOME[1]), 0, self.z-(s*HOME[0]+c*HOME[1]), 1]

    def update(self, dt, throttle, turn):
        if throttle:
            self.speed = max(-4.0, min(14.0, self.speed + throttle*(2.5 if throttle > 0 else 3.5)*dt))
        else:
            self.speed *= max(0.0, 1 - .12*dt)
        self.rudder += (turn - self.rudder)*min(1.0, dt*2)
        heading = self.heading + self.rudder*.3*max(-1, min(1, self.speed/4))*dt
        pos = (self.x + math.cos(heading)*self.speed*dt, self.z + math.sin(heading)*self.speed*dt)
        for a, b in zip(PLAN, PLAN[1:]+PLAN[:1]):
            for t in (0, .25, .5, .75):
                x, z = self.world(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, heading, pos)
                import ice
                if not (ice.edge(z)+2 < x < -232 and -560 < z < 660) or ice.blocked(x, z, 0, 0) or (x > -269 and 73 < z < 81):
                    self.speed = 0.0            # ran into shore, pier or the edge
                    return
        self.heading, (self.x, self.z) = heading, pos

SHIP = Ship()

def floor(x, z):
    """Deck or gangway height under a point, else None."""
    lx, lz = SHIP.local(x, z)
    if -268 < lx < -242 and 85 <= lz < 97:
        return DECK
    if SHIP.docked and -255.7 < x < -252.3 and 80 <= z <= 85:
        return DECK*(z-80)/5
    return None

def blocked(x, z, foot, radius):
    if SHIP.aboard(x, z, foot):
        lx, lz = SHIP.local(x, z)
        return any(y1 > foot+.45 and y0 < foot+1.7 and
                   math.hypot(lx-min(max(lx,a),b), lz-min(max(lz,c),d)) < radius
                   for a, b, y0, y1, c, d in SHIP_WALLS)
    lx, lz = SHIP.local(x, z)                  # swimmers bump into the hull
    return foot < 1.3 and -282 < lx < -242 and 85 < lz < 97

def in_water(x, z, foot, depth):
    pier = x > -268 and 74 < z < 80
    gangway = SHIP.docked and -255.7 < x < -252.3 and 79 < z < 86
    return x < SHORE and foot < .3 and (depth > .5 or not (pier or gangway))

def _mesh(parts):
    m = AircraftMesh()
    for x0, x1, y0, y1, z0, z1, col in parts:
        m.box(x0, x1, y0, y1, z0, z1, col)
    return m

def build():
    m = _mesh(_parts[:G0] + _parts[S1:])
    m.quad((-212,-.03,-300), (-258,-8,-300), (-258,-8,420), (-212,-.03,420), (.86,.76,.52))   # beach
    for x, z, s in ((-208,66,1), (-214,92,1.2), (-205,108,.9), (-211,25,1.1), (-207,-5,1)):   # palms
        for k in range(6):
            m.box(x+k*k*.04, x+.5+k*k*.04, k*s, (k+1)*s, z, z+.5, (.42,.3,.16))
        top = (x+1.3, 6*s, z+.25)
        for i in range(8):
            a = i*math.tau/8
            mid = (top[0]+2*math.cos(a), top[1]+.5, top[2]+2*math.sin(a))
            tip = (top[0]+4*math.cos(a), top[1]-1.3, top[2]+4*math.sin(a))
            side = (-.6*math.sin(a), 0, .6*math.cos(a))
            l = tuple(mid[j]+side[j] for j in range(3))
            r = tuple(mid[j]-side[j] for j in range(3))
            m.quad(top, l, tip, r, (.1,.45,.15))
    import random
    r = random.Random(8)
    m.quad((-1900,-8,-600), (-256,-8,-600), (-256,-8,700), (-1900,-8,700), (.62,.55,.38))    # seabed
    for k in range(0, 46, 6):                                          # posts reach the bed
        for z in (74, 79.7):
            m.box(-268+k, -267.7+k, -8, -1.5, z, z+.3, (.25,.17,.08))
    for _ in range(500):                                               # weeds, rocks, fish
        x, z = r.uniform(-340, -245), r.uniform(30, 150)
        kind = r.random()
        if kind < .55:
            h, col = r.uniform(.8, 3.2), (.08, r.uniform(.3,.55), .2)
            m.tri((x-.2,-8,z), (x+.2,-8,z), (x+r.uniform(-.5,.5), -8+h, z), col)
        elif kind < .7:
            s = r.uniform(.3, 1.2)
            m.box(x, x+s*1.6, -8, -8+s, z, z+s, (.38,.36,.33))
        else:
            y = r.uniform(-6.5, -1.2)
            col = r.choice(((1.0,.55,.05), (.95,.85,.1), (.2,.8,.9), (.9,.2,.3)))
            a, b, c, d = (x,y,z), (x+.3,y+.14,z), (x+.6,y,z), (x+.3,y-.14,z)
            m.quad(a, b, c, d, col)
            m.tri(c, (x+.85,y+.16,z), (x+.85,y-.16,z), col)
    return m.v

def build_gangway():
    return _mesh(_parts[G0:S0]).v

def build_ship():
    m = _mesh(_parts[S0:S1])
    for lo, hi, col in ((-1.2, .2, RED), (.2, DECK-.35, NAVY), (DECK-.35, DECK, WHITE)):
        for a, b in zip(PLAN, PLAN[1:]+PLAN[:1]):
            m.quad((a[0],lo,a[1]), (b[0],lo,b[1]), (b[0],hi,b[1]), (a[0],hi,a[1]), col)
    for a, b in zip(PLAN[1:], PLAN[2:]):
        m.tri(*[(p[0], DECK, p[1]) for p in (PLAN[0], a, b)], (.6,.43,.25))
    def box(*v):
        m.box(*v)
    gold, black, glass, orange = (.95,.72,.2), (.07,.07,.08), (.15,.4,.6), (.95,.4,.05)
    for z, out in ((85, -1), (97, 1)):
        box(-268, -243.5, 1.55, 1.68, z-.04+out*.04, z+.04+out*.04, gold)
        for k in range(11):                                            # portholes
            x = -266 + k*2.1
            box(x, x+.55, .7, 1.25, z-.06+out*.04, z+.06+out*.04, gold)
            box(x+.08, x+.47, .78, 1.17, z-.08+out*.05, z+.08+out*.05, glass)
        for x in (-264, -257.5):                                       # life rings on the rails
            zz = z - out*.2
            for dx, dy, w, h in ((0,0,.8,.18), (0,.6,.8,.18), (0,0,.18,.78), (.62,0,.18,.78)):
                box(x+dx, x+dx+w, DECK+.25+dy, DECK+.25+dy+h, zz-.06, zz+.06, orange)
        box(-278, -276.6, .5, 1.9, 91+out*2.9, 91+out*3.3, black)      # anchors
    for z in (86.1, 94.9):                                             # lifeboats on davits
        box(-250, -244.5, DECK+3.25, DECK+4.05, z, z+1.0, orange)
        box(-249.6, -244.9, DECK+4.05, DECK+4.2, z+.1, z+.9, (.9,.9,.9))
        for x in (-249, -245.5):
            box(x, x+.15, DECK+3, DECK+4.5, z+.45, z+.6, black)
    box(-251.3, -249.8, DECK+3, DECK+3.2, 86.3, 95.7, (.9,.9,.9))      # bridge wings
    box(-249.56, -249.44, DECK+3.6, DECK+4.8, 88.8, 93.2, glass)
    box(-247.4, -247.2, DECK+5.2, DECK+6.6, 90.9, 91.1, black)         # radar
    box(-248.5, -246.1, DECK+6.6, DECK+6.75, 90.8, 91.2, (.85,.85,.85))
    for x in (-272, -270):                                             # bow winches
        box(x, x+1, DECK, DECK+.6, 90, 92, black)
    for p, q in (((-282.5, DECK+.2), (-262, DECK+10)), ((-262, DECK+10), (-248, DECK+5.4))):   # rigging
        m.quad((p[0], p[1], 91), (q[0], q[1], 91), (q[0], q[1]+.06, 91), (p[0], p[1]+.06, 91), black)
    return m.v

def build_wake():
    m = AircraftMesh()
    import random
    r = random.Random(2)
    for i in range(520):                    # scattered foam, widening behind the stern
        t = r.random()**1.4
        x, z = -241.5 + t*38, 91 + r.gauss(0, 2.2 + t*4)
        w, h = (.15 + r.random()*.55)*(1-t*.7), -.36 + r.random()*.02
        m.quad((x-w,h,z), (x,h,z-w*.6), (x+w*1.6,h,z), (x,h,z+w*.6), (.82,.9,.94))
    return m.v

def build_water():
    m = AircraftMesh()
    m.quad((-1900,-.38,-600), (-227,-.38,-600), (-227,-.38,700), (-1900,-.38,700), (.04,.25,.38))
    return m.v
