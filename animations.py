from math import sin, cos, pi

def base():
    return {"shoulder_l": (0,0,7), "shoulder_r": (0,0,-7),
            "elbow_l": (-8,0,0), "elbow_r": (-8,0,0)}

def side_leg_raise(t):
    """Lying on the right side facing the viewer; bottom (right) leg stays flat, left leg lifts."""
    lift = 0.5 * (1.0 - cos(2.0 * pi * 0.45 * t))
    return {
        "hips": (-90, 0, 90),
        "spine": (0, 0, 0),
        "chest": (0, 0, 0),
        "neck": (0, 0, 0),
        "head": (0, 0, 0),

        "shoulder_l": (-20, 0, 18),
        "elbow_l": (-25, 0, 0),
        "shoulder_r": (15, 0, -16),
        "elbow_r": (-18, 0, 0),
        "wrist_l": (0, 0, 0),
        "wrist_r": (0, 0, 0),

        # Right leg stays flat on the floor
        "hip_r": (0, 0, 0),
        "knee_r": (0, 0, 0),
        "ankle_r": (0, 0, 0),

        # Left leg is the one raising off the floor
        "hip_l": (-20 - 45 * lift, 0, 48 + 42 * lift),
        "knee_l": (12 + 8 * lift, 0, 0),
        "ankle_l": (8, 0, 0),

        "_ground_mode": "side_lie",
    }

def idle(t):
    p = base(); p["chest"] = (1.5*sin(t*1.8),0,0); p["head"] = (0,6*sin(t*.5),0)
    return p

def gait(t, freq, stride, bend, arm, elbow, lean, hop):
    p, ph = base(), t*2*pi*freq
    for s, off, k in (("l",0,1), ("r",pi,-1)):
        a = ph + off
        knee = 6 + bend*max(0, cos(a))
        hip = -stride*sin(a) - lean*.5
        p[f"hip_{s}"] = (hip,0,0)
        p[f"knee_{s}"] = (knee,0,0)
        p[f"ankle_{s}"] = (max(-30, min(30, -(hip+knee)*.4)),0,0)
        p[f"shoulder_{s}"] = (arm*sin(a),0,7*k)
        p[f"elbow_{s}"] = (-elbow-10*max(0,-sin(a)),0,0)
    p["spine"] = (lean,6*sin(ph),0)
    p["_lift"] = hop*sin(ph)**2
    return p

def walk(t): return gait(t, .9, 28, 55, 25, 15, 4, 0)
def run(t):  return gait(t, 1.4, 45, 105, 50, 85, 14, .09)

def crouch(s):
    p = base()
    for side, k in (("l",1), ("r",-1)):
        p[f"hip_{side}"] = (-95*s,0,6*s*k)
        p[f"knee_{side}"] = (115*s,0,0)
        p[f"ankle_{side}"] = (-20*s,0,0)
        p[f"shoulder_{side}"] = (-85*s,0,7*k)
    p["spine"] = (28*s,0,0); p["head"] = (-15*s,0,0); p["_plant"] = True
    return p

def squat(t): return crouch((1-cos(t*2.2))/2)

def jump(t):
    u = (t % 1.8)/1.8
    lift = arm = 0
    if u < .3:
        c = sin(u/.3*pi/2); arm = 40*c
    elif u < .7:
        a = (u-.3)/.4; c = max(0, 1-a*4)
        lift = .45*sin(pi*a); arm = -150*sin(pi*a)
    else:
        c = sin((u-.7)/.3*pi)
    p = crouch(c*.65)
    p["shoulder_l"] = (arm,0,9); p["shoulder_r"] = (arm,0,-9)
    p["_lift"] = lift
    return p

def wave(t):
    p = idle(t)
    p["wrist_r"] = (0,0,25*sin(t*8))
    p["shoulder_r"] = (-20,0,-120); p["elbow_r"] = (-60+20*sin(t*8),0,0)
    return p

def sit(t):
    p = base()
    for s in "lr":
        p[f"hip_{s}"] = (-90,0,0); p[f"knee_{s}"] = (90,0,0)
        p[f"elbow_{s}"] = (-40,0,0)
    p["_plant"] = True
    return p

def spread_lying(t):
    breathe = 1.5 * sin(t * 1.6)
    return {
        "hips": (-90, 0, 0),
        "spine": (0, 0, 0),
        "chest": (breathe, 0, 0),
        "neck": (0, 0, 0),
        "head": (0, 4 * sin(t * 0.5), 0),
        "shoulder_l": (0, 0, 115),
        "shoulder_r": (0, 0, -115),
        "elbow_l": (-8, 0, 0),
        "elbow_r": (-8, 0, 0),
        "wrist_l": (0, 0, 0),
        "wrist_r": (0, 0, 0),
        "hip_l": (0, 0, 35),
        "hip_r": (0, 0, -35),
        "knee_l": (0, 0, 0),
        "knee_r": (0, 0, 0),
        "ankle_l": (15, 0, 0),
        "ankle_r": (15, 0, 0),
    }

def all_fours_twerk(t):
    """On all fours (hands and knees) above the floor with rhythmic glute/hip twerking."""
    w = 2 * pi * 2.2
    s1 = sin(w * t)
    s2 = sin(2 * w * t)
    pop = 0.5 * (1 - cos(2 * w * t))
    return {
        "hips": (62 + 12 * pop, 8 * s1, 5 * s1),
        "spine": (14 - 10 * pop, 10 * s1, -4 * s1),
        "chest": (-6 - 4 * pop, -4 * s1, 0),
        "neck": (-22, 0, 0),
        "head": (-14 + 3 * s2, 0, 0),
        "shoulder_l": (-68 - 4 * pop, 0, 16),
        "shoulder_r": (-68 - 4 * pop, 0, -16),
        "elbow_l": (-22 - 8 * pop, 0, 0),
        "elbow_r": (-22 - 8 * pop, 0, 0),
        "wrist_l": (0, 0, 0),
        "wrist_r": (0, 0, 0),
        "hip_l": (-65 - 14 * s1, 10 * s1, 22 + 10 * pop),
        "hip_r": (-65 + 14 * s1, -10 * s1, -22 - 10 * pop),
        "knee_l": (108 + 10 * s1, 0, 0),
        "knee_r": (108 - 10 * s1, 0, 0),
        "ankle_l": (-18, 0, 0),
        "ankle_r": (-18, 0, 0),
        "_lift": 0.04 * pop,
    }

ANIMATIONS = {
    f.__name__: f
    for f in (
        side_leg_raise, idle, walk, run, squat, jump, wave, sit, spread_lying, all_fours_twerk
    )
}
