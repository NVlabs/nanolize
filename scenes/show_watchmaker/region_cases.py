"""West parts library. Faces look down local -Y. Shelf local X follows the
west wall towards the back, local Y measures setback from WEST_SHELF_EDGE.
The longcase origin is the middle of the front edge of its footprint.
Each batch bakes modelling transforms, preserving independent motion pivots.

For the next pass
    The reference placements for loose objects are in display(), with
    hook positions in sundries() and larger wall units in SHELVES. Use
    local_stream(k) around additions for repeatable, isolated variation.
    Stand-alone camera dressing should stay inside the survey in base.py.
    Use with batch(name) for a separate mesh, space() for a local transform.
    Box dimensions are full widths, axial profiles start on local +Z.
"""
import math, random
from math import sin, cos, pi, tau, sqrt
from contextlib import contextmanager
import bpy
from mathutils import Matrix, Vector, Euler
import base, craft

SEED = 317641
DRAWER_GRID = (10,5)
EMPTY = {1,7,8,10,14,23,26,32,38,40,45}
OPEN = {4,12,21,25,31,36,48}
KNOBS = {2,9,17,22,28,35,37,43,46}
PIGEON_GRID = ((5,4),(6,1))
BOOK_GROUPS = (7,5,6,5,6,6)
PAMPHLET_GROUPS = (8,6,6,7)
BUNDLE_STACKS = (3,2,3,3,2,3,2,2,3)
TINS, BOTTLES, POTS, BOXES = 14,21,10,10
DIALS, CARRIAGE, WORKS, BELLS, BEZELS, KEYS = 12,5,8,7,12,14
WEIGHTS, CABINETS, COVERS, APRONS = 3, 2, 3, 1
COILS, CRANKS, DUST_RINGS, DANGLING_TAGS = 5, 2, 14, 8
PERIOD, CROSS, ARC = 47.,14.,.071
CARRIAGE_BEATS = (6., 4.8, 6., 5., 4.8)
CABINET_SEED, ARCHIVE_SEED = SEED+58, SEED+308
STOCK_SEED, HARDWARE_SEED = SEED+72, SEED+23
EDGE = base.WEST_SHELF_EDGE
SIDE = EDGE-base.LEFT
# (left, right, setback, height of top face)
SHELVES=((-2.16,-1.035,.065,.84),(-.99,.495,-.046,.985),
         (-2.06,-1.04,.123,1.113),(-2.04,.414,.012,1.357),
         (-1.74,.531,.078,1.691),(-1.98,.393,.006,2.055),(-1.6,.497,.1,2.414))

PREFIX='CASES_'
rng=random.Random()
U, pick=rng.uniform,rng.choice
I=Matrix.Identity(4)
V=Vector
X,Y,Z=(1,0,0),(0,1,0),(0,0,1)
o=(0,0,0)
rx=(pi/2,0,0)
M={}


# Coordinates and joined mesh primitives

def trans(p=o,rot=o):
    return Matrix.Translation(p) @ Euler(rot).to_matrix().to_4x4()

@contextmanager
def space(p=o,rot=o):
    global T
    old=T
    T=old@trans(p,rot)
    try: yield
    finally: T=old

class Batch:
    def __init__(self,name):
        self.name=PREFIX+name
        self.v=[]; self.f=[]; self.idx=[]; self.mats={}; self.smooth=[]
        self.ob=None
    def add(self,v,f,m,sm=False,A=None):
        a=len(self.v)
        mat=self.mats.setdefault(m,len(self.mats))
        if A is None: A=T
        self.v.extend(tuple(A@V(p)) for p in v)
        self.f.extend(tuple(i+a for i in po) for po in f)
        self.idx.extend([mat]*len(f))
        self.smooth.extend([sm]*len(f))
    def finish(self,mat):
        if not self.v: return
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for m in self.mats: me.materials.append(M[m])
        me.polygons.foreach_set('material_index',self.idx)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        ob=self.ob=bpy.data.objects.new(self.name,me)
        col.objects.link(ob)
        ob.matrix_world=mat

@contextmanager
def batch(name,p=o,rot=o):
    global B,T,world
    old=B,T,world
    world=world@T@trans(p,rot)
    T=I; B=Batch(name)
    try:
        yield B
        B.finish(world)
    finally: B,T,world=old

def beyond_door(A):
    x,y,z=(world@A).translation
    return y < -1.365 or (x < -1.956 and y < -.902) or (x < -2.13 and y<-.316)

def box(p,d,m,b=0,rot=o):
    a,h,c=[v*.5 for v in d]
    A=T@trans(p,rot)
    if b and beyond_door(A): b=0
    if not b:
        v=[(x*a,y*h,z*c) for z in (-1,1) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
        B.add(v,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m,A=A)
        return
    b=min(a*.88,h*.88,c*.88,b)
    v=[]; f=[(3,2,1,0),(20,21,22,23)]
    for z in (-1,1):
        tip=[(x*(a-b),y*(h-b),z*c) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
        rim=[(x,y,z*(c-b)) for x,y in ((-a+b,-h),(a-b,-h),(a,-h+b),(a,h-b),(a-b,h),(-a+b,h),(-a,h-b),(-a,-h+b))]
        v.extend(tip+rim if z<0 else rim+tip)
    for i in range(4):
        j=(i+1)%4; n=4+i*2; k=4+j*2
        f.extend([(i,j,n+1,n),(j,n+2 if i!=3 else 4,n+1),(i+20,n+8,n+9,j+20),(j+20,n+9,k+8)])
    for i in range(8):
        j=(i+1)%8
        f.append((4+i,4+j,12+j,12+i))
    B.add(v,f,m,A=A)

def lathe(p,profile,m,n=24,rot=o,caps=True):
    """(axial height,radius) from base to tip. Winding faces outward."""
    A=T@trans(p,rot)
    if n>8 and beyond_door(A): n=max(7,int(n*.58))
    v=[(r*cos(t*tau/n),r*sin(t*tau/n),z) for z,r in profile for t in range(n)]
    f=[(k+i,k+(i+1)%n,k+n+(i+1)%n,k+n+i) for k in range(0,len(v)-n,n) for i in range(n)]
    B.add(v,f,m,True,A)
    if caps:
        B.add(v[:n]+v[-n:],[tuple(reversed(range(n))),tuple(range(n,n*2))],m,False,A)

def cyl(p,r,h,m,n=16,rot=o):
    lathe(p,[(-h/2,r),(h/2,r)],m,n,rot)

def disc(p,r,h,m,n=32): cyl(p,r,h,m,n,rx)

def ring(p,r,w,m,n=32,rot=rx,k=5):
    lathe(p,[(w*sin(t*tau/k),r+w*cos(t*tau/k)) for t in range(k+1)],m,n,rot,False)

def line(a,b,r,m,n=6):
    v=V(b)-V(a)
    if v.length<.00001: return
    cyl((V(a)+V(b))*.5,r,v.length,m,n,v.to_track_quat('Z','Y').to_euler())

def wire(points,r,m,n=5):
    P=list(map(V,points)); v=[]; f=[]
    x=V(X)
    for i,p in enumerate(P):
        z=(P[min(i+1,len(P)-1)]-P[max(i-1,0)]).normalized()
        if abs(z.dot(x))>.99: x=V(Y) if abs(z.y)<.9 else V(X)
        y=z.cross(x).normalized(); x=y.cross(z)
        v.extend(p+r*(x*cos(j*tau/n)+y*sin(j*tau/n)) for j in range(n))
        if i:
            k=(i-1)*n
            f.extend((k+j,k+(j+1)%n,k+n+(j+1)%n,k+n+j) for j in range(n))
    B.add(v,f,m,True)

def face(points,m):
    B.add(points,[tuple(range(len(points)))],m)

def panel(points,y,d,m):
    # Counterclockwise XZ profile
    n=len(points)
    v=[(x,t,z) for t in (y-d/2,y+d/2) for x,z in points]
    f=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    f.extend([(j,i,n+i,n+j) for i in range(n) for j in [(i+1)%n]])
    B.add(v,f,m)

def text(s,p,h,m='ink',ang=0,scale=.85):
    name=PREFIX+'Type '+s
    cu=bpy.data.curves.new(name,'FONT')
    cu.body=s; cu.size=h; cu.align_x='CENTER'; cu.align_y='CENTER'
    cu.resolution_u=2; cu.space_character=1.04
    cu.materials.append(M[m])
    ob=bpy.data.objects.new(name,cu); col.objects.link(ob)
    ob.matrix_world=world@T@trans(p,(pi/2,ang,0))
    ob.scale.x*=scale


# Timber, patina, paper and enamel

def material(name,c,rough=.5,metal=0,tex=0):
    m=M[name]=bpy.data.materials.new(PREFIX+name)
    m.diffuse_color=(*c,1)
    s=craft.principled(m)
    s.inputs['Base Color'].default_value=(*c,1)
    s.inputs['Roughness'].default_value=rough
    s.inputs['Metallic'].default_value=metal
    if tex:
        nt=m.node_tree
        tc=nt.nodes.new('ShaderNodeTexCoord')
        grain=nt.nodes.new('ShaderNodeVectorMath')
        grain.operation='MULTIPLY'
        grain.inputs[1].default_value=tex
        nt.links.new(tc.outputs['Object'],grain.inputs[0])
        noise=craft._noise(nt,1,4,.3,grain.outputs[0])
        noise.inputs['Distortion'].default_value=.28
        k=craft._math(nt,'MULTIPLY',noise.outputs[0],1.78)
        k=craft._math(nt,'SUBTRACT',k,.39,clamp=True)
        nt.links.new(craft._mix_color(nt,k,tuple((.86 if name in ('china','ivory','gold','satin','silver') else .56)*v for v in c),tuple(min(1,1.32*v+.009) for v in c)),s.inputs['Base Color'])
        nt.links.new(craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',k,.29),rough-.14),s.inputs['Roughness'])
        bump=nt.nodes.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value=.00027
        bump.inputs['Strength'].default_value=.32
        nt.links.new(noise.outputs[0],bump.inputs['Height'])
        nt.links.new(bump.outputs[0],s.inputs['Normal'])
    return m

WOODS=('elm','walnut','honey','oak','oak','elm','oak','rose')
PAPERS=('cream','fawn','ivory','kraft','fawn','news','cream')
CLOTH=('claret','forest','slate','umber','ochre','moss','aubergine','denim','linen')
METALS=('brass','patina','nickel','gold','copper','black')

def materials():
    for name,c in {'elm':(.29,.147,.078),'walnut':(.099,.035,.023),'honey':(.398,.223,.122),'oak':(.205,.083,.032),'rose':(.182,.057,.028),'ebon':(.048,.025,.021),'pear':(.48,.265,.129)}.items():
        material(name,c,.43,0,(6,61,119))
        material(name+'V',c,.409,0,(93,63,6))
    for name,c in zip(CLOTH,[(.256,.058,.044),(.034,.105,.078),(.073,.108,.155),(.141,.068,.052),(.411,.183,.047),(.18,.204,.096),(.135,.054,.084),(.041,.112,.209),(.426,.365,.271)]):
        material(name,c,.71,0,(35,29,31))
    for name,c in {'cream':(.714,.574,.361),'kraft':(.454,.261,.117),'fawn':(.56,.445,.31),'news':(.57,.553,.464),'ivory':(.798,.704,.541),'china':(.81,.769,.66),'dust':(.31,.244,.165)}.items():
        material(name,c,.31 if name=='china' else .72,0,(28,33,29))
    for name,c,r in [('brass',(.703,.453,.173),.325),('gold',(.91,.603,.212),.23),('nickel',(.56,.543,.492),.29),('copper',(.546,.201,.088),.32),('patina',(.306,.185,.075),.36),('steel',(.22,.243,.234),.33),('black',(.053,.049,.047),.33)]:
        material(name,c,r,.69 if name in ('brass','gold') else .82,(39,47,51))
    for name,c,r in [('ink',(.024,.018,.015),.59),('pencil',(.113,.083,.062),.78),('red',(.51,.052,.024),.37),('blued',(.018,.033,.069),.29),('bottle',(.023,.089,.068),.17),('amber',(.141,.046,.012),.165),('cobalt',(.032,.076,.264),.2),('celadon',(.366,.503,.476),.34),('string',(.63,.503,.34),.79)]:
        material(name,c,r)
    material('satin',(.855,.573,.258),.36,.47,(21,86,73))
    material('silver',(.76,.731,.626),.31,.39,(53,51,51))
    material('midnight',(.021,.043,.105),.41,.12,(35,31,29))
    m=material('glass',(.64,.747,.723),.15,.23,(9,11,9))
    craft.principled(m).inputs['Alpha'].default_value=.041


def finish_surfaces():
    """Grain is sampled in metres. The separate end-grain materials run
    front to back on the drawer sides. Scratches and chips are geometry."""
    for name,mat in M.items():
        if name=='glass': continue
        nt=mat.node_tree
        p=craft.principled(mat)
        original=craft._source(nt,p.inputs['Base Color'])
        originalR=craft._source(nt,p.inputs['Roughness'],'VALUE')
        def colour(value): nt.links.new(value,p.inputs['Base Color'])
        def roughness(value): nt.links.new(value,p.inputs['Roughness'])
        def scale(a,s,t=0):
            node=nt.nodes.new('ShaderNodeMath')
            node.operation='MULTIPLY_ADD'
            nt.links.new(a,node.inputs[0]); node.inputs[1].default_value=s
            node.inputs[2].default_value=t
            return node.outputs[0]
        def tint(a,b,mode='MULTIPLY',strength=1):
            node=nt.nodes.new('ShaderNodeMixRGB')
            node.blend_type=mode
            node.inputs[0].default_value=strength
            nt.links.new(a,node.inputs[1]); nt.links.new(b,node.inputs[2])
            return node.outputs[0]
        def texture(scales,seed=0,distort=.19,detail=3):
            tc=nt.nodes.new('ShaderNodeTexCoord')
            vec=nt.nodes.new('ShaderNodeVectorMath')
            vec.operation='MULTIPLY'; vec.inputs[1].default_value=scales
            nt.links.new(tc.outputs['Object'],vec.inputs[0])
            noise=craft._noise(nt,1,detail,seed,vec.outputs[0],rough=.593)
            noise.inputs['Distortion'].default_value=distort
            return noise.outputs[0]
        def bump(height,depth,amount):
            sock=p.inputs['Normal']
            node=nt.nodes.new('ShaderNodeBump')
            node.inputs['Distance'].default_value=depth
            node.inputs['Strength'].default_value=amount
            nt.links.new(height,node.inputs['Height'])
            if sock.is_linked: nt.links.new(sock.links[0].from_socket,node.inputs['Normal'])
            nt.links.new(node.outputs['Normal'],sock)
        def soften(r,n,amount=.25): return craft._math(nt,'ADD',r,scale(n,amount,-.5*amount),clamp=True)
        def coated(weight,rough):
            p.inputs['Coat Weight'].default_value=weight
            p.inputs['Coat Roughness'].default_value=rough
        def speckle(source,lo,hi):
            x=nt.nodes.new('ShaderNodeMapRange')
            nt.links.new(source,x.inputs['Value'])
            x.inputs['From Min'].default_value=lo
            x.inputs['From Max'].default_value=hi
            return x.outputs[0]
        if name.rstrip('VD') in ('elm','walnut','honey','oak','pear','ebon','rose'):
            if name.endswith('V'): dens=(342,215,23)
            elif name.endswith('D'): dens=(171,21,337)
            else: dens=(26,183,349)
            grain=texture(dens,1.34,.095,2)
            pore=speckle(grain,.528,.73)
            wear=texture((26,31,29),.74,.46,4)
            wear.node.name=PREFIX+"Wear"
            flake=speckle(wear,.61,.738)
            grain_col=tint(original,scale(pore,-.68,1.11))
            colour(craft._mix_color(nt,scale(flake,.37),grain_col,(.389,.208,.099)))
            roughness(soften(soften(originalR,grain,.336),wear,.233))
            bump(grain,.00072,.41)
            coated(.149 if name.startswith(('rose','walnut')) else .067,.298)
        elif name in ('gold','nickel','brass','satin','silver','copper','steel','patina'):
            # Copper salts settle in pinpricks and pits. The ridges stay brighter.
            grit=texture((189,217,196),.72,.29,3)
            ox=speckle(grit,.617,.747)
            dark=(.062,.134,.097) if name in ('brass','patina','copper') else (.125,.104,.076)
            var=nt.nodes.new('ShaderNodeNewGeometry').outputs['Random Per Island']
            mottled=tint(original,scale(var,.297,.842))
            colour(craft._mix_color(nt,scale(ox,.74 if name in ('brass','patina') else .41),mottled,dark))
            roughness(soften(originalR,grit,.378))
            bump(ox,.00042,.316)
            if name=='satin': p.inputs['Anisotropic'].default_value=.37
        elif name in CLOTH or name in ('cream','ivory','kraft','fawn','news','dust'):
            grit=texture((221,197,191),3.12,.234,2)
            colour(tint(original,scale(grit,.98,.49)))
            roughness(soften(originalR,grit,.174))
            bump(grit,.00054,.407)
            if name in CLOTH:
                p.inputs['Sheen Weight'].default_value=.169
                p.inputs['Sheen Roughness'].default_value=.66
        elif name in ('bottle','amber','cobalt','celadon','china'):
            vague=texture((47,31,23),.381,.32,3)
            grit=texture((144,193,188),4.76,.59,2)
            colour(tint(original,scale(vague,.574,.723)))
            bump(vague,.00032,.234)
            bump(grit,.00023,.164)
            roughness(soften(soften(originalR,vague,.33),grit,.189))
            coated(.343,.171)


# Clockwork and dial engraving

def animate(ob,fn,frames):
    for f in frames:
        ob.rotation_euler.y=fn(f)
        ob.keyframe_insert('rotation_euler',index=1,frame=f)
    ob.animation_data.action.name=PREFIX+'Beat '+ob.name[6:]
    for fc in ob.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation='LINEAR'

def screw(x,y,z,r=.004,m='brass'):
    disc((x,y,z),r,.0025,m,10)
    box((x,y-.0014,z),(1.57*r,.0004,.29*r),'ink',rot=(0,U(-1.45,1.45),0))

def roman_type(chars,r,a,m):
    """Draw the contrast and wedge serifs of engraved Roman numerals."""
    unit=r*.175
    widths=[.355 if c=='I' else .643 for c in chars]
    pos=-sum(widths)*.5
    with space((0,-.0011,0),(0,a,0)):
        for ch,w in zip(chars,widths):
            with space(o,(0,(pos+.5*w)*unit/(r*.746),0)):
                with space((0,0,.742*r)):
                    def brush(x,z,x2,z2,t):
                        line_ink(x*unit,z*unit,x2*unit,z2*unit,0,t*unit,m)
                    if ch=='I':
                        brush(0,-.48,0,.48,.143)
                        for s in (-1,1): brush(-.126,.467*s,.126,.467*s,.057)
                    elif ch=='V':
                        brush(-.236,.463,0,-.492,.122)
                        brush(-.018,-.5,.246,.48,.06)
                        for s in (-1,1): brush(s*.23-.109,.47,s*.23+.111,.47,.054)
                    else:
                        brush(-.218,.47,.212,-.47,.137)
                        brush(-.224,-.47,.221,.48,.063)
                        for s in (1,-1):
                            for t in (1,-1): brush(s*.214-.106,t*.469,s*.214+.111,t*.469,.049)
            pos+=w

def little_bouquet(r):
    for j in (-1,1):
        for i in range(20):
            a=.06+i*.059
            x=.48*r*j*cos(a); z=.48*r*sin(a)
            line_ink(x,z,.48*r*j*cos(a-.061),.48*r*sin(a-.061),-.0003,r*.011,'forest')
            if i%2: continue
            with space((x,-.00045,z),(0,(pi/2-a)*j,0)):
                for s in (1,-1):
                    face([(0,0,0),(s*r*.037,0,r*.035),(s*r*.091,0,r*.03),(s*r*.03,0,-r*.006)],'forest' if i%3 else 'moss')
        for i in range(3):
            x=(.171-i*.061)*j*r; z=r*(.449+i*.018)
            for k in range(6):
                a=tau*k/6
                disc((x+r*.027*cos(a),-.00074,z+r*.024*sin(a)),r*.018,.00028,('red','claret','aubergine')[i],6)
            disc((x,-.001,z),.017*r,.00024,'ochre',7)

def spare_pattern(i,r):
    if i in (0,4,7,10):
        for j in range(12):
            a=j*tau/12
            text(str(j+12 if j else 24),(.514*r*sin(a),-.0011,.514*r*cos(a)),r*.125,'claret' if i!=4 else 'cream')
        arc_ink(0,0,.412*r,-.0006,.0014,'patina')
        pen('8 JOURS',(0,-.0012,r*.219),.062*r,'pencil',0,0)
    elif i==2:
        # A scrap of a hand-painted wedding clock, with a subsidiary ring
        little_bouquet(r)
        text('Besançon',(0,-.0009,r*.227),.128*r,'ink',-.043)
        arc_ink(0,-.331*r,.185*r,-.0007,.0021,'patina')
        arc_ink(0,-.331*r,.161*r,-.00063,.0008,'pencil')
        with space((0,-.00068,-.331*r)):
            for k in range(30):
                with space(o,(0,k*tau/30,0)):
                    line_ink(0,.134*r,0,.163*r,-.00009,.00152 if k%5==0 else .00074,'forest')
            disc(o,.017*r,.0004,'black',8)
        for s in (-1,1):
            disc((s*r*.354,-.0008,-.138*r),.052*r,.0012,'patina',18)
            disc((s*r*.354,-.00158,-.138*r),.037*r,.00082,'ink',14)
            arc_ink(s*.354*r,-.138*r,.059*r,-.00094,.00112,'cream')
    elif i==6:
        for j in range(12):
            with space(o,(0,(j+.5)*pi/6,0)):
                star((0,-.00062,.723*r),r*.026,4,0,'brass','gold')
                line_ink(-.004,.542*r,0,.605*r,-.0007,.00164,'copper')
                line_ink(.004,.542*r,0,.605*r,-.0007,.00164,'copper')
        arc_ink(0,0,r*.532,-.00071,r*.017,'brass')
        arc_ink(0,0,r*.137,-.00071,r*.01,'patina')
        for j in range(36):
            with space(o,(0,tau*j/36,0)):
                face([(0,-.00066,.166*r),(.017*r,-.00066,.466*r),(-.017*r,-.00066,.466*r)],'satin')
        pen('PARIS',(0,-.00094,r*.303),.082*r,'ink',0,0)
    else:
        # Fixing holes for the pins and a narrow beaded border
        for j in range(4):
            a=(.5+j)*pi/2
            disc((r*.847*sin(a),-.00077,r*.847*cos(a)),.017*r,.0004,'brass',8)
        arc_ink(0,0,r*.574,-.00072,r*.012,'patina')

def chip(r):
    p=[(-.062,.939),(-.036,.918),(-.021,.883),(-.007,.866),(.023,.857),(.048,.87),(.061,.919),(.089,.942)]
    v=[(r*(x+U(-.017,.017)),-.00159,r*(z+U(-.014,.011))) for x,z in p]
    face(v,'pencil')
    for x,_,z in v[1:-1]:
        disc((x,-.00175,z),U(.0011,.003),.0004,pick(('pencil','patina','umber','copper')),7)
    for j in range(11):
        t=U(-.134,.141)
        disc((t*r,-.0014,r*U(.812,.927)),U(.00048,.0016),.0004,pick(('pencil','patina','umber')),6)

def crack(r):
    k=U(0,.043)
    z=.928; x=0
    for i in range(9):
        a,b=x,z
        x+=U(-.038,.041)-k; z-=U(.03,.064)
        line_ink(a*r,b*r,x*r,z*r,-.00147,.00121-i*.000054,'umber')
        if i in (2,6):
            line_ink(a*r,b*r,(a+.033)*r,(b-.08)*r,-.00146,.00081,'umber')
            line_ink((a+.033)*r,(b-.08)*r,(a+.102)*r,(b-.131)*r,-.00146,.0007,'pencil')

def carriage_trim(w,h,d,i):
    for s in (1,-1):
        for j in (1,-1):
            x=s*.437*w
            for f in (.164,.203,.812,.855):
                cyl((x,j*.486*d,f*h),.058*w,.004,'patina' if f<.2 else 'brass',14)
        # bevelled rectangular side glass
        box((.454*w*s,0,h*.512),(.003,d*.712,h*.607),'midnight',.0014)
        with space((.457*w*s,0,h*.525),(0,0,s*pi/2)):
            for j in (0,1):
                disc((0,-.001,.029*j-.019),w*(.146 if j else .184),.003,'patina',16)
                ring((0,-.004,.029*j-.019),w*(.126 if j else .169),.002,'gold',16,rx,4)
                screw(0,-.004,.029*j-.019,.004)
            box((0,-.004,.002),(.013,.009,.086),'brass',.00084)
            box((0,-.009,0),(.697*d,.002,.526*h),'glass',.00069)
        disc((s*.267*w,-d*.507,.961*h),w*.037,.004,'patina',10)
        cyl((s*.271*w,0,h*.982),w*.051,h*.054,'gold',14)
    with space((0,-d*.5-.002,h*.519)):
        box((0,.0016,-.015),(w*.796,.006,.621*h),'ebon' if i==2 else 'satin',.002)
        for s in (-1,1):
            for t in (-1,1):
                x=s*.311*w; z=t*.255*h
                flower((x,-.003,z),.064*w,'gold',6)
        if i<3:
            box((0,-.005,-.318*h),(.408*w,.012,.093*h),'walnut',.001)
            box((0,-.012,-.318*h),(.373*w,.003,.077*h),'ivory',.0007)
            pen(('8 JOURS','SONNERIE','ANCRE')[i],(0,-.014,-.318*h),w*.042,'ink',0,0)

def gear(radius,j,show):
    spokes=(3,2,3,3,2)[j]
    n=(33,21,34,23,15)[j]
    ring(o,radius*.924,radius*.079,('satin','patina','gold','brass','copper')[j],28,rx,5)
    if show:
        for i in range(n):
            with space(o,(0,i*tau/n,0)):
                a=radius*(.31*tau/n)
                panel([(-a,.937*radius),(a,.937*radius),(a*.669,1.118*radius),(-a*.669,1.118*radius)],0,.0033,'brass' if j%2==0 else 'gold')
    for t in range(spokes):
        box(o,(.145*radius,.003,1.81*radius),('satin','patina','brass','gold','copper')[j],rot=(0,(t+j*.159)*pi/spokes,0))
    disc((0,.019,0),.0027,.047,'steel',10)
    disc(o,radius*.238,.009,'gold',12)
    disc((0,-.005,0),radius*.153,.006,'black',10)
    if show:
        screw(0,-.009,.0001,min(radius*.123,.0042),'nickel')
        ring((0,-.0045,0),radius*.252,.0013,'patina',12,rx,4)

def escapement(r):
    with space((0,-.033,.011)):
        # stepped bridge and slotted adjustable stop
        wire([(-.61*r,0,-.765*r),(-.414*r,0,-.385*r),(-.107*r,0,-.092*r),(-.127*r,0,.077*r),(-.25*r,0,.206*r),(-.32*r,0,.27*r),(-.497*r,0,.578*r)],.0034,'steel',6)
        for a,b in [(-.61,-.765),(-.32,.27),(-.497,.578)]:
            disc((a*r,0,b*r),.007,.006,'gold',10)
            screw(a*r,-.003,b*r,.0036,'black')
        box((.317*r,0,-.479*r),(.043,.006,.008),'steel',.001,(0,-.419,0))
        disc((.102*r,0,-.544*r),.009,.008,'brass',12)
        screw(.102*r,-.005,-.544*r,.005,'blued')

def advance_seconds(ob,big,phase,offset,style):
    """An anchor step at each centre passage of the long pendulum.
    The portable clocks have faster balance escapements with staggered phases.
    The tiny recoil takes a fraction of a frame and is stored in the action.
    """
    beat=PERIOD/2 if big else CARRIAGE_BEATS[(style-1)%len(CARRIAGE_BEATS)]
    tick=CROSS if big else offset%beat
    step=beat*tau/(60*base.FPS)
    for n in range(-2,math.ceil(base.FRAMES/beat)+2):
        f=tick+n*beat
        angle=phase+n*step
        for delta,factor in ((-.31,0),(.235,1.071),(.912,1)):
            ob.rotation_euler.y=angle+step*factor
            ob.keyframe_insert('rotation_euler',index=1,frame=f+delta)
    action=ob.animation_data.action
    action.name=PREFIX+'Pallets '+ob.name[6:]
    for fc in action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation='LINEAR'

def clock_face(r,style=0,run=False):
    big=r>.14
    n=96 if big else 48
    dial=('china','cream','news','celadon','ivory','ebon','linen','fawn')[style%8]
    ink='ivory' if dial=='ebon' else 'ink'
    rim=('gold','brass','nickel','patina','copper')[style%5]
    disc((0,.012,0),r,.018,rim,n)
    disc((0,.002,0),r*.96,.004,dial,n)
    ring((0,-.001,0),r*.966,.032*r,rim,n)
    ring((0,-.0005,0),r*.908,.005*r,ink,n,rx,3)
    ring((0,-.0004,0),r*.631,.006*r,rim,n,rx,3)
    roman='XII I II III IIII V VI VII VIII IX X XI'.split()
    for i in range(60):
        a=tau*i/60
        with space(o,(0,a,0)):
            R=.051 if i%5==0 else .023
            line_ink(0,.903*r,0,(.903-R)*r,-.00091,r*(.023 if i%5==0 else .009),ink)
        if i%5==0:
            j=i//5
            if style%2==0:
                roman_type(roman[j],r,a,ink)
            else:
                text(str(j or 12),(r*.75*sin(a),-.001,r*.75*cos(a)),r*(.232 if style==3 else .26),ink,0,.795 if style==3 else .91)
    if big:
        for x,z in [(-.071,-.029),(.071,-.029),(0,-.083)]:
            disc((x,-.002,z),.010,.004,'brass')
            disc((x,-.004,z),.0072,.002,'ink')
            box((x,-.006,z),(.007,.003,.007),'steel',.001,(0,.3,0))
        dial_detail(r)
        extra_engraving(r)
    if run:
        minute=41 if big else [45,39,46,49,43][style%5]
        for i,a in enumerate([(11+minute/60)*tau/12,minute*tau/60]):
            L=r*(.59 if i==0 else .86); w=r*(.033 if i==0 else .022)
            with space((0,-.0045-.003*i,0),(0,a,0)):
                panel([(-w*.45,-L*.16),(w*.45,-L*.16),(w*.54,L*.42),(1.55*w,L*.58),(w*.44,L*.68),(0,L),(-w*.44,L*.68),(-1.55*w,L*.58),(-w*.54,L*.42)],0,.0019,'blued')
                ring((0,-.0002,L*.7),w*1.64,w*.42,'blued',16)
        phase=U(-3,3)
        offset=rng.randrange(24)
        with batch('Deadbeat seconds',(0,-.010,0)) as sec:
            c=('red','merlot','red','midnight','blued','satin')[style]
            w=.017*r if big else .026*r
            box((0,0,.302*r),(w,.0013,r*1.096),c)
            ring((0,0,-r*.185),.047*r,.013*r,c,16)
            if style in (0,1,3):
                panel([(-.027*r,.701*r),(0,.682*r),(.027*r,.701*r),(0,.839*r)],-.00017,.0012,c)
            if style in (1,4,5):disc((0,0,-.185*r),.032*r,.0016,'satin',10)
            if style==3: disc((0,-.00065,.799*r),.031*r,.0018,'red',12)
        advance_seconds(sec.ob,big,phase,offset,style)
        disc((0,-.012,0),.058*r,.004,'blued',20)
        screw(0,-.014,0,.033*r,'gold')
    else:
        disc((0,-.0015,0),r*.059,.003,'ink',12)
        ring((0,-.002,0),r*.061,r*.013,rim,16)


# Longcase, brasswork and marquetry

def pendulum():
    with batch('Lyre pendulum',(0,.129,1.98)) as bob:
        for i in range(-3,4):
            cyl((i*.011,0,-.394),.004 if i%2 else .005,.834,'nickel' if i%2 else 'brass',10)
        for z in (-.25,-.425,-.701):
            box((0,0,z),(.095,.022,.026),'gold',.003)
            for i in (-1,1):
                screw(.034*i,-.011,z,.004,'blued')
            box((0,-.0115,z),(.042,.001,.011),'satin',.0004)
        for s in (-1,1):
            wire([(s*(.042+.011*cos(j*pi/11)),-.002,-.708-j*.0044) for j in range(23)],.0035,'gold')
            wire([(s*(.041+.022*sin(j*pi/43)),-.002,-.426-j*.00638) for j in range(44)],.003,'brass')
        cyl((0,0,-.929),.005,.236,'brass')
        cyl((0,0,-1.03),.015,.017,'gold')
        with space((0,0,-.913)):
            lathe(o,[(-.021,.025),(-.014,.092),(-.003,.114),(.002,.116),(.009,.111),(.018,.093),(.024,.052),(.027,.009)],'satin',80,rx)
            for r,y,w,m in [(.107,-.011,.004,'brass'),(.10,-.016,.0018,'patina'),(.051,-.024,.002,'brass')]:
                ring((0,y,0),r,w,m,72)
            pendulum_relief()
        beat_index()
    animate(bob.ob,lambda f: ARC*sin((f-CROSS)*tau/PERIOD),range(-2,125))

def weights():
    for j,x in enumerate((-.119,-.015,.111)):
        z=(1.386,1.545,1.447)[j]
        lathe((x,.214,z),[(-.111,.021),(-.103,.029),(-.097,.031),(-.092,.029),(.092,.029),(.097,.031),(.103,.029),(.112,.02)],'satin')
        for t in (-.09,.09):
            ring((x,.214,z+t),.029,.002,'gold',20,o)
        ring((x,.214,z+.119),.011,.002,'gold',12)
        line((x,.214,z+.129),(x,.214,1.81),.003,'gold')
        weight_detail(x,z,j)
        chain(x+.033,.24,.669+j*.082,1.8)

def longcase():
    a,b,f,_=base.LONGCASE_XY
    with batch('Comtoise',( (a+b)/2,f,base.FLOOR)):
        for z,w,d,h,m in [(.055,.49,.34,.11,'ebon'),(.115,.512,.384,.05,'walnut'),(.325,.462,.345,.38,'rose'),(.52,.49,.363,.041,'ebon'),(.551,.472,.36,.028,'walnut'),(.581,.451,.347,.044,'rose'),(1.745,.455,.354,.067,'rose'),(1.794,.503,.38,.046,'ebon'),(2.015,.457,.304,.413,'rose'),(2.24,.501,.368,.046,'walnut')]:
            box((0,.203,z),(w,d,h),m,.004)
        box((0,.344,1.15),(.416,.043,1.16),'ebonV',.004)
        for s in (-1,1):
            box((s*.195,.179,1.156),(.025,.312,1.119),'walnutV',.003)
            box((s*.184,.025,1.156),(.051,.031,1.12),'roseV',.003)
            box((s*.161,.022,1.156),(.008,.019,1.12),'satin',.002)
            lathe((s*.213,.032,2.015),[(-.201,.022),(-.177,.024),(-.169,.019),(-.151,.016),(.151,.016),(.172,.021),(.189,.025),(.201,.022)],'ebonV')
        with local_stream(61):
            clock_glazing()
            case_wear()
            clock_dust()
        case_fittings()
        spandrels()
        moon_bonnet()
        pilasters()
        marquetry()
        pendulum()
        weights()
        with space((0,.029,2.019)):
            clock_face(.191,0,True)

        panel([(-.229,2.24),(.229,2.24)]+[(.229*cos(i*pi/36),2.24+.14*sin(i*pi/36)) for i in range(1,36)],.205,.325,'rose')
        wire([(.239*cos(i*pi/48),.036,2.241+.14*sin(i*pi/48)) for i in range(49)],.015,'ebon',10)

def flower(p,r,m='gold',leaves=8):
    """Pressed rosette with ridged petals and bead."""
    with space(p):
        for i in range(leaves):
            with space(o,(0,i*tau/leaves,0)):
                a=r*2.36/leaves
                v=[(-a*.29,0,.145*r),(a*.93,0,.605*r),(.68*a,0,.846*r),(0,0,r),(-.74*a,0,.843*r),(-a,0,.581*r),(0,-r*.24,.653*r)]
                B.add(v,[(i,(i+1)%6,6) for i in range(6)],m)
        lathe(o,[(0,r*.24),(.16*r,r*.239),(.29*r,.119*r)],'gold',10,rx)

def star(p,r,points=8,ang=0,m='gold',m2='brass'):
    with space(p,(0,ang,0)):
        v=[(0,-.16*r,0)]
        for i in range(2*points):
            a=i*pi/points; k=(.34 if i%2 else 1)*r
            v.append((k*cos(a),0,k*sin(a)))
        for j,mat in enumerate((m,m2)):
            B.add(v,[(0,i+1,(i+1)%(2*points)+1) for i in range(j,2*points,2)],mat)

def fan_curve(center,r,ratio,start,stop,y,w,m='gold',n=32):
    wire([(center[0]+r*cos(t),y,center[1]+r*ratio*sin(t)) for t in (start+(stop-start)*i/n for i in range(n+1))],w,m,6)

def scroll(p,r,a,hand=1,m='gold'):
    # A pair of chased volutes
    with space(p,(0,a,0)):
        wire([(r*(1-j*.0285)*cos(j*.3165),-.001*sin(.825*j),hand*r*(1-j*.0285)*sin(j*.3165)) for j in range(28)],r*.088,m,4)
        disc((0,-.0008,0),r*.17,r*.174,'brass',12)

def spandrels():
    box((0,.048,2.019),(.397,.014,.395),'patina',.003)
    box((0,.039,2.019),(.391,.007,.39),'ebon',.002)
    for i in range(4):
        with space((0,.028,2.019),(0,i*pi/2,0)):
            box((0,0,.194),(.392,.009,.006),'gold',.001)
            with space((.159,0,.16)):
                disc(o,.032,.011,'brass',20)
                ring((0,-.006,0),.028,.002,'gold',24)
                flower((0,-.0065,0),.027,'gold',10)
                for j in range(2):
                    with space(o,(0,j*pi/2,0)):
                        if not j:
                            scroll((-.054,-.002,.014),.016,.36,-1)
                            scroll((-.087,-.001,.022),.009,.031,1,'brass')
                        else:
                            scroll((.051,-.003,.015),.016,2.78,1)
                            scroll((.084,-.001,.022),.009,pi,-1,'brass')
                star((.026,-.004,.024),.011,4,.04)
    # Beaded gadroon around the face
    for i in range(80):
        with space((0,.019,2.019),(0,i*tau/80,0)):
            lathe((0,0,.19),[(0,.0045),(.003,.004),(.005,.002)],'gold',7,rx)
    ring((0,.011,2.019),.192,.003,'brass',96)

def finial(x,z,h):
    profile=[(0,.125),(.043,.152),(.098,.149),(.147,.076),(.189,.072),(.23,.126),(.277,.165),(.392,.211),(.507,.202),(.636,.131),(.677,.079),(.744,.129),(.781,.122),(.842,.066),(.9,.055),(1,.008)]
    lathe((x,.143,z),[(a*h,b*h) for a,b in profile],'brass',20)
    ring((x,.143,z+.39*h),.208*h,.014*h,'gold',20,o)

def moon_bonnet():
    # Starry arch, a hammered copper sun and a silver crescent over the horizon
    with batch('The two skies'):
        panel([(.221*cos(j*pi/48),2.248+.114*sin(j*pi/48)) for j in range(49)],.035,.013,'midnight')
        for radius,height,y,w,m in [(.231,.139,.018,.004,'gold'),(.214,.116,.021,.006,'walnut'),(.207,.11,.019,.0025,'gold'),(.197,.103,.022,.0018,'brass')]:
            fan_curve((0,2.251),radius,height/radius,0,pi,y,w,m,48)
        for i in range(29):
            a=.15+i*(pi-.3)/28
            x,z=.211*cos(a),2.251+.114*sin(a)
            disc((x,.014,z),.003,.004,'gold',8)
        # twin curved horizon arcs, gilt hand painted hills
        for j in (0,1):
            s=-1 if j==0 else 1
            panel([(s*.111+.079*cos(i*pi/20),2.25+.036*sin(i*pi/20)) for i in range(21)],.020,.006,'forest')
            fan_curve((s*.111,2.25),.08,.46,0,pi,.015,.0022,'brass')
        disc((0,.021,2.287),.053,.007,'copper',40)
        ring((0,.017,2.287),.051,.002,'gold',40)
        disc((0,.016,2.287),.046,.003,'midnight',40)
        disc((-.004,.012,2.291),.037,.004,'silver',40)
        disc((.009,.009,2.299),.035,.002,'midnight',40)
        star((.016,.007,2.295),.014,6,.15)
        for i,(x,z,r) in enumerate([(-.164,.032,.006),(-.135,.043,.009),(-.089,.066,.011),(-.065,.049,.005),(-.115,.061,.004),(-.054,.081,.006),(.071,.068,.011),(.108,.052,.007),(.127,.046,.006),(.163,.031,.004),(.143,.033,.003),(.029,.094,.004)]):
            star((x,.021,2.25+z),r,5,i*.316)
        for zz,w,m,d in [(2.214,.473,'brass',.008),(2.234,.506,'ebon',.009),(2.243,.516,'rose',.012),(2.254,.501,'gold',.004)]:
            box((0,.011,zz),(w,.014,d),m,.0017)
        for i in range(-15,16):
            box((i*.0155,.012,2.223),(.009,.016,.012),'oak',.001)
        for s in (-1,1):
            finial(s*.207,2.284,.132)
            box((s*.205,.147,2.27),(.065,.193,.03),'ebon',.002)
        finial(0,2.369,.174)

def pilasters():
    with batch('Gilded hood columns'):
        for side in (-1,1):
            with space((side*.213,.033,2.015)):
                for z,r,h,m in [(-.179,.026,.015,'brass'),(-.164,.022,.008,'gold'),(-.151,.019,.006,'brass'),(.144,.019,.008,'brass'),(.157,.022,.014,'gold'),(.172,.025,.007,'brass'),(.182,.026,.009,'gold')]:
                    lathe((0,0,z),[(-h/2,r-.0017),(-.32*h,r),(.32*h,r),(.5*h,r-.0017)],m,24)
                for i in range(12):
                    cyl((cos(i*tau/12)*.016,sin(i*tau/12)*.016,0),.002,.286,'honeyV',7)

def dial_detail(r):
    # fine chapter ring, lines imitating engine turning on the centre
    ring((0,-.0006,0),r*.852,.00083,'ink',96,rx,4)
    ring((0,-.0006,0),r*.599,.001,'brass',96,rx,4)
    disc((0,-.00058,0),r*.585,.001,'satin',96)
    for i in range(3):
        ring((0,-.0012,0),(.22+i*.14)*r,.0007,'patina',72,rx,3)
    for i in range(48):
        with space((0,-.00135,0),(0,tau*i/48,0)):
            face([(-.0009,0,.032),(.00086,0,.032),(.004,.00001,.105)],'brass')
    for i in range(12):
        with space(o,(0,tau*(i+.5)/12,0)):
            star((0,-.001,.752*r),.0058,4,pi/4,'pencil','ink')
    # A porcelain calendar register inset above the centre
    with space((0,-.002,.066)):
        disc(o,.034,.0009,'ivory')
        ring((0,0,0),.034,.0015,'brass')
        for i in range(31):
            with space(o,(0,i*tau/31,0)):
                box((0,-.00061,.029),(.0015,.00022,.005 if i%5==0 else .0024),'ink')
        for j,(x,z) in enumerate(((0,.021),(.021,0),(0,-.021),(-.021,0))):
            text(str([31,8,16,23][j]),(x,-.0009,z),.011)
        box((.006,-.00148,-.009),(.0026,.00076,.032),'blued',rot=(0,-.61,0))
        disc((0,-.0021,0),.003,.001,'brass',10)
    for s in (-1,1):
        with space((s*.071,-.002,-.029)):
            ring(o,.012,.0023,'gold',20)
    with space((0,-.0018,-.049)):
        box(o,(.078,.0014,.026),'ebon',.001)
        box((0,-.00096,0),(.074,.00084,.022),'ivory')
        text('COMTÉ',(0,-.00161,.0004),.018,'ink',0,.92)

def marquetry():
    with batch('Trunk and plinth'):
        # deep stepped plinth with inlaid banding and veneer panel
        box((0,.023,.32),(.399,.019,.327),'walnut',.005)
        box((0,.013,.32),(.358,.016,.286),'elmV',.004)
        for s in (-1,1):
            for t in (-1,1):
                with space((0,.007,.32),(0,0,0)):
                    if s==1:
                        box((t*.161,0,0),(.005,.005,.252),'pearV',.0007)
                        box((t*.152,0,0),(.0021,.005,.236),'walnutV')
                    else:
                        box((0,0,t*.125),(.326,.005,.005),'pear',.0007)
                        box((0,0,t*.117),(.303,.005,.0021),'walnut')
                flower((t*.138,.0068,.32+.103*s),.019,'walnut',6)
            for x,m,w in [(.171,'pearV',.0025),(.177,'walnutV',.004),(.194,'pearV',.003),(.203,'ebonV',.007)]:
                box((s*x,.009,1.157),(w,.006,1.123),m,.001)
            for z in (.669,1.633):
                box((s*.184,.01,z),(.051,.014,.106),'ebonV',.002)
                flower((s*.184,.0075,z),.021,'brass')
            for z in (1.374,.879):
                if s==1:
                    cyl((s*.208,.013,z),.008,.076,'gold',16)
                    for delta in (-.041,.041,0):
                        cyl((s*.208,.013,z+delta),.0088,.005,'patina',16)
        disc((0,.0043,.32),.102,.002,'walnut',64)
        ring((0,.003,.32),.102,.002,'pear',60)
        ring((0,.003,.32),.096,.001,'honey',60)
        for j in range(24):
            with space((0,.0029,.32),(0,j*tau/24,0)):
                face([(-.011,0,.079),(0,0,.068),(.011,0,.079),(0,0,.091)],'pear' if j%2 else 'elm')
        # Glossy, flat cut inlay
        for j in range(8):
            with space((0,.0028,.32),(0,j*tau/8,0)):
                face([(0,0,0),(.016,0,.03),(0,0,.071)],'oak')
                face([(0,0,.071),(-.016,0,.03),(0,0,0)],'pear')
        for z,w,h,m in [(.052,.5,.018,'walnut'),(.084,.502,.008,'honey'),(.136,.507,.007,'elm'),(.149,.47,.012,'ebon'),(.493,.466,.008,'elm'),(.534,.458,.011,'oak'),(.562,.46,.008,'ebon'),(.596,.45,.009,'honey'),(1.714,.441,.018,'ebon'),(1.729,.453,.007,'elm'),(1.747,.463,.015,'walnut'),(1.763,.477,.009,'honey'),(1.78,.505,.007,'gold'),(1.81,.51,.009,'elm')]:
            box((0,.013,z),(w,.019,h),m,.0023)
        # shoulder and lower window cutouts
        for end,z in [(1,.596),(-1,1.726)]:
            with space((0,.028,z),(0,pi if end<0 else 0,0)):
                contour=[(.16*cos(pi*j/48),.111-.103*sin(pi*j/48)) for j in range(49)]
                panel([(-.16,-.008),(.16,-.008)]+contour,0,.024,'walnut')
                wire([(x,-.01,t) for x,t in contour],.004,'brass',6)
                for s in (-1,1):
                    scroll((s*.131,-.014,.023),.017,pi/2,s,'brass')
        with space((-.184,.009,1.184)):
            panel([(-.013,-.032),(.013,-.032),(.017,.021),(0,.042),(-.017,.021)],0,.007,'brass')
            disc((0,-.004,0),.007,.002,'ink',16)
            box((0,-.005,-.007),(.006,.002,.017),'ink')
            screw(0,-.004,.024,.003)

def pendulum_relief():
    # Engraved and chased radial shell, like the bonnet
    for i in range(36):
        with space(o,(0,i*tau/36,0)):
            v=[(-.006,-.0238,.059),(0,-.0247,.049),(.006,-.0238,.059),(0,-.019,.091),(0,-.028,.067)]
            B.add(v,[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],'satin' if i%2==0 else 'gold')
    for r,y,m,w in [(.043,-.025,'gold',.002),(.085,-.02,'patina',.0016),(.093,-.018,'gold',.003)]:
        ring((0,y,0),r,w,m,64)
    disc((0,-.025,0),.041,.004,'midnight',48)
    star((0,-.028,0),.039,12,0,'gold','satin')
    lathe((0,-.033,0),[(0,.012),(.005,.011),(.009,.004)],'gold',24,rx)
    for i in range(32):
        a=i*tau/32
        lathe((.106*sin(a),-.014,.106*cos(a)),[(0,.0035),(.002,.003),(.003,.0016)],'gold',7,rx)

def glazing_materials():
    # Thin silvered reflections only on the ground glass arrises. Keep the
    # centre clear, lightly cloud it, avoid a second lamp shadow in the case.
    for name,alpha,colr,rough,metal in [('edgeGlass',.245,(.484,.581,.571),.143,.381),
                ('hairline',.224,(.745,.706,.548),.332,.247),
                ('bloom',.082,(.804,.744,.614),.509,.034)]:
        m=material(name,colr,rough,metal)
        craft.principled(m).inputs['Alpha'].default_value=alpha
    m=M['glass']
    nt=m.node_tree
    p=craft.principled(m)
    mist=craft._noise(nt,8.5,3)
    factor=craft._math(nt,'MULTIPLY',mist.outputs[0],.077)
    path=nt.nodes.new('ShaderNodeLightPath')
    normal=craft._math(nt,'SUBTRACT',1.,path.outputs['Is Shadow Ray'])
    nt.links.new(craft._math(nt,'MULTIPLY',normal,factor),p.inputs['Alpha'])


def pane_residue():
    # Generate a small linear-density mask in the exact coordinates of the
    # door glass. Residue is part of its BSDF, with no additional glazing.
    import numpy as np
    w,h=468,1469
    gen=np.random.default_rng(SEED+972)
    X=np.linspace(-.18,.18,w,dtype=np.float32)[None,:]
    Z=np.linspace(.59,1.72,h,dtype=np.float32)[:,None]
    grain=gen.random((h,w),dtype=np.float32)
    clip=lambda a:np.clip(a,0,1)
    edge=np.minimum(np.minimum(.152-abs(X),Z-.691+.088*np.sqrt(clip(1-(X/.151)**2))),1.621-Z+.09*np.sqrt(clip(1-(X/.152)**2)))
    patina=.023+.022*grain+.011*np.sin(43*X+8*Z+1.3*np.sin(22*Z))
    patina+=np.exp(-np.maximum(0,edge)*71)*(.03+.036*grain)
    patina+=clip(1-edge*149)*clip((grain-.812)*5)*.178
    # Finger and thumb streaks concentrated beside the latch and hinges
    for j,(x,z,r,t) in enumerate([(-.136,1.229,.013,-.48),(-.123,1.18,.018,-.61),(-.137,1.135,.011,-.41),
                (-.119,1.089,.013,-.72),(.121,1.527,.012,.84),(.103,1.558,.011,.44),
                (.132,.802,.016,.68),(.125,.755,.012,.35),(-.098,.778,.011,-.56)]):
        i0=max(0,round((x+.18-.06)*w/.36));i1=min(w,i0+160)
        j0=max(0,round((z-.59-.064)*h/1.13));j1=min(h,j0+170)
        q=grain[j0:j1,i0:i1]
        a=(X[:,i0:i1]-x)/r;b=(Z[j0:j1]-z)/r
        u=cos(t)*a+sin(t)*b;v=cos(t)*b-sin(t)*a
        u+=.099*np.sin(2.58*v+j)
        reach=np.sqrt(u**2+(v*.661)**2)
        whorl=np.hypot(u+.29*np.sin(v*1.93+j*.19),.71*v-.18*np.cos(3*u))
        ridges=(.51+.49*np.sin(whorl*(39+j%4)+j))**2
        touch=clip((1.09-reach)*2.86)*(.028+.09*ridges+.096*q*q)
        drag=clip(1.21-np.abs(u))*clip(1-np.abs(v-1.)*.358)*(.02+.041*q)*(.5+.5*np.sin(u*29))
        patina[j0:j1,i0:i1]+=(touch+drag)*(.216+.396*q)*(.8+.2*np.sin(8*u+v))
    # The last wipe was a sweep of a chamois. Leave broken edges to the arcs.
    for x,z,rad in [(-.37,1.24,.52),(.207,1.193,.378),(-.16,.832,.229)]:
        d=np.hypot(X-x,Z-z)-rad
        patina+=clip(1-abs(d)*65)*clip(np.sin(918*d))**6*(.018+.064*grain)
    patina+=clip((grain-.9962)*400)*(.082+clip(.6-edge*6)*.25)
    pixels=np.ones((h,w,4),dtype='f')
    pixels[:,:,:3]=clip(patina)[:,:,None]
    image=bpy.data.images.new(PREFIX+'Residue',width=w,height=h,alpha=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    image.pack()
    mat=material('oldpane',(.625,.679,.647),.189,.18)
    p=craft.principled(mat)
    nt=mat.node_tree
    tex=nt.nodes.new('ShaderNodeTexImage');tex.image=image;tex.extension='EXTEND'
    tc=nt.nodes.new('ShaderNodeTexCoord')
    xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'],xyz.inputs[0])
    uv=nt.nodes.new('ShaderNodeCombineXYZ')
    for i,(axis,off,sc) in enumerate([('X',.18,.36),('Z',-.59,1.13)]):
        nt.links.new(craft._math(nt,'DIVIDE',craft._math(nt,'ADD',xyz.outputs[axis],off),sc),uv.inputs[i])
    nt.links.new(uv.outputs[0],tex.inputs['Vector'])
    path=nt.nodes.new('ShaderNodeLightPath')
    nt.links.new(craft._math(nt,'MULTIPLY',tex.outputs['Color'],craft._math(nt,'SUBTRACT',1.,path.outputs['Is Shadow Ray'])),p.inputs['Alpha'])
    nt.links.new(craft._math(nt,'ADD',tex.outputs['Color'],.139),p.inputs['Roughness'])

def settled_dust():
    # To preserve the gleam on working parts, add this only to the joinery.
    # The threshold on world normal leaves a narrow rim on the eased edges.
    for name in ('walnut','oak','rose','ebon','elm','honey','pear','elmD','honeyD','walnutV','roseV','oakV'):
        m=M[name];nt=m.node_tree; p=craft.principled(m)
        geo=nt.nodes.new('ShaderNodeNewGeometry')
        xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(geo.outputs['Normal'],xyz.inputs[0])
        upward=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',xyz.outputs['Z'],.46),2.84,True)
        # Use the same worn patches as the joinery, without another noise lookup.
        n=nt.nodes[PREFIX+'Wear']
        load=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',n.outputs[0],.446),6.18,True)
        d=craft._math(nt,'MULTIPLY',upward,craft._math(nt,'MULTIPLY',.365,load))
        for s,v in [('Base Color',(.47,.431,.367)),('Roughness',(.974,)*3)]:
            original=craft._source(nt,p.inputs[s],'RGBA' if s=='Base Color' else 'VALUE')
            nt.links.new(craft._mix_color(nt,d,original,v),p.inputs[s])

def dusty_rim(left,right,y,h,degree):
    # Grains caught in the crevice and small strips of dry whitening on the lip.
    for j in range(degree):
        u=U(0,1)
        x=left+(right-left)*(u if j%2 else (1-cos(u*pi))*.5)
        z=h-U(.00074,.0034)
        w=U(.0017,.018 if j%8 else .038)
        ht=U(.00047,.00196)
        end=min(x+w,right+.0003)
        w=end-x
        face([(x,y,z),(x+w*.23,y,z-ht*.43),(end,y,z+ht*.18),(x+.75*(end-x),y,z+ht),(x+.11*(end-x),y,z+.84*ht)],
             pick(('dust','dust','honey','linen','elm','walnut','fawn')))
        if j%3==0:
            r=U(.00053,.00181)
            face([(x-r,y,z-.003),(x,y,z-.003-r),(x+r,y,z-.003+.5*r),(x,y,z-.003+r)],pick(('dust','linen','cream')))

def clock_dust():
    with batch('Last polishing'), local_stream(1117):
        for z,h,w in [(.052,.018,.5),(.084,.008,.502),(.136,.007,.507),(.149,.012,.47),(.493,.008,.466),(.534,.011,.458),
                      (.562,.008,.46),(.596,.009,.45),(1.714,.018,.441),(1.729,.007,.453),
                      (1.747,.015,.463),(1.763,.009,.477),(1.78,.007,.505),(1.81,.009,.51)]:
            dusty_rim(-w*.495,w*.485,.00329,z+h*.5-.0013,43)
        for z,h,w in [(2.214,.008,.473),(2.234,.009,.506),(2.243,.012,.516),(2.254,.004,.501)]:
            dusty_rim(-w*.488,w*.487,.00383,z+h*.5-.00026,37)
        for i in range(27):
            z,y=pick([(.043,.00325),(.09,.0032),(.143,.0107),(.148,.00329),(.174,.01333),(.191,.00467)])
            x=pick((-1,1))*U(.037,.191)
            if z==.191:x*=.76
            w=U(.007,.058)
            with space((x,y,z),(0,U(-.214,.169),0)):
                for j in range(6):
                    u=U(-.4,.1)*w; a=U(-.005,.0049)
                    line_ink(u,a,u+U(.33,.65)*w,a+U(.0008,.0028),-.00005,U(.00068,.00221),pick(('pear','dust','elm','walnut','honey')))
        for z in (.052,.136,.149,.596,1.718,1.812):
            for s in (1,-1):
                with space((s*U(.182,.229),.0033,z)):
                    face([(-.009,0,.002),(.002,0,-.004),(.007,0,-.0004),(.015,0,-.002),(.018,0,.002),(.003,0,.004)],'honey')
                    line_ink(-.005,.002,.001,-.002,-.00013,.00181,'pear')

def shelf_dust():
    with batch('Under the jars'),local_stream(18478):
        for k in (1,3,4,5):
            left,end,y,z=SHELVES[k]
            dusty_rim(max(left,-.93),end-.005,y-.0002,z-.00229,115)
            dusty_rim(max(left,-.911),end-.008,y-.0053,z-.02388,73)
            for j in range(39):
                x=U(-.865,end-.013)
                if j%5==0:x=U(end-.079,end-.012)
                for i in range(6):
                    r=U(.0004,.0025)
                    a=x+U(-.009,.011);b=y+U(.006,.034)
                    face([(a-r,b,z+.00046),(a,b-r,z+.00052),(a+r,b,z+.00066),(a,b+r,z+.00079)],pick(('dust','linen','honey','ink','kraft')))
        for i,(x,y,r) in enumerate([(-.608,.008,.041),(-.512,.002,.044),(-.707,.035,.046),(-.321,-.007,.032),(-.235,-.005,.034),(-.103,-.011,.031),(.164,-.004,.028),(.293,.002,.035),(.399,.009,.041),(.437,-.009,.028),(.354,.057,.039),(-.174,.047,.031),(.091,-.003,.031),(-.912,.009,.043)]):
            with space((x,y,.98542),(-pi/2,0,U(-2,2))):
                for j in range(28):
                    if rng.random()<.293:continue
                    a=j*tau/28;b=a+U(.156,.254)
                    line_ink(r*cos(a),r*sin(a),r*cos(b),r*sin(b),-.00011,U(.00076,.0032),pick(('dust','dust','walnut','linen','umber')))
                    if j%3==0:
                        line_ink(r*.957*cos(a),r*.957*sin(a),r*.957*cos(b),r*.957*sin(b),-.00017,.0013,'dust')

def clock_glazing():
    with batch('Hand ground glass'):
        # Reflected glints, bevelled long edges and a few wipes in the dust
        box((0,.042,1.154),(.351,.003,1.12),'oldpane',.001)
        for s in (-1,1):
            face([(s*.156,.036,.657),(s*.156,.036,1.667),(s*.148,.04048,1.647),(s*.148,.04048,.664)],'edgeGlass')
            box((s*.15,.039,.665+.489),(.002,.001,.986),'edgeGlass')
            for end in (.596,1.726):
                wire([(.151*cos(i*pi/36),.036,end+s*.0002+(.109-.093*sin(i*pi/36))*(1 if end<1 else -1)) for i in range(37)],.0028,'edgeGlass')
        for x,z,r in [(.115,.773,.088),(-.128,1.597,.139),(.109,1.324,.122),(-.119,.876,.147)]:
            for j in range(4):
                u=U(.1,1.04); dr=U(.082,.224)
                pts=[(x+(-1 if x>0 else 1)*r*(1-cos(u+dr*n/8)),.04031,z+.908*r*sin(u+dr*n/8)) for n in range(9)]
                for k in range(len(pts)-1):
                    a,_,b=pts[k]; c,_,d=pts[k+1]
                    line_ink(a,b,c,d,.04019,.00114*sin((k+.5)/8*pi),'hairline')
        # Just a fragment of the last service record stuck inside the bottom light
        with space((.094,.044,.717),(0,-.087,0)):
            panel([(-.04,-.022),(.025,-.022),(.035,-.012),(.039,.022),(-.04,.022)],0,.001,'fawn')
            box((0,-.00063,.005),(.072,.00031,.0018),'claret')
            pen('REVISE',(0,-.00092,.0128),.00915,'claret',0,0)
            pen('9/III/59',(-.001,-.00092,-.0069),.00871,'ink',-.08)
        with space((0,.029,2.019)):
            # bombé lens. Back is shallow to clear the sweep hand
            lathe(o,[(.016,.169),(.0145,.183),(.0168,.19),(.019,.186),(.023,.142),(.025,.083),(.0257,.018)],'glass',88,rx)
            ring((0,-.0169,0),.187,.0022,'edgeGlass',88,rx,5)
            for i in range(3):
                with space(o,(0,U(-3,3),0)):
                    arc_ink(.05,.038,.110,-.0246,.0009,'hairline',.084)
        for i in range(31):
            xx=pick((-1,1))*U(.116,.154); zz=U(.691,1.62)
            disc((xx,.04041,zz),U(.00044,.00149),.00028,'bloom',7)

def weight_detail(x,z,j):
    with space((x,.214,z)):
        for s in (-1,1):
            ring((0,0,s*.081),.0289,.00155,'gold',20,o)
            ring((0,0,s*.074),.029,.00094,'patina',20,o,4)
            for i in range(14):
                with space(o,(0,0,i*tau/14)):
                    face([(-.003,-.0293,s*.062),(0,-.02945,s*.051),(.003,-.0293,s*.062),(0,-.0294,s*.069)],'patina')
        with space((0,-.0294,-.036),(0,0,.06)):
            pen(str(3+j),(0,-.0002,0),.013,'patina',0,0)
        cyl((0,0,-.111),.009,.012,'brass',14)
        cyl((0,0,-.119),.006,.008,'patina',10)
        ring((0,0,.111),.015,.002,'gold',16,o)

def case_wear():
    with batch('Case polish'):
        # impact marks in toe-kick, worn edges around catch and shellac checking
        for i in range(107):
            x=U(-.228,.207)
            h=pick([.052,.084,.136,.149,.493,.534,.596,1.718,1.748,1.765])
            z=h+U(-.002,.002)
            w=U(.004,.021)
            face([(x,.00347,z-.00071),(x+w,.00347,z),(x+.56*w,.00346,z+U(.001,.0023))],pick(('elm','honey','ebon')))
        for i in range(93):
            s=pick((-1,1)); x=s*U(.166,.203)
            z=U(.774,1.53) if i%2 else U(1.126,1.242)
            face([(x,.00582,z),(x+.0015,.0058,z+.003),(x+.00022,.0058,z+U(.006,.023))],pick(('honey','pear','walnut')))
        # quarter round turned detail supporting each of the three finials
        for x,z,r in [(-.207,2.288,.029),(.207,2.288,.029),(0,2.369,.038)]:
            lathe((x,.143,z),[(-.006,r),(-.001,r*1.034),(.004,r),(.009,r*.798)],'patina',24)
            for i in range(12):
                with space((x,.143,z),(0,0,tau*i/12)):
                    wire([(0,-k*r,h*r) for h,k in ((1.18,.732),(1.57,.94),(2,.974),(2.41,.861),(2.86,.581))],.0019,'gold',4)

def chain(x,y,z1,z2):
    # links alternate between broad ovals and foreshortened ones
    n=round((z2-z1)/.011)
    for i in range(n):
        with space((x,y,z1+(z2-z1)*i/n),(0,0,(-.223 if i%2 else 1.347)+.28*sin(.097*i))):
            wire([(.0045*cos(t*pi/3),0,.0076*sin(t*pi/3)) for t in range(7)],.00164,'satin' if i%2 else 'gold',3)
    ring((x,y,z1-.014),.011,.0023,'gold',16)
    if x>-.045:
        with local_stream(11704),space((x,y,z1-.025)):
            lathe(o,[(-.026,.002),(-.021,.009),(-.014,.011),(-.005,.006),(-.003,.008),(.003,.004)],'satin',16)
            cyl((0,0,-.008),.008,.003,'gold',14)
            for j in range(9):
                with space(o,(0,0,tau*j/9)):
                    face([(-.002,-.011,-.017),(0,-.0111,-.011),(.002,-.011,-.017)],'patina')


# West wall joinery

def cabinets():
    for k,(left,right,front,top) in enumerate(SHELVES):
        c=(left+right)/2; width=right-left; d=SIDE-front-.013
        with batch('Carcass %02d'%k):
            plank(k,left,right,front,top,d,'elm' if k in (1,4,6) else 'oak')
            box((c,front+.003,top-.029),(width-.008,.016,.013),'walnut',.002)
            if k<2:
                t=front+.033
                box((c,SIDE-.038,top*.5),(width-.027,.032,top-.05),'walnutV',.002)
                box((c,t+d*.49,.051),(width-.034,d-.068,.102),'ebon',.005)
                for x in (left+.027,right-.027):
                    box((x,t+d*.458,(top+.03)/2),(.028,d-.062,top-.056),'oakV',.002)
                nx,nz=PIGEON_GRID[k]
                pitch=(width-.082)/nx; step=(.704/4 if not k else .244)
                for j in range(nz+1):
                    box((c,t+.224,.108+j*step),(width-.067,.448,.018),'elm',.0015)
                for i in range(nx-1):
                    box((left+.041+(i+1)*pitch,t+.221,.108+nz*step*.5),(.015,.442,nz*step),'oakV',.0015)
                if k: drawers(left+.041,t,width-.082)
            else:
                for x in (left+.058,right-.058):
                    box((x,SIDE-.024,top-.127),(.048,.041,.239),'walnutV',.002)
                    line((x,SIDE-.024,top-.232),(x,front+.102,top-.049),.01,'black')
                    box((x,(SIDE+front)/2,top-.046),(.044,d-.047,.015),'black',.001)

def drawers(left,t,w):
    nx,nz=DRAWER_GRID
    dx=w/nx; dz=.117
    with batch('Parts bank'):
        for i in range(nx-1):
            box((left+(i+1)*dx,t+.126,.652),(.01,.243,.58),'walnutV',.001)
        for j in range(1,nz):
            box((left+w*.5,t+.126,.361+j*dz),(w,.244,.009),'walnut',.001)
        for j in range(nz):
            for i in range(nx):
                k=i+j*nx
                if k in EMPTY: continue
                x=left+(i+.5)*dx; y=t-(U(.07,.154) if k in OPEN else U(.001,.014)); z=.361+(j+.5)*dz
                with space((x,y,z),(0,U(-.017,.017),0)):
                    box((0,.01,0),(dx-.014,.02,dz-.013),pick(WOODS),.002)
                    for sign in (1,-1):
                        box((sign*(dx/2-.013),.134,-.012),(.009,.23,.072),'elmD',.001)
                    box((0,.13,-.046),(dx-.024,.236,.007),'oak')
                    box((0,-.003,.019),(.092,.007,.04),'brass',.002)
                    box((0,-.007,.019),(.071,.001,.029),pick(PAPERS))
                    for s in (-1,1): screw(s*.041,-.007,.019,.003)
                    drawer_label(k)
                    drawer_extras(k,k in OPEN)
                    if k in OPEN:
                        ticket((0,.058,.026),(-.267,-.07,.129),.077,.137,3)
                    pull(k)

def pull(k):
    with local_stream(900+k):
        z=-.023
        if k in (22,35,48):
            disc((0,-.00046,z),.012,.001,'walnut',16)
            disc((0,-.001,z),.004,.001,'ink',9)
            if k==48: screw(0,-.001,z,.0031,'steel')
        elif k in KNOBS:
            disc((0,-.004,z),.013,.008,'brass',16)
            lathe((0,-.007,z),[(0,.008),(.008,.009),(.012,.014),(.017,.017),(.024,.017),(.029,.013),(.031,.006)],'china',20,rx)
            if k%2:
                ring((0,-.036,z),.012,.0011,'midnight',16,rx,4)
                screw(0,-.038,z,.0032,'gold')
        elif k in (0,3,15,18,26,27,30,31,34,41,42):
            # replacement bin pull, stamped thin brass
            with space((0,-.002,z),(0,U(-.047,.043),0)):
                box(o,(.082,.003,.029),'patina',.002)
                for sign in (-1,1):
                    screw(sign*.036,-.002,.002,.003,pick(('nickel','brass')))
                pts=[]
                for j in range(15):
                    a=pi*j/14
                    for y,z0,sc in [(0,.001,1),(-.016,-.004,.955),(-.019,-.007,.932),(-.018,-.01,.891)]:
                        pts.append((cos(a)*sc*.032,y*sin(a)-.001,z0+sin(a)*.0141))
                B.add(pts,[(j,j+4,j+5,j+1) for j in range(56) if j%4<3],'brass',True)
                panel([(-.029,-.009),(.029,-.009)]+[(cos(j*pi/12)*.029,sin(j*pi/12)*.015-.009) for j in range(1,12)],-.003,.001,'ebon')
        elif k in (6,12,16,20,33,46):
            disc((0,-.007,z+.008),.008,.014,'patina',16)
            ring((0,-.011,z-.007),.017,.0032,'gold' if k%2 else 'brass',16)
            screw(0,-.014,z+.008,.0043,'steel')
        else:
            t=U(.92,1.029)
            disc((0,-.008,z),.008,.018,'patina',12)
            mat=pick(('gold','gold','brass','brass','copper','patina'))
            lathe((0,-.012,z),[(0,.01),(.005*t,.017*t),(.009,.017*t),(.015,.014*t),(.017,.011)],mat,20,rx)
            ring((0,-.029,z),.009,.00143,'brass' if k%2 else 'gold',16,rx,4)
            if k%3: screw(0,-.03,z,.0026,'nickel')

def drawer_label(k):
    with local_stream(1284+k):
        with space((0,-.00773,.019),(0,U(-.059,.058),0)):
            if k in (2,4,9,13,19,31,33,39,42,46):
                name={2:'TIGES',4:'VIS',9:'PITONS',13:'ROUES',19:'AXES',31:'RESSORTS',33:'BAGUES',39:'ACIER',42:'VERRES',46:'AIGUILLES'}[k]
                text(name,(0,0,.0003),min(.017,.131/len(name)),pick(('pencil','ink','midnight')),0,.773)
                line_ink(-.029,-.008,.029,-.008,-.00019,.0008,pick(('red','forest','umber')))
            elif k%6 in (1,3):
                pen('%02d'%(k+1),(0,0,0),.0159,'ink',U(-.073,.094))
                if k%3:
                    line_ink(.016,-.009,.026,.006,-.00012,.00122,'red')
            else: text('%02d'%(k+1),o,.028,'ink',0,U(.811,1.062))

def bin_tags():
    # Loose intake tickets pinned across the boxes of mixed parts.
    for j in range(5):
        for i in range(3):
            x=-2.005+j*.2086+U(-.034,.034); y=.084; z=.789-i*.176
            with space((x,y,z),(U(-.06,.08),U(-.277,.237),U(-.5,.07))):
                wire([(0,.041,.018),(0,.003,.019),(.003,-.007,-.017)],.0012,'string')
                tag((.004,-.009,-.033),U(.041,.062),.062,U(-.081,.111))
        if j%2==0:
            x=-.949+(j+.5)*1.403/6
            screw(x,-.017,.351,.005,'steel')
            wire([(x,-.017,.351),(x-.004,-.03,.336),(x+.004,-.024,.309)],.0011,'string')
            tag((x,-.023,.277),.067,.093,U(-.16,.18),'fawn')
    spare(-1.354,.187,1.113,.077,-.371,1)

def apron():
    # Faded work apron left on the peg on the front return, with a folded bib.
    x=-1.098
    with local_stream(1077):
        with batch('Apron hanger',(x,0,.822)):
            box((0,.057,0),(.047,.008,.038),'brass',.003)
            for side in (-1,1):
                screw(side*.015,.052,0,.0036,'steel')
            lathe((0,.054,0),[(0,.017),(.012,.015),(.018,.009),(.162,.008),(.173,.015),(.183,.018),(.191,.013),(.197,.006)],'honeyD',20,rx)
            ring((0,-.113,0),.011,.0025,'brass',20)
        with batch('Oilskin apron',(x,-.095,.82)) as bib:
            for s in (-1,1):
                wire([(0,-.004,.008),(.012*s,-.003,.003),(.016*s,-.008,-.025),(.033*s,-.019,-.064),(.048*s,-.021,-.089)],.005,'umber',7)
            def cloth(u,t):
                w=.109+.194*t**.6
                x=(u-.5)*w+.012*sin(7*t+u)-.011*t
                y=-.019-t*.042-(.011+.022*t)*sin(u*14+t*4.3)-.009*cos(36*u+sin(t*5)*3)-.004*sin(44*u-13*t)
                z=-.079-.637*t-.014*(sin(15*u+4.5*t)+.77*cos(27*u))*t**2-.035*(1-t)*sin(pi*u)
                return (x,y,z)
            def row(a,b,t):
                return [cloth(a+(b-a)*j/32,t) for j in range(33)]
            nx,ny=38,39
            verts=[cloth(i/nx,j/ny) for j in range(ny+1) for i in range(nx+1)]
            faces=[(j*(nx+1)+i,j*(nx+1)+i+1,(j+1)*(nx+1)+i+1,(j+1)*(nx+1)+i) for i in range(nx) for j in range(ny)]
            B.add(verts,faces,'claret',True)
            for u in (0,1,.07,.83,.86):
                wire([cloth(u,t/48) for t in range(49)],.00187 if u==.86 else .00131,'linen' if u in (.83,.86) else 'umber',4)
            for t in (0,.961,1): wire(row(0,1,t),.00217,'umber',4)
            for s in (-1,1):
                x0,y0,z0=cloth(.061 if s<0 else .939,.027)
                ring((x0,y0-.004,z0),.009,.002,'brass',12)
                line((s*.048,-.021,-.089),(x0,y0-.005,z0),.005,'umber')
        ob=bib.ob
        ob.shape_key_add(name='Basis')
        key=ob.shape_key_add(name='Free edge')
        ob.data.shape_keys.name=PREFIX+'Apron'
        for d in key.data:
            xx,yy,zz=d.co
            fall=max(0,(-zz-.128)/.625)**1.8
            d.co.y-=fall*(.023+.009*sin(xx*47))
            d.co.z+=fall*(.008*sin(xx*18)+.0029)
            d.co.x+=fall*.019
        for frame in range(-5,129,3):
            key.value=.45+.25*sin(frame*.125)+.143*cos(frame*.079-2)
            key.keyframe_insert('value',frame=frame)
        ob.data.shape_keys.animation_data.action.name=PREFIX+'Apron drift'


# Books, parcels and dockets

def marks(p,w,h,rows=3,m='pencil'):
    with space(p):
        for j in range(rows):
            x=-w*.5+U(0,w*.13); z=h*((rows-1)*.5-j)/rows
            for i in range(rng.randint(1,3)):
                l=U(.13,.49)*w
                if x+l>w*.49: break
                box((x+l*.5,0,z+U(-.011,.011)*h),(l,.00032,h*U(.063,.23)/rows),m,rot=(0,U(-.089,.089),0))
                x+=l+U(.03,.13)*w

def tag(p,w=.041,h=.061,angle=0,m=None):
    with space(p,(0,angle,0)):
        shape=[(-w*.5,-h*.5),(w*.5,-h*.5),(w*.5,h*.305),(w*.29,h*.5),(-w*.29,h*.5),(-w*.5,h*.305)]
        panel(shape,0,.0008,m or pick(PAPERS))
        disc((0,-.00053,h*.359),w*.087,.0004,'patina',10)
        disc((0,-.00085,h*.359),w*.047,.0004,'ink',8)
        if w>=.039 and h>.061:
            jobstub(w,h)
        else:
            marks((0,-.00075,-h*.052),w*.86,h*.59,4)
        if rng.random()>.65: box((0,-.0009,-h*.31),(w*.89,.00032,.002),'red')

def ticket(p,rot,w,h,n=1):
    with space(p,rot):
        for j in range(n):
            with space((U(-.006,.006),.001*j,0),(U(-.08,.08),U(-.18,.18),U(-.06,.06))):
                box(o,(w,.00075,h),pick(PAPERS))
                box((0,-.0005,h*.32),(w*.95,.00031,h*.012),pick(('claret','pencil','slate')))
                marks((0,-.0005,h*.415),w*.77,h*.095,1)
                marks((0,-.0005,0),w*.92,h*.48,6)
                if j==0: disc((w*.26,-.00064,h*.2),w*.102,.00039,'claret',10)

def ledger(x,y,z,w,h,d,lean,fold=False,pamphlet=False):
    m=pick(CLOTH+PAPERS if pamphlet else CLOTH)
    paper=pick(PAPERS)
    with space((x,y,z+abs(sin(lean))*w/2-.0006),(0,lean,U(-.043,.043))):
        box((0,d*.486,h/2),(w-.003,d*.946,h-.006),paper,.0008)
        for j in (-1,1):
            box((j*(w/2-.001),d*.5,h*.5),(.002,d,h),m,.00062)
        spine=.002 if pamphlet else .007
        box((0,.002,h/2),(w,spine,h),m,.0028)
        if not pamphlet:
            for f in (.071,.123,.737,.758,.916):
                box((0,-.0023,h*f),(w*.946,.002,.0022),'gold' if f>.7 else 'patina',.00052)
            label=pick(('cream','news','fawn','ebon','claret','linen'))
            if fold: label=pick(PAPERS)
            with space((0,-.003,U(.47,.63)*h),(0,U(-.066,.066),0)):
                a,b=w*.43,h*.122
                if fold:
                    panel([(-a,-b),(a,-b),(a,b-a*.79),(a*.18,b),(-a,b)],0,.0007,label)
                    face([(a,-.0007,b-a*.79),(a*.18,-.0007,b),(a*.08,-a*.5,b-.96*a)],'ivory')
                else: box(o,(2*a,.00072,2*b),label)
                marks((0,-.00052,0),w*.71,h*.159,4,'gold' if label in ('ebon','claret') else 'pencil')
            if rng.random()<.47:
                box((0,-.002,h*.219),(w*.7,.0012,.022),'news')
                marks((0,-.0029,h*.219),w*.59,.014,2)
        else:
            box((0,-.0003,h*.793),(w*.93,.0017,.012),pick(('forest','ivory','red')))

def books(group,x,y,z,width,h,slim=False):
    n=(PAMPHLET_GROUPS if slim else BOOK_GROUPS)[group]
    tilt=(-.155,.205,-.28,.121,.239,-.179)[group]
    ws=[U(.59,1.37) for i in range(n)]
    cur=x+max(0,-tilt*h)
    for i,v in enumerate(ws):
        w=(width-abs(tilt*h))*v/sum(ws)
        ledger(cur+w*.5,y+U(-.02,.04),z,w*.96,h*U(.78,1.05),U(.125,.184),tilt*U(.92,1.095),i in (0,2,3),slim)
        cur+=w

def bundle(x,y,z,w=.158,d=.219,h=.047):
    with space((x,y,z),(0,0,U(-.074,.074))):
        n=rng.randrange(3,7)
        for j in range(n):
            with space((U(-.006,.006),U(-.004,.004),h*(j+.5)/n),(0,0,U(-.051,.051))):
                box(o,(w,d,h/n),pick(PAPERS),.0012)
                if j==0 or j==n-1:
                    box((0,0,h/(2*n)),(w+.002,d+.002,.001),pick(CLOTH+PAPERS))
        for a,b,ang in [(w,d,0),(d,w,pi/2)]:
            with space(o,(0,0,ang)):
                wire([(-a*.52,0,0),(-a*.519,0,h*.88),(-a*.48,0,h+.001),(0,.001,h+.003),(a*.48,0,h+.001),(a*.515,0,h*.93),(a*.52,0,0)],.0018,'string')
        for s in (1,-1):
            wire([(0,0,h+.002),(s*.018,.013,h+.009),(s*.025,.004,h+.011),(0,0,h+.003),(s*.045,-.026,h+.002)],.0013,'string')
        tag((.019,-d*.53,h*.59),.041,.044,U(-.33,.33))

def carton(x,y,z,w,d,h,tape=True):
    with space((x,y,z),(0,0,U(-.069,.069))):
        kraft=pick(('kraft','fawn','umber','linen','forest'))
        box((0,0,h*.5),(w,d,h),kraft,.002)
        box((0,0,h*.91),(w+.005,d+.005,h*.198),kraft,.0014)
        box((0,-d*.5-.001,h*.448),(w*.63,.0019,h*.51),pick(PAPERS))
        marks((0,-d*.5-.002,h*.465),w*.47,h*.354,4)
        if tape:
            x=w*U(-.34,.23)
            box((x,-d*.5-.003,h*.78),(.03,.0018,.45*h),'ochre',rot=(0,.07,0))
            box((x+.001,0,h*1.01),(.03,d+.006,.0018),'ochre')

def pigeon_stock():
    with batch('Archives'):
        for i,n in enumerate(BUNDLE_STACKS):
            x=-2.119+(i%5+.5)*.2086
            for j in range(n):
                bundle(x,U(.243,.334),.117+.176*(i//5)+j*.048)
        for i in range(5):
            carton(-2.119+(i+.5)*.2086,U(.226,.315),.469,U(.141,.175),.207,U(.092,.147))
        for i in range(5):
            ticket((-2.013+.208*i,.19,.705),(-.24,0,0),.108,.111,3)
        for i in (0,2,5):
            carton(-.949+(i+.5)*1.403/6,.171,.117,.181,.282,.194)
        for i in (1,3,4):
            x=-.949+(i+.5)*1.403/6
            for j in range(3): bundle(x,.169,.117+j*.058,.169,.26,.057)
# Pen strokes in a 4 by 6 em box, for handwritten docket numbers and drawings
PEN={
 '0':'132535445351413020111325', '1':'1426262040','2':'152636453420110040',
 '3':'1526364533233342312011', '4':'3630160343','5':'461613233342312011',
 '6':'4536261512213041332312','7':'16463420','8':'2333453626151323314031201123',
 '9':'42331415263645433010','/':'0046','-':'1343',
 'A':'002640 1333','B':'000636453324034342304010','C':'4536160501103041',
 'D':'00062645413000','E':'46060040 0333','F':'000646 0333','G':'45361605011030414323',
 'H':'0600 4640 0343','I':'062646 2620 0040','J':'064641301001','K':'0600 460240',
 'L':'060040','M':'0006234640','N':'00064046','O':'011636454130100105','P':'00063645433303',
 'Q':'051636454130100105 2240','R':'00063645433303 2340','S':'45361605042342301001',
 'T':'0646 2620','U':'060110304146','V':'062046','W':'0610233046','X':'0640 0046',
 'Y':'062346 2320','Z':'06460040'
}

def pen(s,p,h,m='ink',ang=0,slant=.23):
    with space(p,(0,ang,0)):
        for j,ch in enumerate(s):
            if ch not in PEN: continue
            a=(j+.5-len(s)/2)*h
            for path in PEN[ch].split():
                last=None
                for i in range(0,len(path),2):
                    u,v=map(int,path[i:i+2])
                    q=(a+(u-2+(v-3)*slant)*h/6,(v-3)*h/6)
                    if last and last!=q:
                        line_ink(*last,*q,-.00004,h*.144,m)
                    last=q

def jobstub(w,h):
    # hand-numbered part ticket with line ruling and a little grease
    ang=U(-.17,.12)
    pen(str(rng.randrange(104,763)),(0,-.00063,.064*h),w*.225,'ink',ang)
    line_ink(-.41*w,-.086*h,.41*w,-.086*h,-.00058,.00064,'claret')
    for i in range(2):
        xx=-w*.33; z=(-.194-i*.131)*h
        for j in range(6):
            u=xx+U(.06,.119)*w; v=z+U(-.037,.037)*h
            line_ink(xx,z,u,v,-.00066,.0012,'pencil')
            xx=u; z=v

def wrapped_type(r,z,s,m,h,spacing):
    n=len(s)
    for i,ch in enumerate(s):
        a=(i+.5-n*.5)*spacing
        with space(o,(0,0,a)):
            pen(ch,(0,-r-.00121,z),h,m,0,0)

def jar_label(r,z,h,style=-1):
    writing=pick(('CIRE','ACIER','HUILE','ROUGE','LAITON','VERNIS','GOMME','ARGENT','SEL','VIS'))
    band=pick(('claret','forest','slate','umber','midnight'))
    stock=pick(('cream','ivory','news','fawn'))
    with space((0,0,z),(0,U(-.059,.059),U(-.27,.25))):
        if style>=0:
            stock=('manila','news','cream','ivory','china','kraft')[style]
            band=('claret','midnight','forest','claret','midnight','umber')[style]
        wrap_paper(r,h,stock,band,style)
        angle=1.52/len(writing)
        wrapped_type(r,h*.129,writing,band,min(h*.264,r*angle),angle)
        wrapped_type(r,-.294*h,str(rng.randrange(23,760)),'pencil',min(h*.111,r*.161),.165)

def tail(p,len_,i):
    # looped string tucked into the upper left of a drawer
    with space(p,(0,0,i*.42)):
        wire([(0,.019,.002),(.003,0,.009),(.017,-.017,-.015),(.008,-.023,-.024),(-.003,-.006,-.016),(.003,-.007,-.012),(.021,-.014,-.065),(.018,-.009,-len_),(.009,-.016,-len_-.018)],.00161,'string')
        for s in (-1,1):
            line((.009,-.016,-len_-.018),(.007+.005*s,-.015,-len_-.024),.00083,'string',4)

def from_drawer(k):
    """Hoarded chuck keys, springs, broaches and pin vises in open trays."""
    with local_stream(k+6220):
        if k in (4,36,48):
            for j in range(3):
                a=U(-.184,.183)
                with space((-.036+j*.031,.034+U(-.003,.009),-.038),(.19,a,U(-.32,.15))), uniform_scale(.78 if k==48 else 1):
                    size=U(.089,.127)
                    lathe(o,[(0,.006),(.024,.007),(.048,.005),(.061,.004),(.068,.004)],
                          'steel' if j==1 else 'black',9)
                    if j!=1:
                        mat=pick(('roseV','ebonV','honeyV','claret','ochre'))
                        lathe((0,0,.057),[(0,.005),(.011,.009),(.018,.011),
                            (size-.041,.011),(size-.026,.009),(size-.02,.012),
                            (size-.011,.014),(size-.004,.011),(size,.006)],mat,13)
                        cyl((0,0,.071),.011,.010,'brass',13)
                        ring((0,0,size+.032),.0104,.00143,'gold',14,o)
                    else:
                        line((0,0,.041),(0,0,size+.044),.0041,'nickel',9)
                        box((0,0,size+.041),(.042,.011,.011),'steel',.002)
                        cyl((0,0,size+.045),.005,.011,'brass',10)
        if k in (12,25):
            with space((.006,.039,.038),(0,.163,-.13)):
                wire([((.04-.00032*j)*cos(j*.351),-.006,.003+(.04-.00032*j)*sin(j*.351))
                    for j in range(99)],.00184,'steel',4)
                line((0,0,-.061),(0,0,.024),.0032,'patina',8)
                cyl((0,0,.018),.011,.023,'brass',12)
        if k in (21,31):
            for i in range(3):
                box((i*.031-.031,.037,.006),(.029,.021,.092),pick(('ivory','cream','fawn','dust')),.0015,(0,U(-.053,.052),0))
                cyl((i*.031-.031,.037,.052),.008,.023,pick(('brass','steel','nickel')),10)

def tool_chip():
    # tiny spent cotter pins, screws, and fresh shavings amongst the bottles
    with local_stream(2510):
        for x,y,z in ((-.666,-.011,.985),(.223,-.016,.985),(.232,.041,1.357)):
            for j in range(8):
                with space((x+U(-.029,.019),y+U(-.014,.017),z+.00153),(0,0,U(-1.68,1.58))):
                    if j%3:
                        wire([(.004*cos(i*.483),.005*sin(i*.483),.00092*cos(i*.28)) for i in range(8)],.00066,pick(('gold','patina','steel','pear')),4)
                    else:
                        line((0,-.003,0),(0,.009,0),.00156,'steel',7)
                        screw(0,-.003,.00077,.0036,pick(('brass','nickel')))

def drawer_extras(k,opened):
    with local_stream(260+k):
        # frame and antiqued index card, dark outline around the label
        for s in (1,-1):
            box((0,-.007,.019+s*.0155),(.077,.003,.0024),'gold',.00054)
            box((s*.0369,-.007,.019),(.003,.0023,.032),'gold',.00049)
        if k in (21,31,35,12,46):
            box((-.021,-.008,.019),(.012,.001,.028),'kraft',rot=(0,.165,0))
        if k%3:
            for i in range(5):
                u=U(-.061,.049); z=pick((-.046,-.011,.048))+U(-.004,.004)
                line_ink(u,z,u+U(.003,.013),z+U(-.002,.001),-.00017,U(.00051,.00147),pick(('pear','walnut','ink')))
        if k not in (22,35,48):
            disc((0,-.0015,-.023),.014,.0025,'patina',14)
        if opened:
            from_drawer(k)
            stock_slips(k)
            tray_parts(k)
            # tail grain at the near end of the worn drawer.
            for i in range(3):
                zz=-.032+i*.024
                for s in (-1,1):
                    x=.06325*s
                    face([(x,.004,zz-.009),(x,.022,zz-.004),(x,.022,zz+.004),(x,.004,zz+.009)],'pear')
                    disc((s*.053,-.0017,zz),.002,.001,'steel',7)
            for s in (-1,1):
                box((s*.057,.106,.024),(.009,.168,.00068),'honeyD')
                for j in range(24):
                    x=s*.06221; u=U(.023,.092); z=U(-.041,.022)
                    face([(x,u,z),(x,u+U(.004,.043),z+U(-.002,.002)),(x,u+.002,z-.0016)],pick(('dust','walnut','pear')))
            if k in (21,36,48): tail((-.046,-.001,.044),.124,k)
            # A stack of pink carbon copies folded out over the edge
            if k in (36,21,12):
                with space((-.018,-.005,.054),(0,.031,-.096)):
                    pts=[(-.018,.039,-.024),(-.037,.011,0),(-.041,-.006,.004),(-.046,-.032,-.033),(-.044,-.037,-.067)]
                    v=[(x+i*w,y,z+s) for x,y,z in pts for i,w,s in ((0,0,0),(1,.071,.006))]
                    B.add(v,[(j,j+1,j+3,j+2) for j in range(0,8,2)],{12:'carbon',21:'cream',36:'coral'}[k])
                    with space((-.007,-.036,-.041),(-.163,-.09,0)):
                        pen({36:'AVOIR',21:'RECU',12:'COUT'}[k],(0,-.0013,.002),.009,'claret',.052*(k%5),.08*(k%7))
                        pen(str(k*12),(0,-.0016,-.011),.0073,'pencil',-.09)
                    for j in range(6):
                        xend=.015+U(-.024,.005)
                        p0=V((-.032,-.013-.0029*j,-.004-j*.0041))
                        p1=V((xend,-.013-.0029*j,.001-j*.0041))
                        if k==12 or j%2:
                            line(p0,p1,.00057,'pencil',4)
                        else:
                            with local_stream(7192+k+j):
                                wire([p0.lerp(p1,u/14)+V((0,-.0004,U(-.0015,.0019))) for u in range(15)],.00051,'midnight',3)
            elif k in (31,25):
                with space((.014,-.041,-.05),(.117,-.26,-.214)):
                    counterfoil(2 if k==31 else 4,.045,.083)
                wire([(0,-.015,-.022),(.003,-.039,-.025),(.007,-.041,-.05),(.013,-.041,-.05)],.0014,'string')
                for i in range(4):
                    cyl((.013+i*.013,.047,.032),.0056,.097,pick(METALS),7,(0,.065,0))


# Fabric

def wiping_cloth(x,y,z,w,h):
    # Compress the linen across the knuckles of the shelf lip. Nine flutes
    # feed into three gathers. The near selvedge curls back on itself.
    n=72; steps=51
    verts=[]; faces=[]; rows=[]; shades=[]
    for j in range(steps+1):
        row=[]
        t=j/steps
        for i in range(n+1):
            u=i/n
            g=max(0,(j-12)/(steps-12))
            phase=u+.016*sin(u*9+g*7)-.024*sin(g*4.9)+.021*g*cos(u*8+5*g)
            main=.021*sin(phase*17.8-.19+g*1.61)+.009*cos(phase*31+2-g)
            flute=(.004+.005*cos(14*u-g*5)**2)*sin(phase*56.55+1.08+g)
            crease=.0021*sin(97*u-7*g)+.0026*sin(123*u+7*g)
            ripple=main+flute+crease
            curl=math.exp(-u*13)*(.012+.009*sin(12*g+1.4))
            xx=x+(u-.5)*w*(1-.126*sin(pi*g))-.012*sin(5.42*g)+.012*g+.004*sin(27*u+g*5)*g
            top=.0017+.0018*sin(24*u+1.7)**2
            if j<7:
                q=j/7
                yy=y+.018+(.119+.011*cos(14*u)+.007*sin(43*u))*(1-q)
                zz=z+top+.0024*cos(11*u+q*5)**2*q+.004*(.5+sin(56*u)*.5)*q*q
                if i<4: zz+=.0028*max(0,1-i*.25)*q
                if abs(xx+.401)<.043 and yy>.034: zz=z+.0049
            elif j<=12:
                a=(j-7)*pi*.1
                b=.018+.004*(.5+.5*sin(56*u))
                yy=y+.018-(b+.21*ripple+curl*.24)*sin(a)
                zz=z+top+.0032+.004*(.5+sin(56*u)*.5)-b*(1-cos(a))
            else:
                amp=.21+.79*(1-math.exp(-9*g))
                yy=y-.003-.052*(1-math.exp(-6*g))-.011*sin(g*7.8)-amp*ripple-curl*.83
                yy-=.019*math.exp(-((u-.46)**2/.021+(g-.257)**2/.023))
                yy+=.004*cos(24*g+12*u)+.0027*sin(15*u+18*g)
                zz=z-.013-g*(h-.018)+g*g*(.021*sin(u*9.2-.45)+.013*cos(14*u+1)+.019*(u-.53))
                zz+=.0044*sin(14*u+g*11)*g+.0031*cos(37*u+g*5)*g*g
                xx+=.0041*sin(g*12+u*22)*g
                if j==steps: zz+=U(-.0032,.0016)
            row.append((xx,yy,zz));verts.append(row[-1])
            # Four soaked-in spots. Store the degree of staining in the
            # fabric, including the dark evaporation line at the perimeter.
            amt=0
            for uc,vc,rr in [(.147,.48,.022),(.627,.853,.042),(.355,.363,.016),(.235,.739,.025)]:
                d=math.hypot((u-uc)*w,(t-vc)*.466)/rr
                d+=.15*sin(58*u+21*t)+.11*sin(87*t-62*u)+.043*cos(117*t)
                a=max(0,min(1,(1.1-d)*4.56))
                amt=max(amt,a*(.71+.249*math.exp(-((d-.86)/.121)**2)))
            shades.append(amt)
            if i and j:
                k=j*(n+1)+i
                faces.append((k,k-1,k-n-2,k-n-1))
        rows.append(row)
    B.add(verts,faces,'slate',True)
    # Folded over edges follow the same crumpled profile as the main field.
    for i in (0,n):
        path=[V(p[i]) for p in rows]
        wire(path,.00161,'slate',5)
        for j in range(11,steps-1,2):
            a,b=path[j],path[j+1]
            d=V((-.0007,-.00121,0))
            line(a+d,a.lerp(b,.68)+d,.00072,'linen',4)
    for j in (steps,steps-1):
        wire(rows[j],.00168 if j==steps else .0011,'slate' if j==steps else 'linen',4)
    for i in range(66):
        a=V(pick(rows[-1]))
        l=U(.0029,.0178);shift=U(-.005,.006)
        wire([a,a+V((shift*.69,-.002,-l*.59)),a+V((shift,-.001,-l))],U(.0004,.00089),pick(('slate','string','denim','linen')),3)
    return n,steps,shades

def linen_finish(ob,n,steps,shades):
    me=ob.data
    mat=material('wiper',(.12,.195,.267),.747,0,(126,153,174))
    # The first mesh block alone carries the worn stripes and oil mask.
    me.materials.append(mat)
    ca=me.color_attributes.new(name=PREFIX+'Dyed linen',type='FLOAT_COLOR',domain='CORNER')
    for k in range(n*steps):
        f=me.polygons[k];f.material_index=len(me.materials)-1
        j,i=divmod(k,n)
        col=(.092,.154,.209)
        if i in (3,10,61,68) or j in (steps-7,steps-5,steps-2):col=(.53,.466,.355)
        if 5<=i<=7 or 64<=i<=66 or j==steps-4: col=(.286,.071,.048)
        if i in (13,59) or j in (steps-10,steps-8,steps-9):col=(.067,.101,.151)
        for li in f.loop_indices:
            ca.data[li].color=(*col,shades[me.loops[li].vertex_index])
    nt=mat.node_tree
    node=nt.nodes.new('ShaderNodeVertexColor');node.layer_name=ca.name
    p=craft.principled(mat)
    tint=craft._mix_color(nt,node.outputs['Alpha'],node.outputs['Color'],(.016,.013,.008))
    rough=craft._math(nt,'SUBTRACT',.741,craft._math(nt,'MULTIPLY',.41,node.outputs['Alpha']))
    nt.links.new(rough,p.inputs['Roughness'])
    nt.links.new(tint,p.inputs['Base Color'])
    p.inputs['Sheen Weight'].default_value=.181
    craft.vary(mat,hue=.008,value=.14,rough=.113,scale=37,seed=99)

def cover_surface(x,y,z,w,h,m,seed):
    n,mz=(45,32) if seed==7 else (24,21)
    v=[]; f=[]; hem=[]
    # horizontal return, quarter bend, then a softer gravity fold
    for j in range(mz+1):
        t=j/mz
        g=max(0,(t-.189)/.811)
        row=[]
        for i in range(n+1):
            u=i/n
            xx=x+w*(u-.5)+g*.021*sin(u*9+seed)+.018*g*g
            folds=.023*cos(21*u+seed+g*3.61)+.009*sin(37*u-g*2+seed)+.004*cos(61*u+4.2*g-seed)
            yy=y+(.123+.012*sin(u*9)+.014*cos(22*u))*max(0,1-t*5.8)**2-.011-.028*(1-cos(g*2.5))-.011*(1-cos(7*g))-(.24+.73*g)*folds
            zz=z+.004+.0016*sin(28*u+seed+t*11)*max(0,1-g*4)+.008*sin(u*6+9*t)**4*max(0,1-g*5)-h*g-.017*cos(9*u+seed)*g+.012*sin(17*u+seed)*g*g+.015*(u-.5)*g
            if yy>y+.022:
                zz=min(zz,z+(.0012 if seed!=7 else .0033))
            row.append((xx,yy,zz)); v.append(row[-1])
            if i and j:
                k=j*(n+1)+i
                f.append((k,k-1,k-n-2,k-n-1))
        if j in (mz-1,mz): hem.append(row)
    B.add(v,f,m,True)
    for row in hem: wire(row,.00136,'fawn' if m=='slate' else 'linen',4)
    for i in (0,n,2,n-4,n-5):
        path=[V(p)+V((0,-.00051,.00039)) for p in v[i::n+1]]
        wire(path,.00179 if i==n-4 else .00112,'claret' if i==n-4 else 'linen',5)
    for i in range(1,n,2):
        p=V(hem[-1][i])
        line(p,p+V((-.003,-.003,-.006*sin(i*4)**2-.002)),.00066,pick(('linen','slate')),4)

def clothes(x,y,z,w,h,m,seed):
    with local_stream(803+seed):
        with batch('Dust sheet %d'%seed) as sheet:
            if seed==7: dye=wiping_cloth(x,y,z,w,h)
            else: cover_surface(x,y,z,w,h,m,seed)
        ob=sheet.ob
        if seed==7: linen_finish(ob,*dye)
        # unforced, a few millimetres of draught at the free edge
        ob.shape_key_add(name='Basis')
        key=ob.shape_key_add(name='Hem')
        ob.data.shape_keys.name=PREFIX+'Fold %d'%seed
        for d in key.data:
            xx,yy,zz=d.co
            fall=max(0,(z-zz)/h)**2
            d.co.y-=fall*(.009+.007*sin((xx-x)*24+seed))
            d.co.z+=fall*(.002*sin(xx*38+seed)+.0007)
            d.co.x+=fall*.006
            if seed==7:
                d.co.y-=fall*(.011+.009*cos(61*xx+15*zz))
                d.co.x+=fall*(.007+.003*sin(26*xx))
                d.co.z+=fall*.006*sin(43*xx+13*zz)
        for frame in range(-4,129,3):
            key.value=.45+.333*sin(frame*.104+seed)+.123*cos(frame*.182-seed)
            key.keyframe_insert('value',frame=frame)
        ob.data.shape_keys.animation_data.action.name=PREFIX+'Draught %d'%seed


# Loose equipment

def paired_enamel():
    # A pair of orphans resting on the larger Besançon dial. The rear one has
    # a broken mounting ear and the nearer one has lost its minute hand.
    with batch('Nesting faces'),local_stream(8537):
        for i,(x,y,r,slant,roll,turn) in enumerate([(.239,.049,.061,.315,.159,-.719),(.161,.026,.046,.414,-.314,-.814)]):
            with space((x,y,1.3568+r*cos(slant)+.008*sin(slant)),(-slant,roll,turn)):
                m='ebon' if i==0 else 'cream'
                ink='ivory' if not i else 'midnight'
                rim='patina' if i else 'nickel'
                lathe(o,[(-.008,r*.899),(-.006,r),(-.001,r),(.00044,r*.967)],rim,48,rx)
                disc((0,-.00051,0),r*.927,.0016,m,48)
                ring((0,-.0013,0),r*.94,.00153,rim,44,rx,4)
                arc_ink(0,0,r*.839,-.00147,.0009,ink)
                arc_ink(0,0,r*.589,-.00147,.00115,'brass' if not i else 'copper')
                for j in range(60):
                    a=j*tau/60
                    with space(o,(0,a,0)):
                        line_ink(0,r*.84,0,r*(.902 if j%5 else .924),-.00167,.00082 if j%5 else .0018,ink)
                    if j%5: continue
                    t=j//5
                    if i:
                        with space(o,(0,a,0)):box((0,-.00173,.708*r),(.0024,.0004,.008),ink)
                    else:
                        text(str(t or 12),(r*.722*sin(a),-.00189,r*.718*cos(a)),.0134,ink)
                with space((0,-.0022,0),(0,2.12+i,0)):
                    chip(r)
                    crack(r)
                disc((0,-.00186,0),.005,.0012,'brass',11)
                disc((0,-.0025,0),.003,.0011,'ink',9)
                if i:
                    with space(o,(0,-1.287,0)):
                        panel([(-.002,-.008),(.002,-.008),(.002,.014),(.004,.017),(0,.029),(-.003,.017),(-.002,.014)],-.0032,.00071,'blued')
                    pen('15',(0,-.00192,.014),.0071,'claret',-.074,0)
                else:
                    pen('HUIT',(0,-.00191,.019),.0059,'satin',0,.02)
                    for s in (-1,1):
                        ring((s*.017,-.002,-.012),.0037,.0012,'brass',12,rx,4)
                for k in range(19):
                    a=U(-1.9,2.76)
                    with space(o,(0,a,0)):
                        line_ink(-.001,r*.868,.0017,r*U(.89,.943),-.00213,U(.001,.0021),pick(('patina','ochre','umber')))

def laid_down_train(z):
    # Side of the square movement plate contacts the upper volume.
    with batch('Striking work laid on its side',(.011,.005,z+.069),(0,-pi/2,-.123)):
        r=.081
        box((0,.024,0),(.136,.007,.157),'patina',.0016)
        for a in (-1,1):
            box((a*.061,-.006,0),(.016,.006,.158),'brass',.0016)
            box((0,-.006,a*.068),(.127,.006,.018),'satin',.0016)
            for b in (-1,1):
                disc((a*.059,.006,b*.068),.005,.043,'brass',9)
                screw(a*.059,-.013,b*.068,.004,'steel')
        for i,(u,v,t) in enumerate(((-.32,.38,.433),(.393,.503,.273),(.223,-.168,.422),(-.422,-.483,.291),(.246,-.66,.171))):
            with space((r*u,-.014-.002*i,r*v)):
                gear(r*t,i,True)
        escapement(r)

def cobwebs():
    # Abandoned strands meet on the shelf underside and the clock case.
    with batch('Web in the split'),local_stream(1912):
        for a,b in [((.483,.08,1.663),(.596,.054,1.625)),
                    ((.49,.081,1.66),(.597,.054,1.544)),
                    ((.366,.006,2.036),(.613,.067,1.883)),
                    ((.393,.021,2.027),(.611,.072,1.964)),
                    ((-.54,-.001,1.337),(-.419,.001,1.32))]:
            pts=[]
            for j in range(15):
                t=j/14
                pts.append(V(a).lerp(V(b),t)+V((0,.003,-.022))*sin(pi*t))
            wire(pts,.00049,'dust',3)
            if a[0]>.4:
                for i in (1,4,13):
                    line(pts[i],pts[i]+V((.001,.001,-.003)),.00082,'linen',4)

def bottle_trims(i,r,h):
    with local_stream(6003+i):
        # A hard wax seal, reused crown, string, stopper or stamped tin closure
        if i in (0,4):
            m='copper' if not i else 'midnight'
            lathe(o,[(.936*h,.531*r),(.958*h,.557*r),(1.034*h,.532*r),(1.055*h,.418*r)],m,22)
            for t in (.941,1.029):ring((0,0,t*h),r*.532,.00133,'brass' if not i else 'nickel',20,o,4)
            for j in range(16):
                with space(o,(0,0,tau*j/16)):
                    box((0,-.549*r,.992*h),(.00111,.0018,.059*h),m)
            ring((0,0,1.055*h),r*.322,.001,'brass' if not i else 'china',20,o,4)
        if i in (2,3):
            mat='claret' if i==3 else 'ochre'
            lathe(o,[(.962*h,.412*r),(1.038*h,.4*r),(1.056*h,.354*r),(1.061*h,.195*r)],mat,19)
            for j in range(7):
                with space(o,(0,0,U(-2,1.11))):
                    wire([(0,-.37*r,1.024*h),(.001,-.418*r,.964*h),(.001,-.522*r,.953*h),(.001,-.521*r,.905*h),(.002,-.429*r,U(.817,.894)*h)],U(.0014,.0033),mat,5)
            for t in (.866,.849):ring((0,0,h*t),r*.437,.00142,'string',21,o,4)
            with space((0,0,.85*h),(0,0,-.84)):
                for s in (-1,1):
                    wire([(0,-.424*r,0),(.004*s,-.51*r,-.003),(.006*s,-.61*r,-.008),(.011*s,-.995*r,-.022),(.018*s,-1.043*r,(-.041 if s==1 else -.03))],.00128,'string')
                if i==3:
                    disc((.009,-1.02*r,-.031),.009,.004,'red',12)
                    star((.009,-1.092*r,-.031),.006,6,.14,'claret','ochre')
        if i==4:
            for v,t in ((.083,1),(.109,1),(.69,.858),(.721,.746)):
                ring((0,0,h*v),r*t,.00151,'midnight',32,o,4)
        else:
            ring((0,0,.046*h),r*.99,.00163,'bottle' if i in (0,3) else 'amber',28,o,4)
        for j in range(23):
            with space(o,(0,0,U(-1.96,.671))):
                z=U(.068,.162)*h
                line_ink(0,z,.001,z+U(.001,.0039),-r-.00029,U(.00043,.00166),pick(('elm','dust','patina','ink')))

def wrap_paper(r,h,stock,band,style):
    # Continuous paper with ragged top, worn outer corner, torn lower edge
    # and slightly raised print. No stack of little boxes down the label.
    with local_stream(round(r*10000+71*h)):
        steps=18; v=[];f=[]; back=[];ink=[]
        for j in range(steps+1):
            a=(2*j/steps-1)*1.017
            t=.00046+U(0,.00022)
            low=-.5*h+U(-.0004,.00055)+(.006 if j==0 else 0)
            high=.5*h+U(-.00036,.00031)-(.0041 if j==steps else 0)
            dr=.0018 if j==0 else 0
            for radius in (r+t+dr,r-.00023+dr):
                v.extend([(radius*sin(a),-radius*cos(a),z) for z in (low,high)])
            if j:
                k=j*4
                f.append((k-4,k,k+1,k-3))
                back.extend([(k+2,k-2,k-1,k+3),(k-2,k+2,k,k-4),(k-3,k+1,k+3,k-1)])
            for z,w in ((-.414*h,.00139),(.414*h,.00148),(-.211*h,.00091)):
                for b in (-.5,.5):
                    ink.append(((r+.00083+dr)*sin(a),-(r+.00083+dr)*cos(a),z+w*b))
        k=steps*4
        back.extend([(0,1,3,2),(k+2,k+3,k+1,k)])
        B.add(v,f+back,stock)
        B.add(ink,[(a,a+6,a+7,a+1) for a in range(0,steps*6,2) if not (a%6==4 and style==2)],band)
        for j in range(18):
            a=pick((-1,1))*U(.6,1.01)
            with space(o,(0,0,a)):
                z=pick((-1,1))*U(.29,.447)*h
                face([(-.002,-r-.00097,z),(0,-r-.00099,z+U(.001,.00294)),(.001,-r-.001,z+.0004)],pick(('foxed','kraft','news')))
        if style in (0,2,3):
            with space(o,(0,0,-.925)):
                face([(-.005,-r-.0023,.451*h),(.005,-r-.00101,.494*h),(-.001,-r-.005,.282*h)],'cream')

def bottle(x,y,z,r,h,i=-1):
    m=pick(('amber','amber','bottle','bottle','cobalt','celadon'))
    neck=U(.51,.71)
    if i>=0:
        m=('amber','celadon','amber','bottle','china','cobalt')[i]
        neck=(.61,.652,.689,.559,.579,.667)[i]
    with space((x,y,z),(0,0,U(-.92,.15))):
        lathe(o,[(v*h,t*r) for v,t in [(0,.83),(.022,.971),(.049,1),(neck,1),(neck+.068,.903),(.79,.431),(.822,.401),(.898,.411),(.902,.507),(.955,.509),(.962,.387)]],m,20)
        cyl((0,0,.964*h),r*.348,.164*h,'kraft',14)
        ring((0,0,.962*h),r*.441,r*.059,m,16,o)
        if i>=0:bottle_trims(i,r,h)
        if rng.random()>.23:
            with local_stream(int(h*12345)): jar_label(r,.362*h,.34*h,i)
        else:
            ring((0,0,.822*h),r*.421,.0016,'string',16,o)
            wire([(0,-.424*r,h*.823),(.004,-r,h*.66),(0,-r*.999,h*.55)],.0014,'string')
            tag((.006,-r*1.05,h*.433),.032,h*.282,.12)

def tin(x,y,z,r,h):
    m=pick(('forest','claret','fawn','slate','steel','celadon','brass','nickel','moss'))
    with space((x,y,z),(0,0,U(-1,.11))):
        cyl((0,0,h*.5),r,h,m,24)
        cyl((0,0,h*.93),r*1.034,h*.14,'steel' if m=='steel' else m,24)
        for j in (.04,.87,.989): ring((0,0,j*h),r*1.012,.00154,'nickel',24,o,4)
        if h>.052:
            with local_stream(int(h*12345)): jar_label(r,h*.452,h*.519)
        else: disc((0,-r,h*.462),h*.123,.002,'gold',12)

def pot(x,y,z,r,h):
    m=pick(WOODS)
    with space((x,y,z)):
        lathe(o,[(h*z,r*w) for z,w in [(0,.82),(.055,1),(.112,.95),(.19,.868),(.53,.961),(.627,.994),(.652,.911),(.683,1),(.734,.99),(.809,.568),(.826,.163),(.923,.224),(.977,.163),(1,.06)]],m,20)
        ring((0,0,h*.66),.947*r,.0014,'brass',18,o)
        if x>-.65: pot_trim(r,h,round(h*1000+x*743))

def bell(x,y,z,r):
    with space((x,y,z)):
        lathe(o,[(r*a,r*b) for a,b in [(0,1),(.05,.978),(.11,.83),(.24,.74),(.62,.68),(.81,.55),(.884,.28),(.896,.131),(.99,.145)]],pick(('brass','gold','patina')),28)
        ring((0,0,.12*r),.843*r,.0016,'patina',24,o)
        cyl((0,0,r),.099*r,.144*r,'steel',12)

def spare(x,y,z,r,a,i):
    pitch,roll=U(.12,.29),U(-.34,.34)
    offset=r*sqrt(1-(sin(pitch)*cos(roll))**2)+.02*sin(pitch)*cos(roll)-.00064
    with space((x,y,z+offset),(-pitch,roll,a)):
        clock_face(r,i+1)
        spare_pattern(i,r)
        if i%2==0 or i==3:
            for j in range(3):
                with space(o,(0,U(-2.8,2.8),0)):
                    with local_stream(329+i*15+j): chip(r)
            with space(o,(0,U(.6,3.4),0)):
                with local_stream(560+i): crack(r)

def carriage(x,y,z,w,h,a,i):
    with space((x,y,z),(0,0,a)):
        m=('brass','ebon','patina','copper','forest')[i]
        d=w*U(.512,.76)
        box((0,0,h*.5),(.907*w,d,h*.879),m,.003)
        with local_stream(i+65): carriage_trim(w,h,d,i)
        for s in (-1,1):
            for t in (-1,1):
                cyl((s*.402*w,t*d*.409,.011),w*.064,.022,'brass')
                lathe((s*.437*w,t*d*.486,h*.5),[(f*h,r*w) for f,r in ((-.385,.061),(-.318,.058),(-.295,.043),(.285,.04),(.311,.063),(.383,.06))],'gold',12)
            for f in (.078,.912):
                box((0,0,h*f),(w,d+.014,h*.095),m,.002)
                box((0,0,h*(f+.038)),(w+.003,d+.019,h*.024),'gold',.001)
        wire([(-w*.274,0,h*.945),(-w*.274,0,h*1.062),(-w*.189,0,h*1.125),(w*.189,0,h*1.125),(w*.274,0,h*1.062),(w*.274,0,h*.945)],.004,'brass',9)
        with space((0,-d*.5-.012,h*.527)):
            clock_face(w*.395,i+1,True)
            disc((0,-.017,0),w*.38,.002,'glass',40)

def local_turn(ob,angles,label):
    # The mechanism leans in both planes. Rotate about its own spindle.
    initial=ob.matrix_world.to_quaternion()
    ob.rotation_mode='QUATERNION'
    from mathutils import Quaternion
    for f,a in angles:
        ob.rotation_quaternion=initial@Quaternion(Y,a)
        ob.keyframe_insert('rotation_quaternion',frame=f)
    action=ob.animation_data.action
    action.name=PREFIX+label
    for fc in action.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'

def test_wheel(rad,j):
    teeth=(33,21,34,23,15)[j]
    with batch('Test train %d'%j) as wheel:
        gear(rad,j,True)
        if j in (0,2):
            for i in range(6):
                with space(o,(0,(i+j*.318)*pi/3,0)):
                    disc((0,-.002,.704*rad),.00274,.0021,'patina',8)
                    disc((0,-.0032,.704*rad),.0015,.0012,'ink',7)
        if j in (1,3):
            ring((0,-.002,0),rad*.875,.00117,'nickel',32,rx,4)
    keys=[]
    # Two drops of the anchor per tooth. Small recoil at each release.
    pitch=(1,-1,1,-1,-1)[j]*pi/teeth
    for i in range(-2,24):
        for dt,b in [(-.11,0),(.81,1.072),(1.68,1)]:
            keys.append((3+6*i+dt,(i+b)*pitch))
    local_turn(wheel.ob,keys,'Test release %02d'%j)

def test_balance(r):
    # Pivot carried on a separate cock ahead of the exposed train.
    with space((-.096*r,-.044,-.02*r)):
        with batch('Compensated balance') as bal:
            ring(o,.0295,.00261,'copper',36,rx,6)
            ring((0,-.0014,0),.0296,.00151,'gold',36,rx,4)
            box(o,(.057,.0032,.0029),'satin',.00068,rot=(0,.121,0))
            for s in (-1,1):
                with space(o,(0,pi if s<0 else 0,0)):
                    for k in (-.57,-.33,.245,.517):
                        with space(o,(0,k,0)):
                            cyl((0,0,.0323),.00241,.0045,'gold',8)
            disc(o,.005,.007,'brass',12)
            disc((0,-.004,0),.0024,.003,'claret',10)
        local_turn(bal.ob,[(f,1.22*sin((f-3)*tau/12)) for f in range(-3,125)],'Bimetal balance')
        with local_stream(3347):
            line((0,.018,0),(0,-.002,0),.0029,'steel')
            wire([((.006+j*.000225)*sin(j*.309),.005,(.006+j*.000225)*cos(j*.309)) for j in range(89)],.00077,'blued',4)
            line((-.048,-.005,-.031),(0,-.005,0),.0037,'steel',7)
            disc((0,-.006,0),.006,.0027,'gold',12)
            disc((0,-.008,0),.003,.0026,'merlot',10)
            disc((-.049,.002,-.031),.006,.023,'patina',11)
            screw(-.049,-.01,-.031,.0044,'nickel')

def extra_engraving(r):
    # Fine overlapping rose-engine loops cut into the brass centre.
    with local_stream(11067):
        for n in range(4):
            for j in range(186):
                a=j*tau/186;b=(j+1)*tau/186
                u=.087+.0076*cos(20*a+n*1.4);v=.087+.0076*cos(20*b+n*1.4)
                if abs(u*sin(a))<.035 and u*cos(a)>.027: continue
                line_ink(sin(a)*u,cos(a)*u,sin(b)*v,cos(b)*v,-.00156,.00083,'patina' if n%2 else 'gold')
        for j in range(12):
            with space(o,(0,j*tau/12,0)):
                for s in (-1,1):
                    face([(s*.001,-.00116,.112),(s*.007,-.00116,.107),(s*.016,-.00116,.11)],'gold')
        # Chip beside the bottom hinge, and cracks in the white scale.
        for a in (2.17,4.126):
            with space(o,(0,a,0)):
                u=.001;v=r*.937
                for i in range(7):
                    xx,zz=u+U(-.0061,.0039),v-U(.0041,.0082)
                    line_ink(u,v,xx,zz,-.00135,.00109-i*.00008,'umber')
                    if i==2:line_ink(u,v,u+.009,v-.01,-.00136,.00074,'pencil')
                    u,v=xx,zz
        for j in range(180):
            a=pick((.292,2.234,3.449,4.186,5.07))+U(-.25,.24)
            with space(o,(0,a,0)):
                z=pick((.919,.636)) *r+U(-.003,.003)
                line_ink(-.001,z,U(0,.002),z+U(-.0021,.0008),-.00169,U(.00051,.00233),pick(('pencil','patina','dust','honey','ivory')))

def changeable_bezel(x,y,z,r,m):
    off=U(.022,.041);lean=U(-.042,.038);yaw=U(-.45,.27)
    if x==.116:yaw=-.79
    if x==-.63:yaw=-.432
    with batch('Bezel on nail',(x,y-off,z-.021),(lean,0,yaw)) as hoop:
        with space((0,0,-r)):
            n=48 if x>-.69 else 25
            ring(o,r,.004 if x!=.116 else .0053,m,n,rx,6)
            ring((0,-.0023,0),r-.0035,.0015,'brass' if x<0 else 'copper',n,rx,4)
            box((0,0,-r),(.012,.011,.01),m,.002)
            if x>-.69:
                with local_stream(round(1787+x*140)):
                    for j in range(17):
                        with space(o,(0,U(-3,3),0)):
                            u=U(-.003,.003)
                            line_ink(u,r-.002,u+.003,r+.001,-.00427,U(.00067,.00156),pick(('patina','gold','umber','nickel')))
                    for s in (-1,1):
                        with space(o,(0,.97*s,0)):
                            box((0,-.001,r),(.013,.009,.006),'patina',.0007)
                            screw(0,-.006,r,.00284,'nickel')
    if x in (.116,-.63,.037):
        # Small vibration in the loose brass rings. They remain seated on the pegs.
        for frame in range(-3,127,2):
            hoop.ob.rotation_euler.z=yaw+.059*sin(.083*frame+32*x)+.026*sin(.146*frame+8*x)
            hoop.ob.keyframe_insert('rotation_euler',index=2,frame=frame)
        hoop.ob.animation_data.action.name=PREFIX+'Rim settling'

def movement(x,y,z,r,a):
    # salvaged striking mechanism between two plates
    sway=U(-.146,.165)
    z+=r*(.9775*cos(sway)+.795*abs(sin(sway))-1)+.0022
    with space((x,y,z+r),(-.093,sway,a)):
        box((0,.025,0),(1.59*r,.005,1.955*r),'patina',.002)
        for s in (-1,1):
            box((s*.692*r,-.006,0),(.13*r,.006,1.88*r),'brass',.001)
            for t in (-1,1):
                cyl((s*.657*r,.007,t*.734*r),.066*r,.038,'brass',10,rx)
                box((0,-.004,t*.76*r),(1.421*r,.006,.197*r),'brass',.0015)
                screw(s*.655*r,-.011,t*.734*r)
        for j,(u,v,k) in enumerate([(-.32,.38,.433),(.393,.503,.273),(.223,-.168,.422),(-.422,-.483,.291),(.215,-.657,.179)]):
            with space((r*u,-.013-j*.002,r*v)):
                with local_stream(j+820):
                    if x==-.092: test_wheel(k*r,j)
                    else: gear(k*r,j,x>-.45 and z<2.39)
        if x==-.092:test_balance(r)
        if x>-.45 and z<2.39:
            with local_stream(int(r*15740)): escapement(r)

def key(x,y,z,a,m='brass'):
    with space((x,y,z),(0,a,0)):
        for s in (-1,1): ring((s*.012,0,.022),.012,.003,m,12,rx,5)
        cyl((0,0,-.009),.005,.056,m,9)
        box((0,0,.009),(.033,.009,.007),m,.001)
        box((0,0,-.037),(.013,.013,.019),m,.0008)


# Object placement on the west return

def display():
    # The two lower cabinets, then the higher wall racks. Setbacks are measured
    # from WEST_SHELF_EDGE, so a negative Y overhangs the nominal shelf lip.
    with batch('At the counter'):
        z=SHELVES[1][3]
        books(0,-.853,.272,z,.354,.275)
        books(1,.104,.224,z,.216,.254)
        books(0,-.398,.265,z,.343,.251,True)
        spare(-.583,.139,z,.131,-.51,0)
        carriage(.012,.05,z,.173,.236,-.919,0)
        movement(.307,.077,z,.103,-.813)
        for i,(x,y,r,h) in enumerate([(-.401,.073,.038,.189),(-.273,.119,.037,.143),(-.163,.104,.052,.218),(-.306,-.027,.034,.134),(-.193,-.026,.032,.123),(.144,.036,.029,.107)]):
            bottle(x,y,z+(.0052 if i==0 else 0),r,h,i)
        # Stopped, lying on its back
        with space((-.817,.097,z+.0233),(-pi/2,0,.14)):
            clock_face(.102,4)
            for a,l in ((.71,.061),(5.38,.08)):
                with space((0,-.004,0),(0,a,0)):
                    box((0,0,.5*l),(.005,.002,l),'ink')
        tin(-.928,.209,z,.043,.088)
        pot(.383,.143,z,.048,.126)
        clothes(-.45,-.054,z,.203,.342,'slate',7)
    with batch('Enamel and chimes'):
        z=SHELVES[3][3]
        books(2,-.13,.294,z,.413,.247)
        books(2,-1.918,.216,z,.199,.227,True)
        spare(.216,.123,z,.133,-.712,2)
        carriage(-.641,.109,z,.141,.213,-.54,1)
        for i in range(4): bell(-.441+i*.107,.202+(i%2)*.065,z,U(.039,.045))
        for i,(x,r,h) in enumerate([(-.445,.039,.098),(-.339,.05,.164),(-.229,.038,.068),(-.146,.035,.089)]):
            yy=.077+U(-.009,.014)
            pot(x,[.034,.046,.031,yy][i],z,r,h)
        movement(-.022,.103,z,.068,-.699)
        spare(-.861,.151,z,.108,-.658,3)
        spare(-1.236,.153,z,.092,-.315,4)
        for i in range(5): tin(-1.946+i*.141,.117,z,U(.045,.062),U(.049,.157))
        for i in range(4): bottle(-1.098+i*.083,.324,z,U(.024,.036),U(.103,.231))
    with batch('Carriage shelf'):
        z=SHELVES[4][3]
        books(3,-.914,.188,z,.291,.242)
        carton(.227,.41,z,.167,.188,.114)
        books(1,-.321,.243,z,.389,.247,True)
        carriage(.371,.164,z,.159,.222,-1.219,2)
        spare(-.505,.173,z,.119,-.534,5)
        movement(-.092,.148,z,.115,-.864)
        movement(-1.343,.149,z,.109,-.52)
        carriage(-1.074,.197,z,.166,.208,-.467,3)
        for i in range(3): bottle(-1.681+i*.094,.158,z,U(.031,.041),U(.095,.197))
        for i in range(2): pot(-.343+i*.097,.104 if not i else .145,z,.043,U(.093,.118))
        clothes(-1.452,.066,z,.261,.269,'moss',3)
    with batch('Escapements'):
        z=SHELVES[5][3]
        books(4,-.525,.181,z,.335,.265)
        books(5,-.107,.234,z,.433,.292)
        carriage(-1.381,.179,z,.18,.244,-.553,4)
        spare(.19,.098,z,.129,-.654,6)
        spare(-.768,.179,z,.128,-.851,7)
        spare(-1.766,.125,z,.138,-.384,8)
        for i in range(4): bottle(-1.215+.108*i,.123,z,U(.034,.047),U(.127,.201))
        for i in range(2): movement(-.119-i*.198,.074,z,.078,-.605)
        for i in range(2): bell(.319-i*1.829,.076,z,.047)
    with batch('Cutters and brass'):
        z=SHELVES[6][3]
        carton(-1.402,.302,z,.318,.293,.268)
        books(3,-.071,.289,z,.415,.248,True)
        for i in range(3): spare(-1.022+.318*i,.317,z,U(.101,.132),U(-.8,-.28),9+i)
        for i in range(2): movement(.023+.222*i,.148,z,.102,-.593)
        for i in range(4): tin(-.732+i*.143,.152,z,U(.042,.058),U(.063,.101))
    with batch('Forgotten end'):
        z=SHELVES[0][3]
        for i in range(4):
            bottle(-2.056+.103*i,.18,z,U(.031,.046),U(.111,.207))
            tin(-1.567+.129*i,.18,z,U(.041,.058),U(.071,.122))
        clothes(-1.6,.054,z,.28,.571,'linen',13)
        z=SHELVES[2][3]
        for i in range(3): pot(-1.98+i*.117,.247,z,U(.039,.052),U(.086,.153))
        bell(-1.471,.356,z,.071)
        for i in range(2): bundle(-1.186,.319,z+i*.069,.167,.261,.066)
# Shelf wear lives with the joinery and uses a private seed so a repair doesn't
# change the contents. Each item is in the shelf frame described in the header.

@contextmanager
def local_stream(k):
    state=rng.getstate()
    rng.seed(SEED+k)
    try: yield
    finally: rng.setstate(state)


# Repairs and tool storage

def plank(k,left,right,front,height,d,m):
    with local_stream(1700+k):
        chips={1:[(-.743,.093,.012),(-.123,.063,.005),(.222,.084,.017)],
               3:[(-1.17,.092,.016),(-.51,.031,.006),(.031,.096,.019),(.328,.044,.012)],
               4:[(-.692,.114,.007),(.223,.109,.015)],
               5:[(-.371,.067,.011),(-.12,.07,.014),(.35,.035,.008)]}.get(k,[])
        sections=[(left,0)]
        for x,w,gap in chips:
            sections.extend((x+w*(j/11-.5),gap*U(.18,1.17)*sin(j*pi/11)**.5) for j in range(12))
        sections.append((right,0))
        v=[]; f=[]; light=[]
        for i,(x,b) in enumerate(sections):
            contour=[(0,-.034),(.003,-.038),(d-.002,-.038),(d,-.036),(d,-.002),(d-.002,0),(.002+b,0),(.0001,-.003-.72*b)]
            v.extend((x,front+y,height+z) for y,z in contour)
            if i>0:
                j=(i-1)*8
                for a in range(8):
                    n=j+(a+1)%8
                    item=(j+a,n,n+8,j+a+8)
                    (light if a==6 and max(b,sections[i-1][1])>.002 else f).append(item)
        f.extend([tuple(reversed(range(8))),tuple(range(len(v)-8,len(v)))])
        B.add(v,f,m)
        if light: B.add(v,light,'pear')
        # Splinters and the polished through portions of the lip
        for i in range(72):
            x=U(left+.084,right-.096)
            w=U(.004,.069); y=front-.00031; z=height-U(.009,.034)
            if i%2:
                y-=.005
                z=height-U(.025,.031)
            face([(x-w*.58,y,z-.0003),(x+w*.55,y,z),(x+w*.28,y,z+U(.0003,.0022)),(x-w*.53,y,z+.00088)],pick(('honey','pear','ebon','walnut','elm')))
        for x in (left+.032,right-.027):
            screw(x,front-.0062,height-.03,U(.003,.005),'steel')
        if k in (1,3,4,5):
            for i in range(145):
                x=U(max(left,-.927),right-.01); y=front+U(.007,.083)
                r=.00024+.00154*rng.random()**2; zz=height+.00032
                face([(x-r,y,zz),(x+.7*r,y-r*.75,zz),(x+r,y+.43*r,zz),(x,y+r,zz)],pick(('fawn','ink','dust','honey','walnut')))

def wire_repair():
    _,end,y,z=SHELVES[3]
    # Failed split by the end of the board. Stapled tin patch and wire looped
    # through drilled holes, with the ends twisted together just under the lip.
    with space((end-.102,y,z)):
        panel([(-.064,-.033),(.062,-.033),(.073,-.005),(-.06,-.003)],-.008,.003,'steel')
        for x in (-.048,-.019,.027,.049): screw(x,-.011,-.018,.004,pick(('nickel','brass','steel')))
        for j in range(4):
            x=.008*j-.002
            r=U(-.003,.003)
            wire([(x,.061,-.04),(x,.062,.0003),(x,.059,.002),(x,.008,.002),(x-.004,-.007,-.001),(x+r,-.013,-.009),(x+r,-.014,-.033),(x+r,-.01,-.04),(x,.006,-.042),(x,.061,-.04)],.0014,'copper',6)
        for s in (-1,1):
            wire([(.009+s*.0024*cos(i*.67),-.013+s*.0024*sin(i*.67),-.04-.00165*i) for i in range(15)]+[(.011+s*.015,-.014,-.077)],.0014,'copper')

def arc_ink(x,z,r,y,w,m='pencil',span=1):
    n=48
    v=[(x+R*sin(i*tau*span/n),y,z+R*cos(i*tau*span/n)) for i in range(n+1) for R in (r-w*.5,r+w*.5)]
    B.add(v,[(i,i+2,i+3,i+1) for i in range(0,n*2,2)],m)

def line_ink(x,z,u,v,y,w,m='pencil'):
    a=math.atan2(x-u,z-v)
    b=cos(a)*w*.5; c=-sin(a)*w*.5
    face([(x-b,y,z-c),(u-b,y,v-c),(u+b,y,v+c),(x+b,y,z+c)],m)

def chart_wheel(x,z,r,n,angle):
    with space((x,-.0016,z),(0,angle,0)):
        arc_ink(0,0,r,0,.00164,'pencil')
        arc_ink(0,0,r*.84,0,.00092,'pencil')
        arc_ink(0,0,r*.19,0,.0012,'pencil')
        disc((0,-.0001,0),.003,.00021,'slate',10)
        for i in range(n):
            with space(o,(0,i*tau/n,0)):
                line_ink(0,r,0,r*1.106,-.00016,min(r*.087,.003))
        for i in range(6):
            with space(o,(0,i*pi/3,0)):
                for s in (-1,1):
                    line_ink(s*.001,.189*r,s*.001,.84*r,0,.0009)

@contextmanager
def uniform_scale(factor):
    global T
    before=T
    T=T@Matrix.Diagonal((factor,factor,factor,1.))
    try: yield
    finally: T=before

def drawing():
    labels={ob.name for ob in col.objects if ob.type=='FONT'}
    with batch('Planche IX',(-.565,-.092,2.034),(0,0,-.847)) as plate:
        # Clip holds a small technical plate at the top.
        with space(o,(.021,.137,0)), uniform_scale(.825):
            # Fiberboard with older pin holes along both sides
            box((0,.001,-.122),(.198,.006,.269),'umber',.0017)
            box((0,-.0026,-.122),(.177,.001,.244),'cream',.00042)
            for s in (1,-1):
                line_ink(.081*s,-.007,.081*s,-.237,-.0035,.0013)
                line_ink(-.081,-.122+s*.115,.081,-.122+s*.115,-.0035,.0013)
            for j in range(19):
                s=-1 if j%2 else 1
                disc((.091*s,-.0026,U(-.235,.003)),U(.0009,.0024),.00035,'ink',6)
            with space((0,-.0025,-.124)):
                text('ÉCHAPPEMENTS',(0,-.001,.099),.019,'pencil')
                text('PL. IX',(.053,-.001,.079),.011,'pencil')
                line_ink(-.068,.084,.068,.084,-.001,.001,'claret')
                chart_wheel(-.023,.032,.038,30,.25)
                chart_wheel(.033,-.008,.027,24,.74)
                chart_wheel(-.019,-.04,.031,26,.03)
                # section lines, construction arcs, numbered callouts
                arc_ink(-.023,.032,.046,-.0011,.0007,'claret',.72)
                line_ink(-.072,.032,.059,.032,-.0013,.0006,'claret')
                line_ink(-.023,.078,-.023,-.079,-.0013,.0006,'claret')
                line_ink(.063,-.042,-.061,-.042,-.0012,.0006,'claret')
                for x,z,a in ((.04,.042,'A'),(.043,-.053,'B'),(-.059,-.027,'C')):
                    text(a,(x,-.0012,z),.014,'pencil')
                line_ink(-.017,-.076,-.014,-.078,-.00154,.0011,'pencil')
                pen('ROUE A 30 DENTS',(0,-.0013,-.083),.00736,'pencil',0,0)
                for i in range(3):
                    z=-.094-i*.0076
                    for j in range(6):
                        x=-.066+.023*j
                        line_ink(x,z,x+U(.009,.021),z,-.0012,.00174)
                arc_ink(.044,-.059,.016,-.00141,.0013,'claret')
                for j in range(27):
                    disc((U(-.08,.08),-.00092,U(-.111,.108)),U(.00045,.0021),.00026,'fawn',6)
            box((-.056,-.004,-.011),(.039,.0012,.016),'kraft',rot=(0,.303,0))
            box((.054,-.004,-.235),(.062,.0012,.016),'kraft',rot=(0,-.302,0))
            screw(-.056,-.006,-.008,.004)
            screw(.057,-.006,-.237,.003)
            # Black bulldog clip
            box((0,-.004,.001),(.043,.019,.026),'black',.002)
            cyl((0,-.016,-.011),.003,.044,'nickel',12,(0,pi/2,0))
            ring((0,-.007,.019),.014,.0021,'steel',12)
            with local_stream(3101):
                for j in range(53):
                    u=U(-.084,.085)
                    t=pick((-.239,-.016,-.223))+U(-.004,.004)
                    line_ink(u,t,u+U(.0006,.0037),t+U(.002,.0057),-.00357,U(.00061,.00211),'foxed')
                pen('15/9',(.046,-.00391,-.116),.0094,'claret',-.19)
    for ob in col.objects:
        if ob.type=='FONT' and ob.name not in labels:
            ob.parent=plate.ob
            ob.matrix_parent_inverse=plate.ob.matrix_world.inverted()
    animate(plate.ob,lambda f:.012*sin(.155*f+1.62)+.005*sin(.102*f),range(-2,126,2))
    line((-.565,-.092,2.034),(-.565,.021,2.034),.005,'steel')
    screw(-.565,-.018,2.035,.006,'brass')

def nail(x,y,z,reach=.026):
    line((x,y-.004,z),(x,y-reach,z+.002),.0029,'steel',8)
    screw(x,y-reach,z+.002,.005,pick(('nickel','patina','steel')))


def intake_stock():
    # Different runs of paper from the shop, a stationer and a parts supplier.
    for m,c in [('carbon',(.329,.493,.505)),('coral',(.76,.379,.245)),('manila',(.595,.375,.155)),
                ('gummed',(.649,.431,.137)),('cardboard',(.335,.169,.067)),('foxed',(.451,.261,.106)),
                ('chalk',(.79,.746,.628)),('palegreen',(.481,.593,.391)),('merlot',(.311,.027,.022))]:
        material(m,c,.76,0,(51,73,80))

def note_lines(w,h,x,y,z,rows,m):
    # Irregular nib marks on the lines for parts and costs
    for j in range(rows):
        u=x+U(-.082,.066)*w; v=z-j*h; base_v=v
        for k in range(14):
            u1=u+U(.021,.097)*w
            v1=base_v+U(-.149,.313)*h+(.25*h if k%3==2 else 0)
            if k!=8 and k!=12: line_ink(u,v,u1,v1,y,U(.087,.157)*h,m)
            u,v=u1,v1

def counterfoil(i,w,h):
    # Local origin is the hole, so type and eyelet turn with the card.
    with local_stream(2400+i):
        w=w*(1.44,.78,1.26,.84,1.05,.67,1.31,.62)[i%8]
        h=h*(1.06,.85,1.2,1.19,.94,.66,.79,1.35)[i%8]
        kind=i%4
        a=w*.5
        if kind==0:
            # Scar of the perforations and one dog ear on a numbered blue repair slip
            pts=[(-a,.105*h),(-a,-.872*h)]
            for j in range(22):
                pts.append(((j/22-.5)*w,-.881*h+U(-.0028,.0029)))
            panel(pts+[(a,-.87*h),(a,-.077*h),(.331*w,.121*h)],0,.0011,'carbon' if not i else 'palegreen')
            for k in range(4):
                b=(-.143-.187*k)*h
                line_ink(-.468*w,b,.465*w,b,-.00072,.00108,'midnight')
            for k in range(10):
                b=(k-4.5)*w*.091
                line_ink(b,-.788*h,b+.003,-.788*h,-.00074,.001,'pencil')
            line_ink(.186*w,-.333*h,.186*w,-.697*h,-.00072,.0011,'midnight')
            pen('N '+str(1824+i*19),(-.006,-.00089,-.23*h),.122*w,'claret',0,.027)
            pen('REGLAGE' if not i else 'PIVOTS',(0,-.0008,-.085*h),.084*w,'midnight',0,0)
            note_lines(w*.716,h*.175,-.409*w,-.00092,-.46*h,2,'pencil')
            pen('8',(.318*w,-.00084,-.483*h),.152*w,'ink',-.132)
            face([(.33*w,-.0006,.12*h),(.5*w,-.0006,-.077*h),(.27*w,-.004,-.053*h)],'news')
            disc((-.311*w,-.001,-.613*h),.092*w,.00042,'merlot',9)
            pen('X',(-.311*w,-.0013,-.613*h),.101*w,'cream',.016)
        elif kind==1:
            # A cut scrap from a carton sleeve, punched off centre and tied sideways
            panel([(-a,-.66*h),(-.29*w,-.882*h),(.331*w,-.81*h),(a,-.78*h),(.433*w,.081*h),(-.214*w,.15*h),(-a,.062*h)],0,.0016,'cardboard')
            face([(-a,-.0009,-.659*h),(-.21*w,-.0022,-.566*h),(-.29*w,-.0009,-.884*h)],'manila')
            pen(str(63+4*i),(-.001,-.001,-.321*h),.33*w,'chalk',-.139,.13)
            line_ink(-.348*w,-.566*h,.36*w,-.509*h,-.00098,.00178,'cream')
            for j in range(3):
                u=(-.167+.143*j)*w
                line_ink(u,-.61*h,u+.003,-.77*h,-.0011,.0011,'ink')
            face([(-.44*w,-.00089,.087*h),(-.079*w,-.001,-.031*h),(-.11*w,-.001,-.15*h),(-a,-.0011,-.011*h)],'gummed')
        elif kind==2:
            # folded invoice, corner peeling away, burgundy rubber band round the fold
            with space((0,.001,0),(0,-.094,0)):
                panel([(-a,-h*.833),(.453*w,-.875*h),(a,.05*h),(-a,.07*h)],0,.001,'coral')
            panel([(-a*.965,-h*.812),(.269*w,-.818*h),(a,-.633*h),(a,.108*h),(-a,.103*h)],0,.001,'fawn')
            face([(.269*w,-.00062,-.818*h),(a,-.00069,-.633*h),(.183*w,-.005,-.68*h)],'ivory')
            pen('N '+str(934+i),(0,-.00094,-.513*h),.129*w,'ink',.114)
            for t in (.313,.61,.12):
                line_ink(-.43*w,-h*t,.428*w,-h*t,-.00087,.00111,'claret')
            note_lines(w,.106*h,-.413*w,-.00089,-.204*h,1,'midnight')
            note_lines(.776*w,.089*h,-.42*w,-.00092,-.686*h,2,'pencil')
            for a1 in (.339,.367):
                wire([(-a,.002,-h*a1-.004),(-a-.0009,-.0017,-h*a1-.004),(a+.0007,-.00179,-h*a1+.004),(a,.002,-h*a1+.004)],.00127,'merlot',5)
        else:
            tag((0,0,-.36*h),w,h,0,'kraft' if i==3 else 'cream')
            return
        disc((0,-.00103,0),min(.006,.127*w),.0008,'brass' if i%2 else 'steel',12)
        disc((0,-.00149,0),.00292,.00044,'ink',9)
        for j in range(12):
            u=U(-.453,.387)*w; v=pick([U(-.749,-.712),U(-.078,.027)])*h
            face([(u,-.00086,v),(u+U(.0009,.003),-.00086,v-.001),(u+.0013,-.00086,v+U(.00086,.0037))],'foxed')

def loose_dockets():
    with local_stream(22008):
        with batch('Cast off stubs'):
            for i,x,y,z,a in [(0,-.654,-.022,.9863,.216),(1,.248,-.004,.9861,-.379),(2,.122,.02,1.358,-.217)]:
                with space((x,y,z),(-pi/2,0,a)):
                    counterfoil(i,.035,.054)
                    wire([(0,-.002,0),(-.003,-.002,.007),(-.007,-.002,.014),(-.021,-.0016,.016),(-.022,-.0016,.022),(-.014,-.0016,.023)],.0011,'string')
            # Chalk numbers, cancelled jobs. Some order numbers have been rubbed out.
            for k,x,number in [(1,-.644,'52'),(1,.111,'46'),(3,-.011,'21/7'),(4,.044,'35'),(5,-.375,'9')]:
                _,_,y,z=SHELVES[k]
                with space((x,y-.00016,z-.012),(0,U(-.075,.049),0)):
                    pen(number,(0,0,0),.0135,'chalk',U(-.091,.013),.164)
                    if k%2:
                        line_ink(-.024,-.004,.021,.006,-.00036,.00165,'linen')
                    for j in range(7):
                        u=U(-.022,.009); v=U(-.006,.006)
                        line_ink(u,v,u+U(.003,.019),v+U(-.002,.003),-.00039,U(.00052,.0013),'dust')

def swinging_tag(x,y,z,w,h,angle,i):
    # loose service docket hung on string, without render-time drivers
    reach=.047
    nail(x,y,z,reach+.006)
    with batch('Docket %02d'%i,(x,y-reach,z+.002),(0,0,U(-1.22,-.74))) as b:
        L=U(.038,.083)
        L=min(L,.056) if i==2 else L
        with local_stream(6311+i):
            wire([(-.002,0,-.003),(-.002,0,.004),(.002,0,.003),(.005,-.002,-L*.693),(0,-.002,-L),(-.003,-.003,-L+.002)],.00142,'string' if i%2 else 'linen')
            with space((0,0,-L),(U(-.09,.14),U(-.157,.197),0)):
                counterfoil(i,w,h)
    animate(b.ob,lambda f:angle+.082*sin(tau*f/(33+i%5)+i)*(.51+.49*cos(tau*f/115+i)),range(-2,126,2))
    obj=b.ob
    turn=obj.rotation_euler.z+(.59 if i in (2,5) else (-.42 if i==1 else -.09))
    for f in range(-4,129,3):
        obj.rotation_euler.z=turn+(.153 if i in (1,2,4) else .07)*sin(f*.086+i*3.1)+.044*sin(f*.164+i)
        obj.keyframe_insert('rotation_euler',index=2,frame=f)

def sundries():
    with batch('Rings and springs'):
        # deliberately concentrated groups on brass pins with some vacant holes
        for k,x,r,m in [(3,-1.56,.043,'gold'),(3,-1.26,.078,'patina'),(3,-1.255,.052,'gold'),
                        (3,-.63,.077,'brass'),(3,-.60,.062,'steel'),(3,.116,.055,'brass'),
                        (4,-.82,.083,'nickel'),(4,-.786,.071,'copper'),
                        (4,.037,.056,'brass'),(5,-.863,.082,'gold'),(5,-.823,.071,'patina'),(5,-.742,.043,'black')]:
            left,right,y,z=SHELVES[k]
            nail(x,y,z-.021,.047)
            changeable_bezel(x,y,z,r,m)
        for i,(k,x) in enumerate([(3,-.979),(3,-.911),(3,-.833),(3,-.35),(3,.143),
                   (4,-1.212),(4,-1.159),(4,-1.02),(4,-.606),(4,-.537),(4,-.13),
                   (5,.181),(5,.253),(5,.326)]):
            _,_,y,z=SHELVES[k]
            nail(x,y,z-.019)
            key(x,y-.018,z-.045,U(-.33,.34),pick(METALS))
        for i in range(COILS):
            # coils hung off small pegs in front of the archives
            x=-2.014+i*.208
            nail(x,.106,.808,.028)
            wire([(x+(.052-j*.000183)*cos(.37*j),.086,.757+(.052-j*.000183)*sin(.37*j)) for j in range(129)],.00199,'steel',4)
        for j in range(DUST_RINGS):
            x=U(-.86,.42); y=U(.014,.232)
            r=U(.021,.052)
            arc=[(x+cos(i*.22)*r,y+sin(i*.22)*r,.98462) for i in range(25)]
            wire(arc,.00094,'dust',3)
        for j in range(27):
            k=pick((3,4,5))
            _,end,y,z=SHELVES[k]
            screw(U(-1.68,end-.052),y-.0004,z-.014,.003,'patina')
        for i,(k,x) in enumerate([(3,-.463),(3,.224),(3,-.852),(4,-.713),(4,-.44),(5,-.956),(5,-.22),(6,.205)]):
            _,end,y,z=SHELVES[k]
            swinging_tag(x,y,z-.018,U(.041,.058),U(.07,.095),U(-.204,.074),i)
        wire_repair()
        with local_stream(899): bin_tags()
        apron()
        drawing()

def missing_plate():
    # Cleaner amber varnish where a long stock label protected the shelf.
    for k,x,width in ((3,-.547,.167),(4,.239,.206),(5,-.681,.127)):
        left,right,y,z=SHELVES[k]
        with space((x,y-.00034,z-.0122),(0,U(-.012,.012),0)):
            box(o,(width,.00051,.0154),'elm' if k==4 else 'honey')
            for i in range(19):
                t=U(-.49,.463)*width
                line_ink(t,U(-.007,.007),t+.008,U(-.006,.007),-.00031,.00054,pick(('kraft','pear','honey','walnut')))
            for s in (1,-1):
                for i in range(6):
                    x0=s*U(.431,.523)*width; z0=U(-.0076,.0061)
                    disc((x0,-.00043,z0),U(.0016,.003),.00042,'walnut',7)
                    disc((x0,-.00084,z0),.00121,.00046,'ink',7)
            screw(-width*.439,-.003,.002,.004,'black')
            if k==4:
                face([(-.091,-.001,.006),(-.077,-.002,.007),(-.069,-.002,-.002),(-.084,-.006,-.017),(-.091,-.003,-.011)],'fawn')
                face([(.09,-.001,.007),(.101,-.003,.006),(.097,-.006,-.009)],'cream')

def calendar():
    # Cut-off calendar on the exposed end panel. A page held by the last
    # staple and a few handwritten numbers on the side of the cupboard.
    with space((-.9778,.103,.646),(0,.043,-pi/2)):
        box((0,-.002,0),(.174,.004,.251),'forest',.001)
        box((0,-.006,0),(.155,.005,.23),'cream',.001)
        box((0,-.009,.082),(.155,.001,.052),'claret')
        pen('NOVEMBRE',(0,-.0101,.08),.015,'ivory',0,0)
        pen('1964',(0,-.009,-.082),.018,'ink',0,0)
        for i in range(30):
            n=i+6
            pen(str(i+1),(((n%7)-3)*.021,-.0097,.04-.018*(n//7)),.00854,'ink' if n%7<6 else 'claret',0,0)
        for i in range(5):
            line_ink(-.063,.03-i*.018,.063,.03-i*.018,-.009,.0005,'dust')
        arc_ink(-.042,.004,.0092,-.0102,.00166,'red')
        for s in (-1,1):
            screw(.061*s,-.01,.105,.0034,'brass')
        for j in range(30):
            x=U(-.072,.082); z=U(-.151,-.334)
            line_ink(x,z,x+U(-.005,.021),z+U(-.008,.02),-.00025,.0013,pick(('pencil','honey','dust')))
        # lower till numbers in chalk
        pen('247',(.033,-.00045,-.165),.0201,'linen',-.07)
        pen('8-6',(.029,-.00045,-.197),.017,'fawn',.056)

def crank(x,y,z):
    # A removable winding crank with horn grip
    with space((x,y,z),(0,.186 if x>0 else -.29,-.725 if x>0 else -1.102)):
        ring((0,0,0),.011,.0035,'brass',16)
        line((0,0,-.009),(.026,0,-.047),.005,'brass',10)
        line((.026,0,-.047),(.012,0,-.092),.005,'brass',10)
        cyl((.012,0,-.092),.008,.031,'patina',12,rx)
        lathe((.012,-.012,-.092),[(0,.006),(.005,.009),(.018,.011),(.033,.012),(.041,.008)],'ebon',14,rx)
        screw(.012,-.054,-.092,.004,'nickel')
        box((0,.019,.001),(.014,.026,.014),'brass',.001)
        box((0,.033,.001),(.01,.002,.01),'ink')

def shelf_history():
    with local_stream(248):
        with batch('Signs of service'):
            missing_plate()
            tool_chip()
            calendar()
            nail(-.211,.012,1.336,.038)
            crank(-.211,-.02,1.326)
            nail(.22,.078,1.67,.038)
            crank(.22,.046,1.66)
            # pencil left against the stopped dial
            with space((-.741,-.029,.9919),(0,0,.014)):
                line((-.107,0,0),(.043,0,0),.0054,'claret',6)
                line((-.094,0,0),(-.089,0,0),.0057,'gold')
                lathe((.043,0,0),[(0,.0054),(.015,.0014)],'pear',6,(0,pi/2,0))
                line((.058,0,0),(.061,0,0),.00121,'ink')
            # paper held under a corner of the box
            with space((-.798,.018,.9862),(-pi/2,0,-.21)):
                box(o,(.127,.00057,.127),'cream')
                line_ink(-.051,.039,.054,.039,-.00041,.002,'claret')
                pen('JANVIER',(0,-.00049,.046),.0087,'pencil')
                for j in range(7):
                    marks((0,-.00061,.025-j*.0096),.107,.0094,1)
            # Engraved numbers on the drawers' bottom bins
            for i in range(6):
                x=-.949+(i+.5)*1.403/6
                box((x,-.016,.107),(.089,.007,.021),'patina',.0011)
                pen('B-'+str(i+1),(x,-.0198,.107),.011,'cream',0,0)
                for s in (-1,1): screw(x+s*.037,-.019,.107,.003,'nickel')

def pot_trim(r,h,seed):
    with local_stream(1621+seed):
        # lids marked with the stamp of a batch of parts
        for t in (.12,.606,.762):
            ring((0,0,h*t),(.917 if t<.2 else (.986 if t<.7 else .796))*r,.0015,'ebon',18,o,4)
        with space((0,0,h*.4),(0,0,U(-1.15,-.372))):
            w=r*.91
            box((0,-r*.946,0),(w,.0034,.022),'patina',.001)
            box((0,-r*.993,0),(.821*w,.0015,.016),'cream',.00052)
            pen(str(rng.randrange(14,99)),(0,-r*1.023,0),.012,'ink',0,.12)
        if seed%2:
            # a brass turned finial
            cyl((0,0,h*.964),r*.168,h*.106,'patina',12)
            ring((0,0,h*.991),r*.161,.00166,'gold',12,o,4)
        else:
            for s in (-1,1):
                ring((0,0,h*.269+s*.002),.892*r,.00124,'pear',18,o,4)

def stock():
    rng.seed(ARCHIVE_SEED)
    pigeon_stock()
    rng.seed(STOCK_SEED)
    display()
    rng.seed(HARDWARE_SEED)
    sundries()
    shelf_history()



# Graduated arc fixed behind the lyre. The regulating index passes just in
# front of it. Each division subtends a tenth of a degree at the suspension.
def beat_plate():
    with batch('Porcelain beat scale',(0,.165,1.98)):
        for s in (-1,1):
            b=s*.137
            box((b,.075,-1.099),(.012,.163,.018),'brass',.0013)
            box((b,0,-1.099),(.043,.012,.022),'patina',.002)
            screw(b,-.007,-1.099,.005,'gold')
        def band(R,H,y,thick,m,count=26,limit=.112):
            pts=[]
            for sign in (1,-1):
                for j in range(count+1):
                    a=sign*(j*2/count-1)*limit
                    t=R+H*.5*sign
                    pts.append((sin(a)*t,-cos(a)*t))
            panel(pts,y,thick,m)
        band(1.099,.05,0,.009,'gold')
        band(1.099,.043,-.0048,.0014,'ivory',limit=.109)
        for i in range(-25,26):
            with space(o,(0,.00349*i,0)):
                major=i%5==0
                line_ink(0,-1.079,0,-1.098 if major else -1.09,-.00587,.002 if major else .00105,'red' if not i else 'ink')
                if major: pen(str(abs(i)//5),(0,-.006,-1.1085),.0107,'red' if not i else 'ink',0,0)
        for s in (-1,1): screw(.113*s,-.006,-1.092,.004,'brass')

def beat_index():
    with space((0,0,-1.038)):
        lathe(o,[(-.011,.006),(-.008,.012),(-.004,.016),(.004,.016),(.007,.012)],'gold',20)
        for i in range(18):
            with space(o,(0,0,tau*i/18)):
                box((0,-.016,0),(.0018,.0015,.008),'patina')
        panel([(-.004,-.008),(-.0025,-.038),(-.008,-.036),(0,-.056),(.008,-.036),(.0025,-.038),(.004,-.008)],0,.0036,'gold')
        face([(-.006,-.002,-.037),(0,-.002,-.055),(.006,-.002,-.037)],'red')

def case_fittings():
    with local_stream(71233):
        beat_plate()
        with batch('Key to glass door',(-.184,.004,1.184)):
            # The bow is cocked in the keyhole, a loop of faded silk slips over it.
            lathe(o,[(-.007,.004),(.018,.004),(.02,.007),(.024,.007),(.028,.004)],'gold',14,rx)
            with space((0,-.041,0),(.23,-.17,.06)):
                ring(o,.015,.0036,'brass',18,(0,pi/2,0))
                disc((0,.015,0),.005,.005,'gold',9)
            for s in (-1,1):
                wire([(s*.002,-.037,-.011),(s*.004,-.041,-.016),(s*.005,-.047,-.021),(s*.009,-.044,-.034),(s*.003,-.046,-.055)],.0022,'claret',5)
            with batch('Faded tassel',(0,-.045,-.054)) as tuft:
                lathe(o,[(-.028,.011),(-.024,.008),(-.021,.006),(-.012,.009),(-.006,.008),(0,.004)],'claret',16)
                cyl((0,0,-.021),.008,.004,'gold',16)
                for j in range(29):
                    a=j*2.4
                    r=U(.004,.014)
                    wire([((.005+r*t)*cos(a+.63*t)+.004*t*t,(.006+.63*r*t)*sin(a+.63*t),-.023-.049*t-U(0,.008)*t*t) for t in (0,.29,.62,1)],U(.0013,.0026),pick(['claret','claret','red','umber','claret','ochre']),4)
            animate(tuft.ob,lambda f:.049*sin(.181*f)+.019*sin(f*.078),range(-2,126,2))
        with batch('Veneer and mounts'):
            # Parquetry fillet in two species of light wood with dark glue lines
            for s in (-1,1):
                for j in range(39):
                    x=-.151+j*.0077
                    z=.121*s+.32
                    face([(x,.00427,z-.0028),(x+.0057,.00427,z-.0028),(x+.009,.00427,z+.0028),(x+.0034,.00427,z+.0028)],pick(['honey','pear','pear']) if j%2 else 'ebon')
                for j in range(29):
                    x=s*.156
                    z=.205+j*.0078
                    face([(x-.003,.00426,z),(x+.003,.00426,z+.0038),(x+.003,.00426,z+.0095),(x-.003,.00426,z+.0057)],'pear' if j%2 else 'ebon')
                for t in (-1,1):
                    with space((.135*s,.0035,.32+.093*t)):
                        flower(o,.017,'honey',6)
                        for j in range(6):
                            R=.024+j*.009
                            for k in (-1,1):
                                u=R-.006
                                x=-s*R
                                z=-t*(.003+.007*sin(R*62))
                                face([(-s*u,0,z),(x,0,z+k*.007),(-s*(R+.009),0,z+k*.008),(x,0,z+k*.002)],'pear' if k>0 else 'oak')
                for z in (.879,1.374):
                    if s==1:
                        for j in (-1,1):
                            with space((.194,.003,z+.017*j)):
                                panel([(-.02,-.007),(-.012,-.014),(.015,-.014),(.015,.014),(-.009,.014),(-.02,.007)],0,.003,'patina')
                                screw(-.009,-.002,0,.0041,'brass')
            for i in range(32):
                with space((0,.0023,.32),(0,tau*i/32,0)):
                    face([(-.003,0,.095),(0,0,.085),(.003,0,.095)],'satin' if i%2 else 'honey')
            star((0,.0019,.32),.026,8,.39,'satin','rose')

def tray_parts(k):
    # End-on stock of split-collet punches, glass sleeves, wire bobbins
    # and screw-top tins. Their different heights break up the drawer outline.
    with local_stream(8890+k):
        with batch('Mixed stock %d'%k):
            tall=k in (31,48)
            rows=4 if tall else 3
            for i in range(5):
                for j in range(rows):
                    x=-.039+i*.0194+U(-.0013,.0013)
                    y=.062+j*.018+.003*sin(4*i+k)+U(-.002,.002)
                    if not tall: y-=.015
                    if k in (21,36): y=.033+.0143*j+.002*sin(4*i+k)
                    if k==25: y=.037+.017*j+.002*sin(4*i+k)
                    rad=U(.0053,.00881)
                    cap=U(.042,.071) if tall else U(.023,.051)
                    if k==48: cap=min(.07,cap)
                    if i==0 and j==1 and tall: cap=.071
                    m=pick(('brass','steel','gold','satin','copper','nickel','patina'))
                    mat=pick(('forest','claret','ivory','ochre','carbon','umber','ebon','linen'))
                    with space((x,y,-.04),(U(-.083,.128),U(-.075,.065),U(-2,2))):
                        h=cap+.04
                        kind=(i*3+j+k)%7
                        if kind==0:
                            # hollow tube with a rolled edge
                            lathe(o,[(0,rad),(h-.003,rad),(h,rad*1.1),(h,rad*.71),(h-.022,rad*.69)],m,9)
                            cyl((0,0,h-.008),rad*.661,.001,'ebon',7)
                        elif kind in (1,4):
                            # knurled broach or driver
                            lathe(o,[(0,rad*.74),(h-.027,rad),(h-.008,rad),(h-.006,rad*.74)],mat,9)
                            cyl((0,0,h-.007),rad*1.06,.004,m,10)
                            cyl((0,0,h-.002),.0024,.011,'nickel',6)
                        elif kind in (2,5):
                            cyl((0,0,h*.5),rad*.88,h,mat,9)
                            for u in (.019,.002):cyl((0,0,h-u),rad*1.07,.003,m,10)
                            cyl((0,0,h),rad*.414,.001,'ink',8)
                        elif kind==3:
                            cyl((0,0,h*.5),rad*.601,h,'steel',7)
                            box((0,0,h),(.015,.008,.008),m,rot=(0,0,.19))
                        else:
                            cyl((0,0,h*.5),rad,h,m,10)
                            cyl((0,0,h-.007),rad*1.05,.004,mat,10)
                            box((0,0,h+.00036),(rad*1.62,.00184,.00081),'black')
            if tall:
                # Spare pillar wheels peeping out from behind the index cards.
                for j in range(2):
                    r=.021+.002*j
                    with space((-.036+.021*j,.103+.013*j,.051-.011*j),(.091,-.23,-1.163+.31*j)):
                        ring(o,r,.0024,'gold' if j else 'satin',22,rx,4)
                        for i in range(20):
                            with space(o,(0,tau*i/20,0)):
                                box((0,0,r+.002),(.003,.0026,.005),'brass')
                        for i in range(3): box(o,(.003,.003,2*r),'brass',rot=(0,i*1.048,0))
                        disc(o,.005,.009,'steel',9)

def stock_slips(k):
    # Narrow folders, folded-down packet corners and projecting index tabs.
    if k not in (31,48,12,4,25):return
    with local_stream(9830+k):
        with batch('Tabbed packets %d'%k):
            for j in range(3 if k in (31,48) else 2):
                z=U(.036,.062) if k!=48 else U(.028,.045)
                w=U(.061,.089); x=U(-.011,.012)
                with space((x,.079+.012*j,-.04),(U(-.151,-.021),U(-.177,.13),U(-.057,.124))):
                    d=.04+z
                    box((0,0,d*.5),(w,.007,d),pick(PAPERS),.00081)
                    h=U(.009,.017)
                    u=U(-.31,.31)*w
                    with space((u,-.002,d+.003)):
                        panel([(-.017,-.006),(.017,-.006),(.017,h-.004),(.013,h),(-.016,h)],0,.0012,pick(('ochre','ivory','linen','claret','forest')))
                        pen(str(k*4+j),(0,-.00088,h*.34),.0075,'ink' if j%2 else 'cream',-.053,.1)
                    for i in range(3):
                        line_ink(-w*.39,d-.005-i*.004,w*U(.03,.46),d-.006-i*.004,-.00375,.0013,pick(('claret','pencil')))
            # Old adhesive shadows and date marks on the outside cheek.
            with space((-.06187,.059,-.011),(0,.025,-pi/2)):
                if k==48:
                    pen('48/4',(-.001,-.00033,-.007),.014,'chalk',-.094)
                    line_ink(-.035,-.019,.014,-.015,-.00036,.00141,'cream')
                if k in (31,12):
                    z=.011 if k==31 else -.006
                    with space((0,0,z),(0,U(-.16,.16),0)):
                        panel([(-.024,-.011),(.024,-.011),(.029,-.004),(.03,.009),(.023,.013),(-.027,.013),(-.023,.004)],0,.00081,'kraft' if k!=31 else 'linen')
                        pen(str(k)+'/'+str(k%9+1),(0,-.00071,.001),.009,'ink',-.035)
                        line_ink(-.023,-.006,.019,-.007,-.00075,.0011,'claret')
                        face([(-.024,-.00046,-.011),(-.015,-.00046,-.011),(-.023,-.0031,-.004)],'news')
                for j in range(3):
                    screw(.033,.0002,.023-j*.021,.0023,'steel')


def chain_fob():
    # A silver chatelaine run over the outside of a brass bezel. Its pendant
    # is a blank hunter cover, with a repoussé flower.
    with local_stream(14752):
        with batch('Watch fob',(-.614,-.044,1.34),(0,0,-.771)) as fob:
            for i in range(13):
                with space((.002*sin(.7*i),0,-.0064*i),(0,0,(.154 if i%2 else 1.3)+.19*sin(.49*i))):
                    wire([(.0031*cos(t*pi/4),0,.00484*sin(t*pi/4)) for t in range(9)],.00104,'nickel' if i%5 else 'patina',4)
            ring((0,0,-.087),.008,.00154,'gold',16,rx,4)
            cyl((0,0,-.096),.0044,.0073,'brass',10)
            with space((0,0,-.117)):
                lathe(o,[(-.006,.014),(-.004,.022),(.001,.023),(.004,.022),(.006,.018),(.007,.013)],'patina',32,rx)
                ring((0,-.0044,0),.021,.0015,'gold',32,rx,5)
                disc((0,-.0065,0),.0176,.0019,'forest',32)
                ring((0,-.0075,0),.0154,.00091,'copper',32,rx,4)
                flower((.001,-.0078,-.001),.0133,'satin',7)
                for i in range(13):
                    disc((.018*sin(i*tau/13),-.0066,.018*cos(i*tau/13)),.0012,.0014,'nickel',7)
                disc((0,-.01,0),.003,.0016,'copper',12)
        animate(fob.ob,lambda f:.023*sin(tau*(f+2)/18.8)*(.58+.31*cos(.088*f)),range(-2,125))
        with batch('Chain hook'):
            line((-.614,.014,1.339),(-.614,-.049,1.34),.0023,'black')
            screw(-.614,-.05,1.34,.0042,'nickel')

def shelf_gauge():
    # The opened ends of a pair of dividers project over the leading edge.
    with batch('Steel dividers'),local_stream(17009):
        with space((.372,-.021,.9903),(-pi/2,0,.17)):
            for side in (1,-1):
                with space(o,(0,-pi/2+side*.198,0)):
                    panel([(-.0038,.001),(-.0029,.072),(.0004,.119),(.003,.072),(.0045,.001)],side*.00142,.0025,'steel' if side<0 else 'nickel')
                    line_ink(-.0022,.009,-.0019,.062,-.00312,.00125,'patina')
            screw(0,-.003,0,.0078,'gold')
            line((-.049,-.003,-.019),(-.049,-.003,.021),.00186,'brass')
            cyl((-.049,-.003,.0154),.004,.005,'patina',10)
        for x in (-.601,.191):
            with space((x,-.026,.98767),(-pi/2,0,U(-.12,.27))):
                for j in range(3):
                    ring((.007*j,0,.003*j),.008+j*.003,.00141,'steel' if j%2 else 'copper',17,rx,4)
                screw(-.016,0,0,.0034,'brass')
                line((-.016,.0002,0),(-.024,-.0009,.003),.0018,'steel')
        for a,b,c in [(1,.415,.099),(3,.308,.042),(4,-.512,.089)]:
            _,_,y,z=SHELVES[a]
            with space((b,y-.006,z-.017),(0,U(-.061,.04),0)):
                box((0,-.002,0),(c,.005,.021),'patina',.0013)
                box((0,-.0048,0),(c*.794,.001,.016),'ivory')
                pen({1:'B-2',3:'6',4:'CAPS'}[a],(0,-.00564,0),.0121,'ink',-.04,.07)
                for s in (-1,1):screw(s*c*.437,-.004,.001,.0027,'gold')

def ledger_wear(w,h,n):
    with local_stream(18025+n):
        for j in range(19):
            x=pick((-1,1))*U(.391,.477)*w;v=U(-.416,.437)*h
            line_ink(x,v,x+U(-.004,.008),v+U(-.002,.003),-.00325,U(.00116,.0023),pick(('linen','dust','ebon','umber')))
        if n in (1,3,9):
            with space((.321*w,-.0044,0),(0,.071,0)):
                panel([(-.009,-.46*h),(.011,-.436*h),(.01,.461*h),(-.009,.487*h)],0,.00077,'gummed')
                line_ink(-.006,.242*h,.004,.212*h,-.00067,.00163,'ink')

def ledger_top(w,d,h):
    with local_stream(44217):
        with space((0,0,h),(-pi/2,0,.084)):
            for s in (-1,1):
                line_ink(-.428*w,.421*d*s,.428*w,.421*d*s,-.00022,.0022,'walnut')
                line_ink(.429*w*s,-.421*d,.429*w*s,.421*d,-.00021,.002,'walnut')
            with space((.009,-.00059,.016),(0,.05,0)):
                panel([(-.068,-.037),(.055,-.037),(.064,-.024),(.064,.037),(-.067,.037)],0,.00087,'fawn')
                pen('REGISTRE',(0,-.00073,.019),.0126,'midnight',0,.027)
                for b in (-.029,.029,.006):line_ink(-.057,b,.056,b,-.00058,.0014,'claret')
                pen('1953',(.015,-.00069,-.013),.015,'ink',-.04,.26)
            for j in range(33):
                u=U(-.41,.388)*w;v=U(-.372,.407)*d
                line_ink(u,v,u+U(.002,.015),v+.002,-.00031,U(.0009,.0023),'honey')
            # Oval coffee stain
            for j in range(42):
                t=j*.151
                if rng.random()<.14:continue
                line_ink(-.043+.036*cos(t),-.041+.036*sin(t),-.043+.036*cos(t+.157),-.041+.036*sin(t+.157),-.00135,U(.001,.0032),'umber')
def book_returns():
    # Short piles of old account books displaced by the pulled-out bottom trays
    with local_stream(31152):
        for j,(x,y,turn,n) in enumerate(((-.067,-.152,-1.424,6),(-.357,-.154,-1.221,5))):
            with batch('Returns %d'%j,(x,y,0),(0,0,turn)):
                z=0
                for k in range(n):
                    h=U(.031,.06);w=U(.184,.217);d=U(.199,.235)
                    m=pick(('claret','forest','moss','ochre','slate','linen','umber'))
                    with space((U(-.011,.011),U(-.01,.01),z),(0,0,U(-.164,.21))):
                        box((0,.006,h*.5),(w-.007,d-.017,h-.003),pick(PAPERS),.00083)
                        for side in (h-.0015,.0015):
                            box((0,0,side),(w,d,.003),m,.0008)
                        if j==1 and k==n-1:ledger_top(w,d,h)
                        with space((0,-d*.5,h*.5)):
                            ledger_wear(w,h,j*6+k)
                            box((0,.003,0),(w,.012,h),m,.0032)
                            for u in (-.41,-.383,.299,.399):
                                box((u*w,-.00345,0),(.0022,.0012,h*.86),'satin')
                            with space((-.009,-.00376,0),(0,U(-.042,.041),0)):
                                a=w*.241;b=h*.34
                                panel([(-a,-b),(a,-b),(a,b-.01),(a-.012,b),(-a,b)],0,.0014,pick(PAPERS))
                                face([(a,-.00079,b-.01),(a-.012,-.00079,b),(a-.013,-.006,b-.012)],'ivory')
                                with local_stream(k*743+j):
                                    entry={1:'DEPOTS',4:'V / 42',7:'RETARD',9:'DIVERS'}.get(j*6+k,str(1938+j*11+k)+' / '+str(k+1))
                                    pen(entry,(0,-.00091,0),min(.011,h*.32),'midnight' if k%3 else 'ink',U(-.071,.042),U(.034,.277))
                            for l in range(6):
                                u=U(-.482,.48)*w;v=pick((-1,1))*h*U(.33,.45)
                                line_ink(u,v,u+U(.001,.005),v+.001,-.00314,.00138,'kraft')
                    z+=h-.0004
                if not j: laid_down_train(z)

# Package entry point

def build():
    global col, T, B, world
    rng.seed(SEED); M.clear()
    T=world=I; B=None
    col=bpy.data.collections.new('CASES')
    bpy.context.scene.collection.children.link(col)
    materials()
    material('elmD',(.304,.157,.083),.589,0,(62,6,111))
    material('honeyD',(.474,.258,.128),.498,0,(68,7,91))
    intake_stock()
    finish_surfaces()
    glazing_materials()
    pane_residue()
    settled_dust()
    longcase()
    rng.seed(CABINET_SEED)
    with space((EDGE,0,base.FLOOR),(0,0,pi/2)):
        cabinets()
        stock()
        book_returns()
        loose_dockets()
        shelf_dust()
        paired_enamel()
        cobwebs()
        shelf_gauge()
        chain_fob()
