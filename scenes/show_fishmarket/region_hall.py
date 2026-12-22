"""The First Weighing | HALL. All dimensions in metres. Built directly as small
batches of profiled stock and cast parts. Coordinates are world space, including
the coordinates used for weathering. No dependencies at render time.

Extension notes
  The aisle columns are base.POSTS[7:14]. Index 8 is closest, and 9
  stays behind the scale in S2. Alter the BILLS tuple to move a notice.
  Keep both the lattice spacing and the gusset locations on the same rule.
  Static parts are grouped by assembly, never joined across moving parts.
  The inventory in COUNTS is refreshed each time build() is run.
  All aperture, fastener and stock sizes below are metres, angles radians.
"""
import bpy
import base
from math import sin,cos,pi,tau,exp,tanh,atan2
from mathutils import Vector as V
from random import Random

# Separate sequences let one assembly change without re-dressing the next.
SEED = 781106
DRAINAGE_SEED = SEED + 71
FITTINGS_SEED = SEED + 186
PAPER_SEED = SEED + 119
PAINT_SEED = SEED + 337
CASTING_SEED = SEED + 718
BRACING_SEED = SEED + 907
BEADS_SEED = SEED + 1229
CORD_SEED = SEED + 1073
INK_SEED = SEED + 818

# Longitudinal counts are per side. The main spans come from base.POST_Y.
PANELS = 5                  # per half truss
NODE_FIRST = .058
NODE_SPACING = .94/PANELS
STUDS = 4                   # per plinth
HOOKS = 11                  # per purlin
BRACE_SPACING = .046        # distance from truss plane
PATCHED_FEET = (2,7,8,12)  # plus the separate split casting on column 9
EARTHED = (0,1,2,3,5,7,8,9,10,11,12,13)
WEB_REPAIRS = ((1,-.622),(1,-4.015),(2,-.715),(5,-4.066))
STAYS = ((0,1,1),(1,-1,1),(1,-1,-1),(1,1,1),(2,1,-1),(3,-1,1),(4,1,1),(5,1,-1))
SHEETS, WAVES, STEPS = 34,10,8   # per bank, per sheet, per corrugation
SLIPS = {0:{11,14,23},1:{7,8,10,16,20,27}}
REPLACED = {0:{9,15,29},1:{6,11,12,19,25}}
RIDGES, TROUGHS, CLIPS = 16,19,35
PITCH_X = (.16,.72,1.32,1.92,2.49,3.12,3.70,4.22)  # purlin rows from ridge

# Index into POSTS, top Z, azimuth from front, stock, paper width & height, tear.
BILLS=((8,1.758,-.19,0,.170,.271,True),(8,1.397,1.31,2,.14,.211,True),
       (8,.998,-1.07,4,.145,.201,True),(8,1.984,-1.58,3,.103,.091,True),
       (9,1.524,-.29,1,.164,.251,True),(9,1.282,-1.73,4,.124,.188,False),
       (9,.901,-.55,2,.11,.145,True),(10,1.967,-1.54,4,.133,.214,False),
       (10,1.492,.82,3,.119,.173,True),(11,1.234,-.76,0,.16,.221,True),
       (11,1.650,.14,2,.123,.194,False),(12,1.796,-1.6,1,.161,.225,False),
       (12,1.019,1.26,3,.101,.119,True),(13,1.353,.17,2,.163,.222,False),
       (13,1.644,-.81,4,.106,.173,True),(7,1.805,1.35,1,.173,.272,False),
       (7,1.316,-.71,3,.129,.235,True),
       (8,1.465,-.396,5,.125,.196,True),
       (9,1.067,-.093,5,.128,.194,True),
       (10,1.545,-.607,0,.129,.234,True),
       (9,1.579,-.843,3,.142,.214,True),
       (8,1.797,.923,4,.157,.218,True),
       (10,.897,-.632,2,.123,.18,True))

WEST,EAST,FRONT,BACK=base.ROOF_RECT
L=BACK-FRONT
CX,T,R,E=base.RIDGE_X,base.TIE_Z,base.RIDGE_Z,base.EAVE_Z
SLOPE=(R-E-.041)/(EAST-CX)
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
MATS={}
BATCH={}
COUNTS={}


# Mesh batches, profiles, spun stock and fasteners ---------------------


def count(tag,n=1):
    COUNTS[tag]=COUNTS.get(tag,0)+n


def surface(k,rgb,rough,metal=0):
    m=bpy.data.materials.new("HALL_"+k)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*rgb,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    MATS[k]=m
    return m


def materials():
    surface('bottle',(.053,.144,.108),.405,.27)
    surface('iron',(.105,.149,.134),.465,.335)
    surface('lead',(.284,.292,.281),.51,.49)
    surface('zinc',(.39,.41,.411),.38,.65)
    surface('soot',(.117,.129,.126),.53,.39)
    surface('oxide',(.23,.077,.034),.67,.15)
    surface('steel',(.211,.188,.132),.36,.68)
    surface('brine',(.049,.061,.06),.26,.47)
    surface('copper',(.182,.175,.098),.47,.59)


class Stock:
    """Components of one assembly, with material and smoothness per face."""
    def __init__(self,name):
        self.name="HALL_"+name
        self.v=[]; self.f=[]; self.slots={}; self.mi=[]; self.sm=[]
    def row(self,pts):
        i=len(self.v)
        self.v.extend(pts)
        return range(i,len(self.v))
    def face(self,k,ids,s=False):
        self.f.append(tuple(ids))
        self.mi.append(self.slots.setdefault(k,len(self.slots)))
        self.sm.append(s)
    def skin(self,k,a,b,s=False,closed=True):
        for j in range(0 if closed else 1,len(a)):
            self.face(k,(a[j-1],a[j],b[j],b[j-1]),s)
    def loft(self,k,rows,s=False,cap=True):
        a=None
        for row in rows:
            b=self.row(row)
            if a is None:
                if cap:self.face(k,reversed(b))
            else:self.skin(k,a,b,s)
            a=b
        if cap:self.face(k,a)
    def make(self):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for k in self.slots:me.materials.append(MATS[k])
        me.polygons.foreach_set('material_index',self.mi)
        me.polygons.foreach_set('use_smooth',self.sm)
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        coll.objects.link(ob)
        return ob


def group(name):
    if name not in BATCH:BATCH[name]=Stock(name)
    return BATCH[name]


def profile(g,k,a,b,poly,guide=Y):
    a,b=V(a),V(b)
    w=(b-a).normalized()
    v=w.cross(guide).normalized()
    u=v.cross(w)
    g.loft(k,([p+u*d+v*h for d,h in poly] for p in (a,b)))


def rect(w,h,r=0):
    w*=.5;h*=.5
    if r==0:return ((-w,-h),(w,-h),(w,h),(-w,h))
    r=min(w*.89,h*.89,r)
    return ((-w+r,-h),(w-r,-h),(w,-h+r),(w,h-r),(w-r,h),(-w+r,h),(-w,h-r),(-w,-h+r))


def beam(g,k,a,b,w,h,r=0,guide=Y):
    profile(g,k,a,b,rect(w,h,r),guide)


def box(g,k,p,d,r=0):
    a=V(p)
    beam(g,k,a-Z*(d[2]/2),a+Z*(d[2]/2),d[0],d[1],r,X)


def cast_square(g,k,p,span,height,chamfer,lip):
    """A short casting with a rolled lip at both the top and sole."""
    x,y,z=p
    rings=((0.,lip),(.42*lip,.33*lip),(lip,0.),
           (height-lip,0.),(height-.37*lip,.33*lip),(height,lip))
    g.loft(k,([(x+u,y+v,z+t) for u,v in rect(span-2*b,span-2*b,chamfer-b*.5)]
                for t,b in rings))


def section(g,k,a,b,w,h,f=.011,t=.008,guide=Y):
    w*=.5;h*=.5;t*=.5
    e=.002
    profile(g,k,a,b,[(-w+e,-h),(w-e,-h),(w,-h+e),(w,-h+f),(t+e,-h+f),(t,-h+f+e),
        (t,h-f-e),(t+e,h-f),(w,h-f),(w,h-e),(w-e,h),(-w+e,h),(-w,h-e),(-w,h-f),
        (-t-e,h-f),(-t,h-f-e),(-t,-h+f+e),(-t-e,-h+f),(-w,-h+f),(-w,-h+e)],guide)


def turned(g,k,p,axis,rz,n=12,smooth=True,angle=0,cap=True):
    p=V(p); w=V(axis).normalized()
    u=w.orthogonal().normalized()
    v=w.cross(u)
    circle=[u*cos(tau*i/n+angle)+v*sin(tau*i/n+angle) for i in range(n)]
    g.loft(k,([p+z*w+d*r for d in circle] for r,z in rz),smooth,cap)


def roundbar(g,k,a,b,r,n=8):
    turned(g,k,a,V(b)-V(a),((r,0),(r,(V(b)-V(a)).length)),n)


def rivet(g,p,n,rad=.014,k=None,through=0):
    if through:
        if n.y<0:
            count('rivets')
            turned(g,'soot',p,-n,[(rad*.57,0),(rad*.57,through)],6,True,cap=False)
    else:
        count('rivets')
    count('rivet heads')
    if k is None:k=rand.choice(('iron','bottle','steel','iron','oxide'))
    # Use one chamfer on the blind backs, where only a silhouette is seen.
    p=V(p)
    if through and (n.y>0 or p.y>9 or p.y<-5 or p.x<-4.6):
        turned(g,k,p,n,[(rad,-.001),(rad*.58,rad*.75)],6,True,rand.random())
    else:
        turned(g,k,p,n,[(rad,-.001),(rad*.94,rad*.38),(rad*.50,rad*.75)],7,True,rand.random())
    if through and n.y<0 and -.85<p.y<4 and -3.1<p.x<1.99 and rad>.010:
        seat_rivet(p,rad,k)


def bolt(g,p,n,r=.014,k='steel',tag='fishplate bolts'):
    splice=tag=='fishplate bolts'
    master=not splice or n.x+n.y<0
    if master:count(tag)
    if splice and master:
        length=.032 if abs(n.x)>.9 else .16
        turned(g,'iron',p,-n,[(r*.565,0),(r*.565,length)],6,True,cap=False)
    if rand.random()<.145:
        r*=rand.uniform(.87,1.14)
        k=rand.choice(('oxide','zinc','copper'))
        if master:count('odd bolts')
    turned(g,'soot',p,n,[(r*1.39,-.001),(r*1.32,.0035)],8)
    turned(g,k,p,n,[(r,.003),(r,.012),(r*.83,.014)],6,False,rand.random())


def plate(g,k,p,yaw,outline,t=.009):
    """Outline is (distance inboard, height above datum), thickness along Y."""
    # One rolled arris per side catches tungsten on a worn plate.
    c=V(p)
    cx=sum(u for u,v in outline)/len(outline)
    cz=sum(v for u,v in outline)/len(outline)
    g.loft(k,([c+Y*d*yaw+X*yaw*(cx+(u-cx)*a)+Z*(cz+(v-cz)*b) for u,v in outline]
         for d,a,b in ((t*.5,.984,.976),(t*.5-.0016,1,1),(-t*.5+.0016,1,1),(-t*.5,.984,.976))))



# Castings, roof spans and corrugations --------------------------------


def columns():
    for i,(x,y,z) in enumerate(base.POSTS):
        g=group('Pier_%02d'%i)
        p=V((x,y,z))
        k=POST_COAT.get(i,'bottle' if i%4 else 'iron')
        hidden=(i<=7 or i>=12)
        count('iron columns')
        turned(g,k,p,Z,[(.069,.23),(.066,.46),(.059,.51),(.055,1.28),(.051,2.57),(.055,T-.18),
              (.067,T-.11),(.076,T-.09),(.076,T-.052)],16 if hidden else 24)
        for h,r in ((.432,.069),(.491,.062),(2.54,.058),(2.589,.06),(T-.18,.064),(T-.114,.071)):
            turned(g,k,p,Z,[(r-.005,h-.012),(r+.003,h-.009),(r+.005,h-.004),(r+.005,h+.004),(r+.001,h+.009),(r-.008,h+.011)],10 if hidden else 20)
        cast_square(g,'iron',(x,y,T-.056),.157,.056,.009,.0032)
        count('foot castings')
        # Bitumen bedding stops short of the edge. Setting wedges protrude.
        box(g,'wet_casting',(x,y,.0036),(.266,.262,.0072),.021)
        cast_square(g,'wet_casting',(x,y,.006),.287,.052,.021,.0046)
        count('bitumen bedding pads')
        turned(g,'drained_iron',p,Z,[(.124,.056),(.12,.073),(.11,.082),(.095,.11),(.091,.137),(.085,.315),
            (.09,.34),(.105,.35),(.105,.371),(.095,.375),(.09,.396),(.069,.416),(.06,.43)],14 if hidden else 24)
        for a in range(STUDS):
            u=V((cos(a*tau/STUDS),sin(a*tau/STUDS),0))
            profile(g,'brine',p+.010*Z.cross(u),p-.010*Z.cross(u),[(.073,.235),(.075,.056),(.138,.056),(.136,.086),(.115,.1),(.096,.134)],u)
            q=p+(.105*u+.105*Z.cross(u))+Z*.057
            turned(g,'steel',q,Z,[(.026,0),(.026,.006)],10)
            square=(i+a*3)%23==0
            nut='oxide' if (i+a*11)%7==0 else 'soot'
            turned(g,nut,q,Z,[(.020,.005),(.020,.024),(.017,.027)],4 if square else 6,False,rand.random())
            height=.036+.009*sin(13.81*i+6.71*a)
            if (i,a)==(8,2):height=.027
            turned(g,'steel',q,Z,[(.011,.023),(.011,height-.001),(.009,height)],8)
            if i in (8,9,10) and height>.032:
                for thread in range(int((height-.029)/.003)):
                    t=.029+thread*.003
                    turned(g,'soot',q,Z,[(.011,t-.001),(.0119,t),(.011,t+.001)],8,True,cap=False)
                    count('exposed stud threads')
            count('foundation studs')
        side=1 if x<CX else -1
        for off in (-BRACE_SPACING,BRACE_SPACING):
            a=V((x+.045*side,y+off,2.646))
            b=V((x+.745*side,y+off,T+.01))
            beam(g,k,a,b,.034,.074,.003)
            count('knee braces')


def roof_z(x):
    return E+SLOPE*(EAST-CX-abs(x-CX))


def trusses():
    left,right=base.POST_X
    for i,y in enumerate(base.POST_Y):
        g=group('Lattice_%02d'%i)
        count('transverse roof trusses')
        lower_chord(g,y,left-.09,right+.09)
        for x in (left,right):
            section(g,'iron',(x,y,roof_z(x)-.135),(CX,y,roof_z(CX)-.135),.100,.102)
            for j in range(PANELS):
                a=x+(CX-x)*(NODE_FIRST+NODE_SPACING*j)
                b=x+(CX-x)*(NODE_FIRST+NODE_SPACING*(j+1))
                za,zb=(T+.123,roof_z(b)-.15) if j%2==0 else (roof_z(a)-.15,T+.123)
                for off in (-.024,.024):
                    beam(g,'bottle',(a,y+off,za),(b,y+off,zb),.027,.062,.002)
                count('lattice diagonals')
            for f in (NODE_FIRST+NODE_SPACING*j for j in range(1,PANELS,2)):
                xx=x+(CX-x)*f
                roundbar(g,'iron',(xx,y,T+.13),(xx,y,roof_z(xx)-.14),.018)
        section(g,'iron',(CX,y,T+.119),(CX,y,roof_z(CX)-.10),.09,.084,.008,.007)
    for h,side in enumerate((-1,1)):
        g=group('Purlins_%d'%h)
        for j,d in enumerate(PITCH_X):
            x=CX+side*d
            ht=roof_z(x)-.056
            section(g,'soot' if j%3 else 'iron',(x,FRONT,ht),(x,BACK,ht),.066,.082,.008,.006,-X+Z*side*SLOPE)
            count('longitudinal purlins')


def sheets():
    for h,side in enumerate((-1,1)):
        g=group('Corrugated_%d'%h)
        for j in range(SHEETS):
            k='zinc' if j in REPLACED[h] else rand.choice(('lead','lead','lead','lead','soot'))
            # Different repairs over the years. A GRP daylight below the
            # west ridge, then pale zinc and dull red galvanised stock.
            k={(0,11):'resin',(0,12):'fresh',(1,7):'fresh',
               (1,9):'ferric',(1,13):'fresh'}.get((h,j),k)
            slip=j in SLIPS[h]
            if slip:count('slipped or holed sheets')
            if k in ('zinc','resin','fresh','ferric'):count('replacement sheets')
            count('corrugated sheets')
            gap=(.057 if j==10 else .047) if slip else 0
            shift=rand.uniform(-.001,.002)
            n=STEPS*WAVES
            # Two skins, rolled edges, the seam opens up down-slope on displaced sheets.
            prev=None
            end=EAST-CX-rand.uniform(.002,.014)
            columns=(.008,.83,1.53,2.35,2.75,3.5,4.04,end) if slip else (.008,end)
            lap=[]; panel=[]
            for col,d in enumerate(columns):
                x=CX+side*d
                row=[]
                for l in range(n+1):
                    t=l/n
                    lip=max(0,1-t*8)**2
                    if slip:
                        opening=(.03,.51,.98,.42,.067,.21,.96,.67)[col]
                        if j%2==0:opening=(.13,.33,.64,.058,.08,.87,.39,.09)[col]
                    else:opening=0.
                    y=FRONT+(j+t)*L/SHEETS+gap*(1-t)**4*opening
                    if not slip and j:y-=.0045*lip
                    z=roof_z(x)+.0128*cos(tau*l/STEPS)+shift
                    if slip:z+=(.007-.027*opening)*lip
                    elif j:z+=.005*lip
                    row.append(V((x,y,z)))
                lap.append(row[0]);panel.append(row)
                a=g.row(row)
                b=g.row([pt+Z*.0019 for pt in row])
                if prev:
                    if side>0:
                        g.skin(k,prev[0],a,True,False)
                        g.skin(k,b,prev[1],True,False)
                    else:
                        g.skin(k,a,prev[0],True,False)
                        g.skin(k,prev[1],b,True,False)
                    for ix in (0,-1):
                        edge=(prev[0][ix],a[ix],b[ix],prev[1][ix])
                        g.face('oxide',edge if (ix==0)==(side>0) else reversed(edge))
                if col in (0,len(columns)-1):
                    if (col==0)==(side>0):g.skin(k,b,a,False,False)
                    else:g.skin(k,a,b,False,False)
                prev=a,b
            if (h and 7<=j<=17) or (not h and 10<=j<=15):
                fold_lap(lap,h,j,k,slip)
                sheet_repairs(panel,h,j)
        for j in range(RIDGES if h==1 else 0):
            count('ridge sections')
            pts=[(-.218,-.078),(-.21,-.088),(-.036,-.016),(0,-.008),(.034,-.016),(.21,-.088),(.218,-.078),
                 (.038,-.010),(0,0),(-.038,-.010)]
            profile(g,'zinc',(CX,FRONT+L*j/RIDGES,R),(CX,FRONT+L*(j+1)/RIDGES-.001,R),pts,-X)


def brackets():
    for i,(x,y,z) in enumerate(base.POSTS):
        g=group('Brackets')
        s=1 if x<CX else -1
        k='bottle' if i%4 else 'iron'
        p=V((x,y,0))
        # Cast spandrel with diminishing open eyes. Both edges are rolled over.
        for d,r in ((.203,.149),(.422,.074),(.535,.037)):
            c=p+X*(s*d)+Z*(T-r+.001)
            w=.043 if r>.05 else .031
            t=.017 if r>.05 else .012
            turned(g,k,c,Y,[(r-t,-w+.006),(r-t+.004,-w),(r,-w),(r,w),(r-t+.004,w),(r-t,w-.006),(r-t,-w+.006)],28 if r>.08 else 18,True,cap=False)
            count('cast spandrel eyes')
        box(g,'iron',(x+s*.038,y,2.854),(.057,.135,.545),.005)
        box(g,'bottle',(x+s*.36,y,T-.008),(.653,.134,.018),.003)
        for off in (-1,1):
            # flanged seats join the brace and the pier to the tie
            q=p+Y*(.067*off)
            plate(g,k,q,s,[(-.052,2.598),(.063,2.598),(.19,2.705),(.165,2.773),
                          (.086,2.755),(.065,2.788),(.046,2.809),(-.025,2.809),(-.052,2.765)])
            plate(g,k,q,s,[(.494,T-.102),(.54,T-.155),(.765,T-.01),(.765,T+.084),(.615,T+.084),(.61,T-.023)])
            for d,z in ((-.016,2.651),(.036,2.721),(.119,2.707),(.565,T-.094),(.637,T-.045),(.714,T+.041)):
                rivet(g,p+X*s*d+Z*z+Y*(.071*off),Y*off,.012,through=.142)
        # Cap plate between tie and column, with top and bottom fillets
        for h,r in ((T-.056,.075),(2.586,.062)):
            turned(g,'iron',p,Z,[(r-.003,h-.013),(r+.004,h-.008),(r+.004,h+.006),(r-.002,h+.011)],20)


def gussets():
    """Structural rivets run through both channels. Front and back heads are counted as a pair below."""
    for iy,y in enumerate(base.POST_Y):
        g=group('Gussets_%02d'%iy)
        for s,x in zip((1,-1),base.POST_X):
            for j in range(PANELS):
                d=(CX-x)*s*(NODE_FIRST+NODE_SPACING*j)
                a=x+d*s
                low=j%2==0
                z=T if low else roof_z(a)-.08
                if j==0:
                    shape=[(-.345,.005),(.254,.005),(.28,.175),(.205,.232),(-.152,.123),(-.345,.121)]
                    pins=((- .29,.065),(-.204,.065),(-.097,.065),(.055,.065),(.166,.065),(.207,.157))
                elif low:
                    shape=[(-.237,.014),(.237,.014),(.222,.124),(.125,.254),(-.105,.254),(-.22,.124)]
                    pins=((- .164,.062),(-.048,.062),(.062,.062),(.171,.062),(-.086,.177),(.065,.177))
                else:
                    shape=[(-.202,-.174),(-.071,-.265),(.069,-.237),(.199,-.055),(.198,.058),(-.202,-.078)]
                    pins=((- .148,-.115),(-.035,-.08),(.095,-.038),(.027,-.147),(-.068,-.193))
                for face in (-1,1):
                    offset=.0695 if low else .0525
                    p=V((a,y+offset*face,z))
                    mix=('iron','bottle','lead','soot','iron','bottle','iron','iron','iron','iron')
                    coat=mix[(j*3+iy*7+s*5+5)%len(mix)] if j else 'bottle'
                    if iy==1 and s==-1 and j==2:coat='iron'
                    plate(g,coat,p,s,shape)
                    count('gusset plates')
                    for dx,dz in pins:
                        rivet(g,p+X*(dx*s)+Z*dz+Y*(face*.004),face*Y,rand.uniform(.012,.015),through=2*offset+.008)
                if low:
                    # Through-packers between the flanges under plates
                    box(g,'soot',(a,y,z+.068),(.31,.128,.106),.003)
                else:
                    # Side of vertical tie-rod held in a socket at the upper chord.
                    turned(g,'steel',(a,y,z-.204),-Z,[(.027,0),(.026,.127),(.031,.13),(.031,.152)],10)
                    turned(g,'bottle',(a,y,T+.134),Z,[(.044,0),(.044,.022),(.029,.026),(.025,.10)],10)
                    bolt(g,(a,y,T+.234),Z,.026,'iron','tension nuts')
                    count('tie rod sockets',2)
        for face in (-1,1):
            for z,mirror in ((T,1),(roof_z(CX)-.09,-1)):
                p=V((CX,y+.070*face,z))
                outline=[(-.222,.007),(.222,.007),(.218,.138),(.063,.31),(-.063,.31),(-.22,.138)]
                if mirror<0:outline=[(a,-b) for a,b in reversed(outline)]
                plate(g,'iron',p,1,outline)
                count('gusset plates')
                for d,h in ((-.15,.070),(0,.07),(.15,.070),(-.054,.157),(.054,.157),(0,.258)):
                    rivet(g,p+X*d+Z*h*mirror+Y*.004*face,Y*face,.015,through=.148)
        # Keep the tops of the RIG rails clear. The lower flange is relieved at each seat.
        for x in base.LAMP_X:
            for side in (-1,1):
                box(g,'iron',(x+side*.073,y,T+.020),(.023,.124,.018),.002)
                for f in (-1,1):
                    rivet(g,(x+side*.073,y+.061*f,T+.022),Y*f,.009,'steel',through=.122)


def stringers():
    """Outboard continuous eaves channels and bolted scarf joints."""
    for h,x in enumerate(base.POST_X):
        sign=h*2-1
        g=group('Fishplates_%d'%h)
        x+=.088*sign
        z=T+.071
        seams=[y+rand.uniform(-.99,-.48) for y in base.POST_Y[1:]]
        for a,b in zip([FRONT]+seams,seams+[BACK]):
            start=len(g.v)
            section(g,'iron',(x,a+.001,z),(x,b-.001,z),.083,.135,.011,.009,X)
            # Matching bias cut on each side of the kerf. The terminal
            # cuts at the gables remain square.
            for vertex in g.v[start:]:
                if FRONT+.05<vertex.y<BACK-.05:
                    vertex.y+=.64*(vertex.z-z)
        for j,y in enumerate(seams):
            count('scarf junctions')
            for face in (-1,1):
                # Corner cut fishplate, two rows of six hexes
                cx=x+face*.01
                profile(g,'soot' if j%2 else 'oxide',(cx-.006,y,z),(cx+.006,y,z),rect(.519,.105,.016))
                if face==1:count('splice plate pairs')
                for i in (-.215,-.138,-.063,.063,.138,.215):
                    for o in [-.025,.025]:
                        bolt(g,(cx+face*.006,y+i,z+o),X*face,.012,'iron')
            box(g,'iron',(x,y,z+.073),(.077,.34,.012),.004)
        for y in base.POST_Y:
            for side in (-1,1):
                box(g,'bottle',(x,y+side*.076,z),(.078,.012,.116),.003)
        # Additional flitch plates over damaged upper webs
    for iy,x in WEB_REPAIRS:
        g=group('Patches')
        y=base.POST_Y[iy]
        count('bolted repairs')
        for f in (-1,1):
            a=V((x,y+.074*f,T+.069))
            k='oxide' if iy==1 and x<-1 else 'soot'
            plate(g,k,a,1,rect(.407,.133,.021),.012)
            for u in (-.154,-.066,.066,.154):
                for v in (-.029,.029):
                    bolt(g,a+X*u+Z*v+Y*.006*f,Y*f,.013)


def roof_hooks():
    """Galvanised J hooks around lower purlin flange."""
    g=group('Roof_dogs')
    for side in (-1,1):
        up=V((side*SLOPE,0,1)).normalized()
        along=up.cross(Y)
        for j,d in enumerate(PITCH_X):
            x=CX+side*d
            for n in range(HOOKS):
                y=FRONT+.51+n*(L-1.18)/(HOOKS-1)+rand.uniform(-.15,.15)
                c=V((x,y,roof_z(x)-.056))
                path=[c+along*u+up*v for u,v in ((.044,.05),(.044,-.048),(.021,-.055),(-.009,-.049))]
                for a,b in zip(path,path[1:]):roundbar(g,'steel',a,b,.006,6)
                turned(g,'soot',path[1],-up,[(.011,0),(.011,.011)],6,False)
                count('roof hooks')


def lower_chord(g,y,x0,x1):
    """The rail sockets relieve just the bottom of the flange at each
    LAMP_X. Top plate and web continue uninterrupted between the posts."""
    profile(g,'bottle',(x0,y,T),(x1,y,T),[
        (-.0055,.0107),(.0055,.0107),(.004,.014),(.004,.122),(.006,.125),
        (.0685,.125),(.0685,.134),(.0665,.136),(-.0665,.136),(-.0685,.134),
        (-.0685,.125),(-.006,.125),(-.004,.122),(-.004,.014)])
    start=x0
    for x in (*base.LAMP_X,x1+.047):
        beam(g,'bottle',(start,y,T+.0055),(x-.047,y,T+.0055),.137,.011,.002)
        if x<x1:
            count('rail seats')
            # upper part of the inset, 11 mm above the underside
            box(g,'soot',(x,y,T+.014),(.094,.132,.006),.002)
        start=x+.047


def wind_rods():
    """Rigid diagonal stays very close to the pitched steel, in alternate
    bays. Each has a threaded straining screw with an open clevis body."""
    g=group('Wind_stays')
    for bay,s,reverse in STAYS:
        y1,y2=base.POST_Y[bay:bay+2]
        x1=CX+.45*s
        x2=CX+3.94*s
        if reverse<0:x2,x1=x1,x2
        bearing=-.147+.014*reverse
        p=V((x1,y1+.067,roof_z(x1)+bearing))
        q=V((x2,y2-.067,roof_z(x2)+bearing))
        axis=(q-p).normalized()
        normal=V((s*SLOPE,0,1)).normalized()
        up=normal.cross(axis).normalized()
        count('roof wind stays')
        for anchor,way in ((p,1),(q,-1)):
            # Flitch on the side of the top channel. A pin through the
            # slotted end secures the fork on the wind stay.
            c=anchor-Y*way*.028
            beam(g,'iron',c-.106*up,c+.106*up,.064,.042,.003,normal)
            for a in (-1,1):
                start=anchor+normal*a*.018
                beam(g,'soot',start-axis*.033*way,start+axis*.102*way,.009,.036,.002,normal)
            roundbar(g,'steel',anchor-normal*.034,anchor+normal*.035,.014)
            bolt(g,anchor-normal*.033,-normal,.016,'steel','clevis nuts')
            count('clevis pins')
        mid=p.lerp(q,rand.uniform(.34,.68))
        k='steel' if bay==1 and s==1 else 'iron'
        for way in (-1,1):
            c=mid+axis*.174*way
            end=p if way==-1 else q
            roundbar(g,k,end-axis*.087*way,c-axis*.056*way,.0095,8)
            # coarse thread and lock nut
            for j in range(5):
                r=c+axis*way*(.056+j*.006)
                roundbar(g,'steel',r,r+.003*axis*way,.0108,7)
            turned(g,'steel',c,axis*way,[(.018,-.011),(.018,.003),(.016,.006)],6,False,.17)
            turned(g,'soot',c,axis*way,[(.022,-.033),(.023,-.011),(.020,-.006)],8)
        for way in (-1,1):
            pt=mid+way*.032*up
            pts=[mid-.158*axis,pt-.106*axis,pt+.106*axis,mid+.158*axis]
            for a,b in zip(pts,pts[1:]):
                beam(g,'iron',a-.002*axis,b+.002*axis,.014,.022,.002,up)
        count('open turnbuckles')


def joint_detail():
    """Clamping angles between purlins and upper chords, with a few
    packing strips. These also break up the grazing roof slots."""
    g=group('Angle_cleats')
    for iy in (1,2,3):
        y=base.POST_Y[iy]
        for side in (-1,1):
            normal=V((side*SLOPE,0,1)).normalized()
            along=Y.cross(normal)
            for j,d in enumerate(PITCH_X[:-1]):
                x=CX+side*d
                p=V((x,y,roof_z(x)-.097))
                side_of_beam=rand.choice((-1,1))
                k=rand.choice(('iron','soot','bottle','iron','steel'))
                c=p+along*.042*side_of_beam
                beam(g,k,c-.132*Y,c+.117*Y,.067,.009,.0012,along)
                beam(g,k,c-.129*Y-.026*normal,c+.114*Y-.026*normal,.011,.059,.0015,along)
                for i in (-1,1):
                    rivet(g,c+Y*i*.088+along*side_of_beam*.006-normal*.027,along*side_of_beam,.010,'steel')
                count('purlin angle cleats')
                if j%3==2:
                    beam(g,'oxide',p-.072*Y,p+.063*Y,.099,.009,.001,along)
                    count('steel packing strips')


def collars():
    """Damp setting shims, split repair cradles and copper earth tapes on
    the legs. The jumpers bridge the bolted castings without touching QUAY."""
    g=group('Base_hardware')
    for i,(x,y,z) in enumerate(base.POSTS):
        p=V((x,y,z))
        for j in range(rand.choice((1,2,2,3))):
            d=rand.uniform(-.08,.08)
            q=p+X*d-Y*.110 if j==0 else p+X*(.109*(-1)**j)+Y*d
            box(g,rand.choice(('steel','oxide','soot')),q+Z*.005,(.069,.077,.010),.002)
            count('shims')
        if i in PATCHED_FEET:
            count('patched post feet')
            # Pair of lipped half shells and pinch bolts
            for side in (-1,1):
                m=rand.choice(('oxide','soot','iron'))
                for h in (.173,.266):
                    arc=[(r*cos(a*pi/16)*side,r*sin(a*pi/16)*side)
                        for r,seq in ((.098,range(-8,9)),(.086,range(8,-9,-1))) for a in seq]
                    profile(g,m,p+Z*(h-.019),p+Z*(h+.019),arc,X)
                    q=p+Y*(side*.103)+Z*h
                    box(g,m,q,(.045,.041,.039),.003)
                    bolt(g,q+X*.022,X,.011,'steel','clamp bolts')
                box(g,'iron',p+X*(.093*side)+Z*.22,(.011,.052,.143),.003)
            count('split repair collars',2)
        if i in EARTHED:
            count('copper bonding straps')
            phi=rand.uniform(-2.32,-.66)
            if i==9:phi=-2.94
            if i==8:phi=-1.388
            outward=V((cos(phi),sin(phi),0))
            tang=Z.cross(outward)
            top=rand.uniform(.574,.706)
            if i==8:top=.677
            for h,r in ((.325,.091),(top,.06)):
                turned(g,'copper',p,Z,[(r-.007,h-.011),(r+.001,h-.011),(r+.002,h-.009),
                      (r+.002,h+.009),(r,h+.012),(r-.006,h+.012)],24)
                q=p+outward*(r+.002)+Z*h
                beam(g,'copper',q-.021*tang,q+.021*tang,.009,.029,.002,outward)
                bolt(g,q+.001*outward,outward,.008,'steel','earthing screws')
            pts=[p+Z*h+outward*r for h,r in ((.325,.094),(.353,.109),(.373,.11),(.421,.086),
                      (.476,.075),(.533,.066),(top,.064))]
            g.loft('copper',([pt+tang*u-outward*v for u,v in rect(.023,.004,.0008)] for pt in pts))
            count('earth jumpers')


def foundry_mark(leg,az,z,text):
    """The four digits are part of the casting, standing proud of a raised
    oval with two concentric reeds. Conform each one to the post taper."""
    g=group('Foundry_cartouches')
    p=on_leg(leg,az,z)
    # Tapered edge to a proud border with an incised second line.
    r=47
    ts=[tau*j/r for j in range(r)]
    old=None
    for scale,relief,k in ((1,-.001,'iron'),(1,.003,'iron'),(.972,.0047,'steel'),
        (.941,.0047,'soot'),(.916,.0033,'iron'),(.890,.0033,'soot'),(.86,.0041,'raw'),
        (.836,.0032,'soot'),(.714,.00297,'soot'),(.605,.00297,'soot'),(.49,.00297,'soot'),
        (.37,.00297,'soot'),(.23,.00297,'soot'),(.108,.00297,'soot')):
        row=g.row([p(.053*scale*cos(a),.029*scale*sin(a),relief) for a in ts])
        if old:g.skin(k,old,row,True)
        old=row
    g.face('soot',old)
    for dx in (-.036,.036):
        q=p(dx,0,.003)
        rivet(g,q,(p(dx,0,.005)-q).normalized(),.0031,'copper')
    for l,ch in enumerate(text):
        for line in TYPE[ch].split():
            pts=[p((l-1.5)*.014+(int(line[u])-3)*.00150,(int(line[u+1])-4.5)*.00227,.00395)
                for u in range(0,len(line),2)]
            for a,b in zip(pts,pts[1:]):
                v=(a+b)*.5
                guide=V((v.x-base.POSTS[leg][0],v.y-base.POSTS[leg][1],0)).normalized()
                d=(b-a).normalized()*.00065
                beam(g,'steel',a-d,b+d,.00288,.00233,.00042,guide)
        count('raised numerals')
    for f in (-1,1):
        pts=[p(t*.0036,.016*f+.0017*cos(t*.64)*f,.00367) for t in range(-5,6)]
        for a,b in zip(pts,pts[1:]):roundbar(g,'iron',a,b,.00092,5)
    count('cast date cartouches')


def chalk_strokes():
    """Partial erased auction tallies in the lee of two castings."""
    g=group('Chalk_tallies')
    for leg,az,z,sets in ((8,-.515,1.872,2),(9,-.605,1.704,1),(10,-1.03,1.115,3)):
        p=on_leg(leg,az,z)
        for row in range(sets):
            strokes=rand.choice((3,5,5,5,4)) if row else (3 if leg==9 else 5)
            for mark in range(strokes):
                v=-row*.064+rand.uniform(-.005,.005)
                a=(mark-1.5)*.013+rand.uniform(-.0034,.003)
                b=a+rand.uniform(.006,.014)
                length=rand.uniform(.031,.049)
                delta=0.
                if mark==4:a,b,length,delta=-.033,.044,.021,.009
                old=None
                for i in range(13):
                    t=i/12
                    u=a+t*(b-a)
                    j=v+t*length+delta+rand.uniform(-.0007,.0007)
                    r=rand.uniform(.0009,.0021)
                    new=g.row([p(u+h,j,.00068) if mark!=4 else p(u,j-h,.00075) for h in (-r,r)])
                    if old and rand.random()>.11:g.skin('whiting' if row else 'lime',old,new,False,False)
                    old=new
                count('old chalk strokes')


def crimped_repair():
    """Longitudinal split in the nearer of the background shoes is held
    shut by a bolted patch cut from another casting."""
    g=group('Plinth_doubler')
    x,y,_=base.POSTS[9]
    for h in range(2):
        angle=-.19+(-1 if h else 1)*.378
        def point(u,v,r=0):
            a=angle+.371*u
            rad=.093-.006*(v+.5)+r
            return V((x+rad*sin(a),y-rad*cos(a),.219+v*.176))
        old=None
        for i in range(11):
            u=i*.2-1
            tip=.50-.061*max(0.,abs(u)-.8)*5
            new=g.row([point(u,t,d) for t,d in ((-tip,-.002),(-tip,.007),(-tip+.01,.009),(tip-.01,.009),(tip,.007),(tip,-.002))])
            if old:g.skin('old_blue',old,new,True)
            else:g.face('old_blue',reversed(new))
            old=new
        g.face('old_blue',old)
        for q in (-.35,0,.35):
            pt=point(.1,q,.009)
            axis=V((pt.x-x,pt.y-y,0)).normalized()
            bolt(g,pt,axis,.009,'steel','shoe repair bolts')
    count('slit shoe doubler')
    count('patched post feet')


def bay_pins():
    """Split cotters visible on the principal knee plates. Their folded
    feet are clipped back against the seat."""
    g=group('Split_cotters')
    for iy in (1,2,3,5):
        x=base.POST_X[1]
        y=base.POST_Y[iy]-.072
        for depth,z in ((.089,2.687),(.668,T+.041)):
            p=V((x-depth,y,z))
            turned(g,'steel',p,-Y,[(.013,0),(.013,.0026),(.009,.003),(.009,.0098),(.008,.0103)],8)
            a=rand.uniform(-.7,.8)
            v=Z*cos(a)+X*sin(a)
            u=Z.cross(Y)*cos(a)+Z*sin(a)
            p-=Y*.007
            line=[p+v*b+u*c for c,b in ((-.008,-.023),(-.001,-.012),(-.001,.011),
                       (-.005,.016),(-.003,.02),(.003,.02),(.005,.016),(.001,.011),(.001,-.012),(.008,-.021))]
            cord(g,'steel',line,.0015,5)
            count('cotter pins')



# Rainwater goods ------------------------------------------------------


def gutters():
    """Half-round ogee, open cutouts at the three LIFE sockets. Fold the straps
    over the rim and run the brackets back onto the outboard purlin."""
    for h,xc in enumerate((WEST+.096,base.GUTTER_X)):
        g=group('Guttering_%d'%h)
        z=base.GUTTER_Z+.085
        sign=2*h-1
        leaks=[p[1] for p in base.GUTTER_LEAKS] if h else []
        def shell(y,r,t):
            return V((xc+r*sin(t),y,z-r*cos(t)))
        def strap(y,w,r,t,k,steps=12):
            pts=[(rr*sin(pi*(i/steps-.5)),-rr*cos(pi*(i/steps-.5))) for rr,seq in ((r,range(steps+1)),(r-t,range(steps,-1,-1))) for i in seq]
            profile(g,k,(xc,y-w/2,z),(xc,y+w/2,z),pts,-X)
        for j in range(TROUGHS):
            y=FRONT+L*j/TROUGHS
            end=y+L/TROUGHS
            count('gutter lengths')
            bend=j in ({2,12},{3,7,11,14})[h]
            if bend:count('bent gutter sections')
            k=rand.choice(('lead','lead','lead','soot','iron'))
            cuts=[y,end]
            if bend:cuts+=[y+.48,y+.69,y+.83]
            for leak in leaks:
                if y<leak<end:cuts.extend([leak-.013,leak+.013])
            # Inner and outer skins of the half-round. Include the thickness
            # of the tin at the punched-through floor of a rust hole.
            def point(a,t,r):
                p=shell(a,r,t)
                if bend:
                    f=max(0,1-abs(a-y-.69)/.35)
                    p+=V((-.012*sign*f*max(0,sign*sin(t)),0,-.026*f*(.42+.58*sign*sin(t))))
                return p
            last=None
            for a in sorted(cuts):
                outer,inner=[g.row([point(a,pi*(i/20-.5),r) for i in range(21)]) for r in (.085,.081)]
                if last:
                    old,inside,b=last
                    hole=any(abs((a+b)/2-l)<.005 for l in leaks)
                    for i in range(20):
                        if hole and i in (9,10):
                            g.face('oxide',(old[i],old[i+1],inside[i+1],inside[i]))
                            g.face('oxide',(outer[i+1],outer[i],inner[i],inner[i+1]))
                            continue
                        g.face(k+'_fall' if h else k,(outer[i],outer[i+1],old[i+1],old[i]),True)
                        g.face('brine',(inner[i+1],inner[i],inside[i],inside[i+1]),True)
                    if hole:
                        count('leak mouths')
                        for i in (9,11):g.face('oxide',(outer[i],inner[i],inside[i],old[i]))
                    for side in (-1,1):
                        t=pi*.5*side
                        roundbar(g,'zinc',point(b,t,.084),point(a,t,.084),.006,7)
                last=outer,inner,a
            if j>0:
                strap(y,.052,.088,.004,'soot',16)
                strap(y-.024,.009,.089,.004,'steel')
                count('solder collars')
        for j in range(CLIPS):
            y=FRONT+.12+j*(L-.24)/(CLIPS-1)+rand.uniform(-.045,.045)
            if any(abs(y-u)<.065 for u in leaks):y+=.136
            count('gutter clips')
            k='oxide' if rand.random()<.16 else 'iron'
            strap(y,.031,.093,.008,k)
            a=V((xc-.086*sign,y,z-.016))
            b=V((base.POST_X[h]+.10*sign,y,z-.043))
            beam(g,k,a,b,.032,.022,.002)
            beam(g,k,a-Z*.037,b-Z*.016,.022,.008)
            box(g,k,b-X*.003*sign,(.016,.047,.067),.002)
            if h and -2.6<y<5.8:
                mount_bracket(a,b,k,j)
            for f in (-1,1):
                p=V((xc+.087*f,y,z))
                box(g,k,p,(.013,.031,.036),.002)
                box(g,k,p+Z*.014-X*f*.009,(.024,.031,.006))
                if f>0:rivet(g,p+X*.0065,X,.006,'steel')
        for a in (FRONT+.004,BACK-.004):
            strap(a,.008,.086,.085,'soot',16)
        for a in leaks:
            # mineral tidemarks spread around both sides of the split and
            # recede in runnels along the underside, with a fresh wet centre
            for direction in (-1,1):
                count('water marks under leaks')
                for shift,r,k in ((.110,.0856,'oxide'),(.082,.0861,'brine')):
                    prev=None
                    for i in range(14):
                        t=i/13
                        v=a+direction*(.012+t*shift)
                        w=(1-t*.82)*rand.uniform(.29,.65)
                        m=.095*sin(t*7)
                        b=g.row([shell(v,r,m+f*w) for f in (-1,-.2,.4,1)])
                        if prev:g.skin(k,prev,b,True,False)
                        prev=b


def failed_leadwork():
    """Lapped solder wiped over splits in the outer half-round. The patch
    follows the roll. Its pierced centre lies around the LIFE socket."""
    g=group('Leaking_solder')
    for i,(x,y,z) in enumerate(base.GUTTER_LEAKS):
        def underside(u,v,h):
            phi=u/.085
            return V((x+(.085+h)*sin(phi),y+v,z+.085-(.085+h)*cos(phi)))
        old=None
        # Irregular oxide bloom and an upturned silver edge, with both the
        # front and back of the hole open. The backing plate has failed too.
        for n in range(41):
            a=n*tau/40
            l=.0102+rand.uniform(-.0007,.0011)
            d=.052+.007*sin(a*3+i)+.004*sin(a*8)+rand.uniform(-.003,.003)
            strip=[]
            for r,h in ((l,.00036),(l+.0013,.0013),(l+.004,.0019),
                        (l+.011,.00087),(.75*d,.00106),(d,.00024)):
                strip.append(underside(cos(a)*r,sin(a)*r*1.08,h))
            row=g.row(strip) if n<40 else first
            if old:
                for j,k in enumerate(('sludge','steel','oxide','soot_fall','brine')):
                    g.face(k,(old[j],old[j+1],row[j+1],row[j]),True)
            else:first=row
            old=row
        count('failed solder repairs')
        for sign in (-1,1):
            # scar of an older patch with little copper tack heads
            t=sign*.034
            for q in (-.037,.039):
                p=underside(t,q,.00148)
                normal=(p-underside(t,q,-.002)).normalized()
                rivet(g,p,normal,rand.uniform(.0039,.0064),'copper')
                count('patch tacks')


def drip_rails():
    """Small dark folded returns for the inboard sheet feet, so runoff
    turns into the west trough within the roof survey."""
    g=group('Stop_ends')
    for j in range(TROUGHS):
        a=FRONT+j*L/TROUGHS+.0005
        b=FRONT+(j+1)*L/TROUGHS-.0005
        z=base.EAVE_Z
        profile(g,'lead',(WEST,a,z),(WEST,b,z),list(reversed([(-.002,.026),(0,.026),(0,-.017),(-.046,-.027),
                                    (-.048,-.034),(-.051,-.034),(-.048,-.024),(-.002,-.015)])),-X)
        count('west drip folds')



# Coatings, weathering and surface water -------------------------------


def tidy_nodes(tree,root):
    """Arrange shader graphs into readable columns."""
    depths={}
    def place(n,d):
        if depths.get(n,-1)>=d:return
        depths[n]=d
        for sock in n.inputs:
            for link in sock.links:place(link.from_node,d+1)
    place(root,0)
    v={}
    for n,d in depths.items():
        n.location=(515-250*d,v.get(d,340))
        v[d]=n.location.y-({'BSDF_PRINCIPLED':690,'TEX_NOISE':448,'VALTORGB':333}.get(n.type,227))
        if n.type=='MATH':n.hide=True


def aged(k,sheet=False):
    """World-space mill scale under old paint or zinc. Abraded paint lips,
    sulphate, red primer and the pitted core share a mask, but reflect
    differently. Keep the scale of the metal grain independent of the runs."""
    import craft
    m=MATS[k]
    nt=m.node_tree; nn=nt.nodes;link=nt.links.new
    bs=craft.principled(m)
    color=tuple(bs.inputs['Base Color'].default_value)[:3]
    gloss=bs.inputs['Roughness'].default_value
    def colour(f):return tuple(min(.82,c*f) for c in color)
    def math(op,a,b):return craft._math(nt,op,a,b)
    def times(a,b):return math('MULTIPLY',a,b)
    def plus(a,b):return math('ADD',a,b)
    def scaled(p,scale):
        n=nn.new('ShaderNodeVectorMath');n.operation='MULTIPLY'
        link(p,n.inputs[0]);n.inputs[1].default_value=scale
        return n.outputs[0]
    def gradient(label,x,pairs):
        n=nn.new('ShaderNodeValToRGB');n.label=label
        e=n.color_ramp.elements
        e.remove(e[1])
        for i,(a,b) in enumerate(pairs):
            c=e.new(a) if i else e[0]
            c.position=a;c.color=(*(b if isinstance(b,tuple) else (b,b,b)),1)
        link(x,n.inputs[0])
        return n.outputs[0]
    geo=nn.new('ShaderNodeNewGeometry')
    world=geo.outputs['Position']
    macro=craft._noise(nt,2.85 if sheet else 5.4,3.35,coords=world,rough=.68)
    macro.label='Old weathering'
    rain=craft._noise(nt,1.1,2.48,coords=scaled(world,(1.8,49,6) if sheet else (65,65,3.4)),rough=.61)
    rain.label='Wash down slope' if sheet else 'Gravity streaks'
    salt=craft._noise(nt,44 if sheet else 69,3.0,coords=world,rough=.66)
    salt.label='Corrosion'
    grain=craft._noise(nt,226 if sheet else 302,1.45,coords=world,rough=.62)
    grain.label='Cast grain'
    scale=plus(plus(times(macro.outputs[0],.39),times(salt.outputs[0],.34)),
        plus(times(rain.outputs[0],.21),times(grain.outputs[0],.06)))
    scale=plus(scale,times(math('SUBTRACT',geo.outputs['Random Per Island'],.5),.063))
    if k in ('zinc','steel','copper'):scale=math('SUBTRACT',scale,.029)
    if k=='oxide':scale=plus(scale,.021)
    if k in ('iron','bottle','soot'):scale=math('SUBTRACT',scale,.018)
    if k=='lead':scale=math('SUBTRACT',scale,.007)
    if k in ('fresh','resin'):scale=math('SUBTRACT',scale,.057)
    if sheet:
        chips=[(.30,colour(.33)),(.437,colour(.69)),(.505,colour(1.14)),(.553,colour(1.36)),
            (.568,colour(.82)),(.575,(.229,.148,.09)),(.589,(.102,.055,.033)),(.623,(.39,.135,.042))]
    else:
        chips=[(.28,colour(.31)),(.438,colour(.68)),(.487,colour(.95)),(.526,colour(1.36)),
            (.547,colour(1.79)),(.553,(.31,.247,.137)),(.558,(.243,.091,.04)),(.567,(.079,.043,.026)),
            (.582,(.109,.038,.018)),(.598,(.31,.082,.028)),(.63,(.447,.204,.066))]
        if k=='copper':
            chips=[(.32,(.49,.25,.091)),(.42,(.28,.105,.032)),(.484,(.184,.116,.045)),
                   (.50,(.06,.096,.07)),(.522,(.083,.236,.181)),(.58,(.208,.382,.303))]
        elif k=='oxide':
            chips=[(.34,(.069,.031,.018)),(.43,(.191,.049,.021)),(.49,(.392,.127,.046)),(.542,(.227,.06,.021)),
                   (.57,(.074,.036,.019)),(.588,(.369,.127,.045)),(.608,(.455,.22,.088))]
        elif k=='brine':
            chips=[(.318,(.027,.038,.035)),(.474,(.037,.052,.044)),(.537,(.099,.128,.111)),
                   (.553,(.21,.172,.098)),(.565,(.119,.064,.033)),(.624,(.199,.054,.025))]
    if k in WEATHER:
        scale=plus(plus(times(scale,.68),times(macro.outputs[0],.32)),WEATHER[k])
        chips=[(.24,colour(.25)),(.39,colour(.52)),(.489,colour(1.06)),(.521,colour(1.41)),
            (.527,(.108,.161,.111)),(.537,(.419,.352,.215)),(.543,(.496,.45,.306)),
            (.552,(.244,.102,.055)),(.562,(.071,.039,.024)),(.591,(.243,.071,.02)),(.63,(.448,.175,.044))]
    if k=='bilge':
        # Mineral deposits at the meniscus. Oxide blisters above and below.
        scale=plus(scale,.065)
        chips=[(.26,(.053,.095,.066)),(.47,(.036,.074,.069)),(.511,(.123,.175,.147)),
               (.521,(.289,.25,.151)),(.534,(.079,.036,.022)),(.552,(.32,.118,.045)),
               (.58,(.145,.042,.023)),(.602,(.071,.034,.027)),(.652,(.29,.061,.018))]
    paint=gradient('Fading, failure and oxide',scale,chips)
    # The lowest part of the casting is shiny when wetted. A lighter salt
    # line forms at the highest splash. Vary its depth along the plinth.
    sep=nn.new('ShaderNodeSeparateXYZ');link(world,sep.inputs[0])
    zone=plus(sep.outputs[2],times(.196,math('SUBTRACT',salt.outputs[0],.5)))
    wet=gradient('Splash line',zone,[(.018,.84),(.087,.45),(.15,.17),(.31,0)])
    finished=craft._mix_color(nt,wet,paint,(.022,.032,.027))
    if k in ('bilge','brine'):
        algae=gradient('Green weed and coal tar',zone,[(.052,(.014,.022,.016)),
            (.103,(.052,.064,.024)),(.127,(.094,.098,.033)),(.142,(.045,.072,.037))])
        finished=craft._mix_color(nt,gradient('Line of salt',zone,[(.079,.97),(.121,.86),(.151,0)]),finished,algae)
    link(finished,bs.inputs['Base Color'])
    matte=gradient('Glaze and dry salts',scale,[(.36,gloss+.16),(.446,gloss-.105),(.515,gloss-.019),
                (.548,gloss+.135),(.56,.34),(.575,.71),(.64,.79)])
    rr=plus(matte,times(.28,math('SUBTRACT',grain.outputs[0],.5)))
    link(math('MAXIMUM',.14,math('SUBTRACT',rr,times(wet,.34))),bs.inputs['Roughness'])
    metal=bs.inputs['Metallic'].default_value
    link(gradient('Exposed steel',scale,[(.36,metal+.035),(.532,metal),(.55,.20),(.558,.54),(.575,.118),(.61,.052)]),bs.inputs['Metallic'])
    relief=gradient('Fissure depth',scale,[(.30,.2),(.538,.43),(.551,.62),(.562,.135),(.584,.10),(.605,.44)])
    bump=nn.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.48 if sheet else .57
    bump.inputs['Distance'].default_value=.00125 if sheet else .00154
    h=plus(times(grain.outputs[0],.62),plus(relief,times(salt.outputs[0],.37)))
    link(h,bump.inputs['Height']);link(bump.outputs['Normal'],bs.inputs['Normal'])
    tidy_nodes(nt,nn.get('Material Output'))


def patina():
    for k in ('bottle','iron','soot','lead','zinc','oxide','brine','steel','copper'):
        aged(k,k in ('lead','zinc'))

# Selective weathering, sampled on curved or flat metal. Relief is genuine
# geometry so that paint blisters catch light as the lamps swing.
def blemish_materials():
    import craft
    for k,rgb,rough,metal in [
            ('lime',(.51,.475,.353),.68,.06),('whiting',(.314,.335,.255),.51,.12),
            ('bloom',(.258,.080,.024),.7,.08),('sludge',(.085,.043,.026),.62,.26),
            ('raw',(.219,.191,.146),.274,.75),('tears',(.162,.058,.019),.48,.18),
            ('old_blue',(.062,.153,.134),.486,.25),('tar',(.03,.045,.037),.344,.26),
            ('pulp',(.402,.343,.222),.71,.04)]:
        m=surface(k,rgb,rough,metal)
        craft.vary(m,hue=.011,value=.36,rough=.17,scale=71,seed=3.19)
        nt=m.node_tree
        bump=nt.nodes.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value=.0008
        bump.inputs['Strength'].default_value=.38
        tex=craft._noise(nt,273,2.6)
        nt.links.new(tex.outputs[0],bump.inputs['Height'])
        nt.links.new(bump.outputs[0],craft.principled(m).inputs['Normal'])
        tidy_nodes(nt,nt.nodes.get('Material Output'))


def on_leg(i,az,z0):
    x,y,_=base.POSTS[i]
    p=V((x,y,z0))
    def project(u,v,relief):
        a=az+u/.055
        r=shaft_radius(z0+v)+relief
        return p+V((sin(a)*r,-cos(a)*r,v))
    return project


def ragged(g,surf,u,v,w,h,layer,k,steps=18):
    """Ragged scar on curved surface. Vary radial reach at two scales."""
    noise=rand.random()*tau
    ctr=g.row([surf(u,v,layer)])[0]
    edge=[]
    for i in range(steps):
        a=tau*i/steps
        d=(1+.22*sin(3*a+noise))*rand.uniform(.68,1.31)
        edge.append(surf(u+cos(a)*w*d,v+sin(a)*h*d,layer+rand.uniform(-.00006,.00021)))
    rim=g.row(edge)
    for i in range(steps):g.face(k,(ctr,rim[i-1],rim[i]),True)
    return rim


def blister(g,surf,w,h,n=7):
    count('bubbling rust patches')
    count('peeling paint edges')
    # Lipped shelves over islands of raised mill scale
    rim=ragged(g,surf,0,0,w,h,.0011,'soot',22)
    ragged(g,surf,.0008,.001,w*.68,h*.71,.00165,'oxide')
    lip=[]
    for r in rim:
        # local delamination curling round one end
        lip.append(g.v[r]+V((rand.uniform(-.0005,.0005),rand.uniform(-.0004,.0004),rand.uniform(.0007,.0033))))
    edge=g.row(lip)
    for j in range(22):
        if j%7:g.face(rand.choice(('old_blue','raw','tears')),(rim[j-1],rim[j],edge[j],edge[j-1]))
    for j in range(n):
        a=rand.random()*tau
        u=cos(a)*w*rand.uniform(.52,1.35)
        v=sin(a)*h*rand.uniform(.37,1.26)
        pt=surf(u,v,.001)
        r=rand.uniform(.0011,.0039)
        d=(surf(u,v,.003)-pt).normalized()
        turned(g,rand.choice(('tears','old_blue','oxide','iron')),pt,d,
            [(r,-.0011),(r*.83,r*.36),(r*.468,r*.56)],6,True)
    count('individual paint bubbles',n)


def drip_trace(g,surf,k,length,width,u0=0,v0=0,layer=.00059,steps=13):
    """Gravity runoff leaves a discontinuous thin line below an attachment."""
    last=None
    shift=rand.uniform(-.021,.021)
    jitter=rand.uniform(-.001,.001)
    for i in range(steps+1):
        t=i/steps
        r=width*(.64+1.72*exp(-t*5)-.45*t)*rand.uniform(.5,1.47)
        if i==steps:r=width*.11
        u=shift*t*length+u0+sin(t*12)*jitter+rand.uniform(-1,1)*r*.24
        z=v0-length*t
        row=g.row([surf(u-r,z,layer),surf(u+.36*r,z,layer+.00012),surf(u+r,z,layer)])
        if last:g.skin(k,row,last,True,False)
        last=row


def column_erosion():
    g=group('Spalled_iron')
    for i in (7,8,9,10,11,12,13):
        # Ripped paint at clamp sites, under the brackets and just above
        # the casting, with one deep scrape where a trolley clipped the pier.
        for az,z in ((-1.02,.532),(.38,.747),(-.08,1.156),(-1.69,2.401)):
            a=az+rand.uniform(-.69,.64)
            p=on_leg(i,a,z+rand.uniform(-.019,.019))
            blister(g,p,rand.uniform(.006,.013),rand.uniform(.009,.026),9 if i in (8,9) else 4)
            for j in range(2):
                drip_trace(g,p,'tears',rand.uniform(.021,.112),rand.uniform(.0008,.0035),rand.uniform(-.008,.008),steps=7)
        for j in range(3 if i in (8,9) else 2):
            p=on_leg(i,rand.uniform(-1.72,1.14),2.538 if j==0 else rand.uniform(1.072,2.326))
            for k in ('whiting','lime'):
                drip_trace(g,p,k,rand.uniform(.061,.22),rand.uniform(.0011,.0035),rand.uniform(-.007,.009),layer=.00054 if k=='whiting' else .00091)
            count('lime runs')
        # Scratches in the direction of people pushing a low wooden cart
        for j in range(4):
            p=on_leg(i,rand.uniform(-1.39,.65),rand.uniform(.52,.993))
            m=rand.choice(('raw','sludge','old_blue','whiting'))
            w=rand.uniform(.018,.061)
            rise=rand.uniform(-.009,.015)
            prev=None
            for step in range(10):
                t=step/9
                r=rand.uniform(.0003,.0029)
                row=g.row([p((t-.5)*w,rise*t+q,.00078) for q in (-r,r)])
                if prev:g.skin(m,row,prev,False,False)
                prev=row
            count('cart scuffs')
    # Anaemic remains of a white visibility band, fractured to differing
    # extents. One post has been repainted over the old stripe.
    for i,z,k in ((8,2.126,'whiting'),(9,.972,'old_blue'),(10,1.69,'whiting'),(12,.816,'lime')):
        p=on_leg(i,0,z)
        for a,b in ((0,.088),(-.028,-.015)):
            prev=None
            for j in range(59):
                u=-.17+.34*j/58
                missing=.4*sin(j*.44)+rand.uniform(.1,.73)
                v0=a+max(.0,missing)*(b-a)*rand.random()*.53
                v1=b-rand.uniform(0,.18)*(b-a)
                if j%10==5:v1-=.46*(b-a)
                row=g.row([p(u,v0,.00062),p(u,v1,.00062)])
                if prev and missing<.81:g.skin(k,row,prev,True,False)
                prev=row
        count('remains of paint bands')


def weeping_joints():
    """Rust shadows and cream streaks below failed joints on camera side
    of the trusses. These follow the pitched top and stop at the edge."""
    g=group('Ferric_traces')
    for iy in (1,2,3,4):
        for side,x in zip((1,-1),base.POST_X):
            for j in range(PANELS):
                d=(CX-x)*side*(NODE_FIRST+NODE_SPACING*j)
                a=x+d*side
                low=j%2==0
                z=T if low else roof_z(a)-.08
                if j==0:pins=((- .29,.065),(.055,.065),(.166,.065),(.207,.157))
                elif low:pins=((- .164,.062),(.171,.062),(-.086,.177),(.065,.177))
                else:pins=((- .148,-.115),(-.035,-.08),(.095,-.038),(.027,-.147))
                for dx,dz in pins:
                    if rand.random()<.53:continue
                    px=a+dx*side
                    py=base.POST_Y[iy]-(.074 if low else .057)
                    pz=z+dz
                    def paint(u,v,h):return V((px+u,py-h,pz+v))
                    run=rand.uniform(.024,.067)
                    if low:run=min(run,dz-.017)
                    k=rand.choice(('sludge','tears','tears','bloom','whiting'))
                    drip_trace(g,paint,k,run,rand.uniform(.0017,.0044),steps=8)
                    ragged(g,paint,0,-.005,.018,.012,.00046,'sludge' if k!='whiting' else 'whiting',11)
                    count('rust trails from rivets')


def raincoat(key,out,upward,scale,glaze):
    """A wetting front sliding over the enamel, with persistent dark arcs
    down wet paths. No simulated water and no geometry below the leak mouths.
    The translated noise only modulates local film thickness and its normal."""
    import craft
    m=MATS[key].copy()
    m.name='HALL_'+out
    MATS[out]=m
    t=m.node_tree
    p=craft.principled(m)
    n=t.nodes;link=t.links.new
    xyz=next(node for node in n if node.type=='NEW_GEOMETRY').outputs['Position']
    add=n.new('ShaderNodeVectorMath')
    add.operation='ADD'
    add.label='Rain clings to film'
    link(xyz,add.inputs[0])
    for f in range(0,126,5):
        acceleration=sum(.5+.5*tanh((f-gust)/9) for gust in base.GUSTS)
        add.inputs[1].default_value=V(upward)*(f/120+.096*acceleration)
        add.inputs[1].keyframe_insert('default_value',frame=f)
    t.animation_data.action.name='HALL_Runoff_'+out
    stretch=n.new('ShaderNodeVectorMath')
    stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=scale
    link(add.outputs[0],stretch.inputs[0])
    grain=craft._noise(t,1.,3.5,coords=stretch.outputs[0],rough=.58)
    ripple=craft._noise(t,82.,2.,coords=add.outputs[0],rough=.53)
    grain.label='Adhering film'
    f=craft._math(t,'ADD',craft._math(t,'MULTIPLY',grain.outputs[0],.75),craft._math(t,'MULTIPLY',ripple.outputs[0],.25))
    wet=craft._math(t,'MULTIPLY',craft._math(t,'SUBTRACT',f,.434),13.,clamp=True)
    wet=craft._math(t,'MULTIPLY',wet,glaze)
    # Desaturate and darken the wet valleys. The top glaze remains neutral
    # enough to take different tints under each of the RIG lamps.
    col=p.inputs['Base Color'].links[0].from_socket
    link(craft._mix_color(t,craft._math(t,'MULTIPLY',wet,.41),col,(.021,.036,.032)),p.inputs['Base Color'])
    link(wet,p.inputs['Coat Weight'])
    p.inputs['Coat IOR'].default_value=1.34
    p.inputs['Coat Roughness'].default_value=.114
    bump=n.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.42
    bump.inputs['Distance'].default_value=.00106
    link(f,bump.inputs['Height'])
    link(bump.outputs['Normal'],p.inputs['Coat Normal'])
    if 'fall' in out:
        # iron below the enamel is damp too
        r=p.inputs['Roughness'].links[0].from_socket
        link(craft._math(t,'MAXIMUM',.125,craft._math(t,'SUBTRACT',r,craft._math(t,'MULTIPLY',.143,wet))),p.inputs['Roughness'])
    tidy_nodes(t,n.get('Material Output'))


def moisture_materials():
    for key in ('lead','soot','iron'):
        raincoat(key,key+'_fall',(.006,.042,.133),(24.,14.,32.),.91)
    raincoat('brine','wet_casting',(.003,.007,.112),(46,46,22),.90)
    raincoat('bilge','drained_iron',(.001,.005,.064),(61,51,14),.81)
    m=surface('dew',(.056,.073,.061),.104,.15)
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['IOR'].default_value=1.34
    bs.inputs['Coat Weight'].default_value=.88
    bs.inputs['Coat Roughness'].default_value=.077


def surface_moisture():
    """Small flattened lenses and wicking lines stay seated on the metal.
    Leave all three falling-water columns and the outside rail lane clear."""
    g=group('Clinging_rain')
    def bead(p,axis,r):
        turned(g,'dew',p,axis,[(r*.72,-r*.44),(r,0),(r*.85,r*.36),(r*.37,r*.61)],6,True,rand.random())
        count('standing beads')
    def gutter_point(t,y,offset):
        return V((base.GUTTER_X+sin(t)*(.085+offset),y,base.GUTTER_Z+.085-cos(t)*(.085+offset)))
    for _,y0,_ in base.GUTTER_LEAKS:
        for i in range(17):
            v=y0+rand.choice((-1,1))*rand.uniform(.031,.247)
            t=rand.uniform(.29,1.22)*rand.choice((-1,1))
            p=gutter_point(t,v,.00025)
            bead(p,V((sin(t),0,-cos(t))),rand.uniform(.0013,.0047))
        for side in (-1,1):
            # The stripes bend round from the lip to the lowest point of
            # the trough. Wet ooze follows the contraction of the metal.
            for j in range(4):
                v=y0+side*rand.uniform(.028,.102)
                k=rand.choice(('tears','brine','sludge','dew','dew'))
                previous=None
                length=rand.uniform(.41,1.45)
                start=rand.uniform(.07,.23)
                for i in range(14):
                    t=side*(start+length*i/13)
                    r=rand.uniform(.0011,.0036)
                    vv=v+rand.uniform(-.001,.001)+.0018*sin(i*.62)
                    b=g.row([gutter_point(t,vv-r,.00074),gutter_point(t,vv+r,.00074)])
                    if previous:g.skin(k,b,previous,True,False)
                    previous=b
                count('corroded gutter tracks')
    for j in (5,6,7,9,10,12,14,16,18):
        y0=FRONT+L*j/TROUGHS
        for i in range(5):
            t=rand.uniform(.25,1.36)*rand.choice((-1,1))
            p=gutter_point(t,y0+.027+rand.uniform(.002,.091),.0005)
            bead(p,V((sin(t),0,-cos(t))),rand.uniform(.0024,.0051))
        for f in (-1,1):
            old=None
            for i in range(12):
                t=(i/11)*1.36*f
                r=rand.uniform(.002,.007)
                y=y0+.031+rand.uniform(-.001,.003)
                cur=g.row([gutter_point(t,y-r,.00058),gutter_point(t,y+r,.00058)])
                if old:g.skin('sludge',old,cur,True,False)
                old=cur
    for leg in (8,9,10):
        for z,az,height in ((2.506,.59,.33),(.802,-.72,.095),(.612,-1.52,.079),(1.117,.003,.102)):
            p=on_leg(leg,az,z)
            drip_trace(g,p,'dew',height,.0019,layer=.00064,steps=15)
            for j in range(8 if leg==8 else 5):
                u=rand.uniform(-.017,.016)
                v=rand.uniform(-height,0)
                a=p(u,v,.00028)
                if leg==8 and -.14<u/.055+az<.55 and z+v<.81:continue
                if .535<z+v<.601:continue
                bead(a,(p(u,v,.002)-a).normalized(),rand.uniform(.0011,.00276))
            count('wet post tracks')



# Letterpress, paper and ties ------------------------------------------

# Hand drawn condensed block, pen paths (x,z in a 6 x 9 type cell).
TYPE={
 'A':'003960 1555','B':'00094968655404 445463615000','C':'6759190801105062',
 'D':'0009395867614000','E':'69090060 0454','F':'690900 0454','G':'67591908011050616434',
 'H':'0900 0464 6960','I':'1959 3930 1050','J':'196961501001','K':'0900 0269 2560',
 'L':'090060','M':'0009346960','N':'00096069','O':'011050616859190801','P':'00095968655404',
 'Q':'011050616859190801 3360','R':'00095968655404 3460','S':'675919080615546361501002',
 'T':'0969 3930','U':'090110506169','V':'093069','W':'0910345069','X':'0960 0069',
 'Y':'093569 3530','Z':'09690060','0':'011050616859190801','1':'173930 1050',
 '2':'07195968660060','3':'096934546361501001','4':'5950 630359','5':'690904546361501001',
 '6':'5859190801105061635404','7':'096920','8':'0110506163541406081959686654140301',
 '9':'02506168591908051464','-':'0464','/':'0069','.':'3031', ' ':''
}
# (notice type, background sRGB, coloured ink, [(text, y, height, width, colour, weight)])
POSTERS=(
 ('Gear',(.82,.765,.607),(.51,.18,.10),
   (('HARBOUR',612,32,289,0,.14),('PUBLIC',510,62,302,1,.206),('SALE',372,114,359,0,.225),
    ('OF TACKLE',320,30,232,0,.15),('NETS AND GEAR',263,25,313,0,.144),('FRI 12 NOV',168,49,302,1,.174),
    ('10 AM',112,29,162,0,.18),('OLD STORE',54,19,214,0,.16))),
 ('Ban',(.745,.745,.686),(.492,.247,.183),
   (('PORT AUTHORITY',613,26,303,0,.15),('NO',411,150,241,1,.230),('PARKING',313,71,340,1,.194),
    ('ON THE QUAY',235,33,298,0,.170),('AT ANY TIME',178,33,286,0,.17),('BY ORDER',89,24,201,0,.14),
    ('HARBOUR MASTER',46,17,224,0,.146))),
 ('Times',(.672,.761,.735),(.183,.303,.34),
   (('WEEKLY',598,39,225,1,.18),('FERRY',486,82,333,0,.189),('SAILINGS',415,48,321,1,.183),
    ('FROM WEST PIER',338,25,282,0,.14),('MON  WED  FRI',245,31,313,0,.184),('7 AM  /  3 PM',180,38,296,1,.18),
    ('WINTER  1976',74,25,243,0,.15))),
 ('Due',(.838,.717,.487),(.42,.22,.105),
   (('AUCTION MART',605,31,310,0,.145),('DUES',447,115,346,1,.221),('1976',339,69,230,0,.19),
    ('ALL ACCOUNTS',235,31,306,0,.17),('CASH ONLY',152,54,300,0,.175),('PAY AT OFFICE',55,21,265,1,.16))),
 ('Ice',(.744,.751,.684),(.211,.307,.351),
   (('BLOCK',547,71,280,0,.21),('ICE',321,170,342,1,.26),('AVAILABLE',229,49,335,0,.161),
    ('FROM 5 AM',166,31,243,0,.15),('NORTH STORE',64,34,296,1,.173))),
 ('Tides',(.82,.72,.596),(.27,.235,.374),
   (('NORTH PIER',614,34,280,0,.17),('TIDES',501,69,336,1,.23),('NOVEMBER',443,31,230,0,.18),
    ('HW      LW',380,26,281,1,.18),('10   0432  1020',328,27,315,0,.17),
    ('11   0516  1105',281,27,315,0,.17),('12   0550  1141',235,27,315,0,.17),
    ('13   0634  1225',188,27,315,0,.17),('14   0723  1312',141,27,315,0,.17),
    ('GMT',66,25,140,1,.22)))
)
def bills_materials():
    """Print real type from paths onto packed, stained, two-ink broadsides."""
    import numpy as np
    rng=np.random.default_rng(INK_SEED)
    w,h=432,680
    yy,xx=np.indices((h,w),dtype=np.float32)
    def blur_noise(a,b):
        x=np.arange(w)*a/w
        y=np.arange(h)[:,None]*b/h
        i=x.astype(int)
        j=y.astype(int)
        z=rng.standard_normal((b+1,a+1))
        return ((z[j,i]*(1-x+i)+z[j,i+1]*(x-i))*(1-y+j)
                +(z[j+1,i]*(1-x+i)+z[j+1,i+1]*(x-i))*(y-j))
    def mark(x0,y0,x1,y1,r,ink):
        x0,x1=x0+ox,x1+ox
        y0,y1=y0+oy,y1+oy
        sl=np.s_[max(0,int(min(y0,y1)-r-2)):int(max(y0,y1)+r+2),
                 max(0,int(min(x0,x1)-r-2)):int(max(x0,x1)+r+2)]
        u,v=xx[sl]-x0,yy[sl]-y0
        a,b=x1-x0,y1-y0
        t=np.clip((u*a+v*b)/max(.001,a*a+b*b),0.,1.)
        hit=(u-t*a)**2+(v-t*b)**2<r*r
        label[sl][hit]=ink
    for idx,(name,base_colour,spot,lines) in enumerate(POSTERS):
        label=np.zeros((h,w),dtype=np.uint8)
        for text,y,ht,width,c,weight in lines:
            size=width/(len(text)*9-3)
            thick=min(size*6,ht)*weight*.56
            for letter,ch in enumerate(text):
                ox=(w-width)*.5+9*letter*size+rng.uniform(-.3,.3)
                oy=y+rng.uniform(-.8,.8)
                for line in TYPE[ch].split():
                    pts=[(int(line[u])*size,int(line[u+1])*ht/9) for u in range(0,len(line),2)]
                    for a,b in zip(pts,pts[1:]):mark(*a,*b,thick,c+1)
        ox=oy=0
        for edge,r in ((17,3),(25,1)):
            for v in (edge,w-edge):mark(v,edge,v,h-edge,r,1)
            for v in (edge,h-edge):mark(edge,v,w-edge,v,r,1)
        for y in ((665,588,239,100),(578,150),(557,388,139),(571,306,119),(526,286,138),(585,423,363,117))[idx]:
            mark(48,y,w-48,y,2,2)
            mark(31,y,w-31,y+5,.65,1)
        # Old pulp: capillary stains at the bottom, weak ink in the creases,
        # and wind-driven salt marks. Keep alpha solid around the cut edges.
        fleck=blur_noise(50,78)
        damp=blur_noise(6,9)
        grain=rng.standard_normal((h,w))
        edge=np.minimum(np.minimum(xx,w-xx),np.minimum(yy,h-yy))
        wash=np.clip((85+29*damp+.9*fleck-yy)*.024,0,1)
        shade=(.91+.052*damp+.037*fleck+.049*grain-.25*wash-.15*np.exp(-edge/14))
        shade-=.20*np.exp(-abs(yy-97-damp*18)/5)
        fold=np.exp(-abs(xx-153-.026*yy+fleck*1.6)/2)
        shade+=.11*fold
        tone=np.array(base_colour)[None,None,:]
        ink=np.where((label==1)[:,:,None],np.array([.164,.165,.139]),np.array(spot))
        fade=np.clip(.87-.11*fleck-.15*grain+.07*damp-.57*fold,0,1)*(label>0)
        pix=np.ones((h,w,4),dtype='float32')
        pix[:,:,:3]=np.clip((tone+(ink-tone)*fade[:,:,None])*shade[:,:,None],0,1)
        img=bpy.data.images.new('HALL_Letterpress_'+name,width=w,height=h,alpha=False)
        img.colorspace_settings.name='sRGB'
        img.pixels.foreach_set(pix.ravel())
        img.update()
        img.pack()
        k='News_'+str(idx)
        m=surface(k,base_colour,.673)
        t=m.node_tree
        tex=t.nodes.new('ShaderNodeTexImage')
        tex.image=img
        tex.location=(-516,126)
        p=t.nodes.get('Principled BSDF')
        t.links.new(tex.outputs[0],p.inputs['Base Color'])
        p.inputs['Sheen Weight'].default_value=.106
        p.inputs['Specular IOR Level'].default_value=.275


def shaft_radius(z):
    if z<1.28:return .055+(1.28-z)*.004/.77
    return .055-(z-1.28)*.004/1.29


def bill(n,leg,top,az,stock,w,h,torn):
    x,y,_=base.POSTS[leg]
    g=Stock('Bill_%02d_%s'%(n,POSTERS[stock][0]))
    m='News_'+str(stock)
    count('peeling notices')
    if torn:count('torn notices')
    close=leg in (8,9)
    under=n in (19,20,21)
    nx,ny=(17,8) if n>=17 else ((26,15) if close else (14,10))
    paperUV=[]
    lifted=[]
    flutter=[]
    seed=rand.uniform(0,8)
    skew=rand.uniform(-.082,.082)
    # Bottom edges are individually torn. The UVs stop with the broken type.
    loss=rand.uniform(.12,.44) if torn else 0.
    break_x=rand.uniform(.13,.87)
    left=rand.choice((-1,1))
    radial_gap=.0025
    if under:
        radial_gap=.00098
        skew+=.126 if n==20 else -.11
        loss=.43
    if n==18:loss=.339
    if n==17:loss=.37
    if n in (0,4,17,18):left=-1
    if n==2:left=1
    # Treat the loose side as a sail curling around the pier. A different
    # corner peels on each sheet. The top 20% and the staples stay put.
    wind=V(base.WIND).normalized()
    falloff=.21 if n in (0,4,17,18) else .085
    def point(u,v,air=0,twist=0):
        z=top-h*(1-v)+skew*w*(u-.5)
        phi=az+w*(u-.5)/.056
        ripple=.00053*sin(25*u+seed+v*1.9)+.00045*cos(29*v-8*u)
        fold=.00145*exp(-abs(u-.391)*47)
        flex=max(0.,min(1,(.78-v)/(.78-falloff)))**1.42
        corner=min(1,.648+left*(u-.5))
        free=flex*corner if close else flex*corner*.72
        if under:
            free=0.
            ripple*=.28
            fold*=.25
        tangent=wind.x*cos(phi)+wind.y*sin(phi)
        phi+=free*(.094*sin(seed+u*6)+air*.69*tangent+.077*twist)
        # A peeling corner can project diagonally inside the surveyed
        # square, farther out than a sheet facing the aisle head-on.
        limit=min(.099,.077/max(abs(sin(phi)),abs(cos(phi))))
        cap=limit-shaft_radius(z)-radial_gap-.0018
        r=shaft_radius(z)+radial_gap+ripple+fold+free*(.004+air*(cap-.004))
        if n in (0,4,17,18):
            curl=max(0,1.-v*2.05)*(.62+.38*cos(8*u+seed))
            r+=curl*(.009+.004*twist)
            phi+=free*(.133+.24*air)*tangent
            r=min(r,.078/max(abs(sin(phi)),abs(cos(phi))))
        lift=free*(.003+air*min(.047,h*.189)+twist*.007)
        return V((x+max(-.079,min(.079,r*sin(phi))),y+max(-.079,min(.079,-r*cos(phi))),z+lift))
    prev=None
    for i in range(nx+1):
        u=i/nx
        mode=n%5
        if mode==0:notch=loss*(.34+.54*u+.135*sin(u*23+seed))
        elif mode==1:notch=loss*max(0,1-abs(u-break_x)*2.2)**.21
        elif mode==2:notch=loss*max(0,.45-u)**.42
        elif mode==3:notch=loss*max(0,1-abs(u-break_x)*5.5)**.55
        else:notch=loss*(.87-abs(u-.11))**2
        cutoff=notch+rand.uniform(0,.007)+loss*rand.uniform(.01,.21)
        if torn:cutoff+=loss*.27*max(0,2*(u-.51)*left)
        row=[]
        for j in range(ny+1):
            v=cutoff+(1-cutoff)*j/ny
            if j==ny:v-=rand.uniform(.0001,.004)
            uu=max(.0001,min(.9999,u+rand.uniform(-.004,.004)))
            row.append(point(uu,v))
            paperUV.append((uu,v))
            lifted.append(point(uu,v,1))
            flutter.append(point(uu,v,0,1))
        a=g.row(row)
        if prev:g.skin(m,a,prev,True,False)
        prev=a
    ob=g.make()
    uv=ob.data.uv_layers.new(name='HALL_Press')
    for l in ob.data.loops:uv.data[l.index].uv=paperUV[l.vertex_index]
    thick=ob.modifiers.new('HALL_Folded_rag_stock','SOLIDIFY')
    thick.thickness=.00046
    thick.offset=-1
    # A staple either side of the head is fixed through both layers to old
    # wooden plugs. The lower free edge bows and twists on separate curves.
    g=group('Paper_clips')
    for u in (rand.uniform(.11,.23),rand.uniform(.72,.89)):
        v=rand.uniform(.88,.952)
        a=point(u-.043,v)
        b=point(u+.043,v)
        outward=V(((a.x+b.x)*.5-x,(a.y+b.y)*.5-y,0)).normalized()
        a+=outward*.0016;b+=outward*.0016
        for pa,pb in ((a,b),(a-outward*.005,a),(b-outward*.005,b)):
            roundbar(g,'steel' if n%3 else 'oxide',pa,pb,.00115,6)
        count('wire staples')
    if n in (0,2,4,6,7,17,18,22):
        # Buff tape pressed down with a thumb, frayed both ends.
        tape=group('Gummed_tape')
        uc=.32 if n%2 else .774
        prev=None
        for j in range(6):
            t=j/5
            u=uc+.087*(t-.5)
            v=.899+.113*t
            row=[]
            for d in (-.079,.079):
                q=point(u+d,v-.037*d)
                radial=V((q.x-x,q.y-y,0)).normalized()
                row.append(q+radial*(.0008 if v<1 else -.001))
            cur=tape.row(row)
            if prev:tape.skin('pulp' if n%3 else 'whiting',prev,cur,True,False)
            prev=cur
        count('tape tabs')
    if (torn or close) and not under:
        ob.shape_key_add(name='Pinned')
        ob.data.shape_keys.name='HALL_Flap_%02d'%n
        for j,(name,coords) in enumerate((('Lift',lifted),('Twist',flutter))):
            sk=ob.shape_key_add(name=name)
            sk.slider_min=-.49 if j else 0.
            for pt,q in zip(sk.data,coords):pt.co=q
            delay=rand.uniform(-2.3,3.9)
            for f in range(0,125,2):
                puff=sum(exp(-((f-a-delay)/7.2)**2) for a in base.GUSTS)
                wave=sin(f*.61+seed+j*2)+.52*sin(f*.91+j+3*seed)
                noise=rand.uniform(-.082,.082)
                if j==0:
                    sk.value=max(0.,min(1.,.246+.612*puff+(.185+.147*puff)*wave+noise))
                else:
                    sk.value=max(-.48,min(.86,.052+.102*puff+(.23+.21*puff)*wave+noise))
                sk.keyframe_insert('value',frame=f)
        count('wind lifted bills')
        ob.data.shape_keys.animation_data.action.name='HALL_Flutter_%02d'%n


def notices():
    bills_materials()
    for i,opts in enumerate(BILLS):bill(i,*opts)

# A few bills have survived a succession of gales because somebody added
# two turns of tarred cord over the head. Fine ends lift off the iron.
def cord(g,k,points,r,n=6):
    """Parallel transport a small polygon section round a hand-laid line."""
    v=None
    def rings():
        nonlocal v
        for j,p in enumerate(points):
            tangent=(points[min(len(points)-1,j+1)]-points[max(0,j-1)]).normalized()
            if v is None:v=tangent.orthogonal().normalized()
            u=v.cross(tangent).normalized()
            v=tangent.cross(u)
            yield [p+r*(cos(i*tau/n)*u+sin(i*tau/n)*v) for i in range(n)]
    g.loft(k,rings(),True)


def lashing(n,angle,colour):
    leg,top,az,stock,w,h,torn=BILLS[n]
    x,y,z0=base.POSTS[leg]
    z=top-h*.086
    g=group('Parcel_twine')
    def line(a,d,r):
        # The cord beds into the paper on one side and bare metal on the back.
        da=abs(atan2(sin(a-az),cos(a-az)))
        paper=max(0.,min(1.,.5+(.5*w/.056-da)*4))
        lift=.00252*paper
        height=z+d+.006*sin(a-angle)
        rr=shaft_radius(height)+r+lift
        return V((x+rr*sin(a),y-rr*cos(a),height))
    for j in (-1,1):
        loop=[]
        for i in range(61):
            a=angle+tau*i/60
            loop.append(line(a,.0023*j+.0011*cos(2*a+.35*j),.00142+rand.uniform(-.00016,.00027)))
        cord(g,colour,loop,.00138,6)
    count('double cord lashings')
    for way in (-1,1):
        loop=[]
        for i in range(21):
            f=tau*i/20
            loop.append(line(angle+.073*cos(f)+.048*way,.0049*sin(f*way),.0032+.0017*sin(2*f*way)))
        cord(g,colour,loop,.00159)
    count('knots')
    ends=[]
    for way in (-1,1):
        ln=rand.uniform(.039,.092)
        kinks=rand.uniform(-.106,.084)
        def loose(air):
            out=[]
            for i in range(17):
                t=i/16
                a=angle+way*(.056+.078*t)+kinks*sin(t*4)-air*.39*t*t
                d=-ln*t+.004*cos(5*t)*t+air*.009*t**2
                out.append(line(a,d,.0047+.0023*sin(t*8)+air*.0075*t*t))
            return out
        ends.append((loose(0),loose(1)))
    g=Stock('Tie_tails_%d'%n)
    air=Stock('Wind_delta')
    for basepath,windpath in ends:
        for path,part in ((basepath,g),(windpath,air)):
            cord(part,colour,path,.00128)
            for j in range(4):
                last=path[-1]
                u=V((.0018*sin(j*2),.0019*cos(j*2),-.0029-j*.00061))
                cord(part,'pulp' if j==1 else colour,[last,last+u,last+u*1.63+X*.0011],.00045,4)
        count('frayed cord ends')
    ob=g.make()
    ob.shape_key_add(name='Rest')
    ob.data.shape_keys.name='HALL_Hitches_%02d'%n
    sk=ob.shape_key_add(name='Wind')
    for vert,q in zip(sk.data,air.v):vert.co=q
    phase=rand.random()*tau
    for f in range(0,125,2):
        gust=sum(exp(-((f-t-1.8)/8.45)**2) for t in base.GUSTS)
        sk.value=max(0,min(1,.154+.52*gust+sin(f*.577+phase)*(.111+.218*gust)+.071*cos(f*.96-1.022*phase)))
        sk.keyframe_insert('value',frame=f)
    ob.data.shape_keys.animation_data.action.name='HALL_Ends_%02d'%n


def old_paper():
    g=group('Wheatpaste')
    # A few paper ghosts, fragments and failed tacks left around the new bills.
    for n,side in ((0,-1),(1,-1),(2,1),(4,-1),(5,1),(7,1),(9,-1),(11,1)):
        i,z,az,stock,w,h,torn=BILLS[n]
        p=on_leg(i,az+side*w/(.056*2),z-.022)
        offset=rand.uniform(-.012,.003)
        ragged(g,p,0,offset,.021,.017,.00082,'pulp',23)
        for j in range(9):
            u=side*rand.uniform(.002,.016)
            v=rand.uniform(-h*.57,.032)
            ragged(g,p,u,v,rand.uniform(.001,.006),rand.uniform(.0011,.009),.00085,
                rand.choice(('pulp','pulp','whiting')),10)
        for q in range(2):
            u=(.009+q*.016)*side
            v=.002*rand.uniform(-1,1)
            b=p(u,v,.0009)
            axis=(p(u,v,.002)-b).normalized()
            turned(g,'sludge',b,axis,[(.0041,-.001),(.0034,.0016)],7)
            turned(g,'steel',b,axis,[(.0024,.0009),(.0024,.0037),(.0017,.004)],6)
            count('orphan tacks')
            drip_trace(g,p,'tears',rand.uniform(.011,.049),.0014,u,v,layer=.00059,steps=8)
        count('scraps of old bills',10)
    lashing(0,-1.043,'pulp')
    lashing(2,-1.86,'sludge')
    lashing(4,.651,'tears')
    lashing(9,-.491,'pulp')



# Near trusses and exposed sheet hems ------------------------------------

def seat_rivet(p,r,k):
    """Rings of displaced primer behind the snap head. A few old rivets
    have been drilled out and refitted with square nuts and washers."""
    g=group('Rivet_seats')
    rr=Random(round(19369*p.x+9127*p.y+8393*p.z))
    r*=rr.uniform(1.28,1.59)
    edge=rr.choice(('raw','steel','bloom','iron','zinc','oxide','steel'))
    turned(g,edge,p,-Y,[(r,-.0006),(r,.0025),(.83*r,.004)],8,True,rr.random())
    count('rivet seats')
    if rr.random()<.32:
        turned(g,rr.choice(('lead','steel','copper','oxide','zinc')),p,-Y,
            [(.82*r,.003),(.83*r,.009),(.72*r,.011)],rr.choice((4,6,6)),False,rr.random())
        count('refitted heads')


def fold_lap(lip,h,j,k,slip):
    """Folded lower hems follow the sprung edges, including the openings.
    Edge bolts through the lip show on the sheltered face of the sheets."""
    g=group('Hem_strips')
    rr=Random(SEED+311*h+j)
    s=2*h-1
    n=V((s*SLOPE,0,1)).normalized()
    colour=rr.choice(('steel','oxide','lead','zinc','soot'))
    if k=='zinc':colour='zinc'
    profile_pts=[(.004,.001),(-.002,.001),(-.004,-.003),(-.004,-.012),
        (.000,-.016),(.011,-.017),(.013,-.014),(-.0004,-.013),(-.0006,-.003),(.004,-.003)]
    if s<0:profile_pts.reverse()
    g.loft(colour,([pt+Y*t+n*z for t,z in profile_pts] for pt in lip))
    count('returned seams')
    # A patch of old caulking breaks off halfway down each lap.
    for t in range(len(lip)-1):
        a,b=lip[t:t+2]
        if rr.random()<.54:
            u=rr.random()*.6
            beam(g,'sludge',a.lerp(b,u)+Y*.009-n*.017,a.lerp(b,u+rr.uniform(.06,.39))+Y*.009-n*.017,.011,.004,.0006)
    for d in PITCH_X:
        if (not h and d>2.55) or (j<9 and d<2.75) or rr.random() < (.44 if slip else .19):continue
        for a,b in zip(lip,lip[1:]):
            x=CX+s*(d+.092)
            u=(x-a.x)/(b.x-a.x)
            if not 0<u<1:continue
            p=a.lerp(b,u)+Y*.004
            turned(g,'oxide' if rr.random()<.4 else 'steel',p,-n,[(.015,.015),(.014,.019)],7)
            turned(g,rr.choice(('iron','steel','zinc')),p,-n,[(.010,.018),(.009,.029)],6,False,rr.random())
            count('lap nuts')


def spandrel_reeds():
    """Cast raised fillets, rib feet and a six-leaf detail where the
    diminishing open eyes meet. The rear face is left plain."""
    g=group('Knee_relief')
    x=base.POST_X[-1]
    for i in (1,2,3):
        y=base.POST_Y[i]
        for a,(d,r) in enumerate(((.203,.149),(.422,.074),(.535,.037))):
            c=V((x-d,y,T-r+.001))
            w=.043 if r>.05 else .031
            ct=c-Y*w
            n=(36,24,16)[a]
            edge='steel' if i==1 and a!=1 else 'old_blue'
            turned(g,edge,ct,-Y,[(r-.011,-.002),(r-.009,.004),(r-.005,.005),(r-.003,-.002)],n,True,cap=False)
            count('spandrel reeds')
            if a==2:continue
            # Heavy throat casting joins crown to horizontal plate
            for u in (-1,1):
                p=V((c.x+u*r*.26,y-.046,T-.035))
                beam(g,'iron',p,p+Z*.030,.016,.021,.002)
            # A second fillet turns over the slope of the brace
            a0=V((x-.05,y-.063,2.646))
            b=V((x-.737,y-.063,T+.003))
            if a==0:
                for z in (-.024,.025):
                    beam(g,'old_blue' if z>0 else 'steel',a0+Z*z,b+Z*z,.009,.007,.002)
        # An ornamental boss set in the web beneath the ring
        c=V((x-.181,y-.058,2.797))
        turned(g,'bottle',c,-Y,[(.054,-.024),(.053,.001),(.044,.006)],20)
        turned(g,'iron',c,-Y,[(.044,.005),(.044,.008),(.038,.011)],18)
        for a in range(6):
            u=V((sin(a*pi/3),0,cos(a*pi/3)))
            v=u.cross(Y)
            p=c-Y*.010
            ring=g.row([p+u*b+v*d for b,d in ((.009,0),(.024,-.009),(.034,0),(.025,.009))])
            tip=g.row([p+u*.023-Y*.006])[0]
            for j in range(4):g.face('steel' if i==1 else 'old_blue',(ring[j-1],ring[j],tip))
        turned(g,'copper' if i==1 else 'iron',c,-Y,[(.013,.009),(.012,.016),(.008,.019)],10)
        count('floral bosses')


def web_marks():
    """Safe working load stencils and replacement zinc stiffeners.
    The paint skips over the pits, particularly at the bottom of each web."""
    g=group('Load_marks')
    for iy,x,text,h in ((1,.531,'10 CWT',.063),(1,-1.107,'S.W.L.',.058),
                         (2,-1.135,'S.W.L.',.048),(2,.68,'10 CWT',.054),(3,.70,'10 CWT',.058)):
        y=base.POST_Y[iy]-.0046
        z=T+.067
        for j,ch in enumerate(text):
            u=x+(j-(len(text)-1)/2)*h*.803
            for word in TYPE[ch].split():
                path=[V((u+h*(int(word[t])-3)*.092,y,z+h*(int(word[t+1])-4.5)/9)) for t in range(0,len(word),2)]
                for a,b in zip(path,path[1:]):
                    v=(b-a).normalized()
                    l=v.cross(Y)*h*.077
                    a-=v*.002
                    b+=v*.002
                    if rand.random()<.19:a=a.lerp(b,.256)
                    for lo,hi in ((0,.27),(.27,1)):
                        p=a.lerp(b,lo)
                        q=a.lerp(b,hi)
                        edge=g.row((p-l,p+l,q+l,q-l))
                        g.face(rand.choice(('whiting','lime','lime','whiting','pulp')),edge)
        count('load stencils')
    # Gusset patches have an irregular, pale efflorescence under the two
    # upper square heads. These sit on the lit side below the hip joint.
    for iy in (1,2,3):
        x=base.POST_X[1]
        y=base.POST_Y[iy]
        for dx,z in ((-.036,2.721),(-.119,2.707),(-.713,T+.041),(-.148,T+.065),(-.410,T+.065)):
            def seat(u,v,h):return V((x+dx+u,y-(.0715 if dx in (-.036,-.119,-.713) else .074)-h,z+v))
            k=rand.choice(('whiting','tears','bloom','sludge','oxide'))
            for j in (-1,1):
                m='lime' if k=='whiting' and j==1 else k
                drip_trace(g,seat,m,rand.uniform(.022,.052),rand.uniform(.002,.0047),j*.009,-.009,.00053,7)
            count('seat stains')


# Pier histories ---------------------------------------------------------

POST_COAT={8:'slate',9:'holly',10:'linen',11:'holly',12:'slate',13:'bottle'}
WEATHER={'slate':-.036,'holly':-.002,'linen':-.045}

def pier_finishes():
    for k,rgb,r,m in [('slate',(.112,.156,.156),.41,.31),('holly',(.045,.114,.059),.46,.22),
                      ('linen',(.408,.353,.232),.51,.15),('bilge',(.104,.127,.095),.43,.41)]:
        surface(k,rgb,r,m)
        aged(k)


def ground_detail():
    """Seaweed and squeezed bitumen stay on the foot flange."""
    import craft
    for k,c in (('weed',(.109,.113,.024)),('kelp',(.135,.062,.019))):
        craft.vary(surface(k,c,.242,.05),hue=.015,value=.34,rough=.09,scale=95)
    g=group('Stranded_wrack')
    for i in (8,9,10,11):
        x,y,z=base.POSTS[i]
        p=V((x,y,z))
        for j in range(10 if i<11 else 6):
            a=rand.uniform(-1.78,1.24)
            if j%3==0:a=rand.choice((-1,1))*.86+rand.uniform(-.093,.135)
            axis=V((sin(a),-cos(a),0))
            flank=Z.cross(axis)
            root=p+axis*rand.uniform(.092,.117)
            drop=rand.uniform(.015,.042)
            width=rand.uniform(.004,.014)
            reach=rand.uniform(.019,.05)
            k=rand.choice(('weed','weed','kelp','brine'))
            old=None
            for b in range(8):
                t=b/7
                d=width*(1-.74*t**4)*(.7+.42*rand.random())
                mid=root+axis*t*.022+flank*(reach*(t-.25)+.005*sin(b*2))+Z*(.0588+drop*(1-t)**2+.003*sin(b)**2)
                new=g.row([mid+flank*s*d-axis*d*s*.75+Z*(.002 if s==0 else .001*cos(3*b+s)) for s in (-1,0,1)])
                if old:g.skin(k,old,new,True,False)
                old=new
            count('trapped seaweed lobes')
        for f in (-1,1):
            for j in range(4):
                center=p+X*(.105*f)+Y*(-.112)+Z*.059
                spot=V((rand.uniform(-.023,.027),rand.uniform(-.02,.019),0))
                r=rand.uniform(.003,.009)
                turned(g,rand.choice(('sludge','tar','weed','oxide')),center+spot,Z,[(r,-.002),(r*.69,r*.67)],6,True,rand.random())
                count('silt lumps')
        # bitten rubber-like edge where bitumen bedding has drawn out
        prev=None
        for j in range(24):
            u=j/23
            k=rand.random()
            c=p+X*(u*.24-.12)-Y*.143
            row=g.row([c+Y*d+Z*h for d,h in ((-.004*k,.001),(-.002*k,.007+.006*k),(.001,.013+.006*k))])
            if prev:g.skin('tar',prev,row,True,False)
            prev=row


def post_scrapes():
    """Cracked biscuit primer exposed in clusters at trolley, shoulder
    and rope heights. The wear pattern belongs to the individual post."""
    g=group('Primer')
    for leg,levels in ((8,(.712,1.05,1.97,2.433)),(9,(.615,1.162,1.645,1.96)),(10,(.865,1.236,1.603))):
        for j,z in enumerate(levels):
            a=rand.uniform(-1.19,.52)
            surf=on_leg(leg,a,z)
            for b in range(rand.randint(4,6)):
                u=rand.uniform(-.012,.012)
                v=rand.uniform(-.033,.032)
                w=rand.uniform(.0017,.0083)
                h=rand.uniform(.004,.019)
                ragged(g,surf,u,v,w,h,.00075,'pulp' if b%3 else 'lime',10)
                if b%2:ragged(g,surf,u,v,w*.68,h*.66,.00127,'sludge' if b==3 else 'oxide',7)
                count('primer flakes')
            drip_trace(g,surf,'tears' if j%2 else 'whiting',rand.uniform(.068,.149),.0021,.003,.01)
            count('post streaks')


# Small remnants of quay work left on the public side of the posts.

def twill(leg,z,material,phase):
    """Faded binding tape still caught round a pipe clamp. Wind reaches
    the near ends first. Sample along the bias to retain the cloth length."""
    g=group('Binding')
    p=V(base.POSTS[leg])+Z*z
    r=shaft_radius(z)
    old=None
    for j in range(37):
        u=j*tau/36
        c=p+(r+.0019)*(X*sin(u)-Y*cos(u))+Z*(.003*sin(2*u+phase)+.002*cos(3*u))
        row=g.row([c+Z*h for h in (-.009,.009)])
        if old:g.skin(material,old,row,True,False)
        old=row
    a=p+X*.021-Y*(r+.001)
    for i in (-1,1):
        d=V((i*.57,0,.81))
        turned(g,material,a,d,[(.006,-.016),(.010,-.014),(.011,.009),(.007,.012)],9)
    count('cloth ties')
    for j in range(2):
        rest=Stock('Loose_twill_%d_%d'%(leg,j))
        shape=Stock('Spare')
        curl=Stock('Spare')
        length=(.136,.092)[j]*rand.uniform(.93,1.085)
        width=(.013,.010)[j]
        # Slightly different cuts in the selvedge. Two strips pass either
        # side of the knot, clear of the paint throughout the swing.
        trims=[rand.uniform(-.03,.048) for k in range(6)]
        trims[2]+=.092
        for part,f,twist in ((rest,0,0),(shape,1,0),(curl,0,1)):
            old=None
            for step in range(14):
                row=[]
                for l,u in enumerate((-.99,-.76,-.56,.25,.58,.99)):
                    t=step/13
                    t=t*(1-trims[l]*t**5)
                    tilt=.064+.24*j-(.83+.21*j)*f
                    ang=tilt*(1-.64*t)+sin(t*6+phase)*.11
                    # Arc length of the strip projected down the shaft.
                    delta=(.009*(1-2*j) + length*(tilt*t+.13*t*t*sin(5*t+phase)))*t**.19
                    dy=.0027*sin(t*10+u+phase)+.0035*u*sin(t*7+1.63*j+twist*2)
                    dx=delta+width*u*cos(ang)+twist*.005*t*sin(t*6)
                    dz=-length*t*(1.-.425*tilt**2)+width*u*sin(ang)+twist*.008*t*t
                    row.append(p+V((max(-.078,min(.078,.021+dx)),max(-.079,-.0625-j*.008+dy),dz)))
                cur=part.row(row)
                if old:
                    for b in range(5):
                        k='pulp' if b==1 or (b==3 and j) else material
                        part.face(k,(old[b],cur[b],cur[b+1],old[b+1]),True)
                old=cur
            # Splayed warp ends are part of the cloth mesh so both shape
            # keys drive them. The six anchor samples sit on the cut edge.
            for l in range(6):
                root=part.v[old[l]]
                axis=(root-part.v[old[l]-6]).normalized()
                length_tip=.007+.008*(.5+.5*sin(l*7.8+leg*1.7+j))
                prev=None
                for m in range(5):
                    t=m/4
                    tip=root+axis*(length_tip*t-.001)
                    tip+=X*t*(.002*(l-2.5)+.003*sin(4*t+leg+l+twist))
                    tip.x=max(p.x-.078,min(p.x+.078,tip.x))
                    tip.y=max(p.y-.078,min(p.y-.058,tip.y))
                    w=.00129*(1-.69*t)
                    row=part.row([tip+X*d for d in (-w,w)])
                    if prev:part.skin('pulp' if l==1 else material,prev,row,True,False)
                    prev=row
                if part is rest:count('frayed warp ends')
        # Twist is additive on the gust. Limit its displacement against
        # both extremes of the wind so the fringe stays inside the pier.
        for a,b,c in zip(rest.v,shape.v,curl.v):
            for axis in (0,1):
                center=p[axis]
                lo,hi=center-.0789,center+.0789
                a[axis]=min(hi,max(lo,a[axis]))
                b[axis]=min(hi,max(lo,b[axis]))
                c[axis]=a[axis]+min(hi-max(a[axis],b[axis]),
                            max(lo-min(a[axis],b[axis]),c[axis]-a[axis]))
        ob=rest.make()
        thick=ob.modifiers.new('HALL_Selvedge','SOLIDIFY')
        thick.thickness=.00054
        ob.shape_key_add(name='Tied')
        ob.data.shape_keys.name=ob.name+'_flap'
        for ix,(part,label) in enumerate(((shape,'Blown'),(curl,'Twist'))):
            sk=ob.shape_key_add(name=label)
            for v,q in zip(sk.data,part.v):v.co=q
            for frame in range(0,125,2):
                gust=sum(exp(-((frame-a-phase-j)/7.8)**2) for a in base.GUSTS)
                f=frame*.52+phase+ix*.85-j*.64
                if not ix:
                    sk.value=min(1,max(0,.245+.57*gust+sin(f)*(.152+.128*gust)+.103*sin(.44*f)))
                else:
                    sk.value=.5+.347*sin(f*1.347)+.147*cos(f*.522)
                sk.keyframe_insert('value',frame=frame)
        ob.data.shape_keys.animation_data.action.name=ob.name+'_wind'
        count('loose ends')


def pier_hangings():
    import craft
    for k,c in (('ochre',(.469,.197,.031)),('madder',(.298,.037,.025)),('navy',(.022,.044,.078))):
        craft.vary(surface(k,c,.514 if k!='navy' else .26),scale=125,value=.35,rough=.13)
    twill(9,1.932,'ochre',.825)
    twill(8,2.062,'madder',3.45)
    g=group('Pier_plates')
    for leg,z,az,digit in ((8,2.364,-.16,'2'),(9,1.139,.165,'3'),(10,1.236,-.165,'4')):
        # Enamel bay disc, spun brass rim, paired steel screws. Kept
        # tight to the pipe on a bed of dark, tarred felt.
        p=on_leg(leg,az,z)
        center=p(0,0,.001)
        d=V((sin(az),-cos(az),0))
        t=Z.cross(d)
        turned(g,'tar',center,d,[(.032,-.011),(.035,-.001),(.035,.002)],22)
        turned(g,'steel',center,d,[(.035,.002),(.035,.005),(.033,.007)],26)
        turned(g,'navy',center,d,[(.031,.006),(.030,.0075)],26)
        for f in (-1,1):
            turned(g,'raw',center+t*(.024*f),d,[(.0037,.007),(.0031,.009)],8)
        for path in TYPE[digit].split():
            pts=[center+d*.0077+t*((int(path[k])-3)*.00357)+Z*((int(path[k+1])-4.5)*.00432) for k in range(0,len(path),2)]
            for a,b in zip(pts,pts[1:]):
                v=(b-a).normalized()
                beam(g,'lime',a-v*.0013,b+v*.0013,.0013,.0052,0,d)
        count('enamel numbers')
    # Two short lengths of keeper chain hanging from an abandoned fixing.
    for leg,az,z in ((8,-.63,1.196),(10,.29,1.942)):
        surf=on_leg(leg,az,z)
        p=surf(0,0,0)
        d=(surf(0,0,.01)-p).normalized()
        turned(g,'oxide',p,d,[(.014,-.002),(.015,.007),(.005,.008),(.005,.016),(.01,.017),(.009,.023)],8)
        for j in range(7):
            c=p-Z*(.017+.026*j)+d*.012
            u=(Z.cross(d)*cos(j*1.32)+d*sin(j*1.32))
            ring=[c+Z*(.018*cos(tau*k/12))+u*(.009*sin(tau*k/12)) for k in range(13)]
            cord(g,rand.choice(('steel','iron','raw','oxide')),ring,.00256,5)
            count('keeper links')


# Sheet repairs and leaky joints ------------------------------------------

def repairs_materials():
    import craft
    for k,c,r,m in (('ferric',(.245,.122,.082),.535,.33),
                     ('fresh',(.51,.548,.544),.347,.57),
                     ('resin',(.361,.274,.162),.526,.045)):
        surface(k,c,r,m)
        aged(k,True)
    # Thin yellowing fibreglass in diffuse sky. Both surfaces scatter.
    nt=MATS['resin'].node_tree
    nn=nt.nodes
    link=nt.links.new
    bs=craft.principled(MATS['resin'])
    mix=nn.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.348
    link(bs.outputs[0],mix.inputs[1])
    scat=nn.new('ShaderNodeBsdfTranslucent')
    link(bs.inputs['Base Color'].links[0].from_socket,scat.inputs[0])
    link(scat.outputs[0],mix.inputs[2])
    link(mix.outputs[0],nn.get('Material Output').inputs[0])
    tidy_nodes(nt,nn.get('Material Output'))


def sheet_repairs(panel,h,j):
    g=group('Underfelt')
    rng=Random(891+j+65*h)
    # Interpolate between rolled sections. Across the corrugation the
    # distance parameter is a fractional vertex index.
    def point(d,idx,lift):
        for a,b in zip(panel,panel[1:]):
            u=(d-abs(CX-a[0].x))/(abs(CX-b[0].x)-abs(CX-a[0].x))
            if u<=1:break
        i=int(idx)
        return a[i].lerp(a[i+1],idx-i).lerp(b[i].lerp(b[i+1],idx-i),u)-Z*lift
    repair={(0,12):(.81,1.21,30,60),(1,8):(3.18,3.51,24,54),(1,13):(2.08,2.35,35,56)}
    if (h,j) in repair:
        d0,d1,k0,k1=repair[h,j]
        old=None
        for idx in range(k0,k1+1):
            a=d0+rng.uniform(-.021,.012)
            b=d1+rng.uniform(-.013,.023)
            cur=g.row([point(d,idx,t) for d,t in ((a,.0003),(a+.016,.0037),(d0+.043,.0045),
                (d1-.038,.0058),(b-.014,.0042),(b,.0003))])
            if old:
                for i in range(5):
                    colour='tar' if i in (0,4) or idx in (k0+1,k1) else ('iron' if i==2 else 'soot')
                    g.face(colour,(old[i],old[i+1],cur[i+1],cur[i]),True)
            old=cur
        for idx in range(k0+3,k1-1,8):
            for d in (d0+.026,d1-.025):
                q=point(d,idx,.004)
                turned(g,rng.choice(('oxide','steel','lead')),q,-Z,[(.011,-.006),(.009,.007)],7)
        count('tarred repairs')
    # Ferric bleed from selected rows of fasteners below the purlins.
    rows={(1,7):3.7,(1,8):3.12,(1,9):2.49,(1,11):1.32,(1,12):.72,(1,15):1.92,
          (0,10):.72,(0,11):1.32,(0,12):1.92,(0,13):.72}
    if (h,j) not in rows:return
    start=rows[h,j]
    for at in rng.sample(range(12,77,8),2):
        length=min(4.51-start,rng.uniform(.492,1.05))
        k=rng.choice(('tears','sludge','bloom','oxide','whiting','tears'))
        prev=None
        for i in range(19):
            t=i/18
            u=at+.13*sin(7*t)+rng.uniform(-.08,.09)
            w=rng.uniform(.51,1.3)*(1.27-t**.54)*1.49
            cur=g.row([point(start+length*t,u+w*m,.00165) for m in (-1,0,1)])
            if prev and (t<.72 or rng.random()<.67):
                g.face(k,(prev[0],prev[1],cur[1],cur[0]),True)
                g.face(k if i%5 else 'sludge',(prev[1],prev[2],cur[2],cur[1]),True)
            prev=cur
        count('sheet streaks')


def mount_bracket(a,b,k,j):
    g=group('Gutter_shoes')
    c=b+X*.022
    beam(g,k,c-Y*.037,c+Y*.037,.041,.009,.001,X)
    beam(g,'steel' if j%3==1 else 'iron',a-Z*.051,c-Z*.014,.011,.018,.001)
    for side in (-1,1):
        p=c+Y*.023*side-Z*.005
        turned(g,('steel','oxide','zinc')[j%3],p,-Z,[(.012,-.001),(.011,.007),(.009,.01)],6,False,.3*j)
    count('bracket shoes')


def gutter_repairs():
    """Tin cuffs strapped either side of the weeps. The kicked edges of
    the newer ones are bright while the old ones have a rime of salts."""
    g=group('Slip_cuffs')
    for i,(x,y,z) in enumerate(base.GUTTER_LEAKS):
        def shell(a,d,r):
            return V((x+r*sin(a),y+d,z+.085-r*cos(a)))
        for way in (-1,1):
            c=way*(.083 if way<0 else .104)+rand.uniform(-.012,.005)
            k=rand.choice(('copper','oxide','iron','lead'))
            lean=rand.uniform(-.021,.021)
            width=rand.uniform(.016,.026)
            old=None
            for j in range(23):
                a=-1.49+2.98*j/22
                shift=lean*sin(a)+.0017*cos(a*7)+c
                cur=g.row([shell(a,shift+d*width,r) for d,r in (
                    (-1.04,.083),(-1.04,.090),(-.81,.092),(.68,.092),(.83,.094),(1,.094),(1,.082))])
                if old:
                    for q in range(6):
                        col='steel' if q in (1,4) else ('sludge' if q==5 else k)
                        g.face(col,(old[q],old[q+1],cur[q+1],cur[q]),True)
                old=cur
            for a in (-.78,-.21,.28,.93):
                p=shell(a,c+lean*sin(a),.092)
                n=V((sin(a),0,-cos(a)))
                turned(g,'steel' if way==1 else 'oxide',p,n,[(.009,-.002),(.009,.005),(.007,.008)],6,False,.36)
            count('weephole cuffs')
        # Ragged green stain under lip, wicking from the faulty socket.
        for q in range(6):
            end=rand.uniform(.31,.96)
            angle=rand.uniform(-.85,.85)
            k=rand.choice(('weed','steel','oxide','old_blue','sludge'))
            old=None
            for j in range(20):
                t=j/19
                a=angle+.137*sin(7*t+q)+.091*t
                r=rand.uniform(.033,.135)*(1-.86*t)
                d=.027+t*end
                cur=g.row([shell(a+m*r,d,.08586) for m in (-1,0,1)])
                if old and rand.random()>.076:g.skin(k,old,cur,True,False)
                old=cur
            count('wicking tracks')
        # A lip of solder holding the wet stain, pierced at its centre.
        old=None
        for j in range(25):
            a=tau*(j%24)/24
            u=rand.uniform(.023,.039)
            cur=g.row([shell(cos(a)*r/.085,sin(a)*r*.91,rr) for r,rr in
                ((.012,.086),(.014,.09),(.02,.089),(u,.087))])
            if not j:first=cur
            if j==24:cur=first
            if old:
                for l,k in enumerate(('sludge','raw','oxide')):
                    g.face(k,(old[l],old[l+1],cur[l+1],cur[l]),True)
            old=cur
        count('solder lips')


# Torn, salt-laden strands caught between diagonal and lower chord.
def cobwebs():
    surface('silk',(.37,.331,.227),.42,.12)
    for n,(iy,j,way,length) in enumerate(((1,2,1,.448),(1,4,-1,.40),(2,0,-1,.369),
                                         (2,4,1,.274),(3,2,-1,.32))):
        x=base.POST_X[1]
        a=x+(CX-x)*(NODE_FIRST+j*NODE_SPACING)
        b=x+(CX-x)*(NODE_FIRST+(j-way)*NODE_SPACING)
        c=V((a,base.POST_Y[iy]-.034,T+.134))
        diagonal=V((b-a,0,roof_z(b)-T-.273)).normalized()
        # One strand starts on the horizontal flange, one on the brace.
        # Sag of the intervening filaments is independent of the anchors.
        g=Stock('Salt_web_%d'%n)
        keys=[]
        def line(path,w,k):
            old=None
            for step,p in enumerate(path):
                d=path[min(step+1,len(path)-1)]-path[max(step-1,0)]
                v=d.cross(Y).normalized()*w
                u=(p.x-c.x)*way
                v0=max(0,p.z-c.z)
                t=max(0.,min(1.,v0/max(.001,u*abs(diagonal.z/diagonal.x))))
                delta=sin(t*pi)*min(u/.16,1)*V((-.013,.016,.006))
                new=g.row([p-v,p+v])
                keys.extend((p-v+delta,p+v+delta))
                if old:g.skin(k,old,new,True,False)
                old=new
        end=c+diagonal*length
        foot=c+way*X*(length*1.03)
        centre=foot.lerp(end,.44)-Z*.015-X*.041*way
        for tip in (end,foot):
            line([tip.lerp(centre,i/6)-Z*.014*sin(pi*i/6) for i in range(7)],.00109,'whiting')
        # A broken fan with only a few surviving scallops
        rays=[]
        for j in range(8):
            t=j/7
            ray=foot.lerp(end,t)-X*(.025*way*sin(t*pi))-Z*.025*sin(t*pi)
            rays.append(ray)
            if j in (0,7):continue
            line([c.lerp(ray,r/9) for r in range(3,10)],rand.uniform(.00049,.00104),'silk')
        for j in range(7):
            for radius in (.48,.617,.72,.862,1):
                if rand.random()<.32:continue
                p=c.lerp(rays[j],radius);q=c.lerp(rays[j+1],radius)
                off=V((-way*.005,-.002,-.004))
                line([p,(p+q)*.5+off,q],rand.uniform(.00045,.001),'silk')
        ob=g.make()
        ob.shape_key_add(name='Still')
        ob.data.shape_keys.name=ob.name+'_keys'
        sk=ob.shape_key_add(name='Bowing')
        for v,p in zip(sk.data,keys):v.co=p
        for f in range(0,125,3):
            wind=sum(exp(-((f-u-.713*n)/7.)**2) for u in base.GUSTS)
            sk.value=.22+.18*sin(f*.42+1.57*n)+wind*.59
            sk.keyframe_insert('value',frame=f)
        ob.data.shape_keys.animation_data.action.name=ob.name+'_breath'
        count('salt webs')


def eave_patches():
    """Underflange splice fishplates and mineral stains at the two
    projecting ends of the nearest stringer repairs."""
    g=group('Soffit_repairs')
    for n,(y,length,k) in enumerate(((-1.83,.388,'soot'),(-.33,.292,'oxide'),
                                   (1.72,.522,'lead'),(4.77,.307,'iron'))):
        x=base.POST_X[1]+.088
        z=T+.0038
        c=V((x,y,z))
        # Keep the plate at the tie line, facing the open eave.
        box(g,k,c-Z*.0018,(.080,length,.004),.009)
        holes=(4,3,4,3)[n]
        for j in range(holes):
            for f in (-1,1):
                p=c+X*(.021*f)+Y*((j/(holes-1)-.5)*(length-.062))-Z*.0036
                if (n,j,f) in ((0,2,1),(2,1,-1)):
                    turned(g,'oxide',p,-Z,[(.014,-.001),(.013,.001)],9)
                    turned(g,'tar',p,-Z,[(.008,.0009),(.008,.0016)],9)
                    count('empty bolt sockets')
                    continue
                turned(g,'sludge',p,-Z,[(.015,-.001),(.014,.002)],8)
                turned(g,rand.choice(('steel','iron','zinc','copper','oxide')),p,-Z,[(.011,.002),(.011,.01),(.009,.012)],6,False,rand.random())
        count('underflange plates')
    # A little condensation clings to the lower lip of the bright
    # flange in the near bay and to the worn gutter shoes.
    g=group('Lip_beads')
    rng=Random(773)
    for center in (-1.948,-1.659,-.778,-.217,.592,1.606):
        for j in range(5):
            r=rng.uniform(.0021,.0047)
            p=V((base.POST_X[1]+.088+rng.choice((-1,1))*.035,
                 center+rng.uniform(-.054,.054),T+.0039))
            if -2.025<p.y<-1.635 or -.477<p.y<-.182 or 1.46<p.y<1.98:p.z-=.004
            turned(g,'dew',p,-Z,[(r*.86,-.0006),(r,.38*r),(r*.76,r),(r*.42,1.23*r)],7,True)
            count('lip beads')
    g=group('Rook_marks')
    for i,x in ((1,-1.86),(1,-1.09),(1,.179),(1,1.493),(2,-.21),(2,.835)):
        y=base.POST_Y[i]
        def stain(u,v,h):
            return V((x+u,y-.068-h,T+.131+v))
        if x in (.179,1.493):
            def stain(u,v,h):return V((x+u,y-.074-h,T+.131+v))
            for t in range(3):
                u=rand.uniform(-.016,.023)
                ragged(g,stain,u,-.008,.009,.009,.0008,'whiting',13)
                drip_trace(g,stain,'lime' if t==1 else 'whiting',rand.uniform(.034,.083),.0026,u,-.009,.0011)
            count('salt spills')
        else:
            def ledge(u,v,h):return V((x+u,y-.0688-h,T+.133+v))
            def web(u,v,h):return V((x+u,y-.0041-h,T+.124+v))
            ragged(g,ledge,0,-.003,.017,.003,.00092,'whiting',9)
            for t in range(2):
                drip_trace(g,web,'lime' if t==1 else 'whiting',rand.uniform(.031,.091),rand.uniform(.0016,.004),t*.014,-.001,.00055)
            count('salt spills')


# Assembly -------------------------------------------------------------


def build():
    """Install one HALL collection in the current scene without changing frame."""
    global coll,rand
    MATS.clear();BATCH.clear();COUNTS.clear()
    rand=Random(SEED)
    coll=bpy.data.collections.new('HALL')
    bpy.context.scene.collection.children.link(coll)
    materials()
    patina()
    pier_finishes()
    repairs_materials()
    moisture_materials()
    columns()
    trusses()
    sheets()
    rand=Random(DRAINAGE_SEED)
    gutters()
    collars()
    rand=Random(FITTINGS_SEED)
    brackets()
    gussets()
    stringers()
    roof_hooks()
    rand=Random(PAPER_SEED)
    notices()
    rand=Random(PAINT_SEED)
    blemish_materials()
    column_erosion()
    weeping_joints()
    rand=Random(CASTING_SEED)
    foundry_mark(8,-.916,.569,'1896')
    foundry_mark(9,.168,.561,'1912')
    chalk_strokes()
    crimped_repair()
    rand=Random(BRACING_SEED)
    wind_rods()
    joint_detail()
    rand=Random(BEADS_SEED)
    surface_moisture()
    rand=Random(CORD_SEED)
    old_paper()
    failed_leadwork()
    drip_rails()
    bay_pins()
    rand=Random(SEED+2881)
    spandrel_reeds()
    web_marks()
    ground_detail()
    post_scrapes()
    pier_hangings()
    gutter_repairs()
    cobwebs()
    eave_patches()
    for g in BATCH.values():
        g.make()
    # Keep the counts, release Python-side copies of the static meshes.
    BATCH.clear()
    print('HALL tally',COUNTS)
