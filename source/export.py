# SPDX-License-Identifier: GPL-3.0-or-later
"""Export the rigged mouse: ../models/graduate-mouse.glb and .fbx (three skinned meshes, one skeleton, every clip).
usage: python export.py [glb] [fbx]     (no part named = both)"""

import sys, os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ".")
import numpy as np, pickle, json, struct, io, shutil, time
import rig, flat
from rig import B, NAMES, IX, Pose, lids, deform

HEIGHT = 0.30
FPS = 30
ORDER = ["Idle", "Walk", "Run", "Jump", "Wave", "Bow", "Talk", "Dance", "HatToss", "SitDown", "SitIdle", "StandUp"]
MODELS = "../models"
M = pickle.load(open("build/merged.pkl", "rb"))
_w = np.load("build/weights.npz")
assert list(_w["names"]) == NAMES
W = _w["W"].astype(float)
W /= W.sum(1)[:, None]
SCALE = HEIGHT / M["V"][:, 2].max()
OFF = flat.offs(M)
PARENT = [IX[B[n]["parent"]] if B[n]["parent"] else -1 for n in NAMES]
HEADS = np.array([B[n]["head"] for n in NAMES])


def lin(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


BLACK_SRGB = (0.052, 0.036, 0.024)
BLACK = lin(BLACK_SRGB)


def yup(a):
    return np.stack([a[..., 0], a[..., 2], -a[..., 1]], -1)  # modelling axes (Z up) -> Y up


# ------------------------------------------------------------------ geometry
def morph_fields():
    """name -> (vertex positions, outline offsets) in the rest pose"""
    V = M["V"]
    out = {}
    mi = np.nonzero(M["VP"] == M["names"].index("mouth"))[0]
    for k, a in (
        ("Blink_L", dict(up=1, sides=("Left",))),
        ("Blink_R", dict(up=1, sides=("Right",))),
        ("Joy", dict(low=1)),
    ):
        P, _, H = deform(lids(Pose(), **a), V, M["N"], W, OFF)
        out[k] = (P, H)
    for k, p in rig.D["parts"]["mouth"]["keys"].items():
        v = V.copy()
        v[mi] = p
        out[k] = (v, OFF)
    return out


def meshes():
    """the three meshes: vid (vertex numbers in the merged figure), tri (local), uv per triangle corner, co, n, w, morphs (name -> delta)"""
    ls = M["ls"]
    T = []
    K = []
    I = []
    for i, q in enumerate(M["F"]):
        for k in range(1, len(q) - 1):
            if M["REG"][i] == "ink":
                I.append((q[0], q[k], q[k + 1]))
            else:
                T.append((q[0], q[k], q[k + 1]))
                K.append((ls[i], ls[i] + k, ls[i] + k + 1))
    H = [q[::-1] for q in flat.hullfaces(M)]
    keys = morph_fields()
    out = []
    for name, tri, uv in (
        ("Mouse", np.array(T), M["UV"][np.array(K)]),
        ("Ink", np.array(I), None),
        ("Outline", np.array(H), None),
    ):
        vid, inv = np.unique(tri, return_inverse=True)
        hull = name == "Outline"
        base = M["V"][vid] + (OFF[vid] if hull else 0)
        d = {}
        for k, (P, O) in keys.items():
            dv = P[vid] + (O[vid] if hull else 0) - base
            dv[np.abs(dv).max(1) < 1e-4] = 0
            if dv.any():
                d[k] = dv
        out.append(dict(name=name, vid=vid, tri=inv.reshape(-1, 3), uv=uv, co=base, n=M["N"][vid], w=W[vid], morphs=d))
    return out


def top4(w):
    j = np.argsort(-w, axis=1, kind="stable")[:, :4]
    x = np.take_along_axis(w, j, 1)
    j[x <= 0] = 0
    x[x < 0] = 0
    return j, x / x.sum(1)[:, None]


def split(m):
    """one output vertex per (vertex, uv) pair: indices into the mesh's vertices, triangles, uv"""
    if m["uv"] is None:
        return np.arange(len(m["vid"])), m["tri"], None
    a = m["tri"].ravel()
    u = m["uv"].reshape(-1, 2)
    key = np.round(np.column_stack([a, u * 1e5])).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return a[first], inv.reshape(-1, 3), u[first]


# ------------------------------------------------------------------ clips
def load():
    """the finished clips, always in the fixed order"""
    have = [k for k in ORDER if os.path.exists(f"build/clip_{k}.npz")]
    assert have, "no clips in build/: run clips.py first"
    out = {}
    for k in have:
        z = np.load(f"build/clip_{k}.npz", allow_pickle=True)
        out[k] = dict(R=np.asarray(z["R"], float), T=np.asarray(z["T"], float), loop=bool(z["loop"]), jp=str(z["jp"]))
    return out


def quats(R):
    """(n,3,3) rotations -> (n,4) x y z w, without sign flips between neighbours"""
    from scipy.spatial.transform import Rotation

    q = Rotation.from_matrix(R).as_quat()
    for i in range(1, len(q)):
        if q[i] @ q[i - 1] < 0:
            q[i] = -q[i]
    return q


def local_tr(clip):
    """per bone local rotation (x y z w) and translation in metres, Y up, for bones with no rest rotation"""
    n = len(clip["R"])
    C = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
    Q = np.stack([quats(C @ clip["R"][:, j] @ C.T) for j in range(len(NAMES))], 1)
    off = HEADS - np.array([HEADS[p] if p >= 0 else 0 * HEADS[0] for p in PARENT])
    L = yup((off + clip["T"]) * SCALE)
    return Q, L


def rest_local():
    off = HEADS - np.array([HEADS[p] if p >= 0 else 0 * HEADS[0] for p in PARENT])
    return yup(off * SCALE)


# ------------------------------------------------------------------ GLB
class Bin:
    def __init__(s):
        s.b = bytearray()
        s.views = []
        s.acc = []

    def view(s, data, target=None):
        while len(s.b) % 4:
            s.b.append(0)
        v = dict(buffer=0, byteOffset=len(s.b), byteLength=len(data))
        if target:
            v["target"] = target
        s.b += data
        s.views.append(v)
        return len(s.views) - 1

    def add(s, a, typ, target=None, minmax=False, ct=None):
        a = np.asarray(a)
        ct = (
            ct
            or {np.dtype("float32"): 5126, np.dtype("uint16"): 5123, np.dtype("uint8"): 5121, np.dtype("uint32"): 5125}[
                a.dtype
            ]
        )
        d = dict(bufferView=s.view(a.tobytes(), target), componentType=ct, count=len(a), type=typ)
        if minmax:
            d["min"] = np.atleast_1d(a.min(0)).tolist()
            d["max"] = np.atleast_1d(a.max(0)).tolist()
        s.acc.append(d)
        return len(s.acc) - 1

    def sparse(s, a):
        a = np.asarray(a, np.float32)
        i = np.nonzero(np.any(a != 0, 1))[0].astype(np.uint32)
        d = dict(
            componentType=5126,
            count=len(a),
            type="VEC3",
            min=a.min(0).tolist(),
            max=a.max(0).tolist(),
            sparse=dict(
                count=len(i),
                indices=dict(bufferView=s.view(i.tobytes()), componentType=5125),
                values=dict(bufferView=s.view(a[i].tobytes())),
            ),
        )
        s.acc.append(d)
        return len(s.acc) - 1


def texture_bytes(other):
    png = open("build/mouse_color.png", "rb").read()
    if len(png) + other < 9e6:
        return png, "image/png"
    from PIL import Image

    f = io.BytesIO()
    Image.open("build/mouse_color.png").convert("RGB").save(f, "JPEG", quality=93, subsampling=0)
    return f.getvalue(), "image/jpeg"


def export_glb(path, clips, ms=None):
    ms = ms or meshes()
    b = Bin()
    n = len(NAMES)

    def mat(name, color, tex=False):
        p = dict(baseColorFactor=list(color) + [1.0], metallicFactor=0.0, roughnessFactor=1.0)
        if tex:
            p["baseColorTexture"] = dict(index=0)
        return dict(name=name, pbrMetallicRoughness=p, doubleSided=False, extensions=dict(KHR_materials_unlit={}))

    mats = [mat("MousePaint", (1, 1, 1), True), mat("Ink", BLACK.tolist()), mat("OutlineInk", BLACK.tolist())]
    nodes = []
    rl = rest_local()
    for j, nm in enumerate(NAMES):
        d = dict(name=nm, translation=rl[j].tolist())
        ch = [k for k in range(n) if PARENT[k] == j]
        if ch:
            d["children"] = ch
        nodes.append(d)
    ibm = np.tile(np.eye(4, dtype=np.float32), (n, 1, 1))
    ibm[:, 3, :3] = -yup(HEADS * SCALE)  # column-major
    skin = dict(
        name="MouseRig", joints=list(range(n)), skeleton=0, inverseBindMatrices=b.add(ibm.reshape(n, 16), "MAT4")
    )
    gm = []
    for mi, m in enumerate(ms):
        v, tri, uv = split(m)
        j, w = top4(m["w"][v])
        N = yup(m["n"][v])
        N /= np.linalg.norm(N, axis=1)[:, None]
        at = dict(
            POSITION=b.add(yup(m["co"][v] * SCALE).astype(np.float32), "VEC3", 34962, True),
            NORMAL=b.add(N.astype(np.float32), "VEC3", 34962),
            JOINTS_0=b.add(j.astype(np.uint8), "VEC4", 34962),
            WEIGHTS_0=b.add(w.astype(np.float32), "VEC4", 34962),
        )
        if uv is not None:
            at["TEXCOORD_0"] = b.add(np.column_stack([uv[:, 0], 1 - uv[:, 1]]).astype(np.float32), "VEC2", 34962)
        idx = tri.ravel()
        idx = idx.astype(np.uint16 if len(v) < 65535 else np.uint32)
        prim = dict(attributes=at, indices=b.add(idx, "SCALAR", 34963), material=mi)
        mesh = dict(name=m["name"], primitives=[prim])
        if m["morphs"]:
            prim["targets"] = [dict(POSITION=b.sparse(yup(d[v] * SCALE))) for d in m["morphs"].values()]
            mesh["weights"] = [0.0] * len(m["morphs"])
            mesh["extras"] = dict(targetNames=list(m["morphs"]))
        gm.append(mesh)
        nodes.append(dict(name=m["name"], mesh=mi, skin=0))
    TL = {k: local_tr(c) for k, c in clips.items()}
    moving = [j for j in range(n) if any(np.abs(L[:, j] - rl[j]).max() > 1e-7 for _, L in TL.values())]
    anims = []
    for k, (Q, L) in TL.items():
        t = b.add((np.arange(len(Q)) / FPS).astype(np.float32), "SCALAR", minmax=True)
        sam = []
        cha = []
        for j in range(n):
            for path_, data, typ in (("rotation", Q[:, j], "VEC4"),) + (
                (("translation", L[:, j], "VEC3"),) if j in moving else ()
            ):
                sam.append(dict(input=t, output=b.add(data.astype(np.float32), typ), interpolation="LINEAR"))
                cha.append(dict(sampler=len(sam) - 1, target=dict(node=j, path=path_)))
        anims.append(dict(name=k, samplers=sam, channels=cha, extras=dict(loop=clips[k]["loop"], jp=clips[k]["jp"])))
    img, mime = texture_bytes(len(b.b))
    iv = b.view(img)
    g = dict(
        asset=dict(version="2.0"),
        extensionsUsed=["KHR_materials_unlit"],
        scene=0,
        scenes=[dict(nodes=[0] + list(range(n, len(nodes))))],
        nodes=nodes,
        meshes=gm,
        skins=[skin],
        materials=mats,
        textures=[dict(source=0, sampler=0)],
        samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)],
        images=[dict(bufferView=iv, mimeType=mime, name="mouse_color")],
        animations=anims,
        accessors=b.acc,
        bufferViews=b.views,
    )
    while len(b.b) % 4:
        b.b.append(0)
    g["buffers"] = [dict(byteLength=len(b.b))]
    js = json.dumps(g, separators=(",", ":"), ensure_ascii=False).encode()
    js += b" " * (-len(js) % 4)
    with open(path, "wb") as f:
        f.write(
            struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(b.b))
            + struct.pack("<II", len(js), 0x4E4F534A)
            + js
            + struct.pack("<II", len(b.b), 0x004E4942)
            + bytes(b.b)
        )


# ------------------------------------------------------------------ FBX (through bpy)
def export_fbx(path, clips, ms=None):
    import bpy
    from bpy_extras import anim_utils
    from mathutils import Matrix, Vector

    ms = ms or meshes()
    shutil.copyfile("build/mouse_color.png", f"{MODELS}/mouse_color.png")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.unit_settings.system = "METRIC"

    def material(name, color=None):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        p = nt.nodes["Principled BSDF"]
        m.use_backface_culling = True
        p.inputs["Roughness"].default_value = 1
        p.inputs["Metallic"].default_value = 0
        if color is None:
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(os.path.abspath(f"{MODELS}/mouse_color.png"))
            nt.links.new(t.outputs[0], p.inputs["Base Color"])
        else:
            p.inputs["Base Color"].default_value = (*color, 1)
            m.diffuse_color = (*color, 1)
        return m

    mats = [material("MousePaint"), material("Ink", BLACK), material("OutlineInk", BLACK)]
    ad = bpy.data.armatures.new("MouseRig")
    ao = bpy.data.objects.new("MouseRig", ad)
    sc.collection.objects.link(ao)
    bpy.context.view_layer.objects.active = ao
    ao.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for nm in NAMES:
        bb = B[nm]
        e = ad.edit_bones.new(nm)
        e.head = bb["head"] * SCALE
        e.tail = bb["tail"] * SCALE
        e.align_roll(Vector(bb["z"]))
        if bb["parent"]:
            e.parent = ad.edit_bones[bb["parent"]]
            e.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    for mi, m in enumerate(ms):
        me = bpy.data.meshes.new(m["name"])
        me.from_pydata((m["co"] * SCALE).tolist(), [], m["tri"].tolist())
        me.update()
        me.polygons.foreach_set("use_smooth", [True] * len(m["tri"]))
        if m["uv"] is not None:
            me.uv_layers.new(name="UVMap").data.foreach_set("uv", m["uv"].ravel())
        me.materials.append(mats[mi])
        me.normals_split_custom_set_from_vertices((m["n"] / np.linalg.norm(m["n"], axis=1)[:, None]).tolist())
        ob = bpy.data.objects.new(m["name"], me)
        sc.collection.objects.link(ob)
        j, w = top4(m["w"])
        for b in np.unique(j[w > 0]):
            g = ob.vertex_groups.new(name=NAMES[b])
            for q, c in zip(*np.nonzero((j == b) & (w > 0))):
                g.add([int(q)], float(w[q, c]), "REPLACE")
        ob.parent = ao
        md = ob.modifiers.new("Skeleton", "ARMATURE")
        md.object = ao
        if m["morphs"]:
            ob.shape_key_add(name="Basis", from_mix=False)
            for k, d in m["morphs"].items():
                sk = ob.shape_key_add(name=k, from_mix=False)
                sk.data.foreach_set("co", ((m["co"] + d) * SCALE).ravel())
                sk.value = 0
    rest = {b.name: np.array(b.matrix_local.to_3x3()) for b in ao.data.bones}
    for b in ao.pose.bones:
        b.rotation_mode = "QUATERNION"
    ao.animation_data_create()
    made = []
    for k, c in clips.items():
        n = len(c["R"])
        a = bpy.data.actions.new(k)
        slot = a.slots.new(id_type="OBJECT", name=ao.name)
        bag = anim_utils.action_ensure_channelbag_for_slot(a, slot)
        for j, nm in enumerate(NAMES):
            r = rest[nm]
            rm = np.einsum("ji,njk,kl->nil", r, c["R"][:, j], r)
            loc = (c["T"][:, j] * SCALE) @ r
            q = quats(rm)[:, [3, 0, 1, 2]]
            for path_, data in (("rotation_quaternion", q), ("location", loc)):
                for ci in range(data.shape[1]):
                    fc = bag.fcurves.new(f'pose.bones["{nm}"].{path_}', index=ci, group_name=nm)
                    fc.keyframe_points.add(n)
                    co = np.empty(2 * n)
                    co[0::2] = np.arange(n)
                    co[1::2] = data[:, ci]
                    fc.keyframe_points.foreach_set("co", co)
                    fc.keyframe_points.foreach_set("interpolation", [1] * n)
                    fc.update()
        made.append((k, a, slot, n))
    for k, a, slot, n in made:  # one NLA strip per clip -> one take per clip, named like the clip
        t = ao.animation_data.nla_tracks.new()
        t.name = k
        s = t.strips.new(k, 0, a)
        s.action_slot = slot
        s.name = k
    sc.frame_start = 0
    sc.frame_end = max(n for *_, n in made) - 1
    bpy.ops.export_scene.fbx(
        filepath=os.path.abspath(path),
        object_types={"ARMATURE", "MESH"},
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        add_leaf_bones=False,
        use_armature_deform_only=False,
        use_mesh_modifiers=False,
        mesh_smooth_type="FACE",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=True,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_simplify_factor=0.0,
        path_mode="RELATIVE",
        embed_textures=False,
    )
    neutral(path)


def neutral(path):
    """overwrite the writer's product name and local folders in the binary file, keeping every string's length"""
    import re

    b = open(path, "rb").read()
    here = os.path.abspath(os.path.dirname(path)).encode()
    b = b.replace(here + b"/", b"./" + b"/" * (len(here) - 1))
    b = re.sub(
        rb"Blender(?: \([^)\x00]*\))?(?: Foundation)?(?: - [0-9][0-9. ]*[0-9])?",
        lambda m: b"Exporter"[: len(m[0])].ljust(len(m[0])),
        b,
    )
    open(path, "wb").write(b)


if __name__ == "__main__":
    t0 = time.time()
    parts = [a for a in sys.argv[1:] if not a.startswith("-")] or ["glb", "fbx"]
    os.makedirs(MODELS, exist_ok=True)
    clips = load()
    ms = meshes()
    print("clips", list(clips))
    for part in parts:
        p = f"{MODELS}/graduate-mouse.{part}"
        (export_glb if part == "glb" else export_fbx)(p, clips, ms)
        print(p, round(os.path.getsize(p) / 1e6, 2), "MB", round(time.time() - t0, 1), "s")
