"""The north entrance. Metres. X coordinates in elevations measured from opening centre.
The leaf face is at FACE, negative Y is outdoors. Groups batch by assembly and bevel.
For changes to the light, see fixture(), diffuser() and shade(). POWER_KEYS are exact
at the survey times. Other samples have a little ballast ripple. The glass and arc
materials share the lamp timing. The step snow, tape, tag and water all bake in build().
Finish creates packed linear colour and roughness / metal / height maps with numpy.
"""
import math, random
from math import sin,cos,pi,tau,exp,sqrt
import bpy, base, numpy as np
from mathutils import Vector, Euler
from craft import principled

SEED=171036
LAMP_POWER=72.
LAMP_COLOR=(1.,.35,.075)
RIB_COUNT=48
CAGE_COUNT=11
LINK_COUNT=13
GRATE_COUNT=23
CROSS_COUNT=5
HINGES=(.424,1.016,1.831,2.183)
XC=base.DOOR_CENTER
WIDTH=base.DOOR_X[1]-base.DOOR_X[0]
EDGE=WIDTH/2-.062
HEAD=base.DOOR_Z[1]
FLOOR=base.FLOOR
FACE=base.FRONT-.040
KICK=FACE-.006
TOP=base.STEP_TOP
ZAX=(0,0,1)
OUT=(0,-1,0)
XAX=(1,0,0)
P='DOOR_'
SX=(base.STEP_X[1]-base.STEP_X[0])/2
FR=base.STEP_Y[0]
GR=.517
GY0=FR+.094
GY1=-.181
BENT=(3,8,14)
STEP_SCARS=((-SX+.007,.084,.041),(-.473,.067,.033),(-.165,.033,.021),(.225,.069,.037),(SX-.028,.104,.065))
TREADS=[(-.233,-.539,-.26),(.156,-.359,.31)]
RIDGE_GRID=(254,128)
MELTS=45
HEEL_LUGS=7
TEX_DENSITY=1024
DENTS=[(-.207,.734,.045,.013,-.84),(-.184,.712,.022,.012,-.58),
       (.163,.646,.032,.017,.31),(.017,.832,.024,.018,-.44),
       (-.479,1.267,.032,.011,.84),(.102,2.132,.025,.013,-.246),
       (-.12,.328,.058,.022,.43),(.225,.281,.036,.019,-.57),(.275,.487,.024,.013,.76)]
DRILL=[(-.365,1.731),(-.363,1.369),(.264,1.733),(.265,1.365)]
PAINT_BREAKS=44
KICK_MARKS=26
SALT_LINES=10
PRIMER=(.388,.199,.089,.68,.11,.453)
PRIMER2=(.517,.426,.244,.61,.05,.47)
RAW=(.354,.347,.29,.302,.67,.434)
RUST=(.137,.043,.012,.696,.24,.46)
GREASE=(.024,.02,.012,.205,.15,.514)
SALT=(.626,.587,.485,.726,.026,.53)
TAPE_N=17
TAPE_LENGTH=.173
TAPE_ROOT=(XC+.852,-.053,.894)
SEAL_STEPS=78
RILLS=((-.221,1.823,1.411,18),(.288,1.82,1.014,49),(-.434,2.12,1.911,8),
       (.098,1.237,.709,69),(-.314,.964,.555,36))

# Counts for finer secondary detail. Other hardware counts follow the arrays above.
SALT_SPECKS=967
STEP_SECTIONS=231
GRATE_TEETH=16
LAMP_DROPS=15
DOOR_BEADS=149
SHADE_SNOW=21
FLAKE_COUNTS=(164,94,69)
STEP_GRIT=404
EDGE_GRIT=328
ARMOUR=51

# Assembly and material utilities
def link(name,data=None):
    ob=bpy.data.objects.new(P+name,data)
    collection.objects.link(ob)
    return ob

def material(name,rgb,rough=.55,metal=0,grain=0,scale=26):
    m=bpy.data.materials.new(P+name)
    M[name]=m
    m.use_nodes=True
    p=principled(m)
    p.inputs['Base Color'].default_value=(*rgb,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    m.diffuse_color=(*rgb,1)
    if grain:
        nt=m.node_tree
        N=nt.nodes.new
        L=nt.links.new
        v=N('ShaderNodeTexCoord').outputs['Object']
        a=N('ShaderNodeTexNoise')
        a.inputs['Scale'].default_value=scale
        a.inputs['Detail'].default_value=4.
        a.inputs['Roughness'].default_value=.68
        L(v,a.inputs[0])
        r=N('ShaderNodeValToRGB')
        ramp=r.color_ramp
        for i,f in enumerate([.5-grain*.21,.5+grain*.21]):
            el=ramp.elements[i]
            el.position=.295+.41*i
            el.color=(*[min(.9,c*2*f) for c in rgb],1)
        L(a.outputs[0],r.inputs[0])
        L(r.outputs[0],p.inputs['Base Color'])
        s=N('ShaderNodeMapRange')
        s.inputs[1].default_value=.29
        s.inputs[2].default_value=.71
        s.inputs[3].default_value=max(.075,rough-.139*grain)
        s.inputs[4].default_value=min(.97,rough+.139*grain)
        L(a.outputs[0],s.inputs[0])
        L(s.outputs[0],p.inputs['Roughness'])
        t=N('ShaderNodeTexNoise')
        L(v,t.inputs[0])
        t.inputs['Scale'].default_value=scale*5
        t.inputs['Detail'].default_value=2
        b=N('ShaderNodeBump')
        b.inputs['Strength'].default_value=(.14 if metal>.15 or name=='jamb' else .295)*grain
        b.inputs['Distance'].default_value=.12/scale
        L(t.outputs[0],b.inputs['Height'])
        L(b.outputs[0],p.inputs['Normal'])
    return m

def palette():
    material('linseed',(.125,.155,.093),.45,.18,0.58,27)
    material('jamb',(.093,.114,.091),.4,.31,0.72,24)
    material('bitumen',(.021,.025,.024),.67,0,.65)
    material('groove',(.009,.011,.014),.64)
    material('iron',(.084,.085,.072),.39,.64,1.38)
    material('pewter',(.254,.288,.278),.33,.62,1.04)
    material('spangle',(.41,.42,.37),.32,.72,1.44,53)
    material('nickel',(.53,.52,.47),.245,.84,.78,53)
    material('oxide',(.189,.059,.019),.72,.18,1.7,46)
    material('burnt',(.086,.035,.018),.54,.39,1.45)
    material('varnish',(.17,.098,.042),.3,.48,1.13)
    material('brass',(.53,.292,.078),.26,.76,1.14)
    material('wetplate',(.211,.23,.20),.29,.66,1.55,14)
    material('kerb',(.232,.214,.184),.79,0,1.49,29)
    material('snow',base.SNOW_RGB,.69,0,.38,86)
    material('firn',base.CRUST_RGB,.48,0,.6,60)
    material('reflector',(.373,.341,.26),.346,.35,.69,47)
    material('enamel',(.041,.104,.092),.254,.26,1.17)
    material('chalk',(.688,.636,.492),.42,.18,.55)
    material('ivory',(.769,.713,.563),.48,0,.44)
    material('sign',(.028,.061,.083),.42,.16,.88)
    material('ink',(.012,.015,.019),.57)
    material('danger',(.55,.036,.018),.4,.12,.84)
    material('ochre',(.86,.51,.042),.42,.06,.77)

class Group:
    """Joined islands. Geometry in local metres about origin, independent material per face."""
    def __init__(self,name,bevel=0,origin=None):
        self.name=name
        self.b=bevel
        self.origin=origin or (XC,base.FRONT,0)
        self.v=[]; self.f=[]; self.mat=[]; self.smooth=[]; self.slots={}
    def faces(self,v,f,m,s=False):
        off=len(self.v)
        self.v.extend(v)
        mid=self.slots.setdefault(m,len(self.slots))
        for face in f:
            self.f.append(tuple(off+i for i in face))
            self.mat.append(mid)
            self.smooth.append(s)
    def done(self,parent=None):
        me=bpy.data.meshes.new(P+self.name)
        me.from_pydata(self.v,[],self.f)
        for k in self.slots: me.materials.append(M[k])
        me.polygons.foreach_set('material_index',self.mat)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        ob=link(self.name,me)
        ob.parent=parent
        ob.location=self.origin
        if self.b:
            b=ob.modifiers.new(P+'rolled edges','BEVEL')
            b.width=self.b
            b.segments=2 if self.b>.001 else 1
            b.limit_method='ANGLE'
            b.angle_limit=.67
            b.harden_normals=True
            b.use_clamp_overlap=False
        return ob
    def box(self,p,d,m,rot=None):
        a,b,c=(x/2 for x in d)
        vs=[(x,y,z) for z in (-c,c) for x,y in ((-a,-b),(a,-b),(a,b),(-a,b))]
        if rot:
            r=Euler(rot).to_matrix() if isinstance(rot,tuple) else rot
            vs=[r@Vector(q) for q in vs]
        self.faces([(x+p[0],y+p[1],z+p[2]) for x,y,z in vs],
                   [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)
    def span(self,a,b,w,h,m):
        a,b=Vector(a),Vector(b)
        self.box((a+b)/2,(w,h,(b-a).length),m,(b-a).to_track_quat('Z','Y'))
    def plate(self,xz,y,d,m):
        # outline CCW from outdoors, y is front
        n=len(xz)
        if sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(xz,xz[1:]+xz[:1]))<0: xz=xz[::-1]
        self.faces([(x,j,z) for j in (y,y+d) for x,z in xz],
            [tuple(range(n)),tuple(reversed(range(n,2*n)))]+[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)],m)
    def lathe(self,p,profile,m,n=20,axis=ZAX,smooth=True,ripple=0,phase=0):
        # profile from bottom to top (axial offset, radius)
        rot=Vector(axis).to_track_quat('Z','Y') if axis!=ZAX else None
        pts=[]
        for j,(z,r) in enumerate(profile):
            for i in range(n):
                a=i*tau/n+phase
                rr=r+ripple*(i%2) if r>.025 else r
                q=(rr*cos(a),rr*sin(a),z)
                if rot: q=rot@Vector(q)
                pts.append((p[0]+q[0],p[1]+q[1],p[2]+q[2]))
        off=len(self.v)
        self.faces(pts,[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
                        for j in range(len(profile)-1) for i in range(n)],m,smooth)
        for ring in [range(n-1,-1,-1),range(len(pts)-n,len(pts))]:
            self.f.append(tuple(off+k for k in ring))
            self.mat.append(self.slots[m]); self.smooth.append(False)
    def cyl(self,p,r,d,m,n=16,axis=ZAX):
        self.lathe(p,[(-d*.5,r),(d*.5,r)],m,n,axis,n>=10)
    def pipe(self,path,r,m,n=9,loop=False):
        path=list(map(Vector,path))
        pts=[]; u=None
        for i,p in enumerate(path):
            tangent=(path[(i+1)%len(path)]-path[i-1] if loop else
                    path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
            if u is None: u=tangent.orthogonal().normalized()
            v=tangent.cross(u).normalized();u=v.cross(tangent)
            for j in range(n):
                a=tau*j/n
                pts.append(p+(u*cos(a)+v*sin(a))*r)
        self.faces(pts,[(i*n+j,i*n+(j+1)%n,((i+1)*n+(j+1)%n)%len(pts),((i+1)*n+j)%len(pts))
                        for i in range(len(path)-int(not loop)) for j in range(n)],m,True)
    def ring(self,p,r,t,m,n=36,axis=ZAX):
        rot=Vector(axis).to_track_quat('Z','Y')
        self.pipe([Vector(p)+rot@Vector((r*cos(tau*j/n),r*sin(tau*j/n),0)) for j in range(n)],t,m,7,True)

# Practical light and enamel fixture
def animated(block,key,amount,seq):
    for f,k in seq:
        setattr(block,key,amount*k)
        block.keyframe_insert(data_path=key,frame=f)
    owner=block.id_data
    owner.animation_data.action.name=P+owner.name+'_power'
    for fc in owner.animation_data.action.fcurves:
        for p in fc.keyframe_points: p.interpolation='LINEAR'


def diffuser(g):
    """Pressed linear prisms. Give each flute a narrow dark return, subtle edge soot
    and a hot milk-glass centre, while letting the actual arc show through the lens."""
    m=M['EMIT_glass']
    nt=m.node_tree
    N=nt.nodes.new
    L=nt.links.new
    p=principled(m)
    p.inputs['Base Color'].default_value=(.082,.06,.045,1)
    p.inputs['Transmission Weight'].default_value=.185
    p.inputs['IOR'].default_value=1.494
    p.inputs['Roughness'].default_value=.27
    p.inputs['Coat Weight'].default_value=.35
    attr=N('ShaderNodeVertexColor')
    attr.layer_name=P+'amber glass'
    fall=N('ShaderNodeLayerWeight')
    fall.inputs[0].default_value=.36
    ramp=N('ShaderNodeValToRGB')
    a,b=ramp.color_ramp.elements
    a.position=.06;a.color=(1.,.96,.84,1.)
    b.position=.91;b.color=(.41,.27,.085,1.)
    L(fall.outputs['Facing'],ramp.inputs[0])
    tint=N('ShaderNodeMixRGB')
    tint.blend_type='MULTIPLY';tint.inputs[0].default_value=1.
    L(attr.outputs[0],tint.inputs[1]);L(ramp.outputs[0],tint.inputs[2])
    L(tint.outputs[0],p.inputs['Emission Color'])
    # Rounded return by the top band, seam around base, flute fading into the heel.
    n=RIB_COUNT*3
    profile=[(-.098,.014),(-.097,.038),(-.094,.059),(-.088,.073),(-.079,.084),
             (-.065,.093),(-.053,.096),(-.049,.096),(-.047,.097),(-.045,.096),
             (-.042,.095),(-.026,.096),(.001,.097),(.019,.098),(.022,.101),
             (.024,.101),(.026,.099),(.036,.097)]
    pts=[];cols=[]
    for j,(h,r) in enumerate(profile):
        amp=max(.04,min(1.,(h+.094)*26,(.029-h)*116))
        for i in range(n):
            a=(i+.13*sin(i*tau/n*3))*tau/n
            radius=r+amp*(.0018,.004,.0002)[i%3]
            pts.append((radius*cos(a),radius*sin(a),h))
            fac=1.-amp*(.04,.06,.55)[i%3]
            fac*=.87+.13*sin(i*2.928+.28*j)
            if j in [0,1,3,7,9,13,16]:fac*=.58
            cols.append((fac,fac*(.41+.09*sin(j*.16)),fac*(.075+.067*sin(j*.16)),1))
    sides=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
             for j in range(len(profile)-1) for i in range(n)]
    g.faces(pts,[tuple(range(n-1,-1,-1))]+sides,'EMIT_glass',False)
    ob=g.done()
    ob.visible_shadow=False
    cv=ob.data.color_attributes.new(name=P+'amber glass',type='FLOAT_COLOR',domain='POINT')
    cv.data.foreach_set('color',np.array([(1.,.5,.1,1)]*(len(g.v)-len(cols))+cols,dtype=np.float32).ravel())

def shade(g):
    """Two joined surfaces, including the recessed spun reflector."""
    n=72
    sections=[(.044,.218),(.05,.218),(.055,.211),(.06,.193),(.077,.163),(.091,.144),
              (.094,.141),(.096,.143),(.099,.14),(.115,.104),(.121,.097),(.127,.09),
              (.144,.085),(.151,.082),(.158,.076),(.161,.059),(.161,.043)]
    liner=[(.125,.056),(.112,.092),(.106,.098),(.09,.129),(.087,.13),(.083,.137),
           (.07,.154),(.056,.186),(.049,.194),(.045,.207),(.044,.218)]
    for profile,m in [(sections,'enamel'),(liner,'reflector')]:
        vs=[(r*cos(i*tau/n),r*sin(i*tau/n),h) for h,r in profile for i in range(n)]
        g.faces(vs,[(i+n*j,(i+1)%n+n*j,(i+1)%n+n*(j+1),i+n*(j+1))
                    for j in range(len(profile)-1) for i in range(n)],m,True)
    # ceramic lampholder, adjustable collar and wire clips holding the glass
    g.lathe((0,0,0),[(.027,.11),(.033,.111),(.037,.112),(.051,.111),(.058,.097),(.101,.078),(.13,.064)],'iron',48)
    g.ring((0,0,.045),.219,.0043,'enamel',64)
    g.ring((0,0,.041),.218,.0022,'pewter',64)
    g.ring((0,0,.031),.113,.0043,'pewter',48)
    g.ring((0,0,.05),.112,.004,'burnt',48)
    g.ring((0,0,.093),.142,.0022,'jamb',64)
    for j in range(6):
        t=j*tau/6-.334
        x,y=cos(t),sin(t)
        g.box((x*.117,y*.117,.038),(.016,.022,.032),'iron',(0,0,t))
        g.cyl((x*.117,y*.117,.021),.008,.008,'brass' if j in (1,5) else 'pewter',6)
        g.cyl((x*.126,y*.126,.037),.005,.007,'nickel',6,(x,y,0))
    # Small broken enamel areas and rust showing along the rolled lip
    rng=random.Random(SEED+371)
    for j in range(28):
        t=rng.uniform(2.27,6.39)
        y=rng.uniform(.039,.047)
        a=rng.uniform(.004,.039)
        g.pipe([(.22*cos(t+a*i),.22*sin(t+a*i),y+.0009*sin(j*i)) for i in range(3)],
               rng.uniform(.0013,.0032),'oxide' if j%2 else 'iron',6)

def fixture():
    x,y,z=base.LAMP
    t=np.arange(1,121)
    pulse=np.interp(t,*zip(*base.POWER_KEYS))
    rng=random.Random(SEED)
    seq=[(int(f),float(k)*(1. if f in dict(base.POWER_KEYS) else
            1.+.024*sin(f*2.64)+.015*sin(f*1.84)+rng.uniform(-.012,.012))) for f,k in zip(t,pulse)]
    ld=bpy.data.lights.new(P+'LAMP_Sodium','POINT')
    ob=link('LAMP_Sodium',ld)
    ob.location=(x,y,z-.113)
    ld.shadow_soft_size=.14
    ld.color=LAMP_COLOR
    animated(ld,'energy',LAMP_POWER,seq)
    for name,c,w in [('arc',(1.,.59,.176),12.),('glass',(1.,.409,.077),8.8)]:
        em=material('EMIT_'+name,(.83,.545,.271),.24)
        em.cycles.emission_sampling='NONE'
        pn=principled(em)
        pn.inputs['Emission Color'].default_value=(*c,1.)
        animated(pn.inputs['Emission Strength'],'default_value',w,seq)
    g=Group('globe',origin=base.LAMP)
    g.lathe((0,0,0),[(-.085,.016),(-.08,.038),(-.046,.05),(.07,.049),(.09,.035)],'EMIT_arc',24)
    diffuser(g)
    g=Group('spun hood',origin=base.LAMP)
    shade(g)
    g.lathe((0,0,.16),[(-.012,.053),(.018,.051),(.021,.032),(.05,.03)],'pewter',32)
    for h,r in [(.178,.05),(.203,.031),(.115,.098)]:g.ring((0,0,h),r,.004,'iron')
    g.pipe([(0,0,.187),(0,0,.204),(0,.008,.213),(0,.019,.219),(0,.032,.221),(0,.328,.221),(0,.346,.21),(0,.356,.19),(0,.356,.073)],.018,'iron',16)
    g.cyl((0,.366,.08),.033,.076,'pewter')
    g.done()
    g=Group('safety guard',origin=base.LAMP)
    for j in range(CAGE_COUNT):
        a=j*tau/CAGE_COUNT+.24
        g.pipe([(r*cos(a),r*sin(a),h) for r,h in ((.114,.043),(.115,-.042),(.108,-.073),(.086,-.097),(.049,-.115),(.018,-.119))],.0038,'iron',8)
    for h,r in [(.016,.115),(-.054,.114),(-.104,.078)]:g.ring((0,0,h),r,.004,'iron')
    g.cyl((0,0,-.119),.026,.012,'iron',24)
    g.cyl((0,0,-.128),.012,.01,'pewter',6)
    g.done().rotation_euler=(.038,.046,0)
    g=Group('ballast',.005,base.LAMP)
    g.box((0,-y-.035,.065),(.194,.087,.224),'jamb')
    g.box((0,-y-.085,.065),(.205,.024,.23),'pewter')
    g.done()

# Envelope, threshold, hinges and lock
def door():
    material('frame steel',(.103,.131,.103),.418,.31)
    g=Group('leaf',.004)
    g.box((0,FACE+.05,(FLOOR+.034+HEAD-.062)/2),(EDGE*2,.10,HEAD-.062-FLOOR-.034),'linseed')
    g.done()
    g=Group('returns',.0024)
    for s in (-1,1):
        g.box((s*(EDGE+.04),.092,(HEAD+FLOOR)/2),(.07,.25,HEAD-FLOOR+.01),'frame steel')
        g.box((s*(EDGE+.068),-.035,(HEAD+FLOOR)/2),(.11,.057,HEAD-FLOOR),'frame steel')
        g.box((s*(EDGE+.119),-.016,(HEAD+FLOOR)/2),(.025,.04,HEAD-FLOOR),'iron')
        g.box((s*EDGE,.041,(HEAD+FLOOR)/2),(.038,.146,HEAD-FLOOR),'bitumen')
    g.box((0,.089,HEAD-.016),(1.21,.254,.066),'bitumen')
    g.box((0,-.033,HEAD+.007),(1.32,.065,.11),'frame steel')
    g.box((0,-.051,HEAD+.059),(1.35,.112,.014),'pewter')
    g.box((0,.056,FLOOR-.002),(1.21,.25,.046),'pewter')
    g.box((0,.017,FLOOR+.019),(1.12,.077,.03),'bitumen')
    g.done()
    g=Group('toe plate',.0017)
    g.box((0,KICK+.003,FLOOR+.22),(1.015,.006,.325),'wetplate')
    g.done()


def fastener(g,x,y,z,r=.008,m='pewter',slot=True):
    """Shank passes through its washer into the metal at y."""
    global boltcount
    boltcount+=1
    angle=R.random()*pi
    g.cyl((x,y-r*.12,z),r*1.38,r*.31,'burnt' if boltcount%11==0 else 'iron',12,OUT)
    g.lathe((x,y,z),[(r*.23,r),(r*.67,r),(r*.855,r*.79)],m,10 if slot else 6,OUT,False,phase=angle)
    if slot:
        g.box((x,y-.871*r,z),(r*1.42,.00045,r*.23),'groove',(0,angle,0))
        if boltcount%4==0: g.box((x,y-.881*r,z),(r*1.15,.00044,r*.226),'groove',(0,angle+pi/2,0))

def trim():
    g=Group('jamb reinforcement',.00084)
    h=HEAD-FLOOR
    for s in (-1,1):
        for u,w,d,k in [(.004,.009,-.04,'groove'),(.011,.006,-.051,'bitumen'),(.019,.009,-.063,'iron'),
                        (.098,.009,-.064,'jamb'),(.119,.008,-.036,'bitumen')]:
            g.box((s*(EDGE+u),d+.005,FLOOR+h/2-.026),(w,.01,h-.052),k)
        g.box((s*(EDGE-.011),FACE,FLOOR+h/2-.015),(.013,.006,h-.108),'jamb')
        g.box((s*(EDGE+.068),-.065,FLOOR+.096),(.116,.006,.195),'pewter')
        g.box((s*(EDGE+.073),-.066,HEAD-.068),(.098,.006,.044),'jamb')
    g.box((0,-.053,HEAD-.051),(EDGE*2+.025,.016,.01),'bitumen')
    g.box((0,-.058,HEAD+.041),(1.32,.016,.011),'iron')
    g.box((0,-.094,HEAD+.056),(1.344,.027,.012),'iron')
    g.box((0,-.035,FLOOR+.033),(1.106,.038,.012),'groove')
    g.box((0,-.049,FLOOR+.043),(1.066,.022,.016),'pewter')
    g.box((0,-.101,FLOOR-.011),(1.23,.071,.016),'spangle',(.156,0,0))
    for i in range(4):
        g.box((0,-.083+i*-.013,FLOOR+.001-i*.002),(1.213,.006,.006),'iron')
    g.done()
    g=Group('threshold knurling and anchors')
    for s in (-1,1):
        for z in [.198,.32,.644,.913,1.302,1.673,2.035,2.355,2.455]:
            fastener(g,s*(EDGE+.079),-.064-(.004 if z<.33 else .002 if z==2.355 else 0),z,.009,'nickel' if z<.33 else 'iron',False)
        for x in (.098,.341,.507): fastener(g,s*x,-.064,HEAD-.013,.007,'pewter')
        for z in (.25,.346,.446,.54):
            fastener(g,s*.494,KICK,z,.006,'nickel')
    for x in [-.326,-.157,.015,.178,.326]:
        for z in (.25,.539):fastener(g,x,KICK,z,.0058,'pewter')
    g.done()

def strap_hinges():
    g=Group('forged straps',.0023)
    bolts=Group('hinge coach bolts')
    pins=Group('greased pivots')
    for i,h in enumerate(HINGES):
        x=-.547
        # Offset frame leaf, broad shoulder and drawn strap with clipped end.
        k='pewter' if i==1 else 'iron'
        g.box((x-.046,-.071,h),(.089,.021,.158),k)
        g.box((x+.031,-.063,h),(.043,.047,.126),k)
        tip=(.221,.252,.224,.254)[i]
        pts=[(.024,.068),(.089,.068),(.107,.053),(tip-.014,.029),(tip,.015)]
        g.plate([(x+dx,h+dz) for dx,dz in pts+[(dx,-dz) for dx,dz in pts[::-1]]],-.067,.028,k)
        g.plate([(x+dx,h+dz) for dx,dz in ((.073,.026),(tip-.053,.011),(tip-.041,.0),(tip-.053,-.011),(.073,-.026))],-.074,.009,k)
        for j in range(3):
            pins.lathe((x,-.087,h+.056*(j-1)),[(-.027,.017),(-.025,.021),(.023,.021),(.027,.018)],k,20)
        for j in (-1,1):
            pins.cyl((x,-.087,h+.028*j),.0213,.004,'brass',20)
            pins.lathe((x,-.087,h+.086*j),[(-.004,.016),(.004,.016),(.007,.01)],'nickel',16)
            fastener(bolts,x-.063,-.081,h+.048*j,.012,'oxide' if i==0 and j==1 else 'spangle',False)
            odd=i in (0,2) and j<0
            fastener(bolts,x+.064,-.068,h+.041*j,.011 if not odd else .013,'nickel' if odd else 'pewter',odd)
        fastener(bolts,x+tip-.023,-.068,h,.009 if i!=1 else .011,'brass' if i==1 else 'spangle',i==1)
        pins.cyl((x,-.087,h),.012,.18,'iron')
        pins.cyl((x,-.083,h+.092),.0064,.012,'brass',6)
    for b in [g,bolts,pins]:b.done()

def closer():
    g=Group('hydraulic closer casting',.003)
    g.box((-.062,-.057,2.281),(.358,.039,.115),'iron')
    g.box((-.065,-.092,2.28),(.316,.057,.105),'jamb')
    g.box((.233,-.08,2.443),(.125,.045,.054),'iron')
    g.done()
    g=Group('closer spring piston')
    g.lathe((-.078,-.115,2.281),[(-.158,.031),(-.143,.039),(.157,.039),(.166,.035)],'pewter',30,XAX)
    for i in range(3):
        g.cyl((-.21+.009*i,-.115,2.281),.04,.004,'iron',24,XAX)
    g.cyl((-.15,-.113,2.292),.048,.149,'iron',24)
    g.cyl((-.15,-.113,2.362),.029,.038,'spangle',16)
    g.cyl((-.15,-.113,2.38),.018,.043,'burnt',6)
    for x in (-.218,.094):
        for z in (2.24,2.324):fastener(g,x,-.121,z,.006,'spangle')
    for x in (.193,.273):fastener(g,x,-.105,2.443,.007)
    a,b,c=(-.15,-.113,2.386),(.074,-.289,2.396),(.225,-.111,2.424)
    for v in [a,b,c]:
        g.cyl(v,.023,.027,'iron')
        g.cyl((v[0],v[1],v[2]+.007),.012,.033,'nickel',6)
    g.pipe([b,c],.009,'nickel')
    g.pipe([Vector(b).lerp(Vector(c),.316),c],.014,'iron')
    for t in (.28,.67,.76):
        g.cyl(Vector(b).lerp(Vector(c),t),.017,.016,'spangle',6,Vector(c)-Vector(b))
    g.done()
    g=Group('closer crank',.003)
    g.span(a,b,.031,.014,'iron')
    g.box((.225,-.11,2.445),(.055,.057,.021),'pewter')
    g.done()

def locks():
    g=Group('break-in patch',.0013)
    g.plate([(.30,.916),(.509,.916),(.521,.93),(.521,1.36),(.318,1.36),(.30,1.339)],-.048,.009,'pewter')
    g.box((.423,-.052,1.132),(.117,.017,.34),'iron')
    g.box((.424,-.062,1.132),(.103,.012,.32),'spangle')
    g.done()
    g=Group('euro cylinder')
    for x in (.318,.499):
        for h in (.938,1.09,1.215,1.335):fastener(g,x,-.048,h,.0078,'iron' if h!=1.215 else 'spangle',False)
    for h in (1.,1.26):
        for x in (.39,.457):fastener(g,x,-.068,h,.0066,'pewter')
    g.cyl((.424,-.073,1.07),.041,.017,'bitumen',28,OUT)
    g.lathe((.424,-.078,1.07),[(-.006,.038),(.006,.038),(.012,.033),(.013,.028)],'nickel',32,OUT)
    g.cyl((.424,-.09,1.07),.022,.008,'brass',20,OUT)
    g.box((.424,-.094,1.071),(.006,.002,.027),'groove',(0,-.07,0))
    g.box((.426,-.094,1.065),(.006,.002,.007),'groove')
    g.lathe((.424,-.078,1.197),[(-.01,.042),(.002,.042),(.008,.037),(.015,.025),(.054,.023),(.058,.018)],'nickel',28,OUT)
    for t in (.011,.048):g.ring((.424,-.078-t,1.197),.027 if t<.02 else .023,.0025,'iron',24,OUT)
    g.pipe([(.424,-.126,1.197),(.424,-.145,1.197),(.421,-.155,1.197),(.414,-.163,1.196),
            (.398,-.167,1.195),(.242,-.165,1.186),(.221,-.16,1.183),(.212,-.144,1.183),(.212,-.122,1.182)],.016,'nickel',18)
    g.cyl((.212,-.122,1.182),.016,.005,'pewter',16,OUT)
    g.lathe((.306,-.166,1.189),[(-.072,.016),(-.066,.021),(-.027,.022),(.06,.02),(.074,.016)],'bitumen',24,(1,-.015,.055))
    for i in range(10):
        x=.243+.013*i
        g.ring((x,-.166,1.189+(x-.306)*.054),.021,.0016,'iron',16,XAX)
    g.done()

def padlock():
    g=Group('folding hasp',.00145)
    z=1.455
    g.box((.379,-.052,z),(.098,.024,.118),'iron')
    g.box((.59,-.077,z),(.078,.029,.121),'pewter')
    g.box((.484,-.08,z),(.20,.023,.082),'iron')
    g.box((.508,-.095,z),(.172,.012,.069),'pewter')
    g.box((.575,-.102,z),(.039,.008,.047),'groove')
    g.box((.576,-.132,z),(.017,.067,.015),'iron')
    g.box((.564,-.153,z-.082),(.079,.043,.077),'brass',(0,.106,.081))
    g.box((.564,-.153,z-.111),(.082,.045,.021),'bitumen',(0,.106,.081))
    g.done()
    g=Group('shackle and eye')
    for x,y in [(.35,-.064),(.612,-.091)]:
        for dz in (-.037,.037):fastener(g,x,y,z+dz,.009,'spangle',False)
    for i in (-1,0,1):g.cyl((.408,-.085,z+.035*i),.016,.033,'iron' if i else 'spangle',16)
    g.pipe([(.547,-.152,z-.057),(.547,-.152,z-.008)]+[(.57+.023*cos(i*pi/10),-.152,z-.008+.023*sin(i*pi/10)) for i in range(10,-1,-1)]+[(.593,-.152,z-.065)],.007,'nickel',12)
    g.cyl((.565,-.174,z-.071),.018,.005,'varnish',18,OUT)
    g.cyl((.565,-.177,z-.071),.012,.002,'brass',16,OUT)
    g.done()

def tag():
    """Tether to handle return. Pendulum from the top, secondary twist at eye."""
    g=Group('lanyard',origin=(XC+.224,-.151,1.188))
    g.ring((0,0,0),.024,.0028,'pewter',20,OUT)
    for i in range(LINK_COUNT):
        a=.31+i*pi/2+.07*sin(i*5)
        g.pipe([(.005*cos(t)*cos(a),.005*cos(t)*sin(a),-.025-.011*i+.009*sin(t)) for t in np.arange(14)*tau/14],.00178,'nickel',6,True)
    chain=g.done()
    g=Group('service ticket',.00057,(0,0,-.166))
    g.plate([(-.057,-.163),(.056,-.163),(.056,-.013),(.031,.014),(-.034,.014),(-.057,-.015)],-.0015,.003,'ochre')
    g.box((0,-.0025,-.042),(.109,.002,.042),'danger')
    g.box((-.001,-.0026,-.105),(.096,.002,.063),'chalk')
    g.box((0,-.0024,-.149),(.093,.002,.005),'ink')
    ticket=g.done(chain)
    g=Group('ticket eye',origin=(0,0,0))
    g.cyl((0,-.002,0),.0085,.003,'groove',16,OUT)
    g.ring((0,-.002,0),.009,.0027,'brass',20,OUT)
    for i in range(3):g.box((-.001,-.0037,-.087-i*.018),(.089,.0006,.0016),'ink')
    g.done(ticket)
    label('TEST',0,-.004,-.042,.083,.021,'ivory',ticket)
    label('DC  48',-.004,-.0044,-.098,.072,.014,'sign',ticket,tilt=-.07)
    label('12 / 04',.002,-.0044,-.118,.056,.011,'sign',ticket,tilt=.044)
    # At construction time only, test a grid on the card against the door, armour
    # and projecting barrel. Solve the chain pitch for a glancing contact on a gust.
    # All the farm sees is ordinary Euler keys for two articulated rigid bodies.
    sample=[Vector((.056*i/3,.0015,.012-.175*j/8)) for i in range(-3,4) for j in range(9)]
    recoil=0.
    for f in range(1,121):
        gust=sum(amp*exp(-((f-peak)/7.1)**2) for peak,amp in zip(base.GUSTS,(.74,1.,.83)))
        sway=.132+.066*sin(.295*f+.23)+.057*sin(.553*f)+gust*(.505+.073*sin(.613*f))
        slap=.103+.069*sin(f*.481)+.107*gust+.027*cos(f*.746)-recoil
        recoil*=.43
        twist=.093*sin(f*.45)+.218*gust*sin(f*.467)
        ticket.rotation_euler=(.022+sin(f*.506-.82)*.076,-.081*sin(.402*f+1)-.217*gust,
                               (.26+.611*gust)*sin(f*.409+.91)+.14*cos(.59*f))
        t=ticket.rotation_euler.to_matrix()
        points=[t@v+ticket.location for v in sample]
        def touches(pitch):
            r=Euler((pitch,-sway,twist)).to_matrix()
            for v in points:
                x,y,z=r@v+chain.location
                x-=XC
                # Ramp the surface up before reaching each hard edge, to avoid catching.
                slab=max(0.,min(1.,(x-.21)*14.))
                step=max(0.,min(1.,(z-.856)*20.))
                key=max(0.,min(1.,(.104-math.hypot(x-.424,z-1.07))*20.))
                if y>FACE-.003-.029*slab*step-.029*key:return True
            return False
        if touches(slap):
            lo,hi=-.21,slap
            for k in range(10):
                mid=(lo+hi)/2
                if touches(mid):hi=mid
                else:lo=mid
            recoil=min(.046,(slap-lo)*.35)
            slap=lo
        chain.rotation_euler=(slap,-sway,twist)
        for ob in (chain,ticket):ob.keyframe_insert(data_path='rotation_euler',frame=f)
    for ob in (chain,ticket):ob.animation_data.action.name=ob.name+'_gust'


# Enamel signs and annual inspections
def enamel_flaws(parent,w,h,face,seed,num,light=False):
    """Flakes follow the turned edge, exposed metal at screw holes, isolated stone pits."""
    rng=random.Random(SEED+seed)
    g=Group('spalled sign face',origin=(0,0,0))
    def scar(x,z,y,a,b,m):
        n=rng.randrange(6,12)
        points=[]
        for i in range(n):
            r=rng.uniform(.54,1.24)
            points.append((x+a*cos(tau*i/n)*r,y,z+b*sin(tau*i/n)*r))
        g.faces(points,[tuple(range(n))],m)
    for i in range(num):
        x=rng.uniform(-.463,.463)*w
        z=rng.uniform(-.417,.418)*h
        a=rng.uniform(.0012,.0071)
        b=rng.uniform(.0011,.0052)
        if i%3==0:
            x=rng.choice([-1,1])*(w*.5-rng.uniform(.004,.017))
            a*=.78;b*=1.24
        elif i%3==1:
            z=rng.choice([-1,1])*(h*.5-rng.uniform(.004,.014))
            a*=1.36;b*=.84
        else:
            a*=.48;b*=.43
        m=rng.choice(['burnt','oxide','varnish']) if light else rng.choice(['burnt','oxide','pewter','iron'])
        y=face-i*.000002
        scar(x,z,y,a,b,m)
        if a>.003:
            scar(x,z,y-.00018,a*.59,b*.55,rng.choice(['iron','pewter','burnt']))
    for i in range(6):
        x=rng.uniform(-w*.36,w*.36);z=rng.uniform(-h*.33,h*.33)
        a=rng.uniform(.005,.022);b=rng.uniform(.001,.008)
        g.faces([(x-a,face,z-b),(x,face,z+.0006),(x+a,face,z+b),
                 (x+.003,face,z-.0009)],[(0,1,2),(0,2,3)],'pewter' if not light else 'varnish')
    g.done(parent)

def site_pigment():
    a=Finish('station blue',-.338,.338,-.131,.131,SEED+439,1560)
    a.base((.024,.061,.092,.338,.12,.5),1+.38*a.patch+.23*a.tooth+.19*a.rain,
           .15*a.patch+.15*a.rain,.018*a.tooth+.014*a.patch)
    edge=np.maximum(abs(a.x)-.311,abs(a.z)-.099)
    a.wash(clamp(edge*41+.58*a.tooth+.7*a.patch+.54*a.rain),(.171,.107,.054,.56))
    a.wash(clamp(edge*41-.39+.9*a.tooth+.41*a.patch+.25*a.dust),RUST)
    for x in [-.31,.31]:
        for h in [-.085,.085]:
            a.run(x,h,.027,.146,RUST,.96)
            a.spot(x,h,.018,.02,.26,RUST,.69,.77)
    a.export(.002)

def label(body,x,y,z,width,height,m,parent=None,tilt=0,bold=.008,tracking=1.05):
    """Use Blender's built-in lettering. Fit to the ink box after one depsgraph update."""
    cv=bpy.data.curves.new(P+'type '+body,'FONT')
    cv.body=body
    cv.align_x='CENTER';cv.align_y='CENTER'
    cv.size=1
    cv.space_character=tracking
    cv.offset=bold
    cv.resolution_u=4
    cv.materials.append(M[m])
    ob=link('type '+body,cv)
    ob.parent=parent
    ob.location=(x+(XC if parent is None else 0),y,z)
    ob.rotation_euler=(pi*.5,tilt,0)
    lettering.append((ob,width,height))

def fit_lettering():
    bpy.context.view_layer.update()
    for ob,w,h in lettering:
        lo,hi=Vector(ob.bound_box[0]),Vector(ob.bound_box[6])
        ob.scale=(w/max(.01,hi.x-lo.x),h/max(.01,hi.y-lo.y),1.)
        ob.location-=ob.rotation_euler.to_matrix()@Vector(((lo.x+hi.x)*.5*ob.scale.x,(lo.y+hi.y)*.5*ob.scale.y,0))
        ob.data.extrude=.00014

def clipped(x,z,w,h,c=.012):
    return [(x+a*q,z+b*r) for a,b in ((1,1),(-1,1),(-1,-1),(1,-1))
            for q,r in ([(w/2,h/2-c),(w/2-c,h/2)] if a*b>0 else [(w/2-c,h/2),(w/2,h/2-c)])]

def border(g,w,h,y,t,m):
    for s in (-1,1):
        g.box((0,y,s*(h-t)*.5),(w,.0006,t),m)
        g.box((s*(w-t)*.5,y,0),(t,.0006,h-t*2),m)

def site_plate():
    material('station blue',(.028,.061,.083),.42,.16)
    origin=(XC+.078,FACE,1.944)
    g=Group('vitreous enamel site plate',.00135,origin)
    g.plate(clipped(0,0,.665,.244,.021),-.009,.012,'pewter')
    g.plate(clipped(0,0,.654,.233,.02),-.013,.005,'station blue')
    panel=g.done()
    panel.rotation_euler.y=-.016
    g=Group('inlaid register',origin=(0,0,0))
    border(g,.608,.195,-.0133,.004,'chalk')
    g.box((.203,-.0134,0),(.181,.001,.19),'ivory')
    g.box((-.095,-.0134,-.028),(.371,.001,.004),'chalk')
    for i in range(4):
        x=(-1 if i<2 else 1)*.313
        z=(-1 if i%2==0 else 1)*.085
        fastener(g,x,-.013,z,.007,'oxide' if i==0 else 'nickel')
    g.done(panel)
    label(base.SITE,-.096,-.0141,.033,.371,.07,'ivory',panel,bold=.021,tracking=1.087)
    # Hand-cut railway-style numerals, full flag on the one to avoid reading as a rule.
    g=Group('site '+base.SITE_NO+' overprint',origin=(0,0,0))
    g.plate([(.123,.043),(.151,.072),(.172,.072),(.172,-.069),(.145,-.069),
             (.145,.031),(.132,.02)],-.0146,.0011,'sign')
    g.plate([(.19,.072),(.282,.072),(.282,.05),(.232,-.069),
             (.202,-.069),(.253,.045),(.19,.045)],-.0146,.0011,'sign')
    g.done(panel)
    enamel_flaws(panel,.651,.231,-.015,17,FLAKE_COUNTS[0])
    site_pigment()
    label('RELAY STATION',-.095,-.0141,-.062,.353,.032,'chalk',panel,bold=.009,tracking=1.34)

def warnings():
    # Painted enamel, triangle in 3 overprinted passes.
    g=Group('voltage placard',.00096,(XC-.031,FACE,1.546))
    g.plate(clipped(0,0,.5,.224,.013),-.006,.008,'ivory')
    panel=g.done()
    panel.rotation_euler.y=.022
    g=Group('voltage pictogram',origin=(0,0,0))
    border(g,.482,.207,-.0063,.004,'ink')
    for s,y,k in [(1.,-.007,'ink'),(.84,-.0077,'ochre')]:
        g.plate([(-.126+x*s,z*s-.022) for x,z in [(-.107,-.058),(.106,-.058),(0,.117)]],y,.0009,k)
    g.plate([(-.126+x,z) for x,z in [(-.002,.046),(.022,.046),(-.005,.002),(.016,.008),
            (-.014,-.042),(-.004,-.04),(-.026,-.054),(-.028,-.026),(-.022,-.035),
            (-.009,-.007),(-.026,-.013)]],-.0083,.0008,'ink')
    g.box((.104,-.0066,.057),(.245,.001,.073),'danger')
    for x,z in [(-.223,-.087),(-.223,.086),(.221,.086),(.221,-.086)]:
        fastener(g,x,-.006,z,.0055,'varnish')
    g.done(panel)
    enamel_flaws(panel,.491,.216,-.00864,663,FLAKE_COUNTS[1],True)
    label('DANGER',.103,-.0079,.056,.204,.045,'ivory',panel,bold=.027)
    label('HIGH VOLTAGE',.099,-.0074,-.016,.207,.038,'ink',panel,bold=.023)
    label('ISOLATE FIRST',.097,-.0074,-.067,.165,.018,'ink',panel,bold=.01)
    g=Group('entry notice',.0008,(XC-.055,FACE,1.304))
    g.plate(clipped(0,0,.371,.132,.008),-.004,.005,'chalk')
    panel=g.done()
    panel.rotation_euler.y=-.034
    g=Group('notice border',origin=(0,0,0))
    border(g,.355,.119,-.0043,.003,'ink')
    for x in (-.17,.17):
        fastener(g,x,-.004,0,.005,'pewter')
    g.done(panel)
    enamel_flaws(panel,.364,.125,-.00511,818,FLAKE_COUNTS[2],True)
    label('KEEP LOCKED',0,-.0047,.019,.287,.036,'ink',panel,bold=.02,tracking=1.08)
    label('STAFF ACCESS ONLY',0,-.0047,-.027,.259,.021,'ink',panel,bold=.009,tracking=1.1)

def stickers():
    material('mint',(.12,.388,.29),.47,0,.78)
    jobs=[(-.201,1.153,.091,.047,.057,'mint','2024','ivory'),
          (-.092,1.148,.093,.046,-.031,'ochre','2025','ink'),
          (.392,1.752,.117,.076,-.103,'ivory','NS-17','sign'),
          (.369,.837,.138,.059,.024,'sign','DE-ICE','chalk')]
    for i,(x,z,w,h,a,m,txt,ink) in enumerate(jobs):
        g=Group('service sticker '+str(i),origin=(XC+x,FACE,z))
        w2=w/2;h2=h/2
        if i in [0,2]:
            g.plate([(-w2,-h2),(w2-.017,-h2),(w2,-h2+.021),(w2,h2),(-w2,h2)],-.001,.0014,m)
            g.faces([(w2-.018,-.001,-h2),(w2,-.001,-h2+.022),(w2-.014,-.009,-h2+.016),(w2-.022,-.007,-h2+.005)],[(0,1,2,3)],'firn')
        else:g.box((0,-.00042,0),(w,.0013,h),m)
        g.box((-.004,-.0013,h*.31),(w*.85,.0006,.004),ink)
        if i==2:
            for j in range(22):
                g.box((-.048+j*.0043,-.0014,-.021),(.0012+.001*(j%3),.0008,.014),ink)
        panel=g.done()
        panel.rotation_euler.y=a
        label(txt,-.003,-.0019,.003 if i==2 else -.003,w*.68,h*.36,ink,panel,bold=.012)

def signs():
    site_plate()
    warnings()
    stickers()


# Entry station and power
def saddle(g,x,z,vertical=False,rust=False):
    y=-.032
    k='oxide' if rust else 'spangle'
    def uv(u,v):return (x,v,z+u) if not vertical else (x+u,v,z)
    g.box((x,-.011,z),(.096,.025,.031) if vertical else (.031,.025,.096),'iron')
    for s in [-1,1]:
        g.box(uv(s*.032,-.026),(.031,.009,.024) if vertical else (.024,.009,.031),k)
        a,b,c=uv(s*.034,-.031)
        fastener(g,a,b,c,.006,'burnt' if rust else 'pewter')
    for j in range(-2,3):
        path=[uv(.020*cos(a),y-.020*sin(a)) for a in np.arange(11)*pi/10]
        path=[(a if vertical else a+j*.005,b,c if not vertical else c+j*.005) for a,b,c in path]
        g.pipe(path,.0032,k,6)

def gland(g,x,y,z,r=.021):
    g.lathe((x,y,z),[(-.041,r*.7),(-.034,r*.8),(-.019,r*.94),(.016,r),(.028,r*.85)],'iron')
    g.cyl((x,y,z+.012),r*1.19,.022,'spangle',8)
    for i in range(4):g.cyl((x,y,z-.016+i*.006),r*1.036,.0028,'pewter')

def conduit():
    z=base.LAMP[2]+.078
    g=Group('bonded trunk and control line')
    x=.847
    g.pipe([(.082,-.032,z),(x-.089,-.032,z)]+[(x-.085+.085*sin(t),-.032,z-.085+.085*cos(t)) for t in np.arange(1,11)*pi/20]+
           [(x,-.032,1.785),(x,-.035,1.761),(x,-.048,1.725),(x,-.05,1.635)],.0165,'pewter',16)
    g.pipe([(x,-.05,1.299),(x,-.05,1.122),(x,-.039,1.037),(x,-.032,.994),(x,-.032,.548),
            (x,-.03,.511),(x,-.02,.482),(x,.002,.469),(x,.026,.464)],.014,'iron',16)
    gland(g,x,-.05,1.694)
    gland(g,x,-.05,1.236)
    for h in [.932,.915,.904,.562]:
        g.cyl((x,-.032,h),.019,.008,'pewter')
    for u in (.105,.138,.153):
        g.cyl((u,-.032,z),.024,.018,'iron',8,XAX)
    for a in (.241,.504,.74):
        saddle(g,a,z,rust=a==.504)
    for h in (2.597,2.209,1.87,.991,.633):
        saddle(g,x,h,True,h==.633)
    g.done()
    g=Group('lamp case seals')
    for i in (-1,1):
        for j in (-1,1):
            fastener(g,.083*i,-.097,base.LAMP[2]+.065+.097*j,.008,'iron',False)
    for j in range(6):
        g.box((0,-.098,base.LAMP[2]-.016+j*.015),(.128,.008,.004),'iron')
    g.done()
    callbox()

def callbox():
    """Later retrofit, hard-wired intercom with a louvred capsule, winter PIN keys and call button."""
    x=.847
    z=1.456
    material('call station',(.091,.154,.189),.38,.27,.65)
    material('scarlet',(.515,.046,.013),.325,.08,.45)
    g=Group('door station box',.005)
    g.box((x,-.016,z),(.244,.046,.453),'iron')
    g.box((x,-.06,z),(.224,.082,.428),'call station')
    g.box((x,-.102,z),(.216,.015,.405),'bitumen')
    g.box((x,-.112,z),(.208,.018,.396),'pewter')
    g.box((x,-.124,z+.116),(.166,.011,.111),'groove')
    g.box((x-.022,-.125,z-.062),(.12,.011,.159),'bitumen')
    g.done()
    g=Group('operator hood',.0012)
    for s in [-1,1]:
        g.box((x+.118*s,-.099,z),(.005,.152,.436),'call station')
        g.box((x+.12*s,-.175,z),(.009,.011,.439),'pewter')
    g.box((x,-.105,z+.209),(.265,.192,.008),'call station',(.12,0,0))
    g.box((x,-.2,z+.192),(.265,.009,.023),'call station')
    for j in range(7):
        g.box((x,-.132,z+.073+j*.0144),(.157,.022,.006),'spangle',(.374,0,0))
    g.done()
    g=Group('vandal resistant fixings')
    for i in (-1,1):
        for j in (-1,1):fastener(g,x+.086*i,-.121,z+.181*j,.006,'nickel')
    for a,b in [(x+.061,z-.104),(x+.061,z-.032)]:
        g.cyl((a,-.128,b),.032,.02,'iron',24,OUT)
        g.ring((a,-.139,b),.025,.004,'nickel',20,OUT)
        g.lathe((a,-.141,b),[(-.006,.022),(.005,.022),(.009,.019)],'scarlet' if b<z-.07 else 'brass',20,OUT)
    for j in range(8):
        g.cyl((x+.06-.018*cos(j*pi/4),-.124,z+.014+.018*sin(j*pi/4)),.003,.009,'groove',8,OUT)
    g.box((x-.023,-.122,z+.029),(.107,.006,.032),'sign')
    g.box((x-.023,-.122,z-.168),(.103,.006,.023),'chalk')
    g.done()
    label('CALL',x+.061,-.123,z-.15,.049,.015,'ink',bold=.016)
    label('ACCESS',x-.023,-.126,z+.029,.091,.017,'ivory')
    label('CH  03',x-.023,-.126,z-.169,.067,.013,'ink')
    g=Group('pin keys',.0026)
    for i,n in enumerate('123456789*0#'):
        a=x-.022+(i%3-1)*.0375
        b=z-.006-(i//3)*.0375
        g.box((a,-.137,b),(.031,.023,.031),'spangle' if i in (1,4,6,9,10) else 'pewter')
        label(n,a,-.149,b,.008 if n=='1' else .013,.016,'ink',bold=.022)
    g.done()


# Landing and drain
def concrete():
    """Separate returns around a real steel drain pan. Break the nosing in broken facets."""
    material('spall',(.138,.119,.086),.82,0,1.39,48)
    material('cement',(.276,.27,.238),.745,0,1.6,91)
    g=Group('landing',.007)
    g.box((0,(FR+.012)/2,-.027),(2*SX-.002,.797,.209),'kerb')
    for s in (-1,1):
        g.box((s*(GR+SX)*.5,GY0*.5,.086),(SX-GR,-GY0+.008,.118),'kerb')
    g.box((0,GY1*.5,.086),(2*GR+.009,-GY1+.008,.118),'kerb')
    g.done()
    g=Group('damaged bullnose')
    rng=random.Random(SEED+112)
    n=STEP_SECTIONS
    sections=[]
    for j in range(n+1):
        x=-SX+2*SX*(j+(rng.uniform(-.31,.31) if j and j<n else 0))/n
        spall=max(d*max(0,1-abs(x-u)/r)**.67 for u,r,d in STEP_SCARS)*rng.uniform(.66,1.16)
        edge=max(0,(abs(x)-SX+.04))*.68
        a=.009+spall*.75+rng.random()*.005
        b=.008+spall+rng.random()*.009
        sections.append([(x,GY0+.009,TOP-.095),(x,FR+edge+.004,TOP-.095),(x,FR+edge,TOP-b),
                         (x,FR+edge+a*.435,TOP-b*rng.uniform(.21,.69)),(x,FR+edge+a,TOP),(x,GY0+.009,TOP)])
    for j in range(n):
        l,r=sections[j],sections[j+1]
        for i in range(6):
            k=(i+1)%6
            spall=l[2][2]<TOP-.019
            m=rng.choice(['spall','cement','kerb','kerb','kerb']) if spall and i in (2,3) else 'kerb'
            g.faces([l[i],r[i],r[k],l[k]],[(0,1,2),(0,2,3)],m)
    g.faces(sections[0],[(0,1,2,3,4,5)],'kerb')
    g.faces(sections[-1],[(5,4,3,2,1,0)],'kerb')
    g.done()

def entrance_grate():
    g=Group('drain channel',.0018)
    g.box((0,(GY0+GY1)/2,.083),(GR*2+.012,GY1-GY0+.01,.019),'groove')
    for s in (-1,1):
        g.box((s*(GR-.013),(GY0+GY1)/2,.122),(.032,GY1-GY0+.004,.046),'iron')
    for y in (GY0+.011,GY1-.011):
        g.box((0,y,.122),(GR*2-.055,.028,.046),'burnt' if y==GY0+.011 else 'iron')
    for i in range(CROSS_COUNT):
        y=GY0+.042+(GY1-GY0-.084)*i/(CROSS_COUNT-1)
        g.box((0,y,.115),(.99,.018,.039),'iron')
    g.done()
    g=Group('drain blades',.0014)
    ribs=Group('anti slip teeth')
    for i in range(GRATE_COUNT):
        x=(i-(GRATE_COUNT-1)*.5)*.043
        points=[]
        for j in range(5):
            t=j/4
            if i in BENT:
                dx=sin(pi*t)*{3:-.012,8:.023,14:-.019}[i]
                dz=-abs(dx)*.44
            else:dx=dz=0.
            points.append((x+dx,GY0+.023+t*(GY1-GY0-.046),TOP-.015+dz))
        mat='pewter' if i in (4,5,12,13,14,20) else 'iron'
        for j in range(4):
            a,b=points[j:j+2]
            g.span(a,b,.012,.029,mat)
            for k in range(GRATE_TEETH//4):
                p=Vector(a).lerp(Vector(b),.158+k*.237)
                ribs.box((p.x,p.y,p.z+.014),(.013,.014,.005),'spangle' if R.random()<.23 else 'pewter',(0,0,.31 if i%2 else -.31))
    for s in (-1,1):
        for y in [GY0+.041,GY1-.041]:
            ribs.cyl((s*(GR-.015),y,TOP),.011,.005,'bitumen')
            ribs.cyl((s*(GR-.015),y,TOP+.005),.008,.009,'spangle',6)
    g.done()
    ribs.done()

def step():
    concrete()
    entrance_grate()

def chips_and_cracks():
    # Embedded stone exposed at the fractured arris, plus thin splitting cracks.
    g=Group('exposed aggregate')
    rng=random.Random(SEED+331)
    for x,span,depth in STEP_SCARS:
        for i in range(39):
            offset=rng.uniform(-.96,.96)
            xx=x+span*offset
            if abs(xx)>SX-.012:continue
            zz=TOP-depth*rng.uniform(.34,.96)*(1-abs(offset)*.63)-.009
            yy=FR+.002+max(0,abs(xx)-SX+.04)*.7+(TOP-zz)*rng.uniform(.061,.3)
            size=rng.uniform(.002,.0076)
            granule(g,(xx,yy,zz),(1.17*size,size,.78*size),rng.choice(['cement','spall','iron','kerb']),
                    rng,5,2,.32)
        x0=max(-SX+.066,min(SX-.064,x))
        path=[(x0,FR-.0004,TOP-depth-.009)]
        for j in range(7):
            x0+=rng.uniform(-.008,.009)
            path.append((x0,FR-.0006,path[-1][2]-rng.uniform(.005,.011)))
        g.pipe(path,.00168,'spall',5)
    for j in range(58):
        x=rng.uniform(-.5,.5)
        k=rng.uniform(.002,.008)
        m=rng.choice(['slush','firn','spall','burnt','cement'])
        granule(g,(x,rng.uniform(FR+.021,FR+.086),TOP-.001),(k,k,k*.76),m,rng,5,2,.28)
    g.done()


# Tread press centres are on the raised landing. The outside path belongs to YARD.


# Snow loads and thawing edges
def field_noise(rng,shape,nx,ny):
    """Bicubic would ring on the flaked paint masks. Use C1 smoothstep."""
    ny,nx=max(1,int(ny)),max(1,int(nx))
    v=rng.random((ny+1,nx+1),dtype=np.float32)*2-1
    ax=np.arange(shape[1],dtype=np.float32)*(nx/shape[1])
    ay=np.arange(shape[0],dtype=np.float32)*(ny/shape[0])
    ix,iy=ax.astype(np.int32),ay.astype(np.int32)
    tx=ax-ix.astype(np.float32)
    ty=ay-iy.astype(np.float32)
    tx=tx*tx*(3-2*tx)
    ty=(ty*ty*(3-2*ty))[:,None]
    a=(1-tx)*v[:,ix]+tx*v[:,ix+1]
    return a[iy]*(1-ty)+ty*a[iy+1]

def granule(g,p,size,m,rng,n=7,up=3,noise=.17):
    """Irregular lentils, flattened into a load-bearing surface. Radii, not diameters."""
    x,y,z=p
    a,b,c=size
    vs=[]
    for j in range(up+1):
        v=pi*(j+.1)/(up+.2)-pi/2
        for i in range(n):
            t=tau*i/n+.21*j
            r=cos(v)*rng.uniform(1-noise,1+noise)
            vs.append((x+a*r*cos(t),y+b*r*sin(t),z+c*sin(v)*rng.uniform(1-noise,1+noise)))
    f=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(up) for i in range(n)]
    g.faces(vs,f,m,True)
    off=len(g.v)-len(vs)
    for ring in [range(n-1,-1,-1),range(len(vs)-n,len(vs))]:
        g.f.append(tuple(off+k for k in ring));g.mat.append(g.slots[m]);g.smooth.append(True)

def drift():
    rng=np.random.default_rng(SEED+4)
    smooth=Group('lee drift and boot cavities')
    nx,ny=RIDGE_GRID
    X,Y=np.meshgrid(np.linspace(-SX+.003,SX-.003,nx),np.linspace(FR+.003,-.008,ny))
    noise=lambda s:field_noise(rng,X.shape,s,s/2)
    a,b,c,d=noise(6),noise(20),noise(54),noise(136)
    u=X+.048*b+.019*c+.012*d
    v=Y+.019*b+.008*c
    hut=np.exp(-((v+.016)/.163)**2)
    h=-.006+.083*np.exp(-((u+.633)/.218)**2)+.059*np.exp(-((u-.669)/.15)**2)
    h+=hut*(.051+.072*np.exp(-((u+.665)/.389)**2)+.068*np.exp(-((u-.626)/.287)**2))
    h+=.021*a+.017*b+.005*c+.0036*d
    h-=.032*np.maximum(0,1-(X/.39)**2)
    h+=.012*np.exp(-((v+.71)/.061)**2)+.023*np.exp(-((u+.562)/.11)**2)
    h+=.026*np.exp(-((v+.274+.21*X)/.1)**2-((u-.431)/.151)**2)
    dirty=np.zeros_like(h)
    fill=np.zeros_like(h)
    for q,(x,y,t) in enumerate(TREADS):
        U=(X-x)*cos(t)-(Y-y)*sin(t)
        V=(X-x)*sin(t)+(Y-y)*cos(t)
        f=(((U+.002*d)/(.071+.008*np.sin(V*19)))**4+((V+.004*c)/.161)**4)**.25
        # Partial pressed lug marks in fresh powder left on the bars.
        relief=clamp((1.066-f)*8)
        slope=clamp(1.26-abs(V+q*.084)*5) if q==0 else clamp(.62+V*6+.26*b)
        deposit=clamp((2.11-f+.31*c+.09*d)*.8)*slope
        h=np.maximum(h,-.014+.032*deposit+.008*b+.007*c+.004*d)
        h+=np.exp(-((f-1.08)/.183)**2)*(.003+.005*c+.002*d)*slope
        cut=np.cos(153*(V-.51*abs(U)))>-.19
        tread=cut&(abs(U)>.008)&(V<.146)&(V>-.154)
        press=relief*(.005+.013*tread+.003*b+.003*d)
        h-=press
        dirty=np.maximum(dirty,relief)
        fill+=(press+.01*relief)*slope*.36
    # One heel skidded sideways into the bank beside the grate. Seven remaining
    # blocks of compressed tread, the rest scoured away across the open mesh.
    U=(X+.494)*.606-(Y+.522)*.796+.002*c
    V=(X+.494)*.796+(Y+.522)*.606+.003*d
    for j in range(HEEL_LUGS):
        shift=(j-3)*.033
        centre=U-.012*sin(shift*21)
        octant=(abs((V-shift-.26*abs(centre))/.013)**4+abs(centre/.055)**4)**.25
        lug=clamp((1.34-octant)*2.04)
        crush=lug*(.014+.005*b+.002*d)
        h-=crush
        h+=np.exp(-((octant-1.35)*3.1)**2)*(.003+.001*d)
        dirty=np.maximum(dirty,1.28*lug)
        fill+=crush*.49
    h=np.maximum(h,-.044)
    # Smoothly bury the drift in the front arris. Round the contact silhouette over frost fractures.
    scale=clamp((Y-FR-.009+.004*c+.003*d)/(.092+.014*b))*clamp((SX-abs(X)-.004+.004*d)/.071)
    h=(h+.042)*(1-(1-scale)**2)-.042
    h-=(1-clamp((-Y-.009)/.037))*.038
    pts=np.stack((X,Y,TOP+h),axis=2)
    pts[0,:,2]=np.minimum(pts[0,:,2],TOP-.06)
    pts[:,-1,2]=np.minimum(pts[:,-1,2],TOP-.058)
    pts[:,0,2]=np.minimum(pts[:,0,2],TOP-.058)
    # Vertex tone and gloss follow the depth of compaction within each scrape.
    rgb=clamp(.51+np.minimum(h,.08)*6.5+.19*c+.13*d+.079*a-.34*dirty)
    color=np.empty((ny,nx,4),dtype=np.float32)
    for i in range(3):
        color[:,:,i]=(.115,.12,.132)[i]+rgb*(base.SNOW_RGB[i]-.115)
    color[:,:,3]=.213+rgb*.49
    mat=material('packed snow',base.SNOW_RGB,.68,0,.43,72)
    p=principled(mat)
    attr=mat.node_tree.nodes.new('ShaderNodeVertexColor')
    attr.layer_name=P+'Compaction'
    mix=mat.node_tree.nodes.new('ShaderNodeMixRGB')
    mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.54
    mat.node_tree.links.new(attr.outputs[0],mix.inputs[1])
    mat.node_tree.links.new(p.inputs['Base Color'].links[0].from_socket,mix.inputs[2])
    mat.node_tree.links.new(mix.outputs[0],p.inputs['Base Color'])
    mat.node_tree.links.new(attr.outputs[1],p.inputs['Roughness'])
    smooth.v.extend(pts.reshape(-1,3).tolist())
    smooth.slots['packed snow']=0
    for j in range(ny-1):
        for i in range(nx-1):
            k=j*nx+i
            smooth.f.append((k,k+1,k+1+nx,k+nx))
            smooth.mat.append(0)
            smooth.smooth.append(True)
    o=smooth.done()
    cv=o.data.color_attributes.new(name=P+'Compaction',type='FLOAT_COLOR',domain='POINT')
    cv.data.foreach_set('color',color.ravel())
    o.shape_key_add(name=P+'start')
    key=o.shape_key_add(name=P+'settled snow')
    o.data.shape_keys.name=P+'snow in boot marks'
    later=pts.copy()
    later[:,:,2]+=fill
    key.data.foreach_set('co',later.astype(np.float32).ravel())
    for t,value in [(1,0),(19,.08),(33,.31),(65,.348),(85,.726),(99,.76),(115,.975),(120,1.)]:
        key.value=value
        key.keyframe_insert(data_path='value',frame=t)
    o.data.shape_keys.animation_data.action.name=P+'landing gusts'
    loose=Group('boot chaff and tracked grit')
    rr=random.Random(SEED+953)
    for n in range(STEP_GRIT):
        i=rr.randint(4,nx-6);j=rr.randint(2,ny-4)
        if n>207 and abs(X[j,i])>.42: continue
        p=pts[j,i].copy()
        if p[2]<TOP-.012: continue
        if p[2]<TOP:p[2]=TOP
        k=rr.uniform(.001,.008)
        if abs(p[0])<.39 and GY0<p[1]<GY1 and h[j,i]<.004:
            ix=round(p[0]/.043)
            if ix+11 in BENT: continue
            p[0]=ix*.043
            p[2]=TOP-.003
        m=rr.choice(['firn','slush','snow','snow','cement','spall']) if abs(p[0])<.45 else 'snow'
        granule(loose,p,(k*1.5,k,k*.72),m,rr,5,2,.36)
    # Rough settled edges where packed snow curves over the damaged step.
    for x0,x1,y,amount in [(-.764,-.437,FR+.047,48),(.463,.768,FR+.058,40)]:
        for j in range(amount):
            x=rr.uniform(x0,x1)
            size=rr.uniform(.007,.027)
            granule(loose,(x,y+rr.uniform(-.004,.066),TOP-.004+rr.uniform(-.007,.005)),
                    (size*1.48,size,size*.88),rr.choice(['snow','snow','firn']),rr,7,3,.23)
    # Dislodged snow pellets and dark grit pushed off the grate into the banks.
    for j in range(EDGE_GRIT):
        x,y=rr.choice([(-.48,-.516),(-.304,-.57),(.24,-.318),(.449,-.459),(-.626,-.291)])
        i=max(3,min(nx-3,int(((x+rr.gauss(0,.061))/SX+1)*.5*nx)))
        k=max(3,min(ny-4,int((1-(y+rr.gauss(0,.086))/FR)*ny)))
        q=pts[k,i].copy()
        if q[2]<TOP+.005: continue
        r=rr.uniform(.0014,.005)
        granule(loose,q,(r*1.28,r,r*.88),rr.choice(['firn','snow','snow','slush','spall','firn']),rr,5,2,.37)
    loose.done()

def retained():
    rng=random.Random(SEED+28)
    g=Group('feathered snow caught on ledges')
    loads=[(-.456,-.056,HEAD+.068,.207,.041,.027),(-.225,-.046,HEAD+.069,.098,.043,.023),
           (.476,-.058,HEAD+.067,.178,.046,.025),(.597,-.064,HEAD+.063,.083,.045,.035),
           (-.15,-.113,2.404,.029,.024,.008),(.233,-.09,2.471,.065,.041,.012),
           (-.181,-.118,2.314,.084,.032,.012),(-.047,-.116,2.318,.09,.027,.009),
           (-.167,-.045,2.060,.061,.011,.009),(-.264,-.044,1.664,.061,.011,.008),
           (.381,-.054,1.513,.041,.021,.011),(.556,-.095,1.496,.067,.024,.009),
           (.426,-.108,1.219,.023,.025,.009),(.416,-.061,1.293,.047,.012,.006),
           (.814,-.121,1.661,.091,.074,.044),(.918,-.096,1.672,.058,.062,.034),
           (.724,-.134,1.67,.022,.037,.016),(.366,-.03,2.852,.111,.011,.012)]
    for i,h in enumerate(HINGES):
        loads.append((-.562,-.08,h+.09,.046,.022,.023 if i>0 else .038))
        loads.append((-.477,-.055,h+.066,.053,.018,.012))
        if i!=2:loads.append((-.395,-.056,h+.039,.048,.012,.009))
    for x,y,z,a,b,c in loads:
        granule(g,(x,y,z),(a,b,c),'snow',rng,14,5)
        for j in range(12):
            u=rng.uniform(-.958,.958)
            r=rng.uniform(.1,.32)
            granule(g,(x+u*a,y-b*sqrt(1-u*u)*.79,z+c*rng.uniform(-.24,.33)),
                    (r*a,r*b*1.37,r*c*1.31),rng.choice(['snow','snow','firn']),rng,6,3,.29)
    # The cool, windward rim collects the load. Warm centre stays bare.
    for j in range(SHADE_SNOW):
        a=2.39+j*.071
        h=.073+rng.uniform(-.003,.005)
        granule(g,(.193*cos(a),base.LAMP[1]+.193*sin(a),base.LAMP[2]+h),
                (.024,.026,rng.uniform(.012,.022)),'snow',rng,10,4,.18)
    g.done()

def melt():
    clear=material('wet ice',(.49,.57,.59),.095,.06,.28,58)
    p=principled(clear)
    p.inputs['Transmission Weight'].default_value=.71
    p.inputs['IOR'].default_value=base.ICE_IOR
    p.inputs['Coat Weight'].default_value=.42
    g=Group('thaw drops')
    rng=random.Random(SEED+45)
    for j in range(MELTS):
        if j<16:
            x=rng.uniform(-.639,-.185) if j%2==0 else rng.uniform(.31,.628)
            y,z=-.106,HEAD+.057
        elif j<23:
            x,y,z=rng.uniform(.73,.965),-.202,1.65
        elif j<36:
            x,y,z=rng.uniform(-.267,.305),-.05,1.944-.121
        else:
            x,y,z=rng.uniform(-.546,-.341),-.065,rng.choice(HINGES)-.031
        r=rng.uniform(.0019,.0057)
        l=r*rng.uniform(1.3,5.7)
        if j in (3,11,18,22):
            l*=3.6;r*=1.49
        g.lathe((x,y,z),[(-l,.0006),(-l+.002,r*.6),(-l+.004,r*.57),(-l*.66,r*.49),(-l*.24,r),(.006,r*1.56)],'wet ice',8)
    g.done()

def snow():
    material('slush',(.191,.186,.153),.229,.09,1.42,73)
    drift()
    chips_and_cracks()
    retained()
    melt()


# Fabricate the sheet-metal finishes at build time and pack the results into the .blend.
# Components are linear RGB, roughness, metalness, relief in [0,1].


# Paint, contact wear and packed material maps
def clamp(x):
    return np.clip(x,0,1)

def pack_image(name,data):
    h,w=data.shape[:2]
    im=bpy.data.images.new(P+name,width=w,height=h,alpha=False,float_buffer=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    b=np.empty((h,w,4),dtype=np.float32)
    b[:,:,:3]=np.clip(data,0.,1.)
    b[:,:,3]=1
    im.pixels.foreach_set(b.ravel())
    im.update()
    im.pack()
    return im

class Finish:
    """A small planar paint shop. Stamps work only in their own bounding rectangles."""
    def __init__(self,name,x0,x1,z0,z1,seed,ppm=TEX_DENSITY):
        self.bounds=x0,x1,z0,z1
        self.name=name
        self.rng=np.random.default_rng(seed)
        self.r=random.Random(seed)
        self.px=ppm
        h=int(round((z1-z0)*ppm));w=int(round((x1-x0)*ppm))
        self.shape=(h,w)
        self.w=w;self.h=h
        self.x=np.linspace(x0,x1,w,dtype=np.float32)[None,:]
        self.z=np.linspace(z0,z1,h,dtype=np.float32)[:,None]
        noise=self.noise
        self.dust=self.rng.random((h,w),dtype=np.float32)*2-1
        self.tooth=(.27*noise(62)+.29*noise(126)+.25*noise(265)+.27*noise(483)+.17*self.dust)
        self.patch=.42*noise(7)+.32*noise(16)+.17*noise(33)+.14*noise(72)+.11*self.tooth
        self.rain=.43*noise(38,2.1)+.31*noise(97,5.5)+.27*noise(197,22)+.15*noise(413,57)
        self.pix=np.zeros((h,w,6),dtype=np.float32)
    def noise(self,x,y=None):
        l,r,b,t=self.bounds
        return field_noise(self.rng,self.shape,(r-l)*x,(t-b)*(y or x))
    def base(self,swatch,tone,rough,relief):
        for i,c in enumerate(swatch[:3]):self.pix[:,:,i]=c*tone
        self.pix[:,:,3]=swatch[3]+rough
        self.pix[:,:,4]=swatch[4]
        self.pix[:,:,5]=swatch[5]+relief
    def wash(self,mask,col,sl=None):
        dst=self.pix if sl is None else self.pix[sl]
        # Allow short sets of channels so a pigment can affect the colour alone.
        if not dst.size:return
        mask=clamp(mask)
        for i,c in enumerate(col):
            if c is not None:
                v=dst[:,:,i]
                v+=(c-v)*mask
    def region(self,x,z,w,h):
        l,r,b,t=self.bounds
        i,j=max(0,int((x-w-l)*self.px)),max(0,int((x+w-l)*self.px)+1)
        k,n=max(0,int((z-h-b)*self.px)),max(0,int((z+h-b)*self.px)+1)
        return (slice(k,n),slice(i,j))
    def stamp(self,x,z,a,b,angle=0,edge=.56):
        ca,sa=cos(angle),sin(angle)
        u=abs(ca*a)+abs(sa*b)
        v=abs(sa*a)+abs(ca*b)
        sl=self.region(x,z,u*1.76+.001,v*1.76+.001)
        X=self.x[:,sl[1]]-x
        Z=self.z[sl[0],:]-z
        dx=(X*ca+Z*sa)/a
        dz=(Z*ca-X*sa)/b
        f=(dx*dx+dz*dz)**.5
        return sl,f+edge*(self.tooth[sl]+self.patch[sl]*.43)
    def spot(self,x,z,a,b,angle,col,alpha=1.,edge=.45,sharp=4.):
        sl,f=self.stamp(x,z,a,b,angle,edge)
        self.wash((clamp((1-f)*sharp)*alpha),col,sl)
    def chip(self,x,z,r,h,angle=0,kind=0):
        sl,f=self.stamp(x,z,r,h,angle,.77)
        # Dark bond line, red and tan primers under the edge, polished base under active wear.
        self.wash(clamp(1.31-f)*.91,GREASE,sl)
        self.wash((1-f)*4.9,RUST if kind!=1 else PRIMER2,sl)
        self.wash((.785-f)*6.2,PRIMER if kind!=1 else PRIMER,sl)
        self.wash((.593-f+self.dust[sl]*.084)*6.5,RAW if kind else GREASE,sl)
    def dent(self,x,z,a,b,angle):
        sl,f=self.stamp(x,z,a,b,angle,.084)
        self.pix[sl][:,:,5]+=np.exp(-((f-1)*5)**2)*.088-.376*np.exp(-2.87*f*f)
        self.wash((1-f)*.22,(.127,.093,.061,.241),sl)
        self.chip(x,z,a*.43,b*.254,angle,1)
    def run(self,x,z,w,length,col,alpha=1.):
        sl=self.region(x,z-length*.5,2.8*w+.005,.56*length)
        t=(z-self.z[sl[0],:])/length
        dx=self.x[:,sl[1]]-x
        f=abs(dx+.0012*np.sin(t*14+x*28)+.0007*np.sin(t*23+z*37))/w
        u=clamp(1.03-f-.45*t+.32*self.tooth[sl]+.38*self.rain[sl]+.14*self.patch[sl])
        self.wash(u*alpha*clamp(1.15-t)*clamp(t*48+1),col,sl)
    def scratch(self,x,z,w,angle,col=RAW,alpha=.75,count=5):
        r=self.r
        for j in range(count):
            u=r.uniform(-.012,.012)
            dx=r.uniform(-.2,.2)*w
            self.spot(x+dx*cos(angle)-u*sin(angle),z+dx*sin(angle)+u*cos(angle),
                      r.uniform(.23,1.)*w,r.uniform(.00055,.0026),angle+r.uniform(-.063,.063),
                      col,r.uniform(.29,.93)*alpha,.76,4.7)
    def export(self,depth):
        p=principled(M[self.name])
        nt=M[self.name].node_tree
        N=nt.nodes.new;L=nt.links.new
        for n in list(nt.nodes):
            if n.type not in ('OUTPUT_MATERIAL','BSDF_PRINCIPLED'):nt.nodes.remove(n)
        lo,hi,bot,top=self.bounds
        sep=N('ShaderNodeSeparateXYZ'); comb=N('ShaderNodeCombineXYZ')
        L(N('ShaderNodeTexCoord').outputs['Object'],sep.inputs[0])
        uv=concrete_uv(nt,sep) if self.name=='kerb' else (sep.outputs[0],sep.outputs[2])
        for i,(k,a,b) in enumerate([(0,lo,hi),(2,bot,top)]):
            ma=N('ShaderNodeMapRange')
            ma.inputs[1].default_value=a;ma.inputs[2].default_value=b
            L(uv[i],ma.inputs[0]);L(ma.outputs[0],comb.inputs[i])
        rgb=N('ShaderNodeTexImage');rmh=N('ShaderNodeTexImage')
        for tex,idx,suf in [(rgb,0,'pigment'),(rmh,3,'wear')]:
            tex.image=pack_image(self.name+' '+suf,self.pix[:,:,idx:idx+3])
            tex.extension='EXTEND'
            L(comb.outputs[0],tex.inputs[0])
        L(rgb.outputs[0],p.inputs['Base Color'])
        s=N('ShaderNodeSeparateXYZ')
        L(rmh.outputs[0],s.inputs[0])
        L(s.outputs[0],p.inputs['Roughness'])
        L(s.outputs[1],p.inputs['Metallic'])
        b=N('ShaderNodeBump')
        b.inputs['Distance'].default_value=depth
        b.inputs['Strength'].default_value=.84
        L(s.outputs[2],b.inputs['Height'])
        L(b.outputs[0],p.inputs['Normal'])
        return self

def old_notice(a):
    x,z=a.x,a.z
    # A larger board was re-drilled and moved. The protected paint kept its colour.
    edge=np.maximum(abs(x+.051-.006*(z-1.54))-.337,abs(z-1.549+.007*x)-.205)
    a.wash(clamp(-edge*260+.32*a.tooth)*.55,(.082,.119,.082,.385))
    a.wash(clamp(1-abs(edge*128)+a.tooth*.75+a.patch*.49)*.87,(.091,.06,.027,.634))
    a.wash(clamp(1-abs((edge+.005)*462)+a.tooth*.61)*.48,PRIMER2)
    for i,(u,v) in enumerate(DRILL):
        a.run(u,v,.012,.124+i*.032,RUST,.78)
        a.spot(u,v,.016,.019,.1,RUST,.78,.72,2)
        a.chip(u,v,.011,.009,.36)
    g=Group('abandoned fixing holes')
    for x,z in DRILL:
        for j in range(2):
            cx,cz=x+.012*j,z-.006*j
            g.cyl((cx,FACE-.0005,cz),.0046,.0013,'groove',12,OUT)
            g.ring((cx,FACE-.0004,cz),.0051,.0013,'oxide' if j else 'varnish',12,OUT)
    g.done()

def skin():
    a=Finish('linseed',-.55,.55,.192,2.42,SEED+204)
    x,z,r=a.x,a.z,a.r
    t=a.tooth;p=a.patch;d=a.dust;v=a.rain
    edge=clamp(1-(EDGE-abs(x))/.051)
    tone=.939+.32*p+.18*t+.18*v+.046*d+.171*a.noise(3)+.09*(z-1.27)
    a.base((.138,.184,.102,.407,.179,.5),tone,.188*p+.109*t-.12*v,.013*t+.035*p+.018*v+.004*d)
    a.wash(clamp(.351-z*.26+.12*v+.173*p+.064*t),(.042,.044,.033,.64))
    a.wash(clamp(.2+v*.64+p*.61+t*.24)*clamp((z-.33)*.532)*.41,(.279,.264,.151,.568))
    a.wash(edge*(.67+.23*p),(.055,.045,.021,.583))
    a.wash(clamp((edge+t*.51+v*.36+p*.36-.958)*5.4),RUST)
    old_notice(a)
    for x0,z0 in [(-.227,2.304),(.096,2.304),(-.147,2.31),(-.231,1.86),(.386,2.018),(.394,1.87),
                   (-.253,1.46),(.166,1.273),(-.225,1.276),(.49,1.357),(.322,1.292),(.501,.952)]:
        a.run(x0,z0,.037,r.uniform(.16,.48),RUST,.76)
        for j in range(3):
            a.run(x0+r.uniform(-.014,.014),z0,.0031+j*.0016,r.uniform(.13,.34),GREASE,.54)
    for h in HINGES:
        for xx in (-.491,-.431,-.349):
            a.run(xx,h,.028,r.uniform(.168,.48),RUST,.85)
            a.run(xx+.003,h,.008,r.uniform(.119,.316),GREASE,1.23)
            a.spot(xx,h-.06,.026,.023,0,RUST,.52,.64)
            for j in range(3):
                a.run(xx+r.uniform(-.014,.014),h-.009,r.uniform(.0016,.006),r.uniform(.166,.39),GREASE,.94)
    # Worn satin swathe of gloves, rubbed down to primer near the lever.
    a.spot(.315,1.187,.204,.157,.42,(.205,.215,.127,.266,.29),.79,.47,1.6)
    a.spot(.325,1.143,.153,.122,.63,(.093,.084,.046,.201,.463),1.,.64,1.54)
    for i in range(39):
        a.spot(r.uniform(.21,.35),r.uniform(1.065,1.235),r.uniform(.016,.065),r.uniform(.003,.017),
               r.uniform(-.3,1.21),r.choice([RAW,GREASE,PRIMER]),r.uniform(.14,.57),.85,1.68)
    for i in range(PAINT_BREAKS):
        if i<18:
            x0,z0=r.uniform(.226,.334),r.uniform(1.032,1.26)
        elif i<28:
            x0,z0=r.choice([-.516,.514])+r.uniform(-.01,.01),r.uniform(.558,2.29)
        elif i<38:
            x0,z0=r.uniform(.217,.502),r.uniform(.6,1.01)
        else:
            x0,z0=r.uniform(-.419,.213),r.uniform(.574,1.213)
        a.chip(x0,z0,r.uniform(.006,.026),r.uniform(.002,.009),r.uniform(-1.29,1.51),r.choice([0,1,2]))
        if i%3==0:a.run(x0,z0,.005,r.uniform(.012,.143),RUST,.72)
    for i in range(27):
        x0=r.uniform(.142,.346)
        z0=r.uniform(.943,1.265)
        a.scratch(x0,z0,r.uniform(.013,.061),r.uniform(-1.1,1.2),r.choice([PRIMER,RAW,GREASE]),.81,3)
    for i in range(16):
        x0=r.uniform(-.45,.49)
        z0=r.uniform(.55,.811)
        a.scratch(x0,z0,r.uniform(.043,.124),r.uniform(-.58,.7),r.choice([GREASE,PRIMER2,RAW]),.63,4)
    for x0,z0,w,h,t in DENTS:
        if z0>.55:a.dent(x0,z0,w,h,t)
    a.wash(clamp((.85-z)*2+.38*a.patch+.33*a.tooth)*clamp(2-z*1.67),(.224,.205,.166,.515))
    # Wet salt specks above the kick, dry chalky fringe.
    a.wash(clamp((.73-z)*2+a.dust+.61*a.patch+.63*a.tooth-.867)*clamp((1.06-z)*3),SALT)
    glove_wipe(a)
    a.export(.007)

def kickplate():
    a=Finish('wetplate',-.52,.52,.221,.566,SEED+631,1390)
    x,z,r=a.x,a.z,a.r
    t=a.tooth;p=a.patch;v=a.rain
    brush=a.noise(4,625)
    a.base((.263,.272,.247,.292,.775,.5),.93+.22*p+.15*t+.23*v+.16*brush+.051*a.dust,
           .163*p+.087*t+.105*v+.068*brush,.016*t+.024*p+.008*v+.006*brush)
    a.wash(clamp((.407-z)*2+.17+.65*v+.61*p+.22*t),(.112,.126,.12,.115,.53))
    a.wash(clamp((.294-z)*9-.12+.71*p+.41*t),(.061,.049,.034,.55,.27))
    for xx in (-.495,-.326,-.157,.015,.178,.326,.495):
        a.run(xx,.54,.016,r.uniform(.079,.285),RUST,.85)
        a.run(xx+.008,.54,.004,r.uniform(.057,.16),GREASE,.82)
        for zz in [.25,.54]:
            a.spot(xx,zz,.022,.016,.26,RUST,.72,.89)
    a.run(-.415,.409,.023,.187,GREASE,.951)
    a.run(-.358,.42,.018,.191,RUST,.84)
    for i in range(SALT_LINES):
        h=.239+.014*i+.017*r.uniform(-1,1)
        wave=h+.041*a.noise(4+i,1)+.023*p+.009*t
        f=abs(z-wave)
        a.wash(clamp((.008-f)*166+a.tooth*.89)*clamp(.34+a.rain+a.patch+a.dust*.421),SALT)
    for i in range(KICK_MARKS):
        xx=r.uniform(-.276,.388);zz=r.uniform(.262,.476)
        angle=r.uniform(-.36,.49)
        a.spot(xx,zz,r.uniform(.051,.116),r.uniform(.009,.037),angle,
               r.choice([GREASE,RAW,(.055,.061,.054,.681,.17)]),r.uniform(.29,.77),.77,1.94)
        a.scratch(xx,zz,r.uniform(.037,.166),angle,r.choice([GREASE,PRIMER2,RAW,SALT]),.77,r.randrange(3,11))
    for x0,z0,w,h,t in DENTS:
        if z0<.55:a.dent(x0,z0,w,h,t)
    a.wash(clamp((.406-z)*3+a.dust+.62*a.tooth-.98),SALT)
    a.export(.005)

def wear():
    skin()
    kickplate()
    frost_damage()

def frost_damage():
    a=Finish('kerb',-SX-.01,SX+.01,-.095,TOP+.012,SEED+84,1220)
    x,z,r=a.x,a.z,a.r
    p,v,t,d=a.patch,a.rain,a.tooth,a.dust
    a.base((.23,.218,.198,.743,.016,.49),.876+.17*p+.17*v+.36*t+.219*d+.5*z,
            .17*p+.18*v,.061*p+.119*t+.037*d+.03*v)
    a.wash(clamp((.058-z)*7+.41*v+.52*p+.52*t),(.079,.067,.056,.491))
    # Old yellow nosing worn away by crampons and ploughs, visible under the snow.
    start=.086+.012*x+.008*p+.006*t
    band=clamp((z-start)*539)
    loss=.87*p+.54*v+.85*t+.33*d+.25*a.noise(9,4)+.3*abs(x)-.18
    paint=band*clamp(.666+2.11*loss)
    a.wash(paint,(.52,.301,.063,.514,.07,.558))
    a.wash(paint*clamp(loss*2.7),(.724,.456,.072,.582,None,.581))
    for u,span,depth in STEP_SCARS:
        f=((x-u)/span)**2+((z-TOP)/depth)**2
        a.wash(clamp((1-f)*1.57+.56*t+.33*d),(.157,.127,.091,.682,.026,.412))
        a.wash(clamp(.71-f+1.14*t+.64*d),(.339,.292,.213,.754,.024,.563))
        for j in range(8):
            a.spot(u+r.uniform(-span,span),TOP-r.uniform(.01,depth+.014),
                   r.uniform(.002,.018),r.uniform(.002,.012),r.uniform(-.8,.9),
                   (.116,.103,.081,.78,.012,.341),r.uniform(.49,.96),.81)
    for j in range(64):
        xx=r.uniform(-SX,SX)
        zz=r.uniform(.035,TOP)
        a.spot(xx,zz,r.uniform(.005,.028),r.uniform(.002,.01),r.uniform(-1.1,1.3),
               (.076,.053,.041,.674,.019,.426),r.uniform(.19,.6),.78)
    for j in range(31):
        xx=r.uniform(-SX,SX)
        a.run(xx,TOP,.013,r.uniform(.051,.16),GREASE,.81)
    for j in range(SALT_SPECKS):
        k=r.uniform(.0008,.0049)
        a.spot(r.uniform(-SX,SX),r.uniform(-.012,TOP),k,r.uniform(.28,1)*k,r.uniform(-1.6,1.6),
               r.choice([(.072,.055,.039,.624,.036,.291),(.34,.319,.291,.735,.033,.564),
                         (.034,.03,.028,.536,.01,.332)]),r.uniform(.46,.94),.39)
    a.wash(clamp((.047-z)*11+.93*t+.53*p+.63*d-.739),SALT)
    a.export(.0082)

def concrete_uv(nt,sep):
    """Use the same worn stripe around the returns, fold it over the nosing."""
    N=nt.nodes.new
    L=nt.links.new
    def op(kind,a,b):
        n=N('ShaderNodeMath')
        n.operation=kind
        for i,s in enumerate((a,b)):
            if isinstance(s,(int,float)):n.inputs[i].default_value=s
            else:L(s,n.inputs[i])
        return n.outputs[0]
    geo=N('ShaderNodeNewGeometry')
    ns=N('ShaderNodeSeparateXYZ')
    L(geo.outputs['True Normal'],ns.inputs[0])
    x,y,z=sep.outputs
    dx=op('SUBTRACT',y,FR)
    sx=op('MULTIPLY',dx,op('MULTIPLY',ns.outputs[0],.943))
    u=op('SUBTRACT',x,sx)
    dy=op('DIVIDE',dx,op('ADD',1.,op('MULTIPLY',dx,5.14)))
    v=op('SUBTRACT',z,op('MULTIPLY',dy,op('MAXIMUM',ns.outputs[2],0.)))
    return u,v

def glove_wipe(a):
    """An old bracing mark. Worn, water-darkened paint rather than fresh snow.
    Successive passes moved right and down towards the lever."""
    r=random.Random(SEED+591)
    gloss=(.083,.109,.057,.221,.214)
    dry=(.251,.232,.171,.554,.128)
    for x,z in [(.056,1.048),(.068,1.021)]:
        a.spot(x,z,.068,.055,.244,gloss,.419,.74,1.95)
        a.spot(x+.031,z-.023,.037,.047,.632,gloss,.403,.63,1.45)
    for i,(u,v,length,theta) in enumerate([(-.05,.061,.05,.181),(-.023,.083,.069,.089),
                                           (.005,.091,.074,-.132),(.033,.082,.061,-.292),(.079,.021,.048,-.897)]):
        for j in range(3):
            a.spot(.056+u+j*.004,1.048+v-.013*j,.0123,length-.003*j,theta,
                   gloss,.471-j*.108,.65,2.61)
        for j in range(11):
            a.spot(.056+u+r.uniform(-.012,.012),1.048+v+r.uniform(-.051,.04),.004,.0037,
                   theta,dry,r.uniform(.08,.22),.92,2.4)
    # Older, chewed label adhesive behind the inspection dates.
    for u,v in [(-.21,1.143),(-.104,1.146)]:
        edge=np.maximum(abs(a.x-u-.076*(a.z-v))-.05,abs(a.z-v+.043*(a.x-u))-.029)
        a.wash(clamp((.012-edge)*42+.29*a.patch+.26*a.tooth),(.094,.067,.043,.252))
        a.wash(clamp((.003-edge)*139+1.11*a.tooth+.32*a.dust),(.326,.25,.16,.52))
    a.spot(-.143,1.099,.05,.022,.03,(.219,.192,.124,.61),.54,.8,2)


def jamb_finish():
    a=Finish('frame steel',-.683,.683,.131,2.553,SEED+831,754)
    x,z=a.x,a.z
    a.base((.103,.131,.103,.406,.302,.5),.891+.34*a.patch+.23*a.rain+.25*a.tooth+.055*a.dust+.064*z,
           .13*a.patch+.134*a.tooth+.117*a.rain,.023*a.patch+.025*a.tooth+.014*a.rain)
    edge=np.minimum(abs(abs(x)-.553),abs(abs(x)-.657))
    exposed=clamp(1.-edge*119+.55*a.patch+.44*a.tooth+.36*a.rain)
    a.wash(exposed*(z<HEAD-.043),RUST)
    a.wash(exposed*clamp(.58+a.dust+.44*a.tooth)*(z<HEAD-.043),RAW)
    a.wash(clamp(.42-z*.749+.22*a.tooth+.74*a.rain+.36*a.patch),(.062,.041,.026,.571))
    a.wash(clamp(1.-z*1.12)*clamp(-.46+1.13*a.tooth+.54*a.dust+.57*a.patch),SALT)
    for s in (-1,1):
        for h in [.198,.32,.644,.913,1.302,1.673,2.035,2.355,2.455]:
            x0=s*(EDGE+.079)
            a.spot(x0,h,.026,.017,.37,RUST,.82,.81)
            a.run(x0,h,.012,a.r.uniform(.071,.23),GREASE,.82)
            a.run(x0+.005,h,.007,a.r.uniform(.06,.15),RUST,.97)
        for j in range(38):
            x0=s*a.r.choice([.554,.578,.622,.653])+a.r.uniform(-.006,.005)
            z0=a.r.uniform(.31,2.431)
            a.chip(x0,z0,a.r.uniform(.001,.008),a.r.uniform(.005,.023),a.r.uniform(-.5,.4),a.r.randrange(3))
        for x0 in [.098,.341,.507]:
            a.spot(x0*s,HEAD-.013,.018,.018,.041,RUST,.728,.75)
            a.run(x0*s,HEAD-.013,.009,.121,RUST,.84)
    for h in HINGES:
        a.spot(-.595,h,.087,.106,.016,GREASE,.84,.368)
        a.run(-.598,h,.026,.272,RUST,.86)
    for j in range(38):
        x0=a.r.uniform(-.644,.648)
        a.chip(x0,a.r.choice([2.418,2.495,2.511]),.023*a.r.random()+.002,.004+a.r.random()*.003,.182*a.r.random(),2)
    a.export(.005)


# Fittings and small repairs
def spring_valves():
    g=Group('damping valves and factory plate')
    for i,x in enumerate((.029,.057)):
        g.cyl((x,-.148,2.281),.012,.015,'iron',16,OUT)
        g.cyl((x,-.157,2.281),.008,.005,'brass' if i else 'danger',12,OUT)
        g.box((x,-.16,2.281),(.012,.0016,.0025),'groove',(0,1.036*i-.26,0))
    g.box((-.049,-.154,2.281),(.092,.004,.033),'iron')
    g.box((-.05,-.156,2.281),(.082,.002,.028),'chalk')
    for j in range(3):
        g.box((-.031,-.1574,2.289-.007*j),(.037-.006*j,.001,.0023),'ink')
    g.box((-.071,-.1574,2.281),(.031,.001,.024),'sign')
    label('5',-.07,-.1584,2.281,.015,.019,'ivory',bold=.023)
    for j in range(3):
        g.cyl((.054+j*.007,-.114,2.281),.04,.003,'iron',20,XAX)
        g.box((-.18+j*.023,-.139,2.28),(.006,.018,.057),'jamb')
    g.done()

def padlock_details():
    """Clenched eye projects through the closed hasp. Tarnished pinned brass face."""
    z=1.455
    g=Group('staple at shackle')
    g.pipe([(.574,-.114,z+.032),(.574,-.146,z+.032),(.574,-.161,z+.027),
            (.574,-.167,z+.018),(.574,-.166,z+.003),(.574,-.158,z)],.0068,'iron',12)
    for x in (.55,.592):
        g.cyl((x,-.152,z-.044),.012,.011,'bitumen',12)
    g.cyl((.408,-.085,z),.011,.124,'pewter',12)
    g.cyl((.408,-.085,z-.059),.015,.007,'iron',8)
    for x in [.448,.524]:
        fastener(g,x,-.102,z,.006,'iron')
    g.box((.486,-.102,z-.018),(.102,.002,.004),'iron')
    g.box((.486,-.102,z+.018),(.102,.002,.004),'nickel')
    g.done()
    g=Group('padlock case fittings',origin=(XC+.564,-.153,z-.082))
    for j in (-1,1):
        for k in (-1,1):
            g.cyl((.03*j,-.0216,.017*k+.007),.0042,.003,'varnish',10,OUT)
            g.cyl((.03*j,-.023,.017*k+.007),.0028,.0019,'nickel',10,OUT)
    g.box((0,-.0217,.032),(.074,.002,.003),'varnish')
    g.box((0,-.0217,.028),(.072,.002,.0016),'varnish')
    for k in range(5):
        g.box((0,-.022,-.035+.0029*k),(.074,.0025,.001),'iron')
    g.cyl((0,-.024,.005),.013,.005,'burnt',18,OUT)
    g.cyl((0,-.026,.005),.0103,.003,'brass',18,OUT)
    g.box((0,-.028,.005),(.0037,.001,.014),'groove')
    g.box((-.002,-.028,.003),(.005,.001,.004),'groove')
    g.done().rotation_euler=(0,.106,.081)

def hinge_details():
    rng=random.Random(SEED+51)
    g=Group('cotters grease points and shims')
    for i,z in enumerate(HINGES):
        x,y=-.547,-.087
        # Split pins facing the dry side, tip folded back by pliers.
        g.pipe([(x+.023,y,z-.09),(x-.023,y,z-.09),(x-.029,y,z-.091),
                (x-.031,y,z-.086),(x-.027,y,z-.084),(x-.011,y,z-.086),(x+.021,y,z-.086),
                (x+.028,y,z-.094),(x+.034,y,z-.095)],.00167,'pewter',6)
        for s in [-1,1]:
            g.ring((x,y,z+.03*s),.021,.0019,'burnt' if i!=1 else 'bitumen',16)
        g.lathe((x,-.106,z+.004),[(-.004,.008),(.004,.008),(.006,.0045),(.011,.003),(.013,.006),(.017,.005)],'brass' if i!=1 else 'nickel',8,OUT)
        g.cyl((x,-.124,z+.004),.003,.002,'iron',10,OUT)
        for j in range(4):
            granule(g,(x+.004*rng.random(),-.107,z-.003-j*.0055),
                  (.007-.0008*j,.0029,.007),'tar',rng,7,3)
        # A narrow, polished strip where the bearing shoulders rub.
        g.cyl((x,y,z+.05),.0213,.006,'pewter',18)
        g.cyl((x,y,z-.054),.0213,.0036,'varnish',18)
    g.done()

def key_guard():
    g=Group('rose retention screws')
    for t in [.57,pi+.57]:
        fastener(g,.424+.032*cos(t),-.089,1.07+.032*sin(t),.004,'pewter')
    g.ring((.424,-.094,1.07),.019,.0011,'burnt',26,OUT)
    g.box((.424,-.095,1.058),(.012,.002,.005),'groove')
    g.box((.422,-.095,1.075),(.009,.002,.0039),'groove')
    g.cyl((.424,-.136,1.197),.021,.012,'pewter',22,OUT)
    g.ring((.424,-.14,1.197),.021,.002,'nickel',22,OUT)
    g.pipe([(.336,-.045,.947),(.348,-.051,.947),(.351,-.052,.953),(.367,-.051,.952),
            (.368,-.046,.949)],.0036,'iron',7)
    # Intermittent seam welds on the retrofit, with dark heat affected sides.
    rng=random.Random(SEED+58)
    for x in [.30,.519]:
        for z0 in [.964,1.127,1.247]:
            z=z0+rng.uniform(-.012,.009)
            g.pipe([(x,-.044,z-.003),(x,-.044,z+.048)],.0049,'burnt',7)
            for j in range(8):
                granule(g,(x+rng.uniform(-.0014,.0014),-.048,z+.006*j),
                         (.0055,.0029,.0048),'pewter',rng,7,3)
    g.done()

def entry_grille():
    g=Group('microphone holes and intercom fittings')
    for i in range(13):
        for j in range(6):
            g.cyl((.775+i*.012,-.1303,1.536+.0143*j),.0033,.0021,'iron' if i%4 else 'groove',6,OUT)
    for i in range(3):
        for j in range(2):
            g.cyl((.899+i*.008,-.1234,1.467+j*.006),.0019,.005,'groove',8,OUT)
    for i in [-1,1]:
        for z in [1.311,1.649]:
            g.box((.847+i*.114,-.115,z),(.012,.081,.017),'iron')
            fastener(g,.847+i*.114,-.156,z,.005,'pewter',False)
    for i in range(9):
        g.box((.807+i*.0046,-.151,1.452),(.002,.001,.0016),'iron')
    for j in range(8):
        t=.889+j*tau/8
        g.cyl((.908+.027*cos(t),-.141,1.424+.027*sin(t)),.0023,.004,'iron',6,OUT)
    g.ring((.908,-.15,1.352),.015,.0013,'danger',18,OUT)
    g.cyl((.908,-.151,1.352),.008,.002,'ivory',12,OUT)
    g.cyl((.908,-.152,1.352),.005,.002,'scarlet',12,OUT)
    g.done()

def hardware_accents():
    surface=material('tar',(.031,.021,.011),.116,.135,.34,79)
    principled(surface).inputs['Coat Weight'].default_value=.6
    spring_valves()
    hinge_details()
    padlock_details()
    key_guard()
    entry_grille()


# Baked wind motion and wet seams
def repair_tape():
    """Failed field splice on the station downlead. Bake the free end as inextensible
    segments at 24 Hz. A slight twist exposes the old grey adhesive on the reverse."""
    material('red vinyl',(.427,.061,.026),.402,0,.68,43)
    material('old gum',(.281,.233,.181),.71,0,.94,58)
    g=Group('weatherproof splice')
    g.lathe((.847,-.032,.852),[(-.089,.014),(-.072,.021),(-.069,.022),(.062,.022),(.073,.014)],'bitumen',20)
    for i in range(10):
        g.lathe((.847,-.032,.784+.014*i),[(-.009,.022),(-.006,.023),(.006,.0234),(.008,.022)],'red vinyl' if i in (6,7,8) else 'iron',16,(sin(i*3)*.107,.131*cos(i),1.))
    g.ring((.847,-.032,.813),.023,.0025,'pewter',18)
    g.cyl((.847,-.008,.464),.051,.018,'iron',28,OUT)
    g.cyl((.847,-.018,.464),.029,.026,'burnt',8,OUT)
    for i in (-1,1):
        fastener(g,.847+.04*i,-.019,.464,.005,'spangle',False)
    g.done()
    def pose(f):
        gust=sum(amp*exp(-((f-peak-1)/6.6)**2) for peak,amp in zip(base.GUSTS,(.85,1.,.83)))
        p=Vector((0,0,0))
        vs=[]
        for j in range(TAPE_N+1):
            u=j/TAPE_N
            swing=.29+.47*gust+.215*sin(.44*f-3.01*u)+.13*sin(.735*f-5*u+.5)
            bend=1.48*exp(-u*6.3)+swing*(1-exp(-u*5))+.22*u*sin(11*u-.62*f)
            out=-.137+.115*sin(.371*f-4*u)+.089*cos(.58*f-3*u+2.72)
            # Unit tangent in XZ, then pitch away from the wall.
            tan=Vector((sin(bend)*cos(out),sin(out),-cos(bend)*cos(out)))
            if j:p+=tan*(TAPE_LENGTH/TAPE_N)
            perp=Vector((cos(bend),0.,sin(bend)))
            normal=tan.cross(perp)
            twist=(.83*sin(.527*f-3*u)+.4*sin(.324*f-5*u+.6)+.41)*u
            width=perp*cos(twist)+normal*sin(twist)
            normal=tan.cross(width)
            for side in (-1,1):
                for k in range(5):
                    d=(k-2)*.0058
                    q=p+d*width+normal*(side*.00047+.0016*(k-2)**2*.23+.001*sin(j*.77+k))
                    if j==TAPE_N:q-=tan*(.005,.013,.002,.007,.001)[k]
                    vs.append(q)
        return vs
    g=Group('fluttering tape',origin=TAPE_ROOT)
    vs=pose(1)
    for side in range(2):
        faces=[]
        for j in range(TAPE_N):
            for i in range(4):
                a=10*j+i+5*side
                f=(a,a+10,a+11,a+1)
                faces.append(f if side else f[::-1])
        off=len(g.v)
        g.faces(vs if side==0 else [],[(i-off,k-off,l-off,m-off) for i,k,l,m in faces],
                'old gum' if side==0 else 'red vinyl',True)
    for j in range(TAPE_N):
        k=10*j
        for f in [(k,k+10,k+15,k+5),(k+4,k+9,k+19,k+14)]:
            g.f.append(f);g.mat.append(0);g.smooth.append(False)
    for k in range(TAPE_N*10,TAPE_N*10+4):
        g.f.append((k,k+1,k+6,k+5));g.mat.append(1);g.smooth.append(False)
    ob=g.done()
    ob.shape_key_add(name=P+'wrapped end')
    keys=ob.data.shape_keys
    keys.name=P+'flutter'
    keys.use_relative=False
    for frame in range(2,121):
        key=ob.shape_key_add(name=P+'curl %03d'%frame,from_mix=False)
        key.data.foreach_set('co',np.array(pose(frame),np.float32).ravel())
        key.interpolation='KEY_LINEAR'
    keys.key_blocks[0].interpolation='KEY_LINEAR'
    for f in base.FRAMES:
        keys.eval_time=keys.key_blocks[f-1].frame
        keys.keyframe_insert(data_path='eval_time',frame=f)
    keys.animation_data.action.name=P+'splice gusts'
    for p in keys.animation_data.action.fcurves[0].keyframe_points:p.interpolation='LINEAR'


def seals():
    """Compressed bulb, fine dirt trap beside it and uneven weather caulk. No exposed wall holes."""
    rng=random.Random(SEED+10)
    material('sealant',(.167,.151,.127),.598,.024,1.211,47)
    g=Group('caulk and bulb')
    for s in (-1,1):
        y=-.005
        x=s*(EDGE+.135)
        path=[(x+rng.uniform(-.002,.002),y+rng.uniform(-.002,.002),FLOOR+i*(HEAD-FLOOR)/SEAL_STEPS)
             for i in range(SEAL_STEPS+1)]
        g.pipe(path,.0086,'sealant',8)
        path=[(s*(EDGE+.006)+rng.uniform(-.0011,.0011),-.041-rng.uniform(.001,.003),FLOOR+.022+i*(HEAD-.08-FLOOR)/SEAL_STEPS)
             for i in range(SEAL_STEPS+1)]
        g.pipe(path,.0053,'bitumen',8)
    g.pipe([(-.549+i*.0549,-.045,HEAD-.057-rng.uniform(-.001,.001)) for i in range(21)],.006,'bitumen',8)
    g.done()

def winter_seams():
    """Windward stipple of frozen powder and wet specks where it meets the warm skin."""
    rng=random.Random(SEED+41)
    g=Group('rime on return')
    # windward upright. Attach every growth to its metal seam
    for x,y in [(-.657,-.063),(-.55,-.063),(.551,-.063)]:
        for j in range(14 if x<0 else 6):
            z=rng.choice([rng.uniform(.25,.584),rng.uniform(.371,2.28),rng.uniform(2.19,2.39)])
            for i in range(rng.randint(5,12)):
                h=z+i*rng.uniform(.004,.009)
                r=rng.uniform(.0014,.0046)
                if h<.363:r*=1.9
                granule(g,(x+rng.uniform(-.002,.002),y+.0006,h),(r,r*.782,r*1.43),
                        rng.choice(['firn','wet ice','snow']),rng,5,2,.38)
    for j in range(55):
        x=rng.uniform(-.37,.499)
        z=rng.choice([.238,.548,.552])
        if abs(x)<.275 and rng.random()>.36:continue
        r=rng.uniform(.002,.005)
        granule(g,(x,KICK+.0012,z),(r*1.71,r,r*.81),rng.choice(['firn','wet ice','slush']),rng,6,2,.23)
    g.done()


def condensation():
    """A few thawing runs on the skin. Bodies never detach. The narrow trails
    extend to follow their tips in local Z, including at out-of-order samples."""
    m=material('liquid',(.724,.791,.753),.115,.018)
    p=principled(m)
    p.inputs['Transmission Weight'].default_value=.895
    p.inputs['IOR'].default_value=1.333
    p.inputs['Coat Weight'].default_value=.19
    m=material('wet paint',(.091,.137,.072),.238,.061,.36,39)
    p=principled(m)
    p.inputs['Coat Weight'].default_value=.55
    for j,(x,h,end,when) in enumerate(RILLS):
        g=Group('melt run '+str(j),origin=(XC+x,FACE,h))
        g.lathe((0,0,0),[(-.008,.001),(-.007,.0033),(-.004,.0046),(.001,.0041),(.009,.0017),(.016,.0008)],'liquid',10)
        tip=g.done()
        # Build the wet track along the rolled surface. The curve clips itself at
        # the drop position, so the part already on the door stays absolutely still.
        name=P+'capillary trail '+str(j)
        cv=bpy.data.curves.new(name,'CURVE')
        cv.dimensions='3D'
        cv.bevel_depth=.00102
        cv.bevel_resolution=1
        cv.bevel_factor_mapping_end='SPLINE'
        cv.materials.append(M['wet paint'])
        spl=cv.splines.new('POLY')
        n=49
        spl.points.add(n)
        def drift_x(d):
            return .002*sin(53*d+3*j)+.0023*sin(17*d+2*j)+.0007*sin(152*d*j+.4)
        for i,point in enumerate(spl.points):
            d=(h-end)*i/n
            point.co=(drift_x(d),0.,-d,1.)
            point.radius=.94+.35*sin(i*1.78+j*1.3)+.31*cos(3*j+i*.73)
        wet=link('wet track '+str(j),cv)
        wet.location=(XC+x,FACE+.00031,h)
        last=0
        motion=[(1,.006),(when,.017),(when+5,.09),(when+11,.294),
                 (when+19,.335),(when+25,.403),(when+34,.741),(when+41,.954),(120,1.)]
        for f,k in enumerate(np.interp(np.arange(1,121),*zip(*motion)),1):
            t=(h-end)*k
            tip.location.z=h-t
            tip.location.x=XC+x+drift_x(t)
            tip.scale.z=1.+min(.82,(k-last)*13.5)
            cv.bevel_factor_end=k
            tip.keyframe_insert(data_path='location',index=2,frame=f)
            tip.keyframe_insert(data_path='location',index=0,frame=f)
            tip.keyframe_insert(data_path='scale',index=2,frame=f)
            cv.keyframe_insert(data_path='bevel_factor_end',frame=f)
            last=k
        for ob in (tip,cv):ob.animation_data.action.name=ob.name+' thaw'
    g=Group('beads along metal seams')
    rng=random.Random(SEED+626)
    for i in range(DOOR_BEADS):
        if i<57:
            x,y,z=rng.uniform(-.465,.486),KICK,rng.choice([.246,.534])+rng.uniform(-.009,.009)
        elif i<109:
            x,y,z=rng.choice((-.492,-.377,.312,.484))+.014*rng.uniform(-1,1),FACE,rng.choice(HINGES)-rng.uniform(.086,.194)
        else:
            x,y,z=rng.uniform(-.205,.38),FACE,rng.choice([1.822,1.435,1.239])-rng.uniform(.002,.034)
        r=rng.uniform(.0012,.0034)
        granule(g,(x,y+.00081,z),(r,r,r*rng.uniform(1.,1.7)),'liquid',rng,7,3,.093)
    g.done()
    # Minute hanging beads catch bright sodium reflections beneath the cool rim.
    g=Group('lantern dew',origin=base.LAMP)
    for j in range(LAMP_DROPS):
        a=rng.uniform(2.98,4.32)
        r=rng.uniform(.0017,.0048)
        g.lathe((.219*cos(a),.219*sin(a),.042),[(-r*3,.001),(-r*2.4,r*.81),(-r*2,r),(-r,r*.81),(0,r*1.074),(.003,r)],'liquid',9)
    g.done()

def torn_foil():
    """Little tongues of the previous inspection sticker are trapped under the renewed one."""
    g=Group('adhesive remains and lift')
    rng=random.Random(SEED+345)
    # thin foil triangles backed by dry pressure-sensitive gum
    x0=-.232
    for i in range(9):
        x=x0+i*.008+rng.uniform(-.003,.003)
        h=rng.uniform(.003,.015)
        y=FACE-.0003
        g.faces([(x,y,1.135),(x+.009,y,1.135),(x+.006,y,1.13-h),(x+.003,y,1.13-h*.84)],
                [(0,3,2,1)],'varnish' if i%4 else 'danger')
        if i in (1,3,4):
            g.faces([(x+.002,y-.0004,1.125),(x+.006,y-.0004,1.13-h),(x+.002,y-.005,1.115)],
                    [(0,2,1)],'chalk')
    g.done()

def sill_details():
    g=Group('sill fixings and tread polish')
    rng=random.Random(SEED+74)
    for x in [-.466,-.331,-.175,-.009,.153,.331,.45]:
        fastener(g,x,-.06,FLOOR+.043,.0048,'iron')
        g.cyl((x,-.117,FLOOR-.0019),.006,.005,'iron',12)
        g.cyl((x,-.117,FLOOR+.0001),.0046,.003,'spangle',6)
    for j in range(131):
        x=rng.uniform(-.439,.46)
        y=-.083-.013*rng.randint(0,3)
        z=FLOOR+.003+(y+.083)*.154
        g.box((x,y,z),(.006+rng.random()*.041,.003,.002),
              rng.choice(['nickel','pewter','burnt','varnish','iron']),(0,0,rng.uniform(-.106,.124)))
    g.done()



def tamper_contact():
    """Magnetic contact fitted after the closer. Its own feedthrough goes directly
    inside the building. The flexible armour clears the edge of the return."""
    material('phenolic',(.389,.348,.238),.448,.017,.92,67)
    x=.431
    g=Group('reed and magnet pads',.0011)
    g.box((x,-.067,2.434),(.156,.01,.053),'iron')
    g.box((x,-.046,2.354),(.139,.014,.067),'pewter')
    g.box((x,-.067,2.349),(.138,.041,.011),'iron')
    g.box((x,-.082,2.438),(.116,.03,.046),'phenolic')
    g.box((x,-.071,2.378),(.116,.032,.048),'jamb')
    g.box((x,-.085,2.379),(.119,.024,.044),'phenolic')
    g.done()
    g=Group('magnet potting and hardware')
    for h in (2.438,2.38):
        for i in (-1,1):
            fastener(g,x+i*.044,-.097,h,.005,'iron')
        g.box((x,-.097,h),(.047,.002,.012),'varnish')
        g.box((x,-.098,h),(.036,.0023,.007),'brass')
        g.box((x+.027,-.097,h),(.003,.0026,.035),'danger')
    for j in range(3):
        g.cyl((x+.059+j*.008,-.082,2.438),.014,.01,'iron' if j==0 else 'spangle',8,XAX)
    # Flush conduit sleeve and its own cable grip
    g.cyl((.731,-.008,2.362),.042,.025,'iron',28,OUT)
    g.cyl((.731,-.022,2.362),.032,.009,'pewter',26,OUT)
    for i in [-1,1]:fastener(g,.731+.023*i,-.028,2.362,.0048,'iron')
    g.lathe((.731,-.029,2.362),[(-.007,.019),(.01,.019),(.018,.014),(.025,.011)],'iron',8,OUT)
    p0=Vector((.502,-.082,2.438))
    p1=Vector((.632,-.091,2.442))
    p2=Vector((.731,-.16,2.344))
    p3=Vector((.731,-.052,2.362))
    def arch(t):
        return p0*(1-t)**3+p1*3*t*(1-t)**2+p2*3*t*t*(1-t)+p3*t**3
    g.pipe([arch(t) for t in np.linspace(0,1,27)],.0081,'iron',11)
    for i in range(ARMOUR):
        t=(i+.5)/ARMOUR
        direction=arch(t+.002)-arch(t-.002)
        g.cyl(arch(t),.0092,.0033,'spangle' if i%7 else 'pewter',10,direction)
    g.done()
    g=Group('rime on contact')
    rng=random.Random(SEED+601)
    for i in range(14):
        r=rng.uniform(.0021,.0065)
        granule(g,(rng.uniform(.382,.464),rng.uniform(-.082,-.095),2.461),
                 (r*1.961,r,r*.91),'firn' if i%5==1 else 'snow',rng,7,3,.23)
    g.done()


# DOOR package entry point
def build():
    global collection,M,R,boltcount,lettering
    lettering=[]
    R=random.Random(SEED)
    boltcount=0
    collection=bpy.data.collections.new('DOOR')
    bpy.context.scene.collection.children.link(collection)
    M={}
    palette()
    fixture()
    door()
    trim()
    strap_hinges()
    closer()
    locks()
    padlock()
    signs()
    tag()
    conduit()
    step()
    snow()
    wear()
    jamb_finish()
    hardware_accents()
    repair_tape()
    seals()
    winter_seams()
    condensation()
    torn_foil()
    sill_details()
    tamper_contact()
    fit_lettering()
    print('DOOR fasteners',boltcount)
