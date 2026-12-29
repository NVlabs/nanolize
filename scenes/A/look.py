"""Gando, 05:35 UT. Shared daylight, practicals and negative for all four cameras.

Directions and positions are in the apron frame. The only directional key is
the hooded lamp. The long, cool sources model gaps in the sky and reflected
light from the inland terminal. Their widths matter in the glass.
"""
import re
from math import cos, radians, sin
from random import Random

import bmesh
import bpy

import assets
import base
import filmlook


class _Graph:
    """Expressions shared between the environment and the lamp shaders."""

    def __init__(self, tree):
        self.tree = tree

    def node(self, kind, *args, **properties):
        node = self.tree.nodes.new('ShaderNode' + kind)
        for key, value in properties.items():
            setattr(node, key, value)
        for i, arg in enumerate(args):
            if isinstance(arg, bpy.types.NodeSocket):
                self.tree.links.new(arg, node.inputs[i])
            elif arg is not None:
                node.inputs[i].default_value = arg
        return node

    def m(self, op, *args):
        return self.node('Math', *args, operation=op).outputs[0]

    def dot(self, vec, axis):
        return self.node('VectorMath', vec, axis, operation='DOT_PRODUCT').outputs['Value']

    def fade(self, s, a, b, start=0., end=1.):
        return self.node('MapRange', s, a, b, start, end,
                         interpolation_type='SMOOTHERSTEP', clamp=True).outputs[0]

    def mix(self, mode, w, a, b):
        return self.node('MixRGB', w, a, b, blend_type=mode).outputs[0]

    def layout(self):
        # Work back from the shader output. Keep shared nodes to the left
        # of both of the branches they feed.
        depth = {}
        def visit(node, level):
            if level > depth.get(node, -1):
                depth[node] = level
                for socket in node.inputs:
                    for link in socket.links:
                        visit(link.from_node, level + 1)
        for node in self.tree.nodes:
            if node.type in {'OUTPUT_WORLD', 'OUTPUT_LIGHT'}:
                visit(node, 0)
        rows = {}
        for node, col in depth.items():
            node.location = (400 - 240 * col, rows.get(col, 0))
            rows[col] = node.location.y - (570 if node.type in {'TEX_NOISE', 'MAPPING'} else 375)


def _wash(label, pos, aim, width, height, power, color, spread=180.):
    name = 'LOOK_' + label
    ld = bpy.data.lights.new(name, 'AREA')
    ld.shape = 'RECTANGLE'
    ld.size, ld.size_y = width, height
    ld.energy, ld.color = power, color
    ld.spread = radians(spread)
    ld.volume_factor = 0.
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = base.W(pos)
    ob.rotation_euler = (base.W(aim) - ob.location).to_track_quat('-Z', 'Y').to_euler()
    return ob


def _receivers(ob, *prefixes):
    # Receiver lists for local bounce. These collections stay outside the
    # scene hierarchy. They reference the set in place.
    receivers = bpy.data.collections.new(ob.name + '_bounce')
    for item in bpy.context.scene.objects:
        if item.type in {'MESH', 'CURVE'} and item.name.removeprefix('PROXY_').startswith(prefixes):
            receivers.objects.link(item)
    ob.light_linking.receiver_collection = receivers
    if not receivers.objects:
        ob.hide_render = True


def _emission(ld):
    ld.use_nodes = True
    return next((n for n in ld.node_tree.nodes if n.type == 'EMISSION'), None)


def _soft(ob, roll=0., broken=False):
    """Taper the short axis so the reflected sky has a soft edge."""
    ob.rotation_euler.rotate_axis('Z', roll)
    ld = ob.data
    emission = _emission(ld)
    g = _Graph(ld.node_tree)
    uv = g.node('TexCoord').outputs['Generated']
    coord = g.node('SeparateXYZ', uv)
    a = g.m('SUBTRACT', coord.outputs[1], .5)
    strength = g.fade(g.m('ABSOLUTE', a), .49, .01, 0., 2.1)
    if broken:
        # Shallow variations across the sky break. These travel over
        # the glass and out again with the camera.
        vec = g.node('VectorMath', uv, (9., 12., 1.), operation='MULTIPLY').outputs[0]
        sky = g.node('TexNoise', vec)
        sky.inputs['Scale'].default_value = 1.
        sky.inputs['Detail'].default_value = 4.
        sky.inputs['Roughness'].default_value = .57
        sky.inputs['Distortion'].default_value = .4
        strength = g.m('MULTIPLY', strength, g.fade(sky.outputs[0], .27, .73, .47, 1.53))
    g.tree.links.new(strength, emission.inputs['Strength'])
    g.layout()


def _hood(ld):
    """Feather the lower shutter down towards the bow. A second, much softer
    return from the lip of the hood is allowed to reach the concrete."""
    emission = _emission(ld)
    if emission is None:
        return  # A replacement fixture with its own custom output.
    g = _Graph(ld.node_tree)
    # Cycles' Incoming in the lamp shader points out of the luminaire.
    ray = g.node('NewGeometry').outputs['Incoming']
    fwd = g.dot(ray, base.W(-1, 0, 0))
    z = g.dot(ray, base.W(-.0425, 0, 1))
    slit = g.fade(z, -.010, .007, .061, 1.72)
    # Flag the top of the beam only at the forward end. That keeps
    # the little blades above the door dimmer than the shirt sleeves.
    upper = g.fade(g.dot(ray, (0., 0., 1.)), -.023, -.010)
    flag = g.m('MULTIPLY', upper, g.fade(fwd, .55, .773, 0., .97))
    shoulder = g.fade(fwd, .64, .91, .82, 2.61)
    aft = g.fade(fwd, .61, .31, 1., 1.34)
    floor = g.fade(z, -.038, -.14, .0, .10)
    strength = g.m('MULTIPLY', g.m('ADD', slit, floor), shoulder)
    strength = g.m('MULTIPLY', strength, g.m('MULTIPLY', aft, g.m('SUBTRACT', 1., flag)))
    g.tree.links.new(strength, emission.inputs['Strength'])
    g.layout()


def _salt(world):
    """Low atmospheric colour shared by the backing, reflection and diffuse sky."""
    tree = world.node_tree
    g = _Graph(tree)
    ray = next(n for n in tree.nodes if n.type == 'TEX_COORD').outputs['Generated']
    z = g.node('SeparateXYZ', ray).outputs['Z']
    az = radians(base.SUN_AZ)
    to_sun = g.dot(ray, (sin(az), cos(az), 0.))
    east = g.fade(to_sun, -.485, .96)
    haze = g.mix('MIX', east, (.085, .185, .352, 1.), (1.41, .583, .239, 1.))

    # Dry salt in shallow bands near the horizon, falling away rapidly
    # into an unbroken stretch of clear blue above the fuselage.
    coord = g.node('VectorMath', ray, (19., 19., 183.), operation='MULTIPLY').outputs[0]
    grains = g.node('TexNoise', coord)
    grains.inputs['Scale'].default_value = 1.
    grains.inputs['Detail'].default_value = 5.
    grains.inputs['Distortion'].default_value = .88
    wind = g.m('MULTIPLY_ADD', grains.outputs[0], .56, .72)
    air = g.m('EXPONENT', g.m('MULTIPLY', -11., g.m('MAXIMUM', 0., z)))
    weight = g.m('MULTIPLY', g.m('MULTIPLY', air, wind), .69)

    # A trace of rose along the top of the earth shadow to the south.
    veil = g.fade(z, .32, .061, .0, .41)
    under = g.fade(z, .0, .095)
    south = g.fade(to_sun, .19, -.46)
    counter = g.m('MULTIPLY', south, g.m('MULTIPLY', veil, under))
    for bg in [n for n in tree.nodes if n.type == 'BACKGROUND']:
        src = bg.inputs[0].links[0].from_socket
        strength = bg.inputs[1].default_value
        bg.inputs[1].default_value = 1.
        raw = g.mix('MULTIPLY', 1., src, (strength*.62, strength*.93, strength*1.12, 1.))
        wash = g.mix('ADD', weight, raw, haze)
        wash = g.mix('ADD', counter, wash, (.066, .050, .059, 1.))
        tree.links.new(wash, bg.inputs[0])
    g.layout()


def _morning(sc):
    # The kit takes azimuth counterclockwise from east. The photograph has
    # a broad, clear break just above the horizon, with no hard shadow.
    world = assets.hdri(sc, 'qwantani_dawn_puresky', floor=.083,
                        sun_azimuth_deg=90. - base.SUN_AZ, backdrop_strength=.036,
                        saturation=1.22, tint=(.513, .787, 1.37))
    world.name = 'LOOK_Atlantic'
    mapping = next(n for n in world.node_tree.nodes if n.type == 'MAPPING')
    mapping.inputs['Scale'].default_value.z = 1.48
    _salt(world)

    # Long breaks in the sky. The narrow patch on the nose rolls away as
    # the camera comes up to the cheek. The upper pair meet the roof glass.
    _wash('East break', (-17., 39., 22.), (5., 0., 5.), 39., 3.3, 9820., (.45, .67, 1.))
    # Keep the source close enough that the adjacent IAP pane sees
    # the darker sky above this reflection as the camera crosses the wing.
    _soft(_wash('High window', (43.277, 7.898, 17.808), base.CLOVER,
                12.89, 3.18, 97., (.44, .70, 1.)), -.35, broken=True)
    _soft(_wash('High veil', (42.436, 6.291, 21.), base.CLOVER,
                12.13, 7.2, 57., (.67, .815, 1.)))
    _soft(_wash('North high', (-4., .6, 26.), (6.92, -1., 5.5), 7., 3.8, 75., (.49, .8, 1.)))
    _soft(_wash('Breaking blue', (32.18, 4.54, 8.37), (35.5, 0., 6.95),
                4.2, 2.74, 118., (.4, .70, 1.), 70.), .35)

    # Low returns, seen as strips in the enamel and small patches of light on the slab.
    # A high break towards the south. Roll its long axis to leave a
    # tapered reflection on the leading edge of the fin.
    _soft(_wash('Southern sky', (56., -16., 14.9), (50., .2, 7.9),
                11., 5., 622., (.50, .78, 1.), 80.), .35)
    _wash('Terminal clerestory', (-13., -33., 6.), (9., -24., .4), 15., 2.8, 389., (.805, .94, 1.))
    _wash('Terminal', (-1., -22., 5.17), (8., 0., 4.75), 20., .49, 582., (.37, .71, 1.))
    _wash('Filament spill', base.MAST, (16., -3., 1.1), 1.2, .7, 149., base.WORK_RGB, 21.)

    # Diffuse fill on fabric, straps and the mechanical parts under the wing.
    # The pale enamel returns a little of the filament as well as the
    # sky. Keep a warm half-tone across the fingers as the cloth turns.
    _receivers(_wash('Reflected sky', (37.39, -.34, 8.51), base.CLOVER,
                     3.09, 2.67, 42., (.86, .83, .81), 156.), 'CREW_', 'TOUCH_')
    _receivers(_wash('Paving bounce', (1., -5., .08), (3.3, 0., 3.3),
                     12., 5., 510., (1., .69, .45)), 'FLAGS_')
    _receivers(_wash('Cheek return', (13., -9., 2.), (35., -4., 2.5),
                     18., 6., 2420., (.78, .89, 1.)),
               'GEAR_', 'JET_A.Port.OlympusPair', 'JET_A.Starboard.OlympusPair')
    _receivers(_wash('Blue concrete', (49., -13., .28), (44., -6., 2.3),
                     14., 2., 323., (.67, .79, 1.)),
               'JET_A.Port.OlympusPair', 'JET_A.Starboard.OlympusPair')
    # The tiny clumps of salt stand in for many forward-scattering grains.
    # Boost the lamp return on those clumps alone, just below the shutter.
    _receivers(_wash('Dust return', base.MAST, (22., -2., 4.5),
                     .65, .38, 4500., base.WORK_RGB),
               'LIFE_Under_sill', 'LIFE_Salt_', 'LIFE_Under_mains_')


def _gel(k):
    """Linear RGB samples, using the specified apron filament as the 3000 K reference."""
    ramp = ((1750, .17, .004), (2050, .255, .026), (2400, .33, .068),
            (2700, .39, .10), (3000, .44, .16), (3500, .53, .27),
            (4250, .675, .436), (5000, .78, .62))
    for (a, g, b), (x, green, blue) in zip(ramp, ramp[1:]):
        if k <= x:
            f = max(0., (k-a) / (x-a))
            return (1., g + (green-g)*f, b + (blue-b)*f)
    return (1., .78, .62)


def _balance(zone, tag, *, bulb=False):
    """Source colour, exposure multiplier and filter tint. A colour of None
    keeps the builder's glass. Age each fitting independently of build order."""
    if zone == 'RAMP' and tag in ('crown', 'reflector'):
        return base.WORK_RGB, 1., 1.

    key = zone + '_' + tag
    if zone == 'FIELD':
        # Match the n-th sodium bulb to the corresponding pool on the apron.
        match = re.fullmatch('(pool|sodium)([0-9]+)', tag)
        if match:
            i = int(match[2]) - (match[1] == 'pool')
            key = 'pool' + str(i)
    rng = Random('A.159.' + key)
    dk, v = rng.uniform(-300., 300.), rng.uniform(.68, 1.32)

    if 'sodiumedge' in tag or 'shoulder' in tag:
        return None, 1.36*v, 1 + dk/1800.
    if any(s in tag for s in ('taxi', 'cobalt', 'blue')):
        return None, 1.87*v, .73 + dk/1420.
    if any(s in tag for s in ('red', 'green', 'tail', 'amber', 'honey', 'ochre', 'beacon')):
        return None, 1.70*v, 1 + dk/2000.
    if zone == 'FIELD':
        if any(s in tag for s in ('pool', 'sodium', 'service')):
            return _gel(2050 + dk), (3.27 if bulb else 5.94)*v, 1.
        if any(s in tag for s in ('room', 'slit', 'tube', 'window')):
            return ((.76, 1., .84) if dk < 0 else _gel(3350 + dk)), v, 1.
        if 'runway' in tag:
            return _gel(3550 + dk), 1.21*v, 1.
    if zone == 'LIFE' and ('road' in tag or 'head' in tag):
        return _gel(3200 + dk), (2.38 if bulb else 3.2)*v, 1.
    if zone == 'CART' and ('indicator' in tag or 'pilot' in tag):
        return _gel(2400 + dk), 1.85*v, 1.
    nominal = dict(RAMP=3000, CART=2400, LIFE=3100, FIELD=2400).get(zone)
    if nominal:
        return _gel(nominal + dk), v, 1.
    return None, v, 1 + dk/2000.


def _lamps(sc):
    seen = set()
    for ob in sc.objects:
        if ob.type != 'LIGHT' or '_LAMP_' not in ob.name or ob.data in seen:
            continue
        ld = ob.data
        seen.add(ld)
        zone, tag = ob.name.removeprefix('PROXY_').split('_LAMP_', 1)
        col, gain, tint = _balance(zone, tag.lower())
        if zone == 'RAMP' and tag.lower() == 'crown' and ld.type == 'SPOT':
            ld.energy = 34200.
            ld.color = col
            ld.spot_size = radians(94.)
            ld.spot_blend = .75
            ld.specular_factor = .26
            # Include the diffuse edge of the reflector. At f43 the
            # polished screw slot sees the last few cm of that edge.
            ld.shadow_soft_size = .657
            _hood(ld)
        else:
            ld.energy *= gain
            if col:
                ld.color = col
            else:
                ld.color.g *= tint
            if zone in ('LIFE', 'FIELD') or ld.energy < 12.:
                ld.cycles.max_bounces = 1

    # Small luminous surfaces are visible fittings. Their actual pools come
    # from lights. Keep moving shutters, colour ramps and linked intensity.
    for mat in bpy.data.materials:
        if '_EMIT_' not in mat.name or not mat.use_nodes:
            continue
        zone, tag = mat.name.removeprefix('PROXY_').split('_EMIT_', 1)
        col, gain, tint = _balance(zone, tag.lower(), bulb=True)
        mat.cycles.emission_sampling = 'NONE'
        tree = mat.node_tree
        for n in list(tree.nodes):
            if n.type == 'EMISSION':
                color, strength = n.inputs['Color'], n.inputs['Strength']
            elif n.type == 'BSDF_PRINCIPLED':
                color, strength = n.inputs['Emission Color'], n.inputs['Emission Strength']
            else:
                continue
            if strength.is_linked:
                if gain != 1.:
                    src = strength.links[0].from_socket
                    scaled = _Graph(tree).m('MULTIPLY', src, gain)
                    scaled.node.label = 'LOOK · lamp trim'
                    scaled.node.location = (n.location.x - 180, n.location.y - 450)
                    tree.links.new(scaled, strength)
            else:
                strength.default_value *= gain
            if not color.is_linked:
                if col:
                    color.default_value = (*col, 1.)
                else:
                    color.default_value[1] *= tint


def _air(sc):
    # Two short paths. Far salt beyond the truck, then a trace of dust
    # in front of the mast. Leave the whole roof completely clear.
    layers = [
        ('Salt', .00147, (.94, .88, .94), ((-820., 50., -40.), (1230., 660., 16.))),
        ('Hardstand', .00039, (1., .93, .91), ((-93., -35., -.6), (101., -12., 11.8))),
    ]
    for label, density, color, box in layers:
        made = filmlook.haze(sc, density=density, box=box, color=color, anisotropy=.59, layers=1)
        ob = bpy.data.objects[made['slabs'][0]['name']]
        ob.rotation_euler = base.ROT
        mesh = ob.data
        # Give each slab its own name before the next filmlook call.
        ob.name = mesh.name = mesh.materials[0].name = 'LOOK_' + label
        # The kit's box mixes inward and outward winding. Make Cycles
        # enter and leave the slab correctly through every face.
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()


def apply():
    sc = bpy.context.scene
    _morning(sc)
    _lamps(sc)
    c = sc.cycles
    c.sample_clamp_direct = 42.
    c.sample_clamp_indirect = 5.
    samples = c.samples
    filmlook.quality(sc, 'medium', threshold=.023)
    c.samples = samples  # The shot table sets the sample cap and time limit.
    filmlook.motion_blur(sc, shutter=.5)
    _air(sc)
    filmlook.grade(sc, saturation=.96, look=None)
    filmlook.lens(sc, grain=.021, grain_size=1.36, chroma=.22,
                  chromatic=.0022, distortion=-.003, vignette=.49, halation=1.40)
    # Keep the halo local even around the brightest point on the polished lip.
    glare = sc.node_tree.nodes['FILM_lens_halation']
    glare.glare_type = 'FOG_GLOW'
    glare.inputs['Threshold'].default_value = .84
    glare.inputs['Tint'].default_value = (1., .68, .57, 1.)
    glare.inputs['Size'].default_value = .41
    sc.render.compositor_device = 'CPU'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = .32
