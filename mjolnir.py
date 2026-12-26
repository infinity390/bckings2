"""Mjolnir: thrown hammer that finds its way back round obstacles.

The way home is the path it flew out on plus the path you walked since,
both known to be clear. It cuts corners whenever it can see further ahead."""
import math
from aircraft import AircraftMesh
import arena_building as campus
import forest, hills, tower, ice

SPEED, RANGE, STEP = 30.0, 45.0, .3

def solid(a, b):
    """Is moving from a to b blocked?"""
    x, y, z = b
    if y < max(0.0, hills.height(x, z)) + .12:
        return True
    if y < 9 and x > 70 and forest.blocked(x, z, .2):
        return True
    levels = tower.surfaces(x, z) + [h for x0, x1, z0, z1, h in campus.FLATS if x0 <= x <= x1 and z0 <= z <= z1]
    if any((a[1]-h)*(y-h) < 0 for h in levels):          # through a floor
        return True
    if y < (ice.height(x, z) or -9):
        return True
    return campus.blocked(x, z, y-1.0)

def clear(a, b):
    n = int(math.dist(a, b)/STEP) + 1
    prev = a
    for i in range(1, n+1):
        p = tuple(a[k] + (b[k]-a[k])*i/n for k in range(3))
        if solid(prev, p):
            return False
        prev = p
    return True

def build_hammer(held=False):
    m = AircraftMesh()
    steel, edge, leather, wrap = (.55,.58,.64), (.32,.34,.4), (.34,.18,.08), (.2,.1,.05)
    m.box(-.018, .018, -.13, .15, -.018, .018, leather)
    for k in range(5):
        m.box(-.021, .021, -.11+k*.04, -.092+k*.04, -.021, .021, wrap)
    m.box(-.026, .026, -.16, -.13, -.026, .026, steel)          # pommel
    m.box(-.065, .065, .15, .27, -.11, .11, steel)              # head
    for z in (-.125, .11):
        m.box(-.054, .054, .161, .259, z, z+.015, edge)         # striking faces
    m.box(-.067, .067, .2, .22, -.07, .07, (.6,.8,1.0))         # rune band
    if held:
        m.box(-.028, .036, -.085, .005, -.04, .03, (.72,.5,.37))
        m.box(.005, .075, -.2, -.075, -.3, -.02, (.12,.18,.3))
    return m.v

class Hammer:
    def __init__(self):
        self.reset()

    def reset(self):
        self.state, self.pos, self.path, self.spin = "held", (0.0, 0.0, 0.0), [], 0.0
        self.strike, self.strike_time = None, 0.0

    def throw(self, eye, fwd):
        if self.state != "held":
            return
        self.state, self.dir = "out", tuple(fwd)
        self.pos, self.out, self.trail = tuple(eye), [tuple(eye)], [tuple(eye)]
        self.flown, self.age, self.frame = 0.0, 0.0, 0

    def hit(self):
        self.strike, self.strike_time = self.pos, .25

    def recall(self):
        if self.state == "out":
            self.state = "back"
            self.path = self.out[::-1] + self.trail[1:]

    def update(self, dt, eye, deer):
        self.strike_time -= dt
        if self.state == "held":
            return
        eye = tuple(eye)
        self.spin += dt*22
        self.age += dt
        self.frame += 1
        if math.dist(eye, self.trail[-1]) > 6 or self.age > 20:     # lift ride or lost: snap back
            self.state = "held"
            return
        if math.dist(eye, self.trail[-1]) > .5:                     # remember where you walked
            self.trail.append(eye)
            if self.state == "back":
                self.path.append(eye)
        move = SPEED*dt
        while move > 0 and self.state != "held":
            step = min(STEP, move)
            move -= step
            if self.state == "out":
                p = tuple(self.pos[k] + self.dir[k]*step for k in range(3))
                self.flown += step
                if solid(self.pos, p) or self.flown > RANGE:
                    if self.flown <= RANGE:
                        self.hit()
                    self.recall()
                else:
                    self.pos = p
                    self.out.append(p)
            else:
                goal = self.path[0] if self.path else eye
                d = math.dist(self.pos, goal)
                if d <= step:
                    self.pos = goal
                    if self.path:
                        self.path.pop(0)
                else:
                    self.pos = tuple(self.pos[k] + (goal[k]-self.pos[k])*step/d for k in range(3))
                if not self.path and math.dist(self.pos, eye) < .9:
                    self.state = "held"
            for animal in deer:
                if animal.down <= 0 and math.dist(self.pos, (animal.x, 1.1, animal.z)) < 1.4:
                    animal.down = 4.0
                    self.hit()
        if self.state == "back" and self.path:                      # shortcuts
            if len(self.path) > 1 and clear(self.pos, self.path[1]):
                self.path.pop(0)
            if self.frame % 6 == 0 and math.dist(self.pos, eye) < 30 and clear(self.pos, eye):
                self.path = []
