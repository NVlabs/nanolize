"""S2 · Night takes the western summit.

Follow a little of its leftward travel. Hold the two ends of the curved
silver line below the luminous sky, with one bank in the open gold below.
"""
import bpy
import base
import craft
import filmlook
import shared
import shot_s2_air
import surface

# Local frame, aircraft metres, degrees aft of port, degrees below trim.
MOUNT = (
    (1,   (25.090, -2.540, .831), 40.04, 18.04),
    (140, (25.233, -2.605, .851), 42.04, 17.02),
)


def _camera(cam):
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.lens = 19.25
    data.clip_end = max(data.clip_end, 1200000.)
    data.dof.focus_object = None
    data.dof.focus_distance = 3.90
    data.dof.aperture_blades = 8
    filmlook.dof(cam, 'wide', 11.)
    for f, p, aft, down in MOUNT:
        cam.location = base.world(p)
        cam.rotation_euler = base.aim(aft, down)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
    # The mount's own movement and that of 001 are keyed in shot_s2_air.
    for curve in cam.animation_data.action.fcurves:
        curve.extrapolation = 'LINEAR'
        for point in curve.keyframe_points:
            point.interpolation = 'LINEAR'


def _fade(target, first, last, prop='default_value'):
    """Local response to the shared partial phase, including shutter tails."""
    def level(f):
        return base.partial(base.seconds('S2', f))
    a, b = level(1), level(140)
    for f in range(-8, 157, 12):
        w = (level(f)-a)/(b-a)
        setattr(target, prop, first+(last-first)*w)
        target.keyframe_insert(prop, frame=f)


def _crown(tree, gain):
    """The tops of the clouds alone see the last unobstructed warm sky."""
    field = tree.nodes.get('DISTANT_Shared light')
    if not field or 'Crown' not in field.outputs:
        return
    x, y = gain.node.location
    n = tree.nodes.new('ShaderNodeMapRange')
    n.name = 'S2_Upper light'
    n.interpolation_type = 'SMOOTHSTEP'
    n.location = (x-475, y-130)
    tree.links.new(field.outputs['Crown'], n.inputs[0])
    for i, v in enumerate((.07, .66, .73, 2.36), 1):
        n.inputs[i].default_value = v
    _fade(n.inputs[4], 2.67, 2.12)
    high = tree.nodes.get('LOOK_Above dust')
    if high:
        # Leave the feet in the same haze as the desert.
        mix = tree.nodes.new('ShaderNodeMixRGB')
        mix.name = 'S2_Light above the dust'
        mix.location = (x-235, y-130)
        mix.inputs[1].default_value = (.79, .81, .87, 1.)
        tree.links.new(high.outputs[0], mix.inputs[0])
        tree.links.new(n.outputs[0], mix.inputs[2])
        tree.links.new(mix.outputs[0], gain)
    else:
        tree.links.new(n.outputs[0], gain)
    ivory = tree.nodes.get('DISTANT_Ivory to slate')
    if ivory:
        ivory.inputs[1].default_value = .27
        ivory.inputs[2].default_value = .71


def _layer(mat, title):
    layer = surface._Layer(mat, title)
    layer.frame.name = layer.frame.label = 'S2_' + title
    return layer


def _under_cloud(g):
    """Skylight screened from the lowest dust, in Earth coordinates.

    Integrate the existing optical columns onto the coarse ground grid.
    The broad footprint moves with the terrain. Cycles supplies the much
    finer, moving direct shadows through the actual deformed clouds.
    """
    import numpy as np
    land = bpy.data.objects.get('LAND_Mauritania')
    if not land:
        return
    mesh = land.data
    xyz = np.empty((len(mesh.vertices), 3), dtype=np.float32)
    mesh.vertices.foreach_get('co', xyz.ravel())
    xs, ys = np.unique(xyz[:, 0]), np.unique(xyz[:, 1])
    if xs.size * ys.size != len(xyz):
        return
    shade = np.zeros((ys.size, xs.size), np.float32)
    def soften(a):
        for ax in (0, 1):
            a = (np.roll(a, -1, ax) + 2*a + np.roll(a, 1, ax))*.25
        return a
    for name, key, depth in (('DISTANT', 'DISTANT_Shadow', .76),
                             ('BANKS', 'BANKS_Column', .37)):
        group = bpy.data.collections.get(name)
        if not group:
            continue
        for ob in group.objects:
            if ob.type != 'MESH' or key not in ob.data.attributes:
                continue
            p = np.empty((len(ob.data.vertices),3), np.float32)
            ob.data.vertices.foreach_get('co', p.ravel())
            p *= np.array(ob.scale)
            p += np.array(ob.location)
            x, y, z = p.T
            weight = np.empty(len(p), np.float32)
            ob.data.attributes[key].data.foreach_get('value', weight)
            if name == 'DISTANT':
                weight = 1. - weight
            # Mean altitude of the illuminated lower column, 1.3 km ASL.
            t = (z - base.ground_z(x, y, 1300.)) / base.SUN_RAY.z
            i = np.searchsorted(xs, x-t*base.SUN_RAY.x)
            j = np.searchsorted(ys, y-t*base.SUN_RAY.y)
            a = np.zeros_like(shade)
            np.add.at(a, (j,i), np.maximum(0.,weight))
            # Centre the cell average. Keep only the broad loss of light.
            a = (a + np.roll(a,-1,0))*.5
            a = soften((a + np.roll(a,-1,1))*.5)
            if a.max() > 0:
                a = 1.-np.exp(-3.2*a/a.max())
                shade += depth * soften(a)
    attr = mesh.attributes.new('S2_Shade', 'FLOAT', 'POINT')
    attr.data.foreach_set('value', shade.ravel())
    a = g.make('Attribute', 0, label='Under the cloud bases')
    a.attribute_name = attr.name
    mask = g.math('MULTIPLY', 1, a.outputs['Fac'], 1.)
    _fade(mask.node.inputs[1], 1.10, .73)
    color = g.t.nodes['Near air'].inputs['Color']
    veil = g.make('MixRGB', 2, mask, surface._input(color), (.065, .113, .32, 1.))
    veil.blend_type = 'MULTIPLY'
    g.put(color, veil.outputs[0])
    g.commit()


def _wadis(g):
    """Dry tributaries below the two existing scarps, coordinates in km.
    Store the pigment, including pale silt in the dark scour, on the
    travelling ground. One non-repeating map at 30 metres per texel.
    """
    import numpy as np
    from region_land import _blur
    rng = np.random.default_rng(37605)
    w, h = 1024, 1536
    silt = np.zeros((h, w), np.float32)
    def course(points, radius, influence):
        a = np.asarray(points)
        for level in range(7):
            u = np.diff(a,axis=0)[:,::-1] * (1.,-1.)
            mid = (a[1:] + a[:-1])*.5
            mid += u*rng.normal(0., .142*.91**level, (len(u),1))
            a = np.concatenate((a[:1],np.stack((mid,a[1:]), axis=1).reshape(-1,2)))
        p = (a + (72., -13.))/.03
        t = np.linspace(0,1,len(p))
        width = np.interp(t,np.linspace(0.,1.,17),rng.uniform(.60,1.5,17))
        width *= radius*(.57+.46*t)/.03
        strength = np.minimum(1., np.minimum(8.*t, 5.-5.*t))
        strength *= np.interp(t,np.linspace(0.,1.,23),rng.uniform(.45,1.2,23))
        y,x = np.mgrid[-13:14,-13:14].reshape(2,-1,1)
        i,j = np.round(p.T).astype(np.int32)
        r2 = ((i+x-p[:,0])**2 + (j+y-p[:,1])**2)/width**2
        np.maximum.at(silt,(j+y,i+x),influence*strength*np.exp(-r2))
    # The northern bed winds off the rock onto the level basin. Its
    # tributaries die back to broken teeth where buried in moving sand.
    course([(-66,44),(-64.7,47.1),(-62.7,48.2),(-61.9,51.3),(-58,53),(-57.5,56)],.158,.93)
    course([(-62,44.9),(-61.3,47.4),(-62.7,48.2),(-62.,49.5)],.106,.84)
    course([(-57,46),(-59.,48.5),(-58.6,50),(-61.9,51.3),(-61.,52)],.092,.79)
    course([(-67.6,49.),(-65.,48.7),(-62.7,48.2),(-62.6,49.)],.081,.69)
    # A second drainage runs along the stony toe into the gypsum pan.
    course([(-62.4,31.),(-60.8,28.8),(-58.35,28.6),(-57.1,26.9),(-54.9,26.4),(-52.4,24.)],.134,.89)
    course([(-59.,33.),(-58.13,30.7),(-58.35,28.6),(-57.6,28.4)],.091,.85)
    course([(-60.7,26.2),(-59.8,26.9),(-57.1,26.9),(-56.,26.5)],.071,.8)
    course([(-53.1,30.),(-54.8,28.2),(-54.9,26.4),(-54.,26.)],.086,.75)
    course([(-55.,32.),(-55.1,29.6),(-54.8,28.2),(-54.4,27.8)],.053,.67)
    coarse = silt
    for _ in range(12):
        coarse = _blur(coarse)
    stain = .58*silt - 1.32*coarse
    data = np.empty((h,w,4),np.float32)
    data[:] = stain[:,:,None]*(.53,.49,.41,0.)
    chart = surface._pack('S2_Scour and silt', data)
    rock = g.t.nodes['Ancient deflation'].outputs['Color']
    p = g.make('TexCoord',0).outputs['Object']
    v = g.vec('MULTIPLY',1,p,(1./30720.,1./46080.,0.))
    uv = g.vec('ADD',2,v,(72./30.72,-13./46.08,0.))
    warped = g.vec('ADD',3,uv,g.vec('MULTIPLY',2,rock,(.0027,.0019,0.)))
    tex = g.make('TexImage',4,warped)
    tex.image = chart
    tex.extension = 'EXTEND'
    target = g.t.nodes['Surface under dust'].inputs[2]
    scaled = g.vec('SCALE',5,tex.outputs[0],255./128.)
    g.put(target,g.vec('MULTIPLY',6,surface._input(target),scaled))
    g.commit()


def _low_air(mat):
    # The slanted column of dust is shallower over the exposed shelves.
    # Break up its scattering with the same two wind fields as the desert.
    g = _layer(mat, 'Light over the flats')
    n = g.t.nodes
    f = surface._field(mat)
    if not (f and n.get('Dust scoured from flats') and n.get('Long slant through dust')):
        return
    old = list(f['Sky'].links)
    silt = n['Dust scoured from flats'].outputs['Fac']
    wind = n['Long slant through dust'].outputs['Fac']
    gust = g.mad(0, wind, .55, silt)
    lift = g.ramp(1, gust, .488, 1.06, -1980., 1980.)
    path = g.math('ADD', 2, f['Distance'], lift)
    air = g.ramp(3, path, -18000., 39500., label='Skylight through dust')
    # The narrow warm component dies before the cooler scattered fill.
    _fade(air.node.inputs[1], -17300., -11100.)
    _fade(air.node.inputs[2], 39500., 42800.)
    for link in old:
        g.put(link.to_socket, air)
    g.commit()
    _under_cloud(_layer(mat, 'Occluded skylight'))
    _wadis(_layer(mat, 'Silt on older gravel'))
    # Transfer some more of the near return to the actual shadow receiver.
    for node in n:
        if node.label == 'Short path':
            node.inputs[1].default_value = 31500.
            node.inputs[2].default_value = 60500.
            node.inputs[3].default_value = .805
        if node.label == 'Near reflection':
            node.inputs[3].default_value = .63
            node.inputs[4].default_value = .28
        if node.parent and node.parent.label.startswith('Finish | Sand') and node.type == 'VECT_MATH':
            if node.operation == 'MULTIPLY':
                node.inputs[1].default_value = (.46, .53, .63)


def _upper_air(mat):
    # Let the clear blue shoulder persist a little longer above the west.
    # Use the shared angular drift in both the camera and grazing reflections.
    g = _layer(mat, 'Long path above the shadow')
    n = g.t.nodes
    sep = next(q for q in n if q.type == 'SEPXYZ')
    x, z = sep.outputs[0], sep.outputs[2]
    band = n['LOOK_High dust'].outputs[0]
    low = n['LOOK_Wind'].inputs[0].links[0].from_socket
    altitude = g.ramp(0, z, -.04, .02)
    high = g.ramp(0, z, -.005, .226, 1., 0.)
    west = g.ramp(0, x, -.96, -.26, 1., 0.)
    veil = g.ramp(1, band, .53, .88, .65, 1.02)
    veil = g.math('MULTIPLY', 2, veil, g.mad(1, low, 1.20, .42))
    vertical = g.math('MULTIPLY', 2, altitude, high)
    density = g.math('MULTIPLY', 4, g.math('MULTIPLY', 3, vertical, west), veil)
    color = next(q.inputs['Color'] for q in n if q.type == 'EMISSION')
    light = g.make('MixRGB', 5, density, surface._input(color), (.027, .045, .112, 1.))
    light.blend_type = 'ADD'
    g.put(color, light.outputs[0])
    g.commit()


def _dust(tree, emit):
    """The sky that still reaches low suspended dust comes from the east."""
    field = next((n for n in tree.nodes if n.type == 'GROUP' and n.node_tree
                  and n.node_tree.name == 'E_Field' and 'Sky' in n.outputs), None)
    color = emit.inputs['Color']
    if field is None or not color.is_linked:
        return
    x, y = emit.location
    amount = tree.nodes.new('ShaderNodeMapRange')
    amount.name = 'S2_Light under the banks'
    amount.interpolation_type = 'SMOOTHSTEP'
    amount.location = (x-715, y+460)
    tree.links.new(field.outputs['Sky'], amount.inputs[0])
    amount.inputs[1].default_value = -.06
    amount.inputs[2].default_value = 1.08
    c = tree.nodes.new('ShaderNodeMixRGB')
    c.name = 'S2_Shadow and daylight'
    c.location = (x-475, y+460)
    c.inputs[1].default_value = (.53, .68, 1.18, 1.)
    c.inputs[2].default_value = (1.52, 1.51, 1.6, 1.)
    tree.links.new(amount.outputs[0], c.inputs[0])
    n = tree.nodes.new('ShaderNodeVectorMath')
    n.name = 'S2_Low air'
    n.operation = 'MULTIPLY'
    n.location = (x-225, y+460)
    tree.links.new(color.links[0].from_socket, n.inputs[0])
    tree.links.new(c.outputs[0], n.inputs[1])
    tree.links.new(n.outputs[0], color)


def _weather():
    # Only balance light already scattered by the moving atmosphere.
    # All original paths to the Sun, including bank shadows, stay intact.
    banks = {'Skylight in suspension': .86,
             'Eastern horizon through dust': .71,
             'Diffuse light between lobes': 1.42}
    for mat in bpy.data.materials:
        pkg, sep, _ = mat.name.partition('_EMIT_')
        if not sep or pkg not in ('LAND', 'BANKS', 'DISTANT', 'LIFE') or not mat.use_nodes:
            continue
        tree = mat.node_tree
        for emit in [n for n in tree.nodes if n.type == 'EMISSION']:
            gain = emit.inputs['Strength']
            if gain.is_linked:
                mul = tree.nodes.new('ShaderNodeMath')
                mul.name = 'S2_' + pkg + ' scattered light'
                mul.operation = 'MULTIPLY'
                mul.location = (emit.location.x-220, emit.location.y-210)
                tree.links.new(gain.links[0].from_socket, mul.inputs[0])
                tree.links.new(mul.outputs[0], gain)
                gain = mul.inputs[1]
                gain.default_value = 1.
            if pkg == 'LAND':
                _dust(tree, emit)
                _low_air(mat)
                k = gain.default_value
                _fade(gain, .84*k, .645*k)
            elif pkg == 'DISTANT':
                _crown(tree, gain)
            elif pkg == 'BANKS':
                gain.default_value *= banks.get(emit.label, 1.)
            else:
                gain.default_value *= 1.03


def _sky():
    # Photometric trims on the existing sky and its reflection. Shorten
    # the reach of the light from the west. Keep the clear eastern end.
    sky = bpy.data.materials.get('E_Air.rim')
    if not sky or not sky.use_nodes:
        return
    nodes = sky.node_tree.nodes
    if nodes.get('LOOK_High dust') and nodes.get('LOOK_Wind'):
        _upper_air(sky)
    for name, i, a, b in (('Cloud transmission', 1, -.986, -.753),
                          ('Cloud transmission', 2, -.330, -.163),
                          ('Cloud transmission', 3, .632, .356),
                          ('Fall to zenith', 4, .465, .345),
                          ('Catches', 1, 2.31, 1.63)):
        node = nodes.get('LOOK_'+name)
        if node and i < len(node.inputs) and not node.inputs[i].is_linked:
            _fade(node.inputs[i], a, b)
    # Copper in suspension immediately below the cream, not in the high air.
    dusk = nodes.get('Afterglow')
    if dusk and dusk.type == 'VALTORGB' and len(dusk.color_ramp.elements) >= 7:
        for i, rgb in enumerate(((1.16, 1., .9), (1.52, .83, .8),
                                 (1.27, .9, .7), (1.17, .9, .7)), 2):
            point = dusk.color_ramp.elements[i]
            for j, gain in enumerate(rgb):
                point.color[j] *= gain


def _reflection(scene):
    # A narrow break in the same copper band reflected in the polish.
    # Put it on the actual sightline through the forward rolled edge.
    group = bpy.data.collections.get('LOOK_Airframe')
    if not group:
        return
    direction = shared._bearing(-43., -3.35)
    data = bpy.data.lights.new('S2_Copper return', 'AREA')
    lamp = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(lamp)
    lamp.location = base.world(base.port(4.30, .172)) + direction*65.
    lamp.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
    lamp.light_linking.receiver_collection = group
    lamp.visible_diffuse = lamp.visible_volume_scatter = False
    data.shape = 'ELLIPSE'
    data.size, data.size_y = 15.25, 1.66
    data.color = (1., .78, .49)
    _fade(data, 610., 232., 'energy')


def _enamel(scene):
    # Low sunward sky sliding off the lacquer. Let the cool reflections
    # remain when the broad diffuse return fades.
    world = scene.world.node_tree.nodes.get('LOOK_Diffuse veil')
    if world:
        g = scene.world.node_tree
        scale = world.inputs[3]
        fade = g.nodes.new('ShaderNodeMath')
        fade.name = 'S2_Open sky'
        fade.operation = 'MULTIPLY'
        fade.location = (-440, -430)
        g.links.new(scale.links[0].from_socket, fade.inputs[0])
        _fade(fade.inputs[1], 1.05, .55)
        g.links.new(fade.outputs[0], scale)
    # Strengthen the existing mopped trails at the joints without
    # multiplying the base white. Keep the original millimetre relief.
    group = bpy.data.node_groups.get('SKIN_Service_marks')
    if group:
        split = next(n for n in group.nodes if n.type == 'SEPXYZ' and
                     any(l.to_node.type == 'GROUP_OUTPUT' for l in n.outputs[0].links))
        norm = split.inputs[0].links[0].from_node
        norm.inputs[1].default_value = (1.68, .61, 1.)
        norm.inputs[2].default_value = (-1.68*384/255, -.61*384/255, 0.)
    for name in ('E_SKIN_Enamel', 'SKIN_Inspection'):
        mat = bpy.data.materials.get(name)
        if not mat:
            continue
        for n in mat.node_tree.nodes:
            if not n.parent or 'Rolled sheet' not in n.parent.label:
                continue
            if n.type == 'VECT_MATH' and n.operation == 'SCALE':
                if abs(n.inputs[3].default_value-1/3) < .0001:
                    n.inputs[3].default_value = .67
    # Preserve the feathered edge of the joint sealer and the flush heads.
    import numpy as np
    for name,depth in (('SKIN_Hairlines',.78), ('SKIN_Buried_heads',.42)):
        ob = bpy.data.objects.get(name)
        if not ob:
            continue
        data = ob.data.color_attributes['SKIN_base'].data
        rgba = np.empty((len(data),4), dtype=np.float32)
        data.foreach_get('color', rgba.ravel())
        edge = np.clip((.805-rgba[:,0])/.195, 0., 1.)
        rgba[:,:3] *= (1.-depth*edge[:,None])
        data.foreach_set('color', rgba.ravel())


def _light(scene):
    scene.view_settings.exposure -= .17
    for name, a, b in (('LOOK_Pale east', .28, -1.35),
                       ('LOOK_Western slit', 1.67, 1.15),
                       ('LOOK_Eastern shoulder', .49, -1.56),
                       ('LOOK_Blue shelf', .13, -.36),
                       ('E_LAMP_Sun', .37, .02)):
        lamp = bpy.data.lights.get(name)
        if lamp:
            if a == b:
                lamp.exposure += a
            else:
                _fade(lamp, lamp.exposure+a, lamp.exposure+b, 'exposure')
    _sky()
    _weather()
    _reflection(scene)
    _enamel(scene)


def apply():
    scene = bpy.context.scene
    _camera(scene.camera)
    shot_s2_air.apply(scene, scene.camera)
    peak = bpy.data.objects.get('DISTANT_West')
    if peak:
        # Keep the condensation level fixed on E_Earth.
        peak.scale = (1.105, 1.08, 1.24)
    _light(scene)
    # Retain the film grain, but bring it down on this deep negative.
    grain = scene.node_tree.nodes.get('FILM_lens_grain')
    if grain:
        grain.inputs[0].default_value = .64
    # Keep the film-wide lens stack and production cap.
    cycles = scene.cycles
    cap, floor = cycles.samples, cycles.adaptive_min_samples
    filmlook.quality(scene, 'wide', threshold=.025)
    cycles.samples, cycles.adaptive_min_samples = cap, floor
    filmlook.motion_blur(scene, .5)
    scene.frame_set(scene.frame_current)
