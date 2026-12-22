"""Before the bell. One continuous dolly beside the market, looking north."""
from math import radians

import bpy
from mathutils import Vector

import craft
import filmlook


# World metres, degrees west of north, tilt up in degrees.
PATH = (
    (1,   (2.465, -6.89, 1.785), 5.66, -3.28),
    (120, (2.175, -6.18, 1.640), 4.94, -2.82),
)


def _linear(action):
    for fc in action.fcurves:
        fc.extrapolation = 'LINEAR'
        for point in fc.keyframe_points:
            point.interpolation = 'LINEAR'


def _dolly(cam):
    # Replace the survey keys. Keep the worktop near the left third, allowing
    # the hanging lamp, creels and tender to pass at three different speeds.
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.data.lens = 23.5
    cam.data.dof.focus_object = None
    cam.data.dof.focus_distance = 5.85
    cam.data.dof.aperture_blades = 8
    filmlook.dof(cam, 'wide', fstop=9.0)
    for f, pos, heading, tilt in PATH:
        cam.location = pos
        cam.rotation_euler = (radians(90 + tilt), 0, radians(heading))
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)

    # Leave the horizon level. Allow the head to give slightly over the setts.
    craft.sway(cam, "rotation_euler", 0, .0012, 35, 26, frame=120)
    craft.sway(cam, "rotation_euler", 2, .00135, 42, 4, frame=120)
    action = cam.animation_data.action
    action.name = "S1_Dolly"
    _linear(action)


def _trim(name, stops, colour=None):
    # Preserve the starter's keyed wattage and the parents of all practicals.
    ob = bpy.data.objects.get(name)
    if ob is not None and ob.type == 'LIGHT':
        ob.data.exposure += stops
        if colour is not None:
            ob.data.color = colour
        return ob


def _lamp(scene, name, kind, colour, watts, bounces=1):
    ld = bpy.data.lights.new('S1_' + name, kind)
    ld.energy = watts
    ld.color = colour
    ld.cycles.max_bounces = bounces
    ob = bpy.data.objects.new(ld.name, ld)
    scene.collection.objects.link(ob)
    return ob


def _aim(ob, position, target):
    ob.location = position
    ob.rotation_euler = (Vector(target) - Vector(position)).to_track_quat('-Z', 'Y').to_euler()


def _bounce(scene, name, position, target, size, colour, watts):
    ob = _lamp(scene, name, 'AREA', colour, watts)
    _aim(ob, position, target)
    ob.data.shape = 'ELLIPSE'
    ob.data.size, ob.data.size_y = size
    return ob


def _melt(scene):
    # Light reflected along the wet rim of a box. Limit the glint to the
    # running water so it doesn't wash out the texture of the surrounding flags.
    melt = bpy.data.objects.get('QUAY_Melt')
    if not melt:
        return
    card = _bounce(scene, 'Brass rim', (.236, -.56, .211), (.62, -1.23, .01),
                   (1.32, .039), (1., .727, .501), .33)
    card.data.spread = radians(111)
    lamp = bpy.data.objects.get("RIG_LAMP_Bulb_00")
    if lamp:
        # Pick up 44 percent of the travel across the ice. At rest the
        # filament at x = -.10 puts the reflection back at x = .24.
        follow = card.constraints.new("COPY_LOCATION")
        follow.name = "S1_Passing glint"
        follow.target = lamp
        follow.use_y = follow.use_z = False
        follow.influence = .44
        card.location.x = .51

    group = bpy.data.collections.new('S1_Runnels')
    group.objects.link(melt)
    for ob in scene.objects:
        if ob.name.startswith('QUAY_Spill_'):
            group.objects.link(ob)
    card.light_linking.receiver_collection = group


def _shade(scene):
    # The nearest reflector sweeps a pool through the rain rings.
    pendant = bpy.data.objects.get('RIG_LAMP_Bulb_08')
    if pendant:
        ob = _lamp(scene, 'Pool on flags', 'SPOT', (1., .59, .245), 105.)
        ob.data.shadow_soft_size = .11
        ob.data.spot_size = radians(55)
        ob.data.spot_blend = .94
        ob.parent = pendant
        ob.location = (0, 0, -.08)
        ob.rotation_euler = (.34, .16, .0)


def _waterlight(scene):
    # Broken reflection of the rail lamp and sky on Morven's planking.
    # A single soft spot projects ripples in a narrow band above the water.
    ob = _lamp(scene, 'Rail reflection', 'SPOT', (.876, .859, .79), 204., 0)
    _aim(ob, (7.15, 4.35, -.9), (9.27, 7.39, -.26))
    ld = ob.data
    ld.shadow_soft_size = .12
    ld.spot_size = radians(115)
    ld.spot_blend = .9
    ld.use_nodes = True
    nt = ld.node_tree

    def node(name, x):
        m = nt.nodes.new("ShaderNode" + name)
        m.location = x, 200
        return m

    wire = nt.links.new
    incoming = node('NewGeometry', -1210)
    aspect = node('VectorMath', -980)
    aspect.operation = 'MULTIPLY'
    aspect.inputs[1].default_value = (4.3, 4.3, 16.)
    wire(incoming.outputs['Incoming'], aspect.inputs[0])

    noise = node('TexNoise', -765)
    noise.noise_dimensions = '4D'
    noise.inputs['Detail'].default_value = 1.5
    noise.inputs['Scale'].default_value = 1.
    noise.inputs['Roughness'].default_value = .50
    noise.inputs['Distortion'].default_value = .35
    wire(aspect.outputs[0], noise.inputs[0])
    scroll = noise.inputs['W']
    for f, w in ((-1, 2.13), (122, 5.94)):
        scroll.default_value = w
        scroll.keyframe_insert(data_path='default_value', frame=f)
    nt.animation_data.action.name = 'S1_Reflected wavelets'
    _linear(nt.animation_data.action)

    gain = node('MapRange', -515)
    gain.interpolation_type = 'SMOOTHERSTEP'
    gain.inputs['From Min'].default_value = .433
    gain.inputs['From Max'].default_value = .69
    wire(noise.outputs[0], gain.inputs[0])
    wire(gain.outputs[0], nt.nodes['Emission'].inputs['Strength'])


def _light(scene):
    scene.view_settings.exposure -= .04
    key = _trim("LOOK_Enamel return", 1.225, (1., .738, .478))
    if key and key.data.type == 'SPOT':
        key.data.spot_size = radians(73)
    _trim("RIG_LAMP_Bulb_00", .315, (1., .493, .18))
    _trim("RIG_LAMP_Bulb_08", .32)
    _trim("RIG_LAMP_Bulb_05", .24)
    _trim("BANK_LAMP_Hatch_1", .44)
    _trim("RIG_LAMP_Tube_01", 1.17)
    _trim("LOOK_Ice tray return", 1.56)
    _trim("LOOK_Reflected sky on iron", 1.18)
    _trim("LOOK_Harbour mouth", .43)
    _trim("FLEET_LAMP_rail", 1.46)
    _trim("FLEET_LAMP_cabin", -.28)

    _bounce(scene, 'North light', (17., 37., 9.2), (19., 52., 2.57),
            (40., 11.), (.49, .63, 1.), 1750)
    _bounce(scene, 'Trough edge', (-.72, .68, 1.62), (-.14, -.2, .94),
            (1.86, .14), (.72, .927, 1.), 10.8)
    _bounce(scene, 'Barrow wheel', (-2., -5.25, 1.39), (-.9, -3., .85),
            (1.95, .6), (.93, .648, .418), 9.)
    _melt(scene)
    _shade(scene)
    _waterlight(scene)


def apply():
    scene = bpy.context.scene
    _dolly(scene.camera)
    _light(scene)
    # The stock, glass, mist and halation already come from the shared look.
    budget = scene.cycles.samples
    filmlook.quality(scene, 'wide')
    scene.cycles.samples = budget
    filmlook.motion_blur(scene, shutter=.40)
    scene.frame_set(scene.frame_current)
