"""A · LAGOON. Streaks on the tidal pool under the range camera.

The one shared water mesh reflects the stack, vegetation, vapour and sky.
Only its material slot changes. The ponds retain the original Atlantic.

For S1 adjust wave scales at WAVES and CAPILLARIES. Adjust rough and calm
areas in the shore(r,d) tables below. Both wind fields are anchored at A55.
For S2 see coast() for the water colour and horizon() for the final fade.
All fields are generated here and packed in the file. The only animation
input is the original shared.set_cape Drift channel.
"""
import math
import bpy
import numpy as np

import base
import shared as s

SEED = 39071969
DRIFT_SPEED = .52        # shared.set_cape, along base.WIND
GUST_SPEED = 1.52
SLICK_SPEED = .24
VISIBILITY = 15900.
IOR = 1.333
POOL_WIDTH = 320.
FIELD_GRID = (960, 1280)
WAVE_GRID = 512
SHOAL_X, SHOAL_Y, SHOAL_STEP, SHOAL_SIZE = -220., -1870., 3., 896
# Dominant wavelength in m, number in patch, offset from wind (deg),
# angular spread in radians, RMS surface slope. Crossing waves and
# shorter wind ripples ride over the longer, low gravity wave.
WAVES = (
    ('Fetch',      1.38, 42,   2., .42, .022),
    ('Wrinkles',    .49, 42,  -7., .36, .030),
    ('Catspaws',    .149,48, 33., .44, .019),
    ('Cross sea',    .735,41, -39., .26, .055),
    ('Short chop',   .27, 53, -33., .32, .043),
)
# These two very short gravity-capillary bands are sampled on top of
# the longer sets. Anything shorter goes into the roughness lobe.
CAPILLARIES = (
    ('Glassy facets',.053,37, -4.,.43,.0057),
    ('Short crests', .029,32, 17.,.56,.0046),
)
# Local frames of the spits follow shore(r,d). Angles from along the bank
# (+d) towards the range camera (+r). Last three values are half-length,
# half-width in metres and strength. S1 sees r=982..560.
GRAZING = ((576,-84,  3,63,16,.67), (618,-23, -6,39,25,.46))
DEPTH = ((633,-74,  9,100,58,.78), (861,-62, 72,94,31,-.57))
SLICKS = ((667,-96, -9,60,11,.54), (780,-88,-33,51,9,.32),
          (873,-89, 28,14,3.35,.52), (901,-56,-44,14,2.7,.61))
POCKETS = ((816,-62,21,10,7,.78), (890,-69,-29,6,3.7,.76))
CHOP = ((614,-116,-23,33,18,.95), (708,-31,32,29,13,.79),
        (823,-54, 49,26,11,.83), (878,-85,-12,13,6,.69),
        (900,-68, 18,11,5,.96))
STREAKS = ((704,-66,-41,74,8,.65), (839,-60,-47,58,4.5,.74),
           (893,-82,-38,21,2.8,.48))
SCUFFS = ((689,-40,-7,31,4.1,.48), (804,-63,13,13,2.6,.62),
          (848,-70,33,12,1.8,.58), (867,-60,-22,9,1.65,.57),
          (888,-83,-29,9,1.45,.5), (907,-69,22,14,1.1,.59))
# Broad fronts on the long fetch.
FRONTS = ((610,-34,44,52,11,.60), (729,-26,39,36,7,.55),
          (774,-99,32,20,5,.28), (840,-51,53,12,4.7,.58),
          (871,-68.6,42,13,2.1,.90), (881,-59,41,12,3,.55),
          (898,-76,49,15,4.3,.66))
EDDIES = ((569,-117,16.), (576,-24,18.), (583,-66,13.))


# At the lower station the last 50 m of fetch occupy almost a quarter of
# the picture. Positions below are in the same (r,d) space as the far bank.
# Resolve this reach more finely in the shader, still on BASE_C.Water.
INNER_SLICKS = ((938,-79,-29,11,2.15,.39), (957,-73,6,9,1.32,.42),
                (964,-86,21,7,1.2,.27), (979.4,-79.1,-31,3.8,.46,.48))
INNER_POCKETS = ((961.3,-76.45,22,3.2,1.27,.62), (975.9,-77.6,-14,1.6,.68,.66))
INNER_CHOP = ((935,-69,22,9,4.4,.59), (951,-83,-17,5,2.1,.77),
              (964,-78,13,3.6,2.3,.80), (971,-74,-37,3.2,1.5,.56),
              (980.8,-78.5,39,2.4,1.3,.83))
INNER_STREAKS = ((944,-77,-43,12,1.76,.44), (967,-74,-51,9,.91,.40),
                 (979.7,-79.6,-37,4.6,.42,.43))
INNER_SCUFFS = ((942,-75,19,7.2,1.35,.44), (953,-76,-16,5.1,.81,.46),
                (962,-77,-22,3.3,.55,.54), (968.3,-76.9,12,2.7,.43,.49),
                (976,-77,-41,2.2,.32,.38), (981.3,-78.8,21,2.,.29,.53))
# The fifth front moves north to r~973.2, d~-77.5 at the A76 pulse.
INNER_FRONTS = ((930,-78,31,12,2.3,.36), (946,-67,53,9,1.74,.58),
                (960,-81,28,6,1.05,.38), (965.5,-76.4,47,5.2,.88,.47),
                (974.1,-78.5,43,3.55,.85,.79), (978.3,-76.6,38,3,.68,.49),
                (983.1,-80.0,52,3.6,.70,.56))
INNER_DEPTH = ((946,-74,12,17,10,.21), (976,-80,-44,9,4,-.17))

def packed(name, pixels):
    """Data maps in metres or normalized slope units, never scene colour."""
    ny,nx = pixels.shape[:2]
    im = bpy.data.images.new('LAGOON_'+name,width=nx,height=ny,alpha=True)
    im.colorspace_settings.name = 'Non-Color'
    im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(np.ascontiguousarray(pixels,dtype=np.float32).ravel())
    im.update()
    im.pack()
    return im


def spectrum(index):
    """Periodic, directional gravity-capillary spectrum. Take both spatial
    derivatives of the *same* height field in Fourier space. Keeping the
    derivative analytic preserves small facets at grazing incidence."""
    name,length,cycles,angle,spread,rms = (WAVES+CAPILLARIES)[index]
    n = WAVE_GRID if index<len(WAVES) else WAVE_GRID//2
    rng = np.random.default_rng(SEED + index)
    kx = np.fft.rfftfreq(n,cycles/n)[None,:]
    ky = np.fft.fftfreq(n,cycles/n)[:,None]
    k = np.maximum(np.hypot(kx,ky),1e-6)
    a = math.atan2(base.WIND[1],base.WIND[0])+math.radians(angle)
    dx,dy = math.cos(a), math.sin(a)
    theta = np.arccos(np.clip(abs((kx*dx+ky*dy)/k),0,1))
    packet = np.exp(-.25*((np.log(k)/.32)**2 + (theta/spread)**2))
    spec = np.fft.rfft2(rng.standard_normal((n,n)))*packet/k**2
    # Keep the in-phase and quadrature components. A crest travels at
    # the phase speed within a slower packet moving at the group speed.
    # First-order expansion of gravity-capillary dispersion in each band.
    k0 = math.tau/length
    omega = math.sqrt(9.81*k0+.000073*k0**3)
    group = .5*(9.81+3*.000073*k0*k0)/omega
    frequency = omega-k0*group
    def components(tag, coeff):
        inv = np.fft.irfft2
        slopes = np.stack([inv(-1j*kx*coeff),inv(-1j*ky*coeff)],axis=2)
        slope_std = np.sqrt(np.mean(np.sum(slopes**2,axis=2)))
        height = inv(coeff)
        rgba = np.ones((n,n,4),np.float32)
        rgba[:,:,:2] = .5+slopes/(8*slope_std)
        rgba[:,:,2] = .5+height/(8*height.std())
        return packed(name+tag,rgba), rms*height.std()/(slope_std*k0)
    carrier,h = components(' • in phase',spec)
    quad,_ = components(' • quadrature',-1j*np.sign(kx*dx+ky*dy)*spec)
    return (carrier,quad),length*cycles,(group*dx,group*dy,0.),frequency,rms,h


def shoreline(d):
    """Intersect the given island grid with SEA, in bank coordinates.
    Only sample the rim of the pool. No geometry or shore roots move."""
    mesh = base.root('BASE_C.Merritt').data
    vert = np.empty(3*len(mesh.vertices),'f')
    edge = np.empty(2*len(mesh.edges),np.int32)
    mesh.vertices.foreach_get('co',vert)
    mesh.edges.foreach_get('vertices',edge)
    u,v = (vert.reshape((-1,3))[index] for index in (edge[::2],edge[1::2]))
    wet = (u[:,2]<base.SEA)!=(v[:,2]<base.SEA)
    u,v = u[wet],v[wet]
    hits = u+(v-u)*((base.SEA-u[:,2:])/(v[:,2:]-u[:,2:]))
    x,y,_ = hits.T
    a,b = base.shore(1.,0.)
    r = (a*x+b*y)/(a*a+b*b)
    side = (a*y-b*x)/(a*a+b*b)
    rim = (abs(r-base.POOL_R[0])<34.) & (abs(side)<220.)
    indices = np.nonzero(rim)[0][np.argsort(side[rim])]
    return np.interp(d,side[indices],r[indices]).astype('f')


def fetch_map(inner=False):
    """RG = moving wind pressure and slower slicks. B = cross chop.
    A = shallows. The inner tile adds only departures from the long
    fetch. Its four channels all tend to neutral at the boundary."""
    if inner:
        nx,ny = 768,1408
        r0,d0,dr,dd = 912.,-102.,86.,48.
    else:
        nx,ny = FIELD_GRID
        d0 = -POOL_WIDTH*.5 - 40.
        r0 = base.POOL_R[0]-34.
        dr = base.POOL_R[1]+37.-r0
        dd = POOL_WIDTH
    d = d0+(np.arange(nx,dtype='f')+.5)*(dd/nx)
    r = r0+(np.arange(ny,dtype='f')[:,None]+.5)*(dr/ny)
    rng = np.random.default_rng(SEED-1-inner)
    def rough(scale):
        x = (d-d0)/scale
        y = (r-r0)/scale
        i,j = x.astype(np.int32),y.astype(np.int32)
        a,b = x-i,y-j
        a,b = a*a*(3-2*a),b*b*(3-2*b)
        v = rng.uniform(-1,1,(int(y.max())+2,int(x.max())+2))
        return ((v[j,i]*(1-a)+v[j,i+1]*a)*(1-b)
               +(v[j+1,i]*(1-a)+v[j+1,i+1]*a)*b).astype('f')

    # A wandering leading edge. The small depressions and ripples peel
    # away from a pressure front at their own group speeds.
    scale = .173 if inner else 1.
    def disturb(w):
        return rough(w*scale)
    u = d+scale*(2.55*disturb(18.)+.92*disturb(4.)+.31*disturb(1.25))
    v = r+scale*(3.34*disturb(24.)+.63*disturb(3.)+.23*disturb(1.))
    texture = .69*disturb(7.3)+.36*disturb(2.7)+.24*disturb(.87)
    veil = np.clip(1.06+texture*1.04,.14,1.1)
    def patch(data):
        cr,cd,angle,length,width,amount = data
        a = math.radians(angle)
        sn,cs = math.sin(a),math.cos(a)
        along = ((u-cd)*cs+(v-cr)*sn)/length
        across = (-(u-cd)*sn+(v-cr)*cs)/width
        return amount*np.exp(-1.5*(along**2+across**2))

    if inner:
        slicks,pockets,fronts,scuffs,streaks,chop,shoal = (
            INNER_SLICKS,INNER_POCKETS,INNER_FRONTS,INNER_SCUFFS,
            INNER_STREAKS,INNER_CHOP,INNER_DEPTH)
    else:
        slicks,pockets,fronts,scuffs,streaks,chop,shoal = (
            SLICKS,POCKETS,FRONTS,SCUFFS,STREAKS,CHOP,DEPTH)
    pressure = .94+.16*disturb(30.)+.27*texture
    pressure += sum(map(patch,fronts))*veil
    pressure += sum(map(patch,scuffs))*np.clip(.90+texture*1.38,.15,1.10)
    for i,data in enumerate(streaks):
        pressure += patch(data)*np.clip(.69+disturb(12-i*1.9)+texture,0,1.)
    cross = sum(map(patch,chop))*veil
    shelter = (sum(map(patch,slicks)) + sum(map(patch,pockets)))*veil
    if inner:
        # Successive short, steep ripples fan out downstream of a gust.
        cross += .28*disturb(3.1)+.14*disturb(1.41)+.13
        depth = np.clip(.46+sum(map(patch,shoal))+.046*rough(5.),.2,.60)
    else:
        lee = sum(map(patch,GRAZING))
        # Where the current curls past a hummock a thin film stretches
        # downstream, smoothing the reflected scrub. Irregular boundaries
        # soften and break as each eddy opens into the broad fetch.
        wake = np.zeros_like(texture)
        for (rr,dd0,span),bend in zip(EDDIES,(.196,-.079,.129)):
            x,y = u-dd0,v-rr
            dist = np.hypot(x,y)/span
            curl = np.cos(np.arctan2(x,y)*2+dist*11)
            lee += .34*np.exp(-dist**2)*curl
            a = (x-bend*y)/(span*.88)
            b = y/(span*13.)
            spreading = np.exp(-.79*a*a-1.34*b**4)
            wake += spreading*(.94+.27*texture+.21*curl*np.exp(-dist*.3))
        wake = np.clip(wake,0,1)
        shelter += lee+.73*wake
        shelter_edge = np.clip(((-71.-.053*(r-789.))-u)/13.,0,1)
        shelter_edge *= np.clip((v-617.)/64.,0.,1.)*np.clip((889.-v+8.*texture)/54.,0.,1.)
        pressure += ((.789+.062*texture)-pressure)*.87*shelter_edge
        shelter *= 1-.99*shelter_edge
        # High end of A is reserved for the very shallow shelf.
        depth = np.clip(.39+sum(map(patch,shoal))*.28+.055*rough(36.),.1,.62)
        # Even a large patch of still water compresses to a few pixels
        # at this distance. A feathered backwater lets the nearest shrubs
        # and shelf reflect in the sheltered hollows between the eddies.
        width = np.maximum(45.,112.+45.*rough(23.)+23.*rough(5.)+65.*lee)
        margin = np.clip(1.-np.maximum(r-shoreline(d)-9.,0.)/width,0.,1.)
        depth += (1.-depth)*np.maximum(margin**.72,.98*wake)
        fetch = np.clip((r-847.)/14.,0.,1.)
        pressure += fetch*(rough(1.31)*.125+rough(2.75)*.118)
        cross += fetch*(rough(2.3)*.32+.065)
    edge = np.minimum(np.minimum((d-d0)/dd,1-(d-d0)/dd),
                      np.minimum((r-r0)/dr,1-(r-r0)/dr))
    f = np.clip(edge*(6.1 if inner else 15.),0,1)
    f = f*f*(3.-2.*f)
    shelter = np.clip(shelter,0.,.94)
    rgba = np.stack([.5+f*(pressure*.5-.5),shelter*f,cross*f,.5+f*(depth-.5)],axis=2)
    name = 'Light airs at the staging' if inner else 'Fetch and shoals'
    return packed(name,np.clip(rgba,0,1)), (r0,d0,dr,dd)


class Surface:
    """Small helpers for making and laying out the material."""
    def __init__(self,mat):
        tree = self.tree = mat.node_tree
        self.bsdf = tree.nodes['Principled BSDF']
        self.output = tree.nodes['Material Output']
        self.drift = tree.nodes['Drift']
        coord = tree.nodes['Texture Coordinate']
        self.position = coord.outputs['Object']
        for n in list(tree.nodes):
            if n not in (self.bsdf,self.output,self.drift,coord):
                tree.nodes.remove(n)
        # Anchor the fields on A55. Input 1 and the action remain keyed
        # to range time by shared.set_cape for both shots.
        for link in list(self.drift.inputs[0].links):
            tree.links.remove(link)
        t = base.time_at((1+base.FRAMES['S1'])/2,'S1')
        self.drift.inputs[0].default_value = tuple(w*t*DRIFT_SPEED/math.hypot(*base.WIND) for w in base.WIND)
        self.drift.label = 'Range time • shared.set_cape'
        self.geometry = self.node('NewGeometry')
        self.distance = self.node('CameraData').outputs['View Distance']

    def set(self,node,key,value):
        if isinstance(value,bpy.types.NodeSocket):
            self.tree.links.new(value,node.inputs[key])
        else:
            node.inputs[key].default_value = value

    def node(self,kind,name=''):
        n = self.tree.nodes.new('ShaderNode'+kind)
        n.label = name
        return n

    def v(self,op,x,y=None,label=''):
        n = self.node('VectorMath',label)
        n.operation = op
        self.set(n,0,x)
        if y is not None:
            self.set(n,3 if op=='SCALE' else 1,y)
        return n.outputs[1 if op=='DOT_PRODUCT' else 0]

    def m(self,op,x,y=None,label=''):
        n = self.node('Math',label)
        n.operation = op
        self.set(n,0,x)
        if y is not None:
            self.set(n,1,y)
        return n.outputs[0]

    def ramp(self,x,a,b,c=0.,d=1.,label=''):
        n = self.node('MapRange',label)
        n.interpolation_type = 'SMOOTHERSTEP'
        for i,val in enumerate((x,a,b,c,d)):
            self.set(n,i,val)
        return n.outputs[0]

    def mix(self,fac,low,high,label=''):
        n = self.node('MixRGB',label)
        for i,val in enumerate((fac,low,high)):
            self.set(n,i,val)
        return n.outputs[0]

    def read(self,im,uv,local=False):
        t = self.node('TexImage',im.name[7:])
        t.image = im
        t.extension = 'EXTEND' if local else 'REPEAT'
        self.set(t,'Vector',uv)
        return t

    def advect(self,speed):
        return self.v('ADD',self.position,
                      self.v('SCALE',self.drift.outputs[0],speed/DRIFT_SPEED),
                      'North %.2f m/s'%speed)

    def layout(self):
        depths = {}
        def place(n,d):
            if d > depths.get(n,-1):
                depths[n] = d
                for inp in n.inputs:
                    for link in inp.links:
                        place(link.from_node,d+1)
        place(self.output,0)
        rows = {}
        height = {'BSDF_PRINCIPLED':820, 'TEX_IMAGE':360, 'TEX_NOISE':470,
                  'MAPPING':460, 'NEW_GEOMETRY':390, 'TEX_COORD':405}
        for n in self.tree.nodes:
            d = depths.get(n,0)
            row = rows.get(d,0)
            n.location = (1100-330*d,-row)
            rows[d] = row + height.get(n.type,340)


def bank_uv(g,pos,extent):
    r0,d0,dr,dd = extent
    rr,rd = base.shore(1.,0.)
    drx,ddy = base.shore(0.,1.)
    norm = rr*rr+rd*rd
    n = g.node('CombineXYZ','Along bank • across pool')
    g.set(n,0,g.v('DOT_PRODUCT',pos,(drx/(norm*dd),ddy/(norm*dd),0.)))
    g.set(n,1,g.v('DOT_PRODUCT',pos,(rr/(norm*dr),rd/(norm*dr),0.)))
    return g.v('ADD',n.outputs[0],(-d0/dd,-r0/dr,0.))


def wind(g,lee_edge):
    far,wide = fetch_map()
    near,small = fetch_map(inner=True)
    def sample(pos):
        a = g.read(far,bank_uv(g,pos,wide),True)
        b = g.read(near,bank_uv(g,pos,small),True)
        return a,b
    def sum_rg(pos):
        a,b = sample(pos)
        return g.v('SUBTRACT',g.v('ADD',a.outputs[0],b.outputs[0]),(.5,0.,0.))
    a,b = sample(g.position)
    depth = g.m('SUBTRACT',g.m('ADD',a.outputs['Alpha'],b.outputs['Alpha']),.5)
    slicks = sum_rg(g.advect(SLICK_SPEED))
    breeze = sum_rg(g.advect(GUST_SPEED))
    slow = g.node('SeparateXYZ','Shelter of the spit')
    gusts = g.node('SeparateXYZ','Pressure • crossing waves')
    g.set(slow,0,slicks)
    g.set(gusts,0,breeze)
    lee = slow.outputs['Y']
    drive = g.m('MULTIPLY',gusts.outputs['X'],2.)
    energy = g.m('MULTIPLY',drive,g.ramp(lee,0.,1.,1.,.24),'Broken fetch')
    energy = g.mix(g.m('MULTIPLY',lee_edge,.76),energy,(.87,.87,.87,1.))
    return energy,gusts.outputs['Z'],depth


class Packet:
    """Evaluate a wave packet in the moving water, independently of
    scene evaluation order. Data maps are signed about .5."""
    def __init__(self,g,index,time):
        self.images,period,velocity,freq,self.rms,self.height = spectrum(index)
        self.scale = 1/period
        self.name = (WAVES+CAPILLARIES)[index][0]
        offset = g.v('SCALE',velocity,time,self.name+' • group displacement')
        self.point = g.v('SUBTRACT',g.position,offset)
        phase = g.m('MULTIPLY',time,freq,self.name+' • phase within packet')
        self.weights = [g.m(op,phase) for op in ('COSINE','SINE')]

    def field(self,g,parallax=None):
        p = self.point if parallax is None else g.v('ADD',self.point,parallax)
        uv = g.v('SCALE',p,self.scale)
        channels = []
        for im,weight in zip(self.images,self.weights):
            output = g.read(im,uv).outputs[0]
            signal = g.v('SUBTRACT',output,(.5,.5,.5))
            channels.append(g.v('SCALE',signal,weight))
        return g.v('ADD',*channels,label=self.name)

    def level(self,g):
        ch = g.node('SeparateXYZ',self.name+' • height')
        g.set(ch,0,self.field(g))
        return g.m('MULTIPLY',ch.outputs['Z'],8*self.height)

    def slopes(self,g,parallax,strength):
        slope_range = 8*self.rms
        v = g.v('MULTIPLY',self.field(g,parallax),(slope_range,slope_range,0.),self.name+' • normal XY')
        return g.v('SCALE',v,strength)


def normals(g,energy,chop):
    """The shared mesh stays at SEA. Use explicit slopes because a screen
    differential covers several metres in the direction of the camera.
    Intersect the longer waves once along the incident ray, then evaluate
    the finer waves relative to this displaced surface."""
    axis = tuple(-w/(math.hypot(*base.WIND)*DRIFT_SPEED) for w in base.WIND)
    time = g.v('DOT_PRODUCT',g.drift.outputs[0],axis,'Seconds from A55')
    waves = [Packet(g,i,time) for i in range(len(WAVES))]
    main = g.m('ADD',.53,g.m('MULTIPLY',energy,.56))
    cross = g.m('ADD',g.ramp(energy,.30,1.60,.51,.82),g.m('MULTIPLY',.35,chop))
    ray = g.geometry.outputs['Incoming']
    elevation = g.v('DOT_PRODUCT',ray,(0.,0.,1.))
    h = g.m('ADD',g.m('MULTIPLY',waves[0].level(g),main),
                   g.m('MULTIPLY',waves[3].level(g),cross))
    # At grazing, some of the troughs are hidden. Limit the first ray
    # step using the spread of the slopes facing the observer.
    div = g.m('SQRT',g.m('ADD',g.m('MULTIPLY',elevation,elevation),.00152))
    t = g.m('DIVIDE',h,div)
    shift = g.v('SCALE',ray,t,'Parallax')
    normal = (0.,0.,1.)
    for i,amplitude in ((0,main),(1,energy),(3,cross)):
        normal = g.v('ADD',normal,waves[i].slopes(g,shift,amplitude))
    # Short waves steepen on the leading faces of the long waves. The
    # changing alignment of both trains makes brief streaks between lulls.
    wd = tuple(w/math.hypot(*base.WIND) for w in base.WIND)
    stress = g.v('DOT_PRODUCT',normal,wd,'Windward and leeward faces')
    steep = g.ramp(stress,-.034,.049,.43,1.51)
    cut = g.m('MULTIPLY',g.ramp(chop,.06,.99,.82,1.42),energy)
    cap = g.m('MULTIPLY',steep,cut)
    normal = g.v('ADD',normal,waves[4].slopes(g,shift,cap))
    normal = g.v('ADD',normal,waves[2].slopes(g,shift,cut))
    for i in range(len(CAPILLARIES)):
        wave = Packet(g,len(WAVES)+i,time)
        normal = g.v('ADD',normal,wave.slopes(g,shift,cap))
    return g.v('NORMALIZE',normal,label='Surface at grazing incidence')


def shoals(g):
    """Build a footprint of shallow water from the intertidal contours of
    the shared Cape. Blur at two scales to spread pale suspended sediment
    off the points a little further than inside the sheltered cuts."""
    mesh = base.root('BASE_C.Merritt').data
    vert = np.empty(3*len(mesh.vertices),'f')
    mesh.vertices.foreach_get('co',vert)
    x,y,z = vert.reshape((-1,3)).T
    ax,ay = np.unique(x),np.unique(y)
    field = np.full((len(ay),len(ax)),base.SEA-4.,dtype='f')
    field[np.searchsorted(ay,y),np.searchsorted(ax,x)] = z
    def cells(origin,axis):
        p = origin+(np.arange(SHOAL_SIZE)+.5)*SHOAL_STEP
        j = np.searchsorted(axis,p)
        return j,(p-axis[j-1])/(axis[j]-axis[j-1])
    i,a = cells(SHOAL_X,ax)
    j,b = cells(SHOAL_Y,ay)
    along = field[:,i]*a + field[:,i-1]*(1.-a)
    h = along[j]*b[:,None]+along[j-1]*(1.-b[:,None])
    nx = np.fft.rfftfreq(SHOAL_SIZE,SHOAL_STEP)
    ny = np.fft.fftfreq(SHOAL_SIZE,SHOAL_STEP)
    envelope = -2*math.pi**2*(nx[None,:]**2+ny[:,None]**2)
    terrain = np.fft.rfft2((h>base.SEA).astype('f'))
    def diffuse(scale):
        return np.fft.irfft2(terrain*np.exp(envelope*scale**2))
    lee = .63*diffuse(18.)+.79*diffuse(104.)
    banks = np.clip(lee*1.33,0,1)
    edge = np.minimum(np.arange(SHOAL_SIZE),np.arange(SHOAL_SIZE)[::-1])
    banks *= np.clip(np.minimum(edge[:,None],edge[None,:])/58.,0.,1.)
    pixel = np.ones((SHOAL_SIZE,SHOAL_SIZE,4),'f')
    pixel[:,:,:3] = banks[:,:,None]
    uv = g.v('ADD',g.position,(-SHOAL_X,-SHOAL_Y,0.))
    uv = g.v('SCALE',uv,1/(SHOAL_STEP*SHOAL_SIZE))
    return g.read(packed('Sand and silt',pixel),uv,True).outputs[0]


def coast(g,energy):
    """Dark inland water behind the pale strand and shallow sandbars off
    the Cape. Resolve the prevailing gusts here by their broad envelope."""
    cd = g.v('DOT_PRODUCT',g.position,(1.,.276,0.),'Normal to Atlantic strand')
    open_water = g.ramp(cd,965.,1130.,label='Outer strand')
    wind = g.node('TexNoise','Wind on the inlets')
    g.set(wind,'Vector',g.v('MULTIPLY',g.advect(GUST_SPEED),(.031,.019,0.)))
    g.set(wind,'Scale',1.)
    g.set(wind,'Detail',3.)
    disturbance = g.m('ADD',wind.outputs[0],g.m('MULTIPLY',energy,.21))
    ripple = g.ramp(disturbance,.40,1.05,label='Wind shadows')
    dark = g.mix(ripple,(.192,.239,.247,1.),(.105,.159,.180,1.))
    light = g.mix(ripple,(.127,.314,.328,1.),(.071,.207,.251,1.))
    # Very gradual colour changes on the outer bars almost parallel to
    # the spit. They belong to the bed, while the wind streaks cross it.
    bottom = g.node('TexNoise','Long low banks of sand')
    sand_uv = g.v('MULTIPLY',g.position,(.0046,.0035,0.))
    g.set(bottom,'Vector',sand_uv)
    g.set(bottom,'Scale',1.)
    g.set(bottom,'Detail',2.5)
    wander = g.ramp(bottom.outputs[0],.21,.79,-160.,160.)
    bars = g.ramp(g.m('ADD',cd,wander),1080.,1460.,1.,0.)
    tide = g.mix(bars,light,(.253,.528,.463,1.),'Light over sandbars')
    tint = g.mix(open_water,dark,tide)
    silt = g.mix(ripple,(.511,.549,.334,1.),(.26,.31,.204,1.))
    # Wind streaks travel over slower, irregular banks of silt. Let a
    # little of the bottom colour come through the shallow inlets.
    sediment = g.node('TexNoise','Suspended silt')
    g.set(sediment,'Vector',g.v('MULTIPLY',g.advect(SLICK_SPEED),(.0103,.0075,0.)))
    g.set(sediment,'Scale',1.)
    g.set(sediment,'Detail',3.)
    shelf = g.m('MULTIPLY',shoals(g),g.ramp(sediment.outputs[0],.28,.71,.16,1.77))
    tint = g.mix(shelf,tint,silt,'Shallow margins')
    humid = g.m('MAXIMUM',g.m('SUBTRACT',g.distance,990.),0.)
    trans = g.m('POWER',math.e,g.m('MULTIPLY',humid,-2.2/VISIBILITY))
    return g.mix(trans,(.565,.690,.765,1.),tint,'Marine haze')


def sheltered_reach(g):
    # A broad transition into shorter, less directional ripples at the
    # south end. Covers the full width of the caption with headroom, and
    # trails off well before the bank and the main crossed reflections.
    axis = (*base.shore(.053,1.),0.)
    along = g.v('DOT_PRODUCT',g.position,axis)
    southern = g.ramp(along,-44.,-27.,1.,0.,'Sheltered southwestern reach')
    r = g.v('DOT_PRODUCT',g.position,(*base.shore(1.,0.),0.))
    west = g.ramp(r,608.,690.,0.,1.)
    curl = g.node('TexNoise','Break across the fetch')
    g.set(curl,'Scale',.105)
    g.set(curl,'Detail',2.)
    g.set(curl,'Vector',g.advect(SLICK_SPEED))
    outer = g.m('ADD',r,g.ramp(curl.outputs[0],.18,.84,-16.,16.))
    east = g.ramp(outer,838.,891.,1.,0.)
    distant = g.m('MULTIPLY',g.m('MULTIPLY',southern,west),east)
    tongue = g.m('ADD',along,g.ramp(curl.outputs[0],.18,.84,-1.35,1.35))
    # Close the patch in both directions. The reverse from the arm
    # looks *along* the reach, over the spit and out across the ocean.
    lip = g.ramp(tongue,-30.,-26.,1.,0.,'Wind shadow by the staging')
    tongue = g.m('MULTIPLY',lip,g.ramp(tongue,-66.,-44.))
    inlet = g.m('ADD',r,g.ramp(curl.outputs[0],.18,.84,-2.4,2.4))
    span = g.m('MULTIPLY',g.ramp(inlet,937.,963.),g.ramp(inlet,975.,990.,1.,0.))
    nearby = g.m('MULTIPLY',tongue,span)
    return g.m('MAXIMUM',distant,nearby)


def water(g,normal,energy,depth,bank,short):
    p = g.bsdf
    # The bottom colour is most visible from the tower. Down at water
    # level the reflected horizon, vegetation and hardware dominate.
    near = g.mix(depth,s._rgba('153949'),s._rgba('355552'),'Tidal shallows')
    offshore = g.ramp(g.distance,390.,605.,label='Across the strand')
    sea = coast(g,energy)
    body = g.v('MULTIPLY',sea,(.059,.214,.264))
    g.set(p,'Base Color',g.mix(offshore,near,body,'Atlantic'))
    g.set(p,'Metallic',0.)
    g.set(p,'Normal',normal)
    g.set(p,'IOR',IOR)
    g.set(p,'Specular IOR Level',0.)
    g.set(p,'Roughness',.72)
    p.label = 'Water column'
    # Fresnel falloff and shadowing. The back of a ripple at a glancing
    # angle looks into the next wave. Lose reflected sky on those facets.
    fres = g.node('Fresnel','Air / water')
    g.set(fres,'IOR',IOR)
    g.set(fres,'Normal',normal)
    ray = g.geometry
    cos = g.v('DOT_PRODUCT',ray.outputs['Incoming'],normal)
    base_cover = g.m('ADD',.17,g.m('MULTIPLY',short,.36))
    coverage = g.ramp(cos,-.011,.011,base_cover,1.,'Troughs')
    weight = g.m('MULTIPLY',coverage,fres.outputs[0])
    glaze = g.node('BsdfAnisotropic','Sky, beach and machinery')
    r = g.ramp(energy,.28,1.73,.009,.044,'Unresolved capillaries')
    microslope = g.m('ADD',r,g.ramp(g.distance,176.,402.,0.,.061))
    microslope = g.m('ADD',microslope,g.m('MULTIPLY',short,.070),'Short ripples in the lee')
    g.set(glaze,'Roughness',g.m('MULTIPLY',microslope,g.ramp(bank,0.,1.,1.,.102)))
    g.set(glaze,'Normal',normal)
    tint = g.mix(g.ramp(energy,.43,1.56),(.975,.98,.99,1.),(.519,.605,.690,1.))
    sky_angle = g.v('DOT_PRODUCT',ray.outputs['Incoming'],(0.,0.,1.))
    shallow = g.ramp(sky_angle,.019,.068,0.,1.)
    tint = g.mix(shallow,tint,g.v('MULTIPLY',tint,(.495,.575,.627)),'Darker towards the camera')
    tint = g.mix(bank,tint,g.v('MULTIPLY',tint,(.832,.881,.886)),'Sheltered by reeds')
    tint = g.mix(short,tint,g.mix(.655,tint,(.936,.974,.997,1.)),'Pale sky in the lee')
    g.set(glaze,'Color',g.mix(offshore,tint,sea))
    blend = g.node('MixShader','Surface and body')
    g.set(blend,0,weight)
    g.set(blend,1,p.outputs[0])
    g.set(blend,2,glaze.outputs[0])
    return blend.outputs[0]


def horizon(g,sea):
    """Let the rig set the colour at infinity. The final fade starts
    east of the last submerged section of the island mesh. Earlier
    transparency would reveal sand underneath the distant ocean."""
    clear = g.node('BsdfTransparent','Humid horizon')
    sea_edge = g.v('DOT_PRODUCT',g.position,(1.,0.,0.))
    a = g.ramp(sea_edge,4400.,15100.,1.,0.,'16 km visibility')
    back = g.geometry.outputs['Backfacing']
    a = g.m('MULTIPLY',a,g.m('SUBTRACT',1.,back))
    n = g.node('MixShader','Beyond the strand')
    g.set(n,0,a)
    g.set(n,1,clear.outputs[0])
    g.set(n,2,sea)
    g.set(g.output,'Surface',n.outputs[0])


def build():
    base.collection('LAGOON')
    sea = base.root('BASE_C.Water')
    mat = sea.active_material.copy()
    mat.name = 'LAGOON_Atlantic'
    g = Surface(mat)
    short = sheltered_reach(g)
    energy,chop,depth = wind(g,short)
    slope = normals(g,energy,chop)
    bank = g.ramp(depth,.62,.87,label='Wake in the lee')
    # Leave weak moving wrinkles even under the grass, where the
    # reflected vegetation would otherwise be too sharp at this angle.
    shelter = g.m('SUBTRACT',1.,g.m('MULTIPLY',bank,.991))
    slope = g.v('NORMALIZE',g.mix(shelter,(0.,0.,1.,1.),slope))
    horizon(g,water(g,slope,energy,depth,bank,short))
    g.layout()
    # Use an object override. Keep the original mesh and the material
    # on the retention and burn ponds. Both materials read one action.
    slot = sea.material_slots[0]
    slot.link = 'OBJECT'
    slot.material = mat
