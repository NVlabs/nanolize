"""Bar 18. Follow the shoulder as it briefly turns into a cloud."""
import bpy
import base
import shared
import cams_c1 as optics
import craft
import filmlook

# The 135 mm taking lens looks into the ground telescope. These marks
# follow the 73.1 m shoulder, in % from the left and top of the wide gate.
POWER = 19.9
STOP = 8.
TRACK = (
    (-10, 48.05, 35.8), (1, 50.0, 34.42), (12, 52.61, 33.44),
    (19, 52.75, 35.04), (30, 55.65, 33.93), (36, 56.32, 33.71),
    (41, 56.52, 33.76), (51, 58.77, 31.26), (59, 58.94, 33.07),
    (66, 60.13, 32.36), (74, 62.21, 30.16), (81, 63.15, 31.03),
)


def _track(cam):
    cam.animation_data_clear()
    data = cam.data
    data.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    optics._glass(data, POWER, STOP)
    # Pick up the stack a little farther across the gate. Leave room
    # for the tip to rise during the two tracking corrections.
    head = optics._head([(f, x + 1.65 - .023*f, y + .90) for f,x,y in TRACK])
    for f, _ in base.samples('S3', pre=9, post=9):
        eye = base.camera_at('S3', f)
        axis = base.axis('S3', f)
        cam.location = eye
        ray = (axis * base.MIST_Z - eye).normalized()
        cam.rotation_quaternion = optics._level(ray, *head(f), POWER)
        data.dof.focus_distance = (axis * 62. - eye).length
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
        data.keyframe_insert('dof.focus_distance', frame=f)
    for ob in (cam, data):
        for curve in craft.curves(ob):
            for k in curve.keyframe_points:
                k.interpolation = 'LINEAR'
    filmlook.dof(cam, 'close', fstop=STOP)


def _sunlight(sc):
    sc.view_settings.exposure -= .06
    sky = base.sky()
    if sky and sky.get('sun'):
        sky['sun'].data.exposure += .78
    warm = bpy.data.lights.get('LOOK_F1')
    if warm:
        warm.exposure += .12
    if sc.node_tree:
        air = sc.node_tree.nodes.get('LOOK_Air')
        if air:
            air.inputs[0].default_value *= .70
        glare = sc.node_tree.nodes.get('LOOK_Print.Veil')
        if glare:
            glare.inputs['Size'].default_value = .63
            glare.inputs['Strength'].default_value *= .75
            glare.inputs['Tint'].default_value = (1., .713, .263, 1.)
    if sc.world and sc.world.node_tree:
        nt = sc.world.node_tree
        lift = nt.nodes.get('LOOK_Atlantic')
        if lift:
            lift.inputs[1].default_value *= .76
        blue = nt.nodes.get('LOOK_Elevation')
        if blue:
            # The head pans through the last bright part of the high veil.
            # Filter only the existing photographed sky, by elevation, with
            # no exposure change on the ship or either kind of vapour.
            for socket, value in zip(list(blue.inputs)[1:5], (.586, .643, 1.054, .458)):
                socket.default_value = value

    if sc.node_tree:
        fall = sc.node_tree.nodes.get('LOOK_Print.FILM_lens_fall')
        if fall:
            fall.inputs[1].default_value = -.33
        grain = sc.node_tree.nodes.get('LOOK_Print.FILM_lens_grain')
        if grain:
            grain.inputs[0].default_value = .75


def _range(n, start, end, low, high):
    for i, value in enumerate((start, end, low, high), 1):
        n.inputs[i].default_value = value


def _water():
    """Retain the 18-source VDB and the shared Mach gate. At Mach one
    the condensed layer is thinner than the turbulent wake.
    """
    mat = bpy.data.materials.get('COLLAR_Mist.mach')
    if not mat:
        return
    nt = mat.node_tree
    p = {n.label:n for n in nt.nodes if n.label}
    # Stretch the slipstream around the fixed 73.1 m source station.
    volume = next(o for o in bpy.data.objects if o.type == 'VOLUME'
                  and o.active_material == mat)
    flow = volume.parent
    stretch = 1.29
    flow.scale.z *= stretch
    flow.location.z = (1.-flow.scale.z)*base.MIST_Z
    # Advection, including shutter motion, stays with the water. Keep
    # the leading edge brief, then allow the detached spray to linger.
    for curve in craft.curves(nt):
        if 'Travel along slipstream' in curve.data_path:
            for k in curve.keyframe_points:
                k.co.y *= stretch
            curve.update()
        elif 'Liquid fraction' in curve.data_path:
            for k in curve.keyframe_points:
                k.co.y *= shared._interp(((23.,1.), (29.,.67), (36.,.43),
                                           (41.,.61), (47.,.84), (53.,.96)),k.co.x)
            curve.update()
    # Resolve the wet/dry boundaries across the flow at a smaller
    # spacing. The longitudinal gradient follows the same injected mass.
    fibres = p['Moisture in shear layers']
    fibres.inputs['Scale'].default_value = 3.30
    along = fibres.inputs['Vector'].links[0].from_node.inputs[2].links[0].from_node
    along.inputs[1].default_value = -.64
    along.inputs[2].links[0].from_node.inputs[1].default_value = .074
    _range(p['Cold filaments'], .348, .652, -.87, .87)
    # Use a straighter expansion wave. Hold the sharpest change close to
    # the taper and let the grid define the outside edge of the sheet.
    # z = b*r^2 + a*r, normal evaluated with dz/dr = 2*b*r+a.
    def source(node, index):
        return node.inputs[index].links[0].from_node
    distance = source(p['Wake in cool air'], 0)
    curvature = source(source(distance, 1), 1)
    normal = source(p['Cold air'], 0)
    slope = source(source(source(normal, 1), 0), 0)
    for term, coefficient in ((curvature, .079), (slope, 2*.079)):
        term.inputs[1].default_value = coefficient
        term.inputs[2].default_value = .945
    # Dry slots open between the wetter regions, including the flank
    # in direct sun. Keep the onset and last peel channels unchanged.
    ring = p['Uneven drying around the shoulder'].color_ramp
    patches = {0:.40, 20:.98, 53:.05, 168:1., 186:.66, 195:.27,
               220:.93, 248:.25, 271:.79, 286:.63, 293:.83, 318:.04,
               330:.98, 341:.07, 360:.40}
    for knot in ring.elements:
        az = round(knot.position * 360)
        if az in patches:
            knot.color[0] = patches[az]
    _range(p['Cold air'], .033, .565, 30., 0.)
    _range(p['Clear of wall'], 4.28, 5.64, 0., 1.)
    _range(p['Breaking wave'], 7.95, 11.45, 1., .046)
    _range(p['Dew point'], -.066, .078, .002, 1.)
    _range(p['Cloud folds'], .37, .89, .012, 2.08)
    _range(p['Wake in cool air'], 1.2, 11.2, .96, .46)
    _range(p['Entrained dry air'], 6.45, 17.3, 1., .18)
    _range(p['Droplet growth'], .18, 1.65, .25, .651)
    _range(p['Uneven stripping'], 2.8, 11., .26, 1.)
    print('S3 water at', flow.name, 'axial scale', flow.scale.z)


def _skin():
    """Separate neighbouring enamel batches. Scour the S-IC frost from
    its perimeter inward. Preserve the shared shedding and flag coverage.
    """
    import numpy as np
    enamel = bpy.data.materials.get('SHIP_V.Enamel')
    if enamel:
        for n in enamel.node_tree.nodes:
            if n.label == 'Enamel and binder':
                n.inputs[1].default_value = (.168,.144,.108)
            if n.type == 'BUMP' and n.inputs['Height'].is_linked:
                if n.inputs['Height'].links[0].from_node.label == 'Pressed sheet':
                    n.inputs['Distance'].default_value = .015
    ice = bpy.data.objects.get('SHIP_V.SIC.Ice')
    if not ice or not ice.data.shape_keys:
        return
    # A few larger wind cuts in the old crust. Fade all axial displacement
    # over the outer two metres and keep the new edge inside the old one.
    keys = ice.data.shape_keys
    rng = np.random.default_rng(50673)
    verts = np.empty((len(ice.data.vertices),3),dtype=np.float32)
    keys.key_blocks[0].data.foreach_get('co',verts.ravel())
    u = np.arctan2(verts[:,1], verts[:,0])/(2.*np.pi) % 1.
    lo,hi = base.FROST[0]
    delta = np.zeros_like(u)
    for sign, edge in ((1,lo),(-1,hi)):
        damage = np.zeros_like(u)
        for count, metres in ((18,.35),(49,.142),(119,.063)):
            gaps = rng.uniform(.0,1.,count)**2.65
            damage += metres*np.interp(u*count,np.arange(count+1),np.r_[gaps,gaps[0]])
        reach = np.clip(1.-sign*(verts[:,2]-edge)/2.15,0.,1.)
        delta += sign*damage*reach*reach
    for key in keys.key_blocks:
        key.data.foreach_get('co',verts.ravel())
        verts[:,2] += delta
        key.data.foreach_set('co',verts.ravel())
    ice.data.update()
    print('S3 frost receded (m)', -delta.min(), delta.max())


def _cirrus():
    """Lay the two existing ice fields across the track at different
    bearings. Preserve their ENU wind, internal shear and solar response.
    Coordinates below are right and forward of the 10.5 km cloud mark.
    """
    from mathutils import Vector
    import math
    sid = 'S3'
    ref, u, v, h = base.CLOUD_MARKS['VEIL'][sid][0]
    sight = base.sightline(sid,ref,u,v,h) + base.origin(sid) - base.station(sid,ref)
    right = Vector((sight.y,-sight.x,0.)).normalized()
    forward = Vector((-right.y,right.x,0.))
    # Map the curled tip of each patch to a break on either side
    # of the rising vehicle. Their parent is air, never the camera.
    for suffix, x, y, turn, size, depth in (
        ('Fringe', 48., -54., -.635, (1.24,.92,1.), .049),
        ('Fringe_Fall', -61., -154., math.pi-.46, (1.58,.73,1.), .092),
    ):
        ob = bpy.data.objects.get('VEIL_S3_'+suffix)
        if not ob:
            continue
        ob.rotation_euler.z = turn
        ob.scale = size
        tip = -16.*right + 263.*forward
        offset = x*right + y*forward - ob.rotation_euler.to_matrix() @ Vector(
            tuple(a*b for a,b in zip(size,tip)))
        for curve in craft.curves(ob):
            if curve.data_path == 'location':
                for k in curve.keyframe_points:
                    k.co.y += offset[curve.array_index]
                curve.update()
        nt = ob.active_material.node_tree
        nt.nodes['Optical depth'].inputs[1].default_value = -depth
        nt.nodes['Cloud ripples'].inputs['Distortion'].default_value = 1.52
        nt.nodes['Sheared crystals'].inputs['Distortion'].default_value = 1.22
        _range(nt.nodes['Relative concentration'], .564, 1.038, .055, 1.94)
        for owner in (ob, nt, ob.data.shape_keys):
            for curve in craft.curves(owner):
                curve.extrapolation = 'LINEAR'


def _exits():
    """Expose the shadow under each metal lip before the whiteout."""
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        nodes = m.node_tree.nodes
        labels = {n.label:n for n in nodes if n.label}
        if m.name.startswith('CORE_EMIT_S3_'):
            m.cycles.volume_step_rate = 1.5
        if m.name.startswith('CORE_EMIT_S3_Lip'):
            labels['Radial distribution'].inputs[1].default_value = 2.16
            for c in craft.curves(m.node_tree):
                if 'Divergence' in c.data_path:
                    for k in c.keyframe_points:
                        k.co.y *= .62
                    c.update()
        elif m.name == 'CORE_EMIT_S3_Lance':
            _range(labels['Confluence of five hot jets'], 2.12, 6.95, 0., 1.)
        elif m.name.startswith('BAND_EMIT_S3'):
            _range(labels['Film depletion'], base.DARK-.19, base.DARK+1.43, 1., .008)
            emission = next(n for n in nodes if n.type == 'EMISSION')
            nt = m.node_tree
            trim = nt.nodes.new('ShaderNodeMath')
            trim.label = 'Turbine gas radiance'
            trim.location = emission.location.x - 170, emission.location.y - 185
            trim.operation = 'MULTIPLY'
            trim.inputs[1].default_value = .49
            nt.links.new(emission.inputs[1].links[0].from_socket,trim.inputs[0])
            nt.links.new(trim.outputs[0], emission.inputs[1])
        elif m.name.startswith('JET_EMIT_S3'):
            _range(labels['Emerging from turbine gas'], -14.65, -5.56, 1., .018)
    # Beyond the cooling film the projected hot mantle is very bright
    # and fast. Integrate it more coarsely than the 25 cm exit grids.
    for ob in bpy.data.objects:
        if ob.type == 'VOLUME' and ob.name.startswith('JET_EMIT_S3.VDB_'):
            ob.data.render.step_size = 1.12


def _gas_handles(sc):
    """Continue the two steady exhaust simulations in the edit handles.

    Local visibility is baked one volume per frame. Use another eight
    consecutive states of the same turbulent flow outside each cut. Keep
    the existing sub-frame convection at the shutter. No retiming of the
    70 in-shot states, no extra volumes, no extension of the Mach event.
    """
    count = base.N['S3']
    for ob in sc.objects:
        if ob.type != 'VOLUME' or not ob.name.startswith(('BAND_', 'JET_')):
            continue
        curves = craft.curves(ob)
        vis = next((c for c in curves if c.data_path == 'hide_render'), None)
        if not vis:
            continue
        ons = [round(k.co.x) for k in vis.keyframe_points if k.co.y < .5]
        if len(ons) != 1 or not 1 <= ons[0] <= count:
            continue
        f = ons[0]
        offset = count if f <= 9 else -count if f > count - 9 else 0
        if not offset:
            continue
        for c in curves:
            if c.data_path not in {'hide_render', 'hide_viewport', 'location'}:
                continue
            # Record all values before inserting into the array of keys.
            src = [(k.co.x, k.co.y, k.interpolation) for k in c.keyframe_points]
            for x, y, mode in src:
                key = c.keyframe_points.insert(x + offset, y)
                key.interpolation = mode
            c.update()


def _continue(sc):
    """Let the pressure and optical trends continue into the handles.
    Cycle only the hot gas fluctuations. Keep the in-shot keys intact.
    """
    def extend(c):
        pts = c.keyframe_points
        if len(pts) < 2 or c.modifiers:
            return
        for edge, neighbour, t in ((0, 1, -8), (-1, -2, 79)):
            x, y = pts[edge].co
            u, v = pts[neighbour].co
            if (t-x)*(u-x) < 0:
                pts.insert(t, y + (t-x)*(v-y)/(u-x))

    for ob in sc.objects:
        if ob.name.startswith(('JET_EMIT_S3.', 'CORE_S3.')) and ob.type != 'VOLUME':
            for c in craft.curves(ob):
                if c.data_path == 'scale':
                    extend(c)
    for mat in bpy.data.materials:
        if not (mat.name.startswith(('BAND_', 'CORE_EMIT_S3_')) and mat.node_tree):
            continue
        for c in craft.curves(mat.node_tree):
            if 'BAND_DischargeFrame' in c.data_path or 'Thrust' in c.data_path:
                extend(c)
            elif mat.name.endswith('Lance') and 'color_ramp' not in c.data_path:
                extend(c)
            elif mat.name.startswith('CORE_EMIT_S3_') and not c.modifiers:
                c.modifiers.new('CYCLES')
    if sc.node_tree:
        for c in craft.curves(sc.node_tree):
            if 'LOOK_Seeing' in c.data_path:
                extend(c)


def _near(sc):
    """Lowest fragments of sheared water beyond the ground telescope."""
    from mathutils import Vector

    # Two linked volumes about 1.2 km from the lens. Keep only a thread
    # in the left margin, with the high, faster LIFE pass to the right.
    # Use individual material slots to sample their transport locally.
    scraps = (
        ('Shred', 'Opening_curl', 1, .423, .38, (.218, .151, .152), 2.84, .0059),
        ('Filament', 'Trailing_thread', 70, .317, .214, (.28, .17, .16), -.078, .0065),
    )
    for name, field, f, u, v, scale, angle, tau in scraps:
        src = bpy.data.objects.get('LIFE_S3_' + field)
        if not (src and src.type == 'VOLUME' and src.active_material):
            continue
        source = src.active_material
        if not source.node_tree or 'Local extinction' not in source.node_tree.nodes:
            continue
        ob = bpy.data.objects.new('S3_' + name, src.data)
        sc.collection.objects.link(ob)
        ob.material_slots[0].link = 'OBJECT'
        m = source.copy()
        m.name = ob.name + '_Water'
        ob.material_slots[0].material = m
        m.node_tree.nodes['Local extinction'].inputs[1].default_value = tau
        # Material copies can share an action with the original water.
        # Give the near droplets their own crossing time.
        anim = m.node_tree.animation_data
        if anim and anim.action:
            anim.action = anim.action.copy()
            anim.action.name = m.name + '_Drift'
        for curve in craft.curves(m.node_tree):
            for k in curve.keyframe_points:
                k.co.x += f - src.get('crossing', f)
            curve.update()
        ob.parent = base.air('S3')
        ob.scale = scale
        ob.rotation_euler.z = angle
        elev = base.LOW_MSL + (6. if f == 1 else 14.)
        anchor = base.sightline('S3', f, u, v, elev)
        for k in (-8, 79):
            ob.location = anchor + Vector(base.WIND) * ((k-f) / base.FPS)
            ob.keyframe_insert('location', frame=k)
        for c in craft.curves(ob):
            for key in c.keyframe_points:
                key.interpolation = 'LINEAR'


def _handles(sc):
    """Continue the original ENU and attitude samples beyond the take."""
    air, flight, body = base.air('S3'), base.flight('S3'), base.body('S3')
    ship = sc.get('D_stack')
    sun = base.sky()
    for f, t in base.samples('S3', pre=9, post=9):
        if 0 <= f <= base.N['S3'] + 1:
            continue
        if f > base.N['S3'] + 3:
            dist = base.travel('S3', f)
            air.location = -dist
            flight.location = dist
            body.rotation_euler = shared.attitude(t)
            air.keyframe_insert('location', frame=f)
            flight.keyframe_insert('location', frame=f)
            body.keyframe_insert('rotation_euler', frame=f)
        if ship and f > base.N['S3'] + 2:
            shared.set_stack(ship, t, f, flight=True)
        if sun and sun.get('sun'):
            shared.set_flight_sky(sun, t, f)
    _gas_handles(sc)
    _continue(sc)


def apply():
    sc = bpy.context.scene
    _handles(sc)
    _track(sc.camera)
    _sunlight(sc)
    _water()
    _skin()
    _cirrus()
    _exits()
    _near(sc)
    filmlook.motion_blur(sc, shutter=.5)
    samples = sc.cycles.samples
    filmlook.quality(sc, 'close')
    sc.cycles.samples = samples
    # The overlapping volumes dominate the cost of this long-lens view.
    # Keep the original grids, scatter bounces and full shutter.
    sc.cycles.volume_step_rate = 1.34
    sc.cycles.transparent_max_bounces = max(24, sc.cycles.transparent_max_bounces)
    sc.frame_set(1)
