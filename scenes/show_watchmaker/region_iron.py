"""Atelier, the left hand end of the bench and the little stock chests.
Dimensions in mm relative to TOP. Positions quoted in shop coordinates.
Each batch is a separate editable mesh. Flat lettering remains editable.
The build entry point below places the stock bank, the front tools and the lathe.
Run group(name) to flush a batch and start another. local(x,y,z,a,rx,ry)
pushes a millimetre frame, with angles in radians. Use independent_seed()
for a new prop so changes need not re-roll the other items.
"""
import bpy, base, math, random, itertools
from math import sin,cos,pi,tau,sqrt
from mathutils import Vector as V, Matrix as M, Euler
from contextlib import contextmanager
# Seeds are split by area. Mechanical details can change without moving the bottles.
SEED=47169
SEED_STOCK, SEED_KEYS, SEED_BRUSHES = SEED+11, SEED+21, SEED+31
SEED_SLEEVES, SEED_FRONT, SEED_TOOLS = SEED+61, SEED+71, SEED+81
CABLE_RUNS = 3
HOLES_IN_DIE, OXIDE_PATCHES = 18,16
PUNCHES,EMPTY,COLLETS=32,11,17
FILES,CUTTERS,BURNISH=9,7,4
SWARF,KEYS,SLEEVES,BRUSHES,TINS=28,9,23,14,15
DRAWERS=('Pitons','Pivots','Paillons','Ressorts','Vis acier','Tiges','Axes','Timbres','Roues',
         'Barillets','Chevilles','Rochet','Ancres','Spiraux','Balanciers','Couronnes','Cadrans','Aiguilles')
OPEN={1:32,6:34,12:56,17:25,7:24,13:28,14:8,16:23,11:7}
X,Y,Z=(1,0,0),(0,1,0),(0,0,1)
F=(0,-1,0)
U=random.Random(SEED)
r=U.uniform
INK='Lampblack'
MAT={}


# ---- Procedural surfaces
def mat(name,color,metal=.0,rough=.42,kind=''):
    m=MAT[name]=bpy.data.materials.new('IRON_'+name)
    m.diffuse_color=(*color,1)
    m.use_nodes=True
    nt=m.node_tree
    node=nt.nodes.new
    link=nt.links.new
    p=nt.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    if not kind:return
    tex=node('ShaderNodeTexCoord').outputs['Object']
    wood=kind in ('wood','end')
    if wood:
        v=node('ShaderNodeVectorMath')
        v.operation='MULTIPLY'
        v.inputs[1].default_value=(1,7,11) if kind=='wood' else (12,10,1)
        warp=node('ShaderNodeTexNoise')
        warp.inputs['Scale'].default_value=8.4;warp.inputs['Detail'].default_value=2
        link(tex,warp.inputs[0])
        c=node('ShaderNodeVectorMath');c.operation='MULTIPLY_ADD'
        link(warp.outputs['Color'],c.inputs[0])
        c.inputs[1].default_value=(.005,.008,.009)
        link(tex,c.inputs[2]);link(c.outputs[0],v.inputs[0])
        tex=v.outputs[0]
    noise=node('ShaderNodeTexNoise')
    link(tex,noise.inputs[0])
    noise.inputs['Scale'].default_value=21 if wood else (145 if kind=='paper' else 48)
    noise.inputs['Detail'].default_value=3
    noise.inputs['Distortion'].default_value=1.1 if wood else .18
    def ramp(colors):
        a=node('ShaderNodeValToRGB')
        link(noise.outputs[0],a.inputs[0])
        el=a.color_ramp.elements
        for i,(u,c) in enumerate(colors):
            e=el[i] if i<2 else el.new(u)
            e.position=u
            e.color=(*c,1)
        return a.outputs[0]
    def mul(k):return tuple(k*x for x in color)
    lo,hi={'wood':(.48,1.52),'end':(.42,1.61),'paper':(.6,1.12),'cloth':(.47,1.3),'metal':(.47,1.25)}.get(kind,(.65,1.33))
    cols=[(.29,mul(lo)),(.68,mul(hi)),(.5,color)]
    if kind=='metal':cols.extend([(.24,(.134,.067,.031)),(.34,mul(.8))])
    link(ramp(cols),p.inputs['Base Color'])
    link(ramp([(.27,(min(.91,rough+.24),)*3),(.68,(max(.105,rough-.11),)*3)]),p.inputs['Roughness'])
    bump=node('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.00013 if wood else .00033
    bump.inputs['Strength'].default_value=.38 if kind!='glass' else .07
    link(noise.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    if kind=='glass':
        p.inputs['Coat Weight'].default_value=.58
        p.inputs['Coat Roughness'].default_value=.09

    patina(m,p,kind,wood,color)



# ---- Additional finish layers
def patina(m,p,kind,wood,basecolor):
    """Slow changes of finish beneath the millimetre-scale marks."""
    nt=m.node_tree
    new=nt.nodes.new;link=nt.links.new
    P=new('ShaderNodeTexCoord').outputs['Object']
    def noise(v,scale,depth=3,w=0):
        a=new('ShaderNodeTexNoise')
        link(v,a.inputs[0])
        a.inputs['Scale'].default_value=scale
        a.inputs['Distortion'].default_value=w
        a.inputs['Detail'].default_value=depth
        return a.outputs['Fac']
    def scale(v,factor):
        a=new('ShaderNodeVectorMath')
        a.operation='MULTIPLY'
        link(v,a.inputs[0])
        a.inputs[1].default_value=factor
        return a.outputs[0]
    def remap(v,a,b,lo,hi):
        mp=new('ShaderNodeMapRange')
        link(v,mp.inputs[0])
        for i,t in enumerate((a,b,lo,hi)):mp.inputs[i+1].default_value=t
        return mp.outputs[0]
    def color_layer(fac,color,blend='MIX'):
        mx=new('ShaderNodeMixRGB')
        mx.blend_type=blend
        link(fac,mx.inputs[0]);link(p.inputs['Base Color'].links[0].from_socket,mx.inputs[1])
        if type(color)==tuple:mx.inputs[2].default_value=(*color,1)
        else:link(color,mx.inputs[2])
        link(mx.outputs[0],p.inputs['Base Color'])
    def bump_layer(fac,amp,d):
        b=new('ShaderNodeBump')
        b.inputs['Strength'].default_value=amp;b.inputs['Distance'].default_value=d
        link(fac,b.inputs['Height'])
        link(p.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
        link(b.outputs[0],p.inputs['Normal'])
    if wood:
        wear=noise(P,18,5,.77)
        grain=noise(scale(P,(1,23,31)),45,2,.26)
        color_layer(remap(wear,.18,.65,.82,0),(.054,.027,.015),'MULTIPLY')
        color_layer(remap(wear,.51,.79,0,.4),(.214,.137,.056),'ADD')
        color_layer(remap(grain,.229,.57,.65,0),(.093,.06,.035),'MULTIPLY')
        bump_layer(grain,.36,.000186)
    elif kind=='metal':
        grain=noise(scale(P,(1,4.5,11)),98,2,.21)
        wear=noise(P,121,4,.159)
        color_layer(remap(wear,.18,.39,.82,0),(.099,.04,.014))
        color_layer(remap(grain,.22,.59,.49,0),(.186,.18,.161),'MULTIPLY')
        bump_layer(grain,.177,.000082)
    elif kind=='paper':
        wear=noise(P,49,3,.27)
        color_layer(remap(wear,.19,.387,.72,0),(.365,.191,.072),'MULTIPLY')
        bump_layer(noise(P,680,2),.29,.000109)
    elif kind=='cloth':
        wear=noise(P,21,4,.7)
        color_layer(remap(wear,.22,.48,.93,0),(.31,.132,.06),'MULTIPLY')
        bump_layer(noise(P,850,2),.48,.00041)
    else:
        wear=noise(P,101,3,.47)
        color_layer(remap(wear,.16,.38,.74,0),(.116,.076,.045),'MULTIPLY')
        bump_layer(wear,.27,.00014)
    rough=new('ShaderNodeMath')
    rough.operation='ADD';rough.use_clamp=True
    link(remap(wear,.261,.65,.22,-.094),rough.inputs[1])
    link(p.inputs['Roughness'].links[0].from_socket,rough.inputs[0])
    link(rough.outputs[0],p.inputs['Roughness'])

def palette():
    for name,c in [('walnut',(.164,.056,.023)),('sapele',(.101,.026,.013)),('fume',(.060,.029,.021)),
                  ('honey',(.254,.114,.047)),('pear',(.418,.223,.105)),('peat',(.045,.029,.021)),
                  ('boxwood',(.32,.16,.055)),('rose',(.15,.032,.017))]:
        mat(name,c,.0,.4,'end' if name=='boxwood' else 'wood')
    for name,c,rough in [('steel',(.38,.405,.423),.27),('silver',(.63,.646,.638),.202),
                ('tin',(.349,.323,.261),.33),('bronze',(.252,.108,.039),.38),('copper',(.66,.219,.079),.243),('brass',(.595,.314,.094),.27),
                ('gold',(.765,.493,.164),.24),('black',(.058,.047,.046),.33),
                ('iron',(.129,.142,.144),.33),('blue',(.057,.104,.166),.282)]:
        mat(name,c,.89,rough,'metal')
    for name,c in [('cream',(.714,.595,.374)),('kraft',(.444,.288,.148)),('milk',(.758,.7,.573)),
                 ('sage',(.315,.37,.25)),('pink',(.593,.29,.268)),('ochre',(.601,.32,.072))]:
        mat(name,c,0,.62,'paper')
    for name,c in [('japan',(.024,.046,.041)),('lacquer',(.118,.025,.013)),('tomato',(.482,.038,.012)),
           ('petrol',(.032,.119,.138)),('indigo',(.029,.07,.229)),('biscuit',(.681,.561,.356)),
           ('amber',(.162,.039,.004)),('bottle',(.025,.090,.056)),('bakelite',(.031,.017,.016))]:
        mat(name,c,.17,.222,'glass')
    for name,c in [('suede',(.177,.069,.028)),('velvet',(.113,.018,.023)),('linen',(.44,.356,.248)),
            ('flax',(.175,.206,.221)),('rope',(.098,.063,.041))]:
        mat(name,c,.0,.65,'cloth')
    mat("blueink",(.018,.035,.075),.04,.57)
    mat(INK,(.015,.011,.01),.04,.63)
    mat('wear',(.43,.21,.085),0,.54)
    mat('rust',(.128,.043,.017),.36,.64,'cloth')
    mat('oil',(.106,.046,.009),.08,.16,'glass')
    for name,tone,alpha in [('dry oil',(.115,.049,.008),.67),('film',(.135,.067,.029),.48)]:
        mat(name,tone,.08,.239)
        MAT[name].node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=alpha
    mat('old edge',(.283,.14,.062),0,.51)
    mat('oily cloth',(.088,.049,.019),.0,.42,'cloth')
    mat('stripe',(.243,.033,.022),.0,.73,'cloth')
    mat('pitch',(.031,.015,.007),0,.21)
    mat('bordeaux',(.276,.034,.043))
    mat('lilac',(.25,.196,.345))
    mat('nickel',(.646,.663,.632),.68,.303,'metal')
    mat('key brass',(.684,.405,.139),.711,.297,'metal')
    mat('verdegris',(.057,.194,.145),.18,.62,'paper')
    mat('wax',(.265,.009,.014),.13,.29,'glass')
    mat('gunmetal',(.043,.061,.103),.75,.25,'metal')
    mat('worn iron',(.412,.327,.218),.77,.418,'metal')
    mat('chipped',(.029,.065,.054),.48,.32,'metal')
    mat('polished',(.727,.731,.706),.92,.178,'metal')
    mat('old paint',(.29,.058,.015),.34,.345,'metal')
    mat('greyboard',(.386,.345,.249),0,.69,'paper')
    mat('parcel cord',(.38,.252,.146),0,.69,'cloth')
    mat('pen',(.028,.036,.061),.08,.49,'paper')
    mat('bottlegreen',(.017,.087,.037),.0,.192,'glass')
    mat('bottleamber',(.119,.032,.005),.0,.204,'glass')
    mat('residue',(.234,.064,.006),.19,.161,'glass')
    mat('dust',(.30,.232,.162),.04,.81,'paper')
    for g in ('bottlegreen','bottleamber'):flacon_finish(MAT[g],g=='bottlegreen')
    mat('smudge',(.017,.008,.003),.05,.47,'paper')
    MAT['smudge'].node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=.29



# ---- Batching, frames, machining and lettering
def obj(name,data):
    o=bpy.data.objects.new('IRON_'+name,data)
    coll.objects.link(o)
    return o

@contextmanager
def local(x,y,z=0,a=0,rx=0,ry=0):
    global T
    orig=T
    T=T@M.Translation((x,y,z))@Euler((rx,ry,a)).to_matrix().to_4x4()
    try:yield
    finally:T=orig

def group(name):
    global batch,verts,faces,slots,ids
    if batch and verts:
        me=bpy.data.meshes.new('IRON_'+batch)
        me.from_pydata(verts,[],faces,shade_flat=False)
        for m in slots:me.materials.append(MAT[m])
        me.polygons.foreach_set('material_index',ids)
        me.set_sharp_from_angle(angle=.61)
        me.update()
        obj(batch,me)
    batch=name
    verts=[];faces=[];slots={};ids=[]

def add(v,f,m):
    i=len(verts)
    verts.extend(tuple((T@V(p))*.001) for p in v)
    faces.extend(tuple(k+i for k in j) for j in f)
    ids.extend([slots.setdefault(m,len(slots))]*len(f))

# A chamfered block has six panels, twelve chamfers and eight clipped corners.
signs=list(itertools.product((-1,1),repeat=3))
def cube_parts(b):
    vs=[(s,j) for s in signs for j in (range(3) if b else [-1])]
    fn=[]
    for n in itertools.product((-1,0,1),repeat=3):
        if not any(n):continue
        ix=[i for i,(s,j) in enumerate(vs) if all(s[k]==v or v==0 for k,v in enumerate(n)) and
            ((not b and sum(map(abs,n))==1) or (b and n[j]))]
        if not ix:continue
        a=V(n).orthogonal().normalized()
        d=V(n).cross(a)
        def angle(i):
            s,j=vs[i]
            v=V([s[k]*(1 if k==j else .8) for k in range(3)])
            return math.atan2(v.dot(d),v.dot(a))
        fn.append(sorted(ix,key=angle))
    return vs,fn
cubes=[cube_parts(False),cube_parts(True)]

# Shared normalized profiles for the larger rounded edges. The cross section
# is unchanged when panels are stretched, even across very long drawer boards.
def cushion(steps=3):
    import bmesh
    bm=bmesh.new()
    bmesh.ops.create_cube(bm,size=4)
    bmesh.ops.bevel(bm,geom=list(bm.edges),offset=1,segments=steps,affect='EDGES',profile=.51)
    bm.verts.index_update()
    result=[tuple(pt.co) for pt in bm.verts],[[p.index for p in f.verts] for f in bm.faces]
    bm.free()
    return result
round_block=cushion()
small_block=cushion(2)

def box(x,y,z,w,d,h,m,b=0):
    dims=w/2,d/2,h/2
    b=min(b,min(dims)*.93)
    if b>.63 and min(dims)>1.44:
        vs,fs=small_block if b<2.2 else round_block
        add([tuple(c+math.copysign(dims[k]+(abs(pt[k])-2)*b,pt[k]) for k,c in enumerate((x,y,z))) for pt in vs],fs,m)
        return
    vs,fs=cubes[int(bool(b))]
    add([tuple(c+s[k]*(dims[k]-(0 if k==j else b)) for k,c in enumerate((x,y,z))) for s,j in vs],fs,m)

def turn(x,y,z,profile,m,n=24,axis=Z,closed=False):
    """Turned section, profile ordered along the shaft as (axial coordinate, radius)."""
    q=V(axis).normalized()
    u=q.orthogonal().normalized(); v=q.cross(u)
    ring=[cos(i*tau/n)*u+sin(i*tau/n)*v for i in range(n)]
    p=V((x,y,z))
    vv=[p+q*a+t*rad for a,rad in profile for t in ring]
    l=len(profile)
    ff=[]
    for k in range(l if closed else l-1):
        a=k*n; d=(k+1)%l*n
        ff.extend((a+i,a+(i+1)%n,d+(i+1)%n,d+i) for i in range(n))
    if not closed:ff.extend([tuple(reversed(range(n))),tuple(range(n*l-n,n*l))])
    add(vv,ff,m)
def cyl(x,y,z,radius,h,m,n=20,axis=Z,b=0):
    a=h*.5
    b=min(a*.92,b,radius*.79)
    pr=[(-a,radius),(a,radius)] if not b else [(-a,radius-b),(-a+b,radius),(a-b,radius),(a,radius-b)]
    turn(x,y,z,pr,m,n,axis)
def rim(x,y,z,rad,wire,m,n=28,k=6,axis=Z):
    turn(x,y,z,[(wire*sin(i*tau/k),rad+wire*cos(i*tau/k)) for i in range(k)],m,n,axis,True)
def rod(a,b,rad,m,n=10):
    v=V(b)-V(a)
    cyl(*((V(a)+V(b))*.5),rad,v.length,m,n,v)
def tube(path,rad,m,n=7):
    path=list(map(V,path))
    vv=[];ff=[]
    for i,p in enumerate(path):
        t=(path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
        if not i:u=t.orthogonal().normalized()
        v=t.cross(u).normalized()
        u=v.cross(t)
        vv.extend(p+rad*(u*cos(j*tau/n)+v*sin(j*tau/n)) for j in range(n))
        if i:
            a=(i-1)*n
            ff.extend((a+j,a+(j+1)%n,a+n+(j+1)%n,a+n+j) for j in range(n))
    ff.extend([tuple(reversed(range(n))),tuple(range(len(vv)-n,len(vv)))])
    add(vv,ff,m)
def text(s,x,y,z,sz,m=INK,flat=False,sl=0):
    d=bpy.data.curves.new('IRON_print_'+s,'FONT')
    d.body=s;d.align_x='CENTER';d.align_y='CENTER'
    d.size=sz*.001; d.resolution_u=3;d.shear=sl
    d.materials.append(MAT[m])
    o=obj('type_'+s,d)
    o.location=(T@V((x,y,z)))*.001
    o.rotation_euler=(T.to_3x3()@M.Rotation(0 if flat else pi/2,3,'X')).to_euler()
    return o
def screw(x,y,z,rad=1.45,m='brass',up=False):
    with local(x,y,z,0,0 if up else pi/2):
        if rad>=1.58:
            with local(0,0,0,r(-pi,pi)):slotted_head(rad,m)
            return
        cyl(0,0,.14*rad,rad,.48*rad,m,14,Z,.105*rad)
        with local(0,0,0,r(-pi,pi)):
            box(0,0,.393*rad,1.61*rad,.215*rad,.074*rad,INK)



# ---- Stock-bank construction
def cabinet():
    for L,W,n,rows,y,h,wood in [(-433,271,3,3,358,39,'walnut'),(-157,257,2,3,331,48,'sapele'),(105,326,3,1,373,48,'peat')]:
        group('casier_'+wood)
        depth=496-y
        c=L+W/2
        top=13+rows*h
        box(c,y+depth/2,5,W+3,depth+5,10,wood,2)
        box(c,y+depth/2,top+5,W+4,depth+6,10,wood,1.8)
        box(c,y-1,top-1,W+1,5,4,'fume',.8)
        box(c,y+depth-4,top*.5,W,8,top,wood,1)
        box(c,y+depth/2+25,top*.5,W-7,depth-51,top,INK)
        slot=(W-10)/n
        for i in range(n+1):
            box(L+5+slot*i,y+depth/2,top*.5+3,8 if i in (0,n) else 4,depth,top-5,wood,.9)
        for j in range(rows):
            box(c,y+depth/2,11+j*h,W-7,depth,3,wood,.5)
            for i in range(n):
                ix={-433:0,-157:9,105:15}[L]+j*n+i
                drawer(ix,L+5+slot*(i+.5),y,12+h*(j+.5),slot-5,h-5,wood)
    group('petit coffre')
    box(268,434,143,319,115,144,'peat',2.5)
    box(268,431,220,325,124,11,'fume',2)
    for z in (76,184,192,211):box(268,376,z,318,6,4,'fume',1)
    for x in (116,420):box(x,376,131,10,6,104,'fume',1.1)
def drawer(i,x,y,z,w,h,wood):
    out=OPEN.get(i,r(-.8,1.9))
    angle={7:-.021,12:.022,13:-.017}.get(i,0)
    with local(x,y-out,z,r(-.006,.006)+angle,0,r(-.008,.008)):
        face='pear' if i==12 else (U.choice(['rose','honey','walnut']) if i in (0,5,7,11) else wood)
        box(0,5,0,w,10,h,face,1.26)
        with independent_seed(1808+i):
            face_scars(i,w,h,i!=12)
        if i in OPEN:
            for side in (-1,1):box(side*(w/2-3),35,-1,5,53,h-6,'honey',.6)
            box(0,34,-h/2+3,w-4,53,4,face,.5)
        with independent_seed(3290+i):
            if i in (13,16,7):
                # Folded packet tips and the frayed tab of the index.
                for k in range(3):
                    with local((15 if i!=16 else -16)+r(-6,6),11.9+2*k,16+r(-1,4),r(-.06,.06),-.073,r(-.164,.126)):
                        pw=r(29,43)
                        box(0,0,0,pw,1,15,U.choice(['greyboard','cream','kraft','sage']),.21)
                        box(0,-.59,5.8,pw-3,.14,.47,'bordeaux')
                        if k==0:jot(['34','6','12'][[13,16,7].index(i)],0,-.61,3,.565,'pen')
            finger_wear(i)
        with local(r(-1,1),-.1,3,r(-.004,.004),0,r(-.029,.029)):
            width=min(w-15,68 if i>=9 else 56)
            metal=U.choice(['bronze','brass','tin']) if i<9 else 'bronze'

            with independent_seed(553+i):
                brass_card(i,width,metal)
                pull(i)

@contextmanager
def independent_seed(seed):
    state=U.getstate()
    U.seed(seed)
    try:yield
    finally:U.setstate(state)



# ---- Watchmaker’s lathe
def wheel(x,y,z,R,angle,front=False):
    with local(x,y,z,0 if front else pi/2,pi/2):
        cyl(0,0,0,.26*R,22,'iron',24,Z,1)
        cyl(0,0,12,.22*R,4,'brass',6,Z,.55)
        screw(0,0,14,2.5,'steel',True)
        rim(0,0,2,R,3.6,'polished',56,14)
        rim(0,0,2,R+2.9,.84,'nickel',56,5)
        rim(0,0,2,R-3.2,1,'black',40)
        for i in range(4):
            with local(0,0,0,angle+i*pi/2):
                rod((0,4,0),(0,R,2),2.7,'steel')
                if not i:
                    turn(0,R,2,[(0,4.3),(6,4.7),(8,2.7),(15,2.7),(16,4),(23,4)],'brass',15)
                    turn(0,R,14,[(0,4.6),(3,6.4),(12,5),(20,6.7),(24,6.2),(26,3)],'bakelite',18)
                    screw(0,R,26,1.5,'tin',True)
                    rim(0,R,21.5,6.31,.79,'polished',18,5)

def graduated(x,y,z,R,axis=X):
    with local(x,y,z,pi/2 if axis==X else 0,pi/2):
        turn(0,0,0,[(-9,R-2),(-7,R),(5,R),(6,R-2),(8,R-2),(9,R),(12,R),(13,R-1)],'tin',36)
        for i in range(60):
            with local(0,0,0,i*tau/60):
                box(0,-R,2 if i%5 else .3,.49,.34,5 if i%5 else 9,INK)

def belt():
    group('cuir cousu')
    # Equal ratio on the middle step. Straight tangent runs, two half circles.
    a=math.atan2(126-211,183)
    path=[]
    for y,z,t in [(183,126,a-pi/2),(0,211,a+pi/2)]:
        for i in range(25):
            t0=t+pi*i/24
            path.append((y,z,cos(t0),sin(t0)))
    v=[];f=[]
    for i,(y,z,c,s) in enumerate(path):
        for x,R in [(-151,44.6),(-151,40.7),(-133,40.7),(-133,44.6)]:
            v.append((x,y+R*c,z+R*s))
        j=(i+1)%len(path)
        for k in range(4):
            f.append((4*i+k,4*i+(k+1)%4,4*j+(k+1)%4,4*j+k))
    add(v,[tuple(reversed(p)) for p in f],'suede')
    for x in (-151,-133):
        tube([(x,y+c*44,z+s*44) for y,z,c,s in path+[path[0]]],.71,'wear',6)
    for k in range(7):
        t=a+pi*.72+k*.028
        tube([(-151+r(-1,1)-3*j/7,45*cos(t+j*.021),211+45*sin(t+j*.021)+j*.43) for j in range(7)],.3,'kraft',5)
    for k in range(6):
        x=-150+3*k
        rod((x,-42,197),(x+1,-44.9,204),.62,'cream',6)

def pulley(x,y,z,R):
    turn(x,y,z,[(-14,R-2),(-13,R),(-10,R),(-9,R-2),(-6,R-2.6),(6,R-2.6),
        (9,R-2),(10,R),(13,R),(14,R-2)],'tin',40,X)
    cyl(x,y,z,R-2.4,16,'bronze',36,X)
    for sign in (-1,1):rim(x+sign*13.5,y,z,R-4,.75,'silver',28,5,X)
def motor():
    group('moteur')
    box(-9,183,47,179,113,11,'iron',2)
    box(-9,183,62,110,71,29,'japan',4)
    turn(-14,183,126,[(-68,39),(-61,54),(-49,59),(-45,62),(52,62),
            (64,58),(78,46),(81,20)],'japan',48,X)
    cyl(-144,183,126,11,170,'steel',28,X,1)
    for i in range(3):pulley(-173+i*31,183,126,34+9*i)
    for i in range(15):cyl(-54+i*6.7,183,126,66,2.6,'iron' if i%7==0 else 'japan',36,X,.7)
    for x in (-75,50):
        rim(x,183,126,54,2,'brass',32,6,X)
        for t in range(6):
            cyl(x,183+47*sin(t*tau/6),126+47*cos(t*tau/6),4,26,'steel',8,X,.6)
    cyl(67,183,126,25,5,'iron',28,X,1.3)
    for i in range(8):
        y=183+(i-3.5)*5.3
        box(69.5,y,126,1,3,2*sqrt(21**2-(y-183)**2),INK)
    box(11,178,194,43,44,26,'bakelite',5)
    for y in (165,191):
        for x in (-2,24):screw(x,y,207,2.3,'tin',True)
    belt()
def cables():
    group('gaines')
    paths=[[(31,178,195),(75,171,195),(98,137,144),(133,122,65),(195,115,48),(246,99,47),(264,20,47),(247,-73,52)],
          [(-100,183,95),(-153,255,77),(-253,307,49),(-297,258,28),(-318,181,6),(-307,36,6),(-300,-49,7),(-269,-78,46)],
          [(53,171,109),(102,150,62),(168,230,53),(209,274,14),(200,309,6),(120,340,6),(80,294,6),(104,268,6),(163,257,6)]]
    assert len(paths)==CABLE_RUNS
    for ix,pts in enumerate(paths):
        path=[]
        for j in range(len(pts)-1):
            p,q,s,t=[V(pts[max(0,min(len(pts)-1,j+i))]) for i in (-1,0,1,2)]
            for k in range(14):
                u=k/14
                a=q+(s-p)*u*.5+(p*2-q*5+s*4-t)*(u*u/2)+(-p+q*3-s*3+t)*(u*u*u/2)
                a.z=max(a.z,5.1)
                path.append(a)
        path.append(pts[-1])
        path=list(map(V,path))
        tube(path,5,'rope' if ix!=1 else 'bakelite',12)
        if ix==0:flex_thread(path)
        for j in (14,42):
            d=(path[j+1]-path[j]).normalized()
            for k in range(6):
                p=path[j]+V((r(-4,4),r(-4,4),r(1,5)))
                tube([p,p+V((1,2,2))+d*5,p+V((3,r(-4,6),r(3,8)))+d*r(7,14)],.33,'kraft' if k%2 else 'rope',5)
    for i in range(6):
        cyl(45+i*4.2,176-i*.8,195,6.4+i*.18,6.1,'black' if i%2 else 'bakelite',15,(1,-.18,.01),.5)
    for x in (-248,247):
        box(x,-75,55,74,60,28,'bakelite',5)
        box(x,-75,70,65,51,4,'black',2)
        for s in (-1,1):
            for t in (-1,1):screw(x+26*s,-75+19*t,72,2.3,'tin',True)
        cyl(x,-75,74,17,6,'tin',26,Z,1.4)
        cyl(x,-75,80,9,9,'bakelite',8,Z,.9)
        rod((x,-75,80),(x+6,-64,94),3,'silver')
        with independent_seed(251+x):switch_details(x)
def headstock():
    group('broche')
    for x in (-208,-79):
        box(x,0,150,49,78,34,'japan',6)
        box(x,0,178,38,55,62,'japan',5)
        cyl(x,0,211,32,42,'japan',42,X,2)
        for d in (-1,1):
            cyl(x+22*d,0,211,23,4,'brass',32,X,1)
            cyl(x+25*d,0,211,19,3,'steel',32,X,.7)
        box(x,-31,185,34,11,22,'japan',3)
        screw(x,-37,184,5,'steel')
        turn(x,0,241,[(0,8),(5,8),(6,5),(9,5),(10,8),(12,8),(13,5)],'brass',18)
        cyl(x,0,255,3.8,3,'tomato',16,Z,1)
        for s in (-1,1):
            cyl(x+s*14,-39,151,5,6,'steel',6,F,.8)
    cyl(-155,0,211,14,258,'steel',32,X,.7)
    for i in range(3):pulley(-173+i*31,0,211,52-i*9)
    turn(-264,0,211,[(-22,10),(-21,18),(-18,22),(-8,22),(-6,19),(2,19),(4,16),(19,16)],'iron',34,X)
    for i in range(26):
        a=tau*i/26
        cyl(-277,22*sin(a),211+22*cos(a),1.08,9,'tin',6,X)
    group('mandrin trois mors')
    turn(-34,0,211,[(-21,19),(-19,22),(-14,22),(-12,31),(-10,33),(14,33),(16,31),(16,24),(17,24)],'steel',44,X)
    for x in (-40,-23):cyl(x,0,211,33.12,1.5,'iron',40,X)
    with local(-16,0,211,pi/2,pi/2):
        for i in range(3):
            with local(0,0,0,tau*i/3+.35):
                cyl(0,33,-15,5,1.4,'black',12,Y)
                box(0,18,0,12,27,2,'iron',1)
                for j in range(3):
                    box(0,17-j*3,2.5+j*4,9,22-j*6,4.6,'silver',.85)
    turn(6,0,211,[(-13,5),(3,5),(4,9),(10,9),(11,5),(21,5),(22,2),(37,2)],'brass',28,X)
    for x in (5,10,23,25):cyl(x,0,211,5.1,.9,'bronze',24,X)
def carriage():
    group('chariot')
    box(28,-15,136,65,110,23,'japan',4)
    box(28,-34,151,79,146,10,'silver',2)
    box(28,-62,161,51,78,12,'iron',1.4)
    box(28,-61,171,65,71,9,'steel',1)
    cyl(28,-56,181,31,14,'iron',24,Z,1)
    with local(28,-54,188,.248):
        box(0,0,16,38,33,34,'japan',3)
        box(0,6,20,9,76,9,'silver',1)
        box(0,0,34,42,39,6,'iron',.8)
        for t in (-1,1):
            for s in (-1,1):cyl(13*t,12*s,40,4,7,'tin',6,Z,.7)
        cyl(0,0,45,7,17,'steel',16,Z,1)
        rod((0,5,48),(34,-37,52),3,'steel')
        cyl(34,-37,52,7,16,'bakelite',16,(34,-42,4),2.9)
    cyl(28,-103,147,6,44,'steel',20,Y)
    graduated(28,-112,147,13,F)
    wheel(28,-136,147,24,.6,True)
    # Tailstock with quill, split locking lug, live centre and scale.
    group('poupee mobile')
    box(165,0,149,124,83,21,'chipped',4)
    box(158,0,166,87,65,32,'chipped',5)
    box(158,0,183,64,52,46,'japan',7)
    cyl(163,0,211,30,116,'japan',40,X,3)
    for x in (110,213):
        cyl(x,0,211,31,13,'japan',36,X,1.1)
        rim(x,0,211,31,1.2,'gold',36,6,X)
    turn(86,0,211,[(-43,.41),(-24,10),(-19,10),(-18,15),(-12,15),(-10,16),(16,16),(18,21),(21,21)],'silver',32,X)
    for x in range(78,103,3):box(x,-16,211,.55,1,4 if x%2 else 8,INK)
    cyl(236,0,211,11,61,'steel',22,X,.5)
    graduated(234,0,211,23)
    wheel(266,0,211,35,-.94)
    turn(151,0,236,[(0,13),(8,11),(10,7),(16,7),(17,9),(22,8)],'brass',18)
    rod((140,5,254),(186,-27,271),3.8,'steel')
    cyl(186,-27,271,8,26,'bakelite',18,(46,-32,17),3.5)
    for x in (133,196):
        cyl(x,-39,149,8,14,'iron',6,F,.9)
        screw(x,-46,149,4,'silver')
    box(156,-27,189,52,3,19,'bronze',1.1)
    text('Nº  6214',156,-28.62,189,9,'cream')
    for x in (134,178):screw(x,-28,189,1.8,'brass')

def machine():
    group('banc')
    box(0,73,18,596,378,36,'sapele',4)
    box(0,73,38,590,372,7,'walnut',1.8)
    for h in (9,29):
        box(0,-116,h,587,2,2,'wear',.56)
    box(-116,-117,19,108,3,27,'bronze',1.35)
    text('T O U R   8 mm',-116,-118.6,18,11,'cream')
    for x in (-161,-71):screw(x,-118.5,19,2.6,'brass')
    box(0,-2,44,453,163,6,'iron',2)
    for x in (-142,158):
        box(x,0,55,91,118,18,'japan',5)
        turn(x,0,61,[(0,43),(5,41),(12,31),(27,23),(41,24),(57,32)],'japan',32)
        for a in (-30,30):
            for y in (-45,45):
                cyl(x+a,y,65,7,3,'iron',18)
                cyl(x+a,y,69,5,7,'steel',6,Z,.9)
        rim(x,0,72,33,1.4,'brass')
        cyl(x,0,118,34,75,'japan',32,X,2)
    cyl(0,0,117,26,523,'steel',44,X,1.1)
    box(0,0,138,530,39,12,'silver',1.2)
    for x in (-264,264):
        cyl(x,0,117,26,8,'iron',32,X,1)
        cyl(x,0,117,16,9,'black',30,X,1)
    with local(268.6,0,117,pi/2):
        rim(0,0,0,12.4,.53,'tin',28,7,F)
        cyl(0,0,0,9,1,'iron',30,F,.33)
        screw(0,-.61,0,5,'steel')
    cyl(-8,-46,109,6.28,472,'steel',24,X,.5)
    for x in (-213,-159,28,141,212):
        box(x,-34,115,18,39,32,'iron',3)
        cyl(x,-46,109,12,21,'brass',20,X,.75)
        screw(x,-54,115,3,'steel')
    headstock()
    carriage()
    motor()
    cables()



# ---- Package entry point
def build():
    global T,batch,coll
    U.seed(SEED)
    coll=bpy.data.collections.new('IRON')
    bpy.context.scene.collection.children.link(coll)
    batch=None
    palette()
    l0,l1,l2,_=[v*1000 for v in base.LATHE_XY]
    a,b,c,_=[v*1000 for v in base.RACK_XY]
    T=M.Translation(((a+b)/2,c-240,1000*base.TOP))
    cabinet()
    U.seed(SEED_STOCK)
    stock()
    U.seed(SEED_KEYS)
    keys()
    U.seed(SEED_BRUSHES)
    brushes()
    U.seed(SEED_SLEEVES)
    drill_stock()
    U.seed(SEED_FRONT)
    front()
    U.seed(SEED_TOOLS)
    tools()
    T=M.Translation(((l0+l1)/2,l2+565,base.TOP*1000))
    with local(0,0,0,.043):
        machine()
        shavings()
        with independent_seed(95):wire_cluster()
        with independent_seed(506):crossfeed()
        with independent_seed(962):oiler()
        with independent_seed(493):machine_wear()
        with independent_seed(847):machining_chips()
        with independent_seed(118):belt_spare()
        with independent_seed(442):motor_details()
        with independent_seed(6216):fine_lathe()
    T=M.Translation(((a+b)/2,c-240,1000*base.TOP))
    paste_ups()
    with independent_seed(864):shelf_extras()
    with independent_seed(673):spare_dies()
    with independent_seed(492):loose_tooling()
    with independent_seed(253):tool_marks()
    with independent_seed(1779):spring_stock()
    with independent_seed(873):case_finish()
    with independent_seed(1031):bench_traces()
    group(None)



# ---- Staking set, collet index and vice
def knurl(x,y,z,rad,h,m,count=20,slant=.14,n=5,width=.42):
    for k in range(count):
        a=k*tau/count
        rod((x+rad*cos(a),y+rad*sin(a),z-h/2),
            (x+rad*cos(a+slant),y+rad*sin(a+slant),z+h/2),width,m,n)
def pad(x,y,z,radius=16):
    cyl(x,y,z,radius,1.2,'silver',28,Z,.32)
    for j in range(4):
        rr=r(radius*.3,radius*.96)
        cyl(x,y,z+.62+j*.04,rr,.07,U.choice(['tin','steel','silver']),24)
def press():
    # A staking set with a rotatable die plate and screw ram, open toward the worker
    group('potence')
    box(0,13,7,113,135,14,'japan',5)
    box(0,14,15,103,125,6,'iron',2)
    for x in (-44,44):
        for y in (-40,66):
            screw(x,y,18,3.4,'steel',True)
    turn(0,-7,18,[(0,48),(5,48),(6,44),(12,43),(14,45),(17,45)],'japan',44)
    cyl(0,-7,36,41,3,'brass',52,Z,.6)
    die_plate()
    # Column, collar and overhung cross head
    turn(0,54,18,[(0,25),(9,25),(11,22),(16,21),(19,17),(158,17),
            (160,14),(168,14),(170,18),(175,18),(177,14)],'iron',36)
    cyl(0,54,104,17.25,91,'silver',36,Z,.45)
    for z in (44,137,180):rim(0,54,z,18,2,'brass',28,7)
    box(0,8,157,41,101,36,'japan',8)
    box(0,14,166,52,99,20,'japan',6)
    for x in (-21,21):box(x,5,153,6,57,15,'iron',2.6)
    cyl(0,54,158,26,39,'japan',32,Z,2.3)
    turn(0,-35,124,[(0,14),(2,16),(9,16),(10,20),(16,23),(51,23),(54,18),(64,18),(65,15)],'chipped',40)
    for z in (130,180,188):
        rim(0,-35,z,17,1.7,'brass',28)
    cyl(0,-35,143,9,167,'steel',24,Z,.66)
    cyl(0,-35,64,5,19,'brass',20,Z,.62)
    cyl(0,-35,54,1.32,6,'silver',15,Z,.26)
    rim(0,-35,61,8.9,.55,'bronze',24,6)
    rim(0,-35,78,9.03,.46,'iron',24,6)
    with local(0,-35,0,.937):
        for k in range(18):
            box(0,-9.03,84+2*k,3.4 if k%5==0 else 1.81,.19,.34,'iron')
    for k in (-1,1):
        with local(k*23.9,5,152,k*pi/2):
            box(0,0,0,54,1.44,11.5,'bronze',.58)
            text('D É P O S É',0,-.88,.2,6.33,'cream')
            for x in (-22,22):screw(x,-.82,0,1.38,'black')
    turn(0,-35,186,[(0,13),(7,13),(8,10),(34,10),(35,13),(39,13)],'brass',24)
    threaded_rod(0,-35,194,11.83,26,3.2,'brass')
    with independent_seed(418):grips()
    cyl(0,-35,231,18,19,'iron',28,Z,2)
    knurl(0,-35,231,18,12,'steel',37,.16,5,.61)
    with local(0,-35,232,-.25):
        cyl(5,0,0,4.3,150,'silver',16,X)
        for x in (-68,77):
            cyl(x,0,0,8,12,'key brass',18,X,2.5)
        for x in (-72,81):rim(x,0,0,7.74,.61,'polished',18,6,X)
    for x,y,z in ((0,54,151),(0,-35,150)):
        cyl(x+28,y,z,5,34,'silver',12,X,1)
        cyl(x+43,y,z,11,12,'brass',18,X,1)
        with local(x+49,y,z,pi/2):screw(0,0,0,4.5,'iron')
    box(0,-58,154,26,1.8,13,'bronze',.8)
    text('8 3 6',0,-59.1,154,6,'cream')
    # Removable die clamp and foot
    cyl(0,-56,26,5,27,'steel',14,F)
    cyl(0,-71,26,10,9,'brass',24,F,.8)
    screw(0,-76,26,3,'black')

def stake_block():
    group('brochoir')
    # Four full rows, one row with two blank end panels.
    box(0,0,19.5,161,96,39,'walnut',2.6)
    box(0,0,4,164,98,8,'sapele',1)
    for s in (-1,1):
        box(s*76.32,0,43.91,5.26,90,11.1,'honey',.91)
        box(0,s*45,43.91,157,4,11.1,'honey',.69)
        box(s*65.6,34.4,44,16.4,17.2,11,'honey')
        screw(s*66,34.4,49.4,2.35,'black',True)
    holes=U.sample(range(PUNCHES+EMPTY),EMPTY)
    for i in range(PUNCHES+EMPTY):
        row=i//9
        x=(i%9-4)*16.4+(16.4 if row==4 else 0);y=-34.4+17.2*row
        rad=3.4+i*.049
        outline=[]
        for a in range(4):
            for k in range(5):
                t=a*pi/2
                u=2*k/5-1
                outline.append((x+8.2*(u*cos(t)+sin(t)),y+8.6*(u*sin(t)-cos(t))))
        pierce(outline,x,y,49.5,rad+.7,10.6,.77,'honey','fume',True)
        text(str(i+1),x,y-6.88,49.589,3.12,INK,True)
        if i in holes:continue
        h=24+row*8+r(-7.6,9.1)
        m=U.choice(['silver','steel','iron','tin','steel','steel'])
        rx,ry=r(-.063,.061),r(-.057,.064)
        if i in (1,4,12,25,34):continue
        if i in (0,7,16,29):m='blue'
        if i in (9,23):m='worn iron'
        if i in (3,22,39):m='polished'
        with local(x,y,49,0,rx,ry):
            turn(0,0,0,[(-9,rad),(h-6,rad),(h-5,rad+.3),(h-2,rad+.3),
                 (h-1,rad-.4),(h,rad-.4),(h+2,rad*.59),(h+5,rad*.55),(h+6,rad*.35)],m,16)
            cyl(0,0,h-8.5,rad+.07,1.2,'blue' if i%3 else 'brass',16)
            cyl(0,0,h-12,rad+.11,.7,'bronze' if i%2 else 'black',16)
            if i in (3,7,15,19,23,29,33,38):
                cyl(0,0,h-13.62,rad+.21,3.39,'wax' if i%3 else 'brass',16,Z,.14)
                cyl(0,0,h-15.91,rad+.18,.63,'polished',16)
            if i%5:
                cyl(0,0,h+6,rad*.31,3+i%5,'silver',10)
            else:cyl(0,0,h+6.1,rad*.29,.36,INK,10)
    for s in (-1,1):
        box(s*74,-48,27,11,1.2,34,'tin',.46)
        for z in (16,38):screw(s*74,-48.7,z,2.1,'steel')
        box(s*80,0,22,2.6,40,15,'bronze',1.21)
        for y in (-14,14):
            with local(80.7*s,y,22,pi*s/2):screw(0,0,0,2,'steel')
    box(0,-48,25,67,2,22,'bronze',.65)
    text('P O I N Ç O N S',0,-49.2,26,7.5,'cream')
    for x in (-30,30):screw(x,-49,25,1.6,'brass')
    rubbed_edge(0,-48.03,10,146,False,22)

def pierce(boundary,cx,cy,top,rad,depth,bevel,m,inside,natural=False):
    """One patch of a perforated plate. Follow perimeter CCW as seen from above."""
    n=len(boundary)
    v=[(x,y,top) for x,y in boundary]
    f=[]
    for dr,z in ((bevel,top),(0,top-bevel),(-.08,top-depth)):
        for x,y in boundary:
            t=math.atan2(y-cy,x-cx)
            v.append((cx+(rad+dr)*cos(t),cy+(rad+dr)*sin(t),z))
    for j in range(n):
        k=(j+1)%n
        f.append((j,k,n+k,n+j))
    add(v[:2*n],f,m)
    add(v[n:n*3],f,'wear' if natural else 'silver')
    add(v[2*n:],f,inside)
    cyl(cx,cy,top-depth,rad,.26,INK,n)
def die_plate():
    turn(0,-7,0,[(37.5,38.5),(38.4,40),(51.46,40),(52.5,39),(52.5,35.4),
                 (45,35.4),(45,18),(52.5,18),(52.5,16.82)],'steel',72)
    knurl(0,-7,44.44,40,8,'tin',84,.077,5,.68)
    rim(0,-7,49.55,40,.4,'black',60,5)
    rim(0,-7,39.4,40,.4,'black',60,5)
    pad(0,-7,53,14)
    cyl(0,-7,57,6,8,'silver',24,Z,.8)
    screw(0,-7,61,4,'blue',True)
    for j in range(HOLES_IN_DIE):
        a=j*tau/HOLES_IN_DIE
        rad=1.27+2.73*j/17
        with local(0,-7,0,a):
            boundary=[]
            for u,v in ((35.41,1),(18,-1)):
                for k in range(7):
                    t=v*pi/HOLES_IN_DIE*(-1+k/3)
                    boundary.append((u*sin(t),-u*cos(t)))
                for k in range(1,10):
                    r0=u-v*(35.41-18)*k*.1
                    boundary.append((r0*sin(v*pi/HOLES_IN_DIE),-r0*cos(v*pi/HOLES_IN_DIE)))
            pierce(boundary,0,-28,52.5,rad,7.4,.39,'steel','iron')
            text(str(j+1),0,-20.42,52.599,3.27,'blue',True)
            box(0,-34.39,52.554,.36,1.97,.147,INK)
            if j%3==0:box(0,-37.1,52.594,.72,1.62,.15,'bronze')

def slotted_collet(rad,h,m,inner):
    # Three sprung jaws. The actual slit runs back into the waist.
    turn(0,0,0,[(-4,5.38),(h-10,5.38),(h-9.7,5.16),(h-8.6,5.16),(h-8.4,5.4),
                 (h-8.1,5.4),(h-8.1,inner),(h-10,inner)],m,28)
    cyl(0,0,h-9.13,5.28,.93,'blue' if inner<2.7 else 'bronze',26)
    cyl(0,0,h-8.113,inner,.118,INK,22)
    for i in range(3):
        v=[];f=[]
        for z,rr in ((h-8.1,5.37),(h-7,5.74),(h-3,rad-.11),(h-2.82,rad),(h-.65,rad),
                    (h-.18,rad-.43),(h,rad-1),(h,inner+.33),(h-.35,inner),(h-8.1,inner)):
            angle=.226/rr
            for j in range(11):
                a=i*tau/3+angle+(tau/3-2*angle)*j/10
                v.append((rr*cos(a),rr*sin(a),z))
        for k in range(10):
            for j in range(10):
                p=k*11+j;q=(k+1)%10*11+j
                f.append((p,p+1,q+1,q))
        f.append(tuple(k*11 for k in range(10)))
        f.append(tuple(k*11+10 for k in reversed(range(10))))
        add(v,f,m)
def collet_set():
    group('pinces fendues')
    box(0,0,13.5,68,137,27,'rose',2.5)
    box(0,0,3,69,138,6,'sapele',1)
    for j in range(COLLETS+1):
        x=(j%3-1)*21
        y=(j//3-2.5)*21.3
        rad=6.4+(j%5)*.46
        with local(x,y,0):
            outline=[]
            for a in range(4):
                for k in range(8):
                    t=a*pi/2
                    u=2*k/8-1
                    outline.append((10.5*(u*cos(t)+sin(t)),10.65*(u*sin(t)-cos(t))))
            pierce(outline,0,0,33,6.36,6,.61,'walnut','fume',True)
            text(str(j+2),0,-8.6,33.115,3.44,'cream',True)
            if j in (2,4,10,14):continue
            h=17+j*.56+r(-5.5,5.8)
            m=U.choice(['polished','steel','tin','iron','steel','steel'])
            m={0:'worn iron',6:'gunmetal',8:'blue',13:'worn iron',16:'nickel'}.get(j,m)
            with local(0,0,33,r(0,2),r(-.061,.061),r(-.073,.074)):
                slotted_collet(rad,h,m,.78+j*.17)
                if j in (0,5,8,12,15,17):
                    cyl(0,0,h-12,5.55,1.31,'brass' if j%2 else 'blue',20)
                    cyl(0,0,h-13.6,5.54,.54,'gold' if j%2 else 'nickel',20)
            with independent_seed(j+41):
                for k in range(12):
                    a=r(-pi,pi)
                    fleck(7.42*cos(a),7.42*sin(a),33.055,r(.26,1.67),r(.21,.94),U.choice(['oil','rust','old edge']),True,6)
    for s in (-1,1):
        box(s*32.25,0,29.1,1.51,129,7.83,'walnut',.46)
        box(0,s*65,29.1,66,2.24,7.81,'walnut',.59)
        box(s*33.54,0,9,1,130,5,'sapele',.42)
    box(0,-68.4,17,39,1,13,'kraft',.42)
    text('Ø  8   mm',0,-69,17,6.3)
    for x in (-26,26):screw(x,-68.2,17,1.7,'bronze')
    rubbed_edge(0,-68.55,24.1,61,False,8)
    with local(33.95,0,0,pi/2):
        sticker(-37,-.11,17,27,13,.16,'18','cream')
        for z in (24,5):rubbed_edge(0,-.063,z,116,False,16)
        for i in range(14):
            y=r(-62,62)
            with local(y,0,r(5,23),0,0,r(-.36,.27)):
                fleck(0,-.19,0,r(.3,6),r(.12,.31),U.choice(['wear','peat','sapele']))
        for x in (-55,55):
            screw(x,-.33,17,1.16,'black')

def vice():
    group('etau')
    turn(0,0,0,[(0,61),(8,61),(10,58),(13,49),(15,49),(18,54),(26,54),
          (30,47),(35,37),(49,31),(52,41)],'japan',36)
    rim(0,0,16,52,2.5,'bronze',32)
    for i in range(4):
        a=tau*(i+.5)/4
        cyl(42*cos(a),42*sin(a),30,7,6,'tin',6,Z,.65)
    box(0,0,65,80,95,47,'japan',9)
    box(0,-12,63,57,144,23,'steel',2.2)
    for s in (-1,1):
        box(0,25*s,92,66,34,54,'japan',6)
        box(0,28*s,118,98,37,21,'iron',3)
        box(0,10*s,118,97,6,23,'steel',.6)
        pad(0,27*s,129,12)
        for x in (-37,37):screw(x,28*s,128,2.8,'blue',True)
    box(0,-27,130,61,42,3,'suede',1)
    box(0,-46,111,61,4,41,'suede',1)
    box(0,-6,120,61,3,21,'suede',1)
    box(0,-52,81,62,23,67,'japan',8)
    turn(0,-62,65,[(0,21),(6,21),(8,16),(14,16),(17,12),(30,12),(33,16),(38,16)],'silver',28,F)
    rod((-39,-89,10),(33,-89,113),4,'steel')
    for x,z in [(-39,10),(33,113)]:cyl(x,-89,z,7.5,10,'tin',18,(72,0,103),1.8)
    cyl(65,0,49,5,61,'steel',14,X)
    cyl(95,0,49,9,14,'bakelite',16,X,2)
    screw(0,-101,65,5,'iron')
def front():
    with local(-536,-87,0,.24):press()
    with independent_seed(3023):
        with local(-648,-225,0,-.132):stake_block()
    with independent_seed(2302):
        with local(-482,108,0,.061):collet_set()
    with local(-1083,-72,0,-.34):vice()



# ---- Cases and loose measuring tools
def tool_case(w,d,wood,lining,angle,desc):
    # Hinged clamshell, grooved insert, folded brass corners and clasp
    box(0,0,3,w,d,6,wood,1.5)
    box(0,0,7,w-7,d-7,4,lining,1)
    for s in (-1,1):
        box(s*(w/2-2.5),0,11,5,d,14,wood,.8)
        box(0,s*(d/2-2.5),11,w-9,5,14,wood,.8)
        cyl(s*w*.318,d/2,17,2.4,w*.15,'bronze',14,X,.44)
        box(s*(w/2-8),-d/2,10,15,2,15,'bronze',.8)
        for k in (5,11):screw(s*(w/2-k),-d/2-1,10,1.33,'tin')
    box(0,-d/2,11,26,3,15,'bronze',1.28)
    box(0,-d/2-2.2,13,11,3,6,'black',.61)
    for x in (-10,10):screw(x,-d/2-1.5,11,1.27,'brass')
    with independent_seed(w):case_corners(w,d)
    with local(0,d/2,17,0,angle):
        box(0,d/2,-5,w,d,7,wood,1.7)
        box(0,d/2,-.4,w-9,d-9,3,lining,1)
        for s in (-1,1):
            box(s*(w/2-2),d/2,0,4,d,10,wood,.85)
            box(0,d/2+s*(d/2-2),0,w-7,4,10,wood,.85)
            box(s*(w/2-12),d/2,1.3,1.24,d-20,.6,'bronze')
            box(0,d/2+s*(d/2-10),1.4,w-24,1.3,.6,'bronze')
            box(s*w*.325,8,1,w*.115,14,2.2,'tin',.69)
        box(0,d,2,19,2,9,'brass',.78)
        with independent_seed(w+53):
            if w==219:slip_in_case()
            elif w==194:velvet_lining()
            else:
                text(desc,-22,d*.57,1.35,9,'cream',True,.105)
                text('•    •    •',-22,d*.34,1.35,8,'brass',True)
def slim_tool(i,kind,total):
    # Ferrule, turned knob, steel tang and edge
    a=-total*.5
    R=5.25 if kind!='lime' else 4.45
    broken=kind=='burin' and i in (2,6)
    wood={'lime':('boxwood','old paint','honey','lacquer','boxwood','walnut','rose','boxwood','honey')[i],
          'burin':('boxwood','bakelite','bakelite','honey','bakelite','rose','bakelite')[i%7],
          'brunissoir':'rose'}[kind]
    start=a+(14 if broken else r(0,4))
    turn(start,0,0,[(0,2.3),(1,R-.6),(4,R),(8,R),(13,R*.86),(27,R*.96),(36,R*.79),
          (a-start+59,R*.61),(a-start+62,R*.6)],wood,14,X)
    if broken:
        for k in range(7):
            rod((start-1,0,0),(start-r(2,8),r(-3,3),r(-2,2)),1.31,'wear',5)
    cyl(a+59,0,0,R*.78,13,'brass' if i%3 else 'tin',16,X,.62)
    for x in (54,64):cyl(a+x,0,0,R*.81,.9,'bronze',14,X)
    cyl(a+69,0,0,2.04,10,'steel',12,X)
    l=total-74
    if kind=='lime':
        if i%3:
            box(a+73+l/2,0,0,l,5.6,3.1,'iron',.5)
            for j in range(int(l/2.8)):
                with local(a+75+j*2.8,0,1.58,.37):
                    box(0,0,0,.66,5.5,.26,'steel')
        else:turn(a+73,0,0,[(0,2.4),(l*.7,2),(l,.27)],'steel',8,X)
    elif kind=='burin':
        turn(a+73,0,0,[(0,2.5),(l-7,2.6),(l,.41)],'silver' if i%2 else 'steel',4+i%4,X)
    else:turn(a+73,0,0,[(0,2.1),(l-24,2.3),(l-17,3),(l-4,2.5),(l,1)],'silver',12,X)
def micrometer(i):
    group('palmer')
    # C frame, anvil, rule, thimble, ratchet
    metal=('japan','lacquer')[i]
    pts=[(-40,-5,8),(-40,-13,8)]+[(-15-25*cos(j*pi/20),-13-23*sin(j*pi/20),8) for j in range(1,21)]+[(10,-4,8)]
    tube(pts,6.65,metal,10)
    cyl(-40,0,8,7.2,14,'steel',18,X,.84)
    cyl(-29,0,8,3.8,11,'silver',16,X,.3)
    cyl(-3,0,8,3.2,30+i*6,'silver',16,X,.55)
    cyl(19,0,8,7.4,32,'tin',22,X,.7)
    box(20,0,15.4,29,.64,.31,INK)
    for j in range(18):box(9+j*1.39,1.4,15.35,.42,3+j%2*2,.48,INK)
    turn(49,0,8,[(-18,7.8),(-12,9),(-10,9),(-9,7.7),(12,7.7),(15,9),(19,9),(20,6.1)],'silver',22,X)
    for j in range(20):
        a=j*tau/20
        cyl(48,7.7*sin(a),8+7.7*cos(a),.68,16,'iron',5,X)
    cyl(74,0,8,5.1,11,'iron',16,X,.5)
    box(-15,-35,14,32,9,2,'bronze',.6)
    text('0 – 25 mm',-15,-35,15.16,4.8,'cream',True)
    for x in (-28,-2):screw(x,-35,15,1.34,'tin',True)
def caliper():
    group('pied a coulisse')
    box(0,0,3.1,162,12,3,'brass',.55)
    for j in range(75):
        box(-71+2*j,-3.21,4.61,.46,3.9 if j%5 else 5.7,.23,'bronze')
    for x in (-75,-29):
        box(x,-7,3.1,12,44,5,'brass',.8)
        box(x+(-3 if x< -40 else 3),-27,3.1,6,19,3,'gold',.58)
    box(-22,0,3.1,29,17,6,'brass',.75)
    cyl(-23,10,3,3,5,'iron',10,Y)
    screw(-23,0,6,3.1,'silver',True)

def rag(cx,cy,angle,w,d,h,cloth):
    group('chamoisine')
    with local(cx,cy,0,angle):
        def cloth_point(i,j):
            u=i/52;v=j/40
            f=sin(9*u+1.4*v)*cos(16*v-u)
            z=sin(pi*u)**.6*sin(pi*v)**.52
            wave=sin(16*u-4*v+sin(v*7))+1.1*cos(8*v+4*u)+.46*cos(33*u+5*v)
            x=(u-.5)*w+f*4+cos(5*v)*5
            y=(v-.5)*d+3*sin(u*12+v*9)
            lift=h*(.55+.15*wave)+5*f+1.6*sin(52*u+3*v)*sin(13*u+37*v)
            return x,y,1.04+lift*z+3*abs(f)+1.6*sin(5*u+v)**2
        v=[cloth_point(i,j) for i in range(53) for j in range(41)]
        start=len(ids)
        faces=[(i*41+j,(i+1)*41+j,(i+1)*41+j+1,i*41+j+1) for i in range(52) for j in range(40)]
        add(v,faces,cloth)
        for i in range(52):
            for j in range(40):
                oval=((i-34)/9)**2+((j-17)/6)**2
                smudge=((i-19)/7.6)**2+((j-9)/4.36)**2
                if oval<1+.43*cos(j*3+i)*sin(j*.85+i*.23) or smudge<1+.53*sin(i*3-j*.85) or i in (8,11,12) and j in (24,26,27):
                    ids[start+i*40+j]=slots.setdefault('oily cloth',len(slots))
                if j in (4,37) or j==6 and cloth=='linen':
                    ids[start+i*40+j]=slots.setdefault('stripe',len(slots))
        # Folded-under limb follows the outline and settles onto the wood.
        boundary=[(i,0) for i in range(52)]+[(52,j) for j in range(40)]
        boundary+=[(52-i,40) for i in range(52)]+[(0,40-j) for j in range(40)]
        rimpts=[cloth_point(i,j) for i,j in boundary]
        vs=[];fs=[]
        for k,(x,y,z) in enumerate(rimpts):
            vs.extend([(x,y,z),(.981*x,.981*y,z*.55),(.93*x,.93*y,.38),(.891*x,.891*y,.013)])
            a=4*k;b=4*((k+1)%len(rimpts))
            for n in range(3):
                fs.append((a+n,a+n+1,b+n+1,b+n))
        add(vs,fs,cloth)
        for j in (0,40,1,39):
            tube([cloth_point(i,j) for i in range(53)],.83 if j in (0,40) else .35,cloth if j in (0,40) else 'stripe',5)
        for i in (0,52):
            tube([cloth_point(i,j) for j in range(41)],.88,cloth,6)
            for j in range(22):
                p=V(cloth_point(i,r(0,40)))
                q=p+V((r(2,6)*(1 if i else -1),r(-1,1),r(-.5,2)))
                tube([p,p*.5+q*.5+V((0,.47,.28)),q],.42,cloth,5)
        with independent_seed(889):
            for j in (3,38):
                for i in range(0,52,2):
                    p,q=V(cloth_point(i,j)),V(cloth_point(i+1,j))
                    rod(p+V((0,0,.16)),q+V((0,0,.16)),.21,'cream',5)

def tools():
    group('coffret burins')
    with local(-859,-106,0,.122):
        tool_case(194,116,'sapele','velvet',1.97,'B U R I N S')
        for i in range(CUTTERS):
            with local(r(-4,4),(i-3)*13.9,14,r(-.023,.024)):
                length=r(141,164)
                if i!=3:slim_tool(i,'burin',length)
        # one graver lodged between the case lip and its neighbours
        with independent_seed(206):
            with local(-26,-17,23,-.381,0,.031):slim_tool(3,'burin',161)
    group('coffret limes')
    with local(-1051,-347,0,.151):
        tool_case(219,115,'petrol','rope',.138,'Limes  fines')
        for i in range(FILES):
            with local(r(-8,8),(i-4)*10.97,13.2,r(-.02,.019)):
                length=r(148,185)
                if i!=1:slim_tool(i,'lime',length)
        with independent_seed(670):
            with local(19,8,21.84,.368,0,-.009):slim_tool(1,'lime',179)
            for i in range(FILES):
                if i==1:continue
                cyl(-87+r(-3,3),(i-4)*10.97,13.4,4.61,7.9,'nickel' if i%2 else 'brass',12,X,.45)
    group('coffret polissage')
    with local(-555,-356,0,.227):
        tool_case(172,72,'honey','rope',1.47,'POLISSAGE')
        for i in range(BURNISH):
            with local(r(-6,6),(i-1.5)*15,14,r(-.041,.045)):slim_tool(i,'brunissoir',r(118,144))
    with independent_seed(1412):drape()
    with local(-864,-353,.346,-.514,0,-.018):micrometer(0)
    with local(-701,-80,.346,.58,0,-.018):micrometer(1)
    with local(-853,-213,0,-.21):caliper()
    rag(-733,-347,.46,86,87,34,'linen')
    rag(-503,-223,.27,81,82,33,'flax')

# Fine printing is wrapped around the actual tins as geometry. Nothing external.


# ---- Curved printing, tins and apothecary bottles
def print_wrap(label,rad,z,sz,m,sl=0,spread=1.0):
    d=bpy.data.curves.new('IRON_master','FONT')
    d.body=label
    d.align_x='CENTER';d.align_y='CENTER'
    d.size=sz;d.shear=sl;d.resolution_u=3;d.space_character=spread
    o=bpy.data.objects.new('IRON_sort',d)
    me=o.to_mesh()
    v=[]
    for pt in me.vertices:
        a=pt.co.x/rad
        v.append((rad*sin(a),-rad*cos(a),pt.co.y+z))
    add(v,[p.vertices[:] for p in me.polygons],m)
    o.to_mesh_clear()
    bpy.data.objects.remove(o)
    bpy.data.curves.remove(d)

def band(rad,z,h,angle,m,tilt=0,n=26):
    v=[];f=[]
    for i in range(n+1):
        t=(2*i/n-1)*angle
        u=tilt*t
        for dr,dz in ((-.3,-h/2),(0,-h/2),(0,h/2),(-.3,h/2)):
            v.append(((rad+dr)*sin(t),-(rad+dr)*cos(t),z+dz+u))
        if i:
            a=i*4
            for j in range(4):
                k=(j+1)%4
                f.append((a+j-4,a+j,a+k,a+k-4))
    f.extend([(0,1,2,3),(n*4+3,n*4+2,n*4+1,n*4)])
    add(v,f,m)

def halo(x,y,rad,z=0):
    v=[];f=[]
    for j in range(45):
        a=j*tau/45
        k=rad*(1+.018*cos(a*6)+.015*sin(a*7))+r(-.72,.69)
        for side in (0,1):
            t=k+side*(r(.49,1.3)+max(0,.93*cos(a*3)))
            v.append((x+t*sin(a),y+t*cos(a),z+.076+side*.07))
        i=j*2
        if j%13:f.append((i,i+1,(i+3)%90,(i+2)%90))
    add(v,f,'film')
    for j in range(8):
        a=r(0,tau); t=rad+r(1.2,6)
        cyl(x+t*sin(a),y+t*cos(a),z+.182,r(.36,1.49),r(.11,.36),'film',9)

def leak(H,R,neck,ix):
    # Oil is a thin stain. Fit tiny ribbons onto the turned glass shoulder,
    # bridging onto the paper at its lip. Number, direction and width vary.
    profile=[(H*.36,R+.4),(H*(.391+(.205 if ix!=1 else .185)),R+.41),
            (H*(.391+(.205 if ix!=1 else .185))+.3,R+.1),(H*.68,R+.1),
            (H*.72,R*.966+.1),(H*.75,R*.90+.1),(H*.77,R*.82+.1),
            (H*.79,neck+1.2),(H*.807,neck+.13),(.855*H,neck+.13)]
    def radius(z):
        for (a,b),(c,d) in zip(profile,profile[1:]):
            if a<=z<=c:return b+(z-a)/(c-a)*(d-b)
        return neck
    for k in range([3,2,4][ix]):
        a0=([.51,-.86,-.64][ix])+k*r(.092,.201)
        low=H*(r(.443,.561) if k==0 else r(.612,.792))
        w0=r(.34,1.08)
        phase=r(0,6)
        v=[];f=[]
        zs=sorted(set([low,H*.852]+[a for a,b in profile if low<a<H*.852]+[low+j*(H*.852-low)/39 for j in range(1,39)]))
        for j,z in enumerate(zs):
            rad=radius(z)
            u=(z-low)/(H*.852-low)
            w=w0*(.7+.18*cos(z*1.44)+.14*sin(z*2.65)+.43*u+.47*u**4)
            if j==0:w*=.23
            if j==1:w*=1.29
            t=a0+.013*sin(z*.278+phase)+.006*sin(z*1.05)+.016*cos(z*.165)
            for edge,dr in [(-1,0),(0,.12),(1,0)]:
                a=t+edge*w/rad
                v.append(((rad+dr)*sin(a),-(rad+dr)*cos(a),z))
            if j:
                i=j*3
                f.extend([(i-3,i-2,i+1,i),(i-2,i-1,i+2,i+1)])
        add(v,f,'dry oil')
        with local(0,0,0,a0):
            for j in range(12):
                z=r(low,low+.13*H)
                fleck(r(-1.7,1.7),-radius(z)-.04,z,r(.11,.61),r(.15,.85),'dry oil',False,7)

def torn_seal(R,H,cap,i):
    if i not in (0,2,3):return
    with local(0,0,0,-.56 if i==0 else .54):
        w=7.2 if i==3 else 9.2
        d=H*.136
        # Split seal: stub left on the lacquered cap.
        v=[];f=[]
        for j in range(12):
            x=w*(j/11-.5)
            for z,y in [(H-d+r(.16,1.56),-cap-.72),(H-1.43,-cap-.66),(H+.61,-cap+1.14),(H+.71,-cap+8.3)]:
                v.append((x,y+.33*(2*x/w)**2,z))
            if j:
                s=j*4
                f.extend((s-4+k,s+k,s+1+k,s-3+k) for k in range(3))
        add(v,f,'cream' if i!=3 else 'pink')
        for s in (-1,1):
            box(s*w*.359,-cap-.731,H-d*.48,.44,.19,d*.75,'bordeaux')
        for j,c in enumerate('S 4 6'.split()):
            text(c,0,-cap-.84,H-d*(.166+j*.271),min(4.8,d*.29),'bordeaux')
def bottle(i,x,y,R,H,a):
    group('flacon_'+str(i))
    with local(x,y,0,a):
        halo(.5,-1,R+.85)
        neck=R*(.43 if i!=2 else .57)
        m=['bottleamber','bottlegreen','bottlegreen','bottleamber'][i]
        body=[(0,R-4),(.8,R-1.6),(2,R-.65),(5,R),(H*.68,R),(H*.72,R*.966),(H*.75,R*.90),
         (H*.77,R*.82),(H*.79,neck+1.1),(H*.807,neck),(.855*H,neck),(.862*H,neck+1.5),
         (.9*H,neck+1.5),(.91*H,neck)]
        turn(0,0,0,body,m,64)
        rim(0,0,3.9,R-.58,.71,m,44)
        rim(0,0,.851*H,neck,1.16,'oil' if i!=3 else m,36)
        height=H*.136
        cap=['bakelite','tin','lacquer','biscuit'][i]
        cr=neck+2.7
        turn(0,0,H-height,[(0,cr-1),(.55,cr),(2.35,cr),(3,cr-.65),(4,cr-.65),
             (4.6,cr),(height-1.6,cr),(height-.47,cr-.54),(height,cr-2)],cap,40)
        knurl(0,0,H-height/2+1.5,cr,height-6,cap,36,0,6,.42)
        cyl(0,0,H+.06,cr-3,.45,cap,36,Z,.18)
        if i==1:
            turn(0,0,H,[(0,7),(3,7),(7,5),(18,5),(20,4),(21,2.8)],'bakelite',24)
        with independent_seed(72+i):
            if i!=3:leak(H,R,neck,i)
            torn_seal(R,H,cr,i)
        label=['cream','kraft','milk','sage'][i]
        accent=['bordeaux',INK,'petrol','bordeaux'][i]
        h=H*(.41 if i!=1 else .37)
        z=H*.391
        tilt=[.68,-.84,.24,-.28][i]
        band(R+.25,z,h,1.54,label,tilt,42)
        for side in (-1,1):
            band(R+.38,z+side*(h*.5-2.16),.72,1.48,accent,tilt,36)
            band(R+.4,z+side*(h*.5-3.8),.35,1.48,accent,tilt,36)
        if i in (0,2):
            band(R+.45,z+1.4,h*.28,1.54,accent,tilt,40)
            for side in (-1,1):
                band(R+.51,z+1.4+h*.117*side,.38,1.52,'cream',tilt,36)
        label=['HUILE','Nº 4','ESSENCE','VERNIS'][i]
        print_wrap(label,R+.68,z+1.55,R*.327,'milk' if i in (0,2) else accent,.1 if i==1 else 0,1.17)
        print_wrap(['EXTRA  FINE','ROUAGE','RECTIFIÉE','GOMME'][i],R+.65,z+.261*h,R*.151,accent)
        print_wrap(['HORLOGERIE','10 ml','INFLAMMABLE','incolore'][i],R+.66,z-.213*h,R*.164,INK,.13)
        if i in (0,2):print_wrap('•  50 cm³  •',R+.67,z-.324*h,3,accent)
        with independent_seed(2252+i):
            bottle_finish(i,m,R,H,neck,cr,h,z,tilt)

# Small lidded metal canisters. A mix of enamel, lithographed bands, raw tin and paper.
TIN_LABELS=('PÂTE','CIRE','HUILE','LAMES','RUBIS','VIS','CAL. 8','GRAISSE',
          'PIVOTS','LAITON','Nº 6','POLI','MICA','PIERRES','FEUTRE')
def tin(i,x,y,z,R,h,a):
    group('boite_'+str(i))
    with local(x,y,z,a):
        paint=('lacquer','petrol','indigo','tin','velvet','tin','tomato','indigo','biscuit',
             'petrol','brass','tomato','bottle','lacquer','tin')[i]
        metal=('tin','silver','tin','bronze','brass')[i%5]
        ink='milk' if i not in (3,5,8,10,14) else INK
        if i in (1,3,7,10) and not z:halo(.9,.61,R)
        turn(0,0,0,[(0,R-1.1),(.7,R),(2,R),(2.4,R-.62),(h-4,R-.62),(h-3,R-1)],paint,40)
        rim(0,0,1,R-.25,.78,metal,36)
        rim(0,0,h-4.1,R-.59,.46,metal,36)
        if i==3:
            cyl(0,0,h-2.92,R-1.3,.2,INK,32)
            rim(0,0,h-2.2,R-.9,.96,'silver',34)
            for j in range(6):
                with local(r(-7,7),r(-9,9),h-2+j*.38,r(-2,2)):
                    box(0,0,0,20,4,.52,'steel',.2)
        else:
            cap=paint if i%4 else metal
            turn(0,0,h, [(-4.55,R+.31),(-4,R+.72),(-1.42,R+.71),(-.49,R+.35),(0,R-.45),(0,R-2),(-.54,R-2.5)],cap,40)
            rim(0,0,h-4.1,R+.55,.41,metal,36)
            cyl(0,0,h-.42,R*.79,.39,('cream' if i%2 else paint),36,Z,.15)
            rim(0,0,h-.21,R*.712,.31,metal,32,5)
            text(TIN_LABELS[i],0,0,h-.12,min(.38*R,2.15*R/len(TIN_LABELS[i])),INK if i%2 else ink,True,.118)
            if R>=22:
                text('QUALITÉ',0,R*.31,h-.12,.115*R,INK if i%2 else ink,True)
                text('•  '+str(i+7)+'  •',0,-R*.305,h-.12,.136*R,INK if i%2 else ink,True)
        if h>16:
            label=INK if i%3==0 else ink
            if i%3==0:band(R-.28,h*.44,h*.55,pi,'cream',0,48)
            for s in (-1,1):band(R-.19,h*.44+s*(h*.216),.58,1.92,label,0,32)
            print_wrap(TIN_LABELS[i],R+.06,h*.44,min(R*.326,3.27*R/len(TIN_LABELS[i]),h*.413),label,.075 if i%2 else 0)
        else:band(R-.32,h*.411,1.7,pi,'brass',0,44)
        with independent_seed(61895+i):
            tin_wear(i,R,h,paint,metal)
def lid(x,y):
    group('couvercle')
    with local(x,y,0):
        turn(0,0,0,[(0,18),(1,19.8),(6,19.8),(6,19.13),(1.1,19.13),(.8,17.5)],'tin',38)
        rim(0,0,6,19.45,.52,'silver',36)
        cyl(0,0,1,17.32,.49,'kraft',32)
        halo(1,1,9.63,1.29)
def stock():
    # Front and elevated groups. Keep x 230 clear to silhouette the steam.
    for i,pars in enumerate([(-164,279,26,109,.16),(-217,298,19,79,.73),
                       (137,293,33,147,.03),(387,296,24,102,-.32)]):
        bottle(i,*pars)
    layout=[(-384,272,0,26,28,.13),(-307,287,0,24,22,.79),(-305,288,22,20,18,-.04),
            (74,265,0,19,23,.39),(-389,272,28,19,19,.78),(-335,425,140,32,27,.28),
            (-330,425,167,27,20,-.29),(301,278,0,29,27,-.31),(299,277,27,21,21,.08),
            (-40,274,0,24,31,.75),(232,313,0,24,16,.035),(-254,396,140,28,20,.92),
            (-215,449,140,25,17,-.28),(57,403,167,27,25,.21),(60,400,192,23,15,-.14)]
    assert len(layout)==TINS
    for i,pars in enumerate(layout):tin(i,*pars)
    lid(20,263)



# ---- Key rail and suspended ticket
def clock_key(i,x,y,z):
    group('clef remontage')
    # Hooks are scavenged too: brass nails and two steel wood screws
    metal=('key brass','nickel','gold','key brass','steel','nickel','brass','key brass','nickel')[i]
    if i!=7:
        cyl(x,y-9,z,1.65,18,'black',10,F)
        cyl(x,y-18,z,3.12,2.45,'steel' if i%4==0 else 'bronze',14,F,.6)
        screw(x,y-19,z,2.41,'tin' if i%4==0 else 'bronze')
    else:
        r(-pi,pi)
    if i==6:y+=3.61
    if i==7:y-=4.23
    if i in (3,5,8):
        winding_key(i,x,y,z,metal)
        return
    R=7.2+r(-1,1.7)
    H=(49,61,43,74,55,68,39,61,48)[i]+r(-2.8,2.8)
    with local(x,y-9,z-2.75,r(-.38,.38),0,r(-.044,.044)+(.048 if i==4 else 0)):
        if i in (2,5,7):
            rim(0,0,-R,R,1.58,metal,24,7,F)
            for sign in (-1,1):
                rim(sign*5,0,-R*2.4,4.61,1.81,metal,21,6,F)
            cyl(0,0,-R*3.2,4,4,metal,16,Z,.8)
        elif i in (0,4,8):
            # rounded diamond bow
            # Soft shoulders where the bow was forged around a mandrel.
            if i==4:
                path=[(10*sin(t)*(1+.16*cos(t*3)),0,10*cos(t)-10) for t in (j*tau/36 for j in range(37))]
            else:
                path=[(0,0,0),(5,0,-1),(10,0,-7),(10,0,-11),(4,0,-17),(0,0,-18),
                      (-4,0,-17),(-10,0,-11),(-10,0,-7),(-5,0,-1),(0,0,0)]
                path=[tuple(V(p).lerp(V(q),f)) for p,q in zip(path,path[1:]) for f in (.18,.82)]
                path.extend(path[:2])
            tube(path,2,metal,9)
            cyl(0,0,-11,1.96,17,metal,12,X)
            if i==4:
                cyl(0,0,-12,5.44,4.91,'key brass',24,F,.67)
                cyl(0,-2.65,-12,4.32,1.07,'wax',22,F,.49)
                text('3',0,-3.28,-12,6.8,'cream',False,.175)
        else:
            rim(0,0,-R,R,2.1,metal,24,8,F)
            rim(0,0,-R,R+2,.73,metal,24,6,F)
        end= -R*2.99 if i in (2,5,7) else (-17 if i in (0,4,8) else -R*2)
        turn(0,0,0,[(-H,3.65),(-H+1,4.27),(-H+4,4.27),(-H+5,3.25),(-H+10,3.24),
                 (-H+11,2.5),(end-5,2.5),(end-4,4.2),(end-2,4.2),(end,3),(end+.98,3.3)],metal,16)
        if i in (1,4,6):
            box(5.1,0,-H+6.2,8,2.3,10,metal,.61)
            for j in range(3):
                if i==6 and j==1:continue
                box(10,0,-H+2.5+j*3.4,2+j,2.25,1.83,metal,.38)
            box(6,-1.16,-H+6.15,.72,.25,8,'gold' if i==6 else 'silver',.1)
            for k in (3,7):cyl(3.27,-1.18,-H+k,.76,.3,'bronze',10,F)
        else:
            cyl(0,0,-H+6.3,4.31,11.4,metal,16,Z,.36)
            cyl(0,0,-H-.04,2.85,.26,INK,6)
        for j in range(2):rim(0,0,end-7-j*2,2.84,.56,'bronze' if i!=6 else 'steel',14,5)
        if i in (1,2,4,7):
            for k in (0,1):
                cyl(0,0,-H+2+2.1*k,4.39 if i in (2,7) else 4.33,.79,'nickel' if i%2 else 'key brass',16)
        if i==7:
            turn(0,0,-H+11,[(0,3),(1,4.71),(3,4.71),(4,3),(6,3),(7,4.5),
                (11,4.5),(12,3),(16,3),(17,3.6),(19,3.6),(21,2.5)],'blue',18)
            cyl(0,0,-H+20,4.65,1.34,'gold',20)
        if i in (1,4):
            cyl(0,0,end-16,2.77,8.3,'blue' if i==1 else 'brass',16,Z,.5)
def tag(x,y,z):
    # A loose key ticket, with a string through the brass eyelet. Origin on the peg.
    group('bon de sortie')
    with local(x,y,z):
        for side in (-1,1):
            tube([(0,0,2),(side*2,-1,1),(side*2,-2,-3),(side*1.65,-6,-13),(0,-8,-17)],
                 .57,'rope',6)
        with local(0,-9,-16,.07,-.088,.14):
            box(0,0,-19,21,.55,39,'kraft',.22)
            for i in (-1,1):
                box(i*8.89,-.312,-20,.44,.1,34,'bordeaux')
            box(0,-.31,-36,18,.1,.5,'bordeaux')
            cyl(0,-.4,-2,2.27,.33,'bronze',22,F,.11)
            rim(0,-.62,-2,1.93,.51,'brass',20,6,F)
            cyl(0,-.68,-2,1.28,.29,INK,14,F)
            for s,a,b in [('Réf.',-9,4.7),('258',-19,9.6),('6  /  10',-30,4.2)]:
                text(s,0,-.4,a,b,INK,False,.21)
def loose_ticket():
    x,y,z=195,353,172
    group('patere fixation')
    start=set(coll.objects)
    tag(x,y,z)
    group('patere')
    pieces=set(coll.objects)-start
    p=obj('ticket au courant air',None)
    p.location=(T@V((x,y,z)))*.001
    p.empty_display_size=.009
    for ob in pieces:
        ob.parent=p
        ob.location-=p.location
    for f in range(-3,126,3):
        k=math.exp(-((f-78)/20)**2)
        p.rotation_euler=(.045*sin(f*.219)+.023*cos(f*.35)+.043*k,
            .115+.051*sin(f*.192-.48)+k*.077*cos(f*.173),.088*sin(f*.154)+k*.21*cos(f*.19))
        p.keyframe_insert('rotation_euler',frame=f)
    p.animation_data.action.name='IRON_ticket'
    cyl(x,363,z,1.36,25,'black',12,F)
    screw(x,350,z,3,'brass')
def keys():
    group('coffre fermoir')
    for x in (144,389):
        box(x,372,187,23,3,28,'black',1.1)
        for s in (-1,1):
            for v in (-1,1):screw(x+s*8,370,187+v*9,1.61,'tin')
        cyl(x,368,188,3.6,24,'bronze',16,X,.6)
        box(x,366,181,9,3.6,20,'bronze',1)
        screw(x,364,176,2,'iron')
    box(268,373,172,284,6,15,'fume',1.4)
    for x in (134,244,403):screw(x,370,172,2.28,'steel')
    positions=[127,154,178,249,281,315,366,366,407]
    for i,x in enumerate(positions[:KEYS]):
        z=172+r(-1.11,.86)+[1,-2,1,2.3,-2.71,.5,-1.6,-1.6,2.4][i]
        if i==6:pair_z=z
        if i==7:z=pair_z
        with local(x,358,z,0,0,[.091,-.092,.067,-.118,.039,-.134,.19,-.126,.127][i]):
            clock_key(i,0,12,0)
    for x in (215,329):
        cyl(x,362,171.5,1.36,20,'tin',12,F)
        screw(x,352,171.5,2.35,'bronze')
    for i in range(3):
        with independent_seed(102+i):stock_tag(i)
    loose_ticket()
    with independent_seed(6356):keywear()
    with independent_seed(865):rail_details()
    with independent_seed(469):locker_token()


# ---- Brush pots and sleeves
def jar(i,x,y,z,R,H,n):
    group('godet '+str(i))
    glaze=('petrol','tin','biscuit')[i]
    with local(x,y,z,r(-.2,.34)):
        turn(0,0,0,[(0,R-3),(1,R-1),(3,R),(6,R),(8,R-.6),(H-12,R+.3),
            (H-5,R+1),(H-2,R+1.7),(H,R+1),(H,R-1),(H-2,R-2),(H-7,R-2.4),(5,R-3)],glaze,40)
        rim(0,0,H-1,R,.99,'bronze' if i==1 else 'tin',40,8)
        for h in (H-13,H-10,9):rim(0,0,h,R,.61,'brass' if i!=2 else 'indigo',36)
        cyl(0,0,H-20,R-2,1,INK,32)
        with independent_seed(425+i):paint_chips(R,H,i)
        for j in range(n):
            a=tau*j/n+i+r(-.182,.2)
            tilt=r(.085,.169) if i==0 and j==0 else r(.134,.299)
            with local(0,0,0,a):
                with local(.64*R,0,H,0,r(-.125,.133),tilt):
                    l=[61,88,97,45,74,86][(j+i)%6]+r(-7,8)
                    R0=r(2.68,4.94)
                    m=U.choice(['rose','boxwood','honey','bakelite','tomato','petrol'])
                    turn(0,0,0,[(-H*.72,2.84),(2,R0),(l*.72,R0*.9),(l-3,R0*.73),(l,R0)],m,16)
                    turn(0,0,l-6,[(0,R0),(1,R0+.41),(4,R0+.4),(5,R0),(15,R0+1)],'silver' if j%3 else 'brass',18)
                    for s in (l-3,l+1,l+7):cyl(0,0,s,R0+.75,.72,'tin',18)
                    with independent_seed(202+i*19+j):brush_heads(i,j,R0,l)
def brushes():
    jar(0,-488,227,0,30,81,5)
    jar(1,-104,427,167,31,82,5)
    jar(2,361,434,225.5,32,72,BRUSHES-10)
def sleeve(j,w,h,m=None):
    m=m or U.choice(['kraft','cream','milk','sage','pink'])
    box(0,0,0,w,.91,h,m,.26)
    box(0,-.49,h*.37,w-1.22,.31,h*.21,m)
    box(0,-.691,h*.276,w-1.8,.11,.55,'bronze')
    box(0,-.75,h*.409,w*.86,.1,.68,'bordeaux')
    if j%3==1:
        for x in (-w*.37,w*.37):box(x,-.9,h*.31,1.34,.36,2.7,'steel',.15)
    text('Nº '+str(11+j),0,-.798,h*.352,h*.11,INK,False,.14)
    text('FORETS' if j>=6 else ('ANCRES','FOURCHES','LEVÉES')[j%3],0,-.63,h*.118,h*.132,'bordeaux')
    if j in (0,2,9,14):
        with independent_seed(561+j):
            with local(-w*.31,-.94,h*.29,0,0,.126):
                box(0,0,0,2.37,.21,6.11,'greyboard')
                box(-.14,-.16,.04,.45,.28,5.12,'nickel')
                fleck(0,-.29,2.5,.67,.41,'rust')
            for t in range(11):
                fleck(r(-.44,.44)*w,-.72,h*.443+r(-1.12,1.18),r(.29,1.91),r(.09,.63),'kraft',False,6)
    text('Ø '+str(round(.18+j*.05,2)).replace('.',','),0,-.62,-h*.12,h*.13,INK,False,.11)
    box(0,-.562,-h*.35,w*.82,.14,.62,'bordeaux')
    for k in range(3):
        box(-w*.233+k*w*.23,-.56,-h*.235,w*.13,.13,.53,INK)
def drill_stock():
    group('tiroirs ouverts')
    # Front edge of each drawer in shop coordinates
    j=0
    for x,y,z,w,count in [(36,275,84,115,6),(-384.5,324,109.5,77,3),(-298,326,31.5,77,2),(373,348,36,89,3)]:
        if count>3:
            with independent_seed(1052):tray_vials(x,y,z)
        for k in range(count):
            long=count>3
            h=r(39,56) if long else r(27,42)
            dx=(-21 if long else 0)+r(-6,6)
            with local(x+dx,y+(15 if long else 12.44)+k*(4 if long else 1.61),z-9+h/2,r(-.035,.036),r(-.122,-.051) if long else -.021,r(-.169,.18)):
                sleeve(j,r(31,41) if long else r(24,35),h)
                j+=1
    group('chemises forets')
    with local(-21,409,167,.128):
        box(0,0,3,77,93,6,'fume',1.33)
        for s in (-1,1):
            box(s*36,0,20,5,92,36,'walnut',.94)
            box(0,s*44,15,72,5,25,'walnut',.94)
        box(0,-46.8,16,54,1.4,16,'bronze',.6)
        text('M È C H E S',0,-47.65,16,7,'milk')
        for k in range(6):
            with local(r(-2,2),-26+10*k,39+k*2.33,r(-.11,.102),r(-.34,-.19),r(-.096,.119)):
                sleeve(j,r(49,59),67+k*4.1)
                j+=1
    for k in range(SLEEVES-j):
        with local(-263+2*k,275+k*3,.79+1.17*k,-.37+.26*k,-pi/2):
            sleeve(j+k,29,47)

# Chips and scuffs are discontinuous patches, laid onto specific surfaces.


# ---- Wear, shavings and stickers
def fleck(x,y,z,w,h,m,flat=False,n=11):
    v=[]
    for k in range(n):
        t=tau*k/n
        a=x+cos(t)*w*r(.63,1.04)
        b=sin(t)*h*r(.52,1.21)
        v.append((a,y+b,z) if flat else (a,y,z+b))
    add(v,[list(range(n))],m)
def swarf_piece(x,y,z,R,a,laps,metal):
    # Cut ribbons have two broad faces and a narrow, brighter edge.
    with local(x,y,z,a):
        v=[];f=[]
        p=r(1.11,2.1)
        n=int(laps*15)
        for j in range(n+1):
            t=tau*j/15
            center=R*(.96+.086*cos(.66*t))
            for dx,dr in [(-.43,0),(-.43,.139),(.43,.139),(.43,0)]:
                v.append((j*p/15+dx,cos(t)*(center+dr),R*1.08+.23+sin(t)*(center+dr)))
            if j:
                q=j*4
                for i in range(4):
                    k=(i+1)%4
                    f.append((q+i-4,q+k-4,q+k,q+i))
        add(v,f,metal)
def shavings():
    group('copeaux')
    for i in range(SWARF):
        if i<11:
            x=r(-86,67);y=r(-76,-15);z=47
        elif i<18:
            x=r(175,201);y=r(-104,-87);z=41.5
        elif i<24:
            x=r(278,286);y=r(25,97);z=41.5
        else:
            x=r(330,363);y=r(-143,-112);z=0
        swarf_piece(x,y,z,r(.76,2.62),r(-pi,pi),r(1.3,5.7),U.choice(['brass','gold','silver','brass','blue']))
    for i in range(98):
        x=r(-115,115) if i%3 else r(194,281)
        y=r(-105,-74) if i%3 else r(15,113)
        z=47 if abs(x)<226 and -83<y<79 else 41.5
        with local(x,y,z+.19,r(0,tau)):
            box(0,0,0,r(.74,4.8),r(.37,1.12),.34,U.choice(['gold','steel','brass','iron']))
    for j in range(OXIDE_PATCHES):
        # defects along the rail, the screw ends and the grimy chip pan
        if j<9:
            x=r(-196,230);a=r(-.49,.21)
            with local(x,-26*cos(a),117+26*sin(a),0,-a):
                fleck(0,-.045,0,r(1.6,5.1),r(.66,2.1),'rust')
                for k in range(4):fleck(r(-4,3),-.08,r(-1,1),r(.11,1.2),r(.21,.62),'bronze')
        elif j<12:
            with local(268.55,0,117,pi/2):
                x,z=r(-11,11),r(-9,9)
                fleck(x,0,z,r(.6,1.57),r(.4,.9),'rust')
                for k in range(8):fleck(x+r(-2,2),-.062,z+r(-1,2),r(.16,.61),r(.15,.39),'bronze')
        else:
            fleck(r(-112,102),r(-66,21),47.061,r(1.8,6),r(.7,3.6),'rust',True)

def sticker(x,y,z,w,h,a,label,m='kraft'):
    # Peeling inventory sticker on the front of a cabinet.
    with local(x,y,z,0,0,a):
        v=[];f=[]
        n=10
        for j in range(n+1):
            t=j/n
            q=max(0,(t-.54)*2.174)
            for y1,z1 in [(0,-.5),(-.24,-.5),(-.24,.5),(0,.5)]:
                v.append(((t-.5)*w-q*q*1.9,y1-.11-q*q*(1.83+2.1*(.5-z1)),h*z1+.36*q))
            if j:
                s=j*4
                for i in range(4):
                    k=(i+1)%4
                    f.append((s+i-4,s+i,s+k,s+k-4))
        f.extend([(0,1,2,3),(n*4+3,n*4+2,n*4+1,n*4)])
        add(v,f,m)
        text(label,-w*.157,-.47,0,h*.66,'bordeaux',False,.12)
        box(-w*.186,-.416,-h*.356,w*.526,.1,.39,'bordeaux')
        box(-w*.186,-.416,h*.371,w*.526,.1,.39,'bordeaux')
def paste_ups():
    group('recolement')
    for p in [(-303,354.4,135,26,10,.064,'A 6','kraft'),(-129,327.4,162,29,11,-.18,'17','cream'),
          (162,376.26,96,24,11,.137,'3½','kraft'),(378,368.85,218,32,13,.224,'C 9','sage'),
          (-81,328.39,7,21,10,-.067,'53','kraft')]:
        sticker(*p)

# Local wear is intentionally seeded independently of prop placement.
def rubbed_edge(x,y,z,w,flat=False,n=12,m='wear',salt=1):
    rand=random.Random(int(x*63+y*185+z*37+salt))
    u=rand.uniform
    for k in range(n):
        t=u(-w*.456,w*.456)
        col=('old edge' if m=='wear' and k%3 else m) if k%4 else ('fume' if m=='wear' else 'rust')
        h=u(.111,.514)
        with local(x+t,y,z+(.12 if flat else u(-.52,.52)),u(-.062,.062) if flat else 0,0,0 if flat else u(-.06,.06)):
            fleck(0,0,0,u(.38,3.61),h,col,flat,7)
            if not flat:
                fleck(u(-3,3),-.027,u(-.61,.61),u(.13,1.3),u(.09,.45),col,False,6)


# ---- Drawer repairs
def face_scars(i,w,h,old):
    # Pin holes left behind when the pulls were exchanged
    if i in (2,4,6,7,9,11,13,14,15,17):
        offset=w*.382
        for sign in (-1,1):
            z=-7+(i%3)*1.25
            fleck(sign*offset,-.04,z,1.49,1.27,'wear')
            cyl(sign*offset,-.071,z,.88,.11,'peat',11,F)
    for z0 in (-h/2+1.73,h/2-1.77):
        rubbed_edge(0,-.055,z0,w,False,11 if old else 3)
    if i in (12,14,8,4,13,16):
        with independent_seed(i+86):drawer_detail(i,w,h)
    for k in range(6 if old else 2):
        with local(r(-.42,.42)*w,-.06,r(-.36,.36)*h,0,0,r(-.24,.24)):
            fleck(0,0,0,r(1.5,7),r(.088,.29),'wear',False,7)
    if old:
        for j in range(17):
            a=r(pi*.98,pi*2)
            R=r(6.4,11.1)
            x=1.7*R*cos(a)
            z=-8.6+R*.48*sin(a)
            with local(x,-.077,z,0,0,r(-.22,.22)):
                fleck(0,0,0,r(.46,3.4),r(.11,.46),U.choice(['honey','wear','rust','sapele']),False,8)
def pull(i):
    if i in (5,8,9,10,11,13,14,16):
        # Wire bail. Alternate salvage repair on the right hand top drawer.
        iron='tin' if i in (14,8) else ('bronze' if i<9 else 'black')
        x=14 if i>=9 else 12
        level=-12 if i>=9 else -11.5
        for j in (-1,1):
            cyl(j*x,-2.06,level,3.11,3.8,iron,16,F,.5)
            cyl(j*x,-4.6,level,2.24,1.72,'brass',12,F,.3)
            cyl(j*x,-5.63,level,1.47,1.51,'black',14,F,.28)
        tube([(-x,-4.6,level),(-x,-7.9,level-.73),(-x+.5,-9.3,level-1.6),(-x+1.8,-10.43,level-2.6),
              (-x+3,-11,level-3.4),(-x+5,-11.5,level-3.8),(x-5,-11.5,level-3.8),
              (x-3,-11,level-3.4),(x-1.8,-10.43,level-2.6),(x-.5,-9.3,level-1.6),
              (x,-7.9,level-.73),(x,-4.6,level)],1.46,iron,9)
        cyl(0,-11.52,level-3.8,2.21,x*1.32,'bronze' if i%2 else 'brass',18,X,.43)
        for t in (-.49,.49):rim(x*t,-11.52,level-3.8,2.23,.35,iron,14,5,X)
    else:
        metal='black' if i>=9 else 'bronze'
        z=-13.88 if i>=9 else -12.6
        turn(0,0,z,[(0,4.82),(1,4.92),(2,4.72),(2.8,3.51),(4,2.85),(7,2.7),
                 (8,4.8),(9,5.38),(11.7,5.58),(12.9,4.6),(13.7,3.5)],'biscuit' if i==12 else metal,28,F)
        rim(0,-10.61,z,5.43,.45,'bronze' if i==12 else 'brass',24,6,F)
        cyl(0,-13.7,z,3.02,.66,'brass' if i not in (6,17) else 'steel',18,F,.25)
        screw(0,-14.14,z,1.83,'iron' if i%2 else 'tin')
def brass_card(i,width,metal):
    tarnish='tin' if i in (3,6,9,14,17) else metal
    stock=U.choice(['kraft','cream','milk','cream','sage'])
    if i==12:stock='milk'
    if i==5:stock='pink'
    box(0,-.8,0,width+10,1.7,21,tarnish,.71)
    if i==5:
        box(0,-1.72,0,width-3,.28,15,'peat')
        for side in (-1,1):
            cyl(side*16,-1.89,0,1.66,.25,'honey',12,F)
            cyl(side*16,-2.01,0,1.23,.17,INK,10,F)
    else:
        if i in (7,12,16):stock={7:'sage',12:'cream',16:'pink'}[i]
        box(0,-1.72,0,width-3,.28,15,stock,.11)
    for d in (-1,1):
        x=d*(width/2+2)
        cyl(x,-1.72,0,1.94,.21,'black',16,F)
        if not (i in (4,11) and d==1):
            screw(x,-1.83,0,1.56,'black' if i%4 and i not in (5,12) else 'steel')
        box(0,-2.2,d*8.2,width+1,1.4,2,tarnish,.52)
        box(d*(width/2-1),-2.2,0,2.2,1.5,17,tarnish,.52)
        rubbed_edge(0,-2.955,d*8.26,width,False,5,'gold' if d>0 else 'bronze',i)
        for j in range(7):
            x=r(-.439,.44)*width
            fleck(x,-1.902,d*r(5.27,7.23),r(.21,1.8),r(.14,.76),'kraft' if j%2 else 'cream',False,7)
    if i in (7,10,11,13,14):
        # Inset on a couple of newly typed cards
        for d in (-1,1):
            box(0,-1.925,d*5.62,width-9,.11,.39,'bordeaux' if i!=10 else 'bronze')
    name=DRAWERS[i]
    capital=i in (1,4,6,8,9,10,13,14,17)
    if capital:name=name.upper()
    size=min(9.36 if capital else 10.81, 1.49*(width-6)/len(name))
    ink='blueink' if i in (5,6,12,15) else ('bordeaux' if i in (4,9) else INK)
    if i in (5,7,12,16,8):
        if i!=5:
            with independent_seed(685+i):
                with local(0,-1.978,-2.94,0,0,r(-.046,.041)):
                    hand_stamp(DRAWERS[i],width*.748, 'blueink' if i==12 else 'pen' if i==8 else INK)
        return
    o=text(name,r(-1,1),-1.981,r(-.33,.35),size,ink,False,.221 if i in (6,15) else 0)
    o.data.space_character=1.09 if capital else 1.01
    o.scale.x=.933 if capital else 1.0
    if i in (10,12,13):
        cyl(width*.406,-1.96,4.41,.92,.11,'bordeaux',12,F)



# ---- Machined details
def slotted_head(rad,m):
    # Raised halves of a properly slotted head. Keep the recessed blade seat dark.
    n=9 if rad<2.1 else 15
    cyl(0,0,.063*rad,rad,.221*rad,m,n*2)
    box(0,0,.184*rad,1.981*rad,.239*rad,.044*rad,'black')
    for sign in (0,pi):
        with local(0,0,0,sign):
            v=[];f=[]
            for R,z in ((1,.172),(1,.294),(.929,.397),(.82,.436)):
                dt=math.asin(.113/R)
                for k in range(n+1):
                    a=dt+(pi-2*dt)*k/n
                    v.append((rad*R*cos(a),rad*R*sin(a),rad*z))
            for j in range(3):
                for k in range(n+1):
                    s=j*(n+1)+k
                    t=j*(n+1)+(k+1)%(n+1)
                    f.append((s,t,t+n+1,s+n+1))
            f.append(list(range(3*(n+1),4*(n+1))))
            add(v,f,m)
def threaded_rod(x,y,z,rad,L,pitch,metal):
    cyl(x,y,z+L/2,rad-1.01,L,metal,32)
    v=[];f=[]
    for j in range(round(18*L/pitch)+1):
        t=tau*j/18
        for delta,dr in ((-.41,-1.16),(-.12,0),(.14,0),(.43,-1.16)):
            v.append((x+(rad+dr)*cos(t),y+(rad+dr)*sin(t),z+pitch*(j/18+delta)))
        if j:
            s=j*4
            f.extend((s-4+k,s+k,s+1+k,s-3+k) for k in range(3))
    add(v,f,metal)
def flex_thread(path):
    # Cloth-covered flex. Follow the cable without twisting the frame on bends.
    path=list(map(V,path))
    lengths=[0]
    for p,q in zip(path,path[1:]):lengths.append(lengths[-1]+(q-p).length)
    u=V((0,0,1))
    ix=0
    threads=[[],[]]
    for k in range(int(lengths[-1]/1.9)):
        s=k*1.9
        while ix<len(path)-2 and lengths[ix+1]<s:ix+=1
        t=(s-lengths[ix])/(lengths[ix+1]-lengths[ix])
        p=path[ix].lerp(path[ix+1],t)
        d=(path[min(ix+2,len(path)-1)]-path[max(ix-1,0)]).normalized()
        v=d.cross(u).normalized();u=v.cross(d)
        theta=tau*s/19
        for i in range(2):
            a=theta+i*pi
            threads[i].append(p+5.16*(u*cos(a)+v*sin(a)))
    for i,thread in enumerate(threads):tube(thread,.37,'parcel cord' if not i else 'suede',5)
def switch_details(x):
    with local(x,-75,55):
        label='220 V' if x>0 else '50 Hz'
        box(0,-30.2,.25,48,1.21,15,'bronze',.55)
        box(0,-30.86,.25,37,.39,12,'black',.17)
        text(label,0,-31.192,.55,8.46,'cream')
        for k in (-1,1):
            screw(k*21,-30.8,.25,1.62,'tin')
            box(37*k,0,-4.32,1.31,39,1.6,'black',.46)
            for yy in (-9,9):
                with local(k*37.27,yy,.75,k*pi/2):
                    screw(0,0,0,1.91,'bronze')
        with local(0,0,18):
            for a,s in ((0,'A'),(pi,'M')):
                with local(0,0,0,a):text(s,0,-20,0,6,'cream',True)
        rim(0,0,20.4,14.32,.67,'silver',32,6)
        cyl(0,0,21.99,10.6,2.2,'black',26,Z,.6)
        cyl(0,0,24.72,9.43,2.91,'iron',6,Z,.41)
        # A thumb-sized, moulded toggle boot.
        turn(6,11,39,[(-4,3.34),(-3,4.96),(0,5.81),(7,6.06),(10,5.65),(11.3,4.2),(12,2.93)],
            'tomato' if x>0 else 'bakelite',24,(6,11,14))
        cyl(6,11,39,5.61,1.49,'bronze',24,(6,11,14),.15)
        rubbed_edge(0,-30.09,-9,54,False,6,'bronze')
def grips():
    # Mechanical indexing marks on the press collar
    for j in range(18):
        with local(0,-35,0,j*tau/18):
            box(0,-18.16,184,.56,.37,3.6 if j%3==0 else 2,'gold')
    for x,y,z in ((0,54,151),(0,-35,150),(0,-56,26)):
        with local(x,y,z,pi/2 if y!=-56 else 0,pi/2):
            if y==-56:
                knurl(0,0,15,10,7,'bronze',31,.173,5,.37)
            else:
                knurl(0,0,43,11,9,'bronze',32,.184,5,.38)
                cyl(0,0,25,5.28,1.11,'iron',18)
                cyl(0,0,34,5.24,1.11,'iron',18)
                cyl(0,0,38,11.03,.51,'gold',28)
                cyl(0,0,48,11.03,.51,'gold',28)
    with local(0,0,0):
        for x in (-45,45):
            box(x,4,17.99,2,70,.26,'bronze',.09)
    # Pinstripe running over the casting. Interrupted wear on the lower skirt.
    v=[]
    for i in range(4):
        for k in range(6):
            a=i*pi/2+k*pi/10
            v.append(((46 if cos(a)>1e-5 else -46 if cos(a)<-1e-5 else (46 if i in (0,3) else -46))+6*cos(a),
                     13+(57 if sin(a)>1e-5 else -57 if sin(a)<-1e-5 else (57 if i in (0,1) else -57))+6*sin(a),13.39))
    tube(v+[v[0]],.667,'brass',6)
    rubbed_edge(0,-54.51,8,97,False,15,'tin')
def brush_fan(R,L,hair,i,j):
    # Domed tufts made from tapered fibres at three lengths, with a darker core.
    details=72 if i==0 else 24
    tip=[.8,.21,.32,.59,.33][j]
    tint='rope' if hair in ('linen','suede') else 'fume'
    turn(0,0,0,[(0,R+.46),(L*.24,R+.87),(L*.65,R*.88),(L*.89,R*tip*.8),
        (L*.95,R*tip*.51),(L,.12)],hair,21)
    for k in range(details):
        a=tau*(k*.6180339)
        reach=r(.84,1.09) if k%4 else r(.67,1.15)
        core=reach*R
        toe=(R+1)*reach
        end=(R*tip+.66)*r(.47,1.24) if k%6 else R*1.34
        length=L*(r(.75,1.03) if k%5 else r(.71,1.11))
        w=r(.105,.226)
        xx,yy=cos(a),sin(a)
        delta=r(-.88,.75)
        v=[]
        for rad,h,d,t in [(core,0,0,1),(toe,L*.35,.18,.95),((end+toe)*.56,L*.645,.54,.8),(end,length,1,.21)]:
            for q in range(4):
                v.append((rad*xx+delta*d+t*w*cos(q*pi/2),
                        rad*yy+d*(i-.27)+t*w*sin(q*pi/2),h))
        fs=[]
        for q in range(3):
            for a in range(4):
                k0=q*4+a
                k1=q*4+(a+1)%4
                fs.append((k0,k1,k1+4,k0+4))
        add(v,fs,U.choice([hair,hair,tint,hair,'kraft' if hair!='linen' else 'cream']))
def paint_chips(R,H,i):
    if i==0:
        for j in range(52):
            a=r(-.6,1.52)
            h=U.choice([r(5,8),r(49,64),r(74,79)])
            rad=R+.33+.62*max(0,(h-H+12)/6) if h>=H-12 else R-.44+.71*h/(H-12)
            with local(0,0,h,a,0,r(-.7,.7)):
                fleck(0,-rad-.28,0,r(.37,2.08),r(.19,.84),U.choice(['tin','bronze','black','biscuit']))
        with local(0,0,0,.79):
            band(R+.75,H*.42,28,.64,'cream',-.8,22)
            band(R+.96,H*.42,23,.575,'petrol',-.8,20)
            print_wrap('SOIES',R+1.27,H*.46,8.96,'cream',.12,1.07)
            print_wrap('Nº  3',R+1.27,H*.338,5.1,'milk')
        for j in range(4):
            h=H-18-j*1.77
            rim(0,0,h,R+.38+j*.17,.84,'rope' if j!=1 else 'kraft',40,6)
        with local(0,0,H-20,1.4):
            cyl(0,-R-1,0,2.81,4,'rope',16,X,.81)
            for s in (-1,1):
                tube([(0,-R-1,0),(s*4,-R-1.71,-3),(s*8,-R-1.83,-12),(s*7,-R-1,-19)],.72,'rope' if s<0 else 'kraft',6)
    elif i==1:
        for h in (15,18,22,28,32,50,53):rim(0,0,h,R+.04,.71,'tin',38,6)
    else:
        band(R+.47,H*.42,7,pi,'indigo',0,44)
        band(R+.77,H*.42,3,pi,'biscuit',0,44)
def brush_heads(i,j,R0,l):
    if j in (1,4) and i!=2:
        turn(0,0,l+9,[(0,R0),(.9,2),(15,1.8),(21,.96),(24,.12)],'steel',16)
        for s in range(7):
            cyl(0,0,l+12+s*1.57,2.13,.73,'iron',14)
    else:
        hair=[['linen','rope','fume','suede','linen'],['rope','kraft','suede','linen','fume'],
              ['suede','linen','rope','fume']][i][j]
        with local(0,0,l+8):brush_fan(R0,r(13,27),hair,i,j)
    for h in (l-14,l-11.7):
        cyl(0,0,h,R0*.92,.96,'gold' if j%2 else 'black',18)
    if j in (0,3):
        cyl(0,0,l*.46,R0,7,'biscuit' if i==0 else 'lacquer',16)



# ---- Case inserts and folded linen
def slip_in_case():
    with local(-14,62,2.1,-.097):
        box(0,0,0,128,72,1.46,'kraft',.36)
        box(3,1,1.1,124,70,.76,'cream',.27)
        text('LIMES   •   AIGUILLES',3,25,1.56,8.5,'bordeaux',True,.1)
        for j in range(8):
            box(3,18-j*6.5,1.54,115,.33,.1,'bronze')
        for x in (-53,-42,0,30,59):box(x,-5,1.54,.34,46,.1,'bronze')
        for j in range(6):
            y=15-j*6.5
            text(str(j+1),-47,y,1.63,4.7,INK,True)
            text(('carrée','demi-ronde','plate','ronde','barrette','ovale')[j],-20,y,1.63,5.2,INK,True,.17)
            box(15,y,1.61,r(19,24),1.1,.21,'blue')
            text(str(140+j*6)+' mm',44,y,1.63,4.7,INK,True)
        cyl(42,25,1.83,6,.43,'bordeaux',20)
        text('9',42,25,2.11,8.21,'cream',True)
        # Bent document clip
        tube([(-66,17,1.96),(-42,17,2.14),(-40,16,2.14),(-39,14,2.14),
             (-40,11,2.14),(-42,10,2.14),(-69,10,1.16),(-72,12,.8),(-72,16,.78),(-69,18,.78),(-48,18,.78)],
             .77,'silver',6)
def velvet_lining():
    # Brass floral cartouche and a spare graver strapped into the lid
    text('B U R I N S',0,79,1.47,11,'cream',True,.124)
    text('Acier  fin',0,65,1.51,6,'gold',True,.29)
    for s in (-1,1):
        rod((s*43,78,1.48),(s*69,78,1.48),.53,'brass',6)
        for v in (-1,1):
            tube([(s*(59+12*cos(t*pi/16)+.36*t),78+v*(1+5*sin(t*pi/16)),1.48) for t in range(17)],.49,'brass',6)
        with local(s*49,35,1.2):
            tube([(0,-14,0),(0,-7,3),(0,0,7.5),(0,7,3),(0,14,0)],2.95,'suede',8)
            for y in (-13,13):screw(0,y,3,2.1,'brass',True)
    cyl(5,35,4.5,3.59,129,'steel',12,X,.54)
    turn(-57,35,4.5,[(-17,.22),(-4,3.75),(0,3.34)],'silver',5,X)
    cyl(47,35,4.5,3.63,13,'gold',12,X,.58)
    for k in range(5):
        cyl(-35+8*k,35,4.5,3.71,1.2,'iron',12,X)
    for x in (-79,79):
        for y in (16,100):
            for i in range(5):
                a=i*tau/5
                cyl(x+3.51*cos(a),y+3.51*sin(a),1.59,1.78,.55,'bronze',9)
            screw(x,y,1.68,2,'brass',True)

def drape():
    group('torchon du brunisseur')
    # A hem follows the cloth over the upper roll, with two rows of dyed yarn.
    with local(-555,-356,0,.227):
        nx=38;ny=52
        def fall(i,j):
            u=i/nx;v=j/ny
            x=43+(u-.5)*67+v*7+1.13*sin(16*u+14*v)
            f=2.71*cos(15*u+.74*sin(5*v))+1.43*sin(27*u+11*v)+1.54*sin(13*u+14*v)
            sag=2*abs(u-.5)+2.41*cos(9*u)
            if v<.34:
                t=v/.34
                y=15+15*t+f
                z=35+54*t+(1-t)*(5*cos(u*10)+13*(u-.5))
            elif v<.64:
                t=(v-.34)*pi/.3
                y=44.8-14.8*cos(t)+f
                z=89+(.78+sag)*sin(t)
            else:
                t=(v-.64)/.36
                y=59.6+5*t+f
                z=89-62*t+t*sag
            return (x,y,z)
        v=[fall(i,j) for i in range(nx+1) for j in range(ny+1)]
        f=[(i*(ny+1)+j,(i+1)*(ny+1)+j,(i+1)*(ny+1)+j+1,i*(ny+1)+j+1)
            for i in range(nx) for j in range(ny)]
        add(v,f,'linen')
        for i in (0,3,5,6,35,38):
            tube([fall(i,j) for j in range(ny+1)],.87 if i not in (3,35) else .47,'linen' if i in (0,38) else 'bordeaux',5)
        for j in (0,ny):
            tube([fall(i,j) for i in range(nx+1)],.89,'linen',6)
            for i in range(nx+1):
                x,y,z=fall(i,j)
                tube([(x,y,z),(x+.5,y-.36,z-2),(x+r(-2,2),y+r(-2,1),z-r(2,6))],.33,'linen',5)

def case_corners(w,d):
    for s in (-1,1):
        with local(s*w/2,0,0,s*pi/2):
            box(0,0,9,d*.465,1.1,14,'bronze',.47)
            for x in (-1,1):screw(d*.174*x,-.62,9,1.7,'brass')
    for y in (-d/2,d/2):
        rubbed_edge(0,y-.19,12.64,w,False,14)
    # Toggle and latch on the front
    rim(0,-d/2-5,11,5.5,1,'brass',18,6,F)
    cyl(0,-d/2-5.2,15,1.81,15,'tin',14,X)
    box(0,-d/2-6,6.3,6,3.34,4.71,'brass',.47)



# ---- Wire, winding keys and shelf details
def winding_spool(i,x,y,R,H):
    """Wire coiled tightly on a boxwood bobbin. A few turns have escaped."""
    group('canette de fil')
    with local(x,y,41.5,r(-.7,.82)):
        wood=['honey','boxwood','walnut'][i]
        wire=['copper','iron','gold'][i]
        tone=['bronze','steel','brass'][i]
        paint=['cream','sage','bordeaux'][i]
        ink=['bordeaux',INK,'cream'][i]
        bore=R*.196
        turn(0,0,0,[(0,R-1.41),(.84,R),(4.11,R),(5,R-1.13),(5,R*.49),
               (H-5,R*.49),(H-5,R-1),(H-3.88,R),(H-.69,R),(H,R-.86),
               (H,bore+.69),(H-.7,bore),(.34,bore),(0,bore+.29)],wood,36,Z,True)
        rim(0,0,3,R,.54,tone,32,5)
        rim(0,0,H-2,R,.52,tone,32,5)
        cyl(0,0,H-13,bore,.71,'peat',20)
        turn(0,0,H,[(0,.86*R),(.29,.86*R),(.29,.29*R),(0,.29*R)],paint,38,Z,True)
        rim(0,0,H+.3,R*.78,.36,ink,36,5)
        text(['CUIVRE','ACIER','0,25'][i],0,R*.491,H+.37,.244*R,ink,True)
        text('•  '+str(i+5)+'  •',0,-R*.52,H+.37,.223*R,ink,True)
        nom=R*[.746,.67,.86][i]
        # broad dark grooves under individual burnished turns
        turn(0,0,5,[(0,nom),(5,nom-.8),(.6*H,nom-1),(H-16,nom+.7),(H-10,nom+1)],tone,32)
        rad=.69 if i==1 else .58
        prof=[]
        for j in range(int((H-10)/(rad*2))):
            z=5+rad*(j*2+1)
            radius=nom+.79+r(-.27,.39)+1.19*cos(z/H*tau)
            for dz,dr in ((-.98,-.46),(-.21,0),(.97,-.46)):
                prof.append((z+dz*rad,radius+dr))
        turn(0,0,0,prof,wire,24)
        for j in range(3):
            a=r(-pi,pi);h=r(.27,.61)*H
            tube([((nom+2.7)*cos(t*tau/33+a),(nom+2.7)*sin(t*tau/33+a),
                   h+4.88*cos(t*tau/33)+t*.133) for t in range(36)],.42,wire,5)
        for j in range(10):
            a=r(-pi,pi)
            with local(0,0,H,a):fleck(0,-R+1.54,.06,r(.4,1.55),r(.14,.49),'old edge',True)
def wire_cluster():
    winding_spool(0,257,173,25,57)
    winding_spool(1,255,229,21,73)
    winding_spool(2,205,175,18,41)
    # Loops settle under their own weight on the lathe bed
    group('fil de cuivre')
    pts=[(263,153,71),(269,155,74),(275,161,75),(281,177,67),(287,177,55),
         (288,161,46),(284,143,42.2),(278,130,42.2),(261,138,42.2),(252,138,42.2)]
    for j in range(62):
        a=tau*j/27
        pts.append((243+22*sin(pi+a)+j*.19,148+10*cos(pi+a)-.044*j,42.14+.028*j))
    tube(pts,.51,'copper',7)

def wing(s,metal,radius,offset):
    # Broad, stamped winding-key ears with punched openings on both sides.
    with local(s*offset,0,-20):
        v=[];f=[]
        steps=30
        for y,rr in ((-1.86,radius*.41),(-1.85,radius-.47),(-1.33,radius),(1.4,radius),(1.81,radius-.36),(1.81,radius*.41),(1.42,radius*.37),(-1.44,radius*.37)):
            for j in range(steps):
                a=tau*j/steps
                d=(.65+.35*rr/radius)*rr
                corner=max(0,(rr/radius-.45))*.201
                v.append((d*cos(a)*(1+corner*cos(4*a+.61)),y,d*sin(a)*1.08))
        for side in range(8):
            for j in range(steps):
                k=(j+1)%steps
                q=side*steps;t=(side+1)%8*steps
                f.append((q+j,t+j,t+k,q+k))
        add(v,f,metal)
        rim(0,-1.85,0,radius*.485,.42,'bronze',24,6,F)

def winding_key(i,x,y,z,metal):
    length={3:72,5:66,8:48}[i]
    with local(x,y-10,z-1.4,(-.18,.21,-.34)[(3,5,8).index(i)],0,.027):
        rim(0,0,-5.7,5.77,1.43,'tin' if i==3 else metal,28,7,F)
        for sign in (-1,1):
            wing(sign,metal,9.31 if i==5 else (8.3 if i==3 else 7.1),7.53 if i==5 else 6.12)
        box(0,0,-18,8,4.33,13,metal,1.16)
        cyl(0,-2.33,-19,3.72,.97,'blue' if i==5 else 'bronze',20,F,.36)
        if i!=8:
            for s in (-1,1):
                for j in (-1,0,1):
                    cyl(7.1*s+j*1.9,-1.89,-13.81+.19*j, .57 if j else .84,.23,'bronze',8,F)
                with independent_seed(i+s*26):
                    for j in range(13):
                        fleck(7.1*s+r(-3,3),-1.92,-26+r(-.3,.9),r(.25,.92),r(.12,.66),
                              U.choice(['bronze','verdegris','tin','brass']),False,6)
        text(str(i+1),0,-3.1,-19,4.74,'cream')
        turn(0,0,0,[(-length,4.28),(-length+1,4.87),(-length+6,4.87),(-length+7,4.13),
            (-length+9,4.13),(-length+10,4.72),(-length+12,4.72),(-length+13,3.89),
            (-28,3.89),(-27,5.1),(-25,5.1),(-24,3.39),(-21,3.39)],metal,24)
        cyl(0,0,-length-.05,3.51,.26,INK,4)
        for j in range(2):
            rim(0,0,-length+3+j*2,4.87,.26,'silver' if i==8 else 'bronze',18,6)
        cyl(0,0,-32,4.07,2,'tin',20)
        if i==3:
            cyl(0,0,-48,4.23,11,'iron',20)
            knurl(0,0,-48,4.21,9,'steel',19,.52,5,.201)
def keywear():
    group('repères dans le bois')
    for x in (123,153,175,257,280,314,347,369,407):
        for k in range(9):
            with local(x+r(-6,6),376.39,r(92,139),0,0,r(-1,.8)):
                fleck(0,0,0,r(.23,4),r(.12,.37),U.choice(['old edge','fume','walnut','sapele']),False,7)
    for x in (210,225,337,393):
        fleck(x,369.97,171.51,1.86,2.03,'old edge')
        cyl(x,369.86,171.4,1.33,.41,INK,12,F)
    for z in (76,184,192,211):
        rubbed_edge(269,372.948,z,302,False,15,'honey')
    for x in (115,420):
        for z in (86,154,203):
            screw(x,372.88,z,1.8,'black')
    # Fine knife marks around two keyholes, a pencil note above a replacement
    for x,z in ((316,156),(124,139)):
        for i in range(5):
            with local(x+r(-9,9),376.43,z+r(-6,6),0,0,r(-1,1)):
                fleck(0,0,0,r(2,5),r(.09,.26),'honey',False,6)
    with local(303,376.44,202,0,0,-.097):
        text('4  /  5     –     2,8',0,0,0,5.91,'bronze',False,.28)

def pin_vice():
    group('porte foret')
    with local(-79,349,173.442,-.074,0,.014):
        turn(0,0,0,[(-62,4.25),(-61,5.22),(-56,6.72),(-39,6.72),(-34,4),
                      (17,3.84),(19,5.66),(34,5.66),(42,3.4),(46,2.5)],'steel',24,X)
        for x,d,m,R in ((-48,13,'tin',6.73),(26,12,'bronze',5.7)):
            with local(x,0,0,pi/2,pi/2):
                knurl(0,0,0,R,d,m,31,.47,5,.324)
                knurl(0,0,0,R,d,m,31,-.47,5,.32)
                for s in (-1,1):
                    cyl(0,0,(d*.5+1)*s,R+.17,1.49,'brass',24,Z,.32)
        cyl(-6,0,0,4.15,33,'black',20,X,.41)
        for x in (-29,-26,12,15):cyl(x,0,0,4.11,1.14,'brass',20,X)
        cyl(57,0,0,.86,25,'silver',10,X)
        tube([(55+12*j/33,.72*sin(tau*j/6),.72*cos(tau*j/6)) for j in range(34)],.31,'iron',5)

def calibration_sheet():
    # A dog-eared duplicate from the stock book on the top ledge.
    group('bordereau')
    with local(48,344,167.32,.091):
        box(0,0,0,88,39,.63,'kraft',.18)
        with local(1,-1,.58,.05):
            box(0,0,0,84,38,.53,'cream',.21)
            text('Pièces détachées',-13,13,.32,5.4,'blueink',True,.11)
            text('B. 209',27,13,.32,5.1,'bordeaux',True)
            for j in range(5):
                box(0,8-5.5*j,.309,79,.19,.069,'bronze')
            for x in (-39,-29,4,23,39):box(x,-3,.31,.19,22,.071,'bronze')
            for i,word in enumerate(('R. centre','Ancre','Spiral','R. min.')):
                text(word,-11,5.4-i*5.5,.36,4.24,INK,True,.18)
                text(str(i+1),-34,5.4-i*5.5,.36,4.45,INK,True)
                text(str(37-i*4),14,5.4-i*5.5,.36,4.34,INK,True,.29)
            with local(27,-5,.45,.238):
                rim(0,0,0,8.3,.259,'bordeaux',23,4)
                text('PAYÉ',0,0,.23,4.85,'bordeaux',True)
        # Two loose replacement pivots on the chit
        for y,a in ((-4,.32),(-9,.105)):
            with local(-25,y,1.94,a):
                turn(0,0,0,[(-10,.45),(-5,.58),(-4,1.21),(3,1.21),(3.55,.57),(8,.36)],'steel',10,X)
                cyl(1,0,0,1.36,1.4,'brass',12,X,.21)

def book_stack():
    group('catalogues')
    def book(w,d,h,m,idx):
        box(0,0,h*.5,w-3,d-3,h-2,'kraft' if idx else 'cream',1)
        for j in range(8):
            box(r(-.71,.71),r(-.71,.71),1.72+j*(h-3.36)/7,w-3,d-2,.51,
                        U.choice(['cream','kraft','milk','linen']),.17)
        for z in (1,h-1):box(0,0,z,w,d,2,m,.71)
        box(-w/2+2,0,h*.5,7,d,h,m,2.7)
        for y in (-d*.433,-d*.366,d*.36,d*.428):
            box(-w/2+1.4,y,h*.5,7.45,1.81,h+.14,'bronze',.86)
        for z in (-1,1):
            box(w/2-6,z*(d/2-4),h*.5,12,8,h+.11,m,.98)
        if idx:
            for j in range(2):
                for s in (-1,1):
                    box(s*(w*.5-11-2*j),0,h+.16,.63,d-17-4*j,.26,'brass')
                    box(0,s*(d*.5-9-2*j),h+.15,w-22-4*j,.66,.26,'brass')
            text('FOURNITURES',0,14,h+.37,9,'gold',True)
            text('1958',0,-7,h+.36,7.43,'gold',True,.19)
            for a in range(4):
                rim(-21+a*14,-22,h+.16,3.7,.39,'bronze',16,5)
        else:
            box(26,-d*.5-5,h*.67,23,18,.71,'pink',.19)
            text('1954',26,-d*.5-8,h*.67+.42,5,'bordeaux',True)
    with local(194,431,225.5,.072):
        book(147,102,17,'fume',0)
        with local(8,2,17,-.171):book(142,94,13,'lacquer',1)
def loose_shims():
    # A small group of washers by the open blade tin, a couple of bent pins,
    # a folded paper packet of copper shims beside the varnish.
    group('joints plats')
    for x,y,R in [(51,256,3.3),(46,268,2.12),(54,246,2.82),(46,253,1.87),
                 (19,268,3.58),(14,263,2.71),(31,259,2.06),(18,255,1.66),(15,271,1.39)]:
        h=1.61 if x<40 else .19
        turn(x,y,h,[(0,R),(.63,R),(.69,R-.14),(.69,R*.49),(0,R*.49)],
            U.choice(['brass','steel','iron','tin']),16,Z,True)
    for x,y,a in [(-10,254,.88),(338,264,1.85)]:
        with local(x,y,1.08,a):
            cyl(0,0,0,.663,18,'silver',9,X)
            cyl(8,0,0,1.08,3,'blue',10,X)
            tube([(-9,0,0),(-10,-1,0),(-11,-4,.31),(-9,-7,.41)],.535,'brass',6)
    with local(353,268,.53,.23):
        box(0,0,0,21,38,1,'kraft',.46)
        for i in range(4):
            with local(r(-3,3),r(-7,7),.74+i*.43,r(-.25,.24)):
                box(0,0,0,11,19,.46,'copper' if i%2 else 'brass',.12)
                cyl(0,7,.23,1.46,.067,'bronze',12)
        box(0,0,2.67,22,8,.56,'cream',.24)
        text('0,10',0,0,3.039,5.27,'blueink',True,.25)
def shelf_extras():
    pin_vice()
    calibration_sheet()
    book_stack()
    loose_shims()

def spare_dies():
    group('tas de rechange')
    for j,(x,y,R,h) in enumerate([(-703,-152,13,11),(-668,-147,15,15),(-633,-136,10.4,12)]):
        with local(x,y,0,r(-.553,.329)):
            turn(0,0,0,[(0,R-.59),(.51,R),(3,R),(3.63,R-1.2),(h-2.5,R-1.2),(h-1.71,R-.45),
                (h-.4,R-.45),(h,R-1)],'iron',26)
            rim(0,0,3.27,R-.66,.48,'bronze',21,5)
            if j<2:pad(0,0,h+.5,R-1.3)
            cyl(0,0,h+1.03 if j<2 else h,R*.32,.67,'iron',18,Z,.28)
            cyl(0,0,h+1.39 if j<2 else h+.39,R*.22,.23,INK,14)
            if j!=1:knurl(0,0,h*.55,R-1.22,h*.39,'steel',24,.11,5,.37)
            text(str(j+3),0,-R*.779,h+1.35 if j<2 else h+.14,3.64,INK,True)
    # A single pin punch waiting by the staking frame
    with local(-526,-290,4.26,.073):
        turn(0,0,0,[(-27,2.1),(-22,2.4),(-21,4.24),(20,4.24),(21,3.8),(26,1.45),(31,.65)],'steel',18,X)
        for x in (-17,-14,14):cyl(x,0,0,4.26,1,'bronze',16,X)

def crossfeed():
    group('avance')
    # Exposed lengths of the fine-pitch feed screw between bearing blocks.
    for x,w in ((-149,163),(40,90),(-202,33),(152,49)):
        with local(x,-46,109,0,0,pi/2):
            threaded_rod(0,0,0,7.52,w,3.32,'steel')
    cyl(-241,-46,109,11,13,'iron',24,X,.71)
    cyl(-248,-46,109,8,7,'steel',6,X,.68)
    # Gear selector and its rubbed enamel markings
    box(-168,-43,121,53,24,36,'japan',4.1)
    box(-168,-55,123,43,3,23,'bronze',1.2)
    box(-168,-56.66,123,39,.85,19,'black',.39)
    for j in range(11):
        a=pi*(j/10-.5)
        with local(-168,-57.2,119,0,0,a):
            box(0,0,10,.55,.61,3.1 if j%5 else 5.1,'cream')
    cyl(-168,-59.5,118,5.7,8,'tin',20,F,.7)
    rod((-168,-62,118),(-179,-83,135),2.22,'silver',10)
    cyl(-180,-84,136,5.1,12,'bakelite',18,(-11,-21,17),2.6)
    for x in (-185,-151):
        screw(x,-57.19,123,1.45,'brass')
    # Measure along the shiny bed rail. Wear is strongest at the tool rest.
    box(4,-19.71,138,141,1.02,8.1,'tin',.36)
    for i in range(67):
        box(-62+i*2,-20.29,138.76,.52,.26,2.9 if i%5 else 5.2,INK)
    for x in (-63,71):screw(x,-20.28,136,1.41,'bronze')
    # A pair of period oil cups on the slide and leadscrew bracket
    for x,y,z in ((114,-23,159.5),(215,-34,131.12)):
        turn(x,y,z,[(-1,4.71),(1,5.08),(2,3.79),(6,3.79),(6.8,5.11),(10,5.11),(11,4.17)],'brass',16)
        cyl(x,y,11+z,3.12,1.81,'tomato',14,Z,.6)
    # Remnants of lining on the green enamel
    for x in (-204,-78,158):
        if x<0:
            box(x,-27.65,196.5,26,1.8,1.66,'brass',.54)
        else:
            for t in (-.64,-.54):
                rod((123,30*cos(t+pi),211+30*sin(t+pi)),(205,30*cos(t+pi),211+30*sin(t+pi)),.49,'gold',6)
    box(164,-33,168,63,1.35,9.16,'iron',.43)
    for j in range(9):
        box(141+j*5.71,-33.77,168,.5,.49,4.12 if j%4==0 else 2.23,'tin')
    for x in (136,192):screw(x,-33.72,168,1.57,'tin')
    # Cast flanges, drain lip and a few patches of exposed mahogany
    for x in (-142,158):
        box(x,-51,58,42,16,16,'japan',2.44)
        box(x,-60,58,33,2.4,9,'bronze',.71)
        for j in (-1,1):screw(x+12*j,-61.35,58,1.83,'brass')
    for y,z in ((-116.14,13),(-116.1,27),(-113.16,37)):
        rubbed_edge(0,y,z,557,False,46)
    with local(298,73,0,pi/2):
        for h in (4,31):rubbed_edge(0,-.07,h,352,False,29)
        for d in (-1,1):
            box(d*153,0,19,14,1.44,24,'bronze',.6)
            for h in (12,25):screw(d*153,-.75,h,1.93,'tin')

def bench_traces():
    # Dust catches around the feet. Sharper, glinting chips near the spindle
    # and dull rouge on the polishing side. Scatter is local to each job.
    group('limaille et fibres')
    for x,y,dx,dy,n,palette in [
        (-494,23,34,12,28,('brass','iron','copper','silver')),
        (-481,185,27,7,16,('bronze','tin','old edge')),
        (-657,-159,37,9,19,('steel','iron','blue')),
        (-968,-258,36,15,22,('iron','silver','black')),
        (-917,-290,16,13,12,('brass','rust','tin')),
        (-219,270,24,15,22,('fume','oil','old edge')),
        (-98,299,35,17,24,('bronze','steel','old edge')),
        (184,287,9,34,23,('oil','pitch','iron')),
        (331,314,21,17,19,('copper','bronze','iron'))]:
        for i in range(n):
            with local(x+r(-dx,dx),y+r(-dy,dy),0,r(0,tau)):
                size=.41+r(0,1)**2*1.66
                m=U.choice(palette)
                if i%5:
                    box(0,0,.19,size,r(.22,.67),.37,m)
                else:
                    fleck(0,0,.049,size*.62,r(.25,.69),m,True,7)
        for i in range(3):
            dx0=r(-dx*.56,dx*.56)
            dy0=r(-dy*.56,dy*.56)
            tube([(x+dx0+k,y+dy0+1.27*sin(k*.32+i)+.25*k,.24+.27*abs(sin(k*.68)))
                for k in range(9)],r(.13,.223),U.choice(['rope','linen','flax']),5)
    # Thin oil tracks under well-used steel pads.
    for x,y,a in ((-559,-149,.16),(-681,-155,.06),(-1107,-127,.5),(-905,-362,-.36),(-585,-2,-.16)):
        with local(x,y,.054,a):
            for j in range(12):
                fleck(r(-11,11),r(-3,2),r(.01,.08),r(.54,3),r(.19,.87),'film',True,7)
    # Random nicks along the forward lip of the drawer chests.
    for x,y,z,w in ((-25,327.98,161.5,252),(-294,354.98,135.1,262),(268,368.98,220,311)):
        rubbed_edge(x,y,z,w,False,16,'old edge')
        for j in range(8):
            with local(x+r(-.41,.41)*w,y,z,0,0,r(-.153,.129)):
                fleck(0,-.03,.74,r(1,7),r(.091,.25),'honey')


# ---- Near-camera fittings on the stock chests
# Pencil and fountain pen marks, normalized to a 4 by 7 mm memo-book square.
digits={
 '1':[[(.4,4.1),(3,7),(2.4,4.6),(1.8,0)]],
 '2':[[(.4,5),(1.4,6.6),(3,7),(3.9,6),(3.6,4.4),(.1,.2),(1,.48),(3.8,0),(4.6,.6)]],
 '3':[[(.1,6.4),(3.7,7),(1.64,4),(3.28,4.26),(3.92,3),(3,1),(.92,0),(-.17,.61)]],
 '4':[[(3.1,7),(-.4,2.3),(4.2,2.75)],[(3.26,4.94),(2.4,-.3)]],
 '5':[[(4.3,7),(.9,6.7),(.4,3.8),(2.41,4.44),(3.87,3.49),(3.31,1.68),(1.23,0),(-.22,.3)]],
 '6':[[(4.23,7),(2.28,6.47),(.52,4.33),(0,2),(.69,.22),(2.24,.16),(3.9,2.02),(3.71,3.57),(2.41,4.12),(.36,2.9)]],
 '7':[[(-.16,6.24),(4.1,7),(2,3.9),(.4,-.13)],[(.6,3.2),(3.1,3.5)]],
 '8':[[(1.11,4.17),(.46,5.64),(1.5,6.81),(3.3,6.93),(3.94,5.63),(.1,1.8),(.37,.54),(2.1,.08),(3.5,1.4),(3.2,2.8),(1.11,4.17)]],
 '9':[[(.3,.1),(2.39,1.82),(3.82,5.1),(3.18,6.92),(1.46,6.87),(.11,5.26),(.4,3.27),(2.2,3.06),(3.58,4.57)]],
 '0':[[(2.9,6.91),(1.2,6.46),(.11,4.2),(.16,1.66),(.96,.08),(2.1,.09),(3.6,2.46),(3.99,4.96),(3.3,6.8),(2.2,7.1)]],
 '/':[[(-.63,-.7),(4.64,7.49)]],
 '-':[[(0,3.1),(3.7,3.64)]],
 ',':[[(.9,.91),(.37,-.12),(-.49,-1.07)]],
 ' ':[]
}
def jot(s,x,y,z,scale,m='pen',angle=-.075):
    with local(x,y,z,0,0,angle):
        for idx,char in enumerate(s):
            with local((idx-.5*len(s))*5.56*scale,0,r(-.28,.28)*scale,0,0,r(-.115,.036)):
                for path in digits[char]:
                    line=[V(((u+.126*v+r(-.087,.087))*scale,0,(v-3.5+r(-.07,.09))*scale)) for u,v in path]
                    vv=[]
                    for i,p in enumerate(line):
                        slope=line[min(i+1,len(line)-1)]-line[max(i-1,0)]
                        side=slope.normalized().cross(V(Y))*scale*r(.169,.37)
                        if i==0 or i==len(line)-1:side*=.51
                        vv.extend([p+side,p-side])
                    add(vv,[(k,k+1,k+3,k+2) for k in range(0,len(vv)-2,2)],m)

def tray_vials(x,y,z):
    # Four tubes with differently seated stoppers. Bound in pairs by cotton tape.
    group('tubes ancres')
    with local(x,y,z):
        box(28,23,-4,44,18,8,'walnut',.9)
        box(28,17,6,42,2,17,'velvet',.55)
        for i,(dx,dy,h,lean) in enumerate(((12,23,29,-.082),(22,22,35,.018),(32,25,24,-.078),(42,25,32,.11))):
            with local(dx,dy,0,r(-.29,.26),r(-.08,.059),lean):
                col=('petrol','bottle','amber','blue')[i]
                turn(0,0,0,[(-2,3.57),(h-4,3.57),(h-3,2.99),(h-1.8,2.99),
                    (h-1.74,3.63),(h-.46,3.63),(h,3.29)],col,18)
                cyl(0,0,h-1.01,3.78,.78,'nickel' if i==2 else 'tin',16,Z,.26)
                if i!=2:
                    turn(0,0,h,[(-1,2.56),(2,2.9),(3,3.49),(5.5,3.49),(5.8,3.06)],
                         ('kraft','suede','honey','parcel cord')[i],14)
                    for k in range(12):
                        fleck(r(-2,2),r(-2,2),h+5.86,r(.19,.69),r(.11,.48),U.choice(['honey','rust','rope']),True,6)
                else:cyl(0,0,h,2.6,.28,INK,16)
                cyl(0,0,h-9,3.72,8.5,['cream','kraft','sage','milk'][i],16)
                text(str(9-i),0,-3.89,h-9,5.26,'bordeaux',False,.16)
                cyl(0,0,h-12.54,3.8,.59,'bordeaux',14)
        tube([(8,18,11.51),(14,15.88,11.38),(38,15.89,13),(47,18,12.37),(48,25,12.26)],
             .5,'parcel cord',6)

def drawer_detail(i,w,h):
    if i==12:
        # Old nail stains on the replacement ash front. The cracked end was stapled.
        with local(-w*.413,-.08,6,0,0,-.21):
            for k in range(4):
                rad=1.1+.83*k
                pts=[(rad*sin(t)*1.44,0,rad*.54*cos(t)+.13*sin(3*t)) for t in (j*tau/17 for j in range(18))]
                tube(pts,.167 if k else .49,'old edge' if k else 'walnut',4)
            fleck(.1,-.11,0,1.22,.59,'fume')
        jot('6/61',-45,-.19,-12,.672,'pen',-.128)
        base=w*.405
        tube([(base-3,-.046,20.1),(base-2.6,-.052,13.81),(base,-.06,11.7),
              (base-.19,-.05,3.5),(base+1.84,-.06,-.6),(base+1.17,-.05,-6)],.287,'fume',5)
        for z in (1,12):
            a=base-(1.15 if z>5 else -.89)
            tube([(a-3.36,1.1,z+.74),(a-3.36,-.78,z+.74),(a+3.48,-.84,z-.31),
                  (a+3.48,1.33,z-.31)],.541,'nickel',7)
            for s in (-1,1):
                fleck(a+s*3.44,-.106,z+.23-.52*s,1.21,1.14,'walnut')
        rubbed_edge(0,-.063,h/2-1.68,w,False,28,'honey',11)
    elif i in (14,13):
        # Fine wedges of dust trapped short of the pull and verdigris around the pin.
        for s in (-1,1):
            for k in range(18):
                fleck(s*36+r(-2,3),-.084,3+r(-5,4),r(.23,1.43),r(.09,.68),
                      U.choice(['fume','rust','old edge','verdegris']),False,7)
        if i==14:
            with local(w*.406,-.365,-3,0,0,-.11):
                box(0,0,0,13,.68,24,'bronze',.29)
                for z in (-8,8):screw(0,-.36,z,1.4,'tin')
                box(0,-.429,0,9,.21,9,'peat')
                jot('2',0,-.57,0,.83,'cream')
    elif i in (4,8):
        for j in range(5):
            u=j*2.34-5.6
            tube([(w*.41+u,-.093,13),(w*.41+u+r(-2,2),-.092,8)],.28,'wear',5)
    elif i==16:
        sticker(w*.382,-.185,-10,19,9,-.17,'24','sage')
    for k in range(35):
        t=r(-pi,0)
        with local(cos(t)*r(6,17),-.108,-9+sin(t)*r(5,9),0,0,r(-.37,.26)):
            fleck(0,0,0,r(.29,2.46),r(.09,.58),U.choice(['old edge','fume','honey','walnut']),False,7)

def rail_details():
    group('pied de ligne')
    # A thin tarnished rule screwed onto the box, in lieu of a proper gauge.
    with local(331,375.94,201,0,0,.005):
        box(0,0,0,108,1.46,13.2,'bronze',.54)
        box(0,-.78,0,105,.26,12,'key brass',.11)
        for j in range(91):
            u=j-45
            h=5.04 if j%10==0 else 3.96 if j%5==0 else 1.94
            box(u,-.936,5.89-h/2,.166 if j%5 else .34,.072,h,INK)
            if j%10==0:
                text(str(j//10),u,-.978,-2.39,5.68,INK)
        for x in (-49.7,50.1):screw(x,-.92,0,1.47,'steel')
        rubbed_edge(0,-.942,-5.45,103,False,33,'bronze',23)
        for k in range(34):
            fleck(r(-51,51),-.941,r(-4,5.71),r(.31,2.03),r(.08,.47),U.choice(['tin','rust','verdegris','bronze']),False,7)
    group('clefs rechange')
    # Old mounting plate outlines, scribbled sizes, pale wood where keys have struck.
    for x,z,m in [(154,172,'tin'),(281,169,'nickel'),(344,169,'bronze'),(366,170,'key brass')]:
        cyl(x,369.46,z,5.38,1.29,m,20,F,.54)
        cyl(x,368.7,z,3.25,.48,'bronze',16,F)
        for s in (-1,1):
            fleck(x+s*5.7,369.81,z,2.01,1.43,'honey',False,9)
            screw(x+s*5.68,369.82,z,.99,'tin')
    for x in (132,156,254,279,316,368,410):
        for j in range(28):
            ang=r(-2.6,-.29)
            with local(x+10*cos(ang),376.31,r(106,127 if x!=368 else 138)+4*sin(ang),0,0,r(-.66,.55)):
                fleck(0,0,0,r(.74,3.47),r(.09,.52),U.choice(['fume','walnut','old edge','honey']),False,6)
    for x,z,n in ((282,95,'8'),(315,88,'6'),(405,100,'9')):
        jot(n,x,376.27,z,1.04,'kraft',-.161)
    # Vestiges of paper labels under the ebonized wood bead.
    for x,z,w in ((180,198,44),(399,148,11),(341,91,27)):
        for k in range(32):
            t=r(-1,1)
            fleck(x+t*w*.5,376.34,z+r(-2,2)+1.7*t,r(.25,2.64),r(.12,.82),
                  U.choice(['fume','walnut','old edge','greyboard','honey']),False,8)
    sticker(187,376.31,202,42,13,-.061,'RÉG.','greyboard')
    sticker(363,376.32,92,23,11,.119,'5½','kraft')
    for x in (185,355):
        cyl(x,375.33,207 if x==185 else 96,1.19,1.8,'tin',16,F,.36)
    for x in (197,205,353,359):
        fleck(x,376.31,145,1.3,1.15,'honey')
        cyl(x,376.22,145,.88,.27,'peat',10,F)

def locker_token():
    # A hallmarked enamel check hanging from a few links of watch chain.
    x,y,z=344,347,168.7
    group('piton cuivre')
    cyl(x,360,z,1.78,28,'brass',12,F)
    screw(x,346,z,2.34,'nickel')
    group('chaînette')
    start=set(coll.objects)
    with local(x,y,z):
        for i in range(10):
            with local(0,0,-1.92-i*4.76,.21 if i%2==0 else 1.41):
                tube([(1.86*cos(a),0,3.28*sin(a)) for a in (k*tau/12 for k in range(13))],.49,
                       'key brass' if i%3 else 'nickel',6)
        with local(0,-.56,-59,.093):
            # brass lip, pale flaked enamel, off-centre grommet
            turn(0,0,0,[(-.95,10.1),(-.62,10.76),(.63,10.76),(1.12,10.21),(1.14,9.75),
                            (.79,9.33)],'key brass',36,F)
            cyl(0,-.84,0,9.31,.27,'sage',32,F)
            rim(0,-1.05,0,8.36,.23,'blue',26,5,F)
            cyl(0,-1,7.65,1.39,.49,'bronze',14,F)
            cyl(0,-1.32,7.65,.86,.24,'peat',10,F)
            text('12',0,-1.095,-.53,11.81,'blueink',False,.072)
            for k in range(17):
                a=r(-2.2,-.6)
                fleck(8.53*sin(a),-1.021,8.53*cos(a),r(.19,.86),r(.27,.97),U.choice(['bronze','rust','brass']),False,6)
            with local(0,-1.23,8.9,1.45):
                rim(0,0,1.16,2.96,.53,'gold',16,5,F)
    group('clef minute')
    pieces=set(coll.objects)-start
    hinge=obj('jeton émaillé',None)
    hinge.location=(T@V((x,y,z)))*.001
    hinge.empty_display_size=.005
    for ob in pieces:
        ob.parent=hinge
        ob.location-=hinge.location
    for f in range(-4,128,2):
        gust=math.exp(-((f-83)/19)**2)
        hinge.rotation_euler=(.027*cos(f*.386),.044*sin(.29*f)+.071*cos(.33*f+.34)*gust,
                         .18*sin(.132*f+.79)+.348*gust*sin(f*.18-.32))
        hinge.keyframe_insert('rotation_euler',frame=f)
    hinge.animation_data.action.name='IRON_chaînette'


# Curved pen strokes for the slips made in the shop rather than bought in.
letterforms={
 'A':(7,[[(-.8,.1),(.6,.76),(4.1,7.25),(5.62,8.34),(5.33,6.05),(4.79,.75),(5.66,.12),(7,1.32)],[(.1,3.21),(6.74,3.57)]]),
 'T':(6,[[(-1.2,5.8),(-.16,7.88),(2.1,8.09),(6.19,7.61),(7.3,8.07)],[(3.66,7.83),(2.45,2.12),(2.62,.16),(4,.18),(6,1.84)]]),
 'R':(7,[[(-.27,.12),(1.22,.36),(2.48,4.89),(2.81,7.48)],[(-.09,5.12),(1.8,7.63),(5.46,8.11),(6.45,7.08),(5.91,5.11),(2.63,3.64),(4.12,3.44),(5.87,.16),(7,1.38)]]),
 'C':(6,[[ (5.05,5.59),(6.17,7.14),(5.75,8.16),(3.75,7.91),(1.22,5.34),(.4,1.66),(1.66,-.01),(4,.61),(6,2.3)]]),
 'a':(5,[[(4,3.65),(2.88,4.43),(1.28,3.91),(.13,1.51),(.42,.16),(1.84,.49),(3.83,4.27),(3.14,.39),(3.87,.15),(5,1.42)]]),
 'b':(5,[[(0,1.63),(2.31,5.17),(2.48,7.54),(1.64,6.53),(.4,2.2),(.15,.17),(2.34,3.8),(3.76,4.35),(3.3,1.59),(1.51,.11),(.82,.53),(3,.48),(5,1.74)]]),
 'c':(4.4,[[(3.14,2.92),(3.78,4.35),(2.43,4.4),(.56,2.71),(.17,.55),(1.26,.09),(4.4,1.74)]]),
 'd':(5.1,[[(3.83,3.7),(2.81,4.42),(1.07,3.57),(.05,1.28),(.62,.18),(1.85,.67),(5.08,7.77),(4.31,5.65),(3.1,.53),(3.9,.24),(5.1,1.57)]]),
 'e':(4.3,[[(0,1.74),(2.24,2.68),(3,4.33),(1.83,4.31),(.21,2.02),(.44,.47),(1.68,.07),(4.3,1.54)]]),
 'i':(2.8,[[(0,1.49),(1.54,4.04),(.88,.87),(1.23,.12),(2.8,1.64)],[(1.68,5.66),(1.91,6.62)]]),
 'm':(7.3,[[(0,1.41),(.98,4.08),(.47,.27),(2.86,4.01),(3.67,3.77),(2.88,.33),(5.77,4.09),(5.48,.69),(6.13,.13),(7.3,1.59)]]),
 'n':(5.5,[[(0,1.47),(1.35,4.11),(.53,.33),(3.76,4.38),(4.1,3.84),(3.43,.81),(3.98,.15),(5.5,1.77)]]),
 'o':(5,[[(3.35,3.91),(2.21,4.48),(.39,2.35),(.52,.41),(2,.11),(3.74,2.29),(3.51,4.36),(2.66,3.13),(3.43,2.49),(5,2.8)]]),
 'r':(4.25,[[(0,1.55),(1.71,4.72),(.81,.21),(1.89,3.11),(3.43,4.32),(4,3.78)]]),
 's':(4.55,[[(0,1.51),(2.93,4.78),(3.69,4.05),(2.41,3.78),(3.11,1.36),(2.18,.06),(.67,.4),(2.55,.13),(4.55,1.23)]]),
 'u':(5.34,[[(0,2.66),(1.07,4.46),(.29,1.43),(.72,.14),(2.05,.68),(4.1,4.41),(3.29,.66),(4.06,.2),(5.34,1.5)]])
}
def hand_stamp(word,width,m):
    advance=sum(letterforms[c][0] for c in word)
    size=min(1.335,width/advance)
    x=-size*(advance/2+.37)
    for c in word:
        w,paths=letterforms[c]
        offset=r(-.15,.15)
        slant=r(.067,.18)
        for ctrl in paths:
            co=[V((x+(u+v*slant)*size,0,v+offset)) for u,v in ctrl]
            vp=[]
            for j in range(len(co)-1):
                p,a,b,d=(co[max(0,min(j+k,len(co)-1))] for k in (-1,0,1,2))
                for t in (0,.333,.667):
                    vp.append(a+(b-p)*t*.5+(2*p-5*a+4*b-d)*t*t*.5+(-p+3*a-3*b+d)*t*t*t*.5)
            vp.append(co[-1])
            v=[]
            for j,p in enumerate(vp):
                tangent=(vp[min(len(vp)-1,j+1)]-vp[max(0,j-1)]).normalized()
                width_pen=(.258-.096*tangent.z)*r(.87,1.15)
                if j in (0,len(vp)-1):width_pen*=.5
                d=tangent.cross(V(Y))*width_pen
                v.extend([p+d,p-d])
            add(v,[(k,k+1,k+3,k+2) for k in range(0,len(v)-2,2)],m)
        x+=w*size

def finger_wear(i):
    for x in ((-12,12) if i in (5,8,9,10,11,13,14,16) else (0,)):
        with local(x,-.027,-10):
            fleck(0,0,0,13.31,8.46,'smudge',False,25)
            fleck(0,-.027,0,7.19,5.24,'smudge',False,18)
            for k in range(23):
                t=r(-2.94,-.12)
                fleck(cos(t)*r(4,11),-.071,sin(t)*r(3.1,6.1),r(.28,1.33),r(.11,.41),
                      U.choice(['fume','rust','wear','old edge']),False,7)

def stock_tag(i):
    # Two key tickets on extension pins, plus one looped around the pin vice stock bail.
    x,y,z,drop,w,h,lean,stock,label,number=[
        (281,345,169.2,29,14,25,-.236,'greyboard','Nº','18'),
        (154,346,170.1,16,12,19,-.26,'sage','Ø','2,5'),
        (-81,292,119.4,11,21,27,-.293,'pink','LOT','142')][i]
    group('piton de tri')
    if i<2:
        cyl(x,y+4,z,1.36,13,'tin',11,F)
        screw(x,y-2.53,z,2.05,'nickel')
    else:
        # Centre of the top left drawer of the mahogany chest is -90.25, y=303.
        tube([(x-2,294,121),(x,294,116),(x+2,290,116),(x+2.6,290,120),(x+1,292,122),(x-1,294,120)],
             .74,'brass',6)
    group('marque de lot')
    start=set(coll.objects)
    with local(x,y,z):
        for sign in (-1,1):
            tube([(0,0,1.38),(sign*1.75,0,.17),(sign*1.78,-1.3,-4),
                  (sign*1.45,-3.5,-.65*drop),(sign*.65,-4.8,-drop-1),(0,-6.34,-drop-3)],
                 .396 if i else .47,'parcel cord' if i!=1 else 'stripe',6)
        with local(0,-5.65,-drop,.09 if i else -.111,.009,.046):
            # Corners cut with shears, folded card, tired ink.
            boundary=[(-w/2,-h),(w/2,-h),(w/2,-3.46),(w/2-3.08,0),(-w/2+3.08,0),(-w/2,-3.46)]
            pts=[(u,yy,v) for yy in (-.22,.22) for u,v in boundary]
            faces0=[tuple(range(6)),tuple(reversed(range(6,12)))]+[(j,j+6,(j+1)%6+6,(j+1)%6) for j in range(6)]
            add(pts,faces0,stock)
            for u in (-1,1): box(u*(w/2-1.25),-.25,-h*.59,.28,.09,h*.68,'bordeaux')
            box(0,-.25,-h+1.6,w-2.41,.1,.36,'bordeaux')
            text(label,0,-.32,-.375*h,h*.184,'bordeaux')
            jot(number,0,-.34,-h*.665,min(.98,(w-2.91)/(len(number)*5.43)),INK)
            cyl(0,-.31,-2.68,1.64,.31,'brass',16,F,.11)
            cyl(0,-.51,-2.68,1.01,.22,'peat',12,F)
            for k in range(13):
                fleck(r(-w*.42,w*.42),-.312,r(-h,-h+1.86),r(.11,.78),r(.14,.71),'kraft',False,7)
    group('rangement')
    pieces=set(coll.objects)-start
    hinge=obj('bon de lot '+number,None)
    hinge.location=(T@V((x,y,z)))*.001
    hinge.empty_display_size=.006
    for ob in pieces:
        ob.parent=hinge
        ob.location-=hinge.location
    for f in range(-4,128,3):
        gust=math.exp(-((f-78-i*4)/21)**2)
        hinge.rotation_euler=(.04*sin(f*.183+i)-.038*gust,
             lean+.054*sin((.194+.029*i)*f-1.7*i)+.046*gust*sin(f*.33),
             .183*sin(f*.165-1.73*i)+.19*gust*sin(f*.155+1.09*i))
        hinge.keyframe_insert('rotation_euler',frame=f)
    hinge.animation_data.action.name='IRON_bon'+number


def flacon_finish(mat,green):
    """Tint and roughness of pressed glass, waterline and meniscus in the solvent flacon."""
    nt=mat.node_tree
    new=nt.nodes.new
    link=nt.links.new
    p=nt.nodes.get('Principled BSDF')
    p.inputs['Coat Weight'].default_value=.84
    p.inputs['Coat Roughness'].default_value=.076
    p.inputs['Transmission Weight'].default_value=.21
    p.inputs['IOR'].default_value=1.512
    point=new('ShaderNodeTexCoord').outputs['Object']
    n=new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value=327
    n.inputs['Detail'].default_value=1.8
    link(point,n.inputs[0])
    coat=new('ShaderNodeBump')
    coat.inputs['Distance'].default_value=.000152
    coat.inputs['Strength'].default_value=.117
    link(n.outputs[0],coat.inputs['Height'])
    link(p.inputs['Normal'].links[0].from_socket,coat.inputs['Normal'])
    link(coat.outputs[0],p.inputs['Coat Normal'])
    fres=new('ShaderNodeLayerWeight')
    fres.inputs[0].default_value=.27
    mix=new('ShaderNodeMixRGB')
    mix.blend_type='MULTIPLY'
    link(fres.outputs[1],mix.inputs[0])
    link(p.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    mix.inputs[2].default_value=(.14,.26,.093,1)
    link(mix.outputs[0],p.inputs['Base Color'])
    if green:
        level=new('ShaderNodeSeparateXYZ')
        link(point,level.inputs[0])
        line=new('ShaderNodeMapRange')
        link(level.outputs['Z'],line.inputs[0])
        for k,t in enumerate((base.TOP+.0945,base.TOP+.0956,0,1)):line.inputs[k+1].default_value=t
        top=new('ShaderNodeMixRGB')
        link(line.outputs[0],top.inputs[0])
        link(mix.outputs[0],top.inputs[1])
        top.inputs[2].default_value=(.048,.176,.096,1)
        link(top.outputs[0],p.inputs['Base Color'])

def bottle_finish(i,m,R,H,neck,cap,h,z,tilt):
    # Mold seams, a crimped security band, ridges worn on the floor of the bottle.
    if i!=1:
        for side in (-1,1):
            with local(0,0,0,1.575*side):
                tube([(0,-R+.34,5),(0,-R+.08,.68*H),(0,-R*.966,.72*H),(0,-R*.9,.75*H),
                      (0,-R*.82,.77*H),(0,-neck-1.1,.79*H),(0,-neck,.807*H),(0,-neck,.85*H)],.29,m,5)
        for zz in (H*.63,6.72):
            rim(0,0,zz,R-.17,.52,m,44,5)
        rim(0,0,H*.862,cap-1.35,.79,'bronze' if i!=3 else 'tin',32,5)
    if i==2:
        rim(0,0,95.23,R-.122,.236,'bottle',48,5)
        # Fluted skirt, hand-scratched inventory number on the lid.
        for j in range(27):
            with local(0,0,0,(j-13)*.117):
                box(0,-R+.17,11,1.02,.79,5.61,m,.32)
        for rad in (7.2,12.84,17.1):
            rim(0,0,H+.26,rad,.46,'lacquer',36,6)
        with local(0,0,H+.37,.36,pi/2):
            jot('17',0,0,0,1.27,'old edge')
        # A small hazard cartouche, its flame still visible through the residue.
        with local(0,0,z-15.5,.806):
            cyl(0,-R-.49,0,6.5,.31,'bordeaux',34,F)
            cyl(0,-R-.714,0,5.82,.29,'cream',34,F)
            points=[(-3.61,-1),(-2.89,.19),(-1.92,1.33),(-1.61,-.2),(-.45,1.79),
                    (-1.19,4.51),(.71,3.44),(2.12,.37),(2.98,1.25),(3.36,-.65),
                    (2.21,-2.51),(1.07,-2.67),(.71,-1.19),(-.17,-.16),(-.59,-1.88),
                    (-1.41,-2.69),(-2.81,-2.37)]
            add([(u,-R-.956,v) for u,v in points],[tuple(reversed(range(len(points))))],'bordeaux')
            box(0,-R-.94,-3.54,6.81,.19,.84,'bordeaux')
        # A volume stamp at the left of the front panel. Tiny ink losses are uneven.
        with local(0,0,z-13,-.856):
            for zz in (-3.6,3.6):
                box(0,-R-.49,zz,11.11,.31,.51,'bordeaux')
            jot('61',0,-R-.684,0,.68,'pen')
        with local(0,0,0,.936):
            band(R+.34,15.37,10.18,.236,'greyboard',-2,10)
            jot('1/8',0,-R-.61,15,.76,'pen')
        for j in range(33):
            a=r(-.96,1.23)
            u=r(96.1,103)
            with local(0,0,u,a):
                rad=R if u<.68*H else R*(1-.034*(u/H-.68)/.04)
                rr=r(.085,.42)
                fleck(0,-rad-.05,0,rr,rr*.96,'pitch',False,7)
                if rr>.31:fleck(-.07,-rad-.117,.1,rr*.64,rr*.36,'greyboard',False,6)
    elif i==3:
        with local(0,0,z,-.76):
            band(R+.58,z*.122,11,.211,'ochre',1.8,8)
            jot('7',0,-R-.72,z*.12,.852,'pen')
    for k in range(31 if i==2 else 17):
        a=r(-1.49,1.28)
        with local(0,0,H-.68,a):
            fleck(0,-cap+.32,r(-.89,.13),r(.21,1.81),r(.18,.63),U.choice(['rust','wear','honey','dust','pitch']),False,7)
    for k in range(63 if i==2 else 28):
        a=r(-1.45,1.46)
        zz=z+U.choice([-1,1])*(h/2-r(.23,5.62))+tilt*a
        with local(0,0,zz,a,0,r(-.14,.14)):
            fleck(0,-R-.48,0,r(.11,1.67),r(.09,.43),
                  U.choice(['kraft','dust','greyboard','milk','cream','kraft']),False,7)
    if i==2:
        # Loss of binder at the foil ends, the stain soaks into the printed paper.
        for j in range(61):
            a=r(-1.31,1.33)
            with local(0,0,z+1.4+r(-.137,.137)*h,a,0,r(-.16,.12)):
                fleck(0,-R-.596,0,r(.102,1.118),r(.09,.49),U.choice(['milk','greyboard','bottle']),False,7)
        for j in range(67):
            a=-.64+r(-.132,.142)*r(.17,.96)
            with local(0,0,z+h/2-r(.08,.32)*h,a):
                fleck(0,-R-.516,0,r(.16,.9),r(.24,2.14),'film',False,8)
        for a in (-.31,-.52,-.66):
            with local(0,0,0,a):
                turn(0,-neck,H*.824,[(-2,.41),(-.79,.91),(.21,1.1),(1.4,.91),(3,.48)],'residue',10)

def tin_wear(i,R,h,paint,metal):
    # The soldered side seams have chipped, buffed edges.
    if i in (0,1,4,6,7,8,9,11,12,13):
        with local(0,0,0,(-1 if i%2 else 1)*r(.95,1.64)):
            box(0,-R+.39,h*.47,1.1,.71,h-5,metal,.28)
            for k in range(9):
                fleck(r(-1,1),-R-.03,r(3,h-5),r(.25,1.16),r(.14,.64),'rust',False,7)
        for j in range(33):
            a=r(-1.62,1.21)
            with local(0,0,h-r(1.38,3.77),a,0,r(-.29,.21)):
                fleck(0,-R-.768,0,r(.19,1.7),r(.11,.56),U.choice(['tin','old edge','iron','rust']),False,6)
        for j in range(14):
            with local(0,0,h+.042,r(-pi,pi)):
                fleck(0,-R+1.1,0,r(.3,2.59),r(.16,.73),U.choice(['tin','rust','bronze','iron']),True,7)
    if i in (6,11,7):
        with local(0,0,0,-.99 if i!=7 else .87):
            band(R+1.04,h*.59,h*.81,.141,'kraft' if i!=7 else 'pink',1.61,9)
            jot(str(i%5+1),0,-R-1.25,h*.55,.82,'blueink')
            box(0,-R+3.5,h+.36,R*.283,9,.48,'kraft' if i!=7 else 'pink',.17)
            for t in (-1,1):
                box(t*R*.1,-R-1.16,h*.59,.42,.16,h*.73,'bordeaux')


# ---- Lathe and bench debris
def oil_spot(x,y,z,w,h,a):
    with local(x,y,z,a):
        pts=[]
        for j in range(36):
            t=j*tau/36
            k=1+.138*cos(3*t)+.061*cos(7*t)-.109*sin(2*t)+r(-.034,.035)
            pts.append((k*w*cos(t),k*h*sin(t),.076))
        add(pts,[tuple(range(36))],'dry oil')
        tube(pts[3:17],.093,'oil',4)
        for k in range(9):
            t=r(-pi,pi);d=r(.82,1.56)
            fleck(w*cos(t)*d,h*sin(t)*d,.128,r(.41,2.41),r(.27,1.46),'film',True,7)

def loose_tooling():
    group('outils sortis')
    # Loose tooling, graduated by the same stock numbers as the holes.
    for i,x,y,a,h in [(1,-703,-287,-.116,34),(4,-663,-291,.264,32),(12,-764,-279,-.803,42),
                      (25,-855,-279,.305,54),(34,-923,-256,-.41,61)]:
        rad=3.4+i*.049
        with local(x,y,rad+.326,a):
            m='steel' if i%3 else 'blue'
            turn(0,0,0,[(-h*.5,rad-.58),(-h*.5+.69,rad),(h*.5-7,rad),(h*.5-6,rad+.33),
                        (h*.5-2,rad+.33),(h*.5,rad*.63),(h*.5+5,rad*.55),(h*.5+6,rad*.29)],
                        m,13,X)
            cyl(h*.5-12,0,0,rad+.11,2.1,'brass',14,X)
            cyl(h*.5-8,0,0,rad+.16,.96,'blue' if i%2 else 'polished',14,X)
            cyl(h*.5+7.41,0,0,rad*.22,4.9,'polished',10,X)
    # Slotted collets on their sides. Set axis slope by the two contact radii.
    for i,x,y,a in [(2,-490,21,-.31),(10,-461,19,-1.19)]:
        rad=6.4+(i%5)*.46
        h=16+i*.56
        slope=math.atan2(rad-5.38,h+1)
        with local(x,y,5.38+4*sin(slope),a,0,pi/2-slope):
            slotted_collet(rad,h,'nickel' if i==2 else 'gunmetal',.78+i*.17)
    for x,y,w,h,a in [(-541,9,16,6,.07),(-472,27,9,3,-.11),(-791,-271,21,7,-.763)]:
        oil_spot(x,y,0,w,h,a)
    # A shed twist of hemp by the jaw, and short ends of binding twine by the collets.
    for x,y in [(-1107,-177),(-491,29),(-713,-283)]:
        for k in range(3):
            with local(x+r(-3,3),y+r(-2,2),.32,r(-1.7,1.9)):
                tube([(u,1.8*sin(u*.46+k)+.19*u,.12*sin(u*.164)) for u in range(10)],
                     .216,'parcel cord',5)

def tool_marks():
    group('chocs et bavures')
    with local(-482,108,0,.061):
        # End-grain scrapes, one dovetail repair and an almost illegible issue number.
        with local(34.15,0,0,pi/2):
            for x in (-61,61):
                for z in (7,19):
                    box(x,0,z,8,.54,5,'honey',.16)
                    screw(x,-.35,z,1.11,'iron')
            for i in range(46):
                x=r(-52,50)
                fleck(x,-.017,r(26,29),r(.32,3.91),r(.14,.58),U.choice(['walnut','old edge','honey','peat']))
            jot('57/3',21,-.124,16,1.08,'greyboard',.041)
    with local(-536,-87,0,.24):
        for x,y,z,w in [(0,-54.61,9,98),(0,-48.59,15.8,94)]:
            rubbed_edge(x,y,z,w,False,37,'tin')
        for j in range(59):
            with local(0,-7,21,r(-1.74,1.78)):
                fleck(0,-48.14,r(-1.6,1.82),r(.37,3.41),r(.17,.89),
                     U.choice(['worn iron','rust','steel','iron','nickel']),False,7)
        for i in range(18):
            with local(0,-7,0,tau*i/18):
                fleck(3.86,-25,52.55,r(.28,.71),r(.62,1.43),'film',True,10)
        for j in range(48):
            with local(0,54,r(58,72),r(-2.1,2.81)):
                fleck(0,-17.28,0,r(.3,2.11),r(.24,1.46),U.choice(['rust','iron','steel']),False,7)
    with local(-1083,-72,0,-.34):
        # Stitch holes and scuffs in the leather jaw protector.
        for i in range(16):
            x=-27+i*3.6
            cyl(x,-48.18,124.6,.62,.43,'peat',8,F)
            if i%3:rod((x,-48.34,124.6),(x-3,-48.34,124.5),.41,'parcel cord',5)
            fleck(x,-48.145,r(116,129),r(.71,2.13),r(.33,1.55),'honey')
        rubbed_edge(0,-46.67,122,94,False,27,'tin')
    with local(-648,-225,0,-.132):
        for x in (-59,55):
            for k in range(13):
                fleck(x+r(-5,7),-48.06,r(11,36),r(.38,3.7),r(.17,.57),'old edge',False,6)
        sticker(47,-48.11,31,28,16,-.249,'B 4','sage')

def oiler():
    group('burette à bec')
    # Small red thumb oiler, spun steel body, tapering spout, bent strip handle.
    with local(168,154,41.5,pi+.271):
        turn(0,0,0,[(0,21.44),(.83,22.64),(2.81,22.64),(4,22),(5,21.1),(30,21.12),
            (34,20.63),(36.54,19.44),(39.1,16.47),(43.42,9.61),(45,8.31),(47,8.31)],
             'old paint',36)
        for a in (2,32):
            rim(0,0,a,22.23 if a==2 else 20.82,.86,'tin',32,6)
        for z in (8,28):cyl(0,0,z,21.34,.93,'biscuit',36)
        for j in range(67):
            with local(0,0,0,r(-1.51,1.67)):
                z=r(4.33,31.16)
                fleck(0,-21.27,z,r(.24,2.17),r(.11,1.14),U.choice(['rust','tin','iron','old edge']),False,8)
        with local(0,0,0,-pi+.246):
            band(21.38,18,14,.75,'biscuit',.65,21)
            print_wrap('HUILE',21.67,18,6.84,'bordeaux',.09,1.13)
        turn(0,0,46,[(-1,8.9),(0,10.17),(6,10.17),(7,8.74),(10,6.44),(13,6.44)],
             'key brass',22)
        knurl(0,0,49,10.17,5.4,'brass',27,.21,5,.41)
        tube([(17,0,36),(26,0,39),(33,0,40),(37,0,37),(38,0,31),(36,0,22),
              (31,0,16),(23,0,11),(21,0,11)],2.31,'tin',8)
        with local(0,0,56,0,0,-.56):
            turn(0,0,0,[(-2,4.71),(1,5.22),(6,4.26),(9,3.51),(55,2.3),(64,2.16),
                        (65,1.74),(67,1.74),(68,2.34),(71,2.28),(72,1.77)],'nickel',22)
            for j in (5,8,57):cyl(0,0,j,4.31 if j!=57 else 2.47,2,'brass',20)
            cyl(0,0,72.05,1.32,.26,'pitch',14)
            turn(0,-2.16,62,[(0,.12),(.62,.87),(1.51,.69),(6,.15)],'oil',10)
        halo(0,0,22.5)

def machine_wear():
    group('émaillage du tour')
    # Iron showing through enamel around screw heads and worn slide corners.
    for x,y,z,w in [(-208,-39.11,161,39),(-79,-39.11,161,39),(163,-41.59,154.91,112),
                    (158,-32.61,176.64,73),(28,-70.071,140,54),(-142,-59.07,58,74),
                    (158,-59.074,58,79),(240,-105.3,67,59)]:
        rubbed_edge(x,y,z,w,False,33,'tin')
        for j in range(28):
            fleck(x+r(-.45,.45)*w,y,z+r(-4.4,1.17),r(.41,2.67),r(.14,.91),
                 U.choice(['tin','silver','iron','black','rust','bronze']),False,7)
    for x,y,z,w in [(227.12,0,154,74),(201.63,0,177,53),(290.31,73,39,307)]:
        with local(x,y,z,pi/2):
            rubbed_edge(0,0,0,w,False,33,'steel')
            for k in range(35):
                fleck(r(-.48,.48)*w,0,r(-4,1),r(.13,3.68),r(.17,1.41),
                      U.choice(['iron','tin','rust','old edge']),False,7)
    for k in range(84):
        with local(0,0,117,0,r(.24,1.74)):
            fleck(r(225,261),-26.055,0,r(.34,4.28),r(.14,.65),
                 U.choice(['rust','rust','oil','tin','iron']),False,7)
    for x,y,w,h,a,z in [(247,21,23,11,.612,41.5),(223,54,11.6,4,.52,47),
                    (-45,-72,16,8,.122,47),(86,-99,22,9,-.05,41.5),
                    (267,81,19,10,.57,41.5),(134,-64,11,7,-.41,47)]:
        oil_spot(x,y,z,w,h,a)
    # Fraying where the rubber meets the textile, tape repair near the switch.
    with local(257,-31,49,-.21):
        for j in range(5):
            cyl(0,j*2.83,0,5.82,4.18,'bakelite' if j%2 else 'black',16,Y,.31)
        for j in range(14):
            tube([(r(-3,3),7,4),(r(-4,4),15,6),(r(-5,6),22,r(4,8)),
                   (r(-5,6),r(21,29),r(3,8))],.31,'parcel cord' if j%2 else 'suede',5)
    # Bakelite rocker dulled by a thumb.
    for j in range(18):
        with local(253,-64,94,0,-.663):
            fleck(r(-4,4),-6.01,r(-1.2,2.68),r(.22,1.1),r(.12,.51),U.choice(['old edge','rust','lacquer']),False,6)

def machining_chips():
    group('copeaux de la journée')
    # Curled shavings with a scored edge, clustered against the feed screw and switch box.
    # Sheets follow a helical cut on the block. Larger ribbons are in shavings().
    for x,y,z,xr,yr,count in [(278,35,41.5,12,29,21),(218,-14,47,6,25,13),
        (244,95,41.5,17,12,19),(266,-33,41.5,19,8,15),(-64,-68,47,40,9,22),
        (95,-93,41.5,47,6,19),(36,-51,47,16,24,15),(333,-130,0,27,8,20),
        (313,58,0,7,41,12),(169,-104,41.5,24,5,11),(222,123,41.5,26,8,16)]:
        for j in range(count):
            with local(x+r(-xr,xr),y+r(-yr,yr),z,r(-pi,pi)):
                c=U.choice(['brass','gold','brass','polished','blue','copper','nickel'])
                if j%2:
                    box(0,0,.198,r(1.03,5.86),r(.32,.93),.391,c)
                else:
                    v=[];f=[]
                    R=r(.59,1.81)
                    n=U.randint(12,32)
                    p=r(.132,.236)
                    for k in range(n+1):
                        t=k*.659
                        for dx in (-.43,.43):
                            v.append((dx+k*p,cos(t)*R,R+.052+R*sin(t)))
                        if k:
                            i=k*2
                            f.append((i-2,i-1,i+1,i))
                    add(v,f,c)

def belt_spare():
    # Spare belt draped on the front stud, showing its raw edges and splice.
    group('courroie de rechange')
    cyl(-208,-44,184,4.36,22,'nickel',14,F,.52)
    cyl(-208,-55,184,6.41,3.34,'key brass',18,F,.42)
    screw(-208,-57,184,3.58,'tin')
    vs=[];fs=[]
    for j in range(52):
        t=j*tau/52
        sag=1-cos(t)
        x=-208+17.3*sin(t)+3.7*sag
        z=122.56+67.5*cos(t)
        y=-46.7-13.6*sag+1.1*sin(t*3)
        norm=V((67.5*sin(t),0,17.3*cos(t))).normalized()
        for d,yy in ((-1.26,-4.21),(1.26,-4.21),(1.26,4.21),(-1.26,4.21)):
            vs.append(V((x,y+yy,z))+norm*d)
        a=j*4;b=(j+1)%52*4
        for k in range(4):
            fs.append((a+k,a+(k+1)%4,b+(k+1)%4,b+k))
    add(vs,fs,'suede')
    tube([vs[j*4] for j in range(52)]+[vs[0]],.37,'wear',5)
    tube([vs[j*4+1] for j in range(52)]+[vs[1]],.52,'honey',5)
    for j in range(4):
        p=vs[30*4]
        rod(p+V((-1,-.16,2.6*j)),p+V((2,-.29,2.6*j+2)),.61,'parcel cord',5)


def spring_stock():
    group('ressorts de réserve')
    # Two shallow slide boxes. The green one has lost its lid.
    with local(-400,406,140,-.151):
        box(0,0,6,55,77,12,'walnut',1.58)
        box(0,0,11.6,56,78,3,'sapele',1)
        box(0,-39,6,40,.65,8,'sage',.21)
        text('LAMES',1,-39.41,6,5.29,'blueink')
        for i in (-1,1):
            screw(i*22,-38.64,5,1.356,'tin')
    with local(-397,392,153.02,.192):
        box(0,0,1.87,52,72,3.81,'petrol',.94)
        box(0,0,4,47,65,1,'velvet',.38)
        for j in (-1,1):
            box(j*24.5,0,7,3,71.96,10.62,'petrol',.59)
            box(0,j*34.5,7,46.2,3,10.62,'petrol',.59)
            box(0,j*34.61,11.94,46,3.1,1.34,'tin',.38)
            box(j*24.6,0,11.93,3.27,72,1.37,'tin',.38)
            screw(j*21,-36,7,1.33,'tin')
        box(0,-36.18,6.74,28,1.41,7.71,'bronze',.43)
        text('Nº  8',0,-36.938,6.46,5.82,'cream')
        rubbed_edge(0,-36.088,7,49,False,13,'tin')
        box(0,-1,7.72,46,1.43,7.54,'tin',.48)
        for j in (-1,1):
            t=j*15.82
            with local(-j*1.44,t,4.51,r(-.39,.43)):
                cyl(0,0,.63,13.3,1.24,'kraft' if j>0 else 'cream',26,Z,.29)
                rim(0,0,1.28,11.8,.42,'bordeaux',25,5)
                v=[];f=[]
                for k in range(131):
                    a=tau*k/24
                    R=2.73+k*.077
                    for z,dr in [(1.17,0),(1.17,.53),(7.27,.53),(7.27,0)]:
                        v.append(((R+dr)*cos(a),(R+dr)*sin(a),z))
                    if k:
                        q=k*4
                        for t in range(4):
                            f.append((q-4+t,q-4+(t+1)%4,q+(t+1)%4,q+t))
                add(v,f,'nickel' if j==1 else 'blue')
                rim(0,0,5.5,13.28,.65,'brass',26,5)
                if j==-1:
                    tube([(0,-13.45,4.16),(0,-13.63,7.5),(0,-12.61,8.21),(-4,11.42,8.41),
                          (-4,13.42,6.26),(-4,13.46,2.36)],.61,'parcel cord',6)
        for j in range(2):
            with local(17,(j-.5)*31,7,.16):
                cyl(0,0,0,2.61,22,'brass' if j else 'steel',12,Y,.34)
                cyl(0,6,0,2.84,3,'nickel',12,Y)
    # Sliding cover set aside on the stained receipt.
    with local(-326,370,140.341,-.132):
        box(0,0,0,73,24,.65,'greyboard',.19)
        box(1,0,.64,72,24,.61,'cream',.15)
        for yy in (-9,9):
            box(0,yy,.98,68,.31,.15,'bordeaux')
        text('RESSORTS  DE  MONTRE',-3,4,1.07,4.32,INK,True)
        with local(-7,-4,1.073,0,pi/2):jot('18 - 23',0,0,0,.673,'blueink')
        with local(3,-1,1.08,.16):
            box(0,0,.78,65,19,1.54,'petrol',.6)
            box(0,0,1.58,62,15.99,.38,'bronze',.124)
            box(0,0,1.83,60,14.14,.22,'japan')
            text('RESSORTS',-4,0,2.04,6.71,'cream',True,.11)
            for x in (21,22.5,24,25.5):box(x,0,2.17,.68,10,.72,'tin',.24)
    for cx,cy in [(-189,391),(-352,387),(-272,360)]:
        for k in range(27):
            fleck(cx+r(-10,10),cy+r(-4,5),140.08,r(.24,1.88),r(.12,.61),
                 U.choice(['dust','black','bronze','walnut','steel']),True,7)
    for x,y,a in [(-199,393,-.03),(-188,391,.14),(-199,383,.91),(-185,377,-.52),(-220,369,-.19)]:
        with local(x,y,141.14,a):
            cyl(0,0,0,.88,10,'steel',9,X)
            cyl(4.71,0,0,1.39,1.89,'blue',12,X,.29)
            box(5.71,0,0,.11,2.35,.42,'black')

def case_finish():
    group('outillage des coffrets')
    with local(-859,-106,0,.122):
        with local(0,58,17,0,1.97):
            # An old component-order slip tucked behind the strap with a brass spring clip.
            with local(60,66,2.01,-.173):
                box(0,0,0,36,53,.79,'sage',.27)
                box(0,0,.62,34,51,.51,'cream',.21)
                text('BON',0,18,.93,6,'blueink',True,.1)
                for k in range(6):
                    box(0,13-k*6.11,.97,29,.44,.14,'bordeaux')
                with local(-1,7,1.01,0,pi/2):jot('3 / 4',0,0,0,.759,'pen')
                with local(-1,-7,1.01,0,pi/2):jot('92',0,0,0,1.21,'pen')
                tube([(-18,9,1.29),(-12,11,2.08),(-10,13,2.08),(-12,15,2.08),
                     (-22,13,.3),(-26,11,-.5),(-24,8,-.5),(-16,7,-.5)],.83,'brass',6)
            # Gilt pinstriping lifted at the corners.
            for x in (-85,85):
                rod((x,21,1.61),(x,95,1.61),.51,'gold',6)
        rubbed_edge(0,-58.11,14,181,False,23)
    with local(-1051,-347,0,.151):
        with local(0,57.5,17,0,.138):
            # Rolled pencil stub spotted under the lid latch.
            with local(77,58,5,.11):
                turn(0,0,0,[(-33,.12),(-31,1.11),(-25,3.8)],'boxwood',8,Y)
                cyl(0,-31.35,0,.86,3.62,'blueink',8,Y)
                cyl(0,8,0,3.83,66,'tomato',6,Y,.37)
                cyl(0,38,0,3.94,6.42,'nickel',12,Y,.42)
                cyl(0,42,0,3.52,5,'pink',12,Y,.47)
                rod((0,-22,3.6),(0,23,3.6),.38,'cream',5)
        rubbed_edge(0,-57.58,14,202,False,27,'tin')
        for x in (-69,68):
            box(x,-57.89,9,14,1.71,13,'tin',.43)
            for dx in (-4,4):screw(x+dx,-58.83,9,1.52,'bronze')
        sticker(37,-57.641,10,32,12,-.071,'23','cream')

def motor_details():
    group('huile et poli')
    # Paired split-collar bands, casting line and the old tailstock oiling chart.
    for x in (-208,-79):
        with local(x,-32.2,208):
            box(0,0,0,31,3,16,'bronze',1.1)
            box(0,-1.53,0,26,.61,12,'bakelite',.22)
            text('8' if x==-208 else 'II',0,-1.99,0,10.12,'biscuit')
            for sign in (-1,1):screw(sign*11,-1.88,0,1.39,'gold')
        for d in (-1,1):
            rim(x+d*17.36,0,211,31.89,1.11,'key brass',32,5,X)
    with local(-143,-46.12,211):
        # Hand-sewn belt repair extending across the visible face.
        for k in range(6):
            x=k*2.72-6.21
            tube([(x,1.59,-1),(x+.41,.91,0),(x-.11,1.46,6),(x-.14,2.21,8)],.51,'parcel cord',6)
    # Thumbs have worn through near the end wheel. Old scribed calibration and specks of oil.
    with local(268.3,0,117,pi/2):
        for j in range(11):
            a=j*pi/16-.73
            with local(0,0,0,0,0,a):
                box(0,-.13,20.96,.59,.26,4.48 if j%5==0 else 2.14,'black')
    with local(230,-88,72.46,-.059):
        for k in range(23):
            with local(r(-11,11),r(-8,8),0,r(-1,1)):
                fleck(0,0,.17,r(.56,2.19),r(.16,.79),U.choice(['film','dust','pitch']),True,7)
    for x in (-230,-159,96,159,202):
        for j in range(12):
            fleck(x+r(-11,11),-116.11,r(7,28),r(.61,3.4),r(.19,.77),U.choice(['old edge','dust','wear','honey']),False,6)


def fine_lathe():
    group('usure du levier')
    # A gummed paper operating legend on the right side of the switching box.
    with local(284.24,-74,55,pi/2):
        box(0,0,.29,32,.57,16,'greyboard',.14)
        for side in (-1,1):
            box(0,-.34,.32+side*6.54,29,.12,.42,'bordeaux')
        text('FUSIBLE',0,-.41,3.26,4.26,'bordeaux')
        text('2   A',0,-.39,-1.47,4.86,'blueink')
        for k in range(18):
            fleck(r(-14,14),-.375,r(-7,7),r(.14,1.19),r(.18,.61),U.choice(['kraft','film','cream']),False,6)
    # Two shallow grip ribs on the well-used rocker.
    with local(253,-64,94,0,-.663):
        for i in range(2):
            rim(0,0,5.33+2.08*i,6.01+.04*i,.36,'old paint',22,5)
    with local(247,-75,0):
        for k in range(23):
            with local(0,0,0,r(-2,2)):
                fleck(0,-r(10,15),77.063,r(.17,1.48),r(.14,.77),U.choice(['rust','black','tin']),True,6)
        for side in (-1,1):
            for j in range(8):
                with local(side*21,2,72.19,r(-.7,.7)):
                    fleck(r(-5,5),r(-9,9),.054,r(.21,3.78),r(.1,.29),U.choice(['wear','film','bronze']),True,7)
    # Grooved brass wire guide, a few slivers caught where the iron bed meets the oak.
    with local(272,1.5,41.5,-.221):
        turn(0,0,0,[(0,5.61),(1,6.33),(3,6.33),(3.6,4.83),(5.23,4.83),(6,6.54),
                    (7.44,6.54),(8.1,5.84),(8.1,2.54),(0,2.54)],'key brass',22,Z,True)
        cyl(0,0,1.34,2.51,1.88,'black',14)
        screw(0,0,6.71,1.89,'steel',True)
    for u,v,a in ((284,-13,.32),(280,11,.81),(273,37,-1.1),(277,51,.31),(286,73,1.24)):
        swarf_piece(u,v,41.5,r(.81,1.66),a,r(1.61,3.42),'nickel' if a>.76 else 'gold')
    # Hard, dusty wax in the corners and soft rubs on the slide.
    for k in range(43):
        x=r(132,216)
        with local(x,-37,159.62,r(-.36,.36)):
            fleck(0,0,0,r(.52,3.17),r(.09,.53),U.choice(['rust','tin','dust','oil']),True,7)
    for i in range(36):
        with local(266,0,211,pi/2,pi/2):
            with local(0,0,0,r(-2.1,.1)):
                fleck(0,-35,5.629,r(.61,3.92),r(.12,.64),U.choice(['tin','nickel','rust','bronze']),True,7)
