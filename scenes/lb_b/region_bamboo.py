"""One more portion | west rack. All dimensions metres. Build stages at foot.

Shared rack and steamers are built in world space with local child meshes.
The form_steamers and rim helpers keep the additions attached to that survey.
The hook, ladle and water column use the two base.LADLE_* points.
Procedural materials use shared.linear, via shared._mat, for all swatches.
No external dependencies beyond the scene, kit and Blender.
"""
import bpy, base, shared as s, craft, random
from math import sin,cos,pi,tau,sqrt,exp,atan2
from mathutils import Vector as V, Euler

P='BAMBOO_'
SEED=9644
SEED_STEAM=SEED+1
SEED_LADLE=SEED+51
SEED_FRINGE=SEED+62
SEED_FOLIAGE=SEED+220
SEED_RACK=SEED+74
SEED_COILS=SEED+40
SEED_TEA=SEED+103
SEED_MORTAR=SEED+260
SEED_FLOOR=SEED+52
SEED_GRIP=SEED+86
SEED_CROCK=SEED+122
SEED_SKIN,SEED_STEM_X,SEED_STEM_Y=382,23,85

N_TILES=26
N_HOOKS=11
N_CROCKS,N_BOTTLES,N_LIDS=15,9,6
N_TIES,N_MATS,N_TINS,N_HAMPERS=4,12,3,2
N_SACKS,N_JARS,N_PACKS,N_BULBS=6,7,14,28
N_FIBRES,N_DROPS=38,29
XW,XE=base.RACK_X
YS,YN=base.RACK_Y
TOP=base.RACK_TOP
TOOL_Y=(1.183,1.355,1.709,1.894,2.025,2.173,2.424,2.757,2.935,3.291,3.759)
RAIL_X=-1.445
RAIL_Z=base.LADLE_HOOK[2]-.014
TOOL_X=RAIL_X+.048
LOW=base.RACK_POS[2]+.178
# Fixed layouts and counts for the prop groups with individual placements.
SHELF_ORDER=('cbbcccbcccbc','bcccbccbcbbc')  # crocks / bottles
TILTED_TILES=(0,3,7,9,14,15,21)
CHIPPED_KNOBS=(2,7,16)
FRAYED_SEAMS=(0,2,5)
CLEAVER_HOOKS=(3,4,5)
OTHER_TOOLS=(0,2,6,7)
TIES=((1.268,.04,'twine'),(2.12,.060,'cord'),(2.723,.053,'twine'),(2.783,.041,'brass'))
OIL_TINS=((1.346,.126),(1.693,.077),(2.137,.126))
SPARE_LIDS=((1.315,.171,.16),(1.799,.185,-.33))
TORN_SPLITS=((.18,0),(1.62,0),(.805,1),(-.336,2),(1.097,3))
REPAIRS=((0,1.217),(2,.104),(3,-.794))
SLIDING=((1,.81,9,38),(2,-.437,42,69),(2,1.46,63,96),(1,-.285,83,113))
N_CLEAVERS,N_TOOLS,N_TILTED=len(CLEAVER_HOOKS),len(OTHER_TOOLS),len(TILTED_TILES)
N_TORN,N_REPAIRS,N_SLIDING=len(TORN_SPLITS),len(REPAIRS),len(SLIDING)

ZERO=(0,0,0)
M={}
rng=random.Random(SEED)
U=rng.uniform
pick=rng.choice


# ---- Metals, wood and mesh helpers

def materials():
    def m(key,c,rough=.52,metal=0,grain=22,depth=.00024,st=(1,1,1),wear=None,coat=0,var=.44):
        M[key]=s._mat(P+key,c,rough,metal,grain,depth,st,wear,coat,var)
    m('steel','#C4BCB2',.255,.93,54,.000035,var=.24)
    m('tin','#9BA4A3',.34,.78,33,.00010,wear='#49352B')
    m('polish','#D1CDC0',.165,.96,76,.000017,var=.14)
    m('brass','#AC7E47',.34,.74,52,.00017,wear='#4B3427')
    m('oxide','#493F39',.49,.59,20,.00038,wear='#914629')
    m('iron','#373737',.43,.69,38,.00032,wear='#6C4433')
    m('char','#352520',.41,.06,27,.00022,(1,1,.23),'#9C532F')
    m('twine','#C19C69',.77,0,85,.00022)
    m('teak','#79432A',.51,.01,18,.00034,(3,.23,4),'#36261D')
    m('oak','#966041',.45,.02,20,.00028,(2,2,.3),'#563623')
    m('drip','#D2D9D1',.065,.02,0)
    w=craft.principled(M['drip'])
    w.inputs['Transmission Weight'].default_value=.83
    w.inputs['IOR'].default_value=1.333

def polar(a,r,z):return V((r*cos(a),r*sin(a),z))
def empty(n,p,a=0):
    return s._obj(P+n,None,p,(0,0,a),None,C)
def box(n,p,sz,m='teak',bevel=.002,rot=ZERO,parent=None):
    ob=s._mesh(P+n,s._cuboid(ZERO,sz),s._FACES,M[m],p,rot,parent,C)
    if bevel:
        b=ob.modifiers.new(P+'worn arris','BEVEL')
        b.width=bevel
        b.segments=2
        b.harden_normals=True
    return ob

class Batch:
    """Compact static batches by prop or region. Profile rows ordered bottom to top."""
    def __init__(self):
        self.v=[];self.f=[];self.mats={};self.sl=[];self.sm=[]
    def face(self,indices,m,smooth=True):
        self.f.append(indices)
        self.sl.append(self.mats.setdefault(m,len(self.mats)))
        self.sm.append(smooth)
    def rows(self,rows,m,closed=True,caps=True,smooth=True):
        initial=len(self.v)
        n=len(rows[0])
        for j,row in enumerate(rows):
            start=len(self.v)
            self.v.extend(row)
            if not j:continue
            mat=m if type(m)==str else m[j-1]
            for i in range(n if closed else n-1):
                a=start+i;b=start+(i+1)%n
                self.face((a-n,b-n,b,a),mat,smooth)
        if caps:
            self.face(tuple(range(initial+n-1,initial-1,-1)),m if type(m)==str else m[0],False)
            self.face(tuple(range(start,start+n)),m if type(m)==str else m[-1],False)
    def turn(self,p,profile,m,n=20,scale=(1,1,1),rot=ZERO,warp=None,caps=True):
        org=V(p);q=Euler(rot).to_matrix()
        rows=[]
        for j,(r,z) in enumerate(profile):
            row=[]
            for i in range(n):
                a=i*tau/n
                rr,zz=warp(r,z,a,j) if warp else (r,z)
                row.append(org+q@V((rr*cos(a)*scale[0],rr*sin(a)*scale[1],zz*scale[2])))
            rows.append(row)
        self.rows(rows,m,caps=caps)
    def tube(self,pts,r,m,n=7,caps=True):
        pts=list(map(V,pts)); rows=[];u=None
        for i,p in enumerate(pts):
            d=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            if u is None:u=d.orthogonal().normalized()
            w=d.cross(u).normalized(); u=w.cross(d)
            ri=r[i] if isinstance(r,(list,tuple)) else r
            rows.append([p+ri*(cos(tau*k/n)*u+sin(tau*k/n)*w) for k in range(n)])
        self.rows(rows,m,caps=caps)
    def bead(self,p,r,m,n=8,b=5,rot=ZERO,warp=None):
        if type(r) in (int,float):r=(r,r,r)
        self.turn(p,[(sin(pi*(j+.18)/(b-.64)),-cos(pi*(j+.18)/(b-.64))) for j in range(b)],m,n,r,rot,warp)
    def band(self,p,r,z,h,m,n=24,scale=(1,1,1),rot=ZERO):
        e=min(.0014,h*.26,r*.08)
        self.turn(p,[(r-e,z),(r,z+e),(r,z+h-e),(r-e,z+h)],m,n,scale,rot)
    def done(self,name,p=ZERO,rot=ZERO,parent=None):
        me=bpy.data.meshes.new(P+name)
        me.from_pydata(self.v,[],self.f)
        for k in self.mats:me.materials.append(M[k])
        me.polygons.foreach_set('material_index',self.sl)
        me.polygons.foreach_set('use_smooth',self.sm)
        me.update()
        return s._obj(P+name,me,p,rot,parent,C)


# ---- Ladle and cantilever

def ladle():
    """Hammered steel, riveted ears. Find the lowest point after forming the lip."""
    b=Batch()
    a=.63
    # Bowl in XZ, open to -Y, shallow undulations and two separate sharp dents.
    rows=[];mats=[]
    prof=[(.071*sin(t),.051*cos(t),'steel') for t in [(.006+i*.0866) for i in range(19)]]
    prof.extend([(.072,.001,'polish'),(.0726,-.0005,'polish'),(.0719,-.002,'polish'),
                 (.0705,-.0023,'polish'),(.0696,-.001,'steel')])
    prof += [(.0696*sin(i*.0866+.006),.0494*cos(i*.0866+.006),'steel') for i in range(17,-1,-1)]
    for r,y,m in prof:
        row=[]
        for j in range(88):
            u=tau*j/88
            x=r*cos(u);z=r*sin(u)*.978
            dent=.0031*exp(-((x-.032)**2+(z+.039)**2)/.000145)+.0026*exp(-((x+.049)**2+(z-.006)**2)/.000093)
            d=.00058*sin(130*x+85*z)*cos(71*z)+.00022*sin(204*z)*sin(110*x)
            d+=.0037*exp(-((x-.039)**2+(z+.038)**2)/.00018)+.0023*exp(-((x+.037)**2+(z-.029)**2)/.00036)
            d+=.0012*sin(u*6+1)*(r/.071)**3+dent
            row.append(V((x*(1-.14*d/.071),y+.07*z-d,z*(1-.14*d/.071))))
        rows.append(row);mats.append('hammer' if m=='steel' else 'lip')
    b.rows(rows,mats)
    bottom=min(b.v,key=lambda p:p.z).copy()
    b.v=[p-bottom for p in b.v]
    # Offset stamped tang, dished around the bowl then crimped to a rib.
    profile=[(.014,.044,.045),(.017,.048,.043),(.017,.054,.0385),(.015,.060,.033),
             (.013,.066,.025),(.013,.072,.017),(.012,.079,.012),(.010,.093,.009),
             (.009,.106,.007),(.009,.139,.005),(.0095,.197,.003),(.011,.238,.003),
             (.012,.258,.003),(.013,.272,.003)]
    rows=[]
    for rad,z,y in profile:
        pts=[]
        for i in range(28):
            t=tau*i/28
            x=rad*cos(t)
            # Rolled bevel flanks and a narrow concave centre on the facing side.
            d=.0023*sin(t)+.0017*cos(t)**2-.0015
            if z<.075:d-=.0035*cos(t)**2
            pts.append(V((x,y+d,z-bottom.z)))
        rows.append(pts)
    b.rows(rows,'lip')
    for dx,z,back,front in [(-.007,.053,.040,.034),(.007,.053,.040,.034),(0,.066,.026,.020)]:
        # Long rivets are peened to the shell.
        b.tube([(dx,front,z-bottom.z),(dx,back,z-bottom.z)],.00255,'iron',9)
        b.bead((dx,front,z-bottom.z),(.0037,.0021,.0039),'brass',12)
        b.bead((dx,back,z-bottom.z),(.0035,.0023,.0035),'polish',12)
    for side in [-1,1]:
        b.tube([(side*rr*.84,yy+.0014,zz-bottom.z) for rr,zz,yy in profile[6:]],.00142,'lip',6)
    # Condensed beads cling to the outside of the metal. The lower rim belongs to LIFE.
    local=random.Random(SEED_LADLE)
    for j in range(23):
        a1=local.uniform(2.01,5.36)
        r=local.uniform(.031,.067)
        x=r*cos(a1);z=r*sin(a1)*.978
        dent=.0031*exp(-((x-.032)**2+(z+.039)**2)/.000145)+.0026*exp(-((x+.049)**2+(z-.006)**2)/.000093)
        d=.00058*sin(130*x+85*z)*cos(71*z)+.00022*sin(204*z)*sin(110*x)
        d+=.0037*exp(-((x-.039)**2+(z+.038)**2)/.00018)+.0023*exp(-((x+.037)**2+(z-.029)**2)/.00036)
        d+=.0012*sin(a1*6+1)*(r/.071)**3+dent
        y=.051*sqrt(1-(r/.071)**2)+.07*z-d
        wid=local.uniform(.0006,.0019)
        b.bead(V((x,y,z))-bottom,(wid,wid*.87,wid*1.25),'drip',8,5)
    b.turn((0,.003,0),[(.010,.338),(.014,.34),(.014,.36),(.015,.364),(.014,.371),
              (.0125,.39),(.014,.45),(.016,.481),(.015,.494),(.012,.5),(.005,.502)],
              ['brass','brass','polish','char','char','char','char','char','char','brass'],24)
    for z in [.344,.356,.48,.485]:
        b.band((0,.003,0),.0144 if z<.46 else .0161,z,.0018,'iron',22)
    for i in range(7):
        b.tube([((.01435-.00015*i)*cos(t),.003+(.01435-.00015*i)*sin(t),.374+i*.00215+.0013*sin(t+1)+.00215*t/tau) for t in [j*tau/16 for j in range(17)]],.00128,'twine',5)
    for t in [.2,3.31]:
        b.tube([(.014*cos(t),.003+.014*sin(t),.374),(.015*cos(t),.003+.015*sin(t),.383),(.014*cos(t),.003+.014*sin(t),.39),(.017*cos(t-.38),.003+.017*sin(t-.38),.395)],.00146,'twine',5)
    b.tube([(0,.003,.495),(-.010,.002,.504)]+[(.013*cos(t),.001,.51359+.0138*sin(t)) for t in [-pi-.86-k*4.6/22 for k in range(23)]]+[(0,.002,.496)],.0027,'iron',9)
    b.done('soup ladle',base.LADLE_TIP,(0,0,a))

def rail():
    x,y,z=base.LADLE_HOOK
    b=Batch()
    box('plate',(XW+.013,y,z-.127),(.026,.117,.32),'oxide',.004)
    b.tube([(XW+.02,y,z-.014),(x-.084,y,z-.014),(x-.067,y,z-.014)],.012,'iron',16)
    b.tube([(XW+.012,y,z-.275),(-1.34,y,z-.025)],.010,'oxide',10)
    for xx in [XW+.042,-1.34,-1.18,-1.11,x-.079]:
        b.tube([(xx-.009,y,z-.014),(xx+.009,y,z-.014)],.0139 if xx>XE else .0154,'oxide',12)
    b.tube([(-1.17,y,z-.014),(-1.12,y,z-.014)],.014,'tin',14)
    # Curved hook through handle ring, below upper line.
    b.tube([(x-.083,y,z-.014),(x-.048,y,z-.013),(x-.023,y+.009,z-.015),(x-.006,y+.010,z-.0091),
            (x+.002,y,z-.0091),(x+.012,y-.017,z-.006),(x+.012,y-.021,z-.0041)],.004,'iron',10)
    for yy in [y-.037,y+.037]:
        for zz in [z-.253,z-.013]:b.bead((XW+.027,yy,zz),.009,'tin')
    # A galvanized splice and a copper wire seizure.
    b.tube([(-.983,y,z-.014),(-.928,y,z-.014)],.0138,'tin',14)
    for j in range(9):
        xx=-.956+j*.0036
        b.tube([(xx+.0036*i/16,y+.0148*cos(tau*i/16),z-.014+.0148*sin(tau*i/16)) for i in range(17)],
               .00188,'brass' if j%3 else 'oxide',5)
    for i in range(4):
        st=-.774-i*.0328
        b.tube([(st,y,z-.014),(st-.0045,y,z-.014)],.0124,'oxide',14)
    b.done('wall arm and sleeves')


# ---- Pantry and wall

def pantry_materials():
    def add(name,h,rough=.4,met=0,grain=18,d=.00028,st=(1,1,1),w=None,coat=0,var=.43):
        M[name]=s._mat(P+name,h,rough,met,grain,d,st,w,coat,var)
    add('salt','#C6C0AB',.29,0,30,.00022,(1,1,1),'#83644A',.24,.19)
    add('sage','#78988C',.32,0,21,.00032,(1,1,1),'#77462F',.21,.3)
    add('moss','#515A3E',.39,0,25,.00021,(1,1,1),'#4D3823',.18)
    add('soy','#45322B',.29,0,17,.00027,(1,1,2),'#85543B',.36)
    add('plum','#743935',.34,0,16,.00017,(1,1,1),'#392D29',.15)
    add('ink','#2D4560',.3,0,24,.00012,(1,1,2),'#886648',.29)
    add('stone','#A4633B',.38,0,33,.00026,(1,1,2),'#734026',.19)
    add('kiln','#392F26',.25,0,21,.00025,(1,1,7),None,.5)
    add('celadon','#A4B097',.33,0,18,.00026,(1,1,1),'#765636',.34)
    add('molasses','#432D20',.19,.1,12,.00011,(2,2,.67),None,.5)
    add('glass','#273F2C',.15,.07,16,.00011,(1,1,.45),None,.6)
    add('teal','#27544D',.32,.24,22,.00026,(1,1,.7),'#874C32',.18)
    add('rust paint','#914733',.43,.19,22,.00029,(1,1,.7),'#492920')
    add('ochre','#BF813C',.42,.21,23,.00035,(1,1,.8),'#593A2D')
    add('clay','#936141',.67,0,55,.0004)
    add('coal','#261F1C',.72,0,35,.00023)
    add('mortar','#645F50',.82,0,54,.00053)
    add('paper','#D2B579',.74,0,33,.00022)
    add('seal','#AC3823',.49,0,24,.00025,(1,1,1),'#BB7645')
    add('straw','#C29056',.53,0,21,.00025,(1,1,7),'#8D653A')
    add('reed','#E3BE82',.55,0,21,.00022,(1,1,6),'#B78449')
    add('split','#B3763A',.49,0,21,.00032,(1,1,6),'#683C25')
    add('burnt','#62391E',.53,0,33,.00023,(1,1,6),'#362318')
    add('bean','#9F6A3A',.76,0,38,.00023,(1,1,.2),'#70452A')
    add('leaf','#777740',.65,0,57,.00031,(1,1,.24),'#9C6230')
    add('chive','#5C5D39',.62,0,42,.0002,(1,1,.22))
    add('linen','#B9AB83',.8,0,32,.00046,(1,1,1),'#8A6545')
    add('flour','#DDD3B9',.82,0,64,.0005,(1,1,1),'#816A50')
    add('blue cotton','#3E5A64',.84,0,63,.00058,(1,1,1),'#736E5C')
    add('cord','#7A502C',.76,0,62,.00046)
    add('skin','#B66752',.72,0,47,.00021,(7,7,.47),'#713730')
    add('oil','#4E2A12',.17,.07,33,.00009,(2,2,.4),None,.48)
    add('wax','#AA9056',.56,0,49,.00021)
    add('tile','#ACAD98',.34,0,15,.0003,(1,1,.4),'#907658',.24,.21)
    add('tile old','#999A84',.4,0,16,.00024,(1,1,.4),'#724D34',.12,.3)

def splashback():
    """Low two-course backsplash in the part of the wall wetted by steam."""
    y0=base.WEST_SPLIT+.018
    pitch=.225
    box('grout',(XW+.005,y0+pitch*6.5,1.116),(.01,pitch*13,.454),'mortar')
    for i in range(N_TILES):
        y=y0+(i%13+.5)*pitch;z=1.004+(i//13)*pitch
        t=pick([-1,1])*U(.009,.019) if i in TILTED_TILES else U(-.003,.003)
        box('crazed tile',(XW+U(.012,.014),y+U(-.0006,.0006),z+U(-.0005,.0005)),
            (.012,.220,.220),pick(['tile','tile','tile old','tile','celadon']),.0022,(t,U(-.008,.008),U(-.007,.007)))
    b=Batch()
    for j in range(7):
        y=U(1.122,3.9);z=pick([1.104,1.326])
        for k in range(rng.randint(2,6)):
            b.bead((XW+.018,y+U(-.01,.01),z-U(.003,.052)),(.002,U(.001,.004),U(.005,.048)),'mortar',6,4)
    b.done('old grout and splash')
    box('splash trim',(XW+.023,y0+6.5*pitch,TOP+.014),(.044,13*pitch,.031),'teak',.0025)
    box('cap strip',(XW+.012,y0+pitch*6.5,1.347),(.022,13*pitch,.007),'mortar',.0016)

def label(b,p,r,z,h,angle,half,m='paper',ink='seal',n=14):
    """Patch of peeling paper with ruled margins and a rice ear in faded ink."""
    v=V(p)
    if ink==m:ink='soy'
    def pt(t,level,delta):
        wave=.0013*sin(t*5.83+z*20)+.00075*sin(t*17.48)
        peel=(.014*max(0,-t)**5*(1-level)**2+.0075*max(0,t)**5*level)
        return v+polar(angle+t*half,r+delta+peel,z+level*h+.002*t+wave)
    def patch(lo,hi,span,mat,depth):
        rows=[]
        for u in (lo,hi):
            rows.append([pt(span*(i*2/n-1),u,depth) for i in range(n+1)])
        b.rows(rows,mat,False,False)
    patch(0,1,1,m,0)
    patch(.08,.119,.92,ink,.00051)
    patch(.8,.87,.94,ink,.00054)
    patch(.91,.94,.96,ink,.00058)
    # Worn bean-stamp and the arc of a leaf.
    for side in [-1,1]:
        b.tube([pt(side*(.06+.34*t),.26+.44*t-.061*sin(t*pi),.0009) for t in [i/6 for i in range(7)]],.00079,ink,4)
        for i in range(4):
            t=i*.18
            x=side*(.12+.34*t)
            y=.30+.36*t
            b.rows([[pt(x+side*.025,y,.001),pt(x+side*.036,y,.001)],
                    [pt(x+side*.105,y-.018,.001),pt(x+side*.097,y+.069,.001)],
                    [pt(x+side*.21,y+.047,.001),pt(x+side*.211,y+.053,.001)]],ink,False,False)
        for t in [.63,.77]:
            b.rows([[pt(side*t,.33,.001),pt(side*(t+.06),.33,.001)],
                    [pt(side*t,.61,.001),pt(side*(t+.06),.61,.001)]],ink,False,False)
    b.rows([[pt(-.07,.64,.001),pt(.07,.64,.001)],[pt(-.07,.733,.001),pt(.07,.733,.001)]],'ochre',False,False)

def paper_seal(b,p,r,h,j):
    rows=[]
    for k,(rr,z,wr) in enumerate([(.5,.004,0),(1.04,.001,.024),(1.061,-.003,.029),
                              (1.05,-.012,.02),(1.14,-.016,.12),(1.21,-.021,.21),(1.33,-.029,.28)]):
        ring=[]
        for i in range(42):
            a=tau*i/42
            ripple=.7*sin(11*a+j)+.4*sin(7*a-2*j)
            ring.append(V(p)+polar(a,(rr+ripple*wr)*r,h+z+.0028*(k/6)*(sin(a*3)+ripple)))
        rows.append(ring[::-1])
    b.rows(rows,['paper','paper','paper','twine','paper','linen'],caps=False)
    b.tube([V(p)+polar(tau*i/20,r*1.087,h-.011+.0014*sin(i*.9)) for i in range(21)],.0021,'cord',6)
    for k in [1,-1]:
        b.tube([V(p)+polar(-.47,r*1.087,h-.011),V(p)+polar(-.48+.25*k,r*1.427,h-.015),
                V(p)+polar(-.50+.42*k,r*1.649,h-.04)],.0012,'cord',5)

def stopper(b,p,r,z,m='wax',n=14):
    b.turn(p,[(r*.88,z-.003),(r,z),(r*1.05,z+.011),(r*.94,z+.015)],m,n)

def ceramic_lid(b,p,r,m,j,knob=True,n=20):
    # Loose glazed covers have a biscuit underside and a tiny ink band.
    h=r*.33
    b.turn(p,[(r*.83,-.001),(r,.002),(r,h*.46),(r*.91,h*.58),(r*.8,h*.64),(r*.34,h),(r*.13,h)],
               ['clay',m,'kiln',m,m,m],n)
    if knob:
        def chip(rr,zz,a,k):
            if j in CHIPPED_KNOBS and k>=2 and cos(a+.46)>.52:
                return rr*.53,zz-.004
            return rr,zz
        b.turn(p,[(r*.15,h*.91),(r*.13,h*1.32),(r*.25,h*1.60),(r*.24,h*1.81),(r*.16,h*1.91)],m,12,warp=chip)

def crock(b,p,r,h,j,m=None,n=20):
    m=m or pick(['stone','celadon','soy','plum','moss','sage','kiln','salt','ink'])
    foot=U(.54,.86)
    neck=U(.45,.83)
    waist=U(.21,.54)
    ring=pick(['kiln','ink','stone','salt','soy',m,m])
    pars=[(foot,0),(foot+.02,.04),(.87,.10),(.98,waist),(1,.61),(.98,.66),(.97,.69),(.93,.76),
          (neck,.86),(neck*.95,.91),(neck+.028,.93),(neck+.025,.99),(neck,1)]
    def warp(rr,zz,a,k):return rr*(1+.012*cos(3*a+j)+.006*sin(a*6+zz*28)),zz+.00075*sin(3*a+.4*j)
    b.turn(p,[(r*w,h*z) for w,z in pars],['clay','clay',m,m,m,ring,m,m,m,'clay',m,'clay'],n,warp=warp)
    if j%4==0:
        b.band(p,r*.996,h*.55,.0027,ring,n)
        b.band(p,r*1.002,h*.595,.0017,ring,n)
    if j%5==3:
        label(b,p,r*1.011,h*.39,h*.235,U(-1.03,.28),.59)
    ceramic_lid(b,V(p)+V((.001,U(-.002,.002),h)),r*(neck+.075),pick([m,m,m,'soy','oak']),j,j%5!=4,n)
    if j in (1,6,10,14):paper_seal(b,p,r*(neck+.073),h+.001,j)
    if h>.20:
        for a in [0,pi]:
            b.tube([V(p)+polar(a,r*(.91+.19*sin(pi*t/8)),h*(.733-.27*t/8)) for t in range(9)],r*.055,'soy',7)

def preserve(b,p,r,h,j):
    begin=len(b.v)
    m=pick(['glass','molasses','teal','glass','soy'])
    k=U(.29,.51)
    sh=U(.62,.78)
    b.turn(p,[(r*.86,0),(r,.006),(r,h*(sh-.09)),(r*.97,h*sh),(r*.77,h*(sh+.046)),(r*k,h*(sh+.1)),
              (r*k,h-.021),(r*k*1.19,h-.017),(r*k*1.19,h-.004),(r*k,h)],m,18)
    stopper(b,p,k*r,h,pick(['rust paint','wax','twine','tin','seal']))
    if j in (0,5,7):paper_seal(b,p,r*k*1.19,h+.011,j)
    if j%4!=3:label(b,p,r+.00065,h*.19,h*U(.20,.34),U(-1.11,.3),U(.79,1.88),
                    pick(['linen','paper','seal','salt']),pick(['ink','seal','teal','soy']))
    if j%3==0:
        b.band(p,k*r+.003,h-.024,.010,'twine',16)
        b.tube([V(p)+V((k*r,0,h-.019)),V(p)+V((r*.8,.013,h-.042)),V(p)+V((r,.012,h-.096))],.0016,'twine',5)

    if j in (0,2,4,7):
        # Dried drips wind down from the outside of the lip onto the shoulder.
        a=-.749+.27*cos(j)
        b.tube([V(p)+polar(a+da,rr,zz) for da,rr,zz in [
            (0,r*k*1.19,h-.009),(.03,r*k,h-.025),(.05,r*k,h*(sh+.099)),
            (.09,.77*r,h*(sh+.045)),(.12,.98*r,h*sh),(.11,r,h*(sh-.085)),(.14,r,h*(sh-.19))]],
            [.00189,.00257,.0021,.004,.0033,.0021,.00167],'oil',6)
    if j in (1,3,5):
        # A warped base tips the top a few degrees. Paper chocks bear the low edge.
        a={1:.043,3:-.056,5:.052}[j]
        q=Euler((a,.019,j*.54)).to_matrix()
        for i in range(begin,len(b.v)):
            b.v[i]=V(p)+q@(V(b.v[i])-V(p))+V((0,0,.0012))
        b.band(p,r*.87,-.0004,.0026,'paper',9)

def wall_shelves():
    b=Batch()
    seq=SHELF_ORDER
    j=k=0
    for row,(y0,length,top) in enumerate([(YS+.02,1.376,1.496),(2.527,1.61,1.579)]):
        box('shelf',(XW+.141,y0+length/2,top-.018),(.28,length,.036),'teak',.0038)
        for y in [y0+.065,y0+length*.57,y0+length-.08]:
            box('wall plug',(XW+.011,y,top-.094),(.022,.063,.121),'teak',.0016)
            box('upright',(XW+.034,y,top-.144),(.023,.047,.219),'iron',.002)
            b.tube([(XW+.04,y,top-.213),(XW+.233,y,top-.038)],.012,'oxide',8)
            for z in [top-.232,top-.094]:b.bead((XW+.046,y,z),.006,'brass')
        for w,t in enumerate(seq[row]):
            pitch=length/12
            y=y0+(w+.5)*pitch+U(-.008,.008)
            x=XW+U(.098,.216)
            if abs(y-1.51)<.07:x=XW+.172
            p=(x,y,top-.0005)
            if t=='b':
                preserve(b,p,U(.032,.046),U(.176,.294),k);k+=1
            else:
                crock(b,p,U(.041,.053) if not row else U(.045,.059),U(.08,.147),j);j+=1
            if w%2:
                b.bead((XW+.281,y,top-.018),(.0028,.005,.005),'iron',8,4)
        for i in range(N_LIDS//2):
            ceramic_lid(b,(-1.365+.004*sin(i),[1.213,3.483][row]+.006*cos(i),TOP+i*.0142),.045,['soy','salt','teak'][i],i,False,14)
    b.done('spice and preserves')


# ---- Hand implements and cloth

def hooks():
    b=Batch()
    lo,hi=YS+.036,base.REAR_Y-.155
    b.tube([(RAIL_X,lo,RAIL_Z),(RAIL_X,hi,RAIL_Z)],.011,'iron',14)
    for y in [lo+.03,1.51,2.307,3.066,hi-.04]:
        # Brace up over shelves, leave the jar necks free.
        if y!=1.51:
            b.tube([(XW+.02,y,RAIL_Z+.059),(RAIL_X-.038,y,RAIL_Z+.058),(RAIL_X,y,RAIL_Z)],.009,'oxide',9)
            box('footplate',(XW+.016,y,RAIL_Z+.067),(.032,.072,.138),'iron')
            for z in (RAIL_Z+.024,RAIL_Z+.11):b.bead((XW+.032,y,z),.006,'brass')
        b.tube([(RAIL_X,y-.012,RAIL_Z),(RAIL_X,y+.012,RAIL_Z)],.0155,'tin',12)
    for i,y in enumerate(TOOL_Y):
        pts=[(.017,.003)]+[(.016*cos(t),.016*sin(t)) for t in [j*4.19/10 for j in range(11)]]
        pts+=[(.021,-.028),(.032,-.045)]+[(.048+.016*cos(t),-.046+.016*sin(t)) for t in [pi+j*.34 for j in range(11)]]
        pts+=[(.061,-.034)]
        def pos(x,z):return (RAIL_X+x,y+(-.62*z if i==1 else 0),RAIL_Z+z)
        b.tube([pos(x,z) for x,z in pts],.00345,pick(['iron','oxide','tin']),7)
        b.bead(pos(*pts[-1]),.0043,'brass',7,4)
    b.done('pot rail with S hooks')

def handle(b,L,m,j):
    b.tube([(.012*cos(i*tau/16),0,-.01+.014*sin(i*tau/16)) for i in range(17)],.0026,'iron',7)
    b.turn((0,0,0),[(.01,-L),(.013,-L+.002),(.013,-L+.017),(.015,-L+.019),(.014,-L+.028),
           (.012,-.064),(.016,-.032),(.015,-.023),(.009,-.019)],
           ['brass','tin','brass',m,m,m,m,'brass'],14,(1,.81,1))
    for z in [-.045,-L+.034]:
        b.tube([(0,-.012,z),(0,.012,z)],.0034,'brass',8)
    if j%2:
        for i in range(4):
            b.band(ZERO,.0154,-.043+i*.0031,.0025,'cord',12,(1,.83,1))

def cleaver(p,j):
    b=Batch()
    L=[.174,.158,.151][j]
    handle(b,L,('char','oak','teak')[j],j)
    w=[.107,.082,.068][j]
    h=[.192,.173,.164][j]
    b.tube([(0,0,-L+.02),(0,0,-L-.014)],.009,'steel')
    # Spine, mottled iron body, polished grind. Narrow blade hangs from drilled grip.
    rows=[]
    for t in [0,.01,.13,.48,.80,.95,1]:
        back=-.009+.004*sin(t*4)
        edge=w-.009+(.003+.003*j)*sin(t*pi)-w*.073*t**7
        z=-L-.003-h*t
        rows.append([(x,y,z+e*t**5+.005*sin(pi*t)*x) for x,y,e in [
               (back,-.0018,0),(back,.0018,0),(edge-.018,.002,.001),(edge-.003,.0007,.005),
               (edge,0,.009),(edge-.002,-.0007,.006),(edge-.017,-.002,.001)]])
    first=len(b.sl)
    b.rows(rows,'tin',smooth=False)
    for k in range(6):
        for idx in (2,3,4,5):
            b.sl[first+7*k+idx]=b.mats.setdefault('steel' if idx in [2,5] else 'polish',len(b.mats))
    b.tube([(-.009,-.0003,-L-.004),(-.01,-.0003,-L-h)],.0026,'iron',6)
    b.bead((.004,-.0019,-L-h+.018),(.0042,.0003,.0042),'coal',8,4)
    for i in range(6):
        dx=U(.023,.045);z=U(-L-h+.024,-L-.027)
        b.tube([(dx,-.0021,z),(dx+.009,-.0021,z-.006)],.00042,'steel',4)
    b.done('cleaver',p,([.012,-.026,.034][j],U(-.058,.058),[1.17,.54,1.34][j]))

def utensil(p,j):
    b=Batch()
    handle(b,.15,['oak','char','teak','oak'][j],j)
    if j==0: # Wok shovel, deep oval shank, cupped wings
        b.turn(ZERO,[(.012,-.344),(.009,-.309),(.006,-.245),(.008,-.146)],'steel',14,(1,.63,1))
        rows=[]
        for z,w,lip in [(-.301,.009,0),(-.318,.017,.001),(-.33,.039,.009),(-.348,.055,.014),(-.383,.06,.017),(-.417,.061,.01),(-.428,.057,.001)]:
            row=[]
            for sign in [-1,1]:
                for i in range(-7,8):
                    t=i/7*(-sign)
                    row.append((w*t,(z+.30)*.21-lip*t*t+sign*.0016,z+.004*t**4))
            rows.append(row)
        b.rows([row[::-1] for row in rows],['tin','steel','steel','steel','steel','polish'])
        for z in [-.32,-.334]:b.bead((0,-.011,z),(.004,.0028,.004),'brass')
    elif j==1: # split bamboo wok brush
        for i in range(36):
            a=i*2.40
            b.tube([polar(a,.007,-.131),polar(a,.015,-.181),polar(a,.017,-.222),
                    polar(a+U(-.1,.1),U(.016,.044),U(-.315,-.279))],U(.002,.0032),pick(['straw','split','reed','bean']),5)
        for z in [-.184,-.213]:b.band(ZERO,.020,z,.013,'cord',14)
    elif j==2: # Tongs
        for sign in [-1,1]:
            b.tube([(0,0,-.143),(.01*sign,0,-.174),(.031*sign,0,-.365),(.02*sign,0,-.403)],
                   [.004,.005,.007,.004],'steel',8)
            b.bead((.021*sign,0,-.398),(.003,.014,.024),'tin',10)
    else:
        b.turn(ZERO,[(.007,-.341),(.032,-.329),(.046,-.291),(.042,-.259),(.023,-.238),(.011,-.21),
                    (.009,-.145)],'oak',18,(1,.24,1))
    o=b.done(['wok shovel','bamboo brush','fire tongs','rice paddle'][j],p,(0,.02,[.65,1.4,1.06,.81][j]))
    if j in (0,3):
        for f in range(-6,133,3):
            envelope=.42+.57*exp(-((f-47-j*12)/20)**2)
            o.rotation_euler=(.034*envelope*sin(.221*f+j),.072*envelope*sin(.224*f-j)+.011,
                              [.65,0,0,.81][j]+.24*sin(.086*f+j)*envelope)
            o.keyframe_insert('rotation_euler',frame=f)

def tools():
    hooks()
    def pivot(i):return (TOOL_X,TOOL_Y[i],RAIL_Z-.062)
    for j,i in enumerate(CLEAVER_HOOKS):cleaver(pivot(i),j)
    for j,i in enumerate(OTHER_TOOLS):utensil(pivot(i),j)


def towel_materials():
    """Slub yarn. Generated coordinates stay on the undeformed textile
    as the wind keys play. Folded cotton catches light across the pile."""
    for src,name,color in [('linen','towelling','#C5B69A'),('blue cotton','indigo','#3C626B'),
                           ('linen','darn','#B6986C'),('cord','red weft','#97533F')]:
        m=M[name]=s._mat(P+name,color,.76,grain=53,depth=.00038,stretch=(2,2,.6),
                         wear='#957B5D' if src=='linen' else '#908169',var=.33)
        bs=craft.principled(m);nt=m.node_tree
        L=nt.links.new; new=nt.nodes.new
        bs.inputs['Sheen Weight'].default_value=.21
        bs.inputs['Sheen Roughness'].default_value=.58
        coords=new('ShaderNodeTexCoord').outputs['Generated']
        xyz=new('ShaderNodeSeparateXYZ');L(coords,xyz.inputs[0])
        def mul(a,b):return craft._math(nt,'MULTIPLY',a,b)
        def plus(a,b):return craft._math(nt,'ADD',a,b)
        fuzz=craft._noise(nt,42,2,coords=coords).outputs['Fac']
        cross=craft._math(nt,'SINE',plus(mul(xyz.outputs[2],1460),mul(5,fuzz)))
        warp=craft._math(nt,'SINE',plus(mul(xyz.outputs[0],760),mul(5,fuzz)))
        thread=plus(mul(warp,.17),mul(cross,.165))
        bump=new('ShaderNodeBump')
        bump.inputs['Distance'].default_value=.00059
        bump.inputs['Strength'].default_value=.49
        L(thread,bump.inputs['Height'])
        L(craft._source(nt,bs.inputs['Normal'],'VECTOR'),bump.inputs['Normal'])
        L(bump.outputs[0],bs.inputs['Normal'])
        val=plus(plus(thread,mul(fuzz,.73)),.63)
        shade=new('ShaderNodeHueSaturation')
        L(craft._source(nt,bs.inputs['Base Color']),shade.inputs['Color'])
        L(val,shade.inputs['Value'])
        L(shade.outputs[0],bs.inputs['Base Color'])

def towel():
    """Damp striped cotton folded over cross rail. Warp stays put at the fold."""
    b=Batch()
    x,y,z=base.LADLE_HOOK
    n=56;d=27
    def cloth(u,t,side):
        # loosely accordion folded fabric, curling ends
        L=.53 if side>0 else .423
        a=u*10.9+.54*sin(t*4.9-u*3.1)+.83*t
        pleat=(.016*sin(a)+.007*cos(1.8*a-.2)+.004*sin(3*a))*sin(t*1.75)**.75+.0015*sin(31*u-7*t)*sin(t*2.62)
        X=u*(.106-.014*sin(pi*t))+.006*t*cos(4*u+4*t)+.008*t+.0013*sin(17*t+u)*u**8
        Y=side*(.017+.008*t+.004*sin(a)*t)+pleat+.008*t*sin(5*u+t*5)
        Z=-t*(L-.019*u+.012*sin(u*3+side)+.005*sin(a+.82))+.005*t*cos(u*7+4*t)+.005*t**8*sin(u*14+side*1.4)
        return X,Y,Z
    rows=[[cloth(2*i/n-1,j/d,-1) for i in range(n+1)] for j in range(d,-1,-1)]
    rows+=[[((2*i/n-1)*.106,-.017*cos(t*pi/9),.017*sin(t*pi/9)) for i in range(n+1)] for t in range(1,9)]
    rows+=[[cloth(2*i/n-1,j/d,1) for i in range(n+1)] for j in range(d+1)]
    for j,row in enumerate(rows):
        start=len(b.v)
        b.v+=row
        if not j:continue
        stripe=min(j-1,len(rows)-1-j)
        for i in range(n):
            m='towelling'
            if i in (1,4,5,6,49,50,53) or stripe in (1,3,4):m='indigo'
            if i==10 or stripe==6:m='red weft'
            if j>len(rows)-d and 14<=j-(len(rows)-d-1)<=16 and 31<=i<44:m='darn'
            if stripe==0:m='flour'
            a=start+i
            b.face((a-n-1,a-n,a+1,a),m)
    # The visible darn is shaped with the same cloth samples as its backing.
    # Rust thread at three broken stitches and a raised running seam.
    local=random.Random(428)
    def sew(i,j,depth=.0017):
        return V(cloth(2*i/n-1,j/d,1))+V((0,depth,0))
    for i in range(31,44):
        for j in [13,16]:
            b.tube([sew(i,j,.0001),sew(i+.29,j-.03,.0023),sew(i+.87,j+.04,.0003)],
                   .00085,'twine' if i%5 else 'red weft',3)
    for i in (31,44):
        for k in range(10):
            t=13+.30*k
            b.tube([sew(i,t,.0001),sew(i+.07,t+.15,.0021),sew(i-.09,t+.24,.0004)],.00082,
                   'flour' if k%3 else 'red weft',3)
    for k in range(12):
        i=local.uniform(31,43);t=local.uniform(13.4,15.81)
        b.tube([sew(i,t),sew(i+.47,t+.088),sew(i+.82,t+.14,.0002)],.00065,'linen' if k%4 else 'twine',3)
    # Frayed edge at the fold on the open side.
    for j in (0,56):
        b.tube([sew(j,i,.00053) for i in range(28)],.00119,'towelling',4)
    for i in range(24):
        k=local.choice([0,56]);t=local.uniform(18,27)
        p=sew(k,t,.0003)
        b.tube([p,p+V((local.uniform(-.004,.006),.003,-.002)),p+V((local.uniform(-.005,.005),.004,-.009))],
                [.00074,.0005,.00016],'linen' if i%5 else 'blue cotton',3)
    for i in range(31):
        t=local.choice([.19,.76,.94,-.79,-.53])+local.uniform(-.054,.061)
        p=V(cloth(t,1,1))
        b.tube([p,p+V((.002,.001,-.007)),p+V((local.uniform(-.006,.008),.003,local.uniform(-.024,-.009)))],
              [.00084,.00062,.00021],local.choice(['twine','flour','blue cotton']),3)
    # Narrow cotton cord inside rolled hems, attached to both free leaves.
    for side in [-1,1]:
        for t in [1,.974]:
            b.tube([V(cloth(2*i/n-1,t,side))+V((0,.00064*side,0)) for i in range(n+1)],
                   .00127 if t==1 else .00076,'linen' if t==1 else 'cord',5)
    # Occasional exposed warp thread.
    for j in range(28):
        u=U(-1,1)
        p=V(cloth(u,1,1))
        b.tube([p+V((0,0,.002)),p+V((.001,.001,-.004)),p+V((U(-.004,.004),.002,U(-.017,-.006)))],
              .00073,pick(['linen','blue cotton','flour']),4)
    local=random.Random(SEED_FRINGE)
    for j in range(23):
        u=local.uniform(-1,1)
        p=V(cloth(u,1,-1))
        b.tube([p,p+V((0,-.001,-.003)),p+V((local.uniform(-.003,.003),-.003,local.uniform(-.014,-.005)))],
              .00068,local.choice(['linen','twine','flour']),4)
    o=b.done('woven towel',(-1.172,y,RAIL_Z-.0017))
    mod=o.modifiers.new(P+'sewn edge','SOLIDIFY')
    mod.thickness=.00115;mod.offset=0
    o.shape_key_add(name=P+'rest')
    o.data.shape_keys.name=P+'damp cotton'
    for phase in range(3):
        key=o.shape_key_add(name=P+'fold %d'%phase)
        key.slider_min=-1
        for v in key.data:
            x,y,z=v.co
            t=max(0,-z/.53)
            if phase==0:v.co+=V((t*.023,.013*t+.015*t*t,t*t*.004))
            elif phase==1:v.co+=V((.004*t*cos(31*x),.015*t**1.4*sin(22*x+3*t),.008*t*t*cos(13*x-2*t)))
            else:v.co+=V((.006*t*t,.013*t*sin(41*x+8*t),.004*t*t*cos(19*x+6*t)))
        for f in range(-4,130,5):
            amp=.46+.49*exp(-((f-57)/22)**2)
            key.value=amp*sin(f*[.091,.14,.217][phase]-phase*1.05)
            key.keyframe_insert('value',frame=f)


# ---- Wicker and lower storage

def basketweave(name,p,r,h,tilt=ZERO,lid=False):
    """Split splints threaded past one another, turned band around the edge."""
    b=Batch()
    def warp(rr,z,a,j):return rr+.0011*cos(3*a)+.0007*sin(8*a),z+.0017*sin(6*a)
    if lid:
        b.turn(ZERO,[(r-.008,-.021),(r,-.016),(r,.005),(r-.003,.012),(r-.016,.012),(r-.016,0)],
            ['burnt','split','straw','split','burnt'],56,warp=warp,caps=False)
        z=0
    else:
        z=.009
        b.turn(ZERO,[(r*.86,-.0001),(r*.91,.003),(r*.92,.009),(r,.8*h),(r,h-.008),(r-.004,h),(r-.011,h),(r-.013,h-.006),(r*.87,z)],
          ['burnt','split','split','burnt','straw','reed','burnt','split'],56,warp=warp)
        for j in range(3):
            b.tube([polar(tau*i/54,r-.001,h-.006-.008*j+.0017*sin(6*tau*i/54)) for i in range(55)],.0032,'straw',5)
    # Over and under pattern. Dark underlay just below slats.
    pitch=r/10.8
    for side in [-1,1]:
        for i in range(-9,10):
            w=pitch*i
            span=sqrt((r*(.95 if lid else .88))**2-w*w)
            n=int(span*2/pitch*2.5)
            rows=[]
            for j in range(n+1):
                t=span*(j*2/n-1)
                zz=z+.002*side*cos(pi*t/pitch)*(-1)**i
                rows.append([(t,w+d,zz) if side==1 else (w-d,t,zz) for d in [-pitch*.45,pitch*.45]])
            b.rows(rows,pick(['split','straw','reed','straw','straw']),False,False)
    if lid:
        b.band(ZERO,r-.014,-.009,.005,'burnt',40)
        for dx in [-.004,.004]:
            b.tube([(dx,.049*cos(i*pi/16),-.002+.036*sin(i*pi/16)) for i in range(17)],.005,'reed',8)
    for i in range(18):
        a=tau*i/18+U(-.03,.03)
        b.tube([polar(a,r*(.992 if lid else .92),-.018 if lid else .006),polar(a+.024,r+.004,.002 if lid else h-.009),
                polar(a+.038,r-.002,.014 if lid else h+.002),polar(a+.052,r-.015,.011 if lid else h)],
               .002,pick(['reed','cord','twine']),5)
    b.done(name,p,tilt)

def hamper(p,r,h,j):
    b=Batch()
    b.turn(p,[(r*.8,0),(r*.86,.004),(r,.92*h),(r,h),(r-.01,h),(r*.80,.018)],'burnt',32)
    # Rough grain fills two market baskets beneath the tied straw and dried food.
    b.band(p,r*.90,.012,.113 if j==0 else .266,'bean',24)
    # Wicker hoops weave in and out of staves.
    count=16
    for i in range(count):
        a=tau*i/count
        b.tube([V(p)+polar(a,r*rr,z*h) for rr,z in [(.84,.01),(.985,.86),(.99,.996)]],.006,'reed',6)
    for i in range(14):
        z=(i+.5)/14
        rr=r*min(1,.867+z*.156)
        b.tube([V(p)+polar(a,rr+.005*cos(a*count*.5+pi*i),h*z+.0029+.003*sin(a*3+j)) for a in
                [tau*k/48 for k in range(49)]],h*.035,pick(['straw','split','reed','split']),5)
    for i in (0,pi):
        b.tube([V(p)+polar(i+.33*cos(a),r,h-.021+.069*sin(a)) for a in [pi*k/14 for k in range(15)]],.009,'cord',7)
    b.done('market hamper')

def cane_mats():
    # Each layer is folded in half. Show round folds and stitched colored selvedges at both ends.
    for j in range(N_MATS):
        b=Batch()
        w=U(.115,.136);l=U(.152,.187)
        for side in [-1,1]:
            rows=[]
            for i in range(31):
                y=l*(2*i/30-1)
                z=.0045*side+.0018*sin(i*2+j)+.0013*cos(i*.5)
                rows.append([(x,y,z+(.003 if x>w*.85 else 0)) for x in [-w,-.3*w,w]])
            b.rows(rows,[pick(['split','straw','burnt','straw']) for i in range(30)],False,False,False)
        b.tube([(-w,-l,0),(-w,l,0)],.006,'burnt',6)
        for x in [-w+.015,w-.016]:
            b.tube([(x,-l,-.005),(x,-l,.007),(x,l,.006),(x,l,-.004)],.0033,
                   pick(['cord','twine','seal','teal']),6)
        for i in range(22):
            y=l*(2*i/21-1)
            b.tube([(w-.028,y,.003),(w+U(-.005,.005),y,.003)],.0033,pick(['straw','split','reed']),5)
        loc=((-1.082+U(-.014,.013),2.428+U(-.038,.019),TOP+.0056+j*.012) if j<6 else
            (-1.455+U(-.018,.018),3.158+U(-.03,.02),TOP+.0056+(j-6)*.012))
        b.done('folded slat mat',loc,(0,0,U(-.19,.22)))

def baskets():
    for y,r,twist in SPARE_LIDS:
        a=1.29
        basketweave('spare lid',(-1.7771+r*sqrt(1-(sin(a)*cos(twist))**2)+.013,y,TOP+r*sin(a)+.004),r,.034,(0,a,twist),True)
    basketweave('drain tray',(-1.043,1.92,TOP),.203,.052,(0,0,-.28))
    hamper((-1.114,2.704,.298),.183,.228,0)
    hamper((-1.301,3.958,base.FLOOR),.215,.39,1)
    cane_mats()


def oil_tin(p,j):
    parent=empty('groundnut oil',p,[.13,-.1,-.18][j])
    if j==1:parent.rotation_euler.x=-pi/2
    m=['teal','ochre','rust paint'][j]
    box('can',ZERO,(.19,.15,.252),m,.007,parent=parent)
    b=Batch()
    for z in [-.123,.123,-.09,-.081,.09]:
        lip=.004 if abs(z)>.1 else .0026
        box('rolled seam',(0,0,z),(.194,.154,2*lip),'tin' if abs(z)>.1 else m,.002,parent=parent)
    for side in [-1,1]:
        box('faded can label',(.0952*side,-.007,.004),(.00085,.1,.121),'paper',.0003,(.035,0,0),parent)
        for z in [-.053,-.047,.041,.056]:
            box('ink border',(.0958*side,-.007,z),(.0007,.091,.002),'seal',.00025,(.035,0,0),parent)
        b.band((.096*side,-.005,0),.027,0,.001,'seal',12,(1,.85,1),(0,side*pi/2,0))
    # Printed groundnut pods inside the flaking red cartouche. A dark
    # registration offset shows in the lighter cut edges.
    def mark(y,z,d=0):return (.09718+d,y-.005,z)
    for sign in (-1,1):
        a=.49*sign+.22
        for i in (0,1):
            y=sign*(.006+.007*i)
            z=.005-i*.011
            b.bead(mark(y,z),(.00037,.0064,.0097),'straw' if i else 'paper',9,4,(a,0,0))
            for q in (-1,0,1):
                b.tube([mark(y+x*cos(a)-q*.003*sin(a),z+q*.003*cos(a)+x*sin(a),.00046)
                       for x in (-.0037,.0037)],.00051,'cord',3)
        b.tube([mark(.016*sign,.003),mark(.012*sign,.015),mark(.002*sign,.021),mark(-.003,.022)],
                [.0007,.0013,.001,.00042],'linen',4)
    for sign in (1,-1):
        for h in [-.034,-.039,.034]:
            b.tube([mark(sign*.007,h),mark(sign*(.032+.009*cos(h*655)),h+.001)],.00115,'soy' if j==0 else 'teal',4)
    for k in range(7):
        b.tube([mark(.027+k*.0025,.019-.003*k),mark(.027+k*.0025,.026-.002*k)],.00077,'cord',3)
    b.tube([(-.04,-.016,.124),(-.035,-.016,.152),(-.031,-.016,.158),(.032,-.016,.158),
            (.038,-.016,.151),(.04,-.016,.124)],.004,'tin',8)
    b.band((.061,.039,0),.022,.125,.018,'iron',16)
    b.band((.061,.039,0),.025,.142,.013,'brass',16)
    for i in range(2):
        a=U(-.048,.047)
        b.tube([(.051,.037,.127),(.086,a,.127),(.094,a,.12),
               (.096,a-.004,.103),(.096,a+.002,.087),(.096,a,U(.013,.081))],
               [.003,.006,.004,.003,.003,.001],'oil',5)
    b.done('cap and old spills',parent=parent)

def sack(p,j):
    """A pillow of grain, pulled into ears at the chain-stitched closure."""
    b=Batch()
    x=U(.143,.157);w=U(.123,.132);h=U(.060,.064)
    def signed(v,k):return (1 if v>=0 else -1)*abs(v)**k
    def surface(t,a):
        # Semi-square cross-section. Corners run forward as the top closes.
        u=signed(cos(a),.70)
        v=signed(sin(a),.51)
        neck=1-t**12
        A=x*(t+.128*u*u*t**9+.012*cos(j+9*u)*abs(t)**6)
        B=w*(u*(.98+.06*sin(t*3+j)-.069*t*t)+.022*sin(5*a+4*t+j))
        C=h*(neck**.82*(v*(1-.085*t*t)+.065*cos(12*t+5*u+j)*v*(.41+.54*t*t))+
             .055*cos(a*3+t*13)+.071*u+.090*u*u)
        return V((A,B,C))
    rows=[]
    for i in range(23):
        t=sin((i/22-.5)*pi)
        rows.append([surface(t,k*tau/28) for k in range(28)])
    m='linen' if j in (2,3,4) else 'flour'
    b.rows(rows,m)
    # Woven manufacturer stripe around the bundle near the mouth.
    for t0,t1 in [(.54,.555),(.602,.692),(.738,.753)]:
        rows=[]
        for t in [t0,(t0+t1)*.5,t1]:
            rows.append([surface(t,a)+V((.0007,.0016*cos(a),.0016*sin(a))) for a in [k*tau/28 for k in range(28)]])
        b.rows(rows,'blue cotton' if j%3 else 'cord',caps=False)
    for side in [-1,1]:
        pts=[surface(side,pi*i/20) for i in range(21)]
        # Puckered welt and exposed warp yarn.
        b.tube(pts,.0058,m,6)
        if side==-1:continue
        for i,pt in enumerate(pts[2:-3]):
            p0=pts[i+2];p1=pts[i+3]
            b.tube([p0+V((-.005,0,-.004)),p0+V((.005,0,-.003)),p1+V((.005,0,.003)),
                    p1+V((-.006,0,.004))],.00125,'cord',4)
        if j in FRAYED_SEAMS:
            for pt in pts[5:11]:
                b.tube([pt,pt+V((.012,.001,-.008)),pt+V((U(.017,.031),U(-.015,.008),-.027))],.0012,'twine',4)
    b.done('old flour',p,(U(-.019,.019),U(-.03,.03),U(-.26,.28)))

def rice_bin():
    b=Batch()
    p=(-1.493,2.548,TOP)
    r=.211;h=.462
    b.turn(p,[(.16,0),(.174,.005),(.178,.032),(.18,.045),(.202,.261),(.211,.342),(.207,.38),
              (.191,.412),(.166,.424),(.17,.43),(.174,.442),(.166,.448)],
              ['clay','clay','soy','kiln','kiln','soy','kiln','kiln','soy','kiln','soy'],44,
              warp=lambda r,z,a,j:(r*(1+.009*sin(5*a+z*23)),z+.0017*sin(8*a)))
    for a in [-.92,1.43,2.85]:
        b.tube([V(p)+polar(a+.18*cos(t),.207+.03*sin(t),.349+.022*sin(t)) for t in [i*pi/16 for i in range(17)]],.012,'soy',9)
    b.turn(p,[(.148,.445),(.181,.449),(.183,.455),(.171,.47),(.042,.478),(.021,.477),(.023,.503),(.036,.505),(.029,.518)],
           ['burnt','teak','char','teak','brass','char','char','oak'],36)
    b.done('covered rice crock')

def lower_rack():
    for i,(y,z) in enumerate(OIL_TINS):
        oil_tin((-1.037,y,LOW+z),i)
    b=Batch()
    for j in range(N_JARS):
        crock(b,(-1.525+U(-.025,.032),1.302+j*.351+U(-.026,.026),LOW),
            U(.101,.137),U(.16,.31),15+j,n=16)
    b.done('low shelf pickles')
    for j in range(N_SACKS):
        sack((-1.102+U(-.017,.016),3.095+.311*(j//3)+U(-.012,.012),LOW+.061+.116*(j%3)),j)
    rice_bin()


# ---- Dry goods and root tray

def dried_leaves(b,L,j):
    """Curling leaves and umbels turn dry over the stove end of the rack."""
    local=random.Random(SEED_FOLIAGE+j)
    u=local.uniform
    for i in range(22):
        t=2.399*i+j*.7
        a=t+u(-.12,.12)
        if i%3==0:
            # tips of dried coriander and loose seeds
            x=polar(a,.022,.064)
            y=polar(t,u(.035,.056),u(-.056,-.02))
            b.tube([x,polar(a,.034,.005),y],[.0018,.001,.0008],'bean',5)
            for k in range(4):
                pt=y+polar(1.56*k,.008,u(-.011,-.004))
                b.tube([y,pt],.00056,'twine',4)
                b.bead(pt,u(.0015,.0032),'wax',6,4)
        else:
            start=polar(t,.016,u(.03,.075))
            size=u(.044,.084)
            width=u(.006,.013)
            rows=[]
            for k in range(8):
                f=k/7
                mid=start+polar(a,size*(.68*sin(f*1.41)+.017*sin(f*21)),-size*(f+.11*sin(9*f)))
                row=[mid+polar(a+pi/2+.63*f,width*s*sin(.19+2.92*f),(.004*abs(s)+.003*sin(f*26+s))*sin(pi*f)) for s in [-1,0,1]]
                rows.append(row)
            b.rows(rows,local.choice(['leaf','leaf','chive','split','bean']),False,False)
    for k in range(5):
        t=tau*k/5
        b.tube([polar(t,.02,L*.66),polar(t,.029,L),polar(t,.034,L+u(.011,.034))],[.002,.0015,.0009],'chive',5)


def allium(b,p,garlic,j,rad):
    """Fluted cloves, joined at a dried heart, or small red shallot."""
    a=j*2.392;segments=rng.randint(5,8)
    H=rad*(1 if garlic else 1.33)
    q=Euler((U(.07,.82) if j%5 else 1.23,U(-.27,.27),a)).to_matrix()
    if j in (25,26,27):
        # Lay the loose pair on their sides rather than planting them on a stalk.
        q=Euler(((1.68,1.81,1.32)[j-25],-.19,(2.77,2.13,.41)[j-25])).to_matrix()
        p=(p[0],p[1],TOP+rad*.98)
    def w(x,y,z):return V(p)+q@V((x*rad,y*rad,z*H))
    mat=pick(['garlic skin','flour','garlic skin']) if garlic else pick(['shallot skin','skin','skin1','skin'])
    if j%4!=1:mat=('skin%d'%(3+j%2)) if garlic else 'skin%d'%(j%3)
    rows=[]
    def pos(angle,r,z):
        ang=angle+z*.11
        R=r*(1+(.162 if garlic else .06)*sin(ang*segments+.53)+.046*cos(ang*3+z))
        return w(R*cos(ang)+.10*z*z,R*sin(ang),z+.035*sin(5*ang+j))
    profile=[(.30,-.81),(.68,-.68),(.93,-.36),(1,-.02),(.87,.36),(.53,.64),(.24,.79),(.126,1.1),(.043,1.34)]
    for i,(r,z) in enumerate(profile):
        rows.append([pos(tau*k/(segments*4),r,z) for k in range(segments*4)])
    b.rows(rows,[mat]*6+['paper','bean'])
    # Half-detached membranes and stray fine ribs. A few bulbs have germinated.
    local=random.Random(SEED_SKIN+j)
    u=local.uniform
    for k in range(3):
        phi=k*2.14+u(-.44,.44)
        rows=[]
        for i in range(2,8):
            r,z=profile[i]
            rows.append([pos(phi+s*.24+.14*sin(z*2),r+.016+.009*i*s*s+.20*max(0,i-4)*max(s,0),z-.084*max(0,i-5)*s)
                         for s in (-1,.17,1)])
        m=local.choice(['skin4','garlic skin','skin3']) if garlic else local.choice(['skin','shallot skin','skin2','skin0'])
        b.rows(rows,m,False,False)
    for k in range(5):
        ang=k*2.399
        b.tube([w(.17*cos(ang),.16*sin(ang),-.74),w(.25*cos(ang),.22*sin(ang),-.97),
               w(.43*cos(ang),.37*sin(ang),U(-1.28,-.94))],[.00123,.00078,.00032],pick(['cord','twine']),4)
    for k in range(2):
        b.tube([w(.04,0,1.01),w(.12,.04,1.38),w(.41*k,.23,U(1.17,1.74))],[.00186,.00122,.00043],'bean',4)
    if j in [2,8,15,19,23,26]:
        for k in [-1,1]:
            b.tube([w(.14,0,.84),w(.21,.04*k,1.35),w(u(.08,.55),.13*k,1.79),w(u(.52,.92),k*u(.2,.48),u(2,2.78))],
                   [.0027,.0025,.00198,.00042],'sprout',6)

    # Split sheaths pull away in narrow curling points. Dark longitudinal seams
    # delineate individual cloves, dry ochre stripes follow the shallot skins.
    for k in range(segments):
        ang=(1.5*pi-.53+k*tau)/segments
        path=[pos(ang-z*.11,r+.008,z) for r,z in profile[1:7]]
        b.tube(path,[.00022,.00058,.00073,.00059,.00042,.00021],
               'twine' if garlic else local.choice(['skin','plum','skin','shallot skin']),3)
    for k in range(2):
        ang=j*.52+k*3+u(-.4,.4)
        rows=[]
        for i in range(7):
            t=i/6
            r=.42+.52*t*t-.29*sin(t*3)
            z=.66+.71*t-.28*t**3
            rows.append([pos(ang+.32*t+s*(.28-.2*t),r+.072*s*s,z+.12*s*t*t) for s in (-1,0,1)])
        b.rows(rows,'garlic skin' if garlic else 'skin',False,False)
    if j>=25 or j%5==0:
        for k in range(12):
            a=k*2.399+j
            v=V((cos(a),sin(a),0))
            t=u(.38,.65)
            b.tube([w(.18*v.x,.18*v.y,-.74),w(.23*v.x,.23*v.y,-.92),
                    w(.44*v.x,.42*v.y,-1.08),w(t*v.x,t*v.y,u(-1.53,-1.21))],
                    [.00112,.00086,.00065,.00024],local.choice(['twine','straw','linen']),3)

def aromatics():
    b=Batch()
    for j in range(N_BULBS):
        d=U(.020,.0308) * (1.11 if j in [4,9,12,16,25] else 1.)
        if j<25:
            a=2.399*j+U(-.09,.09)
            r=.0317*sqrt(j)
            p=(-1.046+r*cos(a),1.925+r*sin(a),TOP+.010+d*.81+max(0,.05-r*.59)+U(-.001,.001))
        else:
            p=([-.868,-.92,-1.274][j-25],[1.741,1.692,1.83][j-25],TOP+d*.85)
        allium(b,p,(j%7 in [0,1,2,4]),j,d)
    # Garlic roots and papery husks fill the gap beneath the heap.
    for i in range(7):
        a=i*2.4
        b.bead((-1.047+.013*sqrt(i)*cos(a),1.925+.013*sqrt(i)*sin(a),TOP+.029),(.026,.025,.022),
               'linen' if i%2 else 'garlic skin',8,5)
    # Dry curling peel tucked between reeds, a few misses on the worktop.
    for i in range(26):
        p=V((U(-1.23,-.85),U(1.645,2.148),TOP+.001))
        if p.x<-.975 and p.y<1.70:continue
        if (p-V((-1.043,1.92,TOP))).length<.205:p.z+=.016
        angle=U(0,tau)
        rows=[]
        for k in range(6):
            rows.append([p+polar(angle,.008*(k-2),.004*sin(k*.97)**2)+polar(angle+pi/2,s*sin(.51*k+.15),.005*(k/5)**4)
                         for s in (-.006,.006)])
        b.rows(rows,pick(['flour','paper','skin','skin']),False,False)
    b.done('peeled roots')

def dry_bundle(p,j,hang=False,flat=False):
    b=Batch()
    L=U(.184,.236)
    m=pick(['reed','straw','chive','bean','twine']) if not hang else pick(['chive','bean','chive'])
    cnt=19 if hang else 14
    if hang:dried_leaves(b,L,j)
    for i in range(cnt):
        a=2.4*i;r=.0071*sqrt(i)
        pts=[polar(a+.03*k,r*w,U(-.019,.022)+z) for k,(z,w) in enumerate([(0,1.3),(.052,1),(.14,.81),(L,1.13)])]
        b.tube(pts,[.002,.002,.0026,.0019] if hang else [.003,.004,.004,.0027],pick([m,m,m,'bean']),5)
    for z in [.045,L-.043]:
        tw=pick(['cord','twine','seal'])
        if hang:
            for turn in range(3):
                b.tube([polar(t,.029+.0017*sin(t*3),z+.003*turn+.003*sin(t*2+j)) for t in [tau*k/13 for k in range(14)]],.00185,tw,5)
        else:b.band(ZERO,.029,z,.009,tw,14)
    if hang:
        b.tube([(0,0,.14),(.011,0,L),(.006,0,.304),(-.007,.002,.305),(-.012,.002,L),(-.019,0,.14)],.0029,'twine',5)
        b.v=[v-V((0,0,.301)) for v in b.v]
    tilt=U(-.11,.12);lean=pi/2 if flat else U(-.22,.22);yaw=U(-.49,.49)
    o=b.done('dried greens' if hang else 'dried bean curd',p,
             (tilt,lean,.135 if flat else yaw))
    if hang:
        craft.sway(o,index=0,amplitude=.125,frames_per_swing=23,seed=SEED_STEM_X+j)
        craft.sway(o,index=1,amplitude=.11,frames_per_swing=37,seed=SEED_STEM_Y+j)

def dry_goods():
    for i in range(N_PACKS):
        if i<3:dry_bundle((TOOL_X,TOOL_Y[8+i],RAIL_Z-.062),i,True)
        elif i<8:
            a=tau*i/5
            dry_bundle((-1.107+.102*cos(a),2.705+.101*sin(a),LOW+.116),i)
        elif i<12:
            a=2.4*i
            dry_bundle((-1.307+.105*cos(a),3.96+.109*sin(a),base.FLOOR+.266),i)
        else:dry_bundle((-1.575,3.068+(i-12)*.113,TOP+.104),i,flat=True)


# The shared profile positions remain in place. Form hoops and lashing on the
# same mandrel. h=0.270 stays fixed beside the opening reserved for LIFE.

# ---- Steamer forming, finishes and condensation

def rim(a,r,z,j):
    t=min(1,max(0,z/.032))
    d=.0011*sin(3*a+.53*j)+.00066*sin(5*a+1.47*j)+.00034*sin(15*a+j)+.00017*cos(29*a+.38*j)
    lift=.00085*sin(3*a+z*7)+.00043*sin(8*a+z*12)+.00028*sin(17*a+1.6)
    if j==3:
        lift+=.00244*(.58+.42*sin(3*a+1))+.00172*exp(-((a-1.24)/.33)**2)+.0012*sin(a*4+.08)+.00074*sin(a*2)
    if z>.24:
        # Preserve a narrow vent at the east.
        u=exp(-((atan2(sin(a+.092),cos(a+.092)))**2)/.038)
        d*=1-u
        lift=lift*(1-u)+(.0018 if j==3 else -.00055)*u
    return polar(a,r+d,z+lift*t)

def patina(mat,j,h):
    """Tannin absorption on overlap, streaks and a local scorch at the foot."""
    nt=mat.node_tree
    new=nt.nodes.new
    link=nt.links.new
    bs=craft.principled(mat)
    def op(mode,a,b=None,cl=False):return craft._math(nt,mode,a,b,cl)
    def mul(a,b):return op('MULTIPLY',a,b)
    def add(a,b):return op('ADD',a,b)
    def sub(a,b):return op('SUBTRACT',a,b)
    def clamp(a):return op('MULTIPLY',a,1,True)
    pos=new('ShaderNodeTexCoord').outputs['Object']
    sep=new('ShaderNodeSeparateXYZ')
    link(pos,sep.inputs[0])
    z=sep.outputs[2]
    def noise(st):
        n=new('ShaderNodeVectorMath')
        n.operation='MULTIPLY'
        link(pos,n.inputs[0]);n.inputs[1].default_value=st
        return craft._noise(nt,1,4,seed=1+j*.35,coords=n.outputs[0],rough=.65).outputs['Fac']
    runs=noise((64,64,11))
    stain=noise((17,17,19))
    fibres=noise((61,61,663))
    edge=op('MINIMUM',z,sub(h,z))
    spread=add(mul(sub(stain,.46),.066),mul(sub(runs,.49),.071))
    soak=clamp(add(.97,mul(sub(spread,edge),34)))
    tear=clamp(mul(sub(runs,.603),8.5))
    mask=clamp(add(mul(tear,.51),mul(.78,soak)))
    if j==0:
        dist=new('ShaderNodeVectorMath')
        dist.operation='DISTANCE'
        link(pos,dist.inputs[0]);dist.inputs[1].default_value=(.166,.088,.001)
        scorch=clamp(mul(sub(add(.11,spread),dist.outputs['Value']),17.5))
        mask=op('MAXIMUM',mask,mul(scorch,.88))
    c=craft._source(nt,bs.inputs['Base Color'])
    hue=new('ShaderNodeHueSaturation')
    link(c,hue.inputs['Color'])
    hue.inputs['Saturation'].default_value=[.938,.964,.99,.978][j]
    link(add(mul(sub(fibres,.48),1.56),[.82,1.12,1.07,1.05][j]),hue.inputs['Value'])
    mixed=craft._mix_color(nt,mask,hue.outputs[0],s.linear('#39241B' if j==0 else '#573222'))
    link(mixed,bs.inputs['Base Color'])
    rough=craft._source(nt,bs.inputs['Roughness'],'VALUE')
    link(clamp(sub(rough,mul(.30,mask))),bs.inputs['Roughness'])
    link(mul(.34,mask),bs.inputs['Coat Weight'])
    bs.inputs['Coat Roughness'].default_value=.2

def form_steamers(root):
    # Each shared lash gets a slight sideways shift and lean. Retain divided pairs.
    hoops=sorted([o for o in root.children if 'hoop' in o.name],key=lambda o:o.location.z)
    for j,o in enumerate(hoops):
        for v in o.data.vertices:
            x,y,z=v.co[:]
            v.co=rim(atan2(y,x),sqrt(x*x+y*y),z+o.location.z,j)-o.location
        # Separate side veneer from the interlace on the lid.
        for index in [0,1]:
            m=o.data.materials[index].copy()
            m.name=P+('veneer' if index==0 else 'rattan')+' %d'%j
            o.data.materials[index]=m
            patina(m,j,.051 if j==3 else .09)
    for o in root.children:
        if 'lash' not in o.name: continue
        sp=o.data.splines[0]
        j=int(sp.points[0].co.z/.09)
        off=U(-.004,.004);lean=U(-.015,.019)
        o.data.bevel_depth=U(.00159,.00237)
        for i,p in enumerate(sp.points):
            x,y,z,_=p.co
            a=atan2(y,x)+off+lean*(i/4-.5)
            p.co=(*rim(a,sqrt(x*x+y*y),z,j),1)
    # Slight hand-made dip near the lid's outer warp.
    for o in root.children:
        if 'woven lid' in o.name:
            irregular_weave(o)

def stitch(b,j,a,strand):
    """A snapped split was repaired by running a saddle stitch through the hoop."""
    z=j*.09
    h=.051 if j==3 else .09
    n=3 if j==3 else 5
    for k in range(n):
        lower=z+.009+k*(h-.018)/n
        upper=z+.009+(k+1)*(h-.018)/n
        for side in [-1,1]:
            right=side*.034
            az=a+right
            m='twine' if j!=2 else 'cord'
            # Dark pierced holes and little raised end nubs.
            pos=rim(az,.1943,lower,j)
            b.bead(pos,(.0021,.0032,.0032),'burnt',7,4,(0,0,az))
            pts=[rim(az,.193,lower,j),rim(az,.198,lower+.001,j),rim(a+right*.45,.1985,lower+.0033,j),
                 rim(a,.199+.001*side,(lower+upper)*.5,j),rim(a-right*.82,.1978,upper-.002,j),
                 rim(a-right,.1961,upper,j),rim(a-right,.192,upper,j)]
            b.tube(pts,.0017,m,6)
    # Knot closes the repair with a dark knot and two frayed tassels.
    for k in range(3):
        b.tube([rim(a+.037+.019*cos(t),.198+.003*sin(t),upper-.0018*k+.0007*sin(t*2),j)
               for t in [i*tau/10 for i in range(11)]],.00135,'twine',5)
    for k in range(2):
        b.tube([rim(a+.046,.198,upper-.002,j),rim(a+.054,.203,upper-.005,j),
               rim(a+.071+.024*k,.208,upper-.013-.007*k,j),rim(a+.10+.015*k,.21,upper-.018-.008*k,j)],
            [.0017,.0014,.00115,.00056],strand,6)

def edge_details(root):
    b=Batch()
    for j,a in REPAIRS:stitch(b,j,a,'twine')
    # Scorched cambium, overrun cane fibres and the occasional pale torn flag.
    for j in range(4):
        z=j*.09;h=.09 if j<3 else .051
        for lower in [False,True]:
            for k in range(3):
                a=U(-1.1,1.7);length=U(.33,1.3)
                zz=z+(.016 if lower else h-.010)+U(-.002,.002)
                pts=[rim(a+length*i/28,.19435,zz+.0007*sin(i*.56),j) for i in range(29)]
                b.tube(pts,[.00041+.00065*sin(i*pi/28)**2 for i in range(29)],pick(['burnt','cord','split']),5)
        for k in range(17):
            a=U(-1.58,2.52);length=U(.029,.259);zz=z+U(.016,h-.012)
            b.tube([rim(a+length*i/6,.19415,zz+.00058*sin(i*.38+.35*j),j) for i in range(7)],
                   [.00015,.00047,.00075,.0008,.00059,.00031,.00008],pick(['straw','burnt','reed','split']),4)
    for a,j in TORN_SPLITS:
        z=.09*j+(.009 if j!=2 else .084)
        pts=[rim(a+.196*t,.194+.011*t**3,z+.006*t-.011*t**2,j) for t in [k/8 for k in range(9)]]
        b.tube(pts,[.0022-.00167*(i/8)**2 for i in range(9)],'reed',6)
        for k in range(3):
            b.tube([pts[6],pts[8]+V((.002,.001,.001*k)),pts[8]+V((U(-.003,.005),U(.005,.013),U(-.006,.004)))],.00048,'straw',4)
    for i in range(N_FIBRES):
        a=U(-1.3,2.22)
        j=rng.randrange(4)
        z=.09*j+pick([.010,.044 if j==3 else .083])
        b.tube([rim(a,.1943,z,j),rim(a+.029,.197,z+.0005,j),rim(a+.061,.1985,z+U(-.003,.005),j)],
              [.0007,.00049,.00019],pick(['straw','reed','burnt']),4)
    # The bindings around the lid loop follow the local tangent of the arch.
    for j in range(11):
        a=1.295+j*.059
        pts=[]
        for i in range(13):
            t=i*tau/12
            pts.append((.0104*cos(t),(.05+.0042*sin(t))*cos(a),.313+(.042+.0042*sin(t))*sin(a)))
        b.tube(pts,.00118,pick(['cord','cord','twine']),6)
    b.done('split ends, saddle stitches and knots',parent=root)

def condensation(root):
    b=Batch()
    for i in range(N_DROPS):
        a=U(-.88,1.93)
        j=pick([1,2,2,3])
        z=.09*j+U(.016,.038 if j==3 else .076)
        r=U(.0011,.0029)
        b.bead(rim(a,.19446,z,j),(r*.69,r,r*U(1,1.89)),'drip',9,6,(0,0,a))
    b.done('steam beads',parent=root)

def steamer_repairs(root):
    rng.seed(SEED_STEAM)
    form_steamers(root)
    edge_details(root)
    condensation(root)

def sliding_beads(root):
    """Drops creep on the cane, snag, then spread at the lip. No free flight."""
    for i,(j,a,f0,f1) in enumerate(SLIDING):
        b=Batch()
        b.turn(ZERO,[(.4,-1.02),(.81,-.83),(1,-.48),(.98,.0),(.71,.48),(.36,1.12),(.075,1.88)],
               'drip',12)
        o=b.done('slow trickle',parent=root)
        for time,progress,width,stretch in [(0,0,.50,.5),(.23,.047,.86,.74),(.32,.23,1,1.48),(.39,.40,1,1.27),
          (.52,.453,1,.97),(.63,.478,1,1.14),(.77,.78,1,1.44),(.87,.975,1.22,.86),(1,1,1.41,.6)]:
            ang=a+.014*sin(progress*8.22+.9*i)
            z=j*.09+.079-progress*.062
            o.location=rim(ang,.19468,z,j)
            o.rotation_euler.z=ang
            o.scale=(.00216*width,.00322*width,.00375*stretch)
            for path in ['location','scale','rotation_euler']:
                o.keyframe_insert(path,frame=f0+(f1-f0)*time)

def pegged_splices(root):
    """Visible edge of the lap where split cane is pegged back onto itself."""
    b=Batch()
    for j,a in [(0,1.79),(1,-.225),(2,1.064),(3,1.293)]:
        low=.09*j+.014
        span=(.051 if j==3 else .09)-.023
        # The end grain is exposed along the ragged cut.
        rows=[]
        for i in range(9):
            t=i/8
            angle=a-.031*t+.0043*sin(19*t+j)+.0025*sin(31*t-.46)
            z=low+span*t
            rows.append([rim(angle+da,rr,z,j) for da,rr in
                  [(-.006,.1938),(-.002,.1944),(.004,.1956),(.014,.1952),(.055,.1948),(.136,.1935)]])
        b.rows(rows,'split',False,False,False)
        b.tube([r[1] for r in rows],.00082,'burnt',5)
        b.tube([r[2] for r in rows],.00055,'straw',5)
        for t in ([.37] if j==3 else [.23,.81]):
            u=a+.061-.024*t
            z=low+t*span
            b.bead(rim(u,.19481,z,j),(.0013,.0032,.0034),'burnt',8,4,(0,0,u))
            b.bead(rim(u,.19554,z,j),(.0012,.00215,.00232),'straw',8,4,(0,0,u))
        for k in range(4):
            z=low+span*(.21+.17*k)
            b.tube([rim(a+.007,.1955,z,j),rim(a+.062,.1949,z+.00046,j),rim(a+.135,.19436,z-.00061,j)],
                   [.00011,.00045,.00014],'burnt',4)
    b.done('pegged laps',parent=root)


# ---- Rack hardware, watermarks and wear

def counter_hardware():
    """Bent straps, replacement batten and reinforcing screws."""
    rng.seed(SEED_RACK)
    # Plane the outer board to recess the straps flush with the survey line.
    XE=base.RACK_X[1]-.0062
    outer=max((o for o in C.objects if "rack planks" in o.name),key=lambda o:o.location.x)
    for v in outer.data.vertices:
        if v.co.x>0:v.co.x-=.0062
    b=Batch()
    for y in (1.159,2.39,3.609):
        for i in range(5):
            for side in [-1,1]:
                x=XE-.1-.20*i+side*U(.034,.067)
                yy=y+U(-.007,.007)
                b.bead((x,yy,TOP-.00027),(.0056,.0056,.0016),'burnt',10,4)
                b.bead((x,yy,TOP+.00037),(.0038,.0038,.0017),pick(['iron','tin','oxide']),9,4)
                b.tube([(x-.0028,yy-.001,TOP+.0018),(x+.0027,yy+.001,TOP+.0018)],.00056,'coal',4)
    for y in (1.118,2.315,3.625):
        # Rolled edge straps stop short of the tools and garlic.
        w=.016 if y<2 else .023
        box('strap over edge',(XE-.046,y,TOP+.001),(.096,w*2,.0025),'oxide',.0009)
        box('strap down',(XE+.0006,y,TOP-.024),(.0027,w*2,.05),'oxide',.001)
        box('strap return',(XE-.014,y,TOP-.051),(.03,w*2,.003),'iron',.001)
        box('strap to apron',(XE-.0268,y,TOP-.088),(.0032,w*2,.076),'oxide',.0012)
        for z in [TOP-.013,TOP-.038,TOP-.102]:
            x=XE+(.002 if z>TOP-.05 else -.025)
            b.tube([(x-.005,y,z),(x+.004,y,z)],.0051,'tin',6)
        for x in [XE-.014,XE-.079]:
            b.bead((x,y,TOP+.002),(.005,.005,.0029),'tin',8,4)
    for y in (1.181,1.206,1.536,1.644,1.788,2.006,2.43,2.956,3.511):
        z=TOP-U(.075,.122)
        b.bead((XE-.027,y,z),(.0037,.009,.009),'oxide',10,4)
        b.tube([(XE-.035,y,z),(XE-.021,y,z)],.0055,'iron',6)
    for i in range(43):
        y=U(1.094,3.685);z=TOP-U(.005,.045)
        span=U(.005,.073)
        if y+span>3.69:continue
        b.tube([(XE-.001,y,z),(XE-.00085,y+.38*span,z+.0011),(XE-.001,y+span,z+.0015)],
               [.00012,U(.00054,.0018),.00016],pick(['oak','clay','char','coal']),4)
    b.done('wood repairs')

def coils():
    rng.seed(SEED_COILS)
    XE=base.RACK_X[1]-.0022
    for j,(y,r,m) in enumerate(TIES):
        b=Batch()
        # Folded bundles hang around small iron studs in the apron.
        x=XE-.022
        z=TOP-.072-U(0,.026)
        b.tube([(XE-.036,y,z),(XE-.009,y,z),(XE-.005,y,z+.008)],.0048,'oxide',9)
        b.bead((XE-.005,y,z+.008),.006,'brass')
        for k in range(5):
            R=r*U(.89,1.08)
            width=R*U(.45,.76)
            b.tube([(x+.0025*k+.0021*cos(3*t),y+width*sin(t)+.007*(1-cos(t))*sin(j+.31*k),
                     z+.006-R*(1-cos(t))+.002*sin(t*3)) for t in [tau*i/22 for i in range(23)]],.00189,m,5)
        b.tube([(x+.016,y,z+.006),(x+.02,y+.012,z-.021),(x+.017,y+.033,z-.126),(x+.015,y+.024,z-.156)],
               .00164,m,5)
        b.done('spare truss ties')

def rack_grain():
    # Milkiness of old oil and black watermarks under the hot basket.
    planks=sorted([o for o in C.objects if 'rack planks' in o.name],key=lambda o:o.location.x)
    mat=planks[0].data.materials[0]
    craft.vary(mat,hue=.019,value=.44,rough=.17,seed=4)
    craft.wet(mat,puddles=.40,scale=8.5,darken=.42,seed=6)
    nt=mat.node_tree;bs=craft.principled(mat)
    geo=nt.nodes.new('ShaderNodeNewGeometry')
    n=nt.nodes.new('ShaderNodeVectorMath')
    n.operation='MULTIPLY';n.inputs[1].default_value=(410,43,170)
    nt.links.new(geo.outputs['Position'],n.inputs[0])
    noise=craft._noise(nt,1,3,coords=n.outputs[0]).outputs['Fac']
    mark=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',noise,.53),6.3,True)
    n=nt.nodes.new('ShaderNodeVectorMath')
    n.operation='DISTANCE';n.inputs[1].default_value=base.STEAMER_POS
    nt.links.new(geo.outputs['Position'],n.inputs[0])
    d=n.outputs['Value']
    grunge=craft._noise(nt,23,3,coords=geo.outputs['Position']).outputs['Fac']
    rough_d=craft._math(nt,'ADD',d,craft._math(nt,'MULTIPLY',grunge,.096))
    patch=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',.291,rough_d),25,True)
    factor=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',mark,.38),craft._math(nt,'MULTIPLY',patch,.76),True)
    nt.links.new(craft._mix_color(nt,factor,craft._source(nt,bs.inputs['Base Color']),s.linear('#321E16')),bs.inputs['Base Color'])
    nt.links.new(craft._math(nt,'MULTIPLY',patch,.62),bs.inputs['Coat Weight'])
    # Displaced old steaming ring, wet sheen with a paler rim of lime on
    # the dry side, and flour wiped by two fingertips near the mortar.
    def math(fn,a,b=None,c=False):return craft._math(nt,fn,a,b,c)
    def add(a,b):return math('ADD',a,b)
    def mul(a,b):return math('MULTIPLY',a,b)
    def sub(a,b):return math('SUBTRACT',a,b)
    def clamp(a):return math('MULTIPLY',a,1,True)
    def dist(p):
        v=nt.nodes.new('ShaderNodeVectorMath')
        v.operation='DISTANCE'
        nt.links.new(geo.outputs['Position'],v.inputs[0])
        v.inputs[1].default_value=p
        return v.outputs['Value']
    speck=craft._noise(nt,232,3,seed=12,coords=geo.outputs['Position']).outputs['Fac']
    mark_r=add(dist((-1.118,1.421,TOP)),mul(.011,sub(grunge,.5)))
    edge=math('ABSOLUTE',sub(mark_r,.191))
    ring=mul(clamp(mul(sub(.006,edge),356)),clamp(mul(sub(speck,.38),5.8)))
    film=clamp(mul(sub(add(.197,mul(grunge,.037)),mark_r),75))
    dry=dist((-1.295,1.616,TOP))
    wipe=dist((-1.421,1.45,TOP))
    track=math('MINIMUM',math('ABSOLUTE',sub(wipe,.191)),math('ABSOLUTE',sub(wipe,.218)))
    area=clamp(mul(sub(add(.075,mul(.10,grunge)),dry),23))
    area=mul(area,clamp(mul(sub(track,.006),142)))
    dust=mul(area,clamp(mul(sub(add(speck,mul(grunge,.41)),.725),6)))
    border=mul(ring,.48)
    tint=craft._mix_color(nt,border,craft._source(nt,bs.inputs['Base Color']),s.linear('#BF9661'))
    nt.links.new(craft._mix_color(nt,mul(.61,dust),tint,s.linear('#D8BE95')),bs.inputs['Base Color'])
    nt.links.new(add(mul(.77,film),mul(.19,ring)),bs.inputs['Coat Weight'])
    nt.links.new(add(.167,mul(.27,speck)),bs.inputs['Coat Roughness'])
    rough=craft._source(nt,bs.inputs['Roughness'],'VALUE')
    nt.links.new(clamp(add(mul(rough,sub(1,mul(.57,film))),mul(dust,.53))),bs.inputs['Roughness'])


def tabletop_marks():
    b=Batch()
    org=V(base.STEAMER_POS)
    # Steaming water forced out between cane and worktop.
    for j in range(5):
        a=U(-1.4,1.53)
        L=U(.12,.65)
        r=.198+U(-.003,.006)
        b.tube([org+polar(a+L*t,r+.0035*sin(t*8+.4*j),-.00075) for t in [i/24 for i in range(25)]],
              [.0006+.00174*sin(i*pi/24)**.8 for i in range(25)],pick(['oil','drip']),5)
    for j in range(51):
        a=U(-1.9,1.717);p=org+polar(a,U(.195,.243),0)
        r=U(.001,.0045)
        b.bead(p,(r,r*.86,r*.46),'drip',7,4)
    # Split grain lines, curved skids and short gouges.
    for j in range(84):
        x=U(-1.606,-.807);y=U(1.095,3.464)
        length=U(.014,.136)
        dx=U(-.006,.006) if j%5 else U(-.076,.002)
        b.tube([(x,y,TOP+.00008),(x+dx*.64,y+length*.58,TOP+.00014),(x+dx,y+length,TOP+.00008)],
             [.00012,U(.00028,.00113),.00012],pick(['teak','oak','coal','char']),4)
    b.done('wet footprint and scars')


# ---- Tea things at the far end of the rack

def blossom(b,r,z,a,scale=1):
    """Five-petal painted sprays. Tiny slivers follow the curve of the old enamel."""
    def p(x,y,rr):
        return polar(a+x*scale/r,r+rr,z+y*scale)
    def stroke(x,y,dx,dy,w,m,rad=.0006):
        rows=[]
        for i in range(7):
            t=i/6
            width=w*sin(pi*(.05+.9*t))
            rows.append([p(x+t*dx+u*dy,y+t*dy-u*dx,rad) for u in [-width,width]])
        b.rows(rows,m,False,False)
    for x,y,dx,dy in [(.063,-.072,-.055,.03),(.01,-.042,-.03,.039),(-.02,-.003,.008,.033),
                      (-.012,.03,-.034,.04),(.036,-.056,-.083,.04),(-.018,.011,.049,.033)]:
        stroke(x,y,dx,dy,.045,'paper',.0004)
        for k in [-1,1]:
            stroke(x+.38*dx,y+.38*dy,dx*.37+k*dy*.36,dy*.37-dx*k*.36,.132,'sage')
    for x,y,d in [(-.036,.057,.023),(.022,.041,.016),(-.051,-.02,.019),(.009,-.027,.028),(-.007,.012,.009),(.041,-.046,.011)]:
        for k in range(5):
            u=tau*k/5+y*90
            stroke(x,y,d*cos(u),d*sin(u),.39,pick(['salt','skin','salt','paper']),.001)
        stroke(x-.003,y-.004,.006,.008,.41,'ochre',.0017)

def vacuum_flask(p):
    b=Batch()
    r=.077
    b.turn(ZERO,[(.066,0),(.078,.004),(.081,.011),(.081,.026),(.079,.029),(.077,.036),
             (r,.279),(.079,.284),(.079,.305),(.076,.309),(.074,.322),(.064,.336),(.042,.342),
             (.041,.352),(.043,.358),(.039,.361)],
           ['tin','tin','teal','tin','tin','teal','brass','teal','iron','teal','teal','teal','tin','tin','polish'],44)
    for z in [.041,.046,.262,.271]:
        b.band(ZERO,.0777,z,.0019,'wax' if z<.27 else 'brass',40)
    for j in range(24):
        t=tau*j/24
        b.tube([polar(t,.074,.311),polar(t,.073,.321),polar(t,.06,.337)],.00165,'teal',5)
    b.turn(ZERO,[(.036,.36),(.036,.369),(.04,.37),(.041,.377),(.036,.381)],'wax',28)
    # Side handle and folded galvanized bail.
    for a in [-.19,pi-.19]:
        b.tube([polar(a,.075,.293),polar(a,.087,.293)],.011,'tin',10)
        b.bead(polar(a,.087,.293),.005,'brass',8,5)
    for z in [.089,.249]:
        b.band(ZERO,.0784,z,.008,'tin',40)
    b.tube([polar(.293,r0,z) for r0,z in [(.075,.254),(.099,.254),(.114,.247),(.119,.232),
              (.119,.125),(.115,.104),(.104,.093),(.073,.094)]],
           [.008,.009,.009,.012,.012,.01,.009,.008],'char',12)
    b.tube([polar(t-.19,.084+.014*sin(t),.295-.092*sin(t)) for t in [pi*k/28 for k in range(29)]],.003,'tin',8)
    b.tube([polar(t-.19,.084+.014*sin(t),.295-.092*sin(t)) for t in [1.08+k*.081 for k in range(13)]],.007,'char',8)
    blossom(b,r,.169,-1.25,.753)
    for i in range(29):
        t=U(-2,.9);zz=pick([U(.009,.027),U(.278,.307),U(.03,.076)])
        rr=.0804 if zz<.028 else (.0787 if zz>.279 else .077)
        b.bead(polar(t,rr,zz),(.00088,U(.001,.007),U(.0007,.0029)),pick(['tin','oxide']),6,4,(0,0,t))
    b.done('flowered vacuum flask',p,(0,0,-.052))

def tea_mug(p):
    b=Batch()
    b.turn(ZERO,[(.039,0),(.044,.002),(.045,.005),(.045,.077),(.047,.082),(.047,.087),(.045,.088),(.043,.087),
              (.043,.083),(.042,.011),(.04,.007)],['iron','ink','salt','salt','ink','ink','ink','salt','salt','salt'],32)
    b.turn(ZERO,[(.0426,.036),(.0426,.041),(.041,.04),(.028,.04)],'oil',24)
    b.tube([(.042,0,.068),(.061,0,.070),(.071,0,.062),(.075,0,.048),(.073,0,.025),(.064,0,.018),
           (.043,0,.024)],.0051,'salt',10)
    for zz in [.009,.073]:b.band(ZERO,.0454,zz,.0012,'ink',28)
    blossom(b,.045,.042,-1.61,.34)
    b.done('enamel tea mug',p,(0,0,.057))

def tea_break():
    rng.seed(SEED_TEA)
    vacuum_flask((-1.10,3.346,TOP))
    tea_mug((-.962,3.199,TOP))
    b=Batch()
    # Cap upturned, a small stack of cork pads, a square metal tea caddy.
    p=(-.921,3.476,TOP)
    b.turn(p,[(.038,0),(.043,.002),(.045,.055),(.045,.063),(.043,.064),(.042,.062),(.04,.006)],
           ['tin','teal','tin','tin','tin','tin'],24)
    for i in range(3):
        x=-1.19+U(-.009,.009);y=3.04+U(-.012,.012)
        b.band((x,y,TOP),.061,i*.006,.006,'bean',24)
    parent=empty('tea caddy',(-1.241,3.54,TOP),-.22)
    box('tea tin',(0,0,.066),(.099,.084,.132),'rust paint',.007,parent=parent)
    for z in [.005,.111,.127]:
        box('bead',(0,0,z),(.101,.086,.005),'brass',.002,parent=parent)
    box('lid',(0,0,.135),(.102,.087,.014),'oxide',.004,parent=parent)
    for i in range(17):
        a=U(-pi,pi)
        b.bead((U(-1.27,-.946),U(2.92,3.11),TOP+.00068),(.006,.0015,.0011),pick(['chive','coal','bean']),6,4,(0,0,a))
    b.done('scattered tea')


# ---- Mortar and scraps

def crushed_food_materials():
    M['basalt']=s._mat(P+'basalt','#77726A',.61,0,108,.00092,(1,1,1),'#252722',var=.52)
    M['polished stone']=s._mat(P+'ground smooth','#969488',.39,0,91,.00033,(1,1,1),'#505148',var=.43)
    M['ginger']=s._mat(P+'fresh cut','#E6C977',.44,0,65,.00029,(1,1,1),'#CE9D52',coat=.14)
    M['garlic']=s._mat(P+'peeled','#EDE2BA',.38,0,42,.00018,(1,1,1),var=.23)
    M['sprout']=s._mat(P+'sprouted','#82983F',.47,0,53,.00019,(2,2,.29),'#6B6A26')
    M['garlic skin']=s._mat(P+'papery white','#DED1B0',.75,0,122,.00011,(1,1,.4),'#B98376')
    M['shallot skin']=s._mat(P+'blush skin','#B5624A',.69,0,68,.00013,(5,5,.25),'#DEAA86')
    for i,col in enumerate(('#BD805C','#823638','#A55048','#D1B890','#F0E1C2')):
        M['skin%d'%i]=s._mat(P+'onion parchment%d'%i,col,.68,grain=47,depth=.00019,stretch=(7,7,.28),var=.61)
    for key in ['garlic','ginger']:
        bs=craft.principled(M[key])
        bs.inputs['Subsurface Weight'].default_value=.095
        bs.inputs['Subsurface Scale'].default_value=.0034

def mortar():
    b=Batch()
    p=(-1.441,1.577,TOP)
    def wear(r,z,a,j):
        chip=.0036*exp(-((a-1.01)/.138)**2)*max(0,(z-.075)/.025)
        return r*(1+.009*sin(8*a+j*.33)+.004*cos(13*a+z*87)),z+.00069*sin(7*a+.51*z)-chip
    b.turn(ZERO,[(.063,0),(.071,.003),(.072,.007),(.067,.02),(.069,.024),(.091,.053),(.098,.081),
              (.098,.095),(.095,.101),(.083,.102),(.079,.10),(.075,.088),(.071,.064),(.062,.05),
              (.041,.032),(.018,.028),(.004,.027)],
            ['basalt']*7+['polished stone']*3+['basalt']+['polished stone']*5,48,warp=wear)
    for j in range(3):
        a=j*tau/3+.36
        b.bead(polar(a,.095,.082),(.013,.026,.014),'basalt',12,7,(0,0,a))
    b.done('stone mortar',p)
    # The grind end rests by the far wall of the mortar and the handle leans against the near lip.
    b=Batch()
    q=V(p)+V((-.012,-.006,.0558))
    b.turn(ZERO,[(.003,-.027),(.017,-.023),(.026,-.014),(.030,-.003),(.03,.015),
                 (.025,.041),(.021,.05),(.0185,.074),(.018,.127),(.021,.184),(.022,.194),(.019,.204),(.011,.208)],
                 ['polished stone']*4+['basalt']*2+['oak','char','oak','teak','teak','oak'],26)
    b.turn(ZERO,[(.0206,.057),(.021,.06),(.0198,.073),(.0187,.074)],'brass',24)
    for z in [.16,.165,.173]:
        b.band(ZERO,.021,z,.0027,'char',18)
    b.done('wood haft pestle',q,(0,.91,1.29))
    # Chopped remnants pressed against the interior.
    b=Batch()
    for i in range(32):
        a=U(0,tau);r=U(.021,.058)
        z=.026+r*r*6.8
        b.bead(V(p)+polar(a,r,z), (U(.002,.009),U(.002,.006),U(.002,.005)),
               pick(['garlic','ginger','ginger','sprout']),6,4,(0,0,a))
    b.done('last grind')

def clove(b,p,a,d):
    rows=[]
    for t,w in [(-1,.35),(-.71,.84),(-.41,1),(.15,.94),(.54,.61),(.85,.31),(1.2,.055)]:
        c=V(p)+polar(a,.015*d*t,.0063*d)+polar(a+pi/2,.005*t*t,0)
        row=[]
        for i in range(10):
            u=tau*i/10
            row.append(c+polar(a+pi/2,.0082*w*d*cos(u),.0068*w*d*sin(u)+.0017*t**3))
        rows.append(row)
    b.rows(rows,['paper','garlic','garlic','garlic','garlic','garlic'])

def ginger_and_peel():
    b=Batch()
    # Hand snapped ginger. Short ochre satellites and a wet yellow cross-section.
    p=V((-1.397,1.853,TOP+.022))
    def gnarly(r,z,a,i):
        return r*(1+.112*sin(a*4+z*28)+.136*cos(a*3+z*21)+.071*cos(a*6+i)),z+.0016*sin(2*a+z*12)
    for i,(u,dx,dy,length) in enumerate([(2.08,0,0,.109),(.38,-.009,.032,.062),(3.4,-.04,.073,.056),(1.29,.012,.072,.036)]):
        q=p+V((dx,dy,.009 if i==3 else 0))
        b.turn(q,[(.012,-.004),(.019,0),(.024,.009),(.021,length*.59),(.022,length*.72),(.018,length*.89),
              (.016,length),(.014,length+.0007),(.009,length+.001)],['bean','straw','straw','bean','straw','straw','ginger','ginger'],
              14,(.94,1,1),(0,1.55,u),gnarly)
    # Snapped ginger buds branch away from the main rhizome. Light cut
    # faces, creased joints and darker little eyes under each growing tip.
    for n,(dx,dy,a,t) in enumerate([(-.016,.014,2.76,1.04),(-.001,.047,1.41,.93),
             (-.041,.061,2.33,1.13),(.014,.051,.18,1.09),(-.034,.085,2.63,.65)]):
        c=p+V((dx,dy,.006))
        b.turn(c,[(.014,0),(.017,.008),(.013,.012),(.015,.016),(.013,.023),(.009,.029),(.004,.032)],
               ['bean','straw','burnt','straw','bean','wax'],10,(1,.9,1),(0,t,a),gnarly)
        b.bead(c+Euler((0,t,a)).to_matrix()@V((0,.004,.031)),(.004,.0026,.002),'cord',7,4)
    for k in range(7):
        a=-.6+.2*k
        b.tube([p+polar(2.08,.086,.004)+polar(a,.011,.003),p+polar(2.08,.101,.003)+polar(a,.015,.003)],
              .0008,'straw',4)
    for i in range(4):
        q=V((-1.446+i*.012,2.005+.006*i,TOP+.002*i))
        b.turn(q,[(.016,0),(.017,.002),(.015,.004),(.013,.0044),(.007,.0045)],['bean','bean','ginger','ginger'],
               16,(1,.76,1),(0,.13 if i else 0,U(-.5,.5)),gnarly)
    for x,y in [(-1.355,1.718),(-1.311,1.747),(-1.327,1.769),(-1.38,1.719),(-1.302,1.796),(-1.359,1.809),
                (-.929,1.66),(-.876,1.696),(-1.285,2.02)]:
        clove(b,(x,y,TOP),U(0,tau),U(.79,1.26))
    for i in range(41):
        if i<20:
            x=U(-1.407,-1.26);y=U(1.686,2.065)
        elif i<31:x=U(-1.386,-1.275);y=U(1.28,1.567)
        else:x=U(-.961,-.82);y=U(1.647,1.76)
        q=V((x,y,TOP+.0007));u=U(0,tau)
        m=pick(['shallot skin','garlic skin','skin','paper','linen'])
        size=U(.32,.91)
        rows=[]
        for k in range(6):
            t=k/5
            c=q+polar(u,size*.029*(t-.5),.003*t+.0016*sin(t*7)+size*.006*sin(pi*t))
            rows.append([c+polar(u+pi/2+.57*t,size*.011*s*sin(.18+2.86*t),.0035*s*s+.004*s*t**3) for s in [-1,0,1]])
        b.rows(rows,m,False,False)
    b.done('ginger cloves and skins')

def prep_corner():
    rng.seed(SEED_MORTAR)
    mortar()
    ginger_and_peel()


# ---- Wall fan

def wall_fan():
    """Slowly turning metal fan above the west shelf, visible at the start of S1."""
    # Cage plane XY. Local Z points along the axis, into the kitchen.
    center=V((-1.528,1.514,2.309))
    tilt=(0,1.824,.477)
    head=empty('circulator',center)
    head.rotation_euler=tilt
    cage=Batch()
    for r,z,m,rwire in [(.197,0,'iron',.0039),(.191,.032,'tin',.0028),
                        (.166,.056,'iron',.0019),(.121,.070,'iron',.0018),
                        (.076,.077,'iron',.002),(.194,-.028,'iron',.0031),
                        (.142,-.05,'oxide',.0023),(.079,-.061,'iron',.0026)]:
        cage.tube([polar(k*tau/48,r,z) for k in range(49)],rwire,m,6)
    for j in range(26):
        a=tau*j/26
        cage.tube([polar(a+turn,r,z) for turn,r,z in [(-.1,.057,-.065),(-.037,.142,-.05),
                   (0,.194,-.028),(0,.197,.002),(.018,.19,.032),(.048,.166,.056),
                   (.129,.106,.072),(.286,.042,.082)]],.00152,'iron' if j%3 else 'tin',5)
    for i in range(4):
        a=tau*i/4+.47
        cage.tube([polar(a,.197,z) for z in [-.033,.034]],.0062,'brass',6)
    cage.turn(ZERO,[(.033,.077),(.046,.078),(.046,.083),(.043,.086),(.039,.086),(.034,.089),(.009,.092)],
              ['iron','tin','brass','brass','teal','teal'],32)
    for a in [0,pi]:
        cage.bead(polar(a,.031,.089),.0035,'brass',8,4)
    cage.turn(ZERO,[(.031,-.184),(.053,-.174),(.071,-.134),(.069,-.078),(.075,-.073),(.074,-.064),
             (.047,-.057),(.012,-.046)],['char','teal','teal','oxide','brass','tin','iron'],28)
    for i in range(2):
        cage.band(ZERO,.072,-.128+i*.031,.0038,'iron',24)
    cage.done('black wire guard',parent=head)

    # Three stamped blades with a pitch change from hub to rim.
    b=Batch()
    for k in range(3):
        a=k*tau/3
        rows=[]
        for r,w,z in [(.021,.26,.002),(.045,.40,.002),(.09,.63,.003),(.135,.51,.002),
                      (.161,.421,.002),(.172,.31,0),(.177,.12,-.004),(.1775,.021,-.006)]:
            row=[]
            for side in [-1,1]:
                for i in range(8):
                    t=side*(2*i/7-1)
                    row.append(polar(a+t*w+r*2.9,r,.006+z+t*(.004+.105*r)-.006*t*t+.0013*side))
            rows.append(row)
        b.rows(rows,['oxide','sage','sage','sage','sage','sage','tin'])
        b.bead(polar(a+.1,.036,.016),.0048,'tin',8,4)
    b.turn(ZERO,[(.017,-.065),(.03,-.016),(.044,-.011),(.045,.023),(.032,.042),(.012,.048)],
              ['tin','teal','teal','teal','brass'],24)
    o=b.done('pressed vanes',parent=head)
    for f in range(-5,132,8):
        o.rotation_euler.z=.135*f+.35*sin(f*.062)+.43
        o.keyframe_insert('rotation_euler',index=2,frame=f)
    for fc in o.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'
    q=Euler(tilt).to_matrix()
    pivot=center+q@V((0,0,-.119))
    u=Batch()
    plate=V((XW+.017,1.393,2.251))
    box('motor bracket',plate,(.034,.119,.22),'teal',.008)
    for dy in [-.045,.045]:
        for dz in [-.082,.082]:
            u.bead(plate+V((.017,dy,dz)),.008,'tin',9,4)
    for side in [-1,1]:
        at=pivot+q@V((0,.079*side,0))
        u.tube([plate+V((.012,0,-.052)),at+V((-.028,0,-.089)),at],.012,'oxide',8)
        u.tube([at,at+q@V((0,-.027*side,0))],.017,'iron',10)
        u.bead(at,.0125,'brass',8,4)
    # Flex to a small bakelite rotary switch with a cloth-wrapped repair.
    sw=V((XW+.022,1.176,2.135))
    box('ceramic switch block',sw,(.041,.088,.112),'salt',.007)
    u.band(sw,.032,.018,.033,'char',24,rot=(0,pi/2,0))
    u.band(sw,.021,.049,.016,'iron',18,rot=(0,pi/2,0))
    u.tube([sw+V((.067,-.015,.011)),sw+V((.067,.015,-.011))],.0038,'twine')
    u.tube([sw+V((.003,0,.055)),(-1.763,1.182,2.218),(-1.75,1.202,2.24),(-1.71,1.254,2.25),
            pivot+V((-.022,0,-.061))],.0051,'char',8)
    u.tube([sw+V((.002,-.039,0)),(-1.778,1.117,2.137),(-1.791,1.114,2.16),(-1.795,1.114,2.21)],.005,'iron',8)
    u.done('motor bracket and cord')


# ---- Smaller repairs and items below the worktop

def stowed_rolls():
    """Three folding mats rolled and strapped on top of the tin on its side."""
    for i,(x,z) in enumerate([(-1.074,LOW+.19),(-.996,LOW+.19),(-1.038,LOW+.251)]):
        b=Batch()
        for k in range(28):
            a=tau*k/28
            b.tube([polar(a,.033,-.126-.004*cos(k*4)),polar(a,.035,0),polar(a,.033,.12+.003*sin(k*3))],
                   .0041,pick(['reed','split','straw']),5)
        for w in [.121,-.124]:
            b.tube([polar(t,.032*(1-.9*t/(tau*4)),w) for t in [tau*k/15 for k in range(61)]],.0039,'straw',5)
        for u in [-.088,.083]:
            b.band(ZERO,.04,u,.012,'cord' if i%2 else 'twine',18)
        b.done('rolled mat', (x,1.675+.017*i,z),(pi/2,0,-.084+i*.022))

def foot_repair():
    """Clamped iron shoes on the uprights, stray spillage stays west of the aisle."""
    rng.seed(SEED_FLOOR)
    b=Batch()
    for y in (1.16,2.39,3.62):
        box('iron shoe',(-.863,y,base.FLOOR+.026),(.055,.055,.052),'oxide',.0027)
        box('foot',(-.863,y,base.FLOOR+.004),(.074,.104,.008),'iron',.0026)
        for sign in [-1,1]:
            b.tube([(-.863,y+.038*sign,base.FLOOR+.008),(-.863,y+.038*sign,base.FLOOR+.013)],.0067,'tin',6)
        for z in (.046,.114,.139):
            b.tube([(-.855,y,base.FLOOR+z),(-.833,y,base.FLOOR+z)],.007,'oxide',6)
    for i in range(45):
        x=U(-1.096,-.822)
        y=U(2.855,3.908) if i%3 else U(1.113,2.422)
        b.bead((x,y,base.FLOOR+.00134), (U(.0018,.004),.0011,.00134),pick(['flour','linen','cord','chive']),6,4,(0,0,U(-pi,pi)))
    for i in range(12):
        y=U(2.3,3.96)
        x=U(-1.132,-.853)
        b.tube([(x,y,base.FLOOR+.0011),(x+.005,y+.009,base.FLOOR+.002),(x+.009,y+.026,base.FLOOR+.0012)],
              [.0006,.0014,.0003],pick(['straw','chive','bean']),5)
    b.done('shoes and spilled grain')

def worn_grip():
    """Pin repairs and glancing wear on the hardwood handle facing S1."""
    rng.seed(SEED_GRIP)
    b=Batch()
    for z,r in [(.404,.013),(.464,.015)]:
        b.tube([(0,-r+.0023,z),(0,r+.0034,z)],.0033,'brass',12)
        b.bead((0,r+.0033,z),(.0038,.0015,.0038),'brass',9,4)
    for k in range(26):
        z=U(.394,.474);a=U(-2.3,2.75)
        pts=[]
        for i in range(4):
            Z=z+i*.005
            r=.0125+(Z-.39)*.025 if Z<.45 else .014+(Z-.45)*.0645
            r=min(r,.016)
            pt=polar(a+.011*i+.018*cos(k+i),r,Z)
            pt.y+=.003
            pts.append(pt)
        b.tube(pts,[.0001,.00076,.00052,.00009],pick(['oak','char','teak']),4)
    for j in range(6):
        t=U(0,tau)
        b.tube([V((0,.003,0))+polar(t,.012,.379),V((0,.003,0))+polar(t+.2,.015,.383),
                V((0,.003,0))+polar(t+.37,.0185,.38+U(-.011,.008))],.00047,'twine',4)
    b.done('ladle pinned grip',base.LADLE_TIP,(0,0,.63))

def crock_repairs():
    # The rice crock has a rattan hoop tightened to prevent a hairline crack spreading.
    b=Batch()
    p=V((-1.493,2.548,TOP))
    for j in range(3):
        z=.423+j*.0048
        b.tube([p+polar(a,.172+.0019*cos(a*5),z+.0008*sin(7*a+.15)) for a in [tau*k/54 for k in range(55)]],
                .0026,['cord','burnt','cord'][j],6)
    for i in range(3):
        a=-.86+i*.021
        b.tube([p+polar(a,.173+.003*cos(t),.427+.009*sin(t)) for t in [tau*k/13 for k in range(14)]],.00184,'twine',5)
    for t in [0,1]:
        b.tube([p+polar(-.815,.176,.426),p+polar(-.773,.197,.415),p+polar(-.74+.026*t,.213,.39),
                 p+polar(-.637+.048*t,.216,.371-.014*t)], [.0019,.0016,.00115,.00051],'twine',5)
    local=random.Random(SEED_CROCK)
    for i in range(17):
        a=local.uniform(-1.9,.642)
        z=local.uniform(.353,.381)
        b.bead(p+polar(a,.211-.004*(z-.342)/.038+.0019*sin(5*a+z*23),z),
                (.0016,local.uniform(.0007,.0031),local.uniform(.0008,.0023)),pick(['stone','clay','burnt']),6,4,(0,0,a))
    b.done('bound rice jar')

def shelf_bearers():
    """Angle irons under the shelf bridge the gap to the six shared posts."""
    x0,y0,z0=base.RACK_POS
    b=Batch()
    z=LOW-.034
    for y in (y0-1.23,y0,y0+1.23):
        box('shelf bearer',(x0,y,z-.0095),(.872,.048,.020),'oxide',.0023)
        box('angle return',(x0,y-.021,z-.024),(.858,.006,.037),'iron',.0015)
        for sign in [-1,1]:
            x=x0+.437*sign
            box('post strap',(x,y,z-.016),(.055,.055,.051),'iron',.0023)
            b.tube([(x+sign*.026,y,z-.018),(x+sign*.034,y,z-.018)],.008,'tin',6)
            b.tube([(x,y,z-.097),(x-sign*.099,y,z-.015)],.009,'oxide',7)
            b.tube([(x-sign*.158,y-.024,z-.017),(x-sign*.158,y+.025,z-.017)],.0057,'tin',7)
    b.done('shelf brace rivets')


# ---- Closer to the camera, on the working side

def irregular_weave(ob):
    """Re-space the existing cane strips on a slightly racked loom.
    Sample at each crest and trough with intermediate knots across the span.
    Keep both cut edges solid. The underside hides behind the lid insert.
    """
    rand=random.Random(167)
    v=[]; faces=[]; color=[]
    # follow the original row lengths and materials, soften the regular checker
    width=.011
    me=ob.data
    begin=0
    for side in (-1,1):
        for i in range(-16,17):
            w=i*width
            limit=sqrt(.184**2-w*w)
            original=max(10,int(2*limit/width*5))
            lo,hi=[me.vertices[k].co for k in (begin,begin+2*original)]
            begin+=2*(original+1)
            span=(hi-lo).length*.5
            half=rand.uniform(.00456,.00535)
            off=rand.uniform(-.00057,.00057)
            tone=rand.choice([1,2,0,0,3,1,2]) if side==1 else rand.choice([3,2,2,1,0])
            twist=rand.uniform(-.0008,.0008)
            n=int(span/width*2)
            steps=sorted({-span,span}|{k*width*.5 for k in range(-n,n+1) if abs(k*width*.5)<span-.0009})
            for j,t in enumerate(steps):
                d=off+.00056*sin(32*t+.68*i)+.00031*cos(88*t+i)
                for edge in (-1,1):
                    across=w+d+edge*(half+.00027*sin(89*t+2*i)+.00016*cos(340*t+12*i))
                    x,y=(t,across) if side==1 else (across,t)
                    high=side*.00125*cos(pi*t/width)*(-1)**i
                    z=.314+.003*(1-(t*t+w*w)/.034)+high+edge*twist*.45
                    z+=.00112*sin(36*x-16*y)+.00085*cos(y*67+x*18)+.0023*(x*x+y*y)/.034
                    v.append((x+.0017*sin(22*y)+.011*y,y+.0013*cos(21*x),z))
                k=len(v)
                if j:
                    faces.append((k-4,k-2,k-1,k-3))
                    color.append(tone)
    me.clear_geometry()
    me.from_pydata(v,[],faces)
    me.polygons.foreach_set('material_index',color)
    me.polygons.foreach_set('use_smooth',[True]*len(faces))
    me.update()
    ob.modifiers[0].thickness=.00103


def second_prep():
    """Quick work before the stall closes. One knife, split chilli, seeds and papery skins."""
    local=random.Random(732)
    u=local.uniform
    M['red skin']=s._mat(P+'dried chilli','#A62710',.39,.0,65,.00035,(3,1,2),'#651C10',.12)
    M['pith']=s._mat(P+'pith','#D69748',.64,grain=103,depth=.00019)
    M['horn']=s._mat(P+'horn','#77412A',.31,.04,32,.0001,(7,.67,6),'#381F1B',.23)
    # Tapered ground bevel to the blade. Two pin scales, brass ferrule, iron tang.
    grip=empty('paring knife',(-.838,1.328,TOP+.0004),-.089)
    b=Batch()
    rows=[]
    for y,l,r,h in [(-.113,-.004,-.003,.002),(-.098,-.008,.003,.0029),(-.072,-.010,.011,.0032),
                      (-.048,-.010,.014,.0035),(-.008,-.009,.015,.0042),(-.006,-.009,.015,.0042),(-.004,-.007,.006,.0046),(.018,-.006,.006,.006)]:
        rows.append([(x,y,z+.0027+y*.024) for x,z in [(l,0),(l,h-.001),(l+.001,h),(r-.004,h*.69),(r,.0004),(r-.004,.0001)]])
    b.rows(rows,'steel',smooth=False)
    for k in range(3,len(rows)-2):
        for q in [-2,-4]: b.sl[k*6+q]=b.mats.setdefault('polish',len(b.mats))
    for dz,m in [(.004,'horn'),(-.004,'horn'),(0,'iron')]:
        b.turn((0,0,.008+dz),[(.007,0),(.0105,.005),(.009,.029),(.011,.085),(.012,.093),(.010,.100),(.006,.102)],
               m,14,(1,.39 if dz else .12,1),(-pi/2,0,0))
    b.turn((0,-.006,.008),[(.008,-.001),(.0102,.001),(.0106,.011),(.01,.012)],'brass',16,(1,.77,1),(-pi/2,0,0))
    for y in [.027,.079]:
        b.band((0,y,.012),.0031,0,.00445,'brass',10)
        b.bead((0,y,.0163),(.0013,.0013,.00056),'tin',7,3)
    b.done('peeling knife with double pins',parent=grip)
    b=Batch()
    for j,(x,y,ang,L) in enumerate([(-.84,1.468,1.76,.099),(-.822,1.621,4.07,.074),(-1.307,1.537,1.36,.108),
           (-1.309,1.643,-2.85,.059),(-.869,2.155,.56,.079)]):
        p=V((x,y,TOP))
        mid=[]
        rows=[]
        for k in range(13):
            t=k/12
            r=.0093*(.61+.40*sin(1.8+3*t)-.17*t)*(.69 if k==0 else 1)
            c=p+polar(ang,L*t,.001+r+.009*t**6)+polar(ang+pi/2,-.013*sin(4*t),.0019*sin(t*5)**2)
            mid.append(c)
            row=[]
            for i in range(9):
                a=tau*i/9
                rr=r*(1+.19*sin(4*a+5*t)+u(-.13,.11))
                row.append(c+polar(ang+pi/2,rr*cos(a),rr*sin(a)))
            rows.append(row)
        b.rows(rows,'red skin')
        b.tube([mid[0]+polar(ang,.004,0),mid[0],mid[0]+polar(ang,-.007,.001),
                mid[0]+polar(ang+.2,-.016,.004),mid[0]+polar(ang+.44,-.023,.002)],
                [.0086,.0075,.0031,.0018,.0013],'leaf',7)
        for i in range(2,8):
            b.tube([rows[k][i] for k in range(1,5)], [.0001,.00065,.00038,.0001],'skin' if i%3 else 'pith',3)
    for i in range(36):
        p=V((u(-.861,-.814),u(1.417,1.647),TOP+.00068))
        if i<22:b.bead(p,(.0025,.002,.0007),'ginger' if i%4 else 'pith',6,3,(0,.14,i*2.4))
        else:b.bead(p,(.0021,.0022,.002),'soy' if i%2 else 'burnt',6,4)
    # A curled husk, fibrous at the torn edge, under the heads laid outside the tray.
    for i in range(16):
        x=u(-.885,-.825); y=u(1.63,1.793)
        p=V((x,y,TOP+.00043));a=u(0,tau)
        rows=[]
        for k in range(7):
            t=k/6
            c=p+polar(a,t*.032,.008*t*t+.0012*sin(t*6+i))
            rows.append([c+polar(a+pi/2+t,.008*w*sin(.18+t*2.88),.0055*w*w+.004*t*w) for w in [-1,-.1,1]])
        m=local.choice(['garlic skin','shallot skin','skin','skin','paper'])
        b.rows(rows,m,False,False)
        b.tube([r[0] for r in rows],.00053,'twine' if i%4 else 'flour',3)
    b.done('chillies seeds and husks')


def scallion_bunch():
    """Bent hollow shoots relaxing over the folded mat bundle."""
    local=random.Random(818)
    u=local.uniform
    for i,col in enumerate(['#D4D296','#95AA4D','#527832','#416330','#688438']):
        M['green%d'%i]=s._mat(P+'onion%d'%i,col,.43,grain=74,depth=.000093,stretch=(3,.28,2),var=.47)
    b=Batch()
    for j in range(10):
        az=j*2.399
        x=.011*sqrt(j)*cos(az);z=.008*sqrt(j)*sin(az)
        L=u(.304,.393)
        a=u(-.15,.09)
        path=[]
        thick=u(.006,.008)
        for t in [0,.02,.055,.16,.25,.37,.49,.64,.75,.81,.88,.93,1.]:
            y=t*L
            path.append((x*(1+.45*sin(9*t))+.008*sin(j+t*6)+t*t*a*.31,y,
                        max(.007,.031+z+.009*sin(7*t)-.034*t**3)-min(.065,max(0,y-.30)**1.45*3.65)))
        rr=[thick*s for s in [.49,1.16,1.31,1,.94,.92,.92,.81,.78,.72,.56,.44,.14]]
        m=local.choice(['green2','green3','green4'])
        b.tube(path,rr,['flour','flour','green0','green0','green1','green1']+[m]*6,7)
        for i in range(5):
            o=V(path[0]);d=u(-.016,.016)
            b.tube([o,o+V((d*.4,-.006,.003)),o+V((d,-.014,-.003)),
                   o+V((d*.73,-u(.02,.034),-.007+u(-.007,.009)))],[.00092,.00074,.00057,.00019],
                  local.choice(['linen','garlic skin','twine']),4)
        tip=V(path[5])
        b.tube([tip,tip+V((.008,.051,.015)),tip+V((x*.8,.107,.021)),tip+V((x*1.2,.133,.012)),
                 tip+V((x*1.6,.177,-.007))],[.002,.0042,.004,.003,.00055],m,6)
    for k in range(4):
        b.tube([(.038*cos(t),.113+.0035*k+.004*cos(2*t),.037+.030*sin(t)) for t in [tau*i/20 for i in range(21)]],
                .0025,'cord' if k==2 else 'straw',5)
    b.tube([(.026,.121,.056),(.037,.122,.064),(.056,.132,.042),(.077,.112,.007)],.002,'straw',5)
    b.done('spring onions tied in rush',(-1.191,2.324,TOP+.073),(0,0,-1.007))


def apron_repairs():
    """Thin implements hang on the recessed apron behind the outer plank."""
    b=Batch()
    local=random.Random(8334)
    u=local.uniform
    face=-.8275
    for y,z in [(1.616,.783),(2.55,.772),(3.36,.782)]:
        b.bead((face,y,z),(.0031,.014,.014),'burnt',10,4)
        b.tube([(face-.002,y,z),(face+.012,y,z),(face+.016,y,z+.003),(face+.017,y,z+.012)],
               [.005,.0036,.004,.004],'tin' if y<3 else 'oxide',7)
        b.bead((face+.017,y,z+.013),(.0042,.0056,.0048),'brass',8,4)
    # Short open slash just above a butterfly inlay. Different end-grain.
    z=.759
    for y,w in [(1.427,.049),(1.895,.034),(3.151,.084)]:
        pts=[(face+.00058,y+t*w,z+u(-.003,.003)+.009*t) for t in [-1,-.54,-.07,.55,.77,1]]
        b.tube(pts,[.0001,.00093,.0016,.0011,.0009,.0001],'coal',4)
        for side in (-1,1):
            b.rows([[(face+dx,y+dy,z+side*h) for dx,dy in [(-.003,-wth),(.001,-wth),(.001,wth),(-.003,wth)]]
                     for h,wth in [(0,.009),(.019,.015),(.021,.013)]],'oak' if y<1.8 else 'teak',smooth=False)
            b.bead((face+.001,y,z+.015*side),(.0016,.0029,.0029),'iron',6,4)
    # Oxidised reinforcing plates nailed just beside the front posts.
    for y,side in [(1.16,1),(2.39,-1),(3.61,-1)]:
        b.rows([[(x,y+t*side,z) for t,z in [(-.018,.717),(.018,.717),(.106,.807),(.104,.817),(-.018,.817)]]
               for x in (face-.001,face+.0021)],'oxide',smooth=False)
        b.tube([(face+.0021,y+.018*side,.717),(face+.0021,y+.106*side,.807)],.0015,'tin',5)
        for dy,z in [(0,.739),(.004,.799),(.072,.803)]:
            b.bead((face+.0021,y+dy*side,z),(.0019,.0075,.0075),'brass',8,4)
            b.tube([(face+.0021,y+dy*side,z),(face+.0056,y+dy*side,z)],.0048,'iron',6)
    for j in range(71):
        y=u(1.09,3.644);L=u(.011,.063)
        r=u(.0007,.0022)
        z=u(.826,.865)
        b.tube([(-.8071,y,z),(-.8069,y+.4*L,z+.0013),(-.8071,y+L,z+.0021)],
                [.0002,r,.00012],local.choice(['oak','teak','burnt','char','coal']),3)
    # Trails on the end-grain below old spills. Four distinct origins.
    for y in (1.347,1.854,2.218,3.281):
        for i in range(4):
            a=y+u(-.012,.016)
            h=u(.011,.044)
            b.tube([(-.809,a,.869),(-.8066,a,.867),(-.8069,a+.002,.855),(-.8071,a+.001,.866-h)],
                  [.002,u(.002,.0048),.0023,.0013],'oil',5)
            b.bead((-.8068,a+.001,.866-h),(.0011,.0019,.0034),'oil',6,3)
    b.done('four spilled trails and cracked apron')

    # Pinned scissor halves. The lower loop hangs beside the one on the nail.
    b=Batch()
    for sign in [-1,1]:
        xx=.0026*sign
        o=V((xx,.020*sign,-.029))
        pts=[o+V((.0006*cos(3*t),.016*sin(t)+.0043*sign*cos(t),.024*cos(t)))
             for t in [tau*i/22 for i in range(23)]]
        b.tube(pts,.0049,'rust paint' if sign<0 else 'iron',7)
        b.tube([pts[9 if sign==-1 else 13],(xx,sign*.011,-.056),(xx,sign*.003,-.077),(xx,0,-.085)],
               [.005,.005,.0048,.007],'oxide',7)
        rows=[]
        for z,w,c in [(-.072,.005,.003),(-.082,.009,.0004),(-.096,.008,-.001),(-.143,.005,-.003),(-.179,.003,-.004),(-.187,.0006,-.004)]:
            rows.append([(xx+dx*sign,(c+dy*w)*sign,z) for dx,dy in [(-.0023,-1),(.0022,-1),(.0019,.5),(-.0023,1)]])
        b.rows(rows,'tin',smooth=False)
        b.tube([r[3] for r in rows],.00081,'polish',4)
    b.tube([(-.006,0,-.083),(.007,0,-.083)],.0064,'brass',12)
    b.tube([(.007,-.004,-.081),(.007,.004,-.085)],.00085,'iron',4)
    b.v=[V(p)-V((.0026,.024,0)) for p in b.v]
    o=b.done('kitchen shears',(face+.011,1.616,.783),(.246,0,0))
    # Loose double layer of indigo quilt with narrow contrasting binding.
    b=Batch()
    b.tube([(0,0,.004),(.0006,-.009,.001),(.001,-.011,-.018),(.001,-.006,-.039),
            (.001,.012,-.038),(.0001,.009,-.005),(0,0,.004)],.0039,'blue cotton',6)
    def fabric(i,j):
        t=i/14;v=j/15
        return V((.0028*cos(i*1.66+j*.4)+.002*sin(j*.96+i*.1)+.0027*sin(4*t-7*v),
                  .108*(t-v)+.011*v*t+.005*sin(j*.5)*v, -.026-.103*(v+t)+.004*sin(i*.6+t*3)*v))
    # Curved corners and pressed lines of piecing.
    for j in range(16):
        b.v.extend([fabric(i,j) for i in range(15)])
        if j:
            for i in range(14):
                k=len(b.v)-15+i
                m='blue cotton' if (i+j)%7 else 'linen'
                if i in [0,13] or j in [1,15]:m='cord'
                elif i in [1,12] or j in [2,14]:m='twine'
                b.face((k-15,k,k+1,k-14),m)
    for i in [0,14]:b.tube([fabric(i,j) for j in range(16)],.0031,'straw',5)
    for j in [0,15]:b.tube([fabric(i,j) for i in range(15)],.0031,'straw',5)
    for i in range(3,14,3):
        b.tube([fabric(i,j)+V((.0008,0,0)) for j in range(1,15)],.00083,'linen',3)
    o=b.done('quilted pot cloth',(face+.013,2.55,.772),(.048,0,0))
    m=o.modifiers.new(P+'cotton batting','SOLIDIFY')
    m.thickness=.0027
    m.offset=0
    craft.sway(o,index=0,amplitude=.096,frames_per_swing=29,seed=378)


def lid_and_lashing(root):
    local=random.Random(12881)
    u=local.uniform
    b=Batch()
    # Work from each pair of the original flat laces. Some smoked through,
    # some redone in clean willow. Slightly off axis, tensioned over both steps.
    for o in tuple(root.children):
        if 'lash' not in o.name:continue
        sp=o.data.splines[0]
        x,y,z,_=sp.points[2].co
        j=int(z/.09)
        k=round((atan2(y,x)-.29*j)*4/pi)
        a=k*pi/4+.29*j
        d=atan2(y,x)-a
        phi=.028*sin(k*32+j*13)+.015*cos(j*3+k*4)
        lean=.032*sin(7.8*k+3.66*j)+.012*cos(17*k)
        if (k,j)==(1,2):lean=-.045
        a+=phi
        r=.19595+u(-.00035,.00031)
        h=.051 if j==3 else .09
        worn=(j,k) in [(0,1),(1,-1),(1,2),(2,1),(3,0),(3,2)]
        if worn:o.data.materials[0]=M[local.choice(['straw','split','twine'])]
        sp.points.add(2)
        for i,(rr,f) in enumerate([(.189,.018),(.1964,.069),(.1967,.15),(r,.49),(.1965,.862),(.19636,.937),(.189,.992)]):
            theta=a+d+lean*(f-.5)+.004*sin(i*1.87+d*42+k)
            p=sp.points[i]
            p.co=(*rim(theta,rr,j*.09+h*f,j),1)
            p.radius=1+u(-.092,.092)
        # Lower curve resolution still gives 8 sides on a 5-pixel wide lacing.
        o.data.bevel_resolution=1
        if (j,k)==(1,0):
            o.data.materials[0]=M['tin']
            o.data.bevel_depth=.00136
            for i,pt in enumerate(sp.points):
                q=a+d*(1 if i in [0,1,5,6] else -1)+.006*sin(3*i)
                pt.co=(*rim(q,[.187,.197,.198,.1995,.1975,.197,.19][i],
                     j*.09+h*[.025,.081,.368,.523,.624,.918,.969][i],j),1)
            if d>0:
                for i in (0,1):
                    b.tube([rim(a+.022*cos(t),.1986+.0036*sin(t),j*.09+.046+.0028*i+.001*sin(2*t),j)
                            for t in [tau*k/10 for k in range(11)]],.00146,'tin',5)
        elif (j,k) in [(0,1),(2,1)] and d>0:
            # A snapped strand springs away from the hoop. Its partner stays tight.
            for i,(f,rr) in enumerate([(.02,.19),(.07,.196),(.16,.197),(.27,.198),(.38,.204),(.43,.213),(.422,.22)]):
                q=a+d+.023*sin(i*.66)+.012*i
                pt=sp.points[i]
                pt.co=(*rim(q,rr,j*.09+h*f,j),1)
                pt.radius=1-.104*i
            for i in (0,1,2):
                b.tube([V(sp.points[5].co.xyz),V(pt.co.xyz)+polar(q,.001,.0017*i),
                        V(pt.co.xyz)+polar(q+.46*i,.011,.001-.0046*i)],[.00084,.00058,.00018],'reed',3)
    # Lapped willow stitches pierce the rim of the lid and turn into the weave.
    for i in range(32):
        a=tau*i/32+u(-.016,.016)
        if 2.15<a<5.2 or i in [1,4,8,28]:continue
        j=3
        for k in range(2 if i%3==0 else 1):
            q=a+.021*k
            p0=rim(q-.034,.1935,.305,j)
            pts=[p0,rim(q-.027,.1964,.311,j),rim(q-.008,.1958,.3176,j),
                rim(q,.1922,.3219,j),rim(q+.025,.182,.3217,j),
                rim(q+.032,.178,.318,j),polar(q+.038,.174,.311)]
            b.tube(pts,.00167 if i%4 else .0013,
                   local.choice(['straw','twine','cord','reed','reed']),5)
            b.bead(p0,(.00172,.00284,.0034),'char',6,3,(0,0,q))
    # Coils of twisted stock gripping the paired ends of the handle.
    for sign in (-1,1):
        for i in range(5 if sign>0 else 3):
            pts=[]
            for k in range(15):
                t=k*tau/14
                pts.append((.0106*sin(t),sign*(.049+.0044*cos(t)-.00041*i),
                            .3193+.00221*i+.00163*sin(t+.5)+.0019*k/14))
            b.tube(pts,.0014,'cord' if i%3 else 'straw',5)
        for dx in [-1,1]:
            b.tube([(.007*dx,sign*.049,.325),(.011*dx,.051*sign,.322),(.016*dx,.053*sign,.32),(.018*dx,.054*sign,.311)],
                  .0023,'twine',6)
    # Two short repairs wrapping over earlier cane. A curled free end to each.
    for j,a,yarn in [(1,1.09,'cord'),(2,.571,'twine'),(0,-.026,'straw'),(3,.872,'straw')]:
        z=.09*j
        h=.09 if j!=3 else .051
        for k in range(4):
            zz=z+h*(.49 if j==2 else .68)-.0046*k
            pts=[rim(a-.034,.193,zz,j),rim(a-.036,.198,zz,j),rim(a-.018,.200,zz-.001,j),
                 rim(a+.023,.2005,zz-.002,j),rim(a+.049,.197,zz-.004,j),rim(a+.057,.193,zz-.003,j)]
            b.tube(pts,.0023,yarn if k!=2 else 'straw',6)
        b.tube([rim(a-.022,.198,zz+.013,j),rim(a+.014,.202,zz+.007,j),
                rim(a+.042,.2,zz-.005,j),rim(a+.083,.206,zz-.01,j),rim(a+.162,.204,zz-.018,j)],
               [.0015,.0021,.0022,.00152,.0009],yarn,5)
    # Knife scores and ends of unusually long fibres where the outer layer lifted.
    for j in range(4):
        lo=.09*j+.017
        for i in range(9):
            z=u(lo,lo+(.021 if j==3 else .056))
            a=u(-.76,1.93)
            length=u(.044,.415)
            slope=u(-.0025,.0024)
            b.tube([rim(a+length*f,.19436,z+slope*f+.00049*sin(f*7+i),j) for f in (0,.33,.67,1.)],
                [.00017,u(.00061,.00123),.00063,.00008],local.choice(['reed','burnt','char','straw']),4)
    b.done('turned rim and repair lashings',parent=root)
    # A ragged pair of cane ends catches the breeze at the damaged binding.
    for j,a,z,sign in [(2,1.359,.246,1),(1,.286,.111,-1),(3,.863,.298,1)]:
        b=Batch()
        org=rim(a,.196,z,j)
        pts=[rim(a+sign*.208*t,.196+.003*t+.009*t*t,z+.010*sin(t*3.74)-.006*t,j)-org
             for t in [k/9 for k in range(10)]]
        b.tube(pts,[.00235-i*.00018 for i in range(10)],'straw',5)
        for i in range(4):
            b.tube([pts[6],pts[8]+V((u(-.003,.003),.002,u(-.002,.003))),
                    pts[-1]+polar(a+sign*1.28,u(.002,.013),u(-.006,.005))],[.00075,.0006,.00011],
                    'reed' if i%2 else 'twine',4)
        o=b.done('lifting splint',org,parent=root)
        craft.sway(o,index=0,amplitude=.29,frames_per_swing=14,seed=673+j)
        craft.sway(o,index=1,amplitude=.35,frames_per_swing=10,seed=384+j)


def clinging_water(root):
    # The smaller drops are shallow, with a tight, silver Fresnel edge and
    # a trapped dark reflection from the wood underneath the meniscus.
    M['dew']=s._mat(P+'seam water','#E7D7C2',.063,.013,coat=.52)
    bs=craft.principled(M['dew'])
    bs.inputs['Transmission Weight'].default_value=.875
    bs.inputs['IOR'].default_value=1.333
    bs.inputs['Coat Roughness'].default_value=.05
    # A thin meniscus appears light at the crown in the raking light.
    nt=M['dew'].node_tree
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(nt.nodes.new('ShaderNodeNewGeometry').outputs['Normal'],sep.inputs[0])
    crown=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',sep.outputs[2],.20),2.9,True)
    nt.links.new(craft._math(nt,'SUBTRACT',.88,craft._math(nt,'MULTIPLY',crown,.81)),
                  bs.inputs['Transmission Weight'])
    b=Batch()
    local=random.Random(1207)
    u=local.uniform
    for j,a,h in [(3,.19,.026),(3,1.09,.021),(3,-.53,.017),(2,.37,.062),(2,1.176,.069),(2,1.638,.056),
            (1,1.40,.054),(1,-.135,.045),(0,.65,.057)]:
        width=u(.0021,.0031)
        z=.09*j
        b.tube([rim(a+.006*sin(i*1.5),.19453,z+.076-i*(.076-h)/5,j) for i in range(6)] if j<3 else
               [rim(a+.003*sin(i*1.5),.19453,z+.039-i*(.039-h)/5,j) for i in range(6)],
               [.00091,.00176,.0012,.0013,.00168,.00218],'oil',5)
        for k in range(6):
            t=a+u(-.15,.12) if k else a
            zz=u(h*.8,.037 if j==3 else .078) if k else h
            r=u(.00082,.00208) if k else width
            b.bead(rim(t,.1948,z+zz,j),(.75*r,r,1.46*r if k else 1.73*r),'dew',7,4,(0,0,t))
    b.done('condensate forming along rim',parent=root)
    for o in root.children:
        if 'slow trickle' in o.name or 'steam beads' in o.name:o.data.materials[0]=M['dew']


def seat_tiers(root):
    """Keep the common base and the vent on the east fixed. The middle tray
    was put back slightly askew, a folded corner of muslin props up the lid.
    Keep all local repairs and motion with the rim that carries them."""
    children=tuple(root.children)
    pivots=[]
    for j,(az,tip,dx,dy) in enumerate([(0,0,0,0),(-.175,0,.0045,-.0072),(.086,0,0,.001),(-.118,.031,-.001,.002)]):
        o=empty('nested hoop %d'%j,(dx,dy,0))
        o.parent=root
        o.rotation_euler=(0,tip,az)
        if tip:
            seat=V((.193,-.018,.27))
            o.location+=seat-Euler((0,tip,0)).to_matrix()@seat
        pivots.append(o)
    def tier(z):
        return max(0,min(3,int(z/.09)))
    shared_batches=('split ends','steam beads','pegged laps','turned rim','condensate forming')
    for o in children:
        if o.name.startswith(tuple(P+n for n in shared_batches)):
            # Connected islands here include the little knots and snags.
            me=o.data
            group=list(range(len(me.vertices)))
            def find(k):
                while group[k]!=k:
                    group[k]=group[group[k]]
                    k=group[k]
                return k
            for e in me.edges:
                a,b=e.vertices
                group[find(a)]=find(b)
            spans={}
            for v in me.vertices:
                k=find(v.index)
                z=v.co.z
                a,b=spans.get(k,(z,z))
                spans[k]=min(a,z),max(b,z)
            transforms={key:pivots[tier((a+b)*.5)] for key,(a,b) in spans.items()}
            turns=[ob.rotation_euler.to_matrix() for ob in pivots]
            for v in me.vertices:
                parent=transforms[find(v.index)]
                v.co=turns[pivots.index(parent)]@v.co+parent.location
            me.update()
            continue
        if o.type=='CURVE':
            z=o.data.splines[0].points[2].co.z
        elif 'slow trickle' in o.name or 'lifting splint' in o.name:
            z=o.location.z
        else:z=o.location.z+sum(v.co.z for v in o.data.vertices)/len(o.data.vertices)
        o.parent=pivots[tier(z)]
    # One narrow corner of the liner turns over the lip. Dry thread tips.
    b=Batch()
    for a,width,length in [(1.786,.189,.058),(-.583,.124,.034)]:
        rows=[]
        for i in range(12):
            row=[]
            for k in range(19):
                t=k/9-1
                phi=a+t*width+.046*(i/11)**2
                fold=.0034*sin(11*t+2*i/11)+.0018*cos(17*t+i*.43)
                if i<3:
                    r=.176+.011*i
                    z=.2702+.0011*i
                else:
                    f=(i-2)/9
                    r=.198+.008*sin(f*2)+fold*f**.55
                    z=.272-length*f*(1-.58*abs(t-.11)**.81)+fold*f
                row.append(rim(phi,r,z,2))
            rows.append(row)
        b.rows(rows,['linen','linen','linen','flour','flour','linen','linen','linen','linen','blue cotton','flour'],False,False)
        for k in [1,15,16,17,18]:
            p=rows[-1][k]
            b.tube([p,p+V((.001,.002,-.004)),p+polar(a,.003,-.009+.002*sin(k))],[.00091,.00068,.00025],'flour',4)
    o=b.done('muslin tucked in lid',parent=pivots[2])
    m=o.modifiers.new(P+'muslin selvage','SOLIDIFY')
    m.offset=0;m.thickness=.00085


def ladle_materials():
    """Planished steel has an almost white tinned edge and a tea-coloured
    water line interrupted by polishing. All marks move with the bowl."""
    M['lip']=s._mat(P+'rubbed steel','#DCE0D8',.209,.67,101,.000019,(1,1,1),'#988169',var=.18)
    M['hammer']=s._mat(P+'spotted aluminium','#C4C8C3',.248,.79,37,.000044,(1,1,1.7),'#998673',var=.25)
    m=M['hammer']
    nt=m.node_tree;bs=craft.principled(m)
    L=nt.links.new
    coord=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    xyz=nt.nodes.new('ShaderNodeSeparateXYZ');L(coord,xyz.inputs[0])
    def op(method,x,y,clamp=False):return craft._math(nt,method,x,y,clamp)
    def add(x,y):return op('ADD',x,y)
    def mul(x,y):return op('MULTIPLY',x,y)
    def sub(x,y):return op('SUBTRACT',x,y)
    d=craft._noise(nt,77,4,seed=8,coords=coord).outputs['Fac']
    blots=craft._noise(nt,27,3,seed=14,coords=coord).outputs['Fac']
    # Local Y is depth from the mouth. Tannin on the interior of the cup.
    depth=add(xyz.outputs[1],mul(-.069,xyz.outputs[2]))
    stripe=add(sub(depth,.012),mul(.009,sub(d,.5)))
    stained=op('MULTIPLY',sub(.00183,op('ABSOLUTE',stripe,0)),601,True)
    faces=op('MULTIPLY',sub(add(blots,mul(d,.43)),.73),6.2,True)
    mask=op('ADD',mul(.79,stained),mul(.64,faces),True)
    c=craft._mix_color(nt,mask,craft._source(nt,bs.inputs['Base Color']),s.linear('#705442'))
    L(c,bs.inputs['Base Color'])
    rough=craft._source(nt,bs.inputs['Roughness'],'VALUE')
    L(add(mul(mask,.25),mul(rough,.84)),bs.inputs['Roughness'])


def twisting_grip():
    """Yaw around the vertical through the lip. LIFE takes the drip precisely there."""
    b=Batch()
    for z in [.344,.351,.464]:
        b.band((0,.003,0),.01466 if z<.46 else .01527,z,.00163,'lip',22)
    for j in range(4):
        b.tube([(.0137*cos(t),.003+.0137*sin(t),.397+.00255*j+.0023*sin(t+1.74)+.002*t/tau)
                for t in [i*tau/14 for i in range(15)]],.00161,'cord' if j==2 else 'straw',5)
    b.tube([(.013,.005,.399),(.016,.008,.396),(.016,.007,.378),(.019,.012,.369),(.017,.014,.362)],
           [.0016,.0017,.0014,.00115,.00048],'twine',6)
    for i in (-1,1):
        b.tube([(.013,.008,.389),(.016,.011,.384),(.019,.012+i*.005,.379),(.024,.017+i*.009,.375)],
               [.0019,.0013,.00086,.00022],'reed',5)
    grip=b.done('split handle binding',base.LADLE_TIP,(0,0,.63))
    for o in (grip,C.objects[P+'soup ladle'],C.objects[P+'ladle pinned grip']):
        for f in range(-6,132,3):
            o.rotation_euler.z=.604+.041*sin(.164*f+.32)*(.61+.53*exp(-((f-52)/26)**2))+.013*cos(.077*f)
            o.keyframe_insert('rotation_euler',index=2,frame=f)


def dried_chilli_string():
    """Light dry pods strung by the stalk, looped over the rail splice."""
    M['lac']=s._mat(P+'dark chilli','#7F2319',.49,0,57,.00022,(4,4,.84),'#471A13',.11)
    M['brick']=s._mat(P+'pepper crease','#9D3820',.55,0,49,.00037,(3,3,.4),'#471D12',.04)
    b=Batch()
    # Bight wraps over the iron even at the end of a swing.
    for side in (-1,1):
        path=[(.007*side,.0146*cos(t),.0146*sin(t)) for t in [i*pi/12 for i in range(13)]]
        b.tube([(.001,.003,-.061),(.004,.011,-.029)]+path+
               [(-.004,-.008,-.028),(.001,-.003,-.055),(.0035,.005,-.139)],.00177,'twine',5)
    for i in range(4):
        b.tube([polar(t,.0078,-.046-.003*i+.0017*sin(t)) for t in [tau*k/10 for k in range(11)]],
               .00184,'cord' if i%3 else 'reed',5)
    local=random.Random(1002);u=local.uniform
    # Stems threaded directly on the doubled cord, tied off beneath.
    b.tube([(.001,.002,-.05),(.001,0,-.079),(0,0,-.107),(.002,.001,-.139)],.0026,'cord',5)
    for j in range(4):
        b.tube([polar(t,.0053,-.119-.0033*j+.002*sin(2*t)) for t in [tau*k/9 for k in range(10)]],.0017,'twine',4)
    for i in range(12):
        a=2.4*i+u(-.17,.17)
        h=-.062-i*.0067+u(-.003,.003)
        radius=u(.016,.025) if i<9 else u(.006,.016)
        length=u(.076,.124)
        reach=u(.013,.053) if i<8 else u(.007,.025)
        neck=polar(a,radius,h-.019)
        b.tube([polar(a,.0004,h+.003),polar(a+.126,.013,h),neck,neck+V((0,0,-.005))],
               [.0011,.002,.0034,.0062],local.choice(['leaf','cord','chive']),5)
        rows=[]
        r=u(.0064,.0112)
        bend=u(-1.33,1.47)
        for j in range(11):
            t=j*.1
            q=neck+polar(a+bend*t*.65,reach*(1-(1-t)**2),-length*t)+polar(a+1.57,.003*sin(i+t*7),0)
            rad=r*(1-.45*t-.50*t**3)*(.38 if j==0 else 1)
            rows.append([q+polar(a+tau*k/8+.37*t,rad*(1+u(-.24,.24)+.21*cos(t*7+k*2)),rad*.22*sin(k*3.4+t)) for k in range(8)][::-1])
        m=local.choice(['lac','red skin','brick','lac'])
        b.rows(rows,[local.choice(['leaf','bean','chive'])]+[m]*9)
        b.tube([row[1] for row in rows[1:-2]],.00044,'lac' if m!='lac' else 'skin',3)
    o=b.done('a string of chillies',(-.914,base.LADLE_HOOK[1],RAIL_Z))
    for f in range(-7,133,4):
        gust=.49+.49*exp(-((f-61)/25)**2)
        o.rotation_euler=(.106*gust*sin(f*.148),.075*gust*sin(f*.156+1.22),.163*sin(f*.099+.193))
        o.keyframe_insert('rotation_euler',frame=f)


def shelf_wear():
    b=Batch()
    # Corked spare sauce flask lying along the deep space ahead of the big jars.
    origin=(-1.567,1.566,1.5278)
    b.turn(origin,[(.024,0),(.031,.004),(.032,.009),(.031,.091),(.030,.101),(.021,.114),
                    (.014,.12),(.012,.158),(.016,.16),(.016,.168),(.01,.17),(.011,.18),(.009,.184)],
           ['glass','glass','glass','glass','glass','glass','glass','glass','glass','glass','wax','wax'],
           16,(1,1,1),(-pi/2,0,-.061))
    for h in [.015,.090,.143]:
        b.band(origin,.032 if h<.1 else .014,h,.0041,'teal' if h<.1 else 'twine',15,rot=(-pi/2,0,-.061))
    # Chestnut glaze runs over the shelf, a patch of crazed ceramic between racks.
    local=random.Random(73);u=local.uniform
    for y,z in [(1.287,1.496),(1.75,1.496),(2.29,1.496),(2.65,1.579),(3.18,1.579)]:
        for j in range(3):
            yy=y+u(-.026,.029)
            b.tube([(-1.556,yy,z),(-1.522,yy+.003,z),(-1.52,yy+.004,z-.003),(-1.519,yy,z-u(.013,.034))],
                   [.003,.0036,.0028,.0013],'oil',5)
    for y,z in [(1.212,1.341),(1.683,1.34),(2.77,1.335)]:
        for i in range(3):
            pts=[(-1.7789,y,z)]
            for j in range(5):
                p=pts[-1]
                pts.append((p[0],p[1]+.009*(i-1)+u(-.014,.012),p[2]-u(.01,.033)))
            b.tube(pts,[.0009,.0011,.00077,.00053,.00044,.0001],'mortar',3)
    # Two spare stops with russet paper seals, and loose folded labels.
    for y,x,r in [(1.197,-1.562,.021),(1.338,-1.55,.015),(2.211,-1.558,.017)]:
        b.band((x,y,1.496),r,0,.015,'rust paint',12)
        b.band((x,y,1.496),r+.002,.014,.003,'brass',12)
        b.band((x,y,1.496),r-.002,.017,.0015,'paper',12)
    b.done('spare flask and corks')
    # Dust clings to upward-facing shoulders, thins under the labels.
    shelf=C.objects[P+'spice and preserves']
    for slot in shelf.material_slots:
        mat=slot.material
        if mat.name not in [P+n for n in ['glass','molasses','teal','soy','kiln','stone','ink','plum','sage','moss']]:continue
        m=mat.copy();m.name=mat.name+' shoulder'
        slot.material=m
        nt=m.node_tree
        bs=craft.principled(m);L=nt.links.new
        xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
        L(nt.nodes.new('ShaderNodeNewGeometry').outputs['Normal'],xyz.inputs[0])
        noise=craft._noise(nt,42,3,seed=23).outputs['Fac']
        dust=craft._math(nt,'MULTIPLY',xyz.outputs[2],noise,True)
        c=craft._mix_color(nt,craft._math(nt,'MULTIPLY',dust,.32),
                           craft._source(nt,bs.inputs['Base Color']),s.linear('#BBA984'))
        L(c,bs.inputs['Base Color'])
        r=craft._source(nt,bs.inputs['Roughness'],'VALUE')
        L(craft._math(nt,'ADD',r,dust,True),bs.inputs['Roughness'])


def root_ends():
    b=Batch()
    local=random.Random(4424)
    u=local.uniform
    # Root plate shaved off with a web of attached root hairs beside its skins.
    for x,y,z in [(-.835,1.73,.0031),(-.90,1.64,.0029),(-1.251,1.735,.0034)]:
        c=V((x,y,TOP+z))
        b.bead(c,(.009,.008,.0036),'bean',10,4)
        for i in range(14):
            a=i*2.399
            b.tube([c+polar(a,.004,.001),c+polar(a+.39,.007,.005),
                    c+polar(a+.15,.011,.005),c+polar(a-.06,u(.013,.023),u(-.002,.006))],
                   [.00093,.0008,.00063,.00019],local.choice(['twine','cord','linen','twine']),4)
    # Crush of garlic and ginger on the way from pestle to mortar.
    for j in range(31):
        x=u(-1.366,-1.262);y=u(1.599,1.719)
        b.bead((x,y,TOP+.00084),(u(.0007,.0039),.00127,.00156),
                local.choice(['ginger','paper','garlic','straw']),5,3,(0,0,j*2.37))
    b.done('shaved root plates')

# ---- Assembly

def build():
    global C
    # These are survey counts, derived from the lead's inventory.
    assert len(TOOL_Y)==N_HOOKS and len(TIES)==N_TIES and len(OIL_TINS)==N_TINS
    assert ''.join(SHELF_ORDER).count('c')==N_CROCKS
    assert ''.join(SHELF_ORDER).count('b')==N_BOTTLES
    C=bpy.data.collections.new('BAMBOO')
    bpy.context.scene.collection.children.link(C)
    rng.seed(SEED)
    s.rack(position=base.RACK_POS,prefix=P+'rack ',collection=C)
    basket=s.steamer(position=base.STEAMER_POS,prefix=P+'steam ',collection=C)
    materials()
    ladle_materials()
    ladle()
    rail()
    pantry_materials()
    crushed_food_materials()
    splashback()
    wall_shelves()
    tools()
    towel_materials()
    towel()
    baskets()
    lower_rack()
    aromatics()
    dry_goods()
    steamer_repairs(basket)
    counter_hardware()
    coils()
    rack_grain()
    tabletop_marks()
    tea_break()
    prep_corner()
    sliding_beads(basket)
    wall_fan()
    stowed_rolls()
    foot_repair()
    worn_grip()
    pegged_splices(basket)
    crock_repairs()
    shelf_bearers()
    second_prep()
    scallion_bunch()
    apron_repairs()
    lid_and_lashing(basket)
    clinging_water(basket)
    seat_tiers(basket)
    twisting_grip()
    dried_chilli_string()
    shelf_wear()
    root_ends()
