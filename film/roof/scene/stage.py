import bpy, math
from mathutils import Vector, Matrix
from math import radians, sin, cos, pi, tau

sc = bpy.context.scene


def obj(name, data=None, p=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, data)
    sc.collection.objects.link(o)
    o.parent = parent
    o.location = p
    return o


def empty(name, p=(0, 0, 0), parent=None):
    return obj(name, None, p, parent)


def mat(name, color, rough=0.45, metal=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*color, 1)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    return m


def mesh(name, V, F, m, parent=None, smooth=False, bevel=0):
    d = bpy.data.meshes.new(name)
    d.from_pydata(V, [], F)
    d.update()
    o = obj(name, d, parent=parent)
    d.materials.append(m)
    if smooth:
        d.polygons.foreach_set("use_smooth", [True] * len(d.polygons))
    if bevel:
        b = o.modifiers.new("Rounds", "BEVEL")
        b.width = bevel
        b.segments = 3
        b.harden_normals = True
        o.modifiers.new("Normals", "WEIGHTED_NORMAL")
    return o


def box(name, p, size, m, parent=None, bevel=0):
    v = [
        (x * size[0] * 0.5, y * size[1] * 0.5, z * size[2] * 0.5)
        for z in (-1, 1)
        for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))
    ]
    o = mesh(
        name,
        v,
        [(0, 3, 2, 1), (4, 5, 6, 7)] + [(j, (j + 1) % 4, 4 + (j + 1) % 4, 4 + j) for j in range(4)],
        m,
        parent,
        False,
        bevel,
    )
    o.location = p
    return o


def ball(name, p, r, m, parent=None):
    import bmesh

    d = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=1)
    bm.to_mesh(d)
    bm.free()
    d.materials.append(m)
    o = obj(name, d, p, parent)
    o.scale = (r, r, r) if isinstance(r, (int, float)) else r
    d.polygons.foreach_set("use_smooth", [True] * len(d.polygons))
    return o


def line(name, points, r, m, parent=None, loop=False):
    d = bpy.data.curves.new(name, "CURVE")
    d.dimensions = "3D"
    d.bevel_depth = r
    d.bevel_resolution = 3
    d.use_fill_caps = True
    s = d.splines.new("POLY")
    s.points.add(len(points) - 1)
    for a, b in zip(s.points, points):
        a.co = (*b, 1)
    s.use_cyclic_u = loop
    d.materials.append(m)
    return obj(name, d, parent=parent)


def rod(name, a, b, r, m, parent=None):
    return line(name, [a, b], r, m, parent)


def aim(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()
    return o


def camera(p, target, mm):
    d = bpy.data.cameras.new("Gate")
    d.lens = mm
    d.sensor_fit = "HORIZONTAL"
    d.sensor_width = 36
    d.clip_start = 0.003
    d.clip_end = 10000
    sc.camera = aim(obj("Camera", d, p), target)
    return sc.camera


def area(name, p, target, power, size, color):
    d = bpy.data.lights.new(name, "AREA")
    d.energy = power
    d.color = color
    d.size = size
    return aim(obj(name, d, p), target)
