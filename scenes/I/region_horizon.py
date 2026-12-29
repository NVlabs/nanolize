"""Fort-Lamy outside the graded strip. Distances in base.field() local metres.

The lens travels down -X. In S3 it looks across the +Y tree line at grazing
incidence. FRONT and BACK give stand centres. The open parts of the two
lines are part of the composition.

S1: profile and overrun shape the first 200 m beyond BX. earth reads their
    point attributes. rolled_soil blends out into the shoulders.
S2: for the strip of green seen either side of the tyre, see plant_plan,
    particularly FRONT in x -400..+120. All vegetation uses instances.
S3: BREATHS and NEAR_BREAKS are sightline breaks. BARE_CHANNEL interrupts
    the grass under them. Adjust the dust in weathered_green and far_leaf
    after checking the shot with the selected atmosphere.
All motion is on the field parent or stored in two synchronized actions.
"""
import math
from math import cos, sin, pi, tau, exp
from random import Random

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from mathutils import Euler, Vector
import base
import shared

PREFIX = "HORIZON_"
LAND_SEED, TREE_SEED, PLANT_SEED, TUFT_SEED = 591, 1373, 7621, 4223
TREE_TOTAL, RIVER_TOTAL, SCRUB_TOTAL = 560, 44, 220
BARE, LEANING, CUT, GREY = 12, 7, 4, 4
# Longitudinal spans, lateral offsets, drift and widths of the grade scars.
RUNS = ((-3, 81, 24., .17, 1.20), (4, 57, 31., .058, .71), (35, 146, 10., -.13, 1.74),
        (13, 122, -14., -.133, .97), (21, 71, -11., -.312, .67), (57, 155, 42., -.18, 2.99))
# Dried runoff across the fall of the grade. Distance beyond threshold at
# the head, start/end y, longitudinal drift, width and strength.
SCOURS = ((17., -3., -42., .59, 1.07, .88), (24., -16., -32., -.17, .76, .64),
          (39., 6., 51., .26, 1.25, .62), (46., 26., 56., -.45, .97, .85),
          (54., -6., -45., .43, 1.42, .77), (63., -18., -36., .87, .85, .75),
          (83., 9., 61., .12, 2.56, .92))
RILL_SEED, RILL_PATCHES = 3122, 9
# Tufts on the broken outer roll of fines at the top of the shoulder.
# y, length, cross-slope spread, height and number of roots.
ROLL_SEED = 6082
ROLL_GROWTH = ((28.7, .55, .19, .19, 13), (31.2, 1.75, .33, .35, 38),
               (39.5, 1.85, .58, .44, 56), (43.8, .85, .37, .25, 35),
               (51., 5.1, 1.3, .34, 79), (68., 3.7, .92, .48, 47))
GRASS_FORMS, END_ISLANDS, STONE_PATCHES = 7, 186, 227
CHANNELS = ((-571, -98, 124., .032), (-79, 401, 127., .013), (317, 904, 164., -.047))
CLEARING_TUFTS = ((26, 31, 2.8, .45, .048, .56), (29, 34, .92, .7, .31, .63),
             (65, 23, 2.85, .64, .19, .48), (49, -19, 4.96, .39, -.32, .56),
             (70, -17.4, 3.31, .79, -.32, .58), (85, 4, 4.94, .9, -.13, .49),
             (91, 0, 1.93, .7, .26, .63), (96, 6.7, 2.44, .32, .31, .4))
# Drainage interruptions in the closer channel, (x centre at y=130, half-width).
BARE_CHANNEL = ((-434.5, 4.9), (-240., 3.2), (-137., 6.4), (66., 3.3), (111., 4.7), (355., 4.2))
PARK_ANGLES = (-.31, .16)
W = base.VERGE_OUT
Z = base.PLAINS_Z
AX, BX = base.END, base.THRESHOLD
X0, X1 = base.FIELD_X
Y0, Y1 = base.FIELD_Y
# x,y,radius across the stand. Dry breaks between the folds on the +Y
# side are wider where the tip sits during the end of the tracking move.
FRONT = (
    (-2260, 235, 31), (-1910, 163, 22), (-1730, 264, 40), (-1480, 218, 27),
    (-1080, 320, 35), (-810, 211, 29), (-647, 169, 40), (-549, 268, 45),
    (-478, 157, 35), (-378, 228, 37), (-316, 263, 19), (-302, 165, 20),
    (-241, 196, 35), (-182, 177, 15), (-156, 268, 43), (-112, 156, 23),
    (-64, 238, 41), (-29, 178, 21), (39, 205, 31), (96, 157, 19),
    (122, 263, 49), (157, 199, 37), (204, 162, 34), (265, 239, 25),
    (310, 177, 36), (381, 261, 33), (444, 201, 22), (515, 176, 48),
    (618, 231, 43), (752, 165, 23), (917, 251, 45), (1220, 159, 34),
    (-2200, -180, 32), (-1740, -233, 28), (-1340, -163, 28), (-890, -217, 49),
    (-570, -290, 18), (-367, -163, 28), (-198, -224, 42), (-62, -191, 50),
    (102, -258, 27), (312, -172, 59), (566, -208, 32), (830, -157, 31), (1280, -218, 46))
BACK = (
    (-2210, 570, 75), (-1650, 489, 55), (-1150, 645, 62), (-815, 450, 47),
    (-661, 511, 61), (-518, 366, 52), (-410, 448, 58), (-299, 383, 34),
    (-133, 367, 57), (-52, 469, 73), (68, 427, 63), (194, 360, 41),
    (272, 436, 67), (372, 390, 46), (467, 521, 74), (562, 428, 71),
    (694, 392, 56), (788, 474, 41), (926, 378, 64), (1050, 489, 62),
    (1112, 372, 42), (1240, 424, 49), (1420, 548, 51),
    (-1980, -428, 72), (-986, -355, 51), (-398, -553, 81), (440, -496, 99))
DENSE = (9, 12, 16, 21, 22, 24)
PALE_GROUP = 16
# Three open swathes in the near line. As the tip settles in S3 these
# reach its projection at about f1, f56 and f112 respectively.
BREATHS = ((-346., 1.754, 11.), (-536., 1.656, 14.), (-710., 1.584, 14.))
# Two shallower breaks through the first belt alone. Leave the dusty
# second belt intact in projection when the angle of the nose changes.
NEAR_BREAKS = ((-444., 1.722, 26.), (-490., 2.869, 30.))
DRY = ((-2110, 208, 62), (-745, 175, 28), (-580, 198, 22), (-444, 204, 19),
       (-198, 211, 13), (-2, 187, 13), (344, 230, 12), (560, 209, 11), (675, 191, 23))
THICKET_FORMS = 6
THICKET_COUNT, DISTANT_SCRUB, BANK_THICKETS = 905, 1750, 1620
BRUSH_SEED, BRUSH_FORMS, BRUSH_DRIFTS = 13091, 5, 137
SILT_SEED, SILT_FORMS = 6733, 6
SILT_SPOTS, SILT_BLADES = 29, 14
WASH_FANS = 126

# canopy radius, fork height, skirt height, arch height, primary limbs
TYPES = (
    (4.7, 1.47, 3.6, 2.55, 8), (3.3, 1.61, 2.45, 3.7, 7),
    (5.3, 2.20, 4.02, 2.18, 8), (3.9, 1.43, 2.8, 3.2, 7),
    (4.8, 1.62, 3.5, 2.3, 8), (3.4, 1.20, 2.3, 3.7, 7),
    (3.55, 1.04, 2.6, 3.4, 7), (4.3, 1.29, 3.45, 2.35, 8),
    (4.65, 1.75, 3.2, 2.7, 7), (3.65, 1.50, 2.75, 3.35, 8),
    (4.5, 1.30, 3.1, 2.6, 7),   # seasonal leaf loss
    (5.6, 1.86, 3.35, 2.52, 8))  # silver leaf
UP = Vector((0, 0, 1))


def named(label):
    return PREFIX + label


def colour(s):
    return shared._linear('#'+s) if isinstance(s, str) else s


def material(label, rgb, rough=.79, metal=0.):
    mat = bpy.data.materials.new(named(label))
    mat.use_nodes = True
    p = mat.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = colour(rgb)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    mat.diffuse_color = colour(rgb)
    return mat


def mesh(label, verts, faces, mats=(), ids=()):
    data = bpy.data.meshes.new(named(label))
    data.from_pydata(verts, [], faces)
    for m in mats:
        data.materials.append(m)
    if ids:
        data.polygons.foreach_set('material_index', ids)
    data.update()
    return data


def put(col, label, data, xyz=(0, 0, 0)):
    obj = bpy.data.objects.new(named(label), data)
    col.objects.link(obj)
    obj.parent = base.field()
    obj.location = xyz
    return obj


class Parts:
    """Batch small elements of a single prototype."""
    def __init__(self):
        self.v, self.f, self.m = [], [], []

    def face(self, pts, mat):
        i = len(self.v)
        self.v.extend(pts)
        self.f.append(tuple(range(i, len(self.v))))
        self.m.append(mat)

    def sweep(self, line, radii, mat, sides=5, caps=False):
        line = [Vector(q) for q in line]
        tangent = (line[-1]-line[0]).normalized()
        u = tangent.orthogonal().normalized()
        v = tangent.cross(u)
        offsets = [cos(tau*j/sides)*u+sin(tau*j/sides)*v for j in range(sides)]
        start = len(self.v)
        for i, (p, r) in enumerate(zip(line, radii)):
            k = len(self.v)
            self.v.extend([p+r*q for q in offsets])
            if i:
                for j in range(sides):
                    a, b = k+j, k+(j+1)%sides
                    self.f.append((a-sides, b-sides, b, a))
                    self.m.append(mat)
        if caps:
            self.f.extend([tuple(reversed(range(start, start+sides))), tuple(range(k, k+sides))])
            self.m.extend([mat, mat])

    def data(self, label, mats):
        return mesh(label, self.v, self.f, mats, self.m)


def flow(nt, socket, velocity, label):
    """A single field-space translation on the landing clock."""
    for f in (-4, 390):
        t = f/base.FPS
        socket.default_value = tuple(v*t for v in velocity)
        socket.keyframe_insert('default_value', frame=f)
    nt.animation_data.action.name = named(label)
    for fc in nt.animation_data.action.fcurves:
        for point in fc.keyframe_points:
            point.interpolation = 'LINEAR'
    base.sync(nt)


def breeze():
    """One gust pattern advects downwind through all the understory.
    Nominal 3 m/s from true 200 degrees. Only the flexible growth yields.
    """
    g = bpy.data.node_groups.new(named('Breeze'), 'GeometryNodeTree')
    g.interface.new_socket(name='Strength', in_out='OUTPUT', socket_type='NodeSocketFloat')
    n, l = g.nodes.new, g.links.new
    position = n('GeometryNodeInputPosition')
    shift = n('ShaderNodeVectorMath')
    shift.operation = 'ADD'
    l(position.outputs['Position'], shift.inputs[0])
    flow(g, shift.inputs[1], tuple(-v for v in base.WIND), 'Understory')
    t = n('ShaderNodeTexNoise')
    t.inputs['Scale'].default_value = .275
    t.inputs['Roughness'].default_value = .47
    t.inputs['Detail'].default_value = 2.1
    l(shift.outputs[0], t.inputs['Vector'])
    response = n('ShaderNodeMapRange')
    response.inputs[1].default_value = .24
    response.inputs[2].default_value = .78
    response.inputs[3].default_value = -.23
    response.inputs[4].default_value = 1.
    l(t.outputs['Fac'], response.inputs[0])
    output = n('NodeGroupOutput')
    l(response.outputs[0], output.inputs['Strength'])
    for j, item in enumerate((position, shift, t, response, output)):
        item.location = (j*225-820, 130)
    return g


def bend(g, points, turn, initial, wind, angle):
    # Undo each tuft's random yaw before adding pitch in the wind direction.
    wx, wy, _ = base.WIND
    amplitude = angle/base.WIND_SPEED
    attr = points.attributes.new('flex_axis', 'FLOAT_VECTOR', 'POINT')
    axes = [(amplitude*(sin(z)*wx-cos(z)*wy), amplitude*(cos(z)*wx+sin(z)*wy), 0.)
          for x, y, z in turn]
    attr.data.foreach_set('vector', [v for axis in axes for v in axis])
    n, l = g.nodes.new, g.links.new
    gust = n('GeometryNodeGroup')
    gust.node_tree = wind
    direction = n('GeometryNodeInputNamedAttribute')
    direction.data_type = 'FLOAT_VECTOR'
    direction.inputs['Name'].default_value = 'flex_axis'
    flex = n('ShaderNodeVectorMath')
    flex.operation = 'SCALE'
    add = n('ShaderNodeVectorMath')
    add.operation = 'ADD'
    l(gust.outputs[0], flex.inputs['Scale'])
    l(direction.outputs['Attribute'], flex.inputs[0])
    l(initial, add.inputs[0])
    l(flex.outputs[0], add.inputs[1])
    gust.location = (-1140, -400)
    direction.location = (-1140, -205)
    flex.location = (-912, -260)
    add.location = (-670, -260)
    return add.outputs[0]


def scatter(col, label, prototype, records, wind=None, angle=.0):
    """A single instancer per species. Keep prototype and placements in HORIZON.
    Original space strips the source transform. All field motion is inherited once.
    """
    if not records:
        return
    src = put(col, label+' stock', prototype)
    src.hide_render = True
    src.hide_set(True)
    xyz, turn, scale = zip(*(record[:3] for record in records))
    points = mesh(label, xyz, [])
    ob = put(col, label, points)
    for key, values in [('lean', turn), ('habit', scale)]:
        attr = points.attributes.new(key, 'FLOAT_VECTOR', 'POINT')
        attr.data.foreach_set('vector', [v for tup in values for v in tup])
    if len(records[0])>3:
        attr = points.attributes.new('powder', 'FLOAT', 'POINT')
        attr.data.foreach_set('value', [record[3] for record in records])
    if len(records[0])>4:
        attr = points.attributes.new('leaf_tint', 'FLOAT_VECTOR', 'POINT')
        attr.data.foreach_set('vector', [v for record in records for v in record[4]])
    g = bpy.data.node_groups.new(named(label), 'GeometryNodeTree')
    g.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    g.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    new, link = g.nodes.new, g.links.new
    gi, go = new('NodeGroupInput'), new('NodeGroupOutput')
    info, inst = new('GeometryNodeObjectInfo'), new('GeometryNodeInstanceOnPoints')
    info.inputs['Object'].default_value = src
    info.inputs['As Instance'].default_value = True
    gi.location, go.location = (-580, 210), (180, 210)
    info.location, inst.location = (-580, -10), (-60, 210)
    for i, (key, socket) in enumerate([('lean', 'Rotation'), ('habit', 'Scale')]):
        attr = new('GeometryNodeInputNamedAttribute')
        attr.data_type = 'FLOAT_VECTOR'
        attr.inputs['Name'].default_value = key
        attr.location = (-320, -i*175)
        value = attr.outputs['Attribute']
        if wind and socket=='Rotation':
            attr.location = (-903, -73)
            value = bend(g, points, turn, value, wind, angle)
        link(value, inst.inputs[socket])
    link(gi.outputs[0], inst.inputs['Points'])
    link(info.outputs['Geometry'], inst.inputs['Instance'])
    link(inst.outputs['Instances'], go.inputs[0])
    ob.modifiers.new(named('stand'), 'NODES').node_group = g


def earth():
    m = material('Ironstone and alluvium', 'AF845D', .91)
    nt = m.node_tree
    n, l = nt.nodes.new, nt.links.new
    p = nt.nodes.get('Principled BSDF')
    co = n('ShaderNodeTexCoord').outputs['Object']
    def noise(s, detail=5., dist=.0):
        a = n('ShaderNodeVectorMath')
        a.operation = 'MULTIPLY'
        a.inputs[1].default_value = s
        l(co, a.inputs[0])
        t = n('ShaderNodeTexNoise')
        t.inputs['Scale'].default_value = 1.
        t.inputs['Roughness'].default_value = .68
        t.inputs['Detail'].default_value = detail
        t.inputs['Distortion'].default_value = dist
        l(a.outputs[0], t.inputs['Vector'])
        return t.outputs['Fac']
    def ramp(src, stops):
        a = n('ShaderNodeValToRGB')
        cr = a.color_ramp
        cr.elements.remove(cr.elements[-1])
        for i, (t, c) in enumerate(stops):
            e = cr.elements.new(t) if i else cr.elements[0]
            e.position = t
            e.color = colour(c)
        l(src, a.inputs[0])
        return a.outputs[0]
    def mix(src, a, b, mode='MIX'):
        v = n('ShaderNodeMixRGB')
        v.blend_type = mode
        for x, s in zip((src, a, b), v.inputs):
            if isinstance(x, (float, int)): s.default_value = x
            elif isinstance(x, str): s.default_value = colour(x)
            else: l(x, s)
        return v.outputs[0]
    def control(key):
        v = n('ShaderNodeAttribute')
        v.attribute_name = key
        return v.outputs['Fac']
    def breakup(key, tex, strength):
        # Soft-edged masks with fine bites from the ironstone gravel.
        mod = n('ShaderNodeMapRange')
        mod.inputs[1].default_value = .25
        mod.inputs[2].default_value = .75
        mod.inputs[3].default_value = -strength
        mod.inputs[4].default_value = strength
        l(tex, mod.inputs[0])
        a = n('ShaderNodeMath')
        a.operation = 'ADD'
        b = n('ShaderNodeMapRange')
        b.inputs[1].default_value = .19
        b.inputs[2].default_value = .84
        l(control(key), a.inputs[0])
        l(mod.outputs[0], a.inputs[1])
        l(a.outputs[0], b.inputs[0])
        return b.outputs[0]
    g = noise((.029, .057, .001), 6, .18)
    sub = noise((.28, .59, .003), 6, .17)
    grit = noise((3.8, 5.65, .04), 4.7)
    talus = noise((.093, 2.73, .01), 4., .057)
    laterite = ramp(g, [(.25, '68503E'), (.43, '8B6046'), (.53, 'AC784B'), (.72, 'C4A57E')])
    pan = ramp(noise((.015, .022, .001), 6, .31),
             [(.33, '656337'), (.45, '7C713A'), (.508, '9D803D'), (.56, 'B08D56'), (.74, 'D3AA75')])
    # Old watercourses beyond the grade. Softer, greyer alluvium with
    # occasional ribbons of yellow stubble in the rain hollows. Only fade
    # in outside the end clearings, where the grass takes over from gravel.
    split = n('ShaderNodeSeparateXYZ')
    l(co, split.inputs[0])
    reach = n('ShaderNodeMath')
    reach.operation = 'ABSOLUTE'
    l(split.outputs['Y'], reach.inputs[0])
    edge = n('ShaderNodeMapRange')
    edge.inputs[1].default_value = W
    edge.inputs[2].default_value = W+55
    l(reach.outputs[0], edge.inputs[0])
    old = ramp(noise((.008, .024, .001), 4.3, .29),
             [(.28, '544E33'), (.49, '756D43'), (.53, '887443'), (.55, 'AB904F'), (.69, 'A18A63')])
    pan = mix(edge.outputs[0], pan, old)
    grade = breakup('grading', g, .29)
    c = mix(grade, pan, laterite)
    spoil = ramp(sub, [(.3, '86623B'), (.48, 'B08A54'), (.59, 'C7A566')])
    c = mix(breakup('wash', sub, .32), c, mix(.56, c, spoil))
    # A scoured patch of compacted red fines and a little
    # recycled black road stone where the engines come up to power.
    blast = ramp(g, [(.26, '423D38'), (.46, '634F3C'), (.64, '8D6647'), (.78, 'A47E55')])
    ash = breakup('jetwash', sub, .33)
    c = mix(ash, c, blast)
    # Water strips off the red fines first. The thin rim of blonde dust
    # breaks up as it dries. Coarser ironstone remains in the scoured bed.
    silt = ramp(sub, [(.33, '83613A'), (.44, 'BE9251'), (.58, 'D9B975'), (.74, 'B79761')])
    bed = ramp(grit, [(.29, '3F3327'), (.45, '664731'), (.55, '815536'), (.7, 'B6976F')])
    c = mix(breakup('drift', sub, .29), c, mix(.44, c, silt))
    c = mix(breakup('rill', sub, .4), c, mix(.86, c, bed))
    # Long thin drags of packed stone where the blast has stripped out
    # the fines. Closer to the asphalt these survive the shutter as streaks.
    drag = noise((.267, 1.61, .03), 4.4, .15)
    tailings = ramp(drag, [(.34, '413733'), (.447, '635343'), (.52, '877054'),
                            (.556, '6D5548'), (.69, 'A77955')])
    c = mix(ash, c, mix(.49, c, tailings))
    # Faint paired ruts in the metalled clearing. The wheel edges
    # catch the sun again where the adjacent soil has eroded.
    def pattern(key, dist, width, weather, palette):
        offset = n('ShaderNodeMath')
        offset.operation = 'MULTIPLY_ADD'
        offset.inputs[1].default_value = .38
        offset.inputs[2].default_value = -.19
        l(sub, offset.inputs[0])
        m = n('ShaderNodeMath')
        m.operation = 'ADD'
        l(offset.outputs[0], m.inputs[0])
        l(control(key), m.inputs[1])
        a = n('ShaderNodeMath')
        a.operation = 'ABSOLUTE'
        l(m.outputs[0], a.inputs[0])
        d = n('ShaderNodeMapRange')
        d.inputs[2].default_value = width
        l(a.outputs[0], d.inputs[0])
        mask = breakup(weather, g, .273)
        return mix(mask, dist, ramp(d.outputs[0], palette), 'MULTIPLY')
    c = pattern('tread', c, 2.8, 'traces', [(0, 'EDE6D8'), (.18, 'E6E1D3'), (.22, 'F2EAD2'),
                     (.24, 'A5785A'), (.285, 'AD835A'), (.31, 'EFEADA'), (.45, 'DAC99B'), (.8, 'FFFFFF')])
    c = pattern('blade', c, 3.4, 'collapse', [(0, '986743'), (.065, 'BE9B6F'), (.13, '964F2A'),
                     (.19, 'E6D5AD'), (.62, 'F4ECD7'), (.83, 'FFFFFF')])
    # Fine silt gathers in the hollows carrying what little grass there is.
    # The root map is computed from the actual clustered locations.
    matting = ramp(sub, [(.31, '625436'), (.46, 'A3895D'), (.56, '827039'), (.74, 'CB9F61')])
    c = mix(breakup('rootbed', talus, .185), c, matting)
    chips = ramp(sub, [(.31, '433C38'), (.44, '756353'), (.495, '39322D'), (.548, '897053'), (.64, 'B79A70')])
    chips_mask = breakup('crushed', grit, .18)
    c = mix(chips_mask, c, chips)
    streak = ramp(talus, [(.28, '4B3929'), (.47, 'C9A476'), (.51, 'EFCE98'), (.69, 'FEF9CC')])
    c = mix(.36, c, mix(edge.outputs[0], streak, 'E2D4A6'), 'MULTIPLY')
    patch = ramp(sub, [(.26, '3C2E25'), (.42, '74572C'), (.57, 'CFA96B'), (.68, 'FBD59D')])
    c = mix(.31, c, patch, 'OVERLAY')
    sand = ramp(grit, [(.34, '302920'), (.48, '977444'), (.61, 'EBD4AD')])
    # Lighter shoulder fines swept out over the end. Break up the lip
    # where the grader pushed harder fragments and clods ahead of it.
    fines = ramp(noise((.073, .16, .04), 4.6),
                [(.29, '885D42'), (.48, 'AC7952'), (.69, 'CE9867')])
    crust = ramp(sub, [(.28, '4D3828'), (.47, '725036'), (.55, '986940'), (.74, 'CF9D66')])
    packed = breakup('fines', sub, .18)
    c = mix(packed, mix(.235, c, sand, 'OVERLAY'), mix(.064, fines, patch, 'OVERLAY'))
    c = mix(breakup('roll', sub, .18), c, crust)
    # The wind has stripped the loose surface from the blast pad.
    # Iron-rich streaks survive between islands of compacted ash-grey
    # crust. Their lightness should meet the graded verge at the turn.
    worn = ramp(g, [(.29, '6E635B'), (.42, '8B705C'), (.53, '9C7762'),
                    (.69, 'C6A480')])
    slate = ramp(sub, [(.29, '473D35'), (.41, '66584F'), (.56, '967762'),
                        (.68, 'B9A28A')])
    flat = mix(ash, worn, slate)
    # The scoured rills cut through this skin again. There is less
    # powder at the bottom than on the friable lip of a channel.
    flat = mix(breakup('rill', sub, .26), flat, mix(.69, flat, bed))
    flat = mix(breakup('drift', talus, .32), flat, mix(.6, flat, silt))
    flat = mix(chips_mask, flat, chips)
    c = mix(grade, c, mix(.32, c, flat))
    # Shade the far soil in the same dust as the distant thickets.
    dist = n('ShaderNodeCameraData')
    dust = n('ShaderNodeMapRange')
    dust.inputs[1].default_value = 575.
    dust.inputs[2].default_value = 1810.
    dust.inputs[4].default_value = .93
    l(dist.outputs['View Distance'], dust.inputs[0])
    l(mix(dust.outputs[0], c, '5B584E'), p.inputs['Base Color'])
    bump = n('ShaderNodeBump')
    strength = n('ShaderNodeMath')
    strength.operation = 'MULTIPLY_ADD'
    strength.inputs[1].default_value = -.26
    strength.inputs[2].default_value = .39
    l(packed, strength.inputs[0])
    l(strength.outputs[0], bump.inputs['Strength'])
    bump.inputs['Distance'].default_value = .036
    l(grit, bump.inputs['Height'])
    l(bump.outputs[0], p.inputs['Normal'])
    l(ramp(sub, [(.31, 'DBDBDB'), (.72, 'FAFAFA')]), p.inputs['Roughness'])
    return m


def surface_variation(label, stops, scale, rough, details=4.8):
    m = material(label, stops[1], rough)
    nt = m.node_tree
    n, l = nt.nodes.new, nt.links.new
    co = n('ShaderNodeTexCoord').outputs['Object']
    t = n('ShaderNodeTexNoise')
    t.inputs['Scale'].default_value = scale
    t.inputs['Detail'].default_value = details
    t.inputs['Roughness'].default_value = .63
    l(co, t.inputs[0])
    r = n('ShaderNodeValToRGB')
    r.color_ramp.elements.new(.482)
    for e, c, x in zip(r.color_ramp.elements, stops, (.3, .482, .67)):
        e.position = x
        e.color = colour(c)
    l(t.outputs['Fac'], r.inputs[0])
    l(r.outputs[0], nt.nodes.get('Principled BSDF').inputs['Base Color'])
    return m


def river_water():
    """Chari in the dry season, broad silt-coloured backwaters, wind chop.
    Only the highlights move. The two banks stand higher than the airfield."""
    m = surface_variation('Chari', ('544D34', '695A3B', '93845A'), .021, .178)
    nt = m.node_tree
    n, l = nt.nodes.new, nt.links.new
    p = nt.nodes.get('Principled BSDF')
    p.inputs['IOR'].default_value = 1.333
    co = n('ShaderNodeTexCoord').outputs['Object']
    current = n('ShaderNodeVectorMath')
    current.operation = 'ADD'
    l(co, current.inputs[0])
    flow(nt, current.inputs[1], (-.14, -.58, 0.), 'Flow')
    a = n('ShaderNodeVectorMath')
    a.operation = 'MULTIPLY'
    a.inputs[1].default_value = (2., .41, 1.)
    l(current.outputs[0], a.inputs[0])
    t = n('ShaderNodeTexNoise')
    t.inputs['Scale'].default_value = 1.11
    t.inputs['Detail'].default_value = 4.8
    t.inputs['Roughness'].default_value = .56
    l(a.outputs[0], t.inputs['Vector'])
    bump = n('ShaderNodeBump')
    bump.inputs['Distance'].default_value = .092
    bump.inputs['Strength'].default_value = .54
    l(t.outputs['Fac'], bump.inputs['Height'])
    l(bump.outputs[0], p.inputs['Normal'])
    return m


def banks(y):
    axis = base.RIVER_X+96*sin(.00278*y)+28*sin(.006*y)
    r = 101+11*sin(.011*y-.8)+17*sin(.003*y)
    return axis-r+4*cos(.031*y), axis+r-3*sin(.042*y)


def river_section(y):
    lb, rb = banks(y)
    h = .46+.14*sin(.066*y)
    k = .68+.22*sin(.031*y)
    # Exposed sand broadens at the two scars in the banks.
    bar1 = 22*exp(-((y+542)/87)**2)
    bar2 = 34*exp(-((y-315)/95)**2)
    return [(X0, Z), (lb-65, Z), (lb-22, h), (lb-6, .24),
            (lb+.4*bar1, -.78), (lb+bar1, -1.12), (rb-bar2, -1.12),
            (rb+3-.47*bar2, -.72), (rb+6, .30), (rb+18, k), (rb+55, Z)]


def riparian_belt(pts):
    # Follow the terrace on the far shore, where seasonal growth is thick.
    rng = Random(LAND_SEED+159)
    u = rng.uniform
    for j in range(BANK_THICKETS):
        if j%27==0:
            y0 = u(Y0+90, Y1-90)
            setback = u(27, 78)
            taper = u(.8, 1.65)
        y = y0+u(-70, 70)
        section = river_section(y)
        x = banks(y)[0]-max(9., setback+u(-21, 19)+9*sin(y*.066))
        for (a, p), (b, q) in zip(section, section[1:]):
            if a<=x<=b:
                z = p+(q-p)*(x-a)/(b-a)
                break
        size = u(.57, 1.49)*taper
        pts[j%len(pts)].append(((x, y, z-.09), (0, 0, u(0, tau)),
                         (size*1.62, size*u(1.46, 2.6), size*1.61), .036))


def terrain(col):
    """Continuous cross sections from oxbow plain to NE grassland.
    The finer grid over the approach end exactly fills the gap left for it.
    """
    soil = earth()
    water = river_water()
    sand = surface_variation('Old flood edge', ('8E6541', 'A27F55', 'C39767'), .136, .89)
    slip = surface_variation('Bank scars', ('AE8052', 'BD965F', 'D7B382'), .122, .87)
    ys = list(range(int(Y0), -110, 20)) + list(range(-110, 111, 5))+list(range(120, int(Y1)+1, 20))
    v, f, ix, grade = [], [], [], []
    for j, y in enumerate(ys):
        cross = river_section(y)
        rb = banks(y)[1]
        # Taper the SW clearing where the river bends close to the strip.
        approach = min(180., AX-(rb+59))
        cross.extend((x, Z) for x in [AX-approach, AX-approach*.78, AX-approach*.43, AX, AX+130,
                   -800, -400, 0, 250, BX, BX+200, BX+315, X1])
        steps = len(cross)
        for i, (x, z) in enumerate(cross):
            v.append((x, y, z))
            m = max(0., AX-x)
            grade.append((1-base.smooth((m-59)/119))*(1-base.smooth((abs(y)-49)/61)) if x<=AX else 0.)
            if j==0 or i==0: continue
            if AX<x<=BX+200 and -W<y<=W: continue
            a = j*steps+i
            f.append((a-steps-1, a-steps, a, a-1))
            scar = (i in (4, 5) and -620<y<-462) or (i in (7, 8) and 200<y<404)
            ix.append(1 if i==6 else 3 if scar else 2 if i in (4, 5, 7, 8) else 0)
    m = mesh('Alluvium', v, f, [soil, water, sand, slip], ix)
    m.attributes.new('grading', 'FLOAT', 'POINT').data.foreach_set('value', grade)
    put(col, 'Alluvium', m)
    return overrun(col, soil)


def wash_bend(start, y0, k):
    return 1.32*sin(.29*k+start)+.59*sin(.82*k+y0)


def roll_front(y):
    offset = abs(y)-base.EDGE
    return 2.6+.37*offset+1.74*sin(.405*y)+.71*sin(.87*y)+3.4*exp(-((offset-17.)/6)**2)


def rolled_soil(d, y):
    """A collapsed ridge of spoil around the two corners of the end plate.
    The dusty surface continues for a few metres past the end of the verge.
    """
    side = base.smooth((abs(y)-base.EDGE+.3)/2.2)*base.smooth((86-abs(y))/32.)
    if not side or d>46:
        return 0., 0.
    ripple = sin(.63*d+.94*y)+.48*sin(1.8*d-1.96*y)
    front = roll_front(y)+.78*ripple
    fines = side*base.smooth((front-d+4.4)/9.)
    width = 1.23+.61*sin(.53*y+.4)+.25*ripple
    roll = exp(-((d-front)/width)**2)
    roll += .51*exp(-((d-front-2.3+.58*ripple)/1.28)**2)
    spoil = (.64+.25*sin(.72*y-1.5)+.18*ripple)*roll
    return fines, side*min(1., max(0., spoil))


def runoff(d, y, rough):
    """Branching washes run oblique to the teeth of the grader. Broaden
    into shallow aprons where they reach the short grass at the margins.
    """
    cut, fan = 0., 0.
    for start, y0, y1, drift, width, depth in SCOURS:
        t = (y-y0)/(y1-y0)
        if not 0<t<1:
            continue
        k = abs(y-y0)
        bend = wash_bend(start, y0, k)+.44*rough
        w = width*(.82+1.44*t+.3*sin(.43*k+start))
        a = (d-start-drift*k-bend)/w
        if abs(a)>6:
            continue
        f = depth*base.smooth(t/.26)*base.smooth((1-t)/.4)*(.92+.17*sin(k*.79+start))
        cut += f*exp(-a*a)*(.88+.19*rough)
        fan += f*exp(-((a-1.53)/(.65+1.42*t))**2)
    return min(1., cut), min(1., fan)


def profile(d, y):
    """Distance beyond threshold and transverse position -> surface and wear.
    Cross-fall scours, yellow spoil and the shallow turn back to the verge.
    """
    def dome(x, y, a, b):
        return exp(-((x/a)**2+(y/b)**2))
    # grade scar broken up by seasonal runoff at both edges
    limit = (1-base.smooth((abs(y)-65)/45))*(1-base.smooth((d-135)/65))
    noise = sin(1.47*y+.14*d)*cos(.41*d-.33*y)+.54*sin(3.7*d+1.75*y)
    weather = sin(.34*y+.126*d)+cos(.18*y-.25*d)+.61*noise
    radius = 41.-.091*d+3.1*sin(.07*d)+3.36*weather
    grade = base.smooth((radius+19-abs(y))/24)*base.smooth((167-d+15*weather)/74)*limit
    grade = max(grade, limit*base.smooth((35.-d+6*weather)/31.))
    ash = dome(d+3, y-.7, 18, 24)+.50*dome(d-8, y-9, 11, 13)
    ash += .45*dome(d-8, y+15, 8, 7)+.4*dome(d-16, y+3, 10, 5)
    ash += .46*dome(d-.5, y, 5.1, 22)
    ash = min(.95, ash*(.73+.119*weather))
    # Fines are scoured more strongly aft of the paired engines.
    wake = abs(y+.09*d+.4*weather)
    ash *= .71+.43*exp(-((wake-5.6)/(.14*d+2.14))**2)
    ash += .26*dome(d-18., wake-6.4-.075*d, 14., 2.4)
    if abs(y)>base.EDGE:
        ash *= 1-base.smooth((abs(y)-base.EDGE)/4.6)
    # Six runs of windrowed pale clay. Their width and position vary more
    # towards the shoulder, where the grading has collapsed in places.
    ridge = 0.
    for start, end, mid, slope, width in RUNS:
        delta = d-start
        s = max(0., delta/(end-start))
        offset = mid+delta*slope+.51*sin(delta*.086+mid)+weather*(.31+.49*s)
        w = width*(1.+.33*sin(.30*delta)+.12*noise)
        amount = base.smooth((delta+9.)/21)*base.smooth((end-d+6.)/24)
        ridge += amount*dome(y-offset, 0., w, 1)
    bend = abs(d-11.2-.0115*(y-2.4)**2-.59*weather)
    lip = exp(-(bend/1.52)**2)*base.smooth((47-abs(y))/19)*base.smooth((abs(y)+2.)/21)
    wash = min(1., .91*ridge+.84*lip+.12*weather)*limit
    # shallow relief, taper to zero at all four joins
    relief = .01*weather+.006*noise+.037*sin(.1*d+.06*y)*sin(.29*y)
    cut, fan = runoff(d, y, noise)
    relief += .085*ridge+.053*lip-.047*ash-.094*cut+.055*fan
    z = Z+limit*base.smooth(d/4)*relief
    return z, grade, ash*limit, wash, cut*limit, fan*limit


def overrun(col, soil):
    rng = Random(LAND_SEED)
    # Highest vertex density at x +440 to +520, a little finer across than
    # along because the shutter integrates about a metre of travel here.
    steps = [i*.75 for i in range(117)]+list(range(88, 152, 2))+[156, 161, 168, 173, 180, 186, 194, 200]
    ys = [-W, -97, -84, -72, -62, -55, -49, -45]+[i*.62 for i in range(-70, 107)]+[69, 72, 77, 82, 90, 98, 105, W]
    v, f, g, jet, w = [], [], [], [], []
    td, wear, edge, cut, grit, bed, fan = [], [], [], [], [], [], []
    fines, roll = [], []
    for j, y in enumerate(ys):
        for i, x in enumerate(steps):
            a = len(v)
            d = x if i==0 or i==len(steps)-1 else x+rng.uniform(-.18, .18)
            yy = y if j==0 or j==len(ys)-1 else y+rng.uniform(-.162, .162)
            z, grade, ash, wash, rill, drift = profile(d, yy)
            pale, clods = rolled_soil(d, yy)
            z += .119*clods*base.smooth(d/2.)
            fines.append(pale)
            roll.append(clods)
            bed.append(rill)
            fan.append(drift)
            v.append((d+BX, yy, z))
            # Old service tracks drifting across the compacted plate.
            q = d-68
            offset = yy+8-.155*q+.0023*q*q
            td.append(offset+.085*sin(.285*d+.47*offset)+.026*sin(d*.925))
            # Fines and broken black aggregate at the edge of the old paving,
            # dragged further out in places along the two wheel tracks.
            shoulder = 1.-base.smooth((abs(yy)-base.EDGE+2.)/4)
            tails = exp(-((abs(yy)-base.HALF_TRACK)/1.21)**2)
            extent = 1.+3.7*tails+.7*sin(yy*1.8)+.43*sin(yy*3.45)
            grit.append(shoulder*(.85+.19*sin(yy*1.9))*(1-base.smooth((d-.63)/max(.59, extent*1.43))))
            wear.append(.76*base.smooth((d+6)/26)*base.smooth((132-d)/56))
            edge.append(yy-base.EDGE-.14*d-.31*sin(d*.17))
            cut.append(.62*base.smooth((d+3)/12)*base.smooth((117-d)/96))
            g.append(grade)
            jet.append(ash)
            w.append(wash)
            if j!=0 and i!=0:
                f.append((a-len(steps)-1, a-len(steps), a, a-1))
    data = mesh('Scoured end', v, f, [soil])
    for label, attr in [('grading', g), ('jetwash', jet), ('wash', w),
                       ('rill', bed), ('drift', fan), ('fines', fines), ('roll', roll),
                       ('tread', td), ('traces', wear), ('blade', edge), ('collapse', cut), ('crushed', grit)]:
        data.attributes.new(label, 'FLOAT', 'POINT').data.foreach_set('value', attr)
    data.polygons.foreach_set('use_smooth', [True]*len(f))
    put(col, 'Scoured end', data)
    tree = BVHTree.FromPolygons(v, f)
    def surface(x, y):
        if BX<x<BX+200 and abs(y)<W:
            q = tree.ray_cast((x, y, 1.), (0, 0, -1))[0]
            if q: return q.z
        return Z
    return surface, data


def radial(a):
    return Vector((cos(a), sin(a), 0))


def crown(index):
    """Bent trunks, forks, staggered spreading limbs and loose green sprays."""
    rand = Random(TREE_SEED+index*317)
    u = rand.uniform
    r, fork, skirt, dome, arms = TYPES[index]
    b = Parts()
    b.buds = []
    # Keep small twigs on their own random stream, independent of the outline.
    twig_rng = Random(TREE_SEED*3+index*73)
    vary = twig_rng.uniform
    shoots = Random(TREE_SEED*7+index*217)
    # Loss by bough, not by individual leaf. Keep the twig layout stable
    # as dry stretches go bare. A light thorn and a spent spreading crown
    # carry the most dead wood. Compact old trees keep a darker skirt.
    loss = (.09, .04, .065, .055, .30, .07, .165, .09, .17, .14, .44, .08)[index]
    drought = Random(TREE_SEED*17+index*57)
    bark = Random(TREE_SEED*33+index)
    lean = radial(u(0, tau))*u(.08, .47)
    root = -.32*UP
    shoulder = lean*.55+UP*fork
    neck = lean*1.65+UP*(fork+1.19)
    girth = vary(.79, 1.23)
    b.sweep([root, UP*.45, shoulder, neck], [.30*girth, .224*girth, .182*girth, .11], 0, 7)
    # Exposed heels and the stub of a dry limb above the fork.
    for j in range(4):
        rdir = radial(vary(0, tau))
        b.sweep([.83*UP, .24*UP+rdir*.16, rdir*vary(.32, .71)-UP*.08], [.091, .137, .084], 0, 4)
    stub = radial(vary(0, tau))
    b.sweep([shoulder, shoulder+stub*.69+UP*.22, shoulder+stub*.84+UP*.34], [.112, .065, .056], 0, 5, True)
    phase = u(0, tau)
    heavy = index in (1, 3, 5, 6, 9)
    # A lower centre and a raised side on the older spreading crowns.
    # The tighter, upright trees still have a prominent central leader.
    lop = {0:.68, 2:.9, 3:.46, 4:.75, 6:.21, 7:.9, 8:.36, 10:.68, 11:.64}.get(index, 0.)
    for i in range(arms):
        angle = phase+i*2.39996+u(-.22, .22)
        direct = radial(angle)
        side = radial(angle+pi/2)
        start = shoulder.lerp(neck, u(.0, .99))
        rho = u(.62, 1.) if i!=0 else .29
        reach = r*rho
        target = lean+direct*reach + UP*(skirt+(1-rho**2)*dome+u(.13, .93))
        target.z += lop*(1.29*sin(angle-.7)*rho + (.46 if i else -1.42))
        target += radial(.68+index)*(.85*lop) if i==0 else direct*(.53*lop)
        # Exposed forks on the older flat-topped trees. One longer
        # branch reaches past the main mass of leaves.
        if not heavy:
            target.z = 5.55+(target.z-5.55)*.76
            if i == 1+index%(arms-1):
                target += direct*1.64-UP*.65
        joint = start.lerp(target, .48)+side*u(-.42, .42)+UP*u(-.13, .87)
        # Fork walls thicken towards the trunk. A dry spur reaches below
        # the higher limbs, readable even in profile through the shimmer.
        crook = start.lerp(joint, .58)+direct*u(-.21, .12)-UP*bark.uniform(.03, .30)
        b.sweep([start, crook, joint, target], [.158, .124, .086, .037], 0, 5)
        if i%2==0 or index in (4, 10):
            out = side if bark.random()<.5 else -side
            knee = crook+out*bark.uniform(.35,.92)+direct*bark.uniform(.49,1.12)+UP*bark.uniform(-.61,.44)
            split = knee+UP*bark.uniform(.14,.84)+direct*bark.uniform(.19,.69)
            b.sweep([crook, knee, split, split+out*.27+direct*.29+UP*.38], [.088,.064,.032,.012], 0, 4)
            b.sweep([knee, knee+out*.5+UP*.26, knee+out*.77+direct*.39+UP*.46], [.047,.026,.007], 0, 3)
        if i==1 and index in (1, 4, 5, 6, 9):
            mid = joint.lerp(shoulder, .61)+side*.63
            b.sweep([root+side*.18, mid, target.lerp(joint, .47)], [.112, .073, .035], 0, 6)
        bare = index==10 and i in (2, 3, 5)
        blasted = i!=0 and drought.random() < loss*.68
        for j in range(7 if heavy else 5):
            off = direct*u(-1.22, .95)+side*u(-1.52, 1.48)
            tip = target+off+UP*u(-.33, .89)
            if heavy and j>=5:
                tip = target+direct*u(.26, 1.43)+side*u(-.96, .84)-UP*u(1.14, 2.39)
                tip.z = max(tip.z, 1.11)
            p = joint.lerp(target, u(.02, .75))
            q = p.lerp(tip, .55)+UP*u(.04, .53)+side*u(-.23, .15)
            dry = index in (4, 10)
            b.sweep([p, q, tip], [.083,.062,.034] if dry else [.066,.044,.021], 0, 4)
            spent = blasted or drought.random()<loss
            # Cattle browse the lower parts of the round canopies. Some
            # retain a skirt on the side away from the grazed channel.
            if j>=5 and index in (5,6,9) and (i+index)%4!=0:
                spent = True
            for branch in range(2):
                b.sweep([q.lerp(tip, u(.1, .83)), tip+radial(u(0, tau))*u(.34, .98)+UP*u(-.54, .6)], [.018, .007], 0, 3)
            if bare:
                for l in range(5):
                    b.sweep([q.lerp(tip, u(.01, .99)), tip+radial(u(0, tau))*u(.28, .94)+UP*u(.18, .85)], [.019, .006], 0, 3)
                continue
            if not spent:
                b.buds.append(tip)
            leaf = rand.choices([1, 2, 3], [4, 5, 1])[0]
            spread = u(.67, 1.3)*(.97 if heavy else .84)
            for l in range(4):
                centre = tip+radial(u(0, tau))*u(.08, .84)*spread+UP*u(-.49, .45)
                # Growth is finer and sparser on some individual twigs.
                vigour = shoots.uniform(.49, 1.) if shoots.random()<.44 else 1.
                # Detached leaves would vanish in the shutter. Keep the
                # small, coherent sprigs on just a few of the dry twigs.
                shed = spent and drought.random()<.90
                for h in range(38):
                    a = u(0, tau)
                    v = radial(a)
                    near = radial(a+pi/2)
                    d = u(.02, .95)
                    origin = centre+(v*d+UP*(u(-.41, .45)-.19*d))*spread
                    dx = v*u(.153, .344)*spread+UP*u(-.17, .29)
                    dy = near*u(.076, .198)*spread+UP*u(-.17, .15)
                    # Keep light between the higher sprays and at the outside
                    # of the crown. Denser foliage survives under the limbs.
                    w = vigour*(.98-.38*d-.07*lop)
                    dx *= w
                    dy *= w
                    tint = leaf if u(0, 1)<.86 else rand.choice((1, 2, 3))
                    if not shed:
                        b.face([origin-dx, origin-dy, origin+dx, origin+dy*.8], tint)
                # A broken fringe of much smaller sunlit branchlets outside the
                # main mass. Irregular edges matter at the 111 mm focal length.
                turn = vary(0, tau)
                spray = radial(turn)
                foot = centre+spray*.52
                end = foot+spray*vary(.34, .82)+UP*vary(-.66, .53)
                if not shed:
                    # Follow the stem all the way back through the leaf
                    # clump. The last outliers show against sky in S2.
                    radii = [.032,.021,.007] if dry else [.019,.013,.006]
                    b.sweep([tip, centre, end], radii, 0, 3)
                for _ in range(9):
                    d = end.lerp(foot, vary(-.24, .85))+radial(vary(0, tau))*vary(.01, .25)+UP*vary(-.16, .18)
                    u1 = radial(vary(0, tau))*vary(.078, .19)+UP*vary(-.095, .159)
                    u2 = Vector((-u1.y, u1.x, 0))*vary(.44, .86)+UP*vary(-.082, .075)
                    tint = twig_rng.choice((leaf, 2, leaf, 3))
                    if not shed:
                        b.face([d-u1, d-u2, d+u1, d+u2*.74], tint)
    top = max(p.z for p in b.v)
    # The oldest thorns reach sideways into high, broad, almost level
    # fans. Preserve root, fork, tip heights and the span of each stand.
    flatten = {0:1.36, 2:1.92, 4:1.23, 7:1.52, 8:1.15, 11:1.24}.get(index, 1.)
    def growth(z):
        t = z*7.5/top
        if t<=2. or flatten==1.: return t
        return 7.5-5.5*max(0., (7.5-t)/5.5)**flatten
    b.v = [(p.x, p.y, growth(p.z)) for p in b.v]
    b.buds = [Vector((p.x, p.y, growth(p.z))) for p in b.buds]
    return b


def weathered_green(label, rgb, wood=False):
    """Leaf/wood with more reflected skylight the further across the plain.
    Use camera distance so the shift also survives the refractive wakes.
    """
    m = material(label, rgb, .83 if wood else .64)
    nt = m.node_tree
    n, l = nt.nodes.new, nt.links.new
    p = nt.nodes.get('Principled BSDF')
    p.inputs['Specular IOR Level'].default_value = .19
    p.inputs['IOR'].default_value = 1.38
    out = nt.nodes.get('Material Output')
    per = n('ShaderNodeObjectInfo')
    sky = n('ShaderNodeCameraData')
    dust = n('ShaderNodeMapRange')
    dust.inputs['From Min'].default_value = 230.
    dust.inputs['From Max'].default_value = 1630.
    dust.inputs['To Min'].default_value = .048
    dust.inputs['To Max'].default_value = .54
    l(sky.outputs['View Distance'], dust.inputs[0])
    # Tree interiors cool off in the shadow. Dry leaf tips pick up pale gold.
    tone = n('ShaderNodeMixRGB')
    tone.blend_type = 'MULTIPLY'
    tone.inputs[1].default_value = colour(rgb)
    if wood:
        tone.inputs[2].default_value = (.59, .66, .81, 1)
        l(per.outputs['Random'], tone.inputs[0])
    else:
        # Keep the mineral dust and the foliage colour independent.
        # Shaded river greens, last yellow flush, occasional spent tips.
        season = n('ShaderNodeValToRGB')
        ramp = season.color_ramp
        tones = [(0., (.52,.76,.91,1)), (.34, (.77,.94,1.03,1)),
                 (.53, (1.07,1.27,1.06,1)), (.71, (.82,1.09,.75,1)),
                 (.91, (1.40,1.35,1.10,1)), (1., (1.58,1.26,.92,1))]
        ramp.elements.remove(ramp.elements[1])
        for j, (factor, tint) in enumerate(tones):
            elem = ramp.elements.new(factor) if j else ramp.elements[0]
            elem.position, elem.color = factor, tint
        ramp.interpolation = 'EASE'
        l(per.outputs['Random'], season.inputs[0])
        l(season.outputs[0], tone.inputs[2])
        tone.inputs[0].default_value = .77
        # Top sprays get the hard light. The lower skirt stays cool.
        h = n('ShaderNodeSeparateXYZ')
        l(n('ShaderNodeTexCoord').outputs['Generated'], h.inputs[0])
        tips = n('ShaderNodeMapRange')
        tips.inputs[1].default_value, tips.inputs[2].default_value = .43, .94
        l(h.outputs['Z'], tips.inputs[0])
        bleach = n('ShaderNodeMixRGB')
        bleach.blend_type = 'MULTIPLY'
        bleach.inputs[2].default_value = (1.18, 1.20, 1.21, 1)
        l(tips.outputs[0], bleach.inputs[0])
        l(tone.outputs[0], bleach.inputs[1])
        tone = bleach
        if label in ('Tamarind underside', 'Dry-season foliage', 'New shoots', 'Leaf wax'):
            # The stand tints are offsets. The younger thickets and palms
            # sharing these materials have zero offset.
            tint = n('ShaderNodeAttribute')
            tint.attribute_type = 'INSTANCER'
            tint.attribute_name = 'leaf_tint'
            lift = n('ShaderNodeVectorMath')
            lift.operation = 'ADD'
            lift.inputs[1].default_value = (1.,1.,1.)
            l(tint.outputs['Vector'], lift.inputs[0])
            tone = n('ShaderNodeMixRGB')
            tone.blend_type = 'MULTIPLY'
            tone.inputs[0].default_value = 1.
            l(bleach.outputs[0], tone.inputs[1])
            l(lift.outputs[0], tone.inputs[2])
    c = n('ShaderNodeMixRGB')
    c.inputs[2].default_value = colour('918D81')
    chalk = n('ShaderNodeAttribute')
    chalk.attribute_type = 'INSTANCER'
    chalk.attribute_name = 'powder'
    paler = n('ShaderNodeMath')
    paler.operation = 'ADD'
    l(dust.outputs[0], paler.inputs[0])
    l(chalk.outputs['Fac'], paler.inputs[1])
    l(paler.outputs[0], c.inputs[0])
    l(tone.outputs[0], c.inputs[1])
    l(c.outputs[0], p.inputs['Base Color'])
    if not wood:
        # A few of the more waxy sprays give a narrow sky/sun catch.
        geo = n('ShaderNodeNewGeometry')
        wax = n('ShaderNodeMapRange')
        wax.inputs[1].default_value = .72
        wax.inputs[2].default_value = .986
        wax.inputs[3].default_value = .83
        wax.inputs[4].default_value = .235 if label=='New shoots' else .52
        l(geo.outputs['Random Per Island'], wax.inputs[0])
        l(wax.outputs[0], p.inputs['Roughness'])
        p.inputs['Specular IOR Level'].default_value = .43 if label=='New shoots' else .14
        if label=='Leaf wax':
            wax.inputs[1].default_value = .19
            wax.inputs[3].default_value = .39
            wax.inputs[4].default_value = .184
            p.inputs['Specular IOR Level'].default_value = .62
            p.inputs['IOR'].default_value = 1.46
        back = n('ShaderNodeBsdfTranslucent')
        l(c.outputs[0], back.inputs[0])
        tr = n('ShaderNodeMixShader')
        tr.inputs[0].default_value = .32
        l(p.outputs[0], tr.inputs[1])
        l(back.outputs[0], tr.inputs[2])
        shade = n('ShaderNodeMixShader')
        path = n('ShaderNodeLightPath')
        thin = n('ShaderNodeBsdfTransparent')
        shade_colour = n('ShaderNodeMixRGB')
        shade_colour.inputs[1].default_value = (.886, .90, .875, 1)
        shade_colour.inputs[2].default_value = (1, 1, 1, 1)
        l(paler.outputs[0], shade_colour.inputs[0])
        l(shade_colour.outputs[0], thin.inputs[0])
        l(path.outputs['Is Shadow Ray'], shade.inputs[0])
        # Approximate subresolution leaf scatter from the whole crown.
        cap = n('ShaderNodeBsdfDiffuse')
        cap.inputs['Color'].default_value = colour('929DA0')
        zenith = n('ShaderNodeCombineXYZ')
        zenith.inputs['Z'].default_value = 1.
        l(zenith.outputs[0], cap.inputs['Normal'])
        haze = n('ShaderNodeMixShader')
        l(paler.outputs[0], haze.inputs[0])
        l(tr.outputs[0], haze.inputs[1])
        l(cap.outputs[0], haze.inputs[2])
        l(haze.outputs[0], shade.inputs[1])
        l(thin.outputs[0], shade.inputs[2])
        l(shade.outputs[0], out.inputs[0])
    return m


def forest_materials():
    return [weathered_green('Heartwood', '7A6448', True),
            weathered_green('Tamarind underside', '455637'),
            weathered_green('Dry-season foliage', '65774A'),
            weathered_green('New shoots', '87945B')]


def opening(x, y):
    if y<=0: return False
    if y<345 and any(abs(x-a-b*(y+66))<r for a, b, r in BREATHS):
        return True
    return any((x-a)**2+(.46*(y-b))**2<r*r for a, b, r in DRY)


def spread_front(plan):
    """Open lanes along the dry flats. Move roots locally to either bank,
    keeping the wider gaps fixed and the same trees in each group.
    """
    rng = Random(PLANT_SEED+88)
    def within(x, y, lane):
        a, b, w = lane
        return abs(x-a-b*(y+66)) < w+3.3*sin(.116*y+.3)+2.7*cos(.37*y)
    for j, (x, y, z, k) in enumerate(plan):
        if not (0 < y < 338):
            continue
        for lane in NEAR_BREAKS:
            if not within(x, y, lane):
                continue
            a, b, w = lane
            side = math.copysign(1., x-a-b*(y+66))
            for trial in range(80):
                # Travel mostly normal to the lane. Very little change
                # along it is required to stagger the leading branches.
                dx = (side*(w+rng.uniform(1, 30))-(x-a-b*(y+66)))/(1+b*b)
                xx = x+dx+rng.gauss(0, 8)
                yy = y-b*dx+rng.gauss(0, 5)
                if yy < base.TREE_IN+6 or opening(xx, yy) or within(xx, yy, lane):
                    continue
                if all((xx-p)**2+(yy-q)**2>5.15**2 for p, q, _, _ in plan):
                    plan[j] = (xx, yy, z, k)
                    break


def plant_plan():
    rng = Random(PLANT_SEED)
    u = rng.uniform
    plan = []
    groups = FRONT+BACK
    # Distribute the remainder by available area, favouring the six dense stands.
    weights = [r*(1.47 if i in DENSE else .45 if y<0 else .76 if abs(y)>340 else 1)
             for i, (x, y, r) in enumerate(groups)]
    extra = rng.choices(range(len(groups)), weights, k=TREE_TOTAL-RIVER_TOTAL-len(groups)*3)
    for i, (x, y, r) in enumerate(groups):
        turn = u(-.51, .51)
        sy = 1 if y>0 else -1
        for j in range(3+extra.count(i)):
            for trial in range(160):
                a = u(-1, 1)
                xx = x+r*a
                yy = sy*max(base.TREE_IN+6, abs(y)+r*(a*turn+u(-.41, .43)))
                if opening(xx, yy):
                    continue
                if all((xx-a)**2+(yy-b)**2>4.4**2 for a, b, z, k in plan[-30:]):
                    break
            plan.append((xx, yy, Z, i))
    spread_front(plan)
    # Leave a bite of daylight over the bent probe in the final tracking
    # composition. The far terrace remains low here. Offset into the two
    # neighbouring folds without changing the tall-tree count.
    extra_rng = Random(PLANT_SEED+9)
    for j, (x, y, z, k) in enumerate(plan):
        if y<345: continue
        for a, b, r in BREATHS:
            centre = a+b*(y+66)
            half = .048*(y+66)
            if abs(x-centre)<half:
                for _ in range(40):
                    xx = centre+math.copysign(half+extra_rng.uniform(0., 26.), x-centre)
                    if all((xx-u1)**2+(y-v1)**2>4.4**2 for u1, v1, _, _ in plan):
                        plan[j] = (xx, y, z, k)
                        break
    for j in range(RIVER_TOTAL):
        y = u(-1530, 1520)
        x = banks(y)[0]-u(68, 131)
        plan.append((x, y, Z, -1))
    return plan



def soft_tips(col, wind, greens, batches):
    """A few coherent fans of current growth. Wind acts at each twig
    insertion in field space, leaving trunks and old wood rooted.
    """
    wax = weathered_green('Leaf wax', 'A0A65E')
    mats = [*greens, wax]
    for j, records in enumerate(batches):
        rng = Random(58575+j*177)
        u = rng.uniform
        b = Parts()
        heel = UP*.18+Vector((.24,.0,0))
        end = heel+Vector((u(.35,.78),u(-.23,.12),u(-.27,.39)))
        b.sweep([Vector(), heel, end], [.026,.018,.009], 0, 4)
        for k in range(7):
            root = heel.lerp(end,k/7.)
            angle = (1 if k%2 else -1)*u(.37, 1.56)
            v = radial(angle)
            side = radial(angle+pi/2)
            tip = root+v*u(.19,.55)+UP*u(-.19,.39)
            b.sweep([root, tip], [.011,.006], 0, 3)
            tilt = u(.26, .95)
            # A whole spray flashes together in grazing light.
            tint = rng.choice((2, 3, 4, 4, 4))
            for i in range(22):
                d = u(.04,1.17)
                p = root.lerp(tip,d)+side*u(-.125,.125)+UP*u(-.132,.105)
                t = tilt+u(-.23,.19)
                right = side*u(.04,.111)+UP*u(-.019,.017)
                stem = (v*cos(t)+UP*sin(t))*u(.078,.203)+side*u(-.075,.075)
                b.face([p-stem, p-right, p+stem, p+right*.88], tint if i%6 else 2)
        label = 'Tender growth %d'%j
        scatter(col, label, b.data(label, mats), records, wind, .213)


def tree_line(col, materials, wind):
    plan = plant_plan()
    stock = [[] for spec in TYPES]
    rng = Random(PLANT_SEED+3)
    u = rng.uniform
    prominent = [i for i, (x, y, z, k) in enumerate(plan) if -440<x<630 and 0<y<295]
    special = rng.sample(prominent, BARE+GREY+LEANING)
    for j, (x, y, z, k) in enumerate(plan):
        spec = rng.randrange(len(TYPES)-2)
        if j in special[:BARE]: spec = 10
        elif j in special[BARE:BARE+GREY]: spec = 11
        lean = u(.125, .217) if j in special[-LEANING:] else u(-.037, .037)
        h = u(.812, 1.17)
        scale = u(.79, 1.14)
        powder = .231 if k==len(FRONT)+PALE_GROUP else .063 if spec==11 else .097 if abs(y)>340 else 0.
        stock[spec].append(((x, y, z), (u(-.034, .034), lean, u(0, tau)), (scale, scale*u(.78, 1.19), h), powder))
    # Blue-green below dense tamarinds, yellow-green where the water
    # recedes, and the cool grey backs of leaves on the widest trees.
    offsets = ((.14,.10,-.04), (-.18,-.09,.04), (.23,.14,.04),
               (-.09,-.02,.07), (.38,.15,-.08), (-.27,-.16,.16),
               (.24,.17,.09), (-.12,-.04,.13), (.09,.03,-.06),
               (-.22,-.14,-.04), (.32,.21,-.03), (.14,.24,.66))
    def flush(pos, spec):
        # Pale foliage comes and goes in patches along the retreating
        # watercourses. Two individuals of one species in adjoining
        # folds have different exposure to the last of the water.
        x, y, _ = pos
        r, g, b = offsets[spec]
        if not (-451 < x < 690 and 0 < y < 305):
            return r, g, b
        gold = sum(exp(-((x-cx)/w)**2-((y-cy)/13)**2)
                   for cx, cy, w in ((-306,174,13),(-236,203,9),(-22,230,18),
                                     (171,142,8),(337,179,9),(422,198,9),(462,205,20)))
        sage = sum(exp(-((x-cx)/w)**2-((y-cy)/16)**2)
                   for cx, cy, w in ((-260,204,9),(-142,262,17),(-107,162,6),
                                     (206,155,17),(278,181,14),(341,172,8),(451,192,14)))
        return r+gold*.84+sage*.36, g+gold*.43+sage*.46, b+gold*.10+sage*.71

    shoots = [[] for _ in range(4)]
    leaf_rng = Random(36016)
    for i, pts in enumerate(stock):
        name = 'Canopy %02d'%i
        tree = crown(i)
        # On the tilted, wide trees an outer twig can overtake the leader.
        # Limit by the actual vertical extent after lean, measured from soil.
        coordinates = np.asarray(tree.v)
        for j, (pos, turn, size, dust) in enumerate(pts):
            a, b, c = Euler(turn).to_matrix()[2]
            sx, sy, sz = size
            top = np.max(coordinates @ (a*sx, b*sy, c*sz))
            if not 6. <= top <= 9.:
                scale = min(8.98, max(6.02, top))/top
                pts[j] = pos, turn, tuple(s*scale for s in size), dust
        scatter(col, name, tree.data(name, materials), [(*p, flush(p[0], i)) for p in pts])
        # Collect terminal buds directly from the instanced branch skeleton.
        # Scatter their shoots once in field space to avoid nested instances.
        for pos, turn, size, dust in pts:
            if not (-400 < pos[0] < 560 and 0 < pos[1] < 305):
                continue
            basis = Euler(turn).to_matrix()
            scale = Vector(size)
            for bud in leaf_rng.sample(tree.buds, min(len(tree.buds),leaf_rng.randint(5,14))):
                delta = basis @ (bud*scale)
                tip = Vector(pos)+delta
                if tip.z > 7.54: continue
                az = math.atan2(delta.y, delta.x)+leaf_rng.uniform(-.59,.59)
                size2 = leaf_rng.uniform(.61,1.21)
                r = (0.,leaf_rng.uniform(-.1,.24),az)
                s = (size2, size2*leaf_rng.uniform(.84,1.27), size2)
                leaf_rng.choice(shoots).append((tip,r,s,dust,flush(pos, i)))
    soft_tips(col, wind, materials, shoots)
    return plan


# Most of the mass is broadleaf. A few weathered, open structures stand
# against it. Leave the open runs free. These sit at former wet margins.
THORNS = ((-350, 144, 8.76), (-336, 157, 6.32), (-250, 154, 6.45),
          (-201, 158, 7.35), (-171, 144, 8.28), (-149, 143, 6.24),
          (-99, 169, 6.23), (-51, 145, 6.73), (4, 218, 7.62),
          (58, 154, 7.62), (76, 149, 6.62), (146, 170, 7.93),
          (237, 201, 6.86), (346, 155, 7.78), (410, 188, 6.76))
FANS = ((-242, 160, 8.85, 1), (-239, 168, 6.35, 0),
        (-72, 201, 8.27, 0), (158, 145, 8.73, 1),
        (166, 151, 6.65, 0), (356, 161, 8.53, 0))


def dry_forks(kind):
    """A few gnarled thorns that dropped almost all of their leaves.
    Sweep successive forks from actual points on the preceding limb.
    """
    b = Parts()
    rng = Random(7849+kind*541)
    u = rng.uniform
    drift = radial(u(0,tau))
    stout = (1., .82, 1.19)[kind]
    bend = drift*u(.35, .88)+UP*u(1.07, 1.97)
    crotch = bend+UP*u(.42, 1.18)+radial(u(0,tau))*.42
    b.sweep([-UP*.25, UP*.42, bend, crotch], [r*stout for r in (.31,.238,.206,.161)], 0, 7)
    for i in range(4):
        v = radial(i*1.5+u(-.15,.15))
        b.sweep([-UP*.06+v*u(.47,.93), UP*.22+v*.24, UP*.78], [.116,.134,.065], 0, 4)
    for i in range(5):
        head = i*2.4+u(-.52,.38)
        v = radial(head)
        side = radial(head+pi/2)
        p = bend if i==1 else crotch
        q = p+v*u(.39,1.27)+side*u(-.31,.38)+UP*u(.39,1.21)
        r = q+v*u(.3,.89)+side*u(-.58,.36)+UP*u(.08,1.14)
        s = r+v*u(.09,.56)+UP*u(.31,1.)
        b.sweep([p, q, r, s], [.141*stout,.109,.086,.062], 0, 6)
        # Stunted side arm with a ragged break.
        tip = q+side*u(.27,.81)+v*u(.5,1.4)+UP*u(-.53,.34)
        b.sweep([q, q.lerp(tip,.67)-UP*.17, tip], [.081,.052,.03], 1, 4, True)
        for j in range(4):
            a = s if not j else q.lerp(r, u(.17,.94))
            t = radial(head+u(-1.35,1.35))
            x = a+t*u(.22,1.11)+UP*u(.19,.89)
            y = x+t*u(.29,.82)+side*u(-.56,.53)+UP*u(-.19,.72)
            end = y+UP*u(.29,.92)+v*u(-.19,.34)
            tone = rng.choice((0,0,0,1))
            # Keep a continuous leader through the last forks. Thin
            # laterals alone tend to vanish during the tracking shutter.
            sections = [.091,.081,.066,.043] if not j else [.081,.067,.051,.03]
            b.sweep([a, x, y, end], sections, tone, 4)
            for k in range(4):
                axis = radial(head+u(-1.81,1.77))
                start = y.lerp(end,u(.17,.94)) if k else x
                mid = start+axis*u(.17,.65)+UP*u(.12,.34)
                last = mid+UP*u(.15,.51)+v*u(.05,.24)
                b.sweep([start, mid, last], [.046,.031,.011], tone, 3)
                b.sweep([mid, mid+axis*.34+UP*u(.06,.34)], [.016,.004], tone, 3)
                if rng.random() < (.23,.02,.46)[kind]:
                    # Last tufts and dry pods on one side of the crown.
                    for _ in range(32):
                        o = mid.lerp(last,.48)+radial(u(0,tau))*u(0,.38)+UP*u(-.34,.29)
                        a1 = radial(u(0,tau))*u(.09,.23)+UP*u(-.16,.18)
                        a2 = Vector((-a1.y,a1.x,0))*.68+UP*u(-.073,.09)
                        b.face([o+a1, o+a2, o-a1, o-a2], rng.choice((2,3,3,4)))
    return b


def fan_palm(fork):
    """Low doum form. Split fan blades, old pendant fronds under the heads."""
    b = Parts()
    rng = Random(3456+fork*312)
    u = rng.uniform
    offset = radial(.44+fork)*u(.45,1.28)
    crotch = UP*(3.25 if fork else 4.2)+offset
    b.sweep([-UP*.17, .45*UP, crotch*.53-offset*.3, crotch],
            [.31,.227,.172,.159], 0, 7)
    for j in range(fork+1):
        elbow = offset+UP*u(4.4, 5.1)+radial(.4+j*pi)*(.95 if fork else .32)
        tip = elbow+radial(.19+j*pi)*(.54 if fork else .27)+UP*u(1.,1.66)
        b.sweep([crotch, elbow, tip, tip+UP*.21], [.156,.128,.185,.231], 0, 7)
        for i in range(35):
            a = i*2.4 + u(-.18,.18)+j
            axis = radial(a)
            side = radial(a+pi/2)
            dead = i<10
            tilt = u(-1.48,-.81) if dead else -.59+(i-10)*.082+u(-.12,.17)
            scale = u(.74,1.23)
            origin = tip+UP*(tilt*.22)
            basepoint = origin+scale*(axis*cos(tilt)+UP*sin(tilt))*(.29 if dead else .76)
            mat = 1 if dead else rng.choice((2,2,3,3,4))
            b.sweep([origin, basepoint], [.054,.023], mat, 3)
            for k in range(8):
                # Each pleat hangs a little more on the dry outer edge.
                c = (k-3.5)*.217
                reach = (axis*cos(tilt-.14)+UP*sin(tilt-.14))*cos(c)+side*sin(c)
                roll = (k%2-.5)*.123
                mid = basepoint+reach*scale*.62+UP*roll
                end = basepoint+reach*scale*u(.86,1.17)-UP*u(.06,.36)
                offset2 = side*(scale*.089)
                b.face([basepoint, mid-offset2, end, mid+offset2], mat)
    return b


def open_growth(col, greens):
    """Lighter silhouettes on the near side of a few opaque stands."""
    mats = [greens[0], weathered_green('Sun-stripped wood', 'B4A387', True)] + greens[1:]
    rng = Random(71437)
    u = rng.uniform
    deposits = []
    for label, count, locs, make in [('Dry thorn', 3, THORNS, dry_forks),
                                     ('River fan', 2, FANS, fan_palm)]:
        stock = [[] for i in range(count)]
        for j, (x,y,h,*spec) in enumerate(locs):
            rot = (u(-.10,.08), u(-.123,.118), u(0,tau))
            scales = (u(.83,1.15),u(.86,1.21),1.)
            stock[spec[0] if spec else j%count].append(((x,y,Z),rot,scales,h))
            deposits.append((x,y,Z,-1))
        for i, batch in enumerate(stock):
            form = make(i)
            coords = np.asarray(form.v)
            for j, (p,rot,size,h) in enumerate(batch):
                row = np.asarray(Euler(rot).to_matrix()[2])
                height = np.max(coords @ (row*size))
                batch[j] = p,rot,tuple(v*h/height for v in size),0.
            name = label+' %02d'%i
            scatter(col,name,form.data(name, mats),batch)
    return deposits


def bush_form(j, mat):
    # Young thorn coppice. Branches start together at the foot and arc
    # down again. Small peripheral sprays keep the projected edge open.
    rng = Random(TUFT_SEED+j*41)
    u = rng.uniform
    b = Parts()
    for a in range(17):
        angle = a*2.4+u(-.42, .42)
        reach = u(.16, 1.8)
        direction = radial(angle)
        side = radial(angle+pi/2)
        end = direction*reach+UP*(u(1.3, 2.25)-.5*reach)
        start = direction*u(0, .19)-UP*.13
        arch = start.lerp(end, .5)+UP*u(-.14, .43)+side*u(-.14, .35)
        b.sweep([start, arch, end], [.044, .024, .01], 0, 4)
        index = rng.choice((1, 1, 2, 2, 3))
        for i in range(4):
            o = end+side*u(-.39, .39)-direction*u(-.27, .58)-UP*u(-.3, .67)
            for k in range(19):
                v = radial(u(0, tau))
                p = o+v*u(.12, .48)+UP*u(-.35, .35)
                t = Vector((-v.y, v.x, 0))*u(.1, .24)+UP*u(-.15, .17)
                q = v*u(.17, .44)+UP*u(-.26, .43)
                # Retreat from the bottom of the crown. Stacking opaque
                # sprays near the soil makes the shade close up to black.
                w = .315+.44*base.smooth((p.z-.02)/1.5)
                t *= w
                q *= w
                b.face([p-t, p+q, p+t, p-q], index)
    return b.data('Stool %d'%j, mat)


def far_leaf(name, rgb):
    """Integrate the sky on broad, two-sided sprays at long range."""
    mat = material(name, rgb, .94)
    nt = mat.node_tree
    p = nt.nodes.get('Principled BSDF')
    p.inputs['Specular IOR Level'].default_value = .0
    back = nt.nodes.new('ShaderNodeBsdfTranslucent')
    back.inputs[0].default_value = colour(rgb)
    split = nt.nodes.new('ShaderNodeMixShader')
    split.inputs[0].default_value = .48
    nt.links.new(p.outputs[0], split.inputs[1])
    nt.links.new(back.outputs[0], split.inputs[2])
    nt.links.new(split.outputs[0], nt.nodes.get('Material Output').inputs[0])
    return mat


def remote_brush(col, wind, patches):
    """Low, broken scrub in the distance. Group the twigs into larger
    sprays here, as individual leaves are smaller than a pixel. Keep a
    meandering lower tier in the last slivers of visible floodplain.
    """
    rng = Random(BRUSH_SEED)
    u = rng.uniform
    mats = [far_leaf('Dusty wood', '686A69'), far_leaf('Dusty leaf', '78857E'),
            far_leaf('Dusty shoots', '879083')]
    for _ in range(BRUSH_DRIFTS):
        cy = u(305, 1425)
        cx = X1-132+86*sin(cy*.014)+u(-82, 12)
        width, spread, size = u(4, 21), u(4, 39), u(.23, .94)
        for i in range(rng.randint(6, 23)):
            x, y = rng.gauss(cx, width), rng.gauss(cy, spread)
            if x > X1-12:
                continue
            r = u(.7, 1.62)*size
            patches[i%BRUSH_FORMS].append(((x, y, Z), (0, 0, u(0, tau)),
                       (r*2.53, r*1.63, r*.72)))
    for j, pts in enumerate(patches):
        b = Parts()
        for k in range(12):
            direction = radial(k*2.4+u(-.36, .48))
            reach = u(.18, 1.63)
            top = direction*reach+UP*(u(1.1, 2.03)-reach*.45)
            b.sweep([-UP*.08, top*.54+UP*.07, top], [.093, .062, .025], 0, 3)
            tone = rng.choice((1, 2, 2))
            for _ in range(42):
                axis = radial(u(0, tau))
                p = top+axis*u(.08, .66)+UP*u(-.42, .34)
                t = axis*u(.19, .48)+UP*u(-.23, .25)
                q = Vector((-axis.y, axis.x, 0))*u(.11, .37)+UP*u(-.28, .28)
                b.face([p+t, p+q, p-t, p-q*.64], tone)
        label = 'Far brush %d'%j
        scatter(col, label, b.data(label, mats), pts, wind, .021)
        # Individual leaf shadows are subpixel. Avoid closing the darks
        # in the interior of a thicket over a kilometre away.
        col.objects[named(label)].visible_shadow = False
        col.objects[named(label+' stock')].visible_shadow = False


def thickets(col, plan, mats, wind):
    rng = Random(PLANT_SEED+31)
    u = rng.uniform
    pts = [[] for _ in range(THICKET_FORMS)]
    # Bramble patches sheltering close to one side of the older trees.
    for i in range(THICKET_COUNT):
        if i%5==0:
            x, y, z, k = rng.choice(plan)
            x += u(-6, 9)
            y += u(-6, 6)
            a = u(0, tau)
            size = u(.45, 1.78)
        xx = x+cos(a)*(i%5)*2.35+u(-1, 1)
        yy = y+sin(a)*(i%5)*1.8+u(-1, 1)
        r = size*u(.53, 1.21)
        powder = .18 if k==len(FRONT)+PALE_GROUP else 0.
        pts[i%THICKET_FORMS].append(((xx, yy, z), (u(-.1, .1), 0, u(0, tau)), (r*1.29, r*u(.86, 1.31), r), powder))
    # The remote floodplain seen in slivers through the first two belts.
    remote = [[] for _ in range(BRUSH_FORMS)]
    for i in range(DISTANT_SCRUB):
        if i%35==0:
            x = u(-1370, 1413)
            y = u(579, 1142)
            h = u(.51, 1.22)
        r = u(.74, 1.52)
        remote[i%BRUSH_FORMS].append(((x+u(-103, 103), y+u(-55, 55), Z),
            (0, 0, u(0, tau)), (r*1.61, r*1.57, h*r*.81)))
    remote_brush(col, wind, remote)
    riparian_belt(pts)
    for i, p in enumerate(pts):
        scatter(col, 'Thorn thickets %d'%i, bush_form(i, mats), p, wind, .023)
    return pts



# A worn service track outside the verge. It crosses the dry channels
# in three places and dissolves into bare ground on the approaches.
SERVICE = (-443., 313.)
STOOLS = ((-389,132,7,.63),(-358,124,2,.53),(-321,150,6,.91),
          (-270,139,3,.61),(-225,132,4,.53),(-201,132,2,.69),
          (-153,126,7,.82),(-114,148,4,.91),(-65,127,2,.46),
          (-41,144,5,.69),(-2,130,7,.91),(13,157,2,.74),
          (61,133,5,.51),(124,143,3,.68),(149,126,5,.77),
          (313,129,3,.72))
MOUNDS = ((-389,125,1.2),(-272,127,.93),(-197,141,.78),(-177,133,1.06),
          (-69,151,1.16),(48,137,.76),(179,121,1.37))


def track_y(x):
    # Follows the windrow, then swings out around an eroded spot.
    return (117.2+2.36*sin(.036*x+2.36)+1.52*sin(.061*x)+.67*sin(.109*x)
            +11.7*exp(-((x+337.)/28.)**2)+9.*exp(-((x+185.)/18.)**2)
            +16.1*exp(-((x-86.)/36.)**2))


def service_track(col):
    rng = Random(846681)
    u = rng.uniform
    v, f, ids = [], [], []
    n = 450
    # Two exposed bands of harder packed laterite. Crumbling dark lips
    # trap dust and a scatter of low stems. A few places are washed flat.
    cross = [(-2.4,-.06),(-1.59,.064),(-1.19,.113),(-1.08,.038),
             (-.49,.043),(-.39,.083),(.33,.081),(.45,.029),(.99,.038),
             (1.14,.099),(1.44,.049),(2.02,-.055)]
    for j in range(n+1):
        x = SERVICE[0]+j*(SERVICE[1]-SERVICE[0])/n
        if 0<j<n: x += u(-.43,.51)
        y = track_y(x)
        rough = .76+.23*sin(.27*x)+.16*sin(.71*x)
        toe = 1.12+.25*sin(.15*x)+.21*cos(.038*x)
        wash = max(exp(-((x-k)/w)**2) for k,w in BARE_CHANNEL)
        end = min(base.smooth(j/14),base.smooth((n-j)/21))
        for i,(dx,z) in enumerate(cross):
            a = len(v)
            q = dx*(1.+(toe-1.)*min(1., abs(dx)*.42))
            q += u(-.042,.042)*max(1.,abs(q))
            h = (z*rough+.016+.023*sin(.238*x+q)+u(-.009,.009)-wash*.102)*end
            if i==0 or i==len(cross)-1: h=-.056
            v.append((x,y+q,Z+h-.041*(1-end)))
            if j and i:
                f.append((a-len(cross)-1, a-1, a, a-len(cross)))
                ids.append(1 if i in (4,8) else 2 if i in (3,9) else 0)
    mats = [surface_variation('Rut lip', ('635339','8E6D44','B8945D'), .72, .93),
            surface_variation('Packed clay', ('866649','C09A72','D4B681'), 1.36, .79),
            surface_variation('Red cut', ('513825','664934','94724D'), 2.3, .92)]
    data = mesh('Old crossings',v,f,mats,ids)
    put(col, 'Old crossings',data)


def termite_clay(col):
    # Rain rounds the high centre and cuts flutes between the buttresses.
    # Use a low weathered form, close in colour to exposed red earth.
    rng = Random(82296)
    u = rng.uniform
    mats = [surface_variation('Exposed clay', ('604330','866345','AF865D'), 3.3, .88),
            surface_variation('Dry cap', ('896044','997350','BF9566'), 5.6, .94)]
    for j in range(3):
        v,f,ids = [],[],[]
        def spire(base, radius, high, segments):
            lean = radial(u(0,tau))*u(.06,.27)
            phase = u(0,tau)
            rings = [(-.097,1.12),(.087,.76),(.271,.52),(.61,.35),(.88,.20),(.98,.11)]
            for k,(z,w) in enumerate(rings):
                first = len(v)
                for i in range(segments):
                    angle = i*tau/segments
                    rib = sin(angle*5.+phase)+.4*cos(angle*7.-phase)
                    r = w*radius*(1.+.241*rib+u(-.17,.17))
                    v.append(base + radial(angle)*r+lean*z+UP*(high*z+u(-.035,.034)))
                    if k:
                        a, b = first+i, first+(i+1)%segments
                        f.append((a-segments,b-segments,b,a))
                        ids.append(1 if k>=4 else 0)
            f.append(tuple(range(first,first+segments)))
            ids.append(1)
        spire(Vector(),1.,1.,17)
        for i in range(5+j):
            p = radial(u(0,tau))*u(.16,.74)
            spire(p,u(.38,.89),u(.2,.88),10)
        label = 'Washed termite clay %d'%j
        stock = []
        for x,y,h in MOUNDS[j::3]:
            stock.append(((x,y,Z),(0.,0.,u(0,tau)),(u(.86,1.34),u(.67,1.06),h)))
        scatter(col, label, mesh(label,v,f,mats,ids),stock)


def scrub(col, wind):
    rng = Random(TUFT_SEED)
    u = rng.uniform
    mats = [weathered_green('Root', '614C3C', True), weathered_green('Thorn', '787646'), weathered_green('Pale thorn', 'A89961')]
    pts = [[] for i in range(5)]
    for j in range(SCRUB_TOTAL):
        x, y, r = rng.choice(FRONT)
        x += u(-r-32, r+32)
        y = (1 if y>0 else -1)*max(W+5, abs(y)+u(-65, 8))
        scl = u(.42, 1.47)
        pts[4 if j<CUT else rng.randrange(4)].append(((x, y, Z), (0, 0, u(0, tau)), (scl, scl*u(.5, 1.3), scl*u(.45, 1.35))))
    # Low regrowth along the wash. One side has been grazed back, and
    # small groups grow together on the lee edge of the bare stretches.
    colony = Random(40958)
    for k, (cx,cy,n,size) in enumerate(STOOLS):
        for i in range(n):
            # Short chains with single outliers. Avoid a row of equal
            # dark blobs projected along the service track.
            d = colony.gauss(0, 2.8)
            x = cx+d+(-4.9 if i==1 else 0.)
            y = max(track_y(x)+2.2,cy+.29*d+colony.gauss(0,1.35))
            r = size*colony.uniform(.56,1.17)*(.69 if i%3==2 else 1.)
            shape = 4 if not i and k%4==0 else colony.randrange(4)
            # An older stem and low suckers. Each colony has an exposed
            # side and one long, tapered edge growing out from its core.
            side = 1 if k%2 else -1
            if n>=4:
                if i==1:
                    r *= 1.77 if n>=6 else 1.37
                    y += 1.17
                elif i==2:
                    y += .81
                elif i>=3:
                    x += side*(i-2)*1.07
                    y += .054*(i-2)**2+.34*(i%2)
                    r *= 1.06-.111*(i-2)
            y = max(track_y(x)+2.15, y)
            pts[shape].append(((x,y,Z),(0.,colony.uniform(-.22,.18),colony.uniform(0,tau)),
                      (r*colony.uniform(.79,1.46),r,r*colony.uniform(.48,1.09))))
    for j, places in enumerate(pts):
        name = 'Scrub %d'%j
        b = Parts()
        for i in range(15):
            direction = radial(u(0, tau))
            end = direction*u(.23, 1.41)+UP*u(.47, 1.21)
            end.x += (.24, -.18, .45, -.35, .04)[j]*end.z
            if j==2:
                end.z *= .59+.41*base.smooth(.6*end.x+.28)
                end.x *= 1.29
            elif j==3:
                end.z *= 1.13
                end.y *= .71
            elif j==4: end *= .45
            b.sweep([UP*-.09, end*.46-UP*.12, end], [.063, .035, .018], 0, 4, True)
            if j==4 and i>4: continue
            for _ in range(42):
                a = u(0, tau)
                v = radial(a)*u(.14, .56)+UP*u(-.14, .48)
                t = radial(a+pi/2)*u(.12, .3)
                origin = end+radial(u(0, tau))*u(.02, .37)+UP*u(-.3, .24)
                tint = rng.choice((1, 2))
                if j==2 and i in (0,3,7,9,11): continue
                if j==3 and i%3==0: continue
                b.face([origin-t, origin+v, origin+t], 1 if j==2 and i%3 else tint)
        # Low shrubs take the brunt of dust thrown up along the track.
        # The weathering is shared by the leaves on each plant.
        worn = []
        for pos, rot, scale in places:
            x, y, _ = pos
            edge = 0.0
            if SERVICE[0] < x < SERVICE[1] and y > 0.:
                edge = exp(-((y-track_y(x))/14.)**2)
            tint = .13*edge*(.52+.47*sin(1.8*x+.39*y))
            worn.append((pos, rot, scale, tint))
        scatter(col, name, b.data(name, mats), worn, wind, .074)
    return pts


def silt_fan(j, mats):
    """Wind trapped fines and the low, spent grass around woody plants.
    About twelve cm of relief before scaling. Loose ends cross the soil
    boundary so a single long exposure doesn't turn it into a smooth line.
    """
    rng = Random(SILT_SEED+j*313)
    u = rng.uniform
    b = Parts()
    count = 21
    mid = UP*u(.09, .17)
    rays = []
    phase = u(0, tau)
    for i in range(count):
        a = tau*(i+u(-.25, .25))/count
        v = radial(a)*(u(.81, 1.18)+.15*sin(a*3+phase)+.17*cos(a))
        rays.append((mid, v*u(.24, .37)+UP*u(.08, .175),
                     v*u(.52, .75)+UP*u(.019, .107), v-UP*u(.018, .053)))
    for i, (m, p, q, r) in enumerate(rays):
        _, s, t, v = rays[(i+1)%count]
        b.face([m, p, s], 0)
        b.face([p, q, t, s], rng.choice((0, 1, 1)))
        b.face([q, r, v, t], 1)
    # The taller stems share a root. The short straw lies across the lip.
    for i in range(SILT_SPOTS):
        centre = radial(u(0, tau))*u(.43, 1.12)
        centre.x += .17
        size = u(.16, .48)*(.76+.29*sin(5.*centre.x+phase))
        blade = rng.choice((2, 3, 3, 4, 5))
        for _ in range(SILT_BLADES):
            root = centre+radial(u(0, tau))*u(0, .14)-.028*UP
            a = u(0, tau)
            tip = root+radial(a)*u(.06, .25)+UP*size*u(.41, 1.19)
            tip.x += .07
            side = radial(a+pi/2)*u(.008, .026)
            b.face([root-side, root+side, tip], blade if rng.random()<.68 else rng.randrange(2, 6))
    return b.data('Root fan %d'%j, mats)


def tree_floor(col, plan, thorns, shrubs, tufts, open_roots):
    """Base the small islands on the actual foot positions. The long axes
    of the fans run approximately along the wind, across the line of sight.
    """
    rng = Random(SILT_SEED)
    u = rng.uniform
    stock = [[] for _ in range(SILT_FORMS)]
    heading = math.atan2(base.WIND[1], base.WIND[0])
    def deposit(x, y, width, height):
        if not (-845<x<1230 and W+1.65*width<y<565):
            return
        scale = width, width*u(.39, .92), height
        stock[rng.randrange(SILT_FORMS)].append(
            ((x, y, Z), (0, 0, heading+u(-.88, .57)), scale))
    for x, y, z, k in plan:
        deposit(x, y, u(3.7, 8.2), u(.95, 2.05))
    for batch in shrubs+thorns:
        for (x, y, z), rot, (w, d, h), *_ in batch:
            deposit(x, y, w*u(1.42, 2.83), u(.47, 1.13)*min(w, 1.52))
    # Little spreading tongues of grass around some of the exposed tussocks.
    for batch in tufts:
        for (x, y, z), rot, (w, d, h) in batch:
            if y>W and rng.random()<.051:
                deposit(x, y, u(1.31, 3.72)*w, u(.23, .94)*h)
    # Drier, very low patches between the taller stands. Leave bare passages
    # crossing the flow where the silt has drained away.
    for j in range(WASH_FANS):
        x = u(-711, 990)
        y = u(W+17., 365.)
        a = u(-1.19, .78)
        h = u(.24, .88)
        for _ in range(rng.randint(7, 21)):
            d = rng.gauss(0., 12.)
            xx = x+d*cos(a)+rng.gauss(0., 4.)
            yy = y+d*sin(a)+rng.gauss(0., 3.)
            if not opening(xx, yy):
                deposit(xx, yy, u(1.66, 6.04), h*u(.64, 1.26))
    for x, y, z, k in open_roots:
        deposit(x, y, u(2.3, 5.5), u(.76, 1.58))
    mats = [surface_variation('Root litter', ('342D1F', '5B4A30', '816337'), 4., .92),
            surface_variation('Wind drift', ('675135', '846D43', 'BD945E'), 7., .94)]
    mats.extend(material('Spent stem %d'%j, c, .88)
                for j, c in enumerate(('615233', '84713C', 'A1884B', 'BC9B64')))
    for j, pts in enumerate(stock):
        scatter(col, 'Silt at roots %d'%j, silt_fan(j, mats), pts)


def rootbed(data, stock):
    """Ground the landing-end colonies in small fans of drier silt and litter."""
    patches = [(xyz, scale[0]) for batch in stock for xyz, _, scale in batch
             if BX<=xyz[0]<=BX+200 and abs(xyz[1])<W]
    kd = KDTree(len(patches))
    for i, (p, _) in enumerate(patches):
        kd.insert(p, i)
    kd.balance()
    values = []
    for v in data.vertices:
        x, y, z = v.co
        edge = base.smooth((BX+200-x)/32.)*base.smooth((W-abs(y))/23.)
        if edge==0:
            values.append(.0)
            continue
        p, i, dist = kd.find(v.co)
        weight = patches[i][1]
        # Less than 3 m of a halo, broken at the edge by the soil texture.
        r = 1.2+weight*1.28
        values.append(.69*edge*exp(-(dist/r)**2))
    data.attributes.new('rootbed', 'FLOAT', 'POINT').data.foreach_set('value', values)


def ground_cover(col, surface, wind, end_grid):
    """Low dry-season grasses. Density follows three shallow channels and
    the little islands of shade under the nearer stands. Bare in the gaps.
    """
    rng = Random(TUFT_SEED+1)
    u = rng.uniform
    stock = [[] for _ in range(GRASS_FORMS)]
    def patch(x, y, major, minor, t, size, n):
        for k in range(n):
            along = rng.gauss(0, .56)*major
            across = rng.gauss(0, .49)*minor
            q = x+along*cos(t)-across*sin(t)
            r = y+along*sin(t)+across*cos(t)
            if AX<=q<=BX and abs(r)<W+1: continue
            if abs(q-base.APRON[0])<110 and abs(r-base.APRON[1])<62: continue
            if q<BX and abs(r)<265 and opening(q, r): continue
            h = u(.37, 1.34)*size
            s = u(.68, 1.5)*size
            which = rng.randrange(GRASS_FORMS)
            z = surface(q, r)
            stock[which].append(((q, r, z), (0, 0, u(0, tau)), (s, s*u(.48, 1.5), h)))
    for j, (cx, cy, r) in enumerate(FRONT):
        for m in range(12 if cy>0 and -655<cx<820 else 3):
            x = cx+u(-1.45, 1.45)*r
            y = cy+u(-.94, .41)*r
            patch(x, y, u(2, 9), u(.85, 4), u(-.32, .29), u(.76, 1.9), rng.randint(7, 39))
    # Thin channels, meandering through the bare red ground below the crowns
    for start, end, offset, drift in CHANNELS:
        for j in range(86):
            x = u(start, end)
            y = offset+sin(.029*x)*5+cos(.106*x)*1.63+drift*(x-start)+u(-1.6, 1.6)
            patch(x, y, u(1.6, 6.2), u(.28, 2.1), u(-.17, .23), u(.41, 1.38), rng.randint(16, 58))
    # Ochre fans at the eroded sides of the clearing
    for j in range(END_ISLANDS):
        d = u(6, 239)
        edge = 42-d*.091+3.1*sin(.07*d)
        y = rng.choice((-1, 1))*(edge+u(-6., 31.))
        if d>103 and j%2==0:
            y = u(-45, 45)
        patch(BX+d, y, u(.38, 4.6), u(.55, 2.85), u(-.62, .47), u(.24, .93), rng.randint(5, 37))
    for d, y, a, b, t, h in CLEARING_TUFTS:
        patch(BX+d, y, a, b, t, h, 32)
    # Short grass hangs on below the dry silt lip where it runs out of
    # the compacted centre. Use a different stream from the larger islands.
    runoff_rng = Random(RILL_SEED)
    for start, y0, y1, drift, width, depth in SCOURS:
        for _ in range(RILL_PATCHES):
            y = y0+(y1-y0)*runoff_rng.uniform(.34, .95)
            if abs(y)<15:
                continue
            k = abs(y-y0)
            d = start+drift*k+wash_bend(start, y0, k)+width*runoff_rng.uniform(.44, 1.04)
            patch(BX+d, y, u(.6, 1.83), u(.21, .64), math.atan2(y-y0, k*drift),
                  u(.18, .45), rng.randrange(6, 24))
    # Old washouts in the low strip visible below the nose. Trace
    # the scours across the grass rather than leaving one continuous fringe.
    drought = Random(TUFT_SEED+19)
    for j, batch in enumerate(stock):
        keep = []
        for p, rot, (w, d, h) in batch:
            x, y, z = p
            if W<y<156:
                exposure = max(exp(-((x-xc-1.37*(y-130))/width)**2) for xc, width in BARE_CHANNEL)
                if drought.random()<.11+.89*exposure:
                    continue
                h *= 1.-.63*exposure
                h *= .83+.19*sin(.23*x-.153*y)+.18*sin(.98*y+.74*x)
                h *= .96+.29*sin(.38*x+.067*y)+.20*cos(.84*x-.42*y)
                if SERVICE[0]<x<SERVICE[1]:
                    h *= .11+.89*base.smooth((abs(y-track_y(x))-1.05)/1.24)
            keep.append((p, rot, (w, d, h)))
        stock[j] = keep
    # Tufts just outside the wheel ruts, intermittently grazed away.
    # The roots track the same path as the packed soil.
    verge = Random(78326)
    for k in range(76):
        x = verge.uniform(SERVICE[0]+22., SERVICE[1]-19.)
        side = verge.choice((-1.,1.))
        h = verge.uniform(.28, 1.19)
        for i in range(verge.randrange(3, 16)):
            xx = x+verge.gauss(0,1.8)
            yy = track_y(xx)+side*verge.uniform(1.56,3.41)
            size = h*verge.uniform(.52,1.42)
            if yy<=W+.7: continue
            verge.choice(stock).append(((xx,yy,Z), (0,0,verge.uniform(0,tau)),
                                      (size,size*1.17,size*verge.uniform(.55,1.26))))
    rootbed(end_grid, stock)
    # Only short, scattered growth on the lee side of the windrow.
    roll_rng = Random(ROLL_SEED)
    for start, length, scatter_width, size, count in ROLL_GROWTH:
        for i in range(count):
            yy = roll_rng.gauss(start, length*.55)
            xx = BX+roll_front(yy)+roll_rng.gauss(.88, scatter_width)
            s = size*roll_rng.uniform(.63, 1.37)
            stock[roll_rng.randrange(GRASS_FORMS)].append(
                ((xx, yy, surface(xx, yy)), (0, 0, roll_rng.uniform(0, tau)),
                 (s, s*roll_rng.uniform(.59, 1.32), s*roll_rng.uniform(.41, 1.4))))
    # Thin mat of much smaller, wind-dried leaves at a few of the roots.
    # Vary the spread and leave other plants alone in the hard earth.
    satellite = Random(TUFT_SEED+222)
    for group in stock:
        for p, rot, scale in list(group):
            x, y, z = p
            if x<BX+8 or x>BX+250 or abs(y)>W or satellite.random()<.43:
                continue
            for _ in range(satellite.randrange(1, 4)):
                xx = x+satellite.gauss(0, .52)
                yy = y+satellite.gauss(0, .36)
                group.append(((xx, yy, surface(xx, yy)), (0, 0, satellite.uniform(0, tau)),
                    (scale[0]*.82, scale[0]*.74, scale[2]*satellite.uniform(.16, .57))))
    mats = [material('Dry grass '+str(j), c, .84) for j, c in enumerate(
        ('917943', 'B79C65', 'A8814A', '71662F', '878344', 'CAAD72', '5E6532', 'DDCA91'))]
    mats[7].node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value = .61
    for j, spots in enumerate(stock):
        scatter(col, 'Tussock %02d'%j, tussock(j, mats), spots, wind, .176)
    return stock


def tussock(j, mats):
    """Splayed root bunch, curled flag leaves and a few last heads."""
    rng = Random(TUFT_SEED*3+j)
    u = rng.uniform
    b = Parts()
    brown = (0, 1, 1, 2, 2, 5) if j<4 else (0, 2, 3, 4, 4, 6)
    reed = Random(TUFT_SEED+16*j)
    shade = reed.choice((1, 5, 5, 7))
    for i in range(58+j*2):
        turn = u(0, tau)
        out = radial(turn)
        side = radial(turn+pi/2)*u(.005, .019)
        v = out*u(.0, .15)
        extent = u(.14, .46)
        root = v-UP*.055
        stem = v+out*extent*.41+UP*u(.15, .4)
        if i%9==0:
            stem += UP*.18
        tip = stem+out*extent*.62+UP*(u(.075, .26)-.6*extent)+Vector((.069, .031, 0))
        c = rng.choice(brown)
        b.face([root-side, root+side, stem+side, stem-side], c)
        b.face([stem-side, stem+side, tip], c)
        if i%9==0:
            head = tip+UP*u(.07, .14)+out*.05
            top = head+UP*reed.uniform(.04, .275)+Vector((.046, .018, 0.))
            b.face([tip-side*.31, tip+side*.31, head+side*.27, head-side*.27], c)
            b.face([head-side*.96, head+side*.91, top], shade)
    return b.data('Wind-dried grass %d'%j, mats)


def gravel_form(index, mats):
    rng = Random(LAND_SEED+732*index)
    u = rng.uniform
    b = Parts()
    for j in range(9):
        p = Vector((rng.gauss(0, .25), rng.gauss(0, .1), 0.))
        r = u(.024, .086)*u(.51, 1.4)
        offsets = [radial(tau*i/5+u(-.2, .2))*r*u(.65, 1.21) for i in range(5)]
        top = p+UP*r*u(.21, .74)
        c = rng.choice((0, 1, 1, 2, 3))
        for i in range(5):
            a = p+offsets[i]-UP*r*u(.12, .29)
            q = p+offsets[(i+1)%5]-UP*r*.24
            b.face([q, a, top], c)
    return b.data('Scree %02d'%index, mats)


def scattered_stones(col, surface):
    """Sorted by the blade along both shoulders, then washed across in fans."""
    mats = [material('Gravel '+str(j), c, .81) for j, c in enumerate(
        ('594432', '80583F', 'B5936D', 'AE6E4A'))]
    rng = Random(LAND_SEED)
    washed = Random(ROLL_SEED+41)
    u = rng.uniform
    pts = [[] for _ in range(6)]
    for j in range(STONE_PATCHES):
        d = u(.4, 131)
        if j%3:
            y = rng.choice((-1, 1))*(base.EDGE+u(-.15, .54)+.162*d)
        else:
            y = u(-31, 59)
        drift = 0.
        if j%5==0:
            d = u(.6, 1.7)
            if abs(y)>base.EDGE+1:
                # Outside the paving, loose stone accumulates on the
                # grader's broken lip or runs back towards the shoulder.
                drift = max(0., roll_front(y)*washed.uniform(.33, 1.25)-1.)
        for k in range(rng.randint(7, 34)):
            x = BX+d+u(-.27, .21)+rng.gauss(0, 2.51)
            yy = y+rng.gauss(0, .48)
            if x<BX+.93: continue
            s = u(.41, 1.53)
            x += drift
            pts[rng.randrange(len(pts))].append(((x, yy, surface(x, yy)-.004),
                (0, 0, u(-.53, .68)), (s, s*u(.76, 1.65), s)))
    for j, spots in enumerate(pts):
        scatter(col, 'Ironstone gravel %d'%j, gravel_form(j, mats), spots)


def apron(col):
    """A couple of quiet warm-grey concrete parking bays beyond the port verge."""
    x, y = base.APRON
    pad = surface_variation('Warm concrete', ('837862', '998D79', 'AEA38A'), .092, .89)
    seam = material('Raked joints', '675A49')
    paint = material('Tail in lines', 'C1AC6E')
    patch = surface_variation('Parking stand patch', ('827763', '90816A', 'A39A89'), .251, .83)
    b = Parts()
    b.face([(x+dx, y+dy, Z+.021) for dx, dy in
            ((-94, -48), (90, -48), (90, 48), (-76, 48), (-94, 30))], 0)
    # Sawn joints, running marks and a few replacement bays
    rng = Random(LAND_SEED+2)
    for i in range(-11, 12):
        for j in range(-6, 7):
            a, c = x+i*8, y+j*8
            if i< -9 and j>3: continue
            if i<11 and j<6 and rng.random()<.057:
                b.face([(a, c, Z+.022), (a+8, c, Z+.022), (a+8, c+8, Z+.022), (a, c+8, Z+.022)], 3)
            if i<11:
                b.face([(a, c, Z+.023), (a+8, c, Z+.023), (a+8, c+.024, Z+.023), (a, c+.024, Z+.023)], 1)
            if j<6:
                b.face([(a, c, Z+.024), (a+.023, c, Z+.024), (a+.023, c+8, Z+.024), (a, c+8, Z+.024)], 1)
    for j, (a, c) in enumerate(base.STANDS):
        t = PARK_ANGLES[j]
        for d in range(0, 32, 5):
            b.face([(a+cos(t)*p-sin(t)*q, c+sin(t)*p+cos(t)*q, Z+.026)
                    for p, q in ((d, 0), (d+4, 0), (d+4, .137), (d, .137))], 2)
    put(col, 'Hardstanding', b.data('Hardstanding', [pad, seam, paint, patch]))


def section_body(b, stations, mat, steps=24):
    """Round-section stressed skin, nose to tail."""
    for i, (x, z, r) in enumerate(stations):
        k = len(b.v)
        b.v.extend((x, r*cos(j*tau/steps), z+r*sin(j*tau/steps)) for j in range(steps))
        if i==0: continue
        for j in range(steps):
            a, c = k+j, k+(j+1)%steps
            b.f.append((a-steps, c-steps, c, a))
            b.m.append(mat if sin((j+.5)*tau/steps)>-.23 else 2)


def foil(b, verts, height, colour_index=0, edge=2):
    lower = [Vector(p)-Vector(height) for p in verts]
    b.face(verts, colour_index)
    b.face(lower[::-1], edge)
    for i in range(len(verts)):
        b.face([verts[i-1], lower[i-1], lower[i], verts[i]], edge)


def side_windows(b, side, length, r, z, step):
    for i in range(length):
        if i==3 or i==length-3: continue
        origin = -10.7+step*i
        b.face([(origin+.121*cos(tau*j/9), side*(r+.012), z+.14+.183*sin(tau*j/9))
                for j in range(9)], 3)
    # Raked flight-deck glazing, dark enough to read even as a reflection
    def skin(x, y, h):
        return (x, side*(y+.102), z+h+.07)
    b.face([skin(-14.44, .125, .638), skin(-13.98, 1.04, .4),
            skin(-13.38, .94, .91), skin(-13.88, .098, 1.09)], 3)
    b.face([skin(-13.94, 1.08, .4), skin(-12.32, 1.49, .34),
            skin(-12.29, 1.34, .85), skin(-13.33, .91, .865)], 3)


def wheels(b, side, body_z):
    for xx, yy, r in ((-10.9, .15, .34), (2.1, 2.46, .47)):
        b.sweep([(xx, side*yy, r), (xx, side*(yy-.09), body_z)], [.083, .155], 2, 6)
        b.sweep([(xx, side*yy-.12, r), (xx, side*yy+.12, r)], [r, r], 1, 12, True)
        b.sweep([(xx, side*yy-.135, r), (xx, side*yy+.135, r)], [.53*r, .53*r], 2, 10, True)


def transport_jet(b):
    section_body(b, [(-16, 3, .01), (-15.87, 3, .37), (-15.45, 3.05, .72), (-14.7, 3.19, 1.04),
               (-13.84, 3.31, 1.285), (-12.31, 3.465, 1.558), (-11.3, 3.51, 1.625),
               (8.1, 3.51, 1.625), (11.5, 3.74, 1.37), (15.1, 4.09, .73), (17.2, 4.29, .104), (17.47, 4.34, .01)], 0)
    foil(b, [(9.66, .17, 4.76), (14.26, .17, 9.36), (16.32, .17, 9.36), (15.87, .17, 4.15)], (0, .34, 0))
    for side in (-1, 1):
        side_windows(b, side, 23, 1.625, 3.51, .79)
        wheels(b, side, 2.46)
        foil(b, [(-3.17, side, 2.6), (5.74, 17*side, 3.51), (7.14, 17*side, 3.52),
                (4.25, 4.5*side, 2.74), (3.97, side, 2.55)], (0, 0, .212))
        foil(b, [(12.5, 0, 6.71), (15.9, 6.12*side, 6.9), (17.15, 6.12*side, 6.89), (15.1, 0, 6.71)], (0, 0, .156))
        foil(b, [(6.7, side, 3.72), (7.1, 2.5*side, 3.72), (10.61, 2.5*side, 3.72), (11.42, side, 3.72)], (0, 0, .23), 2)
        def nacelle(x): return (x, side*2.57, 3.6)
        b.sweep([nacelle(i) for i in (6.34, 6.7, 9.86, 10.5, 11.23)], [.621, .75, .74, .695, .463], 2, 16, True)
        b.sweep([nacelle(6.31), nacelle(6.34)], [.555, .555], 3, 16, True)
        b.sweep([nacelle(11.23), nacelle(11.58)], [.447, .329], 1, 16, True)


def transport_twin(b):
    section_body(b, [(-16, 3, .01), (-15.5, 3, .56), (-14.7, 3.12, 1.), (-13.5, 3.27, 1.3),
            (-12, 3.36, 1.51), (-11.3, 3.4, 1.56), (6.85, 3.4, 1.56), (11.3, 3.92, 1.11),
            (14.2, 4.46, .47), (15.22, 4.68, .01)], 0)
    foil(b, [(8.7, .18, 4.61), (12.12, .18, 10.2), (14.4, .18, 10.1), (14.76, .18, 4.24)], (0, .36, 0))
    for side in (-1, 1):
        side_windows(b, side, 18, 1.56, 3.4, .947)
        wheels(b, side, 3.9)
        foil(b, [(-3., 0, 4.6), (-2.62, 7.5*side, 4.74), (-1.11, 17.1*side, 5.22),
                (.66, 17.1*side, 5.24), (1.86, 0, 4.64)], (0, 0, .29))
        foil(b, [(9.02, 0, 4.61), (11.63, 6*side, 5.4), (13.77, 6*side, 5.4), (13., 0, 4.61)], (0, 0, .19))
        y = side*4.69
        b.sweep([(i, y, 4.11) for i in (-5.66, -4.42, .09, 1.15)], [.45, .87, .77, .14], 2, 14, True)
        b.sweep([(-6.55, y, 4.11), (-5.7, y, 4.11)], [.055, .43], 0, 12, True)
        for j in range(4):
            t = side*.36+pi*j/2
            u = Vector((0, cos(t), sin(t)))
            v = Vector((0, -sin(t), cos(t)))
            c = Vector((-5.92, y, 4.11))
            b.face([c-v*.126, c+u*2.13-v*.086, c+u*2.13+v*.086, c+v*.126], 1)


def transports(col):
    paint = material('Dusty upper paint', 'D1CFC3', .52)
    rubber = material('Wheel', '3F3933')
    metal = material('Apron alloy', '858580', .36, .49)
    window = material('Smoked glass', '283C45', .18, .4)
    for i, (x, y) in enumerate(base.STANDS):
        label = ('Rear jet transport', 'High wing transport')[i]
        p = Parts()
        if i==0:
            transport_jet(p)
        else:
            transport_twin(p)
        ob = put(col, label, p.data(label, [paint, rubber, metal, window]), (x, y, Z+.025))
        ob.rotation_euler.z = PARK_ANGLES[i]
        ob.scale = ((1, 1, 1), (.668, .737, .713))[i]
        ob.data.set_sharp_from_angle(angle=math.radians(47))
        ob.data.polygons.foreach_set('use_smooth', [True]*len(ob.data.polygons))


def arrange_shaders(col):
    """Leave material graphs readable for the shot and surface passes."""
    materials = {m for ob in col.objects for m in ob.data.materials}
    for mat in materials:
        nt = mat.node_tree
        if len(nt.nodes)<3:
            continue
        parents = {n:[] for n in nt.nodes}
        for link in nt.links:
            parents[link.to_node].append(link.from_node)
        depths = {}
        def visit(n, depth):
            if depth<=depths.get(n, -1):
                return
            depths[n] = depth
            for src in parents[n]:
                visit(src, depth+1)
        visit(nt.nodes.get('Material Output'), 0)
        rows = {}
        for n, depth in depths.items():
            x = 360-340*depth
            y = rows.get(depth, 340.)
            n.location = (x, y)
            rows[depth] = y-(820 if n.type=='BSDF_PRINCIPLED' else
                           492 if n.type in {'TEX_NOISE', 'TEX_COORD', 'MAP_RANGE'} else 335)


def build():
    col = bpy.data.collections.new('HORIZON')
    bpy.context.scene.collection.children.link(col)
    surface, end_grid = terrain(col)
    wind = breeze()
    tufts = ground_cover(col, surface, wind, end_grid)
    scattered_stones(col, surface)
    mats = forest_materials()
    plan = tree_line(col, mats, wind)
    thorns = thickets(col, plan, mats, wind)
    shrubs = scrub(col, wind)
    open_roots = open_growth(col, mats)
    service_track(col)
    termite_clay(col)
    tree_floor(col, plan, thorns, shrubs, tufts, open_roots)
    apron(col)
    transports(col)
    arrange_shaders(col)
