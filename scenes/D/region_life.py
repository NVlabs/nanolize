"""Loose material and local exhaust for Nose to nose. SI, Z along thrust.

The exhaust contours are transparent on both sides. They sum radiance through the
flow but never scatter the black sky. All metal is passive. Poses and feed
curves are baked here at assembly and require no callbacks in the file.
"""
import math
import random

import bpy
from mathutils import Vector as V, Quaternion as Q
import base
import shared

SEED = 5060716
ICE_COUNT = 9
SPLINTER_COUNT = 42
TAB_COUNT = 7
RETURN_COUNT = 3
RELEASE_COUNT = 3
# Keep the long, dim approach to the glint. The normal at the cue is set
# once from the Sun and measured sightline, then the strip tumbles freely. S4 f19
# crosses the visible gap in front of the probe, ~1.2 m clear of its axis.
GAP_FRAME = 19
GAP_POINT = (1.100, -.458, .069)
# Allow the silver fold to resolve through the half-frame shutter.
GAP_VELOCITY = (.154, .352, .023)
GAP_MM = 13.
GAP_TWIST, GAP_PITCH = -67., 4.5
GAP_SPIN = (-3.35, 1.53, .39)
MACRO_FRAME = 10
MACRO_POINT = (.53, -.738, .158)  # just over the rim in the opening frames
MACRO_VELOCITY = (-.10, -.081, .036)
JET_EXIT = .254
SEPARATION_FEEDS = (('A3', -.32), ('B3', .071), ('C3', -.115), ('D3', .267))
BRAKE_FEEDS = (('A1', -.06), ('C3', .08))
BRAKE = 48
# Optical gain for the three fields and for the two series of valve pulses.
J2_CORE, J2_SHEAR, J2_HOT = .72, .379, 1.77
SM_AFT, SM_CHECK = .268, .535
FPS = base.FPS
LAST = 217
TAU = 2 * math.pi


def surface(label, power, strength, striation_strength, drift, *, shutdown=False):
    """A thin, additive emitter. The normal term suppresses the tangent
    singularity of a skin. Advect low-contrast striae in flow coordinates.
    """
    m = bpy.data.materials.new('LIFE_EMIT_' + label)
    m.use_nodes = True
    m.cycles.emission_sampling = 'NONE'
    nt = m.node_tree
    nt.nodes.clear()
    link = nt.links.new

    def node(kind, x, y):
        n = nt.nodes.new('ShaderNode' + kind)
        n.location = (x, y)
        return n

    def calc(op, a, b, x, y):
        n = node('Math', x, y)
        n.operation = op
        for i, val in enumerate((a, b)):
            if isinstance(val, (float, int)):
                n.inputs[i].default_value = val
            elif val is not None:
                link(val, n.inputs[i])
        return n.outputs[0]

    geo = node('NewGeometry', -1200, 240)
    dot = node('VectorMath', -980, 240)
    dot.operation = 'DOT_PRODUCT'
    link(geo.outputs['Normal'], dot.inputs[0])
    link(geo.outputs['Incoming'], dot.inputs[1])
    cos = calc('ABSOLUTE', dot.outputs['Value'], None, -780, 240)
    incidence = calc('POWER', cos, power, -600, 240)
    col = node('VertexColor', -165, 520)
    col.layer_name = 'LIFE_Spectrum'
    stream = node('Attribute', -1300, -290)
    stream.attribute_name = 'LIFE_Stream'
    if striation_strength:
        offset = node('VectorMath', -1100, -290)
        offset.operation = 'ADD'
        link(stream.outputs['Vector'], offset.inputs[0])
        for f in (0, LAST):
            offset.inputs[1].default_value = (0, 0, -drift * f)
            offset.inputs[1].keyframe_insert('default_value', index=2, frame=f)
        noise = node('TexNoise', -900, -290)
        link(offset.outputs[0], noise.inputs['Vector'])
        noise.inputs['Scale'].default_value = 1.
        noise.inputs['Detail'].default_value = 3.1
        noise.inputs['Roughness'].default_value = .57
        ripple = calc('MULTIPLY', noise.outputs[0], striation_strength, -680, -230)
        ripple = calc('ADD', ripple, 1. - striation_strength/2., -490, -230)
        incidence = calc('MULTIPLY', incidence, ripple, -310, 130)
    if shutdown:
        # Time-of-shutdown axial extinction. The low-pressure end of the
        # envelope drops out first. The geometry stays tied to the lip.
        collapse = node('Value', -1160, -785)
        collapse.label = 'Cooling gradient per metre'
        c = base.CUTOFF
        for f,val in ((0,0.), (c-1,0.), (c,.053), (c+1,.22), (c+2,.6), (c+3,.94),
                      (c+4,1.47), (c+5,1.87), (c+7,3.78)):
            collapse.outputs[0].default_value = -val
            collapse.outputs[0].keyframe_insert('default_value',frame=f)
        distance = node('SeparateXYZ', -1040, -575)
        link(stream.outputs['Vector'],distance.inputs[0])
        # The last illuminated gas is upstream of the 2.18 m waist.
        # Attenuate all three fields in the same axial coordinates,
        # pulling the brightest point back into the injector recess.
        axial = calc('ADD',distance.outputs['Z'],2.45*2.35,-840,-575)
        axial = calc('MAXIMUM',axial,0.,-660,-575)
        product = calc('MULTIPLY',axial,collapse.outputs[0],-480,-575)
        fall = calc('EXPONENT',product,None,-310,-575)
        incidence = calc('MULTIPLY',incidence,fall,-120,60)
    scale = node('VectorMath', 25, 320)
    scale.operation = 'SCALE'
    link(col.outputs['Color'], scale.inputs[0])
    link(incidence, scale.inputs['Scale'])
    em = node('Emission', 260, 330)
    link(scale.outputs[0], em.inputs['Color'])
    for f, weight in strength:
        em.inputs['Strength'].default_value = weight
        em.inputs['Strength'].keyframe_insert('default_value', frame=f)
    add = node('AddShader', 500, 320)
    link(em.outputs[0], add.inputs[0])
    link(node('BsdfTransparent', 260, 110).outputs[0], add.inputs[1])
    link(add.outputs[0], node('OutputMaterial', 685, 300).inputs['Surface'])
    base.linear(nt)
    nt.animation_data.action.name = m.name + ' feed'
    return m


def curtain(k, name, anchor, rows, mat, sid, films, *, n=128, shear=False, tiny=False, phase=0., waist=False):
    """Rows are (downstream distance, radius, linear RGB)."""
    verts, faces, color, coords = [], [], [], []
    sign = 1 if tiny else -1
    # Round off the hot core inside the chamber. The parabolic section
    # matches the first ring in value and slope, even for a deep view
    # into the nozzle. Let all the azimuthal variation die on the axis.
    d0,r0,c0 = rows[0]
    slope = (rows[1][1]-r0)/(rows[1][0]-d0)
    h = .5*r0/slope
    count = 7 if tiny else 12 if waist else 16
    # Angular lanes in the expanding flow have a finite life. Arrange
    # them in families, a few nearly touching, others wide apart.
    if shear:
        rng = random.Random(SEED+61)
        # Three longer streaks over the lip at different
        # azimuths, ranging from an almost invisible thread to a split fan.
        lanes = [(4.951,.037,.76, .029,.41,.89),
                 (5.231,.083,1.31,-.015,.18,1.08),
                 (5.517,.039,.88, .019,.36, .71)]
        for center, number, spread in ((.72,5,.39),(1.04,8,.20),(1.69,4,.36),
                                      (2.52,7,.43),(3.22,4,.25),(4.83,8,.39),
                                      (5.61,5,.33)):
            for _ in range(number):
                lanes.append((rng.gauss(center,.4*spread), rng.uniform(.017,.086),
                              rng.uniform(.076,.46),rng.uniform(-.021,.023),
                              rng.uniform(-.49,.94),rng.uniform(.35,1.48)))
    for i in range(count-1,0,-1):
        t = i/count
        rows.insert(0,(d0-h*(1.-t*t),r0*t,c0))
    for j, (s, radius, rgb) in enumerate(rows):
        amp = min(1., radius/r0)
        for i in range(n):
            a = TAU*i/n
            ca, sa = math.cos(a), math.sin(a)
            mod = 1.
            if not tiny:
                # Unequal injector lanes carried into the nozzle expansion.
                mod += .085*math.cos(5*a+.61*s)+.022*math.sin(13*a-.33*s)
                mod += .19*math.sin(2*a-.42*s)+.156*math.cos(a+.07*s)
                if shear:
                    # Local contrast falls as the separate streams mix.
                    for lane,width,strength,bias,mid,span in lanes:
                        da = a-lane-bias*s
                        if abs(da) < 3*width:
                            mod += strength*math.exp(-(da/width)**2-((s-mid)/span)**2)
                    mod *= 1. + .091*math.sin(7*a+.26*s+.84*math.cos(5*a-.64*s))
                elif waist:
                    mod = 1. + .056*math.sin(7*a+.75*s)+.041*math.cos(17*a-2.1*s)
                else:
                    mod *= 1. + .082*math.sin(9*a+.69*s+.6*math.cos(6*a))
            else:
                mod += .097*math.cos(3*a-2*s+phase) + .051*math.sin(7*a+3*s-phase)
            mod = 1. + amp*(mod-1.)
            color.extend((rgb[0]*mod, rgb[1]*mod, rgb[2]*mod, 1.))
            if tiny:
                coords.extend((amp*(ca*4.5+phase),amp*(sa*4.5-phase),s*4.1))
            else:
                freq = 13. if shear else 6.9 if waist else 5.75
                coords.extend((amp*(ca*freq+.64*math.sin(3.1*s+a)),
                               amp*(sa*freq+.76*math.sin(4*a+2.1*s)), s*2.35))
            verts.append((radius*ca, radius*sa, sign*s))
            if j:
                b = j*n+i
                c = j*n+(i+1)%n
                faces.append((b-n, c-n, c, b))
    pole = len(verts)
    verts.append((0.,0.,sign*(d0-h)))
    color.extend((*c0,1.))
    coords.extend((0.,0.,(d0-h)*(4.1 if tiny else 2.35)))
    faces.extend((pole,(i+1)%n,i) for i in range(n))
    ob = k.mesh(name, verts, faces, mat, anchor, smooth=True)
    if tiny:
        ob.location.z = JET_EXIT
    data = ob.data
    data.color_attributes.new('LIFE_Spectrum','FLOAT_COLOR','POINT').data.foreach_set('color', color)
    data.attributes.new('LIFE_Stream','FLOAT_VECTOR','POINT').data.foreach_set('vector', coords)
    data.update()
    ob.visible_shadow = False
    ob.visible_diffuse = False
    ob.visible_volume_scatter = False
    ob.display_type = 'WIRE'
    if tiny:
        window = (base.SEPARATE-4,base.RCS_OFF+1) if sid=='S2' else (BRAKE-2,BRAKE+7)
    else:
        window = (0,base.CUTOFF+8)
    films.append((ob, sid, window))
    return ob


def hydrogen(k, films):
    """Pressure falls at the injector. First lose the downstream flow,
    then the shear layer. Leave the last trace high inside the nozzle.
    The injector stays bright inside the waist for the last frames.
    """
    j2 = base.part('J2.1')
    radius = base.R_BELL
    for edge, gain in ((False, J2_CORE), (True, J2_SHEAR)):
        name = 'J2.Shear' if edge else 'J2.Hydrogen'
        rng = random.Random(SEED + int(edge))
        feed = [(f, gain * (1 + .041*math.sin(.64*f)+rng.uniform(-.045,.045)))
                for f in range(0, base.CUTOFF)]
        decay = (.93,.56,.17,.03,.001,0.) if edge else (.96,.82,.62,.41,.23,.082,.019,0.)
        feed.extend((base.CUTOFF+i, gain*v) for i,v in enumerate(decay))
        film = surface(name, 2.16 if edge else 3.72, feed, .84 if edge else .764,
                       drift=.292 if edge else .214, shutdown=True)
        rows = []
        for i in range(81):
            d = -1.37 + (i/80)**1.36*6.87
            # Free expansion begins at the lip. Fit a brighter core
            # inside the bell and let the outer envelope cool faster.
            free = max(d,0.)
            r = .932 + .19*d - .094*min(d,0.)**2 + .197*free**1.52
            if edge:
                r *= 1.02
                fall = .034*math.exp(-((d+.60)/.56)**2) + .017*math.exp(-((d-.22)/.78)**2)
                fall += .011/(1+1.25*free)**2.17
                rgb = (.582*fall,.724*fall,fall)
            else:
                r *= .684 - .084*base.ease(free/2.51)
                blue = .774*math.exp(-(max(0.,d+1.345)/.465)**1.31) + .104/(1+1.23*free)**2.54
                u = base.ease((d+1.42)/1.57)
                rgb = ((.64-.126*u)*blue,(.799-.129*u)*blue,blue)
            taper = 1. - base.ease((d-3.4)/2.1)
            rows.append((d,r*radius,tuple(c*taper for c in rgb)))
        curtain(k, name, j2, rows, film, 'S1', films, shear=edge, n=176)

    # The injector is visible through JET's 276 mm throat at this angle.
    # The first two layers turn back well downstream of it. A third, short
    # contour follows the hot gas inside the neck, never a disc on the lip.
    # Radius stays inside the cooling passages at each course of the wall.
    # Taper the falling pressure into the existing core. A monotonic
    # slope through the neck keeps the projected radiance continuous
    # at grazing angles even though the metal here is hourglass shaped.
    waist = ((2.415,.115,1.04),(2.38,.124,1.21),(2.35,.128,1.42),
             (2.30,.132,1.65),(2.25,.134,1.87),(2.18,.136,1.94),
             (2.11,.142,1.62),(2.04,.155,1.12),(1.95,.173,.54),
             (1.86,.19,.25),(1.77,.206,.104),(1.70,.219,.043),
             (1.64,.23,.018),(1.55,.247,.006),(1.46,.265,.001),
             (1.30,.293,0.))
    rows = [(-z,r,(.748*w,.894*w,w)) for z,r,w in waist]
    rng = random.Random(SEED + 724)
    feed = [(f, J2_HOT*(1+.029*math.sin(.68*f-.31)+rng.uniform(-.025,.025)))
            for f in range(base.CUTOFF)]
    feed.extend((base.CUTOFF+i,J2_HOT*v)
                for i,v in enumerate((.98,.94,.86,.685,.45,.225,.052,0.)))
    chamber = surface('J2.Waist',1.44,feed,.58,drift=.183,shutdown=True)
    curtain(k,'J2.Waist',j2,rows,chamber,'S1',films,n=88,waist=True)


def reaction_control(k, films):
    """The four aft valves open just before the seam, the pair on the
    turn get a single opposing pulse. Their SM pivots carry all motion."""
    for sid, valves, gain in (('S2', SEPARATION_FEEDS, SM_AFT), ('S3', BRAKE_FEEDS, SM_CHECK)):
        for i, (motor, stagger) in enumerate(valves):
            name = sid+'.RCS.'+motor
            rng = random.Random(SEED+91+i)
            if sid == 'S2':
                a, b = base.SEPARATE-2, base.RCS_OFF
                # Each valve opens at a slightly different time. An individual
                # pressure shoulder precedes the trailing, nearly clear flow.
                shoulder = (.79,.64,.86,.73)[i]
                env = [(a-1.,0.),(a,.86),(a+.65,1.),(a+2,shoulder),
                       (a+3.75,shoulder*.43),(a+6,.116)]
                env.extend((f, rng.uniform(.016,.042)) for f in range(a+9,b-1,3))
                env.extend(((b-.88,.035),(b-.28,0.)))
            else:
                a = BRAKE
                env = [(a-.65,0.), (a,.9), (a+.6,1.), (a+1.6,.72),
                       (a+3,.58),(a+4.6,.42),(a+5.35,.19),(a+6,0.)]
            feed = [(f+stagger, v*gain) for f,v in env]
            # Let the bright part spread less than the outer envelope.
            # Grazing views across the drum still see the direction of flow.
            mat = surface(name, 6.48, feed, 1.05, drift=.411+.049*i)
            rows = []
            for j in range(33):
                d = -.125 + 1.89*(j/32)**1.41
                free = max(d,0.)
                r = .068 + .251*d + .147*free**1.49
                # Continue through the spun cone from the recessed seat.
                if d < -.079:
                    r -= .007*min(1.,(-.079-d)/.046)**2
                rad = .447/(1+3.08*free)**2.69 + .315*math.exp(-((d+.018)/.097)**2)
                rad *= 1-base.ease((d-.39)/1.34)
                rows.append((d,r,(.84*rad,.901*rad,rad)))
            curtain(k, name, base.part('Jet'+motor), rows, mat, sid, films, tiny=True, n=40,
                    phase=2.37*i)


def glint(point, sid, frame, twist=0.):
    """Initial attitude of a free flake whose broad fold takes the Sun."""
    p, _, end, *_ = base.CAM[sid]
    eye = p.lerp(end, (frame-1)/(base.FRAMES[sid]-1))
    # Reference positions measured at the cue, in stage coordinates.
    # Each is used just once to choose the initial condition of the
    # free rigid body. No tracking, lights or view-dependent shaders.
    eye = V({'S1': (.76,2.71,base.BELL_Z-5.02),
             'S2': (21.26,-8.78,22.56),
             'S4': (4.815,-2.185,.186),
             'S5': (1.309,-1.182,.253)}.get(sid,eye))
    half = (V(base.SUN_DIR)+(eye-V(point)).normalized()).normalized()
    return half.to_track_quat('Z','Y') @ base.rz(twist)


def mass_properties(ob):
    """Uniform thin shell. Integrate the first two area moments of each
    triangle and centre the mesh so a torn corner never orbits a datum."""
    import numpy as np
    from mathutils import Matrix
    me = ob.data
    me.calc_loop_triangles()
    xyz = np.array([v.co[:] for v in me.vertices])
    tri = xyz[[t.vertices[:] for t in me.loop_triangles]]
    # A triangle's mean outer product is (S S' + sum(p_i p_i')) / 12.
    a,b,c = tri.transpose(1,0,2)
    area = np.linalg.norm(np.cross(b-a,c-a),axis=1)
    w = area/area.sum()
    s = tri.sum(axis=1)
    centre = w@s/3.
    second = (np.einsum('t,tij,tik->jk',w,tri,tri) + (s.T*w)@s)/12.
    cov = second - np.outer(centre,centre)
    inertia = Matrix((np.eye(3)-cov/np.trace(cov)).tolist())
    me.transform(Matrix.Translation(-V(centre)))
    me.update()
    return inertia


def tumble(ob, fid, attitude, omega, start):
    """Torque-free rotation with angular momentum fixed in world space.
    Integrate both ways from the specified orientation so the fold meets
    the light on the musical cue. Only plain quaternion keys survive.
    """
    inertia = mass_properties(ob)
    inv = inertia.inverted()
    spin = V(omega)
    momentum = attitude @ (inertia @ spin)

    def rate(q):
        return inv @ (q.conjugated() @ momentum)

    def advance(q, w, dt):
        # Midpoint integration on the unit sphere.
        return (q @ Q(w.normalized(), w.length*dt)).normalized()

    def solve(bounds):
        q = attitude.copy()
        t = fid
        for f in bounds:
            # Discretize only time. The centre of mass coasts exactly.
            dt = (f-t)/FPS
            n = 1+int(abs(dt)*max(spin.length,rate(q).length)*18)
            h = dt/n
            for _ in range(n):
                half = advance(q,rate(q),h*.5)
                q = advance(q,rate(half),h)
            yield f,q
            t = f

    stride = max(1,min(3,int(.23*FPS/spin.length)))
    prior = []
    if start < fid:
        prior = list(solve([*range(int(fid)-stride,int(start),-stride),start]))
    later = solve([*range(int(fid)+stride,LAST,stride),LAST])
    return [*reversed(prior),(fid,attitude),*later]


def inertial(ob, fid, point, velocity, rotation, omega, born=None):
    """One release impulse, then inertial coast. Omega in body radians/s."""
    point = V(point)
    velocity = V(velocity)
    start = 0 if born is None else born
    poses = tumble(ob,fid,rotation,omega,start)
    def keys():
        if born is not None:
            for f, hidden in ((born-.75, True), (born, False)):
                ob.hide_render = hidden
                ob.keyframe_insert('hide_render', frame=f)
        for f in (start, LAST):
            base.keypose(ob, f, point+velocity*((f-fid)/FPS))
        for f,q in poses:
            base.keypose(ob, f, rot=q)
        base.linear(ob)
        ob.animation_data.action.name = ob.name + ' drift'
    return keys


def thin_frost(m, transmission):
    """A millimetre wafer lit from behind. Account for the near-straight
    part of the sunlight through the far face on a shadow ray. This keeps
    the forward-scattered light stable even with sub-pixel grains."""
    nt = m.node_tree
    def node(kind,x,y):
        n = nt.nodes.new('ShaderNode'+kind)
        n.location = (x,y)
        return n
    link = nt.links.new
    p = nt.nodes['Principled BSDF']
    pale = node('BsdfTranslucent',55,-440)
    pale.inputs[0].default_value = (.80,.87,.90,1.)
    ice = node('MixShader',372,30)
    ice.inputs[0].default_value = transmission
    link(p.outputs[0],ice.inputs[1])
    link(pale.outputs[0],ice.inputs[2])
    rays = node('LightPath',280,420)
    through = node('BsdfTransparent',475,-201)
    through.inputs[0].default_value = (.59,.63,.65,1.)
    mix = node('MixShader',696,24)
    link(rays.outputs['Is Shadow Ray'],mix.inputs[0])
    link(ice.outputs[0],mix.inputs[1])
    link(through.outputs[0],mix.inputs[2])
    nt.nodes['Material Output'].location = (919,24)
    link(mix.outputs[0], nt.nodes['Material Output'].inputs['Surface'])


def ice(k, debris):
    # Residual rime, seen mostly in backlight. Distances relative to the
    # mouth at the given frame. Let several leave the field before cutoff.
    paths = [
        (base.CUTOFF,(1.23,-.55,-.58),(.105,-.212,-1.18),.033),
        (base.CUTOFF,(1.51,-.41,-.72),(.205,-.303,-1.38),.011),
        (base.CUTOFF,(-.75,1.63,-.22),(-.12,.27,-.92),.015),
        (8,(.46,1.62,-3.85),(-.097,-.034,-1.35),.0061),
        (18,(-1.12,-1.75,-.69),(-.18,-.12,-1.57),.014),
        (16,(1.18,-1.08,-1.08),(.08,-.11,-1.86),.012),
        (8,(1.68,-1.11,-.78),(.08,-.13,-1.92),.009),
        (35,(.625,-1.247,-.386),(.068,-.179,-.985),.023),
        (49,(.18,1.87,-1.27),(-.175,.08,-.94),.0115),
    ]
    mat = shared.rime('LIFE_Ice')
    dull = k.mat('Frost fracture','B9C7CC',0,.84)
    icy = mat.node_tree.nodes['Principled BSDF']
    # Finer than the decimetre plates on the launcher. Knock back the
    # two bump depths but keep the original rime colour and break-up.
    for node in mat.node_tree.nodes:
        if node.type == 'BUMP':
            node.inputs['Distance'].default_value *= .24
    icy.inputs['Transmission Weight'].default_value = .035
    icy.inputs['Subsurface Weight'].default_value = .081
    icy.inputs['Subsurface Scale'].default_value = .0027
    icy.inputs['Subsurface Radius'].default_value = (.85,.94,1.)
    icy.inputs['IOR'].default_value = 1.31
    facet = k.mat('Cleavage','E1EAEB',0,.355,noise=952,bump=.000037)
    bright = facet.node_tree.nodes['Principled BSDF']
    bright.inputs['Transmission Weight'].default_value = .082
    bright.inputs['Subsurface Weight'].default_value = .09
    bright.inputs['Subsurface Scale'].default_value = .0018
    bright.inputs['IOR'].default_value = 1.31
    thin_frost(mat, .37)
    thin_frost(facet, .21)
    # One glassier face under the friable rime and a darker edge
    # where it parted from the insulation. Both are passive reflectors.
    glass = k.mat('Glazed fissure','D5E1E8',0,.242,noise=880,bump=.000031)
    glass.node_tree.nodes['Principled BSDF'].inputs['IOR'].default_value = 1.31
    thin_frost(glass,.28)
    dust = k.mat('Contact stain','A49683',.13,.57)
    rng = random.Random(SEED+17)
    for i,(f,p,v,size) in enumerate(paths[:ICE_COUNT]):
        w,h,d = size,size*rng.uniform(.31,.8),size*rng.uniform(.08,.21)
        ob = shared.frost_plate('LIFE_Rime.%02d'%i, seed=SEED+7*i, size=(w,h,d), material=mat)
        base.group(ob,'LIFE')
        # A notch off one long edge and a new cleavage face where it split.
        # Each chip has six abraded facets among brighter planes.
        me = ob.data
        me.materials.append(dull)
        me.materials.append(facet)
        me.materials.append(glass)
        me.materials.append(dust)
        flake = random.Random(SEED+104+i)
        for vert in me.vertices:
            x,y,z = vert.co
            u = (-1 if i%2 else 1)*x/w
            vz = z/h
            # Scale whole radial sectors together so the notch cannot
            # turn the concentric strips inside out on the smaller tips.
            ux = u/max(1.e-8, math.hypot(u,vz))
            notch = .375*math.exp(-((ux+.37+.096*math.sin(i))/.238)**2)
            size_factor = 1. + .23*ux - (notch if vz < 0 else 0.)
            if i in (0,4,7):
                # A deep break from one corner. A transverse fracture
                # lifts one end of the plate out of its original plane.
                tip = .36 if i == 7 else -.19
                size_factor *= 1-.39*math.exp(-((ux-tip)/.18)**2)*(vz>0)
                y += d*(1.84*max(0,u-.161)-.34*abs(vz+.19))
            if y < -.21*d:
                y = y*.49-.255*d
            vert.co = x*size_factor,y,h*(vz-.19*u)*size_factor
        me.update()
        for face in me.polygons:
            if face.center.y < -.27*d and face.center.z > -.12*h:
                face.material_index = 2
            if face.center.y < -.30*d and face.center.x > .13*w:
                face.material_index = 3
            if i in (0,2,5,7) and face.center.x < -.18*w and face.center.y > -.25*d:
                face.material_index = 4 if flake.random()>.14 else 1
        for face in rng.sample(list(me.polygons),6):
            face.material_index = 1
        p = V(p)+V((0,0,base.BELL_Z))
        spin = V((rng.uniform(-1.,1.),rng.uniform(.1,1.),rng.uniform(-1.,1.)))
        spin.normalize()
        rot = base.rx(i*83+12) @ base.rz(46*i-30)
        if i in (0,7):
            cue,angle,tilt = ((19,27.,-83.) if i==0 else (43,127.,-87.))
            p += V(v)*((cue-f)/FPS)
            f = cue
            rot = glint(p,'S1',f,angle) @ base.rx(tilt)
        if i == 8:
            # Across the dark lip, one last glance of light on 23.4.
            cue = base.CUTOFF+18
            p += V(v)*((cue-f)/FPS)
            f = cue
            rot = glint(p,'S1',f,24.) @ base.rx(-88.)
        debris.append((ob, 'S1', inertial(ob, f, p, v, rot, spin*rng.uniform(1.9,8.5))))

    # Two small families of splinters with similar but diverging velocities.
    # They come from the broken edges above, well outside the hot bore.
    # The largest chip leads each family. Most grains are only 2–4 pixels.
    crumbs = [((.402,-1.27,-.341),(-.05,-.186,-.934),.006),
              ((.381,-1.36,-.51),(-.08,-.266,-1.054),.004),
              ((.658,-1.191,-.432),(.08,-.121,-.994),.008),
              ((.576,-1.208,-.487),(.045,-.142,-1.019),.003),
              ((1.338,-.524,-.46),(.169,-.206,-1.025),.007),
              ((1.44,-.65,-.63),(.226,-.263,-1.145),.005),
              ((1.375,-.692,-.652),(.18,-.312,-1.25),.004)]
    for i,(p,v,size) in enumerate(crumbs):
        rng = random.Random(SEED+74*i)
        n = rng.randrange(6,11)
        ell = rng.uniform(.23,.92)
        thick = rng.uniform(.11,.28)
        verts,faces,ids = [],[],[]
        for j in range(n):
            a = TAU*(j+rng.uniform(-.19,.19))/n
            r = size*rng.uniform(.285,.56)
            verts.append((r*math.cos(a),r*math.sin(a)*ell,
                          thick*size*rng.uniform(-.23,.22)))
        verts.extend(((.13*size,.08*ell*size,.68*thick*size),
                      (-.19*size,-.023*size*ell,-.5*thick*size)))
        for j in range(n):
            faces.extend(((j,(j+1)%n,n),((j+1)%n,j,n+1)))
            ids.extend((rng.choice((0,0,1,3)),rng.choice((0,0,0,1,2))))
        ob = k.mesh('Spall.%02d'%i,verts,faces,mat,None)
        for coat in (facet,dull,glass):
            ob.data.materials.append(coat)
        ob.data.polygons.foreach_set('material_index',ids)
        w = V([rng.uniform(-8.,8.) for _ in range(3)])
        q = base.ry(i*69+32) @ base.rx(i*37-52)
        debris.append((ob,'S1',inertial(ob,35,V(p)+V((0,0,base.BELL_Z)),v,q,w)))


def foil(k, label, seed, length, width, curl=1.):
    """Separate sheared ends, a bright turned-up flap and a stiffer spine.
    Two faces plus a thin closed edge for grazing reflections."""
    rand = random.Random(seed)
    front = k.mat('Stripped aluminium',shared.DURAL,.81,.29,noise=610,bump=.000013)
    if label.startswith(('Seam','Sheared')):
        # A few still carry a folded margin of the golden adhesive.
        # Vary the light-catching area much more than the overall length.
        if seed%7 == 2:
            front = k.mat('Resin on foil','D9A454',.62,.37,noise=543,bump=.000012)
        elif seed%5 == 1:
            front = k.mat('Primer','D9DAD0',.26,.48)
        elif seed%3:
            front = k.mat('Torn flashing','D1D9D7',.85,.345,noise=717,bump=.000011)
    cut = k.mat('Skived edge','E2DFD2',.58,.41)
    back = k.mat('Unpolished','A9A598',.73,.43)
    verts, faces, ids = [], [], []
    # Curled ends, with one offset diagonal crease.
    rows = [(-.5,rand.uniform(.036,.144)),(-.36,.003),(-.15,0.),(.13,0.),
            (.26,.013),(.42,.12),(.5,.14)]
    n = len(rows)
    depth = min(.00012,.014*length)
    for i,(u,z) in enumerate(rows):
        for side in (-1,1):
            x = u + rand.uniform(-.029,.028)
            y = side*(rand.uniform(.24,.45) if i in (0,n-1) else rand.uniform(.38,.54))
            v = z*curl + side*rand.uniform(-.037,.042) * abs(u*2)
            verts.append((x*length,y*width,v*length))
    verts.extend((x,y,z-depth) for x,y,z in verts[:])
    under = 2*n
    for j in range(n-1):
        a = 2*j
        top = (a,a+2,a+3,a+1)
        faces.append(top)
        faces.append(tuple(t+under for t in reversed(top)))
        ids.extend((0,2))
    sides = list(range(0,under,2)) + list(range(under-1,0,-2))
    for a,b in zip(sides,sides[1:]+sides[:1]):
        faces.append((a,a+under,b+under,b))
        ids.append(1)
    # Different break profiles of the two ends. Only a few facets
    # on the broad tabs still throw an unbroken solar reflection.
    torn = label.startswith(('Seam','Sheared'))
    tab = label.startswith('Sheared')
    if torn:
        for ix in range(under):
            xx,yy,zz = verts[ix]
            end = ix//2
            if end in (0,1,5,6):
                if end in (0,6) and (ix+seed)%2:
                    yy *= rand.uniform(.12,.82)
                zz += length*rand.uniform(-.059,.084)
            elif end == 4 and seed%3 == 1:
                zz += length*(.073 if ix%2 else -.029)
            for k0,dz in ((ix,0.),(ix+under,-depth)):
                verts[k0] = (xx,yy,zz+dz)
        if tab:
            ids[4] = 3
            ids[3 if seed%2 else 7] = 4
        elif seed%4 == 1:
            ids[5] = 4
    ob = k.mesh(label,verts,faces,front,None)
    ob.data.materials.append(cut)
    ob.data.materials.append(back)
    if torn:
        ob.data.materials.append(k.mat('Foil crease','DDE1DF',.92,.258))
        ob.data.materials.append(k.mat('Backing paper','CEB68A',.34,.48))
    ob.data.polygons.foreach_set('material_index', ids)
    return ob


def panels(k, debris):
    """Three irregular runs of fragments in the spaces between doors.
    Placement follows the SLA seam radius at each break station."""
    rng = random.Random(SEED+201)
    groups = ((-45,4.47,1.65,1.15,.22),(45,2.18,1.84,1.36,-.20),
              (-135,5.2,1.02,1.09,.32))
    height = base.SM-base.HINGE
    # Fixed release directions. Each tab has one intact plane. Work
    # back from one glint to its attitude at the separation seam.
    catches = ((34,47),(58,-25),(26,-69),(69,118),(53,12),(43,156),(83,-41))
    for i in range(SPLINTER_COUNT+TAB_COUNT):
        tab = i >= SPLINTER_COUNT
        group = (0,0,1,2,1,1,0,2,0,0,2)[i%11]
        az, mid, spread, speed, skew = groups[group]
        z = mid+spread*rng.uniform(-1.,1.)
        r = base.R_STAGE + (base.R_SM-base.R_STAGE)*z/height
        f = base.SEPARATE+rng.uniform(0.,.23)
        p = base.polar(r+.02,az,z+base.HINGE-base.ZERO)
        v = base.polar(speed*rng.uniform(.53,1.19),az+rng.uniform(-12.,12.),
                       skew+rng.uniform(-.44,.33))
        # Keep the last of the spray inside the LIFE envelope.
        coast = (base.FRAMES['S2']-f)/FPS
        for a in range(2):
            v[a] = (max(-6.92,min(6.92,p[a]+v[a]*coast))-p[a])/coast
        length = rng.uniform(.039,.075) if tab else rng.uniform(.004,.023)
        if tab and i-SPLINTER_COUNT in (1,4):
            length *= 1.17
        if not tab and i%11 in (2,7,8):
            length *= 1.47
        name = 'Sheared tab.%02d'%(i-SPLINTER_COUNT) if tab else 'Seam shred.%02d'%i
        ob = foil(k, name, SEED+300+i, length, length*rng.uniform(.42 if tab else .18,.78), rng.uniform(-1.,1.4))
        rate = V((rng.uniform(-7.,7.),rng.uniform(-4.,4.),rng.uniform(-2.,2.)))
        q = base.rz(az) @ base.ry(78) @ base.rz(rng.uniform(-24.,24.))
        peel = random.Random(SEED+2310+i)
        q = q @ base.rx(peel.uniform(-18.,19.)) @ base.ry(peel.uniform(-7.,9.))
        cue = f
        if tab:
            cue, twist = catches[i-SPLINTER_COUNT]
            p = p+v*((cue-f)/FPS)
            normal = ob.data.polygons[4].normal
            q = glint(p,'S2',cue,twist) @ normal.rotation_difference(V((0,0,1)))
        debris.append((ob,'S2',inertial(ob,cue,p,v,q,rate,born=f)))


def returning(k, debris):
    paths = [((2.53,-5.89,7.84),(.037,-.027,.081),.037,28),
             ((-4.13,-1.31,3.85),(-.033,.022,.085),.063,55),
             ((.45,-3.06,21.15),(-.016,.006,.209),.027,8)]
    for i, (p,v,w,f) in enumerate(paths[:RETURN_COUNT]):
        ob = foil(k,'Distant.%02d'%i,SEED+500+i,w,w*(.41+.16*i))
        q = glint(p,'S3',f,114*i)
        rate = V((.79+1.23*i,2.-.42*i,.57+1.2*i))
        debris.append((ob,'S3',inertial(ob,f,p,v,q,rate)))


def tape_chip(k):
    """A 13 mm torn corner of metallised tape in close-up. Two straight
    mill-slit edges were damaged very differently. A small part of one
    strip still has a plane bright enough to throw the Sun into the lens.

    Stations in mm, along the strip. Each records left edge, fold line,
    right edge and height of the fold. The hooked end has rolled back.
    """
    profile = [
        (-6.5,-.90,-.56,-.36, 1.18),
        (-6.3,-1.51,-.48, .10, 1.06),
        (-5.9,-1.57,-.36,1.72, .80),
        (-5.3,-1.89,-.24,1.96, .41),
        (-4.8,-2.72,-.11,1.92, .11),
        (-4.5,-2.69,-.06,1.94, .05),
        (-3.5,-2.65, .12,1.93, .01),
        (-2.7,-2.65, .18,1.81,-.05),
        (-2.3,-2.66, .26, .86,-.04),
        (-1.4,-2.60, .39,1.89,-.06),
        ( -.2,-2.61, .57,1.98,-.02),
        ( .35,-2.61, .67,2.12, .01),
        (1.55,-2.59, .86,2.22, .07),
        (2.08,-2.21, .97,2.34, .14),
        (2.45,-1.41,1.06,2.44, .21),
        (3.08,-2.17,1.14,2.54, .44),
        (3.75,-1.81,1.26,2.39, .76),
        (4.43,-.38,1.43,2.69, .94),
        (4.74,-.68,1.53,2.76, .91),
        (5.25,-.41,1.57,2.51, .65),
        (5.76, .46,1.65,2.34, .25),
        (6.50,1.64,1.88,2.41,-.42),
    ]
    across = (-1.,-.87,-.62,-.28,-.10,-.045,0.,.067,.18,.58,.84,1.)
    verts, faces, ids = [], [], []
    n, m = len(profile), len(across)
    for i, (x, left, crease, right, z0) in enumerate(profile):
        for j, t in enumerate(across):
            y = crease + abs(t)*((left if t < 0 else right)-crease)
            # Delamination along a squeezed, rolled selvage. Keep one
            # off-centre plane, give its two ends different curvatures.
            z = z0 - (y-crease)*(.037*x + .014) - .046*max(0,y-crease)
            z -= .67*(math.hypot(max(0, y-crease),.11)-.11)
            z += .072*t*t*math.sin(2.8*x+3*t) + .043*math.cos(x+y*1.41)
            z += max(0,-t-.84)**2*5.1
            # Pinched on one side near a nick across the mill edge.
            # This throws a brief line of shade into the specular face.
            z += .36*max(0.,-t-.09)*math.exp(-((x+1.32+.55*t)/.85)**2)
            z += .21*max(0.,x-1.6)*max(0.,-t-.22)
            verts.append((x,y,z))
    span = GAP_MM*.001 / (profile[-1][0]-profile[0][0])
    verts = [V(p)*span for p in verts]
    # Offset the entire fold across its flat axis. Offsetting along
    # each vertex normal can double the seam back into the narrow tip.
    count = len(verts)
    verts.extend(v - V((0.,0.,.000074)) for v in verts[:])
    for i in range(n-1):
        for j in range(m-1):
            a = i*m+j
            ff = (a,a+m,a+m+1,a+1)
            faces.extend((ff,tuple(count+j for j in reversed(ff))))
            # The folded-back strip has been scuffed along the crease.
            # It rolls out of the light gently after the main reflection.
            worn = j == 0 or j >= 7 or (j < 3 and i > 10) or (i < 6 and j > 3)
            # A second turn at the hooked end, cooler than the adhesive.
            cut = (i in (4,5,6) and j<5) or (i>16 and j in (2,3,4))
            ids.extend((3 if cut else 1 if worn else 0, 2))
    ring = [m*i for i in range(n)] + list(range(count-m+1,count))
    ring += [m*i+m-1 for i in range(n-2,-1,-1)] + list(range(m-2,0,-1))
    for a,b in zip(ring,ring[1:]+ring[:1]):
        faces.append((a,a+count,b+count,b))
        ids.append(1)
    silver = k.mat('Aluminised tape','D8DBDA',.974,.264,noise=1480,bump=.000009)
    scuff = k.mat('Sheared margin','A49F94',.86,.49,noise=937,bump=.000017)
    back = k.mat('Bared backing','79634A',.86,.62,noise=1140,bump=.000016)
    obj = k.mesh('Crossing',verts,faces,silver,None)
    obj.data.materials.append(scuff)
    obj.data.materials.append(back)
    obj.data.materials.append(k.mat('Fold edge','AABAC5',.65,.385))
    obj.data.polygons.foreach_set('material_index',ids)
    return obj


def crossing(k,debris):
    chip = tape_chip(k)
    q = glint(GAP_POINT,'S4',GAP_FRAME,GAP_TWIST) @ base.ry(GAP_PITCH)
    debris.append((chip,'S4',inertial(chip,GAP_FRAME,GAP_POINT,GAP_VELOCITY,q,GAP_SPIN)))
    # A much closer sliver, passing through one corner of the macro.
    # Its mirror axis misses the lens so even at its peak it reads soft.
    small = foil(k,'Sliver',SEED+621,.0015,.00046,curl=.065)
    q = glint(MACRO_POINT,'S5',MACRO_FRAME,41.) @ base.rx(8.25)
    path = inertial(small,MACRO_FRAME,MACRO_POINT,MACRO_VELOCITY,q,(.14,3.67,-1.6))
    debris.append((small,'S5',path))


def release(k,debris):
    """Three pinched curls at the release stations. 31 seconds of drift by
    the cut. Never parent them to the outgoing pair."""
    paths = [(-90,(.054,-.075,.144),.033,19),
             (0,(.031,.042,.069),.021,49),
             (90,(-.037,.064,.058),.027,9)]
    for i,(a,v,w,f) in enumerate(paths[:RELEASE_COUNT]):
        p = base.polar(base.SHOE_R,a,base.SHOE_Z-base.ZERO+.07)
        x = p+V(v)*((f-base.EJECT)/FPS)
        ob = foil(k,'Lead curl.%02d'%i,SEED+700+i,w,w*(.26+.14*i),1.54-i*.45)
        q = glint(x,'S6',f,-14.-46*i)
        rate = V((.83+1.3*i,1.79,-.79+i))
        debris.append((ob,'S6',inertial(ob,f,x,v,q,rate)))


def build():
    k = shared._Kit('LIFE_Free')
    k.collection = base.collection('LIFE')
    films, debris = [], []
    hydrogen(k,films)
    reaction_control(k,films)
    ice(k,debris)
    panels(k,debris)
    returning(k,debris)
    crossing(k,debris)
    release(k,debris)

    @base.on_shot
    def flight(sid):
        for ob, shot, (on,off) in films:
            ob.animation_data_clear()
            ob.hide_render = shot != sid
            ob.hide_viewport = shot != sid
            if shot == sid:
                # Don't charge transparent bounces on coasting frames.
                for f,hidden in ((on-1,True),(on,False),(off,True)):
                    ob.hide_render = hidden
                    ob.keyframe_insert('hide_render',frame=f)
        for ob, shot, keys in debris:
            ob.animation_data_clear()
            ob.hide_render = shot != sid
            ob.hide_viewport = shot != sid
            if shot == sid:
                keys()
