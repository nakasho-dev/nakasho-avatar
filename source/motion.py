"""Toolbox for the clips: keyed curves, planted feet, hands on surfaces, and springs for ears, tail and tassel."""

import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys

sys.path.insert(0, ".")
import numpy as np, copy, sdf, shape
from scipy.interpolate import PchipInterpolator
from rig import *
import parts as PT

_lids = lids


def lids(p, up=0.0, low=0.0, sides=("Left", "Right")):
    """1 = shut. The lid stops a hair above the eye's lower rim and the lid line comes forward, so a shut eye is one bold curve"""
    _lids(p, 0.95 * up, low, sides)
    q = S(0.4, 1.0, up)
    if q > 0:
        for s in sides:
            p.loc[s + "Lash"] = p.loc[s + "Lash"] + (EYES[s]["n"] * 0.5 + EYES[s]["u"] * 0.45) * q
    return p


SIDES = (("Left", 1), ("Right", -1))


def ms(s):
    return (lambda a: np.array(a, float)) if s > 0 else mir


def key(f, ks, loop=None):
    """value at frame f of a curve through (frame,value) pairs that eases in and out of every extreme"""
    x = np.array([k[0] for k in ks], float)
    y = np.array([k[1] for k in ks], float)
    if loop:
        x = np.concatenate([x - loop, x, x + loop])
        y = np.concatenate([y, y, y])
        k = np.concatenate([[True], np.diff(x) > 1e-6])
        x, y = x[k], y[k]
        return PchipInterpolator(x, y)(np.mod(f, loop))
    return PchipInterpolator(x, y)(np.clip(f, x[0], x[-1]))


def S(a, b, x):
    return float(ss(x, a, b))


TAU = 2 * np.pi
# ------------------------------------------------ feet
_b = np.load("build/body.npz")["v"]
_s = _b[(_b[:, 0] > 3) & (_b[:, 2] < 3.0)]
_s = _s[shape.footform(_s, 1) < 0.6] - J["ankle"]
SOLE = _s
AZ = J["ankle"][2]
HEEL = -FA * 4.6 + V(0, 0, -AZ)
BALL = (J["ball"] - J["ankle"]) * V(1, 1, 0) + V(0, 0, -AZ)
BALL2 = J["ball"] - J["ankle"]
STRETCH = []  # the toe joint: the heel rises about it and the toes stay flat


def foot(p, side, x=0, y=0, h=0, pitch=0, yaw=0, roll=0, toes=None, frame=None):
    """pitch<0 rocks on the heel (toes up), pitch>0 rolls over the ball (heel up); h lifts the whole foot.
    x is outward from the body's middle, y is backward."""
    s = 1 if side == "Left" else -1
    m = ms(s)
    Y = rz(yaw * s)
    R = Y @ ry(roll * s) @ rx(pitch)
    piv = m(BALL2 if pitch > 0 else HEEL)
    pts = SOLE * [s, 1, 1]
    a = m(J["ankle"]) + V(x * s, y, 0) + Y @ piv - R @ piv
    if pitch <= 0:
        a[2] = -(pts @ R.T)[:, 2].min()
    a[2] += h
    if frame is not None:
        a = frame[1] + frame[0] @ a
        R = frame[0] @ R
    if toes is None:
        toes = -min(pitch, 38) if pitch > 0 else 0
    G, X = fk(p)
    L = np.linalg.norm(a - X[side + "UpperLeg"])
    LM = np.linalg.norm(J["knee"] - J["hip"]) + np.linalg.norm(J["ankle"] - J["knee"])
    STRETCH.append(L - LM)
    leg_ik(p, side, a, R, toes=toes)
    return p


# ------------------------------------------------ arms and hands
def handrot(side, d, n):
    """world turn of a hand whose fingers point along d and whose back faces n"""
    s = 1 if side == "Left" else -1
    m = ms(s)
    d = unit(np.asarray(d, float))
    n = np.asarray(n, float)
    n = unit(n - d * (n @ d))
    w = np.cross(d, n) * s
    return np.column_stack([d, w, n]) @ np.column_stack([m(HD), m(HW), m(HN)]).T


def sethand(p, side, H, share=0.5):
    """give the hand a world turn and let the forearm take part of the twist"""
    G, _ = fk(p)
    s = 1 if side == "Left" else -1
    e = unit(ms(s)(J["wrist"] - J["elbow"]))
    Gl = G[side + "LowerArm"]
    Dm = Gl.T @ H
    q = np.array([Dm[2, 1] - Dm[1, 2], Dm[0, 2] - Dm[2, 0], Dm[1, 0] - Dm[0, 1]])
    w = 1 + np.trace(Dm)
    tw = 2 * np.degrees(np.arctan2(q @ e, w))
    tw = (tw + 180) % 360 - 180
    T = axis(e, tw * share)
    p.rot[side + "LowerArm"] = p.rot.get(side + "LowerArm", np.eye(3)) @ T
    p.rot[side + "Hand"] = T.T @ Dm
    return p


def arm(p, side, dn=0, fw=0, tw=0, ef=0, eu=0, et=0, hx=0, hy=0, hz=0, sh=0, shf=0):
    """angles in degrees, same meaning on both sides: dn lowers, fw swings forward, ef/eu bend the elbow forward/up, sh shrugs"""
    k = 1 if side == "Left" else -1
    O = ry(
        (37 - shape.ARMDEG) * k
    )  # angles count from arms 37 degrees below level, whatever pose the skin was built in
    p.r(side + "Shoulder", y=-sh * k, z=-shf * k)
    p.rot[side + "UpperArm"] = eul(z=-fw * k) @ eul(tw, dn * k) @ O
    p.rot[side + "LowerArm"] = O.T @ eul(z=-ef * k) @ eul(et, -eu * k) @ O
    p.rot[side + "Hand"] = O.T @ eul(hx, -hy * k, -hz * k) @ O
    return p


def curl(p, side, a=12, thumb=0):
    k = 1 if side == "Left" else -1
    p.R(side + "Fingers", axis(ms(k)(HW) * k, a))
    return p


def on_body(x, z):
    c = PT.face_point(x, z, shape.torso)[0]
    return c, sdf.normals(shape.torso, c[None])[0]


_cache = {}


def hand_on(p, side, x, z, d, gap=3.3, space="Chest", lift=0.0, share=0.5, curlv=16):
    """rest the palm on the belly at (x outward, z); d: finger direction"""
    s = 1 if side == "Left" else -1
    m = ms(s)
    k = (round(x, 3), round(z, 3))
    if k not in _cache:
        _cache[k] = on_body(x, z)
    c, n = _cache[k]
    d = unit(np.asarray(d, float))
    d = unit(d - n * (d @ n))
    w = c + n * (gap + lift) - d * 4.2
    G, X = fk(p)
    Gs, Xs = G[space], X[space]
    w = Xs + Gs @ (m(w) - B[space]["head"])
    H = Gs @ handrot(side, m(d), m(n))
    arm_ik(p, side, w)
    sethand(p, side, H, share)
    curl(p, side, curlv)
    return p


def rotmix(A, Bm, t):
    D_ = A.T @ Bm
    w = np.clip((np.trace(D_) - 1) / 2, -1, 1)
    a = np.arccos(w)
    if a < 1e-5:
        return A
    v = np.array([D_[2, 1] - D_[1, 2], D_[0, 2] - D_[2, 0], D_[1, 0] - D_[0, 1]])
    if np.linalg.norm(v) < 1e-6:
        return A if t < 0.5 else Bm
    return A @ axis(v, np.degrees(a) * t)


def mix(a, b, t, only=None):
    """blend two poses (t=0 gives a)"""
    if t <= 0:
        return copy.deepcopy(a)
    o = copy.deepcopy(a)
    for n in set(a.rot) | set(b.rot):
        if only and n not in only:
            continue
        o.rot[n] = rotmix(a.rot.get(n, np.eye(3)), b.rot.get(n, np.eye(3)), t)
    for n in set(a.loc) | set(b.loc):
        if only and n not in only:
            continue
        o.loc[n] = (1 - t) * a.loc.get(n, np.zeros(3)) + t * b.loc.get(n, np.zeros(3))
    if not only:
        o.face = {k: (1 - t) * a.face.get(k, 0) + t * b.face.get(k, 0) for k in set(a.face) | set(b.face)}
    return o


ARMS = {s + b for s in ("Left", "Right") for b in ("Shoulder", "UpperArm", "LowerArm", "Hand", "Fingers")}


def armset(side):
    return {b for b in ARMS if b.startswith(side)}


def blink(f, times, N=None, close=2.0, hold=1.0, open_=2.6):
    v = 0.0
    for t in times:
        for o in ((-N, 0, N) if N else (0,)):
            u = f - t - o
            v = max(v, S(0, close, u) * (1 - S(close + hold, close + hold + open_, u)))
    return v


# ------------------------------------------------ springs
CHAINS = (
    [
        ("LeftEar", 4.6, 0.20, 24),
        ("LeftEarTip", 3.8, 0.20, 30),
        ("RightEar", 4.6, 0.20, 24),
        ("RightEarTip", 3.8, 0.20, 30),
    ]
    + [(f"Tail{i+1}", 2.9 - 0.22 * i, 0.30, 26) for i in range(6)]
    + [("Tassel1", 2.3, 0.16, 80), ("Tassel2", 2.0, 0.20, 75), ("Tassel3", 1.8, 0.22, 75)]
)


def swing(a, b):
    a, b = unit(a), unit(b)
    v = np.cross(a, b)
    c = a @ b
    s = np.linalg.norm(v)
    return np.eye(3) if s < 1e-9 else axis(v, np.degrees(np.arctan2(s, c)))


CAPR = D["capR"]


def obstacle(q):
    """distance from the head (ears included) and from the board of the cap, in the head's own rest space"""
    c = (q - CAP0) @ CAPR
    r = np.abs(c[:, 0]) + np.abs(c[:, 1])
    band = np.maximum((r - 21.6) * 0.75, np.abs(c[:, 2] - 14.4) - 1.0)
    return np.minimum(shape.head(q), band)


def around(q, G, X, off):
    """distance of world points from the head, from the ears as they swing, and (while it is worn) from the board of the cap"""
    un = lambda n: (q - X[n]) @ G[n] + B[n]["head"]
    l = un("Head")
    d = shape.headform(l)
    a = un("RightEar")
    b = un("RightEarTip")
    t = ss((a - mir(EAR0)) @ mir(ED), 8, 20)[:, None]
    d = np.minimum(d, shape.ear(a * (1 - t) + b * t, -1))
    if not off:
        c = (l - CAP0) @ CAPR
        d = np.minimum(d, np.maximum((np.abs(c[:, 0]) + np.abs(c[:, 1]) - 21.6) * 0.75, np.abs(c[:, 2] - 14.4) - 1.0))
    return d


def trunk(q, G, X):
    """distance of world points from the round back, hips and spine blended by height as in the skin"""
    a, b = [(q - X[n]) @ G[n] + B[n]["head"] for n in ("Hips", "Spine")]
    w = ss(b[:, 2], J["spine"][2] - 6.0, J["spine"][2] + 5.5)[:, None]
    r = a * (1 - w) + b * w
    return np.minimum(shape.torso(r), np.minimum(shape.haunch(r, 1), shape.haunch(r, -1)))


TAILGAP = {
    f"Tail{i+1}": np.minimum(
        [2.6, 2.6],
        np.array(
            [shape.torso((np.asarray(TAIL[i]) * (1 - u) + np.asarray(TAIL[i + 1]) * u)[None])[0] for u in (0.5, 1)]
        ),
    )
    for i in range(6)
}


def springs(P, loop=False, fps=30, sub=6, cycles=3):
    """run the springs over a list of poses and write the result into them"""
    n = len(P) - 1 if loop else len(P)
    base = [fk(p) for p in P]
    st = {}
    seq = [i for c in range(cycles) for i in range(n)] if loop else [0] * 30 + list(range(n))
    first = len(seq) - n
    out = [None] * len(P)
    dt = 1 / (fps * sub)
    prev = None
    for step, i in enumerate(seq):
        p = P[i]
        off = np.linalg.norm(p.loc.get("Cap", np.zeros(3))) > 0.3
        G, X = dict(base[i][0]), dict(base[i][1])
        rec = {}
        for nme, hz, ze, lim in CHAINS:
            b = B[nme]
            par = b["parent"]
            Dn = p.rot.get(nme, np.eye(3))
            T = p.loc.get(nme, np.zeros(3))
            xh = X[par] + G[par] @ (b["head"] - B[par]["head"] + T)
            r0 = b["tail"] - b["head"]
            L = np.linalg.norm(r0)
            g0 = G[par] @ Dn
            aim = g0 @ r0
            if nme.startswith("Tassel"):
                aim = L * unit(0.92 * V(0, 0, -1) + 0.08 * unit(aim))
            if nme not in st:
                st[nme] = [xh + aim, np.zeros(3), xh, aim]
            q, v, xo, ao = st[nme]
            w = TAU * hz
            follow = 0.75 if nme.startswith("Tassel") else 0.0
            for k in range(sub):
                t = (k + 1) / sub
                xx = xo + (xh - xo) * t
                q = q + follow * (xh - xo) / sub
                tg = xx + ao + (aim - ao) * t
                acc = w * w * (tg - q) - 2 * ze * w * v
                v = v + acc * dt
                q = q + v * dt
                e = q - xx
                e = e * L / max(np.linalg.norm(e), 1e-6)
                q2 = xx + e
                v = v + (q2 - q) / dt * 0.35
                q = q2
            if nme.startswith("Tassel"):  # never flips over the board
                now = unit(q - xh)
                an = np.degrees(np.arccos(np.clip(-now[2], -1, 1)))
                mx = 46.0
                if an > mx:
                    q = xh + L * (axis(np.cross(V(0, 0, -1), now), mx) @ V(0, 0, -1))
                    v = v * 0.5
            if nme.startswith("Tail") and nme != "Tail1":  # the tail stays outside the back and above the floor
                for _ in range(4):
                    pt = np.stack([xh + (q - xh) * u for u in (0.5, 1.0)])
                    d = trunk(pt, G, X)
                    j = int(np.argmin(d - TAILGAP[nme]))
                    need = TAILGAP[nme][j] - d[j]
                    if need <= 0 and q[2] >= 1.6:
                        break
                    if need > 0:
                        gr = np.array([trunk(pt[j : j + 1] + 0.05 * e, G, X)[0] - d[j] for e in np.eye(3)])
                        q = q + gr / max(np.linalg.norm(gr), 1e-6) * min(need / (0.5 + 0.5 * j), 2.0)
                    q[2] = max(q[2], 1.6)
                    q = xh + (q - xh) * L / np.linalg.norm(q - xh)
                    v = v * 0.7
            if nme.startswith("Tassel"):  # keep clear of the head, the cap and the ears where they are now
                U = (0.4, 0.7, 1.0) if nme != "Tassel3" else (0.35, 0.6, 0.85, 1.0)
                for _ in range(8):
                    pt = np.stack([xh + (q - xh) * u for u in U])
                    dd = around(pt, G, X, off)
                    j = int(np.argmin(dd))
                    need = (2.3 if nme == "Tassel1" else 2.7) - dd[j]
                    if need <= 0:
                        break
                    h = 0.05
                    gr = np.array([around(pt[j : j + 1] + h * e, G, X, off)[0] - dd[j] for e in np.eye(3)])
                    q = q + gr / max(np.linalg.norm(gr), 1e-6) * min(need / U[j], 2.2)
                    q = xh + (q - xh) * L / np.linalg.norm(q - xh)
                    v = v * 0.6
            st[nme] = [q, v, xh, aim]
            now = q - xh
            bend = swing(g0 @ r0, now)
            ang = np.degrees(np.arccos(np.clip((np.trace(bend) - 1) / 2, -1, 1)))
            if ang > lim and not nme.startswith("Tassel1"):
                bend = rotmix(np.eye(3), bend, lim / ang)
            G[nme] = bend @ g0
            X[nme] = xh
            rec[nme] = G[par].T @ G[nme]
        if step >= first:
            out[i] = rec
    if loop:  # close the seam exactly
        for nme, *_ in CHAINS:
            pass
        out[n] = out[0]
    for i, p in enumerate(P):
        for nme, Dn in out[i].items():
            p.rot[nme] = Dn
    return P
