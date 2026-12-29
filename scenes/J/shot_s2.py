"""J, S2 • What stays. The light leaves before the shadow does."""

from math import atan2

import bpy
from mathutils import Vector

import base
import filmlook


# The start of the arm's travel is ten frames ahead of the cut. Each row
# holds (u, v, height) in apron metres, then (u, height) of the aim at v=0.
START = (6.02, -263.08, 12.06, 24.45, 1.32)
END = (5.17, -263.51, 13.54, 24.55, -1.20)
LENS = 125.0
STOP = 4.0
FOCUS = 258.0
LOCK = 73


def _frame(scene):
    cam = scene.camera
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    d.lens = LENS
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width = 36.0
    d.dof.focus_object = None
    d.dof.focus_distance = FOCUS
    d.dof.aperture_blades = 8
    filmlook.dof(cam, 'wide', fstop=STOP)

    # Rise just enough to open the interval between the two nose shapes.
    # Come to rest one frame after the last footfall. Keep the horizon level.
    cam.rotation_mode = 'XYZ'
    for f in range(LOCK + 1):
        t = (f + 10) / (LOCK + 10)
        q = t * t * (3 - 2 * t)
        u, v, h, x, z = (a + q * (b - a) for a, b in zip(START, END))
        cam.location = base.at(u, v, h)
        axis = Vector(base.at(x, 0, z)) - cam.location
        cam.rotation_euler = axis.to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
    for fc in cam.animation_data.action.fcurves:
        fc.extrapolation = 'CONSTANT'
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'


def _trim(name, stops):
    lamp = bpy.data.lights.get('LOOK_' + name)
    if lamp:
        lamp.exposure += stops


def _gap(scene, name, receivers, u, v, z, width, height, watts, rgb, *, diffuse=False):
    """Long patches of the sky. Only the broad one contributes diffuse light."""
    d = bpy.data.lights.new('S2_' + name, 'AREA')
    o = bpy.data.objects.new(d.name, d)
    scene.collection.objects.link(o)
    o.location = base.at(u, v, z)
    o.rotation_euler = (atan2(-v, z - 6.4), 0, base.YAW)
    o.light_linking.receiver_collection = receivers
    o.visible_diffuse = diffuse
    o.visible_volume_scatter = False
    o.visible_transmission = False
    d.shape = 'RECTANGLE'
    d.size, d.size_y = width, height
    d.energy, d.color = watts, rgb
    d.cycles.max_bounces = 0
    return o


def _last_light(scene, jet):
    # Extend the reflected strip from LOOK_Silver onto the bowed nose.
    # The aft edge stays fixed. As the opening closes from the left,
    # reduce power in proportion to area as well as cloud transmission.
    power = 42100.0
    rim = _gap(scene, 'Western break', jet, 16, 43, 55.0, 64, 12.7,
               power, (1, .90, .783))
    opening = (
        (1, -16, 1), (26, -16, 1), (43, -7, .94), (57, 8, .81),
        (71, 25, .62), (78, 37, .19), (84, 43, 0),
    )
    for f, left, gain in opening:
        length = 48 - left
        rim.location = base.at(left + .5 * length, 43, 55.)
        rim.data.size = length
        rim.data.energy = power * (length / 64) * gain
        rim.keyframe_insert('location', frame=f)
        rim.data.keyframe_insert('size', frame=f)
        rim.data.keyframe_insert('energy', frame=f)

    # Only the bottom of the opening reflects from the nearly horizontal
    # port glass. Keep this low return off the two adjacent access lids.
    stations = tuple(f'{base.JET_PREFIX}.{name}.' for name in ('QMC', 'IR', 'IAP', 'LANL'))
    parts = [o for o in jet.all_objects if o.name.startswith(stations)
             and ('.Pane' in o.name or '.Retainer' in o.name)]
    if parts:
        optics = bpy.data.collections.new('S2_Roof glass')
        for o in parts:
            optics.objects.link(o)
        peak = 2250.0
        reflection = _gap(scene, 'Lower break', optics, 41.6, 39, 7.585,
                          12.7, 1.12, peak, (1, .822, .562))
        for f, gain in ((1, 1), (26, 1), (53, .85), (66, .51), (74, .17), (82, 0)):
            reflection.data.energy = peak * gain
            reflection.data.keyframe_insert('energy', frame=f)


def _light_colour(scene):
    # More open zenith for horizontal surfaces, less fill from the east.
    # Leave the western sun, the ice and the colour of the horizon alone.
    w = scene.world.node_tree.nodes
    sky = w.get('LOOK_Skylight')
    if sky:
        for e, rgb in zip(sky.color_ramp.elements, (
                (.09,.168,.244), (.064,.127,.209),
                (.096,.15,.222), (.19,.212,.264))):
            e.color = (*rgb, 1.)
        for link in sky.outputs[0].links:
            n = link.to_node
            if n.type == 'MIX_RGB' and n.blend_type == 'ADD':
                n.inputs[2].default_value = (.034,.100,.176,1.)
    # Cloud bases are cooler toward the unlit end of the field.
    deck = w.get('LOOK_Violet shelf')
    if deck:
        deck.color_ramp.elements[1].color = (.208,.261,.382,1)
    air = w.get('LOOK_Dust to high blue')
    if air:
        air.color_ramp.elements[2].color = (.565,.586,.69,1.)
    # A warmer return comes from the sunlit stand. The
    # reflection reaches forward of the wing and softens below the cheek.
    bounce = bpy.data.objects.get('LOOK_Paving')
    if bounce:
        bounce.location = base.at(24.5, -4.15, .022)
        bounce.data.color = (.766, .843, .791)
        bounce.data.size = 49.
        bounce.data.size_y = 5.7


def _paintwork():
    # Read the actual wash map. Its red channel already follows the
    # transverse seams, the two courses of each bay and the washed strip.
    mat = bpy.data.materials.get(base.JET_PREFIX + '.white')
    if mat:
        nt = mat.node_tree
        p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        base_colour = p.inputs['Base Color']
        if base_colour.is_linked:
            mix = base_colour.links[0].from_node
            if mix.type == 'MIX_RGB' and mix.inputs[0].is_linked:
                gain = nt.nodes.new('ShaderNodeMath')
                gain.label = 'S2 / Film on the individual sheets'
                gain.operation = 'MULTIPLY'
                gain.location = mix.location + Vector((-236,180))
                gain.inputs[1].default_value = 2.04
                gain.use_clamp = True
                nt.links.new(mix.inputs[0].links[0].from_socket, gain.inputs[0])
                nt.links.new(gain.outputs[0], mix.inputs[0])


def _pours():
    # Retain the wheel transfers, pale dust and patches seen in S1.
    # Vary the stone in the existing poured slabs, including older
    # replacements crossing the penumbra. Colours multiply dry binder.
    import numpy as np
    obj = bpy.data.objects.get('APRON_Pours and expansion cuts')
    if not obj:
        return
    m = obj.data
    attr = m.attributes.get('APRON_batch')
    if not attr:
        return
    pts = np.empty((len(m.vertices), 3), dtype='f')
    rgb = np.empty_like(pts)
    m.vertices.foreach_get('co', pts.ravel())
    attr.data.foreach_get('vector', rgb.ravel())
    i = np.floor((pts[:,0]-base.SLOT_U)/base.SLAB)
    j = np.floor((pts[:,1]-base.SLOT_V)/base.SLAB+.5)
    rgb[:] = 1. + (rgb - 1.) * 1.6
    for a,b,mult in (
        (1,2,(.82,1.08,1.32)), (6,-2,(.82,1.08,1.32)),
        (2,-9,(.91,1.06,1.19)), (3,-9,(.95,1.065,1.17)),
        (-1,-14,(.83,.98,1.11)), (4,-14,(.82,1.04,1.33)),
        (0,-18,(1.13,1.21,1.24)), (2,-19,(1.29,1.21,1.06)),
        (3,-19,(1.21,1.14,1.03)), (1,-23,(1.15,1.10,1.04))):
        rgb[(i == a) & (j == b)] = mult
    attr.data.foreach_set('vector',rgb.ravel())
    m.update()
    for name in ('APRON_Cured cement', 'SPALL_Cement'):
        mat = bpy.data.materials.get(name)
        if mat and mat.use_nodes:
            for n in mat.node_tree.nodes:
                if n.label == 'J / Cement and laterite':
                    n.inputs[1].default_value = (1.06,1.04,1.065,1.)
                    n.inputs[2].default_value = (.522,.818,1.174,1.)


def _thorns():
    # Break the common skyline while keeping the old forks anchored.
    # Tall trees remain within the 6 to 9 metre survey.
    changes = {
        4: (1.13,.81), 5: (1.04,.8), 6: (1.02,.81), 7: (.84,1.16),
        9: (1.23,.87), 10: (.93,.89), 12: (.80,.86), 13: (1.02,.81),
        14: (.73,.83), 15: (.93,.91), 16: (1.16,1.27), 17: (.85,.80),
        18: (1.32,.83), 19: (1.09,1.18), 20: (1.17,1.22),
        21: (1.07,.78), 24: (.81,1.22), 26: (.82,.88)
    }
    for index,(height,spread) in changes.items():
        ob = bpy.data.objects.get('GROVE_Canopy_%03d' % index)
        if not ob:
            continue
        ob.scale.x *= spread
        ob.scale.y *= spread
        ob.scale.z *= height
        if index in (4,6,9,12,16,18,20,24):
            r,g,b,a = ob.color
            ob.color = (.62*r,1.33*g,.83*b,min(.99,a+.05))

    # At grazing incidence the transmitted colour of the stalks does
    # most of the work. Retain some green alongside finished straw.
    for name, colour in (
            ('Low olive', (.64,1.31,.88)), ('Olive', (.73,1.19,.91)),
            ('Dried culms', (1.17,1.05,.85)), ('Dry runners', (1.08,.98,.88)),
            ('Pale tops', (1.11,1.13,1.26)), ('Graminaceous', (.83,1.15,.79))):
        m = bpy.data.materials.get('PLAIN_'+name)
        if m:
            for n in m.node_tree.nodes:
                if n.type in ('BSDF_PRINCIPLED','BSDF_TRANSLUCENT'):
                    s = n.inputs[0]
                    if not s.is_linked:
                        s.default_value = (*[c*v for c,v in zip(s.default_value,colour)],1.)


def _chaff():
    """The heavy part of the sweep catches in two expansion cuts.
    A few light split casings slip with the wind over the intervening slab.
    """
    from math import sin, cos, pi
    from random import Random
    bag = bpy.data.collections.get('LIFE')
    dry = bpy.data.materials.get('LIFE_Feldspar')
    brown = bpy.data.materials.get('LIFE_Weathered crust')
    if not (bag and dry and brown):
        return
    r = Random(7716)
    for index,(x,y,count,loose) in enumerate((
            (5.675,-96.36,19,False), (8.49,-94.39,8,True),
            (11.273,-95.57,29,False), (11.271,-94.18,11,False))):
        pts,faces,tone = [],[],[]
        for j in range(count):
            # The broad end twists away and leaves the rachis in contact.
            long = r.uniform(.013,.094) if j < 5 else r.uniform(.008,.043)
            width = long*r.uniform(.045,.19)
            a = r.uniform(-2.,1.4)
            u = r.gauss(0.,.089 if loose else .032)
            v = r.gauss(0.,.17 if loose else .263)
            bend = r.uniform(.12,.47)
            k = r.choice((0,1,1))
            for step in range(7):
                t = step/6.
                w = width*(.09 + sin(pi*t)**.8)
                for side in (-1,0,1):
                    offset = w * (side + .52*t)
                    p = u + long*t*cos(a) - offset*sin(a)
                    q = v + long*t*sin(a) + offset*cos(a)
                    z = .0003 + t*t*long*bend + abs(side)*w*(1.+.55*side*cos(6*t))
                    pts.append((p,q,z))
                    h = len(pts)-1
                    if step and side > -1:
                        faces.append((h-4,h-1,h,h-3))
                        tone.append(k)
        name = 'LIFE_Dry casings %d' % index
        me = bpy.data.meshes.new(name)
        me.from_pydata(pts, [], faces)
        me.materials.append(dry)
        me.materials.append(brown)
        me.polygons.foreach_set('material_index',tone)
        me.update()
        obj = bpy.data.objects.new(name,me)
        bag.objects.link(obj)
        obj.location = base.at(x,y)
        obj.rotation_euler = base.ROT
        if loose:
            # Separate the slips, letting some catch ahead of others.
            obj.shape_key_add(name='Held')
            for j in range(count):
                key = obj.shape_key_add(name='Loose %d' % j,from_mix=False)
                run = r.uniform(.16,.94)
                t0 = r.uniform(6.,29.)
                for h in range(21*j,21*j+21):
                    key.data[h].co += Vector((run,.0875*run,0.))
                for dt,amount in ((0.,0.), (15.,.73), (21.,.78), (34.,1.)):
                    key.value = amount
                    key.keyframe_insert('value',frame=t0+dt)


def _air():
    # The high threads come apart first. Allow only the ground-hugging
    # tail to run on through the locked bar, still drifting with the wind.
    dust = bpy.data.objects.get('LIFE_Apron sweep')
    if dust:
        ad = dust.animation_data.action
        hide = ad.fcurves.find('hide_render')
        if hide:
            ad.fcurves.remove(hide)
        dust.hide_render = False
        for frame,uv in ((82,(12.00,-94.66)),(91,(12.27,-94.63)),(113,(12.80,-94.59)),
                         (156,(13.81,-94.5))):
            dust.location = base.at(*uv, .00024)
            dust.keyframe_insert('location',frame=frame)
        nt = dust.data.materials[0].node_tree
        nt.nodes['LIFE_Density'].outputs[0].default_value = .216
        for name, points in (
            ('Time through gust', ((89,1.08),(156,1.48))),
            ('Suspension', ((66,.49),(74,.32),(81,.20),(113,.104),(156,.039))),
            ('Boundary layer', ((70,.88),(77,.79),(82,.67),(108,.41),(156,.19)))):
            output = nt.nodes['LIFE_'+name].outputs[0]
            for frame,val in points:
                output.default_value = val
                output.keyframe_insert('default_value',frame=frame)

    for suffix,offset in (('I',1.8), ('II',.61)):
        bird = bpy.data.objects.get('MOTION_Towards the river ' + suffix)
        if bird:
            bird.delta_location = base.at(offset, 0.)


def _departure():
    # Stagger the two tracks in depth, retaining the contact timing and
    # the nearer man's hand going to his hip. Translate all baked pieces.
    backs = bpy.data.collections.get('BACKS')
    if backs:
        for ob in backs.all_objects:
            ob.delta_location = base.at(0., -13.8 if 'Cotton' in ob.name else -5.8)
        source = bpy.data.objects.get('LOOK_Linen')
        if source:
            source.location += Vector(base.at(0., -10.))
    for name in ('Warm_poplin','Folded_poplin','Faded_return'):
        m = bpy.data.materials.get('BACKS_'+name)
        if m:
            for n in m.node_tree.nodes:
                if n.type == 'MIX_RGB':
                    for s in (n.inputs[1], n.inputs[2]):
                        r,g,b,a = s.default_value
                        s.default_value = (.97*r,.838*g,.78*b,a)


def _balance(scene):
    scene.view_settings.exposure -= .085
    _trim('Return', -.54)
    _trim('Linen', 1.44)
    _trim('Opening', 1.15)
    _trim('Paving', -.74)
    _light_colour(scene)
    jet = bpy.data.collections.get('JET')
    if jet:
        _gap(scene, 'High sky', jet, 22, -6, 39.15, 54, 13,
             2212, (.463, .724, 1), diffuse=True)
        _gap(scene, 'Eastern sky', jet, 3, -33, 37, 49, 5,
             1720, (.716, .834, 1))
        _last_light(scene, jet)


def apply():
    scene = bpy.context.scene
    _frame(scene)
    _balance(scene)
    _paintwork()
    _thorns()
    _pours()
    _departure()
    _air()
    _chaff()
    filmlook.quality(scene, 'wide', threshold=.04)
    scene.frame_set(scene.frame_current)
