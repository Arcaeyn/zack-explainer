"""blender -b --python blender/render.py -- <id> stills 0.5,3.2,... [pct] [samples]   -> out/<id>/stills/
   blender -b --python blender/render.py -- <id> frames START END [pct] [samples]   -> out/<id>/frames/ (or $FRAMES_DIR)
Loads videos/<id>/scene.py (class Scene), writes out/<id>/beats.json every run.
Env overrides: FRAMES_DIR, NOBLUR=1, RT_SCALE=1|2|4 (ray-tracing resolution divisor), SHADOW_RAYS, SHADOW_STEPS, NO_RT=1."""
import bpy, sys, os, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
args = sys.argv[sys.argv.index("--") + 1:]
VID, mode, args = args[0], args[1], args[1:]
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "videos", VID))
import anim
import scene as SC
sc = SC.Scene(os.path.join(ROOT, "data", VID, "timeline.json"))
s = bpy.context.scene
if mode == "frames":
    pct = int(args[3]) if len(args) > 3 else 100; samples = int(args[4]) if len(args) > 4 else 24
else:
    pct = int(args[2]) if len(args) > 2 else 100; samples = int(args[3]) if len(args) > 3 else 24
s.render.resolution_percentage = pct
s.eevee.taa_render_samples = samples
if os.environ.get("NOBLUR"): s.render.use_motion_blur = False
if os.environ.get("RT_SCALE"): s.eevee.ray_tracing_options.resolution_scale = os.environ["RT_SCALE"]
if os.environ.get("SHADOW_RAYS"): s.eevee.shadow_ray_count = int(os.environ["SHADOW_RAYS"])
if os.environ.get("SHADOW_STEPS"): s.eevee.shadow_step_count = int(os.environ["SHADOW_STEPS"])
if os.environ.get("NO_RT"): s.eevee.use_raytracing = False
OUT = os.path.join(ROOT, "out", VID)
os.makedirs(OUT, exist_ok=True)
end = sc.B["END"]
json.dump({"end": end, "beats": sc.B, "shots": sc.shots}, open(os.path.join(OUT, "beats.json"), "w"), indent=1)
if mode == "stills":
    d = os.path.join(OUT, "stills"); os.makedirs(d, exist_ok=True)
    for tt in [float(x) for x in args[1].split(",")]:
        s.frame_set(int(round(tt * anim.FPS)))
        s.render.filepath = os.path.join(d, f"t{tt:05.2f}.png")
        t0 = time.time(); bpy.ops.render.render(write_still=True)
        print("STILL", tt, sc.shot(tt)[0], round(time.time() - t0, 1), "s", flush=True)
else:
    d = os.environ.get("FRAMES_DIR") or os.path.join(OUT, "frames"); os.makedirs(d, exist_ok=True)
    for f in range(int(args[1]), int(args[2]) + 1):
        p = os.path.join(d, f"f{f:04d}.png")
        if os.path.exists(p):
            continue
        s.frame_set(f)
        s.render.filepath = p + ".tmp.png"
        t0 = time.time(); bpy.ops.render.render(write_still=True)
        os.replace(p + ".tmp.png", p)   # a crash never leaves a half-written frame behind
        print("FRAME", f, round(time.time() - t0, 1), flush=True)
