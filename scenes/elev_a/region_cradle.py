"""Departure fixtures. All dimensions in metres. Each corner has a frame at the
centre of its pin, X outboard, Y away from the equator, Z up. A short vertical
table rides on the head of each tower. The long slide rides on that table.
Only the slide and rolling carrier enter the shaft exclusion zone.
"""
import math, random
from math import sin, cos, pi, tau
import bpy
from mathutils import Vector, Matrix, Euler
import shared, base

PREFIX='CRADLE_'
SEED=12030606
STUD_ROWS=4
CARRIAGE_PINS=4
RETURN_LINES=2
HOSE_SEGMENTS=62
HOSE_SIDES=14
WAY_STATIONS=5
TICK_COUNT=29
MAIN_DIVISION=4
LINKS=30
TREAD_BARS=53
TREAD_TIES=13
PITCH=.112
STROKE=1.399
UNLOAD=.145
SIDES=(-1,1)
ZERO=(0,0,0)
PRACTICAL_W=90.
PROOF_POWER=5.
TINT_4400=(1.,.71278,.47652)
LIMIT_RADIUS=.102
RAMP_X=1.307

def obj(name, data=None, parent=None, pos=ZERO):
    o=bpy.data.objects.new(PREFIX+name,data)
    col.objects.link(o)
    if parent: o.parent=parent
    o.location=pos
    if data is None: o.empty_display_size=.10
    return o

def material_set():
    # Microscopic cast texture and coarser lacquer bloom tied to the part.
    result={}
    def mat(key,col,metal,rough,variation=.35,grain=(1,1,1),loss=None,cut=.664):
        m=shared._surface(PREFIX+key,col,metal,rough)
        if variation: shared._finish(m,grain,variation,loss,cut)
        result[key]=m
    mat('web','#495862',.38,.48,.59,(1.2,1.2,.46),'#746050',.676)
    mat('rib','#63737B',.4,.44,.55,(1,1,.5),'#6A5547',.659)
    mat('cast',shared.GRAPHITE,.36,.38,.62,(1,1,1),'#736F62',.654)
    mat('ink',shared.INK,.20,.48,.41,(1,1,1),'#626262')
    mat('alloy',shared.SATIN_ALLOY,.76,.32,.36,(.55,2,4))
    mat('steel','#727F87',.73,.33,.43,(1.1,.8,2.2))
    mat('nickel','#DBDDDA',.88,.166,.32,(.18,3,8))
    mat('chrome','#C6C9C7',.85,.255,.29,(6,6,.7))
    mat('metal','#6A6257',.78,.40,.31)
    mat('bronze','#B98950',.72,.32,.4,(1,2,2))
    mat('grime','#2B241F',.21,.49,.65)
    mat('oil','#373126',.52,.19,.49)
    mat('yellow',shared.MARIGOLD,.15,.36,.38,(1,1,.7),'#705547',.616)
    mat('old','#C78F38',.23,.41,.52,(1,2,.72),'#625344',.623)
    mat('hose','#303439',.06,.48,.31)
    mat('new','#131920',.035,.35,.17)
    mat('rubber','#171C21',.025,.59,.22)
    mat('paint','#CBCCBA',.14,.41,.27,(2,1,2),'#60625F',.64)
    mat('seal','#CB4F31',.05,.48,.28)
    mat('label','#939C99',.53,.41,.35,(.5,1.8,5))
    mat('blue','#43505A',.19,.33,.43,(1.3,1,.52),'#7C6251',.616)
    mat('undercoat','#804C34',.16,.54,.58)
    mat('wash','#4E423B',.18,.61,.5)
    mat('copper','#B8714F',.7,.35,.43,(.46,2,2))
    mat('tarnish','#85816E',.61,.48,.54,(1,1,4))
    mat('recoat','#7D888D',.24,.36,.31)
    mat('dull zinc','#919591',.64,.41,.39,(1.4,2,3))
    mat('rule','#AC9D86',.36,.47,.32,(.44,3,13),'#725948',.647)
    mat('witness','#D0AC69',.085,.48,.31)
    mat('oxblood','#754331',.23,.59,.46,(1,1,.6))
    mat('primer','#77665B',.24,.55,.53,(1.5,1,.8),'#51372D',.592)
    mat('deposit','#413A31',.43,.34,.62,(2,2,.39))
    mat('old seam','#52565A',.32,.55,.42,(4.,4.,.25),'#694439',.567)
    mat('fabric','#625B4B',.03,.62,.47,(4,4,1))
    mat('wrap','#B29F71',.08,.53,.56,(4,5,1),'#544734',.566)
    mat('hose print','#544F43',.05,.51,.58,(1,1,4),'#282B2C',.552)
    mat('old jacket','#393B3C',.05,.55,.36,(6,6,1))
    mat('roller','#71808A',.32,.38,.51,(1.,1.,2.))
    mat('mottle','#4B5354',.40,.49,.49,(1.3,1.5,.44),'#74604B',.64)
    mat('ground','#6C837B',.68,.33,.52,(4.,5.,1.))
    mat('galvanic','#3E4D4B',.28,.53,.45)
    mat('weld','#52575A',.57,.36,.53,(3,.6,2))
    mat('paper','#DAD0AA',.07,.57,.39)
    # One shared CC0 wipe map, most apparent in the softbox reflection.
    import assets
    before=set(bpy.data.images)
    for i,(k,r,scale,col) in enumerate([('nickel',.186,1.09,.25),('steel',.21,1.15,.48),
                  ('yellow',.184,.68,.46),('blue',.185,1.13,.58),('web',.15,2.11,.56),
                  ('cast',.19,1.23,.62),('alloy',.195,.86,.39)]):
        assets.imperfect(result[k],'acg_surfaceimperfections003',r,scale,SEED%61+i,col)
    for im in set(bpy.data.images)-before:
        im.name=PREFIX+'Wiped enamel'
    # Photographed canister enamel, recoloured for the steel frame. Here
    # the oxide pits and paint checking catch a side light on the uprights.
    before=set(bpy.data.images)
    for k,tint,value,size,seed in [('ironwork',(.756,.863,2.81),1.11,1.469,208),
                                   ('clad',(.64,.722,2.24),.73,1.379,144)]:
        result[k]=assets.pbr(PREFIX+k,'green_metal_rust',scale_m=size,seed=seed,
            break_tiling=.72,variation=.21,relief_mm=1.91,bump_strength=.75,
            tint=tint,metallic=.32,rough_scale=.72,rough_add=.061,
            value=value,saturation=.58)
        # Never sample one horizontal or vertical row of scars twice along
        # a structural member. Offset the return plate separately.
        for mp in result[k].node_tree.nodes:
            if mp.type=='MAPPING':
                mp.inputs['Rotation'].default_value=(.071,.168 if k=='ironwork' else -.26,.035)
                mp.inputs['Location'].default_value=(.42,.0,.144 if k=='ironwork' else .739)
    for im in set(bpy.data.images)-before:
        im.name=PREFIX+'Steel '+im.name
    return result

def key(o,frame,path='location',i=-1):
    o.keyframe_insert(data_path=path,index=i,frame=frame)
def cue(o,sid='S3',mode='LINEAR'):
    base.cue(o,sid)
    action=o.animation_data.action
    if not action.name.startswith(PREFIX):
        action.name=PREFIX+action.name
    for fc in action.fcurves:
        for k in fc.keyframe_points: k.interpolation=mode
def ease(t):
    t=min(1.,max(0.,t))
    return t*t*(3.-2.*t)
def stroke(t):
    # Latch unloads on the audio cue, 3 frames to settle, 11 frames traverse.
    dz=-UNLOAD*ease((t+.65)/3.65)
    if 3<t<9: dz+=.005*sin((t-3)*pi/3)*math.exp(-.6*(t-3))
    # Compression of the stop pads. The far end of the stroke gives
    # back just a few mm before it comes to rest.
    bounce=0.
    if 14<t<24:
        bounce=.0058*sin((t-14)*1.57)*math.exp(-.47*(t-14))
        dz+=.42*bounce
    return STROKE*ease((t-3)/11)+bounce,dz

def tube_geom(path,r,n=10,phase=0.):
    """Parallel-transport section frame, including at the bottom of the U."""
    points=[Vector(p) for p in path]
    verts=[]; faces=[]
    right=None
    for j,p in enumerate(points):
        d=(points[min(len(points)-1,j+1)]-points[max(j-1,0)]).normalized()
        if right is None: right=d.orthogonal().normalized()
        up=d.cross(right).normalized()
        right=up.cross(d)
        for i in range(n):
            a=tau*i/n+phase
            radius=r[j] if isinstance(r,list) else r
            verts.append(p+radius*(cos(a)*right+sin(a)*up))
            if j:
                a=(j-1)*n+i
                b=(j-1)*n+(i+1)%n
                faces.append((a,b,b+n,a+n))
    faces.extend((tuple(range(n-1,-1,-1)),tuple(range(len(verts)-n,len(verts)))))
    return verts,faces

class Batch:
    """Disconnected metalwork under a common parent, by mill radius."""
    def __init__(self,name,parent=None):
        self.name=name
        self.par=parent
        self.parts={}
    def add(self,m,v,f,b=0,sm=0):
        verts,faces,ids,smooth,slots=self.parts.setdefault(b,([],[],[],[],{}))
        index=slots.setdefault(m,len(slots))
        k=len(verts)
        verts.extend(v)
        faces.extend(tuple(i+k for i in face) for face in f)
        ids.extend([index]*len(f))
        smooth.extend([True]*sm+[False]*(len(f)-sm))
    def box(self,m,c,s,b=0,R=None):
        c=Vector(c)
        vs=[Vector((x*s[0]*.5,y*s[1]*.5,z*s[2]*.5)) for x,y,z in shared._SIGNS]
        if R is not None: vs=[R@v for v in vs]
        self.add(m,[v+c for v in vs],shared._BOX_FACES,b)
    def bar(self,m,a,d,w,h=None,b=0):
        a,d=Vector(a),Vector(d)
        self.box(m,(a+d)*.5,(w,h or w,(d-a).length),b,(d-a).to_track_quat('Z','Y').to_matrix())
    def tube(self,m,path,r,n=10,b=0):
        v,f=tube_geom(path,r,n)
        self.add(m,v,f,b,len(f)-2 if n>8 else 0)
    def cyl(self,m,c,r,h,ax='Z',n=16,b=0):
        d=Vector({'X':(1,0,0),'Y':(0,1,0),'Z':(0,0,1)}[ax])*(h*.5)
        if n==6:
            v,f=tube_geom([Vector(c)-d,Vector(c)+d],r,n,nut_rng.uniform(-.5,.5))
            self.add(m,v,f,b)
        else:
            self.tube(m,[Vector(c)-d,Vector(c)+d],r,n,b)
    def plate(self,m,pts,y,th,b=0,axis='Y'):
        # Polygon on XZ or YZ, extruded symmetrically.
        a=sum(u[0]*v[1]-v[0]*u[1] for u,v in zip(pts,pts[1:]+pts[:1]))
        if (a<0) != (axis=='Y'): pts=pts[::-1]
        vs=[(x,y+s*th*.5,z) if axis=='Y' else (y+s*th*.5,x,z) for s in SIDES for x,z in pts]
        n=len(pts)
        fs=[tuple(reversed(range(n))),tuple(range(n,2*n))]
        for i in range(n):
            j=(i+1)%n
            fs.append((i,j,j+n,i+n))
        self.add(m,vs,fs,b)
    def screw(self,c,r=.027,m='steel',h=None):
        x,y,z=c
        h=h or .68*r
        self.cyl('metal',(x,y+.08*r,z),1.32*r,.19*r,'Y',14)
        if r<.024:
            self.cyl(m,(x,y+.15*r+h*.5,z),r,h,'Y',6)
            self.cyl('ink',(x,y+.154*r+h,z),r*.41,.045*r,'Y',6)
            return
        # Hexagonal sockets. Stock left by the cutting tool on both lips.
        phase=nut_rng.uniform(-pi/6,pi/6)
        inner=phase+nut_rng.uniform(-.32,.32)
        if m=='steel':
            m=nut_rng.choice(('steel','steel','web','steel','weld','dull zinc'))
        h*=nut_rng.uniform(.91,1.21)
        def ring(d,rad,a):
            return [(x+r*rad*cos(a-j*pi/3),y+.15*r+d*h,z+r*rad*sin(a-j*pi/3)) for j in range(6)]
        last=ring(-.04,1,phase)
        for d,rad,a,mt in [( .82,1.,phase,m),(1.,.84,phase,'steel' if m=='web' else m),
                           (1.,.43,inner,m),(.88,.35,inner,'metal'),(.41,.35,inner,'grime')]:
            nxt=ring(d,rad,a)
            self.add(mt,last+nxt,[(j,(j+1)%6,(j+1)%6+6,j+6) for j in range(6)])
            last=nxt
        self.add('ink',last,[tuple(range(6))])
    def finish(self):
        result=[]
        for b,(v,f,m,sm,slots) in self.parts.items():
            me=bpy.data.meshes.new(PREFIX+self.name)
            me.from_pydata(v,[],f)
            for k in slots: me.materials.append(M[k])
            me.polygons.foreach_set('material_index',m)
            me.polygons.foreach_set('use_smooth',sm)
            me.update()
            o=obj(self.name,me,self.par)
            if b:
                mod=o.modifiers.new(PREFIX+'Edge break','BEVEL')
                mod.width=b
                mod.segments=2 if b>=.004 else 1
                mod.limit_method='ANGLE'
                mod.angle_limit=.59
                mod.harden_normals=True
                mod.use_clamp_overlap=False
            result.append(o)
        return result

def tower(basepart,x,floor,station):
    # Wide foot shims, paired open chords, deep cap with receiving pockets.
    b=basepart
    b.box('grime',(x,0,floor+.015),(1.61,1.71,.032),.007)
    b.box('web',(x,0,floor+.096),(1.56,1.67,.134),.012)
    b.box('cast',(x,0,floor+.192),(1.37,1.47,.06),.007)
    for i in SIDES:
        for j in range(STUD_ROWS):
            c=x+i*.667
            y=(j-1.5)*.451
            b.cyl('metal',(c,y,floor+.176),.095,.036,'Z',16)
            b.cyl('steel',(c,y,floor+.236),.071,.09,'Z',6,.003)
            b.cyl('cast',(c,y,floor+.276),.042,.122+rng.uniform(-.02,.012))
    top=-1.59
    h=top-floor-.217
    for i in SIDES:
        u=x+i*.43
        for v in SIDES:
            b.box('ironwork',(u,v*.466,top-h*.5),(.286,.071,h),.007)
        b.box(('web','mottle','web','mottle')[station],(u,0,top-h*.5),(.052,.887,h),.005)
        for v in (-.293,.293):
            b.plate('rib',[(u-.224,floor+.219),(u+.224,floor+.219),(u+.031,floor+.932),(u-.031,floor+.932)],v,.036,.003)
    for n in range(WAY_STATIONS):
        z=floor+.24+n*h/WAY_STATIONS
        for v in SIDES:
            b.bar('steel' if station==0 and n==3 else 'web',(x-.37,v*.35,z+(.1 if n%2 else h/WAY_STATIONS-.1)),
                  (x+.37,v*.35,z+(h/WAY_STATIONS-.1 if n%2 else .1)),.133,.088,.004)
        b.box('cast',(x,0,z),(.88,.80,.09),.004)
    b.box('ironwork',(x+.199,0,-1.535),(2.04,1.24,.196),.012)
    for v in SIDES:
        b.plate('rib',[(x-.795,-1.608),(x+1.202,-1.608),(x+.55,-2.32),(x-.509,-2.32)],v*.415,.09,.007)
    # Four short vertical rams. Neck enters the moving crosshead from below.
    for u in (x-.539,x+.81):
        for v in (-.348,.348):
            b.cyl('cast',(u,v,-1.37),.166,.16,'Z',24,.007)
            b.cyl('metal',(u,v,-1.283),.151,.04,'Z',24)
            b.cyl('chrome',(u,v,-1.156),.11,.24,'Z',24)

def table(b,k):
    b.box('clad',(2.48,0,-.963),(2.50,1.18,.207),.014)
    for j in SIDES:
        b.box('steel',(2.466,j*.352,-.819),(2.51,.169,.089),.005)
        b.box('bronze',(2.466,j*.352,-.771),(2.5,.125,.017),.003)
        b.box('clad',(2.49,j*.524,-.743),(2.455,.127,.282),.007)
        b.box('recoat' if k==0 else 'web',(2.493,j*.528,-.613),(2.43,.171,.086),.007)
    # Outboard supports and slotted index scale.
    for u in (2.896,3.52):
        # The bolster straddles the retracting tongue. Leave daylight underneath.
        b.box('web',(u,0,-.466),(.159,1.011,.092),.007)
        for s in SIDES:
            b.box('rib',(u,.514*s,-.548),(.157,.138,.158),.007)
            b.cyl('steel',(u,.477*s,-.411),.041,.049,'Z',6,.003)
        b.cyl('cast',(u,0,-.231),.236,.143,'X',32,.007)
    b.box('rule' if k in (0,2) else 'metal',(2.09,.599,-.954),(1.773,.026,.149),.003)
    for n in range(TICK_COUNT):
        major=n%MAIN_DIVISION==0
        b.box('paper' if major else 'ink',(1.255+.05*n,.613,-.923),
              (.010 if major else .007,.005,.072 if major else .034))
    for u in (1.32,1.45,1.897,2.61,2.755,3.08,3.526,3.633):
        b.screw((u,.59,-.725),.026)
    for u in (2.762,2.914,3.48,3.632): b.screw((u,.614 if u<3 else .59,-.944),.03)

def pressure(b,sleeve,jaw,k):
    z=-.231
    b.cyl('web',(3.066,0,z),.209,1.154,'X',36,.006)
    for u in (2.545,3.563):
        b.cyl('cast',(u,0,z),.245,.178,'X',32,.007)
        b.cyl('metal',(u-.099,0,z),.226,.034,'X',32)
        for i in range(6):
            a=i*pi/3
            b.cyl('steel',(u-.102,cos(a)*.205,z+.205*sin(a)),.026,.061,'X',6)
    for a in (-.72,.72,pi-.72,pi+.72):
        b.cyl('steel',(3.054,.232*cos(a),z+.232*sin(a)),.021,1.248,'X')
        for u in (2.445,3.677):
            b.cyl('metal',(u,.232*cos(a),z+.232*sin(a)),.037,.041,'X',6,.003)
            b.cyl('chrome',(u,.232*cos(a),z+.232*sin(a)),.019,.059,'X')
    b.cyl('steel',(2.407,0,z),.185,.112,'X',32,.006)
    b.cyl('grime',(2.347,0,z),.162,.026,'X',32)
    b.cyl('oil',(2.333,0,z),.142,.015,'X',32)
    sleeve.cyl('nickel',(2.218,0,z),.133,1.149,'X',36)
    sleeve.cyl('steel',(1.634,0,z),.161,.104,'X',32,.006)
    sleeve.cyl('grime',(1.578,0,z),.141,.019,'X',32)
    jaw.cyl('nickel',(1.165,0,z),.091,1.121,'X',36)
    jaw.cyl('steel',(.667,0,z),.113,.172,'X',8,.005)
    jaw.cyl('metal',(.747,0,z),.117,.034,'X',24)
    for u in (2.745,3.284):
        b.cyl('metal',(u,.242,z),.073,.136,'Y',6)
        b.cyl('alloy',(u,.343,z),.055,.081,'Y',12)

def seat(b,k):
    # Two replaceable bronze shells on a single forging. 50 mm opening
    # between them exposes the nickel band. Outer lobe takes cross-load.
    def arc(r,a=-.62,d=1.32,n=24):
        return [(r*sin(a+(d-a)*j/n),-r*cos(a+(d-a)*j/n)) for j in range(n+1)]
    pin=shared.PIN_DIAMETER*.5
    for sign in SIDES:
        b.plate('bronze',arc(pin)+arc(.222)[::-1],sign*.115,.18,.003)
        if k in (0,2):
            # Plate profile winding is reversed by Batch.plate when needed.
            # Select the struck inner faces by radius, not by winding order.
            verts,faces,ids,smooth,slots=b.parts[.003]
            for idx in range(len(faces)-50,len(faces)):
                f=faces[idx]
                if any(math.hypot(verts[v][0],verts[v][2])>pin+.0001 for v in f): continue
                a=math.atan2(sum(verts[v][0] for v in f),-sum(verts[v][2] for v in f))
                material='tarnish' if -.35<a<.923 else 'bronze'
                if -.107<a<.425 and sign>0: material='metal'
                if .917<a<1.025 or -.53<a<-.46: material='tarnish'
                ids[idx]=slots.setdefault(material,len(slots))
        b.plate('metal',arc(.222)+arc(.235)[::-1],sign*.115,.185)
    if k!=3:
        # Graduated contact scar. Deepest directly under the pin.
        def polish(t,layer):
            a=-.475+1.551*t+.054*k
            grain=.71+.091*sin(t*217+k)+.106*sin(t*77)+.078*sin(t*121)
            r=.181+layer*(.025*grain*sin(t*pi)**.68+.00018)
            return r*sin(a),-r*cos(a)
        for j,(material,step) in enumerate([('tarnish',1.17),('alloy',.92),('nickel',.56)]):
            pts=[polish(t/56,step) for t in range(57)]
            pts.extend(polish(t/56,0) for t in reversed(range(57)))
            mark(b,material,pts,.20525+.00015*j)
        for a0,a1 in [(-.394,-.097),(.04,.19),(.213,.454),(.724,.914)]:
            mark(b,'metal',arc(.192,a0,a1,n=7)+arc(.1937,a0,a1,n=7)[::-1],.20576)
    outline=arc(.234)+[(.317,-.045),(.493,-.055),(.599,-.12),(.609,-.304),
        (.471,-.467),(.226,-.462),(-.084,-.341),(-.136,-.289)]
    b.plate('yellow',outline,0,.39,.014)
    b.cyl('cast',(.446,0,-.223),.144,.401,'Y',40,.005)
    b.cyl('steel',(.446,0,-.223),.109,.407,'Y',40,.003)
    b.cyl('bronze',(.188,.20,-.289),.033,.019,'Y',6)
    b.cyl('steel',(.188,.211,-.289),.017,.012,'Y',12)
    b.cyl('metal',(.188,.217,-.289),.013,.005,'Y',12)

def carriage(b,k):
    b.plate('cast',[(.255,-.367),(.439,-.392),(.592,-.284),(.86,-.47),(.923,-.582),(.39,-.60),(.257,-.523)],0,.401,.012)
    b.box('steel',(1.234,0,-.641),(1.665,.812,.206),.009)
    for s in SIDES:
        b.box('bronze',(1.247,.32*s,-.753),(1.629,.148,.022),.003)
        b.plate('old',[(.306,-.567),(.508,-.32),(.582,-.302),(.771,-.364),
            (1.083,-.538),(1.089,-.728),(.392,-.728),(.306,-.649)],.233*s,.058,.009)
    for j in range(CARRIAGE_PINS):
        u=.53+.448*j
        b.cyl('cast',(u,0,-.633),.074,.838,'Y',24,.003)
        b.cyl('steel',(u,.425,-.633),.054,.032,'Y',16)
        b.cyl('ink',(u,.443,-.633),.026,.009,'Y',6)
    b.box('paint',(.531,.443,-.591),(.014,.006,.067))
    b.cyl('steel',(.432,.334,-.442),.047,.19,'Y',24,.003)
    b.cyl('ink',(.432,.425,-.442),.063,.012,'Y',24)
    b.screw((.432,.433,-.442),.036,'yellow' if k in (0,2) else 'alloy')
    b.box('cast',(.893,.475,-.481),(.336,.487,.091),.009)
    b.box('cast',(.900,.699,-.567),(.334,.139,.26),.009)
    for j in range(RETURN_LINES):
        u=.83+.14*j
        b.cyl('metal',(u,.796,-.575),.059,.103,'Y',6,.003)
        b.cyl('steel',(u,.844,-.658),.048,.183,'Z',20,.006)
        b.cyl('alloy',(u,.844,-.788),.056,.147,'Z',20,.003)
        b.cyl('bronze',(u,.844,-.874),.046,.024)
    b.box('label',(.9,.772,-.482),(.28,.008,.059),.003)

def loop_path(i,j,t):
    # Conserve hose length by solving for the lowest bend, not by scaling.
    dx,dz=stroke(t)
    a=Vector((.83+.14*j+dx,.844,-.879+dz))
    d=Vector((3.484-.154*j,.846,-1.474))
    phase=max(0,t-5-j*.46)
    kick=sin(phase*.465+i*.03)*.265*math.exp(-phase*.086) if phase else 0.
    end=max(0,t-14)
    kick-=sin(end*(.51-.012*j))*.165*math.exp(-end*.066)
    sway=.041+.033*j+.084*sin(dx*pi/STROKE)+.21*kick
    target=4.918-.60*j+.043*i
    def at(h):
        points=[]
        for m in range(37):
            s=pi*m/36
            u=(1-cos(s))*.5
            p=a.lerp(d,u)
            p.z-=sin(s)*h
            p.x+=sin(s)**2*(kick-.071*cos(s))
            p.y+=sin(s)**2*(sway+.023*sin(3*s+i))
            points.append(p)
        return points
    lo,hi=.24,3
    for m in range(12):
        mid=(lo+hi)*.5
        pts=at(mid)
        length=sum((b-a).length for a,b in zip(pts,pts[1:]))
        if length<target: lo=mid
        else: hi=mid
    return pts

def hoses(par,static,i,knock):
    static.box('cast',(3.397,.512,-1.349),(.42,.862,.146),.009)
    for j in range(RETURN_LINES):
        u=3.484-.154*j
        static.cyl('steel',(u,.846,-1.443),.057,.131,'Z',12,.003)
        static.cyl('metal',(u,.846,-1.505),.05,.045,'Z',6)
        name='Pressure return %02d.%d'%(i+1,j+1)
        b=Batch(name,par)
        jacket='new' if (i,j) in ((0,1),(2,0)) else ('old jacket' if i in (0,2) else 'hose')
        v,f=loop_mesh(i,j,-1)
        b.add(jacket,v,f,0,len(f)-2)
        segments,ids=b.parts[0][2],b.parts[0][4]
        # Circumferential paint indices and ferrule bands travel with the rubber.
        for segment,material in [(1,'rubber'),(2,'cast'),(3,'rubber'),(5,'tarnish'),
                  (8,'cast' if jacket=='hose' else 'rubber'),(39,'rubber'),
                  (45,'hose' if j==0 else 'new'),(47,jacket),(57,'metal'),
                  (58,'rubber'),(59,'cast'),(60,'metal')]:
            index=ids.setdefault(material,len(ids))
            for k in range(HOSE_SIDES): segments[segment*HOSE_SIDES+k]=index
        if i in (0,2):
            # Faded axial print and separately crimped tracer rings show
            # the lay travelling through the moving U.
            for p in range(11,54):
                if p%13 in (3,4,10) or p in (38,39,45,46): continue
                k=4 if j else 5
                segments[p*HOSE_SIDES+k]=ids.setdefault('hose print',len(ids))
            start=HOSE_SEGMENTS*HOSE_SIDES+2
            for n,material in enumerate(['rubber','cast','metal' if j else 'tarnish',
                      'rubber','wrap' if jacket=='new' else 'fabric','rubber','metal','rubber']):
                index=ids.setdefault(material,len(ids))
                for k in range(HOSE_SIDES):
                    segments[start+n*HOSE_SIDES+k]=index
        o=b.finish()[0]
        o.shape_key_add(name='Home')
        poses=[-1,0,1,2,3,5,7,9,11,13,14,15,16,17,18,20,22,24,26,28,30,33,36,39,42,45,48,52,55,59,66,73]
        for q,t in enumerate(poses[1:],1):
            pose=o.shape_key_add(name='Return %02d'%t,from_mix=False)
            v,f=loop_mesh(i,j,t)
            pose.data.foreach_set('co',[x for p in v for x in p])
            for r in poses[max(0,q-1):q+2]:
                pose.value=float(t==r)
                key(pose,knock+r,'value')
        o.data.shape_keys.name=PREFIX+name
        cue(o.data.shape_keys)

def corner(i,foot,pin):
    east=pin[0]>0
    knock=base.KNOCKS[int(east)]
    name=('E' if east else 'W')+('N' if pin[1]>0 else 'S')
    root=obj(name+' datum',pos=pin)
    root.scale=(1 if east else -1,1 if pin[1]>0 else -1,1)
    bed=obj(name+' unload',parent=root)
    sleeve=obj(name+' intermediate rod',parent=bed)
    jaw=obj(name+' shoe',parent=bed)
    for t in range(-1,25):
        dx,dz=stroke(t)
        bed.location.z=dz
        sleeve.location.x=dx*.44
        jaw.location.x=dx
        for o,idx in ((bed,2),(sleeve,0),(jaw,0)): key(o,knock+t,'location',idx)
    for o in (bed,sleeve,jaw): cue(o)
    post=Batch(name+' post',root)
    platform=Batch(name+' ways',bed)
    tube=Batch(name+' sleeve',sleeve)
    slide=Batch(name+' grip',jaw)
    tower(post,abs(foot[0]-pin[0]),foot[2]-pin[2],i)
    fitted_work(post,i,abs(foot[0]-pin[0]),foot[2]-pin[2])
    pier_detail(post,i,abs(foot[0]-pin[0]),foot[2]-pin[2])
    table(platform,i)
    pressure(platform,tube,slide,i)
    seat(slide,i)
    carriage(slide,i)
    hoses(root,post,i,knock)
    jaw_detail(slide,i)
    limit_roller(platform,jaw,name,knock)
    ram_detail(platform,tube,slide,i)
    guide_detail(platform,i)
    slide_wear(platform,slide,i)
    for b in (post,platform,tube,slide): b.finish()

def proof():
    p=base.collect(shared.proof_light(base.PROOF,shared.SEA_ROT,PREFIX,
            on_frame=base.PROOF_ON,strength=PROOF_POWER),col)
    glass=bpy.data.materials[PREFIX+'Prismatic glass']
    glass.name=PREFIX+'EMIT_Proof'
    cue(glass.node_tree,mode='CONSTANT')
    # The standard rear flange protrudes 10 mm into the opening at this
    # datum. Slot the backing plate 12 mm west and shift its two bolt pairs.
    # The 480 mm flange, the shared optics and the PROOF datum keep full size.
    for ob in p.children:
        if ob.name==PREFIX+'Mount': ob.location.x-=.012
        if ob.name.startswith(PREFIX+'Small fittings') and ob.type=='MESH':
            for v in ob.data.vertices:
                if abs(v.co.x)>.206 and v.co.y>-.04: v.co.x-=.012
            ob.data.update()
    b=Batch('proof bracket',p)
    b.box('blue',(-.093,.066,0),(.608,.129,.392),.015)
    b.box('ironwork',(-1.349,.064,0),(1.921,.098,.196),.009)
    b.box('cast',(-2.212,.39,-.05),(.142,.77,.159),.009)
    b.box('cast',(-2.212,.699,-.217),(.167,.143,.38),.009)
    b.box('web',(-1.717,.701,-.261),(.97,.15,.12),.005)
    for x in (-.34,.171):
        for z in (-.149,.149):
            b.cyl('metal',(x,-.002,z),.037,.009,'Y',24,.002)
            b.cyl('steel',(x,-.018,z),.026,.03,'Y',6,.003)
    proof_details(b)
    prism_falloff(glass)
    bracket_weather(b)
    lens_relief(b)
    b.finish()

def lamp():
    # Dark back to camera, shielded inspection spot at the west jaw.
    p=Vector((-5.64,-3.392,17.694))
    target=Vector(base.PINS[0])+Vector((-.594,-.222,-.376))
    aim=(target-p).normalized()
    support=Batch('inspection pivot')
    support.bar('web',(-7.441,-3.11,15.50),(-7.441,-3.11,17.806),.078,.082,.005)
    support.bar('cast',(-7.44,-3.11,17.781),p-aim*.119,.069,.085,.005)
    support.bar('cast',(-7.44,-3.11,17.22),(-6.661,-3.195,17.779),.055,.06,.004)
    supply_lead(support,p,aim)
    support.finish()
    housing=obj('inspection hood',pos=p)
    housing.rotation_euler=aim.to_track_quat('-Z','Y').to_euler()
    b=Batch('hood',housing)
    b.cyl('ink',(0,0,.117),.169,.225,'Z',32,.012)
    b.cyl('steel',(0,0,.023),.178,.037,'Z',32,.004)
    lamp_details(b)
    b.finish()
    d=bpy.data.lights.new(PREFIX+'LAMP_Jaw','SPOT')
    d.energy=PRACTICAL_W
    d.use_temperature=True
    d.temperature=shared.LAMP_K['inspection']
    d.spot_size=math.radians(65)
    d.spot_blend=.73
    d.shadow_soft_size=.11
    obj('LAMP_Jaw',d,housing,(0,0,-.025))

def tracks():
    b=Batch('ledge bracket')
    for x in (-6.308,-5.462):
        b.box('web',(x,-3.583,12.297),(.148,2.263,.248),.006)
        b.bar('web',(x,-2.445,10.42),(x,-4.521,12.201),.135,.149,.006)
        for z in (10.421,12.29):
            b.box('cast',(x,-2.548,z),(.261,.113,.4),.008)
    for y in (-3.787,-4.545):
        b.box('cast',(-6.625,y,12.48),(3.111,.222,.145),.007)
        b.box('alloy',(-6.625,y,12.556),(3.111,.131,.018),.003)
    guide_beams(b)
    b.finish()

def guard(b,side):
    y=side*.51
    tip=.994 if side<0 else -.215
    path=guard_path(y,tip,side)
    b.tube('old',path,.032,20)
    if side<0: worn_guard(b,path)
    b.tube('steel',[(-1.201,y,.685),(tip,y-(.009 if side<0 else 0),.685)],.018,16)
    rail_wear(b,side,path,tip,y)
    for x in (-1.201,tip):
        b.cyl('cast',(x,y,.245),.049,.194)
        b.cyl('steel',(x,y,.343),.051,.026)
    b.box('ironwork',((tip-1.201)*.5,y,.227),(tip+1.215,.048,.142),.005)

def ledge_pos(f):
    a,d=base.LEDGE_FRAMES
    return Vector(base.LEDGE_OUT).lerp(Vector(base.LEDGE_STOW),ease((f-a)/(d-a)))

def carrier():
    # Constant pitch chain. The turn travels half as far as the translating end.
    r=.206
    y=-4.897
    x0=-5.16
    z=12.108
    b=Batch('carrier mount')
    b.box('web',(-6.292,y,z-.072),(2.476,.211,.052),.004)
    for x in (-5.425,-6.302):
        b.box('cast',(x,-4.729,z-.105),(.132,.486,.092),.004)
        b.box('web',(x,-4.602,z+.038),(.132,.14,.223),.004)
    b.box('steel',(x0+.045,y,z),(.115,.172,.134),.005)
    b.box('cast',(x0-.04,-4.727,z-.033),(.109,.434,.086),.005)
    for x in (x0+.043,x0-.038):
        b.cyl('metal',(x,y-.082,z-.017),.034,.029,'Y',6,.003)
    b.box('steel',(-6.292,y-.107,z-.057),(2.473,.016,.057),.003)
    b.box('ink',(-6.292,y+.095,z-.055),(2.482,.023,.085),.003)
    for x in (-7.419,-7.137,-6.437,-5.802,-5.194):
        b.cyl('steel',(x,y-.124,z-.06),.016,.021,'Y',6)
    b.tube('rubber',curve([(-5.19,-4.928,z),(-5.124,-4.714,z-.033),
           (-5.168,-4.431,z-.073),(-5.288,-4.362,z-.111),(-5.476,-4.375,z-.14)]),.023,10)
    b.finish()
    def path(d,x1):
        run=(LINKS*PITCH-pi*r+x0-x1)*.5
        s=d-run
        if s<0: return Vector((x0-d,y,z))
        if s<pi*r: return Vector((x0-run-r*sin(s/r),y,z+r-r*cos(s/r)))
        return Vector((x0-run+s-pi*r,y,z+2*r))
    b=Batch('carrier link')
    for side in SIDES:
        b.box('galvanic' if side<0 else 'ink',(0,side*.074,0),(.104,.028,.087),.006)
    b.box('cast',(0,0,0),(.068,.143,.072))
    b.cyl('dull zinc',(-PITCH*.5,0,0),.027,.194,'Y',12)
    b.cyl('ink',(-PITCH*.5,0,0),.011,.199,'Y',8)
    b.cyl('cast',(-PITCH*.5,0,0),.043,.171,'Y',12)
    b.box('metal',(.031,0,-.035),(.032,.154,.015),.002)
    b.box('ink',(.019,.089,0),(.044,.003,.025))
    b.box('roller',(.004,-.089,-.032),(.077,.006,.009))
    b.box('steel',(.005,-.089,.033),(.073,.006,.007))
    b.box('rubber',(0,0,.0025),(.122,.079,.059))
    # Reuse mesh data blocks across articulated links, including bevels.
    links=[]
    for j in range(LINKS):
        o=obj('Carrier hinge %02d'%j)
        links.append(o)
        if j in (4,12,13,16,19,23,26):
            keeper=Batch('Replaced link',o)
            keeper.cyl('tarnish' if j%3 else 'old',(-.056,-.096,0),.034,.006,'Y',16)
            keeper.cyl('steel',(-.056,-.10,0),.022,.006,'Y',6)
            keeper.cyl('ink',(-.056,-.104,0),.009,.004,'Y',6)
            if j in (12,13,23):
                keeper.box('old' if j==13 else 'roller',(.005,-.091,0),(.062,.009,.053),.003)
                keeper.box('metal',(.006,-.097,.001),(.041,.005,.011))
            keeper.finish()
        if j==0:
            b.par=o
            masters=b.finish()
        else:
            for master in masters:
                cp=master.copy()
                cp.parent=o
                col.objects.link(cp)
    a,d=base.LEDGE_FRAMES
    for f in range(a,d+1):
        x1=ledge_pos(f).x+.47
        for j,o in enumerate(links):
            p,q=path(j*PITCH,x1),path((j+1)*PITCH,x1)
            o.location=(p+q)*.5
            # Direction from -X through +Z to +X.
            o.rotation_euler.y=math.atan2((q-p).z,-(q-p).x)
            key(o,f)
            key(o,f,'rotation_euler',1)
    for o in links: cue(o,'S2')

def ledge():
    tracks()
    root=obj('Withdraw platform')
    w,d,h=base.LEDGE_SIZE
    b=Batch('step',root)
    tread(b,w,d)
    for s in SIDES:
        b.box('old',(0,s*(d*.5-.031),-.01),(w,.062,.288),.007)
        b.box('steel',(0,s*.379,-.093),(w-.035,.133,.131),.005)
        b.box('yellow',(s*(w*.5-.047),0,-.007),(.094,d-.039,.301),.006)
        guard(b,s)
    for j in range(7):
        b.box('web',((j-3)*.382,0,-.014),(.057,1.061,.223),.004)
    b.box('cast',(.49,-.636,-.16),(.155,.31,.209),.006)
    b.box('old',(.569,-.71,-.183),(.133,.187,.135),.004)
    for x in (.532,.603):
        b.cyl('steel',(x,-.801,-.18),.019,.017,'Y',6,.002)
    b.cyl('metal',(.49,-.643,-.126),.037,.124,'Y',16)
    b.box('ink',(.49,-.61,-.06),(.191,.047,.137),.004)
    ledge_details(b,w,d)
    stop_button(b)
    ledge_use(b)
    b.finish()
    a,d=base.LEDGE_FRAMES
    for f in range(a,d+1):
        root.location=ledge_pos(f)
        key(root,f)
    cue(root,'S2')
    carrier()

def build():
    global col,M,rng,nut_rng
    col=bpy.data.collections.new('CRADLE')
    bpy.context.scene.collection.children.link(col)
    rng=random.Random(SEED)
    nut_rng=random.Random(SEED+9)
    M=material_set()
    for i,(foot,pin) in enumerate(zip(base.CRADLE_FEET,base.PINS)):
        corner(i,foot,pin)
    proof()
    lamp()
    ledge()

# --- machined and hand-fitted details ---
def letter(parent,text,point,h,mat='paint',normal=(0,-1,0),up=(0,0,1),tracking=1.1):
    n=Vector(normal)
    z=Vector(up)
    data=bpy.data.curves.new(PREFIX+'transfer','FONT')
    data.body=text
    data.size=h
    data.align_x='CENTER'
    data.align_y='CENTER'
    data.space_character=tracking
    data.resolution_u=4
    data.materials.append(M[mat])
    o=obj('transfer',data,parent,point)
    o.rotation_euler=Matrix([z.cross(n),z,n]).transposed().to_euler()
    return o

def mark(b,m,path,y,side=1):
    # Thin flakes and stamps on a vertical face. Deliberately no bevel.
    a=sum(x*z1-x1*z for (x,z),(x1,z1) in zip(path,path[1:]+path[:1]))
    if a*side>0: path=path[::-1]
    b.add(m,[(x,y,z) for x,z in path],[tuple(range(len(path)))])
def scratch(b,m,x,y,z,w,h,skew=0,side=1,n=7):
    path=[]
    for j in range(n+1):
        t=j/n
        path.append((x+w*t,z+skew*t+h*rng.uniform(-.56,.12)))
    for j in reversed(range(1,n)):
        t=(j+rng.uniform(-.3,.3))/n
        path.append((x+w*t,z+skew*t+h*rng.uniform(.16,.79)))
    mark(b,m,path,y,side)
def wipe(b,m,x,y,z,w,h,side=1):
    # Ragged downward run originating at a fastening.
    t=[(x-w*.56,z),(x-w*.46,z-.32*h),(x-w*.13,z-.58*h),(x-.19*w,z-.92*h),
       (x-.08*w,z-h),(x+.11*w,z-.97*h),(x+.06*w,z-.75*h),(x+.2*w,z-.65*h),
       (x+.3*w,z-.29*h),(x+.73*w,z-.07*h),(x+.37*w,z+.035*h)]
    mark(b,m,t,y,side)

def curve(pts,steps=10):
    # Interpolating cubic. Cable runs are dimensioned through their clamps.
    p=[Vector(a) for a in pts]
    v=[]
    for j in range(len(p)-1):
        a,d=p[j],p[j+1]
        b=(d-p[max(j-1,0)])*.5
        c=(p[min(j+2,len(p)-1)]-a)*.5
        for i in range(steps):
            t=i/steps
            v.append(a+(d-a)*(3*t*t-2*t**3)+b*t*(1-t)**2+c*t*t*(t-1))
    return v+[p[-1]]

def proof_details(b):
    # Paint losses at the mounting feet. Lower bolt carries the last old washer.
    for x in (-.34,.171):
        for z in (-.149,.149):
            b.cyl('grime',(x,-.034,z),.011,.003,'Y',8)
            b.cyl('steel',(x,-.036,z),.007,.004,'Y',12,.001)
            for j in range(2):
                a=rng.uniform(0,tau)
                xx=min(.192,x+.039*sin(a))
                zz=z+.037*cos(a)
                scratch(b,'undercoat',xx-.012,.0008,zz,.025,.007,rng.uniform(-.009,.009),-1,n=5)
    # An old scraped lip and a second scrape along its right return.
    for j in range(15):
        x=rng.choice((-.151,-.12,.135,.073))+rng.uniform(-.04,.012)
        width=min(.204-x,rng.uniform(.008,.062))
        scratch(b,rng.choice(('steel','alloy','wash')),x,-.1803-j*.000021,.111+rng.uniform(-.001,.001),
                width,.004,.0011,-1,n=6)
    for j in range(12):
        x=-.379+rng.uniform(0,.178)
        z=rng.choice((-.179,.172))+rng.uniform(-.003,.002)
        scratch(b,'steel' if j%4==0 else 'undercoat',x,.0009-j*.00003,z,rng.uniform(.014,.073),
                 rng.uniform(.003,.016),.009,-1,n=6)
    wipe(b,'wash',-.344,.0005,.113,.029,.155,-1)
    wipe(b,'undercoat',-.349,.0001,.114,.009,.119,-1)
    # Raised ID and a tiny cast datum on the return plate.
    b.box('ink',(-.312,-.002,.028),(.107,.011,.103),.003)
    letter(b.par,'K1',(-.312,-.0081,.031),.056,'label')
    for z in (-.067,-.097):
        b.box('tarnish',(-.309,-.001,z),(.067,.007,.005))
    # Connection and locknuts. The cord hangs ahead of the moving oil pipes.
    for x,z in [(-.257,-.195),(-.891,-.104)]:
        b.cyl('ink',(x,.076,z-.011),.049,.047,'Z',24,.003)
        b.cyl('metal',(x,.076,z-.029),.047,.028,'Z',6,.002)
        b.cyl('steel',(x,.076,z-.057),.033,.048,'Z',18,.003)
        for a in range(4): b.cyl('ink',(x,.076,z-.084-.012*a),.029-a*.002,.009)
    path=curve([(-.257,.076,-.268),(-.258,.076,-.343),(-.306,.06,-.461),
                (-.432,.046,-.541),(-.581,.042,-.542),(-.725,.051,-.487),
                (-.85,.065,-.358),(-.89,.076,-.249),(-.891,.076,-.174)],6)
    cable=Batch('Proof supply',b.par)
    cable.tube('new',path,.021,14)
    for i in (10,11,12,13):
        cable.tube('paper' if i!=12 else 'ink',path[i:i+2],.0227,12)
    for i in (28,29,33):
        cable.tube('rubber' if i!=29 else 'cast',path[i:i+2],.0227,12)
    tail_kick(cable,-.306,.238,base.KNOCKS[0],.022)
    # Rolled lips and rivets of the trough. Maintenance hatch on the side.
    b.box('steel',(-1.31,.012,.089),(1.81,.013,.017),.003)
    b.box('ink',(-1.309,.013,-.082),(1.811,.018,.021),.003)
    b.box('cast',(-.678,.008,.004),(.421,.023,.133),.007)
    b.box('blue',(-.675,-.003,.005),(.39,.013,.112),.005)
    for x in (-.833,-.525):
        for z in (-.027,.038):
            b.cyl('grime',(x,-.011,z),.018,.004,'Y',16)
            b.cyl('steel',(x,-.016,z),.012,.009,'Y',6,.001)
    for j in range(3):
        b.box('ink',(-.696,-.011,.026-.024*j),(.15,.005,.007))
    for i in range(9):
        scratch(b,'steel' if i%3==0 else 'wash',rng.uniform(-1.34,-.51),-.0006,.083,.07,.006,.004,-1)
    # Wire run back to the column and cranked support.
    for x in (-1.145,-1.738,-2.07):
        b.box('cast',(x,.059,-.02),(.048,.124,.216),.003)
        b.cyl('steel',(x,-.017,-.014),.025,.031,'Y',6,.003)
    b.bar('web',(-2.212,.677,-.247),(-2.21,.058,-.022),.078,.093,.004)

def front_text(b,k,text,c,h,m='paint',tracking=1.1):
    # Mirrored tower frames. Keep the engraved words right-reading.
    o=letter(b.par,text,c,h,m,normal=(0,1,0),tracking=tracking)
    o.scale.x=1 if k in (0,3) else -1
    return o

def jaw_detail(b,i):
    # Gunmetal bushing, keeper ring and the safety tab on the protruding axle.
    near=i in (0,2)
    # Outer face stopped 0.5 mm shy of the full 440 mm envelope.
    b.cyl('grime',(.446,.201,-.223),.123,.005,'Y',40)
    b.cyl('metal',(.446,.203,-.223),.113,.009,'Y',40,.002)
    b.cyl('steel',(.446,.206,-.223),.104,.009,'Y',40,.003)
    b.cyl('oil',(.446,.21,-.223),.081,.005,'Y',40,.001)
    b.cyl('metal',(.446,.211,-.223),.074,.006,'Y',40,.002)
    b.cyl('steel',(.446,.212,-.223),.065,.015,'Y',6,.003)
    b.cyl('grime',(.446,.2194,-.223),.025,.0008,'Y',6)
    for j in range(4):
        a=j*pi*.5+.26
        u=.446+.093*sin(a)
        z=-.223+.093*cos(a)
        b.cyl('ink',(u,.21,z),.008,.003,'Y',14)
        b.cyl('metal',(u,.2117,z),.004,.001,'Y',10)
    # Tab and crescent impression on the locking ring.
    b.box('tarnish',(.416,.2165,-.148),(.016,.004,.042),.001,Euler((0,-.44,0)).to_matrix())
    scratch(b,'metal',.388,.2115,-.146,.039,.005,.014)
    scratch(b,'alloy',.389,.2117,-.147,.023,.003,.01)
    wipe(b,'wash',.458,.196,-.359,.019,.057)
    # Heel of the forging and thumb-sized crescent left by the grease gun.
    wipe(b,'metal',.191,.19526,-.311,.021,.045)
    wipe(b,'undercoat',.183,.19556,-.315,.009,.021)
    b.cyl('oil',(.188,.1958,-.289),.033,.002,'Y',22)
    b.cyl('nickel',(.188,.2172,-.289),.010,.0048,'Y',12,.001)
    scratch(b,'wash',.144,.1959,-.31,.032,.006,-.007)
    # Surviving primer flanked by shorter shiny strikes from loading.
    for x,z,w,h,dz in [(-.117,-.293,.147,.017,-.054),(-.064,-.337,.18,.011,-.061),
                            (.228,-.094,.064,.014,.033)]:
        scratch(b,'undercoat',x,.19535,z,w,h,dz)
        scratch(b,'steel',x+.004,.19558,z+.002,w*.81,h*.51,dz*.79)
        for j in range(9):
            t=rng.random()
            scratch(b,rng.choice(['undercoat','metal','wash']),x+t*w,.19586+j*.00002,
                 z+dz*t+rng.uniform(-.012,.016),rng.uniform(.004,.022),.006,-.004,n=3)
    if near: seat_finish(b,i)
    # Minor scuffs on the side face of the slide.
    for j in range(7 if near else 2):
        scratch(b,'metal' if j%2 else 'alloy',rng.uniform(.69,1.043),.40669+j*.0001,
                -.578-.134*rng.random(),rng.uniform(.061,.426),.006,.0007)
    # Grease seal on the roller and inset front bush.
    b.cyl('rubber',(.432,.431,-.442),.061,.006,'Y',28)
    b.cyl('bronze',(.432,.434,-.442),.048,.006,'Y',24)
    b.cyl('ink',(.432,.465,-.442),.012,.004,'Y',6)
    # Zinc crimps. Two different hose jackets serviced on different dates.
    for j in range(RETURN_LINES):
        x=.83+.14*j
        b.cyl('steel',(x,.84,-.575),.049,.095,'Y',20,.004)
        b.cyl('metal',(x,.883,-.575),.035,.014,'Y',6,.002)
        b.cyl('grime',(x,.89,-.575),.018,.003,'Y',6)
        b.cyl('metal',(x,.844,-.674),.06,.063,'Z',6,.003)
        b.cyl('rubber',(x,.844,-.709),.052,.014,'Z',22)
        b.cyl('metal',(x,.844,-.885),.047,.018,'Z',20,.002)
        for m in range(5):
            b.cyl('metal' if m%2 else 'tarnish',(x,.844,-.739-.024*m),.0568,.006,'Z',24)
        b.cyl('new',(x,.844,-.898),.042,.021,'Z',20)
        b.cyl('old' if j==0 else 'label',(x,.844,-.907),.0423,.008,'Z',20)
    # Four pressure labels fixed directly to the live parts.
    for x in (.781,1.019):
        b.cyl('ink',(x,.779,-.482),.009,.008,'Y',10)
    front_text(b,i,'21 MPa',(.9,.777,-.482),.042,'ink')
    # Travel pointer carried over the keeper rail.
    b.box('steel',(1.255,.471,-.496),(.074,.406,.087),.004)
    b.box('metal',(1.254,.659,-.676),(.066,.042,.376),.004)
    b.plate('paper',[(1.222,-.766),(1.288,-.766),(1.288,-.855),
                       (1.255,-.903),(1.222,-.855)],.685,.013,.002)
    b.screw((1.254,.693,-.801),.019,'metal')
    b.screw((1.254,.683,-.504),.022,'alloy')
    b.box('seal',(1.255,.693,-.859),(.015,.004,.062))
    b.box('ink',(1.255,.685,-.648),(.021,.013,.119),.003)
    # Old witness dab across one captive pin. Per-corner shift of the brush.
    x=.53+rng.uniform(-.015,.015)
    z=-.601
    mark(b,'paper',[(x-.009,z+.034),(x-.009,z-.041),(x+.011,z-.034),
                    (x+.008,z+.028),(x+.003,z+.04)],.447)

def helix(b,center,r,turns,pitch,wire,material,axis='Y',res=20,n=7):
    x,y,z=center
    path=[]
    for i in range(round(turns*res)+1):
        a=tau*i/res
        h=i*pitch/res
        p=(r*cos(a),h,r*sin(a))
        if axis=='X': p=(h,r*cos(a),r*sin(a))
        if axis=='Z': p=(r*cos(a),r*sin(a),h)
        path.append((x+p[0],y+p[1],z+p[2]))
    b.tube(material,path,wire,n)

def ram_detail(b,sleeve,jaw,i):
    near=i in (0,2)
    z=-.231
    # Wiper seals, strata of hard chrome and an oxide ring at the last
    # exposed limit. Keep the visible slide relatively smooth.
    for part,x,r in [(jaw,1.55,.091),(sleeve,2.313,.133)]:
        for delta,width,m in [(-.017,.003,'steel'),(-.011,.006,'metal'),(-.002,.011,'oil')]:
            part.cyl(m,(x+delta,0,z),r+.0006,width,'X',36)
    sleeve.cyl('rubber',(1.57,0,z),.116,.01,'X',28)
    sleeve.cyl('bronze',(1.563,0,z),.102,.006,'X',28)
    for p,x,r in [(sleeve,1.634,.161),(b,2.407,.185)]:
        for h in (-.032,.029):
            p.cyl('metal',(x+h,0,z),r+.0009,.009,'X',36)
        p.cyl('cast',(x,r-.003,z),.034,.018,'Y',16,.002)
        p.screw((x,r+.003,z),.023,'steel')
    # Slight oil accumulation just under two glands, no falling shower.
    if i==0:
        for part,x,r,l in [(sleeve,1.579,.141,.043),(b,2.349,.162,.029)]:
            pts=[(x,.049,z-r+.021),(x,.024,z-r+.004),(x,.011,z-r-.002),
                 (x-.003,.009,z-r-l*.52),(x-.003,.009,z-r-l*.82)]
            part.tube('oil',curve(pts,4),.006,10)
            part.cyl('oil',(x-.003,.009,z-r-l*.85),.010,.021,'Z',12,.004)
    # Rigid cross-over on the cylinder, with unequal swept bends and combs.
    for j,x in enumerate((2.745,3.284)):
        h=-.313+.152*j
        b.cyl('steel',(x,.388,z),.062,.042,'Y',6,.003)
        b.cyl('ink',(x,.416,z),.054,.018,'Y',20,.002)
        b.cyl('chrome',(x,.434,z),.045,.037,'Y',20,.003)
        b.cyl('steel',(x,.467,z),.036,.047,'Y',18,.003)
        b.cyl('ink',(x,.491,z),.018,.008,'Y',6)
        # Short angled take-off into a longitudinal header.
        if j==0:
            path=[(2.755,.461,z),(2.827,.461,z+.006),(2.955,.46,-.157),
                  (3.098,.46,-.131),(3.592,.46,-.131),(3.661,.46,-.16),
                  (3.695,.461,-.245),(3.695,.461,-.63),(3.681,.484,-.734),
                  (3.609,.524,-.784)]
        else:
            path=[(3.293,.461,z),(3.35,.461,z-.014),(3.428,.46,-.289),
                  (3.568,.46,-.294),(3.595,.46,-.261),(3.60,.446,-.204),
                  (3.60,.31,-.19),(3.60,.207,-.201)]
        b.tube('steel' if j==0 else 'tarnish',curve(path,4),.025,12)
        b.cyl('metal',(x+.071,.461,z if not j else z-.024),.035,.041,'X',6,.002)
    # Clamps, one on each front machine.
    if near:
        b.box('cast',(3.534,.363,-.213),(.073,.14,.298),.004)
        b.box('steel',(3.534,.471,-.213),(.079,.072,.291),.004)
        for v in (-.105,-.225,-.336): b.screw((3.534,.511,v),.019,'steel')
    for x in (2.546,3.565):
        b.cyl('steel',(x,.24,z),.052,.064,'Y',6,.003)
        b.cyl('ink',(x,.272,z),.021,.003,'Y',6)
    if near: helix(jaw,(.758,0,z),.095,3,.008,.004,'steel','X',20)

def guide_detail(b,i):
    # Sunken oil strip, wipe marks, pitting at the open end of the way.
    b.box('grime',(2.493,.587,-.674),(2.319,.006,.023),.002)
    b.box('steel',(2.494,.612,-.64),(2.346,.005,.011))
    b.box('wash',(2.48,.587,-.872),(2.356,.005,.016))
    for x in (1.32,1.45,1.897,2.61,2.755,3.08,3.526,3.633):
        if rng.random()<.62:
            wipe(b,'wash',x,.588,-.749,rng.uniform(.008,.023),rng.uniform(.042,.115))
            wipe(b,'wash',x+.005,.5884,-.751,.005,rng.uniform(.023,.073))
        b.cyl('ink',(x,.613,-.725),.009,.003,'Y',6)
    for x in (1.324,1.928,2.358,3.021,3.55):
        scratch(b,'steel',x,.6145,-.579,rng.uniform(.085,.148),.006,-.005)
    if i in (0,2):
        for j in range(8):
            x=1.255+j*.20
            front_text(b,i,str(j*2),(x,.6137,-.99),.045,'ink',1.0)
        for j in range(13):
            x=rng.uniform(1.23,2.74)
            z=rng.choice((-.886,-1.019))
            scratch(b,'grime' if j%2 else 'alloy',x,.6125+j*.00003,z,
                    rng.uniform(.039,.141),rng.uniform(.002,.006),.002)
        # Two front lockwire sets through the paired inboard hex bolts.
        for sign in SIDES:
            path=[]
            for j in range(57):
                t=j/56
                a=t*tau*11
                path.append((1.32+.13*t,.609+.017*sin(t*pi)+.0032*sign*cos(a),
                         -.725-.014*sin(t*pi)+.0032*sign*sin(a)))
            b.tube('alloy' if sign==1 else 'steel',path,.003,6)
    # Tapered cushion and covers on the end of each way.
    b.box('steel',(3.686,.035,-.744),(.053,.802,.423),.007)
    b.box('rubber',(3.628,.01,-.667),(.069,.708,.192),.007)

# --- translating access ledge ---
def tread(b,w,d):
    # Open serrated grating in a two-piece frame. Dark ribs behind the slots.
    for s in SIDES:
        b.box('web',(0,s*(d/2-.072),.131),(w,.144,.058),.005)
        b.box('web',(s*(w/2-.086),0,.13),(.172,d-.274,.059),.005)
        b.box('metal',(0,s*(d/2-.141),.118),(w-.324,.019,.079),.002)
        b.box('steel',(s*(w/2-.04),0,.16),(.067,d-.052,.012),.002)
        for j in range(6):
            b.box('ink',(s*(w/2-.047),(j-2.5)*.175,.167),(.03,.147,.005))
    b.box('web',(0,0,.123),(.079,.915,.073),.004)
    for i in range(TREAD_BARS):
        x=(i-.5*(TREAD_BARS-1))*.0446
        if abs(x)<.04: continue
        b.box('steel' if i%7 else 'tarnish',(x,0,.13),(.009,d-.264,.054),.001)
    for i in range(TREAD_TIES):
        y=(i-.5*(TREAD_TIES-1))*.0686
        b.box('metal',(0,y,.15),(w-.33,.011,.016),.001)
    for x in (-1.205,-.046,.045,1.204):
        for y in (-.308,.308):
            b.box('web',(x,y,.16),(.089,.045,.011),.001)
            b.cyl('steel',(x,y,.17),.015,.012,'Z',6)

def ledge_details(b,w,d):
    for s in SIDES:
        # Lapped rim, stiffening lip and the pads that ride on the two tracks.
        b.box('cast',(0,s*.565,-.147),(w-.079,.066,.017),.002)
        b.box('ink',(0,s*.481,.106),(w-.05,.021,.059),.003)
        b.box('metal',(0,s*.38,-.15),(w-.045,.151,.019),.003)
        for j in range(3):
            b.box('web',(-1.13+j*.938,s*.38,-.119),(.212,.179,.061),.005)
    b.box('cast',(1.358,0,-.008),(.01,1.118,.234),.003)
    for y in (-.425,0,.425):
        b.box('steel',(1.365,y,-.021),(.012,.195,.079),.003)
        b.box('rubber',(1.377,y,-.021),(.015,.18,.063),.003)
    b.box('yellow',(1.366,0,.076),(.011,1.111,.084),.002)
    for y in (-.418,-.075,.332):
        b.cyl('alloy',(1.373,y,.079),.018,.012,'X',6)
    # Riveted battens, battered pinch corner and a reused service stencil.
    for x in (-1.31,-1.21,-.671,.025,.353,.62,.969,1.319):
        for z in (-.097,.079):
            b.cyl('metal',(x,-.592,z),.023,.009,'Y',14)
            b.cyl('steel',(x,-.6,z),.016,.013,'Y',6,.002)
            if z>0 and rng.random()<.44:
                wipe(b,'undercoat',x,-.5903,z-.012,.008,rng.uniform(.033,.114),-1)
    b.box('ink',(-.939,-.592,.002),(.362,.011,.137),.003)
    letter(b.par,'W   1',(-.939,-.598,.004),.105,'paint')
    for x in (-1.106,-.777):
        b.cyl('metal',(x,-.6,0),.009,.008,'Y',10)
    # Two obsolete black diagonals interrupted by the patched end plate.
    for i in range(2):
        x=1.068+i*.107
        mark(b,'ink',[(x,-.122),(x+.05,-.122),(x+.155,.105),(x+.106,.105)],-.5907,-1)
    b.box('cast',(1.336,-.597,.005),(.046,.018,.23),.002)
    for x,z,dx in [(.091,.095,.177),(.786,-.103,.198),(1.13,.083,.177)]:
        toe_scar(b,x,z,dx)
    # Removable anti-skid insert under the step-off, held with countersunk screws.
    for s in SIDES:
        for j in range(3):
            b.cyl('steel',(1.31*s,.53-j*.53,.166),.017,.005,'Z',14)
            b.cyl('ink',(1.31*s,.53-j*.53,.169),.007,.003,'Z',6)
    b.box('cast',(1.206,-.468,.168),(.103,.175,.018),.003)
    for j in range(2):
        b.cyl('metal',(1.206,-.436-j*.077,.18),.02,.019,'Z',6,.003)
    for x in (-1.024,-.544,-.107,.47,1.12):
        b.box('web',(x,0,-.14),(.071,.942,.044),.003)
    for x in (-1.116,-.838,-.16,.136,.751):
        b.box('web',(x,-.5,.215),(.041,.094,.147),.003)
        b.cyl('steel',(x,-.55,.218),.013,.014,'Y',6)

def guard_path(y,tip,side):
    # Tangent quarter circles. A hit has pushed the last stanchion out and
    # depressed the handgrip by up to 36 mm over the last 45 centimetres.
    r=.141
    h=1.193
    pts=[(-1.201,y,.127),(-1.201,y,h-r-.14)]
    for j in range(15):
        a=j*pi/28
        pts.append((-1.201+r-r*cos(a),y,h-r+r*sin(a)))
    for j in range(1,20):
        t=j/20
        x=-1.201+r+t*(tip+1.201-2*r)
        pts.append((x,y,h))
    for j in range(15):
        a=j*pi/28
        pts.append((tip-r+r*sin(a),y,h-r+r*cos(a)))
    for j in range(1,15):
        pts.append((tip,y,(h-r)*(1-j/14)+.133*j/14))
    if side<0:
        for j,(x,yy,z) in enumerate(pts):
            damage=ease((x-tip+.56)/.445)*ease((z-.306)/.749)
            pts[j]=(x-.025*damage,yy-.064*damage,z-.036*damage)
    return pts

def rail_wear(b,side,path,tip,y):
    for x in (-1.201,tip):
        b.box('cast',(x,y,.177),(.151,.142,.037),.006)
        b.cyl('metal',(x,y,.214),.063,.056,'Z',20,.003)
        b.cyl('ink',(x,y,.349),.042,.038,'Z',18,.003)
        b.cyl('steel',(x,y,.363),.037,.021,'Z',18,.002)
        for s in SIDES:
            b.cyl('steel',(x+s*.053,y-.042,.201),.014,.019,'Z',6)
        b.cyl('metal',(x,y-.051,.273),.024,.026,'Y',6,.002)
        b.cyl('ink',(x,y-.066,.273),.01,.013,'Y',8)
        b.cyl('metal',(x,y,.242),.057,.008,'Z',20)
        b.cyl('steel',(x,y,.323),.0498,.007,'Z',20)
    if side>0: return
    # Impact chip on the bent corner. Longitudinal bare slivers, each flushed
    # to the actual roll of the pipe along the bend.
    for j in range(17):
        idx=rng.randrange(33,48)
        a=rng.uniform(-.14,1.04)
        angular_width=rng.uniform(.03,.26)
        m=rng.choice(['undercoat','wash','alloy','metal','tarnish'])
        count=rng.randint(2,5)
        prev=None
        for n in range(count+1):
            k=idx+n
            d=Vector(path[k+1])-Vector(path[k-1])
            d.normalize()
            forward=Vector((0,-1,0))
            above=forward.cross(d).normalized()
            forward=d.cross(above).normalized()
            if n==0 or n==count: w=.013
            else: w=angular_width*rng.uniform(.45,1.)
            edge=[Vector(path[k])+(.03217+.000017*j)*
                  (forward*cos(t)+above*sin(t)) for t in [a-w,a+w]]
            if prev is not None: b.add(m,prev+edge,[(0,2,3,1)])
            prev=edge
    # Old paint-band and binding at the grip.
    for j,(x,s,m) in enumerate(((.221,.073,'wash'),(.273,.03,'metal'),(.303,.015,'steel'))):
        b.cyl(m,(x,y,1.193),.0328,s,'X',20)
    # Loose tail of old binding, a pair of clamps and a rubbed patch
    # where boots catch the horizontal stay.
    loose_binding(b.par,y)
    b.cyl('metal',(.223,y,1.193),.0343,.007,'X',20)
    b.cyl('wash',(.656,y-.007,.685),.0186,.081,'X',16)
    b.cyl('steel',(.719,y-.008,.685),.019,.038,'X',16)
    for j in range(3):
        b.cyl('ink',(.562+j*.025,y-.007,.685),.0187,.005,'X',16)
    # A bright scarf at the midrail connection, then the bent post.
    b.tube('metal',[(tip-.095,y-.016,.685),(tip-.023,y-.016,.685)],.023,12)
    b.tube('steel',[(tip-.099,y-.016,.685),(tip-.094,y-.016,.685)],.024,12)

def stop_button(b):
    # Mechanical guarded mushroom facing the end of the platform.
    x,y,z=-.132,.498,.837
    b.box('cast',(x,y,z),(.143,.193,.263),.011)
    b.box('ink',(x,y-.1,z),(.123,.012,.233),.005)
    b.box('steel',(x,y-.111,z),(.105,.012,.219),.003)
    for t in (-.08,.08):
        b.cyl('cast',(x,y-.121,z+t),.013,.014,'Y',10)
        b.cyl('metal',(x,y-.13,z+t),.007,.006,'Y',6)
    b.box('ink',(x,y-.119,z),(.079,.004,.091),.002)
    letter(b.par,'STOP',(x,y-.122,z),.024,'paper',tracking=1.)
    b.box('old',(x+.079,y,z),(.04,.174,.239),.007)
    b.cyl('grime',(x+.103,y,z),.071,.019,'X',28,.003)
    b.cyl('bronze',(x+.111,y,z),.061,.018,'X',28,.003)
    b.cyl('ink',(x+.143,y,z),.038,.072,'X',20)
    b.cyl('seal',(x+.173,y,z),.06,.051,'X',24,.007)
    b.cyl('seal',(x+.2,y,z),.05,.01,'X',24,.003)
    for s in SIDES:
        b.box('old',(x+.137,y,z+s*.106),(.19,.177,.012),.002)
        for j in SIDES:
            b.cyl('steel',(x+.098,y+.073*j,z+s*.089),.011,.018,'X',6)
    b.tube('rubber',curve([(x,y,z-.123),(x,.48,.561),(-.159,.463,.368),(-.147,.46,.196)]),.016)
    b.cyl('metal',(x,y,z-.139),.029,.046,'Z',6)
    b.cyl('metal',(-.147,.463,.185),.027,.082,'Z',6)

def relief_cheek(b,x,y,z):
    # Triangular gusset with an open flanged lightening hole. Shoot a ray
    # from the hole centre out to each side for a watertight front and back.
    pts=[(-.81,.256),(.456,.256),(.456,-.71)]
    angles=sorted([math.atan2(v,u)%tau for u,v in pts]+[tau*i/40 for i in range(40)])
    def edge(a):
        factors=[]
        for (u,v),(u1,v1) in zip(pts,pts[1:]+pts[:1]):
            den=cos(a)*(v1-v)-sin(a)*(u1-u)
            if abs(den)<1e-8: continue
            d=(u*v1-v*u1)/den
            if d>0: factors.append(d)
        return min(factors)
    vs=[]; fs=[]
    for a in angles:
        for t,r in [(-.032,.138),(-.026,.154),(-.026,edge(a)),(.026,edge(a)),
                    (.026,.154),(.032,.138),(.028,.129),(-.028,.129)]:
            vs.append((x+t,y+r*cos(a),z+r*sin(a)))
    for i in range(len(angles)):
        for j in range(8):
            k=(i+1)%len(angles)
            t=(j+1)%8
            fs.append((i*8+j,i*8+t,k*8+t,k*8+j))
    b.add('rib',vs,fs)

def guide_beams(b):
    for x in (-6.308,-5.462):
        relief_cheek(b,x,-2.972,11.95)
        b.bar('rib',(x,-2.51,10.806),(x,-4.223,12.237),.063,.061,.003)
        b.box('web',(x,-2.579,11.3),(.272,.149,2.255),.007)
        for z in (10.309,10.522,11.946,12.24):
            for d in (-.088,.088):
                b.cyl('steel',(x+d,-2.655,z),.026,.039,'Y',6,.002)
        for y in (-3.785,-4.545):
            b.box('cast',(x,y,12.386),(.311,.312,.085),.007)
            for side in SIDES:
                b.cyl('metal',(x+.121*side,y,12.366),.031,.077,'Z',6)
        b.box('web',(x,-4.571,12.297),(.181,.088,.268),.005)
    for y in (-3.787,-4.545):
        b.box('steel',(-6.625,y-.117,12.471),(3.101,.027,.042),.003)
        b.box('grime',(-6.625,y-.111,12.502),(3.091,.013,.023),.002)
        b.box('web',(-6.628,y,12.402),(3.115,.292,.034),.003)
        b.box('cast',(-8.088,y,12.526),(.167,.249,.209),.007)
        b.box('rubber',(-7.996,y,12.574),(.061,.207,.119),.005)
        for x in (-8.116,-7.926,-7.51,-6.622,-6.412,-5.461,-5.174):
            b.cyl('metal',(x,y-.126,12.467),.031,.027,'Y',16)
            b.cyl('steel',(x,y-.146,12.467),.019,.027,'Y',6)
    # Powered rack tucked between the runners.
    b.box('ink',(-6.624,-4.163,12.489),(2.981,.171,.136),.007)
    b.cyl('web',(-7.704,-4.16,12.267),.153,.579,'Y',24,.007)
    b.box('cast',(-7.691,-4.17,12.381),(.421,.278,.267),.008)
    b.cyl('steel',(-7.705,-4.45,12.264),.147,.078,'Y',24,.004)
    for j in range(5):
        b.cyl('cast',(-7.703,-4.047-.045*j,12.267),.171,.017,'Y',24)
    b.tube('rubber',curve([(-7.663,-4.008,12.283),(-7.647,-3.842,12.212),
                 (-7.356,-3.796,12.17),(-6.727,-3.772,12.273),
                 (-6.34,-3.75,12.322)]),.025)

def loop_mesh(i,j,t):
    pts=loop_path(i,j,t)
    # Strain relief and tape at measured distances down the actual hose.
    # Linear interpolation in arc length keeps the swages out of the U bend.
    # Dense rings near both working ends, fewer in the slack section.
    lengths=[0.]
    for a,d in zip(pts,pts[1:]): lengths.append(lengths[-1]+(d-a).length)
    left=[.0,.039,.077,.086,.127,.15,.166,.181,.194,.207,.251]
    right=[.0,.031,.087,.111,.152,.171,.214,.258]
    mid=HOSE_SEGMENTS+1-len(left)-len(right)
    samples=left+[left[-1]+(lengths[-1]-left[-1]-right[-1])*(k+1)/(mid+1)
                     for k in range(mid)]+[lengths[-1]-v for v in reversed(right)]
    points=[]
    radii=[]
    m=1
    for k,d in enumerate(samples):
        while lengths[m]<d: m+=1
        u=(d-lengths[m-1])/(lengths[m]-lengths[m-1])
        points.append(pts[m-1].lerp(pts[m],u))
        r=.035 if j else .038
        radii.append(r+(.005 if k<=3 or k>=58 else .001 if k in (5,6,8,9) else 0.))
    verts,faces=tube_geom(points,radii,HOSE_SIDES)
    if i in (0,2):
        # Straight sleeve sections on the approach to the moving bend.
        # Sample centres by arc length, keeping ferrule thickness constant.
        vv=[]
        rr=[]
        for d,a in [(0,0),(.007,.005),(.021,.005),(.029,.003),(.05,.003),
                    (.111,.0038),(.126,.004),(.136,.004),(.147,0)]:
            s=d+.476+.156*j+.035*i
            k=next(k for k,d0 in enumerate(lengths) if d0>s)
            vv.append(pts[k-1].lerp(pts[k],(s-lengths[k-1])/(lengths[k]-lengths[k-1])))
            rr.append(r+a)
        shells,rings=tube_geom(vv,rr,HOSE_SIDES)
        faces.extend(tuple(idx+len(verts) for idx in f) for f in rings[:-2])
        verts.extend(shells)
    return verts,faces

def pier_detail(b,i,x,floor):
    # Anchor bolt threads, built-up flange pockets and rusty construction joints.
    near=i in (0,2)
    for side in SIDES:
        for j in range(STUD_ROWS):
            u=x+side*.667
            v=(j-1.5)*.451
            b.cyl('grime',(u,v,floor+.162),.106,.006,'Z',18)
            b.cyl('metal',(u,v,floor+.283),.054,.012,'Z',16)
            for m in range(3 if j!=1 else 2):
                b.cyl('steel',(u,v,floor+.295+.008*m),.045,.0045,'Z',16)
        u=x+side*.43
        b.box('cast',(u,.501,floor+.625),(.234,.039,.801),.007)
        b.box('grime',(u,.521,floor+.29),(.222,.005,.052))
        for v in (-.063,.063):
            for z in (.399,.912):
                b.screw((u+v,.52,floor+z),.031,'metal')
        for y in (-.46,.465):
            b.box('ironwork',(u,y,-1.948),(.312,.085,.651),.006)
            b.box('ironwork',(u,y*1.143,-1.929),(.256,.061,.523),.004)
        for v in (-.076,.076):
            for z in (-1.746,-2.121): b.screw((u+v,.562,z),.032,'steel')
        # One shop splice 5 m up. The tiny step is visible behind the rail.
        z=floor+5.33+(.029 if i in (1,3) else 0)
        b.box('grime',(u,.504,z),(.284,.013,.069))
        b.box('ironwork',(u,.517,z),(.274,.032,.459),.004)
        for q in (-.088,.088):
            for dz in (-.178,-.064,.064,.178):
                b.screw((u+q,.532,z+dz),.027,'web' if dz>0 else 'metal')
        # Scattered paint losses right at the flange. The longer trails
        # on the posts themselves come from the canister surface.
        for j in range(3):
            scratch(b,'wash' if j else 'metal',u+rng.uniform(-.129,.03),.50185+j*.00005,
                    -2.29-.081*rng.random(),rng.uniform(.011,.062),.009,-.004)
    # Horizontal toe welds and gusset returns. Capped through-bolts.
    b.box('cast',(x+.21,.601,-1.628),(2.025,.061,.063),.005)
    b.box('steel',(x+.18,.612,-1.459),(1.979,.023,.018),.002)
    for j,u in enumerate([1.356,1.527,1.81,2.314,2.732,3.121]):
        b.screw((u,.621,-1.536),.029,'metal')
        if j%2:
            wipe(b,'wash',u,.6204,-1.561,rng.uniform(.013,.039),rng.uniform(.033,.071))
    # Old stamped socket blocks and polished shoulders on the table jacks.
    for u in (x-.539,x+.81):
        for v in (-.348,.348):
            b.cyl('cast',(u,v,-1.429),.193,.046,'Z',24,.004)
            b.cyl('grime',(u,v,-1.272),.127,.024,'Z',24)
            for dx in (-.139,.139):
                b.cyl('steel',(u+dx,v,-1.395),.021,.034,'Z',6)
            b.cyl('steel',(u,v,-1.25),.114,.011,'Z',24)
    # Return manifold is carried on the plate overhang.
    b.box('web',(3.36,.449,-1.502),(.571,.564,.151),.008)
    b.plate('rib',[(2.921,-1.554),(3.615,-1.554),(3.446,-1.733),
        (2.872,-1.996),(2.635,-1.996)],.481,.054,.004)
    for u in (3.236,3.437,3.552):
        b.screw((u,.732,-1.50),.027)
        b.screw((u,.941,-1.357),.022,'steel')
    for u in (3.484,3.330):
        b.cyl('steel',(u,.846,-1.551),.054,.056,'Z',12,.002)
        b.cyl('grime',(u,.846,-1.59),.04,.025,'Z',20)
        b.cyl('bronze',(u,.846,-1.583),.05,.011,'Z',20)
    # Service lines feed straight down the outer chord, with a pair of
    # removable union spools above the maintenance valve.
    for j in range(2):
        u=x+.681+j*.119
        v=.301+j*.08
        path=[(3.46,v,-1.318),(3.472,v,-1.498),(3.461,v,-1.874-j*.13),
              (3.337,v,-2.069-j*.13),(u+.199,v,-2.147-j*.13),
              (u+.044,v,-2.219-j*.13),(u,v,-2.396-j*.13)]
        b.tube('steel' if j else 'metal',curve(path,5),.041,12)
        b.cyl('steel',(u,v,-2.396-j*.13),.059,.074,'Z',6,.003)
        b.cyl('grime',(u,v,-2.447-j*.13),.048,.035,'Z',16)
        b.cyl('metal' if not j else 'steel',(u,v,(-2.396-j*.13+floor+.45)/2),
                .041,(-2.396-j*.13-floor-.45),'Z',16)
        b.tube('metal',curve([(u,v,floor+.465),(u,v,floor+.397),
             (u-.046,v,floor+.314),(u-.134,v,floor+.274),
             (x+.444,v,floor+.272)]),.041,12)
        for z in (-2.725,-5.719,floor+2.366,floor+1.139):
            b.cyl('steel',(u,v,z),.061,.127,'Z',6,.003)
            b.cyl('metal',(u,v,z-.077),.055,.036,'Z',14)
            b.cyl('cast',(u,v,z+.072),.056,.027,'Z',14)
        b.cyl('old' if j==0 else 'ink',(u,v,floor+2.52),.043,.06,'Z',14)
    for z in (-3.028,-5.173,-6.943,-9.346):
        b.box('web',(x+.565,.322,z),(.291,.16,.136),.004)
        b.box('cast',(x+.742,.33,z),(.277,.251,.075),.004)
        for u in (x+.661,x+.811): b.screw((u,.454,z),.022)
    if near:
        service_valve(b,i,x,floor)
        head_plate(b,i,x)

def head_plate(b,i,x):
    # Worn inspection hatch around the inlet, direction of gravity visible.
    b.box('clad',(x,.476,-1.934),(.53,.082,.456),.008)
    b.box('ink',(x,.522,-1.931),(.456,.038,.349),.007)
    b.box('clad',(x,.544,-1.93),(.44,.023,.337),.006)
    for sign in SIDES:
        for dz in (-.118,.118): b.screw((x+.176*sign,.556,-1.93+dz),.025)
        wipe(b,'wash',x+.176*sign,.5558,-1.839,.027,.097+.041*sign)
    b.box('metal',(x,.561,-1.872),(.189,.014,.102),.002)
    front_text(b,i,'P  '+('W' if i==0 else 'E')+'1',(x,.569,-1.872),.066,'label')
    for j in range(3): b.box('cast',(x,.559,-1.983-.027*j),(.237,.009,.014),.002)
    # Short bonding jumper from the removable cap to the front flange.
    path=[(x-.253,.527,-2.093),(x-.249,.591,-2.169),
          (x-.205,.601,-2.279),(x-.172,.59,-2.37),
          (x-.206,.55,-2.446),(x-.304,.524,-2.484),
          (x-.404,.522,-2.427),(x-.431,.502,-2.366)]
    earth=Batch('Earth tail '+str(i),b.par)
    braid=curve(path,6)
    earth.tube('ground' if i==0 else 'tarnish',braid,.0145,12)
    for j,p in enumerate((path[0],path[-1])):
        u,v,z=p
        b.cyl('grime',(u,v,z),.039,.004,'Y',18)
        b.cyl('copper',(u,v+.003,z),.031,.008,'Y',16)
        b.screw((u,v+.008,z),.024,'steel')
        crimp=braid[:9] if not j else braid[-1:-10:-1]
        earth.tube('copper',crimp[:6],.019,10)
        earth.tube('metal' if j else 'steel',crimp[3:8],.02,10)
        earth.tube('ink',crimp[7:9],.0175,10)
    # The woven protective sheath has come away from one crimp.
    for j in (10,12,14,17,21,27,29,31):
        earth.tube('metal' if j%2 else 'tarnish',braid[j:j+2],.0151,10)
    tail_kick(earth, -2.135, .355, base.KNOCKS[i//2],.026)
    for sign in SIDES:
        u=x+sign*.43
        b.box('ink',(u,.501,-2.35),(.275,.005,.013))
        for j in range(6):
            scratch(b,'metal' if j%2 else 'wash',u-.11+.026*j,
                     .5017+.00016*j,-2.381+rng.uniform(-.017,.028),.06,.012,.003)

def service_valve(b,i,x,z):
    # Manual isolation, reachable from the floor. Muted under dispatch.
    b.box('cast',(x+.32,.598,z+1.627),(.647,.216,.736),.014)
    b.box('web',(x+.322,.707,z+1.622),(.604,.039,.683),.007)
    for u in (x+.079,x+.554):
        for h in (z+1.332,z+1.913): b.screw((u,.731,h),.023)
    b.cyl('metal',(x+.295,.748,z+1.623),.124,.12,'Y',22,.005)
    b.cyl('steel',(x+.295,.844,z+1.623),.067,.143,'Y',16)
    for j in range(3):
        a=j*tau/3+.22
        b.tube('cast',[(x+.295,.881,z+1.623),(x+.295+.215*cos(a),.931,z+1.623+.215*sin(a))],.023)
    path=[(x+.295+.213*cos(j*pi/24),.931,z+1.623+.213*sin(j*pi/24)) for j in range(49)]
    b.tube('rib',path,.022,10)
    b.cyl('metal',(x+.295,.94,z+1.623),.052,.078,'Y',6,.003)
    b.box('metal',(x+.538,.734,z+1.615),(.066,.018,.268),.003)
    for h in range(6):
        b.box('label',(x+.553,.745,z+1.554+.026*h),(.023,.005,.006))
    for j in range(2):
        b.tube('new',curve([(x+.042+.083*j,.624,z+1.35),
             (x+.041+.081*j,.61,z+1.102),(x-.012,.498,z+.851-j*.08),
             (x-.09,.26,z+.697-j*.12),(x-.084,.108,z+.329)]),.027,10)
        b.cyl('metal',(x+.042+.083*j,.624,z+1.242),.041,.074,'Z',6)

def supply_lead(b,p,aim):
    tip=p-aim*.201
    b.tube('rubber',curve([(-7.382,-3.114,15.53),(-7.407,-3.082,16.33),
       (-7.398,-3.058,17.623),(-7.293,-3.057,17.805),(-6.663,-3.149,17.799),
       (-6.132,-3.276,17.691),(-5.951,-3.364,17.706),tuple(tip)]),.016)
    for z in (15.614,16.288,17.348,17.757):
        b.box('steel',(-7.429,-3.104,z),(.12,.121,.04),.004)
    b.cyl('cast',(-7.441,-3.11,17.77),.084,.161,'Y',16,.005)
    b.cyl('steel',(-7.441,-3.19,17.77),.041,.03,'Y',6,.002)
    b.cyl('steel',tuple(tip),.083,.186,'Y',16,.005)

def lamp_details(b):
    # A single hooded source. The visible diffuser is excluded from light sampling.
    m=shared._surface(PREFIX+'EMIT_Inspection glass','#D9D2BC',.06,.38)
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Emission Color'].default_value=TINT_4400+(1.,)
    p.inputs['Emission Strength'].default_value=2.8
    m.cycles.emission_sampling='NONE'
    M['opal']=m
    b.cyl('opal',(0,0,.004),.153,.009,'Z',32)
    for j in range(5):
        b.cyl('cast',(0,0,.07+.031*j),.179,.014,'Z',32,.003)
    b.cyl('steel',(0,0,.215),.131,.05,'Z',32,.005)
    b.cyl('ink',(0,0,.255),.093,.054,'Z',22,.006)
    # Partial shade open below, no surface in the spot cone.
    for j in range(24):
        a=j*pi/24
        c=(j+1)*pi/24
        v=[(r*cos(k),r*sin(k),z) for r,z in [(.178,.024),(.188,-.131),(.181,-.131),(.171,.024)] for k in (a,c)]
        fs=[(0,2,3,1),(2,4,5,3),(4,6,7,5)]
        if j==0: fs.append((0,6,4,2))
        if j==23: fs.append((1,3,5,7))
        b.add('ink',v,fs)

def lens_relief(b):
    # The shared light has nine flutes in each window. Preserve those lenses
    # and their keyed strength. Thin unlit bevels catch between flutes.
    m=shared._surface(PREFIX+'lens channels','#34534A',.23,.205)
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Alpha'].default_value=.245
    M['flute']=m
    for s in SIDES:
        x=.077*s
        for j in range(9):
            u=x+.013*(j-4)+.0024
            h=.045 if j in (0,8) else .048
            b.box('flute',(u,-.13148,.008),(.0026,.0005,2*h))
        for j in range(4):
            x0=x-.05+j*.023
            scratch(b,'wash',x0,-.1219,-.053,.012,.003,.002,-1,n=3)

def limit_roller(table,jaw,name,knock):
    # Small cam follower. Tread makes contact on the inner nose of the
    # keeper, then turns at the speed of the returning tongue.
    table.plate('steel',[(1.255,-.613),(1.255,-.569),(RAMP_X,-.544),
        (2.023,-.544),(2.023,-.606),(1.992,-.613)],.468,.117,.003)
    table.box('nickel',(1.666,.422,-.544),(.679,.023,.001))
    wheel=obj(name+' limit follower',parent=jaw,pos=(.432,0,-.442))
    b=Batch(name+' rolling lip',wheel)
    b.cyl('steel',(0,.349,0),LIMIT_RADIUS,.156,'Y',40,.004)
    b.cyl('grime',(0,.416,0),.088,.024,'Y',36,.002)
    b.cyl('alloy',(0,.423,0),.079,.012,'Y',36,.002)
    for j in range(6):
        a=tau*j/6+.27
        b.cyl('metal',(.071*sin(a),.429,.071*cos(a)),.006,.002,'Y',10)
    b.box('paint',(-.094,.427,0),(.013,.003,.009))
    b.finish()
    for t in range(8,25):
        wheel.rotation_euler.y=max(0.,stroke(t)[0]+.432-RAMP_X)/LIMIT_RADIUS
        key(wheel,knock+t,'rotation_euler',1)
    cue(wheel)

def toe_scar(b,x,z,dx):
    # Breaks in the primer surrounding three rubbed spots on the leading lip.
    # A narrow exposed centre with small discontiguous flakes either side.
    slope=rng.uniform(-.017,.019)
    for j,(k,m,h,w) in enumerate([(.0,'wash',.018,.88),(.008,'undercoat',.012,.74),
                              (.018,'metal',.009,.68),(.027,'alloy',.005,.38)]):
        scratch(b,m,x+k,-.5911-j*.00018,z+slope*k/dx,w*dx,h,slope*w,-1,n=25)
    for j in range(19):
        t=rng.random()
        mx=x+dx*t
        mz=z+slope*t+rng.uniform(-.017,.015)
        scratch(b,rng.choice(('undercoat','metal','wash')),mx,-.5921-j*.00004,
                mz,rng.uniform(.003,.019),rng.uniform(.002,.008),.001,-1,n=3)


# --- Second fitting, seen from the south maintenance aisle ---
def prism_falloff(glass):
    # The shared lamp and its switch are untouched. The casing shades the
    # edges of the two prisms. Slight absorption in the older return lens.
    t=glass.node_tree
    def node(name,x,y):
        n=t.nodes.new('ShaderNode'+name)
        n.location=(x,y)
        return n
    def wire(src,dst):
        if isinstance(src,(int,float)): dst.default_value=src
        else: t.links.new(src,dst)
    def op(fn,a,b,x,y):
        m=node('Math',x,y)
        m.operation=fn
        wire(a,m.inputs[0])
        wire(b,m.inputs[1])
        return m.outputs[0]
    g=node('NewGeometry',-2190,670)
    sep=node('SeparateXYZ',-2010,670)
    wire(g.outputs['Position'],sep.inputs[0])
    u=op('SUBTRACT',sep.outputs['X'],base.PROOF[0],-1810,780)
    z=op('SUBTRACT',sep.outputs['Z'],base.PROOF[2]+.009,-1810,530)
    x=op('SUBTRACT',op('ABSOLUTE',u,0,-1610,790),.077,-1410,790)
    zz=op('MULTIPLY',op('MULTIPLY',z,z,-1410,530),1.26,-1210,530)
    rr=op('ADD',op('MULTIPLY',x,x,-1210,790),zz,-990,680)
    v=op('MULTIPLY',rr,76,-795,680)
    ripple=op('COSINE',op('MULTIPLY',x,tau/.013,-1210,1080),0,-990,1080)
    flutes=op('MULTIPLY',ripple,-.095,-795,1080)
    age=op('MULTIPLY',op('GREATER_THAN',u,0,-990,275),.09,-795,275)
    dark=op('ADD',op('ADD',v,flutes,-593,753),op('ADD',age,.082,-593,440),-388,706)
    mat=t.nodes.get('Principled BSDF')
    mat.inputs['Coat Weight'].default_value=.245
    mat.inputs['Roughness'].default_value=.259
    mat.inputs['Coat Roughness'].default_value=.218
    backing=node('BsdfGlossy',-260,230)
    backing.inputs['Color'].default_value=(.062,.097,.089,1)
    backing.inputs['Roughness'].default_value=.29
    mix=node('MixShader',336,545)
    wire(dark,mix.inputs[0])
    wire(mat.outputs[0],mix.inputs[1])
    wire(backing.outputs[0],mix.inputs[2])
    out=next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL')
    out.location=(565,534)
    wire(mix.outputs[0],out.inputs['Surface'])

def bracket_weather(b):
    # Primer chips at the mounting feet. Two old shims under the low side.
    for x,z in ((-.34,-.149),(.171,.149)):
        b.cyl('tarnish',(x,-.036,z),.010,.008,'Y',14)
        for j in range(3):
            b.cyl('alloy',(x,-.039-j*.0027,z),.0105,.0014,'Y',14)
        b.cyl('metal',(x,-.044,z),.009,.004,'Y',14)
    b.box('metal',(-.176,-.024,-.079),(.069,.008,.067),.002)
    b.box('tarnish',(-.185,-.027,-.095),(.063,.003,.039),.001)
    # Chipped visor, aluminium burnished through the finish on one side.
    for n,(x,z,w) in enumerate([(-.196,.112,.091),(-.143,.114,.042),(.071,.112,.108),(.166,.111,.034)]):
        scratch(b,'undercoat',x,-.1807-.00004*n,z,w,.006,.0006,-1,16)
        scratch(b,'dull zinc',x+.006,-.1811-.00004*n,z,w*.72,.0038,.0005,-1,12)
    for x,z,w,dz in [(-.15,.084,.059,-.002),(-.134,-.082,.05,.002),(.125,-.08,.031,-.001),
                     (.151,.034,.03,-.017),(-.178,.021,.019,-.012)]:
        scratch(b,'metal',x,-.1194,z,w,.0031,dz,-1)
    # Dust held by the flat at the foot of the lens and by the gasket.
    for sign in SIDES:
        for j in range(13):
            x=.077*sign+rng.uniform(-.052,.044)
            z=rng.uniform(-.044,-.037)
            scratch(b,'wash',x,-.13175-j*.00001,z,
                    rng.uniform(.001,.006),.0017,.0006,-1,3)
    # Old lacquer and a line deposited under the left pair of fasteners.
    for x,z in ((-.34,.149),(-.34,-.149),(.171,.149)):
        for j in range(16):
            a=rng.uniform(0,tau)
            u=x+.037*sin(a)
            v=z+.035*cos(a)
            if abs(v)>.177 or u>.19: continue
            scratch(b,rng.choice(['wash','oxblood','metal','undercoat']),u-.003,
                    .00041-.00002*j,v,rng.uniform(.004,.018),.006,.002,-1,4)
    # Grease pencil stripe across one mounting nut and onto the washer.
    scratch(b,'witness',-.365,-.0336,-.162,.017,.007,.004,-1)
    scratch(b,'witness',-.378,-.0068,-.165,.014,.006,.004,-1)
    for j in range(9):
        x=-.833+rng.uniform(-.012,.012)
        wipe(b,'wash' if j%3 else 'oxblood',x,-.0098-j*.00002,.021,
             rng.uniform(.001,.01),rng.uniform(.013,.059),-1)

def slide_wear(way,jaw,i):
    if i not in (0,2): return
    # Bands of slurry left on the rail. Wiped clear in the sliding direction.
    for x,z,w in [(1.332,-.617,.618),(1.604,-.587,1.52),(1.935,-.655,.93),
                  (2.647,-.61,.872),(1.318,-.837,.525),(2.175,-.847,.98)]:
        y=.614 if z>-.656 else .588
        for j in range(9):
            u=x+w*rng.uniform(-.034,.85)
            length=rng.uniform(.012,min(.41,x+w-u))
            scratch(way,rng.choice(('grime','metal','dull zinc','steel','oil')),u,
                    y+j*.00006,z+rng.uniform(-.009,.013),length,rng.uniform(.001,.006),rng.uniform(-.002,.002))
    for x in (1.32,1.45,1.897,2.61,2.755):
        for j in range(8):
            wipe(way,'grime' if j%2 else 'wash',x+rng.uniform(-.019,.019),
                .5881+j*.000045,-.744,rng.uniform(.002,.017),rng.uniform(.023,.105))
    # Paint transfer in the keyed socket, oil in the plant-side recess.
    for x,z,dx,dz in [(.423,-.247,-.039,-.038),(.438,-.467,.01,-.029)]:
        scratch(jaw,'witness',x,.2198 if x<.43 else .462,z,dx,.008,dz)
    for j in range(28):
        a=rng.uniform(.08,3.)
        r=rng.uniform(.147,.169)
        x=.446-r*cos(a)
        z=-.223-r*sin(a)
        if x>.568 or z<-.395 or x<.302: continue
        scratch(jaw,rng.choice(['wash','oil','metal','undercoat']),x,.1956+.00001*j,z,
                rng.uniform(.002,.017),rng.uniform(.003,.009),-.004)
    # Short strokes deposited by a spanner at the pressure unions.
    for x in (.83,.97):
        for j in range(6):
            wipe(jaw,'wash' if j%2 else 'oil',x+rng.uniform(-.029,.029),.7688+j*.00004,
                 -.616,rng.uniform(.004,.019),rng.uniform(.016,.066))
        jaw.cyl('oil',(x,.769,-.575),.063,.003,'Y',22)
    # The staggered fringe of the two witness marks was put on by hand.
    for j in range(4):
        scratch(jaw,'paper',.517+.004*j,.448+j*.0001,-.62,.004,.013,.011)


def tail_kick(b,top,fall,frame,amplitude):
    # Lateral whip attenuates to zero at both terminations. Keep the strain
    # relief and all the rings on the same deformation as the cable.
    for o in b.finish():
        o.shape_key_add(name='Rest')
        k=o.shape_key_add(name='Flex',from_mix=False)
        k.slider_min=-1.5
        k.slider_max=1.5
        for v in k.data:
            a=ease((top-v.co.z)/fall)*amplitude
            v.co.x+=a
            v.co.y+=a*.42
            v.co.z+=a*.13
        o.data.shape_keys.name=PREFIX+b.name
        for f in range(frame-2,frame+48):
            def impulse(dt):
                return math.sin(.782*dt)*math.exp(-.105*dt) if dt>0 else 0.
            t=f-frame
            k.value=impulse(t)+.4*impulse(t-8)+.73*impulse(t-14)
            if t>=46:k.value=0
            key(k,f,'value')
        cue(o.data.shape_keys)

def bead(b,p,q,r=.006,steps=11,m='weld'):
    # Low fillets seated into the actual corner. Vary the root and stop short
    # at the two ends, where discolouration outlasts the welding rod.
    path=[Vector(p).lerp(Vector(q),j/steps) for j in range(steps+1)]
    radii=[r*(rng.uniform(.87,1.18) if j not in (0,steps) else .54) for j in range(steps+1)]
    b.tube(m,path,radii,6)

def fitted_work(b,i,x,floor):
    # Front cap to the gussets. Heel scuffs and streaks at the accessible
    # edges only; the inboard panels are largely untouched.
    near=i in (0,2)
    for side in SIDES:
        u=x+.43*side
        a=u-.135
        if near:
            bead(b,(a,.506,-1.632),(a+.265,.506,-1.632),.011,14)
            bead(b,(u-.126,.507,-2.187),(u-.126,.507,-1.683),.007,11)
            bead(b,(u+.126,.507,-2.183),(u+.126,.507,-1.692),.006,10)
            bead(b,(a,.504,-2.271),(a+.261,.504,-2.271),.007,14)
            for j in range(7):
                d=rng.uniform(-.105,.091)
                wipe(b,'old seam',u+d,.5021+j*.00004,-2.26,rng.uniform(.011,.031),
                     rng.uniform(.07,.397))
            for j in range(2):
                for z in (-1.746,-2.121):
                    v=u-.076+.152*j
                    if j==1 and z<-2: continue
                    for n in range(8):
                        v1=v+rng.uniform(-.022,.023)
                        wipe(b,rng.choice(('deposit','wash','oxblood','old seam')),v1,
                            .5627+.00006*n,z-.024,rng.uniform(.003,.015),
                            rng.uniform(.018,.149 if z>-2 else .042))
            for dz in (-.178,-.064,.064,.178):
                d=.088 if dz<0 else -.088
                wipe(b,'wash',u+d,.5335,floor+5.33+dz-.022,.023,.064 if dz>-.1 else .024)
        # Delamination along one rolled edge, with a few bright strikes in it.
        for n in range(4 if near else 2):
            z=-2.354-rng.random()*2.396
            v=a+.268*rng.choice((0,1))
            for j in range(9):
                w=rng.uniform(.003,.032)
                x0=v+rng.uniform(.001,.01) if v==a else v-rng.uniform(.001,.01)-w
                scratch(b,rng.choice(('steel','undercoat','wash','weld','dull zinc')),
                        x0,.50185+.00003*j,z+rng.uniform(-.048,.026),w,
                        rng.uniform(.003,.016),rng.uniform(-.011,.01),1,4)
        # A rusted shoulder on one anchor at each base. A damp, broken
        # outline at the plinth. These lie on the steel, clear of the deck.
        if side==(-1 if i%2 else 1):
            u=x+side*.667
            v=.6765
            b.cyl('undercoat',(u,v,floor+.186),.096,.008,'Z',18)
            b.cyl('oxblood',(u,v,floor+.198),.073,.016,'Z',6)
            for j in range(9):
                wipe(b,'deposit' if j%2 else 'wash',u+rng.uniform(-.06,.054),
                     .8355+j*.00004,floor+.154,rng.uniform(.007,.039),rng.uniform(.042,.12))
        for j in range(5):
            scratch(b,'deposit',x-.77+rng.random()*1.193,.83565+j*.0001,
                    floor+.041+rng.uniform(.0,.009),rng.uniform(.029,.287),.011,.002)
    # Inspection side of the I-web. The joint in the west tower is older.
    if not near: return
    u=x-.43-.026
    for v in (-.429,.429):
        bead(b,(u,v,-1.676),(u,v,-4.653),.008,22,'old seam')
    # Repaired heat mark, cold rolled doubler re-coated in red-grey primer.
    if i==2:
        v=.042
        z=-3.054
        p=[(v-.166,z-.195),(v-.141,z-.224),(v+.134,z-.218),(v+.17,z-.186),
           (v+.161,z+.219),(v-.164,z+.211)]
        b.plate('primer',p,u-.007,.017,.004,'X')
        for j,(a,d) in enumerate(zip(p,p[1:]+p[:1])):
            bead(b,(u-.007,*a),(u-.007,*d),.010,15 if j in (1,3,4,5) else 3)
        # Two dressed plug welds, one left in primer, silver rub at the edge.
        for dy,dz in ((-.078,.112),(.084,-.113)):
            b.cyl('weld',(u-.015,v+dy,z+dz),.027,.004,'X',15)
            b.cyl('metal',(u-.017,v+dy,z+dz),.022,.001,'X',14)
        for j in range(13):
            y=v+rng.uniform(-.115,.13)
            h=rng.uniform(.058,.334)
            w=rng.uniform(.002,.024)
            b.plate('old seam' if j%3 else 'wash',
                    [(y-w,z-.224),(y+w,z-.222),(y,z-.225-h),(y-.006,z-.223-h*.82)],
                    u-.00045-j*.000033,.00048,0,'X')
        for j in range(15):
            y=v+rng.uniform(-.128,.048)
            a=z+rng.choice((-.132,.09))+rng.uniform(-.028,.018)
            b.plate('metal' if j%3 else 'steel',
                [(y,a),(y+.083,a+.017),(y+.047,a+.008),(y+.005,a-.004)],
                u-.01585-j*.000045,.00035,0,'X')
    for side in SIDES:
        # Shims between cap and stops. Bluing along the lower edge.
        x0=x+.43*side
        for j in range(2):
            b.box('metal' if j else 'steel',(x0+.003*j,.609,-1.642-.008*j),
                  (.207-.016*j,.061,.008),.001)
        for j in range(16):
            n=x0+rng.uniform(-.11,.102)
            scratch(b,rng.choice(('weld','oxblood','wash')),n,.6318+j*.00003,
                  -1.649,rng.uniform(.003,.026),.006,.005)
    # Slightly worn, non-luminous pipe identifiers, different replacement age.
    for j in range(2):
        u=x+.681+j*.119
        v=.301+j*.08
        z=-3.393-.149*i+.063*j
        b.cyl('metal',(u,v,z),.042,.132,'Z',14)
        for dz in (-.042,.044):
            b.cyl('old' if not j else 'label',(u,v,z+dz),.0428,.021,'Z',14)
        for dz in (-.075,.075): b.cyl('steel',(u,v,z+dz),.048,.017,'Z',14)
    if i==2: grease_set(b,x,floor)

def grease_set(b,x,floor):
    # The hand pump stays clipped to the valve seat, below the hose travel.
    u=x-.118
    v=.66
    z=floor+1.587
    b.box('cast',(u,.549,z),(.205,.102,.46),.006)
    b.cyl('steel',(u,v,z),.063,.48,'Z',20,.003)
    b.cyl('old',(u,v,z+.024),.0636,.216,'Z',20)
    b.cyl('metal',(u,v,z-.245),.07,.039,'Z',20,.003)
    b.cyl('cast',(u,v,z+.268),.082,.094,'Z',16,.005)
    b.cyl('steel',(u,v,z-.291),.018,.065,'Z',12)
    b.bar('metal',(u-.068,v,z-.324),(u+.068,v,z-.324),.032,.031,.003)
    for dz in (-.159,.166):
        b.cyl('cast',(u,v,z+dz),.073,.036,'Z',20)
        b.box('metal',(u,.597,z+dz),(.086,.071,.041),.003)
    b.bar('steel',(u-.05,v,z+.281),(u-.109,v,z+.231),.043,.031,.002)
    b.bar('steel',(u-.109,v,z+.231),(u-.143,v,z-.173),.029,.041,.003)
    b.bar('rubber',(u-.143,v,z-.173),(u-.13,v,z+.002),.044,.047,.004)
    b.cyl('bronze',(u,v,z+.322),.038,.049,'Z',6,.002)
    b.tube('new',curve([(u,v,z+.334),(u-.009,v,z+.427),(u-.109,v,z+.508),
                     (u-.24,v,z+.454),(u-.258,v,z+.213),(u-.245,v,z+.071)],4),.016)
    b.cyl('steel',(u-.244,v,z+.046),.029,.079,'Z',12)
    b.box('web',(u-.241,.589,z+.048),(.071,.187,.043),.002)


def loose_binding(parent,y):
    # Frayed linen end, sticky along one edge, kicked as the ledge stops.
    hinge=obj('Tape curl',parent=parent,pos=(.201,y-.03,1.188))
    b=Batch('Adhesive',hinge)
    centers=[(0,0,0),(.003,-.005,-.016),(.006,-.004,-.035),
          (.017,-.01,-.061),(.024,-.014,-.095),(.027,-.024,-.112),
          (.024,-.032,-.124),(.018,-.039,-.126)]
    # A curl across the width as well as the length, a torn edge, three
    # open threads. Both faces and the returning edges are present.
    v=[];f=[]
    slots=7
    spine=curve(centers,3)
    for j,p in enumerate(spine):
        t=j/(len(spine)-1)
        for i in range(slots):
            a=i/(slots-1)
            split=[0,-.004,-.001,.002,.005,.015,.017][i]
            edge=.044*a+.002*sin(1.97*j+i)*t
            lift=.012*t*a+.006*(sin(pi*a))*sin(pi*t)
            q=p+Vector((edge,lift,split*t**6))
            v.extend([q-Vector((0,.0008,0)),q+Vector((0,.0008,0))])
            k=2*(j*slots+i)
            if j and i:
                h=k-2*slots
                f.extend([(k,k-2,h-2,h),(k+1,h+1,h-1,k-1)])
            if j and i in (0,slots-1):
                h=k-2*slots
                f.append((k,h,h+1,k+1) if i==0 else (k,k+1,h+1,h))
            if i and j in (0,len(spine)-1):
                f.append((k,k+1,k-1,k-2) if j==0 else (k,k-2,k-1,k+1))
    b.add('fabric',v,f,0,len(f))
    for i in range(3):
        a=v[-2*(slots-i-1)]
        b.tube('wrap',[a,a+Vector((-.002,-.003,-.007)),a+Vector((-.003*i,-.006,-.012-.005*i))],.0013,5)
    b.finish()
    for frame in range(0,95):
        def tail(t):
            return 0 if t<=0 else sin(t*.59)*math.exp(-.143*t)
        hinge.rotation_euler.y=.065+.029*sin(frame*.427)+.023*sin(frame*.105)-.34*tail(frame-16)+.61*tail(frame-50)
        hinge.rotation_euler.x=-.072+.046*sin(frame*.32)+.31*tail(frame-53)
        key(hinge,frame,'rotation_euler')
    cue(hinge,'S2')

def worn_guard(b,path):
    # Broken lacquer on the front half of the rail, concentrated at the
    # step-off rather than evenly along the tube.
    for x0,span in [(-.964,.211),(-.416,.534),(.284,.169)]:
        for j in range(28):
            x=x0+rng.random()*span
            a=rng.uniform(-.87,1.33)
            w=rng.uniform(.031,.24)
            r=.03222+j*.000017
            length=rng.uniform(.014,.121)
            pts=[]
            for t in range(7):
                u=t/6
                for sign in SIDES:
                    v=a+sign*w*(.03+sin(pi*u)**.6*rng.uniform(.58,1.08))+.05*u
                    xx=x+u*length
                    # Register the chip with the centreline through the dip.
                    k=next(k for k in range(3,39) if path[k][0]>=xx)
                    c,d=Vector(path[k-1]),Vector(path[k])
                    mid=c.lerp(d,(xx-c.x)/(d.x-c.x))
                    pts.append((xx,mid.y-r*cos(v),mid.z+r*sin(v)))
            b.add(rng.choice(['tarnish','wash','metal','undercoat','dull zinc']),pts,
                [(k,k+2,k+3,k+1) for k in range(0,12,2)])
    # Fine steel saddle at the splice. Dull binding curling underneath.
    for j,(x,w,m) in enumerate([(.172,.009,'steel'),(.187,.023,'fabric'),
                   (.219,.036,'fabric'),(.249,.014,'wrap'),(.264,.009,'ink')]):
        b.cyl(m,(x,-.51,1.193),.0338+j*.0002,w,'X',16)
    # Short irregular losses curving over the impact zone and four long
    # boot strikes lower down. Follow the bowed rail instead of a cylinder.
    local=random.Random(SEED+43)
    for j in range(89):
        n=local.choice((39,42,43,44,51,53,54,54,54,55,56,57))
        p=Vector(path[n])
        d=Vector(path[n+1])-p
        side=Vector((0,-1,0))
        face=side.cross(d).normalized()
        side=d.cross(face).normalized()
        a=local.uniform(-1.25,.67)
        da=local.uniform(-.47,.44)
        w=local.uniform(.019,.22)
        t0=local.uniform(.0,.82)
        dt=local.uniform(.12,1.-t0)
        vv=[]
        for k in range(6):
            for e in SIDES:
                h=a+da*k/5+e*w*(.025+sin(pi*k/5)**.5*local.uniform(.25,1.21))
                vv.append(p+d*(t0+dt*k/5)+(.03211+j*.000004)*(cos(h)*side+sin(h)*face))
        b.add(local.choice(('wash','metal','undercoat','old seam','steel','tarnish')),vv,
              [(k,k+1,k+3,k+2) for k in range(0,10,2)])
    # Rust below the foot, worn lip on its little steel flange.
    for x,z,w in [(.97,.266,.009),(.985,.257,.008),(.993,.26,.004)]:
        wipe(b,'oxblood',x,-.558,z,w,.041,-1)
    for j in range(5):
        scratch(b,'steel',.932+j*.015,-.5814-j*.00001,.18,
                local.uniform(.016,.047),.004,.001,-1,4)

def ledge_use(b):
    # Wedges, clips and pinch marks where the finger end meets its stops.
    for x in (-1.175,-.297,.97):
        for j in range(7):
            stain=rng.choice(['undercoat','wash','metal'])
            u=x+rng.uniform(-.022,.024)
            width=rng.uniform(.002,.009)
            height=rng.uniform(.019,.131)
            if j not in (2,4):
                wipe(b,stain,u,-.59041-j*.00003,.076,width,height,-1)
    for x0,z,w in [(-1.297,.079,.16),(-.605,-.101,.46),(.611,.115,.31),(1.014,-.076,.243)]:
        for j in range(19):
            x=x0+rng.random()*w
            dz=rng.uniform(-.013,.015)
            scratch(b,rng.choice(('metal','oxblood','tarnish','steel','ink')),x,
                    -.5914-j*.00005,z+dz,rng.uniform(.003,.039),rng.uniform(.003,.009),.004,-1)
    # The tyre marks on the stop pads do not sit quite centrally.
    for y in (-.425,0,.425):
        for j in range(6):
            u=y+rng.uniform(-.073,.016)
            z=rng.uniform(-.039,-.004)
            b.plate('grime' if j%2 else 'old seam',[(u,z),(u+.047,z+.003),
                (u+.075,z+.008),(u+.009,z+.004)],1.38473+j*.00005,.00032,axis='X')
    # Exposed upper corners have lost the paint at the first knuckle.
    for j in range(29):
        u=rng.uniform(-.529,.427)
        z=.104+rng.uniform(-.03,.009)
        b.plate('steel' if j%5 else 'metal',[(u,z),(u+.017,z-.003),
            (u+.084,z+.006),(u+.033,z+.008)],1.37175+j*.00003,.00026,axis='X')
    # Cart stops held by replaceable paired studs, bare steel peeking
    # through the long end plate beneath the hit.
    for v in (-.522,.514):
        for z in (-.083,.081):
            a=1.374 if z>0 else 1.364
            b.cyl('metal',(a,v,z),.022,.005,'X',14)
            b.cyl('steel',(a+.007,v,z),.016,.012,'X',6,.001)
    for x in (-.931,-.747,.005,.608):
        b.box('metal',(x,-.555,.156),(.048,.065,.009),.001)
        b.cyl('steel',(x,-.555,.169),.014,.015,'Z',6)
    for j in range(23):
        x=rng.uniform(-.98,.91)
        scratch(b,'metal' if j%3 else 'wash',x,-.5348-j*.00004,
                rng.uniform(.164,.254),rng.uniform(.012,.119),.006,.008,-1)


def seat_finish(b,i):
    # Bronze shell keeper screws sit outboard of the polished contact path.
    # Depth stays within the service envelope of the clevis.
    for a in (-.476,1.158):
        u=.204*sin(a)
        z=-.204*cos(a)
        b.cyl('oil',(u,.2054,z),.011,.0016,'Y',16)
        b.cyl('metal',(u,.2064,z),.009,.0013,'Y',14)
        b.cyl('cast',(u,.2073,z),.0047,.0007,'Y',6)
    # Grease pressed around the centre bush and flecks from the grease gun.
    local=random.Random(SEED+432+i)
    for j in range(24):
        a=local.uniform(.13,2.89)
        r=local.uniform(.142,.15)
        u=.446-r*cos(a)
        z=-.223-r*sin(a)
        if u>.558 or z<-.382: continue
        w=local.uniform(.012,.076)
        pts=[]
        for k in range(6):
            phi=a+k*.012
            rad=r+local.uniform(-.0012,.0009)
            pts.append((.446-rad*cos(phi),z+r*(sin(a)-sin(phi))))
        for k in range(5,-1,-1):
            phi=a+k*.012
            rad=r+.001+local.uniform(.032,.19)*w*sin(k*pi/5)
            pts.append((.446-rad*cos(phi),-.223-rad*sin(phi)))
        mark(b,'oil' if j%3 else 'metal',pts,.196+j*.000012)
    for j in range(33):
        phi=local.uniform(0,tau)
        r=local.uniform(.029,.062)
        x=.188+r*sin(phi)
        z=-.289+r*cos(phi)
        scratch(b,local.choice(['oil','deposit','oxblood']),x,.1966+j*.000012,z,
                local.uniform(.002,.011),local.uniform(.002,.007),-.002,1,4)
    # The paint on the front slide is newer than its end stop. One repaired
    # shim has left two short parallel tool lines leading back from the edge.
    for j in range(6):
        x=.59+local.uniform(-.03,.12)
        z=-.691+local.uniform(-.015,.018)
        scratch(b,'steel' if j%3 else 'metal',x,.40645+j*.00004,z,.176,.003,.008)
