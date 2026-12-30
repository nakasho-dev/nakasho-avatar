"""ink outline: a second skin pushed outward, turned inside out, so that only its rim shows around every shape"""

import numpy as np


def offsets(v, f, n, w, limit=1.7):
    """push every vertex so that each neighbouring face moves out by w: rounds follow the normal, sharp corners get a mitre"""
    v = np.asarray(v, float)
    w = np.broadcast_to(np.asarray(w, float), (len(v),))
    T = np.array([(q[0], q[k], q[k + 1]) for q in f for k in range(1, len(q) - 1)])
    c = np.cross(v[T[:, 1]] - v[T[:, 0]], v[T[:, 2]] - v[T[:, 0]])
    a = np.linalg.norm(c, axis=1)
    ok = a > 1e-9
    T, c, a = T[ok], c[ok], a[ok]
    c /= a[:, None]
    A = np.zeros((len(v), 3, 3))
    b = np.zeros((len(v), 3))
    M = c[:, :, None] * c[:, None, :]
    for i in range(3):
        e1 = v[T[:, (i + 1) % 3]] - v[T[:, i]]
        e2 = v[T[:, (i + 2) % 3]] - v[T[:, i]]
        an = np.arccos(
            np.clip(
                (e1 * e2).sum(1) / np.maximum(np.linalg.norm(e1, axis=1) * np.linalg.norm(e2, axis=1), 1e-12), -1, 1
            )
        )
        np.add.at(A, T[:, i], an[:, None, None] * M)
        np.add.at(b, T[:, i], an[:, None] * c)
    t = np.trace(A, axis1=1, axis2=2)
    e = 0.03 * np.maximum(t, 1e-6)
    A += e[:, None, None] * np.eye(3)
    b += e[:, None] * n
    o = np.linalg.solve(A, b[:, :, None])[:, :, 0]
    l = np.linalg.norm(o, axis=1)
    o *= (np.minimum(l, limit) / np.maximum(l, 1e-9))[:, None]
    bad = (o * n).sum(1) < 0.3
    o[bad] = n[bad]
    return o * w[:, None]


def hull(v, f, n, w):
    keep = [q for q in f if max(w[list(q)]) > 0]
    o = offsets(v, f, n, w)
    return v + o, [tuple(reversed(q)) for q in keep], n
