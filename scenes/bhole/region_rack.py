"""TERN • inside the observation skirt. Metres. Looking OUT is +Y.
Rear recorder faces and the handwritten tape face +Y, grip feet mostly -Y.
Assembly meshes bake their rounds. No dependencies at render time.

The S5 tether end is keeper() in rail(-1). The warmer S4 bank is
recorders(-1). Lights live in lighting(). The transfer diodes and the
little spare elastic at the grip root use base.sync. Only the bight of
the elastic is in local coordinates. A points along +Y and U along +Z.
"""
from math import sin, cos, pi, sqrt, exp, atan2
import random
import bpy, bmesh
from mathutils import Vector as V, Matrix
import base, craft

SEED=81249
SIDES=(-1,1)
N_BRICKS=6
N_TIES=5            # per loom
N_CABLES=4          # per loom
N_CAPS=36
N_PATCHES=4         # per side
RUNS=('024','026','029','031','034','035')
W_CREW=2.
W_DESK=2.
Y_BACK=base.CAB_BASE+.04
Y_DRIVE=-1.268
RACK_X=.504
LOCK_X=.8
R=base.WALL_R
Y=base.RAIL_Y
Z=base.RAIL_Z
X0,X1=base.RAIL_SPAN
DY,DZ=base.GRIP
I=Matrix.Identity(3)
X=V((1,0,0)); A=V((0,1,0)); U=V((0,0,1))
def rot(a,axis='Y'):return Matrix.Rotation(a,3,axis)
def basis(u,v,w):return Matrix((u,v,w)).transposed()
def unit(a):return V(a).normalized()
def create(name,data,pos=(0,0,0)):
    ob=bpy.data.objects.new('RACK_'+name,data)
    C.objects.link(ob);ob.location=pos
    return ob

# Primitive kit. Combine small items into local, independently editable assemblies.
def assembly(name):
    global vert,face,smooth,index,slots,ID
    if name is not None:
        vert=[];face=[];smooth=[];index=[];slots={};ID=name
        return
    me=bpy.data.meshes.new('RACK_'+ID)
    me.from_pydata(vert,[],face)
    for key in slots:me.materials.append(M[key])
    me.polygons.foreach_set('material_index',index)
    me.polygons.foreach_set('use_smooth',smooth)
    me.update()
    return create(ID,me)
def flush():return assembly(None)
def put(v,f,m,sm=False):
    n=len(vert)
    vert.extend(v)
    face.extend(tuple(n+k for k in q) for q in f)
    smooth.extend(sm if type(sm)==list else [sm]*len(f))
    index.extend([slots.setdefault(m,len(slots))]*len(f))
def box(p,d,m,b=.0,Q=I,seg=2):
    p=V(p); b=min(b,min(d)*.47)
    key=(tuple(d),b,seg)
    if key not in BOXES:
        bm=bmesh.new()
        bmesh.ops.create_cube(bm,size=1)
        bmesh.ops.scale(bm,vec=d,verts=list(bm.verts))
        if b>0:bmesh.ops.bevel(bm,geom=list(bm.edges),offset=b,segments=seg,affect='EDGES',profile=.5)
        bm.verts.index_update()
        BOXES[key]=([a.co.copy() for a in bm.verts],[tuple(a.index for a in f.verts) for f in bm.faces])
        bm.free()
    v,f=BOXES[key]
    put([p+Q@q for q in v],f,m)
def ringmesh(rows,m,ends=True,closed=False,sm=True):
    n=len(rows[0]); l=len(rows)
    f=[]
    for i in range(l if closed else l-1):
        a=i*n;b=(i+1)%l*n
        f.extend((a+j,a+(j+1)%n,b+(j+1)%n,b+j) for j in range(n))
    sf=[sm]*len(f)
    if ends and not closed:
        f.extend([tuple(range(n-1,-1,-1)),tuple(range(n*(l-1),n*l))])
        sf.extend([False]*2)
    put([p for row in rows for p in row],f,m,sf)
def circle(n):return [(cos(i*2*pi/n),sin(i*2*pi/n)) for i in range(n)]
def rod(p,q,r,m,n=16,r2=None):
    p=V(p);q=V(q); w=unit(q-p);u=unit(w.orthogonal());v=w.cross(u)
    xy=[x*u+y*v for x,y in circle(n)]
    ringmesh([[p+r*t for t in xy],[q+(r2 or r)*t for t in xy]],m,sm=n>8)
def tor(p,axis,r,t,m,n=28,k=8):
    p=V(p);w=unit(axis);u=unit(w.orthogonal());v=w.cross(u)
    ringmesh([[p+(r+t*a)*(x*u+y*v)-w*(t*b) for a,b in circle(k)] for x,y in circle(n)],m,closed=True)
def spline(points,res=6):
    pts=[V(a) for a in points];v=[pts[0]]+pts+[pts[-1]]
    out=[]
    for a,b,c,d in zip(v,v[1:],v[2:],v[3:]):
        for j in range(res):
            t=j/res
            out.append(b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(3*(b-c)+d-a))))
    return out+pts[-1:]
def tube(seq,r,m,n=10,res=6):
    path=spline(seq,res); axes=circle(n); rows=[];u=None
    for i,p in enumerate(path):
        w=unit(path[min(i+1,len(path)-1)]-path[max(i-1,0)])
        u=unit(w.orthogonal()) if u is None else unit(u-w*u.dot(w))
        v=w.cross(u)
        rows.append([p+r*(x*u+y*v) for x,y in axes])
    ringmesh(rows,m)
def cap(p,n,r=.006):
    p=V(p);n=V(n)
    rod(p-n*.001,p+n*r*.17,r*1.19,'seat',14)
    rod(p+n*r*.12,p+n*r*.39,r,'nickel',16,r*.88)
    rod(p+n*r*.38,p+n*r*.4,r*.44,'seal',6)

def materials():
    def stain(k,c,metal=.0,rough=.46,e=0,vary=True):
        m=bpy.data.materials.new('RACK_'+('EMIT_' if e else '')+k)
        M[k]=m;m.use_nodes=True;m.diffuse_color=(*c,1)
        a=m.node_tree.nodes.get('Principled BSDF').inputs
        a['Base Color'].default_value=(*c,1)
        a['Metallic'].default_value=metal
        a['Roughness'].default_value=rough
        if e:
            a['Emission Color'].default_value=(*c,1)
            a['Emission Strength'].default_value=e
            m.cycles.emission_sampling='NONE'
        elif vary:craft.vary(m,.008,.135,.16,scale=21,seed=len(M))
        return m
    stain('seal',(.012,.015,.018),.08,.59)
    stain('seat',(.043,.048,.059),.37,.37)
    stain('smoke',(.072,.079,.09),.57,.42)
    stain('deck',(.095,.106,.119),.29,.51)
    stain('case',(.205,.219,.209),.45,.42)
    stain('pearl',(.46,.445,.39),.24,.37)
    stain('nickel',(.54,.507,.443),.825,.288)
    stain('chromium',(.63,.65,.67),.93,.18)
    stain('bronze',(.52,.289,.099),.65,.31)
    stain('blue',(.039,.135,.236),.42,.34)
    stain('rub',(.06,.184,.303),.62,.227)
    stain('trunk',(.045,.084,.151),0,.68)
    stain('piping',(.122,.17,.251),0,.56)
    stain('binding',(.163,.089,.046),0,.48)
    stain('adhesive',(.152,.139,.112),.15,.61)
    stain('hook',(.046,.044,.047),0,.79)
    stain('shroud',(.024,.029,.033),0,.74)
    stain('reed',(.335,.286,.203),.06,.64)
    stain('tag',(.59,.535,.404),0,.72)
    stain('tape',(.538,.248,.052),.11,.405)
    stain('ink',(.015,.021,.031),.04,.54,vary=False)
    stain('blueInk',(.009,.033,.076),.05,.43,vary=False)
    stain('lens',(.012,.04,.054),.73,.078)
    stain('crew',(1,.48,.21),.0,.36,3.)
    stain('paper',(.94,.879,.724),.0,.36,3.)
    stain('commit',(.8,.47,.18),0,.35,.77)
    stain('ready',(.29,.58,.46),0,.38,.25)
    stain('busy',(.24,.77,.39),0,.35,.83)

    stain('gripCoat',(.038,.112,.209),.38,.393)
    stain('lacquer',(.596,.153,.042),.04,.42)
    stain('oxide',(.039,.030,.023),.28,.67)
    stain('peened',(.403,.407,.382),.72,.345)
    stain('ground',(.315,.346,.358),.48,.288)
    stain('lathe',(.446,.433,.39),.83,.236)
    stain('wipe',(.464,.485,.463),.78,.179)
    stain('scrim',(.46,.246,.073),0,.54)
    stain('selvedge',(.626,.504,.30),0,.64)
    stain('gum',(.174,.108,.061),0,.49)
    stain('elastic',(.218,.078,.040),.0,.60)
    stain('fleck',(.403,.311,.184),.0,.67)
    stain('web',(.061,.070,.074),.0,.655)
    stain('hem',(.125,.134,.143),.0,.528)
    stain('bone',(.404,.359,.271),.0,.64)
    stain('linen',(.48,.478,.426),.0,.72)
    stain('slate',(.137,.178,.191),.12,.55)
    stain('transfer',(.226,.191,.128),0,.68)
    stain('clay',(.295,.114,.053),.11,.61)
    stain('leash',(.088,.188,.301),.12,.441)
    stain('ivory',(.513,.515,.49),.17,.359)
    polish()
    textile('elastic',.00048,1210,.59,.13)
    textile('web',.00042,1120,.55,.15)
    textile('leash',.00019,536,.31)

def textile(key,distance,scale,weight,satin=.0):
    m=M[key]
    nt=m.node_tree
    n=nt.nodes.new('ShaderNodeTexNoise')
    nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],n.inputs['Vector'])
    n.inputs['Scale'].default_value=scale
    n.inputs['Detail'].default_value=2
    b=nt.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value=weight
    b.inputs['Distance'].default_value=distance
    nt.links.new(n.outputs['Fac'],b.inputs['Height'])
    p=craft.principled(m)
    nt.links.new(b.outputs['Normal'],p.inputs['Normal'])
    p.inputs['Sheen Weight'].default_value=satin

def polish():
    """A broken, rubbed patch either side of the desk. Coordinates in metres."""
    m=M['gripCoat'];p=craft.principled(m);nt=m.node_tree
    new=nt.nodes.new;link=nt.links.new
    pos=new('ShaderNodeNewGeometry').outputs['Position']
    split=new('ShaderNodeSeparateXYZ');link(pos,split.inputs[0])
    def op(code,x,y=None):
        n=new('ShaderNodeMath');n.operation=code;link(x,n.inputs[0])
        if isinstance(y,float):n.inputs[1].default_value=y
        elif y is not None:link(y,n.inputs[1])
        return n.outputs[0]
    # The high outside shoulder takes the wear. A thin halo of dull
    # abraded colour surrounds an irregular polished land under the palm.
    def ramp(value,low,high):
        n=new('ShaderNodeMapRange')
        n.clamp=True;n.interpolation_type='SMOOTHSTEP'
        link(value,n.inputs[0]);n.inputs[1].default_value=low;n.inputs[2].default_value=high
        return n.outputs[0]
    def mix(f,a,b):
        n=new('ShaderNodeMixRGB')
        link(f,n.inputs[0]);link(a,n.inputs[1]);n.inputs[2].default_value=(*b,1.)
        return n.outputs[0]
    def noise(scale):
        n=new('ShaderNodeTexNoise')
        link(pos,n.inputs['Vector']);n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=4.
        return n.outputs[0]
    fine=noise(248);wide=noise(65)
    def add(a,b):return op('ADD',a,b)
    def mul(a,b):return op('MULTIPLY',a,b)
    x=op('ABSOLUTE',split.outputs['X'])
    d=op('ABSOLUTE',add(x,-.569))
    dy=op('ABSOLUTE',add(split.outputs['Y'],-Y+.014))
    dz=op('ABSOLUTE',add(split.outputs['Z'],-Z-.005))
    dist=add(d,add(mul(dy,1.65),mul(dz,1.48)))
    worn=add(dist,add(mul(add(fine,-.5),.073),mul(add(wide,-.5),.084)))
    fade=ramp(worn,.065,.012)
    shine=ramp(worn,.043,-.009)
    frost=ramp(worn,.0095,-.004)
    col=p.inputs['Base Color']
    chalk=mix(fade,col.links[0].from_socket,(.078,.178,.257))
    bare=mix(shine,chalk,(.192,.278,.316))
    link(mix(frost,bare,(.33,.383,.408)),col)
    rough=p.inputs['Roughness']
    link(op('MAXIMUM',op('SUBTRACT',rough.links[0].from_socket,mul(shine,.23)),.143),rough)
    link(add(mul(shine,.34),.365),p.inputs['Metallic'])
    textile('gripCoat',.00018,850,.29)
    textile('blue',.00015,580,.24)
    textile('peened',.00008,785,.26)
    textile('scrim',.00049,810,.52,.08)
    for k in ('hook','trunk','piping','shroud'):textile(k,.00071,740,.52,.18)
    for k in ('tag','reed','tape','bone','linen','transfer'):textile(k,.00042,625,.38,.06)
    for k in ('nickel','case','deck'):textile(k,.00015,327,.13)

def hatch_outline(width,height,rad,y):
    pts=[]
    for sx,sz,i in [(1,1,0),(-1,1,1),(-1,-1,2),(1,-1,3)]:
        for j in range(13):
            a=(i+j/12)*pi/2
            pts.append(V((sx*(width/2-rad)+rad*cos(a),y,sz*(height/2-rad)+rad*sin(a))))
    return pts[::-1]

def hatch():
    assembly('Access_hatch')
    y=Y_BACK
    for w,h,r,b,f,m in [(.65,1.067,.153,.000,.024,'seat'),(.625,1.033,.149,.017,.045,'case'),
                         (.588,.986,.132,.023,.05,'seal'),(.562,.964,.123,.038,.052,'seat')]:
        ringmesh([hatch_outline(w-t,h-t,r-t*.5,y+dy) for t,dy in [(.003,b),(0,b+.002),(0,f-.003),(.002,f-.001),(.007,f),(.017,f)]],m)
    # Recessed display plinth has its bearing surface precisely at -1.405.
    box((0,-1.409,base.BACK_LCD[2]),(.496,.008,.312),'smoke',.003)
    for s in SIDES:
        for z in (-.28,.359):
            p=V((s*.284,-1.403,z))
            box(p,(.058,.048,.126),'smoke',.006)
            box(p-s*X*.022,(.044,.025,.088),'case',.004)
            rod(p+A*.024-U*.058,p+A*.024+U*.058,.014,'nickel',18)
            for k in SIDES:
                c=p+U*(k*.038)+A*.024
                rod(c-U*.015,c+U*.015,.016,'deck')
                cap(c+A*.017,A,.0053)
        for i in range(6):cap((s*.302,y+.045,-.186+.081*i),A,.0045)
        for z in (-.501,.501):
            for i in range(4):
                cap((s*(.054*i+.022),y+.045,z),A,.0051)
    # Pressure interlock lug and a recessed, locked dog.
    p=V((.071,-1.407,-.408))
    box(p,(.276,.011,.084),'smoke',.004)
    box(p+A*.006,(.255,.005,.067),'seal',.002)
    lathe(p+A*.01+X*.077,A,[(.032,0),(.032,.016),(.029,.019),(.025,.02)],'deck',32)
    cap(p+A*.03+X*.077,A,.012)
    box(p+V((-.023,.019,0)),(.171,.016,.034),'case',.006)
    box(p+V((-.052,.026,0)),(.097,.01,.035),'seat',.004)
    for i in range(12):box(p+V((-.09+.007*i,.031,0)),(.002,.002,.026),'smoke',.0007,seg=1)
    box(p+V((.019,.028,0)),(.012,.002,.029),'binding',.00055)
    flush()
def return_duct():
    """Below the sill, a seated air return and a shielded double line."""
    assembly('Duct')
    y=Y_BACK
    c=V((.007,y,-.652))
    box(c+A*.028,(.642,.065,.164),'smoke',.014,seg=3)
    box(c+A*.06,(.612,.015,.146),'case',.006)
    box(c+A*.067,(.558,.008,.112),'seat',.003)
    for s in SIDES:
        q=c+.071*A+X*.138*s
        box(q,(.251,.01,.092),'seal',.002)
        for j in range(19):
            box(q+V((.012*(j-9),.006,0)),(.004,.015,.081),'deck',.0016,rot(.34*s,'Z'),1)
        for b in SIDES:
            cap(c+V((.290*s,.067,b*.055)),A,.0061)
        # End blocks tie into the back plate at the recorder frame feet.
        box((s*.514,y+.046,-.535),(.336,.104,.103),'seat',.011)
        box((s*.513,y+.093,-.535),(.294,.029,.077),'deck',.005)
        for j in (-1,1):
            p=V((s*.514+j*.105,y+.109,-.535))
            cap(p,A,.009)
    # The line comes through a boot at right and returns behind the port side lock.
    pts=[(-.622,y+.034,-.573),(-.615,y+.073,-.632),(-.507,y+.084,-.738),
         (-.289,y+.082,-.819),(-.024,y+.077,-.866),(.177,y+.078,-.855),
         (.394,y+.081,-.803),(.616,y+.077,-.685),(.641,y+.025,-.578)]
    for t in SIDES:
        path=[V(p)+U*.018*t for p in pts]
        tube(path,.016,'smoke' if t>0 else 'case',14,8)
    for i in [1,3,5,7]:
        p=V(pts[i]);Q=rot(-atan2(pts[i+1][2]-pts[i-1][2],pts[i+1][0]-pts[i-1][0]))
        box(p-.051*A,(.036,.078,.119),'deck',.006,Q)
        box(p+.016*A,(.029,.008,.096),'smoke',.003,Q)
        for j in SIDES:
            q=p+Q@(U*.047*j)
            box(q,(.029,.039,.017),'case',.004,Q)
            cap(q+.02*A,A,.0048)
    flush()

def bulkhead():
    assembly('Pressure_bulkhead')
    rod((0,base.CAB_BASE,0),(0,Y_BACK,0),R,'deck',144)
    for r,t,m in [(1.225,.024,'seat'),(1.197,.008,'nickel'),(1.043,.02,'smoke')]:
        tor((0,Y_BACK,0),A,r,t,m,120)
    for i in range(N_CAPS):
        a=(i+.5)*2*pi/N_CAPS
        cap((1.15*cos(a),Y_BACK,1.15*sin(a)),A,.0105)
    flush()
    hatch()
    return_duct()

# Felt-tip paths. Read from outside, i.e. the pitch of each line runs toward -X.
GLYPHS={
 '0': ['2807040210306067583828'],
 '1': ['154830','1060'],
 '2': ['0618586765450060'],
 '3': ['08586755346361401000'],
 '4': ['580363','4840'],
 '5': ['680805255463513000'],
 '6': ['586927050210406254341403'],
 '7': ['086820','1454'],
 '8': ['241506285866452412003061634524'],
 '9': ['655314052858676310'],
 'A': ['003860','1454'],
 'B': ['0018','1848586756355463523000'],
 'P': ['0018586756351404'],
 'R': ['00185867563514','2460'],
 'L': ['080060'],
 'T': ['0868','4830'],
 'V': ['08103868'],
 'M': ['0018336870'],
 'S': ['68180705245362421000'],
 'D': ['00184867533100'],
 'H': ['0800','0454','6870'],
 'X': ['0860','0068'],
 'F': ['001868','1454'],
 'C': ['68481807022160'],
 'G': ['684818070221606334'],
 '/': ['0058'],
 '-': ['0464'],
 '.': ['0010'],
}
def dashline(pts,w,n,m):
    """Variable width marker line laid on a plane."""
    right=[]
    for i,p in enumerate(pts):
        tangent=unit(pts[min(len(pts)-1,i+1)]-pts[max(i-1,0)])
        right.append(unit(n.cross(tangent))*w*rng.uniform(.84,1.14)*.5)
    vv=[a+v*s for a,v in zip(pts,right) for s in (-1,1)]
    put(vv,[(i,i+2,i+3,i+1) for i in range(0,len(vv)-2,2)],m)
def lettering(string,p,u,v,h,m='ink',pitch=1.12,jitter=.035,slant=.11,weight=.132):
    p=V(p); n=u.cross(v)
    for j,k in enumerate(string):
        origin=p+u*j*h*pitch+v*h*rng.uniform(-jitter,jitter)
        scale=h/8*rng.uniform(1-jitter,1+jitter)
        skew=slant+rng.uniform(-jitter,jitter)
        for code in GLYPHS.get(k,()):
            pts=[]
            for a,b in zip(code[::2],code[1::2]):
                x=int(a)+rng.uniform(-jitter*3,jitter*3)
                y=int(b)+rng.uniform(-jitter*3,jitter*3)
                pts.append(origin+scale*((x+skew*y)*u+y*v))
            # Round a handwritten stroke, keep pad-printed hardware labels precise.
            if jitter>.01:
                if k in '0235689BDPG':
                    for step in range(2):
                        sub=[pts[0]]
                        for a,b in zip(pts,pts[1:]):
                            sub.extend([a.lerp(b,.26),a.lerp(b,.74)])
                        pts=sub+[pts[-1]]
                for a in (pts[0],pts[-1]):
                    put([a+(.47*h*weight)*(u*cs+v*sn) for cs,sn in circle(8)],[tuple(range(8))],m)
            dashline(pts,h*weight,n,m)
def label_edge(p,u,v,t,w,h,m,lift):
    # One margin is still straight off the roll, the opposite has snagged on removal.
    rows=[]
    for i in range(20):
        q=i/19
        point=p+u*t*(w/2-.001)+v*(q-.5)*h
        a=rng.uniform(.0018,.0049)+.0018*sin(q*8)
        edge=[]
        for j in range(5):
            f=j/4
            dist=.00042+.0001*sin(q*17)+lift*(max(.0,q-.42)/.58)**3*f**2
            edge.append(point+u*t*f*a+A*dist)
        edge.append(edge[-1]-A*.00052)
        rows.append(edge)
    put(sum(rows,[]),[(i,i+1,i+7,i+6) for i in range(19*6) if i%6!=5],m,True)
    for i in [3,11,14,15,17]:
        q=rows[i][-2]
        dashline([q,q+u*t*.001+v*rng.uniform(-.0005,.0005)],.00033,A,m)
def runlabel(id,x,y,z):
    # AB is the interferometer baseline. Run and day are noted by different watches.
    w=(.181,.183,.171,.117,.141,.187)[id]
    h=(.037,.039,.034,.031,.041,.035)[id]
    Q=rot((-.041,.027,.048,-.066,.043,-.061)[id]);u=-Q.col[0];v=Q.col[2]
    p=V((x+rng.uniform(-.005,.005)+(0,.002,-.006,.022,.021,-.003)[id],y+.01292,
          z+(.023,.021,.018,.020,.022,.023)[id]))
    repeat=id in (1,5)
    if repeat or id==3:
        # The rectangular stain extends beyond the new tape. Old fragments
        # cling to the short ends and to the exposed bottom edge.
        c=V((x,y+.01253,z+.021))
        box(c,(.194,.00024,.045),'adhesive',.00008,rot(-.009),1)
        rstate=rng.getstate()
        for j in range(24):
            a=c+V((rng.uniform(-.092,.092),.00016,rng.choice(SIDES)*rng.uniform(.018,.022)))
            dashline([a,a+V((rng.uniform(.003,.018),.00003,rng.uniform(-.002,.002)))],
                     rng.uniform(.0007,.0032),A,rng.choice(('transfer','reed','deck')))
        rng.setstate(rstate)
    mat=('bone','reed','linen','slate','linen','transfer')[id]
    box(p,(w,.00082,h),mat,.00015,Q,1)
    for t in SIDES:
        label_edge(p,u,v,t,w,h,mat,.0046 if (id,t) in [(0,1),(4,-1),(5,1)] else .00023)
    # After a snag one margin has been pinned with short strips of
    # amber cloth. The narrow ID sleeve is a different stock.
    if id in (0,1,3,5):
        state=rng.getstate()
        a=p+u*(w/2*(1 if id in (1,3) else -1))+v*(.009 if id in (0,5) else -.006)
        if id==0:a-=u*.004
        W=rot((.46,-.18,0,.23,0,-.46)[id])
        box(a+.00056*A,(.012,.00043,.032),('reed','clay','bone','scrim','bone','slate')[id],.00016,W,1)
        for k in range(13):
            q=a+W@V((rng.uniform(-.0055,.0055),.00081,.014))
            dashline([q,q+W@U*rng.uniform(.001,.005)],.00063,A,'reed' if id!=5 else 'slate')
        rng.setstate(state)
    nib=('ink','ink','smoke','tag','blueInk','ink')[id]
    pen=(.111,.154,.143,.128,.137,.112)[id]
    lean=(.14,.18,.16,-.031,.12,.23)[id]
    p+=A*.00047-v*(.01 if id!=3 else .009)-u*(w/2-.008)
    lettering('AB',p,u,v,.0166 if id!=4 else .0141,nib,jitter=.066,slant=lean,weight=pen)
    ht=(.0187,.0178,.0151,.0144,.020,.018)[id]
    lettering('/'+RUNS[id],p+u*(.092 if repeat else .039),u,v,ht,nib,pitch=1.04,jitter=.055,slant=lean,weight=pen)
    if repeat:
        q=p+u*.043
        lettering(str(19+id),q,u,v,.0172,m='smoke')
        for i in range(3):
            a=q+u*rng.uniform(-.004,.006)
            dashline([a+v*rng.uniform(-.006,.022)+u*j*.012+A*.00005 for j in range(4)],.002,A,'ink')
    else:
        if id in (3,4):
            # A separately dated scrap has been stuck on later.
            T=rot(.109 if id==3 else -.042)
            a=V((x-.066 if id==3 else x-.078,y+.01351,z+.018 if id==3 else z+.026))
            box(a,(.052 if id==3 else .045,.00063,.024),'transfer' if id==3 else 'reed',.0002,T,1)
            u2=-T.col[0];v2=T.col[2]
            lettering('D'+str(162+id//2),a+A*.00039-u2*.019-v2*.005,u2,v2,.0095,'ink',pitch=1.,jitter=.043,slant=lean)
        else:
            lettering('D'+str(162+id//2),p+u*(.125 if id==0 else .113)+v*.002,u,v,.0097,nib,pitch=.997,jitter=.043,slant=lean)
        if id in [0,4]:
            q=p+u*.065-v*.0031
            dashline([q,q+.02*u+.00061*v,q+u*.048-v*.00024],.001,A,nib)
    for i in range(12): # printed batch code on the chassis
        x0=x+.035+.0043*i
        box((x0,y+.01266,z-.006),(.0014 if i%3 else .0034,.00055,.007),'ink')

def write_lights():
    # The two heads finish blocks of different lengths. Low idle bias means
    # the record lights never actually go dark, even in between transfers.
    for key,times in [('busy',(5,16,42,52,83,125,143,168,209,235)),('commit',(20,34,71,79,122,174,211))]:
        nt=M[key].node_tree
        e=craft.principled(M[key]).inputs['Emission Strength']
        for i,t in enumerate(times):
            for dt,val in [(-2,.065),(0,.87 if i%3 else 1.29),(2,.75),(5,.065)]:
                e.default_value=val
                e.keyframe_insert('default_value',frame=t+dt)
        nt.animation_data.action.name='RACK_transfer_'+key
        base.sync(nt,'S4')

def extraction(x,y,z,id):
    # Fold-flat extraction handle in two sockets, finger land behind it.
    u=V((x,y,z-.038))
    angle=[.19,-.43,-.22,.27,-.11,.22][id]
    J=rot(angle,'X')
    box(u+V((0,.012,0)),(.157,.003,.043),'seat',.0013)
    box(u+V((0,.0136,0)),(.149,.002,.038),'deck',.0009)
    for i in range(9):
        p=u+V((-.060+i*.015,.0145,0))
        box(p,(.008,.0015,.025),'seat',.0006,seg=1)
    for a in SIDES:
        p=u+V((a*.091,.02,0))
        box(p,(.023,.021,.038),'smoke',.003)
        box(p+V((0,.008,0)),(.014,.01,.026),'case',.003)
        rod(p+.0085*A-.013*X,p+.0085*A+.013*X,.007,'nickel')
        cap(p+.011*A+U*.012,A,.0035)
    paths=[(-.091,.027,0),(-.091,.041,0),(-.088,.051,0),(-.079,.056,0),(-.058,.056,0),
           (.061,.056,0),(.08,.056,0),(.088,.051,0),(.091,.042,0),(.091,.027,0)]
    tube([u+.027*A+J@(V(a)-.027*A) for a in paths],.0067,'nickel',18,5)
    c=u+.027*A+J@(.029*A)
    rod(c-X*.040,c+X*.040,.0071,'deck' if id not in (0,4) else 'case',18)
    if id in (0,3,5):
        # Two fabric sleeves, one polished release with a dark keeper.
        xx=(-.015 if id==0 else .003 if id==3 else .013)
        ll=(.020 if id==0 else .033 if id==3 else .018)
        cc=c+X*xx
        m=('web' if id==0 else 'case' if id==3 else 'binding')
        rod(cc-X*ll,cc+X*ll,.00832,m,20)
        for i in range(7):
            q=cc+X*ll*(i/3.6-.82)
            rod(q-X*.0008,q+X*.0008,.00867,'smoke' if id!=3 else 'deck',14)
        rod(cc-X*(ll-.002),cc-X*(ll+.001),.00875,'clay' if id==3 else 'reed',16)
    if id==1:
        rod(c+X*.013,c+X*.035,.00755,'reed',20)
        rod(c+X*.018,c+X*.023,.0077,'binding',20)
    for t in SIDES:
        for j in range(3):
            p=c+t*X*(.039+j*.0035)
            rod(p-X*.00065,p+X*.00065,.00731,'seal' if j!=1 else 'nickel',16)
def release(x,y,z,id):
    # Left hand eject lever. A pale raised line checks the lock at a glance.
    p=V((x+.126,y+.013,z))
    box(p,(.041,.019,.123),'seat',.004)
    box(p+.01*A,(.032,.015,.112),'smoke',.004)
    p+=.018*A
    cap(p+U*.042,A,.0084)
    box(p-U*.009,(.024,.005,.061),'case' if id in (0,3) else 'deck',.0018)
    for i in range(4):
        box(p+A*.0027+U*(-.033+.005*i),(.022,.002,.002),'smoke',.00063,seg=1)
    box(p+U*.014+A*.003,(.015,.00063,.0045),'tape' if id in [0,3,4] else 'reed')
    if id in [0,1,4]:
        for i in range(14):
            v=p+V((rng.uniform(-.011,.008),.00266,rng.uniform(-.014,.001)))
            dashline([v,v+V((.001,0,.004)),v+V((rng.uniform(-.001,.004),0,.009))],rng.uniform(.0004,.0012),A,'nickel')
    # The two pilot lenses share a guard.
    p=V((x-.126,y+.019,z))
    box(p,(.037,.022,.115),'smoke',.004)
    cap(p+A*.011+U*.039,A,.008)
    box(p+A*.010-U*.014,(.025,.011,.064),'seat',.003)
    for i in range(2):
        c=p+A*.017+U*(.002-i*.028)
        mat=('busy' if id==1 else 'commit' if id==4 else 'lens') if i else ('ready' if id in (0,1,4) else 'seal')
        box(c,(.011,.005,.014),'nickel',.002)
        box(c+A*.0024,(.0084,.005,.0119),mat,.002)
def cartridge(side,z,id):
    x=side*RACK_X;y=Y_DRIVE+rng.uniform(-.002,.003)+(.008 if id==1 else .0)
    assembly('Run_'+RUNS[id])
    box((x,y-.061,z),(.308,.138,.154),'seat',.006)
    mat=['case','pearl','deck','deck','case','smoke'][id]
    box((x,y,z),(.30,.025,.149),mat,.006,seg=3)
    box((x,y+.013,z+.059),(.207,.005,.01),'deck',.002)
    for j in range(2):
        a=(j*2-1)
        p=V((x+a*.085,y+.016,z+.059))
        cap(p,A,.0038)
        for l in range(8):
            box((x+a*(.013+.008*l),y+.0154,z+.059),(.004,.0013,.005),'seat',.0005,seg=1)
    release(x,y,z,id)
    extraction(x,y,z,id)
    runlabel(id,x,y,z)
    # Short abrasion at the rails of the cassette. Slightly different on each tape.
    for i in range(15):
        p=V((x+rng.uniform(-.096,.093),y+.01261,z+rng.choice((-.062,.065))))
        dashline([p,p+V((rng.uniform(.002,.009),.00001,rng.uniform(-.002,.001)))],rng.uniform(.0003,.00093),A,'nickel')
    flush()

def vacant(x,z):
    # Staggered contacts and alignment dowels visible in the open slot.
    for a in SIDES:
        box((x+a*.148,-1.318,z),(.019,.176,.027),'case',.002)
        for t in SIDES:
            box((x+a*.141,-1.313,z+t*.010),(.011,.166,.006),'nickel',.001)
            bed=.3915 if t==1 else .2255
            box((x+a*.09,-1.339,bed-t*.002),(.030,.150,.008),'smoke',.002)
            box((x+a*.09,-1.344,bed-t*.006),(.017,.134,.008),'case',.0015)
            box((x+a*.09,-1.346,bed-t*.010),(.006,.129,.003),'nickel',.0009)
            for j in range(3):
                p=V((x+a*.078,-1.283-j*.051,bed-t*.006))
                cap(p,-t*U,.0028)
        for j in range(3):
            cap((x+a*.138,-1.252-j*.047,z),-a*X,.0036)
        rod((x+a*.10,-1.405,z),(x+a*.10,-1.37,z),.008,'case')
        rod((x+a*.10,-1.372,z),(x+a*.10,-1.356,z),.0057,'chromium',16,.0027)
    c=V((x,-1.387,z))
    box(c-A*.016,(.183,.012,.057),'seal',.005)
    for j in SIDES:
        # Keys at different offsets disallow a reversed cassette.
        key=c+X*.092*j+U*(.009 if j==1 else -.016)
        box(key,(.011,.042,.017),'deck',.003)
        box(key+A*.022,(.009,.006,.016),'peened',.001)
        for n in range(5):
            q=c+X*j*(.094+n*.008)+U*.045
            box(q-A*.010,(.004,.005,.018),'seat',.001,seg=1)
    box(c,(.159,.032,.045),'smoke',.005)
    box(c+A*.014,(.132,.015,.029),'case',.003)
    for a in SIDES:
        cap(c+V((a*.071,.017,0)),A,.0055)
        box(c+V((a*.032,.022,0)),(.060,.006,.023),'seal',.002)
        for j in range(12):
            p=c+V((a*(.007+j*.0046),.025,0))
            box(p,(.0019,.0017,.014),'lathe' if j%4==2 else 'bronze',.0006,seg=1)
        for j in range(12):
            p=V((x+a*(.012+j*.008),-1.398,z-.045))
            box(p,(.0028,.004,.015),'smoke',.001,seg=1)
    # Unpainted grounding springs under the card and the bent back ends
    # of two retainers sit proud of the black gap.
    for a in SIDES:
        q=V((x+a*.102,-1.255,z-.07))
        tube([q-.047*A,q-.024*A+U*.007,q+A*.009+U*.011,q+A*.011],.00185,'case',8,4)
        box(q+A*.005+U*.005,(.027,.006,.009),'smoke',.001)
    # Wear from the runners
    for a in SIDES:
        for i in range(17):
            p=V((x+a*.092+rng.uniform(-.011,.011),-1.277+rng.uniform(-.045,.00),.22463))
            dashline([p,p+A*rng.uniform(.006,.017)+X*rng.uniform(-.001,.001)],rng.uniform(.00033,.0016),U,rng.choice(('case','seat','smoke')))
def controller(x,z):
    p=V((x,-1.247,z))
    box(p-A*.095,(.301,.193,.151),'deck',.005)
    box(p+V((-.033,.002,0)),(.204,.008,.101),'seal',.003)
    for i in range(13):
        box((x-.118+.014*i,-1.24,z),(.008,.007,.093),'smoke',.002,seg=1)
    for i in SIDES:
        cap((x+.108,-1.245,z+i*.044),A,.009)
        box(p+V((.106,.002,i*.014)),(.032,.006,.014),'seat',.002)
    for j in range(2):
        rod(p+X*(.085+j*.04),p+X*(.085+j*.04)+A*.011,.009,'case',12)
def recorders(s):
    x=s*RACK_X
    assembly('Recorder_frame_'+str(s))
    box((x,-1.429,-.015),(.356,.061,.936),'seal',.008)
    slot_z=(-.461,-.291,-.121,.049,.219,.398)
    for t in SIDES:
        p=V((x+t*.17,-1.224,-.015))
        box(p-A*.109,(.028,.216,.94),'smoke',.005)
        box(p,(.022,.01,.904),'case',.002)
        box(p+A*.005+X*t*.006,(.002,.002,.893),'smoke',.00075)
        for z in slot_z:
            for sign in SIDES:
                q=V((x+t*.17,-1.218,z+.022*sign))
                if abs(q.z+.015)<.442:
                    if sign==t:cap(q,A,.0049)
                    else:rod(q-A*.002,q+A*.00026,.0037,'seal',10)
            if z!=slot_z[0]:
                box((x+t*.157,-1.241,z),(.015,.032,.023),'deck',.003)
                screw((x+t*.155,-1.225,z),A,.0047)
    for i,z in enumerate(slot_z):
        box((x,-1.337,z),(.316,.153,.011),'deck',.003)
        box((x,-1.258,z),(.314,.011,.013),'smoke',.0015)
        if i<5:
            box((x+.12,-1.252,z),(.039,.0018,.011),'reed',.00045)
            lettering('B'+str(5-i),V((x+.127,-1.25091,z-.0035)),-X,U,.007,jitter=.0,slant=0)
        for a in SIDES:
            box((x+a*.077,-1.252,z),(.048,.003,.005),'seat',.0008)
    flush()
    for i,z in enumerate((.134,-.036,-.206)):cartridge(s,z,i+(N_BRICKS//2 if s>0 else 0))
    assembly('Vacancy' if s<0 else 'Controller')
    if s<0:vacant(x,.304)
    else:controller(x,.304)
    controller(x,-.376)
    flush()

def link_pair():
    """One patch between recorders. Three jackets have taken different sets
    between restraints, with a folded port flag and a tape field repair."""
    assembly('Archive_bridge')
    state=rng.getstate()
    x=.612
    for z in (.304,-.376):
        p=V((x,-1.239,z))
        rod(p-A*.008,p+A*.007,.019,'smoke',8)
        rod(p+A*.005,p+A*.012,.016,'case',20)
        rod(p+A*.011,p+A*.018,.0142,'nickel',10)
        rod(p+A*.017,p+A*.033,.013,'seat',20,.0104)
        for j in range(3):
            d=.02+.004*j
            rod(p+A*d,p+A*(d+.002),.0132-j*.00068,'hem' if j else 'peened',18)
    # The clamping feet bear on the upright rather than on removable cassettes.
    for z in (.101,-.207):
        p=V((.674,-1.218,z))
        box(p+A*.009,(.019,.023,.056),'deck',.003)
        box(p+V((.015,.019,.0)),(.051,.014,.022),'case',.002)
        cap(p+A*.021+U*.018,A,.0044)
        cap(p+A*.021-U*.018,A,.0044)
        box(p+V((.032,.026,0)),(.024,.019,.016),'seat',.004)
    route=[(x,-1.211,.304),(x+.002,-1.179,.303),(.640,-1.16,.295),
           (.691,-1.149,.255),(.725,-1.171,.183),(.706,-1.177,.101),
           (.714,-1.162,.003),(.726,-1.183,-.092),(.706,-1.177,-.207),
           (.753,-1.156,-.293),(.729,-1.144,-.359),(.666,-1.158,-.394),
           (x+.01,-1.177,-.384),(x,-1.207,-.376)]
    path=spline(route,8)
    def tangent(i):return unit(path[min(i+1,len(path)-1)]-path[max(0,i-1)])
    lines=[]
    for j in range(3):
        pts=[];u=X
        for i,p in enumerate(path):
            w=tangent(i)
            u=unit(u-w*u.dot(w))
            phase=j*2*pi/3+sin(i*.14)*.49
            slack=.0052+.0039*sin(.1*i+j)**2 if 41<i<62 else .0052
            pts.append(p+slack*(u*cos(phase)+w.cross(u)*sin(phase)))
        lines.append(pts)
        tube(pts,(.0041,.0035,.0042)[j],('peened','trunk','slate')[j],9,1)
    for i,span,m in [(16,2,'web'),(40,1,'seat'),(64,1,'seat'),(90,2,'binding')]:
        p=path[i];w=tangent(i)
        rod(p-w*.006,p+w*.006,.0105,m,20)
        box(p+A*.009,(.008,.006,.008),'deck',.0013)
        if span==2:
            rod(p-w*.004,p-w*.001,.0107,'reed',16)
    for i in (74,76,78):
        p=path[i];w=tangent(i)
        rod(p-w*.007,p+w*.007,.0107,'scrim' if i==76 else 'web',18)
    # Rectangular identification sleeve slipped back along one lead and taped shut.
    p=path[34];w=tangent(34)
    rod(p-w*.008,p+w*.008,.0107,'bone',20)
    u=-unit(w.cross(A));v=-w
    Q=basis(-u,A,v)
    c=p+u*.018+A*.009
    box(c,(.042,.0012,.018),'bone',.00039,Q)
    lettering('B-3',c-u*.016-v*.0047+A*.00067,u,v,.009,'ink',jitter=.04,slant=.165)
    # Worn crimp with a service loop above each plug.
    for i in (3,101):
        p=path[i];w=tangent(i)
        rod(p-w*.004,p+w*.004,.0104,'slate',16)
        rod(p-w*.003,p-w*.0006,.0106,'reed',16)
    rng.setstate(state)
    flush()

def locker(s,t):
    """Twin service doors on a removable half-height flight locker."""
    x=LOCK_X; z=t*.32;n=-s*X
    assembly('Avionics_'+str(s)+'_'+str(t))
    box((s*(x+.151),-.874,z),(.24,1.145,.60),'seat',.014)
    for yy in (-.942,-.497):
        box((s*(x+.024),yy,z),(.025,.438,.548),'deck',.004)
        box((s*(x+.008),yy,z),(.018,.411,.52),'smoke',.006)
        face=V((s*x,yy,z))
        # Recessed removable cover, flush tool guides, hinge knuckles.
        for a in SIDES:
            c=face+A*(.182*a)
            for b in SIDES:
                cap(c+b*.237*U,n,.0086)
            for j in range(3):
                p=c+U*t*(.09+.038*j)
                box(p,(.006,.032,.017),'seat',.002)
                box(p+n*.003,(.003,.021,.006),'seal',.001)
        c=face+A*.198-U*t*.059
        box(c,(.017,.033,.170),'seat',.004)
        for j in range(5):
            p=c+n*.006+U*(j-2)*.032
            rod(p-U*.0155,p+U*.0155,.008,'deck' if j%2==0 else 'case',12)
        # One pair of turn latches, easy to find by feel.
        for j in SIDES:
            p=face-A*.164+U*.086*j
            box(p,(.011,.047,.064),'seat',.004)
            rod(p+n*.004,p+n*.012,.016,'case',16)
            box(p+n*.013,(.012,.013,.04),'nickel',.003,rot(.058*j+.074*t,'X'))
        p=face-U*t*.215
        for i in range(17):
            box(p+A*(i-8)*.0135,(.006,.005,.038),'seal',.002,seg=1)
        p=face+A*.108-U*t*.015
        box(p,(.004,.071,.025),'reed',.001)
        lettering('D'+('1' if t>0 else '2')+('A' if yy>-.8 else 'B'),
                  p+n*.0022+A*(s*.017)-U*.006,-s*A,U,.011,jitter=.0,slant=.0)
    # Tie into pressure liner. Distance to arch varies over the depth of the case.
    for y in (-1.253,-.56):
        for j in SIDES:
            v=z+.166*j
            out=sqrt((R-.002)**2-(abs(v)+.036)**2)
            box((s*(1.053+out)/2,y,v),(out-1.053,.072,.070),'smoke',.006)
    box((s*.879,-.314,t*.555),(.178,.076,.18),'seat',.006)
    flush()


def socket(p,id):
    # Recessed contact block, three covered, one available.
    x,y,z=p
    box(p,(.086,.007,.085),'deck',.004)
    for a in SIDES:
        for b in SIDES:cap(p+V((.034*a,.003,.034*b)),A,.004)
    lathe(p,A,[(.035,.003),(.035,.008),(.033,.009),(.031,.009),
               (.03,.016),(.03,.018),(.029,.019),(.025,.019),(.024,.016),(.024,.003)],'nickel',28,True)
    tor(p+A*.012,A,.0301,.0014,'seat',24,6)
    rod(p+A*.002,p+A*.014,.0245,'seal',22)
    if id==2:
        for a,b in [(0,0)]+circle(7):
            q=p+A*.014+.014*(a*X+b*U)
            rod(q-A*.001,q+A*.004,.003,'bronze',10,.0021)
        box(p+V((0,.017,.023)),(.008,.005,.004),'seat',.0007)
    else:
        col='blue' if id==3 else 'smoke'
        lathe(p,A,[(.026,.016),(.033,.019),(.033,.028),(.031,.031),(.027,.031),(.026,.029),(.02,.029)],col,32)
        for a,b in circle(16):
            q=p+.0325*(a*X+b*U)
            rod(q+A*.019,q+A*.028,.0019,col,6)
        box(p+A*.03,(.044,.009,.013),col,.003)
        box(p+A*.035,(.026,.002,.002),'reed',.0005,seg=1)
        tube([p+V((-.027,.023,.011)),p+V((-.039,.029,.024)),p+V((-.049,.023,.012)),
              p+V((-.054,.012,-.019)),p+V((-.037,.004,-.034))],.00185,'piping',7,4)
def coolant(p,id):
    rod(p,p+A*.008,.033,'seat',8)
    rod(p+A*.007,p+A*.014,.028,'nickel',16)
    rod(p+A*.014,p+A*.018,.024,'seal')
    lathe(p,A,[(.023,.015),(.026,.019),(.026,.032),(.024,.033),(.018,.033),
               (.017,.03),(.017,.024)],'case',24)
    for j in range(3):
        tor(p+A*(.021+j*.0041),A,.026,.0011,'nickel' if j!=1 else 'seat',24,5)
    rod(p+A*.023,p+A*.029,.016,'blue' if id else 'binding',24)
    rod(p+A*.028,p+A*.031,.009,'nickel',12)
    rod(p+A*.03,p+A*.0315,.003,'smoke',6)
def utility(s):
    x=.918*s;y=-.286
    assembly('Service_plate_'+str(s))
    box((x,-.302,0),(.211,.029,.416),'seat',.009)
    box((x,y,0),(.202,.017,.406),'case',.007)
    for j,z in enumerate((.127,.018)):
        p=V((x+s*.018,y+.009,z))
        socket(p,j+(2 if s>0 else 0))
        a=p+V((-s*.073,.0004,0))
        box(a,(.043,.002,.066),'smoke',.001)
        box(a+A*.001,(.031,.0015,.016),'tag',.0006)
        lettering('P'+str(2+j),a+V((.009,.00187,-.005)),-X,U,.009,jitter=0.,slant=0.)
        for t in SIDES:
            for k in range(3):
                box(a+V((0,.001,t*(.014+k*.0045))),(.022,.0016,.002),'seat',0)
    box((x,y+.009,-.044),(.18,.003,.007),'smoke',.001)
    for j in range(2):
        p=V((x+.085*(j-.5),y+.008,-.109))
        coolant(p,j)
        box(p-U*.047,(.062,.002,.012),'seat',.00083)
        lettering('B-R' if j else 'A-F',p+V((.011,.00115,-.051)),-X,U,.0076,'tag',jitter=0.,slant=0.)
    for a in SIDES:
        for b in SIDES:cap((x+.087*a,y+.008,.186*b),A,.0057)
    box((x,y+.01,-.187),(.081,.004,.009),'deck',.001)
    flush()


def patches(s):
    # Mate pads glued to the doors. Pilled bottom corner and adhesive ghosts.
    assembly('Door_patches_'+str(s))
    for j in range(N_PATCHES):
        p=V((s*(LOCK_X-.003),(-.374,-.625)[j%2],.185 if j>1 else -.175))
        Q=rot(rng.uniform(-.067,.055),'X')
        box(p,(.005,.062,.062),'hook',.0017,Q)
        for a in SIDES:
            box(p-s*.0026*X+Q@(a*A*.029),(.0014,.002,.06),'seat',.0004,Q,1)
        if s<0 and j==0:
            for k in range(51):
                a=p+V((.0022,rng.uniform(-.022,.024),rng.uniform(-.028,.025)))
                r=rng.uniform(.001,.0037)
                tube([a,a+V((r,.001,.002)),a+V((0,.002,.004))],.0004,'piping' if k%4 else 'reed',5,2)
    for i in range(1 if s>0 else 2):
        p=V((s*(LOCK_X-.0017),-.984+.053*i,.238+i*.074))
        Q=rot(.079-i*.14,'X')
        box(p,(.0018,.092,.038),'adhesive',.0006,Q)
        for j in range(16):
            a=rng.uniform(-.042,.042);b=rng.choice(SIDES)*.017
            q=p+Q@V((-.00096*s,a,b))
            dashline([q,q+A*.003,q+A*rng.uniform(.006,.011)+U*.001],rng.uniform(.00034,.0021),-s*X,rng.choice(('reed','smoke','case')))
    flush()
def trunk(s):
    """Soft jointed cover laced over a cableway. The rings gather at restraints."""
    x=s*.752
    path=spline([(s*.836,-1.317,.451),(s*.764,-1.265,.467),(x,-1.183,.468),
                 (x,-.935,.462+s*.009),(x,-.656,.434),(x,-.493,.417),
                 (s*.76,-.395,.4),(s*.79,-.369,.366),(s*.853,-.353,.354)],10)
    ties=[19,27,35,43,52]
    tfit=lambda i:min(abs(i-j) for j in ties)
    assembly('Fabric_trunk_'+str(s))
    rows=[];axes=[];u=-s*X
    for i,p in enumerate(path):
        w=unit(path[min(i+1,len(path)-1)]-path[max(i-1,0)])
        u=unit(u-w*u.dot(w));v=w.cross(u)
        axes.append((u,v,w))
        radius=.0409-.0041*exp(-tfit(i)**2*.44)
        row=[]
        for j in range(28):
            a=2*pi*j/28
            r=radius+.0017*cos(5*a+.118*i)+.001*cos(9*a+.53*sin(.31*i))+.0009*sin(2*a-.83*i)+rng.uniform(-.00046,.0005)
            row.append(p+r*(u*cos(a)+v*sin(a)))
        rows.append(row)
    # Compression creases start at the straps and fan out over the free
    # sections of the sleeve. Pinched folds are not evenly spaced.
    for i in range(18,55):
        u,v,w=axes[i]
        for j in range(28):
            a=2*pi*j/28
            r=exp(-.16*tfit(i)**2)*(.0028*sin(a*3+.57*i)+.00071*sin(a*12+1.2*i))
            rows[i][j]+=r*(u*cos(a)+v*sin(a))+.0024*w*sin(a*5+.6*i)
    ringmesh(rows,'trunk')
    # Foldover binding along two seam edges.
    for j in (2,25):
        tube([row[j] for row in rows],.00172,'piping',7,1)
        for i in range(6,len(path)-5,2):
            a=rows[i][j];b=rows[i+1][j]
            rod(a,b,.00081,'trunk',5)
    for i in ties[:N_TIES]:
        p=path[i];u,v,w=axes[i]
        rod(p-.010*w,p+.010*w,.042,'hook',24)
        for t in SIDES:
            rod(p+t*.009*w,p+t*.010*w,.0424,'seat',20)
        Q=basis(u,v,w)
        box(p+u*.043,(.006,.019,.020),'reed',.002,Q)
        if s<0:
            # Little locking jaws with one replacement metal keeper.
            box(p+u*.046,(.0031,.012,.014),'seat',.0011,Q)
            for j in (-1,1):
                box(p+u*.0475+v*.004*j,(.0026,.003,.013),
                    'case' if i!=43 else 'nickel',.00088,Q,1)
            box(p+u*.049,(.0018,.011,.0032),'peened',.00061,Q,1)
        # Local spring set, with a curl at the released end of the lacing.
        tail=[]
        sign=rng.choice(SIDES);l=rng.uniform(.038,.066)
        for j in range(10):
            f=j/9
            q=p+(.042-.007*f*f+.003*sin(f*3))*u+sign*v*l*f+w*.012*sin(f*4)
            dv=w*.0073+u*.003*sin(f*5)
            tail.append([q-dv,q+dv,q+dv+.00094*u,q-dv+.00094*u])
        ringmesh(tail,'reed' if i!=27 else 'tape',sm=False)
        # Cable saddle attaches the cover to the locker behind it.
        box(p+V((s*.045,0,0)),(.023,.031,.079),'deck',.004)
    if s<0:
        state=rng.getstate()
        # A restitched split on the near seam. The broken run is backed
        # with a strip of a different blue and overcast by hand.
        for j in range(37,51):
            a=rows[j][25]
            b=rows[j+1][25]
            u,v,w=axes[j]
            q=a.lerp(b,.53)
            rod(a+u*.0006,b+u*.0007,.00206,'slate',8)
            rod(a-v*.0027+u*.0011,q+v*.0042+u*.0019,.00072,
                'reed' if j%5 else 'piping',6)
        for j in range(13):
            q=rng.choice(rows[45:48])[25];l=rng.uniform(.003,.008)
            tube([q,q+X*l*.47+A*.003,q+X*l+A*.004+U*rng.uniform(-.006,.003)],.00037,
                 'piping' if j%2 else 'linen',5,2)
        rng.setstate(state)
    # Tape sealing a repair around the exit elbow. Measured normal to the hose.
    for j in range(3):
        bands=[]
        for i in range(57+j*3,62+j*3):
            u,v,w=axes[i]
            bands.append([path[i]+(.044+j*.00055+rng.uniform(-.00025,.00025))*(u*a+v*b)
                          +w*(.0025*b+.0008*sin(a*9+i)) for a,b in circle(26)])
        if s<0:
            for k,ring in enumerate(bands):
                u,v,w=axes[57+j*3+k]
                for a in range(26):
                    phase=2*pi*a/26
                    n=cos(phase)*u+sin(phase)*v
                    ring[a]+=n*(.0013*sin(phase*7+k*.68)+.0008*cos(phase*9+k*1.4))
                    if k in (0,4):ring[a]+=w*(.00251*sin(phase*6+j)+.00128*cos(phase*11+j))
            for k in (0,-1):
                tube(bands[k]+[bands[k][0]],.00083,'transfer' if j!=1 else 'bone',6,1)
        ringmesh(bands,('binding','reed','binding')[j],ends=False)
    flush()
def loom(s):
    patches(s)
    trunk(s)
    assembly('Returns_'+str(s))
    x=.766*s
    # The jackets all fit the same saddle but have taken a slightly different set.
    for j in range(N_CABLES):
        z=-.508+j*.019
        path=[(s*.821,-1.266,z),(x,-1.187,z),(x,-.967,z-.009),(x-s*.012,-.738,z+.011+.002*j),
              (x,-.537,z+.028),(x,-.388,z+.033),(s*.791,-.362,z+.034),(s*.844,-.342,z+.032)]
        r=(.0079,.0062,.0087,.0076)[j]
        tube(path,r,('pearl','trunk','seat','case')[j],10,8)
        for i in (1,4):
            q=V(path[i])
            rod(q-A*.011,q+A*.011,r+.0014,'seal',12)
        if j in (0,3):
            for k in range(2):
                p=V(path[1]).lerp(V(path[2]),.3+k*.053)
                rod(p-A*.004,p+A*.004,r+.00074,'reed' if not k else 'binding',12)
    for y,z in ((-1.187,-.48),(-.537,-.453)):
        box((x+s*.023,y,z),(.026,.033,.118),'deck',.004)
        box((x-s*.011,y,z),(.007,.023,.108),'seat',.002)
        for a in SIDES:
            p=V((x,y,z+.049*a))
            box(p,(.038,.024,.013),'case',.002)
            cap(p-X*s*.018,-s*X,.0045)
    # One extra patch lead, secured at the upper run, two sweeps around the cleat.
    y=-.821-.041*s;h=.341-.027*s
    loop=[(.774*s,y-.15,.451),(.741*s,y-.125,.429)]
    for i in range(35):
        a=2*pi*i/18+2.27
        loop.append((s*(.744-.008*i/18+.004*sin(a*3)),y+.113*cos(a),h+.089*sin(a)+.012*cos(a+.4)))
    loop.extend([(.728*s,y-.084,.411),(.739*s,y-.096,.46)])
    tube(loop,.0045,'reed' if s<0 else 'smoke',9,3)
    for i in (5,11,16):
        a,b=V(loop[i]),V(loop[i+18]);w=unit(V(loop[i+1])-V(loop[i-1]));q=(a+b)*.5
        rod(q-w*.004,q+w*.004,.0095,'seal',10)
    flush()

def section(pad=0,steps=16):
    """35 x 19 oval, major axis fore-aft. Ordered about the X axis."""
    r=DZ/2+pad; h=(DY-DZ)/2
    for k in (0,1):
        for j in range(steps+1):
            a=pi*(j/steps-.5+k)
            yield V((0,(-1)**k*h+r*cos(a),r*sin(a)))
def oval_at(seq,m,o,Q=I):
    o=V(o)
    ringmesh([[o+Q@(p+x*X) for p in section(t)] for x,t in seq],m)
def oblong(xa,xb,y,z,m='blue',Q=I,o=None,add=.0):
    origin=V(o or (0,y,z))
    b=min(.00063,abs(xb-xa)*.36)
    oval_at([(xa,add-b),(xa+b*.31,add-b*.31),(xa+b,add),(xb-b,add),
             (xb-b*.31,add-b*.31),(xb,add-b)],m,origin,Q)

def lathe(p,n,profile,m,k=36,closed=False):
    p=V(p);w=unit(n);u=unit(w.orthogonal());v=w.cross(u)
    rim=[a*u+b*v for a,b in circle(k)]
    ringmesh([[p+r*xy+w*z for xy in rim] for r,z in profile],m,closed=closed)
def hex_recess(p,n,r,m):
    """Socket cap with a rolled edge, countersunk mouth and six real socket walls."""
    u=unit(n.orthogonal());v=n.cross(u)
    rvec=[a*u+b*v for a,b in circle(36)]
    corners=[a*u+b*v for a,b in circle(6)]
    # Same vertex count on the round and broached rings.
    hexvec=[corners[j].lerp(corners[(j+1)%6],t/6) for j in range(6) for t in range(6)]
    def contour(radius,dz,direction=rvec):
        return [p+radius*r*t+n*dz for t in direction]
    rows=[contour(.99,.00022),contour(1.,.00086),contour(.957,.00123),contour(.903,.00151),
          contour(.813,.00168),contour(.732,.00174),contour(.568,.00174,hexvec)]
    ringmesh(rows,m,ends=False)
    ringmesh([rows[-1],contour(.481,.00147,hexvec)],'nickel',ends=False,sm=False)
    ringmesh([contour(.481,.00147,hexvec),contour(.462,.00077,hexvec)],'seat',ends=False,sm=False)
    put(contour(.462,.00077,corners),[tuple(range(6))],'seal')

def screw(p,n,r,material='nickel',paint=False):
    """Socket screw over a captured dark shoulder washer."""
    p=V(p);n=unit(n)
    lathe(p,n,[(r*1.17,-.0007),(r*1.18,.00025),(r*1.13,.00058),(r*.82,.00059)],'seat',24)
    if r>=.0032:
        hex_recess(p,n,r,material)
    else:
        lathe(p,n,[(r,.00034),(r,.00089),(r*.926,.00132),(r*.77,.00148),(r*.58,.00149)],material,24)
        rod(p+n*.00146,p+n*.00156,r*.51,'seal',6)
    if paint:
        u=n.orthogonal().normalized()
        v=n.cross(u)
        a=.66+rng.random()*4
        q=cos(a)*u+sin(a)*v
        tube([p+q*r*f+n*dz for f,dz in [(.5,.0015),(.8,.00148),(1,.00089),(1.14,.00065),(1.32,.00002)]],.00043,'lacquer',6,2)

def thumb_land(p):
    """Hairline cuts in the metal around the captive pin, made by a slipping bit."""
    rs=random.Random(SEED+17)
    p=V(p)
    for j in range(34):
        a=rs.uniform(.77,2.75)
        start=rs.uniform(.003,.0045)
        d=rs.uniform(.00017,.00145)
        q=cos(a)*U+sin(a)*X
        v=sin(a)*U-cos(a)*X
        pts=[p-A*(.0015-.0001*i)+q*(start+d*i/3)+v*(.00013*i) for i in range(4)]
        dashline(pts,rs.uniform(.00008,.00024),-A,rs.choice(('smoke','nickel','case')))
    # Washer return and three small stakes locking the outer ring
    tor(p-A*.00054,-A,.00516,.00027,'nickel',40,8)
    for a in (-1.1,1.09,pi):
        q=cos(a)*U+sin(a)*X
        k=p+q*.0041
        rod(k-A*.00128,k-A*.00151,.00046,'seat',10)
def adhesion(x,w):
    # The glue catches light under the edge where the band has crept.
    rs=random.Random(SEED+411)
    for j in range(26):
        a=rs.uniform(1.81,3.71)
        t=rs.choice(SIDES)
        n=cos(a)*A+sin(a)*U
        d=rs.uniform(.00008,.00226)
        start=V((x+t*(w/2+.0011),Y-.008,Z))+.00955*n
        pts=[start,start+d*.48*X*t+U*.000056,start+d*X*t-U*.00009]
        dashline(pts,rs.uniform(.00009,.00042),n,rs.choice(('adhesive','rub','blue')))
def finger_stop(x):
    # Shallow machined ring turns away from the junction. A small real relief
    # makes just a couple of tiny ridges catch the work light.
    for j in range(3):
        t=x-j*.00117
        oblong(t-.00025,t+.00025,Y,Z,'nickel' if j!=1 else 'case',add=.00217)

def keeper():
    p=V(base.CLIP)
    # Turned eye, lead-in chamfer to keep a clip off the soft alloy.
    lathe(p,A,[(.01325,-.0068),(.01365,-.00683),(.01573,-.00685),(.0168,-.0068),
               (.0172,-.00673),(.0184,-.0062),(.019,-.005),(.019,-.0032),
               (.0186,.0043),(.0183,.0054),(.0173,.0063),(.0161,.0065),
               (.0132,.0065),(.012,.0063),(.0111,.0053),(.0108,.0042),
               (.0108,-.0042),(.011,-.0051),(.0117,-.0059),(.0129,-.0067)],'lathe',80,True)
    tor(p-A*.00674,A,.01636,.00034,'oxide',80,8)
    # Stepped, bright inner race and the dark hairline of the captive sleeve.
    tor(p-A*.00669,A,.0130,.00024,'seat',80,7)
    tor(p-A*.00647,A,.01759,.00025,'peened',80,8)
    tor(p-A*.00625,A,.01809,.00019,'wipe',80,6)
    tor(p-A*.0062,A,.0126,.00057,'chromium',64,8)
    for a in (1.15,-1.15):
        screw(p+.01432*(cos(a)*X+sin(a)*U)-A*.0067,-A,.00162,'smoke')
    # Swage into the end of a 35 mm grip, one thumb-polished captive pin.
    oval_at([(-.490,-.0003),(-.489,.001),(-.487,.00185),(-.484,.00202),(-.473,.00202),
             (-.470,.00184),(-.468,.001),(-.467,.0002)],'nickel',(0,Y,Z))
    # Blend smoothly into the narrow side of the eye.
    rows=[]
    for x,ry,rz in [(-.475,.0131,.010),(-.469,.0138,.0103),(-.467,.0121,.00985),
                    (-.465,.00855,.00951),(-.463,.0065,.00982),(-.461,.0059,.0094)]:
        rows.append([V((x,Y+ry*a,Z+rz*b)) for a,b in circle(36)])
    ringmesh(rows,'peened')
    for a in SIDES:
        tor(p+A*(a*.00231),A, .01875,.00025,'case',64,6)
    oblong(-.495,-.489,Y,Z,'oxide',add=.00125)
    oblong(-.496,-.4939,Y,Z,'seal',add=.00049)
    oblong(-.4898,-.4887,Y,Z,'seat',add=.00167)
    oblong(-.491,-.4899,Y,Z,'bronze',add=.00147)
    oblong(-.485,-.4839,Y,Z,'smoke',add=.00213)
    screw((-.477,Y-.01938,Z),-A,.0047,'case',True)
    state=rng.getstate()
    thumb_land((-.477,Y-.01938,Z))
    finger_stop(-.4819)
    # Clip scoring is concentrated at the angle of tension.
    for j in range(33):
        a=rng.gauss(.5,.36);r=rng.uniform(.01338,.016)
        angle=rng.uniform(.018,.11)
        pts=[p-A*.00687+(r+.00012*i)*(cos(a+angle*i)*X+sin(a+angle*i)*U) for i in range(4)]
        dashline(pts,rng.uniform(.00016,.00061),-A,rng.choice(('wipe','peened','oxide','nickel')))
    adhesion(-.51,.021)
    rng.setstate(state)
    rod((-.475,Y,Z+.0113),(-.475,Y,Z+.0117),.00257,'smoke',8)
    # Tool access for the swage detent, with a narrow raised lip.
    lathe(V((-.475,Y,Z+.01161)),U,[(.00272,-.00017),(.00276,.00001),(.00257,.00038),
          (.00193,.00041),(.00176,.00017)],'peened',24)
    rod((-.475,Y,Z+.01198),(-.475,Y,Z+.01209),.00145,'seal',6)
    # Seat marks where the clip is routinely pushed sideways
    for i in range(26):
        a=rng.uniform(-1.15,1.1)
        r=rng.uniform(.0133,.0157)
        pts=[p-A*.006837+(r+.0001*j)*(cos(a+.021*j)*X+sin(a+.021*j)*U) for j in range(rng.randrange(2,7))]
        dashline(pts,.00018,-A,rng.choice(('case','chromium','nickel')))
def wrap_tape(x,width,m,o=(0,Y,Z),Q=I,tilt=.0019,pad=.00036,rip=True):
    """A strip turned once around an oval bar. Relaxed edges and a raised overlap."""
    o=V(o);rows=[];circ=list(section(pad,22))
    for j in range(8):
        row=[]
        for i,p in enumerate(circ):
            a=2*pi*i/len(circ)
            d=x+width*(j/7-.5)+tilt*sin(a-1.12)+.00042*cos(4*a+j*.13)
            if j in (0,7):d+=rng.uniform(-.00055,.00055)
            r=pad+.00010*cos(9*a+j*.37)+rng.uniform(-.00005,.00005)
            if j in (0,7):r+=.00009
            row.append(o+Q@(p+X*d+unit(p)*(r-pad)))
        rows.append(row)
    for j in (0,-1):
        rim=[]
        for p in rows[j]:
            t=Q.transposed()@(p-o)
            rim.append(p-Q@unit(V((0,t.y,t.z)))*(pad+.00014))
        if j==0:rows.insert(0,rim)
        else:rows.append(rim)
    ringmesh(rows,m,ends=False)
    if not rip:return
    # Fold the end under, leave a small pulled corner and a few fibres.
    rows=[]
    # A skewed crease left by thumb pressure when folded back on itself.
    for i in range(10):
        row=[]
        for j in range(10):
            t=j/9;f=i/9
            a=pi-.81+f*1.37
            r=DZ/2+pad+.00028+.00136*(t**4)*(f**5)
            r+=.00054*exp(-((t-.13-.29*f)/.071)**2)*(1-t)**2
            r+=.00047*exp(-((t-.65-.29*f)/.072)**2)*t**2
            r+=.000055*sin(i*2.91+j*.98)
            if i==9:a+=rng.uniform(-.075,.067)
            point=V((x+(t-.5)*width+tilt*.76-.001*f,-(DY-DZ)/2+r*cos(a),r*sin(a)))
            row.append(o+Q@point)
        rows.append(row)
    vv=sum(rows,[])
    put(vv,[(a,a+10,a+11,a+1) for i in range(9) for j in range(9) for a in [10*i+j]],m,True)
    for edge in (rows[-1], [row[0] for row in rows],[row[-1] for row in rows]):
        put(edge+[p+Q@(A*.00021) for p in edge],[(i,i+1,i+11,i+10) for i in range(9)],'reed')
    for i in range(9):
        p=rng.choice(rows[-1])
        tube([p,p+Q@V((.0001,.0001,-.00035)),p+Q@V((rng.uniform(-.00065,.0006),.00156,-.00074))],.000088,'reed',5,2)
def grip_wear(s):
    # A few small longitudinal score marks cutting through the enamel on the high spots.
    for i in range(48):
        x=s*(.519+.089*rng.random())
        a=rng.uniform(2.01,3.55)
        d=rng.uniform(.00067,.007)
        n=cos(a)*A+sin(a)*U
        p=V((x,Y-(DY-DZ)/2,Z))+n*(DZ/2+.000055)
        # Tapered worn flecks, following the radial section even around the shoulder.
        da=rng.uniform(-.115,.115)
        width=rng.uniform(.00007,.00042)
        mat=rng.choice(('rub','blue','case','seat'))
        if i%3 and (x*s<.542 or .565<x*s<.594 or i%7==0):
            vv=[]
            for k,f in enumerate((0.,.18,.57,.84,1.)):
                t=a+f*da+.011*sin(f*6.2+i)
                q=V((x+d*f*(.71+.29*cos(3*i)),Y-.008,Z))
                r=DZ/2+.000043
                e=(.1,.43,.57,.36,.04)[k]*width/r
                vv.extend([q+r*(cos(t+l*e)*A+sin(t+l*e)*U) for l in SIDES])
            put(vv,[(a,a+2,a+3,a+1) for a in range(0,8,2)],mat)
        # Preserve the layout seed for the other assemblies.
        for _ in range(3):rng.random()
def raked_paint(s):
    """Bites through the coating, mostly beside the stop and at the finger ridge."""
    rs=random.Random(SEED+57*s)
    def scab(x,a,w,h,m,depth):
        perimeter=[]
        for u,v in circle(17):
            dx=w*u*rs.uniform(.71,1.18)
            t=a+h*v*rs.uniform(.54,1.28)+dx*14
            perimeter.append(V((x+dx,Y-.008,Z))+(DZ/2+depth)*(A*cos(t)+U*sin(t)))
        c=V((x,Y-.008,Z))+(DZ/2+depth)*(A*cos(a)+U*sin(a))
        put(perimeter+[c],[(j,(j+1)%17,17) for j in range(17)],m,True)
    for j in range(15):
        x=s*(rs.choice([.532,.548,.593,.601])+rs.gauss(.0,.0032))
        t=rs.uniform(1.97,3.01)
        w=rs.uniform(.00052,.00185);h=rs.uniform(.031,.096)
        if j%3==0:w*=.6;h*=.64
        if j%5==1:w*=1.13;h*=.53
        if j%4==3:t-=.24
        scab(x,t,w*1.14,h*1.18,'smoke' if j%3 else 'rub',.000042)
        m=rs.choice(('peened','ground','case'))
        scab(x-.00015,t-.013,w,h*.83,'rub' if j%4==2 else m,.000123)
        if j%2==0:scab(x+w*1.79,t+.003,w*.27,h*.39,'ground',.000086)
    # Long shallow rakes tail off across the grip rather than uniform freckles.
    for j in range(21):
        x=s*rs.uniform(.539,.603);a=rs.uniform(1.78,3.16)
        l=rs.uniform(.0031,.018)
        t=rs.uniform(-.17,.25)
        vv=[]
        for f in (0.,.09,.23,.44,.62,.86,1.):
            w=rs.uniform(.011,.044)*sin(pi*f)**.47
            for sign in SIDES:
                phi=a+t*f+w*sign+.01*cos(6*f)
                vv.append(V((x+l*f,Y-.008,Z))+.009571*(A*cos(phi)+U*sin(phi)))
        put(vv,[(k,k+2,k+3,k+1) for k in range(0,len(vv)-2,2)],rs.choice(('ground','smoke','rub','blue','piping')))
    if s<0:
        for j in range(15):
            a=rs.uniform(1.73,3.46)
            w=rs.uniform(.00052,.0028)
            scab(-.49565,a,w,rs.uniform(.045,.147),'oxide',.000065)

def tape_return():
    """The last turn of the number strip comes back over the flat on top.
    A turned-up corner shows the cotton scrim, then the torn yarn ends."""
    rs=random.Random(739)
    rows=[]
    for j in range(24):
        f=j/23
        row=[]
        for i in range(29):
            t=i/28
            tear=rs.uniform(-.00083,.00057) if j==23 else 0.
            y=.0069-.0160*f+.0043*(t-.5)+tear
            x=-.5101+.0206*(t-.5)+.00157*sin(f*2.42)+.00018*cos(f*11+t*5)
            if i in (0,28):x+=rs.uniform(-.00025,.00031)
            h=.00057+.00009*sin(11*t+f*3)
            h+=.00066*exp(-((t-.28+.39*f)/.046)**2)+.00037*exp(-((t-.61-.27*f)/.063)**2)
            h+=f**5*(.00041+.00293*(1.-t)**3+.00013*sin(28*t))
            if y<-.008:h-=.5*(y+.008)**2/.01
            row.append(V((x,Y+y,Z+.0095+h)))
        rows.append(row)
    # Curled backing with its own shadow.
    ringmesh([row+[p-U*.00022 for p in row[::-1]] for row in rows[::-1]],'scrim')
    edge=rows[-1]
    tube(edge,.00016,'selvedge',6,1)
    for j in range(27):
        p=rs.choice(edge);l=rs.uniform(.00062,.00292)
        tube([p,p-A*l*.52+U*rs.uniform(-.00024,.00039),
              p+V((rs.uniform(-.00058,.00045),-l,rs.uniform(-.0009,.0005)))],
              rs.uniform(.000063,.00019),'selvedge' if j%3 else 'binding',5,2)
    for j in range(8):
        pts=[rows[k][j*3+1]+U*.00003 for k in range(rs.randrange(8,17),24)]
        dashline(pts,.00017,U,'reed' if j%3 else 'gum')
    # Old adhesive rubbed onto the top flat, just beyond the fresh cloth.
    for i in range(27):
        y=rs.uniform(-.008,.008)
        p=V((-.518+rs.uniform(-.002,.0),Y+y,Z+.009553))
        dashline([p,p-X*rs.uniform(.002,.006)+U*.00001],rs.uniform(.00024,.00087),U,rs.choice(('gum','adhesive','seat')))

def end_insert(p,Q,k,hero=False):
    # Oval spring plug, tab-facing hardware and the two witness holes on a removable grip.
    outward=Q@(k*X)
    q=p+.001*outward
    oblong(-.0008,.0008,0,0,'seat',Q,q,-.00065)
    oblong(-.00062,.00062,0,0,'pearl' if hero else 'case',Q,q+.00094*outward,-.0014)
    cap(q+.00151*outward-A*.0061,outward,.0046)
    if hero:
        screw(q+.0015*outward+A*.0069,outward,.0032,'smoke')
    else:
        rod(q+.00148*outward+A*.0069,q+.00168*outward+A*.0069,.0024,'seat',12)
    for i in range(10):
        t=rng.uniform(-.011,.009)
        a=q+.00164*outward+A*t+Q@(U*rng.choice(SIDES)*.0064)
        dashline([a,a+Q@(U*.00043)+A*rng.uniform(.0002,.0023)],.00034,outward,'nickel')

def tape_marks(x0,glyph,ink='ink'):
    # Follow the handrail bearing surface with the tip of a soft marker.
    def project(x,z):
        a=z/.01014
        return V((x0+x,Y-(DY-DZ)*.5-.01014*cos(a),Z+.01014*sin(a)))
    for line in GLYPHS[glyph]:
        pts=[]
        for a,b in zip(line[::2],line[1::2]):
            x=(int(a)-3.8)*.0012
            z=(int(b)-4.0)*.00108+(.00152 if glyph=='D' else .00035)
            pts.append(project(x+.14*z+rng.uniform(-.00017,.00017),z))
        for p,q in zip(pts,pts[1:]):
            path=[]
            for j in range(7):
                t=j/6
                k=p.lerp(q,t)
                path.append(project(k.x-x0,k.z-Z))
            tube(path,.00049,ink,7,1)
def rail_glaze(s):
    """Very short chips concentrated by the stamp and where the handle returns."""
    centre=-.511 if s<0 else .475
    for j in range(86):
        p=V((centre+rng.uniform(-.009,.009),0,0))
        a=pi+rng.uniform(-.59,.69)
        n=cos(a)*A+sin(a)*U
        p+=V((0,Y-(DY-DZ)*.5,Z))+.0102*n
        t=n.cross(X)
        d=rng.uniform(.00018,.00091)
        dashline([p,p+d*X+.00008*t,p+1.57*d*X+(.00018 if j%2 else -.00026)*t],
                 rng.uniform(.00011,.00042),n,rng.choice(('reed','binding','tape','bronze')))

def rail(s):
    assembly('Rail_keeper' if s<0 else 'Rail_free')
    lo=X0+.0048 if s>0 else abs(base.CLIP[0])+.019
    oblong(*sorted((s*lo,s*X1)),Y,Z,'gripCoat')
    if s<0:
        keeper()
        wrap_tape(-.510,.021,'scrim')
        tape_return()
        oblong(-.528,-.525,Y,Z,'seal',add=.00053)
        tape_marks(-.508,'7')
        rail_glaze(s)
    else:
        oval_at([(X0+.00435,.0),(.4346,.001),(.436,.0015),(.449,.0015),(.45,.001)],'nickel',(0,Y,Z))
        end_insert(V((X0+.00435,Y,Z)),I,-1,True)
        oblong(.45,.454,Y,Z,'seal',add=.0011)
        screw((.4395,Y-.019,Z),-A,.004,'nickel',True)
        wrap_tape(.476,.029,'tag',tilt=-.0024)
        tape_marks(.475,'D')
        # Two grease-pencil checks over the outside half of the wrap.
        state=rng.getstate()
        for j in range(2):
            x=.469+j*.009
            pts=[]
            for i in range(9):
                a=(i-4)*.109
                pts.append(V((x-.0035*a,Y+.008+.00994*cos(a),Z+.00994*sin(a))))
            tube(pts,.00073,'ink' if j==0 else 'binding',6,1)
        rng.setstate(state)
        rail_glaze(s)
        wrap_tape(.618,.012,'binding',tilt=-.0004,rip=False)
    grip_wear(s)
    raked_paint(s)
    # Two load-bearing feet, with the clamp zone at .77 left for PANEL.
    for a in (.917,.655):
        p=V((s*a,Y,Z))
        oblong(s*a-.015,s*a+.015,Y,Z,'smoke',add=.0035)
        for k in SIDES:
            oblong(s*a+k*.0144-.0006,s*a+k*.0144+.0006,Y,Z,'nickel',add=.00397)
        screw(p-A*.0209,-A,.006,'nickel',True)
        box(p-U*.044,(.024,.03,.070),'case',.003)
        box(p-U*.042-A*.015,(.012,.003,.033),'smoke',.0014)
        box(p-U*.066,(.038,.045,.017),'nickel',.003)
        for k in SIDES:cap(p+V((k*.011,-.022,-.063)),-A,.0034)
        if s<0 and a==.655:
            state=rng.getstate()
            # A recessed pin, short lock mark and the remains of a label
            # on the inside face of the foot, just entering at the cut.
            t=p+V((.01181,.001,-.031))
            screw(t,X,.0041,'case',True)
            t=p+V((.01193,.0004,-.0463))
            J=rot(.107,'X')
            box(t,(.00046,.018,.009),'adhesive',.00018,J,1)
            for k in range(11):
                q=t+X*.00033+J@(A*(.00131*k-.0064)-U*.0026)
                dashline([q,q+J@U*(.0047 if k%4 else .006)],.00054 if k%3 else .00104,X,'smoke')
            for k in range(19):
                q=t+V((.00032,rng.uniform(-.009,.009),rng.uniform(-.005,.005)))
                dashline([q,q-A*rng.uniform(.00051,.0036)+U*.001],rng.uniform(.00027,.00117),X,
                         rng.choice(('peened','case','reed')))
            t=p-A*.01655-U*.034
            box(t,(.0092,.00052,.0036),'binding',.00019,rot(.055),1)
            for k in range(4):
                box(t-U*(.0042+.0029*k)-A*.00013,(.0087,.00095,.00114),'seat',.00032,seg=1)
            # Traces around the screw position where a wrench has slipped.
            for k in range(18):
                j=rng.uniform(.0,pi)
                q=p-A*.02108+rng.uniform(.0064,.0091)*(cos(j)*X+sin(j)*U)
                dashline([q,q-X*.0014+U*.00013,q-X*rng.uniform(.0018,.005)+U*.001],.00043,-A,
                         rng.choice(('case','seat','lathe')))
            rng.setstate(state)
    box((s*.804,-.185,Z-.082),(.34,.231,.042),'seat',.006)
    box((s*.804,-.109,Z-.082),(.344,.086,.044),'smoke',.005)
    box((s*.804,-.154,Z-.082),(.343,.009,.043),'case',.003)
    flush()

def spare_loop():
    """An unused elastic retainer, tucked into a cinch by the rail foot.
    The captive end lives inside the little double ferrule throughout."""
    rs=random.Random(672)
    x=-.614
    assembly('Strap_cinch')
    state=rng.getstate()
    wrap_tape(x,.017,'web',tilt=-.0014,pad=.00129,rip=False)
    for side in SIDES:
        # Woven raised welts and the bright picks of the edge stitches.
        path=[p+V((x+side*.00729-.0014*sin(2*pi*j/50-1.12),Y,Z)) for j,p in enumerate(section(.00129,24))]
        tube(path+[path[0]],.00057,'hem',6,1)
        for i in range(21,44,2):
            p,q=path[i],path[i+1]
            rod(p-A*.00044,q-A*.00039,.00022,'reed' if i%3 else 'case',5)
    # Frayed pile, biased toward the crease where the strap is opened.
    for j in range(56):
        a=rs.uniform(1.87,3.58)
        n=cos(a)*A+sin(a)*U
        p=V((x+rs.uniform(-.0077,.0071),Y-.008,Z))+n*.01069
        q=p+n*rs.uniform(.0004,.00165)+U*.00031
        tube([p,q,q+X*rs.uniform(-.001,.001)-n*.00048],rs.uniform(.00011,.00031),
             rs.choice(('hem','web','hook','piping','slate')),5,2)
    # Two coarse bar tacks pull the web through the metal buckle.
    for j in range(2):
        for k in range(6):
            a=2.23+j*.204+.053*sin(k*1.3)
            p=V((x-.0047+.00178*k,Y-.008,Z))
            tube([p+.01083*(A*cos(t)+U*sin(t)) for t in (a-.078,a,a+.093)],
                 .00036,'piping' if k%3 else 'reed',5,1)
    # Slide lock, bearing straps and a faded rectangular inspection mark.
    c=V((x,Y-.007,Z+.0126))
    box(c,(.019,.013,.0059),'seat',.0016)
    box(c+U*.002,(.015,.01,.005),'peened',.0017)
    box(c-U*.002-A*.0066,(.011,.003,.004),'smoke',.0009)
    for j in range(4):box(c+V((.0023*j-.0035,-.0081,-.00196)),(.00093,.00081,.003),'case',.00021,seg=1)
    p=c+U*.005
    for j in SIDES:
        q=p+X*.0036*j
        rod(q-U*.0029,q+U*.0027,.00312,'lathe',16)
        rod(q+U*.00242,q+U*.00311,.003,'seal',16)
        rod(q-U*.00168,q-U*.00045,.00326,'nickel',16)
    rng.setstate(state)
    flush()
    assembly('Retainer_bight')
    # Swept in the ferrule frame. The curve keeps a remembered kink.
    path=spline([(-.0036,0,-.001),(-.0035,0,.005),(-.002,-.001,.011),
        (.008,-.004,.025),(.024,-.002,.034),(.038,.002,.037),(.048,.004,.034),
        (.052,.0042,.025),(.047,.0032,.017),(.034,.0008,.014),
        (.015,.001,.013),(.006,.0002,.008),(.0036,0,.004),(.0036,0,-.001)],9)
    tube(path,.00185,'elastic',12,1)
    # Broken tracer woven through the jacket. The helix runs continuously
    # around bends and is interrupted where it passes under the braid.
    arc=0.
    for j,(v,w) in enumerate(zip(path,path[1:])):
        t=unit(w-v);b=unit(t.cross(A));a=t.cross(b)
        d=(w-v).length
        for i in range(3):
            def pick(f):
                ph=2*pi*((arc+f*d)/.012+i/3)
                return v.lerp(w,f)+.001817*(cos(ph)*b+sin(ph)*a)
            if (i+j)%3==1 or d<.00038:continue
            rod(pick(.08),pick(.78),.000195,'fleck' if i==0 else 'hook',5)
        arc+=d
    # Stopper wraps over the joined end with a narrow cloth witness band.
    for j in range(4):
        z=.0038+j*.00096
        pts=[V((.0061*a,.0024*b,z+.00033*a)) for a,b in circle(18)]
        tube(pts+[pts[0]],.00059,'hook' if j!=2 else 'reed',6,1)
    # Stitched patch where the spare fitting bears on the bend.
    tube(path[46:60],.00227,'shroud',12,1)
    for j in (47,49,57):
        rod(path[j],path[j+1],.00243,'reed' if j==49 else 'hem',12)
    ob=flush()
    ob.location=p
    # Key the two slow excursions, with a short recoil as the book arrests.
    # All poses first/last included, in S4's continuous clock.
    for f,rx,ry,rz in ((-18,.12,-.047,.05),(34,.32,.067,-.015),
          (70,.23,.014,.065),(110,-.033,-.108,.102),(143,.29,.068,-.057),
          (179,.43,.134,-.169),(186,.414,.118,-.166),(194,.357,.040,-.13),
          (213,.107,-.065,-.04),(242,-.043,-.032,.082),(270,.03,.064,.025)):
        ob.rotation_euler=(rx,ry,rz)
        ob.keyframe_insert('rotation_euler',frame=f)
    ac=ob.animation_data.action
    ac.name='RACK_Retainer_drift'
    for curve in ac.fcurves:
        for k in curve.keyframe_points:k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
    base.sync(ob,'S4')

def pin_keeper(s,p,Q):
    """On the high handholds, a thumb-check paint stroke across the locking
    collar and tool bites on the plug. One captive pin has a safety lanyard."""
    state=rng.getstate()
    rng.seed(SEED+44+s)
    B=Q@(-s*X);T=Q@U
    def at(x,y,z):return p+B*x+A*y+T*z
    # A small bonded strip wraps over the shoulder of the locking collar.
    p0=at(.007,-.02116,-.003)
    for i in range(2):
        t=.0027 if i else -.0011
        tube([p0-B*.004+T*t,p0+B*.004+T*(t-.00061),
              p0+B*.006+T*(t-.0018)],.00059,'scrim' if i else 'ivory',6,2)
    # Eccentric row of chips on the exposed edges. Drawn in the plug's
    # local frame so the witness stripe and polish follow the bearing.
    for i in range(24):
        j=rng.choice(SIDES);w=rng.uniform(.00023,.00083)
        o=at(.01619,rng.uniform(-.01,.009),j*rng.uniform(.0056,.0078))
        dashline([o,o-A*.0011+T*.00013,o-A*rng.uniform(.0017,.0047)-T*.00055],w,B,
                 rng.choice(('lathe','deck','peened','ivory')))
    # Thin, frayed inspection strip on the post, folded round the corner.
    base=at(.01156,-.002,.0346)
    box(base,(.00032,.014,.0069),'reed' if s<0 else 'bone',.00012,Q,1)
    for i in range(5):
        v=base+B*.00019+A*(-.0045+i*.00183)
        dashline([v-T*.002,v+T*.002],.00105 if i in (1,4) else .00051,B,'ink')
    # Rim seal around the quick-release stem.
    for h in (.019,.021):
        box(at(0,0,h),(.0236,.0299,.00118),'seat' if h==.019 else 'case',.00055,Q,2)
    if s==1:
        # The swaged leash curves into the cabin, well clear of the port.
        # Keep the lower stem clear of the recessed hex on the cap.
        lo=at(.016,.005,.0);hi=at(.0113,0,.063)
        for o in (lo,hi):
            rod(o-B*.0017,o+B*.001,.0042,'seat',18)
            rod(o+B*.00072,o+B*.0039,.00313,'peened',16,.00275)
            rod(o+B*.00372,o+B*.0061,.00207,'leash',12)
            tor(o+B*.00295,B,.00288,.00043,'nickel',14,5)
        pts=[lo+B*.005,at(.027,.005,-.00027),at(.034,.003,.004),
             at(.039,-.001,.014),at(.042,-.008,.034),at(.039,-.011,.052),
             at(.033,-.008,.061),at(.026,-.002,.064),hi+B*.005]
        wire=spline(pts,7)
        tube(wire,.00137,'leash',10,1)
        for start,end in ((6,12),(41,46)):
            tube(wire[start:end+1],.00193,'peened',10,1)
            for i in (start,start+2,end-1):
                rod(wire[i],wire[i+1],.00212,'ivory' if i!=start+2 else 'seat',12)
        tube(wire[29:34],.00168,'bone',9,1)
        tube(wire[30:32],.00175,'binding',9,1)
    rng.setstate(state)

def handhold(s,b):
    assembly('Grip_'+str(s)+'_'+str(b))
    a=-b*s*.308
    o=V((s*.661,-.056,b*(.356 if b>0 else .477)))
    Q=rot(a)
    oblong(-.189,.189,0,0,'blue',Q,o)
    if s+b==0:wrap_tape(-s*.114,.021,'reed',o,Q,.0021)
    else:wrap_tape(-s*.143,.012,'tape',o,Q,.0007,rip=False)
    for k in SIDES:
        p=o+Q@(X*(k*.178))
        oblong(-.014,.014,0,0,'case',Q,p,.0036)
        for l in SIDES:
            oblong(-.001,.001,0,0,'seat',Q,p+Q@(X*(l*.013)),.00394)
        end_insert(p+Q@(k*.0136*X),Q,k,s==-k)
        if k==-s and b>0:pin_keeper(s,p,Q)
        # Recess one face of the saddle post between its rolled shoulders.
        box(p+Q@(U*b*.047),(.023,.029,.086),'case',.0078,Q,10)
        box(p+Q@(U*b*.027),(.025,.031,.005),'nickel',.0022,Q,5)
        if k==-s:
            screw(p+Q@(U*b*.047+X*k*.0115),Q@(X*k),.0044)
            rod(p+Q@(U*b*.063+X*k*.0113),p+Q@(U*b*.063+X*k*.0119),.002,'seal',12)
        box(p+Q@(U*b*.049)-A*.014,(.008,.003,.035),'deck',.0013,Q,4)
        box(p+Q@(U*b*.085),(.05,.04,.017),'smoke',.002,Q)
        screw(p-A*.021,-A,.006,'nickel',True)
        for l in SIDES:
            cap(p+Q@(U*b*.085+X*l*.015)-A*.02,-A,.0036)
    box(o+Q@(U*b*.099),(.42,.049,.026),'smoke',.004,Q)
    box(o+Q@(U*b*.099)-A*.024,(.38,.005,.011),'deck',.002,Q)
    p=o+Q@(X*(s*.188)+U*b*.099)
    box(p-A*.124,(.048,.279,.065),'smoke',.006,Q)
    for k in range(7):
        cap(o+Q@(U*b*.099+X*(k-3)*.044)-A*.026,-A,.0045)
    flush()

def hood(c):
    """Quilted light trap with a stitched longitudinal seam and a drawcord."""
    assembly('Observer_blackout_sleeve')
    rings=[]
    for j in range(49):
        # Set of the cloth over the focussing helicoid, cinched toward its front.
        f=j/48
        y=.019+f*.177
        r=.073-.008*exp(-((f-.12)/.044)**2)-.012*exp(-((f-.82)/.049)**2)
        ring=[]
        for i in range(64):
            a=2*pi*i/64
            dr=.006*sin(6*a+f*4)+.0025*cos(15*a+2*sin(f*3.3+a))+.002*sin(a*4+f*28)
            g=r+dr*(.68+.25*sin(3*a+3*f))+.0011*sin(31*a+f*13)
            dy=.005*sin(4*a+5*f)+.0025*cos(13*a+f*7)
            ring.append(c+V((cos(a)*g,y+dy,-sin(a)*g)))
        rings.append(ring)
    ringmesh(rings,'shroud',ends=False)
    for j in (0,48):
        rim=[p-.005*unit(V((p.x-c.x,0,p.z-c.z))) for p in rings[j]]
        ringmesh([rings[j],rim],'smoke',ends=False)
        tube(rings[j]+[rings[j][0]],.0018,'hook',7,1)
    for k in (28,29):
        pts=[r[k] for r in rings]
        tube(pts,.0019,'hook',7,1)
    for i in range(2,45,2):
        rod(rings[i][28]-X*.0017,rings[i+1][28]-X*.0017,.00046,'reed',5)
    for i in [6,39]:
        pts=[r+.0035*unit(V((r.x-c.x,0,r.z-c.z))) for r in rings[i]]
        tube(pts+[pts[0]],.0027,'seal',8,1)
    # Abraded binding where the barrel rests on the cradle.
    for i in range(36):
        p=rng.choice(rings[48][25:34])
        h=rng.uniform(.003,.012)
        tube([p,p+V((-.001,.002,.001)),p+V((-.003,h*.62,rng.uniform(-.003,.005))),
              p+V((-.001,h,rng.uniform(-.006,.004)))],rng.uniform(.00024,.00061),'piping' if i%3 else 'case',4,2)
    flush()
def parked():
    assembly('Stowed_observer')
    c=V((.816,-.618,.738))
    # Trunnion foot, body, finder hump and shutter key.
    box(c+V((.032,-.052,-.098)),(.122,.115,.071),'smoke',.009)
    box(c+V((.032,-.052,-.068)),(.131,.093,.019),'nickel',.004)
    box(c+V((.005,-.059,0)),(.19,.118,.128),'seat',.014,seg=3)
    box(c+V((.075,-.033,0)),(.062,.143,.119),'seal',.016,seg=4)
    box(c+V((0,-.063,.065)),(.073,.071,.041),'deck',.008)
    box(c+V((0,-.107,.064)),(.05,.043,.036),'seal',.006)
    for a in SIDES:
        p=c+V((.067*a,-.068,.062))
        rod(p,p+U*.018,.018,'smoke',20)
        for u,v in circle(20):
            q=p+.018*(X*u+A*v)
            rod(q,q+.014*U,.001,'seat',5)
        cap(p+U*.018,U,.005)
    # The front filter is capped by the padded sleeve, leaving a curved dark lens visible.
    lathe(c,A,[(.059,-.003),(.059,.015),(.055,.023),(.055,.147),(.058,.173),(.058,.219),
               (.061,.222),(.061,.259),(.059,.262),(.05,.262),(.049,.257),(.048,.249)],'seal',60)
    lathe(c,A,[(.048,.248),(.047,.251),(.041,.254),(.031,.256),(.016,.257),(.006,.2575)],'lens',60)
    for y,r,t,m in [(.013,.058,.003,'smoke'),(.019,.056,.002,'bronze'),(.202,.058,.002,'smoke'),
                    (.221,.06,.002,'deck'),(.254,.061,.0014,'seat'),(.261,.053,.001,'smoke')]:
        tor(c+A*y,A,r,t,m,48,6)
    for a,b in circle(54):
        p=c+.061*(X*a+U*b)
        rod(p+A*.224,p+A*.25,.0016,'seat',6)
    box(c+V((-.061,.222,0)),(.003,.032,.025),'reed',.001)
    box(c+V((-.063,.219,.002)),(.001,.002,.019),'ink')
    # Lanyard wound round the foot, left under a narrow strap.
    path=[(-.089,-.069,.021),(-.098,-.026,.013),(-.099,.067,-.018),
          (-.078,.114,-.067),(-.038,.085,-.105),(-.035,.025,-.109),(-.049,-.024,-.082)]
    tube([c+V(p) for p in path],.004,'binding',10,8)
    box(c+V((-.043,-.03,-.092)),(.028,.026,.03),'seat',.003)
    cap(c+V((-.056,-.03,-.092)),-X,.0052)
    flush()
    hood(c)


def lamp(name,p,target,size,color,W,mat,vertical=False):
    # The area represents the outer pupil. The visible luminous material
    # sits inside, behind a grid of black blades to cut flare in the glass.
    p=V(p);w=unit(V(target)-p);u=U if vertical else X;v=unit(w.cross(u));u=v.cross(w)
    Q=basis(u,v,w)
    assembly('Shade_'+name)
    d,h=size
    box(p-w*.034,(d+.036,h+.025,.028),'smoke',.005,Q,3)
    box(p-w*.02,(d+.003,h+.004,.008),mat,.002,Q)
    for k in SIDES:
        box(p+v*k*(h/2+.004)-w*.013,(d+.022,.006,.023),'seat',.001,Q)
        box(p+u*k*(d/2+.006)-w*.014,(.01,h+.015,.025),'seat',.001,Q)
        cap(p+u*k*(d/2+.013)-w*.02,w,.0037)
        box(p+u*k*(d/2+.002)-w*.043,(.015,h+.031,.016),'case',.003,Q)
    for j in range(1,6):
        box(p+v*h*(j/6-.5)-w*.009,(d+.002,.00085,.015),'seal',.0002,Q,1)
    for j in range(1,8):
        box(p+u*d*(j/8-.5)-w*.01,(.00076,h+.003,.014),'smoke',.00025,Q,1)
    for i in range(7):
        box(p-w*(.025+i*.0032)-v*(h/2+.013),(d,.005,.00165),'seat',.0005,Q,1)
    flush()
    l=bpy.data.lights.new('RACK_LAMP_'+name,'AREA')
    l.shape='RECTANGLE';l.size=d;l.size_y=h;l.color=color;l.energy=W
    l.cycles.max_bounces=1
    ob=create('LAMP_'+name,l,p);ob.rotation_euler=basis(u,-v,-w).to_euler()
def lighting():
    lamp('Recorder',(-.487,-1.165,.436),(-.455,-1.277,-.09),(.222,.028),(1,.48,.21),W_CREW,'crew')
    lamp('Reading',(-.46,-.465,-.172),base.BOOK,(.122,.022),(.94,.879,.724),W_DESK,'paper',True)
    assembly('Shoes')
    box((-.495,-1.29,.497),(.26,.288,.043),'seat',.005)
    box((-.637,-.493,-.181),(.307,.049,.045),'smoke',.006)
    box((-.780,-.493,-.181),(.051,.087,.076),'seat',.005)
    for j in [.513,.74]:
        rod((-j,-.493,-.214),(-j,-.493,-.148),.028,'case',28)
        cap((-j,-.493,-.148),U,.008)
    tube([(-.743,-.491,-.21),(-.693,-.52,-.212),(-.558,-.526,-.212),
          (-.524,-.517,-.212),(-.501,-.50,-.231),(-.482,-.468,-.239)],.005,'seal')
    flush()


def build():
    global C,BOXES,M,rng
    C=bpy.data.collections.new('RACK');bpy.context.scene.collection.children.link(C)
    BOXES={};M={};rng=random.Random(SEED)
    materials()
    write_lights()
    bulkhead()
    for s in SIDES:
        recorders(s)
        for b in SIDES:locker(s,b);handhold(s,b)
        utility(s);loom(s);rail(s)
    link_pair()
    spare_loop()
    parked()
    lighting()
