import math

from terrain import terrain_height


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def mul(v, s):
    return (v[0] * s, v[1] * s, v[2] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def unit(v):
    n = math.sqrt(dot(v, v))
    if n < 1e-9:
        return (0.0, 1.0, 0.0)
    return mul(v, 1.0 / n)


def camera_basis(yaw_deg, pitch_deg, world_up=(0.0, 1.0, 0.0)):
    yaw_rad = math.radians(yaw_deg)
    pitch_rad = math.radians(pitch_deg)
    front = unit((
        math.cos(pitch_rad) * math.cos(yaw_rad),
        math.sin(pitch_rad),
        math.cos(pitch_rad) * math.sin(yaw_rad),
    ))
    right = unit(cross(front, world_up))
    up = unit(cross(right, front))
    return front, right, up


def ray_from_screen(cam_pos, yaw_deg, pitch_deg, win_size, xpos, ypos, fov_deg=42.0):
    win_w, win_h = max(1, win_size[0]), max(1, win_size[1])
    ndc_x = (2.0 * xpos / win_w) - 1.0
    ndc_y = 1.0 - (2.0 * ypos / win_h)

    aspect = win_w / win_h
    tan_half = math.tan(math.radians(fov_deg) * 0.5)

    front, right, up = camera_basis(yaw_deg, pitch_deg)
    ray_dir = unit(add(
        front,
        add(
            mul(right, ndc_x * aspect * tan_half),
            mul(up, ndc_y * tan_half),
        ),
    ))
    return tuple(cam_pos), ray_dir


def project_to_screen(cam_pos, yaw_deg, pitch_deg, win_size, world_pos, fov_deg=42.0):
    win_w, win_h = max(1, win_size[0]), max(1, win_size[1])
    front, right, up = camera_basis(yaw_deg, pitch_deg)

    rel = sub(world_pos, cam_pos)
    cam_x = dot(rel, right)
    cam_y = dot(rel, up)
    cam_z = dot(rel, front)
    if cam_z <= 0.05:
        return None

    aspect = win_w / win_h
    tan_half = math.tan(math.radians(fov_deg) * 0.5)
    ndc_x = cam_x / (cam_z * aspect * tan_half)
    ndc_y = cam_y / (cam_z * tan_half)

    sx = (ndc_x * 0.5 + 0.5) * win_w
    sy = (0.5 - ndc_y * 0.5) * win_h
    return sx, sy


def intersect_ray_sphere(origin, ray_dir, center, radius):
    oc = sub(origin, center)
    b = dot(oc, ray_dir)
    c = dot(oc, oc) - radius * radius
    disc = b * b - c
    if disc < 0.0:
        return None
    t = -b - math.sqrt(disc)
    if t < 0.0:
        return None
    return t


def intersect_ray_terrain(origin, ray_dir, max_extent=20.0):
    """(x, z) where a ray meets the ground, hills included."""
    if ray_dir[1] > -1e-4:
        return None
    height = 0.0
    for _ in range(8):
        t = (height - origin[1]) / ray_dir[1]
        x, z = origin[0] + ray_dir[0] * t, origin[2] + ray_dir[2] * t
        height = max(0.0, terrain_height(x, z))
    if t < 0.0 or abs(x) > max_extent or abs(z) > max_extent:
        return None
    return (x, z)
