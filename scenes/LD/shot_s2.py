"""S2 | The length of the fire. Fixed two-axis tracking head, roll level."""
import bpy
import base as b
import craft
import filmlook
import shared as s
from cams_c1 import _head
from cams_c2 import _level
from mathutils import Vector

SID = 'S2'
FOCAL = 146.
STOP = 5.6
PRESSURE = 1.85
# Q-ball, horizontal and vertical percentages of the gate. Pan trails
# the climb until beat two. Recover onto the last of the roll at f36.
MARKS = [
    (-12, 57.45, 13.52),
    (  1, 58.06, 12.20),
    ( 13, 58.74,  9.44),
    ( 18, 58.85,  9.14),
    ( 28, 58.57, 11.00),
    ( 36, 58.64, 11.54),
    ( 45, 59.11, 10.89),
    ( 54, 59.77,  8.98),
    ( 59, 59.87,  9.12),
    ( 67, 59.70, 10.58),
    ( 73, 59.75, 10.64),
    ( 84, 60.41,  8.60),
]
# One fixed nodal point in pad ENU. Raise it 61 mm so that even the
# opening and closing shutter samples fall within the survey box.
OFFSET = Vector((.72, -.36, .061))


def _track(sc):
    cam = sc.camera
    lens = cam.data
    cam.animation_data_clear()
    lens.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'QUATERNION'
    lens.type = 'PERSP'
    lens.lens = FOCAL
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width, lens.sensor_height = 36., 20.25
    lens.shift_x = lens.shift_y = 0.
    lens.dof.focus_object = None
    lens.dof.aperture_blades = 9
    # Use the scene's smooth pan interpolation and level mount solution.
    # The tracking mark is the top of the escape tower.
    target = _head([(f, u-4.25, v) for f,u,v in MARKS])
    for f in range(-9, 81):
        pos = b.camera_at(SID, f) + OFFSET
        axis = b.axis(SID, f)
        u, v = target(f)
        cam.location = pos
        cam.rotation_quaternion = _level(axis*b.HEIGHT - pos,
                            (u-.5)*36./FOCAL, (.5-v)*20.25/FOCAL)
        front = cam.rotation_quaternion @ Vector((0., 0., -1.))
        lens.dof.focus_distance = (axis*b.JOINT-pos).dot(front)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
        lens.keyframe_insert('dof.focus_distance', frame=f)
    for owner in (cam, lens):
        for curve in craft.curves(owner):
            for pt in curve.keyframe_points:
                pt.interpolation = 'LINEAR'
    sc.frame_set(1)
    filmlook.dof(cam, 'wide', fstop=STOP)


def _hot_soot(nt):
    """The very dark kerosene soot in RIM returns under 5% of the light.
    Retain its extinction and thermal radiation, treating that small return
    as absorption. WAKE below this still scatters the Sun in full.
    """
    pv = next(n for n in nt.nodes if n.type == 'PRINCIPLED_VOLUME')
    wire = nt.links.new
    source = nt.nodes.new('ShaderNodeVolumeCoefficients')
    source.label = 'Incandescent carbon'
    source.inputs['Scatter Coefficients'].default_value = (0., 0., 0.)
    density = pv.inputs['Density'].links[0].from_socket
    if pv.inputs['Density Attribute'].default_value == 'density':
        raw = next(n for n in nt.nodes if n.type == 'ATTRIBUTE'
                   and n.attribute_name == 'density').outputs['Fac']
        sigma = nt.nodes.new('ShaderNodeMath')
        sigma.operation = 'MULTIPLY'
        wire(raw, sigma.inputs[0])
        wire(density, sigma.inputs[1])
        density = sigma.outputs[0]
    flux = nt.nodes.new('ShaderNodeVectorMath')
    flux.operation = 'SCALE'
    wire(pv.inputs['Emission Color'].links[0].from_socket, flux.inputs[0])
    wire(pv.inputs['Emission Strength'].links[0].from_socket, flux.inputs['Scale'])
    wire(flux.outputs[0], source.inputs['Emission Coefficients'])
    wire(density, source.inputs['Absorption Coefficients'])
    wire(source.outputs[0], pv.outputs[0].links[0].to_socket)


def _light(sc):
    sc.view_settings.exposure -= .17
    day = b.sky()
    if day and day.get('sun'):
        day['sun'].data.exposure += .58
    lamp = bpy.data.lights.get('LOOK_F1')
    if lamp:
        lamp.exposure += .22
    if sc.world and sc.world.node_tree:
        elev = sc.world.node_tree.nodes.get('LOOK_Elevation')
        if elev:
            # Longer, more oblique path low down. Keep a paler band of
            # light near the tail, a little more blue around the white ship.
            for inp, val in zip(list(elev.inputs)[1:], (.165, .345, 1.07, .457)):
                inp.default_value = val
    if sc.node_tree:
        veil = sc.node_tree.nodes.get('LOOK_Print.Veil')
        if veil:
            veil.inputs['Strength'].default_value *= 1.09
            veil.inputs['Size'].default_value = .415
            veil.inputs['Maximum'].default_value = 33.
            veil.inputs['Tint'].default_value = (1., .871, .192, 1.)
        air = sc.node_tree.nodes.get('LOOK_Air')
        if air:
            air.inputs[0].default_value *= .89
        # Keep a little moving grain on the open sky. Mix the original
        # negative back in here so the mean density is unchanged.
        grain = sc.node_tree.nodes.get('LOOK_Print.FILM_lens_grain')
        if grain:
            grain.inputs[0].default_value = .54
    # Retain the VDB temperature, absorption and motion through each trim.
    import look
    for mat in bpy.data.materials:
        if mat.name.startswith('RIM_EMIT_S2') and mat.use_nodes:
            look._trim(mat, 1.10, (1., .856, .17))
            # Lift only the hot streaks near the smoke. This is the
            # far gain of the package's existing temperature window.
            for n in mat.node_tree.nodes:
                if n.label == 'Late flame in soot' and n.type == 'MAP_RANGE':
                    n.inputs[3].default_value *= 1.53
                elif n.label == 'Reacting layer':
                    n.inputs[4].default_value = .165
                elif (n.type == 'MATH' and n.operation == 'POWER'
                      and abs(n.inputs[1].default_value-1.12) < .001):
                    n.inputs[1].default_value = 1.65
                elif n.label == 'Fringe cooling':
                    n.inputs[3].default_value = 21.
                    n.inputs[4].default_value = 16.9
                elif n.label == 'Depth of hot particles':
                    n.inputs[1].default_value = -128.
                    n.inputs[3].default_value = 50.
                elif n.label == 'Thin mixed edge':
                    n.inputs[4].default_value = .559
                elif n.label == 'Dark folds':
                    n.inputs[1].default_value = .815
                    n.inputs[2].default_value = .942
                elif n.label == 'Oxygen exhausted':
                    n.inputs[2].default_value = -253.
                elif n.label == 'Growing soot':
                    n.inputs[1].default_value = -359.
                    n.inputs[2].default_value = -234.
            _hot_soot(mat.node_tree)
        if mat.name.startswith('CORE_EMIT_S2_Lance') and mat.use_nodes:
            look._trim(mat, 1.16, (1., .993, .583))
            # Recover detail in the sheath without printing texture
            # inside the saturated engine exhaust. These are the live
            # fluctuations travelling down the pressure front.
            for n in mat.node_tree.nodes:
                if n.label == 'Diffuse outside the white region':
                    n.inputs[3].default_value = 1.82
                    n.inputs[4].default_value = 4.5
                elif n.label == 'Optical depth per unit emission':
                    for e in n.color_ramp.elements:
                        if .18 < e.position < .35:
                            for i in range(3):
                                e.color[i] *= 1.37
                elif n.label == 'Intermittent centreline':
                    pulses = n.inputs[1].links[0].from_node
                    pulses.inputs[3].default_value = -.83
                    pulses.inputs[4].default_value = 10.5
                elif (n.type == 'MAP_RANGE' and abs(n.inputs[1].default_value-.522) < .001
                      and abs(n.inputs[2].default_value-.749) < .001):
                    n.inputs[1].default_value = .407
                    n.inputs[2].default_value = .709
                elif n.label == 'Pressure at confluence':
                    for fc in craft.curves(mat.node_tree):
                        if n.name in fc.data_path and fc.array_index < 3:
                            for k in fc.keyframe_points:
                                k.co.y = .5 + (k.co.y-.5)*PRESSURE
                            fc.update()
        if mat.name.startswith('WAKE_EMIT_S2') and mat.use_nodes:
            for n in mat.node_tree.nodes:
                if n.label == 'Scattering albedo and extinction':
                    for e in n.color_ramp.elements:
                        if e.position < .10:
                            e.color = (.505, .533, .58, .64)
                        elif e.position < .30:
                            e.color = (.080, .069, .062, e.color[3]*1.22)
                elif n.label == 'Light returned from RIM':
                    # The last bright streak lights the incoming side of
                    # the fold. Keep the underside cool and self-shadowed.
                    fall = n.inputs[1].links[0].from_node
                    fall.inputs[2].default_value = 18.6
                    fall.inputs[3].default_value = .315
                    radius = fall.inputs[0].links[0].from_node
                    stretch = radius.inputs[0].links[0].from_node
                    radius.inputs[1].default_value[2] += 10.*stretch.inputs[1].default_value[2]
                elif n.type == 'PRINCIPLED_VOLUME':
                    n.inputs['Emission Color'].default_value = (1., .32, .043, 1.)
        if mat.name.startswith('VEIL_EMIT_S2') and mat.use_nodes:
            depth = mat.node_tree.nodes.get('Optical depth')
            if depth:
                depth.inputs[1].default_value *= 1.25
        if mat.name.startswith('LOW_EMIT_S2_Crest') and mat.use_nodes:
            for n in mat.node_tree.nodes:
                if n.label == 'Solar energy':
                    n.inputs[1].default_value *= .94
        if mat.name.startswith('LOW_EMIT_S2_Shred') and mat.use_nodes:
            # Sub-saturated air progressively erodes the exposed folds.
            # Move the water threshold on LOW's transported filaments,
            # so they open to the sky even as the denser parcels persist.
            for n in mat.node_tree.nodes:
                if n.type == 'MAP_RANGE' and abs(n.inputs[1].default_value-.518) < .001:
                    for i in (1, 2):
                        wet = n.inputs[i]
                        original = wet.default_value
                        for f, offset in ((-9,-.012), (24,-.006), (57,.019), (81,.027)):
                            wet.default_value = original + offset
                            wet.keyframe_insert('default_value', frame=f)


def _shred(sc):
    """A shred of the near sea cloud, seen almost along the wind.

    A linked instance uses the two transported moisture grids and the
    scattering calculation of the neighbouring bank. Aim only at entry.
    The wind carries it in the same ENU field as the rest of LOW.
    """
    u, v = .838, .717
    shape = (1.27, .38, .593)
    cell = bpy.data.objects.get('LOW_S2_Shred')
    if cell is None or cell.type != 'VOLUME':
        return
    ob = bpy.data.objects.new('S2_Scud',cell.data)
    sc.collection.objects.link(ob)
    ob.parent = b.air(SID)
    ob.scale = shape
    ob.rotation_euler.z = .311
    for flag in ('shadow','diffuse','glossy','transmission','volume_scatter'):
        setattr(ob, 'visible_'+flag, False)
    sc.frame_set(1)
    cam = sc.camera
    anchor = cam.rotation_quaternion @ Vector(((u-.5)*36./cam.data.lens,
                                            (.5-v)*20.25/cam.data.lens, -1.))
    site = b.station(SID,1) + OFFSET
    bank = site + anchor*((b.SEA+b.LOW_MSL-site.z)/anchor.z) - b.origin(SID)
    bank -= ob.rotation_euler.to_matrix() @ Vector((shape[0]*140., 0., 0.))
    for f in (-9,81):
        ob.location = bank + Vector(b.WIND)*((f-1.)/b.FPS)
        ob.keyframe_insert('location', frame=f)
    for fc in craft.curves(ob):
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'


def _coast(curve):
    # Continue the measured wind or source clock without changing its keys.
    a, z = curve.range()
    if z <= a:
        return
    va, vz = curve.evaluate(a), curve.evaluate(z)
    rate = (vz-va)/(z-a)
    for frame in (-9, 81):
        if frame < a or frame > z:
            curve.keyframe_points.insert(frame, va+(frame-a)*rate).interpolation = 'LINEAR'


def _edge_flow(ob, anchor, sign):
    """The VDB sequences cover the cut exactly. Continue the end parcels
    out to the edit handles, leaving every exposure of the shot intact.

    Drift combustion eddies aft about the throat. The heating windows
    stay with the ship. Stretch the newly deposited smoke from the earlier
    fold, fixed in air, to the moving injection point. The short curtains
    under the lips are driven by their discharge clock.
    """
    for prop in ('hide_viewport', 'hide_render'):
        setattr(ob, prop, False)
        ob.keyframe_insert(prop, frame=anchor+sign)
    if ob.name.startswith('BAND_'):
        return
    soot = ob.name.startswith('WAKE_')
    origin = ob.location.copy()
    def source(f):
        return b.travel(SID,f) + b.axis(SID,f)*b.TRAIL_Z
    old = source(anchor)
    for j in range(10):
        f = anchor + sign*j
        if soot:
            d = source(f)-old
            strain = d.z/158.
            d.z = strain * (origin.z-old.z+158.)
        else:
            # ~72 m/s at the incandescent tip. Keep the first injection
            # station still and let the farther parcels advect through it.
            strain = (f-anchor)*72./(b.FPS*b.LANCE_LENGTH)
            d = Vector((0., 0., strain*(origin.z+8.)))
        ob.delta_scale.z = 1.+strain
        ob.delta_location = d
        ob.keyframe_insert('delta_scale', index=2, frame=f)
        ob.keyframe_insert('delta_location', frame=f)


def _hot_handles(mat):
    """Continue the same travelling pressure fluctuations on the handles."""
    import random
    import region_core as core
    nt = mat.node_tree
    rng = random.Random(core.SEED+100)
    signals = [core._sample(rng, core.HISTORY) for _ in range(4)]
    for _ in core.LIPS:
        # Each jacket consumes two streams before the confluence.
        core._sample(rng, 2*core.HISTORY)
    streams = [core._sample(rng, core.NEAR_HISTORY) for _ in range(3)]
    curves = {(c.data_path, c.array_index): c for c in craft.curves(nt)}
    for label, sample, gain in (
            ('Transport', lambda t: core._transport(t, 1., signals), 1.),
            ('Pressure at confluence', lambda t: core._near_sample(t, 1., streams), PRESSURE)):
        n = nt.nodes.get(label)
        if not n:
            continue
        tracks = [[curves.get((entry.path_from_id('color'), j)) for j in range(4)]
                  for entry in n.color_ramp.elements]
        for f in (*range(-9, 0), *range(72, 81)):
            for row, values in zip(tracks, sample(b.time_at(SID, f))):
                for curve, v in zip(row, values):
                    if curve is not None:
                        curve.keyframe_points.insert(f, .5+(v-.5)*gain, options={'FAST'})
        for row in tracks:
            for curve in row:
                if curve is not None:
                    curve.update()


def _handles(sc):
    # Only supplement the departments beyond their existing keys.
    # The tracking origin and vehicle attitude have a long preroll.
    stack = sc.get('D_stack')
    root = bpy.data.objects.get('CORE_S2.F1')
    for f in (*range(-9, 0), *range(72, 81)):
        t = b.time_at(SID,f)
        s.set_flight_sky(b.sky(), t, f)
        if f > 73:
            for obj, attr, val in (
                (b.air(SID), 'location', -b.travel(SID,f)),
                (b.flight(SID), 'location', b.travel(SID,f)),
                (b.body(SID), 'rotation_euler', s.attitude(t))):
                setattr(obj, attr, val)
                obj.keyframe_insert(attr, frame=f)
        if f > 72 and stack is not None:
            s.set_stack(stack,t,f,flight=True)
        if root and root.get('Lance'):
            s.set_f1_core(root,t,f)
    for ob in sc.objects:
        if ob.type == 'VOLUME' and ob.name.startswith(('RIM_', 'BAND_', 'WAKE_')):
            if ob.name.endswith('_0001'):
                _edge_flow(ob, 1, -1)
            elif ob.name.endswith('_0070'):
                _edge_flow(ob, 70, 1)
        if ob.name.startswith(('LIFE_S2_', 'LOW_S2_', 'VEIL_S2_')):
            for curve in craft.curves(ob):
                if curve.data_path == 'location':
                    _coast(curve)
            if ob.type == 'MESH' and ob.data.shape_keys:
                for curve in craft.curves(ob.data.shape_keys):
                    _coast(curve)
    if sc.node_tree:
        for curve in craft.curves(sc.node_tree):
            if 'LOOK_Seeing' in curve.data_path:
                _coast(curve)
    for mat in bpy.data.materials:
        if mat.name.startswith('CORE_EMIT_S2_Lance') and mat.node_tree:
            _hot_handles(mat)
        if mat.name.startswith('VEIL_EMIT_S2') and mat.node_tree:
            for curve in craft.curves(mat.node_tree):
                _coast(curve)
        if mat.name.startswith('BAND_EMIT_S2') and mat.node_tree:
            for curve in craft.curves(mat.node_tree):
                if 'DischargeFrame' in curve.data_path:
                    _coast(curve)


def _sunlit_break(ob):
    """First scattering through thin, distant droplets. One mean phase
    angle across the bank. Retain all three transported density grids.
    """
    import math
    sc = bpy.context.scene
    sun = b.sky()['sun']
    to_sun = sun.rotation_quaternion @ Vector((0.,0.,1.))
    path = (ob.matrix_world.translation - sc.camera.matrix_world.translation).normalized()
    scatter = ob.data.materials[0].node_tree
    gain = scatter.nodes.get('Local extinction')
    if not gain:
        return
    g = .23
    phase = (1.-g*g)/(1.+g*g-2.*g*path.dot(to_sun))**1.5
    sunlight = sun.data.energy * 2.**sun.data.exposure * phase / (4.*math.pi)
    sky = (.197, .256, .349)
    flux = tuple(s + p*sunlight for s,p in zip(sky, sun.data.color))
    # Linear integral of distributed scattered light and extinction.
    transfer = scatter.nodes.new('ShaderNodeVolumeCoefficients')
    transfer.inputs['Scatter Coefficients'].default_value = (0.,0.,0.)
    transfer.label = 'Daylight in optically thin droplets'
    energy = scatter.nodes.new('ShaderNodeVectorMath')
    energy.operation = 'SCALE'
    energy.inputs[0].default_value = flux
    wire = scatter.links.new
    wire(gain.outputs[0], energy.inputs['Scale'])
    wire(gain.outputs[0], transfer.inputs['Absorption Coefficients'])
    wire(energy.outputs[0], transfer.inputs['Emission Coefficients'])
    out = next(n for n in scatter.nodes if n.type == 'OUTPUT_MATERIAL')
    wire(transfer.outputs[0], out.inputs['Volume'])


def _air_paths(sc):
    """Step along the viewing ray by the thickness of the layers.
    Preserve transverse resolution and the .25 m sampling at the lips.
    """
    for ob in sc.objects:
        if ob.name == 'CORE_S2.Lance':
            ob.data.materials[0].cycles.volume_step_rate = 2.7
        if ob.type != 'VOLUME':
            continue
        if ob.name.startswith('RIM_EMIT_S2.'):
            ob.data.render.step_size = 3.15
        elif ob.name.startswith('WAKE_S2.'):
            ob.data.render.step_size = 3.5
        elif ob.name.startswith('LIFE_S2_'):
            _sunlit_break(ob)
            ob.data.render.step_size = 11.
        elif ob.name == 'LOW_S2_Crest':
            # Far side of the same passing bank at 730 m MSL.
            ob.delta_location = (100., 156., 0.)
    sc.cycles.volume_max_steps = 96


def apply():
    sc = bpy.context.scene
    _track(sc)
    _light(sc)
    _shred(sc)
    _air_paths(sc)
    _handles(sc)
    cap = sc.cycles.samples
    filmlook.quality(sc, 'wide', threshold=.033)
    sc.cycles.adaptive_min_samples = 16
    sc.cycles.samples = cap
    filmlook.motion_blur(sc, shutter=.5)
    sc.frame_set(1)
