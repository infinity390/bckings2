import math
"""College block: 3 floors, 9 classrooms, open corridors, walkable staircase."""
FH, FLOORS, RADIUS = 3.6, 3, 0.3
WALLS, FLATS, RAMPS = [], [], []   # collision data
V = []

WALL, TRIM, FLOOR, CEIL = (.93,.87,.72), (.62,.25,.18), (.66,.63,.58), (.95,.95,.92)
WOOD, DARK, BOARD, WHITE = (.62,.42,.22), (.2,.2,.22), (.08,.28,.18), (.97,.97,.97)

def quad(a, b, c, d, n, col):
    for p in (a, b, c, a, c, d):
        V.extend((*p, *n, *col))

def box(x0, x1, y0, y1, z0, z1, col, solid=True, top=None):
    quad((x0,y1,z0),(x1,y1,z0),(x1,y1,z1),(x0,y1,z1),(0,1,0),top or col)
    quad((x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1),(0,-1,0),col)
    for x, n in ((x0,-1),(x1,1)):
        quad((x,y0,z0),(x,y0,z1),(x,y1,z1),(x,y1,z0),(n,0,0),col)
    for z, n in ((z0,-1),(z1,1)):
        quad((x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z),(0,0,n),col)
    if solid:
        WALLS.append((x0,x1,y0,y1,z0,z1))

def wall_x(x0, x1, z, y, holes):
    """Wall running along x. holes = (start, end, sill, head)."""
    cur = x0
    for a, b, sill, head in sorted(holes):
        box(cur, a, y, y+FH-.2, z-.12, z+.12, WALL)
        if sill > 0:
            box(a, b, y, y+sill, z-.12, z+.12, WALL)
            box(a-.05, b+.05, y+sill, y+sill+.07, z-.18, z+.18, TRIM, False)
            for i in range(1, 6):   # window bars
                bx = a + (b-a)*i/6
                box(bx-.02, bx+.02, y+sill, y+head, z-.02, z+.02, DARK, False)
        box(a, b, y+head, y+FH-.2, z-.12, z+.12, WALL)
        cur = b
    box(cur, x1, y, y+FH-.2, z-.12, z+.12, WALL)

def bench(x, z0, z1, y):
    """Student desk and seat, facing the board at -x."""
    box(x, x+.5, y+.72, y+.78, z0, z1, WOOD)
    box(x+.02, x+.06, y+.3, y+.72, z0, z1, WOOD, False)
    box(x+.7, x+1.05, y+.43, y+.49, z0, z1, WOOD)
    box(x+1.05, x+1.1, y+.49, y+.95, z0, z1, WOOD)
    for z in (z0+.05, z1-.1):
        for lx, h in ((x+.05,.72), (x+.4,.72), (x+.75,.43), (x+1.0,.43)):
            box(lx, lx+.05, y, y+h, z, z+.05, DARK, False)

def classroom(x0, y):
    x1 = x0 + 16
    wall_x(x0, x1, -4, y, [(x0+1.2,x0+2.8,0,2.5), (x0+4.5,x0+7,1,2.5),
                           (x0+9,x0+11.5,1,2.5), (x0+13,x0+15,1,2.5)])
    wall_x(x0, x1, -14, y, [(x0+a, x0+a+2.4, 1, 2.6) for a in (2,6.8,11.6)])
    box(x0+1.2, x0+1.28, y, y+2.45, -5.7, -4.12, TRIM, False)          # open door
    bx = x0 + .13
    box(bx, bx+.05, y+.9, y+2.6, -11.8, -6.4, WOOD, False)              # board frame
    box(bx+.05, bx+.07, y+1, y+2.5, -11.7, -6.5, BOARD, False)
    box(bx+.05, bx+.15, y+.92, y+.97, -11.7, -6.5, WOOD, False)         # chalk tray
    for i, length in enumerate((2.8, 1.9, 2.4, 1.3)):                   # chalk writing
        yy = y + 2.25 - i*.28
        box(bx+.07, bx+.075, yy, yy+.04, -11.3, -11.3+length, WHITE, False)
    box(x0+1.5, x0+2.4, y+.74, y+.8, -10.6, -8.8, WOOD)                 # teacher table
    box(x0+1.55, x0+1.6, y, y+.74, -10.55, -8.85, WOOD)
    box(x0+.6, x0+1.1, y+.45, y+.5, -10, -9.5, DARK)                    # chair
    box(x0+.6, x0+.66, y, y+1.05, -10, -9.5, DARK, False)
    for row in range(6):
        x = x0 + 4.3 + row*1.75
        bench(x, -13.3, -10.2, y)
        bench(x, -8.6, -6.0, y)
    for fx in (x0+5, x0+11):                                            # ceiling fans
        box(fx-.03, fx+.03, y+2.95, y+3.4, -9.03, -8.97, DARK, False)
        box(fx-.75, fx+.75, y+2.93, y+2.95, -9.09, -8.91, WHITE, False)
        box(fx-.09, fx+.09, y+2.92, y+2.96, -9.75, -8.25, WHITE, False)
    for lx in (x0+4, x0+12):                                            # tube lights
        box(lx, lx+1.2, y+3.32, y+3.4, -5.6, -5.45, WHITE, False)
    box(x0+7, x0+9, y+1.3, y+2.3, -4.16, -4.12, (.5,.7,.5), False)      # notice board

def stairs(y):
    for x0, x1, start, rise_to_back in ((24.3,27.9,y,True), (28.3,31.9,y+FH/2,False)):
        ya, yb = (start+FH/2, start) if rise_to_back else (start, start+FH/2)
        RAMPS.append((x0, x1, -11, -4, ya, yb))       # height at z=-11 and z=-4
        for i in range(12):
            d = 7/12
            top = start + (i+1)*FH/24
            z = -4-(i+1)*d if rise_to_back else -11+i*d
            box(x0, x1, top-.3, top, z, z+d, FLOOR, False)
            box(x0, x1, top-.03, top+.005, z, z+d, TRIM if i % 2 else DARK, False)
    box(24, 32, y+FH/2-.2, y+FH/2, -14, -11, CEIL, False, FLOOR)        # half landing
    FLATS.append((24, 32, -14, -11, y+FH/2))
    box(27.9, 28.3, y, y+FH+1.1, -11, -4, WALL)                          # centre wall

def sign(text, cx, y, z, col=DARK, k=.1):
    """Block lettering facing +z, centred on cx, top edge at y."""
    x = cx - len(text)*2*k
    box(x-.15, cx+len(text)*2*k+.05, y-5*k-.1, y+.1, z-.04, z, WHITE, False)
    for ch in text:
        for r, bits in enumerate(FONT[ch]):
            for i, bit in enumerate(bits):
                if bit == "1":
                    box(x+i*k, x+(i+1)*k, y-(r+1)*k, y-r*k, z, z+.02, col, False)
        x += 4*k

def chair(x, z):
    box(x, x+.5, .45, .5, z, z+.5, DARK)
    box(x, x+.06, 0, 1.05, z, z+.5, DARK, False)

def office():
    x0 = -24
    wall_x(x0, x0+16, -4, 0, [(x0+1.2,x0+2.8,0,2.5), (x0+5,x0+8,1,2.5), (x0+10,x0+13,1,2.5)])
    wall_x(x0, x0+16, -14, 0, [(x0+a, x0+a+2.4, 1, 2.6) for a in (2,6.8,11.6)])
    sign("OFFICE", x0+2, 3.25, -3.82)
    box(x0+4.5, x0+13.5, 0, 1.05, -7.2, -6.7, WOOD)                    # front counter
    for x in (x0+4.5, x0+8.5, x0+12.5):                                # staff desks
        box(x, x+2, .72, .8, -11, -10, WOOD)
        box(x+.05, x+1.95, 0, .72, -10.1, -10.05, WOOD, False)
        box(x+.6, x+1.4, .95, 1.5, -10.4, -10.33, DARK, False)         # monitor
        box(x+.95, x+1.05, .8, .95, -10.4, -10.33, DARK, False)
        chair(x+.75, -11.9)
    for i in range(7):                                                 # cupboards
        x = x0+3.5+i*1.6
        box(x, x+1.4, 0, 2, -13.85, -13.3, (.45,.5,.55))
        box(x+.68, x+.72, .1, 1.9, -13.3, -13.28, DARK, False)
    box(x0+14.8, x0+15.6, .42, .5, -10, -6, WOOD)                      # visitors' bench

def canteen():
    box(33, 45, -.02, 0, -14, 0, CEIL, False, FLOOR)
    wall_x(33, 45, 0, 0, [(34,36.5,1,2.6), (38,40,0,2.6), (41.5,44,1,2.6)])
    wall_x(33, 45, -14, 0, [])
    for x in (33, 45):
        box(x-.12, x+.12, 0, 3.4, -14, 0, WALL)
    box(32.8, 45.3, 3.4, 3.6, -14.3, .5, CEIL, False, TRIM)
    sign("CANTEEN", 39, 3.3, .16, TRIM)
    box(34, 44, 0, 1.1, -11.2, -10.6, TRIM)                            # serving counter
    box(33.9, 44.1, 1.1, 1.18, -11.3, -10.5, WHITE, False)
    for i, col in enumerate(((.8,.6,.1), (.6,.2,.1), (.9,.9,.85), (.3,.5,.2))):
        x = 35+i*2.3
        box(x, x+.8, 1.18, 1.5, -11.1, -10.7, (.7,.72,.75), False)     # pots and food
        box(x+.08, x+.72, 1.5, 1.52, -11.05, -10.75, col, False)
    box(37, 41, 1.8, 3, -13.86, -13.82, BOARD, False)                  # menu board
    for i in range(4):
        box(37.4, 40.6-i*.4, 2.7-i*.25, 2.74-i*.25, -13.82, -13.8, WHITE, False)
    for x in (34.3, 41.7):
        for z in (-8.5, -5.8, -3.1):                                   # tables
            box(x, x+2, .74, .8, z, z+.8, WOOD)
            box(x+.9, x+1.1, 0, .74, z+.3, z+.5, DARK, False)
            for bz in (z-.6, z+1.05):
                box(x, x+2, .42, .48, bz, bz+.35, TRIM)
                box(x+.9, x+1.1, 0, .42, bz+.1, bz+.25, DARK, False)

def toilets():
    box(-40, -25, -.02, 0, -14, 0, CEIL, False, FLOOR)
    for x0, name in ((-40,"BOYS"), (-32.5,"GIRLS")):
        wall_x(x0, x0+7.5, 0, 0, [(x0+3,x0+4.6,0,2.5)])
        wall_x(x0, x0+7.5, -14, 0, [(x0+a, x0+a+1, 2.2, 2.9) for a in (1,3.25,5.5)])
        sign(name, x0+3.8, 3.25, .16)
        for i in range(3):                                             # cubicles
            x = x0+i*2.5
            if i:
                box(x-.04, x+.04, 0, 2.1, -14, -11, (.55,.7,.75))
            box(x+.1, x+.65, 0, 2.1, -11.04, -10.96, (.55,.7,.75))
            box(x+1.85, x+2.4, 0, 2.1, -11.04, -10.96, (.55,.7,.75))
            box(x+.95, x+1.55, 0, .45, -13.5, -12.8, WHITE)            # commode
            box(x+.9, x+1.6, .45, 1, -13.85, -13.55, WHITE)
        for z in (-8, -6, -4):                                         # basins, mirrors
            box(x0+.15, x0+.7, .75, .92, z, z+.7, WHITE)
            box(x0+.13, x0+.16, 1.2, 2.1, z, z+.7, (.6,.8,.9), False)
            box(x0+.16, x0+.3, .95, 1.1, z+.3, z+.4, DARK, False)
        if name == "BOYS":
            for z in (-8, -6.5, -5):                                   # urinals
                box(x0+7, x0+7.36, .5, 1.3, z, z+.5, WHITE)
    for x in (-40, -32.5, -25):
        box(x-.12, x+.12, 0, 3.4, -14, 0, WALL)
    box(-40.3, -24.7, 3.4, 3.6, -14.3, .5, CEIL, False, TRIM)

# girls' bathroom door (press E)
GIRLS_DOOR = (-29.5, -27.9)   # doorway x range in the z = 0 wall, hinge on the left
girls_door_open = False
girls_door_swing = 0.0        # 0 closed, 1 open

def build_girls_door():
    """Door leaf with its hinge at the origin (drawn rotated)."""
    V.clear()
    w = GIRLS_DOOR[1] - GIRLS_DOOR[0]
    box(0, w, .02, 2.48, -.04, .04, TRIM, False)
    for z in (-.09, .04):                                              # handles
        box(w-.22, w-.14, 1.0, 1.15, z, z+.05, DARK, False)
    return list(V)

def hits_girls_door(x, z, foot, opened):
    a, b = GIRLS_DOOR
    x0, x1, z0, z1 = (a-.04, a+.04, a-b, 0) if opened else (a, b, -.04, .04)
    return foot < 2.05 and math.hypot(x-min(max(x,x0),x1), z-min(max(z,z0),z1)) < RADIUS

def toggle_girls_door(x, z, foot):
    """Open or close, if the player is near and not where the door will end up."""
    global girls_door_open
    near = foot < 1 and math.hypot(x - sum(GIRLS_DOOR)/2, z) < 2.5
    if near and not hits_girls_door(x, z, foot, not girls_door_open):
        girls_door_open = not girls_door_open

def update_girls_door(dt):
    global girls_door_swing
    step = dt*2.5 if girls_door_open else -dt*2.5
    girls_door_swing = max(0.0, min(1.0, girls_door_swing + step))

def build_college():
    V.clear(); WALLS.clear(); FLATS.clear(); RAMPS.clear()
    for f in range(FLOORS):
        y = f*FH
        box(-24, 24, y-.2, y, -14, 0, CEIL, False, FLOOR)
        box(24, 32, y-.2, y, -4, 0, CEIL, False, FLOOR)
        FLATS.extend([(-24, 24, -14, 0, y), (24, 32, -4, 0, y)])
        for x0 in (-24, -8, 8):
            if f == 0 and x0 == -24:
                office()
            else:
                classroom(x0, y)
        for x in (-24, -8, 8):                                  # room dividers
            box(x-.12, x+.12, y, y+FH-.2, -14, -4, WALL)
        box(23.88, 24.12, y, y+FH, -14, -4, WALL)
        box(-24.2, -24, y, y+FH, -4, 0, WALL)
        box(32, 32.25, y, y+FH, -14, 0, WALL)
        box(24, 32, y, y+FH, -14.2, -14, WALL)
        for x in range(-20, 29, 8):                             # pillars
            box(x-.2, x+.2, y, y+FH-.2, -.2, .2, WHITE)
        box(-24, 32, y-.25, y+.05, .05, .3, TRIM, False)
        if f:
            box(-24, 32, y, y+1.1, -.1, .1, WALL)               # parapet
            box(-24, 32, y+1.1, y+1.18, -.15, .15, TRIM, False)
        if f < FLOORS-1:
            stairs(y)
    box(28.3, 32, 0, FH/2-.2, -4.15, -4, WALL)                  # close space under stairs
    canteen()
    toilets()
    top = (FLOORS-1)*FH
    box(24, 27.9, top, top+1.1, -4.15, -4, TRIM)                # top floor guard rail
    roof = FLOORS*FH
    box(-24.3, 32.3, roof-.2, roof+.1, -14.3, .4, CEIL, False, TRIM)
    box(-24.3, 32.3, roof+.1, roof+.8, .1, .4, WALL, False)
    return V

def build_ground():
    V.clear()
    # wide grass plains
    box(-90, 100, -.5, -.03, -70, 220, (.33, .52, .24), False)
    # campus forecourt and short approach
    box(-41, 45, -.03, -.015, 0, 5, (.6, .58, .54), False)
    box(-3.2, 3.2, -.03, -.01, 0, 46, (.55, .53, .5), False)

    asphalt = (.28, .28, .30)
    stripe = (.92, .90, .82)
    rock = (.42, .40, .38)
    dirt = (.48, .40, .30)
    snow = (.88, .90, .92)

    # long straight road north from the gate
    box(-3.4, 3.4, -.025, -.005, 40, 95, asphalt, False)
    for z in range(44, 94, 8):
        box(-.2, .2, -.005, .005, z, z + 3.5, stripe, False)

    # more trees along the flat approach (keep them on level ground)
    extra_trees = [(-8, 55), (9, 62), (-12, 72), (11, 80), (-6, 88),
                   (4, 92), (-10, 85), (12, 78), (-14, 68), (8, 50)]
    TREES.extend(t for t in extra_trees if not 40 < t[1] < 66)   # keep the runway clear

    brick, iron = (.72, .34, .24), (.12, .13, .16)
    import hills
    WALLS.extend(hills.HOUSE_WALLS)
    import sea
    WALLS.extend(sea.WALLS)
    for x in (-208, -214, -205, -211, -207):
        z = {-208: 66, -214: 92, -205: 108, -211: 25, -207: -5}[x]
        WALLS.append((x, x+.5, 0, 4, z, z+.5))
    WALLS.extend((x - .4, x + .4, 0, 4, z - .4, z + .4) for x, z in TREES)
    for a, b, c, d in ((-42, -4.6, 39.8, 40.2), (4.6, 46, 39.8, 40.2), (-42, -41.6, -22, 40),
                       (45.6, 46, -22, 40), (-42, 46, -22, -21.6)):   # compound wall
        box(a, b, 0, 2.2, c, d, brick)
        box(a - .05, b + .05, 2.2, 2.35, c - .05, d + .05, WHITE, False)
    for x in (-4.6, 4.6):                                       # gate pillars
        box(x - .6, x + .6, 0, 4.6, 39.4, 40.6, brick)
        box(x - .75, x + .75, 4.6, 4.85, 39.25, 40.75, WHITE, False)
    box(-5.2, 5.2, 4.85, 6.1, 39.8, 40.2, TRIM, False)          # name arch
    for i, ch in enumerate("COLLEGE"):
        for r, bits in enumerate(FONT[ch]):
            for k, bit in enumerate(bits):
                if bit == "1":
                    x, y = -3.9 + i * 1.15 + k * .27, 5.85 - r * .17
                    box(x, x + .27, y - .17, y, 40.2, 40.26, WHITE, False)
    return list(V)

FONT = {"C":("111","100","100","100","111"), "O":("111","101","101","101","111"),
        "L":("100","100","100","100","111"), "E":("111","100","111","100","111"),
        "G":("111","100","101","101","111"), "F":("111","100","110","100","100"),
        "I":("111","010","010","010","111"), "A":("010","101","111","101","101"),
        "N":("101","111","111","111","101"), "T":("111","010","010","010","010"),
        "B":("110","101","110","101","110"), "Y":("101","101","010","010","010"),
        "S":("111","100","111","001","111"), "R":("110","101","110","101","101")}
TREES = [(-13,15), (15,15), (-29,27), (31,27), (-36,20), (40,21)]
parked_car = None   # (x, z) while nobody is driving
gate_open = 0.0   # 0 closed, 1 open

def build_gate_leaf(x0, x1):
    """One sliding half of the gate (drawn with a moving offset)."""
    V.clear()
    for y in (.25, 1.2, 2.7):
        box(x0, x1, y, y+.12, 40.25, 40.33, (.12,.13,.16), False)
    for i in range(17):
        x = x0 + (x1-x0-.07)*i/16
        box(x, x+.07, .08, 2.9, 40.26, 40.32, (.12,.13,.16), False)
        box(x-.02, x+.09, 2.9, 3.02, 40.24, 40.34, (.85,.65,.2), False)
    return list(V)

import hills

def floor_height(x, z, foot):
    """Highest surface reachable from the current foot height (ground = 0)."""
    best = hills.height(x, z) if hills.height(x, z) <= foot + .45 else 0.0
    hs = [y for a, b, c, d, y in FLATS if a <= x <= b and c <= z <= d]
    hs += [ya + (yb-ya)*(z-c)/(d-c) for a, b, c, d, ya, yb in RAMPS
           if a <= x <= b and c <= z <= d]
    import sea
    if sea.floor(x, z) is not None:
        hs.append(sea.floor(x, z))
    import tower, ice
    hs += tower.surfaces(x, z)
    import airport
    hs += airport.surfaces(x, z)
    if ice.height(x, z) is not None:
        hs.append(ice.height(x, z))
    return max([best] + [h for h in hs if h <= foot + .45])

_grid, _count = {}, 0

def walls_near(x, z):
    global _count
    if _count != len(WALLS):
        _grid.clear()
        for w in WALLS:
            for i in range(int((w[0]-RADIUS)//4), int((w[1]+RADIUS)//4)+1):
                for j in range(int((w[4]-RADIUS)//4), int((w[5]+RADIUS)//4)+1):
                    _grid.setdefault((i, j), []).append(w)
        _count = len(WALLS)
    return _grid.get((int(x//4), int(z//4)), ())

def blocked(x, z, foot):
    if hits_girls_door(x, z, foot, girls_door_open):
        return True
    import airport
    if airport.blocked(x, z, foot, RADIUS):
        return True
    import ice
    if ice.blocked(x, z, foot, RADIUS):
        return True
    import tower
    if tower.blocked(x, z, foot, RADIUS):
        return True
    import forest
    if x > 68 and foot < 1 and forest.blocked(x, z, RADIUS):
        return True
    import sea
    if sea.blocked(x, z, foot, RADIUS):
        return True
    if parked_car and foot < 1 and math.hypot(x-parked_car[0], z-parked_car[1]) < 1.4:
        return True
    if hills.height(x, z) > foot + .45:
        return True
    if gate_open < .9 and abs(x) < 4 and abs(z-40.2) < .2+RADIUS:
        return True
    for x0, x1, y0, y1, z0, z1 in walls_near(x, z):
        if y1 > foot+.45 and y0 < foot+1.7:
            dx, dz = x - min(max(x,x0),x1), z - min(max(z,z0),z1)
            if dx*dx + dz*dz < RADIUS*RADIUS:
                return True
    return False

def move(x, z, foot, dx, dz):
    """Move in small steps, sliding along walls. Returns new x, z, foot."""
    n = int(max(abs(dx), abs(dz)) / .08) + 1
    for _ in range(n):
        if not blocked(x+dx/n, z, foot):
            x += dx/n
        foot = floor_height(x, z, foot)
        if not blocked(x, z+dz/n, foot):
            z += dz/n
        foot = floor_height(x, z, foot)
    return x, z, foot
