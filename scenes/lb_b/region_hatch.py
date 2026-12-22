"""South pass, Guangdong. Blender 4.5, metres, north is inside.

Only build() creates data. The shared builders own the silhouettes, lamp powers,
lettering and survey. This module adds the wall, fittings, use wear and motion.
S1 sees the inside of the pass, S2 looks down on the elm. The counter image is
synthesized and packed during construction. No import or file paths on the farm.
"""
from math import sin, cos, pi, tau, radians, sqrt, exp
import random
import bpy
import base as b
import shared as s

PREFIX='HATCH_'
SEED=19860918
PERIOD=3.8*24
SWING=1.4
SWING_ZERO=38.8  # Negative peak at frame 16 eases the initial west-jamb occlusion.
FRONT_HALF=b.HALF_ROOM+b.WALL
IN,OUT=b.FRONT_IN,b.FRONT_OUT
LOW,TOP=b.OPEN_LOW,b.OPEN_HIGH
X=b.OPEN_X
RY=(0,pi/2,0)
RX=(-pi/2,0,0)

# Fittings and surface damage
ANCHORS=(-1.29,-.91,-.52,-.255,.218,.659,1.007,1.30)
BRACKETS=(1.195,2.179)
HINGES=(1.44,2.015)
COVERS=((1.61,1.429),(-1.644,1.626),(1.611,2.568))
UPPER_CLEATS=(-1.095,-.423,.338,.952)
UPPER_Z=(2.582,2.571,2.584,2.587)
BEADS=41
N_PAINT=26
N_STREAKS=13
FISSURE_SEED=573
NOTCHES=((-1,-1,1.114,.047,.0043),(-1,-1,1.318,.029,.0027),
         ( 1,-1,1.237,.036,.0045),( 1,-1,1.304,.021,.0035),
         (-1, 1,1.076,.053,.0056),(-1, 1,1.605,.036,.0031),
         ( 1, 1,1.281,.055,.0048),( 1, 1,1.871,.021,.0037))
CLEAT_Z=((1.559,1.872,2.245,2.438),(1.786,2.108,2.393,2.558))
PUTTY_Z=(1.122,1.565,1.654,2.081,2.289)
POST_CHIP_Z=(.974,1.084,1.277,1.625,1.731,1.977,2.153,2.312)
NOTCH_SEED=368
HEAD_CHIPS=15
TAPE_TURNS=7

# Elm growth rings, worn oil and local damage
ELM_SEED=41073
ELM_PIXELS=(4864,1280)
ELM_EXTENT=(3.16,.80)
KNOTS=( # centres, cross radii and inclination of branch (radians)
    (.399,-.226,.023,.012,-.41),(-1.028,.094,.040,.022,-.22),(-.72,-.363,.022,.011,.35),
    (-.19,-.241,.033,.014,-.24),(-.132,-.227,.007,.0041,.09),
    (.358,.032,.055,.027,.18),(.765,-.182,.024,.015,-.41),
    (1.011,-.131,.011,.007,-.13),(1.347,-.306,.051,.018,.86))
REPAIR=(-.628,-.413)
USE_SEED=8148
SCUFFS=79
DENTS=540
FIBRES=810
EDGE_SEED=291534
EDGE_DINGS=44
EDGE_DIVS=83
VARNISH_SCARS=33

# Under the overhang
CLAMPS=(-.492,.186,.936,1.322)
VALVE_X=-.187
PIPE_Y=.124
PIPE_Z=.223
REST_R=.113
STRIP_PITCH=.0097
REST_X=.037
BRUSH_X=.396
BRUSH_SEED=992
STRANDS=153
LOCK_X=1.063
KEY_X=.862
MINERAL_SPOTS=17
RIM_TIES=19
TAG_STEPS=25


# --- Assembly ----------------------------------------------------------------


def build():
    """Build in survey space. The single root carries all fixed shop fittings."""
    global col,frame,rng,bolts
    rng=random.Random(SEED)
    col=bpy.data.collections.new('HATCH')
    bpy.context.scene.collection.children.link(col)
    frame=s.hatch(prefix=PREFIX,collection=col)
    s.sign(prefix=PREFIX+'sign_',collection=col)
    pendants()
    walls()
    motion()

    palette()
    wash()
    bolts=Pieces("fixings")
    under_counter()
    shutter_iron()
    keeper_chain()
    electrics()
    lamp_trim()
    vitreous_enamel()
    hangers()
    gutters()
    finish_frame()
    chipped_beads()

    water_main()
    trivet()
    brush()
    keys()
    padlock()
    spares()

    sign_age()
    lacquer_weather()
    head_fittings()
    fractures()
    shutter_repair()
    splice()
    bolts.finish()
    patina()

    sill_finish()
    bullnose()
    dowels()
    fitted_repairs()
    old_tacks()
    split_fascia()
    wiping_cloth()
    binder()
    mobile_finishes()

def walls():
    # One manifold using a variable width cut, including the two sockets
    # where the ends of the elm are let into the reveals below the jambs.
    lime=s.plaster(PREFIX)
    Z=[b.ROAD_Z,LOW,b.SILL_TOP,TOP,b.CEILING+.10]
    w=b.SILL_X[1]
    edges=[-FRONT_HALF,-w,-X,X,w,FRONT_HALF]
    v=[]; f=[]; idx={}
    def vid(pt):
        if pt not in idx:
            idx[pt]=len(v)
            v.append(pt)
        return idx[pt]
    faces={}
    for i,x in enumerate(edges[:-1]):
        for j,z in enumerate(Z[:-1]):
            if (j==1 and 1<=i<=3) or (j==2 and i==2): continue
            x2,z2=edges[i+1],Z[j+1]
            ids=[vid((u,y,h)) for h in (z,z2) for u,y in ((x,OUT),(x2,OUT),(x2,IN),(x,IN))]
            for order in s._FACES:
                face=tuple(ids[k] for k in order)
                key=tuple(sorted(face))
                if key in faces: del faces[key]
                else: faces[key]=face
    o=s._mesh(PREFIX+'lime over brick',v,list(faces.values()),lime,parent=frame,col=col)
    s._bevel(o,.0035)
    box('inner rain ledger',bpy.data.materials[PREFIX+'end rail'],(0,IN+.015,2.72),
        (3.62,.038,.081),.004)

def pendants():
    for side in ('West','East'):
        p=PREFIX+side+'_'
        s.lamp(prefix=p,east=side=='East',collection=col)
        light=col.objects[p+'LAMP_filament']
        light.name=light.data.name=PREFIX+'LAMP_'+side
        for part in ('EMIT_opal','reflector'):
            bpy.data.materials[p+part].name=PREFIX+'EMIT_'+side+'_'+part.replace('EMIT_','')

def motion():
    pivot=col.objects[PREFIX+'sign_pivot']
    for i in range(17):
        pivot.rotation_euler.x=radians(SWING)*sin(i*tau/16)
        # The western eye is pulled a little deeper into the timber. A
        # slight twist keeps the panel hanging on both wire ends.
        pivot.rotation_euler.y=radians(-1.06+.82*sin(i*tau/16+.83))
        pivot.rotation_euler.z=radians(1.59*cos(i*tau/16+2.59))
        for axis in (0,1,2):
            pivot.keyframe_insert(data_path='rotation_euler',index=axis,frame=SWING_ZERO+i*PERIOD/16)
    act=pivot.animation_data.action
    act.name=PREFIX+'wind through pass'
    for fc in act.fcurves:
        fc.modifiers.new('CYCLES')


# --- Shared materials and small part builders --------------------------------


def palette():
    global paint,elm,iron,scale,black,ginger,zinc,brass,bone,rubber,old,putty,wirewood
    paint=bpy.data.materials[PREFIX+'shutter paint']
    elm=bpy.data.materials[PREFIX+'end rail']
    iron=bpy.data.materials[PREFIX+'angle iron']
    def mat(n,*a,**kw): return s._mat(PREFIX+n,*a,**kw)
    scale=mat('oiled iron','#68594B',.37,.64,43,.00037,wear='#9B6239',var=.68)
    black=mat('sunk holes','#211A17',.81)
    ginger=mat('orange scale','#824427',.73,.25,34,.0009,wear='#492D21',var=.55)
    zinc=mat('tool marks','#ADB0A2',.41,.78,65,.00024,wear='#6F4931',var=.48)
    brass=mat('finger polish','#C0974C',.29,.79,62,.00018,wear='#38514A',var=.55)
    bone=mat('crackle glaze','#C7B89A',.31,.03,40,.00014,wear='#6C5D47',coat=.38)
    rubber=mat('coal tar braid','#27221F',.61,.08,94,.00026,wear='#524537')
    old=mat('underpaint','#687B67',.59,.03,14,.00038,(2,1,.32),wear='#684737',var=.48)
    putty=mat('linseed filler','#B79A73',.61,0,79,.00049,wear='#795D39')
    wirewood=mat('planed meranti','#86583B',.47,0,16,.00038,(3,1,.25),wear='#AD9069',var=.55)

def box(name,material,position,size,r=.002,rot=s.ZERO,root=None,seg=2):
    o=s._box(PREFIX+name,root or frame,material,position,size,r,rot)
    if r: o.modifiers[0].segments=seg
    return o

def tube(n,m,pts,r,root=None,closed=False,res=1):
    o=s._wire(PREFIX+n,root or frame,m,pts,r,closed)
    o.data.bevel_resolution=res
    return o

def turned(n,m,pos,profile,rot=s.ZERO,N=16,root=None):
    return s._turn(PREFIX+n,profile,[m],pos,rot,root or frame,N=N)

def disc(n,m,pos,r,h,rot=RX,N=12,root=None):
    return s._disc(PREFIX+n,root or frame,m,pos,r,h,rot,N)

class Pieces:
    """Merge small static parts by function. Vertices in metres."""
    def __init__(self,name):
        self.name=name
        self.verts=[]; self.faces=[]; self.mats=[]; self.indices=[]
    def push(self,m,v,f):
        if m not in self.mats: self.mats.append(m)
        start=len(self.verts)
        self.verts.extend(v)
        self.faces.extend(tuple(start+i for i in face) for face in f)
        self.indices.extend([self.mats.index(m)]*len(f))
    def rivet(self,m,pt,r,shape,N=9,a=0):
        # Profile radius, depth from mounting plane. Camera side is north.
        x,y,z=pt; v=[]; f=[]
        for j,(rad,h) in enumerate(shape):
            for i in range(N):
                ang=a+tau*i/N
                v.append((x+rad*r*cos(ang),y+h*r,z-rad*r*sin(ang)))
                if j:
                    k=j*N+i; l=j*N+(i+1)%N
                    f.append((k-N,l-N,l,k))
        f.append(tuple(range(len(v)-N,len(v))))
        self.push(m,v,f)
    def finish(self,root=None,smooth=False):
        if not self.verts: return
        o=s._mesh(PREFIX+self.name,self.verts,self.faces,self.mats[0],parent=root or frame,col=col,smooth=smooth)
        for m in self.mats[1:]: o.data.materials.append(m)
        o.data.polygons.foreach_set('material_index',self.indices)
        return o

def screw(x,y,z,m=None,r=.006,missing=False,hexagon=False):
    a=rng.uniform(-pi,pi)
    r*=rng.uniform(.94,1.1)
    x+=rng.uniform(-.001,.001); z+=rng.uniform(-.001,.001)
    q=(x,y,z)
    if missing:
        bolts.rivet(ginger,q,r,[(1.1,-.12),(.84,.027)],10)
        bolts.rivet(black,q,r,[(.57,0),(.52,.06)],10)
        return
    bolts.rivet(scale if rng.random()>.18 else ginger,q,r,[(1.46,-.14),(1.46,.12),(1.37,.21)])
    if hexagon:
        bolts.rivet(m or zinc,q,r,[(1,.2),(1,.88),(.79,1.01)],6,a)
        bolts.rivet(scale,q,r,[(.55,.97),(.5,1.19)],9)
    else:
        bolts.rivet(m or zinc,q,r,[(1,.18),(.97,.38),(.75,.55)],10)
        bolts.push(black,[(x+r*(u*cos(a)-v*sin(a)),y+r*.57,z+r*(u*sin(a)+v*cos(a)))
                          for u,v in ((-.76,-.125),(-.76,.125),(.76,.125),(.76,-.125))],[(0,1,2,3)])

class Layers:
    def __init__(self,mat):
        self.nt=mat.node_tree
        self.links=self.nt.links.new
        self.p=self.nt.nodes.get('Principled BSDF')
        self.pos=self.node('NewGeometry').outputs['Position']
        self.xyz=self.node('SeparateXYZ',{0:self.pos}).outputs
    def set(self,target,arg):
        if isinstance(arg,str): arg=(*s.linear(arg),1.)
        if isinstance(arg,(int,float,tuple,list)): target.default_value=arg
        else: self.links(arg,target)
    def node(self,kind,values=None,**defaults):
        n=self.nt.nodes.new('ShaderNode'+kind)
        for key,v in defaults.items(): setattr(n,key,v)
        for key,v in (values or {}).items(): self.set(n.inputs[key],v)
        return n
    def op(self,op,a,b):
        return self.node('Math',{0:a,1:b},operation=op).outputs[0]
    def add(self,a,b): return self.op('ADD',a,b)
    def sub(self,a,b): return self.op('SUBTRACT',a,b)
    def mul(self,a,b): return self.op('MULTIPLY',a,b)
    def vop(self,op,a,b):
        return self.node('VectorMath',{0:a,1:b},operation=op).outputs[0]
    def scale(self,v,k): return self.vop('MULTIPLY',v,k)
    def offset(self,v,k): return self.vop('ADD',v,k)
    def mix(self,a,b,w,mode='MIX'):
        return self.node('MixRGB',{0:w,1:a,2:b},blend_type=mode).outputs[0]
    def mapping(self,v,lo,hi,a=0.,b=1.):
        return self.node('MapRange',{0:v,1:lo,2:hi,3:a,4:b}).outputs[0]
    def noise(self,f,stretch=None,coord=None,d=3.0,rough=.58,distort=0.,output=0):
        c=self.pos if coord is None else coord
        if stretch: c=self.scale(c,stretch)
        return self.node('TexNoise',{'Vector':c,'Scale':f,'Detail':d,'Roughness':rough,'Distortion':distort}).outputs[output]
    def ramp(self,v,stops):
        n=self.node('ValToRGB',{0:v})
        e=n.color_ramp.elements
        for i,(k,c) in enumerate(stops):
            row=e[i] if i<2 else e.new(k)
            row.position=k
            row.color=(*s.linear(c),1.) if isinstance(c,str) else (c,c,c,1.)
        return n.outputs[0]
    def bump(self,height,strength,distance,base=None):
        args={'Height':height,'Strength':strength,'Distance':distance}
        if base is not None: args['Normal']=base
        return self.node('Bump',args).outputs[0]
    def source(self,key): return self.p.inputs[key].links[0].from_socket
    def apply(self,color,rough,normal):
        for k,a in (('Base Color',color),('Roughness',rough),('Normal',normal)):
            self.set(self.p.inputs[k],a)
        if self.p.inputs['Coat Weight'].default_value: self.set(self.p.inputs['Coat Normal'],normal)
    def arrange(self):
        # Keep new graphs navigable in the shader editor.
        levels={}
        def visit(n,d):
            if levels.get(n,-1)>=d:return
            levels[n]=d
            for pin in n.inputs:
                for link in pin.links: visit(link.from_node,d+1)
        visit(self.nt.nodes.get('Material Output'),0)
        pos={}
        for n,l in sorted(levels.items(),key=lambda kv:kv[1]):
            n.location=(490-l*296,pos.get(l,320))
            pos[l]=n.location.y-({'BSDF_PRINCIPLED':1080,'TEX_NOISE':462,'VALTORGB':348,'NEW_GEOMETRY':418}.get(n.type,298))


# --- Locks, stays and old shutter hardware -----------------------------------


def under_counter():
    # A row of hand-cut bent plates supports the inside overhang.
    for i,x in enumerate(ANCHORS):
        w=rng.uniform(.041,.063)
        m=(scale,iron,scale,zinc,scale,iron,ginger,iron)[i]
        h=rng.uniform(.103,.168)
        box('angle drop',m,(x,IN+.003,LOW-h*.5),(w,.007,h),.0017)
        box('angle return',m,(x,.141,LOW-.004),(w,.092,.0075),.0012)
        # Tapered gussets, recessed from edge
        a=min(h-.03,.099)
        v=[(x+d,y,z) for d in (-.003,.003) for y,z in
            ((.096,LOW-.007),(.096,LOW-a),(.105,LOW-a),(.18,LOW-.017),(.18,LOW-.007))]
        f=[(4,3,2,1,0),(5,6,7,8,9)]+[(k,(k+1)%5,(k+1)%5+5,k+5) for k in range(5)]
        s._bevel(s._mesh(PREFIX+'forged web',v,f,m,parent=frame,col=col),.0013).modifiers[0].segments=1
        for k in (-1,1): screw(x+k*w*.292,IN+.0065,LOW-.028,scale,.005)
        screw(x,IN+.0065,LOW-h+.019,brass if i==3 else zinc,.008,hexagon=True)
    for i,(x,z,l) in enumerate(((.154,.644,.936),(.918,.497,.584))):
        angle=(-.018,.026)[i]
        box('lower repair batten',[elm,old][i],(x,IN+.009,z),(l,.020,.067),.0028,(0,angle,0))
        for dx in (-l/2+.034,-l*.16,l/2-.03):
            screw(x+dx,IN+.019,z-dx*angle+rng.uniform(-.008,.008),scale,.007,missing=i==0 and dx<-.26)

def barrel(x,y,z,hand,m,lock=False):
    # Slide and two closed loops plus separate keeper.
    for u,w in ((.028,.043),(.125,.122)):
        box('bolt bed',scale,(x+u*hand,y+.002,z),(w,.005,.052),.0014)
        for d in (-1,1):
            screw(x+hand*(u+(w/2-.012)*d),y+.0045,z+.017*d,brass,.004)
    for i,u in enumerate((.027,.079,.165)):
        p=(x+hand*u,y+.016,z)
        disc('strike box' if not i else 'barrel',m,p,.014,.028,RY,14)
        for side in (-1,1):
            disc('crimp',scale,(p[0]+side*.0125,p[1],z),.015,.0025,RY,12)
    disc('brass sliding lock' if lock else 'latch pin',m,(x+hand*.108,y+.016,z),.0078,.189,RY)
    disc('thumb piece',m,(x+hand*.136,y+.034,z),.006,.039,RX)
    disc('peened end',m,(x+hand*.136,y+.052,z),.010,.009,RX)

def stays(side,y):
    x=side*1.388
    z=1.803 if side==1 else 1.812
    m=brass if side==1 else scale
    # Folded flat against the uprights, stationary link with a seized rivet.
    box('hinge shoe',iron,(x,y+.005,z),(.063,.01,.066),.002)
    screw(x+.018,y+.01,z+.018,m,.0057)
    screw(x-.018,y+.01,z-.018,m,.0057)
    box('short stay',m,(x+.010*side,y+.014,z-.115),(.022,.007,.254),.0018,(0,-.087*side,0))
    box('folded tongue',scale,(x+.036*side,y+.022,z-.13),(.017,.007,.223),.0014,(0,.146*side,0))
    disc('stay axle',zinc,(x,y+.016,z),.012,.013)
    disc('stay swivel',m,(x+.020*side,y+.022,z-.227),.013,.019)
    screw(x+.020*side,y+.031,z-.227,zinc,.0065,hexagon=True)
    if side>0:
        px=x+.051; pz=z-.033
        # Riveted collar bridges the pin to the backer, past the hinge shoe.
        disc('catch foot',iron,(px,y+.004,pz),.018,.010,RX,14)
        disc('catch bush',scale,(px,y+.010,pz),.012,.006,RX,12)
        disc('split pin',brass,(px,y+.024,pz),.009,.034)
        catch=s._obj(PREFIX+'loose catch',None,(px,y+.037,pz),s.ZERO,frame,col)
        disc('loose eye',scale,s.ZERO,.013,.007,root=catch)
        tube('bent hook',brass,[(0,0,0),(.007,.002,-.092),(.014,.006,-.139),
            (.026,.006,-.149),(.038,.004,-.146),(.043,.003,-.133),(.040,.002,-.126)],.0046,catch)
        disc('cap',zinc,(px,y+.043,pz),.007,.005)
        for f in range(-2,125,2):
            gust=exp(-((f-29)/11)**2)+.78*exp(-((f-87)/15)**2)
            catch.rotation_euler.y=radians(-9+1.7*sin(f*.21)+gust*(6*sin(f*.73)+1.4*cos(f*1.11)))
            catch.keyframe_insert(data_path='rotation_euler',index=1,frame=f)
        catch.animation_data.action.name=PREFIX+'shiver'


def hinge_heights(side):
    for z,offset in zip(HINGES,((.055,.046) if side<0 else (-.013,.027))):
        yield z+offset

def keeper_chain():
    """A short disconnected safety chain left on the old western bolt.
    The top link encircles the thumb piece behind its mushroom cap."""
    x,y,z=-1.459,.158,BRACKETS[1]+.079
    root=s._obj(PREFIX+'keeper chain',None,(x,y,z),s.ZERO,frame,col)
    r=random.Random(73)
    for j in range(9):
        # Neighbouring links turn a quarter circle to pass through one another.
        yaw=.18+1.48*(j%2)+r.uniform(-.24,.24)
        w=.008 if j==0 else r.uniform(.0051,.0066)
        rad=.0117 if j==0 else .0101
        below=.009 if j==0 else .026+(j-1)*.0163
        pts=[]
        for k in range(16):
            a=tau*k/16
            dx=w*cos(a)
            pts.append((dx*cos(yaw),dx*sin(yaw),rad*sin(a)-below))
        m=brass if j in (0,8) else scale if j%3==0 else zinc
        tube('shackle link',m,pts,.00203,root,True,res=0)
    tube('keeper ring',brass,[(.0123*cos(a),.0089*cos(a),-.156+.0154*sin(a))
        for a in (tau*k/24 for k in range(24))],.00291,root,True)
    sway_tool(root,-2.7,.4,6.2,7.7)


def shutter_iron():
    for side in (-1,1):
        x=1.431*side
        y=IN+.027
        box('shutter ground',old if side==-1 else paint,(x,IN+.013,1.715),(.211,.028,1.59),.004)
        for i,z in enumerate(BRACKETS):
            z+=((-.066,.079) if side<0 else (-.033,.014))[i]
            barrel(side*1.323,y,z,side,(ginger if side<0 else scale) if i else zinc)
        for i,z in enumerate(hinge_heights(side)):
            m=scale if side<0 or i else zinc
            for j in (-1,1):
                xx=x+.046*j
                box('empty hinge leaf',m,(xx,y+.003,z),(.074,.006,.104),.002)
                for k in (-1,1):
                    screw(xx+.016*j,y+.006,z+k*.034,zinc,.007,missing=i==1 and k<0 and j==side)
                disc('knuckle',m,(x,y+.010,z+j*.027),.012,.050,s.ZERO,14)
            disc('stump',brass,(x,y+.01,z),.007,.128,s.ZERO,10)
        for i,z in enumerate((1.001,1.899,2.367)):
            if side<0 and i==0: continue
            z+=((0,.036,.061) if side<0 else (.023,-.028,-.039))[i]
            m=scale if side==1 and i!=1 else ginger
            ang=rng.uniform(-.085,.083)
            box('strap repair',m,(x,y+.003,z),(.182,.006,.056),.0018,(0,ang,0))
            for d in (-1,1):
                screw(x+d*.07,y+.006,z-d*.07*ang,zinc,.007,hexagon=True)
        stays(side,y)
    # Interior top catch just above the lintel, accessible with a pole.
    box('head strike ground',elm,(.74,.108,2.504),(.28,.04,.083),.004)
    barrel(.631,.128,2.504,1,brass,True)

def head_fittings():
    # Ledger scarf, a re-pinned joint and an old strip of black folded steel.
    box('ledger scarf',black,(-.517,.1242,2.719),(.004,.001,.076),.00036,(0,.26,0))
    box('ledger strap',scale,(-.522,.1256,2.72),(.225,.004,.042),.0016,(0,-.025,0))
    for j,x in enumerate((-.61,-.563,-.46,-.432)):
        screw(x,.1276,2.718+.006*(-1)**j,brass if j==1 else zinc,.006)
    for x in (-1.66,-1.298,-.852,-.207,.411,.916,1.407,1.668):
        z=2.72+rng.uniform(-.013,.013)
        screw(x,.124,z,scale,.008,hexagon=True)
    for x in (-1.152,-.719,.148,.799,1.13):
        z=2.398+rng.uniform(-.016,.016)
        disc('lintel peg',wirewood,(x,.109,z),.011,.0025,RX,14)
        screw(x,.1101,z,scale,.0046)
    # The bolt locks the folding keeper above the shutter runner.
    box('keeper tongue',iron,(.683,.122,2.455),(.024,.012,.124),.002)
    box('tongue channel',scale,(.683,.112,2.413),(.064,.017,.048),.002)
    disc('pivot barrel',brass,(.683,.128,2.413),.011,.054,RY,13)
    for sign in (-1,1):
        screw(.683+sign*.023,.121,2.426,zinc,.0054)
        disc('keeper boss',scale,(.683+sign*.023,.128,2.413),.013,.008,RY,12)
    # Two remnants of older U channels at the ends of the shutter track.
    for i,x in enumerate((-.972,.957)):
        m=ginger if i==0 else scale
        box('runner remnant',m,(x,.113,2.398),(.112,.011,.065),.0016,(0,.031-i*.067,0))
        box('runner lip',iron,(x,.124,2.374),(.113,.015,.012),.002)
        for sign in (-1,1):
            screw(x+.039*sign,.1188,2.408,scale,.0061)
        disc('runner hole',black,(x,.119,2.403),.011,.002)
    # Tape wound around one repair in the slackest span.
    for j in range(8):
        t=.42+j*.009
        xx=UPPER_CLEATS[1]+t*(UPPER_CLEATS[2]-UPPER_CLEATS[1])
        yy,zz=wire_sag(2,1,t)
        disc('cloth repair',rubber if j not in (2,6) else old,(xx,yy,zz),
             .0078-.0006*cos(j),.009,(0,pi/2+.105*cos(j*4),.17*sin(j)),10)


# --- Wiring, canopy and pendants ---------------------------------------------


def cleat(x,z,horizontal=False):
    # Paired porcelain bridge and round headed centre screw
    angle=(pi/2 if horizontal else 0.)+.041*sin(x*18+z*14)
    box('cleat foot',bone,(x,IN+.005,z),(.046,.011,.023),.004,(0,angle,0))
    box('cleat bridge',bone,(x,IN+.019,z),(.045,.010,.022),.003,(0,angle,0))
    screw(x,IN+.024,z,scale,.0046)

def switch(x,z,i):
    disc('timber pattress',wirewood,(x,IN+.008,z),.075,.021,RX,24)
    turned('porcelain rosette',bone,(x,IN+.017,z),
           [(0,0),(.058,0),(.061,.004),(.061,.014),(.055,.017),(.052,.033),(.048,.037),(.033,.039),(0,.039)],RX,32)
    for side in (-1,1):
        screw(x+.040*side,IN+.055,z,brass,.0057)
    if i!=2:
        disc('phenolic switch',rubber,(x,IN+.059,z),.028,.011,RX,20)
        disc('brass ferrule',brass,(x,IN+.066,z),.016,.006,RX,18)
        turned('toggle',rubber,(x,IN+.065,z),[(0,0),(.007,0),(.006,.012),(.011,.019),(.010,.026),(0,.028)],(-1.16 if i==0 else -1.94,0,0))
    else:
        disc('terminal lid',bone,(x,IN+.056,z),.039,.007,RX,24)
        screw(x,IN+.06,z,scale,.006)

def wire_sag(k,side,t):
    # Unequal tension in the two parallel wires. Keep out of the lock plate.
    slack=(.014,.012,.038,.011,.026)[k]+side*(.002,.001,.006,.003,.0025)[k]
    sin_t=sin(pi*t)
    y=IN+.014+.007*sin_t+.002*sin(t*tau)*sin_t
    z0,z1=(2.573,*UPPER_Z,2.568)[k:k+2]
    z=z0+(z1-z0)*t-side*.010-slack*4*t*(1-t)+.003*sin(2*tau*t+k)*sin_t
    return y,z

def electrics():
    for i,(x,z) in enumerate(COVERS): switch(x,z,i)
    # Old cloth twin from each switch to the fuse, slack between fixings.
    for i,(x,z0) in enumerate(COVERS[:2]):
        levels=CLEAT_Z[i]
        for z in levels: cleat(x,z)
        for sign in (-1,1):
            pts=[(x+.010*sign,IN+.014,z0)]
            for k,z in enumerate(levels):
                prev=pts[-1][2]
                for j in range(1,9):
                    t=j/8
                    pts.append((x+.010*sign+.006*sin(t*pi)*sin(k*7+sign*.51),
                        IN+.014+.010*sin(t*pi),prev+(z-prev)*t))
            if i:
                pts.extend([(x+.013*sign,IN+.014,2.57),(x+.026,IN+.014,2.573-sign*.010)])
                for k in range(5):
                    a,bx=[x+.026,*UPPER_CLEATS,COVERS[2][0]][k:k+2]
                    for j in range(1,13):
                        t=j/12
                        pts.append((a+(bx-a)*t,*wire_sag(k,sign,t)))
            else: pts.append((x+.01*sign,IN+.014,2.568))
            tube('loom',rubber if sign==1 else scale,pts,.0044)
    for x,z in zip(UPPER_CLEATS,UPPER_Z): cleat(x,z,True)
    for side in (-1,1):
        x=.83*side
        tube('batten supply',rubber,[(x,-.085,2.595),(x+.026,-.174,2.593),
             (x+.028,-.37,2.548),(x+.012,-.59,2.534),(x,-.66,2.538)],.0053)


def splice():
    """Disintegrating friction tape on the visible return from the switch."""
    x,z0=COVERS[0]
    a,bz=CLEAT_Z[0][:2]
    def strand(t):
        return (x+.01+.006*sin(t*pi)*sin(7+.51),
                IN+.014+.010*sin(t*pi),a+t*(bz-a))
    thread=s._mat(PREFIX+'tarred cotton','#776341',.72,.04,134,.00033,wear='#342F25')
    for j in range(9):
        t=.29+j*.026
        disc('old wrapping',rubber if j in (0,3,6,8) else thread,strand(t),
             .0068+.0005*sin(6.8*j),.0104,(-.08*cos(pi*t),.08*sin(j*2),0),9)
    pts=[]
    for j in range(53):
        xx,yy,z=strand(.309+.0023*j)
        phi=tau*j/11
        pts.append((xx+.0073*cos(phi),yy+.0073*sin(phi),z))
    tube('lashing',putty,pts,.00127,res=0)
    u,v,z=pts[-1]
    tube('frayed tie',thread,[pts[-1],(u+.006,v+.002,z+.006),(u+.012,v+.003,z+.002),
         (u+.021,v+.001,z-.027),(u+.03,v,z-.032)],.00135,res=0)
    # A tightening collet on the newer brass stay.
    ring=brass.copy()
    ring.name=PREFIX+'burnished stay'
    l=Layers(ring)
    grain=l.noise(74,d=3)
    pigment=l.mix(l.source('Base Color'),'#84724F',l.mapping(grain,.12,.73,.31,.76))
    l.apply(pigment,l.mapping(grain,.16,.73,.25,.52),l.source('Normal'))
    l.arrange()
    for ob in frame.children:
        if ob.name.startswith(PREFIX+'short stay') and ob.location.x>0:
            ob.data.materials[0]=ring
            for i,z in enumerate((1.732,1.704)):
                box('keeper crimp',scale if i==0 else zinc,(1.388+.087*(1.803-z),.131,z),
                    (.025,.0093,.0055),.001,(0,-.08+i*.027,0),seg=1)

def lamp_trim():
    # The factory flex is supplied long for insertion into the roof.
    for i,(x,y,z) in enumerate((b.WEST,b.EAST)):
        p=PREFIX+('West','East')[i]+'_'
        flex=col.objects[p+'flex']
        for pt in flex.data.splines[0].points:
            pt.co.z=.17+(pt.co.z-.17)*.76
        turned('ceramic pendant rose',bone,(x,y,2.505),
               [(0,0),(.016,0),(.02,.002),(.02,.01),(.036,.017),(.039,.023),(.039,.032),(.034,.037),(0,.037)],N=24)
        disc('cord bush',rubber,(x,y,2.502),.009,.012,s.ZERO)
        if not i:
            for j in range(TAPE_TURNS):
                disc('rag tape',rubber if j!=4 else old,(x+.004,y,2.366+j*.006),
                     rng.uniform(.007,.0086),.008,(.105*sin(j),-.134*cos(j),j),10)
        shade=col.objects[p+'shade']
        # Local losses on rolled enamel, paint peeled back to hot scale.
        shade.data.materials.append(ginger)
        shade.data.materials.append(scale)
        for center in ((26,51),(32,))[i]:
            for j in range(7,12):
                span=rng.randint(1,3) if j in (8,9,10) else 1
                for k in range(center-span,center+span):
                    shade.data.polygons[j*144+k].material_index=3+int(abs(k-center)<span and j>=8)
        for j in range(2):
            disc('socket binding ring',brass,(x,y,z+.136-j*.005),.028,.0028,s.ZERO,24)


def shade_sway(index,root,shade,lip):
    """Crimped shade moves slightly against the collar. The ceramic socket,
    filament and light origin keep their surveyed position."""
    axle=s._obj(PREFIX+('west' if not index else 'east')+' collar play',
                None,(0,0,.128),s.ZERO,root,col)
    for mesh in (shade,lip):
        mesh.parent=axle
        mesh.location.z-=.128
    # The western keeper has bent away on one side.
    for f in range(-3,127,3):
        phase=.162*f+2.19*index
        gust=.38+.73*exp(-((f-30-index*6)/19)**2)+.63*exp(-((f-85-index*4)/16)**2)
        axle.rotation_euler.x=radians((.68 if index else -1.33)+
            gust*(1.51*sin(phase)+.32*cos(f*.39)))
        axle.rotation_euler.y=radians((-.91 if index else 3.18)+
            gust*(1.98*cos(phase*.84)+.46*sin(phase*1.9)))
        for k in (0,1):
            axle.keyframe_insert(data_path='rotation_euler',index=k,frame=f)
    axle.animation_data.action.name=axle.name+' in draught'

def lacquer_weather():
    """Rain has leached rust from the iron eyes. Keep all brush strokes
    legible and use object coordinates to follow the rocking panel."""
    l=Layers(bpy.data.materials[PREFIX+'sign_lacquer'])
    local=l.node('TexCoord').outputs['Object']
    x,y,z=l.node('SeparateXYZ',{0:local}).outputs
    var=l.noise(31,(1.63,.78,.37),local,d=5,rough=.63)
    fibre=l.noise(41,(4.8,.58,.16),local,d=3)
    fine=l.noise(226,coord=local,d=2)
    run=l.mapping(l.add(var,l.mul(fibre,.73)),.948,1.14)
    top=l.mapping(l.add(z,l.mul(l.sub(var,.5),.37)),.006,.374)
    base=l.mix(l.source('Base Color'),'#D0885D',l.mul(.27,top))
    base=l.mix(base,'#4E2015',l.mul(run,.48))
    # Narrow meandering rain paths at unequal lengths below the two iron heads.
    displaced=l.add(x,l.mul(l.sub(var,.5),.029))
    near=l.op('ABSOLUTE',l.sub(l.op('ABSOLUTE',displaced,0),.105),0)
    end=l.mapping(x,-.065,.07,.116,.17)
    radius=l.mul(.0098,l.mapping(z,.146,.34,.19,1.))
    bleed=l.mul(l.mapping(l.sub(near,radius),.004,-.002),
         l.mul(l.mapping(l.sub(z,end),.01,.079),l.mapping(z,.354,.343)))
    base=l.mix(base,'#542819',l.mul(bleed,l.add(.17,l.mul(.74,fibre))))
    rough=l.op('MAXIMUM',.152,l.sub(l.source('Roughness'),l.mul(run,.27)))
    relief=l.bump(fine,.41,.00035,l.source('Normal'))
    l.apply(base,rough,relief)
    l.arrange()


def vitreous_enamel():
    for i,side in enumerate(('West','East')):
        p=PREFIX+side+'_'
        root=col.objects[p+'drop']
        shade=col.objects[p+'shade']
        m=shade.data.materials[0]
        l=Layers(m)
        obj=l.node('TexCoord').outputs['Object']
        cloud=l.noise(17,coord=obj,d=3,rough=.63)
        pits=l.noise(153,coord=obj,d=4)
        rubbed=l.mapping(l.add(cloud,l.mul(pits,.42)),.68,.89)
        tint=('#779672','#4E9283')[i]
        color=l.mix(l.source('Base Color'),tint,l.add((.245,.106)[i],l.mul(rubbed,.54)))
        # Specks of oxidised steel in damaged enamel and a tide of rust
        # just above the return where rain lingers.
        ht=l.node('SeparateXYZ',{0:obj}).outputs[2]
        rust=l.mapping(l.add(ht,l.mul(l.sub(cloud,.47),.027)),.052,.045)
        spots=l.mapping(l.add(l.noise(98,coord=obj,d=2),l.mul(.24,pits)),.862,.932)
        iron_oxide=l.ramp(pits,[(.24,'#37251F'),(.48,'#79452A'),(.81,'#B67846')])
        color=l.mix(color,iron_oxide,l.add(l.mul(.82,rust),spots))
        l.apply(color,l.mapping(cloud,.33,.68,.18,.386),l.bump(pits,.46,.00016,l.source('Normal')))
        l.p.inputs['Metallic'].default_value=.09
        l.p.inputs['Coat Weight'].default_value=.49
        l.p.inputs['Coat Roughness'].default_value=.114
        l.arrange()
        # The core controls the intensity. Only stain the reflector glaze seen
        # in direct view and puddles, leaving the power socket unlinked.
        r=Layers(shade.data.materials[1])
        coord=r.node('TexCoord').outputs['Object']
        ht=r.node('SeparateXYZ',{0:coord}).outputs[2]
        glaze=r.mapping(ht,.073,.038,1.,.635)
        soiled=r.noise(131,coord=coord,d=3)
        flecks=r.mapping(soiled,.326,.203,1.,.23)
        emission=next(n for n in r.nt.nodes if n.type=='EMISSION')
        tint=emission.inputs['Color']
        r.set(tint,r.mix(tuple(tint.default_value),r.mul(glaze,flecks),1.,'MULTIPLY'))
        r.arrange()
        # Pressed lips rarely run perfectly true. Roll and shadow change
        # laterally at two little dents, separate on the two pendants.
        def ripple(a):
            return (.00074*sin(5*a+1.4*i)+.00037*cos(11*a+.4)+.00021*sin(23*a)
                   +(.00341 if i else .00691)*exp(-175*(1-cos(a-(1.959 if i else 1.21)))))
        for k,v in enumerate(shade.data.vertices):
            if v.co.xy.length>.125:
                v.co.z+=ripple(k%144*tau/144)
        shade.data.update()
        # Interior edge of the roll exposed to the hot core.
        for j in range(144):
            f=shade.data.polygons[11*144+j]
            if f.material_index==2 and (j+13*i)%77 not in (1,2): f.material_index=1
        band=s._mat(p+'burnished lip','#978361',.313,.68,84,.00024,wear='#4C413A')
        lip=tube('tinned return',band,[(.1586*cos(a),.1586*sin(a),.0389+ripple(a))
             for a in (j*tau/112 for j in range(112))],.00096,root,True,res=0)
        shade_sway(i,root,shade,lip)
        # Moulded ridges above and below the brass socket ring.
        for j in (0,1):
            disc('gland ridge',rubber,(0,0,.177+j*.0044),.009-j*.0018,.0042,s.ZERO,14,root)
        disc('strain screw',zinc,(0,.026,.144),.003,.014,RX,9,root)
        # Light-grey cloth wrap over the splice on the west flex.
        if i==0:
            tube('splice thread',bone,[(.004+.008*cos(a),.008*sin(a),.278+.0012*a)
                 for a in (k*pi/9 for k in range(34))],.00082,root,res=0)

def hangers():
    pos=b.SIGN_POS
    root=col.objects[PREFIX+'sign_board']
    # Bolt both wires to a transverse batten between the side irons.
    box('menu bearer',elm,(pos[0],pos[1],2.531),(.414,.055,.069),.003,(.145,0,0))
    for sign in (-1,1):
        x=pos[0]+sign*.105
        hanger=next(o for o in root.children if 'hanger' in o.name and o.data.splines[0].points[0].co.x*sign>0)
        hanger.data.splines[0].points[-1].co.z=.478
        disc('anchor socket',iron,(x,pos[1],2.496),.016,.016,s.ZERO)
        disc('keeper nut',brass,(x,pos[1],2.482),.009,.015,s.ZERO,8)

def gutters():
    z=b.HOOD_LIP_Z; y=b.HOOD_LIP_Y
    # Lapped returns follow the valleys. End rolls are crimped around the sheet.
    for side in (-1,1):
        box('end cap',scale,(side*1.798,y+.034,z+.008),(.011,.077,.024),.003,(.145,0,0))
        x0=side*.67
        v=[]; f=[]
        for i in range(49):
            t=i/48
            x=x0+.30*(t-.5)
            sag=.003*sin(t*pi)*sin(5*pi*t+side)
            zz=z+.013*cos(x*tau/.10)
            for j,(dy,dz) in enumerate(((.042,.008),(-.003,.0015),(-.004,-.010),(.003,-.014),(.011,-.010))):
                v.append((x,y+dy+sag,zz+dz+min(1,j)*sag))
                if i*j:
                    q=len(v)-1
                    f.append((q-6,q-1,q,q-5))
        o=s._mesh(PREFIX+'crumpled flashing',v,f,scale,parent=frame,col=col,smooth=True)
        o.modifiers.new(PREFIX+'rolled lip','SOLIDIFY').thickness=.0015
    water=s._mat(PREFIX+'eave beads','#DBE4E3',.085)
    bs=water.node_tree.nodes['Principled BSDF']
    bs.inputs['Transmission Weight'].default_value=.96
    bs.inputs['IOR'].default_value=1.333
    profile=[(0,-1),(.71,-.72),(.98,-.26),(.91,.27),(.59,1.1),(.73,1.61),(0,1.7)]
    for j in range(BEADS):
        x=rng.randrange(-17,18)*.1+.05+rng.uniform(-.021,.021)
        r=rng.uniform(.0009,.00215)
        # Interpolate on the very same 16 straight segments per wave as
        # shared.hatch, then account for vertical gauge on the sloping tin.
        length=rng.uniform(.002,.027)
        stretch=rng.uniform(1,1.65)
        step=.1/16
        frac=(x/step)%1
        a=x-frac*step
        za=.013*cos(tau*10*a); zb=.013*cos(tau*10*(a+step))
        gauge=.0028*sqrt(1+((zb-za)/step)**2+(.19/1.3)**2)
        bottom=z+.19*length/1.3+za+frac*(zb-za)-gauge
        oo=turned('clinging bead',water,(x,y+length,bottom-r*stretch*.99),
            [(a*r,c*r) for a,c in profile],N=7)
        oo.scale.z=stretch


# --- Coatings, lost paint and settlement -------------------------------------


def wash():
    """Thin scrubbed green distemper with a failing skim coat at the plinth."""
    l=Layers(bpy.data.materials[PREFIX+'limewash'])
    x,y,z=l.xyz
    lime=l.source('Base Color')
    base=l.noise(3.8,(.9,.9,1.28),d=6,rough=.69)
    grain=l.noise(93,d=4,rough=.73)
    run=l.noise(23,(1,.71,.096),d=4)
    edge=l.add(l.mul(l.sub(grain,.5),.007),l.mul(l.sub(run,.5),.023))
    level=l.add(z,edge)
    # Three ages of paint, scraped through in the splash zone.
    tide=l.add(level,l.mul(l.sub(base,.5),.44))
    low=l.mapping(tide,.47,.23)
    bare=l.add(base,l.add(l.mul(run,.21),l.mul(grain,.27)))
    bare=l.add(bare,l.mul(low,.11))
    green=l.ramp(bare,[(.3,'#234038'),(.61,'#33574D'),(.79,'#547366'),
                       (.83,'#76907F'),(.845,'#455D54'),(.89,'#A59876'),(.95,'#9E927A')])
    green=l.mix(green,lime,l.mapping(bare,.885,.929))
    top=l.mapping(level,1.05,1.046)
    color=l.mix(lime,green,top)
    # Salt bloom at the old level of the water, vertical leaks from the sill.
    salt=l.sub(l.mapping(tide,.412,.395),l.mapping(tide,.39,.34))
    salt=l.mul(l.mapping(run,.32,.72),salt)
    color=l.mix(color,'#ACAA88',l.mul(salt,.43))
    color=l.mix(color,'#443C30',l.add(l.mul(low,.43),l.mul(l.mapping(level,.281,.127),.43)))
    color=l.mix(color,'#4B3624',l.mul(l.mapping(run,.59,.74),.44))
    # Hot blackened corner behind the west stove.
    soot=l.mul(l.mapping(x,-.38,-1.56),l.mapping(level,2.1,.66))
    color=l.mix(color,'#312527',l.mul(l.mul(soot,base),1.3))
    # Common brick, per-course variation inside substantial missing areas.
    miss=l.add(l.mul(l.mapping(tide,.33,.11),.12),l.add(base,l.mul(grain,.27)))
    loss=l.mul(l.mapping(miss,.801,.832),l.mapping(level,.79,.43))
    leak=l.mapping(l.add(l.mul(l.sub(run,.47),.32),x),.147,.53)
    spall=l.mapping(l.add(miss,l.mul(leak,.076)),.812,.839)
    loss=l.op('MAXIMUM',loss,l.mul(spall,l.mapping(level,.53,.298)))
    coords=l.node('CombineXYZ',{0:x,1:z,2:y}).outputs[0]
    coords=l.offset(coords,l.scale(l.noise(23,d=2,output=1),(.012,.018,.01)))
    brick=l.node('TexBrick',{'Vector':coords,'Scale':1.,'Color1':'#623F32','Color2':'#986346',
        'Mortar':'#847661','Mortar Size':.004,'Mortar Smooth':.7,'Brick Width':.235,'Row Height':.068})
    color=l.mix(color,brick.outputs[0],loss)
    color=l.mix(color,l.mapping(grain,.14,.84,.45,1.30),.73,'MULTIPLY')
    rough=l.mapping(l.add(l.mul(l.sub(base,.5),.64),l.mul(top,.3)),-.18,.49,.94,.54)
    bump=l.bump(l.sub(1,l.add(loss,l.mul(l.mul(loss,brick.outputs[1]),.34))),.81,.005,l.source('Normal'))
    bump=l.bump(grain,.71,.0011,bump)
    l.apply(color,rough,bump)
    l.arrange()

def scar(batch,m,x,y,z,rx,rz,n=19,rise=.0004,core=None,tilt=0):
    """Fractured flakes with a hairline lifted edge and optional older coat."""
    edge=[]
    v=[(x,y+rise,z)]
    phi=rng.uniform(0,tau)
    for j in range(n):
        a=(j+rng.uniform(-.31,.31))*tau/n
        r=rng.uniform(.65,1.1)+.17*cos(3*a+phi)+.10*sin(7*a)
        dx=rx*cos(a)*r
        edge.append((dx,rz*sin(a)*r+dx*tilt))
    v.extend((x+dx,y+rise*rng.uniform(.25,1.28),z+dz) for dx,dz in edge)
    v.extend((x+dx,y-rise*.6,z+dz) for dx,dz in edge)
    f=[]
    for i in range(n):
        j=i+1; k=(i+1)%n+1
        f.extend([(0,k,j),(j,k,k+n,j+n)])
    batch.push(m,v,f)
    if max(rx,rz)>.019 and n>=22:
        # A thin island of primer remains caught on one side of a chip.
        # The strip curls up at the torn ends then returns into the paint.
        for i in range(n):
            j=(i+1)%n
            if sin(i*1.76+phi)<-.24:continue
            verts=[]
            for k in (i,j):
                u,w=edge[k]
                width=.0023+.0015*sin(2.2*k+phi)
                h=sqrt(u*u+w*w)
                verts.append((x+u*(1.-.31*width/h),y+rise*1.56,z+w*(1.-.31*width/h)))
                verts.append((x+u*(1.+width/h),y-.00008,z+w*(1.+width/h)))
            batch.push(putty if i%5<2 else old,verts,[(0,2,3,1)])
    if core: scar(batch,core,x,y+rise*1.21,z,rx*.61,rz*.69,n,rise*.43,tilt=tilt)

def patina():
    f=Pieces('torn layers')
    for i in range(N_PAINT):
        side=rng.choice((-1,1))
        x=side*rng.uniform(1.345,1.505); z=rng.uniform(.98,2.465)
        scar(f,rng.choice((wirewood,elm,old)),x,IN+.027,z,rng.uniform(.005,.016),
             rng.uniform(.011,.063),22,.00068,wirewood if i%3==1 else None)
    # Local edge failures in the green trim, lower chips where trays strike.
    for i,z in enumerate(POST_CHIP_Z):
        side=(-1,1)[i%2]
        x=side*(1.238 if i%3 else 1.303)
        scar(f,old,x,.1101,z,.008,.049,23,.00047,wirewood)
        for j in range(4):
            scar(f,wirewood,x+rng.uniform(-.003,.003),.1101,z+rng.uniform(-.051,.051),.002,.011,11,.00032)
    for z in PUTTY_Z:
        x=rng.choice((-1,1))*rng.uniform(1.355,1.508)
        scar(f,putty,x,IN+.027,z,.006,.0067,17,.00071)
    for i in range(HEAD_CHIPS):
        x=rng.uniform(-1.14,1.14)
        scar(f,rng.choice((old,elm)),x,.1092,rng.uniform(2.359,2.43),rng.uniform(.01,.057),.005,22,.00045,wirewood)
    for i in range(N_STREAKS):
        x,y,z=(rng.choice(ANCHORS)+rng.uniform(-.019,.019),IN,.762) if i<8 else (
            rng.choice((-1,1))*rng.uniform(1.37,1.50),IN+.027,rng.choice(BRACKETS+HINGES)-.016)
        for k in range(2):
            length=rng.uniform(.073,.219)
            w=rng.uniform(.002,.01)
            v=[]
            cx=x+rng.uniform(-.008,.008)
            for j in range(17):
                t=j/16
                cx+=rng.uniform(-.0018,.0018)
                half=w*(1-t*.93)*rng.uniform(.39,1.22)
                v.extend((cx+side*half,y+.00016+.000075*k,z-t*length) for side in (-1,1))
            f.push(wirewood if k==0 else ginger,v,[(j,j+1,j+3,j+2) for j in range(0,32,2)])
    f.finish()
    for i,o in enumerate(sorted((o for o in frame.children if o.name.startswith(PREFIX+'apron')),key=lambda ob:ob.location.x)):
        o.location.y+=rng.uniform(-.0025,.0025)
        o.rotation_euler.z=rng.uniform(-.012,.012)
        if i in (5,13):
            o.data.materials[0]=old if i==5 else wirewood
            o.location.z+=rng.uniform(-.007,-.002)
    split=Pieces('end checks')
    for x in (-.75,.043,.82):
        v=[]
        for j in range(28):
            t=j/27
            offset=.002*cos(10*t)+rng.uniform(-.0011,.0011)
            w=.000025+.003*sin(pi*t)**.6
            v.extend((x+.19*t,.178+offset+d*w,LOW-.00016) for d in (-1,1))
        split.push(black,v,[(i,i+2,i+3,i+1) for i in range(0,54,2)])

    split.finish()

def chipped_beads():
    r=random.Random(NOTCH_SEED)
    for o in frame.children:
        if not o.name.startswith(PREFIX+'fillet'):continue
        x,y,z0=o.location
        sx=1 if x>0 else -1
        sy=1 if y>0 else -1
        cuts=[(z,h,d) for u,v,z,h,d in NOTCHES if sx==u and sy==v]
        a,b0,c=(abs(v) for v in o.data.vertices[0].co)
        radius=o.modifiers[0].width
        layers=[(-c,radius-.0001),(-c+.001,.00076),(-c+radius,0.),(c-radius,0.),(c-.001,.00076),(c,radius-.0001)]
        for z,h,d in cuts:
            for j in range(13): layers.append((z-z0+h*(j-6)/6,0))
        verts=[]; faces=[]; slots=[]
        for i,(zz,shrink) in enumerate(sorted(layers)):
            depth=sum(d*max(0.,1-abs((zz+z0-z)/h)**1.37) for z,h,d in cuts)
            for k,(ux,uy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                for j in range(4):
                    theta=(k+j/3)*pi/2
                    px=ux*(a-radius)+(radius-shrink)*cos(theta)
                    py=uy*(b0-radius)+(radius-shrink)*sin(theta)
                    wear=0.
                    if ux*sx==-1 and uy*sy==1:
                        wear=depth*r.uniform(.68,1.16)
                        px+=sx*wear*(.38+.68*abs(cos(theta)))
                        py-=sy*wear*(.31+.61*abs(sin(theta)))
                    verts.append((px,py,zz))
                    if i:
                        m=(i-1)*16+k*4+j
                        n=(i-1)*16+(4*k+j+1)%16
                        faces.append((m,n,n+16,m+16))
                        slots.append(1 if wear>.00068 and j!=3 else 0)
        faces.extend([tuple(reversed(range(16))),tuple(range(len(verts)-16,len(verts)))])
        slots.extend([0,0])
        o.modifiers.clear()
        o.data.clear_geometry()
        o.data.from_pydata(verts,[],faces)
        o.data.materials.append(wirewood)
        o.data.polygons.foreach_set('material_index',slots)
        o.data.polygons.foreach_set('use_smooth',[not t for t in slots])
        o.data.update()

def worn_edge(mat,axis='Z',profile='frame'):
    # Generated coordinates tag the carpentry edges. Object noise follows
    # each piece through the swing, while broad grime settles at the foot.
    l=Layers(mat)
    coords=l.node('TexCoord')
    local=coords.outputs['Object']
    xx,yy,zz=l.node('SeparateXYZ',{0:coords.outputs['Generated']}).outputs
    across,along=(xx,zz) if axis=='Z' else (zz,xx)
    atedge=l.op('MINIMUM',across,l.sub(1,across))
    end=l.op('MINIMUM',along,l.sub(1,along))
    edge=l.op('MINIMUM',l.op('MAXIMUM',atedge,l.op('MINIMUM',yy,l.sub(1,yy))),l.mul(end,6))
    size=(4.5,3.1,.61) if axis=='Z' else (.51,3.8,4.5)
    under=l.noise(5,(2,2,1) if axis=='Z' else (1,1,2),coord=local,d=6,rough=.731)
    striae=l.noise(24,size,local,d=5,rough=.644)
    micro=l.noise(241,coord=local,d=3)
    scale=l.add(l.mul(under,.46),l.add(l.mul(striae,.39),l.mul(micro,.15)))
    rubbed=l.mapping(edge,.145,.025)
    cut=l.add(scale,l.mul(rubbed,.128))
    if profile=='sign':
        # Thin red mineral paint, pale ground just peeping through on handled edges.
        cut=l.add(scale,l.mul(l.mapping(edge,.062,.001),.136))
        lost=l.mapping(cut,.679,.731)
        substrate=l.ramp(striae,[(.22,'#5E3319'),(.546,'#90643D'),(.73,'#C89555')])
        base=l.source('Base Color')
        faded=l.mix(base,l.mapping(under,.25,.76,.55,1.29),.81,'MULTIPLY')
        coat=l.mix(faded,substrate,lost)
        foot=l.mapping(l.add(zz,l.mul(striae,.046)),.159,.028)
        coat=l.mix(coat,'#52251F',l.mul(foot,.38))
    else:
        lost=l.mapping(cut,.653,.682)
        old=l.mapping(cut,.609,.633)
        historic=l.ramp(striae,[(.22,'#34453A'),(.57,'#718269'),(.8,'#B4AC7B')])
        substrate=l.ramp(striae,[(.17,'#3E2D21'),(.48,'#715334'),(.77,'#A98256')])
        base=l.source('Base Color')
        base=l.mix(base,l.mapping(under,.26,.71,.53,1.48),.93,'MULTIPLY')
        coat=l.mix(l.mix(base,historic,old),substrate,lost)
        foot=l.mapping(l.add(along,l.mul(under,.141)),.237,.068)
        coat=l.mix(coat,'#3B2C22',l.mul(foot,.68 if axis=='Z' else .24))
    if axis=='X':
        lip=l.mapping(l.add(zz,l.mul(l.sub(under,.51),.26)),.135,.019)
        salt=l.mapping(l.add(striae,l.mul(micro,.33)),.611,.799)
        coat=l.mix(coat,'#9C8155',l.mul(salt,lip))
    coat=l.mix(coat,l.mapping(micro,.22,.8,.41,1.61),.64,'MULTIPLY')
    rough=l.add(l.mapping(striae,.24,.72,.41,.67),l.mul(lost,.11))
    rough=l.sub(rough,l.mul(rubbed,.103))
    height=l.add(l.mul(under,.35),l.sub(striae,l.mul(lost,.54)))
    n=l.bump(height,.76,.0007,l.source('Normal'))
    n=l.bump(micro,.47,.00054,n)
    l.apply(coat,rough,n)
    l.arrange()

def metal_age():
    # Make plate pairs chemically similar but without repeat marks at the
    # same screw on each plate. mobile_finishes rebinds moving trim locally.
    for m in (scale,iron,zinc,ginger):
        l=Layers(m)
        for node in list(l.nt.nodes):
            if node.type=='TEX_COORD':
                for link in list(node.outputs['Object'].links):
                    l.links(l.pos,link.to_socket)
        fine=l.noise(169,d=5,rough=.69)
        pit=l.mapping(fine,.584,.691)
        rough=l.add(l.mul(l.source('Roughness'),.92),l.mul(.33,pit))
        pigment=l.mix(l.source('Base Color'),'#442D24',l.mul(.67,pit))
        l.apply(pigment,rough,l.bump(fine,.7,.00068,l.source('Normal')))
        l.arrange()

def mobile_finishes():
    # Fastidious close work on the fixes and chips follows the sign, the
    # loose catch and the keys. Never let a fixed texture slide under a prop.
    mobile={}
    for root in col.objects:
        if not root.animation_data: continue
        for o in [root,*root.children_recursive]:
            if o.type not in ('MESH','CURVE'): continue
            for j,m in enumerate(o.data.materials):
                if m not in (scale,ginger,zinc,iron):continue
                if m not in mobile:
                    mobile[m]=m.copy()
                    mobile[m].name=m.name+' local'
                    nt=mobile[m].node_tree
                    tc=next(n for n in nt.nodes if n.type=='TEX_COORD')
                    for n in list(nt.nodes):
                        if n.type!='NEW_GEOMETRY':continue
                        for link in list(n.outputs['Position'].links):
                            nt.links.new(tc.outputs['Object'],link.to_socket)
                o.data.materials[j]=mobile[m]


def finish_frame():
    # Separate horizontal grain for the head, no movement of survey parts.
    rail=paint.copy(); rail.name=PREFIX+'horizontal wash'
    for n in rail.node_tree.nodes:
        if n.type=='VECT_MATH' and n.operation=='MULTIPLY':
            n.inputs[1].default_value=(.23,1.,2.)
    for obj in frame.children:
        if obj.name.startswith((PREFIX+'lintel',PREFIX+'crossrail')): obj.data.materials[0]=rail
        if obj.name.startswith(PREFIX+'fillet') and obj.location.y>0:
            obj.data.materials[0]=old if obj.location.x>0 else wirewood
        if obj.name.startswith(PREFIX+'apron'):
            obj.modifiers[0].segments=1
    worn_edge(rail,'X')
    for mat in (paint,old): worn_edge(mat)
    metal_age()
    # The folded shutter has a tongue/groove division at the hinge axes.
    for side in (-1,1):
        x=side*1.431
        box('shadow in tongue',black,(x,IN+.0272,1.712),(.0035,.0007,1.568),.00022)
        box('raised tongue',elm,(x+.003,IN+.0275,1.716),(.0021,.0014,1.574),.0006)
        for z in hinge_heights(side):
            for hand in (-1,1):
                disc('hinge cap',scale,(x,IN+.037,z+.061*hand),.010,.005,s.ZERO,12)
                disc('grease ring',iron,(x,IN+.037,z+.027*hand),.013,.003,s.ZERO,12)
            for d in (-1,1):
                box('leaf bridge',scale,(x+.008*d,IN+.030,z+d*.028),(.016,.006,.042),.0011)
    for o in frame.children:
        if o.name.startswith(PREFIX+'empty hinge leaf'):
            o.rotation_euler.y+=rng.uniform(-.026,.021)
        if o.name.startswith(PREFIX+'bolt bed'): o.rotation_euler.y+=rng.uniform(-.019,.016)
        if o.name.startswith(PREFIX+'bolt.'):
            x,y,z=o.location
            if y>0:screw(x,.114,z,brass,.0057)

def sign_age():
    p=PREFIX+'sign_'
    pivot=col.objects[p+'pivot']
    # Raised rice paint beds into the lacquer. The shared strokes are
    # untouched in plan. Both the front and reverse travel with the pivot.
    for o in pivot.children:
        if o.name.startswith(p+'brush'):
            paint_film=o.modifiers.new(PREFIX+'built-up paint','SOLIDIFY')
            paint_film.thickness=.00077
            paint_film.offset=0
    worn_edge(bpy.data.materials[p+'lacquer'],profile='sign')
    l=Layers(bpy.data.materials[p+'chalk'])
    pos=l.node('TexCoord').outputs['Object']
    flake=l.noise(172,(1.07,1.,.79),pos,d=4,rough=.72)
    brush=l.noise(45,(1.,1.,4.),pos,d=4)
    lost=l.mapping(l.add(flake,l.mul(.45,brush)),.877,.953)
    color=l.mix(l.source('Base Color'),'#B03322',lost)
    l.apply(color,l.source('Roughness'),l.bump(flake,.56,.00022,l.source('Normal')))
    l.arrange()
    marks=Pieces('sign bruises')
    for side in (-1,1):
        x=side*.105
        # Enlarged washers behind swinging wire studs; crushed wood below.
        disc('stud washer',brass,(x,.0154,-.04),.013,.0028,RX,18,pivot)
        disc('pin head',scale,(x,.020,-.04),.006,.0038,RX,9,pivot)
        disc('bolt slit',black,(x,.022,-.04),.002,.0009,RX,7,pivot)
        for k in range(3):
            scar(marks,ginger,x+rng.uniform(-.006,.006),.01408,-.054,.002,rng.uniform(.007,.022),24,.00026)
        for i in range(19):
            x=side*rng.uniform(.142,.151)
            z=rng.choice([rng.uniform(-.748,-.622),rng.uniform(-.259,-.046),rng.uniform(-.731,-.066)])
            scar(marks,rng.choice((wirewood,ginger,elm)),x,.01406,z,rng.uniform(.0007,.003),
                 rng.uniform(.002,.009),11,.00019)
        for i in range(11):
            scar(marks,elm,rng.uniform(-.138,.138),.01404,rng.uniform(-.753,-.747),
                 rng.uniform(.002,.009),.0019,13,.00012)
    marks.finish(pivot)

def fractures():
    # Fine interrupted fissures in the lime over two displaced header fixings.
    r=random.Random(FISSURE_SEED)
    pieces=Pieces('spalled plaster')
    def branch(x,z,a,length,w,canfork):
        heading=a
        v=[]
        n=max(4,int(length/.008))
        for j in range(n+1):
            t=j/n
            if j:
                a+=r.uniform(-.63,.62)+.33*(heading-a)
                x+=cos(a)*(length/n); z+=sin(a)*(length/n)
            width=.000032+w*((1-t)**.68)*r.uniform(.53,1.32)
            v.extend([(x-width*sin(a),IN+.00018,z+width*cos(a)),
                      (x+width*sin(a),IN+.00018,z-width*cos(a))])
            if canfork and r.random()<.119 and width>.00018:
                branch(x,z,a+r.choice([-1.,1.])*r.uniform(.48,.81),r.uniform(.031,.078),width*.62,False)
        pieces.push(earth,v,[(j,j+2,j+3,j+1) for j in range(0,2*n,2)])
    earth=s._mat(PREFIX+'cracked lime','#68563D',.87,0,107,.00024,wear='#4E3B2D')
    for x,z,a,length in ((-1.56,2.694,-1.47,.219),(-.51,2.692,-1.05,.197),(.419,2.705,-1.41,.213),
            (1.626,1.396,-1.122,.287),(-1.604,1.589,-1.77,.148),(.02,.644,-1.94,.282),
            (.873,.522,1.286,.27)):
        branch(x,z,a,length,.0016,True)
        for j in range(9):
            scar(pieces,putty if j%2 else earth,x+r.uniform(-.04,.04),IN+.00018,z+r.uniform(-.043,.024),
                 r.uniform(.001,.006),r.uniform(.002,.011),9,.00054)
    pieces.finish()


# --- Ring-porous elm, counter edge and joinery -------------------------------


def growth():
    import numpy as np
    width,height=ELM_PIXELS
    dx,dy=ELM_EXTENT
    r=np.random.default_rng(ELM_SEED)
    x=(np.arange(width,dtype=np.float32)[None,:]+.5-width*.5)*(dx/width)
    y=(np.arange(height,dtype=np.float32)[:,None]+.5-height*.5)*(dy/height)+b.SILL_POS[1]
    shape=(height,width)
    # Smooth irregular path of the pith, with tangential drift and flares.
    def spline(t,count):
        p=r.standard_normal(count).astype(np.float32)
        u=(t%1)*(count-3)+1
        k=np.floor(u).astype(np.int32)
        u=u-k.astype(np.float32)
        a,b0,c,d=p[k-1],p[k],p[k+1],p[k+2]
        return b0+.5*u*((c-a)+u*((2*a-5*b0+4*c-d)+u*(3*(b0-c)+d-a)))
    curl=.0051*np.sin(5.1*x+6*y)+.00115*np.cos(15.33*x-8*y)+.00061*np.sin(26*x+3.3*y)
    deflect=np.zeros(shape,dtype=np.float32)
    knurl=np.zeros_like(deflect)
    cheek=np.zeros_like(deflect)
    for cx,cy,rx,ry,ang in KNOTS:
        ix=np.where(np.abs(x[0]-cx)<rx*9)[0]
        iy=np.where(np.abs(y[:,0]-cy)<ry*6)[0]
        area=np.s_[iy.min():iy.max()+1,ix.min():ix.max()+1]
        u=x[:,area[1]]-cx
        v=y[area[0],:]-cy
        ux=(u*cos(ang)-v*sin(ang))/rx
        uy=(u*sin(ang)+v*cos(ang))/ry
        d=np.sqrt(ux*ux+uy*uy)*(1+.042*np.sin(ux*5+8*uy)+.033*np.cos(uy*11))
        # Fibres flare away from a branch and pinch together downstream.
        filt=np.exp(-((u/(rx*3.5))**2+(v/(ry*2.34))**2))
        deflect[area]-=1.4*ry*filt*np.tanh((v+.085*u)/ry)
        envelope=np.clip((1.18-d)*4.9,0.,1.)
        rings=np.cos(18*d+1.5*np.sin(ux*3)+2*uy)
        split=np.exp(-((uy-.07*np.sin(6*ux))/.11)**2)
        knurl[area]+=envelope*(.41+.176*rings+.47*split+.1*np.cos(uy*4+ux*2))+.35*np.exp(-((d-1.09)*14)**2)
        cheek[area]+=filt*(1.-envelope)
    bent=y+curl+deflect
    axial=x/dx+.5
    drift=spline(axial,12)*.0023+spline(axial,40)*.00035
    radius=np.sqrt((bent+.093+.013*np.sin(3*x+1.3))**2+
                   (.182+.014*np.sin(x*5-1.2)+drift+.034*bent)**2)
    # Considerably different widths of earlywood and darker latewood each year.
    widths=r.uniform(.0020,.0057,256)
    boundaries=np.cumsum(widths)
    year=np.interp(radius,boundaries,np.arange(len(widths))).astype(np.float32)
    year+=.073*np.cos(228*bent+11*x)+.028*np.cos(716*bent-91*x)
    year+=.098*np.sin(107*bent+47*x)+.053*np.cos(172*bent+102*x)
    year+=.035*np.cos(320*bent+165*x)+.018*np.sin(377*bent-541*x)
    phase=year%1
    shade=r.uniform(.6,1.3,len(widths)).astype(np.float32)[year.astype(np.int32)]
    pore=np.exp(-((phase-.204)/.114)**2)
    skirt=np.cos(tau*(phase-.19))
    annual=shade*(.26*pore+.099*skirt+.047*np.sin(2*tau*phase))
    # Hide the uninterrupted ruler lines of a milled sample. Sanding and
    # hand oils fill the fibres around the service area. A little cool sapwood.
    abrasion=np.exp(-((x-b.BOWL_POS[0]+.03)/.437)**2-((y-b.BOWL_POS[1]-.008)/.192)**2)
    annual*=1.0-.53*abrasion
    annual*=.82+.22*np.sin(y*60+x*4)+.27*np.cos(22*x-11*y)
    # Broad medullary rays. Closely spaced darker strands flow with the warp.
    flow=spline((bent+.63+drift*.13)*.92,417)
    tints=spline((bent+.64+drift*.236)*.89,115)
    rgb=np.ones((*shape,4),dtype=np.float32)
    rgb[:,:,0]=np.clip(.536-.48*annual+.042*flow+.042*tints+.041*cheek-.52*knurl,0.,1.)
    rgb[:,:,1]=np.clip(.49+.11*tints+.12*flow+.19*cheek-.33*knurl,0.,1.)
    rgb[:,:,2]=np.clip(.23+.33*pore+.18*annual+.63*knurl+.043*flow,0.,1.)
    # Years of wiping soften the contrast of the service patch. Its extent
    # spans many bowls, without introducing a second print or any liquid.
    rgb[:,:,0]+=(.678-rgb[:,:,0])*.308*abrasion
    rgb[:,:,1]+=(.625-rgb[:,:,1])*.36*abrasion
    rgb[:,:,2]+=(.186-rgb[:,:,2])*.31*abrasion
    service_wear(rgb,x,y)
    patched_split(rgb,x,y)
    locked_grain(rgb,x,y)
    service_history(rgb,x,y)
    im=bpy.data.images.new(PREFIX+'elm growth',width,height,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(rgb.ravel())
    im.update()
    im.pack()
    return im

def service_wear(rgb,x,y):
    """Write scars into the same data map, no coplanar surfaces on top of PASS."""
    import numpy as np
    r=random.Random(USE_SEED)
    u=r.uniform
    def area(cx,cy,dx,dy):
        col0,col1=np.searchsorted(x[0],(cx-dx,cx+dx))
        row0,row1=np.searchsorted(y[:,0],(cy-dy,cy+dy))
        return x[:,col0:col1]-cx, y[row0:row1,:]-cy, rgb[row0:row1,col0:col1,:]
    def ellipse(cx,cy,rx,ry,amp,ang=0,sharp=.0):
        m=abs(rx*cos(ang))+abs(ry*sin(ang))
        n=abs(ry*cos(ang))+abs(rx*sin(ang))
        X,Y,img=area(cx,cy,m*2.,n*2.)
        U=(X*cos(ang)+Y*sin(ang))/rx
        V=(Y*cos(ang)-X*sin(ang))/ry
        d=U*U+V*V
        if sharp: d+=sharp*(.4*np.cos(U*6+V*7)+.6*np.sin(V*12-U*2))
        t=np.exp(-d*d)
        for j in range(3): img[:,:,j]+=amp[j]*t
    def scoring(cx,cy,length,width,ang,gouge,curve,fade):
        # Tapered crescent cuts. The high side takes light along the shoulder.
        pad=width*3+abs(curve)+.002
        X,Y,img=area(cx,cy,abs(length*cos(ang))*.51+pad,abs(length*sin(ang))*.51+pad)
        u=(X*cos(ang)+Y*sin(ang))/(length*.5)
        ripple=.073*np.sin(15*u)+.15*np.sin(6*u)+.043*np.cos(68*u)
        v=((Y*cos(ang)-X*sin(ang))-curve*(1-u*u))/width+ripple
        t=np.clip(1-u*u,0.,1.)**.62
        t*=.78+.17*np.sin(17*u)+.12*np.cos(71*u)
        low=np.exp(-v*v*1.6)*t
        high=np.exp(-((v-.98)**2)*2.13)*t
        img[:,:,0]+=high*fade-low*gouge
        img[:,:,1]-=low*(gouge+.06)
        img[:,:,2]+=low*.63-high*.23
    # Areas of lost varnish under the elbows, amber oil at the corners and
    # delicate dark crescents of oxidation beside the brass nails.
    for i in range(VARNISH_SCARS):
        cx,cy=u(-1.44,1.44),r.choice((u(-.52,-.42),u(.135,.213)))
        ellipse(cx,cy,u(.025,.16),u(.016,.084),(u(-.062,.051),u(-.19,.12),u(-.12,.23)),u(-.35,.35),.46)
    for cx in (-1.465,-1.23,-.57,.57,1.23,1.465):
        for cy in (-.47,.142):
            ellipse(cx,cy,.015,.009,(-.147,-.19,.19),.11,.31)
            for j in range(3):
                scoring(cx+(-1)**j*.021,cy+u(-.005,.005),u(.036,.105),u(.0006,.00148),u(-.08,.09),.31,u(-.001,.001),.095)
    for cx,cy,rx,ry,ang in KNOTS:
        scoring(cx,cy,rx*1.94,.00138,-ang,.43,ry*.163,.14)
    for j in range(SCUFFS):
        cx,cy=u(-1.16,1.31),u(-.49,.187)
        if (cx-b.BOWL_POS[0])**2+(cy-b.BOWL_POS[1])**2<b.RING_CLEAR**2:continue
        if j%3:
            ang=u(-1.39,1.22)
            length=u(.015,.096)
        else:
            ang=u(-.11,.1)
            length=u(.083,.176)
        cur=u(-.05,.09)*length
        for i in range(r.randint(1,4)):
            scoring(cx+u(-.004,.005),cy+u(-.006,.006),length*u(.54,1.09),u(.00048,.00139),
                    ang+u(-.032,.036),u(.03,.255),cur,u(.09,.27))
    for i in range(DENTS):
        cx,cy=u(-1.33,1.33),u(-.516,.196)
        if (cx-b.BOWL_POS[0])**2+(cy-b.BOWL_POS[1])**2<.075**2: continue
        radius=u(.00052,.0024)
        ellipse(cx,cy,radius*u(1.1,2.16),radius,(-u(.091,.345),-.19,.49),u(-.43,.51),.46)
        if i%9==1:
            for j in range(r.randint(2,7)):
                ellipse(cx+u(-.015,.015),cy+u(-.005,.005),radius*.68,radius*.51,(-.17,-.235,.43))
    for i in range(FIBRES):
        cx,cy=u(-1.31,1.26),u(-.516,.194)
        radius=u(.00039,.00077)
        ellipse(cx,cy,u(.002,.023),radius,(u(-.204,.112),-.03,.184),u(-.059,.049),.37)
    np.clip(rgb,0.,1.,out=rgb)

def patched_split(rgb,x,y):
    """Bow-tie let into the board, hidden glue seam, fibres running across the check."""
    import numpy as np
    cx,cy=REPAIR
    u0,u1=np.searchsorted(x[0],(cx-.39,cx+.39))
    v0,v1=np.searchsorted(y[:,0],(cy-.091,cy+.091))
    u=x[:,u0:u1]-cx
    v=y[v0:v1,:]-cy
    field=rgb[v0:v1,u0:u1,:]
    rng=np.random.default_rng(ELM_SEED+5)
    t=(u+.267)/.531
    rough=rng.random(field.shape[:2],dtype='f')
    curve=.0024*np.sin(u*34)+.00047*np.cos(u*122)+np.sin(61*u)*.00102
    curve+=.011*u+.0003*np.cos(749*u)
    for delta,w,center,length in ((0.,.00151,-.036,.261),(.0012,.00063,-.123,.117),(-.0026,.00064,.134,.09)):
        d=v-curve-delta*(.5+np.sin(u*19))-.04*delta*np.cos(t*421)
        mask=np.clip(1.-((u-center)/length)**2,0.,1.)**.7
        rad=w*(.31+.69*mask)*(.71+.48*rough)
        depression=np.clip(1.-(d/rad)**2,0.,1.)*mask
        bevel=np.exp(-((d-rad*1.1)/rad)**2)*mask
        field[:,:,0]+=bevel*.082-depression*.5
        field[:,:,1]-=depression*.31
        field[:,:,2]+=depression*.66-bevel*.13
    across=u+.074*v+.00033*np.sin(274*v)+.000121*np.cos(652*v)
    along=v-.095*u
    width=.0116+.25*np.abs(along)
    depth=np.maximum(np.abs(across)-width,np.abs(along)-.0328)
    seam=np.clip(1.-(depth/.001)**2,0.,1.)
    fill=np.clip(-depth/.0007,0.,1.)
    fibres=np.sin(2490*across)+.7*np.cos(810*across)+.92*np.sin(405*across)
    value=.357+.031*fibres+.056*rough
    field[:,:,0]=field[:,:,0]*(1-fill)+fill*value-.34*seam
    field[:,:,1]=field[:,:,1]*(1-fill)+fill*.19-.16*seam
    field[:,:,2]=field[:,:,2]*(1-fill)+fill*(.18+.08*rough)+seam*.64
    np.clip(field,0.,1.,out=field)


# Long service split with hand-fitted hardwood keys and blackened tacks.
# The board still runs continuously under the dishes. Relief above it is
# less than the original plug heads. No loose material on the serving face.
MENDS=(
    (-.013,-.337,.013,.029,.137,.0055),
    (-.416,.126,.019,.045,-.054,.008),
    (.493,.076,.013,.037,.197,.0056),
    (.926,-.302,.017,.042,-.127,.0072))
SEAT=b.SILL_TOP

def locked_grain(rgb,x,y):
    """Subtle differences across the three glue joints, splintered checks
    and iron staining. RGB stores timber value, tint and pore depth."""
    import numpy as np
    r=np.random.default_rng(514)
    def rect(cx,cy,w,h):
        a,bx=np.searchsorted(x[0],(cx-w,cx+w))
        c,d=np.searchsorted(y[:,0],(cy-h,cy+h))
        return x[:,a:bx]-cx,y[c:d,:]-cy,rgb[c:d,a:bx]
    for j,(level,tilt,offset,dye) in enumerate(((-.422,.0022,148,-.067),
            (-.119,-.004,-157,.068),(.086,.0027,241,-.059))):
        # Boards are joined lengthwise. Disclose only a few short gaps
        # between their edges, full of varnish and blackened old glue.
        u,v,tex=rect(0,level,2,.15 if j==0 else .105)
        drift=tilt*u+.00053*np.sin(18*u+j)+.00031*np.cos(65*u)
        d=v-drift
        blend=np.clip(d*420+.5,0.,1.)*np.clip(1.47-v*15,0,1)
        if j==0: blend=np.clip(.5-d*520,0,1)
        alt=np.roll(tex,offset,axis=1)
        tex[:,:,0]+=(alt[:,:,0]-tex[:,:,0])*.77*blend+blend*dye
        tex[:,:,1]+=(alt[:,:,1]-tex[:,:,1])*.72*blend-blend*dye
        tex[:,:,2]+=(alt[:,:,2]-tex[:,:,2])*.69*blend
        gap=.00117+.00019*np.sin(12*u)+.00034*np.cos(6*u+3*j)
        gap+=.00015*np.sin(122*u)+.00007*np.sin(431*u)
        gap=np.maximum(.00038,gap)
        core=np.exp(-(d/gap)**2)*(.52+.48*r.random(d.shape,dtype='f'))
        lip=np.exp(-((d+.0014)/.001)**2)
        tex[:,:,0]+=.13*lip-.54*core
        tex[:,:,1]-=.24*core
        tex[:,:,2]+=.68*core-.16*lip

    for order,(cx,cy,w,h,a,flare) in enumerate(MENDS):
        u,v,tex=rect(cx,cy,.306,.088)
        grit=r.random(tex.shape[:2],dtype='f')
        crack=.0032*np.sin(u*28+order)+.00167*np.sin(51*u)+.00055*np.sin(u*141)
        crack+=.00018*np.cos(581*u)+(.031-.022*order)*u
        for k in range(3):
            # Tapered brittle ends step across adjacent long fibres
            scale=(1.,.55,.33)[k]
            t=(u-(-.048,.091,-.117)[k])/(.232,.109,.156)[k]
            length=np.clip(1.-t*t,0.,1.)**.67
            if order==0: length*=np.clip((.052-u)*18,0.,1.)
            p=v-crack-(0.,.0046,-.0037)[k]*(.73+.45*np.sin(21*u))
            p+=.00045*(grit-.5)
            wid=.00244*scale*(.15+.85*length)*(.79+.18*np.cos(85*u)+.09*np.sin(415*u))
            low=np.exp(-(p/wid)**2)*length
            splinter=np.exp(-((p+wid)/.00119)**2)*length*grit
            tex[:,:,0]+=.31*splinter-.6*low
            tex[:,:,1]-=.35*low
            tex[:,:,2]+=.94*low-.31*splinter
        # Shallow salts leached into summerwood, darker transverse split.
        for sign in (1,-1):
            d=np.hypot(u+sign*h*.57*sin(a),v-sign*h*.57*cos(a))
            bleed=np.exp(-(d/.012)**2)*(.5+.73*grit)
            tex[:,:,0]-=.19*bleed
            tex[:,:,1]-=.26*bleed
            tex[:,:,2]+=.15*bleed

    # Small clusters of black insect bores, some filled when the board
    # was replaned, with a highlighted wall on the far edge of each pit.
    for cx,cy in ((.368,-.32),(-.048,-.268),(.047,.096),(-.538,-.13),(.634,-.287),
                  (-.757,.153),(.498,-.049),(.372,-.435),(-.185,-.369)):
        for k in range(r.integers(4,14)):
            u,v,tex=rect(cx+r.normal(0,.019),cy+r.normal(0,.007),.007,.006)
            radius=r.uniform(.00068,.00217)
            d=np.hypot(u*.83,v)/radius
            borer=np.clip(1.43-d,0.,1.)
            lip=np.exp(-((d-1.13)/.391)**2)*np.clip(v/radius,0.,1.)
            tex[:,:,0]+=.21*lip-borer*r.uniform(.24,.64)
            tex[:,:,1]-=.38*borer
            tex[:,:,2]+=.83*borer-.21*lip
    np.clip(rgb,0,1,out=rgb)

def fitted_repairs():
    fume=s._mat(PREFIX+'black glue','#3F261C',.64,.03,125,.00017,wear='#67482D')
    woods=[s._mat(PREFIX+'cross plank '+str(i),c,.51,0,43,.00027,(8,.52,1),
               wear='#C29A65',var=.67) for i,c in enumerate(('#79553D','#937357','#674432'))]
    r=random.Random(241)
    for j,(x,y,w,h,a,flare) in enumerate(MENDS):
        parent=s._obj(PREFIX+'split mending',None,(x,y,SEAT),(0,0,a),frame,col)
        outline=[(-w-flare,-h),(w+flare*1.14,-h+.0004),(w,-.003),(w+flare,h),
                 (-w-flare*.85,h-.00047),(-w,.0018)]
        for k,m in enumerate((fume,woods[j%3])):
            # Hammered flush to match the service surface.
            z1=.000082+k*.000112
            verts=[(u*mul,v*mul,z) for z,mul in ((-.0013,1.128-k*.12),(z1,1.033-k*.054))
                   for u,v in outline]
            f=[(5,4,3,2,1,0),tuple(range(6,12))]+[(i,(i+1)%6,6+(i+1)%6,6+i) for i in range(6)]
            o=s._mesh(PREFIX+('glue seat','hardwood butterfly')[k],verts,f,m,parent=parent,col=col)
            s._bevel(o,.000118).modifiers[0].segments=1
        for sign in (-1,1):
            dx=r.uniform(-.004,.004)
            dy=sign*h*r.uniform(.52,.63)
            disc('plug shoulder',fume,(dx,dy,.00011),.0042,.00031,s.ZERO,13,parent)
            plug=turned('peened copper pin',brass if (j+sign)%3==0 else scale,(dx,dy,.00012),
                [(0,-.0005),(.0034,.00012),(.00287,.00029),(0,.00037)],s.ZERO,10,parent)
            plug.scale.x=r.uniform(.81,1.13)
            plug.rotation_euler.z=r.uniform(-1.,1.)



def service_history(rgb,x,y):
    """Bleached hot-pot arcs, pits and rubbed shoulders on the old timber.
    The fresh wet print in PASS remains the one complete, bright circle."""
    import numpy as np
    r=np.random.default_rng(1874)
    def region(cx,cy,w,h):
        a,c=np.searchsorted(x[0],(cx-w,cx+w))
        d,e=np.searchsorted(y[:,0],(cy-h,cy+h))
        return x[:,a:c]-cx,y[d:e,:]-cy,rgb[d:e,a:c]
    for i,(cx,cy,rad,dirn,arc,weight) in enumerate((
            (-.432,-.255,.069,3.4,2.3,.16),(-.419,-.218,.062,1.1,1.6,.232),
            (-.118,.052,.081,.74,2.34,-.29),(.191,.004,.067,-.8,1.85,.161),
            (.617,-.19,.082,2.75,2.10,.13),(.568,-.173,.073,4.85,2.23,-.245),
            (.945,-.099,.084,-.97,2.26,.21),(.858,-.05,.06,1.34,1.9,.22),
            (-.862,.01,.086,-.1,2.53,-.292))):
        u,v,img=region(cx,cy,rad+.038,rad+.038)
        theta=np.arctan2(v,u)
        rho=np.hypot(u,v)-rad+.00058*np.cos(theta*10+i)+.00097*np.sin(17*theta+i)
        sector=np.clip((np.cos(theta-dirn)-cos(arc))*.98,0.,1.)
        grain=r.random(rho.shape,dtype='f')
        band=(.72+.20*np.cos(theta*9)+.4*np.sin(theta*4)+.67*(grain-.5))*sector
        w=.0036+.0014*np.sin(theta*4+2)+.001*grain
        mark=band*(.72*np.exp(-(rho/w)**2)+.4*np.exp(-((rho-.005)/(.006+w))**2))
        img[:,:,0]+=weight*mark
        img[:,:,1]+=weight*mark*.73
        img[:,:,2]+=mark*.26
        img[:,:,0]-=.07*band*np.exp(-((rho+.005)/.002)**2)
    for sign,border in enumerate(b.SILL_Y):
        u,v,img=region(0,border,1.59,.061)
        d=abs(v)
        grit=r.random(img.shape[:2],dtype='f')
        wave=.0016*np.sin(u*57)+.0011*np.cos(u*110)+.0007*np.sin(u*333)+.0014*(grit-.5)
        polish=np.clip(1-(d+wave)/(.034+.011*np.sin(17*u)),0,1)
        printout=np.exp(-((d-.009+wave)/.0036)**2)
        blotch=.59+.27*np.cos(9*u)+.28*np.sin(29*u)
        img[:,:,0]+=(.20+.045*np.cos(7*u))*polish-.48*printout*blotch
        img[:,:,1]+=.16*polish-.25*printout
        img[:,:,2]-=.13*polish+.19*printout
    for j,(cx,cy) in enumerate(CLINCH):
        u,v,img=region(cx,cy,.05,.037)
        rho=np.hypot(.86*u,v)
        stain=np.exp(-(rho/.011)**2)*(.57+.58*r.random(img.shape[:2],dtype='f'))
        cut=np.exp(-((v+.00095*np.sin(134*u))/.00132)**2-(u/.024)**2)
        img[:,:,0]-=.364*stain+.42*cut
        img[:,:,1]-=.39*stain+.15*cut
        img[:,:,2]+=.37*stain+.41*cut
    # Several runs left by the edge of a drawer being dragged across the
    # counter. Thin breaks, not a sprayed uniform layer of noise.
    for cx,cy,ang,ln in ((-.35,-.078,.52,.24),(.328,-.378,1.081,.136),
                        (.143,.10,-.358,.26),(.657,-.21,.265,.155),
                        (-.68,.062,1.02,.181),(-.015,-.102,.418,.168)):
        u,v,img=region(cx,cy,ln*.79,ln*.79)
        for j in range(4):
            a=ang+r.normal(0,.035)
            d=(u*cos(a)+v*sin(a))/(ln*r.uniform(.31,.57))
            across=v*cos(a)-u*sin(a)-r.uniform(-.013,.01)
            across+=.00022*np.sin(d*17)+.0037*d*d
            thickness=r.uniform(.00069,.00149)
            mask=np.maximum(0,1-d**2)*(.77+.2*np.sin(18*d)+.19*np.cos(47*d))
            nick=mask*np.exp(-(across/thickness)**2)
            raised=mask*np.exp(-((across+.00146)/thickness)**2)
            img[:,:,0]+=.29*raised-.42*nick
            img[:,:,1]+=.17*raised-.32*nick
            img[:,:,2]+=.54*nick-.23*raised
    np.clip(rgb,0,1,out=rgb)


CLINCH=((-1.052,.153),(-.841,.15),(-.498,-.153),(-.27,.165),(-.239,.168),
        (.068,.153),(.376,.163),(.391,-.151),(.742,.162),(.931,.165),(.961,.157),
        (-.362,-.474),(.38,-.457))

def old_tacks():
    r=random.Random(1350)
    for j,(x,y) in enumerate(CLINCH):
        size=r.uniform(.0032,.0051)
        disc('iron bloom',black,(x,y,SEAT-.00024),size*1.21,.00069,s.ZERO,13)
        if j in (3,10): continue
        nail=turned('clinch',brass if j in (6,7,11) else zinc if j in (1,8) else scale,
            (x,y,SEAT),[(0,-.00032),(size,.00011),(size*.87,.00037),(0,.00049)],s.ZERO,r.randint(5,8))
        nail.scale.y=r.uniform(.73,1.12)
        nail.rotation_euler.z=r.random()*pi



def split_fascia():
    """Feather cracks on the vertical return. Thin veneer at the breaks
    reveals two earlier attempts to keep the long split from opening."""
    r=random.Random(684)
    amber=s._mat(PREFIX+'wedge end','#935937',.55,.02,99,.00023,(1,1,2.1),wear='#583625')
    g=Pieces('grain checks')
    def trace(x,z,length,height,bend,tilt,depth=.19961):
        steps=26
        pts=[]
        for j in range(steps+1):
            t=j/steps
            v=sin(t*pi)**.73
            dz=bend*sin(pi*t)+height*(.2*cos(t*13)+.12*sin(t*68))+tilt*t
            h=height*v*r.uniform(.34,1.25)
            pts.append((x+t*length,z+dz,h))
        for q,m in enumerate((black,putty,amber)):
            a=(1,.13,-1.87)[q]
            b0=(-1,-.27,-.95)[q]
            g.push(m,[(u,depth+.000061*q,w+h*k) for j,(u,w,h) in enumerate(pts)
                      for k in (a,b0)],
                   [(j,j+2,j+3,j+1) for j in range(0,steps*2,2)])
    for i,(x,z,w) in enumerate(((-.867,.88,.211),(-.073,.877,.245),(.671,.876,.317),
                         (.912,.874,.241),(-.318,.884,.133),(.237,.875,.165))):
        trace(x,z,w,r.uniform(.0017,.0034),(-1)**i*.0032,r.uniform(-.006,.004))
        trace(x+w*.36,z+.0011,-w*.27,.00096,.0025,.004,.19977)
    g.finish()
    for j,(x,z,w,a) in enumerate(((1.04,.876,.047,.045),(.818,.876,.085,-.041),
                                 (.051,.883,.064,.092),(-.731,.876,.048,-.083))):
        box('scarf shadow',black,(x,.19935,z),(w+.0023,.00096,.022),.00018,(0,a,0),seg=1)
        box('rosewood stop',amber if j%2 else elm,(x,.19957,z),(w,.00076,.019),
            .00021,(0,a,0),seg=1)
        for sign in (-1,1):
            xx=sign*w*.289
            disc('copper tack',brass if j in (1,3) else scale,(x+xx,.19978,z-xx*a),
                 r.uniform(.0024,.0038),.00042,RX,8)
    # A few broken heads from the long-removed inside nosing.
    for i,x in enumerate((1.435,1.109,.957,.661,.384,.336,-.269,-.441,-.795)):
        h=r.uniform(.872,.887)
        disc('lost fastener',black,(x,.19918,h),.0049,.00106,RX,8)
        if i%3:
            disc('blackened stump',ginger if i%2 else zinc,(x,.19936,h),.0039,.0011,RX,7)

def shutter_repair():
    """One leaf reduced to older undercoat, with a single replacement stile.
    Keep the shadow of the old hinge and its two empty holes."""
    # A wooden patch sits on the outer half of the thick, painted backer.
    # Two surviving horizontal straps hold the upper joint.
    x=-1.481
    weather=s._mat(PREFIX+'bare stile','#73513A',.623,.02,27,.00052,
                   (4.6,1,.26),wear='#AA8963',var=.75)
    box('stile splice',weather,(x,.11729,1.244),(.091,.00127,.631),.00057,
        (0,.002,0),seg=1)
    box('old shoulder',elm,(x,.11738,1.564),(.088,.00128,.009),.00052,
        (0,.038,0),seg=1)
    box('iron ghost',old,(-1.43,.1181,1.034),(.176,.00093,.053),.0004,
        (0,.015,0),seg=1)
    for dx in (-.067,.064):
        screw(-1.43+dx,.11859,1.034-.014*dx,missing=True)
    for x,z in ((-1.494,1.521),(-1.509,.964),(-1.458,.973),(-1.472,1.527)):
        screw(x,.11794,z,brass,.0047)
    # Odd replacement angle on the left side; burr and unpainted cut end.
    box('offset corner plate',zinc,(1.479,.121,1.291),(.088,.008,.041),.0014,
        (0,-.072,0),seg=2)
    box('plate ear',scale,(1.51,.121,1.321),(.025,.0084,.067),.001,
        (0,-.04,0),seg=1)
    screw(1.509,.1253,1.34,brass,.0058)
    screw(1.452,.1253,1.288,zinc,.0055)
    # Fine shadows from rain and grime at the tips of the screws.
    damage=Pieces('rust shadows')
    r=random.Random(781)
    for x,z in ((1.51,1.27),(1.442,1.27),(1.48,1.398),(1.377,1.39),
                (-1.365,1.446),(-1.382,1.039),(-1.495,1.021),(-1.381,2.005)):
        for k in range(2):
            length=r.uniform(.025,.132)
            dz=r.uniform(.0023,.0068)
            pts=[]
            u=x+r.uniform(-.003,.003)
            for j in range(11):
                u+=r.uniform(-.0017,.0017)
                w=dz*(1-j*.098)*r.uniform(.48,1.15)
                yy=.11804 if x< -1.43 else .11719
                pts.extend((u+sign*w,yy+.000086*k,z-length*j*.1) for sign in (-1,1))
            damage.push(elm if k else wirewood,pts,[(j,j+1,j+3,j+2) for j in range(0,20,2)])
    damage.finish()


def sill_finish():
    wood=bpy.data.materials[PREFIX+'cut face']
    l=Layers(wood)
    x,y,z=l.xyz
    uv=l.offset(l.scale(l.pos,(1/ELM_EXTENT[0],1/ELM_EXTENT[1],0)),
                (.5,.5-b.SILL_POS[1]/ELM_EXTENT[1],0))
    # Continuous travel of grain around the rounded edge.
    uv=l.offset(uv,l.scale(l.sub(z,b.SILL_TOP),(.043,.174,0)))
    texture=l.node('TexImage',{'Vector':uv},image=growth(),extension='EXTEND')
    value,tint,porosity=l.node('SeparateXYZ',{0:texture.outputs[0]}).outputs
    uv=l.offset(uv,l.scale(l.noise(31,(.76,1.1,1.3),d=4,output=1),(.00078,.00146,0)))
    l.set(texture.inputs['Vector'],uv)
    warp=l.scale(l.noise(6,(.89,1.6,1.3),d=4,output=1),(.012,.005,.011))
    coord=l.offset(l.pos,warp)
    fibres=l.noise(54,(.64,12,9),coord,d=3,rough=.63)
    grain=l.noise(447,d=2,rough=.54)
    cloud=l.noise(5.8,(.85,1.65,2.),d=6,rough=.67)
    wipe=l.noise(28,(.67,3.1,1),d=4)
    # Raised grain weathers to a lighter grey. The hungry pores take more oil.
    aged=l.mapping(l.add(l.mul(cloud,.67),l.mul(wipe,.33)),.33,.671)
    # Open pores under the varnish, then long discontinuous hand-polish
    # and cross-grain oxides rather than one uniform glossy coat.
    rub=l.noise(14,(.64,2.32,.72),coord,d=5,rough=.64)
    oil=l.mapping(l.add(l.mul(.41,wipe),l.mul(.59,rub)),.415,.6)
    v=l.add(value,l.mul(l.sub(fibres,.5),.76))
    v=l.add(v,l.mul(l.sub(rub,.5),.57))
    v=l.add(v,l.mul(l.sub(grain,.5),.41))
    warm=l.ramp(v,[(.07,'#341F19'),(.235,'#49291D'),(.49,'#724731'),(.645,'#976348'),
                   (.808,'#AC8157'),(.985,'#D6A36D')])
    silver=l.ramp(v,[(.12,'#3F3025'),(.43,'#665041'),(.67,'#93745D'),(.89,'#CDAA82')])
    color=l.mix(warm,silver,l.add(.22,l.mul(.74,aged)))
    edge=l.op('MINIMUM',l.sub(y,b.SILL_Y[0]),l.sub(b.SILL_Y[1],y))
    boundary=l.mapping(l.add(edge,l.mul(l.sub(cloud,.5),.086)),.04,.001)
    color=l.mix(color,l.mix(silver,'#C5905F',.34),l.mul(boundary,.74))
    color=l.mix(color,l.mapping(l.add(tint,cloud),.58,1.38,.72,1.19),.83,'MULTIPLY')
    # The vertical edge takes a dark band where fingers catch under it.
    side=l.mul(l.mapping(y,.184,.198),l.mapping(z,.909,.903))
    lye=l.mapping(l.add(z,l.mul(l.sub(cloud,.54),.027)),.88,.857)
    color=l.mix(color,'#41241A',l.mul(side,l.mul(.823,lye)))
    reveal=l.mapping(l.add(wipe,l.mul(fibres,.37)),.718,.858)
    color=l.mix(color,'#CFA168',l.mul(side,l.mul(.63,reveal)))
    rough=l.mapping(l.add(l.add(l.mul(cloud,.556),l.mul(wipe,.359)),l.mul(.39,porosity)),.33,.81,.205,.614)
    rough=l.add(rough,l.mapping(oil,.02,.98,.123,-.064))
    rough=l.sub(rough,l.mul(boundary,.046))
    rough=l.op('MAXIMUM',rough,.187)
    color=l.mix(color,l.mapping(rub,.296,.69,.58,1.18),.46,'MULTIPLY')
    height=l.sub(l.add(l.mul(.4,fibres),l.mul(.25,grain)),l.mul(.64,porosity))
    normal=l.bump(l.sub(wipe,porosity),.62,.00063)
    normal=l.bump(height,.64,.00039,normal)
    l.apply(color,rough,normal)
    l.set(l.p.inputs['Coat Weight'],l.mapping(oil,.15,.78,.049,.20))
    l.set(l.p.inputs['Coat Roughness'],l.mul(rough,.66))
    l.arrange()

def bullnose():
    """Refine the shared slab's bevel with a variable-radius worn arris.
    The entire flat remains planar and exactly at SILL_TOP."""
    ob=col.objects[PREFIX+'sill']
    geo=ob.data
    xh,yh,zh=(c*.5 for c in b.COUNTER)
    radius=ob.modifiers[0].width
    ob.modifiers.clear()
    r=random.Random(EDGE_SEED)
    dings=[(r.uniform(-1.42,1.4),r.uniform(.0038,.019),r.uniform(.0003,.0017),r.choice([-1,1])) for i in range(EDGE_DINGS)]
    # The service arris has crushed low places where stockpots were
    # pulled over it, plus separated impact notches and a split chunk.
    dings.extend((x,w,d,1) for x,w,d in ((.013,.041,.0035),(.041,.019,.0032),
        (-.32,.132,.0028),(-.481,.028,.0046),(-.454,.01,.0031),
        (.312,.064,.0023),(.536,.017,.0048),(.557,.014,.0038),
        (.752,.112,.0021),(.882,.026,.0047),(-.162,.023,.0032),(-.190,.012,.0019)))
    dings.extend([(-.444,.008,.003,-1),(-.413,.012,.002,-1),(-.647,.013,.0019,-1)])
    cuts=[(x,0.) for x in [(2*i/EDGE_DIVS-1)*(xh-radius) for i in range(EDGE_DIVS+1)]]
    for dx,sz,dz,side in dings:
        for t in (-.99,-.085,.79):
            cuts.append((dx+t*sz,0.))
    for j in range(1,6):
        angle=j*1.532/5
        for sign in (-1,1):
            cuts.append((sign*(xh-radius+radius*sin(angle)),radius*(1-cos(angle))))
    v=[];f=[]
    for i,(x,shrink) in enumerate(sorted(cuts)):
        for quadrant,(sy,sz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            high=sz>0
            losses=sum(dz*exp(-((x-c)/w)**2) for c,w,dz,side in dings if side==sy and abs(x-c)<w*4)
            hand=.0014*sin(x*6+sy)+.0005*sin(33*x)+.00031*sin(x*68+sy)
            rr=radius
            if high: rr+=min(1.,(xh-abs(x))/.12)*(hand+.40*losses+.0014)
            for j in range(7):
                a=(quadrant+j/6)*pi*.5
                R=rr-shrink
                if high:
                    R-=max(0,losses*(sin(j*pi/6))**1.2)
                    if sy>0:
                        R-=losses*.66*(1.-j/6)**1.5
                vy=sy*(yh-rr)+R*cos(a)
                vz=sz*(zh-rr)+R*sin(a)
                v.append((x,vy,vz))
            # Two support loops isolate the broad flats from the irregular curve.
            if sy==sz:
                for k in (1,-1):v.append((x,sy*k*(yh-.021),sz*(zh-shrink)))
            else:
                # Very slight hollow in the north fascia, under the lip checks.
                for k in (1,-1):v.append((x,sy*(yh-shrink-(.00048 if sy>0 else 0)),sz*k*(zh-.015)))
        if i:
            for j in range(36):
                a=(i-1)*36+j
                q=(i-1)*36+(j+1)%36
                f.append((a,q,q+36,a+36))
    f.extend([tuple(reversed(range(36))),tuple(range(len(v)-36,len(v)))])
    geo.clear_geometry()
    geo.from_pydata(v,[],f)
    geo.polygons.foreach_set('use_smooth',[True]*len(f))
    geo.update()

def dowels():
    plug=s._mat(PREFIX+'tapped endgrain','#896449',.49,0,133,.00017,(.86,5.,1.),wear='#473929',var=.61)
    heart=s._mat(PREFIX+'charred grain','#452D22',.65,0,122,.00024,(2,1,1),wear='#765044')
    r=random.Random(EDGE_SEED+1)
    pieces=Pieces('wedge scars')
    for o in frame.children:
        if not o.name.startswith(PREFIX+'plug'): continue
        x,y,z=o.location
        a=r.uniform(-pi,pi)
        o.data.materials[0]=plug
        o.rotation_euler.z=a+.42
        o.scale.x=r.uniform(.87,1.12)
        # A tiny dark line around the end grain, one split from the hammered head.
        v=[]; f=[]
        for k in range(25):
            phi=tau*k/24
            for step in (0,1):
                radius=.00666 if not step else r.uniform(.0073,.00856)
                v.append((x+radius*cos(phi),y+radius*sin(phi),b.SILL_TOP+.000044))
            if k:f.append((2*k-2,2*k-1,2*k+1,2*k))
        pieces.push(heart,v,f)
        for d in (-1,1):
            v=[]
            for i in range(11):
                t=i/10; c=.002+.011*t
                w=.000019+.00062*(1.-t)
                s0=r.uniform(-.00031,.00031)
                for sign in (-1,1):
                    v.append((x+d*(c*cos(a)-(s0+sign*w)*sin(a)),y+d*(c*sin(a)+(s0+sign*w)*cos(a)),
                              b.SILL_TOP+.000139))
            pieces.push(black,v,[(i,i+2,i+3,i+1) for i in range(0,20,2)])
    pieces.finish()


# --- Pipework and tools under the pass ---------------------------------------


def water_main():
    """An older feed set through the plinth, repaired with a short zinc nipple."""
    y,z=PIPE_Y,PIPE_Z
    x=VALVE_X
    main=s._mat(PREFIX+'blackened lead grey','#6A6B60',.5,.61,37,.00041,(.24,1,1),wear='#7C4726',var=.65)
    verdigris=s._mat(PREFIX+'bronze valve','#83653B',.41,.53,45,.0006,wear='#427367',var=.59)
    red=s._mat(PREFIX+'red lead on cast iron','#773127',.44,.35,48,.00051,wear='#A98B70',var=.58)
    chalk=s._mat(PREFIX+'limescale','#AD9E81',.74,.02,74,.00082,wear='#6A7456',var=.62)
    for xx in (-.79,1.522):
        disc('wall escutcheon',iron,(xx,IN+.004,z),.041,.010,RX,24)
        for sgn in (-1,1):
            screw(xx+sgn*.03,IN+.009,z,scale,.006)
        disc('inlet',main,(xx,IN+.011,z),.016,.032)
        pts=[]
        sign=1 if xx<0 else -1
        for k in range(9):
            a=k*pi/16
            pts.append((xx+sign*.017*(1-cos(a)),y-.017+.017*sin(a),z))
        tube('cast elbow',iron,pts,.020,res=2)
        disc('flared lip',main,(xx+sign*.024,y,z),.021,.014,RY,14)
    for a,bx,m in ((-.773,x-.033,main),(x+.033,.535,main),(.534,.848,zinc),(.846,1.505,main)):
        disc('supply line',m,((a+bx)*.5,y,z),.014,bx-a,RY,20)
    for xx in (.537,.841):
        disc('coupler',iron,(xx,y,z),.022,.057,RY,8)
        for sign in (-1,1):
            disc('pipe lip',zinc,(xx+.026*sign,y,z),.022,.004,RY,12)
            for j in range(4):
                disc('exposed thread',scale,(xx+sign*(.03+.002*j),y,z),.0154,.0014,RY,10)
    for xx in CLAMPS:
        w=rng.uniform(.014,.021)
        box('pipe foot',iron,(xx,IN+.004,z),(w+.019,.009,.098),.0021)
        for d in (-1,1):
            screw(xx,IN+.009,z+d*.035,zinc,.0067,hexagon=True)
        v=[]; f=[]
        arc=[(.098,z-.03),(.101,z-.019),(.11,z-.0153)]
        arc.extend((y+.0157*sin(j*pi/12),z-.0157*cos(j*pi/12)) for j in range(13))
        arc.extend([(.11,z+.0153),(.101,z+.02),(.098,z+.03)])
        for j,(yy,zz) in enumerate(arc):
            v.extend((xx+w*side*.5,yy,zz) for side in (-1,1))
            if j: f.append((2*j-2,2*j,2*j+1,2*j-1))
        o=s._mesh(PREFIX+'wraparound clip',v,f,zinc if xx!=.186 else ginger,parent=frame,col=col,smooth=True)
        o.modifiers.new(PREFIX+'strap gauge','SOLIDIFY').thickness=.0037
    # A worn shut-off wheel. Keep the spindle just inside the north overhang.
    turned('stop body',verdigris,(x,y,z),[(0,-.048),(.016,-.048),(.024,-.042),(.024,-.033),
          (.019,-.026),(.025,-.015),(.029,-.009),(.029,.008),(.021,.025),(.024,.036),(.021,.044),(0,.044)],RY,23)
    for side in (-1,1): disc('pipe union',brass,(x+.043*side,y,z),.023,.017,RY,6)
    disc('valve cover',verdigris,(x,.148,z),.024,.023,RX,20)
    disc('packing gland',brass,(x,.161,z),.018,.012,RX,6)
    disc('shaft',iron,(x,.172,z),.009,.021)
    for i in range(4): disc('gland thread',brass,(x,.167+i*.0028,z),.010,.0015,RX,12)
    for i in range(4):
        a=.31+i*pi*.5
        tube('handwheel spoke',red,[(x,.182,z),(x+.022*cos(a),.181,z+.022*sin(a)),
             (x+.041*cos(a+.17),.18,z+.041*sin(a+.17))],.0044)
    rim=[]
    for i in range(56):
        a=tau*i/56; r=.041+.0037*sin(7*a+.6)
        rim.append((x+r*cos(a),.180+.001*cos(7*a),z+r*sin(a)))
    tube('scalloped handwheel',red,rim,.0063,closed=True,res=2)
    disc('hub',red,(x,.183,z),.013,.012)
    disc('hub nut',zinc,(x,.191,z),.007,.007,RX,6)
    screw(x,.194,z,brass,.0038)
    # White scale and a corroded band outboard of the replacement.
    for i in range(5):
        disc('mineral crust',chalk,(.503-i*.002,y,z),rng.uniform(.0142,.016),.0025,RY,11)
    marks=Pieces('leached minerals')
    for i in range(MINERAL_SPOTS):
        xx=rng.choice([.512,-.491,.809])+.011*rng.gauss(0,1)
        scar(marks,rng.choice([chalk,ginger,old]),xx,IN+.00012,
             rng.uniform(.161,.199),rng.uniform(.001,.007),rng.uniform(.005,.026),13,.00046)
    marks.finish()

def hanging_point(x,z,y=.135):
    disc('hook washer',scale,(x,.109,z),.016,.004,RX,14)
    tube('cup hook',brass,[(x,.107,z),(x,.136,z-.005),(x,.145,z-.004),
         (x,.15,z+.002),(x,.152,z+.012),(x,.151,z+.018)],.004)
    disc('hook tip',scale,(x,.151,z+.017),.0055,.008,s.ZERO,10)
    return (x,y,z-.00086)

def sway_tool(o,angle,tilt,travel,phase):
    # Resting under the pass, nudged by two draughts. Pivot at the cord eye.
    for f in range(-3,126,3):
        t=f+phase
        g=exp(-((t-33)/17)**2)+.68*exp(-((t-90)/21)**2)
        o.rotation_euler.y=radians(angle+travel*((.18+.82*g)*sin(t*.251)+.27*cos(.091*t)))
        o.rotation_euler.x=radians(tilt+.48*travel*(g*(.8+cos(.21*t))))
        o.keyframe_insert(data_path='rotation_euler',index=0,frame=f)
        o.keyframe_insert(data_path='rotation_euler',index=1,frame=f)
    o.animation_data.action.name=PREFIX+o.name[len(PREFIX):]+' wind'

def trivet():
    center=-.168
    p=STRIP_PITCH
    root=s._obj(PREFIX+'trivet',None,hanging_point(REST_X,.649),s.ZERO,frame,col)
    straw=[s._mat(PREFIX+'split cane',c,.59,.02,34,.00032,(.53,1,1.9),wear='#82613A',var=.44)
           for c in ('#BA9057','#A67742','#9B703D','#BE975E','#947043','#9E8955')]
    binding=s._mat(PREFIX+'hemp cord','#72512F',.68,0,124,.00033,wear='#AF884C')
    # Broken twill. Neighbour courses pass over two splints then under two.
    weave=Pieces('split bamboo mat')
    n=int(REST_R/p)
    for family in (-1,1):
        for i in range(-n,n+1):
            w=p*rng.uniform(.86,.98)
            offset=i*p+rng.uniform(-.00023,.00023)
            length=sqrt(REST_R**2-offset**2)
            steps=max(2,int(2*length/p*1.56))
            v=[]; f=[]; tilt=.71
            for j in range(steps+1):
                d=length*(2*j/steps-1)
                u=d if family==1 else offset
                t=offset if family==1 else d
                h=family*.00129*cos((u-t)/p*pi/2-pi/4)
                for dx,dy in ((-1,1),(1,1),(1,-1),(-1,-1)):
                    x=u+(0 if family==1 else dx*w*.5)
                    z=t+(dx*w*.5 if family==1 else 0)
                    v.append((cos(tilt)*x+sin(tilt)*z,h+dy*.00039,
                              center-sin(tilt)*x+cos(tilt)*z))
                if j:
                    for k in range(4):
                        a=j*4+k; bidx=j*4+(k+1)%4
                        face=(a-4,bidx-4,bidx,a)
                        f.append(face if family==-1 else face[::-1])
            f.extend([(3,2,1,0),tuple(range(len(v)-4,len(v)))])
            weave.push(rng.choice(straw),v,f)
    weave.finish(root)
    for j,(r,m,depth) in enumerate(((REST_R-.003,straw[0],.0035),(REST_R+.002,straw[2],.0047))):
        tube('double hoop',m,[(r*cos(a),.0005*sin(a*7),center+r*sin(a)) for a in
             (tau*k/88 for k in range(88))],depth,root,True)
    for k in range(RIM_TIES):
        # Split cane pins both rim strips. Darker rebindings near the burn.
        a=(k+rng.uniform(-.09,.09))*tau/RIM_TIES
        m=binding if k in (3,4,14,17) else straw[4]
        pts=[]
        for t in range(19):
            angle=pi*t/4
            phi=a+t*.00285
            rad=REST_R-.001+.0084*sin(angle)
            pts.append((rad*cos(phi),.0055*cos(angle),center+rad*sin(phi)))
        tube('rim whipping',m,pts,.00148,root,res=0)
    tube('trivet eye',binding,[(-.026,0,-.062),(-.009,.003,-.012),(-.005,0,.002),
            (.003,-.004,.004),(.012,-.003,-.017),(.022,-.002,-.06)],.0028,root)
    sway_tool(root,-5.5,-5.8,3.4,1.7)

def brush():
    root=s._obj(PREFIX+'palm brush',None,hanging_point(BRUSH_X,.645,.143),s.ZERO,frame,col)
    r=random.Random(BRUSH_SEED)
    fibre=[s._mat(PREFIX+'palm',c,.72,.017,46,.00032,(2,2,.16),wear='#68422D',var=.55)
           for c in ('#88532D','#BE9168','#B5793F','#966732','#9C774B','#AA8A54','#805833')]
    cord=s._mat(PREFIX+'rag binding','#535E56',.81,0,114,.00044,wear='#9C9176')
    # Thumb-thick handle flares into a stiff palm scouring brush.
    tube('brush noose',fibre[1],[(-.009,0,-.05),(-.008,0,-.012),(-.006,0,.002),(.004,0,.005),
         (.007,.001,.001),(.011,.004,-.04),(.017,.008,-.073)],.0033,root)
    hairs=Pieces('palm fibres')
    for j in range(STRANDS):
        a=j*2.399963+r.uniform(-.09,.09)
        rho=sqrt((j+1)/STRANDS)
        d=r.uniform(.0016,.00256)
        total=r.uniform(.205,.236)
        vx,vy=r.uniform(-.014,.016),r.uniform(-.008,.008)
        if j%12==4:
            vx*=1.8; total+=.018
        v=[]; f=[]
        for k,(rad,h) in enumerate(((.017,.032+r.uniform(-.012,.012)),(.019,.07),(.017,.119),
                                    (.024,.154),(.043,.58*total+.071),(.064,total+.025))):
            ex=max(0,(h-.12)/.14)
            x=rad*rho*cos(a)+ex*vx
            y=rad*rho*sin(a)*(1-.66*ex)+ex*vy
            thickness=d*(.64 if k==5 else 1.0)
            for i in range(4):
                u=a+.5*pi*i
                v.append((x+thickness*cos(u),y+thickness*sin(u),-h))
            if k:
                for i in range(4):
                    ia=k*4+i; ib=k*4+(i+1)%4
                    f.append((ia,ib,ib-4,ia-4))
        f.extend([(0,1,2,3),(23,22,21,20)])
        hairs.push(r.choice(fibre),v,f)
    hairs.finish(root)
    turned('brush binding',cord,(0,0,-.073),[(0,-.048),(.019,-.048),(.022,-.032),
          (.022,.002),(.021,.029),(.020,.032),(0,.032)],N=18,root=root)
    for j in range(8):
        pts=[]
        for i in range(29):
            a=tau*i/28; rad=.021+.0013*sin(pi*j/8)
            pts.append((rad*cos(a),rad*sin(a),-.045-j*.0097+.0022*cos(a+.62*j)))
        tube('cord whipping',fibre[1] if j in (1,5) else cord,pts,.0026,root,True,res=0)
    tube('loose end',cord,[(0,.018,-.088),(.012,.021,-.097),(.016,.022,-.108),
                          (.018,.025,-.147),(.028,.023,-.162)],.0025,root)
    sway_tool(root,10,-3.4,4.6,-4.4)

def padlock():
    at=hanging_point(LOCK_X,.4881)
    root=s._obj(PREFIX+'open padlock',None,at,(.035,.158,-.22),frame,col)
    heavy=s._mat(PREFIX+'old brass','#A67A3F',.39,.66,75,.00052,wear='#446152',var=.43)
    box('cast case',heavy,(0,0,-.081),(.071,.029,.052),.005,root=root,seg=4)
    box('worn rim',brass,(0,0,-.102),(.072,.03,.006),.002,root=root)
    box('worn rim',scale,(0,0,-.059),(.072,.031,.006),.002,root=root)
    disc('shackle hole',black,(-.021,0,-.0543),.007,.0024,s.ZERO,14,root)
    pts=[(.021,0,-.065)]
    pts.extend((.021*cos(a),0,-.017+.021*sin(a)) for a in (j*pi/19 for j in range(20)))
    pts.extend([(-.021,0,-.034),(-.020,0,-.039)])
    tube('open shackle',zinc,pts,.006,root,res=2)
    disc('shackle notch',iron,(-.021,0,-.033),.0063,.0033,s.ZERO,14,root)
    disc('shackle seat',zinc,(.021,0,-.055),.009,.004,s.ZERO,14,root)
    for dx in (-.026,.026):
        for z in (-.068,-.095):
            disc('case rivet',brass,(dx,.015,z),.0036,.002,RX,12,root)
    disc('escutcheon',brass,(0,.015,-.081),.015,.003,RX,20,root)
    disc('tumbler',scale,(0,.017,-.081),.009,.002,RX,18,root)
    box('key slot',black,(0,.0183,-.081),(.0033,.001,.013),.00045,(0,.218,0),root)
    for row in range(4):
        disc('pin cap',zinc,(-.013+row*.009,0,-.107),.0025,.0019,s.ZERO,10,root)

def tag_strip(parent,m):
    # A torn strip of checked cotton knotted to the ring. Shallow travelling
    # corrugations are baked on three shapes with weights at 24 fps.
    n=TAG_STEPS
    def folded(phase):
        v=[]
        for j in range(n+1):
            t=j/n
            for k in range(8):
                s0=k/7-.5
                w=.031*(.34+.66*sin(t*pi*.7)**.52)
                x=.006+.058*t+.016*sin(t*pi)+w*s0+.026*phase*t*t
                y=.009+.011*sin(6*t+.53)+.0037*sin(8*s0+3*t+phase*t*3)+.008*phase*t
                z=-t*.157+.0046*sin(14*s0)*t**17+.006*cos(t*5)*s0+.015*t*t*phase
                v.append((x,y,z))
        return v
    f=[(j*8+k,j*8+k+1,j*8+k+9,j*8+k+8) for j in range(n) for k in range(7)]
    o=s._mesh(PREFIX+'key braid',folded(0),f,m,parent=parent,col=col,smooth=True)
    o.data.materials.append(putty)
    for k,p in enumerate(o.data.polygons):
        if k%7 in (1,5) or k//7 in (19,21): p.material_index=1
    o.modifiers.new(PREFIX+'selvage','SOLIDIFY').thickness=.00075
    o.shape_key_add(name=PREFIX+'still')
    o.data.shape_keys.name=PREFIX+'flutter'
    for side in (-1,1):
        shape=o.shape_key_add(name=PREFIX+('out' if side>0 else 'back'))
        for pt,co in zip(shape.data,folded(side)): pt.co=co
        for fr in range(-2,125,3):
            g=exp(-((fr-33)/12)**2)+exp(-((fr-93)/18)**2)
            shape.value=max(0,side*(.28+.69*g)*sin(.33*fr+.87))
            shape.keyframe_insert(data_path='value',frame=fr)
    o.data.shape_keys.animation_data.action.name=PREFIX+'breeze at the keyring'

def keys():
    tag=s._mat(PREFIX+'indigo cotton','#465672',.85,0,91,.00045,wear='#937D57')
    at=hanging_point(KEY_X,.497)
    root=s._obj(PREFIX+'keeper keys',None,at,s.ZERO,frame,col)
    tube('keyring',zinc,[(.021*cos(a),0,-.019+.021*sin(a)) for a in
            (j*tau/32 for j in range(32))],.0019,root,True)
    for j,(ang,dz,mat) in enumerate(((.354,.064,brass),(-.264,.052,zinc),(.044,.078,scale))):
        key=s._obj(PREFIX+'key',None,((j-1)*.006,.0055*(j-1),-.049),
                   (0,ang,(j-1)*.56+.17),root,col)
        tube('bow',mat,[(.012*cos(a),0,.012*sin(a)) for a in
             (k*tau/19 for k in range(19))],.0029,key,True)
        box('key blade',mat,(0,0,-dz*.53),(.008,.0034,dz*.85),.00077,root=key)
        for k in range(3):
            box('key tooth',mat,(-.005,0,-dz*.87+.0042*k),(.007+.002*((j+k)%3),.0034,.0037),
                .00057,root=key,seg=1)
        box('shoulder',mat,(0,0,-.017),(.018,.005,.005),.001,root=key)
    tube('cotton knot',tag,[(.009,0,-.003),(.016,.004,-.004),(.014,.004,-.012),
         (.009,-.004,-.009),(.008,-.007,-.004),(.014,-.005,.001),(.018,.011,-.005)],.0064,root)
    tag_strip(root,tag)
    sway_tool(root,-7,-2.6,5.7,-1.8)


def flax():
    """Part of a washed-out flour sack. Stripes are in the woven surface,
    so they can travel through a fold without sliding over it."""
    m=s._mat(PREFIX+'boiled cotton','#BA9F76',.82)
    l=Layers(m)
    uv=l.node('TexCoord').outputs['UV']
    u,v,_=l.node('SeparateXYZ',{0:uv}).outputs
    yarn=l.noise(136,(1.15,1.63,1),uv,d=2)
    speck=l.noise(23,coord=uv,d=5,rough=.69)
    blot=l.noise(4,coord=uv,d=5)
    band=l.op('MINIMUM',u,l.sub(1.,u))
    # A broader red stripe flanked by a thin tramline on either side.
    stripes=l.ramp(band,[(0.,'#A37955'),(.019,'#C5B189'),(.035,'#D5BB91'),
        (.039,'#893E2B'),(.052,'#9E5137'),(.057,'#D6BC99'),(.088,'#E3C69E'),
        (.092,'#A14129'),(.128,'#953025'),(.134,'#D0B38D'),(.152,'#C4A882'),
        (.156,'#91352C'),(.168,'#A84E37'),(.174,'#D7BD91'),(.3,'#DDC598')])
    weft=l.ramp(v,[(0.,1.),(.856,1.),(.862,.32),(.874,.295),(.878,1.),(.909,1.),
                 (.916,.47),(.927,.36),(.933,1.),(.98,.94),(1.,.63)])
    color=l.mix(stripes,weft,.75,'MULTIPLY')
    dye=l.add(l.mul(blot,.54),l.mul(speck,.46))
    age=l.mapping(l.add(dye,l.mul(v,.16)),.601,.742)
    color=l.mix(color,'#67442B',l.mul(age,.72))
    color=l.mix(color,l.mapping(yarn,.21,.75,.42,1.43),.84,'MULTIPLY')
    l.apply(color,.818,l.bump(yarn,.63,.00065))
    l.p.inputs['Sheen Weight'].default_value=.23
    l.p.inputs['Sheen Roughness'].default_value=.71
    l.arrange()
    return m

def wiping_cloth():
    # Catch a gathered corner in a sprung keeper, just below the elbow.
    x,y,z=1.30,.131,.694
    box('keeper base',iron,(x,.099,z+.016),(.033,.019,.082),.0021,(0,.041,0),seg=1)
    screw(x,.108,z+.042,zinc,.0061)
    disc('peg shank',brass,(x,.12,z+.016),.007,.032,RX,9)
    box('clip back',zinc,(x,.124,z),(.037,.006,.044),.0018,(.013,.149,-.048),seg=1)
    box('clip jaw',scale,(x,.14,z),(.045,.006,.044),.0012,(.209,.142,-.042),seg=1)
    disc('clip spring',zinc,(x,.138,z+.015),.009,.046,(0,1.697,.022),12)
    for i in (-1,1):
        disc('ear',brass,(x+i*.022,.138,z+.015-i*.003),.006,.007,(0,1.697,.022),8)
    mat=flax()
    nx,ny=38,24
    r=random.Random(293)
    margin=[r.uniform(-.005,.005) for j in range(nx+1)]
    def vertices(strength):
        arr=[]
        for j in range(ny+1):
            t=j/ny
            for k in range(nx+1):
                u=2*k/nx-1
                width=.017+.089*t**.72+.009*sin(6.8*t)
                m=t**.52
                phi=10*u+.6*sin(2.14*t+u)+.39*sin(5*t)*u+.56*strength*t
                # Corrugations are drawn out by gravity below the pinch.
                dx=u*width+.015*t+.009*m*sin(4*t)+.008*m*cos(phi+.7)+.009*t*sin(7*t+u)
                dy=(.021*sin(phi)+.0058*cos(2*phi+.8)+.007*cos(5*u-.9*t))*m
                dz=-.008-.317*t-.029*m*u-.018*m*cos(5.*u+1.16)+.016*m*sin(phi+2*t)
                dz+=margin[k]*t**12+.005*sin(48*u)*t**6
                dx+=strength*(.028*t*t+.009*t*sin(5*t))
                dy+=.018*t+.014*strength*t*t+.002*t*cos(12*t+phi)
                dz+=.018*strength*t*t*(.51+.49*u)
                arr.append((dx,dy,dz))
        return arr
    faces=[]
    for j in range(ny):
        for k in range(nx):
            a=j*(nx+1)+k
            faces.append((a,a+1,a+nx+2,a+nx+1))
    o=s._mesh(PREFIX+'wiping rag',vertices(0),faces,mat,(x,y,z),parent=frame,col=col,smooth=True)
    uv=o.data.uv_layers.new(name=PREFIX+'warp and weft')
    for loop in o.data.loops:
        row,i=divmod(loop.vertex_index,nx+1)
        uv.data[loop.index].uv=(i/nx,row/ny)
    o.modifiers.new(PREFIX+'hem','SOLIDIFY').thickness=.0017
    o.shape_key_add(name=PREFIX+'heavy')
    o.data.shape_keys.name=PREFIX+'sack'
    for phase in (-1,1):
        k=o.shape_key_add(name=PREFIX+('draw' if phase==1 else 'fall'))
        for pt,co in zip(k.data,vertices(phase)): pt.co=co
        for f in range(-4,128,2):
            air=.36+.49*exp(-((f-36)/12)**2)+.56*exp(-((f-96)/17)**2)
            k.value=max(0,phase*air*(.29*cos(.078*f+.38)+.89*sin(.172*f)))
            k.keyframe_insert(data_path='value',frame=f)
    o.data.shape_keys.animation_data.action.name=PREFIX+'air under sill'

def binder():
    # Split jute ties for carrying the tiers. Several loops pulled down
    # further, one strand hanging out below the binding.
    x,z=.66,.703
    cord=[s._mat(PREFIX+'twist',c,.72,.035,126,.00066,(1,1,.67),wear='#825130',var=.54)
          for c in ('#AF8751','#B69667','#84603A','#D1AF79')]
    tie=s._mat(PREFIX+'cloth tape','#655444',.71,0,64,.00034,wear='#96714F')
    tube('nail stem',iron,[(x,.089,z+.022),(x,.109,z+.019),(x,.144,z),
         (x,.161,z+.001),(x,.164,z+.014)],.0047)
    disc('bent head',brass,(x,.164,z+.016),.008,.004,(-.23,0,0),9)
    root=s._obj(PREFIX+'twine',None,(x,.145,z),s.ZERO,frame,col)
    r=random.Random(153)
    for j in range(9):
        length=r.uniform(.136,.198) if j else .232
        dx=r.uniform(-.019,.016)
        width=r.uniform(.019,.035)
        pts=[]
        for k in range(32):
            a=tau*k/32
            t=(1-cos(a))*.5
            w=.35+.98*t**.47-.69*exp(-((t-.23)*9)**2)
            u=sin(a)*w*width+dx*t+.0025*sin(a*4+j)
            v=.0032*sin(3*a+j)+.0026*(j-4)+.005*cos(a+j)*t
            pts.append((u,v,-length*t+.009+.003*cos(a*3+j)))
        tube('palm twine',cord[j%4],pts,.0022+r.uniform(-.0004,.00034),root,True,res=0)
    for j in range(5):
        tube('twine lashing',tie if j!=3 else cord[1],
             [(.0147*cos(a),.017*sin(a),-.024-.0044*j+.0021*sin(a+.3*j))
              for a in (tau*k/14 for k in range(14))],.0025,root,True,res=0)
    tube('loose fibre',cord[1],[(.012,0,-.038),(.026,.005,-.079),(.017,.01,-.125),
         (.03,.01,-.181),(.026,.005,-.23),(.045,.012,-.252)],.0019,root,res=0)
    sway_tool(root,8.6,-.41,6.7,-3.1)


def spares():
    # Oxidised wire tie and empty bent nails on the two battens.
    for x,z in ((.743,.508),(-.164,.639),(-.198,.643)):
        tube('crooked nail',iron,[(x,.106,z),(x+.004,.126,z-.002),(x+.006,.141,z+.008)],.0036)
        disc('nail head',zinc,(x+.006,.141,z+.008),.0065,.003,(-.94,.05,0),10)
    for i in range(3):
        pts=[]
        for k in range(37):
            a=tau*k/36
            pts.append((-.157+(.029+i*.002)*cos(a)+.004*sin(a*2+i),
                        .128+i*.003+.0025*sin(3*a),.5898+.052*sin(a)+.005*cos(3*a)))
        tube('spare tie',ginger if i==1 else brass,pts,.0017,closed=True,res=0)
    tube('offcut',scale,[(-.185,.134,.558),(-.166,.142,.550),(-.149,.143,.542),(-.158,.14,.51),(-.139,.138,.478)],.0017)
