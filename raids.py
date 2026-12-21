"""Enemy waves, guard tower fire and win/lose rules."""
import math
import random

from rts_controller import CAMP_ORIGIN, flat_dist

FINAL_WAVE = 6
WAVE_INTERVAL = 50.0
SPAWNS = ((-18.0, 12.0), (18.0, 14.0), (-17.0, -16.0), (2.0, 18.0))
TOWER_RANGE, TOWER_DAMAGE, TOWER_RELOAD = 11.0, 17.0, 1.2


def _spawn_wave(camp):
    camp.wave += 1
    sx, sz = random.choice(SPAWNS)
    for i in range(2 * camp.wave):
        camp._spawn("raider", sx + (i % 4) * 1.2 - 1.8, sz - (i // 4) * 1.2, team="enemy")
    print(f"Wave {camp.wave}/{FINAL_WAVE}: raiders approaching!")


def _update_raider(camp, e, dt):
    e.moving = False
    near = [u for u in camp.units if u.alive and flat_dist(e.pos, u.pos) < 4.5]
    if near:
        target = min(near, key=lambda u: flat_dist(e.pos, u.pos))
        spot, reach = (target.pos[0], target.pos[2]), 1.5
    else:
        sites = [(b, (b.origin[0], b.origin[2]), 3.7) for b in camp.barracks_list if b.visible]
        sites.append(("camp", (CAMP_ORIGIN[0], CAMP_ORIGIN[2]), 4.2))
        target, spot, reach = min(sites, key=lambda s: flat_dist(e.pos, s[1]) - s[2])
    e.target = target
    if flat_dist(e.pos, spot) > reach:
        e.acting, e.action = False, 0.0
        goal = camp.nav.nearest_walkable_world(*spot) if near else _edge_point(camp, e, spot, reach - 0.3)
        camp.move_toward(e, goal, dt)
    else:
        e.task = "attack"
        camp.face(e, *spot)
        camp.swing(e, dt, lambda: camp.damage(target, e.damage))


def _edge_point(camp, e, spot, r):
    a = math.atan2(e.pos[2] - spot[1], e.pos[0] - spot[0])
    return camp.nav.nearest_walkable_world(spot[0] + math.cos(a) * r, spot[1] + math.sin(a) * r)


def _update_towers(camp, dt):
    for tw in camp.towers:
        tw.cooldown = max(0.0, tw.cooldown - dt)
        targets = [e for e in camp.enemies if e.alive and flat_dist(tw.origin, e.pos) < TOWER_RANGE]
        if targets and tw.cooldown <= 0.0:
            foe = min(targets, key=lambda e: flat_dist(tw.origin, e.pos))
            camp.damage(foe, TOWER_DAMAGE)
            tw.cooldown = TOWER_RELOAD
            start = (tw.origin[0], tw.origin[1] + 4.9, tw.origin[2])
            camp.arrows.append([start, foe.center, 0.18])
    for arrow in camp.arrows:
        arrow[2] -= dt
    camp.arrows = [a for a in camp.arrows if a[2] > 0.0]


def update_game(camp, dt):
    """Advance one frame. Returns tree-fall progress for rendering."""
    if camp.state != "playing":
        return [0.0] * len(camp.trees)
    progress = camp.update_trees(dt)
    camp.update_units(dt)
    for e in camp.enemies:
        if e.alive:
            _update_raider(camp, e, dt)
    _update_towers(camp, dt)
    camp.separate()
    camp.remove_dead(dt)

    if camp.wave < FINAL_WAVE:
        camp.wave_timer -= dt
        if camp.wave_timer <= 0.0:
            _spawn_wave(camp)
            camp.wave_timer = WAVE_INTERVAL
    elif not camp.enemies:
        camp.state = "won"
    if camp.camp_hp <= 0.0:
        camp.state = "lost"
    return progress
