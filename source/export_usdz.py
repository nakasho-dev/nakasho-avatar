"""../models/graduate-mouse-{idle,walk,wave,dance,all}.usdz for AR Quick Look: one clip each (all: every clip on one timeline), UsdSkel, the same three meshes, all light in emissiveColor."""

import sys, os, shutil, tempfile, time

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ".")
import numpy as np
from pxr import Usd, UsdGeom, UsdSkel, UsdShade, UsdUtils, Sdf, Gf, Vt, Kind
import export as E

WANT = ["Idle", "Walk", "Wave", "Dance"]


def v3(a):
    return Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(a, np.float32))


def shader(stage, path, ident):
    s = UsdShade.Shader.Define(stage, path)
    s.CreateIdAttr(ident)
    return s


def material(stage, path, tex=None, color=(0, 0, 0)):
    m = UsdShade.Material.Define(stage, path)
    p = shader(stage, path + "/Surface", "UsdPreviewSurface")
    p.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(0, 0, 0))
    p.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(1.0)
    p.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(0.0)
    p.CreateInput("ior", Sdf.ValueTypeNames.Float).Set(1.0)
    em = p.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f)
    if tex:
        r = shader(stage, path + "/st", "UsdPrimvarReader_float2")
        r.CreateInput("varname", Sdf.ValueTypeNames.String).Set("st")
        st = r.CreateOutput("result", Sdf.ValueTypeNames.Float2)
        t = shader(stage, path + "/Color", "UsdUVTexture")
        t.CreateInput("file", Sdf.ValueTypeNames.Asset).Set(tex)
        t.CreateInput("sourceColorSpace", Sdf.ValueTypeNames.Token).Set("sRGB")
        for a in ("wrapS", "wrapT"):
            t.CreateInput(a, Sdf.ValueTypeNames.Token).Set("clamp")
        t.CreateInput("st", Sdf.ValueTypeNames.Float2).ConnectToSource(st)
        em.ConnectToSource(t.CreateOutput("rgb", Sdf.ValueTypeNames.Float3))
    else:
        em.Set(Gf.Vec3f(*[float(c) for c in color]))
    m.CreateSurfaceOutput().ConnectToSource(p.CreateOutput("surface", Sdf.ValueTypeNames.Token))
    return m


def build(name, clip, ms, path):
    d = tempfile.mkdtemp(dir="build")
    shutil.copyfile("build/mouse_color.png", d + "/mouse_color.png")
    st = Usd.Stage.CreateNew(d + "/model.usdc")
    UsdGeom.SetStageUpAxis(st, UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(st, 1.0)
    n = len(clip["R"])
    st.SetStartTimeCode(0)
    st.SetEndTimeCode(n - 1)
    st.SetTimeCodesPerSecond(E.FPS)
    st.SetFramesPerSecond(E.FPS)
    root = UsdSkel.Root.Define(st, "/Mouse")
    st.SetDefaultPrim(root.GetPrim())
    Usd.ModelAPI(root).SetKind(Kind.Tokens.component)
    joints = []
    for j, nm in enumerate(E.NAMES):
        joints.append(nm if E.PARENT[j] < 0 else joints[E.PARENT[j]] + "/" + nm)
    sk = UsdSkel.Skeleton.Define(st, "/Mouse/Skeleton")
    sk.CreateJointsAttr(joints)
    W = E.yup(E.HEADS * E.SCALE)
    rl = E.rest_local()

    def mat4(t):
        m = Gf.Matrix4d(1)
        m.SetTranslateOnly(Gf.Vec3d(*map(float, t)))
        return m

    sk.CreateBindTransformsAttr(Vt.Matrix4dArray([mat4(t) for t in W]))
    sk.CreateRestTransformsAttr(Vt.Matrix4dArray([mat4(t) for t in rl]))
    anim = UsdSkel.Animation.Define(st, "/Mouse/" + name)
    anim.CreateJointsAttr(joints)
    Q, L = E.local_tr(clip)
    ta, ra, sa = anim.CreateTranslationsAttr(), anim.CreateRotationsAttr(), anim.CreateScalesAttr()
    sa.Set(Vt.Vec3hArray([Gf.Vec3h(1, 1, 1)] * len(joints)))
    for f in range(n):
        ta.Set(v3(L[f]), f)
        ra.Set(Vt.QuatfArray([Gf.Quatf(float(q[3]), float(q[0]), float(q[1]), float(q[2])) for q in Q[f]]), f)
    allkeys = list(dict.fromkeys(k for m in ms for k in m["morphs"]))
    anim.CreateBlendShapesAttr(allkeys)
    anim.CreateBlendShapeWeightsAttr(Vt.FloatArray([0.0] * len(allkeys)))
    b = UsdSkel.BindingAPI.Apply(root.GetPrim())
    b.CreateSkeletonRel().SetTargets([sk.GetPath()])
    b.CreateAnimationSourceRel().SetTargets([anim.GetPath()])
    mats = [
        material(st, "/Mouse/Materials/Paint", tex="./mouse_color.png"),
        material(st, "/Mouse/Materials/Ink", color=E.BLACK),
        material(st, "/Mouse/Materials/OutlineInk", color=E.BLACK),
    ]
    UsdGeom.Scope.Define(st, "/Mouse/Materials")
    # bounds over the whole clip, from the skinned joints' motion applied to every vertex
    P0 = [E.yup(m["co"] * E.SCALE) for m in ms]
    lo = np.full(3, np.inf)
    hi = -lo
    from export import deform, Pose

    for f in range(0, n, 2):
        p = Pose()
        p.rot = {b_: clip["R"][f, j] for j, b_ in enumerate(E.NAMES)}
        p.loc = {b_: clip["T"][f, j] for j, b_ in enumerate(E.NAMES)}
        P = E.yup(deform(p, ms[2]["co"], ms[2]["n"], ms[2]["w"])[0] * E.SCALE)
        lo = np.minimum(lo, P.min(0))
        hi = np.maximum(hi, P.max(0))
    ext = v3(np.array([lo - 0.005, hi + 0.005]))
    root.CreateExtentAttr(ext)
    for m, mt in zip(ms, mats):
        me = UsdGeom.Mesh.Define(st, "/Mouse/" + m["name"] + "Mesh")
        p = E.yup(m["co"] * E.SCALE)
        nn = E.yup(m["n"])
        nn /= np.linalg.norm(nn, axis=1)[:, None]
        me.CreatePointsAttr(v3(p))
        me.CreateFaceVertexCountsAttr(Vt.IntArray([3] * len(m["tri"])))
        me.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(np.ascontiguousarray(m["tri"].ravel(), np.int32)))
        me.CreateNormalsAttr(v3(nn))
        me.SetNormalsInterpolation("vertex")
        me.CreateSubdivisionSchemeAttr("none")
        me.CreateDoubleSidedAttr(False)
        me.CreateOrientationAttr("rightHanded")
        me.CreateExtentAttr(ext)
        if m["uv"] is not None:
            u, inv = np.unique(m["uv"].reshape(-1, 2).astype(np.float32), axis=0, return_inverse=True)
            pv = UsdGeom.PrimvarsAPI(me).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, "faceVarying")
            pv.Set(Vt.Vec2fArray.FromNumpy(np.ascontiguousarray(u)))
            pv.SetIndices(Vt.IntArray.FromNumpy(np.ascontiguousarray(inv.ravel(), np.int32)))
        mb = UsdShade.MaterialBindingAPI.Apply(me.GetPrim())
        mb.Bind(mt)
        sb = UsdSkel.BindingAPI.Apply(me.GetPrim())
        sb.CreateSkeletonRel().SetTargets([sk.GetPath()])
        sb.CreateGeomBindTransformAttr(Gf.Matrix4d(1))
        j, w = E.top4(m["w"])
        sb.CreateJointIndicesPrimvar(False, 4).Set(Vt.IntArray.FromNumpy(np.ascontiguousarray(j.ravel(), np.int32)))
        sb.CreateJointWeightsPrimvar(False, 4).Set(Vt.FloatArray.FromNumpy(np.ascontiguousarray(w.ravel(), np.float32)))
        if m["morphs"]:
            tg = []
            for k, dv in m["morphs"].items():
                bs = UsdSkel.BlendShape.Define(st, me.GetPath().AppendChild(k))
                i = np.nonzero(np.any(dv != 0, 1))[0]
                bs.CreateOffsetsAttr(v3(E.yup(dv[i] * E.SCALE)))
                bs.CreatePointIndicesAttr(Vt.IntArray.FromNumpy(np.ascontiguousarray(i, np.int32)))
                tg.append(bs.GetPath())
            sb.CreateBlendShapesAttr(list(m["morphs"]))
            sb.CreateBlendShapeTargetsRel().SetTargets(tg)
    st.GetRootLayer().Save()
    if os.path.exists(path):
        os.remove(path)
    ok = UsdUtils.CreateNewARKitUsdzPackage(Sdf.AssetPath(d + "/model.usdc"), path)
    shutil.rmtree(d)
    assert ok, path


def joined(clips):
    """all clips one after another on one timeline; every clip starts on a full second, poses are held in between. -> clip, {name:(first,last) frame}"""
    R = []
    T = []
    rg = {}
    n = 0
    for k, c in clips.items():
        a = 0 if not n else -(-(n + 9) // E.FPS) * E.FPS
        h = (a - n) // 2
        if a:
            R += [R[-1][-1:]] * h + [c["R"][:1]] * (a - n - h)
            T += [T[-1][-1:]] * h + [c["T"][:1]] * (a - n - h)
        R.append(c["R"])
        T.append(c["T"])
        n = a + len(c["R"])
        rg[k] = (a, n - 1)
    R = np.concatenate(R)
    assert len(R) == n
    return dict(R=R, T=np.concatenate(T)), rg


if __name__ == "__main__":
    t0 = time.time()
    os.makedirs(E.MODELS, exist_ok=True)
    clips = E.load()
    ms = E.meshes()
    for k in WANT:
        p = f"{E.MODELS}/graduate-mouse-{k.lower()}.usdz"
        if k not in clips:
            print("no clip", k)
            continue
        build(k, clips[k], ms, p)
        print(p, round(os.path.getsize(p) / 1e6, 2), "MB", round(time.time() - t0, 1), "s")
    c, rg = joined(clips)
    p = f"{E.MODELS}/graduate-mouse-all.usdz"
    build("AllMotions", c, ms, p)
    print(
        p,
        round(os.path.getsize(p) / 1e6, 2),
        "MB",
        len(c["R"]),
        "frames",
        {k: (round(a / E.FPS, 2), round(b / E.FPS, 2)) for k, (a, b) in rg.items()},
        round(time.time() - t0, 1),
        "s",
    )
