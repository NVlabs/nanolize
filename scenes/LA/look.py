"""The last connections | L1. One east sun, open shore, high thin veil."""
import random

import bpy
import base
import shared as s

# Pad 39A is on daylight power. Store nominal values for the shot crew,
# and leave the actual bulbs off as specified for the launch.
_FIXTURES = (
    (('POLE', 'FLOOD', 'MAST'), 3000),
    (('FLUOR', 'STRIP', 'TUBE'), 4100),
    (('WORK', 'BULB', 'INCAND'), 2900),
    (('CABIN', 'ROOM', 'WINDOW'), 3200),
)
_PAD_DEFAULT = {'CAPE': 3200, 'TOWER': 3000, 'MOUND': 3000, 'LAUNCH': 3000}


def _rating(name):
    package, _, tag = name.upper().split('_', 2)
    rng = random.Random('LC39A/1969/' + package + '/' + tag)
    nominal = next((t for words, t in _FIXTURES if any(w in tag for w in words)),
                   _PAD_DEFAULT.get(package, 3000))
    kelvin = nominal + rng.randint(-300, 300)
    gap = (kelvin - 3000) * .0002
    return kelvin, rng.uniform(2/3, 4/3), (1., .44+gap, .16+.96*gap)


def _day_switch(scene):
    for obj in scene.objects:
        if obj.type != 'LIGHT' or '_LAMP_' not in obj.name:
            continue
        temp, factor, colour = _rating(obj.name)
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        obj.data.color = colour
        if 'LOOK_nominal_W' not in obj:
            obj['LOOK_nominal_W'] = obj.data.energy * factor
        obj['LOOK_K'] = temp
        obj['LOOK_gain'] = factor
        obj.data.energy = 0.
        obj.hide_render = True
    for mat in bpy.data.materials:
        if '_EMIT_' not in mat.name or not mat.use_nodes:
            continue
        temp, factor, colour = _rating(mat.name)
        mat['LOOK_K'] = temp
        mat['LOOK_gain'] = factor
        for node in mat.node_tree.nodes:
            if node.type not in ('BSDF_PRINCIPLED', 'EMISSION'):
                continue
            prefix = '' if node.type == 'EMISSION' else 'Emission '
            strength = node.inputs[prefix + 'Strength']
            tint = node.inputs[prefix + 'Color']
            if not tint.is_linked:
                tint.default_value = (*colour, 1.)
            if 'LOOK_nominal' not in node:
                node['LOOK_nominal'] = strength.default_value * factor
            for link in list(strength.links):
                mat.node_tree.links.remove(link)
            strength.default_value = 0.


def _paths(sc):
    # Preserve the scheduler's sample and time limits. The long paths are
    # for multiple scattering in the LIFE simulations inside the trusses.
    c = sc.cycles
    c.max_bounces = max(12, c.max_bounces)
    c.volume_bounces = max(8, c.volume_bounces)
    c.diffuse_bounces = 3
    c.glossy_bounces = 4
    c.transmission_bounces = 6
    c.transparent_max_bounces = 16
    c.caustics_refractive = c.caustics_reflective = False
    c.sample_clamp_direct = 35.
    c.sample_clamp_indirect = 5.
    c.use_light_tree = True
    c.use_adaptive_sampling = True
    c.adaptive_threshold = .018
    c.adaptive_min_samples = 24
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    if hasattr(c, 'denoising_use_gpu'):
        c.denoising_use_gpu = True


def _coast(sc):
    """Low field of cumulus under the common high veil. Only its diffuse shapes
    survive in the wet air at the horizon. There is no second solar emitter.
    """
    from math import radians, sin, cos
    from mathutils import Vector
    tree = sc.world.node_tree
    link = tree.links.new

    def node(kind, label, x, y):
        q = tree.nodes.new('ShaderNode' + kind)
        q.name = 'LOOK_' + label
        q.label = label
        q.location = x, y
        return q

    def fade(label, source, span, gain, x, y):
        q = node('MapRange', label, x, y)
        q.interpolation_type = 'SMOOTHSTEP'
        link(source, q.inputs[0])
        for port, value in enumerate((*span, *gain), 1):
            q.inputs[port].default_value = value
        return q.outputs[0]

    def mix(label, src, dst, fraction, x, y):
        q = node('MixRGB', label, x, y)
        for i, a in enumerate((fraction, src, dst)):
            if isinstance(a, (int, float, tuple)):
                q.inputs[i].default_value = a
            else:
                link(a, q.inputs[i])
        return q.outputs[0]

    # Branch from morning() before its projection of the photographic
    # map. The two backgrounds in that rig separate the negative from
    # the illumination, which needs to stay considerably brighter.
    xyz = next(n for n in tree.nodes if n.type == 'SEPXYZ')
    rays = xyz.inputs[0].links[0].from_socket
    up = xyz.outputs['Z']
    env = next(n for n in tree.nodes if n.type == 'TEX_ENVIRONMENT')
    env.interpolation = 'Cubic'
    final = next(n for n in tree.nodes if n.type == 'MIX_SHADER')
    printed = final.inputs[2].links[0].from_node
    photo = printed.inputs[0].links[0].from_socket
    sky = tree.nodes['Background']
    light = sky.inputs[0].links[0].from_socket

    def vec(label, op, a, b, x, y):
        q = node('VectorMath', label, x, y)
        q.operation = op
        for i, v in ((0, a), (3 if op == 'SCALE' else 1, b)):
            if isinstance(v, (tuple, float)):
                q.inputs[i].default_value = v
            else:
                link(v, q.inputs[i])
        return q.outputs[0]

    # Intersect a viewing ray with the low marine cloud level. Translate
    # that layer in metres from the first frame, allowing for both camera
    # stations and the time omitted at the cut. Nothing animates the sun.
    sid = base.shot_id()
    observer = Vector(base.MOUNTS[sid])
    reference = Vector(base.MOUNTS['S1'])
    height = base.SEA + 730. - observer.z
    delta = vec('Cloud displacement', 'SCALE', (0., 0., 0.), up, -2125, -1000)
    offset = delta.node.inputs[0]
    for f in (0, base.FRAMES[sid]+1):
        travelled = Vector(base.WIND) * (base.time_at(f, sid) - base.T0['S1'])
        offset.default_value = (observer - reference - travelled) / height
        offset.keyframe_insert('default_value', frame=f)
    action = tree.animation_data.action
    action.name = 'LOOK_175 degrees'
    for fc in action.fcurves:
        if fc.data_path != offset.path_from_id('default_value'):
            continue
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    local = vec('Cloud parallax', 'ADD', rays, delta, -1890, -1000)
    # Gentle, spatially coherent perturbation of the *coordinates* at
    # cloud edges to avoid enlarging individual pixels of the low bank.
    turbul = node('TexNoise', 'Low shear', -1640, -1340)
    link(local, turbul.inputs['Vector'])
    turbul.inputs['Scale'].default_value = 42.
    turbul.inputs['Detail'].default_value = 4.5
    turbul.inputs['Roughness'].default_value = .616
    shear = vec('Centred', 'SUBTRACT', turbul.outputs['Color'], (.5, .5, .5), -1430, -1340)
    shear = vec('Irregular edge', 'SCALE', shear, .016, -1230, -1330)
    local = vec('Broken edges', 'ADD', local, shear, -1070, -1000)
    view = vec('Low perspective', 'ADD', local, (.283, -.222, 0.), -1000, -750)

    # Only the low < 13 degree band is sampled. Align the bright faces with
    # the E sunlight. The scalar bank mask carries no colour from another hour.
    m = node('Mapping', 'Coastal cloud field', -780, -970)
    link(view, m.inputs['Vector'])
    m.inputs['Rotation'].default_value[2] = radians(-66.5)
    m.inputs['Scale'].default_value[2] = 2.47
    cloud = node('TexEnvironment', 'Low cumulus', -540, -970)
    low_sky = __import__('os').environ['C2V_ASSETS']+'/hdri/kloofendal_48d_partly_cloudy_puresky.exr'
    im = bpy.data.images.load(low_sky, check_existing=True)
    im.name = 'LOOK_Coastal cumulus'
    if not im.packed_file:
        im.pack()
    cloud.image = im
    cloud.interpolation = 'Cubic'
    link(m.outputs[0], cloud.inputs[0])
    red = node('SeparateColor', 'Warm facets', -250, -990)
    link(cloud.outputs[0], red.inputs[0])
    lit = fade('Through the veil', red.outputs[0], (.22, .93), (.0, .33), -25, -960)
    band = fade('Low bank', up, (.066, .204), (1., 0.), -25, -1260)
    mod = node('Math', 'Sunlit tops', 175, -965)
    mod.operation = 'MULTIPLY'
    link(lit, mod.inputs[0])
    link(band, mod.inputs[1])
    opaque = mod.outputs[0]
    optical = photo.node.inputs[1].links[0].from_node
    optical.inputs[1].default_value = (.167, .254, .355, 1.)
    optical.inputs[2].default_value = (.056, .108, .21, 1.)
    horizon = fade('Maritime haze', up, (.0, .139), (.765, 0.), 175, -615)

    # More detail in the thin cirrostratus comes from the high-angle
    # filaments of morning's own map. Use only gentle density modulation.
    high = node('Mapping', 'High streaks', -650, -1790)
    link(rays, high.inputs['Vector'])
    high.inputs['Location'].default_value[2] = .71
    high.inputs['Rotation'].default_value[2] = radians(81.)
    high.inputs['Scale'].default_value[2] = 7.2
    silk = node('TexEnvironment', 'Veil structure', -400, -1790)
    silk.interpolation = 'Cubic'
    silk.image = env.image
    link(high.outputs[0], silk.inputs[0])
    layer = fade('Ice crystals', silk.outputs[0], (.72, 2.1), (.0, .255), -120, -1760)
    w = mix('High cloud', photo, (.294, .332, .392, 1.), layer, 160, -1760)
    w = mix('Haze', w, (.211, .264, .325, 1.), horizon, 422, -320)
    w = mix('Distant cloud', w, (.477, .485, .48, 1.), opaque, 662, -330)
    link(w, printed.inputs[0])
    w = mix('Cloud in reflections', light, (1.48, 1.43, 1.38, 1.), opaque, 275, 324)
    strip = fade('Sea haze', up, (.002, .046), (.73, 0.), 507, 603)
    w = mix('Silver horizon', w, (.335, .457, .607, 1.), strip, 504, 311)
    link(w, sky.inputs[0])

    # Forward scatter through the ice above the Cape. Redistribute 21%
    # of the skylight towards a broad region around the actual sun.
    # With the shared map and elevation the cosine^6 integral, weighted
    # by incident horizontal light, is 0.236 of the dome integral.
    az, el = map(radians, base.SUN_ANGLES)
    dot = node('VectorMath', 'Solar angle', -660, 955)
    dot.operation = 'DOT_PRODUCT'
    link(rays, dot.inputs[0])
    dot.inputs[1].default_value = (sin(az)*cos(el), cos(az)*cos(el), sin(el))
    positive = node('Math', 'Forward', -430, 955)
    positive.operation = 'MAXIMUM'
    positive.inputs[1].default_value = 0.
    link(dot.outputs['Value'], positive.inputs[0])
    lobe = node('Math', 'Cirrostratus', -190, 955)
    lobe.operation = 'POWER'
    lobe.inputs[1].default_value = 6.
    link(positive.outputs[0], lobe.inputs[0])
    for target, label, level, gain, y in (
        (sky, 'Illuminance', .79, .21/.236, 1000),
        (printed, 'Apparent brightness', .854, .518, 760),
    ):
        strength = target.inputs['Strength']
        factor = node('Math', label, 120, y)
        factor.operation = 'MULTIPLY_ADD'
        link(lobe.outputs[0], factor.inputs[0])
        factor.inputs[1].default_value = strength.default_value * gain
        factor.inputs[2].default_value = strength.default_value * level
        link(factor.outputs[0], strength)
    printed.location = (892, -155)
    sky.location = (889, 100)
    final.location = (1120, 60)
    tree.nodes.get('World Output').location = (1350, 60)


def _return(label, origin, width, depth, light, colour):
    """One bounce from a horizontal, sunlit patch. Put it just above
    its source, aimed up. Only the real geometry can cast shadows.
    """
    import math
    lamp = bpy.data.lights.new('LOOK_' + label, 'AREA')
    ob = bpy.data.objects.new(lamp.name, lamp)
    base.collection('LOOK').objects.link(ob)
    ob.location = origin
    ob.rotation_euler.x = math.pi
    lamp.shape = 'RECTANGLE'
    lamp.size = width
    lamp.size_y = depth
    lamp.color = colour
    lamp.energy = light * width * depth * math.pi
    lamp.cycles.max_bounces = 1
    lamp.volume_factor = 0.
    return ob


def _reflections():
    # These are daylight reflections, never light fittings. As the carrier
    # swings it sees the alignment station, then the bank of service roofs.
    _return('West apron', (-31., 7., base.APRON+.7), 37., 58., 1.36, (1., .858, .676))
    centre = base.ALIGN_CENTRE
    roof = centre[2] + base.ALIGN_DIMS[2]/2 + .33
    _return('Alignment roof', (*centre[:2], roof), 9.2, 13.2, 12.9, (.957, 1., .867))
    x, y = base.CABINS[0]
    x1, _ = base.CABINS[3]
    _return('Service roofs', ((x+x1)*.5, y, base.GRADE+4.44), 65., 25., 7.5, (.759, .904, 1.))


def _light(sc):
    # base calls shared.morning() at identity. Keep the one sun, matching
    # packed sky, true 83.5 deg bearing, 36.5 deg elevation and 0.525 disc.
    sun = bpy.data.objects[base.SUN].data
    sun.energy = 2.96
    sc.world.cycles.sampling_method = 'MANUAL'
    sc.world.cycles.sample_map_resolution = 512
    if 'LOOK_High streaks' not in sc.world.node_tree.nodes:
        _coast(sc)
        _reflections()


def _backlight(sc, nt, src, x):
    """In the reverse, open the air beyond the pad. One mist pass, zero
    out to the near steel. Filter only that pass to keep bright speckles
    from the VDB in the foreground from showing in the blacks.
    """
    import filmlook
    ms = sc.world.mist_settings
    ms.start, ms.depth, ms.falloff = 26., 1310., 'LINEAR'
    sc.view_layers[0].use_pass_mist = True
    rl = next(n for n in nt.nodes if n.type == 'R_LAYERS')
    sc.render.compositor_denoise_device = 'CPU'
    den = filmlook._new(nt, 'Denoise', 'LOOK_Distance', x, -350)
    den.prefilter = 'NONE'
    den.inputs['HDR'].default_value = False
    nt.links.new(rl.outputs['Mist'], den.inputs['Image'])
    fac = filmlook._math(nt, 'LOOK_Scatter', 'MULTIPLY', den.outputs[0], .239,
                         x = x+205, y = -350)
    air = filmlook._mix(nt, 'LOOK_Sea air', 'MIX', src, (.241, .313, .379, 1.), x=x+420)
    nt.links.new(fac, air.node.inputs[0])
    return air


def _print(sc):
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = 1.485
    sc.render.compositor_device = 'CPU'
    import filmlook
    nt, out, src = filmlook._tree(sc)
    if nt.nodes.get('LOOK.Veil'):
        return
    engineering = base.shot_id() == 'S2'
    if engineering:
        src = _backlight(sc, nt, src, out.location.x)
        out.location.x += 635
    # A slight base density in the negative carries the contour of the
    # rollers in the black truss. Daylight timing keeps the enamel warm.
    w = filmlook._mix(nt, 'LOOK_Daylight', 'MULTIPLY', src,
                      (1.108, 1.045, .918, 1.), x = out.location.x)
    w = filmlook._mix(nt, 'LOOK_Black', 'ADD', w,
                      (.00266, .00295, .00336, 1.), x = out.location.x+205)
    nt.links.new(w, out.inputs[0])
    out.location.x += 415
    filmlook.grade(sc, saturation=1.098, look=None)
    glare = s.film_print('LOOK', scene=sc, engineering=engineering, air_m=0 if engineering else 1000)
    glare.inputs['Threshold'].default_value = 1.40
    if not engineering:
        # Print down the long-path airlight to keep the black launch
        # box distinct from the shadows beneath it. Keep its attenuation.
        air = glare.inputs['Image'].links[0].from_node
        air.inputs[2].default_value = (.014, .018, .028, 1.)


def apply():
    scene = bpy.context.scene
    _day_switch(scene)
    _paths(scene)
    _light(scene)
    _print(scene)
