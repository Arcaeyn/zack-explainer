"""Shared animation machinery for word-timed explainer shorts.

Every video's scene.py subclasses ShotScene and fills in four things:
  beats()            -> self.B (named word times) and self.shots [(name, start, end), ...]
  build()            -> models, lights, camera (call self.make_camera() at the end)
  update(t)          -> pose everything for time t (seconds). Pure function of t: no state carried between frames.
  camera_for(t, name, s0, s1) -> (pos, look, lens, roll, focus_or_None, fstop) for that shot

The base class handles: the frame handler (with motion-blur subframes), easing every shot in from the
previous shot's live camera (no hard cuts), C1 keyed camera paths, and animated shader values through
view-layer attributes (changing material default_values per frame recompiles shaders and crashes EEVEE).
"""
import bpy, json, math, re
from mathutils import Vector, Quaternion

FPS = 30


# ---------------------------------------------------------------- easing / timing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def seg(t, a, b):
    """0 before a, 1 after b, linear between."""
    return clamp((t - a) / (b - a)) if b != a else float(t >= a)


def sm(x):  # smoothstep
    x = clamp(x); return x * x * (3 - 2 * x)


def eio(x):  # ease in-out cubic
    x = clamp(x); return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def eo(x, p=3):  # ease out
    x = clamp(x); return 1 - (1 - x) ** p


def ei(x, p=3):  # ease in
    x = clamp(x); return x ** p


def lerp(a, b, k):
    return a + (b - a) * k


def vlerp(a, b, k):
    return Vector(a).lerp(Vector(b), k)


def env(t, t0, up=0.08, hold=0.5, down=0.12):
    """0 -> 1 -> 0 pulse (highlights: 2-3 frames up, hold, 3-4 frames down)."""
    if t < t0 or t > t0 + up + hold + down:
        return 0.0
    if t < t0 + up:
        return sm((t - t0) / up)
    if t < t0 + up + hold:
        return 1.0
    return 1 - sm((t - t0 - up - hold) / down)


def hermite(t, keys):
    """Smooth (C1) path through keyed (time, value) pairs; values are Vectors or floats. Zero velocity at the ends."""
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    i = max(j for j in range(len(keys) - 1) if keys[j][0] <= t)
    (t0, v0), (t1, v1) = keys[i], keys[i + 1]

    def tan(j):
        if j == 0 or j == len(keys) - 1:
            return v1 * 0 if isinstance(v1, Vector) else 0.0
        return (keys[j + 1][1] - keys[j - 1][1]) / (keys[j + 1][0] - keys[j - 1][0])
    h = t1 - t0
    u = (t - t0) / h
    h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
    return v0 * h00 + tan(i) * (h10 * h) + v1 * h01 + tan(i + 1) * (h11 * h)


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


class Timeline:
    """Word timings from data/<id>/timeline.json (written by tools/tts.py or tools/voiceover.py)."""

    def __init__(self, path):
        self.d = json.load(open(path))
        self.lines = self.d["lines"]

    def at(self, li, word=None, nth=0, end=False):
        """Start (or end) time of the nth occurrence of `word` in line li; without a word, the line's start/end."""
        ln = self.lines[li]
        if word is None:
            return ln["end"] if end else ln["start"]
        n = 0
        for w in ln["words"]:
            if norm(w["w"]) == norm(word):
                if n == nth:
                    return w["e"] if end else w["s"]
                n += 1
        raise KeyError(f"{word!r} not in line {li}: {ln['text']}")


class ShotScene:
    # seconds each shot takes to ease in from the previous shot's live camera. 0 = start exactly on its own pose
    # (use 0 only where the previous shot already ends on this shot's first pose, e.g. one continuous keyed path).
    TIN = {}
    DEFAULT_TIN = 0.8
    END_PAD = 0.65   # hold after the last word before the end card

    def __init__(self, timeline_path):
        self.tl = Timeline(timeline_path)
        self.pv, self.params, self.vis_cache = {}, {}, {}
        self.beats()
        self.build()
        vl = bpy.context.scene.view_layers[0]
        for k, v in self.params.items():
            vl[k] = v
        bpy.app.handlers.frame_change_pre.clear()
        bpy.app.handlers.frame_change_pre.append(self.handler)

    # ---- subclass API
    def beats(self):
        raise NotImplementedError

    def build(self):
        raise NotImplementedError

    def update(self, t):
        pass

    def camera_for(self, t, name, s0, s1):
        raise NotImplementedError

    # ---- shots
    def shot(self, t):
        t = max(0.0, t)
        for name, a, b in self.shots:
            if a <= t < b:
                return name, a, b
        return self.shots[-1]

    def make_camera(self, lens=28, fstop=8.0):
        import lib
        self.cam = lib.camera(lens=lens, fstop=fstop)
        self.cam.data.clip_start = 0.005
        self.cam.data.dof.aperture_blades = 7
        return self.cam

    def set_cam(self, pos, look, lens, roll=0.0, focus=None, fstop=8.0):
        c = self.cam
        c.location = pos
        q = (Vector(look) - Vector(pos)).to_track_quat('-Z', 'Y')
        c.rotation_mode = 'QUATERNION'
        c.rotation_quaternion = q @ Quaternion((0, 0, 1), roll)
        c.data.lens = lens
        c.data.dof.aperture_fstop = fstop
        f = Vector(focus) if focus is not None else Vector(look)
        c.data.dof.focus_distance = max(0.02, (f - Vector(pos)).length)

    def _pose(self, idx, t, depth=0):
        name, s0, s1 = self.shots[idx]
        cur = self.camera_for(t, name, s0, s1)
        tin = self.TIN.get(name, self.DEFAULT_TIN)
        if idx == 0 or tin <= 0 or t >= s0 + tin or depth > 2:
            return cur
        prev = self._pose(idx - 1, t, depth + 1)   # previous shot may itself still be easing in
        k = eio((t - s0) / tin)
        fa = Vector(prev[4]) if prev[4] is not None else Vector(prev[1])
        fb = Vector(cur[4]) if cur[4] is not None else Vector(cur[1])
        return (Vector(prev[0]).lerp(Vector(cur[0]), k), Vector(prev[1]).lerp(Vector(cur[1]), k), lerp(prev[2], cur[2], k),
                lerp(prev[3], cur[3], k), fa.lerp(fb, k), lerp(prev[5], cur[5], k))

    def camera_at(self, t):
        t = max(0.0, t)
        idx = next((i for i, (n, a, b) in enumerate(self.shots) if a <= t < b), len(self.shots) - 1)
        return self._pose(idx, t)

    # ---- per frame
    def handler(self, scene, depsgraph=None):
        t = max(0.0, scene.frame_current_final / FPS)   # clamp: motion-blur subframes before 0 must not wrap to the end
        self.update(t)
        self.set_cam(*self.camera_at(t))
        self.flush_params()

    # ---- animated shader values (view-layer attributes; never set material default_values per frame)
    def wire(self, m, socket, attr, scale=1.0, base=0.0, initial=0.0):
        """Drive Principled `socket` of material m with view-layer attribute `attr` (value = attr*scale + base)."""
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        a = nt.nodes.new("ShaderNodeAttribute"); a.attribute_type = 'VIEW_LAYER'; a.attribute_name = attr
        mul = nt.nodes.new("ShaderNodeMath"); mul.operation = 'MULTIPLY_ADD'
        mul.inputs[1].default_value = scale
        mul.inputs[2].default_value = base
        nt.links.new(a.outputs["Fac"], mul.inputs[0])
        nt.links.new(mul.outputs[0], b.inputs[socket])
        self.params.setdefault(attr, initial)

    def wire_color(self, m, attr, c0, c1, socket="Emission Color"):
        import lib
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        a = nt.nodes.new("ShaderNodeAttribute"); a.attribute_type = 'VIEW_LAYER'; a.attribute_name = attr
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = 'RGBA'
        mix.inputs[6].default_value = lib.hexcol(c0); mix.inputs[7].default_value = lib.hexcol(c1)
        nt.links.new(a.outputs["Fac"], mix.inputs[0])
        nt.links.new(mix.outputs[2], b.inputs[socket])
        self.params.setdefault(attr, 0.0)

    def setp(self, name, v):
        self.pv[name] = float(v)

    def flush_params(self):
        s = bpy.context.scene
        vl = s.view_layers[0]
        for k, v in self.pv.items():
            if vl.get(k) != v:
                vl[k] = v
        s.update_tag()

    def show(self, o, v):
        """Visibility via hide_render only (toggling hide_viewport per frame crashes EEVEE renders)."""
        if self.vis_cache.get(o.name) == v:
            return
        self.vis_cache[o.name] = v
        for c in [o] + list(o.children_recursive):
            c.hide_render = not v
