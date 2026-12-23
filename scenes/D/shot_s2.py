"""What was inside · S2. Look along the seam between two of the walls."""

import bpy
from mathutils import Vector
import base
import filmlook


def _camera(cam):
    cam.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'QUATERNION'
    glass = cam.data
    glass.animation_data_clear()
    glass.type = 'PERSP'
    glass.sensor_fit = 'HORIZONTAL'
    glass.sensor_width = 36.
    glass.shift_x = glass.shift_y = 0.
    glass.clip_start = .05
    glass.clip_end = 1.e9
    glass.dof.focus_object = None
    last = None
    for f in range(-8, 115):
        u = (f-1.)/104.
        t = .44*u + .56*base.ease(u)
        # Start high on the intact stack. Ease down to catch the two
        # lower edges, holding the line of the stack across the cut.
        opening = 1. - base.ease((f+6)/43)
        drift = base.ease((f-42)/67)
        eye = Vector((19.48 + 4.22*t*(1.82-.82*t),
                      -8.96 + t*(2.20-1.05*t) + .38*drift,
                      22.22 + t*(-2.44+.20*t) + .56*drift))
        lateral = Vector((-eye.y, eye.x, 0.)).normalized()
        aim = lateral*(.05+1.11*opening+.19*drift)
        aim.z = .92+1.47*t+.65*opening
        rot = base.view(eye, aim, 22.2)
        # Take up most of the widening as the near shell turns broadside.
        glass.lens = 33.65 + 2.84*opening - drift*(4.65-1.8*drift)
        glass.keyframe_insert('lens', frame=f)
        if last is not None and last.dot(rot) < 0:
            rot.negate()
        cam.location = eye
        cam.rotation_quaternion = rot
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
        last = rot
        focus = Vector((0, 0, 3.2 + .6*t))
        glass.dof.focus_distance = (focus-eye).dot((aim-eye).normalized())
        glass.keyframe_insert('dof.focus_distance', frame=f)
    base.linear(cam)
    base.linear(glass)
    filmlook.dof(cam, 'wide', fstop=4.)


def _departure():
    # Give part of the travel across the cut to this side of it so the
    # crescent of black behind the bell opens before the long shot ends.
    # Short onset, superimposed on the same keyed burn and free coast.
    sm = bpy.data.objects.get('SERVICE_CSM.Root')
    if sm is not None:
        for f in range(-8, 115):
            t = max(0., (f-base.SEPARATE)/base.FPS)
            d = min(.36, t)
            sm.delta_location.z = 1.22*d*(t-.5*d)/.36
            sm.keyframe_insert('delta_location', index=2, frame=f)
        for fc in sm.animation_data.action.fcurves:
            if fc.data_path == 'delta_location':
                for p in fc.keyframe_points:
                    p.interpolation = 'LINEAR'
                fc.extrapolation = 'LINEAR'


def _antenna():
    # Leave the port clear as it first comes into view. Move both the
    # arm and the flex of the fork, keeping the indexing at 96–105.
    start, stop = 50., 96.
    for name in ('ARRAY_CSM.HGA', 'ARRAY_HGA.Pitch'):
        arm = bpy.data.objects.get(name)
        if not (arm and arm.animation_data and arm.animation_data.action):
            continue
        for fc in arm.animation_data.action.fcurves:
            if fc.data_path != 'rotation_euler' or fc.array_index != 0:
                continue
            # Keep integer samples. Read the whole source curve before
            # editing any of the keys that the later samples depend on.
            samples = [(k, fc.evaluate(32. + (stop-32.) *
                                     max(0., (k.co.x-start)/(stop-start))))
                       for k in fc.keyframe_points if 32. <= k.co.x < stop]
            for k, value in samples:
                k.co.y = value
            fc.update()


def _quadrants():
    # Keep the exact hinge interval and let go on beat three. After that
    # each centre of mass travels on a straight line about 110° from +Z.
    # A little skew on the far throw clears the silhouette of the aerial.
    # Rates about local X, Y, Z (degrees/s), azimuth error, m/s, elevation.
    throws = ((52., -6., -11., -9., 2.43, -20.),
              (38.,  7., -10., 12., 2.42, -22.),
              (59.,-14., -14., 24., 2.60, -19.),
              (43.,-13.,   4., -5., 2.57, -18.))
    pivot = Vector((0., .88, 2.96))
    for i, (pitch, yaw, spin, bias, speed, elevation) in enumerate(throws):
        door = bpy.data.objects.get('PANELS_Door%d' % (i+1))
        if door is None:
            continue
        pos, hinge = base.door_pose('S2', i, base.THROW)
        center = pos + hinge @ pivot
        velocity = base.unit(i*90+bias, elevation) * speed
        for f in range(base.THROW+1, 218):
            t = (f-base.THROW) / base.FPS
            rot = hinge @ base.rx(pitch*t) @ base.ry(yaw*t) @ base.rz(spin*t)
            base.keypose(door, f, center + velocity*t - rot @ pivot, rot)
        base.linear(door)


def _light(scene):
    scene.view_settings.exposure = .91
    # Raise the toe of the existing print. The cool fill comes only
    # from the planet and reflections off the white skins. Zero stays zero.
    if scene.use_nodes:
        for part, gain in (('Speed', .024), ('Correction', .018)):
            node = scene.node_tree.nodes.get('FILM_stock_' + part)
            if node:
                node.inputs[0].default_value = gain
    for m in bpy.data.materials:
        if m.use_nodes and m.name in ('ARRAY_HGA.Woven metal', 'ARRAY_HGA.Cut on bias'):
            # Dark wire against the sunlit liner. Keep the small hot
            # feed horns, wire rims and the holes in the mesh.
            for n in m.node_tree.nodes:
                if n.type == 'VECT_MATH' and n.operation == 'SCALE':
                    n.inputs[0].default_value = tuple(.56*v for v in m.diffuse_color[:3])
                elif n.type == 'BSDF_PRINCIPLED':
                    n.inputs['Specular IOR Level'].default_value = .14
        if m.use_nodes and m.name.startswith('PANELS_Finish.Alclad '):
            # Let the pressure bars and the wash show through on the
            # existing 44 mm webs. Keep the white outside face pristine.
            for n in m.node_tree.nodes:
                if n.label == 'Unpolished patches':
                    n.inputs[1].default_value = .84
                    n.inputs[2].default_value = -.42
                elif n.label == 'Lot variation':
                    n.inputs[1].default_value = .42
                    n.inputs[2].default_value = -.6573
                elif n.label == 'Primer margin':
                    n.inputs[1].default_value = -.38
                elif n.label == 'Finish tint' and m.name.endswith(' 3'):
                    n.inputs[0].default_value = tuple(1.15*v for v in m.diffuse_color[:3])
        if not (m.use_nodes and m.name.startswith('LIFE_EMIT_S2.RCS.')):
            continue
        n = m.node_tree.nodes.get('LOOK_Emitted colour')
        if n:
            if 'S2_valve' not in m:
                m['S2_valve'] = tuple(n.inputs[1].default_value)
            n.inputs[1].default_value = tuple(c * 1.20 for c in m['S2_valve'])


def _preroll():
    # Both inertial motion and map spin have samples from 0 through 217.
    # Continue the opening segment into the negative-frame handles.
    for name in ('EARTH_Atlas.Earth', 'EARTH_Inertial map axes'):
        ob = bpy.data.objects.get(name)
        if ob and ob.animation_data and ob.animation_data.action:
            for fc in ob.animation_data.action.fcurves:
                if fc.data_path in ('location', 'rotation_quaternion'):
                    fc.extrapolation = 'LINEAR'


def apply():
    scene = bpy.context.scene
    _camera(scene.camera)
    _departure()
    _antenna()
    _quadrants()
    _light(scene)
    _preroll()
    cap = scene.cycles.samples
    filmlook.quality(scene, 'wide', threshold=.034)
    scene.cycles.samples = cap
    filmlook.motion_blur(scene, .35)
    scene.frame_set(scene.frame_current)
