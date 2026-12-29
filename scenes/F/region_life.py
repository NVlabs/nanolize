"""The length of a minute | LIFE | Three parts of one optical return.

Only the sources belong to LIFE. All interruptions, reflections, defocus and
motion blur happen in the set. Marks use the continuous F timeline. Energy
envelopes are in mW before the pupil transmission and Cycles normalization.
No dependencies on other packages. All cues are on native Blender actions.
"""
import math

import bpy
from mathutils import Quaternion, Vector

import base


# Independent trims. Gains multiply the entire passage, including the fades.
GUARD_GAIN = .798
HAND_GAIN = .866
REEL_GAIN = .945
HAND_OFFSET = (0., 0., 0.)   # metres at the knuckles, released before the lip
REEL_OFFSET = (0., 0.)       # metres on the flanges, X and Y
THROW_EARLY = 0.             # X shift of the virtual source only, before the cut
THROW_LATE = 0.              # same, after the cut
BEFORE, AFTER = base.CUT - .7, base.CUT - .3

# Three AREA lights. No stochastic variation. Nominal colour temperature,
# then the glass and a slightly greener reflection in the blue-grey opening.
KELVIN = 8500
COLD = (.694, .797, .774)
SKIN_RETURN = (.501, .797, .836)
RETURN = (.523, .864, .844)

# Fractional transmittance vs coordinate on the emitting area. The guard
# loses part of its return in the middle. The deck sees the pupil reversed.
ACROSS = ((0,.012), (.18,.27), (.39,.68), (.64,1.), (.78,.99), (.92,.51), (1,.015))
ALONG = ((0,.02), (.12,.52), (.31,1), (.49,.91), (.76,.53), (.91,.18), (1,.01))
INTERRUPTED = ((0,.01), (.10,.35), (.23,.56), (.32,.20), (.37,.009),
               (.51,.008), (.55,.03), (.64,.82), (.68,.93), (.85,.31), (1,.01))
SLIVER = ((0,.01), (.12,.032), (.22,.069), (.38,.085), (.49,.161),
           (.576,.705), (.62,1), (.68,.642), (.733,.155), (.798,.050), (1,.003))
KNUCKLE = ((0,.01), (.13,.095), (.28,.20), (.45,.67), (.61,1.),
           (.68,.86), (.81,.13), (.91,.075), (1,.015))
REAR_PUPIL = ((0,.09), (.08,.69), (.21,.89), (.41,.96), (.71,1), (.9,.93), (1,.31))
FOCAL_DISTANCE = .253
LONG_FOCUS = .885                      # relative to lateral convergence
CROSS_ANGLE, LONG_ANGLE = .0063, .051   # direction cosines, around each ray
TRAIL = .194                           # positive for a slower fall on the -X side


def _pupil(light, across, along):
    """Feather both axes of the emitter itself, in its own UVs."""
    light.use_nodes = True
    tree = light.node_tree
    nodes, link = tree.nodes, tree.links.new
    uv = nodes.new('ShaderNodeTexCoord')
    uv.location = (-1170, 80)
    xy = nodes.new('ShaderNodeSeparateXYZ')
    xy.location = (-970, 80)
    link(uv.outputs['UV'], xy.inputs[0])
    product = nodes.new('ShaderNodeMath')
    product.location = (-435, 55)
    product.operation = 'MULTIPLY'
    for i, shape in enumerate((across, along)):
        node = nodes.new('ShaderNodeValToRGB')
        node.label = ('Across pupil', 'Along pupil')[i]
        node.location = (-759, 200 - i*307)
        ramp = node.color_ramp
        ramp.interpolation = 'B_SPLINE'
        ramp.elements.remove(ramp.elements[1])
        for j, (position, power) in enumerate(shape):
            e = ramp.elements.new(position) if j else ramp.elements[0]
            e.color = (power, power, power, 1)
        link(xy.outputs[i], node.inputs[0])
        link(node.outputs[0], product.inputs[i])
    return xy.outputs, product.outputs[0]


def _dispersion(light, position):
    """Very slight blue bias to the advancing side of the glass return."""
    tree = light.node_tree
    tint = tree.nodes.new('ShaderNodeValToRGB')
    tint.label = 'Edge transmission'
    tint.location = (484, 210)
    ramp = tint.color_ramp
    ramp.interpolation = 'B_SPLINE'
    ramp.elements[0].color = (.53,.82,1.,1)
    ramp.elements[1].color = (1.,.96,.81,1)
    ramp.elements.new(.48).color = (1.,1.,1.,1)
    tree.links.new(position, tint.inputs[0])
    tree.links.new(tint.outputs[0], tree.nodes['Emission'].inputs['Color'])


def _converge(light, uv, transmission):
    """Focus the reflected fan more across the spokes than along the deck.

    A narrow flat source alone goes black from a small change of eye. The
    wider virtual aperture sends a range of grazing directions into the same
    narrow footprint. The preferred lateral direction cosine varies as -u/f
    with distance u across the source. A weaker focus along the second axis
    helps the ray clear the hub. The slight roll of the lamp shears the
    return across the metal.
    """
    tree = light.node_tree
    link = tree.links.new

    def vector(op, xy, a, b=None):
        node = tree.nodes.new('ShaderNodeVectorMath')
        node.operation, node.location = op, xy
        link(a, node.inputs[0])
        if isinstance(b, tuple):
            node.inputs[1].default_value = b
        elif b is not None:
            link(b, node.inputs[1])
        return node.outputs['Value' if op == 'DOT_PRODUCT' else 'Vector']

    def scalar(op, xy, *args):
        node = tree.nodes.new('ShaderNodeMath')
        node.operation, node.location = op, xy
        for socket, value in zip(node.inputs, args):
            if isinstance(value, (float, int)):
                socket.default_value = value
            else:
                link(value, socket)
        return node.outputs[0]

    geo = tree.nodes.new('ShaderNodeNewGeometry')
    geo.location = (-1480,-530)
    normal, ray = geo.outputs['Normal'], geo.outputs['Incoming']
    u = vector('CROSS_PRODUCT', (-1300,-550), normal, (0,0,1))
    u = vector('NORMALIZE', (-1100,-550), u)
    v = vector('CROSS_PRODUCT', (-880,-855), u, normal)
    a = vector('DOT_PRODUCT', (-676,-525), u, ray)
    b = vector('DOT_PRODUCT', (-676,-851), v, ray)
    slope = light.size / FOCAL_DISTANCE
    offset = scalar('MULTIPLY_ADD', (-452,-281), uv['X'], slope, -slope*.5)
    offset.node.label = 'Across the flange'
    x = scalar('ADD', (-262,-451), offset, a)
    x = scalar('DIVIDE', (-66,-451), x, CROSS_ANGLE)
    depth = light.size_y * LONG_FOCUS / FOCAL_DISTANCE
    along = scalar('MULTIPLY_ADD', (-449,-1100), uv['Y'], depth, -depth*.5)
    along.node.label = 'Along the deck'
    y = scalar('ADD', (-248,-870), b, along)
    y = scalar('DIVIDE', (-66,-870), y, LONG_ANGLE)

    # The lower lip of the optical stop cuts rays that skim too close
    # to horizontal. Keep the long falloff on the side facing the hub.
    opening = scalar('MULTIPLY_ADD', (108,-1150), y, -.49, .942)
    opening.node.label = 'Slot clearance'
    opening = scalar('MAXIMUM', (298,-1150), opening, .20)
    opening = scalar('MINIMUM', (484,-1150), opening, 1.31)
    y = scalar('DIVIDE', (680,-865), y, opening)
    _dispersion(light, scalar('MULTIPLY_ADD', (136,153), x, .28, .5))
    # Positive u points toward the nose. Ease that shoulder and let the
    # other one cut a little quicker, as at the hand.
    width = scalar('MULTIPLY_ADD', (110,-155), x, TRAIL, 1)
    width.node.label = 'Trailing shoulder'
    width = scalar('MAXIMUM', (300,-155), width, .3)
    x = scalar('DIVIDE', (496,-410), x, width)
    radius2 = scalar('MULTIPLY', (877,-825), y, y)
    radius2 = scalar('MULTIPLY_ADD', (1059,-522), x, x, radius2)
    # Long, dim skirts join the specular core to the darker metal.
    w = scalar('MULTIPLY_ADD', (1240,-422), radius2, 1.85, 1)
    w = scalar('MULTIPLY', (1425,-422), w, w)
    w = scalar('DIVIDE', (1610,-422), 1., w)
    return scalar('MULTIPLY', (1610,-91), transmission, w)


def _area(group, name, width, length, angle, rgb=COLD, *,
          across=ACROSS, along=ALONG, focus=False):
    label = 'LIFE_LAMP_' + name
    light = bpy.data.lights.new(label, 'AREA')
    lamp = bpy.data.objects.new(label, light)
    group.objects.link(lamp)
    lamp.rotation_mode = 'QUATERNION'
    light.use_temperature = True
    light.temperature = KELVIN
    light.color = rgb
    light.shape = 'RECTANGLE'
    light.size, light.size_y, light.spread = width, length, angle
    light.cycles.max_bounces = 1
    light.volume_factor = 0.0

    uv, strength = _pupil(light, across, along)
    tree = light.node_tree
    emit = tree.nodes['Emission']
    if focus:
        strength = _converge(light, uv, strength)
        emit.location = (1810,-92)
        tree.nodes['Light Output'].location = (2010,-92)
    tree.links.new(strength, emit.inputs['Strength'])
    return lamp


def _sweep(lamp, path, gain, envelope):
    """Store only native keys. Keep quaternion signs continuous across cues."""
    prev = None
    for f, origin, target, roll in path:
        ray = Vector(target) - Vector(origin)
        q = ray.to_track_quat('-Z', 'Y') @ Quaternion((0,0,1), math.radians(roll))
        if prev and q.dot(prev) < 0:
            q.negate()
        prev = q
        lamp.location = origin
        lamp.rotation_quaternion = q
        lamp.keyframe_insert('location', frame=f)
        lamp.keyframe_insert('rotation_quaternion', frame=f)
    for f, mw in envelope:
        lamp.data.energy = mw * gain * .001
        lamp.data.keyframe_insert('energy', frame=f)
    for owner in (lamp, lamp.data):
        base.sequence(owner)
        action = owner.animation_data.action
        if not action.name.startswith('LIFE_'):
            action.name = lamp.name + '_Sweep'


def _guard(group):
    lamp = _area(group, 'Guard', .0085, .146, .051, along=INTERRUPTED)
    x, y, z = base.SCAN
    path = []
    # Pass the brass and pick up the green rails. Return low and slowly,
    # running out of light against the upright before the digits reach 03.
    # Aim relative to SCAN. The last pair shifts the incident angle by
    # moving the source in X and Z relative to that mark.
    for f, dx, dz, roll, tx, tz in [
        (-14,-.419,.074,16, -.09, .022), (16,-.338,.045,17, -.14, .016),
        (44,-.246,.015,15, -.218, -.018), (71,-.085,.016,14, -.223, .042),
        (81,-.047,-.008,15, -.192, .032), (90,-.010,-.006,13, -.123, .039),
        (103,.038,-.009,10, -.014, .055), (123,.078,-.040,7, .056, .073),
        (163,.103,-.082,4, -.035, -.02),
        (560,-.137,.003,21, .058, .007), (605,-.057,-.003,19, .069, .065),
        (640,-.014,-.009,17, .047, .025), (668,.038,-.013,14, .039, .086),
        (690,.080,-.018,8, .012, .074), (727,.092,-.020,6, .008, -.024),
        (850,.127,-.041,3, .004, -.01)]:
        p = (x+dx, y, z+dz)
        at = (p[0]+tx, base.GUARD_Y-.315, p[2]+tz)
        path.append((f, at, p, roll))
    _sweep(lamp, path, GUARD_GAIN, [
        (-14,0), (17,16), (46,28), (71,42), (86,73), (96,64),
        (111,26), (136,0), (557,0), (616,25), (646,32), (670,20),
        (687,6.5), (706,0), (850,0)])


def _hand(group):
    lamp = _area(group, 'Fingers', .0098, .083, .0085, SKIN_RETURN, across=SLIVER, along=KNUCKLE)
    # The advancing edge is cool on warm skin. Ease the blue and green
    # as it strikes the polished knurl, before it reaches the painted lip.
    tree = lamp.data.node_tree
    tint = tree.nodes['Emission'].inputs['Color']
    for f, transmission in [(278,(.97,.98,1,1)),(293,(1.,1.,1.,1)),
                            (306,(1.,.87,.90,1)), (315,(1.,.84,.84,1))]:
        tint.default_value = transmission
        tint.keyframe_insert('default_value', frame=f)
    base.sequence(tree)
    tree.animation_data.action.name = lamp.name + '_Transmission'
    grip = Vector(base.GRIP) + Vector(HAND_OFFSET)
    wrist = Vector(base.WRIST)
    lip = Vector(base.SLOT) + Vector((0,0,base.SLOT_H/2))
    path = []
    # First rake across the crests, then let the foot of the light clear
    # the hand and shear off against the top of the opening. On F306–310
    # aim for the knurl, 26 mm aft of the spindle.
    # Leave the lift off the index and the catch on the lip out of phase.
    for f, target, offset, roll in [
        (182, wrist, (.124,-.168,.196), -18),
        (253, wrist+Vector((.040,.047,-.004)), (.144,-.184,.212), -21),
        (271, grip+Vector((-.066,-.059,.034)), (.260,-.088,.231), -31),
        (282, grip+Vector((-.049,-.059,.020)), (.248,-.093,.249), -35),
        (290, grip+Vector((-.032,-.050,.012)), (.247,-.129,.229), -34),
        (298, grip+Vector((-.010,-.043,.002)), (.239,-.108,.210), -37),
        (304, grip+Vector((.014,-.024,.007)), (.245,-.058,.158), -57),
        (307, grip+Vector((.025,-.006,.006)), (.247,-.026,.136), -61),
        (310, grip+Vector((.026,-.007,-.005)), (.218,-.054,.120), -54),
        (313, grip+Vector((.015,-.018,-.036)), (.157,-.165,.116), -46),
        (317, lip+Vector((-.058,-.049,.028)), (.130,-.335,.086), -32),
        (321, lip+Vector((-.105,0,.005)), (.198,-.400,.076), -29),
        (328, lip+Vector((-.154,0,-.025)), (.208,-.416,.105), -24),
        (349, lip+Vector((-.213,0,-.084)), (.198,-.436,.153), -17)]:
        path.append((f, target+Vector(offset), target, roll))
    _sweep(lamp, path, HAND_GAIN, [
        (1,0), (254,0), (264,1.6), (273,8.7), (289,12.6), (300,14.7),
        (306,14.2), (311,9.1), (319,3.2), (323,1.85), (331,0), (850,0)])


def _reels(group):
    lamp = _area(group, 'Glint', .078, .022, .42, RETURN, across=REAR_PUPIL,
                 along=tuple((1-x,p) for x,p in ALONG[::-1]), focus=True)
    lamp.data.diffuse_factor = .42
    margin = lamp.data.size/2 + .002
    path = []
    # Marks on REEL_TOP relative to the slot centre X and spindle Y.
    # F, dX, dY, lateral throw back to the source (metres), roll (degrees).
    # Change the angle between exposures while matching the same spoke
    # near 32.825. After the first pair, ease back by 2 mm. The
    # sweep reaches 32.94 on F414. Rise toward the next spoke as it
    # levels, cross the two hems, then walk out onto the take-up reel.
    for f, dx, dy, throw, roll in [
        (279,-.132,-.014,-.070,4), (322,-.157,-.054,-.049,6),
        (338,-.174,-.051,-.036,6), (BEFORE,-.175,-.056,-.037,6),
        (AFTER,-.174,-.066,.033,4), (363,-.168,-.065,.031,4),
        (371,-.170,-.068,.026,3), (391,-.128,-.070,.036,-4),
        (414,-.060,-.046,.035,-8), (421,-.044,-.040,.025,-7),
        (430,-.023,-.020,.033,-7),
        (448,.024,-.033,.026,-12), (467,.067,-.054,.022,-9),
        (503,.136,-.068,.012,-1), (541,.184,-.080,.007,1)]:
        x = base.SLOT[0] + dx + REEL_OFFSET[0]
        y = base.REELS[0][1] + dy + REEL_OFFSET[1]
        sx = x + throw + (THROW_EARLY if f <= BEFORE else THROW_LATE)
        sx = min(base.RETURN_X[1]-margin, max(base.RETURN_X[0]+margin, sx))
        path.append((f, (sx,*base.RETURN_YZ), (x,y,base.REEL_TOP), roll))
    _sweep(lamp, path, REEL_GAIN, [
        (1,0), (316,0), (326,4), (337,23), (BEFORE,38), (AFTER,12.0),
        (356,7.5), (375,5.6), (388,4.7), (398,6.4), (414,8.2), (430,10),
        (439,12), (447,8.2), (464,4), (478,2.9), (495,1.5), (506,.98),
        (523,0), (850,0)])


def build():
    group = bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(group)
    _guard(group)
    _hand(group)
    _reels(group)
