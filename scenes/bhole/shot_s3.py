"""Sounding, S3. The widening interval between two circles."""
import math

import bpy
from mathutils import Quaternion, Vector

import base
import craft
import filmlook


# Frame, eye, aim, bank in degrees, focus in metres. Bank into the push
# to keep the winding drum and its pointer together.
_TRACK = (
    (1,   (-36.19, 1.36, 2.26), (-39.7671, 15.0465, -.6101), 19.7, 9.15),
    (108, (-36.44, 2.16, 2.225), (-40.6526, 16.5778, -1.4896), 23.3, 9.35),
)


def _coast(block):
    """Ease gently while carrying 53 percent of mean speed across both cuts."""
    for curve in block.animation_data.action.fcurves:
        a, b = curve.keyframe_points
        delta = (b.co - a.co) / 3
        delta.y *= .53
        for key in (a, b):
            key.interpolation = 'BEZIER'
            key.handle_left_type = key.handle_right_type = 'FREE'
            key.handle_left = key.co - delta
            key.handle_right = key.co + delta
        curve.update()


def _track(cam):
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    data.lens = 59.
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.dof.focus_object = None
    data.dof.aperture_blades = 9
    for f, eye, aim, roll, focus in _TRACK:
        cam.location = eye
        view = (Vector(aim) - Vector(eye)).to_track_quat('-Z', 'Y')
        bank = Quaternion((0, 0, 1), math.radians(roll))
        cam.rotation_euler = (view @ bank).to_euler()
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        data.dof.focus_distance = focus
        data.keyframe_insert('dof.focus_distance', frame=f)
    _coast(cam)
    _coast(data)
    filmlook.dof(cam, 'medium', fstop=8.)


def _tension():
    """Scale the two existing transverse modes together. Their envelopes
    vanish at the guide and socket. Keep the original length and phase.
    """
    line = bpy.data.objects.get('PROBE_Free braid')
    if not line or not line.data.shape_keys:
        return
    keys = line.data.shape_keys
    modes = [keys.key_blocks.get('PROBE_' + n) for n in ('Sine', 'Cosine')]
    if not all(modes) or not keys.animation_data or not keys.animation_data.action:
        return

    import region_probe
    amplitude = getattr(region_probe, 'BOW', 0.)
    if not 0 < amplitude < .075:
        return
    gain = min(.075 / amplitude, 2.2)

    def amplify(fc, origin):
        for key in fc.keyframe_points:
            for xy in (key.co, key.handle_left, key.handle_right):
                xy.y = origin + gain * (xy.y - origin)
        fc.update()

    for mode in modes:
        mode.slider_min, mode.slider_max = -gain, gain
        for fc in keys.animation_data.action.fcurves:
            if fc.data_path == mode.path_from_id('value'):
                amplify(fc, 0.)

    # Follow the braid with each small tape sleeve. Scale the transverse
    # position and the small angles of its shortest-arc quaternion from +Y.
    for ob in bpy.data.objects:
        if not ob.name.startswith('PROBE_Jacket binding '):
            continue
        if not ob.animation_data or not ob.animation_data.action:
            continue
        for fc in ob.animation_data.action.fcurves:
            if fc.data_path == 'location' and fc.array_index in (0, 2):
                amplify(fc, line.location[fc.array_index])
            if fc.data_path == 'rotation_quaternion' and fc.array_index in (1, 3):
                amplify(fc, 0.)


def _sheath():
    """A short moving reflection in the bright strand of the braid.
    Its V runs from the socket towards the guide, including during payout.
    """
    mat = bpy.data.materials.get('PROBE_Aramid')
    if not mat:
        return
    nt = mat.node_tree
    bs = craft.principled(mat)
    v = next(n for n in nt.nodes if n.type == 'SEPXYZ').outputs[1]
    peak = nt.nodes.new('ShaderNodeMath')
    peak.operation = 'SUBTRACT'
    nt.links.new(v, peak.inputs[0])
    for f, centre in ((-9, -.12), (29, .195), (62, .55), (114, 1.11)):
        peak.inputs[1].default_value = centre
        peak.inputs[1].keyframe_insert('default_value', frame=f)
    dist = craft._math(nt, 'ABSOLUTE', peak.outputs[0])
    band = nt.nodes.new('ShaderNodeMapRange')
    band.interpolation_type = 'SMOOTHSTEP'
    nt.links.new(dist, band.inputs[0])
    for i, value in enumerate((0., .088, 6.5, .23), 1):
        band.inputs[i].default_value = value
    tracer = craft._source(nt, bs.inputs['Base Color'])
    tint = nt.nodes.new('ShaderNodeVectorMath')
    tint.operation = 'MULTIPLY'
    tint.inputs[1].default_value = (1., .68, .40)
    nt.links.new(tracer, tint.inputs[0])
    nt.links.new(tint.outputs[0], bs.inputs['Emission Color'])
    nt.links.new(band.outputs[0], bs.inputs['Emission Strength'])
    mat.cycles.emission_sampling = 'NONE'


def _enamel():
    """Bring out the existing panel-edge primer and heat stains.
    Reuse the noise fields and abrasion masks in the conductive finish.
    """
    for name, tint in (('Cool', (.89, .97, 1.04)), ('Porcelain', (1., .945, .89)),
                       ('Aged', (.92, .86, .79))):
        mat = bpy.data.materials.get('PROBE_' + name)
        if not mat:
            continue
        nt = mat.node_tree
        bs = craft.principled(mat)
        fields = sorted((n for n in nt.nodes if n.type == 'TEX_NOISE'),
                        key=lambda n: n.inputs['Scale'].default_value)
        if len(fields) != 3:
            continue
        broad, medium, grain = [n.outputs[0] for n in fields]
        paint = craft._source(nt, bs.inputs['Base Color'])
        rough = craft._source(nt, bs.inputs['Roughness'], 'VALUE')
        # The original finish polishes the cut edges and the seal print.
        edge = rough.node.inputs[1].links[0].from_socket
        def op(kind, a, b, clamp=False):
            return craft._math(nt, kind, a, b, clamp=clamp)
        patch = op('MULTIPLY', op('SUBTRACT', .485, medium), 3.15, True)
        bleach = op('MULTIPLY', op('SUBTRACT', .52, broad), 1.9, True)
        worn = op('MULTIPLY', patch, op('ADD', .144, bleach))
        pits = op('MULTIPLY', op('SUBTRACT', .337, grain), 6., True)
        worn = op('ADD', worn, op('MULTIPLY', pits, .48))
        mask = op('ADD', worn, op('MULTIPLY', edge, 3.75), True)
        under = craft._mix_color(nt, mask, paint, (.114, .073, .048))
        panel = nt.nodes.new('ShaderNodeVectorMath')
        panel.operation = 'MULTIPLY'
        nt.links.new(under, panel.inputs[0])
        panel.inputs[1].default_value = tint
        nt.links.new(panel.outputs[0], bs.inputs['Base Color'])
        dry = op('MULTIPLY', op('SUBTRACT', patch, .23), .24)
        nt.links.new(op('SUBTRACT', op('ADD', rough, dry), edge, True),
                     bs.inputs['Roughness'])
        bump = next(n for n in nt.nodes if n.type == 'BUMP')
        bump.inputs['Distance'].default_value = .0058


def _index():
    """Distinguish the hand-painted rotating datum and the hose collars."""
    for part, slot, rgb in (
        ('Drum_and_index', 'ivory', (.92, .16, .026)),
        ('Flex_lead_1', 'old_enamel', (.078, .365, .237)),
        ('Flex_lead_2', 'guide', (.53, .067, .042)),
        ('Flex_lead_3', 'foil', (.45, .172, .081)),
        ('Split_stay_1', 'ivory', (.38, .344, .279)),
        ('Split_stay_1', 'cold_plate', (.47, .524, .572)),
    ):
        obj = bpy.data.objects.get('REEL_' + part)
        if not obj:
            continue
        src = obj.material_slots.get('REEL_' + slot)
        if not src:
            continue
        mat = src.material.copy()
        mat.name = 'S3_' + part + '_' + slot
        src.material = mat
        for n in mat.node_tree.nodes:
            if n.type == 'RGB':
                n.outputs[0].default_value = (*rgb, 1.)
        bs = craft.principled(mat)
        bs.inputs['Metallic'].default_value = .17 if slot != 'foil' else .53
        if part == 'Drum_and_index':
            # Retroreflective witness under the service lamp.
            bs.inputs['Emission Color'].default_value = (*rgb, 1.)
            bs.inputs['Emission Strength'].default_value = .25
            mat.cycles.emission_sampling = 'NONE'


def _sky():
    # Retain the three lensed crossings and their original velocities.
    # More small-scale power in the fine streaks, shorter clumps within them.
    nt = base.BH['world'].node_tree
    for n in nt.nodes:
        if n.type == 'TEX_NOISE':
            if n.inputs['Detail'].default_value > 5:
                n.inputs['Roughness'].default_value = .72
            else:
                n.inputs['Scale'].default_value = 2.25
                n.inputs['Roughness'].default_value = .71
        elif n.type == 'TEX_ENVIRONMENT':
            for link in n.outputs['Color'].links:
                gain = link.to_node
                if gain.type == 'VECT_MATH' and gain.operation == 'SCALE':
                    gain.inputs['Scale'].default_value *= 1.24


def _pilot(scene):
    """Return some amber light from the blinking lens to its metal seat."""
    pilot = bpy.data.objects.get('PROBE_Amber pilot')
    if not pilot or not pilot.parent:
        return
    if any(o.type == 'LIGHT' and o.name.startswith('PROBE_LAMP_') for o in scene.objects):
        return
    import region_probe
    if not all(hasattr(region_probe, n) for n in ('PERIOD', 'PULSE_ZERO', 'normal')):
        return
    lamp = bpy.data.lights.new('S3_Pilot', 'POINT')
    lamp.shadow_soft_size = .015
    lamp.cycles.max_bounces = 1
    lamp.color = (1., .125, .019)
    obj = bpy.data.objects.new(lamp.name, lamp)
    scene.collection.objects.link(obj)
    obj.parent = pilot.parent
    obj.location = region_probe.normal(53, -49) * (base.PROBE_R + .044)
    for f in range(-2, 113, 2):
        t = (f - region_probe.PULSE_ZERO) / scene.render.fps
        lamp.energy = .085 * (.5 + .5 * math.cos(math.tau * t / region_probe.PERIOD)) ** 5
        lamp.keyframe_insert('energy', frame=f)


def _strip(scene, name, pos, target, size, watts, rgb, spread=125):
    lamp = bpy.data.lights.new('S3_' + name, 'AREA')
    lamp.shape = 'RECTANGLE'
    lamp.size, lamp.size_y = size
    lamp.energy = watts
    lamp.color = rgb
    lamp.spread = math.radians(spread)
    lamp.cycles.max_bounces = 1
    obj = bpy.data.objects.new(lamp.name, lamp)
    scene.collection.objects.link(obj)
    obj.location = pos
    obj.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()


def _lights(scene):
    # Keep the common key and its measured motion. The grazing strip models
    # the warm angular extent of the far wing on the rim of the moving probe.
    scene.view_settings.exposure -= .07
    base.BH['nodes']['strength'].outputs[0].default_value *= .76
    _strip(scene, 'Wing', (-34.9, 25.5, 3.35), (-39, 16.25, 0),
           (2.45, .51), 6200, (1., .555, .282), 180)

    # Cold service light from the dorsal truss, spill from the searchlight
    # toward the damper, and light returned by the white stay above the wheel.
    _strip(scene, 'Service_return', (-31.75, -4.25, 2.35), (-39, 6.65, 0),
           (1.58, .49), 215, (.65, .765, 1.))
    _strip(scene, 'Guide', (-38.34, 7.36, .19), (-38.96, 7.39, .03),
           (.08, .044), .89, (.73, .9, 1.), 76)
    _strip(scene, 'Stay', (-38.67, 7.08, .68), (-39, 6.61, .178),
           (.289, .043), .31, (.77, 1., .95), 104)
    _pilot(scene)

    # Follow the upper shell down to the tow socket with the inspection beam.
    spot = bpy.data.objects.get('REEL_LAMP_P01')
    if not spot or spot.type != 'LIGHT':
        return
    lamp = spot.data
    lamp.spot_size = math.radians(11.)
    lamp.spot_blend = .80
    lamp.exposure += .21 + math.log2(.48)
    spot.rotation_euler = (Vector((-38.82, 15.65, .095)) - spot.location).to_track_quat('-Z','Y').to_euler()
    hood = lamp.node_tree.nodes.get('LOOK_eyelid') if lamp.use_nodes else None
    if hood:
        for f, limits in ((-8,  (.002, .036, .39, 4.36)),
                          (24,  (-.004, .031, .38, 4.11)),
                          (78,  (-.032, -.003, .29, 3.82)),
                          (119, (-.039, -.01, .31, 3.56))):
            for i, value in enumerate(limits, 1):
                hood.inputs[i].default_value = value
                hood.inputs[i].keyframe_insert('default_value', frame=f)


def apply():
    scene = bpy.context.scene
    _track(scene.camera)
    # Set the starting roll phase to keep the short pickup clear of the line.
    swivel = bpy.data.objects.get('PROBE_Swivel')
    if swivel:
        for f, angle in ((1, -17.), (108, -11.)):
            swivel.delta_rotation_euler[1] = math.radians(angle)
            swivel.keyframe_insert('delta_rotation_euler', index=1, frame=f)
    _tension()
    _sheath()
    _enamel()
    _index()
    _sky()
    _lights(scene)
    filmlook.motion_blur(scene, shutter=.306)
    # Keep the production sample cap. The CPU lens layer belongs to look.py.
    samples = scene.cycles.samples
    filmlook.quality(scene, 'medium', threshold=.042)
    scene.cycles.samples = samples
    scene.frame_set(scene.frame_start)
