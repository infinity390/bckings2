"""Hill station: smooth terrain, winding road, pine forest and a summit lookout."""
import math, random
from aircraft import AircraftMesh, _unit

X0, Z0, STEP, NX, NZ = -220.0, 95.0, 4.0, 110, 78

def _s(t):
    t = max(0.0, min(1.0, t))
    return t*t*(3-2*t)

def _hash(i, j):
    return (math.sin(i*127.1 + j*311.7)*43758.5453) % 1.0

def _noise(x, z):
    i, j = math.floor(x), math.floor(z)
    u, v = _s(x-i), _s(z-j)
    a = _hash(i, j)*(1-u) + _hash(i+1, j)*u
    b = _hash(i, j+1)*(1-u) + _hash(i+1, j+1)*u
    return a*(1-v) + b*v

def road_x(z):
    return 18*math.sin((z-95)/30) * _s((z-95)/30)

def _raw(x, z):
    road = 40*_s((z-100)/110)
    ridge = sum((1-abs(2*_noise(x/s, z/s)-1))*w for s, w in ((75, .65), (31, .25), (13, .1)))
    peak = (6 + 85*ridge**3) * _s((z-100)/90)
    h = road + (peak-road)*_s((abs(x-road_x(z))-8)/40)
    if 180 < z < 265:                                   # level summit
        h += (40-h)*_s(1 - (math.hypot(x-road_x(222), z-222)-24)/14)
    return h * _s((z-95)/12) * _s((400-z)/50) * _s((220-abs(x))/50)

H = [[_raw(X0+i*STEP, Z0+j*STEP) for j in range(NZ)] for i in range(NX)]

def height(x, z):
    """Exactly the drawn surface; 0 outside the hills."""
    fx, fz = (x-X0)/STEP, (z-Z0)/STEP
    i, j = int(fx), int(fz)
    if fz < 0 or fx < 0 or i >= NX-1 or j >= NZ-1:
        return 0.0
    u, v = fx-i, fz-j
    if u > v:
        return H[i][j] + (H[i+1][j]-H[i][j])*u + (H[i+1][j+1]-H[i+1][j])*v
    return H[i][j] + (H[i][j+1]-H[i][j])*v + (H[i+1][j+1]-H[i][j+1])*u

def _house():
    out, cx = [], road_x(222)
    def b(x0, x1, y0, y1, z0, z1, col, solid=True):     # x from the door wall, y from the floor
        out.append((cx+5+x0, cx+5+x1, 40+y0, 40+y1, z0, z1, col, solid))
    wall, wood, dark, red, white = (.9,.82,.66), (.5,.3,.14), (.2,.12,.07), (.65,.1,.1), (.95,.95,.92)
    b(0,12, -.1,.03, 217,229, (.55,.38,.2), False)              # floor
    b(0,12, 3.5,3.65, 217,229, white, False)                    # ceiling
    for x in (0, 11.75):                                        # end walls, door at x=0
        door = x == 0
        for z0, z1 in ((217,218.5), (220.5,221.5), (224.5,225.5), (227.5,229)):
            b(x,x+.25, 0,3.5, z0,z1, wall)
        for z0 in (218.5, 225.5):                               # windows
            b(x,x+.25, 0,1, z0,z0+2, wall); b(x,x+.25, 2.4,3.5, z0,z0+2, wall)
            b(x,x+.25, 1.65,1.72, z0,z0+2, dark, False)
        b(x,x+.25, 2.7 if door else 0, 3.5, 221.5,224.5, wall, door is False)
    b(0,.1, 0,2.7, 221.4,221.5, dark, False); b(0,.1, 0,2.7, 224.5,224.6, dark, False)
    b(.25,1.75, 0,2.65, 224.5,224.62, wood, False)              # open door
    for z in (217, 228.75):
        b(.25,11.75, 0,3.5, z,z+.25, wall)
    b(11,11.75, 0,1.8, 221.5,224.5, (.55,.25,.18))              # fireplace
    b(10.95,11.02, .15,.9, 222.3,223.7, (.05,.04,.04), False)
    b(10.93,10.96, .2,.55, 222.6,223.4, (1.0,.55,.1), False)
    b(6,10, .03,.05, 221,225, red, False)                       # rug
    b(6,9, 0,.5, 217.4,218.6, (.15,.3,.5)); b(6,9, .5,1.2, 217.25,217.6, (.15,.3,.5))
    b(3,5.5, .75,.85, 225.5,227, wood); b(4.1,4.4, 0,.75, 226.1,226.4, dark, False)
    for z in (224.8, 227.2):
        b(3.8,4.7, .45,.52, z,z+.5, dark)
    b(8.5,11.7, 0,.55, 226.3,228.7, wood); b(8.6,11.6, .55,.75, 226.4,228.6, white, False)
    b(11,11.6, .75,.92, 226.8,228.2, red, False)
    b(.6,3.2, 0,2.3, 217.25,217.7, wood)                        # bookshelf
    for k in range(18):
        b(.75+k*.13,.85+k*.13, 1.2,1.65, 217.7,217.73, ((.7,.1,.1),(.1,.4,.2),(.1,.2,.6))[k%3], False)
    b(5.5,6.5, 3.35,3.5, 222.5,223.5, (1.0,.92,.6), False)      # lamp
    return out

HOUSE = _house()
HOUSE_WALLS = [h[:6] for h in HOUSE if h[7]]

PINES = []
_r = random.Random(4)
while len(PINES) < 520:
    x, z = _r.uniform(-170, 170), _r.uniform(105, 330)
    if abs(x-road_x(z)) > 9 and 1 < height(x, z) < 52 and math.hypot(x-road_x(222), z-222) > 32:
        PINES.append((x, z, _r.uniform(.7, 1.5)))

def _vertex(m, i, j):
    x, z, h = X0+i*STEP, Z0+j*STEP, H[i][j]
    dx = (H[min(i+1, NX-1)][j] - H[max(i-1, 0)][j]) / (2*STEP)
    dz = (H[i][min(j+1, NZ-1)] - H[i][max(j-1, 0)]) / (2*STEP)
    n, k = _unit((-dx, 1, -dz)), _noise(x/9, z/9)
    col = (.2+.12*k, .38+.12*k, .13+.05*k)                    # grass
    for amount, other in ((_s((math.hypot(dx, dz)-.7)/.5), (.34+.14*k, .31+.12*k, .28+.1*k)),
                          (_s((h+12*k-62)/8), (.93, .95, .98))):
        col = tuple(a+(b-a)*amount for a, b in zip(col, other))
    m.v.extend((x, h, z, *n, *col))

def build():
    m = AircraftMesh()
    for i in range(NX-1):
        for j in range(NZ-1):
            for di, dj in ((0,0), (1,0), (1,1), (0,0), (1,1), (0,1)):
                _vertex(m, i+di, j+dj)
    def p(x, z, lift=.12):
        return (x, height(x, z)+lift, z)
    for z in range(95, 222):                                   # asphalt and markings
        a, b = road_x(z), road_x(z+1)
        for k in range(-4, 4):
            m.quad(p(a+k*.8, z), p(a+k*.8+.8, z), p(b+k*.8+.8, z+1), p(b+k*.8, z+1), (.17,.18,.2))
        for off, col in ((-2.9, (.95,.95,.9)), (2.9, (.95,.95,.9)), (0, (.95,.75,.1))):
            if off or z % 6 < 3:
                m.quad(p(a+off-.08, z, .15), p(a+off+.08, z, .15), p(b+off+.08, z+1, .15), p(b+off-.08, z+1, .15), col)
        if z % 4 == 0 and z > 112:                             # marker posts
            for off in (-4, 4):
                x, y, _ = p(a+off, z)
                m.box(x-.1, x+.1, y-.3, y+.8, z-.1, z+.1, (.92,.92,.92))
                m.box(x-.11, x+.11, y+.55, y+.72, z-.11, z+.11, (.85,.1,.08))
    cx, y = road_x(222), 40.0                                  # summit house, rail, bench
    for x0, x1, y0, y1, z0, z1, col, solid in HOUSE:
        m.box(x0, x1, y0, y1, z0, z1, col)
    for za, zb in ((216, 223), (230, 223)):                    # pitched roof
        m.quad((cx+4.3,43.6,za), (cx+17.7,43.6,za), (cx+17.7,46.6,zb), (cx+4.3,46.6,zb), (.6,.16,.12))
    for x in (cx+5, cx+17):
        m.tri((x,43.6,217), (x,43.6,229), (x,46.4,223), (.9,.82,.66))
    for k in range(-12, 13, 2):
        m.box(cx+k-.07, cx+k+.07, y, y+1.1, 234, 234.14, (.4,.25,.12))
    for h in (.6, 1.05):
        m.box(cx-12, cx+12, y+h, y+h+.08, 234.02, 234.1, (.4,.25,.12))
    m.box(cx-8, cx-5.5, y+.4, y+.5, 228, 228.6, (.5,.3,.15))
    m.box(cx-8, cx-5.5, y+.5, y+1.1, 227.95, 228.05, (.5,.3,.15))
    return m.v

def build_sky():
    m = AircraftMesh()
    m.box(-500, 500, -500, 500, -500, 500, (1, 1, 1))
    return m.v
