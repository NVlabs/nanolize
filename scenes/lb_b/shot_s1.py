"""The other side. Rise with the curl to open the strip of wet road."""
from math import cos, pi, radians, sin, tau

import bpy
from mathutils import Vector
import craft
import filmlook


# Location, yaw from south (+east), downward pitch and axial focus in metres.
# At the cut the little plume projects to (0.331, 0.421) from the top left.
TRACK = (
    (1,   (.564, 4.005, 1.905),  -6.42, 10.33, 3.05),
    (120, (.922, 3.508, 2.137), -16.60, 16.19, 2.75),
)


def _track(scene):
    cam = scene.camera
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    d.lens = 23.6
    for frame, xyz, yaw, tilt, dist in TRACK:
        cam.location = xyz
        cam.rotation_euler = (pi/2 - radians(tilt), 0, pi + radians(yaw))
        d.dof.focus_distance = dist
        cam.keyframe_insert('location', frame=frame)
        cam.keyframe_insert('rotation_euler', frame=frame)
        d.dof.keyframe_insert('focus_distance', frame=frame)

    # Continue through the cuts. The small residual motion lives on the head.
    for block in (cam, d):
        for fc in block.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'
    for axis, amp, period, seed in ((0, .00148, 32, 193), (2, .0018, 41, 72)):
        craft.sway(cam, 'rotation_euler', axis, amp, period, seed, frame=120)
    filmlook.dof(cam, 'wide', fstop=11.)


def _area(scene, name, pos, aim, w, h, power, rgb, spread=110):
    name = 'S1_' + name
    d = bpy.data.lights.new(name, 'AREA')
    d.shape = 'RECTANGLE'
    d.size, d.size_y = w, h
    d.energy, d.color = power, rgb
    d.spread = radians(spread)
    d.cycles.max_bounces = 1
    ob = bpy.data.objects.new(name, d)
    scene.collection.objects.link(ob)
    ob.location = pos
    ob.rotation_euler = (Vector(aim)-Vector(pos)).to_track_quat('-Z', 'Y').to_euler()


def _light(scene):
    scene.view_settings.exposure += .26
    # Trim the light from the kitchen separately from the visible tubes.
    # Exposure keeps the keyed energy of the grate intact.
    tints = {
        'LOOK_Aisle': (.71, .82, .875), 'LOOK_Fascia': (.43, 1., .70),
        'LOOK_Rain': (.39, .57, 1.), 'LOOK_Copper': (1., .55, .27),
        'LOOK_Greens': (1., .615, .32),
    }
    stops = {
        'LOOK_Blanch': .86, 'LOOK_Copper': .94, 'LOOK_Steam': -.23,
        'LOOK_Greens': .82, 'LOOK_Fascia': .59, 'LOOK_Aisle': -.61,
        'LOOK_Rain': .45, 'LOOK_Floor bounce': .46, 'LOOK_Sky break': .21,
        'LOOK_Open door': .54, 'LOOK_Under shutter': .47,
        'FIRE_LAMP_grate': -.38, 'SHOPS_LAMP_grocer': .59, 'ELM_LAMP_task': -.22,
    }
    for name, trim in stops.items():
        ob = bpy.data.objects.get(name)
        if ob and ob.type == 'LIGHT':
            ob.data.exposure += trim
            if name in tints:
                ob.data.color = tints[name]

    # Sky into the closed bay and two small returns onto the west wall.
    _area(scene, 'Bay', (.71,-5.84,2.17), (1.68,-7.72,.71),
          1.68, 1.05, 5.9, (.55,.785,1.), 97)
    _area(scene, 'West bottles', (-.78,.92,2.44), (-1.64,2.1,1.24),
          .45, .65, 3.51, (1.,.56,.34), 82)
    _area(scene, 'Fan', (-.19,2.32,2.22), (-1.33,.7,2.31),
          .34, .89, 1.49, (.35,.66,1.), 78)
    # Work tube bounced off the floor onto the provisions and towel.
    _area(scene, 'Stool bounce', (.48,2.5,.44), (-1.47,2.13,.53),
          .79, .4, 2.95, (.88,.90,.71))
    _area(scene, 'Hem', (.37,1.079,.69), (1.049,1.65,.66),
          .32, .15, 1.14, (.82,.91,.57), 61)
    # The warm ellipse directly below the opening curl.
    _area(scene, 'Soup', (.916,.37,1.29), (1.10,-.212,1.097),
          .118, .031, .265, (1.,.52,.184), 32)


def _gain(nt, socket, gain):
    """Preserve the falloff, texture and animation of a linked highlight."""
    if not socket.is_linked:
        socket.default_value *= gain
        return
    src = socket.links[0].from_socket
    node = nt.nodes.new('ShaderNodeMath')
    node.name = 'S1_Reflection'
    node.operation = 'MULTIPLY'
    node.location = socket.node.location
    node.location.x -= 190
    node.inputs[1].default_value = gain
    nt.links.new(src, node.inputs[0])
    nt.links.new(node.outputs[0], socket)


def _glints():
    # The grocer's lamp swings on a 49-frame period. Let its spill move
    # across the open door and break up on the travelling ripple crests.
    beam = bpy.data.objects.get('LOOK_Open door')
    if beam and beam.type == 'LIGHT':
        x = beam.location.x
        power = beam.data.energy
        for frame in range(-4, 131, 5):
            phase = (frame-8)*tau/49
            beam.location.x = x - .116*sin(phase) - .032*cos(1.28*phase)
            beam.keyframe_insert('location', index=0, frame=frame)
            beam.data.energy = power*(.98 + .24*cos(phase-.7))
            beam.data.keyframe_insert('energy', frame=frame)

    # Hold both tubes below the opals. Keep fine specular streaks on
    # the falling water visible through a half-frame shutter.
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        nt = mat.node_tree
        if mat.name == 'ELM_EMIT_tube':
            for node in nt.nodes:
                if node.type == 'MAP_RANGE':
                    for key in ('To Min', 'To Max'):
                        node.inputs[key].default_value *= .35
            continue
        if mat.name.startswith('LIFE_EMIT_tin runoff'):
            gain = 4.8
        elif mat.name.startswith('LIFE_EMIT_sky on a wave'):
            gain = 1.82
        elif mat.name == 'SHOPS_EMIT_tube':
            gain = .11
        else:
            continue
        for node in list(nt.nodes):
            if node.type == 'EMISSION':
                _gain(nt, node.inputs['Strength'], gain)
            elif node.type == 'BSDF_PRINCIPLED':
                _gain(nt, node.inputs['Emission Strength'], gain)


def apply():
    scene = bpy.context.scene
    cap = scene.cycles.samples
    filmlook.quality(scene, 'wide')
    scene.cycles.samples = cap
    filmlook.motion_blur(scene)
    _track(scene)
    _light(scene)
    _glints()
    scene.frame_set(1)
