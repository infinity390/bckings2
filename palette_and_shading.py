TEAM_COLORS = {
    "player": (0.16, 0.54, 0.96),   # Cobalt blue
    "enemy": (0.90, 0.22, 0.18),    # Crimson red
    "neutral": (0.88, 0.72, 0.22),  # Gold ochre
}

RICH_SHADER_VS = """#version 120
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

RICH_SHADER_FS = """#version 120
varying vec3 N;
varying vec3 C;
void main() {
    vec3 n = normalize(N);
    vec3 keyDir = normalize(vec3(-0.52, 0.78, 0.34));
    vec3 fillDir = normalize(vec3(0.65, 0.25, -0.55));
    float diff = max(dot(n, keyDir), 0.0);
    float hemi = 0.5 + 0.5 * n.y;
    vec3 ambient = mix(vec3(0.36, 0.31, 0.22), vec3(0.76, 0.87, 0.97), hemi) * 0.44;
    vec3 warmKey = vec3(1.06, 0.99, 0.88) * diff * 0.74;
    float fill = max(dot(n, fillDir), 0.0) * 0.14;
    gl_FragColor = vec4(C * (ambient + warmKey + vec3(fill)), 1.0);
}
"""


def _clamp01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def _is_unit_dress_vertex(y, r, g, b):
    if not (0.30 <= y <= 1.38):
        return False
    max_c = max(r, g, b)
    min_c = min(r, g, b)
    sat = (max_c - min_c) / max(1e-5, max_c)
    if max_c < 0.10:
        return False
    if r > 0.60 and g > 0.40 and b > 0.27 and sat < 0.44:
        return False
    return (r >= g * 0.95) and (b < max_c * 0.78) and (max_c <= 0.68)


def _is_building_trim_vertex(y, r, g, b, kind="barracks"):
    max_c = max(r, g, b)
    min_c = min(r, g, b)
    sat = (max_c - min_c) / max(1e-5, max_c)

    if kind == "camp":
        return (y >= 2.85 and max_c >= 0.30) or (sat >= 0.52 and max_c >= 0.42 and y >= 0.6)
    if kind == "tower":
        return (y >= 4.35 and max_c >= 0.28) or (y >= 6.15)
    return (y >= 2.65 and max_c >= 0.28) or (sat >= 0.55 and max_c >= 0.44 and y >= 0.6)


def apply_unit_dress_team_color(verts, team="player", strength=0.82, base_y=0.0):
    tr, tg, tb = TEAM_COLORS.get(team, TEAM_COLORS["player"])
    out = list(verts)
    inv_s = 1.0 - strength
    for i in range(0, len(out) - 8, 9):
        y = out[i + 1] - base_y
        r, g, b = out[i + 6], out[i + 7], out[i + 8]
        if _is_unit_dress_vertex(y, r, g, b):
            luma = 0.299 * r + 0.587 * g + 0.114 * b
            shade = 0.42 + 0.88 * luma
            out[i + 6] = _clamp01(r * inv_s + tr * shade * strength)
            out[i + 7] = _clamp01(g * inv_s + tg * shade * strength)
            out[i + 8] = _clamp01(b * inv_s + tb * shade * strength)
    return out


def apply_building_trim_team_color(verts, team="player", kind="barracks", strength=0.35, base_y=0.0):
    tr, tg, tb = TEAM_COLORS.get(team, TEAM_COLORS["player"])
    out = list(verts)
    inv_s = 1.0 - strength
    for i in range(0, len(out) - 8, 9):
        y = out[i + 1] - base_y
        r, g, b = out[i + 6], out[i + 7], out[i + 8]
        if _is_building_trim_vertex(y, r, g, b, kind=kind):
            luma = 0.299 * r + 0.587 * g + 0.114 * b
            shade = 0.55 + 0.65 * luma
            out[i + 6] = _clamp01(r * inv_s + tr * shade * strength)
            out[i + 7] = _clamp01(g * inv_s + tg * shade * strength)
            out[i + 8] = _clamp01(b * inv_s + tb * shade * strength)
    return out
