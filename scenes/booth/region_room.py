"""The Last Reel | structure, lamplight and traffic wear. All lengths in metres.
ROOM owns the approach to the viewing sill from the floor, PORT the actual sill.

Tuning guide
- DOOR_KEYS contains story frames and swing angles in degrees. The two closer
  links use that same curve at build time, with their reach checked by acos.
- STAIR_W and INDIRECT_W set both practicals. Only the stair door moves.
- CUTS stores both carpet centres, yaw in radians and their actual dimensions.
- Skin is a small node builder used by wall_paint, fire_door_skin, floor_skin,
  exhaust_stain, contact_metals, rug_material and finish_materials. No callbacks.
- See build() for assembly order. Mesh batches retain separate names per trade.
"""
import math, random
from math import sin, cos, pi, radians, atan2, exp
import bpy
from mathutils import Vector, Matrix
import base as b
from base import W,D,H,LEFT,RIGHT,BACK,FRONT,FLOOR,DADO,DOOR_Y,DOOR_H,DOOR_W

SEED = 19781047
N_TREADS, N_HINGES, N_CLIPS, N_GRILLES = 6, 3, 9, 2
N_SCARS, N_CHIPS, N_SCRAPS, N_OIL = 14, 4, 7, 3
# x, y, heading, length and bend radius of individual marks
HEEL_MARKS = (
    (-2.608,-1.442,.32,.117,.105),(-2.41,-1.376,.215,.054,.192),
    (-2.312,-1.591,.56,.098,.143),(-2.272,-1.608,.38,.049,.161),
    (-2.591,-1.169,-.296,.036,.16),(-1.627,-1.974,-.81,.131,.197),
    (-1.608,-1.988,-.727,.056,.19),(-1.097,-1.808,-.298,.093,.115),
    (-.283,-1.967,.97,.114,.295),(-.28,-1.913,.61,.055,.156),
    (.191,-.661,1.099,.103,.182),(.037,-.442,-.17,.087,.126),
    (1.474,-1.222,.822,.064,.159),(1.712,-1.681,.282,.043,.096))
GRIT = ((LEFT+.066,-2.151,.033,.173,63),(LEFT+.079,-2.71,.044,.114,37),
        (LEFT+.132,-.786,.057,.09,46),(LEFT+.198,-1.823,.052,.024,21),
        (-1.145,-1.092,.018,.09,30),(-.657,-1.71,.14,.031,36),
        (.285,-1.503,.072,.021,23),(1.082,-1.609,.074,.044,14))
CUTS = ((.130,-1.126,-.089,.44,.731),(1.744,-1.283,.109,.422,.628))
TILE, COURSE = .3048, .2032
REPAIRS = {(3,4),(4,4),(12,6)}
J0,J1 = DOOR_Y-DOOR_W/2, DOOR_Y+DOOR_W/2
PIVOT = (LEFT-b.WALL-.009,J0,0)
LAND_X, LAND_Y, LAND_WALL = LEFT-1.18, -.851, -4.72
DOOR_KEYS = [(-14,45.4),(11,44.25),(65,51.65),(109,45.7),(144,47.6),(179,46.9),(255,48.3),(420,46.8),(567,47.4),(735,46.7)]
STAIR_W, INDIRECT_W = 85., 35.
STAIR_RGB, WORK_RGB = (.57,.88,.82), (1.,.62,.324)
RX,RY,RZ=(pi/2,0,0),(0,pi/2,0),(0,0,pi/2)
Z=(0.,0.,0.)
NAME = 'ROOM_'
CAST, M, CACHE = None, {}, {}

# Geometry primitives and shared hardware

def obj(name, data, point=Z, rot=Z, par=None):
    ob=bpy.data.objects.new(NAME+name,data)
    CAST.objects.link(ob)
    if par: ob.parent=par
    ob.location=point
    ob.rotation_euler=rot
    return ob

def mesh(name, v, f, mat, point=Z, rot=Z, par=None, edge=0, seg=2, ids=None):
    me=bpy.data.meshes.new(NAME+name)
    me.from_pydata(v,[],f)
    for m in ([mat] if type(mat)==str else mat):
        me.materials.append(M[m])
    if ids is not None: me.polygons.foreach_set("material_index",ids)
    me.update()
    ob=obj(name, me, point, rot, par)
    if edge:
        mo=ob.modifiers.new("Rolled edge","BEVEL")
        mo.width=edge
        mo.segments=seg
        mo.harden_normals=True
    return ob

FACES=((0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6))
def boxes(name, batch, mat, edge, seg=2, par=None):
    vs=[];fs=[];ids=[]
    for rec in batch:
        (u,v,w),(dx,dy,dz)=rec[:2]
        i=len(vs)
        vs.extend((u+x*dx,v+y*dy,w+z*dz) for z in (-.5,.5) for y in (-.5,.5) for x in (-.5,.5))
        fs.extend(tuple(i+k for k in face) for face in FACES)
        if len(rec)>2: ids.extend((rec[2],)*6)
    return mesh(name,vs,fs,mat,par=par,edge=edge,seg=seg,ids=ids or None)

def box(name,point,dims,mat,edge=.001,rot=Z,par=None,seg=2):
    key='b',dims,mat,edge,seg
    if key in CACHE:
        proto=CACHE[key]
        ob=proto.copy()
        ob.name=NAME+name
        CAST.objects.link(ob)
        ob.parent=par
        ob.location=point
        ob.rotation_euler=rot
    else:
        ob=boxes(name,[(Z,dims)],mat,edge,seg,par)
        ob.location=point
        ob.rotation_euler=rot
        CACHE[key]=ob
    return ob

def span(name,x0,x1,y0,y1,z0,z1,mat,edge=.001):
    return box(name,((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),(x1-x0,y1-y0,z1-z0),mat,edge)

def turn(name,loc,profile,mat,rot=Z,par=None,n=24,cap=True):
    """Radial sections in order up the axis. May turn back inside a hollow part."""
    key='r',tuple(profile),mat,n,cap
    if key in CACHE:
        return obj(name,CACHE[key],loc,rot,par)
    v=[(r*cos(j*2*pi/n),r*sin(j*2*pi/n),z) for r,z in profile for j in range(n)]
    f=[]
    for a in range(0,len(v)-n,n):
        for i in range(n):
            b0=a+i; b1=a+(i+1)%n
            f.append((b0,b1,b1+n,b0+n))
    if cap:
        f.extend((tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))))
    ob=mesh(name,v,f,mat,loc,rot,par)
    for i in range(len(profile)-1):
        if abs(profile[i][1]-profile[i+1][1])>1e-7:
            for j in range(n): ob.data.polygons[i*n+j].use_smooth=True
    CACHE[key]=ob.data
    return ob

def rod(name,a,c,r,mat,par=None,n=14,lip=0):
    a,c=Vector(a),Vector(c)
    d=c-a; h=d.length/2
    p=[(r,-h),(r,h)]
    if lip: p=[(r-lip,-h),(r,-h+lip),(r,h-lip),(r-lip,h)]
    return turn(name,(a+c)*.5,p,mat,d.to_track_quat('Z','Y').to_euler(),par,n)

def colmat(name,color,rough=.52,metal=0,light=0):
    m=bpy.data.materials.new(NAME+name)
    M[name]=m
    m.diffuse_color=(*color,1.)
    m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    for socket,val in (("Base Color",(*color,1.)),("Roughness",rough),("Metallic",metal)):
        p.inputs[socket].default_value=val
    if light:
        p.inputs["Emission Color"].default_value=(*color,1.)
        p.inputs["Emission Strength"].default_value=light
    return m

def paint(name,lo,hi):
    m=colmat(name,hi,.67)
    t=m.node_tree
    p=t.nodes.get('Principled BSDF')
    geo=t.nodes.new("ShaderNodeNewGeometry")
    sep=t.nodes.new("ShaderNodeSeparateXYZ")
    lt=t.nodes.new('ShaderNodeMath');lt.operation='LESS_THAN'
    lt.inputs[1].default_value=DADO
    mix=t.nodes.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value=(*hi,1)
    mix.inputs[2].default_value=(*lo,1)
    for out,inp in [(geo.outputs[0],sep.inputs[0]),(sep.outputs[2],lt.inputs[0]),(lt.outputs[0],mix.inputs[0]),(mix.outputs[0],p.inputs['Base Color'])]: t.links.new(out,inp)
    return m

def palette():
    paint('Joint',(.06,.112,.088),(.293,.266,.216))
    colmat('Portland',(.09,.080,.069),.75)
    colmat('Buff',(.449,.38,.265),.82)
    colmat('Skirt',(.037,.048,.039),.47)
    colmat('Baked green',(.051,.094,.075),.38,.13)
    colmat('Door',(.076,.118,.1),.43,.14)
    colmat('Stop',(.019,.025,.022),.7)
    colmat('Lino',(.105,.08,.054),.42)
    colmat('Repair',(.125,.113,.086),.47)
    colmat('Pewter',(.314,.305,.276),.34,.75)
    colmat('Old brass',(.41,.264,.123),.29,.82)
    colmat('Bronze',(.112,.083,.047),.41,.73)
    colmat('Black steel',(.042,.046,.043),.35,.68)
    colmat('Shade',(.33,.305,.224),.31,.32)
    colmat('EMIT_stair_diffuser',STAIR_RGB,light=2.)
    colmat('EMIT_opal',WORK_RGB,light=2.)

# Shell and stair

def floor():
    span('Slab',LEFT-.023,RIGHT+.023,BACK-.034,FRONT,-.145,FLOOR-.004,'Stop',0)
    batch=[]
    for i in range(math.ceil(W/TILE)):
        for j in range(math.ceil(D/TILE)):
            x0=LEFT+i*TILE; y0=FRONT-j*TILE
            dx=RIGHT-x0 if RIGHT-x0<TILE+.01 else TILE
            dy=y0-BACK if y0-BACK<TILE+.01 else TILE
            if min(dx,dy)<.01: continue
            batch.append(((x0+dx/2,y0-dy/2,FLOOR-.0021),(dx-.00084,dy-.00084,.0042),int((i,j) in REPAIRS)))
    boxes('Foot square inlaid linoleum',batch,['Lino','Repair'],.00062,1)

def blockwork():
    rng=random.Random(SEED)
    for side,edge,sign,runs in [
        ('East',RIGHT,-1,[(BACK,FRONT,0)]),
        ('West',LEFT,1,[(BACK,J0,0),(J1,FRONT,0),(J0,J1,DOOR_H)]),
        ('Back',BACK,1,[(LEFT,RIGHT,0)])]:
        batch=[]
        for a,c,base in runs:
            def dim(u,w,d,z,thick,h):
                if side=='Back': return ((u,edge+d*sign,z),(w,thick,h))
                return ((edge+d*sign,u,z),(thick,w,h))
            box('Pointing '+side,*dim((a+c)/2,c-a+(.066 if side=='Back' else 0.),-(b.WALL+.0031)/2,(H+base)/2,b.WALL-.0031,H-base),'Joint',0)
            for row in range(15):
                bottom=max(row*COURSE,base); top=(row+1)*COURSE if row<14 else H
                if bottom>=top:continue
                start=(LEFT if side=='Back' else BACK)-(row%2)*COURSE
                for col in range(16):
                    x=max(a,start+col*2*COURSE)
                    y=min(c,start+(col+1)*2*COURSE)
                    if y-x<.012:continue
                    gap=rng.uniform(.003,.005)
                    batch.append(dim((x+y)/2,y-x-gap,-.024-rng.uniform(0,.00083),(bottom+top)/2,.048,top-bottom-.004))
        boxes('Painted CMU '+side,batch,'Masonry',.0035,2)

def skirting():
    for side,edge,sign,a,c in [('West',LEFT,1,BACK,J0-.056),('West',LEFT,1,J1+.056,FRONT),('East',RIGHT,-1,BACK,FRONT),('Back',BACK,1,LEFT+.012,RIGHT-.012)]:
        for z,h,offset,w in ((.054,.108,.006,.014),(.009,.017,.014,.014),(.108,.005,.004,.010)):
            pos=(edge+sign*offset,(a+c)*.5,z)
            dim=(w,c-a,h)
            if side=='Back': pos=pos[1],pos[0],z; dim=dim[1],dim[0],h
            box('Coved base '+side,pos,dim,'Skirt',.0023)

def ceiling():
    span('Ceiling',LEFT-.035,RIGHT+.035,BACK-.046,FRONT,H,H+.14,'Buff',0)
    # Paint-filled fillet on the ceiling and a thin closure at each return to PORT.
    for x,sg in ((LEFT,1),(RIGHT,-1)):
        box('Ceiling bead',(x+sg*.004,-D*.5,H-.006),(.014,D,.016),'Buff',.004)
        box('Corner close',(x+sg*.004,-.008,H*.5),(.014,.016,H),'Joint',.003)
    box('Ceiling bead',(0,BACK+.005,H-.005),(W,.015,.015),'Buff',.004)

def stairs():
    # Dogleg stair. First cross the intermediate landing to the far stringer.
    far,bend=LAND_WALL,LAND_Y
    span('Top landing',LAND_X,LEFT-.01,-2.94,-.11,-.16,0,'Portland',.004)
    span('Across well',far,LAND_X,bend,-.11,-.16,0,'Portland',.004)
    span('Stair end',far-.1,LEFT-b.WALL+.01,-.11,0,-1.425,H,'Stair render')
    span('Stair shell',far-.1,far,-3.35,-.11,-1.425,H,'Stair render')
    span('Landing return',LAND_X,LEFT-b.WALL+.01,-3.04,-2.94,-1.425,H,'Stair render')
    span('Stair ceiling',far,LEFT-b.WALL,-3.35,-.11,H,H+.05,'Buff')
    span('Well end',far,LAND_X,-3.46,-3.35,-1.425,H,'Stop')
    span('Well inside',LAND_X,LAND_X+.12,-3.35,bend,-1.425,-.08,'Portland')
    span('Dim lower turn',far,LAND_X,-3.35,bend,-1.425,-1.27,'Stop')
    span('Return closure',LAND_X,LAND_X+.14,-3.36,-2.942,-1.42,H,'Stair render')
    for k in range(N_TREADS):
        y=bend-k*.282; z=-.179*(k+1)
        span('Precast tread',far,LAND_X,y-.282,y,z-.232,z,'Portland',.006)
        span('Steel nosing',far,LAND_X,y-.296,y-.241,z-.016,z+.002,'Pewter',.002)
    stair_rail()

def tube(name,path,r,mat,par=None,n=21):
    """Swept circular section around a planar path, no overlapping end caps."""
    v=[];f=[]
    for j,p in enumerate(path):
        t=(Vector(path[min(len(path)-1,j+1)])-Vector(path[max(0,j-1)])).normalized()
        u=Vector((1.,0.,0.))
        w=t.cross(u).normalized()
        for k in range(n):
            a=k*2*pi/n
            v.append(Vector(p)+r*(cos(a)*u+sin(a)*w))
            if j:
                x=(j-1)*n+k; y=(j-1)*n+(k+1)%n
                f.append((x,y,y+n,x+n))
    ob=mesh(name,v,f,mat,par=par)
    for poly in ob.data.polygons: poly.use_smooth=True
    return ob

def stair_rail():
    x=LAND_X-.059
    y0=LAND_Y
    z0=.832
    slope=.179/.282
    # The rail was bent hot from black gas pipe, spliced just below the bend.
    a=math.atan(slope); R=.184
    off=R*math.tan(a/2)
    path=[(x,-.108,z0),(x,y0+.15,z0)]
    for j in range(13):
        theta=a*j/12
        path.append((x,y0+off-R*sin(theta),z0-R+R*cos(theta)))
    end=(x,y0-1.677,z0-1.677*slope)
    path.extend(((x,y0-.219,z0-.219*slope),end))
    tube('Pipe handrail',path,.022,'Rail',n=26)
    rod('End stop',(x,-.123,z0),(x,-.109,z0),.052,'Black steel',n=28,lip=.004)
    rod('Drive cap',end,(x,end[1]-.018,end[2]-.018*slope),.023,'Bronze',n=22,lip=.003)
    for u in (.156,.213):
        rod('Threaded sleeve',(x,y0-u,z0-slope*u),(x,y0-u-.052,z0-slope*(u+.052)),.026,'Black steel',n=22,lip=.002)
    for y in (-.56,y0-.408,y0-1.526):
        z=z0+slope*min(0,y-y0)
        foot=-.179*math.ceil(max(y0-y,0.)/.282)
        rod('Stair post',(x,y,foot),(x,y,z),.016,'Black steel',n=18)
        turn('Post foot',(x,y,foot),[(.047,-.002),(.047,.008),(.04,.012),(.028,.013),(.021,.023),(.021,.059),(.019,.061)],'Black steel',n=24)
        for j in range(3):
            t=2*pi*j/3+.23
            q=x+.035*cos(t); b0=y+.035*sin(t)
            rod('Post bolt',(q,b0,foot+.01),(q,b0,foot+.019),.008,'Pewter',n=6,lip=.001)
        rod('Socket',(x,y,z-.06),(x,y,z-.007),.021,'Black steel',n=20,lip=.002)
    # Bottom edge of the stair enamel, where the wall meets each tread.
    for k in range(N_TREADS):
        y=y0-k*.282; z=-.179*(k+1)
        span('Stair margin',LAND_WALL,LAND_WALL+.019,y-.282,y,z-.009,z+.156,'Skirt',.003)
    span('Landing margin',LAND_WALL,LAND_WALL+.019,y0,-.11,0,.138,'Skirt',.003)
    span('End margin',LAND_WALL,LEFT-b.WALL,-.131,-.11,0,.138,'Skirt',.003)
    span('Bullnose at return',LAND_WALL,LAND_X,LAND_Y-.016,LAND_Y+.05,-.023,.003,'Pewter',.004)
    for j in range(4):
        span('Grip',LAND_WALL+.024,LAND_X-.022,LAND_Y+j*.01,LAND_Y+.005+j*.01,.003,.005,'Skirt',.0005)
    # Quarter-round toe along the flight, and an edge stringer on the well side.
    span('Well kerb',LAND_X,LAND_X+.046,y0-1.772,y0,-.197,.075,'Skirt',.006)
    span('Well toe',LAND_X-.01,LAND_X+.048,y0-1.771,y0,.065,.081,'Black steel',.003)

# Fire door and lighting assemblies

def jamb():
    for y,s in ((J0,-1),(J1,1)):
        box('Pressed buck',(LEFT-.095,y+.002*s,DOOR_H/2),(.20,.015,DOOR_H),'Baked green',.0023)
        box('Casing',(LEFT+.009,y+.024*s,DOOR_H/2),(.023,.06,DOOR_H),'Baked green',.003)
        box('Rebate',(LEFT-.078,y-.009*s,DOOR_H/2),(.121,.023,DOOR_H),'Baked green',.003)
    box('Header',(LEFT-.095,DOOR_Y,DOOR_H),(.20,DOOR_W,.018),'Baked green',.002)
    box('Header trim',(LEFT+.009,DOOR_Y,DOOR_H+.024),(.023,DOOR_W+.108,.06),'Baked green',.003)
    box('Threshold',(LEFT-.089,DOOR_Y,.004),(.248,DOOR_W-.019,.009),'Pewter',.003)

def lockset(leaf):
    # The thin paint and brass catch light differently around the lock.
    rng=random.Random(SEED+428)
    for sign in (-1,1):
        x=.026+sign*.0225
        axis=(0,sign*pi/2,0)
        def part(name,profile,mat,n=32):
            return turn(name,(x,.837,1.065),profile,mat,axis,leaf,n)
        part('Rose',[(.039,-.001),(.041,.001),(.041,.003),(.039,.005),(.037,.005),
             (.036,.003),(.034,.003),(.033,.006),(.029,.007),(.019,.008),(.015,.011)],'Knob brass')
        part('Spindle',[(.014,.007),(.016,.012),(.014,.016),(.012,.019),(.011,.032),(.014,.037)],'Bronze',24)
        part('Knob',[(.012,.031),(.018,.033),(.0245,.036),(.0291,.042),
             (.031,.046),(.032,.053),(.031,.059),(.029,.064),(.022,.069),(.014,.072),(.009,.0726)],'Knob brass',40)
        part('Knob bead',[(.032,.052),(.0326,.0526),(.0326,.054),(.032,.0545)],'Old brass')
        part('Face socket',[(.0085,.072),(.0085,.0735),(.0073,.0743)],'Bronze')
        if sign==1:
            box('Privacy turn',(x+.075,.837,1.065),(.005,.004,.014),'Old brass',.0014,(.196,0,0),leaf)
        else:
            box('Key socket',(x-.0744,.837,1.065),(.00042,.003,.011),'Stop',0,par=leaf)
        for h in (-1,1):
            screw((x+.0068*sign,.837+.027*h,1.065), (sign,0,0),'Pewter',leaf,r=.00345,twist=rng.uniform(0,pi))
    # Nicks near the escutcheon, jamb side. Warm primer beneath dark lacquer.
    v=[];f=[];ids=[]
    for k in range(34):
        y0=rng.uniform(.787,.899)
        z0=rng.gauss(1.033,.082)
        radius=rng.uniform(.041,.112)
        t0=rng.uniform(.3,2.3)
        span=rng.uniform(.07,.32)
        for i in range(7):
            t=t0+span*i/6
            for w in [-1,1]:
                rad=radius+w*rng.uniform(.00022,.00081)
                v.append((.04868,y0+rad*cos(t)*.087+(i-3)*.0012,z0+rad*sin(t)*.52))
            if i:
                q=len(v)-1
                f.append((q-3,q-1,q,q-2))
                ids.append(int(k%3==0))
    mesh('Under keys',v,f,('Old undercoat','Bronze'),par=leaf,ids=ids)
    # Two folded returns and a painted seam on the leading edge.
    for y in (.023,.904):
        box('Lock seam',(.04857,y,1.06),(.00034,.00165,2.076),'Baked green',.00013,par=leaf,seg=1)
    for k in range(17):
        z=rng.choice((.389,1.145,1.36,1.986))+rng.gauss(0,.066)
        if z>2.096:continue
        patch('Chipped hem',(.04884,.905,z),rng.uniform(.001,.012),rng.uniform(.00045,.0023),'Old undercoat',rng,leaf,RY,n=11)
    for i in range(2):
        # A top plate held the old closer. Filled holes, a pair of rusty screw heads.
        y=.52+i*.09
        screw((.0486,y,2.035),(1,0,0),'Bronze',leaf,r=.0051,twist=rng.uniform(0,pi))

def contact_metals():
    colmat('Rail',(.085,.076,.062),.42,.63)
    colmat('Knob brass',(.358,.222,.084),.295,.81)
    colmat('Old undercoat',(.241,.181,.1),.63)
    s=Skin('Rail')
    n=s.geo.outputs['Normal']
    up=s.vec('DOT_PRODUCT',n,(0,0,1))
    chatter=s.noise(97.,2)
    scratch=s.noise(23.,4)
    rubbed=s.remap(s.mad(scratch,.77,up),.565,1.32)
    col=s.mix(rubbed,(.026,.034,.033),(.18,.161,.131))
    s.finish(s.mix(1.,col,s.mad(scratch,.93,.53),'MULTIPLY'),s.mad(rubbed,-.246,.465),chatter,.00052,.27)
    s=Skin('Knob brass',True)
    pits=s.noise(130.,3)
    oxide=s.noise(48.,3)
    tint=s.remap(oxide,.337,.641)
    gloss=s.remap(s.xyz[2],.0,.044)
    bronze=s.mix(tint,(.173,.107,.059),(.456,.267,.083))
    color=s.mix(s.mul(gloss,.35),bronze,(.536,.336,.143))
    rough=s.mad(gloss,-.176,s.mad(pits,.19,.288))
    s.finish(color,rough,pits,.000134,.26)


def door():
    leaf=obj('Extractor draught',None,PIVOT)
    box('Fire leaf',(.026,.46,1.060),(.045,.900,2.089),'Door',.003,par=leaf)
    lockset(leaf)
    for frame,angle in DOOR_KEYS:
        leaf.rotation_euler.z=radians(angle)
        leaf.keyframe_insert(data_path='rotation_euler',index=2,frame=frame)
    b.story(leaf)
    return leaf

def area(name,loc,c,watts,w,d,rot):
    data=bpy.data.lights.new(NAME+'LAMP_'+name,'AREA')
    data.color=c
    data.energy=watts
    data.shape='RECTANGLE'; data.size=w; data.size_y=d
    return obj('LAMP_'+name,data,loc,rot)

def stair_sconce():
    # A lipped sheet-metal reflector, angled across the landing towards the top step.
    x,y,z=b.STAIR_LIGHT
    tilt=-.452; rot=(0,tilt,0)
    length=1.398
    sh=obj('Stair fixture',None,b.STAIR_LIGHT,rot)
    box('Stair shield',(0,0,.077),(.202,length+.094,.067),'Baked green',.009,par=sh)
    box('Prismatic cover',(0,0,.027),(.126,length+.014,.049),'EMIT_stair_diffuser',.014,par=sh)
    for s in (-1,1):
        u=x+sin(tilt)*.09
        rod('Stair hanger',(u,y+s*.584,z+.077),(u,y+s*.584,H),.014,'Black steel')
        rod('Supply bush',(u,y+s*.584,H-.039),(u,y+s*.584,H),.032,'Pewter',lip=.003)
        box('Cowl end',(0,s*(length/2+.027),.05),(.21,.037,.121),'Baked green',.005,par=sh)
        box('Shade fold',(s*.091,0,.034),(.018,length+.02,.058),'Baked green',.003,par=sh)
    for j in range(9):
        box('Diffuser prism',(.012*(j-4),0,.0037),(.006,length,.003),'EMIT_stair_diffuser',.0012,par=sh)
    area('stairs',b.STAIR_LIGHT,STAIR_RGB,STAIR_W,.084,length,rot)

def lamps():
    stair_sconce()
    x,y,z=b.INDIRECT
    box('Enamel trough',(x,y,z-.056),(.864,.275,.051),'Shade',.018)
    box('Indirect opal',(x,y,z-.025),(.729,.161,.043),'EMIT_opal',.017)
    for s in (-1,1):
        box('Cutoff',(x,y+s*.14,z-.024),(.86,.012,.087),'Shade',.005)
    area('indirect',b.INDIRECT,WORK_RGB,INDIRECT_W,.75,.15,(pi,0,0))


def screw(loc,axis,mat='Pewter',par=None,r=.004,twist=0):
    a=Vector(axis).normalized()
    ob=turn('Slotted screw',loc,[(r,-.001),(r,.00042),(.78*r,.00154)],mat,a.to_track_quat('Z','Y').to_euler(),par,n=10)
    box('Slot',(0,0,.00156),(r*1.33,r*.21,.00016),'Stop',0,(0,0,twist),ob)
    return ob

def patch(name,loc,dx,dy,mat,rng,par=None,rot=Z,n=18,distortion=.29):
    v=[]
    for j in range(n):
        a=(j+rng.uniform(-.2,.2))*2*pi/n
        d=1+rng.uniform(-distortion,distortion)
        v.append((dx*cos(a)*d,dy*sin(a)*d,0))
    return mesh(name,v,[tuple(range(n))],mat,loc,rot,par)

def kickplate(leaf):
    # One fixing fell out and the pressed nickel strip springs forward there.
    rng=random.Random(SEED+10)
    v=[];f=[]
    for j in range(7):
        z=.033+j*.033
        for i in range(23):
            y=.032+.856*i/22
            x=.04872+.018*(max(0,i-19)/3)**2*max(0,1-j*.36)**2
            k=len(v)
            v.append((x,y,z))
            if i*j: f.append((k-24,k-23,k,k-1))
    kick=mesh('Pulled kickplate',v,f,'Kick nickel',par=leaf)
    shell=kick.modifiers.new('Stamped tin','SOLIDIFY'); shell.thickness=.0019; shell.offset=1
    rim=kick.modifiers.new('Cut edge','BEVEL'); rim.width=.00068;rim.segments=2
    for j in range(2):
        for y in (.048,.318,.598,.872):
            if j==0 and y>.87:
                rod('Lost screw',(.055,y,.05),(.061,y,.05),.0043,'Stop',leaf)
            else:
                screw((.0507,y,.05+.164*j),(1,0,0),'Bronze',leaf,twist=rng.random()*pi)
    for k in range(12):
        patch('Toe scratch',(.05072,rng.uniform(.55,.77),rng.uniform(.061,.165)),
              .00078,rng.uniform(.003,.026),'Pewter',rng,leaf,(0,pi/2,.0),10)

def hinges(leaf):
    for z in (.244,1.072,1.933)[:N_HINGES]:
        rod('Hinge pin',(*PIVOT[:2],z-.06),(*PIVOT[:2],z+.06),.006,'Bronze',n=12)
        for i in range(5):
            p=leaf if i%2 else None
            x,y=(0,0) if p else PIVOT[:2]
            t=z-.055+i*.022
            rod('Hinge knuckle',(x,y,t),(x,y,t+.0216),.010,'Bronze' if i%2 else 'Pewter',p,14,.0007)
        box('Butt leaf',(.004,.019,z),(.003,.039,.11),'Bronze',.0007,par=leaf)
        box('Butt base',(PIVOT[0]+.024,J0+.006,z),(.047,.003,.11),'Bronze',.0008)
        for k in (-1,1):
            screw((PIVOT[0]+.033,J0+.008,z+.034*k),(0,1,0),'Bronze',twist=z*5)

def door_trim(leaf):
    rng=random.Random(SEED+6)
    box('Mortise edge',(.026,.9105,1.065),(.031,.002,.159),'Pewter',.0008,par=leaf)
    box('Bevelled latch',(.026,.917,1.065),(.013,.012,.024),'Old brass',.002,(0,0,-.21),leaf)
    for z in (.998,1.132):
        screw((.026,.911,z),(0,1,0),'Bronze',leaf,twist=1.42)
    box('Strike',(LEFT-.158,J1-.006,1.065),(.089,.004,.122),'Old brass',.001)
    box('Keeper recess',(LEFT-.168,J1-.0082,1.065),(.023,.001,.034),'Stop',.0004)
    for z in (1.02,1.11):
        screw((LEFT-.168,J1-.008,z),(0,-1,0),'Pewter',twist=1.21)
    for i,(y,z) in enumerate(((J1+.009,1.111),(J1+.014,.336),(J1+.017,1.069),(J0-.026,.699))[:N_CHIPS]):
        patch('Primer showing',(LEFT+.02065,y,z),.006 if i else .014,.0043,'Primer',rng,rot=RY)
    for y in (J0-.047,J1+.047):
        box('Fold of casing',(LEFT+.020,y,DOOR_H/2),(.005,.008,DOOR_H),'Baked green',.002)
    # Ribbed aluminium sill, dark rubber inlay and six countersunk screws.
    for x in (-.18,-.149,-.118,-.087,-.056,-.025,.006):
        box('Saddle grooves',(LEFT+x,DOOR_Y,.009),(.005,.883,.0016),'Skirt',.0007,seg=1)
    for x in (-.195,.024):
        for y in (J0+.061,DOOR_Y,J1-.061):
            screw((LEFT+x,y,.0086),(0,0,1),'Bronze',twist=rng.random()*pi)
    # Dull line left in the landing finish by a dragging bottom corner.
    v=[];f=[]
    for k in range(89):
        a=radians(2+k*.91); rad=.892+.00095*sin(a*15)
        for q in (-1,1):
            r=rad+q*rng.uniform(.0006,.0026)
            v.append((PIVOT[0]-r*sin(a),J0+r*cos(a),.00015))
        if k and rng.random()<.82:f.append((2*k-2,2*k,2*k+1,2*k-1))
    mesh('Swing scar',v,f,'Rubber trace')

def closer(leaf):
    # Surface-mounted closer. Two pinned links of fixed length, baked analytically.
    A=Vector((LEFT+.058,J0+.28,2.085))
    B=Vector((.087,.348,2.078))
    box('Hydraulic carrier',(LEFT+.034,J0+.263,DOOR_H+.051),(.062,.275,.081),'Baked green',.006)
    rod('Closer cylinder',(LEFT+.055,J0+.148,DOOR_H+.059),(LEFT+.055,J0+.43,DOOR_H+.059),.039,'Bronze',n=26,lip=.007)
    rod('Valve cap',(LEFT+.055,J0+.416,DOOR_H+.059),(LEFT+.055,J0+.443,DOOR_H+.059),.031,'Pewter',n=8,lip=.002)
    rod('Return cam',(A.x,A.y,A.z-.012),(A.x,A.y,DOOR_H+.113),.022,'Bronze',n=20,lip=.004)
    rod('Worn pivot',(A.x,A.y,A.z-.011),(A.x,A.y,A.z+.019),.024,'Old brass',n=20,lip=.002)
    box('Shoe',(.067,B.y,2.051),(.046,.082,.031),'Bronze',.003,par=leaf)
    rod('Clevis',(.087,B.y,2.06),(.087,B.y,2.092),.012,'Pewter',leaf)
    l1,l2=.265,.298
    arm=obj('Closer arm',None,A)
    box('Arm',(l1/2,0,0),(l1,.018,.011),'Bronze',.002,par=arm)
    rod('Elbow',(l1,0,-.026),(l1,0,.011),.014,'Pewter',arm,20,.001)
    link=obj('Closer stay',None,Z)
    rod('Stay',(0,0,0),(l2,0,0),.006,'Bronze',link)
    rod('Adjusting sleeve',(l2-.135,0,0),(l2-.021,0,0),.009,'Old brass',link,12,.001)
    rod('Jam nut',(l2-.149,0,0),(l2-.137,0,0),.011,'Pewter',link,6)
    fc=leaf.animation_data.action.fcurves[0]
    for g in range(-14,b.TOTAL+17,3):
        q=Vector(PIVOT)+Matrix.Rotation(fc.evaluate(g),3,'Z')@B
        d=q-A; d.z=0
        theta=atan2(d.y,d.x)-math.acos((l1*l1+d.length_squared-l2*l2)/(2*l1*d.length))
        arm.rotation_euler.z=theta
        join=A+Vector((l1*cos(theta),l1*sin(theta),-.012))
        link.location=join
        link.rotation_euler.z=atan2(q.y-join.y,q.x-join.x)
        arm.keyframe_insert('rotation_euler',index=2,frame=g)
        link.keyframe_insert('rotation_euler',index=2,frame=g)
        link.keyframe_insert('location',frame=g)
    b.story(arm,link)

def conduits():
    x,y,z=b.INDIRECT
    zc=H-.018
    for sign in (-1,1):
        rod('Galvanized conduit',(x,y,zc),(sign*RIGHT,y,zc),.0105,'Pewter')
        for a in (.825,1.963):
            rod('Sleeve',(sign*(a-.042),y,zc),(sign*(a+.042),y,zc),.014,'Pewter',lip=.002)
        box('Ceiling junction',(sign*(RIGHT-.064),y,zc-.006),(.124,.11,.048),'Baked green',.006)
        rod('Lamp stem',(sign*.279,y,z-.078),(sign*.279,y,H),.011,'Bronze')
        rod('Lock ring',(sign*.279,y,H-.041),(sign*.279,y,H-.016),.024,'Pewter',lip=.003)
    for i,cx in enumerate((-2.43,-1.77,-1.077,-.586,.549,.951,1.39,1.883,2.529)[:N_CLIPS]):
        box('Saddle foot',(cx,y,H-.002),(.021,.079,.005),'Pewter',.001)
        rod('Pipe clip',(cx-.008,y,zc),(cx+.008,y,zc),.015,'Pewter',lip=.001)
        for s in (-1,1):
            screw((cx,y+.029*s,H-.004),(0,0,-1),'Black steel',r=.0038,twist=2*i)
def airgrilles():
    for k,(x,y,yaw) in enumerate(((LEFT,-2.35,0),(RIGHT,-.703,pi))[:N_GRILLES]):
        root=obj('Air inlet',None,(x,y,.294),(0,0,yaw))
        box('Filter',(.007,0,0),(.018,.477,.253),'Stop',.003,par=root)
        for s in (-1,1):
            box('Grille stile',(.019,.226*s,0),(.012,.029,.25),'Baked green',.002,par=root)
            box('Grille rail',(.019,0,.115*s),(.012,.426,.021),'Baked green',.002,par=root)
            for h in (-1,1):
                screw((.025,s*.226,h*.108),(1,0,0),'Bronze',root,twist=s*.88+h*.18)
        for j in range(10):
            z=.0199*(j-4.5)
            if j!=3 or k:
                box('Louvre',(.021,0,z),(.017,.423,.0028),'Baked green',.001,(0,-.74,0),root,1)
            else:
                # Stepped kink from the waste tin knocking against the grille.
                v=[];f=[]
                for i,(u,d) in enumerate(((-.211,0),(-.07,0),(.01,-.008),(.06,-.006),(.14,0),(.211,0))):
                    v.extend(((.014,u,z-.007+d),(.028+d,u,z+.007+d)))
                    if i: f.append((2*i-2,2*i-1,2*i+1,2*i))
                ob=mesh('Bent fin',v,f,'Baked green',par=root)
                ob.modifiers.new('Gauge','SOLIDIFY').thickness=.002

def carry_wire(parent):
    """The tin's carrying bail rests against the side, with a worn wood sleeve."""
    v=[];f=[]
    n=12
    for j in range(41):
        a=j*pi/40
        c=Vector((.154*cos(a),.153*sin(a),.308-.095*sin(a)))
        t=Vector((-sin(a),.792*cos(a),-.617*cos(a))).normalized()
        side=t.cross(Vector((0,.617,.792))).normalized()
        u=t.cross(side)
        for k in range(n):
            t=k*2*pi/n
            v.append(c+.00246*(side*cos(t)+u*sin(t)))
            if j:
                r0=(j-1)*n
                i=r0+k;g=r0+(k+1)%n
                f.append((i,g,g+n,i+n))
    wire=mesh('Carrying bail',v,f,'Pewter',par=parent)
    for poly in wire.data.polygons:poly.use_smooth=True
    for s in (-1,1):
        rod('Bail keeper',(s*.146,0,.308),(s*.163,0,.308),.008,'Pewter',parent,16,.002)
    turn('Roller grip',(0,.153,.214),[(.005,-.043),(.009,-.04),(.008,-.026),(.007,0),
        (.008,.026),(.009,.04),(.005,.043)],'Hessian',RY,parent,n=18)

def bent_paper(parent):
    # A dog-eared paper end, creased at the rim of the pail.
    v=[];f=[]
    rng=random.Random(SEED+289)
    for j in range(16):
        a=(j-5)*.184
        for i in range(8):
            x=(i-3.5)*.008
            c=.139-.031*cos(a)-x*x*.7
            z=.282+j*.006 if j<8 else .329+.025*sin((j-8)*.43)
            z+=.003*sin(i*.92+j*.22)+.0016*rng.random()
            k=len(v)
            v.append((c,x+.002*sin(i*1.1),z))
            if i*j:f.append((k-9,k-8,k,k-1))
    ob=mesh('Rolled paper end',v,f,'Paper',rot=(0,0,-.55),par=parent)
    for poly in ob.data.polygons: poly.use_smooth=True
    ob.modifiers.new('Bond','SOLIDIFY').thickness=.00032

def hood_hardware():
    x,y,z=b.INDIRECT
    # Folded edges, replaceable base panel, slotted screws and little pressed vents.
    for s in (-1,1):
        box('End return',(s*.428,y,z-.017),(.012,.281,.075),'Shade',.004)
        box('Rolled return',(0,y+s*.14,z+.019),(.872,.016,.008),'Shade',.003)
        box('Pressed rib',(0,y+s*.112,z-.081),(.761,.015,.006),'Shade',.002)
        for j in range(2):
            screw((s*.394,y+.076*(2*j-1),z-.082),(0,0,-1),'Pewter',r=.007,twist=.441+s*j*.312)
        for j in range(7):
            box('Cooling slot',(s*(.277+j*.015),y,z-.0817),(.006,.102,.0016),'Bronze',.00061,seg=1)
    box('Supply box',(0,y,H-.03),(.095,.111,.06),'Pewter',.009)
    rod('Supply union',(0,y,z-.04),(0,y,H-.042),.022,'Bronze',lip=.002)


def waste():
    rng=random.Random(SEED+41)
    root=obj('Sweepings',None,(LEFT+.247,-2.794,0),(0,0,.27))
    turn('Galvanized waste tin',Z,[(.115,0),(.124,.002),(.125,.009),(.12,.018),(.149,.328),(.156,.33),(.157,.338),(.154,.343),(.147,.344),(.144,.338),(.116,.02)],'Tin',par=root,n=42)
    for z,r in ((.053,.124),(.273,.144)):
        turn('Tin bead',Z,[(r-.001,z-.004),(r+.003,z),(r+.001,z+.004)],'Tin',par=root,n=42,cap=False)
    for k in range(2):
        a=pi*k+.07
        box('Ear',(cos(a)*.149,sin(a)*.149,.305),(.01,.049,.05),'Bronze',.004,(0,0,a),root)
    carry_wire(root)
    bent_paper(root)
    # Only the peaks of paper in shadow show over the rim
    for i in range(5):
        v=[];f=[]
        for a in range(6):
            for j in range(7):
                idx=len(v)
                v.append((.023*(a-2.5)+rng.uniform(-.008,.008),.023*(j-3)+rng.uniform(-.006,.006),rng.uniform(-.018,.021)))
                if a*j:f.append((idx-8,idx-1,idx,idx-7))
        phi=2*pi*i/5
        mesh('Wadded kraft',v,f,'Paper',(.046*cos(phi),.046*sin(phi),.23+.021*i),(.31,-.47,phi),root)

def matchbook():
    """The last paper matches and the stringy little comb left beneath a staple."""
    rng=random.Random(SEED+69)
    root=obj('Spent matchbook',None,(LEFT+.396,-2.390,.00044),(0,0,-.257))
    box('Pasteboard',Z,(.039,.052,.00087),'Oxide',.00031,par=root)
    box('Sandy lining',(0,-.0004,.00046),(.038,.05,.00029),'Paper',.00013,par=root)
    for i in range(10):
        dy=.034 if i in (1,6,7) else rng.uniform(.0035,.0117)
        x=-.0162+.0036*i
        box('Card match',(x,-.016+dy/2,.00141),(.0032,dy,.00186),'Primer',.00042,par=root,seg=1)
        if dy>.03:
            box('Tip',(x,.019,.00192),(.00345,.0048,.00313),'Oxide',.0015,par=root)
    box('Spine',(0,-.0245,.0018),(.039,.003,.004),'Oxide',.0009,par=root)
    box('Striker',(0,-.018,.0032),(.039,.014,.001),'Oxide',.00033,par=root)
    box('Strike grit',(0,-.0204,.00381),(.036,.005,.00042),'Skirt',.00018,par=root)
    box('Staple',(0,-.014,.00375),(.011,.0009,.00065),'Pewter',.00027,par=root)
    # Fold back on itself. A cream border cut slightly out of register.
    v=[];f=[];ids=[]
    for j in range(19):
        if j<5:
            a=pi*j/5
            y=.025+.0024*sin(a)
            z=.0024-.0024*cos(a)
        else:
            t=(j-5)/13
            y=.025-.039*t
            z=.0048+.005*t+.009*t*t
        for i,x in enumerate((-.0195,-.018,-.0165,.0159,.0174,.0195)):
            v.append((x,y,z+.6*x*x+max(0.,j-8)*.019*x))
            q=len(v)-1
            if i*j:
                f.append((q-7,q-1,q,q-6))
                ids.append(int(j==16 or i in (2,4)))
    ob=mesh('Bent matchbook cover',v,f,('Oxide','Paper'),par=root,ids=ids)
    ob.modifiers.new('Stock','SOLIDIFY').thickness=.00052

def scraps():
    rng=random.Random(SEED+4)
    locs=[(.085,-2.587),(.123,-2.44),(.378,-2.519),(.545,-2.868),(.291,-.77),(.046,-.535),(.083,-.781)]
    for dx,y in locs[:N_SCRAPS]:
        v=[];f=[]
        wide=rng.uniform(.004,.018)
        for i in range(5):
            u=(i-2)*rng.uniform(.005,.014)
            h=.00025+.00038*(i-1)**2
            for s in (-1,1):v.append((u,wide*s*rng.uniform(.61,1),h+.00081*rng.random()))
            if i:f.append((2*i-2,2*i,2*i+1,2*i-1))
        ob=mesh('Trimming',v,f,'Paper',(LEFT+dx,y,0),(0,0,rng.uniform(-pi,pi)))
        ob.modifiers.new('Stock','SOLIDIFY').thickness=.00041

def heel_marks(rng):
    """Broken, lightly polished arcs from the edge of a rubber heel or dragged case."""
    v=[]; f=[]; ids=[]
    for i,(x,y,theta,total,radius) in enumerate(HEEL_MARKS[:N_SCARS]):
        height=.000091+i*.000007
        for band in range(rng.randint(3,7)):
            off=rng.uniform(-.0056,.0056)
            if band==0:off=.0
            width=.0028 if band==0 else rng.uniform(.00032,.00135)
            start=rng.uniform(-.16,.25)
            slip=rng.uniform(.38,1.1)
            base=rng.choice((0,0,0,2)) if band==0 else rng.choice((1,2,2,0))
            for j in range(19):
                a=(start-.5+slip*j/18)*total/radius
                force=max(.045,sin(j*pi/18))**.53
                half=width*force*rng.uniform(.41,1.15)
                for sign in (-1,1):
                    r=radius+off+half*sign
                    u=r*sin(a); w=r*cos(a)-radius
                    v.append((x+u*cos(theta)-w*sin(theta),y+w*cos(theta)+u*sin(theta),height+band*.000002))
                if j and rng.random()<(.52+.43*force):
                    k=len(v)-1
                    f.append((k-3,k-1,k,k-2))
                    ids.append(base if rng.random()>.19 else 2)
    mesh('Heel marks',v,f,('Rubber trace','Dull wax','Wax transfer'),ids=ids)

def swept_grit():
    """A few grains, filings and loose fibres where the broom stops."""
    rng=random.Random(SEED+83)
    grains=[]; faces=[];ids=[]
    for x,y,l,w,count in GRIT:
        for j in range(count):
            xx=x+rng.gauss(0,l); yy=y+rng.gauss(0,w)
            if not LEFT+.025<xx<RIGHT-.025 or not BACK+.038<yy<FRONT-.092: continue
            if J0-.075<yy<J1+.075 and xx<LEFT+.038: continue
            r=.00052+.00321*rng.random()**2.3
            d=r*rng.uniform(.39,1.61)
            h0=r*rng.uniform(.19,.92)
            size=5
            n=len(grains); phase=rng.random()*pi
            mat=rng.choices((0,1,2,3),weights=(4,1,3,1))[0]
            for k in range(size):
                t=2*pi*k/size+phase
                grains.append((xx+cos(t)*r*rng.uniform(.67,1.35),yy+sin(t)*d,-.0001))
            grains.append((xx+.15*r,yy+.19*d,h0))
            for k in range(size):
                faces.append((n+k,n+(k+1)%size,n+size)); ids.append(mat)
    mesh('Sweep line',grains,faces,('Skirt','Primer','Hessian','Bronze'),ids=ids)
    v=[];f=[];ids=[]
    for j in range(28):
        c=rng.choice(((LEFT+.078,-2.27),(LEFT+.089,-.747),(-.081,-1.529),(-.116,-1.042),(-.304,-1.873)))
        x=c[0]+rng.gauss(0,.046)
        y=c[1]+rng.gauss(0,.081)
        if x<LEFT+.021: continue
        t=rng.uniform(0.,pi*2); step=rng.uniform(.00145,.0035); bend=rng.uniform(-.32,.32)
        mat=rng.choice((0,1,1,2))
        for i in range(10):
            t+=bend+rng.uniform(-.07,.07)
            x+=cos(t)*step; y+=sin(t)*step
            z=.000251+.0014*(.5+.5*sin(i*.935+1.72))**2
            k=len(v)
            for w in (-.00052,.00052):v.append((x-sin(t)*w,y+cos(t)*w,z))
            if i:
                f.append((k-2,k,k+1,k-1)); ids.append(mat)
    mesh('Loose threads',v,f,('Worsted','Hessian','Spackle'),ids=ids)

def repair_trim():
    rng=random.Random(SEED+731)
    # A mop has worn through the lower 20 cm of both frame edges and carried colour
    # a little way onto the baseboard. Keep the four white primer chips isolated.
    v=[]; f=[];ids=[]
    for y0,s in ((J0,-1),(J1,1)):
        for j in range(47):
            z=.016+.22*rng.random()**2 if j<38 else rng.uniform(.42,1.25)
            y=y0+s*rng.uniform(.002,.037)
            dy=rng.uniform(.0017,.0084)
            dz=rng.uniform(.00045,.0028)
            u=len(v)
            for k in range(12):
                a=2*pi*k/12
                q=rng.uniform(.6,1.1)
                v.append((LEFT+.02057+.0000014*j,y+cos(a)*dy*q,z+sin(a)*dz*q+cos(a)*dy*.23))
            f.append(tuple(range(u,u+12)))
            ids.append(rng.choice((0,0,0,1,1,2)))
    mesh('Mop chips',v,f,('Old undercoat','Bronze','Skirt'),ids=ids)
    # A narrow smoke seal with retaining clips in the latch-side jamb.
    for z in (.272,.68,1.204,1.906):
        box('Smoke seal clip',(LEFT-.136,J1-.022,z),(.014,.006,.024),'Black steel',.0012)
    for y,s in ((J0,-1),(J1,1)):
        box('Compression seal',(LEFT-.142,y-s*.015,DOOR_H*.5),(.007,.012,DOOR_H-.02),'Stop',.0024)
        for z in (.162,1.771):
            screw((LEFT+.02047,y+s*.023,z),(1,0,0),'Bronze',twist=rng.random()*pi)
    # Remnants of a tile edge split at the door, dark adhesive flanked by old cork.
    x0=LEFT+TILE; y0=-TILE*5
    v=[];f=[]
    for j in range(22):
        d=j*.0024
        t=(x0-.04+d,y0+.012+.62*d-.6*abs(d-.019)+rng.uniform(-.001,.001))
        for dx in (-1,1):v.append((t[0]+dx*rng.uniform(.0004,.0018),t[1],.00031))
        if j:f.append((2*j-2,2*j-1,2*j+1,2*j))
    mesh('Split at saddle',v,f,'Rubber trace')


def scars():
    rng=random.Random(SEED+7)
    heel_marks(rng)
    for i,(x,y) in enumerate(((-1.237,-1.04),(-1.199,-1.099),(-.525,-1.712))[:N_OIL]):
        r=rng.uniform(.008,.02)
        patch('Oil spot',(x,y,.00012),r,r*.72,'Oil',rng,n=24)
        for k in range(5):
            patch('Oil spatter',(x+rng.uniform(-.047,.048),y+rng.uniform(-.047,.048),.00013+k*.00001),.002,.0018,'Oil',rng,n=9)

def old_paint():
    rng=random.Random(SEED+66)
    for y in (-.679,-.471):
        patch('Filled plug',(LEFT+.00024,y,1.591),.011,.014,'Spackle',rng,rot=RY)
    v=[];f=[]
    for i in range(23):
        y=J1+.055+i*.013
        v.extend(((LEFT+.00014,y,.105),(LEFT+.00014,y,.112+rng.uniform(.001,.007))))
        if i:f.append((2*i-2,2*i,2*i+1,2*i-1))
    mesh('Brush overlap',v,f,'Skirt')

# Carpet scraps

def jacquard():
    """Two cuts from the same roll. Draft the little staggered shell in tuft units."""
    import numpy as np
    n=384
    rng=np.random.default_rng(SEED+131)
    j,i=np.mgrid[0:n,0:n]
    x=(i+.2*rng.normal(size=(n,n)))/n*4
    y=(j+.2*rng.normal(size=(n,n)))/n*8
    idx=np.zeros((n,n),dtype='int16')
    for layer in (1,0,-1):
        row=np.floor(y)+layer
        a=(x+.5*(row%2)+.5)%1-.5
        z=(y-row)*.455
        r=np.hypot(a,z)
        t=np.arctan2(a,z)
        inside=(z>=0)&(r<.534)
        ribs=np.cos(t*18)
        dot=inside & (r>.441) & (r<.468) & (ribs>.34)
        idx[inside]=1
        idx[inside&(r>.399)&(r<.446)]=2
        idx[inside&(r>.458)&(r<.482)]=3
        idx[inside&(r<.405)&(r>.106)&(ribs>.61)]=4
        idx[inside&(r<.32)&(r>.112)&(ribs>.89)]=2
        idx[inside&(r<.16)]=2
        idx[inside&(r<.092)]=3
        idx[inside&(r<.053)]=0
        idx[dot]=5
    colors=np.array([[.10,.072,.055],[.332,.119,.082],[.166,.087,.069],
                     [.415,.244,.137],[.28,.144,.106],[.52,.328,.171]])
    faded=rng.uniform(0,1,(n,n))
    idx[faded<.087]=1
    idx[faded>.945]=2
    pixels=np.ones((n,n,4),dtype=np.float32)
    pixels[:,:,:3]=np.clip(colors[idx]*rng.uniform(.76,1.29,(n,n,1)),0.,1.)
    im=bpy.data.images.new('ROOM_Madder shells',width=n,height=n,alpha=False)
    im.colorspace_settings.name='Non-Color'
    # Store the drafted rug motif as linear values, without a color-space conversion.
    pixels[:,:,:3]=pixels[:,:,:3]**2.1
    im.pixels.foreach_set(pixels.ravel())
    im.update()
    im.pack()
    return im

def rug_material():
    s=Skin('Pile',True)
    uv=s.scale(s.pos,1/.626)
    design=s.node('TexImage',uv)
    design.image=jacquard()
    tufts=s.photo('dirty_carpet',.74)
    nap=s.remap(tufts,.002,.087,.31,1.93)
    pluck=s.noise(289.,2.)
    fade=s.noise(8.8,4)
    d=s.vec('DISTANCE',s.scale(s.pos,(1.38,.88,1.)),(-.064,-.026,0))
    wear=s.remap(s.mad(fade,.177,d),.318,.174)
    col=s.mix(s.mul(wear,.639),design.outputs[0],(.061,.035,.021))
    tint=s.mad(fade,.47,.81)
    col=s.mix(1.,col,s.mul(tint,nap),'MULTIPLY')
    ht=s.mad(pluck,.56,s.mul(nap,.37))
    s.put(s.p.inputs['Sheen Weight'],.087)
    s.put(s.p.inputs['Sheen Tint'],(.33,.19,.105,1.))
    s.finish(col,s.mad(wear,-.155,.92),ht,.0043,.67)

def fringe(parent,edge,rng):
    v=[];f=[];ids=[]
    for q,(a,bp) in enumerate(zip(edge,edge[1:]+edge[:1])):
        a,bp=Vector(a),Vector(bp)
        d=(bp-a).normalized(); n=Vector((d.y,-d.x,0))
        count=rng.choice((0,1,1,2,2,3,4,7))
        if q>0 and (sin(q*.41)+sin(q*.077))<-.21: count=count//4
        if 4<=q<=9:count+=5
        for h in range(count):
            p=a.lerp(bp,rng.random())
            p.z-=rng.random()*.002
            q=p+n*rng.uniform(.002,.007)+d*rng.uniform(-.002,.002)
            q.z+=rng.uniform(-.001,.0034)
            end=q+n*rng.uniform(.001,.010)+d*rng.uniform(-.005,.005)
            end.z=max(.0007,q.z-rng.uniform(.001,.006))
            side=d*rng.uniform(.0004,.0013)
            k=len(v);v.extend([p-side,p+side,q+side*.7,q-side*.7,end])
            f.extend(((k,k+3,k+2,k+1),(k+3,k+4,k+2)))
            ids.extend([rng.randrange(0,3)]*2)
    mesh('Cut yarn',v,f,('Pile','Hessian','Worsted'),par=parent,ids=ids)

def offcut(pose,width,length,seed):
    rng=random.Random(seed)
    v=[]; f=[]
    nx,ny=52,85
    for j in range(ny+1):
        for i in range(nx+1):
            a=i/nx-.5; b0=j/ny-.5
            x=a*width; y=b0*length
            selvedge=min(i,j,nx-i,ny-j)
            end=exp(-selvedge*.77)
            x+=end*(.0012*sin(j*.77)+rng.uniform(-.002,.002)+.0041*sin(j*.109))
            y+=end*(.0032*sin(i*.41)+rng.uniform(-.002,.002))
            # Diagonal nick on one corner, softened pile and a curl at the other.
            nick=max(0.,a-b0-.912)
            y+=nick*.193
            x-=nick*.161
            curl=.015*exp(-(a+.5)*14-(b0+.5)*21)
            ripple=.0057*exp(-((a-.367)*20)**2-((b0+.482)*14)**2)
            h=.0068+.00152*min(1.,(a*a+b0*b0)*9)+rng.uniform(-.00091,.00091)
            h+=end*(.001*cos(45*a)-.00174)
            k=len(v)
            v.append((x,y,h+curl+ripple))
            if i*j:f.append((k-nx-2,k-nx-1,k,k-1))
    indices=list(range(nx))+[j*(nx+1)+nx for j in range(ny)]+[ny*(nx+1)+i for i in range(nx,0,-1)]+[j*(nx+1) for j in range(ny,0,-1)]
    edge=[v[k] for k in indices]
    ids=[0]*len(f)
    for d in (0.,.0019):
        nxt=[]
        for i in indices:
            x,y,z=v[i]
            nxt.append(len(v))
            v.append((x*.996,y*.996,max(-.00013,z-(.0041 if d==0 else .0056))))
        for k in range(len(nxt)):
            f.append((indices[k-1],nxt[k-1],nxt[k],indices[k]))
            ids.append(int(d!=0))
        indices=nxt
    f.append(tuple(reversed(indices)));ids.append(1)
    ob=mesh('Auditorium offcut',v,f,('Pile','Hessian'),pose[:3],(0,0,pose[3]),ids=ids)
    for poly in ob.data.polygons[:nx*ny]:poly.use_smooth=True
    fringe(ob,edge,rng)
    return ob

def rugs():
    rug_material()
    for i,(x,y,yaw,w,l) in enumerate(CUTS):
        offcut((x,y,0,yaw),w,l,SEED+37+i)

def extra_palette():
    colmat('Hessian',(.085,.054,.027),.85)
    colmat('Worsted',(.151,.045,.019),.88)
    colmat('Kick nickel',(.24,.222,.18),.49,.77)
    colmat('Primer',(.6,.55,.445),.65)
    colmat('Spackle',(.301,.255,.21),.81)
    colmat('Rubber trace',(.043,.034,.026),.54)
    colmat('Wax transfer',(.086,.067,.044),.39)
    colmat('Dull wax',(.168,.126,.078),.56)
    colmat('Oil',(.037,.022,.013),.26)
    colmat('Tin',(.133,.143,.133),.48,.66)
    colmat('Oxide',(.161,.026,.018),.62)
    colmat('Paper',(.341,.279,.171),.77)
    colmat('Pile',(.096,.032,.018),.91)



# One photograph of each substrate, used as pigment / roughness data. The
# individual masks stay in real metres, especially the operator traffic paths.
class Skin:
    def __init__(self,mat,local=False):
        self.mat=M[mat]
        self.t=self.mat.node_tree
        self.p=self.t.nodes.get('Principled BSDF')
        self.color=tuple(self.p.inputs['Base Color'].default_value)
        self.rough=self.p.inputs['Roughness'].default_value
        self.geo=self.node('NewGeometry')
        self.pos=self.node('TexCoord').outputs['Object'] if local else self.geo.outputs['Position']
        self.xyz=self.node('SeparateXYZ',self.pos).outputs
    def node(self,kind,*values):
        n=self.t.nodes.new("ShaderNode"+kind)
        for sock,v in zip(n.inputs,values):
            self.put(sock,v)
        return n
    def put(self,sock,v):
        if v is None:return
        if isinstance(v,bpy.types.NodeSocket):
            self.t.links.new(v,sock)
        else:
            if isinstance(v,tuple) and len(v)==3 and sock.type=='RGBA': v=(*v,1.)
            sock.default_value=v
    def math(self,op,a,b=None,c=None):
        n=self.node('Math',a,b,c); n.operation=op
        return n.outputs[0]
    def add(self,a,b): return self.math('ADD',a,b)
    def mul(self,a,b): return self.math('MULTIPLY',a,b)
    def mad(self,a,b,c):return self.math('MULTIPLY_ADD',a,b,c)
    def remap(self,a,lo,hi,u=0.,v=1.):
        n=self.node('MapRange',a,lo,hi,u,v)
        n.clamp=True
        return n.outputs[0]
    def vec(self,op,a,b):
        n=self.node('VectorMath',a,b); n.operation=op
        return n.outputs[1 if op in ('DISTANCE','DOT_PRODUCT') else 0]
    def mix(self,fac,a,b,op='MIX'):
        n=self.node('MixRGB',fac,a,b); n.blend_type=op
        return n.outputs[0]
    def scale(self,v,f):
        return self.vec('MULTIPLY',v,(f,f,f) if isinstance(f,(int,float)) else f)
    def noise(self,freq,detail=3.,uv=None,warp=0.):
        n=self.node('TexNoise',uv if uv is not None else self.pos)
        n.inputs['Scale'].default_value=freq
        n.inputs['Detail'].default_value=detail
        n.inputs['Distortion'].default_value=warp
        return n.outputs[0]
    def photo(self,asset,size,uv=None,key='color'):
        import assets
        im=assets.image(assets.path(asset,key),'sRGB' if key=='color' else 'Non-Color')
        if im.name==key+'.jpg' or im.name.startswith(key+'.jpg.'):
            im.name=NAME+asset+'_'+key
        n=self.node('TexImage',self.scale(uv if uv is not None else self.pos,1/size))
        n.image=im
        return n.outputs[0]
    def upright(self):
        x,y,z=self.xyz
        return self.node('CombineXYZ',self.add(x,y),z,0.).outputs[0]
    def finish(self,col,rough,height=None,distance=.001,strike=.39):
        self.put(self.p.inputs['Base Color'],col)
        self.put(self.p.inputs['Roughness'],rough)
        if height is not None:
            bump=self.node('Bump')
            for sock,amt in (('Height',height),('Distance',distance),('Strength',strike)):
                self.put(bump.inputs[sock],amt)
            self.put(self.p.inputs['Normal'],bump.outputs[0])
        # Lay out each graph in dependency columns so the look team can edit it.
        levels={self.p:0}
        def chain(n,lv):
            for pin in n.inputs:
                for link in pin.links:
                    other=link.from_node
                    if levels.get(other,-1)<lv:
                        levels[other]=lv
                        chain(other,lv+1)
        chain(self.p,1)
        y={}
        for n,level in levels.items():
            n.location=(-240*level,y.get(level,380))
            y[level]=n.location.y-(605 if n.type in ('TEX_NOISE','TEX_IMAGE','NEW_GEOMETRY','TEX_COORD') else 372)

def wall_paint(name,lo,hi):
    colmat(name,hi,.68)
    s=Skin(name)
    x,y,z=s.xyz
    uv=s.upright()
    substrate=s.photo('grey_plaster_02',1.64,uv)
    pitting=s.noise(251,2)
    binder=s.noise(8.,4)
    streaks=s.noise(6.8,4,s.scale(uv,(4.22,.87,1)))
    # Only the wavering top of the green coat crosses the mason's courses.
    line=s.mad(s.add(binder,pitting),.0045,DADO-.0045)
    mask=s.math('LESS_THAN',z,line)
    coat=s.mix(mask,hi,lo)
    # Pigment is thin on corners and wears through near the mop line.
    low=s.remap(z,.389,.095)
    ceiling=s.remap(z,H-.34,H)
    grime=s.mul(s.add(low,ceiling),s.remap(streaks,.20,.76,.48,.081))
    shade=s.mad(s.geo.outputs['Random Per Island'],.092,.954)
    plaster=s.remap(substrate,.085,.54,.65,1.29)
    shade=s.mul(s.mul(shade,plaster),s.mad(binder,.47,.765))
    col=s.mix(grime,s.mix(1.,coat,shade,'MULTIPLY'),(.038,.031,.023))
    wear=s.photo('painted_concrete',2.17,s.vec('ADD',uv,(.473,.538,0)))
    scabs=s.mul(s.remap(wear,.165,.365),s.mad(low,.34,.071))
    col=s.mix(scabs,col,(.239,.187,.128))
    rough=s.mad(mask,-.192,s.mad(streaks,.38,.519))
    rough=s.mad(grime,.35,rough)
    height=s.mad(pitting,.28,s.mad(plaster,.48,s.mad(scabs,-.39,binder)))
    s.finish(col,rough,height,.0025,.49)

def exhaust_stain():
    s=Skin('Buff')
    d=s.vec('DISTANCE',s.pos,b.FLUE_OUTLET)
    soot=s.remap(s.mad(s.noise(5.7,4),.295,d),.632,.26)
    tone=s.mad(s.noise(3.,3),.31,.82)
    c=s.mix(soot,s.mix(1.,s.color,tone,'MULTIPLY'),(.109,.082,.056))
    s.finish(c,.83,s.noise(167,2),.0017,.38)

def floor_skin(mat,repair=False):
    s=Skin(mat)
    # Cut linoleum marbling changes roll direction across adjacent tiles.
    odd=s.math('GREATER_THAN',s.geo.outputs['Random Per Island'],.52)
    uv=s.mix(odd,s.scale(s.pos,(1.,3.6,1.)),s.scale(s.pos,(3.6,1.,1.)))
    grain=s.noise(10.7,5,uv,.94)
    veins=s.remap(grain,.21,.77,.539,1.397)
    fleck=s.noise(204.,2)
    chips=s.remap(fleck,.58,.74,0.,.24)
    face=s.photo('concrete_floor_worn_001',2.96)
    wax=s.photo('acg_surfaceimperfections003',2.7,key='opacity')
    scratch=s.remap(face,.039,.099,.54,1.39)
    variation=s.mad(s.geo.outputs['Random Per Island'],.222,.88)
    tint=s.mul(variation,s.mul(s.add(veins,chips),scratch))
    # Two heel marks at each foot switch and a broad, rubbed place at the glass.
    aim=[(b.VIEW[0]-.04,-.46,0)]
    for i in range(2):
        u=b.M(i,*b.PEDAL)
        aim.extend(((u.x+.081,u.y+.153,0),(u.x+.172,u.y-.246,0)))
    dist=s.vec('DISTANCE',s.pos,aim[0])
    for c in aim[1:]:
        dist=s.math('MINIMUM',dist,s.mul(s.vec('DISTANCE',s.pos,c),1.28))
    traffic=s.remap(s.mad(s.noise(4.,4),.275,dist),.489,.185)
    # Heavy mopping along the aisle. Low sheen in untouched corners.
    track=s.remap(s.vec('DISTANCE',s.scale(s.pos,(.5,1.,1.)),(LEFT*.5,-1.484,0)),1.29,.235)
    polish=s.math('MAXIMUM',traffic,s.mul(track,.66))
    tint=s.mul(tint,s.mad(polish,.193,1.))
    shade=s.mix(1.,s.color,tint,'MULTIPLY')
    rough=s.mad(polish,-.212,s.mad(wax,.27,s.mad(grain,.237,.279 if not repair else .335)))
    s.put(s.p.inputs['Coat Weight'],.104)
    s.put(s.p.inputs['Coat Roughness'],s.mad(wax,.38,.235))
    h=s.mad(grain,.124,s.mad(fleck,.091,s.mul(scratch,.351)))
    # Less relief in the wax, especially on the tiles worn flat in the doorway.
    h=s.mul(h,s.mad(track,-.45,1.))
    s.finish(shade,rough,h,.001,.41)

def fire_door_skin():
    s=Skin('Door',local=True)
    x,y,z=s.xyz
    uv=s.upright()
    roller=s.noise(4.,5)
    stipple=s.noise(156.,2)
    rub=s.photo('painted_concrete',1.96,s.vec('ADD',uv,(.543,1.005,0)))
    marks=s.photo('acg_surfaceimperfections003',.84,uv,'opacity')
    knob=s.vec('DISTANCE',s.pos,(.022,.369,.006))
    oil=s.remap(s.mad(roller,.189,knob),.284,.14)
    lip=s.remap(s.math('ABSOLUTE',y),.393,.45)
    toe=s.remap(z,-.43,-.98)
    chips=s.remap(s.mad(lip,.051,rub),.146,.283)
    wear=s.math('MAXIMUM',toe,s.math('MAXIMUM',lip,oil))
    chips=s.mul(chips,s.mad(wear,.64,.044))
    paint=s.mix(.159,s.color,rub)
    paint=s.mix(1.,paint,s.mad(roller,.413,.793),'MULTIPLY')
    paint=s.mix(s.mul(oil,.46),paint,(.044,.032,.018))
    c=s.mix(chips,paint,(.32,.258,.181))
    rough=s.mad(oil,-.14,s.mad(roller,.194,s.mad(marks,.281,.255)))
    height=s.mad(stipple,.31,s.mad(chips,-.53,roller))
    s.finish(c,rough,height,.00176,.4)

def finish_materials():
    wall_paint('Masonry',(.068,.128,.101),(.328,.294,.242))
    wall_paint('Stair render',(.069,.11,.096),(.239,.226,.189))
    exhaust_stain()
    fire_door_skin()
    floor_skin('Lino')
    floor_skin('Repair',True)
    s=Skin('Portland')
    patina=s.photo('concrete_floor_worn_001',2.96)
    scuff=s.photo('acg_surfaceimperfections003',1.53,key='opacity')
    grey=s.remap(patina,.029,.111,.315,1.49)
    s.finish(s.mix(1.,s.color,grey,'MULTIPLY'),s.mad(scuff,.47,.396),grey,.0037,.53)
    for mat,size in [('Tin',17.),('Baked green',23.),('Skirt',12.),('Bronze',24.),('Old brass',47.),('Kick nickel',21.),('Black steel',19.),('Pewter',32.),('Shade',15.)]:
        s=Skin(mat,True)
        r=s.noise(size,4)
        g=s.noise(size*12,2)
        patina=s.remap(r,.23,.71,.60,1.26)
        col=s.mix(1.,s.color,patina,'MULTIPLY')
        rough=s.remap(s.add(r,s.mul(g,.42)),.33,1.12,s.rough-.16,s.rough+.19)
        if mat=='Kick nickel':
            marks=s.photo('acg_surfaceimperfections003',.57,s.upright(),'opacity')
            rough=s.mad(marks,.45,s.mul(rough,.72))
            col=s.mix(marks,col,(.078,.065,.038))
        s.finish(col,rough,g,.00039,.28)


def build():
    global CAST
    CAST=bpy.data.collections.new('ROOM')
    bpy.context.scene.collection.children.link(CAST)
    M.clear(); CACHE.clear()
    palette()
    extra_palette()
    finish_materials()
    contact_metals()
    floor()
    blockwork()
    skirting()
    ceiling()
    stairs()
    jamb()
    leaf=door()
    lamps()
    hood_hardware()
    door_trim(leaf)
    hinges(leaf)
    closer(leaf)
    kickplate(leaf)
    conduits()
    airgrilles()
    rugs()
    waste()
    matchbook()
    scraps()
    scars()
    old_paint()
    swept_grit()
    repair_trim()
