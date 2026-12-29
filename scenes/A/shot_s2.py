"""Two marks against the dawn. Local f71 is the downbeat of bar four.

The two cleaners are placed by shot_s2_people (captured motion): the hand-keyed
rise and finger release of the delivered shot are gone with the keyed pair.
"""
from math import atan2, cos, pi, radians, sin

import bpy
from mathutils import Vector

import base
import filmlook
import look
import shot_s2_people


def _camera(scene):
    # Move in under the same line we just followed in S1. Give the sky to
    # the figures. Let the ground and the lamps sink away from the needle.
    cam = scene.camera
    lens = cam.data
    cam.animation_data_clear()
    lens.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = 36.
    lens.lens = 34.5
    lens.shift_x = lens.shift_y = 0.
    lens.dof.focus_object = None
    lens.dof.focus_distance = 58.
    lens.dof.aperture_blades = 8
    filmlook.dof(cam, 'wide', fstop=4.)

    # Dolly glides on through the cut at each end. Take some speed out
    # after the weight shift, just as the second back begins to settle.
    start = Vector((-40.70, 24.50, 1.68))
    end = Vector((-38.40, 22.60, 1.17))
    for f in range(-4, 132, 5):
        t = (f - 1) / 125
        u = t + .44 * (t - t**3) / 2
        cam.location = start.lerp(end, u)
        # Come below the sight line to the hangar by the change of knee.
        # The last part is almost horizontal, with air under the intake.
        cam.location.z -= .24 * u * (1. - u)
        x, y, z = base.local(cam.location)
        pan = (atan2(-1.01 - x, -y) + atan2(46.5 - x, -12.76 - y)) * .5
        pan -= radians(.18 - .16 * u)
        distance = (34.9 - x) * sin(pan) - y * cos(pan)
        tilt = atan2(6.93 - z, distance) - radians(1.35 - .51 * u)
        cam.rotation_euler = (pi / 2 + tilt, 0., base.YAW - pan)
        cam.keyframe_insert(data_path='location', frame=f)
        cam.keyframe_insert(data_path='rotation_euler', frame=f)
    for fc in cam.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = 'LINEAR'
        if fc.data_path == 'rotation_euler' and fc.array_index in (0, 2):
            # Residual drift in a heavy head. About one pixel on the negative.
            m = fc.modifiers.new('NOISE')
            m.scale = 34. if fc.array_index == 0 else 47.
            m.strength = .00051
            m.phase = 62. + 79. * fc.array_index
            m.depth = 1


def _source(label, pos, target, color, watts, recipients, size=None, spread=130.):
    name = 'S2_' + label
    lamp = bpy.data.lights.new(name, 'AREA' if size else 'SPOT')
    if size:
        lamp.shape = 'RECTANGLE'
        lamp.size, lamp.size_y = size
        lamp.spread = radians(spread)
    else:
        lamp.shadow_soft_size = .46
        lamp.spot_blend = 1.
        lamp.spot_size = radians(spread)
        lamp.specular_factor = .24
    lamp.energy = watts
    lamp.color = color
    lamp.volume_factor = 0.
    lamp.cycles.max_bounces = 1
    obj = bpy.data.objects.new(name, lamp)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = base.W(pos)
    obj.rotation_euler = (base.W(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()
    look._receivers(obj, *recipients)
    return obj


def _edge(obj, roll, falloff=None):
    look._soft(obj, roll=roll, broken=True)
    if falloff is None:
        return
    # Feather the ends of the reflected sky. Let the warm strip gather
    # strength under the two backs, then die away before the fin fillet.
    g = look._Graph(obj.data.node_tree)
    x = g.dot(g.node('NewGeometry').outputs['Position'], base.W(1., 0., 0.))
    a, b, c, d, level = falloff
    mask = g.m('MULTIPLY', g.fade(x, a, b, level, 1.15), g.fade(x, c, d, 1., level))
    power = next(n for n in g.tree.nodes if n.type == 'EMISSION').inputs['Strength']
    g.tree.links.new(g.m('MULTIPLY', power.links[0].from_socket, mask), power)
    g.layout()


def _lighting(scene):
    scene.view_settings.exposure = .31
    for name, scale in (
        ('LOOK_East break', 1.94), ('LOOK_Terminal', .96),
        ('LOOK_Terminal clerestory', .447), ('RAMP_LAMP_Crown', .46),
        ('LOOK_Cheek return', 1.98), ('LOOK_Blue concrete', 2.03),
        ('LOOK_Paving bounce', .47), ('LOOK_Dust return', 1.48),
        ('LOOK_Breaking blue', 1.67), ('LOOK_Reflected sky', .71),
        ('LOOK_Southern sky', 1.34), ('LOOK_Filament spill', 1.33),
        ('FIELD_LAMP_Pool1', .59), ('FIELD_LAMP_Pool2', .55),
        ('LIFE_LAMP_Road', 3.13),
    ):
        obj = bpy.data.objects.get(name)
        if obj and obj.type == 'LIGHT':
            obj.data.energy *= scale

    cloth = ('CREW_', 'TOUCH_')
    hull = ('JET_A.Monocoque', 'BACK_', 'JET_A.Cheatline', 'JET_A.Windows', 'JET_A.Exit')
    nose = ('NOSE_', 'JET_A.Visor', 'JET_A.Windscreen', 'JET_A.Entry', 'FLAGS_')
    # Keep the last bit of light through the upper shutter on the backs.
    _source('Upper shutter', base.MAST, (36.6, 0., 8.63), base.WORK_RGB, 116000.,
            hull + cloth, spread=18.)
    _source('Warm return', (39.8, 1.64, 9.03), (35.9, 0., 6.8), base.WORK_RGB,
            585., cloth, size=(1.5, .76))
    _edge(_source('First light', (17., 13., 13.), (10., 0., 6.59), (.40, .70, 1.),
                  1670., hull + nose, size=(38., 4.6), spread=96.), .16,
          (6., 10., 14., 30., .3))
    _edge(_source('Last light', (43., 11., 12.), (34., 0., 6.59), (1., .595, .32),
                  2460., hull + cloth, size=(24., 3.65), spread=81.), .13,
          (35., 45., 48., 51., .052))

    # Low terminal reflection on the hub faces and the moving rubber.
    # Spare the flat gear doors, so they stay in the wing's shadow.
    _source('Low terminal', (36., -36., 3.), (20., -1., 1.), (.66, .805, 1.), 982.,
            ('RAMP_Tread','RAMP_Guard','CART_Loose_end', 'CART_Umbilical', 'CART_Cable_gland', 'CART_Buffer',
             'JET_A.Tyre.M', 'JET_A.Truck.', 'JET_A.Main.', 'JET_A.Brake',
             'JET_A.Trunnion'), size=(11., 2.33))
    _edge(_source('Wing sky', (53., -4.1, 13.7), (41., -7., 3.9), (.48, .72, 1.), 614.,
                  ('JET_A.Port.Ogive', 'JET_A.Port.Tip', 'JET_A.Port.Elevon',
                   'JET_A.Port.Trim', 'JET_A.Port.Nav', 'JET_A.Port.Skin'),
                  size=(19., 2.31)), .28)


def _salt(fine):
    # A scattering knot stands for many smaller grains below the resolving
    # power of the lens. Thin at both edges, lit from either side.
    mat = bpy.data.materials.new('S2_Lofted dust' if fine else 'S2_Windblown sand')
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    new = tree.nodes.new
    link = tree.links.new
    g = new('ShaderNodeNewGeometry')
    chord = new('ShaderNodeVectorMath')
    chord.operation = 'DOT_PRODUCT'
    link(g.outputs['Incoming'], chord.inputs[0])
    link(g.outputs['Normal'], chord.inputs[1])
    fac = new('ShaderNodeMath')
    fac.operation = 'MULTIPLY'
    fac.inputs[1].default_value = .041 if fine else .35
    link(chord.outputs['Value'], fac.inputs[0])
    trans = new('ShaderNodeBsdfTransparent')
    scattering = new('ShaderNodeAddShader')
    for i, kind in enumerate(('Diffuse', 'Translucent')):
        node = new('ShaderNodeBsdf' + kind)
        node.inputs[0].default_value = (.42, .35, .26, 1.)
        link(node.outputs[0], scattering.inputs[i])
    mix = new('ShaderNodeMixShader')
    link(fac.outputs[0], mix.inputs[0])
    link(trans.outputs[0], mix.inputs[1])
    link(scattering.outputs[0], mix.inputs[2])
    out = new('ShaderNodeOutputMaterial')
    link(mix.outputs[0], out.inputs[0])
    x = -760
    for col in ((g,), (chord,), (fac, trans), (scattering,), (mix,), (out,)):
        for j, node in enumerate(col):
            node.location = (x, 340 - 250 * j)
        x += 240
    for j, kind in enumerate(('BSDF_DIFFUSE', 'BSDF_TRANSLUCENT')):
        next(n for n in tree.nodes if n.type == kind).location = (-280, -150 - 230 * j)
    return mat


def _drift(scene, fine):
    """Sand caught in the joints. Coarse grains skip along the ground and the
    finer fraction goes ahead in short pulses. Absolute mesh keys hold the
    trajectories independently of render order, including across the shutter.
    """
    import numpy as np
    material = _salt(fine)
    rng = np.random.default_rng(19730632 if fine else 19730630)
    # Three gusts. Fines on the near side spread out ahead of the
    # heavier bouncing grains. Keep their opacity low across the light.
    runs = [
        (15, 3.2, -32.16, 1460, .219, .0103),
        (47, 1.2, -27.16, 1930, .32, .0119),
        (93, -2.9, -36.88, 1510, .195, .0096),
    ]
    if fine:
        runs = [
            (15, 2.45, -33.70, 1450, .48, .064),
            (47, -.55, -30.34, 1640, .69, .080),
            (93, -3.35, -37.32, 1490, .40, .050),
        ]
    for i, (arrival, s, t, n, h, r) in enumerate(runs):
        knots = rng.choice(5, size=n, p=[.09, .17, .35, .30, .09])
        u = rng.normal(np.take((-2.6, -1.2, -.8, .35, 1.8), knots),
                       np.take((.65, .31, .68, .45, 1.06), knots))
        if fine:
            u *= 3.26
        v = rng.normal(np.take((.03, .29, -.4, 0., -.52), knots), 2.12 if fine else .36) + .071 * u
        if i == 2:
            v += .17 * u + .52 * np.sin(2.5 * u)
        p = rng.random(n) * (2 * pi)
        lift = rng.random(n) ** 1.75
        speed = base.WIND_SPEED * ((.37 if fine else .28) + .255 * lift + rng.normal(.015, .056, n))
        radius = r * (.245 + rng.random(n) ** 1.84)
        length = radius * (rng.uniform(2.35, 6.7, n) if fine else rng.uniform(1.3, 3.9, n))
        # Saltation and shallow undulations rolling along each filament.
        unit = np.array([(1.,0.,0.), (0.,1.,0.), (0.,0.,1.),
                         (0.,-1.,0.), (0.,0.,-1.), (-1.,0.,0.)])
        sizes = unit[None, :, :] * np.stack((length, radius, radius), 1)[:, None, :]

        def at(frame):
            a = (frame - arrival) / 24.
            wave = 1.8 * u + 2.9 * v + 4.5 * a + .23 * np.sin(p + 7.6 * a)
            adv = a * speed + .11 * np.sin(.7 * wave) + .039 * np.sin(8.26 * a + p)
            fwd = s + u + adv * base.WIND[0]
            side = t + v + adv * base.WIND[1] + .19 * np.sin(.8 * wave)
            bounce = np.abs(np.sin((10.5 - 4.8 * lift) * a + p))
            height = (.43 if fine else .35) + .34 * np.cos(wave) + .32 * bounce
            z = radius + .019 * bounce + h * lift * height
            strength = np.clip((1.73 - abs(a) + .14 * np.sin(p)) / .86, 0., 1.)
            strength = strength**2 * (3. - 2. * strength)
            pos = np.stack((fwd, side, z), 1)
            return (pos[:, None, :] + sizes * strength[:, None, None]).reshape(-1, 3)

        name = ('S2_Sifting dust %d' if fine else 'S2_Skipping sand %d') % (i + 1)
        mesh = bpy.data.meshes.new(name)
        tri = np.array([(0, 1+j, 1+(j+1)%4) for j in range(4)] +
                       [(5, 1+(j+1)%4, 1+j) for j in range(4)])
        indices = tri + 6 * np.arange(n)[:, None, None]
        first, last = max(-3, arrival-48), min(130, arrival+48)
        frames = range(first, last+3, 3)
        mesh.from_pydata(at(first).tolist(), [], indices.reshape(-1,3).tolist())
        mesh.polygons.foreach_set('use_smooth', np.ones(8*n, dtype=bool))
        mesh.materials.append(material)
        ob = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(ob)
        ob.rotation_euler = base.ROT
        for ray in ('glossy', 'diffuse', 'shadow', 'volume_scatter', 'transmission'):
            setattr(ob, 'visible_' + ray, False)
        lamp = bpy.data.objects.get('LOOK_Dust return')
        if lamp and lamp.light_linking.receiver_collection:
            lamp.light_linking.receiver_collection.objects.link(ob)
        for f in frames:
            k = ob.shape_key_add(name='Wind %d' % f, from_mix=False)
            k.interpolation = 'KEY_LINEAR'
            k.data.foreach_set('co', at(f).astype('f').ravel())
        keys = mesh.shape_keys
        keys.use_relative = False
        for j in (0, -1):
            keys.eval_time = keys.key_blocks[j].frame
            keys.keyframe_insert(data_path='eval_time', frame=frames[j])
        for curve in keys.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'


def _practicals():
    # Keep the beacon clear as the truck goes behind the cart at the cut.
    # Move its run by one 5 m bay so the suspension still meets the joints.
    run = bpy.data.objects.get('LIFE_Run')
    if run:
        run.delta_location.x = -5.
        # The bottom of the turning reflector spills onto the service
        # lane in a fan. Its moving footprint is visible between the pools.
        rotor = bpy.data.objects['LIFE_Rotator']
        rotor.delta_rotation_euler.z = .64
        beam = _source('Beacon spill',(0.,0.,0.),(1.,0.,0.),(1.,.305,.047),165.,
                       ('APRON_',),spread=53.)
        beam.parent = rotor
        beam.location = (.115,0.,.105)
        beam.rotation_euler = Vector((1.,0.,-.29)).to_track_quat('-Z','Y').to_euler()
        beam.scale.x = 1.43
        beam.data.shadow_soft_size = .061
        beam.data.cycles.max_bounces = 0
        tree = bpy.data.materials['LIFE_EMIT_Honey'].node_tree
        for n in tree.nodes:
            if n.type == 'MATH' and n.operation == 'MULTIPLY_ADD':
                n.inputs[1].default_value = 22.
                n.inputs[2].default_value = 1.45
    for m in bpy.data.materials:
        if m.name.startswith('FIELD_EMIT_Sodium'):
            scale = .39
        elif m.name.startswith('FIELD_EMIT_Cobalt'):
            scale = 2.75
        elif m.name.startswith('FIELD_EMIT_LensShoulder'):
            scale = 2.1
        elif m.name.startswith('FIELD_EMIT_Slit'):
            scale = 1.47
        else:
            continue
        m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value *= scale


def _surfaces():
    slab = bpy.data.materials.get('APRON_Pink aggregate')
    if slab:
        # Reveal what survives of the white guide beneath the two swept
        # tracks. Keep the actual printed islands and the original gaps.
        for n in slab.node_tree.nodes:
            if n.type != 'MATH' or n.operation != 'MULTIPLY_ADD':
                continue
            if abs(n.inputs[1].default_value-1.83)<.0001 and abs(n.inputs[2].default_value+.061)<.0001:
                n.inputs[1].default_value = 2.94
                n.inputs[2].default_value = -.029
            elif abs(n.inputs[1].default_value-.74)<.0001 and abs(n.inputs[2].default_value-.26)<.0001:
                n.inputs[1].default_value = .53
                n.inputs[2].default_value = .47
    # The faded green cotton loses saturation in the yellow work lamp.
    # Hold a little of the cool side as the shoulder lifts out of shadow.
    mat = bpy.data.materials.get('CREW_Celery')
    if mat:
        import craft
        tree = mat.node_tree
        base_color = craft.principled(mat).inputs['Base Color']
        g = look._Graph(tree)
        color = g.mix('MULTIPLY',1.,base_color.links[0].from_socket,(.79,1.16,1.07,1.))
        tree.links.new(color, base_color)
    # Use the existing baked atlas. Preserve the neutral midpoint, drawing
    # out the panel changes and the traces of washing below the sills.
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        tree = m.node_tree
        if not any(n.type == 'TEX_IMAGE' and n.image and
                   n.image.name.startswith('Finish · Pressure skin') for n in tree.nodes):
            continue
        for n in tree.nodes:
            if n.type != 'MATH' or n.operation != 'MULTIPLY_ADD':
                continue
            if abs(n.inputs[1].default_value-.664)<.0001:
                n.inputs[1].default_value = 1.34
                n.inputs[2].default_value = .33
            elif abs(n.inputs[1].default_value-.176)<.0001:
                n.inputs[1].default_value = .252
                n.inputs[2].links[0].from_node.inputs[2].default_value = -.126


def _case(scene):
    """Instrument trunk at the near edge of the stand. A spare safety
    streamer clipped to the catch, a used wipe tucked under the strap."""
    import craft
    if not all(bpy.data.objects.get(n) for n in ('CREW_Spare', 'FLAGS_Twist',
                                               'CART_Apron', 'RAMP_Apron')):
        return
    case = bpy.data.objects.new('S2_Transit trunk', None)
    scene.collection.objects.link(case)
    case.location = base.W(-7.036,-39.11,0.)
    case.rotation_euler.z = base.YAW - .27
    def box(name, loc, size, mat, bevel=.003):
        name = 'S2_' + name
        mesh = bpy.data.meshes.new(name)
        vs = [(x*size[0]/2, y*size[1]/2, z*size[2]/2) for z in (-1,1)
              for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
        mesh.from_pydata(vs,[],[(3,2,1,0),(4,5,6,7)]+
                         [(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)])
        mesh.materials.append(bpy.data.materials[mat])
        obj = bpy.data.objects.new(name,mesh)
        scene.collection.objects.link(obj)
        obj.parent = case
        obj.location = loc
        craft.bevel(obj,bevel,3)
        return obj
    zc,black,steel = 'RAMP_FieldCase','CART_Vinyl','RAMP_WornGalvanising'
    box('Plywood shell',(0,0,.249),(.962,.59,.492),zc,.015)
    box('Gasket',(0,0,.498),(.963,.593,.011),black)
    box('Cover',(0,0,.552),(.963,.59,.099),zc,.011)
    for z in (.484,.514,.591):
        box('Bound edge',(0,0,z),(.974,.601,.016),steel)
    for x in (-.464,.464):
        for y in (-.278,.278):
            box('Corner',(x,y,.583),(.062,.062,.051),steel,.011)
            box('Post',(x,y,.25),(.046,.045,.492),steel,.007)
    for x in (-.299,.299):
        box('Recess',(x,-.302,.471),(.102,.016,.132),black,.009)
        box('Toggle',(x,-.318,.459),(.056,.021,.094),steel,.006)
        box('Keeper',(x,-.314,.514),(.076,.021,.023),steel,.004)
    for x in (-.19,.19):
        box('Strap eye',(x,-.31,.56),(.072,.052,.066),steel,.007)
    box('Leather grip',(0,-.336,.56),(.376,.038,.035),black,.012)
    # Recessed lid screws and nicks in the edge where the lid has
    # missed the strike. A rubbed buff transfer at the latch.
    from random import Random
    rng = Random(1007)
    for x in (-.429,-.247,-.097,.11,.255,.419):
        for z in (.513,.59):
            box('Stud',(x,-.302,z),(.008,.007,.008),black)
    for i in range(22):
        x = rng.choice([.289,.368,.106]) + rng.uniform(-.066,.066)
        z = rng.choice([.591,.521,.469])+rng.uniform(-.009,.009)
        ob = box('Gouge',(x,-.301,z),(rng.uniform(.004,.036),.002,rng.uniform(.002,.006)),
                 rng.choice(['RAMP_LeakedGrease','RAMP_StrippedEdge','RAMP_ColdZinc']),.0005)
        ob.rotation_euler.y = rng.uniform(-.54,.72)
    # Raised skids, rubbed alloy binding, slotted hasps and a strap that
    # lies slack over the lid. Keep the back edge clear against the bay.
    for y in (-.234,.202):
        box('Lid batten',(0,y,.608),(.884,.046,.021),zc,.006)
        for x in (-.394,.394):
            box('End cap',(x,y,.609),(.063,.052,.023),steel,.006)
    for x in (-.297,.297):
        box('Catch lip',(x,-.331,.445),(.046,.008,.017),black,.003)
        box('Hinge',(x,-.33,.49),(.065,.015,.013),steel,.005)
        for dx in (-.022,.022):
            box('Catch pin',(x+dx,-.328,.513),(.009,.008,.01),black)
    for x in (-.174,.174):
        box('Anchor',(x,.012,.608),(.068,.069,.018),steel,.007)
        box('Fold',(x,.012,.622),(.035,.065,.023),black,.008)
    # A thick leather handle smoothed where the load falls.
    n = 36
    verts,quads = [],[]
    for i in range(n):
        u = -1. + 2.*i/(n-1)
        x = .17*u
        h = .626+.046*(1.-u*u)+.014*cos(4.*u+.65)
        for j in range(12):
            a = 2.*pi*j/12
            verts.append((x,.012+.026*cos(a),h+.011*sin(a)+.005*cos(a)*u))
            if i:
                k = 12*(i-1)
                l = (j+1)%12
                quads.append((k+j,k+l,k+l+12,k+j+12))
    grip = bpy.data.meshes.new('S2_Hide')
    grip.from_pydata(verts,[],quads)
    grip.materials.append(bpy.data.materials['CREW_Oxblood'])
    handle = bpy.data.objects.new(grip.name,grip)
    scene.collection.objects.link(handle)
    handle.parent = case
    for poly in grip.polygons:
        poly.use_smooth = True
    box('Clip',(.495,-.192,.57),(.052,.041,.062),steel,.008)
    # Use the same sewn web and weathered, turned tape as on the radome.
    # The shorter tether has room to stream below the aircraft sightline.
    web = bpy.data.objects['FLAGS_Radome Web']
    for original in (web, bpy.data.objects['FLAGS_Twist']):
        ob = original.copy()
        bpy.data.collections['FLAGS'].objects.link(ob)
        ob.parent = case
        ob.rotation_euler.y = -.32
        ob.rotation_euler.z = .318
        ob.location = Vector((.512,-.192,.57)) + ob.rotation_euler.to_matrix() @ (original.location-web.location)
        # The gust arrives here sooner. Keep the web and the tape sewn
        # together all through the turn, independently of the radome.
        ob.data = original.data.copy()
        keys = ob.data.shape_keys
        keys.animation_data.action = keys.animation_data.action.copy()
        for pt in keys.animation_data.action.fcurves[0].keyframe_points:
            pt.co.x -= 19.
    _wipe(case)
    # Reflected skylight from the terminal on the near clasp and wipe.
    lamp = _source('Terminal windows',(-13.,-45.,3.15),(-7.,-40.,.42),
                   (.92,.873,.78), 87., ('S2_',), size=(9.,2.7))
    for ob in case.children:
        if not ob.name.startswith('S2_'):
            lamp.light_linking.receiver_collection.objects.link(ob)


def _wipe(case):
    """Another of the cleaners' folded muslins, pinched under the grip.
    Reuse the cut cloth, double fold, tea stain, turned edge and seam.
    Change the hang and take the movement of the hand out of its keys."""
    import numpy as np
    import craft
    src = bpy.data.objects['CREW_Spare']
    def points(k):
        a = np.empty((len(k.data),3),'f')
        k.data.foreach_get('co',a.ravel())
        return a
    holds = [points(k)[:84].mean(axis=0) for k in src.data.shape_keys.key_blocks]
    fabric = {}
    for name in ('CREW_Spare','CREW_SpareHem','CREW_SpareLip'):
        ob = bpy.data.objects[name].copy()
        ob.data = ob.data.copy()
        bpy.data.collections['CREW'].objects.link(ob)
        ob.parent = case
        ob.location = (.052,-.321,.566)
        mat = ob.data.materials[0]
        if mat.name not in fabric:
            dye = mat.copy()
            dye.name = 'S2_Faded blue '+mat.name
            fabric[mat.name] = dye
            tree = dye.node_tree
            base_color = craft.principled(dye).inputs['Base Color']
            g = look._Graph(tree)
            washed = g.mix('MULTIPLY', 1., base_color.links[0].from_socket,
                           (.29,.39,.474,1.))
            tree.links.new(washed,base_color)
        ob.data.materials[0] = fabric[mat.name]
        # In the lee the high-frequency part survives, with the wind
        # pulling the loose fold across the face of the trunk.
        for j, k in enumerate(ob.data.shape_keys.key_blocks):
            x,y,z = (points(k)-holds[j]).T
            t = np.clip(x/.105,0.,1.)
            c = .51 + .085*sin(j*.105+.2)
            co = np.stack((.97*x*c*1.5+1.05*y+.19*z,
                           -.056*t-.050*x-.245*z-.026*t*np.sin(j*.20-8*x),
                           -1.08*x+1.09*z+.40*y),1)
            k.data.foreach_set('co',co.astype('f').ravel())
            if not j:
                ob.data.vertices.foreach_set('co',co.astype('f').ravel())
        ob.data.update()


def _high_cloud(scene):
    """Two broken veils in the east. Bake their column density once in
    angular coordinates so they hold still against the photographed sky."""
    import numpy as np
    from surface import flecks, image_data, satin
    world = scene.world
    if world.name != 'LOOK_Atlantic':
        return
    # Break up the very even, horizontal return in the lower salt.
    for n in world.node_tree.nodes:
        if n.type == 'TEX_NOISE':
            n.inputs['Distortion'].default_value = 1.17
        if n.type == 'HUE_SAT':
            n.inputs['Saturation'].default_value = 1.05
        if n.type == 'VECT_MATH' and n.operation == 'MULTIPLY' and abs(n.inputs[1].default_value[2]-183.) < .01:
            n.inputs[1].default_value = (22.,22.,151.)
    w,h = 2048, 800
    rng = np.random.default_rng(374)
    def field(dx,dy):
        return flecks(rng,w,h,dx*w/.82,dy*h/.40)
    x = np.linspace(-.64,.18,w,dtype='f')[None,:]
    height = np.linspace(.014,.414,h,dtype='f')[:,None]
    # A long slack wave, then shorter tears downwind of each wisp.
    wave = .0065*field(.071,.11)+.0023*field(.014,.04)+.00085*field(.004,.02)
    a = height + wave + .185*x
    thickness = np.exp(-((a-.168)/.033)**2)+.56*np.exp(-((a-.108)/.013)**2)
    streak = (.48*field(.12,.009)+.33*field(.054,.004)
              +.19*field(.024,.002)+.10*field(.005,.0009))
    # Shear and roll the strands without a hard horizontal boundary.
    row,col = np.indices((h,w),dtype=np.float32)
    offset = row + (.61*wave-.042*(x+.24)+.0019*field(.041,.09))*h/.40
    k = np.clip(offset.astype(int),0,h-2)
    w0 = np.clip(offset-k,0,1)
    col = col.astype(int)
    streak = streak[k,col]*(1.-w0)+streak[k+1,col]*w0
    cover = satin(.52+.25*field(.084,.032)+.17*field(.017,.008)+.13*field(.003,.003))
    drift = satin((.103-x)/.273)*satin((x+.64)/.13)*satin((height-.112)/.076)
    column = (.31+.68*cover)*thickness*(.36+streak)*drift
    cloud = image_data('High cloud', (column,column,column))
    g = look._Graph(world.node_tree)
    ray = next(n for n in g.tree.nodes if n.type == 'TEX_COORD').outputs['Generated']
    across = g.dot(ray,base.W(cos(.59),-sin(.59),0.))
    elev = g.dot(ray,(0.,0.,1.))
    uv = g.node('CombineXYZ',g.m('MULTIPLY_ADD',across,1./.82,.64/.82),
                  g.m('MULTIPLY_ADD',elev,2.5,-.035)).outputs[0]
    filaments = g.node('TexImage',uv,image=cloud,extension='CLIP').outputs[0]
    for bg in [n for n in g.tree.nodes if n.type == 'BACKGROUND']:
        old = bg.inputs[0].links[0].from_socket
        edge = g.mix('ADD',filaments,old,(.027,.019,.014,1.))
        g.tree.links.new(edge,bg.inputs[0])
    g.layout()


def apply():
    scene = bpy.context.scene
    _camera(scene)
    _lighting(scene)
    _practicals()
    _case(scene)
    _surfaces()
    _high_cloud(scene)
    # The two cleaners, from captured motion. They come after every lamp
    # of the set and of this shot, so that they are lit as the crown is.
    shot_s2_people.place(scene)
    # Near scatter is dust at the mast. The salt layer beyond the
    # service lane continues across the whole runway and horizon.
    air = bpy.data.objects.get('LOOK_Hardstand')
    if air:
        air.scale = (.165,.67,.756)
        air.location = base.W(43.,-5.,0.)
    _drift(scene, fine=False)
    _drift(scene, fine=True)
    cap = scene.cycles.samples
    filmlook.quality(scene, 'wide', threshold=.024)
    scene.cycles.samples = cap
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 3
    # Several thin strands can cross at the crest of a gust.
    scene.cycles.transparent_max_bounces = max(scene.cycles.transparent_max_bounces, 32)
    # With this combination of spot and linked fills, the light tree
    # can drop the mast contribution altogether on the forward fuselage.
    scene.cycles.use_light_tree = False
    filmlook.motion_blur(scene, shutter=.5)
    scene.frame_set(scene.frame_current)
