"""Skeleton, skin weights, forward/inverse kinematics for the drawn mouse. Modelling units, armature axes (X = its left, -Y = front, Z = up)."""

import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys

sys.path.insert(0, ".")
import numpy as np, pickle, sdf, shape
from shape import V, unit, mir, J, HD, HW, HN, FA, FS, FINGERS, EAR_C, EAR_U, EAR_S, EAR_N

D = pickle.load(open("build/parts.pkl", "rb"))
EYES = D["eyes"]
TAIL = D["tail"]
TAS = D["tassel"]
CAP0 = D["cap0"]
JAWT = D["jawt"]
WHROOT = D["whroot"]


def ss(x, a, b):
    u = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


B = {}  # name -> parent, head, tail, z axis hint (roll)


def bone(n, p, h, t, z=(0, -1, 0)):
    B[n] = dict(parent=p, head=np.asarray(h, float), tail=np.asarray(t, float), z=np.asarray(z, float))


bone("Root", None, (0, 0, 0), (0, 0, 8))
bone("Hips", "Root", J["hips"], J["spine"])
bone("Spine", "Hips", J["spine"], J["chest"])
bone("Chest", "Spine", J["chest"], J["neck"])
bone("Neck", "Chest", J["neck"], J["head"])
bone("Head", "Neck", J["head"], J["headtop"])
EAR0 = V(18.6, 6.6, 87.6)
ED = unit(EAR_C - EAR0)
EART = EAR_C + ED * 12.6
for side, m in (("Left", lambda a: np.array(a, float)), ("Right", mir)):
    s = 1 if side == "Left" else -1
    bone(side + "Shoulder", "Chest", m(J["clav"]), m(J["shoulder"]))
    bone(side + "UpperArm", side + "Shoulder", m(J["shoulder"]), m(J["elbow"]))
    bone(side + "LowerArm", side + "UpperArm", m(J["elbow"]), m(J["wrist"]))
    bone(side + "Hand", side + "LowerArm", m(J["wrist"]), m(J["fingers"]), m(HN))
    bone(side + "Fingers", side + "Hand", m(J["fingers"]), m(J["fingertip"]), m(HN))
    bone(side + "UpperLeg", "Hips", m(J["hip"]), m(J["knee"]))
    bone(side + "LowerLeg", side + "UpperLeg", m(J["knee"]), m(J["ankle"]))
    bone(side + "Foot", side + "LowerLeg", m(J["ankle"]), m(J["ball"]), (0, 0, 1))
    bone(side + "Toes", side + "Foot", m(J["ball"]), m(J["toe"]), (0, 0, 1))
    e = EYES[side]
    bone(side + "Eye", "Head", e["C"], e["C"] + e["n"] * e["R"], e["u"])
    bone(side + "UpperLid", "Head", e["C"], e["C"] + unit(e["n"] + e["u"]) * e["R"], e["u"])
    bone(side + "LowerLid", "Head", e["C"], e["C"] + unit(e["n"] - e["u"]) * e["R"], e["u"])
    bone(side + "Lash", "Head", e["P"], e["P"] + unit(e["r"] * s + e["u"]) * 5, e["n"])
    bone(side + "Brow", "Head", e["brow"], e["brow"] + V(s, 0, 0) * 4, (0, -1, 0))
    w0 = WHROOT[side]
    bone(side + "Whisker", "Head", w0, w0 + unit(V(0.93 * s, 0.34, 0)) * 8, (0, 0, 1))
    bone(side + "Ear", "Head", m(EAR0), m(EAR_C), m(EAR_N))
    bone(side + "EarTip", side + "Ear", m(EAR_C), m(EART), m(EAR_N))
JAW0 = V(0, -20.5, 60.6)
bone("Jaw", "Head", JAW0, JAW0 + V(0, -5, -1.5), (0, 0, 1))
bone("Cap", "Head", CAP0, CAP0 + D["capR"] @ V(0, 0, 13))
for i in range(3):
    bone(f"Tassel{i+1}", "Cap" if i == 0 else f"Tassel{i}", TAS[i], TAS[i + 1])
for i in range(6):
    bone(f"Tail{i+1}", "Hips" if i == 0 else f"Tail{i}", TAIL[i], TAIL[i + 1], (1, 0, 0))
bone(
    "CapShade", "Head", CAP0, CAP0 + V(0, 0, 6)
)  # soft shade under the rim: sinks into the head while the cap is in the air
bone("JawMid", "Head", JAW0, JAW0 + V(0, -4, -3), (0, 0, 1))
NAMES = list(B)
IX = {n: i for i, n in enumerate(NAMES)}


# ------------------------------------------------------------------ weights
def skin():
    M = pickle.load(open("build/merged.pkl", "rb"))
    Vv = M["V"]
    VP = M["VP"]
    names = M["names"]
    W = np.zeros((len(Vv), len(NAMES)))
    b = np.nonzero(VP == names.index("body"))[0]
    x = Vv[b]
    dT = shape.torso(x)
    limb = np.zeros(len(b))

    def put(n, w):
        W[b, IX[n]] += w

    for side, s in (("Left", 1), ("Right", -1)):
        m = (lambda a: np.array(a, float)) if s > 0 else mir
        sh, el, wr = m(J["shoulder"]), m(J["elbow"]), m(J["wrist"])
        u1 = unit(el - sh)
        u2 = unit(wr - el)
        hd = m(HD)
        w = ss(dT - shape.arm(x, s), -6.0, 6.0) * ss(x[:, 0] * s, 9.0, 16.0) * ss(x[:, 2], 20.0, 26.0)
        limb += w
        te = (x - el) @ unit(u1 + u2)
        tw = (x - wr) @ unit(u2 + hd)
        lo = ss(te, -4.6, 4.6)
        ha = ss(tw, -2.6, 2.4)
        fi = ss((x - m(J["fingers"])) @ hd, -1.6, 2.2)
        put(side + "UpperArm", w * (1 - lo))
        put(side + "LowerArm", w * lo * (1 - ha))
        put(side + "Hand", w * lo * ha * (1 - fi))
        put(side + "Fingers", w * lo * ha * fi)
        h, k, a = m(J["hip"]), m(J["knee"]), m(J["ankle"])
        fa = m(FA)
        # the haunch fades into the round belly over a wide band, so stepping and sitting stay smooth
        w = ss(dT - shape.leg(x, s), -3.6, 3.8) * ss(-(x[:, 2] - h[2]), -8.0, 4.5) * ss(x[:, 0] * s, 0.0, 4.0)
        limb += w
        kn = ss(-(x - k) @ V(0, 0, 1), -3.4, 3.0)
        base = a * V(1, 1, 0)
        fwd = (x - base) @ fa
        fo = shape.footform(x, s)
        other = np.minimum(dT, shape.haunch(x, s))
        an = ss(other - fo, -2.6, 1.4) * ss(-x[:, 2], -8.6, -5.0)
        to = ss(fwd, 13.4, 17.0)
        put(side + "UpperLeg", w * (1 - kn) * (1 - an))
        put(side + "LowerLeg", w * kn * (1 - an))
        put(side + "Foot", w * an * (1 - to))
        put(side + "Toes", w * an * to)
    rest = np.clip(1 - limb, 0, 1)
    z = x[:, 2]
    s1 = ss(z, J["spine"][2] - 6.0, J["spine"][2] + 5.5)
    s2 = ss(z, J["chest"][2] - 5.5, J["chest"][2] + 5.5)
    s3 = ss(z, J["neck"][2] - 1.6, J["neck"][2] + 4.2)
    cl = ss(np.abs(x[:, 0]), 5.5, 12.5) * ss(z, 38, 46) * 0.75
    put("Hips", rest * (1 - s1))
    put("Spine", rest * s1 * (1 - s2))
    put("Neck", rest * s1 * s2 * s3)
    ch = s1 * s2 * (1 - s3)
    put("Chest", rest * ch * (1 - cl))
    for side, s in (("Left", 1), ("Right", -1)):
        put(side + "Shoulder", rest * ch * cl * (x[:, 0] * s > 0))
    h = np.nonzero(VP == names.index("head"))[0]
    x = Vv[h]
    hf = shape.headform(x)
    used = np.zeros(len(h))
    for side, s in (("Left", 1), ("Right", -1)):
        m = (lambda a: np.array(a, float)) if s > 0 else mir
        t = (x - m(EAR0)) @ m(ED)
        w = ss(hf - shape.ear(x, s), -0.8, 5.5) * (x[:, 0] * s > 0)
        tip = ss(t, 8.0, 20.0)
        W[h, IX[side + "Ear"]] = w * (1 - tip)
        W[h, IX[side + "EarTip"]] = w * tip
        used += w
    cw = (
        0.16
        * ss(-x[:, 1], 13.5, 18.0)
        * ss(x[:, 2], 54.5, 58.0)
        * ss(-x[:, 2], -65.0, -61.5)
        * ss(-np.abs(x[:, 0]), -8.0, -2.5)
    )  # the chin sinks a little as the mouth opens, so its outline stays behind the lips
    W[h, IX["Jaw"]] = cw
    W[h, IX["Head"]] = 1 - used - cw
    for k, p in D["parts"].items():
        i = np.nonzero(VP == names.index(k))[0]
        for j, bn in enumerate(p["bones"]):
            W[i, IX[bn]] = p["w"][:, j]
    F = np.array([q for q in M["F"] if len(q) == 4 and VP[q[0]] == names.index("body")])
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]])
    e = np.unique(np.concatenate([e, e[:, ::-1]]), axis=0)
    n = len(Vv)
    from scipy.sparse import coo_matrix

    A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)).tocsr()
    dg = np.maximum(np.asarray(A.sum(1)).ravel(), 1)
    for _ in range(8):
        W[b] = 0.5 * W[b] + 0.5 * ((A @ W) / dg[:, None])[b]
    o = np.argsort(-W, axis=1)[:, :4]
    w4 = np.take_along_axis(W, o, 1)
    w4[w4 < 0.004] = 0
    w4 /= w4.sum(1, keepdims=True)
    W2 = np.zeros_like(W)
    np.put_along_axis(W2, o, w4, 1)
    return M, W2


# ------------------------------------------------------------------ kinematics
def rx(a):
    a = np.radians(a)
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(a):
    a = np.radians(a)
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rz(a):
    a = np.radians(a)
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def axis(v, a):
    v = unit(v)
    a = np.radians(a)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def eul(x=0, y=0, z=0):
    return rz(z) @ ry(y) @ rx(x)


class Pose:
    """rot[b]: turn of bone b about armature axes, carried along by its parent. loc[b]: shift in the parent's frame. face[k]: shape key"""

    def __init__(s):
        s.rot = {}
        s.loc = {}
        s.face = {}

    def r(s, b, x=0, y=0, z=0):
        s.rot[b] = eul(x, y, z) @ s.rot.get(b, np.eye(3))
        return s

    def R(s, b, M):
        s.rot[b] = M @ s.rot.get(b, np.eye(3))
        return s

    def t(s, b, x=0, y=0, z=0):
        s.loc[b] = s.loc.get(b, np.zeros(3)) + V(x, y, z)
        return s


def fk(p):
    G = {}
    X = {}
    for n in NAMES:
        b = B[n]
        par = b["parent"]
        Dn = p.rot.get(n, np.eye(3))
        T = p.loc.get(n, np.zeros(3))
        if par is None:
            G[n] = Dn
            X[n] = b["head"] + T
        else:
            X[n] = X[par] + G[par] @ (b["head"] - B[par]["head"] + T)
            G[n] = G[par] @ Dn
    return G, X


def leg_ik(p, side, ankle, foot=np.eye(3), pole=None, toes=0):
    """bend hip and knee so the ankle reaches a point; foot keeps a world orientation"""
    G, X = fk(p)
    h = X[side + "UpperLeg"]
    H, K, A = [B[side + q]["head"] for q in ("UpperLeg", "LowerLeg", "Foot")]
    L1, L2 = np.linalg.norm(K - H), np.linalg.norm(A - K)
    d = np.asarray(ankle, float) - h
    L = np.clip(np.linalg.norm(d), abs(L1 - L2) + 0.05, (L1 + L2) * 0.9995)
    u = unit(d)
    s = 1 if side == "Left" else -1
    po = G["Hips"] @ V(0.40 * s, -1, 0.10) if pole is None else np.asarray(pole, float)
    po = unit(po - u * (po @ u))
    ca = (L1 * L1 + L * L - L2 * L2) / (2 * L1 * L)
    k = h + u * L1 * ca + po * L1 * np.sqrt(max(1 - ca * ca, 0))
    a = h + u * L

    def frame(a0, k0, b0):
        e1 = unit(k0 - a0)
        e2 = unit(b0 - k0)
        hx = unit(np.cross(e1, e2))
        return e1, e2, hx

    e1, e2, hx = frame(H, K, A)
    f1, f2, gx = frame(h, k, a)
    if np.linalg.norm(np.cross(f1, f2)) < 1e-4:
        gx = unit(np.cross(f1, -po))
    Gu = np.column_stack([f1, gx, np.cross(f1, gx)]) @ np.column_stack([e1, hx, np.cross(e1, hx)]).T
    Gl = np.column_stack([f2, gx, np.cross(f2, gx)]) @ np.column_stack([e2, hx, np.cross(e2, hx)]).T
    p.rot[side + "UpperLeg"] = G["Hips"].T @ Gu
    p.rot[side + "LowerLeg"] = Gu.T @ Gl
    p.rot[side + "Foot"] = Gl.T @ foot
    p.rot[side + "Toes"] = rx(toes)
    return p


def arm_ik(p, side, wrist, pole=None, hand=None):
    G, X = fk(p)
    h = X[side + "UpperArm"]
    H, K, A = [B[side + q]["head"] for q in ("UpperArm", "LowerArm", "Hand")]
    L1, L2 = np.linalg.norm(K - H), np.linalg.norm(A - K)
    d = np.asarray(wrist, float) - h
    L = np.clip(np.linalg.norm(d), abs(L1 - L2) + 0.05, (L1 + L2) * 0.9995)
    u = unit(d)
    s = 1 if side == "Left" else -1
    po = G["Chest"] @ V(0.75 * s, 0.55, -0.6) if pole is None else np.asarray(pole, float)
    po = unit(po - u * (po @ u))
    ca = (L1 * L1 + L * L - L2 * L2) / (2 * L1 * L)
    k = h + u * L1 * ca + po * L1 * np.sqrt(max(1 - ca * ca, 0))
    a = h + u * L
    e1 = unit(K - H)
    e2 = unit(A - K)
    hx = unit(V(0.1, -1, 0.2) * [s, 1, 1])
    hx = unit(hx - e1 * (hx @ e1))
    hx2 = unit(hx - e2 * (hx @ e2))
    f1 = unit(k - h)
    f2 = unit(a - k)
    gx = np.cross(f1, f2)
    gx = unit(gx) if np.linalg.norm(gx) > 1e-5 else unit(np.cross(f1, -po))
    sg = 1 if s > 0 else -1
    gx = gx * sg
    # the arm is built straight, so its bending axis is chosen: the elbow points down and back, the inside of the elbow looks forward/up
    ax0 = np.cross(e1, unit(V(0, -1, 0.35) - e1 * (e1 @ V(0, -1, 0.35)))) * sg
    ax1 = np.cross(e2, unit(V(0, -1, 0.35) - e2 * (e2 @ V(0, -1, 0.35)))) * sg
    Gu = np.column_stack([f1, gx, np.cross(f1, gx)]) @ np.column_stack([e1, ax0, np.cross(e1, ax0)]).T
    Gl = np.column_stack([f2, gx, np.cross(f2, gx)]) @ np.column_stack([e2, ax1, np.cross(e2, ax1)]).T
    par = side + "Shoulder"
    p.rot[side + "UpperArm"] = G[par].T @ Gu
    p.rot[side + "LowerArm"] = Gu.T @ Gl
    if hand is not None:
        p.rot[side + "Hand"] = Gl.T @ hand
    return p


def deform(p, Vv, Nn, W, O=None):
    """positions, normals and (if given) the outline offsets of a pose"""
    G, X = fk(p)
    P = np.zeros_like(Vv)
    Q = np.zeros_like(Nn)
    H = None if O is None else np.zeros_like(O)
    for n in NAMES:
        w = W[:, IX[n]]
        i = w > 0
        if i.any():
            wi = w[i, None]
            P[i] += wi * ((Vv[i] - B[n]["head"]) @ G[n].T + X[n])
            Q[i] += wi * (Nn[i] @ G[n].T)
            if H is not None:
                H[i] += wi * (O[i] @ G[n].T)
    Q /= np.maximum(np.linalg.norm(Q, axis=1), 1e-9)[:, None]
    return (P, Q) if O is None else (P, Q, H)


def lids(p, up=0.0, low=0.0, sides=("Left", "Right")):
    """0 open, 1 shut. up: upper lid comes down (blink) and carries the lid line; low: lower lid comes up (smiling eyes)"""
    for s in sides:
        e = EYES[s]
        T = np.degrees(e["turn"])
        q = 0.0
        if up:
            p.rot[s + "UpperLid"] = axis(e["r"], T * up)
            q = up
        if low:
            p.rot[s + "LowerLid"] = axis(e["r"], -T * low)
            q = max(q, 0.25 * low)
        if q:
            p.loc[s + "Lash"] = e["lash"] * q + e["n"] * e["puff"] * np.sin(np.pi * np.clip(q, 0, 1)) ** 0.8
    return p


def gaze(p, yaw=0, pitch=0):
    """+yaw looks to the character's left, +pitch looks up"""
    for s in ("Left", "Right"):
        e = EYES[s]
        p.rot[s + "Eye"] = axis(e["u"], yaw) @ axis(e["r"], -pitch)
    return p


def jaw(p, a):
    """0 shut, 1 wide open: the lower lip slides down along the round chin"""
    a = float(np.clip(a, 0, 1))
    p.loc["JawMid"], p.loc["Jaw"] = [
        np.array([np.interp(a, D["jawa"], D["jawtab"][:, k, c]) for c in range(3)]) for k in (0, 1)
    ]
    return p


def brows(p, up=0, tilt=0, sides=("Left", "Right")):
    """up in units; tilt>0 worried (inner ends up), <0 determined"""
    for s in sides:
        k = 1 if s == "Left" else -1
        p.loc[s + "Brow"] = V(0, 0.10 * up, up)
        p.rot[s + "Brow"] = axis(EYES[s]["n"], tilt * k * -1)
    return p


if __name__ == "__main__":
    M, W = skin()
    np.savez_compressed("build/weights.npz", W=W.astype(np.float32), names=np.array(NAMES))
    print(
        "bones",
        len(NAMES),
        "verts",
        len(W),
        "sum",
        W.sum(1).min().round(4),
        W.sum(1).max().round(4),
        "influences",
        np.bincount((W > 0).sum(1)),
    )
    print(
        "leg reach",
        round(float(np.linalg.norm(J["knee"] - J["hip"]) + np.linalg.norm(J["ankle"] - J["knee"])), 2),
        "rest",
        round(float(np.linalg.norm(J["ankle"] - J["hip"])), 2),
        "arm",
        round(float(np.linalg.norm(J["elbow"] - J["shoulder"]) + np.linalg.norm(J["wrist"] - J["elbow"])), 2),
    )
