"""S4 | Outpaced. The light gets away from the wing."""
from math import sin, pi
import bpy
from mathutils import Vector
import base
import filmlook
import shot_s4_flame
import shot_s4_air


def _track(camera):
    """Straight flight. Pan a little late to pick up the widening gap."""
    data = camera.data
    camera.animation_data_clear()
    data.animation_data_clear()
    camera.rotation_mode = 'QUATERNION'
    data.lens = 830.
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.clip_start, data.clip_end = 1., 1200000.
    # Telescope stop is smaller than filmlook's usual wide-lens range.
    data.dof.use_dof = True
    data.dof.focus_object = None
    data.dof.focus_distance = 5600.
    data.dof.aperture_fstop = 14.
    data.dof.aperture_blades = 9

    # Keep the same 100 km ray as the contact insert. The translation of
    # Hsun is carried by H_Lens. No roll about it and no change to the jet.
    origin = base.O - base.SLANT * base.U
    hot = base.SOLAR_R * base.CONTACT_UNIT - Vector((0, 0, base.SKY_D))
    for f in (1, 112):
        t = (f-1.) / 111.
        camera.location = (origin - (30. + 13.8*t) * base.X_SKY
                           + (9.45 - .45*t) * base.Y_SKY)
        camera.keyframe_insert('location', frame=f)
    # Head inertia in pixels on the 4K gate. Match both cuts, pan straight
    # through them, take up the greatest part of the correction over bar 69.
    for f in range(0, 114):
        t = (f-1.) / 111.
        u = .437 - .066*t + (8.5*sin(2*pi*t) - 1.5*sin(5*pi*t))/3840.
        v = .624 - .017*t + (2.3*sin(3*pi*t) + .56*sin(7*pi*t))/2160.
        sight = Vector(((u-.5)*36., (.5-v)*20.25, -data.lens))
        camera.rotation_quaternion = base.Q @ sight.rotation_difference(hot)
        camera.keyframe_insert('rotation_quaternion', frame=f)
    ad = camera.animation_data
    for c in base._curves(ad.action, ad.action_slot):
        c.extrapolation = 'LINEAR'
        for k in c.keyframe_points:
            k.interpolation = 'LINEAR'
        c.update()


def _key(id_block, path, sequence):
    for f, value in sequence:
        setattr(id_block, path, value)
        id_block.keyframe_insert(data_path=path, frame=f)


def _ice(light):
    """Thin broken ice on the bright sides of the two reflected banks.
    A soft boundary keeps the area source out of the lacquer as a hard shape.
    """
    light.use_nodes = True
    tree = light.node_tree
    emit = next(n for n in tree.nodes if n.type == 'EMISSION')

    def node(kind, x, y, *args, op=None):
        n = tree.nodes.new('ShaderNode'+kind)
        n.location = x, y
        if op:
            n.operation = op
        for i, value in enumerate(args):
            if isinstance(value, bpy.types.NodeSocket):
                tree.links.new(value, n.inputs[i])
            else:
                n.inputs[i].default_value = value
        return n

    uv = node('TexCoord', -1260, 200).outputs['UV']
    r = node('VectorMath', -1040, 310, uv, (.5, .5, 0.), op='DISTANCE')
    feather = node('MapRange', -550, 340, r.outputs['Value'], .04, .495, 1., 0.)
    feather.interpolation_type = 'SMOOTHSTEP'
    stretch = node('VectorMath', -1040, -90, uv, (.9, 2.48, 1.), op='MULTIPLY')
    cloud = node('TexNoise', -830, -90, stretch.outputs[0])
    cloud.inputs['Scale'].default_value = 4.8
    cloud.inputs['Detail'].default_value = 3.
    cloud.inputs['Distortion'].default_value = .42
    patch = node('MapRange', -550, -90, cloud.outputs[0], .34, .67, .19, 2.)
    patch.interpolation_type = 'SMOOTHSTEP'
    gain = node('Math', -290, 170, feather.outputs[0], patch.outputs[0], op='MULTIPLY')
    tree.links.new(gain.outputs[0], emit.inputs['Color'])


def _reflections(scene):
    # Isolate the wing and its ducts. Keep the two moving returns on
    # Monocoque and both of its horizon strips free of this additional light.
    group = bpy.data.collections.new('S4_Wing')
    scene.collection.children.link(group)
    parts = (base.JET+'.Port.', base.JET+'.Starboard.', 'HULL_Port_', 'HULL_Starboard_')
    for obj in base.jet().children_recursive:
        if obj.type in {'CURVE', 'MESH'} and obj.name.startswith(parts):
            group.objects.link(obj)

    def bank(name, size, rgb, position, power):
        light = bpy.data.lights.new('S4_'+name, 'AREA')
        light.shape = 'ELLIPSE'
        light.size, light.size_y = size
        light.color = rgb
        _ice(light)
        source = bpy.data.objects.new(light.name, light)
        scene.collection.objects.link(source)
        source.light_linking.receiver_collection = group
        source.visible_diffuse = False
        source.rotation_euler = (base.world((33, 0, -1)) -
                                 base.world(position[1][1])).to_track_quat('-Z','Y').to_euler()
        _key(source, 'location', [(f, base.world(p)) for f, p in position])
        _key(light, 'energy', power)

    # Only the sloping edge picks up the far southern lip of the ice.
    bank('Southern lip', (55., 26.), (.64, .84, 1.),
         [(-14, (-5,105,-6)), (58, (10,105,-6)), (134, (22,105,-6))],
         [(-8,11200), (17,19900), (43,52000), (62,90200), (99,53300), (130,38200)])
    # Wider, fainter reflected patch in the underside as the line of
    # illumination crosses the high sheet from port to starboard.
    bank('Open sheet', (18., 32.), (.85, .905, 1.),
         [(-13, (69,-19,-100)), (50, (60,-5,-100)), (129, (49,9,-100))],
         [(-10,1560), (27,3370), (44,3930), (62,3370), (85,2330), (113,2080)])


def _meter(name, gain):
    """Preserve the original exposure envelope, especially on the keel."""
    m = bpy.data.materials.get(name)
    if m and m.use_nodes:
        tree = m.node_tree
        n = tree.nodes.get('LOOK_meter')
        if not n:
            return
        if name == 'HULL_EMIT_Keel' and n.inputs[0].is_linked:
            from_socket = n.inputs[0].links[0].from_socket
            trim = tree.nodes.new('ShaderNodeMath')
            trim.operation = 'MULTIPLY'
            trim.name = trim.label = 'S4_Keel return'
            trim.location = n.location.x - 195, n.location.y - 220
            trim.inputs[1].default_value = gain
            tree.links.new(from_socket, trim.inputs[0])
            tree.links.new(trim.outputs[0], n.inputs[0])
        elif not n.inputs[1].is_linked:
            n.inputs[1].default_value *= gain


def _point():
    """Weight the recorded shoulder by the existing gate. Let the gaps at
    either side of the pin print through at the cut, then fill with glare.
    """
    mat = bpy.data.materials.get(base.CONTACT_MAT)
    if not mat or not mat.use_nodes:
        return
    tree = mat.node_tree
    meter = tree.nodes.get('LOOK_meter')
    gate = tree.nodes.get('Bead')
    if not (gate and meter) or meter.inputs[1].is_linked:
        return
    amount = tree.nodes.new('ShaderNodeMapRange')
    amount.name = amount.label = 'S4_Tracking response'
    amount.interpolation_type = 'LINEAR'
    amount.location = meter.location.x - 210, meter.location.y - 190
    gain = meter.inputs[1].default_value
    # .84896 at H421, 1 at H450. Keep the central black at full Bead.
    for i, value in enumerate((.84896, 1., gain, 1.53*gain), 1):
        amount.inputs[i].default_value = value
    tree.links.new(gate.outputs[0], amount.inputs[0])
    tree.links.new(amount.outputs[0], meter.inputs[1])
    veil = tree.nodes.get('H_FarVeil')
    if veil and veil.type == 'MAP_RANGE':
        veil.inputs['From Max'].default_value = .89
        veil.inputs['To Max'].default_value = .049


def _light():
    # The optional rotating belly lamp peaks beside the moving reflection.
    # Meter it like the tip lamps. Keep the 29-frame cycle untouched.
    beacon = bpy.data.materials.get('MO_Beacon Belly')
    if beacon and beacon.use_nodes:
        for n in beacon.node_tree.nodes:
            if n.type == 'EMISSION' and not n.inputs['Color'].is_linked:
                rgb = n.inputs['Color'].default_value
                for i in range(3):
                    rgb[i] *= .105
    for name, trim in (('H_LAMP_Warm', -.51), ('H_LAMP_Cool', -.64),
                       ('LOOK_Cloud shelf', .44)):
        lamp = bpy.data.objects.get(name)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.exposure += trim
    # A fraction of a pixel across. Let the reflected rim find the probe
    # just as the broader catch on the forward belly starts to fall away.
    lamp = bpy.data.objects.get('LOOK_Northern horizon')
    if lamp and lamp.type == 'LIGHT':
        # The thin strip makes the pin break up as the probe crosses pixel
        # boundaries. Give it a broader shoulder in the tracking optics.
        if lamp.data.type == 'AREA':
            lamp.data.size = 42.
            lamp.data.size_y = 32.
        _key(lamp.data, 'exposure', [(0,3.1), (69,3.5), (96,5.1), (124,4.6)])
    _meter('Hsun.corona', .86)
    _point()
    _meter('HULL_EMIT_Keel', 1.78)
    for key in ('steel','alloy','scorch','seam'):
        _meter('HULL_EMIT_Heat_'+key, 1.55)
    _meter('HULL_EMIT_Port reflected cloud', .95)
    _meter('HULL_EMIT_Starboard reflected cloud', 1.18)
    for side in ('Starboard', 'Port'):
        _meter('HULL_EMIT_'+side+' fillet', 1.68)
    _meter('HULL_EMIT_Intake cheek', 1.50)


def apply():
    s = bpy.context.scene
    _track(s.camera)
    _light()
    _reflections(s)
    s.view_settings.exposure += .09
    # Keep LOOK's sampling of the linked lights and its unclamped point.
    # The CPU negative and filmlook lens are already in place.
    c = s.cycles
    samples = c.samples
    filmlook.quality(s, 'wide', threshold=.022)
    c.samples = samples
    c.use_light_tree = False
    filmlook.motion_blur(s, .5)
    # The cruise flame at the four exits, and a trace of air.
    shot_s4_flame.build(s)
    shot_s4_air.bake(s)
    s.frame_set(1)
