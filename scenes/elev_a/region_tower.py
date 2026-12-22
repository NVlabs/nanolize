"""The fork in first light. All dimensions metres, ENU. Survey station is the tape.
Static steel batched by fabrication and by bevel size. No render-time python.
"""
import math, random
from math import sin, cos, pi, tau, radians
from mathutils import Vector as V, Matrix
import bpy
import base, shared

SEED = 71206
SIDES = (-1,1)
N_BRACES = 10                 # each leg
N_DIAPHRAGMS = 6
N_ROLLERS = 2                 # each cheek
N_SOCKETS = 2                 # each arm
N_CABLES = 2                  # per rib
SOCK_RINGS, SOCK_GORES = 55,40
STRAP_STEPS = 86
FLOOD_W = 3750
FLOOD_CONE = 40.
RED_POWER = 5.
HEAD = base.CROWN_Z
BAYS = (22.5,34.,53.,72.,91.,110.,127.,144.,160.5,177.,197.55)
TIE_Z = (22.5,53.,91.,127.,160.5,177.)
LANDINGS = (53.,110.,177.)
PORTAL = base.LEG_SECTIONS
WEST_CLEAR = base.BAY_W/2 + .012
P = 'TOWER_'
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
MAT = {}

def put(name, data):
    ob=bpy.data.objects.new(P+name,data)
    bpy.data.collections['TOWER'].objects.link(ob)
    return ob

def finish():
    MAT.clear()
    for k in ('ivory','graphite','ink','alloy','rubber','copper','yellow'):
        MAT[k]=shared.material(k,P)
    for k,h,m,r in (
        ('shell','#A9B3B0',.31,.36), ('steel','#687579',.55,.38),
        ('edge','#BCC2BD',.64,.29), ('joint','#46525C',.43,.4),
        ('wash','#818C89',.26,.46), ('oxide','#945636',.24,.51),
        ('boot','#604C45',.28,.45), ('bleach','#D8B367',.2,.43),
        ('cord','#2B3638',.16,.49), ('silk','#C65736',.04,.58),
        ('canvas','#DBD7C4',.02,.55), ('strap','#669086',.45,.38),
        ('signal','#730E08',.14,.21),('lamp','#C2B79D',.25,.18)):
        MAT[k]=shared._surface(P+k,h,m,r)
    for k,col,strength in [('signal',(1,.018,.004,1),RED_POWER),('lamp',(1,.79,.58,1),3.)]:
        m=MAT[k]; m.name=P+'EMIT_'+k
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Emission Color'].default_value=col
        p.inputs['Emission Strength'].default_value=strength
        m.cycles.emission_sampling='NONE'

def patina(m, coat=False, salt=False):
    """World scale galvanizing, runnels elongated along gravity over a larger wash.
    The fine texture changes the specular lobe more than it changes the paint."""
    nt=m.node_tree;N=nt.nodes;L=nt.links.new
    p=N.get('Principled BSDF');rgb=p.inputs['Base Color'];rough=p.inputs['Roughness']
    p.location=(300,300);N.get('Material Output').location=(670,300)
    g=N.new('ShaderNodeNewGeometry');g.location=(-1240,20)
    def node(kind,x,y):
        ob=N.new('ShaderNode'+kind);ob.location=x,y;return ob
    def noise(coords,scale,detail,x,y):
        a=node('TexNoise',x,y);L(coords,a.inputs[0])
        a.inputs['Scale'].default_value=scale;a.inputs['Detail'].default_value=detail
        a.inputs['Roughness'].default_value=.61
        return a.outputs['Fac']
    def math2(op,x,y,a,b):
        f=node('Math',x,y);f.operation=op
        for i,k in enumerate((a,b)):
            if isinstance(k,(int,float)):f.inputs[i].default_value=k
            else:L(k,f.inputs[i])
        return f.outputs[0]
    lng=node('VectorMath',-1030,-195);lng.operation='MULTIPLY'
    lng.inputs[1].default_value=(1.,1.,.107);L(g.outputs['Position'],lng.inputs[0])
    wide=noise(g.outputs['Position'],.81,4.,-854,718)
    streak=noise(lng.outputs[0],7.4,3.,-854,365)
    pebble=noise(g.outputs['Position'],38.,2.8,-854,-118)
    tone=math2('ADD',-415,548,math2('MULTIPLY',-630,605,wide,.61),
               math2('MULTIPLY',-630,405,streak,.39))
    tone=math2('ADD',-243,564,tone,math2('MULTIPLY',-432,338,g.outputs['Random Per Island'],.085))
    ramp=node('ValToRGB',-46,683)
    amount=.699 if coat else .51
    for e,x,v in zip(ramp.color_ramp.elements,(.356,.688),(1-.59*amount,1+.24*amount)):
        e.position=x;e.color=tuple(min(.89,k*v) for k in tuple(rgb.default_value)[:3])+(1.,)
    L(tone,ramp.inputs[0]);out=ramp.outputs[0]
    if salt:
        s=node('ValToRGB',-20,1060)
        for e,x,v in zip(s.color_ramp.elements,(.562,.655),(0.,.63)):
            e.position=x;e.color=(v,v,v,1)
        L(math2('ADD',-234,955,math2('MULTIPLY',-446,954,streak,.72),
                math2('MULTIPLY',-446,1133,pebble,.28)),s.inputs[0])
        mix=node('MixRGB',273,900);L(s.outputs[0],mix.inputs[0]);L(out,mix.inputs[1])
        mix.inputs[2].default_value=shared.linear('#C0BAA9')
        out=mix.outputs[0]
    L(out,rgb)
    rs=node('MapRange',-31,234);rs.clamp=True
    rs.inputs['From Min'].default_value=.37;rs.inputs['From Max'].default_value=.65
    rs.inputs['To Min'].default_value=rough.default_value-.139
    rs.inputs['To Max'].default_value=rough.default_value+.173
    L(math2('ADD',-207,210,math2('MULTIPLY',-424,90,pebble,.6),
                math2('MULTIPLY',-427,-72,wide,.4)),rs.inputs[0]);L(rs.outputs[0],rough)
    bump=node('Bump',5,-294);bump.inputs['Strength'].default_value=.32
    bump.inputs['Distance'].default_value=.000798 if coat else .00056
    L(pebble,bump.inputs['Height']);L(bump.outputs[0],p.inputs['Normal'])

def weather():
    for k,h,m,r in (
        ('cloud','#9DA9A7',.35,.395), ('mist','#B2B9B6',.3,.369),
        ('zinc','#CDD6CF',.45,.33), ('recoat','#B3C2BE',.14,.39),
        ('flax','#D5A54E',.11,.45), ('lead','#8F5540',.16,.47),
        ('dull','#8D9A9A',.37,.31), ('grease','#392922',.15,.24),
        ('scoured','#CED0C7',.66,.218), ('bootleg','#85735C',.25,.5),
        ('badges','#D8CBA8',.09,.36), ('dirty','#615955',.18,.58)):
        MAT[k]=shared._surface(P+k,h,m,r)
        patina(MAT[k],k in ('recoat','lead','flax','dirty'))

    for k,h,m,r in [('salt','#7A8586',.32,.52),('stain','#AB937B',.2,.51),('peel','#B38767',.15,.56),
                    ('leak','#804F37',.11,.56),('chalk','#E0D2A4',.01,.62),
                    ('pit','#503D32',.42,.47),('fresh','#C3CCC5',.41,.335),
                    ('nickel','#9C9C95',.81,.218),('bronze','#977653',.63,.31)]:
        MAT[k]=shared._surface(P+k,h,m,r)
    for k in ('shell','wash','steel','edge','bleach','graphite','joint','salt',
              'ivory','alloy','oxide','boot','strap','leak','pit','nickel'):
        patina(MAT[k],k in ('shell','wash','bleach','ivory','salt','boot','leak'),k=='salt')
    MAT['seam']=shared._surface(P+'Selvage','#9C5338',.03,.62)
    for k in ('silk','canvas'):
        m=MAT[k];nt=m.node_tree
        p=nt.nodes.get('Principled BSDF');p.inputs['Sheen Weight'].default_value=.14
        mix=nt.nodes.new('ShaderNodeMixShader');mix.inputs[0].default_value=.574
        tr=nt.nodes.new('ShaderNodeBsdfTranslucent')
        # Uneven bleaching is bound to the original cloth, including the
        # narrow overlap on the stitched returns. It follows the shape keys.
        fade=nt.nodes.new('ShaderNodeAttribute');fade.attribute_name=P+'Seam wear'
        fade.location=(-650,654)
        dyed=nt.nodes.new('ShaderNodeMixRGB');dyed.location=(-360,711)
        dyed.inputs[1].default_value=p.inputs['Base Color'].default_value
        dyed.inputs[2].default_value=shared.linear('#CD9E67' if k=='silk' else '#886549')
        nt.links.new(fade.outputs['Fac'],dyed.inputs[0])
        nt.links.new(dyed.outputs[0],p.inputs['Base Color'])
        nt.links.new(dyed.outputs[0],tr.inputs['Color'])
        nt.links.new(p.outputs[0],mix.inputs[1]); nt.links.new(tr.outputs[0],mix.inputs[2])
        # Ignore the inner face of the sub-millimetre shell for transmission.
        front=nt.nodes.new('ShaderNodeMixShader')
        back=nt.nodes.new('ShaderNodeBsdfTransparent')
        g=nt.nodes.new('ShaderNodeNewGeometry')
        g.location=(110,1030);back.location=(380,476)
        nt.links.new(g.outputs['Backfacing'],front.inputs[0])
        nt.links.new(mix.outputs[0],front.inputs[1]);nt.links.new(back.outputs[0],front.inputs[2])
        nt.links.new(front.outputs[0],nt.nodes.get('Material Output').inputs[0])
        mix.location=(430,240);tr.location=(80,580);front.location=(640,240)
        nt.nodes.get('Material Output').location=(888,240)

def field_coat():
    """Small areas of chipped enamel and blooms of iron. Only the colour and
    damage masks of these two kit samples are used, with independent scale."""
    import assets
    def image(name):
        im=bpy.data.images.load(assets.path(name,'color'),check_existing=False)
        im.name=P+name
        return im
    rust=image('rusty_metal_02')
    loss=image('acg_paintedmetal004')
    for k,strength,peel in (('shell',.29,.307),('wash',.43,.63),('edge',.17,.32),
                            ('steel',.34,.33),('bleach',.23,.93),('salt',.54,.68)):
        nt=MAT[k].node_tree;N=nt.nodes;L=nt.links.new
        def new(kind,x,y):
            n=N.new('ShaderNode'+kind);n.location=(x,y);return n
        p=N.get('Principled BSDF')
        p.location=1300,220
        N.get('Material Output').location=1650,220
        geo=next(n for n in N if n.type=='NEW_GEOMETRY')
        def tex(im,scale,y):
            mul=new('VectorMath',-900,y)
            mul.operation='MULTIPLY'
            mul.inputs[1].default_value=scale
            L(geo.outputs['Position'],mul.inputs[0])
            n=new('TexImage',-654,y)
            n.image=im
            n.projection='BOX'
            n.projection_blend=.24
            L(mul.outputs[0],n.inputs[0]);return n.outputs[0]
        rustcol=tex(rust,(.186,.172,.146),-690)
        chips=tex(loss,(.294,.239,.244),-1110)
        factor=new('MapRange',-335,-610)
        L(rustcol,factor.inputs[0])
        for x,v in enumerate((.017,.342,strength,.036),1):factor.inputs[x].default_value=v
        color=p.inputs['Base Color'];src=color.links[0].from_socket
        pat=new('MixRGB',550,614);pat.blend_type='MULTIPLY'
        L(factor.outputs[0],pat.inputs[0]);L(src,pat.inputs[1]);L(rustcol,pat.inputs[2])
        split=new('SeparateColor',-325,-1050);L(chips,split.inputs[0])
        exposed=new('MapRange',-115,-952)
        for x,v in enumerate((.022,.36,0.,peel),1):exposed.inputs[x].default_value=v
        L(split.outputs[1],exposed.inputs[0])
        mix=new('MixRGB',840,495)
        mix.inputs[2].default_value=shared.linear('#685748' if k in ('shell','bleach','wash') else '#AFA68F')
        L(exposed.outputs[0],mix.inputs[0]);L(pat.outputs[0],mix.inputs[1]);L(mix.outputs[0],color)
        relief=new('Bump',760,-220)
        relief.invert=True
        relief.inputs['Distance'].default_value=.00067
        relief.inputs['Strength'].default_value=.27
        L(exposed.outputs[0],relief.inputs['Height'])
        L(p.inputs['Normal'].links[0].from_socket,relief.inputs['Normal'])
        L(relief.outputs[0],p.inputs['Normal'])

def basis(axis,guide=Z):
    n=V(axis).normalized()
    if abs(n.dot(guide))>.998: guide=X if abs(n.x)<.95 else Y
    u=(guide-n*n.dot(guide)).normalized()
    return u,n.cross(u),n

def octagon(w,d,c):
    x,y=w*.5,d*.5
    return [(-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),(x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c)]

class Parts:
    """Independent closed solids, one mesh per trade. Sections wind positive about axis."""
    def __init__(self):
        self.v=[];self.f=[];self.mi=[];self.sm=[];self.slots={}
    def add(self,v,f,m,smooth=()):
        i=len(self.v); self.v.extend(v)
        self.f.extend(tuple(i+j for j in face) for face in f)
        self.mi.extend([self.slots.setdefault(m,len(self.slots))]*len(f))
        self.sm.extend([j in smooth for j in range(len(f))])
    def loft(self,m,loops,smooth=False,closed=True):
        n=len(loops[0]); count=len(loops)
        f=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
           for j in range(count-1) for i in range(n)]
        sides=range(len(f)) if smooth else ()
        if closed:f += [tuple(reversed(range(n))), tuple(range(n*(count-1),n*count))]
        self.add([v for r in loops for v in r],f,m,sides)
    def box(self,m,c,d,rot=None):
        a,b,h=[s/2 for s in d]; c=V(c)
        self.add([c+(rot@V((a*x,b*y,h*z)) if rot else V((a*x,b*y,h*z)))
                  for x,y,z in shared._SIGNS],shared._BOX_FACES,m)
    def bar(self,m,a,b,w,d=None,guide=X):
        v=V(b)-V(a); u,q,n=basis(v,guide)
        self.box(m,(V(a)+V(b))/2,(w,d or w,v.length),Matrix((u,q,n)).transposed())
    def rod(self,m,a,b,r,n=10,smooth=True,r2=None,angle=0.):
        u,v,z=basis(V(b)-V(a))
        rim=[u*cos(i*tau/n+angle)+v*sin(i*tau/n+angle) for i in range(n)]
        self.loft(m,[[V(c)+p*rad for p in rim] for c,rad in ((a,r),(b,r if r2 is None else r2))],smooth and n>6)
    def pipe(self,m,path,r,n=8):
        path=list(map(V,path));loops=[];guide=X
        for i,p in enumerate(path):
            u,v,z=basis(path[min(i+1,len(path)-1)]-path[max(0,i-1)],guide)
            loops.append([p+r*(u*cos(k*tau/n)+v*sin(k*tau/n)) for k in range(n)])
            guide=u
        self.loft(m,loops,True)
    def prism(self,m,c,u,v,poly,thick):
        axis=u.cross(v).normalized()
        self.loft(m,[[V(c)+u*x+v*y+axis*t for x,y in poly] for t in (-thick/2,thick/2)])
    def done(self,name,b=0,seg=1):
        if not self.f:return
        me=bpy.data.meshes.new(P+name); me.from_pydata(self.v,[],self.f)
        for m in self.slots:me.materials.append(MAT[m])
        me.polygons.foreach_set('material_index',self.mi)
        me.polygons.foreach_set('use_smooth',self.sm)
        me.update()
        ob=put(name,me)
        if b:
            mod=ob.modifiers.new(P+'Edge roll','BEVEL')
            mod.limit_method='ANGLE';mod.angle_limit=.52;mod.width=b
            mod.segments=seg;mod.harden_normals=True;mod.use_clamp_overlap=False
        return ob

def section(z):
    for (a,x,w,d),(b,x1,w1,d1) in zip(PORTAL,PORTAL[1:]):
        if z<=b+.0001:
            t=(z-a)/(b-a)
            return (x+(x1-x)*t,w+(w1-w)*t,d+(d1-d)*t)
    return PORTAL[-1][1:]

def chord(s,t,z):
    x,w,d=section(z)
    return V((s*x,t*(d*.5-w*.20),z))

def rib_loop(s,t,z,extra=0.):
    p=chord(s,t,z);w=section(z)[1]
    return [p+V((x,y,0)) for x,y in octagon(.64*w+extra,.325*w+extra,.062*w)]

def feet(s):
    # The west bearing is a pair of deep knife walls flanking the entire 23 m cargo opening.
    a,f=Parts(),Parts()
    for t in SIDES:
        x=s*section(base.DECK_Z)[0]; half=PORTAL[0][3]/2
        y=t*((half+WEST_CLEAR)/2 if s<0 else half-2)
        d=half-WEST_CLEAR if s<0 else 3.95
        for z,h,w,dp,m in [(6.119,.242,9.94,d,'graphite'),(6.38,.29,9.55,d*.97,'steel'),(6.64,.28,9.28,d*.89,'joint')]:
            a.box(m,(x,y,z),(w,dp,h))
        def wall(z,w,h):return [V((x+u,y+v,z)) for u,v in octagon(w,h,min(.15,h*.24))]
        a.loft('shell',[wall(6.7,8.7,d*.69),wall(18.8,7.6,d*.63),wall(21.45,7.5,d*.74),
                       rib_loop(s,t,22.45)])
        for k in range(-3,4):
            a.bar('steel',(x+k*1.26,y,6.68),(x+k*1.08,y,21.5),.18,d*.89)
        for k in range(15):
            for j in SIDES:
                u=V((x-4.34+k*.62,y+j*d*.382,6.517))
                f.rod('alloy',u,u+Z*.18,min(.116,d*.09),6)
    a.done(('West' if s<0 else 'East')+' paired shoes',.024)
    f.done('Anchor studs')

def leach(a,p,u,down,n,w,h,seed):
    """Several tide marks and a thin oxide core. Depth offsets avoid coincident paint."""
    rng=random.Random(seed)
    # The skirt strays on both sides of the source before concentrating.
    layer=0
    for lateral,thick,length,m in ((-.03,.69,1.03,'stain'),(.12,.41,.86,'peel'),
        (.13,.18,.94,'oxide'),(.23,.06,.69,'leak'),(-.39,.12,.37,'oxide'),
        (-.41,.078,.68,'peel'),(.51,.067,.23,'peel'),(.24,.031,.42,'pit')):
        layer+=1
        prev=None
        for i in range(34):
            t=i/33
            half=thick*w*(1-t**.53)*(.64+rng.random()*.51)
            off=lateral*w+sin(t*4)*w*.12+w*.031*rng.uniform(-1,1)
            mid=p+u*off+down*h*t*length+n*(.0015+layer*.00033)
            pts=[mid-u*half,mid+u*half]
            if i>0:a.add(prev+pts,[(0,1,3,2)],m)
            prev=pts
    chip(a,p+n*.005,u,down,w*1.6,h*.028,'leak',rng)

def foot_skin(t):
    """Seen through the west door. Everything, even the nuts, stays clear of
    the 23 metre cargo lane. The impact liner is replaceable bay by bay."""
    x=-PORTAL[0][1];d=PORTAL[0][3]/2-WEST_CLEAR;y=t*(12.-d/2);n=-Y*t
    a,b,f=Parts(),Parts(),Parts()
    rng=random.Random(SEED+23*t)
    def skin(z,u):
        k=(z-6.7)/12.1
        return V((x+u,y,z))+n*(d*.5*(.69-.06*k))
    # Lower rub plate, expansion gaps, bare strips around steel-edged curb
    for j in range(-3,3):
        centre=(j+.5)*1.245
        p=skin(7.69,centre)
        top=8.36+rng.uniform(-.023,.021)
        dark='graphite' if j in (-2,-1,0) else 'joint'
        a.box(dark,p+n*.018,(1.092,.042,top-7.02))
        a.box('boot',skin(6.88,centre)+n*.012,(1.05,.029,.27))
        for k in SIDES:
            for h in SIDES:
                stud(b,p+X*(.44*k)+Z*(.534*h)+n*.038,n,.029,'wash',False)
        a.box('wash' if j!=-2 else 'edge',skin(8.44,centre)+n*.018,(1.118,.046,.116))
        for i in range(3):
            chip(f,p+Z*rng.uniform(-.42,.58)+n*(.041+i*.0005),X,Z,
                 rng.uniform(.31,.94),rng.uniform(.009,.069),'steel' if i else 'pit',rng)
    # Two lap welds. The visible joint clears the bottom of the field splice.
    for z in (10.84,16.92):
        c=skin(z,0)
        a.box('steel',c+n*.016,(7.66,.039,.164))
        a.box('edge',c+n*.038-Z*.097,(7.69,.024,.036))
        for k in range(-3,4):
            p=c+X*k*(1.26-.18*(z-6.68)/14.82)
            a.prism('shell' if k!=-2 else 'steel',p+n*.047,X,Z,octagon(.375,.748,.067),.024)
            for h in SIDES:
                for j in SIDES:
                    b.rod('joint',p+n*.056+X*h*.097+Z*j*.239,p+n*.078+X*h*.097+Z*j*.239,.045,6)
    # Recessed service cabinet, cable trunk, isolated cover and handle
    p=skin(9.571,1.79)
    for m,w,h,dp in (('steel',.896,1.774,.014),('ink',.814,1.669,.031),('wash',.776,1.61,.046)):
        a.prism(m,p+n*dp,X,Z,octagon(w,h,.038),.024)
    for k in SIDES:
        a.box('alloy',p+n*.061+X*.37+Z*.567*k,(.068,.033,.177))
    a.box('graphite',p+n*.058-X*.28,(.077,.021,.352))
    a.box('bleach',p+n*.069-X*.28+Z*.064,(.046,.016,.173))
    for i in range(5):a.box('joint',p+n*.067+Z*(.289+i*.076),(.399,.016,.036))
    for i in range(2):
        q=skin(10.4,1.633+i*.145)
        b.rod('joint' if i else 'steel',q+n*.035,skin(21.52,1.633+i*.145)+n*.035,.033,9)
    for z in (11.15,13.04,15.89,17.45,19.65):
        a.box('edge',skin(z,1.705)+n*.062,(.318,.02,.063))
    a.prism('steel',skin(20.52,1.703)+n*.036,X,Z,octagon(.47,.62,.063),.065)
    # After the west doors were refitted, the spare isolator moved to the
    # weather side. Its hood and flex stay inside the clearance of the rib toes.
    if t==1:
        q=skin(9.38,-1.766)-n*.027
        a.prism('steel',q+n*.018,X,Z,octagon(.672,1.38,.068),.041)
        a.prism('joint',q+n*.041,X,Z,octagon(.561,1.222,.054),.03)
        a.prism('cloud',q+n*.061,X,Z,octagon(.556,1.194,.046),.017)
        for j in SIDES:
            for k in SIDES:
                b.rod('joint',q+X*j*.211+Z*k*.496+n*.064,q+X*j*.211+Z*k*.496+n*.081,.036,6)
        a.box('joint',q+Z*.658+n*.047,(.774,.092,.068))
        c=q+n*.074+Z*.172
        a.box('ink',c,(.382,.011,.247))
        a.prism('bleach',c+n*.008,X,Z,[(-.089,-.078),(.089,-.078),(0,.079)],.007)
        a.bar('graphite',c+n*.016+Z*.025,c+n*.016-Z*.041,.024,.009,X)
        a.box('steel',q+n*.071-Z*.208,(.224,.021,.201))
        a.bar('boot',q-X*.083+n*.087-Z*.219,q+X*.099+n*.087-Z*.181,.066,.018,Z)
        for h in SIDES:
            p0=q+X*h*.188+Z*.676+n*.04
            p1=skin(10.81,-1.55+h*.438)+n*.028
            b.pipe('dirty' if h==1 else 'cord',bezier_path([p0,p0+Z*.543,p1-Z*.284,p1],7),.042,8)
            b.rod('alloy',p0-Z*.024,p0+Z*.082,.056,8)
        # Shadow of the old landing plate. Three dish dents in the new liner.
        for j in (-3,0,2):
            p0=skin(rng.uniform(7.29,7.845),(j+.5)*1.245+rng.uniform(-.236,.266))+n*.041
            rad=rng.uniform(.102,.164)
            profile=[(cos(i*tau/11)*rng.uniform(.91,1.144),sin(i*tau/11)*rng.uniform(.49,.771)) for i in range(11)]
            for scale,off,m in ((1,.002,'dull'),(.91,.006,'dirty'),(.716,.008,'joint')):
                b.prism(m,p0+n*off,X,Z,[(x*rad*scale,y*rad*scale+.026*x) for x,y in profile],.003)
            chip(f,p0+n*.012,X+Z*.25,-Z,.23,.04,'wash',rng)
        # Irregular splash level on the sacrificial six-panel liner.
        for j in range(-3,3):
            p0=skin(7.04,(j+.5)*1.245)+n*.045
            for i in range(28):
                x0=(i/28-.5)*1.07
                top=rng.uniform(.064,.174)+.082*sin(11*x0+3*j)
                q0=p0+X*x0
                f.add([q0,q0+X*.041,q0+X*.041+Z*top,q0+Z*max(.037,top+.048*rng.uniform(-1,1))],
                    [(0,1,2,3)],rng.choice(('dirty','boot','pit')))
        # Abrasion through the pale primer by misaligned loads.
        for i in range(17):
            p0=skin(rng.uniform(7.25,8.12),rng.choice((-3.09,-1.861,.63)))+n*.047
            chip(f,p0,X+Z*rng.uniform(-.27,.25),Z,rng.uniform(.18,.887),rng.uniform(.015,.066),
                 rng.choice(('wash','oxide','dull','boot')),rng)
        # Thin dark heads beneath the retainer, broad streaks at exposed joints.
        for j,z in enumerate((10.84,16.92)):
            for k in (-3,-2,-1,0,1,2,3):
                if (j,k) in ((0,-3),(1,1),(1,0),(0,2)):continue
                cx=k*(1.26-.18*(z-6.68)/14.82)
                for h in SIDES:
                    p0=skin(z-.163,cx+h*.113)
                    runout(f,p0,X,-Z+n*.00121,n,rng.uniform(.079,.19),rng.uniform(.83,2.411+1.55*j),rng,
                           ('wash','stain','leak') if k%3 else ('stain','oxide','dirty'))
                chip(f,skin(z-.42,cx)+n*.049,X,-Z,.178,.151,'peel',rng)

    # Low-contrast voltage plate and old replacement record
    a.box('graphite',p-Z*.481+n*.066,(.494,.016,.22))
    for k in range(4):
        b.box('edge',p-Z*(.431+k*.038)+n*.076-X*.04,(.291-.052*k,.005,.013))
    for j,(z,u,w,h) in enumerate(((16.819,-2.742,.18,3.76),(16.825,-2.49,.079,2.211),
                    (10.728,2.127,.144,1.964))):
        p=skin(z,u)
        a.box('pit',p+n*.02,(.18,.051,.132))
        leach(f,p,X,-Z+n*.00121,n,w,h,SEED+j+t*12)
    # Faded clearance paint at the ends, lost at impact height
    for k in SIDES:
        centre=x+3.93*k
        q=V((centre,y,8.81))+n*.171
        a.prism('joint',q,X,Z,octagon(.456,4.036,.119),.041)
        for j in range(6):
            c=q+n*.022+Z*(j*.608-1.56)
            # Rubber and steel have picked off different amounts of the stripe
            # at different heights. Preserve the diagonal registration underneath.
            if t<0:
                a.prism('bleach' if j!=0 else 'boot',c,X,Z,[(-.216,-.197),(.216,.024),(.216,.217),(-.216,.0)],.006)
            else:
                line=X+Z*.511
                for h in range(23):
                    lo=rng.uniform(.025,.133)*(1.62 if j<2 else .68)
                    hi=.193-rng.uniform(.0,.057)
                    if lo>hi or rng.random()<(.21 if j<2 else .062):continue
                    r=c+line*(h/23-.5)*.432-Z*.096
                    f.add([r+Z*lo,r+Z*hi,r+Z*hi+line*.0192,r+Z*lo*.818+line*.0192],
                          [(0,1,2,3)],rng.choice(('bleach','stain','bleach')) if j else 'boot')
        for h in SIDES:stud(b,q+n*.017+Z*1.86*h,n,.031,'steel',False)
    # Stud nuts sit in milled pockets through the ends of the two laminated
    # ridges. There is only 26 mm outboard of the flange to their rub line.
    for h in SIDES:
        for j in range(7):
            q=V((x+h*(.393+j*.638),y,6.626))+n*.209
            b.rod('ink',q,q+n*.016,.081,12)
            b.rod('steel' if j not in (2,3) else 'edge',q+n*.014,q+n*.031,.061,6,False,angle=rng.random())
            b.rod('graphite',q+n*.028,q+n*.034,.023,6)
        r=V((x+h*4.391,y,6.742))
        a.prism('joint',r,X*h,Z,[(-.377,-.112),(.18,-.112),(.18,.049),(-.296,.68),(-.377,.68)],.343)
        b.rod('steel',r+n*.152-X*h*.136+Z*.118,r+n*.222-X*h*.136+Z*.118,.083,6)
        for i in range(6):
            p=V((x+h*3.93,y,7.258+i*.608))+n*.209
            chip(f,p+Z*rng.uniform(-.049,.076),X+Z*.49,Z,.408,rng.uniform(.009,.047),
                 'steel' if i==3 else 'pit',rng)
        p=V((x+h*4.76,y,6.238))
        b.rod('joint',p,p+Z*.071,.123,10)
        b.rod('edge',p+Z*.07,p+Z*.103,.094,6)
    for j in (-3,-2,0,1,3):
        r=skin(8.909,1.224*j)+n*.048
        for i in range(4):
            p=r+Z*(i*.122+rng.uniform(-.048,.023))+X*.007
            chip(f,p,X+Z*.12,Z,.151,rng.uniform(.032,.086),
                 'edge' if i==1 else 'leak',rng)
    p=skin(7.742,-.614)+n*.042
    a.prism('steel',p,X,Z,[(-.339,-.196),(.128,-.196),(.348,-.036),(.348,.179),(-.339,.179)],.016)
    for j in SIDES:
        for h in SIDES:
            v=p+X*.214*j+Z*.105*h
            b.rod('ink',v+n*.007,v+n*.019,.035,6)
    for h in (0,1,2):
        chip(f,p+n*.013+Z*(h*.045-.07),X+Z*.016,Z,.485,.02,'alloy' if h==1 else 'pit',rng)
    a.done('West lintel stiffeners and strike liner',.005)
    b.done('Recessed services and tension screws')
    f.done('West door scuffs and scupper leaks')

def knees(s):
    """Flaring corner plates ease the load around the overhead opening."""
    a,b=Parts(),Parts()
    for t in SIDES:
        x=PORTAL[0][1]*s
        for j in (-1,0,1):
            c=V((x+j*2.27,t*10,21.56))
            a.prism('steel',c,Y*t,Z,[(-3.38,.29),(.87,-.27),(1.57,-.27),(1.53,2.3),(-.8,1.2)],.196)
            a.bar('wash',c-Y*t*3.35+Z*.29,c+Y*t*.88-Z*.27,.41,.128)
            for k in SIDES:
                p=c+Y*t*.52+Z*.078+X*k*.095
                for h in range(4):
                    b.rod('edge',p,p+X*k*.041,.071,6)
                    p=p-Y*t*.485+Z*.063
        if s<0:foot_skin(t)
    a.done('Haunches over west and east openings',.017)
    b.done('Haunch pins')

def ribs(s,t):
    a,j,f=Parts(),Parts(),Parts()
    g=Parts();rng=random.Random(SEED+11*s+20*t)
    for i,(za,zb) in enumerate(zip((22.43,34,110,177),(34,110,177,199.72))):
        zs=[za]
        if i in (1,2):
            for lo,hi in zip(BAYS,BAYS[1:]):
                if lo<za or hi>zb:continue
                z=lo+(hi-lo)*rng.uniform(.39,.58)
                zs.extend((z,hi))
                # A field weld mid-bay, shallower than the node collars.
                g.loft('wash',[rib_loop(s,t,z+step,.128) for step in (-.121,.114)])
                g.loft('steel',[rib_loop(s,t,z+step,.191) for step in (-.121,-.047)])
                w=section(z)[1]
                q=chord(s,t,z)-Y*w*.1625
                g.box('steel' if rng.random()<.68 else 'wash',q-Y*.071,(w*.32,.103,.525))
                for j1 in SIDES:
                    g.box('shell',q-Y*.131+X*w*.104*j1,(.191,.07,.196))
                p=chord(s,t,hi-.079*section(hi)[1])-Y*.1625*section(hi-.079*section(hi)[1])[1]
                direction=(q-p).normalized()
                normal=direction.cross(X).normalized()
                # Broad scupper wash, split at the toe. Narrower marks vanish here.
                for jj in range(rng.choice((1,1,2))):
                    start=p+X*rng.uniform(-.164,.185)*w+normal*.007
                    length=rng.uniform(1.58,5.43)
                    width=rng.uniform(.104,.28)
                    for k,m in enumerate(('cloud','wash' if jj==0 else 'stain')):
                        v=start+normal*k*.005
                        h=width*(1-.55*k)
                        g.add([v-X*h,v+X*h,v+X*.49*h+direction*length*.64,
                               v+direction*length,v-X*.67*h+direction*(.3*length)],[(0,1,2,3,4)],m)
        else:zs.append(zb)
        # One continuous shell. Different shop batches either side of each weld.
        a.loft('shell',[rib_loop(s,t,z) for z in zs])
        for ii in range(len(zs)-1):
            if len(zs)==2:break
            j0=len(a.mi)-2-8*(ii+1)
            m=rng.choice(('shell','cloud','mist','shell','shell','cloud'))
            a.mi[j0:j0+8]=[a.slots.setdefault(m,len(a.slots))]*8
        for h in SIDES:
            def rail(z):
                w=section(z)[1]; return chord(s,t,z)+V((h*w*.204,t*w*.164,0))
            j.bar('edge',rail(za),rail(zb),.17 if i==3 else .23,.11)
    for i,z in enumerate(BAYS):
        w=section(z)[1]
        if i==0:z+=.5
        elif i==10:z-=.95
        h=.142*w
        for offset,width,delta,m in [(0,h,.15,'wash'),(-h*.44,.125,.31,'joint'),(h*.44,.1,.29,'steel')]:
            j.loft(m,[rib_loop(s,t,z+offset+k*width/2,delta) for k in SIDES])
        for e in SIDES:
            p=chord(s,t,z)+X*(e*(.32*w+.107))
            f.box('alloy' if (i,s,t)==(9,1,-1) else 'steel',p,(.088,w*.19,h*1.34))
            for v in SIDES:
                for k in (-1,0,1):
                    u=p+Y*(v*.063*w)+Z*(k*h*.46)+X*e*.04
                    f.rod('joint',u,u+X*e*.066,.06,6)
    g.done('Field welds below crown')
    a.done('Tapered chord',.035,2);j.done('Welded stringers and collars',.012);f.done('Stepped splice fishplates')

def truss(s):
    a,b=Parts(),Parts()
    for i in range(N_BRACES):
        lo,hi=BAYS[i:i+2]
        t=1 if i%2==0 else -1
        p=chord(s,t,lo);q=chord(s,-t,hi)
        u,v,n=basis(q-p,X)
        w=section(lo)[1]
        a.bar('wash',p,q,w*.148,w*.151)
        for k in SIDES:
            off=u*k*w*.077
            a.bar('edge',p+off,q+off,.086,w*.183)
        for c,d in [(p,q),(q,p)]:
            a.bar('steel',c,c.lerp(d,.14),w*.188,w*.206)
    for z in TIE_Z[:N_DIAPHRAGMS]:
        x,w,d=section(z)
        for k in SIDES:
            p=V((s*x+k*w*.202,0,z))
            b.box('steel',p,(.15,d*.86,w*.151))
            for h in SIDES:b.box('shell',p+Z*(h*w*.071),(.48,d*.86,.118))
        for j in range(2):
            b.bar('wash',(s*x-.202*w,-d*.37+j*d*.37,z),(s*x+.202*w,j*d*.37,z),.19,.21)
        b.box('joint',(s*x,0,z),(w*.435,.24,w*.139))
    a.done('Warren braces',.019);b.done('Open diaphragms',.014)

# --- additions read principally across the harbour --------------------------
def gussets(s):
    """Knee-plates gather the load of each diagonal into the box chord.
    On the lower bays, backed with tapered weldments at the fold."""
    a,b,c=Parts(),Parts(),Parts()
    for i,(lo,hi) in enumerate(zip(BAYS,BAYS[1:])):
        t=(-1)**i
        p=chord(s,t,lo);q=chord(s,-t,hi)
        w=section(lo)[1]
        u,v,n=basis(q-p,X)
        for end,pt in ((1,p),(-1,q)):
            d=end*n
            r=pt+d*min(.131*(p-q).length,.505*w)
            for k in SIDES:
                heel=r+u*k*w*.093
                # Shaped cover tapers into diagonal shoe, not a rectangular cap.
                poly=[(-.268,-.095),(.025,-.095),(.069,-.05),
                      (.063,.045),(-.046,.093),(-.265,.114)]
                a.prism('steel',heel,d,v,[(x*w,y*w) for x,y in poly],.088)
                for j in range(3):
                    for h in SIDES:
                        o=heel-d*w*(j*.067+.013)+v*h*w*.051
                        b.rod('joint',o+u*k*.035,o+u*k*.124,w*.009,6)
            r2=pt+d*.14*(p-q).length
            a.bar('shell',r2-d*.17,r2+d*.049,.204*w,.213*w,u)
            a.bar('joint',r2+d*.043,r2+d*.169,.187*w,.198*w,u)
        # Tiny weld splices break the broad sides around the longer fabricated boxes.
        if i in (2,5,7,8):
            c.bar('steel',p.lerp(q,.399),p.lerp(q,.416),w*.181,w*.189,u)
            c.bar('edge',p.lerp(q,.416),p.lerp(q,.421),w*.185,w*.193,u)
    for z in TIE_Z[:N_DIAPHRAGMS]:
        x,w,d=section(z)
        for t in SIDES:
            p=chord(s,t,z)
            for k in SIDES:
                q=p+X*k*w*.20
                # The lower liners stay above the doorway.
                a.prism('steel',q,-Y*t,Z,
                        [(w*.05,-.093*w),(w*.368,-.075*w),(.368*w,.069*w),
                         (.185*w,.217*w),(.05*w,.202*w)],.178)
                b.bar('alloy',q-Y*t*w*.16+Z*.225*w,q-Y*t*.39*w+Z*.081*w,.292,.097)
        for k in SIDES:
            for j in range(-2,3):
                b.box('steel',(x*s+k*w*.202,j*d*.109,z),(.37,.082,w*.132))
    a.done('Shaped heel stiffeners',.013)
    b.done('Knee heads and web stiffeners');c.done('Shop collars')

def rail_run(a,start,end,m='bleach',high=1.146,posts=True):
    p,q=V(start),V(end)
    count=max(1,math.ceil((p-q).length/1.65))
    if posts:
        for j in range(count+1):
            u=p.lerp(q,j/count)
            a.bar('edge',u-Z*.06,u+Z*high,.056,.059)
    for h in (.5*high,high):
        a.bar(m,p+Z*h,q+Z*h,.063,.063)
    a.bar('wash',p+Z*.095,q+Z*.095,.165,.047,Z)

def tech_access(s):
    """One side gets a service hoist. Raised runnels and a restrained return
    on the opposite rib keep the reflected outline different."""
    a,b=Parts(),Parts()
    def outer(z):
        w=section(z)[1]
        return chord(s,1,z)+X*s*(w*.32+.45)+Y*.281
    for z in LANDINGS:
        w=section(z)[1]
        p=outer(z);q=chord(s,-1,z)+X*s*(w*.32+.345)+Y*2.73
        a.bar('steel',q,p,1.623,.189)
        a.bar('ink',q-Z*.123,p-Z*.123,1.738,.113)
        for j in SIDES:
            lo=q+X*j*.816+Z*.092;hi=p+X*j*.816+Z*.092
            rail_run(a,lo,hi,'edge' if z!=110 else 'bleach')
            a.bar('steel',lo-Z*.307,hi-Z*.307,.15,.364)
        # The inboard chord of the access truss runs down to both knees.
        high=p-X*s*.827-Z*1.167;low=q-X*s*.827-Z*1.167
        a.bar('steel',high,low,.193,.195)
        a.bar('steel',low,chord(s,-1,z-1.18),.272,.211)
        a.bar('steel',high,chord(s,1,z-1.18),.262,.198)
        for j in range(5):
            r=p.lerp(q,j/4);u=high.lerp(low,j/4)
            a.bar('joint',r+X*s*.689-Z*.251,u,.164,.127)
            a.bar('steel',u,r-X*s*.814-Z*.117,.131,.105)
        for j in range(8):
            top=p.lerp(q,(j+(j%2))/8)-X*s*.805-Z*.212
            a.bar('steel',top,high.lerp(low,(j+1-j%2)/8),.08,.122)
        # A restrained return hangs under the walk, clear of rigging sheaves.
        def line(pt):return pt+X*s*.53-Z*.39
        for j in range(2):
            path=[]
            for k in range(25):
                f=k/24
                path.append(line(p.lerp(q,f))-Z*(.164+j*.118+(.306+j*.133)*abs(sin(pi*f*2))))
            b.pipe('cord' if j==0 else 'steel',path,.044,6)
        for k in range(3):
            v=line(p.lerp(q,k*.5))
            a.box('joint',v-Z*.098,(.195,.198,.572))
            a.box('wash',v-Z*.323,(.21,.214,.093))
        a.box('steel',p-Y*.176-X*s*1.072-Z*.261,(1.331,1.17,.49))
        if s>0:
            rail_run(a,p-X*.793+Z*.09,p+X*.793+Z*.09,'edge')
            b.box('wash',p-Y*.54+Z*.641,(.92,.47,1.09))
        else:
            # Walk continues around the north face to the hoist gate.
            r=p+Y*min(1.59,10.334-p.y)
            a.box('joint',r+X*.723-Z*.056,(2.82,3.231,.297))
            rail_run(a,p-X*.667+Z*.094,r-X*.667+Y*1.58+Z*.094)
            rail_run(a,r-X*.667+Y*1.58+Z*.094,r+X*1.928+Y*1.58+Z*.094)
            for k in SIDES:
                a.bar('steel',r+Y*1.32+X*(.744+k*1.119)-Z*.173,
                      p+X*(1.41+k*.667)-Z*2.42,.184,.237)
    a.done('Outside access ledges')
    b.done('Panel and return lines')
    if s<0:hoist()

def intermediate_landings(s):
    """Small folded rests on the outboard ladders. Gates face the cage.
    A few shadow lines under the level ties convey the width of the steel."""
    a=Parts();rng=random.Random(SEED+7*s)
    for j,z in enumerate((68.4,87.23,136.32,156.65) if s<0 else (71.2,92.66,128.8,143.06)):
        w=section(z)[1]
        q=chord(s,-1,z)+X*s*(w*.32+.483)+Y*.51
        depth=rng.uniform(1.48,2.16)
        width=rng.uniform(1.186,1.638)
        p=q+Y*depth*.5
        a.box('joint',p-Z*.11,(width,depth,.228))
        a.box('wash',p-Z*.047,(width+.049,depth+.085,.124))
        for i in SIDES:
            r=p+Y*i*depth*.42+X*s*.39*width
            a.bar('steel',r-Z*.087,r-X*s*1.465-Z*1.318,.133,.113)
        b=q+X*s*width*.476
        c=b+Y*depth
        rail_run(a,b,c,'bleach' if j==1 else 'edge',1.108)
        rail_run(a,c,c-X*s*width*.953,'edge',1.108)
        if (s,j) not in ((1,0),(-1,3)):
            loc=p-X*s*.264+Y*depth*.24+Z*.598
            a.box('joint',loc,(.441,.93,1.329))
            a.box('oxide' if j==2 else 'wash',loc+X*s*.243,(.097,.847,1.238))
            a.box('alloy',loc+Z*.663,(.667,1.109,.094))
            a.bar('cord',loc+X*s*.048-Z*.619,loc-Z*1.201,.122)
            a.bar('cord',loc-Z*1.201,loc-X*s*.624-Z*1.37,.12)
    # Restrained conductors in the lee of the upper and lower diaphragm flanges.
    for z in ((91.,160.5) if s<0 else (53.,127.)):
        x,w,d=section(z)
        p=V((s*x-.204*w,-.367*d,z-w*.083))
        q=p+Y*d*.734
        for j in range(2):
            steps=[]
            for i in range(15):
                t=i/14
                steps.append(p.lerp(q,t)+X*(.173*j)-Z*((.64+.17*j)*4*t*(1-t)+.195))
            a.pipe('steel' if j else 'cord',steps,.065 if j else .091,6)
        for r in (p,q):
            a.box('steel',r-Z*.081,(.483,.339,.722))
    a.done('Rest gates, fuse cabinets and restrained returns')


def hoist():
    a,b=Parts(),Parts()
    def rack(z):
        w=section(z)[1]
        return chord(-1,1,z)+Y*(w*.1625+.636)-X*.928
    for z1,z2 in ((50.8,110),(110,177),(177,181.95)):
        for i in SIDES:
            r,r1=(rack(z)+X*i*.479 for z in (z1,z2))
            a.bar('joint',r,r1,.14,.273)
            a.bar('alloy',r+Y*.159,r1+Y*.159,.228,.075)
        a.bar('ink',rack(z1),rack(z2),.185,.19)
        n=max(1,round((z2-z1)/3.14))
        for j in range(n):
            p=rack(z1+(j+.5)*(z2-z1)/n)
            a.box('wash',p-Y*.17,(1.34,.172,.198))
            for k in SIDES:
                a.bar('steel',p-Y*.18+X*k*.565,p-Y*.793+X*k*.565-Z*.331,.12,.13)
    p=rack(181.954)
    b.box('steel',p-Z*.21,(2.267,2.02,.414))
    b.box('joint',p+Z*.277,(1.86,1.539,.632))
    b.rod('wash',p-X*.936+Z*.575,p+X*.336+Z*.575,.558,16)
    for i in SIDES:
        a.rod('alloy',p+X*i*.52+Z*.54,p+X*i*.641+Z*.54,.654,16)
    # Small weather cab at the middle landing, its guard in the folded position
    q=rack(LANDINGS[1])+Y*1.032
    for z,dim,m in ((.08,(2.22,1.85,.25),'joint'),(.84,(2.,1.668,1.417),'oxide'),
                    (2.006,(1.872,1.56,1.096),'ink'),(2.743,(2.073,1.71,.446),'wash'),
                    (2.989,(2.195,1.77,.085),'alloy')):
        b.box(m,q+Z*z,dim)
    for i in SIDES:
        for j in SIDES:
            a.box('steel',q+X*i*.955+Y*j*.768+Z*1.69,(.136,.145,2.52))
        a.box('bleach',q+X*i+Z*1.041,(.06,1.551,.16))
        for z in (-.36,3.39):
            a.rod('joint',q+X*i*.59-Y*.969+Z*z,q+X*i*.373-Y*.969+Z*z,.287,14)
        a.box('joint',q+X*i*.386-Y*.754+Z*1.609,(.191,.266,4.476))
        a.rod('cord',q+X*i*.238+Z*3.012-Y*.304,p+X*i*.238+Y*.59,.033,7)
    b.box('joint',q+Y*.818+Z*.871,(1.14,.162,.867))
    for j in range(6):
        a.box('steel',q+Y*.914+Z*(.59+j*.124),(.966,.097,.05))
    a.done('Inclined rack and keeper wheels')
    b.done('Parked maintenance hoist',.026)
def outrigger(s):
    a=Parts()
    seat=V(base.SEATS[s>0])
    # Top bearing surface at z=176, cut face on the gallery seam.
    for k in SIDES:
        b=seat+X*k*.89
        a.bar('steel',b-Z*.34,chord(s,-1,175.66)+X*k*.89,.36,.68)
        a.bar('wash',b+Y*.41-Z*.54,chord(s,-1,170.5)+X*k*.89,.34,.42)
        a.box('alloy',b+Y*.28-Z*.066,(.56,.55,.132))
    a.box('graphite',seat+Y*.24-Z*.427,(2.48,.48,.67))
    a.done('South gallery knees',.024)

def service(s):
    a=Parts()
    def rung(z):
        w=section(z)[1]
        return chord(s,-1,z)+X*s*(w*.32+.345)
    for i,z in enumerate((22.8,34,110,177)):
        end=(34,110,177,199.5)[i]
        for t in SIDES:
            a.bar('edge',rung(z)+t*.26*Y,rung(end)+t*.26*Y,.075,.062)
        count=round((end-z)/.31)
        for k in range(count):
            p=rung(z+(end-z)*k/count)
            a.box('alloy',p,(.039,.54,.039))
        for k in range(round((end-z)/1.75)):
            p=rung(z+(end-z)*(k+.45)/round((end-z)/1.75))
            for t in SIDES:
                a.bar('steel',p+Y*t*.26,p-X*s*.47+Y*t*.26,.074,.058,Z)
            path=[p+X*s*(.19+.44*cos(j*pi/8))+Y*.435*sin(j*pi/8) for j in range(-5,6)]
            for c,d in zip(path,path[1:]):a.bar('edge',c,d,.063,.028,Z)
        for j in (-3,0,3):
            off=X*s*(.19+.44*cos(j*pi/8))+Y*.435*sin(j*pi/8)
            a.bar('steel',rung(z)+off,rung(end)+off,.037,.047)
    a.done('Caged service ladder')
    for z in LANDINGS:
        a=Parts();p=rung(z)
        a.box('joint',p+Y*1.57-Z*.09,(1.94,2.36,.18))
        for k in SIDES:
            a.bar('steel',p+X*s*.85+Y*(1.56+k*.98),p-X*s*.53+Y*(1.56+k*.98)-Z*1.62,.099,.153)
        path=[p+X*x+Y*y for x,y in ((-.94*s,.42),(-.94*s,2.72),(0,2.72),(.94*s,2.72),(.94*s,1.48),(.94*s,.42))]
        for c in path:a.rod('steel',c,c+Z*1.12,.033,8)
        for k in (.56,1.1):a.pipe('bleach' if z>170 else 'edge',[c+Z*k for c in path],.033,8)
        a.done('Refuge')

def oil_print(a,p,ex,ey,inner,outer,seed,lobes=26):
    """Oil forced out behind a washer. The fan of dust follows the flats."""
    rng=random.Random(seed)
    pts=[];faces=[]
    for i in range(lobes):
        f=tau*i/lobes
        d=ex*cos(f)+ey*sin(f)
        r=inner+(outer-inner)*(.53+.22*sin(3*f+seed)+rng.uniform(-.18,.25))
        pts.extend((p+d*inner,p+d*r))
        j=(2*i+2)%(lobes*2)
        faces.append((2*i,2*i+1,j+1,j))
    a.add(pts,faces,'grease')

def tread(a,m,p,lo,hi,r):
    # Rolled shoulder leaves a narrow specular rim against the black separators.
    rim=[X*cos(tau*j/48)-Z*sin(tau*j/48) for j in range(48)]
    a.loft(m,[[p+Y*v+u*rad for u in rim] for v,rad in
              ((lo,r-.018),(lo+.012,r),(hi-.011,r),(hi,r-.015))],True)

def loom(a,c,side,t):
    """Service takeoff on the east return. Capped test lead in a loose sling,
    with a strain relief at the source. This is separate from the oil lines."""
    start=c+X*side*1.11+Y*.584-Z*1.285
    target=c+X*side*2.855+Y*.26-Z*1.292
    controls=[start,start-Z*.69,start+X*.49-Z*.92+Y*.26,
              start+X*1.11-Z*.876+Y*.192,target-X*.363-Z*.294,target-X*.106-Z*.63,target]
    path=bezier_path(controls,11)
    a.pipe('cord',path,.031,8)
    for i in (1,2,4,16,19,20):
        a.rod('flax' if i in (4,16) else 'dull',path[i],path[i+1],.043,10)
    a.rod('zinc',start+Z*.051,start-Z*.085,.07,6)
    a.rod('steel',target+Z*.108,target-Z*.094,.063,8)
    p=path[12]
    a.rod('cord',p,p+X*.105-Z*.279,.032,10)
    a.rod('dull',p+X*.065-Z*.173,p+X*.114-Z*.305,.058,12)
    a.rod('boot',p+X*.112-Z*.30,p+X*.135-Z*.36,.064,12)
    a.rod('flax',p+X*.11-Z*.29,p+X*.116-Z*.307,.066,12)


def roller(s,p,k,t,a,b,d):
    """Split backup tyre. Arc tangent at exactly |X|=5 metres.
    Fixed cast cheek, lock plate, oil seal, clamping nut, grease port."""
    R=abs(p.x)-base.THROAT[0]*.5
    hub='steel' if s*t==1 else 'alloy'
    b.rod('ink',p-Y*.364,p+Y*.364,R-.024,48)
    for lo,hi,m in ((-.358,-.295,'alloy'),(-.282,-.101,'steel'),
                    (-.084,.103,'fresh' if (s,t,k)==(1,-1,-1) else 'edge'),
                    (.117,.28,'joint'),(.291,.36,'alloy')):
        if -.1<lo<0:m='scoured' if s<0 or k>0 else 'zinc'
        if lo==-.282 and (s,t,k)==(1,1,-1):m='recoat'
        tread(b,m,p,lo,hi,R)
    for r,depth,m in [(.46,.796,'alloy'),(.324,.894,'joint'),(.22,1.48,'edge')]:
        b.rod(m,p-Y*depth/2,p+Y*depth/2,r,36)
    for j in SIDES:
        q=p+Y*j*.574
        serviced=(s,t,k)==(1,-1,-1)
        a.prism('recoat' if serviced else 'dull' if t<0 else 'wash',q,X,Z,octagon(.92,.82,.195),.183)
        oil_print(b,q+Y*j*.093,X,Z,.231,.368,int(771+13*j+18*s+5*t+17*k))
        a.box('wash',q+X*s*.514,(.56,.176,.76))
        b.rod('ink',q,q+Y*j*.149,.251,28)
        if (s,t,k,j)==(1,-1,-1,-1):
            # Older cap is off, exposing the keyed sleeve in its oily recess.
            b.rod('bronze',q+Y*j*.147,q+Y*j*.178,.158,22)
            b.rod('grease',q+Y*j*.177,q+Y*j*.181,.109,18)
            b.rod('steel',q+Y*j*.18,q+Y*j*.2,.069,6,False)
        else:
            b.rod('zinc' if serviced else 'alloy',q+Y*j*.147,q+Y*j*.22,.166,6,angle=p.z)
            b.rod('joint',q+Y*j*.219,q+Y*j*.247,.099,18)
            b.rod('ink',q+Y*j*.242,q+Y*j*.253,.049,6,False,angle=p.z)
        # Anti-rotation bar and a pair of smaller lock nuts
        d.box(hub,q+X*s*.21+Y*j*.142,(.088,.117,.478))
        for h in SIDES:
            r=q+X*s*.211+Y*j*.192+Z*.183*h
            b.rod('ink',r,r+Y*j*.054,.036,6)
            r=q-X*s*.29+Y*j*.09+Z*.167*h
            b.rod('edge',r,r+Y*j*.049,.042,6)
        if k<0:
            d.box('joint',q+X*s*.049-Z*.399,(.453,.164,.09))
            r=q+X*.112*s-Z*.437
            d.rod('bronze',r,r-Z*.058,.053,6)
            b.rod('steel',r-Z*.052,r-Z*.107,.028,10)
            path=[r-Z*.09,r-Z*.195+X*.022*s,r-Z*.248+X*.182*s,
                  r-Z*.239+X*.39*s,r-Z*.229+X*.533*s,r-Z*.178+X*.651*s,r-Z*.148+X*.77*s]
            b.pipe('copper' if t<0 else 'steel',bezier_path(path,7),.022,8)

def guides(s):
    a,b,d,f=Parts(),Parts(),Parts(),Parts()
    gx,gy,gz=base.GUIDES[s>0]
    for t in SIDES:
        c=V((gx+s*.28,gy+t*1.36,gz))
        for k in SIDES[:N_ROLLERS]:roller(s,c+k*Z*.594,k,t,a,b,d)
        if (s,t)==(1,1):loom(f,c,s,t)
        a.box('joint',c+X*s*.81,(.43,1.55,2.36))
        for j in SIDES:
            a.box('flax' if t==1 and s<0 else 'bleach',c+X*s*.776+Y*j*.644,(.52,.23,2.41))
        a.box('graphite',c+X*s*1.075,(.16,1.62,2.25))
        # Load stop, air gap for checking retreat, retaining screws
        p=c+X*.94*s-Z*1.207
        d.prism('wash',p,X,Y,octagon(.684,1.735,.116),.126)
        sole={(-1,1):'salt',(1,-1):'recoat',(1,1):'flax',(-1,-1):'wash'}[s,t]
        d.prism(sole,p-Z*.078,X,Y,octagon(.609,1.631,.106),.057)
        for h in SIDES:
            for j in (-1,0,1):
                r=p+X*s*.228*h+Y*j*.528-Z*.111
                stud(b,r,-Z,.043,'alloy',False,phi=j+.45)
            q=p+Y*.285*h
            d.box('edge',q-Z*.108,(.313,.092,.054))
        d.box('ink',p-Z*.114,(.261,.309,.05))
        d.box('badges' if t<0 else 'bronze',p-Z*.145,(.07,.187,.013))
        for i in range(-2,3):
            f.box('edge',p-Z*.143+X*.088+Y*(i*.049),(.027 if i else .049,.015,.009))
        # Enamel index tab. The replacement shoe still has its shipping lacquer.
        f.prism('lead' if s*t>0 else 'flax',p-Z*.153,X,Y,[(-.121,-.046),(-.016,.0),(-.121,.046)],.009)
        for j in SIDES:
            for y in SIDES:
                tip=p+X*.228*j+Y*.528*y-Z*.108
                oil_print(f,tip,X,Y,.05,.104,SEED+int(p.x*10+7*j+11*y+t))

        # Ram with telescoping bright section and hose couplings below.
        r=c+X*.916*s-Z*.622
        for j in SIDES:
            q=r+Y*.493*j
            f.rod('zinc' if j<0 else 'scoured',q+X*s*.322,q+X*s*1.39,.095,16)
            for x0,l,m,rad in ((.702,.046,'grease',.099),(.779,.073,'dull',.157),(.888,.12,'recoat',.162),
                     (.985,.032,'ink',.167),(1.51,.078,'flax' if s==1 and t<0 else 'steel',.157)):
                f.rod(m,q+X*s*x0,q+X*s*(x0+l),rad,16)
            f.rod('ivory' if s*t==-1 or j<0 else 'shell',q+X*s*.804,q+X*s*2.12,.154,20)
            for x in (.83,1.11,1.871):
                band=('zinc' if x==.83 else ('bronze' if t>0 else 'wash') if x==1.11 else 'steel')
                f.rod(band,q+X*s*x,q+X*s*(x+.096),.196,16)
        q=r+X*s*1.988+Z*.018
        a.box('steel',q,(.366,1.535,1.159))
        d.box('wash',q-Z*.588,(.421,1.612,.088))
        f.box('joint',q-Z*.608,(.221,1.436,.129))
        for j in SIDES:
            d.bar('steel',q+Y*j*.641+Z*.413,q+Y*j*.641+X*s*.644-Z*.112,.126,.124)
            stud(f,q+Y*j*.669-Z*.627,-Z,.046,'alloy',True)
        for i in range(2):
            q0=r+X*s*1.34+Y*(.49-.984*i)
            r0=c-Z*1.36+X*s*1.163+Y*(.447-.89*i)
            d.rod('bronze',q0-Z*.103,q0-Z*.217,.066,6)
            rand=random.Random(SEED+23*i-4*t-17*s)
            droop=rand.uniform(.076,.393)+(.13 if (s,t,i)==(1,1,0) else 0)
            bow=rand.uniform(.126,.318)
            cur=bezier_path([q0-Z*.172,q0-Z*.478+X*s*bow,q0+X*s*bow-Z*(.88+droop)+Y*t*.102,
                  r0+X*s*.553-Z*droop,r0+X*s*.126-Z*droop,r0-X*s*.082-Z*.093,r0+Z*.02],11)
            jacket='cord' if i else ('bootleg' if s<0 else 'dull')
            f.pipe(jacket,cur,.039 if i else .042,9)
            for j in (0,1,18,19,20,21):
                f.rod('bronze' if j==19 else 'zinc' if j in (1,21) else 'steel',cur[j],cur[j+1],.063 if j in (1,21) else .055,10)
            if i and t>0:
                start=rand.choice((6,8,10))
                for j in range(start,start+4):
                    f.rod('flax' if j in (start,start+3) else 'bootleg',cur[j],cur[j+1],.046,9)
            for j in (2,16 if i else 17):
                f.rod('graphite' if i else 'steel',cur[j],cur[j+1],.051,10)
            f.rod('recoat',r0-Z*.064,r0+Z*.079,.072,8)
        # Recessed travel indicator. A wide witness, no operational lamps here.
        q=c+Y*t*.808+X*s*.787
        d.box('graphite',q,(.343,.139,1.616))
        f.box('alloy',q+Y*t*.075,(.242,.024,1.289))
        for i in range(6):
            f.box('joint',q+X*.06*s+Y*t*.092+Z*(.182*i-.433),(.094,.018,.046))
        d.box('bleach',q+Y*t*.105-Z*.571,(.224,.085,.135))
    a.done('Retracted snubber cheeks',.029,2)
    b.done('Backup roller treads and axles')
    d.done('Snubber shoes',.008)
    f.done('Travel rams and hoses')

# --- field fittings ----------------------------------------------------------
def stud(a,p,n,r=.043,mat='alloy',nut=True,phi=0.):
    """Dimensions follow wrench radius. p is the seating surface."""
    p=V(p)
    a.rod('graphite',p-n*.004,p+n*(r*.33),r*1.39,12)
    a.rod(mat,p+n*(r*.3),p+n*(r*1.08),r,6,angle=phi)
    if nut:
        a.rod('steel',p+n*r,p+n*(r*1.54),r*.579,10)

def chip(a,c,u,v,length,h,m,rand):
    # Ragged exposed edge rather than an evenly eroded whole plate
    n=rand.randrange(6,14)
    for j in range(n):
        p=V(c)+u*(length*((j+rand.random()*.25)/n-.5))
        q=length*rand.uniform(.32,1.58)/n
        if not rand.randrange(10):continue
        h1=h*rand.uniform(.3,1.1)
        a.add([p-v*h1*.15,p+u*q-v*h1*.13,p+u*q*.79+v*h1*.74,
               p+u*q*.42+v*h1,p-u*q*.17+v*h1*.45],[(0,1,2,3,4)],m)

def tongue(a,centre,axis,normal,halfspan,r,thickness,mat):
    """Round-ended clevis plate."""
    across=normal.cross(axis).normalized()
    profile=[(-halfspan,-r)]+[(r*cos(i*pi/12),r*sin(i*pi/12)) for i in range(-6,7)]+[(-halfspan,r)]
    a.prism(mat,centre,axis,across,profile,thickness)

def nut(a,b,p,n,phase,witness):
    # Rounded lands at the two ends of the six flats.
    u,v,axis=basis(n)
    def radial(theta):return u*cos(theta)+v*sin(theta)
    a.loft('joint',[[p+n*offset+radial(phase+j*pi/3)*radius for j in range(6)]
                    for offset,radius in ((.352,.166),(.365,.179),(.473,.179),(.495,.158))])
    if not witness:return
    view=-Z-X*(.61 if p.x>0 else -.61)
    angle=max((phase+pi*(j+.5)/3 for j in range(6)),key=lambda ang:radial(ang).dot(view))
    w=radial(angle)
    # A chalk witness continues over the flat, across the washer and onto paint.
    for hi,r0,r1 in ((.607,.004,.089),(.497,.118,.147),(.358,.164,.214),(.331,.222,.251),(.296,.251,.321)):
        b.bar('chalk',p+n*hi+w*r0,p+n*hi+w*r1,.004,.037,n)
    b.bar('chalk',p+n*.358+w*.157,p+n*.475+w*.157,.005,.038,w)
    b.bar('chalk',p+n*.472+w*.157,p+n*.495+w*.139,.005,.038,w)
    b.bar('chalk',p+n*.498+w*.118,p+n*.585+w*.118,.005,.033,w)

def scar_lip(a,p,d,normal,seed):
    # Subsequent paint failed round the rolled cheek. A few steel islands
    # straddle the edge instead of stopping at the edge of the flat.
    rng=random.Random(seed); u=normal.cross(d).normalized()
    for pos,arc in ((-.84,.54),(.62,.31),(-.13,.28),(.12,.106)):
        n=int(arc*28)+2
        for i in range(n):
            theta=pos+arc*i/n
            vec=d*cos(theta)+u*sin(theta)
            vec2=d*cos(theta+arc/n)+u*sin(theta+arc/n)
            m=rng.choice(('leak','pit','peel','oxide','oxide','edge','pit'))
            depth=rng.uniform(.018,.061)
            if rng.random()<.12:continue
            a.add([p+vec*.338+normal*(.135-depth),p+vec2*.338+normal*(.139-depth*.62),
                p+vec2*.338+normal*.065,p+vec*.338+normal*.069],[(0,1,2,3)],m)
            a.add([p+vec*.323+normal*.079,p+vec2*.323+normal*.079,
                p+vec2*(.33-depth*.73)+normal*.079,p+vec*(.33-depth)+normal*.079],[(0,1,2,3)],m)

def lead_bridge(a,b,p,n,s):
    # Replacement bypass on the repaired turnbuckle, restrained under the band.
    # Both eyes go back to clamping screws, not to the skin of the cable.
    u=(-X*s+n*(X*s).dot(n)).normalized()
    v=-Y
    src=p+n*.924
    end=p+n*2.298
    path=[src+u*.236,src+u*.444,src+n*.102+u*.556+v*.031,src+n*.29+u*.541+v*.047,
          src+n*.628+u*.561+v*.123,end-n*.061+u*.267+v*.196,end+u*.195+v*.094]
    pts=bezier_path(path,12);loops=[]
    for i,q in enumerate(pts):
        tangent=pts[min(24,i+1)]-pts[max(0,i-1)]
        w,h,_=basis(tangent,Y+u*.36*sin(i*.319))
        loops.append([q+w*x+h*y for x,y in ((-.041,-.009),(.041,-.009),(.041,.009),(-.041,.009))])
    b.loft('strap',loops)
    for c,tg in ((src,u),(end,(u+v*.43).normalized())):
        a.rod('joint',c+tg*.169,c+tg*.246,.081,12)
        b.rod('bronze',c+tg*.24,c+tg*.279,.071,6)
        b.rod('edge',c+tg*.272,c+tg*.31,.038,10)
        a.bar('bootleg',c+tg*.246-n*.073,c+tg*.246+n*.089,.095,.04,Y)
    for i in (7,8,19):
        a.bar('alloy' if i==7 else 'boot',pts[i],pts[i+1],.087,.028,Y)

def joint(a,b,c,p,d,t,upper,defect,rng):
    # Double shear eye. The pin and crown nut show full thread past the cheek.
    u=Y*t
    tongue(a,p,-d,u,.693,.296,.259,'steel')
    for k in SIDES:
        cast='wash' if upper else 'shell'
        if t<0:
            cast='zinc' if p.x>0 and upper else 'recoat' if upper else 'shell'
            if k>0:oil_print(c,p+u*.295,d,u.cross(d),.237,.341,int(121*p.x+p.z*3))
            if defect and k>0:scar_lip(c,p+u*.216,d,u,int(691*p.x+p.z))
        tongue(a,p+u*(k*.216),d,u,.728,.337,.156,cast)
        b.rod('graphite',p+u*(k*.289),p+u*(k*.33),.253,24)
        b.rod('alloy',p+u*(k*.324),p+u*(k*.356),.219,24)
        nut(b,c,p,u*k,rng.uniform(0,1),k==1 and defect)
    b.rod('ink',p-u*.497,p+u*.594,.112,20)
    for j in range(4):
        b.rod('edge',p+u*(.5+.024*j),p+u*(.514+.024*j),.117,18)
    b.rod('steel',p+u*.59,p+u*.601,.101,20)
    b.rod('ink',p+u*.6,p+u*.605,.029,6)
    if defect:
        local=d.cross(u)*(-1 if p.x<0 else 1)
        chip(c,p+u*.296-local*.297-d*.289,d,local,.434,.047,'leak',rng)
        chip(c,p+u*.297-local*.289-d*.275,d,local,.278,.025,'edge',rng)
        # Oil from the pivot and patchy inhibitor along the jaw sides.
        for i in range(9):
            q=p-d*rng.uniform(.08,.628)+u*rng.uniform(.164,.265)
            chip(c,q+local*.338,d,u,rng.uniform(.061,.242),.032,rng.choice(('edge','peel','oxide','pit')),rng)
    # A pressed retaining strip with the cut end bent back.
    if t<0:
        x=d.cross(u)
        q=p-d*(.344 if upper else .396)
        strip=[q+x*dx+u*dy for dx,dy in ((-.329,-.308),(-.349,-.279),(-.349,.289),(-.322,.309),
              (.309,.309),(.35,.28),(.35,-.28),(.32,-.309),(-.279,-.309),(-.407,-.316))]
        for aa,bb in zip(strip,strip[1:]):
            c.bar('nickel',aa,bb,.046,.016,d)
        c.bar('steel',strip[3]-x*.041,strip[3]+x*.082,.092,.034,d)
    for k in SIDES:
        for y in SIDES:
            stud(b,p-d*.458+u*(k*.298)+d.cross(u)*(.212*y),k*u,.047,'steel',False)
    # Faceted socket, rounded ferrule and weather band
    a.rod('dull' if defect else 'steel',p+d*.455,p+d*.906,.283,8,r2=.217)
    b.rod('edge',p+d*.818,p+d*.925,.25,24)
    b.rod('graphite',p+d*.921,p+d*.948,.223,24)
    b.rod('bronze',p+d*.946,p+d*.976,.222,20)
    for j in range(4):
        b.rod('joint',p+d*(1.02+j*.046),p+d*(1.035+j*.046),.185,18)

def sockets(s,t):
    """The diagonal lock bars under the split header. Pinned at both ends."""
    a,b,c=Parts(),Parts(),Parts()
    rand=random.Random(SEED+4*s+t)
    top=V((s*6.154,t*4.399,196.803));low=V((s*7.546,t*4.399,192.055))
    n=(top-low).normalized()
    for k,p in enumerate((low,top)[:N_SOCKETS]):
        d=-n if k else n
        joint(a,b,c,p,d,t,k,(t<0 and (k==1 or s>0)),rand)
    # The fork root lands on backing steel behind the removable pin.
    a.box('recoat' if (s,t)==(1,-1) else 'steel',top+Z*.373,(.974,.904,.194))
    a.box('wash',low+X*s*.397-Z*.548,(.912,.924,.211))
    a.box('joint',low+X*s*.711-Z*.411,(.212,1.09,.988))
    for k in SIDES:
        for j in SIDES:
            stud(b,top+Z*.273+X*k*.366+Y*j*.349,-Z,.058)
            stud(b,low-Z*.649+X*s*(.333+k*.311)+Y*j*.358,-Z,.055,'steel')
    b.rod('bootleg' if s>0 else 'boot',low+n*.89,top-n*.9,.173,28)
    length=(top-low).length
    # Overlapped spiral serving under the lock bands.
    u,v,n=basis(n,X)
    if t==-1:
        for first,last in [(1.216,length*.442),(length*.659,length-1.211)]:
            turns=round((last-first)/.094)
            loops=[]
            for j in range(turns*15+1):
                f=j/(turns*15)
                direction=u*cos(f*tau*turns)+v*sin(f*tau*turns)
                p=low+n*(first+f*(last-first))
                loops.append([p+direction*r+n*z for r,z in ((.172,0.),(.178,.002),(.179,.013),(.172,.027))])
            b.loft('pit',loops,True)
    for f in (.307,.317,.677,.712):
        p=low.lerp(top,f)
        b.rod('edge',p,p+n*.037,.183,24)
        if f in (.317,.677):
            q=p+Y*t*.179
            a.bar('steel',q-n*.008,q+n*.046,.031,.099,Y)
            b.rod('edge',q+Y*t*.024-X*.033,q+Y*t*.024+X*.071,.021,8)
    # Two locally cut-off tails at the seam in the foreground.
    if t<0:
        if s>0:lead_bridge(a,b,low,n,s)
        p=low.lerp(top,.712)+Y*t*.181
        a.bar('alloy',p,p+X*s*.115+Y*t*.029,.034,.014,n)
    b.rod('scoured' if s>0 else 'nickel',low.lerp(top,.445),low.lerp(top,.652),.189,28)
    if t<0:
        for f in (.453,.628):
            q=low.lerp(top,f)
            b.rod('joint',q,q+n*.022,.195,24)
        # Break the repeating helix with two lengths of changed serving.
        d0,d1=(.344,.398) if s>0 else (.526,.588)
        b.rod('bootleg' if s>0 else 'dull',low.lerp(top,d0),low.lerp(top,d1),.184 if s>0 else .194,24)
        for f in (d0,d1):
            q=low.lerp(top,f)
            b.rod('bronze' if s>0 else 'steel',q,q+n*.02,.197,20)
    for f in (.447,.643):
        p=low.lerp(top,f)
        b.rod('steel',p,p+n*.03,.198,24)
    # The turnbuckle's keeper wire is tensioned around the collar.
    path=[]
    for j in range(27):
        f=j/26
        q=low.lerp(top,.321+f*.359)
        path.append(q+t*Y*(.181+.035*sin(pi*f))+X*s*.043*sin(2*pi*f))
    b.pipe('alloy',path,.008,6)
    a.done('Heel lock forgings',.012,2)
    b.done('Pinned sockets and keeper bolts')
    c.done('Witness chalk and lost primer')

def access_cover(s,t,j,c,a,b,f):
    # Local down in the film is +Y. Imperfectly refitted lids, curled lip.
    rng=random.Random(SEED+4*t+2*s+j)
    p=c-Z*1.331+X*(s*j*1.58)
    a.prism('ink',p,X,Y,octagon(1.166,1.574,.169),.047)
    z=p-Z*.042
    a.prism('edge',z,X,Y,octagon(1.132,1.52,.167),.045)
    z-=Z*.033
    a.prism('steel',z,X,Y,octagon(1.058,1.422,.149),.045)
    roll=rng.uniform(.021,.041)
    poly=octagon(.92,1.261,.133)
    finish='flax' if (s,t,j)==(-1,1,0) else 'dull' if j==1 else 'wash'
    a.loft(finish,[[z+X*x+Y*y-Z*.015 for x,y in poly],
                    [z+X*x+Y*y-Z*(.052+(1 if i in (2,3,4) else -.27)*roll) for i,(x,y) in enumerate(poly)]])
    for k in SIDES:
        for h in SIDES:
            stud(b,z+X*(k*.429)+Y*(h*.648)-Z*.026,-Z,.028,'alloy',False,rng.random())
        p1=z+X*k*.514
        b.rod('joint',p1-Y*.169-Z*.035,p1+Y*.169-Z*.035,.043,12)
        for h in SIDES:
            b.rod('alloy',p1+Y*h*.106-Z*.035,p1+Y*h*.18-Z*.035,.05,12)
        if k*s<0:
            f.box('bronze',p1+X*s*.088-Z*.083,(.191,.137,.038))
            f.box('joint',p1+X*s*.124-Z*.109,(.065,.107,.032))
    for k in SIDES:
        f.box('joint',z+Y*k*.203-Z*.101,(.16,.135,.091))
    b.pipe('alloy',[z+Y*h-Z*d for h,d in ((-.216,.111),(-.216,.189),(-.18,.234),(.18,.234),(.216,.189),(.216,.111))],.031,10)
    f.box('graphite',z+Y*.451-Z*.108,(.45,.166,.053))
    for i in range(4):
        f.box('edge',z+Y*.452+X*(.079*i-.116)-Z*.137,(.041,.089 if i==0 else .057,.011))

def header(s):
    a,b,f,r=Parts(),Parts(),Parts(),Parts()
    # Open Warren spine, capped load paths with local bearing doublers.
    for k in SIDES:
        x=s*(9.18+k*.72)
        for h in SIDES:
            a.box('steel',(x,0,198.52+h*1.023),(.49,8.55,.142))
        for j in range(6):
            y0=(j-3)*1.4
            a.bar('wash',(x,y0,198.52+(-1)**j),(x,y0+1.4,198.52-(-1)**j),.185,.24)
        for y in (-2.68,0,2.68):
            p=V((x,y,197.405))
            f.prism('edge',p,X,Y,octagon(.531,.712,.066),.063)
            for i in SIDES:
                for h in SIDES:stud(r,p+X*.152*i+Y*h*.239-Z*.031,-Z,.048,'steel')
    for t in SIDES:
        c=V((s*8.18,t*3.73,198.54))
        for h in SIDES:
            # Pair of deep flanges and tapered transverse ribs with light between.
            a.prism('shell',c+Z*(h*.838),X,Y,octagon(5.78,2.57,.395),.158)
            a.prism('steel',c+Z*(h*1.032)+X*s*.206,X,Y,octagon(5.41,2.38,.357),.235)
            a.prism('joint',c+Y*h*.682,X,Y,octagon(5.42,.154,.049),1.543)
            for j in range(11):
                p=c+Z*(h*.872)+X*s*(j*.476-2.206)+Y*t*1.276
                r.rod('steel',p,p+Y*t*.041,.053,6)
        # Stagger stiffener and anchor positions around the ram and hatches.
        for j,u in enumerate((-2.49,-1.57,-.822,.435,1.37,2.333)):
            a.prism('wash',c+X*s*u,Y,Z,octagon(2.22,1.566,.148),.119 if j in (0,2) else .079)
        for j in (-1,0,1):
            p=c+X*s*j*1.58-Z*1.224
            m='salt' if (s,t,j) in ((-1,-1,-1),(1,-1,0),(-1,1,0)) else 'wash'
            if (s,t,j)==(1,1,-1):m='recoat'
            if (s,t,j)==(-1,1,1):m='lead'
            b.prism(m,p,X,Y,octagon(1.37,2.27,.172),.18)
            for i in SIDES:
                for k in (-1,0,1):
                    new=(s,t,j)==(1,1,-1) and (k==0 or i==-1)
                    stud(r,p+X*k*.432+Y*i*.946-Z*.091,-Z,.056,'zinc' if new else 'steel',True,.238*k+.37*i)
        for j in (0,1):access_cover(s,t,j,c,a,r,f)
        a.box('joint',(s*6.614,t*1.772,198.817),(.66,3.55,1.844))
        sockets(s,t)
    a.done('Split crown headers',.014)
    b.done('Sole plates',.018,2)
    f.done('Lid buckles and doublers',.005)
    r.done('Hatches and anchor clusters')

def header_return(s):
    """Underslung return over the outboard web only. Broad rail faces stay
    clear for the slings, and both diamond openings stay open to the sky."""
    a,b,r=Parts(),Parts(),Parts()
    rng=random.Random(SEED+26*s)
    # Two strap stations across the south and north heel stiffeners.
    for x in (8.46,9.9):
        for k in (-1,0,1):
            p=V((s*x,k*2.68,197.373))
            for j in SIDES:
                for h in SIDES:
                    q=p+X*.152*j+Y*.239*h
                    oil_print(r,q-Z*.002,X,Y,.056,.103,rng.randrange(1544),14)
                    if rng.random()<.21:
                        a.rod('zinc',q-Z*.043,q-Z*.062,.038,6,angle=rng.random())
            for j in range(4):
                q=p-Z*.003+X*rng.uniform(-.111,.122)+Y*rng.uniform(-.29,.212)
                chip(r,q,X+Y*.12,Y,.166,rng.uniform(.014,.063),rng.choice(('dull','pit','leak')),rng)
        # A few scuffs on the inward corners, where the sling bites.
        for i in range(27):
            q=V((s*(x-.231),rng.uniform(-2.41,2.43),197.424))
            chip(r,q,Y,s*X,rng.uniform(.092,.464),rng.uniform(.012,.074),
                 rng.choice(('joint','peel','edge','leak')),rng)
    if s>0:
        pts=[-3.28,-2.06,-.995,.335,1.464,2.087,3.25]
        def rail(y):return V((9.88,y,197.234))
        for j,y in enumerate(pts[1:-1]):
            p=rail(y)
            a.box('steel',p+Z*.12,(.332,.097,.16))
            a.box('dull',p-Z*.047,(.349,.097,.036))
            for k in SIDES:
                q=p+X*k*.145
                b.rod('joint',q+Z*.074,q-Z*.064,.027,8)
                b.rod('alloy',q-Z*.063,q-Z*.093,.046,6,angle=rng.random())
        for i in SIDES:
            path=[]
            for ya,yb in zip(pts,pts[1:]):
                sag=rng.uniform(.032,.076)
                for j in range(5):
                    t=j*.2
                    path.append(rail(ya+(yb-ya)*t)+X*i*.052-Z*(4*t*(1-t)*sag))
            path.append(rail(pts[-1])+X*i*.052)
            b.pipe('boot' if i>0 else 'dull',path,.037,10)
            for j in (0,-1):
                p=path[j]
                a.box('steel',p+Z*.063,(.161,.242,.191))
                b.rod('joint',p,p+Y*(.197 if j==0 else -.197),.059,8)
            if i==1:
                for j in range(8,12):
                    b.rod('stain' if j==8 else 'joint',path[j],path[j+1],.044,9)
    # Reflectivity and enamel wear distinguish older grip handles from new.
    for j in range(2):
        p=V((s*(8.18+1.58*j),3.73,198.54-1.299))
        if (j==0)==(s<0):
            q=p-Z*.192
            for x in (-.243,.227):
                a.prism('steel',q+X*x+Z*.044,X,Y,octagon(.148,.624,.047),.14)
                for h in SIDES:
                    stud(b,q+X*x+Y*.227*h-Z*.026,-Z,.031,'alloy',False,rng.random())
        # Lockwire and sealing slug go through the lift handle eye.
        if s==1 and j==0:
            q=p-Z*.339+Y*.152
            b.pipe('edge',[q+Z*.048,q+X*.098,q-Z*.197+X*.103,q-Z*.201+X*.142,
                           q+X*.151-Z*.047,q-X*.042-Z*.024,q+Z*.048],.012,6)
            b.rod('bootleg',q+X*.124-Z*.201,q+X*.131-Z*.261,.064,10)
    a.done('North heel keeper straps',.006)
    b.done('Outboard bearing lines and ferrules')
    r.done('Web shoulder scars and grease')


def obstruction(s,t):
    a=Parts()
    p=V((s*10.55,t*4.18,199.675))
    for m,r,lo,hi in [('joint',.254,-.03,.105),('alloy',.105,.085,.46),
                      ('ink',.213,.46,.602),('signal',.162,.602,.872),('steel',.172,.872,.91)]:
        a.rod(m,p+Z*lo,p+Z*hi,r,20)
    a.done('Permanent red',.009)

def flood(s):
    p=V(base.CROWN_FLOODS[s>0])
    u,v,n=basis(V(base.CROWN_AIM)-p,X)
    a=Parts()
    for k in SIDES:
        q=p-n*.25+u*k*.365
        a.bar('steel',q,q-Z*.66,.124,.099,Y)
        a.bar('steel',q-Z*.66,(s*6.67+k*.39,-4.63,199.56),.131,.135,X)
        a.rod('alloy',q-u*.103,q+u*.105,.096,12)
    a.rod('ivory' if s<0 else 'joint',p-n*.536,p-n*.117,.246,24,r2=.331)
    a.rod('ink',p-n*.135,p-n*.065,.365,32)
    a.rod('lamp',p-n*.07,p-n*.061,.318,32)
    a.done('Inspection can and stirrup',.009)
    name='LAMP_Inspection '+('E' if s>0 else 'W')
    d=bpy.data.lights.new(P+name,'SPOT')
    d.energy=FLOOD_W;d.spot_size=radians(FLOOD_CONE);d.spot_blend=.49
    d.use_temperature=True;d.temperature=shared.LAMP_K['inspection']
    d.shadow_soft_size=.068
    ob=put(name,d);ob.location=p;ob.rotation_euler=n.to_track_quat('-Z','Y').to_euler()

# --- wind at the head -------------------------------------------------------
def baked(ob,positions):
    """Absolute keys sampled at 24 Hz. Moving clock extrapolates through both handles."""
    frames=range(-5,224)
    ob.shape_key_add(name=P+'Rest',from_mix=False)
    keys=ob.data.shape_keys;keys.name=ob.name+' shapes';keys.use_relative=False
    for f in frames[1:]:
        k=ob.shape_key_add(name=P+'Gust %03d'%f,from_mix=False)
        k.interpolation='KEY_LINEAR'
        k.data.foreach_set('co',[c for p in positions(f) for c in p])
    for f,k in ((frames[0],keys.key_blocks[0]),(frames[-1],keys.key_blocks[-1])):
        keys.eval_time=k.frame
        keys.keyframe_insert('eval_time',frame=f)
    keys.animation_data.action.name=ob.name+' wind'
    for curve in keys.animation_data.action.fcurves:
        for k in curve.keyframe_points:k.interpolation='LINEAR'

def gust(t):
    # Unsteady wind. The front reaches the mouth before the tail.
    return (.57*math.exp(-((t-.96)/.31)**2)+.33*math.exp(-((t-2.17)/.5)**2)
            +.6*math.exp(-((t-4.04)/.37)**2)+.38*math.exp(-((t-7.48)/.47)**2))

def sock_points(frame):
    """Advect curvature down the cone and integrate the centreline by arc length."""
    n=V((*base.bearing(base.WIND_AZ),0));cross=Z.cross(n)
    p=V(base.CROWN_SOCK)+n*.411
    L=2.098;dt=frame/base.FPS
    pts=[]
    for i in range(SOCK_RINGS+1):
        f=i/SOCK_RINGS
        # Folded seams, with two extra loops in each narrow sewn return.
        hem=i%(SOCK_RINGS//5)
        little=-.0097 if hem==1 else .0097 if hem==10 else 0
        f+=little
        t=dt-f*L/base.WIND_SPEED; h=gust(t)
        yaw=(.112*sin(4.18*t+1.78)+.082*sin(7.23*t+1.1)+.067*f*sin(12.8*t+.35)
             -.052*h)*min(f*4,1.)
        pitch=(-.134-.209*f+(.238+.557*f)*h+.064*sin(7.24*t+.4)
               +(.068*sin(13.8*t)+.079*sin(19.7*t))*f)*min(f*6,1.)
        v=(n+cross*yaw+Z*pitch).normalized()
        if i:p=p+v*L*(f-last)
        last=f
        u=Z.cross(v).normalized();w=v.cross(u)
        for j in range(SOCK_GORES):
            a=tau*j/SOCK_GORES
            r=(.373-.196*f)*(1+min(4*f,1)*(
              .029*cos(8*a+.47*sin(16*f-9*t))+.018*sin(5*a+21*f-14*t)
              +f*(.046*cos(3*a-13*t)+(.115-.144*h)*sin(2*a+15*f-8*t))))
            if hem==0:r+=.0052
            if hem in (1,10):r-=.0025
            r+=.0081*sin(a*6-15*f+1.55*sin(t*13-9*f))*min(8*f,1)
            r-=f*.021*max(0,sin(4*a+1.8*sin(4*f-6*t)))**8
            r+=.0035*sin(7*a+51*f-31*t)*sin(41*f)
            # A trailing gusset collapses and reopens as the gust reaches the vent.
            pressure=min(1,h*1.94)
            r*=1.-(.226+.084*sin(2*a+5*f+6*t))*(1-pressure)*f**3
            r+=.009*min(4*f,1)*sin(4*a+7*f+2*sin(6*t))*(1.-pressure)
            pts.append(p+(u*cos(a)+w*sin(a))*r+v*(f*.019*sin(5*a+4*f+13*t)))
    return pts

def sock():
    a=Parts();p=V(base.CROWN_SOCK)
    n=V((*base.bearing(base.WIND_AZ),0))
    a.rod('alloy',p-Z*6.35,p-Z*.19,.06,16,r2=.045)
    a.bar('steel',p-Z*5.7,(9.3,-4.6,195.3),.21,.184)
    a.rod('alloy',p-Z*4,(9.3,-4.43,192.91),.055)
    for k in SIDES:
        a.rod('wash',p-Z*5.72,(9.3+k*.84,-4.72,193.9),.042)
    for m,r,z,h in [('steel',.096,-6.33,.26),('steel',.104,-5.86,.28),('joint',.084,-4.12,.31),
                    ('joint',.073,-.34,.265),('edge',.091,-.215,.12),('steel',.059,-.096,.21)]:
        a.rod(m,p+Z*z,p+Z*(z+h),r,12)
    mouth=p+n*.396
    path=[mouth+.378*(cos(tau*j/48)*Z+sin(tau*j/48)*Z.cross(n)) for j in range(49)]
    a.pipe('edge',path,.013,8)
    for j in range(0,48,12):
        a.rod('joint',p,path[j],.009,8)
        a.rod('steel',path[j],path[j]+n*.044,.021,8)
    for j in range(6,48,12):
        q=path[j]
        a.rod('bronze',q-n*.027,q+n*.031,.024,12)
        a.rod('steel',q-n*.036,q+n*.036,.014,8)
    # Swivel grease nipple, lower jam nut, stop pin and a captive clamp.
    a.rod('joint',p-Z*6.341,p-Z*6.369,.109,6)
    for k in SIDES:
        a.rod('bronze',p-Z*.271+X*k*.051,p-Z*.271+X*k*.099,.024,8)
        a.box('steel',p-Z*5.72+Y*.081+X*k*.103,(.043,.339,.312))
        stud(a,p-Z*5.726+Y*.023+X*k*.12,k*X,.041)
    a.done('Sock swivel and cantilever')
    b=Parts(); pts=sock_points(-5);m=SOCK_GORES
    b.loft('silk',[pts[k:k+m] for k in range(0,len(pts),m)],True,False)
    ob=b.done('WNW wind cone')
    me=ob.data
    me.materials.append(MAT['canvas'])
    me.materials.append(MAT['seam'])
    for poly in me.polygons:
        ring=poly.index//m
        poly.material_index=2 if ring in (0,SOCK_RINGS-1) else (ring//(SOCK_RINGS//5))%2
    wear=me.attributes.new(P+'Seam wear','FLOAT','POINT')
    for i,entry in enumerate(wear.data):
        ring,gore=divmod(i,m)
        seam=ring%(SOCK_RINGS//5)
        bias=(.36 if seam==0 else .094 if seam in (1,10) else .021)
        entry.value=bias+.032*(1+sin(gore*.76+ring*.47))+.052*(1+cos(gore*.3-ring*.211))
    baked(ob,sock_points)
    mod=ob.modifiers.new(P+'Hems','SOLIDIFY')
    mod.thickness=.0014;mod.offset=0.

STRAP_A=V((-6.53,-6.155,199.78))
STRAP_B=V((-8.45,-6.31,199.25))
def bond_points(frame):
    """A loose braid between two clamped lugs swings about its chord, whipping in gusts."""
    a,b=STRAP_A,STRAP_B;axis=(b-a).normalized()
    u,v,n=basis(axis,-Y);pts=[]
    seconds=frame/base.FPS
    for i in range(STRAP_STEPS+1):
        f=i/STRAP_STEPS
        t=seconds-.14*f
        h=gust(t-.2)
        alpha=1.146+.223*sin(8.7*t)+.159*sin(11.45*t+2.04)+h*1.307+f*.056*sin(26*t-1)
        phi=-.037-.51*(alpha-1.46)+.412*sin(5*f+2*t)+.292*sin(17*f-12.4*t)
        amp=4*f*(1-f)*(.672+.013*sin(16*t+f*12))
        p=a.lerp(b,f)+amp*(u*cos(alpha)-v*sin(alpha))
        wide=(u*cos(phi)+v*sin(phi))*.057
        thick=(v*cos(phi)-u*sin(phi))*.006
        for sign in (-1,1):
            for j in range(5):
                across=sign*(1-.5*j)
                weave=sin(i*2.68+sign*j*1.97)
                pts.append(p+wide*across+thick*sign*(.94+.29*weave))
    return pts

def bonding():
    a=Parts()
    for p,q in ((STRAP_A,V((-6.53,-5.65,199.78))),(STRAP_B,V((-8.45,-4.77,199.25)))):
        a.bar('steel',q,p,.157,.097)
        a.rod('joint',p+Y*.057,p+Y*.169,.083,10)
        a.rod('edge',p+Y*.088,p+Y*.121,.093,12)
        a.rod('alloy',p-Y*.053,p+Y*.06,.084,12)
        a.rod('copper',p-Y*.079,p-Y*.05,.061,6)
    a.rod('steel',STRAP_B,(-9.51,-4.81,198.63),.043)
    a.done('Bond lugs',.009)
    pts=bond_points(-5);b=Parts()
    b.loft('strap',[pts[j:j+10] for j in range(0,len(pts),10)])
    ob=b.done('Loose tinned braid')
    ob.data.materials.append(MAT['copper'])
    ob.data.materials.append(MAT['bronze'])
    for p in ob.data.polygons:
        if p.index%5==4 or p.index<49 or p.index>=10*(STRAP_STEPS-4):p.material_index=1
        elif p.index%5==0 and p.index//10%8<4:p.material_index=2
    baked(ob,bond_points)

def fixed_lines(s,t):
    """Control and power. Two anchored leads along each rib, jogged around
    the flanges. Centres follow the taper all the way to the header."""
    a,b=Parts(),Parts()
    rng=random.Random(SEED*3+5*s+t)
    # Separate routing keeps the mast heel reachable on the south-east rib.
    def route(z):
        w=section(z)[1]
        return chord(s,t,z)+V((s*w*(.133 if t<0 else -.12),t*(.1625*w+min(.263,.221+.012*max(z-34.,0.))),0))
    def lug(z):
        p=route(z);q=p+Y*t*.078
        b.box('joint',p,(.378,.205,.138))
        b.box('edge',q+Y*t*.042,(.405,.046,.075))
        for h in SIDES:
            a.box('steel',p+X*h*.159-Y*t*.132,(.061,.343,.144))
            if z>176:stud(a,q+Y*t*.068+X*h*.159,Y*t,.028,'steel',False)
    stations=[]
    for lo,hi in zip((23.6,34,110,177),(34,110,177,198.82)):
        n=round((hi-lo)/3.4)
        stations.extend(lo+(hi-lo)*j/n for j in range(n))
    stations.append(198.82)
    for z in stations:lug(z)
    for k in range(N_CABLES):
        r=(.056,.046)[k]
        path=[]
        for za,zb in zip(stations,stations[1:]):
            bend=rng.uniform(.025,.069)
            for j in range(4):
                f=j*.25
                q=route(za+(zb-za)*f)+X*(k-.5)*.145
                path.append(q+sin(pi*f)*(t*bend*Y-bend*.35*X))
        end=route(stations[-1])+X*(k-.5)*.145
        path.extend([end,end+Z*.235-Y*t*.017,end+Z*.357-Y*t*.129,end+Z*.402-Y*t*.37])
        a.pipe('cord' if k==0 else 'steel',path,r,9 if t<0 else 7)
        q=path[0]
        a.rod('graphite',q+Z*.14,q-Z*.451,r*1.47,8)
        a.box('steel',q-Z*.675-Y*t*.218,(.36,.664,.577))
    if t<0:
        z=190.12 if s>0 else 194.34
        p=route(z)-X*.072
        d=(route(z+.47)-p-X*.072).normalized()
        p+=Y*t*.045
        a.rod('boot',p,p+d*.677,.081,12)
        for j in range(13):
            u=p+d*(j*.049)
            a.rod('bleach' if j in (1,11) else 'ink',u,u+d*.043,.087+rng.uniform(-.004,.003),12)
    b.done('Saddle clips')
    a.done('Multi-core feeds')

def bezier_path(controls,steps=12):
    pts=[]
    for j in range(0,len(controls)-3,3):
        a,b,c,d=controls[j:j+4]
        for i in range(steps):
            t=i/steps;f=1.-t
            pts.append(a*f**3+b*(3*t*f*f)+c*(3*t*t*f)+d*t**3)
    return pts+[controls[-1]]

def service_whips(s):
    """A clamped drop on each flood housing, terminal box and heat fins."""
    a,b=Parts(),Parts()
    p=V(base.CROWN_FLOODS[s>0])
    u,v,n=basis(V(base.CROWN_AIM)-p,X)
    p0=p-n*.51
    for j in range(5):
        q=p0+n*(j*.074)
        a.rod('steel' if s>0 else 'wash',q,q+n*.018,.273+j*.015,28)
    a.rod('recoat' if s<0 else 'joint',p0-n*.104,p0,.18,24)
    # Retaining cage and brighter end on the replacement inspection can.
    if s<0:
        for i in range(4):
            r=u*cos(i*pi/2+.39)+v*sin(i*pi/2+.39)
            a.rod('alloy',p0+r*.262,p0+n*.37+r*.346,.017,8)
        a.rod('edge',p0-n*.024,p0+n*.018,.251,32)
    a.rod('alloy',p0-n*.146,p0-n*.105,.086,6)
    a.rod('graphite',p0-n*.177,p0-n*.146,.053)
    for i in range(6):
        q=p0+(u*cos(i*pi/3)+v*sin(i*pi/3))*.207
        stud(a,q-n*.025,-n,.021,'alloy',False)
    p1=p0-n*.17
    q=V((s*6.855,-5.07,199.16))
    b.box('wash',q,(.477,.516,.573))
    b.box('graphite',q-Y*.257,(.439,.031,.476))
    turn=Matrix.Rotation(radians(-3.8 if s<0 else 4.5),3,'Y')
    b.box('dull' if s<0 else 'steel',q-Y*.28,(.389,.046,.434),turn)
    # Booted access fuse on the underside. The west lamp has been changed.
    f=q-Z*.29
    b.prism('graphite',f,X,Y,octagon(.415,.416,.062),.032)
    b.prism('zinc' if s<0 else 'steel',f-Z*.028,X,Y,octagon(.368,.383,.038),.031)
    a.rod('ink',f-Z*.039,f-Z*.081,.126,16)
    a.rod('bronze',f-Z*.076,f-Z*.103,.082,6)
    a.rod('steel',f-Z*.102,f-Z*.121,.046,10)
    for j in SIDES:
        stud(a,f+X*j*.132+Y*.133*j-Z*.044,-Z,.024,'joint',False)
    for k in SIDES:
        for j in SIDES:stud(a,q+turn@(X*.151*k+Z*.165*j)-Y*.305,-Y,.026,'edge',False)
    controls=[p1,p1-n*.57,p1-n*.694+u*s*.226,
              q+Z*.041-Y*.383,q+Z*.491-Y*.183,q+Z*.463,q+Z*.316]
    a.pipe('cord',bezier_path(controls),.028,10)
    a.rod('alloy',q+Z*.262,q+Z*.37,.066,6)
    # The terminal is carried on a saddle spanning the outside of the web.
    b.box('steel',q+Y*.252,(.627,.174,.799))
    b.bar('steel',q+Y*.202-Z*.316,q+Y*.758-Z*.316,.548,.093)
    for k in SIDES:
        q0=p+u*k*.37-n*.247
        a.rod('joint',q0,q0+u*k*.1,.097,16)
        stud(a,q0+u*k*.097,u*k,.051)
        bottom=q0-Z*.606
        foot=V((6.55*s+k*.434,-4.91,198.926))
        b.bar('joint',bottom,foot,.072,.085,X)
        b.box('steel',foot+Y*.22,(.241,.516,.212))
        b.box('wash',foot+Y*.42,(.409,.111,.552))
        for h in SIDES:
            stud(a,foot+Y*.362+Z*.192*h,-Y,.044,'edge',False)
        b.bar('alloy',bottom+Z*.031,bottom+Y*.269+Z*.031,.169,.067,X)
    # Recessed takeoff in the corner of the riser, no disappearing cable end.
    z1=198.865 if s>0 else 197.585
    q1=V((s*(8.316 if s>0 else 8.94),south(z1),z1))
    b.prism('steel',q1-Y*.035,X,Z,octagon(.304,.382,.064),.16)
    a.rod('graphite',q1-Y*.12,q1-Y*.21,.103,10)
    a.rod('alloy',q1-Y*.202,q1-Y*.255,.073,6)
    curves=[q+X*s*.216,q+X*s*.42-Y*.08,q+X*s*.517-Y*.264-Z*.158,
      q+X*s*.674-Y*.414-Z*.208,q+X*s*.898-Y*.646-Z*.473,q1-Y*.643,q1-Y*.247]
    if s<0:
        curves=[q+X*s*.216,q+X*s*.43-Y*.068,q+X*s*.82-Y*.23-Z*.46,
                q+X*s*1.09-Y*.54-Z*1.132,q+X*s*1.312-Y*.829-Z*1.656,
                q1-Y*.499,q1-Y*.247]
    a.pipe('cord',bezier_path(curves),.032,9)
    a.rod('alloy',q+X*s*.204,q+X*s*.329-Y*.031,.069,6)
    a.done('Flood tails and cooling fins')
    b.done('Junction boxes and safety stays',.009)

def south(z):
    x,w,d=section(z)
    return -.5*d+.0375*w

def south_frame(p):
    # Construction planes of the tapered chord above the gallery.
    rise=Z+Y*(south(195.)-south(194.))
    normal=X.cross(rise).normalized()
    return V((p.x,south(p.z),p.z)),rise.normalized(),normal

def heelplate(a,b,f,p,w,h,corrosion=0):
    q,z,n=south_frame(p)
    a.prism('graphite',q+n*.021,X,z,octagon(w+.043,h+.054,.046),.063)
    a.prism('wash',q+n*.066,X,z,octagon(w,h,.044),.062)
    for i in SIDES:
        for j in SIDES:
            stud(b,q+X*i*(w*.5-.068)+z*j*(h*.5-.074)+n*.096,n,.033,'alloy',False,.48*i)
    if corrosion:leach(f,q-z*h*.47+X*w*.276,X,-z,n,.077,corrosion,int(p.z*37))
    return q+n*.088

def mast_feet():
    a,b,f=Parts(),Parts(),Parts();p=V(base.CROWN_SOCK)
    # Brace axes intersect the tapered face at slightly different heights.
    for k in SIDES:
        u=p-Z*5.72;v=V((9.3+k*.84,-4.72,193.9))
        r=u.lerp(v,(south(u.z)-u.y)/(v.y-u.y+south(u.z)-south(v.z)))
        anchor=heelplate(a,b,f,r,.411,.392,1.7 if k<0 else 0)
        d=(u-v).normalized()
        b.rod('joint',anchor-d*.048,anchor+d*.139,.086,12)
        b.rod('steel',anchor+d*.11,anchor+d*.162,.073,6)
    for u,v,w,h,leak in ((p-Z*5.7,V((9.3,-4.6,195.3)),.612,.434,.962),
                          (p-Z*4.,V((9.3,-4.43,192.91)),.492,.524,0)):
        r=u.lerp(v,(south(u.z)-u.y)/(v.y-u.y+south(u.z)-south(v.z)))
        anchor=heelplate(a,b,f,r,w,h,leak)
        for t in SIDES:
            q=anchor+X*t*.106
            a.prism('steel',q,Y,Z,[(-.245,.044),(.045,-.194),(.045,.074)],.065)
    for u,v,w in ((STRAP_B,V((-8.45,-4.77,199.25)),.515),(STRAP_B,V((-9.51,-4.81,198.63)),.365)):
        r=u.lerp(v,(south(u.z)-u.y)/(v.y-u.y+south(u.z)-south(v.z)))
        heelplate(a,b,f,r,w,.446)
    a.done('Instrument mast feet',.009,2)
    b.done('Tie bosses and locknuts')
    f.done('Bleeding primer')

def panel_seams(s):
    """Fitting the crown to the chord. Doubled straps either side of the jack
    bearing and a filed-down joint between the shop-welded skin sections."""
    a,b,c=Parts(),Parts(),Parts()
    rand=random.Random(SEED+82*s)
    zs=191.1 if s>0 else 190.65
    for j in SIDES:
        z=zs+j*.133
        c0=chord(s,-1,z)
        w=section(z)[1]
        a.loft('steel' if j>0 else 'wash',
               [rib_loop(s,-1,z+i*.083,.108) for i in SIDES])
        p,v,n=south_frame(c0)
        a.prism('wash',p+n*.067,X,v,octagon(.385*w,.224,.028),.068)
        for k in (-1,1):
            for h in range(4):
                u=p+X*k*(.149+h*.221)+n*.101
                stud(b,u,n,.039,('alloy' if rand.random()<.15 else 'steel'),False,rand.random())
        a.prism('ink',p-v*j*.114+n*.074,X,v,octagon(w*.358,.022,.009),.021)
    # Through-bolted straps on the last collar.
    w=section(196.6)[1]
    p,v,n=south_frame(chord(s,-1,196.6))
    a.prism('zinc' if s>0 else 'edge',p+n*.139,X,v,octagon(.446*w,.541,.084),.089)
    a.prism('wash',p+n*.184,X,v,octagon(.429*w,.446,.063),.046)
    for i in range(7):
        for k in SIDES:
            u=p+X*(i-3)*.292+v*k*.122+n*.207
            stud(b,u,n,.04,'joint',False,rand.random())
    # A seam turns the chamfer and picks up the shoulder. Fitted before paint.
    def land(z,h):
        w=section(z)[1]
        p,v,n=south_frame(chord(s,-1,z))
        return p+X*s*h*w+n*.031
    for h in (-.235,.235):
        a.bar('steel',land(177,h),land(199.55,h),.077,.065)
        for i in range(39):
            r=land(177.64+i*.559+rand.uniform(-.043,.044),h)+n*.025
            replacement=(s,h<0,i) in ((1,True,27),(-1,False,29),(1,True,32),(-1,True,30))
            b.rod('zinc' if replacement else 'steel',r,r+n*(.055 if replacement else .033),
                  .048 if replacement else .035,6 if replacement else 8,angle=rand.random())
        for i in range(14):
            r=land(rand.uniform(188.53,199.35),h)
            chip(c,r+n*.036,v,X,rand.uniform(.043,.37),rand.uniform(.004,.02),
                 rand.choice(('pit','oxide','edge')),rand)
    # Small shoe under the casting, the jack sees a through-load into the box.
    z=192.055
    for t in SIDES:
        w=section(z)[1]
        face=chord(s,t,z)-X*s*(w*.32)
        rise=V((-s*(2.6-.256)/23,t*(-1+.16)/23,1)).normalized()
        normal=Y.cross(rise).normalized()*(-s)
        a.prism('joint',face+normal*.064,Y,rise,octagon(1.227,2.322,.147),.158)
        a.prism('steel',face+normal*.153,Y,rise,octagon(1.113,2.161,.134),.11)
        for j in SIDES:
            for k in range(5):
                u=face+normal*.201+rise*(k-2)*.384+Y*.436*j
                stud(b,u,normal,.051,'wash',False,rand.random())
        for k in SIDES:
            q=face+normal*.207+Y*.27*k
            a.prism('steel',q,X*s,Z,[(-.44,-.616),(.167,-1.087),(.167,-.55),(-.44,-.55)],.107)
        for k in SIDES:
            q=face+normal*.196+Y*.272*k
            a.bar('steel',q-Z*.594,q-X*s*.244-Z*.594,.157,.167,Z)
    # Access plug on the south face with a stop for the inspection door
    c0=chord(s,-1,189.36 if s>0 else 194.6)
    p,v,n=south_frame(c0);p-=X*s*.219
    a.prism('joint',p+n*.019,X,v,octagon(.87,1.216,.162),.044)
    a.prism('dull' if s<0 else 'shell',p+n*.043,X,v,octagon(.81,1.156,.148),.048)
    for h in SIDES:
        for i in range(3):
            stud(b,p+X*h*.311+v*(i-1)*.395+n*.075,n,.032,'steel',False)
    for h in SIDES:
        u=p+v*.219*h
        b.pipe('steel',[u+X*.17*i+n*d for i,d in ((-1,.06),(-1,.155),(-.79,.196),(.79,.196),(1,.155),(1,.06))],.019,9)
    a.prism('joint',p+n*.073,X,v,octagon(.238,.116,.013),.021)
    a.prism('edge',p+n*.089,X,v,octagon(.191,.034,.012),.009)
    a.done('Crown seams and flush inspection doors',.006)
    b.done('Crown door dogs and strake studs')
    c.done('Eroded leading edge')

def runout(a,p,across,down,n,width,length,rng,palette=('stain','oxide','leak')):
    # Three translucent looking nested margins painted on the same surface.
    # Salt trails feather out into flakes along the lower edge of each patch.
    drift=rng.uniform(-.26,.21)
    bend=rng.uniform(.05,.22)
    grain=rng.uniform(.57,1.21)
    for i,(w,l) in enumerate(((1.,1.),(.54,.83),(.21,.61))):
        prev=None
        for k in range(12):
            h=k/11.
            r=width*w*(1.-.79*h**.39)*rng.uniform(.37,1.34)*grain
            u=width*(drift*h+bend*sin(4.1*h)+.069*i+rng.uniform(-.087,.082))
            pt=p+across*u+down*length*(h*l)+n*(.0016+.00064*i)
            cur=(pt-across*r,pt+across*r*rng.uniform(.56,1.49))
            if prev and rng.random()>.34*h:
                m=palette[i] if rng.random()>.38*h else palette[0]
                a.add(prev+cur,[(0,1,3,2)],m)
            prev=cur

def station(a,c,u,v,height,name,mat,rng):
    """Interrupted stencil at the jack stations. Read with feet to the deck."""
    segs={'1':(1,2),'9':(0,1,2,3,5,6),'5':(0,2,3,5,6),'0':(0,1,2,3,4,5)}
    h=height/2
    strokes=(((0,1),(1,1)),((1,1),(1,0)),((1,0),(1,-1)),((0,-1),(1,-1)),
            ((0,0),(0,-1)),((0,1),(0,0)),((0,0),(1,0)))
    for j,let in enumerate(name):
        for idx in segs[let]:
            (x,y),(x1,y1)=strokes[idx]
            p=c+u*(j*1.43+x-2)*h+v*y*h
            q=c+u*(j*1.43+x1-2)*h+v*y1*h
            along=(q-p).normalized();across=(u if x==x1 else v)
            for lo,hi in ((.036,.36),(.409,.964)) if rng.random()<.56 else ((.042,.97),):
                v0=p.lerp(q,lo); v1=p.lerp(q,hi);w=h*.129
                a.add([v0-w*across,v1-w*across,v1+w*across,v0+w*across],[(0,1,2,3)],mat)

def south_takeoff():
    """Instrument loom to the socket datum on the newer, east blade.
    Standoff clips bridge the outward flange. The lower gland faces down."""
    a,b=Parts(),Parts()
    rng=random.Random(SEED+87)
    def pt(z):
        p,v,n=south_frame(chord(1,-1,z))
        # Pass on a taller saddle over the pole heel, then drop to the gland.
        off=.229+.232*math.exp(-((z-194.61)/.618)**2)
        return p-X*(.814+.082*math.exp(-((z-194.59)/.569)**2))+n*off
    p,v,n=south_frame(chord(1,-1,192.54))
    p-=X*.591
    d=(v+.065*X).normalized()
    u=d.cross(n).normalized()
    a.prism('steel',p+n*.091,u,d,octagon(.553,.988,.073),.216)
    a.prism('ink',p+n*.199,u,d,octagon(.511,.921,.055),.039)
    a.prism('wash',p+n*.238,u,d,octagon(.528,.925,.047),.088)
    for j in SIDES:
        for k in SIDES:stud(b,p+n*.282+d*.378*j+u*.186*k,n,.033,'alloy',False,rng.random())
    a.prism('joint',p+n*.286,u,d,octagon(.325,.22,.031),.046)
    b.bar('badges',p+n*.312-u*.092+d*.059,p+n*.312+u*.105+d*.059,.009,.035,n)
    for k in range(4):
        q=p+n*.312+u*(k*.05-.077)
        b.bar('flax' if k==2 else 'edge',q,q-d*.065,.012,.026,n)
    for sign,steps,grade in ((1,5,195.826),(-1,6,187.24)):
        stations=[192.54+sign*.704]
        for i in range(steps-2):
            stations.append(stations[0]+(grade-stations[0])*(i+1+rng.uniform(-.16,.14))/(steps-1))
        stations.append(grade)
        if sign>0:stations[2]=194.125;stations[3]=195.24
        for z in stations:
            q=pt(z)
            height=(q.y-south(q.z))/n.y
            if 190.8<z<191.44:height-=.092
            a.bar('steel',q-n*(height+.008),q-n*.042,.231,.079,X)
            a.bar('dull',q-X*.151+n*.036,q+X*.151+n*.036,.039,.058,n)
            for j in SIDES:
                b.rod('edge',q+X*.123*j-n*.042,q+X*.123*j+n*.069,.021,6)
        for i in (-1,0,1):
            c=p+n*.171+d*.431*sign+u*i*.117
            b.rod('joint',c,c+d*.089*sign,.052,8)
            b.rod('alloy',c+d*.083*sign,c+d*.128*sign,.049,6)
            path=[c+d*.119*sign,c+d*.146*sign+n*.022,c+d*.184*sign-X*.061+n*.037]
            for j,z in enumerate(stations):
                q=pt(z)+X*i*.073
                if j:
                    sag=rng.uniform(.011,.054)
                    path.append(path[-1].lerp(q,.5)+n*sag-v*.016)
                path.append(q)
            q=path[-1]
            path.extend([q+v*.13*sign-n*.026,q+v*.184*sign-n*.127,q+v*.184*sign-n*.19])
            b.pipe(('cord','boot','steel')[i+1],path,.026 if i else .031,8)
            b.rod('joint',path[-1]+n*.044,path[-1]-n*.063,.048,8)
        q=pt(grade)+v*.18*sign-n*.196
        a.prism('dull',q,X,v,octagon(.351,.203,.039),.082)
    a.done('East instrumentation takeoff',.006)
    b.done('Return conductors and glands')


def chord_surface(s):
    """Wear at the accessible inboard chamfer, peeled weld toes, apron splices.
    Stains follow the sloping sheet down from actual bearing points."""
    a,b,f=Parts(),Parts(),Parts()
    rng=random.Random(SEED+226*s)
    def inner(z):
        return chord(s,-1,z)-X*s*.32*section(z)[1]
    rise=(inner(195)-inner(194)).normalized()
    n=Y.cross(rise).normalized()*(-s)
    # Two differently sized cover plates, fitted over old service cutouts.
    z,w,h=(194.81,.728,.997) if s<0 else (189.28,.81,1.468)
    p=inner(z)+Y*(.021 if s<0 else -.064)
    x=Y+rise*(.024*s);y=rise-Y*(.024*s)
    m='wash' if s<0 else 'recoat'
    a.prism('dirty',p+n*.008,x,y,octagon(w+.077,h+.076,.145),.027)
    a.prism(m,p+n*.03,x,y,octagon(w,h,.139),.048)
    # Weld seam left proud, interrupted at the ground corners.
    poly=octagon(w+.004,h+.004,.14)
    for i,(xa,ya) in enumerate(poly):
        xb,yb=poly[(i+1)%8]
        q=p+n*.034+x*xa+y*ya
        r=p+n*.034+x*xb+y*yb
        path=[q.lerp(r,j/7.)+n*rng.uniform(-.006,.006) for j in range(8)]
        b.pipe('edge' if i%3==0 else 'steel',path,.019,6)
        if i%2==0:chip(f,q.lerp(r,.45)+n*.023,(r-q).normalized(),-x*xa-y*ya,.307,.054,'oxide',rng)
    for i in SIDES:
        for j in (SIDES if s<0 else (-1,0,1)):
            q=p+x*i*(w*.5-.11)+y*j*(h*.5-.131)+n*.055
            stud(b,q,n,.046,'zinc' if s>0 else 'joint',False,rng.random())
            runout(f,q,x,-y,n,.058,rng.uniform(.14,.39) if j>=0 else .117,rng)
        r=p-y*(h/2+.035)+x*(w*.287*i)
        # Patch drainage has carried fine chalk away with the rust.
        stain=('stain','peel','leak') if s<0 else ('wash','dirty','oxide')
        runout(f,r,x,-y,n,.048 if i<0 else .063,rng.uniform(.41,.94)*(.66 if i<0 else 1.),rng,stain)
    for i in range(3):
        chip(f,p+n*.056+y*rng.uniform(-.241,.229),x+y*.071,y,.51,.028,'stain' if i==1 else 'dull',rng)
    # Height marks and jack centre ticks inked on the exposed, accessible face.
    loc=195 if s==1 else 190
    q=inner(loc)+n*.003
    station(f,q,-Y*s,rise,.26,str(loc),'steel' if s<0 else 'wash',rng)
    for k in SIDES:
        q0=q+Y*k*.341
        f.bar('wash',q0-Y*.074,q0+Y*.074,.004,.036,n)
    # The cutout in the west shoulder was patched in an earlier season.
    for z0 in (196.18,190.22):
        for i in range(2):
            q=inner(z0+rng.uniform(-.061,.061))+Y*(i-.5)*rng.uniform(.31,.75)
            chip(f,q+n*.004,Y,-rise,.166,.03,'dirty',rng)
            runout(f,q,Y,-rise,n,rng.uniform(.036,.102),rng.uniform(.44,1.56),rng,
                  ('stain','dirty','peel') if i else ('cloud','stain','peel'))
    # Chunks lost around the inboard bevel and along the turned outer edge.
    for e in SIDES:
        def line(z):return inner(z)+Y*e*(section(z)[1]*.1005-.036)
        run=(line(196)-line(195)).normalized()
        for i in range(24):
            q=line(rng.uniform(188.88,197.11))
            length=rng.uniform(.084,.582)
            chip(f,q+n*.002,run,-e*Y,length,rng.uniform(.012,.077),rng.choice(('wash','peel','edge','oxide')),rng)
            if i%3==1:chip(f,q+n*.0034,run,-e*Y,.61*length,.031,'pit',rng)
    # Gravity streaks from the fasteners on the lower damper bearing.
    face=inner(192.055)
    for k in SIDES:
        for j in range(5):
            q=face+n*.209+Y*k*.436+rise*(j-2)*.384
            runout(f,q,Y,-rise,n,.066,rng.uniform(.186,.379),rng)
    # South-face drains from the splice, and spot corrosion on the riveted seams.
    p,v,front=south_frame(chord(s,-1,196.6))
    for i in ((-3,-2,0,3) if s<0 else (-3,1,2)):
        q=p+X*i*.292-v*.254
        runout(f,q,X,-v,front,rng.uniform(.034,.10),rng.uniform(.37,2.04),rng,('stain','peel','oxide'))
    for i in range(14):
        z=rng.uniform(189,198.45)
        p,v,front=south_frame(chord(s,-1,z))
        q=p-X*s*(.235*section(z)[1]-.052)
        runout(f,q,X,-v,front,rng.uniform(.019,.044),rng.uniform(.21,.91),rng,('wash','stain','oxide'))
    a.done('Shoulder repairs',.008,2)
    b.done('Field welds and patch dogs')
    f.done('Crown stains and station marks')


def crown_walk(s):
    """Outboard access to the obstruction lights from the top of the ladder.
    The keeper passes the north leg, leaving the inboard air space unobstructed."""
    a,b=Parts(),Parts()
    p=V((s*11.526,0,HEAD-.24))
    a.box('steel',p-Z*.097,(1.416,8.116,.194))
    a.box('joint',p-Z*.213,(1.463,8.12,.098))
    for k in SIDES:
        r=p+X*s*.68*k
        rail_run(a,r-Y*3.746,r+Y*4.01,'edge',1.032)
        a.box('steel',r-Z*.304,(.136,8.479,.257))
        anchor=p+Y*k*3.345
        for h in SIDES:
            q=anchor+Y*.558*h
            b.bar('steel',q+X*s*.694-Z*.327,q-X*s*1.424-Z*2.41,.163,.194)
            b.bar('edge',q+X*s*.573-Z*.384,q-X*s*1.293-Z*.384,.188,.151,Y)
        b.box('joint',anchor-X*s*.926-Z*.193,(1.321,1.302,.271))
        shoe=V((s*10.55,k*4.18,199.79))
        for i in range(4):
            u=V((cos(i*pi*.5),sin(i*pi*.5),0))
            a.rod('wash',shoe+u*.192,shoe+u*.194+Z*.345,.018,7)
    q=p+Y*4.04-X*s*1.348
    a.box('steel',q-Z*.093,(3.802,1.449,.189))
    rail_run(a,q+Y*.697-X*s*1.824,q+Y*.697+X*s*1.966,'wash')
    # Surge diverter, only on the older bank.
    if s<0:
        r=q+Y*.383-X*.541
        for m,z,d,rad in (('steel',0,.21,.159),('alloy',.18,1.28,.087),('joint',1.32,.251,.122),
                          ('edge',1.54,1.376,.045)):
            a.rod(m,r+Z*z,r+Z*(z+d),rad,10)
        for k in SIDES:a.rod('steel',r+Z*1.028,r+X*k*.692,.043,7)
        # Short work davit folded over the outer rail
        q0=p-Y*1.29
        b.rod('joint',q0,q0+Z*1.654,.138,12)
        b.rod('wash',q0+Z*.131,q0+Z*.577,.224,12)
        tip=q0+Y*2.667+Z*1.961
        b.bar('wash',q0+Z*1.411,tip,.18,.322)
        for k in SIDES:
            b.bar('steel',q0+X*.122*k+Z*.661,tip-Y*.68+X*.122*k,.081,.109)
        b.rod('joint',tip-X*.151,tip+X*.151,.201,16)
        a.pipe('cord',[tip,tip-Z*.767,tip-Z*.865-Y*.113,tip-Z*.779-Y*.146,tip-Z*.663-Y*.132],.032)
    else:
        q0=q-X*s*.843
        b.box('wash',q0+Z*.325,(1.471,.813,.641))
        b.box('alloy',q0+Z*.672,(1.573,.904,.061))
        for i in range(8):a.box('joint',q0+Z*.37+Y*.417+X*(i*.116-.4),(.051,.033,.346))
    a.done('Crown keeper walk')
    b.done('Outboard access brackets',.011)

def build():
    col=bpy.data.collections.new('TOWER')
    bpy.context.scene.collection.children.link(col)
    finish()
    weather()
    field_coat()
    for s in SIDES:
        feet(s)
        knees(s)
        for t in SIDES:
            ribs(s,t)
            obstruction(s,t)
            fixed_lines(s,t)
        truss(s)
        gussets(s)
        tech_access(s)
        intermediate_landings(s)
        outrigger(s)
        service(s)
        header(s)
        header_return(s)
        guides(s)
        flood(s)
        service_whips(s)
        panel_seams(s)
        chord_surface(s)
        crown_walk(s)
    sock()
    bonding()
    mast_feet()
    south_takeoff()
