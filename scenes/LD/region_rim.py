"""Scene D. The incandescent mixing layer of the F-1 cluster.

The ten downstream energy sources live in shared.launch_gas(kind='rim').
This package supplies two local Mantaflow bakes and shapes the radiance
of their hot gas. CORE supplies the straight supersonic spine; the smoke
left in the air and the high translucent exhaust belong to WAKE and FAN.
"""
import base as b
import shared as s

# Keep these parameters stable when grading. Gas caches depend on them.
STATIONS = 10
RES = {'S2': 297, 'S4': 330}
PREROLL = {'S2': 72, 'S4': 86}
SEED = {'S2': 506, 'S4': 613}
SWIRL = {'S2': .705, 'S4': .77}
BURN = {'S2': .702, 'S4': .65}
DETAIL = 1
# Measured in the tracking views. The pressure correction acts on the
# actual grid, so the cooling ramps use its *unscaled* local coordinates.
LOW_SCALE = (.90, .90, .975)
SPREAD = 1.819
PENETRATION = 1.26
LATE_GAIN = .86


def _domain(sid):
    # Trim the cold empty ends of RIM_BOX. Both grids have room for
    # entrainment outside the luminous part and beyond extinction.
    top = b.RIM_BOX[1][2]
    half, bottom = (33., -490.) if sid == 'S2' else (b.RIM_BOX[1][0] / 2., -484.)
    return ((-half, -half, bottom), (half, half, top))


def _material(sid):
    # A thin layer, with substantial optical depth only through the middle
    # of the flame. Radiance follows the temperature response in gas.py.
    if sid == 'S2':
        style = dict(emission=43., t_lo=775., flame_density=.085, density=.074,
                     glow=0., flame_gamma=1.12, edge=(1., .502, .002),
                     heart=(1., .909, .018))
    else:
        style = dict(emission=54., t_lo=750., flame_density=.095, density=.05,
                     glow=0., flame_gamma=1.22, edge=(1., .39, .009),
                     heart=(1., .857, .115))
    return s.exhaust_material('RIM_EMIT_' + sid, kind='rim', stack=b.body(sid), **style)


def _flow(sid, mat):
    root = s.launch_gas('RIM_EMIT_' + sid, kind='rim', stack=b.body(sid),
                        obstacles=(), box=_domain(sid), res=RES[sid],
                        warm=PREROLL[sid], swirl=SWIRL[sid], burn=BURN[sid],
                        detail=DETAIL, threads=8, seed=SEED[sid], look=mat,
                        **b.clock(sid))
    root['energy_stations'] = STATIONS
    return root


def _window(nt, a, b, values, label):
    # Recalibrate one of the six distinct windows in shared._cooling.
    # Identify the original interval, independent of translated node names.
    node = next(n for n in nt.nodes if n.type == 'MAP_RANGE'
                and abs(n.inputs[1].default_value - a) < .01
                and abs(n.inputs[2].default_value - b) < .01)
    for i, x in enumerate(values, 1):
        node.inputs[i].default_value = x
    node.label = label
    return node.inputs[0].links[0].from_socket


def _ramp(nt, a, b, low, high, signal, label):
    node = nt.nodes.new('ShaderNodeMapRange')
    node.interpolation_type = 'SMOOTHSTEP'
    for i, x in enumerate((a, b, low, high), 1):
        node.inputs[i].default_value = x
    node.label = label
    nt.links.new(signal, node.inputs[0])
    return node.outputs[0]


def _math(nt, op, *values):
    node = nt.nodes.new('ShaderNodeMath')
    node.operation = op
    for i, x in enumerate(values):
        if isinstance(x, float):
            node.inputs[i].default_value = x
        else:
            nt.links.new(x, node.inputs[i])
    return node.outputs[0]


def _trim(nt, socket, *factors):
    signal = socket.links[0].from_socket
    for k in factors:
        signal = _math(nt, 'MULTIPLY', signal, k)
    nt.links.new(signal, socket)


def _mixing(nt, z, raw):
    # Let the hot gas saturate softly across the injection stations.
    # Air entrained between dense streams burns in the outer folds.
    sinks = [link.to_socket for link in raw.links]
    hot = _ramp(nt, .02, .925, 0., 1., raw, 'Temperature response')
    # Leaner gas under high dynamic pressure still burns in the thin
    # wrinkles where it meets the air. Let those edges show in the glare.
    front = _ramp(nt, -169., -92., .925, .496, z, 'Thin mixed edge')
    nt.links.new(front, hot.node.inputs[2])
    for sink in sinks:
        nt.links.new(hot, sink)
    rich = _ramp(nt, .71, .97, 0., 1., raw, 'Low oxygen')
    aft = _ramp(nt, -418., -272., .88, 0., z, 'Late mixing')
    return _math(nt, 'SUBTRACT', 1., _math(nt, 'MULTIPLY', aft, rich))


def _in_air(root, mat):
    nt = mat.node_tree
    root.scale = LOW_SCALE
    next(n for n in nt.nodes if n.type == 'TEX_COORD').object = root
    tint = next(n for n in nt.nodes if n.type == 'MIX_RGB')
    tint.inputs[1].default_value = (1., .39, .005, 1.)
    _window(nt, -344., -80., (-337., -168., 0., 1.), 'Hot gold to orange')
    _window(nt, -351., -107., (-296., -68., .25, 1.), 'Dilution')
    _window(nt, -200., -65., (-202., -64., .248, .087), 'Reacting layer')
    _window(nt, -420., -355., (-433., -375., 0., 1.), 'Last incandescent fragments')
    r = _window(nt, 8.9, 19.6, (6.18, 17.65, 1., 0.), 'Cold outer eddies')
    z = _window(nt, -369., -172., (-381., -261., 1., .149), 'Growing soot')
    fall = next(n for n in nt.nodes if n.label == 'Cold outer eddies')
    shade = _ramp(nt, -168., -98., 17.65, 14.33, z, 'Fringe cooling')
    nt.links.new(shade, fall.inputs[2])
    glow = next(n for n in nt.nodes if n.type == 'PRINCIPLED_VOLUME')
    raw = next(n for n in nt.nodes if n.type == 'ATTRIBUTE'
               and n.attribute_name == 'flame').outputs['Fac']
    _trim(nt, glow.inputs['Emission Strength'], _mixing(nt, z, raw))

    # Quenching on the last few diameters. The last light survives in
    # narrow concentrations of hot flame, with cold gas between them.
    quench = _ramp(nt, -398., -291., .998, 0., z, 'Oxygen exhausted')
    cool = _ramp(nt, .777, .897, 1., 0., raw, 'Dark folds')
    outer = _ramp(nt, 3.7, 13., 0., .87, r, 'Peripheral losses')
    # Keep the last burning fragments visible against the dark wake.
    remnant = _ramp(nt, -392., -278., 2.65, 1., z, 'Late flame in soot')
    _trim(nt, glow.inputs['Emission Strength'], remnant,
          _math(nt, 'SUBTRACT', 1., _math(nt, 'MULTIPLY', quench, cool)),
          _math(nt, 'SUBTRACT', 1., _math(nt, 'MULTIPLY', quench, outer)))

    # The hot soot absorbs more blue than red. Keep that optical depth
    # inside the luminous margin. Fade the moving smoke into WAKE.
    ab = next(n for n in nt.nodes if n.type == 'VOLUME_ABSORPTION')
    ab.inputs['Color'].default_value = (.772, .768, .009, 1.)
    pigment = _ramp(nt, -145., -45., 36., .43, z, 'Depth of hot particles')
    tail = _ramp(nt, -326., -193., .10, 1., z, 'Cooling soot')
    dilute = _ramp(nt, .25, .83, .08, 1., raw, 'Soot dilution')
    edge = _ramp(nt, 6.7, 12.8, 1., .016, r, 'Thin on the periphery')
    fade = _ramp(nt, b.TRAIL_Z - 75., b.TRAIL_Z - 5., 0., 1., z, 'Transfer to WAKE')
    cutoff = _ramp(nt, 20., 29., 1., 0., r, 'Perimeter dilution')
    _trim(nt, glow.inputs['Density'], fade, cutoff)
    _trim(nt, ab.inputs['Density'], _math(nt, 'MULTIPLY', pigment, tail),
          dilute, edge, cutoff, fade)


def _stream_edges(nt, r, z, power):
    # Oxygen-limited combustion moves to the exterior of the plume.
    centre = _ramp(nt, 5.8, 9.6, 1., 0., r, 'Rich heart')
    opening = _ramp(nt, -140., -38., .994, 0., z, 'Opening lanes')
    loss = _math(nt, 'SUBTRACT', 1., _math(nt, 'MULTIPLY', centre, opening))

    # In body coordinates the four outer F1_XY sources lie on diagonals.
    # Prefer the shear on those streams. The multiplier can only brighten
    # or dim the simulated flame where combustion is still taking place.
    x, y, _ = z.node.outputs
    off = _math(nt, 'ABSOLUTE', _math(nt, 'SUBTRACT',
                _math(nt, 'ABSOLUTE', x), _math(nt, 'ABSOLUTE', y)))
    ridges = _ramp(nt, .18, 4.43, 4.35, .022, off, 'Outer F-1 streams')
    weight = _ramp(nt, -167., -39., .99, 0., z, 'Separate combustion zones')

    # The central path loses luminosity earlier at lower air pressure.
    for frame, t in b.samples('S4'):
        u = s._ease((t - 87.8) / 4.1)
        for output, index, value in ((opening, 1, -149. + 61.*u),
                                     (opening, 3, .91 + .086*u),
                                     (weight, 1, -175. + 52.*u),
                                     (weight, 3, .863 + .137*u),
                                     (ridges, 2, 4.43 - 1.4*u)):
            socket = output.node.inputs[index]
            socket.default_value = value
            socket.keyframe_insert('default_value', frame=frame)
    blend = nt.nodes.new('ShaderNodeMix')
    blend.data_type = 'FLOAT'
    blend.inputs['A'].default_value = 1.
    nt.links.new(weight, blend.inputs['Factor'])
    nt.links.new(ridges, blend.inputs['B'])
    # Expansion concentrates the delayed combustion at the interface.
    # The four streams hold the edges open after the centre goes pale.
    skirt = _ramp(nt, 7.1, 10.8, 0., 1., r, 'Air contact at low pressure')
    inlet = _ramp(nt, -53., -18., 1., 0., z, 'Opening shoulders')
    exit_ = _ramp(nt, -112., -64., 0., 1.65, z, 'Mixing front')
    shoulder_gain = exit_.node.inputs[4]
    for frame, t in b.samples('S4'):
        shoulder_gain.default_value = .69+1.82*s._ease((t-88.4)/3.13)
        shoulder_gain.keyframe_insert('default_value', frame=frame)
    hot = _math(nt, 'MULTIPLY', skirt, _math(nt, 'MULTIPLY', inlet, exit_))
    _trim(nt, power, loss, blend.outputs['Result'], _math(nt, 'ADD', hot, 1.))


def _high(root, mat):
    b.pressure_rim(root, width=SPREAD, length=PENETRATION, gain=LATE_GAIN)
    nt = mat.node_tree
    tint = next(n for n in nt.nodes if n.type == 'MIX_RGB')
    tint.inputs[1].default_value = (1., .608, .213, 1.)
    _window(nt, -344., -80., (-202., -43., 0., 1.), 'Softening ivory to gold')
    _window(nt, -351., -107., (-189., -92., .65, 1.), 'Dilution')
    _window(nt, -200., -65., (-141., -32., .49, .38), 'Reacting layer')
    z = _window(nt, -420., -355., (-255., -173., 0., 1.), 'Hot remnants')
    r = _window(nt, 8.9, 19.6, (9.43, 14.70, 1., 0.), 'Cold outer eddies')
    power = next(n for n in nt.nodes if n.type == 'EMISSION').inputs['Strength']
    _trim(nt, power, _ramp(nt, -37., -9., 1., 0., z, 'Gradual entrainment'))
    _stream_edges(nt, r, z, power)


def build():
    for sid in b.views('S2', 'S4'):
        with b.package('RIM', sid):
            mat = _material(sid)
            root = _flow(sid, mat)
            # Transfer the resolved gas heat to the faster shear layer.
            import region_rim_transport
            region_rim_transport.attach(root, sid)
            (_in_air if sid == 'S2' else _high)(root, mat)
            # Wider integration steps along the ray leave the full
            # .84 m resolution across the plume. S4 uses finish.py.
            if sid == 'S2':
                for ob in root.children:
                    if ob.type == 'VOLUME':
                        ob.data.render.step_size = 1.9
