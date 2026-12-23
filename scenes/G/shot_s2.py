"""G72–141. Take up the slack. Local frames, LM metres, 36 mm gate."""
from math import radians, sin, exp, pi
import bpy
from mathutils import Quaternion, Vector
import base
import filmlook
import look


def _response(f):
    # The shock and small thruster corrections reach the camera through
    # the cabin structure. Mount has a different resonance from the DAC.
    j = 0.
    for k, sign in ((17.1, 1.), (19.4, -.27), (25.3, .32), (36.4, -.19),
                    (52.1, .37), (57.4, -.23)):
        t = f - k
        if t > 0:
            j += sign * sin(t * 1.66) * exp(-.35*t)
    return j


def _pose(f):
    u = base.smooth((f+18)/103)
    v = base.smooth((f+13)/51)
    j = _response(f)
    # Through the right station, settle between the recorders. Sightline
    # to Maskelyne W threads both panes over the commander's shoulder.
    p = Vector((-.183-.151*u, -.260-.470*u-.083*sin(pi*u)**2, 5.337-.136*u))
    a = Vector((.085+.013*u, -1.91, 4.887+.214*v))
    # Enter on both standing backs. Bleed off the forward speed by the
    # first impulse so the right shoulder can come back through the frame.
    enter = 1-base.smooth((f+9)/32)
    p += Vector((.083,.486,-.074))*enter
    a -= Vector((.068,0,.062))*enter
    p.z -= .002*j
    a.z += .0041*j + .00031*sin(.403*f)
    a.x += .0023*j + .00027*sin(.71*f)
    axis = (a-p).normalized()
    q = axis.to_track_quat('-Z','Y') @ Quaternion((0,0,1),radians(6.35+.064*j))
    # Lens distance is measured along the optical axis.
    focus = axis.dot(Vector((.036, -1.902, 5.061))-p)
    return p,q,focus


def _camera(camera):
    data = camera.data
    camera.animation_data_clear()
    camera.constraints.clear()
    data.animation_data_clear()
    camera.rotation_mode = 'QUATERNION'
    data.type = 'PERSP'
    data.lens = 32.
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.shift_x = data.shift_y = 0
    data.clip_start, data.clip_end = .004, 1.e9
    data.dof.focus_object = None
    data.dof.aperture_blades = 8
    prev = None
    for fi in range(-18,161):
        f = fi*.5
        p, q, focus = _pose(f)
        if prev is not None and q.dot(prev)<0:
            q.negate()
        camera.location = p
        camera.rotation_quaternion = q
        camera.keyframe_insert('location',frame=f)
        camera.keyframe_insert('rotation_quaternion',frame=f)
        data.dof.focus_distance = focus
        data.dof.keyframe_insert('focus_distance',frame=f)
        prev = q
    filmlook.dof(camera, 'medium', fstop=5.6)
    base._linear(camera)
    base._linear(data)


def _light(sc, name, pos, target, size, spread, energy, tint, temperature=3200):
    name = 'S2_' + name
    data = bpy.data.lights.new(name, 'AREA')
    obj = bpy.data.objects.new(name, data)
    sc.collection.objects.link(obj)
    obj.location = pos
    obj.rotation_euler = (Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    data.shape = 'RECTANGLE'
    data.size, data.size_y = size
    data.spread = radians(spread)
    data.energy = energy
    data.color = tint
    data.use_temperature = True
    data.temperature = temperature
    data.cycles.max_bounces = 1
    return obj


def _trim(name, gain, tint):
    data = bpy.data.lights.get('LOOK_' + name)
    if data is not None:
        if not look._gain(data, 'energy', gain):
            data.energy *= gain
        data.color = tint


def _cabin(sc):
    sc.view_settings.exposure += .33
    _trim('Brow', .183, (.173,.369,1))
    _trim('Recess', .686, (.689,.699,1))
    _trim('Quilt', .513, (.184,.358,1))
    _trim('Pane_CDR', 2.36, (.452,.726,1))
    _trim('Pane_LMP', 2.94, (.604,.793,1))
    # A narrow lobe under the cool sleeve on the left brow fixture.
    _light(sc, 'Scales', (.320,-1.305,5.428), (.042,-1.91,5.041),
           (.149,.021), 23, .141, (.192,.393,1))
    # Light from the right recess grazing the knurled clamp.
    _light(sc, 'Latch', (-.632,-1.534,5.410), (-.422,-1.861,5.328),
           (.079,.028), 40, .0198, (.662,.746,1))
    # Reflections of the luminous scale deck and the pale overhead.
    deck = _light(sc, 'Scale reflection', (-.139,-1.771,5.31), (-.411,-1.289,5.055),
                  (.084,.226), 83, .081, (.511,.794,1), 4800)
    # The edge of the soft return just reaches the wrist on the controller.
    cloth = _light(sc, 'Liner', (.439,-1.572,5.383), (.276,-1.465,4.689),
                   (.170,.045), 103, .132, (.237,.425,1))
    look._diffuser(deck)
    look._diffuser(cloth)
    # The right pane puts a thin return high on the clear bubble. Its
    # footprint on the liner fades away as the horizon approaches the glass.
    right = _light(sc, 'Window return', (-.571,-1.726,5.405), (-.412,-1.287,5.117),
                   (.263,.153), 105, .082, (.484,.695,1), 5770)
    look._aperture(right, [(.23,.912),(.927,.151),(.095,.202)])
    right.visible_transmission = False
    for f in range(-9,81):
        roll = base.roll(base.START['S2']+f-1)
        right.data.energy = .082*(1-.96*base.smooth(roll/42))
        right.data.keyframe_insert('energy', frame=f)
    base._linear(right.data)
    # Broad, broken return from the aft padding. Keep the chrome glints
    # off the large silver patch between the shoulders.
    fill = _light(sc, 'Aft padding', (-.172,-.513,5.368), (.084,-1.563,4.993),
                  (.928,.386), 148, .188, (.226,.397,1))
    look._diffuser(fill)


def _carry(curve, frame, count):
    # Carry the same rate through the extra frames on the editorial side.
    # Only keys OUTSIDE the take change.
    v = curve.evaluate(frame)
    dv = v - curve.evaluate(frame + (-1 if count > 0 else 1))
    for pt in curve.keyframe_points:
        dt = pt.co.x - frame
        if 0 < dt/count < 1:
            pt.co_ui.y = v + abs(dt)*dv
    end = curve.keyframe_points.insert(frame+count, v + abs(count)*dv)
    end.interpolation = 'LINEAR'
    curve.update()


def _orbit_handles():
    # The scene clock cuts to new geography at each end. The Moon, local
    # horizontal and Sun must still agree if the take is extended.
    for name in ('MARE_Sea.Moon','BASE_ENU','LOOK_Sun'):
        o = bpy.data.objects.get(name)
        if o is None or not o.animation_data or not o.animation_data.action:
            continue
        for curve in o.animation_data.action.fcurves:
            if curve.data_path == 'rotation_quaternion' or (curve.data_path == 'location' and curve.array_index == 2):
                _carry(curve, 1, -10)
            elif curve.data_path == 'rotation_euler' and curve.array_index == 1:
                _carry(curve, 1, -10)
                _carry(curve, 70, 10)

    # The two flight directors carry this same cut in pitch. Remove just
    # the old geographical step, retaining the chatter on the bearings.
    start = base.START['S2']
    pitch = base.pitch(start)
    slope = base.pitch(start+1)-pitch
    for name in ('DIALS_LM.Attitude', 'DIALS_LM.Attitude.001'):
        o = bpy.data.objects.get(name)
        if o is None or not o.animation_data or not o.animation_data.action:
            continue
        curve = o.animation_data.action.fcurves.find('rotation_euler', index=0)
        if curve is not None:
            for pt in curve.keyframe_points:
                dt = pt.co.x-1
                if -10 <= dt < 0:
                    pt.co_ui.y += radians(pitch + slope*dt - base.pitch(start+dt))
            curve.update()

    # S1's exterior cutaway ends halfway between local frames 0 and 1.
    # Keep the pressure liner visible throughout the head extension too.
    for action in bpy.data.actions:
        if not action.name.startswith('LINER_Exterior cutaway'):
            continue
        for curve in action.fcurves:
            if curve.data_path == 'hide_render' and curve.evaluate(1) < .5:
                for pt in curve.keyframe_points:
                    if pt.co.x < 1:
                        pt.co_ui.y = 0.
                curve.update()


def apply():
    sc = bpy.context.scene
    _camera(sc.camera)
    _orbit_handles()
    _cabin(sc)
    samples = sc.cycles.samples
    filmlook.quality(sc, 'medium', threshold=.034)
    sc.cycles.samples = samples
    filmlook.motion_blur(sc, .5)
    sc.frame_set(sc.frame_current)
