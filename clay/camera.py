"""Sensor reveal. All display corners and the moving projection gate are parented to the source optical transform."""

import math, subprocess, tempfile
from pathlib import Path
import bpy
from mathutils import Vector, Matrix
from options import plates, check, python
from path_lock import progress, blend


def emit(name, col, energy):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes
    n.clear()
    sh = n.new("ShaderNodeEmission")
    sh.inputs[0].default_value = (*col, 1)
    sh.inputs[1].default_value = energy
    m.node_tree.links.new(sh.outputs[0], n.new("ShaderNodeOutputMaterial").inputs[0])
    m.cycles.emission_sampling = "NONE"
    return m, sh


def obj(name, data, parent, m):
    o = bpy.data.objects.new(name, data)
    o.parent = parent
    bpy.context.scene.collection.objects.link(o)
    o.visible_shadow = False
    o.visible_diffuse = False
    o.visible_glossy = False
    o.data.materials.append(m)
    return o


def line(name, par, a, b, r, m):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r
    cu.bevel_resolution = 2
    cu.resolution_u = 1
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(1)
    sp.points[0].co = (*a, 1)
    sp.points[1].co = (*b, 1)
    return obj(name, cu, par, m)


def setup(c):
    c.view = c.obj["CAM_S1"]
    c.width = 0.584
    c.dist = 0.345
    w = c.width * 0.5
    h = w * 9 / 16
    d = c.dist
    for o in c.original:
        n = o.name
        if o.type not in ("MESH", "FONT", "CURVE", "SURFACE", "VOLUME", "LIGHT", "META", "CURVES"):
            continue
        if n.startswith(
            (
                "SHELL_mount_",
                "SHELL_camera_",
                "SHELL_cage",
                "SHELL_seat_driver_",
                "SHELL_heel_bar",
                "SHELL_belt_",
                "SHELL_footrest_driver",
                "DRIVER_driver.",
                "WHEEL_",
                "DASH_",
                "LIFE_intercom",
            )
        ):
            if any(q in n for q in (".patch.", "_bonnet", "_fleck_", "seat_codriver", "_scuff_")):
                c.show(o, False)
                continue
            if n in ("SHELL_cage", "SHELL_camera_body"):
                c.show(o, False)
                continue
            if n.startswith(("SHELL_mount_", "SHELL_camera_")):
                o.visible_camera = True
            if n == "SHELL_camera_cradle":
                c.paint(o, "black")
            if n.startswith("SHELL_mount_"):
                c.paint(o, "metal" if "clamp" not in n else "amber")
            if n.startswith("SHELL_belt_"):
                c.paint(o, "amber" if "shoulder" in n else "dark")
            if n == "DRIVER_driver.harness":
                o.material_slots[0].material = c.mat["amber"]
        else:
            c.show(o, False)
    for l in c.lights:
        l.data.energy *= 0.72
    screen, sh = emit("Live / rain master", (1, 1, 1), 1.18)
    ns = screen.node_tree.nodes
    li = screen.node_tree.links.new
    c.imgnode = ns.new("ShaderNodeTexImage")
    c.imgnode.interpolation = "Linear"
    coord = ns.new("ShaderNodeTexCoord")
    li(coord.outputs["UV"], c.imgnode.inputs["Vector"])
    grade = ns.new("ShaderNodeHueSaturation")
    grade.inputs["Saturation"].default_value = 1.16
    li(c.imgnode.outputs["Color"], grade.inputs["Color"])
    li(grade.outputs["Color"], sh.inputs[0])
    amber, _ = emit("Live / gate", (1.0, 0.39, 0.036), 1.9)
    pen, _ = emit("Live / sight lines", (1, 0.405, 0.055), 0.59)
    white, _ = emit("Live / corners", (1.0, 0.84, 0.57), 2.5)
    points = [(-w, -h, -d), (w, -h, -d), (w, h, -d), (-w, h, -d)]
    mesh = bpy.data.meshes.new("Sensor feed")
    mesh.from_pydata(points, [], [(0, 1, 2, 3)])
    uv = mesh.uv_layers.new(name="UVMap")
    for i, p in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[i].uv = p
    obj("Live plate", mesh, c.view, screen)
    for i, p in enumerate(points):
        q = points[(i + 1) % 4]
        line("Gate", c.view, p, q, 0.00092, amber)
        line("FOV", c.view, tuple(0.065 * v for v in p), p, 0.00048, pen)
        for adj in [points[(i + 1) % 4], points[(i - 1) % 4]]:
            a = Vector(p)
            b = a + (Vector(adj) - a).normalized() * 0.016
            line("Registration", c.view, a, b, 0.0017, white)
    # Cylindrical collars, front glass and REC lamp move exactly with the mount.
    for z, r, dep, key in [
        (-0.011, 0.016, 0.017, "black"),
        (-0.021, 0.015, 0.004, "metal"),
        (-0.024, 0.014, 0.002, "amber"),
        (-0.025, 0.012, 0.001, "glass"),
    ]:
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=r, depth=dep)
        o = bpy.context.object
        o.name = "Lens barrel"
        o.parent = c.view
        o.location = (0, 0, z)
        c.paint(o, key)
    # Expose just the camera crossmember and roof brace in this section.
    for a, b, rad in [
        ((-0.58, -0.71, 1.331), (-0.58, 0.65, 1.331), 0.023),
        ((-0.58, 0.65, 1.331), (0.42, 0.625, 1.238), 0.024),
        ((-0.58, 0.65, 1.331), (-0.7, 0.67, 0.18), 0.025),
        ((-0.58, 0.65, 1.331), (-1.32, 0.59, 0.28), 0.019),
        ((-0.58, -0.71, 1.331), (0.425, -0.63, 1.245), 0.024),
    ]:
        rail = line("Section | roof tube", c.car, a, b, rad, c.mat["dark"])
        rail.visible_glossy = True
        rail.visible_shadow = True
    for pt in [(-0.58, -0.71, 1.331), (-0.58, 0.65, 1.331)]:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, radius=0.025, location=pt)
        c.paint(bpy.context.object, "dark")
        bpy.ops.object.shade_smooth()

    def housing(pos, size, mat, bev):
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.object
        o.name = "Lens barrel / housing"
        o.dimensions = size
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        o.parent = c.view
        o.location = pos
        c.paint(o, mat)
        m = o.modifiers.new("Milled edges", "BEVEL")
        m.width = bev
        m.segments = 5
        o.modifiers.new("Normals", "WEIGHTED_NORMAL")

    housing((0, 0, 0.024), (0.072, 0.051, 0.053), "black", 0.007)
    housing((0, 0, 0.010), (0.074, 0.053, 0.008), "amber", 0.002)
    housing((0, 0, 0.0495), (0.058, 0.038, 0.007), "mid", 0.003)
    housing((0, 0, 0.053), (0.052, 0.032, 0.003), "glass", 0.001)
    housing((0.019, 0.012, 0.055), (0.006, 0.003, 0.002), amber, 0.0006)
    housing((0, -0.032, 0.028), (0.028, 0.022, 0.023), "metal", 0.003)
    c.cam.data.clip_end = 20.0
    c.cam.data.dof.use_dof = False
    c.im = None
    c.fades = []
    cache = {}
    for o in list(bpy.data.objects):
        if not o.name.startswith(("SHELL_mount_", "SHELL_camera_", "Lens barrel", "FOV")):
            continue
        for sl in o.material_slots:
            m = sl.material
            if not m:
                continue
            if m.name not in cache:
                m2 = m.copy()
                cache[m.name] = m2
                nd = m2.node_tree
                out = next(n for n in nd.nodes if n.type == "OUTPUT_MATERIAL")
                sx = out.inputs[0]
                src = sx.links[0].from_socket
                mix = nd.nodes.new("ShaderNodeMixShader")
                trans = nd.nodes.new("ShaderNodeBsdfTransparent")
                nd.links.new(src, mix.inputs[1])
                nd.links.new(trans.outputs[0], mix.inputs[2])
                nd.links.new(mix.outputs[0], sx)
                c.fades.append((mix.inputs[0], o.name.startswith("FOV")))
            sl.material = cache[m.name]


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def update(c, u, f):
    i = round(c.t * 24)
    # This section runs at normal speed. Each frame has a unique source plate.
    c.plate = plates / f"{1000 + int(round(f)):04d}.png"
    if not check:
        if not c.plate.is_file():
            raise FileNotFoundError(f"Render the matching Rainy frame first: {c.plate}")
        if c.im:
            bpy.data.images.remove(c.im, do_unlink=True)
        c.im = bpy.data.images.load(str(c.plate), check_existing=False)
        c.im.scale(c.s.render.resolution_x, c.s.render.resolution_y)
        c.imgnode.image = c.im
    # Dolly in from rear quarter, then line up with the recorded lens.
    u = progress(i)
    a = 0.31 * u + 0.69 * ease(u)
    b = ease((u - 0.45) / 0.55)
    x = 0.56 * (1 - a) + 0.046 * math.sin(math.pi * u)
    eye = Vector((x, 0.046 * (1 - b) + 0.024 * math.sin(math.pi * u), 0.875 - 0.50 * a - 0.245 * b))
    target = Vector((-0.096 * (1 - a), -0.032 * (1 - b), -0.18 - 0.165 * b))
    cam = c.view.matrix_world
    lens = 33 + 2.6 * a - 6.9 * b
    c.aim(cam @ eye, cam @ target, lens, roll=-0.032 * (1 - a))
    # The gate spans precisely one horizontal sensor width at the end.
    # Finish in the optical basis of the original scene camera, without world-up drift.
    k = blend(i, 1363, 1392)
    lens += k * (36.0 * (0.130 + c.dist) / c.width - 28.7)
    c.cam.data.lens = lens
    q = c.cam.matrix_world.to_quaternion()
    # Remove only the residual up-vector discrepancy; keep the moving optical axis.
    back = (eye - target).normalized()
    right = Vector((0, 1, 0)).cross(back).normalized()
    up = back.cross(right).normalized()
    aligned = cam.to_quaternion() @ Matrix((right, up, back)).transposed().to_quaternion()
    c.cam.matrix_world = Matrix.Translation(cam @ eye) @ q.slerp(aligned, k).to_matrix().to_4x4()
    for node, ray in c.fades:
        node.default_value = ease((u - (0.49 if ray else 0.41)) / 0.2)
    c.cam.data.clip_start = 0.015 + 0.443 * ease((u - 0.77) / 0.23)


def adjust_lead(c):
    """Lift only the slack between the clamps, preserving both endpoints."""
    lead = c.obj["SHELL_camera_lead"]
    to_car = c.car.matrix_world.inverted() @ lead.matrix_world
    inv = to_car.inverted()
    for v in lead.data.vertices:
        a = to_car @ v.co
        lift = 0.0105 * ease((a.x + 0.568) / 0.078) * ease((-0.344 - a.x) / 0.091)
        if lift > 0:
            v.co = inv @ (a + Vector((0, 0, lift)))
    lead.data.update()
    bpy.context.view_layer.update()


def layers(c, i, tmp):
    """Render the cockpit, the monitor and its mount from one optical transform."""
    import numpy as np

    s = c.s
    width, height = s.render.resolution_x, s.render.resolution_y
    script = str(Path(__file__).with_name("composite.py"))
    if i >= 1392:
        subprocess.run([python, script, "plate", str(c.plate), str(width), str(tmp)], check=True)
        return
    if not hasattr(c, "pass_set"):
        adjust_lead(c)
        c.pass_set = []
        for ob in s.objects:
            if ob.type not in {"MESH", "CURVE", "FONT", "META", "CURVES", "VOLUME", "SURFACE"}:
                continue
            if ob.hide_render or not ob.visible_camera:
                continue
            if ob.name.startswith(("SHELL_mount_", "SHELL_camera_", "Lens barrel")):
                layer = "rig"
            elif ob.name.startswith(("Gate", "Live plate", "Registration", "FOV")):
                layer = "feed"
            else:
                layer = "base"
            c.pass_set.append((ob, layer))

    deps = bpy.context.evaluated_depsgraph_get()
    projection = c.cam.calc_matrix_camera(deps, x=width, y=height)
    plate = bpy.data.objects["Live plate"]
    view = c.cam.matrix_world.inverted()
    xy = []
    for k in (3, 2, 1, 0):
        local = view @ (plate.matrix_world @ plate.data.vertices[k].co)
        if -local.z <= c.cam.data.clip_start:
            raise RuntimeError(f"Frame {i} clips the projected monitor")
        v = projection @ local.to_4d()
        xy.append([0.5 * width * (1 + v.x / v.w) - 0.5, 0.5 * height * (1 - v.y / v.w) - 0.5])
    opacity = 1.0 - ease((i - 1344) / 12.0)
    for node, ray in c.fades:
        if not ray:
            node.default_value = 0.0
    s.cycles.transparent_max_bounces = 24
    with tempfile.TemporaryDirectory() as stage:
        np.save(Path(stage) / "screen.npy", np.asarray(xy))
        for label in ("base", "feed", "rig"):
            if label == "rig" and opacity == 0:
                continue
            for ob, layer in c.pass_set:
                mask = label == "rig" and ob.name.startswith("Section | roof tube")
                ob.is_holdout = mask
                ob.visible_camera = mask or layer == label
            s.render.film_transparent = label != "base"
            s.render.image_settings.color_mode = "RGBA" if label != "base" else "RGB"
            s.render.filepath = str(Path(stage) / (label + ".png"))
            bpy.ops.render.render(write_still=True)
        for ob, _ in c.pass_set:
            ob.visible_camera = True
            ob.is_holdout = False
        subprocess.run(
            [python, script, "monitor", stage, str(i), str(c.plate), str(opacity), str(tmp)], check=True
        )
