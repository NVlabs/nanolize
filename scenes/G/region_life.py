"""G • LIFE — short settling jets, descent engine ignition and trim.

The gas is optically thin. A ray through one tapered field adds only its
integrated line emission. There is no surface reflection, absorption,
volume sampling, compositor effect or ambient light. All times are G keys.
For grading, scale the Radiance keys on each LIFE_EMIT_ material separately
from Bright zone and Inlet irregularity. The lamp is the only other source.

Use the dimensions from shared.eagle with its own copy of base.dps_rotation.
The small outlet, shield and metal returns are in the spacecraft frame.
Only the main gas, wall return and baffled lamp follow the steering pivot.
"""
from math import atan2, cos, exp, pi, sin, sqrt, tan, tau
from random import Random

import bpy
from mathutils import Matrix, Vector

import base
import shared

SEED = 1023258
DOWN = tuple(range(len(base.RCS)))
# Right aft (+Y), right forward (-Y). Opposing angular impulses, in order.
TRIM = (1, 0)
PULSE_WIDTH = (2.30, 1.48, 3.14)
# Paired valves share an impulse. The luminous tail at an individual
# outlet depends on residual fuel film and need not last equally long.
TAIL_DELAY = ((.08, .43, .31, .00), (.39, .08, .04, .29), (.06, .56, .45, .0))
RCS_EXIT = .065      # clear of the flared mouth and turned inner edge
SETTLE_REACH, TRIM_REACH, DPS_REACH = .74, .792, 2.24
SETTLE_FLARE = (.50, .44, .53, .47)
SETTLE_WEIGHT = (1., .95, .89, .97)
# Thicknesses, angles and the section profile below follow shared.eagle.
FIELD_SIDES = 96
GUARD_Z, GUARD_TOP = 3.27, 1.185
GUARD_ANGLE = 8*.0512
BORE_SIDES = RIB_SIDES = 36
RIB_COUNT = 4
NICKEL_STEPS = (30, 12)
DPS_SIDES, DPS_STATIONS = 128, 54
DPS_DEPTH = base.DPS[2] - base.BELL[2]
DPS_RADIUS = base.LM_BELL_D / 2
GUARD_STEPS = (24, 27)
GUARD_TILT = .176
# Scene-linear scales, adjusted at the single-Sun exterior exposure.
ULLAGE_LIGHT = .140
TRIM_LIGHT = .149
GUARD_LIGHT = .142
BORE_LIGHT = .144
NICKEL_LIGHT = .144
THROAT_LIGHT = .136
GAS_LIGHT = .0154
CORE_W = .48
# Distance of the radiating centroid below the injector and its transverse
# offset. The short initial excursion is a reconstruction of light-off.
CORE_PATH = ((-1,.305,.012,.020),(0,.382,.015,.052),(1,.553,-.006,-.014),
             (2,.517,.002,-.027),(3,.463,.012,.029),(5,.482,.003,.015),
             (8,.446,-.004,.008),(12,.462,.007,.024),(15,.451,.011,.015),
             (19,.459,.009,.026),(21,.464,.004,.017),(24,.452,.013,.012),
             (28,.463,.009,.021),(33,.452,.006,.013),(37,.46,.009,.019))


def _pressure(j, correction=False):
    """Valve command and tail, sampled in the exposure of each frame."""
    if correction:
        index = TRIM.index(j)
        width = (2.84, 1.74)[index]
        firings = [(base.CORRECTIONS[index], width, (1., .71)[index])]
    else:
        firings = zip(base.ULLAGE, PULSE_WIDTH, (.95, .81, 1.))
    keys = [(1, 0.)]
    for i,(g, width, peak) in enumerate(firings):
        w = width if correction else width + TAIL_DELAY[i][j]
        for dt, level in ((-.58, 0.), (0, 1.), (.34*w, .92),
                          (.68*w, .68), (w, .12), (w+.54, 0.)):
            keys.append((g+dt, level*peak))
    return keys


def _settle_profile(pressure):
    # Relative luminous reach during the shutter. The changing brightness
    # distribution follows the valve, not the transit time of the gas.
    reach = []
    for g, level in pressure:
        index = max(0, sum(g > t-1 for t in base.ULLAGE)-1)
        factor = (.79,.44,1.)[index]
        reach.append((g, factor*level))
    return reach


def _main_pressure():
    # A short emission transient at the 13 percent setting. These levels
    # describe brightness. Full braking occurs behind the cabin cut.
    g = base.PDI
    level = [(1, 0.), (g-.5, 0.), (g, .83), (g+1, 1.), (g+2, .86),
            (g+4, .65), (g+7, .57), (g+10, .59), (g+13, .571),
            (g+17, .579), (g+21, .565), (g+26, .59), (g+30, .573),
            (g+36, .58), (base.FULL-1, .58), (base.FULL, .95),
            (base.FULL+5, .90)]
    # A little unevenness in the light seen during each shutter interval.
    # No oscillation of the gimbal, and no change in the commanded throttle.
    keys = level[:4]
    for f in range(g+2, base.FRAMES['S1']+2):
        t = f-g
        fine = .068*sin(2.27*t+.15*sin(.72*t)) + .038*sin(2.92*t+.55)
        keys.append((f, base.interp(f, level)*(1.+fine)))
    return keys + level[-3:]


def _emissive(sh, pressure, strength, tint, attenuation=None):
    """Transparent path plus emission. Allow real returns in nearby metal."""
    m = sh.mat
    m.cycles.emission_sampling = 'NONE'
    m.name = 'LIFE_EMIT_' + m.name.split('.', 1)[1]
    em = sh.node('Emission', 0)
    sh.put(em, 'Color', tint)
    gain = sh.ramp('Radiance', [(g, a*strength) for g,a in pressure])
    gain.node.location = (-730, 350)
    if attenuation is not None:
        gain = sh.math('MULTIPLY', gain, attenuation, -1)
    sh.put(em, 'Strength', gain)
    add = sh.node('AddShader', 1)
    sh.put(add, 0, sh.node('BsdfTransparent', 0).outputs[0])
    sh.put(add, 1, em.outputs[0])
    sh.end(add)
    for fc in m.node_tree.animation_data.action.fcurves:
        fc.extrapolation = 'CONSTANT'
    return m


def _column(sh, r, flare, length, guards, offset, pressure, depth, wide_trim):
    """Integrate a divergent stream along the actual Cycles ray.

    z increases downstream. R=r+k*z. For distance s on the camera ray
    from the first intersection, substitute u=s/R. The normalized radial
    vector then becomes q+u*v, a line across the unit disc. The integrand
    (r/R)^3 (1-z/L) (1-|xy/R|^2)^2 ds/r becomes a degree-five polynomial.
    Three-point Gaussian quadrature is exact for that DPS profile. The
    gentler RCS falloff below uses the same rule as an approximation.
    """
    m, v = sh.math, sh.v
    k = flare
    geo = sh.node('NewGeometry', -24)
    tr = sh.node('VectorTransform', -23)
    tr.vector_type, tr.convert_from, tr.convert_to = 'VECTOR','WORLD','OBJECT'
    sh.put(tr, 0, geo.outputs['Incoming'])
    d = v('SCALE', tr.outputs[0], -1., -22)
    p = sh.node('TexCoord', -22).outputs['Object']
    xy, axis = (1,1,0), (0,0,1)
    z = v('DOT_PRODUCT', p, axis, -21)
    dz = v('DOT_PRODUCT', d, axis, -21)
    R = m('ADD', r, m('MULTIPLY', k, z, -20), -19)
    inv = m('DIVIDE', 1., R, -18)
    q = v('SCALE', v('MULTIPLY', p, xy, -20), inv, -17)
    vz = m('MULTIPLY', k, dz, -18)
    speed = v('SUBTRACT', v('MULTIPLY', d, xy, -18), v('SCALE', q, vz, -16), -15)
    # Clip the chord to the side and end faces. Never add a second path
    # on the far surface, and keep grazing rays finite.
    a = m('SUBTRACT', 1., v('DOT_PRODUCT', q, q, -16), -15, True)
    b = m('MULTIPLY', -1., v('DOT_PRODUCT', q, speed, -14), -13)
    c = m('MAXIMUM', 1e-8, v('DOT_PRODUCT', speed, speed, -14), -13)
    disc = m('ADD', m('MULTIPLY', b, b, -12), m('MULTIPLY', a, c, -12), -11)
    side = m('DIVIDE', m('ADD', b, m('SQRT', disc, step=-10), -9), c, -8)
    def bound(distance, rate, step):
        # On entry the distance to that very plane is zero. Ignore
        # it if the ray is parallel to it or receding from it.
        away = m('LESS_THAN', rate, 1e-7, step-2)
        return m('DIVIDE', m('MAXIMUM', distance, away, step-1),
                 m('MAXIMUM', rate, 1e-7, step-1), step)
    front = bound(z, m('MULTIPLY', -r, dz, -18), -16)
    rear = bound(m('SUBTRACT', length, z, -18), m('MULTIPLY', r+k*length, dz, -18), -16)
    cap = m('MINIMUM', front, rear, -15)
    for n,limit in guards:
        gap = m('SUBTRACT', limit, v('DOT_PRODUCT', p, n, -20), -19)
        rate = m('ADD', m('MULTIPLY', R, v('DOT_PRODUCT', d, n, -20), -18),
                 m('MULTIPLY', vz, gap, -17), -16)
        cap = m('MINIMUM', cap, bound(gap, rate, -14), -13)
    u = m('MAXIMUM', 0., m('MINIMUM', cap, side, -7), -6)
    # Normalised position and change across this ray segment.
    end = v('SCALE', speed, u, -5)
    height = m('SUBTRACT', 1., m('DIVIDE', z, length, -18), -17)
    loss = m('MULTIPLY', m('MULTIPLY', k+r/length, dz, -16), u, -5)
    # Use the middle of the ray segment to sample a slightly streaky variation.
    centre = v('ADD', q, v('SCALE', end, .5, -4), -3)
    # Exposure integrates most of the flow. Tiny changes in the profile
    # break symmetry at ignition without implying a slow cloud or eddies.
    jet = r == RCS_EXIT
    phases = [(1,0), (base.PDI+2,1.8), (base.FRAMES['S1']+1,2.5)]
    if guards:
        phases = [(g+dt,2.27*i+.389*dt) for i,g in enumerate(base.ULLAGE) for dt in (0.,3.)]
    elif jet:
        phases = [(g+dt,1.21*i+.41*dt) for i,g in enumerate(base.CORRECTIONS[:2]) for dt in (0.,3.)]
    shift = sh.ramp('Inlet irregularity', [(f,offset[2]+s) for f,s in phases])
    shift.node.location = (-235*5,250)
    if jet:
        # The angular pattern alone would keep every outward ray of
        # light ruler straight. Vary its weight with distance along
        # the chord too, measured in physical space at the midpoint.
        du = m('MULTIPLY',u,.5,-5)
        step = m('DIVIDE',m('MULTIPLY',R,du,-4),
                 m('SUBTRACT',1.,m('MULTIPLY',vz,du,-5),-4),-3)
        mid = m('ADD',z,m('MULTIPLY',dz,step,-2),-1)
        shift = m('ADD',shift,m('MULTIPLY',mid,.77,-1),0)
    field = sh.xyz(offset[0], offset[1], shift, -3)
    turbulence = sh.field(v('ADD',centre,field,-2),2.27 if jet else 3.3,2.4,-1)
    px,py = (.27,.34) if jet else (.19,.23)
    lean = v('DOT_PRODUCT',centre,(px*cos(offset[0]),py*sin(offset[1]),0.),-2)
    var = sh.remap(turbulence,.24,.76,.47 if jet else .68,1.37,1)
    skew = m('ADD',var,lean,2)
    if jet:
        valve = sh.ramp('Valve opening', pressure)
        valve.node.location = (4*235, 440)
        closure = m('SUBTRACT',1.,valve,5)
        skew = m('MAXIMUM',skew,.12,3)
        # The streamlines touching the shield spread across the face.
        # Let small inlet asymmetries persist to the edge of the column.
        if guards:
            # Event duration gives the short middle valve opening a
            # tightly confined hot region. Much of the light of the
            # last pulse reaches the wider part of the shield.
            wing = sh.remap(depth,.10,1.,1.40,.0,4)
            splay = m('ADD',sh.remap(skew,.58,1.31,1.61,.99,4),wing,5)
            apex = sh.remap(depth,.10,1.,.897,.638,4)
            cutoff = sh.remap(depth,.10,1.,.78,.13,4)
        else:
            splay = sh.remap(skew,.58,1.31,2.37 if wide_trim else 3.28,
                             1.47 if wide_trim else 2.09,4)
            # The brighter core is compact at full impulse. The rim
            # cools first as mass flow falls, particularly downstream.
            rolloff = sh.remap(skew,.61,1.38,.69,.38,4)
            fade_rate = m('ADD',rolloff,m('MULTIPLY',.62,closure,5),6)
    samples = []
    for abscissa, weight in ((.5-sqrt(.15), 5/18), (.5, 8/18), (.5+sqrt(.15), 5/18)):
        pos = v('ADD', q, v('SCALE', end, abscissa, -4), -3)
        radial = m('SUBTRACT', 1., v('DOT_PRODUCT', pos, pos, -2), -1, True)
        fade = m('SUBTRACT', height, m('MULTIPLY', loss, abscissa, -4), -3)
        fade = m('MAXIMUM', fade, 0., -2)
        if not jet:
            radial = m('MULTIPLY', radial, radial, 0)
        else:
            radial = m('POWER', radial, splay, 5)
            # Blend a longer-lived inverse-square component into the jets.
            expansion = m('SUBTRACT', 1., m('MULTIPLY',
                         m('MULTIPLY', u, vz, -5), abscissa,-4),-3)
            remaining = m('DIVIDE', fade, m('MAXIMUM', 1e-6, expansion, -2), -1)
            term = m('DIVIDE', remaining, m('MULTIPLY', r, inv, -2), 0)
            mix = .95 if guards else .48
            fade = m('ADD', m('MULTIPLY', mix, term, 1),
                             m('MULTIPLY', 1.-mix, fade, 1), 2)
            if guards:
                # The peak of the near-exit light moves back toward the
                # valve at low pressure. Stagger the hot spot on the guard.
                boost = sh.remap(remaining,apex,.994,3.04,.34,5)
                edge = sh.remap(remaining,.01,cutoff,.12,1.,5)
                radial = m('MULTIPLY', radial, m('MULTIPLY',boost,edge,6), 7)
            else:
                # Gradually extinguish the very faint distal part of the
                # wisp. Angular differences feather the end of the pulse.
                edge = sh.remap(remaining,0.,fade_rate,.015,1.,7)
                edge = m('MULTIPLY',edge,edge,8)
                radial = m('MULTIPLY', radial, edge, 9)
        samples.append(m('MULTIPLY', m('MULTIPLY', weight, fade, 3), radial, 4))
    integral = m('ADD', samples[0], m('ADD', samples[1], samples[2], 5), 6)
    area = m('POWER', m('MULTIPLY', r, inv, -16), 2., -15)
    one_side = m('SUBTRACT', 1., geo.outputs['Backfacing'], -20)
    path = m('MULTIPLY', m('MULTIPLY', one_side, area, -14), u, -4)
    result = m('MULTIPLY', m('MULTIPLY', path, integral, 7), skew, 8)
    if not jet:
        # An excess of light from the hot axis falls off quickly as it
        # expands. Away from the mouth even a black sky stays almost clear.
        near = sh.remap(height,.42,.94,0.,1.,9)
        radius_squared = v('DOT_PRODUCT',centre,centre,8)
        core = sh.remap(radius_squared,.0,.47,1.,0.,9)
        band = m('MULTIPLY',near,core,10)
        result = m('MULTIPLY',result,m('ADD',.86,band,11),12)
    else:
        # As a valve closes, the bright central region weakens before
        # the more divergent light at the walls. Use the actual impulse
        # keys, without slowing the gas down to a visible travel speed.
        centreline = v('DOT_PRODUCT',centre,centre,4)
        spread = sh.remap(centreline,.01,.46,.63 if guards else .92,1.29,5)
        shape = m('ADD',valve,m('MULTIPLY',spread,closure,6),7)
        result = m('MULTIPLY',result,shape,8)
        if not guards:
            # Weight the light just beyond the turned edge. Suppress
            # the far tail as the valve closes.
            skin = sh.remap(mid,.012,.39,1.46 if wide_trim else 1.39,
                            1. if wide_trim else .93,9)
            result = m('MULTIPLY',result,skin,10)
        # Soft shoulder on nearly axial lines of sight.
        fall = m('POWER', result, 5., 9)
        divisor = m('POWER', m('ADD', 1., fall, 10), .2, 11)
        result = m('DIVIDE', result, divisor, 12)
    for n in sh.nodes:
        n.location.x -= 15*235
    return result


def _hull(radius, flare, reach, guards):
    """Clip the frustum against the same planes used for ray integration."""
    n = FIELD_SIDES
    pts = [Vector((r*cos(tau*i/n),r*sin(tau*i/n),z))
           for r,z in ((radius,0.),(radius+reach*flare,reach)) for i in range(n)]
    faces = [(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
    faces.extend((tuple(reversed(range(n))), tuple(range(n, n+n))))
    for normal, limit in guards:
        norm = Vector(normal)
        signed = [p.dot(norm)-limit for p in pts]
        clipped, crossings = [], {}
        for face in faces:
            keep = []
            for i,j in zip(face,face[1:]+face[:1]):
                if signed[i] <= 0.:
                    keep.append(i)
                if (signed[i] > 0.) != (signed[j] > 0.):
                    edge = min(i,j), max(i,j)
                    if edge not in crossings:
                        crossings[edge] = len(pts)
                        ratio = signed[i]/(signed[i]-signed[j])
                        pts.append(pts[i].lerp(pts[j],ratio))
                    keep.append(crossings[edge])
            if len(keep) >= 3:
                clipped.append(tuple(keep))
        # Close the cut with a single outward face, sorting around its centre.
        if crossings:
            centre = sum((pts[i] for i in crossings.values()), Vector()) / len(crossings)
            x = norm.orthogonal().normalized()
            y = norm.normalized().cross(x)
            def angle(i):
                p = pts[i]-centre
                return atan2(p.dot(y), p.dot(x))
            clipped.append(tuple(sorted(crossings.values(),key=angle)))
        faces = clipped
    used = sorted(set(i for face in faces for i in face))
    to_local = {j:i for i,j in enumerate(used)}
    return [pts[j] for j in used], [tuple(to_local[i] for i in face) for face in faces]


def _shield_planes(lip_z):
    # Two chords, under the 47-degree sector of shared.eagle. Make room
    # for the full circular outlet above the shield, even on the front
    # pair where there is a longer gap. Local +X points radially outboard.
    half_chord = tan(GUARD_ANGLE*.5)
    h = lip_z-GUARD_Z
    offset = .305-GUARD_TILT*h-.004
    clear = max(offset,RCS_EXIT*sqrt(1.+half_chord**2)+.001)
    slope = GUARD_TILT-(clear-offset)/(h-GUARD_TOP)
    return [((1.,sign*half_chord,-slope),clear) for sign in (-1.,1.)]


def _intervals(o, pressure):
    """Clear inactive gas completely to preserve the transparent path budget."""
    o.visible_shadow = False
    for i, (g, power) in enumerate(pressure):
        if power:
            continue
        if not i or pressure[i-1][1]:
            o.hide_render = True
            o.keyframe_insert('hide_render', frame=g)
        if i+1 < len(pressure) and pressure[i+1][1]:
            o.hide_render = False
            o.keyframe_insert('hide_render', frame=g)
    for fc in o.animation_data.action.fcurves:
        for pt in fc.keyframe_points:
            pt.interpolation = 'CONSTANT'


def _stream(k, name, origin, rotation, parent, radius, flare, reach, tint,
            strength, pressure, guards=(), wide_trim=False):
    sh = shared._Flow(k, name)
    rng = Random(SEED+sum(map(ord,name)))
    off = tuple(rng.uniform(0.,100.) for _ in range(3))
    depth = None
    if guards:
        depth = sh.ramp('Settling reach', _settle_profile(pressure))
        depth.node.location = (3*235,440)
    density = _column(sh, radius, flare, reach, guards, off, pressure, depth, wide_trim)
    if guards:
        # The shorter pulse has less of the pale core. The remaining
        # light warms the swaged edge as the valve closes.
        tint = sh.mix(depth,(1.,.535,.337,1.),tint,-3)
    mat = _emissive(sh, pressure, strength, tint, density)
    # The closed hull finds the ray entry. It has no scattering surface.
    pts, faces = _hull(radius, flare, reach, guards)
    o = k.mesh(name, pts, faces, mat, parent)
    o.location = origin
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = rotation
    _intervals(o, pressure)
    return o


def _patch(k, name, parent, pressure, gain, verts, faces, colours, tint=None):
    sh = shared._Flow(k, name)
    attr = sh.node('Attribute', -2)
    attr.attribute_name = 'LIFE_fluence'
    attr.location = (-960, 220)
    rgb = attr.outputs['Color']
    mat = _emissive(sh, pressure, gain, tint(sh, rgb) if tint else rgb)
    o = k.mesh(name, verts, faces, mat, parent)
    _intervals(o, pressure)
    data = o.data.color_attributes.new(name=attr.attribute_name, type='FLOAT_COLOR', domain='POINT')
    data.data.foreach_set('color', [v for rgb in colours for v in (*rgb, 1.)])
    return o


def _nozzle_clock(jet):
    # The gas is aligned radially on the spacecraft. Match the azimuth
    # of the facets to the revolved sheet in the thruster frame.
    q = jet.rotation_quaternion
    direction = q @ Vector((0.,0.,1.))
    rot = q.inverted() @ direction.to_track_quat('Z','Y')
    ux = rot @ Vector((1.,0.,0.))
    return atan2(ux.y,ux.x)


def _rib_returns(pts, faces, colours, phase, jet, count):
    """The outer four rib bevels catch light. Keep the return just
    clear of the cobalt-alloy face, including the narrow seventh land.
    """
    phi = _nozzle_clock(jet)
    levels = ((.00261,.0014,.0),(.00299,.0033,1.),(.00163,.0049,.68),(.00196,.006,0.))
    for i in range(count):
        rib = 7-i
        r = .032+rib*.00529
        z = .088+rib*.01715-.222
        begin = len(pts)
        # Turn from the tip of the narrow land into the flank. Stay just
        # proud of the metal. Values are returns within the bore material.
        for row,(dr,dz,w) in enumerate(levels):
            for t in range(RIB_SIDES):
                a = phi+tau*t/RIB_SIDES
                pts.append(((r+dr)*cos(a),(r+dr)*sin(a),z+dz))
                sheen = w*(.94-.19*i)*(.58+.29*cos(2*a+phase)+.13*sin(5*a+.4*i))
                colours.append((sheen,.71*sheen,.53*sheen))
                if row:
                    p = begin+(row-1)*RIB_SIDES
                    u = p+t
                    v = p+(t+1)%RIB_SIDES
                    faces.append((u,u+RIB_SIDES,v+RIB_SIDES,v))


def _bore(k, j, pulse, jet, trim=False):
    """Spill inside the small cobalt-alloy extension and over its swaged edge."""
    pts, faces, rgb = [], [], []
    start = Random(SEED-j).uniform(0., tau)
    # Radius, distance behind the swaged lip and amount of return.
    # Lay the light along the detailed profile of ASCENT, starting well
    # inside the dark throat. The opening narrows to 137 mm in the roll.
    phi = _nozzle_clock(jet)
    inner = ((.0281,.129,.51),(.0334,.111,.68),(.0495,.068,.86),
             (.0563,.047,.71),(.0619,.027,.5),(.0656,.011,.62),
             (.0667,.0032,.79),(.06755,.0011,.47),(.0683,-.0002,.22))
    rings = inner + ((.0694,-.00034,.91),(.0707,.00057,.98),(.07288,.00267,.81),
                     (.07337,.0039,.28),(.07314,.00533,.0))
    for i, (r,d,w) in enumerate(rings):
        for t in range(BORE_SIDES):
            a = phi+tau*t/BORE_SIDES
            pts.append((r*cos(a), r*sin(a), -d))
            weight = (.55+.21*cos(a-start)+.16*sin(5*a-start+2*d)+
                      .093*cos(9*a-start+10*d))*w
            if i>=len(inner):
                weight = w*(.51+.36*cos(a-start)+.12*cos(3*a+1.7))
            elif not trim:
                weight *= .64
            rgb.append((weight,weight*.69,weight*.51))
            if i:
                p = (i-1)*BORE_SIDES+t
                q = (i-1)*BORE_SIDES+(t+1)%BORE_SIDES
                faces.append((p,p+BORE_SIDES,q+BORE_SIDES,q))
    _rib_returns(pts,faces,rgb,start,jet,RIB_COUNT)
    _patch(k, jet.name.split('.')[-1]+' bore', jet, pulse, BORE_LIGHT, pts, faces, rgb)


def _nickel_tint(sh, rgb, pressure):
    """View-dependent broken glints. A folded sheet sees the near end
    of the jet directly where the short extension does not overshadow it.
    """
    v,m = sh.v,sh.math
    p = sh.node('TexCoord',-13).outputs['Object']
    geo = sh.node('NewGeometry',-13)
    # The hood axes are parallel to LM axes.
    # Distinct pressure histories move the bright return across
    # adjacent creases. The fabric itself stays fixed to its head.
    z = sh.ramp('Jet centroid', [(g,-base.JET_LIP-.032-.233*w)
                                 for g,w in _settle_profile(pressure)])
    source = sh.xyz(0.,0.,z,-13)
    L = v('NORMALIZE',v('SUBTRACT',source,p,-12),step=-11)
    H = v('NORMALIZE',v('ADD',L,geo.outputs['Incoming'],-10),step=-9)
    N = geo.outputs['Normal']
    cosine = m('MAXIMUM',0.,v('DOT_PRODUCT',N,H,-8),-7)
    nl = m('MAXIMUM',0.,v('DOT_PRODUCT',N,L,-8),-7)
    flash = m('POWER',cosine,22.,-6)
    diffuse = m('MULTIPLY',.32,nl,-6)
    glint = m('ADD',diffuse,m('MULTIPLY',.97,flash,-5),-4,True)
    return v('SCALE',rgb,glint,-2)


def _formed_nickel(k, j, hood):
    """Read the built nickel contours if available. Store only the small
    underside light footprints, in our own frame. No foreign datablock
    is changed or retained. Fall back to the shared seat in a proxy build.
    """
    mesh = hood.data
    if not mesh.materials:
        return False
    pts, faces, colours = [], [], []
    indices = {}
    for f in mesh.polygons:
        if f.center.z > -.112 or f.center.x > .46 or f.normal.z > -.14:
            continue
        if f.material_index >= len(mesh.materials):
            continue
        mat = mesh.materials[f.material_index]
        if not mat or 'nickel' not in mat.name.lower():
            continue
        face = []
        for i in f.vertices:
            if i not in indices:
                p = mesh.vertices[i].co
                indices[i] = len(pts)
                # Fractions of a mm above the wrinkled face. Let the tabs,
                # bands and attachment plates interrupt the return.
                pts.append((p.x,p.y,p.z-.00058))
                radius = (p.x*p.x+p.y*p.y)**.5
                edge = base.smooth((.45-radius)/.179)*base.smooth((radius-.073)/.068)
                w = edge * base.smooth((-p.z-.11)/.031)
                colours.append((w,.61*w,.355*w))
            face.append(indices[i])
        faces.append(face)
    if not faces or len(faces)>1280:
        return False
    pressure = _pressure(j)
    pulse = [(g,a**1.32) for g,a in pressure]
    ob = _patch(k,'Nickel return %d'%(j+1),None,pulse,NICKEL_LIGHT,
                pts,faces,colours,tint=lambda sh,c: _nickel_tint(sh,c,pressure))
    ob.location = base.RCS[j]
    return True


def _nickel(k, j):
    """Soft broken specular returns on the underside of two quad blankets.
    Follow the rotated .43 x .31 nickel skin, away from its curved edge.
    """
    hood = bpy.data.objects.get('ASCENT_Skin.Thermal hood %d'%j)
    if (hood and hood.type=='MESH' and hood.parent and
            (hood.parent.location-Vector(base.RCS[j])).length<.001 and
            _formed_nickel(k,j,hood)):
        return
    x,y,z = base.RCS[j]
    sx, sy = (1 if x>0 else -1), (1 if y>0 else -1)
    nx,ny = NICKEL_STEPS
    pts, faces, colours = [], [], []
    for ix in range(nx+1):
        u = -.178 + .28*ix/nx
        for iy in range(ny+1):
            v = -sy*(.044+.080*iy/ny)
            pts.append((u,v,0.))
            # Wide reflection divided by a narrow crease.
            if j == 0:
                line = .078-.16*(u+.08)+.006*sin(52*u)
                w = exp(-((u+.099)/.067)**2-((v-line)/.016)**2)
                w += .42*exp(-((u+.053)/.054)**2-((v-line+.018)/.009)**2)
            else:
                line = -.108+.008*sin(45*u-.3)
                w = exp(-((u+.106)/.042)**2-((v-line)/.016)**2)
                w += .36*exp(-((u-.01)/.043)**2-((v-line)/.009)**2)
            w *= (1.-.61*exp(-((u-.45*v+.108)/.007)**2))*(.78+.22*cos(151*u-102*v))
            w *= base.smooth((ny-iy)/2)*base.smooth(iy/2)*base.smooth(ix/2)
            colours.append((w,.68*w,.46*w))
            if ix*iy:
                i = len(pts)-1
                faces.append((i-ny-2,i-ny-1,i,i-1))
    phase = _pressure(j)
    keys = [(g, w**2) for g,w in phase]
    o = _patch(k, 'Nickel return %d'%(j+1), None, keys, NICKEL_LIGHT, pts, faces, colours)
    o.location = (x-.272*sx,y-.067*sy,z-.1441)
    o.rotation_euler.z = sx*sy*.25


def _downjet(k, j):
    x,y,z = base.RCS[j]
    lip = (x,y,z-base.JET_LIP)
    outward = Vector((x,y,0)).normalized()
    down = Vector((0,0,-1))
    rot = Matrix((outward, down.cross(outward), down)).transposed().to_quaternion()
    jet = _stream(k, 'Settle %d'%(j+1), lip, rot, None, RCS_EXIT,
            SETTLE_FLARE[j], SETTLE_REACH, (1., .814, .713, 1.),
            ULLAGE_LIGHT*SETTLE_WEIGHT[j], _pressure(j), _shield_planes(lip[2]))
    _bore(k, j, _pressure(j), jet)


def _correction(k, j):
    x,y,z = base.RCS[j]
    direction = Vector((0., 1. if y>0 else -1., 0.))
    lip = Vector((x,y,z)) + base.JET_LIP*direction
    # The second trim has broader edges and most of its light at
    # the lip. Both impulses retain the same maximum radiance scale.
    wide = j == TRIM[1]
    jet = _stream(k, 'Trim %d'%(j+1), lip, direction.to_track_quat('Z','X'), None,
            RCS_EXIT, .595 if wide else .57, TRIM_REACH, (1., .74, .59, 1.),
            TRIM_LIGHT, _pressure(j, True), wide_trim=wide)
    _bore(k, j, _pressure(j, True), jet, trim=True)


def _guard_edge(j, pts, faces, colours, phase):
    """Small arcs on the rolled binding. The main break is the end
    of the support, and a narrower shadow comes from a baffle lug.
    All points are in the guard's radial frame, on the side facing gas.
    """
    levels = ((-1.59,0.),(-1.15,.41),(-.67,.87),(-.22,.98),
              (.33,.75),(1.05,.32),(1.58,0.))
    def arc(position, radius, axis, ray, weight, previous):
        axis = axis.normalized()
        forward = (ray - axis.dot(ray)*axis).normalized()
        tangent = axis.cross(forward)
        for col,(t,gain) in enumerate(levels):
            i=len(pts)
            pts.append(position+radius*(forward*cos(t)+tangent*sin(t)))
            w=weight*gain
            colours.append((w,.666*w,.378*w))
            if previous and col:
                last = i-len(levels)
                faces.append((last-1,last,i,i-1))

    # Folded top above the silver backing. The centre is interrupted
    # by the sleeve. Follow the 301 mm radius of the narrow end.
    h=GUARD_TOP
    focus=Vector((0.,0.,base.RCS[j][2]-base.JET_LIP-GUARD_Z-.041))
    for i in range(37):
        f = i/18.-1.
        a = f*GUARD_ANGLE
        p=Vector((.313+.301*(cos(a)-1)-GUARD_TILT*h,.301*sin(a),h))
        gap = 1.-.85*exp(-((f-.32*sin(phase))/.14)**2)
        w = (.7+.25*cos(6*f+phase))*gap*base.smooth((1.-abs(f))/.27)
        arc(p,.0082,Vector((-sin(a),cos(a),0)),focus-p,w,i)

    # The two rails run away from the exit, turning away from light.
    for side in (-1.,1.):
        a=GUARD_ANGLE*side
        tangent=Vector((.176+.4974*(cos(a)-1),.4974*sin(a),-1))
        for i in range(21):
            f=i/20.
            h=GUARD_TOP-.558*f
            r=.301+.4974*(GUARD_TOP-h)
            p=Vector((.313+r*(cos(a)-1)-GUARD_TILT*h,r*sin(a),h))
            gap=1.-.82*exp(-((f-.28-.066*side)/.051)**2)
            w=gap*(1-f)**2*(.73+.22*sin(7*f+side*phase))
            ray=Vector((0.,0.,h+.079))-p
            arc(p,.0096,tangent,ray,w,i)

        # Crescent of returned light along the inner face of each 22 mm
        # diagonal brace, interrupted first by the cap and then the lug.
        # The arm endpoints are the shared.eagle support in guard axes.
        tip = Vector((.313+.301*(cos(a)-1)-GUARD_TILT*GUARD_TOP,
                      .301*sin(a),GUARD_TOP))
        bearing = (Vector((-.521,side*.44,-.15))-tip).normalized()
        for i in range(22):
            f = i/21.
            p = tip + bearing*(.079+.49*f)
            gap = 1.-.94*exp(-((f-.13+.06*side)/.036)**2)
            shine = .71+.24*sin(5*f+side*phase)
            w = gap*shine*(1.-f)**1.63*base.smooth(18*f)
            ray = Vector((0.,0.,p.z+.127))-p
            arc(p,.0118,bearing,ray,w,i)


def _guard_tint(sh, rgb, pressure, azimuth):
    # The expanding gas lights successive parts of the rolled binding
    # and the diagonal supports. Keep two separate narrow shadow gaps.
    p = sh.node('TexCoord',-12).outputs['Object']
    h = sh.v('DOT_PRODUCT',p,(0.,0.,-1.),-11)
    cross = sh.v('DOT_PRODUCT',p,(0.,1.,0.),-11)
    centre = sh.ramp('Guard footprint',[(g,-GUARD_TOP+.020+.22*w)
                                      for g,w in _settle_profile(pressure)])
    s = sh.math('ADD',h,sh.math('MULTIPLY',cross,.48*sin(azimuth),-10),-9)
    gap = sh.math('ABSOLUTE',sh.math('SUBTRACT',s,centre,-8),step=-7)
    focus = sh.remap(gap,.006,.16,1.,0.,-6)
    gain = sh.remap(sh.math('MULTIPLY',focus,focus,-5),0.,1.,.49,1.26,-4)
    return sh.v('SCALE',rgb,gain,-2)


def _guard(k, j):
    """Short reflected pulses on the curved black shield, inside the binding."""
    x,y,z = base.RCS[j]
    h0 = z-base.JET_LIP-GUARD_Z
    nx,ny = GUARD_STEPS
    pts, faces, colours = [], [], []
    phase = Random(SEED+j).uniform(-pi, pi)
    for i in range(ny+1):
        h = GUARD_TOP-.001 - .567*i/ny
        R = .301 + (GUARD_TOP-h)*(.592-.301)/(GUARD_TOP-.6)
        for a in range(nx+1):
            t = a/nx*2.-1.
            angle = (GUARD_ANGLE-.041)*t
            px = R*(cos(angle)-1)+.305-GUARD_TILT*h-.002
            py = R*sin(angle)
            pts.append((px,py,h))
            # Shield response peaks under the bore. The low strut and
            # crimped edges interrupt it, differently on each quadrant.
            d = h0-h
            shade = 1.-.81*exp(-((py+.033*sin(phase)+.15*d)/.015)**2)
            core = exp(-((py-.018*sin(phase))/(.053+.21*d))**2)
            fall = max(0., 1-i/ny)**2 * (1.-t*t)
            edge = exp(-((t-.75*sin(phase))/.11)**2-((i-1.3)/2.2)**2)
            w = (.94*core*shade + .63*edge)*fall
            colours.append((w,.49*w,.27*w))
            if a*i:
                q = len(pts)-1
                faces.append((q-nx-2,q-nx-1,q,q-1))
    if j in TRIM:
        _guard_edge(j, pts, faces, colours, phase)
    pressure = _pressure(j)
    tint = (lambda sh,c: _guard_tint(sh,c,pressure,phase)) if j in TRIM else None
    o = _patch(k, 'Guard return %d'%(j+1), None, pressure, GUARD_LIGHT,
               pts, faces, colours, tint=tint)
    o.location = (x,y,GUARD_Z)
    o.rotation_euler.z = atan2(y,x)


def _gimbal(k):
    pivot = k.empty('DPS gas pivot', base.DPS)
    for g in range(1, base.FRAMES['S1']+2):
        pivot.rotation_euler = base.dps_rotation(g)
        pivot.keyframe_insert('rotation_euler', frame=g)
    base._linear(pivot)
    return pivot


def _wall_tint(sh, rgb):
    """Light seen in the spun inner wall. Only the far side of the bore
    is visible through the mouth from the lateral camera. Separate the
    long brushed-metal reflection of the gas from the warmer scattered
    return and the movement of the white-hot part reflected by the lamp.
    """
    v,m = sh.v,sh.math
    uv = sh.node('TexCoord', -23).outputs['Object']
    geo = sh.node('NewGeometry',-23)
    h = v('DOT_PRODUCT',uv,(0.,0.,-1.),-22)
    tr = sh.node('VectorTransform', -22)
    tr.vector_type, tr.convert_from, tr.convert_to = 'VECTOR','WORLD','OBJECT'
    sh.put(tr, 0, geo.outputs['Incoming'])
    # The downstream end of the column makes a brighter specular streak.
    axial = sh.ramp('Bright zone',[(base.PDI+dt,-.142-z) for dt,z,x,y in CORE_PATH])
    lateral = sh.ramp('Crossfeed',[(base.PDI+dt,y*1.6-.043) for dt,z,x,y in CORE_PATH])
    hot = sh.xyz(.012,lateral,axial,-13)
    light_dir = v('NORMALIZE',v('SUBTRACT',hot,uv,-12),step=-11)
    bisect = v('NORMALIZE',v('ADD',light_dir,tr.outputs[0],-10),step=-9)
    # Tangent to the extension, approaching a shallower cone at the exit.
    slope = m('ADD',sh.remap(h,.38,.82,.276,.198,-18),
                    sh.remap(h,.84,1.08,0.,-.012,-18),-17)
    inward = v('NORMALIZE',v('MULTIPLY',uv,(-1.,-1.,0.),-18),step=-17)
    normal = v('NORMALIZE',v('SUBTRACT',inward,sh.xyz(0.,0.,slope,-16),-15),step=-14)
    # The spread differs along and across the draw marks of the sheet.
    tangent = v('CROSS_PRODUCT',inward,(0.,0.,1.),-15)
    across = v('DOT_PRODUCT',bisect,tangent,-8)
    along = v('DOT_PRODUCT',bisect,v('CROSS_PRODUCT',normal,tangent,-13),-8)
    drag = sh.field(v('MULTIPLY', inward, (1.,1.,0.), -16), 23., 1.6, -15)
    spin = sh.field(v('MULTIPLY', uv, (.128,.128,1.), -16), 35., 2.1, -15)
    # A little local variation in the draw angle splits the long
    # streak. Keep the marks fixed to the wall as the light moves.
    curl = sh.field(v('MULTIPLY',uv,(.30,.30,1.),-16), 12., 2., -15)
    across = m('ADD', across, sh.remap(curl,.29,.71,-.011,.012,-12),-7)
    a = sh.remap(drag,.33,.68,.27,1.47,-12)
    b = sh.remap(spin,.27,.73,.49,1.34,-12)
    rough = sh.remap(spin,.26,.74,578.,1290.,-12)
    wide = m('MULTIPLY', m('MULTIPLY',across,across,-7),rough,-6)
    fine = m('MULTIPLY', m('MULTIPLY',along,along,-7),159.,-6)
    spec = m('POWER', .367879, m('ADD',wide,fine,-5),-4)
    # The unlit reverse faces the alloy. A two-sided return would be
    # counted twice, filling even the shadowed half of the bell.
    front = m('SUBTRACT',1.,geo.outputs['Backfacing'],-7)
    camera = sh.node('LightPath',-9).outputs['Is Camera Ray']
    front = m('MULTIPLY',front,sh.remap(camera,0.,1.,.28,1.,-8),-5)
    spec = m('MULTIPLY', spec, sh.remap(h,.77,.89,1.,0.,-6),-3)
    # The far bevel of the weld catches the moving source at a much
    # narrower range of angles than the satin wall either side.
    bead = sh.remap(m('ABSOLUTE',m('SUBTRACT',h,.864,-16),step=-15),
                    .0010,.0088,1.,0.,-14)
    stripe = m('POWER',.367879,m('MULTIPLY',wide,.18,-4),-3)
    lift = m('MULTIPLY',bead,stripe,-3)
    spec = m('ADD',spec,lift,-2)
    flash = v('SCALE',(1.,.701,.431),spec,-2)
    tint = v('SCALE',v('ADD',rgb,flash,-1),m('MULTIPLY',a,b,-8),0)
    tint = v('SCALE',v('MINIMUM',tint,(1.,.78,.62),1),front,2)
    for n in sh.nodes:
        n.location.x -= 6*235
    return tint


def _wall_response(h, a, strength):
    # Axial wash and soft broken arcs at changes of section. The inner
    # weld is .230 m from the lip. Only its inboard bevel catches light.
    flow = 1.+.22*sin(2.*a-.62)+.15*cos(5*a+.11)+.09*sin(19*a-.66*h)
    envelope = strength * flow
    fleck = .57+.43*sin(8*a+2.1*sin(3*a))
    shoulder = exp(-((h-.577)/.020)**2)
    weld = exp(-((h-.867)/.0055)**2)
    lip = exp(-((h-1.079)/.006)**2)
    shine = (.224*shoulder + .518*weld + .198*lip)*(.06+.94*fleck)
    shine *= (.50+.50*cos(a+.34))**4
    shine += weld*.39*exp(30.*(cos(a+.67)-1))*(.63+.29*cos(a*21))
    # Grazing reflections across the turned inner edge of the lip.
    roll = exp(-((h-1.095)/.0036)**2) * (.58+.29*sin(5*a+.17)+.13*cos(29*a))
    # Space the two visible highlights unevenly. The nearer rim is
    # polished locally where the sheet was spun over the return.
    catches = .72*exp(48.*(cos(a-.416)-1)) + .53*exp(20.*(cos(a+.81)-1))
    lip_sheen = exp(-((h-1.094)/.0058)**2)
    shine += .52*roll*(.5+.5*cos(a+.60))**3 + 1.23*lip_sheen*catches
    # Gas immediately outside the roll is reflected across the last
    # few centimetres of turned sheet. Break up the arc in azimuth.
    toe = exp(-((h-1.067)/.037)**2)
    shine += toe*(.031+.37*catches)*(.64+.24*cos(17*a)+.12*sin(51*a))
    return (envelope+shine, envelope*.368+shine*.71, envelope*.137+shine*.39)


def _throat(k, pivot):
    """Taper from the recessed port into a grazing return on the inner wall."""
    n = DPS_SIDES
    verts, faces, colours = [], [], []
    # Match shared.eagle's inner contour. The plate bottom is z=+.0275.
    bore = ((-.09,.406),(.22,.544),(.58,.634),(.87,.691),(DPS_DEPTH,DPS_RADIUS-.010))
    fade = ((-.02,.72),(.08,.65),(.26,.42),(.38,.294),(.54,.168),
            (.58,.081),(.71,.024),(.85,.005),(.97,.002),(1.06,.001),(1.089,0.))
    rings = [(.002,-.020,.96),(.152,-.020,.94),(.283,-.020,.89),
             (.368,-.020,.71),(.398,-.020,.39)]
    stations = sorted(set([round(.02*j, 4) for j in range(DPS_STATIONS)]+[.53,.54,.55,.565,.577,.588,.595,
                      .839,.850,.857,.862,.868,.873,.885,1.063,1.072,1.075,1.079,1.083,1.089,1.093,1.096,1.0985]))
    # Measure the revised spun liner when it is present. The same
    # station profile works with the unfitted factory extension.
    lining = bpy.data.objects.get('SKIRT_LM.DPS inside')
    sections = {}
    if lining and lining.type=='MESH':
        for p in lining.data.vertices:
            h, r = -p.co.z, (p.co.x**2+p.co.y**2)**.5
            if .34<h<1.09 and .54<r<.75:
                sections[round(h,5)] = round(r,5)
        if sections:
            sections[DPS_DEPTH] = .7435
            bore = tuple(sorted([pt for pt in bore if pt[0]<.34]+list(sections.items())))
    for h in stations:
        # The inner turn of the blanket can project inside the otherwise
        # open wall at the flange. Pinch this part of the luminous layer
        # inboard, keeping it clear across the entire steering excursion.
        clearance = .0034 + .058*exp(-((h-.232)/.119)**2)
        # Keep 2 mm at the return on the inner edge of the rolled lip.
        clearance -= .0014*base.smooth((h-1.079)/.012)
        # A slightly tighter chord also keeps this layer inside a
        # straight-taper extension (the checking model has one).
        chord = .46 + (DPS_RADIUS-.46)*h/DPS_DEPTH
        limit = chord-.017 + .0045*base.smooth((h-1.028)/.069)
        inner = base.interp(h,bore)-clearance
        if not sections:
            inner = min(inner,limit)
        rings.append((inner, h, base.interp(h,fade)))
    for i,(r,h,w) in enumerate(rings):
        for j in range(n):
            a = tau*j/n
            verts.append((r*cos(a),r*sin(a),-h))
            colours.append(_wall_response(h, a, w))
            if i:
                ix = (i-1)*n+j
                iy = (i-1)*n+(j+1)%n
                faces.append((ix,iy,iy+n,ix+n))
    faces.append(tuple(reversed(range(n))))
    skin = _patch(k, 'DPS throat', pivot, _main_pressure(), THROAT_LIGHT, verts, faces, colours,
           tint=_wall_tint)
    # A fraction of the wall return remains visible in other metal.
    # The chamber light and the column already supply the diffuse fill.
    skin.visible_diffuse = False


def _chamber_light(col, pivot):
    """Baffled by the gimballed skirt. Lights the actual nickel and alloy."""
    data = bpy.data.lights.new('LIFE_LAMP_Core', 'POINT')
    obj = bpy.data.objects.new(data.name, data)
    col.objects.link(obj)
    obj.parent = pivot
    # The radiant centroid moves down the skirt during the startup transient.
    for dt,h,x,y in CORE_PATH:
        obj.location = (x,y,-h)
        obj.keyframe_insert('location', frame=base.PDI+dt)
    base._linear(obj)
    data.color = (1.,.595,.338)
    data.shadow_soft_size = .086
    data.cycles.max_bounces = 1
    for g,w in _main_pressure():
        data.energy = w*CORE_W
        data.keyframe_insert('energy',frame=g)
    base._linear(data)


def _exhaust(k, pivot):
    _stream(k, 'DPS rarefaction', Vector(base.BELL)-Vector(base.DPS),
            Vector((0,0,-1)).to_track_quat('Z','Y'), pivot,
            DPS_RADIUS-.03, .48, DPS_REACH, (1.,.60,.37,1.), GAS_LIGHT, _main_pressure())


def build():
    with base.package('LIFE') as col:
        k = shared._Kit('LIFE_LM')
        k.collection = col
        for j in DOWN:
            _downjet(k, j)
            _guard(k, j)
        for j in TRIM:
            _nickel(k, j)
            _correction(k, j)
        pivot = _gimbal(k)
        _throat(k, pivot)
        _exhaust(k, pivot)
        _chamber_light(col, pivot)
