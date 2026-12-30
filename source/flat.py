"""textured preview of the merged figure in its built pose (or any pose): fill with the painted texture, ink parts, outline"""

import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys

sys.path.insert(0, ".")
import numpy as np, pickle, pv, outline


def corners(M):
    return M["ls"], M["lt"]


def meshes(M, V=None, N=None, O=None):
    """one textured mesh, one ink mesh (lines and hull)"""
    V = M["V"] if V is None else V
    N = M["N"] if N is None else N
    ls, lt = M["ls"], M["lt"]
    ink = np.array([r == "ink" for r in M["REG"]])
    T = []
    K = []
    I = []
    for i, q in enumerate(M["F"]):
        for k in range(1, len(q) - 1):
            if ink[i]:
                I.append((q[0], q[k], q[k + 1]))
            else:
                T.append((q[0], q[k], q[k + 1]))
                K.append((ls[i], ls[i] + k, ls[i] + k + 1))
    T = np.array(T)
    K = np.array(K)
    a = T.ravel()
    u = M["UV"][K.ravel()]
    key = np.round(np.column_stack([a, u * 1e5])).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    P = [
        dict(
            v=V[a[first]],
            n=N[a[first]],
            uv=u[first],
            f=inv.reshape(-1, 3),
            tex="/src/build/mouse_color.png",
            shade=0,
            line=0,
        ),
        dict(v=V, n=N, f=np.array(I), c=(0.052, 0.036, 0.024), shade=0, line=0),
    ]
    O = offs(M) if O is None else O
    H = [q[::-1] for q in hullfaces(M)]
    P.append(dict(v=V + O, n=N, f=np.array(H), c=(0.052, 0.036, 0.024), shade=0, line=0))
    return P


_c = {}


def hullfaces(M):
    if "h" not in _c:
        w = M["LINE"]
        _c["h"] = [
            (q[0], q[k], q[k + 1])
            for i, q in enumerate(M["F"])
            if w[list(q)].max() > 0.02
            for k in range(1, len(q) - 1)
        ]
    return _c["h"]


def offs(M):
    if "o" not in _c:
        _c["o"] = outline.offsets(
            M["V"], [q for i, q in enumerate(M["F"]) if M["LINE"][list(q)].max() > 0], M["N"], M["LINE"]
        )
        h = M["HUL"]
        k = np.isfinite(h[:, 0])
        _c["o"][k] = h[k]
    return _c["o"]
