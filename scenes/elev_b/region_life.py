"""West freight pallet. X east, Y north, Z up. All positions in metres relative
to FREIGHT_BASE. Bags use their own local coordinates, long dimension along Y.
Two independent tethers. No simulation, cache, driver or render-time dependency.

For the next pass, change START / TRAVEL / TWIST for silhouette or EYES for the
pallet sockets. pose() drives the pack and the tether solve together. All cloth
overlays call surface(q) with one component of q held at -1 or +1. Alter its
pressure field with the straps in webbing(). The final keying pass, load_patch(),
carries the skin and every sewn layer near a loaded tab along together.
"""
import math
from math import pi, sin, cos, exp, radians
import random
import bpy
from mathutils import Vector as V, Euler, Matrix
import base, shared, craft

# Pallet inventory. Four moulded guards on the box, two sewn on the pack.
SEED = 771
HARD_CASES, SMALL_POUCHES, SERVICE_BAGS = 1,1,1
BANDS, TETHERS, CLIPS, BUCKLES, ZIPS, HANDLES = 4,2,4,3,2,3
LABELS, GUARDS, REELS, KEEPERS, TAGS = 2,6,1,1,2
SCUFF_COUNT, RUNNER_NICKS = 19,24
NET_COLS, NET_ROWS = 7,5
PACK_GRID, POUCH_GRID = (60,80,48),(30,38,26)
TETHER_STEPS, BOW_STEPS = 58,90
STRETCH_AT_CHECK = .019

# Design points in pallet coordinates. +Y moves toward the coupling.
# TWIST is in degrees. BIG and SMALL are half sizes. All timing is global.
START = (-1.904, .071, 1.427)
TRAVEL = (-.298, .746, .115)
TWIST = ((6.,11.,-7.), (13.,17.,-25.))
CHECK, HOLD = 125,225
BIG = (.492,.65,.394)
SMALL = (.339,.443,.367)
CASE = (-.764,-.503,-.04)
POUCH = (-.658,.704,-.33)
EYES = ((-1.096,-.974,.924), (-.778,-.047,.936))
NET_CLEATS= ((-.326,.185,-.364),(-.326,1.098,-.364))
NET_FEET= ((-.679,.268,-.754),(-.679,1.124,-.754))
ROOT='LIFE_'
O=(0.,0.,0.)
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))


def obj(name, data, parent, pos=O):
    o=bpy.data.objects.new(ROOT+name,data)
    C.objects.link(o)
    o.parent=parent
    o.location=pos
    if data is None: o.empty_display_size=.06
    return o

def mesh(name,parent,vs,fs,mat,bevel=0.,smooth=False,segments=2):
    me=bpy.data.meshes.new(ROOT+name)
    me.from_pydata(vs, [], fs)
    me.materials.append(M[mat])
    me.update()
    ob=obj(name,me,parent)
    if smooth: me.polygons.foreach_set("use_smooth",[True]*len(fs))
    if bevel:
        b=ob.modifiers.new('Pressed edges','BEVEL')
        b.width=bevel
        b.segments=segments
        b.harden_normals=True
        b.limit_method='ANGLE'
    return ob

class Pieces:
    """Combine fittings into one mesh per finish and part family."""
    def __init__(self,parent,name):
        self.parent,self.name,self.groups=parent,name,{}
    def add(self,vs,fs,m,r=0.,segments=2,smooth=False):
        v,f=self.groups.setdefault((m,r,segments,smooth),([],[]))
        n=len(v)
        v.extend(vs)
        f.extend(tuple(n+j for j in face) for face in fs)
    def box(self,c,d,m,r=.003,rot=None,seg=2):
        c=V(c)
        vs=[V((x*d[0]/2,y*d[1]/2,z*d[2]/2)) for x,y,z in shared._SIGNS]
        self.add([c+(rot@v if rot else v) for v in vs],shared._BOX_FACES,m,r,seg)
    def bar(self,a,b,w,m,r=.003,h=None):
        a,b=V(a),V(b)
        v=b-a
        self.box((a+b)/2,(w,h or w,v.length),m,r,v.to_track_quat('Z','Y').to_matrix())
    def pin(self,a,b,rad,m,n=12,r=0):
        a,b=V(a),V(b)
        t=(b-a).normalized()
        u=t.orthogonal().normalized()*rad
        v=t.cross(u)
        vs=[p+u*cos(2*pi*j/n)+v*sin(2*pi*j/n) for p in [a,b] for j in range(n)]
        faces=[(j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n)]
        faces.extend([tuple(reversed(range(n))),tuple(range(n,2*n))])
        self.add(vs,faces,m,r)
    def hose(self,path,r,m,n=8,closed=False):
        vs,fs=tubedata(path,r,n,closed)
        self.add(vs,fs,m,smooth=True)
    def finish(self):
        return [mesh(self.name+'_'+m,self.parent,v,f,m,r,sm,seg)
                for (m,r,seg,sm),(v,f) in self.groups.items()]

def tubedata(path,r,n=8,closed=False,ref=None):
    vs,fs=[],[]
    path=[V(p) for p in path]
    L=len(path)
    for i,p in enumerate(path):
        t=(path[(i+1)%L if closed else min(i+1,L-1)]-path[i-1 if closed else max(0,i-1)]).normalized()
        if i==0: u=t.orthogonal().normalized() if ref is None else ref
        v=t.cross(u).normalized()
        u=v.cross(t).normalized()
        rad=r if isinstance(r,(float,int)) else r[i]
        vs.extend(p+rad*(cos(2*pi*j/n)*u+sin(2*pi*j/n)*v) for j in range(n))
        if i or closed:
            a,b=((i-1)%L)*n,i*n
            fs.extend((a+j,a+(j+1)%n,b+(j+1)%n,b+j) for j in range(n))
    if not closed:
        fs.extend([tuple(reversed(range(n))),tuple(range(n*(L-1),n*L))])
    return vs,fs

# Finishes are shared inside this collection only. No external textures.
def matlib():
    mats={k:shared.material(k,ROOT) for k in ('ink','graphite','alloy','rubber')}
    for name,tint,met,rough in [
        ('Canvas','#E3DDCF',0,.72),('Used','#ADA897',0,.74),
        ('Binding','#85816F',0,.72),('Web','#29333C',.0,.61),
        ('Linen','#BEBAA6',0,.69),('Selvedge','#615F57',.01,.64),('Load','#E9B45A',.093,.41),
        ('Shell','#859096',.24,.444),('Trim','#4E555D',.47,.372),
        ('Wear','#C4C9CA',.7,.32),('Plait','#424851',.03,.51),('Tracer','#D4CCB9',.02,.46),
        ('Ear','#C69A54',0.,.63),('Marking','#EBE9DA',.0,.7),
        ('Chafe','#444B50',.012,.788)]:
        mats[name]=shared._surface(ROOT+name,tint,met,rough)
    for i,name in enumerate(('Canvas','Used','Binding','Web','Shell','Trim','Load')):
        craft.vary(mats[name],hue=.009,value=.13,rough=.12,scale=6.,seed=i+1)
        if i<2:
            # Contact from the harness has transferred grey-brown soil to the
            # fabric. It follows the pattern even through keyed deformation.
            m=mats[name]
            nt=m.node_tree
            bs=craft.principled(m)
            scuff=nt.nodes.new('ShaderNodeAttribute')
            scuff.attribute_name='LIFE_contact'
            mult=nt.nodes.new('ShaderNodeMixRGB')
            mult.blend_type='MULTIPLY'
            mult.inputs[2].default_value=(.36,.296,.23,1.)
            nt.links.new(scuff.outputs['Fac'],mult.inputs[0])
            nt.links.new(bs.inputs['Base Color'].links[0].from_socket,mult.inputs[1])
            nt.links.new(mult.outputs['Color'],bs.inputs['Base Color'])
        if i<4:
            m=mats[name]
            shader=craft.principled(m)
            shader.inputs['Sheen Weight'].default_value=.24
            shader.inputs['Sheen Roughness'].default_value=.55
            # Irregularity of coated canvas, well above the thread scale.
            nt=m.node_tree
            n=nt.nodes.new('ShaderNodeTexNoise')
            n.inputs['Scale'].default_value=73.
            n.inputs['Detail'].default_value=2.
            t=nt.nodes.new('ShaderNodeTexCoord')
            nt.links.new(t.outputs['Object'],n.inputs['Vector'])
            b=nt.nodes.new('ShaderNodeBump')
            b.inputs['Distance'].default_value=.0025
            b.inputs['Strength'].default_value=.32
            nt.links.new(n.outputs['Fac'],b.inputs['Height'])
            nt.links.new(b.outputs['Normal'],shader.inputs['Normal'])
    # Dull high-friction coating on the middle skid.
    craft.principled(mats['Chafe']).inputs['Specular IOR Level'].default_value=.13
    # Small amount of fibre scatter at the unlined edges of the safety line.
    for name,strength in [('Tracer',.087),('Plait',.04)]:
        mat=mats[name]
        nt=mat.node_tree
        trans=nt.nodes.new('ShaderNodeBsdfTranslucent')
        trans.inputs[0].default_value=mat.diffuse_color
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=strength
        nt.links.new(craft.principled(mat).outputs[0],mix.inputs[1])
        nt.links.new(trans.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs['Surface'])
    return mats

# Rigid hardware --------------------------------------------------------------
def rack(root):
    """Two full-depth spars, four feet exactly on the pad face, three open skids."""
    p=Pieces(root,'Pallet')
    hy,hz=[s/2-.107 for s in base.PAD_SIZE]
    for y in (-hy,hy):
        p.box((-.126,y,0),(.128,.113,1.754),'Trim',.012)
        p.box((-.194,y,0),(.016,.043,1.529),'alloy',.003)
        for z in (-hz,hz):
            p.box((-.035,y,z),(.07,.203,.19),'graphite',.014)
            p.box((-.118,y,z),(.105,.175,.158),'alloy',.009)
            p.pin((-.174,y,z),(-.204,y,z),.047,'ink',12)
            p.pin((-.2,y,z),(-.219,y,z),.031,'alloy',6)
    for z in (-.745,.726):
        p.box((-.236,0,z),(.13,2.386,.095),'Trim',.01)
        p.box((-.304,0,z),(.018,2.322,.054),'alloy',.005)
        for y in (-1.14,-.974,.056,1.081):
            p.pin((-.315,y,z),(-.336,y,z),.026,'graphite',8)
    for y in (-.979,.073,1.057):
        p.box((-.241,y,0),(.125,.107,1.54),'graphite',.008)
        # The middle skid screens the highly reflective side of the case.
        if abs(y)<.12: y=.107
        nose=-1.143 if y<.2 else -.823
        p.box(((nose-.203)/2,y,-.803),(-nose-.186,.087,.093),'Chafe' if abs(y)<.12 else 'graphite',.013)
        p.box((-.256,y,-.871),(.119,.095,.293),'Trim',.008)
        p.bar((-.247,y,-.983),(nose+.182,y,-.828),.056,'Shell')
        p.box((nose,y,-.802),(.108,.122,.124),'graphite',.009)
        p.pin((nose-.048,y,-.802),(nose-.068,y,-.802),.032,'alloy',10)
        p.pin((nose-.061,y,-.802),(nose-.073,y,-.802),.017,'ink',6)
        if y<.2:
            for x in (-.44,-1.001):
                p.box((x,y-.023,-.734),(.138,.125,.066),'rubber',.007)
    for x,y,z in EYES:
        p.box(((x-.185)/2,y,.776),(-x-.11,.107,.091),'Trim',.009)
        p.box((-.26,y,.748),(.18,.227,.129),'graphite',.012)
        p.box((x,y,.829),(.14,.149,.113),'alloy',.01)
        # Ball seat low in a ferrule, for an eye free to take up any lead.
        p.pin((x,y,.877),(x,y,z+.047),.049,'Trim',16,.005)
        p.pin((x,y,z+.034),(x,y,z+.055),.055,'alloy',16,.003)
        p.pin((x,y,z+.052),(x,y,z+.068),.041,'ink',16,.003)
        p.box((x,y,.875),(.086,.176,.037),'graphite',.005)
        for s in (-1,1):
            p.pin((x-.042,y+s*.059,.854),(x-.062,y+s*.059,.854),.018,'Wear',6)
        # Toggle bears down on a moulded runner rather than the lid seal.
        p.box((-.636,y,.704),(.166,.132,.088),'ink',.008)
        p.box((-.638,y,.659),(.153,.103,.035),'rubber',.004)
    # Beam across the mouth of the fixed sling and two forked eyes.
    p.box((-.668,.57,-.805),(.073,1.174,.077),'Trim',.006)
    for x,y,z in NET_FEET:
        p.box((x,y,z-.014),(.124,.087,.089),'alloy',.009)
    p.box((-.248,.661,.384),(.129,.161,.711),'Trim',.009)
    p.box((-.264,.718,-.34),(.136,.09,.67),'ink',.006)
    for x,y,z in NET_CLEATS:
        p.box((x+.089,y-.036,z),(.108,.154,.148),'Trim',.009)
        p.pin((x+.06,y,z),(x-.018,y,z),.031,'Wear',10)
        p.pin((x-.023,y,z),(x-.009,y,z),.038,'graphite',10)
    p.finish()

def hardcase(root):
    h=obj('Transit',None,root,CASE)
    p=Pieces(h,'Shell')
    p.box((.069,0,0),(.739,1.16,1.337),'Shell',.071,seg=4)
    p.box((-.283,0,0),(.072,1.196,1.369),'rubber',.022)
    p.box((-.361,0,0),(.147,1.184,1.36),'Shell',.047,seg=3)
    for y in (-.477,.477):
        for z in (-.599,.599):
            p.box((-.39,y,z),(.136,.229,.17),'graphite',.033,seg=3)
            p.pin((-.449,y,z),(-.469,y,z),.035,'Trim',10)
            p.pin((-.462,y,z),(-.475,y,z),.017,'alloy',6)
        p.box((-.444,y,0),(.07,.113,1.08),'Trim',.021)
        p.box((.061,y,.661),(.596,.11,.063),'Trim',.014)
        p.box((.063,y,-.663),(.614,.106,.043),'Trim',.012)
        for z in (-.082,.371):
            p.box((.404,y,z),(.142,.128,.169),'graphite',.017)
    for z in (-.45,.45):
        p.box((.329,-.526,z),(.19,.139,.22),'Trim',.02)
        p.box((-.297,.599,z),(.227,.062,.129),'alloy',.015)
        p.box((-.331,.63,z),(.08,.04,.086),'graphite',.008)
        p.pin((-.285,-.607,z-.149),(-.285,-.607,z+.149),.036,'Trim',10)
        for d in (-.108,.108):
            p.pin((-.285,-.607,z+d-.035),(-.285,-.607,z+d+.035),.042,'alloy',10)
            p.box((-.25,-.586,z+d),(.194,.052,.075),'Trim',.005)
    for y in (-.307,-.116,.157,.305):
        p.box((-.414,y,-.19),(.094,.098,.609),'Shell',.025)
    p.box((-.444,.027,.378),(.034,.59,.217),'Trim',.016)
    p.box((-.467,.027,.378),(.021,.483,.163),'ink',.007)
    p.box((-.496,.022,.34),(.052,.373,.049),'alloy',.016)
    for y in (-.18,.225):
        p.box((-.494,y,.381),(.069,.048,.137),'Trim',.01)
        p.pin((-.514,y,.409),(-.535,y,.409),.016,'Wear',8)
    p.box((-.437,.015,.19),(.023,.309,.146),'Trim',.007)
    # Pressure relief valve under the label, two over-centre latches bridging
    # the continuous gasket. Keep a broad plain panel between the skids.
    p.pin((.232,.258,.658),(.232,.258,.691),.084,'ink',16)
    p.pin((.232,.258,.687),(.232,.258,.711),.052,'Trim',10)
    p.box((.232,.258,.718),(.029,.115,.021),'alloy',.005)
    for y in (-.329,.285):
        for s in (-1,1):
            p.box((-.273,y,s*.68),(.206,.107,.046),'graphite',.008)
            p.box((-.229,y,s*.71),(.141,.077,.026),'alloy',.006)
            p.pin((-.314,y-.056,s*.703),(-.314,y+.056,s*.703),.019,'Trim',10)
    # Moulding split catches the lower light, slight bow on a deep panel.
    for y in (-.43,.428):
        p.box((.076,y,.681),(.518,.027,.019),'Shell',.005)
        p.box((.076,y,-.675),(.494,.023,.012),'Shell',.004)
    for y in (-.477,.477):
        p.box((-.475,y,-.151),(.013,.02,.621),'Shell',.004)
    p.box((.049,-.063,-.665),(.278,.468,.026),'Trim',.008)
    p.box((.048,-.062,-.678),(.214,.388,.01),'Shell',.003)
    p.finish()
    scuffed_case(h)
    return h

def scuffed_case(parent):
    # The case has slid past an edge. Parallel marks run off the patch at one end.
    p=Pieces(parent,'Transit_wear')
    rng=random.Random(SEED)
    for i in range(SCUFF_COUNT):
        length=rng.uniform(.036,.161)
        centre=V((.065+rng.uniform(-.038,.023),-.15+rng.uniform(-.086,.21),.6691))
        tip=V((length,length*rng.uniform(.21,.37),0))
        w=Y*rng.uniform(.0008,.0045)
        p.add([centre-tip*.54,centre-w,centre+tip*.46,centre+w],[(0,1,2,3)],'Wear' if i%4 else 'Trim')
    # Corners and exposed runner rubbed through to primer, clustered at the
    # latch end where a frame has touched the paint.
    for i in range(RUNNER_NICKS):
        x,y=rng.uniform(-.174,.067),.477+rng.uniform(-.028,.028)
        rev=(i<11)
        length=rng.uniform(.016,.097)
        c=V((x,y,.693)) if not rev else V((-.4794,-y,rng.uniform(.199,.478)))
        u=X if not rev else Z
        w=Y*rng.uniform(.001,.004)
        p.add([c-length*.65*u,c-w,c+length*.45*u,c+w],[(0,1,2,3)],'Wear' if i%5 else 'graphite')
    p.finish()

# Sewn pieces, harness channels and wear --------------------------------------
def dent(v):
    return exp(-v*v)

def surface(q,big=True,lift=0.):
    """A six-panel bag. q is a point on a unit cube. Work in the same pattern
    coordinates for the body, its compression channels and all sewn overlays."""
    x,y,z=q
    w,l,h=BIG if big else SMALL
    k=(x**6+y**6+z**6)**(-1/6)
    p=V((x*w,y*l,z*h))*k
    n=V((x**5/w,y**5/l,z**5/h)).normalized()
    band=y+.39 if big else y-.06
    dc=(x-.27*y+.035)
    folds=sin(12*x+4*y-6*z)*sin(7*y-4*z+1.2*x)
    pinch=dent(band/.151)
    other=dent((y-.54)/.109) if big else 0.
    cross=dent(dc/.181) if big else 0.
    k=1-.84*max(pinch,cross,other)
    d=.011*sin(4*x+3*y+3*z)+.009*sin(4*z-7*y+2*x)
    d+=k*(.008*folds+.003*cos(21*y+16*x-9*z)*sin(15*z+4*x)+.002*cos(25*x+7*y+23*z))
    d+=.014*(1-y*y)-.042*pinch-.031*other-.024*cross
    # Bias in the stuffing and a few sharp dragged folds from the end gussets.
    d+=.02*sin(1.7*y+.51*z-1.3*x)+.023*(1-x*x)*(1-y*y)
    d+=k*(.009*dent((y+.87-.06*z-.057*x)/.058)-.015*dent((y+.81-.09*z-.036*x)/.050))
    d+=k*.017*dent((x+.71-.20*y-.035*sin(9*y+1.9*z))/.06)*dent((y-.34)/.58)
    d-=k*.016*dent((x+.61-.29*y-.05*sin(6*y+2*z))/.062)*dent((y-.52)/.49)
    d-=k*.014*dent((z-.32-.45*y+.1*x)/.056)*dent((y+.37)/.49)
    d-=.014*dent((abs(y)-.829)/.046)
    d-=.011*dent((z+.673-.024*sin(5*y))/.057)
    # End draw and two fine ridges running out of the compression channels.
    d+=k*.014*sin(18*y+10*z+2*x)*dent((z+.38+.36*y)/.34)*dent((x-1)/.34)
    d+=k*.011*sin(19*x-7*y+6*z)*dent((x+.41+.39*y)/.21)*dent((y-.61)/.59)
    # Two end welts draw a bias fan into the bright lower panels. The shallow
    # stretched flat between them is where the folding patch is sewn.
    fan=sin(20*x+11*y+2*z)*dent((y-.73)/.25)*dent((z+.98)/.24)
    roll=sin(22*z+7*x-8*y)*dent((y+.73)/.23)*dent((x+.97)/.26)
    d+=k*(.012*fan+.008*roll)
    d-=.017*dent((y+.72-.142*(x+z))/.052)*dent((z+.77)/.4)
    p+=n*(lift+d*(1 if big else .64))
    return p

def rub(q,big):
    x,y,z=q
    harness=(.41*dent((y+.392)/.153)+.3*dent((y-.544)/.123)+
             .2*dent((x-.27*y+.035)/.155)) if big else .44*dent((y-.06)/.17)
    end=.21*dent((abs(y)-.822)/.108)+.17*dent((z-.54)/.107)
    corners=.38*(abs(x*y*z)**4)
    stain=.16*dent((x+.52)/.28)*dent((y+.83)/.18)*dent((z-.68)/.34)
    pattern=.91+.143*sin(25*x+23*z-10*y)+.128*cos(6*x-17*z-8*y)
    return min(1.,(harness+end+corners+stain)*pattern)

def cushion(parent,big):
    vertices,faces,idx,grid=[],[],{},{}
    soil=[]
    size=PACK_GRID if big else POUCH_GRID
    for axis in range(3):
        a,b=(axis+1)%3,(axis+2)%3
        for side in (-1,1):
            for i in range(size[a]+1):
                for j in range(size[b]+1):
                    key=[0,0,0]
                    key[axis]=size[axis] if side==1 else 0
                    key[a],key[b]=i,j
                    key=tuple(key)
                    if key not in idx:
                        idx[key]=len(vertices)
                        q=[2*v/s-1 for v,s in zip(key,size)]
                        vertices.append(surface(q,big))
                        soil.append(rub(q,big))
                    grid[i,j]=idx[key]
                    if i*j:
                        f=(grid[i-1,j-1],grid[i,j-1],grid[i,j],grid[i-1,j])
                        faces.append(f[::side])
    body=mesh('Tool_wrap' if big else 'Tool_pouch',parent,vertices,faces,'Canvas' if big else 'Used',smooth=True)
    attr=body.data.attributes.new('LIFE_contact','FLOAT','POINT')
    attr.data.foreach_set('value',soil)
    return body

def sheet(name,parent,fn,nu,nv,mat,th=.005,loop=False):
    vs=[fn(i/nu,j/nv) for i in range(nu if loop else nu+1) for j in range(nv+1)]
    fs=[]
    for i in range(nu):
        for j in range(nv):
            a=i*(nv+1)+j
            b=((i+1)%nu if loop else i+1)*(nv+1)+j
            fs.append((a,b,b+1,a+1))
    ob=mesh(name,parent,vs,fs,mat,smooth=True)
    if th:
        s=ob.modifiers.new('Folded thickness','SOLIDIFY')
        s.thickness=th
        s.offset=0.
    return ob

def perimeter(t):
    """Top, outer, sunward and inner sides of a section."""
    t=(t%1)*4
    if t<1: return 1-2*t,1
    if t<2: return -1,3-2*t
    if t<3: return 2*t-5,-1
    return 1,2*t-7

def edge_colour(o,m,n,cols):
    """Selvedge woven in a second thread."""
    o.data.materials.append(M[m])
    for j,f in enumerate(o.data.polygons):
        if j%n in cols: f.material_index=1
    return o

def webbing(parent,big):
    for y,dy,mat,edge in ([(-.39,.167,'Web','Selvedge'),(.54,.123,'Binding','Linen')] if big else [(.06,.201,'Web','Selvedge')]):
        def belt(t,u):
            x,z=perimeter(t)
            a=.015*dent((z-.543)/.22)+.009*dent((z+.677)/.10)
            v=y+dy*(u-.5)+.012*sin(t*4*pi)+.019*max(0.,-z)*x
            return surface((x,v,z),big,.008+a)
        edge_colour(sheet('Compression',parent,belt,120,8,mat,.009,True),edge,8,(0,7))
    if big:
        def diag(t,u):
            y,z=perimeter(t)
            a=.012*dent((z-.542)/.24)+.008*dent((z+.67)/.20)
            a+=.012*(dent((y+.39)/.158)+dent((y-.54)/.129))
            return surface((.27*y-.035+.216*(u-.5),y,z),True,.009+a)
        edge_colour(sheet('New_sling',parent,diag,160,9,'Web',.012,True),'Selvedge',9,(0,8))
        # Sealed tail doubles back out of the cam, tucked into a flat retainer.
        def tail(t,u):
            x=-.53+.29*t+.019*u*t**4
            y=-.39+.15*(u-.5)+.038*t*t
            return surface((x,y,1),True,.019+.037*sin(pi*t)**2+.016*t**3)
        edge_colour(sheet('Cut_end',parent,tail,20,6,'Selvedge',.008),'Binding',6,(0,))
        def retainer(t,u):
            return surface((-.278+.067*t,-.368+.22*(u-.5),1),True,.022+.024*sin(pi*u))
        sheet('Keeper_fold',parent,retainer,4,10,'Binding',.009)

def ziprun(parent,big):
    def zipper(t,u):
        y,x=perimeter(t)
        return surface((x,y,.545+.111*(u-.5)),big,.006)
    edge_colour(sheet('Closure',parent,zipper,184,4,'Linen',.006,True),'Binding',4,(1,2))
    parts=Pieces(parent,'Teeth')
    parts.hose([zipper(i/184,.5) for i in range(184)],.008,'Trim',6,True)
    # Opposed gloved pull tabs. Both parked in the same short section.
    for s in (-1,1):
        t0=.914+s*.009 if big else .561+s*.008
        q=zipper(t0,.5)
        tangent=(zipper(t0+.004,.5)-zipper(t0-.004,.5)).normalized()*s
        u=tangent.cross(Z).normalized()
        rot=Matrix((tangent,u,tangent.cross(u))).transposed()
        parts.box(q,(.054,.04,.032),'Trim',.005,rot)
        path=[]
        for j in range(15):
            t=2*pi*j/15
            outward=Y if big else -X
            h=(.011+.026*(1+cos(t))+.01*sin(t))*(1 if s<0 else .62)
            path.append(q+outward*h+tangent*(.072+.062*cos(t))+Z*(.021*sin(t)-.027*(1+cos(t))))
        parts.hose(path,.009,'Load' if big and s>0 else 'Wear',6,True)
    parts.finish()

def buckle(parent,q,big,mat='Load'):
    # Stamped channel with two slotted guides around a spring-loaded thumb plate.
    p=Pieces(parent,'Buckle')
    up=abs(q[2])==1.
    r=X if up else Z
    u=(surface(V(q)+.059*r,big)-surface(V(q)-.059*r,big)).normalized()
    v=(surface(V(q)+.068*Y,big)-surface(V(q)-.068*Y,big)).normalized()
    n=u.cross(v).normalized()
    v=n.cross(u)
    scale=1. if up else .811
    c=surface(q,big,.027)
    rot=Matrix((u,v,n)).transposed()
    def point(x,y,z):
        return c+(u*x+v*y+n*z)*scale
    def press(coords,d,m,r=.004):
        p.box(point(*coords),V(d)*scale,m,r,rot)
    press((0.,0.,0.),(.136,.157,.03),'graphite',.008)
    for sign in (-1,1):
        press((0,sign*.076,.006),(.202,.018,.045),'Trim')
        p.pin(point(sign*.093,-.082,.011),point(sign*.093,.082,.011),.011, 'Wear',10)
        press((.009,sign*.059,.031),(.138,.024,.033),mat)
        p.pin(point(.049,sign*.076,.023),point(.049,sign*.092,.023),.018,'alloy',8)
    press((.006,0,.029),(.128,.115,.027),mat,.007)
    press((-.047,.003,.046),(.029,.122,.02),mat)
    press((.046,.0,.043),(.016,.068,.006),'Trim',.002)
    # The thumb and a glove have taken the finish off one corner.
    if up:
        for y,w in ((-.023,.031),(.018,.011),(.041,.019)):
            press((-.057,y,.056),(.005,w,.0025),'Wear',.0005)
        press((.011,.02,.044),(.005,.041,.002),'Linen',0)
    p.finish()

def handle(parent,big,top):
    # Grip is creased back toward one of the two bar-tacked ends.
    high=.106 if top else (.125 if big else .071)
    def handle_q(t,u):
        b=(.145 if top else (.089 if big else -.073))*sin(pi*t)+.145*(u-.5)
        y=(-.375+.84*t) if big else -.37+.7*t
        if top: return (.49+b,y,1.)
        return (-1.,y,b+(.732 if big else .391))
    def point(t,u):
        h=high*sin(pi*t)**.81*(.93-.32*sin(2*pi*t+.42))+.016
        if big: h+=.005*(1-t)
        return surface(handle_q(t,u),big,h+.029*(u-.5)*sin(2*pi*t))
    edge_colour(sheet('Grab',parent,point,38,6,'Linen',.009),'Binding',6,(0,5))
    def grip(t,u):
        a=.34+.43*t
        return point(a,u)+(Z if top else -X)*(.006+.012*sin(pi*u))
    edge_colour(sheet('Grip',parent,grip,14,6,'Binding',.009),'Linen',6,(0,))
    # Small stitched turnbacks. Pad the two folds against the tensile web.
    p=Pieces(parent,'Grip_return')
    for t0 in (.056,.944):
        p.hose([point(t0,u/8) for u in range(9)],.006,'Binding',6)
    p.finish()
    for t0 in (0.,1.):
        def anchor(t,u):
            a=handle_q(t0+.153*(t-.5),1.33*(u-.5)+.5)
            return surface(a,big,.016 if big else .009)
        edge_colour(sheet('Tack',parent,anchor,6,4,'Binding',.008),'Linen',4,(3,))

def label(parent,big):
    # The upper corner of the log patch is lifting off the hook-and-loop.
    def position(t,u):
        return (-.826+.466*t-.053*u,-.189+.474*u+.035*t,1) if big else (-1,-.764+.513*t,-.159+.423*u)
    def backing(t,u):
        return surface(position(1.07*t-.035,1.062*u-.031),big,.004)
    sheet('Label_base',parent,backing,15,11,'Binding',.012)
    def patch(t,u):
        curl=max(0,(t+u-1.54)/.46)
        t-=curl*curl*.173 if big else .0
        q=position(t,u)
        return surface(q,big,.012+(.059 if big else .008)*curl**2+.0015*sin(u*8+t*3))
    edge_colour(sheet('Dispatch',parent,patch,17,12,'Marking',.005),'Linen',12,(0,11))
    parts=Pieces(parent,'Label')
    out=Z if big else -X
    def run(t0,t1,u0,u1,colour='Trim'):
        vs=[patch(t0+(t1-t0)*i/12,u)+out*.005 for i in range(13) for u in (u0,u1)]
        fs=[(k,k+2,k+3,k+1) for k in range(0,24,2)]
        parts.add(vs,fs,colour)
    run(.083,.88,.092,.188,'Binding')
    for j in range(8):
        run(.123,.493 if j%3 else .422,.292+j*.067,.303+j*.067+.024*(j%2))
    run(.61,.704,.283,.754)
    run(.712,.845,.536,.605)
    run(.769,.846,.289,.432)
    run(.12,.60,.851,.889,'Binding')
    parts.finish()

def guard(parent,corner):
    """Trihedral bias-cut end reinforcement. Rolled and faded at the join."""
    p=Pieces(parent,'Wear_patch')
    d=(.397,.332,.43)
    for axis in range(3):
        a,b=(axis+1)%3,(axis+2)%3
        def point(t,u):
            q=list(corner)
            q[a]*=1-d[a]*t*(1-.38*u)
            q[b]*=1-d[b]*u*(1-.38*t)
            return surface(q,True,.007+.003*sin(18*t)*sin(7*u))
        edge_colour(sheet('Corner',parent,point,9,9,'Linen',.006),'Binding',9,(8,))
        p.hose([point(j/9,1.) for j in range(10)],.005,'Binding',5)
        p.hose([point(1.,j/9) for j in range(10)],.005,'Binding',5)
        p.hose([point(j/8,0) for j in range(9)],.009,'Canvas',6)
    p.finish()

def panel_seams(parent,big):
    p=Pieces(parent,'Gusset')
    # Cap at each end gathered into a welt. On the small pack a single hem.
    for y in (-.826,.815) if big else (.827,):
        ps=[]
        for j in range(120):
            x,z=perimeter(j/120)
            a=.009*sin(x*6+z*5)
            ps.append(surface((x,y+a,z),big,.004))
        p.hose(ps,.009 if big else .007,'Binding',6,True)
    ps=[]
    for j in range(156):
        y,x=perimeter(j/156)
        ps.append(surface((x,y,-.68+.027*sin(6*y+1.5*x)),big,.004))
    p.hose(ps,.009,'Linen' if big else 'Binding',6,True)
    if big:
        # One re-sewn split travels round onto the sunward face.
        def repair(t,u):
            x=-.685+.27*t+.042*sin(2*pi*t-.53)+.087*(u-.5)
            y=-.18+.52*t
            return surface((x,y,-1),True,.008)
        edge_colour(sheet('Rebound_seam',parent,repair,22,4,'Linen',.005),'Binding',4,(1,2))
        for i in range(8):
            t=i/9+.074
            p.hose([repair(t-.019,.023),repair(t,.53)-Z*.003,repair(t+.02,1)],.004,'Binding',5)
        # Small low-contrast outside sleeve. Softly packed, sewn on three sides.
        def part(t,u):
            x=.216+.633*t+.025*u
            y=-.177+.493*u-.051*t
            puff=.041*sin(pi*t)**.62*sin(pi*u)**.55
            return surface((x,y,-1.),True,.006+puff)
        edge_colour(sheet('Sleeve',parent,part,16,16,'Linen',.005),'Binding',16,(14,15))
        for u in (.045,.828):
            p.hose([part(j/16,u) for j in range(17)],.006,'Canvas',6)
        for t in (.05,.95):
            p.hose([part(t,j/13) for j in range(14)],.006,'Canvas',6)
    p.finish()

def bag(parent,big):
    cushion(parent,big)
    webbing(parent,big)
    ziprun(parent,big)
    handle(parent,big,False)
    label(parent,big)
    panel_seams(parent,big)
    if big:
        handle(parent,True,True)
        buckle(parent,(-.62,-.39,1),True)
        buckle(parent,(-1,.54,-.02),True,'Trim')
        guard(parent,(-1,-1,1))
        guard(parent,(1,1,-1))
    else:
        buckle(parent,(-1,.06,.03),False,'alloy')

# The two restraints share no hardware. Endpoints follow the same pose function
# as the moving pack, including the different phase of the check in rotation.
SNAPS=tuple(sorted(set((*range(1,HOLD,6),*range(87,179,2),*range(103,125),CHECK,HOLD))))
TAB_Q=((-.305,-1,.04),(1,-.39,-.21))
LOOPS=(V((-.67,-.73,.77)),V((.83,-.63,.48)))

def advance(g,peak=CHECK,loss=.204):
    # Already coasting at the cut. Allow 16 frames of spring compression
    # before the stop. One recoil with a vanishing terminal velocity.
    lead=16.
    if g<=peak:
        t=peak-g
        return 1-(t*t/(2*lead) if t<lead else t-lead*.5)/(peak-1.-lead*.5)
    t=min((g-peak)/(HOLD-peak),1.)
    return 1-loss*(1-(1+3*t)*(1-t)**3)

def pose(g):
    p=advance(g)
    a=advance(g,CHECK+8,.18)
    angle=Euler([radians(x+a*(y-x)) for x,y in zip(*TWIST)])
    return V(START)+V(TRAVEL)*p,angle

def linearize(o):
    act=o.animation_data.action
    act.name=o.name+'_motion'
    for fc in act.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'

def morph(ob,keys):
    """Local span support for each sample keeps all deformations deterministic."""
    ob.shape_key_add(name='Rest',from_mix=False)
    ob.data.shape_keys.name=ob.name+'_deform'
    for k,pts in enumerate(keys[1:],1):
        key=ob.shape_key_add(name='f%03d'%SNAPS[k],from_mix=False)
        key.data.foreach_set('co',[c for p in pts for c in p])
        for j in range(k-1,min(k+2,len(SNAPS))):
            key.value=float(k==j)
            key.keyframe_insert('value',frame=SNAPS[j])
    linearize(ob.data.shape_keys)

# The empty follows the centre of mass. Locally, the two sewn-in ears give
# under load and the soft filling bunches just behind the bartacks.
PULLS=((74,.0),(94,.08),(105,.26),(113,.60),(122,.91),(129,1.),
       (141,.66),(153,.32),(171,.141),(203,.074),(HOLD,.066))
def load(g):
    if g<=PULLS[0][0]: return 0.
    for (f0,p0),(f1,p1) in zip(PULLS,PULLS[1:]):
        if g<=f1: return p0+(p1-p0)*(g-f0)/(f1-f0)
    return PULLS[-1][1]

def ear(i):
    return surface(TAB_Q[i],True,.014)

def give(p,where):
    # Smooth support, compact to avoid distorting the metal fittings.
    d=V(O)
    for a,u,v,amplitude in where:
        e=p-a
        l=e.length_squared/.071
        if l<1:
            b=(1-l)**2
            f=e.dot(v)
            d+=u*(amplitude*b+.011*sin(49*f)*b*min(5*l,1.))-v*(.126*f*b)
    return d

def ear_basis():
    return ((ear(0),V((.32,-.93,-.19)).normalized(),X,.027),
            (ear(1),V((.91,-.39,-.1)).normalized(),Y,.024))

def load_patch(move):
    where=ear_basis()
    for i in (0,1):
        # Doubled back webbing stitched down around each tab.
        q=V(TAB_Q[i])
        u=X if i==0 else Y
        def point(t,w):
            return surface(q+u*((t-.5)*.36)+Z*((w-.5)*.39),True,.016)
        edge_colour(sheet("Reinforced_ear",move,point,9,11,'Binding',.009),'Linen',11,(0,10))
    for o in list(move.children):
        if o.type!='MESH':continue
        coords=[v.co.copy() for v in o.data.vertices]
        offsets=[give(p,where) for p in coords]
        if not any(d.length_squared>1.e-7 for d in offsets):continue
        o.shape_key_add(name='Rest',from_mix=False)
        o.data.shape_keys.name=o.name+'_load'
        key=o.shape_key_add(name='Tension',from_mix=False)
        key.data.foreach_set('co',[v for p,d in zip(coords,offsets) for v in p+d])
        for g,w in PULLS:
            key.value=w
            key.keyframe_insert('value',frame=g)
        linearize(o.data.shape_keys)

def endpoints(i,g):
    p,r=pose(g)
    pt=ear(i)
    tip=pt+give(pt,ear_basis())*load(g)
    return V(EYES[i])+.066*Z, p+r.to_matrix()@tip

def bend(i,g,reach):
    """Slightly twisted arc at fixed material length with a short elastic
    section. Solve for total angle, then station the clips by arc length."""
    a,b=endpoints(i,g)
    v=b-a
    raw=LOOPS[i]
    t=v.normalized()
    normal=(raw-t*t.dot(raw)).normalized()
    lateral=t.cross(normal)
    segments=BOW_STEPS
    # Finite extension rounds the transition to taut.
    span=v.length+.014*math.log1p(exp((reach-v.length)/.014))
    lo=.001
    hi=2.1
    for _ in range(15):
        h=.5*(lo+hi)
        radius=.5*v.length/sin(h)
        amp=radius*(1-cos(h))
        path=[]
        for j in range(segments+1):
            u=j/segments
            s=h*(2*u-1.)
            along=.5+sin(s)*.5/sin(h)
            # Guide the shorter return lead clear of the side gusset.
            if i: along=.40*along+.60*u-.25*sin(h*.82)*sin(pi*u)*u**3
            bow=radius*(cos(s)-cos(h))
            wave=sin(2*pi*u)
            path.append(a+v*along+normal*(bow*(1.+.068*wave))+lateral*(amp*.12*wave))
        if sum((p-q).length for p,q in zip(path,path[1:])) > span: hi=h
        else: lo=h
    lengths=[0]
    for a,b in zip(path,path[1:]): lengths.append(lengths[-1]+(b-a).length)
    L=lengths[-1]
    def at(x):
        x=max(0,min(L,x))
        for j,y in enumerate(lengths[1:]):
            if y>=x: return path[j].lerp(path[j+1],(x-lengths[j])/(y-lengths[j]))
        return path[-1]
    return at,L

def carabiner(root,i):
    o=obj('Snap_hook_%d'%i,None,root)
    p=Pieces(o,'Gate')
    path=[]
    for cx,ry,phase in ((.125,.043,-pi/2),(.022,.027,pi/2)):
        for j in range(11):
            a=phase+pi*j/10
            path.append((cx+.028*cos(a),ry*sin(a),0))
    p.hose(path,.0105,'alloy',8,True)
    a,b=V(path[0]),V(path[-1])
    p.pin(a.lerp(b,.12),a.lerp(b,.85),.015,'Load' if i==1 else 'Trim',10)
    p.pin(b-Z*.013,b+Z*.013,.012,'Wear',8)
    # Captive swage. One larger replacement sleeve on the primary.
    p.pin((.133,0,0),(.196,0,0),.028 if i<2 else .023,'Trim',12)
    for x in (.144,.177):
        p.pin((x,0,0),(x+.009,0,0),.031 if i<2 else .026,'alloy',12)
    if i%2==0:
        # A forked swivel at the rack end takes the smaller end of the hook.
        # Origin of the snap is 53 mm up the lead from its spherical seat.
        for side in (-1,1):
            p.box((-.008,0,.024*side),(.091,.037,.017),'Trim',.007)
            p.pin((.018,0,.015*side),(.018,0,.033*side),.021,'Trim',12)
        p.pin((.011,0,-.04),(.011,0,.04),.011,'Wear',10)
        p.pin((-.063,0,0),(-.032,0,0),.026,'Trim',12)
        # Ring sections of the captive spherical end.
        cap=[]
        for j in range(9):
            a=pi*(j+.1)/8.2
            cap.extend([(-.053+.034*cos(a),.034*sin(a)*cos(b*pi/8),.034*sin(a)*sin(b*pi/8))
                        for b in range(16)])
        fs=[(j*16+b,(j+1)*16+b,(j+1)*16+(b+1)%16,j*16+(b+1)%16) for b in range(16) for j in range(8)]
        p.add(cap,fs,'alloy',smooth=True)
    p.finish()
    o.rotation_mode='QUATERNION'
    return o

def follow(o,a,b,g,i,swivel=False):
    dx=(b-a).normalized()
    dy=(Z+.36*Y if i==1 else Z+.5*X).cross(dx).normalized()
    dz=dx.cross(dy)
    q=Matrix((dx,dy,dz)).transposed().to_quaternion()
    if g>1 and o.rotation_quaternion.dot(q)<0: q.negate()
    o.location=a+dx*(.053 if swivel else .0)
    o.rotation_quaternion=q
    for prop in ('location','rotation_quaternion'): o.keyframe_insert(prop,frame=g)
    return dx,dy,dz

def folding_tab(at,L,g,i,basis):
    # Broad at the bag, narrowing where it doubles back on the steel.
    dx,dy,dz=basis
    vs=[]
    tip=at(L-.118)-.005*dx
    rad=.014
    def run(t,side):
        u=(at(L-.119*t-.012)-at(L-.119*t+.012)).normalized()
        n=u.cross(Z+.36*Y if i==1 else Z+.5*X).normalized()
        w=n.lerp(dy,t).normalized()
        bend=(1.-load(g))*(.026 if not i else -.023)
        p=at(L).lerp(tip,t)+dz*(bend*sin(pi*t)+side*rad*t)
        width=.017+.038*(1.-t)**1.5
        vs.extend([p+w*(width*d) for d in (-1,1)])
    for j in range(11): run(j/10,1)
    for j in range(1,7):
        a=j*pi/6
        p=tip+rad*(dx*sin(a)+dz*cos(a))
        vs.extend([p+dy*(.017*d) for d in (-1,1)])
    for j in range(9,1,-1): run(j/10,-1)
    return vs

def tether(root,i):
    anchor,catch=[carabiner(root,2*i+k) for k in range(2)]
    start,end=endpoints(i,CHECK)
    reach=(end-start).length*(1.-STRETCH_AT_CHECK)
    steps=TETHER_STEPS
    cords,tabs,sleeves,borders=[],[],[],[]
    for g in SNAPS:
        at,L=bend(i,g,reach)
        follow(anchor,at(0),at(.206),g,i,swivel=True)
        basis=follow(catch,at(L-.118),at(L-.268),g,i)
        ts=[.201+(L-.201-.264)*j/steps for j in range(steps+1)]
        r=.025 if i==0 else .018
        # Elastic sleeve pleats diminish as the core takes the load.
        radii=[r*(1.+.09*(1.-load(g))*cos(pi*j)) for j,_ in enumerate(ts)]
        points=[at(t) for t in ts]
        verts,faces=tubedata(points,radii,10,ref=Z)
        cords.append(verts)
        # The sprung web is bound at one side with a folded single-thickness
        # tracer. Let the actual sun pass through the exposed ribbon of fibres.
        ribbon=[]
        for j,p in enumerate(points):
            direction=(points[min(j+1,steps)]-points[max(j-1,0)]).normalized()
            out=direction.cross(Z+.12*X).normalized()
            side=out.cross(direction).normalized()
            hem=(.014 if not i else .009)*min(1.,j/6.,(steps-j)/6.)
            k=sin(.23*j+.6*i)
            for w,h in ((-.005,0),(.0,.003),(hem,.004+.003*k),(hem-.001,.001+.003*k)):
                ribbon.append(p+out*(radii[j]+w)+side*h)
        borders.append(ribbon)
        verts,sfaces=tubedata([at(ts[0]+j*.02) for j in range(7)],r+.01,10,ref=Z)
        sleeves.append(verts)
        tabs.append(folding_tab(at,L,g,i,basis))
    for o in anchor,catch: linearize(o)
    line=mesh('Spring_%d'%i,root,cords[0],faces,'Plait' if not i else 'Binding',smooth=True)
    line.data.materials.append(M['Tracer' if not i else 'Linen'])
    for k,f in enumerate(line.data.polygons):
        if k%10 in (1,7) or k//10 in (7,9,steps-5,steps-4):
            f.material_index=1
    morph(line,cords)
    border=mesh('Flatlock_%d'%i,root,borders[0],[(k,k+4,k+5,k+1) for k in range(steps*4) if k%4!=3],'Tracer',smooth=True)
    morph(border,borders)
    ferrule=mesh('Strain_relief_%d'%i,root,sleeves[0],sfaces,'Linen' if i else 'Marking',smooth=True)
    morph(ferrule,sleeves)
    tf=[(j,j+1,j+3,j+2) for j in range(0,len(tabs[0])-2,2)]
    tab=mesh('Compliant_tab_%d'%i,root,tabs[0],tf,'Ear' if not i else 'Linen',smooth=True)
    morph(tab,tabs)
    mod=tab.modifiers.new('Back fold','SOLIDIFY')
    mod.thickness=.007
    mod.offset=0.

# Tags and fixed freight ------------------------------------------------------
def serial(p,c,top=False):
    u,v=(Y,-X) if top else (Y,-Z)
    w=u.cross(v)
    rot=Matrix((u,v,w)).transposed()
    p.box(c,(.241,.114,.007),'Linen',.003,rot)
    for k in range(11):
        p.box(V(c)+u*(.015*k-.08)+.005*w,((.009,.012,.006,.004,.005,.009,.004)[k%7],.057,.003),'Trim',0,rot)

def reel(root):
    p=Pieces(root,'Reel')
    c=V((-.584,.663,.415))
    p.box((-.379,.663,.474),(.29,.35,.18),'Trim',.014)
    p.pin(c-X*.06,c+X*.06,.165,'Web',24,.006)
    for s in (-1,1):
        p.pin(c+X*(.074*s),c+X*(.056*s),.19,'Trim',28,.005)
        p.pin(c+X*(.078*s),c+X*(.073*s),.154,'Shell',28)
    p.pin(c-X*.103,c-X*.068,.089,'graphite',16)
    p.pin(c-X*.12,c-X*.089,.058,'alloy',6)
    p.pin(c-X*.121,c-X*.125,.032,'Trim',8)
    p.bar(c-X*.122-Y*.04,c-X*.122+Y*.04,.013,'Wear',.002)
    for j in range(5):
        a=2*pi*j/5
        k=c+Y*(.119*cos(a))+Z*(.119*sin(a))
        p.pin(k-X*.076,k-X*.081,.025,'graphite',9)
    for j in range(5):
        p.hose([c+X*(.021*(j-2))+.164*(Y*sin(2*pi*i/32)+Z*cos(2*pi*i/32)) for i in range(32)],.010,'Linen',6,True)
    p.hose([c-X*.116,c-X*.15+Z*.025,c-X*.136+Z*.113,c-X*.124+Z*.156,c-X*.108+Z*.223,c-X*.036+Z*.244,c+X*.027+Z*.234,c+X*.06+Z*.175],.019,'Trim',8)
    p.box((-.67,.661,.646),(.109,.066,.044),'Binding',.008)
    p.finish()

def keeper(stow):
    # Knotted net laid on a distorted panel, wrapping the lower edge. Continue
    # all four selvedges to physical hard points in the pallet's coordinates.
    p=Pieces(stow,'Keeper')
    def cover(t,u,delta=0.):
        v=1.76*u
        x,z=(-1,-.29-v) if v<=.71 else (-1+v-.71,-1)
        y=-.876+1.763*t+.023*sin(pi*u+8*t)
        return surface((x,y,z),False,.021+delta)
    m,n=NET_COLS,NET_ROWS
    for k in range(-n,m+1):
        for s in (-1,1):
            path=[]
            for j in range(3*n+1):
                t=(k+j/3)/m
                if not 0<=t<=1: continue
                path.append(cover(t if s==1 else 1-t,j/(3*n),s*.003))
            if len(path)>1: p.hose(path,.0065,'Binding',5)
    for i in (0,1):
        p.hose([cover(j/30,i) for j in range(31)],.014,'Web',7)
        p.hose([cover(i,j/26) for j in range(27)],.014,'Linen',7)
        inv=stow.rotation_euler.to_matrix().transposed()
        end=inv@(V(NET_FEET[i])-stow.location)
        cleat=inv@(V(NET_CLEATS[i])-stow.location)
        p.hose([cover(i,1),end],.021,'Web')
        side=2*i-1
        # Take each side of the net round the compressed face to a pin.
        path=[cover(i,0),surface((-1.,.962*side,-.273),False,.024)]
        path += [surface((x/9.,side,-.185+.088*x/9.),False,.027) for x in range(-9,10)]
        p.hose(path+[cleat],.018,'Trim')
    p.finish()

# Assembly --------------------------------------------------------------------
def build():
    """Build one rack, its fixed stowage and the pack in free fall."""
    global C,M
    C=bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(C)
    M=matlib()
    root=obj('Freight_base',None,None,base.FREIGHT_BASE)
    rack(root)
    h=hardcase(root)
    stow=obj('Fixed_roll',None,root,POUCH)
    stow.rotation_euler=(.044,-.065,.02)
    bag(stow,False)
    reel(root)
    keeper(stow)
    p=Pieces(h,'Ident')
    serial(p,(-.45,.015,.19))
    serial(p,(.226,-.15,.671),True)
    p.finish()
    with base.timeline():
        move=obj('Drift',None,root)
        for g in range(0,HOLD+2):
            move.location,move.rotation_euler=pose(g)
            move.keyframe_insert('location',frame=g)
            move.keyframe_insert('rotation_euler',frame=g)
        linearize(move)
        bag(move,True)
        load_patch(move)
        for i in range(TETHERS): tether(root,i)
