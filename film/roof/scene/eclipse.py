from stage import Matrix, Vector, bpy, empty, math, obj, radians, sc


def align(folder, ray, begin=1, reach=160, exterior=False):
    cam = sc.camera
    sc.frame_set(begin)
    bpy.context.view_layer.update()
    u = Vector(ray).normalized()
    D = reach
    cam.data.clip_end = 1000
    right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
    right = (right - u * u.dot(right)).normalized()
    up = right.cross(u).normalized()
    rot = Matrix((right, up, -u)).transposed() @ Matrix.Rotation(radians(69.75), 3, "Z")
    sun = empty("Eclipse.totality")
    sun.rotation_euler = rot.to_euler()
    sun.scale = (D * math.tan(radians(0.524 / 2)),) * 3
    library = folder / "radiance.blend"
    with bpy.data.libraries.load(str(library)) as (src, dst):
        dst.meshes = [k for k in src.meshes if k.endswith((".corona", ".moon"))]
    for meshdata in dst.meshes:
        ismoon = meshdata.name.endswith(".moon")
        o = obj(
            "G." + meshdata.name.split(".")[-1],
            meshdata,
            (-0.030, -0.041, 0.006) if ismoon else (0, 0, 0),
            sun,
        )
        o.visible_diffuse = o.visible_shadow = o.visible_volume_scatter = False
        o.rotation_euler.z = 0 if ismoon else -radians(231)
        em = next(n for n in meshdata.materials[0].node_tree.nodes if n.type == "EMISSION")
        em.inputs["Strength"].default_value = 0.69 if ismoon else 1.32
        if ismoon:
            luna = o
    for f in range(begin, sc.frame_end + 1):
        sc.frame_set(f)
        sun.location = cam.matrix_world.translation + u * D
        sun.keyframe_insert("location", frame=f)
    sc.frame_set(begin)
    bpy.context.view_layer.update()
    # Directional scattering about the real, fixed line of sight.
    nt = sc.world.node_tree
    nodes = nt.nodes
    link = nt.links.new
    nodes.clear()
    node = lambda x: nodes.new("ShaderNode" + x)
    coord = node("TexCoord").outputs["Generated"]
    axis = node("VectorMath")
    axis.operation = "CROSS_PRODUCT"
    link(coord, axis.inputs[0])
    axis.inputs[1].default_value = u
    dist = node("VectorMath")
    dist.operation = "LENGTH"
    link(axis.outputs[0], dist.inputs[0])

    def blendnear(src, lo, hi, inner, outer):
        near = node("MapRange")
        near.inputs[1].default_value = lo
        near.inputs[2].default_value = hi
        near.interpolation_type = "SMOOTHERSTEP"
        link(src, near.inputs[0])
        tint = node("MixRGB")
        link(near.outputs[0], tint.inputs[0])
        for i, col in enumerate((inner, outer), 1):
            if isinstance(col, tuple):
                tint.inputs[i].default_value = (*col, 1)
            else:
                link(col, tint.inputs[i])
        return tint.outputs[0]

    far = blendnear(dist.outputs["Value"], 0.02, 0.91, (0.007, 0.017, 0.052), (0.038, 0.080, 0.175))
    if exterior:
        # Fade only the sky seen directly. Reflections retain the cabin gradient.
        far = blendnear(
            node("LightPath").outputs["Is Camera Ray"], 0, 1, far, (0.007, 0.017, 0.052)
        )
        ramp = far.node.inputs[0].links[0].from_node
        ramp.inputs[4].driver_add("default_value").driver.expression = "smoothstep(59,76,frame)"
    solar = blendnear(dist.outputs["Value"], 0.002, 0.08, (0.015, 0.031, 0.075), far)
    veil = blendnear(dist.outputs["Value"], 0.003, 0.019, (0.052, 0.082, 0.146), solar)
    air = node("Background")
    link(veil, air.inputs["Color"])
    link(air.outputs[0], node("OutputWorld").inputs["Surface"])
    return sun, luna
