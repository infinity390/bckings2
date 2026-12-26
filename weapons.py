"""Carryable blasters with improved models. Shoot anywhere on foot or from the plane."""
import math
from aircraft import AircraftMesh
from mjolnir import Hammer, build_hammer

GUNS = {1: ("PISTOL", 12, .22, False), 2: ("RIFLE", 30, .08, True),
        3: ("MJOLNIR", 1, .3, False)}  # name, ammo, delay, auto
WOOD, DARK, RED, WHITE, GOLD, STEEL, BLACK = (
    (.55, .37, .2), (.08, .09, .11), (.85, .08, .08),
    (.96, .96, .96), (.95, .7, .15), (.45, .48, .52), (.05, .05, .06),
)


MUZZLE = {1: .25, 2: .72, 3: 0}                  # distance from grip to muzzle
METAL, POLY, SKIN, SLEEVE = (.2,.21,.23), (.09,.09,.1), (.72,.5,.37), (.12,.18,.3)

def build_gun(kind):
    """Side-profile parts. Origin is the top of the grip; z forward, y up."""
    if kind == 3:
        return build_hammer(held=True)
    m = AircraftMesh()
    def part(half, col, *pts, x=0.0):                 # extrude a convex (z, y) outline
        for side in (x-half, x+half):
            for a, b in zip(pts[1:], pts[2:]):
                m.tri(*[(side, q[1], q[0]) for q in (pts[0], a, b)], col)
        for a, b in zip(pts, pts[1:]+pts[:1]):
            m.quad((x-half,a[1],a[0]), (x+half,a[1],a[0]), (x+half,b[1],b[0]), (x-half,b[1],b[0]), col)
    tube = lambda z0, z1, r, y, col: m.loft([(z0,y,.001,.001),(z0,y,r,r),(z1,y,r,r),(z1,y,.001,.001)], col, 12)
    grip = ((-.03,0), (.035,0), (.005,-.12), (-.065,-.11))
    part(.017, POLY, *grip)
    part(.004, METAL, (.035,-.045), (.085,-.045), (.085,-.053), (.035,-.053))   # trigger guard
    part(.004, METAL, (.082,0), (.09,0), (.085,-.053), (.078,-.053))
    part(.003, POLY, (.052,0), (.06,0), (.05,-.035), (.045,-.033))              # trigger
    if kind == 1:
        part(.019, POLY, (-.05,0), (.19,0), (.19,.022), (-.05,.022))
        part(.021, METAL, (-.06,.022), (.235,.022), (.232,.066), (-.05,.066))   # slide
        for k in range(5):
            part(.022, POLY, *[(z+k*.011, y) for z, y in ((-.045,.028), (-.04,.028), (-.03,.06), (-.035,.06))])
        tube(.23, .25, .011, .046, POLY)
        for z in (-.045, .215):
            part(.005, POLY, (z,.066), (z+.012,.066), (z+.01,.082), (z,.082))
    else:
        part(.025, METAL, (-.09,0), (.22,0), (.22,.065), (-.08,.065))           # receiver
        part(.02, POLY, (-.09,.06), (-.09,.005), (-.3,-.045), (-.3,.055))       # stock
        part(.022, POLY, (-.3,.06), (-.3,-.09), (-.33,-.09), (-.33,.06))
        part(.016, POLY, (.1,0), (.165,0), (.185,-.09), (.125,-.095))           # curved magazine
        part(.016, POLY, (.125,-.095), (.185,-.09), (.225,-.165), (.17,-.18))
        part(.028, POLY, (.22,.005), (.46,.012), (.46,.06), (.22,.065))         # handguard
        for k in range(6):
            part(.029, METAL, *[(z+k*.035, y) for z, y in ((.235,.02), (.25,.02), (.25,.048), (.235,.048))])
        tube(.45, .68, .011, .038, METAL)
        tube(.66, .72, .017, .038, POLY)
        tube(.0, .14, .022, .105, POLY)                                         # optic
        part(.008, METAL, (.03,.065), (.11,.065), (.11,.088), (.03,.088))
        part(.004, METAL, (.43,.06), (.445,.06), (.44,.11), (.432,.11))
    part(.028, SKIN, (-.055,-.01), (.038,-.015), (.012,-.1), (-.06,-.095), x=.004)   # hand
    part(.034, SLEEVE, (-.05,-.03), (-.035,-.11), (-.33,-.27), (-.37,-.15), x=.03)
    if kind == 2:
        part(.033, SKIN, (.29,.022), (.37,.022), (.36,-.02), (.29,-.02), x=-.008)
        part(.03, SLEEVE, (.3,-.012), (.35,-.02), (.02,-.26), (-.06,-.19), x=-.09)
    return m.v

def build_flash():
    m = AircraftMesh()
    for k in range(10):
        a, r = k*math.tau/10, .07 if k % 2 else .035
        m.tri((-.015,0,0), (.015,0,0), (r*math.cos(a), r*math.sin(a), .03), (1.0,.8,.25))
        m.tri((0,0,0), (r*math.cos(a), r*math.sin(a), .02), (0,0,.14), (1.0,.95,.6))
    return m.v


def build_dot():
    """Unit beam along +z, used for the crosshair and tracers."""
    m = AircraftMesh()
    m.box(-.5, .5, -.5, .5, 0, 1, (1.0, .85, .2))
    return m.v


class Weapons:
    def __init__(self):
        self.kind, self.cool, self.flash, self.score = 1, 0.0, 0.0, 0
        self.ammo = {k: g[1] for k, g in GUNS.items()}
        self.hammer = Hammer()
        self.tracer, self.kick, self.reloading, self.aim = None, 0.0, 0.0, 0.0

    def update(self, dt):
        self.cool -= dt
        self.flash -= dt
        self.reloading = max(0.0, self.reloading - dt)
        self.kick *= max(0.0, 1 - dt*14)

    def reload(self):
        if self.kind == 3:
            return self.hammer.recall()
        self.ammo[self.kind] = GUNS[self.kind][1]
        self.cool = self.reloading = 1.0

    def shoot(self, eye, fwd, flying=False):
        if self.cool > 0:
            return
        if self.kind == 3 and not flying:
            return self.hammer.throw(eye, fwd)
        if not flying:
            if self.ammo[self.kind] <= 0:
                return self.reload()
            self.ammo[self.kind] -= 1
        self.cool = .12 if flying else GUNS[self.kind][2]
        self.flash, self.kick = .05, 1.0
        self.tracer = (tuple(eye), tuple(fwd), 250.0)
