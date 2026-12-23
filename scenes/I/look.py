"""I — two brow floods, light coming back through the glass, and one Sun.

All lengths are metres in the co-moving cabin. Directions of the site and
the solar disc are keyed by base and travel together through a shot reset.
"""
import math
import random

import bpy
from mathutils import Euler, Vector

import base
import filmlook


# Name, centre, target, aperture, full angle (degrees), watts, K, transmission.
# The CDR diffuser concentrates the warm beam on the hand and the near edge
# of Panel 4. The older pilot flood has a wider, weaker beam across Panel 1.
# The remaining ellipses approximate the finite patches of reflected light.
# Keep sources under the liner or inboard of the window seals. Glossy
# visibility stays on for the narrow edge returns on glass and black rubber.
RIG = (
    ('CDR', (.966,-1.321,5.365), (.157,-1.873,4.473),
     (.158,.073), 35, .115, 3410, (.702,.901,1.)),
    ('LMP', (-.926,-1.372,5.377), (.353,-1.925,5.205),
     (.183,.109), 106, .306, 2960, (.682,.885,1.)),
    # Filtered returns off the window reveals.
    ('Port', (.807,-1.561,4.91), (.45,-1.579,4.512),
     (.217,.129), 107, .139, 7680, (.744,.95,1.)),
    ('Starboard', (-.921,-1.399,4.883), (-.156,-1.677,4.369),
     (.252,.377), 69, .322, 7980, (.709,.925,1.)),
    # Pale pressure liner over the gauges.
    ('Liner', (.462,-1.313,5.351), (.234,-1.899,5.259),
     (.38,.193), 95, .158, 7160, (.791,.95,1.)),
    # A small reflection in the top corner of the DSKY glass.
    ('Shoulder', (-.327,-1.321,5.107), (-.04,-1.847,4.598),
     (.25,.309), 139, .032, 7570, (.78,.929,1.)),
    # Lower suit return over the boot, falling off before P5.
    ('Waist', (.618,-1.264,4.38), (1.081,-1.687,4.197),
     (.402,.43), 94, .119, 5490, (.849,.937,1.)),
    # The other white suit returns a little into the panel recesses.
    ('Chest', (-.125,-1.245,4.297), (-.08,-1.87,4.424),
     (.616,.264), 126, .052, 5140, (.855,.924,1.)),
)

# Sign of the window's X coordinate (0 averages the pair), and the
# fraction of each reflected patch that comes from the lunar surface.
RETURNS = {'Port': (1., .65), 'Starboard': (-1., .61), 'Liner': (0., .48),
           'Shoulder': (-1., .44), 'Waist': (1., .27), 'Chest': (-1., .23)}

# Multipliers of the builders' photometry. Keep a whole cell,
# register or legend bank together. Do not scatter individual segments.
GAIN = {
    'DSKY': dict(digits=.71, el=.65, divider=.60, prog=.59, activity=.64),
    'PANEL': dict(quantity=.43, legend=.56, digits=.76, minutes=.59,
                  rule=.69, scale=.64),
    'CABIN': dict(legend=.95),
}
WHITE = {'legend', 'el', 'rule', 'scale', 'pointer field', 'label', 'backlight'}
FLOOD = {'flood', 'bulb', 'incandescent', 'tungsten'}
SIGNAL = {'prog', 'quantity', 'contact', 'stop', 'caution', 'alarm', 'warning'}
SEED = 'I1969/'


def _space(scene):
    world = scene.world
    world.name = 'LOOK_Vacuum'
    world.color = (0., 0., 0.)
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    if bg:
        bg.inputs['Color'].default_value = (0., 0., 0., 1.)
        bg.inputs['Strength'].default_value = 0.

    # Take over the original keyed lamp. Its rotation ends on shared.LM_SUN
    # in the local axes of BASE_SITE. Solar white is the neutral reference
    # for this daylight negative, preserving the splice and the mare tint.
    sun = bpy.data.objects.get('BASE_SUN') or bpy.data.objects['LOOK_Sun']
    sun.name = sun.data.name = 'LOOK_Sun'
    sun.parent = base.site()
    sun.data.energy = base.SUN_ENERGY
    sun.data.angle = base.SUN_ANGLE
    sun.data.use_temperature = True
    sun.data.temperature = 5770
    sun.data.color = tuple(1 / c for c in sun.data.temperature_color)


def _reflected_light(lamp, side, fraction):
    """Return from a level plain as it comes up in the windows.

    The cosine-weighted solid angle of the ground is pi * (1 - normal.z)/2.
    Calibrate at the West sighting. Bake it into exposure so an insert can
    still trim the wattage independently. The practical floods stay steady.
    """
    if lamp.get('LOOK_cued'):
        return
    a, b, c = map(Vector, base.LM_WINDOW)
    n = (b-a).cross(c-a).normalized()
    n.x *= side
    def projected(frame):
        return 1. - (Euler(base.pose(frame)[1]).to_matrix() @ n).z
    reference = projected(base.WEST_FRAME)
    for frame in range(0, base.SPLICE + 5, 4):
        relative = projected(frame) / reference
        lamp.exposure = math.log2(1. + fraction*(relative-1.))
        lamp.keyframe_insert('exposure', frame=frame)
    base.linear(lamp)
    base.clock(lamp)
    lamp['LOOK_cued'] = True


def _cabin(scene):
    for ob in list(scene.objects):
        if ob.type == 'LIGHT' and ob.name.startswith('BASE_FLOOD'):
            bpy.data.objects.remove(ob, do_unlink=True)
    for label, pos, target, size, angle, power, temp, cover in RIG:
        name = 'LOOK_' + label
        ob = bpy.data.objects.get(name)
        if ob is None:
            ob = bpy.data.objects.new(name, bpy.data.lights.new(name, 'AREA'))
            scene.collection.objects.link(ob)
        ob.location = pos
        ob.rotation_euler = (Vector(target)-Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        lamp = ob.data
        lamp.shape = 'ELLIPSE'
        lamp.size, lamp.size_y = size
        lamp.spread = math.radians(angle)
        lamp.energy = power
        lamp.use_temperature = True
        lamp.temperature = temp
        lamp.color = cover
        lamp.cycles.max_bounces = 2 if label in ('CDR', 'LMP') else 1
        if label in RETURNS:
            _reflected_light(lamp, *RETURNS[label])


def _curve(data, path):
    ad = data.animation_data
    if ad and ad.action:
        return ad.action.fcurves.find(path)


def _balance_strength(tree, socket, gain):
    if socket.is_linked:
        # Leave the builder's factors, masks and keyed source untouched.
        source = socket.links[0].from_socket
        scale = tree.nodes.new('ShaderNodeMath')
        scale.name = 'LOOK_Lamp gain'
        scale.operation = 'MULTIPLY'
        scale.location = socket.node.location + Vector((-212., -285.))
        scale.inputs[1].default_value = gain
        tree.links.new(source, scale.inputs[0])
        tree.links.new(scale.outputs[0], socket)
        return
    fc = _curve(tree, socket.path_from_id('default_value'))
    if not fc:
        socket.default_value *= gain
        return
    # Uniform vertical scaling preserves blackouts, detents and timing.
    for p in fc.keyframe_points:
        p.co.y *= gain
        p.handle_left.y *= gain
        p.handle_right.y *= gain
    fc.update()


def _white(tree, socket, kelvin):
    # Ratio of Blender's temperature colours to 5770 K, linearised separately
    # for bulb and EL ranges. Preserve printed ink and painted masks.
    if socket.is_linked or _curve(tree, socket.path_from_id('default_value')):
        return
    rgb = socket.default_value[:3]
    if min(rgb) < .62 * max(rgb):
        return
    if kelvin < 4000:
        k = (kelvin - 3200.) / 300.
        tint = (1.509-.116*k, .888+.031*k, .357+.088*k)
    else:
        k = (kelvin - 4800.) / 300.
        tint = (1.12-.046*k, .98+.009*k, .788+.071*k)
    socket.default_value = tuple(a*b for a,b in zip(rgb,tint)) + (1.,)


def _kind(label):
    name = label.lower().partition('.')[0].replace('_', ' ').replace('-', ' ')
    if name.startswith('pointer field'):
        return 'pointer field'
    word = name.strip().partition(' ')[0].rstrip('0123456789')
    return {'legends': 'legend', 'labels': 'label', 'rules': 'rule',
            'scales': 'scale', 'digit': 'digits'}.get(word, word)


def _practicals(scene):
    # Seed by full datablock name so adding a lamp cannot relight its peers.
    # The lamp's exposure scales the entire energy animation, even at zero.
    for ob in scene.objects:
        if ob.type != 'LIGHT' or '_LAMP_' not in ob.name:
            continue
        lamp = ob.data
        if lamp.get('LOOK_balanced'):
            continue
        pkg, label = ob.name.split('_LAMP_', 1)
        kind = _kind(label)
        rng = random.Random(SEED + ob.name)
        default = {'DSKY':.61, 'PANEL':.68, 'CABIN':.84}.get(pkg, .82)
        scale = default * (.75 if kind in WHITE else 1.)
        if not _curve(lamp, 'exposure'):
            lamp.exposure += math.log2(scale * rng.uniform(2/3, 4/3))
        if (kind not in SIGNAL and not lamp.use_temperature and
                max(lamp.color) - min(lamp.color) < .07):
            panel = pkg in ('DSKY', 'PANEL') and kind not in FLOOD
            nominal = 4800 if kind in WHITE or panel else 3200
            lamp.use_temperature = True
            lamp.temperature = nominal + rng.uniform(-300, 300)
        lamp.cycles.max_bounces = 1
        lamp['LOOK_balanced'] = True

    for mat in bpy.data.materials:
        if not mat.users or not mat.use_nodes or '_EMIT_' not in mat.name:
            continue
        if mat.get('LOOK_balanced'):
            continue
        pkg, label = mat.name.split('_EMIT_', 1)
        kind = _kind(label)
        rng = random.Random(SEED + mat.name)
        gain = GAIN.get(pkg, {}).get(kind)
        if gain is None:
            default = {'CABIN':.8, 'PANEL':.68, 'DSKY':.74}.get(pkg, .85)
            if kind in SIGNAL:
                gain = default * .83
            else:
                gain = default * rng.uniform(2/3, 4/3)
        temp = (3200 if kind in FLOOD else 4800) + rng.uniform(-300, 300)
        tree = mat.node_tree
        for node in list(tree.nodes):
            if node.type == 'BSDF_PRINCIPLED':
                color, power = node.inputs['Emission Color'], node.inputs['Emission Strength']
            elif node.type == 'EMISSION':
                color, power = node.inputs['Color'], node.inputs['Strength']
            else:
                continue
            _balance_strength(tree, power, gain)
            if kind in WHITE or kind in FLOOD:
                _white(tree, color, temp)
        # Preserve self-light and reflections. Exclude thousands of tiny EL
        # triangles from explicit sampling. The warning lenses keep their MIS.
        if kind in WHITE or kind in ('digits', 'minutes', 'divider', 'activity'):
            mat.cycles.emission_sampling = 'NONE'
        mat['LOOK_balanced'] = True


def _camera_chain(sc):
    sc.render.compositor_device = 'CPU'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = base.SPLICE_EXPOSURE
    c = sc.cycles
    samples = c.samples
    filmlook.quality(sc, 'medium', threshold=.034)
    c.samples = samples
    c.max_bounces = 5
    c.diffuse_bounces = 2
    c.glossy_bounces = 3
    c.transmission_bounces = 4
    c.transparent_max_bounces = 14
    c.sample_clamp_direct = 35
    c.sample_clamp_indirect = 4
    filmlook.motion_blur(sc, .5)
    # No haze. Keep the calibrated gate and the J splice rectilinear.
    filmlook.lens(sc, grain=.022, grain_size=1.36, chroma=.18, halation=.13,
                  chromatic=0., distortion=0., vignette=0.)
    # Threshold is in linear light *before* the +2.2 exposure. Limit the
    # return through the emulsion to overloads, above the sunward rock faces.
    bloom = sc.node_tree.nodes['FILM_lens_halation']
    bloom.inputs['Threshold'].default_value = .375
    bloom.inputs['Smoothness'].default_value = .24
    bloom.inputs['Size'].default_value = .49
    bloom.inputs['Tint'].default_value = (1., .51, .245, 1.)


def apply():
    scene = bpy.context.scene
    _space(scene)
    _cabin(scene)
    _practicals(scene)
    _camera_chain(scene)
