# SPDX-License-Identifier: GPL-3.0-or-later
"""Re-read the exported files and compare them with rig.deform. usage: python exportcheck.py [glb usd fbx pic ...]  (no argument: all, two at a time)"""

import sys, os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ".")
import numpy as np, json, struct, subprocess, time
import export as E
from export import NAMES, SCALE, M, W, OFF, MODELS, yup, rig


def setup():
    clips = E.load()
    ms = E.meshes()
    two = [k for k in ("Walk", "Dance") if k in clips]
    two = two if len(two) == 2 else list(clips)[:2]
    return clips, ms, two


def frames(c):
    n = len(c["R"])
    return [int(n * a) for a in (0.2, 0.5, 0.8)]


def pose(c, f):
    p = rig.Pose()
    p.rot = {b: c["R"][f, j] for j, b in enumerate(NAMES)}
    p.loc = {b: c["T"][f, j] for j, b in enumerate(NAMES)}
    return p


def expect(ms, p):
    P, _, H = rig.deform(p, M["V"], M["N"], W, OFF)
    return [P[m["vid"]] + (H[m["vid"]] if m["name"] == "Outline" else 0) for m in ms]


def mouth_and_lids():
    """morph targets as absolute positions, worked out here without the exporter"""
    V = M["V"]
    out = {}
    mi = np.nonzero(M["VP"] == M["names"].index("mouth"))[0]
    for k, v in rig.D["parts"]["mouth"]["keys"].items():
        x = V.copy()
        x[mi] = v
        out[k] = (x, OFF)
    for k, a in (
        ("Blink_L", dict(up=1, sides=("Left",))),
        ("Blink_R", dict(up=1, sides=("Right",))),
        ("Joy", dict(low=1)),
    ):
        P, _, H = rig.deform(rig.lids(rig.Pose(), **a), V, M["N"], W, OFF)
        out[k] = (P, H)
    return out


def morph_err(ms, got):
    """got[mesh][name] = deltas in modelling units, per mesh vertex"""
    worst = 0
    names = []
    for k, (P, H) in mouth_and_lids().items():
        for m, g in zip(ms, got):
            o = m["name"] == "Outline"
            want = P[m["vid"]] + (H[m["vid"]] if o else 0) - M["V"][m["vid"]] - (OFF[m["vid"]] if o else 0)
            d = g.get(k, 0 * want)
            worst = max(worst, np.abs(d - want).max())
        names.append(k)
    return worst * SCALE * 1000, names


def zup(a):
    return np.stack([a[..., 0], -a[..., 2], a[..., 1]], -1)


# ------------------------------------------------------------------ GLB
def check_glb():
    clips, ms, two = setup()
    path = f"{MODELS}/graduate-mouse.glb"
    v = subprocess.run(["node", "web/validate.js", path], capture_output=True, text=True).stdout
    print(v.split("\n")[0])
    assert v, "the validator did not run: npm install at the top of the repository"
    B = open(path, "rb").read()
    jl = struct.unpack("<I", B[12:16])[0]
    g = json.loads(B[20 : 20 + jl])
    bin_ = B[28 + jl :]

    def acc(i):
        a = g["accessors"][i]
        k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
        t = {5126: np.float32, 5123: np.uint16, 5121: np.uint8, 5125: np.uint32}[a["componentType"]]

        def rd(view, n, t_):
            v = g["bufferViews"][view]
            return np.frombuffer(bin_, t_, n, v["byteOffset"])

        x = (
            rd(a["bufferView"], a["count"] * k, t).reshape(a["count"], k).copy()
            if "bufferView" in a
            else np.zeros((a["count"], k), t)
        )
        if "sparse" in a:
            s = a["sparse"]
            x[rd(s["indices"]["bufferView"], s["count"], np.uint32)] = rd(
                s["values"]["bufferView"], s["count"] * k, t
            ).reshape(-1, k)
        return x.astype(float) if t == np.float32 else x

    nodes = g["nodes"]
    skin = g["skins"][0]
    J = skin["joints"]
    ibm = acc(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    par = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}

    def mat(t, q):
        from scipy.spatial.transform import Rotation

        m = np.eye(4)
        m[:3, :3] = Rotation.from_quat(q).as_matrix()
        m[:3, 3] = t
        return m

    def skinned(anim, f):
        tr = {}
        if anim:
            for ch in anim["channels"]:
                s = anim["samplers"][ch["sampler"]]
                assert abs(acc(s["input"])[f, 0] - f / E.FPS) < 1e-5
                tr[ch["target"]["node"], ch["target"]["path"]] = acc(s["output"])[f]
        G = {}

        def glob(i):
            if i not in G:
                loc = mat(
                    tr.get((i, "translation"), nodes[i].get("translation", [0, 0, 0])),
                    tr.get((i, "rotation"), [0, 0, 0, 1]),
                )
                G[i] = glob(par[i]) @ loc if i in par else loc
            return G[i]

        JM = np.array([glob(j) @ ibm[k] for k, j in enumerate(J)])
        out = []
        for me in g["meshes"]:
            at = me["primitives"][0]["attributes"]
            p = acc(at["POSITION"])
            j = acc(at["JOINTS_0"])
            w = acc(at["WEIGHTS_0"])
            h = np.column_stack([p, np.ones(len(p))])
            S = np.einsum("vk,vkij->vij", w, JM[j])
            out.append(np.einsum("vij,vj->vi", S, h)[:, :3])
        return out

    sv = [E.split(m)[0] for m in ms]
    anims = {a["name"]: a for a in g["animations"]}

    def err(k, f):
        return (
            max(
                np.linalg.norm(a - yup(b * SCALE)[i], axis=1).max()
                for a, b, i in zip(skinned(anims[k], f), expect(ms, pose(clips[k], f)), sv)
            )
            * 1000
        )

    for k in two:
        print(f"  {k}: " + ", ".join(f"frame {f} max {err(k,f):.6f} mm" for f in frames(clips[k])))
    print("  all clips, 3 frames each: max %.6f mm" % max(err(k, f) for k in clips for f in frames(clips[k])))
    got = []
    for me, m, i in zip(g["meshes"], ms, sv):
        d = {}
        for k, t in zip(me.get("extras", {}).get("targetNames", []), me["primitives"][0].get("targets", [])):
            x = np.zeros((len(m["vid"]), 3))
            x[i] = zup(acc(t["POSITION"])) / SCALE
            d[k] = x
        got.append(d)
    e, names = morph_err(ms, got)
    print(
        f"  morphs {len(names)} checked, max {e:.5f} mm;",
        {me["name"]: len(me.get("extras", {}).get("targetNames", [])) for me in g["meshes"]},
    )
    rest = skinned(None, 0)
    pts = rest[0]
    low = min(r[:, 1].min() for r in rest)
    print("  height %.4f m, lowest point %.5f m (outline included)" % (max(r[:, 1].max() for r in rest[:2]), low))
    print("  animations", [a["name"] for a in g["animations"]])
    print(
        "  meshes",
        [
            (
                me["name"],
                len(acc(me["primitives"][0]["attributes"]["POSITION"])),
                g["accessors"][me["primitives"][0]["indices"]]["count"] // 3,
            )
            for me in g["meshes"]
        ],
    )
    print(
        "  materials unlit, one-sided:",
        all("KHR_materials_unlit" in m["extensions"] and not m["doubleSided"] for m in g["materials"]),
        "| texture",
        g["images"][0]["mimeType"],
        "| size %.2f MB" % (len(B) / 1e6),
    )


# ------------------------------------------------------------------ USDZ
def check_usd():
    from pxr import Usd, UsdSkel, UsdUtils, UsdGeom

    clips, ms, two = setup()
    import export_usdz

    clips["All"], rg = export_usdz.joined(clips)
    has_checker = hasattr(UsdUtils, "ComplianceChecker")
    if not has_checker:
        print(
            "ARKit check skipped (this usd-core has no ComplianceChecker); to add it: pip install --no-deps --target source/usd25 usd-core==25.8"
        )
    for k in ("Idle", "Walk", "Wave", "Dance", "All"):
        path = f"{MODELS}/graduate-mouse-{k.lower()}.usdz"
        if k not in clips:
            print(path, "skipped: no clip")
            continue
        bad = []
        warn = []
        arkit = "arkit skipped"
        if has_checker:
            cc = UsdUtils.ComplianceChecker(arkit=True)
            cc.CheckCompliance(path)
            bad = list(cc.GetErrors()) + list(cc.GetFailedChecks())
            warn = list(cc.GetWarnings())
            arkit = f"arkit errors {len(bad)} warnings {len(warn)}"
        st = Usd.Stage.Open(path)
        root = UsdSkel.Root(st.GetDefaultPrim())
        cache = UsdSkel.Cache()
        pred = Usd.PrimDefaultPredicate
        cache.Populate(root, pred)
        bind = cache.ComputeSkelBindings(root, pred)[0]
        sq = cache.GetSkelQuery(bind.GetSkeleton())
        tg = {t.GetPrim().GetName(): t for t in bind.GetSkinningTargets()}
        worst = 0
        fr = frames(clips[k]) if k != "All" else [(x + y) // 2 for x, y in rg.values()] + [y for _, y in rg.values()]
        for f in fr:
            xf = sq.ComputeSkinningTransforms(f)
            for m, want in zip(ms, expect(ms, pose(clips[k], f))):
                q = tg[m["name"] + "Mesh"]
                pts = UsdGeom.Mesh(q.GetPrim()).GetPointsAttr().Get()
                assert q.ComputeSkinnedPoints(xf, pts, f)
                worst = max(worst, np.linalg.norm(np.array(pts) - yup(want * SCALE), axis=1).max() * 1000)
        got = []
        for m in ms:
            d = {}
            for c in st.GetPrimAtPath("/Mouse/" + m["name"] + "Mesh").GetChildren():
                if c.IsA(UsdSkel.BlendShape):
                    s = UsdSkel.BlendShape(c)
                    x = np.zeros((len(m["vid"]), 3))
                    x[np.array(s.GetPointIndicesAttr().Get())] = zup(np.array(s.GetOffsetsAttr().Get())) / SCALE
                    d[c.GetName()] = x
            got.append(d)
        print(
            f"{path}: {arkit} | frames {fr} max {worst:.6f} mm | morphs max {morph_err(ms,got)[0]:.5f} mm | {st.GetStartTimeCode():.0f}-{st.GetEndTimeCode():.0f} @{st.GetTimeCodesPerSecond():.0f} up {UsdGeom.GetStageUpAxis(st)} m/unit {UsdGeom.GetStageMetersPerUnit(st)} | {os.path.getsize(path)/1e6:.2f} MB"
        )
        for x in bad + warn:
            print("   ", x)


# ------------------------------------------------------------------ FBX
def check_fbx():
    import bpy
    from io_scene_fbx import parse_fbx

    clips, ms, two = setup()
    path = os.path.abspath(f"{MODELS}/graduate-mouse.fbx")
    tree, _ = parse_fbx.parse(path)
    takes = []

    def walk(e):
        if e.id == b"AnimationStack":
            takes.append(e.props[1].split(b"\x00")[0].decode())
        for c in e.elems:
            if c is not None:
                walk(c)

    walk(tree)
    print("fbx takes", len(takes), takes)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = E.FPS
    bpy.ops.import_scene.fbx(filepath=path, anim_offset=0.0)
    obs = {o.name: o for o in bpy.context.scene.objects}
    ao = next(o for o in obs.values() if o.type == "ARMATURE")
    sc = bpy.context.scene
    print(
        "  objects",
        sorted(obs),
        "bones",
        len(ao.data.bones),
        "vertices",
        [len(obs[m["name"]].data.vertices) for m in ms],
    )
    acts = list(bpy.data.actions)

    def use(k):
        a = next(
            a
            for a in acts
            if k in a.name.split("|")
            and any(s.identifier == "OB" + ao.name or ao.name in a.name.split("|")[0] for s in a.slots)
        )
        ao.animation_data.action = a
        ao.animation_data.action_slot = a.slots[0]
        return a

    def world(o):
        ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = ev.to_mesh()
        x = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", x)
        ev.to_mesh_clear()
        T = np.array(o.matrix_world)
        return x.reshape(-1, 3) @ T[:3, :3].T + T[:3, 3]

    worst = 0
    for k in two:
        a = use(k)
        n = len(clips[k]["R"])
        line = []
        for f in frames(clips[k]):
            sc.frame_set(f)
            e = (
                max(
                    np.linalg.norm(world(obs[m["name"]]) - w * SCALE, axis=1).max()
                    for m, w in zip(ms, expect(ms, pose(clips[k], f)))
                )
                * 1000
            )
            line.append(f"frame {f} max {e:.6f} mm")
            worst = max(worst, e)
        print(f"  {k} (range {a.frame_range[0]:.0f}-{a.frame_range[1]:.0f}, clip 0-{n-1}): " + ", ".join(line))
    got = []
    for m in ms:
        sk = obs[m["name"]].data.shape_keys
        d = {}
        if sk:

            def co(kb):
                x = np.empty(len(kb.data) * 3)
                kb.data.foreach_get("co", x)
                return x.reshape(-1, 3)

            base = co(sk.key_blocks[0])
            T = np.array(obs[m["name"]].matrix_world)[:3, :3]
            for kb in sk.key_blocks[1:]:
                d[kb.name] = (co(kb) - base) @ T.T / SCALE
        got.append(d)
    e, _ = morph_err(ms, got)
    print(
        f'  morphs {[len(d) for d in got]}, max {e:.5f} mm | size {os.path.getsize(path)/1e6:.2f} MB | texture beside it: {os.path.exists(f"{MODELS}/mouse_color.png")}'
    )


# ------------------------------------------------------------------ picture: three.js (GLB) over the drawn-look sheet of the same frame
HTML = """<!doctype html><style>body{margin:0;background:transparent}</style><script type="importmap">{"imports":{"three":"/three/three.module.js","three/addons/":"/three/addons/"}}</script>
<script type="module">
import * as T from 'three'; import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const R=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true,alpha:true}); document.body.append(R.domElement);
const gl=await new GLTFLoader().loadAsync('/models/graduate-mouse.glb'); const sc=new T.Scene(), g=new T.Group(); g.add(gl.scene); g.rotation.x=Math.PI/2; sc.add(g); gl.scene.traverse(o=>{o.frustumCulled=false});
window.shoot=(clip,time,yaws,scale)=>{g.scale.setScalar(1/scale); const w=300,h=440,s=3,cx=150,gy=380; R.setSize(w*yaws.length,h); R.setScissorTest(true); R.setClearColor(0,0);
 const mx=new T.AnimationMixer(gl.scene); mx.clipAction(gl.animations.find(a=>a.name===clip)).play(); mx.setTime(time);
 yaws.forEach((yaw,i)=>{const cam=new T.OrthographicCamera(-cx/s,(w-cx)/s,gy/s,(gy-h)/s,1,900); const t=yaw*Math.PI/180,e=6*Math.PI/180; cam.up.set(0,0,1); cam.position.set(Math.sin(t)*Math.cos(e),-Math.cos(t)*Math.cos(e),Math.sin(e)).multiplyScalar(400); cam.lookAt(0,0,0); R.setViewport(i*w,0,w,h); R.setScissor(i*w,0,w,h); R.clear(); R.render(sc,cam)}); return true};
window.ready=true;
</script>"""
JS = """const [,,web,three,models,here,out,clip,time,yaws,scale]=process.argv;
const {chromium}=require(require.resolve('playwright',{paths:[web]})),http=require('http'),fs=require('fs'),path=require('path');const mime={'.html':'text/html','.js':'text/javascript','.glb':'model/gltf-binary'};
(async()=>{const srv=http.createServer((q,r)=>{const p=decodeURIComponent(q.url.split('?')[0]);const f=p.startsWith('/three/')?three+p.slice(6):p.startsWith('/models/')?models+p.slice(7):here+p;fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);r.end();return}r.writeHead(200,{'content-type':mime[path.extname(f)]||'application/octet-stream'});r.end(d)})}).listen(0);
const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});const Y=JSON.parse(yaws);const pg=await b.newPage({viewport:{width:300*Y.length,height:440}});pg.on('pageerror',e=>console.log('pageerror',e.message));
await pg.goto(`http://localhost:${srv.address().port}/index.html`);await pg.waitForFunction('window.ready===true',null,{timeout:60000});await pg.evaluate(a=>shoot(...a),[clip,+time,Y,+scale]);await pg.screenshot({path:out,omitBackground:true});await b.close();srv.close()})().catch(e=>{console.error(e.message);process.exit(1)});"""


def check_pic():
    from PIL import Image, ImageDraw
    import clipsheet

    clips, ms, two = setup()
    k = "Dance" if "Dance" in clips else list(clips)[0]
    f = frames(clips[k])[0]
    yaws = [0, 27, 90, 180]
    d = "build/_chk"
    os.makedirs(d, exist_ok=True)
    open(d + "/index.html", "w").write(HTML)
    open(d + "/shot.js", "w").write(JS)
    r = subprocess.run(
        [
            "node",
            d + "/shot.js",
            os.path.abspath("web"),
            os.path.abspath("../viewer/three"),
            os.path.abspath(MODELS),
            os.path.abspath(d),
            d + "/three.png",
            k,
            str(f / E.FPS),
            json.dumps(yaws),
            str(SCALE),
        ],
        capture_output=True,
        text=True,
    )
    print(r.stdout + r.stderr, end="")
    clipsheet.sheet([pose(clips[k], f)] * 4, d + "/flat.png", yaw=yaws, cols=4, par=2)
    A = Image.new("RGBA", (1200, 440), (226, 185, 127, 255))
    ImageDraw.Draw(A).line((0, 380, 1200, 380), fill=(150, 104, 58, 255))
    A.alpha_composite(Image.open(d + "/three.png").convert("RGBA"))
    A = A.convert("RGB")
    F = Image.open(d + "/flat.png").convert("RGB")
    a = np.asarray(A, float)
    b = np.asarray(F, float)
    df = np.abs(a - b).max(2)
    fig = np.abs(b - [226, 185, 127]).max(2) > 20
    print(
        f"picture {k} frame {f}: mean colour difference {df[fig].mean():.2f}/255 on the figure, pixels differing by more than 40: {100*(df[fig]>40).mean():.2f}%",
        " per view "
        + str(
            [
                round(float(100 * (df[:, i * 300 : (i + 1) * 300][fig[:, i * 300 : (i + 1) * 300]] > 40).mean()), 2)
                for i in range(4)
            ]
        ),
    )
    C = Image.new("RGB", (1200, 880))
    C.paste(A, (0, 0))
    C.paste(F, (0, 440))
    ImageDraw.Draw(C).text((6, 4), "three.js (GLB)", fill=(0, 0, 0))
    ImageDraw.Draw(C).text((6, 444), "flat.meshes", fill=(0, 0, 0))
    C.save("build/check_three_vs_flat.png")


PARTS = dict(glb=check_glb, usd=check_usd, fbx=check_fbx, pic=check_pic)
if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 1 and os.environ.get("CHK_CHILD"):
        PARTS[args[0]]()
        sys.exit()
    from concurrent.futures import ThreadPoolExecutor

    t = time.time()
    clips = E.load()
    print("clips:", list(clips))
    import glob, shutil, importlib.util

    src = glob.glob("build/clip_*.npz") + [
        "build/merged.pkl",
        "build/weights.npz",
        "build/parts.pkl",
        "build/mouse_color.png",
    ]
    made = glob.glob(f"{MODELS}/graduate-mouse*.*")
    if made and max(map(os.path.getmtime, src)) > min(map(os.path.getmtime, made)):
        print("WARNING: inputs are newer than the exported files, run export.py and export_usdz.py again")
    pxr_info = os.path.join(os.path.dirname(importlib.util.find_spec("pxr").origin), "pluginfo")
    for part in ("usdShaders", "usdHydra/resources/shaders"):  # the 25.8 wheel ships without these shader lists
        have, want = os.path.join(pxr_info, part), os.path.join("usd25/pxr/pluginfo", part)
        if os.path.isdir("usd25/pxr/pluginfo") and os.path.isdir(have) and not os.path.isdir(want):
            shutil.copytree(have, want)

    def run(p):
        env = dict(os.environ, CHK_CHILD="1")
        if p == "usd" and os.path.isdir("usd25"):
            env["PYTHONPATH"] = os.path.abspath("usd25")  # newer usd-core dropped ComplianceChecker
        r = subprocess.run([sys.executable, "exportcheck.py", p], capture_output=True, text=True, env=env)
        out = "\n".join(
            l
            for l in (r.stdout + r.stderr).split("\n")
            if l
            and "GL Driver" not in l
            and "Warning" not in l
            and not l.lstrip().startswith(("m=", "FBX import", "import finished"))
        )
        return f"--- {p}" + ("" if r.returncode == 0 else f" FAILED ({r.returncode})") + "\n" + out, r.returncode

    with ThreadPoolExecutor(2) as ex:
        res = list(ex.map(run, args or list(PARTS)))
    for o, _ in res:
        print(o)
    print(round(time.time() - t, 1), "s")
    sys.exit(1 if any(c for _, c in res) else 0)
