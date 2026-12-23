"""White at the joint. One sea tracker follows the upper lip through the cut."""
import bpy
from mathutils import Vector
import base as b
import craft
import filmlook
import sky

# Sighting marks on the lower edge of the retained skirt, from upper left.
# The head is just catching the tail as the engines die. Hold the joint
# through the flash, let the stack walk into the blue on the right.
TRACK = (
    (-14, .551, .454), (9, .625, .402), (16, .618, .414),
    (37, .582, .498), (45, .586, .495),
    (66, .626, .454), (76, .619, .461), (101, .678, .397),
)
LONG = 153.
SHORT = 116.
POWER = 35.5
GATE = 36.


def _crosshair(frame):
    """Hermite interpolation keeps the head turning through corrections."""
    for i, a in enumerate(TRACK[:-1]):
        c = TRACK[i + 1]
        if frame <= c[0]:
            p = TRACK[max(0, i - 1)]
            n = TRACK[min(len(TRACK) - 1, i + 2)]
            span = c[0] - a[0]
            t = (frame - a[0]) / span
            def value(k):
                da = span * (c[k]-p[k]) / (c[0]-p[0])
                dc = span * (n[k]-a[k]) / (n[0]-a[0])
                return (a[k] + (c[k]-a[k])*t*t*(3.-2.*t) +
                        t*(1.-t)*((1.-t)*da - t*dc))
            return value(1), value(2)


def _optics(frame):
    # An optical move already underway as we cut to the open fan. Hold
    # magnification fixed from the first ullage light through the gap.
    u = min(1.,max(0., (frame + 8.) / 39.))
    return SHORT + (LONG - SHORT)*u*u*(3. - 2.*u)


def _head(cam):
    """Same 35.5x afocal attachment as the assembled S2 head.

    Trace the actual converging field at the relay entrance, with the
    36 mm image width referred through the magnifier. This gives the
    tracking sky a different direction for every ray across the gate.
    """
    cam.animation_data_clear()
    lens = cam.data
    lens.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    lens.type = 'PERSP'
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = GATE/POWER
    lens['S2_film_width_mm'] = GATE
    lens['S2_afocal_power'] = POWER
    lens.clip_start, lens.clip_end = 10., 1.e9
    lens.shift_x = lens.shift_y = 0.
    lens.dof.focus_object = None
    lens.dof.aperture_blades = 8
    for f in range(-8, b.N + 10):
        x, y = _crosshair(f)
        lens.lens = _optics(f)
        lens.keyframe_insert('lens', frame=f)
        cam.location = b.camera_pos('S2', f)
        sight = b.station(b.CUT, b.T(f)) - cam.location
        lens.dof.focus_distance = sight.length
        lens.keyframe_insert('dof.focus_distance', frame=f)
        extent = sight.length * lens.sensor_width / lens.lens
        offset = Vector((.5-x, (y-.5)*9./16., 0.))*extent
        q = sight.to_track_quat('-Z', 'Y')
        # Solve an off-centre sight with a level azimuth/elevation head.
        for _ in range(2):
            q = (sight + q @ offset).to_track_quat('-Z', 'Y')
        cam.rotation_quaternion = q
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
    for source in (cam, lens):
        for fc in craft.curves(source):
            for key in fc.keyframe_points:
                key.interpolation = 'LINEAR'
    filmlook.dof(cam, 'wide', fstop=8.)


def _handles(sc):
    """Run the separation and air clocks through the extra shutter handles."""
    for name in ('BASE_Origin', 'BASE_Carrier', 'BASE.SIC'):
        ob = bpy.data.objects.get(name)
        if ob:
            for fc in craft.curves(ob):
                if fc.data_path == 'location':
                    fc.extrapolation = 'LINEAR'
    if sc.node_tree:
        for fc in craft.curves(sc.node_tree):
            if 'LOOK_AirCells' in fc.data_path:
                fc.extrapolation = 'LINEAR'
    for data in bpy.data.lights:
        if data.name.startswith('HYDRO_LAMP_'):
            for fc in craft.curves(data):
                if fc.data_path == 'energy':
                    fc.extrapolation = 'LINEAR'
    for m in bpy.data.materials:
        if m.name.startswith('HYDRO_EMIT_Hydrogen') and m.use_nodes:
            for fc in craft.curves(m.node_tree):
                if 'Thrust' in fc.data_path:
                    fc.extrapolation = 'LINEAR'
        if not m.name.startswith(('BURST_EMIT_', 'FAN_EMIT_', 'CORE_EMIT_')) or not m.use_nodes:
            continue
        for fc in craft.curves(m.node_tree):
            if ('Return travel' in fc.data_path or (len(fc.keyframe_points) == 2 and
                    fc.keyframe_points[0].interpolation == 'LINEAR')):
                fc.extrapolation = 'LINEAR'


def _air(sc):
    """Keep the high veil in the world so the telescope sweeps across it."""
    if sc.world and sc.world.use_nodes:
        tree = sc.world.node_tree
        nodes = tree.nodes
        for name, factors in (('LOOK_017', (2.85, 2.91, 3.0)),
                              ('LOOK_011', (1.15, 1.32, 1.03)),
                              ('LOOK_013', (.65, .83, 1.45))):
            source = nodes.get(name)
            if source and source.type == 'COMBXYZ':
                for socket, gain in zip(source.inputs, factors):
                    socket.default_value *= gain
        sight = nodes.get('Sightline')
        if sight and sight.inputs[2].is_linked:
            t = sky._T(tree, 'S2_Air_')
            coord = next(n for n in nodes if n.type == 'TEX_COORD')
            # Long path at the low edge of the tracker. Keep this
            # correction in the blue camera branch, clear of Earth fill.
            view = t.new('ShaderNodeVectorTransform', vector_type='VECTOR',
                         convert_from='WORLD', convert_to='CAMERA')
            t.link(coord.outputs['Generated'], view.inputs[0])
            height = t.sep(view.outputs[0])[1]
            amount = t.ramp(height, -.0024, .0024, 1.48, .61, smooth=False)
            ray = sight.inputs[2].links[0].from_socket
            t.link(t.vmath('SCALE', ray, scale=amount), sight.inputs[2])
    if sc.node_tree:
        nodes = sc.node_tree.nodes
        fall = nodes.get('LOOK.FILM_lens_fall')
        if fall:
            fall.inputs[1].default_value = -.2
        glass = nodes.get('LOOK.Veil')
        if glass:
            glass.inputs['Threshold'].default_value = 1.25
            glass.inputs['Strength'].default_value = .217
        seeing = nodes.get('LOOK_Seeing')
        if seeing:
            seeing.inputs['X Scale'].default_value = 4.16
            seeing.inputs['Y Scale'].default_value = 4.72
        scatter = nodes.get('LOOK_Scatter')
        if scatter:
            scatter.inputs[2].default_value = (.0031, .0054, .0109, 1.)
        # Raise the existing 65 mm grain and recenter it at unity.
        gain = nodes.get('LOOK.FILM_lens_noise_gain')
        bias = nodes.get('LOOK.FILM_lens_noise_one')
        if gain and bias:
            amp = gain.inputs[2].default_value[0] * (.031/.027)
            gain.inputs[2].default_value = (amp,)*3 + (1.,)
            bias.inputs[2].default_value = (1.-amp/2.,)*3 + (1.,)


def _weight(tree, node, name):
    # Trim a branch of the existing emission. The thrust gates and the
    # upstream moving field stay untouched.
    src = node.outputs[0]
    outputs = [link.to_socket for link in src.links]
    gain = tree.nodes.new('ShaderNodeMath')
    gain.operation = 'MULTIPLY'
    gain.name = gain.label = 'S2_' + name
    gain.location = (node.location.x + 85, node.location.y - 110)
    gain.hide = True
    tree.links.new(src, gain.inputs[0])
    for socket in outputs:
        tree.links.new(gain.outputs[0], socket)
    return gain.inputs[1]


def _cutoff(sc):
    """Keep the last cold compression close to the dying F-1s.

    In the contracting fan the inlet moves 45 local metres forward. Allow
    this plus six metres of drift, preserving both the diminishing reach
    and the flow speed through it. No new light after engine shutdown.
    """
    wake = sc.objects.get('FAN_Wake')
    if not wake:
        return
    from region_fan import INLET
    tree = wake.active_material.node_tree
    # The travel compensation in region_fan.transport is expressed in
    # metres per unit of contraction. Keep its phase tied to the origin.
    travel = next((n.inputs[2] for n in tree.nodes if n.type == 'MATH' and
                   n.operation == 'MULTIPLY_ADD' and not n.inputs[2].is_linked
                   and abs(n.inputs[2].default_value - 107.*.74) < .001), None)
    source = sc.objects.get('CORE_Source1')
    if source:
        neck = source.active_material.node_tree.nodes.get('Receding wake (m)')
    for f in range(19, 34):
        age = b.T(f)-b.OUTER_OFF
        collapse = b.s._ease(age/.5)
        inlet = INLET*b.s._ease(age/.32)
        distance = inlet*(1.-.38*collapse) + 6.*collapse
        wake.delta_location.z = 107.*collapse - distance
        wake.keyframe_insert('delta_location', index=2, frame=f)
        if source and neck:
            neck.outputs[0].default_value = distance
            neck.outputs[0].keyframe_insert('default_value', frame=f)
        if travel:
            travel.default_value = .74*distance/collapse if collapse else 107.*.74
            travel.keyframe_insert('default_value', frame=f)
    for fc in craft.curves(wake):
        if fc.data_path == 'delta_location':
            for pt in fc.keyframe_points:
                pt.interpolation = 'LINEAR'


def _sweep(tree):
    """Let the oncoming flow stretch the cooling side of the burst.

    The pressure crest keeps its short nose. Parcels downstream of the
    seam are swept aft, with a smooth change of speed across the seam.
    Map the volume boundary with the inverse of the shader coordinate.
    """
    obj = bpy.data.objects.get('BURST_Bloom')
    separate = next((n for n in tree.nodes if n.type == 'SEPXYZ'), None)
    if not obj or not separate:
        return
    t = sky._T(tree, 'S2_Stream_')
    z = separate.outputs[2]
    outlets = [link.to_socket for link in z.links]
    # The two opposing streams cool at different rates. Coordinate s is
    # along the fin diagonal, positive towards the lower pair.
    s = t.math('ADD', separate.outputs[0], separate.outputs[1])
    a, c, k = .955, .35, .30
    shear = t.ramp(s, -.95, .59, .082, c)
    radius = t.math('SQRT', t.math('MULTIPLY_ADD', z, z, k*k))
    offset = t.math('MULTIPLY', t.math('SUBTRACT', radius, k), shear)
    flow = t.math('MULTIPLY_ADD', z, a, offset)
    for socket in outlets:
        t.link(flow, socket)
    for v in obj.data.vertices:
        # Bound the guard by the last possible luminous part of the
        # pressure sheet (radial cutoff plus its largest displacement).
        r = (v.co.x*v.co.x+v.co.y*v.co.y)**.5
        if r > 1.74:
            v.co.x *= 1.74/r
            v.co.y *= 1.74/r
        slope = .082 + (c-.082)*b.s._ease((v.co.x+v.co.y+.95)/1.54)
        u = min(v.co.z, 1.50) + slope*k
        den = a*a-slope*slope
        v.co.z = (a*u-slope*(u*u+den*k*k)**.5)/den
    obj.data.update()


def _pulse():
    """Lose the white seam quickly once it has set the sheet aglow."""
    m = bpy.data.materials.get('BURST_EMIT_Bloom')
    if not m or not m.use_nodes:
        return
    tree = m.node_tree
    parts = {n.label:n for n in tree.nodes if n.label}
    if 'Seam' in parts:
        pulse = _weight(tree, parts['Seam'], 'Seam cooling')
        for f,k in ((35,1.), (38,1.), (42,.09), (45,.031), (50,.016)):
            pulse.default_value = k
            pulse.keyframe_insert('default_value', frame=f)
    coords = next((n for n in tree.nodes if n.type == 'TEX_COORD'), None)
    if 'Sheet' in parts and coords:
        _sweep(tree)
        # The paired jets are strongest on the -X +Y fin. Match the
        # integrated light to that asymmetry in the expanding motor frame.
        socket = _weight(tree, parts['Sheet'], 'Lobe balance')
        dot = tree.nodes.new('ShaderNodeVectorMath')
        dot.operation = 'DOT_PRODUCT'
        dot.inputs[1].default_value = (.707107, -.707107, 0.)
        tree.links.new(coords.outputs['Object'], dot.inputs[0])
        side = tree.nodes.new('ShaderNodeMapRange')
        side.interpolation_type = 'SMOOTHSTEP'
        tree.links.new(dot.outputs['Value'], side.inputs[0])
        for i,val in enumerate((-.47, .098, 2.42, .046), 1):
            side.inputs[i].default_value = val
        tree.links.new(side.outputs[0], socket)
        for i,node in enumerate((dot, side)):
            node.hide = True
            node.name = 'S2_Pair axis' if i == 0 else 'S2_Pressure'
            node.location = socket.node.location + Vector((-220*(2-i),-90))

        # The hot annulus has a continuous translucent middle. Let the
        # lower pair lag the advancing upper front, progressively more
        # with radius. All its ripples, lanes and cooling follow the bend.
        parts['Expansion channel'].inputs[3].default_value = .64
        parts['Pressure ridges'].inputs[2].default_value = 1.08
        _weight(tree, parts['Separation'], 'Spill').default_value = .60
        t = sky._T(tree, 'S2_Shear_')
        axis = t.vmath('DOT_PRODUCT', coords.outputs['Object'], (.707107,.707107,0.))
        lag = t.ramp(axis, -.17, .96, 0., .64)
        front = parts['Front'].outputs[0]
        outlets = [edge.to_socket for edge in front.links]
        swept = t.math('ADD', front, lag)
        for target in outlets:
            t.link(swept, target)
        for node in list(tree.nodes):
            if node.type == 'MIX_RGB' and node.inputs[0].is_linked and (
                    node.inputs[0].links[0].from_node == parts['Heat']):
                node.inputs[2].default_value = (1., .889, .784, 1.)
            if node.type == 'TEX_NOISE':
                size = node.inputs['Scale'].default_value
                if abs(size-26.) < .01 or abs(size-3.81) < .01:
                    v = node.inputs['Vector']
                    shift = t.vmath('MULTIPLY', v.links[0].from_socket, (1.,1.,4.28))
                    t.link(shift, v)


def _solids():
    """Resolve the small sources before the pressure front overtakes them."""
    # Keep comparable radiance at ALL eight throats. Only the outer
    # veil and the free ends of each pair differ strongly in projection.
    veil = (.153, .148, .81, .97, .35, .42, .045, .042)
    throat = (1.06, .95, .98, 1.08, .98, .96, .415, .428)
    for i, factor in enumerate(veil):
        mat = bpy.data.materials.get('BURST_EMIT_Retro' + str(i))
        if not mat or not mat.use_nodes:
            continue
        tree = mat.node_tree
        nozzle = next((n for n in tree.nodes if n.label == 'Nozzle'), None)
        trim = tree.nodes.get('Balance')
        if nozzle and trim and not trim.inputs[1].is_linked:
            trim.inputs[1].default_value *= factor
            _weight(tree, nozzle, 'Nozzle light').default_value = throat[i]/factor

    # Very oblique view of the four canted jets. Emphasise hot centres
    # at ignition, keep the actual exits, directions, clock and travel.
    # Return to the shared levels as the hydrogen spindle takes over.
    for i, factor in enumerate((.97, 1.06, 1.28, .92)):
        mat = bpy.data.materials.get('BURST_EMIT_Ullage' + str(i))
        if not mat or not mat.use_nodes:
            continue
        tree = mat.node_tree
        jet = next((n for n in tree.nodes if n.label == 'Exit profile'), None)
        if not jet:
            continue
        socket = _weight(tree, jet, 'Ignition')
        profile = tree.nodes.new('ShaderNodeMapRange')
        profile.name = 'S2_Luminous core'
        profile.location = socket.node.location + Vector((-200,-82))
        profile.hide = True
        profile.interpolation_type = 'SMOOTHSTEP'
        profile.inputs[1].default_value = .016
        profile.inputs[2].default_value = .485
        tree.links.new(jet.outputs[0], profile.inputs[0])
        tree.links.new(profile.outputs[0], socket)
        for f, shell, centre in ((31., .77*factor, 3.46*factor),
                                 (36., .77*factor, 3.46*factor),
                                 (51., 1., 1.51), (87., 1., 1.)):
            for inlet, value in zip((profile.inputs[3], profile.inputs[4]), (shell, centre)):
                inlet.default_value = value
                inlet.keyframe_insert('default_value', frame=f)


def _photometry(sc):
    sc.view_settings.exposure -= .14
    for lamp, stops in (('BASE_LAMP_Sun', .32), ('LOOK_Base heat', .14),
                        ('LOOK_Joint 0', -2.92), ('LOOK_Joint 1', -.90),
                        ('LOOK_Joint 2', -1.10), ('LOOK_Joint 3', -3.2)):
        obj = sc.objects.get(lamp)
        if obj and obj.type == 'LIGHT':
            obj.data.exposure += stops
    levels = {'FAN_EMIT_': 1.31, 'CORE_EMIT_Bloom': 1.87,
              'CORE_EMIT_Source': 1.36, 'BURST_EMIT_Bloom': 1.26,
              'HYDRO_EMIT_Spindle': 1.83, 'HYDRO_EMIT_Hydrogen': 1.65}
    for m in bpy.data.materials:
        if not (m.users and m.use_nodes):
            continue
        for stem, factor in levels.items():
            if m.name.startswith(stem):
                trim = m.node_tree.nodes.get('Balance')
                if trim and not trim.inputs[1].is_linked:
                    trim.inputs[1].default_value *= factor
                break
    _pulse()
    _solids()


def _integration(sc):
    """Do not march long, cold gas fields through other engines' burns.

    The guard meshes carry no surface. Fold them close to the source only
    while Thrust is zero, leaving full clearance for the shutter at each
    end of the light curve. The solids already have their own retirement.
    """
    def guard(obj, frames):
        if obj is None:
            return
        for f, scale in frames:
            obj.delta_scale = (scale,)*3
            obj.keyframe_insert('delta_scale', frame=f)
        for curve in craft.curves(obj):
            if curve.data_path == 'delta_scale':
                for pt in curve.keyframe_points:
                    pt.interpolation = 'LINEAR'

    for name in ('FAN_Wake', 'CORE_Bloom', *('CORE_Source%d' % i for i in range(1,5))):
        guard(sc.objects.get(name), ((33, 1.), (34, .004)))
    for name in ('HYDRO_Spindle', *('HYDRO_Hydrogen%d' % i for i in range(5))):
        guard(sc.objects.get(name), ((50, .004), (51, 1.)))
    for i in range(4):
        guard(sc.objects.get('BURST_Ullage%d' % i), ((29, .004), (30, 1.)))

    # A gas path can be several hundred metres long. Integrate the broad
    # pressure layers more coarsely than the bright, narrow throats.
    steps = {'FAN_EMIT_': 5., 'CORE_EMIT_': 3., 'HYDRO_EMIT_Spindle': 3.6,
             'BURST_EMIT_Retro': 26., 'BURST_EMIT_Bloom': 19.,
             'BURST_EMIT_Ullage': 8.}
    for mat in bpy.data.materials:
        if mat.name.startswith('BURST_EMIT_Retro') and mat.use_nodes:
            # The overlapping motor veils sit inside the much finer
            # pressure sheet. Filter only their sub-resolution octaves.
            for node in mat.node_tree.nodes:
                if node.type == 'TEX_NOISE':
                    node.inputs['Detail'].default_value = 2.
        for prefix, step in steps.items():
            if mat.name.startswith(prefix):
                mat.cycles.volume_step_rate = step
                break
    sc.cycles.volume_max_steps = 48
    sc.cycles.adaptive_min_samples = 16
    sc.cycles.filter_width = 1.85


def apply():
    sc = bpy.context.scene
    _head(sc.camera)
    _handles(sc)
    _cutoff(sc)
    _photometry(sc)
    _air(sc)
    filmlook.motion_blur(sc, shutter=.5)
    count = sc.cycles.samples
    filmlook.quality(sc, 'wide', threshold=.027)
    _integration(sc)
    sc.cycles.samples = count
    sc.frame_set(sc.frame_current)
