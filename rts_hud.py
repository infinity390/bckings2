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
SELECTION_GREEN = (0.12, 0.95, 0.25)

FONT_5X7 = {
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
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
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

    glColor4f(0.07, 0.08, 0.10, 0.90)
    glBegin(GL_QUADS)
    for x, y in ((bx, by), (bx + box_w, by), (bx + box_w, by + box_h), (bx, by + box_h)):
        glVertex2f(x, y)
    glEnd()

    glColor4f(*border_rgba)
    glLineWidth(1.5)
    glBegin(GL_LINE_LOOP)
    for x, y in ((bx, by), (bx + box_w, by), (bx + box_w, by + box_h), (bx, by + box_h)):
        glVertex2f(x, y)
    glEnd()

    glColor4f(0.96, 0.95, 0.90, 1.0)
    glBegin(GL_QUADS)
    for row_i, text in enumerate(lines):
        gy = by + pad_y + row_i * line_h
        for idx, ch in enumerate(text.lower()):
            rows = FONT_5X7.get(ch)
            if not rows:
                continue
            gx = bx + pad_x + idx * advance
            for r, bits in enumerate(rows):
                for c, bit in enumerate(bits):
                    if bit == "1":
                        px, py = gx + c * pixel, gy + r * pixel
                        for x, y in ((px, py), (px + pixel, py), (px + pixel, py + pixel), (px, py + pixel)):
                            glVertex2f(x, y)
    glEnd()

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glDisable(GL_BLEND)
    glEnable(GL_DEPTH_TEST)
    glUseProgram(shader_program)


def draw_tooltip_attack(win_size, xpos, ypos, shader_program):
    _draw_2d_box(["attack"], win_size, xpos, ypos, (0.95, 0.35, 0.25, 0.95), shader_program)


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

    glColor4f(0.12, 0.95, 0.25, 0.16)
    glBegin(GL_QUADS)
    for x, y in ((left, top), (right, top), (right, bottom), (left, bottom)):
        glVertex2f(x, y)
    glEnd()

    glColor4f(*SELECTION_GREEN, 0.95)
    glLineWidth(1.5)
    glBegin(GL_LINE_LOOP)
    for x, y in ((left, top), (right, top), (right, bottom), (left, bottom)):
        glVertex2f(x, y)
    glEnd()

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glDisable(GL_BLEND)
    glEnable(GL_DEPTH_TEST)
    glUseProgram(shader_program)
