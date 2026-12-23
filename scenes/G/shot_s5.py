"""G335–422. One last glimpse of the glove in the glass, then the readout."""
from math import radians, sin

import bpy
from mathutils import Vector, Matrix, Euler, Quaternion

import base
import filmlook
import look


def _pose(f):
    # DSKY metres. Inherit a move already in progress from the ENTR key.
    # After f17 just the vibration of a hard mount, in hundredths of a mm.
    u = 1 - base.smooth((f + 13) / 30)
    dx = .029*sin(f*.083 + 1.2) + .008*sin(f*.443) + .003*sin(f*2.37)
    dz = .016*sin(f*.137 - .2) + .005*sin(f*.75 + 1) + .004*sin(f*1.92 + .6)
    eye = (.046 - .047*u, -.511 - .035*u, .070 + .035*u)
    aim = (.020 - .010*u + .001*dx, -.008, .0365 + .00055*u + .001*dz)
    return base.face(*eye), base.face(*aim), -2.07 - 1.1*u


def _camera(sc):
    cam = sc.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.constraints.clear()
    data.type = 'PERSP'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36
    data.shift_x = data.shift_y = 0
    data.lens = 84
    data.clip_start, data.clip_end = .004, 1e9
    data.dof.focus_object = None
    data.dof.aperture_blades = 8
    cam.rotation_mode = 'QUATERNION'
    up = Euler(base.DSKY_ROT).to_matrix() @ Vector((0, 0, 1))

    # Apparent depth of the electrode behind 2.04 mm of n=1.509 glass.
    plane = base.face(.043, -.00808, .034)
    for f in range(-9, 99):
        eye, target, roll = _pose(f)
        back = (eye - target).normalized()
        right = up.cross(back).normalized()
        q = Matrix((right, back.cross(right), back)).transposed().to_quaternion()
        q = q @ Quaternion((0, 0, 1), radians(roll))
        cam.location = eye
        base._rotkey(cam, q, f)
        cam.keyframe_insert('location', frame=f)
        data.dof.focus_distance = (eye - plane).dot(back)
        data.dof.keyframe_insert('focus_distance', frame=f)
    base._linear(cam)
    base._linear(data)
    sc.frame_set(1)
    filmlook.dof(cam, 'close', 10.0)


def _return(label, origin, target, size, watts, color, tilt):
    """A strip of reflected cabin light, positioned in instrument axes."""
    name = 'S5_' + label
    lamp = bpy.data.lights.new(name, 'AREA')
    ob = bpy.data.objects.new(name, lamp)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = base.face(*origin)
    aim = base.face(*target) - ob.location
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = aim.to_track_quat('-Z', 'Y') @ Quaternion((0, 0, 1), radians(tilt))
    lamp.color = color
    lamp.shape = 'RECTANGLE'
    lamp.size, lamp.size_y = size
    lamp.energy = watts
    lamp.cycles.max_bounces = 1
    return ob


def _soft(ob, travel=()):
    # Use the same baffled diffuser as the overhead liner. Changes in the
    # visible patch follow the sleeve and the small shift of a standing suit.
    look._diffuser(ob)
    y = (Euler(base.DSKY_ROT).to_matrix().transposed() @
         (ob.location - Vector(base.DSKY_POS))).y
    for f, x, z in travel:
        ob.location = base.face(x, y, z)
        ob.keyframe_insert('location', frame=f)


def _cabin(sc):
    sc.view_settings.exposure -= .15
    # The two men shade the panel. Keep the edges struck by the work lights.
    for name, scale in [('Brow', .25), ('Recess', .57), ('Quilt', .113), ('Scale_return', .05)]:
        lamp = bpy.data.lights.get('LOOK_' + name)
        if lamp and not lamp.animation_data:
            lamp.energy *= scale
    _return('Rim', (.139, -.020, .045), (.044, -.008, .041),
            (.052, .012), .0074, (1, .65, .40), -52)
    _return('Edge', (-.097, -.024, .115), (-.070, -.009, .043),
            (.051, .014), .009, (.58, .78, 1), 22)

    # The actual finger crosses this soft sleeve return. It clears the
    # glass before the answer, leaving the last row of zeros clear.
    cloth = _return('Sleeve', (.078, -.36, -.078), (.057, -.009, -.011),
                    (.162, .052), .016, (.93, .85, .79), -23)
    _soft(cloth, ((-11, .051, -.106), (-2, .068, -.079), (2, .081, -.074),
                  (5, .097, -.069), (10, .147, -.096), (16, .217, -.121),
                  (24, .233, -.123), (43, .230, -.119), (62, .225, -.120),
                  (88, .233, -.118), (107, .229, -.121)))

    # A cooler return from the instrument scales, broken at a shoulder.
    shoulder = _return('Shoulder', (-.137, -.42, .050), (-.06, -.009, .064),
                       (.237, .035), .0059, (.64, .76, 1), 28)
    _soft(shoulder, ((-10, -.121, .061), (10, -.138, .063), (27, -.145, .065),
                     (47, -.169, .075), (59, -.177, .080), (74, -.176, .080),
                     (94, -.170, .075), (106, -.166, .076)))
    _soft(_return('Elbow', (-.026, -.29, -.080), (.019, -.009, -.008),
                  (.155, .028), .0022, (.72, .87, 1), 53))

    # A sliver of luminous liner at the head of the glass.
    glint = _return('Brow', (.038, -.38, .088), (.053, -.009, .070),
                    (.104, .019), .00084, (.84, .94, 1), -58)
    _soft(glint, ((-9, .040, .094), (9, .037, .088), (22, .037, .088),
                  (34, .032, .095), (51, .028, .102), (65, .032, .103),
                  (81, .035, .101), (101, .031, .098)))


def _emission(mat, scale, tint=None):
    if not mat or not mat.use_nodes:
        return
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    if bsdf is not None:
        look._level(bsdf, bsdf.inputs['Emission Strength'], scale)
        if tint:
            look._filter(bsdf.inputs['Emission Color'], tint)


def _activity(mat):
    # Preserve the two dips of COMP ACTY. Make the difference clear even
    # at the reduced exposure, and carry it into the tail handle.
    _emission(mat, .74, (1.16, 1., 1.22))
    tree = mat.node_tree
    if tree is None:
        return
    anim = tree.animation_data
    node = tree.nodes.get('Principled BSDF')
    if not node or not anim or not anim.action:
        return
    path = node.inputs['Emission Strength'].path_from_id('default_value')
    for fc in anim.action.fcurves:
        if fc.data_path != path or fc.modifiers:
            continue
        keys = [pt for pt in fc.keyframe_points if -11 < pt.co.x < 99]
        if not keys:
            continue
        high = max(pt.co.y for pt in keys)
        for pt in keys:
            pt.co.y = max(.42*high, 1.95*pt.co.y - .95*high)
        if fc.keyframe_points[-1].co.x == 88:
            fc.keyframe_points.insert(99, .89*high)
        fc.update()


def _panel():
    # The builder has one emission material across all segments. Split
    # only its light levels. All segment visibility stays on the shared
    # DSKY clock, including the three blank signs and the f19 step.
    groups = {}
    for ob in bpy.context.scene.objects:
        if not ob.name.startswith('DSKY_') or 'cell' not in ob:
            continue
        bus = ob['cell'][:-2]
        drive = {'R1': 1.045, 'R2': .49, 'R3': .46}.get(bus, .60)
        old = ob.active_material
        if not old:
            continue
        slot = old, drive
        if slot not in groups:
            mat = old.copy()
            mat.name = 'S5_Phosphor_' + (bus if bus.startswith('R') else 'Headers')
            tint = (1.17, 1., 1.04) if bus == 'R1' else (1.70, 1., 1.54)
            _emission(mat, drive, tint)
            groups[slot] = mat
        ob.active_material = groups[slot]
    for mat in bpy.data.materials:
        if not mat.name.startswith('DSKY_EMIT_'):
            continue
        name = mat.name.rsplit('.', 1)[-1]
        if name == 'PROG':
            _emission(mat, .88)
        elif name == 'Divider':
            _emission(mat, .82, (1.42, 1, 1.36))
        elif name == 'Activity':
            _activity(mat)


def apply():
    sc = bpy.context.scene
    _camera(sc)
    _cabin(sc)
    _panel()
    filmlook.quality(sc, 'close')
    sc.frame_set(1)
