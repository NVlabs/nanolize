"""Rain stopped at the corner • utility poles, laundry, bougainvillea.
All meshes measured in metres. Fixed systems are batched by purpose.
Each shoot variant shares a mesh and flex animation across its instances.

For the second pass
    services() builds the pole assemblies, notices and overhead circuits.
    washing() uses WASH below. The last two items are behind the main line.
    vine() grows from the measured bend. LEADERS sets its training points.
    gust() drives all wind. Check the extreme poses around 36 and 98.
    For extra face budget, reduce N_TWIGS or the five-segment hemp fibres.
    Batch.finish() links static parts. Use local points for moving pivots.
    Only the generated image buffers and native animation go to the farm.
"""
import bpy, base, craft
import numpy as np
import random
from math import sin, cos, pi, exp, sqrt, tau
from mathutils import Vector as V, Quaternion, Euler

SEED_POLES, SEED_COTTON, SEED_VINE = 1936, 8675, 4182
SEED_NEST, N_TWIGS = 1935, 109
TRUNK_SEED, SEED_VEINS = 9034, 789
BILL_SEED, BILL_NOISE, FUSE_SEED = 167, 1945, 1939
N_CUTOFFS, N_REMNANTS, N_CLEATS = 5, 51, 27
N_SPANS, N_POLE_BILLS, N_BOXES, N_LOOPS = 15, 8, 7, 2  # latter 3 per pole
# Each regular arm carries five porcelain posts. There is an extra
# two-position distribution arm below the main set on the right.
INSULATOR_COUNT=(5,5,5,2)
GLASS_REPLACEMENTS=(2,6,11,14,19,25,28,30)
CHIPPED_SKIRTS=(0,8,10,13,14,16,26,27,29,31)
SPARE_PINS=((.132,0),(.34,1),(.712,0),(.866,1),(.904,1),(.95,1))
# Six permanent leaders by five canes by five sprays.
BRANCHES_PER_LEADER, SPRAYS_PER_BRANCH, N_VARIANTS, N_LEAVES = 5,5,24,22
FLOWERS_PER_VARIANT=(0,0,1,1,2,2,3,3,4,5,6,7)
TRAILING_FLOWERS, TRAILING_LEAVES = 13,17
SHORT_SHOOTS=(19,24,125,149) # control the old crown's full wind envelope
# Intervals along the taut projection of the washing line, height, cloth, cut
WASH = [
    (.034,.100,.44,'apricot','rag'),(.118,.291,.70,'rice','shirt'),
    (.309,.344,.225,'midnight','sock'),(.350,.379,.26,'midnight','sock'),
    (.402,.698,1.03,'chintz','sheet'),(.735,.778,.39,'tobacco','rag'),
    (.799,.946,.59,'indigo','shirt'),
    (.157,.254,.42,'tobacco','rag'),(.690,.736,.33,'rice','rag')]
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
O=V((0,0,0))
PREFIX='WIRE_'
M={}
def obj(label,data=None,location=O,parent=None):
    o=bpy.data.objects.new(PREFIX+label,data)
    coll.objects.link(o)
    o.parent=parent
    o.location=location
    return o

def mat(k,col,rough=.55,metal=0,thin=0,size=10,bump=0):
    m=M[k]=bpy.data.materials.new(PREFIX+k)
    sh=craft.principled(m)
    sh.inputs['Base Color'].default_value=(*col,1)
    sh.inputs['Roughness'].default_value=rough
    sh.inputs['Metallic'].default_value=metal
    craft.vary(m,hue=.016,value=.32,rough=.19,scale=size,seed=len(M))
    nt=m.node_tree
    if bump:
        b=nt.nodes.new('ShaderNodeBump')
        b.inputs['Distance'].default_value=bump
        b.inputs['Strength'].default_value=.55
        nt.links.new(craft._noise(nt,95,3).outputs[0],b.inputs['Height'])
        nt.links.new(b.outputs[0],sh.inputs['Normal'])
    if thin:
        tr=nt.nodes.new('ShaderNodeBsdfTranslucent')
        nt.links.new(sh.inputs['Base Color'].links[0].from_socket,tr.inputs[0])
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=thin
        nt.links.new(sh.outputs[0],mix.inputs[1])
        nt.links.new(tr.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    return m

def palette():
    for name,c,r,m in [
        ('zinc',(.29,.284,.245),.43,.72),('iron',(.08,.071,.06),.47,.73),
        ('rust',(.232,.069,.027),.68,.25),('oxide',(.074,.152,.132),.35,.48),
        ('cable',(.024,.021,.019),.45,.18),('tar',(.047,.039,.03),.33,0),
        ('teal',(.024,.09,.077),.28,.15),('glass',(.092,.312,.194),.15,.12),
        ('china',(.68,.63,.46),.21,.03),('brown',(.107,.046,.022),.23,0),
        ('milk',(.58,.565,.47),.36,.13),('red',(.45,.037,.012),.44,0),
        ('pitch',(.025,.03,.026),.78,0),('Ochre',(.65,.361,.063),.5,0)]:
        mat(name,c,r,m)
    glass=craft.principled(M['glass'])
    glass.inputs['Transmission Weight'].default_value=.235
    glass.inputs['IOR'].default_value=1.51
    for k,col in [('wood',(.195,.097,.044)),('concrete',(.34,.304,.26)),('bark',(.17,.084,.045)),('hazel',(.286,.141,.061)),('split',(.056,.032,.021)),('reed',(.51,.277,.098))]:
        craft.grime(mat(k,col,.62,size=22,bump=.003),amount=.82,height=1.15)
    for k,col in [('apricot',(.78,.326,.139)),('indigo',(.082,.165,.268)),('rice',(.765,.717,.554)),('tobacco',(.445,.097,.053)),('midnight',(.066,.047,.046)),('chintz',(.667,.60,.364)),('paper',(.633,.552,.42)),('bill',(.526,.168,.127))]:
        mat(k,col,.8,thin=.19,size=30,bump=.00065)
    for k,col in [('leaf',(.092,.228,.044)),('sap',(.198,.35,.057)),('olive',(.164,.206,.049)),('ivy',(.034,.112,.024)),('laurel',(.036,.172,.065)),('yellow',(.525,.332,.046)),('stem',(.197,.181,.035))]:
        mat(k,col,.34,thin=.29,size=47,bump=.00028)
    for k,col in [('rose',(.984,.042,.285)),('carmine',(.535,.009,.097)),('blush',(.99,.146,.514)),('spent',(.451,.204,.093)),('pollen',(.935,.804,.40))]:
        mat(k,col,.46,thin=.38,size=95,bump=.00032)

class Batch:
    def __init__(self):
        self.v=[]; self.f=[]; self.ids=[]; self.mats={}; self.s=[]; self.uv=[]
    def add(self,p,uv=(0,0)):
        self.v.append(tuple(p))
        self.uv.append(uv)
        return len(self.v)-1
    def face(self,idx,k,smooth=False):
        self.f.append(tuple(idx)); self.ids.append(self.mats.setdefault(k,len(self.mats)))
        self.s.append(smooth)
    def link(self,a,b,k,s=True,loop=True):
        for i in range(0 if loop else 1,len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]),k,s)
    def tube(self,path,r,k,n=7,caps=True,smooth=True):
        pts=list(map(V,path))
        prev=None
        for j,p in enumerate(pts):
            d=(pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
            a=d.orthogonal().normalized() if not j else (a-d*a.dot(d)).normalized()
            b=d.cross(a)
            w=r[j] if isinstance(r,(list,tuple)) else r
            ring=[self.add(p+w*(cos(i*tau/n)*a+sin(i*tau/n)*b)) for i in range(n)]
            if j:self.link(prev,ring,k,smooth)
            elif caps:self.face(reversed(ring),k)
            prev=ring
        if caps:self.face(ring,k)
    def turn(self,p,profile,k,n=16,axis=Z,caps=True):
        self.tube([p+axis*h for h,r in profile],[r for h,r in profile],k,n,caps)
    def box(self,p,d,k,q=None,edge=0):
        x,y,z=V(d)*.5
        e=min(edge,.7*min(x,y,z))
        def at(u,v,w):
            dv=V((u,v,w))
            return self.add(p+(q@dv if q else dv))
        for j,(w,t) in enumerate([(-z,e*.65),(-z+e,0),(z-e,0),(z,e*.65)] if e else [(-z,0),(z,0)]):
            ring=[]
            for i,(a,b) in enumerate([(-1,-1),(1,-1),(1,1),(-1,1)]):
                if e:
                    r=[at(a*(x-t),b*(y-e),w),at(a*(x-e),b*(y-t),w)]
                    ring+=r if i%2==0 else r[::-1]
                else:ring.append(at(x*a,y*b,w))
            if j:self.link(last,ring,k,False)
            else:self.face(reversed(ring),k)
            last=ring
        self.face(last,k)
    def mesh(self,label,uv=False):
        me=bpy.data.meshes.new(PREFIX+label)
        me.from_pydata(self.v,[],self.f)
        for k in self.mats:me.materials.append(M[k])
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.s)
        if uv:
            layer=me.uv_layers.new(name=PREFIX+'Print')
            layer.data.foreach_set('uv',[t for f in self.f for i in f for t in self.uv[i]])
        me.update()
        return me
    def finish(self,label,location=O,parent=None,uv=False):
        return obj(label,self.mesh(label,uv),location,parent)

def gust(f):
    return exp(-((f-33)/10)**2)+.9*exp(-((f-94)/12)**2)-.25*exp(-((f-49)/8)**2)

def swing(o,axis,amp,phase,rate=.18,delay=0):
    for f in range(-3,127,4):
        a=amp*(gust(f-delay)+.28*sin(rate*f+phase)+.12*sin(.39*f-phase))
        o.rotation_euler=Quaternion(axis.normalized(),a).to_euler()
        o.keyframe_insert(data_path='rotation_euler',frame=f)

def slack(a,b,t,sag):
    return a.lerp(b,t)-Z*(4*sag*t*(1-t))

# ------ Light and telephone company ------
def pole_radius(h,z):
    if z<.21:return .13+.002*(.21-z)/(.21-base.WALK_Z)
    if z<.34:return .129+.001*(.34-z)/.13
    return .129-(max(.34,z)-.34)*.041/(h-.364)

def polar(a):
    return X*sin(a)-Y*cos(a)

def footing(b,p,h,side):
    """Patched setting mortar in the pole socket. Keep all the chipped
    corners, broken out bedding and weeds within POLE_CLEAR."""
    rng=random.Random(SEED_POLES+383+side)
    ground=p+Z*base.WALK_Z
    r0=.205 if side else .184
    high=.052 if side else .036
    n=47
    # trowelled outer lip with a few broken sections
    offsets=[rng.uniform(-.015,.014)+.013*cos(i*.7+1.8*side) for i in range(n)]
    for j,(radius,height) in enumerate([(r0+.009,0),(r0,.010),(r0-.015,high-.014),(.149,high),(.135,high+.006),(.127,high+.011)]):
        ring=[]
        for i in range(n):
            t=tau*i/n
            broken=(.39 if i in [0,1,9,11,34,35,36,37] else 1)
            r=radius+(offsets[i]*(1-j/5))*.82
            z=max(0,height*broken+rng.uniform(-.004,.004)) if j else 0
            ring.append(b.add(ground+polar(t)*r+Z*z))
        if j:
            for i in range(n):
                k=('concrete','concrete','concrete','split','tar')[j-1]
                if i in (6,19,42,43):k='wood' if side else 'split'
                b.face((prev[i-1],prev[i],ring[i],ring[i-1]),k,j==5)
        prev=ring
    # A broken ceramic wedge, old wedges of red brick, mortar crumbs
    for j in range(42):
        a=rng.uniform(-1.69,1.8)
        extent=rng.uniform(.004,.018)
        c=ground+polar(a)*rng.uniform(r0-.007,r0+.034)
        q=Euler((.0,.0,rng.random()*pi)).to_quaternion()
        b.box(c+Z*extent*.22,(extent*1.53,extent,extent*.44),rng.choice(['rust','split','concrete','concrete','tar']),q)
    for j in range(3 if side else 2):
        a=rng.choice([-1,1])*rng.uniform(.45,1.46)
        root=ground+polar(a)*(r0-.007)+Z*.0076
        length=rng.uniform(.047,.143)
        for i in range(15):
            theta=rng.uniform(0,tau)
            d=polar(theta); w=Z.cross(d)
            wd=rng.uniform(.0011,.0037)
            lean=rng.uniform(.17,.83)
            for l in range(6):
                t=l/5
                c=root+length*(d*lean*.357*t+Z*(t-.817*t*t*lean))
                edge=[b.add(c+w*wd*u*(1-.992*t)+Z*(.0009 if u else 0),((1+u)*.5,t)) for u in (-1,0,1)]
                if l:b.link(old,edge,('leaf','sap','olive','olive','ivy','yellow')[i%6],True,False)
                old=edge
    # iron shoe of west repair, two drifts in original wood
    if not side:
        for a in (-.37,1.521):
            d=polar(a); w=Z.cross(d)
            q=Quaternion(Z,a)
            c=p+d*.131+Z*.31
            b.box(c,(.048,.012,.343),'rust',q,.004)
            for j in (-1,0,1):
                screw=c+d*.006+Z*j*.13
                b.tube([screw,screw+.007*d],.016,'iron',9)
                b.tube([screw+.007*d,screw+.016*d],.01,'zinc',6,True,False)
        for z in (.232,.418):strap(b,p,h,z,.458,'iron',.026)
    else:
        # A rusted casing band and stone splash where the gutter floods
        b.turn(p,[(.178,.138),(.222,.139),(.228,.141),(.234,.138)],'rust',24)
        for j in range(8):
            d=polar(tau*j/8)
            b.tube([p+Z*.208+d*.134,p+Z*.208+d*.145],.012,'iron',7)
    # small spatter scabs with a water-darkened base, thinning upwards
    for j in range(117):
        z=.242+.65*rng.random()**3
        a=rng.uniform(-1.4,1.57)
        d=polar(a)
        w=Z.cross(d)
        r=rng.uniform(.0017,.006)*(.923-z*.32)
        pos=p+Z*z+(pole_radius(h,z)+.00213)*d
        pts=[pos+w*r*sin(tau*i/5)+Z*r*cos(tau*i/5)*rng.uniform(.48,2.4) for i in range(5)]
        b.face([b.add(pt) for pt in pts],rng.choice(['iron','wood','concrete','split']))

def post(b,p,h,side,rng):
    """A creosoted pole and a replacement spun-concrete pole."""
    material='concrete' if side else 'wood'
    b.turn(p,[(base.WALK_Z,.132),(.21,.13),(.34,.129),(h-.024,.088),(h,.081)],material,32)
    b.turn(p,[(h-.081,.091),(h+.004,.094),(h+.016,.044)],'iron',16)
    # Limewashed foot, peeling ragged seams around its borders
    n=48
    top=1.16 if side else .91
    for i,(z,k) in enumerate([(base.WALK_Z,'pitch'),(.20,'pitch'),(.27,'split'),(.28,'milk'),(top-.148,'milk'),(top-.138,'red'),(top-.033,'red'),(top,'milk')]):
        ring=[]
        for l in range(n):
            w=l*tau/n
            ht=z+(rng.uniform(-.005,.005)+.005*sin(w*3) if i else 0)
            ring.append(b.add(p+polar(w)*(pole_radius(h,ht)+.0015)+Z*ht))
        if i:b.link(prev,ring,k)
        prev=ring
    for i in range(132):
        a=rng.random()*tau
        z=rng.uniform(.23,top+.08) if i<53 else rng.uniform(top+.1,5.48)
        length=min(z-.121,rng.uniform(.021,.14)*(.65 if i<53 else 2.1))
        w=rng.uniform(.0016,.015) if i<53 else rng.uniform(.001,.0058)
        if i<53:k=rng.choice([material,'split','rust'])
        else:k=rng.choice(['split','wood','hazel','rust'] if not side else ['zinc','wood','paper','milk'])
        for f,width in [(0,.15),(.19,1),(.45,.76),(.66,.61),(1,.045)]:
            ht=z-length*f
            at=p+polar(a)*(pole_radius(h,ht)+(.0021 if ht<top else .00043))+Z*ht
            drift=w*rng.uniform(-.42,.42)
            edge=[b.add(at+polar(a+pi/2)*(drift+s*width*w)) for s in (-1,1)]
            if f:b.link(old,edge,k,False,False)
            old=edge
    # old painted gauge bands
    for z in ((3.37,3.399,3.43) if not side else (3.36,3.441)):
        b.turn(p,[(z,pole_radius(h,z)+.0007),(z+(.017 if not side else .043),pole_radius(h,z)+.0007)],'milk' if not side else 'red',24)

def strap(b,p,h,z,dirn,matl='iron',width=.038):
    r=pole_radius(h,z)
    b.turn(p,[(z-width/2,r+.004),(z-width/2+.004,r+.009),(z+width/2-.004,r+.009),(z+width/2,r+.004)],matl,20)
    q=Quaternion(Z,dirn)
    at=p+polar(dirn)*(r+.016)+Z*z
    b.box(at,(.061,.032,width+.006),matl,q,.003)
    b.tube([at,at+polar(dirn)*.028],.012,'zinc',6,True,False)

def insulator(b,p,index,q):
    """Under-cut china skirts, later green glass replacements."""
    up=q@Z
    new=index in GLASS_REPLACEMENTS
    chip=index in CHIPPED_SKIRTS
    k='glass' if new else ('china' if index%3 else 'brown')
    b.tube([p-.088*up,p+.226*up],.016,'iron',7)
    b.turn(p,[(-.084,.028),(-.062,.028),(-.058,.033)],'rust',6,up)
    b.turn(p,[(.06,.031),(.068,.035),(.096,.022)],'zinc',7,up)
    profile=[(.106,.042),(.136,.036),(.134,.055),(.12,.072),(.133,.076),(.157,.057),(.177,.036),
             (.169,.061),(.181,.064),(.209,.043),(.22,.031),(.231,.048),(.242,.044),(.254,.034)]
    if new:profile[7:10]=[(.165,.069),(.178,.07),(.20,.056)]
    for l,(z,r) in enumerate(profile):
        ring=[]
        for i in range(12):
            fractured=chip and (i-(10 if index>=15 else 1)+index%2)%12 in (0,1,2) and l in (2,3,4,5)
            radius=.035+.006*sin(l+i) if fractured else r
            ring.append(b.add(p+q@(Z*z+polar(i*tau/12)*radius)))
        if l:
            for j in range(12):
                broken=chip and (j-(10 if index>=15 else 1)+index%2)%12 in (0,1,2,3) and l in (3,4,5,6)
                b.face([prev[j-1],prev[j],ring[j],ring[j-1]],'paper' if broken and j%3 else k,not broken)
        else:b.face(reversed(ring),k)
        prev=ring
    b.face(prev,k)
    b.turn(p,[(.212,.036),(.222,.038)],'tar',9,up)
    # Bind the side of the line into the neck, keeping the conductor
    # beside the pin. A short, twisted end sticks out at the join.
    center=p+up*.218
    back=up.cross(X).normalized()
    along=back.cross(up)
    shoe=center+back*.045
    wrap=[shoe-along*.069,shoe-along*.049]
    for n in range(13):
        a=-.5*pi+n*pi/12
        wrap.append(center+.042*(along*sin(a)-back*cos(a))+up*.003*sin(2*a))
    wrap.extend([shoe+along*.051,shoe+along*.073])
    b.tube(wrap,.0048,'zinc' if index%3 else 'rust',5)
    if index%2:
        wire=[shoe+along*(.071+.032*t/9)+.009*(back*cos(t*1.43)+up*sin(t*1.43)) for t in range(10)]
        b.tube(wire+[wire[-1]+.021*along-.018*up],.0039,'iron',4)
    return shoe

def sparrow_nest(b,a,q,length):
    """Old straw, leaf skeletons and some twine caught on a diagonal stay."""
    rng=random.Random(SEED_NEST)
    center=(a-Z*.45).lerp(a+q@(Y*length),.51)+Z*.038
    # The twig cup sits on the two struts. Only a few straws still
    # project above the rim. Long roots trail through the metalwork.
    b.turn(center,[(-.033,.042),(-.016,.081),(.041,.123),(.077,.131),(.113,.139),
                   (.102,.111),(.075,.112),(.053,.082),(.024,.035)],'split',14)
    for i in range(N_TWIGS):
        angle=rng.uniform(.0,tau)
        sweep=rng.uniform(1.62,3.82)
        u=rng.random()
        radius=.064+.085*sqrt(u)
        h=-.024+.126*u
        path=[]
        for j in range(10):
            t=j/9
            d=polar(angle+sweep*t)
            dist=radius+rng.uniform(-.004,.013)+.049*max(0,1-6*t)**2
            path.append(center+d*dist+Z*(h+.011*sin(5*t+i)+rng.uniform(-.006,.006)))
        k=rng.choice(['wood','hazel','bark','split','reed','stem','wood','reed'])
        width=rng.uniform(.0016,.0053)
        b.tube(path,[width*(.62+t/15) for t in range(10)],k,4,False)
        if i%5==0:
            pt=path[0]
            tip=pt+polar(angle+.3)*rng.uniform(.044,.109)+Z*rng.uniform(-.064,.045)
            b.tube([path[1],pt,tip],[.0029,.003,.00044],k,4,False)
    rag=Batch()
    for i in range(13):
        angle=rng.uniform(-1.54,1.02)
        direction=polar(angle)
        here=direction*.111+Z*.019
        h=rng.uniform(.071,.184)
        path=[here,here+direction*.043+Z*.031,here+direction*.086-Z*.012,here+direction*.104-Z*h*.671,here+direction*.126-Z*h]
        rag.tube(path,[.003,.003,.0022,.0014,.00036],rng.choice(['reed','hazel','bark','stem','paper']),4,False)
    ob=rag.finish('Rootlets',center)
    swing(ob,V((.33,-1,-.08)),.093,2.64,.236)

def pin_spacing(slot,reach):
    # Skip the post itself. Allow room for the flange below each skirt
    # even on the tilted ceramic replacements.
    if slot==0:return -.202
    return .213+(slot-1)*(reach-.569)/3

def old_runs(b,a,q,reach,side):
    # Twisted tie wire over the crossarm cleats and isolated repair knots
    for j in (0,1,3,4):
        at=a+q@(Y*pin_spacing(j,reach))
        for d in (-1,1):
            p=at+q@(X*.049*d)
            pin=p+q@(X*.021*d)
            b.tube([p,pin],.019,'zinc' if (j+side)%2 else 'rust',6)
            b.tube([pin,pin+q@(X*.009*d)],.012,'iron',6,True,False)
        if j in (0,4):
            for count in range(3):
                off=(.057+.011*count)*Y
                p=at+q@off
                path=[p+q@(X*x+Z*z) for x,z in [(-.057,-.062),(.056,-.062),(.056,.058),(.048,.064),(-.051,.064),(-.057,.05),(-.057,-.062)]]
                b.tube(path,.0041,'iron',4)
    if not side:sparrow_nest(b,a,q,reach-.38)


def crossarms(b,p,h,side,rng):
    arms=[]
    for j,height in enumerate([h-.34,(7.18,7.56)[side],(5.79,5.80)[side]]+([5.27] if side else [])):
        a=p+Z*height
        # Arms were added at different times, newer fittings lean into the road
        q=Euler(((.061,-.035,.017,-.072)[j]*(-1 if side else 1),rng.uniform(-.055,.05),((.39,.47,.534,.67) if side else (-.18,-.307,-.456))[j]+rng.uniform(-.06,.06))).to_quaternion()
        reach=(1.29,1.31,1.49,.77)[j]
        center=a+q@(Y*(reach*.5-.239))
        k='wood' if j%2==0 else 'iron'
        b.box(center,(.104,reach,.12),k,q,.006)
        b.box(center+q@(X*.051-Z*.043),(.013,reach+.012,.029),'rust',q,.002)
        for u in (-1,1):
            t=center+q@(Y*u*(reach/2-.023))
            b.box(t,(.11,.038,.127),'zinc' if j==2 else 'iron',q,.003)
        strap(b,p,h,height-.26,(-1)**side*1.1)
        for l in (-1,1):
            brace=a+q@(Y*(reach-.38)+X*.058*l)
            low=a-Z*.45+X*l*.065
            b.tube([low,brace],.021,'rust' if l==1 else 'zinc',5)
            b.tube([brace-.022*X,brace+.022*X],.025,'iron',6)
        for l in range(INSULATOR_COUNT[j]):
            offset=pin_spacing(l,reach)
            at=a+q@(Y*offset)
            crooked=rng.uniform(-.16,.16) if (j+l)%4==0 else rng.uniform(-.03,.03)
            contact=insulator(b,at,side*15+j*5+l,q@Quaternion(X,crooked))
            if j<3:arms.append(contact)
            else:b.tube([contact,contact+.07*X+Z*.012,p+.112*X+Z*5.13],.009,'tar')
        if j==2:old_runs(b,a,q,reach,side)
        if j==2:
            for idx,y in enumerate([.151,.408,.464,.825,1.041]):
                # Streaks on the camera-facing edge, and down to the flange.
                sign=-1 if side else 1
                pt=a+q@(Y*y+X*(sign*.0545)+Z*.061)
                b.tube([pt-q@(X*sign*.042),pt,pt-q@(Z*.027),pt-q@(Z*(.055+.05*sin(idx+1.2)**2))],
                       [.007,.024 if idx%2 else .012,.011,.0016],'paper' if idx%2 else 'china',5)
                for l in range(3):
                    c=pt+q@(Y*(.026*cos(4*l+idx))-Z*(.013+.036*sin(l+idx)**2))
                    b.tube([c,c-q@(Z*.026)],[.0065,.0013],'paper',4)
        # splash of lime-white guano, streaked down the crossarm face
        for l in range(2):
            g=center+q@(Y*rng.uniform(-.32,.32)+X*.043+Z*.061)
            b.tube([g-q@(X*.041),g,g+q@(X*.011-Z*.036),g+q@(X*.011-Z*rng.uniform(.048,.104))],[.006,.016,.008,.001],'paper',6)
    return arms

def cable_anchor(i,t,sag,pos,label):
    """Evaluate the same three displacement fields as the main span at a clamp."""
    o=obj(label,location=pos)
    w=sin(pi*t)
    phase=t*3.46+i*2.38+.44
    for f in range(-5,127,4):
        a=gust(f-7)+.114*cos(.166*f)
        b=sin(.124*f)
        c=cos(.124*f)
        dy=-.119*sag*a+.013*sin(phase)*b+.014*cos(phase)*c
        dz=.0125*a+.0051*cos(phase)*b-.005*sin(phase)*c
        o.location=pos+w*V((0,dy,dz))
        o.keyframe_insert(data_path='location',frame=f)
    return o

def clipped_line(i,t,sag,at,rad,b,seed,drop,reach):
    # A rubber-covered pair taken out of service, one or both ends cut back.
    # Occasional loose bight under a cloth-taped repair.
    rng=random.Random(137+seed)
    p=at(t)
    d=(at(t+.001)-at(t-.001)).normalized()
    b.turn(p,[(-.079,rad+.002),(-.055,rad+.014),(.038,rad+.016),(.055,rad+.004)],'tar',7,d)
    for l in range(3):
        k=('rust','zinc','red','oxide','Ochre')[seed%5] if l!=1 else 'cable'
        b.turn(p+d*(l*.034-.04),[(-.006,rad+.016),(.007,rad+.017)],k,7,d)
    tail=Batch()
    if reach>0:
        # Return loop under the same clamp
        path=[]
        for j in range(29):
            u=tau*j/28
            path.append(X*(sin(u)*reach*(.88-.33*cos(u))-.022*cos(u))+
                        Y*(.053*sin(u)+.019*sin(u*2))-
                        Z*(drop*(1-cos(u))*.5+.015*sin(3*u)))
        tail.tube(path,.006 if seed%2 else .008,'tar',5)
        if seed%2:
            tail.tube([pt+V((.017*sin(l*.26),.014*sin(l*.39),-.039*sin(l*pi/28))) for l,pt in enumerate(path)],.0048,'cable',4)
        end=path[0]
        tail.tube([end,end+Z*.063,end+Z*.109+X*.034,end+X*.088+Z*.095],[.0068,.006,.005,.004],'tar',4)
    else:
        path=[]
        for j in range(13):
            u=j/12
            v=.041*sin(u*pi*1.67+seed)*u
            path.append(V((reach*sin(u*3)+.037*sin(8*u)*u,v,-drop*u+.039*sin(6*u))))
        tail.tube(path,.0063,'tar' if seed%3 else 'oxide',5)
        end=path[-1]
        tail.tube([end+.027*Z,end-.018*Z],.011,'red' if seed%3==0 else 'iron',6)
        for j in (-1,1):tail.tube([end,end-Z*.025+X*.011*j,end-Z*.053+X*.018*j],.0033,'rust',3)
    o=tail.finish('ServiceRemnant',parent=cable_anchor(i,t,sag,p,'Splice'))
    swing(o,V((-.67,-1,.21)),rng.uniform(.12,.28),seed*2.4,rng.uniform(.15,.23),6+seed%4)

def snared(i,t,sag,at,item):
    """Fragments of a thin shopping sack, kite tail and narrow ribbon on the lines."""
    p=at(t)
    b=Batch()
    scale=(.296,.475,.22)[item]
    col=('oldFilm','paper','apricot')[item]
    # double the first turn over the line, twisting down into rips
    if item==1:
        def knot(t):
            return X*(.105*t+.043*sin(t*4.8))+Y*(.031*sin(t*6))-Z*(scale*t)
        b.tube([knot(j/20) for j in range(21)],.0028,'reed',4)
        for j in range(3):
            u=(.198,.661,.934)[j]
            c=knot(u)
            d=V((.045+.009*j,-.014,.026*(-1)**j))
            for l in (-1,1):
                q=c+d*l
                b.face([b.add(c),b.add(q+.019*Z),b.add(q-.003*Z-.011*X*l),b.add(q-.027*Z)],('red','paper','Ochre')[j])
    else:
        for side in (-1,1):
            for j in range(18):
                s=j/17
                centre=V((s*(.093+.042*sin(7*s+side)),.028*sin(s*7+item),.018-scale*s*(1 if side==1 else .716)))
                roll=(2.8 if item==0 else 9.5)*s+side*.27
                w=(.061 if not item else .014)*(.24+sin(2.05*s)**2)
                row=[]
                for l in range(10):
                    v=l/4.5-1
                    pt=centre+w*v*polar(roll+pi/2)+(.014*sin(l*2.32+s*6)+side*.017)*polar(roll)
                    pt.z+=.069*s**5*sin(6*v+side)+.06*s**3*v
                    row.append(b.add(pt))
                if j:
                    for l in range(9):
                        if s>.68 and l in (3,7):continue
                        b.face([prev[l],prev[l+1],row[l+1],row[l]],col if j!=3 or item==0 else 'paper',True)
                prev=row
    o=b.finish('Snag',parent=cable_anchor(i,t,sag,p,'Snare'))
    data=np.array(b.v)
    u=np.clip((-data[:,2]-.014)/scale,0,1.25)
    shape_animation(o,[(u**1.46)[:,None]*[.126,-.084,.047],(u*np.sin(u*7))[:,None]*[.03,.04,.01],(u*np.cos(u*7))[:,None]*[.03,.04,.01]],
        [lambda f:gust(f-4-item)+.45*sin(.243*f+item*2.21),lambda f:sin(.395*f+item),lambda f:cos(.395*f+item)])

def release(i,t,sag,at,rad,f0):
    p=at(t)-Z*rad
    b=Batch()
    b.turn(O,[(-.008,.0005),(-.005,.0048),(-.002,.0057),(.002,.004),(.005,.0008)],'bead',6)
    o=b.finish('Runoff',parent=cable_anchor(i,t,sag,p,'Pendant'))
    # Grow to release. Narrow to a glint as the drop accelerates out of focus.
    limit=(p.z-base.WIRE_MIN_Z-.064)
    for k in range(-19,13):
        t=max(0,k)/24
        dz=4.905*t*t
        a=max(.0001,min(1,(19+k)/15,(limit-dz)*4))
        o.location=V((.14*t*t,0,-min(dz,limit)))
        o.scale=(a,a,a*(1.37+min(9.8,t*27)))
        for prop in ('location','scale'):o.keyframe_insert(data_path=prop,frame=f0+k)

def feather_wing(body,side,launch,shade):
    # Rows from the shoulder to the primaries. Interpolate from tucked
    # wing to spread planform as the sparrow pushes off the wire.
    b=Batch()
    rest=[]
    shoulder=V((.013,.016*side,.052))
    def point(x,y,z):
        rest.append((x,.001*side*y,.001*z))
        # In the tucked position each primary lies next to the tail.
        s=y/116
        return b.add(V((.00066*x-.080*s,side*(.006+.008*sin(s*pi)-.012*s),.00067*x-.032*s+.003*cos(5*s))))
    for j,(span,lead,trail,h) in enumerate([(0,11,-38,0),(18,9,-51,5),(38,6,-54,6),(56,13,-49,4),(79,10,-39,1),(96,3,-29,-4),(108,-6,-19,-11)]):
        row=[]
        for u in (0,.33,.59,.67,1):
            row.append(point(lead+(trail-lead)*u,span,h+5*sin(pi*u)))
        if j:
            for k in range(4):
                b.face((prev[k],prev[k+1],row[k+1],row[k]),'down' if k==2 and j<4 else shade if k<3 else 'quill',True)
        prev=row
    for j in range(7):
        root=7-j*6
        length=115-j*j*.72
        tip=-11-6*j
        b.face([point(root,65,-1),point(tip+4,length-5,-11),point(tip,length,-12),point(root-8,65,-5)],'quill' if j%2==0 else 'feather',True)
    o=b.finish('Wing',shoulder,body)
    if not launch:return
    # With the wing extended, the wrist bends upward late on the
    # recovery stroke. An asymmetric bank presents the fan to camera.
    rest=np.array(rest); rest[:,0]*=.001
    o.shape_key_add(name='Tucked')
    o.data.shape_keys.name=PREFIX+'WingBeats'
    for stage,angle in enumerate([1.27,.25,-.93,-.11]):
        width=abs(rest[:,1])
        a=angle*side+.15+width**2*side*(27 if stage==3 else -19)
        pose=rest.copy()
        pose[:,1]=rest[:,1]*np.cos(a)-rest[:,2]*np.sin(a)
        pose[:,2]=rest[:,2]*np.cos(a)+rest[:,1]*np.sin(a)
        if stage==3:pose[:,0]-=.38*width
        k=o.shape_key_add(name='Stroke'+str(stage),from_mix=False)
        k.data.foreach_set('co',pose.astype(np.float32).ravel())
        for f in range(70,104):
            k.value=(min(1,(f-70)/2) if (f-72)%4==stage else 0.)
            k.keyframe_insert(data_path='value',frame=f)
        for fc in o.data.shape_keys.animation_data.action.fcurves:
            for kf in fc.keyframe_points:kf.interpolation='LINEAR'

def sparrow(i,sag,at,rad,j,x,yaw,scale):
    t=(x-at(0).x)/(at(1).x-at(0).x)
    p=at(t)+Z*rad
    anchor=cable_anchor(i,t,sag,p,'Perch')
    launch=j==0
    carrier=obj('Sparrow',location=O,parent=anchor)
    carrier.rotation_euler.z=yaw
    carrier.scale=(scale,)*3
    rng=random.Random(1070+j)
    # Articulated legs, toes curled around the conductor.
    b=Batch()
    for sign in (-1,1):
        foot=Y*(sign*.009)
        ankle=foot-X*.009+Z*.012
        thigh=foot+X*.004+Z*.031
        b.tube([foot,ankle,thigh],[.00149,.0018,.0048],'quill',5)
        for way in (-1,1):
            b.tube([foot,foot+X*.007*way-Z*.002,foot+X*.009*way-Z*.011],.0016,'quill',4)
    legs=b.finish('Claws',O,carrier)
    # A full breast and higher buff throat, tapered rump, rufous mantle.
    b=Batch()
    for l,(x,z,ry,rz) in enumerate([(-53,30,6,5),(-40,36,13,11),(-21,41,21,18),(0,42,24,24),(16,44,22,24),(27,49,17,18),(35,56,9,11),(38,60,2,3)]):
        row=[]
        for k in range(12):
            a=tau*k/12
            row.append(b.add(V((x,ry*sin(a),z+rz*cos(a)))*.001))
        if l:
            for k in range(12):
                col=('down' if j%3 else 'buff') if 4<=k<=9 else ('feather' if l<4 else 'quill')
                b.face([prev[k-1],row[k-1],row[k],prev[k]],col,True)
        prev=row
    body=b.finish('Breast',O,carrier)
    for side in (-1,1):feather_wing(body,side,launch,'feather' if j%2 else 'cap')
    b=Batch()
    for k in range(7):
        v=k-3
        d=V((-.065+.0016*abs(v),.0046*v,-.018-.0012*abs(v)))
        q=Y*(v*.0019)
        b.face([b.add(q),b.add(q+d+Y*.0036),b.add(q+d-X*.003),b.add(q+d-Y*.0036)],'quill' if k%3 else 'feather')
    tail=b.finish('Tail',V((-.031,0,.037)),body)
    b=Batch()
    for l,(z,r,x) in enumerate([(-10,11,0),(-5,16,2),(2,19,4),(11,20,3),(19,17,1),(25,11,-1),(27,4,-2)]):
        ring=[b.add((V((x,0,z))+polar(k*tau/12)*r)*.001) for k in range(12)]
        if l:
            for k in range(12):
                col='cap' if l>=4 else 'down' if k not in (2,3,4,5) else 'quill'
                b.face([prev[k-1],prev[k],ring[k],ring[k-1]],col,True)
        prev=ring
    b.face(prev,'cap')
    for side in (-1,1):
        cheek=V((.002,side*.018,.004))
        b.tube([cheek,cheek+.002*Y*side],.0056,'quill',7)
        eye=V((.014,.014*side,.012))
        b.tube([eye,eye+Y*side*.004],.0036,'eye',8)
    b.tube([V((.016,0,.007)),V((.025,0,.008)),V((.037,0,.005))],[.0084,.0062,.00037],'quill',7)
    head=b.finish('ChestnutCap',V((.025,0,.059)),body)
    # Uneven stills between quick turns. One sparrow grooms a shoulder.
    f=-2
    while f<128:
        ang=rng.uniform(-.96,.96)
        tilt=rng.uniform(-.36,.51)
        if j==2 and 19<f<69:
            ang=2.57
            tilt=.73 if f<40 else .19
        if launch and f>60:ang=tilt=0
        head.rotation_euler=(rng.uniform(-.26,.19),tilt,ang)
        for tick in (f,f+rng.randint(6,14)):
            head.keyframe_insert(data_path='rotation_euler',frame=tick)
        f=tick+3
    for f in range(-2,127,2):
        beat=sin(.183*f+1.42*j)
        take=(min(1,max(0,(f-70)/4)) if launch else 0)
        body.rotation_euler.y=(-.31,.069,.144,-.191,-.028)[j]+.046*beat+.13*gust(f-j)-.17*take
        body.location.z=.0024*beat-.0055*exp(-((f-69)/1.6)**2)*launch
        tail.rotation_euler.y=.164*sin(f*.236+j)+.31*exp(-((f-19-9*j)/2.37)**2)
        tail.keyframe_insert(data_path='rotation_euler',frame=f)
        body.keyframe_insert(data_path='rotation_euler',frame=f)
        body.keyframe_insert(data_path='location',frame=f)
    if launch:
        for f in range(68,102):
            t=max(0,f-71)
            # Push up, bank into the gap, exit above frame. Fold feet back.
            carrier.location=V((-.021*t-.0041*t*t,.012*t,.038*t+.00161*t*t+.016*sin(1.57*t)))
            carrier.keyframe_insert(data_path='location',frame=f)
            legs.rotation_euler.y=-min(1.1,t*.27)
            legs.location.x=-.022*min(1,t/4)
            legs.location.z=.038*min(1,t/4)
            legs.keyframe_insert(data_path='rotation_euler',frame=f)
            legs.keyframe_insert(data_path='location',frame=f)

def tree_sparrows(i,sag,at,rad):
    for j,(wire,x,yaw,scale) in enumerate([
      (11,3.841,3.68,1.085),(11,4.022,.476,.96),(11,4.218,3.38,1.05),
      (10,4.583,-.52,1.03),(10,4.802,4.12,.92)]):
        if i==wire:sparrow(i,sag,at,rad,j,x,yaw,scale)


def on_wire(i,sag,at,rad,b):
    tree_sparrows(i,sag,at,rad)
    # Concentrate the joins near the posts and at the two edges of the open sky.
    odd=[(10,.297,.39,-.052),(12,.117,.48,.153),(14,.184,.326,-.103),
         (13,.589,.334,-.068),(11,.696,.363,.132),(14,.784,.303,-.108),
         (13,.925,.514,.128),(11,.966,.453,-.133),(10,.07,.51,.181)]
    for seed,(num,t,drop,width) in enumerate(odd):
        if num==i:clipped_line(i,t,sag,at,rad,b,seed,drop,width)
    for j,(num,t) in enumerate(((14,.885),(13,.194),(11,.535))):
        if num==i:snared(i,t,sag,at,j)
    for num,t,f in [(14,.834,6),(13,.421,22),(11,.233,31),(12,.791,49),
                    (14,.309,68),(13,.823,81),(12,.602,97),(14,.915,113)]:
        if num==i:release(i,t,sag,at,rad,f)
    if i>=11:
        for j in range(8):
            t=.774+j*.016+.007*sin(12*j+i)
            p=at(t)-Z*(rad+.003)
            b.turn(p,[(-.009,.001),(-.005,.005),(.001,.006),(.004,.002)],'bead',5)

def circuits(ends,rng):
    b=Batch()
    modes=[[],[],[]]
    rain=random.Random(SEED_POLES+401)
    for i in range(N_SPANS):
        a,c=ends[0][i],ends[1][i]
        rad=(.006,.007,.008,.006,.007,.009,.006,.009,.007,.011,.005,.007,.0047,.017,.01)[i]
        for j,(u,v) in enumerate([(V((-22.98,base.WIRE_Y+.13*(i%5),a.z-.25)),a),(a,c),(c,V((22.98,base.WIRE_Y+.13*(i%5),c.z+.3)))]):
            first=len(b.v)
            sag=(rng.uniform(.22,.63) if j!=1 or i<10 else (.283,.103,.409,.478,.341)[i-10])
            def at(t):
                return slack(u,v,t,sag)+Y*(.034*sin(t*pi)*(1 if i%3 else -.78))
            steps=40 if j==1 and i>=5 else 19
            b.tube([at(l/steps) for l in range(steps+1)],rad,'tar' if i%4==2 else 'cable',6)
            # Unions in tar-cloth wrapping ferrules
            if j==1:
                if i>=10:on_wire(i,sag,at,rad,b)
                t=rng.choice([rng.uniform(.06,.29),rng.uniform(.67,.926)])
                c0=at(t)
                d=(at(t+.01)-at(t-.01)).normalized()
                b.turn(c0,[(-.092,rad+.002),(-.064,rad+.011),(.074,rad+.011),(.088,rad+.002)],'iron',7,d)
                if i>=10:
                    b.turn(c0,[(-.048,rad+.014),(.047,rad+.014)],'rust' if i%2 else 'zinc',7,d)
                    for s in (-1,1):
                        b.turn(c0+d*s*.042,[(-.009,rad+.017),(.009,rad+.017)],'tar',8,d)
                    # unravelled tape at two sleeves. The copper under it is dull with age.
                    if i in (10,13):
                        for l in range(11):
                            p=c0-.051*d-.013*Y+X*.002*l-Z*(rad+.013*l)
                            angle=1.3*l
                            w=(.012-.00035*l)*(cos(angle)*X+sin(angle)*Y)
                            edge=(b.add(p+w),b.add(p-w))
                            if l:b.link(prev,edge,'tar' if i==13 else 'rust',True,False)
                            prev=edge
                    # tiny beads strung on the low stretch and under the splices
                    for s in (-1,1):
                        dew(b,c0+d*s*.041-Z*(rad+.018),.0042,1.56)
                    dt=v.z-u.z
                    trough=.5-dt/(8*sag)
                    for l in range(19):
                        w=rain.uniform(-.194,.211)
                        pt=at(trough+w)
                        r=rain.uniform(.0017,.00449)
                        b.tube([pt-Z*(rad+r*1.29),pt-Z*rad,pt-Z*(rad-r*.76)],[r*.15,r,r*.58],'bead',5)
            for end in ([0,1] if j==1 else [1 if not j else 0]):
                tie=at(end+(.004 if not end else -.004))
                b.tube([tie+.023*X,tie-.027*X],rad+.005,'zinc',6)
                b.tube([tie,tie+X*.02-Z*.035+Y*.015],.004,'cable',5)
            # Different strain and phase in adjacent wires. Sway goes to zero at both posts.
            for x,y,z in b.v[first:]:
                t=min(1,max(0,(x-u.x)/(v.x-u.x)))
                w=sin(pi*t)
                phase=t*3.46+i*2.38+.44*j
                modes[0].append((0,-.119*sag*w,.0125*w))
                modes[1].append((0,.013*w*sin(phase),.0051*w*cos(phase)))
                modes[2].append((0,.014*w*cos(phase),-.005*w*sin(phase)))
    o=b.finish('Circuits')
    shape_animation(o,modes,[lambda f:gust(f-7)+.114*cos(.166*f),lambda f:sin(.124*f),lambda f:cos(.124*f)])


def spare(p,side,index,rng):
    """Hanging surplus cable is a pinned pendulum. Radius lies in the pole plane."""
    b=Batch()
    offset=(1 if index==0 else -1)
    r=((.205,.181) if side else (.25,.145))[index]
    anchor=p+X*offset*(.294 if side else .282)+Z*(5.61+.15*side if index==0 else 5.44)-Y*.018
    paths=[]
    for turn in range(3+index):
        phi=rng.uniform(-.16,.16)
        path=[]
        for j in range(39):
            a=j*tau/38
            path.append(X*(r*(1+phi)*sin(a)+.022*sin(a*2.6+phi))+Y*(.019*turn+.017*sin(a*2+phi))+Z*((cos(a)-1)*r*1.13+.017*sin(a*3+turn)))
        b.tube(path,.009,'tar' if index==0 else 'cable',6)
        paths.append(path)
    for j in (0,13,28):
        b.tube([paths[0][j]-Y*.015,paths[-1][j]+Y*.015],.018,'red' if index==0 else 'zinc',6)
    tail=paths[1][27]
    b.tube([tail,tail+Z*.04-X*.032,tail-X*.079-Z*.015,tail-X*.127-Z*.196],.009,'tar')
    loop=b.finish('HangingSlack',anchor)
    swing(loop,V((.48,-1,.26)),.217,rng.random()*6,.133,side+index*2)
    return anchor

def junctions(b,p,h,side,rng):
    for j in range(N_BOXES):
        z=[4.02,4.01,4.33,5.05,5.19,5.75,6.47][j]+(.095*side if j<3 else 0)
        a=[-1.28,1.24,.10,-.85,1.24,2.75,-1.51][j]+rng.uniform(-.19,.19)
        q=Quaternion(Z,a)
        outward=polar(a)
        w,deep,tall=[(.213,.151,.378),(.147,.12,.236),(.117,.092,.166),(.125,.092,.215),(.15,.113,.23),(.094,.096,.195),(.13,.16,.265)][j]
        center=p+outward*(.103+deep*.5)+Z*z
        key=rng.choice(['zinc','oxide','iron','brown','teal'])
        b.box(center,(w,deep,tall),key,q,.009)
        b.box(center+Z*(tall/2),(w+.027,deep+.029,.025),'iron',q,.005)
        cover=center+outward*(deep*.5)
        b.box(cover,(w-.012,.019,tall-.041),'rust' if j==2 else key,q,.004)
        for d in (-1,1):
            screw=cover+outward*.008+q@(X*d*(w/2-.025)+Z*(tall/2-.041))
            b.tube([screw,screw+outward*.012],.007,'zinc',6)
            out=center+q@(X*d*w*.25-Z*tall*.5)
            b.tube([out,out-Z*.051],.019,'iron',8)
            # Outgoing cable rises again, clipped behind the box
            end=p+Z*(z-.098)+outward*.101
            b.tube([out,out-Z*(.078+.015*d),out-outward*.028-Z*.094,end-Z*(tall*.5+.04),end],.008,'tar',6)
        for i in range(3):
            b.box(cover+outward*.011-Z*(tall*.12+.017*i),(w*.54,.009,.007),'pitch',q)
        b.box(cover+outward*.011+Z*tall*.118,(w*.54,.006,.04),'paper' if j%3 else 'Ochre',q)
        b.box(cover+outward*.015+Z*tall*.118,(w*.42,.004,.008),'cable',q)
        strap(b,p,h,z-tall*.258,a+1.22,'zinc')
    for i in range(N_LOOPS):
        at=spare(p,side,i,rng)
        b.tube([p+Z*at.z,at,at+Z*.063],.018,'rust',6)
        b.tube([p+Z*5.29,at],.011,'iron',5)
    for i in range(N_CUTOFFS):
        start=p+polar(i*1.75)*.126+Z*(5.88+i*.238)
        b.tube([start-polar(i*1.75)*.053,start],.019,'iron',6)
        sidevec=polar(i*1.75+.5)
        path=[start,start+sidevec*.073-Z*.075,start+sidevec*.149-Z*.31,start+sidevec*.14-Z*.58,p+sidevec*.105-Z*.773+Z*start.z]
        if i<3:
            path[-1]=start+sidevec*.13-Z*.704+X*.074
            b.tube([path[-1],path[-1]-Z*.049],.014,'rust' if i==1 else 'tar',7)
        b.tube(path,.009,'tar',6)
    for j,z in enumerate([2.62,3.03,3.63,4.63,5.53,6.18]):
        strap(b,p,h,z+.071*side,(-1)**j*(.4+.165*j),'rust' if j==2 else 'iron',.029 if j%2 else .048)

def aged_metal():
    for j,key in enumerate(('zinc','iron','oxide','teal','rust','milk','red')):
        m=M[key]; nt=m.node_tree
        p=craft.principled(m)
        coordinates=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        wear=craft._noise(nt,16.7,5,seed=51+j,coords=coordinates,rough=.71).outputs[0]
        pits=craft._noise(nt,119,3,seed=j,coords=coordinates).outputs[0]
        mottle=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',wear,(.585,.598,.565,.583,.476,.611,.591)[j]),13,clamp=True)
        rust=craft._mix_color(nt,pits,(.071,.041,.022),(.386,.107,.023))
        old=p.inputs['Base Color'].links[0].from_socket
        col=craft._mix_color(nt,mottle,old,rust if j<5 else (.304,.178,.104))
        nt.links.new(col,p.inputs['Base Color'])
        surface=nt.nodes.new('ShaderNodeBump')
        surface.inputs['Distance'].default_value=.0013
        surface.inputs['Strength'].default_value=.42
        nt.links.new(craft._math(nt,'ADD',pits,mottle),surface.inputs['Height'])
        nt.links.new(surface.outputs[0],p.inputs['Normal'])
        rough=p.inputs['Roughness']
        nt.links.new(craft._math(nt,'ADD',rough.links[0].from_socket,craft._math(nt,'MULTIPLY',mottle,.26)),rough)
    craft.grime(M['milk'],(.034,.028,.016),.72,.91)
    craft.grime(M['red'],(.08,.017,.01),.68,1.53)

def fuse_heads(b,p,h,side):
    # Downlead in old cleats. One has been re-routed past a fracture,
    # held above ground with short galvanized wire ties.
    rng=random.Random(FUSE_SEED+side)
    a=2.07 if not side else -1.62
    def pos(z):
        return p+Z*z+polar(a+.047*sin(3.5*z)+.026*cos(5*z))*(pole_radius(h,z)+.023)
    for j in range(2 if side else 1):
        path=[pos(.132+5.74*i/48)+polar(a+pi/2)*j*.021 for i in range(49)]
        b.tube(path,.007 if j else .010,'cable' if j else 'rust',6)
    b.tube([pos(.136),pos(.592),pos(1.082),pos(1.177)],.017,'iron',8)
    for i,z in enumerate((.521,1.132,1.891,2.61,3.05,3.721,4.103,5.42)):
        at=pos(z)
        b.tube([at-.049*polar(a),at+.015*polar(a)],.016,'iron' if i%3 else 'china',7)
        b.tube([at+.016*polar(a)-Z*.009,at+.016*polar(a)+Z*.012],.014,'zinc',6)
    # Twin mushroom terminals on a rusty angle
    axis=polar(.58 if not side else -1.02)
    v=Z.cross(axis)
    hub=p+Z*(5.46 if not side else 5.72)+axis*.142
    q=Quaternion(Z,.58 if not side else -1.02)
    b.box(hub,(.294,.129,.032),'iron',q,.004)
    b.box(hub-axis*.056-Z*.067,(.268,.024,.131),'rust',q,.003)
    for j in (-1,1):
        top=hub+v*.087*j
        b.turn(top,[(-.044,.016),(.046,.016),(.054,.042),(.081,.025),(.098,.039),(.114,.033),(.121,.019)],'china' if j==1 else 'brown',10)
        b.turn(top,[(.121,.015),(.141,.015)],'rust',6)
        d=axis+v*.6*j
        b.tube([top+Z*.121,top+.023*d+Z*.156,top+.053*d+Z*.137,top+.073*d+Z*.042,
                top+d*.074-Z*.039,top+d*.047-Z*.15,top-Z*.194,hub-Z*.19-axis*.048],.005,'red' if j==1 else 'tar',6)
    # A bundle of feeder loops dressed close to the mast
    for j in range(3):
        angle=(.82 if not side else -.77)+j*.14
        d=polar(angle)
        w=Z.cross(d)
        points=[]
        for i in range(37):
            t=i/36
            r=.102+sin(pi*t)*(.025+.026*cos(7*t+1.5*j)+.054*exp(-((t-.3)/.133)**2))
            points.append(p+d*r+w*.05*sin(t*10+j*.19)+Z*(4.11+1.72*t+.026*j))
        b.tube(points,.0071,'cable' if j else 'rust',6)
    # An old repair under a steel strap: drips gathered round the clamp
    for j in range(23):
        z=rng.choice([2.62,3.63,4.63,5.53])+.071*side
        a=rng.uniform(-1.4,1.4)
        d=polar(a); w=Z.cross(d)
        ht=rng.uniform(.044,.264)
        width=rng.uniform(.006,.023)
        for i in range(6):
            u=i/5; y=z-ht*u
            c=p+Z*y+d*(pole_radius(h,y)+.0011)+w*rng.uniform(-.0027,.0027)
            edge=[b.add(c+w*s*width*(1-.956*u)) for s in (-1,1)]
            if i:b.link(prev,edge,'wood' if side else 'split',False,False)
            prev=edge

def lamp_details(b,end,side):
    # Bolted socket collar and three small coloured wire nuts
    b.turn(end,[(-.063,.071),(-.053,.085),(-.043,.086),(-.038,.069)],'rust',16)
    b.turn(end,[(-.025,.05),(-.011,.049),(-.009,.039),(.026,.03)],'oxide',16)
    for i in range(6):
        d=polar(i*tau/6)
        t= end+d*.073
        b.tube([t-Z*.071,t-Z*.032],.008,'zinc',6)
    b.turn(end,[(-.209,.049),(-.196,.052),(-.189,.045),(-.166,.047),(-.154,.067)],'china',14)
    if not side:
        # the nearer silhouette has a knock-off wire guard and one broken rib
        for z,r in [(.228,.088),(.322,.092),(.381,.051)]:
            b.tube([end-Z*z+polar(tau*i/24)*r for i in range(25)],.0042,'iron',5)
        for i in range(8):
            d=polar(i*tau/8)
            path=[end+d*r-Z*z for z,r in [(.177,.055),(.237,.086),(.303,.094),(.349,.079),(.383,.048),(.389,.011)]]
            if i==1:path=path[:3]+[path[2]+d*.046-Z*.028]
            b.tube(path,.0042,'iron' if i%3 else 'rust',5)
        b.turn(end,[(-.401,.011),(-.39,.024),(-.377,.012)],'iron',10)
    else:
        # ribbed, scalloped white diffuser on the later fitting
        for i in range(14):
            d=polar(tau*i/14)
            b.tube([end+d*r-Z*z for z,r in [(.209,.061),(.258,.084),(.311,.077),(.354,.056),(.37,.014)]],.0032,'china',5)
        b.turn(end,[(-.369,.012),(-.355,.055),(-.308,.077),(-.259,.085),(-.219,.068),(-.2,.052)],'milk',20)
    rng=random.Random(SEED_POLES+2101+side)
    for j in range(26):
        a=rng.random()*tau
        r=rng.uniform(.151,.226)
        z=-.164-(r-.172)*.913
        q=polar(a); w=Z.cross(q)
        c=end+r*q+z*Z
        width=rng.uniform(.0031,.021)
        dirs=[c+w*.48*width,c+(.91*q-Z)*width,c-w*.61*width,c-(q-Z*.86)*width*.61]
        b.face([b.add(pt+.002*Z) for pt in dirs],'rust' if j%2 else 'milk')


def housing(b,p,h,side,rng):
    """Unlit old spun enamel reflector with a rolled lip and milk glass bulb."""
    z=4.51+.086*side
    d=(X*(1 if not side else -1)+Y*(.34 if not side else .19)).normalized()
    hook=p+Z*z
    length=1.13 if not side else .663
    end=hook+d*length+Z*(.23 if not side else .256)
    # One continuous cold-bent pipe with a tighter curve on the eastern repair.
    def arm(t):
        u=1-t
        return hook+Z*(t**3*(end.z-hook.z))+d*length*(1-u**2.24)+Z*(u*t*(t*1.62+u*.128))
    pipe=[arm(l/20) for l in range(21)]
    b.tube(pipe,.024,'zinc',12)
    b.tube([hook-Z*.248,pipe[8]],.014,'rust',8)
    strap(b,p,h,z,0,'zinc',.063)
    feed=[hook+Z*.246]+[pipe[i]+Z*(.033+.096*(i/18-.5)**2) for i in range(3,18)]+[end]
    b.tube(feed,.0078,'iron',6)
    for i in (5,11,15):
        tangent=(pipe[i+1]-pipe[i-1]).normalized()
        b.tube([pipe[i]-tangent*.016,pipe[i]+tangent*.016],.029,'rust',9)
        b.tube([pipe[i]+Z*.019,pipe[i]+Z*.051],.011,'iron',6)

    b.turn(end,[(-.09,.071),(-.056,.067),(-.046,.071),(-.028,.047),(.045,.038)],'iron',14)
    b.turn(end,[(-.226,.24),(-.219,.243),(-.21,.225),(-.164,.172),(-.139,.122),(-.096,.109),(-.078,.073)],'teal' if side else 'oxide',28,caps=False)
    # A second surface runs inside the shade
    b.tube([end-Z*.228,end-Z*.209,end-Z*.169,end-Z*.143,end-Z*.099],[.237,.215,.169,.117,.103],'china',28,False)
    b.tube([end-Z*.233,end-Z*.225,end-Z*.219],[.238,.247,.244],'rust',28,False)
    b.turn(end,[(-.221,.036),(-.209,.044),(-.153,.047),(-.145,.067)],'brown',14)
    b.turn(end,[(-.359,.009),(-.346,.043),(-.319,.065),(-.287,.066),(-.255,.052),(-.237,.032),(-.208,.029)],'milk',18)
    lamp_details(b,end,side)
    rain=random.Random(SEED_POLES+105+side)
    for r in range(19):
        dew(b,end-.233*Z+.24*polar(rain.uniform(-2.45,2.09)),rain.uniform(.0018,.0043),rain.uniform(1.21,1.73))
    for j in range(13):
        a=rng.random()*tau
        at=end-.222*Z+.243*polar(a)
        b.tube([at,at+.013*polar(a+pi/2)],rng.uniform(.003,.007),'split',5)

def services():
    rng=random.Random(SEED_POLES)
    ends=[]
    for side,(x,y,h) in enumerate(base.POLES):
        p=V((x,y,0))
        b=Batch()
        post(b,p,h,side,rng)
        footing(b,p,h,side)
        ends.append(crossarms(b,p,h,side,rng))
        b.finish('Armature',uv=True)
        b=Batch()
        junctions(b,p,h,side,rng)
        housing(b,p,h,side,rng)
        fuse_heads(b,p,h,side)
        b.finish('Service')
        notices(p,h,side)
    circuits(ends,rng)

# ------ Small printed surfaces ------
# The original artwork lives here as strokes and printing blocks. The image
# buffers are packed on generation so Cycles never needs an external file.
class Print:
    def __init__(self,n,colour=(1,1,1)):
        self.n=n
        self.pix=np.ones((n,n,4),dtype=np.float32)
        self.pix[:,:,:3]=colour
    def line(self,k,r,*points):
        n=self.n
        for a,b in zip(points,points[1:]):
            x0,y0=a; x1,y1=b
            lo=max(0,int((min(x0,x1)-r)*n)); hi=min(n,int((max(x0,x1)+r)*n)+1)
            bottom=max(0,int((min(y0,y1)-r)*n)); top=min(n,int((max(y0,y1)+r)*n)+1)
            if lo>=hi or bottom>=top:continue
            yy,xx=np.ogrid[bottom:top,lo:hi]
            x=xx/n-x0; y=yy/n-y0; dx=x1-x0; dy=y1-y0
            t=np.clip((x*dx+y*dy)/(dx*dx+dy*dy+1e-12),0,1)
            mask=(x-t*dx)**2+(y-t*dy)**2<r*r
            self.pix[bottom:top,lo:hi,:3][mask]=k
    def oval(self,k,x,y,rx,ry,angle):
        n=self.n; r=max(rx,ry)
        lo=max(0,int((x-r)*n)); hi=min(n,int((x+r)*n)+1)
        bottom=max(0,int((y-r)*n)); top=min(n,int((y+r)*n)+1)
        if lo>=hi or bottom>=top:return
        yy,xx=np.ogrid[bottom:top,lo:hi]
        ux=xx/n-x; uy=yy/n-y
        a=cos(angle); b=sin(angle)
        mask=((ux*a+uy*b)/rx)**2+((uy*a-ux*b)/ry)**2<1
        self.pix[bottom:top,lo:hi,:3][mask]=k
    def use(self,material,key=None):
        n=self.n
        img=bpy.data.images.new(PREFIX+(key or material),width=n,height=n,alpha=False)
        img.colorspace_settings.name='Non-Color'
        img.pixels.foreach_set(self.pix.ravel())
        img.update(); img.pack()
        nt=M[material].node_tree
        tex=nt.nodes.new('ShaderNodeTexImage'); tex.image=img
        hs=next(n for n in nt.nodes if n.type=='HUE_SAT')
        nt.links.new(tex.outputs[0],hs.inputs['Color'])
        return img

# Brush paths on a 10 x 10 grid, read from the upper left
GLYPHS={
    '\u62db':'10 18 09|02 32|05 34|40 90 82 73|60 52 43|45 49|45 95 99|48 98',
    '\u5de5':'11 81|51 58|08 98',
    '\u4fee':'30 12 03|23 29|33 37|60 42|52 82 64 45|53 74 95|75 56|86 47|98 69 49',
    '\u8868':'11 81|23 73|05 95|50 55 16|36 39 57|55 78 99|86 77',
    '\u51fa':'50 58|11 14 84 81|06 09 99 96',
    '\u79df':'41 02|04 44|22 29|24 07|25 46|58 51 81 88|54 84|56 86|48 98',
    '\u7406':'01 31|21 27|04 34|08 37|40 45|40 90 95|42 92|45 95|60 69|47 87|39 99',
    '\u53d1':'10 03 93|50 35 09|35 85 77 49|45 67 99|70 81',
    '1':'13 50 59|29 89','2':'02 20 70 91 93 08 09 99',
    '3':'01 20 80 92 64 44 85 97 89 29 08','4':'70 06 96|70 79',
    '5':'90 10 14 54 85 97 79 29 08','6':'80 30 12 07 29 79 97 85 64 34 05',
    '7':'00 90 39','8':'30 70 92 85 35 12 30|24 07 29 79 97 84',
    '9':'94 64 24 02 20 70 92 97 69 19','0':'20 70 92 97 79 29 07 02 20'
}
def lettering(plate,text,xy,size,k,weight=.05):
    x,y=xy; w,h=size
    for ch in text:
        for path in GLYPHS[ch].split('|'):
            pts=[(x+int(t[0])*w/10,y+int(t[1])*h/10) for t in path.split()]
            plate.line(k,weight*min(w,h),*pts)
        x+=w*1.16

def bill_art():
    mat('posters',(.82,.65,.33),.78,thin=.12,bump=.001)
    pl=Print(512)
    rng=random.Random(BILL_SEED)
    # Help wanted, watch repair, for rent and haircuts
    for j,(caption,code) in enumerate([('\u62db\u5de5','31752'),('\u4fee\u8868','5613'),('\u51fa\u79df','27835'),('\u7406\u53d1','6159')]):
        x=.5*(j%2); y=.5*(j//2)
        ground=[(.71,.291,.206),(.747,.638,.42),(.687,.596,.51),(.42,.56,.564)][j]
        ink=(.125,.038,.022) if j in (0,2) else (.051,.043,.052)
        pl.pix[round(y*512):round((y+.5)*512),round(x*512):round((x+.5)*512),:3]=ground
        tint=(.43,.055,.019) if j else ink
        pl.line(tint,.005,(x+.024,y+.023),(x+.476,y+.023),(x+.476,y+.468),(x+.024,y+.468),(x+.024,y+.023))
        lettering(pl,caption,(x+.060,y+.066),(.189,.146),ink,.063)
        pl.line(tint,.005,(x+.047,y+.23),(x+.457,y+.23))
        for i in range(4):
            s=x+.06+.07*(i==0)
            while s<x+.417:
                t=s+rng.uniform(.007,.042)
                pl.line(ink,.005,(s,y+.263+i*.022),(t,y+.263+i*.022+rng.uniform(-.003,.003)))
                s=t+rng.uniform(.005,.019)
        lettering(pl,code,(x+.061,y+.369),(.067,.067),ink,.064)
    # ink skips, unevenly faded stock
    n=np.random.default_rng(BILL_NOISE)
    pl.pix[:,:,:3]*=n.uniform(.74,1.05,(512,512,1))
    pl.use('posters')

def pasted_remains(b,p,h,side,rng):
    # The paper has been scraped with a blade in overlapping swathes. Some
    # islands of starch and older bills persist in the seams of fresher ones.
    for j in range(N_REMNANTS):
        angle=rng.uniform(-1.26,1.57)+.46*(1-side)
        z=rng.choice([1.36,1.69,1.99,2.19,2.81])+rng.uniform(-.19,.17)
        width=rng.uniform(.014,.135)
        hgt=rng.uniform(.016,.104) if j%5 else rng.uniform(.097,.219)
        slant=rng.uniform(-.35,.31)
        if side and z-hgt<1.18:z+=.284
        k=rng.choice(['paper','paper','split','wood','milk','paper','bill','apricot'])
        for i in range(7):
            f=i/6
            q=angle+(f-.5)*width/.12
            edge=[]
            height=rng.uniform(.7,1)
            for one in (1,0):
                ht=z-(1-one)*hgt*height+slant*width*f+rng.uniform(-.009,.006)
                r=pole_radius(h,ht)+.0013+j*.000018
                if i in [0,6] and j%3:r+=rng.uniform(-.0006,.005)
                edge.append(b.add(p+Z*ht+polar(q)*r))
            if i:b.link(prev,edge,k,True,False)
            prev=edge
    # Rusted remains of tacks and old bent nails
    for i in range(N_CLEATS):
        z=rng.uniform(.92 if not side else 1.14,3.71)
        angle=rng.uniform(-1.49,1.54)
        d=polar(angle)
        at=p+Z*z+d*(pole_radius(h,z)-.003)
        end=at+d*rng.uniform(.006,.015)
        b.tube([at,end],.0026,'iron',5)
        b.tube([end,end+d*.0025],rng.uniform(.004,.008),'rust',6)
    # a little flag of torn paper trapped by one old fastener
    z=2.52 if side else 2.362
    cen=p+Z*z+polar(-1.46 if side else 1.91)*(pole_radius(h,z)+.002)
    d=X*(-1 if side else 1)
    b.tube([cen,cen+d*.012],.009,'rust',7)
    paper=Batch()
    for j in range(15):
        u=j/14
        row=[]
        for l in range(6):
            v=l/5
            q=d*(.051*u+.029*sin(pi*u)+.007*sin(17*u+v*3)*u)+Y*((v-.5)*.099-.058*u)
            q.z-=u*.231+.017*sin(3*v+2*u)*u+(.016*rng.random() if j==14 else 0)
            row.append(paper.add(q,(v*.477+.011,.5+u*.467)))
        if j:paper.link(old,row,'posters',True,False)
        old=row
    ob=paper.finish('LooseBill',cen,uv=True)
    # hinge the free scrap around its top, away from the pole
    swing(ob,Y*(-1 if not side else .43)+X*.35,.275 if not side else .155,side*2.33,.317)

def notices(p,h,side):
    """Old bills underneath newer ones. Curl sheets away from the free corner."""
    b=Batch()
    rng=random.Random(SEED_POLES+56*side)
    pole_plate(b,p,h,side)
    pasted_remains(b,p,h,side,random.Random(SEED_POLES+91+side))
    for j in range(N_POLE_BILLS):
        a,z,w,t=[
            (-1.23,1.76,.16,.311),(.58,1.32,.134,.242),(.83,2.26,.231,.207),
            (2.1,1.95,.199,.276),(-.72,2.72,.138,.255),
            (-.34,1.621,.186,.229),(-.014,1.96,.228,.34),(.08,2.86,.133,.21)][j]
        z+=.11*side+rng.uniform(-.094,.08)
        a+=.50 if not side else -.12
        if j==2 and side:a-=.56; z+=.04
        if j==5 and side:a+=.78; z-=.03
        if j==1 and side:a-=1.68
        rotate=rng.uniform(-.286,.223)
        corner=rng.choice([-1,1])
        art=([0,3,1,1,3,2,0,2],[2,1,2,3,3,3,1,0])[side][j]
        def point(u,v,layer=0):
            phi=a+((u-.5)*w-(v-.5)*t*rotate)/pole_radius(h,z)
            height=z+t*(.5-v)-w*(u-.5)*rotate
            curl=max(0,(v-(.40 if j==4 else .60))*2.42)**2*(.52+corner*(u-.5))
            h0=.00085*sin(11*u+6*v)+.00053*cos(24*u-12*v)
            if j in (0,1,2,4,6,7):
                h0+=curl*(.026+.014*sin(u*8))
                height+=curl**2*.011
            return p+Z*height+polar(phi)*(pole_radius(h,height)+.00241+.00069*j+h0+layer)
        for iv in range(12):
            vs=[]
            for iu in range(15):
                u=iu/14; v=iv/11
                if iv==11:
                    v-=rng.uniform(.0,.089)
                    if j%2 and iu in (2,9):v-=.109
                if iu in (0,14):u+=rng.uniform(-.014,.014)
                if (j==4 or j==2) and iv>5 and iu<5:
                    u+=rng.uniform(.0,.06)+max(0,iv-iu-5)*.028
                vs.append(b.add(point(u,v),(.5*(art%2)+u*.5,.5*(art//2)+v*.5)))
            if iv:b.link(old,vs,'posters' if j not in (0,3) else 'paper',True,False)
            old=vs
        for u,v in [(.124,.026),(.843,.039),(.10 if corner==1 else .86,.71)]:
            staple=[point(u+e,v,elev) for e,elev in [(0,-.004),(0,.003),(.086,.003),(.086,-.004)]]
            b.tube(staple,.0014,'zinc' if j>4 else 'rust',5)
    b.finish('FlyPosters',uv=True)

def pole_plate(b,p,h,side):
    a=-.41 if side else .92
    d=polar(a)
    width=.226 if side else .191
    height=.181 if side else .151
    z=3.224 if side else 3.196
    ink=(.831,.773,.578)
    k='Index'+str(side)
    mat(k,(.08,.13,.19),.34,.22,size=28)
    pl=Print(256,(.031,.138,.177) if side else (.074,.121,.069))
    pl.line(ink,.012,(.026,.04),(.971,.04),(.971,.961),(.026,.961),(.026,.04))
    lettering(pl,'14' if side else '13',(.156,.21),(.358,.619),ink,.061)
    pl.line(ink,.009,(.19,.133),(.811,.133))
    pl.use(k)
    def pos(u,v):
        r=pole_radius(h,z)
        t=a+width*(u-.5)/(r+.05)
        return p+Z*(z+height*(.5-v)+(u-.5)*(.017 if side else -.012))+polar(t)*(r+.016)
    for i in range(13):
        u=i/12
        edge=[b.add(pos(u,v),(u,v)) for v in (.0,1)]
        if i:b.link(prev,edge,k,True,False)
        prev=edge
    for v in (.0,1):
        b.tube([pos(i/12,v) for i in range(13)],.0037,'rust',6)
    for u in (.07,.93):
        for v in (.092,.903):
            pt=pos(u,v)
            b.tube([pt-.04*d,pt+.007*d],.007,'zinc',6)
    strap(b,p,h,z-.028,a+1.21,'rust',.027)

# ------ Grandma's peony chintz and the neighbours' washing ------
def chintz():
    pl=Print(768,(.86,.753,.553))
    rng=random.Random(SEED_COTTON)
    red=(.51,.035,.019)
    pink=(.76,.206,.117)
    dark=(.235,.02,.032)
    green=(.031,.143,.107)
    mint=(.226,.364,.182)
    gold=(.798,.446,.091)
    for row in range(4):
        for col in range(3):
            x=.155+col*.293+(.087 if row%2 else .015)
            y=.137+row*.232+.04*(col%2)
            flip=1 if (col+row)%2 else -1
            # little flowering branch
            for sign in (1,-1):
                a=sign*.087
                pl.line(green,.003,(x,y),(x+flip*a*.61,y-a*.75),(x+flip*a,y-a*.92))
                for j in range(4):
                    u=x+flip*a*(.42+j*.18)
                    v=y-a*(.59+j*.149)
                    ang=flip*(.57 if j%2 else 1.7)
                    u+=cos(ang)*.021*sign
                    v+=sin(ang)*.018*sign
                    pl.oval(green,u,v,.032,.012,ang)
                    pl.oval(mint,u+.003,v-.002,.027,.006,ang-.13)
                    pl.line(green,.0014,(u-.02*cos(ang),v-.02*sin(ang)),(u+.021*cos(ang),v+.021*sin(ang)))
                for j in range(5):
                    theta=j*tau/5
                    pl.oval(red if row%2 else green,x+flip*a+.014*cos(theta),y-a+.014*sin(theta),.017,.008,theta)
                pl.oval(gold,x+flip*a,y-a,.007,.007,0)
            # 3 ink blocks per blossom, centres slightly out of register
            for j in range(3):
                for l in range(8-j):
                    a=l*tau/(8-j)+j*.72+rng.uniform(-.14,.14)
                    d=(.045,.026,.014)[j]
                    cx=x+d*cos(a); cy=y+d*sin(a)
                    pl.oval(dark,cx,cy,.029-j*.006,.022-j*.005,a+pi/2)
                    pl.oval((red,pink,red)[j],cx+.002,cy-.004,.028-j*.006,.021-j*.005,a+pi/2)
                    pl.oval((pink,(.87,.524,.25),pink)[j],cx+.009*cos(a),cy+.009*sin(a),.018-j*.004,.005,a+pi/2)
            for j in range(9):
                a=tau*j/9
                pl.oval(gold,x+.011*cos(a),y+.011*sin(a),.006,.003,a)
    for j in (0,1):
        s=1-2*j
        for d,w,k in [(0,.029,red),(.034,.003,dark),(.042,.003,green),(.012,.002,gold)]:
            pl.line(k,w,(0,j+d*s),(1,j+d*s))
            pl.line(k,w,(j+d*s,0),(j+d*s,1))
        for i in range(36):
            t=(i+.5)/36
            pl.oval((.93,.76,.51),j+.017*s,t,.009,.004,.77)
            pl.oval((.93,.76,.51),t,j+.017*s,.009,.004,-.77)
    noise=np.random.default_rng(SEED_COTTON)
    pl.pix[:,:,:3]*=noise.uniform(.82,1.11,(pl.n,pl.n,1))
    pl.use('chintz','PeonyCalico')

def line(t,row=0):
    a,b=map(V,base.LINE_ENDS)
    return slack(a,b,t,(.168,.124,.069)[row])+Y*(0,.365,.419)[row]+Z*(0,.096,.218)[row]

def pulley(b,i):
    a=V(base.LINE_ENDS[i])
    d=X*(1-2*i)
    b.box(a+d*.015+Y*.215+Z*.074,(.032,.545,.129),'rust',edge=.005)
    for j in range(3):
        p=line(i,j)
        axis=Y if j==0 else -Y
        for s in (-1,1):
            b.box(p+.069*d+.033*s*Y,(.142,.012,.083),'zinc' if j==0 else 'iron',edge=.005)
        c=p+.081*d+.009*Z
        b.turn(c,[(-.03,.046),(-.02,.045),(-.012,.033),(.012,.033),(.02,.045),(.03,.044)],'wood',14,axis)
        b.turn(c,[(-.047,.014),(.05,.014)],'zinc',7,axis)
        b.tube([p+Z*.04,p+Z*.052+.086*d,p+.117*d+Z*.027,p+.137*d-.022*Z],.006,'reed',5)
    # crooked bracket, anchors and remains of a knot
    for v in (-1,1):
        b.tube([a+.062*v*Y,a+.062*v*Y+d*.065+Z*.008],.013,'iron',6)
    end=a+.085*d
    b.tube([end,end-Z*.128,end+.028*d-Z*.193,end+.019*d-.228*Z],.006,'reed')
    for j in range(5):
        b.tube([end+Z*(-.097+.011*j)-Y*.019,end+Z*(-.097+.011*j)+Y*.019],.006,'wood',5)

def clip(b,t,row,rng):
    p=line(t,row)
    q=Euler((rng.uniform(-.33,.23),rng.uniform(-.37,.29),rng.uniform(-.19,.57))).to_quaternion()
    if (t,row) in SPARE_PINS:
        q=q@Quaternion(Y,.64*sin(55*t))
    k=rng.choice(['reed','reed','paper','wood','reed','red','teal'])
    for s in (-1,1):
        q1=q@Quaternion(X,-.082*s)
        b.box(p+q@(Z*.026+Y*s*.0073),(.016,.011,.092),k,q1,.002)
    at=p+q@(Z*.016)
    b.tube([at-q@(X*.011),at+q@(X*.011)],.009,'iron',7)

def shape_animation(ob,offsets,signals,step=4):
    """Bake low rank travelling waves. Each weight is real F-curve animation."""
    basis=ob.shape_key_add(name='Rest',from_mix=False)
    ob.data.shape_keys.name=PREFIX+ob.name[5:]+'Wind'
    basepoints=np.empty((len(basis.data),3),np.float32)
    basis.data.foreach_get('co',basepoints.ravel())
    for j,(offset,signal) in enumerate(zip(offsets,signals)):
        key=ob.shape_key_add(name='Draft%02d'%j,from_mix=False)
        key.slider_min=-2
        key.slider_max=2
        key.data.foreach_set('co',np.ascontiguousarray(basepoints+offset,dtype=np.float32).ravel())
        for frame in range(-5,127,step):
            key.value=float(signal(frame))
            key.keyframe_insert(data_path='value',frame=frame)

def washing_wind(ob,points,j,row,a,c,h):
    data=np.array(points)
    u=(data[:,0]-line(a,row).x)/(line(c,row).x-line(a,row).x)
    t=a+u*(c-a)
    z=(1-t)*base.LINE_ENDS[0][2]+t*base.LINE_ENDS[1][2]-4*t*(1-t)*(.168,.124)[row]+.096*row
    v=np.clip((z-data[:,2]-.045)/h,0,1)
    # pressure on the centre precedes the hem. Both components die at the pins
    bend=v**1.39
    breathe=v*(1.65-.78*v)
    phi=1.63*j+row
    amp=(1.04 if j==4 else .76)*h
    travel=3.27*v+u*(c-a)*11+phi
    drift=amp*np.stack([bend*(.277+.033*np.cos(8*u)), -breathe*(.32+.043*np.sin(7*u)), .098*bend**1.5],axis=1)
    wave=amp*np.stack([.038*bend,.093*breathe,.029*bend],axis=1)
    flutter=amp*np.stack([.024*bend,.027*bend,.024*bend],axis=1)
    offsets=[drift]
    signals=[lambda f:gust(f-7*a-1.7*row)+.20*sin(.156*f+phi)+.075*sin(.314*f-phi)]
    for trig in (np.sin,np.cos):
        offsets.extend([wave*trig(travel)[:,None],flutter*trig(3*travel)[:,None]])
        phase=0 if trig==np.cos else -pi/2
        signals.extend([lambda f,p=phase:cos(.217*f+p),lambda f,p=phase:cos(.401*f+p)*(.5+.69*gust(f))])
    if j in (1,4,5,7):
        # Corner twist precedes the next breath and lags a little on release.
        curl=bend**2*np.cos(5.3*u+.28*j)
        offsets.append(amp*np.stack([.051*curl,-.079*curl,.073*curl],axis=1))
        signals.append(lambda f:.77*sin(.203*f+phi)+.43*gust(f-10))
    shape_animation(ob,offsets,signals,3)

def shirt_details(b,P,colour,j):
    # Pinned school shirt with folded collar and the family's indigo
    # jacket with frog closures on a curved placket.
    jacket=j==6
    cloth='indigo' if jacket else 'rice'
    edge='laurel' if jacket else 'paper'
    def panel(a,d,c,e,mat,offset=.006,cols=7,rows=6):
        for y in range(rows+1):
            row=[]
            for x in range(cols+1):
                t=x/cols; f=y/rows
                u=(1-f)*(a[0]*(1-t)+d[0]*t)+f*(c[0]*(1-t)+e[0]*t)
                v=(1-f)*(a[1]*(1-t)+d[1]*t)+f*(c[1]*(1-t)+e[1]*t)
                row.append(b.add(P(u,v)-Y*(offset+.005*sin(pi*t)*sin(pi*f))))
            if y:b.link(last,row,mat,True,False)
            last=row
    for side in (-1,1):
        def uv(u,v):return (.5+side*u,v)
        if not jacket:
            panel(uv(0,.009),uv(.111,.004),uv(.061,.146),uv(.171,.084),cloth,.016)
            path=[P(*uv(.171-.11*i/8,.084+.062*i/8))-.017*Y for i in range(9)]
            b.tube(path,.0026,'paper',5)
            b.tube([P(*uv(.111,.017))-.008*Y,path[0]],.003,'rice',5)
        else:
            panel(uv(.006,.024),uv(.127,.0),uv(.016,.103),uv(.141,.047),cloth,.009)
            path=[P(*uv(.016+.127*i/10,.103-.056*i/10))-.012*Y for i in range(11)]
            b.tube(path,.003,'midnight',5)
    panel((.479,.075),(.522,.075),(.479,.988),(.522,.988),cloth,.004,3,32)
    for u in (.475,.525):
        b.tube([P(u,.10+i*.0331)-.006*Y for i in range(28)],.0025,'midnight' if jacket else 'paper',5)
    for i in range(6):
        v=.151+.139*i
        at=P(.5,v)-.013*Y
        if jacket:
            for sign in (-1,1):
                path=[P(.5+.084*sign*abs(sin(pi*l/8)),v+.011*cos(pi*l/8))-.012*Y for l in range(9)]
                b.tube(path,.0038,'midnight',5)
            b.tube([at-.015*X,at+.012*X],.007,'wood',6)
        elif i!=4:
            b.tube([at+.012*Y,at-.002*Y],.0074,'brown',8)
            b.tube([at-.002*Y,at-.004*Y],.0048,'paper',7)
    for left,top in ([(.272,.56),(.577,.55)] if jacket else [(.576,.26)]):
        size=.158 if jacket else .143
        panel((left,top),(left+size,top),(left,top+.165),(left+size,top+.16),cloth,.005)
        for coords in [[(left,top),(left+size,top)],[(left,top),(left,top+.164),(left+size,top+.16),(left+size,top)]]:
            path=[]
            for (u,v),(x,y) in zip(coords,coords[1:]):
                path.extend([P(u+(x-u)*l/6,v+(y-v)*l/6)-Y*.007 for l in range(6)])
            b.tube(path,.0024,edge,5)
    if jacket:
        panel((.31,.244),(.393,.25),(.307,.317),(.402,.315),'midnight',.006)
    else:
        panel((.23,.735),(.35,.72),(.24,.871),(.36,.852),'paper',.008)

def garment(j,item,rng):
    a,c,h,k,cut=item
    row=int(j>6)
    b=Batch()
    is_shirt=cut=='shirt'
    jacket=j==6
    pins=([.305,.817] if jacket else [.204,.746]) if is_shirt else ([.041,.495,.966] if cut=='sheet' else ([.35] if cut=='sock' else [.082,.916]))
    if j==5:pins=[.138]
    n,m={'shirt':(44,37),'sheet':(82,65),'rag':(22,26),'sock':(13,19)}[cut]
    phase=rng.uniform(-pi,pi)
    lean=rng.uniform(-.055,.063)
    scale=h*(.074 if cut=='sheet' else .067 if j==1 else .048)
    cuff=21 if jacket else 12
    def P(u,v,back=False):
        t=a+(c-a)*u
        p=line(t,row)
        pin=min(abs(u-i) for i in pins)
        p.z-=h*v
        p.z-=h*min(.071,pin*.25)*max(0,1-v*3.75)
        p.z+=h*(.024*sin(7*u+phase)+.013*cos(17*u-2*v)+.009*cos(29*u+phase))*v**2
        p.x+=h*(lean*v+.018*sin(8*v+phase)*v+.012*cos(14*v+4*u)*v)
        p.y-=.002
        # diagonal tension folds from clips, weightier, gathered ridges below
        folds=sin((31 if cut=='sheet' else 18)*u+phase+1.7*v+.76*sin(5*v+u*6))
        folds+=.48*sin(37*u+1.61*sin(7*v+u*4)+phase)+.2*cos(64*u-5*v+.74*sin(13*v+3*u))
        folds+=.125*sin(101*u+8*sin(v*5+.22+u)+phase)
        folds+=.68*sin(18*pin-12*v+phase)*max(0,1-1.3*v)
        folds+=.66*cos(54*pin/(1+3*v)+phase+5*v)*exp(-v*5)
        p.y+=scale*folds*min(1,sqrt(v)+pin*.5)
        p.y-=h*sin(v*2.05)*(.09+.048*sin(6*u+v*4))
        if cut=='sheet':
            p.z-=.029*(1-cos((u-.041)*tau/.459))*(1-v**.36)
            p.x+=v**2*.032*sin(9*u-3*v)
            p.y+=.044*sin(8*v+3*u)*v+.028*exp(-((v-.42-.26*u)/.137)**2)*sin(24*v-9*u)*v
            p.x+=.017*sin(15*u+v)*v
            # Cupped left corner and gathered diagonal from the third clip.
            fold=exp(-((.92-u-.27*v)/.158)**2)
            p.y-=.094*fold*v+.115*sin(3.7*u)*v**1.7
            p.x+=.051*v*v*sin(5.72*u+v)
            p.z-=.076*exp(-((u-1.)/.105)**2)*v**3
            p.z+=v**3*(.087*fold+.066*cos(6*u+1.1)-.042+.034*sin(18*u+3*v))
            p.z-=.039*exp(-((u-.258)/.106)**2)*(1-v)**2
            p.z+=.073*exp(-((u-.042)/.099)**2)*v**6
            p.y+=.074*sin(7*u-1.5)*v**6
        elif cut=='rag':
            p.z+=.058*h*(u-.31)*v+.031*h*v*sin(8*u+phase)
            if j==5:
                p.z-=.101*max(0,u-.138)
                p.x-=.069*max(0,u-.138)*v
                p.y+=.036*sin(11*u-2.4*v)*v
        if j==1:
            p.z-=.073*(u-.35)*v+.016*sin(11*u-3.6*v)*v*v
            p.y+=.031*sin(4*v-5*u)*v
        if is_shirt:
            s=1 if u>.5 else -1
            # Fabric near each shoulder falls onto itself. Don't mirror sleeves.
            shoulder=max(0,pins[0]-u,u-pins[1])
            drop=(.15 if jacket else .105)*sin(min(1,shoulder*4.1)*pi*.52)
            p.z-=h*drop*(1-.245*sin(5*v))*(1.2 if s<0 else .77)
            p.z-=h*max(0,.123-abs(u-.5))*max(0,1-6*v)*(.21 if jacket or back else .607)
            p.z-=h*v*.086*(u-.47)*s if jacket else v*.017*sin(9*u+1)
            p.y+=h*shoulder*.31*sin(3*v+s)*s
            p.y+=h*.017*sin(30*v+18*u+phase)*(.21+exp(-((v-.68+.252*u)/.18)**2))
            p.x+=h*shoulder*(.221*s*v+.186*sin(6*v+phase)*v)
            p.x-=h*(.038 if jacket else .024)*s*exp(-((abs(u-.5)-.308)/.115)**2)*sin(4*v)*v
            if back:p.y+=.019+.031*sin(pi*u)**2+.013*sin(v*5+2*u)
        if cut=='sock':
            p.x-=max(0,v-.58)*h*.59
            p.z+=.068*h*max(0,v-.76)*abs(u-.5)*8
            p.x+=h*(.113-.18*v)*sin(pi*v)*(u-.5)
        return p
    for back in range(2 if is_shirt else 1):
        grid=[[b.add(P(i/n,l/m,back),(i/n,l/m)) if not is_shirt or (l<=cuff or 8<=i<=36) else None for i in range(n+1)] for l in range(m+1)]
        for l in range(m):
            for i in range(n):
                sleeve=i<8 or i>=36
                if is_shirt and l>=cuff and sleeve:continue
                material=k
                if is_shirt and sleeve and l in (cuff-3,cuff-1):material='midnight' if jacket else 'indigo'
                elif jacket and l in (34,36):material='midnight'
                elif cut=='rag' and (l in (3,22,24) or i in (1,n-2)):material='rice' if k!='rice' else 'tobacco'
                elif cut=='sock' and (l in (2,4) or l>16):material='rust' if j==2 else 'paper'
                f=[grid[l][i],grid[l][i+1],grid[l+1][i+1],grid[l+1][i]]
                b.face(f if back else f[::-1],material,True)
        if is_shirt and not back:first=grid
    if is_shirt:
        for l in range(m):
            for i in ([0,n] if l<cuff else [8,36]):
                b.face((first[l][i],grid[l][i],grid[l+1][i],first[l+1][i]),k,True)
        for i in range(n):
            if not 17<i<26:b.face((first[0][i],first[0][i+1],grid[0][i+1],grid[0][i]),k,True)
        shirt_details(b,P,k,j)
        for side in (0,36):
            for back in (True,False):
                b.tube([P((side+d)/44,cuff/m,back) for d in range(9)],.0048,k,6)
    # rolled bottom seams and loose warp threads
    lo=.183 if is_shirt else .0
    seam=[P(lo+(1-2*lo)*i/n,1) for i in range(n+1)]
    b.tube(seam,.0037,k if cut!='sheet' else 'red',5)
    if cut in ('rag','sheet','shirt'):
        for l in range(20):
            pos=rng.choice(seam)
            delta=rng.uniform(-.007,.007)*X
            b.tube([pos,pos+delta-Z*.008,pos+delta*.62-Z*rng.uniform(.01,.031)],.00125,'paper' if cut=='sheet' else k,4)
    if cut=='sheet':darn(b,P)
    if j in (1,4,5,6,7,8):tatters(b,seam,j)
    o=b.finish('Wash_'+cut,uv=cut=='sheet')
    mask=o.data.attributes.new(PREFIX+'Soaked','FLOAT','POINT')
    data=np.array(b.v)
    along=(data[:,0]-base.LINE_ENDS[0][0])/(base.LINE_ENDS[1][0]-base.LINE_ENDS[0][0])
    drop=(5.74+.32*along+.096*row-4*(.124 if row else .168)*along*(1-along)-data[:,2])/h
    w=drop+.046*np.sin(along*124+j)+.019*np.cos(along*276)
    mask.data.foreach_set('value',np.clip((w-.773)*4.21,0,1).astype(np.float32))
    washing_wind(o,b.v,j,row,a,c,h)
    return [(a+(c-a)*pin,row) for pin in pins]

def damp_linen():
    # A vertex mask follows the linen. Water gathers first in the low
    # folds, changing the nap, dye and translucency right down to the hem.
    for k in ('rice','indigo','paper','tobacco','apricot','chintz','midnight'):
        m=M[k]
        nt=m.node_tree
        sh=craft.principled(m)
        att=nt.nodes.new('ShaderNodeAttribute')
        att.attribute_name=PREFIX+'Soaked'
        a=att.outputs['Fac']
        d=craft._math(nt,'SUBTRACT',1,craft._math(nt,'MULTIPLY',a,.49))
        orig=sh.inputs['Base Color'].links[0].from_socket
        shade=nt.nodes.new('ShaderNodeVectorMath')
        shade.operation='SCALE'
        nt.links.new(d,shade.inputs['Scale'])
        nt.links.new(orig,shade.inputs[0])
        nt.links.new(shade.outputs[0],sh.inputs['Base Color'])
        tr=next(x for x in nt.nodes if x.type=='BSDF_TRANSLUCENT')
        nt.links.new(shade.outputs[0],tr.inputs[0])
        rough=sh.inputs['Roughness']
        nt.links.new(craft._math(nt,'SUBTRACT',rough.links[0].from_socket,craft._math(nt,'MULTIPLY',a,.271)),rough)

def darn(b,P):
    # A coverlet patched from an old check shirt with uneven blanket stitches.
    def at(x,y):
        return P(.705+.157*x-.015*y,.688+.139*y+.019*x)-Y*(.012+.002*sin(7*x))
    for j in range(13):
        row=[b.add(at(l/13,j/12)) for l in range(14)]
        if j:
            for l in range(13):
                k='indigo' if j%5==2 and l%6==1 else 'apricot' if j in (4,10) else 'paper' if (j%5==2 or l%6==1) else 'rice'
                b.face((prev[l],prev[l+1],row[l+1],row[l]),k,True)
        prev=row
    for side in (0,1):
        for j in range(9):
            for u,v in ((side,j/9),(j/9,side)):
                p=at(u,v)-Y*.003
                b.tube([p-.004*X+.002*Z,p+.003*X-.005*Z],.00186,'tobacco',3,False)

def tatters(b,edge,j):
    rng=random.Random(1250+j)
    start={1:.815,4:.185,5:.51,6:.26,7:.81,8:.33}.get(j,.6)
    for i in range(10 if j==4 else 5):
        a=rng.uniform(-.107,.096)
        pt=edge[round((start+a)*(len(edge)-1))]
        length=rng.uniform(.023,.089 if j==4 else .058)
        k=rng.choice(['tobacco','rice','apricot']) if j==4 else rng.choice([WASH[j][3],'paper'])
        width=.0054 if i==3 else .0025
        for l in range(8):
            t=l/7
            p=pt+length*V((.48*t+.071*sin(8*t),.223*sin(7*t)*t,-t))
            w=width*polar(6*t+i)*(1-.63*t)
            row=[b.add(p+w),b.add(p-w)]
            if l:b.link(prev,row,k,True,False)
            prev=row

def hooks():
    # Remnants of a twisted wire hanger on the return line.
    p=line(.376,2)
    b=Batch()
    path=[.034*V((sin(2.3-.29*i),.21,cos(2.3-.29*i))) for i in range(18)]
    path+=[-Z*.081,-X*.195-Z*.179,-X*.198-Z*.192,-X*.179-Z*.201,X*.155-Z*.197,
           X*.182-Z*.19,X*.175-Z*.178,X*.007-Z*.086,-X*.006-Z*.061]
    b.tube(path,.0042,'oxide',5)
    b.tube([path[16],-.048*Z],.0038,'iron',4)
    for t in (-.013,.0,.013):
        b.tube([X*t+Y*.006-Z*.011,X*t+Y*.006+Z*.036],.0048,'rust',4)
    o=b.finish('BentHook',p)
    swing(o,V((.65,-.26,1)),.23,4.2,.138,6)

def washing():
    chintz()
    damp_linen()
    hooks()
    rng=random.Random(SEED_COTTON)
    b=Batch()
    for row in range(3):
        b.tube([line(i/60,row) for i in range(61)],.0055 if row<2 else .0038,'reed' if row==0 else 'paper',6)
    for i in range(2):pulley(b,i)
    pegs=[]
    for j,item in enumerate(WASH):pegs+=garment(j,item,rng)
    pegs.extend(SPARE_PINS)
    for t,row in pegs:clip(b,t,row,rng)
    b.finish('LinesAndPins')

# ------ Bougainvillea ------
GREENS=('leaf','sap','olive','ivy','laurel','yellow')
PINKS=('rose','carmine','blush')
def venation(keys,petal=False):
    """Translucent lamina, one raised midrib, arced paired veins, forked veinlets."""
    n=256
    v,u=np.mgrid[0:n,0:n]/(n-1)
    w=np.abs(u-.5)*2
    phase=v-(.072 if petal else .055)*w*(2.0-w)-.063*w*w-.039*(u>.5)
    macro=np.mod(phase*(6 if petal else 8),1)
    f=np.minimum(macro,1-macro)
    veins=np.clip(1-f*24,0,1)*(1-.76*w)
    minor=np.mod(w*16-6*macro,1)
    forks=np.clip(1-10*np.minimum(minor,1-minor),0,1)*(1-.66*w)
    ridge=np.clip(1-w*(14+17*v),0,1)*.83
    fleck=np.random.default_rng(SEED_VEINS).uniform(0,.075,(n,n))
    if petal:
        mask=np.clip(.39*veins+.145*forks+.62*ridge+fleck+.13*w**4,0,.82)
    else:
        mask=np.clip(.19*veins+.057*forks+.54*ridge+fleck,0,.82)
    img=bpy.data.images.new(PREFIX+('Phloem' if not petal else 'Papery'),width=n,height=n,alpha=False)
    img.colorspace_settings.name='Non-Color'
    a=np.ones((n,n,4),np.float32)
    a[:,:,:3]=mask[:,:,None]
    img.pixels.foreach_set(a.ravel())
    img.update(); img.pack()
    for key in keys:
        matl=M[key]
        nt=matl.node_tree
        p=craft.principled(matl)
        hs=next(x for x in nt.nodes if x.type=='HUE_SAT')
        tex=nt.nodes.new('ShaderNodeTexImage'); tex.image=img
        mix=craft._mix_color(nt,tex.outputs[0],hs.inputs['Color'].links[0].from_socket,
                        (.94,.28,.35) if petal else (.515,.468,.133))
        # Bands traverse the leaf from left to right, hence the polygon normals
        # point away from the adaxial (glossy) face. The underside is paler.
        top=nt.nodes.new('ShaderNodeNewGeometry').outputs['Backfacing']
        underside=craft._mix_color(nt,.16 if petal else .267,mix,
                          (.968,.242,.345) if petal else (.273,.392,.16))
        sided=craft._mix_color(nt,top,underside,mix)
        nt.links.new(sided,hs.inputs['Color'])
        # Broken wet film above, small veins below
        ns=craft._noise(nt,73,3,seed=32).outputs[0]
        damp=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',ns,.331),2.48,clamp=True)
        glaze=craft._math(nt,'MULTIPLY',damp,craft._math(nt,'ADD',top,.34))
        nt.links.new(craft._math(nt,'MULTIPLY',glaze,.201 if petal else .474),p.inputs['Coat Weight'])
        p.inputs['Coat Roughness'].default_value=.247 if petal else .153
        b=nt.nodes.new('ShaderNodeBump')
        b.inputs['Distance'].default_value=.00033
        b.inputs['Strength'].default_value=.37
        nt.links.new(tex.outputs[0],b.inputs['Height'])
        nt.links.new(p.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
        nt.links.new(b.outputs[0],p.inputs['Normal'])

def lamina(b,basepoint,axis,across,length,width,k,rng,petal=False,bite=False):
    """Off-axis point, pleat, twist and a cupped tip; one surface, two-sided."""
    normal=axis.cross(across).normalized()
    curve=rng.uniform(-.244,.128) if not petal else rng.uniform(-.082,.237)
    twist=rng.uniform(-.87,.87)
    fold=rng.uniform(.18,.57)
    skew=rng.uniform(-.139,.139)
    defect=rng.randint(2,5); side=rng.choice([-1,1])
    if petal:
        profile=[(.0,.09),(.118,.63),(.29,1),(.485,.86),(.77,.464),(.995,.009)]
        section=[-1,0,1]
    else:
        profile=[(.0,.039),(.125,.722),(.29,1),(.494,.954),(.67,.683),(.865,.313),(1,.008)]
        section=[-1,0,1]
    for j,(v,w) in enumerate(profile):
        c=basepoint+axis*length*v+normal*(length*curve*v*v)+across*(length*skew*v*v)
        dx=across*cos(v*twist)+normal*sin(v*twist)
        dz=axis.cross(dx)
        ring=[]
        for u in section:
            d=u*width*w
            if u:
                d*=rng.uniform(.91,1.095)
                if bite and j==defect and u==side:d*=rng.uniform(.25,.53)
            pos=c+d*dx+dz*(abs(d)*fold+width*w*u*rng.uniform(-.106,.106))
            ring.append(b.add(pos,((u+1)*.5,v)))
        if j:b.link(prev,ring,k,True,False)
        prev=ring
    return c

def floret(b,p,forward,rng,dry=False):
    """Three broad pink bracts, each with its own little tubular true flower."""
    d=forward.normalized()
    a=d.orthogonal().normalized()
    cross=d.cross(a)
    rot=rng.uniform(0,tau)
    scale=rng.uniform(.81,1.26)*(.74 if dry else 1)
    k='spent' if dry else rng.choice(('rose','rose','blush','blush','carmine'))
    for j in range(3):
        angle=j*tau/3+rot+rng.uniform(-.16,.16)
        u=a*cos(angle)+cross*sin(angle)
        axis=(u*rng.uniform(.51,1.0)+d*rng.uniform(.25,1.2)).normalized()
        width=rng.uniform(.014,.022)*scale
        tip=lamina(b,p,axis,d.cross(u),rng.uniform(.036,.054)*scale,width,k if dry or rng.random()>.24 else rng.choice(PINKS),rng,True)
        dist=rng.uniform(.015,.022)*scale
        stalk=(d+.38*u).normalized()
        end=p+dist*stalk
        b.tube([p,end],[.0013,.0022],'spent' if dry else 'pollen',3,False)
        if not dry:
            b.tube([end-.002*stalk,end+.001*stalk],[.0021,.0048],'pollen',3,False)

def shoot_variant(j):
    """A small axillary shoot. Mesh plus two modes of leaf flex are reused."""
    rng=random.Random(SEED_VINE+11*j)
    b=Batch()
    shifts=[[],[]]
    def still():
        for data in shifts:data.extend([(0,0,0)]*(len(b.v)-len(data)))
    def flex(first,at,axis,gain):
        phi=rng.random()*tau
        for pos in b.v[first:]:
            # petioles are pinned; leaves roll and lift through different phases
            d=V(pos)-at
            v=axis.cross(d)*gain
            shifts[0].append(tuple(v*sin(phi)))
            shifts[1].append(tuple(v*cos(phi)))
    height=rng.uniform(.255,.38)
    curve=V((rng.uniform(-.094,.091),rng.uniform(-.067,.083),0))
    def stem(t):
        return Z*(t*height)+curve*t*t+X*(.012*sin(8*t)*t)+Y*(.009*sin(5*t)*t)
    n=N_LEAVES
    b.tube([stem(i/n) for i in range(n+1)],[.0032-.002*i/n for i in range(n+1)],'stem' if j%3 else 'hazel',4)
    still()
    alpha=rng.random()*tau
    for i in range(n):
        t=(i+1)/n
        alpha+=rng.uniform(2.11,2.66)
        radial=polar(alpha)
        out=Z.cross(radial)
        pitch=rng.uniform(-.72,.52)+t*.48
        d=(radial+Z*pitch).normalized()
        basepoint=stem(t)
        root=basepoint+.021*d
        first=len(b.v)
        b.tube([basepoint,root],[.0016,.0011],'stem',3,False)
        length=rng.uniform(.069,.117)*(1-.31*t*t)
        col=rng.choice(('ivy','leaf','leaf','laurel','olive') if t<.7 else ('leaf','olive','sap','laurel'))
        if j%4==0 and i%5==1:col='yellow'
        lamina(b,root,d,Quaternion(d,rng.uniform(-.69,.69))@out,length,length*rng.uniform(.21,.337),col,rng,bite=i==j%n or rng.random()<.064)
        flex(first,basepoint,out,rng.uniform(.14,.48))
    # old and new heads in racemes with occasional bare shoots
    heads=FLOWERS_PER_VARIANT[j%len(FLOWERS_PER_VARIANT)]
    for i in range(heads+(1 if j%3==1 else 0)):
        dry=i==heads
        at=stem((n-2*i)/n)
        direction=(polar(i*2.396+alpha)+Z*(1.2 if not i else rng.uniform(-.25,1.28))).normalized()
        tip=at+direction*(.041 if i else .029)
        first=len(b.v)
        b.tube([at,tip],[.0018,.0011],'stem',5,False)
        floret(b,tip,direction,rng,dry)
        flex(first,at,direction.cross(Z),.26)
    temp=b.finish('SpurMaster',uv=True)
    speed=.26+.117*rng.random()
    shape_animation(temp,shifts,[lambda f:sin(speed*f+j)*(.47+.72*gust(f-j%7)),lambda f:cos(speed*f+j)*(.47+.72*gust(f-j%7))],4)
    data=temp.data
    bpy.data.objects.remove(temp,do_unlink=True)
    return data

# The old limbs were trained out along the balcony, then over a bamboo
# lattice. Secondary canes continue into space. Fixed control points keep
# the centre airy and lead the lowest flowers out above the leak.
LEADERS=[
    # four uneven knuckles on each woody rail, then the tips of five canes
    ([(2.28,-1.24,3.49),(2.05,-1.88,3.61),(1.84,-2.48,3.66),(1.43,-3.09,3.64)],
     [(2.36,-2.22,3.72),(1.45,-2.77,3.94),(1.05,-3.14,3.61),(1.48,-3.48,3.61),(1.17,-3.47,3.63)]),
    ([(2.20,-1.22,3.51),(1.90,-1.51,3.69),(1.50,-1.76,3.75),(1.12,-2.36,3.78)],
     [(1.29,-1.35,3.68),(.82,-1.86,3.95),(.84,-2.24,3.70),(.72,-2.67,3.90),(.84,-3.01,3.79)]),
    ([(2.33,-1.20,3.51),(2.45,-1.61,3.83),(2.27,-2.14,3.73),(2.39,-2.73,3.78)],
     [(2.47,-1.62,4.11),(2.49,-2.28,4.16),(2.05,-2.74,4.06),(2.48,-3.17,3.71),(2.18,-3.42,3.81)]),
    ([(2.26,-1.18,3.54),(2.05,-1.36,3.81),(1.83,-1.77,4.02),(1.52,-2.12,4.07)],
     [(1.71,-1.39,4.15),(1.71,-1.95,4.22),(1.50,-2.52,4.18),(1.16,-2.12,4.03),(1.05,-2.65,3.98)]),
    ([(2.34,-1.35,3.52),(2.27,-2.04,3.72),(2.02,-2.63,3.86),(1.96,-3.01,3.74)],
     [(2.03,-2.11,3.78),(1.77,-2.68,4.06),(1.78,-3.14,3.95),(1.94,-3.38,3.7),(1.62,-3.43,3.74)]),
    ([(2.09,-1.26,3.46),(1.74,-1.46,3.58),(1.35,-1.68,3.61),(1.08,-1.84,3.55)],
     [(1.50,-1.44,3.62),(1.12,-1.75,3.75),(.8,-1.43,3.63),(.71,-2.06,3.61),(.67,-2.48,3.63)])]

def crooked(points,rng,steps=4,amount=.022):
    path=[]
    for p,q in zip(points,points[1:]):
        path.append(p)
        for j in range(1,steps):
            u=j/steps
            path.append(p.lerp(q,u)+amount*V(tuple(rng.uniform(-1,1) for i in range(3))))
    return path+[points[-1]]

def tendril(b,origin,d,rng):
    w=d.orthogonal().normalized()
    v=d.cross(w)
    points=[]
    for j in range(27):
        u=j/26
        a=1.37*u+u*u*10
        points.append(origin+d*.163*(1-(1-u)**2)+.025*(w*sin(a)+v*(1-cos(a)))*u)
    b.tube(points,[.0028-.0022*i/26 for i in range(27)],'stem',4)

def spray_motion(o,q,axis,amp,dly,rng):
    o.rotation_mode='QUATERNION'
    speed=rng.uniform(.173,.255)
    phase=rng.random()*tau
    for f in range(-3,127,4):
        angle=amp*(gust(f-dly)+.29*sin(f*speed+phase)+.18*cos(f*.409+phase))
        o.rotation_quaternion=Quaternion(axis,angle)@q
        o.keyframe_insert(data_path='rotation_quaternion',frame=f)

def aim_shoot(position,direction,extent):
    """Turn free growth parallel to the edge near the crown envelope."""
    d=direction.normalized()
    for j in range(3):
        lo=base.VINE_BOX[0][j]+(.174,.167,.139)[j]
        hi=base.VINE_BOX[1][j]-(.208,.147,.147)[j]
        d[j]=min(max(d[j],(lo-position[j])/extent),(hi-position[j])/extent)
    return d.normalized()

def branch(index,at,tip,variants,rng):
    b=Batch()
    end=tip-at
    phase=rng.random()*tau
    mid=end*.53+V((rng.uniform(-.073,.073),rng.uniform(-.042,.05),rng.uniform(-.052,.131)))
    pts=crooked([O,mid,end],rng,6,.025)
    b.tube(pts,[.0105-.007*i/12 for i in range(13)],'hazel' if index%3 else 'bark',7)
    for i in (2,7):
        origin=pts[i]
        d=(polar(index+i)+Z*rng.uniform(-.51,.6)).normalized()
        e=origin+d*rng.uniform(.074,.165)
        b.tube([origin,origin.lerp(e,.47)+Z*.028,e],[.0048,.0027,.001],'split',5)
        b.tube([e,e+Z*.018-X*.014],[.0024,.0006],'hazel',4)
    if index%4!=3:tendril(b,pts[-2],aim_shoot(at+pts[-2],end+Z*.044,.18),rng)
    o=b.finish('Whip',at)
    wind=V((1,-.29,.115))
    axis=end.cross(wind).normalized()
    delay=(tip.x-.51)*2+(-tip.y-1)
    swing(o,axis,min(.19,.078/end.length),phase,.158+rng.random()*.03,delay)
    for j in range(SPRAYS_PER_BRANCH):
        local=pts[3+2*j+int(j==4)]
        pos=local+at
        heading=polar(j*2.34+phase)+end.normalized()*.69
        heading.z+=rng.uniform(-.74,1.08)
        if index in (3,4) and j>2:heading=V((-.18,-.83,-.48))
        heading=aim_shoot(pos,heading,.385)
        q=heading.to_track_quat('Z','Y')@Quaternion(Z,rng.uniform(0,tau))
        variety=rng.randrange(N_VARIANTS)
        if index in (2,3,4,8,9,10,11,14,16,18,23,24,28,29) and j>1:
            variety=rng.choice([8,9,10,11,21,22,23])
        if j==0:variety=index%N_VARIANTS
        shoot=obj('Bouquet',variants[variety],local,o)
        shoot.scale=(rng.uniform(.8,1.12)*(.85 if index*SPRAYS_PER_BRANCH+j in SHORT_SHOOTS else 1),)*3
        axis2=heading.cross(wind+Z*.1).normalized()
        spray_motion(shoot,q,axis2,rng.uniform(.127,.296),delay+2,rng)

def trailing_head(index,origin,end):
    """Cascading panicles. The lowest one hangs directly over the drip seam."""
    rng=random.Random(SEED_VINE+1343+index)
    b=Batch()
    dest=end-origin
    # Fresh green leaders whip down after growing beyond the supporting lattice.
    arc=Z*rng.uniform(.082,.14)+X*rng.uniform(-.058,.037)
    def stem(t):
        return dest*t+arc*sin(pi*t)+V((.017*sin(9*t),.012*sin(11*t),.008*sin(17*t)))
    b.tube([stem(i/24) for i in range(25)],[.006-.004*i/24 for i in range(25)],'stem' if index%2 else 'hazel',7)
    for j in range(TRAILING_LEAVES):
        t=(j+1)/(TRAILING_LEAVES+1)
        angle=2.31*j+index*1.75
        d=polar(angle)+Z*(.41-.523*t)
        d.normalize()
        basepoint=stem(t); petiole=basepoint+.016*d
        b.tube([basepoint,petiole],[.0021,.0012],'stem',5)
        k=rng.choice(['leaf','olive','laurel','sap'])
        tip=lamina(b,petiole,d,Z.cross(d).normalized(),.091-.029*t,.027-.011*t,k,rng,bite=j%4==2)
        if j%4==1:dew(b,tip,.0038,1.41)
    for j in range(TRAILING_FLOWERS):
        t=(6+j)/(5+TRAILING_FLOWERS)
        at=stem(t)
        a=2.467*j+index
        d=(polar(a)+Z*(.32-.786*t)).normalized()
        tip=at+d*rng.uniform(.028,.055)
        b.tube([at,tip],[.0018,.0011],'stem',5,False)
        floret(b,tip,d,rng,dry=j==2)
    # Localized spring action past the last joint. In-plane wave and
    # torsion have separate keyed weights; the very first node stays fixed.
    o=b.finish('TrailingHead',origin,uv=True)
    pts=np.array(b.v)
    t=np.clip(pts@np.array(dest)/dest.length_squared,0,1)
    phase=3.01*index
    wave=(np.sin(t*4.6+phase)*t)[:,None]
    amplitude=(.102 if index!=1 else .077)
    off1=(t**1.7)[:,None]*[amplitude,-.019,.029]
    off2=wave*[.029,-.026,.026]
    off3=(np.cos(t*4.6+phase)*t)[:,None]*[.033,.021,.017]
    shape_animation(o,[off1,off2,off3],[lambda f:gust(f-3-index)+.24*sin(.199*f+phase),
        lambda f:sin(.266*f+phase),lambda f:cos(.266*f+phase)])

def trailing():
    # Coordinates start at the end or a knuckle of one of the fixed old canes.
    for i,(rail,knot,xyz) in enumerate([
       (0,-1,(base.LEAK[0]-.075,base.LEAK[1]+.052,3.484)),
       (0,-1,(1.01,-3.459,3.509)),
       (1,-1,(.59,-2.804,3.63)),
       (4,-1,(2.092,-3.507,3.673)),
       (2,-1,(2.552,-3.189,3.721)),
       (3,-1,(1.265,-2.619,4.189))
    ]):
        trailing_head(i,V(LEADERS[rail][0][knot]),V(xyz))

def canopy(start):
    rng=random.Random(SEED_VINE)
    variants=[shoot_variant(i) for i in range(N_VARIANTS)]
    b=Batch()
    for i,(rail,canes) in enumerate(LEADERS):
        path=crooked([start]+list(map(V,rail)),rng)
        b.tube(path,[.0189-.011*(l/16) for l in range(17)],'bark' if i%2 else 'hazel',10)
        for j,p in enumerate(canes):
            branch(i*BRANCHES_PER_LEADER+j,path[(5,8,11,14,16)[j]],V(p),variants,rng)
    b.finish('Crown')

# ------ The rooted trunk beside the counter ------
# A split cane, naturally fluted bark, knotted scars of drastic pruning.
# The stay slopes very slightly to the back, inside the 14 cm survey slot.
SCARS=[(.32,-.61,.016,.073),(.61,.88,.012,.056),(.955,-.19,.022,.125),(1.26,.33,.014,.075),
       (1.488,-.63,.015,.072),(1.69,.183,.021,.111),(1.91,.59,.013,.058),
       (2.32,-.29,.019,.096),(2.66,.49,.014,.076),(2.78,-.32,.011,.072)]
KNOT_ANGLES=(.165,-.36,.178,-.211,.375,-.26,-.099)
BANDS=[(.411,'reed',4),(.886,'iron',3),(1.195,'red',3),(1.807,'reed',5),
       (2.173,'iron',3),(2.219,'teal',4),(2.71,'reed',3)]

def bark_materials():
    # Texture space is in metres throughout, so fissures don't scale with mesh bounds.
    for j,key in enumerate(('bark','hazel','wood','concrete','reed')):
        m=M[key]
        p=craft.principled(m)
        nt=m.node_tree
        vec=nt.nodes.new('ShaderNodeMapping')
        tc=nt.nodes.new('ShaderNodeTexCoord')
        nt.links.new(tc.outputs['Object'],vec.inputs['Vector'])
        vec.inputs['Scale'].default_value=(1.0,1.0,.118 if j!=3 else .406)
        grain=craft._noise(nt,(62,90,53,42,175)[j],5,seed=j+1,coords=vec.outputs[0],rough=.624)
        grain.inputs['Distortion'].default_value=.46 if j in (0,1) else .145
        ramp=nt.nodes.new('ShaderNodeValToRGB')
        nt.links.new(grain.outputs['Fac'],ramp.inputs[0])
        # whitish, corky old wood, burnished bamboo, blackened split fir
        low,mid,high=[
         ((.044,.024,.014),(.216,.102,.055),(.476,.353,.202)),
         ((.071,.025,.009),(.273,.147,.087),(.594,.402,.172)),
         ((.037,.021,.013),(.137,.067,.025),(.36,.168,.083)),
         ((.214,.205,.18),(.296,.275,.249),(.36,.337,.305)),
         ((.153,.04,.014),(.423,.23,.071),(.748,.485,.182))
        ][j]
        el=ramp.color_ramp.elements
        el[0].position=.358; el[0].color=(*low,1)
        el[1].position=.625; el[1].color=(*high,1)
        el.new(.48).color=(*mid,1)
        source=ramp.outputs[0]
        if j!=4:
            islands=craft._noise(nt,13+3*j,6,seed=j+4,rough=.725)
            mask=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',islands.outputs[0],.632 if j==3 else .574),18,clamp=True)
            source=craft._mix_color(nt,mask,source,(.374,.391,.259) if j<2 else (.068,.073,.048))
            mildew=craft._noise(nt,4.17,6,seed=j+19,rough=.728)
            damp=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',mildew.outputs[0],.577 if j==3 else .523),5.1,clamp=True)
            source=craft._mix_color(nt,damp,source,(.081,.089,.016) if j<2 else (.067,.052,.032))
        hs=next(x for x in nt.nodes if x.type=='HUE_SAT')
        nt.links.new(source,hs.inputs['Color'])
        bump=nt.nodes.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value=.004 if j<4 else .001
        bump.inputs['Strength'].default_value=.656
        nt.links.new(ramp.outputs[0],bump.inputs['Height'])
        nt.links.new(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
        nt.links.new(bump.outputs[0],p.inputs['Normal'])

def core(z):
    a=V(base.VINE_ROOT)
    s=z-base.WALK_Z
    x=a.x+.008+.009*sin(s*5)+.004*sin(s*13.1)-.008*exp(-s*13)
    return V((x,a.y+.017*sin(s*4.4)-.008*sin(s*11)-.071*(z/3)**5,z))
def radius(z):
    return .039-.0032*z+.014*exp(-(z-base.WALK_Z)*9)+.002*sin(z*21)+.0014*cos(z*31)
def surface(z,a):
    theta=a+z*1.92+.22*sin(3.4*z)
    groove=.0029*cos(5*theta)+.0016*sin(8*theta)+.0019*sin(13*theta)
    return core(z)+(radius(z)+groove)*polar(a)
def fluted(b,rng):
    for i in range(180):
        z=base.WALK_Z+(2.947-base.WALK_Z)*i/179
        ring=[]
        for l in range(32):
            a=tau*l/32-z*1.92-.22*sin(3.4*z)
            offset=rng.uniform(-.0038,.0038) if i else 0.
            ring.append(b.add(surface(z+offset,a)+polar(a)*rng.uniform(-.0011,.0011)))
        if i:b.link(prev,ring,'bark')
        else:b.face(reversed(ring),'split')
        prev=ring
    b.face(prev,'bark')
    # continuous bent knee under the eaves
    a=V(base.VINE_BEND)
    finish=V(a); finish.z=base.VINE_Z
    knee=[core(2.909),core(2.943),core(2.977)-.018*Y,core(3.04)-.065*Y,
          a+.249*Y-.098*Z,a+.131*Y-.061*Z,a+.063*Y-.046*Z,a,a+.055*Z,finish]
    b.tube(knee,[.028,.031,.037,.032,.029,.034,.032,.039,.035,.033],'bark',19)
    for i in range(2):
        # Secondaries spiral up and disappear back into the parent
        path=[]; rr=[]
        for l in range(118):
            z=base.WALK_Z+l*(2.963-base.WALK_Z)/117
            s=z*4.61+.38*sin(z*11.13)+i*pi
            path.append(surface(z,s)-polar(s)*(.002+.0055*sin(12*z+1.5*i)))
            rr.append((.012-.0013*z+.003*cos(5.3*z))*(1 if not i else .71))
        path+= [t+X*(.025 if i else -.025) for t in knee[2:]]
        rr+=[.011]*8
        b.tube(path,rr,'hazel' if i else 'bark',9)
    # longitudinal fissures and patches where strips have lifted
    for i in range(167):
        z=rng.uniform(.178,2.92)
        a=rng.uniform(-1.65,1.4)
        length=min(z-base.WALK_Z,rng.uniform(.03,.216))
        width=rng.uniform(.0014,.0058)
        k=rng.choice(['split','split','hazel','bark','wood'])
        for l in range(7):
            u=l/6; h=z-length*u
            t=a+length*u*1.87+.019*sin(i+8*u)+rng.uniform(-.017,.017)
            c=surface(h,t)+polar(t)*.00093
            wd=width*max(.041,sin(pi*u)**.58)*rng.uniform(.41,1.28)
            dx=polar(t+pi/2)*wd
            edge=[b.add(c+q*dx-.0013*polar(t)*abs(q)) for q in (-1,0,1)]
            if l:b.link(edge,last,k,False,False)
            last=edge
    # shallow surface roots, split against the paving joint
    for i in range(9):
        a=i*2.399
        path=[]
        for j in range(9):
            u=j/8
            pos=V(base.VINE_ROOT)+.051*sin(a+u*.28)*X+.148*u*cos(a)*Y
            pos.z=base.WALK_Z+.012*(1-u)+.157*(1-u)**3
            pos.x=core(pos.z).x+(pos.x-core(pos.z).x)*(.46+.47*u)
            path.append(pos)
        b.tube(path,[.016-.0147*l/8 for l in range(9)],'bark' if i%3 else 'split',7)

def pruning(b,rng):
    """Canted stubs with healed collars, raw ends, shrivelled secondary buds."""
    for i,(z,a,r,h) in enumerate(SCARS):
        at=core(z)
        d=(polar(a)*.76+Z*rng.uniform(.51,1.34)).normalized()
        w=d.orthogonal().normalized()
        up=d.cross(w)
        end=at+h*d
        mid=at+d*h*.62+.009*up
        b.tube([at,at+.027*d,mid,end-.004*d,end],[r*1.55,r*1.46,r,r*.89,r*.74],'bark',13)
        cut=(d+.28*up).normalized()
        b.turn(end,[(-.011,r*.8),(-.003,r*.97),(.001,r*.84),(.002,r*.7)],'hazel',11,cut)
        b.tube([end+.002*cut,end+.0032*cut],r*.685,'reed' if i%3==2 else 'wood',11)
        b.tube([end+.0032*cut,end+.0037*cut],r*.424,'split',10)
        for j in range(5):
            direction=cos(j*1.26)*w+sin(j*1.26)*up
            b.tube([mid+direction*r*.93,end-.002*d+direction*r*.91],[.002,.0003],'split',4)
        # Thorn hooks tucked against the underside
        p=mid+.049*Y*(-1)
        b.tube([mid,mid-.021*Y-.009*Z,p-.006*Z,p+.009*Z],[.005,.0048,.0023,.00042],'hazel',6)

def bamboo(b,rng):
    stake=V(base.VINE_ROOT)+Y*.092+X*.031
    top=stake+Z*2.815-X*.064
    d=(top-stake).normalized()
    b.tube([stake,top],[.022,.0144],'reed',13)
    for i in range(10):
        t=(i+.36+rng.uniform(-.083,.067))*.1
        p=stake.lerp(top,t)
        r=.022-t*.0076
        b.turn(p,[(-.009,r),(-.005,r+.003),(.002,r+.002),(.004,r+.004),(.008,r)],'wood',10,d)
    b.tube([top,top+.00063*d],.011,'split',12)
    for i,(z,k,wraps) in enumerate(BANDS):
        pt=stake.lerp(top,(z-base.WALK_Z)/2.815)
        centre=core(z)
        for j in range(wraps):
            tilt=rng.uniform(-.016,.016)
            path=[]
            for l in range(31):
                angle=tau*(l/30)
                if cos(angle)>0:
                    pos=centre+polar(angle)*(.043+.001*sin(5*l))
                else:
                    pos=pt+polar(angle)*.024
                pos.z=z+.0067*j+tilt*sin(angle)+.002*sin(3*angle)+.004*l/30
                path.append(pos)
            b.tube(path,.0038 if k=='iron' else .0046,k,6)
            if k=='reed':fibres(b,path)
        knot=centre+polar(KNOT_ANGLES[i])*.045+Z*.008
        d=polar(KNOT_ANGLES[i])
        w=Z.cross(d)
        if k=='iron':
            # twisted off with pliers
            for j in (-1,1):
                path=[]
                for l in range(31):
                    t=l/30
                    path.append(knot+d*t*.043+Z*(.006*j*cos(t*15)-.021*t)+w*(.005*j*sin(t*15)+.009*t))
                b.tube(path,.0031,'rust' if j==-1 else 'iron',5)
                b.tube([path[-1],path[-1]+j*.018*w-.011*Z],.0031,'iron',5)
            continue
        for j in range(3):
            offset=w*(j-1)*.006
            b.tube([knot+offset-Z*.012,knot+offset+d*.007,knot+offset+Z*.022],.0042,k,6)
        if k=='reed':
            # One pulled bight, one short cut tail, one bitten and frayed.
            path=[]
            for l in range(25):
                t=l*tau/24
                path.append(knot+w*(.017*sin(t)+.009*(1-cos(t)))+d*.016*(1-cos(t))-Z*.022*(1-cos(t)))
            b.tube(path,.0032,k,5)
            for j in (-1,1):
                path=[knot,knot+w*.013*j+d*.018,knot+w*.022*j+d*.024-Z*.019,knot+w*.025*j+d*.022-Z*rng.uniform(.036,.114)]
                b.tube(path,.0038,k,6)
                for l in range(5):
                    end=path[-1]+X*rng.uniform(-.007,.007)-Z*rng.uniform(.009,.028)
                    b.tube([path[-1],end],.00116,k,4)
        # pinched and discoloured drops below the wraps
        for j in range(4):
            t=rng.uniform(-.97,1.17)
            pos=centre+polar(t)*.044-Z*(.0045-.002*sin(3*t))
            dew(b,pos,rng.uniform(.0019,.0033),1.47)

def fibres(b,path):
    """Twisted short fibres on the few hemp turns visible in S2."""
    for j in (-1,1):
        twist=[]
        length=0
        for i in range(22,30):
            a,c=path[i],path[i+1]
            for l in range(5):
                p=a.lerp(c,l/5)
                if len(twist):length+=(p-prev).length
                t=length*287+j*pi/2
                outward=(c-a).cross(Z).normalized()
                twist.append(p+.0042*(outward*cos(t)+Z*sin(t)))
                prev=p
        b.tube(twist,.00122,'reed' if j==1 else 'hazel',4,False)

def trellis(start):
    """Two crossed, split bamboo splints bound to old growth above the roof."""
    b=Batch()
    for i in (0,2):
        end=V(LEADERS[i][0][-1])-.006*Z
        d=(end-start).normalized()
        b.tube([start,end],[.016,.012],'reed',10)
        for j in range(7):
            p=start.lerp(end,(j+.41)/7)
            b.turn(p,[(-.016,.016),(-.008,.018),(.008,.017),(.013,.015)],'wood',8,d)
        for j in range(4):
            p=start.lerp(end,(.226,.44,.73,.965)[j])
            target=V(LEADERS[i][0][j])
            v=(target-p).normalized()
            w=v.cross(d).normalized()
            b.tube([p+v*.022,target],.007,'reed',6)
            for t in (-.006,.005):
                path=[p+d*t+.022*w,p+d*t-.022*w,target+d*t-.018*w,target+d*t+.018*w,p+d*t+.022*w]
                b.tube(path,.003,'iron' if j%2 else 'tobacco',5)
    b.finish('Trellis')

def water():
    m=M['bead']=bpy.data.materials.new(PREFIX+'Drops')
    p=craft.principled(m)
    p.inputs['Base Color'].default_value=(.93,.99,.925,1)
    p.inputs['Transmission Weight'].default_value=.966
    p.inputs['Roughness'].default_value=.062
    p.inputs['IOR'].default_value=1.334

def dew(b,tip,r,stretch=1.0):
    b.turn(tip,[(-r*stretch,.12*r),(-.8*r*stretch,.66*r),(-.35*r*stretch,r),
                (.23*r,.95*r),(.6*r,.69*r),(.91*r,.21*r)],'bead',8)

def epicormic():
    """Adventitious shoots sprouting below the canopy, confined to the cane slot."""
    rng=random.Random(TRUNK_SEED+1)
    for j,(z,length,hgt,count) in enumerate([
          (.257,.148,.166,9),(.995,.129,.159,8),
          (1.627,.193,-.137,11),(2.23,.126,.184,9),(2.59,.134,.064,5)]):
        b=Batch()
        root=core(z)-Y*.029
        phase=rng.random()*tau
        def stem(t):
            return V((.009*sin(t*6+phase),-length*t,hgt*t+.033*sin(t*3.22)))
        b.tube([stem(i/14) for i in range(15)],[.0041-.003*i/14 for i in range(15)],'hazel',7)
        for i in range(count):
            t=.19+.8*i/(count-1); side=(-1)**i
            u=stem(t)
            d=V((side*rng.uniform(.38,.65),rng.uniform(-.83,-.33),rng.uniform(-.56,.77))).normalized()
            w=d.cross(-Y+.26*Z).normalized()
            w=Quaternion(d,rng.uniform(-.66,.31))@w
            start=u+.012*d
            b.tube([u,start],[.0013,.0007],'stem',5)
            size=rng.uniform(.041,.058)*(1-.34*t**2)
            col=rng.choice(['leaf','laurel','olive','ivy','sap']) if t<.74 else rng.choice(['sap','yellow','olive'])
            tip=lamina(b,start,d,w,size,size*.316,col,rng,bite=i%6==2)
            if i%3==0:
                dew(b,tip,rng.uniform(.0014,.0032),rng.uniform(1.16,1.63))
            if i%4==1:
                b.tube([u,u+Z*.010+.003*X,u+Z*.011+.006*X],[.0017,.0013,.00035],'bark',6)
            if i>count-3 and j in (1,2,4):
                for k in range(3):
                    direction=(V((.23*cos(k*2.09),-1,.58*sin(k*2.09)))).normalized()
                    end=u+direction*.017
                    b.tube([u,u.lerp(end,.68),end],[.001,.0028,.0008],'carmine' if j==2 else 'rose',6)
        # A narrow, sprung tip flutter, fixed to the scar on the parent.
        # Reduce spread along X so the full range remains in the reserved strip.
        for i,(x,y,h) in enumerate(b.v):b.v[i]=(.993*x,y,h)
        o=b.finish('TrunkShoots',root,uv=True)
        swing(o,V((1,.068,.17)),.160 if hgt>0 else .204,phase,.206+j*.013,j+2)

def rags():
    """A tie cut from old cotton with fraying ends left loose."""
    rng=random.Random(TRUNK_SEED+9)
    for i in (2,5):
        z,k,n=BANDS[i]
        centre=core(z)+polar(KNOT_ANGLES[i])*.051+Z*.011
        for j in (0,1):
            b=Batch()
            phase=rng.random()*tau
            l=rng.uniform(.083,.156)+.068*j
            w=.0067 if not j else .0093
            def pos(u,v):
                side=1 if j else -1
                c=V((side*(.018*u+.009*sin(u*5)), -.011*sin(3*u)-.024*u,-l*u))
                twist=phase+5*u+1.7*sin(u*3+phase)
                return c+polar(twist)*(w*v)+Z*(v*.0065*cos(u*7))
            for m in range(23):
                u=m/22
                edge=[b.add(pos(u,v)) for v in (-1,-.4,.49,1)]
                if m:b.link(last,edge,k if m not in (18,20) else 'paper',True,False)
                last=edge
            for l0 in range(13):
                start=pos(1,rng.uniform(-1,1))
                b.tube([start,start+X*.004-.006*Z,start+X*rng.uniform(-.008,.007)-Z*rng.uniform(.008,.035)],.00058,rng.choice([k,'paper',k,k]),4)
            o=b.finish('TieTails',centre)
            swing(o,V((-.9,-1,.2)),.127,phase,.336+i*.012,i)


def china_heart(b,basepoint,d,rng,scale):
    """Papery involucre, ribs folded back, around three long cream trumpets."""
    forward=d.normalized()
    a=forward.orthogonal().normalized()
    cross=forward.cross(a)
    rot=rng.uniform(0,tau)
    for j in range(3):
        angle=j*tau/3+rot+rng.uniform(-.18,.18)
        u=a*cos(angle)+cross*sin(angle)
        side=forward.cross(u)
        axis=(u+forward*rng.uniform(.37,.93)).normalized()
        normal=axis.cross(side)
        col=rng.choice(('rose','rose','blush','carmine'))
        length=rng.uniform(.041,.059)*scale
        twist=rng.uniform(-.65,.71)
        for l,(t,w) in enumerate(((0,.09),(.14,.61),(.32,.98),(.47,1),(.59,.86),(.76,.52),(.87,.25),(1,.014))):
            mid=basepoint+axis*(length*t)+normal*(.28*length*t*t)
            dx=side*cos(t*twist)+normal*sin(t*twist)
            row=[]
            for x in (-1,-.58,0,.58,1):
                h=length*.437*w*x
                point=mid+dx*h+normal*(.39*abs(h)+abs(x)*rng.uniform(-.0035,.0029)*w+.002*sin(t*6)*x)
                row.append(b.add(point,((x+1)/2,t)))
            if l:b.link(last,row,col,True,False)
            last=row
        if j==1 or (j==0 and twist>.18):
            b.turn(V(b.v[row[2]]),[(-.005,.0007),(-.002,.0036),(.001,.003),(.002,.001)],'glint',6)
        stalk=(forward+u*.43).normalized()
        end=basepoint+scale*.023*stalk
        b.tube([basepoint,end-.005*stalk,end],[.0016,.00115,.0031],'pollen',5,False)
        for m in range(10):
            theta=m*tau/10
            pt=end+(side*cos(theta)+stalk.cross(side)*sin(theta))*(.0051 if m%2 else .0033)
            b.face([b.add(end),b.add(pt),b.add(end+Quaternion(stalk,tau/10)@(pt-end)*(.65 if m%2 else 1.55))],'pollen')

def low_blooms():
    # Sun-seeking laterals growing out under the roof. Locally pinned leaves
    # rock independently of the longer vertical excursion of the tip.
    rng=random.Random(5938)
    for i,(z,reach,rise,count,heads) in enumerate([
            (.527,.176,.186,14,0),(.794,.298,-.207,18,4),
            (.331,.12,.119,6,0),
            (1.261,.318,.147,21,5),(1.921,.217,.162,11,0),
            (1.804,.244,-.136,11,3),(2.023,.245,-.071,7,0),
            (2.372,.264,.223,17,5),(2.677,.197,-.156,9,3)]):
        root=core(z)-.024*Y
        b=Batch()
        phases=[]
        def mark():
            phases.extend([(0.,0.,0.)]*(len(b.v)-len(phases)))
        def stem(t):
            return V((.012*sin(t*6+i)*t,-reach*t,rise*t+.054*sin(pi*t)+.01*sin(9*t)))
        b.tube([stem(j/24) for j in range(25)],[.0048-.00347*j/24 for j in range(25)],'hazel' if i%2 else 'stem',6)
        for j in range(count):
            t=(j+rng.uniform(.44,.94))/(count+1)
            alt=(-1)**j
            p=stem(t)
            d=V((alt*rng.uniform(.34,.64),rng.uniform(-.68,.39),rng.uniform(-.91,.88))).normalized()
            a=d.cross(-Y+.27*Z).normalized()
            a=Quaternion(d,rng.uniform(-1.06,.98))@a
            size=rng.uniform(.058,.091)*(1-.35*t)
            pt=p+.013*d
            b.tube([p,pt],[.0019,.0011],'stem',4,False)
            if j%3==1:
                b.tube([p,p-Z*.011-Y*.005,p-Z*.017+Y*.007],[.0032,.002,.0004],'bark',4)
            mark()
            tint=rng.choice(['olive','leaf','laurel','sap','ivy']) if t<.73 else rng.choice(['sap','yellow','olive'])
            tip=lamina(b,pt,d,a,size,size*rng.uniform(.253,.38),tint,rng,bite=j%5==1)
            if j in (1,6,8):dew(b,tip,.0038,1.6)
            for pos in b.v[len(phases):]:
                vec=a.cross(V(pos)-pt)*(.36*sin(3.7*j))
                phases.append((0.,vec.y,vec.z))
        for j in range(heads):
            pt=stem(1-.087*j)
            d=V((.31*(-1)**j,-1,.59*(-1)**(j+i)+.37*sin(3.67*j)))
            end=pt+d*(.043 if j%2==0 else .029)
            b.tube([pt,end],[.0018,.0011],'stem',5)
            if not j:base_index=len(b.v)
            if j<3:china_heart(b,end,d,rng,.98 if not j else .833)
            else:floret(b,end,d,rng,j==4)
        mark()
        data=np.array(b.v)
        # Keep the entire flicking tip inside the original 14 cm slot.
        data[:,0]=.058*np.tanh((data[:,0]+root.x-2.32)/.058)-root.x+2.32
        b.v=data.tolist()
        o=b.finish('BasalFlowers' if heads else 'WaterShoot',root,uv=True)
        w=np.clip(-data[:,1]/reach,0,1.19)**1.7
        bend=np.stack([.004*w,-.13*data[:,2]*w,-.22*w*reach],axis=1)
        phi=1.96*i
        motion=lambda f:gust(f-3-i)+.38*sin(.176*f+phi)+.23*sin(.32*f-phi)
        if i in (3,7):
            shed_bract(int(i==3),root+V(data[base_index]),V(bend[base_index]),motion)
        shape_animation(o,[bend,phases],[motion,
                                        lambda f:sin(.37*f+phi)*(.63+.66*gust(f-4))],3)

def old_scales():
    """Raised, pale crescent patches around the old pruning scars."""
    rng=random.Random(3420)
    b=Batch()
    for i in range(23):
        z=rng.uniform(.215,2.825)
        a=rng.uniform(-1.21,1.21)
        for j in range(rng.randint(3,8)):
            h=z+rng.gauss(0,.022)
            angle=a+rng.uniform(-.32,.32)
            r=rng.uniform(.0024,.0094)
            k=rng.choice(['lichen','lichen','moss','hazel','split'])
            points=[]
            for l in range(9):
                t=tau*l/9
                rad=r*rng.uniform(.57,1.38)
                q=angle+rad*sin(t)/radius(h)
                points.append(b.add(surface(h+rad*cos(t),q)+polar(q)*.0019))
            b.face(points,k)
    b.finish('Crustose')


def shed_bract(j,origin,flex,signal):
    # Follow a specific floret until the gust pulls the spent bract free.
    # Falling pose keys continue the velocity and allow the bract to roll.
    rng=random.Random(4211+j)
    start,span=((32,84),(96,54))[j]
    b=Batch()
    lamina(b,O,-Y,-X,.044,.018,'rose' if not j else 'carmine',rng,True)
    o=b.finish('ShedBract',uv=True)
    def stem(f):return origin+signal(f)*flex
    first=stem(start)
    landing=base.WALK_Z+.00025-min((Euler((0,tau,.91)).to_matrix()@V(pt)).z for pt in b.v)
    for f in range(0,122):
        t=max(0,min((f-start)/span,1))
        theta=17*t+1.4*j
        if f<=start:
            o.location=stem(f)
            o.rotation_euler=(.62+.08*sin(.37*f),.41*sin(theta),.43*sin(.24*f))
        else:
            rest=V((2.32,first.y-.196,landing))
            flutter=V((.016*sin(theta),.036*sin(theta*1.17),.019*sin(theta)))
            o.location=first.lerp(rest,t**1.075)+flutter*sin(pi*t)
            u=min(1,t*9)
            o.rotation_euler=((.62+.08*sin(.37*start))*(1-u)+.78*cos(theta)*sin(pi*t),
                              tau*t+.41*sin(theta)*(1-t),
                              .43*sin(.24*start)*(1-u)+.96*sin(15*t)*sin(pi*t)+.91*t)
        for key in ('location','rotation_euler'):o.keyframe_insert(data_path=key,frame=f)

def rooting():
    # An old clump in the joint. New leaflets come up through the litter.
    rng=random.Random(423)
    b=Batch()
    for i in range(19):
        a=rng.uniform(-1.4,1.45)
        p=V(base.VINE_ROOT)+V((rng.uniform(-.039,.039),-.057-rng.random()**1.82*.274,0))
        d=polar(a)
        tip=lamina(b,p,d,Z.cross(d),rng.uniform(.023,.049),rng.uniform(.0078,.019),
                   rng.choice(['spent','spent','rose','carmine','yellow','olive']),rng,i%3!=1,bite=i%3==1)
    b.v=[(max(2.251,min(x,2.388)),y,base.WALK_Z+.00081+abs(z-base.WALK_Z)*.76) for x,y,z in b.v]
    b.finish('Sodden',uv=True)
    b=Batch()
    for i in range(8):
        p=V(base.VINE_ROOT)+X*rng.uniform(-.025,.031)-Y*rng.uniform(.054,.086)
        tip=p+V((rng.uniform(-.029,.024),rng.uniform(-.113,-.028),rng.uniform(.056,.163)))
        arch=rng.uniform(.024,.068)
        def stem(t):return p.lerp(tip,t)+Z*arch*sin(t*pi)
        b.tube([stem(l/10) for l in range(11)],[.0017-.00093*l/10 for l in range(11)],'olive',4)
        for l in range(12):
            t=.28+.06*l
            pt=stem(t)
            d=(X*(1 if l%2 else -1)+.17*Z-.55*Y).normalized()
            size=(.039-t*.025)*rng.uniform(.86,1.142)
            lamina(b,pt,d,d.cross(Z).normalized(),size,.36*size,rng.choice(['sap','laurel','leaf','olive']),rng)
    b.v=[(max(2.256,min(x,2.381)),y,max(z,base.WALK_Z)) for x,y,z in b.v]
    o=b.finish('Maidenhair',uv=True)
    w=(np.array(b.v)[:,2]-base.WALK_Z)**1.7
    shape_animation(o,[w[:,None]*[.17,-.12,.026]],[lambda f:.35*sin(.187*f)+gust(f-7)])

def gastropod():
    # Small banded snail on the damp wood above a tie. The shell axis
    # tips outward, so the wound lip and final whorl catch different light.
    mat('foot',(.257,.189,.114),.277,size=463,bump=.00042)
    mat('shell',(.536,.314,.102),.289,size=289,bump=.00043)
    mat('whorl',(.092,.044,.023),.261,size=315)
    z=.963
    start=surface(z,-.052)-.003*Y
    normal=polar(-.052)
    right=Z.cross(normal)
    up=(Z-right*.28).normalized()
    side=up.cross(normal)
    b=Batch()
    b.tube([start+normal*.001+up*d for d in (-.038,-.029,-.011,.008,.019,.031,.035)],
           [.0008,.0046,.0081,.0071,.0056,.0059,.0032],'foot',9)
    centre=start+normal*.016
    axis=(normal*.51+side*.95).normalized()
    aa=Z.cross(axis)
    for j in range(91):
        t=j/90
        a=17.3*t+.55
        radial=aa*sin(a)+Z*cos(a)
        r=.0114*exp(3.35*(t-1))
        c=centre+radial*r+axis*(.018*(1-t))
        row=[b.add(c+r*.68*(radial*sin(tau*k/12)+axis*cos(tau*k/12))) for k in range(12)]
        if j:
            for k in range(12):
                colour='down' if j==90 else 'whorl' if k in (1,3,4,10) else 'shell'
                b.face([prev[k-1],prev[k],row[k],row[k-1]],colour,True)
        prev=row
    b.face(row,'whorl')
    b.finish('RainSnail')
    for l in (-1,1):
        b=Batch()
        at=start+up*.032+normal*.005
        d=(up+side*l*.725+normal*.44).normalized()
        tip=d*(.018 if l==1 else .0156)
        b.tube([O,d*.008,tip],[.00164,.001,.0015],'foot',5)
        b.tube([tip-d*.001,tip+d*.001],.00171,'eye',6)
        o=b.finish('Feelers',at)
        swing(o,normal,.24*l,l*1.91,.109,11+l)

def outer_canopy():
    """Uneven lengths of fresh growth breaking out of the old trained hedge."""
    # Leader, origin node, end of extension, lift at midpoint, leaves, flower triples
    params=[
      (1,-1,(.517,-3.412,3.95),.038,9,5),
      (3,-1,(1.271,-3.267,4.446),.04,12,9),
      (0,-1,(1.895,-3.608,3.432),.105,13,8),
      (4,-1,(2.443,-3.678,4.091),.025,13,5),
      (2,-1,(2.69,-3.228,3.567),.086,6,0),
      (5,-1,(.485,-2.548,3.434),.057,6,5),
      (3,-1,(1.581,-2.55,4.516),-.047,4,0),
      (4,-1,(2.143,-3.113,4.41),.01,9,4),
      (5,-1,(.523,-2.927,4.14),.098,7,0),
      (0,-1,(1.369,-3.654,3.498),.049,7,2),
      (2,-2,(2.732,-1.957,4.173),.052,7,0),
      (0,-2,(2.243,-2.546,3.447),.027,3,0)]
    rng=random.Random(6315)
    for i,(rail,node,tip,lift,n,flowers) in enumerate(params):
        p=V(LEADERS[rail][0][node])
        d=V(tip)-p
        phase=2.39*i
        b=Batch()
        def stem(t):
            s=sin(t*pi)
            return d*t+V((.046*sin(t*8+phase)*s,.039*sin(t*6)*s,lift*s+.016*sin(t*17)*t))
        b.tube([stem(j/24) for j in range(25)],[.0068-.0049*(j/24)**.66 for j in range(25)],'hazel' if i%2 else 'wood',5)
        # Dry forks, bent at the old leaf axils, and a few remaining tawny leaves
        for j in range(2 if flowers else 4):
            t=.47+.125*j
            pt=stem(t)
            dr=(d.normalized()*.36+polar(j*2.31+i)*.61+Z*(.42-.62*(j%2))).normalized()
            mid=pt+.057*dr
            end=mid+.054*dr+.032*Z
            b.tube([pt,mid,end,end+polar(i)*.036],[.0034,.0029,.0017,.0006],'hazel',4)
            b.tube([mid,mid+.046*Z-.014*dr],[.0026,.0003],'reed',3)
            if j==0 and not flowers:lamina(b,end,dr,dr.cross(Z).normalized(),.057,.013,'spent',rng,bite=True)
        for j in range(n):
            t=.31+.64*(j+rng.random()*.6)/n
            pt=stem(t)
            a=phase+2.38*j
            dr=(polar(a)+Z*rng.uniform(-1.3,.58)).normalized()
            root=pt+.018*dr
            b.tube([pt,root],[.002,.0011],'stem',3,False)
            across=Quaternion(dr,rng.uniform(-.96,.72))@Z.cross(dr).normalized()
            col=rng.choice(('sap','sap','yellow','leaf','laurel','olive'))
            size=rng.uniform(.081,.136)*(1-.339*t)
            lamina(b,root,dr,across,size,size*rng.uniform(.2,.34),col,rng,bite=j%3==1)
        for j in range(flowers):
            pt=stem(1-.036*j)
            dr=(polar(phase+2.38*j)+Z*rng.uniform(-.56,.628)).normalized()
            end=pt+dr*rng.uniform(.034,.061)
            b.tube([pt,end],[.0026,.0019],'stem',4,False)
            floret(b,end,dr,rng)
        pts=np.array(b.v)
        # Avoid the edge of the assigned volume in both directions of travel.
        for k,pad in enumerate((.074,.059,.046)):
            r=pts[:,k]+p[k]
            lo=base.VINE_BOX[0][k]+pad
            hi=base.VINE_BOX[1][k]-pad
            r=np.where(r<lo,lo+.017*np.tanh((r-lo)/.036),r)
            pts[:,k]=np.where(r>hi,hi+.017*np.tanh((r-hi)/.036),r)-p[k]
        b.v=pts.tolist()
        o=b.finish('TerminalSpray',p,uv=True)
        t=np.clip(pts@np.array(d)/d.length_squared,0,1)
        k=.047 if i in (4,10) else .099
        wave=(np.sin(t*4.41+phase)*t)[:,None]
        shape_animation(o,[(t**1.7)[:,None]*[k,-.019,.012],wave*[.019,-.013,.018]],
          [lambda f:gust(f-3-p.x*2)+.27*sin(.182*f+phase), lambda f:sin(.32*f+phase)])

def trunk(start):
    rng=random.Random(TRUNK_SEED)
    b=Batch()
    fluted(b,rng)
    pruning(b,rng)
    b.v=[(x,y,max(z,base.WALK_Z)) for x,y,z in b.v]
    b.finish('Cane')
    b=Batch()
    bamboo(b,rng)
    b.v=[(x,y,max(z,base.WALK_Z)) for x,y,z in b.v]
    b.finish('SisterStake')
    trellis(start)
    epicormic()
    rags()
    low_blooms()
    old_scales()
    rooting()
    gastropod()

def vine():
    bark_materials()
    venation(GREENS)
    venation(PINKS+('spent',),True)
    start=V(base.VINE_BEND); start.z=base.VINE_Z
    trunk(start)
    canopy(start)
    trailing()
    outer_canopy()

def build():
    global coll
    M.clear()
    coll=bpy.data.collections.new('WIRE')
    bpy.context.scene.collection.children.link(coll)
    palette()
    bill_art()
    aged_metal()
    water()
    mat('glint',(.19,.147,.101),.118,.58)
    mat('oldFilm',(.46,.565,.57),.39,thin=.41,size=33,bump=.00026)
    for n,c in [('cap',(.218,.067,.026)),('feather',(.142,.079,.041)),('buff',(.431,.309,.217)),
                ('quill',(.041,.029,.021)),('down',(.677,.541,.373))]:
        mat(n,c,.68,size=96)
    mat('eye',(.018,.014,.011),.175)
    services()
    washing()
    mat('lichen',(.477,.527,.322),.83,size=78,bump=.00086)
    mat('moss',(.162,.202,.054),.71,size=92,bump=.0015)
    vine()
