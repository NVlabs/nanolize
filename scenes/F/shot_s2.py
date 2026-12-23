"""F / S2 · One man in Columbia. The width of the parting."""
import bpy
from mathutils import Vector
import base
import filmlook

LENS = 35.
GROUND = 1.02
GAS = 6.


def _coast(t):
    # Integral of a smooth velocity change across the final two checks.
    # The mount still travels at 16% of its incoming rate after the trim.
    a, b = .425, .756
    v = min(1., max(0., (t-a)/(b-a)))
    loss = (b-a)*v**3*(1.-.5*v) + max(0., t-b)
    return (t-.84*loss)/(.16+.84*(a+b)*.5)


def _take(frame):
    t = (frame - 1.) / 69.
    # Slide towards the plane of the two collars as the jets check Eagle.
    u = _coast(t)
    eye = Vector((-21.22 + 3.42*u, 26.73 - 2.28*u, 5.41 - .14*u))
    aim = Vector((-1., 0., 0.))
    # Carry the arc across the upper gear. Hold the gap against black.
    x = .569 - .012*u
    y = .688 - .040*u
    bank = -2.6 + 6.*t
    ray = Vector((36.*(x-.5), 20.25*(.5-y), -LENS)).normalized()
    rot = base.orientation(eye, aim, -base.Z, bank) @ ray.rotation_difference(-base.Z)
    return eye, rot


def _camera(cam):
    data = cam.data
    cam.animation_data_clear()
    cam.constraints.clear()
    data.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.shift_x = data.shift_y = 0.
    data.clip_end = 1.e9
    data.lens = LENS
    prior = None
    for frame in range(-8, 80):
        eye, rot = _take(frame)
        prior = base._key(cam, eye, rot, frame, prior)
    base._linear(cam)
    data.dof.focus_object = None
    # Set the plane midway in dioptres between near needle and far bell.
    data.dof.focus_distance = 28.
    filmlook.dof(cam, 'wide', fstop=4.)


def _handles():
    # The vehicle keys run well past the tail, but start just before frame
    # zero. Continue their incoming rates into the editor's head handle.
    for name in (base.LM, base.CSM, base.MOON):
        ob = bpy.data.objects.get(name)
        anim = ob and ob.animation_data
        if anim and anim.action:
            for curve in anim.action.fcurves:
                if curve.data_path in {'location', 'rotation_quaternion'}:
                    curve.extrapolation = 'LINEAR'


def _jet_return(scene, tree):
    # The visible, transparent gas has light sampling disabled. Approximate
    # its local spill from within each of the four exhaust streams.
    # Take the times & pressure directly from LIFE, including subframes.
    if any(o.name.startswith(('LIFE_LAMP_', 'S2_Valve')) and o.type == 'LIGHT'
           for o in scene.objects):
        return
    value = next((n for n in tree.nodes if n.label == 'Pressure envelope'), None)
    if not (value and tree.animation_data and tree.animation_data.action):
        return
    path = value.outputs[0].path_from_id('default_value')
    curve = tree.animation_data.action.fcurves.find(path)
    if not curve or not curve.keyframe_points:
        return
    for i, (x, y, z) in enumerate(base.QUADS):
        lamp = bpy.data.lights.new('S2_Valve %d' % (i+1), 'POINT')
        ob = bpy.data.objects.new(lamp.name, lamp)
        base.collection('S2_Light').objects.link(ob)
        ob.parent = base.obj(base.LM)
        ob.location = x, y, z - base.JET_EXIT - .079
        lamp.shadow_soft_size = .086
        lamp.cycles.max_bounces = 1
        lamp.color = (.65, .81, 1.)
        lamp.use_custom_distance = True
        lamp.cutoff_distance = 1.10
        for key in curve.keyframe_points:
            lamp.energy = 6.8 * key.co.y
            lamp.keyframe_insert('energy', frame=key.co.x)
        base._linear(lamp)


def _light(scene):
    # Print down the ground without reducing its contribution in the metal.
    # Give the darkest seams and the dish rims a small lift.
    if scene.get('S2_balanced'):
        return
    tree = scene.node_tree
    if tree and tree.nodes.get('LOOK_Print'):
        scene.view_settings.exposure = 1.85
        for node, gain in [('LOOK_Highlands', GROUND), ('LOOK_Rim shadow', 1.4)]:
            n = tree.nodes.get(node)
            if n:
                rgb = n.inputs[2]
                rgb.default_value = (*(c*gain for c in rgb.default_value[:3]), 1.)
        # Extend tonal separation on the ground negative. Sample the
        # grade's existing uncontaminated highland luminance at the limb.
        far = tree.nodes.get('LOOK_Highlands')
        level = tree.nodes.get('LOOK_Ground')
        if far and level:
            source = far.outputs[0]
            weight = filmlook._math(tree, 'S2_Soil contrast', 'MULTIPLY_ADD',
                                   level.outputs[0], 8., .36, x=1740, y=-955)
            tone = filmlook._mix(tree, 'S2_Raking slopes', 'MULTIPLY',
                                 source, weight, x=1920, y=-525)
            tree.links.new(tone, tree.nodes['LOOK_Print'].inputs[2])
    gas = bpy.data.materials.get('LIFE_EMIT_Expansion')
    if gas and gas.use_nodes:
        for n in gas.node_tree.nodes:
            if n.type == 'EMISSION':
                s = n.inputs['Color']
                if not s.is_linked:
                    s.default_value = (*(v*GAS for v in s.default_value[:3]), 1.)
                elif s.links[0].from_node.name.startswith('LOOK_Trim'):
                    s.links[0].from_node.inputs['Scale'].default_value *= GAS
        _jet_return(scene, gas.node_tree)
    scene['S2_balanced'] = True


def _surfaces():
    # At this distance fine foil wrinkles and taped ridges subtend less
    # than a pixel. Broaden their reflections, retaining the original map.
    from surface import _Finish
    scene = bpy.context.scene
    if scene.get('S2_finish'):
        return
    # Only solid fittings and formed returns. The thin tank facets are
    # independent sheets, already hemmed and fixed at the corners.
    for ob in bpy.context.scene.objects:
        if ob.type == 'MESH' and not ob.modifiers and ob.name.startswith((
                'SHELL_Pressure core', 'SHELL_Equipment bay', 'ROOF_S-band mast',
                'SHELL_F.Tank stay bearings', 'SHELL_F.Tank thermal hood',
                'FACE_Cabin wall', 'FACE_Cheek', 'FACE_F.Forward case turn-in')):
            bevel = ob.modifiers.new('S2 formed edge', 'BEVEL')
            bevel.width = .002
            bevel.segments = 2
            bevel.limit_method = 'ANGLE'
            bevel.angle_limit = .66
            bevel.use_clamp_overlap = True
            bevel.harden_normals = True
    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.users:
            continue
        nodes = mat.node_tree.nodes
        bs = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if not bs:
            continue
        name = mat.name
        f = _Finish(mat, bs, name.partition('_')[0], 'S2 distant finish')
        if name in ('CONE_Aluminized tape', 'CONE_Tape lap'):
            # Follow the actual applied strips and their hand-pressed ends.
            burnish = next((n for n in nodes if n.type == 'ATTRIBUTE'
                            and n.attribute_name == 'CONE_burnish'), None)
            if burnish:
                dr = f.vary(-3, burnish.outputs['Fac'], -.03, .03, -.019, .023)
                f.set('Roughness', f.num('ADD', -1, f.read('Roughness'), dr, clip=True))
                f.tint(amount=f.vary(-3, burnish.outputs['Fac'], -.03, .03, 1.05, .832))
        elif name.startswith(('LEGS_', 'WRAP_', 'KEEL_', 'FEET_')):
            if bs.inputs['Metallic'].default_value > .64 and any(
                n.type == 'TEX_IMAGE' and n.image and 'foil' in n.image.name.lower()
                for n in nodes):
                f.factor('Roughness', .78, .092)
                f.factor('Coat Roughness', .8, .094)
        elif name.startswith('SHELL_') and any(tag in name for tag in (
                'Passivated thin sheet', 'Warm anodizing', 'Shield 5056',
                'Soft roll 2024', 'Satin lower sheet', 'Upper leaf', 'Dull 2024 return')):
            # Give the bowed sheets some variation through the hard sun.
            grain = f.noise(-5, f.coord(-6), 4.3, 2., 'S2 panel spring')
            f.tint(amount=f.vary(-3, grain, .27, .72, .64, 1.02))
            f.bump(grain, .007)
        elif name in ('SEAL_F.Turned nickel', 'SEAL_F.Spanner shoulder'):
            f.factor('Metallic', .79)
            f.factor('Roughness', 1.20)
        elif name == 'SEAL_F.Rolled 2024':
            f.tint(amount=.69)
    scene['S2_finish'] = True


def apply():
    sc = bpy.context.scene
    _camera(sc.camera)
    _handles()
    _surfaces()
    _light(sc)
    filmlook.motion_blur(sc, shutter=.5)
    samples = sc.cycles.samples
    filmlook.quality(sc, 'wide', threshold=.040)
    # Use the wide-shot path lengths. The primary lunar reflection and
    # two diffuse returns survive, including light in the nozzle mouths.
    sc.cycles.max_bounces = 5
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 3
    sc.cycles.adaptive_min_samples = 12
    sc.cycles.filter_width = 1.67
    sc.cycles.sample_clamp_direct = 30.
    sc.cycles.sample_clamp_indirect = 4.
    sc.cycles.samples = samples
    sc.frame_set(1)
