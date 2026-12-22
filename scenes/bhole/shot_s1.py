"""S1 · The missing sky. Hold on the returning light as the ship rises."""
import math

import bpy
from mathutils import Quaternion, Vector

import base
import filmlook
import lensing


# Camera position in metres, shadow centre as fractions of the image measured
# from the top left, then roll in degrees. Hold the entire disc on a prime.
START = ((1790., -8101., 779.), .511, .524, -3.25)
END = ((1590., -8069., 597.), .496, .501, -7.60)
LENS = 38.7


def _pose(cam, pose, frame, previous=None):
    pos, x, y, roll = pose
    cam.location = pos
    centre = (Vector(base.HOLE) - cam.location).normalized()
    # Use the exact angular offset at this point on the 36 mm horizontal gate.
    gate = cam.data.sensor_width
    offset = Vector(((x - .5) * gate, (.5 - y) * gate * 9 / 16, -cam.data.lens))
    view = (centre.to_track_quat('-Z', 'Y')
            @ Quaternion((0, 0, 1), math.radians(roll))
            @ offset.normalized().rotation_difference(Vector((0, 0, -1))))
    cam.rotation_euler = view.to_euler('XYZ', previous) if previous is not None else view.to_euler()
    cam.keyframe_insert('location', frame=frame)
    cam.keyframe_insert('rotation_euler', frame=frame)
    return cam.rotation_euler.copy()


def _drift(cam):
    cam.animation_data_clear()
    cam.data.lens = LENS
    cam.data.dof.focus_distance = 3360.
    filmlook.dof(cam, 'wide', fstop=8.)
    previous = _pose(cam, START, 1)
    _pose(cam, END, base.FRAMES['S1'], previous)
    for fc in cam.animation_data.action.fcurves:
        fc.extrapolation = 'LINEAR'
        a, b = fc.keyframe_points
        # Coast at constant speed. Bank gradually into the track, carrying
        # angular speed through both cuts.
        if fc.data_path == 'location':
            a.interpolation = b.interpolation = 'LINEAR'
            continue
        a.interpolation = b.interpolation = 'BEZIER'
        a.handle_left_type = a.handle_right_type = 'FREE'
        b.handle_left_type = b.handle_right_type = 'FREE'
        run, rise = (b.co - a.co) / 3.
        a.handle_right = (a.co.x + run, a.co.y + rise * .55)
        b.handle_left = (b.co.x - run, b.co.y - rise * .68)
        a.handle_left = (a.co.x - run, a.co.y - rise * .55)
        b.handle_right = (b.co.x + run, b.co.y + rise * .68)
        fc.update()


def _filaments():
    """Adjust only the radiance and absorption in the lead's existing sky."""
    nt = base.BH['world'].node_tree
    b = lensing._B(nt, 'S1')
    noises = [n for n in nt.nodes if n.type == 'TEX_NOISE']
    # Both coordinates already move at the local orbital rate. Use the
    # larger eddies to compress/expand the fine filaments as they shear.
    for fine, large in zip(noises[::2], noises[1::2]):
        for texture, azimuth in ((fine, 5.8), (large, 5.2)):
            xyz = texture.inputs['Vector'].links[0].from_node
            for socket in list(xyz.inputs)[:2]:
                socket.links[0].from_node.inputs[1].default_value = azimuth
        # The large eddies have had 23 seconds less to wind up than the
        # threads. Unwind their seed field at the local Keplerian rate.
        xyz = large.inputs['Vector'].links[0].from_node
        radius = xyz.inputs['Z'].links[0].from_node.inputs[0].links[0].from_socket
        ratio = b.m('POWER', b.m('DIVIDE', base.BH_SPEC['disc_inner'], radius), 1.5)
        phase = b.m('MULTIPLY', ratio, 23 * base.BH['nodes']['spin'].outputs[0].default_value)
        co, si = b.m('COSINE', phase), b.m('SINE', phase)
        x, y = (xyz.inputs[i].links[0].from_socket for i in (0,1))
        nt.links.new(b.m('SUBTRACT', b.m('MULTIPLY', x, co), b.m('MULTIPLY', y, si)), xyz.inputs[0])
        nt.links.new(b.m('ADD', b.m('MULTIPLY', y, co), b.m('MULTIPLY', x, si)), xyz.inputs[1])
        # Drop the last octave where it aliases at this angular size.
        fine.inputs['Detail'].default_value = 5.
        fine.inputs['Roughness'].default_value = .655
        z = fine.inputs['Vector'].links[0].from_node.inputs['Z']
        shift = b.m('MULTIPLY_ADD', large.outputs['Fac'], 2.4, -1.2)
        nt.links.new(b.m('ADD', z.links[0].from_socket, shift), z)

    # Cold gaps in the emitting streaks still have a gas column. Preserve
    # the radial taper, only reduce how much the bright return leaks through.
    opacity = base.BH['nodes']['opacity'].outputs[0]
    for link in list(opacity.links):
        column = link.to_node.inputs[1]
        dens = column.links[0].from_socket
        first = dens.node.inputs[0].links[0].from_node
        taper = first.inputs[0].links[0].from_socket
        nt.links.new(b.mix(taper, dens, .55), column)

    # Print the measured Doppler colour contrast more strongly, leaving
    # the calculated g^4 beaming term and the handedness untouched.
    for n in list(nt.nodes):
        if n.type == 'BLACKBODY':
            temp = n.inputs['Temperature']
            observed = temp.links[0].from_socket
            g = observed.node.inputs[1].links[0].from_socket
            tint = b.smooth(g, .78, 1.24, .845, 1.30)
            nt.links.new(b.m('MULTIPLY', observed, tint), temp)
        if n.type == 'TEX_ENVIRONMENT':
            for link in n.outputs['Color'].links:
                if link.to_node.type == 'VECT_MATH':
                    link.to_node.inputs['Scale'].default_value = .34


def _meter(scene):
    # Opacity scales density before clamping in lensing.crossing. Let the
    # near lanes eclipse the folded image except through sparse filaments.
    settings = dict(strength=1.70, temperature=5250., opacity=3.9, streaks=.968)
    for key, value in settings.items():
        base.BH['nodes'][key].outputs[0].default_value = value
    _filaments()
    scene.view_settings.exposure = .23
    if scene.use_nodes:
        glow = scene.node_tree.nodes.get('FILM_lens_halation')
        if glow:
            # Short scatter response in the existing filmlook lens layer.
            glow.glare_type = 'FOG_GLOW'
            glow.quality = 'HIGH'
            glow.inputs['Strength'].default_value = .68
            glow.inputs['Size'].default_value = .62
            glow.inputs['Threshold'].default_value = .86


def _station(scene):
    # Restage the intact observatory along the line of sight for this wide.
    # Keep all dimensions, mechanisms, mounts and practicals in ship space.
    roots = [ob for ob in scene.objects if not ob.parent and
             ob.type != 'CAMERA' and ob != base.KEY]
    station = bpy.data.objects.new('S1_Station', None)
    scene.collection.objects.link(station)
    for ob in roots:
        ob.parent = station
    station.location = (936., -4820., 474.)


def _beacon(scene):
    # Widen LIFE's existing gaussian footprint of the unresolved optic.
    # Use a normalized kernel in metres at this new station distance.
    lens = bpy.data.materials.get('LIFE_EMIT_Acquisition')
    bound = bpy.data.objects.get('LIFE_White_footprint')
    if not lens or not bound:
        return
    sigma = 4.65
    bound.scale = (sigma / .76,) * 3
    tree = lens.node_tree
    for n in tree.nodes:
        if n.label == 'Unresolved':
            n.inputs[1].default_value = 500.
            n.inputs[2].default_value = 2500.
            n.inputs[4].default_value = .94
        if n.type == 'MATH' and n.operation == 'POWER':
            fall = n.inputs[1].links[0].from_node
            fall.inputs[1].default_value = -.5 / sigma**2
            area = n.outputs[0].links[0].to_node
            area.inputs[1].default_value *= (.76 / sigma)**2
        if n.name.startswith('LOOK_trim'):
            n.inputs[1].default_value = 13.
        if n.type == 'EMISSION':
            n.inputs['Color'].default_value = (.078, .485, 1., 1.)
    # One-second cadence from acquisition. A final doublet confirms lock.
    for block in (tree, bpy.data.lights['LIFE_LAMP_Guard']):
        curve = block.animation_data.action.fcurves[0]
        peak = max(k.co.y for k in curve.keyframe_points)
        curve.keyframe_points.clear()
        for center in (130, 154, 178, 202, 216):
            for df, level in ((-4, 0.), (-2, .26), (0, 1.), (1, .82), (4.4, 0.)):
                k = curve.keyframe_points.insert(center + df, peak * level, options={'FAST'})
                k.interpolation = 'BEZIER'
                k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
        curve.update()


def apply():
    scene = bpy.context.scene
    _station(scene)
    _drift(scene.camera)
    _meter(scene)
    _beacon(scene)
    for mat in bpy.data.materials:
        if mat.name.startswith('RING_EMIT_'):
            for node in mat.node_tree.nodes:
                if node.name.startswith('LOOK_trim'):
                    node.inputs[1].default_value *= 5.
        if mat.name == 'HAB_EMIT_starboard':
            mat.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value *= 3.
    # Preserve the production sample cap and time limit.
    samples = scene.cycles.samples
    filmlook.quality(scene, 'wide', threshold=.032)
    scene.cycles.samples = samples
    scene.cycles.adaptive_min_samples = 16
    filmlook.motion_blur(scene, shutter=.29)
    scene.frame_set(1)
