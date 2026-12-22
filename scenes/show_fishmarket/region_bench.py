"""BENCH • The First Weighing • auction counter, seller's gear and dresser.
All dimensions in metres. Small grouped meshes use local coordinates. Split into
sections in build() so the layout can be changed independently of surface detail.
"""
from math import atan2,sin,cos,pi,tau,radians,exp
from random import Random
from mathutils import Vector
import bpy, craft, base

PREFIX='BENCH_'
SEED=76119
N_PLANKS=11
N_SHIMS=15
N_BEADS=48
N_ICE=56
N_TREADS=8
N_CUTS=49
N_SCRAPS=21
N_REMNANTS=12
N_SPLITS=14
BOOT_LAYOUT=((.177,-.019,-16,'gum',0,.975,False),
             (.332,.019,14,'rubber',1,1.,False),
             (.484,-.254,19,'rubber',2,.955,True))
# Independent random streams preserve composition when one prop is revised.
SEEDS=dict(deck=0,trestle=17,crates=21,litter=41,packing=43,stool=25,
           winter=173,sweep=166,dresser=59,aprons=71,shift=61,stock=53,spray=91,drawers=92)
L,R,F,B=base.TABLE
Z,T,A=base.FLOOR_Z,base.TOP_Z,base.APRON_Z
HX,HY,HZ=base.HOOK_RAIL
STANDS=(L+.211,base.CHANNEL_X-.188)
# x, y, bottom, width, depth, height, yaw deg
CRATES=[(-.228,-.134,Z,.531,.445,.229,-8),
        (-.245,-.144,Z+.228,.527,.426,.219,5),
        (-.784,.249,Z,.508,.379,.278,-4),
        (-.705,.266,Z+.277,.481,.369,.243,5),
        (.285,.290,Z,.635,.343,.307,3)]
PEGS=(-1.256,-1.026,-.81,-.632,-.372,-.192,.047,.239,.417,.693,.878,1.113)
MISSING=(2,4,9)
SHELVES=(.834,1.162,1.484)
# Jar, tin, bottle and carton, ten in front plus three in the back row per shelf.
STOCK=('TTBJJTJCBB','JBTTBJJTCJ','BTJTCTBBTJ')
TOOLS=('brush',None,None,'steel',None,None,'opener','scraper','gaff',None,'scoop','cleaver')
# motion samples; broad lift peaks follow the two shared gusts
WAVE=((1,.12),(11,.24),(22,.05),(31,.28),(38,.64),(base.GUSTS[0],1),(51,.49),(57,.22),
      (63,.36),(74,.1),(80,.15),(86,.35),(91,.61),(base.GUSTS[1],.92),(105,.42),(112,.22),(120,.31))

def obj(name,data,p=(0,0,0),parent=None,rot=None):
    o=bpy.data.objects.new(PREFIX+name,data)
    C.objects.link(o)
    if parent: o.parent=parent
    o.location=p
    if rot is not None: o.rotation_euler=rot
    return o

def mesh(name,v,f,m,p=(0,0,0),parent=None,rot=None,smooth=False,be=0,seg=1):
    d=bpy.data.meshes.new(PREFIX+name)
    d.from_pydata(v,[],f)
    d.materials.append(M[m])
    d.update()
    o=obj(name,d,p,parent,rot)
    if be: craft.bevel(o,be,seg)
    elif smooth: d.polygons.foreach_set('use_smooth',[True]*len(f))
    return o

def box(name,p,d,m,be=.0017,parent=None,rot=None,seg=1):
    alt=m+('','_Y','_Z')[tuple(d).index(max(d))]
    if alt in M: m=alt
    a,b,c=[s/2 for s in d]
    v=[(x,y,z) for z in (-c,c) for x,y in ((-a,-b),(a,-b),(a,b),(-a,b))]
    f=[(0,3,2,1),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
    return mesh(name,v,f,m,p,parent,rot,be=min(be,min(d)*.44),seg=seg)

def beam(name,start,end,w,d,m,parent=None,be=.002):
    a,b=Vector(start),Vector(end)
    return box(name,(a+b)*.5,(w,d,(b-a).length),m,be,parent,(b-a).to_track_quat('Z','Y').to_euler())

def skin(n,h,cap=True,loop=True):
    f=[]
    for j in range(h-1):
        for i in range(n if loop else n-1):
            a=j*n+i
            b=j*n+((i+1)%n)
            f.append((a,b,b+n,a+n))
    if cap: f+=[tuple(reversed(range(n))),tuple(range(n*(h-1),n*h))]
    return f

def lathe(name,p,profile,m,n=20,parent=None,rot=None,cap=True,smooth=True):
    v=[(r*cos(tau*i/n),r*sin(tau*i/n),z) for r,z in profile for i in range(n)]
    o=mesh(name,v,skin(n,len(profile),cap),m,p,parent,rot,smooth)
    if cap:
        for face in o.data.polygons[-2:]: face.use_smooth=False
    return o

def ball(name,p,r,m,parent=None,n=10,h=6,rot=None):
    o=lathe(name,p,[(max(.001,sin(pi*i/h)),-cos(pi*i/h)) for i in range(h+1)],m,n,parent,rot,False)
    o.scale=r
    return o

def pipe(name,points,r,m,parent=None,n=7,smooth=True):
    pts=list(map(Vector,points))
    v=[]
    normal=Vector((0,0,1))
    for i,p in enumerate(pts):
        t=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        if abs(t.dot(normal))>.99: normal=t.orthogonal().normalized()
        b=t.cross(normal).normalized()
        normal=b.cross(t)
        for j in range(n):
            v.append(p+r*(normal*cos(tau*j/n)+b*sin(tau*j/n)))
    return mesh(name,v,skin(n,len(pts)),m,parent=parent,smooth=smooth)

def keyed(o,path,index,rest,amp,delay=0):
    for f,v in WAVE:
        getattr(o,path)[index]=rest+amp*v
        o.keyframe_insert(path,index=index,frame=f+delay)
    o.animation_data.action.name=PREFIX+o.name[6:]+'_wind'

def mat(name,color,rough=.46,metal=0,coat=0,dirty=False):
    m=bpy.data.materials.new(PREFIX+name)
    M[name]=m
    p=craft.principled(m)
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    p.inputs['Coat Weight'].default_value=coat
    p.inputs['Coat Roughness'].default_value=.18
    craft.vary(m,hue=.012,value=.24,rough=.19,scale=9,seed=len(M))
    if dirty: craft.grime(m,amount=.82,height=.39,seed=len(M))
    return m

# Layered sawn timber. Noise coordinates in metres, skewed along grain.
# Objects built along X, Y or Z can select a local material variant.
def scalevec(nt,src,mult):
    n=nt.nodes.new('ShaderNodeVectorMath')
    n.operation='MULTIPLY'
    nt.links.new(src,n.inputs[0])
    n.inputs[1].default_value=mult
    return n.outputs[0]

def fade(nt,mask,low,high):
    n=nt.nodes.new('ShaderNodeMapRange')
    nt.links.new(mask,n.inputs[0])
    n.inputs[1].default_value=low
    n.inputs[2].default_value=high
    return n.outputs[0]

def bump(nt,p,height,dist,strength):
    b=nt.nodes.new('ShaderNodeBump')
    b.inputs['Distance'].default_value=dist
    b.inputs['Strength'].default_value=strength
    nt.links.new(height,b.inputs['Height'])
    nt.links.new(b.outputs[0],p.inputs['Normal'])

TIMBER=('pine','oak','larch','pitch','silvered','teal','whitewash','red','fir','end')
def wood(name,rgb,axis):
    key=name+('','_Y','_Z')[axis]
    m=bpy.data.materials.new(PREFIX+key)
    M[key]=m
    p=craft.principled(m)
    nt=m.node_tree
    N,LK=nt.nodes.new,nt.links.new
    math=lambda op,a,b: craft._math(nt,op,a,b)
    mix=lambda f,a,b: craft._mix_color(nt,f,a,b)
    def times(a,b): return math('MULTIPLY',a,b)
    def add(a,b): return math('ADD',a,b)
    tc=N('ShaderNodeTexCoord')
    coords=tc.outputs['Object']
    geo=N('ShaderNodeNewGeometry')
    pos=geo.outputs['Position']
    rv=N('ShaderNodeObjectInfo').outputs['Random']
    def noise(co,scale,detail,dist=0,seed=0):
        n=craft._noise(nt,scale,detail,seed=seed,coords=co,rough=.583)
        n.inputs['Distortion'].default_value=dist
        return n.outputs[0]
    def grain(x,y,z):
        v=[x,y,z]
        v[axis],v[0]=v[0],v[axis]
        return scalevec(nt,coords,v)
    coarse=noise(grain(1.9,15,19),1,5,.57,1.85)
    fibre=noise(grain(17,226,349),1,3,.21,2)
    fleck=noise(coords,493,2)
    wave=N('ShaderNodeTexWave')
    wave.wave_type='RINGS'
    wave.rings_direction='XYZ'[axis]
    wave.wave_profile='SIN'
    wave.inputs['Scale'].default_value=23
    wave.inputs['Distortion'].default_value=5.8
    wave.inputs['Detail'].default_value=4
    wave.inputs['Detail Scale'].default_value=1.05
    offset=N('ShaderNodeVectorMath')
    offset.operation='ADD'
    LK(grain(.12,1.09,.88),offset.inputs[0])
    offset.inputs[1].default_value=(.12,.034,-.032)
    LK(offset.outputs[0],wave.inputs[0])
    grainline=fade(nt,wave.outputs[0],.69,.994)
    raw=add(add(times(coarse,.51),times(fibre,.43)),times(fleck,.16))
    raw=math('SUBTRACT',raw,times(grainline,.098))
    toned=fade(nt,add(raw,times(rv,.084)),.329,.712)
    paint=name in ('teal','whitewash','red','fir')
    basecol=(.314,.186,.098) if paint else rgb
    bare=mix(toned,tuple(c*.178 for c in basecol),tuple(c*1.51 for c in basecol))
    mott=noise(pos,6.7,6,.26)
    erosion=noise(scalevec(nt,pos,(16,15,4.2)),1,5,.32)
    col=bare
    if paint:
        uv=N('ShaderNodeSeparateXYZ')
        LK(tc.outputs['Generated'],uv.inputs[0])
        # chipped paint at margins, with older ochre and timber below
        h=uv.outputs[2 if axis!=2 else 0]
        border=fade(nt,craft._math(nt,'ABSOLUTE',math('SUBTRACT',h,.5)),.368,.5)
        loss=add(add(times(mott,.48),times(fibre,.26)),add(times(erosion,.26),times(border,.145)))
        cover=fade(nt,loss,.604 if name!='fir' else .55,.552 if name!='fir' else .502)
        pigment=mix(toned,tuple(c*.32 for c in rgb),tuple(c*1.27 for c in rgb))
        col=mix(cover,bare,pigment)
        raw=add(raw,times(cover,.123))
    damp=fade(nt,add(times(erosion,.63),times(mott,.37)),.465,.61)
    col=mix(damp,col,mix(.55,col,(.018,.012,.006)))
    LK(col,p.inputs['Base Color'])
    LK(add(math('SUBTRACT',.54,times(.326,damp)),times(math('SUBTRACT',fleck,.5),.38)),p.inputs['Roughness'])
    p.inputs['Coat Weight'].default_value=.12
    p.inputs['Coat Roughness'].default_value=.22
    bump(nt,p,raw,.0023,.61)
    if axis==2: craft.grime(m,amount=.84,height=.39,seed=4)
    return m

def patina(name,rgb,scale,distance,clow=None,chi=None):
    m=M[name]
    nt=m.node_tree
    p=craft.principled(m)
    a=craft._noise(nt,scale,5,rough=.64).outputs[0]
    b=craft._noise(nt,scale*13,3,rough=.6).outputs[0]
    h=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',a,.71),craft._math(nt,'MULTIPLY',b,.29))
    k=fade(nt,h,.439,.605)
    old=craft._source(nt,p.inputs['Base Color'])
    nt.links.new(craft._mix_color(nt,k,craft._mix_color(nt,.69,old,clow or tuple(.216*c for c in rgb)),
                         craft._mix_color(nt,.63,old,chi or tuple(c*1.47 for c in rgb))),p.inputs['Base Color'])
    bump(nt,p,h,distance,.49)
    return m

def weather():
    for k,rgb,axes in [('pine',(.312,.168,.081),[0,1,2]),('oak',(.207,.106,.048),[0,1,2]),
                      ('larch',(.453,.302,.155),[0]),('pitch',(.115,.068,.038),[0,2]),
                      ('silvered',(.295,.243,.18),[0,1]),('teal',(.076,.201,.189),[0,1]),
                      ('whitewash',(.537,.498,.39),[0]),('red',(.362,.072,.04),[0]),('fir',(.304,.376,.351),[0])]:
        for axis in axes: wood(k,rgb,axis)
    patina('iron',(.18,.186,.18),28,.0027,(.124,.04,.012))
    patina('zinc',(.505,.504,.451),43,.0016,(.159,.12,.074))
    patina('rust',(.286,.092,.021),67,.0022)
    patina('brass',(.46,.238,.064),28,.001,(.065,.119,.093))
    patina('oilskin',(.034,.119,.084),6,.0013,(.024,.052,.029),(.064,.156,.102))
    patina('pocket',(.043,.113,.077),5,.00089,(.025,.054,.043),(.039,.114,.084))
    patina('duck',(.408,.318,.17),5,.0011,(.253,.152,.071),(.446,.342,.183))
    patina('paper',(.571,.49,.324),12,.00062,(.404,.319,.232),(.64,.536,.417))
    patina('cobalt',(.028,.095,.602),24,.00053,(.021,.059,.358),(.041,.119,.636))
    patina('tread',(.061,.038,.017),37,.0034,(.033,.027,.016),(.104,.067,.034))
    patina('rubber',(.058,.061,.061),19,.001)
    patina('gum',(.119,.139,.089),21,.0009)
    patina('hose',(.05,.236,.094),19,.00066)


def materials():

    mat('iron',(.103,.108,.096),.37,.68,dirty=True)
    mat('zinc',(.365,.407,.39),.32,.69)
    mat('rust',(.19,.068,.026),.65,.34)
    mat('brass',(.5,.274,.071),.29,.75)
    mat('black',(.021,.016,.012),.66)
    mat('chalk',(.688,.631,.514),.66)
    mat('ochre',(.57,.251,.062),.48)
    mat('lining',(.068,.047,.027),.72)
    mat('tread',(.033,.029,.021),.56,0,.03,True)
    mat('rim',(.11,.102,.074),.354,0,.18,True)
    mat('rubber',(.035,.047,.044),.37,0,.14,True)
    mat('gum',(.11,.121,.079),.32,0,.19,True)
    mat('poly',(.027,.114,.611),.347,0,.11,True)
    mat('blue_scuff',(.142,.218,.526),.525)
    mat('cobalt',(.024,.089,.538),.325,0,.22,True)
    mat('hose',(.041,.225,.094),.27,0,.27,True)
    mat('oilskin',(.034,.117,.073),.466,0,.116)
    mat('binding',(.033,.076,.048),.327,0,.23)
    mat('pocket',(.041,.098,.072),.373,0,.153)
    mat('canvas',(.277,.192,.112),.45)
    mat('wax',(.263,.26,.163),.54)
    mat('duck',(.404,.299,.167),.51,0,.11)
    mat('hemp',(.433,.29,.13),.69)
    mat('rope',(.261,.142,.063),.59)
    mat('paper',(.618,.556,.4),.78)
    mat('amber',(.152,.047,.013),.179,.17,.42)
    mat('glass',(.067,.193,.128),.138,.14,.44)
    mat('ice',(.481,.676,.749),.14,0,.37)
    mat('glace',(.649,.726,.761),.251,0,.256)
    mat('water',(.64,.712,.752),.065,0,.42)
    for k in ('water','ice','glass','amber'):
        p=craft.principled(M[k])
        p.inputs['Transmission Weight'].default_value={'water':.893,'ice':.52,'glass':.55,'amber':.38}[k]
        p.inputs['IOR'].default_value=1.333 if k in ('water','ice') else 1.5

# Small grouped hardware. The heads on the old front boards are forged square,
# the newer plates have hex nuts on washers.
def text(label,p,size,m='black',parent=None,rot=None,stretch=1,depth=0):
    d=bpy.data.curves.new(PREFIX+'type_'+label,'FONT')
    d.body=label
    d.size=size
    d.align_x='CENTER'
    d.align_y='CENTER'
    d.resolution_u=3
    d.extrude=depth
    d.materials.append(M[m])
    o=obj('print_'+label,d,p,parent,rot or (pi/2,0,0))
    o.scale.x=stretch
    return o

def pin(x,y,z,parent=None,r=.005,m='iron'):
    return box('cut_nail',(x,y,z),(r*1.8,r*.62,r*1.65),m,r*.23,parent,(0,U(-.42,.42),0))

def bolt(x,y,z,parent=None,r=.009,m='zinc'):
    lathe('washer',(x,y,z),[(r*1.58,-.002),(r*1.58,.001),(r*1.47,.002)],'iron',14,parent,(pi/2,0,0))
    lathe('nut',(x,y-.001,z),[(r,0),(r,.006),(r*.87,.007)],m,6,parent,(pi/2,0,U(0,1)),smooth=False)
    lathe('thread',(x,y-.007,z),[(r*.53,0),(r*.53,.003)],'iron',8,parent,(pi/2,0,0))

def sliver(name,x,y,z,w,h,m,parent=None,tilt=0):
    # Flat torn strip with an irregular edge in the XZ plane.
    v=[]
    for s in (-1,1):
        for i in range(10):
            t=i/9
            v.append((w*(t-.5),0,s*h*(.13+.41*sin(t*pi)) * U(.33,1.32)))
    f=[(i,i+1,i+11,i+10) for i in range(9)]
    return mesh(name,v,f,m,(x,y,z),parent,(0,tilt,0))

# Hand cut stencil dies in a 7 x 10 unit body. Spaces in the strokes are bridges.
DIES={
'0':['3,0 1,0 0,1 0,9 1,10 3,10','4,0 6,0 7,1 7,9 6,10 4,10'],
'1':['1,8 4,10 4,0','1,0 7,0'],
'2':['0,8 0,9 1,10 6,10 7,9 7,7 0,1 0,0 7,0'],
'4':['5,0 5,10 0,4 0,3 4,3','6,3 7,3'],
'6':['6,9 5,10 2,10 0,8 0,2 2,0 3,0','4,0 6,0 7,1 7,4 6,5 1,5'],
'7':['0,8 0,10 7,10 2,0'],
'8':['3,10 1,10 0,9 0,6 1,5 0,4 0,1 1,0 3,0','4,10 6,10 7,9 7,6 6,5 7,4 7,1 6,0 4,0','1,5 6,5'],
'A':['0,0 3,10 4,10 7,0','1,3 3,3','4,3 6,3'],
'E':['7,10 0,10 0,0 7,0','0,5 5,5'],
'F':['7,10 0,10 0,0','0,5 5,5'],
'H':['0,10 0,0','7,10 7,0','0,5 7,5'],
'K':['0,10 0,0','7,10 1,5 7,0'],
'L':['0,10 0,0 7,0'],
'N':['0,0 0,10 7,0 7,10'],
'O':['3,0 1.6,0 0,1.6 0,8.4 1.6,10 3,10','4,0 5.4,0 7,1.6 7,8.4 5.4,10 4,10'],
'Q':['3,0 1.6,0 0,1.6 0,8.4 1.6,10 3,10','4,0 5.4,0 7,1.6 7,8.4 5.4,10 4,10','4,3 7,0'],
'R':['0,10 0,0','1,10 6,10 7,9 7,6 6,5 1,5','3,5 7,0'],
'S':['7,9 6,10 1,10 0,9 0,6 1,5 6,5 7,4 7,1 6,0 1,0 0,1'],
'T':['0,10 7,10','3.5,10 3.5,0'],
'U':['0,10 0,1 1,0 6,0 7,1 7,10'],
'Y':['0,10 3.5,5 7,10','3.5,5 3.5,0']}
def stencil(code,x,y,z,h,color='lampblack',parent=None,angle=0,condense=1):
    # one mesh per impression; irregular edges are further eroded in the shader
    verts,faces=[],[]
    for i,c in enumerate(code):
        if c==' ': continue
        x0=10.84*(i-(len(code)-1)/2)-3.5+U(-.13,.13)
        z0=-5+U(-.23,.23)
        for s in DIES[c]:
            path=[Vector(tuple(map(float,t.split(',')))) for t in s.split()]
            for a,b in zip(path[:-1],path[1:]):
                d=(b-a).normalized()
                j=max(2,int((b-a).length*1.6))
                n=Vector((-d.y,d.x))
                off=len(verts)
                for k in range(j+1):
                    pt=a.lerp(b,k/j)+d*(.13 if k==j else -.14 if k==0 else 0)
                    for side in (-1,1):
                        u,v=pt+n*side*U(.767,1.022)
                        verts.append(((x0+u)*h*.1*condense,U(-.00004,.00004),(z0+v)*h*.1))
                for k in range(j):
                    u=off+2*k
                    faces.append((u,u+2,u+3,u+1))
    return mesh('lot_'+code,verts,faces,color,(x,y,z),parent,(0,angle,0))

def worn_material(name,col,scale=1,erosion=.38,rough=.7,alpha=.96):
    m=mat(name,col,rough)
    nt=m.node_tree
    p=craft.principled(m)
    co=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    n=craft._noise(nt,scale*128,4,seed=0,rough=.611,coords=co).outputs[0]
    a=craft._noise(nt,1,3,coords=scalevec(nt,co,(31*scale,12*scale,655*scale))).outputs[0]
    h=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',n,.571),craft._math(nt,'MULTIPLY',a,.429))
    nt.links.new(craft._math(nt,'MULTIPLY',fade(nt,h,erosion-.029,erosion+.059),alpha),p.inputs['Alpha'])
    bump(nt,p,h,.00075,.51)
    return m

def ageing():
    worn_material('grit',(.038,.016,.008),.31,.318,.39,.384)
    worn_material('salt_splash',(.432,.432,.354),.7,.427,.591,.449)
    worn_material('smeared',(.155,.067,.03),.387,.432,.611,.354)
    worn_material('lampblack',(.021,.016,.009),.97,.381,.49,.917)
    worn_material('bone',(.698,.594,.441),1.44,.423,.64,.843)
    worn_material('paling',(.464,.514,.44),.466,.461,.41,.8)
    worn_material('old_paint',(.102,.215,.198),.59,.446,.38,.77)
    worn_material('iron_run',(.079,.024,.008),.818,.416,.49,.419)
    worn_material('soaking',(.094,.053,.028),.834,.426,.194,.324)
    worn_material('varnish',(.201,.099,.04),.475,.369,.19,.51)
    worn_material('silt',(.061,.046,.021),.587,.421,.541,.77)
    worn_material('salty',(.451,.44,.386),.54,.449,.71,.62)
    mat('float',(.534,.262,.047),.322,0,.1)
    mat('oxide',(.392,.083,.043),.593)
    mat('sisal',(.088,.16,.11),.618)
    mat('paling_cork',(.44,.306,.173),.593)
    mat('ragbone',(.465,.423,.339),.63)
    patina('oxide',(.416,.114,.047),11,.0013,(.171,.032,.012),(.489,.119,.061))
    patina('ragbone',(.467,.414,.326),14,.0016,(.211,.16,.102),(.545,.515,.403))
    patina('paling_cork',(.49,.279,.146),62,.002)
    mat('sap',(.405,.235,.098),.46)
    mat('kern',(.13,.061,.025),.48)
    mat('stainless',(.452,.537,.523),.224,.81)
    patina('stainless',(.46,.54,.556),78,.00039,(.324,.34,.29),(.624,.658,.714))

def knot(x,y,z,r,m='kern',parent=None,a=0):
    # Irregular pitch pocket and raised elliptical annual rings taper into fibres.
    v,f=[],[]
    for ring in range(7):
        center=ring<1
        s=(ring+1)*.216
        base=len(v)
        for j in range(33):
            th=tau*j/32
            x1=cos(th)*(1+.12*sin(2*th)+.05*sin(7*th))
            y1=sin(th)*(1+.166*cos(th*3))
            for k in (0,1):
                radius=s-k*(s if center else U(.014,.079)*(1.062-.536*abs(x1)))
                v.append((r*(.28*s*x1*x1+2.17*radius*x1),0,r*radius*y1))
        f+= [(base+j,base+j+2,base+j+3,base+j+1) for j in range(0,64,2)]
    mesh('knot',v,f,m,(x,y,z),parent,(0,a,0))
    for k in range(3):
        sliver('knot_crack',x+U(-.003,.003),y-.000071,z,r*U(.75,3),r*.162,'black',parent,U(-.49,.306))

def mark_counter():
    stencil('LOT 47',-.753,F-.00045,.784,.037,'lampblack',angle=-.014,condense=.963)
    stencil('K 86',.852,F-.00043,.784,.031,'stamp',angle=.041,condense=1.11)
    stencil('RETURN TO QUAY 6',-.105,-.3623,.683,.0273,'bone',angle=.022,condense=.92)
    for x,z,r,a in ((-.987,.778,.008,.031),(-.285,.786,.011,.13),(.258,.765,.004,-.19),(.691,.792,.007,.06),(1.02,.779,.006,.12)):
        knot(x,F-.000215,z,r,m='varnish',a=a)
    # Broken chalk tally and smudged lower impression
    for x,c in ((-.959,'bone'),(.502,'bone')):
        for i in range(4):
            sliver('tally',x-.021+i*.013,-.36236,.686,.047,.0047,c,tilt=1.33+U(-.087,.075))
        sliver('strike',x,-.36239,.685,.082,.0039,'bone',tilt=.306)
    # Remains of old paint scrape away from the two working edges.
    for i in range(70):
        x=U(L+.12,R-.15)
        z=D.choice((T-.005,T-.014,A+.004))
        l=min(U(.007,.152),2*(x-L),2*(R-x))
        if z<T-.016 and min(abs(t[0]-x) for t in base.WEEPS)<l*.58+.032: continue
        sliver('stripping',x,F-.00017-U(.00001,.00014),z+U(-.001,.001),l,U(.0014,.0051),D.choice(('old_paint','paling','paling','sap')),
               tilt=U(-.02,.02))
    for i in range(30):
        x=U(L+.21,R-.223)
        z=U(.657,.703)
        sliver('splinter',x,-.36161-U(0,.00032),z,U(.029,.174),U(.0008,.0037),D.choice(('larch','sap','kern','paling')),tilt=U(-.065,.068))
    # Concentrate the deep cuts at the fishmonger's end rather than on the labels.
    for j in range(11):
        x=U(-.13,.203) if j<4 else U(.703,1.021)
        for i in range(D.randrange(2,6)):
            u=x+U(-.01,.01)
            ang=U(.446,1.65)
            l=U(.007,.014)
            sliver('blade',u,F-.00081,.821,l,.0023,'kern',tilt=ang)
            sliver('fresh_cut',u+.0007,F-.00084,.821,l*.84,.00092,'larch',tilt=ang)
    for x,y,z in base.WEEPS:
        for s in (-1,1):
            for j in range(4):
                u=x+s*U(.039,.052)
                sliver('leak_stain',u,F-.00039-j*.00002,z+.002,.051,U(.004,.017),'soaking',tilt=pi/2+U(-.074,.074))
            sliver('weeping',x+s*.046,-.36195,.701,.096,.016,'soaking',tilt=pi/2)
    # The two replaced slats are lighter; a small painted survey stripe survives at left.
    for x in (L+.19,L+.208):
        sliver('yard_mark',x,F-.00062,.782,.051,.019,'paling',tilt=1.42)
    for x in STANDS:
        for i in range(3):
            px=x-.051+i*.052
            sliver('rust_tail',px,-.43956,.692,.057,.021,'iron_run',tilt=1.52)
        for k in range(5):
            pin(x+U(-.045,.045),-.4397,U(.671,.743),r=.0037,m='iron')
    # Material peeking through nicks on long top arris; fixed positions do not
    # rise above the tray support plane.
    for j in range(13):
        x=U(L+.181,R-.18)
        sliver('lip_nick',x,F-.00061,.826,U(.006,.034),U(.0011,.0027),'larch',tilt=U(-.108,.134))

def rail(y):
    # Flat upper contact; the old stretcher has sagged 12 mm between supports.
    n=37
    v=[]
    for j in range(n):
        u=j/(n-1)
        x=L+.094+(R-L-.188)*u
        dz=.012*sin(pi*u)**2+.0017*sin(4*pi*u)
        a=A-.106-dz
        for yy,zz in ((-.0315,a),(.0315,a),(.0315,A+.001),(-.0315,A+.001)):
            v.append((x,yy,zz))
    mesh('stretcher',v,skin(4,n),'teal',(0,y,0),be=.0029,seg=2)

def dribble(x,y,z,h,w,color='iron_run',parent=None):
    vs=[]
    for i in range(14):
        t=i/13
        k=.124+.333*(1-t)**2+.173*sin(7*t+z*46)**2
        dx=w*.126*sin(2*pi*t)*(1-t)+w*.111*sin(z*15+5*t)*t
        for s in (-1,1): vs.append((dx+s*w*.45*(k+U(.037,.326)),0,-t*h))
    mesh('bleed',vs,skin(2,14,False,False),color,(x,y,z),parent)


def endgrain():
    # Absorbed water darkens plugs sawn across the tree's growth rings,
    # exposed on the ends of the bearers immediately behind the bolts.
    m=mat('wet_end',(.162,.063,.028),.38,0,.21)
    nt=m.node_tree
    p=craft.principled(m)
    tc=nt.nodes.new('ShaderNodeTexCoord')
    vect=nt.nodes.new('ShaderNodeVectorMath')
    vect.operation='ADD'
    nt.links.new(tc.outputs['Object'],vect.inputs[0])
    vect.inputs[1].default_value=(.031,.003,-.014)
    w=nt.nodes.new('ShaderNodeTexWave')
    w.wave_type='RINGS'
    w.rings_direction='Y'
    w.inputs['Scale'].default_value=35.7
    w.inputs['Distortion'].default_value=3.5
    w.inputs['Detail'].default_value=4
    w.inputs['Detail Scale'].default_value=1.2
    nt.links.new(vect.outputs[0],w.inputs['Vector'])
    fl=craft._noise(nt,369,3,rough=.61).outputs[0]
    r=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',fade(nt,w.outputs[0],.713,.966),.323),
                    craft._math(nt,'MULTIPLY',fl,.766))
    old=craft._source(nt,p.inputs['Base Color'])
    nt.links.new(craft._mix_color(nt,r,(.228,.111,.047),craft._mix_color(nt,.7,old,(.049,.029,.021))),p.inputs['Base Color'])
    bump(nt,p,r,.00058,.491)
    craft.wet(m,puddles=.291,scale=26)
    for i,x in enumerate(STANDS):
        box('exposed_end',(x,-.4391,.708),(.122,.0028,.087),'wet_end',.0013,rot=(0,i*pi,0))
        for j in range(4):
            x0=x+U(-.009,.007)
            pipe('face_checks',[(x0,-.44062,.71),(x0+.009*j,-.44065,.702),(x0+.012*j,-.44066,.699),
                                (x0+.014*j,-.44065,.684+j*.005)],.00064,'pitch',n=4)
    for x in (L+.043,R-.043):
        # Side returns keep the salvaged angle tight against the end-grain.
        sx=L+.0015 if x<0 else R-.0015
        box('angle_return',(sx,F+.061,.790),(.003,.119,.066),'iron' if x<0 else 'zinc',.0012)
        for dy in (.019,.091):
            for dz in (.013,.048):
                lathe('side_rivet',(sx,F+dy,A+dz),[(.006,0),(.006,.0011),(.004,.0015)],'iron',9,rot=(0,pi/2 if sx>0 else -pi/2,0))

def wedge(j):
    i=j%6
    x=STANDS[int(i>=3)]+(i%3-1)*.044
    y=-.389 if j<6 else .398
    thick=U(.018,.031)
    le=U(.037,.059)
    vs=[(a,b,c) for a in (-.018,.018) for b,c in ((-le,-thick*.56),(.041,-.003),(.041,.002),(-le,thick*.42))]
    mesh('packing_wedge',vs,skin(4,2),('oak','larch','silvered')[j%3],(x,y,.655+U(-.004,.002)),
         rot=(.041,U(-.14,.132),U(-.091,.113)+(pi if j>=6 else 0)),be=.0017)

# The lower timbers sit in wash-water. Salt dries in a broken line above
# the black soaked fibres. The same waterline crosses the three shims.
def floor_wick(key,level):
    m=M[key]
    nt=m.node_tree
    bs=craft.principled(m)
    pos=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    axes=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(pos,axes.inputs[0])
    n=craft._noise(nt,1,5,coords=scalevec(nt,pos,(46,39,11)),rough=.66).outputs[0]
    grit=craft._noise(nt,192,3,coords=pos).outputs[0]
    height=craft._math(nt,'ADD',axes.outputs[2],craft._math(nt,'MULTIPLY',n,-.119))
    height=craft._math(nt,'ADD',height,craft._math(nt,'MULTIPLY',grit,.046))
    wet=fade(nt,height,level-.038,level-.065)
    salt=craft._math(nt,'MULTIPLY',fade(nt,height,level-.011,level-.043),
                     fade(nt,grit,.52,.71))
    col=craft._source(nt,bs.inputs['Base Color'])
    soaked=craft._mix_color(nt,.73,col,(.017,.036,.019))
    saltcol=craft._mix_color(nt,salt,col,(.374,.322,.21))
    nt.links.new(craft._mix_color(nt,wet,saltcol,soaked),bs.inputs['Base Color'])
    rough=craft._source(nt,bs.inputs['Roughness'],'VALUE')
    nt.links.new(craft._math(nt,'SUBTRACT',rough,craft._math(nt,'MULTIPLY',wet,.184),True),
                 bs.inputs['Roughness'])

def dock_wear():
    for key,level in (('oak_Z',.223),('oak',.084),('larch',.04),('silvered',.069),('pitch_Z',.18)):
        floor_wick(key,level)
    worn_material('flake',(.564,.506,.324),.66,.489,.544,.8)
    worn_material('ghost_blue',(.059,.202,.274),.38,.458,.446,.94)
    worn_material('salt_line',(.362,.34,.253),1.093,.515,.61,.68)
    worn_material('chalk_dust',(.566,.516,.393),.753,.51,.59,.98)
    worn_material('red_lead',(.393,.079,.033),.596,.434,.54,.91)
    worn_material('carbon',(.162,.142,.116),.49,.392,.57,.91)
    worn_material('stamp',(.022,.025,.032),.72,.457,.54,.93)
    mat('bast',(.354,.199,.071),.67)
    mat('reed',(.528,.345,.149),.56)
    mat('dried',(.24,.142,.075),.43)
    mat('rush',(.442,.264,.112),.54)
    mat('twist',(.136,.203,.183),.61)
    mat('shellac',(.358,.056,.018),.422,.1,.17)
    patina('shellac',(.356,.071,.036),21,.0014,(.158,.025,.008),(.546,.208,.053))
    patina('rush',(.47,.276,.083),41,.0014,(.153,.09,.041),(.593,.361,.142))
    mat('manila',(.583,.416,.194),.78)
    patina('manila',(.51,.357,.16),24,.00079,(.264,.162,.091),(.59,.52,.34))
    mat('docket',(.543,.511,.377),.684)
    patina('docket',(.51,.491,.363),26,.0007,(.275,.221,.126),(.634,.533,.391))

def wash_brush(foot):
    # A whisk of bound rushes, used for sweeping ice out of the channels.
    # Peg projects just enough that the whisk can swing clear of the leg.
    pos=(.012,-.109,.529)
    lathe('brush_peg',(.012,-.043,.529),[(.004,0),(.004,.072),(.009,.073),(.008,.078)],
          'iron',10,foot,(pi/2,0,0))
    o=obj('ice_whisk',None,pos,foot)
    keyed(o,'rotation_euler',1,-.036,.133,3)
    keyed(o,'rotation_euler',2,.205,-.425,5)
    keyed(o,'rotation_euler',0,.097,-.056,0)
    pipe('wrist_cord',[(-.005,0,-.071),(-.014,-.002,-.058),(-.007,0,0),(-.004,0,.006),
                       (.003,0,.007),(.007,0,.002),(.013,.002,-.059),(.002,0,-.068)],.0026,'hemp',o,6)
    ball('wrist_knot',(-.012,-.001,-.051),(.006,.005,.007),'rope',o,7,4)
    lathe('whisk_stock',(0,0,-.175),[(.018,0),(.018,.012),(.017,.022),(.012,.034),(.011,.092),
         (.014,.108),(.012,.121),(.006,.125)],'shellac',14,o)
    for z in (-.149,-.157,-.161,-.074):
        lathe('whisk_ring',(0,0,z),[(.014,0),(.017 if z<-.14 else .0148,.001),(.016 if z<-.14 else .014,.003)],'brass',12,o,cap=False)
    for x in (-.006,.002,.005):
        sliver('handle_chip',x,-.0111,-.107+U(-.009,.012),U(.021,.049),.0038,'flake',o,1.58)
    # Broom fans into smaller, splayed clumps outside the two seizings.
    def reed(t,u,v):
        return (.017*u+.033*u*t*t-.004*t**3,(.014+.009*t)*v,-.162-.117*t+.014*u*u*t)
    n=20
    verts=[reed(t,cos(tau*j/n),sin(tau*j/n)) for t in (0,.25,.52,.82,.98) for j in range(n)]
    mesh('broom_heart',verts,skin(n,5),'rush',parent=o,smooth=True)
    for i in range(65):
        a=tau*(i+U(-.24,.24))/65
        length=U(.93,1.14)
        skew=U(-.006,.005)
        yy=U(-.005,.004)
        pts=[]
        for t in (0,.276,.481,.795,length):
            x,y,z=reed(t,cos(a),sin(a))
            pts.append((x+skew*t**3,y+yy*t**3,z))
        pipe('wisp',pts,U(.0011,.0027),D.choice(('reed','bast','dried','rush')),o,4)
    for j in range(7):
        t=(.061+j*.034) if j<4 else .398+(j-4)*.029
        pts=[reed(t+.024*cos(k*tau/18+j*.52),1.15*cos(k*tau/18),1.203*sin(k*tau/18)) for k in range(19)]
        pipe('seizing',pts,.00228,'twist' if j!=2 else 'wax',o,5)

def leg_scars(feet):
    for i,foot in enumerate(feet):
        y=-.04486
        for j in range(21):
            px=U(-.039,.037)
            z=U(.106,.566)
            h=min(U(.021,.153),z*.82)
            a=U(1.498,1.662)
            m=D.choice(('flake','ghost_blue','silt','old_paint','carbon'))
            sliver('saw_skip',px,y-U(0,.00022),z,h,U(.005,.018),m,foot,a)
            if not j%3:
                sliver('saw_skip',px+.002,y-.00029,z,h*.76,.0022,'sap',foot,a)
        for k in range(8):
            dribble(U(-.042,.042),-.04684,.078,U(.021,.064),U(.006,.022),'iron_run',foot)
        for side in (-1,1):
            u=.032*side
            for j in range(3):
                sliver('saw_skip',u,-.04696,.06+U(-.032,.019),U(.011,.019),U(.003,.011),
                       'rust',foot,U(0,3))
        knot(-.021,y-.0001,.379 if i else .246,.009,'kern',foot,1.486)
        if i:
            wash_brush(foot)
        else:
            stencil('47',-.006,y-.00044,.311,.048,'bone',foot,-.123,.826)
        for x,z in ((-.034,.129),(.018,.486),(-.026,.524)):
            pin(x,y,z,foot,.0053,'iron')
            dribble(x,y-.00033,z,.036,.016,'iron_run',foot)
            sliver('saw_skip',x,y-.00038,z-.014,.093,.0024,'black',foot,1.611)

# Torn consignment papers, stapled to replace wet labels. The missing
# corners curl off the boards, exposing older colours in the glue.
def salmon_slip(parent,x,y,z,i):
    wide=(.124,.143,.105,.097,.103)[i]
    ht=(.047,.052,.038,.051,.039)[i]
    o=obj('carriage_note',None,(x,y-.0014,z),parent,(0,(.158,-.056,.033,-.089,.095)[i],0))
    n,h=21,6
    v=[]
    for k in range(h):
        t=k/(h-1)
        for j in range(n):
            u=j/(n-1)
            fold=max(0,4*u-3.11-t*1.39)
            lost=(U(.001,.007) if (j==n-1 or j==0) else 0)
            v.append(((u-.5)*(wide-lost)-fold**2*.007,-.00041*sin(13*u+4*t)-fold**2*.019,
                      (t-.5)*ht+U(-.0014,.0014)+.008*fold**2))
    slip=mesh('dog_ear',v,skin(n,h,False,False),'manila' if i%2==0 else 'docket',parent=o,smooth=True)
    slip.modifiers.new('paper_stock','SOLIDIFY').thickness=.00065
    for s in (-1,1):
        u=wide*.392*s
        pipe('staple',[(u-.004,0,.012),(u-.004,-.003,.011),(u+.005,-.003,.01),(u+.005,0,.009)],.00085,'iron',o,n=5)
        sliver('ticket_keyline',-.004,-.00087,s*.346*ht,wide*.764,.0021,'red_lead' if i%2==0 else 'ghost_blue',o)
    text(('52 lb','No. 21','CUT','S 03','12')[i],(-.007,-.00115,0),.025,'stamp',o,stretch=1.09)
    if i<2:
        for j in range(5):
            sliver('ticket_keyline',-.004,-.0011,-ht*.306+.0017*j,.077,.00093,'carbon',o)
        u=.041
        lathe('inspection_seal',(u,-.0014,.0007),[(.011,0),(.011,.0003),(.009,.0003)],'red_lead',15,o,(pi/2,0,0),cap=False)
        text('7' if i else 'K',(u,-.00191,0),.014,'red_lead',o)
        sliver('cancel',-.021,-.00152,.0003,.068,.0033,'red_lead',o,-.415)
        for j in range(4):
            sliver('glue',-.043-U(.007,.043),.00068,U(-.018,.026),U(.014,.079),U(.009,.023),
                   D.choice(('flake','salty','old_paint','carbon')),o,U(-.26,.135))
        for j in range(25):
            zz=U(.029,CRATES[i][5]-.013)
            xx=U(-.228,.214)
            col=D.choice(('chalk_dust','ghost_blue','carbon','flake','silt'))
            sliver('saw_skip',xx,y-U(.00031,.00069),zz,U(.021,.112),U(.003,.014),col,parent,U(-.096,.077))
        # Old wharf chalk over the end hoop
        for j in range(4):
            sliver('ticket_keyline',-.162+j*.011,y-.00096,.108,.032,.0034,'bone',parent,1.36+.09*j)
        sliver('ticket_keyline',-.145,y-.0011,.106,.067,.0038,'bone',parent,-.248)

def check_brace(knee):
    # The wide face of each oblique brace faces the customer. Align marks in
    # its own coordinate system so nails still seat if the rake is adjusted.
    v=knee.rotation_euler.to_matrix().transposed()@Vector((0,-1,0))
    angle=max((0,pi/2,pi,-pi/2),key=lambda a: v.x*sin(a)-v.y*cos(a))
    root=obj('brace_face',None,parent=knee,rot=(0,0,angle))
    y=-.0314 if abs(sin(angle))>.5 else -.0339
    for j in range(14 if knee.location.x<0 else 10):
        px=U(-.026,.026)
        sliver('saw_skip',px,y-U(.00004,.00023),U(-.139,.116),U(.025,.144),U(.001,.011),
               D.choice(('chalk_dust','ghost_blue','silt','flake','kern')),root,U(1.535,1.616))
    for j in range(7):
        x=U(-.018,.019)
        z=(-.132,-.121,-.054,.028,.108,.115,.149)[j]
        pin(x,y,z,root,.00498,'iron' if j%3 else 'rust')
        sliver('saw_skip',x,y-.00041,z-.013,.055,.002,'carbon',root,1.56)
        if j in (2,4):
            pipe('folded_nail',[(x,y,z),(x,y-.008,z-.004),(x+.008,y-.01,z-.011),
                               (x+.012,y-.006,z-.016)],.00166,'zinc',root,5)
    knot(.001,y-.00063,.066,.007,'kern',root,1.57)

def torn_plank(root,w,d,z,h,material,center,angle):
    # Long splinters along the grain on either side of a snapped board.
    for s in (-1,1):
        outline=[(s*w*.5,-h*.5),(s*w*.5,h*.5)]
        for j in range(10):
            a=.5-j/9
            edge=center+.039*a+.023*sin(j*1.8)+(.012 if j%2 else -.012)+s*(.011+.017*a)
            outline.append((edge,a*h))
        n=len(outline)
        if s<0: outline.reverse()
        v=[(x,y,zz) for y in (-.009,.009) for x,zz in outline]
        faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
        faces.extend((i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n))
        mesh('broken_board',v,faces,material,(0,-d/2+.009,z),root,(0,angle+.008*s,0),be=.00132)
    for j in range(6):
        zz=z+U(-h*.31,h*.31)
        sliver('saw_skip',center+U(-.026,.021),-d*.5-U(.0018,.0025),zz,U(.022,.084),.003,
               'sap' if j%2 else 'kern',root,U(-.09,.056))
    for j in range(14 if center<0 else 7):
        u=center+U(-.017,.016)
        zz=z+U(.013,.023)
        a=U(-.061,.023) if center<0 else U(.009,.037)
        pts=[(u,-d/2+.016,zz),(u-.004,-d/2-.006,zz+.001),
             (u+a*.5,-d/2-U(.011,.019),zz-U(.004,.016)),(u+a,-d/2-U(.019,.033),zz-U(.026,.084))]
        pipe('packing_straw',pts,U(.00071,.00162),D.choice(('bast','reed','dried')),root,n=4)

def chalked_poly():
    # Chalky cobalt from UV and repeated scuffing. Bare resin, same mould.
    for key in ('poly','cobalt'):
        m=M[key]
        nt=m.node_tree
        p=craft.principled(m)
        pos=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
        a=craft._noise(nt,1,5,coords=scalevec(nt,pos,(18,23,66))).outputs[0]
        b=craft._noise(nt,288,2,coords=pos).outputs[0]
        level=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',a,.72),craft._math(nt,'MULTIPLY',b,.28))
        k=fade(nt,level,.546,.654)
        col=craft._mix_color(nt,.184,craft._source(nt,p.inputs['Base Color']),(.132,.202,.293))
        nt.links.new(craft._mix_color(nt,k,col,(.32,.384,.424)),p.inputs['Base Color'])
        bump(nt,p,level,.0018,.5)
    worn_material('chalky_resin',(.36,.442,.516),.74,.421,.47,.92)
    root=bpy.data.objects[PREFIX+'milk_stool']
    for center in (-2.57,-2.19,-1.34,-1.078):
        for j in range(8):
            verts=[]
            a=center+U(-.094,.095)
            length=U(.059,.312)
            h=D.choice((.354,.365,.378))
            t=U(.0014,.006)
            for k in range(9):
                q=a+length*k/8
                radius=.17168-.002*(h>.374)
                for s in (-1,1):
                    verts.append((radius*cos(q),radius*sin(q),h+s*t*U(.23,1.41)+.0021*sin(q*15)))
            mesh('bleached',verts,skin(2,9,False,False),'chalky_resin' if j%4 else 'silt',parent=root)
    # Heel marks on the low step
    for post in root.children:
        if not post.name.startswith(PREFIX+'stool_leg') or post.rotation_euler.z<pi: continue
        for j in range(11):
            verts=[]
            height=U(.032,.281)
            a=U(-1.09,1.56)
            width=U(.095,.341)
            for k in range(7):
                z=height+.025*k/6
                c=.199-.074*(z/.362)**1.65
                radius=.734+.44*z
                for s in (-1,1):
                    theta=a+s*width*U(.25,1.3)+.014*k
                    verts.append((c+.0313*radius*cos(theta),.0263*radius*(1+.41*z/.36)*sin(theta),z))
            mesh('bleached',verts,skin(2,7,False,False),'chalky_resin' if j%3 else 'carbon',parent=post)

def oil_can():
    # Dented paraffin can under the hose. Soldered corners, rolled seams,
    # hinged handle, screw stopper and the last scraps of a paper wrap.
    o=obj('paraffin',None,(.699,.166,.001),rot=(0,0,-.196))
    u,v=.071,.078
    outline=[(-u+.01,-v),(-.036,-v),(.009,-v),(.031,-v),(u-.01,-v),(u,-v+.012),
             (u,v-.01),(u-.01,v),(-u+.01,v),(-u,v-.01),(-u,-v+.01)]
    verts=[]
    for z,w in ((0,.964),(.008,1),(.061,1),(.112,1),(.159,1),(.206,1),(.22,1),(.226,.937)):
        for j,(x,y) in enumerate(outline):
            dent=.013*exp(-((z-.113)/.041)**2)*exp(-((x+.018)/.038)**2) if j<5 else 0
            verts.append((x*w,y*w+dent,z))
    mesh('soldered',verts,skin(len(outline),8),'zinc',parent=o,be=.0013)
    for z in (.007,.021,.197,.218):
        pipe('oil_rib',[(x,y,z) for x,y in outline+[outline[0]]],.0031,'iron' if z<.012 else 'zinc',o,6)
    x=-.036
    lathe('screw_cap',(x,-.036,.225),[(.022,0),(.021,.008),(.024,.01),(.023,.027),(.017,.028)],'brass',16,o)
    for j in range(14):
        a=tau*j/14
        pipe('cap_rib',[(x+.023*cos(a),-.036+.023*sin(a),z) for z in (.236,.251)],.00141,'iron',o,4)
    pipe('wire_grip',[(-.044,.034,.225),(-.038,.024,.262),(-.028,.02,.266),(.034,.016,.266),(.046,.019,.251),(.047,.026,.224)],.0043,'iron',o,7)
    beam('grip',(-.03,.021,.266),(.031,.016,.266),.017,.018,'oak',o,.0037)
    for x in (-.051,.05):
        dribble(x,-.0784,.219,.17,.038,'iron_run',o)
    for j in range(4):
        sliver('old_livery',.006,-.07856-.00007*j,.147+j*.011,.116,.025,'red_lead',o,.095)
    text('OIL',(.006,-.07912,.161),.039,'bone',o,(pi/2,.095,0))
    for j in range(8):
        sliver('old_livery',U(-.041,.031),-.07841-j*.00009,U(.032,.112),U(.016,.062),U(.003,.012),'silt',o,U(-.13,.12))

def bench_sweep():
    # The day's sweep caught at the upwind side of the line and ferrules.
    # Keep the floor free between the short leg and the slot.
    oil_can()
    chalked_poly()
    mat('wet_ink',(.042,.11,.175),.28,.23,.19)
    patina('wet_ink',(.064,.146,.173),26,.0016,(.119,.045,.021),(.056,.18,.258))
    mat('shell_pearl',(.363,.481,.524),.219,.457,.27)
    mat('straw',(.478,.345,.149),.63)
    for i,(x,y,theta) in enumerate(((-.763,-.236,-.496),(.676,-.266,.369))):
        # First a little enamel mug under the stool, then a crushed open
        # tobacco tin lying in front of the hose.
        if i==0:
            o=obj('tin_mug',None,(x,y,.0008),rot=(0,0,-.87))
            lathe('enamel',(0,0,0),[(.041,0),(.047,.003),(.048,.086),(.05,.087),
                  (.05,.091),(.046,.091),(.045,.087),(.043,.006)],'chalk',18,o)
            lathe('blue_edge',(0,0,.086),[(.05,0),(.051,.003),(.049,.006),(.046,.006),(.045,.003)],'wet_ink',18,o,cap=False)
            pipe('mug_loop',[(.044,0,.075),(.072,0,.081),(.083,0,.066),(.083,0,.039),(.066,0,.021),(.045,0,.021)],.0064,'wet_ink',o,7)
            for j in range(5):
                a=j*tau/5
                r=.019
                p=Vector((r*cos(a),r*sin(a),.013))
                q=p+Vector((r*cos(a),r*sin(a),.097+.038*sin(a*2+.44)))
                pipe('spare_nail',[p,q],.00296,'rust' if j%2 else 'iron',o,6)
                ball('nail_cap',q,(.006,.006,.0021),'zinc',o,6,3)
            for j in range(7):
                sliver('tin_flaw',U(-.012,.012),-.04821,U(.006,.082),.015,.007,'carbon',o,U(-.6,.6))
        else:
            o=obj('tobacco',None,(x,y,.026),rot=(.021,-.018,-.317))
            box('tin_body',(0,0,-.012),(.096,.061,.027),'wet_ink',.0043,o,seg=2)
            box('foil',(0,0,.002),(.098,.062,.0028),'zinc',.001,o)
            box('tin_lid',(0,0,.004),(.098,.062,.006),'oxide',.0026,o,rot=(0,-.019,-.187))
            text('NAVY',(-.001,0,.0079),.022,'flake',o,rot=(0,0,-.187))
            for j in (-1,1):
                box('tin_trim',(j*.002,j*.016,.008),(.076,.001,.00047),'ochre',0,o,rot=(0,0,-.187))
    # Small sloping heap beneath the seat. Tow, straw and labels interlock.
    for j in range(15):
        x=U(-1.034,-.892)
        y=U(-.387,-.273)
        z=.002+exp(-((x+.982)**2+(y+.331)**2)/.0031)*U(.0,.038)
        length=U(.039,.137)
        a=U(-1.45,1.41)
        vs=[]
        for k in range(7):
            t=k/6
            for s in (-1,1):
                vs.append(((t-.5)*length,.015*s*U(.63,1.24),z*sin(pi*t)**.66+.0024+.0016*cos(16*t+2*j+s)))
        q=mesh('sweepings',vs,skin(2,7,False,False),D.choice(('manila','docket','ragbone','dried','news','wax')),
               (x,y,0),rot=(0,0,a))
        if q.data.materials[0]==M['news']:
            uv=q.data.uv_layers.new(name='news')
            for loop in q.data.loops:
                idx=loop.vertex_index
                uv.data[loop.index].uv=(.27+.035*(idx//2),.57+.19*(idx%2))
        q.modifiers.new('ply','SOLIDIFY').thickness=.0007
    for j in range(24):
        x,y=D.choice(((-.96,-.355),(-.531,-.386),(.687,-.345)))
        x+=U(-.062,.05)
        y+=U(-.05,.065)
        a=U(-pi,pi)
        length=U(.017,.065)
        pts=[(x+cos(a)*length*(t-.5),y+sin(a)*length*(t-.5),.00147+.007*sin(pi*t)) for t in (0,.25,.6,1)]
        pipe('loose_bast',pts,U(.0006,.0016),D.choice(('straw','dried','twist','wax')),n=4)
    for i in range(33):
        x0,y0=D.choice(((-.958,-.386),(-.721,-.302),(-.519,-.415),(.707,-.385),(.077,-.39)))
        x,y=x0+U(-.068,.062),y0+U(-.048,.058)
        a=U(-2.,2.)
        r=U(.0027,.0063)
        mesh('fallen_scale',[(r*cos(q),r*.672*sin(q),.0012*sin(q*2)) for q in (0,1,2,3,4,5)]+[(0,0,.0012)],
              [(k,(k+1)%6,6) for k in range(6)],'shell_pearl',(x,y,.0017),rot=(0,.156,a),smooth=True)
    for i in range(5):
        x,y=U(-1.058,-.946),U(-.406,-.381)
        lathe('fag_end',(x,y,.004),[(.0038,0),(.0038,.016),(.003,.019)],'ochre',8,rot=(pi/2,0,U(0,6)))

def legs():
    # Split timbers, wired boot repairs and hammered metal soles. Local Z
    # follows the leg lean for the patches and the marks of immersion.
    feet=[]
    for i,x in enumerate(STANDS):
        z0=.0047+i*.027
        o=obj('foot_repairs',None,(x,-.388,z0),rot=(-atan2(.111,A-.012-z0),0,0))
        feet.append(o)
        z=.007
        box('shoe',(0,-.045,z+.035),(.094,.003,.072),'zinc' if i==0 else 'iron',.0013,o,rot=(0,U(-.039,.054),0))
        for side in (-1,1):
            box('heel_return',(side*.048,-.021,z+.033),(.003,.046,.069),'iron',.001,o)
            for v in (.009,.056):
                pin(side*.032,-.047,z+v,o,.0041,'iron' if i==0 else 'zinc')
        for j in range(8):
            px=U(-.042,.041)
            sliver('tide',px,-.04498,z+.101,U(.034,.056),U(.004,.014),'soaking',o,pi/2)
        for j in range(6):
            px=U(-.037,.036)
            sliver('notch',px,-.04501,U(.216,.378),U(.029,.131),U(.0009,.0037),'kern',o,pi/2+U(-.04,.04))
        if i==1:
            for j in range(5):
                pts=[]
                for a in range(25):
                    c,s=cos(tau*a/24),sin(tau*a/24)
                    k=1/max(abs(c),abs(s))
                    pts.append((.049*c*k,.0458*s*k,.171+j*.004+.004*cos(tau*a/24+.734*j)))
                pipe('lash',pts,.00176,'rust' if j%2==1 else 'iron',o,n=5)
            pipe('twist',[(.039,-.044,.174),(.042,-.058,.19),(.041,-.055,.202),(.037,-.042,.178)],.0021,'iron',o)
        for z0 in (.231,.47):
            bolt(.011 if i else -.016,-.0447,z0,o,.0065,'iron')
    state=D.getstate()
    leg_scars(feet)
    D.setstate(state)
    # Tied lot ticket and its paper duplicate with a red diagonal pencil stroke
    x=STANDS[0]+.014
    root=obj('lot_chit',None,(x,-.412,.64))
    bolt(x,-.429,.654,r=.006,m='brass')
    pipe('tag_hanger',[(x,-.431,.656),(x,-.449,.641),(x+.003,-.445,.625),(x,-.435,.612)],.002,'hemp')
    root.location.y=-.435
    pipe('loop_through_ticket',[(0,0,0),(.003,.005,-.038),(.002,.004,-.044),(.002,-.008,-.044),
               (.003,-.009,-.036),(0,0,-.018)],.00177,'hemp',root,n=6)
    for i in (0,1):
        a=obj('weigh_ticket',None,(.009*i,-.004*i,-.087),root,rot=(.035,.135-i*.286,.063*i))
        v=[(-.041,0,-.063),(.041,0,-.063),(.041,0,.045),(.026,0,.059),(-.027,0,.059),(-.041,0,.045)]
        card=mesh('tag',v,[tuple(range(6))],'paper' if i else 'canvas',parent=a)
        card.modifiers.new('paper','SOLIDIFY').thickness=.0011
        lathe('punch',(0,-.0007,.046),[(.008,-.002),(.008,.001),(.005,.0015),(.0045,0)],'brass',13,a,(pi/2,0,0))
        if i==1:
            text('LOT',(0,-.001,.023),.018,'lampblack',a)
            text('47',(0,-.001,-.002),.039,'lampblack',a)
            for j in range(3):
                box('receipt_line',(0,-.0013,-.024-j*.012),(.064,.0002,.0011),'iron',0,a)
            sliver('red_chalk',.003,-.00162,-.024,.078,.006,'oxide',a,-.638)
    keyed(root,'rotation_euler',1,-.092,.196,3)
    keyed(root,'rotation_euler',2,.13,-.362,7)
    keyed(root,'rotation_euler',0,-.086,.109,1)

def repair_cord():
    # A loose coil and the two ends of a cut net repair under the stool
    root=obj('spare_line',None,(-1.01,-.291,.005))
    points=[]
    for j in range(251):
        t=j/250
        a=tau*7.2*t
        r=.068+.005*cos(3*a)+.007*cos(13*t)
        points.append((r*cos(a)+.009*sin(8*t),r*sin(a)+.005*cos(6*t),.005*sin(a*2)+.068*t))
    pipe('coil',points,.00494,'hemp',root,n=7)
    for s in range(2):
        pts=[]
        for j,p in enumerate(points):
            a=tau*7.2*j/250
            dr=.00462*sin(j*2.36+pi*s)
            pts.append((p[0]+dr*cos(a),p[1]+dr*sin(a),p[2]+.00459*cos(j*2.36+pi*s)))
        pipe('plait',pts,.00093,'rope',root,n=4)
    p=Vector(points[-1])
    q=Vector((-.06,-.148,-.002))
    pts=[p]
    for j in range(1,26):
        t=j/25
        pts.append(p.lerp(q,t)+Vector((.046*sin(pi*t),-.019*sin(2*pi*t),-.014*sin(pi*t))))
    pipe('loose_line',pts,.0049,'hemp',root,n=6)
    for x,y in ((-.054,-.053),(.05,.05)):
        for j in range(4):
            pts=[]
            for k in range(25):
                t=k*tau/24
                a=.024*sin(t)
                pts.append((x+a+j*.003,y+a-j*.003,.035+.039*cos(t)))
            pipe('binding_line',pts,.00144,'sisal',root,n=5)


def repair():
    for j in range(N_SHIMS-3): wedge(j)
    for x in STANDS:
        for xx in (x-.043,x+.043):
            bolt(xx,-.441,.679,r=.0095)
            bolt(xx,-.441,.723,r=.008)
        for zz in (.43,.56):
            h=.0047+(.027 if x>0 else 0)
            bolt(x,-.4339+(zz-h)*.111/(A-.012-h),zz,r=.009)
    for i,x in enumerate((L+.066,R-.074,.331)):
        w=(.123,.135,.089)[i]
        box('splice',(x,F-.001,(A+T)/2),(w,.003,.073),'iron' if i!=1 else 'zinc',.0012,rot=(0,.014*(-1)**i,0))
        for side in (-1,1):
            for dz in (.014,.052):
                bolt(x+side*(w/2-.017),F-.003,A+dz,r=.005,m='iron' if i==1 else 'zinc')
    for x,y,z in base.WEEPS:
        for s in (-1,1):
            box('collar',(x+s*.035,F-.001,z+.006),(.018,.003,.052),'zinc',.0012)
            bolt(x+s*.036,F-.003,z+.006,r=.0042)
        box('arch',(x,F-.001,z+.027),(.062,.003,.011),'zinc',.001)
    ends=[]
    for j in range(N_PLANKS+1):
        x=L+.022+(R-L-.044)*j/N_PLANKS
        for dx in (-.015,.018):
            u=x+dx
            if any(abs(u-t[0])<.051 for t in base.WEEPS) or u<L+.13 or u>R-.144 or abs(u-.331)<.06: continue
            z=A+U(.012,.044)
            pin(u,F,z,r=U(.0033,.0054),m=D.choice(('iron','iron','rust')))
            ends.append((u,z))
            dribble(u,F-.000254,z,min(z-A-.001,U(.008,.06)),U(.005,.013))
    for i,(u,z) in enumerate(ends[:N_SPLITS]):
        l=U(.022,.123)*(-1 if i%2 else 1)
        sliver('split',u+l/2,F-.00015,z,abs(l),U(.00073,.0022),'black',tilt=U(-.057,.057))
    for i in range(N_CUTS):
        x=U(L+.193,R-.184)
        y,z=(F-.00015,T-U(.004,.014)) if i%3==0 else (-.36168,A-U(.023,.091))
        sliver('knife_track',x,y,z,U(.014,.097),U(.0006,.0025),D.choice(('larch','pitch','oak')),tilt=U(-.085,.085))
    for i in range(N_REMNANTS):
        x=U(L+.291,R-.249)
        sliver('old_ticket',x,-.36181,A-U(.023,.078),U(.021,.129),U(.008,.034),'flake' if i%3==1 else 'carbon',tilt=U(-.196,.196))
    mark_counter()


def crate_trim(root,i):
    _,_,_,w,d,h,_=CRATES[i]
    for s in (-1,1):
        for j in range(3):
            z=.018+(j+.5)*(h-.018)/3
            for v in (-1,1):
                pin(s*(w/2-.031)+U(-.005,.005),-d/2,z+.014*v,root,.0038)
                pin(s*(w/2-.03),d/2,z+.014*v,root,.0036)
        box('strap',(s*(w/2-.068),-d/2-.001,h/2),(.017,.002,h-.006),
            'rust' if i%2 else 'iron',.00063,root,(0,U(-.029,.029),0))
        for j in range(3): pin(s*(w/2-.068),-d/2-.002,(j+.5)*h/3,root,.0034,'zinc')
    stencil(('F 12','NORTH 7','SALT','208','L 4')[i],0,-d/2-.0023,.018+1.5*(h-.018)/3,
            .031 if i==1 else .042,'stamp' if i!=2 else 'bone',root,U(-.02,.018),1.08)
    for s in (-1,1):
        for j in range(3):
            dribble(s*(w/2-.031),-d/2-.00018,.018+(j+.5)*(h-.018)/3+.014,.035,.013,'iron_run',root)
    knot(-.098,-d/2-.00024,.04,.008,parent=root)

    state=D.getstate()
    salmon_slip(root,w*(.068 if i==1 else .094),-d/2,h-.038,i)
    D.setstate(state)

def shard(x,y,r,idx):
    n=D.randrange(5,9)
    v=[]
    theta=U(-.8,1.6)
    lean=U(-.39,.35)
    h=r*U(.415,1.35)
    points=[]
    for i in range(n):
        a=tau*(i+U(-.27,.27))/n+theta
        points.append((r*cos(a)*U(.72,1.22),r*sin(a)*U(.63,.96),U(.65,1.21)))
    for j,k in enumerate((.775,1,.827,.453)):
        for a,b,c in points:
            v.append((k*a+j*.091*r*lean,b*k,-.0011 if j==0 else h*((0,.22,.725,.961)[j]+.13*a/r+.29*(c-.75))))
    o=mesh('melt_chip',v,skin(n,4),'ice' if idx%4 else 'glace',(x,y,Z),be=.00051)
    if idx%6==1:
        ball('melt_contact',(x,y,Z+.00057),(r*1.27,r*.97,.00091),'water',n=7,h=4)

def litter(x,y,i):
    if i%2:
        phase=U(-pi,pi)
        pts=[]
        for j in range(26):
            a=j/25
            pts.append((x+.114*a+.013*sin(5.47*a+phase),y+.021*sin(8.53*a+phase)+.007*sin(11*a),
                        Z+.0026+.0023*sin(a*9+phase)**2))
        pipe('cut_twine',pts,.00153,'hemp' if i%3 else 'sisal',n=5)
        for k in range(3):
            px,py,pz=pts[-1]
            pipe('fray',[(px,py,pz),(px+.004,py+(k-1)*.001,pz+.001),
                         (px+.012,py+(k-1)*.004,Z+.002)],.0006,'wax',n=4)
        return
    w,h=U(.013,.034),U(.009,.024)
    v=[]
    phase=U(-pi,pi)
    for j in range(4):
        for k in range(6):
            u,t=k/5,j/3
            v.append(((u-.5)*w*1.96+U(-.003,.003),(t-.5)*h*2+U(-.003,.003),
                      .00155+.001*sin(9*u+phase+t)+.005*u**4*t))
    paper=D.choice(('paper','ragbone','canvas','news' if 'news' in M else 'paper'))
    o=mesh('paper_chip',v,skin(6,4,False,False),paper,(x,y,Z),rot=(0,0,U(-2.,2.)),smooth=True)
    o.modifiers.new('fibre','SOLIDIFY').thickness=.00081
    if i%4==2:
        for j in (-1,1):
            pipe('receipt_line',[(-.71*w,j*.19*h,.003),(.265*w,j*.19*h,.0037)],.00086,'iron',o,n=4)

def tread():
    # Two incomplete footprints, wiped out at the ball of the foot.
    for x,y,angle in ((-.523,-.445,-.418),(.735,-.399,.27)):
        for i in range(N_TREADS):
            t=i*.014
            x1=x-t*sin(angle)
            y1=y+t*cos(angle)
            for s in (-1,1):
                if D.random()<.13: continue
                sl=sliver('mud',x1+s*.018*cos(angle),y1+s*.018*sin(angle),Z+.00125+U(0,.0005),
                          .034,.011,'silt',tilt=0)
                sl.rotation_euler=(pi/2,0,angle+.47*s)
        for i in range(19):
            px=x+U(-.042,.047)
            py=y+U(-.009,.136)
            sl=sliver('mud',px,py,Z+.00132,U(.002,.013),U(.002,.005),'silt')
            sl.rotation_euler=(pi/2,0,U(-1.3,1.3))

def scattered():
    for i in range(N_ICE):
        x0,y0=D.choice(((-.519,-.418),(-1.13,-.25),(.56,-.43),(.144,-.38),(-.371,-.391)))
        x,y=x0+U(-.121,.127),y0+U(-.023,.062)
        r=U(.004,.0152)
        shard(x,y,r,i)
    tread()
    for i in range(N_SCRAPS):
        x=U(-1.21,.765)
        y=U(-.412,-.257)
        litter(x,y,i)
    for i in range(N_BEADS):
        r=U(.0018,.0046)
        x,y,z=U(L+.02,R-.02),F+.001,A+.0004
        if i<18:
            x,y,z=D.choice(base.WEEPS)
            u=D.choice((-1,1))*U(.012,.022)
            x+=u
            y+=U(.002,.027)
            z-=.003-.014*(u/.024)**2
        z-=r*.626
        ball('pearl',(x,y,z),(r,r,1.5*r),'water',n=8,h=5)
    for i in range(7):
        x,y=U(-1.252,-1.061),U(-.425,-.309)
        sl=sliver('flaked_paint',x,y,Z+.00157,U(.009,.046),.007,'old_paint')
        sl.rotation_euler=(pi/2,0,U(-1.24,.912))
    # A flattened crown cap among the string at the short leg
    for x,y in ((.781,-.453),(-.936,-.353)):
        vs=[]
        for k in range(3):
            for i in range(38):
                a=tau*i/38
                r=.013+(.0017*(i%2) if k<2 else 0)
                vs.append((r*cos(a),r*sin(a),(.0005,.004,.006)[k]+.00091*sin(4*a)))
        mesh('crown_cap',vs,skin(38,3),'brass',(x,y,Z),be=.00033)
        lathe('liner',(x,y,Z+.006),[(.011,0),(.011,.0009)],'red',17)

def meshbag(x,y,z,h,w,material,ang,idx):
    # Basket stitch follows a biased bag with one heavier selvedge, diamonds
    # meeting accurately on each row. Knots and drops move with their cord.
    root=obj('knotted_bag',None,(x,y,z))
    lathe('hook_plate',(x,-.362,.683),[(.023,-.003),(.022,.001),(.016,.004)],'iron',16,rot=(pi/2,0,0))
    pipe('crook',[(x,-.36,.685),(x,y+.011,.672),(x,y+.013,z+.011),
                  (x,y+.008,z),(x,y-.01,z-.002),(x,y-.02,z+.012),(x,y-.02,z+.024)],.0044,'brass',n=9)
    for k in range(3):
        pipe('lashing',[(.012*cos(a*tau/15),.004*sin(a*tau/15),-.012-k*.005+.002*sin(a*tau/15)) for a in range(16)],.0029,'rope',root)
    n=12
    rows=17 if idx else 16
    def outline(j,i,sign=1):
        t=j/rows
        u=i*tau/n+sign*j*pi/n+.1*sin(5*t)
        r=w*(.085+.853*sin(pi*t**(1.27 if idx else 1.09))**.753)
        r*=1+.056*sin(u*3+t*8)+.067*sin(u*2+1.5*t)-.093*sin(t*10)
        r*=1+.049*sin(8*u+14*t+idx)+.038*sin(6*u-17*t-idx)
        u+=.041*sin(3*u+14*t)+.047*sin(21*t+idx+.5)
        return (r*cos(u)+.016*sin(6*t)-.023*t*t,r*sin(u)*.642+.007*sin(t*11),
                -.001-h*t+(.014*sin(2*u+t*6)+.004*cos(u*6-t*17))*sin(pi*t))
    for sign in (-1,1):
        for i in range(n):
            pts=[outline(j,i,sign) for j in range(rows+1)]
            pipe('bag_weave',pts,.00237 if i==0 else .00163,material if i!=0 else 'hemp',root,n=5)
    # small tied intersections; the visible side carries more water
    for j in range(1,rows):
        for i in range(n):
            a,b,c=outline(j,i)
            if b>.006 and j%2==1: continue
            ball('net_knot',(a,b,c),(.0033,.0028,.0045),material,root,n=5,h=3,rot=(.55,.36,i*.83))
            if b<-.008 and D.random()<.121:
                ball('net_drop',(a,b-.001,c-.004),(.0023,.0025,.0047),'water',root,n=6,h=4)
    for j in range(5):
        a,b,c=outline(rows,0)
        pipe('tail',[(a+.008*sin(t*.8+j),b+.009*cos(t*.5+j),c-.005*t) for t in range(6+j)],.00155,material,root,n=5)
    pts_tail=(a+.008*sin(9*.8+4),b+.009*cos(9*.5+4),c-.005*9)
    for k in range(3):
        a,b,c=outline(rows,0)
        ball('gather',(a-.007,b,c-.0027*k),(.011,.008,.006),material,root,n=7,h=4)
    if idx:
        for x0,z0,rad,co,ang0 in ((-.036,-.237,.033,'oxide',-.51),(.017,-.264,.031,'float',.47),
                                 (-.031,-.32,.025,'paling_cork',.244)):
            float_body((x0,-.001,z0),co,rad,root,(.123,ang0,.05))
    net_mending(root,idx,outline,rows)
    keyed(root,'rotation_euler',1,ang,.188 if idx else .151,idx*3)
    keyed(root,'rotation_euler',0,.042,-.097,idx*4+1)
    keyed(root,'rotation_euler',2,-.112+.018*idx,.31 if not idx else .589,idx*4+6)
    net_drip(root,pts_tail,idx)
    return root

def float_body(pos,m,r,parent,rot):
    o=obj('net_float',None,pos,parent,rot)
    o.scale=(r,r,r)
    lathe('cork',(0,0,0),[(.292,-1.32),(.599,-1.16),(.897,-.721),(1,-.11),(.987,.279),
              (.823,.872),(.514,1.21),(.308,1.323)],m,12,o)
    lathe('painted_band',(0,0,0),[(1.014,-.141),(1.007,.174)],'chalk',12,o,cap=False)
    lathe('core',(0,0,0),[(.146,-1.43),(.148,1.43)],'hemp',8,o)

def seine(x,y,z,r,m,index):
    root=obj('seine',None,(x,y,z),rot=(0,0,.134 if index else -.083))
    for i in range(14):
        a0=U(0,tau)
        pts=[]
        for j in range(37):
            a=tau*j/36+a0
            rr=r*(.672+.117*cos(3*a+a0)+.11*sin(a*7+i))
            pts.append((rr*cos(a),.703*rr*sin(a),i*.008+.025*sin(a*4+i*.26)))
        pipe('bunched_mesh',pts,.0048,m,root,n=5)
    # loosely thrown net, sagging into the coils
    for u,v in ((1,-1),(-1,1)):
        for i in range(18):
            pts=[]
            for j in range(18):
                a=(i/17-.5)*2
                b=(j/17-.5)*2
                p,q=(a,b) if u==1 else (b,a)
                t=.574*p+.125*q
                yy=.58*q-.27*p
                ripple=.013*sin(9*p+2*q)+.018*cos(q*6+3*p)+.009*sin(11*q+7*p)
                px=r*(t+.04*sin(q*7))
                py=.711*r*(yy+.067*sin(p*8))
                pz=.108+ripple+.016*(1-p*p-q*q)+.017*sin(11*t+2.6*yy)
                pts.append((px,py,pz))
            pipe('seine_mesh',pts,.00197,'sisal' if not index else 'rope',root,n=4)
    # cork line strung across the gathered seine
    pts=[]
    for j in range(43):
        a=j/42*pi
        px=r*.798*cos(a)
        py=r*(.164+.26*sin(a))
        pz=.117+.03*sin(3*a+.66)
        pts.append((px,py,pz))
    pipe('headline',pts,.0042,'hemp',root,n=6)
    for i in (3,13,21,29,38):
        dr=Vector(pts[i+1])-Vector(pts[i-1])
        float_body(pts[i],D.choice(('paling_cork','float','oxide')),U(.014,.026),root,dr.to_track_quat('Z','Y').to_euler())
    return root

def rag(x,y,z,mat_id,side):
    # Towel ends tucked beside the cod box and hanging over the front slat
    n,h=23,42
    def uv(u,t):
        t=(t*41-8)/33
        w=.058+.014*sin(6*t)+.021*max(0,-side)*t
        u=2*u-1
        a=t*pi
        yy=-.102*t-.022*sin(pi*t)+.024*(t**3)
        dz=.041*sin(a)-(.143 if side<0 else .187)*t*t+.011*sin(9*u+4*t)
        dz+=.044*u*t*side
        fold=.013*sin(7*u+2*t+.4)+.007*cos(15*u+3*t)+.006*sin(t*14+5*u)
        xx=u*w+side*.018*t+.009*sin(a*(2.16 if side>0 else 1.4))
        return (xx,yy+fold-.006*t*cos(8*u)-min(0,t)*.141,dz+.017*t*cos(4*u)-.01*u+min(0,t)*.286)
    v=[uv(i/(n-1),j/(h-1)) for j in range(h) for i in range(n)]
    baseobj=mesh('tea_rag',v,skin(n,h,False,False),mat_id,(x,y,z),rot=(0,.075*side,.091),smooth=True)
    baseobj.modifiers.new('weft','SOLIDIFY').thickness=.0013
    baseobj.data.materials.append(M['fawn' if side==1 else 'wine'])
    for q in baseobj.data.polygons:
        i,j=q.index%(n-1),q.index//(n-1)
        if (side==1 and j in (32,34)) or (side==-1 and (j==37 or i in (1,4))): q.material_index=1
    for i in range(n):
        a,b,c=uv(i/(n-1),1)
        pipe('fringe',[(a,b,c+.001),(a+U(-.003,.003),b-.002,c-.009),
                       (a+U(-.006,.006),b-.002,c-U(.013,.026))],.00086,'wax' if i%2 else mat_id,baseobj,n=4)

def newspaper():
    # A scrap of yesterday's landings sheet, trapped at one end. The lifted
    # leading corner and the typesetting share their keyed surface.
    n,h=20,25
    def point(u,t,g,l,r,b):
        w=(.5-u)
        free=t**1.84*(1-.893*u)
        x=-.226+(u-.5)*.187-.024*t-.022*g*free
        y=-.201-.202*t-.023*w+.053*b*free+.008*sin(pi*t*2+u)
        z=.509-.022*t-.024*t*t+.007*sin(u*8+2*t)+.0027*sin(18*u+7*t)
        z+=.016*sin(4*u+t*3)+.008*t*u-.023*t*t
        z+=(.09*g+.037*l+.017*r*sin(7*t+3*u))*free
        return x,y,z
    def sheet(g,l,r,b):
        return [point(i/(n-1),j/(h-1),g,l,r,b) for j in range(h) for i in range(n)]
    o=mesh('loose_sheet',sheet(0,0,0,0),[tuple(reversed(q)) for q in skin(n,h,False,False)],'news',smooth=True)
    uv=o.data.uv_layers.new(name='news')
    for loop in o.data.loops:
        i=loop.vertex_index
        uv.data[loop.index].uv=((i%n)/(n-1),1-(i//n)/(h-1))
    o.modifiers.new('thickness','SOLIDIFY').thickness=.00054
    windkeys(o,{'lift':sheet(1,0,0,0),'flutter':sheet(0,1,0,0),'curl':sheet(0,0,1,0),
                'flick':sheet(0,0,0,1)},cloth_keys(True))

def newsprint():
    # Three columns, deck, halftone and a torn margin; generated here from
    # scratch at build time, mapped by a UV layer on the animated sheet.
    import numpy as np
    nr=np.random.default_rng(SEED)
    a=np.zeros((512,384,4),dtype=np.float32)
    a[:,:,:3]=(.552,.514,.414)
    a[:,:,3]=1
    a[16:21,19:365,:3]*=.216
    a[64:67,19:366,:3]*=.3
    a[82:84,19:365,:3]*=.399
    a[138:256,20:251,:3]*=(.6+.4*nr.random((118,231,1)))
    for j in range(3):
        for i in range(51):
            x0=20+j*117
            y0=89+i*8
            if (137<=y0<=255 and j<2): continue
            xx=x0
            while xx<x0+93:
                ww=nr.integers(5,19)
                a[y0:y0+4,xx:xx+ww,:3]*=nr.uniform(.111,.469)
                xx+=ww+nr.integers(2,6)
    for q in range(30):
        y0,x0=nr.integers(144,244),nr.integers(26,230)
        a[y0:y0+nr.integers(9,20),x0:x0+nr.integers(6,23),:3]*=nr.uniform(.317,.669)
    x0=43
    for char in 'NORTH SEA':
        if char!=' ':
            for stroke in DIES[char]:
                pts=[tuple(map(float,t.split(','))) for t in stroke.split()]
                for p,q in zip(pts[:-1],pts[1:]):
                    for u in np.linspace(0,1,51):
                        xx=x0+int(3.44*(p[0]*(1-u)+q[0]*u))
                        yy=57-int(2.99*(p[1]*(1-u)+q[1]*u))
                        a[yy-2:yy+3,xx-3:xx+3,:3]=.035
        x0+=35
    a[:,:,:3]*=nr.uniform(.75,1.07,(512,384,1))
    img=bpy.data.images.new(PREFIX+'cutting',width=384,height=512,alpha=True)
    img.pixels.foreach_set(a[::-1].copy().reshape(-1))
    img.pack()
    m=mat('news',(.68,.61,.49),.76)
    nt=m.node_tree
    img_node=nt.nodes.new('ShaderNodeTexImage')
    img_node.image=img
    nt.links.new(img_node.outputs[0],craft.principled(m).inputs['Base Color'])

def packing():
    meshbag(-.574,-.406,.633,.342,.061,'hemp',-.121,0)
    meshbag(1.084,-.376,.636,.403,.091,'rope',.027,1)
    seine(-.236,-.129,.359,.23,'rope',0)
    seine(.29,.281,.209,.198,'hemp',1)
    rag(-.421,-.337,.48,'ragbone',-1)
    rag(-.059,-.288,.481,'oxide',1)
    newsprint()
    newspaper()


def deck():
    # eleven boards between the two edge battens
    w=(R-L-.044)/N_PLANKS
    for j in range(N_PLANKS):
        x=L+.022+w*(j+.5)
        z=T-U(0,.0008)
        box('slab',(x,(F+B)/2,(z+A)/2),(w-.002,B-F-.065,z-A),
            ('oak','pine','pine','larch','silvered','oak','pine','pitch','pine','larch','oak')[j],.0026,seg=2)
    for x in (L+.011,R-.011):
        box('edge_banding',(x,(F+B)*.5,(T+A)/2),(.022,B-F,T-A),'teal',.0023,seg=2)
    box('heel',((L+R)/2,B-.016,(T+A)/2),(R-L-.044,.032,T-A),'oak',.002)
    box('lip',((L+R)/2,F+.016,T-.009),(R-L-.044,.032,.018),'fir',.0024,seg=2)
    x0=L+.022
    for idx,(x,y,z) in enumerate(list(base.WEEPS)+[(R-.022+.027,0,0)]):
        x1=x-.027
        box('face',((x0+x1)*.5,F+.016,(A+T-.018)*.5),(x1-x0,.032,T-.018-A),('oak','pine','silvered','pine')[idx],.002,seg=2)
        x0=x+.027
        if z: spout(x,y,z)
    for x in STANDS:
        box('trestle_head',(x,.024,A-.047),(.127,.927,.094),'pitch',.004)
        for s in (-1,1):
            h=Z+(.027 if s<0 and x>0 else 0)
            beam('splayed_leg',(x,.025+s*.413,h+.0047),(x,.025+s*.302,A-.012),.096,.089,'oak',be=.004)
            i=1 if x<0 else -1
            knee=beam('knee',(x,.025+s*.36,.405),(x+i*.317,.025+s*.304,A-.023),.062,.067,'pine',be=.0038)
            if s<0:
                state=D.getstate()
                if x<0: D.random()
                check_brace(knee)
                D.setstate(state)
            beam('cross_brace',(x-i*.074,.025+s*.379,.283),(x-i*.074,.025+s*.046,A-.04),.045,.067,'pitch')
        box('tie',(x,.025,.202),(.078,.843,.087),'silvered')
    for y in (-.33,.365):
        rail(y)
    for j in range(3):
        box('foot_shim',(STANDS[1],-.382,Z+.005+j*.01),(.126,.127,.011),('oak','larch','silvered')[j],.001,rot=(0,0,U(-.23,.1)))

def spout(x,y,z):
    # A pressed U-section with a fall of 5 mm and a return on each edge.
    # Inner surface at the outlet is exactly the survey's WEEP point.
    box('throat',(x,F+.03,z),(.056,.008,.059),'black',.001)
    box('sill',(x,F+.016,(z+A-.006)*.5),(.054,.032,z-A-.006),'pitch')
    def mouth(s,t):
        a=s*pi*.5
        return (x+(.024+.002*t)*sin(a),y+.062*t,z+.005*t+.021*(1-cos(a)))
    v=[]
    n=23
    for j in range(6):
        v.extend([mouth(2*i/(n-1)-1,j/5) for i in range(n)])
    o=mesh('chute',v,skin(n,6,False,False),'stainless',smooth=True)
    o.modifiers.new('tinplate','SOLIDIFY').thickness=.0025
    craft.bevel(o,.00061,2)
    pipe('rolled_lip',[mouth(2*i/(n-1)-1,0) for i in range(n)],.00163,'stainless',n=8)
    for s in (-1,1):
        pipe('rolled_ear',[mouth(s,j/5) for j in range(6)],.00234,'stainless',n=8)
        pipe('collar_edge',[(x+s*.032,F-.0027,z-.009),(x+s*.029,F-.003,z+.015),
                                 (x+s*.021,F-.003,z+.025)],.0019,'stainless',n=6)
        pipe('solder',[(x+s*.021,y+.007,z+.012),(x+s*.024,F+.007,z+.016)],.0012,'zinc',n=6)
    # thin water meniscus on the galvanized channel
    v=[]
    for j in range(11):
        t=j/10
        w=.0075+.005*t+.0015*sin(t*6)
        for k in range(7):
            s=(k-3)/3
            v.append((x+s*w+.0012*sin(7*t),y+t*.044,z+.0015+.004*t+.0013*s*s+.00036*sin(j*2+k)))
    layer=mesh('meniscus',v,skin(7,11,False,False),'water',smooth=True)
    layer.modifiers.new('film','SOLIDIFY').thickness=.002
    ball('flow_start',(x,y+.0007,z),(.0054,.0032,.0034),'water',n=10)
    # Cool highlights in the dribbling edge as water accumulates.
    for j in range(3):
        u=(-.016,.012,.018)[j]
        a=y+.008+j*.004
        b=z-.002+.016*(u/.024)**2
        o=ball('held_drop',(x+u,a,b),(.0026,.0028,.003),'water',n=8,h=6)
        for i in range(8):
            t=i*19+j*5-12
            factor=.69+.21*cos(x*19+i*3)+.08*j
            o.scale.z=.0045*factor
            o.location.z=b-.0014*factor
            o.keyframe_insert('scale',index=2,frame=t)
            o.keyframe_insert('location',index=2,frame=t)
        o.animation_data.action.name=PREFIX+o.name[6:]+'_tension'

def crate(i,coords):
    x,y,z,w,d,h,a=coords
    root=obj('fish_box_%d'%i,None,(x,y,z),rot=(0,0,radians(a)))
    color=('oak','silvered','red','whitewash','pine')[i]
    for j in range(5):
        box('floorboard',((j-2)*w/5,0,.009),(w/5-.003,d-.003,.018),'pine',.001,root)
    for s in (-1,1):
        for q in (-1,1):
            box('cleat',(s*(w/2-.035),q*(d/2-.035),h*.5),(.037,.036,h-.003),'oak',.002,root)
        for j in range(3):
            u=(h-.018)/3
            a=U(-.009,.009)
            if s<0 and (i,j) in ((0,2),(1,0)):
                state=D.getstate()
                torn_plank(root,w,d,.018+(j+.5)*u,u-.007,color,.137 if i==0 else -.083,a)
                D.setstate(state)
            else:
                c='larch' if s<0 and (i,j)==(1,2) else 'fir' if s<0 and (i,j)==(0,0) else color
                box('box_face',(0,s*(d/2-.009),.018+(j+.5)*u),(w,.018,u-.007),c,.0026,root,(0,a,0))
            if j==2:
                crate_end(root,s,w,d,h,'oak' if i%2 else 'pine')
            else:
                box('box_end',(s*(w/2-.01),0,.018+(j+.5)*u),(.02,d-.036,u-.005),'pine',.0017,root)
    crate_details(root,i)
    return root

def stool():
    root=obj('milk_stool',None,base.STOOL,rot=(0,0,.274))
    profile=[(.165,-.048),(.163,-.051),(.162,-.053),(.163,-.056),(.169,-.055),
        (.171,-.051),(.17,-.048),(.17,-.044),(.168,-.018),(.165,-.008),(.159,-.003),
        (.151,-.001),(.139,-.001),(.134,-.003),(.131,-.005),(.092,-.007),
        (.071,-.008),(.041,-.009),(.028,-.007),(.024,-.007),(.021,-.009),
        (.02,-.012),(.02,-.023),(.023,-.024),(.025,-.016),(.032,-.014),(.127,-.012),
        (.147,-.009),(.157,-.014),(.165,-.048)]
    lathe('seat',(0,0,.4),profile,'cobalt',56,root,cap=False)
    for r in (.046,.056,.066,.076,.086,.096,.106,.116,.126):
        z=.3914+(r-.036)*.032
        lathe('seat_grip',(0,0,z),[(r-.0016,0),(r,.00084),(r+.0016,0)],'poly',48,root,cap=False)
    lathe('mould_seam',(0,0,.371),[(.169,-.004),(.17,-.002),(.17,.002),(.169,.003)],'poly',52,root,cap=False)
    # Scuffed top surface
    for i in range(14):
        a=U(0,tau)
        r=U(.062,.127)
        pts=[(r*cos(a)+.014*(j/5-.5),r*sin(a)+.016*(j/5-.5),.39164+(r-.036)*.032) for j in range(6)]
        pipe('score',pts,U(.00027,.00074),'blue_scuff',root,n=4)
    # Tapered injection-moulded feet, with the stiffening webs and low hoop.
    for i in range(4):
        a=pi/4+i*pi/2
        post=obj('stool_leg',None,parent=root,rot=(0,0,a))
        def cross(z,k=1):
            c=.199-.074*(max(0,z)/.362)**1.65
            return [(c+.031*k*cos(j*tau/16),.026*k*(1+.41*z/.36)*sin(j*tau/16),z) for j in range(16)]
        v=[]
        for z,k in ((.006,.682),(.019,.714),(.103,.782),(.232,.854),(.286,.935),
                    (.314,.991),(.347,1.08),(.359,1.14),(.372,1.164),(.389,1.239)):
            v+=cross(z,k)
        mesh('splayed_poly',v,skin(16,10),'cobalt',parent=post,smooth=True)
        for side in (-1,1):
            v=[cross(z,k)[side] for z,k in ((.026,.74),(.107,.799),(.235,.884),(.286,.954),(.319,1),(.358,1.172))]
            pipe('raised_rib',v,.0021,'poly',post,n=5)
            box('web',( .123,.033*side,.353),(.043,.007,.064),'poly',.002,post,(side*.196,.46,.15))
        v=[]
        for z,k in ((-.0005,.713),(.003,.769),(.013,.814),(.016,.77),(.018,.731)):
            v+=cross(z,k)
        mesh('ferrule_foot',v,skin(16,5),'rim' if i!=3 else 'tread',parent=post,smooth=True)
        # Rectangular recess where the sprue was cut away
        if i>=2:
            box('sprue',(.163,0,.359),(.016,.049,.011),'poly',.004,post)
        v=[]
        for j in range(11):
            t=j/10
            x=(.186-.017*t)*(1-t)
            y=(.186-.017*(1-t))*t
            z=.102+.016*sin(pi*t)
            v.extend([(x+dx,y+dx,z+dz) for dx,dz in ((-.007,-.011),(-.007,.011),(.007,.011),(.007,-.011))])
        mesh('foot_rest',v,skin(4,11),'cobalt',parent=post,be=.0042,seg=2)
    # Fragment of a stock label on the rolled rim.
    v=[]
    for j in range(15):
        a=-1.805+j*.033
        for s in (-1,1):
            v.append((.1705*cos(a),.1705*sin(a),.367+s*U(.004,.012)))
    mesh('seat_label',v,skin(2,15,False,False),'bone',parent=root)
    text('16',(0,-.1714,.366),.021,'lampblack',root)

def crate_end(root,side,w,d,h,mat_id):
    # Hand-hole in the carrying end board, cut as a rounded slot in solid wood.
    a=d*.5-.018
    b=(h-.018)/6-.003
    x=side*(w*.5-.01)
    z=h-(h-.018)/6
    n=32
    v=[]
    for xx in (x-.01,x+.01):
        for outer in (True,False):
            for j in range(n):
                theta=j*tau/n
                c,s=cos(theta),sin(theta)
                if outer:
                    k=1/max(abs(c),abs(s))
                    y,dz=a*c*k,b*s*k
                else:
                    y=.057*c
                    dz=b*.603*max(-1,min(1,s*1.59))
                v.append((xx,y,z+dz))
    f=[]
    for j in range(n):
        k=(j+1)%n
        f.extend([(j,j+n,k+n,k),(j+2*n,k+2*n,k+3*n,j+3*n),
                  (j,k,k+2*n,j+2*n),(j+n,j+3*n,k+3*n,k+n)])
    mesh('finger_grip',v,f,mat_id,parent=root,be=.00167,seg=2)

def crate_details(root,i):
    _,_,_,w,d,h,_=CRATES[i]
    # Inward-returned galvanised strapping, copper staples and bolsters
    for s in (-1,1):
        x=s*(w/2-.009)
        for z in (.044,h-.043):
            for j in (-1,1):
                box('nail_end',(s*w*.5,j*(d/2-.039),z),(.004,.008,.009),'iron',.0007,root,(U(-.56,.52),0,0))
        for j in (1,-1):
            box('corner_fold',(s*w*.5,j*(d/2-.033),h*.5),(.002,.024,h-.006),'iron' if j==1 else 'zinc',.00065,root)
            for z in (.04,h-.027):
                box('staple',(s*(w*.5+.001),j*(d/2-.035),z),(.003,.015,.004),'rust',.0007,root)
        for _ in range(4):
            u=U(-w*.433,w*.419)
            zz=D.choice((.026,.013+(h-.018)/3,.013+2*(h-.018)/3,h-.009))
            sliver('box_wear',u,-d*.5-.00028,zz,U(.016,.063),U(.003,.009),D.choice(('sap','old_paint','paling')),root,U(-.102,.089))
    if i in (0,1,4):
        for j in range(4):
            sliver('liner',-.105+U(-.01,.045),-d*.5-.00047,h-.042+j*.004,
                   U(.038,.157),.008,'salty' if j<3 else 'rope',root,U(-.103,.108))
        # salvaged end carries a rope handle in the open hand slot
        for s in (-1,1):
            zc=h-(h-.018)/6
            pts=[]
            for j in range(23):
                t=j/22
                pts.append((s*(w*.5-.012+.037*sin(t*pi)**.346),-.047+.094*t,zc-.061*sin(t*pi)**.717))
            pipe('box_rope',pts,.0061,'hemp',root,n=7)
            for sign in (-1,1):
                ball('rope_knot',(s*(w/2-.025),sign*.045,zc),(.012,.013,.014),'rope',root,n=7,h=4)
    if i==0:
        # a split bottom board, stapled across the crack
        for x in (-.09,.162):
            sliver('deep_split',x,-d/2-.00034,.058,.14,.0036,'black',root,.058)
            for u in (-.029,.033):
                pipe('repair_stitch',[(x+u,-d/2,.044),(x+u-.001,-d/2-.003,.046),
                     (x+u-.005,-d/2-.003,.065),(x+u-.005,-d/2,.069)],.0016,'zinc',root,n=6)

# Wellington last: toe, curved instep, bellows around ankle, flared calf and
# dipped top. One boot lies on its outside with its tread and cuff visible.
def welly_section(a,section,idx):
    z,rx,ry,cy=section
    c,s=cos(a),sin(a)
    lower=max(0,1-z/.113)
    px=rx*c*(1-.113*lower*s+.121*lower*cos(2*a+pi))
    py=ry*s+cy
    dz=lower*(.0053*max(0,-s)**6+.008*exp(-((s-.31)/.23)**2))
    crease=exp(-((z-.135)/.047)**2)
    phase=218*z+3.4*c+.6*sin(5*a)+idx*3
    ripple=crease*(.0027*cos(phase)+.0016*sin(phase*.58))*(.44+max(0,-s))
    px+=ripple*c+.0025*sin(13*z+idx)*z
    py+=ripple*s+.0043*(z/.37)**2*cos(2*a+idx)
    dz+=max(0,(z-.27)/.1)**2*(.0091*s-.0044*c+.003*sin(3*a+idx))
    sh=max(0,(z-.166)/.204)**2
    # Permanent buckling from being left lying wet.
    edge=sh*(.0032*sin(3*a+idx)+.0017*sin(5*a+idx*1.88))
    px+=edge*c+sh*(.003,-.004,.001)[idx]
    py+=edge*s+sh*(-.003,.004,-.004)[idx]
    dz+=.0025*sh*cos(4*a+idx)*(.5+idx*.28)
    return (px,py,z+dz)

LAST=[(.03,.065,.142,-.071),(.041,.064,.142,-.071),(.049,.061,.14,-.071),
      (.064,.06,.137,-.071),(.077,.058,.13,-.068),(.086,.057,.123,-.064),
      (.093,.055,.109,-.054),(.099,.054,.095,-.042),(.107,.052,.077,-.027),
      (.116,.051,.069,-.014),(.125,.051,.062,-.008),(.133,.051,.061,-.007),
      (.141,.052,.06,-.004),(.148,.052,.059,-.002),(.154,.052,.059,-.001),
      (.161,.053,.06,0),(.166,.054,.061,.001),(.173,.054,.061,.001),
      (.192,.055,.062,.002),(.216,.056,.064,.004),(.246,.059,.067,.005),(.282,.063,.072,.007),
      (.309,.066,.076,.009),(.339,.067,.078,.01),(.36,.069,.079,.012),
      (.363,.069,.079,.012),(.364,.061,.071,.012),(.35,.06,.07,.012),
      (.31,.059,.067,.009),(.254,.053,.061,.005),(.195,.048,.053,.001),(.128,.043,.05,0)]

# Salt bloom, slip clay and specks deposited by the landing steps.
def dock_mud():
    mat('wine',(.233,.033,.025),.619)
    mat('wool',(.29,.236,.183),.766)
    mat('corn',(.542,.292,.061),.389,0,.11)
    mat('patch_gum',(.071,.098,.091),.37,0,.095)
    mat('cement',(.211,.179,.094),.562)
    mat('boot_band',(.335,.07,.033),.411,0,.041)
    mat('fawn',(.467,.43,.327),.69)
    patina('patch_gum',(.064,.093,.088),51,.0016)
    patina('corn',(.55,.279,.046),42,.001,(.177,.098,.029),(.671,.351,.072))
    patina('boot_band',(.454,.07,.034),21,.0007)
    for k in ('wool','wine','fawn','ragbone','oxide'):
        m=M[k]
        p=craft.principled(m)
        nt=m.node_tree
        tc=nt.nodes.new('ShaderNodeTexCoord')
        xyz=tc.outputs['Object']
        speck=craft._noise(nt,518,2,coords=xyz).outputs[0]
        col=craft._source(nt,p.inputs['Base Color'])
        nt.links.new(craft._mix_color(nt,fade(nt,speck,.565,.804),col,(.186,.157,.103)),p.inputs['Base Color'])
        p.inputs['Sheen Weight'].default_value=.177
        bump(nt,p,speck,.00094,.63)
    for k in ('tread','rubber','rim','gum','patch_gum','corn','boot_band'):
        nt=M[k].node_tree
        bs=craft.principled(M[k])
        p=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
        sep=nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(p,sep.inputs[0])
        mottle=craft._noise(nt,29,4,coords=p).outputs[0]
        speck=craft._noise(nt,157,3,coords=p,rough=.632).outputs[0]
        edge=craft._math(nt,'ADD',mottle,craft._math(nt,'MULTIPLY',speck,1.23))
        mask=fade(nt,edge,1.393,1.524)
        high=fade(nt,sep.outputs[2],.216,.046)
        clay=craft._math(nt,'MULTIPLY',mask,craft._math(nt,'ADD',.364,high))
        col=craft._source(nt,bs.inputs['Base Color'])
        mud=craft._mix_color(nt,mottle,(.081,.062,.045),(.385,.289,.158))
        nt.links.new(craft._mix_color(nt,clay,col,mud),bs.inputs['Base Color'])
        rough=craft._source(nt,bs.inputs['Roughness'],'VALUE')
        wet=craft._math(nt,'MULTIPLY',fade(nt,mottle,.523,.656),.205)
        nt.links.new(craft._math(nt,'MAXIMUM',.146,craft._math(nt,'SUBTRACT',rough,wet)),bs.inputs['Roughness'])
        bump(nt,bs,craft._math(nt,'ADD',clay,craft._math(nt,'MULTIPLY',speck,.163)),.00163,.463)

def wool_tops(o):
    # Worn ribbed sea-boot stocking left inside out over one cuff.
    path=[(.052,.279),(.056,.333),(.047,.368),(.052,.383),(.06,.39),(.073,.382),
          (.078,.37),(.077,.361),(.079,.354),(.079,.349),(.078,.344),(.075,.338),
          (.076,.334),(.077,.328),(.073,.319),(.069,.317),(.066,.321)]
    def point(a,j,extra=0):
        r,z=path[j]
        top=min(1,max(0,(z-.285)/.052))
        t=max(0,j-5)/11
        dr=top*(.0021*sin(11*a+.23*j)+.00274*sin(7*a-.17*j)+.00155*cos(5*a+1.5*t))
        dz=top*(.003*cos(2*a-.56)+.003*sin(3*a)+.002*sin(5*a+.86)+.002*sin(9*a+t*2))
        dz+=.014*t*sin(a+1.13)
        px,py,pz=welly_section(a,(.364,.071,.082,.012),0)
        outer=min(1,max(0,j-4))
        radial=r-.071+dr+extra+.004*outer
        if j in (1,2): radial-=.005
        return (px+radial*cos(a),py+radial*sin(a),z+dz+pz-.364)
    n=52
    v=[point(i*tau/n,j) for j in range(len(path)) for i in range(n)]
    sock=mesh('stocking',v,skin(n,len(path),False),'wool',parent=o,smooth=True)
    sock.data.materials.append(M['wine'])
    sock.data.materials.append(M['fawn'])
    for p in sock.data.polygons:
        j=p.index//n
        p.material_index=1 if j in (8,9,11) else 2 if j in (10,12,13) else 0
    # Dedicated ribs catch the strip reflected in the wet fibres.
    vs,fs=[],[]
    for i in range(52):
        a=tau*i/52
        start=len(vs)
        for j in range(5,15):
            for s in (-1,1):
                vs.append(point(a+s*.011,j,.00078))
        for k in range(start,start+18,2):
            fs.append((k,k+1,k+3,k+2))
    mesh('rib_knit',vs,fs,'carbon',parent=o,smooth=True)

def cobbler(o,idx):
    if idx==0:
        wool_tops(o)
    # Old patches follow the taper and crease of the same boot last.
    angle=(-1.17,-1.82,-.977)[idx]
    def surface(a,z,extra):
        for low,high in zip(LAST[:24],LAST[1:25]):
            if low[0]<=z<=high[0]:
                t=(z-low[0])/(high[0]-low[0])
                row=[a0+(b-a0)*t for a0,b in zip(low,high)]
                x,y,h=welly_section(a,row,idx)
                return (x+extra*cos(a),y+extra*sin(a),h)
        raise ValueError(z)
    if idx==2:
        z0=.206
        for j in range(2):
            v=[]
            h=.033 if j==0 else .029
            for k in range(6):
                t=k/5
                width=(.554-j*.046)*(1-.176*(t*2-1)**4)
                for i in range(11):
                    u=i/5-1
                    a=angle+u*width+.198*(t-.5)
                    z=z0+h*(t*2-1)+u*.007+.0012*sin(u*12+t*3)
                    v.append(surface(a,z,.001+j*.00119))
            patch=mesh('vulcanite',v,skin(11,6,False,False),'cement' if j==0 else 'patch_gum',parent=o,smooth=True)
            patch.modifiers.new('rubber_cement','SOLIDIFY').thickness=.00079
    elif idx==1:
        def badge(s):
            pts=[]
            for j in range(26):
                t=tau*j/26
                pts.append(surface(angle+.352*s*cos(t),.302+.0148*s*sin(t),.0013))
            return pts
        mesh('rubber_seal',badge(1)+[surface(angle,.302,.00135)],[(k,(k+1)%26,26) for k in range(26)],'rim',parent=o,smooth=True)
        pts=badge(.958)
        pipe('mould_edge',pts+[pts[0]],.00115,'corn',o,4)
        text('9',surface(angle,.302,.0028),.031,'bone',o,(pi/2,0,angle+pi/2))
    # Toe scuffs, dried white splash arcs and sporadic wet points.
    for j in range(15):
        a=U(-2.35,-.7)
        z=U(.109,.333)
        w=U(.022,.094)
        delta=U(-.005,.011)
        vs=[]
        for k in range(4):
            for s in (-1,1):
                vs.append(surface(a+k*w,z+s*U(.0007,.0028)+delta*k/3,.0021))
        mesh('rubber_scuff',vs,skin(2,4,False,False),D.choice(('salty','grit','silt','cement')),parent=o)
    for j in range(9):
        a=U(-2.592,-.776)
        h=U(.052,.25)
        r=U(.0012,.0027)
        ball('boot_drop',surface(a,h,.0012),(r,r,r*1.27),'water',o,6,3)

def hose_lag(hose,tracer,points,nozzle):
    from mathutils import Matrix
    start=len(points)-24
    pivot=Vector(points[start])
    root=obj('jet_swing',None,pivot)
    nozzle.parent=root
    nozzle.location=Vector(points[-1])-pivot
    # Shape keys gradually transfer the motion from a fixed full turn to
    # a freely swinging nozzle. Tip translation matches the brass fitting.
    angles=[(-1,-.022),(8,.005),(19,-.011),(27,.013),(34,-.007),(42,.045),(47,.069),
            (55,-.018),(62,.03),(69,-.014),(77,.012),(83,-.008),(91,.003),
            (100,.065),(108,-.012),(115,.024),(123,-.009)]
    for o,n in ((hose,12),(tracer,4)):
        o.shape_key_add(name='Basis')
        sk=o.data.shape_keys
        sk.name=PREFIX+o.name[6:]+'_flex'
        key=o.shape_key_add(name='lag')
        key.slider_min=-1
        for k in range(start+1,len(points)):
            q=min(1,(k-start)/20)
            matrix=Matrix.Rotation(.07*q*q*(3-2*q),3,'Y')
            for i in range(k*n,k*n+n):
                pt=key.data[i]
                pt.co=pivot+matrix@(pt.co-pivot)
        for t,a in angles:
            key.value=a/.07
            key.keyframe_insert('value',frame=t)
        sk.animation_data.action.name=PREFIX+o.name[6:]+'_jet_lag'
    for t,a in angles:
        root.rotation_euler.y=a
        root.keyframe_insert('rotation_euler',index=1,frame=t)
    root.animation_data.action.name=PREFIX+'jet_lag'
    # Worn tape on the tube and captive clamp screw. Make the winding
    # conform to the last three hose sections, held rigid with the jet.
    for j in range(5):
        a0=Vector(points[-3])
        a1=Vector(points[-2])
        v=a1-a0
        p=a0+v*(.115+j*.168)-pivot
        lathe('hose_wrap',p,[(.0125,-.004),(.0135,-.003),(.0132,.003)],'tread' if j!=2 else 'twist',16,root,
              (v+Vector((.002*sin(j),.001*cos(j),0))).to_track_quat('Z','Y').to_euler(),cap=False)
    box('worm',(0,.014,-.018),(.02,.008,.009),'iron',.0013,nozzle)
    lathe('worm_screw',(-.011,.015,-.018),[(.005,0),(.005,.007),(.003,.008)],'zinc',7,nozzle,(0,-pi/2,0))
    for z in (.087,.093):
        lathe('ferrule',(0,0,z),[(.0113,0),(.0127,.0008),(.012,.002)],'iron',16,nozzle,cap=False)
    bead=ball('jet_pearl',(.003,0,.106),(.0031,.0032,.0046),'water',nozzle,8,5)
    for f,h in ((1,.002),(38,.005),(49,.007),(52,.003),(81,.004),(106,.006),(120,.0061)):
        bead.scale.z=h
        bead.keyframe_insert('scale',index=2,frame=f)
    bead.animation_data.action.name=PREFIX+'jet_beading'

def whip_rags():
    # After batching, the fringe vertices are in the same pattern space
    # as their towel. Key them with identical pinned and moving ends.
    for q in list(C.objects):
        if q.name.startswith(PREFIX+'tea_rag'):
            parent=q
        elif q.name.startswith(PREFIX+'fringe') and q.parent and q.parent.name.startswith(PREFIX+'tea_rag'):
            parent=q.parent
        else:
            continue
        left=parent.location.x<-.2
        q.shape_key_add(name='Basis')
        sk=q.data.shape_keys
        sk.name=PREFIX+q.name[6:]+'_wet_hem'
        for mode in (0,1):
            key=q.shape_key_add(name='pull' if not mode else 'return')
            key.slider_min=-1
            for vertex in key.data:
                x,y,z=vertex.co
                t=min(1,max(0,(-z-.026)/(.109 if left else .147)))
                t=t*t*(3-2*t)
                if mode==0:
                    v=(-.039*t,-.016*t+.004*t*sin(x*54),.007*t)
                else:
                    v=(.009*t*sin(x*24+t*3),-.013*t*sin(x*31+2*t),.004*t*cos(x*22))
                vertex.co+=Vector(v)
            for f in range(-5,130,4):
                a=f-(5 if left else 1)
                g=sum(exp(-((a-peak)/9)**2) for peak in base.GUSTS)
                key.value=(.21+.74*g)*sin(.294*a+.51) if mode else .081+.728*g+.146*sin(.312*a)
                key.keyframe_insert('value',frame=f)
        sk.animation_data.action.name=PREFIX+q.name[6:]+'_gust'
def net_mending(o,idx,outline,rows):
    # Old floats are threaded onto one tail. In the shallow bag the seller
    # keeps a beech netting shuttle and the remains of green repair twine.
    if idx:
        pts=[(-.032,.001,-.403),(-.012,-.007,-.367),(-.007,0,-.302),
             (.034,-.007,-.293),(.033,-.002,-.252),(.018,.002,-.213),
             (-.006,.002,-.209),(-.061,.002,-.277),(-.034,.001,-.342),(-.022,-.001,-.386)]
        pipe('float_lace',pts,.00318,'hemp',o,5)
        for j in range(7):
            pts=[]
            for k in range(19):
                a=tau*k/18
                pts.append((-.013+.027*cos(a),.014*sin(a),-.331-.0063*j+.015*sin(a+j*.36)))
            pipe('stowed_line',pts,.00266,'sisal' if j%3 else 'twist',o,4)
    else:
        p=obj('needle',None,(-.023,.005,-.226),o,rot=(.095,-.123,.831))
        box('shuttle',(0,0,0),(.021,.007,.114),'larch',.0032,p)
        for s in (-1,1):
            beam('ear',(s*.008,0,.055),(s*.005,0,.09),.005,.006,'oak',p,.0016)
            beam('ear',(s*.006,0,-.052),(s*.008,0,-.074),.005,.006,'larch',p,.0014)
        for j in range(13):
            r=.018+.003*sin(j*.43)
            pts=[]
            for k in range(13):
                a=tau*k/12
                pts.append((r*cos(a),.014*sin(a),-.028+j*.004+.004*cos(a+.41*j)))
            pipe('needle_line',pts,.00273,'sisal' if j%5 else 'hemp',p,5)
        pipe('thread_end',[(.013,0,.022),(.015,-.007,-.062),(-.007,-.012,-.082),(-.008,.004,-.075)],.00193,'hemp',p,n=4)
    # Pale splices curling off three knots. Avoid a wire-cage silhouette.
    for j,i in ((5,7),(10,4),(12,2),(9,3)):
        if j>=rows: continue
        p=Vector(outline(j,i))
        for k in (-1,0,1):
            v=p+Vector((k*.0012,-.002,.002))
            pipe('fray',[v,v+Vector((-.003,-.004,-.008)),v+Vector((-.006+k*.005,-.003,-.016-k*.004))],
                 .00094,'wax' if k else 'hemp',o,n=4)
    for j in (3,5,7,11):
        pts=[outline(j+k,(9-(j//2))%12) for k in range(3)]
        pts=[(x,y-.0016,z) for x,y,z in pts]
        pipe('net_splice',pts,.00217,'twist' if idx else 'reed',o,n=5)

def net_drip(o,xyz,idx):
    # Sample the three keyed rotations only at construction. Once a drop
    # releases, the loop can twist without dragging the fall sideways.
    from mathutils import Euler
    curves=sorted(o.animation_data.action.fcurves,key=lambda fc:fc.array_index)
    def hem(t):
        angles=Euler(tuple(fc.evaluate(t) for fc in curves))
        return o.location+angles.to_matrix()@Vector(xyz)
    q=ball('net_tear',hem(0),(.002,.002,.002),'water',n=8,h=4)
    releases=(34+idx*6,91+idx*6)
    for f in range(0,122):
        t=max([r for r in releases if r<=f] or [-24+idx*6])
        dt=f-t
        if dt<=7:
            start=hem(t)
            v=(start-hem(t-1))*.88
            pos=start+v*dt
            pos.z-=.006+.5*9.81*(dt/24)**2
            width=.0033-.00021*dt
            height=.007+.0023*dt
            if pos.z<height:
                previous=start.z-.006+v.z*(dt-1)-.5*9.81*((dt-1)/24)**2
                width=.008 if previous>0 else .00004
                height=.00107 if previous>0 else .00004
                pos.z=.0016
        else:
            size=min(1,(dt-8)/45)
            width=.00007+.0031*size**.59
            height=.00014+.0066*size**1.37
            pos=hem(f)
            pos.z-=height*.71
        q.location=pos
        q.scale=(width,width,height)
        q.keyframe_insert('location',frame=f)
        q.keyframe_insert('scale',frame=f)
    q.animation_data.action.name=PREFIX+q.name[6:]+'_shake'
    for fc in q.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'

def boot(x,y,a,material,idx,scale=1,side=False):
    root=obj('wellie',None,(x,y,.068*scale if side else Z),rot=(0,0,radians(a)))
    root.scale=(scale,)*3
    o=obj('upper',None,parent=root,rot=(0,-pi/2 if side else 0,0))
    def last(name,sections,m,cap=False,n=28):
        verts=[welly_section(tau*i/n,row,idx) for row in sections for i in range(n)]
        return mesh(name,verts,skin(n,len(sections),cap),m,parent=o,smooth=True)
    top=last('vulcanised',LAST,material,True)
    top.data.materials.append(M['lining'])
    for p in top.data.polygons[26*28:]: p.material_index=1
    last('outsole',[(.009,.062,.138,-.071),(.011,.066,.144,-.071),(.02,.067,.145,-.071),
                     (.027,.066,.145,-.071),(.035,.065,.144,-.071),(.041,.064,.143,-.071)],'tread',True)
    last('foxing',[(.022,.0675,.146,-.071),(.024,.068,.146,-.071),(.03,.067,.146,-.071),(.035,.066,.145,-.071),
                   (.039,.065,.143,-.071)],'rim')
    hi=('boot_band','corn','gum')[idx]
    last('cuff_lip',[(.339,.067,.078,.01),(.341,.069,.08,.01),(.359,.071,.082,.012),
                   (.364,.071,.082,.012),(.367,.069,.079,.012),(.367,.061,.07,.012),(.363,.06,.07,.012)],hi)
    last('safety_stripe',[(.333,.068,.079,.01),(.336,.068,.0795,.01)],hi)
    # raised toe reinforcement following the last
    vs=[]
    for j,sec in enumerate(LAST[:8]):
        for k in range(17):
            a=-pi/2+(k/8-1)*(1.428-.069*j)
            px,py,pz=welly_section(a,sec,idx)
            vs.append((px+.0017*cos(a),py+.0019*sin(a),pz+.0015))
    mesh('cap',vs,skin(17,8,False,False),'rubber' if idx!=1 else 'tread',parent=o,smooth=True)
    pipe('toe_seam',vs[-17:],.00148,'rim',o,n=5)
    for side_angle in (pi*.5,pi+.035,.004):
        pts=[welly_section(side_angle,row,idx) for row in LAST[10:25]]
        pipe('spine_seam',pts,.00175,'rim',o,n=5)
    # Moulded heel cleat and canvas loop inside the cuff.
    box('kick_off',(0,.07,.061),(.061,.02,.017),'tread',.006,o,seg=2)
    pipe('pull_tab',[(-.018,.082,.337),(-.015,.088,.385),(0,.087,.391),(.014,.085,.381),(.014,.082,.337)],.005,'canvas',o,n=6)
    for j in range(15):
        yy=.049-.0172*j
        width=.02+.027*max(0,sin((j+.65)*pi/16))**.39
        for s in (-1,1):
            box('lug',(s*width*.52,yy,.0065 if j<4 or j>7 else .013),
                (width,.011,.014),'tread',.0015,o,(0,0,s*(.36 if j<5 else -.296)))
    for i in range(3):
        last('calf_rib',[(.251+.009*i,.061+.001*i,.069+.001*i,.0055),
                   (.253+.009*i,.062+.001*i,.07+.001*i,.0055)],'rim',n=24)
    state=D.getstate()
    cobbler(o,idx)
    D.setstate(state)
    return root

def line_repairs():
    # The two visible handles are laid three-strand rope. Twist a pair of
    # finer ridges around the existing core in its moving normal frame.
    for i in (0,1):
        root=bpy.data.objects[PREFIX+'fish_box_'+str(i)]
        _,_,_,w,d,h,_=CRATES[i]
        z=h-(h-.018)/6
        for phase in (0,pi):
            pts=[]
            for j in range(81):
                t=j/80
                a=phase+11.5*tau*t+.5*sin(t*15)
                v=.061*.717*pi*cos(t*pi)*max(.01,sin(t*pi))**(-.283)
                normal=Vector((0,v,.094)).normalized()
                point=Vector((w*.5-.012+.037*sin(t*pi)**.346,-.047+.094*t,z-.061*sin(t*pi)**.717))
                pts.append(point+Vector((.00597*cos(a),0,0))+normal*(.00589*sin(a)))
            pipe('laid_rope',pts,.00098,'rope' if i==0 else 'reed',root,n=4)
        for j in range(3):
            p=(w*.5+.025,-.002+j*.0034,z-.061)
            lathe('rope_band',p,[(.0061,0),(.00767,.0006),(.007,.003)],'twist',9,root,(pi/2,0,0),cap=False)

def bundled_hose():
    # A short offcut keeps six turns together at the back. The loose
    # length carrying the jet remains free to swing.
    for j in range(4):
        offset=j*.0043
        pts=[]
        for k in range(28):
            a=k*tau/27
            x=.5+.034*cos(a)*max(.001,abs(cos(a)))**(-.53)
            y=-.113+.102*sin(a)*max(.001,abs(sin(a)))**(-.59)
            z=.297+offset+.006*cos(2*a+offset*211)+.006*sin(a)
            pts.append((x,y,z))
        pipe('coil_hitch',pts,.00245,'dried' if j==1 else 'hemp',n=5)
    pipe('coil_knot',[(.483,-.203,.304),(.485,-.211,.323),(.501,-.219,.312),(.505,-.219,.292),
                      (.492,-.216,.291),(.481,-.224,.315),(.49,-.222,.321),(.503,-.224,.296),
                      (.478,-.23,.261),(.479,-.235,.244)],.00296,'hemp',n=6)
    for j in range(4):
        pipe('twine_tip',[(.479,-.235,.245),(.477+j*.001,-.234,.24),(.47+j*.004,-.237,.235-j*.002)],.001,'rope',n=4)

def hose():
    # A sloping hook fixed to the inside of the front stretcher bears the coil.
    x0=.655
    box('hose_anchor',(x0,-.291,.707),(.063,.014,.072),'iron',.003)
    pipe('hose_cradle',[(x0,-.29,.696),(x0,-.246,.651),(x0,-.238,.542),(x0,-.256,.509),
                         (x0,-.209,.502),(x0,-.063,.504),(x0,-.045,.53),(x0,-.045,.563)],.008,'zinc',n=10)
    steps=60
    turns=6
    points=[]
    for j in range(turns*steps+5):
        a=pi*.24+tau*j/steps
        u=j/(steps*turns)
        rx=.131+.012*sin(a*2+.61)+.01*cos(11*u)
        rz=.207+.019*sin(12*u)
        x=x0+rx*cos(a)+.012*cos(9*u)*sin(a)-.019*(1-sin(a))
        y=-.076-.175*u-.045*cos(a)+.008*sin(3*a+.9)
        z=.516-rz*(1-sin(a))+.012*cos(a*2+pi*.5)
        points.append((x,y,z))
    # Let the loose end fall down the front, with a worked brass nozzle.
    p=Vector(points[-1])
    path=[p,Vector((.639,-.32,.584)),Vector((.474,-.416,.415)),Vector((.608,-.421,.295))]
    for j in range(1,24):
        a=j/23
        points.append(path[0]*(1-a)**3+3*path[1]*a*(1-a)**2+3*path[2]*a*a*(1-a)+path[3]*a**3)
    rubber=pipe('hose',points,.012,'hose',n=12)
    # Fine faded tracer along one side
    trace=[(x,y-.0116,z) for x,y,z in points]
    tracer=pipe('tracer',trace,.00096,'wax',n=4)
    v=points[-1]-points[-2]
    nozzle=obj('sprayer',None,points[-1],rot=v.to_track_quat('Z','Y').to_euler())
    lathe('connector',(0,0,0),[(.014,-.023),(.015,-.021),(.015,-.007),(.014,-.004),(.014,.013)],'zinc',18,nozzle)
    lathe('nut',(0,0,.004),[(.02,0),(.021,.003),(.021,.019),(.018,.023)],'brass',8,nozzle,smooth=False)
    lathe('jet',(0,0,.025),[(.016,-.004),(.016,.008),(.02,.012),(.02,.027),(.014,.031),
         (.01,.058),(.009,.082),(.012,.09),(.012,.102),(.009,.106),(.004,.106),(.004,.093)],'brass',22,nozzle)
    for i in range(5):
        lathe('knurl',(0,0,.037+.003*i),[(.02,0),(.0214,.001),(.02,.002)],'brass',18,nozzle,cap=False)
    for i in range(2):
        lathe('clamp',(0,0,-.023+i*.019),[(.015,0),(.016,.001),(.016,.004),(.014,.005)],'iron',16,nozzle,cap=False)
    hose_lag(rubber,tracer,points,nozzle)
    lathe('fitting',points[0],[(.017,-.025),(.017,-.003),(.014,.004)],'brass',12,rot=(Vector(points[1])-Vector(points[0])).to_track_quat('Z','Y').to_euler())

def worn_oilskin():
    mat('plum',(.113,.043,.058),.718)
    mat('turn_up',(.16,.073,.092),.69)
    mat('wool_ridge',(.218,.112,.119),.67)
    mat('rope_yarn',(.36,.256,.189),.77)
    mat('mended',(.127,.164,.102),.531,0,.047)
    mat('mustard',(.496,.279,.053),.531,0,.033)
    mat('pencil_paint',(.52,.103,.025),.358,0,.069)
    for key in ('plum','turn_up','wool_ridge','rope_yarn','mended','oilskin','binding','pocket','duck'):
        m=M[key]
        nt=m.node_tree
        bs=craft.principled(m)
        fabric=key in ('plum','turn_up','wool_ridge','rope_yarn')
        # Generated coordinates follow the moving garment after baking.
        xyz=nt.nodes.new('ShaderNodeTexCoord').outputs['Generated']
        fleck=craft._noise(nt,1,2,coords=scalevec(nt,xyz,(82,55,114) if fabric else (194,96,417))).outputs[0]
        blot=craft._noise(nt,1,5,coords=scalevec(nt,xyz,(4,3,7)),rough=.641).outputs[0]
        base_color=craft._source(nt,bs.inputs['Base Color'])
        if fabric:
            mix=craft._mix_color(nt,fade(nt,fleck,.546,.785),base_color,(.196,.14,.108))
            bs.inputs['Sheen Weight'].default_value=.26
            bump(nt,bs,fleck,.00186,.65)
        else:
            white=craft._math(nt,'ADD',blot,craft._math(nt,'MULTIPLY',fleck,.596))
            mix=craft._mix_color(nt,fade(nt,white,1.019,1.267),base_color,(.258,.237,.164))
            p=craft._source(nt,bs.inputs['Roughness'],'VALUE')
            delta=craft._math(nt,'SUBTRACT',.129,craft._math(nt,'MULTIPLY',fade(nt,blot,.43,.578),.147))
            nt.links.new(craft._math(nt,'ADD',p,delta,True),bs.inputs['Roughness'])
            bs.inputs['Coat Weight'].default_value=.063
            bs.inputs['Coat Roughness'].default_value=.298
            bump(nt,bs,craft._math(nt,'ADD',fleck,blot),.00115,.39)
        nt.links.new(mix,bs.inputs['Base Color'])

def watch_cap():
    # A salt-stiff watch cap hung from an improvised line through the old
    # repair on the rail. Its upper folds are pinched together at the clip.
    origin=(.646,1.623,1.887)
    pipe('cap_cord',[(.583,1.781,1.997),(.584,1.709,1.947),(.64,1.629,1.902),
                  (.648,1.621,1.887),(.652,1.641,1.909),(.596,1.786,1.979)],.00365,'rope',n=6)
    o=obj('watch_cap',None,origin)
    for j in (-1,1):
        box('clip',(.0,.007*j,-.004),(.023,.01,.042),'pine',.002,o,rot=(j*.092,.28,0))
    pipe('spring',[(-.016,-.013,.003),(.014,-.013,-.004),(.015,.012,-.004),(-.016,.014,.003)],.00195,'iron',o,6)
    keyed(o,'rotation_euler',0,.074,-.102,5)
    keyed(o,'rotation_euler',1,-.167,.224,4)
    keyed(o,'rotation_euler',2,.099,.322,8)
    # Pointed crown, crumpled tube, doubled cuff, opening.
    path=((0,.008),(.011,.027),(.023,.044),(.038,.067),(.066,.085),(.089,.093),
          (.105,.102),(.133,.102),(.156,.099),(.164,.099),(.159,.103),
          (.15,.106),(.15,.111),(.155,.115),(.17,.114),(.176,.114),(.181,.113),
          (.193,.112),(.197,.111),(.203,.111),(.215,.11),(.222,.11),(.224,.105),
          (.22,.098),(.205,.098),(.18,.098),(.146,.095),(.08,.089),(.03,.04))
    def polar(a,j,bias=0):
        h,r=path[j]
        k=min(1,h/.102)
        scale=min(1,h/.034)
        twist=a+.12*sin(21*h)+.063*sin(a*3+h*21)
        corrugation=.0102*sin(twist*6)+.0071*cos(9*twist+3*h)+.0036*sin(13*twist+16*h)
        delta=scale*((1.23-.75*k)*corrugation+.012*cos(3*twist)+.006*sin(39*h-2*a))
        rr=r+delta+bias
        x=rr*cos(a)-.014*sin(21*h)
        y=.381*rr*sin(a)-.028*k+.011*scale*sin(3*a+17*h)
        z=-h+k*(.012*cos(3*a+.1)+.011*sin(a*2+31*h)+.007*sin(5*a+6*h))-.006*k*sin(a)
        return (x,y,z)
    n=72
    verts=[polar(i*tau/n,j) for j in range(len(path)) for i in range(n)]
    cap=mesh('ribbed_crown',verts,[tuple(reversed(f)) for f in skin(n,len(path),True)],'plum',parent=o,smooth=True)
    for mt in ('turn_up','rope_yarn','mustard','lining'):
        cap.data.materials.append(M[mt])
    for face in cap.data.polygons:
        j=face.index//n
        face.material_index=3 if j==18 else 2 if j==15 else 1 if 10<=j<=22 else 4 if j>=23 else 0
    # Broken wales. Raised stitches run over the rolled front and catch
    # glints, stopping either side of the two knitted stripes.
    v,f=[],[]
    for i in range(65):
        a=pi*.93+pi*1.15*i/64
        for j0,j1 in ((12,15),(16,18),(19,22)):
            start=len(v)
            for j in range(j0,j1+1):
                for sign in (-1,1): v.append(polar(a+sign*.012,j,.00097))
            for k in range(start,len(v)-2,2): f.append((k,k+2,k+3,k+1))
    mesh('welting',v,f,'wool_ridge',parent=o,smooth=True)
    for j in (12,21):
        pipe('cuff_seam',[polar(tau*i/56,j,.00036) for i in range(57)],.00149,'wine',o,5)
    for a in (3.85,4.31,5.36):
        p=Vector(polar(a,21))
        pipe('loose_yarn',[p,p+Vector((.002,-.003,-.008)),p+Vector((-.003,-.003,-.011)),
                   p+Vector((-.005,-.001,-.004))],.00093,'rope_yarn',o,n=4)

def odds_on_rail():
    # A few receipts saved under the batten. The gaps from all three lost
    # hooks remain, surrounded by previous holes, paint shadows and ferric runs.
    y=HY-.03363
    for i,x in enumerate(PEGS):
        for j in range(5):
            z=HZ+U(-.037,.037)
            sliver('fret',x+U(-.056,.042),y-U(.0001,.00042),z,U(.013,.089),U(.0011,.008),
                   D.choice(('paling','chalk_dust','red_lead','silt')),tilt=U(-.054,.061))
        dribble(x,y-.00037,HZ-.008,.037,U(.009,.026),'iron_run')
        if i in (2,4,9):
            for j in (-1,1):
                lathe('bore',(x+j*.032,y,HZ-j*.014),[(.006,.0002),(.004,.00071)],'kern',9,rot=(pi/2,0,0))
                lathe('bore_shadow',(x+j*.032,y-.0008,HZ-j*.014),[(.003,0),(.003,.0002)],'black',8,rot=(pi/2,0,0))
    for i,x in enumerate((-.733,.117,.996)):
        z=HZ+.024
        o=obj('memo',None,(x,y-.004,z))
        pin(x,y-.005,z,r=.0051,m='zinc')
        keyed(o,'rotation_euler',0,-.092,-.266,5+i*2)
        keyed(o,'rotation_euler',1,(-.218,.068,-.071)[i],.228,i*3)
        m=('manila','docket','ragbone')[i]
        h=(.111,.082,.131)[i]
        v=[]
        for j in range(10):
            t=j/9
            for k in range(5):
                v.append(((k-2)*.018,.002-.004*t+.0067*t*sin(6*t+2*k),-t*h+.01+U(-.0017,.0018)))
        q=mesh('order_note',v,[tuple(reversed(f)) for f in skin(5,10,False,False)],m,parent=o,smooth=True)
        q.modifiers.new('paper_stock','SOLIDIFY').thickness=.00074
        text(('4/11','21','7 lb')[i],(0,-.004,-.019),.026,'stamp',o)
        for j in range(3 if i==1 else 5):
            sliver('docket_line',-.003,-.006,-.032-j*.007,.052,.0017,'carbon',o,U(-.038,.021))
        if i==2: sliver('pencil_cross',-.008,-.009,-.054,.06,.006,'red_lead',o,-.707)
    for i in (20,26,27):
        bottle=bpy.data.objects.get(PREFIX+'stock_'+str(i))
        if not bottle: continue
        h=max(v.co.z for child in bottle.children if child.name.startswith(PREFIX+'returnable') for v in child.data.vertices)
        if i==27:
            lathe('corked',(0,0,h-.012),[(.009,0),(.011,.023),(.011,.034),(.01,.036)],'paling_cork',12,bottle)
        if i==26:
            lathe('capped',(0,0,h-.009),[(.016,0),(.016,.01),(.013,.012)],'oxide',18,bottle)
        for j in range(3):
            lathe('neck_twine',(0,0,h-.028-j*.004),[(.013,0),(.014,.0017),(.013,.003)],'hemp',14,bottle,cap=False)
        pipe('tie_end',[(.013,0,h-.035),(.019,-.003,h-.037),(.024,-.013,h-.071),(.019,-.023,h-.084)],.00134,'hemp',bottle,4)

def dresser():
    for x in (-1.319,1.181):
        for y in (1.456,1.984):
            box('dresser_leg',(x,y,.397),(.081,.072,.794),'oak',.003)
        box('upright',(x,HY,.994),(.074,.076,1.988),'pitch',.0028)
    box('counter',(HX+.025,1.713,.797),(2.692,.753,.074),'silvered',.003)
    box('cupboard',(HX,1.807,.428),(2.357,.545,.664),'teal',.004)
    box('peg_board',base.HOOK_RAIL,(2.55,.067,.094),'pitch',.003)
    for i,x in enumerate(PEGS):
        if i not in MISSING:
            pipe('peg',[(x,HY-.027,HZ),(x,HY-.095,HZ-.016),(x,HY-.124,HZ-.008),(x,HY-.128,HZ+.027)],.006,'iron',n=9)
    for x in (.178,1.243):
        box('shelf_end',(x,1.953,1.25),(.027,.337,.842),'oak',.002)
    for z in SHELVES[1:]:
        box('shelf',(.709,1.954,z-.015),(1.056,.341,.03),'teal',.002)
    for j in range(6):
        box('dark_backing',(-.49+.159*j,2.028,1.11),(.157,.023,.566),'pitch',.001)
    for j,z in enumerate(SHELVES):
        for k,kind in enumerate(STOCK[j]):
            x=.244+.102*k+U(-.006,.006)
            y=U(1.837,1.943)
            if k==9: y=1.936
            if j==2:
                y=(1.873,1.936,1.901,1.838,1.908,1.837,1.949,1.902,1.833,1.932)[k]
                x+=(-.004,.013,.009,.004,.012,-.003,.015,.004,.007,.008)[k]
            supply(kind,x,y,z-.001,j*10+k)
        for k in range(3):
            supply('B' if k==0 else 'J',.271+.35*k+U(-.01,.09),2.04,z-.001,30+j*3+k)
    joinery()
    for i,style in enumerate(TOOLS):
        if style: handtool(PEGS[i],style,i)
    ledgers()
    folded()
    strapknot()

def joinery():
    # Missing hooks have rusty screw holes. The board has a weathered iron spine.
    for x in (-1.319,1.181):
        box('rail_tie',(x,HY-.041,HZ-.064),(.055,.008,.185),'rust',.002)
        for j in range(3): bolt(x,HY-.045,HZ+.006-j*.066,m='zinc')
    for i,x in enumerate(PEGS):
        y=HY-.0335
        lathe('scar',(x,y,HZ),[(.02,-.002),(.019,.0015)],'rust',12,rot=(pi/2,0,0))
        lathe('peg_socket',(x,y,HZ),[(.013,0),(.012,.004)],'black' if i in MISSING else 'iron',14,rot=(pi/2,0,0))
        if i in MISSING:
            for a in (-1,1): pin(x+a*.019,y,HZ+.018*a,r=.0036,m='rust')
    for z in SHELVES:
        for x in (.177,1.243):
            pin(x,1.784,z-.013,r=.004)
        box('stop',(.704,2.116,z+.051),(1.042,.019,.107),'pitch',.002)
        for x in (.248,.548,.916,1.196): pin(x,1.7835,z-.015,r=.0046)
    for i in range(4):
        x=HX-.878+i*.587
        box('inset_panel',(x,1.515,.359),(.563,.04,.433),'teal',.003)
        box('drawer',(x,1.506,.672),(.574,.057,.15),'fir' if i==2 else 'oak',.003)
        box('label_frame',(x,1.475,.697),(.095,.008,.034),'brass',.002)
        box('index',(x,1.469,.697),(.085,.004,.024),'paper',.001)
        pipe('pull',[(x-.056,1.482,.653),(x-.048,1.44,.632),(x,1.431,.629),(x+.048,1.44,.632),(x+.056,1.482,.653)],.007,'brass')
        for side in (-1,1):
            box('panel_stile',(x+side*.243,1.486,.36),(.053,.022,.415),'oak',.002)
            for z in (.22,.498): pin(x+side*.24,1.475,z)
    for x in (-1.225,-.485,.114,.741,1.15): bolt(x,1.336,.798,m='iron')

def label(root,r,z,h,bg,ink,word,n=18):
    # curved paper label, printed bands, raised stock code
    lathe('wrapper',(0,0,z),[(r+.00054,-h/2),(r+.00054,h/2)],bg,n,root,cap=False)
    for dz in (-.41,.407):
        lathe('ink_band',(0,0,z+h*dz),[(r+.00088,-.0015),(r+.00088,.0015)],ink,n,root,cap=False)
    text(word,(0,-r-.001,z),min(.019,h*.34),ink,root,stretch=.82)
    stock_trim(root,r,z,h,bg,ink,word)

def supply(kind,x,y,z,i):
    root=obj('stock_'+str(i),None,(x,y,z),rot=(0,0,U(-.69,.68)))
    r=U(.032,.042)
    n=18
    if i==27: root.rotation_euler.z=2.892
    ink=D.choice(('red','teal','black'))
    if kind=='B':
        r*=.908
        h=U(.201,.277)
        glass=D.choice(('amber','glass','glass'))
        lathe('returnable',(0,0,0),[(r*.796,0),(r,.005),(r,.017),(r,.53*h),(r*.961,.592*h),(r*.832,.63*h),
               (.016,.733*h),(.013,.78*h),(.012,h-.018),(.014,h-.016),(.014,h-.012),(.012,h-.01),(.015,h-.009),
               (.015,h-.002),(.013,h),(.01,h),(.009,h-.027),(.011,.76*h)],glass,n,root)
        if i%3!=1:
            label(root,r,h*.335,h*.26,'paper',ink,D.choice(('ALE','PORT','XX','MALT')))
    elif kind=='J':
        h=U(.114,.181)
        lathe('kilner',(0,0,0),[(r*.89,0),(r,.007),(r,.018),(r,h-.031),(r*.927,h-.021),(r*.84,h-.019),
              (r*.84,h-.011),(r*.919,h-.008),(r*.9,h)],D.choice(('glass','glass','amber')),n,root)
        lathe('pickle',(0,0,.004),[(r*.879,.002),(r*.886,h*U(.41,.72))],D.choice(('ochre','paper','red','gum')),12,root)
        lathe('gasket',(0,0,h-.006),[(r*.91,0),(r*.94,.0045)],'red',n,root)
        lathe('jar_lid',(0,0,h-.002),[(r*.95,0),(r*.92,.009),(r*.831,.014),(r*.694,.014),(r*.68,.01)],D.choice(('zinc','chalk','glass')),n,root)
        if i%2:
            label(root,r,h*.45,h*.374,'paper',ink,D.choice(('BRINE','DILL','SALT','NOV')))
        preserve(root,r,h,i)
        pipe('bail',[(-r*.93,-.003,h-.015),(-r*.935,-.008,h+.005),(-r*.754,-.01,h+.017),
                     (0,0,h+.016),(r*.754,-.01,h+.017),(r*.94,-.01,h+.005),(r*.939,0,h-.027)],.00155,'zinc',root,n=5)
    elif kind=='T':
        h=U(.092,.191)
        tin=D.choice(('red','ochre','zinc','teal','zinc','whitewash'))
        lathe('tin',(0,0,0),[(r+.002,0),(r+.002,.003),(r,.005),(r,h-.005),(r+.002,h-.003),(r+.002,h),(r-.001,h),(r-.002,h-.002)],'zinc',n,root)
        if i%4!=1:
            label(root,r,h*.51,h*.82,tin,'chalk' if tin in ('teal','red') else 'black',D.choice(('SODA','FINE','1 LB','OIL','SOAP','TEA')))
        else:
            for j in (-1,0,1):
                lathe('rib',(0,0,h*.53+j*.016),[(r,-.004),(r+.0013,0),(r,.003)],'iron',n,root,cap=False)
        if i%3==0:
            lathe('cap',(0,0,h-.003),[(r*.63,0),(r*.634,.006),(r*.566,.009)],'brass',n,root)
    else:
        h=U(.09,.182)
        box('carton',(0,0,h/2),(.071,.078,h),'paper',.002,root)
        for zz in (.022,h-.018):
            box('carton_band',(0,0,zz),(.072,.079,.007),ink,.00043,root)
        text('SALT',(0,-.0393,h*.58),.021,ink,root)
        text('8 oz',(0,-.0393,h*.39),.013,ink,root)
    return root

def stock_trim(root,r,z,h,bg,ink,word):
    # Gold pinstripes on the wrappers. Text arcs crowd in toward each
    # end, so only the short product name takes the middle of the cylinder.
    for dz in (-.343,.341):
        lathe('neck_ridge',(0,0,z+h*dz),[(r+.00104,-.00057),(r+.00104,.00057)],ink,18,root,cap=False)
    if h>.045:
        side='brass' if ink=='black' else ink
        for k in range(3):
            a=-pi*.5+(k-1)*.256
            box('letter_mark',((r+.0011)*cos(a),(r+.0011)*sin(a),z-h*.223),(.0068,.00065,.00118),ink,0,root,(0,0,a+pi/2))
        mid=z+h*.204
        for k in (-1,0,1):
            box('letter_mark',(k*.008,-r-.001,mid),(.004,.001,.004),side,0,root,(0,.785,0))

def preserve(root,r,h,i):
    for j in (0,1,2):
        off=.015+j*.0037
        lathe('kilner_ridge',(0,0,off),[(r,.0001),(r+.00084,.0015),(r,.0027)],'glass',18,root,cap=False)
    if i%3!=1:
        pts=[(r*.92*cos(a*tau/24),r*.92*sin(a*tau/24),h-.017+.001*cos(a*tau/12)) for a in range(25)]
        pipe('wire_closure',pts,.00173,'stainless',root,n=5)
        pipe('jar_clasp',[(-.013,-r*.92,h-.016),(-.011,-r-.005,h-.02),(-.008,-r-.004,h-.042),
                          (.007,-r-.004,h-.042),(.011,-r-.005,h-.02),(.013,-r*.92,h-.016)],.00146,'stainless',root,n=6)
        pipe('clasp',[(0,-r-.006,h-.029),(0,-r-.009,h-.014),(0,-r+.001,h+.008)],
             .0027,'iron',root,n=6)
    if i%3==2:
        for k in range(12):
            a=tau*k/12
            q=.74*r
            ball('knobble',(q*sin(a),q*cos(a),h+.012),(.0026,.0026,.0021),'glass',root,n=6,h=3)

def shelf_extras():
    # Small can of stubs perched on the top shelf.
    for parent in (bpy.data.objects[PREFIX+'stock_21'],):
        top=next(o for o in parent.children if o.name.startswith(PREFIX+'tin'))
        height=max(v.co.z for v in top.data.vertices)
        p=obj('emergency_tin',None,(.007,.004,height-.001),parent,(0,0,-.487))
        r=.033
        lathe('tin',(0,0,0),[(r,0),(r+.001,.004),(r,.01),(r,.065),(r+.001,.066),(r+.001,.071),
                              (r-.002,.071),(r-.002,.013)],'stainless',18,p)
        label(p,r,.034,.054,'teal','chalk','8 oz')
        for j in range(5):
            h=U(.058,.119)
            x,y=U(-.015,.015),U(-.013,.014)
            a=D.choice(('ochre','red','pine','wax'))
            lathe('stub',(x,y,.019),[(.004,0),(.004,h)],a,6,p,(U(-.18,.18),U(-.14,.14),U(0,.32)),smooth=False)
    # Expired box labels and weight stamps on the shelf lips.
    for j in (1,2):
        z=SHELVES[j]-.016
        for k in range(15):
            x=U(.244,1.118)
            sliver('box_wear',x,1.78333,z+U(-.009,.009),U(.005,.062),U(.001,.006),D.choice(('sap','paling','old_paint')),tilt=U(-.085,.085))
        for i in range(2):
            x=U(.273,.501) if i==0 else U(.785,1.09)
            box('shelf_label',(x,1.783,z),(.065,.001,.021),'paper',.00036,rot=(0,U(-.061,.04),0))
            text(('3/4','10 oz','2 LB','04')[i+2*(j-1)],(x,1.7822,z),.014,'lampblack')
    # The old peg bar has been lashed up twice
    for x in (-.413,.571,1.044):
        y=HY-.035
        knot(x,y,HZ,.009,a=.26 if i!=1 else -.08)
        for k in (-1,1):
            sliver('peg_chip',x+U(-.009,.032),y-.00026,HZ+k*U(.006,.037),.075,.0037,'larch',tilt=U(-.093,.088))
    for i,x in enumerate((-.815,.65)):
        for j in range(4):
            a=x+U(-.07,-.059)-j*.005
            pipe('lash',[(a,HY-.041,HZ-.041),(a+.001,HY-.04,HZ+.041),(a+.006,HY-.03,HZ+.051),
                  (a+.009,HY+.038,HZ+.051),(a+.007,HY+.04,HZ-.047),(a+.003,HY+.034,HZ-.053),
                  (a-.005,HY-.035,HZ-.051),(a,HY-.041,HZ-.041)],.00261,'hemp' if i else 'rope',n=6)

def tool_trim(root,kind,z,h,i):
    # Tang rivets, hand-polished ferrules, dark grime at the junction.
    for s in (.021,h*.7):
        lathe('screw',(0,-.012,z+s),[(.0037,0),(.0037,.0035)],'brass',10,root,(pi/2,0,0))
    for u in (.012,h-.016):
        lathe('tool_band',(0,0,z+u),[(.0152,-.0013),(.0153,.001)],'iron',14,root,cap=False)
    if kind=='cleaver':
        # Hollow-ground bevel and a patched neck
        v=[(.069,-.0032,z-.155),(.0615,-.0031,z),(.052,-.00347,z),(.058,-.0036,z-.158)]
        mesh('sharpened',v,[(0,1,2,3)],'stainless',parent=root)
        for dz in (.019,.038): pin(.003,-.003,z-dz,root,.0027,'brass')
        for j in range(7):
            sliver('edge_nick',.059,-.00379,z-.054-.012*j,.012,.0014,'zinc',root,-.129)
    elif kind=='scraper':
        pipe('chisel_edge',[(-.045,-.003,z-.098),(.045,-.003,z-.091)],.0022,'stainless',root,n=5)
    elif kind=='gaff':
        lathe('gaff_tip',(.077,0,z-.16),[(.006,0),(.00036,.044)],'stainless',8,root,(0,-.195,0))
    elif kind=='scoop':
        # Pierced skimmer
        for row,n in ((.012,5),(.024,10),(.036,15)):
            for j in range(n):
                a=tau*j/n
                x=row*cos(a)
                y=row*sin(a)
                d=.044-.03*(row/.05)**1.88
                lathe('pinhole',(x,-.018+d-.154*y,z-.144+.988*y-.158*d),
                      [(.0026,0),(.0028,.002)],'black',7,root,(pi*.45,0,0))
    for j in range(5):
        u=.026+j*.005
        sliver('wear',.001,-.014,z+u,.019,.0015,'kern',root,U(-.18,.15))

def keyring():
    # Spare locker keys on a split ring looped over one of the hanging pegs
    x,y,z=PEGS[10],HY-.115,HZ-.013
    root=obj('locker_keys',None,(x,y,z),rot=(0,0,.21))
    keyed(root,'rotation_euler',1,.326,.141,3)
    keyed(root,'rotation_euler',2,.18,.53,5)
    def ring(r,p,mt,o):
        xx,yy,zz=p
        pipe('split_ring',[(xx+r*cos(tau*i/22),yy,zz+r*sin(tau*i/22)) for i in range(23)],.00188,mt,o,n=6)
    ring(.03,(0,0,-.024),'stainless',root)
    for j in range(3):
        mt=('brass','zinc','brass')[j]
        f=obj('key',None,((j-1)*.012,-.011-j*.003,-.058),root,(.06+j*.115,(j-1)*.44-.19,.22*j))
        ring(.012,(0,.01,0),mt,f)
        box('key_shaft',(0,.01,-.044),(.007,.005,.069),mt,.0018,f)
        for i in (0,1,2):
            box('key_tooth',(.005,.01,-.057-i*.008),(.014 if (i+j)%2==0 else .009,.005,.005),mt,.001,f)

def ledgers():
    z=SHELVES[0]-.001
    for i,h in enumerate((.033,.044,.026,.035)):
        x=(.504,.52,.472,.563)[i]
        c=D.choice(('pitch','red','teal','gum'))
        root=obj('daybook',None,(x,1.528+U(-.042,.032),z),rot=(0,0,U(-.202,.195)))
        box('paper_block',(0,0,h/2),(.271,.188,h-.005),'paper',.0015,root)
        for dz in (.0018,h-.0017):
            box('boards',(0,0,dz),(.28,.196,.0036),c,.0014,root)
        box('spine',(0,-.093,h*.5),(.28,.021,h),c,.009,root,seg=3)
        for dx in (-.118,-.1,.093,.109):
            box('rib',(dx,-.095,h*.5),(.005,.02,h*.938),'brass',.0019,root)
        text(str(1973+i),(0,-.104,h*.5),.019,'paper',root)
        z+=h
    pipe('pencil',[(.473,1.446,z+.004),(.621,1.518,z+.004)],.004,'ochre',n=6,smooth=False)
    pipe('point',[(.621,1.518,z+.004),(.632,1.524,z+.004)],.0024,'pitch',n=6)

def folded():
    z=.834
    for i,c in enumerate(('duck','teal','chalk')):
        x=.941+U(-.036,.06)
        o=obj('linen',None,(x,1.55+U(-.046,.034),z),rot=(0,0,U(-.19,.16)))
        for j in range(3):
            box('fold',(U(-.005,.006),U(-.005,.005),.008+.015*j),(.287+U(-.021,.012),.205,.018),c,.008,o,seg=3)
        for dx in (-.11,-.098):
            pipe('edging',[(dx,.093,.048),(dx,-.098,.048),(dx,-.106,.042),(dx,-.105,.011)],.002,'red' if i!=1 else 'paper',o,n=5)
        z+=.047

def strapknot():
    x=PEGS[5]
    pts=[]
    for j in range(41):
        a=j*tau/20
        pts.append((x-.054+.016*sin(a*1.5),1.641+.014*sin(a),1.873+.015*cos(a)))
    pipe('strap_knot',pts,.0065,'oilskin',n=7)

def handtool(x,kind,i):
    root=obj('hanging_'+kind,None,(x,HY-.102,HZ-.01))
    tilt={'steel':-.124,'scraper':.151,'scoop':.104,'opener':-.062,'gaff':-.051,'cleaver':-.127}
    keyed(root,'rotation_euler',1,U(-.11,.062)+tilt.get(kind,0),.082+.017*(i%3),i%6)
    keyed(root,'rotation_euler',2,.32*cos(i*1.86),-.278*cos(i*2.17),i%5+2)
    # tied loops hang just in front of the shelf
    pipe('loop',[(-.009,0,-.063),(-.018,0,-.029),(-.007,0,-.001),(0,0,.004),(.009,0,0),
                 (.023,0,-.029),(.009,0,-.063)],.0028,'hemp' if i%2 else 'iron',root,n=6)
    h=U(.113,.151)
    handle=D.choice(('oak','pine','red','pitch','rubber'))
    lathe('haft',(0,0,-h-.05),[(.01,0),(.013,.006),(.012,.017),(.014,h*.45),(.016,h-.018),(.015,h-.005),(.01,h)],handle,12,root)
    for dz in (.006,h-.02):
        lathe('ferrule',(0,0,-h-.05+dz),[(.015,0),(.015,.011)],'brass',12,root)
    z=-h-.048
    tool_trim(root,kind,z,h,i)
    if kind=='steel':
        box('guard',(0,0,z),(.066,.025,.01),'zinc',.004,root)
        lathe('steel',(0,0,z),[(.002,-.241),(.006,-.217),(.007,0)],'zinc',10,root)
    if kind=='gaff':
        pipe('hook',[(0,0,z),(0,0,z-.178),(.012,0,z-.214),(.039,0,z-.227),(.063,0,z-.217),(.079,0,z-.185),(.077,0,z-.157)],.006,'iron',root,n=8)
    if kind=='brush':
        box('scrub_back',(0,0,z-.051),(.062,.025,.11),'pine',.007,root,seg=2)
        for j in range(9):
            for k in range(5):
                a,b=(k-2)*.011,z-.012-j*.01
                pipe('bristle',[(a,-.011,b),(a*1.25,U(-.055,-.044),b+U(-.005,.005))],.005,'hemp',root,n=5)
    if kind=='scoop':
        pipe('neck',[(0,0,z),(0,-.011,z-.092)],.006,'iron',root)
        lathe('ladle',(0,-.014,z-.145),[(.014,-.047),(.036,-.033),(.049,-.017),(.054,0),(.052,.002),(.048,-.007),(.032,-.031),(.014,-.044)],'zinc',19,root,(pi*.45,0,0))
    if kind in ('scraper','cleaver','opener'):
        w=.032 if kind=='opener' else .091
        h=.163 if kind=='cleaver' else .099
        a=.018 if kind=='scraper' else w*.84
        dx=.024 if kind=='cleaver' else 0
        v=[(s,y,q) for y in (-.003,.003) for s,q in ((-w/2+dx,z-h),(w/2+dx,z-h+.007),(dx+a/2, z+.003),(dx-a/2,z+.003))]
        f=[(0,1,2,3),(7,6,5,4)]+[(i,4+i,4+(i+1)%4,(i+1)%4) for i in range(4)]
        mesh(kind,v,f,'stainless' if kind in ('cleaver','opener') else 'zinc',parent=root,be=.001)
        if kind=='cleaver':
            lathe('hole',(-.009,-.0033,z-h+.016),[(.005,0),(.005,.001)],'black',10,root,(pi/2,0,0))
        else:
            for dz in (.019,.048): pin(0,-.003,z-dz,root,.003)

# Evidence of the early shift on the back counter
def radio():
    x,y,z=-.782,1.417,SHELVES[0]
    o=obj('portable',None,(x,y,z),rot=(0,0,.191))
    for a in (-1,1):
        for b in (-1,1):
            box('pad',(a*.104,b*.031,.006),(.039,.02,.014),'rubber',.004,o,seg=2)
    box('leather_case',(0,0,.104),(.302,.109,.191),'oxblood',.017,o,seg=4)
    box('brass_piping',(0,-.042,.105),(.294,.029,.183),'brass',.012,o,seg=3)
    box('bakelite',(0,-.049,.105),(.286,.023,.176),'buttermilk',.01,o,seg=3)
    box('cloth_inset',(-.033,-.061,.083),(.202,.003,.11),'pitch',.0012,o)
    box('tuner',(0,-.062,.16),(.262,.009,.041),'ebony',.003,o,seg=2)
    for i in range(31):
        xx=-.128+i*.00608
        box('radio_mesh',(xx,-.063,.082),(.002,.002,.106),'hemp',.00053,o)
    for i in range(22):
        zz=.032+.00481*i
        box('radio_slot',(-.032,-.064,zz),(.2,.003,.0023),'buttermilk',.001,o)
    for i in range(4):
        box('fluting',(-.121+i*.059,-.0655,.082),(.0016,.002,.108),'brass',.0005,o)
    for dz in (-.007,.008):
        box('tuner_line',(0,-.067,.16+dz),(.244,.001,.0013),'wax',.00036,o)
    for i in range(65):
        xx=-.117+i*.00363
        box('scale_tick',(xx,-.0674,.165),(.0008,.0005,.009 if i%5==0 else .004),
            'paper' if i%10 else 'ochre',0,o)
    for i,t in enumerate(('54','65','85','100','125','160')):
        text(t,(-.109+i*.044,-.068,.148),.0086,'paper',o)
    box('indicator',(-.04,-.0685,.161),(.0027,.0012,.033),'oxide',.00025,o)
    for zz in (.056,.11):
        lathe('knob',(.106,-.06,zz),[(.023,0),(.023,.004),(.019,.006),(.019,.02),(.017,.022)],
              'ebony',20,o,(pi/2,0,0))
        lathe('dial_cap',(.106,-.082,zz),[(.013,0),(.011,.0013)],'brass',18,o,(pi/2,0,0))
        pipe('knob_notch',[(.106,-.084,zz),(.099,-.084,zz+.014)],.0014,'chalk',o,n=6)
        for k in range(15):
            a=k*tau/15
            lathe('fluting',(.106+.0186*cos(a),-.068,zz+.0186*sin(a)),[(.00155,0),(.00155,.012)],'rim',6,o,(pi/2,0,0))
    for i in range(5):
        box('selector',(-.029+i*.022,-.013,.201),(.017,.032,.009 if i==1 else .014),
            'oxide' if i==4 else 'buttermilk',.002,o)
    # Stitched sprung handle leaned away from the dial
    curve=[(-.15,0,.157),(-.156,.007,.194),(-.151,.015,.23),(-.134,.02,.255),(-.108,.027,.267),
           (0,.028,.273),(.108,.027,.266),(.134,.02,.253),(.15,.015,.227),(.157,.007,.192),(.15,0,.157)]
    vs=[(a,b+dy,c) for a,b,c in curve for dy in (-.011,.011)]
    grip=mesh('handle',vs,skin(2,len(curve),False,False),'oxblood',parent=o,smooth=True)
    grip.modifiers.new('skin','SOLIDIFY').thickness=.004
    for side in (-1,1):
        pipe('piping',[(a,b+.011*side,c) for a,b,c in curve],.0016,'rope',o)
        lathe('rivet',(side*.15,0,.157),[(.01,-.003),(.011,.004),(.009,.009)],'brass',14,o,(0,pi/2*side,0))
    p=Vector((-.091,.026,.197))
    d=Vector((.194,.036,.352))
    for j in range(3):
        pipe('aerial',[p+d*j/3,p+d*(j+1)/3],.0036-j*.00084,'stainless',o,n=8)
        pipe('collar',[p+d*j/3,p+d*(j+.071)/3],.0044-j*.00087,'iron',o,n=8)
    ball('aerial_tip',p+d,(.005,.005,.007),'ebony',o)
    for a in (-1,1):
        for b in (-1,1): pin(a*.136,-.061,.105+b*.072,o,r=.0027,m='brass')
    for i in range(9):
        sliver('paint_scuff',U(-.124,.123),-.06081,.023,U(.005,.023),.002,'kern',o,U(-.13,.13))

def bill_spike():
    # Punched receipts on the spike beside the books
    z=SHELVES[0]
    root=obj('sales_slips',None,(.274,1.449,z),rot=(0,0,.127))
    lathe('cast_foot',(0,0,0),[(.046,0),(.047,.006),(.044,.013),(.029,.019),(.015,.023)],'iron',26,root)
    lathe('spike',(0,0,.02),[(.004,0),(.0024,.072),(.0022,.166),(.0004,.18)],'brass',9,root)
    for i in range(10):
        h=.024+i*.0034
        o=obj('docket',None,(U(.004,.021),U(-.026,-.012),h),root,(0,U(-.081,.066),U(-.45,.47)))
        box('carbon',(0,0,0),(.094,.113,.0012),'paper' if i%4 else 'buttermilk',.00042,o)
        if i==9:
            for j in range(7):
                box('receipt_line',(0,-.047+.009*j,.00077),(.085,.00073,.00021),'teal',0,o)
            for j in range(4):
                box('receipt_line',(.008+j*.01,-.014,.00082),(.00074,.075,.00022),'red',0,o)

def butcher_roll():
    # Brown parcel roll with a rip leading down over the feed edge
    root=obj('paper_roll',None,(-1.214,1.456,.835),rot=(0,0,-.166))
    for s in (-1,1):
        box('roll_end',(.172*s,0,.067),(.017,.114,.139),'silvered',.006,root,seg=2)
        lathe('capstan',(.179*s,0,.081),[(.024,0),(.022,.013)],'iron',15,root,(0,s*pi/2,0))
    lathe('kraft',(0,0,.081),[(.056,-.16),(.061,-.159),(.061,.156),(.058,.159)],'paper',28,root,(0,pi/2,0))
    pipe('roll_spindle',[(-.196,0,.081),(.196,0,.081)],.014,'pine',root)
    box('guillotine',(0,-.062,.048),(.356,.01,.018),'stainless',.002,root)
    v=[]
    for j in range(6):
        for i in range(25):
            t=j/5
            v.append((i*.0123-.146,-.055-.075*t+.016*cos(i*.8)*t*t,.082-.084*t+U(-.006,.006)*t))
    paper=mesh('ragged_end',v,skin(25,6,False,False),'paper',parent=root,smooth=True)
    paper.modifiers.new('thickness','SOLIDIFY').thickness=.001

def dispenser():
    # The twine lies where it was cut. A stamp and a partly-open inkpad.
    x,y,z=-.261,1.411,.834
    o=obj('twine',None,(x,y,z))
    lathe('core',(0,0,0),[(.034,0),(.034,.116),(.028,.116),(.028,.014)],'pitch',18,o)
    for j in range(23):
        a=j*2.32
        r=.044+.009*sin(pi*j/23)
        pts=[]
        for k in range(27):
            t=a+tau*k/26
            pts.append((r*cos(t),r*sin(t),.009+.004*j+.007*sin(t*2+a)))
        pipe('thread_wrap',pts,.00347,'rope' if j%6==1 else 'hemp',o,n=5)
    pipe('loose_end',[(.052,-.016,.046),(.064,-.035,.027),(.055,-.056,.005),
         (.027,-.074,.003),(-.018,-.069,.003),(-.083,-.056,.002),(-.093,-.047,.002)],.0018,'hemp',o)
    stamp=obj('date_stamp',None,(-.351,1.395,.834),rot=(0,0,.29))
    box('date',(0,0,.01),(.083,.035,.02),'ebony',.003,stamp)
    box('stamp_body',(0,0,.025),(.079,.034,.012),'oak',.002,stamp)
    lathe('stamp_handle',(0,0,.026),[(.014,0),(.023,.012),(.012,.033),(.017,.049),(.02,.069),(.018,.079),(.012,.084)],'oxblood',15,stamp)
    box('ink_pad',(-.465,1.421,.846),(.105,.074,.026),'iron',.005,rot=(0,0,-.23))
    box('pad_lid',(-.477,1.435,.861),(.105,.079,.008),'ebony',.003,rot=(0,0,-.377))

def seller():
    mat('buttermilk',(.602,.506,.348),.355,0,.28)
    mat('ebony',(.031,.028,.021),.389,0,.18)
    mat('oxblood',(.21,.039,.019),.459,0,.11)
    patina('oxblood',(.261,.046,.038),26,.00082,(.094,.026,.014),(.287,.051,.026))
    radio()
    bill_spike()
    butcher_roll()
    dispenser()

# Analytical drape in pattern space. Four additive keys: broad lift, two phases
# of a travelling ripple and recoil. All trim follows the same deformation.
def windkeys(o,poses,keys):
    o.shape_key_add(name='Basis')
    sk=o.data.shape_keys
    sk.name=PREFIX+o.name[6:]+'_drape'
    for (name,positions),samples in zip(poses.items(),keys):
        k=o.shape_key_add(name=name)
        k.slider_min=-1
        k.slider_max=1.3
        for vert,v in zip(k.data,positions): vert.co=v
        for t,a in samples:
            k.value=a
            k.keyframe_insert('value',frame=t)
    sk.animation_data.action.name=PREFIX+o.name[6:]+'_cloth_motion'

def cloth_keys(primary):
    times=list(range(-3,126,4))
    phase=0 if primary else 1.77
    def power(t):
        return .27+.71*exp(-((t-base.GUSTS[0])/10)**2)+.61*exp(-((t-base.GUSTS[1])/9)**2)
    return [[(t+(0 if primary else 4),g) for t,g in WAVE],
        [(t,power(t)*sin(.235*t+phase+.27*sin(t*.13))) for t in times],
        [(t,power(t)*cos(.235*t+phase+.27*sin(t*.13))) for t in times],
        [(t,.68*sin(.278*t+phase)*power(t-5)+.22*cos(.371*t+phase)) for t in times]]

def apron(x,length,m):
    isgreen=(m=='oilskin')
    phase=0 if isgreen else .915
    z0=HZ-.127
    def point(u,t,dy=0,g=0,l=0,r=0,b=0):
        # Bib to skirt transition, biased with the cut of the cloth.
        w=(.128+.148*min(1,(t/.285)**2.36)-.029*t+.012*sin(8*t))*(1 if isgreen else .905)
        # Limit the hem curvature outside the cut edge for the loose ties.
        eu=max(-1,min(1,u))
        gather=exp(-((t-.292)/.09)**2)
        theta=7.93*u+1.04*sin(3*t+phase)+1.17*t+.46*sin(u*4.7+4*t)
        phi=theta*1.72+1.14*cos(t*5+phase)
        # a few large soft rolls; pinched folds at the tied waist
        f=.037*sin(theta)+.012*cos(phi)+.027*sin(3.9*u-4.77*t+phase)
        f+=.009*sin(23*u+t*11+phase)*(.42+.74*exp(-t*6))
        f+=.009*sin(41*t+5*u+phase)*gather
        f+=.005*sin(68*t+19*u+phase)*exp(-((t-.3)/.083)**2)*eu**4
        # Compression creases radiating from the loaded left strap and the
        # waist; two longer fold memories where the garment was once rolled.
        f+=.008*sin(55*t+8*u+.846*cos(4*u))*exp(-((t-.161+.068*u)/.086)**2)
        f+=.008*sin(42*t+13*u+.39*cos(7*u))*exp(-((t-.354-.112*u)/.084)**2)
        f+=.0065*sin(51*t+7*u+1.9*sin(3*u))*exp(-((t-.635-.154*u)/.086)**2)
        f+=.005*sin(55*t-9*u+1.5*sin(4*u))*exp(-((t-.885+.128*u)/.072)**2)
        f+=.003*sin(36*t+13*u)*sin(46*u+t*6)*(.36+.62*eu**4)
        a=.042*sin(t*3.24+phase)*t-.017*t+.011*u*sin(9*t+phase)
        dz=(.019*sin(theta+.94)+.023*u-.015*cos(3*u+t*3))*t+.011*u
        dz+=.024*t*abs(eu)**8-.005*(1-eu*eu)
        t2=t*t
        gust=g*(1. if isgreen else .6)
        roll=l*sin(10*t+3.6*u+phase)+r*cos(10*t+3.6*u+phase)
        # Secondary travelling compression. The shoulder stays pinned.
        flutter=t*(1-t)*(.041*l*sin(18*t+5*u)+.046*r*cos(17*t+5*u))
        f+=flutter+.013*t*sin(12*u+14*t+phase)*gather+.0045*t*sin(21*u+39*t+phase)
        dx=-.105*t*gust*(1-.104*u)+t*.015*roll+.011*b*t2*u
        ay=t*(.042*gust+.042*roll+.025*sin(theta+4*t)*gust+.022*b*u*t)
        az=.006*t*(1-abs(u))*sin(9*u+phase)*l+.008*t*gust+.024*(.5-u*.49)*t2*gust+.012*roll*t2
        return (x+w*u+a+dx,1.56+f+dy+ay,z0-length*t+dz+az)
    samples=cloth_keys(isgreen)
    def panel(name,params,faces,mat_id,thickness=0):
        def shape(g,l,r,b):
            return [point(u,t,dy,g,l,r,b) for u,t,dy in params]
        o=mesh(name,shape(0,0,0,0),faces,mat_id,smooth=True)
        if thickness: o.modifiers.new('turned_edge','SOLIDIFY').thickness=thickness
        windkeys(o,{'wind':shape(1,0,0,0),'roll_a':shape(0,1,0,0),
                    'roll_b':shape(0,0,1,0),'flutter':shape(0,0,0,1)},samples)
        return o
    def grid(name,uv,n,h,mat_id,thick=0):
        params=[uv(i/(n-1),j/(h-1)) for j in range(h) for i in range(n)]
        return panel(name,params,[tuple(reversed(f)) for f in skin(n,h,False,False)],mat_id,thick)
    trim='binding' if isgreen else 'canvas'
    thread='wax' if isgreen else 'rope'
    grid('bib_'+m,lambda u,t:(u*2-1,t,0),55 if isgreen else 43,57 if isgreen else 46,m,.0017)
    # Bound edges with contrasting rows of broken topstitch
    seams=[]
    for s in (-1,1):
        grid('side_binding',lambda u,t:((.949+.051*u)*s,t,-.0026-.002*sin(u*pi)),3,57,trim,.001)
        seams.append((lambda a,s=s: (s*.958,a,-.0059),127))
    for start,end in ((0,.023),(.979,1),(.272,.297)):
        grid('bias',lambda u,t:(u*2-1,start+t*(end-start),-.0036-.0027*sin(t*pi)),55,4,trim,.001)
        for tt in (start+.004,end-.004):
            seams.append((lambda a,k=tt:(a*1.98-.99,k,-.0066),58 if tt>.25 else 37))
    def pocket(u,t):
        return (-.575+1.034*u,.403+.245*t+.017*u+.022*sin(pi*u),-.0092-.023*sin(pi*u)*(.84-t*.84))
    if isgreen:
        grid('patch_pocket',pocket,28,17,'pocket',.0018)
        grid('welt',lambda u,t:(pocket(u,t*.066)[0],pocket(u,t*.066)[1],pocket(u,t*.066)[2]-.003),32,4,trim,.0012)
        for t in (.045,.958):
            def top(a,b=t):
                u,v,d=pocket(a,b)
                return u,v,d-.006
            seams.append((top,42))
        for a in (.036,.964):
            def side(t,k=a):
                u,v,d=pocket(k,t)
                return u,v,d-.005
            seams.append((side,28))
        # Faded rectangular mend sewn at a skew near the bottom corner
        def mend(u,t): return (.416+.414*u-.034*t,.789+.096*t+.012*u,-.004)
        grid('canvas_mend',mend,16,8,'mended',.001)
        for t in (.06,.94):
            seams.append((lambda a,b=t:(*mend(a,b)[:2],-.0063),15))
        grid('ticket_in_pocket',lambda u,t:(.03+u*.273-.136*t,.352+.073*t+.011*u,-.015),9,5,'paper',.0009)
        for j in range(3):
            grid('ink_line',lambda u,t:(.053+u*.182-.023*j,.36+.011*j+.002*t+.007*u,-.0165),7,2,'pitch')
        # Short grease pencil with a lead core and a torn brass ferrule.
        # The pocket edge covers the base. Every strip shares the cloth keys.
        for j,(a,b,rad,mt) in enumerate(((.331,.36,.019,'mustard'),(.36,.418,.019,'pencil_paint'),
                         (.418,.439,.019,'mustard'),(.327,.334,.02,'brass'),(.316,.327,.017,'wine'))):
            def pencil(u,t):
                theta=2*pi*u
                v=a+(b-a)*t
                return (-.326+.71*(v-.344)+rad*cos(theta),v,-.018-.0053*sin(theta))
            grid('grease_pencil',pencil,9,5,mt)
        # Turned patch and a row of heavy cross-stitches on the working side.
        def square(u,t): return (-.907+.231*u+.031*t,.493+.117*t-.014*u,-.0043)
        grid('repairs',square,12,10,'mended',.0013)
        for j in range(8):
            def cross(u,t):
                a,v,d=square(.028+u*.199,j*.119+t*.029+.053*u)
                return (a,v,-.0081)
            grid('hand_stitch',cross,3,2,'rope_yarn')
        for s in (-1,1):
            seams.append((lambda a,s=s:(*square(a,.935 if s==1 else .059)[:2],-.007),16))
        # A pale salt line along the loaded hem, and thumb marks below the bib.
        for mt,origin,height in (('salt_line',.961,.026),('soaking',.333,.021)):
            def bloom(u,t):
                y=origin-.009*sin(u*23.817)-.01*sin(u*129.8)
                return (u*1.84-.92,y-min(.98,t)*height,-.0036)
            grid('bloom',bloom,73,3,mt)
        # A tiny brass safety pin spans the pocket return.
        for j in range(2):
            def fastener(u,t):
                return (-.517+.235*u,.466+.017*u+.003*t+j*.013,-.022-.011*u)
            grid('safety_pin',fastener,10,2,'brass')
        grid('pin_loop',lambda u,t:(-.516+.024*cos(tau*u),.474+.008*sin(tau*u)+.002*t,-.023),15,2,'brass')
        grid('pin_head',lambda u,t:(-.325+.048*u,.478+.019*t,-.035),5,4,'brass',.0014)
    vs,fs=[],[]
    for fn,n in seams:
        for i in range(n):
            u0,t0,y0=fn((i+.09)/n)
            u1,t1,y1=fn((i+.746)/n)
            du,dt=(.0043,0) if abs(u1-u0)<abs(t1-t0) else (0,.00091)
            j=len(vs)
            vs.extend([(u0-du,t0-dt,y0),(u0+du,t0+dt,y0),(u1+du,t1+dt,y1),(u1-du,t1-dt,y1)])
            fs.append((j,j+1,j+2,j+3))
    panel('double_stitch',vs,fs,thread)
    # Shoulder tape is pinned to the rounded end of the hook and to each corner.
    for s in (-1,1):
        u=.853*s
        anchor=Vector(point(u,.018,-.005))
        peg=Vector((x,HY-.115,HZ-.009))
        offset=Vector((s*.008,.001,.009))
        vs=[]
        for j in range(15):
            a=j/14
            q=anchor.lerp(peg,a)+Vector((s*.014*sin(a*pi),-.018*sin(a*pi),-.023*sin(a*pi)))
            q+=Vector((.005*sin(8*a)*sin(pi*a),0,0))
            for side in (-1,1): vs.append(q+side*offset)
        tape=mesh('neck_loop',vs,skin(2,15,False,False),trim,smooth=True)
        tape.modifiers.new('back','SOLIDIFY').thickness=.002
        lathe('grommet',anchor,[(.01,-.003),(.012,0),(.011,.003),(.006,.004),(.005,.001)],'brass',16,rot=(pi/2,0,0))
        ball('grommet_hole',anchor,(.006,.002,.006),'pitch')
        # The waist ties hang from the bias tape. Momentum carries the loops
        # beyond the apron, with the loose tips slightly behind the broad roll.
        def ribbon(g,l,r,b):
            root=Vector(point(s*.96,.281,-.007,g,l,r,b))
            n=38
            vs=[]
            for i in range(n):
                t=i/(n-1)
                a=5.31*t+phase+s*.796
                swing=.035*t*(l*sin(a)+r*cos(a))
                bow=.045*(1-exp(-13*t))+.016*sin(6*t+phase)*t
                x1=bow*s-.092*g*t+.016*t*b+swing
                y1=-.016*sin(pi*t*2)+.014*t*s+.052*t*g+.024*t*(l*cos(a)-r*sin(a))
                z1=-t*(.377 if s==1 else .47)+.014*sin(pi*t)+.022*t*t*g
                theta=.32*s+t*(4.2*s+phase)+.48*sin(9*t)+t*(.66*r+.37*g)
                for k in (-1,0,1):
                    dx=k*.012*cos(theta)
                    dy=k*.012*sin(theta)+.0017*k*k
                    vs.append(root+Vector((x1+dx,y1+dy,z1+s*dx*.122)))
            return vs
        tie=mesh('unfastened_tie',ribbon(0,0,0,0),skin(3,38,False,False),trim,smooth=True)
        tie.modifiers.new('lining','SOLIDIFY').thickness=.0016
        windkeys(tie,{'heave':ribbon(1,0,0,0),'lag':ribbon(0,1,0,0),
                      'tip':ribbon(0,0,1,0),'twitch':ribbon(0,0,0,1)},samples)
    # Set-in drops, fish blood and dried salt, without a rigid decal as the
    # garment twists. Densest at waist height and on the working side.
    for mt,count in (('grit',36),('salt_splash',68),('smeared',29)):
        uv,faces=[],[]
        for k in range(count):
            u=U(-.9,.91)
            t=D.choice((U(.347,.718),U(.724,.917),U(.441,.658)))
            if k%4==1:
                u=U(.508,.858)
                t=U(.319,.654)
            if k%5==1: t=U(.114,.238)
            w=U(.003,.009) if mt=='salt_splash' else U(.009,.039)
            h=U(.001,.0035) if mt=='salt_splash' else U(.003,.021)
            if k%6==0: h*=1.92
            start=len(uv)
            uv.append((u,t,-.0028))
            for j in range(8):
                a=j*tau/8
                uv.append((u+cos(a)*w*U(.63,1.3),t+sin(a)*h*U(.48,1.21),-.0028))
                faces.append((start,start+j+1,start+1+(j+1)%8))
        panel('hand_stains',uv,faces,mt)

def condensation():
    # Wet rim, scattered spray on the runnels and a few drops that lengthen
    # in place. The water below the outlets is entirely LIFE's.
    for index,(x,y,z) in enumerate(base.WEEPS):
        for k in range(2):
            side=(-1,1)[k]
            dx=side*(.052+.022*k)
            dribble(x+dx,F-.00059,T-.006,.054,.017,'soaking')
            for j in range(12):
                u=x+dx+U(-.01,.026)*side
                h=U(A+.006,T-.007)
                r=U(.00072,.00226)
                ball('glint',(u,F-.0004,h),(r,r*.77,r*U(1.08,1.81)),'water',n=7,h=5)
            u=x+dx+side*.006
            o=ball('seep',(u,F-.00061,.78),(.0036,.0023,.0043),'water',n=10,h=6)
            for t,d,s in ((1,.804,.0037),(30,.801,.0051),(53,.789,.0057),(75,.787,.0039),(118,.768,.0054)):
                o.location.z=d-.003*index-.002*k
                o.scale.z=s
                o.keyframe_insert('location',index=2,frame=t+index*4+k*7)
                o.keyframe_insert('scale',index=2,frame=t+index*4+k*7)
            o.animation_data.action.name=PREFIX+o.name[6:]+'_seep'
    # Scratches and small flakes just below the outer lips of the corners.
    for xx,wid in ((L+.066,.123),(R-.074,.135),(.331,.089)):
        for j in range(25):
            u=xx+wid*U(-.426,.433)
            h=U(.763,.82)
            sliver('rust_pit',u,F-.00287-U(0,.00014),h,U(.0012,.006),U(.0013,.0046),
                   D.choice(('rust','iron_run','zinc')),tilt=U(-1.5,1.5))
        for j in range(5):
            sliver('rust_scrape',xx+wid*U(-.26,.26),F-.00309,U(.774,.808),
                U(.012,.031),.00071,'stainless',tilt=U(-.753,.21))
    for x in STANDS:
        for j in range(13):
            z=U(.186,.482)
            h=.0047+(.027 if x>0 else 0)
            sl=sliver('paint_scuff',x+U(-.035,.035),-.4336+(z-h)*.111/(A-.012-h),z,U(.008,.059),U(.002,.011),
                     D.choice(('salty','paling','old_paint')),tilt=U(1.34,1.74))
            sl.rotation_euler[0]=-atan2(.111,A-.012-h)

def drawer_finishing():
    # Shallow zinc label holders with rubbed drawer numbers
    for i in range(4):
        x=HX-.878+i*.587
        text(('8','10','12','14')[i],(x,1.4666,.697),.021,'lampblack')
        for side in (-1,1):
            pin(x+.043*side,1.4702,.697,r=.00224,m='iron')
            xx=x+.056*side
            lathe('escutcheon',(xx,1.479,.653),[(.011,-.001),(.013,.001),(.011,.003)],
                  'iron',14,rot=(pi/2,0,0))
            sliver('wear',xx,1.4771,.634,.053,.013,'paling',tilt=pi*.53)
        for j in range(9):
            u=x+U(-.252,.252)
            sliver('drawer_chip',u,1.4773,U(.603,.609),U(.008,.039),U(.001,.006),
                   D.choice(('kern','paling','sap')),tilt=U(-.101,.13))
    # An old slip trapped in the gap above the third drawer
    x=HX+.295
    o=obj('forgotten_carbon',None,(x,1.472,.751),rot=(.287,.041,-.116))
    box('corner',(0,0,-.014),(.111,.001,.032),'paper',.00031,o)
    for k in range(4):
        box('receipt_line',(.002,-.00077,-.021+.003*k),(.086,.00023,.00079),'iron_run',0,o)

def splashed_lips():
    # Sheltered wood under the counter stays dry except near the three weeps.
    # Water follows splits in the fibres and leaves thin, dark, polished runs.
    wet_woods={}
    for ob in list(C.objects):
        if ob.name[6:].split('.')[0] not in ('face','lip','stretcher'):continue
        if ob.location.y>0:continue
        source=ob.data.materials[0]
        if source not in wet_woods:
            m=source.copy()
            m.name=PREFIX+'runoff_'+source.name[6:]
            wet_woods[source]=m
            nt=m.node_tree
            bs=craft.principled(m)
            world=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
            xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
            nt.links.new(world,xyz.inputs[0])
            f=lambda op,a,b=None: craft._math(nt,op,a,b)
            width=[f('ABSOLUTE',f('SUBTRACT',xyz.outputs[0],x)) for x,y,z in base.WEEPS]
            dist=f('MINIMUM',width[0],f('MINIMUM',width[1],width[2]))
            rivulet=craft._noise(nt,1,4,coords=scalevec(nt,world,(84,49,5)),rough=.573).outputs[0]
            scratch=craft._noise(nt,1,3,coords=scalevec(nt,world,(46,52,621)),rough=.67).outputs[0]
            k=f('MULTIPLY',fade(nt,dist,.181,.023),fade(nt,rivulet,.30,.51))
            fine=fade(nt,f('ADD',rivulet,f('MULTIPLY',scratch,.3)),.812,.891)
            stain=f('MAXIMUM',k,f('MULTIPLY',fine,.748))
            dry=craft._source(nt,bs.inputs['Base Color'])
            col=craft._mix_color(nt,stain,dry,craft._mix_color(nt,.584,dry,(.014,.019,.014)))
            nt.links.new(col,bs.inputs['Base Color'])
            rough=craft._source(nt,bs.inputs['Roughness'],'VALUE')
            nt.links.new(f('MAXIMUM',.104,f('SUBTRACT',rough,f('MULTIPLY',stain,.279))),bs.inputs['Roughness'])
            nt.links.new(f('ADD',.084,f('MULTIPLY',stain,.3)),bs.inputs['Coat Weight'])
            bs.inputs['Coat Roughness'].default_value=.141
        ob.data.materials[0]=wet_woods[source]
    for x,y,z in base.WEEPS:
        for j in range(16):
            s=(-1 if j%2 else 1)
            dx=s*U(.048,.094)
            h=U(.007,.051)
            zz=U(.768,.804)
            height=min(.806-zz,2*(zz-.755),h)
            sliver('soak_line',x+dx,F-.00062-j*.00001,zz,height,U(.001,.008),
                   D.choice(('grit','silt','iron_run','soaking')),tilt=U(1.494,1.623))
            if j%3==0:
                dribble(x+dx,-.36242,.739,U(.042,.089),U(.007,.021),'grit')
        for j in range(9):
            # Spherical caps along the underside of the apron.
            dx=D.choice((-1,1))*U(.054,.118)
            r=U(.0011,.0032)
            ball('rim_bead',(x+dx,F+.0026,.755-r*.46),(r,r*.91,r*1.294),'water',n=6,h=4)
    # Torn flecks of earlier paint with a fine, raised bare edge on each
    # exposed fibre. Group damage around impacts instead of evenly spacing it.
    for j,(x,z) in enumerate(((-.808,.758),(-.665,.807),(-.274,.762),(.164,.81),
                              (.487,.764),(.671,.805),(.986,.758),(-.731,.66),(.367,.686),(.04,.714))):
        y=F-.00076 if j<7 else -.36249
        for k in range(9):
            w=U(.013,.081)
            px=x+U(-.052,.049)
            pz=z+U(-.002,.005)
            h=U(.0009,.0047)
            a=U(-.034,.036)
            sliver('worn_edge',px,y-k*.000014,pz,w,h,D.choice(('sap','old_paint','flake','grit','ghost_blue')),tilt=a)
            if k%3==2:
                sliver('worn_edge',px,y-k*.000014-.00007,pz-h*.414,w*.86,.00086,'kern',tilt=a)
    # Pry damage at three corners. Machine screws were fitted in place
    # of some lost nails, with one bent shank folded across the cut.
    for j,(x,z) in enumerate(((-.853,.773),(-.124,.786),(.106,.795),(.709,.788),(.919,.794))):
        lathe('countersink',(x,F-.00023,z),[(.006,0),(.0048,.0004)],'kern',10,rot=(pi/2,0,0))
        lathe('slot_head',(x,F-.00056,z),[(.0049,0),(.0044,.0012),(.0032,.0016)],'iron' if j%2 else 'zinc',10,rot=(pi/2,0,0))
        sliver('screw_slot',x,F-.00226,z,.007,.00136,'black',tilt=U(-1.63,1.622))
        dribble(x,F-.00091,z-.003,min(z-.759,.028),.006,'iron_run')
        if j in (1,4):
            pipe('bent_shank',[(x+.012,F+.001,z+.0003),(x+.011,F-.006,z-.002),
                 (x+.018,F-.008,z-.006),(x+.03,F-.004,z-.01)],.00174,'rust',n=5)
            pin(x+.03,F-.004,z-.01,r=.0031)
    # An old tarred binding at one joint of the teal stretcher.
    for j in range(4):
        x=-.681-.0046*j
        pts=[(x,-.361,.751),(x-.007,-.365,.706),(x-.009,-.364,.649),(x-.009,-.36,.646),
             (x-.008,-.304,.646),(x-.003,-.297,.653),(x,-.296,.751)]
        pipe('rail_twine',pts,.00248,'dried' if j!=1 else 'hemp',n=5)
    pipe('knot_tail',[(-.698,-.365,.677),(-.683,-.369,.681),(-.678,-.368,.665),(-.701,-.369,.659),
                      (-.707,-.369,.667),(-.69,-.37,.689),(-.683,-.369,.665),(-.701,-.376,.624),
                      (-.702,-.384,.607)],.00264,'rope',n=6)

def rusty_seam():
    # Galvanised lacing at a split in the bottom stretcher.
    x=.235
    for j in range(8):
        sliver('face_checks',x+U(-.088,.097),-.36205,.685+U(-.023,.024),U(.024,.066),
               U(.0006,.003),'pitch',tilt=U(.01,.182))
    sliver('deep_split',x,-.36198,.678,.156,.0024,'black',tilt=.203)
    for j in range(4):
        u=x-.04+j*.025
        z=.679+.2*(x-u)
        pipe('stitch_wire',[(u-.007,-.361,z-.014),(u-.007,-.364,z-.013),(u-.001,-.367,z+.005),
              (u+.006,-.364,z+.015),(u+.006,-.361,z+.015)],.00165,'zinc' if j==1 else 'rust',n=6)
        for s in (-1,1):
            pin(u+s*.006,-.362,z+s*.014,r=.0028,m='iron')

# Batch only static parts that never carry another object.
BATCH={
    'worn_edge','soak_line','rim_bead','fret','rubber_scuff','boot_drop','stowed_line','needle_line','hose_wrap','cap_rib','bleached','loose_bast','fallen_scale','old_livery','packing_straw','saw_skip','ticket_keyline','wisp','seizing','bag_weave','binding_line','blade','bleed','box_rope','box_wear',
    'bristle','bunched_mesh','calf_rib','cut_nail','cut_twine','face_checks',
    'fluting','fray','fresh_cut','fringe','glint','ink_band',
    'kilner_ridge','knife_track','knot_crack','knurl','lash','lashing',
    'leak_stain','letter_mark','liner','lip_nick','lug','melt_chip',
    'mud','neck','neck_ridge','net_drop','net_knot','nut',
    'old_ticket','paint_scuff','pearl','peg_chip','pinhole','plait',
    'radio_mesh','radio_slot','receipt_line','rust_pit','rust_scrape','rust_tail',
    'scale_tick','score','screw','seat_grip','seine_mesh','spine_seam',
    'splinter','sprue','staple','strike','stripping','tail',
    'tally','thread','thread_wrap','washer','weeping','drawer_chip',
    'wear'}

def batch_details():
    from mathutils import Matrix
    groups={}
    for o in C.objects:
        name=o.name[len(PREFIX):].split('.')[0]
        if name not in BATCH or o.type!='MESH': continue
        d=o.data
        if d.shape_keys or len(d.materials)!=1 or o.animation_data: continue
        if len(o.modifiers) and (len(o.modifiers)!=2 or o.modifiers[0].type!='BEVEL'): continue
        be,seg=(round(o.modifiers[0].width,5),o.modifiers[0].segments) if o.modifiers else (0,1)
        key=(name,o.parent,d.materials[0].name[len(PREFIX):],be,seg,o.location.y>1.2)
        groups.setdefault(key,[]).append(o)
    old=[]
    for (name,parent,m,be,seg,back),ls in groups.items():
        if len(ls)<3: continue
        v,f,smooth=[],[],[]
        for o in ls:
            mat=Matrix.LocRotScale(o.location,o.rotation_euler,o.scale)
            start=len(v)
            v.extend(mat@p.co for p in o.data.vertices)
            f.extend(tuple(start+k for k in face.vertices) for face in o.data.polygons)
            smooth.extend(face.use_smooth for face in o.data.polygons)
            old.extend([o,o.data])
        batch=mesh(name+'_group',v,f,m,parent=parent,be=be,seg=seg)
        if not be: batch.data.polygons.foreach_set('use_smooth',smooth)
    bpy.data.batch_remove(ids=old)

def stream(key):
    global D,U
    D=Random(SEED+SEEDS[key])
    U=D.uniform

def build():
    global C,M,D,U
    C=bpy.data.collections.new('BENCH')
    bpy.context.scene.collection.children.link(C)
    M={}
    stream('deck')
    materials()
    weather()
    ageing()
    dock_wear()
    dock_mud()
    deck()
    repair()
    stream('trestle')
    endgrain()
    legs()
    repair_cord()
    stream('crates')
    for i,values in enumerate(CRATES): crate_trim(crate(i,values),i)
    stream('litter')
    scattered()
    stream('packing')
    packing()
    stream('stool')
    stool()
    for pose in BOOT_LAYOUT: boot(*pose)
    hose()
    stream('dresser')
    dresser()
    stream('winter')
    worn_oilskin()
    watch_cap()
    odds_on_rail()
    stream('aprons')
    apron(PEGS[5],.918,'oilskin')
    apron(PEGS[1],.867,'duck')
    stream('shift')
    seller()
    stream('stock')
    shelf_extras()
    keyring()
    stream('spray')
    condensation()
    rusty_seam()
    stream('drawers')
    drawer_finishing()
    stream('sweep')
    bench_sweep()
    splashed_lips()
    line_repairs()
    bundled_hose()
    batch_details()
    whip_rags()
