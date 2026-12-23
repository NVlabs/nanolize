"""S3 | White light outside the limb, with the Moon as the sole occultor.

The luminous sector is far beyond both lunar positions.  Its polar basis is
fixed by the two mid-look sightlines, then the whole assembly rides base.track.
The short passages on either side of the cut are reconstructed. The inner
peak and the fainter slanting wings are baked into the same radiance field.
One material per look.  Its unlinked Emission strength is the exposure trim.
"""
from math import radians, tan
import bpy
from mathutils import Vector
import numpy as np
import base
import shared

# No random texture or seeds. Heights in lunar radii, angles in radians
# about the Moon from the projected Sun, positive towards screen CCW.
EPOCHS = ('M88', 'M13')
N_ARC, N_DEPTH = 196, 82
HALF_SECTOR = 1.40
INNER, OUTER = -.068, .51
LOG_FIELDS = ('CORONA_LogRadianceA', 'CORONA_LogRadianceB')
# Chebyshev extrema include both ends of each take and limit overshoot.
PHASES = .5 - .5*np.cos(np.linspace(0., np.pi, 3*len(LOG_FIELDS)))
SOLAR_RGB = (1., .970, .936)

# Nominal edge radiance, fractional change in burial depth, then two
# endpoint bearings before the chord is registered to the shared Sun.
# Only the radiance changes relative to the rolling tangent cone.
CONTACT = {
    'M88': (.461, .282, -.086, .052),
    'M13': (.425, -.248, .092, -.056),
}

# Solar bearings, e-folding angular widths and fractional excess light.
# The broad fans overlap, with a quieter hollow near one shoulder.
SHEETS = {
    'M88': ((-1.32, .34, .23), (-.93, .198, -.143), (-.524, .28, .34),
            (-.234, .135, .096), (.252, .195, -.164), (.735, .24, .154),
            (.929, .084, .112), (1.04, .321, .395), (1.42, .206, -.177)),
    'M13': ((-1.41, .28, .18), (-1.16, .20, -.11), (-.716, .348, .394),
            (-.531, .119, .136), (-.27, .226, -.102), (.165, .267, .194),
            (.559, .210, -.175), (.86, .39, .25), (1.43, .39, -.13))
}
LEAN = {'M88': .34, 'M13': -.42}


def _smooth(x):
    t = np.clip(x, 0., 1.)
    return t*t*(3. - 2.*t)


def _bell(x, width):
    return np.exp(-(x / width)**2)


def _plumes(key, x, y):
    """Wide fingers of unequal reach, opening from below the horizon."""
    r = np.hypot(x, y)
    az = np.arctan2(y, x) + LEAN[key]*r
    # Integrate each sheet over a narrow distribution of bearings
    # through the depth of the corona. Suppress sharp notches near
    # the hidden disc while keeping the diffuse tips distinct.
    blur = .083 + .101*_bell(r, .223)
    excess = np.zeros_like(az)
    for p, w, strength in SHEETS[key]:
        spread = np.hypot(w, blur)
        excess += (strength*w/spread)*_bell(az-p, spread)
    return 1. + (.62 + .548*_smooth((r-.153)/.298))*excess


def _near(key, x, y, gap):
    # Steep inner corona right against the silhouette. A slower component
    # survives longer at glancing angles to the solar radial direction.
    spread = 1.21 if key == 'M88' else .87
    r2 = (x/gap)**2 + (y/(spread*gap))**2
    return .804*r2**-2.69 + .196*r2**-1.285


def _far(key, x, p, gap, h, burial):
    # In the broad component the two wings separate as rays clear
    # the Sun. The wider, dimmer part reaches farther along the limb.
    # p is the bearing relative to the instantaneous solar centre.
    if key == 'M88':
        slope = np.tanh(4.8*p)
        width = .408 - .049*slope
        reach = .195 + .029*slope
        lean, bias, tail = .531, -.021, .702
    else:
        slope = np.tanh(4.2*p)
        width = .321 + .031*slope
        reach = .184 - .028*slope
        lean, bias, tail = -.393, .035, .588
    z = .43*x + .57*(burial + h)
    s = p*(1. + .34*h) - lean*h
    front = _bell(s - bias, width)
    skirt = _bell(s - 1.9*bias, tail)
    depth = ((reach**2 + gap**2)/(reach**2 + z*z))**2.09
    return depth*(.793*front + .207*skirt)


def _source(key, gap, phase):
    """Straight passage across the tangent plane in complex coordinates."""
    _, excursion, angle0, angle1 = CONTACT[key]
    # The Sun-facing axis is real and the perpendicular axis imaginary.
    # The sheets retain their bearings as the limb cuts across them.
    # Register the chord to the exact projected Sun at the mid-frame.
    start = (1. - gap*(1.-.5*excursion))*np.exp(1j*angle0)
    end = (1. - gap*(1.+.5*excursion))*np.exp(1j*angle1)
    return (start + phase*(end-start))*(1.-gap)/(.5*(start+end))


def _lobe(key, a, h, gap, phase):
    """Log radiance from the hidden Sun, including behind the Moon."""
    flux = CONTACT[key][0]
    centre = _source(key, gap, phase)
    burial = 1. - abs(centre)
    x = (1.+h)*np.cos(a) - centre.real
    y = (1.+h)*np.sin(a) - centre.imag
    # Continue both terms at negative height. Only the Moon clips the field.
    core = _near(key, x, y, gap)*_bell(h, .34)
    wing = _far(key, x, a-np.angle(centre), gap, h, burial)
    # The broader part loses contrast more gently with separation.
    mix, exponent = (.119, 1.11) if key == 'M88' else (.099, 1.19)
    envelope = (1.-mix)*core + mix*wing*(gap/burial)**exponent
    value = flux*envelope*_plumes(key, x, y)
    # Only the outermost, already dark margins fade to the log floor.
    feather = _smooth((HALF_SECTOR-np.abs(a))/.50) * _smooth((OUTER-h)/.193)
    return np.log(np.maximum(1.e-15, value*feather))


def _weights(t):
    """Lagrange weights for the sampled passage, baked once per frame."""
    result = []
    for i, phase in enumerate(PHASES):
        other = np.delete(PHASES, i)
        result.append(np.prod((t-other)/(phase-other)))
    return result


def _optics(key):
    """Interpolate the angular field in log light, in space and in time."""
    mat = bpy.data.materials.new('CORONA_EMIT_' + key)
    mat.use_nodes = True
    mat.cycles.emission_sampling = 'NONE'
    nt = mat.node_tree
    nt.nodes.clear()

    def shader(kind, x, caption, y=0):
        n = nt.nodes.new('ShaderNode' + kind)
        n.label = caption
        n.location = (x, y)
        n.width = 188
        return n

    # Six exposure profiles on two vector attributes keep the peak
    # travelling smoothly when it passes the shallower sheets.
    total = shader('Math', -711, 'Log radiance')
    total.operation = 'ADD'
    start, end = base.SPAN[key]
    weights = {f: _weights((f-start)/(end-start)) for f in range(start-2, end+3)}
    for i, label in enumerate(LOG_FIELDS):
        y = 145 - i*295
        field = shader('Attribute', -1180, 'Solar field', y)
        field.attribute_name = label
        blend = shader('VectorMath', -946, 'Occultation depth', y)
        blend.operation = 'DOT_PRODUCT'
        nt.links.new(field.outputs['Vector'], blend.inputs[0])
        nt.links.new(blend.outputs['Value'], total.inputs[i])
        socket = blend.inputs[1]
        for f, w in weights.items():
            socket.default_value = w[3*i:3*i+3]
            socket.keyframe_insert('default_value', frame=f)
        base.interp(nt, (socket.path_from_id('default_value'),))
    nt.animation_data.action.name = 'CORONA_' + key + '.Occultation'
    linear = shader('Math', -468, 'Scene linear')
    linear.operation = 'EXPONENT'
    nt.links.new(total.outputs[0], linear.inputs[0])
    white = shader('VectorMath', -225, 'Scattered sunlight')
    white.operation = 'SCALE'
    white.inputs[0].default_value = SOLAR_RGB
    nt.links.new(linear.outputs[0], white.inputs['Scale'])
    emission = shader('Emission', 21, 'Fan exposure')
    emission.inputs['Strength'].default_value = 1.
    nt.links.new(white.outputs['Vector'], emission.inputs['Color'])
    out = shader('OutputMaterial', 260, 'Camera only')
    nt.links.new(emission.outputs[0], out.inputs['Surface'])
    return mat


def _fan(key, col):
    k = shared._Kit('CORONA_' + key)
    k.collection = col
    root = k.empty('Axis')
    c = Vector(base.DIR[key]).normalized()
    sun = Vector(base.SUN[key]).normalized()
    u = (sun - c*c.dot(sun)).normalized()
    v = u.cross(c).normalized()
    aperture = tan(radians(base.ARCS[key]*.5))
    radius = base.CORONA_RANGE * aperture
    gap = 1. - tan(c.angle(sun)) / aperture
    # Finer grid near tangent and peak, coarser where the gradient is low.
    z = np.linspace(-1., 1., N_ARC+1)
    a = HALF_SECTOR * (.43*z + .57*z**3)[None, :]
    y = np.linspace(0., 1., N_DEPTH+1)
    h = INNER + (OUTER-INNER)*(.48*y + .52*y*y)[:, None]
    radial = np.cos(a).T*np.array(u) + np.sin(a).T*np.array(v)
    xyz = radius * (1.+h)[:, :, None] * radial[None, :, :]
    stride = N_ARC+1
    faces = [(j, j+stride, j+stride+1, j+1)
             for j in range(N_DEPTH*stride) if j % stride < N_ARC]
    fan = k.mesh('Light', xyz.reshape(-1, 3).tolist(), faces, _optics(key), root)
    for i, label in enumerate(LOG_FIELDS):
        fields = [_lobe(key, a, h, gap, p) for p in PHASES[3*i:3*i+3]]
        attr = fan.data.attributes.new(label, 'FLOAT_VECTOR', 'POINT')
        attr.data.foreach_set('vector', np.stack(fields, axis=-1).astype(np.float32).ravel())
    # Transparent pane crossings preserve the camera ray. No bounced
    # illumination, specular hits, shadowing, atmospheric or solar layers.
    fan.visible_diffuse = fan.visible_glossy = False
    fan.visible_transmission = fan.visible_volume_scatter = False
    fan.visible_shadow = False
    base.track(root, key, base.CORONA_RANGE)


def build():
    col = base.group('CORONA')
    for key in EPOCHS:
        _fan(key, col)
