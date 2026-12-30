"""contact sheet: many poses in one picture (drawn look: texture, ink, outline). Ground line at z=0."""

import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
import sys

sys.path.insert(0, ".")
import json, subprocess, tempfile, os, shutil, posed, pv
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw


def sheet(poses, out, yaw=27, pitch=6, s=3.0, w=300, h=440, cols=8, labels=None, shift=0, down=60, par=3):
    """yaw: one number or one per pose. s: pixels per unit. shift: world x of the view centre. down: pixels below the floor line"""
    os.makedirs("build", exist_ok=True)
    os.makedirs("look", exist_ok=True)
    d = os.path.relpath(tempfile.mkdtemp(dir="build"))
    n = len(poses)
    yaws = list(yaw) if hasattr(yaw, "__len__") else [yaw] * n
    for i, p in enumerate(poses):
        pv.save(posed.meshes(p), f"{d}/m{i}")

    def one(i):
        subprocess.run(
            [
                "node",
                pv.WEB + "/ink.js",
                f"{d}/m{i}.json",
                f"{d}/m{i}.png",
                json.dumps([dict(yaw=yaws[i], pitch=pitch, s=s, cx=w / 2 - shift * s, gy=h - down)]),
                str(w),
                str(h),
            ],
            capture_output=True,
        )

    with ThreadPoolExecutor(par) as ex:
        list(ex.map(one, range(n)))
    rows = (n + cols - 1) // cols
    W = Image.new("RGBA", (cols * w, rows * h), (226, 185, 127, 255))
    dr = ImageDraw.Draw(W)
    for i in range(n):
        x, y = (i % cols) * w, (i // cols) * h
        dr.line((x, y + h - down, x + w, y + h - down), fill=(150, 104, 58, 255))
        W.alpha_composite(Image.open(f"{d}/m{i}.png").convert("RGBA").crop((0, 0, w, h)), (x, y))
        if labels:
            dr.text((x + 6, y + 4), str(labels[i]), fill=(20, 16, 12, 255))
    W.convert("RGB").save(out)
    shutil.rmtree(d)
    return W.size


if __name__ == "__main__":
    import time
    from restpose import rest

    t = time.time()
    print(
        sheet([rest()] * 4, "look/cs.png", yaw=(0, 27, 90, 180), cols=4, labels=["f", "q", "s", "b"]),
        round(time.time() - t, 1),
        "s",
    )
