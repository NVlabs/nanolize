"""The watch left running | Opaline, rain and the far stair."""
import math
import random

import bpy
from mathutils import Vector, Quaternion
import base
import filmlook


def _tungsten(k):
    # Linear lamp colours with a small allowance for stock balanced for tungsten.
    table = [(1900, .22, .015), (2700, .39, .10), (3000, .44, .16),
             (3500, .53, .27), (4000, .62, .38), (5000, .78, .62),
             (6400, .96, .98)]
    for (t, g, b), (u, h, c) in zip(table, table[1:]):
        if k <= u:
            a = max(0., (k - t) / (u - t))
            return (1, g + a*(h-g), b + a*(c-b))
    return (1., .96, .98)


def _variation(name):
    rng = random.Random('1964.317.' + name)
    return rng.uniform(-300, 300), rng.uniform(.67, 1.33)


def _glow(material, package, tag):
    """Adjust emitted light after the builder's texture and dimmer, keeping both."""
    dk, gain = _variation(material.name)
    tint = (1., 1. + dk / 5700., 1. + dk / 2340.)
    tag = tag.lower()
    if package == 'LAMP':
        if 'malachite' in tag or 'shade' in tag:
            # Deep green flashed over lemon-coloured milk glass.
            gain *= 3.85
            tint = (.51, 1., 1.17)
        elif 'green' in tag:
            gain *= 1.32
        elif 'tungsten' in tag or 'frost' in tag or 'bulb' in tag:
            gain *= 3.7
            tint = (1., .82, .60)
        elif 'opal' in tag or 'vent' in tag:
            gain *= 3.
            tint = (1., .85, .72)
        else:
            gain *= 1.37
    elif package == 'STREET':
        if tag.startswith(('opal','lantern','mantle')):
            gain *= .89
            tint = (1., .91, .77)
        elif tag.startswith(('apartment','last','satin','henna','screen')):
            gain *= .42
        else:
            gain *= .5
    elif package == 'LIFE':
        gain *= .81
    else:
        gain *= .77
    # Visible sources with matching practicals, or pinpoints in distant rooms.
    if package in ('STREET','LAMP'):
        material.cycles.emission_sampling = 'NONE'
    nt = material.node_tree
    for n in list(nt.nodes):
        if n.type == 'EMISSION':
            color, strength = n.inputs['Color'], n.inputs['Strength']
        elif n.type == 'BSDF_PRINCIPLED':
            color, strength = n.inputs['Emission Color'], n.inputs['Emission Strength']
        else:
            continue
        if not strength.is_linked and not nt.animation_data:
            strength.default_value *= gain
            factor = tint
        else:
            factor = tuple(v * gain for v in tint)
        if color.is_linked:
            src = color.links[0].from_socket
            mult = nt.nodes.new('ShaderNodeVectorMath')
            mult.operation = 'MULTIPLY'
            mult.name = mult.label = 'LOOK_Emulsion balance'
            mult.location = (n.location.x-213,n.location.y-420)
            mult.inputs[1].default_value = factor
            nt.links.new(src, mult.inputs[0])
            nt.links.new(mult.outputs['Vector'], color)
        else:
            rgb = color.default_value
            color.default_value = (*(v*ch for v,ch in zip(rgb, factor)), 1.)


def _practicals(scene):
    """Balance by fixture. Exposure leaves energy keyframes intact."""
    seen = set()
    pendant = None
    for ob in scene.objects:
        name = ob.name.removeprefix('PROXY_')
        if ob.type != 'LIGHT' or '_LAMP_' not in name or name.startswith('LOOK_'):
            continue
        package, tag = name.split('_LAMP_', 1)
        l = ob.data
        if l in seen:
            continue
        seen.add(l)
        dk, scale = _variation(name)
        if package == 'LAMP':
            if l.type == 'AREA' or 'key' in tag.lower():
                temp = 3650
                scale *= .243
                if l.type == 'AREA':
                    l.spread = math.radians(122)
                if pendant is None or tag.lower() == 'key':
                    pendant = ob
            else:
                temp = 3110
                scale *= .52
        elif package == 'STREET':
            temp = 2600 if l.type in ('SPOT','POINT') else 3300
            scale *= .84
        elif package == 'LIFE':
            temp = 4010 if l.type == 'SPOT' else 3660
            scale *= 3.35
        else:
            temp = {'AREA':4150, 'SPOT':3500, 'SUN':6100}.get(l.type,3100)
            scale *= .77
        l.color = _tungsten(temp + dk)
        anim = l.animation_data
        action = anim.action if anim else None
        if action and any(fc.data_path == 'energy' for fc in action.fcurves):
            l.exposure += math.log2(scale)
        else:
            l.energy *= scale
    for m in bpy.data.materials:
        if '_EMIT_' in m.name and m.use_nodes and m.node_tree:
            _glow(m, *m.name.split('_EMIT_',1))
    return pendant


def _rain_bounce(sc, box):
    """A faint moving reflection from the wet sill as the bicycle passes.
    Key the return directly so that it renders at any frame with Python off.
    """
    if not any(o.type == 'LIGHT' and o.name.startswith('LIFE_LAMP_') and
               (o.data.type == 'SPOT' or 'bicy' in o.name.lower()) for o in sc.objects):
        return
    sweep = box('Wet sill', (1.1,.5,1.24), (-.94,.4,1.3),
                .25,.16, 0., (1.,.67,.394), 34, depth=1)
    sweep.data.shape = 'DISK'
    sweep.visible_volume_scatter = False
    # Overlapping cones of direct and reflected light. The central upright
    # cuts the reflected light for an instant. The far end trails off.
    keys = (
        (21, .95, -2.23, .40, 1.73, .0),
        (30, .99, -1.72, .39, 1.64, .08),
        (38, 1.06,-1.14, .39, 1.49, .43),
        (46, 1.15, -.73, .30, 1.25, .78),
        (53, 1.24, -.34, .31, 1.14, .52),
        (59, 1.32,  .00, .30, 1.11, .09),
        (66, 1.41,  .32, .31, 1.07, .68),
        (76, 1.59,  .86, .18, 1.02, .61),
        (84, 1.72, 1.33,-.035,1.12, .41),
        (93, 1.84, 1.83,-.32, 1.17, .16),
        (103,1.98, 2.0,-.66, 1.22, .0))
    for f, x, tx, ty, tz, weight in keys:
        sweep.location = x, .63, 1.245 + .021*math.sin(.33*f)
        direction = Vector((tx,ty,tz))-sweep.location
        sweep.rotation_euler = direction.to_track_quat('-Z','Y').to_euler('XYZ',sweep.rotation_euler)
        sweep.data.energy = .82*weight*direction.length_squared
        sweep.data.keyframe_insert('energy',frame=f)
        sweep.keyframe_insert('location',frame=f)
        sweep.keyframe_insert('rotation_euler',frame=f)


def _rig(sc, pendant):
    col = bpy.data.collections.new('LOOK')
    sc.collection.children.link(col)
    def box(name, pt, target, w, h, energy, rgb, spread=180, roll=0, depth=2):
        l = bpy.data.lights.new('LOOK_' + name, 'AREA')
        l.shape = 'RECTANGLE'
        l.size, l.size_y = w, h
        l.spread = math.radians(spread)
        l.energy, l.color = energy, rgb
        l.cycles.max_bounces = depth
        ob = bpy.data.objects.new(l.name, l)
        # The large sky substitute is directly behind the drops. They
        # should refract street and sky instead of seeing the softbox.
        if name not in ('Blue hour','Wet stone','Rim','Filament','Lace'):
            ob.visible_volume_scatter = False
        if name in ('Blue hour','Wet stone'):
            ob.visible_transmission = False
        if name in ('Maple bounce','Rose landing','Kick','Longcase'):
            ob.visible_glossy = False
        col.objects.link(ob)
        ob.location = pt
        ob.rotation_euler = ((Vector(target) - Vector(pt)).to_track_quat('-Z','Y') @
                             Quaternion((0,0,1), math.radians(roll))).to_euler()
        return ob

    # The night sky and a distant arc light through the wet casement.
    world = sc.world = bpy.data.worlds.new('LOOK_December')
    world.use_nodes = True
    bg = world.node_tree.nodes['Background']
    bg.inputs[0].default_value = (.13,.30,1.,1.)
    bg.inputs[1].default_value = .67
    world.cycles.max_bounces = 2
    _rain_bounce(sc, box)
    # An arc light through the wet casement separates the paper pile, the
    # steam and the near tools. A larger, dimmer piece of sky wraps the lace.
    box('On slate', (5.83,4.02,5.28), (3.4,8.59,1.57), 2.46,1.13, 124,(.15,.39,1.), 121)
    box('Blue hour', (1.73,1.76,2.02), (-.78,-.84,1.38), .95,1.24, 14,(.15,.38,1.), 150)
    box('Wet stone', (3.03,3.48,3.08), (-.36,-1.79,.13), .15,.28, 25,(.23,.51,.95), 38)
    box('Lace', (.81,.389,1.90), (-.99,.716,1.89), .16,.94, 8,(.21,.46,1.), 117)
    box('Sky return', (1.24,.26,2.49), (1.87,.94,.70), .22,.68, 6.5,(.23,.49,1.), 86, -15, 1)

    # Warm rakes across the pendulums, with a trace of emerald through the shade.
    box('Longcase', (-1.35,-.48,1.43), (-1.62,.59,1.20), .118,.99, 1.37,(1.,.57,.255), 80, 8, 1)
    box('Maple bounce', (-.73,-.05,1.28), (-.61,.78,1.69), .73,.34, 8.4,(1.,.49,.23), 115, -4)
    glow = box('Opal bounce', (-.243,.17,1.71), (-.23,.9,1.76), .46,.33, 2.65,(.14,.89,.54), 135, 3, 1)

    # Rose reflected from the stair. Cool fill at a lower level preserves
    # the faces of the drawers and the gaps in the west shelves.
    box('Ground', (-.53,-1.47,.35), (-1.67,.46,.63), .35,.72, 4.25,(.36,.54,.88), 99, -19, 1)
    box('Ceiling', (-.40,-1.04,2.86), (-.52,-.18,.75), 2.42,1.45, 7.2,(.32,.47,1.))
    box('Rose landing', (-1.84,-3.85,1.66), (.94,-.74,.55), .36,1.84, 13,(1.,.41,.33), 65)
    box('Stairwell', (.59,-1.90,1.74), (-1.51,-.28,.81), 1.12,1.92, 17,(.36,.54,.91), 125)
    box('Skylight', (-.64,-.55,1.99), (-1.8,.52,1.58), .22,.65, 4.2,(.48,.62,1.), 87, 17, 1)
    box('Return', (.53,.14,1.74), (1.97,-.32,1.18), .21,.75, 6.7,(.51,.58,.98), 82, -7, 1)
    box('Kick', (-.2,-.93,1.17), (-.90,-.39,.71), .52,.36, 2.55,(1.,.72,.56), 82, -6, 1)

    # The changing reflection of the opal in polished bevels is most
    # visible in the macro angle. Keep the reflection off the matte base.
    silk = box('Silk', (-.023,.084,1.28), (*base.HEART[:2],base.MOVEMENT_Z),
               .027,.178, .041,(.44,1.,.83), 134, 28, 1)
    silk.visible_diffuse = False
    # Concentrate part of the practical on the freshly repaired watch.
    lip = box('Lip', (-.51,-.072,1.57), (-.534,-.093,1.0), .24,.105, 1.25,(1.,.61,.335), 80, -11, 1)
    beam = box('Filament', (-.367,.069,1.555), (-.067,-.144,.950), .064,.064, .09,(1.,.708,.44), 17)
    beam.data.shape = 'DISK'
    if pendant and pendant.parent:
        for bounce, offset in ((glow,(.089,.085,.13)), (beam,(-.035,-.016,-.025)),
                               (lip,(-.178,-.157,-.01)), (silk,(.309,-.001,-.30))):
            bounce.parent = pendant.parent
            bounce.location = pendant.location + Vector(offset)

    # The light reflected along the back edge of the mat picks out
    # bevels and raised papers in the grazing wide view.
    box('Amber rim', (-.174,.171,1.125), (-.172,-.161,.965), .336,.054, .30,(1.,.673,.318), 88, -5, 1)
    # A reflection of the lamp lip in the oblique view across the bench.
    catch = box('Catch', (-.159,.038,1.078), (-.074,-.144,.954), .079,.034, .0093,(1.,.86,.62), 75, 21, 1)
    catch.visible_diffuse = False
    box('Raking', (-.32,-.207,1.046), (-.078,-.14,.955), .126,.013, .021,(1.,.575,.247), 58, 12, 1)
    box('Rim', (.61,.53,1.49), (.14,.06,1.08), .052,.28, .9,(.48,.76,1.), 86, 14, 1)


def _stock(sc):
    c = sc.cycles
    c.max_bounces, c.diffuse_bounces = 5, 2
    c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 3, 4, 16
    c.sample_clamp_direct, c.sample_clamp_indirect = 36, 5
    c.volume_bounces = 0
    c.pixel_filter_type = 'BLACKMAN_HARRIS'
    c.filter_width = sc.render.filter_size = 1.38
    samples = c.samples
    filmlook.quality(sc, 'medium')
    c.samples = samples
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.exposure = -.70
    filmlook.grade(sc, saturation=1.0, look='AgX - Medium High Contrast')
    # A faint, cold minimum exposure in the emulsion. Preserve separation
    # at the bottom end of the AgX contrast curve.
    nt, out, source = filmlook._tree(sc)
    lifted = filmlook._mix(nt, 'LOOK_Toe', 'ADD', source, (.0057,.0088,.0133,1.), x=out.location.x, y=-120)
    nt.links.new(lifted, out.inputs[0])
    out.location.x += 190
    filmlook.motion_blur(sc, shutter=.21)
    filmlook.lens(sc, grain=.025, grain_size=1.36, chroma=.22,
                  halation=.49, chromatic=0., distortion=0., vignette=.28)
    glow = nt.nodes.get('FILM_lens_halation')
    if glow:
        glow.inputs['Threshold'].default_value = 1.60
        glow.inputs['Size'].default_value = .855
        glow.inputs['Tint'].default_value = (1.,.80,.63,1.)


def apply():
    sc = bpy.context.scene
    _rig(sc, _practicals(sc))
    _stock(sc)
    filmlook.haze(sc, density=.036, box=((-2.8,1.235,-.63),(8.8,8.36,5.28)),
                  color=(.68,.80,1.), anisotropy=.49, layers=1)
