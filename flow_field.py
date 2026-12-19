import heapq
import math

from terrain import is_water_cell


class FlowField:
    def __init__(self, size, divisions, water_center, water_rx, water_rz, obstacles):
        self.size = float(size)
        self.divisions = int(divisions)
        self.half = self.size * 0.5
        self.step = self.size / self.divisions
        self.water_center = water_center
        self.water_rx = water_rx
        self.water_rz = water_rz
        self.obstacles = list(obstacles)

        self.blocked = [[False] * self.divisions for _ in range(self.divisions)]
        self.cost = [[1e18] * self.divisions for _ in range(self.divisions)]
        self.vectors = [[(0.0, 0.0) for _ in range(self.divisions)] for _ in range(self.divisions)]
        self.goal_cell = None
        self.rebuild_blocked_mask()

    def rebuild_blocked_mask(self):
        for iz in range(self.divisions):
            zc = -self.half + (iz + 0.5) * self.step
            for ix in range(self.divisions):
                xc = -self.half + (ix + 0.5) * self.step
                if is_water_cell(xc, zc, self.water_center, self.water_rx * 1.08, self.water_rz * 1.08):
                    self.blocked[iz][ix] = True
                    continue
                self.blocked[iz][ix] = any(
                    math.hypot(xc - ox, zc - oz) <= r for ox, oz, r in self.obstacles
                )

    def world_to_cell(self, x, z):
        ix = max(0, min(self.divisions - 1, int((x + self.half) / self.step)))
        iz = max(0, min(self.divisions - 1, int((z + self.half) / self.step)))
        return ix, iz

    def cell_to_world(self, ix, iz):
        return (
            -self.half + (ix + 0.5) * self.step,
            -self.half + (iz + 0.5) * self.step,
        )

    def is_world_blocked(self, x, z):
        if abs(x) > self.half or abs(z) > self.half:
            return True
        ix, iz = self.world_to_cell(x, z)
        return self.blocked[iz][ix]

    def nearest_walkable_world(self, x, z, reserved=(), min_slot_sep=1.25):
        def _clear(wx, wz):
            return all(math.hypot(wx - rx, wz - rz) >= min_slot_sep for rx, rz in reserved)

        if not self.is_world_blocked(x, z) and _clear(x, z):
            return (x, z)

        gx, gz = self.world_to_cell(x, z)
        best = None
        best_score = 1e18
        for radius in range(1, 12):
            for dz in range(-radius, radius + 1):
                for dx in range(-radius, radius + 1):
                    nx, nz = gx + dx, gz + dz
                    if 0 <= nx < self.divisions and 0 <= nz < self.divisions and not self.blocked[nz][nx]:
                        wx, wz = self.cell_to_world(nx, nz)
                        d2 = (wx - x) ** 2 + (wz - z) ** 2
                        score = d2 + (0.0 if _clear(wx, wz) else 100.0)
                        if score < best_score:
                            best_score = score
                            best = (wx, wz)
            if best is not None and best_score < 100.0:
                return best
        return best if best is not None else (x, z)

    def compute(self, goal_xz):
        gx, gz = self.world_to_cell(goal_xz[0], goal_xz[1])
        if self.blocked[gz][gx]:
            safe_x, safe_z = self.nearest_walkable_world(goal_xz[0], goal_xz[1], min_slot_sep=0.0)
            gx, gz = self.world_to_cell(safe_x, safe_z)

        self.goal_cell = (gx, gz)
        inf = 1e18
        cost = [[inf] * self.divisions for _ in range(self.divisions)]
        cost[gz][gx] = 0.0
        pq = [(0.0, gx, gz)]

        dirs = (
            (1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
            (1, 1, 1.4142), (-1, 1, 1.4142), (1, -1, 1.4142), (-1, -1, 1.4142),
        )

        while pq:
            cur_d, x, z = heapq.heappop(pq)
            if cur_d > cost[z][x]:
                continue
            for dx, dz, step_cost in dirs:
                nx, nz = x + dx, z + dz
                if 0 <= nx < self.divisions and 0 <= nz < self.divisions and not self.blocked[nz][nx]:
                    nd = cur_d + step_cost
                    if nd < cost[nz][nx]:
                        cost[nz][nx] = nd
                        heapq.heappush(pq, (nd, nx, nz))

        vectors = [[(0.0, 0.0) for _ in range(self.divisions)] for _ in range(self.divisions)]
        for z in range(self.divisions):
            for x in range(self.divisions):
                if self.blocked[z][x] or (x == gx and z == gz):
                    continue
                best_d = cost[z][x]
                best_dir = (0.0, 0.0)
                for dx, dz, _ in dirs:
                    nx, nz = x + dx, z + dz
                    if 0 <= nx < self.divisions and 0 <= nz < self.divisions and cost[nz][nx] < best_d:
                        best_d = cost[nz][nx]
                        inv = 1.0 / math.hypot(dx, dz)
                        best_dir = (dx * inv, dz * inv)
                vectors[z][x] = best_dir

        self.cost = cost
        self.vectors = vectors

    def sample(self, x, z):
        ix, iz = self.world_to_cell(x, z)
        return self.vectors[iz][ix]
