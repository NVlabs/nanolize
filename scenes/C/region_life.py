"""Flight 376 | LIFE. The final, wind-sheared remnant of the ice shelf.

All distances metres. Each mesh rides BASE_AIR. t parameterizes the
length of a folded sheet in units of 14.58 m, from the S3/S4 cut southward.
The shader sees a smooth, integrated optical depth through each fold. Nine
folds cross the camera beam. Two broader folds appear in reflections and
one filters the sun. These separate ray paths avoid counting ice twice.

To retime a feature, change its station t. At that station it passes the
specified (x, y, z) on S4 frame t. The shutter integrates half a station.
Three shape keys introduce local crosswind shear in the departing fibres.

Tune VEIL / LIP / FORKS for seal visibility, BANK for the real glass return,
SHADE for solar extinction. The shader uses LIFE_Fold recorded on the mesh.
Its components are transverse position, station and integrated opacity.
"""
from math import sin, cos, exp, radians
import bpy
import base

ID = 'LIFE'
SEED = 376
LOW, HIGH = base.AIR_BOX[ID]
START = base.ENTRY['S4']
SKIM, CURL, BLUE = (base.CUES[k]-START for k in ('skim','curl','blue'))
H = base.HERO_POINT
SUN = base.SUN_VECTOR
VEIL = .094
LIP = .184
BANK = .88
SHADE = .882
BANK_RADIUS = 23.
BANK_SEED, RETURN_SEED = 2.91, 4.81
SNAG_SEED = -.43
ROLL_SEED = .632
# Resolution in quads along the flight path and across each fold.
CREST_GRID, LIP_GRID = (124,46), (94,32)
FORK_GRID, WISP_GRID = (74,28), (62,22)
BANK_GRID, RETURN_GRID, SHADE_GRID = (143,178), (76,55), (127,98)
# Two translucent cutouts, two evaporated nicks and two thicker folds.
WINDOWS = ((.21,12,.52,7.8),(-.28,24,.42,5.9))
UPPER_BREAKS = ((21,3.4),(35,3.))
DEEP_FOLDS = ((23,3.,.23),(30.8,3.5,.40))
SHADE_CUTS = ((12.2,3.98,6.1),(29.8,2.22,-7.6))
# Forks share an origin, diverge, then unravel at different rates.
# Name, phase envelope, height, half width, peak opacity, turn, swirl seed
FORKS = (
    ('Lee', (31,39,43.05,49.6), .493, .486, .302, -3.59, None),
    ('Weather', (31,36,40,48), .542, .389, .171, 2.82, .72),
)
# Name, envelope, x at waist, height, offset, half width and opacity.
STREAMERS = (
    ('Draw', .85,6,13,21, -.98,.78,-.18,.46,.048),
    ('Snag', 14,20,27,35, -.21,.72,.06,.34,.070),
    ('Thread', 35,41,44,BLUE-2, -.13,.476,.06,.192,.059),
)


def ramp(a,b,x):
    u = min(1., max(0.,(x-a)/(b-a)))
    return u*u*(3-2*u)


def bell(x):
    return exp(-x*x)


def pulse(t, a,b,c,d):
    return ramp(a,b,t)*ramp(d,c,t)


def parcel(t, x,y,z):
    return base.encounter(START+t,(x,y,z))


class Scatter:
    """Thin-ice approximation I_out = (1-alpha) I_in + alpha L_scattered."""
    def __init__(self, tag):
        self.mat = m = bpy.data.materials.new('LIFE_'+('' if tag=='Umbra' else 'EMIT_')+tag)
        m.use_nodes = True
        m.cycles.emission_sampling = 'NONE'
        self.tree = m.node_tree
        self.tree.nodes.clear()
        self.attr = self.node('Attribute', attribute_name='LIFE_Fold').outputs['Vector']
        self.r, self.t, self.cover = self.node('SeparateXYZ',self.attr).outputs
        if tag != 'Umbra':
            self.geo = self.node('NewGeometry').outputs
            self.ray = self.geo['Incoming']

    def node(self,kind,*args,**props):
        n = self.tree.nodes.new('ShaderNode'+kind)
        n.name = 'LIFE_'+n.name
        for k,v in props.items():
            setattr(n,k,v)
        for i,a in enumerate(args):
            if a is None:
                continue
            if hasattr(a,'node'):
                self.tree.links.new(a,n.inputs[i])
            else:
                n.inputs[i].default_value = a
        return n

    def op(self,op,*args):
        return self.node('Math',*args,operation=op).outputs[0]

    def mul(self,a,b):
        return self.op('MULTIPLY',a,b)

    def add(self,a,b):
        return self.op('ADD',a,b)

    def vec(self,*args):
        return self.node('CombineXYZ',*args).outputs[0]

    def vop(self,op,a,b):
        return self.node('VectorMath',a,b,operation=op).outputs[0]

    def noise(self,xyz,scale,layers=3.,rough=.57):
        n = self.node('TexNoise',xyz)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = layers
        n.inputs['Roughness'].default_value = rough
        return n.outputs['Fac']

    def smooth(self,x,a,b,c,d):
        return self.node('MapRange',x,a,b,c,d,interpolation_type='SMOOTHSTEP').outputs[0]

    def gauss(self,x,mean,radius):
        z = self.mul(self.add(x,-mean),1./radius)
        return self.op('EXPONENT',self.mul(z,self.mul(z,-1.)))

    def warp(self,p,scale,amt):
        q = self.node('TexNoise',p,None,scale,3.35,.54).outputs['Color']
        delta = self.vop('SUBTRACT',q,(.5,.5,.5))
        return self.vop('ADD',p,self.vop('MULTIPLY',delta,amt))

    def roll(self,p,centre,radius,sweep):
        q=self.vop('SUBTRACT',p,centre)
        r2=self.node('VectorMath',q,q,operation='DOT_PRODUCT').outputs[1]
        falloff=self.op('EXPONENT',self.mul(-1./radius**2,r2))
        return self.node('VectorRotate',p,centre,None,self.mul(falloff,sweep),
                         rotation_type='Z_AXIS').outputs[0]

    def feather(self):
        # Grazing rays must never pick up a hard tangent of an optical shell.
        n=self.geo['Normal']
        mu=self.op('ABSOLUTE',self.node('VectorMath',n,self.ray,operation='DOT_PRODUCT').outputs[1])
        return self.smooth(mu,.11,.42,0.,1.)

    def tint(self,weight):
        # Cool underside scattered from the sky and a warmer sunward edge.
        return self.node('MixRGB',weight,(.592,.773,1.,1.),(1.,.996,.959,1.)).outputs[0]

    def finish(self,alpha,colour=None,gain=None,extinction=None):
        if extinction is None:
            transmission = self.op('SUBTRACT',1.,alpha)
        else:
            loss = self.vop('MULTIPLY',extinction,alpha)
            transmission = self.vop('SUBTRACT',(1.,1.,1.),loss)
        shader = self.node('BsdfTransparent',transmission).outputs[0]
        if colour is not None:
            light = self.node('Emission',colour,self.mul(alpha,gain)).outputs[0]
            shader = self.node('AddShader',shader,light).outputs[0]
        out = self.node('OutputMaterial',shader)
        # Arrange by graph depth for inspection in Blender.
        def walk(n,depth):
            if levels.get(n,-1)>=depth:
                return
            levels[n] = depth
            for socket in n.inputs:
                for link in socket.links:
                    walk(link.from_node,depth+1)
        levels, slots = {}, {}
        walk(out,0)
        for n,d in levels.items():
            n.location = (500-d*222, 400-slots.get(d,0))
            slots[d] = slots.get(d,0)+max(315,n.bl_height_default+205)
        return self.mat


def _lee(field):
    """A rolling fold passes between the lens and both ends of the seal."""
    s=Scatter('Lee')
    along=s.node('SeparateXYZ',s.ray).outputs['Y']
    # The axis of the eddy runs obliquely through the parent sheet.
    # Near the waist this pitches the tip into the light for a moment.
    dt=s.add(s.t,-CURL)
    waist=s.mul(dt,s.gauss(dt,0.,3.74))
    x=s.add(s.mul(s.add(s.r,-.195),1.147),s.mul(-.038,waist))
    y=s.add(s.mul(s.add(along,.682),-7.62),s.mul(dt,-.112))
    y=s.add(y,s.mul(.079,waist))
    # Coordinates travel with the same sheared air as the other branches.
    # The angle accounts for parallax from front to back of the fold.
    p=s.vec(s.add(.5,s.mul(x,.5)),s.add(.5,s.mul(y,1./3.4)),0.)
    tex=s.node('TexImage',p,image=field,extension='CLIP').outputs['Color']
    depth,light,fibrils=s.node('SeparateXYZ',tex).outputs
    alpha=s.mul(s.cover,s.mul(depth,1.669))
    # Light travels through the underside first as the lip breaks up.
    torn=s.smooth(s.add(y,s.mul(.38,s.add(fibrils,-.5))),-.479,.184,1.,0.)
    release=s.smooth(s.t,CURL-1.48,CURL+2.53,0.,.91)
    alpha=s.mul(alpha,s.op('SUBTRACT',1.,s.mul(torn,release)))
    alpha=s.mul(alpha,s.feather())
    gain=s.mul(light,1.703)
    return s.finish(alpha,s.tint(s.smooth(light,.34,.81,.14,.99)),gain)


def _curl_profile(s,tag,along,pivot,sweep,seed):
    """Deflect transverse strands around a centre embedded in the ice."""
    x = s.mul(s.r,1.52)
    y = s.add(s.mul(s.add(along,.64),-6.8),s.mul(s.add(s.t,-pivot),-.102))
    if tag=='Roll':
        # Long shallow combing on the windward face before the fork.
        x = s.add(x,s.mul(.188,s.op('SINE',s.mul(y,4.8))))
        y = s.mul(y,.75)
    patch = s.vec(x,y,seed)
    if tag=='Weather':
        # The detached arm rolls in the opposite sense. Its far margin
        # is drawn into short hooks rather than one continuous bright edge.
        k = s.smooth(along,-.3,.37,1.,3.21)
        patch = s.vec(s.mul(x,.94),s.mul(y,k),seed)
        patch = s.roll(patch,(.18,-.433,seed),.27,-1.76)
    q = s.warp(patch,1.26,(1.14,.85,.31))
    q = s.roll(q,(-.12,.045,seed),.60,sweep)
    q = s.warp(q,2.62,(.42,.28,.26))
    # Shear the outside into wisps. Avoid completing a ring.
    if tag=='Roll':
        # Stretch the outer fringe into a second, finer tongue.
        # The shear varies with distance from the rolled edge.
        fringe = s.vec(s.mul(x,4.17),s.mul(y,1.35),s.mul(s.t,.032))
        fringe = s.vop('ADD',fringe,s.vop('MULTIPLY',q,(1.93,1.17,.92)))
        wisps = s.noise(fringe,1.12,3.86,.555)
        ripple = s.noise(fringe,2.96,3.02,.545)
    u = s.node('SeparateXYZ',q).outputs['X']
    edge = s.gauss(u,.03,.232)
    filament = s.gauss(u,-.447,.091)
    thread = s.gauss(u,.395,.05)
    roll = s.add(.147,s.add(s.mul(1.05,edge),s.mul(.424,filament)))
    roll = s.add(roll,s.mul(.31,thread))
    if tag=='Weather':
        p = s.vop('MULTIPLY',q,(3.1,1.77,1.))
        fray = s.noise(p,1.79,3.05,.58)
        vane = s.gauss(s.add(u,s.mul(.62,s.add(fray,-.5))),.225,.102)
        roll = s.add(s.mul(roll,s.smooth(fray,.335,.655,.17,1.24)),s.mul(.64,vane))
    if tag=='Roll':
        filament = s.gauss(s.add(u,s.mul(.41,s.add(wisps,-.5))),.245,.119)
        roll = s.add(roll,s.mul(.54,s.mul(filament,s.smooth(ripple,.29,.68,.09,1.))))
        # Two fluted intrusions where air tears through the sun-facing lip.
        roll = s.mul(roll,s.smooth(s.add(wisps,s.mul(.3,ripple)),.48,.76,.32,1.30))
    return q,roll,x,y


def _mist(tag, pivot=None, sweep=2.96, seed=ROLL_SEED, field=None):
    """Here r goes from -1 to 1 across each streamer. A pivot adds a turn."""
    s = Scatter(tag)
    # r,t are material coordinates carried by the moving ice. The sightline
    # through the finite thickness displaces the sampling point along the lip.
    along = s.node('SeparateXYZ',s.ray).outputs['Y']
    if pivot is not None:
        q,roll,x,y = _curl_profile(s,tag,along,pivot,sweep,seed)
    else:
        q = s.vec(s.mul(s.r,3.8),s.add(s.mul(along,-6.),s.mul(s.t,-.152)),
                  s.add(s.mul(s.t,.028),SEED*.012))
        q = s.warp(s.warp(q,.87,(2.3,1.57,.89)),2.5,(.6,.25,.36))
        roll = 1.
    f = s.noise(q,1.53,4.6,.637)
    fine = s.noise(s.vop('MULTIPLY',q,(1.,.42,1.)),7.,2.8)
    depth = s.add(s.mul(.67,f),s.mul(.33,fine))
    alpha = s.mul(s.cover,s.smooth(depth,.36,.68,.015,1.18))
    alpha = s.mul(s.mul(s.feather(),alpha),roll)
    eye = s.node('CameraData').outputs['View Distance']
    alpha = s.mul(alpha,s.smooth(eye,.12,.64,0.,1.))
    gain = s.smooth(f,.22,.79,.51,1.)
    if pivot is not None:
        gain = s.add(gain,s.mul(.23,roll))
        # Long, fine striations bent by the same little eddy. Only the
        # high-density fringe carries them. Leave the broader shelf quiet.
        drag = s.vec(s.mul(s.r,19.6),s.mul(along,17.8),s.mul(s.t,.067))
        crystals = s.noise(s.vop('ADD',drag,s.vop('MULTIPLY',q,(2.36,1.2,.2))),2.08,2.5,.49)
        gap = s.smooth(crystals,.29,.71,.43,1.58)
        alpha = s.mul(alpha,gap)
        if tag=='Roll':
            # Fine filaments stretch along the streamline on the lit crest.
            spine = s.vec(s.mul(x,21.),s.mul(y,6.5),s.mul(s.t,.062))
            spine = s.vop('ADD',spine,s.vop('MULTIPLY',q,(8.5,3.51,1.84)))
            fibre = s.noise(spine,1.23,2.35,.53)
            alpha = s.mul(alpha,s.smooth(fibre,.302,.668,.49,1.54))
            alpha = s.op('MINIMUM',.58,alpha)
            # Pick up light on the exposed side as the shadow passes.
            gain = s.add(gain,s.mul(.382,s.smooth(roll,.27,1.13,0.,1.)))
        if field is not None:
            # The underside has pulled loose from the faster branch above.
            # Extinction changes across each strand as the gaps run aft.
            far = tag=='Weather'
            dt = s.add(s.t,-(CURL if far else SKIM))
            a = s.add(s.r,s.mul(dt,.069 if far else -.021))
            b = s.add(s.mul(s.add(along,.629 if far else .683),-7.4),s.mul(dt,-.059))
            uv = s.vec(s.add(.51,s.mul(a,.58)),s.add(.48,s.mul(b,.449)),0.)
            yarn = s.node('TexImage',uv,image=field,extension='EXTEND').outputs['Color']
            grain = s.node('SeparateXYZ',yarn).outputs['Z']
            inside = s.smooth(s.op('ABSOLUTE',b),.713,1.016,1.,0.)
            alpha = s.mul(alpha,s.add(1.,s.mul(inside,s.add(s.mul(grain,1.35),-.512))))
            if far:
                # Last hair of ice lifts through the far gasket in advance
                # of the nearer roll. One part turns back in the wind.
                bent = s.add(a,s.mul(.104,s.op('SINE',s.add(s.mul(b,6.1),.69))))
                bent = s.add(bent,s.mul(.17,s.add(grain,-.38)))
                ridge = s.add(s.gauss(bent,-.128,.106),s.mul(.42,s.gauss(bent,.129,.053)))
                wedge = s.mul(s.smooth(b,-.78,.015,.05,1.),s.smooth(b,.417,.98,1.,0.))
                hair = s.mul(s.mul(ridge,wedge),s.add(.29,s.mul(1.327,grain)))
                alpha = s.add(alpha,s.mul(s.mul(s.cover,s.feather()),hair))
                gain = s.add(gain,s.mul(.452,hair))
            alpha = s.op('MINIMUM',.49,alpha)
    # Limit the optical length of a finite fold. At a long oblique
    # sightline neighbouring fibres overlap and lose their isolated glints.
    oblique = s.smooth(along,.096,.443,1.,.009)
    alpha = s.mul(alpha,oblique)
    tint = s.smooth(gain,.652,1.16,.106,.963)
    return s.finish(alpha,s.tint(tint),gain)


def _shear(obj,phase,halfspan,dx,dz,spin):
    """Shape keys for the last loose fibres, displaced by air moving across
    the flight path. t is the lengthwise coordinate of a particular fibre.
    The envelope is zero at the mesh boundary. Offset in metres.
    """
    obj.shape_key_add(name='LIFE_Rest',from_mix=False)
    wind = obj.shape_key_add(name='LIFE_Drift',from_mix=False)
    key = obj.data.shape_keys
    key.name = obj.name+'_strain'
    wind.slider_min = -1.
    attr = obj.data.attributes['LIFE_Fold']
    for i,pt in enumerate(wind.data):
        u,t,_ = attr.data[i].vector
        angle = (t-phase)*.344+spin+u*1.86
        envelope = ramp(1.,.34,abs(u))*ramp(halfspan*1.6,halfspan*.82,abs(t-phase))
        pt.co.x += dx*envelope*(.38+.62*sin(angle))
        pt.co.z += dz*envelope*(.21+.79*cos(.59*angle-u*2.61))
    # Continuous through the cut. Only the edge deforms, and the parent
    # still carries the entire northward translation of the cloud.
    for t,value in ((-82,0.),(phase-halfspan,-1.),(phase,0.),
                    (phase+halfspan,1.),(103,0.)):
        wind.value = value
        wind.keyframe_insert('value',frame=START+t)
    action = base.flight_keys(key)
    action.name = obj.name+'_wind'
    for curve in base.action_curves(action):
        for k in curve.keyframe_points:
            k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'


def _frayed(col,field):
    """Detached, sun-facing fibres on the upper margin of the remnant.

    The first just precedes the blind crest at the cut. The other is
    drawn out above the fork, with its own shear and an earlier release.
    """
    s=Scatter('Margin')
    along = s.node('SeparateXYZ',s.ray).outputs['Y']
    # Read the loose margin at a second depth. Its fibres are driven
    # apart without rolling all the way back into the undercut.
    a=s.smooth(s.t,13.,26.,0.,1.)
    lag=s.add(s.t,s.mul(-40.,a))
    x=s.add(.496,s.mul(.415,s.r))
    y=s.add(.53,s.add(s.mul(s.add(along,.658),-1.71),s.mul(lag,-.0295)))
    image=s.node('TexImage',s.vec(x,y,0.),image=field,extension='EXTEND').outputs['Color']
    grain=s.node('SeparateXYZ',image).outputs['Z']
    outside=s.smooth(s.op('ABSOLUTE',s.add(y,-.5)),.261,.479,1.,0.)
    alpha=s.mul(s.cover,s.mul(outside,grain))
    # Shorten the angular footprint in the opposite direction. This
    # shallow oblique path sees the frayed profile of the crest instead.
    back=s.mul(s.add(s.mul(along,-1.74),s.mul(lag,.035)),.94)
    # A little crosswind displaces successive crests by different
    # amounts, most noticeably on the trailing side seen in profile.
    wave=s.add(s.mul(along,81.2),s.add(s.mul(.74,lag),s.mul(1.62,s.r)))
    twist=s.add(s.mul(along,132.7),s.add(s.mul(-.42,lag),s.mul(3.72,s.r)))
    u=s.add(s.add(x,s.mul(.39,back)),s.mul(.046,s.op('SINE',wave)))
    v=s.add(s.add(.52,s.mul(1.32,s.add(back,.59))),s.mul(.043,s.op('SINE',twist)))
    p=s.vec(u,v,0.)
    other=s.node('TexImage',p,image=field,extension='EXTEND').outputs['Color']
    curl,_,threads=s.node('SeparateXYZ',other).outputs
    # Viewed along the receding limb, shallow rays cross a longer
    # column of ice. Let the sun catch just the loose outer edge.
    edge=s.mul(s.smooth(along,-.092,.143,0.,1.),s.smooth(along,.348,.471,1.,0.))
    tuft=s.mul(edge,s.mul(curl,s.smooth(s.r,-.36,.35,.23,1.)))
    ridge=s.mul(edge,s.mul(threads,s.smooth(s.r,-.21,.73,.94,1.93)))
    alpha=s.add(alpha,s.mul(s.cover,s.add(s.mul(1.67,tuft),s.mul(1.07,ridge))))
    eye=s.node('CameraData').outputs['View Distance']
    alpha=s.mul(s.mul(s.feather(),alpha),s.smooth(eye,.12,.64,0.,1.))
    gain=s.smooth(s.add(grain,s.mul(edge,threads)),.17,.93,.74,1.27)
    gain=s.add(gain,s.add(s.mul(.51,tuft),s.mul(.138,ridge)))
    mat=s.finish(alpha,s.tint(s.smooth(gain,.79,1.225,.29,.97)),gain)
    def catch(u,t):
        x = -.911-.042*t+.071*sin(.59*t)+u*(.89+.13*cos(.53*t))
        h = .984+.084*sin(2.87*u+.401*t)+.135*u+.012*t
        w = pulse(t,-2.35,.13,3.35,11.2)*ramp(.998,.24,abs(u))
        w *= .89-.69*bell((u-.18-.13*t)/.246)
        return parcel(t,x,H.y,h),u,w*.106
    def loose(u,t):
        shift = ramp(35,47,t)
        x = -.428-.861*shift+.042*sin(.92*t)+u*(.792+.13*cos(.56*t))
        h = .839+.088*cos(2.43*u-.628*t)+.092*u
        w = pulse(t,31.5,39.7,42.6,47.9)*ramp(.995,.22,abs(u))
        w *= 1.-.81*bell((u-.25+.105*(t-41.))/.22)
        return parcel(t,x,H.y,h),u,w*.081
    first = _layer(col,'Precursor',mat,catch,54,28,-2.35,11.2,'veil')
    _shear(first,3.,7.,-.132,.086,1.28)
    last = _layer(col,'Filigree',mat,loose,69,32,31.5,47.9,'veil')
    _shear(last,CURL-2.,8.,.116,.121,2.83)


def _ice_face(s,along):
    """Scattered light from a long torn wall, with a denser lee side.

    Foreshortening differs across its arch. Tangents near the horizon
    are seen almost edge-on, where an uncorrected fringe reads as stripes.
    Sample up-Sun along the arch to put shade into the re-entrant folds.
    """
    port = s.smooth(s.r,19.,61.,0.,1.)
    longitudinal = s.add(s.mul(s.add(along,.51),s.add(-8.39,s.mul(port,-4.89))),
                         s.mul(s.add(s.t,-1.),-.146))
    transverse = s.mul(s.r,.0295)
    point = s.vec(transverse,longitudinal,BANK_SEED)
    q = s.warp(point,.94,(1.72,1.38,.67))
    v = s.warp(q,2.63,(.43,.54,.37))
    # A soft, broad back with small fluted intrusions at the exposed lip.
    foot = s.noise(q,.85,2.35,.52)
    def column(p):
        return s.noise(p,1.41,4.35,.585)
    face = column(v)
    bank = s.add(s.mul(.7,face),s.mul(.30,foot))
    lobes = s.vop('ADD',s.vop('MULTIPLY',point,(3.53,1.56,.4)),v)
    lace = s.noise(lobes,2.41,3.5,.58)
    margin = s.gauss(bank,.474,.092)
    comb = s.vop('ADD',s.vop('MULTIPLY',point,(8.6,1.58,.3)),
                         s.vop('MULTIPLY',v,(2.68,1.95,2.3)))
    # A few exposed ice filaments, sheared along the wind and illuminated
    # separately from the shaded body. Only visible in the ragged edge.
    streak = s.noise(comb,1.44,3.35,.56)
    fray = s.mul(s.smooth(streak,.34,.66,-.021,.028),margin)
    bank = s.add(bank,s.add(fray,s.mul(s.mul(.27,margin),s.add(lace,-.46))))
    # Project the key along the cloud, towards +X on the west face
    # and towards +Z on the east.
    bearing = s.mul(s.r,radians(1.))
    slope = s.add(s.mul(SUN.x,s.op('COSINE',bearing)),
                  s.mul(-SUN.z,s.op('SINE',bearing)))
    probe = s.vec(s.mul(slope,.27),.049,0.)
    occlusion = column(s.vop('ADD',v,probe))
    beam = s.smooth(s.op('SUBTRACT',face,occlusion),-.129,.138,0.,1.)
    sun = s.node('VectorMath',s.ray,tuple(-SUN),operation='DOT_PRODUCT').outputs[1]
    forward = s.smooth(sun,.15,.92,.025,.33)
    rim = s.mul(s.gauss(bank,.527,.065),s.add(.12,forward))
    gain = s.add(s.add(.28,s.mul(beam,.904)),s.add(rim,s.smooth(foot,.355,.72,0.,.43)))
    gain = s.add(gain,s.mul(s.op('MAXIMUM',0.,fray),4.9))
    tint = s.smooth(s.add(gain,forward),.63,1.74,.055,.94)
    return bank,face,gain,tint


def _bank_light(tag):
    """Real glossy rays cross the curved shell. r is angle from vertical."""
    s = Scatter(tag)
    along = s.node('SeparateXYZ',s.ray).outputs['Y']
    if tag=='Shelf':
        bank,f,gain,tint = _ice_face(s,along)
        depth = s.mul(s.cover,s.smooth(bank,.426,.589,.009,1.))
        # A notch just ahead of the roll reveals sky behind its white tips.
        gap = s.mul(s.gauss(s.r,-14.,24.),s.gauss(s.t,CURL-.27,4.75))
        depth = s.mul(depth,s.op('SUBTRACT',1.,s.mul(.74,gap)))
        phase = s.add(s.t,s.mul(14.,s.add(along,.505)))
        phase = s.add(phase,s.mul(-13.,s.add(f,-.50)))
        tail = s.add(CURL+.84,s.mul(-4.54,s.smooth(s.r,12.,58.,0.,1.)))
        tail = s.add(tail,s.mul(-.116,s.add(s.r,s.smooth(s.r,7.,56.,15.,-68.))))
        depth = s.mul(depth,s.smooth(s.op('SUBTRACT',phase,tail),-4.,3.,1.,0.))
    else:
        y = s.add(s.mul(along,-5.85),s.mul(s.t,-.113))
        v = s.vec(s.mul(s.r,.035),y,RETURN_SEED)
        p = s.warp(s.warp(v,1.12,(2.24,1.72,1.01)),2.83,(.48,.39,.29))
        f = s.noise(p,1.22,4.42,.60)
        shadow = s.noise(v,.79,3.)
        # A quieter displaced return. Its thinner lower edge goes cool first.
        w = s.add(s.mul(.48,f),s.mul(.52,shadow))
        speed = s.add(s.t,s.mul(12.,s.add(along,.5)))
        tip = s.smooth(speed,44.,52.,1.,0.)
        depth = s.mul(s.mul(tip,s.cover),s.smooth(w,.36,.59,.17,.94))
        # Bent return from the sun-facing side of the thinner, displaced
        # fold. The image moves through the laminate behind the near eddy.
        band = s.add(s.add(s.r,6.9),s.mul(s.add(s.t,-41.),1.86))
        band = s.add(band,s.add(s.mul(s.add(along,.525),24.),s.mul(13.6,s.add(f,-.48))))
        broken = s.gauss(band,-.58,2.47)
        glancing = s.mul(broken,s.smooth(f,.35,.595,.18,1.1))
        depth = s.add(depth,s.mul(.317,s.mul(glancing,s.mul(tip,s.cover))))
        gain = s.add(s.smooth(f,.285,.71,.425,1.02),s.mul(.89,glancing))
        tint = s.smooth(gain,.47,1.52,.11,.87)
    # Beyond the glancing edge the bank falls out of the reflection. Avoid
    # a long, thin flash from a sightline almost parallel to the flight path.
    depth = s.mul(depth,s.smooth(s.op('ABSOLUTE',along),.74,.91,1.,0.))
    return s.finish(depth,s.tint(tint),gain)


def _shade():
    s = Scatter('Umbra')
    # Soft variations in column density cast broad, cool lanes of
    # shadow. The solar disc itself softens the last decimetre.
    coords = s.vec(s.mul(s.r,1.34),s.mul(s.t,.097),SEED*.031)
    q = s.warp(coords,1.17,(.77,.69,.35))
    noise = s.noise(q,1.,2.6,.48)
    # Narrower gaps soften the ends of the two broad breaks.
    rift = s.noise(s.vop('MULTIPLY',q,(3.8,2.05,1.)),1.16,2.25,.59)
    noise = s.add(noise,s.mul(.403,s.add(rift,-.5)))
    cover = s.mul(s.cover,s.smooth(noise,.318,.689,.61,1.058))
    return s.finish(cover,extinction=(1.,.957,.88))


def _layer(col,name,shader,shape,along,across,t0,t1,kind):
    """shape returns the position, transverse coordinate and column opacity."""
    tag='LIFE_'+name
    xyz,field,quads = [],[],[]
    for j in range(along+1):
        t = t0+(t1-t0)*j/along
        for i in range(across+1):
            u = 2*i/across-1.
            p,r,cover = shape(u,t)
            assert all(LOW[k]<=p[k]<=HIGH[k] for k in range(3)), (name,p)
            xyz.append(tuple(p))
            field.extend((r,t,0. if j in (0,along) or i in (0,across) else cover))
            if i and j:
                a=len(xyz)-1
                quads.append((a-across-2,a-across-1,a,a-1))
    me = bpy.data.meshes.new(tag)
    me.from_pydata(xyz,[],quads)
    me.update()
    me.polygons.foreach_set("use_smooth",[True]*len(quads))
    attr = me.attributes.new('LIFE_Fold','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',field)
    me.materials.append(shader)
    obj = bpy.data.objects.new(tag,me)
    col.objects.link(obj)
    obj.parent = base.air()
    # Avoid sampling tenuous ice twice, on the way in and the way out.
    # Only the two detached, high folds contribute to specular reflections.
    obj.visible_camera = kind=='veil'
    obj.visible_glossy = kind=='bank'
    obj.visible_shadow = kind=='shadow'
    obj.visible_diffuse = obj.visible_transmission = obj.visible_volume_scatter = False
    return obj


def _crest(col,mat):
    """Broad loose veil. Carry both holes obliquely across the flow."""
    def shape(u,t):
        centre = -.62+.23*sin(.225*t-1.3)-.69*ramp(29,47,t)
        width = 1.42-.61*ramp(22,44,t)
        x = centre+width*u
        z = .71+.05*sin(.25*t+3*u)+.064*u-.23*ramp(30,47,t)
        amp = pulse(t,.52,6,30,47)*ramp(.99,.22,abs(u))
        for uc,tc,w,l in WINDOWS:
            v = u-uc-.057*(t-tc)
            amp *= ramp(.34,1.2,(v/w)**2+((t-tc)/l)**2)
        amp *= 1.-.78*bell((u-.55)/.23)*sum(bell((t-at)/w) for at,w in UPPER_BREAKS)
        return parcel(t,x,H.y,z),u,amp*VEIL
    _layer(col,'Crest',mat,shape,*CREST_GRID,-2.25,48,'veil')


def _lip(col,mat):
    """Narrower oblique strand reaching the forward seal on the third beat."""
    def shape(u,t):
        v = (t-SKIM)/9.
        x = -.65-.44*v+.066*sin(t*.43)+(.56+.082*cos(t*.5))*u
        z = .566+.065*sin(2.1*v)-.028*u+.046*cos(1.56*u+.51*t)
        amp = pulse(t,11,24,31.2,41)*ramp(.99,.16,abs(u))
        amp *= ramp(-1.34,-.90,x)
        amp *= .62+sum(depth*bell((t-at)/w) for at,w,depth in DEEP_FOLDS)
        return parcel(t,x,H.y,z),u,LIP*amp
    _layer(col,'TurningLip',mat,shape,*LIP_GRID,10,46,'veil')


def _fork(col,field):
    """Two torn ends. A windward hook and a stronger eddy turning under to lee."""
    for i,(name,window,z,w,peak,turn,seed) in enumerate(FORKS):
        def shape(u,t):
            split = ramp(33,46,t)
            unwind = ramp(CURL,CURL+8,t)
            centre = -.525+.030*sin(.36*t)
            if i==0:
                centre -= .29*split+.455*unwind
            else:
                centre += .51*split-.094*unwind
            x=centre+w*u*(.93+.095*cos(.42*t+1.13*i))
            height=z+.047*cos(.373*t+1.35*u+i)-.039*unwind
            fade=pulse(t,*window)*ramp(.99,.12,abs(u))
            # The lower, loose margin is blown out before its last
            # bright knot can reach the side window.
            fade *= ramp(-1.23,-.91,x)
            return parcel(t,x,H.y,height),u,fade*peak
        mat = _lee(field) if i==0 else _mist(name,CURL-i*2,turn,seed,field)
        _layer(col,name,mat,shape,*FORK_GRID,window[0],window[-1],'veil')


def _wisps(col,mist):
    """Three filaments. The last, finest one just grazes the upper pane."""
    mats=(mist,_mist('Snag',23,-2.74,SNAG_SEED),mist)
    for i,(name,a,b,c,d,x,z,dx,w,peak) in enumerate(STREAMERS):
        def shape(u,t):
            v=(t-b)/(c-b)
            cx=x+dx*v+.084*sin(.47*t+i)+w*(.91+.18*cos(v*3.3))*u
            h=z+w*(.067*cos(.56*t+1.3*u+i)+.041*u*u)-.021*v
            fade=pulse(t,a,b,c,d)*ramp(.98,.07,abs(u))
            return parcel(t,cx,H.y,h),u,fade*peak
        obj = _layer(col,name,mats[i],shape,*WISP_GRID,a,d,'veil')
        if name=='Thread':
            _shear(obj,CURL+1.,9.,-.072,.058,-1.07)


def _bank(col):
    """Cross-section angle a is measured from zenith towards port.

    At S4 f1 P+24D from base.high_reflection hits close to air coordinates
    (-4.5,630,-11) and (20.5,631,-28). Keep the top and side contiguous.
    """
    # The bent lip catches near-vertical rays on starboard, shallow at port.
    # The port end runs out earlier. The near pane keeps a thin tail.
    def sheet(u,t):
        a=27+102*u
        r=BANK_RADIUS+2.6*sin(.102*t+.035*a)+1.4*cos(.043*t-.128*a)
        x=r*sin(radians(a))
        z=r*cos(radians(a))
        end=54.-5.6*ramp(-15,68,a)
        w=a+10*sin(.19*t)+2.5*sin(.31*t+.21*a)
        mass=.98-.51*bell((w+30-.28*t)/9.)-.48*bell((w-66+.09*t)/7.)
        alpha=pulse(t,-1.70,1.06,end-3,end+1)*ramp(1.,.72,abs(u))
        return parcel(t,x,H.y+12,z),a,BANK*mass*alpha
    _layer(col,'BacklitShelf',_bank_light('Shelf'),sheet,*BANK_GRID,-1.70,BLUE-1,'bank')

    def fringe(u,t):
        a=-6.9-1.86*(t-41)+1.79*sin(.48*t)+u*(8.3+1.58*cos(.3*t))
        r=13.+cos(.18*t+.08*a)
        x,z=r*sin(radians(a)),r*cos(radians(a))
        alpha=pulse(t,32,40,45,54)*ramp(1.,.12,abs(u))
        return parcel(t,x,H.y+8,z),a,.495*alpha
    _layer(col,'SplitReturn',_bank_light('Return'),fringe,*RETURN_GRID,27,55,'bank')


def _solar(col):
    """Cast a soft penumbra down the physical solar ray across the paint."""
    def shape(u,t):
        p=H+SUN*10.4
        dx=u*3.85
        p.x+=dx
        # Wind-sheared leading folds, followed by an oblique parting
        # edge. Carry the last light from the hot flank over the bridge.
        centre=.56*cos(.208*t-.88)+.21*sin(.38*t)
        weight=.81+.12*ramp(13.,24.,t)+.07*ramp(29.,36.,t)
        breadth=.82+.17*sin(.183*t+.04)+.09*ramp(22.,35.,t)
        centre+=.27*bell((t-27.)/4.)-.21*bell((t-10.)/4.)
        # The stray margin enters just before the change in scale.
        # Blue shadow slides over the back of the crown into shot four.
        centre-=.427*bell((t-.21)/3.85)
        shade=weight*pulse(t,-2.,3.64,42.38,47)*ramp(breadth,.21,abs(dx-centre))
        for tc,w,lead in SHADE_CUTS:
            shade *= 1.-.87*bell((t-tc-lead*dx)/w)
        edge=t-CURL+.05+6.91*dx+.83*cos(5.6*dx+.39*t)
        shade *= ramp(2.84,-2.3,edge)
        return base.encounter(START+t,p),dx,SHADE*shade
    _layer(col,'SunwardFold',_shade(),shape,*SHADE_GRID,-2.,47,'shadow')


def build():
    col=bpy.data.collections.new(ID)
    bpy.context.scene.collection.children.link(col)
    mist=_mist('Ice')
    _crest(col,mist)
    import region_life_ice
    field=region_life_ice.bake(SEED,FORKS[0][5])
    _lip(col,_mist('Roll',SKIM,1.81,field=field))
    _fork(col,field)
    _wisps(col,mist)
    _frayed(col,field)
    _bank(col)
    _solar(col)
