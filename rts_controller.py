from dataclasses import dataclass, field
import math

from flow_field import FlowField
from rts_math import (
    intersect_ray_sphere,
    intersect_ray_terrain_y0,
    project_to_screen,
    ray_from_screen,
)
from terrain import is_water_cell

PI = math.pi


@dataclass
class TreeNode:
    name: str
    origin: tuple
    radius: float = 1.15
    max_wood: int = 48
    wood_remaining: int = 48
    breaking: bool = False
    break_time: float = 0.0
    break_duration: float = 1.10
    destroyed: bool = False
    fall_yaw: float = 0.0

    @property
    def center(self):
        return (self.origin[0], 1.6, self.origin[2])

    @property
    def visible(self):
        return not self.destroyed

    @property
    def obstacle(self):
        return (self.origin[0], self.origin[2], self.radius)

    def update_break(self, dt):
        if not self.breaking or self.destroyed:
            return 0.0
        self.break_time += dt
        t = min(1.0, self.break_time / self.break_duration)
        if t >= 1.0:
            self.breaking = False
            self.destroyed = True
            return 1.0
        return t


@dataclass
class BarracksSite:
    origin: tuple
    radius: float = 2.55
    max_hp: float = 320.0
    hp: float = 320.0
    fire_ratio: float = 0.50
    state: str = "built"  # "under_construction", "built", "destroyed"

    @property
    def center(self):
        return (self.origin[0], 1.15, self.origin[2])

    @property
    def obstacle(self):
        return (self.origin[0], self.origin[2], self.radius * 0.72)

    @property
    def visible(self):
        return self.state in ("under_construction", "built") and self.hp > 0.0

    @property
    def burning(self):
        return (
            self.state == "built"
            and self.hp > 0.0
            and (self.hp / self.max_hp) <= self.fire_ratio
        )


@dataclass
class CampUnit:
    name: str
    pos: list
    role: str = "warrior"  # "warrior" or "worker"
    yaw: float = 0.0
    radius: float = 1.2
    walk_phase: float = 0.0
    move_target: tuple = None
    flow_field: FlowField = None
    task: str = "idle"  # "idle", "move", "attack_barracks", "chop_tree", "build_barracks"
    target_tree_idx: int = None
    target_barracks_idx: int = None
    attack_active: bool = False
    attack_time: float = 0.0
    attack_duration: float = 0.72
    attack_damage: float = 9.0
    hit_applied: bool = False
    gather_active: bool = False
    gather_time: float = 0.0
    gather_duration: float = 2.20
    chop_duration: float = 2.20
    build_cycle_duration: float = 1.05
    wood_yield: int = 12
    build_rate: float = 26.0
    resources_gathered: int = 0
    stall_time: float = 0.0
    center: tuple = field(init=False)

    def __post_init__(self):
        self.center = (self.pos[0], 1.05, self.pos[2])

    @property
    def attack_barracks(self):
        return self.task == "attack_barracks"

    @attack_barracks.setter
    def attack_barracks(self, value):
        if value:
            self.task = "attack_barracks"
        elif self.task == "attack_barracks":
            self.task = "idle"

    def trigger_attack(self):
        if self.role != "warrior":
            return
        if not self.attack_active:
            self.attack_active = True
            self.attack_time = 0.0
            self.hit_applied = False

    def trigger_gather(self):
        if self.role != "worker":
            return
        if not self.gather_active:
            self.gather_active = True
            self.gather_time = 0.0
            self.gather_duration = (
                self.chop_duration if self.task == "chop_tree" else self.build_cycle_duration
            )

    def update_attack(self, dt, on_impact=None):
        if self.role != "warrior" or not self.attack_active:
            return 0.0
        self.attack_time += dt
        progress = self.attack_time / self.attack_duration
        if progress >= 0.48 and not self.hit_applied:
            self.hit_applied = True
            if on_impact is not None:
                on_impact(self.target_barracks_idx, self.attack_damage)
        if self.attack_time >= self.attack_duration:
            self.attack_active = False
            self.attack_time = 0.0
            self.hit_applied = False
            return 0.0
        return progress

    def update_gather(self, dt, on_chop_wood=None, on_build_barracks=None):
        if self.role != "worker" or not self.gather_active:
            return 0.0
        self.gather_time += dt
        duration = max(0.05, self.gather_duration)
        progress = self.gather_time / duration
        if self.task == "build_barracks" and on_build_barracks is not None:
            on_build_barracks(self.target_barracks_idx, self.build_rate * dt)
        if self.gather_time >= duration:
            if self.task == "chop_tree" and on_chop_wood is not None:
                taken = on_chop_wood(self.target_tree_idx, self.wood_yield)
                self.resources_gathered += taken
            self.gather_active = False
            self.gather_time = 0.0
            return 0.0
        return progress


WarriorUnit = CampUnit


class CampController:
    BARRACKS_COST = 80
    WORKER_COST = 40
    WARRIOR_COST = 50

    def __init__(
        self,
        barracks_origin=(5.2, 0.0, -3.5),
        barracks_radius=2.55,
        barracks_stop_dist=3.35,
        barracks_max_hp=320.0,
        barracks_fire_ratio=0.50,
        oak_origin=(0.0, 0.0, 0.0),
        oak_radius=1.15,
        tree_spawns=None,
        warrior_spawns=((3.4, 1.00, 0.0), (2.0, 1.00, 1.6), (4.6, 1.00, 1.4)),
        worker_spawns=((1.2, 1.00, -1.8), (-0.4, 1.00, -2.5)),
        warrior_radius=1.2,
        walk_speed=3.2,
        arrival_radius=0.22,
        sep_radius=1.35,
        sep_weight=1.4,
        terrain_size=40.0,
        terrain_divisions=40,
        water_center=(-6.5, -4.5),
        water_rx=3.6,
        water_rz=2.8,
        starting_wood=120,
    ):
        self.wood = int(starting_wood)
        self.wood_target = 120

        self.barracks_radius = barracks_radius
        self.barracks_stop_dist = barracks_stop_dist
        self._barracks_max_hp = barracks_max_hp
        self.barracks_fire_ratio = barracks_fire_ratio

        self.barracks_list = [
            BarracksSite(
                origin=tuple(barracks_origin),
                radius=barracks_radius,
                max_hp=barracks_max_hp,
                hp=barracks_max_hp,
                fire_ratio=barracks_fire_ratio,
                state="built",
            )
        ]

        if tree_spawns is None:
            tree_spawns = (
                (oak_origin[0], oak_origin[1], oak_origin[2], 48),
                (-9.5, 0.0, 4.5, 48),
                (10.5, 0.0, 5.2, 48),
            )
        self.trees = [
            TreeNode(
                name=f"Oak Tree {i + 1}",
                origin=(sp[0], sp[1], sp[2]),
                radius=oak_radius,
                max_wood=sp[3],
                wood_remaining=sp[3],
                fall_yaw=(i * 67.0) % 360.0,
            )
            for i, sp in enumerate(tree_spawns)
        ]
        self.oak_radius = oak_radius * 1.2

        self.warrior_radius = warrior_radius
        self.units = [
            CampUnit(name=f"Warrior {i + 1}", pos=list(spawn), role="warrior", radius=warrior_radius)
            for i, spawn in enumerate(warrior_spawns)
        ] + [
            CampUnit(name=f"Worker {i + 1}", pos=list(spawn), role="worker", radius=warrior_radius)
            for i, spawn in enumerate(worker_spawns)
        ]

        self.walk_speed = walk_speed
        self.arrival_radius = arrival_radius
        self.sep_radius = sep_radius
        self.sep_weight = sep_weight

        self.selected_indices = set()
        self.selected_barracks_indices = set()
        self.hovering_barracks = False
        self.hover_barracks_idx = None
        self.cursor_pos = (512.0, 512.0)

        obstacles = [tr.obstacle for tr in self.trees if tr.visible] + [
            b.obstacle for b in self.barracks_list if b.visible
        ]
        self.base_flow_template = FlowField(
            size=terrain_size,
            divisions=terrain_divisions,
            water_center=water_center,
            water_rx=water_rx,
            water_rz=water_rz,
            obstacles=obstacles,
        )

    @property
    def oak_origin(self):
        for tr in self.trees:
            if tr.visible:
                return tr.origin
        return self.trees[0].origin if self.trees else (0.0, 0.0, 0.0)

    @property
    def oak_center(self):
        ox, _, oz = self.oak_origin
        return (ox, 1.6, oz)

    @property
    def barracks_origin(self):
        b = self.primary_barracks()
        return b.origin if b else (5.2, 0.0, -3.5)

    @property
    def barracks_state(self):
        if not self.barracks_list:
            return "none"
        if any(b.state == "under_construction" for b in self.barracks_list):
            return "under_construction"
        if any(b.visible for b in self.barracks_list):
            return "built"
        return "destroyed"

    @property
    def barracks_hp(self):
        b = self.primary_barracks()
        return b.hp if b else 0.0

    @property
    def barracks_max_hp(self):
        return self._barracks_max_hp

    @barracks_max_hp.setter
    def barracks_max_hp(self, value):
        self._barracks_max_hp = value

    @property
    def has_selection(self):
        return len(self.selected_indices) > 0 or len(self.selected_barracks_indices) > 0

    @property
    def has_selected_workers(self):
        return any(self.units[i].role == "worker" for i in self.selected_indices)

    @property
    def has_selected_warriors(self):
        return any(self.units[i].role == "warrior" for i in self.selected_indices)

    @property
    def has_selected_barracks(self):
        return any(
            0 <= i < len(self.barracks_list) and self.barracks_list[i].visible
            for i in self.selected_barracks_indices
        )

    @property
    def selected_worker_count(self):
        return sum(1 for i in self.selected_indices if self.units[i].role == "worker")

    @property
    def selected_barracks_count(self):
        return sum(
            1
            for i in self.selected_barracks_indices
            if 0 <= i < len(self.barracks_list) and self.barracks_list[i].visible
        )

    @property
    def worker_count(self):
        return sum(1 for u in self.units if u.role == "worker")

    @property
    def warrior_count(self):
        return sum(1 for u in self.units if u.role == "warrior")

    @property
    def barracks_burning(self):
        return any(b.burning for b in self.barracks_list)

    @property
    def barracks_destroyed(self):
        return not any(b.visible for b in self.barracks_list)

    @property
    def barracks_visible(self):
        return any(b.visible for b in self.barracks_list)

    def primary_barracks(self):
        for i in sorted(self.selected_barracks_indices):
            if 0 <= i < len(self.barracks_list) and self.barracks_list[i].visible:
                return self.barracks_list[i]
        for b in reversed(self.barracks_list):
            if b.visible:
                return b
        return self.barracks_list[-1] if self.barracks_list else None

    def _rebuild_obstacles(self):
        self.base_flow_template.obstacles = [tr.obstacle for tr in self.trees if tr.visible] + [
            b.obstacle for b in self.barracks_list if b.visible
        ]
        self.base_flow_template.rebuild_blocked_mask()

    def adjust_wood_target(self, delta):
        self.wood_target = max(25, min(500, self.wood_target + delta))

    def add_wood(self, amount):
        self.wood = max(0, int(self.wood + amount))

    def chop_tree_wood(self, tree_idx, amount):
        if tree_idx is None or not (0 <= tree_idx < len(self.trees)):
            return 0
        tr = self.trees[tree_idx]
        if tr.destroyed or tr.breaking or tr.wood_remaining <= 0:
            return 0
        taken = min(tr.wood_remaining, int(amount))
        tr.wood_remaining -= taken
        self.wood += taken
        if tr.wood_remaining <= 0:
            tr.breaking = True
            tr.break_time = 0.0
            print(f"{tr.name} chopped down — breaking!")
            self._rebuild_obstacles()
            for u in self.units:
                if u.task == "chop_tree" and u.target_tree_idx == tree_idx:
                    u.task = "idle"
                    u.gather_active = False
                    u.target_tree_idx = None
        return taken

    def update_trees(self, dt):
        progress = [0.0] * len(self.trees)
        for i, tr in enumerate(self.trees):
            progress[i] = tr.update_break(dt)
        return progress

    def reset_barracks_health(self):
        for b in self.barracks_list:
            b.hp = b.max_hp
            b.state = "built"
        self._rebuild_obstacles()

    def apply_barracks_damage(self, barracks_idx, amount):
        if barracks_idx is None or not (0 <= barracks_idx < len(self.barracks_list)):
            return
        b = self.barracks_list[barracks_idx]
        if not b.visible or b.state == "destroyed":
            return
        was_burning = b.burning
        b.hp = max(0.0, b.hp - amount)
        if not was_burning and b.burning:
            print(f"Barracks #{barracks_idx + 1} caught fire! HP: {b.hp:.0f}/{b.max_hp:.0f}")
        if b.hp <= 0.0:
            b.state = "destroyed"
            self.selected_barracks_indices.discard(barracks_idx)
            print(f"Barracks #{barracks_idx + 1} destroyed!")
            self._rebuild_obstacles()
            for u in self.units:
                if u.task == "attack_barracks" and u.target_barracks_idx == barracks_idx:
                    u.task = "idle"
                    u.target_barracks_idx = None

    def apply_barracks_construction(self, barracks_idx, amount):
        if barracks_idx is None or not (0 <= barracks_idx < len(self.barracks_list)):
            return
        b = self.barracks_list[barracks_idx]
        if b.state != "under_construction":
            return
        b.hp = min(b.max_hp, b.hp + amount)
        if b.hp >= b.max_hp:
            b.state = "built"
            print(f"Barracks #{barracks_idx + 1} construction complete!")
            for u in self.units:
                if u.task == "build_barracks" and u.target_barracks_idx == barracks_idx:
                    u.task = "idle"
                    u.gather_active = False
                    u.target_barracks_idx = None

    def can_place_barracks_at(self, x, z):
        half = self.base_flow_template.half - self.barracks_radius * 0.6
        if abs(x) > half or abs(z) > half:
            return False
        t = self.base_flow_template
        if is_water_cell(x, z, t.water_center, t.water_rx * 1.25, t.water_rz * 1.25):
            return False
        for tr in self.trees:
            if tr.visible:
                if math.hypot(x - tr.origin[0], z - tr.origin[2]) < tr.radius + self.barracks_radius * 0.75:
                    return False
        for b in self.barracks_list:
            if b.visible:
                if math.hypot(x - b.origin[0], z - b.origin[2]) < self.barracks_radius * 1.65:
                    return False
        return True

    def place_barracks_at(self, x, z, pay_wood=True, start_under_construction=True):
        if not self.can_place_barracks_at(x, z):
            return False
        if pay_wood:
            if self.wood < self.BARRACKS_COST:
                return False
            self.wood -= self.BARRACKS_COST
        site = BarracksSite(
            origin=(float(x), 0.0, float(z)),
            radius=self.barracks_radius,
            max_hp=self.barracks_max_hp,
            hp=20.0 if start_under_construction else self.barracks_max_hp,
            fire_ratio=self.barracks_fire_ratio,
            state="under_construction" if start_under_construction else "built",
        )
        self.barracks_list.append(site)
        new_idx = len(self.barracks_list) - 1
        self._rebuild_obstacles()
        if start_under_construction:
            self.dispatch_workers_to_build(barracks_idx=new_idx, selected_only=True)
        return True

    def _selected_worker_indices(self):
        return [i for i in sorted(self.selected_indices) if self.units[i].role == "worker"]

    def dispatch_workers_to_build(self, barracks_idx=None, selected_only=True):
        workers = self._selected_worker_indices() if selected_only else [
            i for i, u in enumerate(self.units) if u.role == "worker"
        ]
        if not workers:
            return False
        if barracks_idx is None:
            for i in sorted(self.selected_barracks_indices):
                if 0 <= i < len(self.barracks_list) and self.barracks_list[i].visible:
                    barracks_idx = i
                    break
        if barracks_idx is None:
            for i in range(len(self.barracks_list) - 1, -1, -1):
                if self.barracks_list[i].state == "under_construction":
                    barracks_idx = i
                    break
        if barracks_idx is None:
            barracks_idx = next((i for i, b in enumerate(self.barracks_list) if b.visible), None)
        if barracks_idx is None:
            return False
        site = self.barracks_list[barracks_idx]
        anchor = (site.origin[0], site.origin[2])
        slots = self._compute_distinct_slots(workers, anchor, orbit_radius=self.barracks_stop_dist)
        for idx, slot in zip(workers, slots):
            u = self.units[idx]
            u.move_target = slot
            u.flow_field = self._make_flow_for_slot(slot)
            u.task = "build_barracks"
            u.target_barracks_idx = barracks_idx
            u.stall_time = 0.0
        return True

    def nearest_tree_index(self, x, z):
        best_i = None
        best_d = float("inf")
        for i, tr in enumerate(self.trees):
            if tr.destroyed or tr.breaking or tr.wood_remaining <= 0:
                continue
            d = math.hypot(x - tr.origin[0], z - tr.origin[2])
            if d < best_d:
                best_d = d
                best_i = i
        return best_i

    def dispatch_workers_to_chop(self, tree_idx=None, selected_only=True):
        workers = self._selected_worker_indices() if selected_only else [
            i for i, u in enumerate(self.units) if u.role == "worker"
        ]
        if not workers:
            return False
        if tree_idx is None or not (0 <= tree_idx < len(self.trees)) or not self.trees[tree_idx].visible:
            cx = sum(self.units[i].pos[0] for i in workers) / len(workers)
            cz = sum(self.units[i].pos[2] for i in workers) / len(workers)
            tree_idx = self.nearest_tree_index(cx, cz)
        if tree_idx is None:
            return False
        tr = self.trees[tree_idx]
        anchor = (tr.origin[0], tr.origin[2])
        slots = self._compute_distinct_slots(workers, anchor, orbit_radius=tr.radius + 1.15)
        for idx, slot in zip(workers, slots):
            u = self.units[idx]
            u.move_target = slot
            u.flow_field = self._make_flow_for_slot(slot)
            u.task = "chop_tree"
            u.target_tree_idx = tree_idx
            u.stall_time = 0.0
        return True

    def train_unit(self, role):
        if role == "warrior" and not self.has_selected_barracks:
            return False
        cost = self.WORKER_COST if role == "worker" else self.WARRIOR_COST
        if self.wood < cost:
            return False
        self.wood -= cost
        b = self.primary_barracks()
        bx, _, bz = b.origin if b else self.oak_origin
        offset = (len(self.units) % 5) * 1.15 - 2.3
        spawn = [bx + offset, 1.00, bz + self.barracks_stop_dist + 0.8]
        count = sum(1 for u in self.units if u.role == role) + 1
        label = "Worker" if role == "worker" else "Warrior"
        self.units.append(CampUnit(name=f"{label} {count}", pos=spawn, role=role, radius=self.warrior_radius))
        return True

    def is_selected(self, idx):
        return idx in self.selected_indices

    def is_barracks_selected(self, idx):
        return idx in self.selected_barracks_indices

    def clear_orders(self):
        self.selected_indices.clear()
        self.selected_barracks_indices.clear()
        for u in self.units:
            u.move_target = None
            u.flow_field = None
            u.task = "idle"
            u.target_tree_idx = None
            u.target_barracks_idx = None
            u.stall_time = 0.0

    def trigger_action_selected(self):
        for idx in self.selected_indices:
            u = self.units[idx]
            if u.role == "warrior":
                u.trigger_attack()
            else:
                u.trigger_gather()

    def trigger_attack_selected(self):
        self.trigger_action_selected()

    def pick_barracks(self, cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos):
        origin, ray_dir = ray_from_screen(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos)
        best_i = None
        best_t = float("inf")
        for i, b in enumerate(self.barracks_list):
            if not b.visible:
                continue
            t = intersect_ray_sphere(origin, ray_dir, b.center, b.radius)
            if t is not None and t < best_t:
                best_t = t
                best_i = i
        return best_i

    def hits_barracks(self, cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos):
        return self.pick_barracks(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos) is not None

    def pick_tree(self, cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos):
        origin, ray_dir = ray_from_screen(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos)
        best_i = None
        best_t = float("inf")
        for i, tr in enumerate(self.trees):
            if not tr.visible or tr.breaking:
                continue
            t = intersect_ray_sphere(origin, ray_dir, tr.center, tr.radius * 1.45)
            if t is not None and t < best_t:
                best_t = t
                best_i = i
        return best_i

    def hits_oak(self, cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos):
        return self.pick_tree(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos) is not None

    def pick_inspect_target(self, cam_pos, yaw_deg, pitch_deg, win_size):
        xpos, ypos = self.cursor_pos
        origin, ray_dir = ray_from_screen(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos)

        best = None
        best_t = float("inf")

        for i, u in enumerate(self.units):
            t = intersect_ray_sphere(origin, ray_dir, u.center, u.radius)
            if t is not None and t < best_t:
                best_t = t
                best = ("unit", i)

        for i, b in enumerate(self.barracks_list):
            if not b.visible:
                continue
            t = intersect_ray_sphere(origin, ray_dir, b.center, b.radius)
            if t is not None and t < best_t:
                best_t = t
                best = ("barracks", i)

        for i, tr in enumerate(self.trees):
            if not tr.visible:
                continue
            t = intersect_ray_sphere(origin, ray_dir, tr.center, tr.radius * 1.35)
            if t is not None and t < best_t:
                best_t = t
                best = ("oak", i)

        return best

    def pick_warrior(self, cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos, additive=False):
        origin, ray_dir = ray_from_screen(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos)
        best_unit = None
        best_t = float("inf")
        for i, u in enumerate(self.units):
            hit = intersect_ray_sphere(origin, ray_dir, u.center, u.radius)
            if hit is not None and hit < best_t:
                best_t = hit
                best_unit = i

        best_barracks = None
        best_bt = float("inf")
        for i, b in enumerate(self.barracks_list):
            if not b.visible:
                continue
            hit = intersect_ray_sphere(origin, ray_dir, b.center, b.radius)
            if hit is not None and hit < best_bt:
                best_bt = hit
                best_barracks = i

        if best_unit is not None and best_t <= best_bt:
            if additive:
                if best_unit in self.selected_indices:
                    self.selected_indices.remove(best_unit)
                else:
                    self.selected_indices.add(best_unit)
            else:
                self.selected_indices = {best_unit}
                self.selected_barracks_indices.clear()
        elif best_barracks is not None:
            if additive:
                if best_barracks in self.selected_barracks_indices:
                    self.selected_barracks_indices.remove(best_barracks)
                else:
                    self.selected_barracks_indices.add(best_barracks)
            else:
                self.selected_barracks_indices = {best_barracks}
                self.selected_indices.clear()
        elif not additive:
            self.selected_indices.clear()
            self.selected_barracks_indices.clear()
        return list(self.selected_indices)

    def select_units_in_box(self, cam_pos, yaw_deg, pitch_deg, win_size, x0, y0, x1, y1, additive=False):
        left, right = min(x0, x1), max(x0, x1)
        top, bottom = min(y0, y1), max(y0, y1)

        matched_units = set()
        for i, u in enumerate(self.units):
            anchors = (
                (u.pos[0], u.pos[1] - 0.85, u.pos[2]),
                u.center,
                (u.pos[0], u.pos[1] + 0.95, u.pos[2]),
            )
            for pt in anchors:
                scr = project_to_screen(cam_pos, yaw_deg, pitch_deg, win_size, pt)
                if scr is not None and left <= scr[0] <= right and top <= scr[1] <= bottom:
                    matched_units.add(i)
                    break

        matched_barracks = set()
        for i, b in enumerate(self.barracks_list):
            if not b.visible:
                continue
            scr = project_to_screen(cam_pos, yaw_deg, pitch_deg, win_size, b.center)
            if scr is not None and left <= scr[0] <= right and top <= scr[1] <= bottom:
                matched_barracks.add(i)

        if additive:
            self.selected_indices |= matched_units
            self.selected_barracks_indices |= matched_barracks
        else:
            self.selected_indices = matched_units
            self.selected_barracks_indices = matched_barracks
        return list(self.selected_indices)

    def _make_flow_for_slot(self, slot_xz):
        t = self.base_flow_template
        ff = FlowField(t.size, t.divisions, t.water_center, t.water_rx, t.water_rz, t.obstacles)
        ff.compute(slot_xz)
        return ff

    def _compute_distinct_slots(self, selected_indices, anchor_xz, orbit_radius=None):
        n = len(selected_indices)
        reserved, slots = [], []

        if orbit_radius is not None:
            ax, az = anchor_xz
            for i in range(n):
                ang = (2.0 * PI * i / max(1, n)) + 0.35
                raw = (ax + math.cos(ang) * orbit_radius, az + math.sin(ang) * orbit_radius)
                slot = self.base_flow_template.nearest_walkable_world(raw[0], raw[1], reserved=reserved, min_slot_sep=1.35)
                reserved.append(slot)
                slots.append(slot)
            return slots

        cx = sum(self.units[i].pos[0] for i in selected_indices) / n
        cz = sum(self.units[i].pos[2] for i in selected_indices) / n
        fdx, fdz = anchor_xz[0] - cx, anchor_xz[1] - cz
        mag = math.hypot(fdx, fdz)
        fx, fz = (fdx / mag, fdz / mag) if mag > 1e-4 else (0.0, 1.0)
        rx, rz = -fz, fx

        for i in range(n):
            centered = i - (n - 1) * 0.5
            raw = (anchor_xz[0] + rx * centered * 1.65, anchor_xz[1] + rz * centered * 1.65)
            slot = self.base_flow_template.nearest_walkable_world(raw[0], raw[1], reserved=reserved, min_slot_sep=1.45)
            reserved.append(slot)
            slots.append(slot)
        return slots

    def command_right_click(self, cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos):
        if not self.selected_indices:
            return None
        selected = sorted(self.selected_indices)

        b_idx = self.pick_barracks(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos)
        if b_idx is not None:
            site = self.barracks_list[b_idx]
            anchor = (site.origin[0], site.origin[2])
            slots = self._compute_distinct_slots(selected, anchor, orbit_radius=self.barracks_stop_dist)
            for idx, slot in zip(selected, slots):
                u = self.units[idx]
                u.move_target = slot
                u.flow_field = self._make_flow_for_slot(slot)
                u.target_barracks_idx = b_idx
                u.task = "build_barracks" if (u.role == "worker" and site.state == "under_construction") else (
                    "attack_barracks" if u.role == "warrior" else "move"
                )
                u.stall_time = 0.0
            return "build_barracks" if site.state == "under_construction" else "attack_barracks"

        t_idx = self.pick_tree(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos)
        if t_idx is not None:
            tr = self.trees[t_idx]
            anchor = (tr.origin[0], tr.origin[2])
            slots = self._compute_distinct_slots(selected, anchor, orbit_radius=tr.radius + 1.15)
            for idx, slot in zip(selected, slots):
                u = self.units[idx]
                u.move_target = slot
                u.flow_field = self._make_flow_for_slot(slot)
                u.target_tree_idx = t_idx
                u.task = "chop_tree" if u.role == "worker" else "move"
                u.stall_time = 0.0
            return "chop_tree"

        origin, ray_dir = ray_from_screen(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos)
        hit_xz = intersect_ray_terrain_y0(origin, ray_dir)
        if hit_xz is None:
            return None

        slots = self._compute_distinct_slots(selected, hit_xz, orbit_radius=None)
        for idx, slot in zip(selected, slots):
            u = self.units[idx]
            u.move_target = slot
            u.flow_field = self._make_flow_for_slot(slot)
            u.task = "move"
            u.stall_time = 0.0
        return "move"

    def update_hover(self, mouse_captured, cam_pos, yaw_deg, pitch_deg, win_size):
        if mouse_captured or not self.has_selected_warriors or self.barracks_destroyed:
            self.hovering_barracks = False
            self.hover_barracks_idx = None
        else:
            xpos, ypos = self.cursor_pos
            b_idx = self.pick_barracks(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos)
            self.hover_barracks_idx = b_idx
            self.hovering_barracks = b_idx is not None

    def _resolve_obstacles(self, u):
        ff = u.flow_field or self.base_flow_template
        for ox, oz, r in ff.obstacles:
            min_dist = r + 0.55
            dx, dz = u.pos[0] - ox, u.pos[2] - oz
            d = math.hypot(dx, dz)
            if 1e-5 < d < min_dist:
                u.pos[0] += (dx / d) * (min_dist - d)
                u.pos[2] += (dz / d) * (min_dist - d)

        cx, cz = ff.water_center
        rx, rz = ff.water_rx * 1.14, ff.water_rz * 1.14
        nx, nz = (u.pos[0] - cx) / rx, (u.pos[2] - cz) / rz
        norm_d = math.hypot(nx, nz)
        if 1e-5 < norm_d < 1.0:
            scale = 1.0 / norm_d
            u.pos[0] = cx + nx * scale * rx
            u.pos[2] = cz + nz * scale * rz

    def _face_and_work(self, u):
        if u.role == "warrior" and u.task == "attack_barracks":
            idx = u.target_barracks_idx
            if idx is None or not (0 <= idx < len(self.barracks_list)) or not self.barracks_list[idx].visible:
                idx = next((i for i, b in enumerate(self.barracks_list) if b.visible), None)
                u.target_barracks_idx = idx
            if idx is not None:
                b = self.barracks_list[idx]
                bdx, bdz = b.origin[0] - u.pos[0], b.origin[2] - u.pos[2]
                u.yaw = math.degrees(math.atan2(bdx, bdz))
                u.trigger_attack()
        elif u.role == "worker" and u.task == "chop_tree":
            idx = u.target_tree_idx
            if idx is None or not (0 <= idx < len(self.trees)) or self.trees[idx].destroyed or self.trees[idx].breaking:
                idx = self.nearest_tree_index(u.pos[0], u.pos[2])
                u.target_tree_idx = idx
            if idx is not None:
                tr = self.trees[idx]
                odx, odz = tr.origin[0] - u.pos[0], tr.origin[2] - u.pos[2]
                u.yaw = math.degrees(math.atan2(odx, odz))
                u.trigger_gather()
        elif u.role == "worker" and u.task == "build_barracks":
            idx = u.target_barracks_idx
            if idx is None or not (0 <= idx < len(self.barracks_list)) or not self.barracks_list[idx].visible:
                return
            b = self.barracks_list[idx]
            bdx, bdz = b.origin[0] - u.pos[0], b.origin[2] - u.pos[2]
            u.yaw = math.degrees(math.atan2(bdx, bdz))
            u.trigger_gather()

    def _finish_arrival(self, u):
        if u.move_target is not None:
            u.pos[0], u.pos[2] = u.move_target
        u.move_target = None
        u.flow_field = None
        u.stall_time = 0.0
        self._face_and_work(u)

    def update_movement(self, dt):
        moving_flags = [False] * len(self.units)

        for i, u in enumerate(self.units):
            self._resolve_obstacles(u)

            if u.move_target is None:
                u.stall_time = 0.0
                if not u.attack_active and not u.gather_active:
                    self._face_and_work(u)
                continue

            tx, tz = u.move_target
            dx, dz = tx - u.pos[0], tz - u.pos[2]
            dist = math.hypot(dx, dz)

            if dist <= self.arrival_radius:
                self._finish_arrival(u)
                continue

            ff = u.flow_field or self.base_flow_template
            fx, fz = ff.sample(u.pos[0], u.pos[2])

            if dist < 1.2 or (abs(fx) < 1e-4 and abs(fz) < 1e-4):
                base_x, base_z = dx / dist, dz / dist
            else:
                pull = min(0.55, 1.4 / max(0.6, dist))
                bx = fx * (1.0 - pull) + (dx / dist) * pull
                bz = fz * (1.0 - pull) + (dz / dist) * pull
                mag = math.hypot(bx, bz)
                base_x, base_z = (bx / mag, bz / mag) if mag > 1e-4 else (dx / dist, dz / dist)

            sep_scale = min(1.0, max(0.0, (dist - 0.35) / 1.15))
            sep_x = sep_z = 0.0
            for j, other in enumerate(self.units):
                if i == j:
                    continue
                odx, odz = u.pos[0] - other.pos[0], u.pos[2] - other.pos[2]
                od = math.hypot(odx, odz)
                if 1e-4 < od < self.sep_radius:
                    push = (self.sep_radius - od) / self.sep_radius
                    sep_x += (odx / od) * push
                    sep_z += (odz / od) * push

            dir_x = base_x + sep_x * self.sep_weight * sep_scale
            dir_z = base_z + sep_z * self.sep_weight * sep_scale
            mag = math.hypot(dir_x, dir_z)
            if mag > 1e-4:
                dir_x, dir_z = dir_x / mag, dir_z / mag
            else:
                dir_x, dir_z = base_x, base_z

            prev_x, prev_z = u.pos[0], u.pos[2]
            step = min(dist, self.walk_speed * dt)
            nx, nz = prev_x + dir_x * step, prev_z + dir_z * step

            if not ff.is_world_blocked(nx, prev_z):
                u.pos[0] = nx
            if not ff.is_world_blocked(u.pos[0], nz):
                u.pos[2] = nz

            self._resolve_obstacles(u)

            moved_dist = math.hypot(u.pos[0] - prev_x, u.pos[2] - prev_z)
            u.stall_time = (u.stall_time + dt) if moved_dist < self.walk_speed * dt * 0.22 else 0.0

            if u.stall_time >= 0.55:
                u.move_target = None
                u.flow_field = None
                u.stall_time = 0.0
                self._face_and_work(u)
                continue

            u.yaw = math.degrees(math.atan2(dir_x, dir_z))
            u.walk_phase += dt * 7.5
            moving_flags[i] = True

        return moving_flags
