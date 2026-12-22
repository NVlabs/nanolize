"""Sounding | the white shoulder and the inspection lamps. One exposure for all cuts."""
import math
import random
import bpy
import base
import filmlook
from mathutils import Vector

# Colour temperature, power relative to the installed lamp, filter.
# Package defaults also cover new fixtures and the intermediate proxy set.
_WARM = (1., .98, .94)
_NEUTRAL = (1., 1., 1.)
_LAMPS = {
    'LIFE':  (8650, .93, (.94, .93, 1.)),
    'HAB':   (3230, 1.13, _WARM),
    'SHIELD':(3000, 1.62, (1., .89, 1.)),
    'REEL':  (3450, 1.02, _WARM),
    'RACK':  (3050, 1.66, (1., .90, .93)),
    'PANEL': (9900, 1.18, (.60, .94, 1.)),
}
_KINDS = {
    'POINT': (3550, .97, _WARM),
    'SPOT':  (6120, 1., _NEUTRAL),
    'AREA':  (5070, 1., (.91, 1., .96)),
}
_EMISSIONS = {
    'LIFE':1., 'HAB':1.2, 'SHIELD':.9, 'REEL':.86, 'PROBE':1.,
    'ARRAY':.94, 'RING':1.36, 'RACK':.86, 'PANEL':1.04,
}

def _lamp_recipe(o, region, tag):
    lamp = o.data
    if region == 'REEL' and (lamp.type == 'SPOT' or 'inspect' in tag or lamp.energy > 250):
        if lamp.type == 'SPOT':
            lamp.spot_size = max(lamp.spot_size, math.radians(44))
            lamp.spot_blend = .86
            _beam(lamp, (-.105,.075,.10,2.25))
        return (7940, 1.49, (.89, .98, 1.))  # cold inspection beam
    if region == 'RACK' and (o.location.y > -.65 or 'read' in tag or 'book' in tag):
        if lamp.type == 'AREA':
            _beam(lamp, (.10, .7, 1.16, .20))
        return (4580, .61, (.98, .984, .97))  # replacement reading strip
    return _LAMPS.get(region, _KINDS.get(lamp.type, (5100, 1., _NEUTRAL)))

def _beam(lamp, profile):
    # Gentle vertical falloff from each lamp hood. P01 picks up the upper
    # half of the cone, the page catches a lower pool from the reading strip.
    if lamp.use_nodes:
        return  # Keep any existing beam shader and animation intact.
    lamp.use_nodes = True
    nt = lamp.node_tree
    em = next((n for n in nt.nodes if n.type == 'EMISSION'), None)
    if em is None or em.inputs['Strength'].is_linked:
        return
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    geo.location = (-890,180)
    split = nt.nodes.new('ShaderNodeSeparateXYZ')
    split.location = (-680,180)
    nt.links.new(geo.outputs['Incoming'], split.inputs[0])
    fade = nt.nodes.new('ShaderNodeMapRange')
    fade.name = 'LOOK_eyelid'
    fade.location = (-490,180)
    fade.interpolation_type = 'SMOOTHSTEP'
    nt.links.new(split.outputs['Z'], fade.inputs['Value'])
    for i,v in enumerate(profile,1):
        fade.inputs[i].default_value = v
    nt.links.new(fade.outputs[0], em.inputs['Strength'])

def _practicals():
    handled = set()
    for o in bpy.data.objects:
        if o.type != 'LIGHT' or o.data in handled:
            continue
        region, sep, tag = o.name.partition('_LAMP_')
        if not sep:
            if not o.name.startswith('PROXY_'):
                continue
            region = o.name.split('_')[1]
        light = o.data
        handled.add(light)
        k, factor, tint = _lamp_recipe(o, region, tag.lower())
        rng = random.Random('TERN/' + o.name)
        k += rng.uniform(-300., 300.)
        factor *= rng.uniform(2/3, 4/3)
        # Preserve the pulsed energy curves. With a white source use the installed
        # LED filter over a black body. Preserve coloured navigation lenses.
        if min(light.color) > .045 * max(light.color):
            light.use_temperature = True
            light.temperature = k
            light.color = tint
        if 'LOOK_ev' not in light:
            light['LOOK_ev'] = light.exposure
        light.exposure = light['LOOK_ev'] + math.log2(factor)
        light.cycles.max_bounces = min(light.cycles.max_bounces, 2 if region in ('PANEL','RACK') else 1)
    for mat in bpy.data.materials:
        region, sep, tag = mat.name.partition('_EMIT_')
        if not sep or not mat.use_nodes:
            continue
        # Keep dedicated colour channels and the artists' ramps, chase keys
        # and shader animation intact. Trim light at the last input instead.
        rng = random.Random('TERN/' + mat.name)
        factor = _EMISSIONS.get(region, 1.) * rng.uniform(.83, 1.17)
        if region == 'RACK' and tag.lower() == 'paper':
            factor = .085
        if region == 'LIFE' and tag.lower() == 'acquisition':
            factor = 4.
        if region == 'LIFE' and tag.lower() == 'starboard':
            factor = 44.  # running glass covers less than 1% of a wide pixel
        if region == 'HAB' and tag.lower() == 'starboard':
            factor = 15.
        if region == 'PANEL' and tag.lower() in ('script', 'hatch'):
            factor *= 1.45  # cross-correlation trace and its blue backlight
        _emission(mat.node_tree, factor, 3.85 if region == 'RING' else 1.)

def _emission(tree, gain, reflected=1.):
    for n in list(tree.nodes):
        if n.type == 'EMISSION':
            strength = n.inputs.get('Strength')
        elif n.type == 'BSDF_PRINCIPLED':
            strength = n.inputs.get('Emission Strength')
        else:
            continue
        if not strength:
            continue
        # Some banks have a constant gain and a ramp driving emission colour.
        # Apply the same reflected-light treatment as for linked strengths.
        if reflected != 1. and not strength.is_linked and not tree.animation_data:
            source = tree.nodes.new('ShaderNodeValue')
            source.label = 'Inlet strength'
            source.location = (n.location.x-800, n.location.y-570)
            source.outputs[0].default_value = strength.default_value
            tree.links.new(source.outputs[0], strength)
        if strength.is_linked:
            src = strength.links[0].from_socket
            if src.node.name.startswith('LOOK_trim'):
                src.node.inputs[1].default_value = gain
                continue
            mul = tree.nodes.new('ShaderNodeMath')
            mul.operation = 'MULTIPLY'
            mul.name = 'LOOK_trim'
            mul.label = 'Lamp trim'
            mul.location = (n.location.x-190, n.location.y-180)
            if reflected != 1.:
                path = tree.nodes.new('ShaderNodeLightPath')
                path.location = (n.location.x-800,n.location.y-900)
                bounce = tree.nodes.new('ShaderNodeMath')
                bounce.operation = 'MULTIPLY_ADD'
                bounce.location = (n.location.x-600,n.location.y-900)
                tree.links.new(path.outputs['Is Camera Ray'], bounce.inputs[0])
                bounce.inputs[1].default_value = 1. - reflected
                bounce.inputs[2].default_value = reflected
                emit = tree.nodes.new('ShaderNodeMath')
                emit.operation = 'MULTIPLY'
                emit.location = (n.location.x-385,n.location.y-480)
                tree.links.new(src, emit.inputs[0])
                tree.links.new(bounce.outputs[0],emit.inputs[1])
                src = emit.outputs[0]
            tree.links.new(src, mul.inputs[0])
            mul.inputs[1].default_value = gain
            tree.links.new(mul.outputs[0], strength)
        elif tree.animation_data:
            # When strength itself is keyed, scale the constant emitter tint.
            # Animated tint and strength together are already a designed cue.
            color = n.inputs.get('Color' if n.type == 'EMISSION' else 'Emission Color')
            ac = tree.animation_data.action
            if color and not color.is_linked and not (ac and any(
                    f.data_path == color.path_from_id('default_value') for f in ac.fcurves)):
                if 'LOOK_color' not in n:
                    n['LOOK_color'] = tuple(color.default_value)
                r, g, b, a = n['LOOK_color']
                color.default_value = (r*gain, g*gain, b*gain, a)
        else:
            if 'LOOK_source' not in n:
                n['LOOK_source'] = strength.default_value
            strength.default_value = n['LOOK_source'] * gain

# Meter readings of the computed sky at 1.5 s intervals. Each entry is mean
# scene-linear luminance and its centroid in the projected field (+X,+Z).
# S1 fixed at f108, advance only BH_time. Weight pixels by projected solid
# angle (1+x*x+z*z)^-2. No calibration frames are used at render time.
_METER = (
    (0.14310, -0.10524, -0.00445),
    (0.14403, -0.10463, -0.00477),
    (0.14644, -0.10341, -0.00429),
    (0.15094, -0.10163, -0.00425),
    (0.15769, -0.09922, -0.00290),
    (0.16327, -0.09898, -0.00125),
    (0.16348, -0.10074, -0.00078),
    (0.16079, -0.10371, -0.00115),
    (0.15693, -0.10594, -0.00275),
    (0.15617, -0.10719, -0.00380),
    (0.15436, -0.10822, -0.00451),
    (0.15196, -0.10932, -0.00504),
    (0.14983, -0.11030, -0.00585),
    (0.14835, -0.11068, -0.00641),
    (0.14842, -0.11006, -0.00701),
    (0.15064, -0.10817, -0.00720),
    (0.15423, -0.10571, -0.00637),
    (0.15629, -0.10455, -0.00509),
    (0.15414, -0.10549, -0.00439),
    (0.15110, -0.10689, -0.00532),
    (0.14775, -0.10705, -0.00592),
)

def _source():
    # Keep the computed sky, blackbody shift and glossy reflections intact.
    for key, value in dict(temperature=4780., strength=2.34, doppler=1.).items():
        base.BH['nodes'][key].outputs[0].default_value = value
    key = base.KEY
    sun = key.data
    sun.energy = 7.3
    sun.angle = math.radians(2.5)
    for n in sun.node_tree.nodes:
        if n.type == 'BLACKBODY':
            n.inputs['Temperature'].default_value = 5260.

    # Represent the extended source by its bright shoulder. Centre on the
    # upper-left hot arc and keep the measured *changes* of the centroid.
    # A little under 1 degree in all. Leave energy free for the shot team.
    if key.get('LOOK_metered'):
        return
    # Use a dedicated single-slot action on the Light. Blender otherwise
    # joins the Object and Light in two slots. The shot clock shifts only
    # the first slot of an action through its legacy fcurves collection.
    for target, kind, name in ((sun, 'LIGHT', 'LOOK_DiscMeter'),
                               (key, 'OBJECT', 'LOOK_Centroid')):
        ad = target.animation_data_create()
        ac = bpy.data.actions.new(name)
        slot = ac.slots.new(id_type=kind, name=target.name)
        ad.action = ac
        ad.action_slot = slot
    for i, (flux, x, z) in enumerate(_METER):
        f = 1 + i * 36
        direction = Vector((-.145 + x + .10558, 1., .052 + z + .00445))
        key.rotation_euler = direction.to_track_quat('Z', 'Y').to_euler()
        key.keyframe_insert('rotation_euler', frame=f)
        sun.exposure = math.log2(flux/.15285)
        sun.keyframe_insert('exposure', frame=f)
    for obj in (key, sun):
        for curve in obj.animation_data.action.fcurves:
            for k in curve.keyframe_points:
                k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
        base.sync(obj, 'S1')
    key['LOOK_metered'] = True


def _display_spill(scene):
    # Replace thousands of extremely small sampled glyphs by the luminous area
    # of the live displays. The rear plot lights the inner edge of the crown.
    if not bpy.data.collections.get('PANEL'):
        return
    def screen(name, pos, direction, width, height, watts, rgb):
        normal = Vector(direction).normalized()
        name = 'LOOK_' + name
        ob = bpy.data.objects.get(name)
        if not ob:
            ob = bpy.data.objects.new(name, bpy.data.lights.new(name, 'AREA'))
            scene.collection.objects.link(ob)
        ob.location = Vector(pos) + .026 * normal
        ob.rotation_euler = normal.to_track_quat('-Z', 'Y').to_euler()
        ob.visible_glossy = False
        l = ob.data
        l.shape = 'RECTANGLE'
        l.size, l.size_y = width, height
        l.energy, l.color = watts, rgb
        l.cycles.max_bounces = 1
    screen('Correlator', base.BACK_LCD, (0,1,0), .375,.20, 5.25, (.386,.655,1.))
    screen('Fringes', base.LCD_R, (-.43,-.9,0), .35,.21, .7, (.276,.76,1.))
    screen('Payout', base.LCD_L, (.43,-.9,0), .34,.21, .18, (.39,.98,.77))

    # A luminous switch just above each grip picks out the adjacent guard.
    for side, centre, watts in ((1, base.LCD_L, .018), (-1, base.LCD_R, .012)):
        a = math.radians(side*base.LCD_YAW + 1)
        x = .115*side
        pos = Vector(centre) + Vector((x*math.cos(a) + .043*math.sin(a),
                                      x*math.sin(a) - .043*math.cos(a), -.152))
        name = 'LOOK_keys' + ('_tension' if side == 1 else '_phase')
        o = bpy.data.objects.get(name)
        if not o:
            o = bpy.data.objects.new(name, bpy.data.lights.new(name, 'POINT'))
            scene.collection.objects.link(o)
        o.location = pos
        o.data.energy = watts
        o.data.color = (.11,1.,.275) if side == 1 else (.21,1.,.41)
        o.data.shadow_soft_size = .013
        o.data.cycles.max_bounces = 1
        o.visible_glossy = False

def _quality(scene):
    c = scene.cycles
    c.max_bounces = 8
    c.diffuse_bounces = 2
    c.glossy_bounces = 4
    c.transmission_bounces = 8
    c.transparent_max_bounces = 16
    c.caustics_refractive = c.caustics_reflective = False
    c.sample_clamp_indirect = 14.
    c.sample_clamp_direct = 390.  # Allow the subpixel acquisition pulse through.
    c.use_light_tree = True
    c.use_adaptive_sampling = True
    c.adaptive_min_samples = 32
    c.adaptive_threshold = .032
    c.pixel_filter_type = 'BLACKMAN_HARRIS'
    c.filter_width = 1.10
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_prefilter = 'ACCURATE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_use_gpu = True
    filmlook.motion_blur(scene, shutter=.36)

def _lens(scene):
    scene.render.compositor_device = 'CPU'
    filmlook.grade(scene, saturation=1.058, look='AgX - Medium High Contrast')
    nt = scene.node_tree
    film = nt.nodes.new('CompositorNodeColorBalance')
    film.name = 'FILM_grade_stock'
    film.label = 'Cold toe'
    film.correction_method = 'OFFSET_POWER_SLOPE'
    film.offset = (.00096,.00123,.00181)
    film.power = (.953,.935,.894)
    film.slope = (.975,.972,1.035)
    end = nt.nodes['FILM_grade_out']
    film.location = end.location.copy()
    end.location.x += 235
    nt.links.new(end.inputs[0].links[0].from_socket, film.inputs['Image'])
    nt.links.new(film.outputs[0], end.inputs[0])
    filmlook.lens(scene, grain=.024, grain_size=1.38, chroma=.26,
                  halation=.355, chromatic=.00095, distortion=-.001, vignette=.26)
    halo = scene.node_tree.nodes['FILM_lens_halation']
    halo.inputs['Threshold'].default_value = .745
    halo.inputs['Size'].default_value = .94
    halo.inputs['Tint'].default_value = (1., .825, .835, 1.)
    halo.inputs['Smoothness'].default_value = .42

def apply():
    scene = bpy.context.scene
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.exposure = .27
    _source()
    _practicals()
    _display_spill(scene)
    _quality(scene)
    _lens(scene)
