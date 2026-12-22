"""Companion latches for 07. All dimensions in metres, time in global frames.

In each bay X runs outboard (away from the ribbon), Y toward the backing
rail and Z up. The origin is the centre of the *seated* pin. A second
transform with the same axes stays fixed to REAR for the telescopic ways.

Parts batches mesh islands by movement and edge radius. For a different
camera, start at jacket(), seams(), inspection() and contact_marks().
For travel, edit Bay.run(). The three pigtails follow the head curve, so
build them after the actuators are keyed. There are no lights or drivers.
"""
from math import pi, tau, sin, cos, atan2, asin
from random import Random
import bpy
from mathutils import Vector, Euler
import base
import shared

SEED = 20900320
LOOP_LENGTH = {1:.592,2:.569,3:.602}
BAYS = {1:'SE', 2:'NW', 3:'NE'}
SIDES = (-1,1)
BOLT_Z = (-.114,.114)  # two per side of each backplate
CLIPS_PER_FEED = 2
REPLACEMENT_HOOD = 2
NEW_STOP = 1
HEAD = (.428,.884,.545)
# The off-centre acquisition lens clears the near slide and points at
# the index on the clevis cheek. The larger lens covers the seat itself.
ACQUISITION = .114
EAR_TARGET = (HEAD[0]+ACQUISITION,.173,.279)
JAW_STROKE = .548
STOP_STROKE = .324
LINER = base.SEAT_D/2
PIN_RADIUS = base.SEAT_D/2 - .0004   # actual nickel finish in shared._catch
EAR_TOP = .460
EAR_X = .525
LEAD = .054
N_ARC = 48
N_TURN = 36
RACK_COUNT = 30
ZERO = (0.,0.,0.)
PREFIX = 'GUIDE_'

def finishes():
    m={'braid':plaited_sleeve()}
    def metal(key,color,amount,rough,scale=(1.,1.,1.),wear=.22,chip=None,edge=.67):
        a=shared._surface(PREFIX+key,color,amount,rough)
        m[key]=shared._finish(a,scale,wear,chip,edge)
    for key in ('ink','graphite','ivory','rubber','alloy','yellow','tile'):
        m[key]=shared.material(key,PREFIX)
    shared._finish(m['yellow'],(1.5,.7,2),.26,'#786753',.64)
    shared._finish(m['ivory'],(1,.91,1.7),.14,'#828688',.685)
    shared._finish(m['graphite'],(1,1,1),.35,'#797E7B',.696)
    shared._finish(m['alloy'],(4,.35,2),.23)
    metal('forging','#86939A',.73,.32,(1,.65,2.7))
    metal('spline','#7A8588',.60,.32,(2,.34,2))
    metal('bore','#2F302F',.72,.34,(1.,2.,1.))
    metal('hardcoat','#566169',.47,.39,(1.,1.2,.74),.29,'#959895',.68)
    metal('nickel','#CCC9BA',.87,.225,(11,.6,1.7))
    metal('brass','#B39568',.77,.36,(1.2,4,1.4))
    metal('glint','#E4E1D5',.89,.185,(1,4,1.6))
    metal('sleeve','#918F81',.33,.56,(1,1.4,1.2))
    metal('hood','#8D9295',.52,.38,(1.,.8,1.6),.15,'#5E6060')
    metal('new','#D3D6C9',.31,.325)
    metal('fibreglass','#B8AF94',.22,.5,(1.4,.6,2.1),.28)
    metal('boot','#272424',.1,.52)
    metal('milled ways','#B9C1BF',.54,.34,(16,.61,4),.24)
    metal('rolled crest','#D6D7C6',.56,.31,(2.2,5,2),.14)
    metal('bleached collar','#ADB4B1',.25,.415,(1.2,2.1,.71),.19,'#5F6367',.695)
    metal('beta','#EBE3D1',.11,.43,(1.25,3.7,.84),.21,'#968A75',.671)
    metal('fresh tape','#E8E7DD',.23,.37,(1.9,3,.66),.125)
    metal('filter','#1F3046',.49,.134,(1.2,1.2,1.2),.11)
    p=m['filter'].node_tree.nodes.get('Principled BSDF')
    p.inputs['Coat Weight'].default_value=.54
    p.inputs['Coat Roughness'].default_value=.067
    tooling(m['milled ways'],(135.,5.,67.),.00024,.47)
    tooling(m['forging'],(56.,5.,31.),.00064,.59)
    tooling(m['spline'],(80.,6.,65.),.00032,.57)
    tooling(m['nickel'],(126.,8.,64.),.00021,.47)
    tooling(m['graphite'],(21.,18.,26.),.00059,.78)
    return m

def tooling(mat,scale,depth,dull):
    """Directional polish under finer interrupted scoring. Local metres."""
    nt=mat.node_tree
    p=nt.nodes['Principled BSDF']
    def node(name,x,y):
        v=nt.nodes.new('ShaderNode'+name)
        v.location=(x,y)
        return v
    coord=node('TexCoord',-1200,-650)
    stretch=node('VectorMath',-1010,-650)
    stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=scale
    nt.links.new(coord.outputs['Object'],stretch.inputs[0])
    marks=node('TexNoise',-804,-650)
    nt.links.new(stretch.outputs[0],marks.inputs['Vector'])
    marks.inputs['Scale'].default_value=1.
    marks.inputs['Detail'].default_value=3.4
    marks.inputs['Distortion'].default_value=.12
    levels=node('ValToRGB',-562,-633)
    aa,zz=levels.color_ramp.elements
    aa.position=.33
    zz.position=.66
    aa.color=(.03,.03,.03,1)
    zz.color=(dull,dull,dull,1)
    nt.links.new(marks.outputs[0],levels.inputs[0])
    grain=node('MixRGB',-216,-633)
    grain.inputs[0].default_value=.44
    nt.links.new(p.inputs['Roughness'].links[0].from_socket,grain.inputs[1])
    nt.links.new(levels.outputs[0],grain.inputs[2])
    nt.links.new(grain.outputs[0],p.inputs['Roughness'])
    scuff=node('Bump',-40,-770)
    nt.links.new(p.inputs['Normal'].links[0].from_socket,scuff.inputs['Normal'])
    nt.links.new(marks.outputs[0],scuff.inputs['Height'])
    scuff.inputs['Strength'].default_value=.29
    scuff.inputs['Distance'].default_value=depth
    nt.links.new(scuff.outputs[0],p.inputs['Normal'])

def enamel(b,toe):
    """Paint losses left by one tool dragging forward across each witness."""
    r=b.rng
    u=r.uniform(-.06,.063)
    axis=Vector((0,1,.045/.178))
    zero=(0,-.131,.28435)
    k=r.uniform(.011,.023)
    a=[(-.128,.013),(u-.8*k,.011),(u-.425*k,.021),(u-.76*k,.023),
       (u+.04*k,.031),(u+.22*k,.054),(u+.38*k,.046),(u+.18*k,.027),
       (u-.29*k,.018),(u-.06*k,.02),(u-.17*k,.011),
       (.13,.012),(.13,.075),(.114,.074),(.1,.067),(.094,.072),(.102,.075),
       (-.085,.074),(-.097,.069),(-.1,.075),(-.129,.075)]
    toe.film('yellow',zero,(1,0,0),axis,a)
    toe.film('nickel',zero,(1,0,0),axis,[(u-.68*k,.013),(u-.46*k,.022),
                 (u-.56*k,.022),(u+.04*k,.03),(u-.45*k,.015),(u-.41*k,.012)])
    for j in range(8):
        x=u+r.uniform(-.03,.013)
        y=r.uniform(.018,.059)
        toe.film('forging' if j%3 else 'glint',(0,-.131,.28465+j*.000012),(1,0,0),axis,
                 [(x,y),(x+.006,y+.003),(x+.009,y+.012),(x+.002,y+.004)])

def streak(batch,mat,pt,tangent,across,length,width,r):
    """Taper both ends of a lapped run. Scratches are flush with the face."""
    path=[]
    for sign in (1,-1):
        chain=[]
        for j in range(8):
            t=j/7
            k=.25+(sin(pi*t)*.74)
            chain.append(((t-.5)*length,sign*width*r.uniform(.15,.66)*k))
        path.extend(chain if sign>0 else chain[::-1])
    batch.film(mat,pt,tangent,across,path)

def pivot(col,label,parent=None,pos=ZERO):
    ob=bpy.data.objects.new(PREFIX+label,None)
    col.objects.link(ob)
    ob.parent=parent
    ob.location=pos
    ob.empty_display_size=.07
    return ob

def key(o,path,axis,pairs):
    v=getattr(o,path)
    for g,x in pairs:
        v[axis]=x
        o.keyframe_insert(path,index=axis,frame=g)

def chamfer(w,h,k):
    return shared._oct(-w/2,-h/2,w/2,h/2,k)

def arc(r,a,b,n=N_ARC):
    return [(r*cos(a+(b-a)*j/n),r*sin(a+(b-a)*j/n)) for j in range(n+1)]

def flat(poly):
    if sum(y*v-z*u for (y,z),(u,v) in zip(poly,poly[1:]+poly[:1]))<0:
        return poly[::-1]
    return poly

class Parts(shared._Fittings):
    """One batch per separately movable assembly. Material groups share a mesh."""
    def __init__(self,bay,parent,label,rounding=.0):
        super().__init__(None)
        self.bay=bay
        self.parent=parent
        self.label=bay.name+' '+label
        self.rounding=rounding
    def finish(self):
        if not self.groups: return
        me=bpy.data.meshes.new(PREFIX+self.label)
        v,f,mm,smooth=[],[],[],[]
        for k,(mat,(verts,faces,sm)) in enumerate(self.groups.items()):
            me.materials.append(self.bay.m[mat])
            j=len(v)
            f.extend(tuple(j+a for a in face) for face in faces)
            v.extend(verts)
            mm.extend([k]*len(faces))
            smooth.extend(sm)
        me.from_pydata(v,[],f)
        me.polygons.foreach_set('material_index',mm)
        me.polygons.foreach_set('use_smooth',smooth)
        me.update()
        ob=bpy.data.objects.new(me.name,me)
        self.bay.col.objects.link(ob)
        ob.parent=self.parent
        if self.rounding>0.:
            mod=ob.modifiers.new(PREFIX+'edge breaks','BEVEL')
            mod.width=self.rounding
            mod.segments=2
            mod.limit_method='ANGLE'
            mod.angle_limit=.6
            mod.harden_normals=True
            mod.use_clamp_overlap=False
        self.groups.clear()
        return ob
    def x(self,m,c,l,r,n=24):
        x,y,z=c
        self.rod(m,(x-l/2,y,z),(x+l/2,y,z),r,n)
    def y(self,m,c,l,r,n=24):
        x,y,z=c
        self.rod(m,(x,y-l/2,z),(x,y+l/2,z),r,n)
    def z(self,m,c,l,r,n=24):
        x,y,z=c
        self.rod(m,(x,y,z-l/2),(x,y,z+l/2),r,n)
    def plate(self,mat,x,w,poly):
        # Extrude through X
        p=flat(poly)
        n=len(p)
        self.add(mat,[(u,y,z) for u in (x-w/2,x+w/2) for y,z in p],
                 [tuple(reversed(range(n))),tuple(range(n,n*2))]+
                 [(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)])
    def case(self,mat,xyz,size,cut):
        # Octagonal XZ cross section
        x,y,z=xyz
        w,l,h=size
        p=chamfer(w,h,cut)
        n=len(p)
        self.add(mat,[(x+a,b,z+c) for b in (y-l/2,y+l/2) for a,c in p],
                 [tuple(range(n)),tuple(reversed(range(n,n*2)))]+
                 [(i,i+n,n+(i+1)%n,(i+1)%n) for i in range(n)])
    def turn(self,mat,x,z,profile,n=N_TURN):
        # Closed turning around Y. Section given as (axial position, radius).
        p=flat(profile)
        v=[(x+r*cos(t*tau/n),y,z+r*sin(t*tau/n)) for y,r in p for t in range(n)]
        f=[]
        sm=[]
        for i,(y,r) in enumerate(p):
            j=(i+1)%len(p)
            for a in range(n):
                b=(a+1)%n
                f.append((n*i+a,n*i+b,n*j+b,n*j+a))
                sm.append(abs(y-p[j][0])>.001)
        self.add(mat,v,f,sm)
    def film(self,mat,origin,u,v,poly):
        o=Vector(origin)
        x=Vector(u)
        y=Vector(v)
        p=flat(poly)
        self.add(mat,[tuple(o+a*x+b*y) for a,b in p],[tuple(range(len(p)))])
    def meander(self,mat,points,r,n=10,res=5):
        p=list(map(Vector,points))
        q=[]
        for i,(a,b) in enumerate(zip(p,p[1:])):
            u=p[max(i-1,0)]
            v=p[min(i+2,len(p)-1)]
            for j in range(res):
                t=j/res
                q.append(.5*(2*a+(b-u)*t+(2*u-5*a+4*b-v)*t*t+(-u+3*a-3*b+v)*t*t*t))
        self.tube(mat,q+[p[-1]],r,n)

class Bay:
    def __init__(self,col,m,i):
        self.col=col
        self.i=i
        self.name=BAYS[i]
        self.m=m
        self.rng=Random(SEED+i*71)
        x,y,z=base.PINS[i]
        self.hand=1 if x*y>0 else -1
        self.catch=base.CATCH_N if y>0 else base.CATCH_S
        self.rear=abs(base.REAR[i][1]-y)
        self.tail=abs(base.ROOTS[i][1]-y)
        self.slide=base.stage_carriage(col,PREFIX,i)
        self.fixed=pivot(col,self.name+' transom',None,(x,y,z))
        self.mobile=pivot(col,self.name+' cassette',self.slide,(x,y,z))
        for p in (self.fixed,self.mobile):
            p.rotation_euler.z=0 if y>0 else pi
            p.scale.x=self.hand
        self.jaw=pivot(col,self.name+' ram',self.mobile)
        self.stops=pivot(col,self.name+' top stops',self.mobile)
        self.head=pivot(col,self.name+' follower',self.mobile,HEAD)
        self.motor=pivot(col,self.name+' rotary screw',self.mobile)
        self.dog=pivot(col,self.name+' interlock',self.jaw)
        self.link=pivot(col,self.name+' rocker',self.jaw,(0,.114,-.3925))
    def run(self):
        # Motion of the support is already keyed by stage_carriage.
        # Use its actual f-curve to aim the gimbals at the ear in continuous time.
        fc=self.slide.animation_data.action.fcurves[0]
        for g in range(0,base.STOP+1):
            dy=HEAD[1]+abs(fc.evaluate(g))-EAR_TARGET[1]
            dz=HEAD[2]-EAR_TARGET[2]-base.car_z(g)
            key(self.head,'rotation_euler',0,[(g,atan2(dz,dy))])
        h=self.catch
        key(self.stops,'location',1,[(base.STOP,STOP_STROKE),(base.STOP+10,0.)])
        key(self.stops,'location',2,[(base.STOP,.024),(base.STOP+9,.024),(base.STOP+14,0.)])
        # Lead the rising keeper with the fork. The last few millimetres
        # couple the heel and the seat at h without bouncing the freight.
        stroke=[]
        for j in range(21):
            t=j/20.
            ease=t*t*t*(10+t*(6*t-15))
            stroke.append((h-20+j,JAW_STROKE*(1.-ease)))
        key(self.jaw,'location',1,stroke)
        key(self.motor,'rotation_euler',1,[(g,-tau*s/LEAD) for g,s in stroke])
        for g in range(h-5,h+1):
            t=(g-h+5)/5
            d=-.213*(1-t*t*(3-2*t))
            key(self.dog,'location',2,[(g,d)])
            key(self.link,'rotation_euler',0,[(g,asin((-d-.1065)/.354))])

def ways(b):
    """Twin undercut rails. The following shoes stay engaged at full travel."""
    body=Parts(b,b.fixed,'dovetail ways',.006)
    bits=Parts(b,b.fixed,'landing hardware',.002)
    face=b.rear
    body.case('graphite',(0,face-.031,-.015),(1.229,.062,.416),.055)
    for s in SIDES:
        x=s*.388
        body.case('hardcoat',(x,face-.095,-.051),(.235,.079,.316),.039)
        # Fixed tongue and two exposed bearing strips. Cassette slides on its sides.
        y0=1.218
        y1=face-.127
        body.case('spline',(x,(y0+y1)/2,-.105),(.166,y1-y0,.15),.02)
        body.block('graphite',(x,(y0+y1)/2,-.2),(.088,y1-y0,.064))
        for t in SIDES:
            bits.block('nickel',(x+t*.052,(y0+y1)/2,-.027),(.031,y1-y0-.014,.009))
            bits.block('alloy',(x+t*.083,(y0+y1)/2,-.107),(.008,y1-y0-.015,.059))
        bits.case('bore',(x,y0,-.113),(.161,.02,.157),.022)
        bits.y('spline',(x,y0-.014,-.098),.014,.049,8)
        bits.y('ink',(x,y0-.019,-.098),.018,.021,6)
        if b.i!=3 and s==-1:
            for j in range(3):
                bits.block(('brass','spline','alloy')[j],(x+j*.001,face-.064-j*.0055,-.048),
                           (.252,.005,.294+.004*j),rot=(0,(j-1)*.018,0))
        for z in BOLT_Z:
            bolt=(s*.55,face-.087,z)
            bits.y('bore',bolt,.055,.058)
            bits.y('alloy',(bolt[0],face-.106,bolt[2]),.040,.045,6)
            bits.y('ink',(bolt[0],face-.126,bolt[2]),.0035,.019,6)
    body.finish()
    bits.finish()
    slide=Parts(b,b.mobile,'captured shoes',.005)
    details=Parts(b,b.mobile,'slide seals',.0016)
    for s in SIDES:
        x=s*.388
        slide.block('graphite',(x,1.222,.035),(.265,.432,.098))
        slide.block('graphite',(x,1.222,-.283),(.273,.432,.072))
        for t in SIDES:
            slide.block('hardcoat',(x+t*.117,1.222,-.112),(.050,.432,.235))
            details.block('brass',(x+t*.094,1.223,-.105),(.009,.411,.114))
            details.block('ink',(x+t*.117,.998,-.108),(.051,.026,.216))
        details.block('bore',(x,1.229,.083),(.132,.331,.019))
        details.block('spline',(x,1.229,.096),(.095,.308,.018))
        for j in SIDES:
            details.z('alloy',(x,1.229+j*.117,.11),.022,.032,8)
            details.z('ink',(x,1.229+j*.117,.121),.005,.014,6)
    slide.finish()
    details.finish()

def casting(b):
    body=Parts(b,b.mobile,'load cheeks',.007)
    trim=Parts(b,b.mobile,'return lips',.0026)
    for s in SIDES:
        x=s*.218
        # The carriage forks around the ram, leaving the nose unsupported
        # between the cheeks. Unequal cutouts leave room for the trunnion.
        edge=.181 if s==1 else .318
        body.plate('graphite',x,.09,[(.399,-.202),(.495,-.354),(.812,-.49),
                     (1.266,-.49),(1.441,-.268),(1.441,edge-.11),(1.348,edge),
                     (.627,edge),(.399,edge-.128)])
        trim.plate('hardcoat',s*.275,.034,[(.445,-.178),(.544,-.331),
                     (.874,-.429),(1.128,-.429),(1.191,-.342),(.712,-.161),(.63,edge-.051),(.468,edge-.153)])
        trim.block('spline',(s*.198,1.027,edge),(.044,.755,.043))
        trim.block('alloy',(s*.202,1.025,edge+.023),(.025,.711,.009))
        for y,z in ((.544,-.155),(.609,-.255),(.893,-.351),(.527,edge-.178)):
            trim.x('ink',(s*.288,y,z),.018,.045,18)
            trim.x('spline',(s*.292,y,z),.015,.033,6)
        # A low knee braces the spring stop outside the fixed way.
        body.plate('graphite',s*.466,.426,[(.697,-.352),(.791,-.424),
                     (.975,-.424),(1.153,-.326),(1.152,-.271),(.774,-.271)])
        body.plate('hardcoat',s*.675,.059,[(.638,-.326),(1.145,-.35),(1.236,-.146),
               (1.192,.466),(.918,.52),(.906,.37),(1.052,.086),(.975,-.159),(.741,-.165)])
    body.case('ink',(0,1.315,-.349),(.536,.277,.267),.048)
    body.block('hardcoat',(0,.893,-.522),(.521,.229,.073))
    body.finish()
    trim.finish()

def stop_pads(b):
    """Raised during presentation. Each pad descends onto a flat ear top at rest."""
    arm=Parts(b,b.stops,'outrigger pair',.006)
    piston=Parts(b,b.stops,'spring packs',.002)
    for s in SIDES:
        x=EAR_X*s
        # Top-mounted spring arm clears the ends of both through-pins.
        # The outer gibs run above the locknut, outside the tracker.
        arm.case('milled ways',(s*.681,.474,.574),(.04,.959,.087),.009)
        arm.block('spline',(s*.592,.003,.594),(.218,.143,.088))
        piston.z('spline',(x,.001,.569),.092,.087)
        piston.z('rubber',(x,.001,.523),.068,.069)
        for j in range(3):
            piston.z('hardcoat',(x,.001,.499+.014*j),.006,.072,28)
        piston.z('nickel',(x,.001,.489),.013,.079)
        skin='sleeve' if b.i==NEW_STOP and s<0 else 'boot'
        piston.block(skin,(x,.001,EAR_TOP+.0125),(.128,.146,.025))
        piston.z('alloy',(x,.001,.639),.022,.056,6)
        piston.z('ink',(x,.001,.65),.006,.023,6)
        piston.x('bore',(s*.698,.022,.594),.01,.032)
        piston.x('spline',(s*.706,.022,.594),.012,.02,8)
    cover=Parts(b,b.mobile,'stop cylinder rails',.003)
    for s in SIDES:
        for t in SIDES:
            cover.block('hardcoat',(s*.681,.943,.585+t*.071),(.068,.774,.024))
        cover.block('graphite',(s*.652,.945,.585),(.011,.737,.13))
        cover.block('graphite',(s*.71,.945,.585),(.012,.737,.13))
        cover.block('spline',(s*.681,.939,.671),(.046,.721,.008))
        for y in (.599,.694,1.171,1.267):
            cover.z('alloy',(s*.68,y,.678),.012,.021,8)
    cover.finish()
    arm.finish()
    piston.finish()

def hook(b):
    claw=Parts(b,b.jaw,'forged jaw',.006)
    trim=Parts(b,b.jaw,'guide lands',.002)
    lining=Parts(b,b.jaw,'split insert')
    # Parallel flats at the open end of the bore pass above and below the
    # pin during the entire slide. The sill is deep enough for the lock.
    upper=[(-.172,.239),(-.131,.284),(.047,.329),(.212,.274),
           (.256,.147),(.258,.09),(.258,-.105),(.223,-.23),(.145,-.26),
           (-.086,-.268),(-.16,-.245),(-.16,-.205)]
    p=upper+arc(.205,-pi/2,pi/2)+[(-.118,.205)]
    claw.plate('forging',0,.27,p)
    claw.plate('forging',0,.199,[(-.151,-.211),(.207,-.179),(.198,-.376),
                            (.149,-.441),(.055,-.439),(-.075,-.284),(-.163,-.274)])
    # Hollow, forked drawbar: the ball screw is visible in the slot.
    for s in SIDES:
        claw.plate('forging',s*.103,.056,[(-.286,-.249),(-.219,-.252),
                    (-.124,-.251),(-.071,-.222),(-.107,-.21),(-.234,-.199),(-.268,-.202)])
        claw.plate('spline',s*.129,.057,[(.199,.199),(.459,.113),(.89,.113),(.89,-.133),
                             (.43,-.133),(.214,-.226),(.141,-.206),(.213,-.068),(.216,.085),(.148,.184)])
        trim.block('hardcoat',(s*.154,.58,.049),(.017,.527,.109))
        trim.block('bore',(s*.159,.536,.042),(.009,.416,.057))
        trim.block('nickel',(s*.128,.598,.114),(.025,.513,.011))
    trim.turn('brass',0,0,[(.831,.069),(.91,.069),(.91,.112),(.831,.112)])
    # Seat insert ends just outside the clevis bearing grooves.
    lining.plate('brass',0,.311,arc(.2051,-pi/2,pi/2)+arc(LINER,pi/2,-pi/2))
    for s in SIDES:
        lining.block('nickel',(0,-.059,s*.193),(.285,.119,.021))
        # Replaceable saddle lands touching the pin at the two tangents.
        lining.block('brass',(0,-.025,s*(PIN_RADIUS+.0017)),(.28,.05,.0034))
        if b.i!=3 and s==1:
            lining.plate('glint',-.028,.193,arc(LINER+.001,.42,1.44,24)+arc(LINER-.00012,1.44,.42,24))
        trim.plate('hardcoat',s*.133,.012,[(.133,.211),(.278,.131),(.293,.053),(.249,.049),(.207,.126)])
        trim.x('bore',(s*.158,.263,-.105),.012,.056)
        trim.x('nickel',(s*.16,.263,-.105),.013,.036,8)
    enamel(b,lining)
    for s in SIDES:
        trim.plate('yellow',s*.136,.005,[(-.148,.253),(-.127,.284),(.044,.324),(.106,.3),(.101,.271),(.046,.285)])
    claw.finish()
    trim.finish()
    lining.finish()

def actuator(b):
    frame=Parts(b,b.mobile,'roller nut and gear case',.007)
    metal=Parts(b,b.mobile,'thrust bearings',.002)
    spin=Parts(b,b.motor,'power thread')
    frame.case('graphite',(0,b.tail-.037,-.147),(.398,.052,.621),.052)
    metal.turn('spline',0,0,[(1.463,.079),(1.509,.079),(1.509,.15),(1.463,.15)])
    # 54 mm lead. Extended helix ends inside the travelling nut.
    spin.y('spline',(0,1.168,0),.696,.059,32)
    pts=[(.065*cos(j*tau/21),1.464-j*LEAD/21,.065*sin(j*tau/21))
         for j in range(12*21)]
    spin.tube('rolled crest',pts,.011,8)
    spin.y('nickel',(0,.824,0),.024,.068,6)
    spin.y('bore',(0,.812,0),.006,.03,8)
    frame.y('graphite',(0,1.152,-.342),.648,.136,24)
    for j in range(7):
        metal.y('spline',(0,.859+j*.042,-.342),.023,.143)
    frame.finish()
    metal.finish()
    spin.finish()

def locking_dog(b):
    gate=Parts(b,b.dog,'rising keeper',.0016)
    gate.plate('spline',0,.143,[(-.276,-.426),(-.185,-.426),(-.185,-.019),
               (-.196,.01),(-.247,.009),(-.276,-.046)])
    gate.block('nickel',(0,-.183,-.052),(.129,.004,.098))
    # Roller in an elongated eye allows for the last sixteen millimetres
    # of horizontal return as the rocker swings through dead centre.
    for side in SIDES:
        gate.block('bore',(side*.073,-.232,-.286),(.006,.079,.054))
    lever=Parts(b,b.link,'overcentre links',.003)
    for s in SIDES:
        lever.plate('hardcoat',s*.147,.021,[(-.385,-.039),(-.376,.044),(-.316,.05),
                     (-.165,.021),(-.038,.051),(.056,.043),(.065,-.027),(-.023,-.055),(-.161,-.022)])
        lever.x('nickel',(s*.161,-.354,0),.015,.035,8)
        lever.x('spline',(s*.139,0,0),.036,.056)
        lever.x('nickel',(s*.159,0,0),.013,.033,6)
    lever.x('bore',(0,-.354,0),.327,.024)
    lever.x('spline',ZERO,.297,.041)
    gate.finish()
    lever.finish()

def optic(b):
    pedestal=Parts(b,b.mobile,'gimbal fork',.005)
    joint=Parts(b,b.mobile,'stub shafts',.0018)
    x,y,z=HEAD
    # Single-sided fork. Short inside shaft clears the envelope of the other
    # stop. The encoder and both cable take-offs stay on its fixed side.
    u=x-.236
    pedestal.plate('hardcoat',u,.047,[(.663,.119),(1.105,.123),(1.108,.221),
                    (.968,.491),(.926,.59),(.825,.591),(.815,.475),(.86,.271),(.72,.24)])
    pedestal.x('graphite',(u,y,z),.046,.095,28)
    joint.x('bore',(x-.226,y,z),.026,.067)
    joint.x('alloy',(x-.265,y,z),.022,.071)
    joint.x('ink',(x-.277,y,z),.01,.045)
    joint.x('spline',(x-.283,y,z),.012,.031,6)
    pedestal.finish()
    joint.finish()
    skin=Parts(b,b.head,'tracker thermal jacket',.006)
    band=Parts(b,b.head,'case bands',.0013)
    hood=Parts(b,b.head,'optical shade')
    skin.case('ivory', (0,.042,0),(.411,.304,.381),.069)
    skin.case('ink',(0,.188,0),(.412,.036,.382),.07)
    skin.case('new' if b.i==REPLACEMENT_HOOD else 'ivory',(0,.223,0),(.413,.056,.386),.074)
    band.case('spline',(0,-.097,0),(.413,.032,.386),.068)
    band.case('alloy',(0,-.078,0),(.411,.011,.383),.068)
    for s in SIDES:
        band.x('spline',(s*.204,0,0),.021,.088)
        band.x('rubber',(s*.206,0,0),.012,.108)
        for t in SIDES:
            band.y('spline',(s*.13,.251,t*.158),.012,.015,10)
            band.y('bore',(s*.13,.257,t*.158),.006,.007,6)
    # Optical path is along -Y. Hard black vanes, metal rim, recessed filter.
    hood.y('ink',(0,-.123,0),.047,.182,40)
    hood.y('tile',(0,-.143,0),.021,.132,40)
    hood.turn('bore',0,0,[(-.132,.139),(-.146,.145),(-.267,.18),(-.266,.187),(-.141,.159),(-.128,.157)])
    skin_name='new' if b.i==REPLACEMENT_HOOD else ('bleached collar' if b.i==3 else 'hood')
    hood.turn(skin_name,0,0,
              [(-.124,.163),(-.26,.196),(-.267,.187),(-.139,.154)])
    hood.turn('spline',0,0,[(-.14,.166),(-.165,.177),(-.169,.174),(-.141,.158)])
    hood.turn('rolled crest' if b.i==3 else 'alloy',0,0,[(-.256,.185),(-.256,.199),(-.276,.198),(-.276,.183)])
    for j in range(3):
        y=-.153-j*.033
        r=.157+j*.009
        hood.turn('ink',0,0,[(y,r+.003),(y-.01,r-.011),(y-.011,r+.003)])
    skin.finish()
    band.finish()
    hood.finish()

def jacket(b):
    """Fitted insulating cap. Real loft at the taped hem and the four stakes."""
    cover=Parts(b,b.head,'quilt and binding')
    bits=Parts(b,b.head,'tracker rear cover')
    skin=Parts(b,b.head,'tracker bosses',.0014)
    r=b.rng
    # Crinkling by the seam, taut where fastened. Drape runs down the
    # bevels but stops short of the rotating cable gland and the trunnion.
    a=r.uniform(-.017,.017)
    phase=r.random()*tau
    def quilt(u,v):
        x=.183*(u*2-1)
        y=-.067+.225*v+a*u*.48
        z=.191-max(0.,abs(x)-.136)
        loose=(sin(pi*u)*sin(pi*v))**.5
        q=cos(tau*(u*4.6+v*.78)+phase)*.0041
        q+=sin(tau*(u*2.1-v*3.51)+phase)*.0024
        q+=cos(tau*(u*8.+v*1.37))*.0017
        q+=.014*(1.-.65*abs(sin(tau*(u*.92-v*.194)+phase)))
        z+=.003+(q+.005)*loose
        return (x,y,z)
    nu,nv=30,16
    v=[quilt(i/nu,j/nv) for j in range(nv+1) for i in range(nu+1)]
    f=[]
    for j in range(nv):
        for i in range(nu):
            k=i+j*(nu+1)
            f.append((k,k+1,k+nu+2,k+nu+1))
    cover.add('beta' if b.i!=REPLACEMENT_HOOD else 'fresh tape',v,f,[True]*len(f))
    for t in (0,1):
        cover.tube('sleeve' if t==0 else 'alloy',[quilt(j/nu,t) for j in range(nu+1)],.0053,6)
        cover.tube('sleeve',[quilt(t,j/nv) for j in range(nv+1)],.0054,6)
        for u in (.22,.8):
            x,y,z=quilt(u,t)
            bits.z('spline',(x,y,z),.014,.012,10)
            bits.z('nickel',(x,y,z+.008),.005,.008,8)
    # Two blanked-off calibration sockets and an offset identification strip.
    skin.case('alloy',(-.023,.255,-.043),(.268,.014,.117),.025)
    skin.case('hardcoat',(-.023,.262,-.043),(.252,.009,.107),.021)
    for j in range(2):
        x=-.082+.116*j
        bits.y('nickel',(x,.267,-.046),.014,.042,16)
        bits.y('bore',(x,.275,-.046),.011,.037,20)
        bits.y('spline' if j else 'brass',(x,.282,-.046),.011,.031,8)
        bits.y('ink',(x,.29,-.046),.012,.014,6)
        bits.block('sleeve' if j else 'alloy',(x+.022,.289,-.046),(.021,.004,.008))
    for s in SIDES:
        bits.y('spline',(-.023+s*.114,.268,-.043),.009,.0085,10)
    skin.case('spline',(.006,.253,.089),(.24,.008,.06),.012)
    bits.block('sleeve' if b.i==1 else 'new',(.007,.257,.088),(.209,.005,.041))
    for j in range(9):
        bits.block('bore',(-.076+.0113*j,.26,.087),(r.uniform(.002,.009),.002,.022))
    bits.block('ink',(.054,.26,.087),(.05,.002,.016))
    # Snag guard on the replacement. Other two have a blue-grey abraded lip.
    for j in range(3):
        theta=(j+.25)*tau/3+(.08 if b.i==REPLACEMENT_HOOD else 0)
        x,z=.181*cos(theta),.181*sin(theta)
        skin.block('new' if b.i==REPLACEMENT_HOOD else 'spline',(x,-.212,z),
                   (.013,.112,.036),(0,-theta,.225))
        bits.rod('glint',(x*1.04,-.204,z*1.04),(x*1.065,-.204,z*1.065),.008,8)
    # Depressions and short shadows in the retaining ring.
    for j in range(12):
        theta=tau*j/12.
        bits.y('bore',(.191*cos(theta),-.276,.191*sin(theta)),.004,.004,6)
    cover.finish()
    bits.finish()
    skin.finish()

def optic_glass(b):
    dome=Parts(b,b.head,'coated doublet')
    # Recessed dual range finder behind a common sunshade.
    for x,r in ((ACQUISITION,.023),(-.029,.085)):
        dome.turn('spline',x,0,[(-.145,r-.004),(-.157,r-.004),(-.159,r+.006),(-.148,r+.009)])
        dome.turn('filter',x,0,[(-.152,.001),(-.164,.001),(-.163,r*.36),
                                      (-.159,r*.77),(-.154,r),(-.15,r)])
    # Rear bail lands, 450 mm across the two cheeks.
    for sx,x in ((1,.202),(-1,-.228)):
        dome.block('alloy',(x,.222,.045),(.02,.043,.079))
        dome.x('bore',(x+sx*.009,.221,.042),.002,.014,14)
        dome.x('spline',(x+sx*.01,.221,.042),.001,.01,6)
        if sx<0:
            dome.block('spline',(-.21,.222,.045),(.024,.043,.079))
    dome.finish()

def plaited_sleeve():
    """Crossed metalized yarn. UV follows the loop, including under motion blur."""
    mat=shared._surface(PREFIX+'tinned braid','#BEB49E',.46,.39)
    nt=mat.node_tree
    p=nt.nodes['Principled BSDF']
    def new(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=x,y
        return n
    uv=new('TexCoord',-1260,0)
    w=[]
    for s in SIDES:
        phase=new('VectorMath',-1060,155*s)
        phase.operation='DOT_PRODUCT'
        phase.inputs[1].default_value=(tau*12,tau*s*122,0)
        nt.links.new(uv.outputs['UV'],phase.inputs[0])
        yarn=new('Math',-856,155*s)
        yarn.operation='SINE'
        nt.links.new(phase.outputs[1],yarn.inputs[0])
        w.append(yarn.outputs[0])
    overlap=new('Math',-655,-60)
    overlap.operation='MAXIMUM'
    nt.links.new(w[0],overlap.inputs[0])
    nt.links.new(w[1],overlap.inputs[1])
    diffuse=new('ValToRGB',-417,70)
    a,b=diffuse.color_ramp.elements
    a.position=.01
    b.position=.97
    a.color=shared.linear('#706856')
    b.color=shared.linear('#CDC4AF')
    nt.links.new(overlap.outputs[0],diffuse.inputs[0])
    nt.links.new(diffuse.outputs[0],p.inputs['Base Color'])
    bump=new('Bump',-202,-232)
    bump.inputs['Strength'].default_value=.22
    bump.inputs['Distance'].default_value=.00026
    nt.links.new(overlap.outputs[0],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])
    return mat

def route_uv(mesh,n):
    """Unroll the tube in arc length, winding once around each section."""
    texture=mesh.uv_layers.new(name=PREFIX+'sleeve')
    rings=[sum((v.co for v in mesh.vertices[j:j+n]),Vector(ZERO))/n
           for j in range(0,len(mesh.vertices),n)]
    s=[0.]
    for a,b in zip(rings,rings[1:]):
        s.append(s[-1]+(b-a).length)
    for poly in mesh.polygons:
        seam=max(i%n for i in poly.vertices)-min(i%n for i in poly.vertices)>1
        for k in poly.loop_indices:
            i,j=divmod(mesh.loops[k].vertex_index,n)
            texture.data[k].uv=(1. if j==0 and seam else j/n,s[i])


def signal_loop(b):
    """A preloaded, zero-g pigtail from the tracker to the fixed restraint.
    Solve the bow to keep the free span length constant at each sampled pose.
    Bake into absolute shape keys. The worker can seek to any frame directly.
    """
    t=Parts(b,b.head,'tracker takeoff')
    t.x('bore',(-.207,.128,.064),.016,.044,18)
    t.x('alloy',(-.23,.128,.064),.035,.034,8)
    t.x('boot',(-.252,.128,.064),.022,.023,16)
    t.finish()
    ax=b.head.animation_data.action.fcurves[0]
    def lead(g):
        angle=ax.evaluate(g)
        v=Vector(HEAD)+Euler((angle,0,0)).to_matrix() @ Vector((-.246,.128,.064))
        w=Vector((.162,1.255,.613))
        def bent(h):
            control_a=v+Vector((-h,0,.012))
            control_b=w+Vector((-.81*h,-.096,.125))
            points=[]
            for k in range(29):
                t=k/28
                u=1-t
                points.append(v*(u*u*u)+control_a*(3*t*u*u)+control_b*(3*t*t*u)+w*(t*t*t))
            return points
        lo,hi=.055,.45
        for step in range(12):
            h=.5*(lo+hi)
            points=bent(h)
            length=sum((q-p).length for p,q in zip(points,points[1:]))
            if length<LOOP_LENGTH[b.i]:
                lo=h
            else:
                hi=h
        wire=Parts(b,b.mobile,'braided return')
        wire.tube('braid',points,.015,10)
        return wire
    obj=lead(1).finish()
    route_uv(obj.data,10)
    first=obj.shape_key_add(name=PREFIX+'departure',from_mix=False)
    keys=obj.data.shape_keys
    keys.name=obj.name+' bow'
    keys.use_relative=False
    for g in (*range(1,base.STOP,4),base.STOP):
        pose=first
        if g!=1:
            pose=obj.shape_key_add(name=PREFIX+'bow %03d'%g,from_mix=False)
            xyz=lead(g).groups['braid'][0]
            pose.data.foreach_set('co',[a for p in xyz for a in p])
        pose.interpolation='KEY_LINEAR'
        keys.eval_time=pose.frame
        keys.keyframe_insert('eval_time',frame=g)
    for pt in keys.animation_data.action.fcurves[0].keyframe_points:
        pt.interpolation='LINEAR'

def cables(b):
    """Paired loom, saddle clips and alignment dowels at the junction box."""
    box=Parts(b,b.mobile,'encoder and route',.003)
    f=Parts(b,b.mobile,'instrument loom')
    box.case('graphite',(.402,1.337,.24),(.354,.216,.262),.039)
    box.case('spline',(.402,1.443,.25),(.319,.031,.212),.022)
    # Returned lengths are clamped in pairs on a formed bracket.
    box.plate('hardcoat',.195,.042,[(1.255,.318),(1.309,.322),(1.321,.484),
                                    (1.271,.617),(1.243,.605),(1.286,.477)])
    box.block('spline',(.242,1.295,.325),(.143,.044,.069))
    box.block('hardcoat',(.249,1.345,.455),(.026,.039,.205))
    upper=[(.152,1.25,.62),(.212,1.288,.584),(.263,1.344,.558),
           (.33,1.355,.512),(.357,1.352,.457),(.36,1.35,.39)]
    lower=[(.176,.94,.479),(.142,1.027,.47),(.117,1.154,.529),
           (.162,1.255,.556),(.211,1.287,.519),(.269,1.344,.492),
           (.358,1.4,.509),(.443,1.391,.455),(.461,1.35,.393)]
    f.meander('fibreglass',upper,.015)
    f.meander('rubber',lower,.013)
    f.y('spline',(.172,.942,.482),.063,.031,8)
    for j in range(2):
        x=.36+j*.101
        f.z('boot' if b.i==1 else 'ink',(x,1.35,.398),.069,.025)
        f.z('alloy',(x,1.35,.373),.035,.034,8)
        f.z('brass',(x,1.35,.393),.008,.027,12)
        for k in range(CLIPS_PER_FEED):
            p=(.162+.103*k,1.255+.089*k,.613-.055*k-.06*j)
            f.block('spline',p,(.025,.051,.053),(.025,.37,.58))
            f.z('nickel',(p[0]+.006,p[1],p[2]+.021),.019,.011,8)
    if b.i==3:
        f.meander('sleeve',[(.127,1.069,.487),(.117,1.154,.529),(.131,1.212,.557)],.021)
    box.finish()
    f.finish()
    signal_loop(b)

def inspection(b):
    face=Parts(b,b.mobile,'service plate',.002)
    f=Parts(b,b.mobile,'inspection target')
    x=-.433
    face.case('hardcoat',(x,1.215,.172),(.363,.428,.156),.031)
    face.block('sleeve',(x,1.219,.26),(.313,.329,.023))
    f.z('ink',(x,1.175,.275),.009,.104,32)
    f.z('ivory',(x,1.175,.28),.008,.071,32)
    f.z('ink',(x,1.175,.285),.008,.046,32)
    f.z('alloy',(x,1.175,.29),.006,.012,12)
    for s in SIDES:
        f.block('brass',(x+s*.13,1.12,.277),(.032,.08,.012))
        f.z('spline',(x+s*.13,1.12,.286),.018,.02,6)
        # The little lock washer folds over the head. One corner was bent
        # out of the way to get a socket wrench in.
        free=1.049 if b.i==1 and s==1 else 1.082
        f.plate('spline',x+s*.13,.033,[(1.069,.274),(1.086,.269),
                    (1.103,.269),(1.103,.278),(1.085,.28),
                    (free+.007,.319),(free,.319),(1.069,.288)])
    f.block('ink',(x,1.338,.274),(.224,.076,.008))
    class TextBuilder:
        p=PREFIX+b.name
        def _obj(self,label,data,c,parent):
            o=bpy.data.objects.new(self.p+' '+label,data)
            b.col.objects.link(o)
            o.location=c
            o.parent=b.mobile
            return o
    label=shared._type(TextBuilder(),'G '+b.name,(x,1.338,.2786),(0,0,1),(0,1,0),.062,b.m['ivory'])
    label.scale.x=b.hand  # keep the service letters legible in reflected bays
    face.finish()
    f.finish()

def raceways(b):
    """Power rack between the two ground strips on each rail.
    Both flanks ride in the captive shoe. Leave daylight between the ways.
    """
    f=Parts(b,b.fixed,'rack and contact runs')
    cap=Parts(b,b.mobile,'roller bearing caps')
    for s in SIDES:
        x=s*.388
        nose=1.23
        end=b.rear-.148
        pitch=(end-nose)/RACK_COUNT
        for j in range(RACK_COUNT):
            y=nose+pitch*j
            section=[(y,-.032),(y+.009,-.017),(y+.027,-.017),(y+.036,-.032)]
            f.plate('hardcoat' if j%13 in (1,5,9) else 'spline',x,.048,section)
            # Burnish only the forward-loaded flank, strongest at the hard stops.
            if j<6 or j>RACK_COUNT-6 or b.rng.random()<.22:
                f.plate('nickel',x+b.rng.uniform(-.003,.003),b.rng.uniform(.015,.038),
                        [(y+.001,-.029),(y+.008,-.017),(y+.009,-.019),(y+.003,-.029)])
        for t in SIDES:
            # Hardened strips and short uneven tracks, spaced by the bearing cage.
            cap.block('brass',(x+t*.054,1.226,-.016),(.038,.379,.012))
            cap.block('bore',(x+t*.055,1.226,-.015),(.047,.389,.007))
            for j in range(4):
                y=b.rng.uniform(1.36,2.37)
                l=b.rng.uniform(.061,.227)
                streak(f,'glint' if j%2 else 'spline',(x+t*b.rng.uniform(.041,.062),y,-.0222+j*.00002),
                       (b.rng.uniform(-.006,.006),1,0),(-1,0,0),l,b.rng.uniform(.002,.005),b.rng)
        # Two shallow motor cans, kept inside the foot during the full retraction.
        cap.x('graphite',(s*.531,1.281,-.268),.116,.084,28)
        cap.x('bore',(s*.59,1.281,-.268),.013,.073,28)
        cap.x('spline',(s*.596,1.281,-.268),.015,.061,24)
        cap.x('alloy',(s*.605,1.281,-.268),.013,.031,6)
        cap.x('ink',(s*.613,1.281,-.268),.007,.016,6)
        for j in range(5):
            a=j*tau/5+.25
            cap.x('ink',(s*.604,1.281+.046*cos(a),-.268+.046*sin(a)),.003,.006,8)
        cap.block('rubber',(x,1.425,-.016),(.152,.026,.012))
        cap.block('rubber',(x,1.02,-.016),(.152,.026,.012))
    f.finish()
    cap.finish()

def contact_marks(b):
    """Wear is directional. Keep it on the tools, stops and loaded surfaces."""
    stop=Parts(b,b.stops,'burnished flats and witness')
    cheek=Parts(b,b.mobile,'mating wear')
    tip=Parts(b,b.jaw,'crown rubs')
    r=b.rng
    for s in SIDES:
        x=s*EAR_X
        stop.z('bore',(x,.001,.637),.006,.066,28)
        stop.z('nickel',(x,.001,.642),.006,.061,28)
        # Only the servicing side has been taken off with an open spanner.
        if s==1:
            for t in SIDES:
                stop.block('glint',(x,.001+t*.0486,.647),(.041,.0016,.01))
            for j in range(3):
                stop.block('nickel',(x+.024+j*.004,.005,.6501),(.003,.042,.001),
                           (0,0,.3+.05*j))
        else:
            stop.block('sleeve',(x-.038,.002,.651),(.041,.009,.002),(0,0,.02*b.i))
        # Inspection lacquer broken at the washer line.
        stop.block('yellow',(x+.058,-.004,.646),(.018,.013,.004),(0,0,.071))
        stop.block('spline',(x-.014,.001,.651),(.004,.033,.002),(0,0,-.12))
        # Scars on a sliding rail cluster around where the wiper changes direction.
        for j in range(7):
            y=r.uniform(.172,.45)
            z=.574+r.uniform(-.026,.026)
            streak(stop,r.choice(('alloy','nickel','bore')),(s*(.70111+j*.000012),y,z),
                   (0,1,r.uniform(-.025,.018)),(0,0,s),r.uniform(.069,.179),r.uniform(.001,.005),r)
        for j in range(4):
            streak(stop,r.choice(('nickel','spline','bore')),(s*(.672+.006*j),.298,.61771+j*.00002),
                   (0,1,0),(-1,0,0),r.uniform(.117,.349),r.uniform(.001,.0037),r)
        # Tapered cover ends interrupted at two wipers, open sockets in each bolt.
        for y in (.599,.694,1.171,1.267):
            cheek.z('ink',(s*.68,y,.684),.004,.011,6)
        cheek.block('bore',(s*.681,.556,.656),(.063,.017,.023))
        cheek.block('nickel',(s*.681,.545,.656),(.057,.006,.015))
        cheek.block('bore',(s*.681,1.296,.664),(.055,.029,.017))
    # Fine irregular losses where the fork was handled. Narrow bright glances
    # either side of the yellow stripe, away from the normal line of contact.
    for s in SIDES:
        for j in range(8):
            y=r.uniform(-.098,.017)
            z=.284+(y+.131)*.2528
            streak(tip,r.choice(('nickel','glint','bore')),(s*(.126-r.uniform(.001,.015)),y,z+.001),
                   (r.uniform(-.18,.18),1,.2528),(-1,0,0),r.uniform(.024,.057),r.uniform(.001,.006),r)
        tip.x('bore',(s*.136,.09,.266),.008,.024,16)
        tip.x('spline',(s*.14,.09,.266),.009,.017,6)
    # Flush oiling port behind the handling stripe.
    tip.z('bore',(-.061,.081,.312),.015,.034,18)
    tip.z('nickel',(-.061,.081,.321),.009,.026,8)
    tip.z('ink',(-.061,.081,.326),.005,.014,6)
    stop.finish()
    cheek.finish()
    tip.finish()

def locks(b):
    """Split guides with an anti-backlash leaf behind the pivot."""
    a=Parts(b,b.jaw,'gate bearings')
    f=Parts(b,b.link,'circlips')
    for s in SIDES:
        a.plate('brass',s*.084,.015,[(-.282,-.254),(-.28,-.196),(-.18,-.196),
                                        (-.18,-.248),(-.205,-.259)])
        a.x('bore',(s*.108,.114,-.3925),.023,.052,20)
        a.x('spline',(s*.114,.114,-.3925),.019,.046,20)
        f.x('ink',(s*.165,.0,.0),.005,.016,6)
        f.x('bore',(s*.165,-.354,.0),.007,.015,6)
        f.x('brass',(s*.159,.0,.0),.006,.04,20)
    # A flat spring spans the cheek behind the seating pin.
    a.plate('spline',0,.062,[(.143,-.406),(.211,-.408),(.247,-.345),(.25,-.184),
                              (.235,-.166),(.228,-.336),(.203,-.393),(.144,-.394)])
    a.finish()
    f.finish()

def joints(b):
    """Visible guide surfaces, the dust shields and milled seats behind the stops."""
    f=Parts(b,b.mobile,'cap screws and shims')
    leaf=Parts(b,b.mobile,'keepers',.002)
    baseplate=Parts(b,b.fixed,'tail cleats')
    for s in SIDES:
        x=s*.68
        # Canted strip on the cap of the outboard stop.
        leaf.block('spline',(x,.901,.671),(.051,.33,.014),(.0,0,.009*s))
        for j in range(2):
            f.block('alloy',(x+s*.017,.812+j*.184,.678),(.012,.125,.002))
        f.block('bore',(x,.963,.678),(.036,.092,.004))
        # One repainted corner and one exposed earlier index.
        if s<0 and b.i!=1:
            for y in (.911,.933,.951):
                f.block('sleeve',(x,y,.681),(.024,.007,.003))
        else:
            f.block('sleeve',(x,.972,.681),(.023,.031,.003))
        for y,z in ((.94,.359),(1.19,.29)):
            f.x('bore',(s*.705,y,z),.006,.031,18)
            f.x('alloy',(s*.708,y,z),.01,.022,8)
            f.x('ink',(s*.714,y,z),.004,.011,6)
        # Slotted shield on the high cheek, set back from the optical axis.
        if s<0:
            leaf.plate('spline',-.211,.071,[(.441,.161),(.641,.329),(.809,.328),
                             (.793,.365),(.613,.363),(.436,.209)])
            for y in (.648,.771):
                f.z('bore',(-.212,y,.363),.014,.024,14)
                f.z('alloy',(-.212,y,.369),.01,.017,6)
            f.block('ink',(-.212,.71,.366),(.045,.053,.005))
        # A head with its washer set into the cast cheek of the backplate.
        x=s*.388
        baseplate.z('hardcoat',(x,b.rear-.075,.125),.052,.047,24)
        baseplate.z('bore',(x,b.rear-.075,.155),.014,.04,24)
        baseplate.z('alloy',(x,b.rear-.075,.162),.018,.032,8)
        baseplate.z('ink',(x,b.rear-.075,.172),.005,.015,6)
        # Pilot keys stop short of the moving pocket.
        baseplate.block('spline',(x,b.rear-.033,.201),(.269,.052,.023))
        for t in SIDES:
            baseplate.z('nickel',(x+t*.099,b.rear-.032,.216),.013,.017,10)
    # A removable lug above the accessible edge of the encoder.
    leaf.case('spline',(.402,1.411,.357),(.33,.069,.066),.016)
    for s in SIDES:
        f.z('alloy',(.402+s*.119,1.412,.394),.013,.018,8)
        f.z('ink',(.402+s*.119,1.412,.401),.005,.008,6)
    # A bent bonding braid curls over the landing flange. Its termination
    # is reachable without removing the tracker.
    points=[(.523,1.328,.364),(.557,1.341,.415),(.61,1.304,.448),
            (.637,1.23,.43),(.64,1.136,.397),(.652,1.10,.356)]
    f.meander('brass' if b.i==2 else 'alloy',points,.013)
    f.z('spline',(.524,1.328,.376),.029,.024,8)
    f.x('bore',(.645,1.1,.356),.014,.027,16)
    f.finish()
    leaf.finish()
    baseplate.finish()

def seams(b):
    # Varied closures on the replacement and two older tracking hoods.
    cap=Parts(b,b.head,'thermal seams')
    r=b.rng
    cap.case('rolled crest' if b.i==3 else 'alloy',(0,.204,0),(.415,.014,.388),.072)
    cap.case('spline',(0,.241,0),(.415,.012,.388),.075)
    for s in SIDES:
        for t in SIDES:
            x,z=s*.13,t*.158
            cap.y('alloy',(x,.252,z),.004,.019,16)
        cap.block('alloy',(s*.125,.165,.192),(.025,.052,.005),(.0,.03,.068*s))
        cap.z('spline',(s*.125,.178,.198),.012,.009,8)
    # Clamp pads on the focus collar. One of the originals has lost the
    # pale surface at the outermost corner.
    for i in range(5):
        a=.43+tau*i/5
        cap.rod('hardcoat',(.166*cos(a),-.121,.166*sin(a)),
                 (.181*cos(a),-.121,.181*sin(a)),.013,8)
        cap.rod('alloy',(.18*cos(a),-.121,.18*sin(a)),
                 (.186*cos(a),-.121,.186*sin(a)),.007,6)
    if b.i==1:
        cap.block('sleeve',(.067,.222,.1955),(.096,.029,.005),(0,0,.07))
        cap.block('bore',(.084,.224,.1982),(.042,.008,.001),(0,0,.07))
    for j in range(7):
        x=r.uniform(-.131,-.072)
        z=.2512+j*.000015
        streak(cap,r.choice(('sleeve','spline','nickel')),(x,z,.112+r.uniform(-.018,.02)),
               (.7,0,-.71),(-.71,0,-.7),r.uniform(.025,.068),r.uniform(.001,.004),r)
    cap.finish()


def build():
    col=bpy.data.collections.new('GUIDE')
    bpy.context.scene.collection.children.link(col)
    m=finishes()
    with base.timeline():
        for i in BAYS:
            b=Bay(col,m,i)
            ways(b)
            casting(b)
            stop_pads(b)
            hook(b)
            actuator(b)
            locking_dog(b)
            optic(b)
            jacket(b)
            optic_glass(b)
            inspection(b)
            raceways(b)
            contact_marks(b)
            locks(b)
            joints(b)
            seams(b)
            b.run()
            cables(b)
