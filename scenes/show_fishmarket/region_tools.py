"""The first weighing | working instruments and the shopkeeper's end of the counter.
All dimensions in metres. Board and dial face -Y. The knife block works in XY.
The survey sockets are imported directly from base. No frame handlers or file input.
Edit the individual builders below build(). Set BATCH_HARDWARE to False to inspect
each screw, paint chip or shaving separately. The procedurally drawn prints are
packed by slate_finish(), print_finish() and dial_age().
"""
import bpy, math, random, base
from math import sin, cos, pi, tau, exp, radians as rad, sqrt
from mathutils import Vector as V, Euler
import numpy as np

SEED = 171976
BATCH_HARDWARE = True
N_TICKS, N_NUMBERS, N_STICKS = 192, 12, 7
N_RECEIPTS, N_WRAPS, N_COINS = 11, 5, 8
N_CRUMBS, N_BEADS, N_SCARS, N_SCALES = 61, 46, 86, 11
N_EXTRA_SCORES, N_CHALK_DUST, N_PAN_DROPS = 435, 96, 20
N_PAIL_DROPS, N_GLOVE_DROPS, N_TEA_BUBBLES = 19, 16, 31
N_BRUSH_COLUMNS, N_TUFT_FIBRES = 19, 5
SEED_SLATE, SEED_PRINT, SEED_MAPLE = SEED+24, SEED+314, SEED+503
SEED_PAIL, SEED_PLAID, SEED_BRUSH = SEED+617, SEED+443, SEED+954
P='TOOLS_'
O=(0,0,0)
FR=(pi/2,0,0)
Z=base.TOP_Z
def yaw(deg):return (0,0,rad(deg))

def obj(n,p=O,data=None,parent=None,rot=O):
    o=bpy.data.objects.new(P+n,data)
    col.objects.link(o)
    o.parent=parent
    o.location=p
    o.rotation_euler=rot
    if data is None:o.empty_display_size=.016
    return o

def mesh(n,v,f,m,par=None,p=O,rot=O,smooth=False,bev=0):
    d=bpy.data.meshes.new(P+n)
    d.from_pydata(v,[],f)
    d.materials.append(mats[m])
    if smooth: d.polygons.foreach_set('use_smooth', np.ones(len(d.polygons),dtype=bool))
    d.update()
    o=obj(n,p,d,par,rot)
    if bev:
        b=o.modifiers.new('Eased edges','BEVEL')
        b.width=bev
        b.segments=6 if bev>.012 else 4 if bev>.005 else 3 if bev>.002 else 2
        b.harden_normals=True
        b.limit_method='ANGLE'
        b.angle_limit=.39
        w=o.modifiers.new('Normals','WEIGHTED_NORMAL')
        w.keep_sharp=True
    return o

def box(n,p,d,m,par=None,b=.001,rot=O):
    x,y,z=[l*.5 for l in d]
    return mesh(n,[(i,j,k) for k in (-z,z) for i,j in [(-x,-y),(x,-y),(x,y),(-x,y)]],
                [(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)],m,par,p,rot,bev=b)

def bridge(count,N,closed=True,caps=False):
    f=[(i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j) for i in range(count-1) for j in range(N if closed else N-1)]
    if caps:f.extend([tuple(reversed(range(N))),tuple(range(N*(count-1),N*count))])
    return f

def turn(n,p,profile,m,par=None,rot=O,N=48,ratio=1,warp=None,cap=True,b=0):
    verts=[]
    for k,(r,z) in enumerate(profile):
        for j in range(N):
            a=j*tau/N
            rr,h=warp(r,z,a,k) if warp else (r,z)
            verts.append((rr*cos(a),rr*sin(a)*ratio,h))
    o=mesh(n,verts,bridge(len(profile),N,caps=cap),m,par,p,rot,N>10,b)
    if cap:
        for face in o.data.polygons[-2:]:face.use_smooth=False
    return o

def cyl(n,p,r,h,m,par=None,rot=O,N=32,b=.0006):
    return turn(n,p,[(r,-h/2),(r,h/2)],m,par,rot,N,b=b)
def ball(n,p,r,m,par=None,rot=O,N=16):
    if isinstance(r,(float,int)):r=(r,r,r)
    return turn(n,p,[(r[0]*cos(a),r[2]*sin(a)) for a in np.linspace(-1.49,1.49,N//2+1)],m,par,rot,N,ratio=r[1]/r[0])
def ring(n,p,r,t,m,par=None,rot=O,N=48,k=8,ratio=1):
    return turn(n,p,[(r+t*cos(i*tau/k),t*sin(i*tau/k)) for i in range(k+1)],m,par,rot,N,ratio=ratio,cap=False)
def rod(n,a,b,r,m,par=None,N=16,bev=.0004):
    v=V(b)-V(a)
    return cyl(n,(V(a)+V(b))/2,r,v.length,m,par,v.to_track_quat('Z','Y').to_euler(),N,bev)

def tube(n,path,r,m,par=None,N=8):
    path=[V(a) for a in path]
    vs=[]
    for i,p in enumerate(path):
        t=(path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
        if i==0:u=t.orthogonal().normalized()
        v=t.cross(u).normalized()
        u=v.cross(t).normalized()
        radius=r[i] if isinstance(r,list) else r
        vs.extend(p+radius*(u*cos(j*tau/N)+v*sin(j*tau/N)) for j in range(N))
    return mesh(n,vs,bridge(len(path),N,caps=True),m,par,smooth=True)

def typeface(n,txt,p,size,m,par=None,rot=FR,stretch=1):
    d=bpy.data.curves.new(P+n,'FONT')
    d.body=txt
    d.align_x=d.align_y='CENTER'
    d.size=size
    d.resolution_u=4
    d.materials.append(mats[m])
    o=obj(n,p,d,par,rot)
    o.scale.x=stretch
    return o

def surface(key,c,rough=.45,metal=0,alt=None,scale=28,grain=(1,1,1),relief=.00016,coat=0):
    mat=mats[key]=bpy.data.materials.new(P+key)
    mat.use_nodes=True
    nt=mat.node_tree
    nodes,link=nt.nodes,nt.links.new
    bs=nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*c,1)
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Coat Weight'].default_value=coat
    if alt:
        def node(t,x,y):
            a=nodes.new('ShaderNode'+t);a.location=(x,y);return a
        tex=node('TexCoord',-1350,0)
        vec=node('VectorMath',-1130,0);vec.operation='MULTIPLY'
        link(tex.outputs['Object'],vec.inputs[0])
        vec.inputs[1].default_value=grain
        def noise(s,y):
            a=node('TexNoise',-900,y)
            a.inputs['Scale'].default_value=s
            a.inputs['Detail'].default_value=5
            a.inputs['Roughness'].default_value=.69
            a.inputs['Distortion'].default_value=.32
            link(vec.outputs[0],a.inputs[0])
            return a.outputs[0]
        fac=noise(scale,240)
        fine=noise(scale*8,-150)
        ramp=node('ValToRGB',-618,329)
        for e,t,color in zip(ramp.color_ramp.elements,(.32,.67),(alt,c)):
            e.position=t;e.color=(*color,1)
        link(fac,ramp.inputs[0]);link(ramp.outputs[0],bs.inputs['Base Color'])
        rr=node('MapRange',-600,12)
        for i,d in enumerate((.32,.68,min(1,rough+.21),max(.06,rough-.115)),1):rr.inputs[i].default_value=d
        link(fac,rr.inputs[0]);link(rr.outputs[0],bs.inputs['Roughness'])
        bump=node('Bump',-465,-306)
        bump.inputs['Strength'].default_value=.48
        bump.inputs['Distance'].default_value=relief
        link(fine,bump.inputs['Height']);link(bump.outputs[0],bs.inputs['Normal'])
    return bs

def finishes():
    surface('china',(.79,.69,.48),.23,.06,(.375,.302,.152),15,coat=.26)
    surface('porcelain',(.83,.77,.647),.19,.015,(.52,.443,.35),31,coat=.32)
    surface('navy',(.026,.084,.128),.19,.14,(.008,.02,.042),52,coat=.4)
    surface('iron',(.097,.10,.085),.46,.72,(.014,.019,.021),50,relief=.00034)
    surface('steel',(.575,.62,.665),.205,.84,(.201,.215,.22),23,(1,5,3),.00005)
    surface('tin',(.495,.498,.45),.29,.71,(.128,.137,.151),81,relief=.00027)
    surface('brass',(.719,.406,.128),.26,.76,(.14,.081,.032),46,relief=.00026)
    surface('patina',(.095,.31,.24),.51,.32,(.028,.063,.051),83,relief=.00042)
    surface('rust',(.315,.109,.045),.63,.25,(.072,.036,.019),100,relief=.00048)
    surface('red',(.73,.061,.028),.32,.03,(.327,.017,.008),19,coat=.13)
    surface('blade',(.686,.755,.742),.175,.93,(.315,.311,.276),35,(1,7,2),.000019)
    surface('edge',(.811,.824,.812),.135,.89)
    surface('wood',(.397,.21,.092),.48,0,(.051,.024,.014),12,(1,14,9),.00046)
    surface('end',(.26,.117,.041),.38,.03,(.061,.025,.014),11,(12,9,1),.00051)
    surface('beech',(.594,.39,.203),.35,0,(.145,.069,.026),13,(1,9,15),.00029)
    surface('leather',(.204,.058,.023),.32,0,(.039,.015,.009),28,(1,6,6),.00013)
    surface('ink',(.012,.016,.017),.51)
    surface('rubber',(.047,.045,.041),.58,0,(.012,.013,.015),73)
    surface('paper',(.78,.724,.536),.61,0,(.441,.358,.237),24)
    surface('white',(.814,.809,.724),.76)
    surface('chalk',(.88,.714,.278),.67)
    surface('slate',(.047,.062,.056),.63,0,(.009,.011,.014),17)
    surface('tea',(.056,.016,.004),.078)
    surface('lilac',(.527,.315,.603),.38,0,(.207,.136,.283),31,coat=.12)
    surface('water',(.027,.045,.043),.055).inputs['IOR'].default_value=1.334

def build():
    global col,mats,R
    R=random.Random(SEED)
    mats={}
    col=bpy.data.collections.new('TOOLS')
    bpy.context.scene.collection.children.link(col)
    finishes()
    extra_finishes()
    board()
    balance()
    mug()
    tap()
    pail()
    cutting_board()
    supplies()
    if BATCH_HARDWARE:batch_hardware()


def extra_finishes():
    surface('copper',(.57,.228,.115),.25,.77,(.109,.06,.024),78)
    surface('receipt',(.846,.752,.592),.69,0,(.63,.534,.381),37)
    surface('copy',(.45,.626,.585),.54,0,(.20,.404,.39),36)
    surface('greaseproof',(.60,.428,.245),.68,0,(.294,.183,.095),23)
    surface('maroon',(.255,.034,.025),.3,.12,(.088,.013,.011),29)
    surface('linen',(.506,.477,.367),.77,0,(.19,.177,.143),64,relief=.00061)
    surface('gold',(.79,.409,.039),.39,0,(.29,.102,.019),50)
    surface('rope',(.649,.52,.306),.64,0,(.334,.27,.134),74,relief=.0005)
    surface('drip',(.391,.451,.423),.068,.18).inputs['Transmission Weight'].default_value=.71
    surface('scale',(.674,.735,.766),.19,.62,(.303,.363,.265),93,coat=.38)
    surface('blood',(.143,.034,.019),.24,0,(.032,.009,.008),60)
    surface('nick',(.529,.405,.247),.55)
    surface('putty',(.259,.278,.22),.36,.05,(.081,.097,.072),19)
    surface('rose',(.469,.154,.096),.54)
    surface('lead',(.109,.119,.119),.36,.4)

def plate(n,pts,h,m,par=None,p=O,rot=O,b=.0003):
    # XY silhouette extruded normal to the surface
    pts=list(pts)
    if sum(x*y1-y*x1 for (x,y),(x1,y1) in zip(pts,pts[1:]+pts[:1]))<0:pts.reverse()
    return mesh(n,[(x,y,z) for z in [-h/2,h/2] for x,y in pts],bridge(2,len(pts),caps=True),m,par,p,rot,bev=b)

def mark(n,p,rx,ry,m,par=None,rot=FR,steps=15):
    points=[(rx*cos(t)*R.uniform(.66,1.18),ry*sin(t)*R.uniform(.55,1.22)) for t in np.linspace(0,tau,steps,endpoint=False)]
    return plate(n,points,.00033,m,par,p,rot,b=0)

def screw(p,par,rad=.004,m='brass',rot=FR):
    # Slotted head, flush seating
    o=cyl('Raised countersunk screw',p,rad,.0017,m,par,rot,14,.00046)
    frame=Euler(rot).to_matrix()
    slot=(frame@Euler(yaw(R.randrange(180))).to_matrix()).to_euler()
    box('Slot',V(p)+frame@V((0,0,.00087)),(1.52*rad,.29*rad,.00022),'rubber',par,.00006,slot)
    return o

def wave(f):
    return sum(exp(-((f-t)/8)**2) for t in base.GUSTS)

def flex(o,deltas,offset=0):
    o.shape_key_add(name='Rest')
    k=o.shape_key_add(name='Curl')
    o.data.shape_keys.name=P+o.name[6:]+' deformation'
    for pt,d in zip(k.data,deltas):pt.co+=V(d)
    for frame in range(-2,125,2):
        t=frame-offset
        k.value=min(1,(.23+.78*wave(t))*(.67+.23*sin(t*.81)+.14*sin(1.37*t+offset)))
        k.keyframe_insert('value',frame=frame)
    o.data.shape_keys.animation_data.action.name=P+'Wind '+o.name[6:]

def sheet(n,points,nx,ny,m,par,thick=.0005):
    o=mesh(n,points,bridge(ny,nx,closed=False),m,par,smooth=True)
    b=o.modifiers.new('True edge','SOLIDIFY')
    b.thickness=thick
    b.offset=0
    return o

def batch_hardware():
    """Join static detail in small batches under its own moving support.
    Mesh-local baked textures, animation and anything with dependents stay individual.
    Part names survive in each batch so the next pass can work by kind.
    """
    by_group={}
    obs=list(col.objects)
    parents={o.parent for o in obs}
    for o in obs:
        if o in parents or o.animation_data or o.type!='MESH':continue
        d=o.data
        if d.shape_keys or d.uv_layers or len(d.materials)!=1 or len(d.polygons)>208:continue
        if o.modifiers and o.modifiers[0].type!='BEVEL':continue
        b=o.modifiers[0].width if o.modifiers else 0.
        key=(o.parent,o.name[6:].split('.')[0],d.materials[0].name[6:],b)
        by_group.setdefault(key,[]).append(o)
    remove=[]
    for (par,n,m,b),obs in by_group.items():
        if len(obs)<3 or m not in mats:continue
        verts=[];faces=[];smooth=[]
        for o in obs:
            d=o.data;offset=len(verts)
            basis=o.matrix_basis
            verts.extend(basis@pt.co for pt in d.vertices)
            for face in d.polygons:
                faces.append(tuple(offset+i for i in face.vertices))
                smooth.append(face.use_smooth)
            remove.extend([d,o])
        group=mesh(n+' x'+str(len(obs)),verts,faces,m,par,bev=b)
        group.data.polygons.foreach_set('use_smooth',np.array(smooth,dtype=bool))
        group.data.update()
    if remove:bpy.data.batch_remove(remove)

# Chalk centre lines. Local units are 10 high with room for an overshoot.
# Each slash breaks a stroke. The last sloping letters are the trader's cursive.
GLYPHS={
 'A':(7,'0,10 2,4.4 3.5,0 4,-.3 5,3 7,10 /1.4,6.3 5.8,6'),
 'B':(6,'0,10 0,0 /-.4,.4 1,0 4,.1 5,1 5.3,2.3 4.6,3.9 2,5 .4,5.1 2.8,4.9 5.1,5.4 6,6.7 5.9,8 4.9,9.3 3,10 0,9.9'),
 'C':(6.6,'6,1.2 4.8,.1 3.5,-.1 2.3,.4 1,1.6 .4,3.3 .1,5.6 .5,8 1.6,9.5 3.5,10 5,9.6 6.5,8.2'),
 'D':(6.5,'0,.4 .2,10 /-.4,.3 2.3,.1 4.3,.8 5.7,2 6.3,4 6.2,6.2 5.2,8.2 3.1,9.5 0,10'),
 'E':(5.6,'5.5,0 0,.3 .1,5 0,10 5.9,9.6 /-.2,5.1 4.5,4.8'),
 'F':(5.6,'5.7,-.2 0,0 .1,10 /-.3,5.1 4.3,4.8'),
 'G':(6.8,'6,1.2 4.3,.2 2.5,.3 1,2 .2,4 .2,7 1,9 2.3,10 4.3,9.8 6,8 6.3,5.8 3.8,5.9 6.4,5.7 6.5,9.9'),
 'H':(6.3,'0,.1 .1,10 /6.3,0 6,10 /0,5 6.3,4.6'),
 'I':(2.4,'1.3,.2 .9,9.9 /0,.4 2.4,.2 /0,9.9 2.3,9.8'),
 'K':(6.4,'0,0 .1,10 /6,.1 0,6.3 /2.4,4.3 6.6,10.1'),
 'L':(5.5,'0,.1 .1,7 0,10 5.4,9.6'),
 'M':(8,'0,10 .4,0 1,0 2,2.5 4,6.1 6.5,1.8 7.6,0 8,9.9'),
 'N':(6.6,'0,9.9 .2,.1 2.8,4.3 6.3,9.8 6.5,-.1'),
 'O':(6.7,'4.2,.1 2.7,0 1.3,1 .3,3 .1,5.7 .6,8.3 1.8,9.8 3.4,10.1 4.9,9.6 6.2,7.7 6.7,5 6.3,2.3 5.4,.7 3.5,0'),
 'P':(6,'0,10 0,.4 /.1,.4 2.9,.1 4.9,.6 6,1.9 5.7,3.5 4.6,4.7 2.7,5.4 .2,5.4'),
 'R':(6.2,'0,10 .2,.2 /-.3,.5 2.7,0 4.8,.3 5.9,1.6 5.8,3.3 4.6,4.6 2.8,5.2 .2,5.4 /2.1,5.3 4.1,7.6 6.5,10.2'),
 'S':(6,'5.6,1.1 4,.1 2.4,.1 1,.8 .3,2.1 .6,3.4 1.8,4.4 4.8,5.7 5.9,6.9 6,8.2 5.1,9.4 3.2,10 .9,9.6 0,8.6'),
 'T':(7,'-.2,.2 7,-.1 /3.5,.1 3.3,9.9'),
 'U':(6.2,'.1,0 0,6.5 .4,8.8 1.7,10 3.7,10 5.3,9 5.9,7.1 6.2,-.2'),
 '1':(3.6,'0,2 2.8,0 2.4,10 /0,10 4.4,9.7'),
 '2':(6.7,'0,2 1.1,.7 2.7,.1 4.3,0 5.6,.7 6,2.1 5.3,3.9 3.7,5.8 0,9.8 0,10 6.7,9.5'),
 '3':(6.5,'0,1.2 1.7,.2 4.4,0 5.7,.7 6,2.1 5,3.5 2.2,4.6 4.6,4.5 6,5.4 6.3,7 5.6,8.5 4.2,9.6 2,10 .1,9.1'),
 '4':(6.7,'4.3,0 0,6.6 6.9,6.1 /5.2,2.3 4.6,10'),
 '5':(6,'5.8,0 1,.3 .2,4.9 2,4.1 4.1,4 5.3,4.7 6,6.3 5.4,8.4 3.7,9.7 1.6,10 0,9'),
 '6':(6.4,'5.4,.2 3.6,.1 2.1,1 .7,3.4 .1,6.7 .6,8.6 1.9,9.9 3.6,10 5.3,9 6.2,7.3 6.1,5.5 5,4.3 3,4.2 1.2,5.2 .3,6.8'),
 '8':(6.8,'3.1,4.9 1,3.6 .6,2.2 1.3,.7 3.1,-.1 5,.3 5.8,1.4 5.6,3 4.4,4 1.3,5.9 .1,7.6 .5,9 2,10 4.3,10 5.9,9 6.4,7.5 5.6,6.1 3,4.7'),
 'p':(5.9,'1.3,4 .3,13.2 /.9,7.5 2.1,5.2 3.9,4.4 5.2,4.8 5.5,6.3 4.8,8 3,9.6 .9,9.9 2,10 5.6,9.4'),
 'e':(5.7,'0,8.5 3.4,7.1 4.6,5.6 3.8,4.8 2.5,5 .8,6.8 .4,8.7 1.2,9.9 2.9,9.9 6.2,8.4'),
 'r':(4.5,'1.4,4.7 .1,10 1.4,7.1 3,5.1 4.9,4.8'),
 'l':(3.1,'-.3,8 2.5,3.6 2.9,1.2 2.3,.7 1.3,1.6 0,7 .1,9.1 1.4,10 3.3,8.9'),
 'b':(5.8,'2.2,0 .2,9.8 1.1,7 3,5.1 4.6,4.9 5.3,6.1 4.7,8.1 3,9.5 1.4,10 .1,9.6'),
 'o':(5.8,'4,4.3 2.1,4.4 .5,6.2 0,8.4 .8,9.7 2.2,9.9 4.1,8.9 5.1,6.5 4.2,4.5 6.5,4.7'),
 'd':(5.9,'5,5.3 3.6,4.6 2.1,5 .5,7 0,9.1 1,10 3.1,9.2 4.3,7 6,.3 4.4,7.9 4.8,9.8 6.5,8.8'),
 'a':(5.9,'5.2,5.2 3.2,4.7 1.2,5.9 0,8.6 .8,10 2.3,9.7 4.1,7.5 5.3,4.5 4.4,8.1 4.8,10 6.6,8.8'),
 'y':(5.9,'1,4.4 0,8.1 .6,9.7 2,9.6 4.2,7.4 5.7,4.5 4,11.8 2.3,14 0,14.4 -.8,13.3 0,12.1 6.9,9'),
 ' ':(3.1,'')
}

def slate_finish():
    """Hand made chalk and wipe pattern. Draw in millimetres, then pack it."""
    S=2
    w,h=640*S,830*S
    rng=np.random.default_rng(SEED_SLATE)
    rng2=random.Random(SEED+17)
    U=rng2.uniform
    Y,X=np.mgrid[:h,:w].astype('f')/S
    def noise(a,b=None):
        u=X/a;v=Y/(b or a)
        x=u.astype('i');y=v.astype('i')
        vals=rng.normal(0,1,(y.max()+2,x.max()+2)).astype('f')
        u-=x;v-=y
        return (1-v)*((1-u)*vals[y,x]+u*vals[y,x+1])+v*((1-u)*vals[y+1,x]+u*vals[y+1,x+1])
    dust=noise(39,23)*.003+noise(4)*.004+noise(.6)*.009
    dust+=.008+.023*np.exp(-np.minimum(X,640-X)/11)+.031*np.exp(-(830-Y)/19)
    # Long overlapping arcs of a damp rag
    for k in range(9):
        x,y=U(42,604),U(36,800)
        edge=Y-y+U(-.27,.28)*(X-x)+U(-.00076,.00076)*(X-x)**2
        smear=np.exp(-((X-x)/U(140,344))**4-(edge/U(32,95))**4)
        dust+=smear*U(.008,.022)*(1+.43*np.sin(edge*.52)+.39*np.sin(1.91*edge))
    # Wiping with a damp, bunched cloth leaves a shell of chalk at the turn.
    streak=noise(89,2.1)
    rough=noise(2.6,2.1)
    for x0,y0,wipe,depth,bend in [(360,305,311,69,-.00075),(323,500,316,86,.00074),(216,685,204,62,-.00068),(284,132,222,49,.00056),(525,638,99,109,.0009)]:
        u=X-x0
        e=(Y-y0+u*.086+u*u*bend+1.3*rough)
        d=np.sqrt((u/wipe)**2+(e/depth)**2)
        dust+=np.clip(1.14-d,0,.78)*(.022+.008*rough+.009*np.sin(e*.84)+.011*streak)
        dust+=np.exp(-((d-.904)/.099)**2)*(.012+.014*np.sin(d*82))
    # A faint drying edge to the liquid collecting along the rails.
    dust+=np.exp(-((X-9-1.7*streak)/3)**2)*.022
    dust+=np.exp(-((Y-809-rough*1.1)/4)**2)*.061
    field=np.zeros((h,w),dtype='f')
    def stroke(pts,wide,opacity=1):
        ptr=np.array(pts,'f')
        # Dry, chipped edge and varying pressure
        theta=U(0,6);total=0
        for a,b in zip(ptr,ptr[1:]):
            x0,y0=a;x1,y1=b
            ix=max(0,int((min(x0,x1)-wide)*S));jx=min(w,int((max(x0,x1)+wide)*S)+1)
            iy=max(0,int((min(y0,y1)-wide)*S));jy=min(h,int((max(y0,y1)+wide)*S)+1)
            if jx<=ix or jy<=iy:continue
            xx=X[iy:jy,ix:jx]-x0;yy=Y[iy:jy,ix:jx]-y0
            L=max(.01,math.hypot(x1-x0,y1-y0))
            c=(x1-x0)/L;s=(y1-y0)/L
            t=np.clip(xx*c+yy*s,0,L)
            d=np.hypot(xx-t*c,yy-t*s)
            along=t+total;total+=L
            cross=yy*c-xx*s
            p=wide*(.46+.091*np.sin(along*.177+theta)+.057*np.cos(along*.46+theta))+.57*rough[iy:jy,ix:jx]
            alpha=np.clip(p-d+U(.25,.83),0,1)
            alpha*=opacity*(.83+.22*np.sin(cross*2.85+theta)+.142*np.sin(along*.263+theta)+.195*np.sin(cross*1.28+theta))
            patch=field[iy:jy,ix:jx]
            np.maximum(patch,alpha,out=patch)
    def write(text,x,y,width,height,weight=7,slant=.078,slope=-.015,space=1.85):
        dx=width/(sum(GLYPHS[char][0]+space for char in text)-space)
        u=0
        for char in text:
            cw,shape=GLYPHS[char]
            dy=height*U(.893,1.102)/10
            off=y+height+height*U(-.042,.047)+u*slope
            sl=slant+U(-.068,.071)
            for path in shape.split('/'):
                pts=[]
                for pt in path.split():
                    a,b=map(float,pt.split(','))
                    pts.append((x+u+a*dx+dy*(10-b)*sl+U(-.76,.76),off+dy*(b-10)+U(-.76,.76)))
                stroke(pts,weight*U(.86,1.18))
            u+=(cw+space)*dx
    write('HERRING',39,204,342,73)
    field*=.43
    write('35p',396,441,124,69)
    write('46p',364,307,121,59,7.7,.059,-.078)
    write('22p',367,592,107,61,7.9,.144,.015)
    write('16p',62,756,98,51,5.8,.058,-.026)
    field*=.71
    write('COD',62,546,183,77)
    field[:,:620]*=.52
    wipe=np.clip(.055+.025*noise(39)+.031*streak+.028*rough,.006,.13)
    dust+=wipe*(.9*field+.26*np.roll(field,5,axis=1)+.133*np.roll(field,-9,axis=1))
    # The sponge caught a few old digits and dragged them sideways.
    dust+=.004*sum(np.roll(field,j,axis=1) for j in range(2,39,5))
    # Two spots of brine carried chalk down through the old price and rule.
    for x0,y0,L in [(553,289,52),(567,289,32),(122,170,50),(128,170,29),(265,736,30),(70,742,57)]:
        u=Y-y0
        dst=X-x0+1.26*np.sin(.134*u)+.21*streak
        dust+=np.exp(-(dst/1.9)**2)*np.clip(1-u/L,.07,1)*(u>0)*(u<L)*.13
        dust+=np.exp(-((u-L)/3)**2-(dst/2.2)**2)*.071
    field.fill(0)
    # The fish above the list, a couple of quick strokes and three fins
    stroke([(39,104),(67,78),(105,62),(143,57),(184,61),(216,70),(249,87),(293,53),(281,89),(300,121),(250,97),(211,117),(172,129),(124,135),(91,132),(54,119),(39,103)],5)
    stroke([(97,66),(106,83),(103,108),(87,129)],4)
    stroke([(77+4*cos(t),92+4*sin(t)) for t in np.linspace(0,tau,14)],5)
    stroke([(132,56),(178,35),(170,57)],4)
    stroke([(46,109),(69,110)],3)
    stroke([(129,134),(176,151),(163,132)],3)
    stroke([(109,94),(150,101),(123,111)],4)
    for i in range(9):
        t=i/9
        stroke([(109+i*13,70+t*t*19),(124+i*12,84+t*t*8)],U(1.7,4))
    write('Today',335,35,244,80,8,.13,-.066,.85)
    stroke([(328,145),(402,132),(514,122),(495,125),(394,144),(603,131)],4.6)
    stroke([(31,171),(155,172),(365,168),(549,164),(611,160)],2.8)
    for j,(item,wid) in enumerate([('MACKEREL',350),('PLAICE',272),('MUSSELS',321),('HERRING',315)]):
        y=[218,357,488,625][j]
        write(item,[28,42,35,34][j],y,wid,[69,73,67,71][j],7.1,.054,-.023,2.19)
        for x in range(int(wid)+63,[398,331,451,448][j],21):
            stroke([(x,y+60),(x+1,y+59)],3.1)
    write('32p',402,231,70,43,4.2)
    stroke([(395,274),(478,220)],5.3)
    stroke([(401,225),(465,271)],3.2)
    # Old writing is rubbed back, chalk catches the open grain
    grain=np.clip(rng.normal(.936,.355,(h,w)).astype('f')+rough*.319+noise(11,6)*.18,.008,1)
    grain*=np.where(rough+noise(.9)*.6 < -.856,.133,1.)
    rgb=np.maximum(.001,dust[:,:,None]+np.array([.005,.012,.012],'f'))
    def deposit(color):
        mask=np.clip(field*grain,0,1)
        rgb[:]+=mask[:,:,None]*(np.array(color,dtype='f')-rgb)
        field.fill(0)
    # A soft dust edge follows the drag of the chalk
    def halo():
        soft=sum(np.roll(field,offset,axis=ax) for ax in (0,1) for offset in (-8,-4,4,8))
        rgb[:]+=(soft*(.006+np.clip(dust,0,.061)*.34))[:,:,None]
    halo()
    deposit((.855,.868,.83))
    for j,price in enumerate(('28p','42p','16p','18p')):
        write(price,[488,459,471,458][j],[184,329,467,602][j],[120,139,126,141][j],[75,86,84,82][j],9,.085,-.04,1.62)
    # The pick in the tray advertises the lower end of the plaice prices.
    write('32',335,350,79,66,7.5,.062,-.021,2.24)
    stroke([(425,381),(447,379)],5.1)
    stroke([(466,299),(523,294),(605,286)],3.8)
    stroke([(28,743),(295,732),(520,730),(610,727)],2.9)
    write('per lb',388,742,198,53,6,.135,-.024,1.02)
    halo()
    deposit((.94,.714,.26))
    # Thumb-sized smears where the wet slate was set out by hand.
    for cx,cy,rx,ry in [(13,351,10,21),(33,335,7,18),(629,567,13,24),(168,801,24,13)]:
        v=Y-cy
        u=X-cx-.34*v
        dist=np.sqrt((u/rx)**2+(v/ry)**2)
        rub=np.exp(-(dist**3))*(.52+.28*np.sin(34*dist+.3*rough))
        rgb[:]*=(1-.67*rub[:,:,None])
        rgb[:]+=np.exp(-((dist-1.1)/.21)**2)[:,:,None]*.024
    # Worn ledge and thrown chalk dust
    for j in range(1210):
        x=int(U(1,w-2));y=int(h-2-U(0,57)**2*.18)
        rgb[y:y+2,x:x+2]+=U(.01,.18)
    for j in range(2330):
        x=int(U(9,w-12));y=int(U(11,h-9))
        rgb[y:y+2,x:x+2]+=U(.009,.071)
    img=bpy.data.images.new(P+'Market slate',width=w,height=h,alpha=False)
    img.colorspace_settings.name='Non-Color'
    rgba=np.ones((h,w,4),'f')
    rgba[:,:,:3]=np.clip(rgb[::-1],0,1)
    img.pixels.foreach_set(rgba.ravel())
    img.update();img.pack()
    bs=surface('prices',(.021,.031,.037),.7,0,(.012,.016,.015),39,relief=.00025)
    nt=mats['prices'].node_tree
    tex=nt.nodes.new('ShaderNodeTexImage');tex.image=img
    tex.location=(-574,600)
    nt.links.new(tex.outputs[0],bs.inputs['Base Color'])
    roughness=nt.nodes.new('ShaderNodeMapRange')
    for i,val in enumerate((.012,.19,.443,.89),1):roughness.inputs[i].default_value=val
    nt.links.new(tex.outputs[0],roughness.inputs[0])
    nt.links.new(roughness.outputs[0],bs.inputs['Roughness'])

def board():
    slate_finish()
    market_frame_finish()
    a=obj('Price list',base.BOARD,rot=yaw(15))
    box('Slate',(0,.0128,0),(.655,.024,.856),'slate',a,.003)
    d=mesh('Chalk slate',[(-.321,0,-.416),(.321,0,-.416),(.321,0,.416),(-.321,0,.416)],[(0,1,2,3)],'prices',a).data
    uv=d.uv_layers.new()
    for loop,coord in zip(uv.data,[(0,0),(1,0),(1,1),(0,1)]):loop.uv=coord
    for s in [-1,1]:
        box('Stile',(.34*s,.009,0),(.04,.05,.91),'Post oak',a,.003)
        box('Rail',(0,.008,s*.435),(.642,.048,.04),'Rail oak',a,.003)
        box('Inner bead',(.319*s,-.003,0),(.007,.012,.835),'end',a,.0026)
        box('Rabbet',(0,-.003,s*.415),(.641,.013,.006),'wood',a,.002)
        box('Stand',(.238*s,.052,-.328),(.04,.057,.486),'end',a,.002)
        box('Skid',(.238*s,.018,Z-base.BOARD[2]+.014),(.069,.244,.031),'wood',a,.003)
        for x in [.33,.349]:
            for z in [.424,.445]:
                screw((s*x+.0016*sin(x*354+z*90),-.0162,z),a,.0039,R.choice(['iron','tin','brass']))
                screw((s*x,-.0162,-z),a,.0037,'iron')
        for z in [-.434,.431]:
            screw((s*.291,-.0164,z),a,.0046,'iron')
        for i in range(24):
            z=R.uniform(-.422,.431)
            x=R.choice([.323,.337,.356])*s
            mark('Gouge',(x,-.01625,z),R.uniform(.00031,.00168),R.uniform(.003,.026),R.choice(['nick','rubber','wood']),a)
            mark('Grain',(R.uniform(-.307,.307),-.01625,R.uniform(.418,.451)*s),R.uniform(.003,.022),.00081,'nick' if i%3 else 'leather',a)
    # Repaired split, tin strap over the near rail
    box('Strap',(-.342,-.0178,.083),(.041,.003,.148),'tin',a,.001)
    for z in [.023,.06,.135]:screw((-.342,-.02,z),a,.0049,'rust')
    box('Chalk tray',(0,-.039,-.428),(.645,.065,.019),'wood',a,.003)
    box('Chalk stop',(0,-.068,-.417),(.647,.008,.014),'end',a,.002)
    # Broken chalk, including two snapped ends and a yellow remnant on its side.
    keep=R.getstate()
    for i,(x,y,L,t) in enumerate([(-.285,-.034,.041,33),(-.247,-.045,.013,-35),(-.182,-.046,.049,-14),(-.151,-.03,.019,67),(-.041,-.022,.05,3),(-.025,-.049,.025,15),(.068,-.034,.031,-66)][:N_STICKS]):
        r=R.uniform(.0053,.0078)
        q=obj('Stub',(x,y,-.419+r),parent=a,rot=(0,pi/2,rad(t)))
        def snap(r,z,t,k):
            return r*(1+.054*sin(t*4+i)),z+.0019*sin(3*t+i)+.0011*cos(5*t)
        turn('Chalk',O,[(r*.76,-L/2),(r,-L/2+.0023),(r,L/2-.001),(r*.9,L/2)],'white' if i not in (3,4) else 'chalk',q,N=13,warp=snap)
    for i in range(N_CHALK_DUST):
        x=R.choice([R.uniform(-.292,.072),R.uniform(-.299,.25)])
        y=R.uniform(-.063,-.013)
        z=-.418 if i%3 else -.4101
        ball('Chalk crumbs',(x,y if i%3 else -.067,z),(.0032*R.random()+.0007,.00185,R.uniform(.00062,.0021)),'white' if i%3 else 'chalk',a,N=6)
        if i%2==0:
            mark('Chalk powder',(x,-.07215,-.414-R.random()*.005),R.uniform(.002,.012),.0016,'paper' if i%4 else 'chalk',a,steps=7)
    frame_repairs(a)
    R.setstate(keep)
    # Advance the original 4 sticks and 56 crumbs so the rest of the stall
    # keeps the round-one arrangement, independent of the new debris above.
    for _ in range(4*2+56*3):R.random()
    rag(a)
    chalk_tether(a)
    rail_clip(a)

def rag(a):
    # Draped duster pinned to the chalk trough by the raised lip
    nx,ny=31,41
    pts=[];ds=[]
    for t in np.linspace(0,1,ny):
        for u in np.linspace(-1,1,nx):
            drape=max(0,(t-.37)/.63)
            x=.168+u*(.076-.011*drape)+.027*drape+.004*sin(u*7+t*8)
            ripples=.008*sin(u*11+t*2)+.004*sin(u*18-t*4)+.0021*cos(u*24+t*6)
            y=-.019-min(.058,t*.16)-.004*sin(pi*t)+drape*(ripples-.009)
            z=-.416+.018*min(1,t/.34)-drape*(.124+.025*u+.007*cos(u*7))+(1-drape)**2*(.68*ripples+.004*cos(t*16))
            pts.append((x,y,z))
            ds.append((-.021*drape**1.7,-.012*drape*sin(u*3),.013*drape**1.7))
    o=sheet('Linen duster',pts,nx,ny,'linen',a,.002)
    for c in ['maroon','navy']:o.data.materials.append(mats[c])
    for p in o.data.polygons:
        u=p.index%(nx-1)
        if u in (1,4,25,28):p.material_index=1
        if u in (3,26):p.material_index=2
    flex(o,ds,2)

def market_frame_finish():
    # Remnants of the old green paint left between strips of raw oak.
    for key,grain in [('Rail oak',(1,6,12)),('Post oak',(13,6,1))]:
        bs=surface(key,(.328,.163,.058),.448,0,(.053,.022,.009),17,grain,.00031)
        nt=mats[key].node_tree
        raw=bs.inputs['Base Color'].links[0].from_socket
        aged=nt.nodes.new('ShaderNodeTexNoise');aged.location=(-950,681)
        pos=nt.nodes.get('Texture Coordinate')
        mul=nt.nodes.new('ShaderNodeVectorMath');mul.operation='MULTIPLY'
        mul.inputs[1].default_value=[.8*g**.77 for g in grain]
        nt.links.new(pos.outputs['Object'],mul.inputs[0]);nt.links.new(mul.outputs[0],aged.inputs['Vector'])
        for name,value in [('Scale',13),('Detail',6),('Roughness',.729),('Distortion',.52)]:aged.inputs[name].default_value=value
        ramp=nt.nodes.new('ShaderNodeValToRGB');ramp.location=(-681,635)
        ramp.color_ramp.elements[0].position=.533
        ramp.color_ramp.elements[1].position=.557
        nt.links.new(aged.outputs[0],ramp.inputs[0])
        mix=nt.nodes.new('ShaderNodeMixRGB');mix.location=(-342,550)
        mix.inputs[2].default_value=(.045,.113,.084,1)
        nt.links.new(ramp.outputs[0],mix.inputs[0]);nt.links.new(raw,mix.inputs[1]);nt.links.new(mix.outputs[0],bs.inputs['Base Color'])

def chalk_tether(a):
    # The last stub stays on a piece of tarred cotton at the mended stile.
    rod('Eye bolt',(-.343,-.018,.093),(-.343,-.048,.093),.0033,'iron',a,N=12)
    ring('Eye',(-.343,-.048,.093),.009,.0026,'brass',a,FR,N=20,k=6)
    b=obj('Loose chalk',(-.343,-.049,.085),parent=a)
    path=[(.002*sin(t*7),.002*cos(t*6),-.253*t) for t in np.linspace(0,1,18)]
    tube('Cord',path,.00162,'rope',b)
    for sign in [-1,1]:
        tube('Knot',[(0,0,-.243),(sign*.006,0,-.252),(sign*.008,0,-.259),(sign*.009,0,-.274)],.00144,'rope',b,N=6)
    turn('Chalk stub',(0,0,-.273),[(.004,-.053),(.0075,-.048),(.008,-.037),(.008,.019),(.007,.022)],'white',b,N=14)
    for i in range(6):
        ring('Whipping',(0,0,-.274+i*.003),.0087,.00177,'rope',b,(.08,.14*sin(i),0),16,k=5)
    tube('Knot tail',[(.008,0,-.269),(.014,0,-.275),(.013,-.003,-.301),(.018,-.002,-.307)],.0015,'rope',b,N=6)
    for f in range(-3,124,2):
        g=wave(f-3)
        b.rotation_euler=(.014*sin(.34*f+.08)+.013*g,.039+.059*sin(f*.369)+.137*g+.04*sin(.23*f),.345*sin(f*.27))
        b.keyframe_insert('rotation_euler',frame=f)

def rail_clip(a):
    """Spring clip on top rail with the torn corner of the previous lot slip."""
    b=obj('Spring clip',(.237,0,.455),parent=a,rot=yaw(-3))
    plate('Torn chit',[(-.037,-.012),(.051,-.014),(.056,-.038),(.05,-.036),(.047,-.041),(.04,-.039),(.033,-.049),(.027,-.047),(.025,-.052),(.02,-.051),(.008,-.059),(-.002,-.047),(-.016,-.045),(-.028,-.048),(-.032,-.04)],.0012,'greaseproof',b,(0,-.018,0),(pi/2,.08,0),.00019)
    typeface('Lot mark','14',(.035,-.019,-.028),.021,'maroon',b,(pi/2,.11,0))
    for s in [-1,1]:
        y=.008+.03*s
        box('Clip jaw',(0,y,-.017),(.054,.003,.028),'iron',b,.0011)
        rod('Rolled edge',(-.027,y,-.031),(.027,y,-.031),.0032,'tin',b,12)
        tube('Spring handle',[(-.019,y,-.004),(-.019,y+s*.004,.017),(-.016,y+s*.007,.024),(-.011,y+s*.008,.027),(.012,y+s*.008,.027),(.017,y+s*.007,.025),(.019,y+s*.003,.018),(.019,y,-.004)],.0021,'steel',b,N=8)
        plate('Spring',[(-.024,-.002),(.024,-.002),(.021,.008),(-.022,.008)],.003,'iron',b,(0,y,0),FR,.00062)
    box('Clip back',(0,.008,.006),(.044,.061,.003),'iron',b,.0014)
    for x in [-.017,.017]:
        screw((x,-.024,-.014),b,.0033,'tin')

def balance():
    a=obj('Balance',base.DIAL,rot=yaw(-4))
    surface('ivory',(.78,.72,.566),.47,.01,(.552,.46,.308),19,relief=.000047)
    surface('nickel',(.669,.713,.735),.175,.926,(.263,.283,.263),12,(1,1,10),.000031)
    surface('lacquer',(.578,.061,.027),.245,.3,(.294,.017,.012),41,coat=.45)
    surface('indicator',(.71,.064,.027),.245,.28)
    surface('linen paint',(.698,.608,.439),.23,.123,(.343,.298,.215),8,relief=.000071,coat=.19)
    foot(a)
    housing(a)
    chips_on_scale(a)
    dial(a)
    glass_wear(a)
    inspection(a)
    needle=pointer(a)
    pan=weigh_pan(a)
    for f in range(-1,123):
        # Ring down after a sale. Two little kicks as the squalls hit the pan.
        wind=sum(exp(-((f-t-2)/9)**2)*sin((f-t)*.81) for t in base.GUSTS)
        q=.31*exp(-f/23)*sin(.568*f+.36)+.064*wind+.019*sin(f*.686)+.014*sin(f*.31+.7)+.026*sin(.429*f+.92)
        needle.rotation_euler.y=q+.012
        needle.keyframe_insert('rotation_euler',index=1,frame=f)
        pan.rotation_euler.y=q*.105+.0046*sin(f*.544+.41)*exp(-f/70)
        pan.rotation_euler.x=.011*sin(.37*f+.69)*exp(-f/29)+.0065*wind-.003
        pan.keyframe_insert('rotation_euler',frame=f)
        pan.location.z=base.SCALE_PAN_Z-base.DIAL[2]-.0016*sin(f*.47)*exp(-f/28)
        pan.keyframe_insert('location',index=2,frame=f)

def foot(a):
    # Cast skirt with pinstripe and original rubber isolators
    for x in (-.179,.179):
        for y in (.071,.292):
            if x<0 and y<.1:
                cyl('Packing',(x,y,-.317),.036,.028,'wood',a,N=8,b=.0024)
                ring('Patch',(x,y,-.313),.036,.0021,'copper',a,N=24)
            else:
                cyl('Foot',(x,y,-.317),.033,.029,'rubber',a,N=24,b=.003)
                ring('Foot ferrule',(x,y,-.308),.033,.0024,'tin',a,N=24,k=5)
    box('Base',(0,.181,-.291),(.474,.315,.039),'iron',a,.014)
    box('Rebate',(0,.181,-.282),(.475,.317,.024),'steel',a,.011)
    box('Cast skirt',(0,.181,-.268),(.471,.311,.036),'china',a,.016)
    box('Silk line',(0,.181,-.252),(.436,.289,.008),'maroon',a,.0038)
    box('Plinth',(0,.181,-.246),(.437,.289,.022),'china',a,.0103)
    for x in [-.196,.196]:
        for y in [.061,.298]:
            cyl('Coach bolt',(x,y,-.233),.009,.005,'tin',a,N=6)
            screw((x,y,-.229),a,.006,'iron',O)
        screw((x,.025,-.269),a,.0068,'brass')
    box('Plate',(0,.024,-.265),(.141,.004,.026),'brass',a,.0011)
    typeface('Serial','No   3  6  1  0  7   A',(0,.0216,-.264),.017,'ink',a,stretch=.851)
    for x in [-.061,.061]:screw((x,.021,-.266),a,.0032,'iron')
    for i,(x,z,w) in enumerate([(-.18,-.276,.015),(-.153,-.277,.007),(.094,-.265,.012),(.137,-.269,.006),(.203,-.266,.011),(-.122,-.263,.004),(-.079,-.27,.004)]):
        mark('Chip',(x,.0251,z),w,.006,'rust',a)
        mark('Exposed iron',(x,.02478,z),w*.72,.004,'iron',a)
    for i in range(19):
        mark('Nicks',(R.uniform(-.193,.193),R.uniform(.055,.185),-.2349),R.uniform(.001,.011),.0024,'lead' if i%2 else 'rust',a,O)

def housing(a):
    # Pressed spine, pintle and black oil seal
    box('Pillar',(0,.184,-.05),(.283,.237,.388),'china',a,.055)
    box('Lower step',(0,.187,-.215),(.339,.259,.051),'china',a,.022)
    box('Top step',(0,.179,.125),(.218,.207,.068),'china',a,.028)
    turn('Column',(0,.163,.139),[(.1,0),(.099,.015),(.079,.021),(.066,.038),(.064,.046),(.05,.057),(.05,.065)],'china',a,N=56)
    for z,r,m in [(.202,.056,'iron'),(.211,.053,'steel'),(.221,.047,'rubber')]:
        cyl('Collar',(0,.163,z),r,.012,m,a)
    cyl('Stem',(0,.163,.25),.034,.086,'nickel',a,N=44)
    for s in [-1,1]:
        x=.158*s
        for z in [-.174,-.156,-.138,-.12]:
            box('Vent',(s*.141,.207,z),(.002,.077,.007),'iron',a,.00082)
        cyl('Trim nut',(x,.199,-.098),.024,.041,'steel',a,rot=(0,pi/2,0))
        cyl('Trim cap',(s*.18,.199,-.098),.026,.009,'iron',a,(0,pi/2,0),N=10)
    turn('Dial case',O,[(.148,-.137),(.168,-.131),(.194,-.101),(.204,-.08),(.211,-.049),(.211,-.028),(.205,-.014),(.194,-.01)],'china',a,FR,104)
    for y,r,t,m in [(.012,.2,.006,'maroon'),(.022,.207,.004,'linen paint'),(.035,.21,.0017,'brass'),(.084,.203,.003,'steel')]:
        ring('Stepped rim',(0,y,0),r,t,m,a,FR,104,7)
    # Cut in along -Y to sit in the case
    turn('Outer bezel',O,[(.197,-.022),(.208,-.014),(.212,-.006),(.211,.002),(.206,.008),(.20,.012),(.194,.013),(.189,.011),(.187,.007),(.187,-.005)],'nickel',a,FR,128,cap=False)
    ring('Hairline',(0,-.012,0),.195,.0012,'iron',a,FR,120,5)
    ring('Seal',(0,-.005,0),.187,.0022,'rubber',a,FR,120,6)
    for i in range(8):
        ang=(i+.5)*tau/8
        x,z=.201*cos(ang),.201*sin(ang)
        screw((x,-.0115,z),a,.0039,'brass' if i!=5 else 'iron')
        if i in [2,5,6,7]:
            for j in range(5):
                mark('Oxide',(x+R.uniform(-.005,.005),-.01219,z+R.uniform(-.004,.004)),.0017,.002,'rust',a)
    # Zero adjuster, serrated wheel on the case
    cyl('Wheel spindle',(0,.046,.212),.012,.042,'brass',a)
    cyl('Wheel',(0,.046,.235),.027,.018,'iron',a,N=36,b=.0018)
    for j in range(23):
        phi=j*tau/23
        cyl('Knurl',(.026*sin(phi),.046+.026*cos(phi),.235),.0018,.017,'iron',a,N=6,b=0)
    screw((0,.046,.244),a,.007,'brass',O)

def dial(a):
    # Printed divisions plus a red quarter-pound register
    face_print=cyl('Dial',(0,.003,0),.195,.006,'ivory',a,FR,112)
    for r,t,m in [(.116,.00068,'maroon'),(.111,.00036,'maroon'),(.181,.00088,'ink'),(.152,.00055,'ink')]:
        ring('Rule',(0,-.0001,0),r,t,m,a,FR,N=112,k=4)
    v=[];faces=[]
    for i in range(N_TICKS):
        t=tau*i/N_TICKS
        l,w= ((.031,.00198) if i%16==0 else (.017,.00134) if i%8==0 else (.016,.00122) if i%4==0 else (.013,.00112) if i%2==0 else (.009,.00069))
        faces.append(tuple(range(len(v),len(v)+4)))
        for x,y in [(-w,.181-l),(w,.181-l),(w,.181),(-w,.181)]:
            v.append((y*sin(t)+x*cos(t),-.00025,y*cos(t)-x*sin(t)))
    mesh('Ounce scale',v,faces,'ink',a)
    for i in range(N_NUMBERS):
        t=i*tau/N_NUMBERS
        o=typeface('Pounds',str(i),(.135*sin(t),-.00042,.135*cos(t)),.041,'ink' if i else 'maroon',a,stretch=.917)
        o.data.offset=.00082
        for j in [4,8,12]:
            u=t+tau*j/N_TICKS
            o=typeface('Ounces',str(j),(.1588*sin(u),-.00052,.1588*cos(u)),.0125,'maroon',a,stretch=.84)
    for s in [-1,1]:
        for dz in [0,.0054]:
            box('Keyline',(s*.076,-.00041,.050+dz),(.036,.0003,.0013),'maroon',a,b=0)
        screw((s*.097,-.001,-.007),a,.0043,'brass')
    for z,h,word,m in ((.079,.012,'WARRANTED','maroon'),(.051,.024,'T R A D E','ink'),(.027,.012,'S P R I N G    B A L A N C E','ink'),(-.053,.014,'TO  WEIGH','ink'),(-.073,.022,'12 LB  x  1 OZ','maroon'),(-.094,.0088,'ENGLAND','ink')):
        o=typeface('Register',word,(0,-.0004,z),h,m,a,stretch=.932)
        o.data.offset=.00023
    # Watermark, mark of the weights inspector, a few spots of foxing
    for r in [.013,.017]:
        ring('Proof',(-.067,-.00054,-.046),r,.00062,'maroon',a,FR,32,4)
    typeface('Checked','76',(-.067,-.00051,-.046),.019,'maroon',a,(pi/2,.21,0))
    for i in range(70):
        t=R.uniform(0,tau)
        d=R.uniform(.16,.187) if i>21 else R.uniform(.04,.15)
        mark('Foxing',(d*sin(t),-.0003,d*cos(t)),R.uniform(.00026,.0017),R.uniform(.00027,.00161),'greaseproof',a,steps=7)
    # Thin front reflection with very light absorption so the face is visible.
    bs=surface('Glazing',(.447,.538,.513),.13,.32,(.28,.277,.238),23,relief=.000022)
    nt=mats['Glazing'].node_tree
    mix=nt.nodes.new('ShaderNodeMixShader')
    clear=nt.nodes.new('ShaderNodeBsdfTransparent')
    mix.inputs[0].default_value=.12
    nt.links.new(clear.outputs[0],mix.inputs[1]);nt.links.new(bs.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    cover=turn('Curved glass',O,[(.187,.007),(.157,.011),(.091,.017),(.026,.019),(.0001,.0192)],'Glazing',a,FR,N=104,cap=False)
    cover.visible_shadow=False
    dial_age(a,face_print,cover,mix)

def pointer(a):
    o=obj('Pointer',O,parent=a)
    plate('Lacquered needle',[(-.002,-.046),(-.012,-.037),(-.011,-.03),(-.005,-.023),(-.004,.116),(-.002,.158),(0,.181),(.002,.157),(.004,.117),(.005,-.023),(.011,-.03),(.012,-.037),(.002,-.046)],.0025,'indicator',o,(0,-.0063,0),FR,.00062)
    cyl('Countermass',(0,-.007,-.034),.009,.006,'lacquer',o,FR,N=24)
    cyl('Bob',(0,-.01,-.034),.006,.0012,'brass',o,FR,N=20)
    cyl('Boss',(0,-.006,0),.017,.009,'iron',a,FR)
    ring('Retainer',(0,-.01,0),.015,.002,'brass',a,FR,32,6)
    cyl('Nut',(0,-.011,0),.010,.005,'brass',a,FR,N=6)
    screw((0,-.015,0),a,.006,'iron')
    return o

def weigh_pan(a):
    q=obj('Weigh pan',(0,.163,base.SCALE_PAN_Z-base.DIAL[2]),parent=a)
    cyl('Pan shoe',(0,0,-.053),.083,.016,'iron',q,N=48,b=.003)
    ring('Solder',(0,0,-.049),.081,.003,'tin',q,N=44)
    for s in [-1,1]:
        rod('Brace',(0,0,-.057),(s*.162,0,-.038),.011,'iron',q)
        cyl('Pan lever',(s*.147,0,-.041),.021,.014,'brass',q,N=20)
    # Rolled unequal rim, spun pan and a handful of droplets on it
    def ding(r,z,t,k):
        d=max(0,r-.136)
        return (r-d*(.009*sin(t*5)+.005*sin(14*t+.7)),z+d*(.024*sin(t*4-.1)+.009*sin(t*11+2)+.059*sin(t)-.031*exp(-((t%tau-5.03)/.103)**2)-.021*exp(-((t%tau-3.968)/.082)**2)))
    pr=[(.062,-.048),(.103,-.047),(.138,-.043),(.169,-.036),(.191,-.027),(.213,-.015),(.239,.004),(.259,.027),(.27,.034),(.277,.034),(.28,.037),(.279,.041),(.275,.043),(.266,.04),(.256,.031),(.234,.007),(.211,-.011),(.189,-.023),(.167,-.032),(.135,-.039),(.102,-.043),(.063,-.044)]
    o=turn('Pressed steel',O,pr,'steel',q,N=116,ratio=.656,warp=ding)
    o.data.materials.append(mats['nickel'])
    for face in o.data.polygons:
        if face.index//116 in [7,8,9,10,11,12,13]:face.material_index=1
    for j in range(N_PAN_DROPS):
        t=R.uniform(-pi,0)
        i=R.choice([6,7,8])
        r,z=ding(*pr[i],t,i)
        ball('Pan drip',(r*cos(t),r*.656*sin(t),z-.0008),(.0025,.0029,R.uniform(.002,.006)),'drip',q,N=8)
    # The lip was spun over a mandrel. Shallow crescents pick up grazing light.
    for i in (6,8,9,11,12):
        path=[]
        for t in np.linspace(0,tau,104):
            r,z=ding(*pr[i],t,i)
            path.append((r*cos(t),.656*r*sin(t),z-.00024))
        tube('Turned lip',path,.00068 if i!=9 else .00104,'nickel' if i%2 else 'lead',q,N=6)
    for j in range(26):
        i=R.randrange(3,8)
        t=R.uniform(-2.8,-.2)
        path=[]
        for u in np.linspace(t,t+R.uniform(.052,.28),8):
            r,z=ding(*pr[i],u,i)
            path.append((r*cos(u),r*.656*sin(u),z-.00013))
        tube('Scored steel',path,.00038,'lead' if j%3 else 'edge',q,N=5)
    pan_residue(q,pr,ding)
    return q

def inspection(a):
    # Lead trade seal crimped to the case, with last autumn's stiff paper check.
    x,y,z=.213,.043,.048
    cyl('Seal bolt',(x,y,z),.008,.034,'brass',a,(0,pi/2,0),N=16)
    ring('Bolt loop',(x+.018,y,z),.011,.0027,'iron',a,FR,20,6)
    q=obj('Seal wire',(x+.018,y,z-.01),parent=a)
    path=[(0,0,0),(.003,0,-.009),(.003,0,-.028),(-.001,0,-.043),(.001,0,-.055),(.006,0,-.063)]
    tube('Wire',path,.00144,'copper',q,N=6)
    tube('Wire return',[(a0+.0032*sin(j*2.5),u-.001,b) for j,(a0,u,b) in enumerate(path)],.0011,'brass',q,N=6)
    cyl('Lead seal',(.004,0,-.058),.014,.009,'tin',q,FR,24,.00171)
    typeface('Stamp','41',(.004,-.00473,-.058),.0162,'lead',q)
    ring('Lead lip',(.004,-.0043,-.058),.012,.001,'lead',q,FR,N=22,k=5)
    # Repair tag. Slightly different lag to its seal and the loose receipt.
    b=obj('Test ticket',(.004,.006,-.06),parent=q,rot=(0,-.053,.069))
    shape=[(-.026,-.009),(-.012,.004),(.013,.004),(.026,-.007),(.026,-.078),(.017,-.077),(.013,-.074),(.01,-.079),(-.026,-.078)]
    plate('Trade ticket',shape,.0012,'greaseproof',b,O,FR,.00036)
    ring('Eyelet',(0,-.0009,-.006),.005,.0018,'brass',b,FR,N=14,k=5)
    for z0 in [-.019,-.061,-.069]:
        box('Rule',(0,-.00079,z0),(.042,.00018,.00081),'maroon',b,0)
    typeface('Stamp','TESTED',(0,-.00097,-.027),.0111,'ink',b,stretch=.93)
    for r in [.012,.015]:
        ring('Ink',(0,-.00087,-.045),r,.00081,'maroon',b,FR,N=24,k=4)
    typeface('Year','76',(0,-.00093,-.045),.019,'maroon',b,(pi/2,.152,0))
    for i in range(7):
        mark('Stain',(R.uniform(-.021,.021),-.00114,R.uniform(-.074,-.02)),.0016,.0019,'rust',b,steps=8)
    for f in range(0,126,2):
        q.rotation_euler=(.031*sin(.44*f),-.174+.081*sin(.319*f)+.089*wave(f),.025*sin(.37*f))
        q.keyframe_insert('rotation_euler',frame=f)
        b.rotation_euler=(.02*sin(.366*f)-.124*wave(f),-.087+.087*sin(.431*f)+.232*wave(f-2),.11+.16*sin(.415*f)+.293*wave(f-2))
        b.keyframe_insert('rotation_euler',frame=f)

def glass_wear(a):
    # Flecks of brine caught on the lower edge and two fine hairline scratches.
    for i in range(26):
        t=R.uniform(-2.98,-.03)
        r=.182-.034*R.random()**3
        x,z=r*cos(t),r*sin(t)
        y=-.007-(.187-r)*.131
        ball('Salt fleck',(x,y-.00043,z),(.00113,.00071,.00133),'greaseproof' if i%5==0 else 'drip',a,N=7)
    for i in range(5):
        t=(-2.6 if i<3 else -.73)+.052*(i%3)
        path=[]
        for eta in np.linspace(0,1,6):
            angle=t+eta*.136
            d=.155+.022*eta
            path.append((cos(angle)*d,-.00748-(.187-d)*.131,sin(angle)*d))
        tube('Scuff',path,[.00012,.00025,.00036,.00024,.00021,.0001],'tin',a,N=5)

def mug():
    surface('wet grounds',(.181,.113,.041),.21,.043,(.071,.039,.014),29)
    a=obj('Mug',base.MUG_RIM,rot=yaw(-12))
    tea_box(a)
    surface('enamel',(.667,.718,.678),.183,.012,(.44,.417,.315),20,relief=.000036,coat=.27)
    surface('ultramarine',(.034,.11,.237),.186,.17,(.017,.044,.072),28,relief=.000046,coat=.31)
    surface('stain',(.387,.19,.067),.31,.12,(.144,.052,.011),69)
    surface('tag',(.563,.089,.045),.51,.025,(.421,.049,.027),51)
    surface('tea shine',(.078,.024,.006),.057,.13,(.022,.006,.001),20,relief=.000085,coat=.12)
    def chip(r,z,t,i):
        f=sum(exp(-(((t%tau-q)/.115)**2)) for q in (4.284,5.446))
        return r-.0012*f*(z>-.012),z-min(1,max(0,(z+.009)/.009))*.0023*f
    pr=[(.034,-.117),(.043,-.117),(.045,-.115),(.045,-.112),(.044,-.109),(.048,-.025),(.0487,-.006),(.051,-.0045),(.051,-.001),(.049,0),(.046,-.0008),(.045,-.004),(.045,-.009),(.0435,-.042),(.041,-.107),(.037,-.111)]
    o=turn('Beaker',O,pr,'enamel',a,N=96,warp=chip)
    o.data.materials.append(mats['ultramarine']);o.data.materials.append(mats['iron'])
    for face in o.data.polygons:
        k,j=divmod(face.index,96)
        if k in (6,7,8,9,10,1):
            face.material_index=2 if j in (64,65,66,82,83,84) else 1
    tube('Handle',[(.044+.039*cos(i*pi/24),0,-.056+.037*sin(i*pi/24)) for i in range(-12,13)],.0074,'enamel',a,14)
    for z in [-.019,-.093]:
        ball('Lug',(.0455,0,z),(.006,.011,.01),'enamel',a,N=12)
    for z,r,h in [(-.039,.04759,.009),(-.047,.04723,.0022),(-.099,.04467,.002)]:
        turn('Cobalt band',O,[(r-.0002,z-h/2),(r+.00022,z+h/2)],'ultramarine',a,N=76,cap=False)
    for t in [4.284,5.446]:
        for j in range(12):
            ang=t+R.uniform(-.128,.116)
            z=R.uniform(-.011,-.003)
            r=.0487-.0011*exp(-((t-ang)/.11)**2)
            mark('Shattered glaze',(r*cos(ang),r*sin(ang),z),R.uniform(.00071,.0031),R.uniform(.001,.0034),'rust' if j%3 else 'iron',a,(pi/2+.03,0,ang+pi/2),9)
    for k in range(15):
        t=R.uniform(2.3,5.8)
        z=R.choice([-.111,-.036,-.104])+R.uniform(-.002,.002)
        r=.04423+.05*(z+.109)
        mark('Scuff',(r*cos(t),r*sin(t),z),.0017,.0011,'iron' if k%3 else 'rust',a,(pi/2+.043,0,t+pi/2),9)
    tea(a)
    spoon(a)
    cup_transfer(a)

def tea_box(a):
    # Upturned small wood box with rusty pins and a faded strip of old paint
    box('Tea block',(0,.011,-.17),(.2,.176,.094),'wood',a,.006)
    box('Tea block lid',(0,.011,-.123),(.202,.179,.014),'beech',a,.002)
    for x in [-.087,.085]:
        for z in [-.197,-.144]:
            screw((x,-.077,z),a,.0045,'iron')
            mark('Rust weep',(x,-.0772,z-.005),.003,.007,'rust',a)
    for y in [-.065,.085]:
        for z in [-.197,-.144]:screw((.1,y,z),a,.0036,'rust',(0,pi/2,0))
    box('Label',(0,-.078,-.172),(.122,.002,.045),'maroon',a,.00072)
    typeface('Stencil','No.  14',(0,-.0794,-.17),.031,'paper',a)
    for i in range(13):
        mark('Worn paint',(R.uniform(-.059,.06),-.0795,R.uniform(-.191,-.151)),.0032,.0015,'wood',a)
    for i in range(4):
        y=.03+i*.014
        mark('Spill',(R.uniform(-.047,.072),y,-.1159),.0211,.0121,'wet grounds',a,O)
    for j in range(17):
        t=R.uniform(pi/2,2*pi)
        r=R.uniform(.046,.051)
        mark('Ring stain',(r*cos(t),r*sin(t),-.1158),.0053,.003,'wet grounds',a,O,10)

def tea(a):
    turn('Hot tea',O,[(.044,-.027),(.045,-.009),(.0448,-.0048),(.0431,-.0065),(.041,-.007),(.012,-.0071)],'tea shine',a,N=76)
    for i in range(N_TEA_BUBBLES):
        t=R.choice([2.6,1.5,4.8])+R.uniform(-.47,.37)
        r=R.uniform(.0389,.0437)
        size=R.uniform(.00048,.0018)
        ball('Tea froth',(r*cos(t),r*sin(t),-.00673), (size,size,size*.68),'stain' if i%3 else 'drip',a,N=7)
    # Loose paper tea-bag tag over the left shoulder of the cup.
    tube('Cotton thread',[(-.029,-.022,-.0074),(-.042,-.018,-.001),(-.048,-.018,.00044),(-.052,-.018,-.002),(-.054,-.018,-.024),(-.058,-.018,-.041),(-.061,-.018,-.054)],.00062,'white',a,6)
    tag=obj('Teabag tab',(-.061,-.018,-.054),parent=a,rot=(0,.17,.0))
    plate('Tag',[(-.011,0),(-.006,.005),(.006,.005),(.011,0),(.011,-.023),(-.011,-.023)],.0006,'tag',tag,O,FR,.00018)
    box('Staple',(0,-.00041,0),(.009,.0006,.0014),'tin',tag,b=0)
    typeface('Blend','TEA',(0,-.0005,-.012),.009,'paper',tag)
    for frame in range(0,124,3):
        g=wave(frame-3)
        tag.rotation_euler=(.116*sin(frame*.36),.137+g*.502+.084*sin(.42*frame),.09+.256*sin(frame*.38)+g*.494)
        tag.keyframe_insert('rotation_euler',frame=frame)

def spoon(a):
    o=obj('Teaspoon',(-.047,-.058,-.115),parent=a,rot=yaw(-4))
    turn('Spoon bowl',O,[(.004,-.001),(.012,.001),(.018,.003),(.023,.007),(.0225,.008),(.0175,.004),(.0115,.002),(.004,0)],'nickel',o,N=32,ratio=.657)
    plate('Spoon handle',[(.019,-.005),(.029,-.003),(.072,-.004),(.119,-.008),(.127,-.006),(.132,0),(.127,.006),(.119,.008),(.072,.004),(.029,.003),(.019,.005)],.0024,'nickel',o,(0,0,.0065),(0,.046,0),.00085)
    ball('Stale tea',(0,0,.0018),(.013,.008,.00083),'tea',o,N=10)

def tap():
    # Bronze bibcock projects from a built-up galvanised swan-neck.
    # Local +Y is upstream. All profiles for the nose finish at zero.
    l,r,f,b=base.TAP_RECT
    x,y,z=base.TAP_NOSE
    angle=rad(14)
    length=min(.486,(x-l-.099)/sin(angle))
    a=obj('Bib tap',base.TAP_NOSE,rot=(0,0,angle))
    surface('gunmetal',(.571,.339,.107),.32,.694,(.088,.047,.018),58,relief=.00053)
    surface('oxide',(.142,.325,.27),.57,.27,(.03,.061,.049),123,relief=.00051)
    surface('tape',(.24,.119,.046),.46,0,(.051,.032,.017),72,(1,1,9),.00016)
    surface('zinc',(.444,.455,.413),.33,.743,(.174,.179,.169),79,relief=.00035)
    surface('solder',(.282,.274,.228),.36,.662,(.069,.074,.062),140)
    surface('Nozzle',(.61,.389,.135),.259,.733,(.112,.077,.029),83,relief=.00031)
    bronze_decay('gunmetal',.543)
    bronze_decay('Nozzle',.517)
    riser(a,length,z-base.FLOOR_Z)
    pipe_binding(a,length)
    faucet(a)
    washup(a,length)

def riser(a,L,H):
    h=.082
    # Flanged socket and a pair of reducer unions
    turn('Socket',(0,L,-H),[(.091,0),(.092,.013),(.086,.019),(.06,.019),(.051,.028),(.045,.038),(.04,.069),(.041,.078),(.036,.083)],'iron',a,N=48)
    for i in range(6):
        t=tau*i/6
        x,y=.072*cos(t),L+.072*sin(t)
        cyl('Washer',(x,y,.02-H),.014,.003,'tin',a,N=18)
        cyl('Holding down bolt',(x,y,.026-H),.01,.011,'rust',a,N=6)
        screw((x,y,.032-H),a,.006,'iron',O)
    cyl('Stand pipe',(0,L,(h-H)/2),.0256,h+H,'zinc',a,N=36)
    for i,(z,m) in enumerate([(-H+.154,'rust'),(-H+.741,'zinc'),(-.062,'solder')]):
        turn('Union',(0,L,z),[(.031,-.053),(.035,-.049),(.035,-.039),(.032,-.037),(.032,.037),(.035,.039),(.035,.049),(.031,.053)],m,a,N=32)
        cyl('Nut',(0,L,z),.041,.025,'iron' if i==2 else 'tin',a,yaw(12+i*15),8,.0017)
        for j in [-1,1]:
            ring('Thread',(0,L,z+j*.055),.026,.0017,'rust',a,N=28,k=5)
        for j in range(7):
            t=R.uniform(3,5)
            d=R.uniform(.008,.061)
            tube('Run',[(.02534*cos(t+.024*sin(k)),L+.02534*sin(t+.024*sin(k)),z-.054-d*k/4) for k in range(5)],[.0024,.00142,.00094,.00042,.00019],'rust' if j%2 else 'solder',a,5)
    # Waxed tape dragged around a leaking fitting
    for i in range(7):
        cyl('Tape',(0,L,-.271+i*.009),.0267+.00048*sin(3*i),.014,'tape',a,(.1*sin(i*.41),-.04-.093*cos(i*.58),0),N=28)
    tube('Tape end',[(-.023,L-.013,-.220),(-.027,L-.024,-.225),(-.033,L-.02,-.228)],.0044,'tape',a)
    # Sleeve and threaded rolled elbow
    path=[(0,L,-.012),(0,L,h-.042)]+[(0,L-.042+.042*cos(t),h-.042+.042*sin(t)) for t in np.linspace(.12,pi/2,10)]+[(0,L-.089,h)]
    tube('Elbow',path,.032,'tin',a,20)
    rod('Reach',(0,L-.057,h),(0,.185,h),.0246,'zinc',a,28)
    for y,d in [(L-.085,.037),(.245,.032),(.205,.036)]:
        cyl('Female union',(0,y,h),d,.027,'tin' if y>.21 else 'gunmetal',a,FR,N=32,b=.003)
    cyl('Throat',(0,.216,h),.037,.026,'iron',a,FR,8,.0011)
    for j in range(8):
        ring('Thread',(0,.264+j*.0035,h),.025,.0012,'solder',a,FR,26,4)
    for j in range(8):
        t=R.uniform(2,5)
        x,y=.0256*cos(t),L+.0256*sin(t)
        ball('Zinc blister',(x,y,R.uniform(-.401,-.15)),(.0021,.0022,.0055),'rust',a,N=8)

def faucet(a):
    h=.082
    y=.118
    # Forged body, curved outlet and hose tail
    pr=[(.022,-.096),(.026,-.068),(.033,-.041),(.041,-.027),(.044,-.012),(.043,.009),(.038,.026),(.028,.049),(.023,.064)]
    turn('Valve body',(0,y,h),pr,'gunmetal',a,FR,N=48)
    cyl('Supply nut',(0,.182,h),.034,.027,'brass',a,FR,6,.002)
    path=[(0,.072,h),(0,.046,h)]
    path+=[(0,.044-.044*sin(t),h-.044+.044*cos(t)) for t in np.linspace(.07,pi/2,14)]
    path+=[(0,0,.014)]
    tube('Spout',path,.022,'gunmetal',a,24)
    turn('Nozzle',O,[(.019,0),(.022,.003),(.023,.008),(.02,.012),(.022,.016),(.019,.02),(.023,.023),(.024,.029),(.022,.033)],'Nozzle',a,N=40)
    cyl('Opening',(0,0,.00001),.014,.00017,'rubber',a,N=24,b=0)
    for z in [.01,.018,.028]:
        ring('Lime',(0,0,z),.0215,.0021,'patina' if z>.017 else 'solder',a,N=36,k=5)
    turn('Bonnet',(0,y,h),[(.025,.002),(.032,.023),(.036,.032),(.036,.039),(.031,.043),(.029,.053),(.022,.062),(.018,.067),(.019,.078)],'gunmetal',a,N=44)
    cyl('Gland',(0,y,h+.046),.037,.013,'brass',a,yaw(24),6,.0013)
    cyl('Spindle',(0,y,h+.092),.012,.058,'brass',a,N=28)
    cyl('Packing nut',(0,y,h+.077),.023,.014,'gunmetal',a,yaw(18),6,.001)
    for i in range(5):
        ring('Stem thread',(0,y,h+.089+i*.004),.012,.0013,'solder',a,N=22,k=4)
    for i,(z,r) in enumerate([(.154,.018),(.116,.036),(.141,.025)]):
        ring('Oxide',(0,y,z),r,.0019,'oxide',a,N=32,k=5)
    # Heavy T-headed stopcock, worn down to bright metal at the ends
    b=obj('T handle',(0,y,h+.127),parent=a,rot=yaw(-29))
    turn('Tap bar',O,[(.009,-.094),(.015,-.092),(.018,-.085),(.018,-.077),(.015,-.066),(.011,-.048),(.013,-.019),(.016,.001),(.013,.019),(.011,.051),(.015,.07),(.018,.076),(.018,.085),(.015,.092),(.006,.094)],'brass',b,(0,pi/2,0),N=32)
    turn('Hub',O,[(.016,-.024),(.021,-.019),(.024,-.006),(.024,.012),(.022,.019),(.018,.022)],'gunmetal',b,N=36)
    ring('Button seat',(0,0,.02),.018,.003,'brass',b,N=32)
    cyl('Button',(0,0,.022),.017,.003,'porcelain',b,N=32)
    typeface('Cold','COLD',(0,0,.02367),.0113,'navy',b,O)
    for i in range(7):
        u=R.uniform(-.068,.063)
        ball('Handle pit',(u,-.0104,R.uniform(-.004,.004)),(.0036,.0022,.0015),'patina',b,N=8)
    # Verdigris grows around the gland and the wet, aerated end
    for z,yy,r,count in [(h+.038,y,.035,14),(h+.076,y,.02,10),(.024,0,.023,13),(.045,.002,.022,7),(h,.191,.032,6)]:
        for j in range(count):
            t=R.uniform(2.1,5.5)
            ball('Verdigris',(r*cos(t),yy+r*sin(t),z+R.uniform(-.005,.006)),(R.uniform(.00079,.0024),.00133,R.uniform(.00071,.0027)),'oxide' if j%4 else 'patina',a,N=8)
    for z in [.0105,.0135,.0165,.0195]:
        ring('Screw thread',(0,0,z),.0221,.00119,'Nozzle',a,(.021,0,0),N=32,k=5)
    for t in np.linspace(2.38,5.75,9):
        pts=[]
        for u in np.linspace(t,t+R.uniform(.128,.63),8):
            r=.0226+R.uniform(-.0003,.00053)
            pts.append((r*cos(u),r*sin(u),R.uniform(.0188,.023)))
        tube('Mineral deposit',pts,.00142,'oxide' if R.random()>.34 else 'solder',a,N=6)
    for x,y0,z in [(-.013,-.014,.006),(-.017,.011,.019),(-.022,.072,.072),(.013,.106,.041)]:
        ball('Sweat',(x,y0,z),(.0034,.004,.005),'drip',a,N=10)

def bronze_decay(key,threshold):
    # Pitting eats into the bronze. The remaining brass shines through on the high spots.
    nt=mats[key].node_tree
    bs=nt.nodes.get('Principled BSDF')
    new=nt.nodes.new
    link=nt.links.new
    xyz=new('ShaderNodeTexCoord');xyz.location=(-1460,700)
    n=new('ShaderNodeTexNoise');n.location=(-1190,840)
    link(xyz.outputs['Object'],n.inputs['Vector'])
    for k,v in [('Scale',61),('Roughness',.751),('Detail',5.8),('Distortion',.269)]:n.inputs[k].default_value=v
    ramp=new('ShaderNodeValToRGB');ramp.location=(-837,790)
    ramp.color_ramp.elements[0].position=threshold-.053
    ramp.color_ramp.elements[1].position=threshold+.031
    link(n.outputs[0],ramp.inputs[0])
    mix=new('ShaderNodeMixRGB');mix.location=(-362,461)
    link(ramp.outputs[0],mix.inputs[0])
    link(bs.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    mix.inputs[2].default_value=(.049,.192,.147,1)
    link(mix.outputs[0],bs.inputs['Base Color'])
    pit=new('ShaderNodeBump');pit.location=(-244,-431)
    pit.inputs['Strength'].default_value=.342
    pit.inputs['Distance'].default_value=.00062
    link(ramp.outputs[0],pit.inputs['Height'])
    link(bs.inputs['Normal'].links[0].from_socket,pit.inputs['Normal'])
    link(pit.outputs[0],bs.inputs['Normal'])

def pipe_binding(a,L):
    # A tired cloth patch, bound with copper wire. The loose end lifts on the gust.
    for z in [-.272,-.267,-.223,-.219]:
        ring('Tie',(0,L,z),.0278,.00127,'copper',a,(.018,.006,0),N=34,k=5)
    tube('Twist',[(-.017,L-.019,-.268),(-.028,L-.023,-.274),(-.033,L-.017,-.276),(-.034,L-.01,-.267)],.00154,'copper',a,N=6)
    for j in range(2):
        path=[(-.009+R.uniform(-.004,.004),L-.024,-.223),(-.014,L-.032,-.226),(-.015,L-.031,-.229-j*.008),(-.021,L-.024,-.229)]
        tube('Pigtail',path,.00127,'copper',a,N=6)
    v=[];d=[]
    for t in np.linspace(0,1,19):
        for u in np.linspace(-1,1,8):
            v.append((-.013-.023*t-.009*u*(1-.3*t),L-.023-.018*t+.004*sin(12*t+u*3)+.003*u,-.226-.097*t+.005*u+.004*sin(t*u*8)))
            d.append((-.029*t*t,-.029*t**2+.007*u*t,.018*t*t+.008*t*sin(u*2)))
    cloth=sheet('Repair tail',v,8,19,'tape',a,.0011)
    flex(cloth,d,3)
    for i in range(6):
        t=R.uniform(-.01,.01)
        tube('Hemp thread',[(t,L-.025,-.262),(t+.008,L-.027,-.273),(t+.005,L-.031,-.284)],.00056,'rope',a,N=5)

PAIL_DENTS=[(-1.87,.188,.45,.047,.019),(-.71,.078,.29,.059,.012),(-2.73,.127,.25,.035,.01),(1.27,.149,.59,.071,.016)]
def bucket_shape(r,z,t,k=0):
    fade=min(1,max(0,(.231-z)/.046),max(0,(z-.014)/.038))
    rr=r+(.001*sin(t*4+.54)+.00058*sin(t*7))*(.4+fade)
    for a,h,wide,high,d in PAIL_DENTS:
        u=((t-a+pi)%tau-pi)/wide
        v=(z-h)/high
        rr-=fade*d*exp(-u*u-v*v)*(1+.39*cos(4.1*(u+v*.39)))
    return rr,z+.0012*sin(3*t)*min(1,z/.16)

def pail():
    x,y,z=base.PAIL_WATER
    a=obj('Red pail',(x,y,base.FLOOR_Z),rot=yaw(-11))
    surface('bucket',(.62,.044,.017),.233,.13)
    surface('dark rim',(.238,.025,.017),.32,.26,(.083,.014,.009),31,relief=.00037)
    surface('inside',(.441,.061,.036),.299,.12,(.167,.031,.018),41,relief=.00012,coat=.29)
    # Pressed aluminium and baked tomato enamel
    pr=[(.108,.001),(.122,0),(.125,.004),(.125,.012),(.123,.016)]
    pr+=[(.122+.112*(h-.016),h) for h in np.arange(.018,.243,.009)]
    pr+=[(.148,.25),(.15,.263),(.152,.268),(.154,.273),(.153,.276),(.15,.278),(.146,.275),(.145,.271),(.145,.244)]
    outside=len(pr)-6
    pr+=[(.118+.112*(h-.016),h) for h in np.arange(.018,.243,.009)[::-1]]+[(.117,.016),(.112,.012)]
    o=turn('Bucket',O,pr,'bucket',a,N=96,warp=bucket_shape)
    o.data.materials.append(mats['dark rim']);o.data.materials.append(mats['inside'])
    for face in o.data.polygons:
        j=face.index//96
        if j in (1,2):face.material_index=1
        if j>outside:face.material_index=2
    for h,r,t,m in [(.011,.124,.0028,'tin'),(.024,.123,.002,'dark rim'),(.038,.124,.0023,'red'),(.216,.145,.0021,'dark rim'),(.222,.146,.0023,'red'),(.256,.149,.0013,'red'),(.273,.151,.005,'red')]:
        prof=[(r+cos(v)*t,h+sin(v)*t) for v in np.linspace(0,tau,8)]
        turn('Swage',O,prof,m,a,N=76,warp=bucket_shape,cap=False)
    bucket_finish(o,pr)
    bucket_water()
    trickles(a)
    # Clean central water surface at the shared datum. The meniscus hugs the metal.
    zw=z-base.FLOOR_Z
    cyl('Pail water',(0,0,zw-.007),.145,.014,'water',a,N=96,b=0)
    ring('Meniscus',(0,0,zw),.1445,.0014,'water',a,N=96,k=5)
    for i in range(3):
        t=R.uniform(-3,3)
        for j in range(R.randrange(4,12)):
            q=t+R.uniform(-.26,.26)
            r=R.uniform(.137,.143)
            size=R.uniform(.0007,.0024)
            ball('Froth',(r*cos(q),r*sin(q),zw),(.001+size,size,.77*size),'drip',a,N=6)
    pail_wear(a)
    pail_bail(a)
    pail_repair(a)

def pail_wear(a):
    # Localised chips wrapping the dented wall
    for i in range(66):
        if i<33:
            h=R.uniform(.01,.048)
            t=R.uniform(-3.22,.04)
        elif i<58:
            h=R.uniform(.234,.266)
            t=R.uniform(-2.68,-.22)
        else:
            t,z,u,v,d=R.choice(PAIL_DENTS[:3])
            t+=R.uniform(-u,u)
            h=z+R.uniform(-v,v)
        r=.122+.112*(h-.016)
        if h>.245:r=.148+(h-.25)*.115
        radius,zz=bucket_shape(r,h,t)
        rx,ry=R.uniform(.0014,.0067),R.uniform(.00063,.0039)
        mark('Lost enamel',((radius+.00066)*cos(t),(radius+.00066)*sin(t),zz),rx,ry,R.choice(['dark rim','rust','tin']),a,(pi/2+.104,0,t+pi/2),steps=9)
    for i in range(25):
        t=R.uniform(-3.25,2.66)
        rx=R.uniform(.0021,.009)
        p=[bucket_shape(.1558,.273,u) for u in np.linspace(t,t+rx*7,6)]
        tube('Rim scuff',[(r*cos(u),r*sin(u),h) for (r,h),u in zip(p,np.linspace(t,t+rx*7,6))],R.uniform(.0005,.00143),'tin' if i%3 else 'iron',a,5)
    for j in range(N_PAIL_DROPS):
        h=R.uniform(.068,.246)
        t=R.uniform(-3.14,-.32)
        radius,zz=bucket_shape(.122+.112*(h-.016),h,t)
        ball('Pail drip',(radius*cos(t),radius*sin(t),zz),(.002,.002,R.uniform(.002,.006)),'drip',a,N=8)

def pail_bail(a):
    for s in [-1,1]:
        box('Ear',(s*.148,0,.228),(.009,.043,.067),'dark rim',a,.004)
        for z in [.209,.248]:
            cyl('Rivet',(s*.155,0,z),.0062,.008,'tin',a,(0,pi/2,0),N=14)
        cyl('Bail hinge',(s*.157,0,.23),.011,.023,'tin',a,(0,pi/2,0),N=20)
        ring('Hook',(s*.169,0,.23),.014,.0035,'iron',a,(0,pi/2,0),N=20,k=5)
    path=[(.169*cos(t),-.151*sin(t)-.004,.23-.108*sin(t)) for t in np.linspace(.06,pi-.06,39)]
    tube('Iron bail',path,.0038,'tin',a,9)
    turn('Grip',(0,-.152,.124),[(.009,-.057),(.014,-.053),(.013,-.048),(.016,-.034),(.017,.016),(.015,.047),(.013,.054),(.007,.057)],'end',a,(0,pi/2,0),N=24)
    for x in [-.053,.053]:
        cyl('Binding',(x,-.152,.124),.014,.009,'tin',a,(0,pi/2,0),N=18)
    for z in [.119,.126]:
        tube('Split',[(-.042,-.166,z),(-.023,-.168,z+.001),(.014,-.168,z-.001),(.028,-.168,z)],.00073,'ink',a,5)

def bucket_finish(o,pr):
    # Chipped vitreous enamel. A rubbed-off stall number on the shoulder.
    rng=np.random.default_rng(SEED_PAIL)
    h,w=532,1552
    y,x=np.mgrid[:h,:w].astype('f')
    def field(scale,ratio=1):
        i=x/scale;j=y/(scale*ratio)
        u=i.astype('i');v=j.astype('i')
        i-=u;j-=v
        n=rng.normal(0,1,(v.max()+2,u.max()+2)).astype('f')
        return (1-j)*((1-i)*n[v,u]+i*n[v,u+1])+j*((1-i)*n[v+1,u]+i*n[v+1,u+1])
    t=field(49,1.41);fine=field(2,1.6);grain=field(6,1.34)
    arr=np.ones((h,w,3),'f')*np.array([.546,.041,.019],'f')
    variation=t*.097+field(16,2.7)*.053+fine*.036
    variation-=.51*np.exp(-((y-h)/56)**2)
    # Mineral tide at the lip and dark spits of brine under the handle.
    tide=np.exp(-((y-72+7*t+6*grain)/16)**2)
    arr*=(1+variation[:,:,None])
    arr+=np.maximum(0,tide*(.066+.059*grain))[:,:,None]*np.array([.6,.5,.439])
    rubbed=np.clip((field(32,2.5)+grain*.71+fine*.26-1.05)*.82,0,1)
    arr*=(1-.51*rubbed[:,:,None])
    # Rough stencil, interrupted by worn paint
    painted=np.zeros_like(arr)
    write_ink(painted,'14',1086,133,124,106,(1,1,1),10,0)
    painted[171:177,:,:]=0
    painted[:,1169:1174,:]=0
    wash=np.clip(.46+field(14)*.21+grain*.198+fine*.297,0,.92)
    arr+=(np.array([.77,.631,.415])-arr)*painted*wash[:,:,None]
    # Spilled water leaves thin tracks
    for j in range(37):
        u=int(rng.uniform(0,w));z=int(rng.uniform(76,h))
        width=int(rng.uniform(2,9))
        arr[:z,u:u+width,:]*=np.linspace(.81,.984,z)[:,None,None]
    rim=np.exp(-((y-28)/19)**2)+np.exp(-((h-34-y)/26)**2)
    rust=grain*.28+fine*.21+field(28)*.18+.58*rim
    fall=np.clip((rust-.821)/.34,0,1)
    arr+=fall[:,:,None]*(np.array([.103,.036,.011])-arr)
    arr+=np.clip((rust[:,:,None]-1.151)*3,0,.83)*(np.array([.37,.357,.311])-arr)
    for k in range(106):
        u=int(rng.uniform(5,w-71));z=int(rng.uniform(18,h-10))
        length=int(rng.uniform(7,65))
        i=np.arange(length)
        j=(z+.77*np.sin(i*.41)+rng.normal(0,.44,size=length)+rng.uniform(-.1,.1)*i).astype('i')
        arr[j,u+i]*=rng.uniform(.44,.86)
    print_finish('Stall pail',arr,.214,.161)
    bs=mats['Stall pail'].node_tree.nodes.get('Principled BSDF')
    bs.inputs['Coat Weight'].default_value=.294
    o.data.materials[0]=mats['Stall pail']
    uv=o.data.uv_layers.new()
    for face in o.data.polygons:
        for j,loopid in enumerate(face.loop_indices):
            idx=o.data.loops[loopid].vertex_index
            row,u=divmod(idx,96)
            if u==0 and j in [1,2]:u=96
            uv.data[loopid].uv=(u/96,pr[row][1]/.278)

def bucket_water():
    # Very fine wind tremor in the reflection, with no displacement of the water datum
    mat=mats['water'];nt=mat.node_tree
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(.018,.032,.029,1)
    bs.inputs['Metallic'].default_value=.176
    n=nt.nodes.new('ShaderNodeTexNoise');n.location=(-690,-218)
    n.noise_dimensions='4D'
    n.inputs['Scale'].default_value=21.4
    n.inputs['Detail'].default_value=2.1
    n.inputs['Roughness'].default_value=.465
    v=nt.nodes.new('ShaderNodeTexCoord');v.location=(-1060,-200)
    nt.links.new(v.outputs['Object'],n.inputs['Vector'])
    bump=nt.nodes.new('ShaderNodeBump');bump.location=(-419,-133)
    bump.inputs['Strength'].default_value=.256
    bump.inputs['Distance'].default_value=.0016
    nt.links.new(n.outputs['Fac'],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],bs.inputs['Normal'])
    for frame in range(0,123,4):
        n.inputs['W'].default_value=.027*frame+.093*wave(frame)
        n.inputs['W'].keyframe_insert('default_value',frame=frame)
    nt.animation_data.action.name=P+'Water glints'

def trickles(a):
    # Beads skate down the outside, sticking slightly at the pressed ribs.
    surface('beading',(.326,.349,.317),.065,.22).inputs['Transmission Weight'].default_value=.818
    for i,t in enumerate([-2.42,-2.18,-1.14,-.82,-1.79]):
        start=[3,-21,35,84,58][i]
        h0=[.241,.198,.254,.236,.214][i]
        w=R.uniform(.002,.003)
        o=ball('Runoff',O,(w,w,w*1.64),'beading',a,N=12)
        for frame in range(-3,126,2):
            f=(frame-start)/[61,87,68,64,53][i]
            u=max(0,min(1,f))
            h=h0-(h0-.019)*u**1.73
            angle=t+.016*sin(u*13)+.007*sin(u*32)
            r,z=bucket_shape(.122+.112*(h-.016),h,angle)
            o.location=((r+.00079)*cos(angle),(r+.00079)*sin(angle),z)
            o.keyframe_insert('location',frame=frame)
            sc=min(1,max(.044,(f+.46)*2.5),max(.044,(1.11-f)*7))
            o.scale=(sc,sc,sc*(1+.65*u+.17*sin(19*u)))
            o.keyframe_insert('scale',frame=frame)

def cutting_board():
    l,r,f,b=base.KNIFE_RECT
    a=obj('Prep',((l+r)/2,(f+b)/2,Z+.071),rot=yaw(-2.4))
    surface('wet timber',(.218,.126,.064),.22,.03,(.052,.027,.013),18,(1,7,3),.00024,coat=.21)
    surface('mortar',(.21,.223,.22),.64,.11,(.056,.053,.047),116,relief=.0003)
    surface('gum',(.101,.069,.059),.329,.04,(.023,.021,.019),70,relief=.0002)
    surface('horn',(.064,.044,.034),.226,.02,(.013,.013,.011),36,(1,6,5),.00008,coat=.18)
    surface('abalone',(.776,.754,.508),.274,.21,(.188,.31,.345),63,relief=.00007,coat=.39)
    surface('hilt',(.493,.161,.069),.297,.029,(.084,.021,.013),27,(1,6,6),.00025,coat=.13)
    surface('wear',(.445,.332,.205),.537,0,(.278,.148,.079),40,(1,6,6),.00027)
    surface('ground steel',(.492,.573,.607),.234,.893,(.055,.067,.079),31,(1,5,2),.000034)
    surface('polish',(.833,.852,.857),.149,.32,(.593,.621,.68),43,(3,13,3),.000028)
    maple_finish()
    # Three-piece butcher's block, clamped by two feather keys
    box('Block',(0,0,-.037),(.462,.549,.070),'beech',a,.0094)
    box('End strip',(0,-.272,-.037),(.423,.007,.042),'wood',a,.003)
    for x in [-.187,-.128,.134,.17,.198]:
        cyl('Dowel',(x,-.275,-.037),.0065,.003,'end',a,FR,14,.00072)
        screw((x,-.277,-.037),a,.0039,'brass')
    for i,(y1,y2) in enumerate([(-.269,-.081),(-.080,.101),(.102,.269)]):
        o=box('Maple',(0,(y1+y2)/2,-.006),(.451,y2-y1,.012),'Butcher maple',a,.0026)
        uv=o.data.uv_layers.new()
        for lp in o.data.loops:
            co=o.data.vertices[lp.vertex_index].co
            uv.data[lp.index].uv=(.5+co.x/.456,.5+(co.y+(y1+y2)/2)/.55)
    for s in [-1,1]:
        for x in [-.206,.206]:
            cyl('Peg',(x,.251*s,-.0032),.0054,.0065,'end',a,N=16)
        for x in [-.203,.203]:
            for j in range(4):
                y=.27*s
                p=[(x+R.uniform(-.008,.008),y+k*(-s)*R.uniform(.006,.012),.00015) for k in range(4)]
                tube('Split',p,[.0016,.001,.00052,.00017],'wet timber',a,5)
    scars(a)
    knife(a,0,(.031,-.159,.0093),-17.3)
    knife(a,1,(.021,-.017,.0089),6.25)
    steel(a)
    glove(a)
    brush(a)
    whetstone(a)
    scraps(a)
    trimming(a)
    block_history(a)
    damp_glove()
    cutting_remains(a)

def scars(a):
    # Score marks are darkest across the grain. Pair some of them with a light lip.
    for i in range(N_SCARS):
        theta=R.choice([.47,-.53,1.2,-1.2,.19,-.16])+R.uniform(-.23,.24)
        c,s=cos(theta),sin(theta)
        x,y=R.uniform(-.145,.118),R.uniform(-.205,.174)
        if i%4:x=R.uniform(-.134,-.006);y=R.uniform(-.137,.065)
        r=min((.213-abs(x))/max(.001,abs(c)),(.259-abs(y))/max(.001,abs(s)),R.uniform(.015,.115))
        w=R.uniform(.00021,.0014)
        p=[(-r,0),(-r*.23,w*.54),(.57*r,.73*w),(r,0),(.014,-.49*w)]
        plate('Knife cut',p,.00021,R.choice(['wet timber','wood','leather','nick']),a,(x,y,.00013),(0,0,theta),0)
        if i%3:
            plate('Cut edge',p,.00016,'nick',a,(x-s*w,y+c*w,.00015),(0,0,theta),0)
    for i in range(31):
        x=R.uniform(-.211,.208)
        y=R.uniform(-.243,.26)
        m=R.choice(['wet timber','blood','wet timber','wood'])
        mark('Juice',(x,y,.00023),R.uniform(.0021,.013),R.uniform(.002,.006),m,a,yaw(R.uniform(-50,40)),steps=13)
    for i in range(13):
        mark('Sawdust',(R.uniform(-.2,.194),-.276,-.037+R.uniform(-.016,.017)),.0048,.0014,'beech',a)

def scraps(a):
    for i in range(N_CRUMBS):
        x=R.uniform(-.213,.216)
        y=R.choice([R.uniform(-.071,.055),R.uniform(-.26,.252)])
        ball('Offcut',(x,y,.0011),(R.uniform(.0008,.0039),R.uniform(.001,.0048),R.uniform(.001,.0036)),R.choice(['nick','blood','paper','rose','scale','ink']),a,yaw(R.uniform(0,180)),N=6)
    for i in range(N_SCALES):
        x=R.uniform(-.2,.175)
        y=R.choice([-.081,.101,-.173])+R.uniform(-.003,.002)
        ball('Fish scale',(x,y,.00085),(.005,.0042,.00072),'abalone' if i%2 else 'scale',a,(.146,.073,R.uniform(-3,3)),N=10)
    for i in range(N_BEADS):
        x=R.uniform(-.211,.213);y=R.uniform(-.251,.254)
        r=R.uniform(.001,.0041)
        ball('Meltwater',(x,y,.00058),(r*1.3,r,.51*r),'drip',a,yaw(R.uniform(0,180)),N=8)

def cross_sections(n,rows,m,par,bevel=.0006,smooth=False):
    return mesh(n,[p for row in rows for p in row],bridge(len(rows),len(rows[0]),caps=True),m,par,smooth=smooth,bev=bevel)

def knife(a,i,p,angle):
    # Tapered from spine to true edge, and from heel to point.
    q=obj(['Chopper','Filleting knife'][i],p,parent=a,rot=(0,-.038,rad(angle)))
    if i==0:
        outlines=[(-.211,-.029,.046,.0017),(-.208,-.031,.049,.0022),(-.186,-.035,.049,.00265),(-.146,-.038,.048,.0029),(-.07,-.04,.046,.0029),(-.013,-.039,.043,.0027),(.012,-.037,.043,.0027),(.02,-.018,.039,.0029),(.026,-.011,.025,.0031),(.034,-.01,.015,.0032),(.051,-.011,.014,.003)]
    else:
        outlines=[(-.203,.019,.020,.00021),(-.197,.012,.02,.00052),(-.181,.003,.018,.0008),(-.156,-.003,.016,.0012),(-.13,-.008,.014,.0014),(-.082,-.014,.012,.00172),(-.024,-.022,.014,.002),(.014,-.023,.016,.0021),(.022,-.012,.015,.002),(.054,-.012,.013,.0022)]
    rows=[]
    for x,lo,hi,t in outlines:
        w=min((hi-lo)*.28,[.0107,.0052][i])
        rows.append([(x,y,z) for y,z in [(lo,0),(lo+w,-.72*t),(hi-.002*(hi-lo>.01),-t),(hi,-.67*t),(hi,.67*t),(hi-.002*(hi-lo>.01),t),(lo+w,.72*t)]])
    if i:
        blade=cross_sections('Honed blade',rows,'ground steel',q,.00015)
        for m in ('polish','steel','iron'):blade.data.materials.append(mats[m])
        for poly in blade.data.polygons:
            poly.material_index={0:1,2:2,3:3,4:2,6:1}.get(poly.index%7,0)
    else:
        blade=cleaver_mesh(rows,q)
        ring('Eye bevel',(-.167,.026,.00267),.00815,.00063,'nickel',q,N=28,k=5)
        typeface('Stamp','SHEFFIELD',(-.026,.026,.00317),.0109,'iron',q,O,.893)
        typeface('Stamp','CAST  STEEL',(-.026,.018,.00317),.0076,'iron',q,O,.867)
    for k in range(26):
        x=R.uniform(-.16,-.025)
        y=R.uniform(-.018,.027) if not i else R.uniform(-.003,.008)
        t=.00289 if not i else .0018
        plate('Scouring',[(-.0005,0),(0,R.uniform(.003,.011)),(.00048,0)],.00014,'steel' if k%4 else 'edge',q,(x,y,t),yaw(-24),0)
    steel_wear(q,i,outlines)
    # Forged full tang with swept butt and finger recess
    shape=[(.026,0,.013,.009),(.034,0,.018,.011),(.042,0,.019,.012),(.049,.001,.017,.012),(.057,.002,.014,.012),(.074,.003,.014,.013),(.102,.002,.017,.013),(.127,0,.018,.013),(.15,-.002,.017,.012),(.167,-.004,.019,.012),(.179,-.005,.018,.011),(.186,-.006,.013,.008)]
    if i:
        shape=[(x+.009,y+.002*sin(x*39),w*.838,h*.875) for x,y,w,h in shape]
    for sign in [-1,1]:
        rows=[]
        for x,y,w,h in shape:
            section=[(-w,.001),(-w,.55*h),(-.86*w,.85*h),(-.55*w,h),(.54*w,h),(.86*w,.85*h),(w,.59*h),(w,.001)]
            if sign==1:section=section[::-1]
            rows.append([(x,y+u,v*sign) for u,v in section])
        cross_sections('Handle scale',rows,'horn' if i else 'hilt',q,.00106,True)
    cross_sections('Full tang',[[(x,y+v*w,.00137*k) for v,k in [(-1,-1),(1,-1),(1,1),(-1,1)]] for x,y,w,h in shape],'steel',q,.00042)
    for x in ([.062,.11,.162] if not i else [.071,.116,.169]):
        h=.013 if not i else .0114
        y=.001+(.11-x)*.038
        cyl('Cutler rivet',(x,y,0),.0053,h*2+.00078,'brass' if not i else 'nickel',q,N=16,b=.00051)
        cyl('Rivet core',(x,y,h+.00057),.0021,.00054,'tin' if not i else 'brass',q,N=12,b=.00016)
        ring('Pin head',(x,y,h+.00071),.0048,.00068,'polish',q,N=14,k=5)
        ball('Pin centre',(x,y,h+.00058),(.0023,.0023,.00082),'brass',q,N=10)
    for k in range(2):
        x=[.086,.151][k]
        z=.013 if not i else .0113
        tube('Handle split',[(x-.009,.001,z),(x-.001,.004,z+.0002),(x+.011,.002,z),(x+.016,.005,z-.0004)],[.0002,.00076,.00046,.00013],'ink',q,N=5)
    xx=.032 if not i else .041
    box('Bolster',(xx,0,0),(.016,.044 if not i else .035,.023 if not i else .022),'nickel',q,.0044)
    for dx in [-.006,.0055]:
        box('Liner',(xx+dx,0,0),(.0016,.045 if not i else .036,.024 if not i else .022),'brass',q,.00072)

def steel(a):
    s=obj('Steel',(-.187,.021,.0147),parent=a,rot=(0,.038,rad(-98.2)))
    cyl('Honing steel',(.061,0,0),.0075,.273,'steel',s,(0,pi/2,0),N=24,b=.0017)
    for j in range(17):
        t=tau*j/17
        rod('Flute',(-.072,.0075*cos(t),.0075*sin(t)),(.194,.0075*cos(t),.0075*sin(t)),.00041,'iron',s,N=5,bev=0)
    cyl('Handle',(-.132,0,0),.017,.109,'gum',s,(0,pi/2,0),N=12,b=.0031)
    for x in [-.183,-.179,-.092,-.087,-.078]:
        cyl('Ferrule',(x,0,0),.0185,.003,'brass' if x<-.18 or x>-.082 else 'tin',s,(0,pi/2,0),N=16,b=.00058)
    box('Guard',(-.076,0,0),(.006,.066,.034),'brass',s,.0026)
    ring('Lanyard',(-.197,0,0),.013,.002,'iron',s,N=24)
    for x in [-.168,-.147,-.129,-.111,-.101]:
        cyl('Rivet',(x,0,0),.003,.0345,'tin',s,N=10)

def brush(a):
    b=obj('Scales brush',(-.061,.226,0),parent=a,rot=yaw(-5))
    box('Scrubber',(0,0,.032),(.171,.044,.019),'beech',b,.0092)
    rng=random.Random(SEED_BRUSH)
    v=[];f=[]
    for x in [-.071,-.026,.026,.071]:
        cyl('Brush rivet',(x,0,.0325),.0048,.021,'copper',b,N=14,b=.00072)
        screw((x,0,.0432),b,.0037,'brass',O)
    for i in range(N_BRUSH_COLUMNS):
        for j in range(4):
            x,y=(i-9)*.0085,(j-1.5)*.009
            rod('Tuft',(x,y,.023),(x*1.034+R.uniform(-.002,.002),y*1.21,.002),R.uniform(.0017,.0026),'rope' if (i+j)%3 else 'end',b,N=7,bev=0)
            for k in range(N_TUFT_FIBRES):
                t=tau*(k+rng.random()*.35)/N_TUFT_FIBRES
                u=x+.00234*cos(t);w=y+.00234*sin(t)
                dx=u*.076+.0021*cos(t)+rng.uniform(-.002,.002)
                dy=w*.192+.0029*sin(t)+rng.uniform(-.0017,.0017)
                st=len(v)
                for z,bend,th in [(rng.uniform(.0001,.0038),1,.00041),(.012,.32,.00062),(.023,.0,.00077)]:
                    for h in range(4):
                        a0=h*pi*.5+.45
                        v.append((u+dx*bend+th*cos(a0),w+dy*bend+th*sin(a0),z))
                for face in bridge(3,4):f.append(tuple(st+u for u in face))
    fibres=mesh('Bristles',v,f,'linen',b,smooth=True)
    for m in ['rope','beech','end']:fibres.data.materials.append(mats[m])
    for i in range(0,len(f),8):
        mat=rng.choice([0,1,1,2,2,3])
        for poly in fibres.data.polygons[i:i+8]:poly.material_index=mat

def whetstone(a):
    b=obj('Whetstone',(.129,.226,0),parent=a,rot=yaw(8))
    box('Stone',(0,0,.014),(.146,.053,.029),'mortar',b,.0037)
    box('Fine',(0,0,.031),(.145,.052,.012),'putty',b,.003)
    for j in range(17):
        mark('Grinding residue',(R.uniform(-.051,.051),R.uniform(-.018,.018),.03712),R.uniform(.003,.015),.0017,'mortar',b,yaw(R.uniform(-16,6)),steps=8)

def glove(a):
    # Four finger rings weld at the webbing, then blend into one palm section.
    # The cuff is open so its shadow can be seen down the folded gauntlet.
    b=obj('Rubber glove',(.016,.108,.0001),parent=a,rot=yaw(-6.7))
    surface('cuff',(.489,.261,.543),.423,.029,(.197,.12,.247),47,relief=.000179)
    verts=[];faces=[];knuckles=[]
    nv=16
    for j,(start,end,L,r) in enumerate([(.036,.056,.068,.0099),(.012,.02,.091,.0118),(-.012,-.015,.1,.01199),(-.036,-.047,.087,.0119)]):
        row=[]
        for k,t in enumerate(np.linspace(1,0,24)):
            last=row;row=[]
            rr=(.012+(r-.012)*min(1,t*6))*(1-.124*t+.085*sin(2.7+j+t*16)*sin(pi*t))*sqrt(max(.001,1-max(0,(t-.827)/.173)**2))
            for u in range(nv):
                if j>0 and k==23 and u==0:
                    row.append(knuckles[-1][nv//2]);continue
                ang=u*tau/nv
                x=-.032-L*t+.0014*sin(ang*3+j)*sin(t*6.28)
                y=start*(1-t)+end*t+rr*cos(ang)+.0027*sin(t*5.2+j)*sin(t*pi)
                z=.00645+.0087*max(0,t-.51)**1.28*(1+cos(j*2.09))+.0027*sin(13*t+j)*sin(t*pi)-.002*t+rr*.56*sin(ang)+.00093*sin(ang*3+17*t)*sin(pi*t)
                row.append(len(verts))
                verts.append((x,y,max(.00023,z)))
            if k==0:faces.append(tuple(row[::-1]))
            else:
                for u in range(nv):
                    v=(u+1)%nv
                    faces.append((last[u],last[v],row[v],row[u]))
        knuckles.append(row)
    outer=sum([knuckle[:8] for knuckle in knuckles],[])+sum([knuckle[8:] for knuckle in reversed(knuckles)],[])
    rows=[[verts[i] for i in outer]]
    last=outer
    baseface=len(faces)
    for v in np.linspace(1/56,1,56):
        x=-.032+.19*v
        width=.046+.006*sin(tau*v*1.3)-.011*exp(-((v-.54)/.14)**2)+.017*v**3
        height=.0068+.0016*sin(v*12)+.0045*v*v
        row=[]
        for j,t in enumerate(np.linspace(0,tau,64,endpoint=False)):
            u=cos(t)
            f1=sin(43*v+4*u+2.4*sin(v*12))+.36*cos(73*v+6*u)
            f2=sin(14*u+sin(v*9))+.41*sin(24*u+v*11)
            folds=.00374*f1*exp(-((v-.55)/.271)**2)+.00227*f2
            y=width*u+.0021*cos(51*v+u*2)+.005*sin(v*10)
            z=.0073+.0044*v+height*sin(t)+folds*(.67+.33*sin(t))+.004*exp(-((v-.62)/.17)**2)
            z+=.004*v*v+.011*max(0,-u)*v**4+.0013*sin(u*9+v*19)*sin(t)+.0022*cos(u*6+v*11)*v
            blend=min(1,v/.173);blend=blend*blend*(3-2*blend)
            _,oy,oz=rows[0][j]
            y=oy+(y-oy)*blend;z=oz+(z-oz)*blend
            p=(x+(.0037*sin(6*t+8*v)*v+.009*u*v),y,max(.00022,z))
            row.append(len(verts));verts.append(p)
        rows.append([verts[i] for i in row])
        for j in range(64):
            k=(j+1)%64
            faces.append((last[j],last[k],row[k],row[j]))
        last=row
    o=mesh('Rubber shell',verts,faces,'lilac',b,smooth=True)
    o.data.materials.append(mats['cuff'])
    for p in o.data.polygons:
        if p.index>=baseface+50*64:p.material_index=1
    mod=o.modifiers.new('Rubber thickness','SOLIDIFY');mod.thickness=.00093
    # Air catches the unsupported lip. Keep the rolled edge and rim in step.
    def cuff_lift(pt):
        x,y,z=pt
        edge=max(0,min(1,(x-.106)/.047))**2
        h=edge*min(1,max(0,z/.022))
        return (-.0035*h,-.0013*h,h*(.012-.005*sin(57*y)))
    flex(o,[cuff_lift(p) for p in verts],-1)
    rim=tube('Cuff bead',rows[-1]+rows[-1][:1],.00237,'cuff',b,7)
    flex(rim,[cuff_lift(v.co) for v in rim.data.vertices],-1)
    for idx in [45,47,49]:
        rib=tube('Ribbed cuff',rows[idx]+rows[idx][:1],.00082,'cuff',b,6)
        flex(rib,[cuff_lift(v.co) for v in rib.data.vertices],-1)
    for idx in range(7,20,2):
        for j in range(7,26,3):
            x,y,z=rows[idx][j+idx%3-1]
            ball('Non-slip embossing',(x,y,z+.00026),(.00114,.00132,.00082),'lilac',b,N=6)
    for i in range(N_GLOVE_DROPS):
        x,y,z=R.choice(rows[8:54])[R.randrange(2,27)]
        d=ball('Rinse water',(x,y,z+.0008),(.0024,.002,.0013),'drip',b,N=8)
        if x>.106: flex(d,[cuff_lift((x,y,z))]*len(d.data.vertices),-1)
    rows=[]
    for v in np.linspace(0,1,29):
        r=.0158*(1-.31*v)*sqrt(max(.005,1-max(0,(v-.82)/.18)**2))
        x=.039-.082*v
        y=-.029-.056*v-.008*sin(3.5*v)
        z=.005+.002*sin(3.8*v)+.0028*sin(pi*v)
        rows.append([(x-.003*cos(t),y+r*cos(t),max(.0003,z+r*.49*sin(t)+.0013*sin(t*3+v*12))) for t in np.linspace(tau,0,16,endpoint=False)])
    cross_sections('Thumb',rows,'lilac',b,0,True)

def cleaver_mesh(rows,q):
    """Pierce a real hanging eye through the two faces of the chopper."""
    v=[p for row in rows for p in row]
    faces=bridge(len(rows),len(rows[0]),caps=True)
    labels=[{0:1,2:2,3:3,4:2,6:1}.get(i%7,0) for i in range(len(faces))]
    for idx in [19,15]:
        del faces[idx],labels[idx]
    center=(-.167,.026)
    top=[19,20,27,26]
    bottom=[16,15,22,23]
    rings=[]
    phi=[math.atan2(v[j][1]-center[1],v[j][0]-center[0]) for j in top]
    phi=[float(t) for t in np.unwrap(phi+[phi[0]])]
    for sign,corners in [(1,top),(-1,bottom)]:
        ring_idx=[]
        for j in range(4):
            k=corners[j];n=corners[(j+1)%4]
            start=len(v)
            for ang in np.linspace(phi[j],phi[j+1],7,endpoint=False):
                x=center[0]+.0081*cos(ang);y=center[1]+.0081*sin(ang)
                t=.00265+.00025*(x+.186)/.04
                v.append((x,y,sign*t*(.81+.19*(y+.025)/.072)))
                ring_idx.append(len(v)-1)
            for u in range(7):
                nxt=start+u+1 if j!=3 or u!=6 else ring_idx[0]
                poly=(k,nxt,start+u) if u<3 else (k,n,nxt,start+u) if u==3 else (n,nxt,start+u)
                faces.append(poly if sign>0 else poly[::-1]);labels.append(0)
        rings.append(ring_idx)
    for j,k in enumerate(rings[0]):
        l=(j+1)%len(rings[0])
        faces.append((k,rings[0][l],rings[1][l],rings[1][j]));labels.append(3)
    o=mesh('Honed blade',v,faces,'ground steel',q,bev=.00027)
    for m in ('polish','steel','iron'):o.data.materials.append(mats[m])
    for face,label in zip(o.data.polygons,labels):face.material_index=label
    return o

def maple_finish():
    # Long grain and knots under overlapping wet knife swipes.
    ny,nx=1024,856
    y,x=np.mgrid[0:ny,0:nx].astype('f')
    rng=np.random.default_rng(SEED_MAPLE)
    def cells(ax,ay):
        u=x/ax;v=y/ay
        i=u.astype('i');j=v.astype('i');u-=i;v-=j
        f=rng.normal(0,1,(j.max()+2,i.max()+2)).astype('f')
        return ((f[j,i]*(1-u)+f[j,i+1]*u)*(1-v)+(f[j+1,i]*(1-u)+f[j+1,i+1]*u)*v)
    wavy=y+cells(168,71)*3.9+cells(47,21)*.62
    stain=np.zeros_like(y)
    for x0,y0,rx,ry in [(113,193,44,17),(646,688,66,18),(325,887,73,24),(811,371,37,15),(208,551,40,21)]:
        dx=(x-x0)/rx;dy=(y-y0)/ry
        d=(dx**2+dy**2)**.5
        wavy+=np.clip(21*dy*np.exp(-.34*d*d),-8,8)
        stain+=np.exp(-d**2*.83)*(.52+.31*np.sin(d*21))
    ribbons=.12*np.sin(wavy*.466)+.046*np.sin(wavy*1.371)*np.sin(wavy*.185)+.033*np.sin(wavy*.086)
    grain=cells(89,3)*.085+cells(182,53)*.077+cells(18,1)*.08+cells(4,3)*.056
    color=(1+grain+ribbons*.875-stain*.621)[:,:,None]*np.array([.438,.257,.128],'f')
    # Soaked patches which have not yet dried and older bleaching where the blade works
    r2=((x-353)/302)**2+((y-617)/259)**2
    wet=np.clip(.87-r2*.67+cells(81,66)*.216+cells(17,7)*.111+cells(5,4)*.07,0,1)
    # Dense runs where brine soaks the joints and where the skin was removed
    swab=(x-341)+.242*(y-110)
    stain2=np.exp(-((y-119+.21*swab)/88)**2-(swab/269)**4)
    joints=np.exp(-((y-361)/8)**2)+np.exp(-((y-701)/7)**2)
    wet=np.clip(wet*1.11+stain2*.91+.48*joints+np.exp(-y/76)*.59+cells(22,8)*.073,0,1)
    color*=1-.644*wet[:,:,None]
    color[:,:,0]+=stain2*.042
    color[:,:,1]*=1-.224*stain2
    color+=(np.exp(-r2*1.73)*.091)[:,:,None]*np.array([1,.93,.7])
    # A hand's width of diluted red liquor swiped across the grain.
    u=x-228
    v=y-113+.178*u+13*np.sin(u*.017)+cells(31,8)*3.4
    streak=np.exp(-np.abs(u/165)**4-(v/32)**2)
    streak*=np.clip(.76+cells(17,6)*.274+cells(74,2)*.118,0,1)
    color[:]=color*(1-streak[:,:,None])+streak[:,:,None]*np.array([.145,.019,.011])
    # Hundreds of fine off-axis scores, the deepest catch dirt on one edge
    for i in range(N_EXTRA_SCORES):
        u=rng.uniform(90,746)
        v=rng.uniform(49,1002) if i%3==0 else rng.uniform(403,880)
        theta=rng.uniform(-1.64,2.01)
        radius=rng.uniform(19,187)
        a=np.arange(-radius,radius)
        xx=np.clip(u+a*cos(theta),0,nx-1).astype('i')
        yy=np.clip(v+a*sin(theta),0,ny-2).astype('i')
        width=np.clip(1-(a/radius)**2,0,1)*rng.uniform(.19,.819)
        color[yy,xx]*=1-width[:,None]
        color[yy+1,xx]+=width[:,None]*.18
    print_finish('Butcher maple',color,.31,.02)
    nt=mats['Butcher maple'].node_tree
    bs=nt.nodes.get('Principled BSDF')
    im=next(n for n in nt.nodes if n.type=='TEX_IMAGE')
    r=nt.nodes.new('ShaderNodeMapRange');r.location=(-493,-167)
    for i,d in enumerate((.075,.344,.097,.56),1):r.inputs[i].default_value=d
    nt.links.new(im.outputs[0],r.inputs[0]);nt.links.new(r.outputs[0],bs.inputs['Roughness'])
    bump=nt.nodes.new('ShaderNodeBump');bump.location=(-315,-520)
    bump.inputs['Strength'].default_value=.513
    bump.inputs['Distance'].default_value=.00084
    nt.links.new(im.outputs[0],bump.inputs['Height'])
    nt.links.new(bs.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    nt.links.new(bump.outputs[0],bs.inputs['Normal'])

def trimming(a):
    # Curled skin left over from the last fillet, with a fringe of pale flesh
    surface('skin',(.073,.197,.232),.177,.37,(.019,.034,.049),59,relief=.00014,coat=.42)
    surface('flesh',(.629,.273,.186),.28,.04,(.27,.066,.046),67,relief=.00017,coat=.29)
    for i,(x,y,ang) in enumerate([(-.113,-.209,13),(-.037,-.227,-37),(.119,-.115,31)]):
        b=obj('Trimming',(x,y,.0013),parent=a,rot=yaw(ang))
        rows=[]
        for t in np.linspace(0,1,35):
            u=(t-.5)*[.097,.054,.031][i]
            width=(.013 if i==0 else .0071)*(.33+.61*sin(pi*t)**.57+.114*cos(22*t))
            row=[]
            for r in np.linspace(-1,1,10):
                v=r*width+.0067*sin((t*2+i)*pi)+.0012*sin(22*t+.42*r)
                h=.00072+.0027*(1+r)*max(0,sin(t*8+i))**2+.00051*cos(r*13+t*7)+.0022*sin(2*pi*t+i)**2+.00061*sin(31*t+2*r)
                row.append((u,v,h))
            rows.append(row)
        o=sheet('Skin strip',[pt for row in rows for pt in row],10,len(rows),'skin',b,.00174)
        for m in ['flesh','abalone','scale','navy']:o.data.materials.append(mats[m])
        for p in o.data.polygons:
            j=p.index%9;k=p.index//9
            p.material_index=1 if j<R.choice([1,2]) or (i==2 and j<7) else 2 if j<4 else 3 if j<5+int(1.83*sin(k*1.36)) else 4 if k%6==0 else 0
        for j in range(23):
            u,v,h=R.choice(R.choice(rows)[2:])
            ball('Silver shard',(u,v,h+.00099),(.0021,.00131,.00053),'scale',b,N=6)

def supplies():
    l,r,f,b=base.TOOLS_RECT
    a=obj('Shopkeeper',(l+1.36,f-.105,Z))
    printed_papers()
    cashbox(a)
    tally(a)
    wrappers(a)
    weights(a)
    twine(a)
    vacuum(a)
    stock_tin(a)
    shop_scraps(a)
    for p,angle,c,h in [((-.243,.301,.141),-12,'gold',.174),((-.246,.339,.141),-8,'maroon',.113)]:
        pencil(a,p,angle,c,h)

def cashbox(a):
    # Small green metal float tin, scarred corners
    b=obj('Float',(-.194,.241,0),parent=a,rot=yaw(-6))
    box('Tin',(0,0,.065),(.319,.218,.132),'putty',b,.013)
    box('Stile',(0,0,.118),(.324,.22,.009),'iron',b,.004)
    box('Lid',(0,0,.128),(.326,.222,.018),'putty',b,.005)
    box('Escutcheon',(0,-.113,.08),(.058,.005,.07),'tin',b,.004)
    cyl('Lock',(0,-.12,.077),.016,.01,'brass',b,FR)
    box('Keyway',(0,-.125,.077),(.004,.0013,.021),'ink',b,.0006)
    for x in [-.022,.022]:
        for z in [.055,.105]:screw((x,-.116,z),b,.003,'iron')
    for x in [-.148,.148]:
        box('Reinforced',(x,-.109,.06),(.018,.004,.102),'brass',b,.0015)
        for z in [.028,.095]:screw((x,-.112,z),b,.003,'iron')
    for i,(x,y) in enumerate([(-.122,-.041),(-.091,-.03),(-.12,-.011),(-.081,-.057),(-.109,-.069),(-.122,-.041),(-.118,-.041),(.126,-.061)][:N_COINS]):
        z=.138+(.002*(i-4) if i in [5,6] else 0)
        coin(b,(x,y,z),i)
    for j in range(19):
        mark('Bare patch',(R.uniform(-.143,.141),-.11153,R.uniform(.122,.133)),R.uniform(.001,.009),.002,'tin',b)

def coin(b,p,j):
    metal='copper' if j%4 else 'tin'
    r=.012 if j%4 else .015
    o=cyl('Decimal coin',p,r,.0021,metal,b,yaw(R.randrange(180)),28,.00025)
    ring('Milled edge',(0,0,.001),r*.862,.00042,metal,o,N=22,k=4)
    typeface('Value','2' if j%4 else '10',(0,0,.00122),.013,'brass',o,O)

def tally(a):
    b=obj('Bills',(-.172,.219,.137),parent=a,rot=yaw(6))
    turn('Cast base',O,[(.048,0),(.049,.005),(.044,.01),(.024,.014),(.013,.019),(.009,.025)],'iron',b)
    turn('Bill spike',O,[(.006,.018),(.0055,.053),(.003,.209),(.00018,.231)],'brass',b,N=24)
    cyl('Paper rest',(0,0,.026),.024,.008,'tin',b,N=20,b=.001)
    ring('Collar',(0,0,.034),.006,.002,'tin',b,N=16)
    # Slips impaled at one end. Upper carbon copy curls with the gusts.
    for j in range(N_RECEIPTS):
        last=j==N_RECEIPTS-1
        q=obj('Ticket',(0,0,.03+j*.0028),parent=b,rot=yaw(-14 if last else R.uniform(-27,31)))
        w=R.uniform(.107,.137)
        nx,ny=(17,8) if last else (9,5)
        crest=.066 if last else .017 if j>=8 else .01
        pts=[];deltas=[]
        for y in np.linspace(-.04,.045,ny):
            for t in np.linspace(-.24,1,nx):
                lift=max(0,t)**2
                z=lift*crest*(1-.29*sin(y*39))+sin(t*8+j)*.0015
                pts.append((w*(t-.12*lift if last else t),y,z))
                deltas.append((-.061*lift,.016*lift,.075*lift*(1+.41*sin(y*51))))
        o=sheet('Loose carbon' if last else 'Receipt',pts,nx,ny,'Carbon' if j%4==2 else 'Sales book',q)
        map_grid(o,nx,ny)
        if last:flex(o,deltas)
        if j in [7,9]:
            mark('Tea soaked corner',(-.017,-.03,.0019),.008,.01,'greaseproof',q,O)
        if not last and j%2==0:
            for k in range(3):
                box('Rule',(-.013,-.01+k*.01,.0016),(.024,.00072,.0003),'lead',q,0)

def wrappers(a):
    b=obj('Brown paper',(-.454,.267,.002),parent=a,rot=yaw(-13))
    turn('Wrapper pot',O,[(.089,-.002),(.091,.004),(.09,.161),(.086,.162),(.085,.004)],'tin',b,N=56)
    for z in [.009,.029,.132,.161]:ring('Folded seam',(0,0,z),.09,.003,'steel',b,N=56)
    box('Paper label',(0,-.091,.081),(.065,.002,.04),'paper',b,.0009)
    typeface('Label','No. 3',(0,-.0923,.082),.022,'maroon',b)
    for j,(x,y) in enumerate([(-.04,-.029),(-.044,.034),(.018,.039),(.045,-.014),(.004,-.041)][:N_WRAPS]):
        q=obj('Fish paper',(x,y,.011),parent=b,rot=(y*3,x*1.65,R.uniform(-1,1)))
        h=[.269,.393,.34,.306,.223][j]
        # Spiral roll with a projecting free corner
        v=[];d=[]
        nx,ny=38,7
        for t in np.linspace(0,1,ny):
            for s in np.linspace(0,1,nx):
                r=(.012+.011*s)*(1+.55*t**5*(.55+s))
                ang=9.6*s+.23*t
                v.append((r*sin(ang),r*cos(ang),h*t+.028*(s-.5)*t+.016*sin(s*7+j)*t**4))
                d.append((-.022*t**5*s**3,.01*t**4*s,.008*t**6*s))
        o=sheet('Rolled kraft',v,nx,ny,'Old news' if j in [1,4] else 'greaseproof' if j%2 else 'receipt',q,.00087)
        map_grid(o,nx,ny,True)
        if j in (1,3):flex(o,d,j)

def weights(a):
    for i,(x,y,r,h) in enumerate([(.47,.392,.068,.096),(.519,.236,.054,.073),(.444,.157,.036,.046),(.571,.143,.031,.039),(.427,.289,.032,.041)]):
        w=obj('Trade weight',(x,y,0),parent=a,rot=yaw(R.uniform(-29,29)))
        turn('Cast iron',O,[(r,-.001),(r,.009),(r*.9,.012),(r*.84,h-.009),(r*.91,h-.007),(r*.86,h),(r*.67,h)],'iron',w,N=36)
        ring('Wear',(0,0,.008),r-.001,.0019,'lead',w,N=32,k=5)
        cyl('Plug',(0,0,h),r*.34,.0017,'brass',w,N=24)
        typeface('Denomination',['4 LB','2 LB','1 LB','4 OZ','8 OZ'][i],(0,-.88*r,h*.51),h*.38,'nick',w,(pi/2-.072,0,0),.82)
        u=.54*r
        tube('Bowed bail',[(-u,0,h-.008),(-u,0,h+.37*r),(-.73*u,0,h+.59*r),(0,.01 if i==1 else 0,h+(.76 if i==1 else .59)*r),(.74*u,0,h+.59*r),(u,0,h+.37*r),(u,0,h-.008)],r*.088,'brass',w)

def twine(a):
    b=obj('Spool',(.057,.304,-.001),parent=a,rot=yaw(15))
    turn('Core',O,[(.055,0),(.057,.009),(.023,.011),(.023,.17),(.056,.173),(.056,.18),(.015,.18),(.015,0)],'wood',b)
    cyl('String', (0,0,.089),.051,.154,'rope',b,N=36)
    for j in range(44):
        ring('Twine',(0,0,.016+j*.0034),R.uniform(.049,.053),R.uniform(.0019,.0031),'rope',b,(.054*sin(j*.52),.06*cos(j*.33),0),N=28,k=4)
    tube('String end',[(.045,0,.144),(.035,-.042,.142),(.021,-.06,.12),(.015,-.067,.05),(.008,-.09,.005),(.018,-.121,.002),(.04,-.138,.002),(.045,-.168,.002),(.023,-.187,.002)],.0018,'rope',b)

def pencil(a,p,ang,c,h):
    b=obj('Pencil',p,parent=a,rot=(0,pi/2,rad(ang)))
    cyl('Paint',O,.0045,h,c,b,N=6,b=.00018)
    turn('Point',(0,0,h/2),[(.0044,0),(.0014,.016)],'beech',b,N=6)
    turn('Graphite',(0,0,h/2),[(.0014,.016),(.00021,.021)],'lead',b,N=8)
    cyl('Ferrule',(0,0,-h/2),.0047,.012,'tin',b,N=12)
    cyl('Eraser',(0,0,-h/2-.009),.0045,.008,'rose',b,N=12)

def map_grid(o,nx,ny,flip=False):
    uv=o.data.uv_layers.new()
    for lp in o.data.loops:
        y,x=divmod(lp.vertex_index,nx)
        uv.data[lp.index].uv=(1-x/(nx-1) if flip else x/(nx-1),y/(ny-1))

def print_finish(key,arr,rough=.55,metal=0):
    # Pack a small linear texture on a UV-mapped object. First row is the top.
    h,w,_=arr.shape
    img=bpy.data.images.new(P+key,width=w,height=h,alpha=False)
    img.colorspace_settings.name='Non-Color'
    rgba=np.ones((h,w,4),'f')
    rgba[:,:,:3]=np.clip(arr[::-1],.002,.94)
    img.pixels.foreach_set(rgba.ravel())
    img.update();img.pack()
    bs=surface(key,(.51,.468,.363),rough,metal,(.324,.237,.146),43,relief=.00016)
    nt=mats[key].node_tree
    tex=nt.nodes.new('ShaderNodeTexImage');tex.image=img
    tex.location=(-571,630)
    nt.links.new(tex.outputs[0],bs.inputs['Base Color'])

def write_ink(img,txt,x,y,width,height,color,weight=1.6,slant=.04):
    """Small-scale printing and handwriting in the same alphabet as the board."""
    space=2.1
    dx=width/(sum(GLYPHS[char][0]+space for char in txt)-space)
    dy=height/10
    for ch in txt:
        cw,shape=GLYPHS[ch]
        for path in shape.split('/'):
            vs=[]
            for pt in path.split():
                a,b=map(float,pt.split(','))
                vs.append((x+a*dx+(10-b)*slant*dy,y+dy*b))
            for (x0,y0),(x1,y1) in zip(vs,vs[1:]):
                steps=max(1,int(math.hypot(x1-x0,y1-y0)*1.26))
                for xx,yy in zip(np.linspace(x0,x1,steps+1),np.linspace(y0,y1,steps+1)):
                    i,j=round(xx),round(yy)
                    img[max(0,j-weight):j+weight+1,max(0,i-weight):i+weight+1]=color
        x+=(cw+space)*dx

def printed_papers():
    rng=np.random.default_rng(SEED_PRINT)
    GLYPHS['7']=(6.1,'0,.3 6.2,0 3.2,5.8 1.6,10')
    # Carbon pad. The last sale in pencil is a pound and a half at 28p.
    for k,stock in [('Sales book',[.764,.727,.543]),('Carbon',[.413,.641,.58])]:
        y,x=np.mgrid[0:300,0:512]
        arr=(1+.081*rng.normal(size=(300,512,1)))*np.array(stock)
        ink=(.068,.095,.123)
        red=(.323,.063,.043)
        for dy in range(73,282,41):arr[dy:dy+3,14:502]=ink
        for i in [19,61,301,381,495]:arr[73:281,i:i+2]=ink
        write_ink(arr,'CASH',20,17,139,37,ink,3)
        write_ink(arr,'16 11 76',347,23,129,29,red,2,.18)
        write_ink(arr,'MACKEREL',83,123,181,23,ink,1,.24)
        write_ink(arr,'28',312,121,43,27,ink,2,.22)
        write_ink(arr,'42p',402,115,68,35,ink,2,.25)
        write_ink(arr,'42',394,237,68,31,ink,3,.19)
        write_ink(arr,'TOTAL',221,246,93,21,red,1)
        write_ink(arr,'PAID',118,169,123,33,red,2)
        arr[163:166,110:262]=red;arr[210:213,110:262]=red
        arr[163:213,107:110]=red;arr[163:213,260:263]=red
        t=np.exp(-((x-35)/53)**2-((y-253)/49)**2)+np.exp(-((x-459)/81)**2-((y-283)/61)**2)
        arr*=1-.524*t[:,:,None]
        arr+=t[:,:,None]*np.array([.036,.008,.003])
        arr*=1-.223*np.exp(-((t-.42)/.083)**2)[:,:,None]
        print_finish(k,arr)
    # Yesterday's newspaper, reused on the counter. Simulate the dense grey of
    # columns with short runs of broken type and small boxed shipping notices.
    h,w=1080,620
    arr=(1+.066*rng.normal(size=(h,w,1)))*np.array([.604,.572,.481])
    ink=np.array([.048,.051,.047])
    write_ink(arr,'PORT HERALD',19,22,581,63,ink,4,0)
    arr[101:106,13:604]=ink
    arr[109:110,13:604]=ink
    for k in range(4):
        x=12+150*k
        arr[115:,x:x+2]=ink
        for y in range(127,h-8,10):
            if y<165 and k in (1,2):continue
            i=x+8
            while i<x+132:
                end=min(x+142,i+int(rng.integers(11,35)))
                a=rng.random((6,end-i))
                arr[y:y+6,i:end]*=np.where(a>.246,.178,.957)[:,:,None]
                i=end+int(rng.integers(4,8))
        arr[204+76*k:207+76*k,x+5:x+143]=ink
    write_ink(arr,'TIDES',179,122,96,25,ink,2)
    write_ink(arr,'PORT',332,122,96,25,ink,2)
    for x,y,word in [(319,242,'SHIP'),(464,336,'SALE'),(21,413,'FISH')]:
        arr[y:y+65,x:x+133]=ink
        arr[y+3:y+62,x+3:x+130]=np.array([.593,.564,.467])
        write_ink(arr,word,x+14,y+17,103,31,ink,3)
    arr*=.91+.054*np.cos(np.arange(w)[None,:,None]*.067)
    print_finish('Old news',arr)

def vacuum(a):
    # Dark tartan vacuum bottle in the lee of the till
    rng=np.random.default_rng(SEED_PLAID)
    y,x=np.mgrid[0:448,0:704]
    def stripe(u):
        d=u%88
        return np.select([d<7,d<9,d<12,d<26,d<29,d<31,d<35,d<45,d<47,d<73,d<74,d<78,d<80],
             [1,2,3,1,3,2,1,0,3,0,3,2,3],0)
    pal=np.array([[.377,.039,.026],[.052,.071,.055],[.742,.512,.159],[.016,.016,.013]])
    plaid=pal[stripe(x)]*.51+pal[stripe(y)]*.49
    plaid*=np.where((x+y)%5<2,1.06,.95)[:,:,None]
    plaid*=1+.067*rng.normal(size=(448,704,1))
    rng2=random.Random(SEED+574)
    for i in range(203):
        u=rng2.randrange(704)
        v=rng2.randrange(444)
        height=rng2.randrange(1,11)
        plaid[v:v+height,u:u+rng2.choice([1,1,2,4])]=rng2.choice([[.275,.234,.162],[.102,.087,.061]])
    print_finish('Tartan',plaid,.286,.143)
    surface('wine',(.216,.031,.022),.301,.076,(.081,.011,.012),31,relief=.000117,coat=.21)
    b=obj('Vacuum flask',(-.029,.439,0),parent=a,rot=yaw(-9))
    turn('Flask',O,[(.047,-.001),(.052,.003),(.054,.017),(.052,.033),(.052,.247),(.051,.262),(.046,.277),(.036,.284),(.035,.31)],'wine',b,N=56)
    nx=65
    pts=[(.05231*cos(t),.05231*sin(t),z) for z in [.026,.249] for t in np.linspace(0,tau,nx)]
    o=mesh('Tartan sleeve',pts,bridge(2,nx,closed=False),'Tartan',b,smooth=True)
    map_grid(o,nx,2)
    for z,h,r,m in [(.016,.023,.055,'wine'),(.031,.008,.054,'tin'),(.246,.008,.054,'steel'),(.252,.005,.054,'wine'),(.279,.012,.045,'tin'),(.292,.007,.047,'iron')]:
        cyl('Collar',(0,0,z),r,h,m,b,N=48,b=.00152)
    turn('Cup',(0,0,.295),[(.046,0),(.047,.004),(.047,.009),(.045,.012),(.043,.062),(.041,.066),(.038,.069),(.03,.069)],'steel',b,N=56)
    ring('Rolled foot',(0,0,.362),.037,.0034,'nickel',b,N=56)
    for z in [.306,.31,.348,.351]:
        ring('Cup rule',(0,0,z),.045-(z-.303)*.041,.0011,'iron',b,N=40,k=4)
    # Carry loop and old Bakelite grip
    tube('Handle',[(.051,0,.219),(.065,0,.221),(.075,0,.218),(.081,0,.205),(.081,0,.117),(.071,0,.101),(.05,0,.101)],.007,'wine',b,10)
    for i in range(4):
        cyl('Ridge',(.081,0,.132+i*.018),.0094,.009,'wine',b,N=16,b=.0028)
    for z in [.104,.218]:
        ring('Handle band',(0,0,z),.0525,.00145,'brass',b,N=48,k=6)
        screw((.061,0,z),b,.005,'tin',(0,pi/2,0))
    for i in range(16):
        t=R.uniform(2.5,5.9)
        z=R.uniform(.005,.024)
        mark('Blemish',(.0552*cos(t),.0552*sin(t),z),R.uniform(.001,.0044),.0017,'tin',b,(pi/2,0,t+pi/2),9)

def stock_tin(a):
    """The floor between counter and dresser stays clear, so the blades stand
    inside a washed-out tin on the last strip of wood behind the float."""
    b=obj('Odds tin',(-.319,.444,.001),parent=a,rot=yaw(9))
    surface('olive',(.217,.219,.087),.324,.33,(.074,.067,.031),41,relief=.00034)
    turn('Tin',O,[(.046,-.002),(.049,.002),(.049,.007),(.047,.011),(.047,.143),(.049,.147),(.049,.151),(.046,.151),(.045,.145),(.045,.003)],'olive',b,N=44)
    for h in [.007,.038,.046,.119,.127,.15]:
        ring('Can seam',(0,0,h),.047,.0024,'tin' if h>.146 else 'olive',b,N=44,k=6)
    # Pair of heavy fish shears, individually shaped finger and thumb bows
    q=obj('Fish shears',(-.008,-.009,.154),parent=b,rot=(.013,-.083,rad(-17)))
    for sign in [-1,1]:
        yy=.0038*sign
        p=obj('Shear half',(0,yy,0),parent=q)
        plate('Scissor blade',[(-.006*sign,-.151),(.001*sign,-.153),(.012*sign,-.121),(.018*sign,-.018),(.014*sign,.003),(.006*sign,.019),(-.008*sign,.018),(-.012*sign,.001)],.006,'steel',p,O,FR,.0012)
        tube('Shank',[(sign*.001,0,.006),(sign*.009,0,.028),(sign*.011,0,.048),(sign*.019,0,.075)], [.009,.0066,.0053,.0071],'iron',p,N=10)
        x0=sign*.029;rx=.022 if sign<0 else .018
        rz=.041 if sign<0 else .031
        path=[]
        for t in np.linspace(0,tau,41):
            z=.069+rz*(1+sin(t))
            x=x0+rx*cos(t)*(1-.068*sin(2*t))+sign*rz*(sin(t)+.4)*.27
            path.append((x,0,z))
        tube('Cast bow',path,.0059,'iron',p,N=10)
        tube('Thumb wear',[(x,-.0047,z) for x,y,z in path[3:17]],.00162,'tin',p,N=6)
    cyl('Pivot',(0,0,0),.011,.021,'tin',q,FR,22,.0013)
    screw((0,-.011,0),q,.0077,'brass')
    # The loose bows catch a slight knock as the paper moves.
    for f in range(-2,126,2):
        kick=sum(exp(-max(0,f-t)/6)*sin((f-t)*.78) for t in base.GUSTS if f>t)
        q.rotation_euler=(.013+.008*kick,-.083-.048*kick-.019*wave(f),rad(-17)+.034*kick)
        q.keyframe_insert('rotation_euler',frame=f)
    # Folding boxwood rule, paint nearly gone at the hinge
    r=obj('Box rule',(.013,.011,.002),parent=b,rot=(-.03,.112,rad(11)))
    box('Rule',(0,0,.168),(.023,.009,.336),'beech',r,.0017)
    box('Cap',(0,0,.331),(.0238,.01,.012),'brass',r,.0013)
    screw((0,-.0051,.331),r,.0028,'tin')
    v=[];faces=[]
    for j in range(57,129):
        z=j*.00254
        x=-.011+[.009,.005,.006,.004][j%4]
        faces.append(tuple(range(len(v),len(v)+4)))
        v.extend([(-.011,-.00465,z-.00049),(x,-.00465,z-.00049),(x,-.00465,z+.00049),(-.011,-.00465,z+.00049)])
    mesh('Divisions',v,faces,'ink',r)
    for j in range(6,13):
        typeface('Inches',str(j),(.004,-.00473,j*.0254),.011,'maroon',r,stretch=.79)
    for i in range(2):
        p=obj('Marker',(-.018+.021*i,.022,.003),parent=b,rot=(-.042+.011*i,-.043+.049*i,.04))
        length=(.221,.251)[i]
        cyl('Grease pencil',(0,0,length/2),.0056,length,['gold','navy'][i],p,N=8)
        turn('Pencil tip',(0,0,length),[(.0055,0),(.002,.014)],'beech',p,N=9)
        turn('Wax',(0,0,length),[(.002,.014),(.00029,.019)],'white' if i else 'ink',p,N=8)

def block_history(a):
    # The joiner used a hot punch along the old key strip as a measuring stick.
    surface('burnt marks',(.047,.018,.007),.5,0,(.01,.008,.006),97,relief=.00034)
    surface('spilt brine',(.234,.121,.056),.168,.09,(.087,.033,.012),61,(2,1,1),.000061,coat=.41)
    surface('old cut',(.134,.042,.018),.46,0,(.042,.019,.011),33)
    rng=random.Random(408)
    U=rng.uniform
    for i in range(129):
        h=[.014,.004,.007,.004,.010,.004,.007,.004][i%8]*U(.87,1.09)
        x=(i-64)*.0254/8
        box('Inches',(x,-.27586,-.0191-h/2),(.00198 if i%8==0 else .00106,.00033,h),'burnt marks',a,0,(0,U(-.043,.043),0))
        if i%8==0 and i not in (8,24,104,120,128):
            typeface('Brand',str(i//8),(x,-.27599,-.041+U(-.001,.001)),.016,'burnt marks',a,(pi/2,U(-.093,.062),0),.85)
    typeface('Unit','IN',(-.174,-.27589,-.043),.011,'burnt marks',a,(pi/2,-.036,0))
    for z in [-.018,-.053]:
        box('Branded line',(0,-.27577,z),(.408,.00029,.00089),'old cut',a,0)
    for j in range(18):
        x=U(-.206,.207)
        z=U(-.053,-.019)
        tube('Abraded rule',[(x-.005,-.27614,z),(x,-.27638,z+.0007),(x+.013,-.27624,z+.0013)],[.00023,.00091,.00014],'wear',a,4)
    for i in range(63):
        x=U(-.173,.184)
        y=U(-.261,-.181) if i<29 else U(-.083,.073)
        length=U(.016,.068)
        ang=U(.23,1.16)*rng.choice([-1,1])
        p=[(x+cos(ang)*length*t,max(-.264,y+sin(ang)*length*t),.00038) for t in [-.56,.08,.47]]
        tube('Old kerf',p,[.00011,U(.00062,.0019),.00016],'old cut' if i%4 else 'nick',a,4)
    for i in range(24):
        t=U(-1,1)
        x=-.079+.1*t
        y=-.219-.021*t+U(-.02,.02)
        r=U(.0018,.0051)
        ball('Flake in brine',(x,y,.001),(r,r*.815,r*.157),rng.choice(['abalone','scale','flesh','navy']),a,(U(-.31,.29),.12,U(-1,1)),8)
    # One torn pectoral fin, lying in the runnel. Each rib curves back from the root.
    b=obj('Fin scrap',(.054,-.235,.0023),parent=a,rot=yaw(-12))
    surface('fin web',(.247,.204,.112),.26,.14,(.024,.043,.046),63,relief=.00008,coat=.23)
    rows=[]
    for i in range(13):
        u=i/12
        L=.046+.031*u+.008*sin(u*3.1)+U(-.004,.004)
        path=[]
        for t in np.linspace(0,1,10):
            x=L*t
            y=(u-.5)*(.012+.036*t)+.009*sin(2.3*t)
            z=.0013*sin(i*1.73+t*3)+.0056*(1-t)**2+.0061*exp(-((t-.62)/.17)**2)*u
            path.append((x,y,z))
        rows.append(path)
        tube('Fin ray',path,[.00142-.00113*float(t) for t in np.linspace(0,1,10)],'abalone' if i%4==0 else 'gum',b,5)
    sheet('Torn web',[v for path in rows for v in path],10,13,'fin web',b,.00061)
    for i in range(9):
        ball('Pink frill',(U(-.009,.006),U(-.008,.007),U(.001,.006)),(.006,.0027,U(.002,.005)),'flesh' if i%3 else 'rose',b,yaw(U(-31,28)),8)
    # Carry streaks across the eased front edge, with mobile highlights.
    for j,x in enumerate((-.168,-.161,-.147,-.032,-.026,.039,.176)):
        w=U(.00084,.0024)
        z=U(-.047,-.021)
        path=[(x+.007,-.225,.00029),(x,-.258,.00048),(x-.001,-.267,.00012),(x,-.272,-.005),(x-.001,-.2745,-.011),(x,-.2762,-.02),(x+.001,-.2766,z)]
        tube('Weep stain',path,[.00022,w,.69*w,.59*w,.78*w,.65*w,.00036],'spilt brine',a,6)
        if j in (0,3,6):
            bead=ball('Sliding bead',(x,-.277,.0),(.00272,.0023,.00411),'drip',a,N=10)
            for f,depth,s in [(0,.012,.18),(14,.017,.5),(28,.019,.82),(36,.029,1),(41,.047,1.13),(44,.058,.81),(46,.061,.023),(54,.061,.002)]:
                bead.location.z=-depth
                bead.scale=(s,s,s*(1+.33*sin(f*.2)))
                for prop in ('location','scale'):bead.keyframe_insert(prop,frame=f+j*5-43)
            for fc in bead.animation_data.action.fcurves:
                fc.modifiers.new('CYCLES')

def steel_wear(q,i,outlines):
    # Beads sit on the varying steel thickness. The grey bloom near the spine
    # gradually gives way to the brighter ground edge.
    rng=random.Random(198+i)
    U=rng.uniform
    xgrid,low,high,thick=zip(*outlines)
    def point(x,f):
        lo,hi,h=[np.interp(x,xgrid,a) for a in (low,high,thick)]
        w=min((hi-lo)*.28,[.0107,.0052][i])
        return (x,lo+w+(hi-.002-lo-w)*f,(.72+.28*f)*h+.00025)
    for j in range(23 if i else 37):
        x=U(-.14,-.005)
        u=U(.024,.89)
        r=U(.00089,.00356)
        ball('Brine on blade',point(x,u),(r*1.36,r,r*.53),'drip',q,(.017,0,U(-.47,.36)),7)
    for k in range(22):
        x=U(-.16,-.043)
        v=U(.56,.954)
        p=point(x,v)
        r=U(.001,.003)
        ball('Patinated spine',p,(r*1.6,r*.52,.00023),'iron' if k%3 else 'rust',q,yaw(U(-18,11)),6)
    for k in range(2):
        x=.086+k*.064+.009*i
        z=.01332-.00156*i-.00082*k
        tube('Open split',[(x-.013,.001,z),(x-.006,.003,z+.00018),(x-.003,.001,z),(x+.004,.004,z),(x+.009,.004,z-.00016)],[.00018,.00103,.00078,.00097,.00014],'nick' if i else 'ink',q,5)
    if not i:
        # Copper wire binding at the bolster on a split pearwood handle.
        for k in range(5):
            t=.0471+.00258*k
            path=[(t+.00131*cos(a+k*.21),.0016+(.0188-.00053*k)*math.copysign(abs(cos(a))**.72,cos(a)),.01238*math.copysign(abs(sin(a))**.67,sin(a))) for a in np.linspace(0,tau,19)]
            tube('Handle repair',path,.00129,'copper' if k in (0,3) else 'brass',q,6)
        tube('Folded wire',[(.047,.004,.0122),(.056,.002,.013),(.054,-.003,.014),(.049,-.006,.0126)],.00136,'copper',q,6)


def frame_repairs(a):
    # Folded corner mends and the bruises left by the iron fittings.
    surface('old zinc',(.294,.258,.171),.39,.61,(.041,.058,.056),78,relief=.00039)
    for s,h in ((-1,1),(1,-1)):
        pts=[(.359,.454),(.219,.454),(.225,.437),(.287,.434),(.339,.386),(.342,.346),(.359,.334)]
        plate('Corner mend',[(s*x,h*z) for x,z in pts],.0024,'old zinc',a,(0,-.0176,0),FR,.00061)
        for j,(x,z) in enumerate([(.348,.355),(.332,.406),(.345,.444),(.282,.445),(.237,.447)]):
            x*=s;z*=h
            mark('Iron bleed',(x,-.01901,z-.0034),.0063,.0083,'rust',a,steps=10)
            screw((x,-.01972,z),a,.0047,'tin' if j==2 else 'iron')
    # Staple holes and bits of invoice left stapled to the frame
    for x,z,turn0 in [(.341,.278,.16),(-.338,-.324,-.077),(.342,-.042,-.14),(-.343,.281,.08)]:
        c=obj('Pin holes',(x,-.0166,z),parent=a,rot=(0,turn0,0))
        for dx in [-.007,.007]:
            mark('Old hole',(dx,-.00031,0),.0024,.0026,'ink',c,steps=7)
            if R.random()<.78:
                tube('Split wood',[(dx,-.00006,.0),(dx+.001,-.00024,-.009),(dx-.001,-.00019,-.027)],[.0012,.00071,.00011],'leather',c,5)
        if x>0:
            plate('Invoice scrap',[(-.016,.009),(.015,.011),(.019,-.003),(.009,-.006),(.002,-.017),(-.005,-.012),(-.014,-.015)],.00071,'greaseproof',c,O,FR,.00016)
            tube('Staple',[(-.007,0,0),(-.007,-.002,0),(.006,-.002,0),(.007,0,0)],.00092,'tin',c,6)
    for j in range(9):
        mark('Rust stain',(-.345+R.uniform(-.009,.01),-.01653,.011-j*.003),R.uniform(.0012,.004),R.uniform(.0019,.0076),'rust',a,steps=8)
    # Pinstripe of dried powder where the timber meets the slate.
    for i in range(43):
        x=R.uniform(-.311,.312)
        mark('Chalk film',(x,-.0101,-.413),R.uniform(.002,.021),R.uniform(.00076,.0032),'paper' if i%4 else 'nick',a,steps=7)

def dial_age(a,dial,cover,mix):
    # Old paper glued over the frame of the dial. Salt gets in under the seal.
    size=768
    y,x=np.mgrid[:size,:size].astype('f')*(.391/size)-.1955
    y=-y
    rng=np.random.default_rng(SEED+711)
    r=np.hypot(x,y)
    spread=r+.004*np.sin(74*x+21*y)+.001*np.sin(215*y+141*x)
    edges=np.clip((spread-.144)/.048,0,1)**2
    pool=np.exp(-((spread-.179)/.0042)**2)
    stain=.34*edges+.11*pool+.106*np.exp(-((y+.143)/.031)**2-((x+.063)/.065)**2)
    for j in range(162):
        ang=rng.uniform(-pi,pi)
        d=rng.uniform(.147,.185) if j%4 else rng.uniform(0,.18)
        rad0=rng.uniform(.00064,.0068)
        px=int((.1955+d*cos(ang))*size/.391)
        py=int((.1955-d*sin(ang))*size/.391)
        region=(slice(max(py-21,0),py+21),slice(max(px-21,0),px+21))
        u=np.hypot(x[region]-d*cos(ang),y[region]-d*sin(ang))/rad0
        stain[region]+=rng.uniform(.041,.183)*(np.exp(-u*u)+np.exp(-((u-.85)/.14)**2))
    v=rng.normal(0,.019,x.shape).astype('f')
    paper=np.array([.673,.571,.393],'f')-np.minimum(.79,stain[:,:,None])*np.array([.584,.638,.523],'f')+v[:,:,None]
    print_finish('Foxed face',paper,.51,.01)
    dial.data.materials[0]=mats['Foxed face']
    for o in (dial,cover):
        uv=o.data.uv_layers.new()
        for lp in o.data.loops:
            p=o.data.vertices[lp.vertex_index].co
            uv.data[lp.index].uv=(.5+p.x/.391,.5+p.y/.391)
    # Wiped glass with one clear window, old finger ridges, and drying splashes.
    u=y+.061-1.97*(x+.018)**2+.083*x
    opacity=.117+.035*np.sin(u*423)+.016*np.sin(u*1057+x*9)+v*.74
    opacity+=.162*edges+.103*np.exp(-((u-.169)/.012)**2)
    opacity*=.62+.38*np.clip(np.abs(u-.058)/.098,0,1)
    for dx,dy,t in [(-.131,.041,-.61),(-.109,.072,-.65),(.134,-.067,.31)]:
        h=(x-dx)*cos(t)+(y-dy)*sin(t)
        l=(y-dy)*cos(t)-(x-dx)*sin(t)
        arc=np.hypot((h+.11*l+.001*sin(t))/.014,(l+4*h*h)/.025)
        opacity+=np.exp(-arc**4)*(.146+.103*np.sin(62*arc+138*l+v*12))
    for j in range(37):
        t=rng.uniform(-3,.16)
        d=rng.uniform(.136,.182)
        dist=np.hypot(x-d*cos(t),y-d*sin(t))
        sz=rng.uniform(.0016,.0069)
        opacity+=rng.uniform(.09,.31)*np.exp(-((dist-sz)/.00068)**2)
    img=bpy.data.images.new(P+'Wiped glass',width=size,height=size,alpha=False)
    img.colorspace_settings.name='Non-Color'
    rgba=np.ones((size,size,4),'f')
    rgba[:,:,:3]=np.clip(opacity[::-1],.014,.73)[:,:,None]
    img.pixels.foreach_set(rgba.ravel());img.update();img.pack()
    nt=mats['Glazing'].node_tree
    tex=nt.nodes.new('ShaderNodeTexImage');tex.image=img
    nt.links.new(tex.outputs[0],mix.inputs[0])
    # Two fine fissures starting at a small crescent impact by the bezel.
    def on_glass(x,z):
        r=math.hypot(x,z)
        y=-np.interp(r,[0,.026,.091,.157,.187],[.0192,.019,.017,.011,.007])
        return (x,y-.00045,z)
    for j,path in enumerate([[(-.178,.054),(-.166,.053),(-.154,.047),(-.141,.049),(-.123,.038),(-.105,.034)],[(-.166,.053),(-.163,.058),(-.151,.066),(-.145,.076),(-.13,.089)], [(-.141,.049),(-.138,.046),(-.127,.027)], [(-.166,.053),(-.157,.043),(-.156,.027),(-.151,.021)]]):
        pts=[on_glass(x,z) for x,z in path]
        tube('Glass fracture',pts,[.00064*(1-.87*i/len(pts)) for i in range(len(pts))],'iron',a,4)
        tube('Fracture glint',[(x,y,z+.00059) for x,y,z in pts],[.00051*(1-.86*i/len(pts)) for i in range(len(pts))],'edge',a,4)
    for j in range(41):
        t=rng.choice([-.73,-2.17,-.34,-1.91,.58])+rng.normal(0,.17)
        d=rng.uniform(.113,.182)
        x,z=d*cos(t),d*sin(t)
        sz=rng.uniform(.00079,.00265) if j%6 else rng.uniform(.0031,.00457)
        p=on_glass(x,z)
        ball('Lens droplet',p,(sz,.62*sz,sz*rng.uniform(.89,1.52)),'drip',a,N=8)
        if j%4==0:
            ball('Glint',(p[0]-.3*sz,p[1]-.52*sz,p[2]+sz*.42),(.31*sz,.21*sz,.22*sz),'edge',a,N=6)
    for j in range(3):
        x,z=[(.116,-.047),(-.047,-.117),(.152,.057)][j]
        o=ball('Sliding condensation',on_glass(x,z),(.00241,.00184,.00325),'drip',a,N=9)
        for f in [0,13,18,25,39,65,75,83,94,123]:
            amt=.024/(1+exp(-(f-17-j*3)*.47))+.043/(1+exp(-(f-82+j*3)*.44))
            o.location=on_glass(x+.002*sin(amt*163),z-amt)
            o.keyframe_insert('location',frame=f)

def chips_on_scale(a):
    state=R.getstate()
    for x,z,w in [(-.128,-.207,.014),(-.092,-.214,.006),(.111,-.195,.008),(.152,-.216,.009),(.063,-.217,.008),(.136,-.202,.005),(.095,-.222,.005),(-.133,-.218,.005)]:
        mark('Cast chip',(x,.05703,z),w,.0053,'rust',a,steps=11)
        mark('Cast chip centre',(x,.05669,z),w*.7,.00357,'iron',a,steps=10)
        for i in range(4):
            mark('Enamel pit',(x+R.uniform(-w*1.24,w*1.24),.0569,z+R.uniform(-.006,.006)),R.uniform(.00086,.0028),R.uniform(.00068,.0021),'iron' if i%3 else 'rust',a,steps=6)
    for x in (-.196,.196):
        for i in range(9):
            t=R.uniform(0,pi*2)
            mark('Iron oxide ring',(x+.009*cos(t),.061+.009*sin(t),-.23458),R.uniform(.002,.0064),R.uniform(.0019,.0054),'rust' if i%2 else 'old zinc',a,O,steps=8)
    R.setstate(state)
    # Exposed spring, the slot and pair of stops under the platform.
    path=[(.0364*cos(t),.163+.0364*sin(t),.224+.045*t/(7*pi)) for t in np.linspace(0,7*pi,87)]
    tube('Coil',path,.00347,'iron',a,6)
    for z in [.228,.265]:
        ring('Limit stop',(0,.163,z),.037,.0021,'brass',a,N=30,k=5)
    box('Index plate',(0,.0188,.234),(.014,.002,.009),'nickel',a,.0007)

def fleck(n,p,par,r,m,ang,tip):
    # Thin convex scale, one nacre edge appears brighter than the others.
    verts=[(0,0,r*.225),(0,0,-r*.115)]
    for k in range(8):
        t=tau*k/8
        verts.append((1.21*r*cos(t),r*sin(t)*(.9+.2*cos(t)),.07*r*sin(2*t)))
    f=[(0,k+2,2+(k+1)%8) for k in range(8)]+[(1,2+(k+1)%8,k+2) for k in range(8)]
    o=mesh(n,verts,f,m,par,p,(tip,.054,ang))
    return o

def pan_residue(q,pr,ding):
    rng=random.Random(734)
    U=rng.uniform
    # The pan above the clear film is empty. Meltwater remains at the low point.
    surface('fish liquor',(.123,.147,.119),.107,.45,(.058,.051,.034),39,(1,3,1),.000074,coat=.44)
    turn('Last melt',O,[(.061,-.0441),(.094,-.0426),(.088,-.04185),(.041,-.0421)],'fish liquor',q,N=49,ratio=.656,warp=lambda r,z,t,i:(r*(1+.039*sin(7*t)+.029*sin(11*t)),z))
    for j in range(34):
        k=rng.choice([13,14,15,16,17,18]) if j<26 else rng.choice([5,6,7])
        t=rng.choice([.46,1.09,1.31,2.37])+U(-.17,.19)
        if k<8:t=-t
        r,z=ding(*pr[k],t,k)
        fleck('Scale on pan',(r*cos(t),.656*r*sin(t),z+(.0008 if k>8 else -.00053)),q,U(.0028,.0061),rng.choice(['scale','nickel','tin','edge']),t-pi/2+U(-.48,.48),.77 if k>8 else .89)
    for j in range(37):
        k=rng.choice([4,5,6,7,8,12,13,15,16])
        t=rng.choice([-2.3,-.73,-1.03,-1.7,1.33])+U(-.19,.19)
        r,z=ding(*pr[k],t,k)
        w=U(.0014,.0045)
        ball('Melt on steel',(r*cos(t),.656*r*sin(t),z+(.00079 if k>8 else -.00092)),(w,w*.79,w*U(.74,1.48)),'drip',q,N=7)
    # Water running off the back wall of the dish towards its low centre.
    # Keep the edges of the streaks dark and taper their wet highlights.
    for j in range(17):
        t=rng.choice([.77,1.7,2.238,2.647])+U(-.187,.189)
        path=[]
        for k in range(rng.choice([13,14,15]),rng.choice([18,19,20])):
            r,z=ding(*pr[k],t,k)
            path.append(((r-.00042)*cos(t),.656*(r-.00042)*sin(t),z+.00036))
            t+=U(-.023,.032)
        tube('Wet track',path,[U(.00036,.00108)*(.32+sin(pi*k/len(path))) for k in range(len(path))],'fish liquor' if j%4 else 'nickel',q,5)
    for k in range(12):
        t=U(.21,2.81)
        path=[]
        for s in np.linspace(t,t+U(.054,.34),7):
            r,z=ding(*pr[14+k%3],s,14+k%3)
            path.append(((r-.0006)*cos(s),.656*(r-.0006)*sin(s),z+.00057))
        tube('Inside scoring',path,.00049,'nickel' if k%3 else 'lead',q,4)
    # Short hammered splice across a crack in the rolled front edge.
    pts=[]
    for t in np.linspace(-2.49,-2.27,8):
        for i in range(5,14):
            r,z=ding(*pr[i],t,i)
            pts.append(((r+.00078)*cos(t),.656*(r+.0014)*sin(t),z+(.00098 if i>9 else -.00048)))
    sheet('Pan splice',pts,9,8,'old zinc',q,.0018)
    for t in [-2.456,-2.31]:
        r,z=ding(*pr[6],t,6)
        ball('Hammer rivet',((r+.00136)*cos(t),.656*(r+.00174)*sin(t),z-.00139),(.005,.004,.004),'copper',q,N=10)

def washup(a,L):
    state=R.getstate()
    rng=random.Random(1099)
    U=rng.uniform
    surface('lime crust',(.634,.612,.487),.614,.01,(.134,.164,.13),137,relief=.00084)
    surface('copper salts',(.193,.402,.309),.56,.18,(.023,.076,.064),101,relief=.00073)
    # Pale streaks follow the outside of the riser below the gland and tape.
    for j in range(14):
        top=-.113 if j<8 else -.279
        h=U(.029,.106 if j<8 else .096)
        psi=U(3.06,4.91)
        w=U(.0009,.0034)
        path=[]
        for k,t in enumerate(np.linspace(0,1,10)):
            ang=psi+.027*sin(7*t+j)+U(-.017,.017)
            path.append((.02544*cos(ang),L+.02544*sin(ang),top-t*h))
        tube('Hard water streak',path,[w*U(.62,1.27)*(1-.091*k) for k in range(10)],'lime crust' if j%3 else 'copper salts',a,5)
    for j in range(29):
        t=U(3.21,4.88)
        z=U(-.039,.038)
        r=.032 if z<.001 else .0316
        mark('Pitted joint',(r*cos(t),L+r*sin(t),z),U(.001,.0052),U(.0023,.013),'rust' if j%4==0 else 'lime crust' if j%3==0 else 'iron',a,(pi/2,0,t+pi/2),steps=7)
    for y,h,r in [(0,.027,.024),(.118,.12,.036),(.118,.14,.025),(.118,.157,.019),(0,.009,.022)]:
        for j in range(5):
            t=U(2.36,5.13)
            path=[]
            w=U(.0013,.0028)
            for k in np.linspace(t,t+U(.19,.91),7):
                rr=r+U(-.0003,.00093)
                path.append((rr*cos(k),y+rr*sin(k),h+U(-.0021,.0024)))
            tube('Valve crust',path,[w*U(.5,1.19) for k in range(7)],'lime crust' if j==0 else 'copper salts' if j!=1 else 'oxide',a,5)
    # Pair of milled collars around an earlier cracked joint.
    for h in [-.211,-.283]:
        ring('Band',(0,L,h),.0262,.00145,'tin',a,N=26,k=5)
        for k in range(3):
            box('Wire crimp',(-.009+.003*k,L-.026,h),(.0031,.0039,.006),'copper' if k==1 else 'iron',a,0)
    for h in [-.393,-.492]:
        for j in range(4):
            t=3.4+.36*j
            tube('Weld',[(.035*cos(k),L+.035*sin(k),h+U(-.001,.001)) for k in np.linspace(t,t+.35,9)],.00164,'rust' if j in (0,3) else 'lime crust',a,5)
    # Worn cake of soap tied up to keep it off the ground.
    surface('carbolic',(.582,.295,.122),.315,0,(.312,.094,.043),27,relief=.00019,coat=.14)
    surface('dry soap',(.644,.411,.212),.49,0,(.386,.136,.082),58)
    surface('tarred yarn',(.262,.19,.091),.6,0,(.041,.03,.016),107,relief=.00048)
    p=(0,.306,.082)
    for k in range(2):
        ring('Knotted twine',(0,p[1]+k*.005,p[2]),.0266,.00234,'rope' if k else 'tarred yarn',a,FR,26,5)
    q=obj('Soap line',(0,p[1],.056),parent=a)
    for t in (-1,1):
        path=[]
        for u in np.linspace(0,1,27):
            path.append((t*(.003+.005*sin(pi*u))+.0013*sin(u*27),.002*cos(u*31+t)+t*(.002+.007*u),-.211*u))
        tube('Tarred string',path,.00228,'rope' if t==1 else 'tarred yarn',q,6)
    for h in [.0,-.199]:
        for k in range(4):
            ring('Serving',(0,0,h-.0032*k),.0067+.00073*sin(k),.00219,'rope' if k%2 else 'tarred yarn',q,(.06,.23*sin(k),.15),12,4,ratio=1 if h==0 else 1.43)
    tube('Twine end',[(.003,-.005,-.005),(.012,.002,-.017),(.016,-.004,-.021),(.014,-.005,-.036),(.019,-.002,-.041)],.00181,'rope',q,5)
    b=obj('Wash soap',(0,0,-.246),parent=q,rot=(.031,-.091,-.22))
    # Flattened and dished by use, hand-rounded corners.
    rows=[]
    for z,w,d in [(-.043,.012,.004),(-.041,.021,.009),(-.035,.025,.012),(-.024,.026,.013),(-.003,.026,.012),(.021,.026,.013),(.031,.025,.012),(.037,.021,.009),(.039,.014,.005)]:
        row=[]
        for t in np.linspace(0,tau,22,endpoint=False):
            x=w*math.copysign(abs(cos(t))**.56,cos(t))
            y=d*math.copysign(abs(sin(t))**.54,sin(t))
            row.append((x+.0012*cos(z*96),y+.00039*cos(t*5+z*107),z+.0011*cos(3*t+z*56)))
        rows.append(row)
    cross_sections('Carbolic',rows,'carbolic',b,0,True)
    typeface('Soap stamp','SOAP',(0,-.01246,-.004),.013,'dry soap',b,FR,.91)
    for dz in [-.012,.004]:
        tube('Stamp rule',[(-.017,-.0124,dz),(0,-.0126,dz),(.016,-.0123,dz)],.00067,'dry soap',b,4)
    for j in range(13):
        x=U(-.017,.018)
        z=rng.choice([U(.014,.028),U(-.032,-.019)])
        mark('Lather',(x,-.01248,z),U(.0009,.0042),U(.0011,.0028),'dry soap',b,steps=6)
    ball('Soap drip',(-.008,-.003,-.042),(.003,.0029,.0056),'drip',b,N=9)
    for f in range(-2,126,2):
        g=wave(f-3)
        q.rotation_euler=(.047*sin(f*.254)+.052*g,.078*sin(f*.256+.67)+.122*g+.046*sin(f*.194-.147),.28*sin(f*.12)+.412*g)
        q.keyframe_insert('rotation_euler',frame=f)
    R.setstate(state)

def damp_glove():
    nt=mats['lilac'].node_tree
    node=nt.nodes.new
    link=nt.links.new
    bs=nt.nodes.get('Principled BSDF')
    tex=nt.nodes.get('Texture Coordinate')
    sep=node('ShaderNodeSeparateXYZ')
    link(tex.outputs['Object'],sep.inputs[0])
    streak=node('ShaderNodeTexNoise')
    streak.inputs['Scale'].default_value=42
    streak.inputs['Detail'].default_value=5.7
    streak.inputs['Roughness'].default_value=.68
    link(tex.outputs['Object'],streak.inputs[0])
    fac=node('ShaderNodeMath');fac.operation='SUBTRACT'
    link(streak.outputs[0],fac.inputs[0]);link(sep.outputs[0],fac.inputs[1])
    mod=node('ShaderNodeMapRange')
    for i,val in enumerate((.601,.74,.0,.91),1):mod.inputs[i].default_value=val
    link(fac.outputs[0],mod.inputs[0])
    mix=node('ShaderNodeMixRGB')
    link(mod.outputs[0],mix.inputs[0])
    link(bs.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    mix.inputs[2].default_value=(.116,.027,.019,1)
    link(mix.outputs[0],bs.inputs['Base Color'])

def cutting_remains(a):
    rng=random.Random(554)
    U=rng.uniform
    # A strip of gills and two small tangles of offal below the scraper.
    surface('gills',(.262,.031,.019),.232,.036,(.069,.006,.012),104,relief=.00022,coat=.24)
    surface('traces',(.298,.088,.041),.246,.08,(.061,.012,.009),104,(1,4,2),.00011,coat=.31)
    for i in range(83):
        x,y=rng.choice([(-.148,.048),(-.161,.013),(-.154,-.23),(-.089,-.236),(.146,-.115),(.191,-.114),(-.094,-.06),(.017,-.232)])
        x=max(-.214,min(.214,x+rng.gauss(0,.019)))
        y=max(-.261,y+U(-.024,.018))
        r=U(.00164,.0055)
        fleck('Loose scale',(x,y,.00106),a,r,rng.choice(['abalone','scale','edge','lead','nickel']),U(0,6),U(-.51,.31))
    for i in range(3):
        ox,oy=[(-.153,.064),(-.174,.006),(-.183,-.218)][i]
        for k in range(3):
            root=U(-.006,.006)
            path=[]
            for u in np.linspace(0,1,16):
                x=ox+root+.009*sin(u*8.8+i+3*k)+.004*sin(u*11.9+k)
                y=oy+(u-.5)*.043+.004*sin(x*431+u*3)
                z=.00163+.0021*k+.0021*sin(13*u+2*k)
                path.append((x,y,z))
            tube('Offal',path,[U(.002,.0047)*(1-.044*j) for j in range(16)],['flesh','gills','rose'][k],a,5)
    path=[(-.166+.049*u,.058+.023*sin(pi*u),.008+.0021*sin(8*u)) for u in np.linspace(0,1,13)]
    tube('Gill arch',path,.0039,'flesh',a,6)
    for j,(x,y,z) in enumerate(path):
        tube('Gill filaments',[(x,y,z),(x+.004,y-.009,z+.0008),(x+.005,y-.019,z-.004)], [.003,.0024,.00038],'gills' if j%3 else 'blood',a,5)
    for j in range(29):
        x=U(-.193,-.013)
        y=-.195-.029*sin(17*x+3)+U(-.019,.023)
        mark('Briny streak',(x,y,.00044),U(.0011,.0089),U(.00098,.0054),'traces' if j%3 else 'gills',a,yaw(-14),steps=7)

def cup_transfer(a):
    # Cobalt anchor fired into the mug. Follow its taper from the rolled foot.
    def pos(t,z,extra=.0002):
        r=min(.0487,.044+.0477*(z+.109))+extra
        return (r*cos(t),r*sin(t),z)
    def line(path,width,mat='ultramarine'):
        tube('Transfer',[pos(5.12+x/.046,z) for x,z in path],width,mat,a,5)
    line([(0,-.062),(-.0003,-.074),(0,-.088)],.00188)
    line([(-.009,-.067),(.009,-.067)],.00138)
    line([(-.015,-.075),(-.014,-.081),(-.006,-.086),(0,-.088),(.007,-.085),(.014,-.08),(.015,-.075)],.00159)
    for s in [-1,1]:
        line([(s*.018,-.079),(s*.015,-.075),(s*.011,-.078)],.00133)
    line([(.004*cos(t),-.059+.004*sin(t)) for t in np.linspace(0,tau,12)],.00124)
    for i,t in enumerate([4.286,4.337,5.465]):
        # Rust caught in old breaks, then a tapering tea stain
        path=[pos(t+.015*sin(k*3.7),-.008-k*(.0043 if i!=1 else .0027),.00039) for k in range(7)]
        tube('Rust under lip',path,[.0021,.0018,.0013,.0011,.0008,.00052,.00011],'stain',a,5)
        if i!=1:
            tube('Tea weep',[pos(t+.014*sin(k*1.9),-.028-k*(.006 if i==0 else .0036),.00018) for k in range(9)],[.00071]*8+[.00016],'wet grounds',a,4)
    state=R.getstate()
    for t,z in [(4.31,-.011),(4.98,-.04),(5.44,-.103),(5.01,-.099)]:
        for j in range(5):
            u=t+R.uniform(-.071,.079)
            mark('Exposed enamel',pos(u,z+R.uniform(-.0029,.004),.00064),R.uniform(.001,.0033),R.uniform(.00084,.0029),'iron' if j%2 else 'rust',a,(pi/2-.048,0,u+pi/2),steps=8)
    for t in [3.92,4.36,4.56,5.62]:
        p=pos(t,R.uniform(-.087,-.021),.00057)
        ball('Tea drop',p,(.00179,.00165,.00266),'tea shine',a,N=7)
    R.setstate(state)

def pail_repair(a):
    # Flax whipping keeps a split on the grip closed.
    for j in range(8):
        ring('Bail whipping',(-.037+.00256*j,-.152,.124),.0164+.00015*j,.00137,'rope' if j not in (0,2,6) else 'tarred yarn',a,(0,pi/2,.054*sin(j)),18,4)
    tube('Bail tie',[(-.038,-.166,.131),(-.031,-.169,.128),(-.024,-.171,.127),(-.023,-.169,.12),(-.029,-.17,.117),(-.033,-.174,.104)],.00151,'rope',a,5)
    # Abraded oxide down the crests of the dents. Follow the actual distorted radius.
    rng=random.Random(9951)
    for j,(t,z,dt,dz,depth) in enumerate(PAIL_DENTS[:3]):
        for i in range(6):
            h=z+rng.uniform(-.34,.31)*dz
            off=rng.uniform(-.18,.16)*dt
            path=[]
            for u in np.linspace(-.61,.68,8):
                th=t+off+u*.27*dt
                zz=h-u*dz*.74+.0017*sin(u*5+i)
                r,z0=bucket_shape(.122+.112*(zz-.016),zz,th)
                path.append(((r+.00052)*cos(th),(r+.00052)*sin(th),z0))
            tube('Pail scrape',path,[.00007,.00042,.00087,.00134,.00071,.00089,.00036,.00009],['rust','tin','dark rim','dark rim','solder','rust'][i],a,5)
    for j in range(15):
        t=rng.uniform(-2.92,.07)
        path=[]
        for u in np.linspace(t,t+rng.uniform(.032,.311),9):
            r,z=bucket_shape(.153,.277,u)
            path.append((r*cos(u),r*sin(u),z+rng.uniform(-.0006,.0007)))
        tube('Bucket rim',path,rng.uniform(.00066,.00159),'tin' if j%3 else 'iron',a,5)

def shop_scraps(a):
    rng=random.Random(17043)
    U=rng.uniform
    # Only the front edge of the cash tin is visible over the fish.
    b=bpy.data.objects[P+'Float']
    for x,y in [(.069,-.085),(.091,-.089),(.111,-.071)]:
        ring('Rubber band',(x,y,.13768),.014,.00076,'gold' if x>.1 else 'maroon',b,yaw(U(-53,74)),18,4,ratio=U(.38,.67))
    for i in range(4):
        x=-.147+.014*i
        mark('Coin rub',(x,-.061,.1373),.0072,.0057,'tin',b,O,steps=9)
    pencil(a,(-.159,.158,.142),-4,'maroon',.114)
    # Loose loop on the twine bobbin.
    sp=bpy.data.objects[P+'Spool']
    p=[(.051*cos(t),.058*sin(t),.176-.029*sin(t*.71)**2-.0022*cos(t*4)) for t in np.linspace(2.6,6.2,36)]
    tube('Slipped winding',p,.00172,'rope',sp,6)
    for i in range(5):
        path=[(.051*cos(t),.052*sin(t),.154-.004*i+.013*sin(t*1.24+i)) for t in np.linspace(3,5.9,18)]
        tube('Bobbin',path,.00145,'tarred yarn' if i==1 else 'rope',sp,5)
