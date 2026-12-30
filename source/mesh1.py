import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys, time, numpy as np
from skimage.measure import marching_cubes
import sdf, shape


def grid(f, lo, hi, h):
    ax = [np.arange(lo[i], hi[i] + h, h) for i in range(3)]
    n = [len(a) for a in ax]
    out = np.empty(n, np.float32)
    Y, Z = np.meshgrid(ax[1], ax[2], indexing="ij")
    yz = np.stack([Y.ravel(), Z.ravel()], -1)
    for i, x in enumerate(ax[0]):
        out[i] = f(np.column_stack([np.full(len(yz), x), yz])).reshape(n[1], n[2])
    return out, np.array([a[0] for a in ax])


def hires(f, lo, hi, h):
    g, o = grid(f, lo, hi, h)
    v, t, _, _ = marching_cubes(g, 0.0, spacing=(h, h, h))
    return v + o, t[:, ::-1]


BOX = {"body": ((-47.863, -26.787, -0.681), (48, 27, 69)), "head": ((-44.863, -34.787, 51.919), (45, 28, 109))}
if __name__ == "__main__":
    k = sys.argv[1]
    h = float(sys.argv[2]) if len(sys.argv) > 2 else 0.6
    t0 = time.time()
    v, t = hires(getattr(shape, k), *BOX[k], h)
    print(k, len(v), len(t), v.min(0).round(1), v.max(0).round(1), round(time.time() - t0, 1), "s")
    os.makedirs("build", exist_ok=True)
    np.savez(f"build/{k}_hi.npz", v=v, t=t)
