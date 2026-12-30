import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys, json, subprocess

sys.path.insert(0, ".")
import pv
from PIL import Image

# name: yaw, pitch, centre (x across the view, z), scale
Z = dict(
    earRoot=(180, 8, -17, 76, 45),
    earRootQ=(142, 8, -20, 76, 40),
    earRootF=(0, 8, 17, 76, 45),
    chinQ=(27, 8, -13, 60, 40),
    chinF=(0, 8, 0, 59, 26),
    chinS=(90, 8, -16, 60, 30),
    nbk=(180, 8, 0, 66, 14),
    nqb=(142, 8, 0, 66, 14),
    nsd=(90, 8, 4, 66, 14),
    nq=(27, 8, 2, 66, 14),
    earF=(38, 0, 28, 92, 26),
    earB=(180, 0, -28, 92, 26),
    handF=(0, 0, 34, 30, 30),
    footF=(0, 8, 15, 5, 28),
    footS=(90, 8, -4, 5, 28),
    shoulder=(0, 0, 15, 46, 26),
    capF=(0, 8, 0, 102, 16),
    capB=(180, 14, 0, 100, 16),
    capS=(90, 4, 4, 100, 16),
    face=(0, 0, 0, 68, 22),
    faceQ=(35, 0, -8, 68, 22),
    faceS=(90, 0, -14, 68, 22),
    tuft=(140, 0, 0, 64, 20),
    tail=(120, 0, 26, 30, 18),
    foot34=(35, 20, 8, 6, 26),
    root1=(0, 8, 14, 90, 60),
    root2=(35, 8, 20, 86, 60),
    arm1=(0, 8, 16, 42, 60),
    arm2=(180, 8, -16, 42, 60),
    jaw=(0, 8, 20, 60, 50),
    muz=(35, 8, -14, 66, 50),
    ank=(0, 8, 14, 8, 55),
    ankS=(90, 8, 2, 6, 45),
    neckS=(90, 8, 2, 54, 40),
    bottom=(150, 8, 0, 8, 28),
    capTop=(20, 55, 0, 60, 16),
    armS=(90, 8, -2, 38, 30),
    armF=(0, 8, 14, 38, 30),
    armR=(0, 8, -14, 38, 30),
    armQ=(35, 8, 4, 38, 30),
    armB=(150, 8, -14, 38, 30),
    armT=(20, 50, 4, 20, 26),
    bodyF=(0, 8, 0, 30, 15),
    nose=(0, 0, 0, 67.4, 95),
    eyeL=(30, 0, 2, 74, 60),
    eyeS=(90, 0, -15, 74, 60),
    capT=(20, 60, 0, 54, 14),
)


def go(names, out, w=760, h=700, name="build/pv", cols=3, scale=0.8):
    os.makedirs("look", exist_ok=True)
    ims = []
    for i in range(0, len(names), 5):
        V = []
        for k in names[i : i + 5]:
            y, p, x, z, s = Z[k]
            V.append(dict(yaw=y, pitch=p, s=s, cx=w / 2 - x * s, gy=h / 2 + z * s))
        subprocess.run(
            ["node", pv.WEB + "/ink.js", name + ".json", "look/_z.png", json.dumps(V), str(w), str(h)],
            capture_output=True,
            text=True,
        )
        T = Image.open("look/_z.png").convert("RGBA")
        ims += [T.crop((j * w, 0, (j + 1) * w, h)) for j in range(len(V))]
    rows = (len(ims) + cols - 1) // cols
    W = Image.new("RGBA", (cols * w, rows * h), (226, 185, 127, 255))
    [W.alpha_composite(im, ((i % cols) * w, (i // cols) * h)) for i, im in enumerate(ims)]
    W.convert("RGB").resize((int(cols * w * scale), int(rows * h * scale)), Image.LANCZOS).save(out)


if __name__ == "__main__":
    go(sys.argv[1].split(","), sys.argv[2])
