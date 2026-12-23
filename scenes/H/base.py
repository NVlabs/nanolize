"""The answer  |  H  |  metres, +Y from viewing room to plot, +X to GUIDO, Z up.

Shared survey and proxy set. See CONTRACT.md for ownership. Constant calculations
are independent of bpy so the survey can be read by plain Python too.
"""
import sys, os, math, json
from math import sin, cos, radians, pi
from collections import namedtuple

FPS = 24
RESOLUTION = (3840,2160)
FRAMES = {'S1':61,'S2':62,'S3':87}
FIRST = {'S1':1,'S2':62,'S3':124}
GO_FRAME = 18                      # S3, H141, film 3373, bar 49.1
GET_ZERO = 102*3600 + 38*60
GMT_ZERO = 20*3600 + 10*60
START_TICKS = {'S1':30*FPS, 'S2':53*FPS-79, 'S3':53*FPS-17}
def shot_id():
    """build.py starts one fresh process per shot, including --preview children."""
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    return args[args.index('--shot')+1].upper() if '--shot' in args else 'S2'

def seconds(frame, sid=None):
    """Seconds past 102:38:00 GET / 20:10:00 GMT, fractional. No time warp."""
    return (START_TICKS[sid or shot_id()] + frame-1) / FPS

def at_second(sec, sid=None):
    return 1 + sec*FPS - START_TICKS[sid or shot_id()]

def insert_frame(frame, sid=None):
    """Map S3-local performance keys to this build. S2 ends before S3 f1."""
    return at_second(53,sid) + frame - GO_FRAME

def clock(frame, sid=None, gmt=False):
    t = int(math.floor(seconds(frame, sid))) + (GMT_ZERO if gmt else GET_ZERO)
    return ('%02d' if gmt else '%03d') % (t//3600) + ':%02d:%02d' % (t//60%60,t%60)

# FACTS 229ff. PDI GET 102:33:05.01. Interpolated for reticles, NOT sampled data.
PDI_BACK = 294.99
HISTORY = ((2,49971,2.2,5559.7),(232,42426,78.7,3366.4),(286,37672,104.3,2745.4),
           (304,35706,113.6,2521.7),(338,31566,128.8,2086.1),(384,23393,96.7,1481.1),
           (450,15273,136.9,961.0),(506,7380,125.7,526.2))
def telemetry(frame,sid=None):
    """Approximate (computed ft, sink ft/s positive down, speed ft/s) at gate."""
    t = seconds(frame,sid)+PDI_BACK
    for a,b in zip(HISTORY,HISTORY[1:]):
        if b[0]>=t: break
    u = max(0,min(1,(t-a[0])/(b[0]-a[0])))
    return tuple(x+u*(y-x) for x,y in zip(a[1:],b[1:]))

# Building 30. Screen dimensions, arrangement and CRT diagonal from FACTS.
# Rake, widths outside the screens, exact desk seats & trim are reconstructions.
HALF_W = 11.60
FRONT_Y = .72
GLASS_Y = -17.10
BACK_Y = -32.50
TIERS = ((-5.75, FRONT_Y, 0.), (-9.10,-5.75,.135), (-12.45,-9.10,.270), (GLASS_Y,-12.45,.405))
CEILINGS = ((-2.1,FRONT_Y,5.65),(-5.6,-2.1,6.11),(-9.1,-5.6,6.56),(-12.6,-9.1,6.99),(GLASS_Y,-12.6,7.60))
GALLERY_Z = 9.46
SILL_Z = 2.08
GALLERY_TOP = 7.53
GALLERY_FLOOR = 1.06
GALLERY_RISE = .435
GALLERY_PITCH = 1.075
GALLERY_ROWS = 11                 # includes rear service treads
VISITOR_ROWS = (1,2,3,4)           # index 0 is the strip along the sill
VISITOR_COLUMNS = tuple(i for i in range(-9,11) if i not in (-6,7))
STRIP_Y = (-3.75,-7.10,-10.5,-14.50)
FLAG_BASE = (9.87,-2.03,0.)
FLAG_HEIGHT = .91
FLAG_CENTRE = (9.77,-2.05,2.04)

SCREEN_Z = 1.30                    # lower edge
SQUARE = 3.05
SCREEN_W = 6.10
SCREEN_H = 3.05
SCREEN_TOP = SCREEN_Z+SCREEN_H
INNER = .035                       # optical rail reveal, per edge
WING_YAW = radians(17.)
BOARD_C = SCREEN_W+2*INNER
BOARD_SIDE = 2*SQUARE+4*INNER
CLOCK_PITCH = BOARD_C/3
CLOCK_Z = 4.745
CLOCK_H = .63
HEAD_Z = 5.15
# Unwrap 3 banks into one continuous frontage. Local horizontal is u,
# v positive goes into the wall. Plane normal toward chairs is -local Y.
def wall(u,z,v=0.):
    edge = BOARD_C/2
    if abs(u)<=edge: return (u,v,z)
    s = 1 if u>0 else -1
    a = -s*WING_YAW
    du = u-s*edge
    return (s*edge+cos(a)*du-sin(a)*v, sin(a)*du+cos(a)*v, z)

def wall_rot(u):
    return (0. if abs(u)<=BOARD_C/2 else (-WING_YAW if u>0 else WING_YAW))

SCREEN_U = tuple(i*(SQUARE+2*INNER)*.5 for i in (-5,-3,0,3,5))
CLOCK_U = tuple(i*CLOCK_PITCH if abs(i)<=1 else math.copysign(BOARD_C/2+(abs(i)-1.5)*BOARD_SIDE/3,i) for i in range(-4,5))
CLOCK_NAMES = ('','','GMT','GET','TBS','','','ENTRY','')
GET_POS = wall(CLOCK_U[3],CLOCK_Z,-.018)
PLOT_LEFT = (-2.84,-.18,1.68,4.16)  # xmin xmax zmin zmax, h 5..60 kft
PLOT_RIGHT = (.27,2.93,1.91,4.16)
# Tick families read left to right and bottom to top on LOOK 29, S69-40021.
# LP0317 and 0047 share their grids between scales. The highlighted series
# below are our reconstruction (hdot in tens of ft/s and V in kft/s).
HEIGHT_X = ((2,0,-3,-8,-13,-18,-23,-26,-28),(28,26,23,18,13,8,3,0,-2))
HEIGHT_Z = (tuple(range(5,61,5)),tuple(-1.5+1.5*i for i in range(12)))
SPEED_X = (tuple(round(1.05-.15*i,2) for i in range(10)),
           tuple(1.5+.5*i for i in range(10)),tuple(round(.2*i,1) for i in range(10)))
SPEED_Z = (tuple(range(-90,91,30)),tuple(range(-9,10,3)),tuple(-4.5+1.5*i for i in range(7)))
def height_point(h,sink,depth=-.014):
    x0,x1,z0,z1=PLOT_LEFT
    return (x0+(x1-x0)*(2+.1*sink)/30.,depth,z0+(z1-z0)*(h-5000)/55000)
def speed_point(vel,sink,depth=-.014):
    x0,x1,z0,z1=PLOT_RIGHT
    gamma=-math.degrees(math.asin(min(.999,sink/max(1.,vel))))
    return (x0+(x1-x0)*(vel*.001-1.5)/4.5,depth,z0+(z1-z0)*(gamma+9.)/18.)
def pen(frame,sid=None):
    h,sink,vel = telemetry(frame,sid)
    return height_point(h,sink)
def speed_pen(frame,sid=None):
    h,sink,vel = telemetry(frame,sid)
    return speed_point(vel,sink)

# Survey of consoles. Bay origin = centre X at vertical equipment seam,
# Y=0 at upright, Z=0 local finished floor. No unit conversions.
BAY = 1.25
FACE_Y = (-2.90, -6.70, -10.05, -13.40)
FLOOR = tuple(t[2] for t in TIERS)
TOP = 1.26
DEPTH = .48
DESK = .750
DESK_FRONT = -.60
DESK_BACK = -.20
LEDGE_THICK = .037
SLOPE_TOP = .835
RAMP = math.atan2(SLOPE_TOP-DESK,-DESK_BACK)
FACE_BOTTOM = SLOPE_TOP
FACE_TOP = 1.22
CHAIR_Y = -.84
SEAT_Z = .392
CHAIR_WIDTH = .545
CHAIR_DEPTH = .465
CHAIR_BACK = .905
CRT_DIAGONAL = 14*.0254
CRT_W = .28448                     # 4:3, nominal envelope
CRT_H = .21336
CRT_Z = 1.001
CRT_FRAME = (.362,.275)
CRT_CENTRES = (-.215,.215)
CRT_SINGLE = (0.,)
CRT_GLASS_Y = -.036
MINT = '97A89D'
LIP = '535955'
LAMINATE = 'BCBEB0'
TILE = '5A554D'
# First X, from left, then an ordered run of contiguous chair-width units.
# A dash is an equipment bay with NO chair. Last row is PAO and management.
BANKS = (
    ((-4.375,('-', 'BOOSTER','RETRO','-','FIDO','-','GUIDO','-')),),
    ((-7.50,('SURGEON','-','CAP_L','CAP_M','CAPCOM','-')),
     (1.25,('EECOM','GNC','-','TELMU','-','CONTROL'))),
    ((-7.50,('INCO','-','PROCED')),(-2.50,('-','AFLIGHT','-','FLIGHT','-')),(5.,('FAO','-','NETWORK'))),
    ((-8.125,('-','PAO','-')),(-3.125,('-','OPS','-','MGR','-','-')),(5.625,('DIR','-','-')))
)
Bay = namedtuple('Bay','id row bank x y z role crt')
def _survey():
    cells=[]
    for row,runs in enumerate(BANKS):
        for bank,(x0,names) in enumerate(runs):
            for j,role in enumerate(names):
                id = 'R%d%s%d' % (row+1,chr(65+bank),j+1)
                k = len(cells)
                crt = CRT_CENTRES if role!='-' else (CRT_SINGLE if k in (0,5,9,16,21,38) else ())
                cells.append(Bay(id,row,bank,x0+BAY*j,FACE_Y[row],FLOOR[row],role,crt))
    return tuple(cells)
BAYS = _survey()
BY_ID = {b.id:b for b in BAYS}
STATIONS = {b.role:b for b in BAYS if b.role!='-'}
CAP = STATIONS['CAPCOM']
def local(b,x=0.,y=0.,z=0.):
    if isinstance(b,str): b=STATIONS.get(b) or BY_ID[b]
    return (b.x+x,b.y+y,b.z+z)
def slope(b,x,y,d=0.):
    """Height on the sloping panel at y=-.20..0. d is along face normal."""
    return local(b,x,y-sin(RAMP)*d,SLOPE_TOP+math.tan(RAMP)*y+cos(RAMP)*d)
# Seat shift (x,y) and plan rotation in degrees, + turns toward viewer's left.
_SHIFT = ((-.041,.018,6),(.068,-.032,-5),(-.025,.027,3),(.022,-.016,-3),
          (.008,.035,0),(-.078,-.042,7),(.032,-.025,-4))
SEAT_ADJ = {r:_SHIFT[(i*3)%len(_SHIFT)] for i,r in enumerate(STATIONS)}
SEAT_ADJ.update(BOOSTER=(-.285,-.112,31),CAP_L=(.18,-.025,-9),CAP_M=(.09,.025,-3),
                CAPCOM=(-.102,.022,3),FLIGHT=(-.075,-.036,4),GUIDO=(-.04,.014,6))
def chair(r):
    dx,dy,deg=SEAT_ADJ[r]
    return local(r,dx,CHAIR_Y+dy,0.)
def heading(r):
    return radians(SEAT_ADJ[r][2])
RUST = local(CAP,.527,-1.195,0.)
CREW = tuple(r for r in STATIONS if r!='BOOSTER')+('RUST',)
def people_batches():
    """CREW builder calls people.add(block,shot='S2',frame_start=f0,frame_end=216)
    once per yielded pair. A numeric ground per tier avoids the ceiling in ray casts."""
    with open(os.path.join(os.path.dirname(__file__),'contracts.json')) as fp:
        block=json.load(fp)['people']
    for i,r in enumerate(block['roles']):
        yield dict(block,roles=[r],outfits=[block['outfits'][i]],seed=block['seed']+i,ground=r['floor']),r['start']

# CAPCOM, right end of writing shelf. Macro coordinates anchored under green key.
ORIGIN = local(CAP,.222,-.405,DESK)
def cue(x=0.,y=0.,z=0.):
    return tuple(v+d for v,d in zip(ORIGIN,(x,y,z)))
# xMin, xMax, yMin, yMax, zTop, all local to ORIGIN
PLATE = (-.184,.185,-.152,.036,.026)
KEY_W = .026
KEY_THROW = .0042
KEY_Z = .044
KEY = cue(0.,0.,KEY_Z)
PADDLE = (.014,.174,-.012,.012)
PAD = (-.009,.206,.043,.188,.013)
PENCIL_TIP = (.036,.061,.0132)
TRAY = (-.080,.095,.051,.042)       # x,y,radius,height
JACK = (-.152,-.027,.026)
LEAD = ((-.152,-.027,.059),(-.118,.013,.044),(-.08,.023,.035),(-.052,.029,.046),
        (-.042,.029,.083),(-.073,.027,.136),(-.162,-.015,.19))
# Start and end mount positions and aims, sensor-width equivalent focal length.
# Any change of lens should keep these worlds and sizes, including the ≤250 px cap.
CAMERAS = {
    'S1': ((-8.62,-11.53,2.32),(-8.50,-11.44,2.31),
           (-1.69,0.,4.066),(-1.365,0.,3.780),98.,4.),
    'S2': ((4.85,-31.12,9.11),(4.655,-30.96,9.10),
           (.18,-8.25,2.25),(.05,-8.25,2.17),34.,5.6),
    'S3': (cue(.091,-.330,.318),cue(.067,-.317,.302),
           cue(-.015,.009,.038),cue(-.017,-.006,.038),75.,10.)
}
SUBJECT = {'S1':GET_POS, 'S2':local(CAP,-.11,-.78,1.122), 'S3':cue(0,0,KEY_Z-KEY_THROW)}
ZONES = {'S1':((-9.97,-12.95,1.91),(-7.18,-10.08,3.41)),
         'S2':((3.28,-32.12,8.22),(6.17,-29.42,9.28)),
         'S3':(cue(-.455,-1.151,.174),cue(.545,-.151,1.174))}
IDS = ('ROOM','GALLERY','BOARD','PLOT','WINGS','RACKS','SCOPES','KEYSETS',
       'DESKS','SEATS','TALK','NOTES','LIFE','CREW')

# Everything below this line is removable blocking except the camera rig and world.
def _start():
    global bpy, shared, Vector, _mats, _meshes, _coll
    import bpy, shared
    from mathutils import Vector
    _mats, _meshes, _coll = {}, {}, {}
    sc=bpy.context.scene
    for rid in IDS:
        col=bpy.data.collections.new('PROXY_'+rid)
        sc.collection.children.link(col)
        _coll[rid]=col

def _mat(rid,hexcode,power=0.,rough=.49):
    k=(rid,hexcode,round(power,3),rough)
    if k not in _mats:
        m=bpy.data.materials.new('PROXY_'+rid+('_EMIT_' if power else '_')+hexcode)
        m.use_nodes=True
        n=m.node_tree.nodes.get('Principled BSDF')
        rgba=shared._rgba(hexcode)
        n.inputs['Base Color'].default_value=rgba
        n.inputs['Roughness'].default_value=rough
        if power:
            n.inputs['Emission Color'].default_value=rgba
            n.inputs['Emission Strength'].default_value=power
        m.diffuse_color=rgba
        _mats[k]=m
    return _mats[k]
def _obj(rid,name,data,p,rot=(0,0,0)):
    ob=bpy.data.objects.new('PROXY_'+rid+'_'+name,data)
    _coll[rid].objects.link(ob)
    ob.location=p
    ob.rotation_euler=rot
    return ob
def _box(rid,name,p,dim,c,power=0.,rot=(0,0,0),rough=.49):
    m=_mat(rid,c,power,rough) if isinstance(c,str) else c
    if m not in _meshes:
        me=bpy.data.meshes.new(m.name+'_Block')
        me.from_pydata([(x/2,y/2,z/2) for z in (-1,1) for y in (-1,1) for x in (-1,1)],[],
                       [(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)])
        me.materials.append(m)
        _meshes[m]=me
    ob=_obj(rid,name,_meshes[m],p,rot)
    ob.scale=dim
    return ob
def _line(rid,name,pts,radius,c,power=0.,closed=False):
    cu=bpy.data.curves.new('PROXY_'+rid+'_'+name,'CURVE')
    cu.dimensions='3D'
    cu.bevel_depth=radius
    cu.bevel_resolution=1
    spl=cu.splines.new('POLY')
    spl.points.add(len(pts)-1)
    for x,p in zip(spl.points,pts): x.co=(*p,1.)
    spl.use_cyclic_u=closed
    cu.materials.append(_mat(rid,c,power))
    return _obj(rid,name,cu,(0,0,0))
def _label(rid,text,p,size,c,power=0.,yaw=0.,width=.83,flat=False):
    cu=bpy.data.curves.new('PROXY_'+rid+'_Type','FONT')
    cu.body=text
    cu.align_x='CENTER'
    cu.align_y='CENTER'
    cu.size=size
    cu.space_character=1.09
    cu.materials.append(_mat(rid,c,power))
    ob=_obj(rid,text,cu,p,(0 if flat else pi/2,0,yaw))
    ob.scale.x=width
    return ob
def _area(rid,name,p,aim,dim,power,color):
    d=bpy.data.lights.new('PROXY_'+rid+'_LAMP_'+name,'AREA')
    d.shape='RECTANGLE'
    d.size,d.size_y=dim
    d.energy=power
    d.color=color
    return _obj(rid,'LAMP_'+name,d,p,(Vector(aim)-Vector(p)).to_track_quat('-Z','Y').to_euler())
def _key(ob,prop,values,kind='BEZIER'):
    for f,v in values:
        setattr(ob,prop,v)
        ob.keyframe_insert(data_path=prop,frame=f)
    for fc in ob.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation=kind
            if kind=='BEZIER':
                kp.handle_left_type=kp.handle_right_type='AUTO_CLAMPED'
def _room():
    for lo,hi,z in TIERS:
        _box('ROOM','Tier',(0,(lo+hi)/2,z-.16),(2*HALF_W,hi-lo,.32),TILE)
    for lo,hi,z in CEILINGS:
        _box('ROOM','Ceiling',(0,(lo+hi)/2,z+.28),(2*HALF_W,hi-lo,.56),'636160')
    for s in (-1,1):
        _box('ROOM','Side',(s*(HALF_W+.10),-8.19,3.8),(.2,17.82,8.0),'767571')
        for j in range(11):
            _box('ROOM','Reveal',(s*(HALF_W-.01),-14.8+j*1.35,2.8),(.021,.028,5.6),'323133')
        for j in range(6):
            _box('ROOM','Observation',(s*(HALF_W-.04),-12.4+j*1.43,2.19),(.05,1.34,1.3),'24252A')
        _box('ROOM','SideLight',(s*(HALF_W-.12),-8.5,3.9),(.09,11.5,.064),'F3E4CD',.19)
    _box('ROOM','Front',(0,FRONT_Y+.1,2.8),(23.2,.2,5.6),'6F6864')
    for i,y in enumerate(STRIP_Y):
        z=CEILINGS[i+1][2]-.036
        for x in (-8.6,-5.6,-2.6,.4,3.4,6.4,9.4):
            _box('ROOM','Troffer',(x,y,z),(2.68,.255,.055),'EAE6D7',.20+.047*i)
        for x in (-8.,-3.,2.,7.):
            _box('ROOM','Return',(x,y-.72,z+.018),(.60,.60,.035),'242423')
        _area('ROOM','Strip',(0,y,z-.04),(0,y-.7,0),(13.,.69),(80,122,110,147)[i],(1.,.892,.753))
    _area('ROOM','Pool',(-3.88,-10.51,6.86),(-4.07,-7.92,.99),(3.6,1.4),110.,(1.,.925,.81)).data.spread=radians(46.)
    _area('ROOM','Vest',(1.08,-14.50,7.49),(1.11,-10.96,1.23),(1.83,.52),32.,(1.,.912,.81)).data.spread=radians(32.)
    _area('ROOM','Trench',(4.27,-7.10,6.46),(3.13,-3.68,.88),(2.75,.51),27.,(1.,.912,.81)).data.spread=radians(38.)
    # The fixed gallery opening frames the quiet perimeter. No exterior.
    r='GALLERY'
    _box(r,'Ceiling',(0,-24.8,GALLERY_Z+.15),(23.2,15.40,.30),'353436')
    _box(r,'Back',(0,BACK_Y-.06,4.8),(23.2,.12,9.6),'2A2422')
    _box(r,'Sill',(0,GLASS_Y-.09,SILL_Z*.5),(23.2,.18,SILL_Z),'3D3430')
    _box(r,'SillCap',(0,GLASS_Y-.15,SILL_Z),(23.2,.3,.055),'534233')
    _box(r,'Valance',(0,GLASS_Y-.09,8.53),(23.2,.18,2.00),'403A36')
    for s in (-1,1):
        _box(r,'Return',(s*(HALF_W+.08),-24.8,4.5),(.16,15.40,9.6),'463831')
        _box(r,'Jamb',(s*10.35,GLASS_Y-.09,4.80),(2.5,.185,5.5),'342E2B')
    for j in range(GALLERY_ROWS):
        z=GALLERY_FLOOR+j*GALLERY_RISE
        y=GLASS_Y-(j+.5)*GALLERY_PITCH
        _box(r,'Step',(0,y,z-.30),(23.2,GALLERY_PITCH,.6),'272323')
        if j in VISITOR_ROWS:
            for k in VISITOR_COLUMNS:
                _box(r,'VisitorSeat',(.65*k+.12*(j%2),y-.06,z+.625),(.578,.174,.61),'362B29',rot=(.10,0,0))
    _box(r,'Landing',(0,-30.7125,5.43),(23.2,3.575,.84),'282626')
    _area(r,'Aisle',(-3.7,-19.45,8.85),(-2,-20,0),(7.,1.),11.,(1.,.64,.42))
    _area(r,'Ceiling',(1.,-18.98,7.80),(1.,-17.1,8.61),(13.,.11),16.,(.55,.69,.78))
    _box(r,'Wood reveal',(0,GLASS_Y-.23,GALLERY_TOP+.045),(23.2,.12,.09),'655043')
    for j in range(16):
        _box(r,'Shade',(1.46*j-10.95,GLASS_Y-.102,GALLERY_TOP+.93),(1.44,.046,1.79),'625955')
    for x in (-5.1,4.1):
        for j in range(2,9,2):
            z=GALLERY_FLOOR+j*GALLERY_RISE
            _box(r,'Aisle guide',(x,GLASS_Y-j*GALLERY_PITCH-.06,z+.092),(.123,.063,.028),'FFC074',.17)
    _box(r,'Inner lip',(0,GLASS_Y-.32,SILL_Z+.021),(23.2,.05,.025),'886D59')

def _board():
    def slab(r,n,u,z,w,h,c,l=0.,v=0,d=.012):
        return _box(r,n,wall(u,z,v+d/2),(w,d,h),c,l,rot=(0,0,wall_rot(u)))
    for i,u in enumerate(SCREEN_U):
        w=SCREEN_W if i==2 else SQUARE
        slab('BOARD','Plinth',u,SCREEN_Z/2,w+.07,SCREEN_Z,'756E64',v=-.005,d=.16)
        slab('BOARD','Case',u,(SCREEN_Z+HEAD_Z)/2,w+.07,HEAD_Z-SCREEN_Z,'77716B',v=.016,d=.24)
        if i==2:continue
        dark=i==3
        slab('WINGS','Screen',u,2.825,w,SCREEN_H,'181F30' if dark else '9DAFAB',.08 if dark else (.139 if i==1 else .18))
        for k in range(19):
            slab('WINGS','Rule',u,1.535+k*.144,2.8,.011 if dark else .032,'A5CFD2' if dark else '57666D',.44 if dark else .11,-.003,.002)
        for k in range(9):
            slab('WINGS','Column',u+(k-4)*.30,2.83,.009 if dark else .028,2.62,'789FA1' if dark else '5C6362',.36 if dark else .12,-.003,.002)
        if dark:
            _line('WINGS','Height', [wall(u+1.25-1.4*(k/25),4.10-1.07*(k/25)**2,-.02) for k in range(26)],.015,'E3C975',2.0)
        else:
            for j in range(2):
                ob=slab('WINGS','Update',u+.59+.36*j,3.65-j*.6,1.12,.087,'556064',.08,-.007,.003)
                _key(ob,'location',[(f,wall(u+.59+.36*j,3.65-j*.6-.145*k,-.0055)) for k,f in enumerate((1,18,39,57))],'CONSTANT')
    for i,(u,n) in enumerate(zip(CLOCK_U,CLOCK_NAMES)):
        slab('BOARD','ClockHood',u,CLOCK_Z,(CLOCK_PITCH if abs(i-4)<=1 else BOARD_SIDE/3)-.08,CLOCK_H,'110F15',v=-.017,d=.032)
        if not n:continue
        isgmt=n=='GMT'
        lit='FFAA61'
        _label('BOARD',n,wall(u-.735,CLOCK_Z,-.025),.192,lit,2.3 if n=='GET' else .91,wall_rot(u),.72)
        _label('BOARD','HR       MIN      SEC',wall(u+.20,CLOCK_Z-.176,-.025),.092,lit,1.22 if n=='GET' else .74,wall_rot(u),.83)
        if n not in ('GET','GMT'):continue
        for tick in range(int(seconds(1)),int(seconds(216))+1):
            f=at_second(tick)
            ob=_label('BOARD',clock(f,gmt=isgmt),wall(u+.204,CLOCK_Z+.012,-.026),.276,lit,4.75 if n=='GET' else .82,wall_rot(u),.945)
            _key(ob,'scale',[(f-1.5,(0.,0.,0.)),(f-.5,(.945,1.,1.)),(f+23.5,(0.,0.,0.))],'CONSTANT')
    _box('BOARD','Staff',(FLAG_BASE[0],FLAG_BASE[1],1.43),(.039,.039,2.86),'B4985D')
    # Shared flag geometry stays inside the stand-in collection only.
    before=set(bpy.data.objects)
    shared.us_flag(prefix='PROXY_BOARD_Flag',location=FLAG_CENTRE,rotation=(pi/2,0,-.49),height=FLAG_HEIGHT)
    for ob in set(bpy.data.objects)-before:
        for col in list(ob.users_collection): col.objects.unlink(ob)
        _coll['BOARD'].objects.link(ob)
    slab('PLOT','Surface',0,2.825,6.10,3.05,'161624',.09)
    for j,(a,b,z0,z1) in enumerate((PLOT_LEFT,PLOT_RIGHT)):
        xx,zz=(HEIGHT_X,HEIGHT_Z) if not j else (SPEED_X,SPEED_Z)
        for k,value in enumerate(xx[0]):
            x=a+(b-a)*(value-xx[0][0])/(xx[0][-1]-xx[0][0])
            slab('PLOT','Meridian',x,(z0+z1)/2,.006,z1-z0,'ABC9DD',.82,-.005,.003)
            for i,group in enumerate(xx):
                _label('PLOT','%g'%group[k],(x,-.01,z0-.068-.087*i),.055,'ACCCDA',.66)
        for k,value in enumerate(zz[0]):
            z=z0+k*(z1-z0)/(len(zz[0])-1)
            slab('PLOT','Parallel',(a+b)/2,z,b-a,.006,'A2BED2',.72,-.005,.003)
            for i,group in enumerate(zz):
                _label('PLOT','%g'%group[k],(a-.082-.107*(len(zz)-1-i),-.01,z),.054,'D0DFE9',.77)
    for i,txt in enumerate(('LP0317','h vs h','V vs V, Vs','0047')):
        _label('PLOT',txt,((-2.65,-1.48,1.60,2.69)[i],-.014,4.244),.074,'BFDCE7',1.)
    slab('PLOT','Dot',-1.412,4.28,.012,.012,'BFDCE7',1.,-.012,.003)
    start=seconds(1)+PDI_BACK
    lead=[r for r in HISTORY if r[0]<start]
    lead.append((start,*telemetry(1)))
    for off,c in ((-.028,'D64155'),(.023,'F0CF5C'),(0,'DCE8DA')):
        points=[]
        for elapsed,h,rate,vel in lead:
            x,y,z=height_point(h,rate)
            points.append((x+off,y-off*.10,z))
        _line('PLOT','History',points,.009,c,1.72)
    _line('PLOT','Limit',[(-2.68,-.012,1.927),(-1.527,-.012,2.72),(-1.40,-.012,3.02),(-1.28,-.012,4.)],.006,'D8A845',1.18)
    _line('PLOT','Speed',[speed_point(v,s) for t,h,s,v in lead],.009,'D09A38',1.49)
    for getter,name,size in ((pen,'Cross',.125),(speed_pen,'Sample',.076)):
        for dim in ((size,.006,.015),(.015,.006,size)):
            ob=_box('PLOT',name,getter(1),dim,'F9F7DB',4.3 if getter==pen else 1.78)
            _key(ob,'location',[(f-.5,(getter(f)[0],-.025,getter(f)[2])) for f in range(1,217,5)],'CONSTANT')
        for f in range(1,217,10):
            dot=_box('PLOT',name+'Tail',getter(f),(.015,.005,.015),'F3EDCA',1.32)
            _key(dot,'scale',[(f-1,(0,0,0)),(f-.5,(.015,.005,.015))],'CONSTANT')

def _benches():
    for i,b in enumerate(BAYS):
        def box(r,n,x,y,z,dim,c,p=0.,rot=(0,0,0)):
            return _box(r,b.id+'_'+n,local(b,x,y,z),dim,c,p,rot)
        box('RACKS','Mint',0,DEPTH/2,TOP/2,(BAY-.004,DEPTH,TOP),MINT)
        box('RACKS','Table',0,-.30,DESK-LEDGE_THICK/2,(BAY-.004,.60,LEDGE_THICK),LAMINATE)
        _box('RACKS',b.id+'_Rail',slope(b,0,DESK_BACK/2,-.0125),
             (BAY-.004,-DESK_BACK/cos(RAMP),.025),MINT,0.,(RAMP,0,0))
        box('RACKS','Ledge',0,-.009,TOP-.021,(BAY-.004,.068,.042),LIP)
        for j,x in enumerate(b.crt):
            box('SCOPES','Bezel',x,-.018,CRT_Z,(.362,.036,.275),'16191A')
            lum=.018 if b.role=='BOOSTER' or (i+3*j)%7==0 else (.77,1.68,.56,1.14)[(i+j)%4]
            m=_mat('SCOPES','A3DCF6',lum)
            if b.role in ('GUIDO','CAPCOM','FLIGHT','MGR') and j==1:
                m=m.copy()
                sock=m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
                change={'GUIDO':9,'CAPCOM':42,'FLIGHT':28,'MGR':17}[b.role]
                for f,val in ((1,1.15),(change,1.15),(change+2,.76),(change+6,1.25)):
                    sock.default_value=val;sock.keyframe_insert('default_value',frame=f)
            box('SCOPES','CRT',x,-.038,CRT_Z,(CRT_W,.006,CRT_H),m)
        for side in (-1,1):
            for j in range(3):
                box('KEYSETS','Keys',side*.498,-.016,1.16-.089*j,(.116,.025,.046),'F5C886' if (j+i+side)%4==0 else '45473F',1.86 if b.role!='BOOSTER' and (j+i+side)%4==0 else 0.)
        if not b.crt:
            box('KEYSETS','Inserts',0,-.023,1.064,(.692,.05,.331),'444746')
        if i%3!=1:
            box('DESKS','Folder',-.165,.22,TOP+.015,(.41,.27,.030),'B7A78B' if i%4 else '464B4D',0,(0,0,.085*(i%6-2)))
        if b.role!='CAPCOM' and i%4!=0:
            box('DESKS','Page',.184,-.394,.759,(.37,.28,.018),'DDD7C7',0,(0,0,.1*(i%5-2)))
        if b.role in ('GUIDO','CAPCOM','FLIGHT','MGR'):
            _area('SCOPES',b.role,local(b,.19,-.068,1.101),local(b,0,-.645,.963),(.34,.19),
                  .57 if b.role=='CAPCOM' else .39,(.57,.82,1.))
        if b.role in ('CAP_L','CAPCOM','FLIGHT'):
            _area('RACKS',b.role,local(b,-.19,-.072,1.202),local(b,.07,-.56,.77),(.42,.08),
                  .68 if b.role=='CAPCOM' else .86,(1.,.51,.28))
    for i,r in enumerate(STATIONS):
        x,y,z=chair(r)
        a=heading(r)
        for n,dy,dz,d,c in [('Back',-.212,.728,(.494,.08,.354),'464542'),('Cushion',0,SEAT_Z-.046,(.50,.43,.092),'524D46'),('Post',0,.155,(.084,.08,.31),'555655')]:
            _box('SEATS',r+'_'+n,(x-sin(a)*dy,y+cos(a)*dy,z+dz),d,c,rot=(.058,0,a))
    if shot_id()!='S2': return
    for i,r in enumerate(CREW):
        rust=(r=='RUST')
        x,y,z=RUST if rust else chair(r)
        a=.105 if rust else heading(r)
        cloth=shared.OXIDE if rust else ('E0E1DD' if r=='FLIGHT' else ('D4D2C7','BCBDB8','E5DECB','BCC5C6')[i%4])
        parts=[('Shirt',.051,.812,(.425,.276,.573),cloth),('Head',.14,1.202,(.183,.215,.248),'392F29')]
        if rust: parts=[('Knit',.11,1.20,(.474,.29,.606),cloth),('Head',.345,1.529,(.205,.226,.249),'392F29')]
        for n,dy,dz,d,c in parts:
            ob=_box('CREW',r+'_'+n,(x-sin(a)*dy,y+cos(a)*dy,z+dz),d,c,rot=(-.54 if rust else -.14-.025*(i%5),0,a))
            # The proxy is a wardrobe and sightline guide for the wide only.
            # Coordinates relative to a unit block, inheriting the lean.
            def bit(label,loc,dims,color):
                piece=_box('CREW',r+'_'+label,loc,dims,color)
                piece.parent=ob
            if n=='Head':
                bit('Band',(0.,-.06,.51),(1.10,.084,.038),'A3A099')
                bit('Receiver',(-.565,-.06,.00),(.145,.27,.255),'17171B')
                bit('BandL',(-.54,-.06,.30),(.042,.084,.45),'A3A099')
            else:
                for side in (-1,1):
                    bit('Sleeve',(.53*side,.116,.232),(.235,.751,.40),cloth)
                    bit('Arm',(.543*side,.38,-.065),(.198,.65,.246),'956E52')
                bit('Collar',(0,-.089,.474),(.495,.79,.087),'884225' if rust else 'F0EEE6')
                if r=='FLIGHT':
                    bit('Waistcoat',(0,-.50,-.048),(.90,.045,.96),'FAF8EE')
                if rust:
                    _box('CREW','RUST_Trousers',(x,y,z+.46),(.371,.269,.92),'453D39',rot=(0,0,a))
            if r in ('GUIDO','FLIGHT','CAPCOM','RUST'):
                f={'GUIDO':6,'FLIGHT':22,'CAPCOM':35,'RUST':31}[r]
                p=ob.location.copy()
                q=p+Vector((-.055 if rust else .028,.123 if n=='Head' else .044,-.046 if n=='Head' else -.016))
                _key(ob,'location',[(1,p),(f,p),(f+15,q),(62,q)])

def _insert():
    a,b,m,n,h=PLATE
    _box('TALK','VoiceRail',cue((a+b)*.5,(m+n)*.5,h/2),(b-a,n-m,h),shared.CARBON,rough=.51)
    # Keep the dark left return clear to receive the editorial line.
    mask=_mat('TALK',shared.CARBON,0.,.51)
    mask.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.21
    _box('TALK','Well',cue(0,0,.028),(.036,.036,.006),'515452',rough=.327)
    _box('TALK','Seal',cue(0,0,.031),(.031,.031,.004),'0C0D0E')
    def press(ob):
        p=ob.location.copy()
        _key(ob,'location',[(insert_frame(f),p-Vector((0,0,d))) for f,d in
            ((1,0.),(14,0.),(18,KEY_THROW),(21,KEY_THROW-.0002),(216,KEY_THROW-.0002))])
    press(_box('TALK','Stem',cue(0,0,.036),(.027,.027,.014),'303538',rough=.30))
    press(_box('TALK','Link',cue(.013,0,.036),(.004,.012,.006),'51575B'))
    x0,x1,y0,y1=PADDLE
    press(_box('TALK','Paddle',cue((x0+x1)/2,0,.037),(x1-x0,y1-y0,.012),'373B3F',rough=.29))
    green=_mat('TALK',shared.PHOSPHOR,.02,.337)
    shader=green.node_tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value=shared._rgba('1A3924')
    shader.inputs['Emission Color'].default_value=(.115,.91,.147,1.)
    sock=shader.inputs['Emission Strength']
    for f,val in ((1,.016),(16,.016),(18,1.16),(22,2.38),(27,2.19),(216,2.19)):
        sock.default_value=val;sock.keyframe_insert('default_value',frame=insert_frame(f))
    press(_box('TALK','Key',cue(0,0,KEY_Z-.003),(KEY_W,KEY_W,.006),green))
    for title,y in [('AIR',.0036),('GND',-.0036)]:
        press(_label('TALK',title,cue(0,y,KEY_Z+.00012),.008,shared.CARBON,flat=True))
    _box('TALK','Socket',cue(-.152,-.027,.036),(.027,.027,.02),'797D77')
    a,b,m,n,h=PAD
    _box('NOTES','Pad',cue((a+b)/2,(m+n)/2,h/2),(b-a,n-m,h),'BCAA86')
    _box('NOTES','Paper',cue((a+b)/2,(m+n)/2,h),(b-a,n-m,.00036),'E3D8B9')
    for j in range(16):
        _box('NOTES','Rule',cue((a+b)/2,m+.009+j*.0085,h+.00025),(b-a,.00024,.0001),'789491')
    tip=Vector(cue(*PENCIL_TIP))
    stroke=_line('NOTES','Mark',[tip+Vector((-.012,.004,.00015)),tip+Vector((.0,.0,.00014))],.00017,'655E52')
    stroke.data.bevel_factor_end=.01
    stroke.data.keyframe_insert(data_path='bevel_factor_end',frame=insert_frame(1))
    stroke.data.bevel_factor_end=1.
    stroke.data.keyframe_insert(data_path='bevel_factor_end',frame=insert_frame(6))
    for u,v,w,c in ((0,.003,.00064,'423932'),(.003,.018,.0023,'A37147'),(.018,.175,.0036,'B9781C')):
        dv=Vector((.876,.205,.436))
        ob=_line('NOTES','Point',[(dv*u),(dv*v)],w,c)
        _key(ob,'location',[(insert_frame(f),tip+Vector(offset)) for f,offset in
             ((1,(-.012,.004,0)),(6,(0,0,0)),(11,(.001,.002,.008)),(23,(.003,.003,.009)))])
    x,y,r,h=TRAY
    _line('LIFE','GlassWall',[cue(x+r*.82*cos(k*pi/32),y+r*.82*sin(k*pi/32),h*.43) for k in range(64)],.009,'33484B',.012,True)
    for i in range(2):
        _line('LIFE','Rim',[cue(x+(r-.004*i)*cos(k*pi/24),y+(r-.004*i)*sin(k*pi/24),h-i*.005) for k in range(48)],.0037,'9CADA9',.08,True)
    # One reflective rim shape in the silhouette, no hard point sources.
    for code in ('33484B','9CADA9'):
        mat=next(m for key,m in _mats.items() if key[0]=='LIFE' and key[1]==code)
        node=mat.node_tree.nodes.get('Principled BSDF')
        node.inputs['Roughness'].default_value=.13
        node.inputs['Metallic'].default_value=.64
    # Slack at the plug, moving free end. The visible draw happens before key contact.
    crd=_line('LIFE','Cord',[cue(*p) for p in LEAD],.00245,'242326')
    spl=crd.data.splines[0]
    spl.type='NURBS'
    spl.use_endpoint_u=True
    spl.order_u=3
    crd.data.resolution_u=6
    for j,pt in enumerate(spl.points):
        u=min(1,max(0,(j-1)/3.0))
        p=Vector(cue(*LEAD[j]))
        for f,shift in [(1,.005),(13,-.010),(22,-.007),(32,-.008)]:
            q=p+Vector((shift*u,0,-.3*shift*u))
            pt.co=(*q,1.)
            pt.keyframe_insert(data_path='co',frame=insert_frame(f))

def _camera(sid):
    p,q,t,u,mm,ap=CAMERAS[sid]
    cam=bpy.data.cameras.new('CAM_'+sid)
    ob=bpy.data.objects.new('CAM_'+sid,cam)
    bpy.context.scene.collection.objects.link(ob)
    cam.lens=mm
    cam.sensor_width=36.
    cam.sensor_fit='HORIZONTAL'
    cam.clip_start=.008 if sid=='S3' else .06
    cam.clip_end=1.e9
    cam.dof.use_dof=True
    cam.dof.aperture_fstop=ap
    cam.dof.aperture_blades=8
    N=FRAMES[sid]
    def rot(pos,aim):
        return (Vector(aim)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    _key(ob,'location',[(1,p),(N,q)])
    _key(ob,'rotation_euler',[(1,rot(p,t)),(N,rot(q,u))])
    def focus(f,point):
        w=(f-1)/(N-1)
        v=w*w*(3.-2.*w)
        pos=Vector(p).lerp(Vector(q),v)
        axis=(Vector(t).lerp(Vector(u),v)-pos).normalized()
        return (f,(Vector(point)-pos).dot(axis))
    if sid=='S3':
        tip=cue(*PENCIL_TIP)
        vals=[focus(1,tip),focus(5,tip)]+[focus(f,SUBJECT[sid]) for f in (16,30,46,60,76,N)]
    else:
        vals=[focus(1,SUBJECT[sid]),focus(N,pen(N,sid) if sid=='S1' else SUBJECT[sid])]
    for f,d in vals:
        cam.dof.focus_distance=d
        cam.dof.keyframe_insert(data_path='focus_distance',frame=f)
    return ob

def build_base():
    _start()
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.device='GPU'
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=6
    sc.cycles.diffuse_bounces=3
    sc.cycles.glossy_bounces=3
    sc.cycles.transmission_bounces=5
    sc.render.resolution_x,sc.render.resolution_y=RESOLUTION
    sc.render.resolution_percentage=100
    sc.render.fps=FPS
    sc.render.fps_base=1.
    sc.render.compositor_device='CPU'
    sc.render.use_motion_blur=True
    sc.render.motion_blur_shutter=.5
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=0.
    sc.unit_settings.system='METRIC'
    sc.unit_settings.scale_length=1.
    sc.world=bpy.data.worlds.new('Houston_Ambient')
    sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.58,.68,.84,1.)
    bg.inputs['Strength'].default_value=.04
    sc.frame_start=1
    sc.frame_end=216
    sc['MOCR_shot']=shot_id()
    for sid in FRAMES: _camera(sid)
    sc.camera=bpy.data.objects['CAM_'+shot_id()]
    _room()
    _board()
    _benches()
    _insert()
    sc.frame_set(1)

def setup_shot(shot_id):
    import bpy
    sc=bpy.context.scene
    sc.camera=bpy.data.objects['CAM_'+shot_id]
    sc.frame_start=1
    sc.frame_end=FRAMES[shot_id]
    sc.frame_set(1)
