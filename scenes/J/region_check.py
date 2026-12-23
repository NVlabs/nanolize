"""LM-5 • J • commander's right controller, guard and procedure card.

All geometry in metres, local to the supplied cockpit datums. CAB_Core.ACA is
the sole rigid moving mount. The hand builder mates to that same transform.
"""
import math
import random

import bpy
from math import pi, tau, sin, cos, radians as rad
from mathutils import Vector, Euler
import base as B
import shared

SEED = 19690720
GRIP_SIDES = 104
TRIGGER_RIBS = 5
FOLD_RADII = (49.10,43.28,37.98,32.67,27.41,22.22)  # root stations, mm
PLEATS = len(FOLD_RADII) - 1
RETAINERS = 6
BOOT_SIDES = 128
DECK_HEIGHT = -.0064
RAKE = math.atan(120/420)
CAPS = 9
PRINT_DPM = 12
LEAVES = 3
TABS = 2
WIRES = 2
TOGGLES = 3
ZERO = (0,0,0)
FACING_LEFT = (0,-pi/2,0)


def _part(parent, stem):
    return [o for o in parent.children if o.name.startswith('CAB_Core.') and o.name.split('.')[1]==stem]


class Workshop(shared._Kit):
    """Prefix and link using the common primitives. Keep materials private."""
    def __init__(self):
        super().__init__('CHECK_CDR')
        self.collection = bpy.data.collections.new('CHECK')
        bpy.context.scene.collection.children.link(self.collection)
        self.rng = random.Random(SEED)
        self.cabin = B.ob(B.CABIN)
        self.aca = B.ob(B.ACA)
        self.stand = self.aca.parent
        self.p5 = B.ob('CAB_Core.Panel5')
        self.throttle = B.ob('CAB_Core.TTCA').parent
        self.coat = self.mat('Enamel','798586',.22,.47,noise=364,bump=.000104)
        self.rail = self.mat('Frame','4F595F',.32,.5,noise=310,bump=.000092)
        self.shadow = self.mat('Isolator','1B1E21',.04,.66,noise=160,bump=.000042)
        self.dural = self.mat('Burnished',shared.DURAL,.92,.345,noise=97,bump=.000024)
        self.steel = self.mat('Nickel','8B9193',.88,.385,noise=213,bump=.000016)
        self.boot = self.mat('Bellows','C3C5B7',.006,.527,noise=734,bump=.000143)
        self.cream = self.mat('Resin','DCCFAF',.035,.345,noise=178,bump=.000032)
        self.face = self.mat('Paper','A89C81',0,.74,noise=839,bump=.000033)
        self.ink = self.mat('Type','48433C',0,.72)
        self.label = self.mat('Stencil','C3C6BB',0,.61)
        self.binding = self.mat('Linen','928366',.01,.64,noise=599,bump=.00006)


def _paint(material,amount=.23,scale=102.,stipple=.000095):
    """Two lengths in the same coating. A soft, uneven pigmentation below
    a fine sprayed tooth. Keep the chrome and paper separate from this."""
    t=material.node_tree
    N=t.nodes
    L=t.links.new
    p=N['Principled BSDF']
    space=next(n for n in N if n.type=='TEX_COORD')
    space.location=(-1270,100)
    wash=N.new('ShaderNodeTexNoise')
    wash.location=(-951,591)
    wash.inputs['Scale'].default_value=scale
    wash.inputs['Detail'].default_value=4.8
    wash.inputs['Roughness'].default_value=.57
    L(space.outputs['Object'],wash.inputs[0])
    orange=N.new('ShaderNodeTexNoise')
    orange.location=(-911,-376)
    orange.inputs['Scale'].default_value=1470.
    orange.inputs['Detail'].default_value=2
    L(space.outputs['Object'],orange.inputs[0])
    mix=N.new('ShaderNodeMixRGB')
    mix.location=(-653,635)
    rgb=material.diffuse_color
    for i,f in enumerate((1-amount,1+amount),1):
        mix.inputs[i].default_value=tuple(c*f for c in rgb[:3])+(1.,)
    L(wash.outputs[0],mix.inputs[0])
    L(mix.outputs[0],p.inputs['Base Color'])
    old=next(n for n in N if n.type=='BUMP')
    tooth=N.new('ShaderNodeBump')
    tooth.inputs['Distance'].default_value=stipple
    tooth.inputs['Strength'].default_value=.56
    tooth.location=(-595,-362)
    L(orange.outputs[0],tooth.inputs['Height'])
    L(tooth.outputs['Normal'],old.inputs['Normal'])


def finishes(k):
    _paint(k.coat,.196,128,.000172)
    _paint(k.rail,.243,84,.000167)
    _paint(k.steel,.19,118,.000034)
    _paint(k.dural,.12,168,.000045)
    _paint(k.boot,.212,121,.000184)
    k.grey=k.mat('Edge enamel','6C797B',.25,.48,noise=335,bump=.000178)
    k.baked=k.mat('Inspector lacquer','AB5037',.27,.43,noise=540,bump=.000047)
    k.gun=k.mat('Blackened stainless','80837E',.85,.45,noise=44,bump=.000044)
    k.scuff=k.mat('Worn paint','9D9D87',.52,.48,noise=478,bump=.000084)


def paint_mark(k,stud,angle,length=.006):
    """Thin fracture of dark inspection lacquer across a washer and flange."""
    path=[(0.,0.),(.00345,.00006),(.00358,.00024),(.00387,.00053),
          (.00404,.00066),(.00438,.00064),(.00446,.00048),
          (.00466,.0001),(.00525,0.),(length,0.)]
    # First point hidden below the head. The stripe has a brush-width edge.
    v=[]
    for i,(r,z) in enumerate(path[1:]):
        w=.00052+.00017*sin(i*1.4)
        a=.00016*cos(i*1.4)
        for d in (-w,w):
            v.append((r,a+d,.000057+z))
    o=k.mesh('Lacquer stripe',v,[(i,i+2,i+3,i+1) for i in range(0,len(v)-2,2)],
             k.baked,stud,True)
    o.rotation_euler.z=angle


def scuff(k,p,x,y,z,size,phi,mat):
    """Edge break where a substrate shows through a skin of paint."""
    v=[]; n=23
    for i in range(n):
        a=tau*i/n
        t=1.0+.17*sin(a*7+.8)+k.rng.uniform(-.12,.1)
        v.append((cos(a)*t*size,sin(a)*(.17+.059*sin(4*a))*size*t,0))
    o=k.mesh('Chip',v,[tuple(range(n))],mat,p)
    o.location=(x,y,z)
    o.rotation_euler.z=phi


def _plate_finish(k,positions):
    """Bake use into the paint. Coordinates measure mm across and up from
    the centre of the cover. The three channels store loss of paint, finger
    contact and dirt respectively. Nothing projects past the rolled edge.
    """
    import numpy as np
    rng=random.Random(120739)
    res=10
    w,h=201*res,121*res
    fields=np.zeros((h,w,4),np.float32)
    fields[...,3]=1
    grain=np.random.default_rng(727).standard_normal((h,w),dtype=np.float32)

    def rub(x,y,a,b,phi,channel,amount=.8,hardness=1.,tear=.16):
        x=(x+100.5)*res
        y=(y+60.5)*res
        ax=a*res
        by=b*res
        c,s=cos(phi),sin(phi)
        dx=2.2*(abs(ax*c)+abs(by*s))+2
        dy=2.2*(abs(ax*s)+abs(by*c))+2
        l,r=max(0,int(x-dx)),min(w,int(x+dx+1))
        t,u=max(0,int(y-dy)),min(h,int(y+dy+1))
        if l>=r or t>=u:return
        Y,X=np.ogrid[t:u,l:r]
        X=X.astype(np.float32)-x
        Y=Y.astype(np.float32)-y
        along=(c*X+s*Y)/ax
        across=(-s*X+c*Y)/by
        e=along**2+across**2
        n=grain[t:u,l:r]
        # Just enough asymmetry to break the machined outline.
        e+=tear*(.51*np.cos(11*along+across)+.39*np.sin(7*across+5*along)+n*.59)
        m=fields[t:u,l:r,channel]
        np.maximum(m,amount*np.clip((1-e)*hardness,0,1),out=m)

    # The flange is wiped clean more often than the recess. Grey primer
    # shows between fresh metal and the thin edge of the eggshell enamel.
    X=np.arange(w,dtype=np.float32)[None,:]
    Y=np.arange(h,dtype=np.float32)[:,None]
    dist=np.minimum(np.minimum(X,w-1-X),np.minimum(Y,h-1-Y))/res
    fields[...,2]=np.clip(.64-.135*dist+.047*grain,0,.9)
    for i,(x,y) in enumerate(positions):
        x*=1000
        y*=-1000
        rub(x,y,9.4,7.5,1.36*i,2,.67,1.2,.105)
        rub(x,y,5.8,5.4,.65,2,.96,2.7,.14)
        if i not in (1,2,3,5):continue
        phi=(0.,3.9,2.05,-.78,.12,2.5)[i]
        # Little arcs left by the edges of a loose washer.
        for t in range(16):
            a=phi+t*.047
            r=4.45+.16*sin(t*.34)
            rub(x+r*cos(a),y+r*sin(a),.45,.24+.09*sin(t*.52),a+pi/2,0,.74,2.9,.46)
        # Two close cuts end in the same direction, at different lengths.
        for n in range(2):
            a=phi+.12*n
            length=rng.uniform(4.8,10.)
            for t in range(14):
                f=t/13
                r=4.+length*f
                side=.38*sin(f*2.51)+.34*n
                rub(x+r*cos(a)-side*sin(a),y+r*sin(a)+side*cos(a),
                    1.,.062+.11*(1-f),a,0,(.71-.47*f)*(1.-.33*n),2.,.32)
    for x,y,a in ((87,46,-.45),(97,-13,1.65),(-34,46,2.45),(-93,50,.13),
                  (-44,-58,.15),(52,58.7,-.084),(56,58.38,-.18),(72,-49,-.62),
                  (89,-53,.93),(35,55.8,1.64),(1,58.6,.1),(-89,-17,.41),
                  (91,49,1.53),(-98.5,19,1.53),(98.5,33,1.37),
                  (-21,58.6,.075),(-24,58.9,-.16),(62,58.6,.21)):
        rub(x,y,rng.uniform(.62,2.3),rng.uniform(.23,.74),a,0,rng.uniform(.65,.94),3.1,.53)
        rub(x+.58,y+.48,.48,.21,a-.16,0,.67,2.7,.8)
    # Heel-of-hand sweep and a few short skid marks below the switches.
    for x,y,a,b,phi in ((16,30,29,12,.33),(28,29,25,8,.51),(71,-8,13,28,.2),
                         (35,-33,22,8,-.51),(-11,4,28,10,.5)):
        rub(x,y,a,b,phi,1,.63,1.17,.096)
        for _ in range(6):
            d=rng.uniform(-b,b)
            rub(x-sin(phi)*d,y+cos(phi)*d,a*.78,rng.uniform(.23,1.5),phi-.092,1,.64,1.2,.32)
    # Old adhesive beside the remaining closure. Incomplete contact at
    # the ends leaves a short, ragged crescent around the tape.
    for j in range(44):
        a=j*.98-21
        rub(-27+a*.09,1+a,.6+rng.random()*1.87,1.34,1.22,2,rng.uniform(.19,.57),1.72,.39)
    for j in range(17):
        x=rng.uniform(-20,-2)
        y=25+.042*x+rng.uniform(-.7,.7)
        rub(x,y,1.38,.65,-.18,2,.39,1.55,.41)
    np.clip(fields,0,1,out=fields)
    pic=bpy.data.images.new('CHECK_Access wear',w,h,alpha=False)
    pic.colorspace_settings.name='Non-Color'
    pic.pixels.foreach_set(fields.ravel())
    pic.update()
    pic.pack()
    coat=k.coat.copy()
    coat.name='CHECK_Access enamel'
    tree=coat.node_tree
    n=tree.nodes
    p=n['Principled BSDF']
    wire=tree.links.new

    def add(name,x,y):
        o=n.new('ShaderNode'+name)
        o.location=(x,y)
        return o
    def math2(mode,src,val,x,y):
        o=add('Math',x,y)
        o.operation=mode
        wire(src,o.inputs[0])
        if isinstance(val,float):o.inputs[1].default_value=val
        else:wire(val,o.inputs[1])
        return o.outputs[0]
    def layer(mask,src,tint,x,y):
        o=add('MixRGB',x,y)
        wire(mask,o.inputs[0])
        wire(src,o.inputs[1])
        o.inputs[2].default_value=shared._rgba(tint)
        return o.outputs[0]
    axes=add('SeparateXYZ',-963,1173)
    wire(next(t for t in n if t.type=='TEX_COORD').outputs['Generated'],axes.inputs[0])
    uv=add('CombineXYZ',-786,1176)
    wire(axes.outputs['X'],uv.inputs['X'])
    wire(axes.outputs['Z'],uv.inputs['Y'])
    tex=add('TexImage',-584,1250)
    tex.image=pic
    tex.extension='EXTEND'
    wire(uv.outputs[0],tex.inputs[0])
    fields=add('SeparateColor',-280,1270)
    wire(tex.outputs[0],fields.inputs[0])
    chip,rubbed,soil=fields.outputs[:3]
    paint=p.inputs['Base Color'].links[0].from_socket
    worn=layer(soil,paint,'282F31',-53,911)
    hands=layer(rubbed,worn,'67757A',170,898)
    wire(layer(chip,hands,'BCBEB6',426,766),p.inputs['Base Color'])
    wire(math2('MULTIPLY_ADD',chip,.55,388,432),p.inputs['Metallic'])
    p.inputs['Metallic'].links[0].from_node.inputs[2].default_value=.207
    gloss=math2('MULTIPLY',rubbed,.183,14,332)
    wire(math2('SUBTRACT',p.inputs['Roughness'].links[0].from_socket,gloss,221,188),p.inputs['Roughness'])
    rough=add('Bump',447,-169)
    rough.inputs['Strength'].default_value=.77
    rough.inputs['Distance'].default_value=.00015
    rough.invert=True
    wire(chip,rough.inputs['Height'])
    wire(p.inputs['Normal'].links[0].from_socket,rough.inputs['Normal'])
    wire(rough.outputs['Normal'],p.inputs['Normal'])
    p.location=(723,345)
    next(o for o in n if o.type=='OUTPUT_MATERIAL').location=(1014,365)
    return coat


def keeper(k,p):
    """A hook strip for a loose cue card. The cut web has a woven
    selvedge on both long sides, a compressed centre and a few loose hooks."""
    blue=k.mat('Keeper backing','49575F',0,.74,noise=370,bump=.00022)
    cloth=k.mat('Hook pile','37454A',0,.81,noise=1780,bump=.00038)
    border=k.mat('Selvedge','697275',.07,.71,noise=1150,bump=.000283)
    _paint(cloth,.82,341,.00062)
    cloth.node_tree.nodes['Principled BSDF'].inputs['Sheen Weight'].default_value=.325
    linen=k.empty('Fastening strip',(-.043,.0011,0),(0,0,.086),p)
    k.box('Adhesive',(.00036,-.00026,.00021),(.0255,.0495,.00048),k.grey,linen,bevel=.0002)
    k.box('Backing',(0,0,.00065),(.025,.049,.00058),blue,linen,bevel=.00027)
    rng=random.Random(641)
    for side in (-1,1):
        k.box('Selvedge',(side*.01173,0,.000925),(.00161,.0489,.00039),
              border,linen,bevel=.00019)
    v=[]; f=[]
    nx=7
    for j in range(24):
        for i in range(nx):
            x=21.64*(i/(nx-1)-.5)
            y=49.*(j/23-.5)
            if i==0 or i==nx-1:x+=rng.uniform(-.18,.21)
            if j==0 or j==23:y+=rng.uniform(-.46,.28)
            z=1.97+rng.uniform(-.193,.12)+.15*sin(y*.57+x)
            z-=.69*math.exp(-((y-7.-.48*x)/8.2)**2-((x+5)/7.3)**2)
            if j in (0,23) or i in (0,nx-1):z*=.71
            v.append((.001*x,.001*y,.001*z))
            if j and i:
                t=j*nx+i
                f.append((t-nx-1,t-nx,t,t-1))
    pile=k.mesh('Loops',v,f,cloth,linen,True)
    sol=pile.modifiers.new('Backing','SOLIDIFY')
    sol.thickness=.00133
    # A narrow lockstitch along the woven edges. The hook pile has worn
    # low on one side, and two long stitches have come out of the selvage.
    thread=k.mat('Binder stitch','89918C',.01,.71,noise=1226,bump=.000091)
    selvage=random.Random(503)
    rails=[]; faces=[]
    for d in (-1.,1.):
        for i in range(20):
            x=11.8*d+selvage.uniform(-.113,.095)
            y=(i-9.5)*2.32+selvage.uniform(-.14,.14)
            if d<0 and i in (5,6):
                continue
            h=selvage.uniform(.79,1.05)
            u=selvage.uniform(.133,.195)
            for j,(dy,z) in enumerate(((-h,1.02),(-h*.7,1.31),(h*.51,1.35),(h,1.03))):
                for a in (-1,0,1):
                    rails.append(((x+a*u+.06*dy)*.001,(y+dy)*.001,(z-.132*a*a)*.001))
                if j:
                    n=len(rails)-6
                    faces.extend([(v,v+1,v+4,v+3) for v in (n,n+1)])
    k.mesh('Lock stitch',rails,faces,thread,linen,True)
    k.tube('Loose binder',[(-.01176,-.0127,.00099),(-.01181,-.0122,.00143),
                       (-.01204,-.0112,.00166),(-.01265,-.0099,.00151),
                       (-.01295,-.0091,.00138),(-.01285,-.00833,.00124),
                       (-.01225,-.0071,.00131),(-.01181,-.0065,.00105)],.000107,
                       thread,linen,res=1)
    # The fibre ends run out of the compressed top cut. Keep the shaded
    # lower hem tight against the adhesive, where it catches a sleeve.
    for i in range(14):
        x=-.0104+rng.random()*.0208
        y=-.02325
        u=rng.uniform(-.00084,.00084)
        d=rng.uniform(-.00118,-.00203)
        k.tube('Fray',[(x,y,.00083),(x+u,y+.4*d,.00146),
             (x+u*1.19,y+d,.00193),(x+1.42*u,y+d*1.1,.00162)],.000091,
             border if i in (3,6,9) else blue,linen,res=0)


def plate_tag(k,p):
    # Face only the service edge. The nomenclature is engraved through a
    # black skin, seated on the cover with two small clinch rivets.
    black=k.mat('Nameplate','242C30',.44,.48,noise=291,bump=.000051)
    engraving=k.mat('Cut legend','B6B8A8',.19,.62,noise=714,bump=.000065)
    plate=k.empty('Nomenclature',(.050,-.022,0),(0,0,pi-.022),p)
    k.box('Tag stock',(0,0,.00036),(.049,.014,.00076),k.gun,plate,bevel=.00033)
    k.box('Tag face',(0,0,.00070),(.04845,.01366,.00029),black,plate,bevel=.00014)
    for name,y,h,w in (('ATTITUDE',.00258,.00276,.0198),('CONTROLLER',-.00222,.0027,.0255)):
        t=k.text('Equipment',name,(.00009,y,.000873),h,engraving,plate,ZERO,width=w)
        t.data.resolution_u=2
    for d in (-1,1):
        k.cyl('Rivet',(d*.0211,.00022*d,.00088),.00151,.00081,k.steel,plate,n=14,bevel=.00026)
        k.cyl('Punch',(d*.0211,.00022*d,.001302),.00039,.000086,k.gun,plate,n=10)
    scuff(k,plate,.0141,-.00655,.000879,.00142,.05,k.steel)
    scuff(k,plate,-.02396,.00241,.000876,.00074,1.67,k.steel)


def access(k,p):
    positions=((-.089,-.051),(-.035,-.051),(.037,-.051),(.090,-.051),(.090,.003),
                (.090,.050),(.035,.050),(-.035,.050),(-.089,.050))
    coat=_plate_finish(k,positions)
    cover=k.box('Patch plate',(-.057,-.127,.086),(.201,.006,.121),coat,k.stand,bevel=.002)
    cover.modifiers[0].segments=4
    plate_tag(k,p)
    keeper(k,p)
    for j,(x,y) in enumerate(positions[:CAPS]):
        bolt=stud(k,p,(x,y,0),r=(.00344,.00358,.00339,.00352,.00335,.00353,.00341,.00348,.0034)[j],
                  scar=j in (0,2,5),chip=j in (1,5))
        if j in (0,3,7):
            # Alternate slots sit at different angles even in foreshortening.
            head=next(o for o in bolt.children if '.Screw' in o.name)
            head.rotation_euler.z={0:1.21,3:.135,7:-.36}[j]
        if j in (0,2):
            lock_mark(k,bolt)
            seal=next(o for o in bolt.children if '.Torque witness' in o.name)
            seal.rotation_euler.z=(.84 if j==0 else 2.31)
            seal.scale=(.95,1.27,.98)
        if j in (1,4,7):
            head=next(o for o in bolt.children if '.Screw' in o.name)
            head.material_slots[0].link='OBJECT'
            head.material_slots[0].material=k.gun
        if j in (3,6):paint_mark(k,bolt,(-1.97 if j==3 else .71),.0071)
    scuff(k,p,.089,.046,.000045,.00175,-.4,k.scuff)
    scuff(k,p,.087,-.055,.000043,.00131,.47,k.steel)
    scuff(k,p,.096,-.018,.000041,.00167,1.59,k.grey)
    scuff(k,p,.0966,-.0159,.000043,.00053,1.64,k.steel)
    # Short arcs begin where the driver has slipped off a fastener.
    witness(k,p,(.087,-.048,0),2.22,.0096,k.grey)
    witness(k,p,(.0895,-.047,0),2.07,.0053,k.scuff)
    witness(k,p,(.083,.0051,0),2.87,.007,k.grey)
    # Thin secondary fold and the rolled exposed edge of the return.
    k.box('Cover stop',(.1002,-.0003,-.0024),(.0027,.114,.003),k.grey,p,bevel=.001)
    k.box('Folded seam',(0,.0574,-.00013),(.197,.0012,.00112),k.grey,p,bevel=.00054)


def trough_corner(k,tray):
    # Long channel terminates in a return at the accessible end.
    end=k.empty('Bridge heel',(-.1006,-.023,-.003),(0,-pi/2,0),tray)
    k.box('Flange cork',(0,0,.0002),(.050,.053,.0019),k.shadow,end,bevel=.00055)
    k.box('Flange cover',(0,0,.00145),(.051,.052,.0025),k.grey,end,bevel=.0012)
    for s in (-1,1):
        stud(k,end,(s*.017,.014,.0027),r=.00288)
    # Worn edge right at the end. The facing behind the operator stays quiet.
    scuff(k,end,-.020,.013,.00274,.0022,.6,k.scuff)
    witness(k,end,(-.013,.013,.0027),-.63,.0036,k.steel)
    k.box('Separator',(-.1007,.012,-.002),(.003,.011,.059),k.rail,tray,bevel=.001)
    for s in (-1,1):
        k.box('End crease',(s*.091,.015,.028),(.002,.010,.002),k.rail,tray,bevel=.0006)


def lamp_support(k,light,q):
    # Tie the shielded fixture to the high inboard corner of the instrument rack.
    p=Vector(B.CHECK_LIGHT)+q @ Vector((.086,0,.016))
    t=Vector((-.362,-1.901,5.364))
    elbow=p.lerp(t,.38)+Vector((0,0,.035))
    for u,v in ((p,elbow),(elbow,t)):
        k.rod('Lamp stay',u,v,.0086,k.rail,k.cabin,n=14)
    k.cyl('Lamp trunnion',elbow,.012,.024,k.steel,k.cabin,(0,pi/2,0),n=18,bevel=.001)
    k.box('Mounting pad',t,(.054,.068,.042),k.rail,k.cabin,bevel=.0035)
    k.box('Rear hinge',(.086,0,.019),(.042,.032,.014),k.rail,light,bevel=.0034)


def task_light(k):
    name = 'CHECK_LAMP_Panel'
    lamp = bpy.data.lights.new(name,'AREA')
    lamp.shape='RECTANGLE'
    lamp.size=.24
    lamp.size_y=.07
    lamp.spread=B.CHECK_SPREAD
    lamp.use_temperature=True
    lamp.temperature=4800
    lamp.energy=B.CHECK_WATTS
    q=(Vector(B.ACA_POS)-Vector(B.CHECK_LIGHT)).to_track_quat('-Z','Y')
    l=k._obj('Panel practical',lamp,B.CHECK_LIGHT,q,k.cabin)
    l.name=name
    lamp_support(k,l,q)
    # Blackened return flanges. Lamp's local -Z points at the grip.
    k.box('Light case',(0,0,.011),(.257,.088,.018),k.rail,l,bevel=.003)
    for s in (-1,1):
        k.box('Screen',(0,s*.041,-.003),(.255,.002,.016),k.shadow,l,bevel=.0006)
        k.box('End',(s*.126,0,-.003),(.002,.081,.016),k.shadow,l,bevel=.0006)


def private(o,mat):
    """Change the finish on a single shared part, never its linked copies."""
    if o.data.users>1 or not o.data.name.startswith('CHECK_'):
        o.data=o.data.copy()
        o.data.name='CHECK_'+o.name.split('.',1)[1]
    o.data.materials[0]=mat


def _finish(k):
    """Cast resin. Glove polish follows the bearing surfaces of the handle."""
    m=k.cream
    tree=m.node_tree
    nodes=tree.nodes
    link=tree.links.new
    p=nodes['Principled BSDF']
    def add(typ,x,y):
        o=nodes.new('ShaderNode'+typ)
        o.location=x,y
        return o
    coord=next(n for n in nodes if n.type=='TEX_COORD')
    coord.location=(-1500,100)
    for o in list(nodes):
        if o.type=='TEX_NOISE':
            o.location=(-1240,-570)
        if o.type=='MAP_RANGE':
            nodes.remove(o)
    def noise(x,y,s,d):
        o=add('TexNoise',x,y)
        link(coord.outputs['Object'],o.inputs[0])
        o.inputs['Scale'].default_value=s
        o.inputs['Detail'].default_value=d
        o.inputs['Roughness'].default_value=.65
        return o.outputs['Fac']
    def calc(x,y,op,a,b):
        o=add('Math',x,y)
        o.operation=op
        for i,inp in enumerate((a,b)):
            if isinstance(inp,float):o.inputs[i].default_value=inp
            else:link(inp,o.inputs[i])
        return o.outputs[0]
    def mix(x,y,t,a,b):
        o=add('MixRGB',x,y)
        link(t,o.inputs[0])
        for i,inp in enumerate((a,b),1):
            if isinstance(inp,str):o.inputs[i].default_value=shared._rgba(inp)
            else:link(inp,o.inputs[i])
        return o.outputs[0]
    wash=noise(-1220,840,95,3.1)
    pores=noise(-1220,310,998,1.74)
    grain=noise(-1200,-80,496,3.8)
    rub=add('Attribute',-1220,1190)
    rub.attribute_name='CHECK_Polish'
    polish=calc(-970,1140,'MULTIPLY',rub.outputs['Fac'],wash)
    wear=calc(-735,1030,'MULTIPLY',polish,1.62)
    body=mix(-960,815,wash,'BAAF8C','FFF7DB')
    marks=mix(-510,860,wear,body,'B79C67')
    pits=add('MapRange',-935,400)
    link(pores,pits.inputs[0])
    pits.inputs[1].default_value=.683
    pits.inputs[2].default_value=.815
    tint=mix(-260,630,pits.outputs[0],marks,'948774')
    # Fine tracks from drawing a glove over the nose. Follow the rise of
    # the grip. They vanish into the original finish between contact areas.
    plane=add('VectorRotate',-1250,1610)
    plane.rotation_type='X_AXIS'
    plane.inputs['Angle'].default_value=.314
    link(coord.outputs['Object'],plane.inputs['Vector'])
    axis=add('VectorMath',-1030,1570)
    axis.operation='MULTIPLY'
    link(plane.outputs[0],axis.inputs[0])
    axis.inputs[1].default_value=(.71,.085,1.)
    worn=add('TexNoise',-830,1560)
    link(axis.outputs[0],worn.inputs[0])
    worn.inputs['Scale'].default_value=2140.
    worn.inputs['Detail'].default_value=1.35
    worn.inputs['Roughness'].default_value=.59
    cuts=add('MapRange',-622,1520)
    link(worn.outputs[0],cuts.inputs[0])
    cuts.inputs[1].default_value=.656
    cuts.inputs[2].default_value=.786
    trace=calc(-411,1420,'MULTIPLY',cuts.outputs[0],wear)
    toned=mix(-38,867,trace,tint,'957F64')
    link(toned,p.inputs['Base Color'])
    # Coarse and fine variations have quite different lengths.
    raw=calc(-915,70,'MULTIPLY',grain,.40)
    sat=calc(-712,75,'ADD',raw,.176)
    polished=calc(-502,135,'MULTIPLY',wear,.227)
    rough=calc(-268,275,'SUBTRACT',sat,polished)
    abrasion=calc(-207,1360,'MULTIPLY',trace,.27)
    link(calc(176,490,'ADD',rough,abrasion),p.inputs['Roughness'])
    tooth=add('Bump',-465,-650)
    tooth.inputs['Strength'].default_value=.57
    tooth.inputs['Distance'].default_value=.000071
    link(pores,tooth.inputs['Height'])
    coarse=next(o for o in nodes if o.type=='BUMP' and o!=tooth)
    coarse.location=(-235,-530)
    coarse.inputs['Distance'].default_value=.000266
    link(tooth.outputs['Normal'],coarse.inputs['Normal'])
    # The parting land is cut back flush at the thumb. Put the remaining
    # trace in the normal, so there is no separate cord crossing the crown.
    split=add('SeparateXYZ',-1210,-776)
    link(coord.outputs['Object'],split.inputs[0])
    shifted=calc(-1015,-780,'MULTIPLY_ADD',wash,.00039)
    link(split.outputs['X'],shifted.node.inputs[2])
    side=calc(-827,-779,'SUBTRACT',shifted,.000195)
    distance=calc(-627,-774,'ABSOLUTE',side,0.)
    edge=add('MapRange',-448,-876)
    edge.interpolation_type='SMOOTHSTEP'
    link(distance,edge.inputs[0])
    edge.inputs[1].default_value=.00023
    edge.inputs[2].default_value=.000027
    ridge=calc(-235,-880,'MULTIPLY',edge.outputs[0],grain)
    dressed=calc(-47,-875,'SUBTRACT',1.,wear)
    relief=calc(134,-826,'MULTIPLY',ridge,dressed)
    seam=add('Bump',311,-613)
    seam.inputs['Distance'].default_value=.000085
    seam.inputs['Strength'].default_value=.88
    link(relief,seam.inputs['Height'])
    link(coarse.outputs['Normal'],seam.inputs['Normal'])
    link(seam.outputs['Normal'],p.inputs['Normal'])
    p.location=(582,200)
    next(o for o in nodes if o.type=='OUTPUT_MATERIAL').location=(954,200)
    p.inputs['Coat Weight'].default_value=.08
    p.inputs['Coat Roughness'].default_value=.27
    return m


def soften(seq, steps=3):
    """Uniform cardinal spline through closely spaced measured sections."""
    for j in range(len(seq)-1):
        a,b,c,d=(seq[max(0,min(len(seq)-1,i))] for i in (j-1,j,j+1,j+2))
        for s in range(steps):
            t=s/steps
            yield tuple(y+.5*t*(z-x+t*(2*x-5*y+4*z-w+t*(3*(y-z)+w-x)))
                        for x,y,z,w in zip(a,b,c,d))
    yield seq[-1]


def bridge(n,rings,closed=False):
    return [(j*n+i,j*n+(i+1)%n,((j+1)%rings)*n+(i+1)%n,((j+1)%rings)*n+i)
            for j in range(rings if closed else rings-1) for i in range(n)]


def turned(k,name,parent,mat,rz,n=48,center=ZERO,rotation=ZERO,closed=False):
    v=[(.001*r*cos(tau*i/n),.001*r*sin(tau*i/n),.001*z)
       for r,z in rz for i in range(n)]
    f=bridge(n,len(rz),closed)
    if not closed:f.extend((tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))))
    item=k.mesh(name,v,f,mat,parent,True)
    if not closed:
        item.data.polygons[-1].use_smooth=item.data.polygons[-2].use_smooth=False
    item.location=center
    item.rotation_euler=rotation
    return item


def tooling(k,grip,coords):
    """The thin line left by dressing the cap of the casting, with fine
    scratches where the glove has dragged grit across the resin. The UVs
    are in the grip frame, measured in the plane of the trigger."""
    import numpy as np
    uv=grip.data.uv_layers.new(name='CHECK_Crown')
    uv.data.foreach_set('uv',[v for loop in grip.data.loops for v in
                       ((.032-coords[loop.vertex_index][1])/.080,
                        (coords[loop.vertex_index][2]-.139)/.050)])
    rng=np.random.default_rng(1228)
    res=16
    w,h=80*res,50*res
    Z,Y=np.ogrid[:h,:w]
    Z=139+Z.astype(np.float32)/res
    Y=Y.astype(np.float32)/res-32
    n=rng.standard_normal((h,w),dtype=np.float32)
    def patch(y,z,a,b):
        return np.exp(-((Y-y)/a)**2-((Z-z)/b)**2)
    band=Z-(166.68+.192*Y-.00208*(Y-21.)**2+.018*np.sin(Y*1.31)+.058*np.sin(.55*Y+1.5))
    strength=np.clip(.73-.49*patch(7,168,11,9)+.21*np.sin(Y*.302)+.115*n,.075,1.)
    change=np.maximum(0.,.211-.0027*abs(Y-19))+.041*np.cos(1.6*Y)
    flash=strength*np.clip((change-abs(band+.044*n))/.132,0.,1.)
    seam=strength*np.exp(-((band+.21)/.114)**2)
    # Small clusters of swipes centred below the parting land, with two
    # much thinner pick marks on the lee side of the trigger.
    rub=patch(-8,162,7.8,5)*.25+patch(19,154,11,5.8)*.31+patch(40,166,4,9)*.32
    mark=np.zeros_like(n)
    for y,z,length,theta in ((-7,161.2,5.7,.154),(-6,162.3,6.3,.22),(-2,163.2,3.4,.176),
                              (12,157,9.3,.27),(15,158,5.2,.26),(19,157,8.5,.34),
                              (22.3,154,8.2,.29),(20,154,4.8,.08),(32,171,4.9,-1.37),
                              (31.5,172,3.7,-1.42),(29,170,6.4,-1.61),(8,173.4,9.7,.13)):
        c,s=cos(theta),sin(theta)
        along=((Y-y)*c+(Z-z)*s)/length
        d=(Z-z)*c-(Y-y)*s+.137*along**2+.026*n
        width=rng.uniform(.064,.139)
        a=np.clip(1-4*along**2,0,1)*np.clip(1.-abs(d)/width,0.,1.)
        np.maximum(mark,rng.uniform(.33,.93)*a,out=mark)
    # A few brown pinholes in the heel of the thumb, not an all-over stain.
    for _ in range(19):
        y,z=rng.choice(((-9,160),(37,165),(29,156)))+rng.normal(0,1.63,2)
        mark+=patch(float(y),float(z),rng.uniform(.058,.22),rng.uniform(.079,.21))*rng.uniform(.26,.91)
    bits=np.ones((h,w,4),np.float32)
    bits[:,:,0]=np.clip(.29*seam+.50*mark+.62*rub*(.7+.31*n),0.,1.)
    bits[:,:,1]=np.clip(.5+.47*flash-.33*seam-.58*mark,0.,1.)
    bits[:,:,2]=np.clip(.42*mark+.37*seam,0.,1.)
    pic=bpy.data.images.new('CHECK_Crown finish',w,h,alpha=False)
    pic.colorspace_settings.name='Non-Color'
    pic.pixels.foreach_set(bits.ravel())
    pic.update()
    pic.pack()
    nodes=k.cream.node_tree.nodes
    link=k.cream.node_tree.links.new
    p=nodes['Principled BSDF']
    tex=nodes.new('ShaderNodeTexImage')
    tex.location=(290,1484)
    tex.image=pic
    tex.extension='EXTEND'
    fields=nodes.new('ShaderNodeSeparateColor')
    fields.location=(621,1240)
    link(tex.outputs[0],fields.inputs[0])
    mix=nodes.new('ShaderNodeMixRGB')
    mix.location=(884,931)
    link(fields.outputs[0],mix.inputs[0])
    link(p.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    mix.inputs[2].default_value=shared._rgba('694E32')
    link(mix.outputs[0],p.inputs['Base Color'])
    damage=nodes.new('ShaderNodeBump')
    damage.location=(895,-23)
    damage.inputs['Strength'].default_value=.76
    damage.inputs['Distance'].default_value=.000114
    link(fields.outputs[1],damage.inputs['Height'])
    link(p.inputs['Normal'].links[0].from_socket,damage.inputs['Normal'])
    link(damage.outputs[0],p.inputs['Normal'])
    dull=nodes.new('ShaderNodeMath')
    dull.operation='MULTIPLY_ADD'
    dull.inputs[1].default_value=.44
    dull.location=(892,607)
    link(fields.outputs[2],dull.inputs[0])
    link(p.inputs['Roughness'].links[0].from_socket,dull.inputs[2])
    link(dull.outputs[0],p.inputs['Roughness'])
    p.location=(1165,510)
    next(o for o in nodes if o.type=='OUTPUT_MATERIAL').location=(1480,510)


def grip(k):
    """One continuous ivory casting, including the four existing finger lobes.
    Same centre, head station, clearances and taper as the shared cylinder.
    The trigger's axis and mounting point also stay fixed.
    """
    original=_part(k.aca,'Rest')
    # Keep the forward lobes inside the envelopes of the shared ellipsoids.
    rests=[o.location*1000 for o in original]
    for stem in ('Grip','Rest','Head','Lower','Trigger'):
        for o in _part(k.aca,stem):
            o.hide_render=True
    # z, semi-width, forward and aft extent, circularity of each section
    # in millimetres. The flared heel meets the boot's moving ferrule.
    heel=[(23.5,20.),(25.5,20.27),(26.10,22.08),(26.19,23.86),
          (26.47,25.55),(27.05,25.87),(27.7,25.83),(28.41,25.35),
          (28.63,24.35),(29.2,23.6),(31.1,22.3),(33.4,21.44),(38.76,20.98)]
    sections=[(z,r,-r,r,1) for z,r in heel]+[
        (44,20.86,-20.86,20.86,1),
        (52,20.72,-20.72,20.72,1),
        (61,20.61,-20.61,20.61,1),(68,20.44,-20.44,20.44,1),
        (77,20.28,-20.28,20.28,1),(87,20.09,-20.09,20.09,1),
        (96,19.91,-19.91,19.91,1),(104,19.78,-19.78,19.78,1),
        (113,19.6,-19.6,19.6,1),(120,19.41,-19.41,19.41,1),
        (127,19.26,-19.26,19.26,1),(134,19.06,-19.06,19.07,1),
        (139,18.98,-19.04,19.0,1),(143,18.97,-19.55,19.0,.993),
        (146,19.22,-20.57,19.3,.945),(148.4,19.68,-22.7,19.7,.90),
        (150.4,20.34,-28,19.94,.795),(151.6,20.78,-34.2,20.14,.705),
        (153.3,21.27,-38.14,20.65,.64),(155.8,21.76,-40.61,21.34,.616),
        (159,22.43,-41.52,21.96,.59),(163.4,22.96,-42.22,21.31,.586),
        (168.8,23.28,-42.78,18.72,.605),(174.,22.63,-42.96,14.12,.63),
        (178.1,20.47,-42.45,9.4,.695),(180.84,17.73,-41.13,3.2,.741),
        (182.43,14.32,-38.45,-2.09,.796),(183.15,9.82,-34.31,-8.9,.854),
        (183.51,5.44,-29.7,-15.36,.917),(183.62,1.9,-25,-20,1),
        (183.64,.4,-22.9,-21.9,1)]
    def powr(u,e):return math.copysign(abs(u)**e,u)
    def patch(pt,c,b):
        return math.exp(-sum(((a-x)/w)**2 for a,x,w in zip(pt,c,b)))
    vv=[]; handling=[]
    n=GRIP_SIDES
    for h,r,fore,aft,roundness in soften(sections,3):
        for i in range(n):
            a=i*tau/n
            x=r*powr(cos(a),roundness)
            y=.5*(fore+aft+(aft-fore)*powr(sin(a),roundness))
            if h<146:
                # Rounded union of post and the original 14 x 14 x 9.7 lobes.
                for rest in rests:
                    axial=(h-rest.z)/.69
                    if abs(axial)>14:continue
                    along=rest.x*cos(a)+rest.y*sin(a)
                    across=rest.y*cos(a)-rest.x*sin(a)
                    reach=14**2-across**2-axial**2
                    if reach>0:
                        add=max(0.,along+math.sqrt(reach)-math.hypot(x,y))
                        swell=add*(1.-math.exp(-add*.9))
                        x+=swell*cos(a)
                        y+=swell*sin(a)
            # LOOK 28 shows a short overhang at the thumb. The high point
            # of the crown is nearer the lever than the thumb.
            tilt=min(1.,max(0,(h-143)/34))
            fall=tilt*tilt*(3-2*tilt)
            z=h+.086*(y+11)*fall
            z-=.147*(y+26)*fall*min(1.,max(0.,(h-159)/20))
            y+=1.1*patch((x,y,z),(0,19,167),(17,8,5))
            p=x,y,z
            a1=patch(p,(-16,10,165),(14,14,14))
            a2=patch(p,(-15,-23,154),(10,19,11))
            a3=patch(p,(-19,-26,173),(13,10,7))+.69*patch(p,(-18,-6,96),(14,24,40))
            nose=patch(p,(0,-43,167),(23,10,20))
            polish=min(1.,a1+a2+a3+nose)
            handling.append(polish)
            # The tooling was polished by hand. Keep broad deviations below
            # one tenth mm so the working land still fits the same glove.
            push=.042*sin(.308*y+.071*x)*sin(.497*z+1.3*a)+.019*cos(.32*z+3*a)
            push*=max(0,min(1,(h-141)/16,(183-h)/5))
            vv.append(((x+push*cos(a))*.001,(y+push*sin(a))*.001,z*.001))
    ff=bridge(n,len(vv)//n)
    ff.extend([tuple(reversed(range(n))),tuple(range(len(vv)-n,len(vv)))])
    grip=k.mesh('Cream grip',vv,ff,_finish(k),k.aca,True)
    attr=grip.data.attributes.new('CHECK_Polish','FLOAT','POINT')
    attr.data.foreach_set('value',handling)
    tooling(k,grip,vv)
    trigger(k)


def trigger(k):
    """LM-6 side profile from LOOK 28. The grey trigger tapers away
    from the black seat. Retain the original mounting centre on ACA.
    Dimensions here are millimetres from the push-piece pivot.
    """
    nose=k.empty('Push piece',(0,-.046,.165),ZERO,k.aca)
    paddle=k.mat('Satin lever','9B9F99',.43,.37,noise=372,bump=.00012)
    edge=k.mat('Thumb grooves','787F80',.51,.35,noise=384,bump=.000041)

    def section(name,outline,half_width,mat,r):
        n=len(outline)
        v=[(x*.001,y*.001,z*.001) for x in (-half_width,half_width) for y,z in outline]
        f=bridge(n,2)+[tuple(reversed(range(n))),tuple(range(n,2*n))]
        o=k.mesh(name,v,f,mat,nose,bevel=r*.001)
        o.modifiers[0].segments=4
        return o

    section('Lip',[(9,-12.6),(9,11),(2.9,11.5),(.84,10.5),(.13,5.9),
                   (1.65,-2.1),(1.23,-5.7),(.65,-9.84),(1.62,-11.41),
                   (4.56,-12.6)],10.97,k.shadow,1.04)
    section('Slide',[(4,-9.4),(4,10),(-2.45,9.1),(-3.88,7),
                     (-3.88,-7.2),(0,-9.4)],8.5,k.gun,.48)
    _paint(paddle,.42,143,.000094)
    section('Trigger',[(.28,-9.6),(1.,-3.6),(-.48,4.7),(-1,10.7),(-7.75,7.21),
                       (-9.42,5.95),(-9.42,-.79),(-8.92,-1.53),(-4.32,-6.22),
                       (-2.02,-9.5)],9.58,paddle,.87)
    # A shallow milled grip on the forward face, with the ends of the
    # cuts carried across the radius of the near corner.
    for i in range(TRIGGER_RIBS):
        z=(.072+1.19*i)*.001
        path=[(-.00957,-.00798,z),(-.00956,-.00865,z),
              (-.00935,-.0091,z),(-.00904,-.00934,z),(-.00868,-.00941,z)]
        path+= [(-x,y,z) for x,y,z in reversed(path)]
        k.tube('Trigger grip',path,.000202,edge,nose,res=1)
    # The peened end of a cross pin in a narrow countersink. The
    # witness swage is offset slightly from the centre of the pivot.
    pin=k.empty('Lever swivel',(-.009583,-.0039,.00294),FACING_LEFT,nose)
    turned(k,'Socket shoulder',pin,k.gun,
            [(1.47,-.09),(1.86,-.09),(1.81,.042),(1.71,.114),(1.53,.106),(1.41,.02)],
            n=23,closed=True)
    turned(k,'Pivot',pin,k.dural,
            [(1.38,-.06),(1.39,.077),(1.21,.187),(.92,.213),(.46,.187),(.39,.14)],
            n=21)
    k.cyl('Centre pop',(.000033,-.000065,.000153),.00038,.000068,k.gun,pin,n=12)
    witness(k,pin,(-.0002,.00191,-.000017),.55,.00248,k.scuff)
    witness(k,pin,(.00021,.00202,-.000016),.48,.0015,k.dural)
    scuff(k,pin,-.00166,-.00305,.000013,.00073,1.29,k.steel)
    scuff(k,pin,.00121,-.00386,.000013,.00119,-1.31,k.dural)



def controls(k):
    # Two rails on their original flanges and the keyed red stop. The inner
    # faces have the softer finish of formed sheet, diffusing the red spill.
    for o in _part(k.p5,'Guard')+_part(k.p5,'Guard lip'):
        private(o,k.steel)
        o.modifiers[0].segments=4
    for o in _part(k.p5,'Enclosure'):
        private(o,k.coat)
    for a in (-1,1):
        x=-.028+a*.026
        k.box('Guard foot',(x,-.0068,.009),(.011,.0068,.059),k.steel,k.p5,bevel=.0014)
        for z in (-.013,.031):
            k.cyl('Peened pin',(x,-.030,z),.0021,.0068,k.rail,k.p5,(0,pi/2,0),n=18,bevel=.00057)
    grommet=k.mat('Phenolic','814632',.04,.53,noise=340,bump=.00011)
    for i in range(TOGGLES):
        x=.065+i*.027
        k.cyl('Switch collar',(x,-.0072,-.033),.00675,.0038,grommet,k.p5,(pi/2,0,0),n=24,bevel=.0005)
        k.cyl('Cup',(x,-.009,-.033),.0047,.0021,k.steel,k.p5,(pi/2,0,0),n=18,bevel=.0004)
    for o in _part(k.p5,'Tip'):
        k._bevel(o,.00164)
    # Painted group lines only, no new lamps or invented switch labels.
    pts=[(.047,-.00033,-.014),(.047,-.00033,-.055),(.049,-.00033,-.057),(.131,-.00033,-.057),
         (.133,-.00033,-.055),(.133,-.00033,-.014)]
    k.tube('Rule',pts,.00041,k.label,k.p5,res=0)
    panel_bridge(k)
    throttle(k)


def _bracket(k,name,parent,coords,width,material):
    """Bent strip described by the *inside* bend along Y and Z."""
    verts=[(x,y,z) for y,z in coords for x in (-width*.5,width*.5)]
    quads=[(i,i+1,i+3,i+2) for i in range(0,len(verts)-2,2)]
    ob=k.mesh(name,verts,quads,material,parent,True)
    sol=ob.modifiers.new('Gauge','SOLIDIFY')
    sol.thickness=.00078
    sol.offset=0
    k._bevel(ob,.00021)
    return ob


def panel_bridge(k):
    # A dark wiring channel along the rear edge of the panel. The leads bow
    # out and down between P-clips and disappear into two strain reliefs.
    loc=Vector(B.PANEL5[0])+Vector((-.0045,.012,.124))
    tray=k.empty('Upper raceway',loc,(rad(-10),0,rad(9.3)),k.cabin)
    k.box('Bridge',(0,-.028,-.005),(.201,.067,.064),k.rail,tray,bevel=.0052)
    k.box('Packing',(0,.0057,-.002),(.192,.003,.049),k.shadow,tray,bevel=.00134)
    for s in (-1,1):
        k.box('Flange',(0,.008,.028*s-.002),(.204,.02,.0065),k.coat,tray,bevel=.0015)
        k.box('End closure',(s*.096,.011,-.002),(.014,.022,.061),k.coat,tray,bevel=.0028)
        k.box('Lamination',(s*.096,.003,-.002),(.015,.002,.061),k.rail,tray,bevel=.00088)
        for z in (-.022,.018):
            stud(k,tray,(s*.096,.022,z),(-pi/2,0,0),.00275)
        k.box('Extension',(s*.079,-.015,-.038),(.023,.027,.022),k.rail,tray,bevel=.0036)
    trough_corner(k,tray)
    sheath=k.mat('Sleeving','777364',.09,.53,noise=410,bump=.000144)
    trace=k.mat('Braided wire','424D54',.14,.47,noise=782,bump=.000171)
    cable_x=(-.077,-.048,.039,.077)
    def curve(t,i):
        drop=0.
        for x,y in zip(cable_x,cable_x[1:]):
            if x<=t<=y:
                u=(t-x)/(y-x)
                drop=(y-x)*4*u*(1-u)
                break
        return Vector((t,.01256+drop*(.033+.011*i),-.0067+.0092*i-(.045+.006*i)*drop))
    for i in range(WIRES):
        points=[curve(a+(b-a)*j/10,i) for a,b in zip(cable_x,cable_x[1:]) for j in range(10)]
        points.append(curve(cable_x[-1],i))
        k.tube('Restrained lead',points,.00425,trace if i==0 else sheath,tray,res=2)
        for s in (-1,1):
            z=-.0067+.0092*i
            k.cyl('Outlet',(s*.085,.01256,z),.00455,.011,k.shadow,tray,(0,pi/2,0),n=20)
            k.cyl('Ferrule',(s*.0776,.01256,z),.00453,.005,k.steel,tray,(0,pi/2,0),n=18,bevel=.00042)
    for x in cable_x[1:3]:
        for z in (-.020,.016):
            stud(k,tray,(x,.00833,z),(-pi/2,0,0),r=.00249)
        k.box('Cushion',(x,.01255,-.0021),(.012,.0101,.0192),k.shadow,tray,bevel=.0039)
        strap=_bracket(k,'Cable keeper',tray,[(.00795,-.024),(.00795,-.014),(.00875,-.012),
                    (.0155,-.0115),(.0171,-.0104),(.0178,-.0084),(.0178,.0042),(.0171,.006),
                    (.0155,.0071),(.00875,.008),(.00795,.010),(.00795,.019)],.009,k.steel)
        strap.location.x=x
    # A short, uneven overlapping band of tied linen near the connector.
    for dx in (-.066,-.0642):
        k.tube('Whipping',[(dx+.00049*cos(t),.013+.00471*cos(t),-.003+.0091*sin(t))
                      for t in (i*tau/24 for i in range(24))],.00069,k.binding,tray,True,res=0)


def throttle(k):
    p=k.throttle
    post=B.ob('CAB_Core.TTCA')
    for stem in ('Grip','Rest','Head'):
        for o in _part(post,stem):
            private(o,k.mat('Throttle resin','C7BD9E',.036,.455,noise=280,bump=.000077))
    for o in _part(p,'Pleat'):
        private(o,k.rail)
    k.box('Throttle return',(-.041,-.131,-.052),(.067,.054,.135),k.rail,p,bevel=.004)
    k.box('Throttle rim',(0,0,-.0161),(.151,.154,.006),k.coat,p,bevel=.0021)
    k.cyl('Lock ring',(0,0,.017),.035,.006,k.steel,p,n=40,bevel=.00085)
    k.cyl('Throttle heel',(0,0,.023),.028,.009,k.coat,p,n=36,bevel=.0014)
    for s in (-1,1):
        stud(k,p,(-.064,s*.062,-.013),r=.0032)
        k.box('Rail foot',(-.060,s*.057,-.0034),(.026,.012,.022),k.rail,p,bevel=.003)
    # The ROD block and its lever already exist. Dress its end plate, split,
    # switch cup and two unused bands around the support strut.
    tip=B.LM_ROD_POS
    q=k.empty('Rate switch housing',tip,ZERO,k.cabin)
    k.box('Joint shim',(-.0285,-.017,-.048),(.002,.074,.052),k.shadow,q,bevel=.00076)
    k.box('Rate plate',(-.0312,-.017,-.048),(.0046,.076,.054),k.coat,q,bevel=.0021)
    for z in (-.066,-.030):
        for y in (-.046,.012):
            stud(k,q,(-.0334,y,z),FACING_LEFT,.00321)
    k.box('Caption',(-.03352,-.017,-.047),(.0005,.046,.018),k.shadow,q,bevel=.00022)
    k.text('Descent rate','RATE OF\nDESCENT',(-.03385,-.017,-.047),.00412,k.label,q,
           (pi/2,0,-pi/2)).data.resolution_u=2
    for z in (-.085,-.113):
        k.box('Keeper',(-.0155,-.024,z),(.005,.083,.008),k.rail,q,bevel=.00172)
    k.cyl('Boot flange',(0,0,-.0132),.0099,.0022,k.dural,q,n=24,bevel=.00072)
    k.cyl('Barrel',(0,0,-.006),.0067,.0082,k.steel,q,n=24,bevel=.00042)
    # Back of the actuator where the coloured handle disappears at frame left.
    k.box('Throttle web',(.055,-.061,-.017),(.034,.068,.094),k.rail,p,bevel=.0038)
    k.box('Cradle',(.045,-.066,.03),(.058,.038,.026),k.coat,p,bevel=.004)
    k.cyl('Thrust trunnion',(.043,-.068,.045),.0132,.052,k.steel,p,(0,pi/2,0),n=20,bevel=.0016)


def control_trim(k):
    """Local knee-panel trim visible past the ACA. Preserve the switch
    detents, legends and their grouping. Only the two low banks at cabin
    left and the two tips on their return are in this view. No edits to
    the shared contact assembly or the main instrument faces."""
    bank=B.ob('CAB_Core.Panel3')
    end=B.ob('CAB_Core.Panel4')
    brown=k.mat('Switch bush','734431',.12,.48,noise=226,bump=.000107)
    knurl=k.mat('Plated ring','9B9B8F',.82,.399,noise=133,bump=.000063)
    rule=k.mat('Grouping','B0B1A2',.03,.66,noise=517,bump=.000074)
    bat=[]
    for j,(colour,r) in enumerate((('A8AD96',.39),('A9A284',.43),('B2B49A',.31),
                                    ('B2B59E',.38),('989F8F',.358))):
        cap=k.mat('Switch ivory '+str(j),colour,.044,r,noise=263,bump=.000115)
        _paint(cap,.295,165,.000055)
        bat.append(cap)
    ink=bpy.data.materials['CAB_Core.Legend'].copy()
    ink.name='CHECK_EMIT_Knee legend'
    p=ink.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=shared._rgba('A9AD9C')
    p.inputs['Emission Strength'].default_value=.106
    for panel in (bank,end):
        def facing(o):
            x,y,z=o.location
            return (x<-.117 and -.067<z<-.025) if panel==bank else (x<-.11 and z>-.025)
        j=0 if panel==bank else 6
        for ob in sorted(_part(panel,'Tip'),key=lambda o:o.name):
            if not facing(ob):continue
            # A rolled shoulder, burr-free nose and a comb of turned metal
            # at the join to the plated stem. Never rotate or translate it.
            private(ob,bat[(0,2,1,3,4,1,0,3)[j]])
            # Rounded noses of the moulded caps. These are local copies,
            # with the same radius, centre, length, axes and stem fit.
            shoulder=(.10,-.03,.15,.08,.035,-.06,.11,.03)[j]
            profile=((3.28,-7.18),(3.79,-6.71),(3.98,-5.5),(4.,4.29),
                     (3.82+shoulder,5.69),(3.37+shoulder,6.53),(2.42,6.99),(.86,7.185))
            n=20
            vv=[(.001*r*cos(tau*i/n),.001*r*sin(tau*i/n),z*.001)
                for r,z in profile for i in range(n)]
            ff=bridge(n,len(profile))
            ff.extend((tuple(reversed(range(n))),tuple(range(len(vv)-n,len(vv)))))
            ob.data.clear_geometry()
            ob.data.from_pydata(vv,[],ff)
            ob.data.polygons.foreach_set('use_smooth',[True]*(len(ff)-2)+[False,True])
            ob.data.update()
            turned(k,'Sleeve',ob,knurl,[(2.86,-8.44),(3.51,-8.44),
                  (3.68,-8.19),(3.61,-6.54),(3.52,-6.37),(2.85,-6.26)],
                  n=14,closed=True)
            j+=1
        for ob in _part(panel,'Boot'):
            if not facing(ob):continue
            # The phenolic packing peeks out from the recess in the hex nut.
            turned(k,'Seal',ob,brown,[(5.93,.02),(6.47,.16),(6.62,.54),
                (6.37,1.72),(5.93,2.01),(5.87,1.55)],n=16,closed=True)
        for ob in _part(panel,'Label'):
            if not facing(ob):continue
            private(ob,ink)
            ob.location.y=-.000049
            # Keep the legend on the lower lip of the group, clear of the
            # lever travel. Use only the original shared panel language.
            if panel==bank:
                ob.location.z=-.062
                ob.data.size=.00262/.71
    def line(x0,x1,z,up):
        # Narrow return at each end of the run, like the rules in LOOK 28.
        path=[(x0,z+up*.009),(x0,z+up*.003),(x0+.00042,z+up*.0014),
              (x0+.00136,z+up*.00045),(x0+.003,z),(x1-.003,z),
              (x1-.00146,z+up*.00045),(x1-.00039,z+up*.0014),
              (x1,z+up*.003),(x1,z+up*.009)]
        v=[]
        for j,pt in enumerate(path):
            a,b=path[max(0,j-1)],path[min(len(path)-1,j+1)]
            n=Vector((a[1]-b[1],b[0]-a[0])).normalized()
            for d in (-.00041,.00041):
                v.append((pt[0]+d*n.x,-.000048,pt[1]+d*n.y))
        k.mesh('Panel lines',v,[(i,i+1,i+3,i+2) for i in range(0,len(v)-2,2)],rule,bank)
    for x in (-.28,-.168):
        line(x-.043,x+.043,-.0695,1.)
        line(x-.043,x+.043,-.0178,-1.)
    # Recessed feet support a wire guard at each end of this group. Keep
    # the middle open for the gloved hand. Both stand below the lever tips.
    for x in (-.334,-.224):
        path=[]
        for z,d in ((-.0685,-1),(-.024,1)):
            if d<0:
                path.extend([(x,-.001,z),(x,-.0097,z),(x,-.012,z+.00061),
                           (x,-.01361,z+.0023),(x,-.01405,z+.0044)])
            else:
                path.extend([(x,-.01405,z-.0044),(x,-.01361,z-.0023),
                           (x,-.012,z-.00061),(x,-.0097,z),(x,-.001,z)])
            k.cyl('Shoulder',(x,-.00104,z),.00321,.00209,k.gun,bank,
                   (pi/2,0,0),n=14,bevel=.00038)
        k.tube('Divider',path,.00142,k.steel,bank,res=2)
    # A trace of locking compound at the foot of the inboard divider.
    # Keep this on the grey paint, not the bright forward curve.
    # Wipe arcs in enamel around the two nuts that catch the light.
    outside=k.empty('Sealant',(0,0,0),(pi/2,0,0),bank)
    scuff(k,outside,-.223,-.0721,.000044,.00104,-.87,k.baked)
    scuff(k,outside,-.2233,-.07331,.000049,.00051,-.52,k.baked)
    for x,y,a in ((-.317,-.045,2.36),(-.245,-.041,.83),(-.189,-.051,-.72)):
        witness(k,outside,(x,y,0),a,.0075,k.scuff)
        scuff(k,outside,x,y,.00005,.00167,a-.09,k.steel)


def fascia(k):
    # A two-step folded edge below panel 3. The return comes up the rake
    # and blanks the thin line that would otherwise see the exterior.
    s=k.stand
    k.box('Knee fascia',(-.054,-.147,.089),(.229,.034,.151),k.rail,s,bevel=.005)
    k.box('Trim',(.058,-.107,.066),(.023,.086,.111),k.rail,s,bevel=.004)
    k.box('Inner cheek',(.055,-.091,.067),(.021,.114,.116),k.coat,s,bevel=.0031)
    k.box('Board support',(.109,-.067,.148),(.036,.077,.064),k.rail,s,bevel=.004)
    k.box('Leather seal',(-.057,-.129,.086),(.205,.004,.124),k.shadow,s,bevel=.00185)
    p=k.empty('Access',(-.057,-.124,.086),(-pi/2,0,0),s)
    access(k,p)
    # Rolled seam beside the control. Stop the edges just shy of the two
    # stepped panels. The face behind the fingers stays quiet.
    k.box('Jamb',(.046,-.111,.072),(.005,.017,.117),k.rail,s,bevel=.0012)
    k.box('Jamb return',(.0435,-.115,.071),(.002,.015,.114),k.steel,s,bevel=.00078)
    for z in (.046,.102):
        stud(k,s,(.044,-.088,z),FACING_LEFT,r=.0028)
    k.box('Raceway seal',(-.065,-.118,.025),(.204,.012,.013),k.rail,s,bevel=.003)
    k.box('Knee rib',(-.022,-.002,-.061),(.174,.139,.055),k.coat,s,bevel=.005)
    k.box('Shroud',(.081,-.009,.061),(.047,.041,.125),k.rail,s,bevel=.004)
    # Opaque riser immediately below the panel. It also beds the clipboard
    # hinge, keeping the bright blankets outside the set.
    k.box('Rear riser',(.134,-.059,.183),(.043,.137,.122),k.rail,s,bevel=.005)


def _cap_data(k):
    """Two milled half-rounds leave the screwdriver slot open to a darker floor."""
    key='slotted cap'
    if key not in k.cache:
        vv=[]; ff=[]
        count=16
        for side in (1,-1):
            start=len(vv)
            outline=((.96,.11,.12),(1,.12,.23),(.99,.12,.31),(.93,.15,.397),(.82,.19,.435))
            for r,g,z in outline:
                a=math.asin(g/r)
                for j in range(count+1):
                    t=a+j*(pi-2*a)/count
                    vv.append((side*r*cos(t),side*r*sin(t),z))
            for i in range(len(outline)-1):
                p=start+i*(count+1)
                for j in range(count):
                    a=p+j
                    ff.append((a,a+1,a+count+2,a+count+1))
                ff.append((p+count,p,p+count+1,p+2*count+1))
            ff.append(tuple(range(len(vv)-count-1,len(vv))))
        data=k._geo('Slotted screw',vv,ff,k.dural,False)
        data.materials.append(k.gun)
        for p in data.polygons:
            if len(p.vertices)==4:
                if p.index%69%17==16:p.material_index=1
                else:p.use_smooth=True
        k.cache[key]=data
    return k.cache[key]


def stud(k,par,xyz,axis=ZERO,r=.0034,scar=False,chip=False):
    socket=k.empty('Socket',xyz,axis,par)
    h=k._obj('Screw',_cap_data(k),ZERO,(0,0,k.rng.uniform(0,pi)),socket)
    h.scale=(r,)*3
    k.cyl('Slot well',(0,0,r*.072),r*.98,r*.148,k.shadow,socket,n=30)
    rim=turned(k,'Countersink',socket,k.steel,
           [(1.18,-.24),(1.29,.01),(1.235,.135),(1.07,.145),(1,.055)],
           44 if scar else 24,closed=True)
    rim.scale=(r*1000,)*3
    if scar:
        # The three driver-marked heads are in focus. Retain the scale of
        # the grind on the metal and the darker working faces in the slot.
        if not hasattr(k,'driver'):
            k.driver=k.mat('Driver marks','A4ABAA',.89,.381,noise=2.5,bump=.000063)
            _paint(k.driver,.4,4.7,.000096)
            k.tool=k.mat('Slot','4F5352',.72,.48,noise=3.3,bump=.000037)
        for idx,mat in enumerate((k.driver,k.tool)):
            h.material_slots[idx].link='OBJECT'
            h.material_slots[idx].material=mat
        rim.material_slots[0].link='OBJECT'
        rim.material_slots[0].material=k.driver
        # A tool once rode up from the screw slot. Preserve the dull torn edge
        # and a thin raised lip under the task lamp.
        k.mesh('Slip',[(.05,.18,.43),(.19,.58,.445),(.45,.68,.44),(.19,.2,.443)],
               [(0,3,2,1)],k.steel,h)
        k.tube('Burr',[(.37,-.181,.42),(.5,-.226,.451),(.61,-.29,.435),(.64,-.4,.432)],
               .026,k.dural,h,res=0)
    if chip:
        vv=[]
        for i in range(21):
            a=1.7+i*.061
            R=r*(1.19+.46*sin(i*pi/20)+.052*cos(i*1.4)+k.rng.uniform(-.061,.07))
            vv.extend(((r*1.14*cos(a),r*1.14*sin(a),.000022),(R*cos(a),R*sin(a),.000033)))
        k.mesh('Broken enamel',vv,[(i,i+1,i+3,i+2) for i in range(0,40,2)],k.steel,socket)
    return socket


def lock_mark(k,stud):
    """A dab of locking lacquer across the washer. A fine crack parts
    the head from the plate. Section follows the lip of the countersink."""
    dims=[(2.04,1.61,.127),(2.39,1.63,.455),(2.88,1.63,.447),
          (3.03,1.601,.49),(3.36,1.464,.4),(3.62,1.117,.44),
          (3.67,.66,.49),(3.75,.41,.46),(3.91,.544,.51),
          (4.39,.554,.49),(4.68,.118,.45),(4.88,.093,.51),
          (5.17,.085,.475),(5.65,.082,.44),(6.14,.07,.316),
          (6.28,.062,.20),(6.4,.053,.04)]
    vv=[]; ff=[]
    for i,(r,z,w) in enumerate(dims):
        for side in (-1,0,1):
            v=(side*w+.097*sin(.58*i)+.048*sin(i*1.73+side))
            vv.append((r*.001,v*.001,(z+.082*(1-side*side))*.001))
        if i and i!=7:
            j=len(vv)-6
            ff.extend([(t,t+3,t+4,t+1) for t in (j,j+1)])
    o=k.mesh('Torque witness',vv,ff,k.baked,stud,True)
    o.rotation_euler.z=2.07


def witness(k,par,center,heading,length,mat):
    """Fine witness arcs in paint adjacent to points of disassembly."""
    a,b,c=center
    vv=[]
    for j in range(14):
        t=j/13
        u=length*t
        for s in (-1,1):
            v=s*.000094*sin(t*pi)**.55+.00041*sin(t*3.8)+k.rng.uniform(-.000044,.000044)
            vv.append((a+u*cos(heading)-v*sin(heading),b+u*sin(heading)+v*cos(heading),c+.000033))
    k.mesh('Witness',vv,[(i,i+2,i+3,i+1) for i in range(0,26,2)],mat,par)


def pedestal(k):
    # The pressure skin below the socket falls 120 mm over 420. Carry
    # the enclosure on this rake, leaving the gimbal pivot untouched.
    k.deck=k.empty('Pedestal',(0,0,DECK_HEIGHT),(-RAKE,0,0),k.stand)
    p=k.deck
    k.box('Support shoulder',(0,0,-.022),(.148,.154,.032),k.rail,p,bevel=.004)
    k.box('Isolating gasket',(0,0,-.006),(.147,.152,.0032),k.shadow,p,bevel=.0011)
    paint=k.mat('Pedestal paint','718184',.195,.49,noise=421,bump=.000198)
    _paint(paint,.264,99,.000319)
    k.box('Milled flange',(0,0,-.00243),(.149,.154,.00486),paint,p,bevel=.0013)
    k.box('Recess',(-.032,-.039,-.018),(.238,.207,.020),k.rail,p,bevel=.003)
    k.box('Apron',(-.032,-.074,-.0085),(.238,.141,.007),k.rail,p,bevel=.002)
    k.box('Rear stiffener',(-.032,-.133,-.0027),(.232,.014,.008),k.steel,p,bevel=.002)
    k.box('Felt packing',(-.104,-.038,-.0057),(.058,.170,.003),k.shadow,p,bevel=.001)
    k.box('Inboard lap',(-.106,-.038,-.0038),(.056,.168,.003),k.coat,p,bevel=.0012)
    for i in range(2):
        stud(k,p,(-.088,-.104+.127*i,-.0023),r=.0027)
    for a,b in ((1,1),(-1,1),(1,-1),(-1,-1)):
        bolt=stud(k,p,(a*.064,b*.065,0),r=.00365,scar=(b==-1),chip=(a==b==-1))
        if a==b==-1:lock_mark(k,bolt)
    # Clamped lower bead, dark seal and the satin ring retaining it.
    turned(k,'Gland seat',p,k.shadow,
            [(55.4,-1),(60.75,-1),(60.75,.46),(60.35,.86),(55,.86)],96,closed=True)
    turned(k,'Retainer',p,k.steel,[(53.3,.1),(59.86,.1),(60,.32),(60,.96),(59.6,1.42),
        (59.2,1.53),(54.2,1.53),(53.6,1.36),(53.3,1.)],96,closed=True)
    turned(k,'Rolled seal',p,k.boot,[(51.05,.24),(53.23,.29),(53.67,.82),(53.63,1.43),
        (53.31,1.91),(52.9,2.1),(51.31,2.27),(50.81,1.85)],96,closed=True)
    for j in range(RETAINERS):
        a=(j+.085)*tau/RETAINERS
        stud(k,p,(.05683*cos(a),.05683*sin(a),.00153),r=.00187,scar=(j==4))
    # Tiny service wear follows the swept motion of the driver.
    witness(k,p,(-.0587,-.063,0),.45,.0101,k.grey)
    witness(k,p,(-.0582,-.063,0),.54,.0071,k.scuff)
    witness(k,p,(.023,-.057,0),-.54,.0093,k.dural)
    # Moving interface between resin and boot. The short socket at the heel
    # faces the technician, as on the photographed control.
    satin=k.mat('Pivot collar','C4C5BE',.65,.335,noise=350,bump=.000068)
    _paint(satin,.19,85,.000065)
    turned(k,'Ferrule',k.aca,satin,[(21,22),(23.08,22.4),(24.15,23.1),(24.39,23.51),
        (24.36,24.03),(24.13,24.29),(24.31,24.53),(24.41,25.28),
        (24,26.22),(21,26.22)],80,closed=True)
    # The heel pin lies partway around the near cheek in LOOK 28.
    # Bed its seat into the taper so it never crosses the moving silhouette.
    az=-1.295
    socket=k.empty('Heel pin',(.02125*sin(az),-.02125*cos(az),.0345),
                   (pi/2-.128,0,az),k.aca)
    turned(k,'Pin seat',socket,k.gun,[(1.61,-.76),(2.36,-.73),
           (2.36,-.04),(2.21,.132),(2.02,.23),(1.89,.225),(1.73,.08)],
           n=24,closed=True)
    head=turned(k,'Pin',socket,satin,[(1.73,-.34),(1.77,.072),
           (1.62,.198),(1.32,.299),(.87,.34),(.39,.353)],n=24)
    k.box('Drive',(0,0,.000322),(.00289,.000413,.000079),k.shadow,head,
          (0,0,1.21),.000029)


# Over one convolution, axial fraction, change of radius (mm),
# and degree of polish at the rounded outer return. Sample the rolled
# edge more densely than the flat web between it and the next root.
FOLD_SECTION=(
    (0,0,0),(.048,.116,0),(.092,.42,0),(.145,1.57,.08),
    (.192,2.31,.29),(.238,2.69,.54),(.288,2.94,.78),
    (.351,3.11,.92),(.415,3.18,1),(.488,3.12,.96),
    (.554,2.97,.86),(.61,2.7,.68),(.656,2.29,.48),
    (.716,1.49,.32),(.796,-.26,.15),(.839,-2.49,.07),
    (.861,-4.43,.025),(.886,-5.38,0),(.921,-5.67,0),(.965,-5.8,0))


def rubber(k):
    """The flanks of the bellows touch one another. Only their rolled
    edges catch glove polish. Keep the original tooth in the valleys."""
    tree=k.boot.node_tree
    p=tree.nodes['Principled BSDF']
    def make(kind,x,y):
        o=tree.nodes.new('ShaderNode'+kind)
        o.location=x,y
        return o
    att=make('Attribute',-1000,1120)
    att.attribute_name='CHECK_Return'
    mix=make('MixRGB',-388,1010)
    mix.blend_type='MULTIPLY'
    mix.inputs[2].default_value=(.73,.76,.79,1)
    link=tree.links.new
    link(att.outputs['Fac'],mix.inputs[0])
    link(p.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    link(mix.outputs[0],p.inputs['Base Color'])
    lower=make('Math',-415,793)
    lower.operation='MULTIPLY'
    lower.inputs[1].default_value=.176
    link(att.outputs['Fac'],lower.inputs[0])
    finish=make('Math',-172,581)
    finish.operation='SUBTRACT'
    link(p.inputs['Roughness'].links[0].from_socket,finish.inputs[0])
    link(lower.outputs[0],finish.inputs[1])
    link(finish.outputs[0],p.inputs['Roughness'])


def gaiter(k):
    """Moulded rubber on an inclined seal. Interpolate between its
    fixed lower bead and the moving ferrule in the ACA socket."""
    for o in _part(k.stand,'Pleat'):
        o.hide_render=True
    n=BOOT_SIDES
    vv=[]; weights=[]; shine=[]
    rubber(k)
    for j in range(PLEATS):
        for axial,d,polish in FOLD_SECTION:
            f=(j+axial)/PLEATS
            w=sin(pi*f)
            for i in range(n):
                a=tau*i/n
                # Radial distortion from clamping and the bias of the neck.
                # On the side nearest the lever, two pressed flanks flatten
                # together just shy of the outer bend.
                shy=math.exp(-((a-3.54-.33*f)/.27)**2-((f-.59)/.29)**2)
                rib=sin(3*a+.76+3.3*f)+.4*sin(8*a+f*1.8)
                bend=(.00038*rib+.000215*sin(5*a-1.7*f)+
                      .00017*cos(11*a+3.4*f))*w
                nudge=w*(.00022*cos(2*a-4.1*f)-.00012*sin(4*a+9*f))
                offset=d+(5.82+FOLD_RADII[j+1]-FOLD_RADII[j])*axial
                r=.001*(FOLD_RADII[j]+offset)+bend
                r+=polish*(nudge-.00053*shy+.00024*w*cos(a-2.3*j))
                if j==0:
                    # This little flat at the foot is captured by the ring.
                    r+=.00218*max(0.,1-axial*5.2)**2
                t=f+.009*w*sin(3*a+1.6*f)+.006*w*sin(a-2.7*f)
                foot=DECK_HEIGHT+.00124-.05128*sin(RAKE)*sin(a)
                z=foot+(.02398-foot)*t
                z+=w*(.00031*cos(4*a+2.05*t)+.000105*sin(7*a+3.24*t))
                z+=polish*(.000125*w*cos(5*a+t*12)-.000308*shy)
                x=r*cos(a)
                y=r*sin(a)*cos((1-t)*RAKE)
                vv.append((x,y,z))
                weights.append((t,polish,w))
                shine.append(polish*(.81+.12*cos(3*a+6*t)+.065*sin(12*a-4*t)))
    for i in range(n):
        a=tau*i/n
        vv.append((.02222*cos(a),.02222*sin(a),.02398))
        weights.append((1.,0.,0.))
        shine.append(0.)
    boot=k.mesh('Boot',vv,bridge(n,len(vv)//n),k.boot,k.stand,True)
    attr=boot.data.attributes.new('CHECK_Return','FLOAT','POINT')
    attr.data.foreach_set('value',shine)
    boot.shape_key_add(name='Rest')
    for dim in (0,1):
        key=boot.shape_key_add(name=('Fore and aft','Athwart')[dim])
        a=[0.,0.,0.]
        a[dim]=rad(-4)
        rot=Euler(a).to_matrix()
        key.slider_min=-1
        for v,xyz,(t,lip,w) in zip(key.data,vv,weights):
            p=Vector(xyz)
            radial=Vector((p.x,p.y,0)).normalized()
            # Tipping the throat redistributes the surplus rubber into
            # the rounded crowns on the squeezed side of the controller.
            squeezed=radial.y if dim==0 else -radial.x
            v.co=p.lerp(rot@p,t**1.23)+radial*(squeezed*w*(.00026+.00035*lip))
        for j,p,q in B.NUDGE:
            key.value=(p,q)[dim]/-4
            key.keyframe_insert('value',frame=j)
    # Slow local recovery of the upper two folds after the wrist rolls
    # back. The moving ferrule and the fixed bead get no secondary offset.
    set_key=boot.shape_key_add(name='Compression set')
    set_key.slider_min=-1.
    for v,xyz,(t,lip,w) in zip(set_key.data,vv,weights):
        x,y,z=xyz
        along=math.atan2(y,x)
        bias=cos(along-2.93)
        strain=math.exp(-((t-.796)/.161)**2)*w*(.66+.34*cos(2.4*bias))
        outward=.00081*strain*(lip*.76+.29)*bias
        v.co=Vector((x+outward*cos(along),y+outward*sin(along),
                     z-.00059*strain*(lip+.21)*bias))
    for j,value in ((440,0.),(448,.76),(452,1.),(460,.11),(464,-.24),(469,0.)):
        set_key.value=value
        set_key.keyframe_insert('value',frame=j)
    keys=boot.data.shape_keys
    keys.name='CHECK_Boot'
    keys.animation_data.action.name='CHECK_Boot flex'
    B.on_J(keys)


# Monoline lettering for the small card. Coordinates run from lower left.
# Only the diegetic post-landing sequence in MEANING §7 appears on this prop.
TYPES = dict(
 A='002850 1444 0010 4050', B='0010184857554414 4453514000 0818', C='5748180701104051',
 D='00083857513000', E='565808005052 0444', F='580800 0444', G='57481807011040515434',
 H='0008 0454 5058', I='0858 2820 0050', L='0818105052 1828 0010', M='0008245850',
 N='00085058', O='011040515748180701', P='00084857554404',
 R='0010 10184857554414 2450 0818 4050', S='574818070514445351401001', T='06085856 2820 1040',
 U='080110405158', V='082058')
TYPES.update({'1':'072820 0040','2':'0618485755030050','3':'07184857554424 445351401001',
              '4':'4048 480252','5':'580805455451401001','6':'5748180701104051534404'})


def _impression(k):
    """Print on the UVs of the curved leaf, never a floating text plane.
    Generate a small 8-bit packed ink mask from drafted character strokes.
    """
    import numpy as np
    px=PRINT_DPM
    w=113*px
    h=126*px
    plate=np.zeros((h,w),dtype=np.float32)

    def rule(x,z,X,Z,width,density=.91):
        x=(x+56.5)*px
        z=(z+63)*px
        X=(X+56.5)*px
        Z=(Z+63)*px
        r=width*px*.5
        i=max(0,int(min(x,X)-r-2)); j=max(0,int(min(z,Z)-r-2))
        p=min(w,int(max(x,X)+r+2)); q=min(h,int(max(z,Z)+r+2))
        if i>=p or j>=q:return
        dv,du=np.ogrid[j:q,i:p]
        u=du-x; v=dv-z
        dx=X-x; dz=Z-z
        f=np.clip((u*dx+v*dz)/(dx*dx+dz*dz+1e-9),0,1)
        a=np.hypot(u-f*dx,v-f*dz)
        region=plate[j:q,i:p]
        np.maximum(region,density*np.clip(r+.58-a,0,1),out=region)

    def stamp(x,z,body,cap=2.46,step=2.35,width=.305):
        for j,c in enumerate(body):
            if c==' ':continue
            off=z+k.rng.uniform(-.097,.097)
            offset=x+step*j+k.rng.uniform(-.054,.054)
            dens=k.rng.uniform(.725,1.)
            for line in TYPES[c].split():
                pairs=[(offset+int(i)*cap*.128,off+int(a)*cap*.125)
                       for i,a in zip(line[::2],line[1::2])]
                for a,b in zip(pairs,pairs[1:]):
                    rule(*a,*b,width*(.67+.375*dens),dens)

    def surround(x,z,X,Z,d):
        for a,b in (((x,z),(X,z)),((X,z),(X,Z)),((X,Z),(x,Z)),((x,Z),(x,z))):
            rule(*a,*b,d)

    surround(-41,37,49,53,.41)
    stamp(-37,47,'LM',3.,3.25,.38)
    rule(-27,37,-27,53,.34)
    stamp(-20,47,'LANDING',3.46,3.55,.5)
    rule(21,37,21,53,.26,.84)
    rule(24.2,41.6,45.7,41.6,.18,.54)
    rule(-41,32,49,32,.42)
    rule(-41,30.9,49,30.9,.17)
    for i,(a,b) in enumerate((('ENGINE','STOP'),('ACA','OUT OF DETENT'),
                               ('MODE CONTROL','BOTH AUTO'),
                               ('DES ENG CMD OVRD','OFF'),('ENG ARM','OFF'),
                               ('AGS','413'))):
        z=(24.,16.,5.,-6.,-14.,-25.)[i]
        stamp(-38.6,z,str(i+1),2.24,2.5,.28)
        stamp(-31.4,z,a)
        stamp(47-len(b)*2.35,z,b)
        left=-31.4+len(a)*2.35+1.72
        right=47-len(b)*2.35-2.03
        count=round((right-left)/1.96)
        for n in range(count+1):
            j=left+(right-left)*n/count
            rise=.375+.051*sin(13.8*n-2.1*i)
            rule(j,z+rise,j+.177,z+rise,.32,.73+.106*sin(n*3.45+2.41*i))
    for z in (11,0,-19):
        rule(-41,z,49,z,.16,.69)
    rule(-35.5,31,-35.5,-29,.21,.75)
    rule(-41,-29,49,-29,.36)
    rule(-41,-30,49,-30,.16)
    # Six columns of ruled writing space, left blank for the crew.
    for z in (-39,-45,-51,-57):rule(-41,z,49,z,.18,.66)
    for x in (-41,-12,0,12,24,36,49):rule(x,-39,x,-57,.18,.66)
    # A graphite programme reference in the docket. Uneven heel pressure,
    # the softer return of the pencil at the end of the last six. The
    # single tick is on ENGINE STOP, which has already happened by S5.
    def pencil(line,gauge=.29,opacity=.58):
        path=list(soften(line,4))
        for i,(a,b) in enumerate(zip(path,path[1:])):
            t=i/(len(path)-1)
            w=gauge*(.39+.69*sin(pi*t)**.5+.11*sin(i*.77))
            d=opacity*(.84+.16*sin(i*1.65))
            rule(*a,*b,w,d)
    pencil([(28.2,46.9),(28.29,45.92),(27.64,42.51),(27.73,42.8)],.37)
    pencil([(27.71,46.12),(28.86,47.15),(30.77,47.6),(31.78,47.21),
            (31.19,45.71),(29.44,44.91),(28.69,44.99)],.32)
    for x,y,dx,dy in [(32.42,42.48,1.03,1.04),(36.89,42.15,1.22,1.16)]:
        pencil([(x+a*dx,y+b*dy) for a,b in ((3.53,4.91),(2.37,4.37),(.44,2.4),
                 (0,.85),(.57,.08),(1.81,.26),(2.85,1.34),(2.76,2.04),(1.41,2.13),
                 (.26,1.59))],.32,.63)
    pencil([(49.,24.32),(50.04,23.75),(50.7,22.5),(51.81,24.15),(54.66,27.09)],.42,.62)
    pencil([(16.2,14.19),(19.4,14.67),(33.,14.89),(45.35,14.45)],.23,.32)

    # The edge of each impression varies as the type hits the paper.
    generator=np.random.default_rng(SEED)
    fiber=generator.normal(.974,.158,(h,w)).astype(np.float32)
    # Carbon ribbon: patchy pressure and a little strike spread.
    pressure=generator.normal(.97,.097,((h+3)//4,(w+3)//4)).astype(np.float32)
    pressure=pressure.repeat(4,axis=0).repeat(4,axis=1)[:h,:w]
    shoulder=np.maximum(np.roll(plate,1,axis=0),np.roll(plate,-1,axis=1))
    np.clip((plate+.135*shoulder)*fiber*pressure,0,1,out=plate)
    # Loose fibres break up the edge of the ink, and leafing through the
    # book raises a slightly darker nap on the outer margin.
    D,C=np.ogrid[:h,:w]
    D=D.astype(np.float32)/px-63.
    C=C.astype(np.float32)/px-56.5
    rng=generator
    soil=np.zeros((h,w),np.float32)
    for x,z,dx,dz,tilt,value in ((51,-39,8,10,.49,.54),(44,-49,10,8,.68,.31),
        (52,-1,5.4,11,.13,.61),(47,21,6.9,13,-.21,.26),(-37,48,11,6,.41,.17),
        (23,47,18.,8.,-.21,.087),(34,45,15.,5.,.11,.19),(45,58,13.,6.,.36,.48),
        (-34,5,9.,11.,-.32,.21),(54,36,4.,12.,.10,.34)):
        a=C-x+(D-z)*tilt
        b=D-z-(C-x)*tilt*.33
        t=np.exp(-(a/dx)**2-(b/dz)**2)
        soil+=value*t*(.91+.093*np.cos(a*.97+b*1.5)+.12*np.sin(b*2.54-a*.58))
    mottling=rng.normal(.89,.147,((h+6)//7,(w+6)//7)).astype(np.float32)
    mottling=mottling.repeat(7,axis=0).repeat(7,axis=1)[:h,:w]
    soil+=(.19+.14*np.sin(C*.46+D*.27))*np.clip(1-(63-np.abs(D))/4.,0.,1.)
    soil+=.35*np.clip(1-(56.5-np.abs(C))/3.14,0,1)
    soil=np.clip(.31*soil*mottling*fiber,0,.52)
    # Paper shows the faint impression of the next form in the stack.
    ghost=np.roll(plate,(-43,24),axis=(0,1))
    ghost=np.maximum(ghost,.63*np.roll(ghost,(1,2),axis=(0,1)))
    np.maximum(plate,.044*ghost,out=plate)
    image=bpy.data.images.new('CHECK_Carbon copy',w,h,alpha=False)
    image.colorspace_settings.name='Non-Color'
    values=np.repeat(plate.ravel(),4)
    values[1::4]=soil.ravel()
    values[3::4]=1.
    image.pixels.foreach_set(values)
    image.update()
    image.pack()
    m=k.face.copy(); m.name='CHECK_Checks'
    tree=m.node_tree
    tex=tree.nodes.new('ShaderNodeTexImage')
    tex.location=(-1170,480)
    tex.image=image
    mix=tree.nodes.new('ShaderNodeMixRGB')
    mix.location=(-435,473)
    mix.inputs[2].default_value=shared._rgba('30312E')
    link=tree.links.new
    def add(typ,x,y):
        node=tree.nodes.new('ShaderNode'+typ)
        node.location=x,y
        return node
    coord=next(n for n in tree.nodes if n.type=='TEX_COORD')
    coord.location=(-1850,-34)
    stock=add('TexNoise',-1620,192)
    link(coord.outputs['Object'],stock.inputs[0])
    stock.inputs['Scale'].default_value=219
    stock.inputs['Detail'].default_value=5.3
    stock.inputs['Roughness'].default_value=.674
    pulp=add('MixRGB',-1380,178)
    link(stock.outputs[0],pulp.inputs[0])
    pulp.inputs[1].default_value=shared._rgba('7E8075')
    pulp.inputs[2].default_value=shared._rgba('999680')
    margin=add('Attribute',-1430,-120)
    margin.attribute_name='CHECK_Handling'
    rub=add('MixRGB',-1130,117)
    link(margin.outputs['Fac'],rub.inputs[0])
    link(pulp.outputs[0],rub.inputs[1])
    rub.inputs[2].default_value=shared._rgba('605744')
    pigment=add('SeparateColor',-878,563)
    link(tex.outputs[0],pigment.inputs[0])
    link(pigment.outputs[0],mix.inputs[0])
    smudge=add('MixRGB',-635,148)
    link(pigment.outputs[1],smudge.inputs[0])
    link(rub.outputs[0],smudge.inputs[1])
    smudge.inputs[2].default_value=shared._rgba('5C5340')
    link(smudge.outputs[0],mix.inputs[1])
    tree.links.new(mix.outputs[0],tree.nodes['Principled BSDF'].inputs['Base Color'])
    return m


def page_spring(o,uvs):
    """Only the lip beyond the crease is free. The glove sweeps past it
    once, and the response decays before the checklist edit. The printed
    face and its edge thickness are on the same deforming mesh."""
    o.shape_key_add(name='Rest')
    bow=o.shape_key_add(name='Leaf return')
    bow.slider_min=-1
    for vert,(u,v) in zip(bow.data,uvs):
        t=max(0.,(u-v-.714)/.286)
        lift=t**1.82
        vert.co.y+=.00134*lift
        vert.co.x+=.00074*lift
        vert.co.z+=.00063*lift
    for j,w in ((441,0),(446,-.22),(453,.95),(460,-.52),(467,.27),
                (475,-.103),(482,.058),(490,0)):
        bow.value=w
        bow.keyframe_insert('value',frame=j)
    data=o.data.shape_keys
    data.name='CHECK_Free edge'
    data.animation_data.action.name='CHECK_Leaf return'
    B.on_J(data)


def _paper(k,mount,i,mat):
    # Page axes are screen right (-X) and up (Z). Capture the pressure line
    # at the side clip and the two slightly dog-eared free corners.
    top=i==LEAVES-1
    cols,rows=(85,86) if top else (18,19)
    vv=[]; ff=[]; tex=[]; handling=[]
    for j in range(rows+1):
        v=j/rows
        for a in range(cols+1):
            u=a/cols
            x=(u-.5)*113
            z=(v-.5)*126
            buckle=(.47*cos(1.4+x*.071+z*.037)+.32*sin(1.6+x*.026+z*.091))
            fold=max(0.,(u*.87-v-.604)*4.1)
            ear=max(0.,(.178-u-v)*5.1)
            lift=(buckle+.9)*u*(.18+.44*i)+.12*sin(.11*z+2.1)*u
            lift+=max(0.,.22-v)*3.3*(.5+i*.51)
            lift+=(.66+i*1.47)*fold**1.4+(.6+i*.55)*ear**1.1
            lift+=u**9*(.35+.94*i)*(.93+.39*cos(z*.107)+.154*sin(z*.248))
            lift+=max(0,1-v*17)**2*(.19+.31*i)*(.9+.67*sin(.237*x)+.17*cos(.583*x))
            x-=u**8*(.16*i+.124*sin(.145*z+i))
            # Paper spring at the free lower corner. The folded margin takes
            # an independent set on each of the three sheets.
            if top:
                # Dog-ear pressed back down against the upper index.
                # Allow the corner to shorten as the paper rolls over.
                diag_pos=x+z-103+.28*sin(.39*x)
                f=max(0.,diag_pos/16.5)
                diag=math.exp(-((diag_pos-1.83)/1.41)**2-((x-51.)/10.)**2)
                lift+=5.45*f**1.3+.64*diag
                lift+=.5*math.exp(-((x-29.)/23)**2-((z-49.+.24*x)/2.65)**2)
                lift+=.58*math.exp(-((x-45.)/12)**2-((z-41.-.58*(x-39.))/1.95)**2)
                lift+=.39*math.exp(-((x-19.)/21)**2-((z-60.7+.072*x)/2.32)**2)
                lift+=v**23*(.82+.43*sin(.21*x)+.154*cos(.47*x))
                lift+=.24*u**17*sin(.84*z+.6*cos(.53*x))
                x-=1.29*f**1.4+.57*max(0.,f-.84)*6
                z-=1.46*f**1.55+v**31*(.14+.12*sin(.47*x+.2*sin(2*x)))
                crease=max(0.,(u-v-.819)/.181)
                line=math.exp(-((u-v-.814+.003*sin(.7*x))/.013)**2)
                lift+=5.8*crease+.84*line
                x-=4.3*crease**1.4
                z+=3.48*crease**1.5
                # Short compression ridges where the jaws bear on the stock.
                # The clamped area stays flush. Curl the free side outward.
                dx=x+44.1
                pinch=math.exp(-((dx-3.9)/4.1)**2)
                above=math.exp(-((z-29-.22*dx)/5.2)**2)
                below=math.exp(-((z-2+.38*dx)/6.3)**2)
                lift+=pinch*(above*.86+below*1.03)*min(1.,max(0.,dx*.42))
                lift+=.56*math.exp(-((dx-9.8)/11.)**2-((z-9)/18.)**2)
                lift+=.33*math.exp(-((z+29.3+.29*x)/2.4)**2-((x-48.)/19.)**2)
                lift+=.21*math.exp(-((z+4.5+.08*x)/2.9)**2-((x-52.)/12.)**2)
                lift+=.165*math.exp(-((x-45.8+sin(z*.08))/1.6)**2)
                wave=z-.10*x+.42*sin(.16*x)+14.
                lift+=.60*math.exp(-((x-31)/29)**2-(wave/3.55)**2)
                lift+=.33*math.exp(-((x-29)/11)**2-(wave/1.43)**2)
                pressed=math.exp(-((dx+.1)/1.94)**4-((z-16)/17.7)**12)
                lift+=pressed*(.023-lift)
                wear=.26*pinch*(above+below)+.24*line+.17*diag
                wear+=.17*f+.22*v**27*(1+.65*sin(.36*x))
                wear+=.15*math.exp(-((x-49)/10.)**2-((z+24)/13.)**2)
                wear+=u**38*(.36+.187*cos(.31*z)+.13*sin(.71*z))
                wear+=(1-v)**32*(.28+.19*sin(.34*x+1.))
                handling.append(min(.52,.68*wear))
            y=(-.465+.41*i)+lift
            x-=.62*fold**2
            z+=.37*fold**1.5
            vv.append((-.001*x,.001*y,.001*z))
            tex.append((u,v))
            if a and j:
                n=j*(cols+1)+a
                ff.append((n-cols-2,n-cols-1,n,n-1))
    o=k.mesh('Leaf',vv,ff,mat,mount,True)
    if top:
        uv=o.data.uv_layers.new(name='CHECK_Press')
        uv.data.foreach_set('uv',[v for loop in o.data.loops for v in tex[loop.vertex_index]])
        stain=o.data.attributes.new('CHECK_Handling','FLOAT','POINT')
        stain.data.foreach_set('value',handling)
        page_spring(o,tex)
    o.location.x=(.00154,-.00172,.00057)[i]
    o.location.z=(-.00218,-.00112,.00033)[i]
    o.rotation_euler.y=rad((1.45,-1.14,.52)[i])
    s=o.modifiers.new('Paper thickness','SOLIDIFY')
    s.thickness=.000225
    s.offset=-1
    return o


def spring(k,mount):
    clip=k.empty('Clip',(.0565,.000665,.017),(0,.065,0),mount)
    # Spring steel, folded around the ply. A tiny rolled hem bears on paper.
    profile=[(-10,-7.45),(-3,-7.4),(3,-7.15),(6,-6.86),(7.5,-6.05),
        (8.12,-4.8),(8.16,-3.5),(7.52,-1.7),(5.83,.34),(3.66,1.87),
        (1,2.9),(-2,3.1),(-5,2.73),(-8.45,1.54),(-10.5,.58),
        (-11.32,.29),(-12.45,.34),(-13,.81),(-13.4,1.7)]
    vv=[(x*.001,y*.001,z) for x,y in profile for z in (-.016,.016)]
    ff=[(i,i+1,i+3,i+2) for i in range(0,len(vv)-2,2)]
    steel=k.mat('Blued spring','636F79',.87,.37,noise=277,bump=.000061)
    _paint(steel,.31,97,.000046)
    o=k.mesh('Spring',vv,ff,steel,clip,True)
    sol=o.modifiers.new('Rolled gauge','SOLIDIFY')
    sol.thickness=.00061
    sol.offset=0
    k._bevel(o,.00022)
    k.cyl('Clip bearing',(-.0116,.00035,0),.00064,.0316,k.shadow,clip,n=16)
    for z in (-.0103,.0103):
        turned(k,'Hinge curl',clip,steel,[(1.36,-4.05),(1.52,-4.01),
              (1.62,-3.84),(1.62,3.87),(1.52,4),(1.39,4.05),
              (1.02,4.05),(.87,3.95),(.87,-3.95),(1.02,-4.05)],
              n=24,center=(-.003,.0041,z),closed=True)
    wire=[(-.003,.0041,-.0139),(-.003,.0041,-.0062),(-.0033,.0043,-.0044),
          (-.0042,.0048,-.0039),(-.006,.005,-.004),
          (-.014,.0047,-.008),(-.015,.0036,-.0085),(-.016,.0036,-.007),
          (-.0164,.0036,0),(-.016,.0036,.007),(-.015,.0036,.0085),
          (-.014,.0047,.008),(-.006,.005,.004),(-.0042,.0048,.0039),
          (-.0033,.0043,.0044),(-.003,.0041,.0062),(-.003,.0041,.0139)]
    k.tube('Bail',list(soften(wire,3)),.00065,k.dural,clip,res=2)


def tab_stock(k,parent,name,stock,x0,x1,depth,width,height,cut):
    """Clipped corners on the exposed edge of the buff thumb index."""
    h=height*.5
    outline=[(x0,-h+cut),(x0,h-cut*.7),(x0+cut*.77,h),(x1,h),
             (x1,-h),(x0+cut,-h)]
    vv=[(x,depth+y,z) for y in (-width*.5,width*.5) for x,z in outline]
    ff=[tuple(reversed(range(6))),tuple(range(6,12))]
    ff.extend(bridge(6,2))
    k.mesh(name,vv,ff,stock,parent,False,bevel=width*.23)


def tabs(k,mount):
    for i in range(TABS):
        tab=k.empty('Index',(-.0558-.002*i,-.00051+i*.000255,.025-.0495*i),
                    (rad(i*1.2),rad(1.3-i*3.6),rad(-1.-2.4*i)),mount)
        paper=k.binding if i else k.mat('Manila','7E8463',0,.6,noise=516,bump=.000042)
        label=k.mat('Tab fibre '+str(i),('7A9270','B48D78')[i],0,.68,noise=652,bump=.000079)
        _paint(label,.33,188,.000077)
        tab_stock(k,tab,'Tab',paper,-.0095+.001*i,.0065,0,.00036,.031-i*.006,.00148+.00032*i)
        tab_stock(k,tab,'Fold',label,-.0094+.001*i,-.0033,.00019,.00016,.030-i*.006,.00118+.00033*i)
        k.text('Index mark',('P66','LM')[i],(-.0064,.00031,-i*.00465+.001),.00245,k.ink,tab,
               (pi/2,pi/2,pi)).data.resolution_u=2
        if i==1:tape(k,tab)


def tape(k,tab):
    """Creased tape around the tab's projecting edge. Its side is torn with
    a cut end over the joint. Real folds retain the broken line of light."""
    mm=.001
    verts=[]; faces=[]
    profile=[(-5.1,.285),(-5.75,.37),(-6.26,.36),(-6.87,.39),(-7.23,.37),
             (-8.1,.34),(-8.38,.31),(-8.58,.17),(-8.59,-.1),(-8.47,-.24),
             (-8.3,-.25),(-7.38,-.26),(-5.3,-.31),(-3.6,-.31)]
    for i in range(29):
        z=1.86+i*.331
        for j,(x,y) in enumerate(profile):
            g=sin(2.8*z+.59*x+sin(x+1.28*z))
            l=math.exp(-((z-3.7-.33*(x+6.2))/1.99)**2)
            a=x+.054*sin(z*.7)
            h=y+l*(.1+.145*g)+.035*cos(z+.81*x)
            if j in (0,len(profile)-1):a+=k.rng.uniform(-.14,.14)
            if j<=4:h+=.082
            b=z+(.117*k.rng.random() if i in (0,28) else 0)+a*.153
            verts.append((mm*a,mm*h,mm*b))
            if i>0 and j>0:
                m=len(verts)-1
                n=len(profile)
                faces.append((m-n-1,m-n,m,m-1))
    cloth=k.mat('Tape','B1A886',.06,.48,noise=890,bump=.000113)
    o=k.mesh('Tape return',verts,faces,cloth,tab,True)
    s=o.modifiers.new('Cotton tape','SOLIDIFY')
    s.thickness=.000075


def checklist(k):
    mount=k.empty('Checklist',B.CHECK_CARD,B.CHECK_ROT,k.cabin)
    liner=k.mat('Waist liner','666F70',.21,.57,noise=290,bump=.000119)
    _paint(liner,.21,61,.000137)
    k.box('Backing return',(.001,-.016,.066),(.136,.006,.071),liner,mount,bevel=.0021)
    k.box('Backing turn',(-.066,-.019,.066),(.004,.012,.071),k.rail,mount,bevel=.00137)
    k.box('Backing lap',(.001,-.012,.063),(.135,.0035,.008),k.rail,mount,bevel=.00152)
    k.box('Rear plate',(.007,-.010,-.005),(.133,.0072,.138),k.rail,mount,bevel=.0026)
    k.box('Board',(0,-.004,0),(.121,.006,.136),k.rail,mount,bevel=.0015)
    k.box('Board welt',(.062,-.006,-.025),(.005,.006,.072),k.shadow,mount,bevel=.0017)
    k.box('Pivot block',(0,-.017,-.018),(.038,.022,.067),k.rail,mount,bevel=.003)
    k.box('Booklet',(0,-.000943,-.0003),(.115,.00033,.128),k.binding,mount,bevel=.00019)
    for i,mat in enumerate((k.face,k.mat('Interleaf','A89D79',.01,.77),_impression(k))):
        _paper(k,mount,i,mat)
    tabs(k,mount)
    spring(k,mount)


def build():
    k=Workshop()
    finishes(k)
    task_light(k)
    grip(k)
    controls(k)
    fascia(k)
    pedestal(k)
    gaiter(k)
    checklist(k)
    control_trim(k)
