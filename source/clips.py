"""All the moves. Each clip is a list of poses at 30 frames a second; loops repeat their first pose at the end.
Every single move starts and ends exactly on the first pose of Idle; SitDown ends exactly on the first pose of SitIdle.
"""

import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys

sys.path.insert(0, ".")
import numpy as np, time, copy
import motion as mo
from motion import *
from restpose import paw, tail

sin, cos = np.sin, np.cos
HIPZ = -0.3
SEAT = -2.4
CLIPS = {}  # name -> dict(jp, loop, make)


def clip(name, jp, n, loop):
    def deco(fn):
        CLIPS[name] = dict(jp=jp, n=n, loop=loop, make=fn)
        return fn

    return deco


def tailwag(p, ph, a=7, lift=0):
    """the drawn S of the tail with a wave running through it"""
    tail(p)
    for i in range(6):
        p.r(f"Tail{i+1}", z=a * (0.50 + 0.17 * i) * sin(ph - 0.55 * i), x=lift / 6)
    return p


def squash(p, q):
    """q>0 the trunk settles into itself, q<0 it stretches (units)"""
    p.t("Spine", z=-0.35 * q)
    p.t("Chest", z=-0.35 * q)
    p.t("Neck", z=-0.30 * q)
    return p


def feet(p, **k):
    for s, _ in SIDES:
        foot(p, s, **k)
    return p


def free(p, sides=("Left", "Right")):
    """a copy whose arms are back at zero, ready for arm()"""
    q = copy.deepcopy(p)
    [q.rot.pop(b, None) for s in sides for b in armset(s)]
    return q


def paws(p, lift=0.0):
    return [paw(p, s, lift) for s, _ in SIDES] and p


# the pose everything starts from: paws on the tummy, as drawn
def stand(breath=0.0, sway=0.0, head=(0, 0, 0), lid=0.0, hipz=HIPZ, arms=True):
    p = Pose()
    p.t("Hips", x=sway * 0.8, z=hipz - 0.15 * breath)
    p.r("Hips", y=sway * 0.9)
    p.r("Spine", x=-0.5 * breath, y=-sway * 1.1)
    p.r("Chest", x=-1.1 * breath, y=-sway * 0.5)
    p.t("Chest", z=0.30 * breath)
    p.r("Neck", x=0.6 * breath, y=sway * 0.3).r("Head", x=0.8 * breath + head[0], y=head[1], z=head[2])
    feet(p)
    if arms:
        paws(p, 0.15 * breath)
    lids(p, up=lid)
    return tail(p)


# ---------------------------------------------------------------- Idle
@clip("Idle", "待機", 120, True)
def idle(f):
    t = TAU * f / 120
    br = sin(2 * t)
    bl = blink(f, (34, 86, 93), 120)
    look = key(f, [(0, 0), (44, 0), (50, 8), (74, 8), (80, -6), (104, -6), (112, 0), (119.9, 0)], 120)
    tilt = key(f, [(0, 0), (46, 0), (53, 5), (74, 5), (82, -3.5), (102, -3.5), (112, 0), (119.9, 0)], 120)
    p = stand(br, 1.3 * sin(t), (0.9 * sin(2 * t - 0.0), 1.2 * sin(t) + tilt, 1.5 * sin(t) + 0.6 * look), bl)
    gaze(p, yaw=1.0 * look, pitch=1.2 * sin(t))
    tailwag(p, t * 2, 8)
    tw = max(0, 1 - abs(f - 60) / 3) + 0.7 * max(0, 1 - abs(f - 67) / 3)
    p.r("LeftEar", z=13 * tw, y=-5 * tw)
    return p


# ---------------------------------------------------------------- Walk: short legs, flat slaps, a duck's waddle
def gait(f, N, step, stance, lift, slap, heel, side):
    ph = (f / N + (0 if side == "Left" else 0.5)) % 1.0
    if ph < stance:
        u = ph / stance
        y = -step + 2 * step * u
        roll = heel * S(0.70, 1.0, u) ** 1.4
        pitch = -slap * (1 - S(0, 0.13, u)) + roll
        h = 0
        to = -slap * 0.9 * (1 - S(0.06, 0.24, u)) - min(roll, 34)
    else:
        u = (ph - stance) / (1 - stance)
        e = 0.5 - 0.5 * cos(np.pi * u)
        y = step - 2 * step * e
        h = lift * sin(np.pi * min(u * 1.04, 1)) ** 0.9
        pitch = heel * (1 - S(0, 0.45, u)) - slap * S(0.35, 0.95, u)
        to = -min(heel, 34) * (1 - S(0, 0.35, u)) - slap * 0.9 * S(0.5, 0.95, u)
    return y, h, pitch, to


@clip("Walk", "ペタペタ歩く", 28, True)
def walk(f):
    N = 28
    t = TAU * f / N
    mid = t - TAU * 0.29
    w = cos(mid)  # the left foot carries the weight around phase 0.29
    p = Pose()
    p.t("Hips", x=3.6 * w, z=1.5 + 0.7 * cos(2 * mid), y=-0.6)
    p.r("Hips", x=1.5, y=8.0 * w, z=-9 * cos(t - TAU * 0.02))
    squash(p, -0.9 * cos(2 * mid))
    p.r("Spine", x=1.0, y=0.5 * w, z=5 * cos(t - TAU * 0.02))
    p.r("Chest", x=-2, y=-1.5 * w, z=9 * cos(t - TAU * 0.05))
    p.r("Neck", y=-1.5 * cos(mid - 0.35))
    p.r("Head", x=0.5 + 1.8 * cos(2 * mid - 1.0), y=3.0 * cos(mid - 0.7), z=-4 * cos(t - TAU * 0.05))
    for s, k in SIDES:
        y, h, pi_, to = gait(f, N, 5.6, 0.60, 4.2, 18, 20, s)
        foot(p, s, x=-0.6, y=y, h=h, pitch=pi_, toes=to, yaw=4)
        c = cos(t - TAU * 0.02 + (0 if s == "Left" else np.pi))
        lag = cos(t - TAU * 0.10 + (0 if s == "Left" else np.pi))
        arm(
            p,
            s,
            dn=2 + 4 * cos(2 * mid) - 3.0 * k * w,
            fw=8 - 17 * c,
            ef=14,
            eu=14,
            hy=24 + 7 * cos(2 * mid - 0.8),
            hz=6 * lag,
            sh=2,
            shf=-3 * c,
        )
        curl(p, s, -6)
    lids(p, up=blink(f, (20,), None) * 0)
    tailwag(p, t + 0.6, 12)
    return p


# ---------------------------------------------------------------- Run: a quick scurry
@clip("Run", "走る", 16, True)
def run(f):
    N = 16
    t = TAU * f / N
    mid = t - TAU * 0.19
    w = cos(mid)
    p = Pose()
    p.t("Hips", x=1.6 * w, z=2.6 - 1.5 * cos(2 * mid), y=-1.0)
    p.r("Hips", x=8, y=4.5 * w, z=-12 * cos(t))
    squash(p, 1.1 * cos(2 * mid - 0.4))
    p.r("Spine", x=4, y=-2.0 * w, z=7 * cos(t))
    p.r("Chest", x=2, y=-2.0 * w, z=12 * cos(t - 0.1))
    p.r("Neck", x=-4)
    p.r("Head", x=-7 + 2.4 * cos(2 * mid - 0.9), y=2.4 * cos(mid - 0.6), z=-7 * cos(t - 0.2))
    for s, k in SIDES:
        y, h, pi_, to = gait(f, N, 7.4, 0.40, 6.2, 12, 32, s)
        foot(p, s, x=-1.0, y=y - 1.2, h=h, pitch=pi_, toes=to, yaw=2)
        c = cos(t + (0 if s == "Left" else np.pi))
        arm(p, s, dn=6, fw=14 - 34 * c, ef=34, eu=16, hy=6, hz=8, sh=3, shf=-6 * c)
        curl(p, s, 40)
    jaw(p, 0.42 + 0.12 * cos(2 * mid))
    brows(p, 0.5, 0)
    tailwag(p, t + 0.4, 7, lift=0)
    return p


# ---------------------------------------------------------------- Jump
def hop(f, f0, f1, H):
    u = (f - f0) / (f1 - f0)
    return 4 * H * u * (1 - u) if 0 < u < 1 else 0.0


@clip("Jump", "ジャンプ", 48, False)
def jump(f):
    air = hop(f, 13, 31, 18)
    cr = key(f, [(0, 0), (9, 1), (13, -0.5), (18, 0.0), (24, 0.25), (30, -0.2), (34.5, 1.0), (41, -0.18), (47, 0)])
    a = key(f, [(0, 0), (9, 0.0), (15, 1), (26, 1), (35, 0.30), (44, 0), (47, 0)])
    back = key(f, [(0, 0), (8, 1), (14, 0), (47, 0)])
    p = Pose()
    p.t("Hips", z=HIPZ + air - (2.0 if cr > 0 else 4.0) * cr, y=0.8 * cr)
    squash(p, 4.2 * cr)
    lean = 11 * max(cr, 0) - 5 * a
    p.r("Hips", x=lean * 0.5)
    p.r("Spine", x=lean * 0.6)
    p.r("Chest", x=lean * 0.4 - 3 * a)
    p.r("Neck", x=-lean * 0.4)
    p.r(
        "Head",
        x=-lean * 0.9 - 5 * a + 3 * key(f, [(0, 0), (30, 0), (35, 2.2), (41, -0.8), (47, 0)]),
        y=5 * key(f, [(0, 0), (13, 0), (20, 1), (28, 1), (36, 0), (47, 0)]),
    )
    tuck = key(f, [(0, 0), (13, 0), (20, 1), (27, 0.5), (31, 0), (47, 0)])
    pt = key(f, [(0, 0), (10, 0), (13.5, 30), (19, 22), (27, -8), (31, -4), (33, 0), (47, 0)])
    for s, k in SIDES:
        foot(
            p,
            s,
            h=(air + 2.0 * tuck) if air > 0 else 0,
            pitch=pt if air > 0 or pt > 0 else 0,
            x=1.4 * tuck,
            yaw=10 * tuck,
            y=-1.5 * tuck * (1 + 0.8 * k),
            toes=None if air <= 0 else -8 * tuck,
        )
    q = copy.deepcopy(p)
    paws(p)
    for s, k in SIDES:
        arm(
            q,
            s,
            dn=16 * back - (54 + 5 * k) * a,
            fw=6 - 26 * back + (6 + 4 * k) * a + 60 * a * (1 - a),
            ef=8 + 130 * a * (1 - a),
            eu=18 * a + 4 + 60 * a * (1 - a),
            hy=14 * a - 10 * back,
            sh=7 * a,
        )
        curl(q, s, -10 * a)
    p = mix(p, q, key(f, [(0, 0), (6, 1), (36, 1), (46, 0), (47, 0)]), ARMS)
    jy = S(14, 17, f) * (1 - S(28.5, 31, f))
    lids(p, up=max(blink(f, (4,)), key(f, [(0, 0), (32, 0), (34, 1), (36, 1), (38, 0), (47, 0)])), low=0.98 * jy)
    jaw(p, key(f, [(0, 0), (11, 0), (16, 0.95), (29, 0.95), (36, 0), (47, 0)]))
    brows(p, 1.2 * a, 0)
    tailwag(p, TAU * f / 24, 7 * min(1, a + back))
    return p


# ---------------------------------------------------------------- Wave
@clip("Wave", "手をふる", 75, False)
def wave(f):
    on = key(f, [(0, 0), (13, 1), (60, 1), (73, 0), (74, 0)])
    w = sin(TAU * (f - 13) / 11.5) * key(f, [(0, 0), (11, 0), (17, 1), (54, 1), (61, 0), (74, 0)])
    wl = sin(TAU * (f - 15.4) / 11.5) * key(f, [(0, 0), (13, 0), (19, 1), (55, 1), (62, 0), (74, 0)])
    p = stand(0.5 * sin(TAU * f / 37), -1.8 * on, (-1.5 * on, -6.5 * on + 2.0 * w, 4 * on), 0, hipz=HIPZ)
    q = free(p, ("Left",))
    arm(q, "Left", dn=-50 - 4 * w, fw=14, eu=26 + 13 * w, ef=4, sh=7)
    G, _ = fk(q)
    e = G["LeftLowerArm"] @ unit(J["wrist"] - J["elbow"])
    a = np.radians(24 * wl)
    d = V(e[0] * cos(a) - e[2] * sin(a), e[1] * 0.4 - 0.05, e[0] * sin(a) + e[2] * cos(a))
    sethand(q, "Left", handrot("Left", d, V(0.12, 1, 0.15)), 0.55)
    curl(q, "Left", -8 + 5 * wl)
    p = mix(p, q, on, armset("Left"))
    hp = key(f, [(0, 0), (18, 0), (23, 1), (48, 1), (53, 0), (74, 0)])
    lids(p, up=blink(f, (6, 66)), low=hp * 0.98)
    jaw(p, 0.8 * key(f, [(0, 0), (14, 0), (20, 1), (50, 1), (58, 0), (74, 0)]))
    brows(p, 0.9 * on)
    tailwag(p, TAU * f / 25, 11 * on)
    return p


# ---------------------------------------------------------------- Bow
@clip("Bow", "おじぎ", 70, False)
def bow(f):
    b = key(f, [(0, 0), (6, -0.05), (22, 1), (38, 1), (56, -0.03), (64, 0), (69, 0)])
    p = Pose()
    p.t("Hips", y=4.5 * b, z=HIPZ + 1.0 * b)
    p.r("Hips", x=13 * b)
    p.r("Spine", x=13 * b)
    p.r("Chest", x=11 * b)
    p.r("Neck", x=6 * b)
    p.r("Head", x=9 * b, y=2 * b)
    feet(p)
    q = copy.deepcopy(p)
    paws(p)
    for s, k in SIDES:
        arm(q, s, dn=10, fw=8 - 26 * max(b, 0), ef=8, eu=2, hy=16 * max(b, 0))
        curl(q, s, 4)
    p = mix(p, q, key(f, [(0, 0), (15, 1), (45, 1), (61, 0), (69, 0)]), ARMS)
    lids(p, up=0.97 * key(f, [(0, 0), (9, 0), (13, 1), (43, 1), (47, 0), (69, 0)]))
    tailwag(p, TAU * f / 35, 6 * max(b, 0), lift=16 * max(b, 0))
    return p


# ---------------------------------------------------------------- Talk
SYL = [
    (0, 0),
    (4, 0.9),
    (8, 0.2),
    (12, 0.7),
    (15, 0.15),
    (20, 1),
    (26, 0.1),
    (30, 0.05),
    (34, 0.8),
    (38, 0.25),
    (42, 0.95),
    (46, 0.2),
    (50, 0.6),
    (54, 0.1),
    (62, 0.0),
    (66, 0.75),
    (70, 0.2),
    (74, 1),
    (80, 0.3),
    (84, 0.7),
    (88, 0.1),
    (92, 0),
    (95.9, 0),
]


@clip("Talk", "話す", 96, True)
def talk(f):
    t = TAU * f / 96
    m_ = key(f, SYL, 96)
    g1 = key(f, [(0, 0), (8, 1), (28, 1), (37, 0), (95.9, 0)], 96)
    g2 = key(f, [(0, 0), (32, 0), (42, 1), (58, 1), (67, 0), (95.9, 0)], 96)
    g3 = key(f, [(0, 0), (62, 0), (70, 1), (85, 1), (94, 0), (95.9, 0)], 96)
    p = stand(
        0.6 * sin(3 * t),
        1.2 * sin(t),
        (
            2.4
            * key(
                f,
                [
                    (0, 0),
                    (6, 1),
                    (14, -0.3),
                    (22, 1),
                    (32, 0),
                    (44, 0.9),
                    (54, -0.2),
                    (68, 0.8),
                    (78, 0.9),
                    (90, 0),
                    (95.9, 0),
                ],
                96,
            ),
            4.5 * g1 - 5.5 * g2 + 1.0 * sin(t),
            5 * g1 - 6 * g2,
        ),
        blink(f, (30, 60), 96),
    )
    q = free(p)
    for s, k in SIDES:
        g = g1 if s == "Left" else g2
        b_ = sin(TAU * f / 12) * 2.5
        arm(q, s, dn=-6 + b_ - 6 * g3, fw=34, eu=20 + b_ * 1.5, ef=16, sh=4)
        sethand(q, s, handrot(s, ms(k)((0.66, -0.55, 0.42)), ms(k)((0.10, -0.30, -1.0))), 0.55)
        curl(q, s, 4)
    p = mix(p, q, min(1, max(g1, g3)), armset("Left"))
    p = mix(p, q, min(1, max(g2, g3)), armset("Right"))
    jaw(p, 0.92 * m_)
    gaze(p, 2 * g1 - 3 * g2, 1.5 * g3)
    brows(p, 1.0 * max(g1, g2) + 1.4 * g3)
    tailwag(p, 2 * t, 7)
    return p


# ---------------------------------------------------------------- Dance: 8 beats of half a second
def clapc(p, s, k, cl):
    """hands meet in front of the chest"""
    p.r(s + "Shoulder", z=-24 * k, y=-3 * k)
    G, X = fk(p)
    Gc, Xc = G["Chest"], X["Chest"]
    wr = ms(k)((4.6 + 7.5 * (1 - cl), -18.6 + 1.6 * (1 - cl), 40.5))
    arm_ik(p, s, Xc + Gc @ (wr - B["Chest"]["head"]))
    sethand(p, s, Gc @ handrot(s, ms(k)((-0.10, -0.80, 0.58)), ms(k)((1, -0.05, 0.10))), 0.5)
    curl(p, s, 4)
    return p


@clip("Dance", "おどる", 120, True)
def dance(f):
    bt = f / 15.0
    k8 = lambda *v: key(bt, [(i, a) for i, a in enumerate(v)], 8)
    bob = 0.5 - 0.5 * cos(TAU * bt)  # down on every beat
    side = k8(1, -1, 1, -1, 0.0, 0.0, 0, 0)
    spin = 360 * S(6.0, 7.5, bt)
    fr = (rz(spin), np.zeros(3))
    jmp = hop(bt, 6.0, 6.70, 4.4) + hop(bt, 6.70, 7.5, 4.4)
    clapz = k8(0, 0, 0, 0, 1, 1, 0, 0)
    up = k8(0, 0, 0, 0, 0, 0, 0.9, 0.9)
    p = Pose()
    p.t("Hips", z=0.9 - 1.5 * (1 - bob) + jmp)
    squash(p, 2.6 * (0.5 - bob))
    p.loc["Hips"] = p.loc["Hips"] + rz(spin) @ V(3.2 * side, 0, 0)
    p.r("Hips", y=8 * side, x=2)
    p.R("Hips", rz(spin))
    p.r("Spine", y=-6 * side)
    p.r("Chest", y=-7 * side, z=-7 * side)
    p.r("Neck", y=3 * side)
    p.r("Head", y=9 * k8(1, -1, 1, -1, 0.6, -0.6, 0, 0), x=3 * (1 - bob) - 3 * up, z=5 * side)
    for s, k in SIDES:
        tap = sum(
            max(0, sin(np.pi * np.clip((bt - (b0 + 0.42)) / 0.58, 0, 1))) for b0 in ((0, 2) if s == "Right" else (1, 3))
        )  # the free foot lifts and slaps on the next beat
        ft = sum(np.sin(np.pi * np.clip((bt - (b0 + 0.45)) / 0.55, 0, 1)) for b0 in ((4,) if s == "Left" else (5,)))
        tp = max(tap, ft)
        foot(
            p,
            s,
            h=4.0 * tp + jmp,
            pitch=-14 * tp + (10 if jmp > 0.4 else 0) * min(jmp / 2, 1),
            toes=-10 * tp,
            x=0.8 * tp,
            frame=fr,
        )
    q = copy.deepcopy(p)
    u = copy.deepcopy(p)
    for s, k in SIDES:
        g = side * k
        arm(
            p,
            s,
            dn=-10 - 27 * g,
            fw=8,
            eu=28 + 8 * g + 10 * (1 - g * g),
            ef=16 + 26 * (1 - g * g),
            hy=10 + 12 * g,
            sh=4 + 4 * g,
        )
        curl(p, s, 2)  # one paw up, one down
        clapc(q, s, k, abs(cos(np.pi * bt)) ** 1.6)
        arm(u, s, dn=-44 - 5 * sin(TAU * bt), fw=5, eu=22 + 8 * sin(TAU * bt), hy=14, sh=8)
        curl(u, s, -8)
    p = mix(p, q, float(np.clip(clapz, 0, 1)), ARMS)
    p = mix(p, u, float(np.clip(up / 0.9, 0, 1)), ARMS)
    lids(p, up=blink(f, (28,), 120), low=0.98 * S(3.8, 4.1, bt) * (1 - S(5.7, 6.0, bt)))
    jaw(p, 0.45 + 0.45 * k8(0, 0, 0, 0, 0.6, 0.6, 1, 0.8))
    brows(p, 0.6 + 0.6 * up)
    tailwag(p, TAU * bt / 2, 13)
    return p


# ---------------------------------------------------------------- HatToss: the graduation throw
CAPUP, CAPDN = 19, 63


def capfly(f):
    """height, sideways drift and turn of the cap while it is in the air"""
    if f <= CAPUP or f >= CAPDN:
        return None
    u = (f - CAPUP) / (CAPDN - CAPUP)
    return 4 * 48 * u * (1 - u), u


@clip("HatToss", "帽子投げ", 96, False)
def hattoss(f):
    air = hop(f, 17, 31, 9)
    cr = key(
        f,
        [
            (0, 0),
            (11, 1),
            (17, -0.4),
            (22, 0),
            (30, 0),
            (34.5, 0.7),
            (41, 0),
            (60, 0),
            (66, 0.8),
            (74, -0.08),
            (82, 0),
            (95, 0),
        ],
    )
    a = key(f, [(0, 0), (10, 0), (18, 1), (70, 1), (84, 0), (95, 0)])
    back = key(f, [(0, 0), (10, 1), (17, 0), (95, 0)])
    up = key(f, [(0, 0), (17, 0), (24, 1), (48, 1), (60, 0.25), (64, 0), (95, 0)])
    swy = sin(TAU * (f - 33) / 20) * S(33, 37, f) * (1 - S(54, 60, f))
    p = Pose()
    p.t("Hips", z=HIPZ + air - (2.0 if cr > 0 else 4.0) * cr, x=1.6 * swy)
    p.r("Hips", y=3.5 * swy)
    squash(p, 4.0 * cr)
    lean = 11 * max(cr, 0) * (1 - 0.7 * S(55, 62, f)) - 4 * a
    p.r("Hips", x=lean * 0.5)
    p.r("Spine", x=lean * 0.55 - 2 * up)
    p.r("Chest", x=lean * 0.3 - 4 * up)
    p.r("Neck", x=-lean * 0.4 - 4 * up)
    p.r(
        "Head",
        x=-lean * 0.7 - 12 * up + 8 * key(f, [(0, 0), (62, 0), (65.5, 1), (72, -0.25), (79, 0), (95, 0)]),
        y=-4 * sin(TAU * (f - 20) / 40) * up,
        z=5 * sin(TAU * (f - 20) / 40) * up,
    )
    for s, k in SIDES:
        foot(
            p,
            s,
            h=air,
            pitch=(
                key(f, [(0, 0), (14, 0), (17.5, 22), (23, 16), (30, -5), (32.5, 0), (95, 0)])
                if (air > 0 or f < 18)
                else 0
            ),
            toes=None if air <= 0 else -6,
        )
    q = copy.deepcopy(p)
    wig = sin(TAU * (f - 24) / 10) * S(24, 32, f) * (1 - S(56, 64, f))
    paws(p)
    for s, k in SIDES:
        arm(
            q,
            s,
            dn=16 * back - (50 - 6 * k) * a + 4 * wig * (1 + 0.4 * k),
            fw=6 - 26 * back + 6 * a,
            ef=8,
            eu=8 + 16 * a - 7 * wig,
            hy=10 * a - 10 * back + 8 * wig,
            sh=8 * a,
        )
        curl(q, s, -10 * a)
    p = mix(p, q, key(f, [(0, 0), (7, 1), (74, 1), (90, 0), (95, 0)]), ARMS)
    joy = S(30, 34, f) * (1 - S(50, 55, f)) + S(72, 76, f) * (1 - S(86, 91, f))
    lids(
        p, up=max(blink(f, (4,)), key(f, [(0, 0), (62, 0), (64, 1), (66, 1), (68, 0), (95, 0)])), low=0.98 * min(joy, 1)
    )
    gaze(p, 0, 9 * up * (1 - min(joy, 1)))
    jaw(p, key(f, [(0, 0), (13, 0), (19, 1), (61, 1), (66, 0.2), (73, 0.9), (84, 0.6), (92, 0), (95, 0)]))
    brows(p, 1.3 * up)
    tailwag(p, TAU * f / 24, 10 * S(6, 16, f) * (1 - S(80, 92, f)))
    c = capfly(f)
    if c:
        h, u = c
        G, X = fk(p)
        L0 = []
        for ff in (CAPUP, CAPDN):  # where the cap leaves and lands
            z = hattoss.cache.get(ff)
            if z is None:
                pp = hattoss(ff)
                g_, x_ = fk(pp)
                z = (x_["Cap"], g_["Cap"])
                hattoss.cache[ff] = z
            L0.append(z)
        x = (1 - u) * L0[0][0] + u * L0[1][0] + V(0, 0, h) + V(0, -2.5, 0) * sin(np.pi * u)
        R = rotmix(L0[0][1], L0[1][1], u)
        w = S(0.10, 0.30, u) * (1 - S(0.70, 0.90, u))
        spin = axis(V(sin(TAU * u) * 0.10 * w, 0.12 * sin(TAU * u) * w, 1), 360 * S(0.10, 0.90, u))
        R = spin @ rx(-14 * w * cos(TAU * u)) @ R
        p.loc["CapShade"] = V(0, 0, -6)
        par = "Head"
        p.rot["Cap"] = G[par].T @ R
        p.loc["Cap"] = G[par].T @ (x - X[par]) - (B["Cap"]["head"] - B[par]["head"])
    return p


hattoss.cache = {}
# ---------------------------------------------------------------- Sit: bottom on the floor, both feet out in front
OUT = dict(Left=(1.6, -19.5, -58, 13), Right=(1.0, -18.6, -52, 9))  # outward, forward, toes up, toes out


def sittrunk(br=0.0, head=(0, 0, 0), sway=0.0, k=1.0, dz=0.0, lean=0.0):
    p = Pose()
    p.t("Hips", z=HIPZ + (SEAT - HIPZ) * k + dz, y=2.0 * k, x=0.5 * sway)
    p.r("Hips", x=-5 * k + lean * 0.4, y=1.0 * sway)
    p.r("Spine", x=2 * k - 0.5 * br + lean * 0.35)
    p.r("Chest", x=1.5 * k - 1.1 * br + lean * 0.25, y=-1.0 * sway)
    p.t("Chest", z=0.30 * br)
    squash(p, 0.8 * k)
    p.r("Neck", x=0.6 * br)
    p.r("Head", x=1 * k + 0.8 * br + head[0] - lean * 0.6, y=head[1], z=head[2])
    return p


def legout(p, s, u, wig=0.0, lift=5.0):
    """u=0 the standing foot, u=1 out in front on its heel; it travels through the air"""
    x, y, pt, yw = OUT[s]
    return foot(
        p, s, x=x * u, y=y * u, h=lift * sin(np.pi * u), pitch=pt * S(0, 0.9, u) + wig, yaw=yw * u, toes=-0.5 * wig
    )


def seated(br=0.0, wig=(0, 0), head=(0, 0, 0), lid=0.0, sway=0.0):
    p = sittrunk(br, head, sway)
    [legout(p, s, 1.0, wig[i]) for i, (s, _) in enumerate(SIDES)]
    paws(p, 0.15 * br)
    lids(p, up=lid)
    return tail(p)


@clip("SitDown", "すわる", 44, False)
def sitdown(f):
    d = float(key(f, [(0, 0), (4, 0), (12, 1), (43, 1)]))
    hopz = key(f, [(0, 0), (6, 1.6), (12, 0), (14.5, 0.8), (17, 0), (43, 0)])
    lean = key(f, [(0, 0), (7, 12), (13, 2), (20, -9), (27, 3), (34, -1), (40, 0), (43, 0)])
    hd = key(f, [(0, 0), (12, 0), (15, 5), (20, -3), (27, 2), (34, 0), (43, 0)])
    p = sittrunk(
        0,
        (hd, 4 * key(f, [(0, 0), (13, 0), (18, 1), (24, -1), (32, 0), (43, 0)]), 0),
        2.2 * key(f, [(0, 0), (13, 0), (17, -1), (22, 1), (29, -0.3), (35, 0), (43, 0)]),
        d,
        hopz * (0 if f >= 12 and hopz < 0 else 1),
        lean,
    )
    legout(p, "Left", S(12.5, 20.5, f))
    legout(p, "Right", S(16.5, 25.0, f))
    q = copy.deepcopy(p)
    paws(p)
    for s, k in SIDES:
        arm(q, s, dn=9 - 9 * sin(TAU * f / 13 + k), fw=28, ef=46, eu=42, hy=10, sh=5)
        curl(q, s, -6)
    p = mix(p, q, key(f, [(0, 0), (9, 1), (25, 1), (38, 0), (43, 0)]), ARMS)
    lids(p, up=blink(f, (9.5,), hold=1.5))
    jaw(p, 0.6 * key(f, [(0, 0), (13, 0), (18, 1), (26, 1), (33, 0), (43, 0)]))
    brows(p, 1.2 * key(f, [(0, 0), (12, 0), (17, 1), (27, 1), (35, 0), (43, 0)]))
    tailwag(p, 0, 0)
    return p


@clip("SitIdle", "すわって待機", 120, True)
def sitidle(f):
    t = TAU * f / 120
    br = sin(2 * t)
    w1 = key(f, [(0, 0), (10, 0), (15, 12), (20, -8), (25, 12), (30, 0), (119.9, 0)], 120)
    w2 = key(f, [(0, 0), (56, 0), (61, 12), (66, -8), (71, 12), (77, 0), (119.9, 0)], 120)
    both = key(f, [(0, 0), (92, 0), (97, 11), (103, -5), (109, 0), (119.9, 0)], 120)
    p = seated(
        br,
        (w1 + both, w2 + both),
        (
            0.9 * sin(2 * t),
            5 * key(f, [(0, 0), (12, 1), (34, 1), (46, 0), (58, -1), (80, -1), (92, 0), (119.9, 0)], 120)
            + 1.0 * sin(t),
            2.5 * sin(t),
        ),
        blink(f, (42, 100), 120),
        sway=1.3 * sin(t),
    )
    gaze(p, 1.5 * sin(t), -1.5 * sin(t) ** 2)
    tailwag(p, 2 * t, 8)
    return p


CLIPS["StandUp"] = dict(jp="立ちあがる", n=44, loop=False, make=None)
CLIPS = {
    n: CLIPS[n]
    for n in ("Idle", "Walk", "Run", "Jump", "Wave", "Bow", "Talk", "Dance", "HatToss", "SitDown", "SitIdle", "StandUp")
}
RAW = {}
ENDS = {}
SPR = [c[0] for c in CHAINS]


def raw(nme):
    if nme not in RAW:
        c = CLIPS[nme]
        RAW[nme] = (
            [copy.deepcopy(q) for q in raw("SitDown")[::-1]]
            if nme == "StandUp"
            else [c["make"](float(f)) for f in range(c["n"] + (1 if c["loop"] else 0))]
        )
    return RAW[nme]


def done(nme):
    P = [copy.deepcopy(p) for p in raw(nme)]
    return springs(P, CLIPS[nme]["loop"])


def ends(nme):
    if nme not in ENDS:
        ENDS[nme] = copy.deepcopy(done(nme)[0])
    return ENDS[nme]


def seam(P, first, last, n=12):
    """ears, tail and tassel melt into the poses the neighbouring clips begin with"""
    N = len(P)
    for i in range(N):
        for e, w in ((first, 1 - S(0, n, i)), (last, 1 - S(0, n, N - 1 - i))):
            if w > 0:
                P[i] = mix(P[i], e, w, None if w == 1 else SPR)
    return P


def build(names=None, verbose=True):
    out = {}
    for nme, c in CLIPS.items():
        if names and nme not in names:
            continue
        t0 = time.time()
        RAW.pop(nme, None)
        mo.STRETCH.clear()
        raw(nme)
        st = max(mo.STRETCH) if mo.STRETCH else 0
        P = done(nme)
        if not c["loop"]:
            P = seam(
                P, ends("SitIdle" if nme == "StandUp" else "Idle"), ends("SitIdle" if nme == "SitDown" else "Idle")
            )
        out[nme] = P
        if verbose:
            print(f"{nme:9s} frames {len(P):4d} leg overreach {st:5.2f}  {time.time()-t0:4.1f}s", flush=True)
    return out


def save(out):
    for nme, P in out.items():
        R = np.array([[p.rot.get(b, np.eye(3)) for b in NAMES] for p in P])
        T = np.array([[p.loc.get(b, np.zeros(3)) for b in NAMES] for p in P])
        np.savez(f"build/clip_{nme}.npz", R=R, T=T, loop=CLIPS[nme]["loop"], jp=CLIPS[nme]["jp"])


if __name__ == "__main__":
    save(build(sys.argv[1].split(",") if len(sys.argv) > 1 else None))
