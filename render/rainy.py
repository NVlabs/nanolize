"""Final rainy look. Resolve the roadside mist at sublayer spacing along the view ray."""

from math import hypot, sqrt

import bpy

# The last two distant intervals retain their original shells.
EDGES = (28, 40, 52, 66, 82, 102, 128, 162, 208, 275, 385, 560, 1100)
COUNTS = (10, 14, 18, 16, 12, 9, 6, 4, 3, 2)


def split(obj, count, near, far):
    """Distribute one masked layer over the depth interval it represents."""
    tree = obj.active_material.node_tree
    mix = next(n for n in tree.nodes if n.type == "MIX_SHADER")
    if mix.inputs[1].links[0].from_node.type != "BSDF_TRANSPARENT":
        raise ValueError(f"Unexpected fog graph on {obj.name}")

    def math_node(kind, x, y):
        node = tree.nodes.new("ShaderNodeMath")
        node.operation = kind
        for socket, value in zip(node.inputs, (x, y)):
            if isinstance(value, (float, int)):
                socket.default_value = value
            else:
                tree.links.new(value, socket)
        return node.outputs[0]

    # Split after terrain and canopy masks. The product of all sublayer
    # transmissions remains 1 - alpha for samples with identical mask values.
    alpha = mix.inputs[0].links[0].from_socket
    trans = math_node("POWER", math_node("SUBTRACT", 1, alpha), 1 / count)
    tree.links.new(math_node("SUBTRACT", 1, trans), mix.inputs[0])
    mid = sqrt(near * far)
    if abs(hypot(*obj.data.vertices[0].co[:2]) - mid) >= 0.02:
        raise ValueError(f"Unexpected fog radius on {obj.name}")
    collection = obj.users_collection[0]
    for j in range(count):
        sub = obj.copy() if j else obj
        if j:
            collection.objects.link(sub)
        radius = near + (j + 0.5) * (far - near) / count
        # Keep the vertical extent and the source mesh's angular noise coordinates.
        sub.scale.x = sub.scale.y = radius / mid


def apply(scene):
    if scene.get("weather") != "rain" or scene.cycles.transparent_max_bounces != 51:
        raise ValueError("Load a fresh rainy scene before applying the mist pass")
    for k, count in enumerate(COUNTS):
        split(bpy.data.objects[f"RAIN_far_{k}"], count, EDGES[k], EDGES[k + 1])
    scene.cycles.transparent_max_bounces += sum(n - 1 for n in COUNTS)
    if scene.cycles.transparent_max_bounces != 135:
        raise RuntimeError("The fog requires 135 transparent bounces")
    return scene
