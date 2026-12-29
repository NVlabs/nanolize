"""S2 • The name above the sea. A pan from a fixed port-side platform."""
import math
import sys

import bpy
import numpy as np
from mathutils import Vector

import base
import filmlook
import shot_s2_reheat
import sky


# Field coordinates in metres. Keep the lip of the shore below the lettering.
POST = (-113.70, 1349.61, 9.415)
STOP = 3.5
SHUTTER = .063


def _marine_light(scene):
    # Forward scatter off the dry haze widens the effective source.
    # Retain the beam's bearing, height and partial-eclipse attenuation.
    sun = bpy.data.objects.get('LOOK_East')
    if sun:
        sun.data.angle = math.radians(1.78)

    if not scene.world or not scene.world.name.startswith('LOOK_Marine'):
        return
    nt = scene.world.node_tree
    t = sky._T(nt, 'S2_Salt_')
    bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_WORLD')
    ray = next(n for n in nt.nodes if n.type == 'LIGHT_PATH')
    v = next(n for n in nt.nodes if n.type == 'TEX_COORD').outputs['Generated']
    z = t.sep(v)[2]
    # Broken strata behind a bright bank of salt haze, fixed on the
    # celestial sphere. Lower edge dissolves into the existing sea tangent.
    # Keep the original HDR illumination and metal returns.
    bank = t.noise(t.vmath('MULTIPLY', v, (12., 12., 91.)), 1., 4.3, .53).outputs[0]
    veil = t.noise(t.vmath('MULTIPLY', v, (46., 46., 257.)), 1., 3.5, .56).outputs[0]
    billow = t.math('MULTIPLY_ADD', bank, .67, t.math('MULTIPLY', veil, .33))
    edge = t.math('MULTIPLY_ADD', billow, -.064, .032)
    lifted = t.math('ADD', z, edge)
    clear = t.ramp(lifted, .007, .054)
    gradient = t.mix(clear, (.695, .671, .663), (.271, .354, .468))
    sunward = t.ramp(t.vmath('DOT_PRODUCT', v, (.998,.061,0)), .56, 1., .90, 1.07)
    grey = t.vmath('SCALE', gradient, scale=sunward)
    rag = t.math('MULTIPLY', t.ramp(billow, .454, .653, 0., .54), t.ramp(z, .004, .021))
    air = t.mix(rag, grey, (.854, .811, .782))
    haze = t.mix(t.ramp(z, -.003, .009), bg.inputs[0].links[0].from_socket, air)
    view = t.new('ShaderNodeBackground', label='Atlantic inversion')
    t.link(haze, view.inputs[0])
    view.inputs[1].default_value = bg.inputs[1].default_value
    select = t.new('ShaderNodeMixShader')
    t.link(ray.outputs['Is Camera Ray'], select.inputs[0])
    t.link(bg.outputs[0], select.inputs[1])
    t.link(view.outputs[0], select.inputs[2])
    t.link(select.outputs[0], out.inputs['Surface'])
    if hasattr(sys.modules.get('look'), '_layout'):
        sys.modules['look']._layout(out)


def _angle(eye, name, u, v, lens):
    """Sight the fin at (u,v) on the 36 mm gate, keeping the horizon level."""
    p = name - eye
    a, b = (u - .5) * 36 / lens, (.5 - v) * 20.25 / lens
    depth = p.length / math.sqrt(1 + a*a + b*b)
    side = a * depth
    along = math.sqrt(p.x*p.x + p.y*p.y - side*side)
    yaw = math.atan2(p.y, p.x) + math.atan2(side, along)
    tilt = math.atan2(p.z, along) - math.atan(b)
    return Vector((math.cos(yaw), math.sin(yaw), math.tan(tilt))).normalized()


def _pose(f):
    b = base.beat_frame('S2', f)
    eye = base.ground_point(b, *POST)
    name = base.aircraft_point(b, *base.FIN_REG)
    ease = base.smooth
    # Ease off the long end as the trucks draw level. Stop zooming while
    # the sleeve goes by. Swing ahead of the fin just as the elevons rise.
    # Take up a little of the recession once the probe comes into view.
    lens = 174.8 - 35.8*ease(-5, 31, f) - 35.5*ease(38, 57.5, f) + 37.5*ease(57.5, 77, f)
    u = .614 + .049*ease(-10, 28, f) - .006*ease(23, 39, f)
    u += .125*ease(36, 59, f) - .031*ease(58, 75, f)
    v = .400 + .014*ease(-7, 24, f) - .004*ease(23, 39, f) + .052*ease(43, 64, f)
    axis = _angle(eye, name, u, v, lens)
    # Axial distance keeps the flat of the rudder sharp off-axis.
    return eye, axis, lens, axis.dot(name - eye)


def _pan(cam):
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    cam.constraints.clear()
    d.dof.focus_object = None
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width = 36.
    cam.rotation_mode = 'XYZ'
    # Handles let the shutter straddle the cut at either end. Match the
    # interpolation of the moving runway so the post stays planted on it.
    for f in range(72):
        eye, axis, d.lens, d.dof.focus_distance = _pose(f)
        cam.location = eye
        cam.rotation_euler = axis.to_track_quat('-Z', 'Y').to_euler('XYZ', cam.rotation_euler)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        d.keyframe_insert('lens', frame=f)
        d.dof.keyframe_insert('focus_distance', frame=f)
    for block in (cam, d):
        for curve in block.animation_data.action.fcurves:
            for point in curve.keyframe_points:
                point.interpolation = 'LINEAR'
    filmlook.dof(cam, 'medium', fstop=STOP)


def _balance(scene):
    scene.view_settings.exposure -= .226
    bounce = bpy.data.objects.get('LOOK_Hardstand')
    if bounce and bounce.type == 'LIGHT':
        bounce.data.energy *= .94
        bounce.data.color = (1., .951, .929)
        # Narrow reflection of the bright hardstand through the hinge.
        bounce.visible_glossy = True
        bounce.data.specular_factor = .38
        bounce.data.shape = 'ELLIPSE'
        bounce.data.size, bounce.data.size_y = 83., 11.1

    for label, gain in (('LOOK_Sea', 2.4), ('LOOK_Runway', 2.2)):
        lamp = bpy.data.objects.get(label)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.energy *= gain

    # The port mouths catch the first reflections. The far pair return
    # light through the liner lamps as well as their two layers of gas.
    feeds = {'BASE_EMIT_BASE_001.Port.Reheat-63': .84,
             'BASE_EMIT_BASE_001.Port.Reheat-49': 1.15,
             'RIM_EMIT_Reheat.3': 1.12, 'RIM_EMIT_Reheat.4': .86}
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        # Lower just the light scattered back out of the soot, keeping
        # the transmittance, the pulse envelope and the far nozzles.
        soot = m.name.startswith(('LIFE_EMIT_Wake.', 'LIFE_EMIT_Soot.'))
        port = m.name.startswith(('BASE_EMIT_BASE_001.Port.Reheat', 'BASE_EMIT_BASE_001.hot'))
        if soot or port or m.name in feeds:
            tint = m.node_tree.nodes.get('LOOK_Filter')
            if tint and tint.type == 'VECT_MATH':
                gain = .65 if soot else (1.59 if port else 1.) * feeds.get(m.name, 1.)
                tint.inputs[1].default_value = tuple(gain*v for v in tint.inputs[1].default_value)
        # The second image below an edge light has only a few pixels.
        if m.name.startswith(('SIGNS_EMIT_Filament', 'SIGNS_EMIT_Replacement', 'SIGNS_EMIT_Tired')):
            for node in m.node_tree.nodes:
                if node.type == 'BSDF_PRINCIPLED':
                    level = node.inputs['Emission Strength']
                    if not level.is_linked:
                        level.default_value *= 1.67
                    else:
                        # The motion pass feeds the original bulb level
                        # through a scintillation multiplier.
                        prism = level.links[0].from_node
                        if (prism.type == 'MATH' and prism.operation == 'MULTIPLY'
                                and not prism.inputs[1].is_linked):
                            prism.inputs[1].default_value *= 1.67
        # Keep the moving sea glints a step below the white enamel.
        if m.name == 'MOTION_Salt light':
            for node in m.node_tree.nodes:
                if node.type == 'EMISSION' and not node.inputs[0].is_linked:
                    node.inputs[0].default_value = (.639, .629, .595, 1.)
        # Cross seas break up the broad blue plane under the whitecaps.
        if m.name.startswith('COAST_Sea •'):
            for node in m.node_tree.nodes:
                if node.label == 'Sheltered and windward water':
                    node.inputs[1].default_value = (.455, .581, .709, 1.)
                    node.inputs[2].default_value = (.16, .226, .347, 1.)
                if node.label == 'Overlapping crests':
                    foam = node.inputs[0].links[0].from_node
                    foam.inputs[1].default_value = .597
                    foam.inputs[2].default_value = .725


def _sleeve():
    # Keep the gust with the pan when the set is cut to another camera.
    # Slide the three *existing* tracks together, preserving the fly's lag.
    peaks = getattr(sys.modules.get('region_signs'), 'SHOT_PEAKS', None)
    if not peaks:
        return
    # The fly curls down before it snaps level, then rises past the mast.
    shift = base.beat_frame('S2', 38) - peaks[0]
    if not shift:
        return
    for block in (bpy.data.objects.get('SIGNS_Sea.Yoke'),
                  bpy.data.shape_keys.get('SIGNS_Sea.Halyard'),
                  bpy.data.shape_keys.get('SIGNS_Sea.Wind')):
        if not block or not block.animation_data or not block.animation_data.action:
            continue
        for curve in block.animation_data.action.fcurves:
            for point in curve.keyframe_points:
                point.co_ui.x += shift
            curve.update()
        block.update_tag()


def _wakes():
    # At this grazing angle the two smoke trails almost coincide over the
    # scrub. Deepen the existing rolls on their opposite sides, downstream
    # of the four cores. Keep the timing of each pressure change intact.
    for side in ('P', 'S'):
        mat = bpy.data.materials.get('LIFE_EMIT_Wake.' + side)
        data = mat.node_tree.animation_data if mat and mat.use_nodes else None
        if not data or not data.action:
            continue
        for curve in data.action.fcurves:
            if '["Crosswind roll"]' in curve.data_path:
                gain = 1.44
            elif '["Exhaust"]' in curve.data_path:
                gain = 1.56
            else:
                continue
            for point in curve.keyframe_points:
                point.co_ui.y *= gain
            curve.update()
        mat.node_tree.update_tag()

    # There are already 66 m of moving hot air aft of each pair. Increase
    # the angular spread of background rays, keeping a clear path between.
    hot = bpy.data.materials.get('LIFE_BurntAir')
    if hot:
        for n in hot.node_tree.nodes:
            if n.type == 'MAP_RANGE' and abs(n.inputs[2].default_value - 31.5) < .001:
                n.inputs[3].default_value = .00815
                n.inputs[4].default_value = .00426
            if (n.type == 'MATH' and n.operation == 'MULTIPLY' and
                    abs(n.inputs[1].default_value-.783) < .0001):
                n.inputs[1].default_value = .819
            if n.type == 'TEX_NOISE':
                n.inputs['Scale'].default_value *= 1.48

    # Reach further into the low-pressure trough with a dense, narrow
    # core before the two eddies roll over one another.
    for i, gain in enumerate((1.97, 1.73, 1.56, 1.92), 1):
        core = bpy.data.objects.get('LIFE_Core.%d' % i)
        if core:
            core.location = base.world(0, 1.21, 0)
            for a in core.data.attributes['LIFE_depth'].data:
                a.value *= gain
    for side in 'PS':
        hot = bpy.data.objects.get('LIFE_Heat.'+side)
        if hot:
            hot.location = base.world(0, 1.19, 0)


def _sand():
    # Wind moves the sand itself at 9-10 m/s. The pressure front sweeping
    # through it moves with the jet. Gate the existing kicked-up material
    # by its actual distance aft so that it only rises *after* the wheels.
    old = bpy.data.materials.get('MOTION_Windrow')
    if not old:
        return
    mat = old.copy()
    mat.name = 'S2_Entrained sand'
    nt = mat.node_tree
    t = sky._T(nt, 'S2_Wake_')
    density = next(n for n in nt.nodes if n.type == 'ATTRIBUTE'
                   and n.attribute_name == 'MOTION_density').outputs['Fac']
    links = [l.to_socket for l in density.links]
    position = t.new('ShaderNodeNewGeometry').outputs['Position']
    aft = t.vmath('DOT_PRODUCT', position, tuple(base.world(0., -1., 0.)))
    rolling = t.ramp(aft, 26., 47., 0., .88)
    load = t.math('MULTIPLY', density, rolling)
    for socket in links:
        t.link(load, socket)
    for n in nt.nodes:
        if n.type == 'TEX_NOISE':
            n.inputs['Scale'].default_value *= 1.31
            n.inputs['Distortion'].default_value = .53
    for k, shift, span, height in ((11, (16., -6., 0.), 31., 2.22),
                                   (10, (-146., -235., 0.), 27., 1.89)):
        dust = bpy.data.objects.get('MOTION_Blowing sand %02d' % k)
        if not dust or len(dust.data.vertices) != 3*29*9:
            continue
        dust.delta_location = shift
        dust.data.materials[0] = mat
        # Run the gusts lower and longer here. The old narrow scud
        # folded onto itself seen end on and made comb-like stripes.
        wind = dust.data.attributes['MOTION_wind'].data
        mass = dust.data.attributes['MOTION_density'].data
        for v in dust.data.vertices:
            j, p = divmod(v.index, 29*9)
            u, q = (p//9)/28., (p%9)/8.
            phase = 5.1*j + .91*k
            d = span*((0.,.16,.07)[j]+u*(1.,.71,.57)[j])
            curl = math.sin(.617*d+phase) + .49*math.cos(1.31*d-phase)
            h = height*(1.+.13*curl)*(1.,.69,.48)[j]
            z = q*h - .055
            v.co = ((.1,1.27,-1.)[j] + .23*curl - q*.31,
                    -d - .97*z, z)
            wind[v.index].vector = (.21*d + .06*curl, 1.57*q-.26*curl, phase)
            peak = (.185,.12,.092)[j]
            env = base.smooth(.0,.21,u)*base.smooth(1.,.42,u)
            mass[v.index].value = peak*env*base.smooth(0.,.19,q)*base.smooth(.99,.13,q)
        dust.data.update()
    far = bpy.data.objects.get('MOTION_Blowing sand 07')
    if far:
        far.delta_location = (-24., -32., 0.)
        far.scale.z = 1.28


def _controls():
    # A firmer rotation command on the fourth beat. Blend back to the
    # master curve before S3, retaining the travel ratio of the six hinges.
    for side in ('Port', 'Starboard'):
        for i in (1, 2, 3):
            ob = base.jet(side + '.Elevon%d' % i)
            for curve in ob.animation_data.action.fcurves:
                if curve.data_path != 'rotation_euler' or curve.array_index != 1:
                    continue
                for key in curve.keyframe_points:
                    f = key.co.x
                    cmd = 4.3*base.smooth(29., 46., f)*base.smooth(70., 53., f)
                    cmd += 2.57*base.smooth(35., 43., f)*base.smooth(52., 43., f)
                    key.co_ui.y -= math.radians(cmd*(1.05-.055*i))
                curve.update()
            ob.update_tag()


def _lacquer():
    """Develop marks on the existing packed, part-registered wear maps.

    R is deposit, G is polish, B is the relief of the light alloy. These
    additions stay on the actual moving surfaces, including the blue paint.
    """
    delta = sys.modules.get('region_delta')
    if not delta:
        return

    def chart(label, bounds, strength):
        src = bpy.data.images.get('DELTA_' + label)
        if not src:
            return None
        m = delta.Wear(src.size[0], *bounds, 3762)
        src.pixels.foreach_get(m.grid.ravel())
        m.grid[:, :, 0] *= strength
        return m

    def publish(label, m):
        src = bpy.data.images['DELTA_' + label]
        surface = m.store('S2 ' + label)
        src.user_remap(surface)

    fin = chart('Fin wear', (43., .4, 12., 7.), 1.48)
    if fin:
        # Water held behind the bolt heads dries down onto the hinge.
        for z, length in zip(delta.BEARINGS, (.113, .242, .184, .219)):
            x = delta.hinge(z)
            fin.run(x+.141, z-.016, .034, -length, .037, .49)
            fin.run(x+.045, z-.026, .012, -.78*length, .019, .31)
            fin.run(x+.13, z-.022, 2.3*length, -.035, .034, .28)
        for z, w, h in delta.COVERS:
            x = delta.hinge(z)-w-.064
            fin.run(x+.04, z-h*.49, .025, -.239, .033, .49)
            fin.run(x+w-.029, z-h*.45, .017, -.175, .014, .43)
            fin.stroke(x-.067, z-.036, .083, -.15, .099, .22, 1)
        # A few seams trap spray. Cleaner strokes break up the deposit
        # along each lap. Leave the registration bay open.
        r = fin.rng
        for x, lo, hi in delta.FIN_LAPS:
            for j in range(8):
                z = r.uniform(lo+.06, hi-.045)
                fin.run(x+r.uniform(-.012,.012), z, r.uniform(.02,.23),
                        -.019, r.uniform(.011,.031), r.uniform(.07,.26))
                fin.run(x-.008, z, .012, -r.uniform(.08,.22), .017, .14)
            fin.stroke(x-.064, hi, -.012, lo-hi, .12, .33, 1)
        for x in (52.26, 52.54, 53.12, 53.86):
            fin.run(x, 6.17, .025, -r.uniform(.135,.253), .042, .21)
        publish('Fin wear', fin)

    body = chart('Pressure hull and stripe', (31.8, -1.58, 24.72, 3.16), 1.51)
    if body:
        # Fretting about the access catches, long fine trails at the bleed,
        # shorter runs down from the low corners of the sealed panels.
        for x, z, length in ((46.83,.365,.164), (47.97,-.214,.226),
                             (49.04,-.185,.215), (52.71,.23,.143)):
            body.run(x, z, .021, -length, .047, .47)
            body.run(x+.013, z-.012, .014, -.87*length, .019, .33)
            body.run(x, z, .41, -.022, .027, .28)
        body.run(49.742,.519,.87,-.028,.041,.33)
        body.run(49.762,.497,.56,-.041,.013,.31)
        # Subtle low-frequency distortion in the narrow return from the
        # sky. Let the light dip at adjacent circumferential lap joints.
        x = body.x0 + (np.arange(body.size, dtype='f')+.5)*body.w/body.size
        z = body.y0 + (np.arange(body.size, dtype='f')[:,None]+.5)*body.h/body.size
        for j, u in enumerate((34.79, 37.98, 41.18, *delta.ROOT_SPLICES)):
            ii = (x > u-.56) & (x < u+.61)
            dx = x[None,ii] - u
            lip = np.exp(-((dx-.069)/.118)**2)
            bulge = np.exp(-((dx+.112)/.232)**2)
            body.grid[:,ii,2] += (.046*lip+.051*bulge)*(.98+.37*np.cos(9*z+1.57*j))
            body.grid[:,ii,0] += .055*lip*(.78+.22*np.cos(14*z+2*j))
        publish('Pressure hull and stripe', body)

    pod = chart('Olympus access and drains', (34.85, -2.69, 12.35, 2.14), 1.46)
    if pod:
        # Lateral spray out of the joint behind the louvres.
        for j in (0, 1, 4):
            pod.run(39.185, -1.817+.044*j, .513, -.031, .027, .22)
        publish('Olympus access and drains', pod)

    # Broaden just the range of roughness already tied to the paint.
    # Preserve colour, relief and continuity at the edge of the test red.
    for label, depth, lo, hi in (
            ('Fin enamel.white', .029, .224, .327), ('Fin navy.navy', .029, .224, .327),
            ('RR58 lacquer.white', .028, .203, .326), ('Wing.white', .018, .225, .302)):
        mat = bpy.data.materials.get('DELTA_'+label)
        if not mat:
            continue
        for node in mat.node_tree.nodes:
            if node.type == 'BUMP':
                node.inputs['Distance'].default_value = depth
            if node.type == 'MAP_RANGE':
                a, b = node.inputs[3], node.inputs[4]
                if abs(a.default_value-lo) < .0001 and abs(b.default_value-hi) < .0001:
                    a.default_value -= .042
                    b.default_value += .046

    # Dark, oily witness marks end at the moving seal on each main strut.
    for label in ('Ring.oil', 'Gland.traces', 'Door.streaks'):
        mat = bpy.data.materials.get('GEAR_'+label)
        if not mat:
            continue
        nt = mat.node_tree
        src = next((n for n in nt.nodes if n.type == 'TEX_IMAGE'
                    and n.image and n.image.name == mat.name), None)
        if src:
            links = [l.to_socket for l in src.outputs[0].links]
            gain = nt.nodes.new('ShaderNodeMath')
            gain.location = (src.location.x+247, src.location.y)
            gain.operation = 'MULTIPLY'
            gain.use_clamp = True
            gain.inputs[1].default_value = 1.4
            nt.links.new(src.outputs[0], gain.inputs[0])
            for socket in links:
                nt.links.new(gain.outputs[0], socket)


def _reflections(scene):
    def targets(label, prefixes):
        group = bpy.data.collections.new('S2_' + label)
        for ob in bpy.data.objects:
            if ob.name.startswith(prefixes):
                group.objects.link(ob)
        return group

    def lamp(label, kind, colour, watts, targets):
        light = bpy.data.lights.new('S2_' + label, kind)
        light.energy, light.color = watts, colour
        light.cycles.max_bounces = 1
        ob = bpy.data.objects.new(light.name, light)
        scene.collection.objects.link(ob)
        ob.light_linking.receiver_collection = targets
        return ob

    air = bpy.data.collections.get('LOOK_Airframe') or bpy.data.collections.get('BASE_AIR')
    if not air:
        return
    # A long return of open sky across the curved top of the fuselage.
    s = lamp('Zenith', 'AREA', (.765, .879, 1.), 11700, air)
    s.data.shape = 'RECTANGLE'
    s.data.size, s.data.size_y = 102., 3.85
    s.location = base.world(2., 0., 38.)
    s.rotation_euler = (math.atan2(2,33), 0., base.YAW + math.pi/2)
    s.data.diffuse_factor = .052

    # Pick up the bright white flank where it sweeps over the port wing.
    # Its reflection crosses the hinge around the fourth beat.
    surfaces = targets('Port', ('BASE_001.Port.Elevon', 'DELTA_Port.Elevon',
                                'BASE_001.Port.Ogive', 'BASE_001.Port.Tip'))
    r = lamp('Flank', 'AREA', (1., .886, .726), 16.8, surfaces)
    r.parent = base.jet()
    r.data.shape = 'ELLIPSE'
    r.data.size, r.data.size_y = 3.95, .48
    r.location = (42.78, -1.49, .98)
    r.rotation_euler.x = -math.atan2(9, 2)
    r.data.diffuse_factor = .2

    # A patch of brighter northern sky crosses the exposed side glass
    # as the nose lifts. Keep the direct solar image outside the pane.
    glass = targets('Clear', ('BASE_001.SlidingLight', 'BASE_001.AftLight', 'BASE_001.Probe'))
    sky = lamp('North sky', 'AREA', (.529, .764, 1.), 28., glass)
    sky.location = base.world(-4.05, 59.78, 22.93)
    sky.rotation_euler = (sky.location - base.world(-1., 28., 6.)).to_track_quat('Z', 'Y').to_euler()
    sky.data.shape = 'ELLIPSE'
    sky.data.size, sky.data.size_y = 6.25, .61

    # Pale paving beside the running shadow, picked up in the wheel
    # rims and polished piston under the heavily shaded port wing.
    legs = targets('Trucks', ('BASE_001.Wheel', 'BASE_001.Oleo', 'BASE_001.Truck',
                              'BASE_001.Brake', 'BASE_001.Hub', 'BASE_001.Axle'))
    gear = bpy.data.collections.get('GEAR')
    if gear:
        legs.children.link(gear)
    ground = lamp('Pavement', 'AREA', (1., .92, .81), 84., legs)
    ground.location = base.world(-11.5, 1.8, .245)
    ground.rotation_euler = (ground.location - base.world(-4., 1.8, 1.22)).to_track_quat('Z', 'Y').to_euler()
    ground.data.shape = 'ELLIPSE'
    ground.data.size, ground.data.size_y = 13.1, 1.16

    # Oblique sightlines cut off the far flameholders. Let the liners
    # return a little fire. Port already reflects its two layers of gas.
    for k, (_, y, z) in enumerate(base.PIPES[2:], 2):
        watts = 5.90 if k == 2 else 4.80
        p = lamp('Burner %d' % (k+1), 'POINT', (1., .241, .032), watts, air)
        p.parent = base.jet()
        p.location = (46.21, y, z+.05)
        p.data.shadow_soft_size = .23
        for f in range(0, 73, 2):
            p.data.energy = watts*(1 + .113*math.sin(f*.83 + k*1.767) + .045*math.cos(f*.529 - 3.47*k))
            p.data.keyframe_insert('energy', frame=f)


def apply():
    scene = bpy.context.scene
    _pan(scene.camera)
    _marine_light(scene)
    _balance(scene)
    _sleeve()
    _wakes()
    _sand()
    _controls()
    _lacquer()
    _reflections(scene)
    shot_s2_reheat.build(scene)
    # Let the quiet sky converge early. Preserve the full adaptive
    # ceiling where the thin hardware and refracted images need it.
    filmlook.quality(scene, 'medium', threshold=.037)
    scene.cycles.adaptive_min_samples = 15
    filmlook.motion_blur(scene, shutter=SHUTTER)
    scene.frame_set(scene.frame_current)
