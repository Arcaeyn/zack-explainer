"""How an automatic mahjong table works: a Zack D. Films style short.

Everything is a deterministic function of time t (seconds), keyed to the narration's word timings
(studio/data/autotable/timeline.json), so swapping the voice re-times every beat.
"""
import bpy, math, json, os, random, re
from mathutils import Vector, Matrix, Euler, Quaternion
import lib, table, hands

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TW, TH, TD = lib.TW, lib.TH, lib.TD
TOP = table.TOP
FPS = 30
BLUE_HEX, YELLOW_HEX = "#1660CC", "#E8A800"
YEL = "#FFE94A"


# ---------------------------------------------------------------- timing helpers
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def seg(t, a, b):
    return clamp((t - a) / (b - a)) if b != a else float(t >= a)


def sm(x):  # smoothstep
    x = clamp(x); return x * x * (3 - 2 * x)


def eio(x):  # ease in-out cubic
    x = clamp(x); return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def eo(x, p=3):  # ease out (sharp)
    x = clamp(x); return 1 - (1 - x) ** p


def ei(x, p=3):
    x = clamp(x); return x ** p


def lerp(a, b, k):
    return a + (b - a) * k


def vlerp(a, b, k):
    return Vector(a).lerp(Vector(b), k)


def env(t, t0, up=0.08, hold=0.5, down=0.12):
    """0->1->0 envelope (highlight pulses: 2-3 frames up, hold, ~3-4 frames down)."""
    if t < t0 or t > t0 + up + hold + down:
        return 0.0
    if t < t0 + up:
        return sm((t - t0) / up)
    if t < t0 + up + hold:
        return 1.0
    return 1 - sm((t - t0 - up - hold) / down)


def norm(w):
    return re.sub(r"[^a-z0-9\-']", "", w.lower()).replace("'", "")


class Timeline:
    def __init__(self, path):
        self.d = json.load(open(path))
        self.lines = self.d["lines"]

    def at(self, li, word=None, nth=0, end=False):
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


# ---------------------------------------------------------------- scene
class Scene:
    def __init__(self, timeline_path):
        self.tl = Timeline(timeline_path)
        self.beats()
        self.sfx = []
        self.build()

    # ---------------- beats
    def beats(self):
        a = self.tl.at
        B = {}
        B.update(tiles=a(0, "tiles"), pushed=a(0, "pushed"), center=a(0, "center"), before=a(0, "before"), drop=a(0, "drop"),
                 spinning=a(0, "spinning"), disc=a(0, "disc"), where=a(0, "where"), magnets=a(0, "magnets"), flip=a(0, "flip"),
                 same=a(0, "same"), way=a(0, "way"), because=a(0, "because"), every=a(0, "every"), magnet=a(0, "magnet"),
                 hidden=a(0, "hidden"), inside=a(0, "inside"), l0end=a(0, end=True))
        B.update(then=a(1, "then"), four=a(1, "four"), magnetic=a(1, "magnetic"), wheels=a(1, "wheels"), pick=a(1, "pick"),
                 one=a(1, "one"), time=a(1, "time"), send=a(1, "send"), belt=a(1, "belt"), each=a(1, "each"), side=a(1, "side"),
                 counting=a(1, "counting"), until=a(1, "until"), exactly=a(1, "exactly"), t34=a(1, "thirty-four"), l1end=a(1, end=True))
        B.update(those=a(2, "those"), stacked=a(2, "stacked"), pairs=a(2, "pairs"), seventeen=a(2, "seventeen"), long=a(2, "long"),
                 parked=a(2, "parked"), under=a(2, "under"), edge=a(2, "edge"), l2end=a(2, end=True))
        B.update(so=a(3, "so"), wall=a(3, "wall"), rises=a(3, "rises"), next=a(3, "next"), isnt=a(3, "isnt"),
                 tiles2=a(3, "tiles"), pushed2=a(3, "pushed"), l3end=a(3, end=True))
        B.update(its=a(4, "its"), other=a(4, "other"), set=a(4, "set"), shuffled=a(4, "shuffled"), while_=a(4, "while"),
                 playing=a(4, "playing"), l4end=a(4, end=True))
        B["END"] = B["l4end"] + 0.65
        self.B = B
        # shot windows
        S = [
            ("push", 0.0, B["before"] - 0.08),
            ("dive", B["before"] - 0.08, B["where"] - 0.06),
            ("flip", B["where"] - 0.06, B["because"] - 0.06),
            ("xray", B["because"] - 0.06, B["then"] - 0.12),
            ("wheels", B["then"] - 0.12, B["send"] - 0.08),
            ("ride", B["send"] - 0.08, B["counting"] - 0.10),
            ("count", B["counting"] - 0.10, B["those"] - 0.12),
            ("stack", B["those"] - 0.12, B["so"] - 0.14),
            ("rise", B["so"] - 0.14, B["its"] - 0.08),
            ("final", B["its"] - 0.08, B["END"] + 5.0),
        ]
        self.shots = S

    def shot(self, t):
        t = max(0.0, t)
        for name, a, b in self.shots:
            if a <= t < b:
                return name, a, b
        return self.shots[-1]

    def cue(self, t, kind, gain=1.0):
        self.sfx.append({"t": round(t, 3), "type": kind, "gain": gain})

    # ---------------- build
    def build(self):
        s = self.s = lib.reset()
        lib.setup_render("EEVEE", samples=64)
        s.eevee.use_shadows = True
        lib.world("#0c1418", 0.45)
        col = s.collection
        table.build_room(col)
        P = self.P = table.build_table(col, None)
        self.rnd = random.Random(7)
        R = self.rnd

        # ghostable shell materials (X-ray): felt, rails, cabinet, drawers, legs, strip felt
        self.ghost_mats = []
        for mn in ("felt", "rail", "body"):
            m = bpy.data.materials[mn]
            m.surface_render_method = 'BLENDED'
            try:
                m.use_transparent_shadow = mn in ("felt", "rail")  # light passes through the ghosted top, not the cabinet
            except Exception:
                pass
            m.use_backface_culling = True
            self.ghost_mats.append(m)
        # lift the column with the box
        P["column"].parent = P["cbox"]
        P["column"].location = (0, 0, -0.105)

        # ---- lights
        self.key = lib.area("key", (0.10, -0.25, 1.95), (0, 0, TOP), 0.7, float(os.environ.get("KEY", "70")), "#FFDDB0", shape="DISK")
        self.fill = lib.area("fill", (-1.6, -1.4, 1.5), (0, 0, TOP), 1.4, 60, "#7FA8FF")
        self.rim = lib.area("rim", (1.2, 1.5, 1.4), (0, 0, TOP), 1.0, 90, "#FFB980")
        self.inner = lib.area("inner", (0.0, -0.15, TOP - 0.03), (0, 0, table.DISC_Z), 0.5, 0.0, "#FFF2E0")
        self.inner2 = lib.area("inner2", (0.30, -0.45, 0.70), (0.1, -0.2, 0.68), 0.3, 0.0, "#CFE3FF")
        self.groove_light = lib.area("groove_light", (0.05, -0.12, TOP - 0.01), (0.0, -0.26, table.WALL_Z0), 0.25, 0.0, "#FFF1DD")
        # pendant lamp shade over the table (visible in wides)
        shade_m = lib.mat("shade", "#9C7A45", rough=0.3, metal=0.85, emit="#FFB060", emit_strength=0.6)
        bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=0.30, radius2=0.08, depth=0.18, end_fill_type='NOTHING', location=(0, 0, 2.05))
        sh = bpy.context.object; sh.name = "shade"; sh.data.materials.append(shade_m)
        sh.modifiers.new("solid", 'SOLIDIFY').thickness = 0.004
        for c in sh.users_collection:
            c.objects.unlink(sh)
        col.objects.link(sh)
        table.cyl_obj("cord", 0.004, 1.2, (0, 0, 2.7), lib.mat("cordm", "#111111"), col, verts=8)
        table.cyl_obj("lampbulb", 0.035, 0.05, (0, 0, 1.98), lib.mat("lampbulbm", "#FFF0D8", emit="#FFE2B0", emit_strength=40), col, verts=24)

        # ---- tiles: blue pool (the set being pushed in), yellow walls (the other set), hero tile (Red Dragon)
        self.blue = []
        faces = [i for i in range(34)] * 5
        R.shuffle(faces)
        faces = faces * 2
        for i in range(290):  # 0-109 disc/felt, 110-149 conveyor, 150-289 groove stacks
            o = lib.make_tile(faces[i], BLUE_HEX, "blue", name=f"B{i:03d}")
            self.blue.append(o)
        self.yellow = []
        for i in range(136):
            o = lib.make_tile(faces[(i * 7) % len(faces)], YELLOW_HEX, "yellow", name=f"Y{i:03d}")
            self.yellow.append(o)
        self.hero = self.make_hero()
        self.kids = {o.name: list(o.children) for o in self.blue + self.yellow + [self.hero]}
        self.vis_cache = {}

        # yellow highlight on the yellow back material (for the final reveal)
        self.mat_yback = bpy.data.materials["back_yellow"]
        self.mat_bback = bpy.data.materials["back_blue"]
        self.mag_mat = bpy.data.materials["magnet"]

        # ---- outline shells for the 4 wheels (inverted hull, emissive yellow)
        self.wheel_glow = []
        for k, S in enumerate(P["seats"]):
            m = lib.mat(f"wglow{k}", YEL, emit=YEL, emit_strength=0.0)
            src = bpy.data.objects[f"wheel{k}_m"]
            g = bpy.data.objects.new(f"wheel{k}_glow", src.data)
            col.objects.link(g); g.parent = S["wheel"]
            g.scale = (1.12, 1.12, 1.06)
            g.material_slots[0].link = 'OBJECT'; g.material_slots[0].material = m
            self.wheel_glow.append((g, m))
        # belt glow: belt material emission per seat
        self.belt_mats = []
        for k, S in enumerate(P["seats"]):
            m = lib.mat(f"beltm{k}", "#111214", rough=0.7, emit=YEL, emit_strength=0.0)
            S["belt"].material_slots[0].link = 'OBJECT'; S["belt"].material_slots[0].material = m
            self.belt_mats.append(m)

        # ---- hands: near pair (seat 0) and far pairs (seats 1-3)
        self.hands = []
        for k in range(4):
            for side in (-1, 1):
                h = hands.make_hand(f"hand{k}{'L' if side < 0 else 'R'}", col, left=side < 0)
                self.hands.append((k, side, h))
        # ---- felt tiles layout (seat-local), for the push shots
        self.felt_layout = {}
        for k in range(4):
            lay = []
            n = 30 if k == 0 else 16
            for i in range(n):
                x = R.uniform(-0.16, 0.16)
                y = R.uniform(-0.36, -0.13)
                lay.append((x, y, R.uniform(-0.6, 0.6), R.random() < 0.55))
            self.felt_layout[k] = lay
        # ---- disc slots for the blue tiles (disc-local polar), packed in rings
        self.slots = []
        rings = [(0.045, 4), (0.085, 8), (0.125, 12), (0.165, 16), (0.205, 20)]
        for r, n in rings:
            off = R.random() * math.tau
            for j in range(n):
                self.slots.append((r + R.uniform(-0.008, 0.008), off + j / n * math.tau + R.uniform(-0.05, 0.05)))
        R.shuffle(self.slots)
        self.slot_info = []
        ha = math.atan2(-0.20, -0.06) - 0.35 * self.B["where"]
        self.hero_slot = {"r": 0.145, "a": ha}
        hx, hy = 0.145 * math.cos(ha), 0.145 * math.sin(ha)
        cx, cy = 0.215 * math.cos(ha + 0.12), 0.215 * math.sin(ha + 0.12)
        self.slots = [(r, a) for r, a in self.slots if (r * math.cos(a) - hx) ** 2 + (r * math.sin(a) - hy) ** 2 > 0.035 ** 2
                      and (r * math.cos(a) - cx) ** 2 + (r * math.sin(a) - cy) ** 2 > 0.06 ** 2]
        for i, (r, a) in enumerate(self.slots[:110]):
            self.slot_info.append({"r": r, "a": a, "yaw": R.uniform(0, math.tau), "up": R.random() < 0.5,
                                   "drop": None, "flip": None})

        # ---- camera
        self.cam = lib.camera(lens=24, fstop=2.8)
        self.cam.data.clip_start = 0.005
        self.cam.data.dof.aperture_blades = 7
        self.pv = {}
        self.wire_all()
        bpy.app.handlers.frame_change_pre.clear()
        bpy.app.handlers.frame_change_pre.append(self.handler)

    def make_hero(self):
        """Red Dragon with its own materials (so it can go X-ray) and a small magnet inside, off-center toward the back."""
        o = lib.make_tile(33, BLUE_HEX, "blue", name="HERO")
        hm = {}
        for c in o.children:
            if c.name.endswith("_iv"):
                m = bpy.data.materials["ivory"].copy(); m.name = "hero_ivory"
            elif c.name.endswith("_bk"):
                m = bpy.data.materials["back_blue"].copy(); m.name = "hero_back"
            else:
                continue
            m.surface_render_method = 'BLENDED'
            c.material_slots[0].link = 'OBJECT'; c.material_slots[0].material = m
            hm[c.name[-2:]] = m
        self.hero_mats = hm
        mag = table.cyl_obj("hero_magnet", 0.0058, 0.0034, (0, 0.0, -TD * 0.18), lib.mat("hero_mag_m", "#D0D6DE", rough=0.15, metal=1.0, emit=YEL, emit_strength=0.0), self.s.collection, verts=32)
        mag.parent = o
        self.hero_mag = mag
        return o

    # ---------------- animated shader params (view-layer attributes: updated per frame without recompiling)
    def wire(self, m, socket, attr, scale=1.0, base=None):
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        a = nt.nodes.new("ShaderNodeAttribute"); a.attribute_type = 'VIEW_LAYER'; a.attribute_name = attr
        mul = nt.nodes.new("ShaderNodeMath"); mul.operation = 'MULTIPLY_ADD'
        mul.inputs[1].default_value = scale
        mul.inputs[2].default_value = 0.0 if base is None else base
        nt.links.new(a.outputs["Fac"], mul.inputs[0])
        nt.links.new(mul.outputs[0], b.inputs[socket])
        self.params.setdefault(attr, 0.0)

    def wire_color(self, m, attr, c0, c1):
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        a = nt.nodes.new("ShaderNodeAttribute"); a.attribute_type = 'VIEW_LAYER'; a.attribute_name = attr
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = 'RGBA'
        mix.inputs[6].default_value = lib.hexcol(c0); mix.inputs[7].default_value = lib.hexcol(c1)
        nt.links.new(a.outputs["Fac"], mix.inputs[0])
        nt.links.new(mix.outputs[2], b.inputs["Emission Color"])
        self.params.setdefault(attr, 0.0)

    def setp(self, name, v):
        self.pv[name] = float(v)

    def flush_params(self):
        vl = self.s.view_layers[0]
        for k, v in self.pv.items():
            if vl.get(k) != v:
                vl[k] = v
        self.s.update_tag()

    def wire_all(self):
        self.params = {}
        for m in self.ghost_mats:
            self.wire(m, "Alpha", "ghost")
        bm_ = bpy.data.materials["plast_white"].copy(); bm_.name = "barrel_m"
        bm_.surface_render_method = 'BLENDED'
        self.P["barrel"].material_slots[0].link = 'OBJECT'; self.P["barrel"].material_slots[0].material = bm_
        self.wire(bm_, "Alpha", "ghostb")
        self.params["ghostb"] = 1.0
        self.wire(self.mag_mat, "Emission Strength", "mag", 6.0)
        self.mag_mat.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = lib.hexcol(YEL)
        self.wire(self.mat_yback, "Emission Strength", "yback", 1.6)
        self.mat_yback.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = lib.hexcol(YEL)
        for m in self.hero_mats.values():
            self.wire(m, "Alpha", "hero_a")
        self.wire(self.hero_mag.active_material, "Emission Strength", "hero_mag")
        for k, (g, m) in enumerate(self.wheel_glow):
            self.wire(m, "Emission Strength", f"wg{k}", 16.0)
        for k, m in enumerate(self.belt_mats):
            self.wire(m, "Emission Strength", f"belt{k}", 2.5)
        for k, S in enumerate(self.P["seats"]):
            self.wire(S["led"].active_material, "Emission Strength", f"led{k}", 18.0)
            self.wire(S["cnt_txt"].active_material, "Emission Strength", f"cnt{k}", 1.0)
            self.wire_color(S["cnt_txt"].active_material, f"cnty{k}", "#5BFF9A", "#FFE94A")
        vl = self.s.view_layers[0]
        for k, v in self.params.items():
            vl[k] = v

    # ---------------- utilities
    def show(self, o, v):
        if self.vis_cache.get(o.name) == v:
            return
        self.vis_cache[o.name] = v
        for c in self.kids.get(o.name, [o]):
            c.hide_render = not v
            pass

    def place(self, o, M):
        o.matrix_world = M

    def ghost(self, a):
        self.setp("ghost", a)

    def disc_angle(self, t):
        return 0.35 * t  # rad/s, slow (well under 1 rev/s)

    def disc_world(self, r, a, t, z=0.0):
        """World matrix of a point on the spinning disc at polar (r, a) in disc space."""
        D = self.P["disc_root"].matrix_world
        ang = a + self.disc_angle(t)
        return D @ Matrix.Translation((r * math.cos(ang), r * math.sin(ang), z))

    @staticmethod
    def tile_rot(face_up, yaw):
        R = Matrix.Rotation(yaw, 4, 'Z')
        if not face_up:
            R = R @ Matrix.Rotation(math.pi, 4, 'Y')
        return R

    def set_cam(self, pos, look, lens, roll=0.0, focus=None, fstop=2.8):
        c = self.cam
        c.location = pos
        d = Vector(look) - Vector(pos)
        q = d.to_track_quat('-Z', 'Y')
        c.rotation_mode = 'QUATERNION'
        c.rotation_quaternion = q @ Quaternion((0, 0, 1), roll)
        c.data.lens = lens
        c.data.dof.aperture_fstop = fstop
        f = Vector(focus) if focus is not None else Vector(look)
        c.data.dof.focus_distance = max(0.02, (f - Vector(pos)).length)

    # every shot eases in from wherever the previous shot's camera is (no jumps)
    TIN = {"push": 0.0, "dive": 0.0, "flip": 1.0, "xray": 0.8, "wheels": 0.7, "ride": 0.8, "count": 0.9, "stack": 0.8, "rise": 1.0, "final": 0.0}

    def camera_at(self, t, depth=0):
        t = max(0.0, t)
        idx = next((i for i, (n, a, b) in enumerate(self.shots) if a <= t < b), len(self.shots) - 1)
        name, s0, s1 = self.shots[idx]
        cur = self.camera_for(t, name, s0, s1)
        tin = self.TIN.get(name, 0.0)
        if idx == 0 or tin <= 0 or t >= s0 + tin or depth > 2:
            return cur
        pn, p0, p1 = self.shots[idx - 1]
        prev = self.camera_for(t, pn, p0, p1)
        if depth < 2 and t < p0 + self.TIN.get(pn, 0.0) + tin:
            prev = self.camera_at_shot(idx - 1, t, depth + 1)
        k = eio((t - s0) / tin)
        pos = Vector(prev[0]).lerp(Vector(cur[0]), k)
        look = Vector(prev[1]).lerp(Vector(cur[1]), k)
        lens = lerp(prev[2], cur[2], k)
        roll = lerp(prev[3], cur[3], k)
        fa = Vector(prev[4]) if prev[4] is not None else Vector(prev[1])
        fb = Vector(cur[4]) if cur[4] is not None else Vector(cur[1])
        return pos, look, lens, roll, fa.lerp(fb, k), lerp(prev[5], cur[5], k)

    def camera_at_shot(self, idx, t, depth):
        name, s0, s1 = self.shots[idx]
        cur = self.camera_for(t, name, s0, s1)
        tin = self.TIN.get(name, 0.0)
        if idx == 0 or tin <= 0 or t >= s0 + tin:
            return cur
        pn, p0, p1 = self.shots[idx - 1]
        prev = self.camera_for(t, pn, p0, p1)
        k = eio((t - s0) / tin)
        fa = Vector(prev[4]) if prev[4] is not None else Vector(prev[1])
        fb = Vector(cur[4]) if cur[4] is not None else Vector(cur[1])
        return (Vector(prev[0]).lerp(Vector(cur[0]), k), Vector(prev[1]).lerp(Vector(cur[1]), k), lerp(prev[2], cur[2], k),
                lerp(prev[3], cur[3], k), fa.lerp(fb, k), lerp(prev[5], cur[5], k))

    @staticmethod
    def hermite(t, keys):
        """Smooth (C1) path through keyed (time, value) pairs; values are Vectors or floats."""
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

    def open_path(self):
        """One continuous camera path for the push, the dive through the hole and the arrival over the disc."""
        if getattr(self, "_open", None):
            return self._open
        B, Z = self.B, table.DISC_Z
        V = Vector
        P = [(0.0, V((0.12, -0.72, TOP + 0.33))), (B["center"] + 0.1, V((0.05, -0.47, TOP + 0.25))),
             (B["before"] + 0.45, V((0.025, -0.19, TOP + 0.12))), (B["drop"] + 0.35, V((0.015, -0.065, TOP + 0.005))),
             (B["spinning"] + 0.25, V((-0.03, -0.14, TOP - 0.05))), (B["disc"] + 0.45, V((-0.06, -0.20, TOP - 0.06)))]
        L = [(0.0, V((0.0, -0.13, TOP))), (B["center"] + 0.1, V((0.0, -0.07, TOP - 0.01))),
             (B["before"] + 0.45, V((0.0, -0.04, TOP - 0.13))), (B["drop"] + 0.35, V((0.0, -0.02, Z + 0.03))),
             (B["spinning"] + 0.25, V((0.02, 0.0, Z + 0.01))), (B["disc"] + 0.45, V((0.03, 0.02, Z + 0.005)))]
        self._open = (P, L)
        return self._open

    # ---------------- per-frame
    def handler(self, scene, depsgraph=None):
        t = scene.frame_current_final / FPS
        self.update(t)

    def update(self, t):
        B, P = self.B, self.P
        name, s0, s1 = self.shot(t)
        # ---- global mechanism state
        P["disc"].rotation_euler = (0, 0, self.disc_angle(t))
        for k, S in enumerate(P["seats"]):
            S["wheel"].rotation_euler.rotate_axis('Z', 0)  # keep orientation
            base = table.seat_frame(k) @ Matrix.Translation((table.WHEEL_X, -table.WHEEL_Y, table.WHEEL_Z)) @ Matrix.Rotation(math.pi / 2, 4, 'Y')
            S["wheel"].matrix_world = base @ Matrix.Rotation(self.WHEEL_W * t, 4, 'Z')
            # belt cleats
            p0, p1, q = S["belt_p0"], S["belt_p1"], S["belt_q"]
            L = (p1 - p0).length
            te = self.belt_time(t, k, name)
            for j, c in enumerate(S["cleats"]):
                u = ((j / len(S["cleats"])) + te / self.BELT) % 1.0
                c.location = p0.lerp(p1, u) + (q @ Vector((0, 0, 0.002)))
        # default states
        ghost = 1.0
        inner = 0.0
        cbox_up = 1.0
        for k, (g, m) in enumerate(self.wheel_glow):
            self.setp(f"wg{k}", 0.0)
            g.hide_render = True
        for k in range(4):
            self.setp(f"belt{k}", 0.0); self.setp(f"led{k}", 0.0); self.setp(f"cnt{k}", 0.0); self.setp(f"cnty{k}", 0.0)
        self.setp("mag", 0.0); self.setp("yback", 0.0); self.setp("hero_a", 1.0); self.setp("hero_mag", 0.0)
        gb = 1.0
        if name == "wheels":
            gb = 1.0 - 0.8 * sm(seg(t, s0, s0 + 0.6)) * (1 - sm(seg(t, B["wheels"] + 0.2, B["pick"] + 0.3)))
        elif name in ("final",) or (name == "rise" and t > B["isnt"] - 0.2):
            gb = 0.5
        self.setp("ghostb", gb)
        self.hero_mag.hide_render = True
        for S in P["seats"]:
            S["beam"].hide_render = True
            S["cnt_txt"].hide_render = True
        for o in self.blue + self.yellow:
            pass
        used_blue = set(); used_yellow = set()
        hand_state = {}

        # ================================================================ shots
        if name == "push" or name == "rise":
            self.felt_push(t, name, used_blue, hand_state)
        if name in ("dive", "flip", "xray", "wheels", "ride", "final") or (name == "rise" and t > B["isnt"] - 0.3):
            self.disc_tiles(t, name, used_blue)
        if name in ("wheels", "ride", "count", "stack", "final"):
            self.conveyor(t, name, used_blue)
        if name in ("stack", "final"):
            self.stacking(t, name, used_blue)
        if name in ("rise", "final"):
            self.walls(t, name, used_yellow)

        # ---- per-shot camera + looks
        c = self.camera_at(t)
        self.set_cam(*c)
        # deep focus: depth of field only on the room-scale shots, where the subject is the whole table
        self.cam.data.dof.use_dof = name in ("push", "rise", "final")
        G = 0.05
        if name in ("dive",):
            k = sm(seg(t, B["drop"] - 0.05, B["drop"] + 0.6))
            ghost = 1.0 - (1 - G) * k
            inner = k
        if name in ("flip", "xray", "wheels", "ride", "count", "stack"):
            ghost, inner = G, 1.0
            if name == "stack":
                k = seg(t, B["parked"] - 0.2, B["under"] + 0.1)
                ghost = G + 0.22 * sm(k)
        if name == "rise":
            ghost = lerp(0.27, 1.0, sm(seg(t, s0, s0 + 0.6))) - 0.82 * sm(seg(t, B["isnt"] - 0.1, B["isnt"] + 0.45))
            inner = 1.0 - ghost
        if name == "final":
            ghost = 0.18
            inner = 1.0
        self.ghost(ghost)
        self.inner.data.energy = 4.0 * inner
        self.groove_light.data.energy = 3.0 * inner
        self.inner2.data.energy = 2.5 * inner
        # console: raised during the push, drops at "So" (the second press closes it and raises the walls)
        if name == "rise":
            cbox_up = 1.0 - eio(seg(t, B["so"] + 0.05, B["wall"] + 0.15))
        elif name == "final":
            cbox_up = 0.0
        P["cbox"].location = (0, 0, TOP + table.BOX_H / 2 - 0.006 + 0.0015 + table.BOX_RISE * cbox_up)
        self.highlights(t, name)
        hide1 = name == "count"
        if getattr(self, "_hide1", None) != hide1:
            self._hide1 = hide1
            for o in self.s.objects:
                if o.name.startswith(("groove1", "strip1", "rods1", "rocker1", "crank1")):
                    o.hide_render = hide1
        self.hands_update(t, name, hand_state)
        # hide unused tiles
        for i, o in enumerate(self.blue):
            if i not in used_blue:
                self.show(o, False)
        for i, o in enumerate(self.yellow):
            if i not in used_yellow:
                self.show(o, False)
        # strips rest flush unless the rise is running
        if name not in ("rise", "final"):
            for k, S in enumerate(P["seats"]):
                self.strip_pose(k, 0.0)
        self.flush_params()

    # ---------------------------------------------------------------- pieces
    def felt_push(self, t, name, used, hand_state):
        """Blue tiles on the felt being swept into the center hole (seat-local layouts)."""
        B = self.B
        if name == "push":
            t0, t1 = -0.35, B["before"] + 0.2
        else:  # last tiles going in at the start of the rise shot
            t0, t1 = B["so"] - 1.1, B["so"] + 0.15
        k_all = (t - t0) / (t1 - t0)
        idx = 0
        hole = table.HOLE / 2
        for k in range(4):
            F = table.seat_frame(k)
            lay = self.felt_layout[k]
            if name == "rise":
                lay = lay[:6] if k == 0 else lay[:4]
            ymin = min(p[1] for p in lay)
            # hand front line: from y=-0.42 to just past the hole edge
            lag = 0.0 if k == 0 else 0.12 * k
            kk = eio(clamp((t - t0 - lag) / (t1 - t0)))
            if name == "rise":
                kk = lerp(0.55, 1.0, eio(clamp((t - t0 - lag) / (t1 - t0))))
            yf = lerp(-0.44, -0.15 if k == 0 else -0.17, kk)
            hand_state[k] = (yf, kk)
            for i, (x0, y0, yaw0, up) in enumerate(lay):
                o = self.blue[idx]; idx += 1
                y = max(y0, yf + 0.02 + 0.45 * (y0 - ymin)) + 0.10 * kk ** 3
                funnel = clamp((y - y0) / 0.25)
                x = x0 * (1 - 0.55 * funnel)
                yaw = yaw0 * (1 - 0.5 * funnel)
                edge = -hole - TH * 0.3
                if y < edge:
                    M = F @ Matrix.Translation((x, y, TOP + TD / 2)) @ self.tile_rot(up, yaw)
                    self.show(o, True); used.add(self.blue.index(o) if False else idx - 1)
                    self.place(o, M)
                else:
                    # tipping over the edge and falling into the hole
                    over = (y - edge) / 0.03
                    ft = clamp(over)
                    fall = max(0.0, over - 1.0) * 0.045
                    z = TOP + TD / 2 - 0.5 * 9.8 * fall * fall * 12 - 0.01 * ft
                    if z < TOP - 0.22:
                        self.show(o, False); continue
                    tip = Matrix.Rotation(-1.1 * ft - 3.0 * fall, 4, 'X')
                    M = F @ Matrix.Translation((x, edge + 0.012 * ft + fall * 0.3, z)) @ tip @ self.tile_rot(up, yaw)
                    self.show(o, True); used.add(idx - 1)
                    self.place(o, M)
        # hero tile: face-up Red Dragon in the near group during the push shot
        if name == "push":
            F = table.seat_frame(0)
            yf, kk = hand_state[0]
            y0 = -0.20
            y = max(y0, yf + 0.02 + 0.45 * (y0 - (-0.36)))
            edge = -table.HOLE / 2 - TH * 0.3
            # land exactly on "center"
            yc = lerp(y0, edge + 0.03, sm(seg(t, B["pushed"] - 0.1, B["center"] + 0.05)))
            y = max(y, yc)
            if y < edge:
                M = F @ Matrix.Translation((0.012, y, TOP + TD / 2)) @ self.tile_rot(True, 0.15)
            else:
                over = (y - edge) / 0.03
                ft = clamp(over); fall = max(0.0, (t - B["center"] - 0.05)) * 1.0
                z = TOP + TD / 2 - 0.5 * 9.8 * fall * fall - 0.01 * ft
                M = F @ Matrix.Translation((0.012, edge + 0.012 * ft + fall * 0.05, z)) @ Matrix.Rotation(-1.1 * ft - 2.5 * fall, 4, 'X') @ self.tile_rot(True, 0.15)
            self.show(self.hero, True)
            self.place(self.hero, M)
        else:
            self.show(self.hero, False)

    def disc_tiles(self, t, name, used):
        """Blue tiles raining onto the spinning disc, then flipping until all lie back-up."""
        B = self.B
        rnd = random.Random(11)
        base = 0
        n = len(self.slot_info)
        for i, si in enumerate(self.slot_info):
            o = self.blue[(base + i) % len(self.blue)]
            ui = (base + i) % len(self.blue)
            # drop time: spread across the dive
            d0 = B["before"] - 0.35 + (i / n) * (B["disc"] - B["before"] + 0.6)
            if name == "final" or (name == "rise"):
                d0 = -10
            ff = rnd.random()
            flip_t = lerp(B["flip"] - 0.05, B["same"] + 0.05, ff) if not si["up"] else None
            # orientation after landing: face up/down; tiles that start face-up flip back-up during the flip shot
            face_up = si["up"]
            fk = 0.0
            if flip_t is None:
                face_up = False
            if si["up"] is False:
                face_up = False
            if si["up"]:
                ft = lerp(B["flip"] - 0.1, B["same"], ff)
                fk = seg(t, ft, ft + 0.28)
                face_up = fk < 0.5
            r, a = si["r"], si["a"]
            jitter = 0.004 * math.sin(t * 3.1 + i)
            if t < d0:
                self.show(o, False); continue
            if t < d0 + 0.42:
                # fall from the hole to the slot
                k = (t - d0) / 0.42
                start = Matrix.Translation((rnd.uniform(-0.06, 0.06) * 0 + 0.04 * math.cos(i), 0.04 * math.sin(i), TOP - 0.02))
                land = self.disc_world(r, a, d0 + 0.42, TD / 2 + 0.001)
                p = start.to_translation().lerp(land.to_translation(), ei(k, 2))
                p.z = lerp(TOP - 0.02, land.to_translation().z, k * k)
                rot = Matrix.Rotation(si["yaw"] + 4.0 * (1 - k), 4, 'Z') @ Matrix.Rotation(3.0 * (1 - k) * (1 if i % 2 else -1), 4, 'X')
                if not face_up:
                    rot = rot @ Matrix.Rotation(math.pi, 4, 'Y')
                M = Matrix.Translation(p) @ rot
            else:
                lift = 0.022 * math.sin(math.pi * fk) if 0 < fk < 1 else 0.0
                D = self.disc_world(r + jitter, a, t, TD / 2 + 0.001 + lift)
                rot = Matrix.Rotation(si["yaw"], 4, 'Z')
                flip = math.pi * (fk if si["up"] else 1.0)
                rot = rot @ Matrix.Rotation(flip, 4, 'Y')
                M = D @ rot
            self.show(o, True); used.add(ui)
            self.place(o, M)
            if si["up"] and abs(t - (lerp(B["flip"] - 0.1, B["same"], ff) + 0.25)) < 0.5 / FPS and name == "flip":
                pass
        # hero tile on the disc (dive/flip/xray): lands near the camera side, flips at "flip"
        if name in ("dive", "flip", "xray"):
            hr, ha = self.hero_slot["r"], self.hero_slot["a"]
            land_t = B["disc"] - 0.25
            if name == "dive" and t < land_t:
                k = seg(t, B["before"] - 0.1, land_t)
                start = Vector((0.012, -table.HOLE / 2, TOP - 0.05))
                land = self.disc_world(hr, ha, land_t, TD / 2 + 0.001).to_translation()
                p = start.lerp(land, ei(k, 1.6)); p.z = lerp(start.z, land.z, k * k)
                M = Matrix.Translation(p) @ Matrix.Rotation(0.15 + 5 * (1 - k), 4, 'Z') @ Matrix.Rotation(-2.4 * (1 - k), 4, 'X')
            else:
                fk = seg(t, B["flip"] - 0.02, B["flip"] + 0.32)
                lift = 0.03 * math.sin(math.pi * fk)
                D = self.disc_world(hr, ha, t, TD / 2 + 0.001 + lift)
                M = D @ Matrix.Rotation(math.pi / 2, 4, 'Z') @ Matrix.Rotation(math.pi * eio(fk), 4, 'Y')
            self.show(self.hero, True)
            self.place(self.hero, M)

    def belt_pos(self, k, u):
        S = self.P["seats"][k]
        p0, p1, q = S["belt_p0"], S["belt_p1"], S["belt_q"]
        return p0.lerp(p1, u) + (q @ Vector((0, 0, TD / 2 + 0.001))), q

    PHI0 = math.asin(((table.DISC_Z + TD / 2) - table.WHEEL_Z) / (table.WHEEL_R + TD / 2))
    WHEEL_W = (math.pi / 2 - PHI0) / (0.8 * 0.55)  # rad/s, so the rim moves with the tile it carries

    def rim_matrix(self, k, phi):
        S = self.P["seats"][k]
        F = S["frame"]
        rho = table.WHEEL_R + TD / 2
        c = Vector((table.WHEEL_X, -table.WHEEL_Y, table.WHEEL_Z))
        radial = Vector((0.0, math.cos(phi), math.sin(phi)))
        p = c + radial * rho
        X = Vector((1, 0, 0)); Zt = radial; Yt = Zt.cross(X)
        Rm = Matrix((X, Yt, Zt)).transposed().to_4x4()
        return F @ Matrix.Translation(p) @ Rm @ Matrix.Rotation(math.pi / 2, 4, 'Z')

    def pick_path(self, k, u):
        """u in [0,1]: the wheel's magnets grab a tile at the disc edge and carry it over the top of the wheel (face out),
        then it slides onto the belt."""
        if u < 0.8:
            phi = lerp(self.PHI0, math.pi / 2, u / 0.8)
            return self.rim_matrix(k, phi)
        a = self.rim_matrix(k, math.pi / 2)
        p, q = self.belt_pos(k, 0.0)
        b = Matrix.Translation(p) @ q.to_matrix().to_4x4() @ Matrix.Rotation(math.pi / 2, 4, 'Z')
        v = sm((u - 0.8) / 0.2)
        la, lb = a.decompose(), b.decompose()
        return Matrix.LocRotScale(la[0].lerp(lb[0], v), la[1].slerp(lb[1], v), None)

    def belt_matrix(self, k, v):
        """On the belt; the first stretch is the scissor guide that twists the tile back-up."""
        p, q = self.belt_pos(k, v)
        tw = sm(v / 0.28)
        return Matrix.Translation(p + q @ Vector((0, 0, 0.008 * math.sin(math.pi * tw)))) @ q.to_matrix().to_4x4() @ Matrix.Rotation(math.pi / 2, 4, 'Z') @ Matrix.Rotation(math.pi * tw, 4, 'Y')

    PICK, BELT = 0.55, 1.6
    V_EYE = 0.82

    def belt_time(self, t, k, name):
        """Effective belt time: seat 0's belt stops once its side is full (count shot)."""
        tr = self.B["t34"] + 0.12
        if k == 0 and name == "count" and t > tr:
            return tr + 0.25 * (1 - math.exp(-(t - tr) / 0.25)) * 0.4
        return t

    def arrivals(self, k, name):
        """Times each tile reaches the top of seat k's belt (head entry)."""
        B = self.B
        if k == 0 and name == "count":
            c0, c1 = B["counting"] - 0.02, B["t34"]
            dt = (c1 - c0) / 7.0
            cross = [c0 + (m + 1) * dt for m in range(7)] + [c1 + dt * (m + 1) for m in range(4)]
            return [c + (1 - self.V_EYE) * self.BELT for c in cross]
        start = B["pick"] - 0.35 + 0.11 * k + self.PICK + self.BELT
        return [start + j * 0.42 for j in range(60)]

    def conveyor(self, t, name, used):
        """Single file: each wheel picks a tile off the disc rim, it rides up the belt to the head (back up)."""
        B = self.B
        ui = 110
        for k in range(4):
            arr = self.arrivals(k, name)
            te = self.belt_time(t, k, name)
            for a in arr:
                s_ = te - (a - self.PICK - self.BELT)
                if s_ < 0 or s_ > self.PICK + self.BELT:
                    continue
                if name == "ride" and k == 0 and abs(a - self.hero_arrival()) < 0.3:
                    continue  # the hero rides this slot
                if ui >= 150:
                    break
                o = self.blue[ui]; ui += 1
                if s_ < self.PICK:
                    M = self.pick_path(k, s_ / self.PICK)
                else:
                    v = (s_ - self.PICK) / self.BELT
                    M = self.belt_matrix(k, v)
                self.show(o, True); used.add(ui - 1)
                self.place(o, M)
        # the hero tile rides seat 0's belt from "send"
        if name == "ride":
            s_ = t - (self.hero_arrival() - self.PICK - self.BELT)
            if s_ < self.PICK:
                M = self.pick_path(0, clamp(s_ / self.PICK))
            else:
                M = self.belt_matrix(0, clamp((s_ - self.PICK) / self.BELT))
            self.show(self.hero, True); self.place(self.hero, M)
            self.ride_tile = M.to_translation()

    def hero_arrival(self):
        """The hero tile reaches the top of seat 0's belt on a slot of the regular stream, mid-way through the ride shot."""
        B = self.B
        arr = self.arrivals(0, "ride")
        target = B["send"] - 0.35 + self.PICK + self.BELT
        return min(arr, key=lambda a: abs(a - target))

    def count_value(self, t):
        B = self.B
        c0, c1 = B["counting"] - 0.02, B["t34"]
        dt = (c1 - c0) / 7.0
        return 27 + sum(1 for m in range(7) if t >= c0 + (m + 1) * dt)

    def count_blink(self, t):
        B = self.B
        c0, c1 = B["counting"] - 0.02, B["t34"]
        dt = (c1 - c0) / 7.0
        return max([env(t, c0 + (m + 1) * dt - 0.02, 0.03, 0.12, 0.08) for m in range(7)] + [0.0])

    def stack_count(self, t):
        B = self.B
        if t < B["stacked"]:
            return 0, 0.0
        # first two cycles in real time, then accelerate to 17 by "long"
        c1 = B["pairs"] + 0.35
        if t < c1:
            u = seg(t, B["stacked"] - 0.1, c1) * 2
            return int(u), u - int(u)
        u = 2 + 15 * sm(seg(t, c1, B["long"] + 0.25))
        return min(17, int(u)), (u - int(u)) if u < 17 else 0.0

    def stacking(self, t, name, used):
        """Head builds 2-high stacks and pushes them into the groove (train)."""
        B = self.B
        P = self.P
        pitch = TW + 0.0006
        x_entry = 8 * pitch
        idx = 150
        for k in range(4):
            S = P["seats"][k]
            F = S["frame"]
            if name == "final":
                n, ph = 17 if k != 0 else 9, 0.0
                g = sm(seg(t, B["its"] + 0.2, B["END"]))
                n = int(lerp(0, 9 + 2 * k, g))
                ph = 0.0
            else:
                n, ph = self.stack_count(t)
                if k != 0:
                    n = min(17, n + 3 * k)
            # head cycle (ph 0..1): tile 1 slides onto the seat, seat drops one tile height, tile 2 slides on top,
            # seat drops again to groove level, the U pusher shoves the pair into the groove, the seat comes back up
            zb = table.WALL_Z0 + 2 * TD
            seat_top = zb
            push_x = 0.0
            if 0 < ph < 1:
                if ph < 0.12:
                    seat_top = zb
                elif ph < 0.30:
                    seat_top = zb - TD * sm((ph - 0.12) / 0.18)
                elif ph < 0.42:
                    seat_top = zb - TD
                elif ph < 0.55:
                    seat_top = zb - TD - TD * sm((ph - 0.42) / 0.13)
                elif ph < 0.86:
                    seat_top = zb - 2 * TD
                else:
                    seat_top = zb - 2 * TD + 2 * TD * sm((ph - 0.86) / 0.14)
                push_x = sm((ph - 0.58) / 0.27) if ph >= 0.58 else 0.0
                if ph >= 0.86:
                    push_x = 1.0 - sm((ph - 0.86) / 0.14) * 0  # pusher holds, the next cycle resets the train
            shift = push_x * pitch
            head_x = x_entry + pitch * 1.0
            S["seat"].matrix_world = F @ Matrix.Translation((head_x, -table.GROOVE_D, seat_top - 0.0025))
            S["pusher"].matrix_world = F @ Matrix.Translation((head_x + pitch / 2 + 0.006 - shift, -table.GROOVE_D, table.WALL_Z0 + TD + 0.001))
            # stacks in the groove
            for j in range(n):
                x = x_entry - (n - 1 - j) * pitch - shift
                for lvl in range(2):
                    if idx >= 290:
                        break
                    o = self.blue[idx]; idx += 1
                    M = F @ Matrix.Translation((x, -table.GROOVE_D, table.WALL_Z0 + TD / 2 + lvl * TD)) @ Matrix.Rotation(math.pi, 4, 'Y')
                    self.show(o, True); used.add(idx - 1)
                    self.place(o, M)
            # the pair being built on the seat
            if 0 < ph < 1 and n < 17:
                for lvl in range(2):
                    arr = ph if lvl == 0 else ph - 0.30
                    if arr < 0:
                        continue
                    if ph >= 0.58 and ph >= 0.86:
                        continue  # pushed into the groove (drawn as the newest stack)
                    if idx >= 290:
                        break
                    a_k = sm(clamp(arr / 0.12))
                    slide_in = 0.045 * (1 - a_k)
                    lift_in = 0.010 * (1 - a_k)
                    o = self.blue[idx]; idx += 1
                    base = seat_top if ph < 0.58 else table.WALL_Z0
                    zz = base + TD / 2 + lvl * TD
                    xx = head_x - shift
                    M = F @ Matrix.Translation((xx + slide_in, -table.GROOVE_D, zz + lift_in)) @ Matrix.Rotation(math.pi, 4, 'Y')
                    self.show(o, True); used.add(idx - 1)
                    self.place(o, M)
            self.last_stack_n = n

    def strip_pose(self, k, h, slide=0.0):
        """h: 0 = strip flush with felt; -1 = strip down at groove level."""
        S = self.P["seats"][k]
        F = S["frame"]
        z = TOP + h * (TOP - table.WALL_Z0)
        S["strip"].matrix_world = F @ Matrix.Translation((0, -table.SLOT_D, z))
        S["rods"].matrix_world = F @ Matrix.Translation((0, -table.GROOVE_D + TH / 2 + 0.012 - slide * 0.05, table.WALL_Z0 + TD))
        S["rocker"].matrix_world = F @ Matrix.Translation((0.12, -table.GROOVE_D + 0.05, table.WALL_Z0 - 0.07)) @ Matrix.Rotation(-0.5 + 0.6 * slide, 4, 'X')
        S["crank"].matrix_world = F @ Matrix.Translation((-0.18, -table.SLOT_D, table.WALL_Z0 - 0.03)) @ Matrix.Rotation(-1.2 * (1 + h), 4, 'X')

    def walls(self, t, name, used):
        """The yellow set: parked in the grooves, shoved onto the strip, lifted flush with the felt."""
        B = self.B
        pitch = TW + 0.0006
        idx = 0
        for k in range(4):
            F = self.P["seats"][k]["frame"]
            if name == "rise":
                tw0 = B["wall"] - 0.2 + 0.05 * k
                down = sm(seg(t, tw0, tw0 + 0.22))           # strip drops to groove level
                slide = eio(seg(t, tw0 + 0.18, tw0 + 0.5))   # row shoved outward onto the strip
                up = eio(seg(t, tw0 + 0.5, B["next"] + 0.1))   # crank lifts it flush
            else:
                down, slide, up = 1.0, 1.0, 1.0
            h = -down * (1 - up)
            if up > 0:
                h = -(1 - up)
            self.strip_pose(k, h if slide >= 1.0 or down < 1 else -1.0, slide)
            y = lerp(-table.GROOVE_D, -table.SLOT_D, slide)
            z0 = table.WALL_Z0 + (TOP - table.WALL_Z0) * up
            for j in range(17):
                x = (j - 8) * pitch
                for lvl in range(2):
                    o = self.yellow[idx]; idx += 1
                    # in the final shot, players have started breaking seat 0's wall
                    dz = 0.0
                    if False and name == "final" and k == 0 and 3 <= j <= 4:
                        kk = sm(seg(t, B["while_"] - 0.1 + 0.15 * (j - 3), B["while_"] + 0.5 + 0.15 * (j - 3)))
                        if kk > 0.98:
                            self.show(o, False); continue
                        M = F @ Matrix.Translation((x, y - 0.12 * kk, z0 + TD / 2 + lvl * TD + 0.05 * math.sin(kk * math.pi))) @ Matrix.Rotation(math.pi, 4, 'Y')
                    else:
                        M = F @ Matrix.Translation((x, y, z0 + TD / 2 + lvl * TD)) @ Matrix.Rotation(math.pi, 4, 'Y')
                    self.show(o, True); used.add(idx - 1)
                    self.place(o, M)

    def hands_update(self, t, name, hs):
        B = self.B
        for k, side, h in self.hands:
            vis = False
            F = table.seat_frame(k)
            if name in ("push", "rise") and k in hs:
                yf, kk = hs[k]
                vis = True
                back = 0.0
                if name == "rise":
                    vis = k != 0 and t < B["so"] + 1.4
                    back = 0.45 * eio(seg(t, B["so"] + 0.1, B["so"] + 1.3))
                lift = 0.0
                if name == "rise":
                    lift = 0.03 * sm(seg(t, B["so"] + 0.05, B["so"] + 0.4))
                x = side * 0.105
                yaw = -side * 0.12
                M = F @ Matrix.Translation((x, yf - 0.012 - back, TOP + 0.002 + lift)) @ Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Rotation(0.05, 4, 'X')
                h.matrix_world = M @ Matrix.Scale(1.0, 4)
                if side < 0:
                    h.matrix_world = M @ Matrix.Scale(-1, 4, (1, 0, 0))
            if False and name == "final" and k == 0 and side > 0:
                kk = sm(seg(t, B["while_"] - 0.4, B["while_"] + 0.2))
                back = sm(seg(t, B["while_"] + 0.35, B["playing"] + 0.3))
                vis = True
                M = F @ Matrix.Translation((0.0, lerp(-0.62, -0.30, kk) - 0.12 * back, TOP + 0.04 + 0.02 * kk)) @ Matrix.Rotation(0.1, 4, 'Z')
                h.matrix_world = M
            h.hide_render = not vis
            for c in h.children:
                c.hide_render = not vis

    def highlights(self, t, name):
        B = self.B
        # disc magnets glow on "magnets"
        g = env(t, B["magnets"] - 0.05, 0.08, 0.55, 0.15)
        self.setp("mag", g)
        # hero magnet: X-ray reveal on "every tile has a magnet hidden inside"
        if name == "xray":
            k = sm(seg(t, B["every"] - 0.1, B["tile"] if "tile" in B else B["every"] + 0.4))
            self.setp("hero_a", 1.0 - 0.8 * k)
            self.hero_mag.hide_render = False
            gm = env(t, B["magnet"] - 0.05, 0.08, 0.9, 0.25)
            self.setp("hero_mag", 0.6 + 5.0 * gm)
        # four wheels, staggered on "four magnetic wheels"
        if name == "wheels":
            for k, (gl, m) in enumerate(self.wheel_glow):
                e = env(t, B["four"] - 0.04 + 0.11 * k, 0.07, 0.75 - 0.11 * k, 0.15)
                gl.hide_render = e <= 0.001
                self.setp(f"wg{k}", e)
        if name == "ride":
            e = env(t, B["belt"] - 0.06, 0.07, 0.45, 0.15)
            for k, m in enumerate(self.belt_mats):
                ek = e if k == 0 else env(t, B["each"] - 0.05 + 0.08 * k, 0.07, 0.4, 0.15)
                self.setp(f"belt{k}", ek)
        # counter + photo eye on seat 0
        if name == "count":
            S = self.P["seats"][0]
            S["beam"].hide_render = False
            S["cnt_txt"].hide_render = False
            n = self.count_value(t)
            S["cnt_txt"].data.body = f"{n:02d}"
            # LED blinks on each count
            blink = self.count_blink(t)
            if t >= B["t34"]:
                blink = 1.0
            self.setp("led0", blink)
            self.setp("cnty0", 0.0 if t < B["t34"] else 1.0)
            self.setp("cnt0", 5.0 + 6.0 * env(t, B["t34"] - 0.03, 0.06, 0.6, 0.2))
        if name in ("rise", "final"):
            e = env(t, B["next"] - 0.1, 0.08, 0.5, 0.2) * 0.6 + env(t, B["other"] - 0.08, 0.08, 0.7, 0.25)
            self.setp("yback", e)

    # ---------------------------------------------------------------- camera
    def camera_for(self, t, name, s0, s1):
        """Returns (pos, look, lens, roll, focus, fstop). Coordinates in meters, table centered at origin, seat 0 at -Y."""
        B = self.B
        Z = table.DISC_Z
        if name in ("push", "dive"):
            P, L = self.open_path()
            pos, look = self.hermite(t, P), self.hermite(t, L)
            k = sm(seg(t, B["before"], B["disc"] + 0.45))
            roll = math.radians(lerp(6, 3, sm(seg(t, 0, B["center"]))) * (1 - k))
            return pos, look, lerp(28, 22, k), roll, Vector((0.0, -0.12, TOP)) if t < B["before"] else look, 11.0
        hero_r, hero_a = self.hero_slot["r"], self.hero_slot["a"]
        ang = self.disc_angle(t) + hero_a
        rad = Vector((math.cos(ang), math.sin(ang), 0)); tan = Vector((-math.sin(ang), math.cos(ang), 0))
        hero_p = self.disc_world(hero_r, hero_a, t, TD / 2).to_translation()
        if name == "flip":
            # low, riding with the disc just outside the hero tile, looking inward across the flipping tiles
            k = sm(seg(t, s0, s1))
            pos = hero_p + rad * lerp(0.07, 0.06, k) + tan * 0.025 + Vector((0, 0, lerp(0.115, 0.10, k)))
            look = hero_p - rad * 0.035 + Vector((0, 0, 0.004))
            return pos, look, lerp(30, 34, k), math.radians(3), hero_p, 6.3
        if name == "xray":
            k = sm(seg(t, s0, s1))
            pos = hero_p + rad * lerp(0.06, 0.045, k) + tan * lerp(0.03, 0.01, k) + Vector((0, 0, lerp(0.05, 0.04, k)))
            return pos, hero_p, lerp(40, 50, k), math.radians(-5), hero_p, 7.0
        wl = self.P["seats"][0]["frame"] @ Vector((table.WHEEL_X, -table.WHEEL_Y, table.WHEEL_Z))
        if name == "wheels":
            # crane up on "Then" to a high diorama of the whole mechanism, then push to the seat-0 wheel
            up = 1.0
            push = eio(seg(t, B["wheels"] - 0.05, B["pick"] + 0.85))
            p_a = hero_p + rad * 0.045 + Vector((0, 0, 0.04)); l_a = hero_p
            p_b = Vector((0.06, -0.36, 1.16)); l_b = Vector((0.0, -0.02, Z))
            p_c = wl + Vector((-0.10, 0.06, 0.0)); l_c = wl + Vector((0.0, -0.01, -0.02))
            pos = p_a.lerp(p_b, up).lerp(p_c, push); look = l_a.lerp(l_b, up).lerp(l_c, push)
            return pos, look, lerp(30, 40, push), 0.0, None, 8.0
        if name == "ride":
            tile = getattr(self, "ride_tile", wl)
            out = 0.0
            pos = Vector((0.15, -0.085, 0.74)) + Vector((0.035, 0.0, 0.0)) * sm(seg(t, s0, s1))
            look = tile + Vector((0, 0, 0.004))
            p_w = Vector((0.42, -0.92, 1.30)); l_w = Vector((0.0, 0.0, Z + 0.08))
            pos = pos.lerp(p_w, out); look = look.lerp(l_w, out)
            return pos, look, 38, math.radians(-4), None, 8.0
        S0 = self.P["seats"][0]
        eye = S0["eye_pos"]
        if name == "count":
            arrive = 1.0
            k = sm(seg(t, s0, s1))
            p_w = Vector((0.42, -0.92, 1.30)); l_w = Vector((0.0, 0.0, Z + 0.08))
            panel = Vector((0.287, -0.2135, 0.710))
            pos = panel + Vector((-0.03 - 0.008 * k, 0.12 - 0.01 * k, 0.03))
            look = panel + Vector((-0.035, 0.0, -0.004))
            return pos, look, 35, 0.0, look, 9.0
        hp = S0["frame"] @ table.HEAD_POS
        if name == "stack":
            # head macro (pairs), truck along the groove as the train grows to 17, then out to the cabinet side
            k_in = 1.0
            truck = eio(seg(t, B["pairs"] + 0.2, B["long"] + 0.4))
            out = eio(seg(t, B["long"] + 0.3, B["under"] + 0.3))
            gy = -table.GROOVE_D
            p_a = Vector((0.257, -0.0935, 0.74)); l_a = Vector((0.252, -0.2135, 0.706))
            p_b = Vector((hp.x - 0.10, gy + 0.12, TOP + 0.03)); l_b = Vector((hp.x - 0.05, gy, table.WALL_Z0 + 0.022))
            p_c = Vector((-0.03, gy + 0.18, TOP + 0.045)); l_c = Vector((-0.03, gy, table.WALL_Z0 + 0.022))
            p_d = Vector((0.22, -0.44, TOP + 0.10)); l_d = Vector((-0.05, -table.GROOVE_D, table.WALL_Z0 + 0.02))
            pos = p_a.lerp(p_b, k_in).lerp(p_c, truck).lerp(p_d, out)
            look = l_a.lerp(l_b, k_in).lerp(l_c, truck).lerp(l_d, out)
            return pos, look, lerp(lerp(36, 32, truck), 30, out), 0.0, look, lerp(11.0, 8.0, out)
        if name == "rise":
            # felt level behind seat 0's rail, looking across the slot to the center
            k_in = 1.0
            push = sm(seg(t, B["wall"], B["isnt"]))
            xr = eio(seg(t, B["isnt"] - 0.15, B["pushed2"] + 0.25))
            p_a = Vector((0.22, -0.44, TOP + 0.10)); l_a = Vector((-0.05, -table.GROOVE_D, table.WALL_Z0 + 0.02))
            p_b = Vector((0.16, -0.70, TOP + 0.24)).lerp(Vector((0.13, -0.62, TOP + 0.21)), push)
            l_b = Vector((-0.02, -0.20, TOP + 0.0))
            p_c = Vector((0.12, -0.70, TOP + 0.42)); l_c = Vector((0.0, -0.08, Z + 0.06))
            pos = p_a.lerp(p_b, k_in).lerp(p_c, xr); look = l_a.lerp(l_b, k_in).lerp(l_c, xr)
            foc = Vector((0.0, -table.SLOT_D, TOP + 0.02)).lerp(l_c, xr)
            return pos, look, lerp(24, 28, xr), math.radians(2 * (1 - xr)), foc, 11.0
        # final: pull back and up to a high 3/4 diorama of the whole X-rayed table, then a slow drift
        k = eio(seg(t, s0, B["set"] + 0.35))
        p_a = Vector((0.12, -0.70, TOP + 0.42)); l_a = Vector((0.0, -0.08, Z + 0.06))
        p_b = Vector((0.50, -0.88, 1.32)); l_b = Vector((0.0, 0.0, 0.67))
        pos = p_a.lerp(p_b, k) + Vector((0.012, 0.004, 0.0)) * max(0.0, t - B["set"])
        look = l_a.lerp(l_b, k)
        return pos, look, lerp(28, 32, k), 0.0, look, 8.0
