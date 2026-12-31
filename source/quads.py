# SPDX-License-Identifier: GPL-3.0-or-later
"""Clean, limb-following quads from the high-resolution form, then snapped back onto the exact form."""

import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys, time

sys.path.insert(0, ".")
import numpy as np, bpy, bmesh
import sdf, shape

name = sys.argv[1]
faces = int(sys.argv[2])
f = {"body": shape.body, "head": shape.head}[name]
d = np.load(f"build/{name}_hi.npz")
v, t = d["v"], d["t"]
# hands, toes and ears get finer quads: swell those regions smoothly before remeshing, shrink them back afterwards
_c = shape.J
ZONES = {
    "body": [
        (shape.hp(4.2, 0), 0.62, 7.0, 17.0),
        (_c["ankle"] * shape.V(1, 1, 0) + shape.FA * 16.5 + shape.V(0, 0, 2.6), 0.50, 6.0, 16.0),
    ],
    "head": [(shape.EAR_C, 0.42, 15.0, 30.0), (shape.V(0, -28, 66), 0.35, 5.0, 14.0)],
}[name]


def _field(p):
    d = np.zeros_like(p)
    for c, g, r0, r1 in ZONES:
        for s in ((1, -1) if c[0] > 1 else (1,)):
            q = p - c * [s, 1, 1]
            r = np.linalg.norm(q, axis=1)
            u = np.clip((r1 - r) / (r1 - r0), 0, 1)
            m = (p[:, 0] * s > 0) if c[0] > 1 else np.ones(len(p), bool)
            side = np.clip(p[:, 0] * s / 4.0, 0, 1) if c[0] > 1 else 1.0
            d += ((g * u * u * (3 - 2 * u) * side * m)[:, None]) * q
    return d


def warp(p):
    return p + _field(p)


def unwarp(p):
    q = p.copy()
    for _ in range(200):
        q = q + 0.5 * (p - (q + _field(q)))
    print("warp residual", np.abs(warp(q) - p).max())
    return q


v = warp(v)
bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new(name)
me.from_pydata(v.tolist(), [], t.tolist())
me.update()
me.use_mirror_x = True
ob = bpy.data.objects.new(name, me)
bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
bm = bmesh.new()
bm.from_mesh(me)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-3)
bmesh.ops.dissolve_degenerate(bm, dist=1e-3, edges=bm.edges)
bmesh.ops.triangulate(bm, faces=bm.faces)
nm = sum(1 for e in bm.edges if not e.is_manifold)
bm.normal_update()
vol = bm.calc_volume(signed=True)
if vol < 0:
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
bm.to_mesh(me)
bm.free()
print("nonmanifold", nm, "vol", vol)
t0 = time.time()
r = bpy.ops.object.quadriflow_remesh(
    use_mesh_symmetry=True,
    use_preserve_sharp=False,
    use_preserve_boundary=False,
    smooth_normals=False,
    mode="FACES",
    target_faces=faces,
    seed=1,
)
me = ob.data
print(r, len(me.vertices), len(me.polygons), round(time.time() - t0, 1), "s")
V = np.array([x.co[:] for x in me.vertices])
V = unwarp(V)
F = [list(p.vertices) for p in me.polygons]
print("ngon sizes", {k: sum(1 for q in F if len(q) == k) for k in set(map(len, F))})
np.save(f"build/{name}_qv.npy", V)
np.save(f"build/{name}_qf.npy", np.array(F))
