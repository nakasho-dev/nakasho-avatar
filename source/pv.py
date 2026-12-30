"""write preview meshes for the ink renderer (web/ink.js)"""

import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys

sys.path.insert(0, ".")
import numpy as np, json

WEB = os.path.abspath("web")


def save(parts, name="build/pv"):
    J = []
    B = b""
    for p in parts:
        v = np.asarray(p["v"], np.float32)
        n = np.asarray(p["n"], np.float32)
        f = np.asarray(p["f"], np.uint32)
        c = p.get("c", (1, 1, 1))
        c = np.asarray(c, np.float32)
        c = np.tile(c, (len(v), 1)) if c.ndim == 1 else c
        w = np.asarray(p.get("w", np.ones(len(v))), np.float32)
        c4 = np.column_stack([c, w]).astype(np.float32)
        d = dict(nv=len(v), nt=len(f))
        [d.__setitem__(k, p[k]) for k in ("line", "two", "shade", "th", "tex") if k in p]
        B += v.tobytes() + n.tobytes() + c4.tobytes() + f.tobytes()
        if "uv" in p:
            d["uv"] = 1
            B += np.asarray(p["uv"], np.float32).tobytes()
        J.append(d)
    os.makedirs(os.path.dirname(name) or ".", exist_ok=True)
    json.dump(dict(parts=J), open(name + ".json", "w"))
    open(name + ".bin", "wb").write(B)
