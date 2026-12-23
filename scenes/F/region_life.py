"""F • The checking impulses and tracking light.

The light is in the LM ascent frame. The flash stays on the flight model's
existing lens and node. For each -Z mouth the empty is the shot switch,
and a keyed radiance envelope sets the small differences between checks.
GAS_LEVEL trims all three checks together. The position and size of
the baffles follow the assembled JETS sectors. JETS owns the hardware.
No lamps, simulations, handlers, camera tracking or global scene changes.
"""
from math import atan2, cos, exp, pi, radians, sin, tan, tanh, tau
from random import Random

import bpy
import base
import shared


# The stock tracking head is a 134 mm diffuser on an eleven-pin flange.
PIN_SEED = 11071969
PINS = 11
POLISHED = (2, 7)
RIM_STEPS = 80
CAP_STEPS = 18
DIFFUSER_RINGS = 32
DIFFUSER_STEPS = 112
GLASS_ROUGHNESS = .127
GLASS_SAG_MM = 1.65
FLASH_TAIL = .0035  # fractional duration in the frame following the white peak

# Narrow end of the flight baffle on each side of the cabin.
GUARD_HALF = radians(23.5)
FLOW_STEPS = 36
FLOW_TAIL_STEPS = 14
# Ordered as base.QUADS. Length in m, relative radiance, spread factor,
# bias of the outer fan (radians). Front pair and rear pair differ.
FANS = (
    (.454, 1.08, 1.09, -.180),
    (.411,  .94, 1.06,  .145),
    (.405,  .98,  .97,  .000),
    (.441, 1.00, 1.00,  .000),
)
# Relative rise, settled level and end. Times and total impulse live in base.
PRESSURE = ((1.19, 1.03, .64), (.97, .84, .49), (1.15, .96, .51))
GAS_LEVEL = .218
REFLECTION_RANGE = (.147, .331)  # metres, full contribution to extinction


def _turn(k, name, parent, profile, material, *, gap=0, start=0, poles=None,
          n=RIM_STEPS):
    """Revolve a section of the lamp, radius/forward in mm. +Z faces out."""
    stride = n + (1 if gap else 0)
    rings = len(profile)
    angles = [start + (tau-gap)*i/n for i in range(stride)]
    vertices = [(r*.001*cos(a), r*.001*sin(a), z*.001)
                for r, z in profile for a in angles]
    faces = []
    for j in range(rings-1 if poles else rings):
        k1, k2 = j*stride, ((j+1)%rings)*stride
        for i in range(n):
            b = (i+1)%stride
            faces.append((k1+i, k1+b, k2+b, k2+i))
    if poles:
        # Close both faces of a clear cap with a pole at the optical axis.
        last = len(vertices)-stride
        pole = len(vertices)
        vertices.extend((0, 0, .001*z) for z in poles)
        for i in range(n):
            a = (i+1)%n
            faces.extend(((pole, a, i), (pole+1, last+i, last+a)))
    if gap:
        faces.append(tuple(j*stride for j in range(rings)))
        faces.append(tuple(j*stride+n for j in reversed(range(rings))))
    ob = k.mesh(name, vertices, faces, material, parent, smooth=True)
    ob.data.set_sharp_from_angle(angle=radians(40))
    return ob


def _node(tree, kind, x, y, label=''):
    node = tree.nodes.new('ShaderNode'+kind)
    node.location = (x, y)
    if label:
        node.label = label
    return node


def _in(tree, socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        tree.links.new(value, socket)
    else:
        socket.default_value = value


def _math(tree, op, a, b, x, y):
    m = _node(tree, 'Math', x, y)
    m.operation = op
    _in(tree, m.inputs[0], a)
    _in(tree, m.inputs[1], b)
    return m.outputs[0]


def _seat(k, hub):
    """Satin mounting flange closes the gap behind the eleven factory pins."""
    metal = k.mat('Alclad flange', '72706C', .36, .69, noise=46, bump=.000048)
    flange = _turn(k, 'Mounting flange', hub, [
        (128, -22), (129, -20.4), (129, -18.9), (128.6, -17.6),
        (121.9, -4.22), (119.8, -2.52), (103.2, -1.63), (99.2, .49),
        (97.1, 1.18), (96.2, 1.36), (95.9, .6), (95.8, -5.78), (89.2, -6.8),
        (89.2, -22)
    ], metal)
    # Very small deflections of the retaining face at the clamped seats.
    for vert in flange.data.vertices:
        p = vert.co
        if -.006 < p.z and .098 < p.xy.length < .124:
            phase = PINS*atan2(p.y, p.x)
            p.z -= .00029*(.5+.5*cos(phase))**4
    flange.data.update()
    # Thin cut edge at the shoulder and a dark return behind the seat.
    # Leave satin metal beneath the pins where the clamping load lands.
    cut = k.mat('Cut shoulder', 'A5A59E', .86, .37, noise=71)
    matte = k.mat('Recessed washer', '3B3531', .51, .65, noise=87)
    flange.data.materials.append(cut)
    flange.data.materials.append(matte)
    for f in flange.data.polygons:
        row = f.index//RIM_STEPS
        if row in (2, 8):
            f.material_index = 1
        elif row in (9, 10, 11):
            f.material_index = 2
    steel = k.mat('Darkened fasteners', '5A534F', .46, .59, noise=80)
    light = k.mat('Two polished heads', shared.DURAL, .84, .335)
    rng = Random(PIN_SEED)
    pins = sorted((o for o in base.collection('LIFE').objects
                  if o.name.startswith('LIFE_Beacon pin')), key=lambda o: o.name)
    assert len(pins) == PINS
    for i, pin in enumerate(pins):
        pin.material_slots[0].link = 'OBJECT'
        pin.material_slots[0].material = light if i in POLISHED else steel
        pin.rotation_euler.y = rng.uniform(-.5, .5)
        pin.location.y += rng.uniform(-.00214, -.00157)
        k._bevel(pin, .00088 if i in POLISHED else .00072)
        px = pin.location.x - base.BEACON[0]
        py = pin.location.z - base.BEACON[2]
        k.cyl('Pin seat', (px, py, -.00185), .00915, .002, matte, hub, n=16,
              bevel=.00035)


def _rim(k, hub):
    # Seat the rear shoulders in the existing dark port.
    alloy = k.mat('Turned cup', 'C4BFB2', .90, .28, noise=82)
    _turn(k, 'Reflector cup', hub, [
        (73.6, -4), (74.5, -2.6), (74.5, 6.4), (74.2, 6.85),
        (73.1, 6.85), (72.4, 6.7), (69.1, 6.1), (67.5, 5.4),
        (66.7, 4.2), (66.7, -4)
    ], alloy)
    gasket = k.mat('Glass bed', '292728', .12, .59)
    _turn(k, 'Rolled gasket', hub, [
        (89, -4.1), (89.8, -3.5), (89.2, 1), (82, 6), (79, 9.5),
        (73.5, 9.5), (72.8, 8.6), (72.8, 6.75), (74.4, 6.75), (74.4, -4.1)
    ], gasket)
    dull = k.mat('Dull retaining edge', '696560', .33, .67, noise=54)
    bezel = _turn(k, 'Split bezel', hub, [
        (94.8, -5.5), (95.5, -4.8), (95.5, 1.67), (95.1, 2.28),
        (84.2, 9.1), (82.6, 9.76), (75.7, 10.6), (73.9, 10.7),
        (72.6, 10.2), (72.3, 9.45), (78.4, 9.1), (89.4, -2.8)
    ], dull, gap=radians(2.9), start=radians(201.4))
    # Slope the ends into the split. The one bright line at the turned
    # lip stops short of the tool flats either side of this joint.
    bezel.data.materials.append(alloy)
    bezel.data.materials.append(gasket)
    for v in bezel.data.vertices:
        row, col = divmod(v.index, RIM_STEPS+1)
        if col in (0, RIM_STEPS) and 3 <= row <= 8:
            v.co.z -= .00116 if col==0 else .00077
    for f in bezel.data.polygons:
        row, col = divmod(f.index, RIM_STEPS)
        if col in (0, RIM_STEPS-1) or row>=8:
            f.material_index = 2
        elif row==6:
            f.material_index = 1
    bezel.data.update()


def _cover(k, hub):
    # Thin optical window. The two interfaces are treated as a single
    # specular film to pass direct strobe rays with minimal caustic noise.
    m = bpy.data.materials.new('LIFE_Fused silica')
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    out = _node(t, 'OutputMaterial', 540, 0)
    mix = _node(t, 'MixShader', 330, 0)
    t.links.new(mix.outputs[0], out.inputs[0])
    clear = _node(t, 'BsdfTransparent', -180, 40)
    clear.inputs[0].default_value = (.981, .991, .988, 1)
    shine = _node(t, 'BsdfAnisotropic', -180, -120, 'Polished outer surface')
    shine.inputs['Roughness'].default_value = GLASS_ROUGHNESS
    # A muted, slightly cool residual reflection off the coated glass.
    # The Sun skims this window at the end of the inspection turn.
    shine.inputs['Color'].default_value = (.101, .119, .145, 1)
    f = _node(t, 'Fresnel', -410, 230)
    f.inputs[0].default_value = 1.46
    g = _node(t, 'NewGeometry', -620, 470)
    front = _math(t, 'SUBTRACT', 1., g.outputs['Backfacing'], -410, 470)
    t.links.new(_math(t, 'MULTIPLY', front, f.outputs[0], 0, 230), mix.inputs[0])
    t.links.new(clear.outputs[0], mix.inputs[1])
    t.links.new(shine.outputs[0], mix.inputs[2])
    # A 2.6 mm pressed window, softly rolled at the seal. A shallow
    # crown avoids a second solar image spreading over the idle lamp.
    inner, outer = 7.10+GLASS_SAG_MM, 9.70+GLASS_SAG_MM
    r = [72*i/CAP_STEPS for i in range(1, CAP_STEPS+1)]
    profile = [(v, inner-GLASS_SAG_MM*(v/72)**2) for v in r] + [
        (72.65, 7.25), (73, 8.0), (73, 9.3), (72.6, 9.6)
    ] + [(v, outer-GLASS_SAG_MM*(v/72)**2) for v in reversed(r)]
    cap = _turn(k, 'Window', hub, profile, m, poles=(inner, outer))
    cap.name = 'LIFE_Tracking light • glass'
    for vert in cap.data.vertices:
        p = vert.co
        u, v = (p.x+.14*p.y)/.072, (p.y-.14*p.x)/.072
        edge = max(0, 1-(p.xy.length/.072)**2)
        # Both sides follow the same press. A shallow crease on the
        # lower shoulder sweeps the specular image across the flutes.
        fold = tanh(8.2*(u+.365+.35*v+.027*sin(5.7*v-.65)))
        p.z += (.00177*fold + .000088*sin(9*u+v+.53*sin(6*v)))*edge
    cap.data.update()


def _arc(x, y):
    """Distance in mm from the serpentine image in the fluted inner glass.
    The three slightly soft bands in LOOK 15 are visible in reflection,
    barely discernible head on. Their internal path is a reconstruction.
    """
    x, y = x+.15*y-1.0, y-.15*x+1.9

    def run(u, low, high):
        return ((x-u)**2 + (y-min(high, max(low, y)))**2)**.5

    d = min(run(-26, -28, 32), run(0, -28, 28), run(26, -31, 28))
    if y < -28:
        d = min(d, abs(((x+13)**2+(y+28)**2)**.5-13))
    if y > 28:
        d = min(d, abs(((x-13)**2+(y-28)**2)**.5-13))
    return d


def _diffuser():
    """Keep the stock strobe object, envelope and key socket. Press a slight
    relief in its front surface. Two attributes describe the same diffuser
    in incident light and in transmission from the flash tube behind it.
    """
    lamp = base.obj('LIFE_Tracking light')
    mesh = lamp.data
    n = DIFFUSER_STEPS
    mat = bpy.data.materials[base.STROBE]
    # Keep the source out of the global lamp sampler. The little cup still
    # reflects the flash via ordinary glossy paths.
    mat.cycles.emission_sampling = 'NONE'
    t = mat.node_tree
    p = t.nodes['Principled BSDF']
    white = tuple(p.inputs['Emission Color'].default_value)[:3]
    verts, faces, tints, energy = [], [], [], []

    def vertex(x, y, z, front):
        r2 = (x*x+y*y)/67**2
        d = _arc(x, y)
        # Frost and shallow flutes broaden the tube's image.
        rolled = exp(-(d/8.7)**2)
        e = max(0, 1-r2)
        # Broad scatter through the frosting overlaps the three runs.
        # Keep a narrower image of the tube inside that pool of light.
        pool = exp(-((x+4.+y*.14)/31.)**2-((y-3.)/44.)**2)
        core = exp(-(d/7.)**2)
        scat = (.26*pool + .33*core*pool**.47)*front
        scat *= e**2.92*(.74+.26*sin(x*.093+y*.034))
        # Feather the shoulders. A thin reflecting band runs across
        # one side of the curved inner prism, seen through the window.
        sheen = (.102 + (.418+.174*sin(x*.065+y*.041))*rolled)*e**.84*front
        light = (.0071 + .048*sheen, .0045 + .036*sheen, .0047 + .034*sheen, 1)
        z += front*(.38*rolled-.49+.061*cos(.23*x+.067*y))*e
        verts.append((x*.001, y*.001, z*.001))
        tints.append(light)
        energy.append(tuple(c*scat for c in white) + (1.,))

    # The common cylinder is 134 mm by 11 mm. Preserve the diameter, back
    # face and seating depth. Only the illuminated face gets a fine grid.
    rings = [(67, -5.5, 0), (67, 4.4, 0), (66.75, 5.12, 0)] + [
        (66.0*j/DIFFUSER_RINGS, 5.5, 1) for j in range(DIFFUSER_RINGS, 0, -1)]
    for j, (radius, z, front) in enumerate(rings):
        for i in range(n):
            theta = tau*i/n
            vertex(radius*cos(theta), radius*sin(theta), z, front)
            if j:
                a, b = j*n+i, j*n+(i+1)%n
                faces.append((a-n, b-n, b, a))
    tip = len(verts)
    vertex(0, 0, 5.5, 1)
    faces.extend((tip-n+i, tip-n+(i+1)%n, tip) for i in range(n))
    faces.append(tuple(reversed(range(n))))
    mesh.clear_geometry()
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.polygons.foreach_set('use_smooth', [True]*len(faces))
    mesh.set_sharp_from_angle(angle=radians(42))
    p.inputs['Roughness'].default_value = .54
    p.inputs['Metallic'].default_value = .095
    p.inputs['Specular IOR Level'].default_value = .041
    for i, (name, values, slot) in enumerate((
        ('LIFE_Frost', tints, 'Base Color'), ('LIFE_Tube', energy, 'Emission Color')
    )):
        attr = mesh.color_attributes.new(name=name, type='FLOAT_COLOR', domain='POINT')
        attr.data.foreach_set('color', [v for rgba in values for v in rgba])
        read = _node(t, 'VertexColor', -520, 260-i*490)
        read.layer_name = name
        color = read.outputs[0]
        if slot == 'Emission Color':
            color = _discharge(lamp, t, color)
        _in(t, p.inputs[slot], color)


def _discharge(lamp, tree, color):
    # Base keys the flash strength on the original Principled. Weight the
    # fraction of the shutter exposed by the brief tail on the next frame.
    # Store the weight on the lens so the base can re-key the material
    # whenever the shot changes. Strength stays at zero outside S3.
    name = 'LIFE_Exposure'
    for peak in base.FLASH:
        for dt, weight in ((-1, 0.), (0, 1.), (1, FLASH_TAIL), (2, 0.)):
            lamp[name] = weight
            lamp.keyframe_insert(data_path=f'["{name}"]', frame=peak+dt)
    lamp.animation_data.action.name = 'LIFE_Flash exposure'
    base._linear(lamp)
    duty = _node(tree, 'Attribute', -460, -470, 'Fraction of discharge')
    duty.attribute_type = 'OBJECT'
    duty.attribute_name = name
    scale = _node(tree, 'VectorMath', -230, -230)
    scale.operation = 'SCALE'
    _in(tree, scale.inputs[0], color)
    _in(tree, scale.inputs['Scale'], duty.outputs['Fac'])
    return scale.outputs[0]


def _gas_material():
    """A radiating column with no opaque or scattering component."""
    m = bpy.data.materials.new('LIFE_EMIT_Expansion')
    m.use_nodes = True
    m.cycles.emission_sampling = 'NONE'
    t = m.node_tree
    t.nodes.clear()
    # Project a chord through the thin fan. Each shell crossing samples
    # the gas at its own station. The two axial samples approximate the
    # column of light in a ray entering and leaving the diverging stream.
    g = _node(t, 'NewGeometry', -2240, 220)
    incoming = _node(t, 'VectorTransform', -2010, 0, 'View in nozzle frame')
    incoming.vector_type = 'VECTOR'
    incoming.convert_from = 'WORLD'
    incoming.convert_to = 'OBJECT'
    _in(t, incoming.inputs[0], g.outputs['Incoming'])

    def vec(op, a, b, x, y):
        node = _node(t, 'VectorMath', x, y)
        node.operation = op
        _in(t, node.inputs[0], a)
        if b is not None:
            _in(t, node.inputs[1], b)
        return node.outputs['Value' if op == 'DOT_PRODUCT' else 'Vector']

    lateral = vec('CROSS_PRODUCT', incoming.outputs[0], (0,0,1), -1810, -10)
    side = vec('NORMALIZE', lateral, None, -1610, 0)
    # The fan spreads farther on the free side of the shield. Use
    # the centre of the remaining cross section to measure ray offset.
    coords = _node(t, 'TexCoord', -2010, -233)
    centre = _node(t, 'Attribute', -2020, -600, 'Expansion into the free side')
    centre.attribute_name = 'LIFE_centroid'
    offset = vec('SUBTRACT', coords.outputs['Object'], centre.outputs['Vector'], -1750, -315)
    radius = vec('DOT_PRODUCT', side, offset, -1420, -5)
    waist = _node(t, 'Attribute', -1400, -240, 'Local column width')
    waist.attribute_name = 'LIFE_waist'
    r = _math(t, 'DIVIDE', radius, waist.outputs['Fac'], -1220, -15)
    sq = _math(t, 'MULTIPLY', r, r, -1020, -10)
    # The bright bore and the fainter outer gas expand together.
    # The wider Gaussian lets the edge disappear into the hull behind.
    core = _math(t, 'POWER', exp(-1.), sq, -844, -5)
    skirt = _math(t, 'POWER', exp(-.123), sq, -1050, -251)
    diffuse = _math(t, 'MULTIPLY', skirt, .202, -844, -225)
    falloff = _math(t, 'ADD', core, diffuse, -645, 0)
    # Fade right out at grazing incidence. No opaque skin at the outline.
    mu = vec('DOT_PRODUCT', g.outputs['Incoming'], g.outputs['Normal'], -1400, 495)
    # Reduce the weight of the near shell on rays sighting down the bore.
    # The annular exit stays visible through the gas even at the peak.
    front = _math(t, 'SUBTRACT', 1., g.outputs['Backfacing'], -1810, 310)
    bias = _math(t, 'MULTIPLY', front, .355, -1600, 235)
    weight = _math(t, 'SUBTRACT', 1., bias, -1390, 180)
    straight = _math(t, 'MULTIPLY', weight, mu, -1190, 310)
    inv = _math(t, 'SUBTRACT', 1., straight, -1010, 320)
    grazing = _math(t, 'POWER', inv, 2.25, -820, 320)
    edge = _math(t, 'SUBTRACT', 1., grazing, -630, 320)
    shape = _math(t, 'MULTIPLY', edge, falloff, -444, 285)
    column = _node(t, 'Attribute', -440, 0)
    column.attribute_name = 'LIFE_column'
    density = _math(t, 'MULTIPLY', shape, column.outputs['Fac'], -239, 160)
    f = _node(t, 'Value', -570, 576, 'Pressure envelope').outputs[0]
    for (a, b), (rise, coast, end) in zip(base.CHECK, PRESSURE):
        for frame, level in ((a-.55, 0), (a, rise*.57), (a+.88, rise), (a+2.6, coast),
                            (b-.94, coast*.96), (b, end), (b+.55, 0)):
            f.default_value = level*GAS_LEVEL
            f.keyframe_insert('default_value', frame=frame)
    t.animation_data.action.name = 'LIFE_Valve pressure'
    base._linear(t)
    # Other shots collapse the parent to 1e-5. Close the emission shader
    # too, even on local frame numbers shared with a checking pulse.
    axis = _node(t, 'VectorTransform', -1270, 792)
    axis.vector_type = 'VECTOR'
    axis.convert_from = 'OBJECT'
    axis.convert_to = 'WORLD'
    axis.inputs[0].default_value = (0, 0, 1)
    length = _node(t, 'VectorMath', -1060, 792)
    length.operation = 'LENGTH'
    _in(t, length.inputs[0], axis.outputs[0])
    opened = _math(t, 'GREATER_THAN', length.outputs['Value'], .05, -810, 781)
    gain = _math(t, 'MULTIPLY', opened, f, -315, 710)
    # Only the nearby nozzle and deflector may catch a reflection.
    ray = _node(t, 'LightPath', -1110, -450)
    gate = _node(t, 'MapRange', -890, -525, 'Local reflected light')
    gate.clamp = True
    _in(t, gate.inputs[0], ray.outputs['Ray Length'])
    for socket, value in zip(gate.inputs[1:5], (*REFLECTION_RANGE, 1., 0.)):
        socket.default_value = value
    # Enhance the change in reflected light along the small part of
    # the flow that grazes the shield. No luminous coating on the guard.
    impact = _node(t, 'Attribute', -870, -840)
    impact.attribute_name = 'LIFE_impact'
    # The shield sees a narrow strip of flow almost edge on. Give
    # these local bounce rays their own column integral. Never light the
    # distant ship, the deck or the camera from this grazing path.
    bounce = _math(t, 'SUBTRACT', 1., ray.outputs['Is Camera Ray'], -660, -440)
    local = _math(t, 'MULTIPLY', gate.outputs[0], bounce, -455, -465)
    hit = _math(t, 'MULTIPLY', impact.outputs['Fac'], 3.08, -440, -730)
    trace = _math(t, 'MULTIPLY', hit, local, -233, -590)
    near = _math(t, 'MAXIMUM', gate.outputs[0], ray.outputs['Is Camera Ray'], -255, -300)
    direct = _math(t, 'MULTIPLY', density, near, -49, 5)
    paths = _math(t, 'ADD', direct, trace, 125, -90)
    em = _node(t, 'Emission', 505, 100)
    _in(t, em.inputs['Strength'], _math(t, 'MULTIPLY', paths, gain, 308, 55))
    em.inputs[0].default_value = (.831, .902, 1., 1.)
    clear = _node(t, 'BsdfTransparent', 505, 285)
    add = _node(t, 'AddShader', 730, 205)
    _in(t, add.inputs[0], clear.outputs[0])
    _in(t, add.inputs[1], em.outputs[0])
    out = _node(t, 'OutputMaterial', 935, 205)
    _in(t, out.inputs[0], add.outputs[0])
    return m


def _bore(fan):
    """The gate scales depth and radius together. Keep the opening seated
    in its machined lip during each plateau, allowing an underfilled inlet
    on the two partial frames. Scale is relative to the parent switch.
    """
    for (a, b), pressure in zip(base.CHECK, PRESSURE):
        # Gas crosses the whole visible distance in a fraction of one
        # frame. Keep its reach through cutoff as the radiance dies.
        for frame, r, span in ((a-.5, 1.42, 1.59), (a, 1.39, 1.35),
                               (a+.25, 1.16, 1.14), (a+.5, 1., .985),
                               (a+1., 1.012, 1.0), ((a+b)*.5, 1.075, 1.07),
                               (b-.8, 1.12, 1.11), (b, 1.14, 1.12),
                               (b+.5, 1.14, 1.62)):
            fan.scale = (r, r, span*(.8+.2*pressure[1]))
            fan.keyframe_insert('scale', frame=frame)
    base._linear(fan)


def _sector(y):
    """Return upper hem height, radius, radial offset and roll.
    When JETS is absent the common Eagle has longer, unrolled guards.
    """
    if 'PROXY_JETS' in bpy.data.collections:
        return 1.185, .301, .305-.176*1.185, 0.
    height = 1.064 if y<0 else .946
    return height, .282, .307-height*tan(radians(10))-.005, radians(35)


def _guard(s, gap, sector, outboard, sideways):
    """Match the 10-degree cant and the curvature across the 47-degree
    sector. The forward and rear clearances to the rolled lips differ.
    The trace starts on approach and breaks up towards either end.
    """
    g = s-gap
    _, curve, x0, a = sector
    off = min(abs(sideways), curve*sin(GUARD_HALF))
    sag = curve - (curve*curve-off*off)**.5
    # Project the upper hem parallel to the jet. The oblique flow
    # breaks away from the flared sheet beyond its narrowest point.
    inner = x0 - cos(a)*sag
    # The outer layer flares in free space before turning along the hot
    # side of the sheet. Rolled edges are free to catch this oblique light.
    margin = inner-outboard-.0145
    near = g+sin(a)*sag
    # Past the rolled lip the end clevises take up the corners of
    # the sector. Leave room for both ferrules and their sloping stays.
    if a:
        corner = base.smooth((abs(sideways)-.043)/.041)
        margin -= corner*(.050 + .45*max(0., g))
    space = margin + 1.25*max(0., -near-.019)
    clipped = outboard + .5*(space-(space*space+.00016)**.5)
    width = base.smooth((sin(GUARD_HALF)*curve-abs(sideways)+.076)/.085)
    contact = width*exp(-((near+.065)/.101)**2)*base.smooth((.072-margin)/.071)
    return clipped, contact


def _check(k, mat, index, station):
    """One short expanding jet, starting a few centimetres inside the lip."""
    x, y, z = station
    mouth = k.empty('Check %d'%(index+1), (x, y, z-base.JET_EXIT), parent=base.obj(base.LM))
    base.timed_pulse(mouth, 'S2', base.CHECK)
    mouth.scale = (.00001,)*3    # park until base.setup_shot keys this switch
    length, level, spread, bias = FANS[index]
    az = atan2(y, x)
    dx, dy = cos(az), sin(az)
    sector = _sector(y)
    gap = z-base.JET_EXIT-(base.DECK+.04+sector[0])
    return_level = .78 if index == 1 else 1.
    axial = [-.052, -.030, -.014, -.003, 0, .008, .019, .032, .047, .064, .082]
    axial += [.082+(length-.082)*i/FLOW_TAIL_STEPS
              for i in range(1, FLOW_TAIL_STEPS+1)]
    pts, faces, column, trace, width, centre = [], [], [], [], [], []
    clear = sector[2]
    for j, s in enumerate(axial):
        u = max(0, s)/length
        # Angular spread and thinning in a vacuum. No supersonic shock
        # diamonds or long trails. Ease out the optically negligible tail.
        # The baffled flow opens more freely across the guard than
        # towards it. Let the guard take the outer edge only.
        bore = .066 + min(0, s)*.33
        lateral = bore + .242*spread*(1.-exp(-2.18*u))
        radius = bore + .146*spread*(1.-exp(-2.28*u))
        fall = (1.-u**2.13)**2/(1.+17.6*max(0, s))**1.245
        inner = base.smooth((s+.045)/.059)
        # Keep the exit centred. The edge towards the shield is
        # truncated while the unobstructed side continues to expand.
        shift = .84*max(0., radius-clear)*base.smooth((s+.082)/gap)
        for i in range(FLOW_STEPS):
            theta = tau*i/FLOW_STEPS
            side = lateral*sin(theta)
            radial, impact = _guard(s, gap, sector, radius*cos(theta), side)
            pts.append((radial*dx-side*dy, radial*dy+side*dx, -s))
            centre.extend((-shift*dx, -shift*dy, 0.))
            angle = cos(theta-bias)
            # Unequal expansion into the free side and along the shield.
            width.append((.020 + .219*max(s,0.)*spread)*(1.-.23*u*angle))
            column.append(.635*level*inner*fall*(1.+.34*sin(theta-bias)*u))
            trace.append(impact*return_level*max(0., angle)**1.65)
            if j:
                b = j*FLOW_STEPS
                h = b+(i+1)%FLOW_STEPS
                faces.append((b+i, h, h-FLOW_STEPS, b+i-FLOW_STEPS))
    fan = k.mesh('Free expansion', pts, faces, mat, mouth, smooth=True)
    fan.visible_shadow = False
    fan.visible_volume_scatter = False
    for name, data in [('LIFE_column', column), ('LIFE_impact', trace),
                       ('LIFE_waist', width)]:
        attr = fan.data.attributes.new(name, 'FLOAT', 'POINT')
        attr.data.foreach_set('value', data)
    attr = fan.data.attributes.new('LIFE_centroid', 'FLOAT_VECTOR', 'POINT')
    attr.data.foreach_set('vector', centre)
    _bore(fan)


def build():
    k = base.kit('LIFE')
    lamp = base.obj('LIFE_Tracking light')
    hub = k.empty('Tracking head', base.BEACON, rot=(pi/2, 0, 0), parent=lamp.parent)
    _seat(k, hub)
    _rim(k, hub)
    _cover(k, hub)
    _diffuser()
    mat = _gas_material()
    for index, station in enumerate(base.QUADS):
        _check(k, mat, index, station)
