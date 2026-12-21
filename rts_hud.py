import math

from OpenGL.GL import (
    GL_BLEND,
    GL_DEPTH_TEST,
    GL_LINE_LOOP,
    GL_MODELVIEW,
    GL_ONE_MINUS_SRC_ALPHA,
    GL_PROJECTION,
    GL_QUADS,
    GL_SRC_ALPHA,
    glBegin,
    glBlendFunc,
    glColor4f,
    glDisable,
    glEnable,
    glEnd,
    glLineWidth,
    glLoadIdentity,
    glMatrixMode,
    glOrtho,
    glPopMatrix,
    glPushMatrix,
    glUseProgram,
    glVertex2f,
)

PI = math.pi
MENU_HEIGHT = 298.0
SELECTION_GREEN = (0.12, 0.95, 0.25)

FONT_5X7 = {
    "|": ["00100"] * 7,
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    "a": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "b": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "c": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "d": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "e": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "f": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "g": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "h": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "i": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "j": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "k": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "l": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "m": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "n": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "o": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "p": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "r": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "s": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "t": ["11111", "00100", "00100", "00100", "00100", "00100", "00110"],
    "u": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "v": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "w": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "x": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10011", "10101", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    ":": ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    "/": ["00001", "00010", "00100", "00100", "01000", "10000", "00000"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "+": ["00000", "00100", "00100", "11111", "00100", "00100", "00000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    "(": ["00010", "00100", "01000", "01000", "01000", "00100", "00010"],
    ")": ["01000", "00100", "00010", "00010", "00010", "00100", "01000"],
}


def build_selection_circle(center_xz, radius=0.95, segments=48, y=0.06):
    cx, cz = center_xz
    verts = []
    normal = (0.0, 1.0, 0.0)
    r_inner, r_outer = radius - 0.06, radius + 0.06

    for i in range(segments):
        a0 = 2.0 * PI * i / segments
        a1 = 2.0 * PI * (i + 1) / segments
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        p0 = (cx + r_inner * c0, y, cz + r_inner * s0)
        p1 = (cx + r_outer * c0, y, cz + r_outer * s0)
        p2 = (cx + r_outer * c1, y, cz + r_outer * s1)
        p3 = (cx + r_inner * c1, y, cz + r_inner * s1)
        for tri in ((p0, p1, p2), (p0, p2, p3)):
            for p in tri:
                verts.extend((*p, *normal, *SELECTION_GREEN))
    return verts


def build_ghost_marker(center_xz, radius=2.55, valid=True, segments=48, y=0.08):
    cx, cz = center_xz
    verts = []
    normal = (0.0, 1.0, 0.0)
    r_inner, r_outer = radius - 0.10, radius + 0.10
    tint = (0.18, 0.72, 0.35) if valid else (0.85, 0.25, 0.20)

    for i in range(segments):
        a0 = 2.0 * PI * i / segments
        a1 = 2.0 * PI * (i + 1) / segments
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        p0 = (cx + r_inner * c0, y, cz + r_inner * s0)
        p1 = (cx + r_outer * c0, y, cz + r_outer * s0)
        p2 = (cx + r_outer * c1, y, cz + r_outer * s1)
        p3 = (cx + r_inner * c1, y, cz + r_inner * s1)
        for tri in ((p0, p1, p2), (p0, p2, p3)):
            for p in tri:
                verts.extend((*p, *normal, *tint))
    return verts


def _draw_text_at(text, x, y, pixel=2.0, color=(0.96, 0.95, 0.90, 1.0)):
    advance = 6 * pixel
    glColor4f(*color)
    glBegin(GL_QUADS)
    for idx, ch in enumerate(text.lower()):
        rows = FONT_5X7.get(ch)
        if not rows:
            continue
        gx = x + idx * advance
        for r, bits in enumerate(rows):
            for c, bit in enumerate(bits):
                if bit == "1":
                    px, py = gx + c * pixel, y + r * pixel
                    glVertex2f(px, py)
                    glVertex2f(px + pixel, py)
                    glVertex2f(px + pixel, py + pixel)
                    glVertex2f(px, py + pixel)
    glEnd()


def _draw_rect(x, y, w, h, bg_rgba, border_rgba=None):
    glColor4f(*bg_rgba)
    glBegin(GL_QUADS)
    glVertex2f(x, y)
    glVertex2f(x + w, y)
    glVertex2f(x + w, y + h)
    glVertex2f(x, y + h)
    glEnd()
    if border_rgba is not None:
        glColor4f(*border_rgba)
        glLineWidth(1.5)
        glBegin(GL_LINE_LOOP)
        glVertex2f(x, y)
        glVertex2f(x + w, y)
        glVertex2f(x + w, y + h)
        glVertex2f(x, y + h)
        glEnd()


def _draw_2d_box(lines, win_size, xpos, ypos, border_rgba, shader_program):
    if not lines:
        return
    win_w, win_h = max(1, win_size[0]), max(1, win_size[1])
    pixel = 2.0
    advance = 6 * pixel
    line_h = 7 * pixel + 4.0
    pad_x, pad_y = 7.0, 5.0

    max_chars = max(len(s) for s in lines)
    box_w = max_chars * advance - pixel + pad_x * 2.0
    box_h = len(lines) * line_h - 4.0 + pad_y * 2.0
    bx = min(win_w - box_w - 6.0, max(6.0, xpos + 14.0))
    by = min(win_h - box_h - 6.0, max(6.0, ypos + 14.0))

    glUseProgram(0)
    glDisable(GL_DEPTH_TEST)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    glOrtho(0.0, float(win_w), float(win_h), 0.0, -1.0, 1.0)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    _draw_rect(bx, by, box_w, box_h, (0.07, 0.08, 0.10, 0.90), border_rgba)
    for row_i, text in enumerate(lines):
        _draw_text_at(text, bx + pad_x, by + pad_y + row_i * line_h, pixel=pixel)

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glDisable(GL_BLEND)
    glEnable(GL_DEPTH_TEST)
    glUseProgram(shader_program)


def draw_tooltip_action(text, win_size, xpos, ypos, shader_program):
    border = (0.95, 0.35, 0.25, 0.95) if text == "attack" else (0.35, 0.85, 0.45, 0.95)
    _draw_2d_box([text], win_size, xpos, ypos, border, shader_program)


def draw_tooltip_attack(win_size, xpos, ypos, shader_program):
    draw_tooltip_action("attack", win_size, xpos, ypos, shader_program)


def draw_info_panel(win_size, xpos, ypos, lines, shader_program):
    _draw_2d_box(lines, win_size, xpos, ypos, (0.85, 0.78, 0.55, 0.92), shader_program)


def draw_selection_box(win_size, start_xy, end_xy, shader_program):
    win_w, win_h = max(1, win_size[0]), max(1, win_size[1])
    x0, y0 = start_xy
    x1, y1 = end_xy
    left, right = min(x0, x1), max(x0, x1)
    top, bottom = min(y0, y1), max(y0, y1)

    glUseProgram(0)
    glDisable(GL_DEPTH_TEST)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    glOrtho(0.0, float(win_w), float(win_h), 0.0, -1.0, 1.0)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    _draw_rect(left, top, right - left, bottom - top, (0.12, 0.95, 0.25, 0.16), (*SELECTION_GREEN, 0.95))

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glDisable(GL_BLEND)
    glEnable(GL_DEPTH_TEST)
    glUseProgram(shader_program)


def wood_menu_buttons(win_size, menu_open=True):
    buttons = [
        ("toggle_menu", 14.0, 14.0, 196.0, 32.0),
    ]
    if not menu_open:
        return buttons
    px, py, pw = 14.0, 54.0, 340.0
    row_h = 34.0
    gap = 6.0
    actions = (
        "plan_barracks",
        "dispatch_workers_build",
        "dispatch_workers_chop",
        "train_worker",
        "train_warrior",
        "plan_tower",
    )
    for i, action in enumerate(actions):
        buttons.append((action, px, py + 44.0 + i * (row_h + gap), pw, row_h))
    return buttons


def hit_wood_menu_button(win_size, xpos, ypos, menu_open=True):
    for action, x, y, w, h in wood_menu_buttons(win_size, menu_open=menu_open):
        if x <= xpos <= x + w and y <= ypos <= y + h:
            return action
    return None


def draw_wood_menu(
    win_size,
    wood,
    barracks_cost,
    tower_cost,
    worker_cost,
    warrior_cost,
    worker_count,
    warrior_count,
    selected_workers,
    selected_barracks,
    menu_open,
    shader_program,
):
    win_w, win_h = max(1, win_size[0]), max(1, win_size[1])
    glUseProgram(0)
    glDisable(GL_DEPTH_TEST)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    glOrtho(0.0, float(win_w), float(win_h), 0.0, -1.0, 1.0)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    rects = {name: (x, y, w, h) for name, x, y, w, h in wood_menu_buttons(win_size, menu_open=menu_open)}

    tx, ty, tw, th = rects["toggle_menu"]
    _draw_rect(tx, ty, tw, th, (0.09, 0.10, 0.12, 0.92), (0.82, 0.66, 0.35, 0.95))
    _draw_text_at(f"wood: {int(wood)}", tx + 10.0, ty + 9.0, pixel=2.0, color=(0.95, 0.85, 0.55, 1.0))

    if menu_open:
        px, py, pw = 14.0, 54.0, 340.0
        ph = MENU_HEIGHT - py
        _draw_rect(px, py, pw, ph, (0.06, 0.07, 0.09, 0.92), (0.72, 0.58, 0.32, 0.92))
        _draw_text_at("camp orders (tab)", px + 10.0, py + 10.0, pixel=2.0, color=(0.97, 0.94, 0.86, 1.0))
        _draw_text_at(
            f"sel w:{selected_workers} b:{selected_barracks} | tot w:{worker_count} f:{warrior_count}",
            px + 10.0,
            py + 26.0,
            pixel=1.5,
            color=(0.76, 0.82, 0.78, 1.0),
        )

        labels = {
            "plan_barracks": f"place barracks ({barracks_cost}w)",
            "dispatch_workers_build": "sel workers: build / repair",
            "dispatch_workers_chop": "sel workers: chop oak tree",
            "train_worker": f"train worker ({worker_cost}w)",
            "train_warrior": f"train warrior ({warrior_cost}w)",
            "plan_tower": f"place guard tower ({tower_cost}w)",
        }
        for key, text in labels.items():
            bx, by, bw, bh = rects[key]
            enabled = True
            if key == "plan_barracks":
                enabled = wood >= barracks_cost
            elif key in ("dispatch_workers_build", "dispatch_workers_chop"):
                enabled = selected_workers > 0
            elif key == "train_worker":
                enabled = wood >= worker_cost
            elif key == "plan_tower":
                enabled = wood >= tower_cost
            elif key == "train_warrior":
                enabled = selected_barracks > 0 and wood >= warrior_cost

            bg = (0.16, 0.20, 0.17, 0.95) if enabled else (0.19, 0.11, 0.11, 0.92)
            bd = (0.35, 0.78, 0.45, 0.92) if enabled else (0.78, 0.30, 0.28, 0.88)
            _draw_rect(bx, by, bw, bh, bg, bd)
            _draw_text_at(text, bx + 10.0, by + 11.0, pixel=2.0)

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glDisable(GL_BLEND)
    glEnable(GL_DEPTH_TEST)
    glUseProgram(shader_program)


def over_wood_menu(xpos, ypos, menu_open):
    return menu_open and 14.0 <= xpos <= 354.0 and 54.0 <= ypos <= MENU_HEIGHT


def _begin_2d(win_size):
    glUseProgram(0)
    glDisable(GL_DEPTH_TEST)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    glOrtho(0.0, float(max(1, win_size[0])), float(max(1, win_size[1])), 0.0, -1.0, 1.0)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()


def _end_2d(shader_program):
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glDisable(GL_BLEND)
    glEnable(GL_DEPTH_TEST)
    glUseProgram(shader_program)


def draw_health_bars(win_size, bars, shader_program):
    """bars: iterable of (screen_x, screen_y, ratio, is_enemy)."""
    _begin_2d(win_size)
    for x, y, ratio, enemy in bars:
        _draw_rect(x - 17, y, 34, 5, (0.05, 0.05, 0.05, 0.85))
        color = (0.95, 0.25, 0.2, 1.0) if enemy else (0.25, 0.9, 0.35, 1.0)
        _draw_rect(x - 16, y + 1, 32 * max(0.0, min(1.0, ratio)), 3, color)
    _end_2d(shader_program)


def draw_status(win_size, lines, shader_program, centered=False):
    _begin_2d(win_size)
    width = max(len(s) for s in lines) * 12 + 16
    height = len(lines) * 20 + 10
    x = (win_size[0] - width) * 0.5 if centered else win_size[0] - width - 14
    y = (win_size[1] - height) * 0.5 if centered else 14
    _draw_rect(x, y, width, height, (0.07, 0.08, 0.10, 0.90), (0.85, 0.66, 0.35, 0.95))
    for i, text in enumerate(lines):
        _draw_text_at(text, x + 8, y + 8 + i * 20)
    _end_2d(shader_program)
