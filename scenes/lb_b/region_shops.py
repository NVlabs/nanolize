"""Across the gutter, 18:45. +Y faces camera, negative X goes screen right.
Built as small batches by trade, bay and motion pivot. Metres.
The three visible lots are 2 (repair), 3 (grocer), 4 (closing shutters).
Each table below drives its own builder. Coordinates without a local pivot are
world space. For the goods on a shelf, change the matching row in STOCK.
For wind see skin(), awning(), cloth(), blind(), hanging() and fan().
For power see WATTS, practicals(), and the five practical materials in materials().
All built-in shape keys, keyframes and materials survive a farm reload.
"""
import random
from math import sin, cos, tau, pi, sqrt, exp
import bpy
from mathutils import Vector, Euler
import base
import shared as s

P='SHOPS_'
Y=base.SHOPS_Y
EDGES=base.BAY_EDGES
HEIGHTS=base.SHOP_HEIGHTS
REVEAL=(.27,.46,.41,.32,.57,.27,.50)
FRONTS=tuple(Y-y for y in REVEAL)
SEED=180986
BAYS=range(len(HEIGHTS))
N_STEPS=(2,2,2,3,3,2,2)
WATTS=(30.,42.)
WARM=(1,.542,.247)
COOL=(.81,.93,1)
ZERO=(0,0,0)

# Stable local seeds. A changed crate does not rearrange the stock on the shelves.
CLOTH_SEED=486
SHUTTER_SEED=755
SHELF_SEED=142
CRATE_SEED=5557
TOOLS_SEED=23
DRIED_GOODS_SEED=982
SPARES_SEED=423
BOARDS_SEED=152
RATTAN_SEED=385
SWEEPINGS_SEED=4158
BACK_DOOR_SEED=412
UPSTAIRS_SEED=891
HAT_SEED=536
THRESHOLD_SEED=107
MAT_SEED=167
FRUIT_SEED=852

# Awnings by bay. Cotton shades are assigned after the canvas is deformed.
AWNINGS=(1,2,3,4,5)
COTTON={'salvage':'8196AD','offcut':'6B7981','indigo':'384658','canvas':'48736A','faded':'899D84','tar':'505862','redcotton':'A54837',
        'madder':'77392C','buff':'C1A477','flax':'BEAF8A','denim':'456278','stripe':'96714C','warp':'BD7561','weft':'693E30','sunbleached':'D8C49E'}

# Blinds and cloths use x, y, pivot height, width, hanging length, optional colour.
BLINDS=((-0.119,Y+.263,2.486,.815,.793),(-4.638,Y+.461,2.419,.535,1.176),(2.726,Y+.34,2.451,1.70,.925))

# First row is the red hanging cloth, other rows dry at the balconies.
LAUNDRY=[(-1.899,Y+.49,2.379,.435,1.371,'redcotton'),
        (-3.019,Y+.57,4.89,.46,.897,'denim'),(-3.688,Y+.61,4.89,.56,1.15,'flax'),
        (-4.283,Y+.61,4.89,.417,.757,'madder'),(1.737,Y+.52,4.91,.583,.826,'faded'),
        (2.495,Y+.52,4.91,.647,1.08,'buff')]

# Bay, starting side, leaf count, leaf width, fold angle, timber.
SHUTTERS=[(0,1,6,.43,.44,'lacquer'),(1,-1,5,.36,.88,'bottle'),
          (2,1,4,.248,1.32,'marine'),(3,1,4,.215,1.335,'lacquer'),
          (4,1,9,.309,.204,'shutter'),(4,-1,3,.216,1.241,'umber'),
          (5,-1,7,.39,.363,'tin'),(6,1,7,.39,.72,'elm')]

# Bench centre, finished height, width, depth, joinery, closed front.
TABLES=[(-.231,-8.246,.986,1.03,.621,'lacquer',1),
        (-3.869,-8.506,.936,1.576,.703,'bottle',0),
        (-1.714,-9.681,1.03,.71,1.076,'tea',1),
        (1.707,-9.26,.84,1.8,.62,'elm',0),
        (-6.67,-8.35,.96,1.48,.62,'fir',1),
        (5.22,-8.471,.94,1.56,.71,'marine',0)]

# Shelf centre, width, depth, shelf heights, wood.
RACKS=[(-.186,-8.431,.91,.245,(1.324,1.682,2.015),'tea'),
       (-1.793,-10.031,.499,.338,(1.34,1.686,2.021),'elm'),
       (-3.965,-10.29,1.73,.311,(.664,1.042,1.508,1.92),'marine'),
       (-.571,-10.17,.984,.28,(.641,.968,1.347,1.758,2.12),'tea'),
       (-2.779,-9.529,.52,.656,(.692,1.063,1.382,1.806),'elm')]
PAPERS=('paper','label','flax','yellow','fadedblue','sage','seal','milk')
GLAZES=('brown','kelp','soy','porter')

# Each rack from bottom up. b bottle, p parcel, t tin, r reel, v valves, s speaker, - gap.
STOCK=(('bb-bbtt','pptptt','bbbbbpb'),('ptb','ttt','bbb'),
       ('ppp-rbbtt-bb','rbptt-vrrb-p','tbs-p-trbp','v--br-vbpbp'),
       ('ttpppp','-bbbbbbt','bb-bbpp','p-tptt','bbpb-bb'),('ttp','bpb','ppp','t-b'))
BALCONIES=(2,4)
PIPE_X=(-11.764,-8.094,-4.99,-2.473,.592,4.078,7.194)

# Wire spans between adjoining premises. Start/end x, start/end height and sag.
SPANS=((-11.59,-8.16,3.54,3.87,.208),(-9.54,-5.04,3.86,3.26,.235),
       (-5.05,-2.37,3.26,3.09,.164),(-5.093,-2.398,3.26,3.19,.287),
       (-2.353,.526,3.128,3.261,.18),(-2.365,.499,3.196,3.28,.254),
       (.54,3.949,3.28,3.705,.209),(3.961,7.247,3.715,3.522,.156),
       (7.23,11.82,3.46,4.22,.215),(-2.377,.418,2.633,2.631,.177),
       (-5.041,-2.319,2.513,2.441,.158),(.517,3.905,2.692,2.394,.245),
       (-5.051,.546,3.972,3.564,.431))

# Crate centre x and y, foot, size and yaw. Packing or basket rests on the lid.
CRATES=((-0.149,-7.677,.18,.647,.403,.329,-.132),
        (-.107,-7.654,.509,.592,.352,.291,.319),
        (-2.896,-7.776,.18,.518,.398,.319,.227),
        (-2.913,-7.797,.499,.459,.378,.288,-.291),
        (1.229,-7.729,.18,.582,.374,.339,-.174),
        (1.324,-7.711,.519,.556,.343,.362,.209),
        (-1.736,-8.456,.18,.555,.458,.318,-.16),
        (-4.308,-8.486,.359,.374,.402,.359,.117),
        (3.478,-7.674,.18,.54,.438,.253,.037))

# Baskets, basins and plants. Centre x and y, foot, rim radius, height. Plants add foliage height.
BASKETS=[(-.126,-7.653,.80,.176,.223),(-1.768,-8.495,.498,.212,.206),
         (-1.588,-7.681,.18,.236,.37),(-1.991,-7.648,.18,.152,.242),
         (-.657,-7.587,.18,.164,.259),(3.457,-7.682,.433,.127,.28),
         (1.325,-7.713,.881,.184,.156),(2.992,-7.686,.18,.151,.335),
         (-.834,-9.791,.18,.212,.316),(-.395,-9.79,.18,.159,.312),
         (-4.114,-7.773,.18,.25,.338),(-5.693,-7.716,.18,.229,.419),
         (-6.194,-7.824,.18,.237,.332),(5.384,-7.765,.18,.255,.294),
         (4.805,-7.765,.18,.241,.314)]
BASINS=((3.455,-7.684,.713,.154,.095),(2.154,-7.681,.18,.212,.155),(2.167,-7.687,.237,.184,.144))
PLANTS=[(.796,-7.526,.18,.111,.235,.393),(-2.919,-7.768,.787,.121,.193,.375),
        (-3.347,-7.326,3.917,.122,.171,.304),(2.545,-7.613,.18,.142,.279,.491),
        (-4.644,-7.613,.18,.153,.26,.442),(-.919,-8.556,.18,.111,.175,.291),
        (-4.227,-7.347,3.917,.22,.36,.584),(-3.783,-7.392,3.917,.172,.211,.495),
        (3.062,-7.535,3.917,.174,.312,.512),(2.71,-7.622,3.917,.166,.413,.722),
        (-5.906,-7.678,.18,.18,.311,.65)]
FAN=(-3.493,-8.464,.936)

# Hanging stock. Hook coordinate, length and contents.
BUNDLES=[
    (-1.467,-8.064,2.32,.741,'chilli'),(-1.683,-8.21,2.32,.834,'garlic'),
    (-1.982,-7.714,2.32,.626,'reeds'),(-.699,-7.907,2.32,.853,'garlic'),
    (-.432,-7.692,2.32,.63,'chilli'),(.171,-7.803,2.32,.932,'reeds'),
    (-.116,-7.683,2.32,.594,'chilli'),
    (-2.739,-7.647,2.326,.565,'cable'),(-2.927,-7.879,2.326,.776,'cord'),
    (-3.091,-7.678,2.326,.407,'cable'),(-4.177,-8.17,2.326,.512,'cord'),
    (-4.351,-7.744,2.326,.721,'cable'),(-4.721,-7.567,2.326,.676,'cord'),
    (.827,-7.894,2.57,.714,'reeds'),(1.175,-7.623,2.57,1.072,'cord'),
    (1.497,-7.848,2.57,.614,'reeds'),(3.458,-7.807,2.57,.91,'garlic'),
    (-5.735,-7.627,2.534,.802,'cable'),(-5.984,-7.823,2.534,.646,'cord')]
SCALE=(-1.625,-9.437,1.03)
WEAR_SEED=3621
HAT=(1.693,-7.821,1.636)
UMBRELLA=(1.051,-7.396,.18)

# Totals are derived from the layout so varying a count only requires one edit.
N_AWNINGS=len(AWNINGS)
N_BLINDS=len(BLINDS)
N_BUNDLES=len(BUNDLES)
N_SHELVES=sum(len(shelf[4]) for shelf in RACKS)
N_BOTTLES=sum(row.count("b") for rack in STOCK for row in rack)+5+4
N_PACKAGES=sum(row.count("p")+row.count("t") for rack in STOCK for row in rack)+12
N_PLANTS=len(PLANTS)
N_BASKETS=len(BASKETS)

M={}
rng=random.Random(SEED)
U=rng.uniform
pick=rng.choice

def materials():
    M.clear()
    def paint(n,h,r=.58,m=0,g=0,d=.001,t=(1,1,1),w=None,v=.45,e=None):
        M[n]=s._mat(P+('EMIT_' if e else '')+n,h,r,m,g,d,t,w,var=v,emit=e)
    M['lime']=s.plaster(P)
    paint('ivory','DFD3AB',.63,0,3,.001,(2,1,.8),'A09579')
    paint('jade','78958C',.69,0,3,.002,(2,1,.9),'5A665A')
    paint('clay','946858',.76,0,5,.002,w='5C4F45')
    paint('damp','535956',.45,0,4,.003,(2,1,.5),'36342B',.8)
    paint('stone','696860',.35,0,5,.0024,w='473E36')
    paint('dark','282729',.58)
    paint('tin',s.SLATE,.34,.58,6,.001,(2,1,.5),'86533A')
    paint('iron','302E2C',.39,.62,11,.001,w='72503A')
    paint('steel','9C9D94',.32,.66,14,.0006,w='5A4935')
    paint('brass','C19A56',.34,.64,20,.0006,w='654F35')
    for n,h in [('tea',s.TEA),('lacquer','512D20'),('fir','AE7C4D'),('elm','4E3931'),('bottle',s.BOTTLE),('marine','314952'),('umber','362926')]:
        paint(n,h,.44,0,6,.0011,(2,2,.25),'836451',.63)
    paint('reed','BF975C',.58,0,6,.001,(.3,2,3),'746040')
    paint('seal',s.SEAL,.46,0,13,.0004,w='7E4430')
    paint('milk',s.RICE,.3)
    paint('ink',s.INK,.28)
    paint('replacement','202B28',.27,.26,5,.0007,(2,1,.43))
    paint('pane','283639',.16,.34,4,.0006,(2,1,.4))
    paint('warm','F2BA77',.3,e=(WARM,1.28))
    paint('cool','B4D5D8',.32,e=(COOL,.69))
    paint('smoke','4C655E',.37,e=((.53,.79,.75),.151))
    paint('filament','FFBD78',.27,e=(WARM,16))
    paint('tube','DBEFEF',.22,e=(COOL,8))

class Batch:
    """Static mesh builder with per-face material and smoothing.

    box receives a centre and full dimensions. For rod the endpoints are
    absolute. turn revolves a sequence of (radius, height) around local Z.
    done() links the mesh and returns a pivot for any subsequent animation.
    """
    def __init__(self,n):
        self.name=P+n
        self.v=[]; self.f=[]; self.mi=[]; self.mats={}; self.smooth=[]
    def faces(self,v,f,m,smooth=False):
        k=len(self.v)
        self.v.extend(v)
        self.f.extend(tuple(j+k for j in face) for face in f)
        self.mi.extend([self.mats.setdefault(m,len(self.mats))]*len(f))
        self.smooth.extend([smooth]*len(f))
    def box(self,m,x,y,z,w,d,h,a=0):
        if a:
            mat=Euler(a if isinstance(a,tuple) else (0,0,a)).to_matrix()
            v=[mat@Vector(pt)+Vector((x,y,z)) for pt in s._cuboid(ZERO,(w,d,h))]
        else: v=s._cuboid((x,y,z),(w,d,h))
        self.faces(v,s._FACES,m)
    def rod(self,m,p,q,r,n=8,rt=None):
        v=Vector(p); end=Vector(q); t=(end-v).normalized()
        a=t.orthogonal().normalized(); b=t.cross(a)
        ring=[a*cos(tau*i/n)+b*sin(tau*i/n) for i in range(n)]
        other=r if rt is None else rt
        f=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
        self.faces([v+u*r for u in ring]+[end+u*other for u in ring],f+[tuple(reversed(range(n))),tuple(range(n,2*n))],m)
    def wire(self,m,pts,r,n=5):
        pts=list(map(Vector,pts))
        v=[];f=[];a=None
        for i,p in enumerate(pts):
            t=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            a=(t.orthogonal() if a is None else a-a.dot(t)*t).normalized()
            b=t.cross(a)
            v.extend(p+r*(a*cos(tau*j/n)+b*sin(tau*j/n)) for j in range(n))
            if i:
                for j in range(n):
                    u=(i-1)*n+j; l=(i-1)*n+(j+1)%n
                    f.append((u,l,l+n,u+n))
        self.faces(v,f,m,True)
    def turn(self,m,x,y,z,profile,n=12):
        v=[];f=[]
        for k,(r,h) in enumerate(profile):
            v.extend((x+r*cos(tau*i/n),y+r*sin(tau*i/n),z+h) for i in range(n))
            if k:
                for j in range(n):
                    u=(k-1)*n+j; l=(k-1)*n+(j+1)%n
                    f.append((u,l,l+n,u+n))
        self.faces(v,f,m,True)
    def done(self,bev=0,pos=ZERO):
        if not self.f:return
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for m in self.mats:me.materials.append(M[m])
        me.polygons.foreach_set('material_index',self.mi)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        ob=s._obj(self.name,me,pos,ZERO,None,C)
        if bev:
            b=ob.modifiers.new(P+'worn arris','BEVEL')
            b.segments=1;b.width=bev;b.harden_normals=True
            b.use_clamp_overlap=False
        return ob

def survey(i):
    a,b=EDGES[i:i+2]
    return a,b,(a+b)*.5,b-a,FRONTS[i],HEIGHTS[i]

def shell(i):
    a,b,x,w,y,h=survey(i)
    m=('jade','clay','lime','ivory','jade','lime','clay')[i]
    B=Batch('house_%d'%i)
    B.box(m,x,(y-13.85)/2,(h+3.09)/2,w-.005,y+13.85,h-3.09)
    B.box('stone',x,(Y-13.8)/2-.17,.09,w-.004,Y+13.46,.18)
    B.box(m,x,-13.62,1.66,w,.27,3.15)
    B.box(m,a+.09,(Y-13.7)/2,1.67,.18,Y+13.7,3.15)
    if i==6:B.box(m,b-.09,-10.71,1.65,.18,5.99,3.12)
    B.box(m,x,y,2.99,w-.009,.28,.43)
    B.box('damp',x,y+.07,3.28,w-.004,.43,.116)
    B.box(m,x,y+.15,3.38,w-.009,.47,.11)
    B.box('stone',x,y+.12,h-.09,w-.015,.52,.17)
    B.box('damp',x,y+.11,h-.33,w-.018,.22,.163)
    # internal vestibule and turn into rear rooms
    if i==0:
        B.box('elm',x-.388,y-1.95,1.411,w-.96,.085,2.468)
    else:
        B.box(m,x+.46,y-2.68,1.65,w-.97,.15,3.0)
        B.box('bottle' if i%2 else 'marine',x+.46,y-2.59,.59,w-.98,.033,.84)
    B.done(.009)
    B=Batch('lights_at_back_%d'%i)
    # glazed fanlight and upper flats
    for j in range(3+(i%2)):
        wid=(w-.74)/(3+i%2)
        xx=a+.37+wid*(j+.5)
        B.box('elm',xx,y+.013,4.84,wid,.12,1.88)
        for k in range(2):
            pane='replacement' if (j==1 and i<5 and k==i%2) else ('smoke','cool','pane','warm')[i%4]
            B.box(pane,xx,y+.077,4.43+.84*k,wid-.073,.018,.789)
        B.box('tea',xx,y+.107,4.76,.031,.052,1.62)
    B.box('lime',x,y+.09,3.84,w-.48,.39,.14)
    B.box('elm',x,y+.088,5.83,w-.54,.27,.123)
    for z in (2.29,2.785):B.box('elm',x,y+.11,z,w-.07,.131,.103)
    for k in range(int(w/.135)):
        B.box('umber',a+.1+k*.135,y+.133,2.55,.023,.042,.46)
    B.box('pane',x,y+.063,2.55,w-.22,.033,.444)
    if i in (2,3,4):
        back='warm' if i==3 else ('cool' if i==2 else 'smoke')
        xx=x+.10
        B.box('elm',xx,y-2.56,1.495,1.51,.087,2.61)
        for j in range(4):
            for k in range(3):
                light=(back+'_ribbed' if i in (2,3) and j==(1 if i==3 else 3) and k!=2 else back)
                B.box(light,xx+(j-1.5)*.356,y-2.499,.73+.755*k,.334,.03,.721)
    B.done()

def pillars():
    B=Batch('arcade_piers')
    for j,x in enumerate([*EDGES,9.86]):
        x=max(-11.83,min(11.83,x))
        y=Y-.20
        B.box('lime' if j%3!=1 else 'jade',x,y,1.72,.286,.65,3.33)
        for z,w,d,h,m in ((.24,.334,.73,.48,'damp'),(.523,.317,.716,.09,'stone'),(2.942,.31,.688,.081,'stone'),(3.11,.365,.718,.24,'lime'),(3.25,.393,.744,.088,'damp')):
            if abs(x)>11.8:w=.32
            B.box(m,x,y,z,w,d,h)
    B.done(.01)

def practicals():
    for i in (2,3):
        warm=i==3
        name=P+'LAMP_'+('grocer' if warm else 'repair')
        d=bpy.data.lights.new(name,'AREA')
        d.energy=WATTS[i-2];d.color=WARM if warm else COOL
        d.shape='DISK' if warm else 'RECTANGLE'
        d.size=.51 if warm else 1.11
        if not warm:d.size_y=.28
        o=s._obj(name,d,(-1.08 if warm else -3.69,FRONTS[i]-1.13,1.969 if warm else 2.028),ZERO,None,C)
        o.rotation_euler=Vector((.03,.62,-1)).to_track_quat('-Z','Y').to_euler()
        if warm:grocer=o
    B=Batch('shade_and_strip')
    for i in BAYS:
        a,b,x,w,y,h=survey(i)
        x+=(-.145 if i==3 else .035)
        y-=1.13
        if i==3:
            # Conserve intensity. Cord pivots in a shallow arc with the fixture
            # and its light together, so the stocked shelves cast moving shadows.
            top=Vector((x,y,3.097))
            D=Batch('grocer_pendant')
            D.rod('dark',(0,0,-.796),(0,0,.006),.007)
            D.turn('bottle',0,0,-.932,[(.205,0),(.201,.016),(.079,.09),(.055,.112),(.05,.16),(.001,.16)],24)
            D.turn('ivory',0,0,-.936,[(.054,.059),(.189,0),(.207,.002),(.204,.011)],24)
            D.turn('brass',0,0,-.784,[(.059,0),(.059,.014),(.032,.025),(.028,.071),(.004,.071)],18)
            D.turn('filament',0,0,-1.035,[(.001,0),(.034,.009),(.051,.028),(.056,.054),(.051,.079),(.03,.113)],20)
            ob=D.done(pos=top)
            grocer.parent=ob;grocer.location-=top
            for t in range(-4,131,5):
                rad=(t-8)*tau/49
                ob.rotation_euler.y=.048*sin(rad)+.013*cos(1.28*rad)
                ob.rotation_euler.x=.013*cos(rad-.7)
                ob.keyframe_insert('rotation_euler',frame=t)
            ob.animation_data.action.name=P+'grocer_light_swing'
        elif i==2:
            B.box('tin',x,y,2.23,1.33,.19,.083)
            B.rod('tube',(x-.61,y,2.15),(x+.61,y,2.15),.029,12)
            for dx in (-.61,.61):
                B.box('milk',x+dx,y,2.178,.056,.10,.105)
                B.rod('dark',(x+dx,y,2.23),(x+dx,y,3.1),.01)
        else:
            B.rod('dark',(x,y,2.19),(x,y,3.1),.008)
            B.turn('bottle',x,y,2.165,[(.205,0),(.201,.016),(.079,.09),(.055,.112),(.05,.16),(.001,.16)],20)
            B.turn('milk',x,y,2.062,[(.001,0),(.041,.011),(.055,.052),(.052,.085),(.026,.123)],16)
    B.done()


# Cloth keys are sampled once into Blender's absolute shape-key splines.
# The same surface parametrisation gives all patches and hems their motion.

def cotton():
    M['runoff']=s._mat(P+'rainwater','A5B3B8',.087,.46,coat=.89)
    for n,c in COTTON.items():
        m=M[n]=s._mat(P+n,c,.74,grain=7,depth=.001,stretch=(1.6,1,.85),wear='#665947',var=.68)
        nt=m.node_tree
        bs=nt.nodes.get('Principled BSDF')
        if n in ('canvas','tar','faded','buff'):
            bs.inputs['Coat Weight'].default_value=.28
            bs.inputs['Coat Roughness'].default_value=.235
        mix=nt.nodes.new('ShaderNodeMixShader')
        tr=nt.nodes.new('ShaderNodeBsdfTranslucent')
        tr.inputs[0].default_value=(*s.linear(c),1)
        bs.inputs['Sheen Weight'].default_value=.16
        mix.inputs[0].default_value=.24
        nt.links.new(bs.outputs[0],mix.inputs[1]);nt.links.new(tr.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
        mix.location=(460,-40);tr.location=(60,-420)
        soaked_canvas(m)
        nt.nodes.get('Material Output').location=(750,0)

def skin(name,nx,ny,fn,shade,move=True):
    b=Batch(name)
    # Carry a double-turned hem and unravelled tufts with the deforming grid.
    selvedge=name.startswith(('drying_', 'wet_valance_', 'caught_sack'))
    tufts=([2,4,5,9,10,11,27,28,31,37,38,39,40] if name=='drying_0' else
           [14,15,18,54,55,69,73,74,75,76,78,79,80,82,92] if name.startswith('wet_valance_') else [])
    # Heavy hand sewing around the two mismatched patches.
    repairs=[]
    if name in ('wet_valance_3','wet_valance_4'):
        middle=name.endswith('_3')
        for k in range(1,9):
            j=59+k//6 if middle else 14-k//5
            for u in (j,j+(10 if middle else 11)):
                repairs.append((u,k,u,k+1))
        for j in range(60,70) if middle else range(13,24):
            repairs.append((j,9,j+1,9))
    def verts(t):
        v=[fn(j/nx,k/ny,t) for k in range(ny+1) for j in range(nx+1)]
        if selvedge:
            last=v[-nx-1:]
            for dy,dz in ((-.004,-.004),(-.009,.001),(-.008,.014)):
                v.extend((x,y+dy,z+dz) for x,y,z in last)
            for j in tufts:
                x,y,z=last[j]
                length=.011+.027*(.5+.5*cos(2.731*j))
                for q in range(4):
                    e=q/3
                    dx=.017*sin(t*.143+j-e)*e
                    dy=.013*sin(t*.107+j*.54)*e
                    for sign in (-1,1):
                        v.append((x+dx+sign*.0026*(1-.69*e),y+dy,z-length*e))
        for j,k,l,m in repairs:
            p=Vector(v[k*(nx+1)+j]);q=Vector(v[m*(nx+1)+l])
            thread=Vector((0,.0029,0))
            side=Vector((.0035,0,0) if k!=m else (0,0,.0035))
            for f in (.11,.74):
                c=p.lerp(q,f)+thread
                v.extend([c-side,c+thread,c+side])
        return v
    b.v=verts(-7)
    for k in range(ny):
        for j in range(nx):
            l=k*(nx+1)+j
            b.f.append((l,l+1,l+nx+2,l+nx+1))
            b.mi.append(b.mats.setdefault(shade(j,k),len(b.mats)))
            b.smooth.append(True)
    if selvedge:
        for k in range(ny,ny+3):
            for j in range(nx):
                l=k*(nx+1)+j
                b.f.append((l,l+1,l+nx+2,l+nx+1))
                b.mi.append(b.mats[shade(j,ny-1)])
                b.smooth.append(True)
        for k,j in enumerate(tufts):
            for q in range(3):
                l=(ny+4)*(nx+1)+8*k+2*q
                b.f.append((l,l+1,l+3,l+2))
                b.mi.append(b.mats.setdefault('buff' if j%3 else 'stripe',len(b.mats)))
                b.smooth.append(True)
    for j in range(len(repairs)):
        u=len(b.v)-6*(j+1)
        b.f.extend([(u,u+1,u+4,u+3),(u+1,u+2,u+5,u+4)])
        b.mi.extend([b.mats.setdefault('buff' if j%4 else 'stripe',len(b.mats))]*2)
        b.smooth.extend([True,True])
    ob=b.done()
    if move:
        stain_hems(ob,name,nx,ny)
        basis=ob.shape_key_add(name='Basis',from_mix=False)
        keys=ob.data.shape_keys;keys.name=P+name+'_motion'; keys.use_relative=False
        basis.interpolation='KEY_CATMULL_ROM'
        for t in range(1,131,8):
            key=ob.shape_key_add(name='draught_%03d'%t,from_mix=False)
            key.interpolation='KEY_CATMULL_ROM'
            key.data.foreach_set('co',[v for p in verts(t) for v in p])
        for t,val in [(-7,0),(129,key.frame)]:
            keys.eval_time=val; keys.keyframe_insert('eval_time',frame=t)
        act=keys.animation_data.action;act.name=P+name+'_gust'
        for pt in act.fcurves[0].keyframe_points:pt.interpolation='LINEAR'
    return ob

def sway(ob,axis,amp,delay,bias=0):
    for t in range(-5,134,8):
        phase=(t-delay)*tau/60
        ob.rotation_euler[axis]=bias+amp*(.66*sin(phase)+.32*sin(phase*1.77+.4)+.14*cos(phase*2.1))
        ob.keyframe_insert('rotation_euler',index=axis,frame=t)
    ob.animation_data.action.name=ob.name+'_swing'

def awning(i):
    a,b,x,w,y,h=survey(i)
    w-=.149
    mat={1:'tin',2:'tin',3:'canvas',4:'tar',5:'buff'}[i]
    metal=mat=='tin'
    z={1:2.64,2:2.493,3:2.641,4:2.46,5:2.58}[i]
    lip=Y+(.85,1.12,.946,1.01,.82)[i-1]
    B=Batch('awning_arms_%d'%i)
    for xx in (x-w/2+.023,x+w/2-.026):
        B.rod('iron',(xx,y,2.981),(xx,lip,z),.028)
        B.rod('iron',(xx,Y,1.984),(xx,lip-.092,z+.014),.019)
        B.box('iron',xx,Y+.128,2.061,.087,.029,.204)
        B.rod('iron',(xx,Y+.1,3.39),(xx,lip,z),.009)
    def sag(u):
        return (.08 if i==3 else .048 if i==4 else 0)*sin(pi*u)**2
    if i in (3,4):
        B.wire('tin',[(x+w*(j/22-.5),lip,z-sag(j/22)) for j in range(23)],.027,8)
    else:B.rod('tin',(x-w*.506,lip,z),(x+w*.506,lip,z),.027,10)
    for j in range(10):
        u=(j+.417+(.202*sin(2.731*j+i) if not metal else 0))/10
        xx=x+(u-.5)*w
        if metal:
            B.rod('iron',(xx,lip-.04,z),(xx,lip-.04,z+.061),.012,6)
        else:
            if (i,j) in ((3,6),(4,1)):continue
            zz=z-sag(u)
            B.wire('stripe' if j%3 else 'reed',[(xx+(.038+.01*cos(j))*k/17,lip+.039*sin(k*tau/8),
                   zz+.039*cos(k*tau/8)) for k in range(26 if j%4==1 else 18)],.0075,5)
            if j in (0,3,8):
                B.wire('reed' if j!=8 else 'indigo',[(xx,lip+.046,zz),(xx+.028,lip+.05,zz-.022),
                        (xx+.052-.07*cos(i+j),lip+.051,zz-.114-.054*sin(i+2*j))],.008,4)
    B.done()
    def slope(u,v,t):
        s0=(u-.5)*w
        fold=.025*sin(8*tau*u+.28*sin(11*v))+.01*sin(17*tau*u+v)
        pulse=sin(t*.107-u*6+v*3.78+i)+.45*cos(11*u-v*5-t*.183)
        lift=sin(pi*v)*(-.108+.048*pulse+fold)*sin(pi*u)**.36
        if metal:lift=.021*cos(28*tau*u)+.014*sin(2*tau*u)*v
        return x+s0,y+(lip-y)*v,3.013+(z+.026-3.013)*v+lift-sag(u)*v**1.9
    def color(j,k):
        if i==3 and (12<=j<21 and 6<=k<11):return 'salvage'
        if i==4 and (16<=j<26 and 7<=k<=10):return 'offcut'
        if metal:return 'tin' if j//4 not in (1,14,22) else 'iron'
        return mat if j%16 else 'stripe'
    skin('shade_%d'%i,112 if metal else 64,3 if metal else 12,slope,color,not metal)
    if metal:
        B=Batch('zinc_edging_%d'%i)
        B.box('tin',x,lip+.028,z-.037,w,.021,.102)
        B.rod('iron',(x-w/2,lip+.04,z-.087),(x+w/2,lip+.04,z-.087),.013)
        B.done()
        return
    length=.343 if i==3 else .346
    def valance(u,v,t):
        p=t*.082+i*1.38+.54*sin(.047*t)
        breeze=sin(p-7*u-1.9*v)+.39*sin(14*u-p*1.46+v*3)
        curl=(.041*sin(48*u+v*1.93)+.018*sin(86*u-v*2.3))*(.2+v*.98)
        # A gust travels along the loosely sewn lower hem.
        gust=exp(-((t-39-23*u-4*(i-3))/11)**2)+.76*exp(-((t-93-28*u)/14)**2)
        dy=(.063+.089*breeze+.069*gust)*v**1.4+curl
        wave=.5+.5*cos(tau*8*u+.377*sin(13*u)+.17*sin(36*u))
        scallop=.062*(1+.31*cos(24*u+.41))*wave**1.8 if i==3 else .027*cos(14*u+.8)
        tear=max(0,1-abs(96*u-78)/1.63) if i==3 else 0.
        scallop+=.103*tear*v**3+.011*sin(36*u+i)
        drop=(length-scallop+.035*sin(pi*u))*(v-.51*(dy/length)**2)
        flutter=(.033*cos(12*u-p*1.3+v*3)+.061*gust)*v*v
        return x+(u-.5)*w+v**2*(.033+.049*breeze+.047*gust),lip+.023+dy,z+.019-drop+flutter-sag(u)
    def stripes(j,k):
        if i==3 and 59<=j-k//6<=68 and 1<=k<9:
            return 'offcut' if j in (59,68) or k==8 else 'salvage'
        if i==4 and 14<=j+k//5<=24 and k<9:
            return 'indigo' if j==14 or k==8 else 'offcut'
        if i==3 and j in (76,77,79) and k>8:return 'indigo'
        if k==10 or (i==3 and k==8):return 'flax' if i==3 else 'stripe'
        if j%12==0:return 'faded' if i==3 else 'tar'
        return mat
    hem=skin('wet_valance_%d'%i,96,12,valance,stripes)
    shed_water(i,hem)

def blind(i,x,y,z,w,h):
    B=Batch('split_cane_%d'%i)
    B.rod('elm',(-w/2-.044,0,0),(w/2+.044,0,0),.043)
    n=int(h/.025)
    tilt=(-.109,.044,-.013)[i]
    for k in range(n):
        v=(k+.5)/n
        m=pick(['fir','reed','reed','stripe'])
        width=w+U(-.012,.012)
        missing=(.133 if k in (17+i,18+i) and i!=1 else 0.)
        B.box(m,missing*.5,.025*sin(pi*v),-v*h,width-missing,.012,
              h/n*(.716+.121*sin(k*6.928)),(.214,tilt*v+.004*cos(k*4.9),0))
    B.rod('tea',(-w/2,0,-h+tilt*w/2),(w/2,0,-h-tilt*w/2),.036,10)
    for xx in (-w*.38,-w*.175,w*.198,w*.387):
        B.wire('umber',[(xx,.01+.025*sin(pi*v/9),-(h+tilt*xx)*v/9) for v in range(10)],.006)
    B.wire('reed',[(w*.39,0,0),(w*.42,.04,-h-.072),(w*.32,.04,-h-.28),(w*.27,.04,-h-.26),(w*.30,.055,-h+.045)],.005)
    for u in (-.326,.256):
        px=w*u
        B.wire('reed',[(px,.019,-h-tilt*px-.022),(px+.025,.041,-h-tilt*px+.011),
                         (px+.025,.012,-h*.814),(px+.002,.022,-h*.806),
                         (px-.014,.036,-h-tilt*px+.019),(px,.019,-h-tilt*px-.022)],.007)
    ob=B.done(pos=(x,y,z))
    if i==0:
        for t,a in [(-5,.116),(7,.217),(20,.085),(35,.155),(48,.376),(58,.494),
                    (72,.195),(82,.068),(92,.201),(102,.149),(119,.423),(127,.373)]:
            ob.rotation_euler.x=a*1.134
            ob.keyframe_insert('rotation_euler',index=0,frame=t)
        ob.animation_data.action.name=P+'blind_draught'
    else:sway(ob,0,.139,i*27,.132)
    B=Batch('blind_cord_%d'%i)
    for xx in (-w/2,w/2):
        B.rod('iron',(x+xx,y,z),(x+xx,y,2.857),.009)
    B.done()

def cloth(i,x,y,z,w,h,m):
    B=Batch('cloth_pegs_%d'%i)
    if i==0:
        B.rod('fir',(x-w*.72,y,z),(x+w*.72,y,z),.015)
        for xx in (x-.225,x+.225):B.rod('dark',(xx,y,z),(xx,y,2.811),.007)
    for xx in (-w*.42,w*.42):B.box('fir',x+xx,y+.028,z+.006,.018,.035,.091,U(-.28,.28))
    B.done()
    def bend(u,v,t):
        p=t*.079+i*2.33+2.21-2.7*v+u*1.4+.49*sin(.043*t)
        amp=sin(p)+.48*cos(2.61*p-.812*u)
        pleat=sin(tau*(3*u+v*.13)+.39*sin(17*u+v*6+t*.059))+.43*cos(tau*(5*u-.34*v))
        dx=h*v**1.77*(.086+.095*amp)+(.039*sin(.139*t-4*v)*v*v if i==0 else 0)
        dy=v**1.66*(.077+.137*sin(p+.79)+.055*cos(3*p+u*1.12))
        ruffle=(.036*cos(u*17+p*1.7)+.09*exp(-((t-73-16*u)/10)**2)) if i==0 else 0
        rise=(dx*dx+dy*dy)/h+(.023*sin(p+6*u)+ruffle)*v**2
        return (x+dx+(u-.5)*w*(1-.144*v)+.024*v*sin(5*v+u*9+p),
                y+dy+pleat*.042*(.38+.72*v),z-v*h+rise-.044*sin(pi*u))
    if i==0:
        # Woven stripes, a darn and two subtly different selvedges.
        def plaid(j,k):
            if k in (49,53) or j in (1,39):return 'sunbleached'
            if k in (45,46,55) or j in (4,37):return 'weft'
            if k in (47,51,56):return 'warp'
            if k in (14,25,36):return 'madder'
            if j%9==3:return 'warp'
            if 31<=k<36 and 6<j<=13:return 'weft'
            if j%9 in (4,5):return 'madder'
            return m
        skin('drying_0',41,58,bend,plaid)
        return
    def hem(j,k):
        if k in (21,23) or j in (1,29):return 'flax' if m!='flax' else 'denim'
        if k==19:return 'madder'
        return m
    skin('drying_%d'%i,31,26,bend,hem)


# A paired stack of old folding doors, plus slats drawn across the dark house.
# Position in each opening expressed from the nearest jamb.

def shutter(i,direction,n,w,angle,mat):
    a,b,x,span,y,h=survey(i)
    x=(a+.211) if direction>0 else b-.173
    B=Batch('shutter_%d_%d'%(i,direction))
    D=Batch('hardware_%d_%d'%(i,direction))
    y+=.037
    for j in range(n):
        ang=((-1)**(j+1))*angle*direction+U(-.028,.028)
        dx=direction*w*cos(ang);dy=direction*w*sin(ang)
        xx=x+dx/2; yy=y+dy/2
        def board(m,u,v,z,width,deep,high):
            B.box(m,xx+u*cos(ang)-v*sin(ang),yy+u*sin(ang)+v*cos(ang),z,width,deep,high,ang)
        if i==4 and direction==1 and j==1:
            # Lost panel. A cleat and a short length of battens are all that is left.
            board('iron',0,0,2.103,w,.025,.062)
            board('elm',0,0,.34,w,.044,.079)
            x+=dx;y+=dy
            continue
        timber=mat if j!=n-3 else ('marine' if i==4 else 'elm')
        vent=i==4 and direction==1 and j<6
        if vent:
            # Full stiles, separate panels, and genuine slivers of room
            # behind the eleven leaves of each ventilated shutter.
            board(timber,0,0,.658,w-.007,.032,.934)
            board(timber,0,0,2.119,w-.007,.032,.196)
            for side in (-1,1):board(timber,side*(w/2-.024),0,1.573,.042,.032,.896)
            def scar(m,u,v,z,width,deep,high):
                D.box(m,xx+u*cos(ang)-v*sin(ang),yy+u*sin(ang)+v*cos(ang),z,width,deep,high,ang)
            shutter_wear(j,w,scar)
        else:board(timber,0,0,1.204,w-.007,.032,2.026)
        if angle<1:
            for u in [-.5*w+.025,.5*w-.025]:board(timber,u,.03,1.212,.039,.034,2.025)
            for z in (.28,1.033,2.118):board(timber,0,.03,z,w-.07,.033,.098)
            for k in range(11):
                if vent:
                    m='Grey_oak' if (j,k) in ((0,5),(2,6),(2,7)) else ('marine' if (k+3*j)%8==1 else timber)
                    pitch=.43+.144*cos(k+j*7.32)
                    if (j,k)==(3,1):pitch=-.225
                    B.box(m,xx-.024*sin(ang),yy+.024*cos(ang),1.173+k*.083+.002*sin(4*k),
                          w-.083,.021,.066,(pitch,.011*sin(5*j+k),ang))
                else:board(timber,0,.024,1.173+k*.083,w-.083,.027,.057)
            for k in range(3):
                board(timber,(k-1)*w*.205,.016,.656,w*.2-.005,.012,.607)
        else:
            for z in (.365,1.14,2.03):board('iron',0,.021,z,w-.025,.014,.052)
        for z in (.366,1.125,2.038):
            D.rod('brass' if j%3==0 else 'iron',(x,y,z-.052),(x,y,z+.052),.015)
        x+=dx;y+=dy
    D.rod('iron',(x,y+.026,.974),(x,y+.026,1.23),.017)
    for z in (.976,1.22):
        D.box('steel',x,y+.015,z,.062,.042,.039)
    B.done(.0026 if i in (2,3,4) else 0);D.done()

# x,y,top,width,depth,wood,front

def counter(i,x,y,z,w,d,m,closed):
    B=Batch('bench_%d'%i)
    r=y+d*.5
    top='fir' if i!=1 else 'jade'
    B.box(m,x,y,z-.063,w-.024,d-.024,.107)
    for k in range(3):
        B.box(top,x,y+(k-1)*d/3,z-.018,w,d/3-.003,.036)
    B.box('brass' if closed else 'steel',x,r+.004,z-.032,w,.009,.021)
    for xx in [x-w/2+.065,x+w/2-.065]:
        for yy in [y-d/2+.065,r-.065]:
            B.box(m,xx,yy,(z+.104)/2,.074,.074,z-.23)
            B.box('iron',xx,yy,.236,.08,.08,.11)
        if closed:B.box(m,xx,y,z/2,.043,d-.132,z-.425)
    B.box(m,x,y,.333,w-.092,d-.1,.052)
    n=int(w/.36)+1
    for k in range(n):
        dx=(k-(n-1)/2)*(w-.195)/n
        hp=U(0,.064)
        B.box('tea' if closed else m,x+dx,r-.081+hp,z-.176,(w-.195)/n-.007,.106,.143)
        B.box('brass',x+dx,r-.022+hp,z-.16,.074,.02,.031)
        if closed:
            B.box(m,x+dx,r-.091,(z+.073)/2,(w-.195)/n-.005,.045,z-.613)
    B.done(.0027)

# Carefully spaced so the eye can pass in the aisle, next to the scales.
# x,y (centre of plank), width, depth, top levels, joinery

def shelves(i,x,y,w,d,levels,m):
    B=Batch('merchandise_shelves_%d'%i)
    for xx in (x-w*.5,x+w*.5):
        B.box(m,xx,y,(levels[0]+levels[-1])*.5,.032,d+.018,levels[-1]-levels[0]+.064)
        foot=(.986,1.03,.18,.18,.18)[i]
        for yy in (y-.43*d,y+.43*d):
            B.box(m,xx,yy,(levels[0]+foot)*.5,.042,.039,levels[0]-foot+.001)
    for z in levels:
        B.box(m,x,y,z-.018,w,d,.036)
        B.box('brass' if i in (0,3) else 'tin',x,y+.5*d,z-.018,w-.015,.016,.011)
    B.done(.0024)

def shopglass():
    m=M['glass']=s._mat(P+'bubbled_glass','#A9BBBB',.16,.19,4,.0018,(2.3,1,.55),var=.76)
    nt=m.node_tree
    mix=nt.nodes.new('ShaderNodeMixShader')
    tr=nt.nodes.new('ShaderNodeBsdfTransparent')
    mix.inputs[0].default_value=.17
    nt.links.new(tr.outputs[0],mix.inputs[1])
    nt.links.new(nt.nodes.get('Principled BSDF').outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    B=Batch('shop_glass')
    D=Batch('glass_stops')
    for idx,(x,y,z,w,h,n,k) in enumerate([
        (-.186,-8.254,1.517,.926,1.05,2,3),
        (-2.769,-9.164,1.28,.489,1.14,2,3)]):
        for j in range(n):
            for row in range(k):
                B.box('glass',x+((j+.5)/n-.5)*w,y,z+((row+.5)/k-.5)*h,w/n-.015,.005,h/k-.027)
        for j in range(n+1):D.box('elm',x+(j/n-.5)*w,y+.002,z,.021,.043,h+.041)
        for j in range(k+1):D.box('tea',x,y,z+(j/k-.5)*h,w,.044,.029)
        for a in (-1,1):D.box('brass',x+.049*a,y+.032,z,.018,.026,.106)
    B.done();D.done(.002)

def enamel():
    for n,h in [('brown','381F16'),('kelp','1C4433'),('soy','211C16'),('porter','552414')]:
        M[n]=s._mat(P+n,h,.182,.078,5,.0004,coat=.45)
    for n,h in [('paper','CEB58D'),('yellow','D7A137'),('label','A75835'),
                ('sage','76937F'),('fadedblue','577686'),('flour','CCB99C')]:
        M[n]=s._mat(P+n,h,.57,grain=16,depth=.00052,var=.56)

def bottle(B,x,y,z,h,r,col,kind):
    f=[.67,.52,.72,.57,.63,.74,.46,.55][kind]
    ratio=[.36,.294,.48,.282,.375,.273,.433,.322][kind]
    B.turn(col,x,y,z,[(r*.85,0),(r,.024*h),(r,h*f),(r*.932,h*(f+.054)),
        (r*ratio,h*(f+.152)),(r*ratio,h*.936),(r*(ratio+.079),h*.944),(r*(ratio+.079),h*.983)],9)
    B.rod(pick(['seal','tin','brass','iron']),(x,y,z+.956*h),(x,y,z+h),r*(ratio+.08),9)
    if kind in (0,2,3,5,6):
        B.turn(pick(PAPERS),x,y,z,[(r+.0008,.14*h),(r+.0008,h*(f-.061))],9)
    if -.84<x<.32 and -8.76<y<-7.98:
        bottle_wrap(B,x,y,z,h,r,f,ratio)
    if kind==3:
        B.turn('paper',x,y,z,[(r*ratio+.001,.808*h),(r*ratio+.001,.909*h)],9)

def tin(B,x,y,z,h,r,box=False):
    color=pick(PAPERS)
    if box:
        a=U(-.32,.32)
        B.box(color,x,y,z+h/2,1.81*r,1.48*r,h,a)
        B.box(pick(['paper','lacquer','flax','bottle']),x,y,z+h*.78,1.82*r,1.49*r,.111*h,a)
        B.box('reed',x,y,z+h*.51,.018,1.52*r,h*1.02,a)
    else:
        B.rod(color,(x,y,z),(x,y,z+h),r,11)
        B.turn('steel',x,y,z,[(r+.004,0),(r+.004,.012),(r-.002,.014)],11)
        B.rod(pick(['steel','brass','seal']),(x,y,z+h-.019),(x,y,z+h+.002),r+.003,11)
        B.turn(pick(['ink','seal','label','bottle','paper']),x,y,z,[(r+.004,h*.25),(r+.004,h*.415)],11)

# b bottle, p parcel, t tin, - gap. Different loads on each shelf.

def stock():
    for i,(rack,rows) in enumerate(zip(RACKS,STOCK)):
        B=Batch('stores_%d'%i)
        x,y,w,d,heights,m=rack
        for z,row in zip(heights,rows):
            s0=w/len(row)
            col=pick(GLAZES); variant=rng.randrange(8)
            for j,kind in enumerate(row):
                xx=x+(j+.5-len(row)*.5)*s0+U(-.061,.061)*s0
                yy=y+U(-.17,.16)*d
                if i==0:
                    yy+=.035*sin(11.36*j+z*28)
                    xx+=.012*cos(j*3+z*11)
                if kind=='b':
                    if U(0,1)<.36:variant=rng.randrange(8);col=pick(GLAZES)
                    h=U(.166,.298);r=min(.056,s0*.379)*U(.736,1.089)
                    if i==0 and j==1:h*=.78
                    if i==0 and j==5:r*=1.174
                    at=len(B.v)
                    bottle(B,xx,yy,z,h,r,col,variant)
                    if i==0 and j==6:
                        base=Vector((xx,yy,z))
                        rot=Euler((0,.127,0)).to_matrix()
                        B.v[at:]=[rot@(Vector(p)-base)+base+Vector((0,0,.109*r)) for p in B.v[at:]]
                if kind=='r':reel(B,xx,yy,z,U(.108,.22),s0*U(.35,.463),pick(['seal','steel','brass','tea']))
                if kind=='s':speaker(B,xx,yy,z,.119)
                if kind=='v':
                    for k in (-1,1):valve(B,xx+.04*k,yy+U(-.023,.02),z)
                if kind in ('p','t'):tin(B,xx,yy,z,U(.122,.249),s0*U(.31,.418),kind=='p')
        B.done()


def mottled_light():
    """A brighter region behind oiled/frosted panes, subdued edges and old putty."""
    for idx,name in ((3,'warm'),(2,'cool'),(4,'smoke')):
        nt=M[name].node_tree
        n=nt.nodes.new; link=nt.links.new
        p=nt.nodes.get('Principled BSDF')
        x=(-1.134 if idx==3 else -3.515 if idx==2 else 1.51)
        y=FRONTS[idx]-2.49 if idx!=4 else -9.97
        geo=n('ShaderNodeNewGeometry');geo.location=(-1330,440)
        d=n('ShaderNodeVectorMath');d.operation='DISTANCE';d.location=(-1030,490)
        link(geo.outputs['Position'],d.inputs[0]);d.inputs[1].default_value=(x,y,1.95)
        ramp=n('ShaderNodeValToRGB');ramp.location=(-735,515)
        link(d.outputs['Value'],ramp.inputs[0])
        e=ramp.color_ramp.elements
        # metres to [0,1] for the ramp
        div=n('ShaderNodeMath');div.operation='MULTIPLY';div.inputs[1].default_value=.513
        div.location=(-956,752)
        link(d.outputs['Value'],div.inputs[0]);link(div.outputs[0],ramp.inputs[0])
        col=(WARM if idx==3 else COOL) if idx!=4 else (.526,.646,.684)
        e[0].color=tuple(v*1.855 for v in col)+(1.,)
        e[1].color=tuple(v*.14 for v in col)+(1.,)
        e.new(.42).color=tuple(v*.778 for v in col)+(1.,)
        stretch=n('ShaderNodeVectorMath');stretch.operation='MULTIPLY';stretch.location=(-1120,50)
        stretch.inputs[1].default_value=(2.1,1,.43)
        link(geo.outputs['Position'],stretch.inputs[0])
        noise=n('ShaderNodeTexNoise');noise.location=(-876,18)
        noise.inputs['Scale'].default_value=3.72;noise.inputs['Detail'].default_value=4.6
        noise.inputs['Roughness'].default_value=.75
        link(stretch.outputs[0],noise.inputs[0])
        grain=n('ShaderNodeValToRGB');grain.location=(-608,37)
        link(noise.outputs[0],grain.inputs[0])
        q=grain.color_ramp.elements
        q[0].position=.279;q[0].color=(.19,.13,.095,1)
        q[1].position=.68;q[1].color=(1.24,1.18,1.17,1)
        q.new(.429).color=(.88,.81,.73,1)
        mix=n('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1;mix.location=(-261,315)
        link(ramp.outputs[0],mix.inputs[1]);link(grain.outputs[0],mix.inputs[2])
        link(mix.outputs[0],p.inputs['Emission Color'])

# Outer architecture and old electrical service. Always outside the clear aperture.

def upstairs():
    B=Batch('balustrade')
    for i in BALCONIES:
        a,b,x,w,y,h=survey(i)
        width=w-.34
        f=Y+.68
        B.box('stone',x,(y+f)*.5,3.837,width,f-y,.16)
        for at in (-1,1):
            dx=x+at*(width/2-.04)
            B.rod('iron',(dx,f,3.79),(dx,y,3.32),.033)
            B.rod('iron',(dx,f,3.83),(dx,f,4.924),.029)
            B.rod('elm',(dx,f,4.91),(dx,y,4.91),.023)
        for z in (4.026,4.617,4.886):
            B.box('iron',x,f,z,width,.039,.052)
        for j in range(1,int(width/.123)):
            dx=x-width/2+.122*j
            B.box('bottle' if i==4 else 'iron',dx,f,4.397,.023,.021,.986)
        B.rod('reed',(a+.167,Y+.56,4.89),(b-.167,Y+.56,4.89),.021)
    B.done()
    B=Batch('patched_parapets')
    for i in (1,2,4,5):
        a,b,x,w,y,h=survey(i)
        for j in range(int(w/.234)):
            if j==2+i:continue
            B.box(pick(['clay','damp','stone']),a+.123+.234*j,y+.316,h-.108+U(-.035,.014),
                  U(.204,.227),.16,U(.082,.16),U(-.035,.035))
    for i in (1,3,6):
        a,b,x,w,y,h=survey(i)
        B.box('stone',x-.28,y-.367,h+.143,w*.645,.257,.35)
        B.box('clay',x-.28,y-.374,h+.322,w*.697,.344,.092)
        for j in range(6):
            B.box('damp',x-.95+j*.236,y-.329,h+.446,.129,.359,U(.132,.252))
        B.rod('tin',(x-.367,y-1.43,h-.05),(x-.367,y-1.43,h+.937),.144)
    # last shop split into two transoms
    B.box('tea',9.86,FRONTS[-1]+.197,2.52,.091,.17,.568)
    B.done()

def pipes():
    for i,x in enumerate(PIPE_X):
        z=HEIGHTS[i]
        B=Batch('downpipe_%d'%i)
        y=Y+.211
        m='tin' if i in (1,3,5) else 'iron'
        B.wire(m,[(x,Y-.41,z-.25),(x,y-.07,z-.48),(x,y,z-.6),(x,y,3.46),
                  (x,y+.055,3.28),(x,y,3.04),(x,y,.346),(x,y+.048,.247),(x,y+.163,.205)],.055,9)
        B.rod('dark',(x,y+.15,.213),(x,y+.166,.204),.047)
        for j in range(4):
            zz=.63+j*1.812+U(-.094,.126)
            B.rod('iron',(x,y,zz),(x,y,zz+.089),.064,9)
            B.box('tin',x,y-.056,zz+.059,.174,.093,.039)
        if i==3:
            for j in range(7):
                zz=1.062+j*.027
                B.rod('dark' if j!=1 else 'flax',(x,y,zz),(x,y,zz+.032),.063+U(.001,.004),11)
            B.wire('dark',[(x,y+.045,1.149),(x+.074,y+.074,1.098),(x+.07,y+.101,.997)],.012)
        B.done()

def service():
    B=Batch('bare_wire')
    for j,(a,b,u,v,sag) in enumerate(SPANS):
        y=Y+(.041 if j in (9,10,11) else .266)+U(-.038,.039)
        pts=[]
        for k in range(17):
            t=k/16
            pts.append((a+t*(b-a),y+.046*sin(pi*t),u*(1-t)+v*t-4*t*(1-t)*sag))
        B.wire('dark',pts,.009 if j%3==0 else .006)
        if j in (3,9,10):
            for k in (3,4,5):
                B.rod('iron' if k!=4 else 'tin',pts[k],pts[k+1],.019)
            x,yy,z=pts[4]
            B.wire('iron',[(x+.049*cos(tau*t/18),yy+.026*t/18,z-.091+.099*sin(tau*t/18)) for t in range(20)],.009)
        for p in (pts[0],pts[-1]):B.rod('iron',p,(p[0],Y-.22,p[2]),.013)
    B.done()
    for i,x in enumerate(EDGES[1:-1]):
        z=(1.7,1.676,1.419,1.843,1.57,2.037)[i]
        y=Y+.18
        x+=(.064 if i in (2,5) else -.065)
        B=Batch('porcelain_fuses_%d'%i)
        B.box('elm',x,y-.03,z,.173,.071,.357)
        B.box('tin' if i!=2 else 'marine',x,y+.023,z,.154,.092,.296)
        B.box('iron',x,y+.077,z+.043,.111,.026,.083)
        B.box('pane',x,y+.094,z+.043,.087,.012,.056)
        B.box('steel',x,y+.049,z+.156,.184,.118,.029,(.146,0,0))
        for dx in (-.041,.041):
            B.rod('milk',(x+dx,y+.014,z+.14),(x+dx,y+.014,z+.214),.019)
            B.wire('dark',[(x+dx,y+.015,z+.209),(x+2*dx,y+.014,z+.371),
                    (x+1.31*dx,y,2.574),(x+dx,y+.041,3.206)],.009)
            B.rod('brass',(x+dx,y+.066,z-.087),(x+dx,y+.083,z-.087),.012)
        B.wire('dark',[(x,y+.015,z-.119),(x-.03,y+.03,z-.26),(x-.091,y+.011,z-.314),
                       (x-(.067 if i==2 else .152),y,z-.26),(x+(.012 if i==2 else -.149),y-.084,z+.091)],.007)
        B.done()
    # Rear task fitting in the third shop, glimpsed through the missing shutter.
    B=Batch('shaded_light')
    B.box('steel',1.495,-8.731,2.146,.75,.184,.078)
    B.rod('smoke',(1.17,-8.723,2.084),(1.81,-8.723,2.084),.024)
    for x in (1.202,1.796):
        B.rod('iron',(x,-8.731,2.162),(x,-8.731,3.16),.009)
    B.done()


# Furniture and goods on the flags. Put the heaviest groups under the jambs.
# x, y, base, outside width, depth, height, heading

def crate(i,x,y,z,w,d,h,a):
    m=['fir','tea','elm','tea','umber','bottle','fir','tea','elm'][i]
    B=Batch('citrus_crate_%d'%i)
    B.box('elm',0,0,.021,w-.015,d-.02,.03)
    for side in (-1,1):
        for edge in (-1,1):
            B.box('tea' if m!='elm' else 'umber',side*(w/2-.042),edge*(d/2-.042),.5*h,.049,.049,h)
        for k in range(3):
            zz=(k+.5)*h/3+U(-.002,.002)
            slat=pick([m,m,'warmwood' if i in (0,1,6) else 'Grey_oak','tea_board' if i in (0,1,6) else 'elm'])
            if not (i==1 and k==1 and side==1):
                B.box(slat,0,side*(d/2-.01),zz,w-.02,.018,.262*h,(0,U(-.008,.008),0))
                for dx in (-1,1):
                    xx=dx*(w*.5-.046)
                    B.rod('iron',(xx,side*(d/2-.005),zz),(xx,side*(d/2+.003),zz),.007,6)
            B.box(m,side*(w/2-.01),0,zz,.018,d-.026,h*.28)
    if i in (0,3,5):
        B.box('tea',0,d/2+.013,.5*h,w*.91,.023,.049,(0,.32,0))
    if i in (1,2,6,8):
        B.box('paper' if i!=8 else 'fadedblue',.093,d/2+.002,h*.775,.143,.008,.087,(0,.078,0))
        B.box(pick(['label','sage','ink']),.117,d/2+.007,h*.779,.04,.004,.057,(0,.071,0))
    ob=B.done(.0023 if i in (0,1,2,3,4,5) else 0,(x,y,z));ob.rotation_euler.z=a

# Ribbed baskets. Thin hand-bound rims and staves.

def wicker(i,x,y,z,r,h):
    B=Batch('split_bamboo_basket_%d'%i)
    fine=i<5 or i==10
    n=18 if fine else 12
    bottom=U(.62,.83)
    m=pick(['fir','reed','stripe']) if fine else 'tea'
    B.turn(m,x,y,z,[(bottom*r,0),(.91*r,h*.43),(r,.943*h),(.94*r,h*.97),(.87*r,h*.48),(.681*r,h*.13)],n)
    B.rod('umber',(x,y,z+h*.27),(x,y,z+h*.65),r*.761,n,r*.91)
    for k in range(n):
        a=k*tau/n
        B.wire('tea' if i!=6 else 'reed',[(x+f*r*cos(a),y+f*r*sin(a),z+g*h)
            for f,g in ((bottom,.008),(.911,.43),(.991,.935))],.006,4)
    for z1,r1 in ((.89,.994),(.991,1),(.16,bottom*.627+.342)):
        B.turn('reed' if fine else 'elm',x,y,z,
               [(r*r1-.014,z1*h-.014),(r*r1+.009,z1*h-.011),
                (r*r1+.008,z1*h+.004),(r*r1-.015,z1*h+.006)],n)
    if fine:
        # Each course passes alternately over and under the vertical cane.
        # Give the facing half a few broken and darker courses.
        rows=int(h/.019)
        for k in range(rows):
            v=[];faces=[]
            for j in range(4*n+1):
                a=tau*j/(4*n)
                for l in (0,1):
                    g=.031+.849*(k+.82*l)/rows+.008*sin(3*a+k*.584+i)
                    rr=r*(bottom+(min(.43,g)/.43)*(.91-bottom)+max(0,g-.43)*.171)
                    rr+=.002+.0063*cos(pi*k+a*n/2)+.001*cos(11*a+i)
                    v.append((x+rr*cos(a),y+rr*sin(a),z+h*g))
                if j and not (k==2+i and 17<j<22):
                    t=j*2
                    faces.append((t-2,t,t+1,t-1))
            fiber=('stripe','reed','stripe','fir','reed','stripe','stripe')[(k+3*i)%7]
            B.faces(v,faces,fiber,True)
        for side in (-1,1):
            ang=(.08,.741,-.281,.457,.94,.171)[i%6]
            def loop(j):
                dx=r*.251*cos(pi*j/12)
                dy=side*(r*.96+.031*sin(pi*j/12))
                return (x+dx*cos(ang)-dy*sin(ang),y+dy*cos(ang)+dx*sin(ang),
                        z+h*(.908+(.236+.133*cos(i))*sin(pi*j/12)))
            B.wire('tea',[loop(j) for j in range(13)],.012)
            B.wire('reed',[(p0+.006,p1+.002,p2) for p0,p1,p2 in map(loop,range(13))],.005,4)
    # The loops and weave follow the turn of the basket.
    heading=(.37,-.19,-.243,.35,-.29,.22,.16,-.243,.39,-.163,-.34)[i%11]
    swivel=Euler((0,0,heading)).to_matrix()
    centre=Vector((x,y,z))
    B.v=[centre+swivel@(Vector(p)-centre) for p in B.v]
    B.done()

def washbasin(i,x,y,z,r,h):
    B=Batch('basin_%d'%i)
    B.turn('milk' if i==0 else ('fadedblue' if i==2 else 'sage'),x,y,z,
           [(.66*r,0),(.71*r,.013),(.967*r,h-.025),(r,h-.008),
            (.923*r,h-.014),(.696*r,.023),(.012,.01)],20)
    B.turn('ink' if i!=1 else 'bottle',x,y,z,[(r-.024,h-.011),(r+.007,h-.018),
                                           (r+.01,h-.004),(r-.012,h+.004)],20)
    B.done()

def leaf_mats():
    for n,h in [('leaf','3E5C33'),('shoot','879740'),('wax','274F38'),
                ('bud','608145'),('dry','9A7B38'),('grass','496635')]:
        M[n]=s._mat(P+n,h,.40,grain=13,depth=.0006,stretch=(1,1,.4),var=.59,coat=.16)
        M[n].node_tree.nodes['Principled BSDF'].inputs['Sheen Weight'].default_value=.12

def planter(i,x,y,z,r,h,height):
    B=Batch('pot_%d'%i)
    m=('clay','jade','clay','damp','clay','jade','clay')[i%7]
    B.turn(m,x,y,z,[(r*.706,0),(.733*r,.023),(.907*r,.858*h),(r,.872*h),(r,.988*h),(.852*r,h),(.84*r,h*.731)],14)
    B.rod('umber',(x,y,z+.64*h),(x,y,z+h*.839),r*.874,14)
    if i==1:
        B.wire('dark',[(x-.046,y+r*.96,z+h),(x-.027,y+r,z+h-.028),
                       (x-.01,y+r*.914,z+h*.686),(x-.032,y+r*.821,z+h*.461)],.005)
    B.done()
    B=Batch('wet_leaves_%d'%i)
    n=(25 if i<6 else 11)
    for j in range(n):
        a=j*2.399+U(-.31,.31)
        start=Vector((cos(a)*r*.54,sin(a)*r*.54,-.179*h))
        length=height*U(.74,1.284)
        outward=U(.234,.797)
        if i==0 and (abs(cos(a))>.22 or sin(a)<-.35):outward*=.177
        if i==3 and (sin(a)<-.5 or cos(a)>.24):outward*=.32
        if i==4 and (cos(a)<-.15 or sin(a)<-.35):outward*=.53
        fall=U(.2,.896)*outward
        rad=Vector((cos(a),sin(a),0))
        side=Vector((-sin(a),cos(a),0))
        width=length*U(.045,.129) if i%3!=1 else length*.07
        # Older leaves curl and vary in hue along their centre veins.
        vein=[]
        v=[];f=[]
        for k in range(7):
            t=k/6
            c=start+length*(rad*(t**1.43*outward)+Vector((0,0,t*(1-outward*.42)-fall*t**3)))
            w=width*(.036+sin(pi*t)**.89)
            c+=side*(.037*sin(4*t+j)*t*t)
            if j%4==0:c.z-=length*.132*t**4
            vein.append(c+Vector((0,0,.0017)))
            for s0 in (-1,0,1):
                v.append(c+w*(side*s0+Vector((0,0,(.31+.29*sin(j+4*t))*abs(s0)+s0*.33*cos(j)))))
            if k>0:
                u=k*3
                f.extend([(u-3,u-2,u+1,u),(u-2,u-1,u+2,u+1)])
        B.faces(v,f,pick(['shoot','bud','wax','leaf','grass','leaf','wax'] if j%13 else ['dry','leaf']),True)
        if i<6 and j%3!=0:
            B.wire('bud' if j%4 else 'dry',vein[:-1],.0027,4)
    ob=B.done(pos=(x,y,z+h))
    sway(ob,1,.093,i*19,.026)
    sway(ob,0,.053,i*23,.017)


# The repair bench, a 12-inch table fan running down and a wireless with its back off.

def wire_ring(b,m,x,y,z,r,t,n=36,cross=5,tilt=0):
    b.wire(m,[(x+r*cos(k*tau/n),y+tilt*r*sin(k*tau/n),z+r*sin(k*tau/n)) for k in range(n+1)],t,cross)

def fan():
    x,y,z=FAN
    B=Batch('enamel_motor_plinth')
    B.turn('bottle',x,y,z,[(.135,0),(.144,.018),(.142,.032),(.101,.056),(.058,.076),(.04,.105),(.031,.363)],20)
    B.turn('steel',x,y,z,[(.142,.016),(.146,.018),(.146,.028),(.141,.029)],20)
    B.turn('bottle',x,y,z,[(.031,.255),(.044,.278),(.046,.456),(.035,.486)],12)
    B.rod('iron',(x-.065,y,z+.442),(x+.065,y,z+.442),.039,10)
    B.rod('brass',(x-.069,y,z+.442),(x+.069,y,z+.442),.026,10)
    for j in range(4):
        B.box('seal' if j==0 else 'ivory',x-.047+j*.03,y+.087,z+.057+.008*(j!=2),.024,.04,.018,(-.26,0,0))
    B.wire('dark',[(x-.059,y-.078,z+.026),(x-.203,y+.042,z+.012),(x-.258,y+.142,z+.013),
        (x-.132,y+.263,z+.009),(x+.013,y+.268,z+.009),(x+.072,y+.36,z-.009),
        (x+.073,y+.405,z-.22),(x+.122,y+.406,z-.272),(x+.184,y+.403,z-.276),
        (x+.223,y+.423,z-.227),(x+.364,y+.404,z-.147),(x+.396,y+.33,z-.043)],.008)
    B.done()
    # A slow oscillation with a gradual loss of speed.
    pivot=s._obj(P+'oscillator',None,(x,y,z+.53),ZERO,None,C)
    B=Batch('fan_cage')
    B.rod('bottle',(0,-.125,0),(0,.066,0),.097,21)
    B.rod('bottle',(0,-.164,0),(0,-.119,0),.068,18,.097)
    B.rod('tin',(0,-.012,.072),(0,-.012,.146),.014)
    B.rod('dark',(0,-.012,.144),(0,-.012,.161),.023)
    for yy in (-.107,-.086,-.067,.026):B.rod('iron',(0,yy,0),(0,yy+.009,0),.099,18)
    for j in range(4):
        a=pi*(.25+j*.5)
        B.rod('jade',(.054*cos(a),.041,.054*sin(a)),(.235*cos(a),.079,.235*sin(a)),.012)
    for yy,r,th in ((.058,.212,.005),(.097,.252,.009),(.13,.256,.008),
                    (.149,.251,.005),(.188,.203,.004),(.202,.112,.004),(.214,.054,.007)):
        wire_ring(B,'steel',0,yy,0,r,th,40)
    for j in range(28):
        a=tau*j/28
        prof=[(.048,.213),(.137,.201),(.208,.181),(.245,.158),(.256,.13),
              (.251,.09),(.214,.058),(.106,.043)]
        B.wire('steel' if j%4 else 'jade',[(r*cos(a+.34*r),yy,r*sin(a+.34*r)) for r,yy in prof],.0033,4)
    for j in range(4):
        a=j*tau/4+.244
        B.rod('tin',(.256*cos(a),.083,.256*sin(a)),(.256*cos(a),.15,.256*sin(a)),.013)
    for m,yy,r in (('steel',.2,.051),('bottle',.218,.045),('brass',.224,.021)):
        B.rod(m,(0,yy,0),(0,yy+.016,0),r,20)
    head=B.done();head.parent=pivot
    B=Batch('jade_rotor')
    for k in range(3):
        v=[];f=[]
        for i in range(13):
            t=i/12
            w=.165+.297*sin(pi*t)**.55
            r=.031+.192*t
            for j in range(6):
                a=k*tau/3+.86*t**1.44+w*(j/2.5-1)
                rr=r*(1-.157*((j/2.5-1)**2)*t**2)
                v.append((rr*cos(a),.12+.038*(j/2.5-1)*sin(pi*t)**.53,rr*sin(a)))
                p=i*6+j
                if i and j:f.append((p-7,p-6,p,p-1))
        B.faces(v,f,'marine' if k==2 else 'bottle',True)
    B.rod('iron',(0,.085,0),(0,.173,0),.049,16)
    rotor=B.done();rotor.parent=pivot
    for t in range(-5,132,6):
        speed=max(0,1-t/116)
        rotor.rotation_euler.y=tau*(2.79*t-.72*t*t/240)/24
        rotor.keyframe_insert('rotation_euler',index=1,frame=t)
        pivot.rotation_euler.z=.156+.415*cos(.049*t+.782)*(.831+speed*.22)
        pivot.keyframe_insert('rotation_euler',index=2,frame=t)
    for ob in (rotor,pivot):ob.animation_data.action.name=ob.name+'_run_down'

def repair_radio():
    # A loose brown case with the chassis and magnet facing the shopfront.
    B=Batch('radio_cabinet')
    B.box('lacquer',0,-.097,.193,.541,.057,.377)
    for side in (-1,1):
        B.box('tea',side*.257,.004,.201,.036,.238,.369)
        B.box('tea',0,.007,.195+side*.167,.495,.24,.034)
        B.box('dark',side*.214,.004,.015,.053,.167,.031)
    B.box('iron',0,.005,.076,.477,.215,.059)
    B.box('tin',.075,.027,.104,.264,.154,.031)
    B.box('dark',.166,.017,.177,.089,.124,.164)
    B.box('tin',.166,.021,.199,.102,.128,.078)
    B.box('elm',0,.132,.01,.575,.022,.022)
    B.rod('tin',(-.128,-.06,.229),(-.128,.011,.229),.116,18,.068)
    B.rod('dark',(-.128,.009,.229),(-.128,.05,.229),.072,17)
    B.rod('steel',(-.128,.046,.229),(-.128,.053,.229),.044,17)
    for j in range(6):
        B.rod('brass',(.226*(-1)**j,.124,.055+.13*(j//2)),(.226*(-1)**j,.134,.055+.13*(j//2)),.006)
    for j in range(5):
        xx=-.178+j*.077
        z=U(.171,.273)
        B.rod('umber',(xx,.087,.086),(xx,.087,.122),.033)
        B.rod(pick(['steel','pane','iron','soy']),(xx,.087,.115),(xx,.087,z),.024)
        B.rod('tin',(xx,.087,z),(xx,.087,z+.02),.023,9,.012)
    for j in range(7):
        p=U(-.201,.073);q=U(-.036,.202)
        B.wire(pick(['iron','seal','bottle','brass']),[(p+(q-p)*k/8,.094+.041*sin(k*pi/8),
             .104+.034*(j%2)+.13*sin(k*pi/8+j*.08)) for k in range(9)],.004)
    B.rod('steel',(.218,-.079,.358),(.142,-.084,.641),.005)
    B.rod('steel',(.142,-.084,.641),(.041,-.113,.868),.003)
    ob=B.done(pos=(-4.298,-8.52,.936));ob.rotation_euler.z=-.326

def bench_tools():
    B=Batch('iron_and_test_leads')
    x,y,z=-3.917,-8.391,.936
    # Bench iron parked in the coil, plus solder, cutters and Bakelite meter.
    B.box('iron',x,y,z+.018,.115,.203,.036)
    B.rod('iron',(x,y+.034,z+.021),(x,y+.051,z+.083),.017)
    B.wire('steel',[(x+.037*sin(tau*k/8),y+.073-.167*k/41+.029*cos(tau*k/8),
        z+.068+.12*k/41+.025*cos(tau*k/8)) for k in range(42)],.006)
    B.rod('tin',(x,y+.072,z+.068),(x,y-.117,z+.188),.014,8)
    B.rod('lacquer',(x,y-.104,z+.18),(x,y-.219,z+.254),.032)
    B.wire('dark',[(x,y-.217,z+.25),(x+.028,y-.331,z+.27),(x+.07,y-.367,z+.114),
                     (x+.104,y-.354,z+.022),(x+.174,y-.379,z+.013)],.007)
    B.rod('tin',(x+.12,y+.017,z),(x+.12,y+.017,z+.094),.051,12)
    for zz in (z+.009,z+.083):B.rod('label',(x+.12,y+.017,zz),(x+.12,y+.017,zz+.011),.055,12)
    for j in range(3):
        xx=x+U(-.245,-.132);yy=y+U(.131,.184)
        B.rod('steel',(xx,yy,z+.008),(xx+.127,yy-.012,z+.008),.006)
        B.rod('seal' if j==0 else 'iron',(xx+.127,yy-.012,z+.013),(xx+.213,yy-.02,z+.013),.017)
    B.box('umber',-3.185,-8.413,1.071,.142,.202,.269,(.139,0,.14))
    B.box('milk',-3.2,-8.327,1.135,.122,.023,.074,(.139,0,.14))
    B.rod('dark',(-3.199,-8.303,1.041),(-3.199,-8.263,1.041),.033)
    for i,m in enumerate(['seal','iron']):
        B.wire(m,[(-3.207+.066*i,-8.31,.985),(-3.232+.089*i,-8.141,.942),
                 (-3.241+.109*i,-8.05,.927),(-3.269+i*.081,-7.99,.591+.074*i),
                 (-3.492,-7.987,.544+.018*i),(-3.519,-8.016,.764+i*.063)],.006)
    B.done()


# What can be left on the hooks overnight. Pairs and interrupted rows.
# (x, y, crossbar z, drop, type)

def garland(B,h,kind):
    # Paper husks tied into a braid or tapered dried chillies
    chilli=kind=='chilli'
    n=int(h/(.027 if chilli else .052))
    for j in range(n):
        p=j/(n-1);z=-h*(.23+p*.669)
        a=2.4*j+U(-.39,.39)
        r=U(.023,.045) if chilli else U(.042,.065)
        x=r*cos(a);y=r*sin(a)
        B.rod('stripe',(x,y,z),(0,0,z+.072),.008,5)
        if chilli:
            col=pick(['seal','label','madder','seal','redcotton'])
            dr=U(.02,.076);length=U(.076,.141)
            v=(x+cos(a)*dr,y+sin(a)*dr,z-length*.56)
            B.rod(col,(x,y,z),v,.017,6,.014)
            B.rod(col,v,(v[0]+U(-.029,.024),v[1]+U(-.039,.028),z-length),.014,6,.002)
            B.rod('dry',(x,y,z+.005),(x,y,z-.017),.018,6,.016)
        else:
            size=U(.026,.044)
            B.turn(pick(['flour','paper','milk','flax']),x,y,z,
                   [(.011,-size),(.86*size,-size*.68),(size,.004),(.54*size,size*.51),(.007,.046)],7)
            B.rod('dry',(x,y,z-size*.77),(x-.009,y+.014,z-size-.02),.009,5,.003)

def wire_bundle(B,h,kind,i):
    m='iron' if kind=='cable' else ('bottle','seal','umber','stripe')[i%4]
    n=5 if kind=='cable' else 4
    for k in range(n):
        r=U(.174,.228)*h
        x0=U(-.022,.022)
        B.wire(m,[(x0+r*sin(j*tau/24)+.024*sin(j*tau/12),
                 (k-n*.5)*.019+.026*sin(j*tau/24+k),h*(-.634+.318*cos(j*tau/24))+U(-.004,.004))
                 for j in range(25)],.008)
    for z in (-h*.311,-h*.951):
        B.box('reed' if i%2 else 'iron',.001,0,z,.039,n*.023+.054,.051,(0,0,.05))
    B.wire(m,[(.01,0,-h*.921),(.055,0,-h),(.075,.007,-h-.107),(.051,.018,-h-.145)],.006)
    B.box('dark',.055,.018,-h-.152,.03,.035,.055,(0,.29,0))
    for y in (-.012,.012):B.box('brass',.045,.018+y,-h-.187,.006,.008,.032)

def straw_bundle(B,h):
    for j in range(34):
        a=j*2.4
        r=U(.016,.057)
        b=U(.78,1)
        p=Vector((cos(a),sin(a),0))*r
        B.rod(pick(['reed','stripe','dry','fir','flax']),(p.x*.38,p.y*.38,-.22*h),
                  (p.x*b*1.75,p.y*b*1.75,-h*b),U(.005,.012),5)
    for z in (.27,.35,.674):
        B.rod('madder' if z>.28 else 'label',(0,0,-z*h),(0,0,-z*h-.02),(.039 if z<.6 else .084),10)

def hanging():
    B=Batch('store_hooks')
    for i,(x,y,z,h,kind) in enumerate(BUNDLES):
        slot=next(j for j in BAYS if EDGES[j]<=x<EDGES[j+1])
        B.rod('iron',(x,FRONTS[slot]+.107,z),(x,y,z-.011),.011,6)
        B.rod('iron',(x,y,z-.014),(x,y,z+.027),.012,6)
    B.done()
    for i,(x,y,z,h,kind) in enumerate(BUNDLES):
        B=Batch('bundle_%s_%02d'%(kind,i))
        B.wire('stripe',[(0,0,0),(-.012,.01,-h*.187),(0,0,-h*(.32 if kind in ('reeds','cord','cable') else .91))],.007)
        if kind in ('chilli','garlic'):garland(B,h,kind)
        elif kind=='reeds':straw_bundle(B,h)
        else:wire_bundle(B,h,kind,i)
        ob=B.done(pos=(x,y,z))
        sway(ob,1,U(.043,.116)+(.032 if kind in ('chilli','garlic') else 0),U(0,70),U(-.09,.033))
        sway(ob,0,U(.036,.079)+(.023 if kind=='garlic' else 0),U(0,80),.02)
        sway(ob,2,U(.165,.331),U(0,75),U(-.57,.64))

# A few hands of fruit, paper-wrapped soap, dried roots and a basket of spares.

def provisions():
    for i in (0,1,2,3,4,7):
        x,y,z,r,h=BASKETS[i]
        if i==0:B=Batch('stock_basket_0')
        if i in (1,3):
            for j in range(23):
                a=2.4*j
                dist=U(.3,.72)*r
                xx=x+cos(a)*dist;yy=y+sin(a)*dist
                end=(xx+.04*cos(a),yy+.04*sin(a),z+h+U(.011,.278))
                m=pick(['reed','stripe','tea','fir','shoot'])
                r0=U(.009,.025)
                start=(xx,yy,z+h*.634)
                if j%4==1:
                    end=(end[0]+.043*cos(a),end[1]+.052*sin(a),end[2]+.025)
                B.rod(m,start,end,r0,6)
                if j%2:cane_tips(B,start,end,r0,j,i)
            continue
        col=(['dry','yellow','label','yellow'] if i==0 else ['bud','dry','shoot','leaf','grass'] if i in (2,7) else ['paper','flax','milk'])
        count=(17 if i==2 else 12)
        for j in range(count):
            a=j*2.4
            f=sqrt(j/count)
            xx=x+cos(a)*f*r*.788;yy=y+sin(a)*f*r*.788
            rad=r*U(.17,.249)
            zz=z+h+rad*(1.45-2*f*f+U(-.22,.34))
            B.turn(pick(col),xx,yy,zz,[(.54*rad,-rad),(.878*rad,-rad*.537),(rad,.002),(.713*rad,rad*.778),(.004,rad*.881)],8)
            if j%2==0:B.rod('tea',(xx,yy,zz+rad*.76),(xx+.009,yy+.012,zz+rad*1.19),.005)
        if i==0:
            B.done()
            B=Batch('market_produce')
    for i in (0,1,6):
        x,y,z,w,d,h,a=CRATES[i]
        for j in range(4):
            xx=x+(j-1.5)*w*.18
            tin(B,xx,y+U(-.039,.028),z+.029,h*.803,w*.088,True)
    B.done()
    # bent louvers, cable drums, fan motor cans and flex in a deep hamper
    B=Batch('discarded_windings')
    x,y,z,r,h=BASKETS[10]
    for k in range(6):
        xx=x+r*.57*cos(k*tau/6);yy=y+r*.57*sin(k*tau/6)
        zz=z+h*.66
        h1=U(.152,.319)
        B.rod('tin',(xx,yy,zz),(xx,yy,zz+h1),.065,12)
        for f in (.37,.51,.89):B.rod('iron',(xx,yy,zz+h1*f),(xx,yy,zz+h1*f+.015),.07,12)
        B.rod('brass',(xx,yy,zz+h1),(xx,yy,zz+h1+.039),.021,9)
    for j in range(3):
        wire_ring(B,pick(['iron','seal','bottle']),x+.043*j,y+.04*j,z+h+.132,.216-j*.028,.009,23,5,U(-.3,.42))
    B.done()


# The provision shop, a spring scale with a dented tin pan and bare graduations.

def scales():
    B=Batch('spring_scales')
    B.box('iron',0,0,.022,.337,.302,.039)
    B.box('bottle',0,0,.049,.317,.285,.04)
    for dx in (-.127,.127):
        for dy in (-.123,.123):
            B.rod('dark',(dx,dy,-.002),(dx,dy,.028),.02)
    for x in (-.075,.075):
        B.rod('bottle',(x*1.42,0,.061),(x*.56,0,.203),.068,12,.054)
    B.rod('bottle',(0,-.124,.184),(0,.126,.184),.128,32,.154)
    B.rod('steel',(0,.122,.184),(0,.152,.184),.148,32)
    B.rod('ivory',(0,.151,.184),(0,.155,.184),.133,32)
    for r in (.135,.144):
        wire_ring(B,'brass',0,.158,.184,r,.006,32,5)
    for j in range(41):
        a=(j/40-.5)*tau*.84
        r=.097 if j%5==0 else .109
        B.rod('dark',(sin(a)*r,.157,.184+r*cos(a)),(.122*sin(a),.157,.184+.122*cos(a)),.003 if j%5==0 else .0016,4)
    B.rod('seal',(-.009,.165,.141),(.026,.165,.29),.007,7,.0025)
    B.rod('iron',(0,.161,.184),(0,.178,.184),.023,10)
    B.rod('brass',(0,.177,.184),(0,.181,.184),.014,9)
    B.rod('tin',(0,-.002,.267),(0,-.002,.367),.039,12)
    B.rod('bottle',(0,0,.355),(0,0,.377),.108,16)
    B.turn('steel',0,0,.376,[(.012,0),(.113,0),(.198,.031),(.214,.052),(.207,.054),(.191,.039),(.112,.005),(.003,.005)],27)
    B.turn('brass',0,0,.427,[(.212,-.004),(.219,0),(.214,.007),(.207,.005)],27)
    ob=B.done(pos=SCALE);ob.rotation_euler.z=-.231
    B=Batch('balance_weights')
    for k in range(4):
        x=-2.011+.053*k;y=-9.194+U(-.017,.009);r=.029-.003*k
        B.turn('brass',x,y,1.03,[(r,0),(r,r*1.37),(.48*r,r*1.55),(.662*r,r*1.73),(.54*r,r*2.077),(.001,r*2.08)],10)
    B.done()

def closed_bay():
    # A sliver of the room through an absent folding leaf. The lower doors stay dull.
    M['shutter']=s._mat(P+'shutter','#628876',.41,grain=5,depth=.0016,
                       stretch=(2.7,2,.39),wear='#9F7959',var=.83)
    B=Batch('green_shutter_gaps')
    B.box('elm',1.33,-9.863,1.361,.948,.131,2.329)
    for j in range(3):
        for k in range(2):
            B.box('smoke',1.329+.267*(j-1),-9.793,1.386+.567*k,.249,.021,.528)
    for k in range(6):
        B.box('umber',1.301,-9.744,1.65+.09*k,.917,.03,.029,(.157,.039,0))
    B.box('jade',1.258,-9.62,1.137,.765,.095,.088)
    for k in range(5):
        bottle(B,1.057+.11*k,-9.613,1.18,U(.21,.31),U(.031,.046),pick(GLAZES),k)
    B.done()
    B=Batch('latch')
    for xx in (1.48,1.816,2.619,3.188):
        yy=FRONTS[4]+.148
        B.box('iron',xx,yy,1.107,.301,.042,.061,(0,U(-.034,.034),0))
        for side in (-1,1):
            B.rod('tin',(xx+side*.12,yy-.017,1.107),(xx+side*.12,yy+.032,1.107),.013)
        B.wire('brass',[(xx-.043,yy,1.099),(xx-.041,yy+.081,1.054),(xx+.012,yy+.089,1.028),
                (xx+.052,yy+.07,1.086),(xx+.052,yy,1.097)],.009)
    B.wire('tin',[(1.835,-7.98,1.042),(1.854,-7.897,1.085),(1.883,-7.874,1.082),(1.899,-7.91,1.014)],.009)
    B.box('brass',1.87,-7.893,1.007,.085,.042,.077,(.153,.149,0))
    B.done()
    # Against the shut door, a worn palm broom and small dust pan.
    B=Batch('palm_broom')
    B.rod('reed',(0,0,.252),(0,0,1.691),.019,12)
    B.rod('elm',(0,0,1.554),(0,0,1.664),.022,9)
    B.wire('iron',[(0,0,1.665),(.03,.008,1.736),(.013,.002,1.758),(-.017,0,1.718),(0,0,1.647)],.005)
    for j in range(133):
        x=U(-.166,.142);y=U(-.062,.051)
        zz=U(.006,.048)+x*.239
        B.wire(pick(['stripe','dry','fir','reed','tea']),[(x,y,zz),(x*.713,y*.862,.135),
              (x*.314,y*.638,.248),(x*.173,y*.447,U(.312,.377))],U(.003,.007),4)
    for zz,r in ((.228,.059),(.277,.048),(.311,.042),(.341,.038)):
        B.rod('madder' if zz!=.341 else 'bottle',(0,0,zz),(0,0,zz+.023),r)
    ob=B.done(pos=(1.731,-7.634,.174));ob.rotation_euler=(.228,.25,.053)
    B=Batch('pan')
    B.box('tin',1.819,-7.919,.293,.278,.062,.237,(.157,.09,-.029))
    B.rod('iron',(1.821,-7.917,.367),(1.741,-7.996,.899),.016)
    for dx in (-.131,.131):
        B.box('tin',1.819+dx,-7.887,.285,.019,.127,.24)
    B.done()

def packets():
    B=Batch('paper_twist')
    for j in range(4):
        bottle(B,-.575+.112*j,-8.477,.986,U(.177,.281),U(.038,.048),pick(GLAZES),j+2)
    # Open wrapped stack, contents already sold.
    for j in range(5):
        a=U(-.16,.11)
        B.box(pick(['paper','flour','flax']),-.492,-8.085,.992+.011*j,.303,.22,.013,(0,.013,a))
    for v in (-1,1):
        B.box('stripe',-.494+v*.101,-8.071,1.055,.009,.248,.005,(0,0,.08))
    B.rod('umber',(-.458,-8.061,1.068),(-.335,-8.078,1.078),.009)
    # Tea caddy and cup of sticks on the counter.
    x,y,z=.121,-8.102,.986
    B.turn('soy',x,y,z,[(.064,0),(.092,.024),(.095,.153),(.079,.189),(.061,.196),(.06,.209)],16)
    B.rod('seal',(x,y,z+.201),(x,y,z+.222),.071,14)
    B.turn('paper',x,y,z,[(.096,.063),(.096,.134)],16)
    B.turn('jade',-.158,y,z,[(.054,0),(.067,.196),(.059,.196),(.056,.169)],14)
    for j in range(21):
        a=2.399*j
        dx=cos(a)*U(.012,.043);dy=sin(a)*U(.012,.043)
        B.rod('reed',(-.158,.001+y,z),(-.158+dx*2.037,y+dy*2.24,z+U(.297,.394)),.005,5)
    B.done()


# Chamfered granite blocks. The outer arris breaks away more deeply near a joint.

def stepwork():
    rng.seed(WEAR_SEED)
    for n,c in [('granite','8A877F'),('flag','6B6C67'),('scar','62554A'),('salt','A49E8B'),('moss','485436')]:
        M[n]=s._mat(P+n,c,.496,grain=5,depth=.0027,stretch=(1,2,1.2),wear='#514F45',var=.87)
    M['soaked_stone']=s._mat(P+'splash','41453B',.241,.084,9,.0025,(1.26,2,.54),'57523B',.31,.86)
    B=Batch('chipped_steps')
    for i,n in enumerate(N_STEPS):
        a,b,x,w,y,h=survey(i)
        width=(w-.329)/n
        B.box('damp',x,Y-.086,.071,w-.29,.608,.14)
        for j in range(n):
            m=pick(['granite','flag','flag'])
            x0=a+.164+width*j+.003
            count=int(width/.021)+1
            side=pick([-1,1])
            pitch=U(-.017,.017)
            edge=Y+U(.225,.263)
            wear=U(.032,.067) if (i+j)%2==0 else U(.012,.032)
            nick=U(.26,.92)
            v=[];f=[]
            for k in range(count+1):
                u=k/count
                xx=x0+u*(width-.006)
                e=side*(u-.5)
                chip=wear*max(0,1-(.5-e)*13)*U(.46,1.36)
                chip+=max(0,.018-abs(u-nick)*.26)*U(.2,1.66)
                lip=edge+pitch*(u-.5)+U(-.002,.002)-chip*.37
                z=.18+U(-.0008,.00065)
                z1=z-.012-chip*.79
                cross=[(Y-.342,.008),(lip-.013,.005),(lip,.037),(lip,z1-.009),
                       (lip-.008,z1),(lip-.015-chip*.58,z-.005),(lip-.042-chip,z-.001),
                       (lip-.12,z),(Y-.34,z)]
                v.extend((xx,q,r) for q,r in cross)
                if k:
                    for l in range(9):
                        p=(k-1)*9+l; q=(k-1)*9+(l+1)%9
                        f.append((p,q,q+9,p+9))
            f.extend([tuple(reversed(range(9))),tuple(range(count*9,count*9+9))])
            B.faces(v,f,m)
            worn_edges(B,i,j,count)
    B.done()

def spall(B,m,x,y,z,w,h,slope=0,n=17):
    pts=[]
    for j in range(n):
        a=tau*j/n
        f=U(.51,1)
        zz=sin(a)*h*f
        pts.append((x+w*cos(a)*f+zz*slope,y,z+zz))
    pts.append((x,y+.002,z))
    B.faces(pts,[(j,n,(j+1)%n) for j in range(n)],m)

def pier_damage():
    rng.seed(WEAR_SEED+44)
    B=Batch('lime_spalls')
    for i,x in enumerate(EDGES[1:-1]):
        y=Y+.126
        # tide, old bedding mortar, wet nicks and lime spatters
        for j in range(27):
            w=U(.006,.051);u=x+U(-.14+w,.14-w)
            z=U(.067,.452)
            spall(B,pick(['scar','flag','moss','damp']),u,Y+.1658+U(.0003,.0031),z,w,U(.019,.061),0,8)
        for edge in (-1,1):
            u=x+edge*.112
            z=U(.67,1.118)
            for j in range(18):
                zz=z+(U(-.38,.59) if j<13 else U(.3,.816))
                if zz<.56:continue
                w=U(.002,.019)
                xx=u+U(-.016,.016)
                spall(B,pick(['scar','granite','salt','damp']),xx,y+U(0,.0024),zz,w,U(.009,.058),U(-.14,.14),9)
            for j in range(9):
                xx=x+edge*U(.065,.118)
                top=U(.688,.891) if j<5 else U(1.679,1.761)
                H=U(.083,.234)
                spall(B,pick(['stone','salt','flag']),xx,y+U(0,.0027),top,.007,H,U(-.064,.064),8)
        # flaking over brick, with a visible repair line
        u=x-.048 if i%2==0 else x+.055
        zz=U(.85,1.291)
        spall(B,'granite',u,y+.003,zz,.077,.184,.041,24)
        spall(B,'scar',u,y+.005,zz,.069,.141,.041,18)
        for j in range(3):
            spall(B,'clay',u+.007*j,y+.007,zz+(j-1)*.063,.051,.026,.04,11)
        # hand-cut bevels that came away from the topmost cap
        for k in range(6):
            xx=x+U(-.126,.126)
            spall(B,'scar',xx,Y+.1588,.551,.021,.012,0,9)
    B.done()
    B=Batch('corner_cracks')
    for i,x in enumerate(EDGES[1:-1]):
        for k in range(2):
            z=U(.97,1.94)
            xx=x+U(-.069,.069)
            points=[]
            for j in range(9):
                points.append((xx,Y+.127,z))
                z-=U(.018,.047);xx=max(x-.129,min(x+.129,xx+U(-.031,.031)))
            B.wire('scar',points,.004,4)
            B.wire('scar',[points[4],(points[4][0]-.022,Y+.127,points[4][2]-.015),
                              (points[4][0]-.053,Y+.127,points[4][2]-.056)],.003,4)
    B.done()

def weathering():
    import craft
    for i,m in enumerate(('lime','jade','ivory','damp','clay','stone')):
        craft.grime(M[m],amount=.77,height=.84,seed=13+i)
    for i,m in enumerate(('flag','granite')):
        craft.grime(M[m],amount=.54,height=.225,seed=32+i)
        craft.wet(M[m],puddles=.39,scale=2.31,darken=.654,seed=35+i)


# The sort of spares a radio repairer hoards. Parts kept in tobacco tins, enamel
# winding wire, packets of carbon brushes and salvaged loudspeakers.

def reel(B,x,y,z,h,r,m):
    B.rod('umber',(x,y,z),(x,y,z+h),r*.593,12)
    for f in (0,.9):
        B.rod('fir' if m!='brass' else 'tin',(x,y,z+h*f),(x,y,z+h*(f+.1)),r,13)
    B.rod(m,(x,y,z+h*.09),(x,y,z+h*.92),r*.868,14)
    for j in range(3):
        zz=z+h*(.231+j*.19)
        B.turn('iron' if j==1 else m,x,y,zz,[(r*.89,0),(r*.898,.008)],14)

def speaker(B,x,y,z,r):
    B.rod('steel',(x,y-.083,z+r),(x,y+.028,z+r),r*.49,16,r)
    B.rod('iron',(x,y+.025,z+r),(x,y+.04,z+r),r*.97,20)
    B.rod('dark',(x,y+.037,z+r),(x,y+.048,z+r),r*.795,20,r*.91)
    B.rod('tin',(x,y+.043,z+r),(x,y+.057,z+r),r*.291,12,r*.19)
    B.box('iron',x,y-.023,z+.018,r*1.504,.123,.035)
    for i in range(4):
        a=i*pi/2+pi*.25
        xx=x+cos(a)*r*.91;zz=z+r+sin(a)*r*.91
        B.rod('steel',(xx,y+.031,zz),(xx,y+.047,zz),.007,6)

def valve(B,x,y,z):
    h=U(.119,.186)
    B.rod('iron',(x,y,z),(x,y,z+h*.263),.036,9)
    B.turn('pane',x,y,z,[(.028,.206*h),(.034,.314*h),(.029,.87*h),(.02,h),(.002,h+.008)],10)
    B.turn('steel',x,y,z,[(.032,.699*h),(.03,.825*h)],10)
    B.rod('brass',(x,y,z+h),(x,y,z+h+.017),.008,8)

def repair_sundries():
    rng.seed(SPARES_SEED)
    B=Batch('spares_below')
    for j in range(3):
        for k in range(3):
            xx=-3.814+j*.156
            yy=-8.323+U(-.021,.017)
            zz=.362+k*.098
            m=pick(['marine','bottle','tin','damp','sage'])
            B.box('elm',xx,yy,zz+.037,.155,.216,.076)
            B.box(m,xx,yy+.114,zz+.043,.151,.029,.083)
            B.box('paper' if j!=k else 'steel',xx,yy+.133,zz+.053,.066,.008,.029)
            B.rod('brass',(xx,yy+.13,zz+.02),(xx,yy+.154,zz+.02),.012)
    B.box('elm',-3.657,-8.323,.617,.477,.243,.023)
    reel(B,-3.316,-8.462,.359,.211,.092,'tin')
    reel(B,-3.279,-8.299,.359,.146,.074,'lacquer')
    speaker(B,-3.982,-8.259,.359,.133)
    for j in range(4):
        wire_ring(B,'dark' if j!=2 else 'brass',-4.263,-8.216+j*.021,.484,.121-j*.012,.009,19,4,.027)
    B.done()
    B=Batch('solder_box')
    for j in range(6):
        a=j*2.4
        x=-2.908+.105*cos(a);y=-7.795+.076*sin(a)
        reel(B,x,y,.542,.167,.041,pick(['tin','seal','iron','brass']))
    B.done()

def stool():
    # A short stool half pushed under the worktop, standing crooked.
    B=Batch('work_stool')
    B.turn('tea',0,0,.32,[(.012,0),(.153,0),(.159,.008),(.159,.033),(.155,.039),(.012,.039)],22)
    B.turn('iron',0,0,.32,[(.161,.006),(.161,.021)],22)
    for j in range(3):
        a=j*tau/3+.24
        B.rod('elm',(.138*cos(a),.138*sin(a),0),(.094*cos(a),.094*sin(a),.326),.023,8,.031)
        B.rod('iron',(.137*cos(a),.137*sin(a),.002),(.134*cos(a),.134*sin(a),.036),.025,8)
        b=a+tau/3
        B.rod('tea',(.127*cos(a),.127*sin(a),.097),(.127*cos(b),.127*sin(b),.097),.014)
        B.rod('fir',(.094*cos(a),.094*sin(a),.342),(.094*cos(a),.094*sin(a),.361),.012)
    ob=B.done(pos=(-3.515,-7.903,.18));ob.rotation_euler.z=-.273

def fuse_details():
    # The western cabinet is younger and has glazed ceramic knife fuses.
    B=Batch('meters')
    x=-2.35+.064
    y=Y+.18
    z=1.419
    B.box('bottle',x,y+.102,z-.034,.161,.049,.246)
    B.rod('dark',(x,y+.12,z+.014),(x,y+.143,z+.014),.064,14)
    B.rod('ivory',(x,y+.14,z+.014),(x,y+.148,z+.014),.052,14)
    B.rod('iron',(x,y+.152,z+.011),(x-.026,y+.152,z+.052),.005)
    B.box('tin',x,y+.154,z+.003,.081,.005,.013)
    for dx in (-.046,.008,.056):
        B.rod('milk',(x+dx,y+.118,z-.093),(x+dx,y+.161,z-.093),.019)
        B.rod('brass',(x+dx,y+.156,z-.093),(x+dx,y+.17,z-.093),.014)
    # Black cloth wire from a porcelain isolator to the workshop bench.
    B.wire('dark',[(x-.024,y+.096,z-.081),(x-.045,y+.144,1.183),
            (x-.014,y+.098,1.072),(x-.052,y+.118,.953),
            (x-.164,y+.142,.927),(x-.26,y+.165,.989),
            (x-.288,y+.152,1.109),(x-.268,y+.133,1.184),
            (x-.201,y+.102,1.225),(x-.105,y+.072,1.319),(x-.017,y+.099,1.384)],.009)
    x=.48-.065;z=1.843
    B.box('steel',x-.053,y+.092,z-.019,.027,.011,.057)
    B.box('paper',x+.012,y+.088,z-.046,.071,.008,.038,(0,.096,0))
    B.wire('iron',[(x+.052,y+.08,z-.136),(x+.098,y+.139,z-.166),
        (x+.101,y+.12,z-.232),(x+.068,y+.1,z-.265),(x+.042,y+.129,z-.208),
        (x+.049,y+.108,z-.176)],.004)
    B.done()


# Crate lids, nail scars, short strapping, hand holes. Slats run across the grain.

def packaging():
    rng.seed(BOARDS_SEED)
    for name,c in [('tea_board','825235'),('parcel','8F6B51'),('warmwood','B78858'),('Grey_oak','696759')]:
        M[name]=s._mat(P+name,c,.61,grain=17,depth=.0012,stretch=(.18,1.31,2.7),wear='#564131',var=.74)
    for i,(x,y,z,w,d,h,a) in enumerate(CRATES):
        B=Batch('battens_%d'%i)
        # Lid boards carry the load of the next crate/basket.
        m=['warmwood','tea_board','Grey_oak','tea_board','elm','bottle','warmwood','elm','tea_board'][i]
        if i not in (7,):
            for j in range(4):
                B.box(m,(j-1.5)*w/4,0,h-.011,w/4-.007,d-.003,.022,U(-.011,.011))
        # A knot in one corner, hand hold cut into slat, stained nail holes.
        if i in (2,3,5,7):
            B.box('dark',-.044,d*.5+.0003,h*.823,w*.299,.004,.025)
            for s0 in (-1,1):
                xx=-.044+s0*w*.149
                B.rod('dark',(xx,d*.5-.003,h*.823),(xx,d*.5+.002,h*.823),.013,8)
        for j in range(3):
            if i==1 and j==1:continue
            zz=h*(j+.5)/3
            for side in (-1,1):
                xx=side*(w/2-.046)
                B.rod('tin',(xx,d*.5-.001,zz-.006),(xx,d*.5+.006,zz-.006),.006,7)
                for k in range(3):
                    px=xx-side*U(-.017,.035)
                    B.wire(pick(['lacquer','umber','warmwood']),[(px-side*.02,d*.5,zz+.008*k),
                     (px+side*.004,d*.5+.0008,zz+.009*k),(px+side*.027,d*.5,zz+.011*k+.005)],.0025,3)
            for k in range(4):
                width=U(.027,.136);xx=U(-.26,.26)*w
                zh=zz+U(-.027,.023)
                B.faces([(xx-width*.5,d*.5+.0008,zh),(xx+width*.17,d*.5+.001,zh+.004),
                         (xx+width*.5,d*.5+.0008,zh+.005),(xx,d*.5+.0009,zh-.004)],
                        [(0,1,2,3)],pick(['warmwood','parcel','elm','tea_board']))
        if i in (0,3,4):
            u=w*(.36 if i!=4 else -.32)
            B.wire('stripe',[(u,-d*.5,.032),(u,-d*.5,h-.01),(u,0,h+.003),
                         (u,d*.5,h-.003),(u-.016,d*.5+.037,.5*h),(u-.011,d*.5,.006)],.006)
            B.wire('stripe',[(u-.016,d*.5+.037,h*.54),(u+.012,d*.5+.058,h*.441),
                         (u+.026,d*.5+.049,h*.273),(u+.079,d*.5+.051,h*.137)],.004)
        if i in (1,2):
            B.box('paper',-.134,d*.5+.002,.149*h,.071,.005,.047,(0,-.151,0))
        ob=B.done(pos=(x,y,z));ob.rotation_euler.z=a

def basket_lashing():
    rng.seed(RATTAN_SEED)
    for i in (0,1,2,3,4,6,10):
        x,y,z,r,h=BASKETS[i]
        B=Batch('rattan_bindings_%d'%i)
        # Repairs sewn in diagonally up the side, twisted reed on the rim.
        j0=U(.17,1.7)
        for k in range(4):
            a=j0+.063*k
            pts=[]
            for j in range(7):
                t=j*pi/3
                rr=r+.013*cos(t)
                pts.append((x+rr*cos(a+j*.009),y+rr*sin(a+j*.009),z+h*.947+(.054*h+.009)*sin(t)))
            B.wire('umber',pts,.0045,4)
        for j in range(17):
            a=j*tau/18+U(-.01,.01)
            if j in (5,10):continue
            B.wire('reed' if j%2 else 'fir',[(x+(r+.006*cos(tau*k/6))*cos(a+.03*k),
                y+(r+.006*cos(tau*k/6))*sin(a+.03*k),z+h*.97+.013*sin(k*tau/6)) for k in range(7)],.004,4)
        if i in (2,3,4,10):
            m='reed' if i==4 else 'tea'
            for j in range(4):
                a=.289*j+.665
                B.wire(m,[(x+f*r*cos(a+(.1 if j%2 else -.1)*t),y+f*r*sin(a+(.1 if j%2 else -.1)*t),z+h*g)
                       for t,(f,g) in enumerate(((.859,.302),(.947,.509),(.985,.69),(1.003,.91)))],.006,4)
        B.done()

def parcel_rag():
    # Cotton sacking just caught by the skewed crate. Its corner hangs over the end.
    x,y,z,w,d,h,a=CRATES[1]
    def drape(u,v,t):
        xx=(u-.5)*.183-.161
        fold=.009*sin(17*u+3.1*v)+.004*cos(21*u-13*v)
        if v<=.4:
            yy=.021+v*(d*.5-.018)/.4
            zz=h+.005+fold*v
        else:
            turn=(v-.4)/.6
            yy=d*.5+.013+fold+.036*(turn**2)+.023*turn*sin(.122*t-5*u-1.5*v)
            zz=h-.258*turn+.038*turn*u+.011*sin(8*u+v*1.3)*turn+.004
        return x+xx*cos(a)-yy*sin(a),y+yy*cos(a)+xx*sin(a),z+zz
    skin('caught_sack',16,20,drape,lambda j,k:'ink' if k in (16,18) else ('stripe' if j in (0,14) else 'flax'))

def leaf_litter():
    # Never on the street mesh. Washed into the corners between shop fronts and kerbs.
    rng.seed(SWEEPINGS_SEED)
    B=Batch('threshold_sweepings')
    for x,y,r,count in ((-.835,-7.576,.19,17),(-1.304,-7.81,.16,15),(-2.044,-7.727,.14,8),
                 (-3.296,-7.613,.21,17),(-4.829,-7.637,.096,8),(.805,-7.781,.146,7),
                 (1.92,-7.592,.144,14),(-.994,-8.29,.21,9)):
        for j in range(count):
            a=U(0,tau);rr=r*sqrt(U(0,1))
            xx=x+rr*cos(a);yy=y+rr*sin(a)
            if j%4==0:
                direction=U(0,tau)
                d=Vector((cos(direction),sin(direction),0))
                s0=Vector((-sin(direction),cos(direction),0))
                root=Vector((xx,yy,.181))
                length=U(.048,.126);width=length*U(.15,.32)
                v=[];f=[]
                for k in range(6):
                    t=k/5
                    w=width*sin(t*pi)+.001
                    pt=root+length*t*d+Vector((0,0,.003+.016*t**4))
                    for edge in (-1,0,1):
                        v.append(pt+s0*edge*w+Vector((0,0,(.4+.25*sin(6*t+edge))*w*abs(edge))))
                    if k:
                        u=k*3;f.extend([(u-3,u-2,u+1,u),(u-2,u-1,u+2,u+1)])
                B.faces(v,f,pick(['dry','leaf','bud','grass','label']),True)
            elif j%4==1:
                B.rod(pick(['stripe','tea','fir']),(xx,yy,.181),
                      (xx+U(-.042,.06),yy+U(-.024,.018),.183),.004,4)
            else:
                B.box(pick(['dark','scar','moss','clay']),xx,yy,.183,U(.009,.028),U(.008,.017),.009,a)
    B.done()


# Inset door stops, latch and old glass. The warm hall still reads down to the floor.

def rear_doors():
    rng.seed(BACK_DOOR_SEED)
    for i in (2,3):
        a,b,x,w,y,h=survey(i)
        xx=x+.1;yy=y-2.477
        B=Batch('putty_beads_%d'%i)
        for j in range(4):
            px=xx+(j-1.5)*.356
            for k in range(3):
                pz=.73+.755*k
                for side in (-1,1):
                    B.box('elm',px+side*.166,yy,pz,.019,.019,.726)
                    B.box('tea',px,yy+.001,pz+side*.358,.322,.018,.018)
                if i==2 and j==2:
                    for q in range(5):
                        B.box('iron',px+(.061*(q-2)),yy+.014,pz,.009,.012,.716)
        B.box('umber',xx-.356,yy+.019,1.532,.053,.055,2.416)
        for k in range(4):
            pz=.316+k*.755
            B.box('elm',xx,yy+.014,pz+.039,1.468,.041,.034)
        B.done(.0025)
        B=Batch('hook_and_eye_%d'%i)
        u=xx-.306
        for z in (.594,1.212,2.518):
            for dx in (-.071,.012):
                B.box('iron',u+dx,yy+.054,z,.033,.018,.086)
                B.rod('brass',(u+dx,yy+.062,z+.021),(u+dx,yy+.076,z+.021),.007)
        B.rod('tin',(u-.116,yy+.067,1.179),(u+.061,yy+.067,1.179),.011)
        B.wire('brass',[(u+.05,yy+.068,1.172),(u+.062,yy+.119,1.173),
              (u+.049,yy+.139,1.158),(u+.046,yy+.136,1.121)],.008)
        # lower pane has an old hairline running in from the corner
        B.wire('stripe',[(u-.026,yy+.016,.458),(u+.01,yy+.014,.478),(u+.049,yy+.016,.487),
                        (u+.129,yy+.014,.542),(u+.144,yy+.015,.58),(u+.212,yy+.014,.649)],.0035,4)
        B.wire('stripe',[(u+.129,yy+.016,.542),(u+.176,yy+.017,.563),(u+.227,yy+.017,.557)],.0026,4)
        # Worn rails protecting old panes from the handcart.
        for z in (.54,.593):
            B.rod('elm',(xx-.717,yy+.049,z),(xx+.717,yy+.049,z),.014,7)
        B.done()

def fluting():
    """One ribbed replacement light per shop. Uneven flutes are moulded into glass."""
    for key in ('warm','cool'):
        m=M[key].copy()
        m.name=P+'EMIT_'+key+'_ribbed'
        M[key+'_ribbed']=m
        nt=m.node_tree;n=nt.nodes.new;link=nt.links.new
        p=nt.nodes.get('Principled BSDF')
        old=p.inputs['Emission Color'].links[0].from_socket
        geo=next(nd for nd in nt.nodes if nd.type=='NEW_GEOMETRY')
        wave=n('ShaderNodeTexWave');wave.location=(-832,-411)
        wave.inputs['Scale'].default_value=6.286
        wave.inputs['Distortion'].default_value=.708
        wave.inputs['Detail Scale'].default_value=.87
        link(geo.outputs['Position'],wave.inputs['Vector'])
        g=n('ShaderNodeValToRGB');g.location=(-516,-359)
        link(wave.outputs[0],g.inputs[0])
        e=g.color_ramp.elements
        e[0].color=(.508,.459,.349,1);e[1].color=(1.157,1.17,1.19,1)
        e.new(.226).color=(.863,.776,.601,1)
        e.new(.489).color=(.816,.751,.679,1)
        mix=n('ShaderNodeMixRGB');mix.location=(-164,-217)
        mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1
        link(old,mix.inputs[1]);link(g.outputs[0],mix.inputs[2])
        link(mix.outputs[0],p.inputs['Emission Color'])

def fogged_pane():
    # Greasy perimeter, clearer where it has been wiped down, caught reflections
    # in streaks at the edges. Keep just two shallow transparent boundaries.
    nt=M['glass'].node_tree;node=nt.nodes.new;link=nt.links.new
    mix=next(nd for nd in nt.nodes if nd.type=='MIX_SHADER')
    n=next(nd for nd in nt.nodes if nd.type=='TEX_NOISE')
    r=node('ShaderNodeValToRGB')
    link(n.outputs['Fac'],r.inputs[0])
    e=r.color_ramp.elements
    e[0].position=.289;e[0].color=(.68,.68,.68,1)
    e[1].position=.487;e[1].color=(.038,.038,.038,1)
    link(r.outputs[0],mix.inputs[0])
    r.location=(-230,-384);mix.location=(404,-31)
    B=Batch('old_sash')
    for xx in (-.643,-.191,.274):
        for z in (1.13,1.44,1.96):
            B.box('iron',xx,-8.221,z,.023,.015,.061)
            B.rod('brass',(xx,-8.216,z),(xx,-8.206,z),.006)
    for x,z,w in ((-.428,1.36,.068),(-.312,1.36,.089),(.104,1.707,.102)):
        B.box('paper',x,-8.224,z,w,.006,.039,(0,U(-.124,.116),0))
        B.box('iron',x,-8.219,z-.016,w+.021,.011,.007)
    B.done()


# Cope the stepped party walls and carry the zinc drains round to the roof gutters.

def upper_flats():
    rng.seed(UPSTAIRS_SEED)
    B=Batch('party_walls')
    for i in BAYS:
        a,b,x,w,y,h=survey(i)
        if i:
            height=min(h,HEIGHTS[i-1])
            B.box('damp',a,y-1.048,(height+3.013)*.5,.179,.783,height-3.013)
        B.box('elm',x,y+.21,h-.21,w-.055,.146,.087)
        xx=PIPE_X[i]
        B.wire('tin',[(xx,Y-.349,h-.268),(xx+.096,Y-.373,h-.213),
                      (a+.21,y+.255,h-.196)],.055,8)
        # service clips and a rain shoe
        for zz in (4.089,5.983,h-.663):
            B.box('iron',xx,(y+Y+.231)/2,zz,.094,Y+.236-y,.046)
            B.rod('iron',(xx,Y+.21,zz),(xx,Y+.21,zz+.057),.069)
        if i in (0,1,3,4,6):
            # decorative vent blocks above the windows
            nz=2 if i==3 else 1
            n=int((w-.51)/.307)
            for row in range(nz):
                z=6.167+.307*row
                B.box('dark',x,y+.021,z,n*.307,.068,.308)
                for j in range(n):
                    u=x+(j-(n-1)/2)*.307
                    m='lime' if i in (0,3) else 'stone'
                    for sign in (-1,1):
                        B.box(m,u+.139*sign,y+.085,z,.028,.105,.307)
                        B.box(m,u,y+.082,z+.141*sign,.282,.119,.028)
                        for side in (-1,1):
                            B.box(m,u+.063*sign,y+.079,z+.063*side,.183,.114,.035,(0,sign*side*pi*.25,0))
            B.box('damp',x,y+.092,6.36+.307*(nz-1),n*.307+.108,.284,.069)
        if i==3:
            B.box('jade',x,y+.134,7.28,w-.11,.392,.17)
            for j in range(3):
                xx=x+.657*(j-1)
                B.box('elm',xx,y+.023,8.151,.632,.116,1.478)
                B.box('smoke' if j==0 else 'pane',xx,y+.094,8.151,.548,.038,1.313)
                for s0 in (-1,1):B.box('elm',xx,y+.126,8.151+.327*s0,.58,.063,.046)
                B.box('tea',xx,y+.147,8.151,.034,.055,1.308)
            B.box('stone',x,y+.107,8.973,w-.29,.301,.14)
        if i in (1,5):
            for dx in (-.867,-.626):
                for j in range(22):
                    B.box('bottle' if i==1 else 'elm',x+dx,y+.172,4.103+j*.067,.244,.049,.053,(.238,0,.02))
        if i in (2,3,4):
            # A short run of drip tile barely visible over the awnings.
            for j in range(int(w/.221)):
                u=a+.122+j*.221
                if i==2 and j==8:continue
                B.box(pick(['tin','damp','stone','scar']),u,y+.284,3.242+U(-.011,.011),.214,.243,.061,(-.135,0,U(-.028,.028)))
            for j in range(5):
                u=x+.151*(j-2);zz=3.437+U(-.061,.063)
                spall(B,'scar',u,y+.386,zz,U(.032,.086),U(.009,.047),0,9)
    B.done()
    B=Batch('electric_crossarms')
    for j in (2,3,4,5):
        x=EDGES[j];z=3.076+U(-.048,.051)
        B.box('elm',x,Y+.224,z,.42,.072,.066)
        for dx in (-.164,-.06,.065,.169):
            B.rod('iron',(x+dx,Y+.224,z),(x+dx,Y+.224,z+.123),.012)
            B.turn('jade',x+dx,Y+.224,z+.063,[(.032,0),(.032,.027),(.021,.035),(.029,.054),(.026,.074),(.001,.082)],8)
    B.done()


# Rain gear left by the shutters. Palm hat hung obliquely from a bent hook.

def palm_hat():
    x,y,z=HAT
    B=Batch('rain_hat')
    n=47
    for n0,col in (('oiled_straw','CD995E'),('bamboo','DDB677'),('old_straw','B48F5C')):
        M[n0]=s._mat(P+n0,col,.426,.04,8,.001,(1,1,2),'79563A',coat=.175,var=.39)
    rng.seed(HAT_SEED)
    def pt(u,v,extra=0):
        a=tau*u
        r=.02+.257*v
        return (r*cos(a),.173*(1-v**.917)+.014*cos(a+.361)*v+.006*sin(11*a)*v**3+extra,r*sin(a))
    for j in range(n):
        v=[];f=[]
        for k in range(8):
            t=k/7
            v.extend([pt(j/n,t),pt((j+1)/n,t)])
            if k:f.append((2*k-2,2*k-1,2*k+1,2*k))
        B.faces(v,f,pick(['fir','bamboo','oiled_straw','old_straw','old_straw','dry']),True)
        B.wire('tea' if j%4==0 else 'reed',[pt(j/n,k/6,.002) for k in range(7)],.0029,4)
    for t in (.12,.43,.661,.897,1):
        B.wire('elm' if t==1 else 'tea',[pt(k/n,t,.0045) for k in range(n+1)],.008 if t==1 else .0036,4)
    B.rod('tea',(0,.164,0),(0,.188,0),.036,12,.023)
    B.rod('stripe',(0,.183,0),(0,.192,0),.019,10)
    B.wire('madder',[(-.119,-.021,-.117),(-.126,.019,-.228),(-.091,.014,-.322),
            (-.066,.024,-.373),(-.047,.023,-.36),(.054,.023,-.303),(.099,-.008,-.192)],.006)
    ob=B.done(pos=(x,y,z));ob.rotation_euler=(.121,.113,.307)
    B=Batch('wall_hook')
    B.rod('iron',(x+.037,y-.353,z+.249),(x+.037,y+.044,z+.249),.011)
    B.rod('iron',(x+.037,y+.044,z+.24),(x+.037,y+.051,z+.290),.012)
    B.done()

def umbrella():
    M['violet']=s._mat(P+'wet_parasol','#56495A',.28,grain=6,depth=.0011,stretch=(3,1,.4),wear='#806D67',coat=.31,var=.61)
    B=Batch('furled_umbrella')
    B.rod('tin',(0,0,0),(0,0,.903),.011,9)
    B.rod('iron',(0,0,.003),(0,0,.088),.014,8)
    B.wire('fir',[(0,0,.81),(0,0,.889)]+[(.069*(1-cos(pi*k/15)),0,.913+.072*sin(pi*k/15))
        for k in range(16)]+[(.139,0,.887)],.021,9)
    B.rod('brass',(0,0,.806),(0,0,.837),.022)
    B.rod('steel',(.139,0,.906),(.139,0,.873),.023)
    n=48;v=[]
    for k in range(19):
        t=k/18
        r=.011+.062*t**.634-.029*exp(-((t-.712)/.126)**2)
        f=[]
        for j in range(n):
            a=tau*j/n
            rr=r*(1+.21*cos(8*a)+.043*sin(3*a))+.007*t*sin(3*a+t*3)
            ang=a+t*1.29
            v.append((rr*cos(ang),rr*sin(ang),.071+.695*t+.037*sin(8*a)*t**6))
            if k:
                p=(k-1)*n+j;q=(k-1)*n+(j+1)%n
                f.append((p,q,q+n,p+n))
        if k:
            B.faces(v[-2*n:],[tuple(i-(k-1)*n for i in q) for q in f],
                    'stripe' if k==17 else 'violet',True)
    B.turn('denim',0,0,.539,[(.047,0),(.043,.012),(.043,.053),(.051,.064)],19)
    B.rod('brass',(0,.039,.57),(0,.055,.57),.009)
    for j in range(8):
        a=j*tau/8+1.29
        B.rod('tin',(.071*cos(a),.071*sin(a),.73),(.086*cos(a),.086*sin(a),.785),.005)
    ob=B.done(pos=UMBRELLA);ob.rotation_euler=(.046,.104,-.057)

def basin_detail():
    # The basin had been swilled out. A shallow sky reflection and a chipped lip.
    M['water']=s._mat(P+'water','#566D74',.066,.518,4,.0014,(2.31,1,.44),var=.45,coat=.57)
    B=Batch('rinse_basins')
    x,y,z,r,h=BASINS[2]
    B.rod('water',(x,y,z+.078),(x,y,z+.082),r*.823,24)
    for k in range(5):
        a=k*.718+.272
        xx=x+cos(a)*r;yy=y+sin(a)*r
        B.rod('iron',(xx,yy,z+h-.011),(xx,yy,z+h+.003),.01)
    for i in (1,2):
        x,y,z,r,h=BASINS[i]
        B.turn('milk' if i==1 else 'ink',x,y,z,[(r*.819,h*.326),(r*.876,h*.511)],20)
        B.turn('fadedblue',x,y,z,[(r*.859,h*.406),(r*.872,h*.467)],20)
    B.done()


# Three different edge repairs. Stay tight to the thresholds, outside STREET pools.

def thresholds():
    rng.seed(THRESHOLD_SEED)
    B=Batch('nosings')
    # Iron tyre strips pinned to the front of the repair shop.
    for k in range(2):
        x=-3.134-k*.856
        y=Y+.229
        w=.58 if k==0 else 1.051
        B.box('iron',x,y+.003,.162,w,.029,.041,(.065,.007,.027))
        B.box('tin',x,y-.026,.18,w,.069,.007,(0,.003,.023))
        for j in range(5):
            u=x+(j-2)*w*.21
            B.rod('steel',(u,y+.004,.154),(u,y+.024+(u-x)*.027,.154),.007,7)
        for j in range(9):
            u=x+U(-w/2+.02,w/2-.02)
            spall(B,'scar',u,y+.019+.027*(u-x),.163,U(.008,.039),.011,0,8)
    # A later patch of brick slips under the dark shop.
    for j in range(9):
        x=1.674+j*.223
        h=U(.059,.074)
        B.box(pick(['scar','clay','scar','stone']),x,Y+.242,.072,.218,.051,h,(0,U(-.014,.014),0))
    # Dressed blocks crowning a few precast flag ends
    for x in (-2.029,-.321,1.141):
        B.box('flag',x,Y+.217,.102,.333,.121,.117,(0,.024,.063))
        B.box('granite',x-.018,Y+.224,.149,.292,.128,.038,(0,.048,.038))
        for j in range(8):
            spall(B,pick(['salt','scar','moss']),x+U(-.143,.128),Y+.292,.098,U(.007,.033),U(.005,.028),.03,8)
    B.done()
    B=Batch('cracks_in_granite')
    for x in (-4.179,-3.853,-2.829,-1.771,-.713,-.183,1.791,2.34):
        y=Y+.241
        B.wire('damp',[(x+U(-.034,.037),y+.006*sin(k),.168-k*.016) for k in range(10)],.005,4)
    # A few edges expose mortar, a wider dark stain directly under the drains.
    for x in PIPE_X[2:5]:
        for j in range(17):
            xx=x+U(-.09,.09)
            spall(B,pick(['moss','scar','damp']),xx,Y+.17,.12,.013,U(.019,.073),0,7)
    B.done()

def footmat():
    """Short cross-laid cane inside the door, scuffed and missing a few lengths."""
    rng.seed(MAT_SEED)
    B=Batch('slatted_mat')
    w=.583
    for xx in (-.213,.015,.221):
        B.box('elm',xx,0,.004,.027,.539,.008)
    for j in range(20):
        if j==6:continue
        yy=(j-9.5)*.028
        x0=-w*.5+U(-.009,.012)
        x1=w*.5+U(-.012,.009)
        if j in (3,11):x0+=.124
        if j==2:x1-=.072
        B.box(pick(['tea_board','tea_board','parcel','Grey_oak']),.5*(x0+x1),yy,.011,x1-x0,.023,.011,
              (U(-.029,.029),.003,U(-.006,.006)))
    for xx in (-.168,.188):
        B.wire('lacquer',[(xx,-.273,.004)]+[(xx+.002*sin(k),-.26+k*.028,.017) for k in range(20)]+[(xx,.279,.004)],.005,4)
    ob=B.done(pos=(-1.048,-8.896,.18));ob.rotation_euler.z=-.093

def market_extras():
    rng.seed(FRUIT_SEED)
    B=Batch('old_crop')
    # A small turned scoop in the garlic, two leaves still on the fruit.
    x,y,z,r,h=BASKETS[4]
    B.turn('fir',x-.044,y+.063,z+h+.036,[(.027,0),(.065,.034),(.069,.049),(.059,.057),(.054,.042),(.019,.015)],12)
    B.rod('tea',(x-.101,y+.067,z+h+.066),(x-.156,y+.131,z+h+.245),.016,9,.024)
    B.rod('brass',(x-.13,y+.101,z+h+.136),(x-.135,y+.106,z+h+.15),.021)
    x,y,z,r,h=BASKETS[2]
    for j in range(5):
        a=pi*.467*j+.219
        xx=x+.13*cos(a);yy=y+.13*sin(a);zz=z+h+.019
        B.wire('dry',[(xx,yy,zz-.064),(xx,yy,zz+.017),(xx+.041,yy-.014,zz+.066)],.005,4)
        for side in (-1,1):
            v=[];f=[];b=a+.91*side
            for k in range(6):
                t=k/5
                p=Vector((xx+.031+t*.107*cos(b),yy-.013+t*.107*sin(b),zz+.054+.028*sin(pi*t)-.042*t*t))
                off=Vector((-.024*sin(b),.024*cos(b),.008))*sin(pi*t)
                v.extend([p-off,p,p+off])
                if k:
                    u=k*3;f.extend([(u-3,u-2,u+1,u),(u-2,u-1,u+2,u+1)])
            B.faces(v,f,pick(['dry','leaf','bud','grass']),True)
    B.done()
    # Parcel stack behind the counter. The jute string follows each packet.
    for j in range(3):
        xx=-1.576+(0,.017,.05)[j]
        yy=-8.958+(.014,-.009,-.031)[j]
        B=Batch('brown_paper_%d'%j)
        B.box(('tea_board','flour','paper')[j],0,0,.055,.285,.209,.11)
        B.box('stripe',0,0,.056,.014,.215,.113)
        B.box('stripe',0,0,.056,.291,.011,.112)
        for side in (-1,1):
            B.box('parcel',side*.12,.105,.042,.032,.009,.088,(0,-.301*side,0))
        ob=B.done(.0035,(xx,yy,.18+j*.111))
        ob.rotation_euler.z=(.157,.052,-.231)[j]



def key_ring():
    # Keys for the folding doors, hanging just below the wooden fuse box.
    x,y,z=.433,Y+.19,1.348
    B=Batch('key_hook')
    B.box('elm',x,y-.056,z,.135,.034,.079,(0,.033,0))
    for dx in (-.046,.046):
        B.rod('brass',(x+dx,y-.048,z),(x+dx,y-.032,z),.008,7)
    B.wire('iron',[(x,y-.036,z),(x,y+.053,z),(x,y+.064,z+.007),
                   (x,y+.065,z+.031)],.008,6)
    B.done()
    B=Batch('shutter_keys')
    wire_ring(B,'steel',0,0,-.038,.044,.004,18,5,.051)
    for i in range(4):
        a=(-.53,-.274,.103,.474)[i]
        m=('tin','brass','iron','brass')[i]
        u=.041*sin(a);v=(i-1.5)*.007
        h=-.037-.043*cos(a)
        wire_ring(B,m,u,v,h-.013,.016,.005,13,5,.046)
        dx=.031*sin(a)
        B.rod(m,(u,v,h-.026),(u+dx,v,h-.097+i*.006),.006,6)
        for k in range(2):
            B.box(m,u+dx+.008,v,h-.095+.006*i+.011*k,.021-.003*k,.009,.008,(0,a*.38,0))
    B.box('label',-.041,-.009,-.123,.039,.011,.084,(0,.331,0))
    B.rod('tin',(-.03,-.011,-.089),(-.03,0,-.089),.005)
    ob=B.done(pos=(x,y+.046,z))
    sway(ob,1,.098,5,.065)
    sway(ob,2,.29,28,-.236)

def wall_fittings():
    # Spent nails and old screw holes. Kept to the jambs within reach.
    B=Batch('unused_hooks')
    for x,z in [(.529,1.098),(.463,1.042),(-2.376,1.87),(-2.343,1.83),(-2.306,1.846),
                (-2.319,.837),(-2.282,.871),(.424,.748)]:
        y=Y+.125
        B.rod('dark',(x,y-.002,z),(x,y+.002,z),.011,7)
        B.rod('tin',(x,y,z),(x+.008,y+.053,z-.015),.0055,6)
        B.rod('iron',(x+.008,y+.047,z-.015),(x+.008,y+.057,z-.015),.01,7)
    B.done()


def back_sill():
    """An old wine pot rooting a cutting against the light, in a short shelf
    nailed just over the rail of the grocer's inner partition."""
    rng.seed(888)
    B=Batch('corner_shelf')
    y=-10.39
    B.box('fir',-1.333,y+.144,1.121,.363,.232,.027,(0,-.009,.005))
    for xx in (-1.505,-1.219):
        B.rod('iron',(xx,y+.039,.957),(xx,y+.238,1.107),.009,6)
        B.box('iron',xx,y+.038,1.026,.028,.042,.172)
        B.rod('brass',(xx,y+.052,.967),(xx,y+.074,.967),.008)
    x,y,z=-1.385,y+.149,1.133
    B.turn('porter',x,y,z,[(.049,0),(.052,.012),(.062,.073),(.059,.091),(.046,.114),
                            (.023,.128),(.022,.153),(.032,.159),(.03,.169),(.021,.17)],16)
    B.turn('ivory',x,y,z,[(.059,.048),(.063,.075),(.062,.084)],16)
    B.turn('brass',x,y,z,[(.022,.144),(.026,.149)],12)
    B.done()
    B=Batch('sweet_potato_cutting')
    for j,(length,dx,e) in enumerate(((.365,.191,-.012),(.307,-.044,.031),(.202,.14,.047))):
        a=U(0,5)
        def point(t):
            return Vector((dx*t**1.3+.032*t*sin(6*t+a),.016*t*cos(7*t)+e*t,
                     length*t+.016*sin(4*t)-.114*(j==2)*t**3))
        B.wire('bud',[point(k/12) for k in range(13)],.0043,4)
        for k in range(4 if j!=2 else 3):
            t=.24+k*.234+U(-.06,.037)
            p=point(t)
            angle=((j+k)%2)*pi+U(-.56,.69)
            d=Vector((cos(angle)*.917,sin(angle),U(.19,.79)))
            side=Vector((-sin(angle),cos(angle),U(-1.21,1.02))).normalized()
            root=p+d*U(.034,.059)
            B.rod('leaf',p,root,.0038,4)
            v=[];f=[]
            length0=U(.074,.137)*(1.24-.44*t)
            for q in range(7):
                u=q/6
                c=root+length0*(d*u+Vector((0,0,.161*sin(pi*u)-.69*u**1.8)))
                w=length0*.379*(.044+sin(pi*u)**.69)*(1.26-.7*u)
                for r in (-1,0,1):
                    v.append(c+w*(r*side+Vector((0,0,.176))*abs(r)-d*.56*(1-u)**5*abs(r)))
                if q:
                    o=q*3
                    f.extend([(o-3,o-2,o+1,o),(o-2,o-1,o+2,o+1)])
            B.faces(v,f,pick(['leaf','shoot','grass','bud']),True)
    ob=B.done(pos=(x,y,z+.149))
    sway(ob,1,.046,13);sway(ob,0,.034,5)
    # Torn remains of a pasted sheet and square cuts of paper holding the split glass.
    B=Batch('sash_mends')
    for xx,zz,w,h,a in ((-1.276,.569,.091,.029,-.88),(-1.337,.505,.079,.022,-.89),
                        (-1.507,1.786,.042,.111,.71),(-1.488,1.777,.029,.053,-.85)):
        B.box('stripe' if zz<1 else 'flax',xx,-10.401,zz,w,.0026,h,(0,a,0))
    B.done()


def shutter_wear(j,w,board):
    """Sun along the leading edges and grooves where the door handle strikes."""
    r=random.Random(640+j)
    for k in range(8):
        u=r.choice((-.403,.39))*w+r.uniform(-.006,.009)
        z=r.uniform(.34,2.012)
        board(r.choice(('Grey_oak','tea_board','ivory','umber')),u,.047,z,
              r.uniform(.004,.014),.003,r.uniform(.02,.095))
    for z in (.28,1.033,2.118):
        for side in (-1,1):
            board('iron',side*w*.288,.048,z,.012,.005,.012)


def shallots():
    """A knocked-over measure of shallots just beyond the grocer's mat.
    Its load rolls to either side of the low wet highlight in the aisle."""
    rng.seed(7993)
    M['skins']=s._mat(P+'shallot_ochre','#B97439',.39,.06,13,.00075,(3,3,.3),'884743',var=.64)
    M['copper']=s._mat(P+'shallot_red','#923C2B',.315,.04,11,.00048,(3,3,.42),'C09B70',var=.71)
    B=Batch('spilt_measure')
    B.turn('stripe',0,0,0,[(.002,.002),(.085,0),(.109,.142),(.113,.163),
                           (.099,.159),(.094,.142),(.073,.017),(.002,.019)],19)
    for j in range(17):
        a=tau*j/17
        B.rod('reed' if j%3 else 'tea',(.084*cos(a),.084*sin(a),.006),(.111*cos(a),.111*sin(a),.158),.0042,4)
    for i in [0,2,3,5,8,9,10]:
        h=.016*i+.005;r=.085+.166*h
        B.turn('reed' if i not in (3,8,9) else 'tea',0,0,0,[(r,h-.005),(r+.004,h+.005),(r-.004,h+.008)],17)
    ob=B.done(pos=(-1.298,-7.675,.2654))
    ob.rotation_euler=Vector((.75,.618,.17)).to_track_quat('Z','Y').to_euler()
    B=Batch('spilt_shallots')
    for j,(x,y) in enumerate([(-1.252,-7.462),(-1.067,-7.568),(-1.212,-7.442),(-1.284,-7.478),
                           (-1.341,-7.526),(-1.136,-7.428),(-1.044,-7.481),(-1.043,-7.711),
                           (-.902,-7.625),(-.837,-7.478),(-.928,-7.424),(-1.435,-7.489),(-1.491,-7.421)]):
        r=U(.025,.039)
        start=len(B.v)
        B.turn(pick(['skins','copper','label','skins']),0,0,0,
                [(r*.21,-.91*r),(.76*r,-.705*r),(r,-.15*r),(.79*r,.547*r),
                (.258*r,1.016*r),(.171*r,1.39*r)],7)
        B.rod('dry',(0,0,r*1.13),(r*.12,r*.35,r*U(1.44,2.01)),.008,4,.002)
        B.rod('flax',(0,0,-r*.81),(-r*.11,0,-1.08*r),.008,5,.006)
        rot=Euler((U(-.61,.58),U(.51,1.97),U(-pi,pi))).to_matrix()
        pts=[rot@Vector(p) for p in B.v[start:]]
        origin=Vector((x,y,.179-min(pt.z for pt in pts)))
        B.v[start:]=[p+origin for p in pts]
    B.done()


def tea_break():
    """A thermos, enamel cup and a wrapped parcel ride in the open basket
    on the higher of the two packing cases at the half shut door."""
    M['persimmon']=s._mat(P+'thermos_lacquer','#C4532B',.267,.19,11,.0013,(2,1,.5),'84492B',.36,.59)
    B=Batch('hot_flask')
    x,y,z=1.383,-7.723,.981
    B.turn('persimmon',x,y,z,[(.076,0),(.078,.245),(.071,.26),(.044,.294),(.044,.328)],18)
    for h,r,m in ((.078,.077,'brass'),(.223,.078,'milk'),(.239,.079,'brass'),(.306,.048,'tin')):
        B.turn(m,x,y,z,[(r,h), (r+.003,h+.004), (r+.002,h+.012)],18)
    B.turn('milk',x,y,z,[(.053,.314),(.052,.363),(.047,.374),(.003,.374)],16)
    B.turn('ink',x,y,z,[(.054,.322),(.054,.332)],16)
    # Cream petals stencilled directly on the shell.
    for j in range(5):
        a=j*tau/5
        B.box('buff',x+.022*cos(a),y+.077,z+.151+.026*sin(a),.044,.006,.018,
               (0,-a,-.243*cos(a)))
    B.wire('oiled_straw',[(x+.063+dx,y,z+dz) for dx,dz in
         [(0,.254),(.024,.259),(.061,.24),(.071,.192),(.062,.13),(.024,.075),(.009,.074)]],.014,6)
    B.rod('brass',(x+.068,y,z+.226),(x+.086,y,z+.226),.014)
    x,y=1.239,-7.681
    B.turn('milk',x,y,z,[(.045,.005),(.057,.011),(.061,.125),(.057,.129),(.053,.12),(.051,.019),(.001,.021)],16)
    for zz in (.086,.119):
        B.turn('marine',x,y,z,[(.062,zz),(.062,zz+.009)],16)
    B.wire('milk',[(x-.049-.045*sin(j*pi/9),y+.012*sin(j*pi/9),z+.074+.036*cos(j*pi/9)) for j in range(10)],.007,5)
    B.box('paper',1.257,-7.809,1.062,.098,.039,.165,(.147,.093,.217))
    B.box('madder',1.257,-7.816,1.113,.102,.055,.018,(.147,.093,.217))
    B.done()
    # Tyre pump standing with the broom, tube curled back over the handle.
    B=Batch('hand_pump')
    B.rod('tin',(0,0,.017),(0,0,.492),.032,10)
    B.rod('seal',(0,0,.092),(0,0,.389),.033,10)
    for zz in (.011,.386,.471):B.rod('brass',(0,0,zz),(0,0,zz+.018),.035,9)
    B.rod('steel',(0,0,.475),(0,0,.724),.011)
    B.rod('tea',(-.125,0,.728),(.122,0,.728),.023,10)
    for xx in (-.123,.108):B.rod('reed',(xx,0,.728),(xx+.014,0,.728),.025,9)
    B.box('iron',0,0,.008,.178,.087,.016)
    B.wire('dark',[(0,0,.048),(.052,.01,.052),(.081,.011,.116),(.108,.016,.42),
        (.093,.011,.724),(.081,-.021,.762),(.06,-.029,.764),(.058,-.045,.731),
        (.057,-.047,.543),(.05,-.048,.496)],.009)
    B.rod('brass',(.05,-.048,.503),(.029,-.048,.441),.013)
    ob=B.done(pos=(1.638,-7.449,.19));ob.rotation_euler=(.168,.098,-.184)


def wedged_boxes():
    # Packing cases rock on a split slat. Rotate the load, straps and napkin
    # together, even where a piece was built directly at world coordinates.
    for i,tilt,names in ((5,.071,['split_bamboo_basket_6','hot_flask']),
                         (1,-.066,['split_bamboo_basket_0','rattan_bindings_0','caught_sack','stock_basket_0'])):
        x,y,z,w,d,h,a=CRATES[i]
        root=s._obj(P+'wedged_%d'%i,None,(x,y,z),ZERO,None,C)
        for name in ['citrus_crate_%d'%i,'battens_%d'%i]+names:
            ob=C.objects[P+name]
            ob.parent=root
            ob.location-=Vector((x,y,z))
        root.rotation_euler.y=tilt
        root.location.z+=abs(tilt)*w*.44
        B=Batch('split_wedge_%d'%i)
        side=-1 if tilt>0 else 1
        for k in (0,1):
            B.box('warmwood' if k else 'parcel',x+side*w*.323,y+.01,z+.008+.015*k,.093,d*.72,.016,a+.11*k)
        B.done()


def bottle_wrap(B,x,y,z,h,r,f,ratio):
    """Cut borders, gummed seals and mismatched foil on condiment bottles.
    Only the facing part is needed. Keep a gap at the join in the paper."""
    seed=int(abs(4999*x+237*y+852*z))
    color=['seal','flour','sage','fadedblue','seal','yellow','label'][seed%7]
    def strip(mat,lo,hi,rad,ang,off,n=7):
        v=[]
        for j in range(n+1):
            u=j/n
            a=ang*(u-.5)+off
            d=.018*sin(a+seed)
            for zz in (lo,hi):
                v.append((x+rad*sin(a),y+rad*cos(a),z+(zz+d)*h))
        B.faces(v,[(2*i,2*i+2,2*i+3,2*i+1) for i in range(n)],mat,True)
    w=1.6+.73*cos(seed)
    off=.57*sin(seed*3.84)
    a=.162+.046*cos(seed)
    b=f-.066
    if seed%5!=1:
        strip('milk' if seed%3 else 'paper',a,b,r+.0021,w+.236,off)
        strip(color,a+.033,b-.031,r+.0035,w,off)
        if seed%3==2:
            strip('paper',a+.037,b-.032,r+.0041,.453,off,3)
    if seed%3!=1:
        B.turn(color,x,y,z,[(r*ratio+.003,h*.889),(r*ratio+.007,h*.942),
                          (r*ratio+.005,h*.99)],9)
        B.turn('buff',x,y,z,[(r*ratio+.005,h*.862),(r*ratio+.006,h*.894)],9)


def shop_stock():
    rng.seed(603)
    # A fallen tea tin lodged in the space in the middle of the shelf.
    B=Batch('dropped_tin')
    B.rod('label',(-.004,0,0),(.131,0,0),.043,12)
    for xx in (.0,.081,.13):
        B.rod('steel' if xx!=.081 else 'paper',(xx-.006,0,0),(xx+.003,0,0),.044,12)
    B.rod('paper',(.023,0,0),(.059,0,0),.044,12)
    ob=B.done(pos=(-.387,-8.405,1.3659));ob.rotation_euler.z=.69
    # One stack of invoices and two cloth-wrapped rolls of brown paper.
    B=Batch('wrapping_paper')
    for k in range(3):
        m=('paper','label','flour')[k]
        B.box(m,-1.465+.008*k,-9.191-.005*k,1.036+k*.013,.138,.079,.013,.074-.09*k)
    for xx,yy,z,h in ((-2.742,-7.771,.786,.336),(-2.762,-7.846,.786,.271)):
        B.turn('paper',xx,yy,z,[(.028,0),(.035,h),(.026,h+.005),(.026,.48*h)],11)
        B.turn('seal' if h>.31 else 'ink',xx,yy,z,[(.037,h*.49),(.036,h*.59)],11)
    B.done()
    # Oblique stock slips pinned along the front sash. No lettering.
    B=Batch('rice_slips')
    for x,y,z,w,h,a in ((-.477,-8.229,1.358,.094,.068,.169),(.018,-8.228,1.359,.107,.05,-.124),
                        (-.558,-7.928,.941,.082,.055,.036),(-1.687,-9.128,.934,.114,.08,-.214),
                        (1.245,-7.532,.362,.173,.085,-.116)):
        B.box('flour',x,y,z,w,.005,h,(.081,a,0))
        B.box('madder',x-.006,y+.003,z,w*.62,.003,.011,(.081,a,0))
        B.rod('iron',(x,y-.018,z+h*.32),(x,y+.008,z+h*.32),.006,5)
    B.done()


def cane_tips(B,start,end,r,j,i):
    """Joints and peeled ends on the short sections of cut cane. A few
    narrow leaves still cling to the sheath along the outside."""
    start,end=Vector(start),Vector(end)
    delta=end-start
    u=delta.normalized()
    B.rod('flax',end-u*.003,end+u*.004,r*.91,6)
    for f in (.38,.745):
        v=start+delta*(f+.018*cos(j))
        B.rod('stripe' if j%3 else 'bud',v-u*.006,v+u*.005,r*1.104,6)
    if j%4==1 and r>.014:
        a=j*4.161
        for l in range(2):
            a+=2.79
            away=Vector((cos(a),sin(a),0))
            side=Vector((-sin(a),cos(a),.37))
            v=[];faces=[]
            for k in range(7):
                t=k/6
                mid=start+.75*delta+(.179+.04*sin(j))*t*(away*t*.937+Vector((0,0,1.76-1.413*t)))
                width=.026*(.028+sin(pi*t)**.59)
                v.extend((mid-width*side,mid+Vector((0,0,.007)),mid+width*side))
                if k:
                    q=3*k
                    faces.extend([(q-3,q-2,q+1,q),(q-2,q-1,q+2,q+1)])
            B.faces(v,faces,('dry','grass','shoot','bud')[(j//4+l+i)%4],True)


def stoneware_repair():
    """A pot wound with copper wire and a long crack catching a salt crust."""
    x,y,z,r,h,_=PLANTS[0]
    B=Batch('tied_pot')
    for t in (.3,.36,.772):
        R=(.734+.215*t)*r
        B.turn('brass',x,y,z+h*t,[(R,-.004),(R+.002,.0),(R,.004)],14)
    pts=[]
    for q,a in enumerate((1.39,1.48,1.33,1.5,1.53,1.31,1.52,1.66,1.77)):
        t=(1,.925,.878,.84,.751,.596,.452,.36,.2)[q]
        R=(1.006 if t>.87 else .73+.21*t)*r
        pts.append((x+cos(a)*R,y+sin(a)*R,z+t*h))
    B.wire('salt',[(a+.006,b-.001,c) for a,b,c in pts],.0055,4)
    B.wire('dark',pts,.005,4)
    for q in range(8):
        xx=x+U(-.065,.056)
        spall(B,'salt' if q%2 else 'clay',xx,y+sqrt(r*r-(xx-x)**2)-.001,z+h-.009,
              U(.007,.014),U(.004,.017),n=7)
    B.done()


def soaked_canvas(mat):
    """Use the undeformed canvas for weave and stains. A second mesh
    attribute follows the folded hems where moisture climbs the cloth."""
    nt=mat.node_tree; node=nt.nodes.new; link=nt.links.new
    bs=nt.nodes.get('Principled BSDF')
    tc=next(n for n in nt.nodes if n.type=='TEX_COORD')
    old=list(tc.outputs['Object'].links)
    rest=node('ShaderNodeAttribute');rest.attribute_name=P+'dry_coordinates'
    rest.location=(-1370,460)
    blend=node('ShaderNodeMixRGB');blend.location=(-1090,680)
    link(rest.outputs['Alpha'],blend.inputs[0])
    link(tc.outputs['Object'],blend.inputs[1])
    link(rest.outputs['Vector'],blend.inputs[2])
    for wire in old:link(blend.outputs[0],wire.to_socket)
    wet=node('ShaderNodeAttribute');wet.attribute_name=P+'soaked'
    wet.location=(-743,-653)
    rgb=node('ShaderNodeMixRGB');rgb.blend_type='MULTIPLY'
    rgb.location=(-144,456)
    rgb.inputs[2].default_value=(.273,.346,.394,1)
    link(wet.outputs['Fac'],rgb.inputs[0])
    link(bs.inputs['Base Color'].links[0].from_socket,rgb.inputs[1])
    link(rgb.outputs[0],bs.inputs['Base Color'])
    r=node('ShaderNodeMixRGB');r.location=(-103,-468)
    link(wet.outputs['Fac'],r.inputs[0])
    link(bs.inputs['Roughness'].links[0].from_socket,r.inputs[1])
    r.inputs[2].default_value=(.137,.137,.137,1)
    link(r.outputs[0],bs.inputs['Roughness'])


def stain_hems(ob,name,nx,ny):
    me=ob.data
    pts=me.attributes.new(P+'dry_coordinates','FLOAT_VECTOR','POINT')
    pts.data.foreach_set('vector',[f for vert in me.vertices for f in vert.co])
    if not name.startswith('wet_valance_'):return
    i=int(name[-1])
    weight=[]
    for k in range(ny+1):
        for j in range(nx+1):
            cap=.118+.061*sin(1.471*j+i)+.046*cos(j*.268)
            streak=0.
            for c in drip_sites(i):
                streak+=exp(-((j-c)/1.62)**2)*(.36+.12*cos(c))
            depth=max(.012,cap+streak)
            wet=max(0.,1-(1-k/ny)/depth)**.647
            wet+=.19*(1+cos(.78*j+i))*exp(-k*.48)
            weight.append(min(1,wet))
    weight.extend([.94]*(len(me.vertices)-len(weight)))
    me.attributes.new(P+'soaked','FLOAT','POINT').data.foreach_set('value',weight)


def drip_sites(i):
    return {3:(4,9,17,28,35,44,53,68,74,86,93),4:(3,6,14,25,31,42)}.get(i,())


def shed_water(i,hem):
    """Pendant beads fed by the wet binding. Sample the actual shape-key
    spline for the release point. No handler, simulation or motion drivers."""
    sites=drip_sites(i)
    if not sites:return
    r=random.Random(439+i)
    profiles=[(.16,.003),(.68,-.001),(1,-.006),(.68,-.01),(.15,-.011)]
    block=hem.data.shape_keys.key_blocks
    drops=[]
    for j in sites:
        anchors=[k.data[12*97+j].co.copy() for k in block]
        release=[-r.randint(18,34)]
        while release[-1]<155:release.append(release[-1]+r.randint(10,36))
        drops.append((release,anchors,r.uniform(.003,.0052)))
    def at(pts,t):
        a=(t+7)/8
        k=int(a)
        u=a-k
        p,q,b,c=[pts[min(len(pts)-1,max(0,n))] for n in (k-1,k,k+1,k+2)]
        return q+.5*u*((b-p)+u*(2*p-5*q+4*b-c+u*(-p+3*q-3*b+c)))
    def positions(t):
        points=[]
        for releases,pts,radius in drops:
            off=next((k for k,v in enumerate(releases) if v>t),1)
            # Alternate tracks leave a whole frame at zero size before
            # each reset. No streak flies back up through a motion-blur sample.
            for slot in range(3):
                if slot:
                    k=off-1
                    if k%2!=slot-1:k-=1
                    fr=releases[k] if k>=0 else -30
                    dt=(t-fr)/24
                    if dt<.76 and fr>=-6:
                        pos=at(pts,fr)
                        vel=(at(pts,fr+1)-at(pts,fr-1))*3.6
                        pos+=Vector((.147+vel.x,.047+vel.y,vel.z-4.905*dt))*dt
                        pos.y=min(pos.y,-6.262)
                        gain=min(1.,max(0.,pos.z*4))
                        pos.z=max(.03,pos.z)
                        tall=1.1+.49*dt
                    else:
                        pos=at(pts,t)
                        gain=0.;tall=1.
                else:
                    pos=at(pts,t)
                    gain=min(1,(t-releases[off-1])*.093)**.48
                    tall=1.14+.49*exp(-.52*(releases[off]-t))
                for width,h in profiles:
                    for j in range(5):
                        a=j*tau/5
                        points.append(pos+gain*Vector((radius*width*sin(a),radius*width*cos(a),h*tall-.004)))
        return points
    f=[]
    for k in range(3*len(sites)):
        for g in range(4):
            for j in range(5):
                a=k*25+g*5+j;b=k*25+g*5+(j+1)%5
                f.append((a,b,b+5,a+5))
    B=Batch('runoff_%d'%i)
    B.faces(positions(-1),f,'runoff',True)
    ob=B.done()
    basis=ob.shape_key_add(name='Basis',from_mix=False)
    keys=ob.data.shape_keys;keys.name=P+'runoff_%d'%i;keys.use_relative=False
    basis.interpolation='KEY_LINEAR'
    for t in range(0,123):
        key=ob.shape_key_add(name='drop_%d'%t,from_mix=False)
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set('co',[v for p in positions(t) for v in p])
    for t,val in ((-1,0),(122,key.frame)):
        keys.eval_time=val; keys.keyframe_insert('eval_time',frame=t)
    action=keys.animation_data.action;action.name=P+'drip_%d'%i
    for p in action.fcurves[0].keyframe_points:p.interpolation='LINEAR'


def shadows_in_glass():
    """Soft penumbrae in cast and oiled glass. Project from the inside room
    onto the back of a bank of lights. Darken just inside the putty, and
    let it run further down from the top corners. Packed, no external file."""
    import numpy as np
    nx,nz=512,768
    X=(np.arange(nx,dtype=np.float32)+.5)*1.424/nx-.712
    Z=(np.arange(nz,dtype=np.float32)[:,None]+.5)*2.265/nz+.3525
    for i,key in ((3,'warm'),(2,'cool')):
        rng_np=np.random.default_rng(881+i)
        value=np.ones((nz,nx),np.float32)
        def smooth(t,radius):
            return .5+.5*np.tanh(t/radius)
        def box(x,z,w,h,blur=.023,shadow=.44,dx=0):
            alpha=smooth(w*.5-abs(X-x+dx*(Z-z)),blur)*smooth(h*.5-abs(Z-z),blur)
            value[:]*=1-shadow*alpha
        def disk(x,z,w,h,blur=.18,shadow=.51):
            value[:]*=1-shadow*smooth(1-((X-x)/w)**2-((Z-z)/h)**2,blur)
        # A distant room seen only in diffuse transmission. Behind the
        # cutting, leave the brightest part of the panel open.
        if i==3:
            box(-.271,.757,1.018,.062,.022,.43,-.015)
            for u,v,h in ((-.611,.125,.297),(-.458,.118,.232),(-.279,.167,.181),(-.041,.127,.316)):
                box(u,.77+h*.428,v,h*.855,.016,.43)
                disk(u,.77+.798*h,.49*v,h*.199,.46,.36)
                box(u,.77+h*.978,v*.451,h*.297,.018,.376,.055)
            box(-.687,1.581,.31,.045,.05,.438)
            box(-.653,1.297,.18,.534,.058,.5,.216)
            box(-.48,1.967,.493,.039,.035,.37)
            box(-.124,2.39,.024,.612,.018,.514)
            disk(-.119,2.072,.088,.049,.51,.53)
            box(.281,1.533,.048,2.283,.061,.401,-.011)
            box(.426,1.517,.739,.05,.038,.49)
            box(.241,1.624,.18,.196,.032,.48,-.118)
            box(.451,1.681,.164,.295,.037,.342,.016)
        else:
            for u,v,w,h in ((-.45,1.12,.68,.067),(-.396,1.739,.71,.059),
                            (-.137,1.397,.043,1.94),(-.545,1.408,.124,.512),
                            (-.25,1.27,.201,.237),(.415,1.828,.078,1.67)):
                box(u,v,w,h,.029,.52,.014)
            disk(-.303,1.449,.111,.115,.46,.55)
            disk(-.303,1.449,.076,.081,.41,-.87)
            box(.445,1.459,.525,.098,.07,.432)
            box(.419,1.721,.295,.422,.063,.41,-.132)
        # Raised grime, cold putty and runnels at the pane corners.
        xedge=.178-np.abs(np.mod(X,.356)-.178)
        zedge=.3775-np.abs(np.mod(Z-.3525,.755)-.3775)
        runs=(.56+.25*np.cos(X*151)+.17*np.cos(X*345+Z*3.953)+.13*np.sin(X*539+Z*9.86))
        value*=1-.523*np.exp(-xedge/.027-zedge/.145)-.183*np.exp(-zedge/.043)-.19*runs*np.exp(-xedge/.039)
        value+=rng_np.normal(0,.027,(nz,nx)).astype(np.float32)
        rgba=np.ones((nz,nx,4),np.float32)
        rgba[:,:,:3]=np.clip(value[...,None],.118,1)
        img=bpy.data.images.new(P+'frosted_'+key,nx,nz,alpha=True)
        img.colorspace_settings.name='Non-Color'
        img.pixels.foreach_set(rgba.ravel())
        img.update();img.pack()
        nt=M[key].node_tree;n=nt.nodes.new;link=nt.links.new
        bs=nt.nodes['Principled BSDF']
        geo=next(a for a in nt.nodes if a.type=='NEW_GEOMETRY')
        x0=survey(i)[2]+.1-.712
        sep=n('ShaderNodeSeparateXYZ');sep.location=(-1216,1032)
        link(geo.outputs['Position'],sep.inputs[0])
        combine=n('ShaderNodeCombineXYZ');combine.location=(-1012,1032)
        link(sep.outputs[0],combine.inputs[0]);link(sep.outputs[2],combine.inputs[1])
        uv=n('ShaderNodeVectorMath');uv.operation='MULTIPLY_ADD'
        uv.inputs[1].default_value=(1/1.424,1/2.265,0)
        uv.inputs[2].default_value=(-x0/1.424,-.3525/2.265,0)
        uv.location=(-801,1032);link(combine.outputs[0],uv.inputs[0])
        tex=n('ShaderNodeTexImage');tex.image=img;tex.extension='EXTEND'
        tex.location=(-549,1039);link(uv.outputs[0],tex.inputs[0])
        mask=n('ShaderNodeMixRGB');mask.blend_type='MULTIPLY';mask.location=(-179,954)
        mask.inputs[0].default_value=1
        link(bs.inputs['Emission Color'].links[0].from_socket,mask.inputs[1])
        link(tex.outputs[0],mask.inputs[2])
        link(mask.outputs[0],bs.inputs['Emission Color'])


def pane_damage():
    # Pressed cardboard held in the repairer's sash with two short battens.
    B=Batch('cardboard')
    i=2
    x=survey(i)[2]+.1+.534;y=FRONTS[i]-2.476;z=1.485
    B.box('parcel',x,y,z,.322,.006,.708)
    for side in (-1,1):
        B.box('tea',x,y+.013,z+side*.215,.359,.018,.038,(0,.06*side,0))
        B.box('paper',x+.103*side,y+.007,z-.023,.044,.005,.68,(0,.038,0))
    B.done()
    # Three rays radiate from one impact in the lower grocer's light.
    B=Batch('glazier_marks')
    y=FRONTS[3]-2.478
    for profile in [[(-1.216,.642),(-1.241,.598),(-1.307,.572),(-1.345,.51),(-1.415,.472),(-1.491,.381)],
                    [(-1.307,.572),(-1.383,.629),(-1.425,.688),(-1.468,.766),(-1.486,.781)],
                    [(-1.415,.472),(-1.467,.48),(-1.543,.519)]]:
        B.wire('umber',[(x,y,z) for x,z in profile],.0037,4)
    B.done()


def supply_repairs():
    """Rubber scraps, bungied with a strip of sacking around a split downpipe.
    Splices loop down from a pair of recent service wires and up to insulators."""
    rng.seed(2558)
    M['gasket']=s._mat(P+'bandage','847263',.373,0,17,.00046,(1,1,2),'4A4543',.24,.63)
    M['rubber']=s._mat(P+'tire_rubber','282526',.327,0,6,.00046,(1,1,.49),'4F4639',.15,.54)
    B=Batch('patch_pipe')
    x,y=-2.473,Y+.211
    for j in range(6):
        v=[];f=[]
        for k in range(18):
            a=tau*k/17
            R=.068+.0017*cos(j+a*3)
            for h in (0,.031):
                v.append((x+R*cos(a),y+R*sin(a),1.052+.026*j+.004*sin(2*a)+.018*cos(a+.39*j)+h))
            if k:f.append((2*k-2,2*k,2*k+1,2*k-1))
        B.faces(v,f,'gasket' if j in (1,4,5) else 'rubber',True)
    for z in (1.075,1.194):
        B.wire('brass',[(x+.071*cos(k*tau/17),y+.071*sin(k*tau/17),z+.014*sin(k*tau/17+.37)) for k in range(19)],.004,4)
    B.wire('gasket',[(x+.008,y+.066,1.198),(x-.034,y+.084,1.181),
                      (x-.052,y+.086,1.12),(x-.087,y+.063,1.044)],.012,4)
    B.done()
    B=Batch('splice_and_tie')
    for i,(x,z,sgn) in enumerate(((.475,2.011,1),(-2.318,1.64,-1),(.4,1.652,-1))):
        y=Y+.204
        pts=[]
        for j in range(24):
            a=j*tau/20.5
            pts.append((x+.066*sin(a)*sgn,y+.057+.023*cos(a)+.02*j/23,z+.118-.138*cos(a)))
        B.rod('dark',(x,y+.005,z-.022),pts[0],.008)
        B.rod('dark',pts[-1],(x+.112*sgn,y-.079,z+.302),.008)
        B.wire('rubber',pts,.0075)
        for k in (3,4,5,6):
            B.rod('gasket' if k==3 else 'tin' if k==5 else 'dark',pts[k],pts[k+1],.014,6)
        for a in (.36,.56):
            p=(x+sgn*.108,y-.044,z+.304)
            B.rod('dark',(p[0],Y+.12,p[2]),p,.018)
            B.rod('milk',(p[0],p[1]+a*.058,p[2]),(p[0],p[1]+a*.058+.009,p[2]),.024,8)
        B.rod('dark',p,(p[0],p[1]+.042,p[2]),.016)
    B.done()


def splashed_stone():
    """Rain splashes darken the lower plinths. Lime bleaches above the
    high waterline and moss takes hold at the open joints under the pipe."""
    rng.seed(1813)
    B=Batch('tide_mark')
    for i,x in enumerate(EDGES[2:6]):
        y=Y+.166
        v=[];f=[]
        for j in range(28):
            xx=x+.0116*(j-13.5)
            z=.179+.076*cos(19*xx+i)+.049*sin(xx*43)+.008*cos(j)+U(-.037,.037)
            v.extend(((xx,y,.014),(xx,y+.0006,z),(xx,y+.001,z+U(.002,.019))))
            if j:
                o=j*3
                f.append((o-3,o,o+1,o-2))
        B.faces(v,f,'soaked_stone')
        for j in range(27):
            o=j*3
            if j%8!=1:B.faces([v[o+1],v[o+4],v[o+5],v[o+2]],[(0,1,2,3)],pick(('moss','damp','scar','flag')))
        for j in range(12):
            xx=x+U(-.12,.12)
            spall(B,pick(['soaked_stone','moss','scar']),xx,y+.0029,.114,
                  U(.005,.029),U(.054,.131),.068,9)
        # Vertical weeps under the two box fixings and corroded pipe straps.
        for j in range(7):
            xx=x+U(-.077,.101)
            spall(B,pick(['stone','soaked_stone','damp']),xx,Y+.1279,U(.642,.849),
                  U(.003,.014),U(.051,.239),.041,8)
    B.done()
    B=Batch('crack_weeds')
    for x,y in ((.551,Y+.173),(.362,Y+.192),(-2.426,Y+.189),(-2.27,Y+.178)):
        for j in range(13):
            a=U(.11,3.02)
            scale=U(.046,.137)
            p=Vector((x+U(-.037,.041),y,.004))
            tip=Vector((cos(a)*U(.27,.83),sin(a)*U(.13,.87),U(.52,1.13)))*scale
            side=.009*Vector((sin(a),-cos(a),.3))
            v=[p]
            for t in (.34,.68,.86):
                c=p+t*tip+Vector((0,0,.021*sin(t*pi)))
                v.extend([c-side,c+side])
            v.append(p+tip)
            B.faces(v,[(0,1,2),(1,3,4,2),(3,5,6,4),(5,7,6)],pick(('moss','shoot','bud','leaf','dry')),True)
    B.done()


def worn_edges(B,i,j,count):
    """Loss of the outer edge exposes the lighter aggregate."""
    if i not in (2,3,4):return
    first=len(B.mi)-(count*9+2)
    vertices=B.v[-9*(count+1):]
    rand=random.Random(3391+i*5+j)
    for k in range(count):
        z=vertices[9*k+4][2]
        if z<.155:
            for q in (3,4):
                B.mi[first+9*k+q]=B.mats.setdefault(rand.choice(('granite','scar','salt')),len(B.mats))


def stone_drips(ob):
    """Edge regions that get wet are wider high up where the water rounds the
    lip. Marry the patchy water film to the irregular aggregate grain."""
    me=ob.data
    attr=me.attributes.new(P+'wet_ends','FLOAT','POINT')
    pts=[]
    rng_local=random.Random(5217)
    marks=[]
    for i in (2,3,4):
        a,b,*other=survey(i)
        for j in range(16):
            marks.append((rng_local.uniform(a+.06,b-.06),rng_local.uniform(.016,.063),rng_local.uniform(.63,1)))
    for vert in me.vertices:
        x,y,z=vert.co
        if x<EDGES[2] or x>EDGES[5]:
            pts.append(0.)
            continue
        width=.51+.5*min(1.0,z/.153)
        dx=.015*sin(8*x+z*21)+.013*sin(79*x-23*z)
        w=max(0.,max(opacity*(1-abs(x+dx-c)/(width*spread)) for c,spread,opacity in marks))
        pts.append(max(w,min(1,max(0,(.049-z)*12))))
    attr.data.foreach_set('value',pts)
    for mat in ('flag','granite'):
        nt=M[mat].node_tree;link=nt.links.new;n=nt.nodes.new
        bs=nt.nodes.get('Principled BSDF')
        wet=n('ShaderNodeAttribute');wet.attribute_name=P+'wet_ends';wet.location=(-1192,-712)
        grit=next(q for q in nt.nodes if q.type=='TEX_NOISE' and q.inputs['Scale'].default_value>30)
        val=n('ShaderNodeMath');val.operation='MULTIPLY';val.location=(-964,-792)
        link(wet.outputs['Fac'],val.inputs[0]);link(grit.outputs['Fac'],val.inputs[1])
        ramp=n('ShaderNodeMapRange');ramp.location=(-732,-843)
        ramp.inputs['From Min'].default_value=.046
        ramp.inputs['From Max'].default_value=.354
        link(val.outputs[0],ramp.inputs[0])
        for k,col in enumerate(((.281,.319,.272,1),(.153,.153,.153,1))):
            socket=bs.inputs['Base Color' if k==0 else 'Roughness']
            old=socket.links[0].from_socket
            node=n('ShaderNodeMixRGB')
            node.location=(-321,-813-k*286)
            if not k:node.blend_type='MULTIPLY'
            link(ramp.outputs[0],node.inputs[0]);link(old,node.inputs[1])
            node.inputs[2].default_value=col
            link(node.outputs[0],socket)


def repair_wall():
    """Small board cantilevered off the side wall. Common bench tools seen
    through the fan cage when the camera glides past the sign."""
    B=Batch('tool_board')
    x,y,z=-4.568,-9.32,1.65
    B.box('warmwood',x,y,z,.698,.041,.499,(.014,.023,0))
    for u in (-.31,.313):
        B.box('tea',x+u,y-.042,z,.043,.062,.581)
        B.rod('iron',(x+u,y-.037,z+.263),(x+u,y-.051,3.101),.008)
        for dz in (-.21,.216):B.rod('steel',(x+u,y+.019,z+dz),(x+u,y+.03,z+dz),.011,6)
    for h in (-.217,.161):
        B.box('elm',x,y+.034,z+h,.688,.023,.049,(0,.023,0))
    for j in range(12):
        xx=x-.253+j*.049
        B.rod('steel',(xx,y+.044,z+.161),(xx,y+.093,z+.165),.005)
        B.rod('iron',(xx,y+.091,z+.161),(xx,y+.096,z+.17),.007)
    B.done()
    B=Batch('side_cutters')
    # Two pairs of insulated pliers resting across pegs by their jaws.
    for j,xx in enumerate((x-.205,x-.062)):
        z0=z+.106
        for sign in (-1,1):
            pts=[(xx+.018*sign,y+.063,z0+.092),(xx+.017*sign,y+.063,z0+.04),
                 (xx,y+.07,z0),(xx+.032*sign,y+.067,z0-.031),(xx+.053*sign,y+.062,z0-.154)]
            B.wire('steel',pts,.011,6)
            B.rod('seal' if j==0 else 'ink',pts[-2],pts[-1],.017,8,.021)
        B.rod('brass',(xx,y+.047,z0),(xx,y+.088,z0),.018,9)
    # Three cranked spanners.
    for j in range(3):
        xx=x+.041+.098*j
        h=.281-.043*j
        a=(.037,.132,-.184)[j]
        end=(xx+h*sin(a),y+.063,z+.157-h*cos(a))
        wire_ring(B,'steel',xx,y+.063,z+.163,.021,.009,14,5)
        B.rod('tin',(xx,y+.063,z+.144),end,.014,6,.011)
        ex,ey,ez=end
        B.wire('steel',[(ex+.021*cos(t),ey,ez+.022*sin(t)-.018)
                   for t in [2.61-j0*pi*.49/4 for j0 in range(8)]],.01,5)
    B.done()
    B=Batch('parts_cups')
    for j in range(2):
        xx=-4.239-.169*j
        yy=-8.247+.028*j
        B.turn('sage' if j else 'label',xx,yy,.936,[(.066,0),(.067,.092),(.057,.093),(.058,.044),(.001,.041)],12)
        B.turn('steel',xx,yy,.936,[(.069,.081),(.068,.096),(.065,.098)],12)
        for q in range(6):
            u=xx+.036*cos(q*2.4)
            v=yy+.035*sin(q*2.4)
            B.rod('brass' if q%3 else 'tin',(u,v,.977),(u+.013*sin(q*8),v,.998+.062*cos(q*.73)**2),.008,5)
    # Spring clip pinches the folded sheet to the rolled metal edging.
    B.wire('steel',[(-4.063,-8.178,.938),(-4.063,-8.146,.942),
            (-4.063,-8.134,.93),(-4.063,-8.136,.908),(-4.063,-8.153,.903)],.005,6)
    B.rod('brass',(-4.078,-8.142,.923),(-4.049,-8.142,.923),.009,8)
    B.done()
    def overhang(u,v,t):
        dx=(u-.5)*.177
        f=min(1,v/.4)
        turn=max(0,(v-.4)/.6)
        return (-4.03+dx-.039*v,-8.181+.033*f+.024*sin(pi*turn)+.035*turn+.009*sin(8*u+v+t*.127)*turn,
                .9356-.184*turn-.027*turn*u+.009*turn*sin(3*u+t*.165))
    skin('parts_list',14,18,overhang,lambda j,k:'flax' if j!=1 else 'stripe')


def strap_leaves():
    """A few long waxy leaves overhanging the wound pot. A yellow central
    stripe and a sparse spray of spent florets show against the shutter."""
    rng.seed(219)
    x,y,z,r,h,_=PLANTS[0]
    B=Batch('variegated_leaves')
    M['variegation']=s._mat(P+'variegation','A69C56',.361,.012,11,.00043,(1,2,.3),'586033',.36,.37)
    for j in range(12):
        a=U(.28,2.48)
        length=U(.19,.38)
        dr=Vector((.62*cos(a),sin(a)*.61,0))
        side=Vector((-sin(a),cos(a),.38))
        reach=U(.94,1.47)
        v=[]
        for k in range(10):
            t=k/9
            c=dr*(.042+length*(t**1.18)) + Vector((0,0,length*t*(reach-.76*t**2)-.022))
            wid=.023*(sin(pi*t)**.59+.012)
            for u in [-1,-.23,.13,1]:
                v.append(c+wid*(u*side+Vector((0,0,.56*abs(u)+.32*u))))
        for r0 in range(3):
            B.faces(v,[(u,u+1,u+5,u+4) for u in range(r0,36,4)],
               'variegation' if r0==1 else pick(['leaf','bud','wax','grass']),True)
    for j in range(2):
        end=Vector((.066-.12*j,.123,.423+.045*j))
        B.wire('grass',[(0,0,-.029),(.017,.08,.236),end],.0038,4)
        for k in range(7):
            p=end+Vector((.042*cos(4*k),.033*sin(4*k),U(.019,.09)))
            B.rod('dry',end,p,.003,4)
            for k0 in range(5):
                a=k0*tau/5+.46*k
                c0=Vector((cos(a),sin(a),.864+U(-.41,.63)))
                s0=Vector((-sin(a),cos(a),0))
                m0=p+.013*c0
                B.faces([p,m0+.009*s0,m0+.009*c0,m0-.009*s0],[(0,1,2,3)],
                        'buff' if j else 'yellow',True)
            B.rod('dry',p,p+Vector((0,0,.013)),.008,5,.005)
    ob=B.done(pos=(x,y,z+h))
    sway(ob,1,.143,18)
    sway(ob,0,.067,39)


def build():
    """Install the SHOPS collection in the current scene, after base.build_base()."""
    global C
    rng.seed(SEED)
    C=bpy.data.collections.new('SHOPS')
    bpy.context.scene.collection.children.link(C)

    # Shell and power
    materials()
    mottled_light()
    shadows_in_glass()
    fluting()
    for i in BAYS:shell(i)
    pillars()
    practicals()

    # Textiles
    rng.seed(CLOTH_SEED)
    cotton()
    for i in AWNINGS:awning(i)
    for i,args in enumerate(BLINDS):blind(i,*args)
    for i,args in enumerate(LAUNDRY):cloth(i,*args)

    # Fit-out and interior stock
    enamel()
    packaging()
    leaf_mats()
    rng.seed(SHUTTER_SEED)
    closed_bay()
    for args in SHUTTERS:shutter(*args)
    for i,args in enumerate(TABLES):counter(i,*args)
    for i,args in enumerate(RACKS):shelves(i,*args)
    shopglass()
    rng.seed(SHELF_SEED)
    stock()
    upstairs()
    pipes()
    service()

    # Threshold stacks
    rng.seed(CRATE_SEED)
    for i,args in enumerate(CRATES):crate(i,*args)
    for i,args in enumerate(BASKETS):wicker(i,*args)
    for i,args in enumerate(BASINS):washbasin(i,*args)
    for i,args in enumerate(PLANTS):planter(i,*args)

    # Trade-specific objects
    rng.seed(TOOLS_SEED)
    fan()
    repair_radio()
    bench_tools()
    rng.seed(DRIED_GOODS_SEED)
    hanging()
    provisions()
    scales()
    packets()

    # Wear, repairs and the day’s debris
    stepwork()
    pier_damage()
    weathering()
    stone_drips(C.objects[P+'chipped_steps'])
    repair_sundries()
    stool()
    fuse_details()
    basket_lashing()
    parcel_rag()
    leaf_litter()
    rear_doors()
    fogged_pane()
    upper_flats()
    palm_hat()
    umbrella()
    basin_detail()
    thresholds()
    footmat()
    market_extras()
    key_ring()
    wall_fittings()
    back_sill()
    shallots()
    tea_break()
    wedged_boxes()
    shop_stock()
    stoneware_repair()
    pane_damage()
    supply_repairs()
    splashed_stone()
    repair_wall()
    strap_leaves()
