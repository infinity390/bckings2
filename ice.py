"""Across the western sea: icebergs, a glacier valley and an Antarctic plateau."""
import math, random
from aircraft import AircraftMesh, _unit
from hills import _noise, _s

DS, DZ, ND, Z0, NZ = 8.0, 10.0, 51, -600.0, 131       # d = distance inland from the ice edge
SNOW, ICE, BLUE, DEEP = (.86,.9,.95), (.62,.8,.9), (.3,.6,.82), (.08,.28,.48)
_E = [-545 + 12*math.sin((Z0+j*DZ)/37) + 6*math.sin((Z0+j*DZ)/13) for j in range(NZ)]

def edge(z):
    f = max(0.0, min(NZ-1.001, (z-Z0)/DZ))
    j = int(f)
    return _E[j] + (_E[j+1]-_E[j])*(f-j)

def centre(d):                                        # the glacier winds inland
    return 91 + 28*math.sin(d/55)*_s(d/60)

def _h(d, z):
    valley = .4 + 13.6*_s(d/180)
    cliff = 14 + 9*_noise(d/30, z/30)
    plain = 14 + 7*_noise(d/45, z/45)*_s((math.hypot(d-240, z-91)-35)/30)
    peaks = 55*(1-abs(2*_noise(d/70+7, z/70)-1))**3 * _s((d-280)/80)
    sides = cliff + (plain-cliff)*_s((d-150)/60)
    w = _s((abs(z-centre(d))-30)/14) * (1-_s((d-170)/40))
    flat = 1-_s((math.hypot(d-240, z-91)-35)/30)
    h = valley + (sides-valley)*w + (plain-valley)*_s((d-170)/40)*(1-w)
    return h + (14-h)*flat + peaks

H = [[_h(i*DS, Z0+j*DZ) for j in range(NZ)] for i in range(ND)]

def height(x, z):
    """Snow surface under a point, or None over open water."""
    fd, fz = (edge(z)-x)/DS, (z-Z0)/DZ
    if fd < 0 or not 0 <= fz < NZ-1:
        return None
    fd = min(fd, ND-1.001)
    i, j = int(fd), int(fz)
    u, v = fd-i, fz-j
    if u > v:
        return H[i][j] + (H[i+1][j]-H[i][j])*u + (H[i+1][j+1]-H[i+1][j])*v
    return H[i][j] + (H[i][j+1]-H[i][j])*v + (H[i+1][j+1]-H[i][j+1])*u

_r = random.Random(6)
BERGS = []
while len(BERGS) < 26:
    x, z = _r.uniform(-525, -340), _r.uniform(-220, 380)
    if abs(z-91) > 32:
        BERGS.append((x, z, _r.uniform(3, 9)))

# research station: a hut you can walk into (door faces the glacier)
SX, SZ = -545 - 240, 91.0
SX = edge(SZ) - 240
WALLS = [(SX-5, SX+5, SZ-4, SZ-3.7), (SX-5, SX+5, SZ+3.7, SZ+4), (SX-5, SX-4.7, SZ-4, SZ+4),
         (SX+4.7, SX+5, SZ-4, SZ-1.2), (SX+4.7, SX+5, SZ+1.2, SZ+4)]

def blocked(x, z, foot, radius):
    if x > -320:
        return False
    for a, b, r in BERGS:
        if math.hypot(x-a, z-b) < r*.8 + radius and foot < r:
            return True
    for a, b, c, d in WALLS:
        if 13 < foot < 17 and math.hypot(x-min(max(x,a),b), z-min(max(z,c),d)) < radius:
            return True
    h = height(x, z)
    if h is None or h <= foot + .05:
        return False
    k = height(x+.5, z), height(x, z+.5)                  # too steep to climb
    return any(q is not None and abs(q-h) > .5 for q in k)

def build():
    m = AircraftMesh()
    def vert(i, j):
        z, h = Z0+j*DZ, H[i][j]
        x = _E[j]-i*DS
        dd = (H[min(i+1,ND-1)][j]-H[max(i-1,0)][j])/(2*DS)
        dz = (H[i][min(j+1,NZ-1)]-H[i][max(j-1,0)])/(2*DZ)
        col = BLUE if math.hypot(dd, dz) > .8 else ICE if abs(z-centre(i*DS)) < 30 and i*DS < 180 else SNOW
        m.v.extend((x, h, z, *_unit((dd, 1, -dz)), *col))
    for i in range(ND-1):
        for j in range(NZ-1):
            for a, b in ((0,0), (1,0), (1,1), (0,0), (1,1), (0,1)):
                vert(i+a, j+b)
    for j in range(NZ-1):                                  # cliff face into the sea
        z = Z0+j*DZ
        m.quad((_E[j],-8,z), (_E[j+1],-8,z+DZ), (_E[j+1],H[0][j+1],z+DZ), (_E[j],H[0][j],z),
               BLUE if j % 2 else ICE)
    r = random.Random(9)
    for d in range(14, 175, 9):                            # crevasses across the glacier
        z = centre(d) + r.uniform(-14, 14)
        for k in range(-5, 5):
            a, b = z+k*1.8, z+(k+1)*1.8
            x0, x1 = edge(a)-d-r.uniform(-.4,.4), edge(b)-d
            m.quad((x0,height(x0,a)+.06,a), (x0-.9,height(x0-.9,a)+.06,a),
                   (x1-.9,height(x1-.9,b)+.06,b), (x1,height(x1,b)+.06,b), DEEP)
    for x, z, s in BERGS:
        ring = [(x+s*math.cos(k*math.tau/7)*r.uniform(.8,1.1), -.6, z+s*math.sin(k*math.tau/7)) for k in range(7)]
        top = (x+r.uniform(-1,1), s*r.uniform(.8,1.5), z)
        for k in range(7):
            m.tri(ring[k], ring[(k+1) % 7], top, SNOW if k % 3 else ICE)
    red, dark = (.78,.14,.1), (.1,.1,.12)
    for a, b, c, d in WALLS:
        m.box(a, b, 13.8, 17.2, c, d, red)
    m.box(SX-5.3, SX+5.3, 17.2, 17.5, SZ-4.3, SZ+4.3, dark)
    m.box(SX+4.7, SX+5, 16.4, 17.2, SZ-1.2, SZ+1.2, red)
    m.box(SX-4.6, SX-2.6, 14, 14.6, SZ-3.5, SZ+.5, (.2,.35,.6))        # bunk
    m.box(SX-1, SX+1, 14.8, 14.9, SZ+2, SZ+3.3, (.55,.36,.18))         # table and radio
    m.box(SX-.4, SX+.4, 14.9, 15.4, SZ+2.8, SZ+3.2, dark)
    m.box(SX+9, SX+9.15, 14, 22, SZ+6, SZ+6.15, dark)                  # flag
    m.box(SX+9.15, SX+11.6, 20.4, 21.9, SZ+6.05, SZ+6.1, (.95,.55,.1))
    for n, (dx, dz) in enumerate(((-4,13), (5,17), (-12,-14))):        # igloos
        x, z = SX+dx, SZ+dz
        m.loft([(z-2.4,14,.05,.05), (z-1.7,14,1.9,1.6), (z,14,2.6,2.3), (z+1.7,14,1.9,1.6), (z+2.4,14,.05,.05)], SNOW, 14)
        for k in range(len(m.v) - 4*14*6*9, len(m.v), 9):
            m.v[k] += x
    return m.v

def build_penguin():
    m = AircraftMesh()
    black, white, orange = (.05,.06,.09), (.95,.95,.95), (.98,.6,.08)
    def egg(z, w, lo, hi, col):
        mid, ry = (lo+hi)/2, (hi-lo)/2
        for a, b in ((-1,-.6), (-.6,0), (0,.6), (.6,1)):
            ra, rb = math.sqrt(1-a*a*.97), math.sqrt(1-b*b*.97)
            for k in range(10):
                t, u = k*math.tau/10, (k+1)*math.tau/10
                p = lambda q, r, ang: (w*r*math.cos(ang), mid+ry*q, z+w*r*math.sin(ang))
                m.quad(p(a,ra,t), p(a,ra,u), p(b,rb,u), p(b,rb,t), col)
    egg(0, .25, .08, .8, black); egg(.07, .2, .1, .68, white); egg(.02, .16, .72, 1.02, black)
    m.box(-.035, .035, .84, .9, .15, .3, orange)
    for s in (-1, 1):
        m.box(s*.27-.03, s*.27+.03, .28, .62, -.08, .08, black)
        m.box(s*.11-.07, s*.11+.07, 0, .08, -.05, .2, orange)
    return m.v

def build_snow():
    m, r = AircraftMesh(), random.Random(12)
    for _ in range(700):
        x, y, z = r.uniform(-25,25), r.uniform(0,20), r.uniform(-25,25)
        m.tri((x,y,z), (x+.06,y,z), (x+.03,y+.06,z+.02), (1,1,1))
    return m.v

PENGUINS = []
while len(PENGUINS) < 36:
    d, z = _r.uniform(8, 250), _r.uniform(50, 135)
    if abs(z-centre(d)) < 24 and math.hypot(d-240, z-91) > 14:
        PENGUINS.append((edge(z)-d, z, _r.uniform(0, math.tau)))
