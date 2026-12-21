"""North Spur diesel island. Distances in metres, design geometry in world space.
Each batch is one editable mesh. All routines run only at assembly.
S1 shows the left head at the gate and the generator through mesh, especially
early in the move. The first half metre of the bridge and elbow post fill the
right margin of S2. See build() for assembly order. Positions are in world
space except for the few moving parts, which have their own local pivots.
"""
import random
from math import pi,tau,sin,cos,atan2,exp,sqrt
import bpy
from mathutils import Vector as V, Euler
import base

# Survey and reproducible feature counts
SEED=170649
N_RUNGS=7
N_FINS=34
N_CROSS=21
N_CLIPS=15
N_JACKETS=base.FEED_COUNT
BANDS=(-1.155,-.58,.57,1.135)
TX,TY,TZ=base.TANK
L,R=base.TANK_SIZE[0]*.5,base.TANK_SIZE[1]*.5
HEAD=.265
GX,GY,GZ=base.GENSET
GW,GD,GH=base.GEN_SIZE
GF=GY-GD*.5
EX,EY,EZ=base.EXHAUST
PX,PY=base.PLANT_X,base.PLANT_Y
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
FRONT=TY-R
LAD=TX-.87
FILL=TX+.34
PFX='PLANT_'

N_DRIPS=3
N_CHAIN=12
N_HATCH_STUDS=12
N_FILTER=2
N_CURBS=5
N_PANEL=6
N_BAND_SCARS=9
N_SNOW_X=76
N_SNOW_ARC=31
N_SLEEVE_RINGS=6
N_RUST_FLECKS=95
SKIN_SEED=SEED+17
SNOW_SEED=SEED+1024
TRAY_SEED=SEED+212
TAPE_SEGMENTS=27
TAPE_COLUMNS=5
TAPE_LENGTH=.353
TAPE_WIDTH=.049
N_MANWAY_STUDS=16
N_WELD_DABS=42
N_DATAPLATE_LINES=6
N_LIFT_LUGS=2
N_VENT_LACE=4
N_RAIN_HOLES=12
N_COTTERS=4
N_PAINT_CHIPS=68
PATCH_SEED=SEED+945
N_HEAT_GUARD=22
N_HEAT_SLOTS=8
N_MANOMETER_TICKS=23
N_MANOMETER_LUGS=4
N_SENDER_CLAMPS=4

CURBS=[(5.37,-3.36,.576),(6.81,-3.31,.618),(8.45,-3.375,.484),(8.86,-1.44,.641),(10.08,-.49,.697)]

RUNG_Y=FRONT-.193
RUNG_Z=[.324+.254*j for j in range(N_RUNGS)]

FILL_Y=TY-.34
FILL_Z=2.571
VENT_X=TX+.915
CHAIN_TOP=(FILL+.211,FILL_Y-.138,FILL_Z+.311)

GAUGE_X=TX-L+.102
GAUGE_Y=FRONT-.024
SIGHT=(.66,1.715)
OUT=[(TX+1.159,TY,.639),(TX+1.73,TY,.639),(TX+1.73,-1.48,.639),
     (TX+1.73,-1.48,1.125),(TX+1.73,-.745,1.125),(TX+2.46,-.745,1.125),
     (TX+2.46,-.416,1.125),(TX+2.46,-.416,.527),(TX+2.46,GF+.064,.527)]
BACK=[(GX-.32,GF+.067,.449),(GX-.32,-.542,.449),(GX+.314,-.542,.449),
      (GX+.314,-.542,.796),(GX+.314,-1.044,.796),(GX+.136,-1.044,.796),
      (GX+.136,-1.044,1.403),(GX+.136,TY+.283,1.403),(GX+.136,TY+.283,1.263),(TX+1.39,TY+.283,1.263)]

DAMAGED_FINS=((0,12),(0,11),(2,5),(2,14))

# Shared distance parameter for the tray, rungs and all eight coax. Around the
# inside bend the order reverses from ascending Y to *descending* X.
A,B,C=map(V,(base.TRAY_START,base.TRAY_ELBOW,base.TRAY_END))
AXIS=(C-B).normalized()
PHI=atan2(AXIS.y,AXIS.x)
TRIM=.153
RADIUS=TRIM*sin(PHI)/(1-cos(PHI))
ARC_IN=(B-A).length-TRIM
ARC_OUT=ARC_IN+PHI*RADIUS
RUN=ARC_OUT+(C-B).length-TRIM
RUNG_D=[.048,.215,.378,.506,.658,.818]+[.965+i*(RUN-1.011)/(N_CROSS-7) for i in range(N_CROSS-6)]
CLIP_I=(0,1,2,4,5,6,8,9,10,12,14,15,17,19,20)
REPAIRS=((0,.285,.125,'marker'),(3,1.371,.203,'marine'),(7,2.61,.148,'tape'))

TIE_CLIPS=(0,1,2,4,7,9,10,11,12)
RETURN_KNOTS=(.082,.504,1.408,2.081,2.88)
RETURN_SEGMENTS=20
N_VALVE_RIME=11
N_PIT_CHIPS=21


# Materials ---------------------------------------------------------------
def materials():
    def m(key,c,rough=.52,metal=.0,emit=0):
        ma=bpy.data.materials.new(PFX+('EMIT_' if emit else '')+key)
        ma.use_nodes=True
        ma.diffuse_color=(*c,1)
        p=ma.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value=(*c,1)
        p.inputs['Roughness'].default_value=rough
        p.inputs['Metallic'].default_value=metal
        if emit:
            p.inputs['Emission Color'].default_value=(*c,1)
            p.inputs['Emission Strength'].default_value=emit
            ma.cycles.emission_sampling='NONE'
        M[key]=ma
    m('salt',(.56,.53,.422),.5,.16)
    m('lime',(.69,.61,.43),.51,.1)
    m('olive',(.166,.21,.135),.49,.2)
    m('alloy',(.395,.42,.439),.32,.72)
    m('zinc',(.33,.35,.32),.44,.6)
    m('iron',(.118,.128,.141),.51,.57)
    m('rubber',(.028,.033,.037),.61)
    m('dark',(.022,.023,.025),.79)
    m('primer',(.356,.071,.029),.65,.16)
    m('rust',(.173,.061,.02),.72,.15)
    m('yellow',(.74,.36,.04),.51,.21)
    m('signal',(.61,.05,.021),.43,.17)
    m('brass',(.49,.274,.081),.32,.72)
    m('concrete',(.314,.288,.259),.88)
    m('snow',base.SNOW_RGB,.77)
    m('crust',base.CRUST_RGB,.6)
    m('oil',(.056,.036,.024),.27)
    m('green',(.05,.87,.315),.23,.1,1.88)
    m('amber',(1.,.29,.026),.25,.1,1.65)

    m('tread',(.245,.226,.193),.43,.46)
    m('weld',(.225,.096,.048),.56,.4)
    m('spall',(.206,.193,.169),.86)
    m('card',(.787,.72,.55),.61,.07)
    m('faded',(.457,.278,.084),.5,.27)
    m('outlet',(.077,.101,.081),.45,.43)
    m('lag',(.487,.455,.38),.65,.25)
    m('tape',(.298,.105,.063),.4,.1)
    m('bond',(.092,.304,.183),.47)
    m('pipe',(.242,.211,.16),.42,.52)
    m('burnt',(.098,.079,.068),.47,.39)
    m('marine',(.042,.128,.232),.41,.24)
    m('marker',(.686,.16,.027),.39,.17)
    m('viton',(.047,.044,.037),.33)
    m('smoke',(.084,.083,.078),.57,.13)
    m('ice',(.39,.49,.58),.186,.015)
    p=M['ice'].node_tree.nodes.get('Principled BSDF')
    p.inputs['IOR'].default_value=base.ICE_IOR
    p.inputs['Transmission Weight'].default_value=.41
    p.inputs['Coat Weight'].default_value=.237
    p.inputs['Coat Roughness'].default_value=.144
    m('oilsnow',(.157,.119,.083),.42)
    m('stain',(.272,.144,.075),.43)
    m('wet',(.085,.062,.041),.24)
    m('flake',(.453,.38,.289),.67,.25)
    m('warning',(.54,.023,.019),.43,.03)
    m('enamel',(.081,.117,.132),.37,.24)
    m('blacklead',(.035,.04,.044),.33,.1)
    m('aluminium',(.51,.526,.54),.27,.78)
    m('sulfur',(.714,.53,.055),.36)
    m('remnant',(.683,.22,.044),.52,.11)
    m('plum',(.269,.042,.052),.51,.14)
    age_materials()


# Static mesh builders ----------------------------------------------------
class Batch:
    def __init__(self,name):
        self.name=PFX+name
        self.v=[]; self.f=[]; self.indices=[]; self.flat=[]; self.slots={}
    def add(self,m,vs,fs,smooth=False):
        off=len(self.v)
        self.v.extend(vs)
        self.f.extend(tuple(k+off for k in face) for face in fs)
        self.indices.extend([self.slots.setdefault(m,len(self.slots))]*len(fs))
        self.flat.extend([smooth]*len(fs))
    def finish(self,pivot=None):
        me=bpy.data.meshes.new(self.name)
        if pivot is not None:
            self.v=[V(p)-V(pivot) for p in self.v]
        me.from_pydata(self.v,[],self.f)
        for k in self.slots: me.materials.append(M[k])
        me.polygons.foreach_set('material_index',self.indices)
        me.polygons.foreach_set('use_smooth',self.flat)
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        COLL.objects.link(ob)
        if pivot is not None: ob.location=pivot
        return ob

# Explicit chamfer polyhedron: no reliance on modifier evaluation or object scale.
SIGNS=[(x,y,z) for z in (-1,1) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
CUBE=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
def chamfers():
    fs=[]; edges={}
    for f,d in zip(CUBE,(2,2,1,0,1,0)):
        fs.append([3*j+d for j in f])
        for a,b in zip(f,f[1:]+f[:1]):
            if (b,a) in edges:
                e=edges[b,a]
                fs.append([3*b+d,3*a+d,3*a+e,3*b+e])
            edges[a,b]=d
    for j,(a,b,c) in enumerate(SIGNS):
        fs.append([3*j+t for t in ((0,1,2) if a*b*c>0 else (2,1,0))])
    return fs
CHAMFER=chamfers()

def box(g,m,p,size,b=.0,rot=None):
    h=[s*.5 for s in size]
    b=min(b,min(h)*.89)
    v=[V(tuple(s[j]*(h[j]-(b if j!=d else 0)) for j in range(3)))
        for s in SIGNS for d in range(3 if b else 1)]
    if rot is not None:
        mat=Euler(rot).to_matrix() if isinstance(rot,tuple) else rot
        v=[mat@a for a in v]
    p=V(p)
    g.add(m,[p+a for a in v],CHAMFER if b else CUBE)

def beam(g,m,p,q,w,h=None,b=0):
    p,q=V(p),V(q)
    d=q-p
    box(g,m,(p+q)*.5,(w,h or w,d.length),b,d.to_track_quat('Z','Y').to_matrix())

def rows(g,m,rr,loop=True,smooth=True,cap=False,flip=False):
    n=len(rr[0]); end=(len(rr)-1)*n
    faces=[(k+i,k+(i+1)%n,k+n+(i+1)%n,k+n+i)
           for k in range(0,end,n) for i in range(n if loop else n-1)]
    if flip: faces=[f[::-1] for f in faces]
    if cap: faces.extend([list(reversed(range(n))),list(range(end,end+n))])
    g.add(m,[p for row in rr for p in row],faces,smooth)
    if cap: g.flat[-2:]=[False,False]

def tube(g,m,path,r,n=10,cap=True,smooth=True):
    path=[V(p) for p in path]
    rings=[]; u=None
    for i,p in enumerate(path):
        d=(path[min(i+1,len(path)-1)]-p).normalized()+(p-path[max(0,i-1)]).normalized()
        d.normalize()
        if u is None: u=d.orthogonal().normalized()
        v=d.cross(u).normalized()
        u=v.cross(d)
        rad=r[i] if isinstance(r,(list,tuple)) else r
        rings.append([p+(u*cos(tau*j/n)+v*sin(tau*j/n))*rad for j in range(n)])
    rows(g,m,rings,True,smooth,cap)
def rod(g,m,p,q,r,n=12,b=0):
    if b:
        d=(V(q)-V(p)).normalized()*b
        tube(g,m,[p,V(p)+d,V(q)-d,q],[r-b,r,r,r-b],n)
    else: tube(g,m,[p,q],r,n,True,n>8)
def cyl(g,m,p,r,h,d=Z,n=16,b=0):
    a=V(d).normalized()*h*.5
    rod(g,m,V(p)-a,V(p)+a,r,n,b)

def bend(path,trim=.06,steps=4):
    pts=list(map(V,path)); out=[pts[0]]
    for a,b,c in zip(pts,pts[1:],pts[2:]):
        u,v=a-b,c-b
        r=min(trim,.47*u.length,.47*v.length)
        for j in range(steps+1):
            t=j/steps
            out.append(b+r*((1-t)**2*u.normalized()+t*t*v.normalized()))
    return out+[pts[-1]]


# Hardware and surface coordinates ----------------------------------------
def nut(g,p,d=-Y,r=.013,washer=True,mat='alloy'):
    d=V(d).normalized()
    if washer:
        cyl(g,'tread',V(p)-d*.002,r*1.44,.012,d,10)
        cyl(g,mat,V(p)+d*(r*.37+.003),r,r*.79,d,6)
    else:
        # Unwashered heads are driven through slots into a steel substrate.
        cyl(g,mat,V(p)+d*(r*.36-.003),r,r*.8+.012,d,6)

def hoop(g,m,p,d,rad,w,n=24,k=7):
    d=V(d).normalized()
    u=d.orthogonal().normalized()
    v=d.cross(u)
    rr=[]
    for j in range(n+1):
        a=tau*j/n
        h=u*cos(a)+v*sin(a)
        rr.append([V(p)+h*(rad+w*cos(tau*i/k))-d*(w*sin(tau*i/k)) for i in range(k)])
    rows(g,m,rr,True,True)

def plate(g,m,outline,delta):
    # outline counterclockwise seen from outside, delta into the substrate
    n=len(outline)
    g.add(m,list(map(V,outline))+[V(p)+V(delta) for p in outline],
        [list(range(n)),list(reversed(range(n,2*n)))]+[(j,n+j,n+(j+1)%n,(j+1)%n) for j in range(n)])

def ripple(x,y):
    return (sin(x*3.1+y*4.9)+.46*cos(x*6.3-y*8.2)+.312*sin(x*16.7+y*13.5)+
        .138*cos(x*44.3-y*32.2)+.094*sin(x*107.1+y*57.7))*.54

def clump(g,m,p,size,n=9,k=5,bias=.14,shape=.74,turn=0):
    """Irregular broad-shouldered pillow, for frozen deposits, scale and spalls."""
    rx,ry,rz=size
    phase=sum(p)*13.41
    rr=[]
    for j in range(k+1):
        phi=(j/k-.5)*3.086
        r=cos(phi)**shape
        ring=[]
        for i in range(n):
            a=tau*i/n
            rrip=1+bias*(sin(a*3+phase)+.31*cos(a*7-phi+phase)+.51*sin(5*a+phi*3))
            dx=r*rx*cos(a)*rrip; dy=r*ry*sin(a)*rrip
            ring.append((p[0]+dx*cos(turn)-dy*sin(turn),p[1]+dy*cos(turn)+dx*sin(turn),
                p[2]+rz*(sin(phi)+bias*r*sin(a*4+phase+phi*3))))
        rr.append(ring)
    rows(g,m,rr,True,True,True)

def crush(x,a):
    # Shallow fore shoulder and lower flank impacts, and a smaller
    # indentation on the left dome from the old transfer manifold.
    return (.057*exp(-((x+.22)/.142)**2-((a-1.13)/.135)**2)
           +.044*exp(-((x-.8)/.126)**2-((a-1.78)/.17)**2)
           +.033*exp(-((x+1.366)/.053)**2-((a-1.918)/.149)**2))

def skin(x,a,offset=0):
    """Developed angle measured down from crown towards camera, in radians."""
    rr=R
    if abs(x)>L-HEAD: rr*=sqrt(max(.0,1-((abs(x)-(L-HEAD))/HEAD)**2))
    rr+=offset-crush(x,a)
    return V((TX+x,TY-rr*sin(a),TZ+rr*cos(a)))


# Surface history ---------------------------------------------------------
def age_materials():
    """Corrosion, sun bleaching and vertical wash at different physical scales.
    Cameras see both sides of the bridge so sample in metres, without UV seams.
    """
    coats={
        'salt':((.203,.124,.063),.369,4.2,.0024),
        'remnant':((.553,.306,.162),.478,17,.001),
        'bond':((.019,.083,.062),.409,18,.00054),
        'faded':((.259,.086,.03),.418,13,.001),
        'lag':((.264,.187,.083),.43,11,.0014),
        'tape':((.162,.058,.041),.478,21,.0014),
        'marine':((.181,.127,.089),.392,12,.0011),
        'sulfur':((.443,.29,.058),.411,23,.00053),
        'oil':((.188,.102,.041),.418,13,.00061),
        'lime':((.24,.13,.07),.35,7,.0011),
        'olive':((.042,.038,.019),.385,6,.0013),
        'yellow':((.195,.073,.018),.383,9,.0012),
        'concrete':((.136,.127,.118),.408,4,.006),
        'spall':((.069,.045,.032),.478,11,.006),
        'iron':((.146,.058,.024),.416,6,.0019),
        'alloy':((.146,.122,.095),.387,13,.00068),
        'zinc':((.145,.138,.12),.405,11,.0017),
        'signal':((.181,.081,.059),.416,13,.001),
        'primer':((.139,.033,.012),.48,9,.002),
        'rust':((.056,.028,.015),.49,12,.0033),
        'weld':((.071,.032,.015),.48,11,.0028),
        'stain':((.096,.054,.023),.5,12,.001),
        'pipe':((.129,.048,.013),.465,13,.002),
        'card':((.295,.228,.144),.385,14,.0006),
        'snow':((.385,.427,.507),.334,9,.0046),
        'crust':((.317,.317,.346),.429,8,.004),
        'oilsnow':((.053,.043,.024),.5,9,.004),
        'blacklead':((.089,.079,.068),.37,18,.0006),
        'rubber':((.09,.085,.079),.41,9,.00067),
        'enamel':((.37,.195,.074),.31,16,.0008),
        'brass':((.16,.14,.057),.44,13,.0008),
        'tread':((.113,.066,.031),.46,12,.0018),
        'warning':((.713,.433,.309),.354,13,.001)
    }
    for key,(dark,cut,scale,depth) in coats.items():
        ma=M[key]
        nt=ma.node_tree; link=nt.links.new
        bs=nt.nodes.get('Principled BSDF')
        def new(tp,x,y):
            n=nt.nodes.new('ShaderNode'+tp)
            n.location=(x,y)
            return n
        coord=new('TexCoord',-1360,230).outputs['Object']
        def noise(sc,detail,y,co=coord):
            n=new('TexNoise',-920,y)
            link(co,n.inputs['Vector'])
            n.inputs['Scale'].default_value=sc
            n.inputs['Detail'].default_value=detail
            n.inputs['Roughness'].default_value=.65
            return n.outputs['Fac']
        def mapv(inp,a,b,c,d,x,y):
            n=new('MapRange',x,y)
            link(inp,n.inputs[0])
            for i,k in enumerate((a,b,c,d),1): n.inputs[i].default_value=k
            return n.outputs[0]
        def mix(f,a,b,x,y):
            n=new('MixRGB',x,y)
            link(f,n.inputs[0])
            for i,arg in enumerate((a,b),1):
                if isinstance(arg,tuple): n.inputs[i].default_value=(*arg,1.)
                else: link(arg,n.inputs[i])
            return n.outputs[0]
        is_powder=key in ('snow','crust','oilsnow')
        n1=noise(scale,5,650)
        n2=noise(86 if not is_powder else 132,2.6,-110)
        f=mapv(n1,cut-.04,cut+.088,0.,1.,-640,595)
        clean=tuple(bs.inputs['Base Color'].default_value[:3])
        col=mix(f,dark,clean,-428,586)
        if key in ('salt','concrete','olive','zinc','yellow','iron','card'):
            vec=new('VectorMath',-1140,303)
            vec.operation='MULTIPLY'
            vec.inputs[1].default_value=(2.7,1.65,.33)
            link(coord,vec.inputs[0])
            wash=noise(8.5,4,290,vec.outputs[0])
            streaks=mapv(wash,.317,.568,.616 if key=='salt' else .426,.0,-675,304)
            col=mix(streaks,col,dark,-205,537)
        if key in ('concrete','salt','olive','iron','yellow'):
            sep=new('SeparateXYZ',-907,-507)
            link(coord,sep.inputs[0])
            damp=mapv(sep.outputs[2],.12,1.01 if key=='salt' else .66,.465,0.,-441,-542)
            col=mix(damp,col,(.043,.036,.03),4,491)
        r=bs.inputs['Roughness'].default_value
        gloss=mapv(n1,.29,.73,min(1.,r+.21),max(.1,r-.18),-308,228)
        if key in ('salt','concrete','olive','yellow','zinc','tread','blacklead','rubber','iron','alloy','pipe','signal'):
            # First coat of spindrift. World normal matters, including on
            # smaller folds of steel, while the noise stays pinned to the part.
            def calc(op,a,b,x,y):
                n=new('Math',x,y)
                n.operation=op
                for i,v in enumerate((a,b)):
                    if isinstance(v,(float,int)): n.inputs[i].default_value=v
                    else: link(v,n.inputs[i])
                return n.outputs[0]
            dot=new('VectorMath',-649,-925)
            dot.operation='DOT_PRODUCT'
            geo=new('NewGeometry',-893,-921)
            link(geo.outputs['Normal'],dot.inputs[0])
            dot.inputs[1].default_value=(-.642,-.134,.754)
            exposure=mapv(dot.outputs['Value'],.262,.921,.0,.89,-446,-914)
            fleck=calc('ADD',n1,calc('MULTIPLY',n2,.692,-331,-998),-119,-943)
            cover=mapv(fleck,.566,.78,1.,.0,92,-807)
            mask=calc('MULTIPLY',exposure,cover,294,-503)
            col=mix(mask,col,(.481,.537,.596),478,664)
            m=bs.inputs['Metallic'].default_value
            if m:
                link(calc('MULTIPLY',m,calc('SUBTRACT',1.,mask,485,251),683,222),bs.inputs['Metallic'])
            gloss=calc('ADD',gloss,calc('MULTIPLY',mask,.26,476,-21),683,-19)
        link(col,bs.inputs['Base Color'])
        link(gloss,bs.inputs['Roughness'])
        b=new('Bump',-252,-94)
        b.inputs['Distance'].default_value=depth
        b.inputs['Strength'].default_value=.53 if not is_powder else .39
        link(n2,b.inputs['Height'])
        link(b.outputs['Normal'],bs.inputs['Normal'])
        bs.location=(924,543)
        nt.nodes.get('Material Output').location=(1277,543)


# Markings ----------------------------------------------------------------
# Small workshop stencil alphabet. Digits are points on a 6 x 8 grid.
GLYPHS={
    'A':'003860 1353','B':'00084867655404 5463615000','C':'6758180701105061',
    'D':'00084867615000','E':'68080060 0454','F':'000868 0454',
    'G':'67581807011050616434','H':'0008 6068 0464','I':'0868 3830 0060',
    'J':'0868 58511001','K':'0008 0368 2460','L':'080060',
    'M':'0008346860','N':'00086068','O':'185867615010010718',
    'P':'00084867655404','Q':'185867615010010718 3260','R':'00084867655404 3460',
    'S':'675818070514546361501001','T':'0868 3830','U':'080110506168',
    'V':'083068','W':'0800346068','X':'0860 0068',
    'Y':'083468 3430','Z':'08680060','1':'163830 1050',
    '2':'071858676554010060','3':'071858676544546361501001 2444','4':'50580464',
    '5':'680804546361501001','6':'6758180701105061635404','7':'086820',
    '8':'185867655414050718 1403011050616354','9':'0110506167581807051464','0':'185867615010010718',
    '-':'0464','/':'0068','.':'2030',
    ' ':'',
}

def ink(g,m,s,p,height,width=None,slant=0.,weight=.135):
    """Opaque screenprint on a solid enamel backing. Slight overlap at joints."""
    pitch=height*.907 if width is None else width/len(s)
    u=X*cos(slant)+Z*sin(slant)
    v=-X*sin(slant)+Z*cos(slant)
    for i,c in enumerate(s):
        center=V(p)+u*(pitch*(i-(len(s)-1)*.5))
        for j,w in enumerate(GLYPHS[c].split()):
            pts=[center+u*((int(x)-3)*pitch*.115)+v*((int(z)-4)*height/8)
                 for x,z in zip(w[::2],w[1::2])]
            for k,(a,b) in enumerate(zip(pts,pts[1:])):
                if (b-a).length<.00001: continue
                e=(b-a).normalized()*(height*weight*.5)
                side=e.cross(Y)
                delta=Y*(.000023*(j*8+k))
                a=a-e*.67-delta; b=b+e*.67-delta
                g.add(m,[a-side,b-side,b+side,a+side],[(0,1,2,3)])

def warning(g,x,y,z,w,tilt=0.):
    """Flammable liquid diamond with cut vinyl flame and UN class."""
    for j,(m,scale) in enumerate([('tread',1.02),('card',1),('warning',.927),('card',.844),('warning',.807)]):
        box(g,m,(x,y-(.008 if j else 0)-j*.0025,z),(w*.707*scale,.018 if j==0 else .003,w*.707*scale),.001,(0.,pi/4-tilt,0.))
    y-=.021
    flame=[(-.116,-.039),(.102,-.039),(.118,.033),(.092,.085),(.055,.122),
        (.053,.071),(.012,.114),(.026,.158),(-.036,.235),(-.027,.187),
        (-.082,.112),(-.084,.043),(-.124,.086),(-.145,.021)]
    g.add('card',[(x+a*w,y,z+b*w) for a,b in flame],[list(range(len(flame)))])
    box(g,'card',(x,y,z-.065*w),(.273*w,.0012,.016*w))
    ink(g,'card','3',(x,y,z-.237*w),w*.134,weight=.164)
    for s in (-1,1): nut(g,(x+s*.396*w,y,z),-Y,w*.017,False)

def labels():
    g=Batch('tank_identification')
    x=TX-.065; y=FRONT-.027
    # Slightly skewed replacement sign mounted on four studs.
    for s in (-1,1):
        for t in (-1,1):
            a=x+s*.417; b=1.225+t*.119
            rod(g,'iron',(a,y,b),(a,FRONT+.075,b),.022)
            nut(g,(a,y-.012,b),-Y,.011)
    box(g,'zinc',(x,y,1.225),(.888,.015,.292),.005,(0.,-.013,0.))
    box(g,'enamel',(x,y-.009,1.225),(.871,.008,.274),.003,(0.,-.013,0.))
    ink(g,'card','DIESEL',(x,y-.014,1.261),.126,.746,.013,.178)
    ink(g,'card','NO SMOKING',(x-.068,y-.014,1.13),.035,.484,.013,.163)
    ink(g,'yellow','17',(x+.279,y-.014,1.137),.044,.088,.013,.19)
    box(g,'primer',(x+.155,y-.015,1.137),(.009,.001,.052))
    for px,pz,span in [(TX+.873,1.278,.49),(TX-.27,.852,.275)]:
        y=FRONT-.047
        box(g,'iron',(px,y+.059,pz),(.145,.116,.129),.008)
        warning(g,px,y,pz,span,.028)
    # Orange flammable liquid number, hand amended inspection stamp
    x=TX+.136
    box(g,'rubber',(x,FRONT+.016,.845),(.365,.049,.239),.007)
    box(g,'remnant',(x,FRONT-.011,.845),(.341,.009,.215),.003)
    box(g,'rubber',(x,FRONT-.019,.844),(.345,.004,.01))
    for i,s in enumerate(('30','1202')):
        ink(g,'dark',s,(x,FRONT-.018,.898-i*.105),.07,len(s)*.064,weight=.179)
    for i,x in enumerate((TX-.47,TX+.458)):
        box(g,'card',(x,FRONT+.081,1.512),(.158,.219,.072),.004)
        ink(g,'dark',('D-2','ULS')[i],(x,FRONT-.03,1.516),.035,.11)
    # The new hazmat sticker was pasted over cracked enamel. Water
    # bleaches the exposed corners and peels long strips from that edge.
    rng=random.Random(SEED+237)
    x=TX+.136
    for i in range(4):
        up=bool(i%2)
        sign=1 if i<2 else -1
        z0=.845+(-.106 if not up else .106)
        for j in range(7):
            d=.124 if i in (0,3) else .069
            d*=rng.uniform(.28,1.)
            a=rng.uniform(.003,.049)
            h=rng.uniform(.009,.058)
            vs=[]
            for k in range(12):
                t=k/11
                dx=a+t*d
                dz=h*(1-t)**.53*rng.uniform(.34,1.08)
                p=V((x+sign*(.17-dx),FRONT-.01612-j*.00012-.00007*i,z0))
                vs.append([p,p+Z*(-dz if up else dz)])
            rows(g,rng.choice(('stain','tread','flake','primer','faded')),vs,False,False)
    # Bleeding screws and old gasket smears, avoiding the hazard number.
    for a,z,h in [(-.158,.923,.111),(.159,.934,.085),(.152,.808,.051)]:
        p=V((x+a,FRONT-.0196,z))
        nut(g,p,-Y,.009,False,'tread')
        g.add('rust',[p-X*.011,p-Z*h+X*.003,p+X*.01],[(0,1,2)])
    g.finish()


# Bulk tank ---------------------------------------------------------------
def tank():
    g=Batch('bulk')
    shell=[]
    for side in (-1,1):
        for j in (range(12,0,-1) if side<0 else range(1,13)):
            a=j*pi/24.1
            shell.append((side*(L-HEAD+HEAD*sin(a)),R*cos(a)))
        if side==-1:
            # Retain tight spacing over impact craters. Straight sections
            # between them need no subdivisions along the axis.
            xx=[-L+HEAD,-1.09,-.804]+[-.578+.034*j for j in range(22)]
            xx+=[.32]+[.477+.034*j for j in range(21)]+[L-HEAD]
            shell.extend([(x,R) for x in xx])
    rr=[]
    for x,rad in shell:
        ring=[]
        for j in range(96):
            a=j*tau/96
            r=rad-crush(x,a)
            ring.append((TX+x,TY-r*sin(a),TZ+r*cos(a)))
        rr.append(ring)
    rows(g,'salt',rr,cap=True)
    for i,t in enumerate(BANDS):
        x=TX+t
        cyl(g,'rust',(x,TY,TZ),R+.005,.088,X,96)
        cyl(g,'iron' if i!=2 else 'zinc',(x,TY,TZ),R+.017,.064,X,96,.004)
    for x in (TX-.88,TX+.88):
        box(g,'iron',(x,TY,.32),(.37,1.24,.38),.012)
        box(g,'zinc',(x,TY,.16),(.45,1.42,.072),.009)
    g.finish()


def manway():
    """End cap inspection flange. The bolted closure is below crown height and
    projects only far enough to catch light near the trailing edge of S1.
    """
    g=Batch('manway')
    p=V((TX-L,TY,TZ))
    cyl(g,'weld',p+X*.013,.352,.062,X,44,.008)
    cyl(g,'tread',p-X*.022,.356,.029,X,44,.004)
    cyl(g,'rubber',p-X*.039,.342,.015,X,44)
    cyl(g,'zinc',p-X*.057,.352,.032,X,44,.006)
    cyl(g,'salt',p-X*.071,.279,.024,X,40,.008)
    hoop(g,'weld',p-X*.086,X,.274,.007,40,6)
    for j in range(N_MANWAY_STUDS):
        a=tau*(j+.5)/N_MANWAY_STUDS
        q=p+Y*(.316*cos(a))+Z*(.316*sin(a))
        nut(g,q-X*.072,-X,.021,True,'alloy' if j%3 else 'rust')
        cyl(g,'tread',q-X*.098,.012,.038,X,9)
    # Hinges plus warm galvanized lifting grip
    tube(g,'alloy',bend([p+V((x,-.106,z)) for x,z in [(-.079,.104),(-.154,.104),(-.154,-.104),(-.079,-.104)]],.036,5),.015,10)
    for s in (-1,1):
        q=p+Y*.349+Z*.156*s
        box(g,'tread',q,(.202,.108,.084),.006)
        cyl(g,'alloy',q-X*.063,.027,.123,Z,12,.004)
        nut(g,q-X*.063+.062*Z,Z,.021)
    for j in range(N_WELD_DABS):
        t=pi/6+j*1.89/N_WELD_DABS
        q=p+.345*(-Y*cos(t)+Z*sin(t))
        clump(g,'stain' if j%3 else 'primer',q+X*.016,(.022,.018,.019),6,3,.269)
    clump(g,'crust',p+V((-.054,-.016,.351)),(.083,.166,.048),14,5,.18)
    for i in range(4):
        q=p+V((-.059,-.144+i*.088,-.315))
        icicle(g,q,.112+.052*cos(i*4.6),.011+.004*sin(i*5),i)
    # Small triangular hoisting eyes welded to shoulder, at different angles
    for t in (-1.038,.728)[:N_LIFT_LUGS]:
        a=V((TX+t,TY+.201,1.947))
        box(g,'iron',a-Z*.061,(.204,.095,.057),.011,(-.24,.0,.0))
        hoop(g,'tread',a+Z*.096,Y,.062,.023,22,8)
        for s in (-1,1):
            beam(g,'tread',a-X*.061*s+Z*.091,a-X*.084*s-Z*.058,.038,.046,.005)
            clump(g,'crust',a+X*.056*s+Z*.044,(.029,.028,.031),8,4,.177)
        clump(g,'snow',a+Z*.176,(.064,.031,.021),11,4,.18)
    g.finish()

def tank_data_plate():
    g=Batch('warranty_plate')
    # Stamped capacity plate behind rungs. Counterstamped with dates and serial.
    x,y,z=LAD+.021,FRONT-.019,1.209
    p=V((x,y,z))
    box(g,'weld',p+Y*.031,(.242,.077,.142),.007,(0,.022,0))
    box(g,'alloy',p-Y*.009,(.255,.014,.161),.004,(0,.022,0))
    box(g,'iron',p-Y*.017,(.231,.005,.146),.002,(0,.022,0))
    ink(g,'card','5000 L',p+V((0,-.021,.037)),.037,.203,-.022,.16)
    for i in range(N_DATAPLATE_LINES):
        for dx,w in ((-.053,.098),(.059,.074-.004*i)):
            box(g,'zinc',p+V((dx,-.02,-.006-i*.011)),(w,.003,.003))
    for s in (-1,1):
        for t in (-1,1): nut(g,p+V((s*.115,-.017,t*.066)),-Y,.007,False)
    for i,(u,t) in enumerate(((-.112,.092),(.106,.065),(.079,.031),(-.094,.05))):
        q=p+V((u,-.0217,.066))
        g.add('rust' if i%2 else 'stain',[q-X*.007,q-Z*t+X*.005,q+X*.009],[(0,1,2)])
    # Painted pattern on the bund curb under the ladder, interrupted by drain.
    x,y,z=LAD+.106,TY-1.237,.221
    ink(g,'card','17',(x-.07,y,z),.083,.135,.014,.198)
    for j in range(3):
        box(g,'faded',(x+.058+j*.051,y,z),(.023,.003,.093),0,(0,.451,0))
    # Dark rings of wet concrete at the drain and old overflow stain
    x=TX-1.289
    rng=random.Random(SEED+568)
    for j in range(17):
        dx=rng.uniform(-.082,.141)
        zz=.184-.22*abs(dx)
        h=rng.uniform(.043,.151)
        width=rng.uniform(.004,.026)
        row=[]
        for i in range(10):
            t=i/9.
            q=V((x+dx+rng.uniform(-.003,.003),y-.0009*j/17,zz-t*h))
            row.append([q-X*width*rng.uniform(.106,.563),q+X*width*rng.uniform(.13,.674)])
        rows(g,'oil' if not j%5 else 'spall',row,False,True,False,True)
    g.finish()

def hose_fittings():
    g=Batch('dry_break_and_bracket')
    x=TX+1.62
    y=FRONT-.224
    p=V((x+.116,y,1.043))
    # Dust cap, opposing cam handles, short lanyard to the stowed connector
    for s in (-1,1):
        a=p+X*(s*.061)
        box(g,'zinc',a+Z*.014,(.035,.045,.067),.004)
        nut(g,a-Y*.023,-Y,.013)
        tube(g,'alloy',bend([a,a+V((s*.044,.0,-.028)),a+V((s*.057,.012,-.144))],.023),.009,8)
        cyl(g,'tread',a+V((s*.055,.012,-.145)),.014,.066,(s*.07,.021,-1.),10)
    tube(g,'iron',bend([p+V((-.079,0,-.043)),p+V((-.111,0,-.227)),
        p+V((-.05,-.024,-.289)),p+V((.068,-.013,-.23)),p+V((.076,-.017,.104))],.107,6),.006,8)
    # Rain-streaked hanging saddle over the bracket, chewed rubber liner
    for i in range(7):
        a=V((x-.349+i*.0295,FRONT-.204,1.79+.015*sin(i*.523)))
        cyl(g,'zinc' if i in (0,6) else 'tread',a,.022,.064,Y,10)
    box(g,'iron',(x-.251,FRONT-.195,1.737),(.27,.048,.062),.007)
    box(g,'faded',(x-.251,FRONT-.224,1.742),(.21,.015,.047),.003)
    ink(g,'rubber','FILL',(x-.251,FRONT-.233,1.741),.026,.148)
    # Sleeve wrapped rough around the dry end, painted hatch marks
    for i in range(14):
        q=V((x+.111,y+.043,1.37))
        a=q+V((.0016*i,-.003*i,.018*i-.083))
        cyl(g,'rubber' if i%3 else 'tread',a,.051,.008,(-.034,.179,1.),14)
    g.finish()


# Paint damage ------------------------------------------------------------
def scars():
    """Gravity streaks and spalled paint follow the developed cylinder.
    The runs spread at the shoulder then split into narrow oily tails.
    """
    rng=random.Random(SKIN_SEED)
    g=Batch('weep_and_oxide')
    def streak(m,x,a,length,width,o=.004,amp=.012,n=23):
        rr=[]
        phase=rng.uniform(1,8)
        for j in range(n+1):
            t=j/n
            b=a+t*length
            dx=amp*(sin(t*7+phase)+.3*cos(t*16+phase)+.11*sin(t*61))
            h=width*(.24+.74*(1-t)**1.3)*rng.uniform(.57,1.21)
            if j in (0,n): h*=.2
            rr.append([skin(x+dx+s*h,b,o) for s in ((-1,0,1) if width>.03 else (-1,1))])
        rows(g,m,rr,False,True,False,True)
    for i,x in enumerate(BANDS):
        for s in (-1,1):
            a=.338+rng.random()*.45
            streak('flake',x+s*.047,a,1.98,.039,.003,.002,69)
            streak('stain',x+s*.04,a+.038,1.9,.027,.004,.003,64)
            for _ in range(4):
                start=rng.uniform(.52,1.74)
                streak(rng.choice(('rust','weld','stain')),x+s*.046,start,rng.uniform(.17,.73),rng.uniform(.009,.027),.005,.006)
    for i in range(N_BAND_SCARS):
        x=BANDS[i%len(BANDS)]+(.038 if i%3 else -.046)
        a=.78+rng.random()*1.13
        for j in range(3):
            streak(('primer','iron','weld')[j],x+.008*j,a+.02*j,.2-j*.029,.047-.01*j,.006+j*.00045,.011,13)
    for x,a,length in [(.325,.083,1.924),(.251,.26,1.126),(-.35,.044,1.749)][:N_DRIPS]:
        streak('stain',x,a,length,.074,.004,.012,87)
        streak('oil',x-.008,a+.014,length*.91,.022,.006,.017,63)
        for j in range(3):
            streak('wet',x+.026*j,a+.035,length*rng.uniform(.47,.93),.009,.007,.012,43)
    # The ladder side is the one repeatedly soaked by the pump. Heavy,
    # separated gravity runs fork below the work shelf and the clevis bolts.
    for j,(x,a,span,w) in enumerate(((-1.312,1.07,.79,.047),(-1.126,1.417,.878,.038),
            (-1.004,.753,.787,.033),(-.87,.757,.474,.037),(-.827,1.577,.73,.031),
            (.308,.532,.962,.059),(.49,.752,.566,.034))):
        streak('stain',x,a,span,w,.0061,.012,32)
        for k in (-1,1):
            streak(('oil','rust','primer','weld')[j%4],x+w*.31*k,a+.011,
                   span*rng.uniform(.73,1.17),w*.437,.0074+.00017*k,.007,22)
    for j in range(N_RUST_FLECKS):
        x=rng.choice(BANDS)+rng.uniform(-.138,.138)
        a=rng.uniform(.547,2.437)
        streak(rng.choice(('rust','weld','flake')),x,a,rng.uniform(.009,.097),rng.uniform(.002,.013),.006,.004,4)
    for s in (-1,1):
        for t in [L-HEAD,.945,.498]:
            # rolled girth welds
            x=TX+t*s
            hoop(g,'weld',(x,TY,TZ),X,R-.001,.011 if t==L-HEAD else .007,76,6)
            for _ in range(4):
                streak('rust',x-TX,.67+rng.random()*.95,rng.uniform(.19,.58),.01,.004,.004)
    g.finish()

def repairs():
    g=Batch('chafing')
    rng=random.Random(PATCH_SEED)
    # Impact abrasion on fore shoulder and old dent just over the fluid level.
    for cx,ca,sgn in ((-.22,1.127,1),(.807,1.786,-1)):
        # Oblique impacts from the uphill side. Only the deepest scores
        # reached the steel. Irregular islands of red ground show through.
        for i in range(23):
            start=rng.uniform(-.124,.034)
            length=rng.uniform(.017,.118)
            offset=rng.uniform(-.081,.089)
            depth=rng.uniform(.002,.009)
            rough=rng.uniform(.23,.65)
            material=rng.choice(('flake','stain','rust','tread','flake','primer'))
            rr=[]
            for j in range(10):
                t=j/9
                x=cx+start+length*t
                b=ca+offset+sgn*(x-cx)*rough+.0025*sin(i*3.4+t*8.1)
                h=depth*(.06+sin(t*pi)*rng.uniform(.25,1.34))
                rr.append([skin(x,b+h*k,.002+i*.000109) for k in (-1,1)])
            rows(g,material,rr,False,True)
    # Flaking oil paint on clamps and windward face of the ladder.
    for j in range(N_PAINT_CHIPS):
        x=LAD+.216*rng.choice((-1,1))
        z=rng.uniform(.25,1.989)
        a=rng.uniform(-1.39,1.12)
        ring=[]
        height=rng.uniform(.008,.047)
        for i in range(6):
            h=height*i/5
            k=(.04+.33*sin(i*pi/5))*rng.uniform(.431,1.23)
            ring.append([V((x+.0246*sin(a+s*k),RUNG_Y-.0246*cos(a+s*k),z+h)) for s in (-1,1)])
        rows(g,rng.choice(('tread','rust','primer','alloy')),ring,False,False)
    for i,t in enumerate(BANDS[:N_COTTERS]):
        # Clevis support and split retaining pins, each opened differently.
        a=skin(t,1.375 if i!=1 else 1.186,.018)-Y*.031+X*.057
        cyl(g,'tread',a,.023,.011,X,9)
        hoop(g,'brass',a+X*.01-Z*.028,Y,.011,.0034,12,5)
        for s in (-1,1):
            tube(g,'brass',[a+X*.009-Z*.022,a+X*.009+Z*.024,
                  a+V((.017,s*.021,.032+rng.uniform(-.014,.006)))],.0027,5)
    g.finish()


# Containment and barriers ------------------------------------------------
def broken_curb(g,p,d,length,scars):
    """Poured containment upstand with chunks knocked out of the outer top edge."""
    p,d=V(p),V(d)
    axis=Z.cross(d)
    lo=.061; hi=.331
    sections=[(.0,.021),(.017,.012)]
    for t,depth in scars:
        start=length*t
        sections.extend((start+dx*depth,h*depth) for dx,h in
                        [(-1.07,.18),(-.76,.53),(-.61,.883),(-.16,.646),(.036,1.),(.606,.739),(.79,.21),(1.0,.15)])
    sections.extend([(length-.018,.012),(length,.019)])
    for j,(dist,chip) in enumerate(sorted(sections)):
        shrink=.009 if j in (0,len(sections)-1) else 0.
        shape=[(-.07+shrink,lo),(.07-shrink,lo),(.07-shrink,hi-.009-shrink),
            (.059-shrink,hi-shrink),(-.07+chip+shrink,hi-shrink),
            (-.07+chip*.38+shrink,hi-chip*.42-shrink),(-.07+shrink,hi-chip*1.176-shrink)]
        rr=[p+d*dist+axis*w+Z*z for w,z in shape]
        if j:
            rows(g,'concrete',[prev,rr],True,False)
            if chip>.015 and shrink==0:
                g.indices[-3]=g.indices[-2]=g.slots.setdefault('spall',len(g.slots))
        else: g.add('concrete',rr,[list(reversed(range(len(rr))))])
        prev=rr
    g.add('concrete',prev,[list(range(len(rr)))])

def bund():
    g=Batch('containment')
    z=base.grade(TX,TY)
    box(g,'concrete',(TX,TY,z), (3.411,2.47,.24),.018)
    box(g,'iron',(TX,TY,z+.12), (3.173,2.204,.018),.004)
    broken_curb(g,(TX-1.556,TY-1.166,z),X,3.112,[(.053,.053),(.141,.071),(.726,.048)])
    broken_curb(g,(TX+1.556,TY+1.166,z),-X,3.112,[(.742,.059)])
    broken_curb(g,(TX+1.628,TY-1.239,z),Y,2.478,[(.056,.041)])
    broken_curb(g,(TX-1.628,TY+1.239,z),-Y,2.478,[(.932,.071)])
    # Weep holes and brass capped drain, retained on a wire.
    y=TY-1.236
    for x in (TX-1.487,TX-1.15,TX-.513,TX+.092,TX+1.212):
        cyl(g,'spall',(x,y-.001,.221),.037,.006,-Y,10)
        cyl(g,'dark',(x,y-.004,.221),.023,.006,-Y,10)
    x=TX-1.289
    p=V((x,y,.209))
    cyl(g,'rust',p,.078,.025,-Y,14)
    cyl(g,'iron',p-Y*.044,.052,.104,-Y,12)
    cyl(g,'brass',p-Y*.108,.061,.047,-Y,8)
    cyl(g,'pipe',p-Y*.132,.037,.019,-Y,6)
    tube(g,'tread',bend([p-Y*.133,p+V((.022,-.139,-.089)),
        p+V((.112,-.058,-.111)),p+V((.132,-.009,.046))],.06),.004,6)
    nut(g,p+V((.132,-.003,.046)),-Y,.012)
    for j in range(6):
        t=tau*j/6
        nut(g,p+V((.065*cos(t),-.011,.065*sin(t))),-Y,.009,False)
    # Black tide marks on inside of catch pan, spreading around both feet
    for i in range(2):
        x=TX+(-1.31 if i==0 else 1.268)
        clump(g,'wet',(x,TY-.742,.13),(.221,.327,.009),17,4,.21)
        for k in range(4):
            clump(g,'oil',(x+.116*sin(k),TY-.394+k*.143,.131),(.085,.123,.004),9,3,.26)
    g.finish()
    g=Batch('concrete_stops')
    for i,(x,y,h) in enumerate(CURBS[:N_CURBS]):
        v=V((.042*sin(i+1),.032*cos(i*.7),1.)).normalized()
        a=V((x,y,base.grade(x,y)))
        rod(g,'concrete',a-Z*.182,a+v*h,.137,14,.017)
        cyl(g,'spall',a+v*(h-.153),.14,.021,v,14)
        cyl(g,'yellow' if i!=2 else 'faded',a+v*(h-.113),.143,.098,v,14)
        cyl(g,'card',a+v*(h-.083),.144,.019,v,14)
        cyl(g,'iron',a+v*(h-.039),.138,.031,v,14)
        for j in range(3):
            c=a+v*(.137+.085*j)+V((.007+.022*cos(i+j),-.136,0))
            cyl(g,'spall',c,.018-j*.002,.015,-Y,8)
        for s in (-1,1):
            nut(g,a+v*(h-.109)+V((s*.112,-.085,0)),(s*.78,-.624,0.),.011,False,'iron')
    g.finish()


# Access and hold-downs ---------------------------------------------------
def ladder():
    g=Batch('access')
    y=RUNG_Y
    for s in (-1,1):
        x=LAD+s*.216
        tube(g,'yellow',bend([(x,y,.182),(x,y,2.382+.019*s),(x,TY-.1,2.382+.012*s),(x,TY-.1,1.87)],.19,9),.024,16)
        for z in (.708,1.547):
            beam(g,'zinc',(x,y,z),(x,TY-.5,z),.047,.042,.005)
            box(g,'iron',(x,y-.006,z),(.065,.062,.079),.006)
            nut(g,(x,y-.037,z),-Y,.015)
            cyl(g,'weld',(x,FRONT+.123,z),.065,.106,Y,14,.005)
        cyl(g,'rust',(x,y,.237),.035,.176)
        box(g,'tread',(x,y,.205),(.117,.151,.151),.007)
        for f in (-1,1): nut(g,(x+.041*f,y-.035,.281),Z,.013,False)
        # Black rubber grip, spiral of new yellow tape on one only
        cyl(g,'rubber',(x,y,2.098+.024*s),.028,.221,Z,14,.005)
        for k in range(6):
            cyl(g,'faded' if s<0 and k in (0,1,4) else 'tread',(x,y,2.031+.024*s+.027*k),.0295,.009,(0,-.083*s,1.),12)
        cyl(g,'zinc',(x,TY-.1,1.954),.039,.096)
        beam(g,'iron',(x,TY-.369,1.838),(x,TY-.369,1.991),.041)
    for j,z in enumerate(RUNG_Z):
        a=V((LAD-.23,y,z)); b=V((LAD+.23,y,z))
        if j==3: b.z-=.017
        rod(g,'tread' if j!=5 else 'alloy',a,b,.021,12)
        for s in (-1,1):
            p=(a if s<0 else b)
            cyl(g,'weld' if j!=5 else 'zinc',p-X*s*.047,.0255,.024,X,12)
            nut(g,p+X*s*.004,s*X,.015,False)
        for k in range(3):
            d=V((0,.017*sin(.925*k-1.22),.017*cos(.925*k-1.22)))
            rod(g,'alloy',a+d+X*.062,b+d-X*.062,.0055,6)
    # Expanded maintenance step on the upper saddle
    for s in (-1,1):
        x=LAD+.216*s
        box(g,'iron',(x,TY-.495,1.99),(.034,.822,.064),.005)
        beam(g,'zinc',(x,y,1.538),(x,TY-.595,1.975),.034,.044,.004)
    for j in range(16):
        box(g,'zinc' if j%3 else 'tread',(LAD,TY-.869+j*.049,2.026),(.457,.026,.036),.003)
    box(g,'iron',(LAD,TY-.901,2.008),(.476,.034,.073),.004)
    for s in (-1,1): nut(g,(LAD+s*.206,TY-.919,2.008),-Y,.012)
    g.finish()

def restraints():
    g=Batch('anchor_hardware')
    for i,t in enumerate(BANDS):
        x=TX+t
        for s in (-1,1):
            y=TY+s*.807
            # Tangential tails, clevis skid and threaded jack screws
            box(g,'iron',(x,y-s*.097,.561),(.064,.014,.624),.003,(-s*.267,0.,0.))
            a=V((x,y-s*.166,.401))
            box(g,'tread',a,(.128,.094,.047),.005)
            cyl(g,'alloy',a,.017,.371,Z,10)
            for z in (.25,.369,.442):
                cyl(g,'rust' if i==0 else 'zinc',(x,a.y,z),.034,.03,Z,6)
            box(g,'iron',(x,a.y,.229),(.134,.169,.055),.005)
        # Hasp buckle on tank front with pin and paired lugs
        a=skin(t,1.375 if i!=1 else 1.186,.018)
        tilt=-(.196 if i!=1 else .385)
        box(g,'tread',a,(.104,.041,.172),.006,(tilt,0.,0.))
        for sign in (-1,1):
            b=a+V((.029*sign,-.026,0))
            box(g,'zinc',b,(.022,.048,.093),.004,(tilt,0.,0.))
            rot=Euler((tilt,0.,0.)).to_matrix()
            nut(g,a+rot@V((0,-.02,-.066*sign)),rot@(-Y),.014)
        cyl(g,'alloy',a-Y*.031,.018,.121,X,12,.003)
    for x in (TX-.89,TX+.89):
        for y in (TY-.648,TY+.648):
            box(g,'iron',(x,y,.194),(.822,.156,.102),.006)
            for s in (-1,1):
                xx=x+s*.349
                nut(g,(xx,y-.044,.248),Z,.022)
        for s in (-1,1):
            box(g,'zinc',(x,TY+s*.613,.464),(.338,.082,.321),.014,(-s*.588,0.,0.))
            for f in (-1,1): nut(g,(x+f*.129,TY+s*.717,.522),s*Y,.021)
    g.finish()


# Filling and venting -----------------------------------------------------
def hatches():
    g=Batch('fill_housing')
    p=V((FILL,FILL_Y,FILL_Z))
    # Reinforced, cranked standpipe with compression dogs and weather hood.
    tube(g,'iron',bend([(FILL,TY,1.84),(FILL,TY,2.06),(FILL,FILL_Y,2.322),p],.087,5),.108,24)
    for x,y,r in [(FILL,TY,.191),(TX-.36,TY,.126),(VENT_X,TY,.113)]:
        cyl(g,'rust',(x,y,1.902),r+.016,.07,Z,24,.006)
        cyl(g,'zinc',(x,y,1.95),r,.046,Z,28,.006)
        cyl(g,'rubber',(x,y,1.977),r-.016,.014,Z,28)
        cyl(g,'tread',(x,y,1.996),r,.031,Z,28)
        for j in range(N_HATCH_STUDS if x==FILL else 6):
            t=tau*j/(N_HATCH_STUDS if x==FILL else 6)
            nut(g,(x+(r-.022)*cos(t),y+(r-.022)*sin(t),2.011),Z,.013,False)
    for z,r,h,m in [(-.127,.125,.039,'zinc'),(-.073,.143,.045,'brass'),
                     (-.037,.171,.037,'iron'),(-.013,.16,.019,'rubber'),
                     (.008,.175,.024,'signal'),(.043,.164,.062,'signal')]:
        cyl(g,m,p+Z*z,r,h,Z,28,.004)
    # Repacked braided gasket and white paint witness over the joint
    cyl(g,'tread',p-Z*.182,.116,.053,Z,22,.004)
    for j in range(3):
        cyl(g,'lag',p-Z*(.159+.017*j),.118,.009,Z,18)
    box(g,'card',p+V((-.061,-.157,-.012)),(.016,.015,.081),.002,(0.,.19,-.356))
    # D handle
    tube(g,'zinc',bend([p+V((i,0,j)) for i,j in [(-.087,.07),(-.087,.154),(.087,.154),(.087,.07)]],.033),.014)
    rod(g,'rubber',p+V((-.06,0,.154)),p+V((.06,0,.154)),.02,16)
    for s in (-1,1):
        for y in (-.086,.082):
            a=p+V((s*.143,y,.0))
            box(g,'zinc',a,(.055,.033,.111),.006)
            nut(g,a-Y*.017,-Y,.012)
            cyl(g,'brass',a+Z*.065,.02,.034,Z,6)
    box(g,'iron',p-Y*.161,(.075,.042,.091),.003)
    nut(g,p-Y*.181,-Y,.014)
    # Poppet pressure relief and protected auxiliary vent
    x=TX-.36
    cyl(g,'alloy',(x,TY,2.11),.061,.25,Z,18)
    for i in range(4):
        cyl(g,'zinc',(x,TY,2.153+.022*i),.088+.004*i,.012,Z,20)
    cyl(g,'brass',(x,TY,2.235),.107,.047,Z,20,.009)
    cyl(g,'iron',(x,TY,2.266),.025,.028,Z,8)
    x=VENT_X
    tube(g,'zinc',bend([(x,TY,1.888),(x,TY,2.804),(x+.259,TY,2.804),(x+.259,TY,2.529)],.128,7),.052,18)
    for z in (2.064,2.46,2.622):
        cyl(g,'tread',(x,TY,z),.067,.047,Z,20,.003)
    cyl(g,'rust',(x+.259,TY,2.534),.074,.071,Z,16,.005)
    cyl(g,'iron',(x+.259,TY,2.48),.062,.068,Z,16)
    for z in (2.483,2.445):
        cyl(g,'alloy',(x+.259,TY,z),.068,.009)
    for j in range(10):
        a=tau*j/10
        cyl(g,'zinc',(x+.259+.064*cos(a),TY+.064*sin(a),2.473),.003,.063,Z,6)
    # Patch of replacement insulation, clamp bands and stainless lacing
    cyl(g,'lag',(x,TY,2.265),.077,.33,Z,16,.012)
    for i in range(12):
        cyl(g,'flake' if i%4 else 'lime',(x,TY,2.133+i*.024),.079,.011,(.168,-.065,.99),12)
    for z in (2.145,2.25,2.385):
        cyl(g,'alloy',(x,TY,z),.082,.018)
        box(g,'iron',(x,TY-.079,z),(.023,.017,.024),.002)
    g.finish()

def hatch_hardware():
    """Anti-tamper catches, cable tie witness, laced vent insulation and a
    replaceable coarse mesh under the return of the gooseneck."""
    g=Batch('service_clasps')
    p=V((FILL,FILL_Y,FILL_Z))
    # Hinge knuckles project at one side of the cap, rather than a flush lid.
    for j in range(3):
        q=p-X*.17+Y*(.054*(j-1))
        cyl(g,'iron' if j==1 else 'zinc',q,.024,.052,Y,12,.004)
        box(g,'tread',q+V((.021,.0,-.042 if j==1 else .024)),(.046,.047,.045),.004)
    cyl(g,'brass',p-X*.17,.009,.188,Y,10)
    # Hardened steel keeper, captive lock and keyway on the front.
    u=p+V((-.118,-.143,-.017))
    box(g,'brass',u+V((.003,.019,.017)),(.036,.072,.084),.005,(0,-.185,-.296))
    tube(g,'alloy',bend([u+V((-.019,0,-.043)),u+V((-.019,0,.013)),u+V((.019,0,.013)),
                           u+V((.019,0,-.043))],.024,5),.007,9)
    box(g,'brass',u-Z*.058,(.065,.034,.059),.006,(.1,.037,-.087))
    box(g,'plum',u-Z*.049-Y*.018,(.064,.004,.011),.001)
    cyl(g,'dark',u-Z*.068-Y*.018,.006,.005,Y,9)
    # Remains of the manufacturer's wrap around the spout, nicked pliers scars
    v=p-Z*.232
    cyl(g,'zinc',v,.117,.043,Z,22,.003)
    for t in (-1,1): cyl(g,'rust',v+Z*(.02*t),.118,.006,Z,20)
    for j in range(8):
        a=j*tau/8+.154
        d=X*cos(a)+Y*sin(a)
        nut(g,v+d*.116,d,.009,False)
    box(g,'enamel',v-Y*.116,(.126,.017,.064),.005)
    ink(g,'card','D-2',v-Y*.126,.033,.093,weight=.181)
    for s in (-1,1): nut(g,v+V((s*.055,-.124,.0)),-Y,.006,False)
    # Diagonal tape repair. The folds flutter only in the loose ladder tail.
    x=VENT_X
    rr=[]
    for j in range(72):
        a=tau*j/22
        zz=2.129+.0038*j
        normal=X*cos(a)-Y*sin(a)
        r=.0815+.0012*sin(a*7.37)
        rr.append([V((x,TY,zz+v))+normal*(r+d) for d,v in
                   [(-.009,-.02),(.0,-.021),(.002,-.018),(.0,.024),(-.009,.025)]])
    rows(g,'lag',rr,True,False,True,True)
    for j in range(N_VENT_LACE):
        a=V((x,TY-.083,2.143+.073*j))
        for s in (-1,1):
            pin=a+X*(.029*s)
            box(g,'tread',pin,(.024,.015,.018),.003)
            nut(g,pin-Y*.008,-Y,.006,False)
            if j:
                rod(g,'alloy',pin-Y*.009,pin-Y*.009+V((-.058*s,0,-.073)),.0032,6)
    # Strainer cage
    q=V((x+.259,TY,2.464))
    for j in range(5):
        hoop(g,'tread',q+Z*(-.019+j*.012),Z,.064,.0026,16,5)
    for j in range(N_RAIN_HOLES):
        a=j*tau/N_RAIN_HOLES
        d=X*cos(a)+Y*sin(a)
        cyl(g,'alloy',q+d*.065,.0026,.067,Z,6)
    for j in range(5):
        a=q+V((-.033+j*.016,-.056,-.017))
        if j!=1: icicle(g,a,.017+.024*(.5+.5*sin(j*17)),.006,j)
    g.finish()


# Fuel train --------------------------------------------------------------
def union(g,p,d,r,m='brass'):
    cyl(g,'tread',p,r*1.33,r*2.64,d,12)
    cyl(g,m,p,r*1.55,r*1.44,d,8)
    cyl(g,'alloy',V(p)+V(d)*r*.63,r*1.62,r*.229,d,12)

def handwheel(g,p,normal,r,idx):
    """Forged bronze stopcock, spindle gland nut, four cast spokes."""
    p=V(p)
    d=V(normal).normalized()
    u=X if abs(d.x)<.4 else Y
    v=d.cross(u).normalized()
    u=v.cross(d)
    cyl(g,'brass',p,r*.669,r*.8,d,12,r*.097)
    cyl(g,'alloy',p+d*(r*.637),r*.384,r*.556,d,8)
    cyl(g,'brass',p+d*(r*.79),r*.157,r*1.535,d,10)
    o=p+d*(r*1.512)
    mat=('signal','signal','primer','faded','marine','signal')[idx%6]
    hoop(g,mat,o,d,r,r*.128,22,7)
    for j in range(4):
        a=idx*1.493+j*pi*.5
        q=o+r*(u*cos(a)+v*sin(a))
        rod(g,mat,o-d*(r*.109),q,r*.074,7)
    cyl(g,mat,o,r*.287,r*.345,d,12)
    nut(g,o+d*(r*.165),d,r*.162,False,'brass')

def sight():
    g=Batch('dial_gauge')
    x,y=GAUGE_X,GAUGE_Y
    for j,z in enumerate(SIGHT):
        a=V((x,y,z))
        tube(g,'pipe',bend([a,(x,TY-.404,z),(x+.336,TY-.404,z)],.104),.029,13)
        for t in (.102,.291):
            union(g,a+Y*t,Y,.03)
        # Worn valve wheels are both slightly out of true
        handwheel(g,a,(-.195+j*.32,-1.,.13-.325*j),.091-j*.012,j)
        cyl(g,'zinc',a,.042,.196,Z,12,.004)
        for s in (-1,1): cyl(g,'brass',a+Z*(.116*s),.034,.047,Z,8)
        if not j:
            cyl(g,'brass',a-Z*.153,.024,.066,Z,12)
            cyl(g,'tread',a-Z*.19,.031,.021,Z,8)
    middle=.5*sum(SIGHT)
    box(g,'tread',(x+.021,y+.017,middle),(.158,.054,.858),.007)
    box(g,'card',(x+.045,y-.015,middle),(.076,.014,.822),.004)
    box(g,'rubber',(x-.011,y-.018,middle),(.044,.021,.827),.004)
    for s in (-1,1):
        cyl(g,'alloy',(x-.005+s*.029,y-.044,middle),.007,.817,Z,8)
    for z in (.789,1.588):
        box(g,'tread',(x-.006,y-.027,z),(.089,.062,.036),.004)
        for s in (-1,1):
            nut(g,(x-.005+s*.029,y-.058,z),-Y,.007,False)
    cyl(g,'ice',(x-.005,y-.043,middle),.017,.808,Z,12)
    cyl(g,'marker',(x-.005,y-.045,1.001),.018,.459,Z,12)
    cyl(g,'warning',(x-.005,y-.044,1.24),.021,.061,Z,12)
    cyl(g,'alloy',(x-.005,y-.044,1.279),.02,.012)
    for i in range(25):
        z=.819+i*.031
        w=.043 if not i%4 else (.031 if not i%2 else .019)
        box(g,'dark' if i<20 else 'signal',(x+.016+.5*w,y-.023,z),(w,.0018,.006))
    for i,z in enumerate((.812,1.564)):
        ink(g,'rubber',('E','F')[i],(x+.071,y-.024,z),.027,.022,weight=.19)
    # cracked instrument hood and backing strut to end seam
    box(g,'zinc',(x,y-.011,1.841),(.228,.27,.024),.004,(.069,.017,.0))
    box(g,'tread',(x,y-.143,1.818),(.226,.015,.044),.002)
    beam(g,'iron',(x-.076,y+.098,1.83),(x+.156,TY-.319,1.61),.035,.047,.003)
    for z in (.887,1.447):
        beam(g,'zinc',(x+.066,y+.016,z),(TX-1.138,FRONT+.094,z),.029,.021,.002)
        nut(g,(x+.067,y-.021,z),-Y,.011)
    g.finish()

def fuel_lines():
    g=Batch('feed_and_return')
    for i,path in enumerate((OUT,BACK)):
        rad=.031 if i==0 else .022
        tube(g,'pipe' if not i else 'zinc',bend(path,.062,4),rad,12)
        for j,(aa,bb) in enumerate(zip(path,path[1:])):
            a,b=V(aa),V(bb)
            d=(b-a).normalized()
            if (b-a).length>.205:
                union(g,a+d*.097,d,rad,'brass' if j%3 else 'rust')
            if (b-a).length>.44:
                union(g,b-d*.12,d,rad,'zinc' if j%3 else 'brass')
        for end,axis in [(path[0],X if not i else Y),(path[-1],Y if not i else X)]:
            cyl(g,'tread',end,.079,.046,axis,16,.004)
    for k,(p,d) in enumerate([((TX+1.73,TY+.2,.639),X),((TX+2.46,-.416,.86),-Y),
                              ((GX+.314,-.542,.625),X),((GX+.136,TY+.47,1.403),Z)]):
        handwheel(g,p,d,.091-k*.004,k+2)
    # Two unequal spin-on filters, water-trap bowls and drains
    for i in range(N_FILTER):
        x=TX+1.925+.229*i; y=-.745; z=1.125
        cyl(g,'pipe',(x,y,z),.097,.126,Z,16,.009)
        cyl(g,'rubber',(x,y,z-.066),.093,.019,Z,18)
        cyl(g,'marine' if i else 'salt',(x,y,z-.221),.087,.303,Z,18,.008)
        for k in range(2):
            cyl(g,'zinc',(x,y,z-.308+k*.21),.092,.021,Z,18)
        cyl(g,'brass',(x,y,z-.391),.057,.067,Z,14,.011)
        cyl(g,'iron',(x,y,z-.444),.023,.045,Z,6)
        box(g,'card',(x,y-.086,z-.195),(.106,.007,.113),.003)
        ink(g,'dark','F'+str(i+1),(x,y-.091,z-.178),.031,.073)
        for j in range(4): box(g,'iron',(x,y-.091,z-.217-.008*j),(.071-j*.008,.002,.003))
        nut(g,(x,y,z+.061),Z,.018)
    # Erect on a shared angle and rail instead of suspending from the fuel lines
    box(g,'zinc',(TX+2.042,-.629,1.09),(.703,.074,.109),.005)
    for x in (TX+1.834,TX+2.325):
        box(g,'iron',(x,-.628,.587),(.052,.046,1.016),.004)
        box(g,'concrete',(x,-.628,.024),(.185,.21,.206),.016)
        box(g,'rust',(x,-.628,.153),(.13,.134,.055),.006)
    for i in range(2):
        tube(g,'blacklead' if i else 'rubber',bend([(TX+1.812+i*.277,-.62,1.126),
             (TX+1.851+i*.327,-.503,.33),(GX+.49+i*.107,GF-.328,.302),(GX+.53+i*.14,GF+.011,.418)],.139),.017,10)
    g.finish()

def hose():
    g=Batch('hose_reel')
    x=TX+1.62
    # Dry break at the end head. Hooked twice over the bracket
    start=(TX+1.378,TY-.216,1.421)
    coupling=(x+.059,TY-.216,1.421)
    rod(g,'pipe',start,coupling,.052,16)
    for a in (TX+1.481,x-.021): union(g,(a,TY-.216,1.421),X,.048)
    hosepts=[coupling,(x+.271,TY-.216,1.421),(x+.326,TY-.431,1.295),
             (x+.287,FRONT-.032,.795),(x+.116,FRONT-.103,.51),
             (x-.28,FRONT-.112,.445),(x-.491,FRONT-.108,.643),
             (x-.5,FRONT-.126,1.514),(x-.44,FRONT-.126,1.746),
             (x-.221,FRONT-.142,1.831),(x+.026,FRONT-.149,1.759),
             (x+.111,FRONT-.165,1.575),(x+.116,FRONT-.224,1.168)]
    tube(g,'blacklead',bend(hosepts,.178,6),.042,12)
    for a,b in zip(hosepts[:1],hosepts[1:2]):
        rod(g,'brass',a,V(a)+X*.107,.057,14)
    for i in range(2):
        xx=x-.347+i*.144
        beam(g,'zinc',(xx,TY-.481,1.468),(xx,FRONT-.204,1.745),.046,.061,.004)
        box(g,'iron',(xx,FRONT-.202,1.761),(.052,.027,.141),.004)
        nut(g,(xx,FRONT-.218,1.769))
    xx=x+.116; y=FRONT-.224
    for z,r,h,m in [(1.196,.052,.092,'tread'),(1.129,.059,.102,'brass'),(1.05,.071,.074,'aluminium'),(.997,.082,.053,'signal')]:
        cyl(g,m,(xx,y,z),r,h,Z,14,.005)
    for j in range(5): cyl(g,'alloy',(xx,y,1.147+.019*j),.061,.008,Z,12)
    box(g,'iron',(xx-.083,y,1.121),(.041,.042,.204),.007,(0.,-.29,0.))
    # Grounding lug and loose equipotential lead to copper ground stake
    a=V((TX-1.118,FRONT+.225,.589))
    box(g,'brass',a,(.074,.078,.086),.006)
    nut(g,a-Y*.04,-Y,.018)
    xx=PX[0]+.095
    stake=V((xx,FRONT+.008,.487))
    rod(g,'pipe',stake-Z*.672,stake,.02,12)
    cyl(g,'brass',stake,.031,.057,Z,8)
    nut(g,stake-Y*.028,-Y,.013,False)
    tube(g,'bond',bend([a-Y*.028,(a.x-.061,a.y-.209,.421),(xx+.198,FRONT-.027,.299),
                          (xx+.082,FRONT-.03,.335),stake],.139,6),.013,9)
    for i in range(2):
        tube(g,'rubber' if i else 'blacklead',bend([(GX+.735+i*.133,GF,.416),
             (GX+.755+i*.081,GF-.284,.275),(GX+.63+i*.183,GF-.399,.11),
             (GX+.249+i*.315,GF-.381,.115),(GX+.06+i*.26,GF-.325,-.133)],.114,5),.039-i*.006,10)
    g.finish()


# Generating set ----------------------------------------------------------
def generator():
    g=Batch('foundation')
    box(g,'concrete',(GX,GY,base.grade(GX,GY)),(GW+.22,GD+.24,.23),.022)
    box(g,'rubber',(GX,GY,.132),(GW-.051,GD-.047,.065),.009)
    for s in (-1,1):
        x=GX+s*(GW*.5-.137)
        box(g,'iron',(x,GY,.188),(.169,GD+.066,.158),.011)
        box(g,'dark',(x,GF-.028,.19),(.115,.021,.092),.004)
        for k in (-1,1):
            box(g,'tread',(x+s*.142,GY+k*.696,.141),(.173,.147,.038),.004)
            nut(g,(x+s*.183,GY+k*.696,.161),Z,.025)
        for z in (.155,.244):
            box(g,'tread',(GX,GY+s*.733,z),(GW,.097,.038),.006)
        box(g,'iron',(GX,GY+s*.713,.191),(GW,.073,.11),.005)
        for j in range(5):
            nut(g,(GX-.903+j*.453,GY+s*.75,.192),s*Y,.016)
        for y in (GY-.69,GY+.69):
            box(g,'iron',(x,y,.272),(.23,.191,.053),.006)
            box(g,'rubber',(x,y,.286),(.18,.121,.051),.007)
    g.finish()
    g=Batch('generator')
    box(g,'olive',(GX,GY,.905),(GW-.08,GD-.06,1.222),.033)
    box(g,'iron',(GX,GY,1.5),(GW+.047,GD+.031,.054),.011)
    box(g,'zinc',(GX,GY,1.54),(GW+.051,GD+.063,.08),.014)
    for s in (-1,1):
        # Vertical corner folds and a narrow drip return
        y=GY+s*(GD*.5-.02)
        box(g,'olive',(GX,y+s*.041,1.526),(GW+.06,.03,.055),.007)
        for k in (-1,1):
            x=GX+k*(GW*.5-.054)
            box(g,'olive',(x,y,.897),(.071,.086,1.231),.011)
            for z in (.379,1.448): nut(g,(x,y+.043*s,z),Y*s,.014)
        for i in range(N_PANEL//2):
            x=GX+.702*(i-1)
            e=1 if i!=2 else -1
            box(g,'dark',(x,y,.887),(.691,.049,1.15),.009)
            box(g,'olive' if i!=1 else 'zinc',(x,y+s*.017,.887),(.653,.035,1.108),.009)
            # Two greased hinge pins and a paddle latch per door
            for z in (.467,1.329):
                a=V((x-.327*e,y+s*.042,z))
                box(g,'tread',a,(.092,.028,.127),.004)
                cyl(g,'zinc',a+Y*s*.012,.018,.131,Z,10)
                cyl(g,'tread',a+Y*s*.013,.021,.054,Z,10)
                for k in (-1,1):
                    nut(g,a+X*.03*k+Y*s*.013,Y*s,.008,False)
            a=V((x+e*.192,y+s*.038,.448))
            box(g,'rubber',a,(.103,.019,.142),.008)
            box(g,'iron',a+Y*s*.011,(.066,.016,.116),.005)
            box(g,'zinc',a+Y*s*.029,(.044,.019,.075),.005,(-.18,0,0))
            cyl(g,'brass',a+Y*s*.042,.013,.016,Y,10)
            if i==1:
                for j in range(4):
                    box(g,'tread',(x-.247+.164*j,y+s*.035,.719),(.023,.016,.598),.006)
        for i in range(6):
            x=GX-.951+.392*i
            nut(g,(x,y+s*.057,1.524),Y*s,.011)
    for s in (-1,1):
        x=GX+s*1.115
        box(g,'outlet',(x,GY,.922),(.029,1.29,.879),.009)
        box(g,'olive',(x+s*.012,GY,.922),(.035,1.218,.834),.009)
        for j in range(11):
            box(g,'tread',(x+s*.034,GY-.525+.105*j,.938),(.024,.021,.724),.004)
    # Two panel radiators with a light catch along the rolled edges.
    for i in (0,2):
        x=GX+.702*(i-1)
        box(g,'dark',(x,GF-.025,.974),(.54,.048,.823),.014)
        for s in (-1,1):
            box(g,'tread',(x+s*.271,GF-.069,.978),(.027,.068,.84),.004)
            for z in (.591,1.348):
                nut(g,(x+s*.266,GF-.103,z),-Y,.01)
        for j in range(N_FINS//2):
            bad=(i,j) in DAMAGED_FINS
            z=.606+.046*j
            y=GF-.071
            if bad:
                sign=-1 if j%2 else 1
                box(g,'olive',(x+sign*.11,y-.008,z+.008),(.31,.074,.016),.003,(.5,.104*sign,.092))
                box(g,'tread',(x-sign*.207,y+.005,z-.023),(.124,.071,.018),.003,(.84,.28*sign,-.11))
            else:
                box(g,'outlet' if j in (4,9,16) else 'olive',(x,y,z),(.522,.074,.014),.003,(.5,0.,0.))
                rod(g,'tread' if j%4 else 'zinc',(x-.261,y-.032,z-.016),(x+.261,y-.032,z-.016),.0045,6)
        for j in range(6):
            box(g,'iron',(x-.225+.091*j,GF-.052,.981),(.006,.008,.805))
    # A silver replacement fin. Worn witness marks climb the outer
    # frame, where a mechanic levers off the panel for access.
    x=GX+.702
    for j in (2,3,7,12,15):
        h=.606+.046*j
        a=V((x,GF-.106,h-.014))
        rod(g,'alloy' if j in (7,15) else 'tread',a-X*.251,a+X*.247,.0064,7)
    p=V((x+.27,GF-.112,.977))
    box(g,'tread',p,(.04,.018,.732),.005)
    for k in range(3):
        a=p+Z*(k*.29-.29)
        nut(g,a-Y*.009,-Y,.009,False,'brass' if k!=2 else 'alloy')
        for j in range(4):
            w=a-Y*.0093+Z*(.021+j*.009)
            g.add('rust' if k==0 else 'flake',[w-X*.018,w+X*.016+Z*.008,w-X*.018+Z*.004],[(0,1,2)])
    # Shallow guard stapled to the leeward fold of the radiator.
    p=V((x+.22,GF-.14,1.187))
    a=p+X*.058
    tube(g,'zinc',bend([a+Y*.049+Z*.09,a+Z*.09,a-Z*.09,a+Y*.049-Z*.09],.021,3),.011,8)
    cyl(g,'rubber',a,.014,.107,Z,9)
    # Hot galvanized roof at the stack flange. Wind spreads oil soot
    # downwind in fine fans onto the bare wet steel.
    rng=random.Random(SEED+442)
    center=V((EX,EY,1.581))
    cyl(g,'wet',center,.284,.003,Z,32)
    for j in range(21):
        angle=.224+rng.uniform(-.61,.58)
        u=X*cos(angle)+Y*sin(angle)
        v=Z.cross(u)
        r=rng.uniform(.31,.53)
        a=center+u*.182+Z*(.002+j*.00006)
        g.add('burnt' if j%3 else 'smoke',[a-v*.032, a+u*(r-.182), a+v*.048],[(0,1,2)])
    g.finish()

def motor_shudder():
    # Key only the spring-mounted body and its fittings. The skids, rigid
    # stack and the exhaust outlet survey point are kept stationary.
    parts=[COLL.objects[PFX+k] for k in ('generator','controls','soundproofing_snow')]
    for f in range(-1,123):
        sag=exp(-((f-71)/3.89)**2)
        phase=1.956*f-.76*sag+.13*sin(.287*f)
        delta=V((.00161*cos(phase),.00062*sin(phase+.15),.00179*sin(phase)))
        for ob in parts:
            ob.location=delta*(1+.43*sag+.083*sin(.792*f))
            ob.keyframe_insert(data_path='location',frame=f)

def controls():
    g=Batch('controls')
    # Start / stop controller and service counter, guarded mushroom.
    x=GX
    p=V((x,GF-.063,1.119))
    box(g,'iron',p,(.494,.086,.501),.017)
    box(g,'enamel',p-Y*.047,(.451,.026,.45),.009)
    for s in (-1,1):
        for k in (-1,1): nut(g,p+V((.205*s,-.061,k*.197)),-Y,.011)
    box(g,'blacklead',p+V((-.056,-.069,.092)),(.242,.033,.103),.006)
    box(g,'tread',p+V((-.056,-.086,.092)),(.211,.008,.079),.003)
    ink(g,'card','06174',(x-.056,GF-.154,1.212),.046,.173)
    ink(g,'card','H',(x+.119,GF-.124,1.211),.031,.029)
    for j in range(4):
        a=p+V((-.127+.085*j,-.079,-.023))
        cyl(g,'tread',a,.029,.051,-Y,12)
        cyl(g,['card','bond','primer','signal'][j],a-Y*.027,.019,.02,-Y,12,.003)
    ink(g,'card','START   STOP',(x,GF-.125,1.012),.021,.285)
    box(g,'card',(x,GF-.033,.758),(.384,.043,.147),.004)
    ink(g,'rubber','GEN  17',(x,GF-.057,.781),.051,.288,weight=.172)
    ink(g,'dark','AUTO  48 V',(x,GF-.057,.717),.024,.251,weight=.16)
    p=V((GX+.471,GF-.042,.443))
    box(g,'tread',p,(.128,.066,.132),.011)
    cyl(g,'yellow',p-Y*.036,.063,.034,-Y,16)
    cyl(g,'iron',p-Y*.062,.026,.063,-Y,14)
    cyl(g,'signal',p-Y*.096,.047,.038,-Y,16,.009)
    # Shielded low power pilot lights on upper right corner, visible past tank.
    p=V((GX+.861,GF-.05,1.422))
    box(g,'iron',p,(.299,.119,.089),.007)
    box(g,'tread',p+V((0.,-.043,.053)),(.329,.156,.025),.004,(.109,0.,0.))
    for i,(c,peak) in enumerate((('green',1.88),('amber',1.65))):
        a=p+V((-.092+.121*i,-.064,.0))
        cyl(g,'zinc',a,.034,.023,-Y,12,.003)
        cyl(g,'blacklead',a-Y*.012,.028,.023,-Y,12)
        cyl(g,c,a-Y*.026,.0185,.017,-Y,14,.004)
        ink(g,'card',('RUN','AUX')[i],a+X*.066,.018,.049,weight=.169)
        sock=M[c].node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
        keys=base.POWER_KEYS if not i else ((1,.28),(31,.25),(47,.34),(64,.29),(68,1),(73,.59),(76,1),(87,.39),(91,.26),(120,.27))
        for f,intensity in keys:
            sock.default_value=peak*intensity
            sock.keyframe_insert(data_path='default_value',frame=f)
    for x in (GX-.831,GX+.81):
        box(g,'card',(x,GF-.035,.464),(.192,.045,.095),.004)
        ink(g,'dark','AIR' if x<GX else 'HOT',(x,GF-.059,.468),.043,.133,weight=.166)
    g.finish()

def silencer_guard():
    """Standoff cage around the hot pot with rolled lips on the slots.
    Leave the upper clamp and flapper exposed and the hot skin snow free.
    """
    g=Batch('burn_guard')
    p=V((EX,EY,1.879))
    for j in range(N_HEAT_GUARD):
        a=tau*j/N_HEAT_GUARD
        d=V((cos(a),sin(a),0))
        q=p+d*.191
        box(g,'pipe' if j%4 else 'zinc',q,(.007,.017,.496),.002,(0.,0.,a))
        if j%4==0:
            for side in (-1,1):
                p0=q+Z*(.191*side)
                rod(g,'iron',p0,p0-d*.027,.019,10)
                nut(g,p0+d*.004,d,.012)
    for j in range(N_HEAT_SLOTS+1):
        z=1.637+.061*j
        rad=.193
        h=.014 if j in (0,N_HEAT_SLOTS) else .008
        rr=[]
        for k in range(N_HEAT_GUARD+1):
            a=tau*k/N_HEAT_GUARD
            rr.append([(EX+r*cos(a),EY+r*sin(a),z+dz) for r,dz in
                      [(rad-.006,-h),(rad+.001,-h),(rad+.003,-h+.003),(rad+.003,h),(rad-.006,h)]])
        rows(g,'zinc' if j%3==1 else 'pipe',rr,True,False,False,True)
    # Heat stain on the base and a faded caution panel
    cyl(g,'burnt',(EX,EY,1.584),.223,.016,Z,28)
    box(g,'rust',(EX,EY-.195,1.897),(.158,.02,.112),.005)
    box(g,'yellow',(EX,EY-.207,1.897),(.147,.006,.101),.002)
    ink(g,'dark','HOT',(EX,EY-.211,1.898),.041,.121,weight=.183)
    g.finish()

def strainer_readout():
    """Mechanical pressure indication on the filter manifold with a small
    damping loop and armored lead back to the service panel."""
    g=Batch('strainer_head')
    p=V((TX+2.268,-.832,1.421))
    a=V((p.x,-.745,1.125))
    tube(g,'pipe',bend([a,a+Z*.107,p-Z*.167,p-Z*.039],.039,5),.016,12)
    union(g,a+Z*.058,Z,.019)
    cyl(g,'brass',p-Z*.128,.023,.055,Z,8)
    cyl(g,'iron',p,.111,.093,-Y,28,.006)
    cyl(g,'alloy',p-Y*.049,.108,.019,-Y,32,.004)
    cyl(g,'card',p-Y*.061,.093,.007,-Y,32)
    hoop(g,'tread',p-Y*.062,Y,.095,.006,28,6)
    for j in range(N_MANOMETER_TICKS):
        t=(j/(N_MANOMETER_TICKS-1)-.5)*4.37
        d=X*sin(t)+Z*cos(t)
        rod(g,'signal' if j>17 else 'rubber',p-Y*.065+d*(.057 if j%5==1 else .069),
            p-Y*.065+d*.081,.0028 if j%5==1 else .0019,5)
    for j in range(N_MANOMETER_LUGS):
        a=pi/4+tau*j/N_MANOMETER_LUGS
        nut(g,p+X*(.101*cos(a))+Z*(.101*sin(a))-Y*.058,-Y,.006,False)
    for i,txt in enumerate(('0','2','4')):
        t=(i-1)*1.92
        ink(g,'dark',txt,p-Y*.065+.046*(X*sin(t)+Z*cos(t)),.015,.014,weight=.172)
    ink(g,'dark','BAR',p-Y*.066-Z*.042,.012,.036,weight=.181)
    q=p-Y*.07
    cyl(g,'iron',q,.011,.017,Y,12)
    rod(g,'warning',q+V((.014,0.,-.019)),q+V((-.048,0,.058)),.0046,6)
    # Shielding high on the dial and standoff clip for its lead
    clump(g,'snow',p+Z*.104,(.097,.062,.033),13,6,.138)
    a=p+Y*.044
    cyl(g,'tread',a,.029,.083,Y,10)
    cable=bend([a,a+Y*.131,a+V((-.067,.215,-.222)),a+V((-.375,.32,-.216)),
                 (GX+.143,GF-.289,1.293),(GX+.143,GF-.065,1.286)],.104,5)
    tube(g,'blacklead',cable,.011,9)
    for j in range(N_SENDER_CLAMPS):
        i=2+j*5
        cyl(g,'iron' if j%2 else 'zinc',cable[i],.014,.024,cable[i+1]-cable[i-1],10)
    g.finish()


# Bridge and elbow support ------------------------------------------------
def station(d):
    if d<=ARC_IN:
        p=A+X*d; u=X
    elif d<ARC_OUT:
        a=(d-ARC_IN)/RADIUS
        u=X*cos(a)+Y*sin(a)
        p=A+X*ARC_IN+RADIUS*(X*sin(a)+Y*(1-cos(a)))
    else:
        p=C-AXIS*(RUN-d); u=AXIS
        # roll in to tower entry, zero first derivative across the port
        if d>RUN-.398:
            t=(d-RUN+.398)/.398
            slope=AXIS.x/AXIS.y
            left=Z.cross(AXIS)
            p+=left*(slope*.398*t*t*(t-1))
            u=(AXIS+left*(slope*t*(3*t-2))).normalized()
    return p,u,Z.cross(u)

def track(d,w=0,z=0):
    p,u,n=station(d)
    # A local twist of the outer channel between sound splice plates.
    # Its edges remain seated against the bolted ends of the rungs.
    if 1.116<d<1.665 and abs(w)>.146:
        z+=w*.053*sin(pi*(d-1.116)/.549)**2
    return p+w*n+z*Z

def xbeam(g,m,d,w,z,wd,h,depth,b=.0):
    p,u,n=station(d)
    box(g,m,p+w*n+z*Z,(wd,depth,h),b,(0,0,atan2(u.y,u.x)))

def channels():
    """Folded channel, punched through (including return edge on the slots)."""
    g=Batch('tray_punched_channel')
    for side in (-1,1):
        w=side*(base.TRAY_WIDTH*.5-.004)
        # Build strips just above and below slots, bridge full height between holes.
        def web(d0,d1,l0,h0,l1,h1,m='zinc'):
            rr=[[track(d,w+u,k) for u,k in [(-.003,lo),(.003,lo),(.003,hi),(-.003,hi)]]
                for d,lo,hi in [(d0,l0,h0),(d1,l1,h1)]]
            rows(g,m,rr,True,False)
        hi,lo=-.004,-.075
        stop=RUN-.313
        ds=[.005,.083,.19,.296,.394,.49,.537,.578,.619,.66,.701,.742,.787]
        ds.extend(.87+i*.116 for i in range(22) if .87+i*.116<stop-.037)
        ds.append(stop)
        for a,b in zip(ds,ds[1:]):
            if b-a<.078:
                web(a,b,lo,hi,lo,hi)
                continue
            c=(a+b)*.5
            dh=.011
            for s in (-1,1):
                z=-.039
                l,h=(z+dh,hi) if s==1 else (lo,z-dh)
                web(c-.021,c+.021,l,h,l,h)
                for k in (-1,1):
                    x=c+k*.021
                    x1=x+k*.008
                    web(x,x1,l,h,l-.007 if s==1 else l,h if s==1 else h+.007)
            web(a,c-.029,lo,hi,lo,hi)
            web(c+.029,b,lo,hi,lo,hi)
        # Folded flanges with a curled outer edge
        for z,ww in [(hi-.001,.019),(lo+.002,.024)]:
            rr=[]
            for d in ds:
                rr.append([track(d,w+side*dw,z+dz) for dw,dz in
                           [(-ww,-.002),(.002,-.002),(.004,.0),(.002,.002),(-ww,.002)]])
            rows(g,'alloy',rr,True,False,True,side<0)
        # Bend splices, washers and the locking pin catches
        for d in (.045,.431,.856,1.721,2.872):
            p,u,n=station(d)
            xbeam(g,'tread' if d==.431 else 'zinc',d,side*.171,-.039,.071,.073,.007,.002)
            for z in (-.063,-.017):
                nut(g,p+n*(side*.175)+Z*z,n*side,.0093)
        # turned-down mounting tabs, open last rung for the hand-off to MAST
        u=AXIS; n=Z.cross(u)
        pt=C-AXIS*(RUN-stop)+n*w-Z*.043
        for dz in (0,.02):
            beam(g,'zinc',pt-Z*dz,V((C.x+side*-.15,C.y-.017,C.z-.041))-Z*dz,.016,.022,.003)
    for i,d in enumerate(RUNG_D):
        xbeam(g,'tread' if i%5 else 'zinc',d,0,-.042,.043,.047,.329,.003)
        xbeam(g,'iron',d,0,-.063,.027,.008,.318)
        xbeam(g,'blacklead',d,0,-.016,.051,.007,.293)
    g.finish()

def coax():
    g=Batch('coax')
    knots=[0.,.015]+RUNG_D+[RUN-.014,RUN]
    # Dips between clips, raised take-up section over the cranked corner
    grid=[]
    for a,b in zip(knots,knots[1:]):
        n=1 if b-a<.04 else (6 if (.39<a<.8 or a>RUN-.52) else 3)
        for j in range(n):
            grid.append((a+(b-a)*j/n,j/n))
    grid.append((RUN,0))
    for i in range(N_JACKETS):
        w=base.TRAY_PORTS[i][1]-A.y
        def xyz(d,t):
            env=min(1,d/.18,(RUN-d)/.19)
            dz=.012*(1+i%3)*exp(-((d-.613-.009*i)/.139)**2)
            dz+=.004*(1+sin(d*6+i*.57))-.009*sin(pi*t)
            sway=.0031*sin(d*6+.68*i)+.0014*cos(d*14+i)
            return track(d,w+sway*env,dz*env)
        pts=[xyz(d,t) for d,t in grid]
        pts[:2]=[V(base.TRAY_PORTS[i]),V(base.TRAY_PORTS[i])+X*.015]
        pts[-2:]=[V(base.MAST_PORTS[-1-i])-Y*.014,V(base.MAST_PORTS[-1-i])]
        tube(g,('rubber','blacklead','viton','rubber','rubber','smoke','blacklead','rubber')[i],pts,base.FEED_D*.5,8,False)
        for j,mid,length,mat in REPAIRS:
            if j!=i: continue
            def at(d):
                a,b=next((a,b) for a,b in zip(knots,knots[1:]) if a<=d<=b)
                return xyz(d,(d-a)/(b-a))
            tube(g,mat,[at(mid+length*(i/6-.5)) for i in range(7)],.0167,12)
            for k in range(N_SLEEVE_RINGS):
                pos=mid+length*(k/(N_SLEEVE_RINGS-1)-.5)
                rod(g,'iron' if k in (0,N_SLEEVE_RINGS-1) else 'blacklead',at(pos-.004),at(pos+.004),.018,10)
        for d in (.11+i*.007,RUN-.037):
            pos=xyz(d,.47)
            cyl(g,('marker','card','yellow','marine')[i%4],pos,.0149,.023,station(d)[1],10)
    for j in range(N_CLIPS):
        d=RUNG_D[CLIP_I[j]]
        z=.021+.021*exp(-((d-.66)/.137)**2)
        xbeam(g,'smoke',d,0,z,.042,.011,.293,.002)
        xbeam(g,'zinc' if j%3 else 'alloy',d,0,z+.008,.036,.008,.322,.002)
        for s in (-1,1):
            xbeam(g,'tread',d,s*.149,z*.44,.035,z+.016,.016)
            nut(g,track(d,s*.149,z+.012),Z,.008,False)
        if j in TIE_CLIPS:
            xbeam(g,'rubber',d,-.163,.004,.013,.032,.027)
            xbeam(g,'rubber',d,-.176,-.031,.013,.061,.007)
    # Slung return pair beneath the rungs, taped together at five banks.
    for i in range(2):
        return_cable(i)
        for d in (.048,RUN-.046):
            xbeam(g,'iron',d,-.092+i*.027,-.068,.04,.025,.024,.002)
            nut(g,track(d,-.092+i*.027,-.082),-Z,.007,False)
    for d in RETURN_KNOTS:
        for s in (-1,1):
            xbeam(g,'iron',d,-.08+.042*s,-.079,.018,.062,.006)
        xbeam(g,'zinc',d,-.08,-.108,.018,.006,.089)
        for w in (-.121,-.039): nut(g,track(d,w,-.11),-Z,.007,False)
    g.finish()

def support():
    g=Batch('elbow_trestle')
    foot=B+V((-.095,.071,0))
    foot.z=base.grade(foot.x,foot.y)
    box(g,'concrete',foot,(.352,.348,.388),.024)
    box(g,'rust',foot+Z*.196,(.253,.247,.015),.005)
    box(g,'tread',foot+Z*.216,(.242,.237,.032),.005)
    for x in (-.089,.089):
        for y in (-.086,.086): nut(g,foot+X*x+Y*y+Z*.232,Z,.022)
    # Paired angles make a built-up post with recurring bolted spacers
    for s in (-1,1):
        box(g,'iron',foot+V((s*.047,0,1.203)),(.012,.122,1.966),.003)
        box(g,'zinc',foot+V((s*.032,-.056*s,1.203)),(.033,.011,1.966),.002)
    for j,h in enumerate((.264,.43,.782,1.21,1.64,1.98,2.128)):
        box(g,'tread',foot+Z*h,(.112,.091,.075),.004)
        for d in (-X,X):
            nut(g,foot+Z*h+d*.056,d,.012)
    box(g,'zinc',foot+Z*2.197,(.244,.201,.052),.006,(0,0,.26))
    # Two pairs of knee braces and a pair of corner gussets.
    for s in (-1,1):
        for d in (.208,.961):
            t=track(d,s*.077,-.068)
            a=foot+V((s*.043,0,1.833))
            beam(g,'iron',a,t,.034,.04,.003)
            beam(g,'alloy',a-Y*.019,t-Y*.019,.049,.006,.001)
            nut(g,t-Y*.024,-Y,.011)
        beam(g,'zinc',foot+Z*1.96,foot+V((.062,s*.094,2.19)),.042,.033,.003)
    # Earthing strap and sheathing down back of post
    tube(g,'bond',bend([track(.372,.049,-.066),(foot.x-.084,foot.y+.019,2.03),
                         (foot.x-.081,foot.y+.035,.403),(foot.x-.107,foot.y+.057,.286),
                         (foot.x-.113,foot.y+.117,.026)],.053),.012,10)
    for z in (.424,.782,1.21,1.64,1.975):
        box(g,'alloy',foot+V((-.068,.033,z)),(.063,.044,.022),.004)
        nut(g,foot+V((-.1,.033,z)),-X,.008,False)
    for j,(h,w,c) in enumerate(((1.548,.048,'faded'),(1.498,.013,'yellow'),(.585,.068,'primer'))):
        box(g,c,foot+Z*h,(.116,.131,w),.004)
    g.finish()

def bridge():
    channels()
    coax()
    support()

def tray_detail():
    """Bond across the splice, bar stock terminals and remaining route markers."""
    g=Batch('route_marker')
    # Original braid bridges two separate steel sections of the ladder tray.
    a=track(.053,-.175,-.034)
    b=track(.411,-.175,-.034)
    path=[a.lerp(b,i/18)+V((0,-.004*sin(i*.77),-.032*sin(pi*i/18))) for i in range(19)]
    for i in range(3):
        pp=[p+V((0,.0015*sin(j*pi*.79+2*i),.004*(i-1)+.001*cos(j*pi*.79+2*i))) for j,p in enumerate(path)]
        tube(g,'brass' if i!=1 else 'faded',pp,.0028,6)
    for i,p in enumerate((a,b)):
        cyl(g,'brass',p,.018,.009,-Y,14)
        nut(g,p-Y*.005,-Y,.008,False)
        s=1 if i==0 else -1
        rod(g,'tread',p+X*s*.011,p+X*s*.048-Z*.013,.009,10)
    for i,mid in enumerate((.119,.252,.354,.96,1.924)):
        xbeam(g,'marine' if i==1 else 'sulfur',mid,-.164,-.007,.016,.017,.016,.001)
    # Self-laminating pair numbers on the visible outer cable
    for d,col in ((.083,'card'),(.115,'marine'),(.327,'yellow'),(1.249,'marker')):
        p=track(d,-.126,.003)
        cyl(g,col,p,.0161,.026,station(d)[1],12)
    # Replaced clip shim and used ends of nylon ties.
    for j,d in enumerate((.043,.22,.381,.823,.956)):
        a=track(d,-.158,.026)
        tube(g,'blacklead',bend([a,a+Z*.029,a+Z*.039+X*(.027+.018*sin(j*5.7))],.014,3),.0034,6)
        box(g,'tread',a,(.019,.021,.016),.001)
    g.finish()

    g=Batch('bond_plate')
    foot=B+V((-.095,.071,0))
    foot.z=base.grade(foot.x,foot.y)
    x,y=foot.x,foot.y
    # Ground lug and paper witness stripe. Braided jumper can be removed for tests.
    u=foot+V((-.033,-.078,1.706))
    v=foot+V((-.033,-.078,1.305))
    for p in (u,v):
        box(g,'tread',p+Y*.017,(.083,.053,.097),.006)
        box(g,'brass',p-Y*.012,(.048,.013,.089),.004)
        cyl(g,'iron',p-Y*.016,.018,.02,Y,10)
        nut(g,p-Y*.028,-Y,.013,True,'brass')
        box(g,'warning',p+V((-.006,-.041,.0)),(.005,.002,.027),.0006,(0,-.38,0))
    # Yellow tracer over green insulation
    cable=bend([u,u+V((-.072,-.013,-.06)),V((x-.118,y-.081,1.51)),v+V((-.037,-.011,.045)),v],.061,5)
    tube(g,'bond',cable,.012,11)
    tube(g,'yellow',[q-Y*.0105-X*.004 for q in cable],.0021,5)
    for i in (1,4,9,13,16):
        d=(cable[i+1]-cable[i-1]).normalized()
        cyl(g,'tread' if i in (1,16) else 'sulfur',cable[i],.0138,.014,d,12)
    # Earthing symbol on an etched enamel flag
    p=foot+V((.008,-.067,1.403))
    box(g,'iron',p,(.122,.021,.104),.005)
    box(g,'card',p-Y*.011,(.107,.009,.091),.003)
    cyl(g,'bond',p-Y*.018,.039,.008,-Y,18)
    box(g,'card',p+V((0,-.023,.012)),(.007,.002,.028))
    for i in range(3):
        box(g,'card',p+V((0,-.023,-.003-i*.009)),(.049-i*.013,.002,.005))
    for s in (-1,1):
        nut(g,p+V((s*.045,-.016,.03*s)),-Y,.006,False)
    # Asset strip on the face below the splice.
    p=foot+V((-.002,-.062,.972))
    box(g,'tread',p,(.12,.016,.179),.004)
    box(g,'card',p-Y*.009,(.097,.003,.158),.001)
    ink(g,'enamel','17',p+V((0,-.011,.041)),.042,.077,-.018,weight=.185)
    ink(g,'rubber','TR 1',p+V((0,-.011,-.051)),.019,.079,weight=.153)
    for j in range(17):
        width=.0015+.00147*(j%3==0 or j==4)
        box(g,'dark',p+V((-.038+.0046*j,-.011,-.006)),(width,.001,.038))
    for s in (-1,1):
        nut(g,p+V((s*.052,-.009,.074*s)),-Y,.005,False)
    # Differential corrosion beneath the splice plates and potting compound.
    rng=random.Random(TRAY_SEED+56)
    for j,z in enumerate((.417,.781,1.21,1.64,1.971)):
        for k in range(4):
            a=foot+V((-.053,-.044+k*.021,z-.021))
            length=rng.uniform(.044,.179)
            vs=[]
            for i in range(7):
                q=a-Z*(i*length/6)+Y*rng.uniform(-.002,.002)-X*.0007
                vs.append([q-Y*.003*(1-i/7),q+Y*.005*(1-i/7)])
            rows(g,'weld' if k%2 else 'rust',vs,False,False)
        if j in (1,2,4):
            clump(g,'crust',foot+V((-.083,.042,z+.014)),(.025,.024,.026),9,5,.176)
    for j in range(9):
        a=foot+V((-.052,-.057,rng.uniform(.338,1.909)))
        for k in range(rng.randint(3,8)):
            p=a+V((-.003*rng.random(),rng.uniform(-.008,.008),rng.uniform(-.047,.042)))
            clump(g,'crust' if k%4 else 'snow',p,(rng.uniform(.006,.012),
                 rng.uniform(.01,.021),rng.uniform(.013,.029)),7,3,.285)
    coat(g,[(x-.082,y+.033,.411+j*.035) for j in range(45)],.012,.012,-X-Y*.263,13)
    # pressed foot cleats
    for s in (-1,1):
        x1=x+s*.054
        plate(g,'iron',[(x1,y-.053,.218),(x1+s*.055,y-.053,.219),(x1,y-.053,.39)],Y*.008)
        clump(g,'snow',(x1,y-.083,.248),(.064,.077,.037),13,6,.192)
    g.finish()

def splice_finish():
    """Drilled splice plates seen edge on in S2, broken paint and frost."""
    g=Batch('splice_detail')
    # Thin washer, through-stud and dark recessed drive at each splice.
    for d in (.045,.431,.856,1.721,2.872):
        for s in (-1,1):
            p,u,n=station(d)
            for z in (-.063,-.017):
                center=track(d,s*.175,z)
                q=center+n*s*.011
                cyl(g,'tread',q,.005,.003,n,6)
                cyl(g,'iron',q+n*s*.002,.003,.001,n,6)
                cyl(g,'brass',center-n*s*.021,.008,.014,n,6)
    # Individual wall-end boots. The first 15 mm are straight FEED_D.
    for i,p in enumerate(base.TRAY_PORTS):
        p=V(p)
        cyl(g,'tread',p+X*.024,.0153,.015,X,12)
        for s in (-1,1):
            cyl(g,'iron',p+X*(.023+s*.006),.0162,.0025,X,10)
    # Bent identification tabs, corrosion in the lap, sanded galvanizing
    rng=random.Random(TRAY_SEED+7)
    for j in range(37):
        d=rng.uniform(.012,.39)
        z=-rng.choice((.012,.058,.065))
        w=rng.uniform(.005,.028)
        row=[]
        for i in range(6):
            t=(i/5-.5)
            h=.005*(1-abs(t)*1.77)
            dd=d+t*w
            row.append([track(dd,-.1696,z+h*s*rng.uniform(.517,1.331)) for s in (-1,1)])
        rows(g,rng.choice(('rust','pipe','alloy','stain')),row,False,False,False,True)
    # Fold of ice along the lower rail. Allow clear steel between patches.
    for d,w in ((.116,.078),(.219,.069),(.413,.065),(.546,.118)):
        for k in range(8):
            a=track(d+rng.uniform(-w*.5,w*.5),-.152,-.074)
            clump(g,'ice' if k%3 else 'crust',a,
                (rng.uniform(.008,.02),rng.uniform(.008,.015),rng.uniform(.006,.014)),
                7,3,.228)
    # The two saddles on the support foot have jam nuts and battered toes.
    foot=V((B.x-.095,B.y+.071,.0))
    for s in (-1,1):
        for t in (-1,1):
            q=foot+V((s*.089,t*.086,.249))
            cyl(g,'rust',q,.012,.067,Z,9)
            nut(g,q+Z*.007,Z,.019,False)
            clump(g,'crust',q+Z*.036,(.026,.027,.015),8,5,.17)
    g.finish()

def return_cable(i):
    """Wind lifts the two slack runs under the rigid ladder. Three baked
    deformation modes, each with zero displacement at all five clamps.
    """
    g=Batch('return_%02d'%i)
    wire=-.092+i*.027
    knots=(*RETURN_KNOTS,RUN-.058)
    line=[track(.054,wire,-.049)]
    modes=[(V((0,0,0)),)*3]
    for j,(a,b) in enumerate(zip(knots,knots[1:])):
        for k in range(RETURN_SEGMENTS+int(j==len(knots)-2)):
            t=k/RETURN_SEGMENTS
            d=a+(b-a)*t
            p,u,n=station(d)
            env=sin(pi*t)**1.25
            w=wire+.009*env*sin(8*d+.3*i)
            z=-.093-(.055+.008*i+.002*sin(2.86*j))*sin(t*pi)-i*.006
            line.append(p+n*w+Z*z)
            force=n.dot(V(base.WIND))
            move=n*(.017*force)+Z*.011
            # The front span catches crosswind from beneath the eave.
            if not j: move=n*.026+Z*.009
            modes.append((env*move,env*.008*(n*cos(d*7)+Z*.41*sin(d*7)),
                          env*.008*(n*sin(d*7)-Z*.41*cos(d*7))))
    line.append(track(RUN-.05,wire,-.042))
    modes.append((V((0,0,0)),)*3)
    tube(g,'blacklead' if not i else 'bond',line,.0095 if not i else .007,8)
    o=g.finish()
    o.shape_key_add(name=PFX+'return_rest',from_mix=False)
    o.data.shape_keys.name=o.name+'_wind'
    for j in range(3):
        key=o.shape_key_add(name=PFX+'deflection_%d'%j,from_mix=False)
        key.slider_min=-1
        key.data.foreach_set('co',[x for idx,pt in enumerate(g.v) for x in pt+modes[idx//8][j]])
        for f in range(-2,123,2):
            phase=f*.438+.17*i+.16*sin(.293*f)
            wind=gust(f-1.3-.4*i)
            key.value=(wind,sin(phase)*(.58+.4*wind),cos(phase)*(.58+.4*wind))[j]
            key.keyframe_insert(data_path='value',frame=f)


# Snow and ice ------------------------------------------------------------
def frost_ridge(g,path,w,h,phase,material='snow',n=8,skew=.0):
    """Scalloped cap growing along a bar. The base overlaps its host."""
    rr=[]
    path=[V(p) for p in path]
    for j,p in enumerate(path):
        t=j/(len(path)-1)
        f=phase+9*t
        scale=min(1,.24+6.5*min(t,1-t)**.84)
        scale*=1+.182*sin(f)+.112*cos(2.6*f)+.078*sin(7.15*f+phase)
        d=(path[min(j+1,len(path)-1)]-path[max(j-1,0)]).normalized()
        v=Z.cross(d).normalized()
        ring=[]
        for i in range(n):
            a=tau*i/n
            span=w*cos(a)*(1+.086*sin(4*a+f*3))*(1+.19*sin(f*2.71))
            thick=h*sin(a)*(1+.176*cos(f*1.69+2*a))
            ring.append(p+v*(scale*(span+skew*thick))+Z*scale*thick)
        rr.append(ring)
    rows(g,material,rr,True,True,True)

def frost_bar(g,p,q,w,h,phase,material='snow',n=10):
    frost_ridge(g,[V(p).lerp(V(q),j/n) for j in range(n+1)],w,h,phase,material)

def icicle(g,p,h,r,phase):
    p=V(p)
    # Ice flows around a colder, ribbed core. Each strand starts in a
    # flared crust and ends with a rounded, slightly wind-deflected bead.
    phase+=p.x*13.91
    h*=.876+.116*sin(phase*1.133)
    rr=[]
    for j,(t,mag) in enumerate(((0,1.13),(.115,.91),(.32,.69),(.377,.78),
                                 (.59,.46),(.623,.465),(.886,.206),(.955,.239),(1.,.069))):
        q=p+V((.113*h*t*t+.145*r*sin(phase+4*t),.093*r*cos(phase*2+t*5.4),-t*h))
        ring=[]
        for k in range(8):
            a=-tau*k/8
            radius=r*mag*(1+.101*cos(5*a+phase+t*1.71)+.172*sin(a*3+phase)*(.7+.46*sin(t*6+phase)))
            ring.append(q+V((radius*cos(a),radius*sin(a),radius*.119*sin(2*a+phase))))
        rr.append(ring)
    rows(g,'ice',rr,True,True,True)

def tank_snow():
    g=Batch('shoulder_drift')
    rng=random.Random(SNOW_SEED)
    rr=[]
    def edge(x):
        return .81+.14*ripple(x,4.96)+.11*sin(4.1*x+1)+.027*cos(21*x)
    for i in range(N_SNOW_X+1):
        x=(i/N_SNOW_X-.5)*2.797
        front=edge(x); back=-.874+.11*ripple(x,11.13)
        row=[]
        for j in range(N_SNOW_ARC+1):
            t=j/N_SNOW_ARC
            a=back+(front-back)*t
            xx=x+.025*ripple(x+11.7,a-.5)*abs(x/1.404)**5
            k=min(1,min(t,1-t)*9,(1-abs(x)/1.3985)*7)
            k=sqrt(max(0,k))
            h=.11+.048*ripple(x+.9,a)+.029*sin(3*x-1.28*a)-.047*a*a
            h+=.058*exp(-((x+.885)/.383)**2-((a-.27)/.43)**2)
            h+=.029*exp(-((x-.624)/.298)**2-((a-.46)/.51)**2)
            # Wind-carved scallops and a hollow left by the damp hose
            # below the filler, reaching the stained paint at the bottom.
            gutter=.337+.027*sin(6*a)+.023*ripple(2*x,2*a)
            h-=.196*exp(-((x-gutter)/(.152-.043*a))**2-((a-.548)/.529)**2)
            h+=.034*exp(-((x-gutter-.146)/.108)**2-((a-.63)/.316)**2)
            h+=.019*sin(23*a+7*x+4*ripple(x,a))*(.63+.36*cos(8*x))
            h-=.032*exp(-((x+1.049)/.143)**2-((a-.42)/.27)**2)
            h+=rng.uniform(-.01,.01)
            # Rolled lips where wind has scoured an overhang
            a+=.032*sin(pi*t)**.22*ripple(x+4.72,a+3)
            a+=.052*exp(-((t-.96)/.042)**2)
            row.append(skin(xx,a,(h+.019)*k-.018))
        rr.append(row)
    rows(g,'snow',rr,False,True)
    for i in range(31):
        x=rng.uniform(-1.32,1.294)
        if .205<x<.416: x+=.183
        a=edge(x)+rng.uniform(-.044,.061)
        r=rng.uniform(.022,.099)
        q=skin(x,a,.009)
        clump(g,'crust' if i%3==0 else 'snow',q,(r,.016+.217*r,.013+r*.187),10,4,.175)
        if i%4==0: icicle(g,q-Y*.016,.049+r*.615,.008+r*.056,i)
    for i,(x,a,span) in enumerate(((-1.104,.826,.184),(-1.063,.817,.093),
                                  (.436,.918,.152),(.496,.948,.091),(.963,.877,.106))):
        p=skin(x,a,.006)
        clump(g,'crust',p,(.046,.054,.033),8,3,.223)
        # The lower root joins the convex wall further down the drum.
        icicle(g,p-Y*.042,span,.013+i*.001,i)
    for i,x in enumerate(BANDS):
        for j in range(6):
            a=edge(x)+j*.069
            clump(g,'crust',skin(x-.036,a,.018),(.027-j*.003,.014,.038-.002*j),7,4,.231)
    # Thin patches of wind ice on exposed shoulders. Grow into the shell to
    # avoid a fringe of floating splats around the curved ends.
    for x,start,span,w in [(-1.389,.361,.952,.063),(-1.305,.69,.421,.036),
                           (-1.412,1.573,.32,.034),(-.89,.54,.512,.083),(.744,.356,.62,.058)]:
        shard=[]
        for i in range(24):
            t=i/23
            a=start+span*t
            rad=w*(.18+.82*sin(pi*t)**.45)*rng.uniform(.57,1.16)
            shard.append([skin(x+rad*k/3,a,(.017+rng.uniform(-.008,.009))*sin(t*pi)*(1-(k/3)**2)-.003)
                          for k in range(-3,4)])
        rows(g,'crust',shard,False,True,False,True)
    g.finish()

def cap_snow():
    g=Batch('catch_and_thaw')
    rng=random.Random(SNOW_SEED+3)
    for x,y,z,rx,ry,rz in [(FILL,FILL_Y,FILL_Z+.076,.171,.17,.044),(TX-.36,TY,2.271,.118,.114,.048),
                           (VENT_X+.246,TY,2.569,.082,.075,.029),
                           (GAUGE_X,GAUGE_Y,1.856,.127,.154,.065),
                           (TX+1.475,FRONT-.125,1.872,.147,.056,.036)]:
        clump(g,'snow',(x,y,z),(rx,ry,rz),14,7,.089,.587)
    frost_bar(g,(VENT_X-.036,TY,2.838),(VENT_X+.254,TY+.017,2.842),.064,.04,2)
    frost_bar(g,(FILL-.082,FILL_Y,FILL_Z+.17),(FILL+.071,FILL_Y,FILL_Z+.171),.025,.012,5)
    frost_bar(g,(TX-.493,FRONT-.03,1.377),(TX+.359,FRONT-.028,1.389),.032,.019,3,n=18)
    for s in (-1,1):
        x=LAD+.218*s
        h=2.405+.019*s
        frost_bar(g,(x,RUNG_Y+.096,h-.01),(x,TY-.201,h-.005),.038,.037,5+s,n=16)
        # Trace the actual curved nose rather than a ball at the end of each tube
        arc=bend([(x,RUNG_Y,.182),(x,RUNG_Y,h-.023),(x,TY-.1,h-.023)],.19,9)[1:-1]
        coat(g,arc,.024,.023,-X-Y*.41+Z*.32,2+s)
    clump(g,'snow',(LAD,TY-.499,2.068),(.241,.412,.064),25,8,.073,.64)
    frost_bar(g,(LAD-.205,TY-.9,2.05),(LAD+.219,TY-.889,2.053),.061,.047,4)
    for j,z in enumerate(RUNG_Z):
        a=LAD-.213+rng.uniform(-.02,.047)
        b=LAD+.215-(rng.uniform(.09,.27) if j in (1,3,5) else .0)
        frost_bar(g,(a,RUNG_Y,z+.019),(b,RUNG_Y+.004,z+.018-(.014 if j==3 else 0)),.025,.019 if j%3 else .028,j,n=11)
        if j%3==0:
            icicle(g,(a+.054,RUNG_Y-.019,z+.009),.089,.009,j)
    for j in range(5):
        icicle(g,(GAUGE_X-.089+j*.024,GAUGE_Y-.148,1.844),rng.uniform(.05,.113),.011,j)
    for z in SIGHT:
        clump(g,'crust',(GAUGE_X-.03,GAUGE_Y-.132,z+.076),(.059,.022,.025),9,4,.181)
    for i,(x,y,h) in enumerate(CURBS):
        clump(g,'snow',(x+.024*sin(i+1),y+.013*cos(i*.7),h+.009),(.157,.153,.066+.028*sin(i*3.74)),16,7,.1,.578)
    g.finish()

def pan_snow():
    g=Batch('pan_slush')
    rng=random.Random(SNOW_SEED+7)
    for s in (-1,1):
        x=TX+s*1.598
        frost_bar(g,(x,TY-1.221,.336),(x,TY+1.215,.335),.066,.056,s+2,n=25)
        y=TY+s*1.165
        frost_bar(g,(TX-1.596,y,.337),(TX+1.583,y,.341),.081,.047+.013*s,4+s,n=37)
        # Slush shallow under the tank. Darkening confined to the drip wells.
        clump(g,'crust',(TX,TY+s*.801,.14),(1.462,.322,.084),22,6,.061,.458)
    for i in range(2):
        cx=TX+(-1.308 if i==0 else 1.242)
        pos=(cx,TY-.794,.189)
        clump(g,'crust',pos,(.277,.228,.052),14,6,.15)
        clump(g,'oilsnow',V(pos)+Z*.021,(.196,.207,.045),14,5,.21)
        for j in range(8):
            x=cx+rng.uniform(-.14,.14)
            y=TY+rng.uniform(-.893,-.667)
            clump(g,'wet' if not j%3 else 'oilsnow',(x,y,.248),(.049,.044,.017),8,4,.211)
    g.finish()

def tray_snow():
    g=Batch('tray_snow')
    rng=random.Random(SNOW_SEED+19)
    for i,(a,b,w,r,h) in enumerate([(.021,.344,-.082,.063,.034),(.16,.941,.021,.101,.049),(.469,.751,-.083,.043,.041),
                        (.762,1.4,.068,.067,.034),(1.515,2.223,.014,.084,.041),
                        (2.195,2.605,.095,.053,.055),(2.744,3.209,.038,.088,.036)]):
        frost_ridge(g,[track(a+(b-a)*k/16,w,.029+.02*exp(-((a+(b-a)*k/16-.653)/.169)**2)) for k in range(17)],r,h,i)
    for i,mid in enumerate((.031,.072,.092,.117,.218,.359,.527,.641,.823,.942,1.181,1.74)):
        width=rng.uniform(.018,.063)
        edge=-.146 if mid<.38 or mid>.81 else -.133
        clump(g,'snow',track(mid,edge,.004),(width,.021,.018+.016*(.5+.5*cos(i*2.66))),9,4,.149,.78,atan2(station(mid)[1].y,station(mid)[1].x))
    # Ice grows in sheltered knots under the run, clear of the front
    # strip of bonding braid and the moving return jackets.
    for i,(d,w,h) in enumerate(((.019,-.152,.048),(.071,-.143,.035),(.124,-.146,.058),
                (.213,-.135,.064),(.247,-.152,.039),(.314,-.15,.038),(.351,-.138,.054),
                (.972,-.122,.063),(1.174,-.143,.052))):
        p=track(d,w,-.07)
        icicle(g,p,h,.007+.004*cos(i*4.32)**2,i*7)
    for i in range(9):
        d=.112+rng.random()*.564
        a=track(d,-.141,-.072)
        r=rng.uniform(.005,.012)
        icicle(g,a,rng.uniform(.019,.056),r,i)
        clump(g,'crust',a,(.033,.022,.009+.005*sin(i*2.817)),9,5,.257)
    foot=B+V((-.095,.071,0))
    clump(g,'snow',(foot.x,foot.y,.21),(.207,.187,.08),12,5,.093,.572)
    for h in (1.548,.585):
        clump(g,'crust',(foot.x-.049,foot.y-.018,h+.039),(.031,.06,.022),8,4,.145)
    g.finish()

def generator_snow():
    g=Batch('soundproofing_snow')
    # The heater melts most of the roof, where the stack exits in particular.
    rr=[]
    for i in range(39):
        row=[]
        for j in range(29):
            x=GX+(i/38-.5)*(GW+.056)
            y=GY+(j/28-.5)*(GD+.072)
            edge=min(i,38-i,j,28-j)
            a=.123+.041*ripple(x,y)-.056*(x-GX)
            melt=.221*exp(-((x-EX)/.489)**2-((y-EY)/.553)**2)
            h=(a-melt)*min(1,edge*.775)-(.036 if not edge else .0)
            x+=.019*ripple(x+1,y+5)
            y+=.031*ripple(x+2,y+9)
            row.append((x,y,1.571+h))
        rr.append(row)
    rows(g,'snow',rr,False,True,False,True)
    for j in range(7):
        x=GX-.984+j*.331
        if j in (0,1,3,5): icicle(g,(x,GF-.034,1.574),.068+.052*sin(4*x),.012,j)
    for i in range(11):
        j=i%4*4
        x=GX+.498+.017*i
        z=.615+.046*j
        clump(g,'crust',(x,GF-.079,z+.011),(.055,.031,.016),8,4,.171)
    for x in (TX+1.92,TX+2.158):
        clump(g,'snow',(x,-.745,1.19),(.099,.1,.067),11,5,.101)
    g.finish()

def coat(g,path,r,depth,normal,seed,m='crust'):
    """Windward rind. Ends fade into metal, with ragged margins."""
    path=[V(p) for p in path]
    rng=random.Random(SNOW_SEED+seed)
    rr=[]
    for j,p in enumerate(path):
        f=j/(len(path)-1)
        d=(path[min(j+1,len(path)-1)]-path[max(0,j-1)]).normalized()
        v=d.cross(normal).normalized()
        u=v.cross(d)
        width=1.36*(.73+.19*sin(f*7+seed)+rng.uniform(-.212,.15))*sin(pi*f)**.31+.021
        center=.32*sin(f*7+seed)-.12
        row=[]
        for k in range(7):
            t=k/3-1
            a=center+t*width
            dr=depth*rng.uniform(.5,1.19)*(1-t*t)*sin(pi*f)**.6
            row.append(p+(r-.002+dr)*(u*cos(a)+v*sin(a)))
        rr.append(row)
    rows(g,m,rr,False,True)

def rime():
    g=Batch('windward_rime')
    rng=random.Random(SNOW_SEED+41)
    # Rime welded onto the leading rail below the rubber grip, tread ends
    for s in (-1,1):
        x=LAD+s*.216
        for j,(start,length) in enumerate(((.42,.236),(.759,.267),(1.238,.257),(1.59,.337))):
            if s>0 and j%2: continue
            coat(g,[(x,RUNG_Y,start+k*length/17) for k in range(18)],.024,.014,-X-Y*.42,j+8*s)
        for i,z in enumerate(RUNG_Z):
            if i%2 and s>0: continue
            clump(g,'crust',(x-s*.032,RUNG_Y-.01,z+.013),
                  (rng.uniform(.026,.048),.019,rng.uniform(.012,.027)),8,4,.25)
    for i,(x,y,z,rad,span) in enumerate([(FILL,FILL_Y,2.374,.109,.061),
                   (VENT_X,TY,2.115,.078,.27),(VENT_X,TY,2.498,.051,.193),
                   (TX-.36,TY,2.008,.061,.132)]):
        coat(g,[(x,y,z+k*span/17) for k in range(18)],rad,.021,-X-Y*.4,54+i)
    for i in range(15):
        dx=rng.uniform(-1.185,1.163)
        a=skin(dx if abs(dx-.309)>.143 else dx+.21,rng.uniform(.62,.765),.014)
        clump(g,'snow' if i%3 else 'crust',a,(.047,.019,.033),8,4,.2)
    # Freshly bonded snow along steel lips, smaller hoar crystals in the lee
    for j in range(32):
        u=rng.uniform(-.431,.392)
        p=(TX+u-.061,FRONT-.053,1.374+.013*u)
        clump(g,'crust',p,(rng.uniform(.012,.041),.011,rng.uniform(.009,.018)),7,3,.252)
    for k in range(23):
        x=GAUGE_X+rng.uniform(-.098,.096)
        y=GAUGE_Y+rng.uniform(-.155,-.119)
        z=rng.uniform(1.833,1.87)
        clump(g,'crust',(x,y,z),(.021,.028,.019),7,3,.287)
    for i in range(8):
        x=LAD-.198+rng.random()*.403
        z=2.041+rng.random()*.049
        clump(g,'snow',(x,TY-.939,z),(.037,.03,.024),8,4,.21)
    g.finish()

def wind_chips():
    """Clinging fragments where the ice shell has broken along the guard and
    the contact edge of the inspection gland. Keep the level marks clear."""
    g=Batch('freeze_thaw')
    rng=random.Random(SNOW_SEED+91)
    for j in range(N_VALVE_RIME):
        z=1.558-rng.random()*.718
        p=V((GAUGE_X-.039,GAUGE_Y-.036,z))
        clump(g,'crust',p,(.011,.015,rng.uniform(.017,.032)),7,4,.193)
    for j in range(N_PIT_CHIPS):
        x=LAD+rng.uniform(-.181,.184)
        z=2.04+.023*rng.random()
        p=V((x,TY-.935,z))
        clump(g,'crust',p,(rng.uniform(.011,.029),.022,.013),7,3,.227)
    for i in range(6):
        x=TX-.406+.136*i
        if i in (0,1,4):
            icicle(g,(x,FRONT-.047,1.377+.011*(x-TX)),.032+.014*sin(x*11),.006,i)
    # Elliptical thumb scrapes left in the frost near the handhold clamps.
    for j,z in enumerate((.708,1.547)):
        for s in (-1,1):
            p=V((LAD+s*.216,RUNG_Y-.011,z+.039))
            for k in range(4):
                q=p+V((-.031+.012*k,rng.uniform(-.015,.019),0))
                clump(g,'crust' if j else 'snow',q,(.017,.014,.009+.006*rng.random()),7,4,.182)
    g.finish()


# Moving parts ------------------------------------------------------------
def gust(f):
    return sum(strength*exp(-((f-center)/width)**2) for center,strength,width in zip(base.GUSTS,(.79,1.,.86),(7.3,6.6,5.9)))

def tether():
    """Dog ear shackle, alternating oval links and stamped, faded tamper tag.
    World transforms sampled independently for the farm, never a runtime solver.
    """
    # Captive lockout chain on a high lifting bail. Clear the weather hood
    # even at the bottom of the swing and leave the seal above the gate.
    g=Batch('filler_bail')
    q=V(CHAIN_TOP)
    p=V((FILL,FILL_Y,FILL_Z))
    tube(g,'zinc',bend([p+V((-.084,0,.154)),p+V((-.071,-.063,.303)),
            q+V((-.047,0,.017)),p+V((.129,-.086,.058))],.055,5),.016,11)
    beam(g,'tread',q-X*.083+Z*.007,q+Z*.012,.034,.022,.004)
    hoop(g,'brass',q+Z*.012,Y,.018,.006,14,5)
    frost_bar(g,q-X*.234+Z*.024,q-X*.082+Z*.039,.023,.016,17,n=8)
    g.finish()
    step=.019
    links=[]
    for j in range(N_CHAIN):
        g=Batch('tether_%02d'%j)
        # Seam at back of link
        rr=[]
        for i in range(13):
            a=tau*i/12
            d=X*sin(a)+Z*cos(a)
            p=-Z*(step*.5)+X*(.012*sin(a))+Z*(.014*cos(a))
            rr.append([p+.0048*(d*cos(tau*k/6)+Y*sin(tau*k/6)) for k in range(6)])
        rows(g,'alloy' if j%3 else 'brass',rr,flip=True)
        links.append(g.finish())
    g=Batch('filler_lockout')
    box(g,'warning',(0,0,-.066),(.083,.012,.126),.004)
    box(g,'card',(0,-.0065,-.074),(.076,.002,.058))
    ink(g,'rubber','D2',(0,-.008,-.073),.029,.057,weight=.163)
    cyl(g,'brass',(0,0,-.016),.009,.02,Y,12)
    cyl(g,'dark',(0,0,-.016),.006,.021,Y,10)
    box(g,'sulfur',(.002,-.0067,-.119),(.067,.003,.009))
    links.append(g.finish())
    for f in range(-2,124):
        p=V(CHAIN_TOP)
        for j,o in enumerate(links):
            t=j/N_CHAIN
            a=f-2.2*t
            drag=.417+.62*gust(a)+.218*sin(.331*a+.26)+.134*sin(.218*a-1.3)+.102*gust(a-6)*sin(.825*a)
            yaw=.186+.12*sin(.34*a+t)+.16*sin(.626*a+1.8)*gust(a)
            twist=.24*sin(.24*a+2*t)+.12*sin(.635*a)+(pi*.5 if j%2 else 0)
            if j==N_CHAIN: twist+=.66*sin(.521*a-1.25)+.14*cos(.918*a)
            o.location=p
            o.rotation_euler=Euler((yaw,-drag*(1.16-.225*t),twist),'ZXY')
            o.rotation_mode='ZXY'
            o.keyframe_insert(data_path='location',frame=f)
            o.keyframe_insert(data_path='rotation_euler',frame=f)
            p=p+o.rotation_euler.to_matrix()@(-Z*step)

def exhaust():
    g=Batch('silencer')
    p=V(base.EXHAUST)
    # Core, rolled outer jacket, welts and two straps
    cyl(g,'iron',(EX,EY,1.863),.16,.632,Z,28,.024)
    cyl(g,'pipe',(EX,EY,1.884),.167,.452,Z,28,.014)
    for z,m in [(1.631,'iron'),(1.72,'zinc'),(2.044,'tread'),(2.128,'burnt')]:
        cyl(g,m,(EX,EY,z),.179,.036,Z,24,.004)
        box(g,'iron',(EX,EY-.174,z),(.071,.024,.051),.004)
        nut(g,(EX,EY-.186,z))
    cyl(g,'zinc',(EX,EY,1.602),.206,.048,Z,28,.006)
    # Genuine recessed mouth. The plume attachment stays at the exact lip centre.
    ring=[]
    for r,z in [(.077,-.342),(.077,-.025),(.085,-.019),(.085,-.003),(.083,0),(.066,0),(.064,-.114)]:
        ring.append([p+V((r*cos(j*tau/24),r*sin(j*tau/24),z)) for j in range(24)])
    rows(g,'burnt',ring)
    cyl(g,'dark',p-Z*.109,.065,.012,Z,24)
    cyl(g,'tread',p-Z*.087,.094,.056,Z,20,.004)
    for s in (-1,1):
        box(g,'iron',p+V((.095,.049*s,-.043)),(.044,.021,.122),.005,(0,.141,0))
    hinge=p+V((.102,0,.018))
    cyl(g,'alloy',hinge,.017,.15,Y)
    for s in (-1,1): nut(g,hinge+s*.077*Y,Y*s,.016)
    g.finish()
    g=Batch('rain_cap')
    cyl(g,'tread',hinge-X*.102,.114,.02,Z,26,.004)
    cyl(g,'zinc',hinge-X*.102+Z*.012,.091,.009,Z,24)
    cyl(g,'burnt',hinge-X*.102-Z*.012,.093,.006,Z,24)
    box(g,'pipe',hinge+X*.024,(.209,.049,.026),.004)
    cyl(g,'iron',hinge+X*.125,.033,.077,Y,12,.004)
    cyl(g,'zinc',hinge+X*.125,.013,.082,Y,8)
    # Stamped counterbalance fin and opening indicator facing the gate.
    # The shaft comes off the bearing, clear of the gas path.
    tip=hinge+V((-.138,-.087,.442))
    root=hinge-Y*.083
    plate(g,'tread',[root-X*.043,root+X*.081,tip+X*.011,tip-X*.012],Y*.012)
    beam(g,'alloy',root+X*.059,tip,.016,.012,.002)
    box(g,'zinc',tip,(.098,.02,.113),.007,(0,-.311,0))
    box(g,'yellow',tip-Y*.013,(.085,.011,.104),.003,(0,-.311,0))
    box(g,'iron',tip-Y*.02,(.086,.006,.021),.002,(0,-.311,0))
    nut(g,tip-Y*.024,-Y,.009,False)
    o=g.finish(hinge)
    for f in range(-1,123):
        stale=exp(-((f-base.SAG[0]-3)/4.1)**2)
        beat=sin(.957*f+.164*sin(f*.512)-stale*1.74)
        angle=.561+.182*beat+.041*sin(1.43*f-.7)+.197*gust(f)-.304*stale
        o.rotation_euler.y=max(.024,angle)
        o.keyframe_insert(data_path='rotation_euler',index=1,frame=f)

def ladder_tape():
    """Frayed end of warning tape still tied to the handhold. Integrate unit
    tangents along the strip, so the moving folds don't stretch the material.
    Store the already bent and twisted mesh at every frame as absolute keys.
    """
    root=V((LAD-.216,RUNG_Y,2.149))
    g=Batch('access_tie')
    cyl(g,'warning',root,.031,.047,(.146,.176,.991),16)
    cyl(g,'card',root+Z*.019,.032,.012,(.146,.176,.991),16)
    box(g,'primer',root-Y*.026,(.048,.028,.053),.008,(.491,.392,.107))
    tube(g,'warning',[root-X*.018-Y*.029,root-X*.035-Y*.055,root-X*.024-Y*.054-Z*.031,root+X*.008-Y*.047-Z*.034],.011,8)
    g.finish()
    origin=root-Y*.052
    def tape(f):
        width=TAPE_WIDTH
        p=V((0,0,0))
        verts=[]
        for j in range(TAPE_SEGMENTS+1):
            t=j/TAPE_SEGMENTS
            a=f-t*3.71
            strength=gust(a)
            fall=.937-.865*strength+.203*sin(a*.412)+.13*sin(a*.738+1.53)-.164*t
            roll=.197*t+.174*sin(a*.349+t*5.32)-.296*(1-t)**3
            fall+=.378*t*sin(a*.73-t*7.16)+.19*t*cos(a*1.03-t*3.6)
            d=V((cos(fall)*cos(roll),sin(roll),-sin(fall)*cos(roll))).normalized()
            n=V((sin(fall),0.,cos(fall)))
            tw=.048+(.058+1.234*t)*sin(.635*a-t*3.33)+.472*t*sin(.302*a+1.378)
            v=(n*cos(tw)+d.cross(n)*sin(tw)).normalized()
            normal=v.cross(d)
            if j: p+=d*(TAPE_LENGTH/TAPE_SEGMENTS)
            for k in range(TAPE_COLUMNS):
                u=k/(TAPE_COLUMNS-1)-.5
                wav=.0049*sin(t*17+u*6.35+a*.326)+.011*abs(u)**1.853
                tear=.027*u*min(1,t*6)*(1-t**6)+(.002,.019,.037,.028,.006)[k]*t**17
                q=p+v*(width*u*(.584+.416*min(1,t*7.)))-d*tear+normal*wav
                verts.extend((q-normal*.00064,q+normal*.00064))
        return verts
    g=Batch('torn_ladder_tape')
    g.v=tape(0)
    g.slots={'warning':0,'card':1,'primer':2}
    for i in range(TAPE_SEGMENTS):
        for j in range(TAPE_COLUMNS-1):
            a=2*(i*TAPE_COLUMNS+j)
            b=a+2*TAPE_COLUMNS
            shade=((i+2)//6)%2
            fs=[(a+1,a+3,b+3,b+1),(a,b,b+2,a+2)]
            if not j: fs.append((a,a+1,b+1,b))
            if j==TAPE_COLUMNS-2: fs.append((a+2,b+2,b+3,a+3))
            if i==TAPE_SEGMENTS-1: fs.append((b,b+1,b+3,b+2))
            if not i: fs.append((a,a+2,a+3,a+1))
            g.f.extend(fs)
            g.indices.extend([shade,shade]+[2]*(len(fs)-2))
            g.flat.extend([True,True]+[False]*(len(fs)-2))
    o=g.finish()
    o.location=origin
    key=o.shape_key_add(name=PFX+'tape_rest',from_mix=False)
    data=o.data.shape_keys
    data.name=PFX+'tape_sway'
    data.use_relative=False
    key.interpolation='KEY_LINEAR'
    for f in range(1,122):
        key=o.shape_key_add(name=PFX+'tape_%03d'%f,from_mix=False)
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set('co',[a for v in tape(f) for a in v])
    for f,t in ((0,0.),(121,key.frame)):
        data.eval_time=t
        data.keyframe_insert(data_path='eval_time',frame=f)
    for fc in data.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'

def feeder_tally():
    # A small inspection tally on wire through the wall-side rung.
    pivot=track(.063,-.046,-.077)
    g=Batch('tally_clip')
    box(g,'tread',pivot+Z*.014,(.031,.041,.021),.002)
    cyl(g,'brass',pivot,.006,.039,Y,10)
    g.finish()
    g=Batch('feeder_tally')
    for s in (-1,1):
        tube(g,'alloy',bend([(0,s*.016,.0),(-.006,s*.016,-.028),(.0,.0,-.049)],.007),.002,6)
    box(g,'faded',(0,0,-.074),(.074,.006,.066),.002)
    box(g,'sulfur',(0,-.0031,-.077),(.068,.002,.055))
    cyl(g,'tread',(0,0,-.049),.006,.009,Y,10)
    ink(g,'dark','A8',(0,-.0043,-.076),.03,.055,weight=.184)
    box(g,'primer',(0,-.0044,-.100),(.064,.001,.006))
    o=g.finish()
    o.location=pivot
    o.rotation_mode='ZXY'
    for f in range(-2,123):
        pull=.297+.47*gust(f)+.223*sin(.559*f+1.8)+.102*cos(.34*f)
        o.rotation_euler=(.10+.14*cos(.492*f),-pull,-.585+.411*sin(.433*f)+.135*sin(.68*f))
        o.keyframe_insert(data_path='rotation_euler',frame=f)


def recirculation():
    """Winter diesel recirculation standpipe. The lower valve is reachable
    from the ground. A Bourdon gauge rises above the loaded shoulder."""
    g=Batch('winter_bypass')
    x,y=5.259,-2.593
    p=V((x,y,1.975))
    d=V((5.546,y,2.336))
    riser=[(5.607,-2.29,.806),(x,-2.29,.806),(x,y,.806),p,(d.x,y,1.975),
           (5.696,y,1.975),(5.696,-2.27,1.975),(5.696,-2.27,1.685)]
    tube(g,'zinc',bend(riser,.091,5),.038,12)
    for z,r,ma in [(.962,.034,'rust'),(1.325,.031,'brass'),(1.699,.036,'zinc'),(1.835,.035,'tread')]:
        union(g,(x,y,z),Z,r,ma)
    union(g,(x+.104,y,1.975),X,.033,'brass')
    # Heat jacket with a replaced section, off-axis band clamps and buckles.
    for z,h,ma in [(1.133,.248,'lag'),(1.535,.287,'faded')]:
        cyl(g,ma,(x,y,z),.055,h,Z,12,.009)
        for sign in (-1,1):
            a=V((x,y,z+sign*(h*.5-.032)))
            cyl(g,'alloy',a,.059,.021,(.101*sign,.064,1),12)
            box(g,'tread',a-Y*.054,(.036,.018,.032),.003,(0,.16*sign,.103))
            nut(g,a-Y*.062,-Y,.009,False)
    a=V((x,y,1.31))
    cyl(g,'brass',a-Y*.042,.038,.092,Y,8)
    b=a+V((.046,-.109,-.235))
    beam(g,'zinc',a-Y*.094,b,.032,.014,.003)
    nut(g,a-Y*.104,-Y,.018,True,'brass')
    beam(g,'signal',a+V((.018,-.099,-.101)),b,.04,.026,.006)
    # Securing strap to the head and a heat tracing cable under the bends.
    for h in (.981,1.683):
        beam(g,'tread',(x,y+.034,h),(5.638,-2.318,h),.031,.041,.003)
    cable=bend([(x+.026,y,1.083),(x-.061,y-.037,1.21),(x-.076,y-.017,1.644),
                (x-.053,y,1.957),(x-.036,y+.041,2.048),(d.x,y+.028,2.036),
                (d.x,y+.013,2.141)],.092,4)
    tube(g,'blacklead',cable,.009,7)
    for i in (3,8,14,19):
        cyl(g,'card' if i<12 else 'tape',cable[i],.012,.032,cable[i+1]-cable[i-1],8)
    cyl(g,'faded',(x,y,1.471),.057,.047,(-.1,.055,1.),12)
    cyl(g,'lag',(x,y,1.49),.058,.019,(-.1,.055,1.),12)
    loose_wrap('frayed_insulation',V((x,y-.056,1.48)),.221,.043,4,'lag','stain')
    # The heat tracer is pinched against the lagging with stainless
    # saddles. Weather checking shows the rubber through an old outer wrap.
    for z in (1.227,1.606):
        a=V((x,y,z))
        hoop(g,'alloy',a-X*.024-Y*.008,Z,.063,.005,15,5)
        beam(g,'tread',a-Y*.047,a+V((-.076,-.04,.005)),.017,.021,.002)
        nut(g,a+V((-.055,-.051,.003)),-Y,.008,False)
    # Process gauge with brass snubber, rim and overpressure sector.
    cyl(g,'tread',d-Z*.194,.027,.276,Z,12)
    union(g,d-Z*.249,Z,.025)
    cyl(g,'brass',d-Z*.173,.04,.053,Z,8)
    for mat,off,rad,dep in [('iron',0,.144,.096),('alloy',.052,.149,.021),
                            ('rubber',.067,.132,.017),('card',.077,.119,.009)]:
        cyl(g,mat,d-Y*off,rad,dep,Y,32,.003)
    center=d-Y*.083
    for j in range(21):
        angle=(j-10)*.228
        v=X*sin(angle)+Z*cos(angle)
        beam(g,'warning' if j>=16 else 'dark',center+v*(.072 if not j%5 else .089),
             center+v*.107,.009 if not j%5 else .005,.004)
    ink(g,'dark','BAR',center-Z*.05,.019,.063,.012,.18)
    for j in range(3):
        t=(j-1)*2.15
        ink(g,'rubber',str(j*2),center+(X*sin(t)+Z*cos(t))*.053,.017,.014,.012,.205)
    for j in range(6):
        a,b=1.287+j*.151,1.456+j*.151
        g.add('signal',[center-Y*.001+(X*sin(t)+Z*cos(t))*r for t,r in
              [(a,.084),(b,.084),(b,.103),(a,.103)]],[(0,1,2,3)])
    for j in range(4):
        t=pi/4+j*pi*.5
        nut(g,d+X*(.137*cos(t))+Z*(.137*sin(t))-Y*.062,-Y,.009,False)
    clump(g,'snow',d+V((-.015,0,.139)),(.121,.078,.041),13,5,.145)
    coat(g,[(x,y,1.435+i*.032) for i in range(8)],.056,.017,-X-Y*.55,35)
    frost_bar(g,(x+.026,y,2.016),(d.x+.108,y,2.014),.048,.031,22,n=11)
    for j,h in enumerate((.061,.106,.053)):
        icicle(g,(x+.069+j*.03,y-.036,1.991),h,.012-j*.001,j+22)
    g.finish()
    g=Batch('bypass_pointer')
    origin=center-Y*.009
    beam(g,'warning',origin-Z*.027,origin+Z*.094,.011,.005)
    cyl(g,'brass',origin,.016,.019,Y,11)
    nut(g,origin-Y*.011,-Y,.007,False,'dark')
    o=g.finish(origin)
    for f in range(-2,124):
        a=.071*sin(1.57*f+.37*sin(.572*f))+.042*cos(.532*f)
        o.rotation_euler.y=-.46+a-.614*exp(-((f-72)/4.21)**2)
        o.keyframe_insert(data_path='rotation_euler',index=1,frame=f)

def brace_kit():
    """Retrofit stranded bond under the tray. Jumper shares the top lug of
    the disconnect. Proof marks on the buckles face the service path."""
    g=Batch('jumper_and_retention')
    foot=B+V((-.095,.071,0))
    foot.z=base.grade(foot.x,foot.y)
    top=track(.156,-.117,-.059)
    lug=foot+V((-.033,-.078,1.706))
    p0=top-Z*.031
    box(g,'zinc',top-Z*.011,(.054,.06,.027),.003)
    cyl(g,'brass',p0,.023,.039,Z,8)
    nut(g,top+V((-.026,-.011,-.012)),-X,.011)
    tail=lug+V((-.018,.013,.014))
    path=bend([p0,p0+V((-.016,.01,-.127)),p0+V((.025,-.016,-.232)),
               foot+V((-.198,-.093,1.824)),foot+V((-.121,-.083,1.724)),tail],.107,6)
    tube(g,'bond',path,.014,10)
    tube(g,'sulfur',[p+.0142*(-.49*X-.91*Y) for p in path],.0028,5)
    for i,c,l in [(1,'blacklead',.038),(3,'alloy',.014),(8,'card',.061),
                  (11,'marine',.026),(15,'yellow',.019),(20,'tread',.039),(26,'brass',.038)]:
        cyl(g,c,path[i],.0165,l,path[i+1]-path[i-1],10)
    # A cut end of self-amalgamating tape lifted at the lower edge.
    a=path[11]
    d=(path[12]-path[10]).normalized()
    cyl(g,'yellow',a+d*.016,.0171,.019,d,11)
    cyl(g,'rubber',a+d*.004,.0173,.004,d,11)
    loose_wrap('torn_jumper_wrap',a-Y*.017+d*.017,.162,.026,7,'sulfur','bond')
    # Two-tone tracing is keyed to the actual curve, including the slant
    # through the long straight section between the first and second bands.
    for i in (4,7,9,14,16,19,23):
        d=(path[i+1]-path[i-1]).normalized()
        cyl(g,'tread' if i in (4,9,19) else 'brass',path[i],.0169,.0045,d,10)
    # Tagged ferrule over the replaced section of the lead.
    q=path[8]+V((-.01,-.014,.001))
    turn=-.56
    n=X*sin(turn)-Y*cos(turn)
    box(g,'lag',q,(.043,.007,.049),.002,(0,-.13,turn))
    box(g,'dark',q+n*.004+Z*.012,(.034,.002,.005),0,(0,-.13,turn))
    for k in range(4):
        box(g,'marine',q+n*.004-Z*(.001+.004*k),(.031-.004*k,.002,.0018),0,(0,-.13,turn))
    # Doubler where two braces meet. Rust trails and one replaced nut.
    a=foot+V((-.043,-.051,1.829))
    plate(g,'zinc',[a+V((dx,0,dz)) for dx,dz in
          [(-.018,-.046),(.036,-.037),(.043,.174),(-.125,.173),(-.117,.141)]],Y*.014)
    for j,(x,z) in enumerate(((-.002,.011),(-.081,.143),(.007,.131))):
        v=a+V((x,0,z))
        cyl(g,'rust',v,.023,.005,Y,9)
        nut(g,v-Y*.006,-Y,.014,True,'alloy' if j!=1 else 'brass')
        for k in range(3):
            u=v-X*(.008-.005*k)-Y*.0006
            g.add('rust' if k==1 else 'stain',[u-X*.004,u-Z*(.034+.025*sin(k*7+j)),u+X*.007],[(0,1,2)])
    # Three buckles with different hinge pins, broken ends and a paint stripe.
    for j,(h,w) in enumerate(((1.548,.048),(1.498,.013),(.585,.068))):
        a=foot+V((.021-.016*j,-.067,h))
        box(g,'alloy' if j!=2 else 'tread',a,(.042,.016,w+.011),.002,(0,.047*j,.03))
        box(g,'rust',a-Y*.008,(.03,.003,w*.794),.001)
        nut(g,a-Y*.011,-Y,min(.011,.007+w*.073),False,'brass' if j!=2 else 'alloy')
        if j!=1:
            box(g,'card' if j==0 else 'marker',a+V((.004,-.02,-.002)),(.005,.002,w*.89),0,(0,-.34,0))
            b=a+V((-.08,.017,.004))
            box(g,'zinc',b,(.008,.049,w+.003),.002)
            cyl(g,'brass',b-X*.006,.007,w+.017,Z,8)
    g.finish()


def field_service():
    """Refuelling equipment left in place. Gear is stored against the
    outer bund lip so the three bollards still protect the work area."""
    rng=random.Random(SEED+451)
    for i,(xc,yc,zc,angle,ma) in enumerate(((5.774,-3.353,.305,-.198,'yellow'),
                    (6.238,-3.349,.245,.164,'marine'),(7.453,-3.326,.234,-.312,'marine'))):
        g=Batch('reserve_can_%d'%i)
        # Rolled HDPE shoulder changing to a narrower neck.
        rr=[]
        for z,w,r,dx in [(-.232,.14,.069,0),(-.222,.157,.082,0),(-.194,.156,.082,0),
                         (.162,.157,.083,0),(.181,.15,.079,0),(.216,.111,.062,-.031),
                         (.226,.093,.051,-.039)]:
            rr.append([(dx+w*a,r*b,z) for a,b in
                [(-.834,-1),(.836,-1),(1,-.667),(1,.69),(.84,1),(-.836,1),(-1,.693),(-1,-.674)]])
        rows(g,ma,rr,True,False,True)
        for k in (-1,1):
            beam(g,ma,(-.12,-.08,k*.159),(.122,-.081,-k*.157),.026,.017,.005)
            box(g,ma,(0,-.08,k*.154),(.268,.018,.017),.005)
        for j in (-1,1):
            tube(g,ma,bend([(-.041,j*.028,.214),(-.041,j*.028,.283),(.111,j*.028,.278),
                          (.128,j*.028,.17)],.026,3),.016,8)
        p=V((-.1,0,.229))
        cyl(g,'blacklead',p,.038,.047,Z,10)
        cyl(g,'alloy' if i==1 else 'signal',p+Z*.03,.046,.036,Z,12,.004)
        if not i:
            # Dirty red funnel, rolled rim, black residue below the lip.
            tube(g,'primer',[p+Z*h for h in (.035,.143,.218,.25,.251,.221,.145)],
                  [.013,.022,.112,.116,.11,.105,.015],15,False)
            cyl(g,'oil',p+Z*.196,.074,.005,Z,16)
            hoop(g,'signal',p+Z*.249,Z,.115,.009,18,5)
            hoop(g,'primer',p+V((-.121,0,.228)),Y,.023,.006,11,5)
        box(g,'card',(-.025,-.092,.016),(.135,.004,.089),.001,(0,.087,.0))
        ink(g,'dark','D2',(-.025,-.095,.023),.041,.097,-.087,.196)
        for j in range(12):
            u=V((rng.uniform(-.134,.137),-.084,rng.uniform(-.203,.165)))
            g.add(rng.choice(('flake','stain','oil')),
                  [u-X*.007,u-Z*rng.uniform(.009,.068),u+X*rng.uniform(.002,.012)],[(0,1,2)])
        if i==1:
            clump(g,'crust',(-.157,.01,-.036),(.04,.101,.205),11,4,.213)
        else:
            frost_bar(g,(-.041,0,.293),(.117,.002,.293),.043,.019,6+i,n=8)
            clump(g,'crust',(.076,.001,.203),(.085,.09,.041),9,4,.23)
        o=g.finish()
        o.rotation_euler=Euler((-.066+.052*i,pi*.5-.043 if i==1 else .026-.043*i,angle))
        o.location=(xc,yc,zc)
    # Partly buried steel catch tray, frozen spillage, and dropped cap.
    g=Batch('drain_gear')
    c=V((5.971,-3.354,.039))
    box(g,'iron',c,(.874,.368,.078),.014)
    box(g,'wet',c+Z*.037,(.842,.331,.018),.005)
    for j in (-1,1):
        beam(g,'tread',c+V((-.43,j*.174,.065)),c+V((.43,j*.174,.065)),.024,.091,.004)
    for x in (-.424,.424):
        box(g,'zinc',c+V((x,.0,.059)),(.017,.357,.107),.006)
    # Oil and brown slush pressed into the crust of the bund.
    for j in range(12):
        u=V((5.744+j*.049,-3.105+rng.uniform(-.023,.018),.365+rng.uniform(-.009,.012)))
        clump(g,('wet','oilsnow','oilsnow')[j%3],u,(rng.uniform(.04,.108),.047,.027),8,3,.26)
    p=V((5.964,-3.082,.394))
    cyl(g,'primer',p,.045,.048,(.142,.238,1),12,.003)
    cyl(g,'dark',p+Z*.022,.039,.006,(.142,.238,1),12)
    # Unruly spare suction hose coiled over the right stile, secured by one tie.
    path=[]
    for j in range(55):
        t=j/54
        a=1.7+tau*2.41*t
        path.append((LAD+.176+.111*cos(a)+.043*t,RUNG_Y-.047-.085*t,
                     .679+(.19+.029*sin(11*t))*sin(a)+.064*t))
    tube(g,'blacklead',path,.016,8)
    for j in (0,54): union(g,path[j],(V(path[j])-V(path[abs(j-1)])).normalized(),.016)
    tube(g,'faded',bend([(LAD+.216,RUNG_Y+.015,.806),(LAD+.218,RUNG_Y-.103,.769),
                         (LAD+.188,RUNG_Y-.157,.871),(LAD+.175,RUNG_Y,.919),
                         (LAD+.216,RUNG_Y+.015,.806)],.033,3),.011,6)
    g.finish()
    shop_cloth()
    hand_tools()

def shop_cloth():
    """The frozen cuff wraps over the rung. Only the free, frayed end
    moves. Separate shape keys store the wind load and passing wave."""
    g=Batch('shop_towel')
    p=V((LAD-.068,RUNG_Y,RUNG_Z[5]))
    flow=[]
    rng=random.Random(SEED+758)
    edge=[rng.uniform(-.02,.017) for _ in range(13)]
    rows_count=19
    vs=[]
    for j in range(rows_count):
        t=max(0,(j-6)/(rows_count-7))
        a=pi*min(1,j/6)
        for k in range(13):
            u=k/12-.5
            fold=sin(u*19+.47*t)+.62*sin(u*32+1.37*t)
            x=.159*u+.027*t+.032*t*t+.009*fold*t
            y=.035*cos(a)-.073*t+.013*fold*(.47+t)
            z=.038*sin(a)-.211*t+.016*sin(7*u)*t+edge[k]*t**6
            q=p+V((x,y,z))
            vs.append(q)
            flow.append((t,u))
    g.v=vs
    g.slots={'tape':0,'lag':1,'oil':2,'plum':3}
    for j in range(rows_count-1):
        for k in range(12):
            a=13*j+k
            g.f.append((a,a+1,a+14,a+13))
            g.flat.append(True)
            mat=1 if k in (1,10) or j==15 else 0
            if j>10+4*sin(k*.67)+rng.uniform(-2,2) and mat!=1: mat=3
            if j>=15 and k<7 and rng.random()<.68: mat=2
            g.indices.append(mat)
    o=g.finish()
    mod=o.modifiers.new(PFX+'cloth_thickness','SOLIDIFY')
    mod.thickness=.003
    o.shape_key_add(name=PFX+'rag_rest',from_mix=False)
    o.data.shape_keys.name=PFX+'rag_wind'
    for j in range(3):
        key=o.shape_key_add(name=PFX+'cloth_motion_%d'%j,from_mix=False)
        key.slider_min=-1
        for v,src,(t,u) in zip(key.data,vs,flow):
            amp=t**1.71
            v.co=src+amp*(V((.091,-.018,.075)),V((.015,-.026*sin(6*t+u*5),.023*cos(5*t+u))),
                     V((.017,-.026*cos(6*t+u*5),-.023*sin(5*t+u))))[j]
        for f in range(-2,124,2):
            phase=.59*f+.31*sin(.375*f)
            wind=gust(f-2)
            key.value=(wind,sin(phase)*(.38+.59*wind),cos(phase)*(.38+.59*wind))[j]
            key.keyframe_insert(data_path='value',frame=f)


def split_conduit():
    """Repair sleeve and two stainless clamps protect the grounding
    conductor where it rubs against the lower part of the tray support."""
    g=Batch('braid_guard')
    foot=B+V((-.095,.071,0))
    foot.z=base.grade(foot.x,foot.y)
    p=foot+V((-.082,.031,1.))
    # Flexible corrugated conduit ribbed on a helix ending in a torn lip.
    cyl(g,'blacklead',p,.02,.307,Z,12,.004)
    for j in range(20):
        h=j*.0152-.142
        cyl(g,'iron' if j%4 else 'tread',p+Z*h,.0224,.007,(.08,.102,1),10)
    for j,h in enumerate((-.136,.134)):
        q=p+Z*h
        cyl(g,'marine' if j else 'faded',q,.024,.024,Z,12)
        # Stainless saddles with the ears bent back against the support.
        beam(g,'alloy',q-Y*.017,q+V((.043,-.064,0)),.016,.011,.002)
        cyl(g,'alloy',q+Z*.013,.025,.009,Z,11)
        nut(g,q-Y*.022,-Y,.009,False,'brass')
        clump(g,'crust',q+V((-.011,-.006,.024)),(.021,.017,.014),7,4,.197)
    coat(g,[p+Z*(i*.014-.112) for i in range(13)],.022,.008,-X+Y*.21,69)
    # Patched bare copper braid under the test terminal, leaving the asset
    # strip and the ground emblem exposed.
    a=foot+V((-.041,-.09,1.298))
    b=p+V((-.013,-.011,.132))
    for j in range(3):
        path=[]
        for k in range(15):
            t=k/14
            q=a.lerp(b,t)+V((-.094*sin(pi*t),-.043*sin(pi*t),-.015*sin(t*tau)))
            q+=X*(.004*cos(j*tau/3+k*1.59))+Y*(.004*sin(j*tau/3+k*1.59))
            path.append(q)
        tube(g,'brass' if j==1 else 'pipe',path,.004,5)
    for q,d in ((a,V((-.94,-.19,-.6))),(b,V((-.881,-.346,.586)))):
        d.normalize()
        cyl(g,'brass',q+d*.017,.013,.045,d,10)
        cyl(g,'marker',q+d*.035,.0136,.011,d,10)
    # Small frost tongues and dirty cast-off from the ferrules.
    rng=random.Random(SEED+238)
    for i in range(16):
        p=foot+V((-.044+.019*rng.random(),-.062,rng.uniform(.66,1.72)))
        vs=[]
        for j in range(6):
            t=j/5
            q=p-Z*(.063*t)+X*rng.uniform(-.002,.002)
            vs.append([q-X*.002,q+X*rng.uniform(.003,.008)*(1-t)])
        rows(g,rng.choice(('rust','zinc','stain','flake')),vs,False,False,False,True)
    for i,(x,h) in enumerate(((-.009,.454),(-.076,1.23),(.015,1.482),(-.042,.622))):
        p=foot+V((x,-.06,h))
        clump(g,'crust',p,(.021,.018,.019),9,4,.165)
        icicle(g,p-Y*.01,.032+.027*cos(i*4.18)**2,.008,i)
    g.finish()

def loose_wrap(label,anchor,length,width,seed,face,stripe):
    """A short cloth or PVC tape tail. Baked motion of an inextensible strip. The split tip twists around the wind tangent."""
    g=Batch(label)
    steps=19
    def pos(f):
        points=[]
        p=V((0,0,0))
        for i in range(steps+1):
            t=i/steps
            u=f-2.99*t-seed
            force=gust(u)
            alpha=.971-.864*force+.177*sin(u*.59+seed)+.156*cos(u*.951)
            alpha+=.283*t*sin(.779*u-6.31*t+seed)
            beta=-.316*(1-t)+.238*sin(u*.341+5*t)*t
            d=V((cos(alpha)*cos(beta),cos(alpha)*sin(beta),-sin(alpha)))
            if i: p+=d*(length/steps)
            n=V((sin(alpha)*cos(beta),sin(alpha)*sin(beta),cos(alpha)))
            twist=.233+.743*t*sin(.732*u+seed-3.712*t)
            w=n*cos(twist)+d.cross(n)*sin(twist)
            normal=d.cross(w)
            for j in range(5):
                k=j/4-.5
                split=t**12*(.001,.009,.024,.003,.007)[j]
                q=p+w*(width*k)-d*split+normal*(.0047*cos(k*6+4*t)*sin(pi*t))
                points.extend((q-normal*.00062,q+normal*.00062))
        return points
    g.v=pos(0)
    g.slots={face:0,stripe:1}
    for i in range(steps):
        for k in range(4):
            a=i*10+k*2
            b=a+10
            faces=[(a,a+2,b+2,b),(b+1,b+3,a+3,a+1)]
            if not i: faces.append((a,a+1,a+3,a+2))
            if i==steps-1: faces.append((b,b+2,b+3,b+1))
            if not k: faces.append((a,b,b+1,a+1))
            if k==3: faces.append((a+2,a+3,b+3,b+2))
            g.f.extend(faces)
            shade=int(k==1 if seed==7 else (i in (2,13,14)))
            g.indices.extend([shade]*len(faces))
            g.flat.extend([True,True]+[False]*(len(faces)-2))
    o=g.finish()
    o.location=anchor
    basis=o.shape_key_add(name=PFX+'wrap_rest',from_mix=False)
    data=o.data.shape_keys
    data.name=PFX+label+'_flutter'
    data.use_relative=False
    basis.interpolation='KEY_LINEAR'
    for f in range(1,122):
        key=o.shape_key_add(name=PFX+'wrap_%03d'%f,from_mix=False)
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set('co',[c for v in pos(f) for c in v])
    for f,t in ((0,0.),(121,key.frame)):
        data.eval_time=t
        data.keyframe_insert(data_path='eval_time',frame=f)
    for fc in data.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'


def hand_tools():
    """A battered combination wrench and an uncased driver clipped to
    the ladder. Both are just above the refuelling kit."""
    g=Batch('wrench_hook')
    a=V((LAD-.082,RUNG_Y,RUNG_Z[3]-.006))
    # Bent S clip hooks over the rung, then under the box end.
    path=[a+V((0,y,z)) for y,z in [(.026,-.01),(.034,.036),(-.044,.039),(-.049,-.069),
                     (-.105,-.074),(-.109,-.032)]]
    tube(g,'rust',bend(path,.033,4),.008,8)
    g.finish()
    g=Batch('combination_wrench')
    pivot=a+V((0,-.078,-.072))
    a=pivot-Z*.025
    hoop(g,'alloy',a,Y,.03,.011,17,6)
    hoop(g,'tread',a-Y*.005,Y,.022,.005,12,4)
    end=a+V((.063,-.023,-.39))
    beam(g,'alloy',a-Z*.03,end,.041,.018,.004)
    beam(g,'tread',a+V((.01,-.009,-.07)),end+V((-.006,-.01,.044)),.026,.005,.001)
    for k in range(3):
        p=a.lerp(end,.245+k*.08)
        box(g,'marine' if k else 'warning',p,(.045,.023,.024),.003,(0,-.171,0))
    # Forged jaws with a browned heel and exposed ground faces.
    plate(g,'alloy',[end+V((x,-.015,z)) for x,z in [
      (-.022,.023),(-.046,-.011),(-.039,-.047),(-.012,-.065),(-.018,-.022),
      (.016,-.013),(.037,-.051),(.052,-.033),(.041,.006),(.014,.024)]],Y*.031)
    # Pendulum hangs from the top of the eye. The angled rest pose is
    # pulled nearly straight by gravity in lulls between the gusts.
    ob=g.finish(pivot)
    for f in range(-1,123):
        drag=gust(f-2.3)
        angle=.113-.145*drag+.048*sin(.255*f+1.37)+.031*sin(.349*f-1.93)
        ob.rotation_euler=(.016*sin(.312*f)+.012*drag,angle,
                           .063+.123*sin(.278*f)+.095*drag*sin(.494*f))
        ob.keyframe_insert(data_path='rotation_euler',frame=f)
    g=Batch('service_driver')
    # Driver and fatigued spring clip on the rail.
    p=V((LAD-.198,RUNG_Y-.046,1.009))
    cyl(g,'yellow',p,.021,.129,Z,11,.004)
    for h,mat in [(-.061,'tread'),(-.034,'blacklead'),(.051,'tape')]:
        cyl(g,mat,p+Z*h,.023,.019,Z,11)
    rod(g,'alloy',p-Z*.061,p-Z*.199,.006,8)
    box(g,'tread',p-Z*.197,(.015,.006,.024),.002,(.14,.07,.16))
    box(g,'iron',p+Y*.017,(.073,.058,.034),.004,(0,-.13,-.07))
    nut(g,p+X*.027-Y*.011,-Y,.008,False)
    clump(g,'crust',p+Z*.062,(.025,.025,.017),8,3,.175)
    g.finish()


# Assembly ----------------------------------------------------------------
def build():
    global M,COLL
    M={}
    COLL=bpy.data.collections.new('PLANT')
    bpy.context.scene.collection.children.link(COLL)
    materials()

    # Fuel store, transfer equipment and containment
    tank()
    manway()
    tank_data_plate()
    labels()
    sight()
    recirculation()
    field_service()
    fuel_lines()
    hose()
    hose_fittings()
    scars()
    bund()
    ladder()
    restraints()
    hatches()
    hatch_hardware()
    repairs()

    # Generator and bridge
    exhaust()
    silencer_guard()
    strainer_readout()
    generator()
    controls()
    bridge()
    tray_detail()
    brace_kit()
    split_conduit()
    splice_finish()

    # Snow contact is authored on the supporting pieces, not on the yard.
    tank_snow()
    cap_snow()
    pan_snow()
    tray_snow()
    generator_snow()
    motor_shudder()
    rime()
    wind_chips()

    # Other moving pieces. The flapper and pilot lights are keyed on assembly.
    tether()
    ladder_tape()
    feeder_tally()
