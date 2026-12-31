# SPDX-License-Identifier: GPL-3.0-or-later
"""Merge everything, cut charts, unwrap, pack into one atlas. Pure ink parts need no texture and stay out of it."""

import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys

sys.path.insert(0, ".")
import numpy as np, bpy, bmesh, pickle, sdf, shape, time
from shape import J, HD, HW, HN, FA, mir, EAR_C, EAR_N

t0 = time.time()
V3 = np.array([1, 1, 0.0])
D = pickle.load(open("build/parts.pkl", "rb"))
PARTS = D["parts"]
V = []
N = []
F = []
REG = []
LUV = []
CH = []
SC = []
off = 0
VP = []
PART_NAMES = []
LINE = []
HUL = []


def push(name, v, n, f, reg, luv, chart, scale, line, hull=None):
    global off
    V.append(v)
    N.append(n)
    VP.append(np.full(len(v), len(PART_NAMES)))
    LINE.append(line)
    HUL.append(np.full((len(v), 3), np.nan) if hull is None else hull)
    for q, l, c, s in zip(f, luv, chart, scale):
        F.append(tuple(int(i) + off for i in q))
        LUV.append(l)
        CH.append(c)
        SC.append(s)
        REG.append(reg)
    PART_NAMES.append(name)
    off += len(v)


def face_data(d):
    v, f, n = d["v"], d["f"], d["n"]
    return v, f, n, v[f].mean(1), sdf.unit_rows(n[f].mean(1)) if hasattr(sdf, "unit_rows") else n[f].mean(1)


def soft(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---- body and head: charts by limb and facing side
d = np.load("build/body.npz")
v, f, n, c, fn = face_data(d)
dt = shape.torso(c)
al, ar = shape.arm(c, 1), shape.arm(c, -1)
ll, lr = shape.leg(c, 1), shape.leg(c, -1)
lab = np.argmin(np.stack([dt - 0.6, al, ar, ll, lr]), 0)
ch = []
for i in range(len(f)):
    l = lab[i]
    x = c[i]
    nn = fn[i]
    if l == 0:
        ch.append(("torso", "F" if x[1] < 0.4 else "B"))
    elif l in (1, 2):
        s = 1 if l == 1 else -1
        m = lambda a: a if s > 0 else mir(a)
        t = (x - m(J["wrist"])) @ m(HD)
        ch.append((f"hand{l}", "U" if nn @ m(HN) > 0 else "D") if t > -0.4 else (f"arm{l}", "F" if nn[1] < 0 else "B"))
    else:
        s = 1 if l == 3 else -1
        a = J["ankle"] * V3
        fw = (x - (a if s > 0 else mir(a))) @ (FA if s > 0 else mir(FA))
        if x[2] < 6.6 and (x[2] < 4.8 or fw > 9):
            ch.append((f"foot{l}", "S" if nn[2] < -0.35 else ("T" if fw > -1.5 else "H")))
        else:
            ch.append((f"leg{l}", "F" if nn[1] < 0 else "B"))
sc = [
    {"torso": 1.0, "hand": 1.25, "arm": 0.9, "foot": 1.2, "leg": 0.9}[a.rstrip("12345")]
    * (0.5 if (a[:4] == "foot" and b == "S") else 1)
    for a, b in ch
]
lw = np.full(len(v), 1.05)
tip = np.maximum(
    *[
        np.clip(((v - (J["wrist"] if s > 0 else mir(J["wrist"]))) @ (HD if s > 0 else mir(HD)) - 1) / 4, 0, 1)
        * (v[:, 0] * s > 14)
        for s in (1, -1)
    ]
)
lw = lw * (1 - 0.14 * tip) * np.where(v[:, 2] < 5.5, 0.92, 1)
lw = lw * (
    1 - np.maximum(shape.toegroove(v, 1), shape.toegroove(v, -1)) * soft(n[:, 2], 0.05, 0.45) * soft(v[:, 2], 1.5, 3.0)
)
push("body", v, n, f, "skin", [None] * len(f), [("b",) + x for x in ch], sc, lw)
d = np.load("build/head.npz")
v, f, n, c, fn = face_data(d)
hf = shape.headform(c)
el, er = shape.ear(c, 1), shape.ear(c, -1)
ch = []
for i in range(len(f)):
    e = 1 if el[i] < hf[i] - 0.4 else (-1 if er[i] < hf[i] - 0.4 else 0)
    ch.append(
        (f"ear{e}", "F" if fn[i] @ (EAR_N if e > 0 else mir(EAR_N)) > -0.25 else "B")
        if e
        else ("head", "F" if c[i][1] < 2.5 else "B")
    )
sc = [{"headF": 1.3, "headB": 0.72, "ear1F": 1.25, "ear-1F": 1.25, "ear1B": 0.6, "ear-1B": 0.6}[a + b] for a, b in ch]
az = np.degrees(np.arctan2(np.abs(n[:, 0]), -n[:, 1]))
mz = soft(-v[:, 1], 16.5, 19.0) * soft(v[:, 2], 55, 58) * (1 - soft(v[:, 2], 76, 80))
up = soft(v[:, 2], 67.5, 70)
hw = 1.05 * (1 - mz * np.clip((az - (25 - 5 * up)) / 13, 0, 1))
chin = soft(-v[:, 1], 13.0, 16.0) * (1 - soft(v[:, 2], 62.5, 64.5)) * soft(v[:, 2], 54.5, 56.5)
hw = hw * (1 - 0.3 * chin) * (1 - chin * soft(np.abs(v[:, 0]), 0.2, 5.0)) - 0.12 * chin * soft(
    np.abs(v[:, 0]), 3.5, 5.5
)
push("head", v, n, f, "skin", [None] * len(f), [("h",) + x for x in ch], sc, hw)
SIZE = {
    "eyeLeft": (27, 26),
    "eyeRight": (27, 26),
    "lidUpper": (3, 3),
    "lidLower": (3, 3),
    "nose": (13, 8),
    "mouth": (26, 16),
    "button": (3, 2),
    "tail": (9, 46),
    "skin2": (6, 5),
    "shade": (1.5, 1.5),
}
for k, p in PARTS.items():
    if p["region"] == "ink":
        push(
            k,
            p["v"],
            p["n"],
            p["f"],
            "ink",
            [None] * len(p["f"]),
            [("i", k)] * len(p["f"]),
            [0] * len(p["f"]),
            p["line"],
        )
        continue
    luv = []
    ff = p["f"]
    if p["region"] == "cap":
        q = p["q"]
        co = (p["v"] - D["cap0"]) @ D["capR"]
        chs = []
        scs = []
        for g in ff:
            a = q[list(g)].mean()
            m = co[list(g)].mean(0)
            k_ = (
                "top"
                if a < 0.455
                else "side" if a < 0.545 else "under" if a < 0.685 else "crown" if a < 0.93 else "inner"
            )
            sfx = (
                ""
                if k_ in ("top", "under")
                else (
                    ("F" if m[1] < 0 else "B")
                    if k_ in ("crown", "inner")
                    else ("F" if m[1] < 0 else "B") + ("L" if m[0] > 0 else "R")
                )
            )
            chs.append(("c", k_ + sfx))
            scs.append({"top": 0.9, "side": 0.8, "under": 0.35, "crown": 0.85, "inner": 0.25}[k_])
        push(k, p["v"], p["n"], ff, "cap", [None] * len(ff), chs, scs, p["line"])
        continue
    for q in ff:
        l = p["uv"][list(q)].copy()
        if p["region"] in ("nose", "button", "tail", "skin2") and np.ptp(l[:, 0]) > 0.5:
            l[:, 0] = np.where(l[:, 0] < 0.5, l[:, 0] + 1, l[:, 0])
        luv.append(l)
    push(k, p["v"], p["n"], ff, p["region"], luv, [("p", k)] * len(ff), [0] * len(ff), p["line"], p.get("hull"))
V = np.concatenate(V)
N = np.concatenate(N)
VP = np.concatenate(VP)
LINE = np.concatenate(LINE)
HUL = np.concatenate(HUL)
INK = np.array([r == "ink" for r in REG])
bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new("m")
me.from_pydata(V.tolist(), [], F)
me.update()
ob = bpy.data.objects.new("m", me)
bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
uvl = me.uv_layers.new(name="UVMap")
bm = bmesh.new()
bm.from_mesh(me)
bm.faces.ensure_lookup_table()
hard = lambda c: c[0] in "pci"
for _ in range(6):  # clean chart borders: a face whose neighbours mostly belong elsewhere joins them
    chg = 0
    for fa in bm.faces:
        if hard(CH[fa.index]):
            continue
        cnt = {}
        for e in fa.edges:
            for g in e.link_faces:
                if g is not fa:
                    cnt[CH[g.index]] = cnt.get(CH[g.index], 0) + 1
        best = max(cnt, key=cnt.get)
        if best != CH[fa.index] and cnt[best] >= 3:
            CH[fa.index] = best
            SC[fa.index] = [SC[g.index] for e in fa.edges for g in e.link_faces if CH[g.index] == best and g is not fa][
                0
            ]
            chg += 1
    if not chg:
        break


def comps():
    seen = -np.ones(len(bm.faces), int)
    out = []
    for fa in bm.faces:
        if seen[fa.index] >= 0:
            continue
        st = [fa]
        seen[fa.index] = len(out)
        g = [fa.index]
        while st:
            x = st.pop()
            for e in x.edges:
                for h in e.link_faces:
                    if seen[h.index] < 0 and CH[h.index] == CH[fa.index]:
                        seen[h.index] = len(out)
                        st.append(h)
                        g.append(h.index)
        out.append(g)
    return out


for g in comps():  # tiny leftovers join the largest neighbour
    if len(g) < 45 and not hard(CH[g[0]]):
        gs = set(g)
        cnt = {}
        for i in g:
            for e in bm.faces[i].edges:
                for h in e.link_faces:
                    if h.index not in gs:
                        cnt.setdefault(CH[h.index], [0, SC[h.index]])[0] += 1
        b = max(cnt, key=lambda c: cnt[c][0])
        for i in g:
            CH[i] = b
            SC[i] = cnt[b][1]
for e in bm.edges:
    lf = e.link_faces
    e.seam = len(lf) == 2 and CH[lf[0].index] != CH[lf[1].index]
isl = -np.ones(len(bm.faces), int)
k = 0
for fa in bm.faces:
    if isl[fa.index] >= 0:
        continue
    st = [fa]
    isl[fa.index] = k
    while st:
        g = st.pop()
        for e in g.edges:
            if e.seam:
                continue
            for h in e.link_faces:
                if isl[h.index] < 0:
                    isl[h.index] = k
                    st.append(h)
    k += 1
bm.to_mesh(me)
bm.free()
soft = np.array([CH[i][0] not in "pi" for i in range(len(F))])
print("islands", k, "soft islands", len(set(isl[soft])))
for i, p in enumerate(me.polygons):
    p.select = bool(soft[i])
bpy.context.scene.tool_settings.use_uv_select_sync = True
print("t charts", round(time.time() - t0, 1))
bpy.ops.object.mode_set(mode="EDIT")
try:
    r = bpy.ops.uv.unwrap(method="MINIMUM_STRETCH", fill_holes=True, iterations=20, margin=0.001)
except Exception as ex:
    print("fallback", ex)
    r = bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.001)
bpy.ops.object.mode_set(mode="OBJECT")
uvl = me.uv_layers.active
UV = np.empty(len(me.loops) * 2)
uvl.data.foreach_get("uv", UV)
UV = UV.reshape(-1, 2)
ls = np.array([p.loop_start for p in me.polygons])
lt = np.array([p.loop_total for p in me.polygons])
area = np.array([p.area for p in me.polygons])
NX = np.arange(len(UV)) + 1
NX[ls + lt - 1] = ls
LF = np.repeat(np.arange(len(ls)), lt)


def areas():
    return 0.5 * np.bincount(LF, UV[:, 0] * UV[NX, 1] - UV[NX, 0] * UV[:, 1], len(ls))


print("t unwrap", round(time.time() - t0, 1))
A0 = areas()
SCa = np.array(SC, float)
LI = [np.nonzero(isl[LF] == q)[0] for q in range(k)]
FI = [np.nonzero(isl == q)[0] for q in range(k)]
for q in range(k):
    fs, li = FI[q], LI[q]
    if REG[fs[0]] == "ink":
        UV[li] = 0
        continue
    if soft[fs[0]]:
        ua = A0[fs].sum()
        s = np.sqrt(area[fs].sum() / abs(ua)) * SCa[fs[0]]
        r = np.abs(A0[fs]) * s * s / np.maximum(area[fs], 1e-9) / SCa[fs[0]] ** 2
        print(
            "  ",
            CH[fs[0]],
            len(fs),
            "stretch",
            np.percentile(r, [2, 50, 98]).round(2),
            "flipped",
            int((np.sign(A0[fs]) != np.sign(ua)).sum()),
        )
        if ua < 0:
            UV[li, 0] *= -1
        UV[li] *= s
    else:
        w, h = SIZE[REG[fs[0]]]
        for i in fs:
            UV[ls[i] : ls[i] + lt[i]] = LUV[i] * [w, h]
for q in range(k):
    if REG[FI[q][0]] != "ink":
        UV[LI[q]] += np.array([q * 200.0, 0]) - UV[LI[q]].min(0)
UV *= 0.004
uvl.data.foreach_set("uv", UV.ravel())
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="DESELECT")
bpy.ops.object.mode_set(mode="OBJECT")
for i, p in enumerate(me.polygons):
    p.select = not INK[i]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.uv.pack_islands(
    rotate=True,
    rotate_method="AXIS_ALIGNED",
    scale=True,
    margin_method="FRACTION",
    margin=0.0035,
    shape_method="AABB" if "draft" in sys.argv else "CONCAVE",
)
bpy.ops.object.mode_set(mode="OBJECT")
uvl = me.uv_layers.active
UV = np.empty(len(me.loops) * 2)
uvl.data.foreach_get("uv", UV)
UV = UV.reshape(-1, 2)
UV[np.repeat(INK, lt)] = 0
AA = np.abs(areas())
print(
    "t pack",
    round(time.time() - t0, 1),
    "uv range",
    UV.min(0).round(3),
    UV.max(0).round(3),
    "atlas use",
    round(AA.sum(), 3),
    "px per unit at 2048",
    round(2048 * np.sqrt(AA[soft].sum() / (area[soft] * SCa[soft] ** 2).sum()), 2),
)
LP = [l if l is not None else np.zeros((len(q), 2)) for l, q in zip(LUV, F)]
pickle.dump(
    dict(V=V, N=N, F=F, UV=UV, LP=LP, REG=REG, VP=VP, LINE=LINE, HUL=HUL, names=PART_NAMES, isl=isl, ls=ls, lt=lt),
    open("build/merged.pkl", "wb"),
)
print("verts", len(V), "faces", len(F), "tris", sum(len(q) - 2 for q in F), round(time.time() - t0, 1), "s")
