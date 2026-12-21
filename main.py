import math
import struct
import ctypes
import glfw

from OpenGL.GL import *
from PIL import Image

from terrain import build_terrain_parts, build_water_vertices, terrain_height
from oak import add, sub, unit, build_oak_tree
from warrior import build_warrior
from worker import build_worker
from barracks import build_barracks
from camp import CAMP_OBSTACLE_RADIUS, build_camp
from guard_tower import GUARD_TOWER_RADIUS, build_guard_tower
from raids import FINAL_WAVE, update_game
from rts_ui import (
    CAMP_ORIGIN, CampController, build_ghost_marker, build_selection_circle, camera_basis,
    draw_health_bars, draw_info_panel, draw_selection_box, draw_status, draw_tooltip_action,
    draw_wood_menu, hit_wood_menu_button, intersect_ray_terrain, over_wood_menu, ray_from_screen,
)
from palette_and_shading import (
    RICH_SHADER_FS,
    RICH_SHADER_VS,
    apply_building_trim_team_color,
    apply_unit_dress_team_color,
)
from scene_helpers import (
    build_barracks_damage_fire, clear_all_selection, dim_vertices, ease_out_cubic,
    format_selection_log, look_at, make_tree_model_matrix, make_warrior_pose, make_worker_pose,
    matmul, only_workers_selected, perspective, pick_single_entity_ray, project_mvp_to_screen,
    select_in_box_mvp,
)

W, H = 1024, 1024
OUTPUT = "scene.png"

CAMP_YAW = -28.0
BARRACKS_YAW = -35.0
FLY_TOGGLE_KEY = glfw.KEY_V
BARRACKS_PLACE_KEY = glfw.KEY_B
TOWER_PLACE_KEY = glfw.KEY_T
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

window = glfw.create_window(W, H, "Stone Age Camp - Survive 6 raids | B barracks, T tower, X stop, O pause", None, None)
if not window:
    glfw.terminate()
    raise RuntimeError("OpenGL window creation failed")

glfw.make_context_current(window)
glfw.swap_interval(1)


def compile_shader(kind, source):
    shader = glCreateShader(kind)
    glShaderSource(shader, source)
    glCompileShader(shader)
    if not glGetShaderiv(shader, GL_COMPILE_STATUS):
        raise RuntimeError(glGetShaderInfoLog(shader).decode(errors="replace"))
    return shader


vs = compile_shader(GL_VERTEX_SHADER, RICH_SHADER_VS)
fs = compile_shader(GL_FRAGMENT_SHADER, RICH_SHADER_FS)
program = glCreateProgram()
glAttachShader(program, vs)
glAttachShader(program, fs)
glLinkProgram(program)
if not glGetProgramiv(program, GL_LINK_STATUS):
    raise RuntimeError(glGetProgramInfoLog(program).decode(errors="replace"))
glDeleteShader(vs)
glDeleteShader(fs)
glUseProgram(program)

cam_pos = [9.0, 14.0, 17.0]
target = (1.0, 0.0, -1.0)
world_up = (0.0, 1.0, 0.0)

init_dir = unit(sub(target, cam_pos))
yaw = math.degrees(math.atan2(init_dir[2], init_dir[0]))
pitch = math.degrees(math.asin(max(-0.99, min(0.99, init_dir[1]))))

move_speed, fly_speed = 6.0, 9.0
mouse_sensitivity, warp_sensitivity = 0.14, 0.18
flying_mode = mouse_captured = use_center_warp = ignore_next_cursor_event = False
last_mouse_x = last_mouse_y = None
save_requested = paused = False

menu_open = True
placing_mode = None  # None | "barracks" | "tower"
box_selecting = box_additive = False
box_start = box_end = (0.0, 0.0)
current_mvp = MAT4_IDENTITY

camp = CampController()


def _begin_build_mode(mode):
    global placing_mode, box_selecting
    if not only_workers_selected(camp):
        print("Select ONLY worker(s) to construct buildings.")
        return
    cost = camp.BARRACKS_COST if mode == "barracks" else camp.TOWER_COST
    if camp.wood < cost:
        print(f"Need {cost} wood (have {camp.wood})")
        return
    placing_mode = mode
    box_selecting = False
    label = "barracks" if mode == "barracks" else "guard tower"
    print(f"Place {label} ({cost} wood): LMB to build, RMB/Esc to cancel")


def window_center(win):
    w, h = glfw.get_window_size(win)
    return w * 0.5, h * 0.5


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
    global flying_mode, box_selecting, placing_mode
    flying_mode = enabled
    if flying_mode:
        box_selecting = False
        placing_mode = None
        camp.hover_mode = None
        engage_mouse_look(win)
    else:
        release_mouse_look(win)


def apply_look_delta(dx, dy, sens):
    global yaw, pitch
    yaw += dx * sens
    pitch = max(-89.0, min(89.0, pitch + dy * sens))


def handle_menu_action(action):
    global menu_open
    if action == "toggle_menu":
        menu_open = not menu_open
    elif action == "plan_barracks":
        _begin_build_mode("barracks")
    elif action == "plan_tower":
        _begin_build_mode("tower")
    elif action == "dispatch_workers_build":
        camp.dispatch_workers_to_build()
    elif action == "dispatch_workers_chop":
        camp.dispatch_workers_to_chop()
    elif action == "train_worker":
        camp.train_unit("worker")
    elif action == "train_warrior":
        camp.train_unit("warrior")


def on_mouse_button(win, button, action, mods):
    global box_selecting, box_start, box_end, box_additive, placing_mode
    if flying_mode:
        return
    win_size = glfw.get_window_size(win)
    if button == glfw.MOUSE_BUTTON_LEFT:
        if mouse_captured:
            return
        xpos, ypos = glfw.get_cursor_pos(win)
        if action == glfw.PRESS:
            menu_hit = hit_wood_menu_button(win_size, xpos, ypos, menu_open=menu_open)
            if menu_hit is not None:
                handle_menu_action(menu_hit)
                return
            if over_wood_menu(xpos, ypos, menu_open):
                return
        if placing_mode is not None:
            if action == glfw.PRESS:
                hit = intersect_ray_terrain(*ray_from_screen(cam_pos, yaw, pitch, win_size, xpos, ypos))
                if hit and only_workers_selected(camp) and camp.place_structure(placing_mode, *hit):
                    placing_mode = None
                else:
                    print("Cannot build there (check space, wood and selected workers).")
            return
        if action == glfw.PRESS:
            box_selecting = True
            box_start = box_end = (xpos, ypos)
            box_additive = (mods & glfw.MOD_CONTROL) != 0
        elif action == glfw.RELEASE and box_selecting:
            box_selecting = False
            box_end = (xpos, ypos)
            if math.hypot(box_end[0] - box_start[0], box_end[1] - box_start[1]) >= BOX_SELECT_MIN_DRAG:
                select_in_box_mvp(
                    camp, camp.towers, current_mvp, win_size, CAMP_ORIGIN,
                    box_start[0], box_start[1], box_end[0], box_end[1],
                    additive=box_additive,
                )
            else:
                origin, ray_dir = ray_from_screen(cam_pos, yaw, pitch, win_size, xpos, ypos)
                pick_single_entity_ray(camp, camp.towers, origin, ray_dir, CAMP_ORIGIN, additive=box_additive)
                if (mods & glfw.MOD_SHIFT) != 0:
                    engage_mouse_look(win)
            print("Selected:", format_selection_log(camp))
    elif button == glfw.MOUSE_BUTTON_RIGHT and action == glfw.PRESS:
        if placing_mode is not None:
            placing_mode = None
            print("Construction cancelled")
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
    global save_requested, use_center_warp, placing_mode, box_selecting, menu_open, paused
    if action != glfw.PRESS:
        return
    if key == MENU_TOGGLE_KEY:
        menu_open = not menu_open
    elif key == FLY_TOGGLE_KEY:
        set_flying_mode(win, not flying_mode)
    elif key == BARRACKS_PLACE_KEY and not flying_mode and not mouse_captured:
        if placing_mode == "barracks":
            placing_mode = None
        else:
            _begin_build_mode("barracks")
    elif key == TOWER_PLACE_KEY and not flying_mode and not mouse_captured:
        if placing_mode == "tower":
            placing_mode = None
        else:
            _begin_build_mode("tower")
    elif key == glfw.KEY_ESCAPE:
        if placing_mode is not None:
            placing_mode = None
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
        origin, ray_dir = ray_from_screen(cam_pos, yaw, pitch, glfw.get_window_size(win), cx, cy)
        pick_single_entity_ray(camp, camp.towers, origin, ray_dir, CAMP_ORIGIN, additive=(mods & glfw.MOD_CONTROL) != 0)
    elif key == glfw.KEY_C and not flying_mode:
        clear_all_selection(camp)
    elif key == glfw.KEY_X:
        camp.stop_selected()
    elif key == glfw.KEY_O:
        paused = not paused
    elif key == glfw.KEY_ENTER and camp.state != "playing":
        camp.reset()
        clear_all_selection(camp)
        placing_mode = None
    elif key == glfw.KEY_P:
        save_requested = True


glfw.set_mouse_button_callback(window, on_mouse_button)
glfw.set_cursor_pos_callback(window, on_cursor_pos)
glfw.set_key_callback(window, on_key)


def save_screenshot(width, height, path):
    glPixelStorei(GL_PACK_ALIGNMENT, 1)
    pixels = glReadPixels(0, 0, width, height, GL_RGBA, GL_UNSIGNED_BYTE)
    image = Image.frombytes("RGBA", (width, height), pixels).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    image.convert("RGB").save(path)
    print("Saved:", path)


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
    for loc, off in ((pos_loc, 0), (norm_loc, 12), (col_loc, 24)):
        if loc >= 0:
            glEnableVertexAttribArray(loc)
            glVertexAttribPointer(loc, 3, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(off))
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
glBufferData(GL_ARRAY_BUFFER, struct.pack("<%sf" % len(tree_vertices), *tree_vertices), GL_STATIC_DRAW)

land_verts, water_cells = build_terrain_parts()
land_vertex_count = len(land_verts) // 9
land_vbo = glGenBuffers(1)
glBindBuffer(GL_ARRAY_BUFFER, land_vbo)
glBufferData(GL_ARRAY_BUFFER, struct.pack("<%sf" % len(land_verts), *land_verts), GL_STATIC_DRAW)

water_vbo = glGenBuffers(1)
camp_vbo = glGenBuffers(1)
last_water_t = last_camp_t = -1.0
water_vertex_count = camp_vertex_count = 0

unit_vbo = glGenBuffers(1)
building_vbo = glGenBuffers(1)
barracks_mesh_cache = {}
last_barracks_grade_t = -1.0

fire_vbo = glGenBuffers(1)
selection_vbo = glGenBuffers(1)
ghost_vbo = glGenBuffers(1)

glEnable(GL_DEPTH_TEST)
glDisable(GL_CULL_FACE)
glClearColor(0.72, 0.84, 0.92, 1.0)

start_time = last_time = glfw.get_time()

while not glfw.window_should_close(window):
    now = glfw.get_time()
    dt = min(now - last_time, 0.1)
    elapsed = now - start_time
    last_time = now
    glfw.poll_events()

    front, right, _up = camera_basis(yaw, pitch, world_up)
    flat_front = unit((math.cos(math.radians(yaw)), 0.0, math.sin(math.radians(yaw))))
    sprint = 2.0 if glfw.get_key(window, glfw.KEY_LEFT_SHIFT) == glfw.PRESS else 1.0
    speed = (fly_speed if flying_mode else move_speed) * sprint
    move_dir = front if flying_mode else flat_front

    for key, vec, sign in (
        (glfw.KEY_W, move_dir, 1.0),
        (glfw.KEY_S, move_dir, -1.0),
        (glfw.KEY_D, right, 1.0),
        (glfw.KEY_A, right, -1.0),
    ):
        if glfw.get_key(window, key) == glfw.PRESS:
            cam_pos = [cam_pos[i] + vec[i] * speed * dt * sign for i in range(3)]
    if glfw.get_key(window, glfw.KEY_SPACE) == glfw.PRESS or glfw.get_key(window, glfw.KEY_E) == glfw.PRESS:
        cam_pos[1] += speed * dt
    if glfw.get_key(window, glfw.KEY_Q) == glfw.PRESS:
        cam_pos[1] -= speed * dt

    cam_pos[0] = max(-30.0, min(30.0, cam_pos[0]))
    cam_pos[1] = max(1.5, min(40.0, cam_pos[1]))
    cam_pos[2] = max(-30.0, min(30.0, cam_pos[2]))

    tree_break_prog = update_game(camp, 0.0 if paused else dt)
    win_size = glfw.get_window_size(window)
    camp.update_hover(mouse_captured or flying_mode or (placing_mode is not None), cam_pos, yaw, pitch, win_size)

    fb_w, fb_h = glfw.get_framebuffer_size(window)
    fb_w, fb_h = max(1, fb_w), max(1, fb_h)
    view = look_at(tuple(cam_pos), add(tuple(cam_pos), front), world_up)
    projection = perspective(math.radians(42), fb_w / fb_h, 0.1, 100.0)
    current_mvp = matmul(projection, view)

    glUniformMatrix4fv(mvp_loc, 1, GL_FALSE, (ctypes.c_float * 16)(*current_mvp))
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

    camp_team = "player"
    if elapsed - last_camp_t >= 0.08:
        last_camp_t = elapsed
        camp_verts = apply_building_trim_team_color(
            build_camp(origin=CAMP_ORIGIN, yaw=CAMP_YAW, t=elapsed),
            team=camp_team,
            kind="camp",
            strength=0.35,
        )
        camp_vertex_count = len(camp_verts) // 9
        if camp_vertex_count > 0:
            glBindBuffer(GL_ARRAY_BUFFER, camp_vbo)
            glBufferData(GL_ARRAY_BUFFER, struct.pack("<%sf" % len(camp_verts), *camp_verts), GL_DYNAMIC_DRAW)
    draw_vbo(camp_vbo, camp_vertex_count)

    for i, tr in enumerate(camp.trees):
        if not tr.visible:
            continue
        fall_deg = ease_out_cubic(tree_break_prog[i]) * 88.0 if tr.breaking else 0.0
        scale = 1.0 - 0.35 * (tree_break_prog[i] ** 2) if tr.breaking else 1.0
        set_model_matrix(make_tree_model_matrix(tr.origin, fall_angle_deg=fall_deg, fall_yaw_deg=tr.fall_yaw, scale=scale))
        draw_vbo(tree_vbo, tree_vertex_count)

    set_model_matrix(MAT4_IDENTITY)

    selection_verts = []

    def ring(x, z, radius):
        selection_verts.extend(build_selection_circle((x, z), radius=radius, y=max(0.0, terrain_height(x, z)) + 0.08))

    unit_verts = []
    for u in camp.units + camp.enemies:
        if u.role == "worker":
            if not u.alive:
                continue
            raw = build_worker(make_worker_pose(u, elapsed, moving=u.moving, gather=u.progress))
        else:
            pose = make_warrior_pose(u, elapsed, moving=u.moving, attack=u.progress)
            pose.death = min(1.0, u.dead_time / 0.7)
            raw = build_warrior(pose)
        unit_verts.extend(apply_unit_dress_team_color(raw, team=u.team, base_y=u.pos[1] - 1.0))
    bind_and_draw(unit_vbo, unit_verts)
    for u in camp.selected_units:
        ring(u.pos[0], u.pos[2], 0.75)

    if elapsed - last_barracks_grade_t >= 0.08:
        last_barracks_grade_t = elapsed
        barracks_mesh_cache.clear()

    for i, b in enumerate(camp.barracks_list):
        if not b.visible:
            continue
        key = (b.origin, b.state)
        if key not in barracks_mesh_cache:
            graded = apply_building_trim_team_color(
                build_barracks(origin=b.origin, yaw=BARRACKS_YAW, t=elapsed), base_y=b.origin[1])
            if b.state == "under_construction":
                graded = dim_vertices(graded, factor=0.58)
            barracks_mesh_cache[key] = graded
        bind_and_draw(building_vbo, barracks_mesh_cache[key])
        if i in camp.selected_barracks_indices:
            ring(b.origin[0], b.origin[2], b.radius + 0.35)
        if b.burning:
            bind_and_draw(fire_vbo, build_barracks_damage_fire(b.origin, BARRACKS_YAW, elapsed, b.hp / b.max_hp))

    for i, tw in enumerate(camp.towers):
        mesh = apply_building_trim_team_color(
            build_guard_tower(origin=tw.origin, t=elapsed), kind="tower", strength=0.45, base_y=tw.origin[1])
        bind_and_draw(building_vbo, mesh)
        if i in camp.selected_tower_indices:
            ring(tw.origin[0], tw.origin[2], tw.radius + 0.25)

    arrow_verts = []
    for a, b, _ in camp.arrows:
        for p in ((a[0], a[1] + 0.07, a[2]), (a[0], a[1] - 0.07, a[2]), b):
            arrow_verts.extend((*p, 0.0, 1.0, 0.0, 1.0, 0.9, 0.55))
    bind_and_draw(fire_vbo, arrow_verts)

    if camp.selected_camp:
        selection_verts.extend(build_selection_circle((CAMP_ORIGIN[0], CAMP_ORIGIN[2]), radius=CAMP_OBSTACLE_RADIUS + 0.35, y=0.3))
    for i, tr in enumerate(camp.trees):
        if tr.visible and i in camp.selected_tree_indices:
            selection_verts.extend(build_selection_circle((tr.origin[0], tr.origin[2]), radius=1.25))
    if selection_verts:
        bind_and_draw(selection_vbo, selection_verts)

    if placing_mode is not None and not flying_mode and not mouse_captured:
        origin, ray_dir = ray_from_screen(cam_pos, yaw, pitch, win_size, camp.cursor_pos[0], camp.cursor_pos[1])
        hit_xz = intersect_ray_terrain(origin, ray_dir)
        if hit_xz is not None:
            gx, gz = hit_xz
            gy = max(0.0, terrain_height(gx, gz))
            if placing_mode == "barracks":
                rad, cost = camp.barracks_radius, camp.BARRACKS_COST
                ghost = build_barracks(origin=(gx, gy, gz), yaw=BARRACKS_YAW, t=elapsed)
            else:
                rad, cost = GUARD_TOWER_RADIUS, camp.TOWER_COST
                ghost = build_guard_tower(origin=(gx, gy, gz), t=elapsed)
            valid = only_workers_selected(camp) and camp.wood >= cost and camp.can_place(gx, gz, rad)
            bind_and_draw(selection_vbo, build_ghost_marker((gx, gz), radius=rad, valid=valid, y=gy + 0.1))
            bind_and_draw(ghost_vbo, dim_vertices(ghost, factor=0.45))

    bars = []
    things = [(u.pos[0], u.pos[1] + 1.25, u.pos[2], u.hp / u.max_hp, u.team == "enemy")
              for u in camp.units + camp.enemies if u.alive and (u.hp < u.max_hp or u.team == "enemy")]
    things += [(b.origin[0], b.origin[1] + 3.0, b.origin[2], b.hp / b.max_hp, False)
               for b in camp.barracks_list if b.visible and b.hp < b.max_hp]
    for x, y, z, ratio, enemy in things:
        screen = project_mvp_to_screen(current_mvp, (x, y, z), win_size)
        if screen:
            bars.append((screen[0], screen[1], ratio, enemy))
    draw_health_bars(win_size, bars, program)

    next_wave = f"next raid: {int(camp.wave_timer)}" if camp.wave < FINAL_WAVE else "final raid!"
    draw_status(win_size, [f"raid {camp.wave}/{FINAL_WAVE}", next_wave, f"camp hp: {int(camp.camp_hp)}"], program)
    if camp.state != "playing":
        title = "victory! the camp stands" if camp.state == "won" else "the camp has fallen"
        draw_status(win_size, [title, "press enter to play again"], program, centered=True)
    elif paused:
        draw_status(win_size, ["paused (o)"], program, centered=True)

    if not flying_mode and not mouse_captured:
        draw_wood_menu(
            win_size=win_size, wood=camp.wood, tower_cost=camp.TOWER_COST,
            barracks_cost=camp.BARRACKS_COST, worker_cost=camp.WORKER_COST, warrior_cost=camp.WARRIOR_COST,
            worker_count=camp.worker_count, warrior_count=camp.warrior_count,
            selected_workers=camp.selected_worker_count, selected_barracks=camp.selected_barracks_count,
            menu_open=menu_open, shader_program=program,
        )
        if placing_mode == "barracks":
            draw_info_panel(win_size, camp.cursor_pos[0], camp.cursor_pos[1], ["new barracks", f"cost: {camp.BARRACKS_COST}w", "rmb: cancel"], program)
        elif placing_mode == "tower":
            draw_info_panel(win_size, camp.cursor_pos[0], camp.cursor_pos[1], ["guard tower", f"cost: {camp.TOWER_COST}w", "rmb: cancel"], program)
        elif camp.hover_mode is not None:
            draw_tooltip_action(camp.hover_mode, win_size, camp.cursor_pos[0], camp.cursor_pos[1], program)
        elif not box_selecting and not over_wood_menu(*camp.cursor_pos, menu_open):
            lines = camp.inspect_lines(cam_pos, yaw, pitch, win_size)
            if lines:
                draw_info_panel(win_size, camp.cursor_pos[0], camp.cursor_pos[1], lines, program)
        if box_selecting:
            draw_selection_box(win_size, box_start, box_end, program)

    if save_requested:
        save_screenshot(fb_w, fb_h, OUTPUT)
        save_requested = False

    glfw.swap_buffers(window)

buffers = [land_vbo, water_vbo, camp_vbo, tree_vbo, fire_vbo, selection_vbo, ghost_vbo, unit_vbo, building_vbo]
glDeleteBuffers(len(buffers), buffers)
glDeleteProgram(program)
glfw.destroy_window(window)
glfw.terminate()
