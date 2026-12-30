"""Snap quads to the exact form, even them out, make them exactly symmetric, take exact normals."""

import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys

sys.path.insert(0, ".")
import numpy as np, sdf, shape
from scipy.spatial import cKDTree


def neighbours(F, n):
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    e = np.unique(e, axis=0)
    return e


def refine(name, f, it=14, lam=0.5):
    V = np.load(f"build/{name}_qv.npy").astype(float)
    F = np.load(f"build/{name}_qf.npy")
    # weld the two mirrored halves along the centre line
    he = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]])
    hs = np.sort(he, 1)
    u, c = np.unique(hs, axis=0, return_counts=True)
    rim = np.unique(u[c == 1])
    if len(rim):
        V[rim, 0] = 0
        key = np.round(V[rim], 2)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        inv = inv.ravel()
        # merge partners that sit on the same spot
        tr = cKDTree(V[rim])
        mp = np.arange(len(V))
        for a, b in tr.query_pairs(0.02):
            lo, hi = sorted((rim[a], rim[b]))
            mp[hi] = min(mp[hi], lo)
        F = mp[F]
        used = np.unique(F)
        new = -np.ones(len(V), int)
        new[used] = np.arange(len(used))
        V = V[used]
        F = new[F]
        he = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]])
        u, c = np.unique(np.sort(he, 1), axis=0, return_counts=True)
        print(name, "open edges after weld", int((c == 1).sum()), "edges shared by 3+", int((c > 2).sum()))
    mid = np.abs(V[:, 0]) < 1e-6
    E = neighbours(F, len(V))
    deg = np.bincount(E[:, 0], minlength=len(V)).astype(float)
    V = sdf.project(f, V, 8)
    for k in range(it):
        avg = np.stack([np.bincount(E[:, 0], V[E[:, 1], i], len(V)) for i in range(3)], -1) / deg[:, None]
        n = sdf.normals(f, V)
        d = avg - V
        d -= (d * n).sum(-1, keepdims=True) * n
        V = V + lam * d
        V[mid, 0] = 0
        V = sdf.project(f, V, 2)
        V[mid, 0] = 0
    # untangle any folded faces
    for k in range(40):
        N = sdf.normals(f, V)
        c = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])
        sg = (c * N[F].mean(1)).sum(-1)
        sg *= np.sign(np.median(sg))
        bad = np.unique(F[sg <= 0.02 * np.median(np.abs(sg))])
        if not len(bad):
            break
        ring = np.zeros(len(V), bool)
        ring[bad] = True
        ring[E[ring[E[:, 0]], 1]] = True
        avg = np.stack([np.bincount(E[:, 0], V[E[:, 1], i], len(V)) for i in range(3)], -1) / deg[:, None]
        V[ring] = 0.4 * V[ring] + 0.6 * avg[ring]
        V[mid, 0] = 0
        V[ring] = sdf.project(f, V[ring], 3, 0.7)
        V[mid, 0] = 0
    print(name, "untangle rounds", k)
    # exact mirror symmetry
    tr = cKDTree(V)
    M = V * [-1, 1, 1]
    dist, idx = tr.query(M)
    good = idx[idx] == np.arange(len(V))
    print(
        name,
        "verts",
        len(V),
        "quads",
        len(F),
        "mirror pairs",
        good.mean().round(4),
        "max mirror gap",
        dist.max().round(3),
    )
    Vs = np.where(good[:, None], 0.5 * (V + V[idx] * [-1, 1, 1]), V)
    V = sdf.project(f, Vs, 10, 0.8)
    N = sdf.normals(f, V)
    # winding agrees with normals
    c = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])
    s = (c * N[F].mean(1)).sum(-1)
    print("flipped faces", int((s < 0).sum()), "residual", np.abs(f(V)).max().round(5))
    if (s < 0).mean() > 0.5:
        F = F[:, ::-1]
    el = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1)
    print("edge length", np.percentile(el, [1, 50, 99]).round(2))
    np.savez(f"build/{name}.npz", v=V, f=F, n=N, mirror=idx)


if __name__ == "__main__":
    n = sys.argv[1]
    refine(n, {"body": shape.body, "head": shape.head}[n])
