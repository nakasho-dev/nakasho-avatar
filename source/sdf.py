"""Signed-distance building blocks (numpy). Points are (N,3) float arrays."""

import numpy as np


def length(v):
    return np.sqrt((v * v).sum(-1))


def ellipsoid(p, c, r):
    c = np.asarray(c, float)
    r = np.asarray(r, float)
    q = (p - c) / r
    k0 = length(q)
    k1 = length(q / r)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


def sphere(p, c, r):
    return length(p - np.asarray(c, float)) - r


def capsule(p, a, b, r):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    pa = p - a
    ba = b - a
    h = np.clip((pa @ ba) / (ba @ ba), 0, 1)
    return length(pa - h[:, None] * ba) - r


def cone(p, a, b, r1, r2):
    """capsule whose radius blends smoothly from r1 to r2"""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    pa = p - a
    ba = b - a
    h = np.clip((pa @ ba) / (ba @ ba), 0, 1)
    s = h * h * (3 - 2 * h)
    return length(pa - h[:, None] * ba) - (r1 + (r2 - r1) * s)


def frame_ellipsoid(p, c, axes, r):
    """ellipsoid with its own axes (rows of axes)"""
    q = (p - np.asarray(c, float)) @ np.asarray(axes, float).T
    return ellipsoid(q, (0, 0, 0), r)


def superquad(p, c, axes, r, n=3.0):
    """rounded-box like ellipsoid, exponent n"""
    q = (p - np.asarray(c, float)) @ np.asarray(axes, float).T
    r = np.asarray(r, float)
    a = np.abs(q / r)
    k = (a**n).sum(-1) ** (1.0 / n)
    g = length((a ** (n - 1)) / r) / np.maximum(k, 1e-9) ** (n - 1)
    return (k - 1.0) / np.maximum(g, 1e-9)


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * h * k * (1 / 6.0)


def smax(a, b, k):
    return -smin(-a, -b, k)


def sunion(ds, k):
    d = ds[0]
    for e in ds[1:]:
        d = smin(d, e, k)
    return d


def grad(f, p, e=0.02):
    g = np.empty_like(p)
    for i in range(3):
        d = np.zeros(3)
        d[i] = e
        g[:, i] = (f(p + d) - f(p - d)) / (2 * e)
    return g


def project(f, p, it=6, step=1.0):
    p = p.copy()
    for _ in range(it):
        v = f(p)
        g = grad(f, p)
        n2 = np.maximum((g * g).sum(-1), 1e-6)
        s = np.clip(v / n2, -1.5, 1.5) * step
        p -= s[:, None] * g
    return p


def normals(f, p, e=0.05):
    g = grad(f, p, e)
    return g / np.maximum(length(g), 1e-9)[:, None]
