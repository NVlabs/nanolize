"""I371–458. The load passes from the red coupling to the switch to the glass."""
from math import radians, sin

import bpy
from mathutils import Vector, Quaternion
import filmlook


# Sight lines and focus marks in Eagle, metres. The hand is near the lens.
ACA = Vector((.330, -1.679, 4.579))
KNUCKLES = Vector((.298, -1.700, 4.598))
ROD = Vector((.706, -1.578, 4.648))
PROG = Vector((-.057, -1.832, 4.604))
LENS = 41.

# Frame, camera position, velocity (mm/frame). Match the tangent on
# either side of every station, including the turn across the right arm.
TRAVEL = (
    (-10, (-.159, -1.496, 4.755), (1.07, 1.68, .89)),
    (18,  (-.126, -1.449, 4.779), (1.45, 1.79, .79)),
    (34,  (-.104, -1.403, 4.789), (1.06, 4.31, .88)),
    (47,  (-.096, -1.330, 4.802), (-.77, 5.75, 1.27)),
    (57,  (-.124, -1.279, 4.822), (-4.14, 4.21, 3.6)),
    (76,  (-.194, -1.211, 4.894), (-2.90, 3.07, 1.86)),
    (99,  (-.238, -1.163, 4.918), (-.86, 1.41, .68)),
)


def _travel(f):
    for (a, start, da), (b, end, db) in zip(TRAVEL, TRAVEL[1:]):
        if f <= b:
            u = (f-a)/(b-a)
            baseline = Vector(start).lerp(Vector(end), u*u*(3-2*u))
            return baseline + .001*(b-a)*u*(1-u)*((1-u)*Vector(da)-u*Vector(db))


def _ease(f, a, b):
    t = max(0., min(1., (f-a)/(b-a)))
    return t*t*(3-2*t)


def _view(f, p):
    # Measure the two pans from the moving hand. The boot remains visible
    # through peak pitch at 35. Let the eye settle through the spring return.
    hand = (ACA-p).normalized()
    left = (ROD-p).normalized()
    right = (PROG-p).normalized()
    shift = _ease(f, 25, 47)
    turn = _ease(f, 55, 81)
    dwell = .076 + .009*_ease(f, 0, 23) + .630*shift
    axis = hand.slerp(left, dwell).slerp(hand.slerp(right, .506), turn)
    axis.z -= (.030*_ease(f, 18, 36)*(1-_ease(f, 35, 46)) +
               .042*shift*(1-turn) + .057*turn)

    # Residual movement of the pan head under load, a few pixels at 4K.
    axis.z += .00047*sin(.187*f+.7) + .00015*sin(.973*f)
    axis.y += .00051*sin(.159*f-.6) + .00012*sin(1.27*f+1.)
    axis.normalize()
    roll = -6.8 + 3.1*_ease(f, 13, 50) - 3.7*_ease(f, 56, 86)
    q = axis.to_track_quat('-Z', 'Y') @ Quaternion((0, 0, 1), radians(roll))

    # Use optical depth at the faces of the rubber and the phosphor.
    lever = _ease(f, 35, 44)*(1-_ease(f, 56, 67))
    glass = _ease(f, 68, 77)
    point = KNUCKLES.lerp(ROD, lever).lerp(PROG, glass)
    return q, axis.dot(point-p), 11.-1.6*lever


def _camera(cam):
    cam.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'QUATERNION'
    data = cam.data
    data.animation_data_clear()
    data.lens = LENS
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36
    data.shift_x = data.shift_y = 0
    data.clip_start = .008
    data.clip_end = 1e9
    dof = data.dof
    dof.focus_object = None
    dof.aperture_blades = 9

    last = None
    for f in range(-9, 99):
        p = _travel(f)
        q, depth, stop = _view(f, p)
        if last is not None and last.dot(q) < 0:
            q.negate()
        last = q
        cam.location = p
        cam.rotation_quaternion = q
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
        dof.focus_distance = depth
        filmlook.dof(cam, 'close', fstop=stop)
        dof.keyframe_insert('focus_distance', frame=f)
        dof.keyframe_insert('aperture_fstop', frame=f)

    for block in (cam, data):
        for fc in block.animation_data.action.fcurves:
            for pt in fc.keyframe_points:
                pt.interpolation = 'LINEAR'
            fc.update()


def _strip(sc, label, location, aim, shape, angle, power, color):
    name = 'S4_' + label
    light = bpy.data.lights.new(name, 'AREA')
    ob = bpy.data.objects.new(name, light)
    sc.collection.objects.link(ob)
    ob.location = location
    ob.rotation_euler = (Vector(aim)-Vector(location)).to_track_quat('-Z', 'Y').to_euler()
    light.shape = 'RECTANGLE'
    light.size, light.size_y = shape
    light.spread = radians(angle)
    light.energy = power
    light.color = color
    light.cycles.max_bounces = 1


def _light(sc):
    # Trim the broad pools in watts, keeping the flight-dependent exposure
    # of the reflected light. Preserve the display's own photometry.
    sc.view_settings.exposure += .28
    for name, gain in [('CDR', .40), ('Port', .65), ('Starboard', .4758),
                       ('Chest', 1.155), ('Waist', .96), ('Shoulder', 1.55)]:
        lamp = bpy.data.lights.get('LOOK_' + name)
        if lamp:
            lamp.energy *= gain

    # Cool return off the lower reveal, warm brow diffuser, reflected
    # edge of the panel on the turned ends of the fingers.
    _strip(sc, 'Sill', (.235,-1.793,4.766), KNUCKLES,
           (.081,.028), 47, .0067, (.62,.76,1.))
    _strip(sc, 'Flood', (.228,-1.624,4.933), (.316,-1.716,4.586),
           (.142,.036), 23, .0095, (1.,.81,.63))
    _strip(sc, 'Lip', (.379,-1.761,4.681), (.304,-1.718,4.572),
           (.065,.027), 53, .0042, (.73,.849,1.))

    # Separate the cap from the black glove and pick up the engraving
    # with a small patch of light returned by the white pressure garment.
    _strip(sc, 'Rate', (.615,-1.639,4.777), ROD,
           (.083,.042), 35, .013, (.72,.871,1.))
    _strip(sc, 'Liner', (.762,-1.704,4.762), (.706,-1.555,4.648),
           (.124,.07), 44, .009, (1.,.795,.55))
    _strip(sc, 'Sleeve', (.522,-1.571,4.666), (.678,-1.594,4.591),
           (.040,.027), 29, .00148, (1.,.865,.69))


def apply():
    sc = bpy.context.scene
    _camera(sc.camera)
    _light(sc)
    samples = sc.cycles.samples
    filmlook.quality(sc, 'close')
    sc.cycles.samples = samples
    filmlook.motion_blur(sc, .5)
    sc.frame_set(sc.frame_current)
