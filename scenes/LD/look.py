"""D • east light on the climb. Called once after the departments build.

One shared.flight_sky. Its keyed Sun direction, clock, atmospheric extinction
and transition out of the cirrostratus remain in charge throughout.
"""
import math
import random

import bpy
import base as b
import shared as s
import filmlook


EXPOSURE = .98
SUN_TRIM = .32                       # stops on the shared disk only
# Optical path through the dense part of the air, in sea level metres.
AIR = ((20., 3230.), (31., 4100.), (66., 1340.), (90., 590.), (105., 0.))
GLARE = .79
# Radiance trims, independent of (and after) the builders' animation.
GAS = {
    'CORE': (.92, (1., 1., .82)), 'BAND': (1., (1., 1., 1.)),
    'JET': (.82, (1., 1.075, .283)), 'RIM': (.95, (1., 1.012, .765)),
    'FAN': (1., (1., 1., 1.)), 'WAKE': (1., (1., 1., 1.)),
}


def _daylight(sc):
    """Preserve the photographic map, let the sea and cloud tops return
    daylight into the shade even when the local sky fill falls away.
    """
    rig = b.sky()
    rig['sun'].data.exposure = SUN_TRIM
    nt = rig['world'].node_tree
    L = nt.links.new
    bg = nt.nodes['Background']
    key = nt.nodes['Sightline']

    # Colour of the skylight, separate from the view through it.
    tint = bg.inputs['Color'].links[0].from_node
    tint.inputs[1].default_value = (.66, .82, 1.01)
    z = next(n for n in nt.nodes if n.type == 'SEPXYZ').outputs['Z']
    earth = nt.nodes.new('ShaderNodeBackground')
    earth.name = 'LOOK_Atlantic'
    earth.location = (235, 660)
    earth.inputs[1].default_value = .345
    L(tint.outputs[0], earth.inputs['Color'])
    lower = nt.nodes.new('ShaderNodeMapRange')
    lower.name = 'LOOK_Lower hemisphere'
    lower.location = (0, 490)
    lower.interpolation_type = 'SMOOTHERSTEP'
    lower.inputs[1].default_value = .04
    lower.inputs[2].default_value = -.19
    L(z, lower.inputs[0])
    dst = bg.outputs[0].links[0].to_socket
    fill = nt.nodes.new('ShaderNodeMixShader')
    fill.name = 'LOOK_Cloud return'
    fill.location = (480, 485)
    L(lower.outputs[0], fill.inputs[0])
    L(bg.outputs[0], fill.inputs[1])
    L(earth.outputs[0], fill.inputs[2])
    L(fill.outputs[0], dst)
    # The residual marine sky seen above the high veil. Through the
    # long lens retain the small change in air mass with zenith angle.
    zenith = nt.nodes.new('ShaderNodeMapRange')
    zenith.name = 'LOOK_Slant column'
    zenith.location = (420, -775)
    L(z, zenith.inputs[0])
    for i, v in enumerate((.47, .78, 0., 1.), 1):
        zenith.inputs[i].default_value = v
    high = nt.nodes.new('ShaderNodeMixRGB')
    high.name = 'LOOK_Upper blue'
    high.location = (645, -775)
    high.inputs[1].default_value = (.021, .038, .083, 1.)
    high.inputs[2].default_value = (.004, .007, .025, 1.)
    L(zenith.outputs[0], high.inputs[0])
    L(high.outputs[0], key.inputs[2])
    # Filter the upper sightlines as the mount rises off the haze band.
    f = nt.nodes.new('ShaderNodeMapRange')
    f.name = 'LOOK_Elevation'
    f.location = (0, -620)
    for socket, value in zip(list(f.inputs)[1:], (.135, .326, .93, .66)):
        socket.default_value = value
    L(z, f.inputs[0])
    plate = nt.nodes.new('ShaderNodeVectorMath')
    plate.name = 'LOOK_Density'
    plate.operation = 'SCALE'
    plate.location = (245, -530)
    L(key.inputs[1].links[0].from_socket, plate.inputs[0])
    L(f.outputs[0], plate.inputs['Scale'])
    L(plate.outputs[0], key.inputs[1])


def _trim(mat, gain, colour):
    """Keep the animated and spatially varying source, trim its output.
    Never turn a zero source on or alter absorption/scattering in the VDB.
    """
    nt = mat.node_tree
    if not nt or (gain == 1 and colour == (1., 1., 1.)):
        return
    for i, node in enumerate(list(nt.nodes)):
        if not node.outputs or not node.outputs[0].is_linked:
            continue
        if node.type == 'EMISSION':
            power, hue = node.inputs['Strength'], node.inputs['Color']
        elif node.type in ('BSDF_PRINCIPLED','PRINCIPLED_VOLUME'):
            power, hue = node.inputs['Emission Strength'], node.inputs['Emission Color']
        else:
            continue
        for socket, value, vector in ((power, gain, False), (hue, colour, True)):
            if (value == 1. or value == (1.,1.,1.)):
                continue
            # For keyed unlinked inputs avoid replacing the animated value.
            if not socket.is_linked:
                if not nt.animation_data:
                    if vector:
                        socket.default_value = (*[x*y for x,y in zip(socket.default_value,value)], 1.)
                    else:
                        socket.default_value *= value
                continue
            trim = nt.nodes.new('ShaderNodeVectorMath' if vector else 'ShaderNodeMath')
            trim.name = ('LOOK_Spectrum' if vector else 'LOOK_Gain') + str(i)
            trim.operation = 'MULTIPLY'
            trim.location = (node.location.x-190, node.location.y-(255 if vector else 50))
            trim.inputs[1].default_value = value
            nt.links.new(socket.links[0].from_socket, trim.inputs[0])
            nt.links.new(trim.outputs[0], socket)


def _lamp(dept, name, kind):
    # For any additional practicals, derive the deviations by fixture name.
    rng = random.Random('D506/' + dept + '/' + name)
    kelvin = {'FAN': 2850, 'RIM': 2200, 'CORE': 2300, 'JET': 2200,
              'BAND': 2000, 'WAKE': 1950, 'LOW': 6300, 'LIFE': 6700,
              'VEIL': 7350}.get(dept, 5200 if kind == 'AREA' else 3200)
    t = kelvin + rng.uniform(-290., 290.)
    g = rng.uniform(.7, 1.3) * {'AREA': .92, 'POINT': .85, 'SPOT': .78}.get(kind, 1.)
    curve = ((1700., .18, .005), (2200., .30, .04), (3000., .44, .16),
             (4000., .62, .38), (5200., .88, .735), (6500., 1., 1.),
             (8200., 1.10, 1.35))
    rgb = (1., *[s._interp([(r[0], r[j]) for r in curve],t) for j in (1,2)])
    return g, tuple(x/max(rgb) for x in rgb)


def _sources(sc):
    seen = set()
    for ob in sc.objects:
        dept, marker, fixture = ob.name.partition('_LAMP_')
        if not marker or ob.type != 'LIGHT' or ob.data in seen:
            continue
        light = ob.data
        seen.add(light)
        if light.type == 'SUN':
            continue
        gain, colour = _lamp(dept, fixture, light.type)
        light.exposure += math.log2(gain)
        if not light.animation_data:
            light.color = colour
        light.cycles.max_bounces = 2
    for m in bpy.data.materials:
        dept, marker, source = m.name.partition('_EMIT_')
        if not marker or not m.use_nodes:
            continue
        if dept in GAS:
            _trim(m, *GAS[dept])
        elif dept not in ('LOW', 'VEIL', 'LIFE', 'COLLAR'):
            _trim(m, *_lamp(dept, source, 'POINT'))


def _afterlight(sc, sid):
    """The first 12 m of the inner jet seen in the F-1 blankets. Direct
    sampling of a broad source inside the white core supplements the
    clamped indirect light from the emitting volumes in the close metal.
    """
    if not any(m.name.startswith(('CORE_EMIT_', 'FAN_EMIT_')) for m in bpy.data.materials):
        return
    light = bpy.data.lights.new('LOOK_F1', type='AREA')
    light.shape = 'DISK'
    light.size = 13.2
    light.cycles.max_bounces = 1
    light.volume_factor = 0.
    light.use_custom_distance = True
    light.cutoff_distance = 48.
    lamp = bpy.data.objects.new('LOOK_F1', light)
    sc.collection.objects.link(lamp)
    lamp.parent = b.body(sid)
    lamp.location.z = -8.4
    lamp.rotation_euler.x = math.pi
    for f,t in b.samples(sid):
        thin = s._ease((t-b.BLEND[0])/(b.BLEND[1]-b.BLEND[0]))
        light.energy = 2350. * (1. - .85*thin)
        light.color = (1., .472-.19*thin, .117+.022*thin)
        light.keyframe_insert('energy', frame=f)
        light.keyframe_insert('color', frame=f)


def _seeing(sc, sid):
    """Tiny differential refraction through low humid air, before printing.

    Sampling a moving 3D field over the entrance pupil leaves the mount
    stable. The long ground glasses resolve a little more of the caustic
    field than the shorter lenses. No field above the weather.
    """
    if b.STATIONS[sid][2] > 1000.:
        return
    nt, out, plate = filmlook._tree(sc)
    connect = nt.links.new

    def node(kind, name, x, y):
        n = nt.nodes.new('CompositorNode' + kind)
        n.name = 'LOOK_' + name
        n.location = (x, y)
        return n

    tex = bpy.data.textures.new('LOOK_Boundary layer', 'CLOUDS')
    tex.noise_basis = 'IMPROVED_PERLIN'
    tex.cloud_type = 'COLOR'
    tex.noise_depth = 1
    tex.noise_scale = .064
    cells = node('Texture', 'Seeing', -300, -380)
    cells.texture = tex
    aspect = 9/16
    cells.inputs['Scale'].default_value = (1., aspect, 1.)
    lens = b.LENS[sid]
    # Advection of the real line of sight. Compute the sweep of the lens
    # through the fixed layer, in fractions of the horizontal field.
    view = b.camera_at(sid, 1).normalized()
    xaxis = view.cross((0., 0., 1.)).normalized()
    yaxis = xaxis.cross(view)
    for f,t in b.samples(sid):
        swing = b.camera_at(sid, f).normalized() - view
        dt = t - b.T0[sid]
        cells.inputs['Offset'].default_value = (
            23.83 + 2*lens*swing.dot(xaxis)/b.GATE,
            9.13 + 2*lens*swing.dot(yaxis)/b.GATE,
            -2.771 + .39*dt)
        cells.inputs['Offset'].keyframe_insert('default_value', frame=f)
    delta = node('MixRGB', 'Mean deviation', -80, -380)
    delta.blend_type = 'SUBTRACT'
    delta.inputs[0].default_value = 1.
    delta.inputs[2].default_value = (.5, .5, .5, 1.)
    connect(cells.outputs['Color'], delta.inputs[1])
    info = node('ImageInfo', 'Gate', -300, -660)
    connect(plate, info.inputs[0])
    split = node('SeparateXYZ', 'Width', -80, -660)
    connect(info.outputs['Dimensions'], split.inputs[0])
    power = node('Math', 'Refraction', 135, -660)
    power.operation = 'MULTIPLY'
    power.inputs[1].default_value = (1.55 + min(lens/795., 2.8))/3840.
    connect(split.outputs[0], power.inputs[0])
    seeing = node('Displace', 'Long path', 350, 90)
    connect(plate, seeing.inputs['Image'])
    connect(delta.outputs[0], seeing.inputs['Vector'])
    connect(power.outputs[0], seeing.inputs['X Scale'])
    connect(power.outputs[0], seeing.inputs['Y Scale'])
    # The refracted sample can fall a fraction of a pixel off the gate.
    # Complete the footprint there with the unrefracted plate so the sky
    # extends all the way to the edge, even on the longest lens.
    edge = node('AlphaOver', 'Gate edge', 566, 90)
    edge.inputs[0].default_value = 1.
    connect(plate, edge.inputs[1])
    connect(seeing.outputs[0], edge.inputs[2])
    connect(edge.outputs[0], out.inputs[0])
    out.location.x += 740


def _negative(sc, sid):
    # One shared print. Thin filtered veiling scatter in front of the
    # subject, separate from the high veil in the photographed world.
    t = b.time_at(sid, (b.N[sid]+1)*.5)
    air = s._interp(AIR, t)
    glare = s.film_print('LOOK_Print', scene=sc, air_m=air, glare=GLARE)
    for n in sc.node_tree.nodes:
        if n.label == 'Low altitude scattering':
            n.name = 'LOOK_Air'
            n.inputs[2].default_value = (.063, .094, .154, 1.)
        if n.type == 'GLARE' and n != glare:
            n.inputs['Tint'].default_value = (1., .605, .095, 1.)
    glare.inputs['Tint'].default_value = (1., .857, .265, 1.)
    sc.node_tree.nodes['LOOK_Print.FILM_lens_fall'].inputs[1].default_value = -.235


def apply():
    sc = bpy.context.scene
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = EXPOSURE
    sc.render.compositor_device = 'CPU'
    c = sc.cycles
    c.use_adaptive_sampling = True
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_prefilter = 'ACCURATE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.caustics_reflective = c.caustics_refractive = False
    c.use_light_tree = True
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 12, 2, 3
    c.transparent_max_bounces = 16
    c.transmission_bounces = 4
    c.volume_bounces = max(c.volume_bounces, 8)
    c.sample_clamp_direct = 185.
    c.sample_clamp_indirect = 6.
    _daylight(sc)
    _sources(sc)
    _afterlight(sc, sc["D_shot"])
    _seeing(sc, sc["D_shot"])
    _negative(sc, sc['D_shot'])
