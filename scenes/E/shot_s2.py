"""Columbia, GET 048:33. Two bars on a blue disc smaller than the keeper."""
import bpy
from math import sin, cos, radians
from mathutils import Vector, Euler, Quaternion
import base
import shared
import filmlook


def _mount(camera, eye, aim, lens=38., stop=45., distance=4.8):
    """Bolt the camera to the cabin. The only roll belongs to the vehicle."""
    data = camera.data
    camera.animation_data_clear()
    data.animation_data_clear()
    camera.rotation_mode = 'XYZ'
    camera.location = eye
    camera.rotation_euler = (Vector(aim) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.lens = lens
    data.shift_x = data.shift_y = 0.
    data.clip_start, data.clip_end = .004, 1.e9
    data.dof.focus_object = None
    data.dof.focus_distance = distance
    filmlook.dof(camera, 'wide', fstop=stop)
    # Continue past the library's general f/11 limit to match the deep
    # stops of the fixed engineering camera used at this station.
    data.dof.aperture_fstop = stop
    data.dof.aperture_blades = 8


def _shade(light):
    """Trim the spill at the near end of the shade, across the stiffener.
    Work in direction space at the source so that the aperture can still
    pick up a warm edge and the webbing casts a moving shadow.
    """
    tree = light.node_tree
    if not tree:
        return
    emission = next((n for n in tree.nodes if n.type == 'EMISSION'), None)
    if not emission:
        return
    strength = emission.inputs['Strength']
    if not strength.is_linked:
        return
    link = tree.links.new

    def node(kind, x, y):
        n = tree.nodes.new('ShaderNode' + kind)
        n.location = (x, y)
        n.label = "S2 | End of shade"
        return n

    ray = node('NewGeometry', -1170, -550)
    d = node('VectorMath', -920, -550)
    d.operation = 'DOT_PRODUCT'
    d.inputs[1].default_value = Vector((1., 2.65, 0.)).normalized()
    link(ray.outputs['Incoming'], d.inputs[0])
    a = node('Math', -700, -550)
    a.operation = 'ABSOLUTE'
    link(d.outputs['Value'], a.inputs[0])
    edge = node('MapRange', -465, -570)
    edge.interpolation_type = 'SMOOTHSTEP'
    for i, v in enumerate((.152, .336, 1., .145), 1):
        edge.inputs[i].default_value = v
    link(a.outputs[0], edge.inputs[0])
    mul = node('Math', 40, -310)
    mul.operation = 'MULTIPLY'
    link(strength.links[0].from_socket, mul.inputs[0])
    link(edge.outputs[0], mul.inputs[1])
    link(mul.outputs[0], strength)


def _sweep(lamp, aim, scale=1., centre=71):
    """The moving part of the return is the angle seen through the slot."""
    tree = lamp.data.node_tree
    if not tree:
        return
    across = next((n for n in tree.nodes if n.label == 'Across the slit'), None)
    if not across:
        return
    normal = across.inputs[1]
    initial = Vector(normal.default_value)
    ray = (Vector(aim) - lamp.location).normalized()
    axis = initial.cross(ray).normalized()
    for frame in (-12, centre, 162):
        phase = radians(scale * base.PTC_DEG_S * (frame-centre) / base.FPS)
        normal.default_value = Quaternion(axis, phase) @ initial
        normal.keyframe_insert('default_value', frame=frame)
    base.interp(tree, (normal.path_from_id('default_value'),))


def _cabin():
    receivers = bpy.data.collections.get('FINISH_CabinReceivers')
    for name, gain in [('Spill', 1.10), ('Liner', 1.825), ('Backwall', .75),
                       ('Couch', 1.01), ('Enamel', .69)]:
        lamp = bpy.data.objects.get('LOOK_' + name)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.energy *= gain
            if receivers and not lamp.light_linking.receiver_collection:
                lamp.light_linking.receiver_collection = receivers
            if name == 'Spill':
                _shade(lamp.data)
            elif name == 'Liner':
                # A specular return moves twice the angle of the reflector.
                # On the opposite wall this runs off the page after its lift.
                _sweep(lamp, (-.156, -.110, -.015), scale=-1.77, centre=51)
                for n in lamp.data.node_tree.nodes:
                    if n.label == 'Penumbra':
                        n.inputs[4].default_value = .145
            elif name == 'Backwall':
                # Reflect more of the upper lining towards the rib.
                lamp.location.x += .234
                lamp.rotation_euler = (Vector((.18, -.054, -.007)) - lamp.location).to_track_quat('-Z','Y').to_euler()
    # Keep the light travelling across the actual metal behind us. Only
    # the radiance is trimmed here, never the image in the glass.
    for mat in bpy.data.materials:
        if mat.name.startswith('ECHO_EMIT_') and mat.node_tree:
            factor = 1.62 if 'screw' in mat.name.lower() else 1.40
            for node in mat.node_tree.nodes:
                if node.type == 'EMISSION' and not node.inputs['Strength'].is_linked:
                    node.inputs['Strength'].default_value *= factor
                if node.type == 'MATH' and node.get('LOOK_gain'):
                    node.inputs[1].default_value *= factor


def _return():
    """Catch a narrow reflection from the same warm fitting on the latch.

    The secondary light is soft and indirect. It follows the roll through
    the louvre, as the two reflections from the back wall do. Leave the
    screened bulb and its beam fixed to the ship.
    """
    receivers = bpy.data.collections.get('FINISH_CabinReceivers')
    if not receivers or not bpy.data.objects.get('LOOK_Spill'):
        return
    import look
    pos, aim = (.532, -.549, .220), (.103, -.091, -.092)
    lamp = base.area('S2_Louvre return', pos, aim, 1.55, (.011, .029), (1., .64, .37))
    lamp.rotation_euler.rotate_axis('Z', radians(-49.))
    lamp.light_linking.receiver_collection = receivers
    lamp.data.cycles.max_bounces = 2
    look._screen(lamp, aim, -49., (.005, .030, .002), (.054, .199, .35))
    _sweep(lamp, aim)


def _lead(camera):
    """A loose run of headset cable at the left of the centre couch.
    Both ends carry out of the frame. The second wire follows the first
    around the bend. A short taped section keeps them together.
    """
    kit = shared._Kit('S2_Lead')
    kit.collection = base.group('S2_Headset')
    jacket = kit.mat('Braid', '443C34', .025, .50, noise=810, bump=.000044)
    cuff = kit.mat('Binding', '211F1E', .03, .4, noise=250, bump=.000026)
    hem = kit.mat('Tail', '665F50', .025, .61, noise=1530, bump=.00005)
    # Curve in mm in the mounting axes, measured out from the high end
    # of the bend. Support sits outside the picture, close by the ear.
    knots = [Vector(xyz) for xyz in (
        (-63, 36, -103), (-60, 25, -101), (-56, 7, -99),
        (-50.2, -7.3, -96.7), (-43.7, -18.1, -100),
        (-36.4, -26.8, -111.2), (-24.2, -35.5, -127.8),
        (-3.6, -43.3, -143.8), (20, -52, -154), (48, -67, -163))]
    pivot = knots[1]
    mount = camera.rotation_euler.to_quaternion()
    origin = camera.location + mount @ (pivot*.001)
    root = kit.empty('Slack', origin, mount)
    root.empty_display_size = .008

    def line(t):
        j = int(t)
        a, b, c, d = knots[j:j+4]
        u = t-j
        return .0005 * (2.*(b-pivot) + u*((c-a) + u*((2.*a-5.*b+4.*c-d) +
                                                u*(3.*(b-c)+d-a))))

    def span(tag, start, end, radius, material, offset=0.):
        path = []
        count = max(8, int(32*(end-start)))
        for i in range(count+1):
            t = start + (end-start)*i/count
            p = line(t)
            d = (line(t+.001) - line(t-.001)).normalized()
            a = d.cross(Vector((0, 0, 1))).normalized()
            b = d.cross(a)
            phase = .84*t - 2.57
            path.append(p + offset*(cos(phase)*a + sin(phase)*b))
        kit.tube(tag, path, radius, material, root, res=4)

    span('Cord', .02, 6.99, .00258, jacket)
    span('Pair', .02, 6.99, .00103, cuff, .00354)
    span('Bind', 3.01, 3.48, .00368, cuff, .00092)
    span('Turn', 3.04, 3.10, .00378, hem, .00092)
    span('Overlap', 3.30, 3.46, .00375, cuff, .00092)
    # Small, slow flex about the far end.
    for f, x, y, z in ((-48, .9, .1, 2.), (-8, .35, -.2, -.62),
                       (31, -.54, .18, -2.5), (74, -.12, .32, -.73),
                       (111, .55, -.13, 1.66), (169, -.38, -.45, -.47)):
        root.rotation_quaternion = mount @ Euler(tuple(radians(a) for a in (x, y, z))).to_quaternion()
        root.keyframe_insert('rotation_quaternion', frame=f)

    liner = base.area('S2_Couch bounce', (-.14, -.742, .084), (-.12, -.63, 0.),
                      .135, (.15, .049), (.64, .79, 1.))
    liner.light_linking.receiver_collection = kit.collection
    liner.data.cycles.max_bounces = 1


def _curves(block):
    ad = getattr(block, 'animation_data', None)
    return ad.action.fcurves if ad and ad.action else ()


def _handles(scene):
    # Preserve the roll velocity through the new head and tail. Select
    # transform and shader channels only, never touch visibility cuts.
    for obj in scene.objects:
        if obj.name.startswith('MO1_') and obj.name.endswith('.S2'):
            for fc in _curves(obj):
                if fc.data_path == 'rotation_quaternion':
                    fc.extrapolation = 'LINEAR'
                    fc.keyframe_points[0].handle_right_type = 'VECTOR'
                    fc.keyframe_points[0].handle_left_type = 'VECTOR'
                    fc.update()
        if obj.name.startswith('EARTH_E24.') or obj.name == 'BASE_LAMP_Sun':
            for fc in _curves(obj):
                if fc.data_path in ('location', 'rotation_quaternion'):
                    fc.extrapolation = 'LINEAR'
        if obj.name.startswith('LIFE_') and not obj.hide_render:
            keys = getattr(obj.data, 'shape_keys', None)
            for fc in _curves(keys):
                if fc.data_path != 'eval_time' or len(fc.keyframe_points) != 2:
                    continue
                first = fc.keyframe_points[0]
                if not (-7 <= first.co.x < 1):
                    continue
                # The first cloth sample is at -5. Spread its interval
                # over the extra handle, matching both value and velocity
                # at f1. Every in-shot sample stays on the original clock.
                v, speed = fc.evaluate(1), fc.evaluate(2) - fc.evaluate(1)
                first.co.x = -10.
                first.interpolation = 'BEZIER'
                first.handle_right_type = 'FREE'
                first.handle_right = (-10.+11./3., first.co.y + (v-first.co.y)*.19)
                enter = fc.keyframe_points.insert(1., v)
                enter.interpolation = 'LINEAR'
                enter.handle_left_type = 'FREE'
                enter.handle_left = (1.-11./3., v-speed*11./3.)
                fc.update()
    for material in bpy.data.materials:
        if material.name.startswith(('ECHO_EMIT_', 'EARTH_E24.', 'EARTH_EMIT_E24_')):
            for fc in _curves(material.node_tree):
                if fc.data_path.endswith('.default_value') and all(k.interpolation == 'LINEAR' for k in fc.keyframe_points):
                    fc.extrapolation = 'LINEAR'


def _aperture(pane):
    """Trace edge scatter and secondary paths on the original silica.

    Over the clean centre the incident radiance is zero except for the
    globe on transmission and the lamp housing on reflection. Separate
    those two paths so a rare bright return needn't fight the denoiser.
    The glass stays closed for rays from inside the cabin.
    """
    import bmesh
    core = pane.copy()
    core.name = pane.name + ' | Clear silica'
    core.data = pane.data.copy()
    core.visible_camera = False
    pane.users_collection[0].objects.link(core)
    for obj in (pane, core):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        discard = []
        for f in bm.faces:
            p = f.calc_center_median()
            clear = f.material_index == 0 and p.x*p.x + p.z*p.z < .084**2
            if clear == (obj == pane):
                discard.append(f)
        bmesh.ops.delete(bm, geom=discard, context='FACES')
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()


def _pupil(camera, sources):
    """The bundle of rays seeing the louvre via the three interfaces.

    Reflect the source bounds in each pane, then take the convex hull
    in direction space. Allow for the angular spread of the polish and
    finite entrance pupil. No texture or picture on the optical surfaces.
    """
    from mathutils.geometry import convex_hull_2d
    eye = camera.location
    points = []
    for ob in sources:
        if not ob.data.attributes.get('ECHO_Rake'):
            continue
        for corner in ob.bound_box:
            p = ob.matrix_world @ Vector(corner)
            for y in base.PANE_Y:
                dist = 2*y - p.y - eye.y
                v = Vector(((p.x-eye.x)/dist, (p.z-eye.z)/dist))
                for i in range(8):
                    a = radians(i*45.)
                    points.append(v + .005*Vector((cos(a),sin(a))))
    return [points[k] for k in convex_hull_2d(points)]


def _echo(camera):
    """Importance sample the three real reflections of the screw and slot.

    Each return intercepts the beam at its own depth. Weight by coating
    reflection times the intervening transmissions. Factor the common
    small throughput out at entry so all samples inside the louvre
    beam can see the hardware. The final ray behind it would hit vacuum.
    """
    import region_glass as glass
    col = bpy.data.collections.get('ECHO')
    panes = [bpy.data.objects.get('GLASS_Port.Pane %d'%j) for j in (1,2,3)]
    if not col or not all(panes) or not bpy.data.objects.get('EARTH_E24.Air'):
        return
    sources = [ob for ob in col.objects if ob.type == 'MESH' and not ob.hide_render]
    # A little further along the backwall, in reach of the narrow
    # polished acceptance angle of the screw head from this mount.
    for ob in sources:
        ob.location += Vector((-.013,0.,.018))
        if 'ECHO_phase_mm' in ob:
            ob['ECHO_phase_mm'] *= .49
    bpy.context.view_layer.update()
    beam = _pupil(camera, sources)
    eye = camera.location
    transit, weights = 1., []
    for n in glass.FRESNEL:
        f = ((n-1.)/(n+1.))**2
        weights.append(transit*f)
        transit *= 1.-f
    for i, pane in enumerate(panes):
        _aperture(pane)
        y = base.PANE_Y[i]
        path = 'ECHO_Return %d'% (i+1)
        mesh = bpy.data.meshes.new(path)
        verts = [(eye.x+(y-eye.y)*p.x, y, eye.z+(y-eye.y)*p.y) for p in beam]
        mesh.from_pydata(verts, [], [list(range(len(verts)))])
        mesh.update()
        ob = bpy.data.objects.new(path,mesh)
        col.objects.link(ob)
        # The original pane handles all paths after the first reflection.
        ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
        ob.visible_volume_scatter = ob.visible_transmission = False
        mat = pane.data.materials[0].copy()
        mat.name = path + ' | Reflected beam'
        mesh.materials.append(mat)
        nt = mat.node_tree
        mix = next(n for n in nt.nodes if n.type == 'MIX_SHADER')
        nt.links.remove(mix.inputs[0].links[0])
        mix.inputs[0].default_value = weights[i] / sum(weights[i:])
        if i == 0:
            # Attenuate both legs equally here so other equipment
            # seen in the same bundle does not get amplified either.
            for node in nt.nodes:
                if node.type == 'BSDF_TRANSPARENT' or node.name == 'GLASS_Return':
                    rgb = node.inputs['Color']
                    rgb.default_value = tuple(v*sum(weights) for v in rgb.default_value[:3]) + (1.,)
        # Retain a little more of the rolled lip in the first image.
        nt.nodes['GLASS_Clean polish'].inputs[0].default_value = (.0145,.026,.050)[i]
    for mat in bpy.data.materials:
        if not mat.name.startswith('ECHO_EMIT_'):
            continue
        nt = mat.node_tree
        screw = 'Screw' in mat.name
        if screw:
            sight = nt.nodes['Across polish'].outputs[0].links[0].to_node
            sight.inputs[1].default_value = -.142
            for fc in _curves(nt):
                for key in fc.keyframe_points:
                    key.co.x -= 7
                fc.update()
        # Light just reaches the shade after the page starts lifting.
        # The rake passes from the outer lip across to the screw.
        level = nt.nodes['Reflected radiance'].inputs[1]
        k = level.default_value
        ramp = ((-15,.08),(19,.12),(55,.22),(69,.91),(77,1.44),
                (87,1.31),(100,.41),(122,.09),(162,.06)) if screw else (
                (-15,.10),(22,.17),(43,.96),(58,2.22),(71,1.76),
                (86,.57),(111,.19),(128,.13),(163,.10))
        for frame, value in ramp:
            level.default_value = k*value
            level.keyframe_insert('default_value',frame=frame)
    _atmosphere(transit)


def _atmosphere(transit):
    """Apply silica throughput and resolve the blue slant path at dusk."""
    from region_earth import _Field
    s = _Field(bpy.data.objects['EARTH_E24.Air'])
    m = s.math
    geom = s.node('NewGeometry')
    N,V = geom.outputs['Normal'],geom.outputs['Incoming']
    sun = s.incidence('E24')
    view = s.v('DOT_PRODUCT',N,V)
    # The tangent to the surface lies at mu=.136 on the 60 km shell.
    # A thin line on the lit side, vanishing under the night horizon.
    limb = s.smooth(view,.14,.263,1.,0.)
    limb = m('MULTIPLY',limb,s.smooth(view,.02,.127))
    front = m('SUBTRACT',1.,geom.outputs['Backfacing'])
    day = m('MULTIPLY',front,s.smooth(sun,-.15,.38))
    limb = m('MULTIPLY',limb,day)
    sky = m('MULTIPLY',front,s.smooth(sun,-.243,.048))
    twilight = m('MULTIPLY', sky, s.smooth(sun,-.01,.21,1.,0.))
    twilight = m('MULTIPLY',twilight,s.smooth(view,.06,.23))
    em = next(n for n in s.nodes if n.type=='EMISSION')
    tr = next(n for n in s.nodes if n.type=='BSDF_TRANSPARENT')
    rgb = s.v('SCALE',s.source(em,'Color'),s.source(em,'Strength'))
    # A clearer view near normal incidence, with deeper water under
    # the broken banks and a stronger blue return at grazing angles.
    rgb = s.v('SCALE',rgb,s.smooth(view,.24,.86,1.09,.66))
    rgb = s.v('ADD',rgb,s.v('SCALE',(.035,.49,1.34),limb))
    rgb = s.v('ADD',rgb,s.v('SCALE',(.008,.018,.041),twilight))
    # Single pass through all three plane-parallel coatings. Fold
    # their tint into both the transmitted and scattered radiance.
    tint = tuple(transit * c**3 for c in (.992,.995,.998))
    s.put(tr,'Color',s.v('MULTIPLY',tint,s.source(tr,'Color')))
    s.put(em,'Color',s.v('MULTIPLY',tint,rgb))
    s.tree.links.remove(em.inputs['Strength'].links[0])
    em.inputs['Strength'].default_value = 1.
    s.layout()


def _poses(web):
    """Two uneven breaths in the loose tape. Units and material coordinates
    are region_life's. The pressed end takes a set after the long belly.
    """
    import numpy as np
    track = ((-35,-.46,-.88,.65,-19,-7),(-4,2.13,.17,-.19,7,3),
             (18,2.72,.87,-.83,22,14),(44,.32,.01,.76,4,-9),
             (69,-1.20,-1.08,.28,-30,-9),(86,-.71,-.38,-.62,-24,7),
             (102,.55,.33,-.35,6,17),(137,-3.69,-.25,.78,29,-4),
             (157,-3.98,-1.05,.13,15,-16),(191,.26,.07,-.48,-8,6),
             (241,1.84,.6,.81,-21,9))
    spine = web.Spine()
    # Two low creases left by the folds in the stowed length. Rotate
    # the links without stretching the material or moving the seat.
    t = spine.t[1:]
    fold = (.143*np.exp(-((t-.58)/.034)**2) -
            .108*np.exp(-((t-.635)/.041)**2) +
            .121*np.exp(-((t-.784)/.029)**2))
    x,y,z = spine.dt.T.copy()
    spine.dt[:,0] = x*np.cos(fold)-z*np.sin(fold)
    spine.dt[:,2] = z*np.cos(fold)+x*np.sin(fold)
    poses = [spine.pose(track,f) for f in
             range(1-web.BAKE_STEP,web.BAKE_LAST+1+web.BAKE_STEP,web.BAKE_STEP)]
    return spine.length, poses


def _tether():
    """Re-bake the Home shapes, including binding threads and frayed ends."""
    import region_life as web
    import numpy as np
    if not bpy.data.objects.get('LIFE_End.Home'):
        return
    length, poses = _poses(web)
    # Only coordinates are rebuilt. The original slots, UVs, materials
    # and absolute shape key clocks stay on the five existing parts.
    mesh = bpy.data.objects['LIFE_Tape.Home'].data
    from collections import defaultdict
    tape = web.Cloth(length,defaultdict(lambda:mesh.materials[0]))
    parts = (*tape.webbing(),tape.sewing(),tape.fibres(),tape.bindings())
    for part in parts:
        ob = bpy.data.objects['LIFE_'+part.name+'.Home']
        rest = np.asarray(part.points)
        if part.name == 'Caught fibres':
            # Open the pulled warp on the thumb side. Keep the first
            # pick trapped and allow the tapered filament to trail.
            for a,b,n,spring in part.free:
                rings = rest[a:b].reshape(-1,n,3)
                axis = rings.mean(axis=1,keepdims=True)
                rings[:] = axis + (rings-axis)*1.51 + (axis-axis[:1])*(.32,.85,.5)
        for j,key in enumerate(ob.data.shape_keys.key_blocks):
            local = part.trail(rest,length,poses[j],poses[j-1]) if j else rest
            p = web.coords(poses[j],length,local).astype('f').ravel()
            key.data.foreach_set('co',p)
            if not j:
                ob.data.vertices.foreach_set('co',p)
        ob.data.update()


def apply():
    scene = bpy.context.scene
    _mount(scene.camera, (-.083, -.686, .022), (.002, 0., -.002), stop=43., distance=2.65)
    _cabin()
    page = bpy.data.materials.get('LEAF_Working')
    if page:
        # A toothier stock. Keep the impression of the typebar on the
        # lit folds without lighting the broad left side of the board.
        nt = page.node_tree
        p = nt.nodes.get('Principled BSDF')
        pulp = p.inputs['Base Color'].links[0].from_node
        pulp.inputs[0].default_value = .385
        p.inputs['Normal'].links[0].from_node.inputs['Distance'].default_value = .000054
        ink = pulp.inputs[1].links[0].from_node.inputs[1].links[0].from_node
        ink.inputs[2].default_value = shared._rgba('222223')
        press = nt.nodes.new('ShaderNodeMath')
        press.operation = 'MULTIPLY'
        press.inputs[1].default_value = 1.22
        press.use_clamp = True
        press.location = ink.location + Vector((-185,-432))
        nt.links.new(ink.inputs[0].links[0].from_socket,press.inputs[0])
        nt.links.new(press.outputs[0],ink.inputs[0])
    _echo(scene.camera)
    _return()
    _lead(scene.camera)
    _tether()
    _handles(scene)
    samples = scene.cycles.samples
    filmlook.quality(scene, 'wide', threshold=.021)
    scene.cycles.samples = samples
    # Use the cabin look’s sampling floor. The high-variance reflected
    # lamp is sampled explicitly and no longer needs the higher floor.
    scene.cycles.adaptive_min_samples = 24
    veil = scene.node_tree.nodes.get('FILM_lens_scatter')
    if veil:
        veil.inputs['Strength'].default_value = .118
    filmlook.motion_blur(scene, shutter=.5)
