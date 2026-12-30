"""Paint the drawing onto the figure: flat white, one hard grey shade, orange brush marks, ink lines. Every texel knows its 3D place."""

import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys

sys.path.insert(0, ".")
import numpy as np, pickle, sdf, shape, time
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from scipy.interpolate import CubicSpline, PchipInterpolator
from shape import *
import parts as PT

_a = sys.argv[1] if len(sys.argv) > 1 else "1"
OUT = 1024 if _a == "draft" else 2048
SS = 1 if _a == "draft" else int(_a)
S = OUT * SS
t0 = time.time()
M = pickle.load(open("build/merged.pkl", "rb"))
D = PT.DATA
PARTS = D["parts"]
EYES = D["eyes"]
Vv, Nn, F, UV, LP, REG, VP, names, ls, lt = [
    M[k] for k in ("V", "N", "F", "UV", "LP", "REG", "VP", "names", "ls", "lt")
]
# ---------------------------------------------------------------- which texel shows which place
P = np.zeros((S * S, 3), np.float32)
Q = np.zeros((S * S, 3), np.float32)
L = np.zeros((S * S, 2), np.float32)
R = -np.ones(S * S, np.int16)
fpart = VP[np.array([q[0] for q in F])]
uvp = UV * S
for i, q in enumerate(F):
    if REG[i] == "ink":
        continue
    b = ls[i]
    uv = uvp[b : b + lt[i]]
    lp = LP[i]
    for k in range(1, len(q) - 1):
        a_, b_, c_ = uv[0], uv[k], uv[k + 1]
        x0 = int(max(min(a_[0], b_[0], c_[0]) - 1, 0))
        x1 = int(min(max(a_[0], b_[0], c_[0]) + 2, S - 1))
        y0 = int(max(min(a_[1], b_[1], c_[1]) - 1, 0))
        y1 = int(min(max(a_[1], b_[1], c_[1]) + 2, S - 1))
        d = (b_[0] - a_[0]) * (c_[1] - a_[1]) - (c_[0] - a_[0]) * (b_[1] - a_[1])
        if abs(d) < 1e-9:
            continue
        X = np.arange(x0, x1 + 1) + 0.5
        Y = (np.arange(y0, y1 + 1) + 0.5)[:, None]
        w1 = ((X - a_[0]) * (c_[1] - a_[1]) - (c_[0] - a_[0]) * (Y - a_[1])) / d
        w2 = ((b_[0] - a_[0]) * (Y - a_[1]) - (X - a_[0]) * (b_[1] - a_[1])) / d
        w0 = 1 - w1 - w2
        yy, xx = np.nonzero((w0 >= -0.03) & (w1 >= -0.03) & (w2 >= -0.03))
        if not len(yy):
            continue
        W = np.stack([w0[yy, xx], w1[yy, xx], w2[yy, xx]], -1)
        t = (y0 + yy) * S + x0 + xx
        ii = [q[0], q[k], q[k + 1]]
        P[t] = W @ Vv[ii]
        Q[t] = W @ Nn[ii]
        L[t] = W @ lp[[0, k, k + 1]]
        R[t] = fpart[i]
cov = R >= 0
T = np.nonzero(cov)[0]
p = P[T].astype(float)
n = Q[T] / np.maximum(np.linalg.norm(Q[T], axis=1), 1e-6)[:, None]
n = n.astype(float)
l = L[T].astype(float)
r = R[T]
del P, Q, L
print("raster", round(time.time() - t0, 1))
C = np.ones((len(T), 3))
hexc = lambda s: np.array([int(s[i : i + 2], 16) for i in (1, 3, 5)]) / 255
AA = 0.5 / (10.4 * SS * OUT / 2048) * 1.3


def over(ix, col, al):
    al = np.clip(al, 0, 1)[:, None]
    C[ix] = C[ix] * (1 - al) + np.asarray(col) * al


def edge(d, aa=None):
    aa = AA if aa is None else aa
    return np.clip(0.5 - d / (2 * aa), 0, 1)  # 1 inside (d<0), 0 outside


def noise(q, f, seed=0, m=6):
    rs = np.random.RandomState(seed)
    o = np.zeros(len(q))
    for i in range(m):
        k = rs.randn(q.shape[1])
        k *= f * (0.7 + 0.6 * rs.rand()) / np.linalg.norm(k)
        o += np.sin(q @ k + rs.rand() * 6.28)
    return o / np.sqrt(m)


pid = lambda k: names.index(k)
at = lambda k: np.nonzero(r == pid(k))[0]
INK = hexc("#0d0906")
SHADE = hexc("#ddd3c7")
ORANGE = hexc("#ff8b37")
PEACH = hexc("#f8a768")
b = at("body")
h = at("head")
pb, nb, ph, nh = p[b], n[b], p[h], n[h]


class Pen:
    """strokes that lie on the surface: texels are inked by their distance to the nearest point of the line"""

    def __init__(s, ix):
        s.ix = ix
        s.tree = cKDTree(p[ix])

    def line(s, pts, hw, col=INK, al=1.0, wob=0.0, seed=0, dry=0.0, facing=None):
        pts = np.asarray(pts, float)
        u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
        Ln = u[-1]
        m = max(int(Ln / 0.07), 8)
        t = np.linspace(0, Ln, m)
        c = CubicSpline(u, pts)(t) if len(pts) > 2 else pts[0] + (pts[1] - pts[0]) * (t / Ln)[:, None]
        hw = np.atleast_1d(np.asarray(hw, float))
        w = PchipInterpolator(np.linspace(0, 1, len(hw)), hw)(t / Ln) if len(hw) > 1 else np.full(m, hw[0])
        if wob:
            rs = np.random.RandomState(seed)
            w = w * (1 + wob * np.interp(t, np.linspace(0, Ln, max(int(Ln / 0.8), 3)), rs.randn(max(int(Ln / 0.8), 3))))
        near = np.unique(
            np.concatenate(
                [np.asarray(a, int) for a in s.tree.query_ball_point(c[::4], w.max() + 0.6)] + [np.zeros(0, int)]
            )
        )
        if not len(near):
            print("stroke touches nothing", pts[0].round(1))
            return
        q = p[s.ix[near]]
        d, j = cKDTree(c).query(q)
        a = edge(d - w[j]) * al
        if facing is not None:
            a = a * (n[s.ix[near]] @ np.asarray(facing, float) > 0.0)
        if dry:
            a = a * np.clip(
                1.25
                - dry
                * np.clip(
                    noise(
                        np.column_stack(
                            [t[j] * 0.35, d * np.sign((q - c[j]) @ np.cross(n[s.ix[near]].mean(0), c[-1] - c[0])) * 5.0]
                        ),
                        2.2,
                        seed + 5,
                    ),
                    0,
                    2,
                )
                * (t[j] / Ln),
                0,
                1,
            )
        over(s.ix[near], col, a)


B = Pen(b)
H = Pen(h)
bform = lambda q: np.minimum(shape.torso(q), np.minimum(shape.leg(q, 1), shape.leg(q, -1)))
fr = lambda x, z, f=shape.body: PT.face_point(np.asarray(x, float), np.asarray(z, float), f)


def bk(x, z, f=shape.body):
    m = lambda q: f(np.asarray(q) * [1, -1, 1])
    return PT.face_point(np.asarray(x, float), np.asarray(z, float), m) * [1, -1, 1]


sd = lambda y, z, s, f: PT.side_point(np.asarray(y, float), np.asarray(z, float), s, f)


# ---------------------------------------------------------------- grey shade: narrow, soft bands with a dry-brush edge, as in the drawing
def sf(d, w=0.8):
    return 1 - sst(d, -w, w)  # 1 where d<0, soft over +-w


def dry(q, sx=0.35, sz=2.4, seed=3):
    return 0.45 * noise(np.column_stack([q[:, 0] * sx, q[:, 1] * sx, q[:, 2] * sz]), 1.0, seed) + 0.35 * noise(
        q * [1, 1, 0.6], 0.35, seed + 1
    )


br = dry(pb)
dt = shape.torso(pb)
isarm = np.zeros(len(b))
shade = np.zeros(len(b))
azb = np.degrees(np.arctan2(np.abs(pb[:, 0]), -(pb[:, 1] + 0.4)))
for s in (1, -1):
    m = lambda a: a if s > 0 else mir(a)
    da = shape.arm(pb, s)
    arm_ = sst(dt - da, -0.4, 0.8) * sst(pb[:, 0] * s, 11.5, 14.5) * sst(pb[:, 2], 18, 22)
    isarm = np.maximum(isarm, arm_)
    t = (pb - m(J["shoulder"])) @ m(ARM)
    lowside = nb @ m(-HW) * 0.66 - nb @ m(HN) * 0.62
    shade = np.maximum(shade, sf(0.80 + 0.10 * sst(-t, -13, -3) - lowside - 0.05 * br, 0.085) * arm_ * sst(t, 3.5, 7.5))
    pit = (
        sst(-da, -3.4, -1.6)
        * sst(lowside, 0.10, 0.45)
        * sst(-t, -8.5, -6.0)
        * sst(pb[:, 1], -6.5, -2.5)
        * sst(-pb[:, 2], -43, -40)
        * sst(pb[:, 2], 31, 34)
        * sst(pb[:, 0] * s, 9, 12)
    )
    shade = np.maximum(shade, pit * 0.95)  # inside the fold under the arm
    near = sst(pb[:, 0] * s, -0.5, 0.5)
    hd = shape.haunch(pb, s)
    fo = shape.footform(pb, s)
    onfoot = sst(np.minimum(dt, hd) - fo, -0.6, 0.6)
    shade = np.maximum(
        shade,
        sf(0.74 + nb[:, 2] * 0.92 - nb[:, 1] * 0.16 - 0.05 * br, 0.09)
        * near
        * (1 - arm_)
        * sst(pb[:, 1], -9, -3)
        * sst(pb[:, 2], 2.2, 3.4),
    )  # under the haunch
    line = hd * sst(pb[:, 1], 2, -2)
    shade = np.maximum(
        shade,
        sf(hd - (1.0 + 1.6 * sst(-pb[:, 2], -15, -7)) - 0.45 * br, 0.55)
        * sst(hd, 0.05, 0.35)
        * sst(-pb[:, 1], -3, 1)
        * sst(-pb[:, 2], -23, -15)
        * near
        * (1 - arm_)
        * (1 - onfoot)
        * 0.9,
    )  # the belly beside it
    q = pb - m(J["ankle"]) * V(1, 1, 0)
    fw = q @ m(FA)
    shade = np.maximum(
        shade, sf(pb[:, 2] - (1.25 + 0.7 * sst(-fw, -10, 2)) - 0.35 * br, 0.45) * near * onfoot
    )  # low on the feet
    shade = np.maximum(
        shade,
        sf(
            np.where(fo > np.minimum(dt, hd), fo - np.minimum(dt, hd) - 3.4, np.minimum(dt, hd) - fo - 1.1) - 0.4 * br,
            0.8,
        )
        * near
        * sst(-fw, -16, -8)
        * 0.9,
    )  # on the instep below the fold
shade = np.maximum(
    shade,
    sf(0.76 + nb[:, 2] - 0.05 * br, 0.08)
    * (1 - isarm)
    * sst(-pb[:, 2], -14, -9)
    * sst(pb[:, 2], 2.0, 3.0)
    * (
        1
        - np.maximum(
            sst(np.minimum(dt, shape.haunch(pb, 1)) - shape.footform(pb, 1), -0.6, 0.6),
            sst(np.minimum(dt, shape.haunch(pb, -1)) - shape.footform(pb, -1), -0.6, 0.6),
        )
    ),
)  # bottom of the belly
zz = np.interp(azb, [0, 30, 60, 90, 120, 150, 180], [49.6, 49.9, 51.0, 52.4, 53.2, 53.4, 53.4])
shade = np.maximum(shade, sf(zz - pb[:, 2] - 0.55 * br, 0.8) * (1 - isarm))  # under the chin
over(b, SHADE, shade)


def headshade(q, nn):
    br = dry(q, 0.4, 1.6, 13)
    az = np.degrees(np.arctan2(np.abs(q[:, 0]), -(q[:, 1] + 0.8)))
    zb = np.interp(
        az,
        [0, 25, 50, 70, 88, 100, 115, 128, 142, 160, 180],
        [54.8, 55.1, 55.9, 56.7, 57.6, 59.4, 62.4, 63.0, 61.4, 58.9, 58.1],
    )
    lit = -0.60 * nn[:, 1] + 0.80 * nn[:, 2]
    low = (
        sf(lit + 0.40 - 0.04 * br, 0.085)
        * (1 - sst(az, 95, 125))
        * (1 - sst(q[:, 2], 62, 66))
        * (1 - sst(-q[:, 1], 17.0, 20.0))
    )
    return np.maximum(sf(q[:, 2] - zb - 0.75 * br, 1.0), low)


hfm = shape.headform(ph)
he = np.minimum(shape.ear(ph, 1), shape.ear(ph, -1))
isear = he < hfm - 0.15
sh = headshade(ph, nh)
sh = np.maximum(
    sh, 0.9 * sf(he - 1.5 - 0.4 * dry(ph, 0.6, 0.6, 17), 0.7) * sst(-ph[:, 2], -85.5, -82.0) * sst(ph[:, 2], 70.5, 74.5)
)  # and just below the ears
over(h, SHADE, sh * (1 - sst(hfm - he, 0.15, 0.55)))
for k in ("tuftLeft", "tuftRight", "tuftBack"):
    i = at(k)
    over(i, SHADE, headshade(p[i], n[i]))
print("shade", round(time.time() - t0, 1))
# ---------------------------------------------------------------- ears, drawn in the ear's own flat place
EPINK = hexc("#ffa79e")
EDARK = hexc("#ee867c")
ECRES = hexc("#f1938a")
for s in (1, -1):
    m = lambda a: a if s > 0 else mir(a)
    i = np.nonzero(isear & (ph[:, 0] * s > 0))[0]
    q = shape.ear_uv(ph[i], s)
    x, y = q[:, 0], q[:, 1]
    front = (nh[i] @ m(EAR_N)) > 0.02
    ix = h[i]
    aa = AA * 1.0
    bz = 0.10 * noise(q[:, :2], 1.6, 21)
    cx, cy, rx_, ry_ = 1.55, -0.1, 10.2, 12.0
    e = np.sqrt(((x - cx) / rx_) ** 2 + ((y - cy) / ry_) ** 2)
    de = (e - 1) * np.sqrt(rx_ * ry_)
    a = edge(de, aa) * front
    over(ix, EPINK, a)
    e2 = np.sqrt(((x - 3.6) / 8.9) ** 2 + ((y + 1.9) / 10.6) ** 2)
    over(
        ix, EDARK, a * edge((1 - e2) * 9.7 + bz) * np.clip((y - 0.45 * x + 3.0) / 0.8, 0, 1)
    )  # shadow of the upper rim
    e3 = np.sqrt(((x + 4.6) / 3.9) ** 2 + ((y + 3.4) / 5.6) ** 2)
    over(ix, EDARK, a * edge((e3 - 1) * 4.6 + bz) * 0.85)
    ro = np.hypot((x + 0.9) / 4.6, (y + 1.2) / 6.0)
    ri = np.hypot((x + 1.7) / 4.1, (y + 2.0) / 5.6)
    over(ix, ECRES, a * edge((ro - 1) * 5.2) * edge((1 - ri) * 4.8) * np.clip((x + 1.6) / 1.6, 0, 1) * 0.95)
    lowrim = edge(-(de - 0.15)) * sf(y + 10.0 + 0.32 * x + bz * 3, 0.9)
    over(ix, SHADE, lowrim * front)
    back = ~front
    outer = sst(np.sqrt((x / (EAR_A - 0.9)) ** 2 + (y / (EAR_B - 0.9)) ** 2), 0.985, 1.02)
    over(
        ix,
        SHADE,
        np.where(back, 1.0, outer) * sf(y + 8.6 - 0.20 * x - 0.030 * x * x + dry(ph[i], 0.4, 1.2, 19) * 1.1, 1.2) * 0.9,
    )

    def loc(a_, b_):  # point on the ear's front face at (x,y)
        a_ = np.asarray(a_, float)
        b_ = np.asarray(b_, float)
        o = m(EAR_C) + a_[..., None] * m(EAR_S) + b_[..., None] * m(EAR_U)
        pts = []
        for q0 in o.reshape(-1, 3):
            ts = np.linspace(6, -8, 57)
            g = shape.head(q0 + ts[:, None] * m(EAR_N))
            k = int(np.argmax(g < 0)) if (g < 0).any() else 40
            pts.append(q0 + ts[k] * m(EAR_N))
        return sdf.project(shape.head, np.array(pts), 4)

    th = np.radians(np.linspace(190, 62, 13))
    H.line(loc(cx + rx_ * np.cos(th), cy + ry_ * np.sin(th)), [0.10, 0.30, 0.40, 0.40, 0.34, 0.22, 0.04])
    th = np.radians(np.linspace(232, 318, 9))
    H.line(loc(cx + rx_ * np.cos(th), cy + ry_ * np.sin(th)), [0.03, 0.20, 0.27, 0.18, 0.03])
    for X, Y, w in (
        ([-7.9, -5.6, -2.6], [-2.0, 0.2, 1.0], [0.06, 0.24, 0.26, 0.05]),
        ([-7.0, -5.2, -2.8], [-3.1, -1.7, -1.0], [0.05, 0.20, 0.20, 0.04]),
        ([-5.9, -6.2, -5.6, -3.9], [-7.7, -6.0, -4.2, -2.9], [0.05, 0.24, 0.26, 0.05]),
    ):
        H.line(loc(X, Y), w)
    q = bk(np.array([16.9, 18.1, 19.4]) * s, [92.4, 90.6, 88.7], shape.head)
    H.line(q, [0.04, 0.17, 0.04])
print("ears", round(time.time() - t0, 1))
# ---------------------------------------------------------------- face: cheeks, bridge of the nose, chin, halo over the eyes, rim round the nose
hf_ = nh[:, 1] < 0.35
for s in (1, -1):
    c = PT.face_point(17.2 * s, 67.5)[0]
    nn = sdf.normals(shape.headform, c[None])[0]
    u = unit(V(0, 0, 1) - nn * nn[2])
    t_ = np.cross(u, nn)
    q = ph - c
    X, Y = q @ t_, q @ u
    near = np.linalg.norm(q, axis=1) < 8
    e = np.sqrt((X / 4.5) ** 2 + (Y / 2.8) ** 2)
    gr = 0.030 * noise(np.column_stack([X * 0.35, Y * 2.6]), 2.0, 31)
    over(h, hexc("#fbb1ab"), edge((e - 1 + gr) * 3.4, 0.16) * near)
    E = EYES["Left" if s > 0 else "Right"]
    q = ph - E["P"]
    near = (np.abs(q @ E["n"]) < 4) & (np.linalg.norm(q, axis=1) < 11)
    X = (q @ E["r"]) * s
    Y = q @ E["u"]
    th = np.degrees(np.arctan2(Y / PT.EH, X / PT.EW))
    e = np.sqrt((X / PT.EW) ** 2 + (Y / PT.EH) ** 2)
    d = (e - 1) * 4.35
    wd = np.interp(th, [-25, 0, 45, 90, 140, 180], [0.9, 1.15, 1.25, 1.30, 1.10, 0.75])
    over(h, SHADE, edge(d - wd, 0.10) * near * sst(Y, -2.6, -0.8))
x, z = ph[:, 0], ph[:, 2]
up = 71.0 + 2.1 * np.clip(1 - (x / 3.5) ** 2, 0, 1)
lo = 71.0 + 0.85 * np.clip(1 - (x / 3.5) ** 2, 0, 1)
over(h, SHADE, edge(z - up) * edge(lo - z) * (np.abs(x) < 3.5) * hf_)
xx = np.linspace(-3.4, 3.4, 9)
H.line(fr(xx, 71.0 + 0.78 * (1 - (xx / 3.5) ** 2), shape.headform), [0.02, 0.11, 0.13, 0.11, 0.02], hexc("#4a423c"))
over(
    h,
    SHADE,
    edge(np.abs(z - (58.35 + 0.10 * (x / 2) ** 2)) - 0.42 * np.clip(1 - (x / 2.1) ** 2, 0, 1))
    * (np.abs(x) < 2.1)
    * hf_,
)
nv = PARTS["nose"]["v"]
nv = np.concatenate(
    [nv]
    + [
        (nv[list(q)] * np.array(w_)[:, None]).sum(0)[None]
        for q in PARTS["nose"]["f"]
        if len(q) == 4
        for w_ in [
            ((1 - a_) * (1 - b_), a_ * (1 - b_), a_ * b_, (1 - a_) * b_)
            for a_ in np.linspace(0, 1, 7)
            for b_ in np.linspace(0, 1, 7)
        ]
    ]
)
tr = cKDTree(nv)
dn, _ = tr.query(ph[(np.abs(x) < 5) & hf_])
i = np.nonzero((np.abs(x) < 5) & hf_)[0]
over(h[i], INK, edge(dn - 0.62))
xx = np.linspace(-4.0, 4.0, 7)
H.line(bk(xx, 56.9 + 0.25 * (1 - (xx / 4) ** 2), shape.headform), [0.03, 0.15, 0.03])
# ---------------------------------------------------------------- orange: the back marks are lifted straight from the drawing seen from behind
I = Image.open("assets/back_marks.png").convert("RGB")
K = 6
J_ = np.asarray(I.resize((I.width * K, I.height * K), Image.BICUBIC)).astype(float) / 255
sat = J_[..., 0] - J_[..., 2]
m_ = ndi.gaussian_filter(np.clip((sat - 0.30) / 0.30, 0, 1), 1.2)
m_ = np.clip((m_ - 0.40) / 0.20, 0, 1)
lab, k_ = ndi.label(m_ > 0.3)
sz = ndi.sum(m_ > 0.3, lab, range(1, k_ + 1))
keep = np.isin(lab, 1 + np.nonzero(sz > 60)[0])
m_ = m_ * ndi.binary_dilation(keep, iterations=2)
light = ndi.gaussian_filter(np.clip((J_[..., 2] - 0.27) / 0.30, 0, 1), 1.0)
X = (437 - 10 * pb[:, 0] - 240) / 2 * K - 0.5
Y = (1255 - 10 * pb[:, 2] - 740) / 2 * K - 0.5
on = (nb[:, 1] > 0.12) & (isarm < 0.5) & (X > 0) & (X < m_.shape[1] - 1) & (Y > 0) & (Y < m_.shape[0] - 1)
i = np.nonzero(on)[0]
g = ndi.map_coordinates(m_, [Y[i], X[i]], order=1)
lg = ndi.map_coordinates(light, [Y[i], X[i]], order=1)
col = ORANGE * (1 - 0.75 * lg[:, None]) + PEACH * 0.75 * lg[:, None]
al = np.clip(g, 0, 1)[:, None]
C[b[i]] = C[b[i]] * (1 - al) + col * al
print("back marks texels", int((g > 0.5).sum()))


# front marks: broad dry-brush strokes by the armpits and over the flanks, running down along the haunch
def brush(ix, path, hw, nb, seed, start=0.10, end=0.40, gap=0.55, form=shape.torso):
    path = sdf.project(form, np.asarray(path, float), 8)
    u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    Ln = u[-1]
    tt = np.linspace(0, 1, 120)
    c = CubicSpline(u, path)(tt * Ln)
    T_ = np.gradient(c, axis=0)
    T_ /= np.linalg.norm(T_, axis=1)[:, None]
    tr = cKDTree(c)
    near = np.unique(
        np.concatenate([np.asarray(a, int) for a in cKDTree(p[ix]).query_ball_point(c[::3], max(hw) * 1.7)])
    )
    q = p[ix[near]]
    _, j = tr.query(q)
    d = q - c[j]
    lat = np.cross(n[ix[near]], T_[j])
    U = (d * lat).sum(1)
    al = tt[j] * Ln + (d * T_[j]).sum(1)
    t = al / Ln
    w = PchipInterpolator(np.linspace(0, 1, len(hw)), hw)(np.clip(t, 0, 1))
    x = U / w
    rs = np.random.RandomState(seed)
    K = np.linspace(-1.15, 1.15, nb)
    r = lambda: PchipInterpolator(K, rs.rand(nb))(np.clip(x, -1.15, 1.15))
    s0 = start * r() * Ln
    e0 = (1 - end * r() ** 1.3) * Ln
    wob = 0.10 * noise(np.column_stack([al * 0.55, np.sign(x) * 3]), 1.0, seed + 3)
    a = edge(s0 - al) * edge(al - e0) * edge((np.abs(x) - 1 + wob) * w)
    g = r()
    dryk = sst(t, 0.45, 1.0) * gap
    a = a * (1 - sst(dryk - g * 0.9, 0.0, 0.10))
    lt = sst(r(), 0.55, 0.95)[:, None] * 0.5
    i = ix[near]
    col = ORANGE * (1 - lt) + PEACH * lt
    a = a[:, None]
    C[i] = C[i] * (1 - a) + col * a


notarm = b[isarm < 0.5]
for s in (1, -1):
    m = lambda L_: [np.array(q_, float) * [s, 1, 1] for q_ in L_]
    brush(
        notarm,
        m([(19.6, -0.5, 32.0), (18.9, -6.2, 29.8), (16.7, -11.2, 26.2), (14.0, -15.0, 22.0), (12.4, -17.2, 18.6)]),
        [1.5, 2.3, 2.4, 1.9, 1.1],
        9,
        70 if s > 0 else 71,
    )
    brush(
        b,
        (
            m([(11.4, -9.6, 46.2), (12.9, -9.8, 43.2), (14.6, -9.8, 39.2)])
            if s > 0
            else m([(10.7, -10.4, 46.0), (12.0, -10.6, 43.4), (13.5, -10.6, 40.0)])
        ),
        [1.3, 1.9, 1.5] if s > 0 else [1.0, 1.4, 1.1],
        7,
        75 if s > 0 else 73,
        0.30,
        0.50,
        0.9,
        form=shape.body,
    )
print("marks", round(time.time() - t0, 1))
# ---------------------------------------------------------------- ink on the body
for s in (1, -1):
    m = lambda a: a if s > 0 else mir(a)
    bl = lambda q: np.minimum(shape.torso(q), np.minimum(shape.haunch(q, 1), shape.haunch(q, -1)))
    y_ = [8.2, 4.6, 1.2, -2.0, -4.9, -7.2, -8.5, -8.8, -7.9, -5.8, -2.6, 1.6]
    z_ = [28.9, 30.0, 30.1, 29.1, 27.0, 23.6, 19.6, 15.6, 11.7, 8.6, 6.6, 5.8]
    B.line(sd(y_, z_, s, bl), [0.03, 0.16, 0.27, 0.36, 0.44, 0.48, 0.46, 0.38, 0.24, 0.05])  # front of the haunch
    a0 = m(J["ankle"]) * V(1, 1, 0)
    for k in (-1, 1):  # toes
        path = [
            a0 + m(FA) * f_ + m(FS) * (k * sx) + V(0, 0, z0)
            for f_, sx, z0 in (
                (22.2, 2.25, 0.9),
                (22.3, 2.25, 2.6),
                (21.2, 2.22, 4.6),
                (19.2, 2.16, 5.9),
                (17.0, 2.05, 6.2),
                (15.4, 1.95, 6.2),
            )
        ]
        B.line(sdf.project(shape.body, np.array(path), 10), [0.10, 0.30, 0.34, 0.30, 0.04])
    for w_, ln in ((2.15, 4.7), (0, 4.2), (-2.15, 4.7)):  # fingers
        path = [
            m(hp(d_, w_ * (0.90 + 0.012 * d_ * d_ / 2), h_))
            for d_, h_ in ((9.4, -0.9), (9.2, 0.9), (8.0, 2.6), (6.6, 3.2), (ln, 3.6))
        ]
        B.line(sdf.project(shape.body, np.array(path), 10), [0.10, 0.27, 0.31, 0.25, 0.03])
    q = fr(np.array([13.0, 14.6, 15.9]) * s, [45.8, 42.8, 39.6])
    B.line(q, [0.03, 0.24, 0.34, 0.30])  # armpit fold
    q = bk(np.array([3.9, 4.3, 4.1]) * s + 0.4, [13.0, 11.0, 8.6], shape.torso)
    B.line(q, [0.03, 0.20, 0.03])  # beside the tail
print("ink", round(time.time() - t0, 1))
# ---------------------------------------------------------------- eyes
for side, s in PT.SIDES:
    i = at("eye" + side)
    x = (l[i, 0] - 0.5) * 2.5 * PT.EW
    y = (l[i, 1] - 0.5) * 2.5 * PT.EH
    aa = AA * 0.45
    C[i] = 1.0
    over(i, hexc("#d3d3e0"), edge(3.25 - 0.10 * x * s - (y + 0.075 * np.maximum(x * s - 0.6, 0) ** 2), 0.18) * 1.0)
    cx, cy = -1.10 * s, 0.16
    X, Y = x - cx, y - cy
    el = lambda a_, b_, ox=0.0, oy=0.0: (np.sqrt(((X - ox) / a_) ** 2 + ((Y - oy) / b_) ** 2) - 1) * np.sqrt(a_ * b_)
    over(i, INK * 0.6, edge(el(3.92, 4.12), aa))
    k = np.clip((Y + 3.6) / 3.6, 0, 1)[:, None]
    br_ = hexc("#cb7a55") * (1 - k) + hexc("#7a4335") * k
    a = edge(el(3.28, 3.50), aa) * edge(Y - 0.55 + 0.05 * X * X, 0.25)
    C[i] = C[i] * (1 - a[:, None]) + br_ * a[:, None]
    over(i, INK * 0.35, edge(el(2.62, 2.70, 0, 0.42), aa))
    over(i, np.ones(3), edge(el(1.18, 1.12, -1.20, 1.58), aa))
    over(i, hexc("#ffe9df"), edge(el(0.46, 0.52, 2.02, -0.95), aa) * 0.96)
for side, s in PT.SIDES:
    i = at("lidUpper" + side)
    C[i] = 1.0
    i = at("lidLower" + side)
    C[i] = 1.0
# ---------------------------------------------------------------- nose, mouth, tail, cap
i = at("nose")
C[i] = hexc("#ef9087")
q = p[i] - PT.NP
X = q[:, 0]
Y = q @ PT.NAX[2]
over(i, hexc("#e27d76"), edge(Y + 0.55 - 0.10 * X * X, 0.12) * 0.0)
over(i, hexc("#ffecee"), edge((np.sqrt(((X + 0.10) / 1.30) ** 2 + ((Y - 0.62) / 0.55) ** 2) - 1) * 0.8, 0.10))
i = at("mouth")
u = l[i, 0] * 2 - 1
v = 1 - l[i, 1]
C[i] = hexc("#7d2a2c")
tg = np.sqrt((u / 0.56) ** 2 + ((v - 0.95) / 0.42) ** 2)
over(i, hexc("#f08d86"), edge(tg - 1, 0.03))
over(i, hexc("#d96f6c"), edge(tg - 1, 0.03) * edge(np.abs(u) - 0.022, 0.02) * (v > 0.66))
over(i, INK, np.maximum(edge(v - 0.115, 0.012), edge(0.885 - v, 0.012)))
over(i, INK, edge(0.965 - np.abs(u), 0.01))
i = at("tail")
q = n[i]
t = l[i, 1]
C[i] = hexc("#f5e0d3")
bw = 0.05 * noise(np.column_stack([t * 30, l[i, 0] * 0]), 1.0, 51)
over(i, hexc("#cfb0a1"), edge(0.30 + 0.25 * t - (0.62 * q[:, 1] - 0.78 * q[:, 2]) - bw, 0.03))
i = at("capshade")
C[i] = SHADE
CT_ = hexc("#30312c")
CD = hexc("#22231f")
CL = hexc("#4b4c47")
CM = hexc("#373833")
i = at("cap")
q = (p[i] - PT.CAP0) @ PT.CR
nn = n[i] @ PT.CR
x, y, z = q.T
H_ = PT.HD_
dm = np.abs(x) + np.abs(y)
top = z > PT.BZ + PT.BT - 0.32
side = (~top) & (z > PT.BZ + 0.05) & (dm > H_ - 1.6)
under = (~top) & (~side) & (z > PT.BZ - 0.30)
wall = ~(top | side | under)
outer = wall & ((nn[:, 0] * x + nn[:, 1] * y) > 0)
C[i] = CT_
ei = H_ - dm
over(
    i,
    CL,
    top
    * edge(1.05 - ei)
    * edge(ei - (2.9 + 0.35 * noise(q[:, :2], 0.8, 61)), 0.10)
    * edge(x - 0.0 + 0.04 * 0, 0.4)
    * edge(-(H_ * 0.0 - x) - 0.0, 0.4)
    * np.clip((np.abs(y) * 0 + 1), 0, 1),
)
over(i, INK, top * edge(ei - 0.62) * edge(0.0 - ei + 0.0 - 0.02, 0.2) * 0 + top * edge(ei - 0.55))
over(i, hexc("#34352f"), side * 1.0)
over(i, CD, under * 1.0)
az = np.arctan2(x, -y)
rimz = np.interp(
    np.mod(np.arctan2(y, x) + np.pi / 2, 2 * np.pi),
    np.linspace(0, 2 * np.pi, PT.nc + 1),
    np.append(((PT.rim - PT.CAP0) @ PT.CR)[:, 2], ((PT.rim - PT.CAP0) @ PT.CR)[0, 2]),
)
hgt = z - rimz
tot = PT.BZ - rimz
over(
    i,
    CM,
    outer
    * edge(
        hgt - tot * (0.60 + 0.05 * np.sin(az * 3 + 0.6)) - 0.2 * noise(np.column_stack([az * 4, z * 0.4]), 1.0, 62),
        0.05,
    ),
)
over(
    i,
    CL,
    outer
    * edge(np.abs(az * np.sign(np.cos(az) + 1e-9) + 0.98) - 0.075, 0.012)
    * edge(hgt - tot * 0.86, 0.05)
    * edge(0.9 - hgt, 0.05),
)
over(i, INK, outer * np.maximum(edge(np.abs(x) - 0.20) * edge(tot * 0 - (hgt - 0.6), 0.05), edge(hgt - 0.92)))
over(i, hexc("#1a1b17"), (wall & ~outer) * 1.0)
i = at("button")
C[i] = CT_
q = (p[i] - PT.CAP0) @ PT.CR
over(i, CL, edge(np.hypot(q[:, 0] + 0.45, q[:, 1] - 0.4) - 0.9, 0.08) * 0.8)
print("paint", round(time.time() - t0, 1))
# ---------------------------------------------------------------- fill gutters, shrink, save
img = np.zeros((S * S, 3), np.float32)
img[T] = C
img = img.reshape(S, S, 3)
ij = ndi.distance_transform_edt(~cov.reshape(S, S), return_distances=False, return_indices=True)
img = img[ij[0], ij[1]]
if SS > 1:
    img = img.reshape(OUT, SS, OUT, SS, 3).mean((1, 3))
Image.fromarray((np.clip(img[::-1], 0, 1) * 255 + 0.5).astype(np.uint8)).save("build/_new_color.png", optimize=True)
import os

os.replace("build/_new_color.png", "build/mouse_color.png")
print("done", round(time.time() - t0, 1), "s")
