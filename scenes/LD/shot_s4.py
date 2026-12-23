"""The opening jet, D212–281. Ground tracking telescope south of the flight."""
import math

import bpy
from mathutils import Vector

import base as b
import craft
import filmlook

SID = 'S4'
FOCAL = 2600.
# x,y of the five exits in percent of the full aperture. The support
# points beyond the gate belong to the same continuous pan.
MARKS = (
    (-22, 56.55, 46.6), (-12, 57.65, 43.9),
    (1, 59.5, 42.1), (17, 62.85, 37.3),
    (25, 62.25, 38.9), (35, 64.0, 37.15),
    (40, 64.25, 36.95), (51, 66.2, 34.0),
    (61, 65.65, 36.25), (64, 65.72, 36.3),
    (75, 67.85, 33.3), (84, 68.9, 32.95), (97, 68.3, 34.5),
)


def _place(f):
    # Cubic Hermite with time-weighted slopes. Both axes have velocity
    # across both cuts. Let the fourth beat start a correction.
    for i in range(1, len(MARKS)-2):
        p, a, z, n = MARKS[i-1:i+3]
        if f <= z[0]:
            dt = z[0]-a[0]
            u = (f-a[0])/dt
            w = u*u*(3.-2.*u)
            return tuple(.01*((1.-w)*a[k]+w*z[k] + u*(1.-u)*dt * (
                (1.-u)*(z[k]-p[k])/(z[0]-p[0]) - u*(n[k]-a[k])/(n[0]-a[0])
            )) for k in (1, 2))


def _aim(eye, f):
    """Solve for the level horizon bearing and elevation on a fixed mount."""
    # Inertia of the tracking head rounds off a change of direction.
    xy = [_place(i) for i in range(f-4,f+5)]
    x, y = (sum(v*w for v,w in zip(row,(1,2,4,6,7,6,4,2,1)))/33.
            for row in zip(*xy))
    # Hold the exits a little nearer the centre as the frame opens up.
    dx = (x-.532)*b.GATE/FOCAL
    dy = (.480-y)*b.GATE*9./16./FOCAL
    d = -eye.normalized()
    # Invert the off-axis projection of the centre exit. World Z remains vertical.
    tilt = math.asin(d.z*math.sqrt((1.+dx*dx+dy*dy)/(1.+dy*dy))) - math.atan(dy)
    az = math.atan2(d.x, d.y)-math.atan2(dx, math.cos(tilt)-dy*math.sin(tilt))
    return Vector((math.cos(tilt)*math.sin(az), math.cos(tilt)*math.cos(az),
                   math.sin(tilt))).to_track_quat('-Z','Y')


def _telescope(sc):
    cam = sc.camera
    lens = cam.data
    cam.animation_data_clear()
    lens.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = b.GATE
    lens.lens = FOCAL
    lens.shift_x = lens.shift_y = 0.
    lens.dof.focus_object = None
    lens.dof.aperture_blades = 9
    for f,t in b.samples(SID, pre=9, post=9):
        eye = b.camera_at(SID,f)
        cam.location = eye
        q = _aim(eye, f)
        cam.rotation_quaternion = q
        # Range to the interstage, resolved along the optical axis.
        lens.dof.focus_distance = (b.axis(SID, f)*45.-eye).dot(q @ Vector((0.,0.,-1.)))
        cam.keyframe_insert(data_path='location', frame=f)
        cam.keyframe_insert(data_path='rotation_quaternion', frame=f)
        lens.keyframe_insert(data_path='dof.focus_distance', frame=f)
    for ob in (cam, lens):
        for fc in craft.curves(ob):
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'
    filmlook.dof(cam, 'medium', fstop=8.)


def _glint(sc):
    # The low broad specular return from the sunlit Atlantic. The only
    # collimated source is still the ENE Sun in flight_sky.
    sun = bpy.data.objects.get('D_Daylight.Sun')
    if sun is None:
        return
    distance = 27800.
    d = sun.rotation_quaternion @ Vector((0., 0., 1.))
    d.z *= -1.
    data = bpy.data.lights.new('S4_Atlantic return', 'AREA')
    data.shape = 'DISK'
    data.size = distance * .70
    data.energy = distance**2 * 1.41
    data.color = (.965,.939,.882)
    data.cycles.max_bounces = 1
    data.volume_factor = 0.
    ob = bpy.data.objects.new(data.name, data)
    sc.collection.objects.link(ob)
    ob.location = d * distance
    ob.rotation_euler = (-d).to_track_quat('-Z','Y').to_euler()


def _power(tree, gain, label, trim, use_input=False):
    """Apply a smooth radiance falloff on a coordinate from the simulation."""
    channel = next((n for n in tree.nodes if n.label == label), None)
    if channel is None or not gain.inputs[0].is_linked:
        return
    if use_input:
        if not channel.inputs[0].is_linked:
            return
        signal = channel.inputs[0].links[0].from_socket
    else:
        signal = channel.outputs[0]
    ramp = tree.nodes.new('ShaderNodeMapRange')
    ramp.name = 'S4_' + label
    ramp.interpolation_type = 'SMOOTHERSTEP'
    ramp.location = (gain.location.x - 470., gain.location.y - 220.)
    tree.links.new(signal, ramp.inputs[0])
    for i, v in enumerate(trim, 1):
        ramp.inputs[i].default_value = v
    factor = tree.nodes.new('ShaderNodeMath')
    factor.operation = 'MULTIPLY'
    factor.name = 'S4_Light loss'
    factor.location = (gain.location.x - 205., gain.location.y - 160.)
    tree.links.new(gain.inputs[0].links[0].from_socket, factor.inputs[0])
    tree.links.new(ramp.outputs[0], factor.inputs[1])
    tree.links.new(factor.outputs[0], gain.inputs[0])
    return ramp


def _level(socket, marks, relative=False):
    if socket.is_linked:
        return
    old = socket.default_value if relative else 1.
    for f, gain in marks:
        socket.default_value = old * gain
        socket.keyframe_insert('default_value', frame=f)


def _channel(nt, label):
    return next(n for n in nt.nodes if n.label == label)


def _merge(nt, gain):
    # Carry the four outboard streams through the confluence, in
    # coordinates displaced by the two travelling pressure fronts.
    # Nearest outboard in each quadrant. Both transverse axes share
    # the changing hot radius and the cooling history of the lance.
    def calc(op, *values):
        n = nt.nodes.new('ShaderNodeMath')
        n.operation = op
        for v, q in zip(values, n.inputs):
            if isinstance(v, float):
                q.default_value = v
            else:
                nt.links.new(v, q)
        return n.outputs[0]

    _channel(nt, 'Confluence of five hot jets').inputs[2].default_value = 8.45
    front = _channel(nt, 'Receding axial burn')
    front.inputs[1].default_value = .105
    front.inputs[2].default_value = .453
    radius = _channel(nt, 'Radius / local hot radius').inputs[1].links[0].from_socket
    fold = _channel(nt, 'Valleys between outboards').inputs[0].links[0].from_node
    # Open into the fan progressively. The two opposite sides don't
    # reach the same mixing temperature at the same instant.
    x = fold.inputs[0].links[0].from_node.inputs[0].links[0].from_socket
    u = calc('DIVIDE', x, radius)
    side = calc('MULTIPLY_ADD', u, .84, .5)
    side.node.use_clamp = True
    warm = nt.nodes['Transport'].outputs['Alpha']
    over = calc('ADD', warm, -.5)
    sweep = calc('MULTIPLY', over, calc('ADD', side, -.46))
    phase = calc('MULTIPLY_ADD', sweep, -.258, -.367)
    release = nt.nodes.new('ShaderNodeMapRange')
    release.label = 'S4  •  Expansion at altitude'
    release.interpolation_type = 'SMOOTHSTEP'
    nt.links.new(_channel(nt, 'Metres aft').outputs[0], release.inputs[0])
    for k,v in enumerate((17., 126., 0., -.139),1):
        release.inputs[k].default_value = v
    dx = calc('ADD', calc('ABSOLUTE',u), calc('ADD', phase, release.outputs[0]))
    dy = calc('ADD', calc('DIVIDE', fold.inputs[1].links[0].from_socket, radius), -.387)
    distance2 = calc('MULTIPLY_ADD', dx, dx, calc('MULTIPLY', dy, dy))
    profile = calc('EXPONENT', calc('MULTIPLY', distance2, -28.))
    # The shorter fluctuations of pressure near the jackets redistribute
    # light across each moving lobe as the surrounding air is entrained.
    pressure = nt.nodes['Pressure at confluence'].outputs[0]
    mix = calc('MULTIPLY_ADD', pressure, 10.2, -2.16)
    strength = calc('MAXIMUM', .36, calc('MULTIPLY_ADD', sweep, 10.7, mix))
    heat = calc('MULTIPLY_ADD', profile, strength, .142)
    heat.node.label = 'S4  •  Outboard mixing'
    _level(heat.node.inputs[2], [(-9,.43), (20,.227), (36,.128), (64,.057), (80,.037)])
    thrust = nt.nodes['Thrust'].inputs[0]
    nt.links.new(calc('MULTIPLY', thrust.links[0].from_socket, heat), thrust)
    _power(nt, gain, 'Radius / local hot radius', (.47, 1., 1., .036))
    # Leave white in the hottest gas. The cooler centre loses heat
    # ahead of the contact layer as the surrounding pressure drops.
    _level(gain.inputs[1], [(-9,.645), (19,.51), (36,.404), (62,.332), (80,.236)])
    # Let the unconstrained shoulder open over a longer interval.
    for fc in craft.curves(nt):
        if 'Length of opening' in fc.data_path:
            for k in fc.keyframe_points:
                k.co.y *= 1.24
            fc.update()


def _streamlines(nt):
    # Three axial scales in the existing co-moving pressure fields.
    # Shorter shear folds bend across the flow without smearing the
    # longer crests. Each continues to travel at its own gas velocity.
    for name, factor in (('Pressure crest', 1.62), ('Side pressure', 2.87),
                         ('Shearing streaks', 3.44)):
        noise = nt.nodes[name]
        xyz = noise.inputs['Vector'].links[0].from_node
        z = xyz.inputs[2].links[0].from_node
        z.inputs[1].default_value *= factor
    grain = nt.nodes['Noise Texture']
    mapping = grain.inputs['Vector'].links[0].from_node
    mapping.inputs['Scale'].default_value = (1.09, .88, 3.72)
    # Use the same rolls for transverse motion of the pressure maxima
    # and their luminous boundaries. Leave the lobe centres untouched.
    for name in ('Side pressure', 'Shearing streaks'):
        zero = nt.nodes[name].outputs[0].links[0].to_node
        for link in zero.outputs[0].links:
            n = link.to_node
            if n.type == 'MATH' and n.operation in ('MULTIPLY', 'MULTIPLY_ADD'):
                w = n.inputs[1]
                if not w.is_linked and abs(w.default_value) < 1.:
                    w.default_value *= 1.39
    nt.nodes['Shear scallops'].inputs[4].default_value = 1.42
    heat = nt.nodes['Unequal hot margins']
    heat.inputs[1].default_value = -.14
    heat.inputs[2].default_value = .17
    heat.inputs[3].default_value = .08
    heat.inputs[4].default_value = 2.43
    cool = nt.nodes['Cooling from the lance']
    cool.inputs[2].default_value = (1., .498, .196, 1.)
    edge = cool.inputs[1].links[0].from_node
    edge.inputs['A'].default_value = (.577, .719, .93, 1.)
    edge.inputs['B'].default_value = (.97, .934, .883, 1.)


def _fan_bounds():
    # The long wake contributes zero before the 'Inside rim' ramp.
    # Exclude that empty space from the march through the five jets.
    wake = bpy.data.objects.get('FAN_EMIT_S4.Wake')
    if wake:
        for v in wake.data.vertices:
            if v.co.z > -1.:
                r = math.hypot(v.co.x, v.co.y)
                v.co *= (r + 64.*1.123*math.tan(math.radians(33.)))/r
                v.co.z = -64.
        wake.data.update()


def _exhaust():
    _fan_bounds()
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        nt = m.node_tree
        if m.name.startswith('CORE_EMIT_S4_Lip'):
            # The white part emerges from inside the existing dark
            # turbine curtain at each bell. Preserve the 2.75 m band.
            jet = bpy.data.objects.get(m.name.replace('_EMIT_S4_', '_S4.'))
            if jet:
                jet.scale.z = 1.44
            _channel(nt, 'Radial distribution').inputs[1].default_value = 2.36
            for n in list(nt.nodes):
                if n.name.startswith('LOOK_Gain'):
                    n.inputs[1].default_value *= .694
        elif m.name.startswith('CORE_EMIT_S4_Lance'):
            m.cycles.volume_step_rate = 1.85
            for n in list(nt.nodes):
                if n.name.startswith('LOOK_Gain'):
                    _merge(nt, n)
        elif m.name.startswith('RIM_EMIT_S4'):
            # Keep the heat in the newly entrained air and let the distant
            # orange tails show through the pale fan. Distance in grid m.
            # The transported flame grid carries the warm and cool regions.
            # Let the pockets of cooler gas fall back into the blue.
            hot = next(n for n in nt.nodes if n.type == 'MIX' and n.data_type == 'RGBA')
            hot.inputs['A'].default_value = (1., .193, .004, 1.)
            hot.inputs['B'].default_value = (1., .879, .218, 1.)
            hot.inputs['Factor'].links[0].from_node.inputs[1].default_value = 1.45
            _channel(nt, 'Outer F-1 streams').inputs[3].default_value = 6.07
            _channel(nt, 'Opening lanes').inputs[2].default_value = -12.
            _channel(nt, 'Separate combustion zones').inputs[2].default_value = -6.
            _channel(nt, 'Gradual entrainment').inputs[1].default_value = -39.
            for n in list(nt.nodes):
                if n.name.startswith('LOOK_Spectrum'):
                    n.inputs[1].default_value = (1., .698, .554)
                elif n.name.startswith('LOOK_Gain'):
                    _power(nt, n, 'Hot remnants', (-171., -68., .408, .595), use_input=True)
                    _power(nt, n, 'Air contact at low pressure', (5.6, 10.3, 1., 3.1), True)
                    _level(n.inputs[1], [(-9,.71), (36,.73), (60,.51), (80,.39)])
        elif m.name.startswith('FAN_EMIT_S4.Wake'):
            m.cycles.volume_step_rate = 1.36
            _streamlines(nt)
            # In the cooling wake, let the hot contact with ambient air
            # keep shining after the mixed centre has lost its light.
            # Follow FAN's moving pressure crests in three dimensions.
            gain = nt.nodes.get('Thrust')
            if gain:
                edge = _power(nt, gain, 'Mixing at the contact', (.278, .675, 1., 1.), True)
                if edge:
                    _level(edge.inputs[3], [(-9,1.), (17,.84), (36,.49), (59,.134), (80,.058)])
                    _level(edge.inputs[4], [(-9,1.), (17,1.17), (36,1.30), (59,1.53), (80,1.56)])
            for n in nt.nodes:
                if n.type != 'MAP_RANGE':
                    continue
                if n.label == 'Inside rim':
                    _level(n.inputs[2], [(-9,199.), (20,182.), (36,164.), (65,133.), (80,126.)])
                    _level(n.inputs[4], [(-9,.42), (16,.58), (36,.79), (60,1.03), (80,1.11)], True)
                elif n.label == 'Ribbon contrast':
                    n.inputs[3].default_value *= .70
                    n.inputs[4].default_value *= 1.14
                elif n.label == 'Interjet mixing':
                    for k in (3, 4):
                        _level(n.inputs[k], [(-9,.97), (36,.64), (64,.26), (80,.18)], True)
        elif m.name.startswith('VEIL_EMIT_S4'):
            src = nt.nodes.get('Daylight through ice')
            if src:
                src.inputs['Strength'].default_value *= 1.29


def _path(sc):
    # The last thread of cirrus between the ground station and AS-506.
    # Shift the existing ice and its falling fringe in the tangent
    # plane at 10.5 km, retaining the rate and direction of the wind.
    for ob in sc.objects:
        if ob.name.startswith('VEIL_S4_'):
            ob.delta_location = (182., -105., 0.)
            ob.scale.x = 1.60
            for curve in craft.curves(ob.data.shape_keys):
                curve.extrapolation = 'LINEAR'
    nt = sc.world.node_tree
    angle = nt.nodes.get('LOOK_Slant column')
    if angle:
        angle.inputs[1].default_value = .602
        angle.inputs[2].default_value = .624
        blue = nt.nodes['LOOK_Upper blue']
        blue.inputs[1].default_value = (.026, .050, .096, 1.)
        blue.inputs[2].default_value = (.0055, .012, .034, 1.)
    if sc.node_tree:
        air = sc.node_tree.nodes.get('LOOK_Air')
        if air:
            air.inputs[0].default_value = .101
            air.inputs[2].default_value = (.052, .083, .141, 1.)
        shimmer = sc.node_tree.nodes.get('LOOK_Refraction')
        if shimmer:
            shimmer.inputs[1].default_value *= 1.37


def _trim(sc):
    sc.view_settings.exposure = .90
    sun = bpy.data.objects.get('D_Daylight.Sun')
    if sun and sun.type == 'LIGHT':
        sun.data.exposure += .38
    hot = bpy.data.objects.get('LOOK_F1')
    if hot and hot.type == 'LIGHT':
        hot.data.exposure -= .28
    if sc.node_tree:
        glare = sc.node_tree.nodes.get('LOOK_Print.Veil')
        if glare:
            glare.inputs['Strength'].default_value *= 1.16
            glare.inputs['Tint'].default_value = (1., .779, .27, 1.)
    _glint(sc)
    _exhaust()
    _path(sc)


def _skirts(ob, f, sign):
    # Outside the simulated range only, carry the end field on the
    # continuing pressure curve. Aft strain increases the travel of the
    # eddies with distance from the lips. At the lips the grid stays put
    # and the animated discharge in the band shader continues to run.
    if any(fc.data_path == 'hide_render' and not fc.evaluate(f+sign)
           for fc in craft.curves(ob)):
        return
    for key in ('hide_viewport','hide_render'):
        setattr(ob,key,False)
        for frame in (f+sign,f+10*sign):
            ob.keyframe_insert(data_path=key,frame=frame)
    if ob.name.startswith('RIM_'):
        z,scale = ob.location.z,ob.scale.z
        for i in range(11):
            stretch = 1.+.021*sign*i
            ob.location.z = z*stretch
            ob.scale.z = scale*stretch
            for key in ('location','scale'):
                ob.keyframe_insert(data_path=key,index=2,frame=f+sign*i)


def _coast(owner):
    # Keep expanding the slowly varying width, cooling and illumination
    # controls into the handles at their local rate. Do not extrapolate
    # high-frequency turbulence, visibility keys or the colour ramps.
    for fc in craft.curves(owner):
        if fc.data_path.endswith(('.color','hide_viewport','hide_render')):
            continue
        if fc.data_path in ('location','scale') and owner.name.startswith('VEIL_'):
            fc.extrapolation = 'LINEAR'
            continue
        a,z = fc.range()
        if a != 0 or z != b.N[SID]+1:
            continue
        for f,step in ((a,-1.),(z,1.)):
            v = fc.evaluate(f)
            rate = (v-fc.evaluate(f-step*4.))/4.
            if abs(rate) < 1e-8:
                continue
            if abs(rate) > .06 * max(abs(v),.001) and 'Offset' not in fc.data_path:
                continue
            fc.keyframe_points.insert(f+9*step,v+rate*9.)


def _handles(sc):
    import shared as s
    # Extend the existing ENU chart and clock past the outgoing cut.
    for f in range(73,81):
        t = b.time_at(SID,f)
        if f > 73:
            for ob, offset in ((b.air(SID), -1.), (b.flight(SID),1.)):
                ob.location = offset*b.travel(SID,f)
                ob.keyframe_insert('location',frame=f)
            body = b.body(SID)
            body.rotation_euler = s.attitude(t)
            body.keyframe_insert('rotation_euler',frame=f)
        if sc.get('D_stack'):
            s.set_stack(sc['D_stack'],t,f,flight=True)
    for f in (*range(-9,0),*range(72,81)):
        s.set_flight_sky(b.sky(),b.time_at(SID,f),f)
    for ob in sc.objects:
        if ob.type == 'VOLUME' and ob.name.startswith(('RIM_','BAND_')):
            for f,step in ((1,-1),(b.N[SID],1)):
                if ob.name.endswith('_%04d'%f):
                    _skirts(ob,f,step)
        elif ob.name.startswith(('VEIL_S4','CORE_S4','RIM_EMIT_S4','FAN_EMIT_S4')):
            _coast(ob)
    for m in bpy.data.materials:
        if m.use_nodes and m.name.startswith(('RIM_', 'CORE_', 'FAN_', 'BAND_')):
            _coast(m.node_tree)
    lamp = bpy.data.objects.get('LOOK_F1')
    if lamp:
        _coast(lamp.data)
    if sc.node_tree:
        _coast(sc.node_tree)


def apply():
    sc = bpy.context.scene
    _telescope(sc)
    _trim(sc)
    _handles(sc)
    cap = sc.cycles.samples
    filmlook.quality(sc, 'medium')
    sc.cycles.samples = cap
    # These fields overlap. Avoid oversampling the large, optically
    # thin wake at the spacing of the much smaller combustion grids.
    sc.cycles.volume_step_rate = 4.45
    # A little loss at the finest spatial frequencies of the ground glass.
    sc.cycles.filter_width = 1.92
    filmlook.motion_blur(sc)
    sc.frame_set(sc.frame_current)
