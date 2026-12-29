"""The discrepancy | D, bars 22–23.

The sharpened point finds the four. Let focus come down the page with
it, then stay with the graphite already on the paper.
"""
from math import radians
import bpy
from mathutils import Quaternion, Vector

import base
import craft
import filmlook


def _camera(cam):
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    d.lens = 85.
    d.dof.focus_object = None
    d.dof.aperture_blades = 8
    # Close-focus limits for the insert. Keep both cedar and handwriting.
    filmlook.dof(cam, 'close', fstop=10.5)

    # One rail from the engineer's left. Already moving at the cut, lose
    # most of the speed by the hesitation. Coast right through the lift.
    start = Vector((8.0965, .2522, .4103))
    end = Vector((8.193, .2965, .402))
    # Frame, tracking progress, placement from left / top, focus offset
    # from ink in mm. Let the four steady on the third beat.
    path = ((-8, -.268, .518, .692, 50.),
            ( 1,    0., .524, .658, 41.),
            ( 9,  .224, .529, .634, 34.),
            (15,  .371, .533, .610, 25.),
            (21,  .499, .536, .589, 19.),
            (29,  .637, .538, .572, 4.2),
            (35,  .717, .539, .567, 1.5),
            (43,  .801, .539, .562, 1.),
            (57,  .918, .538, .557, .6),
            (70,    1., .536, .550, .5),
            (82, 1.059, .534, .545, .5))
    roll = Quaternion((0,0,1), radians(-1.25))
    for f, t, u, v, pull in path:
        eye = start.lerp(end, t)
        ray = base.NOTE - eye
        field = ray.length * d.sensor_width / d.lens
        offset = Vector((.5-u, (v-.5)*9/16, 0.))*field
        axis = (ray + (ray.to_track_quat('-Z','Y') @ roll) @ offset).normalized()
        orient = axis.to_track_quat('-Z', 'Y') @ roll
        cam.location = eye
        cam.rotation_euler = orient.to_euler('XYZ', cam.rotation_euler)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        d.dof.focus_distance = (base.NOTE - eye).dot(axis) + .001*pull
        d.keyframe_insert('dof.focus_distance', frame=f)
    for block in (cam, d):
        for curve in block.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'BEZIER'
                key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
    for index, swing, period, seed in ((0, .00065, 29, 41), (2, .00095, 34, 376)):
        craft.sway(cam, 'rotation_euler', index, swing, period, seed, frame=path[-1][0])


def _area(name, source, aim, size, watts, colour, spread, roll=0., hand=True):
    group = bpy.data.collections.get('PENCIL') if hand else None
    if hand and group is None:
        return
    bulb = bpy.data.lights.new('S2_' + name, 'AREA')
    bulb.shape = 'RECTANGLE'
    bulb.size, bulb.size_y = size
    bulb.energy = watts
    bulb.color = colour
    bulb.spread = radians(spread)
    bulb.cycles.max_bounces = 1
    ob = bpy.data.objects.new(bulb.name, bulb)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = source
    direction = (aim - source).to_track_quat('-Z', 'Y')
    ob.rotation_euler = (direction @ Quaternion((0,0,1), radians(roll))).to_euler()
    if group is not None:
        ob.light_linking.receiver_collection = group


def _light(scene):
    scene.view_settings.exposure = .38
    p = base.sheet
    # Half a stop off the panes keeps the travelling reflection on the
    # thumbnail quieter than the correction as the grip rolls out.
    for name, gain in (('LOOK_Port pane', .71), ('LOOK_Starboard pane', .71),
                       ('LOOK_Chart spill', .428), ('LOOK_Liner return', .12),
                       ('LOOK_Shelf lip', .43), ('LOOK_Rack return', .33),
                       ('LOOK_Task reflector', .325), ('LOOK_Desk edge', .92),
                       ('STATION_LAMP_log', .308)):
        lamp = bpy.data.objects.get(name)
        if not lamp or lamp.type != 'LIGHT':
            continue
        l = lamp.data
        l.energy *= gain
        if name == 'LOOK_Chart spill':
            l.color = (.178, .53, 1.)
        elif name == 'STATION_LAMP_log' and l.type == 'AREA':
            # Louvred desk lamp. Put the hotter core inside the same
            # diffuser, running across 10 50, the four and the point.
            l.size, l.size_y = .082, .032
            l.spread = radians(9.85)
            l.color = (1., .513, .242)
            _area('Louvre', lamp.location, p(-.001,-.002), (.061,.013),
                  .0042, (1.,.664,.392), 4.6, roll=-31., hand=False)
    # Keep these narrow returns off the sheet. One shadow at the point.
    _area('Sill', p(-.127,.195,.083), p(.035,.018,.028), (.147,.009),
          .0031, (.187,.63,1.), 62.)
    _area('Paper bounce', p(-.08,-.09,.042), p(.04,.008,.025), (.071,.013),
          .0051, (1.,.43,.215), 57.)
    _area('Brass rail', p(-.023,.175,.04), p(.05,.006,.02), (.09,.013),
          .0024, (1.,.432,.162), 65.)
    _area('Rack blue', p(.152,.18,.11), p(.05,.017,.058), (.121,.034),
          .014, (.205,.519,1.), 54.)


def apply():
    scene = bpy.context.scene
    _camera(scene.camera)
    _light(scene)
    filmlook.motion_blur(scene)
    # Keep the production sample budget and the common lens layer.
    samples = scene.cycles.samples
    filmlook.quality(scene, 'medium')
    scene.cycles.samples = samples
    scene.frame_set(scene.frame_current)
