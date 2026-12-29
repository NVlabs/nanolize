"""G 59–60 | The second horizon.

A piece of the same turquoise sky in the lacquer. Sink from above the
stencil to the window sill and let the bank carry the return up the wing.
"""
from math import radians, cos, sin, tan
import bpy
from mathutils import Matrix, Vector
import base
import filmlook
import shared


# Camera on a moving head in aircraft space. Columns following time are
# offsets from the final entrance pupil, then aft, down and roll in degrees.
MOVE = (
    (-16, .784, .235, 1.092, 25.32,  9.38,  1.82),
    (  1, .738, .221, 1.042, 25.13,  9.24,  1.70),
    ( 25, .586, .185,  .817, 24.41,  8.87,  1.18),
    ( 46, .364, .112,  .601, 23.79,  8.44,   .57),
    ( 62, .316, .097,  .542, 23.68,  8.35,   .468),
    ( 77, .115, .040,  .222, 23.26,  7.87,   .180),
    ( 96,  0.,  0.,   0., base.MOUNT_AFT, base.MOUNT_DOWN, 0.),
    (112,  0.,  0.,   0., base.MOUNT_AFT, base.MOUNT_DOWN, 0.),
)


def _camera(cam):
    data = cam.data
    for block in (cam, data):
        block.animation_data_clear()
    cam.parent = base.jet()
    cam.matrix_parent_inverse = Matrix.Identity(4)
    cam.rotation_mode = 'XYZ'
    data.type, data.sensor_fit, data.sensor_width = 'PERSP', 'HORIZONTAL', 36.
    data.shift_x = data.shift_y = 0.
    data.lens = base.MOUNT_MM
    data.clip_start, data.clip_end = .008, 1200000.
    data.dof.focus_object = None
    data.dof.focus_distance = 8.05
    data.dof.aperture_blades = 8
    # The full depth of a landscape, from the registration out to infinity.
    filmlook.dof(cam, 'wide', fstop=11.)
    # Take up the small loss of scale as we draw inboard. Ease across
    # the beat at 56, holding the forward strokes of the stencil in focus.
    for f, mm in ((-14,45.73), (1,45.93), (26,47.21), (45,48.49), (62,48.68),
                  (78,49.53), (95,base.MOUNT_MM), (112,base.MOUNT_MM)):
        data.lens = mm
        data.keyframe_insert('lens', frame=f)
    data.animation_data.action.name = 'S5_Close on the reflection'
    _ease(data.animation_data.action)
    for f, dx, dy, dz, aft, down, roll in MOVE:
        a = radians(aft)
        cam.location = Vector(base.MOUNT) + Vector((dx, dy, dz))
        ray = Vector((sin(a), cos(a), -tan(radians(down))))
        axis = base.world(ray).to_track_quat('-Z', 'Y').to_matrix()
        local = base.R.transposed() @ axis @ Matrix.Rotation(radians(roll), 3, 'Z')
        cam.rotation_euler = local.to_euler('XYZ', cam.rotation_euler)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
    action = cam.animation_data.action
    action.name = 'S5_Over the starboard sill'
    _ease(action)


def _ease(action):
    for curve in action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = 'BEZIER'
            key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'


def _sky_light(receivers, name, area, color, specular):
    """The soft part of the southern opening and its grazing return."""
    name = 'S5_LAMP_' + name
    lamp = bpy.data.lights.new(name, 'AREA')
    obj = bpy.data.objects.new(name, lamp)
    base.collection('S5_Light').objects.link(obj)
    obj.light_linking.receiver_collection = receivers
    lamp.shape = 'RECTANGLE' if specular else 'ELLIPSE'
    lamp.size, lamp.size_y = area
    lamp.color = color
    lamp.volume_factor = lamp.transmission_factor = 0.
    obj.visible_volume_scatter = obj.visible_transmission = False
    lamp.cycles.max_bounces = 0
    obj.visible_glossy, obj.visible_diffuse = specular, not specular
    lamp.specular_factor, lamp.diffuse_factor = float(specular), float(not specular)
    return obj


def _aim(obj, source, target):
    obj.location = source
    obj.rotation_euler = (target - source).to_track_quat('-Z', 'Y').to_euler()


def _reflected_sky():
    group = bpy.data.collections.new('S5_Starboard')
    for ob in bpy.context.scene.objects:
        if ob.type == 'MESH' and ob.name.startswith(('INK_', 'SKIN_', 'G_001.Starboard.')):
            group.objects.link(ob)
    # Let the last blue fill outlast the narrow reflection on the ink.
    target = base.world((42.1, 8.2, -.70))
    scatter = _sky_light(group, 'Soft blue', (4.70,2.84), (.46,.73,1.), False)
    _aim(scatter, base.world((42.34,8.72,.65)), base.world((41.6,7.9,-.7)))
    sky = scatter.data
    for f,energy in ((-12,20.), (12,24.), (43,27.), (56,26.5),
                     (75,25.), (88,23.), (100,20.), (116,18.), (140,9.)):
        sky.energy = energy
        sky.keyframe_insert('energy', frame=f)
    sky.animation_data.action.name = 'S5_Blue off the stencil'
    _ease(sky.animation_data.action)
    # Cast the wide blue shoulder from the luminous, southern end of
    # the rim. The changing view carries it over the inspection plates.
    strip = _sky_light(group, 'Sky shoulder', (16.4,3.65), (.375,.725,1.), True)
    _aim(strip, target + shared._bearing(207.,4.2)*12., target)
    blue = strip.data
    for f, power in ((-18,21.), (18,26.), (49,23.), (71,27.5),
                     (94,21.), (116,26.), (148,23.)):
        blue.energy = power
        blue.keyframe_insert('energy', frame=f)
    _ease(blue.animation_data.action)
    blue.use_nodes = True
    tree = blue.node_tree
    uv = tree.nodes.new('ShaderNodeTexCoord')
    uv.location = (-715,0)
    radius = tree.nodes.new('ShaderNodeVectorMath')
    radius.operation = 'DISTANCE'
    radius.inputs[1].default_value = (.5,.5,0.)
    radius.location = (-465,0)
    tree.links.new(uv.outputs['UV'], radius.inputs[0])
    soft = tree.nodes.new('ShaderNodeMapRange')
    soft.location = (-225,0)
    soft.interpolation_type = 'SMOOTHERSTEP'
    soft.inputs['From Min'].default_value, soft.inputs['From Max'].default_value = .04,.5
    soft.inputs['To Min'].default_value, soft.inputs['To Max'].default_value = 1.,0.
    tree.links.new(radius.outputs['Value'], soft.inputs['Value'])
    tree.links.new(soft.outputs[0], tree.nodes['Emission'].inputs['Color'])
    _opening(group)


def _opening(group):
    """One clearer patch in the low dust. Only seen in the lacquer.

    The cream lies one degree above the dipped horizon. A lamp at 40 m
    subtends the angle of a narrow gap about 120 km away. The transverse
    component of the 2.6 km flight carries the opening just over one degree
    to the right. Bank puts the highlight by the small cover at bar 60.
    """
    ob = _sky_light(group, 'In the break', (3.6,.49), (1.,.896,.701), True)
    lamp = ob.data
    lamp.use_nodes = True
    tree = lamp.node_tree
    uv = tree.nodes.new('ShaderNodeTexCoord')
    uv.location = (-960,0)
    sep = tree.nodes.new('ShaderNodeSeparateXYZ')
    sep.location = (-765,0)
    tree.links.new(uv.outputs['UV'], sep.inputs[0])

    def profile(i, stops):
        node = tree.nodes.new('ShaderNodeValToRGB')
        node.location = (-555,160-i*330)
        node.label = ('Through the opening', 'Warm core')[i]
        tree.links.new(sep.outputs[i], node.inputs[0])
        ramp = node.color_ramp
        ramp.interpolation = 'B_SPLINE'
        for e in ramp.elements:
            e.color = (0.,0.,0.,1.)
        for x, y in stops:
            ramp.elements.new(x).color = (y,y,y,1.)
        return node.outputs[0]

    x = profile(0, ((.11,.10),(.32,.50),(.52,.93),(.62,1.),(.71,.76),(.78,.20),(.90,.18)))
    y = profile(1, ((.15,.023),(.38,.67),(.54,1.),(.72,.48),(.87,.068)))
    product = tree.nodes.new('ShaderNodeMath')
    product.location = (-225,0)
    product.operation = 'MULTIPLY'
    tree.links.new(x, product.inputs[0])
    tree.links.new(y, product.inputs[1])
    tree.links.new(product.outputs[0], tree.nodes['Emission'].inputs['Color'])
    aim = base.world(base.wing_point(41.7,9.34))
    for f, power in ((-18,19.),(1,40.),(30,45.),(56,90.),(76,35.),(96,1.),(116,26.),(143,12.)):
        direction = shared._bearing(212.32+.0116*(f-1), -3.18)
        _aim(ob, aim + direction*40., aim)
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('rotation_euler', frame=f)
        lamp.energy = power
        lamp.keyframe_insert('energy', frame=f)
    ob.animation_data.action.name = 'S5_Passing the break'
    lamp.animation_data.action.name = 'S5_Exposed at the bank'
    _ease(lamp.animation_data.action)
    for curve in ob.animation_data.action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = 'LINEAR'


def _rock(nodes):
    """Finer sampling of the same weathered scarps to the southwest."""
    import region_land as land
    size = land.WEST_SIZE
    try:
        land.WEST_SIZE = 1664
        west = land.western_field()
    finally:
        land.WEST_SIZE = size
    # Match LAND's edge contrast on the closer fields. This only alters
    # rock, alluvium and slope. The dust still screens distant detail.
    for layer, gain in zip(west,(.52,.80,.66)):
        layer[:] = land.sat(layer+gain*(layer-land.soften(land.soften(layer),2)))
    nodes['Far tributaries'].image = land.store_field(west,'S5 Western outcrops')


def _low_light():
    # Keep moving rock dimmer than the wing and its reflection.
    for m in bpy.data.materials:
        if not (m.use_nodes and m.users):
            continue
        nodes = m.node_tree.nodes
        if m.name.startswith('LAND_EMIT_') and 'Scatter gain' in nodes:
            nodes['Scatter gain'].outputs[0].default_value = 1.20
            if 'Far tributaries' in nodes:
                _rock(nodes)
            # Balance diffuse sky on the slopes against the light
            # suspended in dust. Keep both distance limits unchanged.
            if 'Horizon fill' in nodes and 'Horizon on broken faces' in nodes:
                nodes['Horizon fill'].inputs[3].default_value = .33
                nodes['Horizon fill'].inputs[4].default_value = 1.67
                relief = nodes['Horizon on broken faces']
                relief.inputs[3].default_value = .15
                relief.inputs[4].default_value = 2.15
            if 'Suspension' in nodes:
                nodes['Suspension'].inputs[4].default_value = .541
        if m.name.startswith('LIFE_EMIT_'):
            depth, light = {
                'Crest': (1.73,.79), 'Wisp': (1.77,.73),
                'Fetch': (1.47,1.46), 'Return': (1.59,1.40),
                'Fall': (1.22,1.17),
            }.get(m.name.removeprefix('LIFE_EMIT_'), (1.26,.87))
            # Light rakes the top of the low banks. Pivot the range at
            # half sky visibility and let the overhang stay in shadow.
            if 'Diffuse sky' in nodes:
                shade = nodes['Diffuse sky']
                shade.inputs[3].default_value = .42
                shade.inputs[4].default_value = 1.91
            # With the motion pass the nominal level is a single key.
            # Keep its noise modifier, amplitude and timing intact.
            ad = m.node_tree.animation_data
            for key, value in (('Opacity',depth),('Radiance',light)):
                if key not in nodes:
                    continue
                socket = nodes[key].outputs[0]
                curve = ad.action.fcurves.find(socket.path_from_id('default_value')) if ad and ad.action else None
                if curve is None:
                    socket.default_value = value
                elif len(curve.keyframe_points) == 1:
                    curve.keyframe_points[0].co.y = value
                    curve.update()


def _upper_air():
    # Soften the individual blue lobes above the stationary cream line.
    # Preserve the centre height and the shared Gain and Partial controls.
    n = base.air_mat().node_tree.nodes
    if 'Stratospheric falloff' in n:
        blue = n['Stratospheric falloff'].color_ramp
        blue.interpolation = 'B_SPLINE'
        for e in blue.elements:
            value = .925 + .31*(e.color[0]-1.)
            e.color = (value, value, value, 1.)
        # Leave the long absorbing paths down in the copper. Lose their
        # effect sooner with elevation, across the upper part of the blue.
        loss = n['Selective extinction'].inputs[0].links[0].from_node
        fall = loss.inputs[1].links[0].from_node
        fall.inputs[1].default_value = .052
        fall.inputs[2].default_value = .009
        # Let a denser fold in the middle of the dust veil soften both
        # horizons as it crosses the narrow opening. The sky shader's Drift
        # supplies parallax, the two adjacent stops control transmission.
        aerosol = n['Aerosol depth'].color_ramp
        # The right flank at 213.45 degrees and the left flank at 214.10.
        for idx, factor in ((6,1.),(7,.92)):
            e = aerosol.elements[idx]
            for f,d in ((-10,.13),(17,.19),(54,.04),(78,.17),(96,.32),(119,.16),(164,.12)):
                t = d*factor
                e.color = (t,t,t,1.)
                e.keyframe_insert('color',frame=f)


def _serviced_panels():
    """Retouch the installed pressure and scatter field in wing metres.

    The two slopes bend the reflected sky, the other channels are pigment
    and roughness. The same map is already read by the lettering and the
    paint under it. No extra shader texture, transparent geometry or lamp.
    """
    import numpy as np
    im = bpy.data.images.get('SF · Panel draw and polish')
    if not im:
        return
    from surface import _U, _V, _PPM, _ZERO
    width, height = im.size
    buf = np.empty((height,width,4), 'f')
    im.pixels.foreach_get(buf.ravel())
    u = _U+(np.arange(width,dtype='f')+.5)/_PPM
    v = _V+(np.arange(height,dtype='f')+.5)/_PPM
    i,j = np.searchsorted(u,(37.88,44.61))
    k,l = np.searchsorted(v,(3.46,11.61))
    field = buf[k:l,i:j]
    x,y = u[None,i:j],v[k:l,None]
    rng = np.random.default_rng(376)

    def ease(a):
        t = np.clip(a,0.,1.)
        return t*t*(3.-2.*t)

    def bell(a):
        return np.exp(-a*a)

    # Keep clear of the rolled leading edge, the cutouts and the hinges.
    edge = np.array([base.LE(float(q)) for q in y[:,0]],'f')[:,None]
    keep = ease((x-edge-.58)/.18)*ease((44.61-x)/.15)*ease((x-37.88)/.24)
    keep *= ease((y-3.46)/.23)*ease((11.61-y)/.28)
    shade = (field[:,:,2]-_ZERO)*.56
    rough = (field[:,:,3]-_ZERO)*(.26*.3)
    # The upper sheet draws in under the fasteners along either seam.
    # The wiped edge on one side sees cleaner light than the seal itself.
    draw = np.zeros_like(shade)
    for station, force in ((38.53,.67),(40.05,1.),(43.28,.86)):
        d = x-station
        pull = force*(.78+.33*np.cos(y*8.+station)+.22*np.sin(y*34.))
        draw -= pull*.245*bell(d/.032)
        shade -= pull*.136*bell((d-.012)/.027)
        rough += pull*.115*bell(d/.048)
    for station in (3.95,7.95,8.04,10.75):
        d = y-station
        pull = .68+.23*np.cos(x*12.+station)+.19*np.sin(x*24.)
        draw -= .115*pull*bell(d/.026)
        rough += .039*pull*bell(d/.034)

    # Local paint drag and a few crossed traces from the pad. Widths in
    # metres, with the run measured aft from its actual fastening.
    def window(cx,cy,rx,ry):
        a,b = np.searchsorted(x[0],(cx-rx,cx+rx))
        c,d = np.searchsorted(y[:,0],(cy-ry,cy+ry))
        return (slice(c,d),slice(a,b)),x[:,a:b]-cx,y[c:d]-cy

    def trace(cx,cy,run,w,side,dirt):
        sl,dx,dy = window(cx+.5*run,cy,.51*run,abs(side)+5*w)
        t = dx/run+.5
        q = (dy-side*t-.003*np.sin(5*t))/(w*(.71+.94*t))
        rub = ease(t*16.)*ease(1.-t)*bell(q)
        rub *= 1.+.24*np.sin(6*q+cx)+.12*np.sin(11*q+3*t)
        shade[sl] -= dirt*1.22*rub
        rough[sl] += dirt*.16*rub
        draw[sl] -= .044*dirt*rub

    for cy in (3.92,3.98,7.92,8.07):
        for m in range(119,155):
            cx = 19.31+m*.16
            if rng.random() < .35:
                trace(cx,cy,rng.uniform(.06,.28),.010,rng.uniform(-.021,.021),rng.uniform(.09,.32))
    for cy in (5.07,6.76,8.43,9.98):
        for m in range(19,25):
            cx = 20.30+m*.975
            if cx < base.LE(cy)+1.1:
                continue
            radius = .110 if m%3 else .147
            sl,dx,dy = window(cx,cy,.36,.36)
            r = np.hypot(dx,dy)-radius
            phi = np.arctan2(dy,dx)
            a = rng.uniform(-3.,3.)
            wipe = .53+.32*np.cos(phi+a)+.15*np.sin(3*phi+a)
            seat = bell((r-.008)/.020)*wipe
            disc = ease(-r/.014)
            age = rng.uniform(-.175,.10)
            shade[sl] += age*disc-.14*seat
            rough[sl] += .058*seat-.136*age*disc
            draw[sl] -= .135*seat
            # A broken crescent of cleaner film extending past the fitting.
            sweep = np.hypot(dx+.043*np.sin(a),dy-.039*np.cos(a))-radius
            fibres = .73+.17*np.sin(258.*sweep)+.10*np.sin(370.*sweep+a)
            buff = wipe*fibres*bell((sweep-.069)/.051)*ease(r/.033)
            shade[sl] += .172*buff
            rough[sl] -= .033*buff
            if m%3==0 or rng.random()<.57:
                ang = rng.uniform(-.75,.75)
                trace(cx+radius*cos(ang),cy+radius*sin(ang),rng.uniform(.24,.65),
                      rng.uniform(.012,.025),rng.uniform(-.032,.044),rng.uniform(.20,.39))

    # Local dull patches of old finish near the joins. They interrupt the
    # virtual horizon only as the specular angle passes through them.
    for cx,cy,w,h in ((39.36,7.96,.115,.68),(41.56,8.39,.125,.69),
                      (42.72,9.90,.18,.49),(40.15,9.31,.087,.67),
                      (41.36,9.58,.058,.47),(42.18,8.88,.17,.49)):
        sl,dx,dy = window(cx,cy,4*w,3*h)
        patch = bell((dx+.13*dy+.016*np.sin(dy*19))/w)*bell(dy/h)
        rough[sl] += .176*patch
        shade[sl] -= .089*patch
    # Unequal pressure in the last wiped passes. In the broader patches
    # the film breaks into small irregular flecks at the end of a stroke.
    def texture(dx,dy):
        a,b = (x-x[0,0])/dx,(y-y[0,0])/dy
        i,j = a.astype('i'),b.astype('i')
        du,dv = ease(a-i.astype('f')),ease(b-j.astype('f'))
        knots = rng.standard_normal((j.max()+2,i.max()+2),dtype='f')
        rows = (1.-du)*knots[:,i[0]]+du*knots[:,i[0]+1]
        return (1.-dv)*rows[j[:,0]]+dv*rows[j[:,0]+1]
    worn = .65*texture(.114,.086)+.64*texture(.045,.033)+.46*texture(.013,.012)
    scrub = texture(.193,.029)+.61*texture(.091,.012)
    passes = ease(.39+.33*texture(.51,.34))
    shade += (.049*worn+.026*scrub)*(.44+.84*passes)
    rough += (.009*worn+.006*scrub)*passes
    draw += .034*worn*passes
    # Sparse fractures in old paint and a cleaner oblique stroke beside them.
    for cx,cy,yaw in ((39.68,5.15,.26),(40.74,6.58,-.33),
                      (40.36,7.79,-.42),(41.08,8.44,.26),(38.97,6.62,.22)):
        sl,dx,dy = window(cx,cy,.44,.26)
        line = dy-dx*(yaw-.39*dx)
        for _ in range(8):
            t = (dx+rng.uniform(-.13,.13))/rng.uniform(.065,.27)
            v = line+rng.uniform(-.052,.052)+.01*t
            scuff = bell(t*1.3)*bell(v/rng.uniform(.005,.016))
            scuff *= ease(.57+.40*worn[sl])
            shade[sl] -= scuff*rng.uniform(-.20,.35)
            rough[sl] += scuff*.044
            draw[sl] -= scuff*.085
    dy,dx = np.gradient(draw)
    for n,slope in enumerate((dx,dy)):
        field[:,:,n] += keep*(.38*(field[:,:,n]-_ZERO)-slope*(_PPM*.001/.046))
    field[:,:,2] += keep*shade
    field[:,:,3] += keep*rough/.26
    np.clip(field,0.,1.,out=field)
    im.pixels.foreach_set(buf.ravel())
    im.update()
    im.pack()

    # A local loss of wax where the clear coat has dulled lets the
    # undertone through. The lacquer remains continuous over the stencil.
    from surface import Film
    for key in ('G_Enamel.INK','G_Enamel.SKIN','INK_Stencil'):
        m = bpy.data.materials.get(key)
        if m is None or 'SF · Film scatter' not in m.node_tree.nodes:
            continue
        p = next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        g = Film(m,p)
        wear = g.t.nodes['SF · Film scatter'].outputs[0]
        wax = g.mad(wear,-8.3,1.04,7,'S5 worn lacquer')
        wax.node.use_clamp = True
        g.put('Coat Weight',g.math('MULTIPLY',g.get('Coat Weight'),wax,8))
        if key!='INK_Stencil':
            tone = g.t.nodes['SF · Enamel age'].outputs[0]
            film = g.node('MixRGB',7,'S5 weathered clear coat')
            tint = g.bind(film,tone,(.81,.63,.39,1.),(1.,1.,1.,1.))
            g.put('Coat Tint',g.vec('MULTIPLY',g.get('Coat Tint'),tint,8))
        g.commit()


def apply():
    scene = bpy.context.scene
    _camera(scene.camera)
    _reflected_sky()
    _low_light()
    _upper_air()
    _serviced_panels()
    # Keep the scene exposure and calibrated rim through the cut to H.
    cap = scene.cycles.samples
    filmlook.quality(scene, 'medium', threshold=.030)
    scene.cycles.samples = cap
    filmlook.motion_blur(scene)
    scene.frame_set(scene.frame_current, subframe=scene.frame_subframe)
