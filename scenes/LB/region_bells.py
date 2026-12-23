"""AS-506 F-1 extension details, in metres in each original lip frame.

The 5 anchors, their children, all clamp stations and the stage keys come
from shared. Recut only the surfaces of the fittings owned by BELLS.

Assembly indexes the pre-existing hardware by shared_name. Batch combines
small pieces and Assembly.link holds datablocks shared between engines.
Quilt.surface gives the actual seating radius used by vents, repairs and
piping. Recheck those contacts after changing the panel or clamp layout.
Each engine uses the same local seed whichever shot is being assembled.
"""
import bpy
import numpy as np
from bisect import bisect_right
from math import pi, tau, sin, cos, atan2, exp, tanh
from mathutils import Vector
from collections import defaultdict
from random import Random
import base, shared

SEED = 506217
ENGINES = (1,2,3,4,5)
GORES, RUNS, DRAW_EARS = 16, 160, 11
VENTS, LAP_ENDS, WIRE_PAIRS = 4, 14, 2
RIM_SEGMENTS = (304,160,128,128,160)
NEAR_LAP_SEGMENTS = 384
BOOT_SIDES, BOOT_STEPS = 32, 10
LOWER_STUDS = 160
INJECTOR_RINGS = (.144,.242,.372,.454)
INJECTOR_SPOKES = 12
PORT_RADIUS, PORT_HEIGHT = base.F1_D/2-.056, .18
# Seat against the injector case at 4.115 m, clear of the shield at 4.125 m.
CASE_SEAT = 4.117
RIPPLE_HZ = (23.,39.)
INTEGRATION_HZ = 540.
# In engine order. More of the handled seams face the east inspection aisle.
CRUSH = (6,3,4,4,4)
REPAIRS = (5,2,3,3,4)
PUCKER = (6,4,3,5,5)
OFFSETS = (4,1,2,3,3)
TARNISH = (3,1,1,1,2)
OXIDES = (5,3,3,3,4)
NICKS = (8,4,5,5,6)
BENT = (4,3,2,3,4)
PINCH = (3,2,1,2,3)
AGED = (2,1,1,1,2)
OUTER = (.09,.18,1.46,1.62,1.91,2.52,3.18,3.86)
INNER = (.2,.95,1.52,2.23)
PFX = 'BELLS_'
R = base.F1_D / 2.
# Shared stations. First 27 mm of the wall thickness run outwards at
# the exit, leaving the full delivered 3.64 m diameter open at z=0.
SHELL = ((0,R),(.06,1.824),(.34,1.781),(.74,1.692),(1.18,1.58),
         (1.54,1.47),(1.8,1.38),(2.05,1.26),(2.48,1.06),(2.85,.84),
         (3.18,.59),(3.4,.46),(3.54,.398),(3.66,.398),(3.88,.51),(4.38,.55))


def rad(z):
    for (a,r),(b,t) in zip(SHELL,SHELL[1:]):
        if z<=b:
            return r + (z-a)*(t-r)/(b-a)
    return SHELL[-1][1]


def bore(z):
    if z < .34:
        return R - .066*(z/.34)**1.28
    return rad(z)-.027


def pos(a,r,z,y=0):
    return (r*cos(a)-y*sin(a),r*sin(a)+y*cos(a),z)


def set_mesh(ob,vv,ff,mats,indices=None,smooth=True):
    me=ob.data
    me.clear_geometry()
    me.materials.clear()
    me.from_pydata(vv,[],ff,shade_flat=not smooth)
    for m in mats:
        me.materials.append(m)
    if indices is not None:
        me.polygons.foreach_set('material_index',indices)
    if smooth:
        me.polygons.foreach_set('use_smooth',[True]*len(ff))
    me.update()
    return me


def strip(n,nrows):
    faces=[]
    for j in range(nrows-1):
        off=j*n
        for k in range(n):
            a=off+k
            b=off+(k+1)%n
            faces.append((a,b,b+n,a+n))
    return faces


def turned(ob,pr,n,mats,labels=None,sharp=()):
    """Turn (height,radius) sections. Explicit splits prevent rounded flats."""
    vv=[pos(tau*i/n,r,h) for h,r in pr for i in range(n)]
    labels=labels or [0]*(len(pr)-1)
    me=set_mesh(ob,vv,strip(n,len(pr)),mats,[m for m in labels for _ in range(n)])
    if sharp:
        for edge in me.edges:
            row,k=divmod(edge.vertices[0],n)
            if row in sharp and edge.vertices[1]//n==row:
                edge.use_edge_sharp=True
        me.update()
    return me


def attr(me,name,arr):
    element=me.attributes.new(PFX+name, 'FLOAT','POINT')
    element.data.foreach_set('value',arr)


class Surface:
    """Graph helpers. Object coordinates are metres fixed on the engine."""
    def __init__(self,name,colour,metal,rough,aniso,along=False):
        self.mat=m=bpy.data.materials.new(PFX+name)
        m.use_nodes=True
        m.diffuse_color=shared._rgba(colour)
        m.metallic=metal
        m.roughness=rough
        self.tree=m.node_tree
        self.b=self.tree.nodes.get('Principled BSDF')
        self.b.inputs['Base Color'].default_value=m.diffuse_color
        self.b.inputs['Metallic'].default_value=metal
        self.b.inputs['Roughness'].default_value=rough
        self.b.inputs['Anisotropic'].default_value=aniso
        self.b.inputs['Anisotropic Rotation'].default_value=.25 if along else 0.
        self.tc=self.node('TexCoord','local',-2350,0)
        self.xyz=self.tc.outputs['Object']
        if aniso>.1:
            tg=self.node('Tangent','Draw direction',-330,-660)
            tg.direction_type='RADIAL'
            tg.axis='Z'
            self.set(self.b.inputs['Tangent'],tg.outputs[0])
    def node(self,kind,label,x,y):
        n=self.tree.nodes.new('ShaderNode'+kind)
        n.label=label
        n.location=(x,y)
        return n
    def set(self,sock,v):
        if hasattr(v,'is_output'):
            self.tree.links.new(v,sock)
        else:
            sock.default_value=v
    def op(self,op,a,b,x=-640,y=100):
        n=self.node('Math','',x,y)
        n.operation=op
        self.set(n.inputs[0],a)
        self.set(n.inputs[1],b)
        return n.outputs[0]
    def vector(self,a,b,x,y,op='MULTIPLY'):
        n=self.node('VectorMath','',x,y)
        n.operation=op
        self.set(n.inputs[0],a)
        self.set(n.inputs[1],b)
        return n.outputs[0]
    def attr(self,name,x,y):
        n=self.node('Attribute',name,x,y)
        n.attribute_name=PFX+name
        return n.outputs['Fac']
    def noise(self,vec,size,detail,x,y,dist=0):
        n=self.node('TexNoise','',x,y)
        self.set(n.inputs['Vector'],vec)
        n.inputs['Scale'].default_value=size
        n.inputs['Detail'].default_value=detail
        n.inputs['Distortion'].default_value=dist
        return n.outputs[0]
    def remap(self,v,a,b,lo,hi,x,y):
        n=self.node('MapRange','',x,y)
        for i,val in enumerate((v,a,b,lo,hi)):
            self.set(n.inputs[i],val)
        return n.outputs[0]
    def blend(self,v,a,b,x,y,method='MIX'):
        n=self.node('MixRGB','',x,y)
        n.blend_type=method
        for i,val in enumerate((v,a,b)):
            self.set(n.inputs[i],shared._rgba(val) if isinstance(val,str) else val)
        return n.outputs[0]
    def bump(self,v,dist,strength,x,y,previous=None):
        n=self.node('Bump','',x,y)
        self.set(n.inputs['Distance'],dist)
        self.set(n.inputs['Strength'],strength)
        self.set(n.inputs['Height'],v)
        if previous is not None:
            self.set(n.inputs['Normal'],previous)
        return n.outputs[0]
    def texture(self,uv,img,x,y):
        n=self.node('TexImage',img.name,x,y)
        n.image=img
        self.set(n.inputs[0],uv)
        return n.outputs[0]
    def finish(self,colour,rough,normal):
        self.set(self.b.inputs['Base Color'],colour)
        self.set(self.b.inputs['Roughness'],rough)
        self.set(self.b.inputs['Normal'],normal)
        return self.mat


def photograph(item,key):
    import assets
    img=bpy.data.images.load(assets.path(item,key),check_existing=False)
    img.name=PFX+item+' '+key
    img.colorspace_settings.name='Non-Color'
    img.pack()
    return img


def spun(name,color,metal,rough,aniso=.05,bump=.00032,scuffs=None):
    s=Surface(name,color,metal,rough,aniso)
    cloudy=s.noise(s.xyz,6.1,3,-1650,390)
    k=s.remap(cloudy,.29,.71,.80,1.13,-1140,530)
    base_col=s.blend(1.,s.mat.diffuse_color,k,-710,530,'MULTIPLY')
    gloss=s.remap(cloudy,.24,.73,rough-.095,rough+.09,-930,200)
    # Circumferential draw from rolling the metal, cross scuffs only on
    # the exposed clamp and turned faces.
    v=s.vector(s.xyz,(1,1,10.),-2010,-290)
    tool=s.noise(v,12.,3,-1580,-250)
    normal=s.bump(tool,bump,.52,-740,-240)
    if scuffs is not None:
        v=s.vector(s.xyz,(1.3,1.3,1.3),-1990,-722)
        image=s.texture(v,scuffs,-1580,-726)
        image.node.projection='BOX'
        image.node.projection_blend=.27
        wiped=s.remap(image,.056,.254,-.05,.19,-1250,-660)
        gloss=s.op('ADD',gloss,wiped,-490,170)
        normal=s.bump(image,.00022,.48,-380,-277,normal)
        old=s.attr('rub',-1823,925)
        rub=s.op('MULTIPLY',old,cloudy,-851,892)
        base_col=s.blend(rub,base_col,'867058',-288,590)
        gloss=s.op('ADD',gloss,s.op('MULTIPLY',rub,.18,-558,870),-240,134)
    return s.finish(base_col,gloss,normal)


def foil_material(foil):
    s=Surface('Silver jacket','BFBEBC',.891,.292,.24,True)
    # The CC0 gold foil supplies relief only. It is stretched lengthwise
    # over each panel and compressed into the seams.
    uv=s.tc.outputs['UV']
    gather=s.attr('gather',-1990,760)
    panel=s.attr('panel',-1990,1060)
    stress=s.remap(gather,.05,.94,.0014,.0073,-920,-729)
    broad=s.noise(s.xyz,3.7,2,-1620,462)
    pull=s.vector(s.xyz,(1,1,.43),-2080,-226)
    warp=s.noise(pull,9.4,3,-1810,-218,.31)
    crease=s.op('MULTIPLY',warp,.049,-1540,-198)
    stretched=s.vector(uv,(1.,.8,1.),-1970,-565)
    stretched=s.vector(stretched,crease,-1340,-436,'ADD')
    height=s.texture(stretched,foil,-1050,-340)
    tight=s.remap(gather,.03,.98,1.075,.83,-1580,890)
    tone=s.op('MULTIPLY',panel,tight,-1240,998)
    alloy=s.attr('tint',-1952,1300)
    rolled=s.blend(alloy,'A7B4C0','C5B49F',-1291,1266)
    base_col=s.blend(broad,rolled,'D7DAD5',-982,595)
    base_col=s.blend(1.,base_col,tone,-430,623,'MULTIPLY')
    sheen=s.remap(warp,.28,.72,.207,.37,-1270,164)
    rou=s.op('ADD',sheen,s.remap(gather,.01,1.,-.026,.072,-810,260),-488,276)
    dr=s.bump(height,stress,.72,-616,-330)
    # Mid-scale creases are uncorrelated with the broad blankets.
    crimp=s.vector(stretched,(2.69,2.05,1.),-1606,-1028)
    fine=s.texture(crimp,foil,-1320,-1130)
    wrinkle=s.bump(fine,.00126,.53,-685,-1003,dr)
    grain=s.noise(pull,93.,1.4,-1230,-1508)
    normal=s.bump(grain,.000215,.55,-303,-350,wrinkle)
    return s.finish(base_col,rou,normal)


# The same pressure marks follow an engine's inner laps, channels and
# rolled edge. Unroll the five circumferences into one packed data map.
# Coordinates are radians/turn horizontally and *metres* vertically.
# R = oxide colour, G = carbon, B = local polish. A 20 mm trail covers
# 4-6 texels. All fine texture is shaded on the actual surface.
ATLAS_BASE, ATLAS_SPAN = -.3, 2.88
RUNOFF = (28,24,25,23,30)

def temper_map():
    w,h=2560,512
    pixels=np.ones((5,h,w,4),dtype='f')
    u=(np.arange(w,dtype='f')+.5)/w
    z=ATLAS_BASE+ATLAS_SPAN*(np.arange(h,dtype='f')[:,None]+.5)/h
    for i,row in enumerate(pixels):
        seed=np.random.default_rng(SEED+108*(i+1))
        def field(n):
            # Periodic variation along a weld.
            knots=seed.normal(0,1,n)
            return np.interp(u,np.arange(n+1)/n,np.append(knots,knots[0])).astype('f')
        def da(k):
            return (u-k+.5)%1.-.5
        broad=field(24)
        fine=field(172)
        pitch=field(51)
        offset=.008*broad+.003*fine
        height=z+offset
        temp=(.068,.12,.21,.115,.19)[i]+.047*broad+.037*pitch
        oxide=temp+.53*np.exp(-(height/.52)**2)+.244*np.exp(-(height/.084)**2)
        stain=.09+.048*broad+.04*fine+.057*pitch+.16*np.exp(-(height/.128)**2)
        polish=np.zeros_like(height)
        for k,lap in enumerate(INNER):
            # Soot collects in the step. Ahead of it is a much narrower
            # cold edge, then a broad band of heat-affected nickel.
            v=z-lap
            a=field(20)
            b=field(90)
            warping=.009*a+.0027*b+.0019*fine
            width=.073+np.clip(.019*pitch+.012*b,-.031,.055)
            mask=np.exp(-((v+warping+.072)/width)**2)
            oxide+=(.24+.083*a+.047*fine)*mask
            stain+=(.34+.08*a)*np.exp(-((v+.018+.16*warping)/.025)**2)
            stain+=.15*np.exp(-((v-.034+warping)/.045)**2)
            polish+=np.exp(-((v+.045+.37*warping)/.013)**2)*np.clip(.41+.21*b,.04,.92)
            # Small pressure prints of the seam welder. Each traverses
            # the lap on the centre of the part, below its rolled edge.
            strikes=(u*RUNS*.5+.24*k+.13*i)%1.-.5
            shoulder=np.exp(-((strikes/.064)**2))
            q=np.flatnonzero(abs((z-lap).ravel())<.034)
            press=(v[q]-.003-.00094*fine)/.005
            polish[q]+=.8*np.exp(-press**2)*shoulder
            stain[q]+=.142*np.exp(-.45*press**2)*np.exp(-.45*(strikes/.065)**2)
        # Individually drawn carbon tails below the lap immediately
        # upstream. They follow the metal down to the next lip, with a
        # narrow wet-looking centre and an irregular broader shadow.
        for k in range(RUNOFF[i]):
            top=seed.choice((.2,.95,.95,.95,1.52,1.52,2.23))
            if k<6:
                top=(.95,1.52,.95,.95,1.52,.95)[k]
            at=seed.uniform(0.,1.)
            if i==0 and k<6:
                at=(.257,.274,.309,.392,.416,.155)[k]
            length=min(top+.15,seed.uniform(.35,1.53))
            width=seed.uniform(.012,.046)
            dist=da(at)*10.8
            sel=np.flatnonzero(abs(dist)<width*4+.05)
            along=(top-z)/length
            slope=seed.uniform(-.021,.021)
            phase=seed.uniform(0,tau)
            flow=along*slope+.003*np.sin(z*18+phase)+.0015*np.sin(z*47-phase)
            dx=(dist[sel]+flow)/width
            edge=np.clip(1.12-along*.57+.18*np.sin(33*z+phase),.38,1.25)
            smear=np.exp(-(dx/edge)**2)
            decay=np.clip(along*30,0,1)*np.clip(1.-along,0,1)**.7
            streak=decay*(.70*smear+.49*np.exp(-.16*dx**2))
            stain[:,sel]+=seed.uniform(.48,.92)*streak
            oxide[:,sel]-=.25*streak
        # Flame-test marks in broader arcs where the scarf joints
        # overlap. Local azimuth of both pyros is the same on 1–4.
        for k in range(OXIDES[i]):
            ang=seed.random()
            mid=seed.choice((.18,.61,.95,1.42))
            if i==0:
                ang=(.535,.319,.154,.246,.395)[k]
                mid=(.43,.62,.19,1.08,.271)[k]
            dx=da(ang)*10.35
            sel=np.flatnonzero(abs(dx)<1.6)
            mark=np.exp(-((dx[sel]/seed.uniform(.155,.46))**2+
                       ((z-mid+.046*fine[sel])/seed.uniform(.141,.4))**2))
            oxide[:,sel]+=mark*(.47 if k%2 else -.49)
            stain[:,sel]+=mark*(.13 if k%2 else .39)
        for at in ((.035 if i==4 else -.09),(.535 if i==4 else .41)):
            dx=da(at)*10.9
            sel=np.flatnonzero(abs(dx)<.65)
            mark=np.exp(-((dx[sel]/.166)**2+((height[:,sel]-.218)/.165)**2))
            stain[:,sel]+=.63*mark
            oxide[:,sel]-=.36*mark
            polish[:,sel]+=.27*np.exp(-((mark-.576)/.121)**2)
        # A few wide, faint secondary wakes shelter below the joint
        # while narrow, more reflective seams show through the carbon.
        for top in (.95,1.52):
            q=np.flatnonzero((z[:,0]<top-.013)&(z[:,0]>top-.745))
            dr=(top-z[q])/.776
            streak=field(236)
            wake=np.maximum(0.,streak-.66)
            stain[q]+=.22*wake*(1.-dr)**1.8
            phase=(u*RUNS)%1.
            seam=np.exp(-((phase-.075)/.071)**2)
            polish[q]+=.38*seam*(1.-dr)*np.maximum(0.,-streak+.067)
        # Negative z wraps up the outside. A cooler roll, interrupted
        # polish below the clamp and occasional fingers of carbon.
        outer=z<0
        rise=-z+.55*offset
        skin=.64+.115*pitch+.045*fine+.088*broad-.39*np.exp(-((rise-.038)/.025)**2)
        dirt=.074+.24*np.exp(-((rise-.048)/.017)**2)+.028*fine
        for at in seed.random(17):
            dx=da(at)*11.7
            sel=np.flatnonzero(abs(dx)<.82)
            d=dx[sel]/seed.uniform(.041,.184)
            reach=seed.uniform(.064,.23)
            dirt[:,sel]+=.46*np.exp(-d**2-(rise[:,sel]/reach)**2)
        oxide=np.where(outer,skin,oxide)
        rubbed=np.exp(-((rise-.098)/.035)**2)*np.clip(.17+.21*broad+.095*fine,0,.64)
        clamp_marks(i+1,-z,dirt,rubbed,u)
        polish=np.where(outer,rubbed,polish)
        stain=np.where(outer,dirt,stain)
        row[:,:,0]=np.clip(oxide,0,1)
        row[:,:,1]=np.clip(stain,0,.94)
        row[:,:,2]=np.clip(polish,0,1)
    img=bpy.data.images.new(PFX+'Heat marks',width=w,height=h*5,alpha=False,is_data=True)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(pixels.ravel())
    img.update()
    img.pack()
    return img


def register(me,e,outside=False):
    """Use split UVs on the periodic boundary and through each overlap."""
    data=np.empty(3*len(me.vertices),'f')
    me.vertices.foreach_get('co',data)
    x,y,z=data.reshape(-1,3).T
    a=(np.arctan2(y,x)/tau)%1.
    h=(-z if outside else z)
    v=np.clip((h-ATLAS_BASE)/ATLAS_SPAN,.01,.99)
    uv=me.uv_layers.new(name=PFX+'Unroll')
    loop=np.empty(len(me.loops),np.int32)
    me.loops.foreach_get('vertex_index',loop)
    out=np.stack((a[loop],(v[loop]+e.i-1)*.2),axis=1)
    starts=np.empty(len(me.polygons),np.int32)
    me.polygons.foreach_get('loop_start',starts)
    col=out[:,0]
    split=np.maximum.reduceat(col,starts)-np.minimum.reduceat(col,starts)>.5
    col[(col<.5)&np.repeat(split,np.diff(np.append(starts,len(col))))]+=1
    uv.data.foreach_set('uv',out.ravel())


def scale_colours(s,img):
    mapping=s.texture(s.tc.outputs['UV'],img,-2190,1815)
    sep=s.node('SeparateColor','Temper / deposits / rub',-1790,1800)
    s.set(sep.inputs[0],mapping)
    return sep.outputs[:3]


def temper(s,value):
    n=s.node('ValToRGB','Heat colours on nickel',-950,1490)
    r=n.color_ramp
    marks=((0,'434649'),(.25,'3B4350'),(.415,'354260'),(.569,'534257'),
           (.76,'635755'),(.93,'776047'),(1,'887459'))
    for j,(p,col) in enumerate(marks):
        stop=r.elements[j] if j<2 else r.elements.new(p)
        stop.position=p
        stop.color=shared._rgba(col)
    s.set(n.inputs[0],value)
    return n.outputs[0]


def liner_material(img):
    s=Surface('Smoked liner','393734',.66,.41,.43,True)
    sheet=s.attr('draw',-1970,1070)
    valley=s.attr('braze',-1760,190)
    hot,carbon,abraded=scale_colours(s,img)
    # Longitudinal drawn texture, with deposits cut by narrower lines of
    # erosion. Vary the tube stock independently from its oxide film.
    vec=s.vector(s.xyz,(1.,1.,.23),-2200,-398)
    trail=s.noise(vec,16.4,4.,-1884,-580,.13)
    stipple=s.noise(s.xyz,38.,2.,-1479,-928)
    score=s.noise(vec,88.,2.,-1612,-1308,.18)
    speck=s.remap(stipple,.28,.71,-.104,.087,-1680,1360)
    film=s.op('ADD',hot,speck,-1420,1510)
    colour=temper(s,film)
    deposit=s.op('ADD',carbon,s.remap(trail,.264,.725,.202,-.17,-1700,820),-1410,968)
    # Carbon sits on top of the oxide and kills its specular reflection.
    shade=s.remap(trail,.27,.74,.403,1.057,-1470,711)
    stock=s.op('MULTIPLY',sheet,shade,-1140,843)
    col=s.blend(1.,colour,stock,-805,988,'MULTIPLY')
    col=s.blend(deposit,col,'171819',-591,966)
    s.set(s.b.inputs['Metallic'],s.remap(deposit,.06,.92,.705,.275,-265,1334))
    gap=s.remap(valley,.44,.975,0,.85,-1250,540)
    col=s.blend(gap,col,'141414',-370,675)
    # The silver of the unfinished braze is only exposed on the raised
    # shoulders. Leave small interrupted highlights on the rolled edge.
    flank=s.remap(valley,.13,.52,0.,1.,-1466,250)
    shadow=s.remap(valley,.55,.91,1.,0.,-1412,33)
    ridge=s.op('MULTIPLY',flank,shadow,-1150,198)
    etch=s.remap(score,.30,.713,.034,1.,-1250,-1021)
    seam=s.op('MULTIPLY',ridge,etch,-933,-934)
    crest=s.op('ADD',seam,abraded,-709,-782)
    col=s.blend(s.op('MULTIPLY',crest,.43,-669,427),col,'736E67',-225,351)
    c=s.remap(score,.275,.708,.599,1.358,-1100,-1446)
    col=s.blend(1.,col,c,-260,1000,'MULTIPLY')
    rough=s.remap(trail,.26,.73,.465,.278,-1040,-338)
    rough=s.op('ADD',rough,s.op('MULTIPLY',deposit,.213,-907,-71),-701,-9)
    rou=s.op('SUBTRACT',rough,s.op('MULTIPLY',crest,.127,-773,-1305),-531,126)
    streak=s.bump(trail,.00106,.64,-934,-682)
    micro=s.bump(stipple,.00057,.64,-606,-482,streak)
    grain=s.bump(score,.00074,.71,-289,-578,micro)
    return s.finish(col,rou,grain)


def shingle_material(img):
    s=Surface('Liner shingle','48474A',.69,.39,.48)
    hot,dirt,polish=scale_colours(s,img)
    v=s.vector(s.xyz,(1.,1.,8.),-1990,-532)
    mill=s.noise(v,10,3,-1510,-541)
    cut=s.noise(s.xyz,45.,2.,-1417,289)
    grade=s.remap(cut,.27,.73,-.14,.12,-1555,1210)
    col=temper(s,s.op('ADD',hot,grade,-1247,1372))
    lifted=s.remap(mill,.31,.71,.21,.954,-1333,774)
    base=s.blend(1.,col,lifted,-903,752,'MULTIPLY')
    stain=s.op('MULTIPLY',dirt,.84,-961,1050)
    base=s.blend(stain,base,'1B1C1D',-495,866)
    braze=s.remap(mill,.35,.68,.44,.29,-880,-246)
    rou=s.op('ADD',braze,s.op('MULTIPLY',stain,.217,-721,333),-435,224)
    nickel=s.blend(s.op('MULTIPLY',polish,.274,-708,1287),base,'9A9085',-271,769)
    wheel=s.bump(mill,.00054,.63,-600,-388)
    return s.finish(nickel,rou,s.bump(s.op('SUBTRACT',1.,polish,-953,-836),.00096,.64,-361,-315,wheel))


def duct_lagging(photograph):
    s=Surface('Insulated elbow','ADA9A2',.73,.387,.08,True)
    vec=s.vector(s.xyz,(1.19,1.19,1.42),-2090,-370)
    height=s.texture(vec,photograph,-1310,-480)
    height.node.projection='BOX'
    height.node.projection_blend=.28
    pressed=s.noise(s.xyz,8.,3,-1740,231)
    weft=s.noise(vec,69.,2,-1480,-930)
    colour=s.blend(pressed,'918D83','BDBCB6',-850,427)
    gloss=s.remap(pressed,.22,.77,.268,.466,-680,87)
    rag=s.bump(height,.0083,.67,-827,-458)
    normal=s.bump(weft,.00037,.56,-328,-368,rag)
    return s.finish(colour,gloss,normal)


def pressed_foil(foil):
    """Folded-down tapes take a softer sheen than a drawn steel strap.
    Keep their small-scale wrinkles much shallower than the insulation."""
    s=Surface('Dressed foil','B4B2AD',.837,.31,.14)
    vec=s.vector(s.xyz,(2.78,2.78,1.74),-1840,-491)
    cloth=s.texture(vec,foil,-1440,-518)
    cloth.node.projection='BOX'
    cloth.node.projection_blend=.32
    wiped=s.noise(s.xyz,13.,2.2,-1700,260)
    grain=s.noise(s.xyz,109.,1.7,-1210,-1004)
    tone=s.blend(wiped,'94918D','DBDAD5',-805,506)
    rough=s.remap(wiped,.21,.69,.237,.372,-813,148)
    low=s.bump(cloth,.0031,.64,-817,-416)
    high=s.bump(grain,.00018,.47,-459,-555,low)
    return s.finish(tone,rough,high)


def seat(e,j):
    # The corrosion halo is centred on the same seat as the washer.
    rng=Random(SEED+1513*e.i+j*435)
    return ((j+.5)*tau/LOWER_STUDS+rng.uniform(-.00115,.00115),
            .105+rng.uniform(-.00142,.00142))


def clamp_marks(i,rise,dirt,rubbed,u):
    # Localised dark crescents round swaged washers, shaped and
    # burnished by a socket. A few water paths lead off the lower band.
    rng=Random(SEED+i*61)
    pitch=tau/LOWER_STUDS
    for j in range(LOWER_STUDS):
        a=(j+.5)*pitch
        mask=np.flatnonzero(abs(u-a/tau)<.00319)
        x=(u[mask]-a/tau)*11.92
        d=np.sqrt(x*x+(rise-.105)**2)
        dark=rng.uniform(.25,.53) if rng.random()<.43 else .08
        dirt[:,mask]+=dark*np.exp(-((d-.015)/.008)**2)
        brighter=rng.uniform(.28,.79) if rng.random()<.22 else 0.
        rubbed[:,mask]+=brighter*np.exp(-((d-.021)/.004)**2)
        if rng.random()<.17:
            t=np.clip((.105-rise)/rng.uniform(.036,.112),0.,1.)
            trail=np.exp(-((x+.006*t)/rng.uniform(.005,.013))**2)
            dirt[:,mask]+=rng.uniform(.11,.33)*trail*(1.-t)*(t>0.)

def burn(ob,e):
    # Local custom data only. The pads and hot exit change after
    # turbine gas reaches *this* bell, even if sampled out of order.
    key=PFX+'wash'
    start=base.GLOW[e.i-1]
    def factor(f):
        d=max(0.,min(1.,(base.T(f)-start)/1.43))
        return d*d*(3.-2.*d)
    ob[key]=float(factor(1))
    if factor(-2)!=factor(base.N+2):
        for f in range(-2,base.N+5,2):
            ob[key]=float(factor(f))
            ob.keyframe_insert(data_path='["'+key+'"]',frame=f,group=PFX+'Temperature')
        ob.animation_data.action.name=ob.name+' Heat tint'


def load_factor(s):
    a=s.node('Attribute','Carbon wash',-2090,1190)
    a.attribute_type='OBJECT'
    a.attribute_name=PFX+'wash'
    return a.outputs['Fac']


def rolled_material(img,scuffs,name,tint,gloss,react):
    s=Surface(name,tint,.837,gloss,.38)
    heat,soot,rub=scale_colours(s,img)
    power=load_factor(s)
    grain=s.vector(s.xyz,(1,1,11.9),-2110,-713)
    tool=s.noise(grain,13.8,2.,-1677,-673)
    stain=s.noise(s.xyz,7.5,2.,-1700,683)
    d=s.remap(stain,.24,.74,-.15,.175,-1414,1294)
    grade=temper(s,s.op('ADD',heat,d,-1216,1565))
    # Oxide in narrow bands of violet, straw and steel blue.
    tinting=s.remap(power,0.,1.,.42*react,.736*react,-1312,913)
    body=s.blend(tinting,s.mat.diffuse_color,grade,-924,916)
    k=s.remap(stain,.24,.73,.668,1.106,-1351,530)
    body=s.blend(1.,body,k,-680,766,'MULTIPLY')
    # Fine circumferential tool marks with scattered coarser scuffing.
    v=s.vector(s.xyz,(1.3,1.3,1.3),-1990,-200)
    image=s.texture(v,scuffs,-1580,-196)
    image.node.projection='BOX'
    image.node.projection_blend=.27
    wiped=s.remap(image,.052,.275,-.065,.196,-1102,-88)
    bruise=s.attr('rub',-1920,478)
    film=s.op('MULTIPLY',bruise,s.remap(stain,.28,.74,.28,.98,-1424,376),-1013,498)
    body=s.blend(film,body,'765F4E',-520,919)
    scale=s.remap(power,0.,1.,.965*react,1.84*react,-1195,1138)
    grime=s.op('MULTIPLY',soot,scale,-765,1098)
    shade=s.blend(grime,body,'292624',-344,1080)
    exposed=s.op('MULTIPLY',rub,s.remap(tool,.24,.77,.16,.92,-960,-695),-713,-654)
    shade=s.blend(exposed,shade,'C8C1B5',-274,754)
    rough=s.op('ADD',s.remap(stain,.26,.74,gloss-.078,gloss+.071,-1233,71),wiped,-892,200)
    distress=s.op('ADD',grime,film,-607,421)
    rough=s.op('ADD',rough,s.op('MULTIPLY',distress,.151,-613,155),-434,175)
    rough=s.op('SUBTRACT',rough,s.op('MULTIPLY',exposed,.145,-536,-88),-253,134)
    normal=s.bump(tool,.00042,.62,-944,-505)
    normal=s.bump(image,.00027,.55,-604,-358,normal)
    if name=='Rolled stock':
        # On the strap under the cold feed elbow a patch of beaded
        # condensate breaks up the reflection of the sky. It dries on
        # pressurisation. The actual shed pieces belong to LIFE.
        wet=s.attr('cold',-1860,2329)
        fleck=s.noise(s.xyz,59.,3,-1761,1921)
        breakup=s.remap(fleck,.383,.642,0.,1.,-1492,2050)
        local=s.op('MULTIPLY',wet,breakup,-1222,2072)
        cold=s.op('MULTIPLY',local,s.op('SUBTRACT',1.,power,-1289,1735),-1053,1885)
        k=s.op('MULTIPLY',cold,.58,-872,1812)
        shade=s.blend(k,shade,'C6CDD0',-446,1660)
        rough=s.op('ADD',rough,s.op('MULTIPLY',cold,.29,-560,-193),-281,-122)
        normal=s.bump(cold,.00086,.637,-295,-577,normal)
    return s.finish(shade,rough,normal)


def metals():
    brushed=photograph('acg_metal007','rough')
    foil=photograph('acg_foil002','disp')
    img=temper_map()
    return dict(foil=foil_material(foil),lagging=duct_lagging(foil),carbon=liner_material(img),
       liner=shingle_material(img),
       land=rolled_material(img,brushed,'Rolled stock','C0BFB6',.315,1.),
       roll=rolled_material(img,brushed,'Lip sheen','D2CEC3',.249,.51),
       belt=rolled_material(img,brushed,'Lower straps','979794',.337,.794),
       welt=spun('Folded seam','969590',.72,.36,.19,.00088),
       back=spun('Blackened nickel','443D37',.7,.4,.23),
       steel=spun('Spun steel','BEBCB6',.85,.3,.34,.00028,brushed),
       satin=spun('Clamp spring','858581',.72,.34,.31,.00025,brushed),
       edge=spun('Burnished roll','D4D0C8',.89,.25,.43,.00024,brushed),
       seat=spun('Inconel','80766C',.78,.32,.31,.00031,brushed),
       void=spun('Recess','1C1B1A',.17,.67),
       mica=spun('Insulator','CBC0A8',.22,.42),
       patch=pressed_foil(foil))


class Assembly:
    def __init__(self, i, collection, materials, linked):
        self.i=i
        self.root=base.BELLS[i]
        self.c=collection
        self.m=materials
        self.link=linked
        self.parts=defaultdict(list)
        for ob in self.root.children:
            self.parts[ob['shared_name'].split('.')[1]].append(ob)
        for parts in self.parts.values():
            parts.sort(key=lambda o:o.name)
        self.n=RIM_SEGMENTS[i-1]
        self.rng=Random(SEED+i*311)
        # The original shared igniters emit at exactly these bearings, in
        # stage coordinates. The outboard roots have a local radial axis.
        self.ports=tuple((.5*(i-1)+.07+k)*pi-self.root.rotation_euler.z for k in (0,1))

    def make(self,name,data=None,loc=(0,0,0),ang=0):
        ob=bpy.data.objects.new(PFX+name,data)
        self.c.objects.link(ob)
        ob.parent=self.root
        ob.location=loc
        ob.rotation_euler.z=ang
        return ob

    def solid(self,name,batch,loc=(0,0,0),ang=0,bevel=0,repeat=False):
        if name in self.link:
            return self.make(name,self.link[name],loc,ang)
        ob=self.make(name,bpy.data.meshes.new(PFX+name),loc,ang)
        me=set_mesh(ob,batch.v,batch.f,[self.m[k] for k in batch.keys],batch.slot,False)
        me.polygons.foreach_set('use_smooth',batch.smooth)
        if bevel:
            b=ob.modifiers.new(PFX+'Edge roll','BEVEL')
            b.limit_method='ANGLE'
            b.angle_limit=.59
            b.width=bevel
            b.segments=1
            b.harden_normals=True
        if repeat:
            self.link[name]=me
        return ob


class Batch:
    """Small turned and stamped parts batched by mechanical group."""
    def __init__(self):
        self.v,self.f,self.keys,self.slot,self.smooth=[],[],[],[],[]
    def face(self,face,key,smooth=False):
        if key not in self.keys:
            self.keys.append(key)
        self.f.append(face)
        self.slot.append(self.keys.index(key))
        self.smooth.append(smooth)
    def box(self,a,r,y,z,dr,dy,dz,mat,tilt=0):
        o=len(self.v)
        for zz in (-dz*.5,dz*.5):
            for dx,yy in ((-1,-1),(1,-1),(1,1),(-1,1)):
                u,v=dx*dr*.5,yy*dy*.5
                self.v.append(pos(a,r+u,z+zz*cos(tilt)+v*sin(tilt),y+v*cos(tilt)-zz*sin(tilt)))
        self.face((o+3,o+2,o+1,o),mat)
        self.face((o+4,o+5,o+6,o+7),mat)
        for j in range(4):
            b,c=o+j,o+(j+1)%4
            self.face((b,c,c+4,b+4),mat)
    def plate(self,a,r,z,depth,width,height,material,corner):
        """Spliced corners and a bright milled shoulder on a gland plate."""
        n=8
        o=len(self.v)
        lip=min(.00165,depth*.31)
        for x,trim in ((-depth*.5,0),(depth*.5-lip,0),(depth*.5,lip)):
            y=width*.5-trim
            h=height*.5-trim
            cut=corner-.5*trim
            for u,v in ((-y+cut,-h),(y-cut,-h),(y,-h+cut),(y,h-cut),
                        (y-cut,h),(-y+cut,h),(-y,h-cut),(-y,-h+cut)):
                self.v.append(pos(a,r+x,z+v,u))
        self.face(tuple(reversed(range(o,o+n))),material)
        for k,face in enumerate(strip(n,3)):
            self.face(tuple(o+idx for idx in face),material if k<n else 'steel')
        self.face(tuple(range(o+2*n,o+3*n)),material)
    def tube(self,p,q,r,mat,n=10,r2=None,cap=True,twist=0):
        a,b=Vector(p),Vector(q)
        d=(b-a).normalized()
        u=d.orthogonal().normalized()
        v=d.cross(u)
        o=len(self.v)
        for h,rad_ in ((a,r),(b,r if r2 is None else r2)):
            for i in range(n):
                t=twist+i*tau/n
                self.v.append(tuple(h+(u*cos(t)+v*sin(t))*rad_))
        for i in range(n):
            u,v=o+i,o+(i+1)%n
            self.face((u,v,v+n,u+n),mat,n>7)
        if cap:
            self.face(tuple(reversed(range(o,o+n))),mat)
            self.face(tuple(range(o+n,o+2*n)),mat)


def inner_wall(e):
    ob=e.parts['Carbon'][0]
    n=RUNS*4
    # The grain of the drawn tubes carries on through the shingled
    # extension, with a much shallower profile on the last two courses.
    h=[CASE_SEAT,3.88,3.66,3.54,3.40,3.18,2.85,2.48,2.05,1.8,1.54,1.18,.96,.74,.34,.18,.044,.018]
    relief=(0.,.00218,.00271,.00213)
    rng=Random(SEED+409*e.i)
    # Small die-to-die differences. Neighbouring panels are sometimes
    # cut from the same sheet. Keep their faint common mill tone.
    stock=[rng.uniform(.875,1.117) for k in range(16)]
    wt=[rng.uniform(.768,1.21)*stock[k//10] for k in range(RUNS)]
    slack=[rng.uniform(.64,1.063) for k in range(RUNS)]
    spacing=[rng.uniform(-.024,.024) for k in range(RUNS)]
    vv=[]
    draw,braze=[],[]
    for j,z in enumerate(h):
        for k in range(n):
            idx=k//4
            t=(0,.087,.485,.917)[k%4]
            a=(idx+t+spacing[idx]*(1.-t)+spacing[(idx+1)%RUNS]*t)*tau/RUNS
            # The braze runs out into the smooth rolled exit.
            depth=min(1.,.324+z*.401,max(0,4.38-z))*min(1.,(z-.012)/.033)
            r=bore(z)-relief[k%4]*depth*slack[k//4]
            vv.append(pos(a,r,z))
            draw.append(wt[k//4] if k%4 else .5*(wt[k//4]+wt[k//4-1]))
            braze.append(1. if k%4==0 else 0.)
    # The high chamber, visible only as a small circle in S2, continues
    # with one segment per channel. Split the transition in the band.
    n0=RUNS
    stop=8
    junction=stop*n0
    keep=list(range(0,stop*n,4))+list(range(stop*n,len(vv)))
    ff=strip(n0,stop)
    for k in range(n0):
        top=junction-n0+k
        nxt=junction-n0+(k+1)%n0
        bottom=junction+4*k
        ff.extend(((top,nxt,bottom+2),(top,bottom+2,bottom+1),(top,bottom+1,bottom),
                   (nxt,bottom+3,bottom+2),(nxt,junction+((4*k+4)%n),bottom+3)))
    ff.extend(tuple(i+junction for i in face) for face in strip(n,len(h)-stop))
    me=set_mesh(ob,[vv[k] for k in keep],ff,[e.m['carbon']])
    for ed in me.edges:
        a,b=ed.vertices
        if a>=junction and b>=junction and a%4==0 and b%4==0:
            ed.use_edge_sharp=True
    register(me,e)
    attr(me,'draw',[draw[k] for k in keep])
    attr(me,'braze',[braze[k] if k>=stop*n else 0. for k in keep])
    chamber=e.parts['Chamber'][0].data
    for v in chamber.vertices[:224]:
        z=v.co.z
        r=bore(z)+.021
        v.co.xy*=r/v.co.xy.length
        if z<.02:
            v.co.z=.026
    for v in chamber.vertices[-112:]:
        v.co.z=CASE_SEAT
        v.co.xy*=rad(CASE_SEAT)/v.co.xy.length
    chamber.update()


def lip(e):
    ob=e.parts['Channel'][0]
    # Continuous, rolled over and then back into the skirt. Narrow matte
    # tool lands break the reflection on the underside of the turned rim.
    profile=[(.035,bore(.035)+.001),(.007,R-.0012),(.0015,R-.0006),(0,R),
        (0,R+.025),(.0015,R+.028),(.0015,R+.031),(0,R+.033),
        (.003,R+.041),(.009,R+.045),(.035,R+.047),(.052,R+.064),
        (.069,R+.068),(.074,R+.035),(.032,R+.017)]
    # Preserve the original panel tailoring random stream.
    for k in e.rng.sample(range((256,160,160,160,160)[e.i-1]),NICKS[e.i-1]):
        e.rng.uniform(.0006,.0019)
    rng=Random(SEED+383*e.i)
    # Handling nicks are cut into the outside shoulder only. Three
    # extra sections over a 10–27 mm arc trace a broken bright bevel.
    count=(12,8,8,9,10)[e.i-1]
    seats=set(rng.sample(range(e.n),count))
    if e.i==1:
        seats={13,32,51,76,143,199,216,224,225,241,255,271}
    step=tau/e.n
    positions=[]
    for k in range(e.n):
        positions.append((k*step,0))
        if k in seats:
            angle=(k+.5)*step
            w=rng.uniform(.003,.0071)
            positions.extend([(angle-w,0.),(angle+rng.uniform(-.32,.32)*w,rng.uniform(.0014,.0038)),
                              (angle+w,0.)])
    vv=[]
    n=len(positions)
    control=(0,0,0,0,0,0,.12,.37,.95,1.,.058,0,0,0,0)
    label=(2,0,0,1,2,3,0,1,0,2,1,2,3,3)
    slots=[]
    for j,(z,r) in enumerate(profile):
        for k,(a,d) in enumerate(positions):
            cut=control[j]*d
            # A shallow diagonal pick across the turned edge.
            shear=.00077*(j-8)*sin(19*a) if 6<=j<=9 and d else 0.
            vv.append(pos(a+shear,r-.8*cut,z+cut*(.68 if j<9 else .32)))
            if j<len(label):
                mark=label[j]
                if j==8 and d:
                    mark=4
                elif j==7 and positions[(k+1)%n][1]:
                    mark=0
                slots.append(mark)
    me=set_mesh(ob,vv,strip(n,len(profile)),[e.m[k] for k in ('roll','land','seat','back','edge')],slots)
    for edge in me.edges:
        j=edge.vertices[0]//n
        if j in (3,4,5,6,7,10,12) and edge.vertices[1]//n==j:
            edge.use_edge_sharp=True
    register(me,e,True)
    burn(ob,e)
    me.update()


def straps(e):
    # Keep the stations and meshes of the delivered twelve straps.
    parts=sorted(e.parts['Strake'],key=lambda o:sum(v.co.z for v in o.data.vertices)/len(o.data.vertices))
    for ob,h in zip(parts,sorted(OUTER+INNER)):
        if h in INNER:
            # The rolled edge picks up a thin bright line. Slight offsets
            # in the lap and the darker scarf break its reflection.
            top,roll=((.023,.005),(.014,.003),(.021,.0035),(.008,.004))[INNER.index(h)]
            profile=[(h+top+.007,bore(h+top+.007)+.006),(h+top,bore(h+top)-.004),
                (h-.014+roll,bore(h-.014+roll)-.008),(h-.014,bore(h-.014)-.009),
                (h-.014-roll,bore(h-.014-roll)-.008),(h-.022,bore(h-.022)+.003)]
            n=e.n if e.i==1 else (112 if h<1.1 else 96)
            if e.i==1 and h<1.:
                n=NEAR_LAP_SEGMENTS
            me=turned(ob,profile,n,[e.m[k] for k in ('back','seat','liner','steel')],
                [0,2,0,1,0],(1,2,3,4))
            rng=Random(SEED+e.i*29+int(h*25))
            sector=n//16
            for k in range(n):
                a=k*tau/n
                overlap=((k+int(h*18))%sector)/sector
                wave=.00095*sin(a*4+.5*e.i)+rng.uniform(-.000125,.000125)
                lap=.00068*(overlap-.5)
                for j in range(len(profile)):
                    v=me.vertices[k+n*j]
                    v.co.z+=wave+lap
                    v.co.xy*=1.-lap*.38
                if overlap==0. and k%3==0:
                    me.polygons[k+n*3].material_index=2
            register(me,e)
            me.update()
        else:
            r=rad(h)+.089
            profile=[(h-.031,r-.044),(h-.031,r-.01),(h-.026,r),(h+.021,r),
                     (h+.028,r-.007),(h+.029,r-.058)]
            if h==.09:
                profile[-3:]=[(h+.031,r),(h+.035,r-.005),(h+.036,r-.049)]
            n=e.n if h<.25 else (112 if h<1.91 else 80)
            keys=('belt','land','roll','seat') if h<.25 else ('satin','steel','edge','seat')
            me=turned(ob,profile,n,[e.m[k] for k in keys],
                [3,2,1 if h in (.09,1.62) else 0,2,3],(1,2,3,4))
            if h<.25:
                register(me,e,True)
                burn(ob,e)
            if h==.09:
                rng=Random(SEED+1981*e.i)
                # Burnishing from the tightening tool creeps into the
                # edge of the contact, not across the whole band.
                spots=[(rng.uniform(0,tau),rng.uniform(.03,.095)) for _ in range(TARNISH[e.i-1])]
                if e.i==1:
                    spots=[(-1.383,.068),(-1.825,.042),(-.951,.026)]
                if e.i==5:
                    spots=[(.622,.069),(.114,.039)]
                wear=[max(exp(-(((k*tau/n-a+pi)%tau-pi)/w)**2) for a,w in spots) for k in range(n)]
                attr(me,'rub',[weight*v for weight in (.04,.14,.29,1.,.88,.16) for v in wear])
                # Below the two observed LIFE plumbing sources on #1.
                knots=((-pi/2,.057),(-116*pi/180,.035)) if e.i==1 else ()
                wet=[sum(exp(-(((k*tau/n-a+pi)%tau-pi)/w)**2) for a,w in knots) for k in range(n)]
                attr(me,'cold',[v*f for f in (.0,.095,.31,.86,.945,.14) for v in wet])


def sockets(e):
    """Fit the opposite extension pyros to the delivered SPARK tablets.

    The pressed flare opens out *from* the charge at the lining. Behind
    it, a mica break insulates the retainer from a three-lug socket.
    Registration and a straight path out of the hot face are essential.
    """
    if 'Extension socket' in e.link:
        for a in e.ports:
            e.make('Extension socket',e.link['Extension socket'],ang=a)
        return
    b=Batch()
    p=Vector((PORT_RADIUS,0,PORT_HEIGHT))
    axis=Vector((PORT_RADIUS,0,.49)).normalized()
    u=Vector((0,1,0))
    v=axis.cross(u)
    def roll(stations,materials,n):
        o=len(b.v)
        for z,r in stations:
            for k in range(n):
                t=k*tau/n
                b.v.append(tuple(p+axis*(z+min(z,0.)*.168)+(u*cos(t)+v*sin(t))*r))
        for i,face in enumerate(strip(n,len(stations))):
            b.face(tuple(q+o for q in face),materials[i//n],True)
    # Flash hole clears the 30 mm tablet. The burn-resistant flare
    # terminates in a turned-back hem. Split the rolled profile into
    # courses at the two hard shoulders to preserve its bright end.
    roll([(.029,.017),(.002,.0175),(-.007,.02),(-.056,.051),
          (-.060,.0525),(-.061,.055),(-.06,.058),(-.057,.059),(-.053,.059)],
         ('void','seat','back','seat','steel','edge','steel','back'),28)
    roll([(-.053,.059),(-.05,.056),(-.05,.054),(-.044,.053),(-.024,.042),
          (-.023,.048),(-.019,.048),(-.016,.044),(-.008,.044)],
         ('satin','back','seat','steel','seat','satin','back','mica'),24)
    roll([(-.009,.044),(-.009,.051),(-.006,.055),(.004,.055),(.005,.063),
           (.011,.064),(.014,.058)],
         ('back','edge','seat','satin','back','seat'),24)
    # Slightly raked by the taper of the extension. Mill a pad that
    # follows this taper and the hoop, rather than bury the shoulders.
    n=32
    o=len(b.v)
    for depth,rr in ((.024,.059),(.002,.059),(.002,.079),(.005,.085),(.015,.087),(.052,.087)):
        for k in range(n):
            t=k*tau/n
            r=rr*(1.+.049*cos(3*t+.37))
            b.v.append(tuple(p+axis*depth+(u*cos(t)+v*sin(t))*r))
    for j,f in enumerate(strip(n,6)):
        b.face(tuple(x+o for x in f),('void','satin','steel','back','seat')[j//n],j//n!=1)
    for k in range(3):
        t=k*tau/3-.119
        at=p+.074*(u*cos(t)+v*sin(t))
        b.tube(at-.002*axis,at+.006*axis,.0114,'seat',12)
        b.tube(at-.009*axis,at-.001*axis,.0093,'steel',6,twist=k*.37+.25)
        b.tube(at-.0095*axis,at-.009*axis,.0048,'back',6,twist=k*.37+.26)
    for a in e.ports:
        e.solid('Extension socket',b,ang=a,repeat=True)


# Keep the tessellation near the attachment points on the east side.
# Small angular intervals at seams let a gathered pocket fold back on
# itself. The smooth spans between seams need far fewer samples.
GORES_NEAR = {1:(9,10,11,12,13,14), 2:(7,8,9,10,11), 5:(13,14,15,0,1,2)}
SAMPLES = {1:(25,9),2:(14,6),3:(7,7),4:(7,7),5:(20,10)}
GATHERED = {1:(10,11,12,13,14), 2:(8,10), 5:(14,15,0,1,2)}
def tailor(i):
    knots=[]
    for j in range(GORES):
        count=SAMPLES[i][0 if j in GORES_NEAR.get(i,()) else 1]
        p=np.arange(count)/count
        k=.585 if count>=14 else .125
        knots.append(j+p-k*np.sin(tau*p)/tau)
    return np.concatenate(knots)


def draw_in(engine,a,rr,zz):
    """Fine slack pleats between the pressed welt and the draw strap.
    A short hollow and a curling shoulder run away from each pinch.
    Anchor the first and last row *under* the steel.
    """
    relief=np.zeros((len(rr),a.size))
    rng=Random(SEED+201*engine)
    for gore in GATHERED.get(engine,()):
        dx=rr*((a-gore*tau/GORES+pi)%tau-pi)
        for side in (-1,1):
            # Most pressure is near the hem. A few tears in the
            # reflection run up and out into the open foil.
            count=rng.choice((1,1,2,2,3))
            for k in range(count):
                start=.207+rng.uniform(-.017,.053)+.02*k
                amp=rng.uniform(.005,.013)
                width=rng.uniform(.017,.042)
                height=rng.uniform(.119,.343)
                slope=rng.uniform(.147,.671)
                bend=rng.uniform(-.43,.38)
                t=zz-start
                along=dx*side
                r=(along-.016-k*.031-slope*t-bend*t*t)/width
                edge=np.clip((zz-.211)/.045,0,1)
                pull=np.exp(-((t-.039)/height)**2-(along/.31)**2)
                relief+=edge*amp*pull*(.79*np.exp(-(r-1.18)**2)-np.exp(-r*r))
            for k in range(4):
                # Lightly crushed along the taped longitudinal hem.
                h=rng.uniform(.275,1.237)
                length=rng.uniform(.057,.21)
                gage=rng.uniform(.024,.054)
                r=(zz-h-dx*rng.uniform(-1.,1.)+.677*dx*dx)/gage
                grip=np.exp(-((dx-.023*side)/length)**2)
                relief+=rng.uniform(.002,.009)*grip*(np.exp(-r*r)-.81*np.exp(-(r+1.23)**2))
    return relief*np.clip((zz-.21)/.036,0,1)*np.clip((1.427-zz)/.058,0,1)


def hems(e,q):
    """Rolled foil selvage on the handled seams. The inner edge
    disappears under the piping. The cut edge is folded back and
    dressed into the blanket, with intermittent flat crimp marks.
    """
    b=Batch()
    rng=Random(SEED+18*e.i)
    seams=GATHERED.get(e.i,())
    if not seams:
        return
    for j in seams:
        side=rng.choice((-1,1))
        centre=j*tau/GORES
        width=rng.uniform(.039,.069)
        last=rng.uniform(.54,1.26)
        if e.i==1 and j==12:
            last=.334
            side=-1
        steps=int((last-.18)/.027)
        stroke=rng.randint(2,4)
        for k,z in enumerate(np.linspace(.191,last,steps+1)):
            start=len(b.v)
            ratio=k/steps
            off=rng.uniform(-.0014,.0014)+.00265*sin(27*z+j)
            w=width+.0029*sin(34*z+j)
            dip=(k+stroke)%6==0
            for t,d in ((0.,.001),(.23,.006),(.68,.005),(.93,.0044),(1.,-.0021)):
                a=centre+side*(w*t+off)/(rad(z)+.061)
                h=z+.008*t*ratio**7
                rad0=q.surface(a,h)
                d+=rng.uniform(-.0011,.0011)
                d-=.0024*dip
                if k==steps:
                    d=-.002
                b.v.append(pos(a,rad0+d,h))
            if k:
                for l in range(4):
                    m='welt' if l==0 else ('satin' if dip and l==2 else 'patch')
                    u=start+l
                    b.face((u-5,u-4,u+1,u)[::side],m,True)
    e.solid('Pressed selvage',b)


# The jacket is tailored to the diameter at each station. A welt presses a
# valley between adjacent gores, while the two restrained ends lift into
# shorter, diagonal creases. All the things sewn onto it use this same mesh.
class Quilt:
    def __init__(self,e):
        self.e=e
        rng=e.rng
        i=e.i-1
        self.theta=tailor(e.i)*tau/GORES
        self.n=n=len(self.theta)
        self.z=z=np.concatenate((np.linspace(.065,.21,6),np.linspace(.233,1.42,42),
               np.linspace(1.445,1.98,15),np.linspace(2.05,3.18,15),np.linspace(3.27,4.108,10)))
        a=self.theta[None,:]
        zz=z[:,None]
        rr=np.array([rad(h) for h in z])[:,None]
        pattern=tailor(e.i)
        gores=pattern.astype(int)
        panel=pattern-gores
        x=(panel[None,:]-.5)*rr*tau/GORES
        # Independently cut widths, skew and slack. The same part does
        # not run the entire width of the extension.
        phase=np.array([rng.uniform(-pi,pi) for _ in range(GORES)])[gores]
        slack=np.array([rng.uniform(.40,1.15) for _ in range(GORES)])[gores]
        hem=np.minimum(panel,1.-panel)[None,:]*rr*tau/GORES
        centre=np.sin(panel[None,:]*pi)
        pull=np.exp(-(hem/.049)**2)
        drift=np.cos(3*a+1.84*zz+e.i)*.002
        dd=.0065*centre*slack + .0047*centre*np.sin(zz*5.+x*7+phase)
        dd+=drift-.0095*pull
        # Broader crinkles pulled out into the expanse of the foil.
        folds=np.zeros_like(dd)
        pucker=np.zeros_like(dd)
        for j in range(GORES):
            r=(j+1)*tau/GORES
            for u in (-1,1):
                start=rng.choice((.207,1.432,1.654,1.944,2.55))
                direction=1 if start!=1.432 else -1
                length=rng.uniform(.18,.81)
                slope=rng.uniform(.26,1.2)
                width=rng.uniform(.027,.073)
                dx=rr*((a-r+pi)%tau-pi)*u
                dh=(zz-start)*direction
                q=(dx-dh*slope+dh**2*.24)/width
                mask=np.exp(-((dh-.114)/length)**2-(dx/.32)**2)*(dh>=0)
                folds+=rng.uniform(.006,.018)*mask*(np.exp(-(q-1.07)**2)-np.exp(-q*q))
        def mark(a0,h0,angle,major,minor,amp):
            xx=rr*((a-a0+pi)%tau-pi)
            yy=zz-h0
            u=(xx*cos(angle)+yy*sin(angle))/major
            v=(yy*cos(angle)-xx*sin(angle))/minor
            dot=np.exp(-u*u-v*v)
            pucker[:]+=dot
            folds[:]+=amp*(.64*np.exp(-u*u-(v-1.3)**2)-dot)
        # A few individually crushed corners and loose pockets.
        for j in rng.sample(range(GORES),CRUSH[i]):
            mark(j*tau/GORES+.027,rng.choice((.242,1.395,1.687,2.43)),
                 rng.uniform(-1.,1.),.13,.045,rng.uniform(.010,.019))
        for j in rng.sample(range(GORES),PUCKER[i]):
            mark((j+rng.uniform(.21,.79))*tau/GORES,rng.uniform(.29,1.41),
                rng.uniform(-1.4,1.4),rng.uniform(.18,.32),rng.uniform(.047,.099),rng.uniform(.008,.022))
        # Set each draw pin in a free arc between two seam clips,
        # avoiding the bolted course and the two exhaust duct feet.
        self.ears=[]
        for j in range(DRAW_EARS):
            a0=(j+.292)*tau/DRAW_EARS+rng.uniform(-.033,.033)
            z0=rng.choice((.18,1.62,1.62,.18))
            if z0>1.:
                for k in range(81):
                    trial=a0+.012*((k+1)//2)*(-1)**k
                    pitch=tau/GORES
                    if abs((trial+.5*pitch)%pitch-.5*pitch)<.092:
                        continue
                    if abs(abs((trial+pi)%tau-pi)-1.216)<.31:
                        continue
                    if all(h<1. or abs((aa-trial+pi)%tau-pi)>.149 for aa,h in self.ears):
                        a0=trial
                        break
            self.ears.append((a0,z0))
        for j in rng.sample(range(DRAW_EARS),PINCH[i]):
            a0,h0=self.ears[j]
            mark(a0,h0+(.073 if h0<1 else -.086),rng.uniform(-.4,.5),.15,.036,.017)
        d=np.minimum.reduce([abs(zz-h) for h in OUTER])
        freedom=np.clip((d-.023)/.095,0,1)
        tension=np.exp(-(d/.154)**2)
        salt=np.random.default_rng(SEED+i)
        folds+=salt.normal(0,.0016+(.0015*tension),dd.shape)
        draw=draw_in(e.i,a,rr,zz)
        dd+=folds*(.22+.78*freedom)
        dd=dd*(.34+.66*freedom)-.0055*(1-freedom)
        # No foil through a band. At each clip the core compresses under
        # the band and opens towards the centre of the web.
        self.r=rr+.061+dd+draw
        self.press=np.clip(.09+.42*pull+.48*tension+.62*pucker+np.abs(folds)*17+np.abs(draw)*34,0,1)
        self.charge=(.876+.138*np.sin(phase)[None,:]+.117*slack[None,:])*(1.,.937,.883,1.075,.955)[i]
        washes=np.array([(.0,.17,-.13,.31,.13)[(j+2*e.i)%5] for j in range(GORES)])[gores]
        self.tint=np.broadcast_to(.38+washes[None,:],self.r.shape)
        self.charge=np.broadcast_to(self.charge,self.r.shape)
        self.make(e)

    def make(self,e):
        n=self.n
        a=self.theta
        vv=np.stack((self.r*np.cos(a),self.r*np.sin(a),np.broadcast_to(self.z[:,None],self.r.shape)),axis=2)
        ob=e.parts['Quilt'][0]
        me=set_mesh(ob,vv.reshape(-1,3).tolist(),strip(n,len(self.z)),[e.m['foil']])
        attr(me,'gather',self.press.flatten().astype('f'))
        attr(me,'panel',self.charge.flatten().astype('f'))
        attr(me,'tint',self.tint.flatten().astype('f'))
        # Unwrap the photographed fine wrinkles down each insulated bell.
        tex=me.uv_layers.new(name=PFX+'Tailor')
        repeats=(13,14,11,12,17)[e.i-1]
        u=np.append(a/tau,1.)*repeats+.317*e.i
        v=self.z*(1.,1.07,.91,1.04,1.24)[e.i-1]+.709*e.i
        uv=np.empty((len(v)-1,n,4,2),'f')
        uv[:,:,:,0]=np.stack([u[:-1],u[1:],u[1:],u[:-1]],axis=1)[None,:,:]
        uv[:,:,:,1]=np.stack([v[:-1],v[:-1],v[1:],v[1:]],axis=1)[:,None,:]
        tex.data.foreach_set('uv',uv.ravel())
        me.update()

    def surface(self,a,h):
        """Radius at a point on the faceted shell for welt, vent and patch seats."""
        q=a%tau
        i=bisect_right(self.theta,q)-1
        delta=(self.theta[i+1] if i+1<self.n else tau)-self.theta[i]
        j=max(0,min(len(self.z)-2,bisect_right(self.z,h)-1))
        u,v=(q-self.theta[i])/delta,(h-self.z[j])/(self.z[j+1]-self.z[j])
        def interp(k):
            return self.r[k,i%self.n]*(1-u)+self.r[k,(i+1)%self.n]*u
        return float((interp(j)*(1-v)+interp(j+1)*v)*(1-u*(1-u)*.5*delta**2))


def piping(e,q):
    for ob in e.parts['Welt']:
        curve=ob.data
        sp=curve.splines[0]
        a=atan2(sp.points[0].co.y,sp.points[0].co.x)
        curve.bevel_depth=.012
        curve.materials[0]=e.m['welt']
        # Piping kinks a little where a strap bites. Sink into the
        # insulation over the entire run, especially at section changes.
        stations=q.z[::2] if e.i in (1,5) else q.z[::3]
        if e.i in (3,4):
            curve.bevel_resolution=0
        sp.points.add(len(stations)-len(sp.points))
        for pt,z in zip(sp.points,stations):
            t=a+.0027*sin(7*z+a*4)+e.rng.uniform(-.0009,.0009)
            pt.co=(*pos(t,q.surface(t,z)+.0055,z),1)
            pt.radius=e.rng.uniform(.88,1.09)


def press_clip(e):
    # Side section of a folded lock. One continuous turned toe on the
    # bottom catches the rim of the belt. A drilled end and keeper above.
    if 'Keeper' in e.link:
        return e.link['Keeper']
    ob=e.parts['Clip'][0]
    b=Batch()
    path=[(-.019,-.042),(-.009,-.054),(.008,-.054),(.014,-.05),
          (.014,.029),(.019,.034),(.019,.046),(.014,.051),(-.021,.051)]
    n=len(path)
    for y in (-.048,.048):
        for x,z in path:
            b.v.append((x,y,z))
    for j,m in enumerate(('back','seat','edge','satin','steel','seat','edge','satin','back')):
        k=(j+1)%n
        b.face((j,j+n,k+n,k),m)
    b.face(tuple(range(n)),'seat')
    b.face(tuple(reversed(range(n,2*n))),'seat')
    b.box(0,.0142,0,.022,.0021,.076,.007,'back')
    b.tube((.013,0,-.012),(.019,0,-.012),.022,'seat',10,.020)
    b.tube((.018,0,-.012),(.027,0,-.012),.014,'steel',6,twist=.21)
    b.tube((.026,0,-.012),(.0275,0,-.012),.007,'back',6,twist=.43)
    me=set_mesh(ob,b.v,b.f,[e.m[k] for k in b.keys],b.slot,False)
    me.polygons.foreach_set('use_smooth',b.smooth)
    e.link['Keeper']=me
    return me


def clips(e):
    keeper=press_clip(e)
    for ob in e.parts['Clip']:
        ob.data=keeper


def lower_wires(e,r):
    """Short through-head wires on pairs beside the clamp joints.
    Wrap the ends into the drilled flats, with a hand-twisted centre."""
    b=Batch()
    stations=((108,118,133,152),(73,96,127),(31,57,109),(28,42,86),(12,23,143,150))[e.i-1]
    for k,j in enumerate(stations):
        a,h=seat(e,j)
        a1,h1=seat(e,j+1)
        for sign in (-1,1):
            path=[]
            for idx,t in enumerate((.1,.185,.285,.393,.49,.593,.69,.798,.908)):
                # The wire clears the washer but stays behind the top
                # plane of the head. Let it dip a little between seats.
                z=(1-t)*h+t*h1-.004*sin(pi*t)*(1 if k%3 else -1)
                z+=sign*.00098*(-1)**idx
                angle=a*(1-t)+a1*t
                path.append(pos(angle,r+.0068+sign*.00105*sin(idx*pi*.51),z))
            for x,y in zip(path,path[1:]):
                b.tube(x,y,.00097,'steel' if sign==1 else 'satin',5,cap=False)
    e.solid('Head lockwire',b)


def fasteners(e):
    # Swaged washers under the bolts. Small differences in torque clock
    # one hex relative to the next. Hold the two shared pitch circles.
    for k,ob in enumerate(e.parts['Studs']):
        me=ob.data
        b=Batch()
        n=len(me.polygons)//7
        low=n==LOWER_STUDS
        z=.105 if low else 1.46
        r=rad(.09 if low else 1.46)+.089
        size=.012 if low else .017
        rng=Random(SEED+577*e.i+k)
        for j in range(n):
            a=(j+.5)*tau/n+rng.uniform(-.00057,.00057)
            h=z+rng.uniform(-.001,.001)
            m='back' if k<AGED[e.i-1] else 'seat'
            if rng.random()<.135:
                m=rng.choice(('satin','steel','seat'))
            if low:
                # Bottom row is close enough to resolve a rim of cold
                # light around the head. It bites into a pressed washer.
                a,h=seat(e,j)
                finish=rng.random()
                if finish<.084:
                    m='steel'
                elif finish<.136:
                    m='satin'
                washer=rng.choices(('seat','satin','steel','back'),(47,29,8,16))[0]
                size=.012*rng.uniform(.953,1.054)
                w=size*rng.uniform(1.346,1.486)
                b.tube(pos(a,r-.003,h),pos(a,r+.0025,h),w,washer,10,r2=w-.00089)
            angle=rng.random()*pi/3
            o=len(b.v)
            for dr,w in ((-.002,1.),(size*.62,1.),(size*.76,.844)):
                for ix in range(6):
                    t=angle+tau*ix/6
                    b.v.append(pos(a,r+dr,h+sin(t)*w*size,cos(t)*w*size))
            # Unequal tool contact on the bevels of the steel heads.
            bevel=rng.choices(('steel','satin','edge','seat'),(34,35,14,17))[0]
            for ring in range(2):
                for ix in range(6):
                    u,v=o+ix+ring*6,o+(ix+1)%6+ring*6
                    b.face((u,v,v+6,u+6),m if ring==0 else bevel)
            b.face(tuple(range(o+12,o+18)),m)
        if low:
            lower_wires(e,r)
        me=set_mesh(ob,b.v,b.f,[e.m[t] for t in b.keys],b.slot,False)
        me.polygons.foreach_set('use_smooth',b.smooth)


def ears(e,q):
    b=Batch()
    # Rolled bridge, two screw bosses and a short draw pin across the split.
    for a,h in q.ears:
        r=rad(h)+.089
        b.box(a,r+.004,0,h,.016,.147,.052,'satin')
        for d in (-1,1):
            b.box(a,r+.023,d*.032,h,.035,.013,.049,'seat')
            b.tube(pos(a,r+.009,h,d*.056),pos(a,r+.017,h,d*.056),.009,'edge',6)
        b.tube(pos(a,r+.032,h,-.052),pos(a,r+.032,h,.049),.007,'steel',8)
        b.tube(pos(a,r+.032,h,-.055),pos(a,r+.032,h,-.042),.012,'back',6)
        b.tube(pos(a,r+.032,h,.040),pos(a,r+.032,h,.048),.012,'steel',6)
    e.solid('Draw ears',b,bevel=.00115 if e.i in (1,2,5) else 0.)


def safety(e,q):
    """Short silver lock wires on the accessible draw pins. Both ends
    are captive, with the twisted pair tucked against the right boss."""
    b=Batch()
    choices=sorted(q.ears,key=lambda item:(item[1]>.3,abs((item[0]+pi/2+pi)%tau-pi)))
    for a,h in choices[:WIRE_PAIRS]:
        r=rad(h)+.089
        for sign in (-1,1):
            path=[]
            for k,(x,y,z) in enumerate(((.033,.043,.002),(.042,.046,.005),
                    (.044,.052,.007),(.037,.063,.012),(.022,.067,.01),
                    (.017,.063,.005),(.015,.056,.001))):
                path.append(pos(a,r+x+sign*.0011*(-1)**k,h+z+sign*.0014,y+sign*.0012))
            for u,v in zip(path,path[1:]):
                b.tube(u,v,.0018,'steel',5,cap=False)
    e.solid('Captive wire',b)


def vents(e,q):
    b=Batch()
    for j in range(VENTS):
        a=(j+.345)*tau/VENTS+e.rng.uniform(-.045,.045)
        h=e.rng.choice((.295,1.29,1.344,2.39))
        r=q.surface(a,h)
        # Gusseted vent mouth with overlapping lip and shutter seat.
        b.box(a,r-.009,0,h,.035,.146,.082,'welt')
        b.box(a,r+.012,0,h,.009,.11,.036,'void')
        for sign in (-1,1):
            b.box(a,r+.016,.058*sign,h,.029,.009,.049,'seat')
            b.tube(pos(a,r+.007,h+.021,.063*sign),pos(a,r+.016,h+.021,.063*sign),.006,'edge',6)
        b.box(a,r+.021,0,h+.021,.036,.131,.008,'steel')
        b.box(a,r+.036,0,h+.014,.006,.125,.016,'satin')
        b.box(a,r+.018,0,h-.019,.026,.122,.007,'steel')
    e.solid('Vented gussets',b,bevel=.0013)


def patchwork(e,q):
    """Small pieces of adhesive foil dressed down at the corners."""
    b=Batch()
    rng=e.rng
    # Put the new foil beside a welt where the old foil was worked.
    slots=rng.sample(range(GORES),REPAIRS[e.i-1])
    if e.i==1:
        slots=[11,14,4,7,9]
    if e.i==2:
        slots=[9,7]
    if e.i==5:
        slots=[14,1,4,8]
    for idx,j in enumerate(slots):
        width=rng.uniform(.095,.197)
        height=rng.uniform(.061,.14)
        hh=rng.choice((.355,.47,.706,1.352,2.26))
        if e.i==1 and idx==0:
            hh=.433
            height*=.81
        if e.i==5 and idx==3:
            hh=.85      # centre extension vent immediately above this repair
        if e.i==5 and idx==0:
            width,height,hh=.225,.143,.675
        if e.i==5 and idx==1:
            width,height,hh=.135,.086,.802
        if e.i==2 and idx==0:
            width,height,hh=.214,.12,.434
        a0=(j+.27)*tau/GORES
        rot=rng.uniform(-.34,.25)
        if e.i==1 and idx==0:
            rot=-.206
        cut=rng.uniform(.011,.036)
        # Turn the perimeter down into the jacket over the rippled metal.
        t=(0,.035,.105,.25,.5,.75,.895,.965,1)
        side=len(t)
        for jv,v in enumerate(t):
            for iu,u in enumerate(t):
                x=(u-.5)*(width-cut*max(0,4*v-3)) + .0037*sin(v*12+idx*3)
                y=(v-.5)*height+.002*cos(u*10+idx*4)
                a=a0+(x*cos(rot)-y*sin(rot))/(rad(hh)+.07)
                z=hh+y*cos(rot)+x*sin(rot)
                edge=min(jv,iu,side-1-jv,side-1-iu)
                dr=(-.0027,.0013,.0017,.0015,.0016)[edge]+rng.uniform(-.00055,.00055)
                # Pull the tape across one shallow diagonal of trapped
                # air and fold its outer corners back against the sheet.
                dr+=.0042*exp(-((u-.33-.45*v)/.135)**2)*sin(pi*v)
                dr+=.00198*exp(-((v-.885)/.061)**2)*sin(pi*u)
                dr+=.0029*exp(-((v-.245-u*.526)/.13)**2)*sin(pi*u)
                k=len(b.v)
                b.v.append(pos(a,q.surface(a,z)+dr,z))
                if iu and jv:
                    b.face((k-side-1,k-side,k,k-1),'patch',True)
    e.solid('Foil repairs',b)


def pressure(ob,e,i,dr,mode='Free lip',rates=RIPPLE_HZ):
    """Pressure excitation in range time. Integrate each damped mode
    at constant rate from first gas, then key at the shot clock."""
    if base.T(base.N+2)<base.GLOW[e.i-1]:
        return
    if ob.data.shape_keys is None:
        ob.shape_key_add(name='Basis')
        ob.data.shape_keys.name=ob.name+' flex'
    bend=ob.shape_key_add(name=mode,from_mix=False)
    for p,d in zip(bend.data,dr):
        p.co+=Vector(d)
    bend.slider_min=-1.
    rng=Random(SEED+e.i*289+i)
    rate=INTEGRATION_HZ
    omega=tau*rng.uniform(*rates)
    gamma=2*rng.uniform(.21,.37)*omega
    start=base.GLOW[e.i-1]
    end=base.T(base.N+2)
    t=start
    value=velocity=force=0.
    step=1./rate
    # Re-integrate from ignition so cuts take samples from the same
    # continuous run. The high-speed shots see resolved pressure ripple.
    stride=1./max(1,round(150./base.RATE))
    f=-1.
    while f <= base.N+1.01:
        while t<min(end,base.T(f)):
            u=min(1.,max(0.,(t-start)/.39))
            u=u*u*(3-2*u)
            force=force*.76+rng.gauss(0,.26)
            acc=omega**2*((.15+force)*u-value)-gamma*velocity
            velocity+=step*acc
            value+=step*velocity
            t+=step
        bend.value=.98*tanh(value)
        bend.keyframe_insert('value',frame=f)
        f+=stride
    ob.data.shape_keys.animation_data.action.name=ob.name+' response'


def overlaps(e,q):
    rng=e.rng
    slots=rng.sample(range(GORES),LAP_ENDS)
    if e.i==1:
        slots=[13,11,3,8,4,10,7,6,14,5,2,0,12,1]
    # Underlapping sheet turned through the strap, with several short
    # locking tabs left angled after assembly.
    b=Batch()
    if e.i==5:
        slots=[15,1,14,3,8,13,0,2,4,6,9,10,11,12]
    for j,k in enumerate(slots):
        loose=j<BENT[e.i-1]
        part=Batch() if loose else b
        a0=tau*(k+rng.choice((-.13,.14)))/GORES
        w=rng.uniform(.068,.129) if loose else rng.uniform(.10,.23)
        h=rng.uniform(.083,.157) if loose else rng.uniform(.052,.136)
        upper=rng.choice((False,False,True))
        if e.i in (1,5) and j<2:
            upper=False
        if e.i==5 and j==0:
            a0=14.82*tau/GORES
            w,h=.099,.127
        if e.i==5 and j==1:
            a0=1.161*tau/GORES
            w,h=.083,.118
        if e.i==5 and j==2:
            upper=True
        z0=1.454 if upper else .187
        sign=-1 if upper else 1
        tilt=rng.uniform(.104,.224) if loose else .003
        skew=rng.uniform(-.1,.1) if j<OFFSETS[e.i-1] else 0.
        wedge=rng.uniform(-.12,.11)
        swing=[]
        torsion=[]
        us=(0,.045,.29,.65,.94,1.)
        vs=(0,.21,.35,.62,.84,.955,1.)
        draw=[[rng.uniform(-.0013,.0013) for u in us] for v in vs]
        if loose:
            us=(0,.045,.193,.282,.49,.685,.78,.95,1.)
            vs=(0,.21,.35,.5,.612,.735,.812,.910,.955,1.)
        for jv,v in enumerate(vs):
            for iu,u in enumerate(us):
                x=w*(u-.5)*(1+wedge*v)
                a=a0+(x+skew*v*h)/(rad(z0)+.07)
                z=z0+sign*h*v*(1+skew*u)
                t=max(0,(v-.19)/.81)
                raise_=tilt*t*t*h + .004*sin(u*pi)+.008*(1.-v)
                near=q.surface(a,z)
                layer=.0025 if not loose else .007
                radius=near+layer+raise_+draw[round(jv*6/(len(vs)-1))][round(iu*5/(len(us)-1))]
                if loose:
                    # Pressed ridges stiffen the lock where the fold
                    # opens. The sheared corner barely curls back.
                    radius+=.0037*exp(-((v-.735)/.064)**2)*sin(pi*u)
                    radius+=.0017*exp(-((u-.28)/.085)**2)*sin(pi*v)
                    if v>.91:
                        z-=sign*.009*max(0,(u-.75)*4)*(v-.91)/.09
                else:
                    # Return tucked into the blanket. The pressed ends
                    # have a crease and a skewed corner at the cut.
                    radius+=.0028*exp(-((v-.846)/.069)**2)*sin(pi*u)
                    z+=sign*.005*sin(4*u+j)*v**3
                if not loose and (iu in (0,5) or v==1):
                    radius=near-.002
                if v==1 and loose:
                    radius-=.0038
                k0=len(part.v)
                part.v.append(pos(a,radius,z))
                # Keep the underside clear even at peak reverse loading.
                # One edge twists more than the crimped edge.
                travel=min(.014,.58*(tilt*h+.002))*(.65+.35*u)
                swing.append(pos(a,travel*t*t,-sign*.0024*t*t))
                # A second, quicker mode twists the top crimp. Its
                # corners are out of phase. The foot stays clamped.
                reach=min(.0063,travel*.412)*(2.*u-1.)*t**2
                torsion.append(pos(a,reach,sign*reach*.44,.0032*t*t))
                if jv and iu:
                    face=(k0-len(us)-1,k0-len(us),k0,k0-1)
                    finish='edge' if loose and jv==len(vs)-1 else 'patch'
                    part.face(face[::sign],finish,True)
        if loose:
            ob=e.solid('Lock tab %d-%02d'%(e.i,j),part)
            sol=ob.modifiers.new(PFX+'Bent return','SOLIDIFY')
            sol.thickness=.0018
            pressure(ob,e,j,swing)
            pressure(ob,e,21+j,torsion,'Crimp twist',(36.,52.))
    e.solid('Captured overlaps',b)


def boot(b,angle):
    """Duct shoe, round where the union grips it, flaring to a shallow
    oval at the manifold. Flatten the inside radius through the turn
    to keep the insulation clear of both surrounding steel rings."""
    radial=Vector((cos(angle),sin(angle),0))
    across=Vector((-sin(angle),cos(angle),0))
    up=Vector((0,0,1))
    n=BOOT_SIDES
    k0=len(b.v)
    for j in range(BOOT_STEPS+3):
        theta=min(1.,j/BOOT_STEPS)*pi/2.
        f=sin(theta)
        depth=max(0,j-BOOT_STEPS)
        r=1.58+.253*cos(theta)-depth*.028
        z=2.032-.253*f+(.009 if j==0 else 0.)
        w=.233+f*f*.047+depth*.0015
        h=.231-.127*f*f-.011*depth
        axis=radial*cos(theta)-up*sin(theta)
        centre=r*radial+z*up
        for k in range(n):
            a=k*tau/n
            p=centre+h*cos(a)*axis-w*sin(a)*across
            b.v.append(tuple(p))
    for k,face in enumerate(strip(n,BOOT_STEPS+3)):
        b.face(tuple(i+k0 for i in face),'lagging',True)


def ducts(e):
    # The existing insulated ducts come down onto the turbine manifold.
    # Bring each elbow over into a supported tangential
    # entry and add a segmented lagged socket over the last union.
    for ob in e.parts['Duct']:
        sp=ob.data.splines[0]
        sign=1 if sp.points[0].co.y>0 else -1
        key='Lagged line '+('positive' if sign>0 else 'negative')
        collar='Exhaust duct cuffs '+('positive' if sign>0 else 'negative')
        if key in e.link:
            ob.data=e.link[key]
            e.make(collar,e.link[collar])
            continue
        e.link[key]=ob.data
        angle=1.242
        toe=(1.833*cos(angle),1.833*sin(angle))
        run=[(0,1.06,5.31),(0,1.07,3.33),(0,1.121,3.07),
             (0,1.18,2.93),(.019,1.268,2.765),(.052,1.408,2.56),
             (.187,1.563,2.407),(.314,1.654,2.32),(.454,1.703,2.233),
             (.548,1.731,2.169),(*toe,2.068),(*toe,2.032)]
        points=[Vector((x,sign*y,z)) for x,y,z in run]
        sp.points.add(len(run)-len(sp.points))
        for pt,p in zip(sp.points,points):
            pt.co=(*p,1.)
        ob.data.bevel_resolution=5
        ob.data.materials[0]=e.m['lagging']
        b=Batch()
        for k in (3,5,8,10):
            p=points[k]
            axis=(points[k+1]-points[k-1]).normalized()
            if k==10:
                axis=Vector((0,0,-1))
            b.tube(p-.035*axis,p+.035*axis,.229,'satin',20)
            b.tube(p-.021*axis,p+.021*axis,.233,'steel',20)
        boot(b,sign*angle)
        e.solid(collar,b,repeat=True)


def gimbals(e):
    b=Batch()
    for s in (-1,1):
        a=Vector((s*.602,0,3.745))
        d=(Vector((s*1.45,0,5.47))-a).normalized()
        for l,r,w,key in ((-.032,.137,.16,'back'),(.085,.153,.043,'steel'),(.126,.123,.185,'seat')):
            b.tube(a+d*l,a+d*(l+w),r,key,16)
    e.solid('Gimbal packing',b)


def injector(e):
    """A baffled head just inside the seal. Keep the shared head and
    injector case datums and use the same recessed face for the five."""
    ob=e.parts['Injector'][0]
    if 'Injector' in e.link:
        ob.data=e.link['Injector']
        return
    # Original cylinder's lower face is hidden by the flat end of
    # the injector case and by the heat shield behind it. Recess the
    # face below the shield, leaving the outer sleeve where it was.
    # The field of radial baffles is suggested in silhouette at ~60 px.
    b=Batch()
    z=-.32
    b.tube((0,0,z),(0,0,CASE_SEAT-ob.location.z),.513,'void',64)
    b.tube((0,0,z-.026),(0,0,z+.002),.112,'back',24)
    for r in INJECTOR_RINGS:
        for j in range(40):
            a=j*tau/40
            k=len(b.v)
            for h,rr in ((z+.001,r-.006),(z-.014,r-.006),(z-.014,r+.006),(z+.001,r+.006)):
                b.v.extend((pos(a,rr,h),pos(a+tau/40,rr,h)))
            for f in (k,k+2,k+4):
                b.face((f,f+1,f+3,f+2),'carbon' if r<.4 else 'back')
    for j in range(INJECTOR_SPOKES):
        a=j*tau/INJECTOR_SPOKES
        b.box(a,.273,0,z-.011,.411,.011,.026,'back')
    me=set_mesh(ob,b.v,b.f,[e.m[k] for k in b.keys],b.slot,False)
    me.polygons.foreach_set('use_smooth',b.smooth)
    e.link['Injector']=me


def plenum(e):
    """Shallow, lagged turbine exhaust manifold under the two elbows."""
    ob=e.make('Manifold blanket',bpy.data.meshes.new(PFX+'Manifold'))
    n=144
    # Shaped connection between the two outer restraint rings. Increase
    # the allowance under the elbow where it feeds the exhaust annulus.
    course=((1.64,.040),(1.663,.088),(1.683,.131),(1.722,.161),
            (1.785,.184),(1.851,.156),(1.873,.105),(1.906,.045))
    vv=[]
    for j,(h,g) in enumerate(course):
        for k in range(n):
            a=k*tau/n
            t=sin(j*pi/(len(course)-1))
            load=t*.05*exp(-((abs((a+pi)%tau-pi)-1.216)/.34)**2)
            puff=.008*sin(2*pi*(k%9)/9.)-.012*(k%9==0)
            r=rad(h)+g+t*(puff+e.rng.uniform(-.006,.006))+load
            vv.append(pos(a,r,h+t*e.rng.uniform(-.004,.004)))
    me=set_mesh(ob,vv,strip(n,len(course)),[e.m['foil']])
    uv=me.uv_layers.new(name=PFX+'Gore')
    attr(me,'gather',[e.rng.uniform(.4,.9) for v in vv])
    attr(me,'panel',[.87]*len(vv))
    index=0
    for j in range(len(course)-1):
        for k in range(n):
            for u,v in ((k,j),(k+1,j),(k+1,j+1),(k,j+1)):
                uv.data[index].uv=(u/16,course[v][0]+.37*e.i)
                index+=1
    me.update()


def backshells(e,q):
    """Short jacket feedthroughs opposite each extension socket. The
    pigtail bows clear of the crimp, then turns under a retaining strap."""
    b=Batch()
    b.plate(0,-.010,0,.036,.176,.137,'welt',.012)
    b.plate(0,.0075,0,.008,.16,.122,'seat',.009)
    b.tube((.010,0,0),(.018,0,0),.055,'back',16,.056)
    b.tube((.017,0,0),(.023,0,0),.045,'satin',16)
    b.tube((.022,0,0),(.046,0,0),.038,'steel',6,twist=.44)
    b.tube((.045,0,0),(.072,0,0),.028,'back',16)
    b.tube((.056,0,0),(.061,0,0),.032,'satin',16)
    b.tube((.067,0,0),(.078,0,0),.027,'seat',16,.021)
    for y in (-.064,.064):
        for z in (-.045,.045):
            b.tube((.011,y,z),(.017,y,z),.008,'edge',6,twist=y*9+z)
    # Two ferrules between the rigid gland and the shield braid.
    b.tube((.054,0,.021),(.054,0,.047),.018,'steel',10)
    b.tube((.054,0,.045),(.054,0,.07),.015,'back',8)
    b.tube((.054,0,.057),(.054,0,.062),.017,'seat',10)
    for i,a in enumerate(e.ports):
        z=.334
        p=Vector(pos(a,q.surface(a,z)-.006,z))
        ob=e.solid('Pyro backshell',b,p,a,repeat=True)
        ob.rotation_euler.y=-.181
        transform=ob.rotation_euler.to_matrix()
        d=Batch()
        # Tight radius at the swage, shallow sag over the lagging. It
        # disappears under the cover, with one clip securing the run.
        hh=z+(.265 if i else .311)
        aa=a+.108
        pp=[p+transform@Vector((.054,0,.063))]
        for t,r in ((.12,.05),(.27,.056),(.49,.064),(.67,.052),(.84,.039),(.96,.026),(1.,.012)):
            ang=a+(aa-a)*t*t*(3-2*t)
            h=z+.073+(hh-z-.073)*t-.014*sin(pi*t)
            pp.append(Vector(pos(ang,q.surface(ang,h)+r,h)))
        # Ease the turns at both strain reliefs.
        pts=[pp[0]]
        for left,middle,right in zip(pp,pp[1:],pp[2:]):
            a0=middle.lerp(left,.48)
            a1=middle.lerp(right,.48)
            for t in (0.,.5):
                pts.append((1-t)**2*a0+2*t*(1-t)*middle+t*t*a1)
        pp_soft=pts+[pp[-1]]
        # Transport a frame round a swept tube without twisting at the bend.
        axis=Vector((cos(a),sin(a),0))
        for j,pt in enumerate(pp_soft):
            tangent=(pp_soft[min(j+1,len(pp_soft)-1)]-pp_soft[max(j-1,0)]).normalized()
            side=tangent.cross(axis).normalized()
            axis=side.cross(tangent).normalized()
            d.v.extend(tuple(pt+.011*(axis*cos(tau*k/8)+side*sin(tau*k/8))) for k in range(8))
        for face in strip(8,len(pp_soft)):
            d.face(face,'back',True)
        pa=pp[-2]
        pb=pp[-1]
        rr=q.surface(aa,hh)
        d.plate(aa,rr+.002,hh,.05,.092,.068,'welt',.009)
        d.plate(aa,rr+.024,hh,.014,.093,.057,'satin',.008)
        for y in (-.031,.031):
            d.tube(pos(aa,rr+.03,hh,y),pos(aa,rr+.037,hh,y),.008,'seat',6)
        d.tube(pa+(pa-pb)*.35,pb,.016,'steel',10)
        ob=e.solid('Pyro lead',d)
        # A short shielded pigtail bows off the blanket. Small lateral
        # deflection between the ferrules, where the loop has slack.
        # The two cast ends, clamp and clip onto the blanket stay put.
        flex=[(0.,0.,0.)]*len(d.v)
        for j in range(2,len(pp_soft)-3):
            w=sin(pi*(j-1)/(len(pp_soft)-4))**2
            motion=pos(a,.0028*w,-.0042*w,.0078*w)
            flex[8*j:8*(j+1)]=[motion]*8
        pressure(ob,e,43+i,flex,'Relief bow',(18.,29.))


def build():
    """Refit the five keyed engines already assigned by base.build_base()."""
    c=base.package('BELLS')
    before=sum(len(o.data.polygons) for o in c.objects if o.type=='MESH')
    mats,linked=metals(),{}
    for i in ENGINES:
        e=Assembly(i,c,mats,linked)
        inner_wall(e)
        lip(e)
        straps(e)
        sockets(e)
        q=Quilt(e)
        piping(e,q)
        hems(e,q)
        clips(e)
        fasteners(e)
        ears(e,q)
        safety(e,q)
        vents(e,q)
        patchwork(e,q)
        overlaps(e,q)
        ducts(e)
        gimbals(e)
        injector(e)
        plenum(e)
        backshells(e,q)
    total=sum(len(o.data.polygons) for o in c.objects if o.type=='MESH')
    print('BELLS surfaces',total,'added to shared',total-before)
