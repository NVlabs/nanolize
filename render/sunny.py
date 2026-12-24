"""Set up the sunny sky and direct light in a fresh dry rally scene.

The azimuth is measured east of the world +Y axis. Light values are scene linear.
"""
import math

import bpy
from mathutils import Vector


# Direction cosine and RGB, from below the horizon to the zenith.
SKY = (
    (-0.080, (0.060, 0.070, 0.055)),
    (-0.028, (0.070, 0.080, 0.072)),
    (0.006, (0.660, 0.858, 1.120)),
    (0.105, (0.348, 0.675, 1.210)),
    (0.340, (0.208, 0.477, 1.040)),
    (0.820, (0.121, 0.291, 0.726)),
    (1.000, (0.110, 0.260, 0.685)),
)


def apply(scene):
    if scene.get("weather") != "dry":
        raise ValueError("Sunny requires a scene constructed in dry weather")
    if bpy.data.objects.get("LOOK_direct_sun") is not None:
        raise ValueError("The daylight rig has already been applied")
    world = scene.world
    if not world or not world.name.startswith("LOOK_sky"):
        raise ValueError("The dry sky is missing")
    haze = bpy.data.objects["FILM_haze_0"]

    azimuth, elevation = map(math.radians, (55.0, 65.0))
    direction = Vector((math.sin(azimuth) * math.cos(elevation),
                        math.cos(azimuth) * math.cos(elevation),
                        math.sin(elevation)))
    light = bpy.data.lights.new("LOOK_direct_sun", "SUN")
    sun = bpy.data.objects.new("LOOK_direct_sun", light)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    sun.location = direction * 30
    light.energy = 10.2
    light.color = (1.0, 0.895, 0.735)
    light.angle = math.radians(0.79)
    light.use_shadow = True

    material = bpy.data.materials.get("FILM_haze_0")
    if material:
        for node in material.node_tree.nodes:
            if node.type == "VOLUME_SCATTER":
                node.inputs["Density"].default_value = 0.00025
                node.inputs["Anisotropy"].default_value = 0.35
                node.inputs["Color"].default_value = (0.77, 0.9, 1.0, 1.0)
    haze.hide_render = True

    world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    new = tree.nodes.new
    link = tree.links.new

    def remap(source, x0, x1, y0, y1):
        node = new("ShaderNodeMapRange")
        link(source, node.inputs[0])
        for i, value in enumerate((x0, x1, y0, y1), 1):
            node.inputs[i].default_value = value
        node.clamp = True
        return node.outputs[0]

    vector = new("ShaderNodeTexCoord").outputs["Generated"]
    separate = new("ShaderNodeSeparateXYZ")
    link(vector, separate.inputs[0])
    z = separate.outputs["Z"]
    gradient = new("ShaderNodeValToRGB")
    link(remap(z, -0.08, 1.0, 0.0, 1.0), gradient.inputs[0])
    ramp = gradient.color_ramp
    ramp.interpolation = "EASE"
    ramp.elements.remove(ramp.elements[1])
    for index, (height, color) in enumerate(SKY):
        position = (height + 0.08) / 1.08
        element = ramp.elements.new(position) if index else ramp.elements[0]
        element.position = position
        element.color = (*color, 1.0)
    # Tint the Blender-stored float32 values to preserve the original sky ramp.
    for index in (3, 4, 5, 6):
        element = ramp.elements[index]
        red, green, blue, _ = element.color
        element.color = (red + 0.088, green + 0.042, blue - 0.12, 1.0)

    dot = new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    link(vector, dot.inputs[0])
    dot.inputs[1].default_value = direction
    glow = new("ShaderNodeMixRGB")
    glow.blend_type = "ADD"
    link(remap(dot.outputs["Value"], 0.67, 1.0, 0.0, 1.0), glow.inputs[0])
    link(gradient.outputs[0], glow.inputs[1])
    glow.inputs[2].default_value = (0.81, 0.68, 0.43, 1.0)

    # Darken the sky above the horizon on camera rays, preserving ambient light.
    path = new("ShaderNodeLightPath")
    gate = new("ShaderNodeMath")
    gate.operation = "MULTIPLY"
    link(path.outputs["Is Camera Ray"], gate.inputs[0])
    link(remap(z, -0.01, 0.08, 0.0, 1.0), gate.inputs[1])
    strength = remap(gate.outputs[0], 0.0, 1.0, 1.36, 0.29)
    beam = new("ShaderNodeVectorMath")
    beam.operation = "SCALE"
    link(glow.outputs[0], beam.inputs[0])
    link(strength, beam.inputs["Scale"])
    background = new("ShaderNodeBackground")
    link(beam.outputs[0], background.inputs["Color"])
    background.inputs["Strength"].default_value = 1.12
    output = new("ShaderNodeOutputWorld")
    link(background.outputs[0], output.inputs["Surface"])
    return sun
