"""Shared Blender helpers: materials, tiles, lights, camera. Units are meters (real scale, so depth of field behaves like a real lens)."""
import bpy, bmesh, math, os
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
FACES = os.path.join(HERE, "tex", "faces")

# Chinese automatic-table tiles: about 34 x 25 x 19 mm (tall x wide x thick)
TW, TH, TD = 0.0250, 0.0340, 0.0190
BACK_FRAC = 0.48  # colored back layer share of thickness


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.unit_settings.system = 'METRIC'
    return s


def hexcol(h, a=1.0):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (*lin, a)


def mat(name, color, rough=0.4, metal=0.0, coat=0.0, coat_rough=0.1, emit=None, emit_strength=0.0, sss=0.0, alpha=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = hexcol(color) if isinstance(color, str) else color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = coat_rough
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.004, 0.003, 0.002)
        b.inputs["Subsurface Scale"].default_value = 0.01
    if emit:
        b.inputs["Emission Color"].default_value = hexcol(emit)
        b.inputs["Emission Strength"].default_value = emit_strength
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
    return m


def image_mat(name, path, rough=0.35, coat=0.6):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path, check_existing=True)
    tex.interpolation = 'Cubic'
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.08
    b.inputs["Subsurface Weight"].default_value = 0.08
    b.inputs["Subsurface Radius"].default_value = (0.004, 0.003, 0.002)
    b.inputs["Subsurface Scale"].default_value = 0.01
    return m


def rounded_box(name, sx, sy, sz, bevel, segs=4):
    """Box centered at origin with beveled edges, applied (real geometry so it can be shared)."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= sx; v.co.y *= sy; v.co.z *= sz
    bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=bevel, segments=segs, profile=0.5, affect='EDGES')
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


_tile_cache = {}


def tile_meshes(back_hex, key):
    """Returns (ivory_mesh, back_mesh, face_mesh). Tile local frame: X = width, Y = height (up the face), Z = thickness, +Z = face side."""
    if key in _tile_cache:
        return _tile_cache[key]
    fz = TD * (1 - BACK_FRAC)
    bz = TD * BACK_FRAC
    iv = rounded_box("tile_ivory", TW, TH, fz, 0.0022)
    bk = rounded_box("tile_back_" + key, TW, TH, bz, 0.0022)
    # shift so the stack is centered: ivory on +Z side, back on -Z side
    for v in iv.vertices:
        v.co.z += (TD / 2 - fz / 2)
    for v in bk.vertices:
        v.co.z -= (TD / 2 - bz / 2)
    # face decal: a plane just above the ivory front, inset from the bevel
    fm = bpy.data.meshes.new("tile_face")
    bm = bmesh.new()
    w, h = TW * 0.86, TH * 0.88
    vs = [bm.verts.new((x, y, TD / 2 + 0.00004)) for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
    f = bm.faces.new(vs)
    uv = bm.loops.layers.uv.new()
    for loop, (u, v_) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv].uv = (u, v_)
    bm.to_mesh(fm); bm.free()
    iv_m = mat("ivory", "#F4EEDC", rough=0.28, coat=0.7, coat_rough=0.06, sss=0.15)
    bk_m = mat("back_" + key, back_hex, rough=float(__import__("os").environ.get("BK_ROUGH", "0.5")), coat=float(__import__("os").environ.get("BK_COAT", "0.2")), coat_rough=0.15)
    iv.materials.append(iv_m)
    bk.materials.append(bk_m)
    _tile_cache[key] = (iv, bk, fm)
    return _tile_cache[key]


def face_material(t):
    return image_mat(f"face_{t:02d}", os.path.join(FACES, f"t{t:02d}.png"))


def make_tile(t, back_hex="#1E6FD0", key="blue", name=None, collection=None):
    """A tile = empty parent + ivory body + colored back + face decal. Animate the parent."""
    iv, bk, fm = tile_meshes(back_hex, key)
    col = collection or bpy.context.scene.collection
    root = bpy.data.objects.new(name or f"tile_{key}_{t}", None)
    root.empty_display_size = 0.01
    col.objects.link(root)
    for me, nm in ((iv, "iv"), (bk, "bk")):
        o = bpy.data.objects.new(f"{root.name}_{nm}", me)
        col.objects.link(o); o.parent = root
    fo = bpy.data.objects.new(f"{root.name}_face", fm)
    col.objects.link(fo); fo.parent = root
    if len(fm.materials) == 0:
        fm.materials.append(face_material(0))
    fo.material_slots[0].link = 'OBJECT'
    fo.material_slots[0].material = face_material(t if (t is not None and t >= 0) else 31)
    root["tile"] = t
    return root


def area(name, loc, target, size, energy, color="#FFFFFF", shape='RECTANGLE', size_y=None):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.color = hexcol(color)[:3]
    ld.shape = shape
    ld.size = size
    if size_y:
        ld.size_y = size_y
    o = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    look_at(o, target)
    return o


def look_at(o, target, roll=0.0):
    d = Vector(target) - Vector(o.location)
    q = d.to_track_quat('-Z', 'Y')
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = q @ Matrix.Rotation(roll, 4, 'Z').to_quaternion()


def camera(name="cam", lens=35, fstop=2.8, sensor=36):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = sensor
    cd.sensor_fit = 'HORIZONTAL'
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = fstop
    o = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera = o
    return o


def setup_render(engine="EEVEE", res=(1080, 1920), samples=64, fps=30, blur=True):
    s = bpy.context.scene
    s.render.resolution_x, s.render.resolution_y = res
    s.render.resolution_percentage = 100
    s.render.fps = fps
    s.render.image_settings.file_format = 'PNG'
    s.view_settings.view_transform = 'AgX'
    s.view_settings.look = 'AgX - Punchy'
    s.view_settings.exposure = -0.6
    s.render.use_motion_blur = blur
    s.render.motion_blur_shutter = 0.5
    if engine == "CYCLES":
        s.render.engine = 'CYCLES'
        p = bpy.context.preferences.addons['cycles'].preferences
        p.compute_device_type = 'METAL'; p.refresh_devices()
        for d in p.devices:
            d.use = d.type == 'METAL'
        s.cycles.device = 'GPU'
        s.cycles.samples = samples
        s.cycles.use_denoising = True
        s.cycles.max_bounces = 6
    else:
        s.render.engine = 'BLENDER_EEVEE'
        e = s.eevee
        e.taa_render_samples = samples
        e.use_raytracing = True
        e.ray_tracing_options.resolution_scale = '1'
        e.use_shadows = True
        e.shadow_ray_count = 2
        e.shadow_step_count = 8
        try:
            e.use_fast_gi = False
        except Exception:
            pass
    return s


def world(color="#1a1410", strength=0.3, hdri=None):
    w = bpy.data.worlds.new("world")
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = hexcol(color)
    bg.inputs[1].default_value = strength
    return w
