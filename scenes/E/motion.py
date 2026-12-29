"""Flight 376 • E • secondary motion in the space below 001.

The cumulus is several kilometres below the jet. Thin ice, torn off at
different levels, is much closer. Carry the fibres west in the upper wind,
separate them in shear, let them go blue in the same penumbra as the heads.
All positions in the list are world metres at C2. No camera dependencies.
"""
import math
import bpy
import numpy as np
import base

# Centre E, N, height ASL, half lengths down/across the wind, angle from E,
# relative ice content. Large gaps for clear air and the view of the ground.
_FALLS = (
    (-98100, 25600, 10100,  3970, 1790,   8, .57),
    (-101300, 26800, 9430,  2640,  950,  18, .48),
    (-60900, 12800, 10500,  3670, 1240,  14, .71),
    (-65900, 13200,  9800,  3560, 1660,  -7, 1.0),
    (-26900, 18000, 11100,  2780, 2060,   1, .84),
    (-33500, 19400, 10100,  2750, 1410,  -7, .89),
    ( 11100,  8500, 10000,  5470, 2150,   4, .94),
    ( 11800, 11800,  9570,  3070, 1160, -12, .60),
    ( 22600, 29300,  9600,  6520, 2980, -12, .57),
    (-15600, 22000, 10500,  5040, 2320,  -1, .80),
    (-11200, 18700, 10340,  2640,  995,   4, .43),
    (  4250, 16380,  9340,  4520, 1910,  -6, .83),
)
_SEEDS = (24, 1, 2, 3, 17, 13, 6, 7, 14, 25, 10, 18)


def _ease(t):
    t = np.clip(t, 0., 1.)
    return t*t*(3.-2.*t)


def _fibres(seed, w=1000, h=420):
    """Optical column of a patch of cirrus. Deform a group of hooks
    into smaller and smaller eddies. Integrate the filaments into one
    coverage map. The fine variation is fixed to the deforming air."""
    rng = np.random.default_rng(376709 + 191*seed)
    x = np.linspace(-1, 1, w, dtype=np.float32)[None, :]
    y = np.linspace(-1, 1, h, dtype=np.float32)[:, None]

    def noise(dx, dy):
        u, v = (x+1)/dx, (y+1)/dy
        i, j = u.astype('i'), v.astype('i')
        p, q = _ease(u-i.astype('f')), _ease(v-j.astype('f'))
        a = rng.standard_normal((j.max()+2, i.max()+2), dtype=np.float32)
        along = a[:,i[0]]*(1-p)+a[:,i[0]+1]*p
        return along[j[:,0]]*(1-q)+along[j[:,0]+1]*q

    # Tails straighten away from their source. Upwind the turbulent
    # cap breaks up into tiny cottony ridges and holes between the curls.
    heads = .49 + .51*_ease((x+.15)*1.7)
    wash = noise(.50, .45)
    gust = noise(.23, .21)
    churn = noise(.087, .095)
    roll = noise(.035, .05)
    comb = noise(.105, .024)
    lace = noise(.038, .012)
    fine = noise(.012, .009)
    u = x+.087*wash+.04*gust+.029*churn+.013*roll+.006*lace
    v = y + .105*noise(.82, .66) + .048*noise(.31, .22)
    v += heads*(.032*churn + .019*roll+.013*comb+.005*lace+.003*fine)
    v += (x*x-.2)*rng.uniform(-.41,.43)
    rho = np.zeros((h,w), 'f')
    # Long fallstreaks split off the lower, slower side of the layer.
    sign = rng.choice([-1.,1.])
    for k in range(14):
        offset = rng.normal(0,.24)
        width = rng.uniform(.046,.192)
        length = rng.uniform(.25,.89)
        ex = rng.uniform(-.37,.53)
        curve = (u-ex)/length
        s = v-offset-.34*(u-ex)*offset
        s = s + sign*rng.uniform(.014,.13)*np.exp(-((curve-.46)/.39)**2)
        w1 = width*(1.+.39*np.tanh(2*curve))
        rho += rng.uniform(.25,.96)*np.exp(-1.73*curve**2 - (s/w1)**2)
    hole = _ease(.64+.38*noise(.34,.43)+.25*gust+.14*churn+.075*roll)
    rho *= .094+hole
    rho *= np.maximum(.06, .89+.23*comb+.15*lace+.085*fine+.16*roll)
    # Break the parallel strands on the lee side of each updraft. Rotate
    # the sampling field, then shear it at progressively shorter scales.
    rot = .72*noise(.42,.41)+.45*noise(.125,.31)+.19*roll
    du = (.070*noise(.22,.37) + .031*noise(.099,.14)+.016*roll+.006*fine)
    dv = (.044*noise(.23,.22)+.021*noise(.092,.081)+.008*roll+.004*lace)
    dx = np.cos(rot)*du - np.sin(rot)*dv
    dy = np.sin(rot)*du + np.cos(rot)*dv
    def draw(field, x, y):
        # Lagrangian coordinates, with one interpolating step.
        px=np.clip((w-1)*.5*(x+1),0,w-1.001)
        py=np.clip((h-1)*.5*(y+1),0,h-1.001)
        i,j=px.astype('i'),py.astype('i')
        fx,fy=px-i.astype('f'),py-j.astype('f')
        low=field[j,i]*(1-fx)+field[j,i+1]*fx
        high=field[j+1,i]*(1-fx)+field[j+1,i+1]*fx
        return low*(1-fy)+high*fy
    stretch=.37+.62*_ease(x+.39*wash+.76)
    px=x+stretch*dx
    py=y+stretch*dy
    advect=draw(rho,px,py)
    # Very thin broken flukes across the main flow, with a veil of
    # softer scatter that survives between them.
    threads=draw(noise(.061,.009),px+.15*gust,py+.16*churn*.16)
    gaps=noise(.16,.19)+.29*noise(.044,.045)
    rho = (.19*rho + .81*advect)*(.56+.54*_ease(.56+gaps))
    rho *= np.maximum(.12,1.+.224*threads+.18*fine+.12*noise(.011,.02))
    rho *= _ease((.98-x*x-y*y)*1.9)
    return np.minimum(1.,rho / max(.1,np.percentile(rho,99.92))).astype('f')


def _atlas():
    # Map the given colourless optical depths into the red channel.
    # Packed once in the file, independent of the current shot and frame.
    w,h = 1000,420
    sheet = np.zeros((h*len(_FALLS),w,4),'f')
    for i,row in enumerate(_FALLS):
        sheet[i*h:(i+1)*h,:,0] = _fibres(_SEEDS[i],w,h)*row[-1]
    sheet[:,:,3] = 1.
    name = 'MOTION_CirrusColumns'
    im = bpy.data.images.new(name,width=w,height=len(sheet),alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(sheet.ravel())
    im.update()
    im.pack()
    return im


class _Shader:
    def __init__(self,name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.cycles.emission_sampling = 'NONE'
        self.t = self.mat.node_tree
        self.t.nodes.clear()
        self.rows = {}

    def node(self, kind, x, *args, op=None, label=''):
        n = self.t.nodes.new('ShaderNode'+kind)
        if op:
            n.operation=op
        n.label=label
        n.location = (220*x, self.rows.get(x,0))
        self.rows[x]=n.location.y-310
        for s,a in zip(n.inputs,args):
            if a is None:
                continue
            if isinstance(a,bpy.types.NodeSocket):
                self.t.links.new(a,s)
            else:
                s.default_value=a
        return n

    def m(self,x,op,a,b,c=None):
        return self.node('Math',x,a,b,c,op=op).outputs[0]

    def span(self,x,value,lo,hi,a,b,label=''):
        n = self.node('MapRange',x,value,lo,hi,a,b,label=label)
        n.interpolation_type='SMOOTHSTEP'
        return n.outputs[0]

    def tint(self,x,fac,a,b):
        return self.node('MixRGB',x,fac,(*a,1.),(*b,1.)).outputs[0]


def _ice_material():
    g = _Shader('MOTION_EMIT_Ice')
    f = base.field(g.t)
    f.location = (-440,-500)
    fc = f.outputs
    uv = g.node('TexCoord',-2).outputs['UV']
    tex = g.node('TexImage',-1,uv,label='Ice crystals in the column')
    tex.image = _atlas()
    tex.extension='CLIP'
    density = g.node('SeparateXYZ',0,tex.outputs[0]).outputs[0]
    # More extinction along the slant path. The high solar beam casts
    # much less of a shadow than the apparent thickness from the window.
    view = g.node('NewGeometry',-2).outputs['Incoming']
    vz = g.node('SeparateXYZ',-1,view).outputs[2]
    slope = g.m(0,'ABSOLUTE',vz,None)
    path = g.span(1,slope,.12,.91,.41,.085,'Slant column')
    reach = g.span(1,fc['Range'],18000,68000,1.,0.,'Into haze')
    alpha = g.m(3,'MULTIPLY',density,g.m(2,'MULTIPLY',path,reach))
    # Deposit inscattered light and continue the same ray. No extra
    # volume steps, no illumination of the aircraft by a mesh emitter.
    transmit = g.node('BsdfTransparent',6,g.m(5,'SUBTRACT',1.,alpha))
    sky = g.span(0,fc['Distance'],-11000,12700,0.,1.)
    colour = g.tint(1,sky,(.048,.081,.158),(.76,.811,.89))
    pen = g.span(1,fc['Distance'],-4200,12300,.29,1.,'Local penumbra')
    light = g.span(1,fc['Partial'],0.,.9,.122,.94,'Diffuse sky')
    # The diffuse light from overhead falls with the upper sky, while
    # the blue return from the low eastern rim survives through C2.
    skylight = g.span(1,fc['Seconds'],-6.8,.1,.060,0.,'Last overhead scatter')
    ambient = g.m(2,'ADD',light,skylight)
    scale = g.m(3,'MULTIPLY',ambient,pen)
    tint = g.node('VectorMath',4,colour,None,None,scale,op='SCALE').outputs[0]
    scatter = g.node('VectorMath',5,tint,(.026,.038,.062),op='ADD').outputs[0]
    source = g.node('Emission',6,scatter,alpha)
    both = g.node('AddShader',7,transmit.outputs[0],source.outputs[0])
    g.node('OutputMaterial',8,both.outputs[0])
    return g.mat


def _collection():
    group=bpy.data.collections.get('MOTION')
    if group is None:
        group=bpy.data.collections.new('MOTION')
        bpy.context.scene.collection.children.link(group)
    return group


def _mesh(name,verts,faces,mat,parent):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts.tolist(),[],faces,shade_flat=False)
    mesh.materials.append(mat)
    mesh.update()
    ob=bpy.data.objects.new(name,mesh)
    ob.parent=parent
    ob.visible_diffuse=False
    ob.visible_volume_scatter=False
    _collection().objects.link(ob)
    return ob


def _ice():
    earth=bpy.data.objects.get('E_Earth')
    if earth is None or not bpy.data.node_groups.get('E_Field'):
        return 0
    if not any(bpy.data.collections.get(s) for s in ('BANKS','TOWERS','DISTANT')):
        return 0
    mat=_ice_material()
    nx,ny=48,22
    u,v=np.meshgrid(np.linspace(-1,1,nx+1),np.linspace(-1,1,ny+1))
    u,v=u.ravel(),v.ravel()
    faces=[(k,k+1,k+nx+2,k+nx+1) for j in range(ny)
           for k in range(j*(nx+1),j*(nx+1)+nx)]
    count=0
    for i,(x,y,alt,a,b,angle,_) in enumerate(_FALLS):
        phase=1.773*i+.466
        theta=math.radians(angle)
        along=u*a
        across=v*b
        dx=along*math.cos(theta)-across*math.sin(theta)
        dy=along*math.sin(theta)+across*math.cos(theta)
        lift = np.sin(phase+u*4.+v*.85)
        curl = np.cos(v*4.6-3.21*u+phase)*np.sin(phase*.57+u*7.3)
        height=157*u+79*lift+35*curl-(2*x*dx+2*y*dy+dx**2+dy**2)/(2*(base.R+alt))
        co=np.column_stack((dx,dy,height))
        ob=_mesh('MOTION_Fallstreak.%02d'%i,co,faces,mat,earth)
        uv=ob.data.uv_layers.new(name='MOTION_Ice')
        look=np.column_stack(((u+1.)*.5,(i+(v+1.)*.5)/len(_FALLS)))
        uv.data.foreach_set('uv',look[np.ravel(faces)].astype('f').ravel())
        # A few m/s below the measured headwind at flight level.
        vx = -18.6-(alt-9600.)*.002+1.1*math.cos(phase)
        vy = -2.2+1.7*math.sin(phase)
        def drift(t,x=x,y=y,h=alt,vx=vx,vy=vy):
            return base.geo(x+t*vx,y+t*vy,h)
        ob.location=drift(0.)
        base.animate(ob,'location',drift,16)
        ob.shape_key_add(name='Basis',from_mix=False)
        key=ob.shape_key_add(name='Differential wind',from_mix=False)
        key.slider_min=-1.
        sweep=np.column_stack((-308*v+61*curl,62*lift,17*curl))
        key.data.foreach_set('co',(co+sweep).astype('f').ravel())
        base.animate(key,'value',lambda t:t/160.,16)
        key=ob.shape_key_add(name='Rolling edge',from_mix=False)
        key.slider_min=-1.
        turn=np.column_stack((32*lift,19*curl,14*lift-8*curl))
        key.data.foreach_set('co',(co+turn).astype('f').ravel())
        base.animate(key,'value',lambda t,p=phase:math.sin(p+t/(15.7+.41*p)),12)
        count+=1
    return count


def _wake_material():
    """The hot, dilute mixing layer of a dry jet. Average out the core
    (it would travel many metres during one exposure). Keep only the
    low-frequency eddies at the edges and their small optical deflection.
    One thin refracting interface per jet. No glow or light source."""
    g = _Shader('MOTION_HotAir')
    geo = g.node('NewGeometry',-2)
    position = g.node('TexCoord',-2).outputs['Object']
    distance = g.node('SeparateXYZ',-1,position).outputs[0]
    normal,eye=geo.outputs['Normal'],geo.outputs['Incoming']
    chord = g.node('VectorMath',-1,normal,eye,op='DOT_PRODUCT').outputs[1]
    edge = g.span(0,chord,.19,.94,0.,1.,'Through the mixing layer')
    end = g.span(0,distance,.0,13.,1.,0.,'Entrained air')
    start = g.span(0,distance,0.,.72,0.,1.)
    path = g.m(1,'MULTIPLY',start,end)
    front = g.m(0,'SUBTRACT',1.,geo.outputs['Backfacing'])
    depth = g.m(2,'MULTIPLY',path,g.m(1,'MULTIPLY',front,edge))
    # Seed different distortion fields on the four ducts. A low-frequency
    # axial displacement breaks up the column without aliasing the flow.
    seed = g.node('ObjectInfo',-2).outputs['Color']
    coord = g.node('VectorMath',-1,position,(.365,2.25,2.25),op='MULTIPLY').outputs[0]
    field = g.node('VectorMath',0,coord,seed,op='ADD').outputs[0]
    shift = g.node('VectorMath',1,field,(0.,0.,0.),op='ADD')
    base.animate(shift.inputs[1],'default_value',
                 lambda t:(-2.5*t,.17*math.sin(3.7*t),0.),step=2)
    noise = g.node('TexNoise',2,shift.outputs[0],None,1.,2.1,.53)
    noise.noise_dimensions='4D'
    base.animate(noise.inputs['W'],'default_value',lambda t:3.4*t,step=4)
    plume = g.span(3,noise.outputs[0],.30,.73,.035,.18)
    amount = g.m(4,'MULTIPLY',depth,plume)
    pass_through = g.m(5,'SUBTRACT',1.,amount)
    # Soft falloff at the edge of the jet prevents a sharp glass profile.
    warp = g.node('Bump',4,.74,.34,None,noise.outputs[0]).outputs[0]
    index = g.m(5,'MULTIPLY_ADD',amount,.021,1.)
    refract = g.node('BsdfRefraction',6,pass_through,0.,index,warp)
    clear = g.node('BsdfTransparent',6)
    blend = g.span(4,depth,.0,.85,.0,.76)
    layer = g.node('MixShader',7,blend,clear.outputs[0],refract.outputs[0])
    g.node('OutputMaterial',8,layer.outputs[0])
    return g.mat


def _wakes():
    pods=[o for o in bpy.context.scene.objects if o.type=='MESH' and
          o.name.startswith('E_001.') and o.name.endswith('.OlympusPair')]
    if not pods:
        return 0
    mat=_wake_material()
    count=0
    n=32
    for pod in pods:
        side=1 if '.Starboard.' in pod.name else -1
        for j,y in enumerate((4.90,6.30)):
            rows=[]
            for d in np.linspace(0.,15.,39):
                radius=.534+.072*d
                for phi in np.arange(n)*math.tau/n:
                    rows.append((d,radius*math.cos(phi),
                                 radius*math.sin(phi)+d*.017))
            faces=[(i*n+k,i*n+(k+1)%n,(i+1)*n+(k+1)%n,(i+1)*n+k)
                   for i in range(38) for k in range(n)]
            name='MOTION_Wake.%s%d'%('P' if side<0 else 'S',j+1)
            ob=_mesh(name,np.asarray(rows),faces,mat,base.jet())
            ob.location=(47.625,side*y,-1.494-.032*(y-4.9))
            ob.visible_shadow=ob.visible_glossy=False
            ob.color=(count*.244,.85*j,.44*(side+1),1.)
            count+=1
    return count


def apply():
    """Make the set that is in the scene move."""
    for name,method in (('wind shear in the high ice',_ice),
                        ('dry jet mixing layers',_wakes)):
        try:
            print('MOTION %s: %d objects' % (name,method()))
        except Exception as exc:
            print('MOTION %s: skipped (%s)' % (name,exc))
