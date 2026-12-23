"""Arms 1 and 2 of ML1. Parent geometry to the shared, animated arms.
For construction the last full bay is at station 0, kingpin at +end.
Forward is -Y. Carrier coordinates pass through Bridge.slide().
Only the static visual batches of 2 are superseded, after successful build.
"""
import math
from math import pi, tau, cos, sin
from random import Random
import bpy
from mathutils import Vector, Matrix
import base
import shared as s
from region_span_shop import X, Y, Z, Part, palette, rounded

SEED = 390211
BAYS = 6
W = .928
TOP, BOTTOM = .410, -1.422
OVERHANG = 1.59
END_GATE = -.39
PLATE = (1.248, .710, -.56)
SKEW = -.02618
CLAMP_FINISHES = ('warm','tin','zinc','cold')
SIDES = (-1,1)
TREAD_COUNT = 6
DECK_RIBS = 48
DECK_TIES = 97
TRAY_RUNS = 6
LEADS = 3
LEAD_SETBACK = .078
SCREEN_PITCH = .131
FEED_OFFSETS = (.492,.582,.672)
DUCT_LEVELS = (-.33,-.47,-.617,-.74,-.866)
DUCT_METALS = ('tin','iron','black','zinc','iron')
DUCT_STOP = .80
DUCT_ENTRY = 1.383
DUCT_PITCH = .114
PIPE_Y = (2.12,2.81,3.77,4.84,5.19,6.29)
GUIDE_CENTRES = (-.47,.47)
GUIDE_Z = -.221

class Bridge:
    def __init__(self, num, mats):
        self.arm=base.lut('Arm'+str(num))
        self.num=num
        self.coll=base.collection('SPAN')
        self.end=self.arm['length']-OVERHANG
        self.pitch=self.end/BAYS
        self.mats=mats
        self.rng=Random(SEED+num)
        # The spray crew and the fitter work independently. Do not reshuffle
        # the track of edge wear when a split pin is added.
        self.fasten=Random(SEED+71+num)
        self.parts=[]
        self.yaw=Matrix.Rotation(-self.arm['connected'],3,'Z')
        self.U,self.V=self.yaw@X,self.yaw@Y
    def shop(self,name,bevel=0,segments=1):
        result=Part(self,name,bevel,segments)
        self.parts.append(result)
        return result
    def slide(self,x,y,z):
        return self.yaw@Vector((x,y,z))-OVERHANG*Y
    def make(self):
        return [p.commit() for p in self.parts if p.faces]
    def finish(self):
        return self.rng.choice(CLAMP_FINISHES)

def head(b,p,where,axis,R=.019,m=None,detail=1):
    """Dull shank, turned washer, hex head with chamfered flats."""
    v=Vector(where)
    n=Vector(axis).normalized()
    m=m or b.finish()
    a=b.rng.random()*pi
    washer='zinc' if detail>=3 else 'tin'
    if p.name[5:] in ('Truss hardware','End diaphragm studs','Tie pins',
                       'Clevis studs','Shoe nuts','Guide hardware','Cap screws'):
        # The exposed fixings of the steelwork were originally overpainted.
        # Keep replacement nuts bare and avoid painting a moving surface.
        shade=b.fasten.random()
        if shade<.50:
            m=b.fasten.choice(('repair','red','weather','wine','flush'))
            washer=b.fasten.choice(('wine','oxide','red','repair'))
        elif shade<.70:
            m=b.fasten.choice(('oxide','pitted'))
            washer='pitted'
        elif m in ('wine','iron'):
            m=b.fasten.choice(CLAMP_FINISHES)
        if detail==1 and p.name in ('SPAN_Truss hardware','SPAN_Clevis studs'):
            R*=b.fasten.uniform(.974,1.026)
    if detail>=3:
        p.lathe(v,n,[(z*R,r*R) for z,r in ((-.037,1.22),(.001,1.31),
                (.154,1.31),(.206,1.26),(.226,1.17))],washer,28)
    elif detail>0:
        p.rod(v-.046*R*n,v+.24*R*n,1.31*R,washer,12)
    p.rod(v+(.19 if detail else -.065)*R*n,v+.94*R*n,R,m,6,a,.113*R if detail else 0,False)
    if detail>1:
        # Two turns and the slightly domed cut end of a stud.
        p.lathe(v,n,[(z*R,r*R) for z,r in ((.92,.50),(.96,.55),(1.0,.48),
                  (1.05,.55),(1.09,.48),(1.13,.54),(1.19,.44))],
                  m if m in ('repair','red','weather','wine','oxide','pitted','flush') else 'tin' if m=='warm' else 'zinc',22 if detail>=3 else 14)

def pivot(b):
    p=b.shop('Trunnion')
    z=-.41
    axis=Vector((0,b.end,z))
    p.rod(axis-1.37*Z,axis+1.37*Z,.405,'red',32)
    for i in SIDES:
        p.lathe(axis,i*Z,[(.556,.466),(.576,.52),(.762,.52),(.785,.548),
                   (.85,.548),(.86,.523)],'wine',32)
        p.rod(axis+i*.78*Z,axis+i*.841*Z,.557,'zinc',32,bevel=.005)
        for j in range(12):
            a=tau*j/12
            head(b,p,axis+i*.572*Z+.468*(X*cos(a)+Y*sin(a)),-i*Z,.023,'iron',0)
        for h in (z+.45,z-.49):
            p.bar((.2*i,b.end-.23,h),(.9*i,b.end-.52,h),.115,.184,'wine')
            p.bar((.2*i,b.end-.23,h),(.91*i,b.end-.11,h),.148,.184,'red')
            p.bar((.90*i,b.end-.50,h),(.90*i,b.end-.50,h+.34*(1 if h>z else -1)),
                  .134,.11,'wine')

def truss(b):
    """Rolled top & bottom flanges, narrower webs, staggered X angles."""
    p=b.shop('Rolled chords',.0028,2)
    t=b.shop('X lattice',.0018)
    jnt=b.shop('Splice plates',.0023)
    nuts=b.shop('Truss hardware')
    for side in SIDES:
        x=side*W
        for z in (BOTTOM,TOP):
            # Cut the lower lip back clear of the port-side jack clevis.
            relief=.268 if side<0 and z==TOP else 0.
            p.box((x,(b.end+relief)/2,z),(.026,b.end-relief,.193),
                  'red' if z<0 else 'weather')
            if relief:
                p.box((x,relief/2,.437),(.026,relief,.126),'red')
                p.box((x,relief/2,.377),(.182,relief,.015),'wine')
            for e in SIDES:
                start=relief if e<0 else 0.
                p.box((x,(b.end+start)/2,z+e*.092),(.182,b.end-start,.023),
                      'red' if e>0 else 'wine')
            for i in range(BAYS+1):
                y=b.pitch*i
                if relief and not i:
                    y=.432
                a=max(y-.041,.012)
                p.box((x+side*.04,a,z),(.064,.013,.168),'wine')
                jnt.box((side*1.027,y,z),(.022,.233,.227),
                        ('repair','red','flush','red','weather','red','repair')[i] if z>0 else
                        ('repair','flush','red','wine','red','red','repair')[i])
                if side<0 and not i and z==BOTTOM:
                    # The four studs appear on the outer diaphragm at this end.
                    continue
                for u in SIDES:
                    for v in SIDES:
                        head(b,nuts,(side*1.038,y+.065*u,z+.059*v),side*X,
                             .018,'zinc' if i<2 else 'tin',2 if i<2 else 1)
        for i in range(BAYS+1):
            y=i*b.pitch
            jog=side<0 and i==0
            x0=side*(1.088 if jog else W)
            # The thinner west diaphragm passes over the actuator clevis.
            # Carry the offset post up the extra 72 mm to seat against it.
            extra=.072 if jog else 0.
            centre=(BOTTOM+TOP+extra)*.5
            p.box((x0,y,centre),(.093,.1,TOP-BOTTOM-.192+extra),
                  ('flush','weather','red','repair','red','weather','red')[i])
            p.box((x0+.048*side,y,centre),(.012,.127,TOP-BOTTOM-.192+extra),
                  ('repair','weather','wine','wine','flush','wine','wine')[i])
            if jog:
                jnt.box((-1.099,.004,.378),(.124,.14,.017),'repair')
            if i==BAYS:
                continue
            for up in SIDES:
                a=Vector((x0+.043*side*up,y+.047,BOTTOM+.095 if up==1 else TOP-.095))
                c=Vector((x+.043*side*up,y+b.pitch-.047,TOP-.095 if up==1 else BOTTOM+.095))
                d=(c-a).normalized()
                v=d.cross(X).normalized()
                n=v.cross(d)*side
                # One leg of the angle faced outwards, web behind.
                width=.085 if up>0 else .064
                t.bar(a,c,.014,width,
                      ('red','weather','red','flush','repair','red')[i] if up>0 else
                      ('wine','repair','wine','red','wine','wine')[i],X)
                offset=n*-.019+v*(width*.5-.006)
                t.bar(a+offset,c+offset,.051,.012,
                      'edge' if up>0 and i<4 else 'wine',X)
    for i in range(BAYS+1):
        y=i*b.pitch
        p.box((0,y,BOTTOM+.051),(1.827,.114,.144),'wine')
        if i:
            t.box((0,y,TOP+.01),(1.827,.084,.075),'wine')
        if 0<i<BAYS:
            for side in SIDES:
                z=.452+.009*side
                t.bar((side*W,y,z),(-side*W,y+b.pitch,z),.019,.072,'red',Z)
            nuts.rod((0,y+b.pitch*.5,.43),(0,y+b.pitch*.5,.48),.018,'wine',12)
    # Diaphragms closing the offset front post into the two channels.
    for z in (BOTTOM,TOP):
        ht=.113 if z==TOP else .198
        cz=.441 if z==TOP else z
        jnt.box((-1.037,.006,cz),(.229,.172,ht),'wine')
        jnt.box((-1.148,.018,cz),(.023,.221,ht),'red')

def mesh_panels(b):
    mesh=b.shop('Woven guards')
    rim=b.shop('Guard returns',.002)
    # Two screens made of diamond wire behind both lines of angles, per L14.
    lo,hi=-.995,.021
    for side in SIDES:
        x=side*.829
        start=1.08 if side<0 else .96
        length=b.end-start
        h=hi-lo
        for v in SIDES:
            for i in range(-9,math.ceil(length/SCREEN_PITCH)+1):
                a=i*SCREEN_PITCH
                ya,yb=max(0.,a),min(length,a+h)
                if yb<=ya: continue
                z=lo if v>0 else hi
                mesh.bar((x+v*.002,ya+start,z+v*(ya-a)),
                         (x+v*.002,yb+start,z+v*(yb-a)),.005,.005,'iron',X)
        for z in (lo,hi):
            rim.box((x,(b.end+start)/2,z),(.034,length,.026),'wine')
        for y in [start]+[i*b.pitch for i in range(1,BAYS+1)]:
            rim.box((x,y,(lo+hi)*.5),(.021,.032,h),'oxide')
        for z in (-.642,.02):
            mesh.rod((side*.865,start,z),(side*.865,b.end,z),.021,'wine',10)
        for i in range(BAYS):
            y=(i+.5)*b.pitch
            rim.box((side*.908,y,-1.078),(.019,b.pitch-.004,.234),('repair','wine','wine','flush','wine','wine')[i])
            rim.box((side*.883,y,-.962),(.059,b.pitch-.004,.015),'red')

def floor(b):
    p=b.shop('Open floor')
    rim=b.shop('Tread angles',.0014)
    edge=b.shop('Tread wear')
    start=-.30
    L=b.end-start
    for i in range(DECK_RIBS):
        x=(i-(DECK_RIBS-1)/2)*.0355
        p.box((x,start+L/2,-1.204),(.006,L,.058),'deck' if i%4 else 'iron')
    for i in range(DECK_TIES):
        y=start+.015+i*(L-.03)/(DECK_TIES-1)
        p.box((0,y,-1.196),(1.726,.006,.032),'iron')
    # The two capping strips butt against the saddle shoes. Keep the last
    # few inches back until clear of the bolt holes and their short returns.
    for d in SIDES:
        rim.box((d*.855,start+L/2,-1.194),(.034,L,.106),'wine')
        rim.box((d*.851,(b.end+.341)/2,-1.143),(.056,b.end-.341,.013),'deck')
    for i in range(TREAD_COUNT):
        y=start+i*.291
        rim.box((0,y,-1.165),(1.32 if i==1 else 1.69,.052,.021),'deck')
        for j in range(6):
            x=b.rng.uniform(-.474,.408)
            u=b.rng.uniform(.027,.152)
            edge.box((x,y+b.rng.uniform(-.018,.017),-1.1544),(u,.004,.00063),
                     b.rng.choice(('wear','tin','iron')))
    rim.box((0,start,-1.242),(1.728,.026,.135),'wine')
    rim.box((0,start,-1.181),(1.728,.077,.014),'red')

def deck_bearers(b):
    """Transfer load from the jack braces to the kick plates and crossmembers.
    Support the bars at each transverse channel, leave daylight between them.
    """
    p=b.shop('Grate seats',.0015)
    h=b.shop('Landing clips')
    for i in range(BAYS+1):
        y=b.pitch*i
        p.box((0,y,-1.265),(1.755,.084,.069),'wine')
    for sgn in SIDES:
        x=.778*sgn
        # Bed under the forward brace and the heel under the comb.
        p.box((x,-.041,-1.169),(.238,.296,.015),'iron')
        p.box((x,.218,-1.15),(.205,.25,.054),'red')
        p.box((x,.218,-1.185),(.218,.262,.022),'wine')
        p.box((x,.042,-1.257),(.187,.488,.052),'iron')
        # Fore-and-aft floor stringer under the aft jack lug.
        p.box((sgn*.768,.81,-1.265),(.11,1.605,.068),'wine')
        p.box((sgn*.792,.966,-1.182),(.174,.241,.021),'iron')
        p.box((sgn*.792,.966,-1.211),(.199,.081,.041),'wine')
        p.box((x,.323,-1.15),(.207,.041,.035),'wine')
        for e in SIDES:
            head(b,h,(x+e*.071,.306,-1.123),Z,.012,'iron',1)
        # Steel saddle clips bridge adjacent bearing bars between the treads.
        for i in range(3):
            y=.153+.582*i
            t=Vector((.568*sgn,y,-1.173))
            p.box(t,(.053,.025,.006),'tin')
            p.box(t-.015*Z,(.016,.024,.033),'iron')
            head(b,h,t+.003*Z,Z,.007,'zinc',1)
    for j in range(TREAD_COUNT):
        y=-.30+j*.291
        for sg in SIDES:
            # Kept low so the grating does not turn into a ladder of bright dots.
            x=.513*sg
            h.rod((x,y,-1.168),(x,y,-1.153),.009,'iron',12,bevel=.001)
            for k in range(2):
                pos=Vector((b.rng.uniform(-.49,.396),y-.022+k*.041,-1.15443))
                nick(b,h,pos,X,Y,b.rng.uniform(.012,.067),.0033,
                     'tin' if sg>0 else 'iron')

def enamel_wear(b,c,u,v,n):
    """Rolled return. Chips on the handled corners and the downward marks
    left by condensation around two wet washers. All lengths in metres."""
    rim=b.shop('Rolled enamel edge')
    wear=b.shop('Washer marks')
    a=c+.0249*n
    for i in SIDES:
        if i<0:
            rim.rod(a-.0011*n+i*.266*u-.274*v,
                    a-.0011*n+i*.266*u+.274*v,.00245,'ivory',10)
        rim.rod(a-.0011*n-.264*u+i*.2815*v,
                a-.0011*n+.264*u+i*.2815*v,.00226,'ivory' if i>0 else 'salt',10)
    # Behind the folds the old zinc shows through. Place most of these
    # near the lower right corner where a wrench would have slipped.
    for i,j,num in [(-1,-1,13),(1,1,5),(1,-1,4)]:
        for k in range(num):
            dx=b.rng.random()
            q=a+.2625*i*u+.278*j*v
            if k%3:
                t,w=-i*u,-j*v
            else:
                w,t=-i*u,-j*v
            q+=dx**2*.115*t+b.rng.uniform(-.003,.006)*w
            length=b.rng.uniform(.006,.026)
            width=b.rng.uniform(.001,.007)
            nick(b,wear,q,t,w,length,width,b.rng.choice(('salt','salt','tin','stain')))
    # Unequal drips. Avoid the lettering.
    for i,j,dx,dz in [(-1,1,.0016,.117),(-1,1,.009,.063),(1,-1,-.001,.031),
                      (1,1,-.0035,.051),(1,1,.001,.086)]:
        q=a+(.214*i+dx)*u+(.229*j-.015)*v
        nick(b,wear,q,-Z,Y,dz,b.rng.uniform(.0014,.006),'salt')
        nick(b,wear,q-.002*Z+.00014*n,-Z,Y,dz*.62,.0014,'stain')
    for i,j in [(1,1),(-1,1),(1,-1)]:
        q=a+.214*i*u+.229*j*v
        pts=[]
        for k in range(19):
            theta=k*tau/19
            r=b.rng.uniform(.021,.028)
            pts.append((r*cos(theta),r*sin(theta)-.003))
        wear.prism(q+.00012*n,u,v,pts,.0005,'stain')
    # Tiny return over the metal back visible when the number turns edge-on.
    for i in SIDES:
        c1=c+i*.256*u
        rim.rod(c1-.014*n-.27*v,c1-.014*n+.27*v,.0044,'iron',10)
    for k in range(3):
        nick(b,wear,a-.198*u-.248*v+.017*u*k,u,v,.021,.0017,'salt')

def steel_ties(b):
    """The X members are two angles on opposite planes, bolted through
    compression sleeves. Deliberately hold the centre joins dark."""
    p=b.shop('Cross ties',.0018)
    h=b.shop('Tie pins')
    marks=b.shop('Scuffed angles')
    joint=b.shop('Field plate welds')
    for side in SIDES:
        n=side*X
        for i in range(1,BAYS):
            x0=(W+.056)*side
            centre=Vector((x0,(i+.5)*b.pitch,(BOTTOM+TOP)*.5))
            # Clipped corners follow the two legs of the diagonal.
            poly=[(-.074,-.019),(-.033,-.072),(.029,-.072),(.077,-.036),
                  (.077,.033),(.034,.072),(-.03,.072),(-.074,.034)]
            p.prism(centre,Y,Z,poly,.016,'wine' if i!=2 else 'repair')
            h.rod(centre-.099*n,centre-.012*n,.03,'iron',10)
            head(b,h,centre+.008*n,n,.017,'wine' if i%3 else 'tin',1)
        # At the centre of the first bay the number stays form part of the tie.
        for i in range(BAYS):
            a=Vector((side*(W+.043),b.pitch*(i+1)-.047,TOP-.095))
            c=Vector((side*((1.088 if side<0 and i==0 else W)+.043),
                         b.pitch*i+.047,BOTTOM+.095))
            along=(c-a).normalized()
            cross=along.cross(n).normalized()
            toward=cross.cross(along).normalized()
            edge=a+toward*.007+cross*.039
            for k in range(7 if side<0 else 2):
                q=edge+along*b.rng.uniform(.079,.576)
                t=b.rng.uniform(.008,.072)
                nick(b,marks,q,along,cross,t,.0048,b.rng.choice(
                    ('oxide','edge','edge','repair','wear')))
            # Drop the finish a little where the rain first hits the splice.
            for z in (TOP,BOTTOM):
                a=Vector((side*1.038,(i+1)*b.pitch,z))
                q=a-.115*Y+.107*Z
                nick(b,marks,q,Y,Z,b.rng.uniform(.034,.17),.005,'edge')
                v=Y+b.rng.uniform(-.1,.1)*Z
                nick(b,marks,a+.065*Y+.046*Z,-Z,v,b.rng.uniform(.022,.075),.004,'oxide')
            # Three clipped, slightly irregular stitch welds near the post.
            for z in (.116,.033,-.65):
                x=side*(W+.05)
                q=Vector((x,(i+1)*b.pitch-.064,z))
                welding(b,joint,q,q-Z*b.rng.uniform(.044,.085),.0051,'repair')
    # end cleats for the screen rails visible through and above the numeral
    for side in SIDES:
        x=side*.866
        start=1.08 if side<0 else .96
        for z in (.021,-.641):
            q=Vector((x,start,z))
            h.rod(q-.018*Y,q+.045*Y,.027,'red',16,bevel=.003)
            p.box(q+side*.022*X+.03*Y,(.084,.077,.055),'wine')
            head(b,h,q-.018*Y,-Y,.014,'tin')
        # Return the thin screen edging into the vertical frame on each side.
        p.bar((side*.83,start,.015),(side*.932,b.pitch,.165),.033,.036,'wine',X)


def number_plates(b):
    """Keep the original shared black numerals. Enamel just behind their plane."""
    p=b.shop('ID',.002,2)
    q=b.shop('Plaque stays',.0018)
    h=b.shop('Plaque nuts')
    for side in SIDES:
        c=Vector((PLATE[0]*side,PLATE[1],PLATE[2]))
        a=SKEW if side<0 else .002
        u=Y*cos(a)+Z*sin(a)
        v=-Y*sin(a)+Z*cos(a)
        normal=side*X
        q.box(c-.054*normal,(.456,.071,.083),'wine',u,v)
        q.box(c-.099*normal,(.088,.29,.081),'red',u,v)
        q.box(c-.168*normal,(.11,.1,.207),'oxide',u,v)
        for i in SIDES:
            q.box(c-.046*normal+i*.215*u,(.043,.496,.035),'zinc',u,v)
        p.box(c+.002*normal,(.544,.575,.027),'iron',u,v)
        p.box(c+.018*normal,(.54,.571,.0138),'plaquette',u,v)
        if side<0:
            enamel_wear(b,c,u,v,normal)
        for i in SIDES:
            for j in SIDES:
                pt=c+i*.214*u+j*.229*v
                h.rod(pt-.031*normal,pt-.009*normal,.023,'tin',16)
                h.rod(pt+.024*normal,pt+.025*normal,.022,'grease',18)
                head(b,h,pt+.025*normal,normal,.014,detail=2)
    # The narrow ID on top is separate, as seen in the arm 8 view.
    q.box((0,1.73,.518),(.694,.677,.055),'plaquette')
    for d in SIDES:
        q.box((.29*d,1.73,.463),(.046,.738,.068),'wine')

def front_gate(b):
    p=b.shop('Gate columns',.0032,2)
    q=b.shop('Gate web',.0017)
    r=b.shop('Bent rails')
    for side in SIDES:
        x=-1.099 if side<0 else .91
        for z in (BOTTOM,TOP):
            p.box((x,END_GATE*.5,z),(.099,.458,.091),'red')
        p.box((x,END_GATE,-.448),(.082,.088,1.91),'repair' if side<0 else 'red')
        p.box((x,END_GATE-.047,-.453),(.117,.012,1.892),'wine' if side<0 else 'flush')
        for e in SIDES:
            q.bar((x+.026*e,-.345,BOTTOM+.104 if e==-1 else TOP-.062),
                  (x+.026*e,-.042,TOP-.062 if e==-1 else BOTTOM+.104),
                  .037,.043,'wine' if e<0 else 'red',X)
        # Semicircular return welded to the flange. Leave the centre open.
        r.tube(rounded([(x,END_GATE,.48),(x,END_GATE,.691),
                        (x,.198,.691),(side*.933,.496,.691),
                        (side*.933,1.29,.691),(side*.933,1.29,.494)],.095,12),
               .033,'weather' if side<0 else 'red',24)
    p.box((-.095,END_GATE,BOTTOM),(2.087,.102,.104),'repair')
    p.box((-.095,END_GATE,-1.261),(2.087,.109,.124),'wine')

def keeper(b,p,centre,n,t,r=.022,turn=0.,spread=1.):
    """Shear pin with a retained washer and an opened cotter on the outside.
    n outward from the web. t is the side of the split.
    """
    c=Vector(centre)
    m=b.finish()
    p.rod(c-.003*n,c+.40*r*n,1.54*r,'iron',22,bevel=.002)
    p.rod(c+.35*r*n,c+1.13*r*n,1.26*r,m,24,bevel=.002)
    p.rod(c+.98*r*n,c+1.82*r*n,r,'zinc',24,bevel=.0025)
    p.rod(c+.38*r*n,c+.49*r*n,r*1.36,'grease',24,bevel=.0005)
    u=c+1.39*r*n
    t=Matrix.Rotation(turn,3,n)@t
    v=n.cross(t)
    scale=1.42*r
    coords=[(1.75,-.9*spread),(1.36,-.16),(-.78,-.09),(-.98,-.32),(-1.28,-.30),
            (-1.47,0),(-1.32,.25),(-1.14,.31),(-.76,.12),(1.22,.09),(1.63,.49*spread)]
    path=[u+scale*(i*v+j*t) for i,j in coords]
    p.tube(rounded(path,r*.35,4),r*.116,'dural',10)

def welding(b,p,a,c,r=.004,m='oxide'):
    """A small fillet laid along one edge, uneven after a second paint coat."""
    a,c=Vector(a),Vector(c)
    step=max(5,min(64,round((c-a).length/(r*1.8))))
    points=[a.lerp(c,i/step) for i in range(step+1)]
    radii=[r*b.rng.uniform(.83,1.18) for i in points]
    p.tube(points,radii,m,7)

def nick(b,p,at,u,v,length,width,m='wear'):
    """Irregular abrasion on a plane. u follows the edge that gets handled."""
    size=b.rng.randint(6,11)
    top=[]
    bottom=[]
    for i in range(size):
        f=i/(size-1)
        x=f*length
        g=width*(1-abs(.5-f)**2*3.8)
        top.append((x,g*b.rng.uniform(.13,.8)))
        bottom.append((x,-g*b.rng.uniform(.2,.68)))
    p.prism(at,u,v,top+bottom[::-1],.00118 if p.name.endswith('Jamb nicks') else .00062,m)

def grease_halo(b,p,at,u,v,r):
    pts=[]
    for j in range(21):
        t=tau*j/21
        s=r*b.rng.uniform(.81,1.04)
        pts.append((s*cos(t),s*sin(t)-.059*r))
    p.prism(at,u,v,pts,.00068,'damp')
    # The lower side stays wet longer. A crescent of iron oxide breaks
    # through the edge of the washer where it bit into paint.
    # Drain from different flats of the two washers. The lower drip breaks
    # short, above the turned edge of the plate, instead of hanging in air.
    long=at.z>.39 or -1.25<at.z<0.
    off=(-.0051 if long else .0083)*(1 if at.x<0 else -1)
    q=at-.021*v+off*u-.00012*Y
    run=b.rng.uniform(.016,.028) if long else b.rng.uniform(.007,.012)
    nick(b,p,q,-v+off*9*u,u,run,.0029 if long else .002,
         'damp' if long else 'oxide')
    nick(b,p,at-.019*v+.011*u,u,v,.005,.0021,'wear')

def gate_detail(b):
    """Welded front jambs with over-centre keeper links and hinge pins."""
    plate=b.shop('Gate shoes',.0021,2)
    bars=b.shop('Landing gussets',.0015)
    stud=b.shop('Clevis studs')
    bend=b.shop('Hand returns')
    marks=b.shop('Jamb nicks')
    beads=b.shop('Corner welds')
    for side in SIDES:
        x=-1.099 if side<0 else .91
        n=X*side
        # Bolted foot of each hoop, visible in silhouette above the gate.
        for y,x1,z in [(END_GATE,x,.508),(1.29,.933*side,.525)]:
            p=Vector((x1,y,z))
            plate.box(p-.009*Z,(.147,.145,.021),'red')
            bend.lathe(p,Z,[(0,.056),(.007,.056),(.014,.048),(.017,.045),
                       (.045,.045),(.048,.04),(.048,.031)],
                       'wine',24,smooth=[True,True,True,True,True,False])
            bend.rod(p+.022*Z,p+.032*Z,.0459,'repair',24,bevel=.0011)
            for dx in SIDES:
                for dy in SIDES:
                    head(b,stud,p+.05*dx*X+.05*dy*Y,Z,.011,'iron')
        # At the nearest corner an unequal-angle stiffener has been almost
        # rubbed through where a hand came down off the curved return.
        for lift in (.141,.189):
            a=Vector((x,END_GATE+lift,.691))
            bend.rod(a-.012*Y,a+.012*Y,.0356,'repair',24,bevel=.0015)
        for j in range(4):
            y=END_GATE+.126+j*.076
            a=b.rng.uniform(.24,1.09)
            v=n*cos(a)+Z*sin(a)
            q=n*sin(a)-Z*cos(a)
            nick(b,marks,Vector((x,y,.691))+.03268*v,Y,q,
                 b.rng.uniform(.012,.073),b.rng.uniform(.003,.006),
                 'wear' if j!=1 else 'zinc')
        for h in (-1.306,.441):
            upper=h>0
            c=Vector((x,END_GATE,h))
            dv=-Z if upper else Z
            # Outer fishplate and shorter inner gusset.
            for face in SIDES:
                o=c+n*face*.051
                poly=[(-.049,-.021),(.229,-.021),(.229,.04),(.068,.228),
                      (-.025,.228),(-.049,.204)]
                if face<0: poly=[(u*.65,v*.956) for u,v in poly]
                bars.prism(o,Y,dv,poly,.014,'red' if upper else 'wine')
                head(b,stud,o+.007*face*n+.02*Y+.033*dv,face*n,.015,'tin')
                head(b,stud,o+.007*face*n+.013*Y+.146*dv,face*n,.014,
                     'iron' if face<0 else 'warm')
                seam0=poly[3]
                seam1=poly[2]
                welding(b,beads,o+face*n*.005+seam0[0]*Y+seam0[1]*dv,
                        o+face*n*.005+seam1[0]*Y+seam1[1]*dv,.0036,'repair')
            # The folded return laps over the jamb.
            plate.box(c-.056*Y+.043*dv,(.139,.016,.199),'weather' if upper and side>0 else 'red' if upper else 'repair')
            for dd in (-.009,.103):
                loc=c-.064*Y+dv*dd
                if upper or side<0:
                    grease_halo(b,marks,loc,X,Z,.026)
                head(b,stud,loc,-Y,.017,detail=3)
        # A captive latch on the front face. Cast side cheeks around the
        # flat shank, with the brass pin axis through both cheeks.
        z=-.103 if side<0 else -.182
        a=Vector((x,END_GATE-.061,z))
        plate.box(a,(.126,.025,.318),'repair')
        for i in SIDES:
            t=a+i*.045*X
            poly=[(-.019,-.12),(.006,-.13),(.006,.112),(-.023,.108),
                  (-.063,.056),(-.063,-.036)]
            plate.prism(t,Y,Z,poly,.019,'red')
            stud.rod(t-.042*Y-.013*X,t-.042*Y+.013*X,.042,'wine',24,bevel=.002)
        for dz in (-.122,.131):
            head(b,stud,a-.012*Y+dz*Z,-Y,.016,'tin',3)
        centre=a-.042*Y
        stud.rod(centre-.068*n,centre+.072*n,.021,'dural',22,bevel=.002)
        stud.rod(centre-.071*n,centre-.055*n,.032,'warm',22,bevel=.0024)
        keeper(b,stud,centre+.058*n,n,Y,.021,.04 if side<0 else -.18)
        # The toggle is folded and safety-wired for the count.
        stud.rod(centre-.022*n,centre+.022*n,.037,'zinc',26,bevel=.003)
        plate.prism(centre,Y,Z,[(0,.023),(.018,.018),(.012,-.11),
                    (.046,-.172),(.046,-.223),(.023,-.235),(.008,-.217),
                    (.014,-.18),(-.016,-.123),(-.019,-.018)],
                    .035,'wine' if side>0 else 'red')
        p=centre-.209*Z+.023*Y
        stud.rod(p-.017*n,p+.02*n,.021,'red',20)
        stud.rod(p-.041*n,p+.045*n,.011,'tin',14)
        plate.box(p+.016*Y,(.086,.026,.063),'oxide')
        for i in SIDES:
            plate.box(p+.031*i*n,(.013,.044,.051),'tin')
        head(b,stud,p+.04*n,n,.015,'zinc',3)
        # Small stain under the catch, two uneven chips at the edge.
        for h in (-.37,.145,-.82):
            l=Vector((x+.041*side,END_GATE-.05305,h))
            nick(b,marks,l,-Z,X,.076,.006,'oxide')
        for i in range(17):
            t=Vector((x+.054*side,END_GATE-.05305,b.rng.uniform(-1.186,.294)))
            nick(b,marks,t,-Z,X,b.rng.uniform(.007,.072),b.rng.uniform(.001,.005),
                 b.rng.choice(['tin','wear','repair','wine','oxide']))
        # Pinned front jamb and side web have different repaint boundaries.
        for h in (-.51,-.93):
            p=Vector((x,END_GATE,h))
            plate.box(p-.048*Y,(.123,.014,.10),'wine')
            angle=.13 if h>-.8 else -.38
            keeper(b,stud,p-.055*Y,-Y,n,.0154,angle*side,
                   .9 if h>-.8 else 1.3)
        for i in SIDES:
            offset=.044*i*X-.043*Y
            welding(b,beads,Vector((x,END_GATE,-1.126))+offset,
                    Vector((x,END_GATE,.217))+offset,.0042,'red')
    # A retaining wire from the struck pin to a small drilled tab.
    p=Vector((-1.099,END_GATE-.103,-.103))
    o=p+Vector((-.064,.062,-.392))
    plate.box(o,(.03,.057,.033),'wine')
    stud.rod(o-.024*X,o+.017*X,.012,'tin',12)
    # Give the lanyard a slack belly and return round the eye.
    wire=[p+Vector((-.087,-.008,.038)),p+Vector((-.087,-.023,.048)),
          p+Vector((-.102,-.051,.028)),p+Vector((-.1,-.057,-.103)),
          p+Vector((-.117,-.023,-.307)),p+Vector((-.104,.04,-.417)),
          o+Vector((-.018,0,-.022)),o+Vector((-.018,.014,-.002)),
          o+Vector((-.018,0,.014)),o+Vector((-.019,-.022,-.003))]
    hoop=Part(b,'Pin lanyard',0,1)
    a=wire[0]
    pts=[q-a for q in rounded(wire,.031,8)]
    hoop.tube(pts,.00265,'warm',10)
    for pos in (18,36):
        # On the tangent beyond a return bend. The soft lead does not run
        # to a bare end where the clip pin is free to turn.
        lo,hi=pts[pos],pts[pos+1]
        if (hi-lo).length<.024:
            continue
        axis=(hi-lo).normalized()
        hoop.lathe(lo+.007*axis,axis,[(0,.0028),(.001,.0052),(.005,.0052),
                   (.007,.0042),(.009,.0052),(.014,.0052),(.015,.003)],
                   'tin' if pos==18 else 'iron',12)
        hoop.rod(lo+.018*axis,lo+.02*axis,.0056,'warm',10)
    ob=hoop.commit()
    ob.location=a-b.end*Y
    ob.rotation_mode='AXIS_ANGLE'
    ob.rotation_axis_angle=(0.,*(a-wire[-1]).normalized())
    load_response(b,ob,b.end-a.y,a.x,.059,.31,2)

def latch_finish(b):
    """Cut a groove on each end of the toggle roller. Offset the old grease
    tracks and the crescent scars swept out by a spanner on the keeper nut.
    """
    p=b.shop('Toggle rollers')
    h=b.shop('Latch seams')
    for side in SIDES:
        x=-1.099 if side<0 else .91
        z=-.103 if side<0 else -.182
        centre=Vector((x,END_GATE-.103,z))
        for i in SIDES:
            n=i*X
            p.lathe(centre,n,[(.017,.036),(.0185,.0385),(.0224,.0385),
                        (.0231,.035),(.024,.031)],'iron',28)
            p.rod(centre+.023*n,centre+.026*n,.028,'warm',26,bevel=.0009)
            p.rod(centre+.025*n,centre+.037*n,.023,'grease',24)
            a=centre+.054*n+.029*Y
            welding(b,h,a-.103*Z,a+.095*Z,.0041,'wine')
            # Abrasion along the crest of the cheek, following its cut profile.
            o=centre+.045*n-.021*Y+.056*Z
            path=(.040*Y+.052*Z).normalized()
            for k in range(4):
                t=o+.0082*n+path*b.rng.uniform(.003,.041)
                nick(b,h,t,path,n,b.rng.uniform(.004,.021),
                     b.rng.uniform(.001,.0029),'wear' if k==2 else 'repair')
            w=centre+.045*n-.021*Y-.025*Z
            nick(b,h,w+.008*n,Z,n,.069,.0028,'edge' if side==i else 'wine')
            # A thin squeeze of lubricant at each side of the trunnion.
            t=centre+.041*n-.042*Y
            nick(b,h,t+.0001*X,-Z,X,.012,.002,'grease')
        shoe=centre+.0295*Y
        for j in range(3):
            a=b.rng.uniform(.4,2.75)
            q=shoe+.131*Z
            r=.024+b.rng.uniform(-.001,.004)
            points=[]
            for k in range(12):
                t=a+.064*k
                points.append(q+r*(X*cos(t)+Z*sin(t)))
            h.tube(points,.00073,'wear' if j==1 else 'oxide',6)
        # Rust in a line left by the wet lower cleat after it was folded up.
        toe=centre+.05*Y-.235*Z
        for j in range(3):
            a=toe+(.022+.006*j)*side*X
            nick(b,h,a,-Z,X,b.rng.uniform(.017,.052),.004,'damp')
        for h0 in (-.51,-.93):
            a=Vector((x,END_GATE-.055,h0))
            for j in range(2):
                d=b.rng.uniform(-.011,.011)
                nick(b,h,a+d*X-.019*Z,-Z,X,.023,.004,'oxide')

def patches(b):
    """Field doublers with generous chamfered ends. Dirty rain lips."""
    p=b.shop('Field repairs',.0018,2)
    edge=b.shop('Rust and weld')
    for side,i,z in [(-1,1,-.222),(-1,3,-.87),(1,1,-.63)]:
        n=side*X
        c=Vector((side*(W+.060),b.pitch*i,z))
        poly=[(-.04,-.18),(.033,-.18),(.064,-.139),(.064,.183),
              (.039,.211),(-.043,.211),(-.066,.19),(-.066,-.14)]
        p.prism(c,Y,Z,poly,.016,'repair')
        for j,(y,dz) in enumerate(poly):
            a,g=poly[(j+1)%len(poly)]
            welding(b,edge,c-.006*n+y*Y+dz*Z,c-.006*n+a*Y+g*Z,.0061,'wine')
    for i in range(5):
        x=-1.0165
        y=1.24+i*b.pitch
        z=TOP-.1035
        p.box((x+.014,y,z+.001),(.032,.62,.015),'wine')
        for j in range(6):
            q=Vector((x-.0021,y+b.rng.uniform(-.285,.236),z+.001))
            nick(b,edge,q,Y,Z,b.rng.uniform(.021,.09),.008,'oxide')


def first_arm(b):
    """1 is only seen across the lagoon. Anchor the pipework in silhouette."""
    p=b.shop('Intertank returns')
    for side in SIDES:
        for z in (-1.19,.64):
            p.box((side*.926,.136,z),(.18,.43,.082),'wine')
        for y in (2.97,4.62,5.33):
            r=.176 if side==1 else .089
            p.rod((side*1.133,y,.55),(side*1.133,y+.102,.55),r,'tin',12)
        p.bar((side*.89,.44,-1.22),(side*.80,-.32,-.455),.1,.09,'wine')
        p.bar((side*.92,b.end-.3,-1.17),(side*.41,b.end,-.6),.122,.12,'wine')

def wrapping(b):
    """Spiral of replacement insulation. Uneven lap and a turned-under end."""
    p=b.shop('Repair wraps')
    h=b.shop('Rolled tape clips',.0012)
    for side in SIDES:
        x=side*1.133
        y0=3.84+.55*side
        p.rod((x,y0+.014,.32),(x,y0+.392,.32),.0682,'iron' if side<0 else 'tape',
              24,bevel=.0014)
        rows=[]
        turns=7.68 if side<0 else 7.38
        steps=math.ceil(36*turns)
        for j in range(steps+1):
            t=j/steps
            theta=(.63 if side<0 else .05)+t*tau*turns
            u=cos(theta)*X+sin(theta)*Z
            # Extra half-inch of overlap on the final turn.
            y=y0+.031+t*.349-.005*t**5
            c=Vector((x,y,.32))
            wrink=.00059*b.rng.uniform(-1.,1.)
            lr=.027+b.rng.uniform(-.0016,.0016)
            lead=-.0265+b.rng.uniform(-.0008,.0014)
            profile=[(.0666,lead),(.0725+wrink,lead),(.0738+wrink,lead+.003),
                     (.071,-.011),(.070+wrink,.013),(.0696,lr),(.0666,lr)]
            rows.append([c+r*u+s*Y for r,s in profile])
        p.rings(rows,'tin' if side<0 else 'lagging',smooth=True)
        for y in (y0+.019,y0+.38):
            drawband(b,p,h,Vector((x,y,.32)),Y,.074,'zinc' if side<0 else 'tin',True)

def heel_details(b):
    """Foot of each raking strut. Welds, tapering cleats and a web doubler."""
    p=b.shop('Sole plate returns',.002,2)
    q=b.shop('Heel fillets')
    h=b.shop('Shoe nuts')
    for j,x in enumerate(GUIDE_CENTRES):
        side=1 if j else -1
        sole=Vector((.778*side,-.041,-1.136))
        top=b.slide(x,1.486,GUIDE_Z-.205)
        axis=(top-sole).normalized()
        v=axis.cross(X).normalized()
        w=v.cross(axis).normalized()
        n=-v
        # Low strap on the front face, tapering to avoid a stress riser.
        c=sole+n*.072+axis*(.178 if j else .16)
        poly=[(-.072,-.085),(.071,-.085),(.071,.026),(.046,.076),(-.021,.084),(-.068,.065)]
        p.prism(c,w,axis,poly,.015,'wine' if j else 'repair')
        for k in SIDES:
            a=c+w*.043*k-.043*axis+.0075*n
            head(b,h,a,n,.0145,'zinc' if k==j else 'tin',2)
        head(b,h,c+.046*axis+.0075*n,n,.0135,'tin',2)
        for i in (0,2,3):
            u0,z0=poly[i]
            u1,z1=poly[i+1]
            welding(b,q,c+w*u0+axis*z0,c+w*u1+axis*z1,.0036,'wine')
        for k in SIDES:
            a=sole+n*.0655+axis*.289+k*.070*w
            nick(b,q,a,axis,w,b.rng.uniform(.042,.182),.0053,
                 'wear' if k>0 else 'wine')
        # The bent bearing has a tiny lip over the grating.
        t=sole+Z*.014-Y*.14
        p.box(t,(.223,.022,.041),'repair')
        welding(b,q,t-.096*X+.009*Y+.023*Z,t+.095*X+.009*Y+.023*Z,.0041,'oxide')
        for k in SIDES:
            head(b,h,t+k*.067*X-.011*Y,-Y,.011,'iron')
        # Removable diamond keeper on the light diagonal of the gate.
        x0=-1.099 if side<0 else .91
        pos=Vector((x0+.048*side,-.19,-.486))
        p.prism(pos,Y,Z,[(-.045,-.047),(.0,-.087),(.053,-.042),(.053,.068),
                         (.019,.086),(-.045,.048)],.017,'wine')
        h.rod(pos-.082*side*X,pos+side*.014*X,.023,'iron',18)
        head(b,h,pos+.013*side*X,side*X,.018,'tin',2)


def plumbing(b):
    tubes=b.shop('Service pipes')
    spacer=b.shop('Anchor clamps',.002)
    union=b.shop('Unions')
    # Twin offset pipes climb over each hinge, then fold in behind the yoke.
    y0=b.end
    for side in SIDES:
        x=side*1.133
        y0=b.end
        path=[(0,y0+side*.12,1.154),(.41*side,y0-.16,1.15),
              (x,y0-.68,.88),(x,y0-1.74,.88),(x,y0-2.74,.32),
              (x,1.91,.32),(x,1.34,.859),(x,1.14,.859),
              (side*.706,1.02,.859),(side*.706,.908,.788),(side*.706,.908,-.084)]
        tubes.tube(rounded(path,.185,10),.0668,'lagging' if side>0 else 'jacket',24)
        for i,y in enumerate(PIPE_Y):
            v=Vector((x,y,.32))
            m=CLAMP_FINISHES[(i+side)%4]
            tubes.lathe(v,Y,[(-.029,.066),(-.025,.077),(.026,.077),(.029,.066)],
                        m,24)
            spacer.box((x,y,.236),(.143,.058,.023),'wine')
            spacer.bar((x,y,.232),(side*.963,y,.041),.052,.06,'red')
            spacer.box((side*.952,y,.156),(.071,.056,.346),'wine')
        # A pair of bolted gasketed joints on each run.
        for y in (2.41,6.59):
            v=Vector((x,y,.32))
            for i in SIDES:
                union.lathe(v,i*Y,[(.004,.101),(.006,.106),(.023,.106),
                             (.026,.10),(.026,.077),(.038,.067)],'tin',24,
                             smooth=[False,True,False,False,True])
            union.rod(v-.005*Y,v+.005*Y,.101,'seal',24)
            for j in range(6):
                a=tau*(j+.22*side)/6
                u=v+.088*(X*cos(a)+Z*sin(a))
                head(b,union,u-.026*Y,-Y,.011,'zinc')
        tubes.rod((side*.706,.908,.048),(side*.706,.908,.174),.082,'iron',16)
        tubes.rod((side*.706,.908,.152),(side*.706,.908,.169),.086,'tin',16)
        # The instrument runs stay upstream of HOSES' rear comb.
        for j,f in enumerate(FEED_OFFSETS):
            xx=side*f
            zz=.559+.028*j
            endx=side*(.257+.14*j)
            tubes.tube(rounded([(xx,y0-.44,zz),(xx,1.58,zz),(endx,1.17,zz),
                        (endx,1.01,zz-.148),(endx,1.01,-.067)],.145),
                        .0355,('iron','black','tin')[j],14)
            tubes.rod((endx,1.01,.047),(endx,1.01,.122),.047,'tin',12)
        for j in range(1,BAYS):
            u=b.pitch*j
            spacer.box((side*.59,u,.685),(.421,.063,.04),'red')
            spacer.box((side*.59,u,.525),(.421,.063,.023),'wine')
            for x in (.385,.796):
                spacer.box((side*x,u,.565),(.031,.062,.241),'wine')
        # Clipped utility lines low inside the screen.
        for j,(z,m) in enumerate(zip(DUCT_LEVELS,DUCT_METALS)):
            x=side*.738
            h=DUCT_ENTRY+j*DUCT_PITCH
            tubes.tube(rounded([(x,y0-DUCT_STOP,z),(x,h,z),(x,h,-1.056)],.096),.041,m,12)
            for i in range(2,BAYS):
                y=i*b.pitch
                tubes.rod((x,y-.021,z),(x,y+.021,z),.048,'wine',10)
        for i in range(2,BAYS):
            spacer.box((side*.794,i*b.pitch,-.615),(.03,.063,.728),'wine')
    # Preserve the number visible from overhead and the original terminal box.
    spacer.box((-.19,2.73,.59),(.477,.687,.361),'iron')
    spacer.box((-.19,2.73,.785),(.494,.694,.034),'zinc')
    for j in range(3):
        x=-.29+.1*j
        tubes.rod((x,3.033,.583),(x,3.199,.583),.035,'tin',12)
        tubes.tube(rounded([(x,3.19,.583),(x,3.365,.583),(x,3.746,.356)],.112),
                   .025,'black',10)

def swivel(b):
    """An annular rotary manifold on the kingpin. Both fixed vertical stubs
    in the shared tower are inside it throughout the 73 degree stroke."""
    m=b.shop('Kingpin valve')
    t=b.shop('Terminal chests',.0025)
    c=Y*b.end
    m.lathe(c,Z,[(.887,.389),(.933,.482),(.961,.536),(1.03,.55),(1.052,.575),
                   (1.14,.575),(1.171,.55),(1.198,.529)],'wine',36,
                   smooth=[True,True,True,True,True,True,True])
    m.rod(c+1.016*Z,c+1.047*Z,.589,'tin',36,bevel=.006)
    m.rod(c+1.155*Z,c+1.159*Z,.583,'black',36)
    m.rod(c+1.167*Z,c+1.208*Z,.581,'red',36,bevel=.007)
    for i in range(16):
        a=tau*(i+.5)/16
        p=c+.515*(X*cos(a)+Y*sin(a))+1.208*Z
        head(b,m,p,Z,.017,'tin',0)
    for side in SIDES:
        end=b.end
        # Junctions just below the manifold. Cable entry through turned glands.
        t.box((.614*side,end-.353,.576),(.388,.196,.227),'wine')
        t.box((.614*side,end-.349,.693),(.404,.216,.016),'iron')
        t.box((.676*side,end-.35,.433),(.533,.11,.086),'red')
        # End the lower path inboard of the kingpin tie, above the walk.
        t.box((.712*side,end-DUCT_STOP+.078,-.603),(.219,.208,.746),'wine')
        t.box((.69*side,end-DUCT_STOP+.09,-.974),(.46,.179,.038),'red')
        t.box((.69*side,end-DUCT_STOP+.09,-.223),(.46,.179,.035),'red')
        for j,f in enumerate(FEED_OFFSETS):
            p=Vector((f*side,end-.445,.559+.028*j))
            m.rod(p,p-.053*Y,.045,'tin',10,bevel=.003)
            # Three different pad heights in each clamp.
            for i in range(1,BAYS):
                h=i*b.pitch
                hh=.559+.028*j
                m.rod((f*side,h-.031,hh),(f*side,h+.031,hh),.041,'seal',12)
                if j>0:
                    t.box((f*side,h,.531+.014*j),(.079,.052,.028*j),'red')
                if j<2:
                    t.box((f*side,h,.635+.014*j),(.077,.054,.075-.027*j),'wine')
        for j,z in enumerate(DUCT_LEVELS):
            p=Vector((side*.738,end-DUCT_STOP-.012,z))
            m.rod(p,p-.066*Y,.053,'iron' if j in (2,3) else 'zinc',10)
            q=Vector((side*.738,DUCT_ENTRY+j*DUCT_PITCH,-1.052))
            m.rod(q-.007*Z,q+.041*Z,.050,'iron',16,bevel=.002)
            m.rod(q+.014*Z,q+.034*Z,.055,'tin',6,smooth=False)
        stem=DUCT_ENTRY+(len(DUCT_LEVELS)-1)*DUCT_PITCH*.5
        t.box((side*.737,stem,-1.112),(.15,.602,.128),'wine')
        t.box((side*.737,stem,-1.056),(.165,.619,.018),'iron')
        t.box((side*.823,stem,-1.09),(.063,.059,.119),'red')
        # A shallow corner bracket below the main feed, visible at the root.
        p=Vector((side*1.133,end-1.18,.88))
        m.rod(p-.033*Y,p+.033*Y,.085,'wine',16)
        t.bar(p-Z*.071,(side*.93,end-1.18,.482),.061,.066,'red')
        t.bar(p-Z*.071,(side*.93,end-1.48,.482),.028,.041,'wine')
    # Fixed pipe run into the four-pole instrument box. Lid, flange and lugs.
    t.box((-.19,2.73,.751),(.498,.697,.016),'seal')
    for i in SIDES:
        for j in SIDES:
            p=Vector((-.19+.211*i,2.73+j*.315,.802))
            head(b,m,p,Z,.011,'tin')
    t.box((-.19,3.74,.375),(.396,.111,.147),'iron')
    t.bar((-.464,3.74,.365),(.448,3.74,.365),.054,.064,'wine')
    for x in (-.47,.47):
        t.box((x,3.74,.384),(.114,.153,.073),'wine')

def drawband(b,t,p,o,d,rad,metal,clasp=False):
    """Folded compression band with return lip, a small stainless buckle."""
    d=d.normalized()
    v=Z if abs(Z.dot(d))<.76 else -Y
    u=d.cross(v).normalized()
    v=u.cross(d)
    t.lathe(o,d,[(-.019,rad-.003),(-.016,rad+.002),
                 (-.013,rad+.003),(.012,rad+.003),(.016,rad+.001),
                 (.017,rad-.003)],metal,28,
                 smooth=[False,True,True,True,False])
    if clasp:
        pt=o+(rad+.005)*v
        p.box(pt,(.048,.035,.015),metal,u,d)
        t.rod(pt+.007*v-.021*u,pt+.007*v+.026*u,.008,'warm',12)
        t.rod(pt+.007*v+.024*u,pt+.007*v+.037*u,.009,'iron',6,smooth=False)

def jacketing(b):
    """Lapped joints in the raised lines, as seen across the cage in FMT02."""
    t=b.shop('Lagging seams')
    p=b.shop('Band latches',.0013)
    for side in SIDES:
        x=side*1.133
        bare=side<0
        # The last elbow is segmented, with the seam rolled back against the run.
        for a,c in [((x,1.91,.32),(x,1.34,.859)),
                    ((x,1.14,.859),(side*.706,1.02,.859)),
                    ((x,b.end-1.74,.88),(x,b.end-2.74,.32))]:
            start,stop=Vector(a),Vector(c)
            d=(stop-start).normalized()
            run=(stop-start).length
            S=start+.116*d
            length=run-.217
            t.lathe(S,d,[(0,.064),(.003,.068),(.006,.070),
                     (length-.007,.070),(length-.004,.069),(length,.065)],
                     'cold' if bare else 'lagging',26)
            drawband(b,t,p,S+.021*d,d,.070,'tin' if bare else 'warm',True)
            drawband(b,t,p,S+(length-.018)*d,d,.070,'zinc',False)
            if not bare:
                for i in range(3):
                    y=length*(.31+.17*i)
                    t.lathe(S+y*d,d,[(0,.069),(.002,.0714),(.009,.0704),
                             (.014,.069)],'lagging',24)
        a=Vector((side*.706,.908,.548))
        drawband(b,t,p,a,Z,.067,'warm',True)
        t.rod(a-.279*Z,a-.04*Z,.068,'zinc' if bare else 'lagging',24,bevel=.002)
        drawband(b,t,p,a-.266*Z,Z,.068,'tin',False)
        for j,y in enumerate(PIPE_Y):
            # Paired ears pick up the plate on the diagonal stays.
            v=Vector((x,y,.32))
            p.box(v-.081*Z,(.22,.064,.025),'wine')
            for i in SIDES:
                n=side*i*X
                p.box(v-.055*Z+n*.079,(.035,.05,.031),'wine')
                head(b,t,v-.036*Z+n*.079,Z,.009,'tin',1)
            p.box(v+.079*side*X-.06*Z,(.016,.084,.05),'wine')
        # Seal the instrument feeds into their end block.
        for j,xx in enumerate((.257,.397,.537)):
            v=Vector((side*xx,1.01,-.042))
            t.rod(v-.023*Z,v+.093*Z,.054,'iron',14,bevel=.002)
            t.rod(v+.001*Z,v+.035*Z,.058,'warm' if j==2 else 'tin',6,smooth=False)
            t.rod(v+.033*Z,v+.04*Z,.059,'black',18)
        # Light struts and a joist pick up the elevated terminal cabinet.
        for v in (.46,.68):
            p.box((side*v,1.327,.496),(.031,.027,.085),'wine')
        p.box((side*.58,1.327,.443),(.699,.057,.038),'wine')
    # Low pipe rack forward edge seated against bearer, with lugs only at ends.
    for side in SIDES:
        x=side*.776
        h=Vector((x+.003*side,.62,.022))
        p.box(h,(.118,.033,.196),'wine')
        for z in (-.049,.064):
            head(b,t,h-.0165*Y+z*Z,-Y,.015,'tin')
    for y in (2.47,2.93):
        p.box((0,y,.382),(1.836,.059,.069),'wine')


def underfloor(b):
    p=b.shop('Tray hangers',.002)
    tube=b.shop('Underslung bus')
    for x in (-.824,.824):
        p.box((x,b.end/2,-1.56),(.046,b.end-.28,.104),'wine')
    for i in range(BAYS+1):
        y=min(b.end-.13,max(.103,b.pitch*i))
        for side in SIDES:
            p.box((side*.835,y,-1.552),(.062,.059,.194),'red')
        p.box((0,y,-1.657),(1.734,.088,.043),'wine')
    for j in range(TRAY_RUNS):
        x=(j-2.5)*.245
        r=.049 if j in (2,5) else .038
        tube.tube(rounded([(x,b.end-.28,-1.25),(x,b.end-.28,-1.578),
                    (x,.355,-1.578),(x,.355,-1.25)],.148),r,
                    ('tin','black','iron','zinc','black','tin')[j],10)
        # Dressed through the floor in two six-way terminal boxes.
        for y in (.355,b.end-.28):
            tube.rod((x,y,-1.358),(x,y,-1.279),r+.008,'iron',12)
            tube.rod((x,y,-1.34),(x,y,-1.314),r+.016,'tin',6,smooth=False)
        for i in range(1,BAYS):
            y=b.pitch*i
            tube.rod((x,y-.031,-1.578),(x,y+.031,-1.578),r+.005,'seal',12)
            p.box((x,y,-1.628),(.134,.053,.021),'iron')
            tube.rod((x,y-.013,-1.578),(x,y+.013,-1.578),r+.007,'tin',12)
    for y in (.355,b.end-.28):
        p.box((0,y,-1.26),(1.524,.187,.059),'iron')
        p.box((0,y,-1.295),(1.54,.193,.017),'wine')
        for i in SIDES:
            p.box((.808*i,y,-1.28),(.109,.126,.102),'wine')

def fairleads(b):
    """A short offset plate, its rivets, and the outside of the lead clips."""
    h=b.shop('End diaphragm studs')
    t=b.shop('Strain collars')
    p=b.shop('Clamp cheeks',.0015,2)
    for height in (BOTTOM,.441):
        for k in SIDES:
            for side in SIDES:
                z=height+side*(.054 if height<0 else .027)
                q=Vector((-1.1595,.018+k*.063,z))
                head(b,h,q,-X,.017 if height<0 else .013,
                     'zinc' if side==1 else 'tin',2)
        q=Vector((-1.1585,.126,height-.021))
        welding(b,h,q,q+.052*Z,.0044,'oxide')
    for y in (.131,.131+b.pitch*2-.114):
        a=Vector((-1.097,y,-1.579))
        p.box(a,(.023,.089,.089),'wine')
        p.box(a-.011*X,(.007,.105,.048),'repair')
        head(b,h,a-.014*X,-X,.012,'tin')
        d=Y if y<1 else -Y
        for j in range(LEADS):
            c=Vector((-1.045+.058*j,y,-1.604))
            # Stepped compression fitting followed by a rubber bell.
            t.rod(c+.039*d,c+.054*d,.0275,'tin',6,smooth=False)
            t.lathe(c,d,[(.053,.024),(.056,.0258),(.061,.026),
                       (.064,.023),(.068,.023),(.081,.019)],
                       'black' if j!=1 else 'iron',14)
            for k in (.061,.069):
                t.rod(c+k*d,c+(k+.004)*d,.024,'black',12,bevel=.0008)

def carriage(b):
    """Guide sleeves stationary on Arm2. The service car pulls in along +V.
    Its rods traverse .37..1.48 plus .49 pull. The brass bush is bored through.
    """
    p=b.shop('Stop forgings',.0035,2)
    t=b.shop('Sleeve lining')
    c=b.shop('Bolster',.0035)
    h=b.shop('Guide hardware')
    # Low sill under the hose comb. HOSES supplies the comb itself.
    c.box((0,.72,-.124),(1.881,.144,.129),'wine')
    c.box((0,.927,-.103),(1.63,.394,.078),'iron')
    for side in SIDES:
        x=side*.7765
        c.box((x,.721,-.038),(.115,.176,.217),'red')
        c.bar((x,.72,-.18),(side*.793,.217,-1.153),.097,.132,'wine',X)
    for g,x in enumerate(GUIDE_CENTRES):
        v=b.slide(x,0,GUIDE_Z)
        u,d=b.U,b.V
        # Retraction stops differ on the two sides of the oblique gate.
        w=v+d*2.027
        p.box(w,(.193,.091,.198),'wine' if g else 'red',u,d)
        t.rod(w-.0565*d,w-.045*d,.069,'black',24)
        t.lathe(v,d,[(1.312,.05),(1.312,.076),(1.319,.079),(1.36,.079),
            (1.37,.072),(1.93,.072),(1.935,.077),(1.978,.077),
            (1.984,.054),(1.984,.05)],'tin',24,closed=True,
            smooth=[False,True,True,True,True,True,True,False,False,True])
        for y in (1.365,1.61,1.903):
            t.lathe(v+d*y,d,[(0,.068),(0,.074),(.009,.074),(.009,.068)],
                    'grease',24,closed=True,smooth=[False,True,False,True])
        for y in (1.41,1.826):
            t.lathe(v+d*y,d,[(0,.069),(0,.085),(.054,.085),(.054,.069)],
                    'wine',24,closed=True,smooth=[False,True,False,True])
            p.box(v+d*(y+.027)-Z*.085,(.172,.096,.046),'red',u,d)
        for e in SIDES:
            p.box(v+1.702*d+Z*(-.167+e*.045),(.169,.77,.016),'red',u,d)
        p.box(v+1.702*d-.167*Z,(.035,.77,.088),'wine',u,d)
        c.bar(w-.08*Z,(x*1.61,.97,-1.145),.097,.119,'wine',u)
        for side in SIDES:
            head(b,h,w-.046*d+.064*side*u+.063*Z,-d,.017,detail=2)


def saddle_details(b):
    cast=b.shop('Bearing castings',.0016,2)
    lips=b.shop('Glands')
    stud=b.shop('Cap screws')
    fillets=b.shop('Seat welds')
    u,d=b.U,b.V
    for j,x in enumerate(GUIDE_CENTRES):
        centre=b.slide(x,0.,GUIDE_Z)
        nose=centre+1.312*d
        # Face seal and replaceable bronze bearing. No leading face before
        # 1.26 m in the carrier rest frame (rear of pulled car is at 1.23).
        lips.lathe(nose,d,[(-.015,.045),(-.015,.052),(.004,.052),(.004,.045)],
                   'seal',32,closed=True,smooth=[False,True,False,True])
        lips.lathe(nose,d,[(-.012,.051),(-.015,.063),(-.012,.066),(.01,.066),
                   (.01,.051)],'warm',32,closed=True,smooth=[False,True,True,False,True])
        lips.lathe(nose,d,[(-.009,.064),(-.009,.092),(-.006,.096),(.011,.096),
                   (.013,.089),(.013,.071),(-.003,.071),(-.003,.064)],
                   'zinc',36,closed=True,smooth=[False,True,True,True,False,True,False,True])
        for i in range(6):
            f=tau*(i+.24)/6
            a=nose+.081*(cos(f)*u+sin(f)*Z)-.009*d
            head(b,stud,a,-d,.009,'tin')
        for y in (.036,.043):
            lips.lathe(nose+d*y,d,[(0,.077),(0,.08),(.002,.08),(.002,.077)],
                       'iron',24,closed=True,smooth=[False,True,False,True])
        # A bearing cap, lug pair and keeper ears on each side of the shaft.
        for k,station in enumerate((1.437,1.853)):
            c=centre+d*station
            cast.box(c-.107*Z,(.258,.097,.037),'red',u,d)
            cast.box(c-.128*Z,(.248,.094,.011),'wine',u,d)
            for i in SIDES:
                foot=c+i*.105*u
                cast.box(foot-.064*Z,(.047,.072,.049),'wine',u,d)
                cast.box(foot-.035*Z,(.051,.056,.015),'red',u,d)
                a=foot-.0275*Z
                head(b,stud,a,Z,.013,'zinc' if k==0 else 'tin',2)
                # A partial wall supporting the top half collar.
                cast.prism(c+i*.078*u,u*i,Z,[(-.014,-.102),(.019,-.102),
                      (.019,-.039),(.01,.018),(-.006,.037),(-.016,.004)],.051,'wine')
            t=c+.058*u+.059*Z
            n=(u+Z).normalized()
            stud.rod(t-.005*n,t+.013*n,.014,'tin',6,smooth=False)
            stud.lathe(t,n,[(.01,.009),(.019,.006),(.023,.009),(.026,.007),
                       (.028,.004)],'warm',12)
        # Seating plate under the long channel. A little grease squeezed
        # from the forward bearing, no row of regular dark dots.
        side=-1 if j==0 else 1
        q=nose+.058*d
        for r in range(9):
            phi=b.rng.uniform(3.75,5.2)
            w=u*cos(phi)+Z*sin(phi)
            t=u*sin(phi)-Z*cos(phi)
            nick(b,fillets,q+w*.0718,d,t,b.rng.uniform(.014,.032),.0035,'grease')
        # Retaining ears on the travel stop and a replaceable rubber insert.
        w=centre+2.027*d
        cast.box(w-.091*Z,(.227,.108,.029),'red',u,d)
        cast.box(w+.032*d,(.19,.031,.216),'wine',u,d)
        for i in SIDES:
            head(b,stud,w-.046*d+i*.064*u-.059*Z,-d,.013,'warm',2)
            head(b,stud,w+.047*d+i*.057*u+.057*Z,d,.013,'iron')
        # Tang and retaining screw on the front of the rail.
        tip=centre+1.317*d-.166*Z
        cheeks=[(-.077,-.048),(.077,-.048),(.095,-.024),
                (.095,.051),(-.095,.051),(-.095,-.024)]
        cast.prism(tip-.006*d,u,Z,cheeks,.018,'repair')
        for i in SIDES:
            a=tip-.015*d+(i*.053)*u
            head(b,stud,a,-d,.013,'tin',1)
        for v in (-1,1):
            welding(b,fillets,tip+v*.075*u+.017*d-.039*Z,
                tip+v*.075*u+.28*d-.039*Z,.004,'wine')
        # Heel seated on a welded sole plate on the deck crossmember.
        sole=Vector((.778*side,-.041,-1.138))
        cast.box(sole,(.234,.291,.052),'wine')
        cast.box(sole+.03*Z,(.217,.241,.016),'red')
        for f in SIDES:
            head(b,stud,sole+f*.084*X-.096*Y+.038*Z,Z,.014,'zinc',2)
        # Wrap the open diagonal in two angle flanges with a slim centre web.
        tipk=centre+d*1.486-.205*Z
        a=sole+.002*Z
        axis=(tipk-a).normalized()
        v=axis.cross(X).normalized()
        w=v.cross(axis).normalized()
        cast.bar(a,tipk,.034,.119,'wine',w)
        for k in SIDES:
            ofst=v*k*.055
            cast.bar(a+ofst,tipk+ofst,.15,.021,'rolled' if k<0 else 'red',w)
        # A real bearing plate spreads the load where the flat brace was cut.
        cast.box(tipk-.025*Z,(.192,.188,.032),'wine',u,d)
        cast.box(tipk-.007*Z,(.202,.177,.015),'red',u,d)
        for i in SIDES:
            q=tipk-.034*Z+.072*i*u
            cast.prism(q,d,Z,[(-.08,0),(.077,0),(.039,-.145),(-.031,-.144)],
                       .013,'red')
            head(b,stud,q+.007*i*u-.056*Z,i*u,.015,'warm')
            head(b,stud,q+.007*i*u-.108*Z,i*u,.014,'iron')
        # The aft brace lands in its own pocket, clear of the front one.
        cast.box((x*1.61,.97,-1.154),(.168,.227,.047),'wine')

def loom_under_car(b):
    """Control and bonding jumpers. The little brass sleeves are part of the
    rotating spans so that no clip can lift away from its jacket."""
    import sim
    p=b.shop('Continuity lugs',.002)
    q=b.shop('Eyelets')
    u,d=b.U,b.V
    for j in range(2):
        y0=1.698+.072*j
        z0=-.495
        o=b.slide(0.,y0,z0)
        for i in SIDES:
            t=b.slide(i*.411,y0,z0)
            p.box(t+.016*Z,(.082,.063,.084),'wine',u,d)
            q.rod(t-i*.036*u,t-i*.058*u,.024,'tin',14,bevel=.002)
            q.rod(t-i*.052*u,t-i*.068*u,.019,'black',14)
        A=b.slide(-.357,y0,z0)
        span=.714
        drop=(.098,.156)[j]
        chord=sim._catenary(span,0,span+8.*drop**2/(3.*span),29)
        path=[Vector((x,0,z)) for x,z in chord]
        cable=Part(b,'Car bond %i'%j,0,1)
        r=(.011,.008)[j]
        cable.tube(path,r,'black' if j==0 else 'iron',12)
        for k in (1,25):
            cable.rod(path[k],path[k+2],r+.0038,'warm',12,bevel=.001)
        ob=cable.commit()
        ob.location=A-Y*b.end
        ob.rotation_euler.z=-b.arm['connected']
        load_response(b,ob,b.end-o.y,o.x,.84*drop,.26,0)


def stop_services(b):
    """Twin narrow pressure lines and a recessed switch box at the west
    limit stop. Tube bends and straps deliberately grouped near the corners.
    """
    p=b.shop('Pilot brackets',.00125)
    t=b.shop('Pressure taps')
    h=b.shop('P clips')
    w=b.slide(-.47,2.027,GUIDE_Z)
    a=b.pitch*2
    # Removable four-screw cover with one bright replacement.
    c=Vector((-1.062,a,.027))
    p.box(c,(.128,.272,.249),'wine')
    p.box(c+.062*X,(.044,.326,.301),'wine')
    p.box(c-.066*X,(.009,.267,.23),'seal')
    p.box(c-.074*X,(.012,.285,.254),'iron')
    for u in SIDES:
        for v in SIDES:
            screw=c-X*.080+u*.116*Y+v*.1*Z
            head(b,h,screw,-X,.0098,'cold' if v==1 and u==1 else 'tin',1)
    # Pressed channel corrects for the offset between the last two uprights.
    for i in range(2):
        z=.067+.062*i
        x=-1.155-.028*i
        r=.012 if not i else .0095
        port=w-.087*b.U+(.024-i*.046)*b.V+(.03-i*.056)*Z
        bend=port-.111*b.U
        path=[port,bend,(bend.x,bend.y,z),(x,.494,z),(x,1.324,z),
              (-1.08-.024*i,1.633,z),(-1.08-.024*i,2.684,z),
              (-1.08-.024*i,2.793,z-.053),(-1.08-.024*i,a-.095,z-.053)]
        t.tube(rounded(path,.052,8),r,'zinc' if not i else 'iron',12)
        t.rod(port+.012*b.U,port-.042*b.U,.023,'tin',6,smooth=False)
        t.rod(port-.034*b.U,port-.055*b.U,.016,'warm',16,bevel=.002)
        t.rod(path[-1],Vector(path[-1])-.084*Y,.018,'tin',8,smooth=False)
        for y,pad in ((.705,.02),(1.261,.02),(1.724,.076),(2.47,.076)):
            x0=x if pad==.02 else -1.08-.024*i
            q=Vector((x0,y,z))
            h.rod(q-.017*Y,q+.017*Y,r+.004,'black',12,bevel=.00085)
            h.rod(q-.011*Y,q+.010*Y,r+.006,'tin',12)
            p.box(q+.019*X,(.014,.025,.025),'wine')
    for y,x in ((.705,-1.142),(1.261,-1.142),(1.724,-1.067),(2.47,-1.067)):
        p.box((x,y,.101),(.034,.029,.109),'wine')
        p.bar((x,y,.147),(-.975,y,.334),.027,.035,'wine')
        head(b,h,(x-.017,y,.099),-X,.008,'tin')
    # A skinny rubber-covered lead ducks down behind the second brace.
    v=Vector((-1.049,a+.12,-.026))
    t.rod(v,v+.066*Y,.019,'zinc',16)
    t.tube(rounded([v+.05*Y,v+.115*Y,v+.142*Y-.032*Z,
                 (-1.06,a+.161,-.311),(-1.053,a+.372,-.551),
                 (-1.054,a+.633,-.588),(-1.063,a+.71,-.555)],.095),.012,'black',12)
    # Terminal clamps the shield at the crossing instead of boring through it.
    tab=Vector((-1.033,a+.71,-.555))
    p.box(tab,(.109,.058,.073),'wine')
    h.rod(tab-.066*X,tab-.049*X,.027,'iron',12)
    head(b,h,tab-.063*X,-X,.015,'tin')
    # Folds of the switch box and the lip of the removable cover.
    p.box(c+.127*Z,(.159,.29,.009),'repair')
    p.box(c-.083*X+.111*Z,(.009,.232,.008),'tin')
    p.box(c-.083*X-.106*Z,(.008,.193,.008),'tin')


def cable_bend(obj,path):
    """In-plane load on the short retaining cable. Re-solve the hanging
    length in the tilted gravity field, then keep the two limits as shapes.
    Resample by length so ferrules stay on their own section of the cable.
    The first and last points remain in the eyes in every pose.
    """
    import numpy as np
    import sim
    keys=[]
    original=np.asarray([tuple(v) for v in path])
    segments=original[1:]-original[:-1]
    lengths=np.linalg.norm(segments,axis=1)
    arc=np.r_[0.,np.cumsum(lengths)]
    verts=np.empty((len(obj.data.vertices),3),'f')
    obj.data.vertices.foreach_get('co',verts.ravel())
    # Closest point on the straight intervals of the hanging line.
    intervals=(verts[:,None,:]-original[None,:-1,:])
    f=np.clip((intervals*segments).sum(-1)/(lengths**2),0.,1.)
    dist2=((intervals-f[:,:,None]*segments)**2).sum(axis=-1)
    idx=dist2.argmin(axis=1)
    t=f[np.arange(len(idx)),idx]
    basepoint=original[idx]+t[:,None]*segments[idx]
    r=verts-basepoint
    e=segments[idx]/lengths[idx,None]
    u=Vector((path[-1].x,path[-1].y,0)).normalized()
    obj.shape_key_add(name='SPAN_Resting wire')
    obj.data.shape_keys.name='SPAN_Cable curvature'
    for tilt in (-.18,.18):
        up=Z*cos(tilt)+u*sin(tilt)
        horizontal=u*cos(tilt)-Z*sin(tilt)
        d=path[-1].dot(horizontal)
        h=path[-1].dot(up)
        poly=sim._catenary(d,h,arc[-1],200)
        load=np.asarray([tuple(horizontal*x+up*y) for x,y in poly])
        samples=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(load,axis=0),axis=1))]
        new=np.stack([np.interp(arc/arc[-1],samples/samples[-1],channel)
                      for channel in load.T],axis=1)
        new[0],new[-1]=original[0],original[-1]
        # Rotate sections by the smallest angle between tangents. Blending
        # across the last few millimetres keeps the ring contacts stationary.
        delta=np.diff(new,axis=0)[idx]
        e1=delta/np.linalg.norm(delta,axis=1)[:,None]
        axis=np.cross(e,e1)
        h1=np.cross(axis,r)
        coord=new[idx]+t[:,None]*delta+r+h1+np.cross(axis,h1)/(1+(e*e1).sum(-1)[:,None])
        name='SPAN_Fall back' if tilt<0 else 'SPAN_Catch up'
        shape=obj.shape_key_add(name=name,from_mix=False)
        shape.data.foreach_set('co',np.asarray(coord,dtype='f').ravel())
        keys.append(shape)
    return u, keys

def load_response(b, obj, along, x0, radius, drag, axis, *, flex=None, air=0.):
    """Small-angle pendulum. Integrate gravity and the applied acceleration
    at the two hangers, including the centripetal term. Bake every frame.
    The whole slack span turns about its chord, preserving length at both eyes.
    """
    if base.shot_id()!='S2':
        return
    start=base.ARM_START[b.num-1]+.08
    duration=base.ARM_DURATION[b.num-1]-.08
    angle=b.arm['parked']-b.arm['connected']
    w=math.sqrt(9.81/radius)
    steps=8
    dt=1./(base.FPS*base.SLOW['S2']*steps)
    theta=vel=0.
    bend=rate_bend=0.
    if flex:
        unit,keys=cable_bend(obj,flex)
        resonance=math.sqrt(9.81/.113)
    gravity=9.81
    if axis==3:
        chord=Vector(obj.rotation_axis_angle[1:]).normalized()
        normal=chord.cross(-Z).normalized()
        gravity*=chord.cross(Z).length
        w=math.sqrt(gravity/radius)
    first=math.floor(base.frame_at(start))-2
    for frame in range(first,base.FRAMES['S2']+28):
        for k in range(steps):
            t=(base.time_at(frame)-(steps-k-.5)*dt-start)/duration
            acc=rate=forward=0.
            yaw=b.arm['connected'] if t<=0 else b.arm['parked']
            if 0<t<1:
                # Differentiate the exact shared.set_tower eased stroke.
                f=t*t*(3-2*t)
                df=6*t*(1-t)
                yaw=b.arm['connected']+angle*(f+.36*f*(1.-f))
                rate=angle*df*(1.36-.72*f)/duration
                alpha=angle*((6-12*t)*(1.36-.72*f)-.72*df*df)/duration**2
                ax=alpha*along-rate**2*x0
                ay=alpha*x0+rate**2*along
                if axis==3:
                    acc=-ax*normal.x-ay*normal.y
                    forward=ax*unit.x+ay*unit.y
                elif axis in (1,2):
                    acc=ax*(1. if axis==1 else -1.)
                else:
                    # The pins of these jumpers are along the canted U axis.
                    # Resolve the outward force along the guide direction.
                    acc=-ax*b.V.x-ay*b.V.y
            if air:
                # Horizontal relative flow normal to a long straight lead.
                # Drag per metre divided by the installed mass per metre.
                v=s.PAD_WIND[0]*cos(yaw)+s.PAD_WIND[1]*sin(yaw)-rate*along
                acc-=air*abs(v)*v
            if flex:
                rate_bend+=dt*((forward*cos(bend)-9.81*sin(bend))/.113
                               -2*.145*resonance*rate_bend)
                bend+=dt*rate_bend
            vel+=dt*((acc*cos(theta)-gravity*sin(theta))/radius-2*drag*w*vel)
            theta+=dt*vel
        if flex:
            for sign,key in zip((-1,1),keys):
                key.value=max(0.,min(1.,sign*bend/.18))
                key.keyframe_insert('value',frame=frame)
        if axis in (2,3):
            # The safety wire twists about the sloping line joining its eyes.
            obj.rotation_axis_angle[0]=theta
            obj.keyframe_insert('rotation_axis_angle',index=0,frame=frame)
        else:
            obj.rotation_euler[axis]=theta
            obj.keyframe_insert('rotation_euler',index=axis,frame=frame)
    obj.animation_data.action.name=obj.name+' loaded'
    if flex:
        obj.data.shape_keys.animation_data.action.name='SPAN_Gate pin settling'

def slack(b):
    """Three clipped leads under the deck. Tie sleeves move with their cable."""
    import sim
    p=b.shop('U clips',.0016,2)
    h=b.shop('Cable ferrules')
    eye_spacing=b.pitch*2-.114
    span=eye_spacing-2*LEAD_SETBACK
    y0=.131
    z0=-1.604
    for y in (y0,y0+eye_spacing):
        p.box((-.979,y,-1.542),(.277,.103,.045),'wine')
        p.box((-.986,y,-1.596),(.222,.083,.076),'iron')
        p.box((-.986,y,-1.636),(.228,.091,.012),'tin')
        for dx in (-.091,.091):
            head(b,h,(-.986+dx,y,-1.642),-Z,.012,'cold')
    for j in range(LEADS):
        x0=-1.045+.058*j
        r=(.019,.014,.016)[j]
        drop=(.207,.316,.151)[j]
        color=('black','tin','seal')[j]
        path=sim._catenary(span,0,span+8.*drop*drop/(3.*span),46)
        # Origin at the mount, pitch = 0. No object at this station drifts.
        q=Part(b,'Slack loom %02d'%(j+1),0,1)
        pts=[Vector((.0032*(z/drop)*(1-y/span),y,z)) for y,z in path]
        q.tube(pts,r,color,14)
        for idx in (1,44,7+j*2):
            a,c=pts[idx],pts[idx+1]
            u=c-a
            if idx in (1,44):
                q.rod(a+u*.19,a+u*.80,r+.003,'iron',14,bevel=.001)
                continue
            # Torn identification sleeve, with two fine wraps on the fat lead.
            start,stop=((.25,.85),(.31,.69),(.08,.82))[j]
            q.rod(a+u*start,a+u*stop,r+.0023,
                  'lagging' if j==0 else 'tape',18,bevel=.0007)
            if j==0:
                for d in (.28,.417):
                    q.rod(a+u*d,a+u*(d+.063),r+.0027,'tin',18)
        obj=q.commit()
        obj.location=(x0,y0+LEAD_SETBACK-b.end,z0)
        for y,d in ((y0,1),(y0+eye_spacing,-1)):
            v=Vector((x0,y,z0))
            h.rod(v-d*.06*Y,v+d*.048*Y,.026,'black',14,bevel=.004)
            h.rod(v-d*.069*Y,v-d*.042*Y,.025,'zinc',14,bevel=.003)
            h.tube(rounded([v-d*.061*Y,v-d*.126*Y,v-d*.169*Y+.085*Z,
                            (x0*.87,y-d*.163,-1.46)],.044),r,color,10)
        load_response(b,obj,b.end-y0-eye_spacing*.5,x0,.83*drop,.188+.045*j,1,
                      air=(.021,.036,.027)[j])


def build():
    mats=palette()
    low=Bridge(1,mats)
    b=Bridge(2,mats)
    first_arm(low)
    low.make()
    pivot(b)
    truss(b)
    steel_ties(b)
    mesh_panels(b)
    floor(b)
    front_gate(b)
    gate_detail(b)
    patches(b)
    number_plates(b)
    plumbing(b)
    wrapping(b)
    swivel(b)
    jacketing(b)
    underfloor(b)
    slack(b)
    carriage(b)
    saddle_details(b)
    stop_services(b)
    heel_details(b)
    loom_under_car(b)
    deck_bearers(b)
    fairleads(b)
    latch_finish(b)
    import region_span_fittings as plant
    plant.conduit(b)
    plant.pipe_work(b)
    plant.front_hardware(b)
    plant.cabinet(b)
    plant.rubs(b)
    plant.sill(b)
    plant.rotary(b)
    plant.bearing_marks(b)
    plant.retainers(b)
    import region_span_patinas
    region_span_patinas.apply(b,b.make())
    # After assembly, retire only the original static visual batches.
    # Preserve the three numeral curves, loops, moving carrier and every pivot.
    for obj in b.arm.children:
        # The carrier-facing 2 was tessellated with just five points per
        # arc. Keep the delivered typeface, text and black pigment in place.
        if obj.type=='FONT' and obj.name.startswith('BASE_P.L.Arm number') and obj.location.x<0:
            obj.data.resolution_u=24
            obj.data.render_resolution_u=24
        if ((obj.type=='MESH' and obj.name.startswith('BASE_P.L.Arm 2.')) or
            (obj.type=='CURVE' and obj.name.startswith('BASE_P.L.Insulated elbow'))):
            obj.hide_render=True
            obj.hide_set(True)
