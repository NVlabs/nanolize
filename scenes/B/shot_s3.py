"""S3 · The last contact. Track beside the mains and let the shadow fall away."""
from math import sin, tau

import bpy
import numpy as np
import base
import filmlook
import shared
import shot_s3_ride


def _pose(f):
    b = base.beat_frame('S3', f)
    # Look along the channels in the rear shoulder. The mounting point
    # is in metres in the frame of the mains.
    glide = .29 * (f - 1.) / 69. + .71 * base.smooth(-11, 71, f)
    across = 12.16 - .61 * glide
    ahead = -1.82 - .056 * glide

    # Hold close to the road until the first light shows through. Then
    # take up some of the rise to see the shadow in perspective again.
    lower = .365 * base.smooth(-11, 69, f) + .635 * base.smooth(26, 63, f)
    lift = base.clearance(b)
    height = .364 - .303 * lower + .495 * lift * base.smooth(60, 70, f)
    height -= .038 * base.smooth(29, 60, f) * (1. - base.smooth(61, 71, f))
    eye = base.world(across, ahead, height)

    # The aim itself is steady. What the runway does to the camera is
    # seeded noise keyed by shot_s3_ride, never a sine. The focus keeps
    # the distances measured along the optical axis.
    loaded = 1. - base.smooth(37, 61, f)
    drift = .0033 * sin(.134*f + .94) + loaded * .0017 * sin(.45*f + .65)
    nod = .0029 * sin(.19*f + 2.75) + loaded * .0013 * sin(.67*f - .58)
    level = .617 + .053*glide - .096*base.smooth(33, 60, f) + .346*lift
    aim = base.world(3.84, .132 - .115*glide, level)
    old = base.world(3.84, .132 - .115*glide + drift, level + nod)
    focus = base.world(3.993, -.09, .63 + lift)
    return eye, aim, (focus - eye).dot((old - eye).normalized())


def _track(scene):
    cam = scene.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.lens = 70.
    data.clip_start = .015
    data.dof.focus_object = None
    # One key past both cuts to allow for the centred shutter.
    for f in range(72):
        eye, aim, focus = _pose(f)
        axis = (aim - eye).normalized()
        cam.location = eye
        cam.rotation_euler = axis.to_track_quat('-Z', 'Y').to_euler()
        data.dof.focus_distance = focus
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        data.dof.keyframe_insert('focus_distance', frame=f)
    for block in (cam, data):
        for curve in block.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
    filmlook.dof(cam, 'close', fstop=4.8)
    filmlook.quality(scene, 'close', threshold=.032)
    # The second diffuse return is negligible under the wing. Keep the
    # full sample allowance for edges, highlights and the rolling rubber.
    scene.cycles.diffuse_bounces = 1
    # Nearly a revolution per frame. Hold the vents apart and let the
    # chalk and rubber sweep through about fourteen degrees.
    filmlook.motion_blur(scene, shutter=1/25)
    grain = scene.node_tree.nodes.get('FILM_lens_grain') if scene.use_nodes else None
    if grain:
        grain.inputs[0].default_value = .42


def _foot(side):
    """Work in the rolling wheel, using the truck's vertical and axle travel.

    The contact patch only flattens the crown. A wider, curved deflection
    carries stress into the ply and a lateral swell peaks above the shoulder.
    The slipped bead paint, chalk and lettering take the same deformation.
    """
    tree = bpy.data.node_groups.new('S3_Load.' + side, 'GeometryNodeTree')
    tree.is_modifier = True
    for io in ('INPUT', 'OUTPUT'):
        tree.interface.new_socket(name='Geometry', in_out=io, socket_type='NodeSocketGeometry')

    def add(kind, x, y, *values, op=None):
        n = tree.nodes.new(kind)
        n.location = (205*x, 210*y)
        if op:
            n.operation = op
        for i, v in enumerate(values):
            if isinstance(v, bpy.types.NodeSocket):
                tree.links.new(v, n.inputs[i])
            elif v is not None:
                n.inputs[i].default_value = v
        return n

    def scalar(op, x, y, *values):
        return add('ShaderNodeMath', x, y, *values, op=op).outputs[0]

    def vec(op, x, y, *values):
        n = add('ShaderNodeVectorMath', x, y, *values, op=op)
        return n.outputs['Value' if op in {'DISTANCE', 'DOT_PRODUCT', 'LENGTH'} else 'Vector']

    def ramp(x, y, field, lo, hi, smooth=True):
        n = add('ShaderNodeMapRange', x, y, field, lo, hi, 0., 1.)
        if smooth:
            n.interpolation_type = 'SMOOTHSTEP'
        return n.outputs[0]

    truck = add('GeometryNodeObjectInfo', 0, 2, base.jet('Truck.' + side))
    axle = add('GeometryNodeObjectInfo', 0, 4, base.jet('Axle.' + side))
    truck.transform_space = axle.transform_space = 'RELATIVE'
    up = add('FunctionNodeRotateVector', 1, 2, (0,0,1), truck.outputs['Rotation']).outputs[0]
    load = vec('DISTANCE', 1, 4, axle.outputs['Location'], truck.outputs['Location'])
    point = add('GeometryNodeInputPosition', 0, 0).outputs[0]
    section = vec('MULTIPLY', 1, 0, point, (1,0,1))
    radius = vec('LENGTH', 2, -2, section)
    direction = vec('NORMALIZE', 2, 0, section)
    angle = vec('DOT_PRODUCT', 3, 1, direction, up)

    # Pressure rolls off at the ends of the footprint. Retain the four
    # moulded drainage channels by measuring from the uncut tread radius.
    R = shared.MAIN_RADIUS
    level = scalar('SUBTRACT', 3, 4, load, R)
    penetration = scalar('MULTIPLY_ADD', 4, 3, angle, -R, level)
    feather = scalar('MULTIPLY', 4, 4, load, .68)
    crown = scalar('SMOOTH_MAX', 5, 3, penetration, 0., feather)

    # Stress fades through the lower 35% of the diameter. The bead is
    # seated on the rim, so it never follows the crown up into the tyre.
    zone = ramp(4, 1, angle, -.30, -1., False)
    flex = scalar('POWER', 5, 1, zone, 3.7)
    stress = scalar('MULTIPLY', 6, 1, flex, load)
    wall = ramp(4, -1, radius, .302, .541)
    yielding = scalar('MULTIPLY', 7, 1, wall, stress)
    tread = ramp(5, -1, radius, .490, .561)
    difference = scalar('SUBTRACT', 8, 3, crown, yielding)
    dz = scalar('MULTIPLY_ADD', 9, 3, difference, tread, yielding)
    rise = vec('SCALE', 10, 3, up, None, None, dz)

    inner = ramp(4, -3, radius, .302, .431)
    outer = ramp(4, -5, radius, .559, .434)
    bow = scalar('MULTIPLY', 6, -3, inner, outer)
    swell = scalar('MULTIPLY', 7, -2, bow, stress)
    # 30 mm outwards per flank at 40 mm radial compression.
    along = vec('MULTIPLY', 7, -4, point, (0, 3.75, 0))
    spread = vec('SCALE', 8, -2, along, None, None, swell)
    offset = vec('ADD', 11, 2, spread, rise)
    geo = add('NodeGroupInput', 11, 4).outputs[0]
    contact = add('GeometryNodeSetPosition', 12, 4, geo, None, None, offset)
    add('NodeGroupOutput', 13, 4, contact.outputs[0])
    return tree


def _rubber_uv(mesh):
    # Unroll in the mould, before the geometry flexes. Wrap each polygon
    # across the angular seam independently so no spoke jumps once per turn.
    name = 'S3_Mould'
    if mesh.uv_layers.get(name):
        return name
    p = np.empty((len(mesh.vertices), 3), 'f')
    mesh.vertices.foreach_get('co', p.ravel())
    index = np.empty(len(mesh.loops), 'i')
    start = np.empty(len(mesh.polygons), 'i')
    mesh.loops.foreach_get('vertex_index', index)
    mesh.polygons.foreach_get('loop_start', start)
    x, y, z = p[index].T
    turns = np.arctan2(z, x)/tau
    first = np.repeat(turns[start], np.diff(np.append(start, len(index))))
    turns -= np.rint(turns-first)
    distance = (np.hypot(x,z)-.28)/.32
    uv = mesh.uv_layers.new(name=name)
    uv.data.foreach_set('uv', np.column_stack((turns, distance)).astype('f').ravel())
    return name


def _rubber_wear(part, end):
    """Bake dragged rubber, road dust and the finer striations across
    three worn zones on the shoulder. Each casing has its own history."""
    mat = part.material_slots[0].material
    if not mat.name.startswith('GEAR_Tyre.'):
        return
    nt = mat.node_tree
    marks = next(n for n in nt.nodes if n.type == 'ATTRIBUTE'
                 and n.attribute_name == 'GEAR_Shoulder.' + end)
    W, H = 896, 448
    rng = np.random.default_rng(378 if end == 'F' else 683)
    a = (np.arange(W)+.5)[None,:]/W*tau
    r = .28 + .32*(np.arange(H)+.5)[:,None]/H

    def streaks(n, m):
        # Interpolate periodic azimuthal noise at a chosen radial pitch.
        grid = rng.normal(size=(m+1,n))
        x, y = a/tau*n, (r-.28)/.32*m
        i, j = x.astype(int), y.astype(int)
        k = (i+1) % n
        lo = grid[j,i]*(1.-(x-i)) + grid[j,k]*(x-i)
        hi = grid[j+1,i]*(1.-(x-i)) + grid[j+1,k]*(x-i)
        return lo*(1.-(y-j)) + hi*(y-j)

    dust = np.zeros((H,W))
    polish = dust.copy()
    fine = streaks(49,317)
    for i, (at, width) in enumerate(((.459,.012),(.494,.024),(.531,.014))):
        slip = .005*streaks(11,2) + .0013*streaks(42,1)
        dist = (r-at-slip-rng.uniform(-.005,.005))/width
        drag = .24*streaks(9+i,58) + .19*streaks(17,182) + .22*fine
        patch = .49*streaks(12+i,9) + .28*streaks(4,3)
        mask = np.exp(-dist**2)
        dust += mask*np.clip(.17 + patch + drag,0,1)
        polish += mask*np.clip(.29 - patch - drag,0,1)
    # A few curled scuffs run across the drag lines at the shoulder.
    for i in range(17):
        t = (a-rng.uniform(0,tau)+np.pi)%tau-np.pi
        stripe = (r-rng.uniform(.44,.542)+t*rng.uniform(-.048,.048))
        drag = (t/rng.uniform(.12,.61))**2 + (stripe/rng.uniform(.001,.004))**2
        target = dust if i%3 else polish
        target += np.exp(-drag)*np.clip(.78+.5*fine,0,1)
    # Red and green drive the existing gear shader's colour and roughness
    # together. Retain some of the original casing wear underneath.
    masks = np.stack((dust, polish, .5+.21*fine, np.ones_like(fine)), axis=-1)
    image = bpy.data.images.new('S3_Scuffs.'+end, width=W, height=H, is_data=True)
    image.pixels.foreach_set(np.clip(masks,0,1).astype('f').ravel())
    image.update()
    image.pack()
    uv = nt.nodes.new('ShaderNodeUVMap')
    uv.uv_map = _rubber_uv(part.data)
    uv.location = (224,-602)
    paint = nt.nodes.new('ShaderNodeTexImage')
    paint.location = (423,-602)
    paint.image = image
    nt.links.new(uv.outputs[0], paint.inputs[0])
    overlay = nt.nodes.new('ShaderNodeMixRGB')
    overlay.inputs[0].default_value = .51 if end == 'F' else .54
    overlay.location = (986,-625)
    source = marks.outputs['Vector']
    destination = source.links[0].to_socket
    nt.links.new(source, overlay.inputs[1])
    nt.links.new(paint.outputs[0], overlay.inputs[2])
    nt.links.new(overlay.outputs[0], destination)
    # Dark extruded rubber inside the channels against worn land edges.
    for n in nt.nodes:
        if n.type == 'VALTORGB' and n.color_ramp.elements[0].position < .01:
            for e in n.color_ramp.elements:
                if .15 < e.position < .185 or .509 < e.position < .544:
                    e.color = shared._linear('#0D0F12')
                elif .19 < e.position < .218 or .55 < e.position < .58:
                    e.color = shared._linear('#988B76')


def _wheels():
    for side in 'SP':
        skin = _foot(side)
        for end in 'FA':
            for row in 'OI':
                wheel = base.jet(f'Wheel.{side}.{end}.{row}')
                for part in wheel.children_recursive:
                    if part.type != 'MESH':
                        continue
                    part.cycles.motion_steps = 3
                    if side + row == 'SO' and part.parent == wheel:
                        _rubber_wear(part, end)
                    for mod in list(part.modifiers):
                        if mod.name.endswith('.Footprint') or mod.name == 'GEAR_Footprint':
                            mod.node_group = skin
                        elif mod.name == 'GEAR_Side.flex':
                            part.modifiers.remove(mod)
    # A muted grease-pencil check on the visible face of the far pair.
    # Use the chalk profile from this truck, clocked by each tyre's own
    # valve position and deflected by the port truck. Axle nuts stay fixed.
    for end in 'FA':
        near = base.jet(f'Wheel.S.{end}.O')
        far = base.jet(f'Wheel.P.{end}.I')
        mark = next((o for o in near.children_recursive
                     if o.name.startswith('GEAR_Bead.witness')), None)
        if mark is not None:
            casing = next(o for o in far.children if o.type == 'MESH')
            chalk = mark.copy()
            chalk.name = 'S3_Port.check.' + end
            chalk.parent = casing
            chalk.modifiers[0].node_group = casing.modifiers[0].node_group
            bpy.context.scene.collection.objects.link(chalk)


def _service():
    """Small service plates at the charging point and grease fitting."""
    oleo = base.jet('Oleo.S')
    link = next((o for o in oleo.children if o.name.startswith('GEAR_Fork.bottom')), None)
    if not link:
        return

    def plate(name, parent, pos, width, high, colours, label, ink, flipped=False):
        enamel = bpy.data.materials['GEAR_primer'].copy()
        enamel.name = 'S3_' + name
        ramp = next(n for n in enamel.node_tree.nodes if n.type == 'VALTORGB')
        for e, c in zip(ramp.color_ramp.elements, colours):
            e.color = shared._linear(c)
        for n in enamel.node_tree.nodes:
            if n.type == 'TEX_NOISE':
                n.inputs['Scale'].default_value *= 4.

        vertices, faces, indices = [], [], []
        def connect(path, tag):
            n = len(path)
            p = len(vertices)-n
            vertices.extend(path)
            for i in range(n):
                k = (i+1)%n
                faces.append((p+i, p+k, p+n+k, p+n+i))
                indices.append(tag)

        # Rounded corners, rolled aluminium lip and a dull enamel face.
        for j, (depth, inset) in enumerate(((-.004,.0007),(.0005,0),(.0014,.001),(.00145,.002))):
            w, h = width/2-inset, high/2-inset
            path = [(x,depth,z) for x,z in
                    ((w-.002,h),(w,h-.002),(w,-h+.002),(w-.002,-h),
                     (-w+.002,-h),(-w,-h+.002),(-w,h-.002),(-w+.002,h))]
            if j:
                connect(path, 0 if j==1 else 1)
            else:
                vertices.extend(path)
        faces.append(tuple(range(len(vertices)-8, len(vertices))))
        indices.append(2)
        for x in (-w+.005,w-.005):
            for j,(depth,rad) in enumerate(((.00143,.0029),(.0022,.0025),(.0026,.0018))):
                path = [(x+rad*sin(tau*i/12), depth, rad*sin(tau*i/12+tau/4)) for i in range(12)]
                if j:
                    connect(path, 0 if j==1 else 1)
                else:
                    vertices.extend(path)
            faces.append(tuple(range(len(vertices)-12, len(vertices))))
            indices.append(1)
        data = bpy.data.meshes.new(enamel.name)
        data.from_pydata(vertices, [], faces)
        for m in (bpy.data.materials['GEAR_gun'], bpy.data.materials['GEAR_dural'], enamel):
            data.materials.append(m)
        data.polygons.foreach_set('material_index', indices)
        item = bpy.data.objects.new(data.name, data)
        bpy.context.scene.collection.objects.link(item)
        item.parent, item.location = parent, pos
        if flipped:
            item.rotation_euler.y = tau/2
        font = bpy.data.curves.new(data.name + '.type', 'FONT')
        font.align_x = font.align_y = 'CENTER'
        font.body = label
        font.size = .0185 if not flipped else .013
        font.space_character = 1.08
        font.resolution_u = 3
        font.materials.append(bpy.data.materials['GEAR_' + ink])
        ob = bpy.data.objects.new(font.name, font)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = item
        ob.location = (0.,.00155,0.)
        ob.rotation_euler = (tau/4, 0., tau/2)

    plate('Charge', oleo, (.003,.149,.188), .094, .043,
          ('#812329','#BD342D'), 'AZOTE', 'paint')
    plate('Lubrication', link, (.227,.2334,-.001), .091, .031,
          ('#A06D26','#E1BA61'), 'GRAISSE', 'black', True)


def _rubber_on_grade():
    """Weather a short survey line and deposit paired trails in the runway
    atlas. Use the road's physical coordinates, aggregate and moving UVs."""
    field = bpy.data.images.get('STRIP_03-21.inlays')
    if not field:
        return
    import region_strip as strip
    w,h = field.size
    texels = np.empty((h,w,4),'f')
    field.pixels.foreach_get(texels.ravel())
    t = np.interp(np.arange(w)+.5, strip.T_PIXEL, strip.T_COORD)
    s = np.interp(np.arange(h)+.5, strip.S_PIXEL, strip.S_COORD)
    rng = np.random.default_rng(19730630)
    for x, y, length, toe in ((5.06,1469.,42.,.025), (6.83,1517.,61.,-.028),
                               (5.28,1576.,50.,.021), (7.16,1626.,41.,-.035),
                               (4.39,1668.,29.,.017), (6.65,1707.,52.,-.012)):
        a,b = np.searchsorted(s,(y,y+length))
        u = (s[a:b,None]-y)/length
        centre = x + toe*u*length + .075*np.sin(u*5.)
        patch = texels[a:b,:,2]
        for offset in (0.,.64):
            v = t[None,:]-centre-offset
            band = np.clip((.192-np.abs(v))/.054, 0, 1)
            ribs = .81-.22*np.cos(v*91.)+.1*np.cos(v*223.)
            skid = np.minimum(1.,u*32.)*(1.-u)**.59
            skid *= np.interp(u, np.linspace(0.,1.,17), rng.uniform(.61,1.,17))
            rub = band*ribs*skid*rng.uniform(.63,.94)
            patch += (1.-patch)*rub*np.clip(rng.normal(1.,.17,rub.shape),0.,1.)
    # A broken chalk-white remnant on the re-rolled course, worn away on
    # the wheel track. Narrow enough to flash past inside a few frames.
    a,b = np.searchsorted(s,(1595.,1605.))
    distance = s[a:b,None]-1600.
    trace = t[None,:]-7.18-.64*distance
    edge = np.clip((.208-np.abs(trace))/.054,0,1)
    lost = np.clip(1.37-(distance/4.1)**2,0,1)
    flakes = np.clip(rng.normal(.89,.26,edge.shape),0,1)
    texels[a:b,:,1] += edge*lost*flakes
    texels[a:b,:,2] *= 1.-.85*edge*lost
    texels[a:b,:,0] += .095*edge*lost
    field.pixels.foreach_set(np.clip(texels,0,1,out=texels).ravel())
    field.update()
    field.pack()


def _bounce(scene, receivers, name, at, aim, width, height, power, tint):
    light = bpy.data.lights.new('S3_' + name, 'AREA')
    light.shape = 'RECTANGLE'
    light.size, light.size_y = width, height
    light.color, light.energy = tint, power
    light.cycles.max_bounces = 1
    ob = bpy.data.objects.new(light.name, light)
    scene.collection.objects.link(ob)
    ob.location = base.world(*at)
    ob.rotation_euler = (ob.location - base.world(*aim)).to_track_quat('Z', 'Y').to_euler()
    ob.light_linking.receiver_collection = receivers
    return ob


def _light(scene):
    leg = bpy.data.objects.get('BASE_001.Gear.S')
    if leg is None:
        return
    # The runway reflection is on the underside of the aircraft. Narrow
    # it to the part of the strip that can return light onto the port hub.
    runway = bpy.data.objects.get('LOOK_Runway')
    if runway:
        port = bpy.data.collections.new('S3_Port')
        for ob in base.jet('Gear.P').children_recursive:
            if ob.type == 'MESH':
                port.objects.link(ob)
        runway.location = base.world(.8, -3.5, .5)
        runway.rotation_euler = (runway.location-base.world(-3.84,0,.67)).to_track_quat('Z','Y').to_euler()
        runway.light_linking.receiver_collection = port
        runway.data.size, runway.data.size_y = 6., .75
        runway.data.energy = 43.
        runway.data.color = (.99, .95, .91)

    # Only the near truck receives these returns.
    gear = bpy.data.collections.new('S3_Starboard')
    for ob in leg.children_recursive:
        if ob.type in {'MESH', 'CURVE', 'FONT'}:
            gear.objects.link(ob)

    scene.view_settings.exposure -= .259
    # Warm light off the intake lip grazes the forward shoulder. Open sky
    # aft separates the two rear tyres. Catch the long seaward reflection
    # on the bright rim, with very little diffuse light on the sidewall.
    _bounce(scene, gear, 'Intake', (4.2, 3.72, 2.10), (4.09, .6, .82),
            1.38, .70, 163., (1., .742, .506))
    _bounce(scene, gear, 'Sky', (3.63, -2.68, 1.48), (4.1, -.85, .81),
            1.60, 1.10, 53., (.49, .702, 1.))
    glint = _bounce(scene, gear, 'Water', (7.8, 2.7, 1.52), (4.1, .61, .9),
                    2., .31, 56., (1., .838, .68))
    glint.data.diffuse_factor = .12

    # A small amount of light comes back up from the centreline, enough
    # to read the tread grooves. Follow the actual passage of the dashes.
    ground = _bounce(scene, gear, 'Centreline', (2.18, -.58, .23), (3.68, .43, .48),
                     2.10, .72, 3.7, (.831, .888, 1.))
    for f in range(72):
        station = base.station(base.beat_frame('S3', f)) - .58
        distance = min(abs(station - s - base.DASH_LEN*.5) for s in base.DASHES)
        paint = 1. - base.smooth(9., 21., distance)
        ground.data.energy = 5.4 + 3.6 * paint
        ground.data.keyframe_insert('energy', frame=f)

    # Leave a trace of the edge filaments in the narrow opening at f61.
    for kind in ('Tired', 'Replacement', 'Filament'):
        mat = bpy.data.materials.get('SIGNS_EMIT_' + kind)
        if mat and mat.use_nodes:
            for node in mat.node_tree.nodes:
                if node.type == 'BSDF_PRINCIPLED':
                    strength = node.inputs['Emission Strength']
                    if not strength.is_linked:
                        strength.default_value *= .36


def apply():
    scene = bpy.context.scene
    _track(scene)
    shot_s3_ride.apply(scene)
    _wheels()
    _service()
    _rubber_on_grade()
    _light(scene)
    scene.frame_set(scene.frame_current)
