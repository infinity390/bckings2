from dataclasses import dataclass, field
import math

from flow_field import FlowField
from rts_math import (
    intersect_ray_sphere,
    intersect_ray_terrain_y0,
    project_to_screen,
    ray_from_screen,
)

PI = math.pi


@dataclass
class WarriorUnit:
    name: str
    pos: list
    yaw: float = 0.0
    radius: float = 1.2
    walk_phase: float = 0.0
    move_target: tuple = None
    flow_field: FlowField = None
    attack_barracks: bool = False
    attack_active: bool = False
    attack_time: float = 0.0
    attack_duration: float = 0.72
    attack_damage: float = 9.0
    hit_applied: bool = False
    stall_time: float = 0.0
    center: tuple = field(init=False)

    def __post_init__(self):
        self.center = (self.pos[0], 1.05, self.pos[2])

    def trigger_attack(self):
        if not self.attack_active:
            self.attack_active = True
            self.attack_time = 0.0
            self.hit_applied = False

    def update_attack(self, dt, on_impact=None):
        if not self.attack_active:
            return 0.0
        self.attack_time += dt
        progress = self.attack_time / self.attack_duration
        if progress >= 0.48 and not self.hit_applied:
            self.hit_applied = True
            if on_impact is not None:
                on_impact(self.attack_damage)
        if self.attack_time >= self.attack_duration:
            self.attack_active = False
            self.attack_time = 0.0
            self.hit_applied = False
            return 0.0
        return progress


class CampController:
    def __init__(
        self,
        barracks_origin=(5.2, 0.0, -3.5),
        barracks_radius=2.55,
        barracks_stop_dist=3.35,
        barracks_max_hp=320.0,
        barracks_fire_ratio=0.50,
        oak_origin=(0.0, 0.0, 0.0),
        oak_radius=1.15,
        warrior_spawns=((3.4, 1.00, 0.0), (2.0, 1.00, 1.6), (4.6, 1.00, 1.4)),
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
    ):
        self.barracks_origin = barracks_origin
        self.barracks_center = (barracks_origin[0], 1.15, barracks_origin[2])
        self.barracks_radius = barracks_radius
        self.barracks_stop_dist = barracks_stop_dist
        self.barracks_obstacle = (barracks_origin[0], barracks_origin[2], barracks_radius * 0.72)
        self.barracks_max_hp = barracks_max_hp
        self.barracks_hp = barracks_max_hp
        self.barracks_fire_ratio = barracks_fire_ratio

        self.oak_origin = oak_origin
        self.oak_center = (oak_origin[0], 1.6, oak_origin[2])
        self.oak_radius = oak_radius * 1.2

        self.units = [
            WarriorUnit(name=f"Warrior {i + 1}", pos=list(spawn), radius=warrior_radius)
            for i, spawn in enumerate(warrior_spawns)
        ]

        self.walk_speed = walk_speed
        self.arrival_radius = arrival_radius
        self.sep_radius = sep_radius
        self.sep_weight = sep_weight

        self.selected_indices = set()
        self.hovering_barracks = False
        self.cursor_pos = (512.0, 512.0)

        obstacles = [
            (oak_origin[0], oak_origin[2], oak_radius),
            self.barracks_obstacle,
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
    def has_selection(self):
        return len(self.selected_indices) > 0

    @property
    def barracks_burning(self):
        return (
            self.barracks_hp > 0.0
            and (self.barracks_hp / self.barracks_max_hp) <= self.barracks_fire_ratio
        )

    @property
    def barracks_destroyed(self):
        return self.barracks_hp <= 0.0

    def reset_barracks_health(self):
        self.barracks_hp = self.barracks_max_hp
        if self.barracks_obstacle not in self.base_flow_template.obstacles:
            self.base_flow_template.obstacles.append(self.barracks_obstacle)
            self.base_flow_template.rebuild_blocked_mask()

    def apply_barracks_damage(self, amount):
        if self.barracks_destroyed:
            return
        was_burning = self.barracks_burning
        self.barracks_hp = max(0.0, self.barracks_hp - amount)
        if not was_burning and self.barracks_burning:
            print(f"Barracks caught fire! HP: {self.barracks_hp:.0f}/{self.barracks_max_hp:.0f}")
        if self.barracks_destroyed:
            print("Barracks destroyed!")
            for u in self.units:
                u.attack_barracks = False
            if self.barracks_obstacle in self.base_flow_template.obstacles:
                self.base_flow_template.obstacles.remove(self.barracks_obstacle)
                self.base_flow_template.rebuild_blocked_mask()

    def is_selected(self, idx):
        return idx in self.selected_indices

    def clear_orders(self):
        self.selected_indices.clear()
        for u in self.units:
            u.move_target = None
            u.flow_field = None
            u.attack_barracks = False
            u.stall_time = 0.0

    def trigger_attack_selected(self):
        for idx in self.selected_indices:
            self.units[idx].trigger_attack()

    def hits_barracks(self, cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos):
        if self.barracks_destroyed:
            return False
        origin, ray_dir = ray_from_screen(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos)
        return intersect_ray_sphere(origin, ray_dir, self.barracks_center, self.barracks_radius) is not None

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

        if not self.barracks_destroyed:
            t = intersect_ray_sphere(origin, ray_dir, self.barracks_center, self.barracks_radius)
            if t is not None and t < best_t:
                best_t = t
                best = ("barracks", None)

        t = intersect_ray_sphere(origin, ray_dir, self.oak_center, self.oak_radius)
        if t is not None and t < best_t:
            best_t = t
            best = ("oak", None)

        return best

    def pick_warrior(self, cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos, additive=False):
        origin, ray_dir = ray_from_screen(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos)
        best_idx = None
        best_t = float("inf")
        for i, u in enumerate(self.units):
            hit = intersect_ray_sphere(origin, ray_dir, u.center, u.radius)
            if hit is not None and hit < best_t:
                best_t = hit
                best_idx = i

        if best_idx is not None:
            if additive:
                if best_idx in self.selected_indices:
                    self.selected_indices.remove(best_idx)
                else:
                    self.selected_indices.add(best_idx)
            else:
                self.selected_indices = {best_idx}
        elif not additive:
            self.selected_indices.clear()
        return list(self.selected_indices)

    def select_units_in_box(self, cam_pos, yaw_deg, pitch_deg, win_size, x0, y0, x1, y1, additive=False):
        left, right = min(x0, x1), max(x0, x1)
        top, bottom = min(y0, y1), max(y0, y1)

        matched = set()
        for i, u in enumerate(self.units):
            anchors = (
                (u.pos[0], u.pos[1] - 0.85, u.pos[2]),
                u.center,
                (u.pos[0], u.pos[1] + 0.95, u.pos[2]),
            )
            for pt in anchors:
                scr = project_to_screen(cam_pos, yaw_deg, pitch_deg, win_size, pt)
                if scr is not None and left <= scr[0] <= right and top <= scr[1] <= bottom:
                    matched.add(i)
                    break

        if additive:
            self.selected_indices |= matched
        else:
            self.selected_indices = matched
        return list(self.selected_indices)

    def _make_flow_for_slot(self, slot_xz):
        t = self.base_flow_template
        ff = FlowField(t.size, t.divisions, t.water_center, t.water_rx, t.water_rz, t.obstacles)
        ff.compute(slot_xz)
        return ff

    def _compute_distinct_slots(self, selected_indices, anchor_xz, attack_barracks):
        n = len(selected_indices)
        reserved, slots = [], []

        if attack_barracks:
            bx, bz = self.barracks_origin[0], self.barracks_origin[2]
            base_angle = math.atan2(anchor_xz[1] - bz, anchor_xz[0] - bx)
            for i in range(n):
                ang = base_angle + (i - (n - 1) * 0.5) * 0.58
                raw = (bx + math.cos(ang) * self.barracks_stop_dist, bz + math.sin(ang) * self.barracks_stop_dist)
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
        if not self.has_selection:
            return None
        selected = sorted(self.selected_indices)
        if not self.barracks_destroyed and self.hits_barracks(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos):
            anchor = (self.barracks_origin[0], self.barracks_origin[2])
            slots = self._compute_distinct_slots(selected, anchor, attack_barracks=True)
            for idx, slot in zip(selected, slots):
                u = self.units[idx]
                u.move_target = slot
                u.flow_field = self._make_flow_for_slot(slot)
                u.attack_barracks = True
                u.stall_time = 0.0
            return "attack_barracks"

        origin, ray_dir = ray_from_screen(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos)
        hit_xz = intersect_ray_terrain_y0(origin, ray_dir)
        if hit_xz is None:
            return None

        slots = self._compute_distinct_slots(selected, hit_xz, attack_barracks=False)
        for idx, slot in zip(selected, slots):
            u = self.units[idx]
            u.move_target = slot
            u.flow_field = self._make_flow_for_slot(slot)
            u.attack_barracks = False
            u.stall_time = 0.0
        return "move"

    def update_hover(self, mouse_captured, cam_pos, yaw_deg, pitch_deg, win_size):
        if mouse_captured or not self.has_selection or self.barracks_destroyed:
            self.hovering_barracks = False
        else:
            xpos, ypos = self.cursor_pos
            self.hovering_barracks = self.hits_barracks(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos)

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

    def _finish_arrival(self, u):
        if u.move_target is not None:
            u.pos[0], u.pos[2] = u.move_target
        u.move_target = None
        u.flow_field = None
        u.stall_time = 0.0
        if u.attack_barracks and not self.barracks_destroyed:
            bdx = self.barracks_origin[0] - u.pos[0]
            bdz = self.barracks_origin[2] - u.pos[2]
            u.yaw = math.degrees(math.atan2(bdx, bdz))
            u.trigger_attack()

    def update_movement(self, dt):
        moving_flags = [False] * len(self.units)

        for i, u in enumerate(self.units):
            self._resolve_obstacles(u)

            if u.move_target is None:
                u.stall_time = 0.0
                if u.attack_barracks and not u.attack_active and not self.barracks_destroyed:
                    bdx = self.barracks_origin[0] - u.pos[0]
                    bdz = self.barracks_origin[2] - u.pos[2]
                    u.yaw = math.degrees(math.atan2(bdx, bdz))
                    u.trigger_attack()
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
                if u.attack_barracks and not self.barracks_destroyed:
                    bdx = self.barracks_origin[0] - u.pos[0]
                    bdz = self.barracks_origin[2] - u.pos[2]
                    u.yaw = math.degrees(math.atan2(bdx, bdz))
                    u.trigger_attack()
                continue

            u.yaw = math.degrees(math.atan2(dir_x, dir_z))
            u.walk_phase += dt * 7.5
            moving_flags[i] = True

        return moving_flags
