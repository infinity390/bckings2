import heapq
import math


class ImprovedNavEngine:
    def __init__(self, cell_size=1.5, bounds=(-45.0, 45.0, -45.0, 45.0)):
        self.cell_size = float(cell_size)
        self.min_x, self.max_x, self.min_z, self.max_z = map(float, bounds)
        self.cols = max(1, int(math.ceil((self.max_x - self.min_x) / self.cell_size)))
        self.rows = max(1, int(math.ceil((self.max_z - self.min_z) / self.cell_size)))
        n = self.cols * self.rows
        self.blocked = [False] * n
        self.cost_penalty = [0.0] * n
        self.obstacles = []

    def world_to_cell(self, x, z):
        c = int((x - self.min_x) / self.cell_size)
        r = int((z - self.min_z) / self.cell_size)
        return max(0, min(self.cols - 1, c)), max(0, min(self.rows - 1, r))

    def cell_to_world(self, c, r):
        return (
            self.min_x + (c + 0.5) * self.cell_size,
            self.min_z + (r + 0.5) * self.cell_size,
        )

    def rebuild_obstacles(self, obstacles, water_cells=None, water_margin=0.6):
        self.obstacles = list(obstacles)
        n = self.cols * self.rows
        self.blocked = [False] * n
        self.cost_penalty = [0.0] * n

        inv_cs = 1.0 / self.cell_size
        for ox, oz, rad in self.obstacles:
            pad = rad + 1.1
            c_min = max(0, int((ox - pad - self.min_x) * inv_cs))
            c_max = min(self.cols - 1, int((ox + pad - self.min_x) * inv_cs))
            r_min = max(0, int((oz - pad - self.min_z) * inv_cs))
            r_max = min(self.rows - 1, int((oz + pad - self.min_z) * inv_cs))
            rad_sq = rad * rad
            pad_sq = pad * pad
            for r in range(r_min, r_max + 1):
                wz = self.min_z + (r + 0.5) * self.cell_size
                dz = wz - oz
                row_off = r * self.cols
                for c in range(c_min, c_max + 1):
                    wx = self.min_x + (c + 0.5) * self.cell_size
                    dx = wx - ox
                    d2 = dx * dx + dz * dz
                    idx = row_off + c
                    if d2 < rad_sq:
                        self.blocked[idx] = True
                    elif d2 < pad_sq:
                        pen = (pad - math.sqrt(d2)) * 2.5
                        if pen > self.cost_penalty[idx]:
                            self.cost_penalty[idx] = pen

        if water_cells:
            pad_cells = max(1, int(math.ceil(water_margin * inv_cs)))
            cutoff_sq = (water_margin * 0.65 / self.cell_size) ** 2
            for cell in water_cells:
                if isinstance(cell, (tuple, list)) and len(cell) >= 2:
                    c0, r0 = self.world_to_cell(float(cell[0]), float(cell[1]))
                    for dr in range(-pad_cells, pad_cells + 1):
                        rr = r0 + dr
                        if 0 <= rr < self.rows:
                            row_off = rr * self.cols
                            for dc in range(-pad_cells, pad_cells + 1):
                                cc = c0 + dc
                                if 0 <= cc < self.cols:
                                    d2 = dc * dc + dr * dr
                                    idx = row_off + cc
                                    if d2 <= cutoff_sq:
                                        self.blocked[idx] = True
                                    elif self.cost_penalty[idx] < 3.0:
                                        self.cost_penalty[idx] = 3.0

    def is_walkable_world(self, x, z):
        c, r = self.world_to_cell(x, z)
        return not self.blocked[r * self.cols + c]

    def nearest_walkable_world(self, x, z, reserved=(), min_sep=0.95):
        def ok(px, pz):
            if not self.is_walkable_world(px, pz):
                return False
            min_sq = min_sep * min_sep
            for rx, rz in reserved:
                dx, dz = px - rx, pz - rz
                if dx * dx + dz * dz < min_sq:
                    return False
            return True

        if ok(x, z):
            return x, z

        for ring in range(1, 14):
            rad = ring * 0.55
            steps = max(8, ring * 6)
            step_a = 2.0 * math.pi / steps
            for i in range(steps):
                a = i * step_a
                px, pz = x + math.cos(a) * rad, z + math.sin(a) * rad
                if ok(px, pz):
                    return px, pz

        c0, r0 = self.world_to_cell(x, z)
        best = (x, z)
        best_d = math.inf
        for r in range(max(0, r0 - 8), min(self.rows, r0 + 9)):
            row_off = r * self.cols
            for c in range(max(0, c0 - 8), min(self.cols, c0 + 9)):
                if not self.blocked[row_off + c]:
                    wx, wz = self.cell_to_world(c, r)
                    d = (wx - x) ** 2 + (wz - z) ** 2
                    if d < best_d:
                        best_d = d
                        best = (wx, wz)
        return best

    def has_line_of_sight(self, x0, z0, x1, z1):
        dist = math.hypot(x1 - x0, z1 - z0)
        steps = max(1, int(dist / (self.cell_size * 0.6)))
        inv_steps = 1.0 / steps
        dx, dz = x1 - x0, z1 - z0
        for i in range(1, steps):
            t = i * inv_steps
            if not self.is_walkable_world(x0 + dx * t, z0 + dz * t):
                return False
        return True

    def find_path(self, start, goal):
        """A* over the grid; returns smoothed world waypoints (empty if already stuck)."""
        cols, rows = self.cols, self.rows
        sc, sr = self.world_to_cell(*start)
        gc, gr = self.world_to_cell(*goal)
        first, last = sr * cols + sc, gr * cols + gc
        best, came = {first: 0.0}, {}
        queue = [(0.0, first)]
        closest, closest_h = first, math.hypot(gc - sc, gr - sr)
        while queue:
            _, cur = heapq.heappop(queue)
            if cur == last:
                closest = cur
                break
            r, c = divmod(cur, cols)
            for dc in (-1, 0, 1):
                for dr in (-1, 0, 1):
                    nc, nr = c + dc, r + dr
                    if not (dc or dr) or not (0 <= nc < cols and 0 <= nr < rows):
                        continue
                    nxt = nr * cols + nc
                    if self.blocked[nxt] or (dc and dr and (self.blocked[r * cols + nc] or self.blocked[nr * cols + c])):
                        continue
                    cost = best[cur] + math.hypot(dc, dr) + self.cost_penalty[nxt]
                    if cost < best.get(nxt, math.inf):
                        best[nxt], came[nxt] = cost, cur
                        h = math.hypot(gc - nc, gr - nr)
                        if h < closest_h:
                            closest, closest_h = nxt, h
                        heapq.heappush(queue, (cost + h, nxt))

        cells = []
        node = closest
        while node != first:
            r, c = divmod(node, cols)
            cells.append(self.cell_to_world(c, r))
            node = came[node]
        cells.reverse()
        if closest == last and self.is_walkable_world(*goal):
            cells = cells[:-1] + [tuple(goal)]

        path, here, i = [], tuple(start), 0
        while i < len(cells):
            j = len(cells) - 1
            while j > i and not self.has_line_of_sight(*here, *cells[j]):
                j -= 1
            path.append(cells[j])
            here, i = cells[j], j + 1
        return path
