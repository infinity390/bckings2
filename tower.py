"""The Great Tower at the east end of the forest road: 30 floors, stairs, lift and roof deck."""
from aircraft import AircraftMesh

X0, Z0, SIZE, FH, FLOORS = 536.0, 61.0, 32.0, 4.0, 30
WALLS = {n: [] for n in range(FLOORS+1)}      # solid boxes per level, tower coordinates

STONE, TRIM, FLOOR, CEIL = (.72,.74,.78), (.2,.28,.42), (.66,.63,.58), (.94,.94,.91)
WOOD, DARK, RED, BLUE = (.55,.36,.18), (.12,.12,.15), (.7,.12,.12), (.15,.32,.65)
GREEN, WHITE, GOLD, GLASS = (.18,.5,.2), (.96,.96,.96), (.95,.72,.2), (.35,.65,.85)

def box(m, n, u0, u1, y0, y1, v0, v1, col, solid=False):
    """y is measured from level n."""
    b = n*FH
    m.box(X0+u0, X0+u1, b+y0, b+y1, Z0+v0, Z0+v1, col)
    if solid:
        WALLS[n].append((u0, u1, b+y0, b+y1, v0, v1))

def wall(m, n, axis, at, a, b, holes=(), col=CEIL, t=.12, h=FH-.25):
    """Wall along 'u' or 'v' at position `at`. holes = (start, end, sill, head)."""
    def seg(p, q, y0, y1):
        if axis == "u": box(m, n, p, q, y0, y1, at-t, at+t, col, True)
        else:           box(m, n, at-t, at+t, y0, y1, p, q, col, True)
    for p, q, sill, head in holes:
        seg(a, p, 0, h)
        if sill: seg(p, q, 0, sill)
        seg(p, q, head, h)
        a = q
    seg(a, b, 0, h)

def shell(m, n):
    """Outer walls, slab, stairs and lift: visible from anywhere."""
    for u0, u1, v0, v1 in ((0,32,0,32),) if n == 0 else ((0,24,0,32), (24,32,0,11), (24,32,21,32)):
        box(m, n, u0, u1, -.25, 0, v0, v1, CEIL)
        box(m, n, u0, u1, 0, .004, v0, v1, FLOOR)
    lift = ((9.9,10.1), (13.9,14.1))
    for u0, u1 in lift:
        box(m, n, u0, u1, 0, 3, 13.1, 15.4, GOLD, True)
    box(m, n, 9.9, 14.1, 3, 3.25, 13.1, 15.4, GOLD)
    box(m, n, 10.1, 13.9, .004, .02, 13.1, 15.4, RED)
    if n == FLOORS:                                    # roof deck
        for axis, at in (("u",.2), ("u",31.8), ("v",.2), ("v",31.8)):
            wall(m, n, axis, at, 0, 32, col=STONE, t=.2, h=1.2)
        for v in (11, 21):
            wall(m, n, "u", v, 24, 32, col=TRIM, h=1.1)
        wall(m, n, "v", 24, 11, 15.9, col=TRIM, h=1.1)
        for k in range(8):                             # spire
            r = 1.6 - k*.19
            box(m, n, 6-r, 6+r, k*3, k*3+3, 6-r, 6+r, GOLD if k % 2 else TRIM, k == 0)
        return
    door = [(13.5, 18.5, 0, 3.4)] if n == 0 else []
    windows = [(a, a+3.6, 1.0, 3.2) for a in (2.5, 10, 18.4, 25.9)]
    for axis, at in (("u",.2), ("u",31.8), ("v",.2), ("v",31.8)):
        holes = windows
        if axis == "v" and at < 1 and door:
            holes = [windows[0]] + door + [windows[3]]
        wall(m, n, axis, at, 0, 32, holes, STONE, .2, FH)
        for a, b, sill, head in holes:                 # frames and mullions
            for p in (a+(b-a)/3, a+(b-a)*2/3) if sill else (a-.1, b):
                if axis == "u": box(m, n, p, p+.08, sill, head, at-.06, at+.06, DARK)
                else:           box(m, n, at-.06, at+.06, sill, head, p, p+.08, DARK)
    box(m, n, -.15, 32.15, 3.75, 4, -.15, 0, TRIM)     # bands round the outside
    box(m, n, -.15, 32.15, 3.75, 4, 32, 32.15, TRIM)
    box(m, n, -.15, 0, 3.75, 4, 0, 32, TRIM)
    box(m, n, 32, 32.15, 3.75, 4, 0, 32, TRIM)
    wall(m, n, "u", 11, 24, 31.6, col=STONE, h=FH)     # stairwell
    wall(m, n, "u", 21, 24, 31.6, col=STONE, h=FH)
    wall(m, n, "u", 16, 24, 29, col=TRIM, t=.2, h=FH)
    if n == 0:
        wall(m, n, "v", 24.1, 16.2, 21, col=STONE)     # cupboard under the stairs
    for i in range(10):
        u, y = 24 + i*.5, (i+1)*.2
        box(m, n, u, u+.5, y-.3, y, 11.1, 15.8, DARK if i % 2 else TRIM)
        box(m, n, 29-(i+1)*.5, 29-i*.5, 2+y-.3, 2+y, 16.2, 20.9, DARK if i % 2 else TRIM)
    box(m, n, 29, 31.6, 1.75, 2, 11.1, 20.9, FLOOR)    # half landing

# ------------------------------------------------ rooms
# f(du0,du1, y0,y1, d0,d1): du from the room centre, d from the window wall
def library(f):
    for du in (-2.6, -.3, 2):
        f(du, du+.6, 0, 2.6, .6, 4, WOOD, True)
        for k, col in enumerate((RED, BLUE, GREEN, GOLD)):
            f(du-.03, du+.63, .3+k*.6, .7+k*.6, .8, 3.8, col)
    f(-1.5, 1.5, .7, .8, 6, 7.5, WOOD, True)
def bedroom(f):
    for du in (-2.6, .8):
        f(du, du+1.8, 0, .5, .5, 3.6, WOOD, True)
        f(du+.05, du+1.75, .5, .7, .6, 3.5, BLUE)
        f(du+.3, du+1.5, .7, .85, .7, 1.3, WHITE)
    f(-.5, .5, 0, .8, .5, 1.3, WOOD, True)
    f(-1.8, 1.8, .004, .02, 4.5, 7.5, RED)
def office(f):
    for du in (-2.6, .9):
        for d in (1.2, 5):
            f(du, du+1.7, .72, .8, d, d+.9, WOOD, True)
            f(du+.5, du+1.2, .95, 1.5, d+.1, d+.18, DARK)
            f(du+.8, du+.9, .8, .95, d+.1, d+.18, DARK)
            f(du+.6, du+1.1, 0, .5, d+1.2, d+1.7, DARK, True)
def lounge(f):
    f(-2.5, 2.5, 0, .5, .8, 2, RED, True); f(-2.5, 2.5, .5, 1.3, .6, 1, RED)
    f(-1, 1, .4, .5, 3, 4.2, WOOD, True)
    f(-2, 2, .8, 3, 7.9, 8, DARK, True); f(-1.85, 1.85, .95, 2.85, 7.85, 7.9, GLASS)
def lab(f):
    for d in (1.5, 5):
        f(-2.6, 2.6, .85, .95, d, d+1, WHITE, True); f(-2.4, 2.4, 0, .85, d+.3, d+.7, STONE)
        for k, col in enumerate((RED, GREEN, BLUE, GOLD, GREEN)):
            f(-2.2+k, -1.95+k, .95, 1.4, d+.3, d+.55, col)
def garden(f):
    for du in (-2.6, 1.2):
        for d in (.8, 5):
            f(du, du+1.4, 0, .6, d, d+1.4, WOOD, True)
            f(du+.6, du+.8, .6, 1.8, d+.6, d+.8, WOOD)
            f(du, du+1.4, 1.5, 2.5, d, d+1.4, GREEN)
    f(-.8, .8, 0, .4, 3, 4.6, STONE, True); f(-.65, .65, .4, .42, 3.15, 4.45, GLASS)
def gym(f):
    for du in (-2.5, 0, 2):
        f(du, du+.8, 0, .25, 1, 3, DARK, True); f(du, du+.8, .25, 1.4, 1, 1.15, STONE)
    f(-1.5, 1.5, .5, .65, 5.5, 6.3, RED, True)
    f(-2.4, 2.4, 1.1, 1.18, 5.85, 5.95, STONE)
    for du in (-2.4, 1.9):
        f(du, du+.5, .8, 1.5, 5.6, 6.2, DARK)
def gallery(f):
    for k, (a, b) in enumerate(((RED,GOLD), (BLUE,WHITE), (GREEN,RED))):
        du = -2.8 + k*2
        f(du, du+1.6, 1, 2.8, .4, .48, a); f(du+.3, du+1.2, 1.4, 2.3, .48, .5, b)
    for du in (-2, 1.3):
        f(du, du+.7, 0, 1, 4, 4.7, WHITE, True); f(du+.15, du+.55, 1, 1.8, 4.15, 4.55, GOLD)

ROOMS = [("Library", library), ("Bedrooms", bedroom), ("Offices", office), ("Lounge", lounge),
         ("Laboratory", lab), ("Sky garden", garden), ("Gym", gym), ("Art gallery", gallery)]
# centre u, window wall v, direction into the room
SPOTS = [(6,.4,1), (18,.4,1), (6,31.6,-1), (18,31.6,-1), (28,.4,1), (28,31.6,-1)]

def theme(n):
    return "Lobby" if n == 0 else "Roof deck" if n == FLOORS else ROOMS[(n-1) % 8][0] + " floor"

def interior(m, n):
    for u in (4, 8, 16, 20):                                   # ceiling lamps
        for v in (6, 16, 26):
            box(m, n, u-.6, u+.6, 3.68, 3.74, v-.15, v+.15, (1.0,.96,.75))
    if n == 0:
        for u in (7, 17):
            for v in (8, 24):
                box(m, n, u-.5, u+.5, 0, 3.75, v-.5, v+.5, GOLD, True)
        box(m, n, 17, 18, 0, 1.1, 3, 9, WOOD, True)             # reception
        box(m, n, 8, 12, 0, .5, 22, 26, STONE, True)            # fountain
        box(m, n, 8.3, 11.7, .5, .53, 22.3, 25.7, GLASS)
        box(m, n, 9.8, 10.2, .5, 2.2, 23.8, 24.2, GLASS)
        box(m, n, 1, 23, .004, .012, 15.5, 16.5, RED)           # carpet
        return
    wall(m, n, "u", 13, .4, 24, [(5,7,0,2.8), (17,19,0,2.8)])
    wall(m, n, "u", 19, .4, 24, [(5,7,0,2.8), (17,19,0,2.8)])
    wall(m, n, "v", 12, .4, 13)
    wall(m, n, "v", 12, 19, 31.6)
    wall(m, n, "v", 24, .4, 13, [(4.5,6.5,0,2.8)])
    wall(m, n, "v", 24, 19, 31.6, [(25.5,27.5,0,2.8)])
    box(m, n, 1, 23, .004, .012, 15.6, 16.4, RED)
    for i, (cu, wv, sign) in enumerate(SPOTS):
        def f(a, b, y0, y1, d0, d1, col, solid=False):
            v0, v1 = sorted((wv+sign*d0, wv+sign*d1))
            box(m, n, cu+a, cu+b, y0, y1, v0, v1, col, solid)
        # each floor is themed; one room in six is something different
        ROOMS[(n-1 + (3 if i == 5 else 0)) % 8][1](f)

def build():
    """Returns the shell mesh and one interior mesh per floor."""
    for w in WALLS.values():
        w.clear()
    m, inside_meshes = AircraftMesh(), []
    for n in range(FLOORS+1):
        shell(m, n)
    for n in range(FLOORS):
        part = AircraftMesh()
        interior(part, n)
        inside_meshes.append(part.v)
    for r, bits in enumerate(("111 111 10001 111 110", "010 101 10001 100 101", "010 101 10101 111 110",
                              "010 101 11011 100 101", "010 111 10001 111 101")):
        for i, bit in enumerate(bits):                          # TOWER over the door
            if bit == "1":
                box(m, 1, -.25, -.15, 1.6-r*.35, 1.95-r*.35, 12.5+i*.33, 12.83+i*.33, GOLD)
    return m.v, inside_meshes

# ------------------------------------------------ collision and lift
def near(x, z, margin=0.0):
    return -margin <= x-X0 <= SIZE+margin and -margin <= z-Z0 <= SIZE+margin

def level(foot):
    return max(0, min(FLOORS, int((foot+.5)//FH)))

def surfaces(x, z):
    if not near(x, z):
        return []
    u, v = x-X0, z-Z0
    if not (24 < u < 31.8 and 11 < v < 21):
        return [n*FH for n in range(FLOORS+1)]
    if u >= 29:
        return [n*FH+2 for n in range(FLOORS)]
    rise = .4*(u-24) if v < 16 else 2 + .4*(29-u)
    return [n*FH+rise for n in range(FLOORS)]

def blocked(x, z, foot, radius):
    if not near(x, z, radius+.2):
        return False
    u, v, at = x-X0, z-Z0, int(foot//FH)
    for n in range(max(0, at-1), min(FLOORS, at+1)+1):
        for a, b, y0, y1, c, d in WALLS[n]:
            if y1 > foot+.45 and y0 < foot+1.7:
                du, dv = u-min(max(u,a),b), v-min(max(v,c),d)
                if du*du + dv*dv < radius*radius:
                    return True
    return False

def in_lift(x, z):
    return 10.1 < x-X0 < 13.9 and 13.1 < z-Z0 < 15.4
