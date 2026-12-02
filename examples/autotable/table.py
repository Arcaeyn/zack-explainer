"""Automatic mahjong table (Chinese 4-mouth layout, REXX-like proportions), built procedurally.

World frame: table centered at origin, floor at z=0, felt top at z=TOP. Seat k sits at angle k*90deg:
seat 0 = -Y side (camera "home" side), 1 = +X, 2 = +Y, 3 = -X. For each seat, "out" points from center to that player.
"""
import bpy, bmesh, math
from mathutils import Vector, Matrix
import lib

TOP = 0.760          # felt height
SIZE = 0.940         # cabinet outer
RAIL = 0.050         # wood rail width
RAIL_H = 0.014       # rail above felt
BODY = 0.210         # cabinet depth
FELT_IN = SIZE - 2 * RAIL
HOLE = 0.186         # center opening (square)
BOX = 0.180          # center control box, about 6 tile widths (sits in the hole)
BOX_H = 0.034
BOX_RISE = 0.078
SLOT_D = 0.300       # distance from center to wall-slot centerline
SLOT_L = 0.470
SLOT_W = None        # set from tile size
DISC_R = 0.240
DISC_Z = 0.570
DISC_TILT = math.radians(3)
GROOVE_D = SLOT_D - 0.050   # storage groove centerline, just inward of the slot
WALL_Z0 = TOP - 0.016 - 2 * 0.0190  # floor of the groove (a parked 2-high wall sits just under the felt)
WHEEL_R = 0.042
WHEEL_X, WHEEL_Y, WHEEL_Z = 0.130, DISC_R - 0.034, DISC_Z + 0.040
BELT_P0 = Vector((0.130, -(DISC_R - 0.034), DISC_Z + 0.078))
HEAD_POS = Vector((SLOT_L / 2 + 0.040, -GROOVE_D, TOP - 0.040))
BELT_P1 = Vector((SLOT_L / 2 + 0.040, -GROOVE_D - 0.002, TOP - 0.068))


def seat_frame(k):
    """Matrix for seat k: local +Y = out (toward player), +X = player's right->left along the wall, origin at center."""
    a = k * math.pi / 2
    return Matrix.Rotation(a, 4, 'Z')


def _link(o, col):
    col.objects.link(o)
    return o


def box_obj(name, sx, sy, sz, loc, mat, col, bevel=0.002, segs=3):
    me = lib.rounded_box(name, sx, sy, sz, bevel, segs)
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    o.location = loc
    return _link(o, col)


def cyl_obj(name, r, h, loc, mat, col, verts=64, rot=(0, 0, 0), bevel=0.0):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r, depth=h)
    if bevel:
        bmesh.ops.bevel(bm, geom=[e for e in bm.edges if len(e.link_faces) == 2 and abs(e.calc_face_angle()) > 0.6], offset=bevel, segments=2, affect='EDGES')
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    o.location = loc; o.rotation_euler = rot
    return _link(o, col)


def frame_with_holes(name, outer_x, outer_y, z0, z1, holes, mat, col):
    """Slab [outer] minus rectangular holes [(cx, cy, sx, sy)], built with a boolean-free bmesh grid trick: use boolean modifier applied."""
    me = lib.rounded_box(name, outer_x, outer_y, z1 - z0, 0.0015, 2)
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    o.location = (0, 0, (z0 + z1) / 2)
    _link(o, col)
    cutters = []
    for i, (cx, cy, sx, sy) in enumerate(holes):
        cm = lib.rounded_box(f"{name}_cut{i}", sx, sy, (z1 - z0) * 3, 0.001, 1)
        c = bpy.data.objects.new(f"{name}_cut{i}", cm)
        c.location = (cx, cy, (z0 + z1) / 2)
        _link(c, col)
        mod = o.modifiers.new(f"cut{i}", 'BOOLEAN')
        mod.object = c; mod.operation = 'DIFFERENCE'; mod.solver = 'EXACT'
        cutters.append(c)
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        with bpy.context.temp_override(object=o, active_object=o):
            bpy.ops.object.modifier_apply(modifier=m.name)
    for c in cutters:
        bpy.data.objects.remove(c, do_unlink=True)
    return o


def felt_material():
    m = lib.mat("felt", "#0B4D33", rough=0.95)
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Sheen Weight"].default_value = 0.25
    b.inputs["Sheen Tint"].default_value = (0.3, 0.6, 0.45, 1)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 1400; noise.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.12; bump.inputs["Distance"].default_value = 0.0002
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    # very subtle large-scale tone variation
    n2 = nt.nodes.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 6
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
    mix.inputs["Factor"].default_value = 0.25
    mix.inputs[6].default_value = lib.hexcol("#0B4D33")
    nt.links.new(n2.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    return m


def wood_material(name="wood", base="#3B1F12"):
    m = lib.mat(name, base, rough=0.32, coat=0.6, coat_rough=0.12)
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (60, 3, 3)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    wave = nt.nodes.new("ShaderNodeTexWave"); wave.wave_type = 'BANDS'; wave.inputs["Scale"].default_value = 0.6
    wave.inputs["Distortion"].default_value = 6; wave.inputs["Detail"].default_value = 4
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = lib.hexcol("#2A140B"); ramp.color_ramp.elements[1].color = lib.hexcol(base)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return m


def _plane(name, size, loc, rot, mat, col, size_y=None):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name
    o.scale = (size, size_y or size, 1)
    o.data.materials.append(mat)
    for c in o.users_collection:
        c.objects.unlink(o)
    col.objects.link(o)
    return o


def rug_material():
    m = lib.mat("rug", "#5A1418", rough=0.95)
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    w = nt.nodes.new("ShaderNodeTexWave"); w.inputs["Scale"].default_value = 1.2; w.inputs["Distortion"].default_value = 6.0
    w.wave_profile = 'TRI'
    nt.links.new(tc.outputs["Object"], w.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = lib.hexcol("#3A0E12"); ramp.color_ramp.elements[1].color = lib.hexcol("#5E1A1C")
    ramp.color_ramp.elements.new(0.5).color = lib.hexcol("#6E3A1E")
    nt.links.new(w.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Sheen Weight"].default_value = 0.4
    return m


def simple_table(name, loc, col, felt_m, wood_m, body_m):
    x, y = loc
    box_obj(name + "_body", 0.9, 0.9, 0.20, (x, y, 0.64), body_m, col, bevel=0.01)
    box_obj(name + "_felt", 0.82, 0.82, 0.01, (x, y, 0.745), felt_m, col, bevel=0.002)
    for k in range(4):
        r = box_obj(f"{name}_rail{k}", 0.92, 0.05, 0.04, (0, 0, 0), wood_m, col, bevel=0.008)
        r.matrix_world = Matrix.Translation((x, y, 0)) @ seat_frame(k) @ Matrix.Translation((0, -0.435, 0.755))
    for i, (dx, dy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
        box_obj(f"{name}_leg{i}", 0.06, 0.06, 0.54, (x + dx * 0.36, y + dy * 0.36, 0.27), body_m, col, bevel=0.005)


def chair(name, loc, yaw, col, wood_m, cushion_m):
    M = Matrix.Translation(loc) @ Matrix.Rotation(yaw, 4, 'Z')
    seat = box_obj(name + "_seat", 0.46, 0.44, 0.06, (0, 0, 0), cushion_m, col, bevel=0.02, segs=4)
    seat.matrix_world = M @ Matrix.Translation((0, 0, 0.46))
    back = box_obj(name + "_back", 0.46, 0.05, 0.42, (0, 0, 0), wood_m, col, bevel=0.015, segs=4)
    back.matrix_world = M @ Matrix.Translation((0, -0.21, 0.70)) @ Matrix.Rotation(-0.12, 4, 'X')
    for i, (dx, dy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
        l = box_obj(f"{name}_leg{i}", 0.04, 0.04, 0.44, (0, 0, 0), wood_m, col, bevel=0.004)
        l.matrix_world = M @ Matrix.Translation((dx * 0.19, dy * 0.18, 0.22))


def build_room(col):
    """A mahjong parlor: plank floor + rug, wainscot walls, shelves of tile boxes, neon sign, lanterns, a lattice screen,
    neighbouring tables under their own lamps, chairs around the hero table."""
    import random as _r
    R = _r.Random(4)
    floor_m = wood_material("floor", "#2E1D12")
    fb = floor_m.node_tree.nodes["Principled BSDF"]
    fb.inputs["Roughness"].default_value = 0.65; fb.inputs["Coat Weight"].default_value = 0.1
    _plane("floor", 12, (0, 0, 0), (0, 0, 0), floor_m, col)
    _plane("rug", 2.6, (0, 0, 0.003), (0, 0, 0), rug_material(), col)
    wall_m = lib.mat("wall", "#173238", rough=0.85)
    wains_m = wood_material("wainscot", "#2A160C")
    for i, (loc, rot) in enumerate((((0, 3.2, 1.6), (math.pi / 2, 0, 0)), ((3.2, 0, 1.6), (math.pi / 2, 0, math.pi / 2)),
                                     ((-3.2, 0, 1.6), (math.pi / 2, 0, -math.pi / 2)), ((0, -3.2, 1.6), (math.pi / 2, 0, math.pi)))):
        _plane(f"wall{i}", 6.4, loc, rot, wall_m, col)
        F = Matrix.Rotation(i * 0, 4, 'Z')
    # wainscot boxes + a top rail on each wall
    for k, (cx, cy, ax) in enumerate(((0, 3.17, 'x'), (3.17, 0, 'y'), (-3.17, 0, 'y'), (0, -3.17, 'x'))):
        sx, sy = (6.4, 0.06) if ax == 'x' else (0.06, 6.4)
        box_obj(f"wains{k}", sx, sy, 1.0, (cx, cy, 0.5), wains_m, col, bevel=0.004)
        box_obj(f"wainrail{k}", sx, sy + 0.03 if ax == 'x' else sy + 0.03, 0.05, (cx, cy, 1.02), wains_m, col, bevel=0.006)
        n = 14
        for j in range(n):
            u = -3.0 + 6.0 * (j + 0.5) / n
            px, py = (u, cy - 0.035 * (1 if cy > 0 else -1)) if ax == 'x' else (cx - 0.035 * (1 if cx > 0 else -1), u)
            psx, psy = (6.0 / n - 0.06, 0.01) if ax == 'x' else (0.01, 6.0 / n - 0.06)
            box_obj(f"panel{k}_{j}", psx, psy, 0.72, (px, py, 0.52), wains_m, col, bevel=0.003)
    # shelves of tile boxes on the back wall (+Y)
    shelf_m = wood_material("shelf", "#3B2212")
    box_cols = ["#B3262E", "#D9A322", "#1F6B48", "#24508F", "#E8E0CC", "#7E1F3F"]
    for row in range(3):
        z = 1.35 + row * 0.38
        box_obj(f"shelf{row}", 2.6, 0.30, 0.03, (-1.3, 3.04, z), shelf_m, col, bevel=0.004)
        x = -2.5
        while x < -0.1:
            w = R.uniform(0.20, 0.34); h = R.uniform(0.07, 0.13)
            m = lib.mat("tbox_" + box_cols[int(R.random() * len(box_cols))], box_cols[int(R.random() * len(box_cols))], rough=0.35, coat=0.6)
            for st in range(R.choice((1, 1, 2, 3))):
                box_obj(f"tbox{row}_{x:.2f}_{st}", w, 0.22, h, (x + w / 2, 3.02, z + 0.015 + h / 2 + st * h), m, col, bevel=0.004)
            x += w + R.uniform(0.02, 0.08)
    # neon sign on the back wall
    cu = bpy.data.curves.new("neon", 'FONT'); cu.body = "麻雀"; cu.size = 0.42; cu.align_x = 'CENTER'; cu.extrude = 0.008
    try:
        cu.font = bpy.data.fonts.load("/System/Library/Fonts/Hiragino Sans GB.ttc", check_existing=True)
    except Exception:
        try:
            cu.font = bpy.data.fonts.load("/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc", check_existing=True)
        except Exception:
            pass
    neon = bpy.data.objects.new("neon", cu); col.objects.link(neon)
    neon.data.materials.append(lib.mat("neon_m", "#FF4F8B", emit="#FF3D7F", emit_strength=14))
    neon.location = (1.3, 3.12, 1.85); neon.rotation_euler = (math.pi / 2, 0, math.pi)
    box_obj("neon_back", 1.15, 0.02, 0.62, (1.3, 3.15, 1.98), lib.mat("neon_board", "#0E0E12", rough=0.6), col, bevel=0.01)
    # paper lanterns
    lant_m = lib.mat("lantern", "#E0402A", rough=0.7, emit="#FF6A3A", emit_strength=5)
    cap_m = lib.mat("lantern_cap", "#1A1208", rough=0.5)
    for i, p in enumerate(((-1.7, 2.3, 2.15), (1.6, 2.5, 2.25), (2.5, -0.8, 2.1), (-2.6, -1.2, 2.2), (-0.4, 2.9, 2.35), (2.6, 1.6, 2.0), (-2.2, 0.9, 2.3))):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, segments=24, ring_count=12, location=p)
        L = bpy.context.object; L.name = f"lantern{i}"; L.scale = (1, 1, 1.25); L.data.materials.append(lant_m)
        for c in L.users_collection: c.objects.unlink(L)
        col.objects.link(L)
        for p_ in L.data.polygons: p_.use_smooth = True
        cyl_obj(f"lcap{i}a", 0.07, 0.03, (p[0], p[1], p[2] + 0.2), cap_m, col, verts=16)
        cyl_obj(f"lcap{i}b", 0.07, 0.03, (p[0], p[1], p[2] - 0.2), cap_m, col, verts=16)
        cyl_obj(f"lcord{i}", 0.004, 1.0, (p[0], p[1], p[2] + 0.7), cap_m, col, verts=6)
    # lattice screen with a warm backlight on the -X wall
    glow = lib.mat("screen_glow", "#FFD9A0", emit="#FFC27A", emit_strength=3.5)
    box_obj("screen_light", 0.02, 1.6, 1.1, (-3.12, 1.4, 1.67), glow, col, bevel=0.001)
    lat_m = wood_material("lattice", "#1E120A")
    for j in range(9):
        box_obj(f"lat_v{j}", 0.03, 0.025, 1.16, (-3.085, 0.6 + j * 0.2, 1.67), lat_m, col, bevel=0.002)
    for j in range(8):
        box_obj(f"lat_h{j}", 0.03, 1.65, 0.025, (-3.085, 1.4, 1.12 + j * 0.157), lat_m, col, bevel=0.002)
    # neighbouring tables, each under its own warm lamp
    nfelt = lib.mat("nfelt", "#0B4A31", rough=0.95)
    nwood = wood_material("nrail", "#3A1D10")
    nbody = lib.mat("nbody", "#121212", rough=0.4)
    shade_m = lib.mat("nshade", "#2B2018", rough=0.5, metal=0.3)
    bulb = lib.mat("nbulb", "#FFF0D8", emit="#FFD9A0", emit_strength=30)
    for i, (x, y) in enumerate(((-2.0, 1.9), (2.1, 1.8), (-2.1, -1.9))):
        simple_table(f"ntable{i}", (x, y), col, nfelt, nwood, nbody)
        bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.26, radius2=0.07, depth=0.16, end_fill_type='NOTHING', location=(x, y, 1.75))
        sh = bpy.context.object; sh.name = f"nshade{i}"; sh.data.materials.append(shade_m)
        for c in sh.users_collection: c.objects.unlink(sh)
        col.objects.link(sh)
        cyl_obj(f"nbulb{i}", 0.03, 0.04, (x, y, 1.69), bulb, col, verts=16)
        lib.area(f"nlamp{i}", (x, y, 1.65), (x, y, 0.75), 0.4, 40, "#FFD7A8", shape='DISK')
        # a few tiles left on the neighbouring felt
        for j in range(6):
            box_obj(f"ntile{i}_{j}", 0.025, 0.034, 0.019, (x + R.uniform(-0.25, 0.25), y + R.uniform(-0.25, 0.25), 0.76), lib.mat("ntile", "#EFE7D4", rough=0.35), col, bevel=0.002)
        for k in range(4):
            a = k * math.pi / 2
            chair(f"nchair{i}{k}", (x + math.sin(a) * 0.80, y - math.cos(a) * 0.80, 0), a, col, nwood, lib.mat("cushion", "#5E1A1E", rough=0.85))
    # chairs around the hero table, pulled back
    for k in range(4):
        a = k * math.pi / 2
        chair(f"chair{k}", (math.sin(a) * 0.88, -math.cos(a) * 0.88, 0), a, col, wood_material("chairwood", "#3A1D10"), lib.mat("cushion", "#5E1A1E", rough=0.85))


def build_table(col, tiles_cfg):
    """Returns dict of animatable parts."""
    TW, TH, TD = lib.TW, lib.TH, lib.TD
    slot_w = TH + 0.006
    P = {}
    felt_m = felt_material()
    wood_m = wood_material("rail", "#4A2516")
    body_m = lib.mat("body", "#141414", rough=0.35, coat=0.5)
    alu_m = lib.mat("alu", "#B9BEC4", rough=0.28, metal=1.0)
    steel_m = lib.mat("steel", "#8A9099", rough=0.22, metal=1.0)
    chrome_m = lib.mat("chrome", "#E8ECF0", rough=0.06, metal=1.0)
    plast_w = lib.mat("plast_white", "#AEB3B8", rough=0.5)
    plast_g = lib.mat("plast_grey", "#555B62", rough=0.5)
    rubber = lib.mat("rubber", "#111214", rough=0.75)
    magnet_m = lib.mat("magnet", "#C6CCD3", rough=0.18, metal=1.0)

    # ---- felt top: slab with the center hole and 4 wall slots
    holes = [(0, 0, HOLE, HOLE)]
    for k in range(4):
        c = seat_frame(k) @ Vector((0, -SLOT_D, 0))
        sx, sy = (SLOT_L, slot_w) if k % 2 == 0 else (slot_w, SLOT_L)
        holes.append((c.x, c.y, sx, sy))
    P["felt"] = frame_with_holes("felt", FELT_IN + 0.002, FELT_IN + 0.002, TOP - 0.012, TOP, holes, felt_m, col)
    for p in P["felt"].data.polygons:
        p.use_smooth = False
    # ---- rails (4 pieces) and cabinet
    for k in range(4):
        r = box_obj(f"rail{k}", SIZE, RAIL, 0.012 + RAIL_H + 0.03, (0, 0, 0), wood_m, col, bevel=0.008, segs=4)
        r.matrix_world = seat_frame(k) @ Matrix.Translation((0, -(SIZE / 2 - RAIL / 2), TOP + RAIL_H - (0.012 + RAIL_H + 0.03) / 2))
    P["body"] = []
    # hollow cabinet: four side panels + a bottom panel (light enters through the felt, the floor stays shaded)
    H = BODY - 0.03; zc = TOP - BODY / 2 - 0.015; W = SIZE - 0.01; T = 0.018
    for k in range(4):
        pnl = box_obj(f"cabinet_side{k}", W, T, H, (0, 0, 0), body_m, col, bevel=0.006, segs=3)
        pnl.matrix_world = seat_frame(k) @ Matrix.Translation((0, -(W / 2 - T / 2), zc))
        P["body"].append(pnl)
    P["body"].append(box_obj("cabinet_bottom", W, W, T, (0, 0, zc - H / 2 + T / 2), body_m, col, bevel=0.006, segs=3))
    # legs
    for i, (x, y) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
        box_obj(f"leg{i}", 0.07, 0.07, TOP - BODY, (x * 0.38, y * 0.38, (TOP - BODY) / 2), body_m, col, bevel=0.006)
    # corner drawers (chip drawers) as small panels on the cabinet face
    for k in range(4):
        d = box_obj(f"drawer{k}", 0.22, 0.012, 0.05, (0, 0, 0), wood_m, col, bevel=0.004)
        d.matrix_world = seat_frame(k) @ Matrix.Translation((0.25, -(SIZE / 2 - 0.002), TOP - 0.09))

    # ---- center control box on a column (rises to open the hole)
    root = bpy.data.objects.new("cbox", None); _link(root, col); P["cbox"] = root
    cb = box_obj("cbox_body", BOX, BOX, BOX_H, (0, 0, -BOX_H / 2 + 0.006), lib.mat("cbox_m", "#1C1E21", rough=0.3, coat=0.8), col, bevel=0.01, segs=4)
    cb.parent = root
    lcd = box_obj("cbox_lcd", 0.08, 0.028, 0.002, (0, -0.07, 0.0065), lib.mat("lcd", "#1A3A2A", rough=0.2, emit="#53FF9C", emit_strength=0.0), col, bevel=0.001)
    lcd.parent = root; P["lcd"] = lcd
    dome_m = lib.mat("dome", "#FFFFFF", rough=0.02)
    dome_m.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = 1.0
    dome_m.node_tree.nodes["Principled BSDF"].inputs["IOR"].default_value = 1.45
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.055, segments=48, ring_count=24, location=(0, 0.02, 0.006))
    dome = bpy.context.object; dome.name = "dome"; dome.scale = (1, 1, 0.62)
    for c in dome.users_collection: c.objects.unlink(dome)
    _link(dome, col); dome.data.materials.append(dome_m); dome.parent = root
    for p in dome.data.polygons: p.use_smooth = True
    dice_m = lib.mat("dice", "#F7F2EA", rough=0.25, coat=0.6)
    P["dice"] = []
    for i, x in enumerate((-0.016, 0.016)):
        d = box_obj(f"die{i}", 0.016, 0.016, 0.016, (x, 0.02, 0.016), dice_m, col, bevel=0.003, segs=3)
        d.parent = root; P["dice"].append(d)
    btn_m = lib.mat("btn", "#D9342B", rough=0.3, coat=0.8)
    for k in range(4):
        b = cyl_obj(f"btn{k}", 0.009, 0.006, (0, 0, 0), btn_m, col, verts=32)
        b.parent = root
        v = seat_frame(k) @ Vector((0.075, -0.085, 0.008))
        b.location = v
    col_m = chrome_m
    P["column"] = cyl_obj("column", 0.022, 0.20, (0, 0, TOP - 0.10), col_m, col)

    # ---- interior: barrel + tilted disc
    P["barrel"] = cyl_obj("barrel", DISC_R + 0.025, 0.12, (0, 0, DISC_Z + 0.02), plast_w, col, verts=96)
    # hollow the barrel
    inner = cyl_obj("barrel_in", DISC_R + 0.012, 0.2, (0, 0, DISC_Z + 0.08), plast_w, col, verts=96)
    m = P["barrel"].modifiers.new("hollow", 'BOOLEAN'); m.object = inner; m.operation = 'DIFFERENCE'
    with bpy.context.temp_override(object=P["barrel"], active_object=P["barrel"]):
        bpy.ops.object.modifier_apply(modifier="hollow")
    bpy.data.objects.remove(inner, do_unlink=True)
    disc_root = bpy.data.objects.new("disc_root", None); _link(disc_root, col)
    disc_root.location = (0, 0, DISC_Z); disc_root.rotation_euler = (DISC_TILT, 0, 0)
    P["disc_root"] = disc_root
    spin = bpy.data.objects.new("disc_spin", None); _link(spin, col); spin.parent = disc_root
    P["disc"] = spin
    d = cyl_obj("disc", DISC_R, 0.012, (0, 0, -0.006), lib.mat("disc_m", "#8E949A", rough=0.45), col, verts=128)
    d.parent = spin
    # flush magnets: rim ring + 3 radial rows
    mags = []
    for i in range(36):
        a = i / 36 * math.tau
        mags.append((math.cos(a) * (DISC_R - 0.03), math.sin(a) * (DISC_R - 0.03)))
    for row in range(3):
        a = row / 3 * math.tau + 0.4
        for j in range(5):
            r = 0.06 + j * 0.042
            mags.append((math.cos(a) * r, math.sin(a) * r))
    P["magnets"] = []
    for i, (x, y) in enumerate(mags):
        mo = cyl_obj(f"mag{i}", 0.008, 0.0016, (x, y, 0.0002), magnet_m, col, verts=24)
        mo.parent = spin; P["magnets"].append(mo)
    # spring scraper strips (curved arms) and rubber flip blocks
    for i in range(3):
        a = i / 3 * math.tau
        r = box_obj(f"flipblk{i}", 0.02, 0.015, 0.01, (math.cos(a + 1.0) * 0.20, math.sin(a + 1.0) * 0.20, 0.005), rubber, col, bevel=0.002)
        r.rotation_euler = (0, 0, a); r.parent = spin
    hub = cyl_obj("hub", 0.035, 0.03, (0, 0, 0.012), plast_g, col, verts=48)
    hub.parent = spin
    # rim gear + motor
    gear = cyl_obj("rimgear", DISC_R - 0.004, 0.008, (0, 0, -0.016), lib.mat("gear_m", "#3A3F45", rough=0.4, metal=0.6), col, verts=180)
    gear.parent = spin
    mot = cyl_obj("disc_motor", 0.028, 0.06, (DISC_R * 0.72, -DISC_R * 0.72, DISC_Z - 0.04), lib.mat("motor_m", "#2F3A48", rough=0.35, metal=0.4), col, verts=32)

    # ---- per seat: suction wheel, scissor guide, belt, head, storage groove, push rods, lift strip
    # Seat-local layout (seat frame: -Y = toward the player):
    #   strip (lift bar) under the felt slot at y = -SLOT_D
    #   storage groove just inward of it at y = -GROOVE_D, floor at z = WALL_Z0
    #   head at the +X end of the groove; belt runs from the wheel at the disc rim up to the head
    P["seats"] = []
    for k in range(4):
        S = {}
        F = seat_frame(k)
        S["frame"] = F
        wl = Vector((WHEEL_X, -WHEEL_Y, WHEEL_Z))
        wroot = bpy.data.objects.new(f"wheel{k}", None); _link(wroot, col)
        wroot.matrix_world = F @ Matrix.Translation(wl) @ Matrix.Rotation(math.pi / 2, 4, 'Y')
        S["wheel"] = wroot
        w = cyl_obj(f"wheel{k}_m", WHEEL_R, 0.030, (0, 0, 0), plast_g, col, verts=48, bevel=0.002)
        w.parent = wroot
        for j in range(8):
            a = j / 8 * math.tau
            mo = box_obj(f"wheel{k}_mag{j}", 0.010, 0.016, 0.028, (math.cos(a) * (WHEEL_R - 0.004), math.sin(a) * (WHEEL_R - 0.004), 0), magnet_m, col, bevel=0.001)
            mo.rotation_euler = (0, 0, a); mo.parent = wroot
        axle = cyl_obj(f"wheel{k}_axle", 0.006, 0.07, (0, 0, 0), steel_m, col, verts=16)
        axle.parent = wroot
        # belt: straight incline from just above the wheel to the head entrance
        p0 = F @ BELT_P0
        p1 = F @ BELT_P1
        S["belt_p0"], S["belt_p1"] = p0, p1
        L = (p1 - p0).length
        mid = (p0 + p1) / 2
        dirv = (p1 - p0).normalized()
        q = dirv.to_track_quat('Y', 'Z')
        S["belt_q"] = q
        bo = box_obj(f"belt{k}", 0.040, L + 0.03, 0.008, mid, rubber, col, bevel=0.003)
        bo.rotation_mode = 'QUATERNION'; bo.rotation_quaternion = q
        bo.location = mid - (q @ Vector((0, 0, 0.004)))
        S["belt"] = bo
        # belt teeth (cleats) to read motion; they ride along the belt (animated)
        S["cleats"] = []
        for j in range(9):
            c = box_obj(f"belt{k}_cleat{j}", 0.040, 0.003, 0.004, (0, 0, 0), lib.mat("cleat", "#2A2D31", rough=0.6), col, bevel=0.0008)
            c.rotation_mode = 'QUATERNION'; c.rotation_quaternion = q
            S["cleats"].append(c)
        for side in (-1, 1):
            g = box_obj(f"belt{k}_rail{side}", 0.004, L + 0.03, 0.014, mid, plast_w, col, bevel=0.001)
            g.rotation_mode = 'QUATERNION'; g.rotation_quaternion = q
            g.location = mid + (q @ Vector((side * 0.0235, 0, 0.004)))
        rollers = []
        for pp in (p0, p1):
            r = cyl_obj(f"belt{k}_roll", 0.008, 0.036, (0, 0, 0), steel_m, col, verts=16)
            r.rotation_mode = 'QUATERNION'; r.rotation_quaternion = q @ Matrix.Rotation(math.pi / 2, 4, 'Y').to_quaternion()
            r.location = pp - (q @ Vector((0, 0, 0.008)))
        # photo-eye counter at the top of the belt: two posts + beam + LED + small LCD
        eye = F @ (BELT_P1 + Vector((-0.03, 0, 0.0)))
        S["eye_pos"] = eye
        for side in (-1, 1):
            po = box_obj(f"eye{k}_post{side}", 0.010, 0.010, 0.05, (0, 0, 0), plast_g, col, bevel=0.002)
            po.matrix_world = Matrix.Translation(eye) @ q.to_matrix().to_4x4() @ Matrix.Translation((side * 0.027, 0, 0.022))
        beam = cyl_obj(f"eye{k}_beam", 0.0012, 0.054, (0, 0, 0), lib.mat(f"beam{k}", "#FF2A2A", emit="#FF2020", emit_strength=30), col, verts=8)
        beam.matrix_world = Matrix.Translation(eye) @ q.to_matrix().to_4x4() @ Matrix.Translation((0, 0, 0.02)) @ Matrix.Rotation(math.pi / 2, 4, 'Y')
        S["beam"] = beam
        led = cyl_obj(f"eye{k}_led", 0.004, 0.004, (0, 0, 0), lib.mat(f"led{k}", "#103018", emit="#38FF7A", emit_strength=0.0), col, verts=16)
        led.matrix_world = Matrix.Translation(eye) @ q.to_matrix().to_4x4() @ Matrix.Translation((0.027, 0, 0.05))
        S["led"] = led
        # head box (stacking head) at the +X end of the groove
        hp = F @ HEAD_POS
        head = box_obj(f"head{k}", 0.075, 0.070, 0.085, (0, 0, 0), plast_w, col, bevel=0.005)
        head.matrix_world = F @ Matrix.Translation(HEAD_POS + Vector((0.012, 0, -0.025)))
        S["head"] = head
        # counter LCD on the head face (toward the camera side of seat 0: -Y)
        lcdm = lib.mat(f"cnt{k}", "#0B1A12", rough=0.25, emit="#5BFF9A", emit_strength=0.0)
        lc = box_obj(f"cnt{k}_panel", 0.05, 0.003, 0.026, (0, 0, 0), lcdm, col, bevel=0.001)
        lc.matrix_world = F @ Matrix.Translation(HEAD_POS + Vector((0.012, 0.0365, -0.01)))
        S["cnt_panel"] = lc
        cu = bpy.data.curves.new(f"cnt{k}_txt", 'FONT')
        cu.body = "0"; cu.size = 0.018; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
        try:
            cu.font = bpy.data.fonts.load("/System/Library/Fonts/Supplemental/Courier New Bold.ttf", check_existing=True)
        except Exception:
            pass
        tx = bpy.data.objects.new(f"cnt{k}_txt", cu); _link(tx, col)
        tx.data.materials.append(lib.mat(f"cnttxt{k}", "#5BFF9A", emit="#5BFF9A", emit_strength=6))
        tx.matrix_world = F @ Matrix.Translation(HEAD_POS + Vector((0.012, 0.0385, -0.011))) @ Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'X')
        S["cnt_txt"] = tx
        # receiving seat (bobs) + U pusher (slides along -X) live in front of the head
        seat = box_obj(f"seat{k}", TW + 0.006, TH + 0.006, 0.005, (0, 0, 0), plast_g, col, bevel=0.001)
        S["seat"] = seat
        push = box_obj(f"pusher{k}", 0.010, TH + 0.012, 2 * TD + 0.006, (0, 0, 0), lib.mat("pusher_m", "#F2B705", rough=0.4), col, bevel=0.0015)
        S["pusher"] = push
        # storage groove (U channel)
        gy = -GROOVE_D
        gb = box_obj(f"groove{k}", SLOT_L + 0.02, TH + 0.010, 0.004, (0, 0, 0), alu_m, col, bevel=0.001)
        gb.matrix_world = F @ Matrix.Translation((0, gy, WALL_Z0 - 0.002))
        # push rods + rocker (shove the row outward onto the strip)
        rod_root = bpy.data.objects.new(f"rods{k}", None); _link(rod_root, col)
        S["rods"] = rod_root
        bar = box_obj(f"rods{k}_bar", SLOT_L, 0.008, 0.014, (0, 0, 0), steel_m, col, bevel=0.002)
        bar.parent = rod_root
        for j in range(3):
            r = box_obj(f"rods{k}_r{j}", 0.008, 0.07, 0.008, (-0.15 + 0.15 * j, 0.035, 0), steel_m, col, bevel=0.002)
            r.parent = rod_root
        rocker = box_obj(f"rocker{k}", 0.012, 0.012, 0.11, (0, 0, 0), steel_m, col, bevel=0.003)
        S["rocker"] = rocker
        # lift strip (aluminium bar, felt top flush with the felt at rest) + crank
        strip = bpy.data.objects.new(f"strip{k}", None); _link(strip, col)
        S["strip"] = strip
        st = box_obj(f"strip{k}_bar", SLOT_L - 0.004, slot_w - 0.003, 0.014, (0, 0, -0.0072), alu_m, col, bevel=0.001)
        st.parent = strip
        sf = box_obj(f"strip{k}_felt", SLOT_L - 0.006, slot_w - 0.005, 0.0012, (0, 0, -0.0006), felt_m, col, bevel=0.0004)
        sf.parent = strip
        crank = box_obj(f"crank{k}", 0.012, 0.06, 0.012, (0, 0, 0), lib.mat("brass", "#B8893A", rough=0.3, metal=1.0), col, bevel=0.003)
        S["crank"] = crank
        P["seats"].append(S)
    return P
