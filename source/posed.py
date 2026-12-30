"""render poses of the finished figure (texture, ink, outline) close up"""

import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys

sys.path.insert(0, ".")
import numpy as np, pickle, pv, flat, zoom, rig

M = pickle.load(open("build/merged.pkl", "rb"))
_w = np.load("build/weights.npz")
W = _w["W"].astype(float)
assert list(_w["names"]) == rig.NAMES
OFF = flat.offs(M)
KEYS = rig.D["parts"]["mouth"]["keys"]
MO = np.nonzero(M["VP"] == M["names"].index("mouth"))[0]


def meshes(p):
    Vv = M["V"]
    if p.face:
        Vv = Vv.copy()
        for k, a in p.face.items():
            if k in KEYS:
                Vv[MO] += a * (KEYS[k] - M["V"][MO])
    v, n, o = rig.deform(p, Vv, M["N"], W, OFF)
    return flat.meshes(M, v, n, o)


def close(p, names, out, cols=3, scale=0.8, name="build/po", w=760, h=700):
    pv.save(meshes(p), name)
    zoom.go(names, out, w, h, name, cols, scale)
