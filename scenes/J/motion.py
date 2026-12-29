"""Wind on the ground and over the far field. J, Fort-Lamy, 24 fps.
Coordinates here are the surveyed apron axes. No changes to the camera,
the stationary machine, package animation, sun or cloud cue.
"""
import math
from math import sin, cos, exp, pi
import bpy
import base

PREFIX = 'MOTION_'
FPS = base.FPS


def _present(package):
    group = bpy.data.collections.get(package)
    return group is not None and any(o.type == 'MESH' and o.name.startswith(package+'_')
                         and not o.hide_render for o in group.all_objects)


def _object(name, verts, faces, mats, origin):
    name = PREFIX + name
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    for mat in mats:
        mesh.materials.append(mat)
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    bag = bpy.data.collections.get('MOTION')
    if bag is None:
        bag = bpy.data.collections.new('MOTION')
        bpy.context.scene.collection.children.link(bag)
    bag.objects.link(ob)
    ob.location = base.at(*origin)
    ob.rotation_euler = base.ROT
    return ob


def _linear(owner, name):
    action = owner.animation_data.action
    action.name = PREFIX + name
    for fc in action.fcurves:
        for pt in fc.keyframe_points:
            pt.interpolation = 'LINEAR'


def _shade_shader():
    """Optical transmission through thin irregular patches of suspended
    fines. Only sample on the shadow path to the low sun. There is no
    visible surface, volume sampling, diffuse occlusion or added light."""
    name = PREFIX + 'Sun transmission'
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()

    def put(kind, x, y):
        n = nt.nodes.new('ShaderNode'+kind)
        n.location = x,y
        return n

    q = put('Attribute', -430, 200)
    q.attribute_name = PREFIX+'Extinction'
    geo = put('NewGeometry', -640, -120)
    dot = put('VectorMath', -430, -90)
    dot.operation = 'DOT_PRODUCT'
    dot.inputs[1].default_value = base.SUN_VEC
    nt.links.new(geo.outputs['Incoming'], dot.inputs[0])
    limit = put('Math', -240, -90)
    limit.operation = 'ABSOLUTE'
    nt.links.new(dot.outputs['Value'], limit.inputs[0])
    peak = put('MapRange', -60, -90)
    peak.inputs['From Min'].default_value = .999
    peak.inputs['From Max'].default_value = .9999
    nt.links.new(limit.outputs[0], peak.inputs['Value'])
    att = put('Math', 130, 200)
    att.operation = 'MULTIPLY'
    nt.links.new(q.outputs['Fac'], att.inputs[0])
    nt.links.new(peak.outputs[0], att.inputs[1])
    fall = put('Math', 320, 200)
    fall.operation = 'SUBTRACT'
    fall.inputs[0].default_value = 1.
    nt.links.new(att.outputs[0], fall.inputs[1])
    tr = put('BsdfTransparent', 515, 200)
    nt.links.new(fall.outputs[0], tr.inputs[0])
    nt.links.new(tr.outputs[0], put('OutputMaterial', 730, 200).inputs['Surface'])
    return m


def _skirt(name, v, bounds, bands, speed, phase, unit=1.):
    """Sample the integrated opacity in a vertical section sunwards of
    the ground it shades. u, v in the density drawing are in shadow space.
    The real sun, including its angular width, softens it on the slab."""
    su, sv, _ = base.uv(*base.SHADOW_PER_M)
    l, r, near, far = bounds
    verts, faces, values = [], [], []
    nx, ny = 132, 45
    stride = nx + 1
    for j in range(ny+1):
        g = near + (far-near)*j/ny
        z = (g*unit-v)/sv
        for i in range(nx+1):
            x = l + (r-l)*i/nx
            verts.append((x*unit-z*su, 0., z))
            # The fringes curl, with sheared gaps and sheltered pockets.
            p = .36*x + .121*g + phase
            q = .205*x - .095*g - phase
            a = x + 1.07*sin(p) + .54*sin(p*2.28+q)
            b = g + 4.4*sin(q) + 2.6*cos(p*1.69)
            depth = 0.
            for cx, cy, width, length, skew, peak in bands:
                X = (a - cx - skew*(b-cy))/width
                Y = (b - cy)/length
                depth += peak * exp(-1.6*(X*X+Y*Y))
            edge = min(1., min(i,nx-i)/10., min(j,ny-j)/6.)
            edge = edge*edge*(3.-2.*edge)
            depth *= edge*(.93+.09*cos(.33*p-1.33*q)+.08*sin(2.34*p+.87*q))
            values.append(1.-exp(-depth))
            if j and i:
                h = len(verts)-1
                faces.append((h-stride-1,h-stride,h,h-1))
    ob = _object(name, verts, faces, [_shade_shader()], (0.,v,0.))
    ob.visible_camera = ob.visible_glossy = ob.visible_diffuse = False
    ob.visible_transmission = ob.visible_volume_scatter = False
    ob.display_type = 'WIRE'
    att = ob.data.attributes.new(PREFIX+'Extinction', 'FLOAT', 'POINT')
    att.data.foreach_set('value', values)
    # A broad, uneven roll. Changes of height of a few centimetres
    # travel much farther along the ground at two degrees elevation.
    wu, wv = base.WIND_UV[:2]
    for frame in range(-2, 221):
        t = (frame-1)/FPS
        run = speed*(.86*t + .30*sin(.84*t+phase) + .12*sin(1.68*t-.63))
        lift = .049*sin(t*1.37+phase)+.083*sin(t*.694-.37*phase)
        ob.location = base.at(wu*run,v+wv*run,lift*unit)
        ob.keyframe_insert('location',frame=frame)
    _linear(ob, name)
    return 1


def _close_air():
    if not _present('SPALL'):
        return 0
    # Smaller curls in the flow just past the white stripe. The shadow
    # coordinates in this one drawing are centimetres, the origin is
    # unchanged. The vertical section is at v = -24.8 m.
    return _skirt('Near wind', -24.8, (-152.,65.,-2616.,-2488.), (
        (-101.,-2550.,21.,44.,-.12,.44),
        (-74.,-2592.,17.,15.,-.19,.21),
        (-46.,-2572.,19.,26.,.79,.72),
        (-28.,-2541.,26.,32.,.24,.28),
        (-39.,-2590.,14.,12.,.13,.42),
        (-22.,-2597.,9.,14.,-.55,.17),
        (19.,-2531.,17.,28.,-.21,.38),
    ), .163, 1.54, .01)


def _apron_air():
    if not _present('APRON'):
        return 0
    return _skirt('Low wind', -54., (-25.,56.,-193.,-59.), (
        (-5.8,-129.,4.97,45.,-.112,.71),
        (-12.,-102.,7.,26.,-.11,.39),
        (1.2,-161.,6.4,22.,.09,.37),
        (-1.5,-117.,2.7,21.,-.12,.09),
        (26.2,-84.,12.,25.,-.21,.36),
        (34.8,-113.,14.,36.,-.28,.26),
    ), .97, -.72)


def _field_air():
    if not _present('PLAIN'):
        return 0
    return _skirt('Far wind', 351., (-64.,145.,63.,338.), (
        (-21.,195.,26.,70.,-.18,.55),
        (2.,231.,15.,66.,.18,.76),
        (21.,259.,15.,44.,.21,.34),
        (39.,121.,21.,72.,-.28,.60),
        (67.,172.,16.,65.,.19,.57),
        (102.,248.,21.,67.,.12,.35),
    ), 1.13, 1.82)


def _pose_keys(ob, frames, sample):
    """Absolute shapes baked through the handles. Frame sampling and
    subframe interpolation work without a previous depsgraph evaluation."""
    for i, f in enumerate(frames):
        k = ob.shape_key_add(name=PREFIX+'%03d'%f, from_mix=False)
        if i == 0:
            keys = ob.data.shape_keys
            keys.name = ob.name
            keys.use_relative = False
        else:
            k.data.foreach_set('co', sample(f).astype('f').ravel())
        k.interpolation = 'KEY_LINEAR'
        keys.eval_time = k.frame
        keys.keyframe_insert('eval_time',frame=f)
    _linear(keys, ob.name[len(PREFIX):])


def _thin_material(name, rgb, transmission):
    m = bpy.data.materials.new(PREFIX+name)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*rgb,1.)
    b.inputs['Roughness'].default_value = .71
    b.inputs['Specular IOR Level'].default_value = .19
    trans = t.nodes.new('ShaderNodeBsdfTranslucent')
    trans.inputs[0].default_value = (*rgb,1.)
    trans.location = 20,-610
    a = t.nodes.new('ShaderNodeMixShader')
    a.inputs[0].default_value = transmission
    a.location = 400,150
    out = t.nodes.get('Material Output')
    out.location = 640,150
    t.links.new(b.outputs[0],a.inputs[1])
    t.links.new(trans.outputs[0],a.inputs[2])
    t.links.new(a.outputs[0],out.inputs['Surface'])
    return m


def _snag():
    """The papery split end of a bit of dry grass trapped in the left
    bead of the expansion joint. The loose fibres trail the folded stem.
    Bend angles are integrated along the strip to keep its arc length."""
    if not _present('SPALL'):
        return 0
    import numpy as np
    rng = np.random.default_rng(29754)
    n = 64
    s = np.linspace(0.,1.,n+1)

    def ease(t,a,b):
        u = np.clip((t-a)/(b-a),0.,1.)
        return u*u*(3.-2.*u)

    def pulse(t):
        return (.10*np.sin(.24*t-.38)+.051*np.sin(.55*t-.76)
                +.26*np.exp(-((t-40)/4.3)**2)+.83*np.exp(-((t-54)/8.7)**2)
                -.21*np.exp(-((t-67)/5.4)**2)+.14*np.exp(-((t-73)/3.5)**2))

    # One continuous rolled blade. The nine divisions share the last
    # ring with the intact lamina, then tear away at different heights.
    # Columns give length, root width, delay of separation and shade.
    splits = ((65,.285,2,1),(58,.116,0,2),(61,.394,1,1),
              (56,.085,6,2),(62,.074,5,1),(54,.098,3,2),
              (49,.091,1,2),(61,.039,7,2),(52,.137,4,1))
    order = (4,7,1,0,2,6,3,8,5)
    widths = np.asarray([splits[i][1] for i in order])
    edge = np.cumsum(np.r_[0.,widths]) - widths.sum()*.5
    edge = np.interp(np.arange(19)*.5,np.arange(10),edge)
    ids, faces, pigment = [], [], []
    def strip(k, first, last, xs, previous, delay, shade):
        for j in range(first,last):
            row = []
            t = max(0.,(j-first-delay+1)/(last-first-delay))
            for ix, x in enumerate(xs):
                row.append(len(ids))
                ids.append((k,j,x,t,rng.normal(0,.027)))
                if previous is None or ix==0:
                    continue
                faces.append((previous[ix-1],previous[ix],row[ix],row[ix-1]))
                pigment.append(0 if j<19 else (2 if k==0 and ix==9 else shade))
            previous = row
        return previous

    join = strip(0,0,30,edge,None,0,1)
    for index, k in enumerate(order):
        stop,_,delay,shade = splits[k]
        i = 2*index
        strip(k+1,30,stop,edge[i:i+3],join[i:i+3],delay,shade)
    k,j,x,l,rough = np.array(ids).T
    j = j.astype(int)
    loose = (k>0)*l**1.5
    cross = (x*(1-.81*(k>0)*l**2)+rough*.23)*(.65+.87*np.sin(s[j]*pi))
    bend = -.54*x*x + .13*np.sin(7*x+.12*j) + rough*.32
    anchor = (base.SLOT_U - .0074, base.SLOT_V - .035, -.0076)
    flex = ease(s,.205,.49)
    curve = ease(s,.31,.51)

    def pose(f):
        # Tilt follows gust pressure. A flexural wave travels out to
        # the fray as load comes off. The bottom 7 mm stay in the tar.
        t = f - 4.2*s
        wind = pulse(t)
        az = (-1.29 + 1.1*curve + flex*(.24*np.cos(9*s+.13*t)+.41*wind))
        angle = (1.61 - 1.58*flex + .26*np.sin(11*s-1.41)*flex
                 + .18*np.cos(14*s-.67)*(1.-flex)
                 + flex*(.41*wind + .084*np.sin(.41*t-2.37)
                         +.067*np.sin(.81*t-.33)))
        axis = np.stack((np.cos(angle)*np.cos(az),np.cos(angle)*np.sin(az),
                         np.sin(angle)),axis=1)
        centre = np.zeros((n+1,3))
        centre[1:] = np.cumsum(axis[1:]*.58,axis=0)
        turn = .52 + .69*np.sin(8*s+1.) + flex*(.29*np.sin(.43*t)+.88*wind)
        h = np.stack((-np.sin(az),np.cos(az),az*0),axis=1)
        w = np.cos(turn)[:,None]*h + np.sin(turn)[:,None]*np.cross(axis,h)
        b = np.cross(axis,w)
        tip = f-.086*j
        a = cross+loose*(3.3*np.sin(3.79*k+.05*j)+.55*np.sin(.55*tip+k))
        d = bend+loose*(2.64*np.cos(3.51*k-.044*j)+.78*np.cos(.79*tip-k))
        p = centre[j]+a[:,None]*w[j]+d[:,None]*b[j]
        return p*.001

    frames = range(-2,221)
    mats = [_thin_material('Bark',(.20,.123,.069),.22),
            _thin_material('Sisal',(.49,.333,.158),.43),
            _thin_material('Pale fibres',(.59,.424,.246),.49)]
    ob = _object('Snag on tar', pose(frames.start).tolist(), faces, mats, anchor)
    ob.data.polygons.foreach_set('material_index',np.array(pigment,dtype='i'))
    for poly in ob.data.polygons:
        poly.use_smooth = True
    _pose_keys(ob, frames, pose)
    return 1


def _wing_colour():
    # Backlit silhouettes in the dust column above the plain. Clear sky
    # passes through to give distance without another source of light.
    mat = bpy.data.materials.new(PREFIX+'Beyond the turnout')
    mat.use_nodes=True
    t = mat.node_tree
    body = t.nodes.get('Principled BSDF')
    body.inputs['Base Color'].default_value = (.107,.094,.079,1.)
    body.inputs['Roughness'].default_value = .89
    body.inputs['Specular IOR Level'].default_value = .07
    sky = t.nodes.new('ShaderNodeBsdfTransparent')
    sky.location = 70,380
    a = t.nodes.new('ShaderNodeMixShader')
    a.inputs[0].default_value = .278
    a.location = 390,270
    out = t.nodes.get('Material Output')
    out.location = 630,270
    t.links.new(body.outputs[0],a.inputs[1])
    t.links.new(sky.outputs[0],a.inputs[2])
    t.links.new(a.outputs[0],out.inputs[0])
    return mat


def _returning(name, mat, launch, velocity, size, rate, phase, coasts):
    """A long-legged wader seen in three-quarter silhouette. Shoulders
    drive the stroke, primaries follow it, wrist folds on the recovery.
    Gliding sections change the bank, wing camber and vertical rate."""
    import numpy as np
    verts, faces = [], []
    def loft(rows):
        for r,(x,y,z,w,h) in enumerate(rows):
            for c in range(8):
                a = pi*c*.25
                verts.append((x,y+w*cos(a),z+h*sin(a)))
                j = len(verts)-1
                if r:
                    k = j-1 if c else j+7
                    faces.append((k-8,j-8,j,k))
    # tail, torso, tucked neck, head, bill
    loft(((-.452,0,.051,.129,.007),(-.29,0,.018,.092,.051),
          (-.172,0,-.006,.119,.098),(.014,0,0,.107,.121),
          (.15,0,.011,.070,.088),(.22,0,.062,.046,.055),
          (.246,0,.116,.038,.043),(.326,0,.152,.052,.061),
          (.382,0,.146,.033,.036),(.562,0,.113,.002,.003)))
    for sign in (-1.,1.):
        loft(((-.677,.035*sign,-.091,.011,.007),
              (-.584,.026*sign,-.081,.016,.012),
              (-.394,.021*sign,-.049,.012,.011),
              (-.15,.044*sign,-.041,.025,.024)))
    # Station, leading and trailing edges. Individual gaps among the
    # long primaries break up the outline at full extension.
    edge = ((0.,.131,-.194),(.18,.135,-.254),(.31,.155,-.291),
            (.47,.189,-.259),(.61,.153,-.227),(.78,.084,-.158),
            (.88,.019,-.128),(.951,-.04,-.068))
    s = np.linspace(0.,.951,23)
    stations, leading, trailing = np.asarray(edge).T
    chord = np.stack([np.interp(s,stations,outline)
                      for outline in (leading,trailing)],axis=1)
    st = []
    def web(pair):
        for i,(a,x,y) in enumerate(pair):
            st.extend(((a,x),(a,y)))
            j = len(verts)+len(st)-1
            if i:
                faces.append((j-3,j-2,j,j-1))
    for side in [1.,-1.]:
        web([(side*d,x,y) for d,(x,y) in zip(s,chord)])
        for i in range(6):
            x = .105-i*.061
            reach = (.857,.937,.984,.953,.881,.833)[i]
            web(((side*.622,x+.06,x-.026),(side*(reach-.066),x-.046,x-.11),
                 (side*reach,x-.102,x-.132)))
    rest = np.array(verts)
    r, x = np.array(st).T
    side = np.sign(r)
    dist = np.abs(r)
    # Approximate a curved wing by rotating short segments from the root out.
    span = np.linspace(0.,1.,40)
    hand = np.clip((span-.37)/.33,0.,1.)
    arm = np.clip((dist-.32)/.47,0.,1.)
    def flight(f):
        t = (f-1)/FPS
        q = rate*2.*pi*t+phase+.23*sin(t*2.93+phase)
        gain = 1.
        for start, stop in coasts:
            d = max(0.,start-f,f-stop)/7.
            d = min(1.,d)
            gain *= d*d*(3.-2.*d)
        return t,q,gain

    def pose(f):
        t,q,strength = flight(f)
        recover = max(0.,cos(q))**2*strength
        ang = .127+.055*sin(2.1*t+phase)+strength*(.65*np.sin(q-span*.9)
              +.15*np.sin(2.*q-span*.82)-.41*hand*max(0.,cos(q)))
        ang -= hand*(.144+.12*recover)
        # Wrist sweeps aft on the upstroke.
        back = .49*recover*hand
        d = np.stack((-np.sin(back),np.cos(back)*np.cos(ang),
                      np.cos(back)*np.sin(ang)),1)
        path = np.zeros_like(d)
        path[1:]=np.cumsum(d[1:]/(len(span)-1),axis=0)
        wing = np.array([np.interp(dist,span,row) for row in path.T]).T
        wing[:,0] += x
        wing[:,1] *= side
        wing[:,2] += .023+x*(.16+.51*arm*recover)
        v = np.concatenate((rest,wing),axis=0)
        # One oblique bank in each glide.
        roll = .092*sin(t*2.7+phase)+.206*(1.-strength)*sin(1.62*t+phase+.24)
        c,b = cos(roll),sin(roll)
        v[:,1],v[:,2] = c*v[:,1]-b*v[:,2], b*v[:,1]+c*v[:,2]
        return v*size

    def track(f):
        t,q,power=flight(f)
        u,v,z=launch
        du,dv=velocity
        a = .625*t+phase
        dz = .61*cos(.72*t+phase)-.46*t + .34*sin(1.5*t+phase)
        return (u+du*t+.86*sin(a), v+dv*t+1.3*cos(a),
                z+dz-.045*sin(q-.47)*power)
    frames = range(-2,221)
    ob = _object(name, pose(frames.start).tolist(), faces, [mat], launch)
    ob.visible_shadow = ob.visible_glossy = ob.visible_diffuse = False
    ob.visible_transmission = ob.visible_volume_scatter = False
    _pose_keys(ob, frames, pose)
    for f in frames:
        before, after = track(f-1),track(f+1)
        ob.location = base.at(*track(f))
        ob.rotation_euler.z = base.YAW + math.atan2(after[1]-before[1],after[0]-before[0])
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('rotation_euler',index=2,frame=f)
    _linear(ob,name+' / glide')


def _flight():
    if not _present('GROVE'):
        return 0
    mat = _wing_colour()
    _returning('Towards the river I', mat, (-15.4,241.,16.76),(-7.1,9.45),
               1.06,2.64,1.98,((-29,-9),(22,43),(79,117),(152,171),(194,205)))
    _returning('Towards the river II', mat, (-10.85,266.,15.12),(-7.33,9.68),
               .936,2.86,3.86,((12,30),(57,77),(115,126),(150,188)))
    return 2


def _airborne():
    """A few midges holding station in the lee of the grass, only just
    catching the light. The wings beat faster than a shutter exposure,
    so give them a thin swept surface. Body size and wing reach in mm."""
    if not _present('WEEDS'):
        return 0
    import numpy as np
    rng = np.random.default_rng(18311)
    # Offsets from the survey peg on the stripe in metres.
    u = np.array((-.19,-.17,-.142,-.13,-.052,-.023,.057,.104,.176,.232))
    v = np.array((.315,.462,.66,.48,.371,.425,.285,.294,.506,.467))
    height = np.array((.023,.068,.034,.040,.083,.035,.018,.070,.032,.023))
    n = len(u)
    phase,offset,turn = rng.uniform(0,2*pi,(3,n))
    speed = rng.uniform(.035,.081,n)
    size = rng.uniform(.815,1.28,n)
    sway = rng.uniform(.008,.018,n)
    scale = rng.uniform(.68,.98,n)

    # An abdomen, thorax and two translucent fans.
    body = [(1.,0.,0.),(.25,.34,.08),(.25,-.34,.08),(.26,0.,.34),
            (.21,0.,-.24),(-1.52,0.,-.41)]
    fs = [(0,1,3),(0,3,2),(0,2,4),(0,4,1),(5,3,1),(5,2,3),(5,4,2),(5,1,4)]
    for sign in (-1.,1.):
        i = len(body)
        body.extend([(.25,.13*sign,.07),(.54,.89*sign,1.09),(.27,1.95*sign,1.61),
                     (-.35,2.27*sign,.98),(-1.11,1.93*sign,.15),(-1.33,1.43*sign,.04)])
        fs.append(tuple(range(i,i+6)))
    pts = np.array(body)[None,:,:]*.001*size[:,None,None]
    vx,vy,vz = pts[:,:,0],pts[:,:,1],pts[:,:,2]

    def pose(f):
        t = (f-42)/FPS
        # Stragglers are left in the eddy for longer. The drift weakens
        # after the wave of pressure, but never reverses as a group.
        run = (.65*t+.18*np.tanh(1.93*t-.97))
        p = phase+scale*t*3.5
        q = offset+scale*t*4.92
        r = turn+scale*t*8.17
        x = u + speed*run + sway*(np.sin(p)+.24*np.sin(r))
        y = v + .087*speed*run + sway*(1.43*np.cos(q*.64)+.284*np.sin(p))
        z = height + .009*np.sin(q)+.0035*np.cos(r)
        a = (turn+.86*np.sin(q*.5)+.41*np.sin(p))[:,None]
        b = (.47*np.cos(q+.68)+.44*np.sin(r))[:,None]
        roll = vy*np.cos(b)-vz*np.sin(b)
        return np.stack((x[:,None]+vx*np.cos(a)-roll*np.sin(a),
                         y[:,None]+vx*np.sin(a)+roll*np.cos(a),
                         z[:,None]+vz*np.cos(b)+vy*np.sin(b)),axis=-1).reshape((-1,3))
    frames = range(-2,221)
    mat = _thin_material('Wing membrane',(.77,.66,.46),.74)
    dark = _thin_material('Chitin',(.042,.026,.013),.12)
    faces = [tuple(i*len(body)+j for j in face) for i in range(n) for face in fs]
    ob = _object('Motes', pose(frames.start).tolist(), faces, [dark,mat], (0.,base.SLOT_V,0.))
    for i, p in enumerate(ob.data.polygons):
        p.material_index = int(i%len(fs)>=8)
    ob.visible_shadow = ob.visible_glossy = ob.visible_diffuse = False
    _pose_keys(ob,frames,pose)
    return 1


def apply():
    """Make the set that is in the scene move."""
    for name, build in (('snag', _snag),
                        ('midges', _airborne),
                        ('light beyond the line', _close_air),
                        ('apron wind', _apron_air),
                        ('field wind', _field_air),
                        ('flight', _flight)):
        try:
            print('MOTION', name, build(), 'objects')
        except Exception as exc:
            print('MOTION', name, '0 objects', str(exc))
