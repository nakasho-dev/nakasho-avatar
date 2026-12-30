"""The drawn mouse as smooth forms. Units: 1 = 10 px of the doubled reference drawing; the figure is about 117 units tall with its cap.
X = the character's left, -Y = front, Z = up. Outlines of head and body are read off the front and side drawings, one ink line inside the drawn edge.
"""

import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.interpolate import CubicSpline
from sdf import *

V = lambda *a: np.array(a, float)


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def mir(v):
    v = np.array(v, float)
    v[0] *= -1
    return v


def sst(x, a, b):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


class Loft:
    """solid whose front outline is w(z) and whose side outline runs from f(z) in front to b(z) behind.
    level cuts are superellipses: exponent n behind, nf(z) in front (below 2 = a more pointed face)"""

    def __init__(s, tab, n=2.0, nf=None, cap=0.35):
        T = np.array(tab, float)
        T = T[np.argsort(T[:, 0])]
        z, w, f, b = T[:, :4].T
        s.n = n
        s.tab = T.round(4).tolist()
        s.nf = (lambda z_: np.full(np.shape(z_), n)) if nf is None else nf
        s.z0, s.z1 = z[0] + cap, z[-1] - cap

        def loop(right, left):
            x = np.concatenate([right, left[::-1][1:-1]])
            zz = np.concatenate([z, z[::-1][1:-1]])
            P = np.column_stack([x, zz])
            P = np.vstack([P, P[:1]])
            t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1) ** 0.6)])
            c = CubicSpline(t, P, bc_type="periodic")
            u = np.linspace(0, t[-1], 6001)
            return c(u), t[len(z) - 1] / t[-1]

        g = np.linspace(z[0] + 1e-3, z[-1] - 1e-3, 700)

        def side(C, k, first):
            m = int(round(k * 6000))
            h = C[: m + 1] if first else C[m:][::-1]
            q = np.maximum.accumulate(h[:, 1])
            q = q + np.arange(len(q)) * 1e-9
            return np.interp(g, q, h[:, 0])

        C, k = loop(w, -w)
        W = 0.5 * (side(C, k, True) - side(C, k, False))
        C, k = loop(b, f)
        B = side(C, k, True)
        Fv = side(C, k, False)
        s.W2 = CubicSpline(g, np.maximum(W, 1e-3) ** 2)
        s.H2 = CubicSpline(g, np.maximum((B - Fv) / 2, 1e-3) ** 2)
        s.C = CubicSpline(g, (B + Fv) / 2)

    def __call__(s, p):
        z = np.clip(p[:, 2], s.z0, s.z1)
        w2 = np.maximum(s.W2(z), 0.5)
        h2 = np.maximum(s.H2(z), 0.5)
        c = s.C(z)
        w = np.sqrt(w2)
        h = np.sqrt(h2)
        a = np.abs(p[:, 0]) / w
        q = (p[:, 1] - c) / h
        b = np.abs(q)
        r = np.sqrt(a * a + b * b) + 1e-9
        n = s.n + (s.nf(z) - s.n) * sst(-q / r, 0.0, 0.75)
        e = np.maximum((a**n + b**n) ** (1 / n), 1e-6)
        ex = (a / e) ** (n - 1) / w
        ey = (b / e) ** (n - 1) / h
        ez = -(
            a**n * (s.W2(z, 1) / (2 * w2)) + b**n * (s.H2(z, 1) / (2 * h2)) + b ** (n - 1) * np.sign(q) * s.C(z, 1) / h
        ) / e ** (n - 1)
        dz = np.abs(p[:, 2] - z)
        out = dz > 0
        ez = np.where(out, 0, ez)
        g = np.sqrt(ex * ex + ey * ey + ez * ez)
        d = (e - 1) / np.maximum(g, 0.02)
        return np.where(out, np.sqrt(np.maximum(d, 0) ** 2 + dz * dz) + np.minimum(d, 0) * 0 + 0.0, d)


class Baked:
    """a form turned into a true distance field on a grid, read back with cubic interpolation"""

    def __init__(s, F, lo, hi, h, name):
        from scipy.ndimage import spline_filter
        import os, hashlib

        lo = np.array(lo, float)
        n = np.ceil((np.array(hi) - lo) / h).astype(int) + 1
        s.lo, s.h, s.n = lo, h, n
        key = hashlib.md5(
            repr((F.tab, F.n, [round(float(F.nf(np.array(z))), 4) for z in range(40, 110, 3)], h, "v3")).encode()
        ).hexdigest()[:10]
        fn = f"build/bake_{name}_{key}.npy"
        if os.path.exists(fn):
            s.g = np.load(fn)
            return
        from skimage.measure import marching_cubes
        from scipy.spatial import cKDTree

        ax = [lo[i] + h * np.arange(n[i]) for i in range(3)]
        P = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
        hh = h * 0.5
        m = (n - 1) * 2 + 1
        Q = np.stack(np.meshgrid(*[lo[i] + hh * np.arange(m[i]) for i in range(3)], indexing="ij"), -1).reshape(-1, 3)
        v = marching_cubes(F(Q).reshape(m).astype(np.float32), 0.0, spacing=(hh,) * 3)[0] + lo
        v = project(F, v, 4)
        N = normals(F, v)
        q0, i = cKDTree(v).query(P)
        q = v[i]
        Nq = N[i]
        for _ in range(3):  # slide the nearest sample along the surface, never far and only if that is closer
            d = P - q
            d -= (d * Nq).sum(1, keepdims=True) * Nq
            l = np.linalg.norm(d, axis=1, keepdims=True)
            st = d / (1 + 0.12 * np.linalg.norm(P - q, axis=1, keepdims=True))
            st *= np.minimum(1, 0.3 / np.maximum(np.linalg.norm(st, axis=1, keepdims=True), 1e-9))
            q2 = project(F, q + st, 1)
            ok = np.linalg.norm(P - q2, axis=1) < np.linalg.norm(P - q, axis=1)
            q = np.where(ok[:, None], q2, q)
        D = np.linalg.norm(P - q, axis=1) * np.where(F(P) < 0, -1, 1)
        s.g = spline_filter(D.reshape(n), order=3).astype(np.float32)
        os.makedirs("build", exist_ok=True)
        np.save(fn + f".{os.getpid()}.npy", s.g)
        os.replace(fn + f".{os.getpid()}.npy", fn)

    def __call__(s, p):
        from scipy.ndimage import map_coordinates

        q = (p - s.lo) / s.h
        c = np.clip(q, 0, s.n - 1.0)
        d = map_coordinates(s.g, c.T, order=3, prefilter=False, mode="nearest")
        return d + np.linalg.norm((q - c) * s.h, axis=1)


# ---------------------------------------------------------------- outlines: height, half width, front, back
HEAD = Loft(
    [
        (98.9, 0, 1.0, 1.0),
        (98.2, 6.6, -6.2, 8.0),
        (96.4, 11.6, -10.9, 12.0),
        (93.0, 16.2, -15.6, 15.3),
        (88.5, 19.4, -19.2, 17.8),
        (83.0, 21.6, -21.6, 19.6),
        (78.0, 23.0, -22.7, 20.4),
        (73.0, 24.3, -23.4, 20.7),
        (68.6, 25.0, -23.6, 20.6),
        (65.5, 24.7, -23.3, 19.9),
        (63.0, 23.7, -22.6, 18.6),
        (60.5, 21.8, -21.2, 16.6),
        (58.0, 18.8, -19.0, 13.9),
        (55.6, 14.2, -15.4, 10.4),
        (54.0, 8.4, -10.0, 6.0),
        (53.3, 0, -2.0, -2.0),
    ],
    2.08,
    lambda z: 2.0 - 0.42 * sst(z, 60, 68) * (1 - sst(z, 82, 94)),
)
HEAD_ = HEAD
HEAD = Baked(HEAD_, (-34, -33, 46), (34, 29, 106), 1.0, "head")
TORSO = Loft(
    [
        (57.4, 0, -0.4, -0.4),
        (56.4, 6.6, -6.6, 6.8),
        (54.0, 10.8, -10.6, 10.6),
        (51.0, 13.2, -12.9, 13.0),
        (46.0, 15.4, -15.6, 15.4),
        (41.0, 17.0, -18.0, 17.4),
        (36.0, 18.4, -19.8, 19.8),
        (31.0, 19.9, -21.0, 21.9),
        (26.0, 21.2, -21.7, 23.5),
        (21.4, 21.8, -21.8, 24.1),
        (16.5, 21.3, -21.0, 23.6),
        (11.0, 18.8, -18.6, 20.6),
        (6.5, 14.0, -14.0, 15.4),
        (3.6, 8.0, -8.0, 8.6),
        (2.6, 0, 0.3, 0.3),
    ],
    2.0,
)
TORSO_ = TORSO
TORSO = Baked(TORSO_, (-31, -31, -6), (31, 33, 66), 1.0, "torso")
# ---------------------------------------------------------------- joints (left side; right side mirrors)
J = {}
J["hips"] = V(0, 3.0, 14.0)
J["spine"] = V(0, 2.4, 24.0)
J["chest"] = V(0, 1.0, 36.0)
J["neck"] = V(0, -0.4, 50.0)
J["head"] = V(0, -0.6, 57.0)
J["headtop"] = V(0, 0.6, 97.0)
J["clav"] = V(5.0, 0.2, 46.0)
J["shoulder"] = V(13.4, -0.8, 45.0)
ARMDEG = 24.0
_a = np.radians(ARMDEG)
ARM = V(np.cos(_a), 0, -np.sin(_a))
J["elbow"] = J["shoulder"] + ARM * 11.0 + V(0, 0.8, 0)
J["wrist"] = J["elbow"] + ARM * 11.4 + V(0, -1.4, 0)
J["hip"] = V(12.6, 5.0, 18.5)
J["knee"] = V(16.4, -4.4, 12.0)
J["ankle"] = V(14.9, 9.4, 5.0)
HD = unit(J["wrist"] - J["elbow"])
HW = unit(V(0, -1, 0) - HD * (-HD[1]))
HN = np.cross(HW, HD)
if HN[2] < 0:
    HN = -HN


def hp(d, w, n=0.0):
    return J["wrist"] + HD * d + HW * w + HN * n


def fdir(deg, drop=0.0):
    a = np.radians(deg)
    return unit(HD * np.cos(a) + HW * np.sin(a) - HN * drop)


# a soft paw: palm and four stubby fingers side by side
FINGERS = [
    (hp(4.6, w, -0.1), fdir(a, 0.10), l, r)
    for w, a, l, r in ((3.2, 12, 3.2, 1.5), (1.1, 4, 4.0, 1.6), (-1.1, -4, 4.0, 1.6), (-3.2, -12, 3.2, 1.5))
]
J["fingers"] = hp(4.4, 0)
J["fingertip"] = hp(8.8, 0)
FA = unit(V(0.155, -1.0, 0))
FS = V(-FA[1], FA[0], 0)  # foot: forward, sideways (outer side for the left foot)
J["ball"] = J["ankle"] * V(1, 1, 0) + FA * 15.0 + V(0, 0, 2.6)
J["toe"] = J["ankle"] * V(1, 1, 0) + FA * 22.6 + V(0, 0, 2.6)
TOES = ((-4.2, 18.2, 2.65), (0, 19.4, 2.8), (4.2, 18.2, 2.65))  # sideways, forward, radius
HAUNCH = (V(14.7, 4.6, 17.4), V(11.9, 14.0, 12.6))


def torso(p):
    return smin(TORSO(p), capsule(p, (0, -0.4, 50), (0, -0.6, 66), 7.4), 3.0)


def haunch(p, s):
    c, r = HAUNCH
    return ellipsoid(p, c * [s, 1, 1], r)


def footform(p, s):
    m = lambda v: v if s > 0 else mir(v)
    fa, fs = m(FA), m(FS)
    ax = np.array([fs, fa, (0, 0, 1)])
    base = m(J["ankle"]) * V(1, 1, 0)
    q = (p - base) @ ax.T
    k = 0.76 + 0.24 * sst(q[:, 1], -6, 12)
    q = q / np.stack([k, np.ones_like(k), np.ones_like(k)], -1)
    foot = superquad(q, V(0, 6.4, 3.0), np.eye(3), (6.3, 12.7, 3.5), 2.3)
    toes = None
    for sx, fw, r in TOES:
        t = ellipsoid(q, (sx, fw, 2.9), (r, r * 1.45, r * 1.08))
        toes = t if toes is None else smin(toes, t, 1.0)
    return smax(smin(foot, toes, 1.3), -p[:, 2], 1.4)


def leg(p, s):
    return smin(haunch(p, s), footform(p, s), 1.8)


def arm(p, s):
    m = lambda v: v if s > 0 else mir(v)
    sh, el, wr = m(J["shoulder"]), m(J["elbow"]), m(J["wrist"])
    d = smin(cone(p, sh, el, 6.0, 4.9), cone(p, el, wr, 4.9, 4.0), 1.0)
    ax = np.array([m(HD), m(HW), m(HN)])
    d = smin(d, superquad(p, m(hp(3.0, 0.0, 0.0)), ax, (4.6, 4.6, 3.6), 2.25), 2.2)
    f = None
    for b, dr, l, r in FINGERS:
        e = cone(p, m(b - dr * 1.6), m(b + dr * (l - r)), r * 1.04, r)
        f = e if f is None else smin(f, e, 0.8)
    return smin(d, f, 1.1)


def body(p):
    d = torso(p)
    l = smin(leg(p, 1), leg(p, -1), 0.8)
    d = smin(d, l, 1.5)
    d = smin(d, arm(p, 1), 2.6)
    return smin(d, arm(p, -1), 2.6)


# ---------------------------------------------------------------- ears: shallow cups that face half forward, half outward
EAR_C = V(28.0, 13.6, 91.9)
EAR_A, EAR_B = 13.8, 14.2
_yaw = np.radians(38)
EAR_N = unit(V(np.sin(_yaw), -np.cos(_yaw), 0.05))
EAR_U = unit(V(0.06, 0.02, 1) - EAR_N * (EAR_N @ V(0.06, 0.02, 1)))
EAR_S = np.cross(EAR_N, EAR_U)
if EAR_S[0] < 0:
    EAR_S = -EAR_S
EARRIM = 1.5
EARDISH = 3.2
EAR_ROOT = (V(17.4, 6.2, 88.0), V(6.6, 4.4, 9.0))


def ear_uv(p, s):
    m = lambda v: v if s > 0 else mir(v)
    ax = np.array([m(EAR_S), m(EAR_U), m(EAR_N)])
    return (p - m(EAR_C)) @ ax.T


def ear(p, s):
    m = lambda v: v if s > 0 else mir(v)
    q = ear_uv(p, s)
    A, B = EAR_A - EARRIM, EAR_B - EARRIM
    e = np.sqrt((q[:, 0] / A) ** 2 + (q[:, 1] / B) ** 2 + 1e-9)
    rr = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2 + 1e-9)
    R = rr / e
    u = np.minimum(e, 1.0)
    slope = 2 * EARDISH * u / R
    cs = 1 / np.sqrt(1 + slope * slope)
    z = (q[:, 2] + EARDISH * (1 - u * u)) * cs
    d = np.sqrt(np.maximum(rr - R, 0) ** 2 + z * z) - (EARRIM - 0.15 * (1 - u * u))
    c, r = EAR_ROOT
    ax = np.array([m(EAR_S), m(EAR_U), m(EAR_N)])
    return smin(d, ellipsoid((p - m(c)) @ ax.T, (0, 0, 0), (5.6, 9.2, 3.4)), 4.0)


def headform(p):
    d = HEAD(p)
    d = smin(d, ellipsoid(p, (0, -22.4, 64.6), (8.6, 5.4, 5.0)), 6.0)
    return smin(d, ellipsoid(p, (0, -25.2, 67.4), (4.0, 4.2, 3.3)), 4.0)


def head(p):
    d = headform(p)
    d = smin(d, ear(p, 1), 2.6)
    return smin(d, ear(p, -1), 2.6)


def toegroove(p, s):
    """1 in the valleys between the toes, 0 elsewhere (the painted toe lines lie there)"""
    m = lambda v: v if s > 0 else mir(v)
    fa, fs = m(FA), m(FS)
    ax = np.array([fs, fa, (0, 0, 1)])
    base = m(J["ankle"]) * V(1, 1, 0)
    q = (p - base) @ ax.T
    ds = np.sort(np.stack([ellipsoid(q, (sx, fw, 2.9), (r, r * 1.45, r * 1.08)) for sx, fw, r in TOES]), 0)
    return np.exp(-(((ds[1] - ds[0]) / 1.5) ** 2)) * sst(q[:, 1], 13.5, 15.5) * (1 - sst(footform(p, s), 0.4, 1.2))
