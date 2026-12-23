"""DECK • Surface history and quench onset. The deck field stores geometry
measurements (pool depth, wetting delay and patina) in metres of pad space.
Only native shader input keys depend on the shot clock.
"""
import bpy, assets, math
import numpy as np
import base as b
from math import pi, sin, cos

FIELD_SIZE, HALF = 1536, 16.
PANS = ( # x, y, e-folding radii and angle of the low spots in the steel
    (-7.96,4.48,.72,2.42,-.17), (-3.84,8.10,1.91,.65,-.295),
    (-9.30,3.54,.68,1.25,.72)
)
RUNS = (2,3,4,5,6,7,22,23,24)

def photo(name,kind):
    """Reuse an existing packed data map if possible, keep new names local."""
    path=assets.path(name,kind)
    for im in bpy.data.images:
        if im.filepath==path and im.colorspace_settings.name=='Non-Color':return im
    im=bpy.data.images.load(path,check_existing=False)
    im.name='DECK_'+name+'.'+kind
    im.colorspace_settings.name='Non-Color'
    im.pack()
    return im

def field(top):
    # Flat masks in XY are cheaper to sample than evaluating the distances to
    # all the obstructions, beads, feet and hatches at every Cycles hit.
    n=FIELD_SIZE
    u=(np.arange(n,dtype='f')+.5)*(2*HALF/n)-HALF
    x,y=u[None,:],u[:,None]
    rr=np.maximum(abs(x),abs(y))-b.LINER
    unimpeded=.072+np.maximum(rr,0)*.071
    elapsed=unimpeded.copy()
    stain=.75*np.exp(-abs(rr-.31)/.10)
    pans=np.zeros_like(elapsed)
    for xx,yy,dx,dy,a in PANS:
        d=((x-xx)*cos(a)+(y-yy)*sin(a))/dx
        e=((y-yy)*cos(a)-(x-xx)*sin(a))/dy
        pans+=np.exp(-d*d-e*e)
    def stamp(x0,y0,a,w,l):
        # Restrict each foot to a local subgrid, including its lee.
        row=slice(*np.searchsorted(u,(y0-4,y0+4)))
        col=slice(*np.searchsorted(u,(x0-4,x0+4)))
        f=(x[:,col]-x0)*cos(a)+(y[row,:]-y0)*sin(a)
        s=(y[row,:]-y0)*cos(a)-(x[:,col]-x0)*sin(a)
        outline=np.maximum(abs(f)-w,abs(s)-l)
        stain[row,col]+=np.exp(-abs(outline-.038)/.112)
        behind=np.clip((f+w)*2,0,1)*np.clip((w+2.3-f)/2.,0,1)
        elapsed[row,col]+=.95*behind*np.clip((l+.24-abs(s)-.086*f)*2.6,0,1)
    for i in range(4):
        a=i*pi*.5
        stamp(8.34*cos(a),8.34*sin(a),a,1.18,.865)
    for o in top.children:
        if o.name.startswith('Pad.M.Mast'):
            a=o.rotation_euler.z
            stamp(o.location.x+.43*cos(a),o.location.y+.43*sin(a),a,.755,.635)
    # Oxide under nozzle collars and previous water runs blown away from
    # fittings. Some reach across the seams, others pool behind their studs.
    for i,(a,c,z) in enumerate(b.NOZZLES):
        d=math.hypot(a,c)
        j,k=a/d,c/d
        x0,y0=a+.155*j,c+.155*k
        row=slice(*np.searchsorted(u,(y0-2.,y0+2.)))
        col=slice(*np.searchsorted(u,(x0-2.,x0+2.)))
        f,s=x[:,col]-x0,y[row,:]-y0
        r=np.hypot(f,s)
        stain[row,col]+=.86*np.exp(-abs(r-.166)/.064)
        if i in RUNS:
            g=f*j+s*k
            cross=s*j-f*k+.1*np.sin(3.2*g+.45*i)
            stain[row,col]+=.63*np.exp(-abs(cross)/(.071+.125*np.maximum(0,g))-abs(g))*np.clip(g*7,0,1)
    # Russet halos and water shadows where the liner has been changed.
    # These are the two work faces below the north-west socket. Restrict
    # each footprint to the rail width and trail a short way down the rake.
    rng=np.random.default_rng(3080)
    for a in (pi/2,pi):
        for j in range(13):
            distance=rng.uniform(.26,.36)+b.LINER
            u=rng.uniform(1.34,6.6)*(1 if a<2 else -1)
            x0,y0=distance*cos(a)-u*sin(a),distance*sin(a)+u*cos(a)
            row=slice(*np.searchsorted(x[0],(y0-1.,y0+1.)))
            col=slice(*np.searchsorted(x[0],(x0-1.,x0+1.)))
            dx,dy=x[:,col]-x0,y[row,:]-y0
            length,width=rng.uniform(.09,.58),rng.uniform(.027,.101)
            rake=a+rng.uniform(-.14,.18)+u*.07
            r=dx*cos(rake)+dy*sin(rake)
            t=-dx*sin(rake)+dy*cos(rake)
            tail=np.exp(-abs(r)/length-(t/width)**2)
            stain[row,col]+=tail*rng.uniform(.43,.98)
            # Warmed and pitted metal makes narrow wakes behind the hardware.
            elapsed[row,col]+=tail*rng.uniform(.036,.209)
    edge=np.minimum((HALF-abs(x)),(HALF-abs(y)))
    mask=np.clip(edge*.5,0,1)
    px=np.ones((n,n,4),'f')
    # Do not let the old wet hollows fill the rain shadow itself.
    # Retain the thin, broken film already on the common launcher.
    lee=np.clip((elapsed-unimpeded-.25)/.54,0,1)
    px[:,:,0]=np.clip(pans,0,1)*(1.-.86*lee)
    px[:,:,1]=np.clip(elapsed/1.65,0,1)*mask+1.-mask
    px[:,:,2]=np.clip(stain,0,1)
    image=bpy.data.images.new('DECK_Well drainage',width=n,height=n,alpha=False,float_buffer=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(px.ravel())
    image.update()
    image.pack()
    return image

class Skin:
    """Connections for meter-scale masks on a copy of an ML-1 shader."""
    def __init__(self,orig,name):
        m=self.mat=orig.copy()
        m.name='DECK_'+name
        nt=m.node_tree
        self.link=nt.links.new
        self.nodes=nt.nodes
        self.bs=self.nodes.get('Principled BSDF').inputs
        self.pos=self.new('NewGeometry').outputs['Position']
        self.local=self.new('TexCoord').outputs['Object']
    def new(self,t):
        n=self.nodes.new('ShaderNode'+t)
        j=len(self.nodes)
        n.location=(-2150+(j%7)*244,-1030-(j//7)*364)
        return n
    def connect(self,out,inp):
        if isinstance(out,bpy.types.NodeSocket):self.link(out,inp)
        else:inp.default_value=out
    def get(self,key):
        src=self.bs[key]
        return src.links[0].from_socket if src.is_linked else src.default_value
    def scalar(self,op,a,c=0):
        o=self.new('Math')
        o.operation=op
        self.connect(a,o.inputs[0])
        self.connect(c,o.inputs[1])
        return o.outputs[0]
    def add(self,a,c):return self.scalar('ADD',a,c)
    def mul(self,a,c):return self.scalar('MULTIPLY',a,c)
    def remap(self,value,x,y,q=0,r=1):
        n=self.new('MapRange')
        for s,a in zip(n.inputs,(value,x,y,q,r)):self.connect(a,s)
        return n.outputs[0]
    def mix(self,amount,a,c,mode='MIX'):
        n=self.new('MixRGB')
        n.blend_type=mode
        for s,v in zip(n.inputs,(amount,a,c)):self.connect(v,s)
        return n.outputs[0]
    def vec(self,op,a,c):
        n=self.new('VectorMath')
        n.operation=op
        for s,v in zip(n.inputs,(a,c)):self.connect(v,s)
        return n.outputs[1 if op in ('LENGTH','DISTANCE','DOT_PRODUCT') else 0]
    def noise(self,uv,scale,detail=4,rough=.63):
        n=self.new('TexNoise')
        self.link(uv,n.inputs['Vector'])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs['Fac']
    def pic(self,im,uv,projection='BOX'):
        n=self.new('TexImage')
        n.image=im
        n.projection=projection
        if projection=='FLAT':n.extension='EXTEND'
        n.projection_blend=.19
        self.link(uv,n.inputs[0])
        return n.outputs[0]
    def bump(self,y,strength,distance,normal=None):
        n=self.new('Bump')
        self.link(y,n.inputs['Height'])
        self.connect(strength,n.inputs['Strength'])
        n.inputs['Distance'].default_value=distance
        if isinstance(normal,bpy.types.NodeSocket):self.link(normal,n.inputs['Normal'])
        return n.outputs[0]
    def bind(self,ob):
        ob.material_slots[0].link='OBJECT'
        ob.material_slots[0].material=self.mat
    def clock(self):
        n=self.new('Value')
        n.label='Seconds after deck quench'
        v=n.outputs[0]
        for f in (0,b.N+1):
            v.default_value=b.time_at(f)-b.WATER_T
            v.keyframe_insert('default_value',frame=f)
        ac=self.mat.node_tree.animation_data.action
        ac.name='DECK_Quench '+b.SID
        for fc in ac.fcurves:
            for pt in fc.keyframe_points:pt.interpolation='LINEAR'
        return v

def wet_steel(top):
    g=Skin(bpy.data.materials['Pad.M.Damp deck'],'Blast deck')
    uv=g.vec('MULTIPLY',g.pos,(.5/HALF,.5/HALF,0))
    uv=g.vec('ADD',uv,(.5,.5,0))
    area=g.new('SeparateXYZ')
    g.link(g.pic(field(top),uv,'FLAT'),area.inputs[0])
    low,delay,stain=area.outputs
    # Oil-dark residue, scuffing and film of old rain. Leave patches of rough,
    # warm graphite between the light paths.
    under=g.get('Base Color')
    dirt=g.noise(g.pos,3.8,6,.71)
    etch=g.pic(photo('acg_paintedmetal004','opacity'),g.vec('MULTIPLY',g.pos,(.41,.25,.35)))
    mud=g.mul(stain,g.remap(dirt,.29,.64,.2,1))
    base=g.mix(mud,under,(.026,.014,.008,1))
    base=g.mix(g.mul(etch,.62),base,(.213,.20,.168,1))
    # Profile of the contact line, then growing wetting time in seconds.
    elapsed=g.clock()
    ripple_time=g.scalar('MAXIMUM',elapsed,0.)
    t=g.add(elapsed,g.mul(delay,-1.65))
    t=g.add(t,g.remap(dirt,.29,.77,-.063,.059))
    front=g.remap(t,-.005,.069)
    # Far outside the splash zone the map is deliberately unexposed.
    front=g.mul(front,g.remap(delay,.999,.94))
    # The shared damp coat is present at ignition. Early rain and depressions
    # reflect the nozzle, then ripples shatter its reflection in the new sheet.
    old=g.mul(g.get('Coat Weight'),.61)
    # Rust pitting pins the margin of the deeper pools. Away from the
    # pockets the thinner rain glaze follows the flatter pattern in ML.
    broad=g.noise(g.pos,1.84,6,.65)
    soaked=g.add(low,g.add(g.remap(broad,.33,.62,-.36,.29),g.mul(dirt,.58)))
    pond=g.remap(soaked,.68,.87)
    wet=g.scalar('MAXIMUM',old,g.scalar('MAXIMUM',pond,front))
    g.link(g.mix(wet,base,(.40,.44,.47,1),'MULTIPLY'),g.bs['Base Color'])
    dry=g.remap(dirt,.345,.69,.32,.59)
    g.link(g.add(g.add(dry,g.mul(wet,-.17)),g.mul(front,-.055)),g.bs['Roughness'])
    g.link(wet,g.bs['Coat Weight'])
    sheen=g.remap(dirt,.31,.7,.071,.157)
    mirror=g.remap(broad,.32,.72,.051,.014)
    polish=g.scalar('MAXIMUM',pond,g.mul(front,g.remap(dirt,.35,.58,.77,.31)))
    g.link(g.add(sheen,g.mul(polish,g.add(mirror,g.mul(sheen,-1)))),g.bs['Coat Roughness'])
    # Two-component radial advection: the local stretch changes with radius.
    direction=g.vec('MULTIPLY',g.pos,(1.,1.,0.))
    vec=g.vec('NORMALIZE',direction,(0.,0.,0.))
    v=g.new('VectorMath')
    v.operation='SCALE'
    g.link(vec,v.inputs[0])
    g.link(g.mul(ripple_time,-2.14),v.inputs['Scale'])
    move=g.vec('ADD',v.outputs[0],direction)
    # The first few centimetres of water break into short capillary ridges.
    # The rest is wetter, but reflects in broader, less broken bands.
    fresh=g.mul(front,g.remap(t,.259,.069))
    bank=g.noise(move,3.45,2,.43)
    # Stretch ripples along the line across the near corner and carry
    # them outwards. The step in height at the crest distorts the image
    # of the rising lip, particularly to either side of the old pools.
    cross=g.vec('DOT_PRODUCT',move,(.77,.64,0.))
    back=g.vec('DOT_PRODUCT',move,(-.64,.77,0.))
    pos=g.new('CombineXYZ')
    g.link(cross,pos.inputs[0])
    g.link(g.add(g.mul(back,3.94),g.mul(bank,.59)),pos.inputs[1])
    wave=g.noise(pos.outputs[0],3.93,2,.46)
    vein=g.add(g.mul(wave,.7),g.mul(bank,.3))
    capillary=g.noise(move,22.7,2,.418)
    tongue=g.remap(vein,.436,.627)
    height=g.add(g.mul(bank,.71),g.add(g.mul(tongue,.283),g.mul(capillary,.126)))
    height=g.add(height,g.mul(fresh,.26))
    patch=g.remap(broad,.33,.67,.38,.87)
    fall=g.scalar('MINIMUM',g.add(g.mul(front,patch),g.mul(fresh,.51)),1.)
    # Old standing water retains its calm surface until the sheet gets
    # there. Bump and coat stay on the same physical surface.
    surface=g.bump(broad,g.mul(pond,.48),.006)
    coat=g.bump(height,fall,.039,surface)
    g.link(coat,g.bs['Coat Normal'])
    g.link(g.bump(height,g.mul(fall,.61),.016,g.get('Normal')),g.bs['Normal'])
    for ob in top.children:
        if ob.name.startswith(('Pad.M.Deck wing','Pad.M.Deck end')):g.bind(ob)
    return g

def weather(g,age,light=False,chip_strength=1.):
    """Photo wear at true size over slightly varying paint, under streaks.
    Age is a local cause, e.g. near a rolled return or below a shaft."""
    # Box projection follows the object-space normal. Keep the sample axes
    # parallel to it even on the tipped-up doors and the rotated north jaw.
    seed=g.new('ObjectInfo').outputs['Random']
    uv=g.vec('MULTIPLY',g.local,(.471,)*3 if light else (.421,)*3)
    skew=g.noise(g.local,1.81,3)
    uv=g.vec('ADD',uv,g.mul(skew,.133))
    uv=g.vec('ADD',uv,g.mul(seed,3.171))
    streak=g.vec('MULTIPLY',g.pos,(1.,1.,.095))
    run=g.noise(streak,19,4,.575)
    small=g.noise(g.pos,7,6,.71)
    damage=g.pic(photo('acg_paintedmetal004','opacity'),uv)
    scratch=g.remap(damage,.06,.82)
    washed=g.mul(age,g.add(g.remap(run,.3,.68,.02,.41),g.remap(small,.28,.64,0,.51)))
    attack=g.add(washed,g.mul(scratch,g.add(.19,g.mul(age,.81))))
    chips=g.remap(attack,.675,1.09)
    colour=g.get('Base Color')
    colour=g.mix(g.remap(small,.22,.62,.35,.01),colour,(.335,.311,.294,1),'MULTIPLY')
    colour=g.mix(washed,colour,(.26,.231,.213,1) if light else (.12,.107,.075,1),'MULTIPLY')
    exposed=(.091,.072,.055,1) if light else (.166,.153,.123,1)
    colour=g.mix(g.mul(chips,chip_strength) if chip_strength!=1. else chips,colour,exposed)
    g.link(colour,g.bs['Base Color'])
    rough=g.add(g.get('Roughness'),g.remap(run,.27,.70,-.057,.085))
    g.link(g.add(rough,g.mul(chips,-.075)),g.bs['Roughness'])
    g.link(g.bump(chips,.7,.00085,g.get('Normal')),g.bs['Normal'])
    return g.mat

def hood(pivot,radius,latch):
    """Loss of enamel around the hot edge, grease squeezed out at the pivot.
    Shared curved plates have vertices in the local hinge-datum space."""
    g=Skin(bpy.data.materials['Pad.M.Heat shield white'],'Hold-down cover' if latch else 'Mast hood')
    a=g.vec('SUBTRACT',g.local,pivot)
    plane=g.vec('MULTIPLY',a,(1.,0.,1.))
    d=g.vec('DISTANCE',plane,(0.,0.,0.))
    radial=g.mul(d,1./radius)
    streak=g.noise(g.vec('MULTIPLY',g.pos,(1.,1.,.28)),13.)
    mottled=g.add(radial,g.remap(streak,.31,.67,-.068,.069))
    rim=g.remap(mottled,.813,1.06,.03,.9)
    bearing=g.remap(g.add(d,g.mul(streak,.131)),.198,.462,.98,.02)
    # Previous heat has clouded local patches at the leading circular margin.
    burn=g.mul(g.remap(g.noise(g.pos,2.62,5),.46,.66,.15,.96),g.remap(radial,.45,.89))
    age=g.scalar('MAXIMUM',g.scalar('MAXIMUM',rim,bearing),burn)
    # The high arc gets contact burns at the two rolled seams, not
    # across its entire width. On the cheek plates only the rim is affected.
    y=g.new('SeparateXYZ')
    g.link(g.local,y.inputs[0])
    side=g.remap(g.scalar('ABSOLUTE',y.outputs[1]),.445,.656,.24,.92)
    return weather(g,g.mul(age,side),True)

def wetting_hardware(g):
    # Water striking a footing moves up the windward side; use the same
    # arrival times as the deck. The upper portion stays at its launch gloss.
    uv=g.vec('MULTIPLY',g.pos,(.5/HALF,.5/HALF,0))
    uv=g.vec('ADD',uv,(.5,.5,0))
    field=g.new('SeparateXYZ')
    g.link(g.pic(bpy.data.images['DECK_Well drainage'],uv,'FLAT'),field.inputs[0])
    z=g.new('SeparateXYZ')
    g.link(g.pos,z.inputs[0])
    height=g.add(z.outputs[2],-b.DECK_Z)
    rain=g.noise(g.vec('MULTIPLY',g.pos,(1.,1.,.21)),16,6)
    wet=g.add(g.add(g.clock(),g.mul(field.outputs[1],-1.65)),g.mul(height,-.175))
    limit=g.remap(height,.11,1.48,.88,0.)
    wet=g.mul(g.remap(wet,.03,.18),g.mul(limit,g.remap(rain,.21,.69,.12,1.0)))
    g.link(wet,g.bs['Coat Weight'])
    g.link(g.remap(rain,.31,.73,.081,.211),g.bs['Coat Roughness'])
    g.bs['Coat IOR'].default_value=1.333
    g.link(g.mix(wet,g.get('Base Color'),(.68,.63,.6,1.),'MULTIPLY'),g.bs['Base Color'])

def castings(base,kind,local):
    g=Skin(bpy.data.materials['Pad.M.'+base],kind)
    z=g.new('SeparateXYZ')
    g.link(g.pos,z.inputs[0])
    scale=g.remap(z.outputs[2],b.DECK_Z+.024,b.DECK_Z+.489,.94,.077)
    if local:  # North and west cheek and load web beside their main bearing.
        q=g.vec('SUBTRACT',g.local,(6.565,0,2.05))
        xy=g.vec('MULTIPLY',q,(1,0,1))
        d=g.vec('DISTANCE',xy,(0,0,0))
        hub=g.remap(d,.275,.605,1.,.016)
        scale=g.scalar('MAXIMUM',scale,hub)
    strip=g.noise(g.vec('MULTIPLY',g.pos,(1.,1.,.174)),3.1,5)
    # Old shims and the upward faces of the two heel straps get the
    # same blemishes as the foot. Leave the web darker between the seats.
    if base=='Steel web':
        scale=g.scalar('MAXIMUM',scale,g.remap(strip,.32,.69,.17,.71))
    age=g.add(scale,g.remap(strip,.438,.655,.05,.44))
    weather(g,age,base=='Heat shield white',.56 if base=='Steel web' else 1.)
    if not local:wetting_hardware(g)
    return g.mat

def pressure_box():
    # The unpainted lower plates get oily where the cabinet seal seeps.
    g=Skin(bpy.data.materials['Pad.M.Casting'],'Machine cover')
    q=g.vec('MULTIPLY',g.local,(1.,0.,1.))
    r=g.new('SeparateXYZ')
    g.link(q,r.inputs[0])
    h=g.scalar('ABSOLUTE',r.outputs[2])
    x=g.scalar('ABSOLUTE',r.outputs[0])
    edge=g.scalar('MAXIMUM',g.remap(h,.193,.371),g.remap(x,.197,.331))
    return weather(g,edge)

def sheath(flex):
    """Scuffed witness marks in the dark rubber where the two leads
    rub together. sim.hang uses local X along the chord between ferrules."""
    g=Skin(flex,'Scuffed leads')
    u=g.new('SeparateXYZ')
    g.link(g.local,u.inputs[0])
    seed=g.new('ObjectInfo').outputs['Random']
    grain=g.noise(g.local,78.,4)
    center=g.add(g.add(.34,g.mul(seed,.286)),g.remap(grain,.29,.74,-.039,.053))
    distance=g.scalar('ABSOLUTE',g.add(u.outputs[0],g.mul(center,-1)))
    rub=g.mul(g.remap(distance,.048,.143,1,0),g.remap(grain,.29,.69,.17,1.))
    g.link(g.mix(rub,g.get('Base Color'),(.134,.101,.084,1.)),g.bs['Base Color'])
    g.link(g.add(g.get('Roughness'),g.mul(rub,-.27)),g.bs['Roughness'])
    return g.mat

def grills(col,metal):
    """A trace of oxide at the end channels, water under the lower vents."""
    for prefix,width,label in (('DECK_Crown_',.554,'Crimped slats'),
                               ('DECK_Vent_cover_',.313,'Drain panel')):
        g=Skin(metal,label)
        comp=g.new('SeparateXYZ')
        g.link(g.local,comp.inputs[0])
        _,y,z=comp.outputs
        side=g.scalar('ABSOLUTE',y)
        streak=g.remap(g.scalar('ABSOLUTE',g.add(side,-width)),.014,.119,.81,.15)
        if width<.4:
            ring=g.remap(g.scalar('ABSOLUTE',g.add(side,-.386)),.023,.076,.64,.18)
            streak=g.scalar('MAXIMUM',streak,g.mul(ring,g.remap(z,.27,-.46)))
        weather(g,streak,True)
        if width<.4:wetting_hardware(g)
        for o in col.objects:
            if o.name.startswith(prefix):
                index=o.data.materials.find(metal.name)
                if index>=0:o.data.materials[index]=g.mat

def turned(radial):
    """These small turned faces cover only 10 to 60 pixels, even at 4K.
    Let the direction of the cut set their highlight and keep the tool marks
    below the scale of the neighbouring sand castings."""
    g=Skin(bpy.data.materials['Pad.M.Turned steel'],
           'Axle ends' if radial else 'Lock hardware')
    for n in g.nodes:
        if n.type=='BUMP':
            n.inputs['Distance'].default_value*=.145
    rough=g.remap(g.get('Roughness'),.18,.49,.239,.338)
    if radial:
        tangent=g.new('Tangent')
        tangent.direction_type='RADIAL'
        tangent.axis='Z'
        g.link(tangent.outputs[0],g.bs['Tangent'])
        g.bs['Anisotropic'].default_value=.52
        radius=g.vec('MULTIPLY',g.local,(1.,1.,0.))
        length=g.vec('LENGTH',radius,(0.,0.,0.))
        rings=g.noise(length,32.,1,.32)
        rough=g.add(rough,g.remap(rings,.3,.72,-.042,.038))
    g.link(rough,g.bs['Roughness'])
    return g.mat

def post_finish():
    """Iron is mostly clean between levels, stained at the pin seats and
    the straps round them. Use the same rake as the tapered TSM frame."""
    g=Skin(bpy.data.materials['Pad.M.Casting'],'Mast uprights')
    comp=g.new('SeparateXYZ')
    g.link(g.local,comp.inputs[0])
    x,_,z=comp.outputs
    tier=g.mul(g.add(z,-1.54),1/.774)
    along=g.scalar('ABSOLUTE',g.add(tier,g.mul(g.scalar('ROUND',tier),-1)))
    across=g.scalar('ABSOLUTE',g.add(g.add(x,-.296),g.mul(tier,.074)))
    edge=g.add(across,g.add(g.mul(tier,.022),-.665))
    post=g.remap(g.scalar('ABSOLUTE',edge),.04,.22)
    track=g.mul(g.remap(along,.079,.33,.93,.07),g.remap(post,0.,1.,1.,.19))
    return weather(g,g.add(track,.12))

def fit():
    """Replace only object slots in the ML assembly, keep original masters."""
    jobs=[
        (('Heat hood','Shield cheek'),hood((7.22,0,2.43),1.69,True)),
        (('Hood wall','Hood crown','Visor cheek','TSM visor'),hood((0,0,0),.832,False)),
        (('Mast footing','Cabinet'),castings('Heat shield white','Sill enamel',False)),
        (('Anvil','Casting cheek','Hinge seat','Reinforcement'),castings('Casting','Anvil wear',True)),
        (('Hold down foot','Pressure box','TSM pivot','Shield boss','Hood bearing'),
             castings('Casting','Foot oil',False)),
        (('Load path','Jaw face'),castings('Zinc','Rib wear',True)),
        (('Base','Grout'),castings('Steel web','Worn seats',False)),
        (('Hatch',),pressure_box())]
    posts=post_finish()
    cuts=turned(True)
    locks=turned(False)
    by_name={key:mat for names,mat in jobs for key in names}
    for o in b.ML.children_recursive:
        k=o.name[len('Pad.M.'):].split('.')[0]
        if o.name.startswith(('DECK_Anchor_', 'DECK_TSM_plinth_')):
            for slot in o.material_slots:
                if slot.material.name=='Pad.M.Casting':
                    slot.material=by_name['Hold down foot']
                elif slot.material.name=='Pad.M.Steel web':
                    slot.material=by_name['Base']
            continue
        if o.type=='MESH' and o.data.materials and o.data.materials[0].name=='Pad.M.Turned steel':
            o.material_slots[0].link='OBJECT'
            circular=k in ('Shield hinge','Key','Race','Rolled edge','TSM cap','Hood cap')
            o.material_slots[0].material=cuts if circular else locks
        elif k=='Mast iron' and o.data.materials[0].name=='Pad.M.Casting':
            o.material_slots[0].link='OBJECT'
            o.material_slots[0].material=posts
        elif k in by_name:
            o.material_slots[0].link='OBJECT'
            o.material_slots[0].material=by_name[k]

def lay_out():
    # Leave legible connections for the next surface pass.
    for m in bpy.data.materials:
        if not (m.name.startswith('DECK_') and m.use_nodes):continue
        net=m.node_tree
        if len(net.nodes)<11:continue
        out=next(n for n in net.nodes if n.type=='OUTPUT_MATERIAL')
        steps={}
        def walk(n,d):
            if steps.get(n,-1)>=d:return
            steps[n]=d
            for socket in n.inputs:
                if socket.is_linked:walk(socket.links[0].from_node,d+1)
        walk(out,0)
        levels={}
        for n,d in steps.items():
            i=levels.get(d,0)
            n.location=(215-293*d,-i)
            levels[d]=i+(650 if n.type in ('BSDF_PRINCIPLED','TEX_NOISE') else 412)
        for n in list(net.nodes):
            if n not in steps:net.nodes.remove(n)

def lining():
    """Exposed steel at the lip, and the cooler steel below the curtain."""
    g=Skin(bpy.data.materials['Pad.M.Throat'],'Hot edge')
    p=g.new('SeparateXYZ')
    g.link(g.pos,p.inputs[0])
    distance=g.scalar('MAXIMUM',*(g.scalar('ABSOLUTE',c) for c in p.outputs[:2]))
    d=g.add(distance,-b.LINER)
    scuff=g.noise(g.pos,12.2,6)
    band=g.remap(g.add(d,g.remap(scuff,.36,.64,-.021,.041)),.004,.087,.78,.01)
    top=g.get('Base Color')
    # Erosion on the hot and rolled margins, where the steel is replaced
    # in sections. Localised oxidation follows the old edges and pitting.
    rail=g.mix(band,top,(.288,.227,.14,1))
    ragged=g.noise(g.pos,35.,4,.72)
    worn=g.remap(g.add(scuff,g.mul(ragged,.47)),.748,.89)
    rust=g.mul(g.remap(d,.44,.119),worn)
    g.link(g.mix(rust,rail,(.045,.022,.015,1)),g.bs['Base Color'])
    g.link(g.add(g.remap(scuff,.26,.69,.21,.53),g.mul(rust,.112)),g.bs['Roughness'])
    g.link(g.bump(rust,.67,.0029,g.get('Normal')),g.bs['Normal'])
    wetting_hardware(g)
    g.bind(b.obj('Pad.M.Shell.Throat'))
    # Extend the wetting from the rolled liner to the removable top strip
    # and to its inboard weld, preserving the darker repaired steel.
    for o in bpy.data.collections['DECK'].objects:
        if o.name.startswith(('DECK_Refractory_', 'DECK_ML.Weld return')):
            for slot in o.material_slots:
                if slot.material.name=='Pad.M.Throat':
                    slot.material=g.mat
    # The replaceable corner pins and cheek plates catch the same film
    # before it clears the outer seams. Leave the outboard bolts dry.
    pin=Skin(bpy.data.materials['Pad.M.Casting'],'Shear key')
    n=pin.noise(pin.pos,38.,4,.59)
    wear=pin.remap(n,.38,.67,.16,.89)
    weather(pin,wear)
    wetting_hardware(pin)
    for ob in bpy.data.collections['DECK'].objects:
        if ob.name.startswith('DECK_Corner_lock_'):
            for slot in ob.material_slots:
                if slot.material.name=='Pad.M.Casting':slot.material=pin.mat
                if slot.material.name=='Pad.M.Throat':slot.material=g.mat
    # A dark rebate at the water slot. Increase the metal's specular only
    # where the wall has been reached by the descending curtain.
    f=Skin(bpy.data.materials['Pad.M.Throat'],'Curtain return')
    xyz=f.new('SeparateXYZ')
    f.link(f.pos,xyz.inputs[0])
    below=f.add(b.CURTAIN_Z,f.mul(xyz.outputs[2],-1))
    runoff=f.noise(f.vec('MULTIPLY',f.pos,(1.,1.,.099)),7.3)
    slot=f.remap(f.scalar('ABSOLUTE',below),.026,.047,.93,0)
    shadow=f.remap(below,-.14,.163,.2,.56)
    tint=f.mix(f.mul(runoff,shadow),f.get('Base Color'),(.171,.141,.128,1),'MULTIPLY')
    f.link(f.mix(slot,tint,(.016,.012,.010,1)),f.bs['Base Color'])
    depth=f.add(f.mul(f.clock(),13),f.mul(runoff,-.42))
    active=f.remap(f.add(depth,f.mul(below,-1)),0.,.34)
    f.link(f.mul(active,f.remap(below,-.01,.06)),f.bs['Coat Weight'])
    f.bs['Coat IOR'].default_value=1.333
    f.bs['Coat Roughness'].default_value=.13
    for ob in b.ML.children:
        if ob.name.startswith('Pad.M.Blast shield'):f.bind(ob)
