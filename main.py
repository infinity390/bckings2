import math
import struct
import ctypes
import glfw

from OpenGL.GL import *
from PIL import Image

from terrain import build_terrain_parts, build_water_vertices
from oak import add, cross, dot, sub, unit, build_oak_tree
from warrior import LimbPose as WarriorLimbPose, WarriorPose, build_warrior
from worker import LimbPose as WorkerLimbPose, WorkerPose, build_worker
from barracks import build_barracks
from rts_ui import (
    CampController,
    build_ghost_marker,
    build_selection_circle,
    camera_basis,
    draw_info_panel,
    draw_selection_box,
    draw_tooltip_attack,
    draw_wood_menu,
    hit_wood_menu_button,
    intersect_ray_terrain_y0,
    ray_from_screen,
)

W = 1024
H = 1024
OUTPUT = "scene.png"

BARRACKS_ORIGIN = (5.2, 0.0, -3.5)
BARRACKS_YAW = -35.0
FLY_TOGGLE_KEY = glfw.KEY_V
BARRACKS_PLACE_KEY = glfw.KEY_B
MENU_TOGGLE_KEY = glfw.KEY_TAB
BOX_SELECT_MIN_DRAG = 6.0

MAT4_IDENTITY = [
    1.0, 0.0, 0.0, 0.0,
    0.0, 1.0, 0.0, 0.0,
    0.0, 0.0, 1.0, 0.0,
    0.0, 0.0, 0.0, 1.0,
]

if not glfw.init():
    raise RuntimeError("GLFW initialization failed")

glfw.window_hint(glfw.VISIBLE, glfw.TRUE)
glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 2)
glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 1)

window = glfw.create_window(
    W, H,
    "Stone Age Camp - Tab Menu, B New Barracks, RMB Chop/Build/Move, V Fly",
    None,
    None,
)
if not window:
    glfw.terminate()
    raise RuntimeError("OpenGL window creation failed")

glfw.make_context_current(window)
glfw.swap_interval(1)

VS = """
attribute vec3 position;
attribute vec3 normal;
attribute vec3 color;
uniform mat4 mvp;
uniform mat4 u_model;
varying vec3 N;
varying vec3 C;
void main() {
    gl_Position = mvp * u_model * vec4(position, 1.0);
    N = mat3(u_model) * normal;
    C = color;
}
"""

FS = """
varying vec3 N;
varying vec3 C;
void main() {
    vec3 n = normalize(N);
    vec3 lightDir = normalize(vec3(-0.5, 0.8, 0.6));
    float diffuse = max(dot(n, lightDir), 0.0);
    float light = 0.42 + 0.58 * diffuse;
    gl_FragColor = vec4(C * light, 1.0);
}
"""


def compile_shader(kind, source):
    shader = glCreateShader(kind)
    glShaderSource(shader, source)
    glCompileShader(shader)
    if not glGetShaderiv(shader, GL_COMPILE_STATUS):
        raise RuntimeError(glGetShaderInfoLog(shader).decode(errors="replace"))
    return shader


vs = compile_shader(GL_VERTEX_SHADER, VS)
fs = compile_shader(GL_FRAGMENT_SHADER, FS)
program = glCreateProgram()
glAttachShader(program, vs)
glAttachShader(program, fs)
glLinkProgram(program)
if not glGetProgramiv(program, GL_LINK_STATUS):
    raise RuntimeError(glGetProgramInfoLog(program).decode(errors="replace"))
glDeleteShader(vs)
glDeleteShader(fs)
glUseProgram(program)

cam_pos = [7.5, 3.8, 9.5]
target = (0.5, 1.4, 0.0)
world_up = (0.0, 1.0, 0.0)

init_dir = unit(sub(target, cam_pos))
yaw = math.degrees(math.atan2(init_dir[2], init_dir[0]))
pitch = math.degrees(math.asin(max(-0.99, min(0.99, init_dir[1]))))

move_speed = 6.0
fly_speed = 9.0
mouse_sensitivity = 0.14
warp_sensitivity = 0.18

flying_mode = False
mouse_captured = False
use_center_warp = False
ignore_next_cursor_event = False
last_mouse_x = None
last_mouse_y = None
save_requested = False

menu_open = True
placing_barracks = False
box_selecting = False
box_start = (0.0, 0.0)
box_end = (0.0, 0.0)
box_additive = False

camp = CampController(barracks_origin=BARRACKS_ORIGIN)


def window_center(win):
    win_w, win_h = glfw.get_window_size(win)
    return win_w * 0.5, win_h * 0.5


def warp_cursor_to_center(win):
    global ignore_next_cursor_event, last_mouse_x, last_mouse_y
    cx, cy = window_center(win)
    ignore_next_cursor_event = True
    glfw.set_cursor_pos(win, cx, cy)
    last_mouse_x, last_mouse_y = cx, cy


def engage_mouse_look(win):
    global mouse_captured, use_center_warp, last_mouse_x, last_mouse_y, ignore_next_cursor_event
    mouse_captured = True
    last_mouse_x = last_mouse_y = None
    if not use_center_warp:
        glfw.set_input_mode(win, glfw.CURSOR, glfw.CURSOR_DISABLED)
        if glfw.get_input_mode(win, glfw.CURSOR) != glfw.CURSOR_DISABLED:
            use_center_warp = True
    if use_center_warp:
        glfw.set_input_mode(win, glfw.CURSOR, glfw.CURSOR_HIDDEN)
        warp_cursor_to_center(win)
    else:
        ignore_next_cursor_event = False


def release_mouse_look(win):
    global mouse_captured, last_mouse_x, last_mouse_y
    mouse_captured = False
    last_mouse_x = last_mouse_y = None
    glfw.set_input_mode(win, glfw.CURSOR, glfw.CURSOR_NORMAL)


def set_flying_mode(win, enabled):
    global flying_mode, box_selecting, placing_barracks
    flying_mode = enabled
    if flying_mode:
        box_selecting = False
        placing_barracks = False
        camp.hovering_barracks = False
        engage_mouse_look(win)
    else:
        release_mouse_look(win)


def apply_look_delta(dx, dy, sens):
    global yaw, pitch
    yaw += dx * sens
    pitch = max(-89.0, min(89.0, pitch + dy * sens))


def handle_menu_action(action):
    global menu_open, placing_barracks, box_selecting
    if action == "toggle_menu":
        menu_open = not menu_open
    elif action == "plan_barracks":
        if camp.wood >= camp.BARRACKS_COST:
            placing_barracks = True
            box_selecting = False
            print(f"Place new barracks ({camp.BARRACKS_COST} wood): LMB to build, RMB/Esc to cancel")
        else:
            print(f"Need {camp.BARRACKS_COST} wood (have {camp.wood})")
    elif action == "dispatch_workers_build":
        if camp.dispatch_workers_to_build(selected_only=True):
            print("Selected workers dispatched to build/repair barracks")
        else:
            print("Select workers first to build a barracks")
    elif action == "dispatch_workers_chop":
        if camp.dispatch_workers_to_chop(selected_only=True):
            print("Selected workers dispatched to chop oak tree")
        else:
            print("Select workers first to chop oak trees")
    elif action == "train_worker":
        if camp.train_unit("worker"):
            print(f"Trained Worker (wood left: {camp.wood})")
        else:
            print(f"Need {camp.WORKER_COST} wood")
    elif action == "train_warrior":
        if not camp.has_selected_barracks:
            print("Select a barracks first to train warriors")
        elif camp.train_unit("warrior"):
            print(f"Trained Warrior (wood left: {camp.wood})")
        else:
            print(f"Need {camp.WARRIOR_COST} wood")
    elif action == "wood_target_prev":
        camp.adjust_wood_target(-25)
    elif action == "wood_target_next":
        camp.adjust_wood_target(25)
    elif action == "add_wood_25":
        camp.add_wood(25)


def on_mouse_button(win, button, action, mods):
    global box_selecting, box_start, box_end, box_additive, placing_barracks
    if flying_mode:
        return
    win_size = glfw.get_window_size(win)
    if button == glfw.MOUSE_BUTTON_LEFT:
        if mouse_captured:
            if action == glfw.PRESS:
                camp.trigger_action_selected()
            return
        xpos, ypos = glfw.get_cursor_pos(win)
        if action == glfw.PRESS:
            menu_hit = hit_wood_menu_button(win_size, xpos, ypos, menu_open=menu_open)
            if menu_hit is not None:
                handle_menu_action(menu_hit)
                return
        if placing_barracks:
            if action == glfw.PRESS:
                origin, ray_dir = ray_from_screen(cam_pos, yaw, pitch, win_size, xpos, ypos)
                hit_xz = intersect_ray_terrain_y0(origin, ray_dir)
                if hit_xz and camp.place_barracks_at(hit_xz[0], hit_xz[1], pay_wood=True, start_under_construction=True):
                    placing_barracks = False
                    print(f"New barracks #{len(camp.barracks_list)} at ({hit_xz[0]:.1f}, {hit_xz[1]:.1f})")
                else:
                    print("Cannot place barracks there (check space & wood)")
            return
        if action == glfw.PRESS:
            box_selecting = True
            box_start = (xpos, ypos)
            box_end = (xpos, ypos)
            box_additive = (mods & glfw.MOD_CONTROL) != 0
        elif action == glfw.RELEASE and box_selecting:
            box_selecting = False
            box_end = (xpos, ypos)
            drag_dist = math.hypot(box_end[0] - box_start[0], box_end[1] - box_start[1])
            if drag_dist >= BOX_SELECT_MIN_DRAG:
                selected = camp.select_units_in_box(
                    cam_pos, yaw, pitch, win_size,
                    box_start[0], box_start[1], box_end[0], box_end[1],
                    additive=box_additive,
                )
            else:
                selected = camp.pick_warrior(
                    cam_pos, yaw, pitch, win_size, xpos, ypos, additive=box_additive
                )
                if (mods & glfw.MOD_SHIFT) != 0:
                    engage_mouse_look(win)
            names = [camp.units[i].name for i in sorted(selected)]
            names.extend(f"Barracks {i + 1}" for i in sorted(camp.selected_barracks_indices))
            print("Selected:", ", ".join(names) or "none")
    elif button == glfw.MOUSE_BUTTON_RIGHT and action == glfw.PRESS:
        if placing_barracks:
            placing_barracks = False
            print("Barracks placement cancelled")
            return
        if mouse_captured:
            release_mouse_look(win)
        else:
            xpos, ypos = glfw.get_cursor_pos(win)
            cmd = camp.command_right_click(cam_pos, yaw, pitch, win_size, xpos, ypos)
            if cmd:
                print(f"Order: {cmd}")


def on_cursor_pos(win, xpos, ypos):
    global last_mouse_x, last_mouse_y, ignore_next_cursor_event, box_end
    camp.cursor_pos = (xpos, ypos)
    if box_selecting and not flying_mode and not mouse_captured:
        box_end = (xpos, ypos)
    if not mouse_captured:
        return
    if ignore_next_cursor_event:
        ignore_next_cursor_event = False
        last_mouse_x, last_mouse_y = xpos, ypos
        return
    if use_center_warp:
        cx, cy = window_center(win)
        dx, dy = xpos - cx, cy - ypos
        if abs(dx) > 0.0 or abs(dy) > 0.0:
            apply_look_delta(dx, dy, warp_sensitivity)
            warp_cursor_to_center(win)
        return
    if last_mouse_x is None:
        last_mouse_x, last_mouse_y = xpos, ypos
        return
    dx, dy = xpos - last_mouse_x, last_mouse_y - ypos
    last_mouse_x, last_mouse_y = xpos, ypos
    apply_look_delta(dx, dy, mouse_sensitivity)


def on_key(win, key, scancode, action, mods):
    global save_requested, use_center_warp, placing_barracks, box_selecting, menu_open
    if action != glfw.PRESS:
        return
    if key == MENU_TOGGLE_KEY:
        menu_open = not menu_open
    elif key == FLY_TOGGLE_KEY:
        set_flying_mode(win, not flying_mode)
    elif key == BARRACKS_PLACE_KEY and not flying_mode and not mouse_captured:
        placing_barracks = not placing_barracks
        box_selecting = False
        print("Barracks placement:", "ON (LMB to build, RMB/Esc to cancel)" if placing_barracks else "OFF")
    elif key == glfw.KEY_ESCAPE:
        if placing_barracks:
            placing_barracks = False
            print("Barracks placement cancelled")
        elif flying_mode:
            set_flying_mode(win, False)
        elif mouse_captured:
            release_mouse_look(win)
        else:
            glfw.set_window_should_close(win, True)
    elif key == glfw.KEY_M:
        use_center_warp = not use_center_warp
        if mouse_captured:
            engage_mouse_look(win)
    elif key == glfw.KEY_G and not flying_mode:
        cx, cy = window_center(win)
        additive = (mods & glfw.MOD_CONTROL) != 0
        camp.pick_warrior(cam_pos, yaw, pitch, glfw.get_window_size(win), cx, cy, additive=additive)
    elif key == glfw.KEY_C and not flying_mode:
        camp.clear_orders()
    elif key == glfw.KEY_R:
        camp.reset_barracks_health()
        print("Barracks HP reset")
    elif key == glfw.KEY_F:
        camp.trigger_action_selected()
    elif key == glfw.KEY_P:
        save_requested = True


glfw.set_mouse_button_callback(window, on_mouse_button)
glfw.set_cursor_pos_callback(window, on_cursor_pos)
glfw.set_key_callback(window, on_key)


def look_at(eye, tgt, up):
    f = unit(sub(tgt, eye))
    s = unit(cross(f, up))
    u = cross(s, f)
    return [
        s[0], u[0], -f[0], 0,
        s[1], u[1], -f[1], 0,
        s[2], u[2], -f[2], 0,
        -dot(s, eye), -dot(u, eye), dot(f, eye), 1,
    ]


def perspective(fov, aspect, near, far):
    q = 1 / math.tan(fov / 2)
    return [
        q / aspect, 0, 0, 0,
        0, q, 0, 0,
        0, 0, (far + near) / (near - far), -1,
        0, 0, 2 * far * near / (near - far), 0,
    ]


def matmul(a, b):
    out = [0.0] * 16
    for col in range(4):
        for row in range(4):
            out[col * 4 + row] = sum(a[k * 4 + row] * b[col * 4 + k] for k in range(4))
    return out


def save_screenshot(width, height, path):
    glPixelStorei(GL_PACK_ALIGNMENT, 1)
    pixels = glReadPixels(0, 0, width, height, GL_RGBA, GL_UNSIGNED_BYTE)
    image = Image.frombytes("RGBA", (width, height), pixels).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    image.convert("RGB").save(path)
    print("Saved:", path)


def dim_vertices(verts, factor=0.45):
    out = list(verts)
    for i in range(6, len(out), 9):
        out[i] *= factor
        out[i + 1] *= factor
        out[i + 2] *= factor
    return out


def make_tree_model_matrix(origin, fall_angle_deg=0.0, fall_yaw_deg=0.0, scale=1.0):
    ox, oy, oz = origin
    rf = math.radians(fall_angle_deg)
    ry = math.radians(fall_yaw_deg)
    cf, sf = math.cos(rf), math.sin(rf)
    cy, sy = math.cos(ry), math.sin(ry)

    s = scale
    m00 = cy * s
    m01 = sy * sf * s
    m02 = sy * cf * s

    m10 = 0.0
    m11 = cf * s
    m12 = -sf * s

    m20 = -sy * s
    m21 = cy * sf * s
    m22 = cy * cf * s

    return [
        m00, m10, m20, 0.0,
        m01, m11, m21, 0.0,
        m02, m12, m22, 0.0,
        ox,  oy,  oz,  1.0,
    ]


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def _ease_out_cubic(x):
    t = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - t) ** 3


def _phase_window(x, start, peak, end):
    if x <= start or x >= end:
        return 0.0
    return smoothstep(start, peak, x) if x < peak else (1.0 - smoothstep(peak, end, x))


def make_warrior_pose(unit_state, t, moving=False, attack=0.0):
    attack = max(0.0, min(1.0, attack))
    if moving:
        s, c = math.sin(unit_state.walk_phase), math.cos(unit_state.walk_phase)
        bob = abs(s) * 0.06
        l_up, l_low = s * 32.0, max(0.0, -s) * 42.0 + 10.0
        r_up, r_low = -s * 32.0, max(0.0, s) * 42.0 + 10.0
        la_up, la_low = -s * 26.0 + 12.0, -36.0 - max(0.0, s) * 18.0
        ra_up, ra_low = s * 34.0 - 24.0, -55.0 - abs(c) * 20.0
    else:
        idle = math.sin(t * 2.0 + unit_state.walk_phase)
        bob = idle * 0.015
        l_up, l_low = -10.0, 14.0
        r_up, r_low = 10.0, 14.0
        la_up, la_low = 14.0 + idle * 3.0, -42.0
        ra_up, ra_low = -26.0 - idle * 3.0, -62.0

    windup = _phase_window(attack, 0.02, 0.34, 0.46)
    strike_snap = _ease_out_cubic(smoothstep(0.35, 0.58, attack))
    follow_hold = _phase_window(attack, 0.45, 0.64, 0.96)
    recover = smoothstep(0.76, 1.0, attack)
    brace = max(windup * 0.65, strike_snap, follow_hold * 0.85) * (1.0 - recover * 0.75)

    yaw_rad = math.radians(unit_state.yaw)
    lunge = 0.14 * strike_snap + 0.06 * follow_hold
    wx, wy, wz = unit_state.pos

    return WarriorPose(
        root=(wx + math.sin(yaw_rad) * lunge, wy + bob - 0.04 * windup - 0.14 * strike_snap, wz + math.cos(yaw_rad) * lunge),
        body_yaw=unit_state.yaw - windup * 34.0 + strike_snap * 58.0 - recover * 14.0,
        torso_lean=(8.0 if moving else 4.0) * (1.0 - brace * 0.5) - windup * 10.0 + strike_snap * 34.0 + follow_hold * 8.0,
        head_yaw=-windup * 10.0 + strike_snap * 20.0,
        head_pitch=-6.0 * windup + 10.0 * strike_snap,
        left_arm=WarriorLimbPose(
            upper_pitch=la_up * (1.0 - brace) + (-18.0 * windup + 36.0 * strike_snap + 12.0 * follow_hold) * brace,
            upper_roll=16.0 + 18.0 * strike_snap,
            lower_pitch=la_low * (1.0 - brace) + (-88.0 * windup - 52.0 * strike_snap) * brace,
        ),
        right_arm=WarriorLimbPose(
            upper_pitch=ra_up * (1.0 - brace) + (-148.0 * windup + 52.0 * strike_snap + 18.0 * follow_hold) * brace,
            upper_roll=-18.0 + (-38.0 * windup + 68.0 * strike_snap + 24.0 * follow_hold) * brace,
            lower_pitch=ra_low * (1.0 - brace) + (-102.0 * windup - 8.0 * strike_snap - 22.0 * follow_hold) * brace,
        ),
        left_leg=WarriorLimbPose(
            upper_pitch=l_up * (1.0 - brace) + (-38.0 * windup - 42.0 * strike_snap) * brace,
            upper_roll=4.0 + 8.0 * strike_snap,
            lower_pitch=l_low * (1.0 - brace) + (26.0 + 22.0 * strike_snap) * brace,
        ),
        right_leg=WarriorLimbPose(
            upper_pitch=r_up * (1.0 - brace) + (24.0 * windup + 38.0 * strike_snap) * brace,
            upper_roll=-4.0 - 8.0 * strike_snap,
            lower_pitch=r_low * (1.0 - brace) + (18.0 + 14.0 * strike_snap) * brace,
        ),
    )


def make_worker_pose(unit_state, t, moving=False, gather=0.0):
    gather = max(0.0, min(1.0, gather))
    if moving:
        s, c = math.sin(unit_state.walk_phase), math.cos(unit_state.walk_phase)
        bob = abs(s) * 0.05
        l_up, l_low = s * 28.0, max(0.0, -s) * 36.0 + 8.0
        r_up, r_low = -s * 28.0, max(0.0, s) * 36.0 + 8.0
        la_up, la_low = -16.0 - s * 16.0, -34.0
        ra_up, ra_low = s * 24.0, -26.0 - abs(c) * 12.0
    else:
        idle = math.sin(t * 2.1 + unit_state.walk_phase)
        bob = idle * 0.012
        l_up, l_low = -6.0, 10.0
        r_up, r_low = 6.0, 10.0
        la_up, la_low = -12.0 + idle * 2.5, -36.0
        ra_up, ra_low = 8.0 - idle * 2.5, -24.0

    swing = _phase_window(gather, 0.05, 0.55, 0.95)
    wx, wy, wz = unit_state.pos

    return WorkerPose(
        root=(wx, wy + bob - 0.08 * swing, wz),
        body_yaw=unit_state.yaw,
        torso_lean=(6.0 if moving else 3.0) + 24.0 * swing,
        head_yaw=0.0,
        head_pitch=12.0 * swing,
        left_arm=WorkerLimbPose(
            upper_pitch=la_up - 56.0 * swing,
            upper_roll=12.0,
            lower_pitch=la_low - 28.0 * swing,
        ),
        right_arm=WorkerLimbPose(
            upper_pitch=ra_up - 32.0 * swing,
            upper_roll=-12.0,
            lower_pitch=ra_low - 18.0 * swing,
        ),
        left_leg=WorkerLimbPose(upper_pitch=l_up, upper_roll=3.0, lower_pitch=l_low),
        right_leg=WorkerLimbPose(upper_pitch=r_up, upper_roll=-3.0, lower_pitch=r_low),
    )


def _rot_y_xz(x, z, yaw_deg):
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    return x * c + z * s, -x * s + z * c


def build_barracks_damage_fire(origin, yaw_deg, t, hp_ratio):
    ox, oy, oz = origin
    intensity = max(0.45, min(1.35, 1.45 - hp_ratio))
    verts = []
    normal = (0.0, 1.0, 0.0)
    clusters = (
        (-1.25, 0.35, 0.95, 0.34, 1.35, 0.0),
        (1.35, 0.35, 0.70, 0.30, 1.20, 1.7),
        (0.10, 1.55, -0.25, 0.46, 1.85, 3.1),
        (-0.85, 1.15, -0.95, 0.32, 1.40, 4.4),
        (1.05, 1.05, -0.85, 0.28, 1.25, 5.2),
    )
    for lx, ly, lz, rad, h, phase in clusters:
        flicker = 0.78 + 0.22 * math.sin(t * 11.5 + phase)
        wx, wz = _rot_y_xz(lx, lz, yaw_deg)
        bx, by, bz = ox + wx, oy + ly, oz + wz
        tx = bx + 0.16 * math.sin(t * 7.2 + phase)
        ty = by + h * flicker * intensity
        tz = bz + 0.12 * math.cos(t * 6.4 + phase * 1.3)
        sides = 5
        for i in range(sides):
            a0 = 2.0 * math.pi * i / sides + t * 2.5
            a1 = 2.0 * math.pi * (i + 1) / sides + t * 2.5
            r_cur = rad * flicker
            p0 = (bx + math.cos(a0) * r_cur, by, bz + math.sin(a0) * r_cur)
            p1 = (bx + math.cos(a1) * r_cur, by, bz + math.sin(a1) * r_cur)
            verts.extend((*p0, *normal, 1.0, 0.42, 0.06))
            verts.extend((*p1, *normal, 1.0, 0.72, 0.14))
            verts.extend((tx, ty, tz, *normal, 1.0, 0.92, 0.38))
    return verts


stride = 9 * 4
pos_loc = glGetAttribLocation(program, "position")
norm_loc = glGetAttribLocation(program, "normal")
col_loc = glGetAttribLocation(program, "color")
mvp_loc = glGetUniformLocation(program, "mvp")
model_loc = glGetUniformLocation(program, "u_model")


def set_model_matrix(mat):
    glUniformMatrix4fv(model_loc, 1, GL_FALSE, (ctypes.c_float * 16)(*mat))


def draw_vbo(vbo, count):
    if count <= 0:
        return
    glBindBuffer(GL_ARRAY_BUFFER, vbo)
    if pos_loc >= 0:
        glEnableVertexAttribArray(pos_loc)
        glVertexAttribPointer(pos_loc, 3, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(0))
    if norm_loc >= 0:
        glEnableVertexAttribArray(norm_loc)
        glVertexAttribPointer(norm_loc, 3, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(12))
    if col_loc >= 0:
        glEnableVertexAttribArray(col_loc)
        glVertexAttribPointer(col_loc, 3, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(24))
    glDrawArrays(GL_TRIANGLES, 0, count)


def bind_and_draw(vbo, verts, usage=GL_DYNAMIC_DRAW):
    count = len(verts) // 9
    if count == 0:
        return
    raw = struct.pack("<%sf" % len(verts), *verts)
    glBindBuffer(GL_ARRAY_BUFFER, vbo)
    glBufferData(GL_ARRAY_BUFFER, raw, usage)
    draw_vbo(vbo, count)


tree_vertices = build_oak_tree()
tree_vertex_count = len(tree_vertices) // 9
tree_vbo = glGenBuffers(1)
glBindBuffer(GL_ARRAY_BUFFER, tree_vbo)
glBufferData(
    GL_ARRAY_BUFFER,
    struct.pack("<%sf" % len(tree_vertices), *tree_vertices),
    GL_STATIC_DRAW,
)

land_verts, water_cells = build_terrain_parts()
land_vertex_count = len(land_verts) // 9
land_vbo = glGenBuffers(1)
glBindBuffer(GL_ARRAY_BUFFER, land_vbo)
glBufferData(GL_ARRAY_BUFFER, struct.pack("<%sf" % len(land_verts), *land_verts), GL_STATIC_DRAW)

water_vbo = glGenBuffers(1)
last_water_t = -1.0
water_vertex_count = 0

unit_vbos = [glGenBuffers(1) for _ in camp.units]
barracks_vbos = [glGenBuffers(1) for _ in camp.barracks_list]
fire_vbo = glGenBuffers(1)
selection_vbo = glGenBuffers(1)
ghost_vbo = glGenBuffers(1)

glEnable(GL_DEPTH_TEST)
glDisable(GL_CULL_FACE)
glClearColor(0.72, 0.83, 0.90, 1.0)

start_time = glfw.get_time()
last_time = start_time

while not glfw.window_should_close(window):
    now = glfw.get_time()
    dt = min(now - last_time, 0.1)
    elapsed = now - start_time
    last_time = now

    glfw.poll_events()

    while len(unit_vbos) < len(camp.units):
        unit_vbos.append(glGenBuffers(1))
    while len(barracks_vbos) < len(camp.barracks_list):
        barracks_vbos.append(glGenBuffers(1))

    front, right, _up = camera_basis(yaw, pitch, world_up)
    flat_front = unit((math.cos(math.radians(yaw)), 0.0, math.sin(math.radians(yaw))))

    sprint = 2.0 if glfw.get_key(window, glfw.KEY_LEFT_SHIFT) == glfw.PRESS else 1.0
    speed = (fly_speed if flying_mode else move_speed) * sprint
    move_dir = front if flying_mode else flat_front

    if glfw.get_key(window, glfw.KEY_W) == glfw.PRESS:
        cam_pos = [cam_pos[i] + move_dir[i] * speed * dt for i in range(3)]
    if glfw.get_key(window, glfw.KEY_S) == glfw.PRESS:
        cam_pos = [cam_pos[i] - move_dir[i] * speed * dt for i in range(3)]
    if glfw.get_key(window, glfw.KEY_D) == glfw.PRESS:
        cam_pos = [cam_pos[i] + right[i] * speed * dt for i in range(3)]
    if glfw.get_key(window, glfw.KEY_A) == glfw.PRESS:
        cam_pos = [cam_pos[i] - right[i] * speed * dt for i in range(3)]
    if glfw.get_key(window, glfw.KEY_SPACE) == glfw.PRESS or glfw.get_key(window, glfw.KEY_E) == glfw.PRESS:
        cam_pos[1] += speed * dt
    if glfw.get_key(window, glfw.KEY_Q) == glfw.PRESS:
        cam_pos[1] -= speed * dt

    tree_break_prog = camp.update_trees(dt)
    moving_flags = camp.update_movement(dt)
    attack_values = [
        u.update_attack(dt, on_impact=camp.apply_barracks_damage if u.attack_barracks else None)
        for u in camp.units
    ]
    gather_values = [
        u.update_gather(
            dt,
            on_chop_wood=camp.chop_tree_wood,
            on_build_barracks=camp.apply_barracks_construction,
        )
        for u in camp.units
    ]

    win_size = glfw.get_window_size(window)
    camp.update_hover(mouse_captured or flying_mode or placing_barracks, cam_pos, yaw, pitch, win_size)

    fb_w, fb_h = glfw.get_framebuffer_size(window)
    fb_w, fb_h = max(1, fb_w), max(1, fb_h)

    view = look_at(tuple(cam_pos), add(tuple(cam_pos), front), world_up)
    projection = perspective(math.radians(42), fb_w / fb_h, 0.1, 100.0)
    mvp = matmul(projection, view)

    glUniformMatrix4fv(mvp_loc, 1, GL_FALSE, (ctypes.c_float * 16)(*mvp))
    glViewport(0, 0, fb_w, fb_h)
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

    set_model_matrix(MAT4_IDENTITY)
    draw_vbo(land_vbo, land_vertex_count)

    if elapsed - last_water_t >= 0.05:
        last_water_t = elapsed
        water_verts = build_water_vertices(water_cells, t=elapsed)
        water_vertex_count = len(water_verts) // 9
        if water_vertex_count > 0:
            glBindBuffer(GL_ARRAY_BUFFER, water_vbo)
            glBufferData(GL_ARRAY_BUFFER, struct.pack("<%sf" % len(water_verts), *water_verts), GL_DYNAMIC_DRAW)
    draw_vbo(water_vbo, water_vertex_count)

    for i, tr in enumerate(camp.trees):
        if not tr.visible:
            continue
        fall_deg = _ease_out_cubic(tree_break_prog[i]) * 88.0 if tr.breaking else 0.0
        scale = 1.0 - 0.35 * (tree_break_prog[i] ** 2) if tr.breaking else 1.0
        set_model_matrix(
            make_tree_model_matrix(
                tr.origin,
                fall_angle_deg=fall_deg,
                fall_yaw_deg=tr.fall_yaw,
                scale=scale,
            )
        )
        draw_vbo(tree_vbo, tree_vertex_count)

    set_model_matrix(MAT4_IDENTITY)

    selection_verts = []
    for i, u in enumerate(camp.units):
        if u.role == "worker":
            pose = make_worker_pose(u, elapsed, moving=moving_flags[i], gather=gather_values[i])
            mesh = build_worker(pose)
        else:
            pose = make_warrior_pose(u, elapsed, moving=moving_flags[i], attack=attack_values[i])
            mesh = build_warrior(pose)
        u.center = (pose.root[0], 1.05, pose.root[2])
        bind_and_draw(unit_vbos[i], mesh)
        if camp.is_selected(i):
            selection_verts.extend(build_selection_circle((u.center[0], u.center[2]), radius=0.95))

    for i, b in enumerate(camp.barracks_list):
        if not b.visible:
            continue
        raw_barracks = build_barracks(origin=b.origin, yaw=BARRACKS_YAW, t=elapsed)
        if b.state == "under_construction":
            raw_barracks = dim_vertices(raw_barracks, factor=0.58)
        bind_and_draw(barracks_vbos[i], raw_barracks)
        if camp.is_barracks_selected(i):
            selection_verts.extend(build_selection_circle((b.origin[0], b.origin[2]), radius=b.radius + 0.35))

        if b.burning:
            hp_ratio = b.hp / b.max_hp
            bind_and_draw(fire_vbo, build_barracks_damage_fire(b.origin, BARRACKS_YAW, elapsed, hp_ratio))

    if selection_verts:
        bind_and_draw(selection_vbo, selection_verts)

    if placing_barracks and not flying_mode and not mouse_captured:
        origin, ray_dir = ray_from_screen(cam_pos, yaw, pitch, win_size, camp.cursor_pos[0], camp.cursor_pos[1])
        hit_xz = intersect_ray_terrain_y0(origin, ray_dir)
        if hit_xz is not None:
            gx, gz = hit_xz
            valid = camp.can_place_barracks_at(gx, gz) and camp.wood >= camp.BARRACKS_COST
            marker_verts = build_ghost_marker((gx, gz), radius=camp.barracks_radius, valid=valid)
            ghost_verts = dim_vertices(
                build_barracks(origin=(gx, 0.0, gz), yaw=BARRACKS_YAW, t=elapsed),
                factor=0.45,
            )
            bind_and_draw(selection_vbo, marker_verts)
            bind_and_draw(ghost_vbo, ghost_verts)

    if not flying_mode and not mouse_captured:
        draw_wood_menu(
            win_size=win_size,
            wood=camp.wood,
            wood_target=camp.wood_target,
            barracks_cost=camp.BARRACKS_COST,
            worker_cost=camp.WORKER_COST,
            warrior_cost=camp.WARRIOR_COST,
            barracks_state=camp.barracks_state,
            worker_count=camp.worker_count,
            warrior_count=camp.warrior_count,
            selected_workers=camp.selected_worker_count,
            selected_barracks=camp.selected_barracks_count,
            menu_open=menu_open,
            shader_program=program,
        )

        if placing_barracks:
            draw_info_panel(win_size, camp.cursor_pos[0], camp.cursor_pos[1], ["new barracks", f"cost: {camp.BARRACKS_COST}w", "rmb: cancel"], program)
        elif camp.hovering_barracks:
            draw_tooltip_attack(win_size, camp.cursor_pos[0], camp.cursor_pos[1], program)
        elif not camp.has_selection and not box_selecting:
            inspect = camp.pick_inspect_target(cam_pos, yaw, pitch, win_size)
            if inspect is not None:
                kind, idx = inspect
                if kind == "unit":
                    u = camp.units[idx]
                    if u.role == "worker":
                        state = u.task if (u.gather_active or u.move_target) else "idle"
                        lines = [u.name, "role: worker", f"state: {state}", f"wood: {u.resources_gathered}"]
                    else:
                        state = "attack" if u.attack_active else ("move" if u.move_target else "idle")
                        lines = [u.name, "role: warrior", f"state: {state}", f"atk: {int(u.attack_damage)}"]
                elif kind == "barracks":
                    b = camp.barracks_list[idx]
                    lines = [
                        f"barracks {idx + 1}",
                        f"hp: {int(b.hp)}/{int(b.max_hp)}",
                        f"status: {b.state}",
                    ]
                else:
                    tr = camp.trees[idx]
                    lines = [
                        tr.name,
                        f"wood: {tr.wood_remaining}/{tr.max_wood}",
                        "state: breaking" if tr.breaking else "rmb: chop",
                    ]
                draw_info_panel(win_size, camp.cursor_pos[0], camp.cursor_pos[1], lines, program)

        if box_selecting:
            draw_selection_box(win_size, box_start, box_end, program)

    if save_requested:
        save_screenshot(fb_w, fb_h, OUTPUT)
        save_requested = False

    glfw.swap_buffers(window)

glDeleteBuffers(1, [land_vbo])
glDeleteBuffers(1, [water_vbo])
glDeleteBuffers(1, [tree_vbo])
glDeleteBuffers(len(unit_vbos), unit_vbos)
glDeleteBuffers(len(barracks_vbos), barracks_vbos)
glDeleteBuffers(1, [fire_vbo])
glDeleteBuffers(1, [selection_vbo])
glDeleteBuffers(1, [ghost_vbo])
glDeleteProgram(program)
glfw.destroy_window(window)
glfw.terminate()
