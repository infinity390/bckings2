"""Game state: economy, orders, movement, combat and building. Rendering lives in main.py."""
from dataclasses import dataclass, field
import math

from camp import CAMP_OBSTACLE_RADIUS, ensure_dry_camp_origin
from guard_tower import GUARD_TOWER_COST, GuardTower
from navigation import ImprovedNavEngine
from rts_math import intersect_ray_sphere, intersect_ray_terrain, ray_from_screen
from terrain import build_terrain_parts, is_water_cell, terrain_height

CAMP_ORIGIN = ensure_dry_camp_origin((9.5, 0.0, -8.5))
POPULATION_CAP = 14
CAMP_MAX_HP = 600.0
STATS = {  # role: (hp, damage, attack seconds, speed)
    "warrior": (110.0, 16.0, 0.80, 3.4),
    "worker": (60.0, 0.0, 1.00, 3.2),
    "raider": (70.0, 9.0, 1.10, 2.4),
}


def ground_y(x, z):
    return max(0.0, terrain_height(x, z))


def flat_dist(a, b):
    return math.hypot(a[0] - b[0], a[-1] - b[-1])


@dataclass(eq=False)
class TreeNode:
    name: str
    origin: tuple
    radius: float = 1.15
    max_wood: int = 72
    wood_remaining: int = 72
    breaking: bool = False
    destroyed: bool = False
    timer: float = 0.0
    fall_yaw: float = 0.0
    BREAK_TIME = 1.1
    REGROW_TIME = 40.0

    @property
    def center(self):
        return (self.origin[0], self.origin[1] + 1.6, self.origin[2])

    @property
    def visible(self):
        return not self.destroyed

    @property
    def choppable(self):
        return not (self.breaking or self.destroyed) and self.wood_remaining > 0


@dataclass(eq=False)
class BarracksSite:
    origin: tuple
    radius: float = 2.55
    max_hp: float = 320.0
    hp: float = 320.0
    state: str = "built"  # "under_construction", "built", "destroyed"
    team: str = "player"

    @property
    def center(self):
        return (self.origin[0], self.origin[1] + 1.15, self.origin[2])

    @property
    def visible(self):
        return self.state != "destroyed"

    @property
    def burning(self):
        return self.state == "built" and 0.0 < self.hp <= self.max_hp * 0.5


@dataclass(eq=False)
class CampUnit:
    name: str
    pos: list
    role: str = "warrior"  # "warrior", "worker" or "raider"
    team: str = "player"
    yaw: float = 0.0
    radius: float = 0.9
    walk_phase: float = 0.0
    task: str = "idle"  # "idle", "move", "chop", "build", "attack"
    target: object = None  # tree, barracks, enemy unit or "camp"
    goal: tuple = None
    path: list = field(default_factory=list)
    repath: float = 0.0
    action: float = 0.0  # seconds into the current swing
    acting: bool = False
    hit_done: bool = False
    moving: bool = False
    dead_time: float = 0.0

    def __post_init__(self):
        self.max_hp, self.damage, self.period, self.speed = STATS[self.role]
        self.hp = self.max_hp

    @property
    def alive(self):
        return self.hp > 0.0

    @property
    def center(self):
        return (self.pos[0], self.pos[1] + 0.05, self.pos[2])

    @property
    def progress(self):
        return self.action / self.period if self.acting else 0.0

    def order(self, task, goal=None, target=None):
        self.task, self.goal, self.target = task, goal, target
        self.path, self.repath = [], 0.0
        self.acting, self.action, self.hit_done = False, 0.0, False


class CampController:
    BARRACKS_COST = 80
    TOWER_COST = GUARD_TOWER_COST
    WORKER_COST = 40
    WARRIOR_COST = 50
    barracks_radius = 2.55

    def __init__(self):
        self.nav = ImprovedNavEngine(cell_size=1.0, bounds=(-19.5, 19.5, -19.5, 19.5))
        self.water_cells = build_terrain_parts()[1]
        self.cursor_pos = (512.0, 512.0)
        self.reset()

    def reset(self):
        self.wood = 120
        self.state = "playing"  # "playing", "won", "lost"
        self.camp_hp = CAMP_MAX_HP
        self.wave, self.wave_timer = 0, 60.0
        self.enemies, self.towers, self.arrows = [], [], []
        self.name_counts = {}
        self.trees = [
            TreeNode(f"Oak Tree {i + 1}", (x, ground_y(x, z), z), fall_yaw=i * 67.0)
            for i, (x, z) in enumerate(((0.0, 0.0), (-9.5, 4.5), (10.5, 5.2), (-3.0, 10.0), (-13.0, -10.0)))
        ]
        self.barracks_list = [BarracksSite((5.2, ground_y(5.2, -3.5), -3.5))]
        self.units = []
        self.hover_mode = None
        self.selected_indices = set()
        self.selected_barracks_indices = set()
        self.selected_tower_indices = set()
        self.selected_tree_indices = set()
        self.selected_camp = False
        self.rebuild_obstacles()
        for role, x, z in (("warrior", 3.4, 0.5), ("warrior", 2.0, 2.2), ("worker", 2.0, -2.5), ("worker", -0.4, -3.0)):
            self._spawn(role, x, z)

    # scene_helpers uses this name; keeping ONE set fixes orders ignoring the selection.
    @property
    def selected_unit_indices(self):
        return self.selected_indices

    @selected_unit_indices.setter
    def selected_unit_indices(self, value):
        self.selected_indices = set(value)

    # ---------- queries ----------
    @property
    def selected_units(self):
        return [self.units[i] for i in sorted(self.selected_indices) if i < len(self.units)]

    @property
    def selected_worker_count(self):
        return sum(u.role == "worker" for u in self.selected_units)

    @property
    def selected_barracks_count(self):
        return sum(self.barracks_list[i].state == "built" for i in self.selected_barracks_indices)

    @property
    def worker_count(self):
        return sum(u.role == "worker" and u.alive for u in self.units)

    @property
    def warrior_count(self):
        return sum(u.role == "warrior" and u.alive for u in self.units)

    @property
    def has_selection(self):
        return bool(
            self.selected_indices or self.selected_barracks_indices or self.selected_tower_indices
            or self.selected_tree_indices or self.selected_camp
        )

    # ---------- world ----------
    def rebuild_obstacles(self):
        obstacles = [(CAMP_ORIGIN[0], CAMP_ORIGIN[2], CAMP_OBSTACLE_RADIUS + 0.2)]
        obstacles += [(b.origin[0], b.origin[2], b.radius + 0.1) for b in self.barracks_list if b.visible]
        obstacles += [(t.origin[0], t.origin[2], t.radius) for t in self.towers]
        obstacles += [(t.origin[0], t.origin[2], 0.9) for t in self.trees if t.visible]
        # Water cells are (x0, x1, z0, z1, cx, cz): pass the centres.
        self.nav.rebuild_obstacles(obstacles, water_cells=[(c[4], c[5]) for c in self.water_cells])

    def _spawn(self, role, x, z, team="player"):
        x, z = self.nav.nearest_walkable_world(x, z, reserved=[(u.pos[0], u.pos[2]) for u in self.units])
        self.name_counts[role] = self.name_counts.get(role, 0) + 1
        unit = CampUnit(f"{role.title()} {self.name_counts[role]}", [x, ground_y(x, z) + 1.0, z], role, team)
        (self.enemies if team == "enemy" else self.units).append(unit)
        return unit

    def train_unit(self, role):
        cost = self.WORKER_COST if role == "worker" else self.WARRIOR_COST
        if len(self.units) >= POPULATION_CAP:
            print("Population limit reached.")
            return False
        if self.wood < cost:
            print(f"Need {cost} wood.")
            return False
        if role == "warrior":
            sites = [self.barracks_list[i] for i in sorted(self.selected_barracks_indices)
                     if self.barracks_list[i].state == "built"]
            if not sites:
                print("Select a finished barracks first.")
                return False
            x, z = sites[0].origin[0], sites[0].origin[2] + 3.6
        else:
            x, z = CAMP_ORIGIN[0] - 3.8, CAMP_ORIGIN[2] + 2.0
        self.wood -= cost
        self._spawn(role, x, z)
        return True

    def can_place(self, x, z, radius):
        if abs(x) > 18.0 or abs(z) > 18.0 or is_water_cell(x, z, rx=4.5, rz=3.7):
            return False
        if math.hypot(x - CAMP_ORIGIN[0], z - CAMP_ORIGIN[2]) < CAMP_OBSTACLE_RADIUS + radius + 0.4:
            return False
        others = [(b.origin, b.radius) for b in self.barracks_list if b.visible]
        others += [(t.origin, t.radius) for t in self.towers]
        others += [(t.origin, t.radius) for t in self.trees if t.visible]
        return all(flat_dist((x, z), o) >= radius + r + 0.3 for o, r in others)

    def place_structure(self, kind, x, z):
        cost = self.BARRACKS_COST if kind == "barracks" else self.TOWER_COST
        radius = self.barracks_radius if kind == "barracks" else 1.25
        builders = [u for u in self.selected_units if u.role == "worker"]
        if not builders or self.wood < cost or not self.can_place(x, z, radius):
            return False
        self.wood -= cost
        origin = (x, ground_y(x, z), z)
        if kind == "barracks":
            site = BarracksSite(origin, hp=20.0, state="under_construction")
            self.barracks_list.append(site)
        else:
            self.towers.append(GuardTower(origin))
        self.rebuild_obstacles()
        if kind == "barracks":
            self._order_group(builders, "build", (x, z), site, 3.4)
        return True

    # ---------- orders ----------
    def _order_group(self, units, task, anchor, target=None, orbit=None):
        reserved = []
        for i, u in enumerate(units):
            angle = 2.0 * math.pi * i / max(1, len(units))
            if orbit is not None:
                # Start on the side the unit is already on, so groups don't circle the target.
                angle = math.atan2(u.pos[2] - anchor[1], u.pos[0] - anchor[0])
            r = orbit if orbit is not None else (0.0 if len(units) == 1 else 1.3)
            goal = self.nav.nearest_walkable_world(
                anchor[0] + math.cos(angle) * r, anchor[1] + math.sin(angle) * r,
                reserved=reserved, min_sep=1.1)
            reserved.append(goal)
            u.order(task, goal, target)

    def dispatch_workers_to_build(self):
        workers = [u for u in self.selected_units if u.role == "worker"]
        sites = [b for b in self.barracks_list
                 if b.visible and (b.state == "under_construction" or b.hp < b.max_hp)]
        if not workers or not sites:
            print("Select workers; there must be an unfinished or damaged barracks.")
            return False
        self._order_group(workers, "build", (sites[-1].origin[0], sites[-1].origin[2]), sites[-1], 3.4)
        return True

    def _nearest_tree(self, pos):
        trees = [t for t in self.trees if t.choppable]
        return min(trees, key=lambda t: flat_dist(pos, t.origin), default=None)

    def dispatch_workers_to_chop(self, tree=None):
        workers = [u for u in self.selected_units if u.role == "worker"]
        if not workers:
            return False
        tree = tree or self._nearest_tree(workers[0].pos)
        if tree is None:
            return False
        self._order_group(workers, "chop", (tree.origin[0], tree.origin[2]), tree, 2.2)
        return True

    def stop_selected(self):
        for u in self.selected_units:
            u.order("idle")

    def _pick(self, ray, items, radius):
        hits = [(intersect_ray_sphere(ray[0], ray[1], it.center, radius), it) for it in items]
        hits = [h for h in hits if h[0] is not None]
        return min(hits, key=lambda h: h[0])[1] if hits else None

    def command_right_click(self, cam_pos, yaw, pitch, win_size, xpos, ypos):
        units = self.selected_units
        if not units:
            return None
        ray = ray_from_screen(cam_pos, yaw, pitch, win_size, xpos, ypos)
        workers = [u for u in units if u.role == "worker"]
        fighters = [u for u in units if u.role == "warrior"]

        enemy = self._pick(ray, [e for e in self.enemies if e.alive], 1.1)
        if enemy and fighters:
            for u in fighters:
                u.order("attack", target=enemy)
            return "attack"
        site = self._pick(ray, [b for b in self.barracks_list if b.visible], 2.4)
        if site and workers and site.hp < site.max_hp:
            self._order_group(workers, "build", (site.origin[0], site.origin[2]), site, 3.4)
            return "build"
        tree = self._pick(ray, [t for t in self.trees if t.choppable], 1.7)
        if tree and workers:
            self._order_group(workers, "chop", (tree.origin[0], tree.origin[2]), tree, 2.2)
            return "chop"
        hit = intersect_ray_terrain(*ray)
        if hit is None:
            return None
        self._order_group(units, "move", hit)
        return "move"

    def update_hover(self, disabled, cam_pos, yaw, pitch, win_size):
        self.hover_mode = None
        if disabled or not self.selected_indices:
            return
        ray = ray_from_screen(cam_pos, yaw, pitch, win_size, *self.cursor_pos)
        roles = {u.role for u in self.selected_units}
        site = self._pick(ray, [b for b in self.barracks_list if b.visible], 2.4)
        if "warrior" in roles and self._pick(ray, [e for e in self.enemies if e.alive], 1.1):
            self.hover_mode = "attack"
        elif "worker" in roles and site and site.hp < site.max_hp:
            self.hover_mode = "build"
        elif "worker" in roles and self._pick(ray, [t for t in self.trees if t.choppable], 1.7):
            self.hover_mode = "chop"

    def inspect_lines(self, cam_pos, yaw, pitch, win_size):
        ray = ray_from_screen(cam_pos, yaw, pitch, win_size, *self.cursor_pos)
        u = self._pick(ray, [u for u in self.units + self.enemies if u.alive], 0.9)
        if u:
            return [u.name, f"hp: {math.ceil(u.hp)}/{int(u.max_hp)}", f"task: {u.task}"]
        b = self._pick(ray, [b for b in self.barracks_list if b.visible], 2.2)
        if b:
            return ["barracks", f"hp: {int(b.hp)}/{int(b.max_hp)}", b.state.replace("_", " ")]
        t = self._pick(ray, [t for t in self.trees if t.visible], 1.5)
        if t:
            return [t.name, f"wood: {t.wood_remaining}/{t.max_wood}", "rmb: chop"]
        return None

    # ---------- simulation ----------
    def move_toward(self, u, goal, dt):
        """Follow an A* path to goal. Returns True once there (or as close as possible)."""
        if flat_dist(u.pos, goal) < 0.25:
            return True
        u.repath -= dt
        if u.repath <= 0.0 or not u.path:
            u.path = self.nav.find_path((u.pos[0], u.pos[2]), goal)
            u.repath = 0.8
        while u.path and flat_dist(u.pos, u.path[0]) < 0.2:
            u.path.pop(0)
        if not u.path:
            return True
        wx, wz = u.path[0]
        dx, dz = wx - u.pos[0], wz - u.pos[2]
        dist = math.hypot(dx, dz)
        step = min(dist, u.speed * dt)
        u.pos[0] += dx / dist * step
        u.pos[2] += dz / dist * step
        u.yaw = math.degrees(math.atan2(dx, dz))
        u.walk_phase += dt * 8.0
        u.moving = True
        return False

    def swing(self, u, dt, on_hit):
        """Advance one work/attack cycle; on_hit fires once, halfway through."""
        u.acting = True
        u.action += dt
        if not u.hit_done and u.action >= u.period * 0.5:
            u.hit_done = True
            on_hit()
        if u.action >= u.period:
            u.action, u.hit_done = 0.0, False

    def face(self, u, x, z):
        u.yaw = math.degrees(math.atan2(x - u.pos[0], z - u.pos[2]))

    def damage(self, target, amount):
        if target == "camp":
            self.camp_hp = max(0.0, self.camp_hp - amount)
        elif isinstance(target, BarracksSite):
            target.hp = max(0.0, target.hp - amount)
            if target.hp <= 0.0 and target.visible:
                target.state = "destroyed"
                self.rebuild_obstacles()
        else:
            target.hp = max(0.0, target.hp - amount)

    def _chop(self, u, tree):
        taken = min(tree.wood_remaining, 8)
        tree.wood_remaining -= taken
        self.wood += taken
        if tree.wood_remaining <= 0:
            tree.breaking, tree.timer = True, 0.0

    def _update_worker(self, u, dt):
        if u.task == "chop":
            if not (u.target and u.target.choppable):
                tree = self._nearest_tree(u.pos)
                if tree is None:
                    u.order("idle")
                else:
                    self._order_group([u], "chop", (tree.origin[0], tree.origin[2]), tree, 2.2)
                return
            self.face(u, u.target.origin[0], u.target.origin[2])
            self.swing(u, dt, lambda: self._chop(u, u.target))
        elif u.task == "build":
            site = u.target
            if not site.visible or (site.state == "built" and site.hp >= site.max_hp):
                u.order("idle")
                return
            self.face(u, site.origin[0], site.origin[2])
            self.swing(u, dt, lambda: None)
            site.hp = min(site.max_hp, site.hp + 26.0 * dt)
            if site.hp >= site.max_hp:
                site.state = "built"

    def _update_warrior(self, u, dt):
        foe = u.target if u.task == "attack" else None
        if foe is None or not foe.alive:
            if u.task == "move":
                return
            near = [e for e in self.enemies if e.alive and flat_dist(u.pos, e.pos) < 8.0]
            if not near:
                if u.task == "attack":
                    u.order("idle")
                return
            foe = min(near, key=lambda e: flat_dist(u.pos, e.pos))
            u.order("attack", target=foe)
        if flat_dist(u.pos, foe.pos) > 1.5:
            u.acting, u.action = False, 0.0
            self.move_toward(u, (foe.pos[0], foe.pos[2]), dt)
        else:
            self.face(u, foe.pos[0], foe.pos[2])
            self.swing(u, dt, lambda: self.damage(foe, u.damage))

    def update_units(self, dt):
        for u in self.units:
            u.moving = False
            if u.goal is not None:
                if self.move_toward(u, u.goal, dt):
                    u.goal = None
                    if u.task == "move":
                        u.task = "idle"
            elif u.role == "warrior":
                self._update_warrior(u, dt)
            else:
                self._update_worker(u, dt)

    def separate(self):
        everyone = [u for u in self.units + self.enemies if u.alive]
        for i, a in enumerate(everyone):
            for b in everyone[i + 1:]:
                dx, dz = b.pos[0] - a.pos[0], b.pos[2] - a.pos[2]
                d = math.hypot(dx, dz)
                if d < 0.8:
                    push = (0.8 - d) * 0.5
                    nx, nz = (dx / d, dz / d) if d > 1e-5 else (1.0, 0.0)
                    for u, s in ((a, -push), (b, push)):
                        x, z = u.pos[0] + nx * s, u.pos[2] + nz * s
                        if self.nav.is_walkable_world(x, z):
                            u.pos[0], u.pos[2] = x, z
        for u in everyone:
            u.pos[1] = ground_y(u.pos[0], u.pos[2]) + 1.0

    def update_trees(self, dt):
        progress = []
        for t in self.trees:
            if t.breaking or t.destroyed:
                t.timer += dt
            if t.breaking and t.timer >= t.BREAK_TIME:
                t.breaking, t.destroyed, t.timer = False, True, 0.0
                self.rebuild_obstacles()
            elif t.destroyed and t.timer >= t.REGROW_TIME and self._clear_of_units(t.origin):
                t.destroyed, t.wood_remaining = False, t.max_wood
                self.rebuild_obstacles()
            progress.append(min(1.0, t.timer / t.BREAK_TIME) if t.breaking else 0.0)
        return progress

    def _clear_of_units(self, origin):
        return all(flat_dist(u.pos, origin) > 1.6 for u in self.units + self.enemies)

    def remove_dead(self, dt):
        for u in self.units + self.enemies:
            if not u.alive:
                u.dead_time += dt
                u.acting = u.moving = False
        keep = lambda u: u.alive or u.dead_time < 1.2
        # Selection is stored by index, so remap it when the list shrinks.
        chosen = [u for u in self.selected_units if u.alive]
        self.units = [u for u in self.units if keep(u)]
        self.enemies = [e for e in self.enemies if keep(e)]
        self.selected_indices = {i for i, u in enumerate(self.units) if u in chosen}
        self.selected_barracks_indices = {i for i in self.selected_barracks_indices if self.barracks_list[i].visible}
