"""Make everything from nothing, in order. usage: python build_all.py [step]   (start at that step, using what build/ already holds)"""

import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

os.chdir(os.path.dirname(os.path.abspath(__file__)))
AT_ONCE = 3  # heavy processes side by side
CLIPS = ["Idle,Jump,Talk,SitIdle", "Run,Wave,Bow,SitDown", "Walk,Dance,HatToss,StandUp"]
STEPS = [  # name, commands that may run side by side
    ("bake", [["-c", "import shape"]]),  # once, before the two halves need it
    ("mesh", [["mesh1.py", "body", "0.5"], ["mesh1.py", "head", "0.5"]]),
    ("quads", [["quads.py", "body", "8000"], ["quads.py", "head", "5400"]]),
    ("refine", [["refine.py", "body"], ["refine.py", "head"]]),
    ("parts", [["parts.py"]]),
    ("uvmap", [["uvmap.py"]]),
    ("paint", [["paint.py", "2"]]),
    ("rig", [["rig.py"]]),
    ("clips", [["clips.py", names] for names in CLIPS]),
    ("clipcheck", [["clipcheck.py"]]),
    ("export", [["export.py"]]),
    ("export_usdz", [["export_usdz.py"]]),
    ("exportcheck", [["exportcheck.py"]]),
]
SHOW = ("clipcheck", "exportcheck")  # their output is the result
running = []
stopped = threading.Event()


def run(step, i, command):
    log = f"build/log_{step}_{i}.txt"
    with open(log, "w") as f:
        if stopped.is_set():
            return 1, log
        p = subprocess.Popen([sys.executable] + command, stdout=f, stderr=subprocess.STDOUT)
        running.append(p)
        code = p.wait()
    if code and not stopped.is_set():  # first failure: stop the ones still running beside it
        stopped.set()
        for other in running:
            if other.poll() is None:
                other.terminate()
        print(f"FAILED: {' '.join(command)}  (full output in {log})")
        print("".join(open(log, errors="replace").readlines()[-30:]))
    return code, log


def main():
    names = [n for n, _ in STEPS]
    start = sys.argv[1] if len(sys.argv) > 1 else names[0]
    if start not in names:
        sys.exit("steps: " + " ".join(names))
    os.makedirs("build", exist_ok=True)
    os.makedirs("look", exist_ok=True)
    total = time.time()
    for step, commands in STEPS[names.index(start) :]:
        t = time.time()
        print(f"{step} ...", flush=True)
        with ThreadPoolExecutor(AT_ONCE) as pool:
            results = list(pool.map(lambda a: run(step, *a), enumerate(commands)))
        if any(code for code, _ in results):
            sys.exit(1)
        if step in SHOW:
            for _, log in results:
                lines = open(log, errors="replace").read().split("\n")
                print("\n".join(x for x in lines if x and "GL Driver" not in x))
        print(f"{step} done {time.time() - t:.1f} s", flush=True)
    print(f"all done {time.time() - total:.1f} s")


if __name__ == "__main__":
    main()
