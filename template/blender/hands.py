"""Realistic CC0 hand from Blender's Human Base Meshes bundle, prepared for pushing tiles.
Local frame after prep: wrist toward -Y, fingers toward +Y, palm facing -Z (down), fingertips touching z=0."""
import bpy, os, math
from mathutils import Matrix, Vector
import lib
HB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets_hbm.blend")
_base = {}


def skin_material():
    m = lib.mat("skin", "#C98A68", rough=0.5, sss=0.4, coat=0.1, coat_rough=0.4)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Subsurface Radius"].default_value = (0.010, 0.0045, 0.0028)
    b.inputs["Subsurface Scale"].default_value = 0.012
    return m


def base_mesh(palm_down=True):
    """palm_down=True gives the back of the hand on top (pushing pose)."""
    if "m" in _base:
        return _base["m"]
    with bpy.data.libraries.load(HB, link=False) as (src, dst):
        dst.objects = ["Hand  - Realistic"]
    o = dst.objects[0]
    me = o.data.copy()
    # bake multires into the mesh at a moderate level (keeps it light, smooth)
    bpy.context.scene.collection.objects.link(o)
    for m in o.modifiers:
        if m.type == 'MULTIRES':
            m.levels = m.render_levels = min(2, m.total_levels)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    bpy.data.objects.remove(o, do_unlink=True)
    # orient: fingers -Z -> +Y; palm side becomes -Z
    R = Matrix.Rotation(math.pi / 2, 4, 'X')
    if palm_down:
        R = Matrix.Rotation(math.pi, 4, 'Y') @ R
    me.transform(R)
    zs = [v.co.z for v in me.vertices]; ys = [v.co.y for v in me.vertices]
    xs = [v.co.x for v in me.vertices]
    me.transform(Matrix.Translation((-(min(xs) + max(xs)) / 2, -max(ys) + 0.0, -min(zs))))
    for p in me.polygons:
        p.use_smooth = True
    me.materials.clear(); me.materials.append(skin_material())
    _base["m"] = me
    return me


def make_hand(name, col, left=False, palm_down=True):
    me = base_mesh(palm_down)
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    sub = o.modifiers.new("sub", 'SUBSURF'); sub.levels = 1; sub.render_levels = 1
    if left:
        o.scale.x = -1
    # sleeve
    sl = bpy.data.objects.new(name + "_sleeve", lib.rounded_box(name + "_sleeve", 0.072, 0.34, 0.062, 0.028, 4))
    sl.data.materials.append(lib.mat("sleeve", "#24324F", rough=0.85))
    col.objects.link(sl); sl.parent = o
    ys = [v.co.y for v in me.vertices]
    sl.location = (0.008, min(ys) - 0.15, 0.040)
    return o
