import math, struct, ctypes, sys, types
import glfw
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
from PIL import Image
import arena_building as campus
import weapons as W
import hills
import sea
import forest
import tower
import mjolnir
import ice
import airport
from car import Car, build_car, build_wheel, WHEELS
from oak import build_oak_tree, OakMeshBuilder
from aircraft import Aircraft, build_airframe, build_propeller, build_airfield, basis
from human import update_girl_behavior, Human, girl_init
from human.girl2 import AthleticGirl
from record import ScreenRecorder

VS = """#version 120
attribute vec3 position, normal, color;
uniform mat4 mvp, light, model;
uniform vec3 offset;
varying vec3 n, c, p;
varying vec4 s;
void main(){
  vec4 w = model * vec4(position + offset, 1.0);
  n = mat3(model) * normal;
  c = color;
  p = w.xyz;
  s = light * w;
  gl_Position = mvp * w;
}"""

FS = """#version 120
varying vec3 n, c, p; varying vec4 s;
uniform vec3 eye; uniform sampler2D shadow; uniform float gloss; uniform float time;
float hash(vec2 v){ return fract(sin(dot(v, vec2(12.9898,78.233)))*43758.5453); }
float noise(vec2 v){ vec2 i=floor(v), f=fract(v); f=f*f*(3.0-2.0*f);
  return mix(mix(hash(i),hash(i+vec2(1,0)),f.x), mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x), f.y); }
void main(){
  vec3 N = normalize(n), sun = normalize(vec3(0.35,0.8,0.5));
  bool under = eye.y < -0.38;
  if (under && (gloss < 0.0 || gloss > 1.5)) {
    float rip = noise(p.xz*0.5 + time) * noise(p.xz*1.3 - time*0.7);
    gl_FragColor = vec4(vec3(0.02,0.2,0.32) + (gloss > 1.5 ? vec3(0.5,0.7,0.7)*rip : vec3(0.0)), 1.0);
    return;
  }
  if (gloss < 0.0) {                       // sky, clouds and sun
    vec3 d = normalize(p-eye);
    vec3 sky = mix(vec3(0.74,0.84,0.93), vec3(0.22,0.45,0.82), pow(max(d.y,0.0),0.6));
    vec2 q2 = d.xz/(d.y+0.12)*1.6;
    float cl = noise(q2)*0.55 + noise(q2*2.7)*0.3 + noise(q2*7.0)*0.15;
    sky = mix(sky, vec3(0.98), smoothstep(0.52,0.78,cl)*smoothstep(0.02,0.2,d.y));
    gl_FragColor = vec4(sky + vec3(1.0,0.85,0.6)*pow(max(dot(d,sun),0.0),600.0), 1.0);
    return;
  }
  if (dot(N, eye-p) < 0.0) N = -N;
  if (gloss > 1.5) {                       // moving water
    vec2 w = p.xz;
    float a = noise(w*0.35 + vec2(time*0.5, time*0.2)), b = noise(w*0.9 - vec2(time*0.3, time*0.7));
    N = normalize(vec3((a-0.5)*0.5 + (b-0.5)*0.3, 1.0, (b-0.5)*0.5 - (a-0.5)*0.2));
    vec3 E = normalize(eye-p);
    float fres = pow(1.0-max(dot(N,E),0.0), 3.0);
    vec3 water = mix(c*(0.8+0.5*a), vec3(0.6,0.75,0.92), fres);
    water += vec3(1.0,0.9,0.7)*pow(max(dot(reflect(-sun,N),E),0.0),120.0);
    float f2 = clamp((distance(eye,p)-60.0)/280.0, 0.0, 0.7);
    gl_FragColor = vec4(mix(water, vec3(0.74,0.84,0.93), f2), 1.0);
    return;
  }
  vec3 q = s.xyz/s.w*0.5+0.5;
  float lit = 0.0;
  for (int i=0;i<2;i++) for (int j=0;j<2;j++)
    lit += q.z-0.0015 < texture2D(shadow, q.xy+(vec2(i,j)-0.5)/2048.0).r ? 0.25 : 0.0;
  if (q.x<0.0||q.x>1.0||q.y<0.0||q.y>1.0) lit = 1.0;
  vec3 amb = mix(vec3(0.55,0.50,0.46), vec3(0.66,0.70,0.78), N.y*0.5+0.5);
  vec3 col = c*(amb + vec3(0.55,0.49,0.38)*max(dot(N,sun),0.0)*lit);
  col *= 0.95 + 0.1*hash(floor(p.xz*9.0)+floor(p.y*9.0));
  if (N.y > 0.9 && abs(c.r-0.66) < 0.01) {
    vec2 g = fract(p.xz/0.6);
    if (g.x < 0.025 || g.y < 0.025) col *= 0.75;
  }
  col *= 0.9 + 0.2*noise(p.xz*0.6 + p.y*0.3);
  vec3 V = normalize(eye-p);
  col += gloss*(vec3(0.8)*pow(max(dot(reflect(-sun,N),V),0.0),48.0)*lit
               + vec3(0.14,0.2,0.3)*pow(1.0-max(dot(N,V),0.0),3.0));
  float fog = clamp((distance(eye,p)-60.0)/280.0, 0.0, 0.7);
  gl_FragColor = vec4(mix(col, vec3(0.74,0.84,0.93), fog), 1.0);
  if (under) gl_FragColor.rgb = mix(col*vec3(0.55,0.85,1.0), vec3(0.02,0.2,0.32), clamp(distance(eye,p)/32.0, 0.0, 1.0));
}"""

IDENT = [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]

def perspective(fov, aspect, near, far):
    f = 1/math.tan(fov/2)
    return [f/aspect,0,0,0, 0,f,0,0, 0,0,(far+near)/(near-far),-1, 0,0,2*far*near/(near-far),0]

def look_at_basis(eye, right, up, forward):
    dot = lambda a: a[0]*eye[0] + a[1]*eye[1] + a[2]*eye[2]
    r, u, f = right, up, forward
    return [r[0],u[0],-f[0],0, r[1],u[1],-f[1],0, r[2],u[2],-f[2],0, -dot(r),-dot(u),dot(f),1]

def view_matrix(eye, yaw, pitch):
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    r, u, f = (-sy,0,cy), (-cy*sp,cp,-sy*sp), (cy*cp,sp,sy*cp)
    return look_at_basis(eye, r, u, f)

def mul(a, b):
    return [sum(a[k*4+row]*b[col*4+k] for k in range(4)) for col in range(4) for row in range(4)]

def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return [c,s,0,0, -s,c,0,0, 0,0,1,0, 0,0,0,1]

def plane_matrix(plane):
    left, up, fwd = basis(plane.yaw, plane.pitch, plane.roll)
    return [*left,0, *up,0, *fwd,0, *plane.pos,1]

def is_human_visible(h, eye, fwd, fov_rad, aspect, max_dist=70.0, radius=2.2):
    gx, gy, gz = h.position
    dx, dy, dz = gx - eye[0], (gy + 0.85) - eye[1], gz - eye[2]
    dist = math.sqrt(dx*dx + dy*dy + dz*dz)
    if dist > max_dist + radius:
        return False
    if dist <= radius:
        return True
    dir_x, dir_y, dir_z = dx / dist, dy / dist, dz / dist
    dot = dir_x * fwd[0] + dir_y * fwd[1] + dir_z * fwd[2]
    half_h = 0.5 * fov_rad
    half_w = math.atan(math.tan(half_h) * max(aspect, 1.0))
    cone_cos = math.cos(max(half_w, half_h) + math.atan2(radius, dist) + 0.2)
    return dot >= cone_cos

if not glfw.init():
    raise RuntimeError("GLFW initialization failed")
glfw.window_hint(glfw.SAMPLES, 2)
# Keep the fullscreen game running when it temporarily loses focus.
glfw.window_hint(glfw.AUTO_ICONIFY, glfw.FALSE)
BASE_TITLE = "College"
monitor = glfw.get_primary_monitor()
if monitor is None:
    glfw.terminate()
    raise RuntimeError("No primary monitor found")
mode = glfw.get_video_mode(monitor)
window = glfw.create_window(
    mode.size.width,
    mode.size.height,
    BASE_TITLE,
    monitor,
    None,
)
if not window:
    glfw.terminate()
    raise RuntimeError("Fullscreen window creation failed")
glfw.make_context_current(window)
glfw.swap_interval(1)
program = compileProgram(compileShader(VS, GL_VERTEX_SHADER), compileShader(FS, GL_FRAGMENT_SHADER), validate=False)
glUseProgram(program)

girl = Human(position=(-28.75, 0.0, -11.8))
girl = girl_init(girl)
girl.play("squat")
girl_state = {"phase": "squat", "wave_timer": 0.0, "wp_idx": 0}

girl2 = AthleticGirl(position=(390.0, 0.0, 166.0))
girl2.heading = 180.0
girl2.play("idle")

def upload(verts):
    vbo = glGenBuffers(1)
    glBindBuffer(GL_ARRAY_BUFFER, vbo)
    glBufferData(GL_ARRAY_BUFFER, struct.pack("%sf" % len(verts), *verts), GL_STATIC_DRAW)
    return vbo, len(verts)//9

college = upload(campus.build_college())
ground = upload(campus.build_ground())
oak = upload(build_oak_tree(1.65))
gates = [upload(campus.build_gate_leaf(-4, 0)), upload(campus.build_gate_leaf(0, 4))]
girls_door = upload(campus.build_girls_door())
plane_body = upload(build_airframe())
cockpit_body = upload(build_airframe(canopy=False))
airfield = upload(build_airfield())
plane_prop = upload(build_propeller())
plane = Aircraft()

hill_mesh = upload(hills.build())
forest_mesh = upload(forest.build())
pine_meshes = [upload(forest.build_pine(i)) for i in (1, 2, 3)]
leaf_mesh = upload(forest.build_broadleaf())
tree_chunks = [(cx, cz, members, upload(low)) for cx, cz, members, low in
               forest.chunks([(x, hills.height(x, z)-.3, z, s*.8) for x, z, s in hills.PINES])]
deer_meshes = [upload(v) for v in forest.build_deer()]
tower_shell, tower_floors = tower.build()
tower_shell, tower_floors = upload(tower_shell), [upload(v) for v in tower_floors]
ice_mesh, penguin_mesh, snow_mesh = upload(ice.build()), upload(ice.build_penguin()), upload(ice.build_snow())
airport_mesh, radar_mesh = upload(airport.build()), upload(airport.build_radar())
seated = None                       # where to stand up to, while in a passenger seat
view_dir, view_pos = (0.0, 0.0, 1.0), (0.0, 0.0, 0.0)

def placed(x, y, z, yaw=0.0, s=1.0):
    c, n = math.cos(yaw)*s, math.sin(yaw)*s
    return [c,0,-n,0, 0,s,0,0, n,0,c,0, x,y,z,1]

def joint(x, y, z, a):
    c, s = math.cos(a), math.sin(a)
    return [1,0,0,0, 0,c,s,0, 0,-s,c,0, x,y,z,1]

def draw_forest():
    ex, ez = view_pos[0], view_pos[2]
    for cx, cz, members, low in tree_chunks:
        dx, dz = cx-ex, cz-ez
        dist = math.hypot(dx, dz)
        if dist > 45 and dx*view_dir[0] + dz*view_dir[2] < -20 and abs(view_dir[1]) < .5:
            continue
        if dist > 48:
            draw(low)
        else:
            for x, y, z, s, pine in members:
                mesh = pine_meshes[int(x) % 3] if pine else leaf_mesh
                draw(mesh, model=placed(x, y, z, x*7 % 6.28, s))
    body, doe, stag, upper, lower = deer_meshes
    for d in forest.DEER:
        if math.hypot(d.x-ex, d.z-ez) > 140:
            continue
        run = min(1.0, d.speed/5)
        root = placed(d.x, 1.12 + abs(math.sin(d.phase))*.14*run, d.z, math.pi/2-d.heading)
        if d.down > 0:                  # lying on its side
            root = mul(placed(d.x, .35, d.z, math.pi/2-d.heading), rot_z(1.45))
        draw(body, model=root)
        nod = math.sin(glfw.get_time()*5 + d.x)*.07 if d.state == "graze" else 0.0
        draw(stag if d.stag else doe, model=mul(root, joint(0, .14, .52, d.neck*1.55 + nod)))
        for i, (lx, lz) in enumerate(((-.17,.45), (.17,.45), (-.17,-.48), (.17,-.48))):
            step = d.phase + (0, math.pi, math.pi, 0)[i]
            if d.speed > 3:
                step = d.phase + (0 if i < 2 else 2.2)
            moving = min(1.0, d.speed)
            hip = mul(root, joint(lx, -.08, lz, math.sin(step)*(.4+.4*run)*moving))
            draw(upper, model=hip)
            bend = max(0.0, math.cos(step))*(.7+.6*run)*moving
            draw(lower, model=mul(hip, joint(0, -.49, 0, bend)))

swimming, depth = False, 0.0
sea_mesh, water_mesh = upload(sea.build()), upload(sea.build_water())
ship_mesh, gangway_mesh, wake_mesh = upload(sea.build_ship()), upload(sea.build_gangway()), upload(sea.build_wake())
ship = sea.SHIP
car_mesh, wheel_mesh, car = upload(build_car()), upload(build_wheel()), Car()

def draw_car():
    left, up, fwd = basis(car.yaw, car.pitch, car.roll)
    body = frame_matrix((car.x, car.y, car.z), left, up, fwd)
    glUniform1f(gloss_loc, 1.0)
    draw(car_mesh, model=body)
    for i, (wx, wz) in enumerate(WHEELS):
        c, s = math.cos(-car.steer if i < 2 else 0), math.sin(-car.steer if i < 2 else 0)
        a, b = math.cos(car.spin), math.sin(car.spin)
        turn = [c,0,-s,0, 0,1,0,0, s,0,c,0, wx,.42,wz,1]
        draw(wheel_mesh, model=mul(body, mul(turn, [1,0,0,0, 0,a,b,0, 0,-b,a,0, 0,0,0,1])))

sky_mesh = upload(hills.build_sky())
flash_mesh = upload(W.build_flash())

class FarOak(OakMeshBuilder):
    def leaf(self, pos, direction, size):
        self.leaf_index += 1
        if self.leaf_index % 4 == 0:
            x, y, z = pos
            self.quad((x-.3,y,z), (x,y+.25,z-.1), (x+.3,y,z), (x,y-.1,z+.3), self.leaf_colors[self.leaf_index//4 % 5])
    def cylinder(self, start, end, r1, r2, color, sides=10):
        super().cylinder(start, end, r1, r2, color, 4)

far = FarOak(1.65)
far.cylinder((0,0,0), (0,3.8,0), .23, .12, far.bark)
for k in range(8):
    far.grow((0, 1.8+k%3*.65, 0), (math.cos(k*.785)*.82, .57, math.sin(k*.785)*.82), 1.5, .09, 3)
far_oak = upload(far.vertices)
gun_meshes = {k: upload(W.build_gun(k)) for k in W.GUNS}
beam = upload(W.build_dot())
hammer_mesh = upload(mjolnir.build_hammer())
guns = W.Weapons()

def frame_matrix(pos, right, up, fwd, sx=1, sy=1, sz=1):
    return [*(v*sx for v in right),0, *(v*sy for v in up),0, *(v*sz for v in fwd),0, *pos,1]

def moved(x, y, z):
    return [1,0,0,0, 0,1,0,0, 0,0,1,0, x,y,z,1]

locs = [glGetAttribLocation(program, n) for n in ("position", "normal", "color")]
mvp_loc, light_loc, model_loc, off_loc, eye_loc = [
    glGetUniformLocation(program, n) for n in ("mvp", "light", "model", "offset", "eye")
]
gloss_loc = glGetUniformLocation(program, "gloss")
time_loc = glGetUniformLocation(program, "time")

def matrix(loc, m):
    glUniformMatrix4fv(loc, 1, GL_FALSE, (ctypes.c_float*16)(*m))

def draw(mesh, offset=(0, 0, 0), model=IDENT):
    vbo, count = mesh
    matrix(model_loc, model)
    glUniform3f(off_loc, *offset)
    glBindBuffer(GL_ARRAY_BUFFER, vbo)
    for i, loc in enumerate(locs):
        if loc >= 0:
            glEnableVertexAttribArray(loc)
            glVertexAttribPointer(loc, 3, GL_FLOAT, False, 36, ctypes.c_void_p(i*12))
    glDrawArrays(GL_TRIANGLES, 0, count)

LIGHT0_POS = (ctypes.c_float * 4)(0.35, 0.8, 0.5, 0.0)
LIGHT0_DIFF = (ctypes.c_float * 4)(0.85, 0.82, 0.78, 1.0)
LIGHT0_AMB = (ctypes.c_float * 4)(0.35, 0.35, 0.35, 1.0)
MODEL_AMB = (ctypes.c_float * 4)(0.45, 0.45, 0.45, 1.0)

def draw_human(h, proj_m, view_m):
    glUseProgram(0)
    for loc in locs:
        if loc >= 0:
            glDisableVertexAttribArray(loc)
    glBindBuffer(GL_ARRAY_BUFFER, 0)
    glDisable(GL_TEXTURE_2D)
    glEnable(GL_LIGHTING)
    glEnable(GL_LIGHT0)
    glEnable(GL_NORMALIZE)
    glLightModelfv(GL_LIGHT_MODEL_AMBIENT, MODEL_AMB)
    glLightModeli(GL_LIGHT_MODEL_TWO_SIDE, GL_TRUE)
    glLightfv(GL_LIGHT0, GL_POSITION, LIGHT0_POS)
    glLightfv(GL_LIGHT0, GL_DIFFUSE, LIGHT0_DIFF)
    glLightfv(GL_LIGHT0, GL_AMBIENT, LIGHT0_AMB)
    glEnable(GL_COLOR_MATERIAL)
    glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadMatrixf((ctypes.c_float * 16)(*proj_m))
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadMatrixf((ctypes.c_float * 16)(*view_m))
    h.draw()
    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glDisable(GL_COLOR_MATERIAL)
    glDisable(GL_LIGHTING)
    glDisable(GL_NORMALIZE)
    glUseProgram(program)

def scene(with_plane=True):
    glUniform1f(gloss_loc, 0.0)
    draw(airfield)
    draw(ground)
    draw(college)
    draw(hill_mesh)
    draw(sea_mesh)
    draw(forest_mesh)
    draw_forest()
    draw(ice_mesh)
    t = glfw.get_time()
    if view_pos[0] < -1150:
        for i, (x, z, face) in enumerate(ice.PENGUINS):     # waddling about
            x += math.sin(t*.25+i)*2.5
            draw(penguin_mesh, model=mul(placed(x, ice.height(x, z) or .4, z, math.pi/2 if math.cos(t*.25+i) > 0 else -math.pi/2), rot_z(math.sin(t*7+i)*.12)))
    if view_pos[0] < -1420:
        for k in (0, 1):
            draw(snow_mesh, (view_pos[0], view_pos[1] - 10 + 20*k - (t*2.5 % 20), view_pos[2]))
    draw(airport_mesh)
    draw(radar_mesh, model=placed(*airport.RADAR, t*1.5))
    draw(tower_shell)
    if tower.near(view_pos[0], view_pos[2], 30):
        at = tower.level(view_pos[1] - 1.65)
        for mesh in tower_floors[max(0, at-1):at+2]:
            draw(mesh)
    glUniform1f(time_loc, glfw.get_time())
    glUniform1f(gloss_loc, 2.0)
    draw(water_mesh)
    glUniform1f(gloss_loc, 0.0)
    for tx, tz in campus.TREES:
        tree_dist = math.hypot(tx-px, tz-pz)
        if tree_dist < 150:
            draw(oak if tree_dist < 45 else far_oak, (tx, 0, tz))
    slide = campus.gate_open * 3.9
    draw(gates[0], (-slide, 0, 0))
    draw(gates[1], (slide, 0, 0))
    if with_plane:    # left out of the one-time shadow pass because it moves
        draw(girls_door, model=placed(campus.GIRLS_DOOR[0], 0, 0, campus.girls_door_swing*math.pi/2))
    if with_plane:
        draw(ship_mesh, model=ship.matrix())
        if ship.docked:
            draw(gangway_mesh)
        elif abs(ship.speed) > 1.5:
            draw(wake_mesh, model=ship.matrix())
        draw_car()
        glUniform1f(gloss_loc, 0.0)
        pm = plane_matrix(plane)
        glUniform1f(gloss_loc, 1.0)
        draw(cockpit_body if plane.occupied and not chase_cam else plane_body, model=pm)
        draw(plane_prop, offset=(0.0, 0.0, 4.35), model=mul(pm, rot_z(plane.prop_angle)))

px, pz, foot = 0.0, 52.0, 0.0
yaw, pitch = -90.0, 8.0
last_mouse, save, chase_cam = None, False, False
look_offset_yaw = 0.0
cam_yaw = 0.0

def on_key(win, key, sc, action, mods):
    global save, last_mouse, chase_cam, px, pz, foot, yaw, pitch, look_offset_yaw, eye_y, depth, swimming, seated
    if action != glfw.PRESS:
        return
    if key == glfw.KEY_P:
        save = True
    elif key == glfw.KEY_V:
        chase_cam = not chase_cam
    elif key == glfw.KEY_R and car.occupied:
        car.reset()
    elif key == glfw.KEY_R:
        plane.reset() if plane.occupied else guns.reload()
    elif key in (glfw.KEY_1, glfw.KEY_2, glfw.KEY_3):
        guns.kind = key - glfw.KEY_0
    elif key == glfw.KEY_J and not ship.occupied and ship.aboard(px, pz, foot):
        lx = max(-266, min(-244, ship.local(px, pz)[0]))
        px, pz = ship.world(lx, 99.5)
        foot = 0.0
        bx, bz = ship.world(-283, 91)
        if bx < ice.edge(bz) + 14:                       # bow is at the ice: step ashore
            px, pz = ice.edge(bz) - 4, bz
            foot, swimming = ice.height(px, pz), False
            eye_y = foot + 1.65
    elif key == glfw.KEY_G and (swimming and math.hypot(px-ship.world(-255, 91)[0], pz-ship.world(-255, 91)[1]) < 18
                                or ice.height(px, pz) is not None and not plane.occupied and math.hypot(px-ship.x, pz-ship.z) < 45
                                and math.hypot(px-plane.pos[0], pz-plane.pos[2]) >= 10):
        px, pz = ship.world(-253, 88.5)
        foot, eye_y, depth, swimming = sea.DECK, sea.DECK+1.65, 0.0, False
    elif key == glfw.KEY_G:
        if ship.occupied:
            ship.occupied, ship.speed, ship.rudder = False, 0.0, 0.0
            if math.hypot(ship.x-sea.HOME[0], ship.z-sea.HOME[1]) < 30:
                ship.dock()
            px, pz = ship.world(-253, 88.5)
            foot, eye_y = sea.DECK, sea.DECK + 1.65
            yaw, pitch = math.degrees(ship.heading), 0.0
        elif not plane.occupied and not car.occupied and ship.aboard(px, pz, foot):
            ship.occupied, chase_cam = True, True
            look_offset_yaw = 0.0
        elif car.occupied:
            if abs(car.speed) < 2:
                for side in (2.2, -2.2):
                    nx, _, nz = car.local(side, 0, 0)
                    if not campus.blocked(nx, nz, car.y):
                        car.occupied, car.speed = False, 0.0
                        px, pz, foot = nx, nz, car.y
                        yaw, pitch = math.degrees(car.yaw), 0.0
                        break
        elif not plane.occupied and math.hypot(px-car.x, pz-car.z) < 4.5 and abs(foot-car.y) < 2:
            car.occupied, chase_cam = True, True
        elif plane.occupied:
            if not plane.on_ground or plane.speed > 3:
                plane.message, plane.since_hit = "Land and stop before getting out.", 0.0
                return
            plane.occupied = False
            chase_cam = False
            look_offset_yaw = 0.0
            px, pz = plane.exit_pos()
            foot = campus.floor_height(px, pz, plane.pos[1] - .78)
            yaw, pitch = math.degrees(plane.yaw), 0.0
        elif math.hypot(px - plane.pos[0], pz - plane.pos[2]) < 10.0 and abs(foot - (plane.pos[1] - 1.28)) < 3:
            plane.occupied = True
            plane.message = ""
            chase_cam = True
            last_mouse = None
            look_offset_yaw = 0.0
    elif key == glfw.KEY_E and (seated or airport.seat_near(px, pz, foot)):
        if seated:
            (px, pz), seated = seated, None
        else:
            seated, (px, pz), yaw = (px, pz), airport.seat_near(px, pz, foot), 270.0
    elif key in (glfw.KEY_E, glfw.KEY_Q) and tower.in_lift(px, pz) and not (plane.occupied or car.occupied or ship.occupied):
        step = 1 if key == glfw.KEY_E else -1
        if mods & glfw.MOD_SHIFT:
            step *= tower.FLOORS
        foot = max(0, min(tower.FLOORS, tower.level(foot) + step))*tower.FH
        eye_y = foot + 1.65
    elif key == glfw.KEY_E and not (plane.occupied or car.occupied or ship.occupied):
        campus.toggle_girls_door(px, pz, foot)
    elif key == glfw.KEY_ESCAPE:
        # ESC always releases the mouse; it never exits or pauses recording.
        glfw.set_input_mode(win, glfw.CURSOR, glfw.CURSOR_NORMAL)
        last_mouse = None

    elif key == glfw.KEY_X:
        glfw.set_window_should_close(win, True)

clicked = False

def on_click(win, button, action, mods):
    global last_mouse, clicked
    if action != glfw.PRESS:
        return
    if glfw.get_input_mode(win, glfw.CURSOR) == glfw.CURSOR_DISABLED:
        clicked = button == glfw.MOUSE_BUTTON_LEFT
        return
    # First click after ESC only recaptures the mouse; it does not fire.
    glfw.set_input_mode(win, glfw.CURSOR, glfw.CURSOR_DISABLED)
    last_mouse = None

glfw.set_key_callback(window, on_key)
glfw.set_mouse_button_callback(window, on_click)
glfw.set_input_mode(window, glfw.CURSOR, glfw.CURSOR_DISABLED)
glEnable(GL_DEPTH_TEST)
glClearColor(.62, .78, .95, 1)

sun_yaw, sun_pitch = math.atan2(-.5, -.35), -math.asin(.8/math.sqrt(.35**2+.8**2+.5**2))
far_eye = (35, 80, 60)
ortho = [1/75,0,0,0, 0,1/75,0,0, 0,0,-1/110,0, 0,0,-1,1]
light = mul(ortho, view_matrix(far_eye, sun_yaw, sun_pitch))
tex = glGenTextures(1)
glBindTexture(GL_TEXTURE_2D, tex)
glTexImage2D(GL_TEXTURE_2D, 0, GL_DEPTH_COMPONENT24, 2048, 2048, 0, GL_DEPTH_COMPONENT, GL_FLOAT, None)
for k, v in ((GL_TEXTURE_MIN_FILTER, GL_NEAREST), (GL_TEXTURE_MAG_FILTER, GL_NEAREST),
             (GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE), (GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)):
    glTexParameteri(GL_TEXTURE_2D, k, v)
fbo = glGenFramebuffers(1)
glBindFramebuffer(GL_FRAMEBUFFER, fbo)
glFramebufferTexture2D(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_TEXTURE_2D, tex, 0)
glDrawBuffer(GL_NONE)
glReadBuffer(GL_NONE)
glBindTexture(GL_TEXTURE_2D, 0)
glViewport(0, 0, 2048, 2048)
glClear(GL_DEPTH_BUFFER_BIT)
matrix(mvp_loc, light)
matrix(light_loc, light)
scene(False)
glBindFramebuffer(GL_FRAMEBUFFER, 0)
glDrawBuffer(GL_BACK)
glReadBuffer(GL_BACK)
glBindTexture(GL_TEXTURE_2D, tex)
last, eye_y, title_timer = glfw.get_time(), 1.65, 0.0

recorder = ScreenRecorder(
    window,
    "recording.mp4",
    fps=60,
    crf=18
)

try:
    while not glfw.window_should_close(window):
        glfw.poll_events()
        now = glfw.get_time()
        dt, last = min(now-last, .1), now
        mouse = glfw.get_cursor_pos(window)
        cursor_locked = glfw.get_input_mode(window, glfw.CURSOR) == glfw.CURSOR_DISABLED

        held = lambda k: glfw.get_key(window, k) == glfw.PRESS
        campus.parked_car = None if car.occupied else (car.x, car.z)
        if ship.occupied:
            if cursor_locked and last_mouse:
                look_offset_yaw += (mouse[0]-last_mouse[0])*.004
            last_mouse = mouse
            plane.update(dt)
            ship.update(dt, float(held(glfw.KEY_W) or held(glfw.KEY_UP)) - float(held(glfw.KEY_S) or held(glfw.KEY_DOWN)),
                        float(held(glfw.KEY_D) or held(glfw.KEY_RIGHT)) - float(held(glfw.KEY_A) or held(glfw.KEY_LEFT)))
            px, pz, foot = ship.x, ship.z, sea.DECK
            a = ship.heading + look_offset_yaw
            if chase_cam:
                left, up, fwd = basis(a, -.3, 0)
                cam_eye = [(ship.x, 4.0, ship.z)[i] - fwd[i]*42 for i in range(3)]
            else:
                left, up, fwd = basis(a, -.08, 0)
                bx, bz = ship.world(-250.8, 91)
                cam_eye = (bx, sea.DECK+5.8, bz)
            view = look_at_basis(cam_eye, tuple(-v for v in left), up, fwd)
        elif car.occupied:
            last_mouse = mouse
            plane.update(dt)
            gas = float(held(glfw.KEY_W) or held(glfw.KEY_UP)) - float(held(glfw.KEY_S) or held(glfw.KEY_DOWN))
            turn = float(held(glfw.KEY_D) or held(glfw.KEY_RIGHT)) - float(held(glfw.KEY_A) or held(glfw.KEY_LEFT))
            for _ in range(10):
                car.update(dt/10, gas, turn, held(glfw.KEY_SPACE), [(plane.pos[0], plane.pos[2], 2.0)])
            px, pz, foot = car.x, car.z, car.y
            eye_y = foot + 1.65
            turn_to = math.atan2(math.sin(car.yaw-cam_yaw), math.cos(car.yaw-cam_yaw))
            cam_yaw += turn_to*min(1.0, dt*5)
            if chase_cam:
                left, up, fwd = basis(cam_yaw, car.pitch*.7 - .24, 0)
                cam_eye = [(car.x, car.y+1.2, car.z)[i] - fwd[i]*8.5 for i in range(3)]
                cam_eye[1] = max(cam_eye[1], hills.height(cam_eye[0], cam_eye[2]) + .6)
            else:
                left, up, fwd = basis(car.yaw, car.pitch, car.roll)
                cam_eye = car.local(0, 1.35, .9)
            view = look_at_basis(cam_eye, tuple(-v for v in left), up, fwd)
        elif plane.occupied:
            if cursor_locked and last_mouse:
                look_offset_yaw += (mouse[0] - last_mouse[0]) * 0.004
            last_mouse = mouse
            if not held(glfw.KEY_C):
                look_offset_yaw *= max(0.0, 1.0 - dt * 3.0)
            axis = lambda pos, neg: float(held(pos)) - float(held(neg))
            for _ in range(4):
                plane.update(dt / 4, axis(glfw.KEY_W, glfw.KEY_S),
                             held(glfw.KEY_B) or held(glfw.KEY_SPACE),
                             axis(glfw.KEY_UP, glfw.KEY_DOWN), axis(glfw.KEY_RIGHT, glfw.KEY_LEFT),
                             axis(glfw.KEY_D, glfw.KEY_A))
            px, py, pz = plane.pos
            foot = max(0.0, py - plane.ground_y)
            if chase_cam:
                turn = math.atan2(math.sin(plane.yaw - cam_yaw), math.cos(plane.yaw - cam_yaw))
                cam_yaw += turn * min(1.0, dt * 4)
                a, b = cam_yaw + look_offset_yaw, plane.pitch * 0.6 - 0.22
                left, up, fwd = basis(a, b, 0)
                cam_eye = [plane.pos[i] - fwd[i] * 15 + (0, 1.0, 0)[i] for i in range(3)]
                cam_eye[1] = max(0.6, cam_eye[1])
            else:
                left, up, fwd = basis(plane.yaw + look_offset_yaw, plane.pitch, plane.roll)
                cam_eye = plane.cockpit_pos()
                cam_yaw = plane.yaw
            view = look_at_basis(cam_eye, tuple(-v for v in left), up, fwd)
        else:
            if cursor_locked and last_mouse:
                yaw += (mouse[0] - last_mouse[0]) * 0.12
                pitch = max(-85, min(85, pitch - (mouse[1] - last_mouse[1]) * 0.12))
            last_mouse = mouse
            plane.update(dt)
            fwd, side = held(glfw.KEY_W) - held(glfw.KEY_S), held(glfw.KEY_D) - held(glfw.KEY_A)
            if seated:
                fwd = side = 0
            swimming = sea.in_water(px, pz, foot, depth)
            pace = (4.0 if held(glfw.KEY_LEFT_SHIFT) else 2.2) if swimming else (7 if held(glfw.KEY_LEFT_SHIFT) else 3.5)
            step = pace * dt / (math.hypot(fwd, side) or 1)
            a = math.radians(yaw)
            if not seated:
                px, pz, foot = campus.move(px, pz, foot, (math.cos(a)*fwd - math.sin(a)*side)*step,
                                       (math.sin(a)*fwd + math.cos(a)*side)*step)
            px, pz = (max(-1900, min(598, px)), pz if px < -227 else max(-380, min(370 if px > 232 else 233, pz)))
            eye_y += (foot + (1.15 if seated else 1.65) - eye_y) * min(1, dt * 14)
            if swimming:
                dive = float(held(glfw.KEY_Q) or held(glfw.KEY_LEFT_CONTROL)) - float(held(glfw.KEY_SPACE))
                depth = max(0.0, min(6.8, depth + dive*2.5*dt))
                eye_y = -.1 - depth + (math.sin(now*2.2)*.06 if depth < .3 else 0)
            else:
                depth = 0.0
            cam_eye = (px, eye_y, pz)
            view = view_matrix(cam_eye, math.radians(yaw), math.radians(pitch))

        view_dir, view_pos = (-view[2], -view[6], -view[10]), tuple(cam_eye)
        for d in forest.DEER:
            d.update(dt, px, pz)
        guns.update(dt)
        armed = not (plane.occupied or car.occupied or ship.occupied or swimming)
        if armed:
            guns.hammer.update(dt, cam_eye, forest.DEER)
        else:
            guns.hammer.reset()
        update_girl_behavior(girl, girl_state, dt, px, pz, foot, armed)
        girl2.update(dt)
        trigger = clicked or (cursor_locked and glfw.get_mouse_button(window, glfw.MOUSE_BUTTON_LEFT) == glfw.PRESS
                              and (plane.occupied or W.GUNS[guns.kind][3]))
        clicked = False
        if armed and trigger:
            left, up, fwd = basis(math.radians(yaw), math.radians(pitch), 0)
            guns.shoot(cam_eye, fwd)
        elif plane.occupied and not plane.on_ground and (trigger or held(glfw.KEY_F)):
            guns.shoot(plane.local_to_world((0, 0, 5)), basis(plane.yaw, plane.pitch, 0)[2], flying=True)

        title_timer += dt
        if title_timer >= 0.15:
            title_timer = 0.0
            if ship.occupied:
                glfw.set_window_title(window, f"{BASE_TITLE} | SHIP {abs(ship.speed)*1.94:4.1f} knots | W/S throttle, A/D rudder, V view, mouse look, G leave helm (at the ice: G then J to go ashore)")
            elif car.occupied:
                glfw.set_window_title(window, f"{BASE_TITLE} | CAR {abs(car.speed)*3.6:3.0f} km/h | W/S gas, brake/reverse, A/D steer, Space handbrake, V view, R reset, G exit")
            elif swimming:
                glfw.set_window_title(window, f"{BASE_TITLE} | SWIMMING depth {depth:3.1f} m | WASD swim, Shift faster, Q/Ctrl dive, Space rise, G climb aboard (near ship)")
            elif plane.occupied:
                mode = "CHASE" if chase_cam else "COCKPIT"
                glfw.set_window_title(
                    window,
                    f"{BASE_TITLE} | {mode} | THR {int(plane.throttle*100)}% | SPD {plane.speed:4.1f} | ALT {plane.pos[1]:5.1f} | Arrows fly, W/S power, A/D rudder, Space brake, V view, R reset, F/click fire, G exit {plane.message}",
                )
            else:
                near_plane = math.hypot(px - plane.pos[0], pz - plane.pos[2]) < 10.0
                hint = " | G to sail, J to jump in" if ship.aboard(px, pz, foot) else " | Press G to drive" if math.hypot(px-car.x, pz-car.z) < 4.5 else " | Press G to board aircraft" if near_plane else ""
                gun_info = f" | {W.GUNS[guns.kind][0]} {guns.ammo[guns.kind] if guns.kind != 3 else ('ready' if guns.hammer.state == 'held' else 'flying')} | 1/2/3 weapon, R reload/recall, click fire, right-click aim"
                if ice.height(px, pz) is not None:
                    hint = " | ANTARCTICA" + (" | G to reboard ship" if math.hypot(px-ship.x, pz-ship.z) < 45 else "")
                if airport.inside(px, pz):
                    hint = " | SKYPORT AIRPORT"
                    if seated:
                        hint = " | Seated: E to stand up"
                    elif airport.seat_near(px, pz, foot):
                        hint = " | E to take this seat"
                if tower.near(px, pz):
                    n = tower.level(foot)
                    hint = f" | TOWER {n}/{tower.FLOORS}: {tower.theme(n)}" + (" | LIFT: E up, Q down, +Shift top/ground" if tower.in_lift(px, pz) else "")
                glfw.set_window_title(window, f"{BASE_TITLE} | WASD walk, Shift run, P save, Esc{hint}{gun_info} {plane.message}")

        near = abs(px) < 7 and abs(pz - 40) < (18 if car.occupied else 7) and foot < 1
        campus.gate_open = max(0, min(1, campus.gate_open + (dt if near else -dt) * 0.8))

        campus.update_girls_door(dt)

        w, h = glfw.get_framebuffer_size(window)
        w, h = max(w, 1), max(h, 1)
        aiming = armed and glfw.get_mouse_button(window, glfw.MOUSE_BUTTON_RIGHT) == glfw.PRESS
        guns.aim += (float(aiming) - guns.aim) * min(1.0, dt * 12)
        fov = math.radians(65 + (min(plane.speed, 60.0) / 60.0) * 10.0 if plane.occupied else 65.0 - 18*guns.aim)
        proj = perspective(fov, w/h, .08, 1500)
        m = mul(proj, view)
        glViewport(0, 0, w, h)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        matrix(mvp_loc, m)
        glUniform3f(eye_loc, *cam_eye)
        glDepthMask(GL_FALSE)
        glUniform1f(gloss_loc, -1.0)
        draw(sky_mesh, model=moved(*cam_eye))
        glDepthMask(GL_TRUE)
        scene()

        if girl_state["phase"] != "squat" or is_human_visible(girl, cam_eye, view_dir, fov, w / h):
            girl.update(dt)
            draw_human(girl, proj, view)

        if is_human_visible(girl2, cam_eye, view_dir, fov, w / h, max_dist=350.0):
            draw_human(girl2, proj, view)

        glUniform1f(gloss_loc, 0.0)
        if guns.flash > 0 and guns.tracer:
            start, d, reach = guns.tracer
            side = basis(math.atan2(d[2], d[0]), math.asin(d[1]), 0)
            r = tuple(-v for v in side[0])
            off = (0, -1.0) if plane.occupied else (.15*(1-guns.aim), -.13+.02*guns.aim)
            a = [start[i] + r[i]*off[0] + side[1][i]*off[1] + d[i]*1.0 for i in range(3)]
            b = [start[i] + d[i]*reach - a[i] for i in range(3)]
            n = math.sqrt(sum(v*v for v in b)) or 1
            draw(beam, model=frame_matrix(a, r, side[1], [v/n for v in b], .025, .025, n))
        hm = guns.hammer
        if hm.state != "held":                              # spinning end over end
            left, up, fwd = basis(math.radians(yaw), 0, 0)
            c, s = math.cos(hm.spin), math.sin(hm.spin)
            u = [up[i]*c + fwd[i]*s for i in range(3)]
            v = [fwd[i]*c - up[i]*s for i in range(3)]
            draw(hammer_mesh, model=frame_matrix(hm.pos, tuple(-a for a in left), u, v, 1.8, 1.8, 1.8))
        if hm.strike_time > 0:                              # lightning where it lands
            x, y, z = hm.strike
            for k in range(8):
                jx, jz = math.sin(k*9.7 + now*40)*.25, math.cos(k*7.3 + now*40)*.25
                draw(beam, model=frame_matrix((x+jx, y+k*.8, z+jz), (1,0,0), (0,0,1), (0,1,0), .07, .07, .9))
        if armed or (plane.occupied and not plane.on_ground):
            glClear(GL_DEPTH_BUFFER_BIT)
            if armed:
                left, up, fwd = basis(math.radians(yaw), math.radians(pitch), 0)
                right = tuple(-v for v in left)
                walk = 1.0 if any(held(k) for k in (glfw.KEY_W, glfw.KEY_A, glfw.KEY_S, glfw.KEY_D)) else .15
                ads, dip = guns.aim, math.sin(math.pi*guns.reloading)
                ox = .17*(1-ads) + math.sin(now*5)*.006*walk*(1-ads)
                oy = -.15*(1-ads) - (.108 if guns.kind == 2 else .083)*ads + abs(math.cos(now*5))*.007*walk - .2*dip
                oz = .46 - .05*guns.kick
                grip = [cam_eye[i] + right[i]*ox + up[i]*(oy + .012*guns.kick) + fwd[i]*oz for i in range(3)]
                glUniform1f(gloss_loc, .35)
                if guns.kind != 3 or hm.state == "held":
                    size = .65 if guns.kind == 3 else 1.0           # the hammer is big up close
                    draw(gun_meshes[guns.kind], model=frame_matrix(grip, right, up, fwd, size, size, size))
                if guns.flash > 0:
                    tip = [grip[i] + up[i]*.042 + fwd[i]*W.MUZZLE[guns.kind] for i in range(3)]
                    draw(flash_mesh, model=frame_matrix(tip, right, up, fwd))
                glUniform1f(gloss_loc, 0.0)
            else:
                left, up, fwd = basis(plane.yaw, plane.pitch, 0)
                right = tuple(-v for v in left)
            origin = plane.local_to_world((0, 0, 5)) if plane.occupied else cam_eye
            dist = 40 if plane.occupied else 1
            aim = [origin[i] + fwd[i]*dist for i in range(3)]
            size = dist*.012
            draw(beam, model=frame_matrix(aim, right, up, fwd, size, size*.15, .001))
            draw(beam, model=frame_matrix(aim, right, up, fwd, size*.15, size, .001))
        if save:
            glPixelStorei(GL_PACK_ALIGNMENT, 1)
            px_data = glReadPixels(0, 0, w, h, GL_RGB, GL_UNSIGNED_BYTE)
            Image.frombytes("RGB", (w, h), px_data).transpose(Image.Transpose.FLIP_TOP_BOTTOM).save("scene.png")
            save = False
        # Capture the completed back buffer before presenting it.
        # Keep this before swap_buffers: GL_BACK is the newly rendered frame.
        recorder.capture()
        glfw.swap_buffers(window)
finally:
    recorder.close()  # flush H.264 encoder and finalize the MP4
    glfw.terminate()
