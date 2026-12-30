"""measures the finished clips: feet, floor, hands, seams, cap. One line per clip."""

import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys

sys.path.insert(0, ".")
import numpy as np, pickle, shape, rig
from rig import B, NAMES, IX, Pose, fk, ss, J

ORDER = ["Idle", "Walk", "Run", "Jump", "Wave", "Bow", "Talk", "Dance", "HatToss", "SitDown", "SitIdle", "StandUp"]
M = pickle.load(open("build/merged.pkl", "rb"))
W = np.load("build/weights.npz")["W"].astype(float)
VV = M["V"]
VP = M["VP"]
names = M["names"]


def load(n):
    z = np.load(f"build/clip_{n}.npz")
    P = []
    for R, T in zip(z["R"], z["T"]):
        p = Pose()
        p.rot = {b: R[i] for i, b in enumerate(NAMES)}
        p.loc = {b: T[i] for i, b in enumerate(NAMES)}
        P.append(p)
    return z, P


def pts(p, i):
    G, X = fk(p)
    o = np.zeros((len(i), 3))
    w = W[i]
    for n in NAMES:
        k = w[:, IX[n]]
        m = k > 0
        if m.any():
            o[m] += k[m, None] * ((VV[i][m] - B[n]["head"]) @ G[n].T + X[n])
    return o, G, X


rng = np.random.default_rng(0)
bi = np.nonzero(VP == names.index("body"))[0]


def pick(i, n):
    return i if len(i) <= n else np.sort(rng.choice(i, n, replace=False))


HAND = {s: pick(bi[(W[bi][:, IX[s + "Hand"]] + W[bi][:, IX[s + "Fingers"]]) > 0.97], 220) for s in ("Left", "Right")}
SOLE = {
    s: bi[(W[bi][:, IX[s + "Foot"]] + W[bi][:, IX[s + "Toes"]] > 0.97) & (VV[bi][:, 2] < 3.0)]
    for s in ("Left", "Right")
}
CAPI = np.concatenate(
    [
        np.nonzero(VP == names.index(k))[0]
        for k in rig.D["parts"]
        if any(b.startswith(("Cap", "Tassel")) and b != "CapShade" for b in rig.D["parts"][k]["bones"])
    ]
)
CAPI = pick(CAPI, 900)
TASI = np.nonzero(W[:, IX["Tassel1"]] + W[:, IX["Tassel2"]] + W[:, IX["Tassel3"]] > 0.5)[0]
TAILI = np.concatenate(
    [
        np.nonzero(VP == names.index(k))[0]
        for k in rig.D["parts"]
        if any(b.startswith("Tail") for b in rig.D["parts"][k]["bones"])
    ]
)
ears = lambda q: np.minimum(shape.ear(q, 1), shape.ear(q, -1))
CAP0 = np.minimum(ears(VV[CAPI]), 0)
TAILI = TAILI[VV[TAILI][:, 1] > VV[TAILI][:, 1].min() + 6]
TB = np.minimum(shape.torso(VV[TAILI]), 0)
LOW = np.unique(np.concatenate([bi[::2], TAILI, *SOLE.values()]))


def inv(q, G, X, b):
    return (q - X[b]) @ G[b] + B[b]["head"]


def belly(q, G, X):
    """distance from the bent trunk: undo the bending by height, as the skin does it"""
    a, b, c = [inv(q, G, X, n) for n in ("Hips", "Spine", "Chest")]
    z = b[:, 2]
    for _ in range(3):
        s1 = ss(z, J["spine"][2] - 6, J["spine"][2] + 5.5)[:, None]
        s2 = ss(z, J["chest"][2] - 5.5, J["chest"][2] + 5.5)[:, None]
        r = (1 - s1) * a + s1 * ((1 - s2) * b + s2 * c)
        z = r[:, 2]
    return shape.torso(r)


def face(q, G, X):
    return shape.head(inv(q, G, X, "Head"))


def soft(q, P, G, X):
    """distance of points from the moving ears: each ear is undone with its own two bones"""
    d = np.full(len(q), 99.0)
    for s, k in (("Left", 1), ("Right", -1)):
        a = inv(q, G, X, s + "Ear")
        b = inv(q, G, X, s + "EarTip")
        m = lambda v: np.array(v, float) * [k, 1, 1]
        t = ss((a - m(rig.EAR0)) @ m(rig.ED), 8, 20)[:, None]
        d = np.minimum(d, shape.ear(a * (1 - t) + b * t, k))
    return np.minimum(d, shape.headform(inv(q, G, X, "Head")))


def diff(a, b):
    return max(
        max(np.abs(a.rot[n] - b.rot[n]).max() for n in NAMES), max(np.abs(a.loc[n] - b.loc[n]).max() for n in NAMES)
    )


def check(n):
    z, P = load(n)
    loop = bool(z["loop"])
    lo = 9
    lof = 0
    slide = 0
    sf = 0
    flo = 0
    hb = 9
    hbf = 0
    hh = 9
    hhf = 0
    hx = 9
    tb = 9
    tbf = 0
    ta = 9
    taf = 0
    cap = 9
    capf = 0
    prev = None
    Q = []
    ref = {}
    v = dict(Walk=2 * 5.6 / (28 * 0.60), Run=2 * 7.4 / (16 * 0.40)).get(n, 0.0)
    for i, p in enumerate(P):
        q, G, X = pts(p, LOW)
        m = q[:, 2].min()
        if m < lo:
            lo, lof = m, i
        H = {}
        for s in SOLE:
            f, _, _ = pts(p, SOLE[s])
            mz = f[:, 2].min()
            H[s] = pts(p, HAND[s])[0]
            if mz < 0.35:  # the foot carries: its touching points may only move with the ground
                t = f[:, 2] < mz + 0.25
                k = ref.get(s)
                if k is None:
                    ref[s] = [f, i, t]
                else:
                    c = t & k[2]
                    if c.sum() >= 3:
                        e = np.linalg.norm((f[c] - k[0][c] - np.array([0, v * (i - k[1]), 0]))[:, :2], axis=1).max()
                        slide, sf = (e, i) if e > slide else (slide, sf)
                    if c.sum() < 3 or True:
                        ref[s] = [f, i, t] if c.sum() < 3 else [k[0], k[1], k[2]]
                flo = max(flo, mz)
            else:
                ref[s] = None
            d = belly(H[s], G, X).min()
            hb, hbf = (d, i) if d < hb else (hb, hbf)
            d = face(H[s], G, X).min()
            hh, hhf = (d, i) if d < hh else (hh, hhf)
        c, _, _ = pts(p, TASI)
        d = soft(c, p, G, X).min()
        ta, taf = (d, i) if d < ta else (ta, taf)
        c, _, _ = pts(p, TAILI)
        d = (belly(c, G, X) - TB).min()
        tb, tbf = (d, i) if d < tb else (tb, tbf)
        if n == "Dance" or n == "HatToss":
            from scipy.spatial import cKDTree

            a = H["Left"]
            b = H["Right"]
            hx = min(hx, cKDTree(a).query(b)[0].min())
        if np.linalg.norm(p.loc["Cap"]) > 1e-6:
            c, _, _ = pts(p, CAPI)
            d = (ears(inv(c, G, X, "Head")) - CAP0).min()
            cap, capf = (d, i) if d < cap else (cap, capf)
        Q.append(p)
    print(
        f"{n:8s} floor {lo:5.2f}@{lof:<3d} slide {slide:4.2f}@{sf:<3d} float {flo:4.2f} hand/belly {hb:5.2f}@{hbf:<3d} hand/head {hh:5.2f}@{hhf:<3d} tassel/head {ta:5.2f}@{taf:<3d} tail/belly {tb:5.2f}@{tbf:<3d}"
        + (f" flying cap/ears {cap:5.2f}@{capf}" if cap < 9 else "")
        + (f" hands apart {hx:.1f}" if hx < 9 else ""),
        end=" ",
    )
    return P


if __name__ == "__main__":
    E = {}
    A = {n: load(n)[1] for n in ORDER}
    for n in (sys.argv[1].split(",") if len(sys.argv) > 1 else ORDER):
        P = check(n)
        z = np.load(f"build/clip_{n}.npz")
        if z["loop"]:
            print(f"loop {diff(P[0],P[-1]):.4f}")
        else:
            print(
                f"ends {diff(P[0],A['SitIdle' if n=='StandUp' else 'Idle'][0]):.4f} {diff(P[-1],A['SitIdle' if n=='SitDown' else 'Idle'][0]):.4f}",
                (
                    f"cap home {max(np.linalg.norm(P[i].loc['Cap'])+np.abs(P[i].rot['Cap']-np.eye(3)).max() for i in (19,63)):.4f}"
                    if n == "HatToss"
                    else ""
                ),
            )
