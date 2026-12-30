"""the resting pose: paws on the tummy, tail up behind, as in the drawing"""

import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
from motion import *

SHO = dict(fw=13.0, dn=2.0)
POLE = (1.0, 0.42, -0.45)
PAW = dict(Left=(11.4, 33.2, (-0.55, -0.42, -0.80)), Right=(9.9, 35.6, (-0.66, -0.35, -0.72)))
CURL = 44
TAIL = ((-20, -20), (0, 0), (0, 0), (6, 0), (6, 0), (0, 0))


def paw(p, s, lift=0.0, cu=CURL, space="Chest", spot=None, gap=4.4, share=0.5, shoulder=True, sx=0, sz=0):
    """rest one paw on the tummy"""
    k = 1 if s == "Left" else -1
    m = ms(k)
    x, z, d = spot or PAW[s]
    key_ = (round(x, 3), round(z, 3))
    if key_ not in mo_cache:
        mo_cache[key_] = on_body(x, z)
    c, n = mo_cache[key_]
    d = unit(np.array(d, float))
    d = unit(d - n * (d @ n))
    w = c + n * (gap + lift) - d * 4.2
    if shoulder:
        p.r(s + "Shoulder", y=(SHO["dn"] + sx) * k, z=-(SHO["fw"] + sz) * k)
    G, X = fk(p)
    Gs, Xs = G[space], X[space]
    w = Xs + Gs @ (m(w) - B[space]["head"])
    arm_ik(p, s, w, pole=Gs @ V(POLE[0] * k, *POLE[1:]))
    sethand(p, s, Gs @ handrot(s, m(d), m(n)), share)
    curl(p, s, cu)
    return p


mo_cache = {}


def tail(p, k=1.0):
    for j, (x, z) in enumerate(TAIL):
        p.rot.pop(f"Tail{j+1}", None)
        p.r(f"Tail{j+1}", x=x * k, z=z * k)
    return p


def rest():
    p = Pose()
    p.t("Hips", z=-0.3)
    [foot(p, s) for s, _ in SIDES]
    [paw(p, s) for s, _ in SIDES]
    return tail(p)
