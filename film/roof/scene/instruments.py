from stage import Matrix, area, bpy, empty, radians
from observer import head


def place(folder, port, R, F, V, u, Z):
    with bpy.data.libraries.load(str(folder / "station.blend")) as (src, dst):
        dst.collections = ["PARIS"]
    rack = empty("Paris mount", port - R * 0.551 - F * 0.081 - Z * 1.362)
    rack.instance_type = "COLLECTION"
    rack.instance_collection = dst.collections[0]
    rack.rotation_euler = Matrix((R, F, Z)).transposed().to_euler()
    sight = empty("Cabin heading", port - u * 1.55)
    sight.rotation_euler = Matrix((R, V, -u)).transposed().to_euler()
    h = head("Observer", (0.455, -0.054, -0.924), sight)
    for f, angle in [(1, 112), (23, 106), (40, 105)]:
        h.rotation_euler = (radians(angle), 0, radians(182))
        h.keyframe_insert("rotation_euler", frame=f)
    for o in h.children_recursive:
        o.visible_glossy = False
    for m in bpy.data.materials:
        if m.name.startswith(("Warm skin", "Whisker", "Espresso", "Chestnut")):
            bs = m.node_tree.nodes.get("Principled BSDF")
            bs.inputs["Specular IOR Level"].default_value = 0.054
            bs.inputs["Base Color"].default_value = (
                (0.018, 0.007, 0.004, 1) if m.name == "Warm skin" else (0.005, 0.003, 0.002, 1)
            )
            bs.inputs["Roughness"].default_value = 0.77
    key = area(
        "Observer glint",
        port - R * 0.21 - Z * 0.35,
        port + R * 0.4 - Z * 0.59,
        0.59,
        0.21,
        (1.0, 0.635, 0.38),
    )
    key.data.shape = "RECTANGLE"
    key.data.size_y = 0.027
