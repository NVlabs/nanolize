"""Sounding • S2. Follow the near chord through the hot spokes to P01.

All frame numbers here are local to the 144-frame cut. The extra articulation
is baked at build time, after the shared actions have been set to the S2 clock.
"""
from math import radians, cos, sin, tau
import sys

import bpy
from mathutils import Vector, Quaternion

import base
import filmlook


def _linear(block):
    for curve in block.animation_data.action.fcurves:
        for k in curve.keyframe_points:
            k.interpolation = 'LINEAR'


def _camera(scene):
    cam = scene.camera
    d = cam.data
    cam.constraints.clear()
    cam.animation_data_clear()
    d.animation_data_clear()
    d.lens, d.sensor_width, d.sensor_fit = 42.5, 36., 'HORIZONTAL'
    cam.rotation_mode = 'XYZ'
    d.dof.focus_object = None
    d.dof.aperture_blades = 9

    p = Vector((-251.33, 89.69, 42.63))
    q = Vector((-230.66, 89.38, 42.51))
    prev = None
    for f in range(1, 145):
        t = (f - 1) / 143.
        # Carry 88% of mean speed in and 75% out. In this orientation
        # both the bow and the next shot's outgoing line rise to the right.
        u = t + t * (1. - t) * (.37 * t - .12)
        cam.location = p.lerp(q, u)
        aim = Vector((-143. + 14.6 * u, -7., 1.68 + 2.45 * u))
        bank = Quaternion((0, 0, 1), radians(140.4 + 4.5 * u))
        rot = (aim - cam.location).to_track_quat('-Z', 'Y') @ bank
        prev = rot.to_euler('XYZ', prev) if prev is not None else rot.to_euler('XYZ')
        cam.rotation_euler = prev
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        d.dof.focus_distance = (Vector(base.RING) - cam.location).length
        d.keyframe_insert('dof.focus_distance', frame=f)

    for block in (cam, d):
        _linear(block)
        for curve in block.animation_data.action.fcurves:
            curve.extrapolation = 'LINEAR'
    filmlook.dof(cam, 'medium', fstop=2.9)


def _lamp(scene, name, kind, watts, color, pos):
    name = 'S2_' + name
    data = bpy.data.lights.new(name, kind)
    data.energy, data.color = watts, color
    ob = bpy.data.objects.new(name, data)
    scene.collection.objects.link(ob)
    ob.location = pos
    data.cycles.max_bounces = 1
    return ob


def _beam(light, energy, angle, kelvin):
    light.energy = energy
    light.angle = radians(angle)
    if light.node_tree:
        for node in light.node_tree.nodes:
            if node.type == 'BLACKBODY':
                node.inputs['Temperature'].default_value = kelvin


def _disc_key(scene):
    # Leave the position and meter animation made by look.py intact.
    key = getattr(base, 'KEY', None)
    if not key:
        return
    _beam(key.data, 2.89, 1.46, 5550.)
    ring = bpy.data.collections.get('RING')
    if not ring:
        return

    # A slightly tighter part of the approaching shoulder, in the same
    # penumbra. Let the far banks behind the dishes fall into lower light.
    arc = bpy.data.objects.new('S2_HotFace', key.data.copy())
    scene.collection.objects.link(arc)
    arc.parent = key
    arc.data.name = arc.name
    _beam(arc.data, 4.35, .93, 5300.)
    for f, az, el in ((-9, 1.1, -.35), (57, .40, -.12), (152, -1.18, .54)):
        arc.rotation_euler = (radians(el), radians(az), 0.)
        arc.keyframe_insert('rotation_euler', frame=f)
    arc.visible_glossy = False
    hot = bpy.data.collections.new('S2_Faces')
    for ob in ring.all_objects:
        if ob.name not in ('RING_Bank_07', 'RING_Bank_08'):
            hot.objects.link(ob)
    for name in ('ARRAY_Relay_HGA', 'ARRAY_Relay_tripod'):
        ob = bpy.data.objects.get(name)
        if ob:
            hot.objects.link(ob)
    arc.light_linking.receiver_collection = hot


def _reflection(scene):
    # The unresolved hot streak sweeps along the tilted band in the sky.
    # The large distances give the front and rear tanks similar reflections.
    glint = _lamp(scene, 'Arc', 'AREA', 590000., (1., .90, .83), (0, 0, 0))
    glint.visible_diffuse = False
    glint.data.exposure = 1.70
    glint.data.shape = 'RECTANGLE'
    glint.data.size, glint.data.size_y = 272., 4.2
    tilt = Quaternion((0, 0, 1), radians(-7.5))
    for f, x, z in ((-10, -.204, -.084), (67, -.121, -.010), (158, -.019, .081)):
        v = Vector((x, 1, z))
        glint.location = Vector(base.RING) + v * 510
        glint.rotation_euler = (v.to_track_quat('Z', 'Y') @ tilt).to_euler()
        glint.keyframe_insert('location', frame=f)
        glint.keyframe_insert('rotation_euler', frame=f)
    for f, w in ((-10, 290000.), (28, 525000.), (89, 985000.), (148, 389000.)):
        glint.data.energy = w
        glint.data.keyframe_insert('energy', frame=f)


def _practicals(scene):
    # Three banks of glowing pipes and light returned by far-side ceramic.
    for i, (a, w) in enumerate(((61, 555.), (342, 335.), (260, 500.))):
        theta = radians(a)
        pt = Vector(base.RING) + Vector((-1.95, 8.28 * cos(theta), 8.28 * sin(theta)))
        heat = _lamp(scene, 'Inlet_%d' % i, 'POINT', w, (1., .079, .021), pt)
        heat.data.shadow_soft_size = 1.78
        for f in range(-5, 155, 4):
            heat.data.energy = w * (1.27 + .62 * cos(_phase(f) - theta))
            heat.data.keyframe_insert('energy', frame=f)
    bounce = _lamp(scene, 'Return', 'AREA', 825., (.56, .73, 1.), (-149., -28., 7.))
    bounce.data.shape = 'RECTANGLE'
    bounce.data.size, bounce.data.size_y = 20., 11.
    toward = Vector((-164., -5., 1.)) - bounce.location
    bounce.rotation_euler = toward.to_track_quat('-Z', 'Y').to_euler()

    for mat in bpy.data.materials:
        if mat.name.startswith('RING_EMIT_') and mat.use_nodes:
            trim = mat.node_tree.nodes.get('LOOK_trim')
            if trim and trim.type == 'MATH':
                trim.inputs[1].default_value *= 1.47
    for name, gain in (('REEL_LAMP_P01', 1.05), ('SHIELD_LAMP_Inspection', .15)):
        ob = bpy.data.objects.get(name)
        if ob and ob.type == 'LIGHT':
            ob.data.exposure += gain


# Bank number, start and end frames, signed degrees. Only used on idle drives.
_RESERVE = {
    0: (66, 158, 11.), 5: (24, 137, 15.), 6: (-12, 79, 10.),
    7: (-14, 117, 12.), 8: (-37, 60, 5.), 9: (68, 147, -6.),
    10: (43, 144, -14.5), 12: (-11, 103, -17.),
}


def _trim():
    kit = sys.modules.get('region_ring')
    if not hasattr(kit, 'flex_kit'):
        return
    for i, (a, b, turn) in _RESERVE.items():
        blade = bpy.data.objects.get('RING_Bank_%02d' % i)
        pipes = bpy.data.objects.get('RING_Lines_and_drive_%02d' % i)
        if not blade or not pipes or blade.rotation_mode != 'YXZ':
            continue
        # Respect existing articulation, including secondary motion added
        # before shot setup. Require the original bank and its matching ram.
        if any(ob.animation_data or ob.constraints or ob.parent or ob.data.shape_keys
               or ob.data.animation_data for ob in (blade, pipes)):
            continue
        deg = kit.TRIM[i]
        if abs(blade.rotation_euler.y - radians(deg)) > .0001:
            continue
        bent = kit.flex_kit(i, deg + turn).v
        mid = kit.flex_kit(i, deg + .5 * turn).v
        if len(bent) != len(pipes.data.vertices) or len(mid) != len(bent):
            continue
        pipes.shape_key_add(name='S2_Cold', from_mix=False)
        key = pipes.shape_key_add(name='S2_TakeUp', from_mix=False)
        key.data.foreach_set('co', [v for p in bent for v in p])

        # Correct the chord between the end poses at mid travel so the
        # hose ferrule follows the spindle through the longer strokes.
        bend = pipes.shape_key_add(name='S2_Bow', from_mix=False)
        poses = zip(pipes.data.vertices, bent, mid)
        bend.data.foreach_set('co', [v for vert, end, m in poses
                                     for v in (vert.co + m - (vert.co + end) * .5)])
        for t in range(a, b + 1):
            u = (t - a) / (b - a)
            u *= u * (3. - 2. * u)
            blade.rotation_euler.y = radians(deg + turn * u)
            blade.keyframe_insert('rotation_euler', index=1, frame=t)
            key.value = u
            key.keyframe_insert('value', frame=t)
            bend.value = 4. * u * (1. - u)
            bend.keyframe_insert('value', frame=t)
        _linear(blade)
        _linear(pipes.data.shape_keys)


def _phase(frame):
    # A load travelling through the sixteen takeoffs, one circuit in 4 s.
    return .13 + tau * (frame - 1) / 96.


def _thermal_skin():
    """Cache the thermal field in the moving sheet's own coordinates.

    The two feeds of each bay have different histories. Heat reaches the
    ribs before the wider bonded margins. Leave the steel joints cold.
    """
    import numpy as np
    kit = sys.modules.get('region_ring')
    if not hasattr(kit, 'folds'):
        return
    for i, angle in enumerate(kit.PHASE):
        ob = bpy.data.objects.get('RING_Bank_%02d' % i)
        if not ob:
            continue
        mesh = ob.data
        bond = mesh.color_attributes.get('RING_Bond')
        if not bond:
            continue
        xyz = np.empty((len(mesh.vertices), 3), np.float32)
        mesh.vertices.foreach_get('co', xyz.ravel())
        paint = np.ones((len(xyz), 4), np.float32)
        bond.data.foreach_get('color', paint.ravel())
        y, z = xyz[:, 1], xyz[:, 2]
        stations = kit.folds(i)
        radii = [p.y for p, w in stations]
        leaf = np.interp(y, radii, np.arange(9))
        section = np.minimum(7, leaf.astype(int))
        across = z / np.interp(y, radii, [w for p, w in stations])
        rng = np.random.default_rng(2717 + i)
        left, right = rng.uniform(.74, 1.23, 2)
        if (i, -1) in kit.COLD:
            left = .075
        if (i, 1) in kit.COLD:
            right = .075
        flow = left + (right - left) * np.clip(.5 + across*3.8, 0., 1.)
        # Old seals leave asymmetric tracks downstream of a pair of risers.
        g = rng.uniform(.25, .77, 2)
        track = np.exp(-23.*(across+g[0])**2) + np.exp(-31.*(across-g[1])**2)
        history = rng.uniform(.68, 1.15, 8)[section]
        dose = np.clip(1. - leaf / (5.3 + .63*track), 0., 1.)
        body = .046 + .91 * (1.-dose**1.32)**1.65
        tint = np.clip(dose * (.73 + .36*track) * history, 0., 1.)
        paint[:, :3] *= (history * body)[:, None]
        paint[:, 1] *= 1. - .49*tint
        paint[:, 2] *= 1. - .65*tint
        # A minority of repeatedly cycled leaves have gone blue-grey.
        fatigued = np.isin(section, [j for ix, j in kit.DARK if i == ix])
        paint[fatigued, :3] *= (.37,.45,.56)
        bond.data.foreach_set('color', paint.ravel())

        edge = np.clip((1.-abs(across))*6.2, .09, 1.)
        reach = rng.uniform(2.45, 3.57) + .82*track + .55*(history-1.)
        heat = np.clip(1. - leaf/reach, 0., 1.)
        energy = flow * heat**1.61 * (.51 + .65*track) * (.12 + .88*edge)
        energy *= rng.uniform(.85, 1.08, len(energy))
        if i in (3, 8, 15):
            energy *= .39
        emit = np.ones_like(paint)
        emit[:, 0] = energy
        emit[:, 1] = energy * (.038 + .156*heat**2)
        emit[:, 2] = energy * (.011 + .015*heat**2)
        # Phase in turns, with a short lag along the channels.
        emit[:, 3] = (angle+6.)/360. + leaf*.049
        field = mesh.color_attributes.new(name='S2_Thermal', type='FLOAT_COLOR', domain='POINT')
        field.data.foreach_set('color', emit.ravel())
        mesh.update()

    for finish in ('mica', 'china', 'aged', 'spare', 'EMIT_furnace',
                   'EMIT_refractory', 'EMIT_inlet'):
        mat = bpy.data.materials.get('RING_' + finish)
        if not mat:
            continue
        mat.cycles.emission_sampling = 'NONE'
        nt = mat.node_tree
        bsdf = nt.nodes['Principled BSDF']
        power = bsdf.inputs['Emission Strength']
        field = nt.nodes.new('ShaderNodeAttribute')
        field.attribute_name = 'S2_Thermal'
        field.location = (-1580, -1650)

        def calc(op, x, a, b=None, c=None):
            n = nt.nodes.new('ShaderNodeMath')
            n.operation = op
            n.location = (x, -1650)
            for port, val in zip(n.inputs, (a, b, c)):
                if isinstance(val, (float, int)):
                    port.default_value = val
                elif val is not None:
                    nt.links.new(val, port)
            return n.outputs[0]

        clock = nt.nodes.new('ShaderNodeValue')
        clock.location = (-1550, -1920)
        clock.label = 'Manifold load'
        for f in (-4, 150):
            clock.outputs[0].default_value = _phase(f) + radians(6)
            clock.outputs[0].keyframe_insert('default_value', frame=f)
        _linear(nt)
        offset = calc('MULTIPLY_ADD', -1330, field.outputs['Alpha'], -tau, clock.outputs[0])
        wave = calc('COSINE', -1140, offset)
        if finish.startswith('EMIT_'):
            gain = calc('MULTIPLY_ADD', -950, wave, .51, 1.22)
            source = power.links[0].from_socket if power.is_linked else power.default_value
        else:
            nt.links.new(field.outputs['Color'], bsdf.inputs['Emission Color'])
            gain = calc('MULTIPLY_ADD', -950, wave, 1.33, 1.82)
            # Reuse the two scales of variation in the coating. Stronger
            # transfer at the bonded ribs, cooler patches where contact is poor.
            ribs = next(n for n in nt.nodes if n.type == 'MATH' and n.operation == 'SINE')
            grain = [n for n in nt.nodes if n.type == 'TEX_NOISE']
            fine = max(grain, key=lambda n: n.inputs['Scale'].default_value)
            wide = min(grain, key=lambda n: n.inputs['Scale'].default_value)
            skin = calc('MULTIPLY_ADD', -1600, wide.outputs['Fac'], .86, .31)
            skin.node.location.y = -2120
            speck = calc('MULTIPLY_ADD', -1370, fine.outputs['Fac'], .52, skin)
            speck.node.location.y = -2120
            source = calc('MULTIPLY_ADD', -759, ribs.outputs[0], .158, speck)
        nt.links.new(calc('MULTIPLY', -550, source, gain), power)


def _tracking():
    # Keep the feed and its yoke together, preserving the acquisition settle.
    for name, scale in (('Azimuth_bearing', 1.48), ('Parked_bearing', 2.9)):
        pivot = bpy.data.objects.get('ARRAY_' + name)
        if not pivot or not pivot.animation_data:
            continue
        for fc in pivot.animation_data.action.fcurves:
            if fc.data_path != 'rotation_euler' or fc.array_index != 2:
                continue
            centre = fc.evaluate(72)
            for pt in fc.keyframe_points:
                pt.co.y = centre + (pt.co.y - centre)*scale
            fc.update()


def _bow():
    # A section of amber film on the forward jacket. Keep its existing
    # wrinkles, tied seams and repairs, with a silver edge at the hatch.
    mat = bpy.data.materials.get('HAB_sunlit')
    if mat and mat.use_nodes:
        nt = mat.node_tree
        b = nt.nodes['Principled BSDF']
        base_color = b.inputs['Base Color']
        tint = nt.nodes.new('ShaderNodeMixRGB')
        tint.blend_type = 'MULTIPLY'
        tint.inputs[0].default_value = 1.
        tint.inputs[2].default_value = (1.95, 1.19, .52, 1.)
        tint.location = (-270, -930)
        nt.links.new(base_color.links[0].from_socket, tint.inputs[1])
        nt.links.new(tint.outputs[0], base_color)
        b.inputs['Metallic'].default_value = .38
    # Only increase the gain on the existing stellar map, behind the lens.
    for node in base.BH['world'].node_tree.nodes:
        if node.type == 'TEX_ENVIRONMENT' and node.image and 'stars' in node.image.name:
            for link in node.outputs['Color'].links:
                scale = link.to_node
                if scale.type == 'VECT_MATH' and scale.operation == 'SCALE':
                    scale.inputs['Scale'].default_value *= 1.47


def apply():
    scene = bpy.context.scene
    _camera(scene)
    _disc_key(scene)
    _reflection(scene)
    _practicals(scene)
    _trim()
    _thermal_skin()
    _tracking()
    _bow()
    if scene.use_nodes:
        glow = scene.node_tree.nodes.get('FILM_lens_halation')
        if glow:
            glow.inputs['Strength'].default_value = .64
            glow.inputs['Threshold'].default_value = .51
            glow.inputs['Size'].default_value = .82
    scene.view_settings.exposure = .44
    cap = scene.cycles.samples
    filmlook.quality(scene, 'medium', threshold=.04)
    scene.cycles.samples = cap
    filmlook.motion_blur(scene, shutter=.285)
    scene.frame_set(1)
