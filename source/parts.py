"""Eyes, lids, lid lines, brows, nose, mouth, whiskers, cap, tassel, tail, fur tufts: built from curves so that they can move."""

import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys

sys.path.insert(0, ".")
import numpy as np, sdf, shape
from shape import V, unit, mir, J, headform, sst
from scipy.interpolate import PchipInterpolator, CubicSpline

PARTS = {}
SIDES = (("Left", 1), ("Right", -1))


def unit_rows(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def grid_faces(nr, nc, wrap=False, flip=False):
    f = []
    for i in range(nr - 1):
        for j in range(nc if wrap else nc - 1):
            a = i * nc + j
            b = i * nc + (j + 1) % nc
            c = (i + 1) * nc + (j + 1) % nc
            d = (i + 1) * nc + j
            f.append((a, d, c, b) if flip else (a, b, c, d))
    return f


def mesh_normals(v, f):
    n = np.zeros_like(v)
    for q in f:
        p = v[list(q)]
        c = np.cross(p[2] - p[0], p[3] - p[1]) if len(q) == 4 else np.cross(p[1] - p[0], p[2] - p[0])
        for i in q:
            n[i] += c
    l = np.linalg.norm(n, axis=1)
    return n / np.maximum(l, 1e-9)[:, None]


def add(name, v, f, uv, region, bones, n=None, weights=None, group="Body", line=0.0, face=None, both=False):
    """face: direction (or per-vertex directions) the front side must look to. line: width of the ink outline (0 = none)"""
    v = np.asarray(v, float)
    f = [tuple(int(i) for i in q) for q in f]
    if face is not None:
        d = np.broadcast_to(np.asarray(face, float), v.shape)
        s = 0
        for q in f[:: max(1, len(f) // 200)]:
            p = v[list(q)]
            c = np.cross(p[1] - p[0], p[2] - p[0]) + (np.cross(p[2] - p[0], p[3] - p[0]) if len(q) == 4 else 0)
            s += np.sign(c @ d[list(q)].mean(0))
        if s < 0:
            f = [tuple(reversed(q)) for q in f]
    n = mesh_normals(v, f) if n is None else np.asarray(n, float)
    w = np.ones((len(v), 1)) if weights is None else np.asarray(weights, float)
    uv = np.asarray(uv, float)
    if both:
        k = len(v)
        f = f + [tuple(i + k for i in reversed(q)) for q in f]
        v = np.vstack([v, v])
        n = np.vstack([n, -n])
        w = np.vstack([w, w])
        uv = np.vstack([uv, uv])
    PARTS[name] = dict(
        v=v,
        f=f,
        uv=uv,
        region=region,
        bones=bones,
        n=n,
        w=w,
        group=group,
        line=np.broadcast_to(np.asarray(line, float), (len(v),)).copy(),
        both=both,
    )


# ------------------------------------------------------------------ point on the face in front view
def face_point(x, z, f=headform, y0=-45, y1=8):
    x = np.atleast_1d(np.asarray(x, float))
    z = np.atleast_1d(np.asarray(z, float))
    x, z = np.broadcast_arrays(x, z)
    ys = np.arange(y0, y1, 0.5)
    g = (
        f(np.stack([np.repeat(x.ravel(), len(ys)), np.tile(ys, x.size), np.repeat(z.ravel(), len(ys))], -1)).reshape(
            x.size, -1
        )
        < 0
    )
    k = np.where(g.any(1), np.argmax(g, 1), len(ys) - 1)
    hi = ys[k].copy()
    lo = hi - 0.5
    xr, zr = x.ravel(), z.ravel()
    for _ in range(18):
        m = 0.5 * (lo + hi)
        v = f(np.stack([xr, m, zr], -1))
        lo = np.where(v > 0, m, lo)
        hi = np.where(v > 0, hi, m)
    return np.stack([xr, hi, zr], -1).reshape(x.shape + (3,))


def side_point(y, z, s=1, f=headform):
    y = np.atleast_1d(np.asarray(y, float))
    z = np.atleast_1d(np.asarray(z, float))
    y, z = np.broadcast_arrays(y, z)
    xs = np.arange(45, -0.5, -0.5)
    g = (
        f(
            np.stack([np.tile(xs, y.size) * s, np.repeat(y.ravel(), len(xs)), np.repeat(z.ravel(), len(xs))], -1)
        ).reshape(y.size, -1)
        < 0
    )
    hi = xs[np.argmax(g, 1)].copy()
    lo = hi + 0.5
    yr, zr = y.ravel(), z.ravel()
    for _ in range(18):
        m = 0.5 * (lo + hi)
        v = f(np.stack([m * s, yr, zr], -1))
        lo = np.where(v > 0, m, lo)
        hi = np.where(v > 0, hi, m)
    return np.stack([hi * s, yr, zr], -1).reshape(y.shape + (3,))


def face_normal(p, f=headform):
    s = p.shape
    return sdf.normals(f, p.reshape(-1, 3)).reshape(s)


def ribbon(c, n, hw, lift=0.0, wdir=None):
    """flat strip of half width hw along the curve c, facing n. Returns v (rows of 2), f, uv, tangent"""
    c = np.asarray(c, float)
    n = unit_rows(np.asarray(n, float))
    T = unit_rows(np.gradient(c, axis=0))
    b = unit_rows(np.cross(n, T)) if wdir is None else wdir
    hw = np.asarray(hw, float)[:, None]
    c = c + n * np.broadcast_to(np.asarray(lift, float), (len(c),))[:, None]
    v = np.stack([c - b * hw, c + b * hw], 1).reshape(-1, 3)
    k = len(c)
    f = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(k - 1)]
    t = np.linspace(0, 1, k)
    uv = np.stack([np.repeat(t, 2), np.tile([0, 1.0], k)], -1)
    return v, f, uv


# ------------------------------------------------------------------ eyes and lids
EYE_X, EYE_Z = 11.35, 74.25
EW, EH, BULGE = 4.80, 4.80, 0.85


def lowline(xo):
    xo = np.asarray(xo, float)
    return -3.72 + 0.115 * xo - 0.08 * (1 - (xo / 4.0) ** 2)  # height of the lower lid's edge, xo = outward


EYES = {}


def eye(side, s):
    P = face_point(s * EYE_X, EYE_Z)[0]
    n = face_normal(P[None])[0]
    n = unit(n * V(0.95, 1, 0.8))
    u = unit(V(0, 0, 1) - n * n[2])
    r = np.cross(u, n)  # u up, r toward the character's left
    if r[0] < 0:
        r = -r

    # how fast the head falls away from the tangent plane on each side of the eye
    def fall(d, L):
        q = P + d * L
        for _ in range(12):
            q = q - n * (headform(q[None])[0] / max(face_normal(q[None])[0] @ n, 0.3))
        return -(q - P) @ n

    kv = 0.5 * (fall(u, EH) + fall(-u, EH)) * 2 / EH**2
    kh = 0.5 * (fall(r, EW) + fall(-r, EW)) * 2 / EW**2
    R = 1 / (2 * BULGE / EH**2 + kv)
    c0 = 1 - (BULGE + EW**2 * kh / 2) / R
    a = EW / np.sqrt(1 - c0 * c0)
    C = P - n * (R - BULGE)
    EYES[side] = dict(P=P, n=n, u=u, r=r, R=R, a=a, C=C)

    def pt(la, mu, k=1.0, o=0.0):
        x = np.sin(la) * (a * k + o)
        q = np.cos(la) * (R * k + o)
        return C + x[..., None] * r + q[..., None] * (np.cos(mu)[..., None] * n + np.sin(mu)[..., None] * u)

    def nr(la, mu):
        x = np.sin(la) / a
        q = np.cos(la) / R
        return unit_rows(x[..., None] * r + q[..., None] * (np.cos(mu)[..., None] * n + np.sin(mu)[..., None] * u))

    nr_, nc = 9, 32
    vs = [C + n * R]
    ns = [n]
    uv = [(0.5, 0.5)]
    ex, ey = 1.25 * EW, 1.25 * EH
    for i in range(1, nr_ + 1):
        t = i / nr_
        for j in range(nc):
            th = 2 * np.pi * j / nc
            X = ex * t * np.cos(th)
            Y = ey * t * np.sin(th)
            h = R * np.sqrt(max(1 - (X / a) ** 2 - (Y / R) ** 2, 0.0))
            vs.append(C + X * r + Y * u + h * n)
            ns.append(unit(X / a**2 * r + Y / R**2 * u + h / R**2 * n))
            uv.append((0.5 + 0.5 * t * np.cos(th), 0.5 + 0.5 * t * np.sin(th)))
    f = [(0, 1 + j, 1 + (j + 1) % nc) for j in range(nc)] + [
        (1 + i * nc + j, 1 + (i + 1) * nc + j, 1 + (i + 1) * nc + (j + 1) % nc, 1 + i * nc + (j + 1) % nc)
        for i in range(nr_ - 1)
        for j in range(nc)
    ]
    add("eye" + side, vs, f, uv, "eye" + side, [side + "Eye"], ns, face=n, group="Face")
    # lids: white shells just outside the eyeball that turn about r. Shut, their edge follows the far rim of the eye
    lam = np.linspace(-1, 1, 17)
    xm = EW * 1.17
    la = np.arcsin(np.clip(lam * xm / a, -1, 1))

    def rim(la_):
        x = np.sin(la_) * a
        h = EH * np.sqrt(np.clip(1 - (x / EW) ** 2, 0, 1))
        q = R * np.cos(la_)
        return np.arcsin(np.clip(h / q, -1, 1))

    mb = rim(la)
    line = np.arcsin(np.clip(lowline(np.sin(la) * a * s) / (R * np.cos(la)), -0.95, 0.95))
    shut = line - np.radians(2.5)
    TURN = (mb - shut).max() + np.radians(3.5)
    EYES[side]["turn"] = float(TURN)
    for kind, sg in (("Upper", 1), ("Lower", -1)):
        rows = []
        rn = []
        ruv = []
        edge = shut + TURN if sg > 0 else line
        span = np.radians(112)
        ts = [0, 0.03, 0.1, 0.25, 0.45, 0.7, 1.0]
        k0 = 0.16 if kind == "Upper" else 0.24
        for t in ts:
            mu = edge + sg * span * t
            rows.append(pt(la, mu, 1.0, k0 + 0.10 * min(t / 0.1, 1.0)))
            rn.append(nr(la, mu))
            ruv.append(np.stack([(lam + 1) / 2, np.full(17, t)], -1))
        v = np.concatenate(rows)
        nn = np.concatenate(rn)
        add(
            "lid" + kind + side,
            v,
            grid_faces(len(ts), 17),
            np.concatenate(ruv),
            "lid" + kind,
            [side + kind + "Lid"],
            nn,
            face=nn,
            group="Face",
        )
    xo = np.linspace(-3.5, 4.3, 17)
    la_ = np.arcsin(xo * s / a)
    mu_ = np.arcsin(lowline(xo) / (R * np.cos(la_))) - np.radians(0.6)
    cc = pt(la_, mu_, 1.0, 0.42)
    cn = nr(la_, mu_)
    v, f, uv = ribbon(
        cc, cn, PchipInterpolator([0, 0.14, 0.45, 0.86, 1], [0.02, 0.12, 0.18, 0.13, 0.02])(np.linspace(0, 1, 17))
    )
    add(
        "lidline" + side,
        v,
        f,
        uv,
        "ink",
        [side + "LowerLid"],
        np.repeat(cn, 2, 0),
        group="Face",
        face=np.repeat(cn, 2, 0),
    )
    # the thick drawn line over the eye: a bridge shape that turns into a cup shape when its bone slides down
    th = np.radians(np.concatenate([np.linspace(-33, 18, 9), np.linspace(26, 154, 23), np.linspace(162, 212, 9)]))
    ct, st = np.cos(th), np.sin(th)  # 0 = outer corner, 90 = top
    ctrl = np.radians([-33, -15, 10, 45, 90, 125, 155, 180, 196, 212])
    hw = PchipInterpolator(ctrl, [0.05, 0.38, 0.50, 0.56, 0.58, 0.52, 0.40, 0.27, 0.17, 0.04])(th)
    off = PchipInterpolator(ctrl, [0.05, 0.10, 0.18, 0.24, 0.26, 0.20, 0.14, 0.10, 0.08, 0.06])(th)
    X = (EW + off) * ct * s
    Y = (EH + off) * st
    dX = -(EW + off) * st * s
    dY = (EH + off) * ct
    L = np.hypot(dX, dY)
    perp = np.stack([dY / L, -dX / L], -1) * s
    vert = np.stack([np.zeros_like(st), np.sign(st) * np.minimum(1 / np.maximum(np.abs(dX) / L, 0.2), 2.4)], -1)
    k = sst(np.abs(st), 0.28, 0.62) * (st > 0)
    cr = perp * (1 - k[:, None]) + vert * k[:, None]

    def on(X_, Y_, o):  # the outermost of head and eyeball, plus o
        q = P + r * X_[:, None] + u * Y_[:, None]
        for _ in range(10):
            q = q - n * (headform(q) / np.maximum(face_normal(q) @ n, 0.3))[:, None]
        h = (q - C) @ n
        e = R * np.sqrt(np.clip(1 - (X_ / a) ** 2 - (Y_ / R) ** 2, 0, 1))
        return q + n * (np.maximum(h, e) - h + o)[:, None]

    A = on(X - cr[:, 0] * hw, Y - cr[:, 1] * hw, 0.34)
    Bv = on(X + cr[:, 0] * hw, Y + cr[:, 1] * hw, 0.34)
    v = np.stack([A, Bv], 1).reshape(-1, 3)
    f = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(th) - 1)]
    w = np.clip(Y / (EH + 0.26), 0, 1)
    W = np.repeat(np.stack([1 - w, w], -1), 2, 0)
    add(
        "lash" + side,
        v,
        f,
        np.stack([np.repeat(np.linspace(0, 1, len(th)), 2), np.tile([0, 1.0], len(th))], -1),
        "ink",
        ["Head", side + "Lash"],
        np.tile(n, (len(v), 1)),
        W,
        group="Face",
        face=n,
        both=True,
    )
    down = -u * (EH + 0.26 + 3.75)
    mid = np.stack([P + down * 0 + u * (EH + 0.26)])[0]
    EYES[side].update(lash=down, puff=BULGE + 0.35)
    # thin line painted on the lower lid is part of its texture; brow above
    bx = np.array([15.3, 14.4, 13.2, 11.9, 10.6, 9.6, 8.7]) * s
    bz = np.array([83.5, 84.6, 85.6, 86.3, 86.5, 86.2, 85.5])
    t = np.linspace(0, 1, 15)
    cs = CubicSpline(np.linspace(0, 1, 7), np.stack([bx, bz], -1))
    q = cs(t)
    c = face_point(q[:, 0], q[:, 1])
    nn = face_normal(c)
    hb = PchipInterpolator([0, 0.12, 0.35, 0.62, 0.85, 1], [0.05, 0.20, 0.36, 0.42, 0.33, 0.10])(t)
    v, f, uv = ribbon(c, nn, hb, 0.30)
    add("brow" + side, v, f, uv, "ink", [side + "Brow"], np.repeat(nn, 2, 0), group="Face", face=np.repeat(nn, 2, 0))
    EYES[side]["brow"] = c[8]


for _sd, _s in SIDES:
    eye(_sd, _s)


# ------------------------------------------------------------------ nose: a soft triangle, wide on top
def ball(c, rad, axes, nu=16, nv=10, shapefn=None):
    v = []
    uv = []
    for i in range(nv + 1):
        ph = np.pi * i / nv
        for j in range(nu):
            th = 2 * np.pi * j / nu
            d = V(np.sin(ph) * np.cos(th), np.sin(ph) * np.sin(th), np.cos(ph))
            d = d if shapefn is None else shapefn(d)
            v.append(np.asarray(c) + (d * rad) @ axes)
            uv.append((j / nu, i / nv))
    mp = np.arange(len(v))
    mp[:nu] = 0
    mp[nv * nu :] = nv * nu
    f2 = []
    for q in grid_faces(nv + 1, nu, True, True):
        g = []
        [g.append(int(mp[i])) for i in q if int(mp[i]) not in g]
        if len(g) >= 3:
            f2.append(tuple(g))
    used = sorted({i for q in f2 for i in q})
    new = {o: i for i, o in enumerate(used)}
    v = np.array(v)[used]
    return v, [tuple(new[i] for i in q) for q in f2], np.array(uv)[used]


NOSE_Z = 67.6
NP = face_point(0.0, NOSE_Z)[0]
nn0 = face_normal(NP[None])[0]
nn0 = unit(V(0, nn0[1], nn0[2] * 0.5 + 0.10))
NAX = np.array([(1, 0, 0), nn0, np.cross((1, 0, 0), nn0)])
if NAX[2, 2] < 0:
    NAX[2] *= -1


def tri(d):
    z = d[2]
    return V(d[0] * (0.70 + 0.36 * z + 0.06 * z * z) * (1.0), d[1] * (0.92 + 0.10 * z), z * (1.0 if z < 0 else 0.86))


v, f, uv = ball(NP + nn0 * 0.55, np.array([3.25, 2.2, 1.95]), NAX, 20, 12, tri)
add("nose", v, f, uv, "nose", ["Head"], face=v - v.mean(0), group="Face", line=0.55)
# ------------------------------------------------------------------ mouth: drawn line that opens; inside with tongue; shape keys
MX = 6.45
MC = 62.65
NC = 41
SC = np.linspace(-1, 1, NC)
SC = np.sign(SC) * np.abs(SC) ** 1.12
_w = PchipInterpolator(
    [0, 0.10, 0.28, 0.52, 0.74, 0.90, 1.0], [0.0, -0.52, -1.12, -1.36, -0.88, 0.10, 0.90]
)  # the closed smile: a soft W


def mouth_shape(half=1.0, smile=1.0, gap=0.0, flat=0.0, rnd=2.0, dz=0.0, t=0.34, bottom=0.62):
    """rows x columns on the face. gap: how far the lower line drops, flat: how much the W straightens"""
    a = np.abs(SC)
    x = SC * MX * half
    W = _w(a) * smile * (1 - flat) + flat * (0.25 * smile - 0.3)
    top = MC + dz + W
    env = np.clip(1 - a**rnd, 0, 1) ** bottom
    low = (
        np.minimum(top, MC + dz + 1.05 * smile * (1 - 0.35 * flat) - 0.2 - (gap + 1.0 * smile) * env)
        if gap > 0
        else top
    )
    k = np.clip(gap / 1.5, 0, 1)
    low = top * (1 - k) + low * k
    fade = np.clip((1 - a) / 0.06, 0.25, 1)
    rows = (
        [(top + t * fade, 0.0), (top, 0.10)]
        + [
            (
                top + (low - top) * u,
                0.05 + 0.85 * np.clip(gap / 3, 0, 1) * np.sin(np.pi * u) ** 0.6 * np.exp(-((x / 2.6) ** 2)),
            )
            for u in (0.12, 0.3, 0.5, 0.7, 0.88)
        ]
        + [
            (low, 0.10 + 0.40 * np.clip(gap / 3, 0, 1) * np.exp(-((x / 1.8) ** 2))),
            (low - t * fade, 0.30 * np.clip(gap / 3, 0, 1) * np.exp(-((x / 1.8) ** 2))),
        ]
    )
    out = []
    for z, o in rows:
        p = face_point(x, z)
        out.append(p + face_normal(p) * np.broadcast_to(0.22 + o, x.shape)[:, None])
    return np.stack(out)


base = mouth_shape()
NR = len(base)
vm = base.reshape(-1, 3)
fm = grid_faces(NR, NC)
fn = face_normal(vm)
rv = np.array([0, 0.08, 0.18, 0.32, 0.5, 0.68, 0.82, 0.92, 1.0])
OPEN = mouth_shape(gap=5.2, flat=0.10)
d = OPEN - base
JAWT = d[7:, NC // 2].mean(0)
# opening follows the round chin: lower lip on Jaw, inside of the mouth on JawMid (a curve through both), both shifts looked up from a table
_L = np.linalg.norm(JAWT)
_t = JAWT / _L
_o = unit(np.cross(_t, V(1, 0, 0)))
_o = _o if _o[1] < 0 else -_o
dn = np.maximum(d @ _o, 0)
_c = dn.max() / 0.55
wm = np.clip(dn / _c, 0, 1)
wj = np.clip(((d @ _t) - 0.5 * _L * wm) / _L, 0, 1 - wm)
wm[:2] = 0
wj[:2] = 0
JAWA = np.linspace(0, 1, 11)
_W = np.stack([wm.ravel(), wj.ravel()], -1)
JAWTAB = [np.zeros((2, 3))]
for a_ in JAWA[1:]:
    JAWTAB.append(np.linalg.lstsq(_W, (mouth_shape(gap=5.2 * a_, flat=0.10 * a_) - base).reshape(-1, 3), rcond=None)[0])
JAWTAB = np.array(JAWTAB)  # (11, mid/jaw, xyz)
for T_ in JAWTAB[1:]:  # on the way the lips keep clear of the chin: push out the worst spot until all is well
    for _ in range(400):
        q = vm + _W @ T_
        k = np.where(_W.sum(1) > 0.12, 0.20 - headform(q), -1)
        i = int(k.argmax())
        if k[i] < 0.004:
            break
        T_ += np.outer(_W[i] / (_W[i] @ _W[i]), face_normal(q[i : i + 1])[0] * k[i] * 0.6)
add(
    "mouth",
    vm,
    fm,
    np.stack([np.tile((SC + 1) / 2, (NR, 1)), np.repeat(1 - rv[:, None], NC, 1)], -1).reshape(-1, 2),
    "mouth",
    ["Head", "JawMid", "Jaw"],
    fn,
    np.stack([1 - wm.ravel() - wj.ravel(), wm.ravel(), wj.ravel()], -1),
    group="Face",
    face=fn,
)
_e = []
for a_, T_ in zip(JAWA, JAWTAB):
    q = vm + _W @ T_
    _e.append(
        (
            round(float(np.abs(q - mouth_shape(gap=5.2 * a_, flat=0.10 * a_).reshape(-1, 3)).max()), 2),
            round(float(headform(q).min()), 2),
        )
    )
print("jaw fit (max error, clearance)", _e)
KEYS = {
    "A": dict(half=0.98, gap=5.6, flat=0.25),
    "I": dict(half=1.10, gap=1.7, flat=0.35, rnd=2.6),
    "U": dict(half=0.42, gap=1.9, flat=1.0, smile=0.5),
    "E": dict(half=1.05, gap=3.3, flat=0.35, rnd=2.4),
    "O": dict(half=0.58, gap=4.3, flat=0.95, smile=0.5),
    "Smile": dict(half=1.18, smile=1.35),
    "Sad": dict(half=0.85, smile=-0.75, flat=0.15, dz=-0.4),
}
PARTS["mouth"]["keys"] = {k: mouth_shape(**a).reshape(-1, 3) for k, a in KEYS.items()}
z = np.linspace(65.6, 62.7, 7)
c = face_point(np.zeros(7), z)
nn = face_normal(c)
v, f, uv = ribbon(c, nn, [0.24] * 6 + [0.30], 0.27)
add("philtrum", v, f, uv, "ink", ["Head"], np.repeat(nn, 2, 0), group="Face", face=np.repeat(nn, 2, 0))
for sd, s in SIDES:
    x = np.linspace(7.55, 5.75, 6) * s
    z = np.array([62.70, 63.12, 63.45, 63.70, 63.82, 63.86])
    c = face_point(x, z)
    nn = face_normal(c)
    v, f, uv = ribbon(c, nn, [0.10, 0.27, 0.33, 0.32, 0.24, 0.10], 0.33)
    add("corner" + sd, v, f, uv, "ink", ["Head"], np.repeat(nn, 2, 0), group="Face", face=np.repeat(nn, 2, 0))


# ------------------------------------------------------------------ whiskers: three tapered strokes a side, standing off the cheeks
def tube(path, rad, nu, ref=V(0.3, 0.2, 1.0), caps=True, flute=None, nfl=8):
    path = np.asarray(path, float)
    n = len(path)
    T_ = unit_rows(np.gradient(path, axis=0))
    v = []
    uv = []
    a = unit(np.cross(T_[0], ref))
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    L /= L[-1]
    for i in range(n):
        a = unit(a - T_[i] * (a @ T_[i]))
        b = np.cross(T_[i], a)
        for j in range(nu):
            t = 2 * np.pi * j / nu
            k = 1 + (0 if flute is None else flute[i] * np.cos(nfl * t))
            v.append(path[i] + rad[i] * k * (np.cos(t) * a + np.sin(t) * b))
            uv.append((j / nu, L[i]))
    f = grid_faces(n, nu, True)
    if caps:
        s = len(v)
        v += [path[0], path[-1]]
        uv += [(0.5, 0), (0.5, 1)]
        f += [(s, (j + 1) % nu, j) for j in range(nu)] + [
            (s + 1, (n - 1) * nu + j, (n - 1) * nu + (j + 1) % nu) for j in range(nu)
        ]
    v = np.array(v)
    q = f[nu * (n // 2)]
    c = np.cross(v[q[1]] - v[q[0]], v[q[2]] - v[q[0]])
    if c @ (v[q[0]] - path[n // 2]) < 0:
        f = [tuple(reversed(q)) for q in f]
    return v, f, np.array(uv), L


WH = [
    ((7.8, 66.3), (17.5, 68.0), (27.4, -7.0, 66.9)),
    ((8.5, 65.2), (18.0, 64.9), (27.9, -7.4, 62.0)),
    ((8.4, 64.1), (16.5, 62.3), (24.6, -8.0, 58.2)),
]  # root, middle and tip as drawn from the front
WHROOT = {}
for sd, s in SIDES:
    vs = []
    fs = []
    us = []
    o = 0
    roots = []
    for (rx_, rz_), (mx_, mz_), tip in WH:
        a = face_point(rx_ * s, rz_)[0]
        m_ = face_point(mx_ * s, mz_)[0]
        m_ = m_ + face_normal(m_[None])[0] * 1.1
        t = np.array(tip) * [s, 1, 1]
        a = a + face_normal(a[None])[0] * 0.10
        u = np.linspace(0, 1, 13)
        c = CubicSpline(
            [0, np.linalg.norm(m_ - a) / (np.linalg.norm(m_ - a) + np.linalg.norm(t - m_)), 1], np.stack([a, m_, t])
        )(u)
        for _ in range(3):
            g = headform(c)
            c = (
                c
                + face_normal(c)
                * np.maximum((0.25 + 0.5 * np.sin(np.pi * np.minimum(u * 1.6, 1))) - g, 0)[:, None]
                * (u > 0.04)[:, None]
            )
        rad = PchipInterpolator([0, 0.1, 0.45, 0.85, 1], [0.05, 0.17, 0.21, 0.12, 0.03])(u)
        v, f, uv, _ = tube(c, rad, 5)
        vs.append(v)
        fs += [tuple(i + o for i in q) for q in f]
        us.append(uv)
        o += len(v)
        roots.append(a)
    WHROOT[sd] = np.mean(roots, 0)
    add("whisker" + sd, np.concatenate(vs), fs, np.concatenate(us), "ink", [sd + "Whisker"], group="Face")


# ------------------------------------------------------------------ fur tufts: jaw, nape and chest. They show as a jagged edge on the silhouette and stay quiet when seen face on
def tuft(p0, form, d, Ln, W, rise, th=0.42):
    """a small pointed lock lying on the surface; its tip stands off by `rise`"""
    n0 = sdf.normals(form, np.asarray(p0, float)[None])[0]
    d = unit(np.asarray(d, float) - n0 * (np.asarray(d, float) @ n0))
    b = unit(np.cross(n0, d))
    u = np.array([-0.30, 0.0, 0.3, 0.58, 0.82, 1.0])
    w = np.array([0.8, 1.0, 0.90, 0.62, 0.30, 0.05]) * W
    v = []
    uv = []
    out = []
    c = np.asarray(p0, float) - d * Ln * 0.30
    q = c
    q = c - n0 * form(c[None])[0]
    path = []
    for i, t in enumerate(u):
        if i:
            q = q + d * Ln * (u[i] - u[i - 1])
        for _ in range(4):
            nn = sdf.normals(form, q[None])[0]
            q = q - nn * form(q[None])[0]
        path.append((q.copy(), nn))
    for i, (q, nn) in enumerate(path):
        t = u[i]
        lift = -0.42 + (rise + 0.42) * max(t, 0) ** 1.5
        c = q + nn * lift
        for j in range(6):
            a = np.pi * 2 * j / 6
            v.append(c + b * w[i] * np.cos(a) + nn * w[i] * th * np.sin(a))
            uv.append((j / 6, (t + 0.3) / 1.3))
            out.append(nn * (0.56 - 0.12 * max(t, 0)) * max(np.sin(a), 0) - b * np.cos(a) * 0.09 - d * 0.12 * max(t, 0))
    q, nn = path[-1]
    v.append(q + nn * rise * 1.03 + d * 0.12)
    uv.append((0.5, 1))
    out.append(nn * 0.40 - d * 0.16)
    f = grid_faces(len(u), 6, True)
    k = len(v) - 1
    f += [(k, (len(u) - 1) * 6 + j, (len(u) - 1) * 6 + (j + 1) % 6) for j in range(6)]
    v = np.array(v)
    w_ = v - v.mean(0)
    vol = sum(w_[q[0]] @ np.cross(w_[q[k]], w_[q[k + 1]]) for q in f for k in range(1, len(q) - 1))
    if vol < 0:
        f = [tuple(reversed(q)) for q in f]
    return v, f, np.array(uv), np.array(out)


def around(az, z, form=headform):
    """point on the form at an angle from the front (degrees, toward the character's left) and a height"""
    a = np.radians(az)
    o = V(0, -1.5, z)
    d = V(np.sin(a), -np.cos(a), 0)
    t = np.linspace(0, 45, 181)
    g = form(o + t[:, None] * d)
    k = int(np.argmax(g > 0))
    return o + d * t[k]


def tufts(name, form, items, bones):
    vs = []
    fs = []
    us = []
    hs = []
    o = 0
    for p0, d, Ln, W, rise in items:
        v, f, uv, h = tuft(p0, form, d, Ln, W, rise)
        vs.append(v)
        fs += [tuple(i + o for i in q) for q in f]
        us.append(uv)
        hs.append(h)
        o += len(v)
    add(name, np.concatenate(vs), fs, np.concatenate(us), "skin2", bones, line=0.62)
    PARTS[name]["hull"] = np.concatenate(hs)


for sd, s in SIDES:
    it = []
    for az_, z, Ln, W, ri in (
        (107, 68.6, 3.6, 1.25, 1.25),
        (110, 65.2, 3.0, 1.05, 1.05),
        (128, 68.2, 3.6, 1.25, 1.25),
        (132, 64.6, 3.0, 1.05, 1.05),
    ):
        it.append((around(az_ * s, z), V(0.10 * s, 0.10, -1), Ln, W, ri))
    tufts("tuft" + sd, headform, it, ["Head"])
tufts(
    "tuftBack",
    headform,
    [(around(180, 67.8), V(0, 0.1, -1), 3.6, 1.25, 1.25), (around(180, 64.4), V(0, 0.1, -1), 3.0, 1.05, 1.05)],
    ["Head"],
)
# ------------------------------------------------------------------ cap: skull part that hugs the head, square board with a corner to the front
TILT = np.radians(3.5)
CT, ST = np.cos(TILT), np.sin(TILT)
CR = np.array([[1, 0, 0], [0, CT, ST], [0, -ST, CT]]).T  # columns: cap axes, tipped back
CAP0 = V(0, 1.4, 95.0)
BZ = 13.4
BT = 2.1
HD_ = 22.0  # board: height over CAP0, thickness, half diagonal


def cp(p):
    return np.asarray(p, float) @ CR.T + CAP0


nc = 48
ph = 2 * np.pi * np.arange(nc) / nc - np.pi / 2  # -90 deg = front


def diamond(h, rc=1.0):
    """distance to the edge of a square standing on its corner (corners at front, back, left, right)"""
    c, s = np.abs(np.cos(ph)), np.abs(np.sin(ph))
    n = 1 + rc * 0.028
    return h / ((c**n + s**n) ** (1 / n))


sn = np.sin(ph)
cs_ = np.cos(ph)
fr = np.clip(-sn, 0, 1)
bk = np.clip(sn, 0, 1)
az = np.arctan2(np.abs(cs_), -sn)  # az: angle from the front
rimz = 95.7 - 3.7 * np.clip(1 - az / np.radians(74), 0, 1) ** 1.7 - 7.0 * bk**1.35
rim = []
for k in range(nc):
    d = V(cs_[k], sn[k], 0)
    o = V(0, 1.4, rimz[k])
    lo, hi = 0.0, 40.0
    for _ in range(40):
        m_ = 0.5 * (lo + hi)
        lo, hi = (m_, hi) if headform((o + d * m_)[None])[0] < 0.55 else (lo, m_)
    rim.append(o + d * max(hi, 13.2))
rim = np.array(rim)
topr = cp(np.stack([11.9 * cs_, 11.9 * sn + 0.4, np.full(nc, BZ - 0.25)], -1))
rings = []
kinds = []


def ring(p, kind):
    rings.append(p)
    kinds.append(kind)


H = HD_
for k in (0.15, 0.35, 0.55, 0.75, 0.9):
    ring(cp(np.stack([diamond(H * k) * cs_, diamond(H * k) * sn, np.full(nc, BZ + BT)], -1)), 0.44 * k / 1.0)
for r_, h_, q_ in (
    (H - 0.30, BZ + BT, 0.44),
    (H - 0.02, BZ + BT - 0.28, 0.47),
    (H, BZ + BT * 0.5, 0.50),
    (H - 0.02, BZ + 0.28, 0.53),
    (H - 0.30, BZ, 0.56),
):
    ring(cp(np.stack([diamond(r_) * cs_, diamond(r_) * sn, np.full(nc, h_)], -1)), q_)
for k in (0.8, 0.62):
    ring(
        cp(
            np.stack(
                [
                    (diamond(H * k) * k + 12.4 * (1 - k)) * cs_,
                    (diamond(H * k) * k + 12.4 * (1 - k)) * sn + 0.4 * (1 - k),
                    np.full(nc, BZ),
                ],
                -1,
            )
        ),
        0.60 + 0.05 * (0.8 - k) / 0.18,
    )
for t, q_ in ((0.0, 0.68), (0.04, 0.69), (0.25, 0.74), (0.5, 0.80), (0.75, 0.86), (0.94, 0.91), (1.0, 0.925)):
    p = topr * (1 - t) + rim * t
    b = np.sin(np.pi * t) * 0.75
    c = p - (V(0, 1.4, 0) + p * [0, 0, 1])
    p = p + unit_rows(c) * b * [1, 1, 0]
    ring(p, q_)
ax = V(0, 1.4, 0)
for t, dr, q_ in ((1.0, 0.75, 0.94), (0.7, 1.0, 0.955), (0.35, 1.0, 0.97), (0.08, 1.0, 0.985)):
    p = topr * (1 - t) + rim * t
    c = unit_rows((p - ax) * [1, 1, 0])
    ring(p - c * dr + V(0, 0, 0.25 if t == 1 else 0), q_)
vs = [cp((0, 0, BZ + BT))]
uvc = [(0.5, 0.5)]
qk = [0.0]
for r_, q_ in zip(rings, kinds):
    vs += list(r_)
    uvc += [(0.5 + 0.5 * q_ * np.cos(a_), 0.5 + 0.5 * q_ * np.sin(a_)) for a_ in ph]
    qk += [q_] * nc
vs.append(rings[-1].mean(0))
uvc.append((0.5, 0.999))
last = len(vs) - 1
f = [(0, 1 + j, 1 + (j + 1) % nc) for j in range(nc)]
for i in range(len(rings) - 1):
    for j in range(nc):
        a = 1 + i * nc + j
        b = 1 + i * nc + (j + 1) % nc
        f.append((a, a + nc, b + nc, b))
f += [(last, 1 + (len(rings) - 1) * nc + (j + 1) % nc, 1 + (len(rings) - 1) * nc + j) for j in range(nc)]
uvc = [
    (j_, q_)
    for (j_, q_) in [(((k - 1) % nc) / nc if 0 < k < last else 0.5, qk[k] if k < last else 1.0) for k in range(len(vs))]
]  # texture place: angle, ring value
line = np.where(np.array([qk[k] if k < last else 1 for k in range(len(vs))]) > 0.90, 0.0, 1.05)
add("cap", vs, f, uvc, "cap", ["Cap"], group="Cap", line=line)
PARTS["cap"]["q"] = np.array([qk[k] if k < last else 1.0 for k in range(len(vs))])
# soft shade that the cap throws on the head: a strip lying on the skull just below the rim, fixed to the cap
s0 = []
s1 = []
for k in range(nc):
    d = V(cs_[k], sn[k], 0)
    a_ = np.linspace(0, 1, 6) * 2.4 + 0.0
    q0 = rim[k] - d * 0.45
    q = q0.copy()
    for _ in range(8):
        q = q + V(0, 0, -0.16) + d * 0.02
        q = q - face_normal(q[None])[0] * (headform(q[None])[0] - 0.10)
    q0 = q0 - face_normal(q0[None])[0] * (headform(q0[None])[0] - 0.14)
    s0.append(q0 + V(0, 0, 0.25))
    s1.append(q)
v = np.concatenate([np.array(s0), np.array(s1)])
fn_ = face_normal(v)
add(
    "capshade",
    v,
    grid_faces(2, nc, True),
    np.stack([np.tile(np.abs(np.arange(nc) * 2 / nc - 1), 2), np.repeat([0.0, 1.0], nc)], -1),
    "shade",
    ["CapShade"],
    fn_,
    group="Cap",
    face=fn_,
)
# normals on the board: keep the corners crisp for the outline
v, f, uv = ball(cp((0, 0, BZ + BT + 0.05)), np.array([2.3, 2.3, 0.62]), CR.T, 20, 8)
add("button", v, f, uv, "button", ["Cap"], face=v - v.mean(0), group="Cap", line=0.42)
RD = V(-1, 0, 0)
zt = BZ + BT + 0.42
ce = H - 1.2
cord = [
    cp(RD * r_ + V(0, y_, z_))
    for r_, y_, z_ in (
        (2.0, 0, zt + 0.15),
        (5, -0.25, zt),
        (10, -0.55, zt),
        (15, -0.5, zt),
        (19, -0.2, zt),
        (ce, 0, zt),
        (ce + 1.0, 0, zt - 0.25),
        (ce + 1.55, 0, zt - 1.1),
        (ce + 1.62, 0, zt - 2.4),
    )
]
v, f, uv, _ = tube(cord, np.full(len(cord), 0.47), 8)
add("cord", v, f, uv, "ink", ["Cap"], group="Cap")
hang0 = np.array(cord[-1])
DOWN = V(0, 0, -1)
KN = 9.6
hz = np.linspace(0, KN, 8)
v1, f1, u1, _ = tube([hang0 + DOWN * h for h in hz], np.full(8, 0.47), 8)
v2, f2, u2 = ball(hang0 + DOWN * (KN + 0.9), np.array([1.55, 1.55, 1.5]), np.eye(3), 14, 9)
vs = [v1, v2]
fs = list(f1) + [tuple(i + len(v1) for i in q) for q in f2]
us = [u1, u2]
o = len(v1) + len(v2)
for k, (a_, rr) in enumerate([(0, 0.0)] + [(2 * np.pi * i / 6 + 0.3, 1.0) for i in range(6)]):  # strands
    out = V(np.cos(a_), np.sin(a_), 0) * rr
    Ls = 10.6 - 0.9 * rr * (0.4 + 0.6 * (k % 2))
    t = np.linspace(0, 1, 8)
    path = [
        hang0 + DOWN * (KN + 1.7 + Ls * q) + out * (0.55 + 1.75 * np.sin(np.pi * min(q * 0.72, 1)) ** 1.0 - 0.25 * q)
        for q in t
    ]
    v, f, uv, _ = tube(path, np.array([0.45, 0.62, 0.70, 0.72, 0.70, 0.60, 0.42, 0.10]), 6)
    vs.append(v)
    fs += [tuple(i + o for i in q) for q in f]
    us.append(uv)
    o += len(v)
v = np.concatenate(vs)
hh = (hang0 - v) @ V(0, 0, 1)
TASSEL = [hang0, hang0 + DOWN * 7.4, hang0 + DOWN * 14.6, hang0 + DOWN * 21.8]


def ss(x, a, b):
    u = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


w2 = ss(hh, 5.2, 9.0)
w3 = ss(hh, 12.4, 16.8)
add(
    "tassel",
    v,
    fs,
    np.concatenate(us),
    "ink",
    ["Tassel1", "Tassel2", "Tassel3"],
    None,
    np.stack([1 - w2, w2 * (1 - w3), w2 * w3], -1),
    group="Cap",
)
# ------------------------------------------------------------------ tail: the S curve of the side drawing
ctrl = np.array(
    [
        (0, 16.5, 13.4),
        (0.8, 22.4, 11.2),
        (3.4, 27.4, 11.4),
        (7.6, 31.2, 14.8),
        (10.8, 33.0, 20.8),
        (12.0, 32.3, 28.2),
        (11.6, 30.2, 35.4),
        (11.4, 29.0, 41.4),
        (13.2, 30.4, 46.4),
        (16.6, 33.2, 49.0),
    ],
    float,
)


def spline(P, n):
    P = np.asarray(P)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1) ** 0.7)])
    return CubicSpline(d, P)(np.linspace(0, d[-1], n))


raw = spline(ctrl, 500)
s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(raw, axis=0), axis=1))])
TL = s_[-1]


def at(t):
    return np.array([np.interp(np.asarray(t) * TL, s_, raw[:, i]) for i in range(3)]).T


nt = 36
tt = np.linspace(0, 1, nt)
rad = PchipInterpolator([0, 0.12, 0.35, 0.6, 0.8, 0.93, 1.0], [2.75, 2.35, 2.05, 1.55, 1.05, 0.62, 0.12])(tt)
v, f, uv, L = tube(at(tt), rad, 12)
NT = 6
TAIL = at(np.linspace(0, 1, NT + 1))
along = np.concatenate([np.repeat(tt, 12), [0, 1]]) * NT
W = np.zeros((len(v), NT))
for i in range(NT):
    lo = ss(along, i - 0.45, i + 0.45) if i > 0 else np.ones_like(along)
    hi = 1 - ss(along, i + 0.55, i + 1.45) if i < NT - 1 else np.ones_like(along)
    W[:, i] = lo * hi
W /= W.sum(1, keepdims=True)
lw = np.interp(along / NT, [0, 0.6, 0.9, 1], [1.0, 0.95, 0.75, 0.6]) * sst(shape.body(v), 0.1, 1.5)
add("tail", v, f, uv, "tail", [f"Tail{i+1}" for i in range(NT)], None, W, line=lw)
DATA = dict(
    parts=PARTS,
    eyes=EYES,
    jawt=JAWT,
    jawa=JAWA,
    jawtab=JAWTAB,
    tail=TAIL,
    tassel=TASSEL,
    cap0=CAP0,
    capR=CR,
    captop=cp((0, 0, BZ + BT)),
    whroot=WHROOT,
)
if __name__ == "__main__":
    for k, p in PARTS.items():
        print(f"{k:16s} v{len(p['v']):5d} f{len(p['f']):5d} {p['region']:10s} {p['bones']}")
    e = EYES["Left"]
    print(
        {k: np.round(e[k], 2) for k in ("R", "a", "n", "P")},
        "eye yaw",
        np.degrees(np.arctan2(e["n"][0], -e["n"][1])).round(1),
        "turn",
        np.degrees(e["turn"]).round(1),
        "JAWT",
        np.round(JAWT, 2),
        "tail",
        np.round(TL, 1),
        "tris",
        sum(len(q) - 2 for p in PARTS.values() for q in p["f"]),
    )
    import pickle

    pickle.dump(DATA, open("build/parts.pkl", "wb"))
