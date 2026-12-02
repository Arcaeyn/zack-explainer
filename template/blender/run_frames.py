"""Render a frame range, relaunching Blender after crashes (EEVEE crashes intermittently on macOS) and skipping finished frames.
python3 blender/run_frames.py <id> START END PCT SAMPLES OUTDIR      (log: out/<id>/render.log)"""
import subprocess, sys, os, time
vid, a, b, pct, spp, outdir = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5], os.path.abspath(sys.argv[6])
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BLENDER = os.environ.get("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")
env = dict(os.environ, FRAMES_DIR=outdir)
os.makedirs(outdir, exist_ok=True)
os.makedirs(os.path.join(ROOT, "out", vid), exist_ok=True)
log = open(os.path.join(ROOT, "out", vid, "render.log"), "a")
for attempt in range(60):
    missing = [f for f in range(a, b + 1) if not os.path.exists(os.path.join(outdir, f"f{f:04d}.png"))]
    if not missing:
        print("all frames done"); break
    print(f"attempt {attempt}: {len(missing)} missing, starting at {missing[0]}", flush=True)
    subprocess.run([BLENDER, "-b", "--python", os.path.join(HERE, "render.py"), "--", vid,
                    "frames", str(missing[0]), str(b), pct, spp], stdout=log, stderr=subprocess.STDOUT, env=env)
    time.sleep(1)
else:
    sys.exit("gave up after 60 relaunches; see out/%s/render.log" % vid)
