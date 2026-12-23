"""Mobile Launcher 1 • the rim and fixed equipment in the E-8 field of view.

The steel box through the tail carriers already lives under b.ML. The parts
below use its local mill edges, shafts and castings as their mounting faces.
All hydraulic and weather timing is on the shot clock. No live simulation.
"""
import bpy, random
import numpy as np
from math import sin, cos, radians, pi, tau
from mathutils import Vector, Matrix
import shared as s, base as b
import sim, region_deck_skin as surface

SEED = 391506
N_ANCHORS, N_MASTS = 4, len(b.TAIL_AZ)
N_CLIPS, N_CAPS, N_CROWN_STUDS, N_LINES = 8, 6, 12, 4   # per TSM
N_GUTTER_PIECES = 7
LINE_SWAY = (4.1,5.6)                               # degrees for sim.hang
STUD_X = (7.08,7.45,7.83,8.2,8.59,8.96,9.31)
RENEWED = ((7.45,-1),(8.59,1),(8.96,-1),(7.83,1))
RUBBED = (0,3,4,6,10)
DARK_SEAMS = {0,2,3,5,6}
REPAIRS = {1,2,5}
MAIN = 'Pad.M.'
FWD=Vector((1,0,0))
SIDE=Vector((0,1,0))
UP=Vector((0,0,1))
SIGNS=(-1,1)
H=b.LINER
Z=b.DECK_Z

def child(par,name):
    full=MAIN+name
    return next(o for o in par.children if o.name==full or o.name.startswith(full+'.'))

def source(name):
    return bpy.data.materials[MAIN+name]

def colours(k):
    global STEEL,BOLT,WEB,CAST,PLATE,OIL,FLEX,BUFF,RUST,EDGE,HEAT,SEAL,FRESH,RUBBER
    STEEL=source('Zinc')
    BOLT=source('Turned steel')
    WEB=source('Steel web')
    CAST=source('Casting')
    PLATE=source('Throat')
    OIL=k.mat('Bearing grease','423525',.45,.22,noise=75,bump=.00016)
    FLEX=k.mat('Woven sheathing','28292B',.12,.56,noise=115,bump=.00037)
    RUBBER=surface.sheath(FLEX)
    BUFF=k.mat('Brushed flats','878883',.79,.32,noise=46,bump=.00016)
    RUST=k.mat('Oxide bleed','70452F',.33,.63,noise=58,bump=.00076)
    EDGE=k.mat('ETP zinc','8C8071',.57,.45,noise=45,bump=.00029)
    HEAT=k.mat('Refractory cover','9B978B',.48,.51,noise=17,bump=.00082)
    SEAL=k.mat('Burnt gasket','322D2B',.21,.64,noise=25,bump=.00034)
    FRESH=k.mat('New nut','BFC4C2',.71,.277,noise=72,bump=.00009)

def chamfer(ob,width,limit=.06):
    """Roll the long edges only. Bolt-sized forms below the threshold keep
    their machined flats, a modelling economy where a pixel spans 4-6 mm."""
    mesh=ob.data
    av=mesh.attributes.get('bevel_weight_edge')
    if not av:
        av=mesh.attributes.new('bevel_weight_edge','FLOAT','EDGE')
        edge=np.empty(len(mesh.edges)*2,'i')
        pos=np.empty(len(mesh.vertices)*3,'f')
        mesh.edges.foreach_get('vertices',edge)
        mesh.vertices.foreach_get('co',pos)
        loc=pos.reshape(-1,3)[edge]
        v=loc[::2]-loc[1::2]
        amp=np.clip((np.sum(v*v,axis=1)**.5-limit)*26,0,1)
        av.data.foreach_set('value',amp.ravel())
    bevel=ob.modifiers.new('DECK_Edge light','BEVEL')
    bevel.width=width
    bevel.segments=1
    bevel.harden_normals=True
    bevel.limit_method='WEIGHT'
    bevel.use_clamp_overlap=True

class Work:
    """Batched sections, fasteners and round stock in one attachment space."""
    def __init__(self,parent,name):
        self.parent,self.name=parent,'DECK_'+name
        self.verts,self.faces,self.index,self.mats,self.smooth=[],[],[],[],[]
    def part(self,verts,faces,mat,smooth=0):
        if mat not in self.mats:self.mats.append(mat)
        off=len(self.verts)
        self.verts.extend(verts)
        for j,face in enumerate(faces):
            self.faces.append(tuple(off+i for i in face))
            self.index.append(self.mats.index(mat))
            self.smooth.append(j<smooth)
    def finish(self,r=.0):
        # Identical local stock. The world orientation and parent are
        # different at each installation, while the topology is common.
        if self.name.startswith(('DECK_Scupper_','DECK_Post_seats_')):
            existing=COL.objects.get(self.name[:-1]+'0')
            if existing is not None:
                ob=bpy.data.objects.new(self.name,existing.data)
                COL.objects.link(ob)
                ob.parent=self.parent
                return ob
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts,[],self.faces)
        for m in self.mats:mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index',self.index)
        mesh.polygons.foreach_set('use_smooth',self.smooth)
        mesh.update()
        ob=bpy.data.objects.new(self.name,mesh)
        COL.objects.link(ob)
        ob.parent=self.parent
        if r and not self.name.startswith(('DECK_Deluge','DECK_Scupper')):
            chamfer(ob,r,.086)
        return ob
    def prism(self,ring,d,m,smooth=False):
        # Input faces oriented toward offset vector d.
        n=len(ring)
        vs=ring+[v+d for v in ring]
        fs=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        self.part(vs,fs+[tuple(reversed(range(n))),tuple(range(n,n*2))],m,n if smooth else 0)
    def box(self,p,d,m,rot=None):
        x,y,z=(Vector(p) for p in ((d[0]/2,0,0),(0,d[1]/2,0),(0,0,d[2]/2)))
        if rot is not None:x,y,z=rot@x,rot@y,rot@z
        a=Vector(p)-z
        self.prism([a-x-y,a+x-y,a+x+y,a-x+y],2*z,m)
    def cyl(self,a,q,r,m,n=12,spin=0):
        a=Vector(a)
        d=Vector(q)-a
        v=d.normalized()
        x=v.cross(UP if abs(v.z)<.95 else SIDE).normalized()
        y=v.cross(x)
        ring=[a+r*(cos(tau*j/n+spin)*x+sin(tau*j/n+spin)*y) for j in range(n)]
        self.prism(ring,d,m,n>=10)
    def stud(self,p,v,r,m=None,turn=0):
        p,v=Vector(p),Vector(v)*r
        self.cyl(p-.1*v,p+.19*v,1.32*r,WEB,10)
        self.cyl(p+.17*v,p+.86*v,r,m or BUFF,6,turn)
    def plate(self,xz,y,w,m):
        ring=[Vector((x,y-.5*w,z)) for x,z in xz]
        if sum(p.x*q.z-p.z*q.x for p,q in zip(ring,ring[1:]+ring[:1]))>0:ring.reverse()
        self.prism(ring,SIDE*w,m)

def rot(a,axis='Z'):
    return Matrix.Rotation(a,3,axis)

def line(k,par,name,pts,r,m,closed=False):
    return k.tube(name,pts,r,m,par,cyclic=closed,res=1)

def louver(w,x,z,width,j,num,upper):
    """Formed rain baffle with a turned-under drip edge. A fold along the
    outer edge has the small swell of a seam, not the cut end of a slab."""
    bend=random.Random(SEED+81*num+2*j+int(upper))
    section=[(-.039,.016),(-.032,.025),(.032,-.010),(.04,-.014),
             (.042,-.021),(.036,-.026),(.022,-.023),(.023,-.019),
             (.031,-.017),(-.032,.014)]
    n=len(section)
    verts,faces=[],[]
    stations=(-1.,-.68,-.29,.055,.38,.76,1.)
    dent=-.012 if (num==1 and j==3) else 0.
    if upper and num==1 and j==1:dent=.008
    span=bend.uniform(-.005,.005)
    for i,u in enumerate(stations):
        dip=bend.uniform(-.001,.001)+span*(1.-u*u)+(dent if i==2 else 0.)
        for a,(xx,zz) in enumerate(section):
            k=i*n+a
            h=i*n+(a+1)%n
            verts.append((x+xx,width*u*.5,z+zz+dip*(xx+.041)/.08))
            if i:faces.append((k-n,h-n,h,k))
    faces.extend([tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))])
    w.part(verts,faces,EDGE if (upper and num==1 and j==1) else HEAT)

def mast_top(k,par,num):
    """Crown pressure relief and turned cap keepers on the fixed cheek."""
    crown=child(par,'Mast hood')
    w=Work(crown,'Crown_'+str(num))
    # Relief slots from beneath the rolled crown into the lattice.
    w.box((.783,0,-.461),(.046,1.155,.409),WEB)
    for j in range(5):
        louver(w,.813,-.345-.068*j,1.132,j,num,True)
    for y in (-.555,.049,.555):
        w.box((.834,y,-.47),(.045,.04,.37),CAST)
    w.box((.832,0,-.305),(.042,1.201,.039),BUFF)
    # Separate fasteners and a seal on either side of the rotating visor.
    for t in SIGNS:
        for j in range(N_CROWN_STUDS//2):
            a=radians(-21+j*20.6)
            p=(.749*sin(a),t*.634,.749*cos(a))
            w.stud(p,t*SIDE,.021,EDGE,RNG.random())
        for r,a,h,m,n in ((.189,.634,.014,SEAL,32),(.165,.645,.024,HEAT,32),
                           (.104,.681,.013,OIL,24),(.039,.717,.018,BUFF,8)):
            w.cyl((0,t*a,0),(0,t*(a+h),0),r,m,n)
        for j in range(4):
            a=tau*(j+.08)/4
            w.cyl((.144*cos(a),.667*t,.144*sin(a)),(.144*cos(a),.68*t,.144*sin(a)),.0155,BOLT,6)
        path=[(.802*sin(radians(a)),.637*t,.802*cos(radians(a))) for a in range(-38,91,4)]
        line(k,crown,'Crown crimp',path,.011,HEAT)
    w.finish(.002)
    path=[(.830+RNG.uniform(-.003,.003),j/30.,-.297+RNG.uniform(-.005,.005)) for j in range(-18,19)]
    line(k,crown,'Crushed seal',path,.011,SEAL)

def feet(k,par,num):
    w=Work(par,'TSM_plinth_'+str(num))
    foot=child(par,'Mast footing')
    h=Work(foot,'Vent_cover_'+str(num))
    # The cabinet has a small cant. Use its own axes, not mast axes.
    h.box((.635,0,.008),(.035,.89,1.055),WEB)
    h.box((.662,0,.015),(.028,.853,1.012),HEAT)
    h.box((.685,0,.188),(.028,.625,.439),SEAL)
    for j in range(6):
        louver(h,.709,.361-j*.067,.609,j,num,False)
    for t in SIGNS:
        h.box((.707,t*.317,.187),(.066,.028,.435),EDGE)
        for j in range(3):
            h.stud((.674,.386*t,.471-.456*j),FWD,.021,BUFF,RNG.random())
        for j in range(N_CAPS//2):
            x=-.087+j*.226
            p=Vector((x,t*.571,.47-x*.092))
            v=SIDE*t
            h.cyl(p,p+v*.015,.064,WEB,16)
            h.cyl(p+v*.012,p+v*.044,.051,STEEL,8,.21*j)
            h.cyl(p+v*.042,p+v*.048,.023,OIL,6)
        for j in range(N_CLIPS//2):
            # Saddle plates at the lattice joints, clear of the X bracing.
            u=1 if j%2==0 else -1
            x=.296-.074*j+u*(.665-.022*j)
            y=t*(.64-.017*j)
            z=1.54+.774*j
            w.plate([(x-u*.21,z-.042),(x+u*.053,z-.052),(x+u*.053,z+.189),
                     (x-u*.067,z+.189),(x-u*.212,z+.046)],y,.018,CAST)
            w.stud((x-u*.144,y+.009*t,z+.02),t*SIDE,.023,BOLT,.16*j)
        # Feet and oxide squeezed out past the shims.
        for x in (.245,.988):
            w.box((x,t*.72,.097),(.273,.201,.195),WEB)
            w.box((x,t*.711,.196),(.261,.201,.035),CAST)
            w.stud((x,t*.719,.213),UP,.057,STEEL,RNG.random())
        w.box((.595,.629*t,.010),(1.051,.047,.022),RUST)
    h.finish(.003)
    w.finish(.004)

def post_collars(par,num):
    """Machined shoulders of the lattice pins, washers under the old
    hexagons. The pin length and bolt pattern belong to the ML assembly."""
    w=Work(par,'Post_seats_'+str(num))
    for t in SIGNS:
        v=t*SIDE
        for j in range(N_CLIPS//2):
            for hand in SIGNS:
                x=.296-.074*j+hand*(.665-.022*j)
                z=1.54+.774*j
                p=Vector((x,t*(.646-.017*j),z))
                # Return from the sheared edge to the zinc keeper ring.
                n=20
                angles=[tau*l/n for l in range(n)]
                rim=[FWD*cos(a)-t*UP*sin(a) for a in angles]
                for a,r,h,d,l in ((-.004,.0906,.004,.084,CAST),
                    (.004,.084,.004,.057,CAST),(.004,.057,.009,.055,BUFF),
                    (.009,.055,.009,.035,EDGE)):
                    points=[p+v*a+y*r for y in rim]+[p+v*h+y*d for y in rim]
                    w.part(points,[(k,(k+1)%n,n+(k+1)%n,n+k) for k in range(n)],l,
                           n if h!=a else 0)
                # Bolt ends show a shallow, dark drive socket.
                a=.27+j*1.563+t*.71
                w.cyl(p+.026*v,p+.033*v,.023,BUFF,12)
                w.cyl(p+.033*v,p+.034*v,.0125,OIL,6,a)
    w.finish()

def hoses(k,par,num):
    """Slack service loops held by ferrules at both ends."""
    w=Work(par,'Hose_terminals_'+str(num))
    for t in SIGNS:
        for j in range(N_LINES//2):
            r=(.021,.015)[j]
            y=t*(.699+j*.059)
            first=Vector((-.14,y,1.947+.095*j))
            last=Vector((.829-j*.053,y,1.984+.079*j))
            seq=4*num+2*(t==1)+j
            sh=RUBBER if seq in RUBBED else FLEX
            ob=sim.hang('DECK_Flex_%02d'%seq,first,last,radius=r,sag=.14+j*.122+.03*RNG.random(),
                        material=sh,collection=COL,seed=SEED+seq,
                        sway_deg=LINE_SWAY[j],frames_per_swing=b.RATE*(.094+.007*num))
            ob.parent=par
            if ob.animation_data: ob.animation_data.action.name='DECK_Lead vibration '+str(seq)
            # Run the ferrules a short way along the neutral catenary,
            # with clearance for the hose to flex inside their crimp lips.
            sp=ob.data.splines[0].points
            for p,start,end in ((first,0,1),(last,-1,-2)):
                d=ob.matrix_basis.to_3x3()@(sp[end].co.xyz-sp[start].co.xyz)
                v=d.normalized()*r
                w.cyl(p+1.1*v,p+2.65*v,1.51*r,CAST,10)
                w.cyl(p+2.64*v,p+4.26*v,1.246*r,EDGE,12)
                w.cyl(p+3.91*v,p+4.12*v,1.325*r,BUFF,12)
                q=p.copy()
                q.y=t*.495
                w.cyl(q,p+t*.026*SIDE,1.57*r,EDGE,8)
                w.cyl(p-t*.071*SIDE,p+t*.026*SIDE,2.13*r,BUFF,6,RNG.random())
            # The terminal bodies bridge the structural posts and the connection.
            if j==0:
                w.box((-.147,.585*t,1.986),(.52,.107,.166),WEB)
                w.box((.824,.585*t,1.986),(.174,.107,.166),WEB)
    w.finish(.002)

def hinge(k,par,i):
    """Deep back ribs, hinge seal and greased bearing faces."""
    w=Work(par,'Anchor_'+str(i))
    for t in SIGNS:
        w.plate([(9.479,.286),(9.479,.406),(8.713,1.423),(8.679,.306)],t*.417,.115,CAST)
        w.plate([(9.49,.347),(9.49,.442),(8.721,1.491),(8.721,1.39)],t*.417,.19,WEB)
        w.box((9.113,t*.417,.318),(.749,.273,.059),PLATE)
        w.cyl((6.565,.480*t,2.05),(6.565,.489*t,2.05),.19,OIL,36)
        w.cyl((7.22,.717*t,2.43),(7.22,.738*t,2.43),.113,OIL,24)
        # Slotted retainers along the lower plate.
        for x in (7.42,8.649,9.19):
            w.box((x,t*.879,.091),(.136,.065,.134),CAST)
            p=Vector((x,.911*t,.075))
            w.cyl(p-.001*t*SIDE,p+.007*t*SIDE,.037,WEB,12)
            w.cyl(p+.007*t*SIDE,p+.021*t*SIDE,.028,EDGE,8,.42*x)
            w.box(p+.021*t*SIDE,(.033,.0016,.007),OIL,rot(.161*x-i,'Y'))
        w.box((8.35,t*.86,.008),(2.30,.071,.017),RUST)
    # Drawn cap over an oilway on the broad back face.
    w.cyl((8.746,0,.939),(8.786,0,.939),.195,WEB,32)
    w.cyl((8.781,0,.939),(8.803,0,.939),.159,BUFF,24)
    w.cyl((8.801,0,.939),(8.858,0,.939),.111,CAST,8,.3)
    w.finish(.004)

def well(k,par,i):
    # Along one edge in Anchor axes. X is outboard, +/- Y along the lip.
    w=Work(par,'Refractory_'+str(i))
    outer=H+.15
    for j,t in enumerate(SIGNS):
        idx=2*i+j
        finish=EDGE if idx in DARK_SEAMS else CAST
        lo,hi=(1.012,H-.20)
        w.box((outer+.084,t*(lo+hi)/2,.016),(.174,hi-lo,.032),PLATE)
        w.box((outer+.01,t*(lo+hi)/2,.049),(.022,hi-lo,.054),finish)
        # Replaceable cover. Keyed slots and the long weld lie outside the opening.
        for v in (lo+.128,hi-.154):
            w.stud((outer+.097,t*v,.032),UP,.032,BUFF,RNG.random())
        a=RNG.uniform(3.1,5.1)
        w.box((outer+.09,t*a,.043),(.186,.046,.023),finish)
        if idx in REPAIRS:
            path=[(outer+.092+.091*cos(tau*u/16),t*a+.109*sin(tau*u/16)+RNG.uniform(-.006,.006),.032) for u in range(16)]
            line(k,par,'Lap repair',path,.012,SEAL,True)
    # A bent pad over the joint at each outside corner.
    plan=[(.147,-.195),(.354,-.195),(.473,-.072),(.473,.38),(.378,.47),
          (-.068,.47),(-.193,.345),(-.193,.15),(.147,.15)]
    w.prism([Vector((H+x,H+y,-.001)) for x,y in plan],.020*UP,HEAT)
    w.box((H+.091,H+.091,.095),(.165,.165,.017),CAST)
    # Heel under the low diagonal fastening; its feet key into this pad.
    w.box((H+.181,H+.181,.048),(.194,.197,.06),CAST)
    for x,y in ((.32,-.07),(.367,.356),(-.071,.312)):
        w.stud((H+x,H+y,.019),UP,.029,EDGE,RNG.random())
    w.finish(.003)
    # Segmented rain scuppers. Keep the bright central reflection clear.
    w=Work(par,'Scupper_'+str(i))
    span=23.688/N_GUTTER_PIECES
    for j in range(N_GUTTER_PIECES):
        y=(j+.5)*span-11.844
        w.box((12.001,y,.007),(.167,span-.014,.014),WEB)
        for t in SIGNS:w.box((12.001+t*.09,y,.018),(.023,span-.012,.036),PLATE)
        for u in range(10):
            w.box((12.001,y+span*(u-4.5)/10,.019),(.18,.052,.012),CAST)
    w.finish(.002)

def orifice(w,p,z):
    """Turned rolled lip, annular passage down to the existing black stop."""
    x=z.cross(UP).normalized()
    y=z.cross(x)
    count=12
    profile=[(.0655,-.063,CAST),(.0655,-.033,CAST),(.071,-.027,BUFF),
             (.071,-.008,BUFF),(.064,0.,EDGE),(.051,0.,BUFF),
             (.044,-.006,SEAL),(.044,-.056,SEAL)]
    for (r,a,m),(r2,c,_) in zip(profile,profile[1:]):
        ring=[cos(tau*j/count)*x+sin(tau*j/count)*y for j in range(count)]
        vertices=[p+a*z+u*r for u in ring]+[p+c*z+u*r2 for u in ring]
        faces=[(j,(j+1)%count,(j+1)%count+count,j+count) for j in range(count)]
        w.part(vertices,faces,m,count if r==r2 else 0)

def water_elbow(w,q,out):
    """Cast shoulder from the flange into the inclined throat. A small
    offset towards the bore keeps the heel from being a straight pipe cut."""
    n=18
    # radius, height over barrel axis, setback toward the hole
    profile=((.103,-.017,0),(.108,.003,0),(.104,.028,.003),
             (.091,.049,.007),(.073,.064,.012),(.049,.076,.016),
             (.022,.081,.022))
    across=UP.cross(out)
    verts=[]
    faces=[]
    for k,(r,z,s) in enumerate(profile):
        c=q+UP*z-out*s
        for j in range(n):
            angle=tau*j/n
            verts.append(c+r*(cos(angle)*out+sin(angle)*across))
            if k:
                a,b=n*k+j,n*k+(j+1)%n
                faces.append((a-n,b-n,b,a))
    faces.append(tuple(range(len(verts)-n,len(verts))))
    w.part(verts,faces,CAST,len(faces)-1)

def recess_port(w,i,p,axis,d,zinc,stop):
    # The final two members in each group of the ML factory are a barrel
    # ending at the water datum and a black stop. Set the solid ends back
    # into the nozzle to leave an actual 44 mm radius bore at that datum.
    # Guard on the geometry, not the existence of the shared object alone.
    tip=len(zinc.vertices)-len(b.NOZZLES)*48+i*48+36
    tip_ring=[zinc.vertices[tip+j] for j in range(12)]
    origin=sum((v.co for v in tip_ring),Vector((0.,0.,0.)))/12.
    if (origin-p).length>.0002:return
    for v in tip_ring:v.co-=axis*.062
    turn=(-d).rotation_difference(-axis)
    for j in range(24):
        v=stop.vertices[i*24+j]
        v.co=p+turn@(v.co-p)-.053*axis
    orifice(w,p,axis)

def nozzles(top):
    w=Work(top,'Deluge_flats')
    zinc=b.obj(MAIN+'Deck iron.Zinc').data
    stop=b.obj(MAIN+'Deck iron.Flex').data
    for i,(x,y,z) in enumerate(b.NOZZLES):
        p=Vector((x,y,z-Z))
        d=Vector((x,y,0)).normalized()
        q=p+d*.155-UP*.092
        axis=(p-q).normalized()
        recess_port(w,i,p,axis,d,zinc,stop)
        water_elbow(w,q,d)
        d=axis
        w.cyl(q-UP*.05,q-UP*.025,.121,BUFF,8,i*.44)
        w.cyl(p-d*.092,p-d*.057,.083,CAST,12)
        for j in range(4):
            a=pi*.5*j+.51*i
            c=Vector((q.x+.131*cos(a),q.y+.131*sin(a),.05))
            w.cyl(c,c+UP*.026,.018,BUFF,6,a)
    stop.update()
    zinc.update()
    # Preserve flats on the flange bolts, but roll the turned body between them.
    for me in (zinc,b.obj(MAIN+'Deck iron.Casting').data):
        me.set_sharp_from_angle(angle=.583)
        me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    w.finish()


def soften_path(points,r=.067,n=5):
    """Roll the formed tubing between straights, preserving physical ends."""
    pts=[Vector(p) for p in points]
    path=pts[:1]
    for j,p in enumerate(pts[1:-1],1):
        q,t=pts[j-1]-p,pts[j+1]-p
        take=min(r,.45*q.length,.45*t.length)
        a,c=q.normalized()*take,t.normalized()*take
        for i in range(n+1):
            f=i/n
            path.append(p+(1-f)**2*a+f*f*c)
    return path+pts[-1:]

def reroll(o):
    sp=o.data.splines[0]
    pts=[v.co.xyz for v in sp.points]
    path=soften_path(pts)
    sp.points.add(len(path)-len(pts))
    sp.points.foreach_set('co',[c for p in path for c in (*p,1.)])
    o.data.bevel_resolution=2

def bead(k,par,title,a,c,r,mat,step=.065):
    """Short cooled weld, scalloped where the welder started and stopped."""
    start,finish=Vector(a),Vector(c)
    d=finish-start
    count=max(6,round(d.length/step))
    u=d.normalized()
    side=u.cross(UP if abs(u.z)<.97 else FWD).normalized()
    up=u.cross(side)
    jitter=lambda:RNG.uniform(-.38,.38)*r
    pts=[start+(i/count)*d+jitter()*side+jitter()*up for i in range(count+1)]
    ob=line(k,par,title,pts,r,mat)
    # On the far side the crown of an 8–12 mm weld is subpixel.
    far=par.name.endswith(('1','4'))
    back=(par.name.endswith('2') and a[1]<0) or (par.name.endswith('3') and a[1]>0)
    if (title=='Weld return' and (far or back)) or (title=='Weld toe' and far):
        ob.data.bevel_resolution=0
    sp=ob.data.splines[0]
    sp.points.foreach_set('radius',[(1.+RNG.uniform(-.14,.2))*(.61 if j in (0,count) else 1.)
                                    for j in range(count+1)])
    return ob

def shoulder(k,par,i):
    """Hand-lapped seams on the anvil and paired air lines on stand-offs."""
    w=Work(par,'Latches_'+str(i))
    for t in SIGNS:
        v=t*SIDE
        # Rolled flare nuts and their crimp sleeves.
        for j in range(2):
            x=8.336+.077*j
            r=RNG.uniform(0,.7)
            w.cyl((x,.625*t,1.653),(x,.625*t,1.683),.035,WEB,12)
            w.cyl((x,.625*t,1.682),(x,.625*t,1.724),.041,BUFF,6,r)
            w.cyl((x,.625*t,1.722),(x,.625*t,1.738),.031,EDGE,12)
            z=1.801+.077*j
            w.cyl((7.377,.462*t,z),(7.416,.475*t,z+.012),.035,WEB,8)
            w.cyl((7.411,.473*t,z+.011),(7.438,.481*t,z+.019),.032,BUFF,10)
        # Cushion strap over the pressure tubes; keep the bends free.
        w.box((7.945,.615*t,1.977),(.074,.074,.151),SEAL)
        w.box((7.945,.653*t,1.978),(.057,.016,.143),STEEL)
        w.cyl((7.945,.652*t,1.976),(7.945,.676*t,1.976),.019,BOLT,6,RNG.random())
        # Short flexible pilot hose from existing valve to the pressure box.
        rise=RNG.uniform(-.024,.024)
        path=[(7.196,.574*t,1.78),(7.196,.729*t,1.78),(7.354,.755*t,1.674),
            (7.545,.755*t,1.598+rise),(7.774,.749*t,1.57+rise),
            (8.024,.73*t,1.619),(8.116,.696*t,1.611),(8.116,.559*t,1.578)]
        line(k,par,'Pilot air',soften_path(path,.12),.0255,FLEX)
        for x,y,z in ((7.196,.612,1.78),(8.116,.596,1.594)):
            p=Vector((x,y*t,z))
            w.cyl(p-.041*v,p+.028*v,.047,BUFF,6,RNG.random())
            w.cyl(p+.027*v,p+.077*v,.037,EDGE,12)
            w.cyl(p+.060*v,p+.067*v,.040,STEEL,12)
        # Hand release. Catch, hinge knuckles, fixed keeper and keyway.
        w.box((8.315,.735*t,1.035),(.114,.045,.173),CAST)
        w.cyl((8.315,.75*t,1.038),(8.315,.798*t,1.038),.052,BUFF,16)
        w.cyl((8.315,.798*t,1.038),(8.315,.823*t,1.038),.038,WEB,8,.35)
        w.box((8.235,.777*t,1.039),(.19,.051,.039),EDGE,rot(.06*t,'Y'))
        w.box((8.136,.772*t,1.046),(.066,.064,.053),BUFF,rot(.06*t,'Y'))
        w.box((8.411,.696*t,1.037),(.066,.079,.091),STEEL)
        w.box((8.315,.823*t,1.038),(.009,.003,.042),OIL,rot(-.2,'Y'))
        for z in (.826,1.282):
            for l in (-.063,0,.063):
                w.cyl((7.703,.694*t,z+l-.023),(7.703,.694*t,z+l+.023),.034,EDGE,12)
            for dx in (-.03,.068):
                w.cyl((7.703+dx,.71*t,z),(7.703+dx,.735*t,z),.016,BUFF,6,RNG.random())
        # The access seal has squeezed out unevenly behind the door frame.
        pts=[(7.692,.684*t,1.444),(8.379,.684*t,1.444),(8.379,.684*t,.673),
             (7.692,.684*t,.673),(7.692,.684*t,1.444)]
        line(k,par,'Access seal',soften_path(pts,.04),.011,SEAL)
        # Dark bolt rings and a faint rolled thread at a few proud ends.
        for j,x in enumerate(STUD_X):
            a=Vector((x,.795*t,.291))
            w.cyl(a-UP*.003,a+UP*.006,.089,RUST if j in (2,5) else PLATE,14)
            if j not in (0,3,4): continue
            w.cyl(a+.107*UP,a+.118*UP,.047,BUFF,12)
            w.cyl(a+.132*UP,a+.138*UP,.0388,WEB,12)
            w.cyl(a+.143*UP,a+.149*UP,.0388,WEB,12)
        # Return weld on the pressure box, dark repair against the foot.
        bead(k,par,'Fillet root',(7.682,t*.647,.294),(8.75,t*.647,.294),.018,PLATE)
        bead(k,par,'Ledge bead',(8.761,t*.555,.298),(8.761,t*.227,.298),.013,EDGE)
        bead(k,par,'Sill',(8.822,t*.553,.31),(9.475,t*.553,.306),.011,EDGE)
    w.finish(.0025)

def swage(w,angle,t):
    """A pressed bead dies out into the flat plate at both ends."""
    d=rot(radians(angle),'Y')@UP
    face=t*SIDE
    u=face.cross(d)
    # Stations along the tool. The raised section is 53 mm by 12 mm.
    profile=((.325,.05),(.339,.53),(.356,.84),(.381,1.),
             (1.454,1.),(1.493,.89),(1.512,.64),(1.528,.07))
    n=10
    verts=[]
    faces=[]
    for j,(r,a) in enumerate(profile):
        center=r*d+(.665+.001*a)*face
        for l in range(n):
            ang=tau*(l+.5)/n
            verts.append(center+a*(.0265*cos(ang)*u+.015*sin(ang)*face))
            index=j*n+l
            if j:
                k=j*n+(l+1)%n
                faces.append((index-n,k-n,k,index))
    w.part(verts,faces,HEAT,len(faces))
    # Short blind heads beside the swage, with the clamping force on
    # flat metal. Preserve a narrow land before the rolled end at the lip.
    for r in (.382,1.438):
        offset=(-1 if angle>50 else 1)*t
        point=r*d+.667*face+offset*.047*u
        w.cyl(point,point+.005*face,.020,HEAT,12)
        w.cyl(point+.004*face,point+.013*face,.0155,EDGE,8,.51*angle)

def visor(k,par,i):
    """Returned edges and seal on the heat shield in moving-cover coordinates."""
    pivot=b.ML['Cover'+str(i+1)]
    w=Work(pivot,'Jaw_cover_'+str(i))
    def p(a,r,y):
        return Vector((r*sin(radians(a)),y,r*cos(radians(a))))
    for t in SIGNS:
        v=t*SIDE
        # The cheek is held at the hub by a rounded collar and two ears.
        w.cyl(.670*v,.701*v,.184,HEAT,32)
        w.cyl(.701*v,.714*v,.159,BUFF,32)
        for j in range(6):
            a=tau*j/6+.3
            q=Vector((.147*cos(a),t*.71,.147*sin(a)))
            w.cyl(q,q+.024*v,.016,STEEL,6,RNG.random())
        for a in (38.6,111.1):
            swage(w,a,t)
        # Dull lap running under top edge with the odd renewed lock nut.
        for j in range(10):
            q=p(40+8*j,1.562,t*.674)
            w.cyl(q,q+v*.009,.0135,BUFF if j!=3 else FRESH,6,j*.323)
        for a in (36,114):
            q=p(a,1.69,t*.685)
            w.cyl(q-.006*v,q+.015*v,.041,CAST,20)
            w.cyl(q+.015*v,q+.035*v,.024,BOLT,6,a*.23)
    w.finish(.0019)

def seam_runs(k,par,i):
    # Heel of the rolled plate sits outside the 13.70 m clear opening.
    for t in SIGNS:
        for u,v in ((1.16,2.99),(3.04,5.91),(5.958,H-.24)):
            a=H+.317
            bead(k,par,'Weld toe',(a,t*u,.009),(a,t*v,.01),.0125,EDGE,.041)
        bead(k,par,'Weld return',(H+.018,t*1.08,.087),(H+.018,t*(H-.24),.087),.008,PLATE,.075)
    # Short interruption at the removable corner protection.
    bead(k,par,'Corner scarf',(H+.475,H-.079,.006),(H+.475,H+.374,.006),.010,WEB)
    bead(k,par,'Corner scarf',(H+.394,H+.47,.006),(H-.060,H+.47,.006),.009,WEB)


def pin_cap(w,p,axis,r,ring,metal,turn=0):
    """Grease cover, short inspection plug and recessed Allen head."""
    p=Vector(p)
    v=Vector(axis)*r
    w.cyl(p-v*.044,p+v*.068,r,ring,24)
    w.cyl(p+v*.067,p+v*.159,r*.82,metal,16)
    w.cyl(p+v*.159,p+v*.257,r*.485,EDGE,6,turn)
    w.cyl(p+v*.257,p+v*.261,r*.278,SEAL,6,turn)

def gland(w,p,d,r,m):
    p,d=Vector(p),Vector(d).normalized()*r
    w.cyl(p-.91*d,p+.91*d,r*1.38,m,14)
    w.cyl(p-.44*d,p+.44*d,r*1.54,BUFF,6,.41)
    w.cyl(p+.77*d,p+1.02*d,r*1.43,WEB,12)
    w.cyl(p-.77*d,p-1.02*d,r*1.43,WEB,12)

def crown_iron(k,mast,num):
    crown=child(mast,'Mast hood')
    visor=b.ML['Visor'+str(num+1)]
    w=Work(crown,'Louvres_'+str(num))
    # The backs of the crown are rolled down over vent slats. Crimps
    # across the run and under the leading edge break up the sharp trim.
    for t in SIGNS:
        y=t*.531
        for z in (-.335,-.592):
            w.cyl((.838,y,z),(.868,y,z),.018,STEEL,8)
        for j in ((0,4) if num==1 else (0,2,4)):
            z=-.345-.068*j
            w.cyl((.845,.505*t,z-.016),(.845,.067*t,z-.016),.0085,EDGE,10)
        # Retainer along the curved, peened sheet edge.
        path=[(.834*sin(radians(a)),t*.58,.834*cos(radians(a))) for a in range(-41,94,3)]
        line(k,crown,'Crown return',path,.014,HEAT)
        for a in range(-31,92,23):
            d=Vector((sin(radians(a)),0,cos(radians(a))))
            p=.833*d+.581*t*SIDE
            w.cyl(p,p+.027*d,.018,BUFF,8)
        w.box((.025,t*.608,-.675),(1.145,.088,.035),CAST)
        w.box((.011,t*.65,-.669),(1.122,.017,.048),HEAT)
        for j in range(5):
            p=Vector((-.47+j*.245,t*.656,-.662))
            w.cyl(p,p+t*.017*SIDE,.0168,EDGE,8)
    w.finish(.0019)
    # Weather strip and a hollow rolled end on the moving panel.
    w=Work(visor,'Retainer_'+str(num))
    for a in (-44.4,29.6):
        x=.895*sin(radians(a))
        z=.895*cos(radians(a))
        w.cyl((x,-.684,z),(x,.684,z),.027,HEAT,14)
        for t in SIGNS:
            p=Vector((x,.683*t,z))
            w.cyl(p,p+t*.013*SIDE,.021,SEAL,10)
            w.cyl(p+t*.012*SIDE,p+t*.026*SIDE,.016,BUFF,6,a)
    for t in SIGNS:
        arc=[(.864*sin(radians(a)),.675*t,.864*cos(radians(a))) for a in range(-44,30,3)]
        line(k,visor,'Visor lap',arc,.009,EDGE)
        for a in range(-39,29,15):
            p=Vector((.813*sin(radians(a)),t*.673,.813*cos(radians(a))))
            w.cyl(p,p+t*.016*SIDE,.018,STEEL,8)
    w.finish(.002)

def tail_service(k,mast,num):
    """Guarded air line and compensating loops from the stationary yoke."""
    w=Work(mast,'Mast_rear_lines_'+str(num))
    az=b.TAIL_RZ[1]-Z-.25
    for t in SIGNS:
        v=t*SIDE
        pin_cap(w,(0,t*.691,az),v,.086,OIL,BUFF,.21)
        w.cyl((0,t*.654,az),(0,t*.667,az),.157,OIL,24)
        for a in (24,101,156,227,308):
            p=Vector((.168*cos(radians(a)),.648*t,az+.168*sin(radians(a))))
            w.cyl(p-.006*v,p+.026*v,.018,EDGE,6,radians(a))
        y=(.214+.022*t)*t
        # Small differences in bundle clearance on fuel and signal sides.
        radius=.046 if num==1 and t==1 else .036
        start=(.434,y,1.658)
        ctr=.44+RNG.uniform(-.026,.021)
        loop=[start,(.464,y,1.996),(.49,y,2.433),(.426,y,2.84),
              (.335,y,3.12),(.249,y,3.328),(ctr,y,3.62),
              (ctr+.036,y,3.884),(.402,y,4.119),(.393,y,4.522),(.393,y,4.729)]
        line(k,mast,'Insulated service',soften_path(loop,.125,5),radius,FLEX)
        for j in (2,6,9):
            gland(w,loop[j],Vector(loop[j+1])-Vector(loop[j-1]),radius,EDGE)
        # A small steel sleeve and clip secure the bends to the rear header.
        w.cyl((.39,y,4.488),(.39,y,4.661),.069,CAST,12)
        w.box((.444,y,3.637),(.11,.163,.041),BUFF)
        w.box((.561,.51*t,3.638),(.308,.090,.096),CAST)
        w.cyl((.517,.548*t,3.638),(.517,.587*t,3.638),.037,BOLT,6,.2)
        # A guard running to the pivot, rivets in the guard and at the foot.
        guard=[(-.067,1.595),(.112,1.595),(.127,2.896),(.103,3.118),
               (-.061,3.128),(-.096,2.838)]
        w.plate(guard,.623*t,.031,CAST)
        for j in range(4):
            p=Vector((.011+.013*j,.636*t,1.714+.384*j))
            w.cyl(p,p+v*.017,.021,BUFF,6,j*.34)
    w.box((.46,0.,3.638),(.087,1.016,.049),WEB)
    w.box((.54,0.,4.594),(.235,1.069,.101),SEAL)
    # One combination of bundled services for each of the three carriers.
    for j in range((2,3,2)[num]):
        y=-.115+.092*j
        r=(.021,.017,.013)[j]
        path=[(.568,y,1.632),(.568,y,2.176),(.519,y,2.48),
              (.54,y,2.772),(.601,y,3.118),(.549,y,3.389),(.524,y,3.594),(.464,y,3.64)]
        line(k,mast,'Instrument loom',soften_path(path,.16),r,FLEX if j!=1 else WEB)
        for p in (path[1],path[-2]):
            gland(w,p,UP,r,EDGE if j else CAST)
    w.finish(.002)

def door(k,mast,num):
    """Lift-off panel hinges, a recessed fastener and drain in the cabinet."""
    m=Work(mast,'Latchplates_'+str(num))
    for t in SIGNS:
        # Fixed sides behind the door outline, with a slight break at the latch.
        for a in (.72,1.079):
            m.box((.062,.63*t,a),(.117,.053,.105),HEAT)
            m.cyl((.055,.661*t,a-.072),(.055,.661*t,a+.064),.012,WEB,12)
            for j in range(3):
                z=a-.067+.044*j
                m.cyl((.055,t*.661,z),(.055,t*.661,z+.039),.023,EDGE if j==1 else CAST,12)
            m.cyl((.055,.661*t,a+.058),(.055,.661*t,a+.078),.026,BOLT,10)
            for x in (.024,.103):
                m.cyl((x,t*.656,a),(x,t*.669,a),.013,STEEL,6,.132*a)
        p=Vector((.598,.623*t,.908))
        m.box((.604,.629*t,.907),(.122,.017,.163),CAST)
        m.cyl(p,p+SIDE*t*.041,.059,WEB,16)
        m.cyl(p+SIDE*t*.040,p+SIDE*t*.073,.037,BUFF,10)
        m.box((.543,.688*t,.912),(.154,.035,.039),EDGE,rot(.084,'Y'))
        m.box((.589,.695*t,.908),(.01,.007,.029),OIL,rot(-.21,'Y'))
        # The latch lug seats into the door jamb.
        m.box((.695,.604*t,.909),(.044,.081,.088),HEAT)
        m.box((.348,.639*t,1.288),(.729,.057,.022),HEAT,rot(t*.16,'X'))
        m.box((.348,.602*t,1.302),(.729,.057,.058),HEAT)
    m.finish(.0024)
    ob=child(mast,'Mast footing')
    w=Work(ob,'Plugboard_'+str(num))
    # Angled drain connection under a short drip shield. Keeper chain
    # at this one is wire, routed around the underside of the nut.
    y=(.23,-.188,.16)[num]
    p=Vector((.675,y,-.273))
    d=Vector((.96,0,-.28))
    w.cyl(p-.014*d,p+.032*d,.088,WEB,20)
    w.cyl(p+.029*d,p+.076*d,.069,EDGE,8,.33)
    w.cyl(p+.076*d,p+.105*d,.058,CAST,14)
    w.cyl(p+.105*d,p+.129*d,.059,BUFF,8,.27)
    w.cyl(p+.129*d,p+.132*d,.023,OIL,6)
    w.box((.719,y,-.159),(.101,.306,.018),HEAT,rot(.16,'Y'))
    w.box((.765,y,-.184),(.023,.305,.044),EDGE)
    path=[(.795,y+.038,-.319),(.819,y+.051,-.419),(.781,y+.077,-.496),
          (.722,y+.106,-.476),(.704,y+.116,-.343),(.67,y+.114,-.256)]
    line(k,ob,'Wire retainer',soften_path(path,.112,6),.006,BOLT)
    w.box((.688,-y*.53,-.288),(.03,.248,.087),WEB)
    for t in SIGNS:
        w.cyl((.700,-y*.53+.098*t,-.288),(.712,-y*.53+.098*t,-.288),.012,BOLT,8)
    w.finish(.0023)

def corner_iron(k,par,i):
    """Short castellated fastening visible in silhouette in FMT 69-70.
    Its construction is inferred. Stay entirely outside the square."""
    datum=k.empty('Corner fastening',(H+.18,H+.18,0),(0,0,-pi/4),par)
    w=Work(datum,'Corner_lock_'+str(i))
    w.box((0,0,.115),(.366,.337,.033),PLATE)
    w.box((0,0,.139),(.442,.226,.038),WEB)
    # Each shear ear bears against the bottom of a transverse pin.
    for t in SIGNS:
        crown=[(-.088*cos(a*pi/12),.343+.082*sin(a*pi/12))
               for a in range(13)]
        w.plate([(-.203,.149),(-.203,.202),(-.104,.315)]+crown+
                [(.105,.311),(.201,.209),(.202,.15)],.088*t,.054,CAST)
        w.cyl((0,t*.111,.351),(0,t*.12,.351),.062,OIL,24)
        w.cyl((0,t*.119,.351),(0,t*.131,.351),.052,EDGE,24)
        w.cyl((0,t*.129,.351),(0,t*.156,.351),.039,BUFF,6,.36+i)
        w.cyl((0,t*.156,.351),(0,t*.161,.351),.018,SEAL,8)
        # Fillets at the base of the pin ears.
        line(k,datum,'Heel bead',[(-.181,t*.114,.158),(-.081,t*.114,.16),
             (.046,t*.114,.159),(.189,t*.114,.158)],.008,PLATE)
        w.stud((.156*t,0,.153),UP,.027,STEEL,.34*i+t)
    w.box((0.,0.,.224),(.183,.129,.157),CAST)
    w.box((0.,0.,.088),(.307,.278,.032),PLATE)
    w.cyl((0,-.119,.351),(0,.118,.351),.044,EDGE,20)
    if i==1:
        # Guard against rotation of the exposed pin. The bent tab bridges
        # the head of the pin and a tapped hole in the right cheek.
        w.plate([(.011,.306),(.103,.218),(.141,.22),(.145,.239),
                 (.048,.344)],.122,.016,EDGE)
        w.plate([(.011,.306),(.024,.284),(.059,.32),(.036,.35)],.134,.026,BUFF)
        w.cyl((.112,.128,.235),(.112,.141,.235),.024,WEB,12)
        w.cyl((.112,.139,.235),(.112,.154,.235),.017,STEEL,6,.77)
        # Web on the weather side of the saddle and squeeze below its foot.
        for hand in SIGNS:
            w.plate([(.144*hand,.019),(.172*hand,.022),(.141*hand,.083),
                     (.067*hand,.081),(.06*hand,.021)],.112,.034,CAST)
        w.box((0,.158,.103),(.291,.024,.017),SEAL)
    w.finish(.004)

def liner_panels():
    # Split the existing blast wall skins. Preserve outer profile, names,
    # slots, backing steel, and the shared returns at the four corners.
    for name,axis in (('Blast shield EW',1),('Blast shield NS',0)):
        me=b.obj(MAIN+name).data
        if len(me.vertices)!=8:continue
        faces=[list(f.vertices) for f in me.polygons]
        vs=[v.co.copy() for v in me.vertices]
        vv=[]
        ff=[]
        for t in SIGNS:
            k=len(vv)
            for p in vs:
                q=p.copy()
                if q[axis]*t<0:q[axis]=t*.001
                vv.append(q)
            ff.extend([j+k for j in f] for f in faces)
        me.clear_geometry()
        me.from_pydata(vv,[],ff)
        me.update()

def scupper_corner(par,i):
    w=Work(par,'Catchbox_'+str(i))
    p=12.001
    w.box((p,p,.012),(.312,.312,.024),WEB)
    for t in SIGNS:
        w.box((p+t*.148,p,.038),(.031,.316,.031),CAST)
        for u in SIGNS:
            w.cyl((p+t*.14,p+u*.122,.052),(p+t*.14,p+u*.122,.073),.021,BUFF,6,.48*i)
    for j in range(4):
        w.box((p,p-.092+j*.061,.032),(.282,.022,.019),BUFF)
    w.finish(.0031)

def supports():
    """Seating shims, bearing stops on the six drums, split collars at the
    four hydraulic stiffeners. Keep the ground and apron to SITE."""
    w=Work(b.ML,'Bearing_stops')
    for x,y in s.ML_PEDESTALS:
        for j in range(8):
            a=j*pi/4.
            p=Vector((x,y,b.UNDERSIDE-.366))
            d=Vector((cos(a),sin(a),0))
            # Only around the steel seat, above the knee braces.
            w.box(p+.87*d,(.168,.205,.106),PLATE,rot(a))
            w.box(p+.87*d+UP*.135,(.089,.119,.254),CAST,rot(a))
        # Dead stop on the corners of each upper landing.
        for t in SIGNS:
            for u in SIGNS:
                w.box((x+t*1.676,y+u*1.638,b.UNDERSIDE-.265),(.237,.223,.526),CAST)
                w.box((x+t*1.676,y+u*1.638,b.UNDERSIDE-.088),(.358,.341,.163),WEB)
    for x,y in s.ML_STIFFENERS:
        w.cyl((x,y,b.UNDERSIDE-.711),(x,y,b.UNDERSIDE-.528),.602,CAST,16)
        for t in SIGNS:
            w.box((x+.614*t,y,b.UNDERSIDE-.611),(.17,.183,.174),WEB)
            w.cyl((x+.63*t,y-.156,b.UNDERSIDE-.612),(x+.63*t,y+.146,b.UNDERSIDE-.612),.053,BUFF,6)
    w.finish()

def refine_shared():
    # Use split normals to remove the latitude stripes on the blue-grey hoods.
    for o in b.ML.children_recursive:
        if o.name.startswith(MAIN+'Pressure pipe'):reroll(o)
        if o.type!='MESH': continue
        name=o.name[len(MAIN):].split('.')[0]
        if name in ('Hood crown','Hood wall','Heat hood','Shield cheek','TSM visor','Visor cheek'):
            o.data.set_sharp_from_angle(angle=.40)
            o.data.polygons.foreach_set('use_smooth',[True]*len(o.data.polygons))
        if name=='Mast iron' and o.data.materials[0] in (CAST,STEEL,WEB):
            # Smooth the barrel only. The 60 and 90 degree edges on
            # socket flats and structural members stay sharp.
            o.data.set_sharp_from_angle(angle=.676)
            o.data.polygons.foreach_set('use_smooth',[True]*len(o.data.polygons))
            chamfer(o,.0031,.22)
        if name=='Foot fasteners' and o.data.materials[0]==STEEL:
            renew(o)
            chamfer(o,.003,.033)

def renew(o):
    # Same hole pattern, but different wrench angles. Alter just the seating
    # hexagons on this casting. The original washers and studs stay in place.
    idx=int(o.parent.name[-1])-1
    tx,ty=RENEWED[idx]
    me=o.data
    me.materials.append(FRESH)
    turns={}
    for f in me.polygons:
        x,y,z=f.center
        if len(f.vertices)!=6 or abs(z-.313)>.0002 or abs(abs(y)-.795)>.001:continue
        center=Vector((x,y,0))
        turns[(round(x,2),round(y,2))]=rot(RNG.uniform(-.49,.49))
    for f in me.polygons:
        x,y,z=f.center
        if abs(x-tx)<.063 and abs(y-ty*.795)<.063 and .307<z<.405:f.material_index=1
    for v in me.vertices:
        x,y,z=v.co
        if not (.309<z<.406):continue
        for (a,c),m in turns.items():
            if abs(x-a)<.065 and abs(y-c)<.065:
                center=Vector((a,c,0))
                v.co=center+m@(v.co-center)
                break
    me.update()

def build():
    global COL,RNG
    RNG=random.Random(SEED)
    with b.active('DECK') as COL:
        k=s._Kit('DECK_ML')
        colours(k)
        top=child(b.ML,'Deck')
        refine_shared()
        liner_panels()
        supports()
        surface.wet_steel(top)
        for i in range(N_ANCHORS):
            anchor=child(top,'Anchor'+str(i+1))
            hinge(k,anchor,i)
            shoulder(k,anchor,i)
            visor(k,anchor,i)
            seam_runs(k,anchor,i)
            well(k,anchor,i)
            scupper_corner(anchor,i)
            corner_iron(k,anchor,i)
        for i in range(N_MASTS):
            mast=child(top,'Mast'+s.ML_TSM_NAMES[i])
            mast_top(k,mast,i)
            feet(k,mast,i)
            post_collars(mast,i)
            crown_iron(k,mast,i)
            tail_service(k,mast,i)
            door(k,mast,i)
            hoses(k,mast,i)
        nozzles(top)
        surface.grills(COL,HEAT)
        surface.fit()
        surface.lining()
        import sys
        import region_deck_trim as trim
        trim.detail(sys.modules[__name__],k,top)
        surface.lay_out()
