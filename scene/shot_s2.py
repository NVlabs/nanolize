"""North Spur 17, S2. Move along the boot track, past the pickup."""
from math import radians

import bpy
from mathutils import Quaternion, Vector

import base
import craft
import filmlook
import look


# Frame, optical centre, point on the wall, focus along the optical axis.
PATH = ((1,   (-1.632, -6.115, .941), (-.202, 0., 1.628), 5.54),
        (120, (-1.007, -5.650, .777), (-.008, 0., 1.718), 5.19))
LENS = 25.65


def _dolly(scene):
    """Keep the cup anemometer above the lamp, with room below for the last heels."""
    cam = scene.camera
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    d.lens = LENS
    d.dof.focus_object = None
    d.dof.aperture_blades = 9
    for f, eye, mark, focus in PATH:
        cam.location = eye
        aim = (Vector(mark)-Vector(eye)).to_track_quat('-Z', 'Y')
        cam.rotation_euler = (aim @ Quaternion((0, 0, 1), radians(.53))).to_euler()
        cam.keyframe_insert(data_path='location', frame=f)
        cam.keyframe_insert(data_path='rotation_euler', frame=f)
        d.dof.focus_distance = focus
        d.dof.keyframe_insert(data_path='focus_distance', frame=f)
    filmlook.dof(cam, 'medium', fstop=7.1)
    # Small wander of a weighted head, over a continuous push.
    for axis, amplitude, period, seed in [(0, .0017, 34, 17), (2, .0013, 42, 9)]:
        craft.sway(cam, 'rotation_euler', axis, amplitude, period, seed, frame=PATH[-1][0])
    # Blender 4.5 can put the camera data and object in separate slots
    # of the same action. Include the focus channel on the data slot.
    for item in (cam, d):
        ad = item.animation_data
        bags = (bag for layer in ad.action.layers for strip in layer.strips
                for bag in strip.channelbags if bag.slot_handle == ad.action_slot_handle)
        for fc in (curve for bag in bags for curve in bag.fcurves):
            fc.extrapolation = 'LINEAR'
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'


def _trim(name, stops):
    lamp = bpy.data.objects.get(name)
    if lamp and lamp.type == 'LIGHT':
        lamp.data.exposure += stops


def _card(scene, label, origin, at, width, height, energy, rgb, receivers, angle=115):
    """A local return. Link to just the surfaces which would see this source."""
    name = 'S2_' + label
    d = bpy.data.lights.new(name, 'AREA')
    ob = bpy.data.objects.new(name, d)
    scene.collection.objects.link(ob)
    ob.location = origin
    ob.rotation_euler = (Vector(at)-Vector(origin)).to_track_quat('-Z', 'Y').to_euler()
    d.shape = 'RECTANGLE'
    d.size, d.size_y = width, height
    d.spread = radians(angle)
    d.color = rgb
    d.energy = energy
    d.cycles.max_bounces = 0
    group = bpy.data.collections.new(name + ' receivers')
    for key in receivers:
        coll = bpy.data.collections.get(key)
        if coll:
            group.children.link(coll)
        else:
            for item in scene.objects:
                if item.name.startswith(key):
                    group.objects.link(item)
    if group.children or group.objects:
        ob.light_linking.receiver_collection = group
    else:
        ob.hide_render = True
    return d


def _follow_power(data, envelope, depth=1.):
    peak = data.energy
    for f, k in envelope:
        data.energy = peak * (1. + depth * (k - 1.))
        data.keyframe_insert(data_path='energy', frame=f)


def _weather(scene):
    # Retarget only the existing S2 distance taper in the snow fields.
    # Keep it on the lower dolly throughout the move.
    old = (Vector(base.CAM_PATHS['S2'][0][0])+Vector(base.CAM_PATHS['S2'][1][0]))*.5
    for tree in bpy.data.node_groups:
        if not tree.name.startswith('LIFE_'):
            continue
        for n in tree.nodes:
            if n.bl_idname != 'ShaderNodeVectorMath' or n.operation != 'DISTANCE':
                continue
            ref = n.inputs[1]
            if ref.is_linked or (Vector(ref.default_value)-old).length > .001:
                continue
            for f, eye, _, _ in PATH:
                ref.default_value = eye
                ref.keyframe_insert('default_value', frame=f)
            path = ref.path_from_id('default_value')
            for curve in tree.animation_data.action.fcurves:
                if curve.data_path == path:
                    for key in curve.keyframe_points:
                        key.interpolation = 'LINEAR'

    # Retain all drop trajectories, release times and impact keys.
    for item in scene.objects:
        if item.name.startswith('LIFE_thaw_') and item.type == 'MESH':
            item.delta_scale = (1.33, 1.33, 1.06)


def _light(scene):
    scene.view_settings.exposure += .17
    _trim('LOOK_Gutter light', .72)
    _trim('LOOK_Second return', .45)
    _trim('LOOK_Sky return', .18)
    _trim('LOOK_Ladder', .32)
    _trim('LOOK_Traffic', .34)
    _trim('FRAME_LAMP_workstrip', -.68)
    _trim('DOOR_LAMP_Sodium', -.19)
    _trim('LOOK_Sodium reflector', -.06)
    _trim('LOOK_Suspended crystals', -.18)
    _trim('LOOK_Window return', .29)
    _trim('LOOK_Over the cut', .21)

    # A small fill for the close-up reads as a white rectangle on the pane here.
    edge = bpy.data.objects.get('LOOK_Edge spill')
    if edge and edge.type == 'LIGHT':
        edge.visible_glossy = False
    for mat in bpy.data.materials:
        if not mat.users:
            continue
        if mat.name.startswith(('FRAME_EMIT_bus', 'RACK_EMIT_link', 'RACK_EMIT_bar')):
            look.trim_emit(mat, 1.24)
        if mat.name == 'DOOR_EMIT_glass':
            look.trim_emit(mat, .81)

    # Low cross-light runs down the track and catches the lip of each print.
    d = _card(scene, 'Open pass', (3.72, -2.32, .82), (-.66, -1.16, .21), 1.29, .33, 12.3,
              (.45, .625, 1.), ('YARD', 'FEED', 'DOOR', 'LIFE'), 71)
    _follow_power(d, ((-12, .79), (19, 1.21), (32, .86), (57, 1.), (74, .61), (103, 1.05), (131, .84)))

    # Return from the snowy bonnet and cool open sky beyond the left parapet.
    d = _card(scene, 'Bonnet', (-3.98, -2.21, 1.89), (-1.94, -.14, .95), .53, 1.42, 3.1,
              (.65, .80, 1.), ('FEED', 'DOOR', 'SHELL'), 99)
    _follow_power(d, base.POWER_KEYS, .38)

    # Green-white tube bounce. Catch the lock, the wet keys and the tag.
    d = _card(scene, 'Jamb', (.43, -.785, 1.53), (-.55, -.04, 1.19), .44, .72, 1.17,
              (.733, 1., .94), ('DOOR',), 122)
    _follow_power(d, base.POWER_KEYS, .22)

    # A thin return off the window sill falls across the swinging cable.
    d = _card(scene, 'Sill', (1.58, -.79, 1.005), (2.84, -.14, .54), .54, .43, 1.17,
              (.48, .876, .95), ('FEED', 'SHELL', 'LIFE_tray_fines'), 86)
    _follow_power(d, base.POWER_KEYS, .25)

    # Reflections of lit snow distinguish wet drops from dry flakes.
    d = _card(scene, 'Drip line', (.05, -.15, 1.6), (-.31, -1., 1.5), 5.4, 2.56, 205.,
              (1., .798, .59), ('LIFE_thaw_', 'LIFE_neck_', 'LIFE_spritz_'), 155)
    _follow_power(d, base.POWER_KEYS, .61)

    # Mast beacon reflected off the lip of the tray.
    d = _card(scene, 'Beacon return', (4.24, -.7, 3.54), (2.79, -.21, 2.14), .42, .45, 4.7,
              (1., .018, .006), ('FEED', 'PLANT', 'MAST', 'SHELL', 'LIFE'), 91)
    _follow_power(d, base.BEACON_KEYS)


def apply():
    sc = bpy.context.scene
    _dolly(sc)
    _weather(sc)
    _light(sc)
    # look.py already installed the common CPU compositor and lens.
    filmlook.quality(sc, 'medium')
    filmlook.motion_blur(sc, shutter=.21)
    sc.cycles.filter_width = 1.08
    sc.frame_set(sc.frame_current)
