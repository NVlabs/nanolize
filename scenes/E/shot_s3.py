"""S3 • One summit, then the next. Port mount ahead of the wing."""
import bpy

import base
import filmlook


def _mount(cam):
    # The pan head sits just clear of the windows. The two turrets are
    # about 27 and 48 km out. Keep the glass fixed throughout the pass.
    cam.animation_data_clear()
    d = cam.data
    d.animation_data_clear()
    cam.parent = None
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    cam.location = base.world((17.5, -1.472, .41))
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width = 36.
    d.clip_start = .02
    d.clip_end = max(1.2e6, d.clip_end)
    d.shift_x = d.shift_y = 0.
    d.lens = 76.
    d.dof.focus_object = None
    d.dof.focus_distance = 26500.
    d.dof.aperture_blades = 8
    filmlook.dof(cam, 'medium', fstop=5.6)

    # At the head, follow a little of the far tip's travel. Catch some
    # more of the near head's faster sweep as it crosses. The movement
    # runs through both cuts, including either side of the shutter.
    for f in range(-5, 133, 3):
        t = (f - 1) / 125.
        follow = t*t*(3. - 2.*t)
        aft = 27.60 + 2.14*t + .44*t*t
        down = 12.68 - .21*t + .51*follow
        cam.rotation_euler = base.aim(aft, down)
        cam.keyframe_insert('rotation_euler', frame=f)
    for fc in cam.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
        fc.extrapolation = 'LINEAR'
        fc.update()
        # Minute give in the mount on pitch and yaw.
        if fc.array_index in (0, 2):
            for period, amount in ((29., .00033), (6.8, .000078)):
                n = fc.modifiers.new('NOISE')
                n.scale = period
                n.strength = amount
                n.phase = 394.3 + period * 5 + fc.array_index * 83.
                n.depth = 1


def _colours(socket, gains):
    if not socket.is_linked and socket.type in {'VECTOR', 'RGBA'}:
        for i, gain in enumerate(gains):
            socket.default_value[i] *= gain


def _return(tree, source, name, gain, bias=0.):
    """Balance a scalar contribution to the pre-integrated sky light."""
    n = tree.nodes.get(source)
    if not n or not n.outputs or not n.outputs[0].is_linked:
        return
    consumers = [ln.to_socket for ln in n.outputs[0].links]
    trim = tree.nodes.new('ShaderNodeMath')
    trim.operation = 'MULTIPLY_ADD'
    trim.name = trim.label = 'S3_' + name
    trim.location = (n.location_absolute.x + 200, n.location_absolute.y + 265)
    tree.links.new(n.outputs[0], trim.inputs[0])
    trim.inputs[1].default_value = gain
    trim.inputs[2].default_value = bias
    for dst in consumers:
        tree.links.new(trim.outputs[0], dst)


def _slant_light(tree):
    # The long sightline high in frame still sees light returned from
    # dust beyond the two summits. Its warmth dies with the high air.
    lamp = next((n for n in tree.nodes if n.type == 'EMISSION' and
                 n.name == 'Near air'), None)
    field = next((n for n in tree.nodes if n.type == 'GROUP' and n.node_tree
                  and n.node_tree.name == 'E_Field'), None)
    if not lamp or not field or not lamp.inputs[0].is_linked:
        return
    f = field.outputs
    if not all(k in f for k in ('Distance', 'Partial', 'Range')):
        return
    source = lamp.inputs[0].links[0].from_socket
    x = lamp.location_absolute.x
    y = min(n.location_absolute.y for n in tree.nodes) - 600

    def node(kind, name, col, row, *inputs):
        n = tree.nodes.new('ShaderNode' + kind)
        n.name = n.label = 'S3_' + name
        n.location = (x + 255*col, y - 410*row)
        for inp, v in zip(n.inputs, inputs):
            if isinstance(v, bpy.types.NodeSocket):
                tree.links.new(v, inp)
            else:
                inp.default_value = v
        return n

    def ramp(name, row, factor, lo, hi):
        n = node('MapRange', name, -4, row, factor, lo, hi)
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        return n.outputs[0]

    sunward = ramp('Clear of shadow', 0, f['Distance'], -4100., 19500.)
    side = node('MixRGB', 'Across the desert', -3, 0, sunward,
                (.56, .83, 1.14, 1.), (1.78, 1.23, .76, 1.)).outputs[0]
    early = ramp('High daylight', 1, f['Partial'], .353, .409)
    far = node('MixRGB', 'Light in high dust', -3, 1, early,
               (.68, .86, 1.06, 1.), (3.66, 3.42, 2.79, 1.)).outputs[0]
    long_path = ramp('Slant range', 2, f['Range'], 58500., 129000.)
    veil = node('MixRGB', 'Long return', -2, 0, long_path, side, far).outputs[0]
    # Reddish scattered light from dust peaks where the blue skylight
    # meets the last warm light from the east.
    edge = node('Math', 'Sky above shadow', -2, 2, 1., sunward)
    edge.operation = 'SUBTRACT'
    band = node('Math', 'Red shoulder', -1, 2, edge.outputs[0], sunward)
    band.operation = 'MULTIPLY'
    light = node('VectorMath', 'Radiance', -1, 0)
    light.operation = 'MULTIPLY'
    tree.links.new(source, light.inputs[0])
    tree.links.new(veil, light.inputs[1])
    streaks = tree.nodes.get('Dust scoured from flats')
    weight = band.outputs[0]
    if streaks:
        texture = node('MapRange', 'Column of red dust', -2, 3,
                       streaks.outputs[0], .25, .78, .25, 1.64)
        texture.interpolation_type = 'SMOOTHSTEP'
        stripe = node('Math', 'Transmission', -1, 3, weight, texture.outputs[0])
        stripe.operation = 'MULTIPLY'
        weight = stripe.outputs[0]
    rose = node('MixRGB', 'Dust at grazing incidence', 0, 1, weight,
                light.outputs[0], (.083, .016, .031, 1.))
    rose.blend_type = 'ADD'
    tree.links.new(rose.outputs[0], lamp.inputs[0])
    dust = tree.nodes.get('LOOK_Suspended mineral')
    if dust and dust.type == 'MIX_RGB':
        _colours(dust.inputs[1], (1.45, 1.76, 1.91))
        _colours(dust.inputs[2], (1.82, 2.04, 2.13))


def _slate(tree, ivory):
    # The warm component falls first. A weaker and bluer scatter from
    # the open sky still lights the exposed folds inside the penumbra.
    field = next((n for n in tree.nodes if n.type == 'GROUP' and n.node_tree
                  and n.node_tree.name == 'E_Field'), None)
    original = ivory.inputs[0]
    if not field or 'Crown' not in field.outputs or original.is_linked:
        return
    tint = tuple(original.default_value)
    x, y = ivory.location_absolute
    mix = tree.nodes.new('ShaderNodeMixRGB')
    mix.name = mix.label = 'S3_Ivory to slate'
    mix.location = (x - 225, y + 350)
    scale = tree.nodes.new('ShaderNodeMapRange')
    scale.name = scale.label = 'S3_Direct fraction'
    scale.location = (x - 465, y + 400)
    scale.interpolation_type = 'SMOOTHERSTEP'
    scale.inputs[1].default_value = .072
    scale.inputs[2].default_value = .53
    tree.links.new(field.outputs['Crown'], scale.inputs[0])
    tree.links.new(scale.outputs[0], mix.inputs[0])
    mix.inputs[1].default_value = (.38*tint[0], .72*tint[1], 1.17*tint[2], 1.)
    # Bars 30 and 31. Only the direct term cools away. The shadow still
    # reaches each individual lobe through the common Crown factor.
    for f, gain in ((1, (1., 1., 1.)), (57, (1., 1., 1.)),
                    (85, (.88, .91, 1.)), (127, (.12, .24, .52))):
        mix.inputs[2].default_value = (*[a*b for a, b in zip(tint, gain)], 1.)
        mix.inputs[2].keyframe_insert('default_value', frame=f)
    tree.links.new(mix.outputs[0], original)


def _air(sc):
    # The weather shaders integrate light over km. Balance their sources
    # in the existing E_Field, retaining the common Sun and moving filter.
    sc.view_settings.exposure -= .06
    for mat in bpy.data.materials:
        region, sep, _ = mat.name.partition('_EMIT_')
        if not sep or not mat.use_nodes:
            continue
        t = mat.node_tree
        if region == 'LAND':
            _slant_light(t)
            # The fine sand is below resolution through 50–150 km of dust.
            for n in t.nodes:
                if n.type == 'TEX_NOISE' and n.label not in {'Long slant through dust', 'Dust scoured from flats'}:
                    n.inputs['Detail'].default_value = 1.5
        elif region == 'TOWERS':
            for n in list(t.nodes):
                if n.type == 'VECT_MATH' and n.operation == 'SCALE':
                    if n.label == 'Ivory shoulder':
                        _colours(n.inputs[0], (2.66, 2.10, 1.49))
                        _slate(t, n)
                    elif n.label == 'Diffuse skylight':
                        _colours(n.inputs[0], (.88, 1.003, 1.04))
                if n.label == 'Remaining daylight':
                    n.inputs[1].default_value = 1.49
                if n.type == 'TEX_NOISE':
                    fine = n.inputs['Scale'].default_value > .01
                    n.inputs['Scale'].default_value = .020 if fine else .0049
                    n.inputs['Roughness'].default_value = .59
                    n.inputs['Detail'].default_value = 1.78 if fine else 1.
        elif region == 'DISTANT':
            # Distant lobes get more of the colour of the intervening air.
            # Their east-facing tip can still catch the last direct light.
            _upper_light(t)
            _return(t, 'DISTANT_Dust in sightline', 'Air above the dust', .84, .16)
            _balance(t, region, (.84, .92, 1.09))
            for n in t.nodes:
                if n.name.startswith('LOOK_DISTANT radiance'):
                    rgb = n.inputs[1]
                    rgb.keyframe_insert('default_value', frame=84)
                    _colours(rgb, (1.09, 1.14, 1.16))
                    rgb.keyframe_insert('default_value', frame=131)
                if n.type in {'TEX_NOISE', 'TEX_VORONOI'} and not n.inputs['Scale'].is_linked:
                    if .005 < n.inputs['Scale'].default_value < .02:
                        n.inputs['Scale'].default_value *= .80
            _sky_in_folds(t)
        elif region == 'BANKS':
            # Pick out the small ridge that passes left at the foot of
            # frame, with only a quiet return in the folds below it.
            for n in t.nodes:
                if n.type == 'MIX_RGB' and n.inputs[0].is_linked and not n.inputs[1].is_linked:
                    if n.inputs[0].links[0].from_socket.name == 'Sky' and n.inputs[2].is_linked:
                        n.inputs[1].default_value = (.020, .031, .056, 1.)
                if n.type != 'EMISSION' or not n.inputs[0].is_linked:
                    continue
                src = n.inputs[0].links[0].from_node
                if src.type != 'VECT_MATH' or not src.name.startswith('LOOK_BANKS radiance'):
                    continue
                gain = (2.01, 2.04, 2.08) if n.label == 'Skylight in suspension' else (1.16, 1.27, 1.34)
                _colours(src.inputs[1], gain)
            _sky_in_folds(t)
        elif region == 'LIFE':
            _balance(t, region, (1.156, 1.136, 1.185))


def _balance(tree, region, gains):
    for n in tree.nodes:
        if n.type == 'VECT_MATH' and n.name.startswith('LOOK_' + region + ' radiance'):
            _colours(n.inputs[1], gains)


def _sky_in_folds(t):
    # At this point almost all of the light in a deep fold is from
    # the sky. Use the integrated daylight and skylight on the meshes
    # and leave the umbra-filtered cast on the ground.
    for n in t.nodes:
        if n.type == 'BSDF_DIFFUSE':
            for ln in list(n.outputs[0].links):
                t.links.remove(ln)


def _upper_light(t):
    # The eastern spur sees light above the dust. Keep a dark skirt
    # behind the top of the overtaking column.
    _return(t, 'DISTANT_Sky reaching crest', 'Last light on crest', 4.)
    height = next(n for n in t.nodes if n.type == 'ATTRIBUTE'
                  and n.attribute_name == 'DISTANT_Height')
    strength = t.nodes['S3_Last light on crest']
    n = t.nodes.new('ShaderNodeMapRange')
    n.name = n.label = 'S3_High shoulder'
    n.location = strength.location.x - 255, strength.location.y + 405
    n.interpolation_type = 'SMOOTHSTEP'
    t.links.new(height.outputs['Fac'], n.inputs[0])
    for i, v in enumerate((.25, .72, .33, 4.25), 1):
        n.inputs[i].default_value = v
    t.links.new(n.outputs[0], strength.inputs[1])
    for link in t.nodes['DISTANT_Ivory to slate'].outputs[0].links:
        tint = link.to_node
        if tint.type == 'MIX_RGB':
            tint.inputs[1].default_value = (.84, .79, .77, 1.)
            tint.inputs[2].default_value = (1.18, .88, .58, 1.)


def _shoulders():
    # The rising cap and the lower, trailing shelf share a condensation
    # level. Give the near crest a little more height above the shelf.
    near = bpy.data.objects.get('TOWERS_NEAR')
    if near:
        near.scale = (1.085, 1., 1.10)
        near.rotation_euler.y = -.073
        near.location.z += 295.
    # Three western banks and a faint return in the east. Keep
    # the holes well open over the bare sand. Reuse the baked columns,
    # each lit at its own position through the existing moving field.
    # Rotate each bank into its baked viewing sector at mid pass.
    for idx, x, y, top, size, angle in (
            (12, -56800., 50900., 4580., (.96, .92, .99), 1.34),
            (2, -51100., 48900., 4510., (.92, .85, .79), -.35),
            (7, -47300., 45000., 4750., (1.09, .98, 1.11), .48),
            (11, -39500., 80900., 4480., (1.73, 1.24, .87), .76)):
        source = bpy.data.objects.get('BANKS_%02d_Bank' % idx)
        if source is None:
            continue
        cloud = source.copy()
        cloud.name = 'BANKS_Scattered shelf %02d' % idx
        bpy.data.collections['BANKS'].objects.link(cloud)
        cloud.scale = size
        cloud.rotation_euler.z = angle
        cloud.location = base.geo(x, y, top - max(c[2] for c in cloud.bound_box)*size[2])

    # Ice spilling from the near head. This is a physical extension of
    # the volume, where the condensate thins to long translucent fibres.
    # Retain the wind, shear and rolling edge of the existing ice layer.
    if not near or 'MOTION_EMIT_Ice' not in bpy.data.materials:
        return
    ice = bpy.data.materials['MOTION_EMIT_Ice'].copy()
    ice.name = 'TOWERS_EMIT_Cap ice'
    for node in ice.node_tree.nodes:
        if node.label == 'Slant column':
            node.inputs[3].default_value = .85
        if node.type == 'EMISSION':
            light = node.inputs[0].links[0].from_node
            light.inputs[1].default_value = (.158, .167, .195)
    for idx, x, y, h, sx, sy in (
            (2, -35350., 27600., 9410., .90, .84),
            (8, -35500., 26600., 8750., .58, .91),
            (7, -35600., 24700., 7870., 1.05, .84)):
        source = bpy.data.objects['MOTION_Fallstreak.%02d' % idx]
        thread = source.copy()
        thread.name = 'TOWERS_Ice from crown %02d' % idx
        bpy.data.collections['TOWERS'].objects.link(thread)
        thread.scale = (sx, sy, .72)
        thread.material_slots[0].link = 'OBJECT'
        thread.material_slots[0].material = ice
        thread.delta_location = base.geo(x, y, h) - source.location


def apply():
    sc = bpy.context.scene
    _mount(sc.camera)
    _air(sc)
    _shoulders()
    if sc.node_tree and 'FILM_lens_grain' in sc.node_tree.nodes:
        # Retain the time-varying grain, at 1.4% over these long smooth paths.
        sc.node_tree.nodes['FILM_lens_grain'].inputs[0].default_value = .56
    cap = sc.cycles.samples
    filmlook.quality(sc, 'medium', threshold=.018)
    sc.cycles.samples = cap
    sc.cycles.adaptive_min_samples = 12
    filmlook.motion_blur(sc, .5)
    sc.frame_set(sc.frame_current)
