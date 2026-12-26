"""Skyport beside the Great Tower: terminal, control tower, hangars, airliners and runway."""
import math
from aircraft import AircraftMesh

WHITE, GREY, DARK, TARMAC = (.95,.96,.97), (.55,.58,.62), (.1,.11,.13), (.2,.21,.24)
BLUE, NAVY, GLASS, YELLOW = (.1,.4,.75), (.06,.12,.3), (.3,.62,.82), (.98,.78,.1)
RED, GREEN, CONCRETE, FLOOR = (.85,.1,.08), (.15,.55,.2), (.68,.68,.66), (.66,.63,.58)
WALLS = []
AREA = (240, 600, 115, 325)                       # cleared of trees and deer
# what the aircraft can crash into: (x0, x1, height, z0, z1)
SOLIDS = [(329,451,15,149,183), (474,486,46,164,176), (524,556,13,199,233), (559,591,13,199,233),
          (345,375,9,193,232), (415,445,9,193,232)]
RADAR = (480.0, 44.0, 170.0)

def inside(x, z):
    return AREA[0] < x < AREA[1] and AREA[2] < z < AREA[3]

def box(m, x0, x1, y0, y1, z0, z1, col, solid=False):
    m.box(x0, x1, y0, y1, z0, z1, col)
    if solid:
        WALLS.append((x0, x1, y0, y1, z0, z1))

def prism(m, x, z, y0, y1, r0, r1, col, n=16):
    for k in range(n):
        a, b = k*math.tau/n, (k+1)*math.tau/n
        p = lambda t, r, y: (x+r*math.cos(t), y, z+r*math.sin(t))
        m.quad(p(a,r0,y0), p(b,r0,y0), p(b,r1,y1), p(a,r1,y1), col)
        m.tri((x,y1,z), p(a,r1,y1), p(b,r1,y1), col)

def paving(m):
    def flat(x0, x1, z0, z1, col, top=.03):
        m.box(x0, x1, -.03, top, z0, z1, col)
    def mark(x0, x1, z0, z1, col=WHITE):
        flat(x0, x1, z0, z1, col, .07)
    flat(270, 592, 269, 301, TARMAC)                                    # runway
    for x in range(300, 560, 18):
        mark(x, x+9, 284.6, 285.4)
    for z in (270.2, 299.2):
        mark(271, 591, z, z+.6)
    for x in (274, 576):                                                # threshold bars
        for k in range(8):
            mark(x, x+13, 272.5+k*3.3, 274.2+k*3.3)
    flat(300, 592, 240, 252, TARMAC)                                    # taxiway
    for x in (305, 562):
        flat(x, x+14, 252, 269, TARMAC)
        mark(x+6.8, x+7.2, 246, 285, YELLOW)
    mark(312, 569, 245.8, 246.2, YELLOW)
    flat(300, 500, 183, 240, CONCRETE)                                  # apron
    for x in (360, 430):
        mark(x-.2, x+.2, 196, 246, YELLOW)
    for x in (540, 575):
        flat(x-15, x+15, 200, 240, CONCRETE)
    flat(501, 509, 80, 148, TARMAC)                                     # road in from the tower
    flat(325, 501, 140, 148, TARMAC)
    flat(335, 445, 119, 140, (.3,.31,.34))                              # car park
    for x in range(339, 444, 6):
        mark(x, x+.2, 120, 128)
    for x in range(330, 498, 10):
        mark(x, x+4, 143.8, 144.2)
    for x in range(272, 592, 16):                                       # runway lights
        for z in (267.5, 302.5):
            box(m, x-.2, x+.2, 0, .6, z-.2, z+.2, DARK)
            box(m, x-.25, x+.25, .6, .9, z-.25, z+.25, (1,.95,.5))
    for z in range(271, 300, 4):
        box(m, 267, 267.5, 0, .5, z, z+.5, GREEN)
        box(m, 594, 594.5, 0, .5, z, z+.5, RED)

def terminal(m):
    box(m, 330, 450, -.03, .05, 150, 182, FLOOR)
    for z, doors in ((150, ((384,396),)), (182, ((352,360), (420,428)))):
        for x in range(330, 450, 4):                                    # glass curtain wall
            box(m, x-.15, x+.15, 0, 11, z-.15, z+.15, WHITE)
            if not any(a <= x < b for a, b in doors):
                WALLS.append((x, x+4, 0, 3, z-.15, z+.15))
                box(m, x, x+4, 0, .5, z-.1, z+.1, NAVY)
        for y in (3.6, 7.2, 10.8):
            box(m, 330, 450, y, y+.2, z-.1, z+.1, BLUE)
    for x in (330, 450):
        box(m, x-.25, x+.25, 0, 11, 150, 182, WHITE, True)
    for k in range(40):                                                 # wave roof
        a, b = 328+k*3.1, 328+(k+1)*3.1
        ya, yb = (12.4 + 1.8*math.sin((q-328)/124*math.tau*2.5) for q in (a, b))
        m.quad((a,ya,145), (b,yb,145), (b,yb,186), (a,ya,186), WHITE if k % 2 else (.86,.9,.95))
        for z in (145, 186):
            m.quad((a,ya-.7,z), (b,yb-.7,z), (b,yb,z), (a,ya,z), BLUE)
        for z in (150, 182):
            m.quad((a,11,z), (b,11,z), (b,yb,z), (a,ya,z), GLASS)
    for x in range(345, 450, 30):
        for z in (160, 172):
            prism(m, x, z, 0, 11.5, .45, .45, GREY, 10)
            WALLS.append((x-.45, x+.45, 0, 11, z-.45, z+.45))
    for x in (336, 346, 356, 366):                                      # check-in desks
        box(m, x, x+6, 0, 1.1, 170, 171.4, BLUE, True)
        box(m, x, x+6, 1.1, 1.2, 169.8, 171.6, WHITE)
        box(m, x+2.4, x+3.6, 1.2, 1.9, 170.9, 171, DARK)
    for x in (404, 418, 432):                                           # waiting seats
        for z in (157, 164, 171):
            box(m, x, x+9, .4, .55, z, z+.9, NAVY, True)
            box(m, x, x+9, .55, 1.2, z-.1, z+.1, NAVY)
            for k in range(4):
                box(m, x+.3+k*2.8, x+.5+k*2.8, 0, .4, z+.3, z+.6, GREY)
    box(m, 382, 398, 4.5, 8.5, 175.8, 176, DARK)                        # departures board
    for r in range(6):
        for k, (w, col) in enumerate(((3, YELLOW), (6, WHITE), (2.5, GREEN))):
            x = 382.8 + (0, 4, 11.5)[k]
            box(m, x, x+w, 7.8-r*.55, 8.05-r*.55, 175.72, 175.8, col)
    for x in (381.8, 398.2):
        box(m, x-.15, x+.15, 0, 8.5, 175.8, 176, GREY, True)
    for x in (333, 378, 400, 447):                                      # planters
        for z in (153, 179):
            box(m, x-.7, x+.7, 0, .8, z-.7, z+.7, WHITE, True)
            prism(m, x, z, .8, 2.6, 1.0, .1, GREEN, 8)
    rows = ("010 111 110 110 111 110 111", "101 010 101 101 101 101 010",
            "111 010 110 110 101 110 010", "101 010 110 100 101 110 010", "101 111 101 100 111 101 010")
    box(m, 371, 409, 13.8, 18.6, 147.2, 147.6, NAVY)                    # AIRPORT sign
    for r, row in enumerate(rows):
        for i, bit in enumerate(row):
            if bit == "1":
                x = 408 - i*1.33                                        # reads from the road
                box(m, x-1.2, x, 17.4-r*.7, 18.1-r*.7, 147, 147.2, WHITE)
    for x in (375, 405):
        box(m, x, x+.4, 11, 13.8, 147.2, 147.6, GREY)

def control_tower(m):
    x, z = 480, 170
    prism(m, x, z, 0, 3, 6, 5, GREY)
    prism(m, x, z, 3, 30, 3.2, 2.4, WHITE)
    WALLS.append((x-4.5, x+4.5, 0, 30, z-4.5, z+4.5))
    for y in (9, 17, 25):
        prism(m, x, z, y, y+1, 3.1, 3.05, BLUE)
    prism(m, x, z, 30, 31.5, 2.4, 6, WHITE)
    prism(m, x, z, 31.5, 36, 5.2, 6.4, GLASS)
    for k in range(16):
        a = k*math.tau/16
        u, w = math.cos(a), math.sin(a)
        m.quad((x+5.25*u,31.5,z+5.25*w), (x+5.35*u,31.5,z+5.35*w), (x+6.55*u,36,z+6.55*w), (x+6.45*u,36,z+6.45*w), DARK)
    prism(m, x, z, 36, 37, 7, 6.6, WHITE)
    prism(m, x, z, 37, 40, 4, 1, BLUE)
    box(m, x-.15, x+.15, 40, 44, z-.15, z+.15, GREY)

def hangar(m, x):
    for k in range(20):
        a, b = k*math.pi/20, (k+1)*math.pi/20
        pa, pb = ((x-15*math.cos(t), 12*math.sin(t)) for t in (a, b))
        m.quad((*pa,200), (*pb,200), (*pb,232), (*pa,232), GREY if k % 2 else (.68,.72,.77))
        m.tri((x,0,200), (*pa,200), (*pb,200), (.5,.55,.62))
        m.quad((pa[0],pa[1],232), (pb[0],pb[1],232), (pb[0],pb[1]+.6,232.2), (pa[0],pa[1]+.6,232.2), YELLOW)
    for side in (x-15, x+14.4):
        WALLS.append((side, side+.6, 0, 6, 200, 232))
    WALLS.append((x-15, x+15, 0, 8, 199.7, 200.3))

FLOOR_Y, PLANES = 3.0, ((360, 212), (430, 212))
SEATS = []                                  # (x, z) of every passenger seat

def fuselage(a, livery):
    """Hollow shell with the stripe painted on and a doorway cut in it."""
    body = [(17,4,.2,.2), (15,4,1.5,1.5), (12,4.1,2.1,2.1), (8,4.1,2.1,2.1), (6.4,4.1,2.1,2.1),
            (-9,4.1,2.1,2.1), (-17,5,.3,.3)]
    for p, q in zip(body, body[1:]):
        for k in range(40):
            def vert(sec, i):
                z, yc, rx, ry = sec
                c, s = math.cos(i*math.tau/40), math.sin(i*math.tau/40)
                return (rx*c, yc+ry*s, z), (c, s, 0)
            v = [vert(p,k), vert(p,k+1), vert(q,k+1), vert(q,k)]
            x, y = (v[0][0][0]+v[1][0][0])/2, (v[0][0][1]+v[1][0][1])/2
            if p[0] == 8 and x > 0 and 2.9 < y < 5.2:          # the door
                continue
            col = livery if 3.6 < y < 4.3 else WHITE
            for n in (0,1,2,0,2,3):
                a.v.extend((*v[n][0], *v[n][1], *col))

def cabin(m, cx, cz, livery):
    box(m, cx-1.78, cx+1.78, 2.9, 3, cz-10, cz+8.6, (.3,.32,.4))
    box(m, cx-.5, cx+.5, 3, 3.015, cz-10, cz+8, RED)                        # aisle carpet
    for z in (cz-10, cz+8.6):                                               # end bulkheads
        box(m, cx-1.6, cx+1.6, 3, 5.7, z-.08, z+.08, (.85,.87,.9))
        WALLS.append((cx-1.9, cx+1.9, 2.5, 6, z-.1, z+.1))
    box(m, cx-.45, cx+.45, 3, 5.1, cz-9.92, cz-9.9, NAVY)                  # flight deck door
    WALLS.append((cx+1.8, cx+2.0, 2.5, 6, cz-10, cz+8.6))
    for z0, z1 in ((cz-10, cz-8), (cz-6.4, cz+8.6)):
        WALLS.append((cx-2.0, cx-1.8, 2.5, 6, z0, z1))
    for r in range(10):
        z = cz - 4.8 + r*1.3
        for side in (-1, 1):
            box(m, *sorted((cx+side*.9, cx+side*1.35)), 5.4, 5.65, z-.65, z+.6, WHITE)   # bins
            box(m, *sorted((cx+side*1.93, cx+side*1.96)), 4.35, 4.85, z-.25, z+.25, GLASS)
            for off in (.88, 1.45):
                x = cx + side*off
                box(m, x-.25, x+.25, 3.4, 3.55, z-.3, z+.25, livery, True)
                box(m, x-.25, x+.25, 3.55, 4.25, z+.25, z+.38, livery, True)
                box(m, x-.14, x+.14, 4.25, 4.45, z+.24, z+.36, WHITE)
                box(m, x-.07, x+.07, 3, 3.4, z-.1, z+.1, DARK)
                SEATS.append((x, z))
    for k in range(12):                                                     # airstairs
        x, h = cx-8+k*.45, (k+1)*.25
        box(m, x, x+.45, h-.12, h, cz-8, cz-6.4, GREY if k % 2 else WHITE)
        for z in (cz-8.1, cz-6.4):
            box(m, x, x+.45, h+.95, h+1.05, z, z+.1, livery)
            box(m, x+.18, x+.26, h, h+.95, z, z+.1, GREY)
            WALLS.append((x, x+.45, 0, h+1.05, z, z+.1))
    box(m, cx-2.6, cx-1.75, 2.88, 3, cz-8, cz-6.4, WHITE)                  # top landing
    for z in (cz-8.1, cz-6.4):
        box(m, cx-2.6, cx-1.9, 3.95, 4.05, z, z+.1, livery)
        WALLS.append((cx-2.6, cx-1.85, 0, 4.05, z, z+.1))
    box(m, cx-3, cx-2.7, 0, 2.6, cz-7.4, cz-7, DARK)

def surfaces(x, z):
    """Stair, landing and cabin floor heights under a point."""
    for cx, cz in PLANES:
        if cz-8 <= z <= cz-6.4 and cx-8 <= x <= cx-1.8:
            return [min(FLOOR_Y, FLOOR_Y*(x-(cx-8))/5.4)]
        if abs(x-cx) <= 1.8 and cz-10 <= z <= cz+8.6:
            return [FLOOR_Y]
    return []

def seat_near(x, z, foot):
    if abs(foot-FLOOR_Y) > .5:
        return None
    d, seat = min((math.hypot(x-a, z-b), (a, b)) for a, b in SEATS)
    return seat if d < 1.1 else None

def airliner(m, cx, cz, livery):
    a = AircraftMesh()                      # built nose towards +z, then turned to face the terminal
    fuselage(a, livery)
    a.loft([(15.6,4.7,.7,.4), (14.2,5.2,1.35,.65), (13,5.1,1.4,.6)], DARK, 12)
    for s in (-1, 1):
        a.wing_panel(s*1.8, s*17, 3.2, 4.3, 3, -6, 7, 2, .18, GREY)
        a.wing_panel(s*17, s*17.6, 4.3, 6.2, -6, -7.6, 2, .9, .08, livery)
        a.wing_panel(s*.8, s*7, 4.8, 5.4, -12, -15.5, 3.6, 1.5, .1, WHITE)
        e = AircraftMesh()
        e.loft([(3.6,2,.9,.9), (3.4,2,1.15,1.15), (.6,2,1,1), (-.6,2,.6,.6)], livery, 14)
        e.loft([(3.62,2,.01,.01), (3.63,2,.85,.85)], DARK, 14)
        for i in range(0, len(e.v), 9):
            e.v[i] += s*6.5
        a.v += e.v
        for k in range(20):
            a.box(s*2.06-.06, s*2.06+.06, 4.55, 4.95, -8+k, -7.45+k, NAVY)
        a.box(s*2.6-.15, s*2.6+.15, .5, 3.3, -1.2, -.9, GREY)
        a.box(s*2.6-.4, s*2.6+.4, 0, 1.1, -1.6, -.5, DARK)
    a.box(-.12, .12, .4, 2.2, 11.9, 12.2, GREY)
    a.box(-.4, .4, 0, .8, 11.6, 12.5, DARK)
    fin = ((5.5,-10), (12,-15.5), (12,-17.5), (5.5,-16.5))
    for x in (-.15, .15):
        a.quad(*[(x, y, z) for y, z in fin], livery)
    for p, q in zip(fin, fin[1:]+fin[:1]):
        a.quad((-.15,*p), (.15,*p), (.15,*q), (-.15,*q), livery)
    for i in range(0, len(a.v), 9):
        x, y, z, nx, ny, nz = a.v[i:i+6]
        a.v[i:i+6] = (cx-x, y, cz-z, -nx, ny, -nz)
    m.v += a.v
    cabin(m, cx, cz, livery)
    for x, z in ((cx-2.6, cz+1), (cx+2.6, cz+1), (cx, cz-12)):
        WALLS.append((x-.5, x+.5, 0, 2, z-.6, z+.6))
    box(m, cx+2.2, cx+4.4, 3, 5.6, 182, cz-9, (.8,.83,.87))             # jet bridge
    box(m, cx+2.15, cx+4.45, 4.1, 5, 184, cz-10, GLASS)
    box(m, cx+3, cx+3.6, 0, 3, cz-11, cz-10.4, GREY, True)

def build():
    import car
    WALLS.clear()
    SEATS.clear()
    m = AircraftMesh()
    paving(m); terminal(m); control_tower(m)
    hangar(m, 540); hangar(m, 575)
    airliner(m, 360, 212, BLUE); airliner(m, 430, 212, RED)
    wheel = car.build_wheel()
    for k, col in enumerate(((.1,.3,.8), (.92,.92,.94), (.95,.7,.05), (.1,.55,.3), (.15,.15,.18))):
        x = 342 + k*24
        body = car.build_car()
        for i in range(0, len(body), 9):
            if tuple(body[i+6:i+9]) == car.PAINT:
                body[i+6:i+9] = col
        for wx, wz in car.WHEELS:
            part = list(wheel)
            part[0::9] = [v+wx for v in part[0::9]]
            part[1::9] = [v+.42 for v in part[1::9]]
            part[2::9] = [v+wz for v in part[2::9]]
            body += part
        body[0::9] = [v+x for v in body[0::9]]
        body[2::9] = [v+124 for v in body[2::9]]
        m.v += body
        WALLS.append((x-1, x+1, 0, 1.5, 121.7, 126.3))
    for x in range(330, 451, 30):                                       # street lamps
        box(m, x-.12, x+.12, 0, 6, 138.6, 138.85, DARK, True)
        box(m, x-.5, x+.5, 6, 6.3, 138.3, 139.3, (1,.95,.7))
    box(m, 296, 296.3, 0, 6, 260, 260.3, GREY, True)                    # windsock
    for k in range(5):
        r = .7 - k*.1
        box(m, 296.3+k*.8, 297.1+k*.8, 6-r, 6, 260.15-r/2, 260.15+r/2, RED if k % 2 == 0 else WHITE)
    return m.v

def build_radar():
    m = AircraftMesh()
    box(m, -.1, .1, 0, 1, -.1, .1, GREY)
    box(m, -2.4, 2.4, 1, 2, -.12, .12, RED)
    return m.v

def blocked(x, z, foot, radius):
    if not inside(x, z):
        return False
    return any(y1 > foot+.45 and y0 < foot+1.7 and
               math.hypot(x-min(max(x,a),b), z-min(max(z,c),d)) < radius
               for a, b, y0, y1, c, d in WALLS)
