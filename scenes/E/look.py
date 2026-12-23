"""Columbia, coast. A screened tungsten lamp rakes the locking ring.
The return in the pressure glass is the reflection of ECHO, behind the lens.
Lighting is independent of the current camera and of the body at the window.
"""
from math import radians, log2, sin, cos
from random import Random

import bpy
from mathutils import Vector, Quaternion
import base
import filmlook

EXPOSURE = 1.40
# Multipliers on the builders' radiance, independent of the film exposure.
GLINT, SLIT = 2.0, 1.77
FAN, AIR = 2.32, .82

def _area(name, pos, aim, watts, size, color, tilt=0.0, spread=180.0):
    name = 'LOOK_' + name
    old = bpy.data.objects.get(name)
    if old and old.get("LOOK_return"):
        data = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if not data.users:
            bpy.data.lights.remove(data)
    d = bpy.data.lights.new(name, 'AREA')
    d.energy, d.color = watts, color
    d.shape = 'RECTANGLE'
    d.size, d.size_y = size
    d.spread = radians(spread)
    d.cycles.max_bounces = 3
    ob = bpy.data.objects.new(name, d)
    base.group('LOOK').objects.link(ob)
    ob['LOOK_return'] = True
    ob.location = pos
    q = (Vector(aim)-Vector(pos)).to_track_quat('-Z', 'Y')
    ob.rotation_euler = (q @ Quaternion((0,0,1),radians(tilt))).to_euler()
    return ob


def _screen(lamp, target, angle, penumbra, ends=None):
    """Directional falloff of a diffuser seen past a metal shade.
    Sample the outgoing ray at the area source. The receiver can be moving,
    in shadow, or seen in an edge, with the same cut from the louvre.
    """
    lamp.data.use_nodes = True
    tree = lamp.data.node_tree
    em = next(n for n in tree.nodes if n.type == 'EMISSION')
    em.location = (180,10)
    next(n for n in tree.nodes if n.type == 'OUTPUT_LIGHT').location = (405,10)
    def new(kind, name, x, y):
        node = tree.nodes.new('ShaderNode' + kind)
        node.label = name
        node.location = (x,y)
        return node
    ray = new('NewGeometry','Source ray',-1000,180).outputs['Incoming']
    axis = Vector(target)-lamp.location
    def falloff(deg, shape, y, label):
        edge = Vector((cos(radians(deg)),0.,sin(radians(deg))))
        dot = new('VectorMath',label,-780,y)
        dot.operation = 'DOT_PRODUCT'
        dot.inputs[1].default_value = axis.cross(edge).normalized()
        tree.links.new(ray,dot.inputs[0])
        dist = new('Math','Distance from axis',-555,y)
        dist.operation = 'ABSOLUTE'
        tree.links.new(dot.outputs['Value'],dist.inputs[0])
        fall = new('MapRange','Penumbra',-350,y)
        fall.interpolation_type = 'SMOOTHSTEP'
        inner,outer,residual = shape
        for sock,v in zip(list(fall.inputs)[1:],(inner,outer,1.,residual)):
            sock.default_value = v
        tree.links.new(dist.outputs[0],fall.inputs[0])
        return fall.outputs[0]
    gain = falloff(angle,penumbra,200,'Across the slit')
    if ends:
        mul = new('Math','End shading',-105,40)
        mul.operation = 'MULTIPLY'
        tree.links.new(gain,mul.inputs[0])
        tree.links.new(falloff(90.,ends,-115,'End shields'),mul.inputs[1])
        gain = mul.outputs[0]
    tree.links.new(gain,em.inputs['Strength'])

def _station(scene):
    world = bpy.data.worlds.get('LOOK_Vacuum') or bpy.data.worlds.new('LOOK_Vacuum')
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value = (0,0,0,1)
    bg.inputs[1].default_value = 0.0
    scene.world = world
    # setup_shot owns the Sun's links, direction keys and interpolation.
    for name in ('BASE_LAMP_Spill', 'BASE_LAMP_Liner'):
        obj = bpy.data.objects.get(name)
        if obj:
            bpy.data.objects.remove(obj, do_unlink=True)
    sun = bpy.data.objects.get('BASE_LAMP_Sun')
    if sun:
        sun.data.energy = base.SUN_W
        sun.data.angle = radians(base.SUN_D)
        sun.data.color = (1.0,.958,.90)
    # The direct light drops to 1/6 beyond the slot, then the ends of
    # the shade attenuate the return toward the loose strap.
    aim = (.131,-.068,-.054)
    key = _area('Spill',(.369,-.213,.117),aim,.737,(.036,.011),
                (1.,.492,.212),-19,121)
    _screen(key,aim,-8,(.013,.048,.166),(.10,.255,.364))

    # Different sections of the liner return the light with different
    # colours. Keep their glancing angles away from the clear aperture.
    # Graze the turned corner. As the sheet lifts, the crease crosses
    # the brighter part of the return and casts a shadow on the leaf.
    page = (-.156,-.110,-.015)
    liner = _area('Liner',(-.342,-.164,.208),page,.445,(.031,.042),
                  (.643,.785,1.),25)
    _screen(liner,page,63,(.004,.043,.102))
    _area('Couch',(-.13,-.177,-.373),(.01,-.066,-.112),
          .141,(.206,.066),(.539,.67,1.),23)
    _area('Backwall',(-.172,-.285,.477),(.026,-.046,-.089),
          .257,(.274,.094),(.718,.968,1.),-29)
    ivory = _area('Enamel',(.515,-.364,-.18),(.0,-.054,-.046),
                  .319,(.156,.09),(1.,.863,.63),-24)
    _screen(ivory,(-.158,-.091,-.033),-28,(.038,.153,.23))

def _level(mat, factor, tint=None):
    """Adjust the source, leaving the roll, timing, masks and colours intact."""
    if not mat.use_nodes or not mat.node_tree:
        return
    tree = mat.node_tree
    for node in list(tree.nodes):
        if node.type == 'EMISSION':
            level, rgb = node.inputs['Strength'], node.inputs['Color']
        elif node.type == 'BSDF_PRINCIPLED':
            level = node.inputs['Emission Strength']
            rgb = node.inputs['Emission Color']
        else:
            continue
        ad = tree.animation_data
        action = ad and ad.action
        if tint and not rgb.is_linked and not (action and
                any(c.data_path == rgb.path_from_id('default_value') for c in action.fcurves)):
            col = rgb.default_value[:3]
            if max(col) > 0 and min(col) > .85*max(col):
                rgb.default_value = (*[a*b for a,b in zip(col,tint)],1.)
        if level.is_linked:
            previous = level.links[0].from_node
            if previous.get('LOOK_gain'):
                previous.inputs[1].default_value = factor
                continue
        else:
            path = level.path_from_id('default_value')
            if not action or not any(c.data_path == path for c in action.fcurves):
                level.default_value *= factor/node.get('LOOK_gain',1.)
                node['LOOK_gain'] = factor
                continue
        # Preserve the original keys and handles when inserting a trim.
        gain = tree.nodes.new('ShaderNodeMath')
        gain.label = 'LOOK radiance trim'
        gain['LOOK_gain'] = True
        gain.location = node.location - Vector((190,380))
        gain.operation = 'MULTIPLY'
        gain.inputs[1].default_value = factor
        if level.is_linked:
            tree.links.new(level.links[0].from_socket,gain.inputs[0])
        else:
            gain.inputs[0].default_value = level.default_value
            for fc in action.fcurves:
                if fc.data_path == path:
                    fc.data_path = gain.inputs[0].path_from_id('default_value')
        tree.links.new(gain.outputs[0],level)


def _fixture(pkg, name):
    """Matched lamp and housing share one reproducible manufacturing variation."""
    rand = Random('Columbia/' + pkg + '/' + name)
    v = rand.uniform(-1,1)
    tag = name.lower()
    if any(w in tag for w in ('legend','dial','panel','label')):
        # White legends, nominal 4800 K
        tint, trim = (1.,.757+.051*v,.571+.064*v), .77
    elif any(w in tag for w in ('pilot','indicator','signal')):
        tint, trim = None, .66
    else:
        # Cabin bulb, nominal 3200 K. Approximate +/- 300 K in linear RGB.
        tint, trim = (1.,.48+.055*v,.21+.058*v), .9
    trim *= {'ECHO':.56,'GLASS':.56,'LIFE':.45}.get(pkg,1.)
    return tint, trim*rand.uniform(.67,1.33)


def _practicals(scene):
    sky = ('EARTH','MOON','CORONA')
    # Future lamps can have animated power. Trim by stops above that power.
    used = set()
    for ob in scene.objects:
        if ob.type != 'LIGHT' or '_LAMP_' not in ob.name:
            continue
        pkg, name = ob.name.removeprefix('P_').split('_LAMP_',1)
        d = ob.data
        if pkg in ('BASE','LOOK') + sky or d in used or d.type == 'SUN':
            continue
        used.add(d)
        tint, gain = _fixture(pkg,name)
        if tint and max(d.color)-min(d.color) < .15 and not d.use_temperature:
            d.color = tint
        d.exposure += log2(gain/d.get('LOOK_gain',1.))
        d['LOOK_gain'] = gain
    for m in bpy.data.materials:
        if not m.users or '_EMIT_' not in m.name:
            continue
        pkg, name = m.name.removeprefix('P_').split('_EMIT_',1)
        if pkg in sky or pkg == 'ECHO':
            m.cycles.emission_sampling = 'NONE'
        if pkg == 'ECHO':
            _level(m, GLINT if 'screw' in name.lower() else SLIT)
        elif pkg == 'CORONA':
            _level(m,FAN)
        elif pkg == 'EARTH' and 'atmosphere' in name.lower():
            _level(m,AIR)
        elif pkg not in sky:
            tint, gain = _fixture(pkg,name)
            _level(m,gain,tint)


def _stock(scene):
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = EXPOSURE
    scene.render.compositor_device = 'CPU'
    c = scene.cycles
    c.use_denoising = c.use_light_tree = c.use_adaptive_sampling = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    c.denoising_use_gpu = True
    c.adaptive_min_samples = 24
    c.adaptive_threshold = .019
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_direct, c.sample_clamp_indirect = 28.,4.
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 6,2,4
    c.transmission_bounces, c.transparent_max_bounces = 6,16
    filmlook.motion_blur(scene, shutter=.5)
    filmlook.grade(scene,saturation=1.036,look=scene.view_settings.look)
    filmlook.lens(scene, grain=.024, grain_size=1.34, chroma=.25, halation=.11,
                  chromatic=.0011, distortion=-.0018, vignette=.38)
    # Very small veil from the illuminated glass, in front of the negative.
    # Keep it with the removable lens package. No volume in the vacuum.
    nt = scene.node_tree
    hal = nt.nodes['FILM_lens_halation']
    veil = nt.nodes.new('CompositorNodeGlare')
    veil.name = 'FILM_lens_scatter'
    veil.label = 'Weak scatter in the coated glass'
    veil.location = hal.location - Vector((0,390))
    veil.glare_type,veil.quality = 'BLOOM','HIGH'
    for key,value in [('Threshold',.07),('Smoothness',.06),('Size',.58),
                      ('Strength',.063),('Saturation',.81)]:
        veil.inputs[key].default_value = value
    nt.links.new(hal.inputs[0].links[0].from_socket,veil.inputs[0])
    nt.links.new(veil.outputs[0],hal.inputs[0])

def apply():
    scene = bpy.context.scene
    _station(scene)
    _practicals(scene)
    _stock(scene)
