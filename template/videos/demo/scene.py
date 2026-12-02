"""Pipeline smoke test and minimal example: a ball drops into a box, the lid shuts, the ball rolls out.
Copy this folder to videos/<new id>/ and replace beats/build/update/camera_for."""
import bpy, math
from mathutils import Vector, Matrix
import lib
from anim import ShotScene, seg, sm, eio, eo, lerp, env, hermite

RED = "#D8402F"


class Scene(ShotScene):
    TIN = {"open": 0.0, "lid": 0.8, "out": 0.9}

    def beats(self):
        a = self.tl.at
        B = dict(ball=a(0, "ball"), drops=a(0, "drops"), box=a(0, "box"), lid=a(0, "lid"), snaps=a(0, "snaps"),
                 then=a(1, "then"), rolls=a(1, "rolls"), other=a(1, "other"), l1end=a(1, end=True))
        B["END"] = B["l1end"] + self.END_PAD
        self.B = B
        self.shots = [("open", 0.0, B["lid"] - 0.1), ("lid", B["lid"] - 0.1, B["then"] - 0.1), ("out", B["then"] - 0.1, B["END"] + 5)]

    def build(self):
        s = lib.reset()
        lib.setup_render("EEVEE", samples=24)
        lib.world("#20242c", 0.4)
        col = s.collection
        floor = bpy.data.objects.new("floor", lib.rounded_box("floor", 3, 3, 0.02, 0.002)); col.objects.link(floor)
        floor.location.z = -0.01; floor.data.materials.append(lib.mat("floor_m", "#3A5F7A", rough=0.6))
        wood = lib.mat("box_m", "#B98552", rough=0.45, coat=0.2)
        self.box = []
        for nm, sz, loc in (("w0", (0.30, 0.012, 0.16), (0, -0.144, 0.08)), ("w1", (0.30, 0.012, 0.16), (0, 0.144, 0.08)),
                            ("w2", (0.012, 0.30, 0.16), (-0.144, 0, 0.08)), ("w3", (0.012, 0.30, 0.10), (0.144, 0, 0.11))):
            o = bpy.data.objects.new(nm, lib.rounded_box(nm, *sz, 0.003)); col.objects.link(o); o.location = loc
            o.data.materials.append(wood)
        self.lid_pivot = bpy.data.objects.new("lid_pivot", None); col.objects.link(self.lid_pivot)
        self.lid_pivot.location = (-0.15, 0, 0.16)
        lid = bpy.data.objects.new("lid", lib.rounded_box("lid", 0.31, 0.31, 0.012, 0.003)); col.objects.link(lid)
        lid.parent = self.lid_pivot; lid.location = (0.155, 0, 0.006); lid.data.materials.append(wood)
        me = bpy.data.meshes.new("ball"); import bmesh; bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=0.04); bm.to_mesh(me); bm.free()
        for p in me.polygons: p.use_smooth = True
        self.ball = bpy.data.objects.new("ball", me); col.objects.link(self.ball)
        self.ball_m = lib.mat("ball_m", RED, rough=0.3, coat=0.5, emit="#FFE94A")
        me.materials.append(self.ball_m)
        self.wire(self.ball_m, "Emission Strength", "glow", 3.0)   # animated via setp("glow", v), never default_value
        lib.area("key", (-0.8, -0.9, 1.4), (0, 0, 0.08), 1.2, 120)
        lib.area("rim", (0.9, 0.7, 0.8), (0, 0, 0.08), 0.8, 50, "#BFD8FF")
        self.make_camera(lens=28, fstop=8.0)

    def update(self, t):
        B = self.B
        # ball: falls into the box on "drops", sits, then rolls out through the low east wall on "rolls"
        k = eo(seg(t, B["drops"] - 0.1, B["box"] + 0.1), 2)
        z = lerp(0.45, 0.04, k * k)
        x = lerp(0.0, 0.55, sm(seg(t, B["rolls"], B["other"] + 0.6)))
        z += 0.06 * sm(seg(t, B["rolls"], B["rolls"] + 0.25)) * (1 - sm(seg(t, B["rolls"] + 0.25, B["rolls"] + 0.5)))
        self.ball.location = (x, 0, z)
        self.ball.rotation_euler = (0, x / 0.04, 0)
        # lid: open, snaps shut on "snaps"
        ang = lerp(math.radians(-110), 0.0, eo(seg(t, B["snaps"] - 0.05, B["snaps"] + 0.12), 4))
        self.lid_pivot.rotation_euler = (0, ang, 0)
        self.setp("glow", env(t, B["ball"], 0.08, 0.4, 0.15) + env(t, B["other"], 0.08, 0.5, 0.2))

    def camera_for(self, t, name, s0, s1):
        B = self.B
        if name == "open":
            P = [(0.0, Vector((0.25, -0.75, 0.55))), (B["lid"], Vector((0.18, -0.55, 0.42)))]
            pos = hermite(t, P)
            return pos, Vector((0, 0, 0.12)), 30, math.radians(3), None, 8.0
        if name == "lid":
            k = sm(seg(t, s0, s1))
            return Vector((-0.35, -0.45, 0.30)).lerp(Vector((-0.32, -0.40, 0.27)), k), Vector((0, 0, 0.15)), 32, 0.0, None, 8.0
        k = sm(seg(t, s0, s1))
        pos = Vector((0.55, -0.70, 0.35)).lerp(Vector((0.70, -0.55, 0.30)), k)
        return pos, Vector((0.3, 0, 0.05)), 30, 0.0, self.ball.location.copy(), 8.0
