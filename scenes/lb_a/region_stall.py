"""Still open. Fixed shop fittings, architecture and the shared light pair.
Dimensions in metres. Add permanent fittings via dress() after the shared assets.
The actual sill mesh and close-up material live in region_stall_wood.py.
Coordinates on the facade are X,Z, with decreasing Y toward the street.
Small repeats are batched into Parts by use. Board movement follows Menu_pivot. Give any new sign details that parent, in hinge coordinates.
"""
import math
import random
from math import pi, tau, sin, cos, exp
import bpy
from mathutils import Vector, Euler
import base as B
import shared as S
import craft

P='STALL_'
SEED=861842
Z=B.SILL_Z
FRONT=B.WALL_Y-B.WALL_T/2
X0,X1=B.SHOP_X
Y0,Y1=B.SHOP_Y
F,C=B.FLOOR_Z,B.CEILING_Z
RX,RY=B.ROOM_X,B.ROOM_Y
DOOR=(.88,1.84,2.29)
BOARD_KEYS=16
BOARD_PERIOD=3.8*24
BOARD_ANGLE=math.radians(1.4)
ZERO=S.ZERO
FACE=(pi/2,0,0)
END=(0,pi/2,0)

# Layout and instance counts. For irregular spacing the list itself sets the count.
DOOR_SLATS=8
HINGE_LEVELS=(.32,1.01,1.56,2.076)
TILE_ROWS,TILE_COLS=8,4
LOST_TILES={(-1,1,2),(1,2,6)}
BORDER_ROWS,BORDER_COLS=2,8
BAND_LEVELS=(.208,.823,1.98,2.88)
JUNCTIONS=((-1,-1.58,1.465,.19),(1,1.675,1.603,.252))
SWITCH_CLIPS,FUSE_CLIPS,LINK_CLIPS,SUPPLY_CLIPS,ROSE_CLIPS=3,4,12,3,5
POST_TIES=(1.03,1.206,1.81,2.019,2.297)
POST_LATCHES=(1.318,1.697,2.127)
HEADER_LATCHES=(.391,.827,1.135)
BATTENS=(-1.139,-.66,-.16)
REPLACED_SCREWS=(-7,-5,-4,2,6)
RUSTED_PATCHES=(0,2,6)
OLD_HOLES=((-.132,-.071),(.124,-.677),(.13,-.074),(-.125,-.687))
KEYLINE_CHIPS,LOWER_CHIPS,FACE_CHECKS=76,90,73
RIM_CHIPS,REFLECTOR_CHIPS=30,36
FASCIA_SCRAPES,RAIL_SCRAPES=124,35
CLUSTERS,BLISTERS=41,39
WALL_MAP_SIZE=(5120,1152)
DENTS=((-1.002,.02,.054,.169),(.293,.052,.066,.091),(1.611,.056,.048,.203))
LAPS=(-1.19,-.489,.398,1.199)
PATCHES=((-1.52,.184,.171,.182),(-1.155,.741,.227,.231),(-.646,.065,.175,.115),
         (-.117,.364,.218,.119),(.397,.812,.17,.16),(.975,.123,.186,.213),(1.628,.434,.136,.252))

BREAKS=[(-1.425,1.32,.104,.216),(-1.814,2.017,.121,.185),(1.813,1.161,.187,.129),
            (1.463,2.268,.152,.117),(.812,2.803,.321,.151)]
POCKS=[(-1.398,1.24),(-1.729,1.768),(-1.54,1.974),(-1.873,1.301),(-1.618,2.582),
                          (1.389,1.38),(1.491,1.709),(1.84,1.851),(1.503,2.398),(.126,2.548),(-.64,2.704),(1.88,2.699)]
RUNS=[(-1.614,2.087),(1.604,2.106),(-1.398,2.26),(1.401,2.022),(-1.375,1.81),
                (1.398,1.81),(1.823,1.453),(-1.714,1.593),(1.722,2.385),(1.86,2.679)]



def mat(n,*a,**kw):
    return S._mat(P+n,*a,**kw)

def box(n,m,pos,dims,b=.002,rot=ZERO,parent=None):
    o=S._box(P+n,parent or root,m,pos,dims,b,rot)
    if b: o.modifiers[0].segments=2
    return o

def block(n,m,x0,x1,y0,y1,z0,z1,b=.003):
    return box(n,m,((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),(x1-x0,y1-y0,z1-z0),b)

def wire(n,m,pts,r,loop=False,parent=None):
    ob=S._wire(P+n,parent or root,m,pts,r,loop)
    ob.data.bevel_resolution=1
    return ob

def disc(n,m,pos,r,h,rot=ZERO,N=16,parent=None):
    return S._disc(P+n,parent or root,m,pos,r,h,rot,N)

def mesh(n,m,v,f,sm=False,parent=None):
    return S._mesh(P+n,v,f,m,parent=parent or root,col=col,smooth=sm)

def shell():
    global lime,stone,dado
    lime=S.plaster(P+'smoked_')
    stone=mat('rubbed cement','#65615A',.52,0,8,.0013,wear='#534E46',var=.44)
    dado=S.plaster(P+'distemper_','#214F46')
    block('slab',stone,X0,X1,Y0,Y1,-.04,F,.004)
    block('rear lime',lime,X0,X1,RY[1],Y1,1.05,C,.001)
    block('rear dado',dado,X0,X1,RY[1],Y1,F,1.05,.001)
    block('west party',lime,X0,RX[0],*RY,F,C,.001)
    a,b,h=DOOR
    block('lane return',lime,RX[1],X1,RY[0],a,F,C,.002)
    block('lane beyond door',lime,RX[1],X1,b,RY[1],F,C,.002)
    block('lane door head',lime,RX[1],X1,a,b,h,C,.002)
    block('service rebate',dado,RX[1],X1-.093,a,b,F,h,.002)
    # One-piece facade and reveals so lime and damp cross the corners.
    def loop(x1,x2,z1,z2):
        return [(x1,z1),(x2,z1),(x2,z2),(x1,z2)]
    v=[(x,y,z) for y in (FRONT,RY[0]) for x,z in loop(X0,X1,F,C)+loop(*B.HATCH_X,*B.HATCH_Z)]
    f=[]
    for i in range(4):
        j=(i+1)%4
        f.extend([(i,j,j+4,i+4),(i+8,i+12,j+12,j+8),(i,i+8,j+8,j),(i+4,j+4,j+12,i+12)])
    S._bevel(mesh('pier and reveals',lime,v,f),.006)

def pendants_and_board():
    global pivot,lamps
    lamps=[]
    for east,pos,tag in [(False,B.WEST_BULB,'West'),(True,B.EAST_BULB,'East')]:
        lamps.append(S.lamp(position=pos,east=east,prefix=P+tag+'_',collection=col))
    panel=S.sign(position=B.SIGN_POS,prefix=P+'Menu_',collection=col)
    pivot=next(o for o in panel.children if o.name.endswith('_pivot'))
    for k in range(BOARD_KEYS+1):
        pivot.rotation_euler.x=BOARD_ANGLE*cos(tau*k/BOARD_KEYS)
        pivot.keyframe_insert('rotation_euler',index=0,frame=-16+BOARD_PERIOD*k/BOARD_KEYS)
    fc=pivot.animation_data.action.fcurves[0]
    for key in fc.keyframe_points: key.handle_left_type=key.handle_right_type='AUTO_CLAMPED'
    fc.modifiers.new('CYCLES')
    fc.update()

def build():
    global root,col,hatch
    with B.package('STALL') as col:
        root=S._obj(P+'shell',None,ZERO,ZERO,None,col)
        shell()
        hatch=S.hatch(prefix=P+'Hatch_',collection=col)
        pendants_and_board()
        dress()

def dress():
    palette()
    door()
    tiles()
    pipes()
    electrics()
    dogs_and_straps()
    patina()
    room_wear()
    floor_wear()
    broken_lime()
    pier_colour()
    hood()
    rain_edge()
    sign_wear()
    sign_pigment()
    board_repairs()
    flashing()
    lamp_wear()
    enamel_detail()
    hang_lamps()
    pull_cord()
    frame_wear()
    pass_ironmongery()
    service_detail()
    import region_stall_wood
    region_stall_wood.finish(bpy.data.objects[P+"Hatch_sill"],Surf)
    tile_repairs()
    inlays()
    exposed_fibres()
    floor_outlet()
    apron_weather()
    old_paste()
    closure()
    heads.finish()
    slots.finish()

class Parts:
    """Batch small items by function. Per-island noise is in world metres."""
    def __init__(self,n):
        self.n=n
        self.v,self.f,self.idx,self.m=[],[],[],[]
    def add(self,m,v,f):
        if m not in self.m: self.m.append(m)
        k=len(self.v)
        self.v.extend(v)
        self.f.extend(tuple(k+i for i in face) for face in f)
        self.idx.extend([self.m.index(m)]*len(f))
    def cube(self,m,pt,dims,rot=ZERO):
        v=S._cuboid(pt,dims)
        if rot!=ZERO:
            matx=Euler(rot).to_matrix()
            v=[Vector(pt)+matx@Vector(q) for q in S._cuboid(ZERO,dims)]
        self.add(m,v,S._FACES)
    def spin(self,m,pt,profile,rot=ZERO,n=10):
        matx=Euler(rot).to_matrix()
        pos=Vector(pt)
        v=[pos+matx@Vector((r*cos(i*tau/n),r*sin(i*tau/n),z)) for r,z in profile for i in range(n)]
        f=[(j+i,j+(i+1)%n,j+n+(i+1)%n,j+n+i) for j in range(0,len(v)-n,n) for i in range(n)]
        f.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
        self.add(m,v,f)
    def finish(self,b=0,parent=None,sm=False):
        if not self.f: return
        ob=mesh(self.n,self.m[0],self.v,self.f,sm,parent=parent)
        for m in self.m[1:]: ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index',self.idx)
        if b:
            mod=ob.modifiers.new(P+'fillet','BEVEL')
            mod.width=b
            mod.segments=2
            mod.harden_normals=True
        return ob

def palette():
    global iron,zinc,brass,rust,rubber,cream,dust,coal,copper,old,tea,ash,grout,clay,heads,slots
    iron=mat('greased steel','#363937',.43,.7,17,.00055,wear='#865038',var=.54)
    zinc=mat('newer hardware','#998D77',.35,.78,42,.0003,wear='#4A4639',var=.52)
    brass=mat('brass','#BA8748',.35,.75,47,.00058,wear='#465543',var=.59)
    rust=mat('bloom','#794128',.58,.36,27,.001,wear='#302E2A',var=.74)
    rubber=mat('vulcanite','#211E1E',.52,0,78,.00025,wear='#524137')
    cream=mat('china switch','#DACDA4',.28,.06,51,.00013,wear='#8D714E',coat=.27)
    dust=mat('rubbed edges','#AC8056',.62,0,31,.00034,stretch=(3,2,.39),wear='#5F4732')
    coal=mat('carbon','#1E1816',.83,0,48,.0006)
    copper=mat('pipe patina','#6A6E59',.48,.56,17,.00051,(2,2,.37),wear='#955A3B',var=.6)
    old=mat('old shutters','#2E5A4C',.52,.07,18,.00062,(2,1,.19),wear='#8D603B',var=.58)
    tea=mat('oiled cypress','#624331',.53,0,19,.0006,(2,3,.21),wear='#896341',var=.56)
    ash=mat('striations','#45312A',.63,0,16,.00072,(1,3,4),wear='#906144',var=.51)
    grout=mat('grout','#685F4D',.87,0,36,.0022,wear='#423E36')
    clay=[mat('burnt brick',h,.76,0,21,.0024,wear='#574138',var=.66) for h in
          ('#7C4936','#83452D','#9D6B4E','#604B44','#A15C3D')]
    heads=Parts('slotted fasteners')
    slots=Parts('kerfs')

def screw(x,y,z,r=.005,m=None):
    """Dished screwheads on the south faces only."""
    m=m or brass
    heads.spin(m,(x,y,z),[(r*.91,-.002),(r,0),(r*.84,r*.32),(r*.58,r*.43)],FACE,12)
    slots.cube(coal,(x,y-r*.395,z),(r*1.59,r*.126,r*.23),(0,3*sin(x*826+z*487+y),0))

def door():
    rng=random.Random(SEED+1)
    a,b,h=DOOR
    leaf=Parts('tongue and groove')
    for i in range(DOOR_SLATS):
        w=(b-a-.12)/DOOR_SLATS
        leaf.cube(rng.choice([old,old,old,tea]),(X1-.082,a+.06+(i+.5)*w,(F+h-.066)/2),(.045,w-.0025,h-F-.074))
    for y in (a+.03,b-.03):
        leaf.cube(tea,(X1-.05,y,(F+h)/2),(.088,.059,h-F))
        leaf.cube(iron,(X1-.05,y,.19),(.093,.061,.14))
        leaf.cube(ash,(X1-.037,y,(F+h)/2),(.072,.018,h-F))
    for z in (F+.08,1.1,h-.15):
        leaf.cube(old,(X1-.047,(a+b)/2,z),(.03,b-a-.123,.103))
    leaf.cube(tea,(X1-.049,(a+b)/2,h-.032),(.089,b-a,.064))
    leaf.cube(stone,(X1-.047,(a+b)/2,F+.013),(.093,b-a,.029))
    # Four paired butt hinges, loose drop latch and worn pull
    for z in HINGE_LEVELS:
        for d in (-1,1):
            leaf.cube(iron,(X1-.026,a+.061+d*.033,z),(.015,.064,.094))
            for dz in (-.031,.031):
                leaf.spin(brass,(X1-.017,a+.061+d*.026,z+dz),[(.005,-.004),(.005,.001),(.003,.003)],END)
        for j in (-1,0,1):
            disc('hinge pin',iron if j else rust,(X1-.014,a+.061,z+j*.036),.011,.035)
    leaf.cube(iron,(X1-.022,b-.105,1.087),(.017,.181,.029),(-.08,0,0))
    leaf.cube(brass,(X1-.045,b-.173,.926),(.036,.043,.158))
    wire('drop pull',brass,[(X1-.049,b-.173,.874),(X1-.01,b-.173,.886),(X1-.01,b-.173,.973),(X1-.046,b-.173,.99)],.007)
    leaf.finish(.0015)

def tiles():
    rng=random.Random(SEED+2)
    tile=[mat('crackle glaze',h,.35,.05,21,.00033,wear='#776448',coat=.24,var=.26)
          for h in ('#887E63','#A2A28A','#99967F','#757F6C','#A3967B','#8B8E7B','#A8A283','#6B7563','#49645B')]
    # Glazed skirting survives on the piers only.
    parts=Parts('glazed skirting')
    for s in (-1,1):
        x=s*1.714
        box('tile bed',grout,(x,-.094,.563),(.558,.016,1.108))
        for j in range(TILE_ROWS):
            for i in range(TILE_COLS):
                p=x+(i-1.5)*.139
                z=.08+j*.138
                if (s,i,j) in LOST_TILES:
                    for k in range(6):
                        parts.cube(grout,(p,-.103,z+(k-2.5)*.017),(.115,.006,.008),(0,.13,0))
                    continue
                m=tile[8] if j in (0,7) else rng.choice(tile[:8])
                parts.cube(m,(p,-.105+rng.uniform(-.0014,.0014),z+rng.uniform(-.001,.001)),
                           (.134,.014,.133),(rng.uniform(-.02,.01),rng.uniform(-.014,.014),rng.uniform(-.014,.014)))
        parts.cube(tile[8],(x,-.108,1.126),(.554,.023,.022))
    # narrow bands of blue-green glazed trim sit above the west side.
    for j in range(BORDER_ROWS):
        for i in range(BORDER_COLS):
            parts.cube(tile[8 if j else rng.randrange(2,7)],(-1.69+(i-3.5)*.074,-.099,1.164+j*.061),
                       (.071,.019,.056),(0,rng.uniform(-.018,.018),0))
    parts.finish(.0021)

def pipes():
    # Socketed black iron downcomer, copper supply, small painted return.
    rng=random.Random(SEED+3)
    bands=Parts('saddles')
    for k,(x,y,r,m) in enumerate([(1.912,-.169,.05,iron),(-1.865,-.145,.021,copper),(-1.813,-.145,.012,old)]):
        low=.16 if k==0 else -.012
        disc('cast riser',m,(x,y,(low+C)/2),r,C-low,N=28)
        for i,z in enumerate(BAND_LEVELS):
            z+=rng.uniform(-.078,.068)
            bands.cube(iron,(x,(FRONT+y)*.5,z),(r*2.9,.024+FRONT-y,.029))
            bands.spin(zinc if (k+i)%5==0 else rust,(x,y,z),[(r+.003,-.019),(r+.006,-.016),(r+.006,.016),(r+.002,.018)],n=24)
            for s in (-1,1):
                screw(x+s*r*1.26,y-.012,z,.004,zinc)
        for z in ([.254,1.492,2.962] if not k else [.391+k*.13,2.15+k*.11]):
            o=1.23*r
            bands.spin(m if not k else brass,(x,y,z),[(r,-o),(o,-.7*o),(o,.27*o),(1.12*o,.38*o),(1.12*o,.67*o),(o,.73*o)],n=24 if not k else 8)
    bands.finish()
    x,y=1.912,-.169
    wire('kickout',iron,[(x,y,.21)]+[(x,y-.071+.071*cos(i*pi/16),.157-.071*sin(i*pi/16)) for i in range(9)]+[(x,-.301,.086)],.05)
    disc('outfall',rust,(x,-.294,.086),.057,.028,FACE,28)
    disc('outfall bore',coal,(x,-.309,.086),.044,.003,FACE,24)
    x,y=-1.865,-.145
    disc('stem',brass,(x,y-.05,.63),.017,.112,FACE)
    wire('stopcock',rust,[(x+.059*cos(i*pi/16),y-.106,.63+.059*sin(i*pi/16)) for i in range(32)],.006,True)
    for i in range(3):
        wire('spoke',iron,[(x,y-.105,.63),(x+.06*cos(i*tau/3),y-.105,.63+.06*sin(i*tau/3))],.004)
    disc('gland',brass,(x,y-.114,.63),.012,.011,FACE,6)

def electrics():
    rng=random.Random(SEED+4)
    rags=mat('frayed braid','#806545',.73,0,87,.00064,wear='#473928')
    wrap=mat('bituminous tape','#262626',.38,0,54,.00015,coat=.22)
    china=mat('insulators','#BFA680',.27,.09,36,.00037,wear='#654D36',coat=.4)
    gray=mat('fuse covers','#667061',.45,.48,14,.00081,(2,2,.62),wear='#8E5333',var=.48)
    cable=Parts('wire cleats')
    # Left light switches are mismatched. Right is a tin fuse box with cutouts.
    for s,x,z,w in JUNCTIONS:
        box('meter board',tea,(x,-.108,z),(w+.026,.039,.332),.006,(0,s*.015,0))
        for dx in (-1,1):
            for dz in (-1,1):
                screw(x+dx*(.5*w-.014),-.128,z+.14*dz,.006,rust if dx==dz else zinc)
        if s>0:
            box('cutout box',gray,(x,-.159,z),(.235,.068,.232),.008)
            box('rolled cover',gray,(x,-.194,z),(.246,.019,.234),.009,(0,.014,0))
            for j in range(4):
                box('louvres',iron,(x-.047,-.205,z-.034-.014*j),(.068,.009,.008),.002,(-.37,0,.006))
            for a in (-1,1):
                screw(x+.102*a,-.204,z-.09,.005)
            for dz in (-1,1):
                disc('hinge',rust,(x-.124,-.19,z+dz*.074),.008,.054)
            box('drip cap',zinc,(x,-.167,z+.123),(.26,.091,.012),.003,(.039,.009,0))
        for j in (-1,1):
            a=x+j*(.054 if s>0 else .044)
            y=-.204 if s>0 else -.128
            h=z+(.043 if s>0 else j*.007)
            M=china if j==-1 else rubber
            if s>0:
                box('fuse plate',iron,(a,y,h),(.081,.013,.092),.006)
            else:
                box('switch plate',M,(a,y,h),(.081,.02,.158),.006,(0,.025*j,0))
            for t in (-1,1):
                screw(a,y-.011,h+t*(.064 if s<0 else .039),.004)
            disc('switch base',M,(a,y-.02,h),.036,.024,FACE,26)
            disc('seating',iron,(a,y-.032,h),.027,.008,FACE,22)
            if s>0:
                disc('porcelain fuse',cream if j<0 else rubber,(a,y-.047,h),.023 if j<0 else .026,.034,FACE,14)
                disc('window',brass,(a,y-.066,h),.014,.006,FACE,20)
                disc('rupture flag',coal if j>0 else rust,(a,y-.07,h),.007,.003,FACE)
            else:
                box('toggle',cream,(a,y-.04,h),(.028,.022,.037),.005,(.41*j,0,.053))
        # Junction box and ferrules
        h=2.328+s*.137
        x=x+.054*s
        box('junction',gray,(x,-.127,h),(.118,.077,.152),.009,(0,s*.027,0))
        box('junction lid',iron if s>0 else gray,(x,-.167,h),(.122,.011,.145),.006)
        for i in (-1,1):
            screw(x+.043*i,-.174,h+.052*i,.005,zinc)
            for d in (-1,1):
                disc('cable bush',rubber,(x+i*.015,-.122,h+d*.079),.012,.017,N=10)
        disc('blanking plug',rust,(x,-.174,h),.022,.009,FACE)
    def run(points,count,material=rubber,r=.005,sag=.0035):
        pts=[]
        for a,b in zip(points,points[1:]):
            a,b=Vector(a),Vector(b)
            dist=(b-a).length
            for i in range(8 if dist>.12 else 1):
                t=i/8
                p=a.lerp(b,t)
                if dist>.12:
                    p.y-=sin(pi*t)*sag
                    p.z-=sin(pi*t)*sag*1.5
                pts.append(tuple(p))
        pts.append(points[-1])
        wire('cotton lead',material,pts,r)
        if not count: return
        a,b=map(Vector,max(zip(points,points[1:]),key=lambda q:(Vector(q[1])-Vector(q[0])).length))
        for j in range(count):
            t=(j+.57+rng.uniform(-.13,.13))/count
            x,y,z=a.lerp(b,t)
            y-=sin(pi*t)*sag
            z-=sin(pi*t)*sag*1.5
            horizontal=abs(b.x-a.x)>abs(b.z-a.z)
            # Spring clip over a brittle ceramic spacer
            if y>-.3:
                dy=-.089-y
                cable.cube(china,(x,y+dy*.5,z),(.021 if not horizontal else .016,dy,.016 if not horizontal else .021))
            cable.cube(zinc if j%3 else copper,(x,y-.004,z),(.013 if horizontal else .028,.011,.028 if horizontal else .013))
            screw(x+(0 if horizontal else .009),y-.01,z+(.009 if horizontal else 0),.003,zinc)
    for j in (-1,1):
        a=-1.634+j*.015
        run([(-1.58+j*.048,-.124,1.56),(-1.58+j*.048,-.127,1.66),
             (a,-.122,1.711),(a,-.122,2.126)],SWITCH_CLIPS,rags if j==1 else rubber,.004)
        a=1.729+j*.015
        run([(1.675+j*.048,-.154,1.72),(1.675+j*.048,-.145,1.777),
             (a,-.122,1.806),(a,-.122,2.392)],FUSE_CLIPS,copper if j==1 else rubber,.0065)
    run([(-1.649,-.122,2.262),(-1.649,-.126,2.464),(-1.56,-.12,2.499),
         (1.49,-.117,2.507),(1.696,-.123,2.562),(1.714,-.122,2.532)],LINK_CLIPS,rubber,.006,.012)
    run([(1.744,-.12,2.526),(1.786,-.12,2.624),(1.801,-.117,C-.0005)],SUPPLY_CLIPS,rags,.006)
    run([(-1.619,-.122,2.258),(-1.595,-.13,2.397),(-1.53,-.125,2.457),(-1.409,-.146,2.62),
         (-1.358,-.612,2.579),(-1.356,-.685,2.566),(-.831,-.686,2.567),
         (-.823,-.664,2.55),(-.74,-.685,2.559),(.762,-.684,2.558),
         (.826,-.654,2.545)],ROSE_CLIPS,rubber,.005)
    run([(1.744,-.121,2.532),(1.672,-.144,2.574),(1.329,-.156,2.621),(.618,-.177,2.627),
         (-.936,-.164,2.611),(-1.39,-.147,2.619),(-1.559,-.133,2.476),(-1.619,-.124,2.242)],0,rags,.004,.032)
    for i in range(11):
        disc('tape splice',wrap,(-1.649,-.125,1.813+i*.0054),.008+rng.uniform(-.001,.001),.008,(.0,.118,0),12)
    wire('lifted end',wrap,[(-1.65,-.131,1.84),(-1.669,-.139,1.828),(-1.666,-.14,1.814)],.003)
    cable.finish(.002)

def dogs_and_straps():
    rng=random.Random(SEED+5)
    plates=Parts('wall ties')
    fasten=Parts('peened edges and collars')
    loose=random.Random(SEED+433)
    U=loose.uniform
    global tie_positions
    tie_positions=[]
    dark=mat('mill scale','#373E42',.47,.65,28,.00051,wear='#613E2D',var=.78)
    green=mat('scraped strap paint','#42645C',.43,.51,56,.00053,wear='#70462E',var=.66)
    stipple=mat('rubbed fasteners','#928675',.35,.72,47,.00037,wear='#5E5542',var=.57)
    for s in (-1,1):
        # Folded iron steps between the high post and recessed masonry.
        # Local Z slopes and screw alignment vary at each of the ten joints.
        for i,z in enumerate(POST_TIES):
            z+=rng.uniform(-.014,.012)
            x=1.313*s
            pitch=U(-.062,.084)
            h=U(.026,.041)
            tip=U(.117,.152)
            a=U(.043,.055)
            x2=x+(a+tip)*s/2
            boot=loose.choice([iron,iron,dark,copper])
            cap=loose.choice([iron,rust,green])
            if i==2 and s>0:
                boot=green
                pitch=-.102
                tip=.16
                x2=x+(a+tip)*s/2
            tie_positions.append((s,x,z,pitch,tip))
            plates.cube(boot,(x+.003*s,-.114,z+.003*pitch),(.097,.010,h),(0,-pitch*s,0))
            plates.cube(cap,(x+a*s,-.104,z+a*pitch),(.014,.035,h+.001),(0,-pitch*s,0))
            plates.cube(boot,(x2,-.095,z+.5*(a+tip)*pitch),(tip-a,.013,h*.93),(0,-pitch*s,0))
            # A few anchors have a crudely forged vertical pin or shim.
            if (i+s)%3!=1:
                X=x+a*s
                H=z+a*pitch
                length=h+U(.002,.008)
                fasten.spin(cap,(X,-.12,H),[(.006,-length/2),(.009,-length/2+.002),
                           (.009,length/2-.003),(.008,length/2)],(0,-pitch*s,0),12)
                for j in (-1,1):
                    fasten.spin(brass if i%3==0 else stipple,(X-j*pitch*s*length/2,-.12,H+j*length/2),
                                [(.005,-.002),(.006,.0),(.006,.002),(.004,.003)],n=9)
                for j in (-1,1):
                    fasten.spin(iron,(X-j*pitch*s*h*.19,-.12,H+j*h*.19),
                                [(.00925,-.0011),(.00945,.0011)],(0,-pitch*s,0),12)
            # Worn washers, empty socket and a mismatched square head.
            for k,t in enumerate((U(-.029,-.012),U(.012,.029),a+.019,tip-.016)):
                X=x+t*s
                H=z+t*pitch+U(-.0026,.0028)
                y=-.119 if k<2 else -.1015
                r=U(.0041,.0068)
                if i==3 and s==1 and k==3:
                    fasten.spin(coal,(X,y,H),[(r,-.001),(r,.0007)],FACE,10)
                    continue
                m=loose.choice([rust,iron,stipple,iron])
                fasten.spin(m,(X,y,H),[(1.51*r,-.0005),(1.51*r,.0016),(1.24*r,.002)],FACE,13)
                if (i*7+k*3+s)%9==0:
                    fasten.spin(stipple,(X,y-.002,H),[(r*1.25,-.001),(r*1.25,.004),(r,.005)],(pi/2,0,U(0,3)),6)
                else:
                    screw(X,y-.002,H,r,loose.choice([zinc,brass,stipple,rust]))
            # Rust blooms and abraded edges follow each iron, down to its tilt.
            for j in range(28):
                u=U(-.04,.044) if j<19 else U(a+.006,tip-.006)
                p=-.1191 if j<19 else -.1016
                w=U(.0006,.0039)
                t=U(-.43,.44) if j%4==0 else loose.choice([-.45,.445])
                lacuna(fasten,loose,x+s*u,p-U(0,.00032),z+u*pitch+t*h,w,U(.003,.017),
                       loose.choice([rust,rust,stipple,dark]),pi/2-s*pitch+U(-.15,.17),5)
    fasten.finish()
    for s in (-1,1):
        for i in range(4):
            x=s*(.23+i*.351)
            plates.cube(iron,(x,-.113,2.452),(.033,.01,.108))
            plates.cube(rust,(x,-.101,2.478),(.034,.027,.057))
            screw(x,-.119,2.473,.007)
        for z in (.312,.655):
            plates.cube(iron,(1.437*s,-.124,z),(.085,.043,.037))
            screw(s*1.452,-.146,z,.008,zinc)
        for z in (2.091,2.547):
            plates.cube(iron,(s*1.61,-.107,z),(.171,.033,.064))
            for dx in (-.058,.058): screw(s*1.61+dx,-.124,z,.008,zinc)
        # Turnbuttons on post and the overhead closing rail
        for j,z in enumerate(POST_LATCHES):
            z+=rng.uniform(-.026,.026)
            x=s*1.255
            angle=rng.uniform(-.29,.29)+(1.12 if j==1 and s==1 else 0)
            plates.cube(iron,(x,-.116,z),(.036,.016,.087))
            for dz in (-.032,.032): screw(x,-.124,z+dz,.0048)
            plates.cube(brass if j!=1 else copper,(x-.006*sin(angle),-.131,z-.006*cos(angle)),(.015,.012,.101),(0,angle,0))
            screw(x,-.138,z,.006,iron)
        for j,x in enumerate(HEADER_LATCHES):
            x*=s
            angle=rng.uniform(-.25,.25)
            plates.cube(iron,(x,-.141,2.406),(.113,.014,.038))
            for dx in (-.045,.045): screw(x+dx,-.149,2.406,.005)
            plates.cube(brass,(x,-.158,2.407),(.084,.012,.016),(0,angle,0))
            screw(x,-.164,2.407,.006,zinc)
        for z in (.11,.768):
            for j in range(8):
                x=(.154+j*.168)*s
                screw(x,-.163,z+rng.uniform(-.021,.021),rng.uniform(.0045,.008),rng.choice([iron,rust,brass]))
    plates.finish(.0015)

# Shader helpers. Positions and distances for the masonry are all in world space.
class Surf:
    def __init__(self,m):
        self.m=m
        self.nt=m.node_tree
        self.p=craft.principled(m)
        self.link=self.nt.links.new
        self.geo=self.node('NewGeometry').outputs['Position']
    def node(self,kind):
        n=self.nt.nodes.new('ShaderNode'+kind)
        n.location=(-1700+220*(len(self.nt.nodes)%6),-650-290*(len(self.nt.nodes)//6))
        return n
    def old(self,key):
        return craft._source(self.nt,self.p.inputs[key],'RGBA' if key=='Base Color' else 'VALUE')
    def out(self,k,source):
        self.link(source,self.p.inputs[k])
    def mix(self,fac,a,b):
        return craft._mix_color(self.nt,fac,a,b)
    def op(self,fn,a,b,clamp=False):
        return craft._math(self.nt,fn,a,b,clamp)
    def add(self,a,b):
        return self.op('ADD',a,b)
    def mul(self,a,b):
        return self.op('MULTIPLY',a,b)
    def scale(self,pos,sc,op='MULTIPLY'):
        n=self.node('VectorMath')
        n.operation=op
        self.link(pos,n.inputs[0])
        if isinstance(sc,(list,tuple,Vector)): n.inputs[1].default_value=sc
        else: self.link(sc,n.inputs[1])
        return n.outputs[0]
    def remap(self,fac,a,b,c=0,d=1):
        n=self.node('MapRange')
        self.link(fac,n.inputs[0])
        for i,v in enumerate((a,b,c,d)): n.inputs[1+i].default_value=v
        return n.outputs[0]
    def components(self,v):
        n=self.node('SeparateXYZ')
        self.link(v,n.inputs[0])
        return n.outputs[0],n.outputs[1],n.outputs[2]
    def noise(self,v,f,detail=3,rough=.6,color=False):
        n=self.node('TexNoise')
        self.link(v,n.inputs[0])
        n.inputs['Scale'].default_value=f
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs['Color' if color else 'Fac']
    def dist(self,pos,pt,axes):
        v=self.scale(self.scale(pos,pt,'SUBTRACT'),tuple(1/a for a in axes))
        n=self.node('VectorMath')
        n.operation='LENGTH'
        self.link(v,n.inputs[0])
        return n.outputs['Value']
    def bump(self,h,d,strength=.4,base=None):
        n=self.node('Bump')
        self.link(h,n.inputs['Height'])
        n.inputs['Distance'].default_value=d
        n.inputs['Strength'].default_value=strength
        if base: self.link(base,n.inputs['Normal'])
        return n.outputs[0]

def patina():
    T=Surf(lime)
    x,y,z=T.components(T.geo)
    chalk=T.noise(T.geo,9,7,.7)
    streak=T.noise(T.scale(T.geo,(6,6,.15)),5,5,.62)
    run=T.remap(streak,.53,.69,0,.54)
    tide=T.remap(T.add(z,T.mul(-.39,chalk)),.26,-.16,.4,1.)
    damp=T.remap(z,.9,.05)
    salt=T.remap(T.add(z,T.mul(-.35,chalk)),.32,.26)
    low=T.mul(damp,T.add(tide,T.mul(.4,salt)))
    mist=T.remap(T.add(T.mul(.72,chalk),T.mul(.28,streak)),.39,.66,0,.67)
    fac=T.op('ADD',T.op('MAXIMUM',mist,run),low,True)
    base=T.mix(fac,T.old('Base Color'),S.linear('#544B39'))
    # Blackening spreading across the stove corner and where the fan pulls grease.
    smoke=T.dist(T.geo,(-.82,.37,2.77),(1.56,1.85,1.65))
    soot=T.remap(T.add(smoke,T.mul(.56,streak)),1.38,.55,0,.93)
    fan=T.dist(T.geo,B.FAN_POS,(.89,.22,.81))
    smudge=T.remap(T.add(fan,T.mul(.56,chalk)),1.34,.5,0,.79)
    dark=T.op('MAXIMUM',soot,smudge)
    base=T.mix(dark,base,S.linear('#2E2722'))
    tooth=T.noise(T.geo,123,3,.64)
    pits=T.remap(tooth,.37,.29)
    T.out('Base Color',T.mix(T.mul(.49,pits),base,S.linear('#554C3F')))
    T.out('Roughness',T.remap(T.add(fac,T.mul(dark,.65)),.2,1.23,.85,.4))
    T.out('Normal',T.bump(tooth,.0015,.47,T.bump(chalk,.008,.48)))
    craft.grime(dado,amount=.72,height=.73,seed=2)
    craft.grime(stone,amount=.47,height=.31,seed=5)
    craft.vary(stone,hue=.014,value=.23,rough=.17,scale=3.8)
    craft.vary(old,value=.32)
    craft.grime(iron,amount=.44,height=.52)
    craft.vary(rust,value=.34)
    craft.grime(grout,amount=.64,height=.64)
    for n in ('lower boards','shutter paint','end rail'):
        m=bpy.data.materials[P+'Hatch_'+n]
        craft.vary(m,hue=.021,value=.27,rough=.16,scale=4.7,seed=4)
        craft.grime(m,amount=.81,height=.61,seed=3)
    # Splash-darkened boards. The two replacements come from different batches.
    for ob in hatch.children:
        if 'apron' in ob.name:
            i=round(ob.location.x/.168)
            ob.location.y+=.0014*sin(i*16)
            ob.rotation_euler.y=.0022*sin(i*2.7)
            ob.rotation_euler.z=.013*sin(i*17)
            if i in (-6,2):
                ob.data.materials[0]=tea if i==-6 else old

def clip_poly(poly,axis,edge,sign):
    out=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        inside=(a[axis]-edge)*sign>=0
        if inside: out.append(a)
        if inside!=((b[axis]-edge)*sign>=0):
            u=(edge-a[axis])/(b[axis]-a[axis])
            out.append((a[0]+u*(b[0]-a[0]),a[1]+u*(b[1]-a[1])))
    return out

def broken_lime():
    rng=random.Random(SEED+6)
    paint=mat('old undercoat','#987F5D',.82,0,46,.0015,wear='#5C5644',var=.66)
    crust=mat('spalling edges','#BCA37A',.78,0,78,.0021,wear='#80684D',var=.61)
    damp=mat('tobacco drip','#6C4A2C',.62,.03,32,.00042,(1,1,.12),wear='#4E3924',var=.72)
    fracture=mat('crack','#3D2D24',.95,0,74,.002)
    bits=Parts('crumbling lime')
    extra=random.Random(SEED+343)
    # Let adjacent areas of intact lime continue to show through the streaking.
    wash=mat('runoff ghosts','#7D5E43',.66,0,53,.00088,(1,1,.13),wear='#927559',var=.63)
    for m in [paint,damp,grout,crust,wash]+clay:
        T=Surf(m)
        ch=T.noise(T.geo,67,5,.69)
        scab=T.remap(ch,.498,.655,0,.32 if m in clay else .59)
        T.out('Base Color',T.mix(scab,T.old('Base Color'),S.linear('#95836B')))
        grit=T.noise(T.geo,287,2,.57)
        T.out('Normal',T.bump(grit,.00135,.47,T.bump(ch,.0034,.66)))
        if m in clay:
            pits=T.remap(T.add(grit,T.mul(.48,ch)),.551,.41)
            T.out('Base Color',T.mix(pits,T.old('Base Color'),S.linear('#3D2219')))
    def accretion(x,z,w,h,n):
        # Cracked chunks of render follow weak mortar and hairline fissures.
        phi=extra.uniform(-pi,pi)
        poly=[]
        for j in range(n):
            a=tau*j/n
            q=.76+.09*sin(3*a+phi)+.112*cos(5*a+phi*4)+.07*sin(9*a+phi)+.06*cos(15*a)+.032*cos(32*a+phi)
            q+=extra.uniform(-.05,.05)
            # Vary radius at several scales. Shear each opening differently.
            px=w*q*(cos(a)+.183*cos(phi)*sin(a))
            pz=h*q*sin(a)
            e=pz+min(h*.08,.007)*sin(5*a+phi)+min(h*.05,.005)*sin(24*a+phi)
            c=x+px+min(.137*w,.009)*sin(3*a+phi)+extra.uniform(-.001,.001)
            c=min(1.985,max(-1.985,c))
            if z<2.45 and abs(c)<1.332: c=math.copysign(1.331+extra.uniform(0,.006),c)
            poly.append((c,z+e))
        return poly

    def add(m,poly,d):
        if len(poly)<3: return
        # Weathered silhouette over wall. Broken layers thin enough to sit flush.
        bits.add(m,[(u,FRONT-d,w) for u,w in poly],[tuple(range(len(poly)))])
    def patch(x,z,w,h,N=44):
        seed=rng.random()*6
        p=[]
        for i in range(N):
            a=tau*i/N
            f=.81+.107*cos(a*5+seed)+.09*cos(a*8)+rng.uniform(-.155,.125)
            p.append((x+w*f*cos(a),z+h*f*sin(a)))
        return p
    def fissure(x,z,vx,vz,n,width,branch=True):
        for i in range(n):
            u=x+(vx+abs(vz)*rng.uniform(-.61,.61))/n
            t=z+(vz+abs(vx)*rng.uniform(-.56,.56))/n
            w=width*(1-.66*i/n)
            if abs(u)<1.325 and t<2.455 or abs(u)>1.993 or t>C: break
            if abs(vx)>abs(vz):
                p=[(x,z-w),(u,t-w*.77),(u,t+w),(x,z+w*.81)]
            else:
                p=[(x-w,z),(x+w,z),(u+w*.82,t),(u-w,t)]
            add(fracture,p,.00073)
            if branch and i in (n//3,n//2):
                fissure(u,t,vx*.37+vz*rng.uniform(-.58,.55),vz*.35+vx*rng.uniform(-.4,.41),n//2,width*.5,False)
            x,z=u,t
    for i,(x,z,w,h) in enumerate(BREAKS):
        outline=accretion(x,z,w,h,174)
        for d,scale,m in [(.00027,1.107,crust),(.00047,1.05,paint),(.00062,1.,grout)]:
            add(m,[(x+(u-x)*scale+extra.uniform(-.001,.001),z+(v-z)*scale+extra.uniform(-.001,.001)) for u,v in outline],d)
        # Torn grains of plaster hang on to the brick faces and slightly overhang
        # the break. A thin lit edge and a short cast shadow sell the depth.
        for k,(u,v) in enumerate(outline):
            if extra.random()<.83:
                for l in range(3):
                    px=u+extra.gauss(0,.013)
                    pz=v+extra.gauss(0,.012)
                    if abs(px)>1.986 or (abs(px)<1.336 and pz<2.468): continue
                    w0=extra.uniform(.00082,.007)
                    m=extra.choice([crust,paint,grout,crust])
                    add(m,patch(px,pz,w0,w0*extra.uniform(.25,1.48),11),extra.uniform(.00148,.00193))
            a,b=outline[k-1]
            c=extra.uniform(.0016,.0041)
            if abs(a-u)+abs(b-v)>.001:
                bits.add(extra.choice([paint,grout,crust]),[(a,FRONT-.0004,b),(u,FRONT-.0004,v),
                         (u,FRONT-c,v+.001),(a,FRONT-.0023,b+.001)],[(0,1,2,3)])
        for row in range(-4,5):
            for j in range(-2,3):
                x0=x+.211*j-.051+(.104 if row%2 else 0)
                z0=z+.071*row-.025
                p=outline
                for ax,edge,side in ((0,x0,1),(1,z0,1),(0,x0+.2,-1),(1,z0+.062,-1)):
                    p=clip_poly(p,ax,edge,side)
                if len(p)<3: continue
                p=[(u+extra.uniform(-.0018,.0018),v+extra.uniform(-.0018,.0018)) for u,v in p]
                add(rng.choice(clay),p,.00106)
                for k,(u,v) in enumerate(p):
                    a,b=p[k-1]
                    length=math.dist((a,b),(u,v))
                    if length<.024: continue
                    for j in range(int(length*183)):
                        d=extra.uniform(0,1)
                        q=extra.uniform(.001,.006)
                        add(extra.choice([grout,paint]),patch(u+(a-u)*d,v+(b-v)*d,q,q*.47,8),extra.uniform(.00116,.00145))
        # Mortar gathers along the beds and old undercoat clings unevenly
        # across the courses, leaving a smoother brick core.
        edge=random.Random(953+i)
        for k in range(348):
            t=edge.uniform(0,tau)
            f=edge.uniform(.13,.89)
            px=x+cos(t)*w*f
            pz=z+sin(t)*h*f
            if abs(px)>1.983 or (abs(px)<1.332 and pz<2.45): continue
            l=edge.uniform(.00087,.0046)
            if (pz-z+.026)%.071 >.057:
                m=edge.choice([paint,grout,crust,grout])
                l*=1.64
            elif f<.69: m=edge.choice(clay+[grout,crust])
            else: m=edge.choice([paint,crust,grout])
            add(m,patch(px,pz,l,l*edge.uniform(.23,.81),9),edge.uniform(.00119,.00146))
        fissure(x,z+w*.34,rng.uniform(-.12,.12),.28,21,.002)
    for x,z in POCKS:
        w=rng.uniform(.009,.039)
        h=rng.uniform(.014,.057)
        p=accretion(x,z,w,h,76)
        add(rng.choice([paint,grout]),p,.00041)
        add(rng.choice([grout,clay[3]]),[(x+(a-x)*.69,z+(b-z)*.66) for a,b in p],.00075)
        for j in range(18):
            q=x+rng.gauss(0,w*.85)
            if abs(q)<1.331 or abs(q)>1.984: continue
            add(rng.choice([crust,grout,paint]),patch(q,rng.gauss(z,h*.96),rng.uniform(.001,.009),rng.uniform(.002,.013),9),rng.uniform(.00088,.00121))
    for x,z,dx,dz in [(-1.377,1.929,-.172,-.35),(-1.572,2.54,-.286,.34),(-1.89,1.645,.194,-.314),
                       (1.387,1.85,.244,-.51),(1.821,2.108,-.181,.33),(1.933,1.713,-.041,.271),
                       (-.593,2.466,.489,.484),(.318,2.465,-.101,.288)]:
        fissure(x,z,dx,dz,33,.0016)
    # Clusters immediately below rusting fixing points
    for x,z in RUNS:
        for i in range(8):
            a=x+rng.gauss(0,.015)
            h=rng.uniform(.016,.114)
            w=rng.uniform(.00053,.0031)
            p=patch(a,z-h,w,h,25)
            add(rng.choice([paint,damp,wash]),p,rng.uniform(.00017,.000625))
            for j in range(4):
                dy=rng.uniform(0,h*2.18)
                add(rng.choice([paint,damp,wash,crust]),patch(a+rng.gauss(0,w*1.56),z-dy,w*rng.uniform(.2,1.18),
                    h*rng.uniform(.021,.126),9),rng.uniform(.00067,.00091))
    bits.finish()

# The supplied roof keeps its gauge, paint, channel centres, and both edge heights.
# Add shallow oil-canning between the battens and pressed-in damage to the front.
def roof_z(x,u):
    wiggle=.0012*sin(11*x+u*7)*sin(u*5)+.00076*sin(42*x+4*u)
    a=tau*10*(x+wiggle)
    height=.013*cos(a)
    for dx,dy,w,h in DENTS:
        height-=exp(-((x-dx)/w)**2-((u-dy)/h)**2)*(.007+.012*cos(a+.1))
    # Buckled crests, returning to the shared channel lows at the lip.
    for wx,drift in [(-1.1,.024),(.9,.027)]:
        if abs(x-wx)<.046:
            height-=drift*exp(-(u/.065)**2)*(1-abs(x-wx)/.046)**1.33
    return B.LIP_Z+u*.19/B.HOOD_SIZE[1]+height-.0021*sin(17*x+.6)*cos(u*7)+.001*cos(36*x-4*u)

def hood():
    rng=random.Random(SEED+7)
    lip=B.LIP_Y
    width,depth=B.HOOD_SIZE
    ironroof=bpy.data.objects[P+'Hatch_tin roof']
    surface=ironroof.data.materials[0]
    craft.grime(surface,amount=.66,height=1.1,seed=11)
    T=Surf(surface)
    streak=T.noise(T.scale(T.geo,(1,.064,1)),72,4,.69)
    stain=T.noise(T.geo,9,6,.63)
    tarnish=T.remap(T.add(streak,stain),1.1,1.305,0,.87)
    T.out('Base Color',T.mix(tarnish,T.old('Base Color'),S.linear('#874629')))
    T.out('Coat Weight',T.remap(stain,.32,.7,.63,.12))
    T.p.inputs['Coat Roughness'].default_value=.156
    T.out('Coat Normal',T.bump(streak,.00034,.5))
    # Thin overlapping patches are formed metal, not planes clipped into the waves.
    def corrugated(name,m,x0,x1,y0,y1,nx,ny,dz,existing=None):
        v,f=[],[]
        for j in range(ny+1):
            for i in range(nx+1):
                x=x0+(x1-x0)*i/nx
                u=y0+(y1-y0)*j/ny
                v.append((x,lip+u,roof_z(x,u)+dz))
                if not i or not j: continue
                k=len(v)-1
                f.append((k-nx-2,k-nx-1,k,k-1))
        if existing:
            me=existing.data
            me.clear_geometry()
            me.from_pydata(v,[],f)
            me.update()
            me.polygons.foreach_set('use_smooth',[True]*len(f))
        else:
            ob=mesh(name,m,v,f,True)
            mod=ob.modifiers.new(P+'lap','SOLIDIFY')
            mod.thickness=.0022
    corrugated('',surface,-width/2,width/2,0,depth,576,20,0,ironroof)
    # Rolled lip catches sky reflections, cracked folded seams underneath
    for x in LAPS:
        corrugated('standing seam',iron,x-.019,x+.023,-.006,depth-.01,10,23,-.0028)
        corrugated('fold',zinc,x-.019,x+.032,-.006,depth-.01,10,23,.0038)
    pins=Parts('soft solder and rivets')
    repairs=mat('salvaged sheet','#6E7065',.46,.61,23,.00065,(1,.14,1),wear='#8A4B2B',var=.68)
    for i,(x,u,w,h) in enumerate(PATCHES):
        corrugated('repair',rust if i in RUSTED_PATCHES else repairs,x-w/2,x+w/2,u-h/2,u+h/2,40,6,-.0044)
        for dx in (-.5,.5):
            xx=x+dx*(w-.026)
            for dy in (-.5,0,.5):
                yy=u+dy*(h-.026)
                pins.spin(zinc if i%3 else iron,(xx,lip+yy,roof_z(xx,yy)),
                    [(.004,-.012),(.009,-.009),(.009,-.005),(.007,.003)],(.145,0,0),12)
    # An uneven exposed raw edge, clear of the two main runoff points.
    wire('folded drip edge',repairs,[(i*.003125-1.8,lip+.0004,roof_z(i*.003125-1.8,0)-.0012) for i in range(1153)],.00225)
    for i in range(25):
        a=rng.uniform(-1.783,1.749)
        wire('red oxide at cut',rust,[(x,lip-.0006,roof_z(x,0)-.0016) for x in
            (a+j*rng.uniform(.0011,.0021) for j in range(14))],rng.uniform(.002,.0029))
    for j,y in enumerate(BATTENS):
        z=B.LIP_Z+(y-lip)*.19/1.3
        for i in range(-8,9):
            x=i*.2
            pins.spin(iron if rng.random()>.18 else zinc,(x,y,z-.056),
                      [(.006,-.012),(.007,-.009),(.007,-.003),(.009,-.002),(.009,.003)],(.145,0,0),6)
            if j==0:
                replaced=i in REPLACED_SCREWS
                screw(x,-1.162,z-.035,.0085 if replaced else .006,zinc if replaced else rust)
    pins.finish()
    # Riveted angles tying the outriggers to the cross rails at either end
    for s in (-1,1):
        for y in BATTENS:
            z=B.LIP_Z+(y-lip)*.19/1.3-.04
            box('shoe',iron,(s*1.61,y,z-.023),(.121,.072,.015),.002,(.145,0,0))
            for x in (-.045,.045):
                disc('nib',brass,(s*1.61+x,y,z-.037),.008,.014,(.145,0,0),6)
        disc('brace foot',rust,(1.61*s,-.119,2.143),.032,.032,FACE)
        disc('pin',zinc,(1.61*s,-.139,2.143),.018,.013,FACE,6)
        # turnbuckle near the middle of the stay
        for u,r,h in [(.56,.021,.108),(.481,.025,.017),(.64,.025,.017)]:
            disc('brace coupling',iron if r==.021 else zinc,(1.61*s,-.084-.636*u,2.12+.415*u),r,h,(.993,0,0),8)
    # The two hangers share a rusty angle bolted to the western strut.
    x,y,z=B.SIGN_POS
    box('sign hanger bar',rust,(x+.017,y,2.52),(.455,.031,.038),.003)
    # With the new cross piece installed the hanger rods end in the angle.
    for ob in pivot.parent.children:
        if ob.name.startswith(P+'Menu_hanger'):
            ob.data.splines[0].points[-1].co.z=2.533-z
    for s in (-1,1):
        X=x+.105*s
        disc('ferrule',brass,(X,y,2.498),.014,.021,N=8)
        screw(X,y-.016,2.523,.006,zinc)
        for j in range(4):
            disc('bound joint',copper,(X,y,2.488-j*.004),.007,.003,(0,.143,0),12)

def lacuna(parts,rng,x,y,z,w,h,m,ang=0,detail=12):
    """Vertical splinter with ragged tapered edges on a front-facing board."""
    v,f=[],[]
    taper=rng.uniform(.62,1.8)
    a,b=cos(ang),sin(ang)
    for j in range(detail+1):
        t=j/detail
        d=h*(t-.5)
        q=w*.5*max(0,sin(pi*t))**taper
        q=max(.000025,q)
        jitter=.21*w*rng.uniform(-1,1)
        for s in (-1,1):
            r=s*q*rng.uniform(.48,1.3)+jitter
            v.append((x+a*r+b*d,y,z+a*d-b*r))
        k=len(v)-2
        if j: f.append((k-2,k-1,k+1,k))
    parts.add(m,v,f)

def sign_wear():
    rng=random.Random(SEED+8)
    brassEdge=mat('distressed ochre','#AC7C39',.49,.32,79,.00033,wear='#5C4937',coat=.1)
    stain=mat('oxide red','#713021',.48,.1,42,.00012,(4,1,.36),wear='#572318',var=.49)
    rub=mat('exposed ply','#C4915F',.64,0,63,.00025,(3,1,.31),wear='#653C2E',var=.66)
    # Age in local coordinates so every scratch travels with the rocking board.
    red=bpy.data.materials[P+'Menu_lacquer']
    T=Surf(red)
    loc=T.node('TexCoord').outputs['Object']
    x,y,z=T.components(loc)
    lower=T.remap(z,-.22,-.38)
    n=T.noise(T.scale(loc,(4.,1.,.23)),29,5)
    fade=T.remap(T.add(n,T.mul(.2,lower)),.49,.86,0,.64)
    T.out('Base Color',T.mix(fade,T.old('Base Color'),S.linear('#7A261A')))
    T.out('Roughness',T.remap(n,.32,.61,.226,.58))
    T.out('Coat Weight',T.remap(n,.27,.64,.45,.02))
    brush=bpy.data.materials[P+'Menu_chalk']
    T=Surf(brush)
    n=T.noise(T.scale(T.node('TexCoord').outputs['Object'],(.94,1.,2.8)),92,4,.64)
    T.out('Base Color',T.mix(T.remap(n,.63,.75,0,.96),T.old('Base Color'),S.linear('#A34128')))
    distress=Parts('chipped keyline')
    # Keep the glyphs legible. Abrasion collects at the hand-held corners.
    for s in (-1,1):
        for i in range(KEYLINE_CHIPS):
            z=rng.uniform(-.754,-.007)
            x=s*rng.uniform(.147,.154)
            if i>40: z=rng.choice([rng.uniform(-.734,-.619),rng.uniform(-.049,-.018)])
            lacuna(distress,rng,x,-.01417+rng.uniform(-.00008,0),z,
                   rng.uniform(.0007,.005),rng.uniform(.002,min(.059,-1.8*z,1.84*(z+.76))),
                   rng.choice([rub,stain,stain,brassEdge,ash]),rng.uniform(-.048,.048),7)
        # Face washer with slotted rivet, and a darker washer behind
        disc('face washer',brassEdge,(s*.105,-.0154,-.04),.014,.0034,FACE,22,pivot)
        disc('slotted rivet',brass,(s*.105,-.0201,-.04),.0065,.0037,FACE,12,pivot)
        box('head slot',coal,(s*.105,-.0221,-.04),(.009,.0008,.0012),.0003,(0,s*.34,0),pivot)
        disc('back washer',iron,(s*.105,.0153,-.04),.014,.0034,FACE,20,pivot)
    for i in range(LOWER_CHIPS):
        x=rng.uniform(-.149,.149)
        z=rng.uniform(-.751,-.741)
        lacuna(distress,rng,x,-.0141-rng.random()*.0001,z,rng.uniform(.0006,.0042),
               rng.uniform(.002,.019),rng.choice([ash,stain,rub]),rng.uniform(-.08,.08),6)
    for i in range(FACE_CHECKS):
        x=rng.uniform(-.142,.142)
        z=rng.uniform(-.697,-.03)
        lacuna(distress,rng,x,-.01411+rng.uniform(-.00003,0),z,rng.uniform(.00044,.00154),
               rng.uniform(.003,.038),rng.choice([rub,stain,stain]),rng.uniform(-.042,.042),5)
    for x,z in OLD_HOLES:
        disc('filled fixing hole',ash,(x,-.0143,z),.0041,.0013,FACE,10,pivot)
        disc('old hole',coal,(x,-.015,z),.0025,.0007,FACE,9,pivot)
        for i in range(7):
            lacuna(distress,rng,x+rng.uniform(-.005,.005),-.01429,z-.008,rng.uniform(.001,.003),rng.uniform(.006,.023),rng.choice([rub,ash,stain]))
    distress.finish(parent=pivot)

def lamp_wear():
    rng=random.Random(SEED+9)
    global lamp_bits
    lamp_bits=[set(),set()]
    for i,lamp in enumerate(lamps):
        before=set(col.objects)
        chips=Parts('enamel losses')
        x,y,z=lamp.location
        # Trim flex inside its rose; keep the original bow below the cap.
        flex=next(o for o in lamp.children if o.name.endswith('flex'))
        for v in flex.data.splines[0].points: v.co.z=.17+(v.co.z-.17)*.626
        disc('ceiling grommet',rubber,(x,y,2.53),.021,.021,N=28)
        disc('socket ferrule',brass,(x,y,2.518),.012,.016,N=8)
        for k in range(4):
            disc('strain relief',rubber,(x,y,2.509-k*.005),.009-k*.0008,.004,N=16)
        for k in range(9):
            a=k*tau/9+.36*i
            # tiny cap studs catching light at the top of the bell
            disc('shade collar screw',brass if k%3==0 else iron,
                 (x+.03*cos(a),y+.03*sin(a),z+.147),.0045,.004,(0,pi/2,a),10)
        # Gaps and oxide in the rolled dark lip, old chips into the green.
        for j in range(RIM_CHIPS+(22 if i else 0)):
            a=rng.uniform(-pi,pi)
            da=rng.uniform(.031,.163 if i else .103)
            v,f=[],[]
            for k in range(9):
                phi=a+da*k*.125
                h=.002+rng.uniform(.001,.009)*sin(pi*k/8)
                for r,t in [(.16025,.040),(.16026,.043),(.15623,.047),(.1562-h,.047+h*.77)]:
                    v.append((x+r*cos(phi),y+r*sin(phi),z+t))
                u=k*4
                if k: f.extend([(u-4+j,u+j,u+1+j,u-3+j) for j in range(3)])
            chips.add(rng.choice([rust,ash,iron,iron,zinc]),v,f)
        en=bpy.data.materials[P+('East_' if i else 'West_')+'enamel']
        craft.vary(en,hue=.007,value=.25,rough=.11,scale=19,seed=i)
        chips.finish(sm=True)
        lamp_bits[i].update(set(col.objects)-before)

def frame_wear():
    rng=random.Random(SEED+10)
    worn=Parts('shutter splinters')
    # Exposed fingers of wood near hardware, iron burnishing at sill height.
    for s in (-1,1):
        for x,y in [(1.217,-.12216),(1.312,-.1102),(1.24,-.1102),(1.265,-.1102)]:
            for z in (.99,1.311,1.682,2.226):
                a=x*s+rng.uniform(-.005,.005)
                t=z+rng.uniform(-.041,.055)
                lacuna(worn,rng,a,y,t,rng.uniform(.002,.009),rng.uniform(.032,.138),rng.choice([tea,dust,ash]))
                for j in range(11):
                    lacuna(worn,rng,a+rng.uniform(-.006,.006),y-rng.uniform(.00006,.00023),
                           t+rng.uniform(-.071,.071),rng.uniform(.0005,.0038),rng.uniform(.003,.038),rng.choice([dust,ash,tea]),rng.uniform(-.04,.04),5)
    for j in range(71):
        lacuna(worn,rng,rng.uniform(-1.302,1.302),-.13721-rng.random()*.00032,2.405+rng.uniform(-.021,.021),
               rng.uniform(.00054,.0044),rng.uniform(.004,.085),rng.choice([tea,ash,dust]),pi/2+rng.uniform(-.034,.034),7)
    for j in range(17):
        x=(j-8)*.168
        for i in range(12):
            lacuna(worn,rng,x+rng.uniform(-.071,.071),-.1295-rng.random()*.00052,
                   rng.uniform(.149,.673),rng.uniform(.002,.009),rng.uniform(.009,.123),rng.choice([tea,dust,ash,old]),rng.uniform(-.035,.035),7)
    worn.finish()

def enamel_detail():
    """Vary apparent reflectance across enamel. Keep both built-in point sources
    and the shared camera-only strength sockets intact for the look department.
    """
    rng=random.Random(SEED+11)
    for idx,(lamp,side) in enumerate(zip(lamps,('West','East'))):
        before=set(col.objects)
        chips=Parts('flaked white enamel')
        x,y,z=lamp.location
        shade=bpy.data.materials[P+side+'_reflector']
        T=Surf(shade)
        pos=T.node('TexCoord').outputs['Object']
        rad=T.dist(pos,ZERO,(1,1,999))
        # Amber near the rim, paler at centre. Thin scorched margin.
        fade=T.remap(rad,.04,.155,1.,.416)
        soil=T.noise(pos,22,5,.66)
        fleck=T.noise(pos,153,3,.59)
        dark=T.remap(T.add(T.mul(.41,fleck),soil),.487,.748,.54,1.05)
        burn=T.remap(rad,.145,.154,1.,.53)
        factor=T.mul(T.mul(dark,fade),burn)
        for n in list(T.nt.nodes):
            if n.type=='EMISSION':
                colour=n.inputs['Color']
                c=T.mix(factor,(.024,.009,.003),tuple(colour.default_value[:3]))
                T.link(c,colour)
        # The bulb is still opal, with a faint soft cloud at the collar.
        glass=bpy.data.materials[P+side+'_EMIT_opal']
        T=Surf(glass)
        pos=T.node('TexCoord').outputs['Object']
        zlocal=T.components(pos)[2]
        fall=T.remap(zlocal,.017,.047,1.,.31)
        cloud=T.remap(T.noise(pos,69,2),.24,.76,.934,1.)
        for n in list(T.nt.nodes):
            if n.type=='EMISSION':
                colour=n.inputs['Color']
                T.link(T.mix(T.mul(fall,cloud),(.05,.02,.01),tuple(colour.default_value[:3])),colour)
        # The upper enamel was rolled under onto the inside of the shade by hand.
        for j in range(REFLECTOR_CHIPS):
            mid=rng.uniform(0,tau)
            length=rng.uniform(.013,.107)
            climb=rng.uniform(.00073,.0049)
            if j in (11,19,41): climb*=1.41
            v,f=[],[]
            for k in range(8):
                a=mid+length*k/7
                d=max(.00023,climb*sin(pi*k/7)**.43*rng.uniform(.49,1.26))
                for r in (.15305,.153-d):
                    h=.04576+(.153-r)*(.75 if r>.145 else .66)
                    v.append((x+r*cos(a),y+r*sin(a),z+h))
                if k:
                    u=k*2
                    f.append((u-2,u,u+1,u-1))
            chips.add(rng.choice([rust,ash,iron,zinc,brass]),v,f)
        # Spring retainer and washers where the reflector meets the lamp holder
        for k in range(3):
            a=tau*k/3+(.36 if side=='West' else .81)
            disc('locking nipple',brass,(x+.047*cos(a),y+.047*sin(a),z+.122),.0048,.006,N=10)
            wire('shade catch',iron,[(x+r*cos(a),y+r*sin(a),z+h) for r,h in
                [(.042,.13),(.026,.143),(.026,.157),(.017,.167),(.011,.165)]],.00165)
        for h,r in [(.057,.028),(.067,.029),(.072,.029),(.128,.035),(.155,.029)]:
            wire('ferrule roll',brass if h in (.057,.128,.155) else iron,[(x+r*cos(j*tau/56),y+r*sin(j*tau/56),z+h) for j in range(56)],.0016,True)
        chips.finish()
        lamp_bits[idx].update(set(col.objects)-before)

def pass_ironmongery():
    """Permanent fixings on the apron, bullnose, and cantilevers. The old shutter
    bolts closed on recessed iron plates below the customer edge."""
    rng=random.Random(SEED+12)
    fittings=Parts('long keeper irons')
    rivets=Parts('carriage bolts')
    damaged=Parts('hammer marks and burnish')
    strap=mat('dipped iron','#57605D',.46,.6,22,.00057,wear='#874830',var=.61)
    tin=mat('tinned brass','#A79572',.36,.74,58,.00041,(.16,1,2),wear='#615543',var=.57)
    oldred=mat('red primer','#6E3D2B',.62,.24,56,.00065,wear='#342D28',var=.66)
    fair=mat('split edge','#BC8759',.54,0,30,.00057,(.33,2,2),wear='#885636',var=.57)
    x0,x1,y0,y1=B.SILL_RECT
    # A small iron wrap shields each worn end. Keep top and plugs uncovered.
    for s in (-1,1):
        x=x1*s
        left=s<0
        steel=strap if left else tin
        fittings.cube(steel,(x,-.311,Z-.034),(.004,.41,.033))
        fittings.cube(steel,(s*1.48,-.523,Z-.035),(.146,.006,.031))
        fittings.cube(steel,(s*1.547,-.518,Z-.035),(.009,.012,.031))
        for j in range(4):
            rivets.spin(zinc,(x,-.195-.099*j,Z-.034),[(.005,-.004),(.005,.004),(.003,.006)],END,10)
        for j in range(3):
            screw(s*(1.524-j*.047),-.526,Z-.035+rng.uniform(-.002,.002),.005,brass if j else zinc)
        # Metal heel caps and square wooden pegs, marks from hammering.
        x=s*1.23
        fittings.cube(iron,(x,-.522,.789),(.099,.015,.063))
        fittings.cube(iron,(x,-.48,.732),(.098,.105,.012))
        fittings.cube(rust,(x,-.518,.743),(.098,.018,.029))
        fittings.cube(tea,(x,-.531,.769),(.036,.005,.027))
        for j in (-1,1):
            rivets.spin(zinc,(x+.029*j,-.529,.797),[(.012,-.002),(.012,.006),(.009,.009)],FACE,6)
            screw(x+.029*j,-.538,.797,.005,brass)
            rivets.spin(brass,(x+.029*j,-.531,.749),[(.007,-.012),(.007,.003),(.004,.005)],FACE,12)
        # Through bolt and keeper at the root of each diagonal.
        fittings.cube(strap,(x,-.145,.444),(.167,.039,.164))
        for i in (-1,1):
            for j in (-1,1):
                rivets.spin(zinc,(x+.064*i,-.169,.444+.058*j),[(.012,-.006),(.012,.004),(.009,.009)],FACE,6)
        for y,z in [(-.204,.538),(-.388,.728)]:
            rivets.spin(iron,(x,y,z),[(.013,-.045),(.013,.046)],END,10)
            for j in (-1,1):
                rivets.spin(tin,(x+.044*j,y,z),[(.016,-.007),(.016,.007)],END,6)
        # Keeper plates, offset on the newer side to avoid a previous split.
        x=s*(.828 if left else .952)
        fittings.cube(strap,(x,-.17,.757),(.127,.018,.087))
        fittings.cube(iron,(x,-.182,.758),(.056,.019,.08))
        fittings.cube(zinc,(x,-.192,.748),(.055,.011,.021))
        fittings.cube(coal,(x,-.199,.751),(.03,.006,.01))
        wire('bolt eye',brass,[(x-.022,-.179,.784),(x-.022,-.214,.784),
                         (x+.022,-.214,.784),(x+.022,-.179,.784)],.0062)
        for j in (-1,1):
            for k in (-1,1): screw(x+.043*j,-.179,.755+.027*k,.0068,zinc if k>0 else iron)
    # Shallow cuts on the applied lip. Old brass nails wander slightly
    # around the plug centres. Two repairs on the east end, one on the west.
    for i in range(-11,12):
        x=.12*i+rng.uniform(-.016,.016)
        screw(x,-.522,.873+rng.uniform(-.003,.003),rng.uniform(.0022,.0041),rng.choice([brass,iron,zinc]))
    for k,(x,w) in enumerate(((.557,.203),(.762,.198),(-1.257,.086))):
        m=zinc if k==1 else tin
        fittings.cube(m,(x,-.522,.872),(w,.0049,.022),(0,.004-.013*k,0))
        for j in (-1,1):
            screw(x+j*(w/2-.019),-.5246,.873,.0043,iron if k==2 else brass)
    for i in range(FASCIA_SCRAPES):
        x=rng.uniform(-1.387,1.386)
        z=rng.choice([.864,.881])+rng.uniform(-.001,.001)
        lacuna(damaged,rng,x,-.52213-rng.uniform(0,.00021),z,rng.uniform(.0005,.0036),rng.uniform(.009,.083),
               rng.choice([fair,tea,dust,ash]),pi/2+rng.uniform(-.071,.071),7)
    # Spliced apron board, riveted straps and a nailed batten to check a split.
    for k,(x,z) in enumerate([(-1.002,.352),(-.953,.614),(.672,.289),(.066,.577)]):
        ang=[.041,-.019,-.061,-.013][k]
        fittings.cube(iron if k!=1 else strap,(x,-.135,z),(.282,.013,.039),(0,ang,0))
        for j in (-.119,-.066,.062,.121):
            screw(x+j,-.142,z-j*ang+rng.uniform(-.004,.004),.006,rng.choice([zinc,brass,oldred]))
    fittings.cube(tea,(-1.004,-.133,.426),(.036,.022,.559),(0,.008,0))
    for z in (.178,.29,.49,.667): screw(-1.005,-.144,z,.005,zinc)
    # Narrow beading along the two long rails, broken and darkened at the feet.
    for z in (.146,.711,.795):
        fittings.cube(old,(0,-.164,z),(2.855,.008,.013))
        for i in range(RAIL_SCRAPES):
            x=rng.uniform(-1.409,1.409)
            lacuna(damaged,rng,x,-.16813-rng.random()*.00028,z+rng.uniform(-.004,.004),rng.uniform(.00074,.0041),
                rng.uniform(.012,.112),rng.choice([ash,tea,fair,grout]),pi/2+rng.uniform(-.025,.025),7)
    for k in range(-8,9):
        x=k*.168+.063
        for z in (.173,.685):
            rivets.spin(iron if k%4 else brass,(x,-.131,z+rng.uniform(-.011,.011)),[(.005,-.008),(.005,.001),(.002,.003)],FACE,9)
        for j in range(10):
            lacuna(damaged,rng,x+rng.uniform(-.133,.003),-.129-.0004*rng.random(),rng.uniform(.213,.591),
                   rng.uniform(.00093,.0032),rng.uniform(.014,.136),rng.choice([ash,dust,tea,grout]),rng.uniform(-.01,.01),6)
    fittings.finish(.0013)
    rivets.finish()
    damaged.finish()

def service_detail():
    rng=random.Random(SEED+13)
    band=mat('woven sleeve','#89634B',.72,0,98,.00057,wear='#726451',var=.54)
    shellac=mat('phenolic','#6A3428',.35,.16,69,.00019,wear='#352F28',coat=.33,var=.63)
    green=mat('tarnished brass','#7A855C',.58,.39,29,.00074,wear='#90643A',var=.71)
    tarnish=Parts('drag marks')
    boots=Parts('ferrules and packing')
    for j in (-1,1):
        x=-1.58+.048*j
        boots.spin(brass,(x,-.124,1.58),[(.012,-.017),(.012,-.004),(.01,0),(.008,.004)],n=8)
        boots.spin(rubber,(x,-.124,1.583),[(.008,-.004),(.008,.009),(.006,.012)],n=14)
        for i in range(6):
            boots.spin(cream if j==1 else band,(x,-.125,1.616+.004*i),
                       [(.006,-.002),(.0065,.001),(.005,.002)],(.05,.11,0),n=10)
        # Two partly exposed grommets under the wooden backboard
        boots.spin(brass,(1.675+.048*j,-.154,1.733),[(.014,-.014),(.014,.01),(.011,.014)],n=8)
        boots.spin(rubber,(1.675+.048*j,-.15,1.752),[(.011,-.012),(.011,.009),(.008,.012)],(.11,0,0),n=16)
    # Handle of a slide cut-out. One newer porcelain replacement, one black end.
    x,y,z=1.675,-.208,1.603
    box('switch plate',rust,(x+.05,y,z-.051),(.079,.011,.077),.004,(0,.032,0))
    box('slot',coal,(x+.047,y-.009,z-.05),(.014,.008,.053),.003)
    for j in (-1,1):
        screw(x+.05+.029*j,y-.007,z-.066,.0039)
    wire('cutout lever',zinc,[(x+.047,y-.01,z-.069),(x+.048,y-.03,z-.059),(x+.058,y-.039,z-.03)],.005)
    disc('lever grip',shellac,(x+.059,y-.038,z-.032),.012,.058,END,16)
    for j in (-1,1):
        disc('grip stud',brass,(x+.059+.029*j,y-.038,z-.032),.008,.003,END,10)
    # Tough enamel retains a curious constellation of screw scars.
    for i in range(44):
        xx=rng.choice([1.57,1.773])+rng.uniform(-.008,.008)
        zz=1.6+rng.uniform(-.102,.102)
        lacuna(tarnish,rng,xx,-.20365-rng.random()*.0003,zz,rng.uniform(.0006,.0034),
               rng.uniform(.002,.023),rng.choice([rust,green,iron]),rng.uniform(-.2,.2),7)
    for i in range(50):
        xx=rng.uniform(-1.672,-1.479)
        zz=rng.choice([1.326,1.597])+rng.uniform(-.016,.017)
        lacuna(tarnish,rng,xx,-.12762-rng.random()*.0003,zz,rng.uniform(.00057,.0028),
               rng.uniform(.003,.018),rng.choice([dust,ash,tea]),rng.uniform(-.03,.03),7)
    # Threaded waste coupling, lead packing, extra twists of cloth tape.
    for z in (1.411,2.882,.173):
        for i in range(5):
            h=z+i*.006
            boots.spin(iron if i%3 else green,(1.912,-.169,h),[(.051,-.003),(.053,0),(.052,.003)],(.019,0,0),28)
    for x,r,z in [(-1.865,.021,1.146),(-1.813,.012,2.057)]:
        for i in range(13):
            a=r+.001*rng.random()
            boots.spin(band if i%4 else green,(x,-.145,z+i*.0056),[(a+.001,-.003),(a+.002,0),(a+.002,.003)],(0,.116,0),20)
    # Replacement union, same through-bore but a blue-black pieced sleeve.
    boots.spin(copper,(1.912,-.169,1.746),[(.05,-.12),(.056,-.117),(.058,-.105),(.053,-.098),(.053,.089),(.058,.104),(.056,.114),(.05,.117)],n=32)
    for z in (1.691,1.821):
        boots.spin(zinc,(1.912,-.169,z),[(.053,-.008),(.057,-.007),(.057,.007),(.053,.008)],(.023,-.051,0),28)
        boots.cube(iron,(1.891,-.224,z),(.03,.016,.015))
        screw(1.891,-.233,z,.006,zinc)
    boots.finish()
    tarnish.finish()

def room_wear():
    """Unroll all three internal faces in one continuous packed data mask.
    Old fixings, soot in corners, cold joints in the lime. No space taken from
    the fan, the shelving, or the bench. Horizontal coordinate is X at back.
    """
    import numpy as np
    rng=random.Random(SEED+14)
    u=rng.uniform
    span=RX[1]+RY[1]-RY[0]
    width,height=WALL_MAP_SIZE
    xvals=np.linspace(-span,span,width,dtype='f')
    yvals=np.linspace(0,C,height,dtype='f')
    data=np.zeros((height,width,4),'f')
    data[:,:,3]=1
    def patch(x,z,w,h):
        a,b=xvals.searchsorted((x-w,x+w))
        c,d=yvals.searchsorted((z-h,z+h))
        return xvals[None,a:b]-x,yvals[c:d,None]-z,data[c:d,a:b]
    def stain(x,z,w,h,amount,channel=0):
        xx,yy,b=patch(x,z,2*w,2*h)
        q=np.exp(-1.53*((xx/w)**2+(yy/h)**2))
        b[:,:,channel]+=q*amount
    def trail(x,z,w,l,v,count):
        for i in range(count):
            h=u(.04,.5)*l
            stain(rng.gauss(x,w*.37),z-h,u(.004,.018),h,v*u(.45,1.))
    def split(x1,z1,x2,z2,w,k,depth=3):
        if depth>0:
            x=(x1+x2)/2+u(-.18,.18)*abs(z1-z2)
            z=(z1+z2)/2+u(-.21,.21)*abs(x1-x2)
            split(x1,z1,x,z,w,k,depth-1)
            split(x,z,x2,z2,w*.95,k,depth-1)
            if depth==3 and rng.random()<.42:
                split(x,z,x+(z2-z1)*u(-.52,.42),z+(x2-x1)*u(-.6,.6),w*.74,k*.55,depth-1)
            return
        dx=x2-x1
        dz=z2-z1
        xx,yy,b=patch((x1+x2)/2,(z1+z2)/2,.5*abs(dx)+2*w,.5*abs(dz)+2*w)
        t=np.clip(.5+(xx*dx+yy*dz)/(dx*dx+dz*dz+.00000001),0,1)-.5
        q=np.exp(-1.68*((xx-dx*t)**2+(yy-dz*t)**2)/(w*w))
        for j in (0,2): b[:,:,j]+=k*q
    # The deep diagonal crack from the near corner, hairlines over the shelf,
    # grease weeping from the fan. Positive U also covers the lit east return.
    for a,b,x,z in [(-1.442,3.13,-.919,2.095),(-.91,2.34,-1.06,1.721),
                   (.551,2.212,.932,2.767),(-.88,1.452,-.554,.999),
                   (1.694,3.106,1.449,2.494),(2.34,3.169,1.927,1.973),
                   (5.622,2.146,5.23,1.211),(6.03,2.8,5.595,2.01),
                   (6.46,1.933,6.99,1.33),(-6.01,2.456,-6.563,1.381),(-2.514,1.87,-1.722,2.192)]:
        split(a,b,x,z,u(.0028,.0061),u(.62,.947),6)
    # Layered ghosts where racks have come down and moved.
    for x,z,w,h in [(-.796,1.908,.755,.362),(1.117,2.23,.702,.416),
                    (6.075,1.867,.64,.932),(4.397,1.125,.745,.155),(-3.474,1.924,1.863,.129)]:
        xx,yy,b=patch(x,z,.63*w,h*.81)
        q=np.maximum(abs(xx)-.5*w,abs(yy+.016*xx)-.5*h)
        paint=.5-.5*np.tanh(q*107)
        b[:,:,1]+=paint*.184
        b[:,:,0]+=np.exp(-.52*((q-.027)/.025)**2)*.108
        for a in (-1,1):
            for t in (-1,1):
                px=x+a*(w*.5-.03)+u(-.009,.009)
                pz=z+t*(h*.5-.026)+u(-.005,.005)
                stain(px,pz,.016,.019,.6)
                stain(px,pz,.009,.008,.95,2)
                trail(px,pz,.01,u(.052,.242),.207,3)
    for i in range(27):
        x=u(-span,span)
        trail(x,C,u(.088,.406),u(.25,1.2),.165,9)
    for i in range(14):
        x=rng.choice([-1.79,1.805,-.396,.354,6.817,4.185])+u(-.294,.274)
        trail(x,rng.choice([2.42,1.34]),.143,u(.131,.51),.352,9)
    xf,_,zf=B.FAN_POS
    for a in (-1,0,1):
        trail(xf+a*.226,zf-.274,.095,.54,.215,16)
    for i in range(CLUSTERS):
        # Oil and lime blisters, from old water damage behind the counter
        x=rng.choice([u(-1.7,1.67),u(2.44,6.914),u(-6.912,-3.445)])
        z=rng.choice([u(1.06,1.63),u(1.06,2.83)])
        for j in range(BLISTERS):
            a=rng.gauss(x,.064)
            b=rng.gauss(z,.043)
            d=u(.0027,.0134)
            stain(a,b,d,d*u(.8,1.9),u(.22,.57),rng.choice((0,0,1,2)))
            stain(a,b,d*.63,d*.63,.55,2)
    im=bpy.data.images.new(P+'old fixings and tide lines',width,height,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    np.clip(data,0,1,out=data)
    im.pixels.foreach_set(data.ravel())
    im.update()
    im.pack()
    T=Surf(lime)
    n=T.node('TexImage')
    n.image=im
    n.extension='EXTEND'
    x,y,z=T.components(T.geo)
    along=T.add(x,T.mul(T.add(RY[1],T.mul(-1,y)),T.remap(x,-.01,.01,-1,1)))
    uv=T.node('CombineXYZ')
    T.link(T.remap(along,-span,span),uv.inputs[0])
    T.link(T.remap(z,0,C),uv.inputs[1])
    T.link(uv.outputs[0],n.inputs[0])
    # Gate the wall treatment to the room.
    inside=T.mul(T.remap(y,.101,.144),T.remap(T.op('ABSOLUTE',x,None),1.824,1.802))
    a,b,c=(T.mul(inside,s) for s in T.components(n.outputs[0]))
    dirt=T.mix(a,T.old('Base Color'),S.linear('#2E241D'))
    T.out('Base Color',T.mix(b,dirt,S.linear('#C5BDAB')))
    T.out('Roughness',T.op('SUBTRACT',T.old('Roughness'),T.mul(.283,a),True))
    old_normal=T.p.inputs['Normal'].links[0].from_socket
    T.out('Normal',T.bump(T.mul(c,-1),.0033,.66,old_normal))

def floor_wear():
    # Smooth walking track in grey screed. Darker toward edges and under the stove.
    T=Surf(stone)
    x,y,z=T.components(T.geo)
    path=T.dist(T.geo,(.146,2.19,F),(.763,3.49,.24))
    pits=T.noise(T.geo,117,4,.63)
    scuff=T.noise(T.scale(T.geo,(1,.46,1)),18,4,.59)
    trail=T.remap(T.add(path,T.mul(.92,scuff)),.767,1.44)
    T.out('Base Color',T.mix(T.mul(.61,trail),T.old('Base Color'),S.linear('#38383B')))
    T.out('Roughness',T.add(T.remap(scuff,.267,.68,.295,.675),T.mul(.107,trail)))
    rough=T.p.inputs['Normal'].links[0].from_socket
    T.out('Normal',T.bump(pits,.00095,.58,rough))

def sign_pigment():
    """Preserve shared brush paths, weather the edges of the dried paint along
    each stroke. Both faces use the same seed, all geometry is on the pivot."""
    rng=random.Random(SEED+15)
    crimson=mat('lacquer glimpses','#9B3324',.6,0,95,.000122,wear='#753729',var=.52)
    chalk=bpy.data.materials[P+'Menu_chalk']
    scumble=mat('rice scumble','#D4B38B',.64,0,72,.00019,(1,2,3),wear='#B14128',var=.22)
    exposed=mat('scraped core','#A77045',.65,0,84,.00018,(2,1,.25),wear='#68422B',var=.57)
    weather=Parts('dry brush and scraped corners')
    for ob in list(pivot.children):
        if not ob.name.startswith(P+'Menu_brush'): continue
        me=ob.data
        rng.seed(SEED+16)
        side=math.copysign(1,me.vertices[0].co.y)
        v,f=[],[]
        for poly in me.polygons:
            pts=[me.vertices[k].co.copy() for k in poly.vertices]
            contour=[]
            for a,b in zip(pts,pts[1:]+pts[:1]):
                delta=b-a
                length=delta.length
                normal=Vector((-delta.z,0,delta.x)).normalized()
                n=max(2,int(length/.0023))
                for j in range(n):
                    t=j/n
                    thickness=rng.uniform(-.00039,.00054)+.00021*sin(29*t)
                    if rng.random()<.07: thickness+=rng.uniform(-.0013,.0009)
                    p=a+t*delta+thickness*normal*min(1,sin(pi*t)*3)
                    contour.append(len(v))
                    v.append(tuple(p))
                if length<.028: continue
                # Combed-out streaks, occasional small islands of old lacquer.
                angle=math.atan2(delta.x,delta.z)
                for j in range(int(76*length)):
                    t=rng.uniform(.066,.941)
                    p=a+t*delta+rng.uniform(-.0027,.0027)*normal
                    lacuna(weather,rng,p.x,p.y+side*rng.uniform(.000027,.000091),p.z,
                           rng.uniform(.00038,.00142),rng.uniform(.0022,.021),
                           rng.choice([crimson,scumble,scumble,chalk]),angle+rng.uniform(-.035,.035),5)
                for j in range(int(21*length)):
                    p=a+rng.uniform(.104,.916)*delta+rng.uniform(-.009,.011)*normal
                    lacuna(weather,rng,p.x,p.y+side*rng.uniform(.000025,.000085),p.z,
                           rng.uniform(.0004,.0014),rng.uniform(.003,.024),
                           rng.choice([crimson,scumble]),angle+rng.uniform(-.026,.026),6)
            f.append(tuple(contour))
        me.clear_geometry()
        me.from_pydata(v,[],f)
        me.update()
        # tiny hairline checks run out of two long-since lost nails.
        for x,z in [(-.132,-.071),(.124,-.677)]:
            for j in range(4):
                lacuna(weather,rng,x+rng.uniform(-.0023,.0021),side*(.01432+rng.uniform(0,.000082)),
                       z+(1 if z<-.4 else -1)*.033,rng.uniform(.00047,.0017),rng.uniform(.016,.106),
                       rng.choice([ash,exposed,crimson]),rng.uniform(-.028,.028),13)
    weather.finish(parent=pivot)
    # Subtle hand-painted variation in the border line.
    for ob in pivot.children:
        if not ob.name.startswith(P+'Menu_keyline'): continue
        curve=ob.data
        oldpts=[Vector(p.co[:3]) for p in curve.splines[0].points]
        pts=[]
        for a,b in zip(oldpts,oldpts[1:]+oldpts[:1]):
            n=math.ceil((b-a).length/.011)
            for j in range(n):
                p=a.lerp(b,j/n)
                p.x+=.00049*sin(p.z*99)+rng.uniform(-.00027,.00027)
                p.z+=.00045*cos(p.x*61)+rng.uniform(-.0002,.00027)
                p.y*=.967
                pts.append(p)
        sp=curve.splines[0]
        sp.points.add(len(pts)-len(sp.points))
        for p,pos in zip(sp.points,pts):
            p.co=(*pos,1.)
            p.radius=rng.uniform(.84,1.07) if rng.random()>.08 else rng.uniform(.12,.45)
        curve.bevel_resolution=1

def rain_edge():
    """The apron of the first batten was patched with tinned steel. Tin and
    solder glint under a wet film along the exposed fold. No hanging drops."""
    rng=random.Random(SEED+17)
    galv=mat('folded zinc','#9D9F98',.332,.68,51,.00027,(.31,1,1),wear='#764728',coat=.49,var=.65)
    rivet=Parts('clinched caps')
    bands=Parts('fascia repair')
    base=B.LIP_Z+.061*.19/B.HOOD_SIZE[1]-.035
    for i,(x,w) in enumerate([(-1.589,.228),(-.997,.155),(-.124,.335),(.274,.148),(.974,.29),(1.594,.13)]):
        h=base+rng.uniform(-.0022,.002)
        m=galv if i%3==1 else (rust if i==0 else copper)
        roll=rng.uniform(-.015,.012)
        bands.cube(m,(x,-1.1626,h),(w,.005,.047),(0,roll,0))
        bands.cube(m,(x,-1.144,h-.023),(w,.04,.004),(0,roll,0))
        for j in (-1,1):
            a=x+j*(w*.5-.019)
            H=h-j*roll*w*.5
            rivet.spin(iron,(a,-1.166,H),[(.0091,-.002),(.0091,.002),(.008,.004)],FACE,14)
            rivet.spin(zinc if i%2 else brass,(a,-1.169,H),[(.006,0),(.006,.004),(.003,.006)],FACE,6)
        # A shot patch secured by fencing wire through two holes in a valley
        if i in (0,2,3):
            a=round(x*10)*.1+.05
            for u in (-.005,.003):
                y0=B.LIP_Y
                z=roof_z(a+u,.022)
                wire('stitch',zinc if i==2 else iron,[(a+u,y0+.022,z-.001),(a+u-.001,y0+.021,z+.005),
                    (a+u,y0+.088,z+.013),(a+u,y0+.091,base-.018),(a+u-.005,y0+.084,base-.032),
                    (a+u-.003,y0+.038,base-.034),(a+u,y0+.03,base-.025),(a+u,y0+.029,z-.005),
                    (a+u,y0+.022,z-.002)],.0024)
            wire('twist',rust,[(a+.0036*cos(j*.98),-1.169-j*.00095,base+.008-.00133*j+.0022*sin(j*.98)) for j in range(25)],.00184)
    bands.finish(.001)
    rivet.finish()
    # Intermittent lifted galvanising following the actual ridge silhouette.
    v,f=[],[]
    for k in range(24):
        x0=rng.uniform(-1.773,1.685)
        w=rng.uniform(.021,.094)
        for j in range(20):
            t=j/19
            x=x0+t*w
            z=roof_z(x,0)
            q=len(v)
            p=.52+.48*sin(pi*t)
            v.append((x,B.LIP_Y-.0006,z+.001))
            v.append((x,B.LIP_Y-.0027,z-.0019))
            v.append((x,B.LIP_Y-.0013,z-p*rng.uniform(.004,.008)))
            if j:
                f.extend(((q-3,q-2,q+1,q),(q-2,q-1,q+2,q+1)))
    mesh('cut edge glints',galv,v,f,True)

def inlays():
    """An old wedged plug in the rear strip and a dark, nearly flush key
    locking the split that passes through the eye. Each joint is scribed with
    distinct grain across the timber. All heights measured in fractions of mm.
    """
    R=random.Random(SEED+124)
    U=R.uniform
    inset=mat('black pitch','#372318',.52,.02,203,.00019,(.6,1,3),wear='#553421',var=.46)
    end=mat('dowel end grain','#996442',.44,.0,273,.00027,(.5,.96,2),wear='#613A24',var=.63)
    key=mat('butterfly key','#77412D',.38,0,155,.00034,(1.97,.19,1.),wear='#481E14',coat=.27,var=.54)
    sap=mat('rubbed elm','#B48855',.56,0,263,.00036,(.57,1,1),wear='#633821',var=.54)
    mottle=mat('chisel nick','#613624',.45,0,384,.0001,wear='#512F24',var=.63)
    # Rings around a tapered end-grain plug. One off-centre split wedge.
    x,y=.332,.132
    plug=Parts('mortise peg')
    for r,h,m in [(.00759,.000059,inset),(.00693,.000115,end)]:
        plug.spin(m,(x,y,Z),[(r,-.001),(r,h*.6),(r-.00019,h)],n=43)
    for i in range(9):
        a=U(0,5.8)
        da=U(.91,4.68)
        r=.00056+i*.000682
        v,f=[],[]
        for j in range(39):
            t=a+da*j/38
            R0=r*(1+.041*sin(5*t))+.00011*cos(7*t+i*.12)
            for k in (-1,1):
                d=R0+k*U(.000022,.00018)
                v.append((x-.00043+d*cos(t),y+.00028+d*sin(t),Z+.00013+.000002*i))
            l=len(v)-2
            if j: f.append((l-2,l-1,l+1,l))
        plug.add(R.choice([mottle,mottle,sap]),v,f)
    plug.cube(inset,(x,y,Z),(.0136,.00126,.00031),(0,0,-.692))
    plug.cube(sap,(x+.00024,y-.00019,Z),(.01283,.00076,.000374),(0,0,-.705))
    plug.finish()
    # Long grain of the crossing key reaches both sides of the shake.
    x,y=.401,-.038
    shape=[(-.0094,-.0171),(.0108,-.0173),(.0048,-.0003),(.0098,.016),
           (-.0107,.0152),(-.0042,.00027)]
    def pt(u,v,h):
        return (x+u+.091*v,y+v-.091*u,Z+h)
    for scale,h,m in [(1.099,.00006,inset),(1.,.000144,key)]:
        outline=[]
        for a,b in zip(shape,shape[1:]+shape[:1]):
            for j in range(17):
                t=j/17
                outline.append(tuple((u+t*(v-u))*scale+U(-.00013,.00013) for u,v in zip(a,b)))
        n=len(outline)
        verts=[pt(u*k,v*k,d) for d,k in [(-.0003,1.),(.47*h,1.),(h,.982)] for u,v in outline]
        faces=[(j+i,j+(i+1)%n,j+n+(i+1)%n,j+n+i) for j in (0,n) for i in range(n)]
        faces.append(tuple(range(n*2,n*3)))
        mesh('key in bedding',m,verts,faces)
    marks=Parts('key file strokes')
    for i in range(109):
        t=U(-.016,.015)
        w=.0041+abs(t)*.303
        s=U(-w,w)
        l=min(.0158-abs(t),U(.0011,.0092))
        width=U(.000035,.000211)
        v,f=[],[]
        for j in range(10):
            a=j/9-.5
            b=s+sin(a*4)*.00018
            for k in (-1,1):
                v.append(pt(b+k*width*cos(a*pi)*U(.61,1),t+l*a,.00015+i*.00000038))
            q=len(v)-2
            if j: f.append((q-2,q-1,q+1,q))
        marks.add(R.choice([ash,mottle,end,tea,inset]),v,f)
    marks.finish()

def pier_colour():
    """Fold each pier into half a packed map. Stains start at real anchors,
    blossom around the spalled openings and creep along hairline cracks."""
    import numpy as np
    rng=random.Random(SEED+410)
    G,U=rng.gauss,rng.uniform
    width,height=1920,2560
    X,Z0=.68,1.08
    xx=np.linspace(-X,X,width,dtype='f')
    zz=np.linspace(Z0,C,height,dtype='f')
    buf=np.zeros((height,width,4),'f')
    buf[:,:,3]=1
    def zone(x,z,w,h):
        p=x-math.copysign(1.32,x)
        a,b=xx.searchsorted((p-w,p+w))
        c,d=zz.searchsorted((z-h,z+h))
        return xx[None,a:b]-p,zz[c:d,None]-z,buf[c:d,a:b]
    def stain(x,z,w,h,alpha,channel=0):
        dx,dz,t=zone(x,z,2*w,2*h)
        t[:,:,channel]+=np.exp(-1.6*((dx/w)**2+(dz/h)**2))*alpha
    def weep(x,z,l,w,p):
        dx,dz,t=zone(x,z-l*.5,4*w+.012,l*.65)
        v=.5-dz/l
        u=dx+.012*dz+.0015*np.sin(23*v+x*147)*np.sin(4*v)+.00048*np.sin(72*v+x*9)
        a=np.clip(50*v,0,1)*np.clip(7*(1-v),0,1)
        a*=np.clip(.74+.34*np.sin(v*18+41*x)+.24*np.sin(v*44+31*z),.16,1)
        q=p*np.exp(-1.3*(u/w)**2)*a
        t[:,:,0]+=q
        t[:,:,1]+=.85*q
        t[:,:,2]+=.26*q
    for s,x,z,ang,L in tie_positions:
        for j in range(16):
            t=U(.017,L)
            stain(x+t*s,z+t*ang,.028,.032,U(.049,.22))
            if j<7:
                weep(x+s*t,z+ang*t,U(.03,.158),U(.0014,.0084),U(.23,.64))
                stain(x+s*t,z+ang*t,.023,.05,.15,1)
    # Repaired service runs. Dark packing around meter board, flap and brace.
    for x,z,w,h in [(1.675,1.603,.278,.336),(-1.58,1.465,.218,.332),
                     (1.61,2.33,.088,.602),(-1.61,2.33,.08,.58),(1.73,2.05,.054,.59),
                     (-1.635,1.92,.051,.48),(1.91,1.79,.116,1.8),(1.602,1.271,.221,.113),
                     (1.728,2.471,.13,.168),(-1.854,1.9,.108,1.7)]:
        dx,dz,t=zone(x,z,w*.5+.111,h*.5+.118)
        q=np.maximum(abs(dx+dz*.009)-w*.5,abs(dz+.013*dx)-h*.5)
        t[:,:,0]+=.36*np.exp(-.5*(np.maximum(q,0)/.012)**2)+.277*np.exp(-.5*(q/.039)**2)
        for s in (-1,1):
            for j in range(7):
                weep(G(x+s*w*.43,.019),z-h*.5+.014,U(.047,.278),U(.0013,.0083),U(.123,.586))
    for x,z,w,h in BREAKS:
        if abs(x)<1.32: continue
        stain(x,z,w*1.58,h*1.68,.47)
        for j in range(95):
            a=U(0,tau)
            r=U(.72,1.18)
            px,pz=x+cos(a)*w*r,z+sin(a)*h*r
            if abs(px)<1.33: continue
            stain(px,pz,U(.004,.026),U(.009,.041),U(.12,.46),rng.choice([0,1,2]))
            if j%7==0: weep(px,pz,U(.07,.219),U(.001,.011),.31)
    for x,z in POCKS:
        if abs(x)<1.32: continue
        stain(x,z,.044,.068,.38)
        weep(x,z,.087,.005,.36)
    for i in range(104):
        x=rng.choice([-1,1])*U(1.343,1.981)
        z=rng.choice([U(1.107,1.293),U(2.36,2.65),U(1.14,2.5)])
        for j in range(rng.randrange(9,41)):
            d=U(.0007,.005)
            k=G(x,.024)
            if abs(k)<1.33: continue
            g=G(z,.042)
            stain(k,g,d,d*U(.72,1.87),U(.41,.98),2)
            stain(k,g,d*1.33,d*1.49,U(.31,.83),rng.choice([0,1]))
    np.clip(buf,0,1,out=buf)
    im=bpy.data.images.new(P+'pier weather',width,height,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(buf.ravel())
    im.update()
    im.pack()
    T=Surf(lime)
    x,y,z=T.components(T.geo)
    outside=T.mul(T.remap(y,-.058,-.088),T.mul(T.remap(z,1.084,1.123),T.remap(T.op('ABSOLUTE',x,None),1.32,1.344)))
    # Slight warp breaks linear paint edges across the mineral deposits.
    co=T.scale(T.geo,T.scale(T.noise(T.geo,43,3,.65,True),(.013,0,.016)),'ADD')
    a,_,c=T.components(co)
    u=T.remap(T.add(a,T.remap(x,-.04,.04,1.32,-1.32)),-X+.006,X+.006)
    uv=T.node('CombineXYZ')
    T.link(u,uv.inputs[0])
    T.link(T.remap(c,Z0+.008,C+.008),uv.inputs[1])
    n=T.node('TexImage')
    n.image=im
    n.extension='EXTEND'
    T.link(uv.outputs[0],n.inputs[0])
    cloud=T.noise(T.geo,67,4,.66)
    p,q,r=(T.mul(k,outside) for k in T.components(n.outputs[0]))
    stain=T.mul(p,T.remap(cloud,.31,.69,1.14,.45))
    base=T.mix(stain,T.old('Base Color'),S.linear('#41382B'))
    base=T.mix(T.mul(q,.65),base,S.linear('#905135'))
    T.out('Base Color',T.mix(r,base,S.linear('#584230')))
    prior=T.p.inputs['Normal'].links[0].from_socket
    T.out('Normal',T.bump(T.mul(r,-1),.0026,.71,T.bump(T.mul(cloud,outside),.0033,.54,prior)))

def breeze(ob,number,period,deflection,depth,bias=0):
    """Two-axis pendulum. Small lulls and gusts modulate the swing.
    All rotations are sampled into portable, cyclic Bezier curves."""
    for j in range(97):
        t=j/96
        a=tau*t
        wind=.697+.196*cos(2*a+.81*number)+.093*sin(5*a+number)
        ob.rotation_euler.x=math.radians(depth*(wind*sin(a*9+number*1.63)+.17*cos(a*3)))
        ob.rotation_euler.y=math.radians(bias+deflection*(wind*cos(a*10+number*1.41)-.17*sin(a*3)))
        for index in (0,1):
            ob.keyframe_insert('rotation_euler',index=index,frame=-35+period*10*t)
    for fc in ob.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
        fc.modifiers.new('CYCLES')
        fc.update()

def hang_lamps():
    """Keep the rose and strain relief fixed. Flex, bulb, hardware, chips
    and filament all swing as one below the end of the rubber boot."""
    rng=random.Random(SEED+819)
    band=mat('friction tape','#574536',.59,.06,76,.00049,wear='#231D1B',var=.63)
    floss=mat('cotton twill','#997D54',.73,.0,124,.00043,wear='#805139',var=.48)
    speck=mat('fly speck','#582F1D',.56,.11,88,.00012,wear='#9A5B2C')
    for i,lamp in enumerate(lamps):
        origin=lamp.location.copy()
        x,y,z=origin
        # Existing details per shade are batched in world metres.
        shade=next(o for o in lamp.children if o.name.endswith('_shade'))
        def dent(co):
            x,y,z=co
            r=math.hypot(x,y)
            a=math.atan2(y,x)
            f=max(0,(r-.085)/.075)**1.7
            q=.00093*cos(5*a+i)+.00055*sin(9*a+i*4)
            if i:
                q+=.0109*exp(-((a+1.369)/.187)**2)-.0034*exp(-((a+1.071)/.198)**2)
                q+=.0033*exp(-((a+2.612)/.211)**2)
            else:
                q-=.0049*exp(-((a+2.47)/.154)**2)
            return Vector((x-.42*q*f*cos(a),y-.42*q*f*sin(a),z+q*f))
        for v in shade.data.vertices: v.co=dent(v.co)
        for ob in lamp_bits[i]:
            if ob.name.startswith((P+'enamel losses',P+'flaked white')):
                for v in ob.data.vertices:
                    v.co=origin+dent(v.co-origin)
                ob.data.update()
            if ob.parent==root and not ob.name.startswith((P+'ceiling grommet',P+'socket ferrule',P+'strain relief')):
                ob.parent=lamp
                ob.location-=origin
        shade.data.update()
        # Tiny clusters around the rolled rim and scorch marks near the socket.
        spots=Parts('shade dust')
        U=rng.uniform
        for j in range(17 if i else 11):
            a=U(0,pi)
            r=U(.079,.14)
            for k in range(rng.randint(4,12)):
                theta=rng.gauss(a,.082)
                R=min(.143,max(.071,rng.gauss(r,.0054)))
                size=U(.00041,.0025)
                v=[]
                for l in range(9):
                    t=tau*l/9
                    dr=R+size*U(.65,1.1)*sin(t)
                    angle=theta+size*U(.58,1.43)*cos(t)/R
                    z0=.05136+(.145-dr)*.6 if dr>.105 else .0754+(.105-dr)/3
                    v.append(dent((dr*cos(angle),dr*sin(angle),z0)))
                spots.add(rng.choice([speck,rust,ash,dust]),v,[tuple(range(9))])
        spots.finish(parent=lamp)
        # Repaired splice on one drop. Frayed cloth under the last turns.
        sleeve=Parts('braided flex')
        for j in range(8 if i else 3):
            t=.278+j*.0051 if i else .178+j*.0045
            a=pi*(t-.17)/.22536
            r=U(.006,.0087) if i else .006
            sleeve.spin(band if j%4 else floss,(.004*sin(a),0,t),
                      [(r,-.004),(r+.0004,.002),(r-.0004,.0037)],(.04,.125,0),14)
        sleeve.finish(parent=lamp)
        if i:
            for j in range(3):
                wire('frayed flex',floss,[(.006,-.003,.312),(.014,-.006,.306),
                     (.016+.002*j,-.003,.295),(.015+.004*j,-.006,.286-j*.004)],.00075,parent=lamp)
        # Fixed pivot at the lower edge of the strain relief.
        hinge=S._obj(P+'pendulum',None,(x,y,2.491),ZERO,root,col)
        lamp.parent=hinge
        lamp.location=origin-hinge.location
        breeze(hinge,i+1,31.3 if i else 33.2,1.69 if i else 1.94,1.19 if i else .86,-.36 if i else -.08)

def pull_cord():
    """The little china spool and weighted blind cord on the right brace."""
    flax=mat('polished hemp','#AF8652',.61,.02,109,.00014,(1,1,.3),wear='#624021',var=.53)
    black=mat('ironwood toggle','#693728',.34,.07,61,.00036,(1,1,.27),wear='#9F7444',coat=.26)
    pivot_pos=(1.56,-.213,2.061)
    wire('pull bracket',iron,[(1.554,-.122,2.093),(1.559,-.147,2.098),(1.559,-.193,2.098),
         (1.56,-.214,2.091),(1.56,-.213,2.068)],.0052)
    disc('pull guide',cream,(1.56,-.213,2.075),.013,.018,N=18)
    disc('pull gland',brass,(1.56,-.213,2.064),.009,.011,N=10)
    hinge=S._obj(P+'cord fulcrum',None,pivot_pos,ZERO,root,col)
    for i in (-1,1):
        wire('twisted linen',flax if i<0 else dust,[(i*.0014*cos(j*.74),i*.0014*sin(j*.74),
             -.314*j/107) for j in range(108)],.00161,parent=hinge)
    pull=Parts('turned pull')
    pull.spin(black,ZERO,[(.004,-.374),(.012,-.37),(.016,-.362),(.0165,-.356),
              (.013,-.349),(.009,-.343),(.007,-.333),(.008,-.325),(.011,-.32),(.011,-.313),(.005,-.309)],n=23)
    pull.spin(brass,ZERO,[(.006,-.315),(.009,-.311),(.008,-.307),(.004,-.305)],n=17)
    for z,r in [(-.36,.0168),(-.356,.017),(-.339,.0099),(-.321,.0111)]:
        pull.spin(brass if z<-.35 else copper,(0,0,z),[(r,-.001),(r+.0007,0),(r,.0011)],n=22)
    pull.finish(parent=hinge)
    wire('lanyard loop',flax,[(0,0,-.372),(.006,-.001,-.376),(.014,-.002,-.397),
                          (.009,-.002,-.405),(.002,-.001,-.406),(-.009,.001,-.391),
                          (-.004,0,-.372)],.00184,parent=hinge)
    hinge.scale.z=.776
    breeze(hinge,6,27.9,4.7,1.81,-1.1)

def apron_weather():
    """Gradient follows rain, splashed muck and a lime-rich tide line.
    Scuffs and oil marks are concentrated under the prep and serving zones."""
    painted=bpy.data.materials[P+'Hatch_lower boards']
    pale=mat('salvaged plank','#698176',.56,.0,32,.00091,(2,1,.12),wear='#97805B',var=.58)
    worn=mat('stripped cedar','#8F694B',.53,0,41,.00061,(2.1,1,.15),wear='#4E3729',var=.59)
    for ob in hatch.children:
        if 'apron' not in ob.name: continue
        i=round(ob.location.x/.168)
        if i in (-6,3):
            ob.data.materials[0]=worn
        elif i in (-3,6):
            ob.data.materials[0]=pale
        elif i==2:
            ob.data.materials[0]=painted
    for m in (painted,worn,pale,bpy.data.materials[P+'Hatch_shutter paint']):
        T=Surf(m)
        x,y,z=T.components(T.geo)
        noise=T.noise(T.geo,11,6,.66)
        grit=T.noise(T.geo,72,4,.63)
        dustiness=T.noise(T.scale(T.geo,(7,2,.33)),14,5,.66)
        brush=T.remap(T.add(dustiness,T.mul(.48,noise)),.499,.919)
        spot=T.add(T.mul(.21,noise),T.mul(.103,grit))
        high=T.add(z,T.mul(-1,spot))
        splash=T.remap(high,.238,.011)
        tide=T.remap(T.op('ABSOLUTE',T.add(high,-.061),None),.023,.003)
        tide=T.mul(tide,T.remap(grit,.348,.646,0,.65))
        c=T.old('Base Color')
        for px,pz,w,h in ([(-.421,.246,.239,.094),(.319,.58,.126,.087),(.785,.301,.213,.08)] if m==painted else []):
            v=T.dist(T.geo,(px,-.13,pz),(w,.056,h))
            k=T.remap(T.add(v,T.add(T.mul(.89,noise),T.mul(.86,grit))),1.52,1.034)
            c=T.mix(k,c,T.mix(brush,S.linear('#6B4737'),S.linear('#B28C5C')))
        # Shed grease down from the nosing in narrow vertical trails.
        val=T.mul(x,0)
        for a,h in [(-1.22,.31),(-.764,.27),(-.428,.19),(-.336,.355),(.018,.29),(.208,.336),(.69,.222),(1.121,.431)]:
            if m==pale and min(abs(a+.504),abs(a-1.008))>.185: continue
            if m==worn and min(abs(a+1.008),abs(a-.504))>.183: continue
            dx=T.remap(T.op('ABSOLUTE',T.add(x,-a),None),.081,.009)
            dz=T.remap(T.add(z,T.mul(.084,noise)),.803-h,.843-h)
            val=T.add(val,T.mul(dx,dz))
        grease=T.mul(T.mul(val,T.remap(dustiness,.46,.647)),T.remap(z,.87,.841))
        c=T.mix(T.mul(.89,grease),c,S.linear('#241F17'))
        c=T.mix(T.mul(splash,T.remap(noise,.352,.658,.35,.92)),c,S.linear('#1C201B'))
        c=T.mix(tide,c,S.linear('#8C785D'))
        rub=T.remap(T.add(brush,T.mul(.61,grit)),1.162,1.278)
        T.out('Base Color',T.mix(T.mul(.52,rub),c,S.linear('#8A7053')))
        T.out('Roughness',T.remap(T.add(brush,T.add(grease,splash)),.15,1.72,.68,.229))
        T.out('Coat Weight',T.remap(T.add(splash,grease),.25,1.39,.008,.37))
        prior=T.p.inputs['Normal'].links[0].from_socket
        T.out('Normal',T.bump(dustiness,.00169,.53,prior))

def old_paste():
    """Fragments of earlier coverings caught under nails, no shop type."""
    rng=random.Random(SEED+730)
    U=rng.uniform
    glue=mat('yellowed starch','#756749',.77,0,92,.00073,wear='#514135',var=.64)
    papers=[mat('waste paper',h,.78,.0,47,.00082,(1,1,2.5),wear='#614932',var=.63)
            for h in ('#B6A681','#957046','#6E8276','#B59B78','#845040')]
    # Thin paper perimeter peels forward in irregular strips.
    def torn(x,y,z,w,h,roll,j,edge):
        v,f=[],[]
        n=41
        for k in range(n):
            t=k/(n-1)
            dx=(t-.5)*w
            lo=-h*(.12+.16*cos(t*6+j)+.13*cos(t*11)+U(.011,.37))
            if k%13==5: lo+=h*.25
            hi=h*(.42+U(-.041,.066))
            for i in range(4):
                r=i/3
                dz=lo+(hi-lo)*r
                bulge=sin(pi*t)**2
                depth=(1-r)**5*(.0007+.006*bulge)*edge
                v.append((x+dx+roll*dz,y-.0008-depth-.00067*sin(8*t+j)*bulge,z+dz-roll*dx))
            if k:
                a=4*k
                f.extend((a+i-4,a+i,a+i+1,a+i-3) for i in range(3))
        ob=mesh('pasted fragment',papers[j] if edge else glue,v,f)
        ob.modifiers.new(P+'rag paper','SOLIDIFY').thickness=.00048
    for i,(x,y,z,w,h,a) in enumerate([(.153,-.129,.583,.097,.105,.061),
            (.178,-.129,.519,.052,.038,-.12),(-.311,-.13,.62,.093,.043,.004),
            (1.451,-.091,1.516,.116,.134,.108),(1.495,-.091,1.411,.048,.055,.126),
            (-1.72,-.091,1.379,.085,.123,-.093),(-1.44,-.091,1.569,.069,.058,-.094)]):
        torn(x,y,z,w,h,a,i%5,0)
        torn(x+.002,y-.0019,z+.004,w*.89,h*.81,a,i%5,1)
        if i in (0,3,5):
            screw(x-.31*w,y-.003,z+.253*h,.0041,iron)

def closure():
    """A keeper chain, open brass lock, bent hooks and hammered patch."""
    rng=random.Random(SEED+162)
    U=rng.uniform
    pewter=mat('fish tin','#758279',.47,.69,26,.00057,(1,1,3),wear='#955438',var=.69)
    bronze=mat('worn lock','#AC7735',.39,.75,71,.00074,wear='#536655',var=.67)
    latch=Parts('patch and rivets')
    for x,z,w,h,angle in [(.48,.39,.144,.181,.081),(-.338,.226,.131,.103,-.063)]:
        v,f=[],[]
        for i in range(7):
            for j in range(7):
                dx=w*(i/6-.5)
                dz=h*(j/6-.5)
                y=-.132-.0021*sin(2*i)*cos(1.8*j)
                if (i,j)==(6,6): y-=.019
                v.append((x+dx+angle*dz,y,z+dz-angle*dx))
                k=len(v)-1
                if i*j: f.append((k-8,k-1,k,k-7))
        ob=mesh('hammered patch',pewter,v,f)
        ob.modifiers.new(P+'tin gauge','SOLIDIFY').thickness=.0026
        for j in (-1,1):
            for k in (-1,0,1):
                dx,dz=j*w*.419,k*h*.404
                if k==1 and j==1: continue
                t=x+dx+angle*dz
                u=z+dz-angle*dx
                latch.spin(rust,(t,-.133,u),[(.009,-.003),(.008,.002)],FACE,11)
                screw(t,-.136,u,.005,rng.choice([iron,zinc,brass]))
        for j in range(4):
            t=z+(.5-j/3)*h*.54
            wire('tin rib',copper,[(x+dx,-.134,t-angle*dx) for dx in [-.043,-.035,.025,.041]],.0021)
    latch.finish()
    for j,x in enumerate([-.564,-.375,.258,.627,1.103]):
        h=.769+U(-.018,.009)
        r=U(.018,.029)
        box('hook foot',iron if j!=1 else zinc,(x,-.17,h),(.03,.012,.051),.003,(0,U(-.08,.11),0))
        screw(x,-.176,h+.013,.0056,zinc)
        wire('bent cup hook',rust if j%3 else brass,[(x,-.172,h-.009),(x,-.18,h-.017)]+[
             (x+.014*sin(t*pi/14),-.18-r*(1-cos(t*pi/12)),h-.018-r*sin(t*pi/12)) for t in range(14)],.0045)
    # Pair of eyes bent from round stock. Hangs clear of crossrail and cable.
    link=S._obj(P+'lock swing',None,(.952,-.214,.784),ZERO,root,col)
    for j in range(8):
        a=.71+pi/2*j
        wire('keeper link',rust if j%3==2 else zinc,[(.010*cos(a)*cos(k*tau/24),.010*sin(a)*cos(k*tau/24),
                 -.011-j*.027+.017*sin(k*tau/24)) for k in range(24)],.00286,True,link)
    wire('staple',iron,[(-.018,0,-.257),(-.018,0,-.226)]+[
         (-.018*cos(t*pi/18),0,-.224+.018*sin(t*pi/18)) for t in range(19)]+[(.018,0,-.239)],.0046,parent=link)
    box('padlock',bronze,(0,0,-.269),(.064,.026,.044),.005,(0,.027,0),link)
    disc('barrel',brass,(0,-.014,-.268),.012,.004,FACE,23,link)
    disc('key hole',coal,(0,-.016,-.266),.0031,.001,FACE,12,link)
    box('key slot',coal,(0,-.0162,-.271),(.004,.001,.009),.0003,parent=link)
    for x in (-.024,.024):
        disc('lock stud',zinc,(x,-.013,-.257),.0028,.003,FACE,9,link)
    breeze(link,3,24.7,2.11,1.65,.63)

def board_repairs():
    """Mineral trails below the hangers cross the paint and rice strokes.
    Board-space coordinates stay registered while the sign rocks."""
    rng=random.Random(SEED+626)
    U=rng.uniform
    for tag in ('chalk','lacquer','ochre'):
        T=Surf(bpy.data.materials[P+'Menu_'+tag])
        tc=T.node('TexCoord')
        tc.object=pivot
        v=tc.outputs['Object']
        x,y,z=T.components(v)
        tr=T.noise(T.scale(v,(1,1,.082)),223,3,.62)
        wear=T.noise(v,37,5,.68)
        fine=T.noise(v,221,3,.61)
        mask=0
        for u,L in [(-.112,.312),(-.098,.235),(.101,.49),(.116,.29),(.085,.154)]:
            dx=T.op('ABSOLUTE',T.add(T.add(x,-u-.012),T.mul(.024,wear)),None)
            w=T.remap(dx,.009,.002)
            k=T.mul(T.remap(z,-L,-L+.094),T.remap(z,-.026,-.049))
            mask=T.add(mask,T.mul(w,k))
        tide=T.mul(mask,T.remap(tr,.304,.646,.014,.77))
        c=T.old('Base Color')
        if tag=='chalk':
            # Brush crumbs follow longitudinal splits and abraded islands.
            grit=T.add(T.add(T.mul(.33,wear),T.mul(.47,tr)),T.mul(.44,fine))
            scuff=T.remap(grit,.732,.822,0,.958)
            c=T.mix(scuff,c,S.linear('#923F27'))
            c=T.mix(T.remap(T.add(fine,T.mul(.44,wear)),.743,1,.0,.59),c,S.linear('#BC956B'))
            T.out('Normal',T.bump(grit,.0012,.43))
        if tag=='lacquer':
            edge=T.remap(T.op('ABSOLUTE',x,None),.132,.158)
            low=T.remap(z,-.638,-.759)
            tide=T.add(tide,T.mul(low,T.remap(wear,.38,.72,.08,.58)))
            rough=T.mul(edge,T.remap(T.add(wear,T.mul(tr,.67)),.789,.977))
            c=T.mix(rough,c,S.linear('#946042'))
            T.out('Roughness',T.remap(T.add(tr,T.mul(-.32,tide)),.22,.66,.23,.61))
            T.out('Normal',T.bump(tr,.0012,.46,T.bump(wear,.002,.34)))
        T.out('Base Color',T.mix(tide,c,S.linear('#66412E')))
    patina=mat('old corner brass','#956935',.47,.68,80,.00044,(1,1,2),wear='#466653',var=.64)
    foot=Parts('bent splint')
    # A single folded brass shoe under the damaged corner, soldered at one end.
    xs=[-.1596,-.144,-.126,-.104,-.086,-.078]
    heights=[.044,.043,.022,.019,.015,.009]
    v,f=[],[]
    for j,x in enumerate(xs):
        for y,z in [(.014,-.746),(.0147,-.76),(.011,-.762),(-.013,-.762),
                    (-.0156,-.759),(-.0154,-.759+heights[j])]:
            v.append((x,y,z+U(-.00048,.00047)))
        if j:
            a=j*6
            f.extend((a+i-6,a+i-5,a+i+1,a+i) for i in range(5))
    o=mesh('corner shoe',patina,v,f,parent=pivot)
    o.modifiers.new(P+'brass gauge','SOLIDIFY').thickness=.0013
    for x,z in [(-.149,-.734),(-.11,-.75),(-.093,-.751)]:
        foot.spin(iron,(x,-.016,z),[(.0046,-.002),(.0046,.001),(.0036,.002)],FACE,12)
    # Stapled top split. A series of short open checks leads to the old holes.
    for x,z in [(.13,-.05),(.132,-.109),(-.125,-.682)]:
        wire('board staple',zinc if z>-.1 else iron,[(x-.013,-.013,z+.003),(x-.012,-.016,z+.002),
             (x-.008,-.017,z+.002),(x+.011,-.017,z-.002),(x+.012,-.014,z-.003)],.00178,parent=pivot)
        for k in range(4):
            lacuna(foot,rng,x+U(-.003,.003),-.01437,z-.011,U(.00068,.0026),U(.02,.097),
               rng.choice([dust,ash,coal]),U(-.031,.041),9)
    for i in range(55):
        x=U(-.149,-.085)
        lacuna(foot,rng,x,-.0163,-.756+U(-.0028,.008),U(.00048,.0018),
               U(.001,.004),rng.choice([brass,ash,rust,copper]),U(-1.6,1.6),5)
    foot.finish(parent=pivot)

def flashing():
    """Corrosion starts along fasteners and folded edges, compact scuffs
    expose brighter zinc in the predominantly dull metal."""
    rng=random.Random(SEED+713)
    U=rng.uniform
    galv=bpy.data.materials[P+'folded zinc']
    for m in (galv,bpy.data.materials[P+'Hatch_angle iron']):
        T=Surf(m)
        grain=T.noise(T.scale(T.geo,(1.,1.,.29)),146,4,.67)
        area=T.noise(T.geo,24,5,.61)
        mark=T.add(T.mul(.72,grain),T.mul(.51,area))
        oxide=T.remap(mark,.686,.799,.054,.96)
        T.out('Base Color',T.mix(oxide,T.old('Base Color'),S.linear('#85462D')))
        T.out('Metallic',T.remap(oxide,.18,.83,.68,.23))
        T.out('Roughness',T.remap(mark,.412,.772,.22,.721))
        T.out('Coat Weight',T.remap(mark,.34,.798,.37,.048))
        T.out('Normal',T.bump(grain,.00088,.41,T.bump(area,.00132,.49)))
    f=Parts('solder and local pits')
    z0=B.LIP_Z+.061*.19/B.HOOD_SIZE[1]-.035
    for x,w in [(-1.589,.228),(-.997,.155),(-.124,.335),(.274,.148),(.974,.29),(1.594,.13)]:
        for s in (-1,1):
            a=x+s*(w*.5-.019)
            for j in range(45):
                b=rng.gauss(a,.0081)
                z=U(-.018,.009)
                lacuna(f,rng,b,-1.1655-U(0,.00053),z0+z,U(.0006,.0039),U(.002,.012),
                       rng.choice([rust,rust,iron,zinc,copper]),U(-.4,.4),5)
            for j in range(18):
                b=U(x-.47*w,x+.47*w)
                lacuna(f,rng,b,-1.1658-U(0,.00024),z0+s*.019+U(-.002,.002),U(.00059,.003),
                    U(.004,.021),rng.choice([rust,iron,zinc]),pi/2+U(-.23,.23),6)
    f.finish()
    # Weather fasteners. Three surviving S hooks for a roll-down cover.
    for i,x in enumerate([-1.737,.736,1.522]):
        roll=U(-.3,.25)
        disc('awning rivet',iron,(x,-1.138,z0-.022),.01,.013,N=8)
        wire('attachment eye',zinc,[(x+.014*cos(t*tau/28),-1.138,
             z0-.034+.012*sin(t*tau/28)) for t in range(28)],.0031,True)
        origin=(x,-1.138,z0-.044)
        pivot2=S._obj(P+'cover hook',None,origin,ZERO,root,col)
        v=[(-.007,-.006,-.012),(-.009,.003,-.004),(-.005,.008,.003),(.004,.006,.004),
           (.008,.002,-.006),(.004,-.001,-.016),(-.008,-.004,-.028),(-.011,-.005,-.034),
           (-.008,-.005,-.044),(.003,-.002,-.047),(.009,.002,-.042),(.011,.004,-.035)]
        wire('cover S',brass if i==0 else rust,v,.00347,parent=pivot2)
        pivot2.rotation_euler.z=roll
        breeze(pivot2,i+3,13+i*2,6.3,3.11,-1.4)

def floor_outlet():
    """Cast waste strainer in the wet screed in front of washstand.
    Keep it nearly flush, well behind the cloth, in the blue return."""
    rng=random.Random(SEED+42)
    x,y=.77,4.16
    U=rng.uniform
    d=Parts('drain bed')
    dark=mat('old iron grate','#68645C',.44,.46,38,.00086,wear='#523A28',var=.54)
    tar=mat('tarred bed','#292622',.64,.23,63,.00081,(.61,1,1),wear='#544A37')
    d.spin(tar,(x,y,F),[(.163,-.001),(.159,.00036)],n=60)
    d.spin(dark,(x,y,F),[(.133,.00018),(.13,.002),(.125,.003)],n=56)
    d.spin(coal,(x,y,F),[(.111,.0025),(.111,.0033)],n=56)
    for r in (.111,.126):
        wire('rim cast',(dark if r<.12 else copper),[(x+r*cos(t*tau/60),y+r*sin(t*tau/60),F+.003)
              for t in range(60)],.0023,True)
    a=.327
    for i in range(-6,7):
        u=i*.016
        w=math.sqrt(.112**2-u*u)
        d.cube(dark if i!=4 else copper,(x+u*cos(a),y+u*sin(a),F+.004),(.008,2*w,.0032),(0,0,a))
    d.cube(copper,(x,y,F+.0056),(.218,.012,.003),(0,0,a))
    for i in range(4):
        t=a+.5*pi*i
        d.spin(zinc if i==1 else rust,(x+.119*cos(t),y+.119*sin(t),F+.003),
              [(.0058,-.0005),(.0058,.0015),(.0047,.0021)],n=9)
    # Rough cold joint and worn adjacent edges. Hair cracks radiate slightly.
    for j in range(6):
        a=j*1.047+U(-.37,.25)
        xx,yy=x+.141*cos(a),y+.141*sin(a)
        w=U(.0018,.0054)
        for k in range(rng.randrange(7,23)):
            b=U(-.51,.51)+a
            l=U(.009,.046)
            X,Y=xx+cos(b)*l,yy+sin(b)*l
            q=F+.00012+.00001*j
            W=w*U(.71,1.08)
            d.add(tar,[(xx-w*sin(b),yy+w*cos(b),q),(xx+w*sin(b),yy-w*cos(b),q),
                      (X+W*sin(b),Y-W*cos(b),q),(X-W*sin(b),Y+W*cos(b),q)],[(0,1,2,3)])
            w=W
            xx,yy=X,Y
    d.finish()
    T=Surf(stone)
    v=T.dist(T.geo,(x,y,F),(.304,.415,.19))
    scuff=T.noise(T.geo,23,5,.69)
    patches=T.noise(T.geo,3.48,5,.57)
    wet=T.remap(T.add(v,T.mul(scuff,.87)),1.55,.78)
    clumps=T.remap(T.add(patches,T.mul(scuff,.48)),.873,.998)
    wet=T.op('MAXIMUM',wet,clumps)
    T.out('Base Color',T.mix(T.mul(.76,wet),T.old('Base Color'),S.linear('#302D24')))
    T.out('Roughness',T.add(T.mul(T.old('Roughness'),T.add(1,T.mul(-1,wet))),T.mul(wet,.247)))
    T.out('Coat Weight',T.mul(.35,wet))

def exposed_fibres():
    """Tiny highlights on short, exposed lips where utensils have dug into
    the wood along joints. Geometry tapers back into the same plank."""
    rng=random.Random(SEED+377)
    U=rng.uniform
    straw=mat('torn out fibres','#C69764',.49,.03,289,.00022,(.18,1,1),wear='#7D5537',var=.59)
    fibres=Parts('bruised grain')
    for x,y in [(.348,-.211),(.061,-.211),(.307,-.071),(.415,-.071),(.239,.086),
            (.368,.086),(.082,-.37),(.292,-.37),(.398,-.038),(.304,.032),
            (.347,-.232),(.381,-.128),(.312,-.314),(.112,-.318),(.272,.068)]:
        for j in range(23):
            w=U(.000092,.00043)
            l=U(.0008,.0098)
            cx,cy=rng.gauss(x,.013),rng.gauss(y,.0031)
            sign=1 if cy>y else -1
            if abs(cy-y)<.002: cy=y+sign*U(.00157,.0028)
            h=U(.000042,.000244)
            a=U(-.093,.096)
            v,f=[],[]
            for k in range(6):
                t=k/5
                dx=(t-.5)*l
                dy=dx*a+w*.28*sin(t*4.3)
                r=w*max(.017,sin(pi*t))*U(.56,1.3)
                for sx,z in [(-r,-.000034),(.08*r,h*sin(t*pi)),(r,-.000036)]:
                    v.append((cx+dx,cy+dy+sx,Z+z))
                q=len(v)-3
                if k: f.extend([(q-3,q,q+1,q-2),(q-2,q+1,q+2,q-1)])
            fibres.add(rng.choice([straw,dust,ash,tea,tea]),v,f)
    fibres.finish()

def tile_repairs():
    """A wash of rusty water from the pipe runs through the two tile beds.
    Bent comb lines in brown cement, with crumbs of glaze left in the corners."""
    rng=random.Random(SEED+863)
    U=rng.uniform
    biscuit=mat('exposed biscuit','#B18861',.78,0,117,.00071,wear='#714733',var=.53)
    glaze=mat('remnant glaze','#9DA897',.31,.04,39,.00024,wear='#78583E',var=.58,coat=.22)
    fill=mat('pointing cement','#594B35',.77,0,57,.0012,wear='#302F24',var=.75)
    flakes=Parts('tile biscuit and grout')
    def chip(x,y,z,r,m):
        v=[]
        for j in range(12):
            a=j*tau/12
            d=U(.54,1.06)*r
            v.append((x+d*cos(a),y,z+.73*d*sin(a)))
        flakes.add(m,v,[tuple(range(12))])
    for s,i,j in sorted(LOST_TILES):
        x=s*1.714+(i-1.5)*.139
        z=.08+j*.138
        box('empty bed',fill,(x,-.1027,z),(.134,.0024,.133),.001)
        for k in range(147):
            dx=U(-.061,.061)
            dz=U(-.064,.064)
            if k<65: dz=U(.051,.064)*rng.choice([-1,1])
            chip(x+dx,-.1043-U(.00001,.0022),z+dz,U(.00094,.0077),rng.choice([grout,biscuit,fill]))
        for dx,dz in [(-.062,.065),(.062,-.062)]:
            ax=math.copysign(1,dx)
            az=math.copysign(1,dz)
            for h,m,scale in [(-.108,biscuit,1.13),(-.111,glaze,1.)]:
                p=[(x+dx,h,z+dz),(x+dx-.045*ax*scale,h,z+dz)]
                for k in range(1,12):
                    u=k/12
                    p.append((x+dx-.045*ax*(1-u)*scale,h,z+dz-az*scale*(.031*u+U(-.004,.004))))
                p.append((x+dx,h,z+dz-.031*az*scale))
                flakes.add(m,p,[tuple(range(len(p)))])
    for s,i,j in [(1,1,7),(1,0,6),(-1,1,6),(-1,2,7),(-1,2,5),(1,2,4)]:
        x=s*1.714+(i-1.5)*.139
        z=.08+j*.138
        dx=U(-.039,.061)
        for k in range(22):
            t=.066-.006*k
            b=dx+U(-.007,.005)
            r=U(.00047,.0017)
            flakes.add(fill,[(x+dx-r,-.1147,z+t),(x+dx+r,-.1147,z+t),
                        (x+b+.001,-.1147,z+t-.006),(x+b-.001,-.1147,z+t-.006)],[(0,1,2,3)])
            if k%4==0:
                chip(x+b,-.11486,z+t-.006,U(.0011,.0057),biscuit)
            dx=max(-.061,min(.061,b))
    flakes.finish()
    for ob in col.objects:
        if ob.name.startswith(P+'junction lid'):
            ob.rotation_euler.y=.046 if ob.location.x>0 else -.028
        if ob.name.startswith(P+'rolled cover'): ob.rotation_euler.y=-.034
        if ob.name.startswith(P+'meter board'): ob.rotation_euler.y*=2.6
