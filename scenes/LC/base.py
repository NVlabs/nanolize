"""C • The height of the tower. All coordinates are shared.py pad coordinates.
One shot per process (build.py passes --shot even for each --preview child).
The shared set is permanent. PROXY_* are replaceable blocking and FX only.
"""
import bpy, sys, math, os, random
from mathutils import Vector, Euler
from math import pi, radians, sin, cos, sqrt
import shared as s

# Range zero is 09:32 EDT. First local C, duration, T at first, capture rate.
FPS = 24
FIRST_FILM = 704
CROSS = 282
CROSS_SHOT, CROSS_FRAME = 'S5', 36
TRACK_RATE = 69 / 2.8
CLOCK = {
    'S1': (  1, 61, 1.70, 48.),
    'S2': ( 62, 62, 3., 30.),
    'S3': (124, 62, 5.0625, 35.),
    'S4': (186, 61, 6.8375, 24.),
    'S5': (247,105, 10.80-35/TRACK_RATE, TRACK_RATE)
}
FRAMES = {k:v[1] for k,v in CLOCK.items()}
def _requested():
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    return args[args.index('--shot')+1].upper() if '--shot' in args else 'S1'

def _select(sid):
    global SID, FIRST, N, T0, RATE, SLOW, END_T, PREROLL
    SID=sid
    FIRST,N,T0,RATE=CLOCK[sid]
    SLOW=RATE/FPS
    END_T=T0+(N-1)/RATE
    PREROLL=math.ceil(4.65*RATE)+2
_select(_requested())

def time_at(f,sid=None):
    _,_,t,r=CLOCK[sid or SID]
    return t+(f-1)/r
def frame_at(t,sid=None):
    _,_,start,r=CLOCK[sid or SID]
    return 1+(t-start)*r
def fx_args():
    """Use **base.fx_args() with the shared gas, drops and ice factories."""
    return dict(T=T0,frames=(1,N),slow=SLOW)
def samples(pre=0,end=1):
    """(local frame, T) from 1-pre through N+end. Include shutter handles."""
    for f in range(1-pre,N+1+end):
        yield f,time_at(f)
def world_at(xyz,f,sid=None):
    t=time_at(f,sid)
    return Vector((0.,0.,s.rise(t))) + Euler(s.attitude(t)).to_matrix() @ Vector(xyz)

# Interfaces (LAUNCH 1, FACTS 23–71). Datum is the exit plane before ascent.
ORIGIN=s.PAD_STACK
SUN_ANGLES=s.PAD_SUN
WIND=s.PAD_WIND
SEA,GRADE,APRON_Z=s.PAD_SEA,s.PAD_GRADE,s.PAD_BASE
HARDSTAND,TRENCH,MOUTHS,WEDGE=s.PAD_APRON,s.PAD_TRENCH,s.PAD_MOUTHS,s.PAD_DEFLECTOR
POLES,TANKS,PONDS=s.PAD_POLES,s.CAPE_TANKS,s.CAPE_PONDS
CABINS=tuple((x,-191.,GRADE+2.) for x in (-142.,-160.,-178.,-196.,142.))
KEROSENE=tuple((330.+j*12.,253.,GRADE+4.) for j in range(3))
AZIMUTH_HOUSE=(0.,-210.,GRADE+7.16)
PARKED_SERVICE=(-805.,-1940.,GRADE+61.25)
DECK_Z,DECK_SIZE,DECK_Y,HOLE=s.PAD_Z,s.PAD_DECK,s.PAD_Y,s.PAD_WELL
UNDERSIDE=DECK_Z-DECK_SIZE[2]
DECK_X=(-20.55,20.55)
DECK_NS=(-14.60,34.20)
LINER=HOLE/2
SHOES,CASTING,DIE_Z=s.ML_SHOE,s.ML_FOOTPRINT,s.ML_DIE_Z
TAIL_AZ,TAIL_RZ=s.ML_TSM_DEG,s.ML_TSM_RZ
NOZZLES,CURTAIN_Z,WATER_T=s.ML_NOZZLES,s.ML_CURTAIN_Z,2.
TOWER_XY=s.PAD_TOWER[:2]
COLUMN_HALF=6.1
STEEL,ROOF,MAST=s.LUT_STEEL,s.LUT_CRANE,s.LUT_MAST
LEVELS=tuple(DECK_Z+h*.3048 for h in s.LUT_LEVELS)
CRANE_ORIGIN=(*TOWER_XY,STEEL)
JIB_X=(-26.,11.54)
SHED_X=(1.51,11.54)
SHED_HALF_Y=2.69
SHED_TOP=STEEL+5.236  # 123.860 bare arch plus raised ridge cover through ROOF
RIDGE=(6.525,24.4,ROOF)
ARM_Z=s.PAD_ARMS
ARM_PIVOTS=tuple((8.49 if i==9 else 2.76 if i<6 else 3.72,15.16 if i==1 else 16.04,z)
                 for i,z in enumerate(ARM_Z,1))
ARM_DZ=(-.18,-.41,-.11,-.53,-.36,-1.27,-.41,-.18,0.)
PARK_T=tuple(max(0.,a+b) for a,b in zip(s.LUT_START[:8],s.LUT_DURATION[:8]))
ARM_LENGTH=tuple(math.hypot(x,y-r) for (x,y,z),r in zip(ARM_PIVOTS[:8],s.LUT_REACH))+(17.21,)
# Six header exits for each truck i=1..8. Local coordinates move with arm(i).
# At rest in park these map directly onto the shared quench gas sources.
QUENCH_LOCAL={i:tuple((0.,-L*(.34+.116*j),ARM_DZ[i-1]-.83)
                     for j in range(6)) for i,L in enumerate(ARM_LENGTH[:8],1)}
def parked_point(i,point):
    theta=radians(-87.5) if i<9 else pi
    u,v,w=point
    x,y,z=ARM_PIVOTS[i-1]
    return (x+u*cos(theta)-v*sin(theta),y+u*sin(theta)+v*cos(theta),z+w)
QUENCH={i:tuple(parked_point(i,p) for p in row) for i,row in QUENCH_LOCAL.items()}
ROOM_SIZE=s.LUT_WHITE_ROOM
TIP,DIAM,FIN_SPAN=s.SV_TIP,s.SV_BASE_DIAMETER,s.SV_FIN_SPAN
STATIONS=(0.,5.12,11.95,18.77,25.33,39.13,42.072,42.656,47.634,
          66.913,72.691,84.783,85.697,87.767,94.232,98.347,101.738,TIP)
FROST=s.FROST_BELT
FIN_ANGLES={label:pi/4+i*pi/2 for i,label in enumerate('ABCD')}
FIN_PROFILE=((6.26,.114,4.89),(9.60,.068,4.89),(9.60,.018,6.35),(6.04,.041,8.62))
B_PATCH=(8.29,-.109,6.22)   # in local Fairing.B axes. Sun on this face.
FIN_PANEL=(.72,.022,.86)
BELL_XY,EXIT,BAND,COLUMN=s.SV_F1_XY,s.SV_F1_EXIT,s.F1_DARK_LENGTH,s.F1_COLUMN
ICE_COUNT,SEED=1400,506
# S3 optical port just outboard of the already parked arm 2, looking SW at fin B.
PORT=(-1.62,14.08,41.35)
PORT_CHEEK=(-2.232,13.273,41.26)
PORT_YAW=-math.atan2(1.13,8.80)
WATER=(1000*cos(radians(25.)),-1000*sin(radians(25.)),s.CAPE_WATER[2]+1.4)
METRIC=(740.,-122.,-20.0)
# The line through the centre of the roof ridge and the stack is transverse
# to this view. This holds the two planes level in the image to within a pixel.
TRACKER=(2600.,-2600.*RIDGE[0]/RIDGE[1],4.)
MOUNTS={'S1':s.ML_E8,'S2':METRIC,'S3':PORT,'S4':WATER,'S5':TRACKER}
LENSES={'S1':29.,'S2':165.,'S3':31.,'S4':77.,'S5':637.}
# Sparse notes for the head operator (frame, aim X,Y,Z). No roll, no travel.
AIMS={
 'S1':[(1,-.56,0.,6.32),(61,-.56,0.,6.32)],
 'S2':[(1,0.,10.,92.4),(62,0.,10.,92.4)],
 'S3':[(1,-2.75,5.28,40.74),(62,-2.75,5.28,40.74)],
 'S4':[(1,0.,15.,86.5),(61,0.,15.,86.5)],
 'S5':[(1,0.,11.,121.),(13,0.,11.5,121.8),(25,0.,11.1,124.7),
       (36,0.,10.1,127.3),(45,0.,9.1,130.7),(56,0.,9.2,136.6),
       (66,0.,7.2,144.3),(76,0.,5.,155.6),(87,0.,3.4,169.3),
       (96,0.,1.8,182.),(105,0.,2.4,195.)]
}
SHUTTER={'S1':.25,'S2':.5,'S3':.25,'S4':.5,'S5':.5}
REGIONS=('SITE','DECK','STEEL','CROWN','ARMS','STACK','FIN','BELLS',
         'FIRE','SPRAY','DOUSE','SOUTH','NORTH','LIFE')

# Permanent anchors exist before ANY region loads, including --only.
def obj(name): return bpy.data.objects[name]
def arm(i): return obj(LUT['lut_Arm'+str(i)])
def carrier(i): return obj(LUT['lut_Carrier'+str(i)])
def bell(i): return obj('SV.F1.'+str(i))
def fin(letter='B'): return obj('SV.Fairing.'+letter)
def datum(stage='SIC'): return obj('SV.'+stage+'.Datum')
def collection(name):
    """Return a top-level collection without changing the active one."""
    c=bpy.data.collections.get(name)
    if not c:
        c=bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c

from contextlib import contextmanager
@contextmanager
def active(name):
    """Shared factories link to the active layer. Always restore in finally."""
    c=collection(name)
    vl=bpy.context.view_layer
    prior=vl.active_layer_collection
    vl.active_layer_collection=vl.layer_collection.children[name]
    try: yield c
    finally: vl.active_layer_collection=prior

def collect(root,col):
    """For a NEW factory assembly only. Some kit routines link at scene root."""
    for ob in (root,*root.children_recursive):
        if col not in ob.users_collection:
            col.objects.link(ob)
        for other in tuple(ob.users_collection):
            if other!=col: other.objects.unlink(ob)
    return root

def _rig():
    global PAD,CAPE,STACK,SUN,LUT,ML,GROUND,SOLIDS
    with active('BASE_39A'):
        PAD=s.pad39a('Pad',T=T0)
        LUT,ML,GROUND=(obj(PAD[k]) for k in ('tower','launcher','ground'))
    with active('BASE_Cape'):
        CAPE=s.cape('Cape')
    with active('BASE_AS506'):
        STACK=s.saturn('SV')
    with active('BASE_Daylight'):
        SUN=s.morning('Day')
        obj('Day.Sun').name='BASE_LAMP_East'
    with active('BASE_Collision'):
        solids=s.flow_solids('Baffles',stack=STACK)
        SOLIDS=tuple(solids.children)
    _key_set()

def _key_set():
    for f,t in samples(PREROLL,2):
        s.set_stack(STACK,t,f)
        s.set_pad(PAD,t,f)
        s.set_cape(CAPE,t,f)
    bpy.context.scene.frame_set(1)

def _cameras():
    with active('BASE_Mounts') as c:
        for j,sid in enumerate(CLOCK):
            name='CAM_'+sid
            d=bpy.data.cameras.new(name)
            cam=bpy.data.objects.new(name,d)
            c.objects.link(cam)
            d.sensor_fit='HORIZONTAL'
            d.sensor_width=36.
            d.lens=LENSES[sid]
            d.clip_start=.045
            d.clip_end=45000.
            for f,x,y,z in AIMS[sid]:
                cam.location=MOUNTS[sid]
                cam.rotation_euler=(Vector((x,y,z))-cam.location).to_track_quat('-Z','Y').to_euler()
                cam.keyframe_insert('location',frame=f)
                cam.keyframe_insert('rotation_euler',frame=f)
            cam['site']=('deck','ground','tower','ground','tracking')[j]
            if sid in ('S1','S3'):
                s.pad_shiver(cam,FRAMES[sid],time_at(1,sid),slow=CLOCK[sid][3]/24,
                              seed=506+j,site=cam['site'])
            if sid=='S5':
                # Preserve vertical speed through the out cut.
                for fc in cam.animation_data.action.fcurves:
                    if fc.data_path=='rotation_euler':
                        fc.keyframe_points[-1].handle_left_type='VECTOR'
                        fc.update()
    bpy.context.scene.camera=obj('CAM_'+SID)

def _settings(sc):
    r=sc.render
    r.engine='CYCLES'
    r.resolution_x,r.resolution_y,r.resolution_percentage=3840,2160,100
    r.pixel_aspect_x=r.pixel_aspect_y=1.
    r.fps=FPS
    r.fps_base=1.
    r.compositor_device='CPU'
    r.use_motion_blur=True
    r.motion_blur_shutter=SHUTTER[SID]
    r.motion_blur_position='CENTER'
    sc.cycles.device='GPU'
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.025
    sc.cycles.max_bounces=10
    sc.cycles.volume_bounces=8
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=3
    sc.cycles.transparent_max_bounces=12
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=-.2 if SID=='S1' else 1.1
    sc.frame_start,sc.frame_end=1,N

# Keep the exact recurring machines in the set even with --only. Plain boxes
# describe the occupied envelopes (hidden wherever covered by shared mesh).
# Only additions and FX disappear as regions arrive.
def _proxy(r):
    name='PROXY_'+r
    with active(name):
        k=s._Kit(name)
        def box(title,p,d,colour,parent=None,hide=False):
            o=k.box(title,p,d,k.mat(colour,colour),parent)
            if hide:
                o.hide_render=True
                o.hide_viewport=True
                o.display_type='WIRE'
            return o
        def envelope(label,p,d,parent=None):
            return box(label,p,d,'777777',parent,True)
        def glow(m,power,color=(1.,.63,.19,1.)):
            bs=m.node_tree.nodes.get('Principled BSDF')
            bs.inputs['Emission Color'].default_value=color
            bs.inputs['Emission Strength'].default_value=power
        if r=='SITE':
            envelope('Cape',(0,0,GRADE-1.),(914,914,2))
            for sign in (-1,1):
                envelope('Concrete',(29.2*sign,4.95,(APRON_Z+GRADE)/2),(40.7,118.9,12.8))
                envelope('Arcade',(56.*sign,26.,GRADE+4.9),(14.,34.,9.8))
            for x,y,rad in TANKS: envelope('Tank',(x,y,GRADE+14.),(rad*2,)*3)
            for xyz in KEROSENE: envelope('RP-1',xyz,(9.38,9.38,8.))
            for xyz in CABINS: envelope('Cabin',xyz,(8.,23.,3.87))
            envelope('Alignment',AZIMUTH_HOUSE,(8.2,12.,4.3))
            envelope('Parked service structure',PARKED_SERVICE,(35.35,35.35,122.5))
            for x,y,w,h in PONDS: envelope('Pond',(x,y,GRADE+.19),(w,h,.06))
            envelope('Burn pond',(233.,290.,GRADE+.075),(34.,31.,.21))
            envelope('Deflector',(0,0,GRADE+6.4),WEDGE)
        elif r=='DECK':
            envelope('Mobile launcher',(0,DECK_Y,DECK_Z-DECK_SIZE[2]/2),DECK_SIZE)
            for i in range(4):
                a=pi*.5*i
                ob=envelope('Hold down',(6.86*cos(a),6.86*sin(a),4.32),(2.7,1.8,3.05))
                ob.rotation_euler.z=a
            for n in s.ML_TSM_NAMES: envelope('Tail mast',(0.,0.,2.9),(1.44,1.44,5.8),obj('Pad.M.Mast'+n))
        elif r=='STEEL':
            envelope('Elevator',(0,26.02,DECK_Z+51.825),(4.85,3.68,103.65))
            envelope('Tower',(0,24.4,(STEEL+DECK_Z)*.5),(12.2,12.2,STEEL-DECK_Z))
            # Safe foreground at the right of the optical port.
            shield=box('Camera cheek',PORT_CHEEK,(.129,.12,1.27),'53221D')
            shield.rotation_euler.z=PORT_YAW
            box('Return',(0.,-.01,-.34),(.25,.13,.24),'642F24',shield)
            k.cyl('Keeper',(-.071,.072,-.255),.039,.038,k.mat('keeper','746E63'),
                  shield,(pi/2,0,0),n=6)
        elif r=='CROWN':
            envelope('Jib',(-7.23,24.4,STEEL+1.95),(37.54,3.86,3.90))
            envelope('Arched roof',(6.525,24.4,121.67),(10.03,5.38,4.38))
            box('Crown',(6.525,24.4,ROOF-.13),(10.,.64,.26),s.LUT_YELLOW)
        elif r=='ARMS':
            for i in range(1,10):
                a=arm(i)
                envelope('Truck',(0.,-a['length']/2,ARM_DZ[i-1]),(2.25,a['length'],2.),a)
            envelope('White room',(0,-15.75,0),ROOM_SIZE,arm(9))
        elif r=='STACK':
            for a,b,w in ((5.12,66.913,DIAM),(66.913,85.697,6.60),(85.697,101.738,3.912),(101.738,TIP,.7)):
                envelope('Stage',(0,0,(a+b)/2),(w,w,b-a),STACK)
        elif r=='FIN':
            envelope('B',(8.,0,6.6),(3.56,.23,3.73),fin())
        elif r=='BELLS':
            for i in range(1,6): envelope('Bell',(0,0,2.05),(EXIT,EXIT,4.10),bell(i))
        elif r=='FIRE':
            # Blocking silhouettes only. Replaced by the FIRE bakes and core.
            wash=s.flame_light(name+'_wash',T=T0)
            for label in ('Ridge','Lips','South','North','Impact','Column'):
                wash[label].name=name+'_LAMP_'+label
            for f,t in samples(1): s.set_flame_light(wash,t,f)
            white=k.mat('hot','FFE1A0')
            glow(white,65.)
            dark=k.mat('gas','271A10',rough=.95)
            glow(dark,.11)
            for i in range(1,6):
                k.cyl('Band',(0,0,-BAND*.5),EXIT/2,BAND,dark,bell(i))
                k.cyl('Jet',(0,0,-BAND-4.35),2.01,8.7,white,bell(i))
            ob=k.cyl('Column',(0,0,0),COLUMN*.5,1.,white,STACK)
            for f,t in samples(1):
                d=max(.01,s.rise(t)-5.+11.52)
                ob.location.z=-5.-d*.5
                ob.scale.z=d
                ob.keyframe_insert('location',frame=f)
                ob.keyframe_insert('scale',frame=f)
        elif r=='SPRAY':
            m=k.mat('spume','FAE7CB')
            glow(m,2.)
            for i in range(8):
                a=i*pi/4
                o=k.ball('Deck wash',(0,0,DECK_Z+.1),1.,m,None,n=16)
                for f,t in samples(1):
                    w=max(.0001,min(1.,(t-2.)/.81))
                    o.location.xy=(10*w*cos(a),10*w*sin(a))
                    o.scale=(9*w,8*w,w*min(14.,.3+max(0,t-2.4)*1.0+max(0,t-3.)*1.6))
                    o.keyframe_insert('location',frame=f)
                    o.keyframe_insert('scale',frame=f)
            # Impact spreads out of the square then rolls over the launcher,
            # swallowing the low floors before the cut to the tracker.
            if SID in ('S3','S4','S5'):
                edge=k.mat('steam','E9D7B9',rough=.91)
                glow(edge,.28)
                rng=random.Random(125)
                for i in range(19):
                    u=i/18.
                    dist=-58.+u*134.
                    x=rng.uniform(4.,19.)
                    z=rng.uniform(-9.,1.)+11.*sin(pi*u)
                    width=rng.uniform(10.,19.)
                    h=rng.uniform(11.,18.)+max(0.,9.-abs(dist-17.)*.41)
                    o=k.ball('Roll over',(x,dist,z),1.,m if abs(dist)<19. else edge,None,n=20)
                    for f in (1,N):
                        w=min(1.28,max(.14,(time_at(f)-3.)/5.))
                        o.location=(x*w,dist*w,z*w-7.*(1.-w))
                        o.scale=(width*w,1.23*width*w,h*w)
                        o.keyframe_insert('location',frame=f)
                        o.keyframe_insert('scale',frame=f)
        elif r=='DOUSE':
            for i,on in enumerate(PARK_T,1):
                for j,(x,y,z) in enumerate(QUENCH[i]):
                    ob=box('Quench',(x,y,z),(.18,.14,1.),'BBC8CF')
                    for t,l in ((on,.0001),(on+.48+.03*j,4.65+.35*(j%3))):
                        ob.location.z=z-.5*l
                        ob.scale=(min(1.,l),min(1.,l),l)
                        ob.keyframe_insert('scale',frame=frame_at(t))
                        ob.keyframe_insert('location',frame=frame_at(t))
                if i>=4 and SID=='S2':
                    # Residual mist at the ends of the swinging arms.
                    m=k.mat('mist','D0D7DB')
                    for j in range(3):
                        ob=k.ball('Puff',(0,0,0),1.,m,carrier(i),n=12)
                        for f in (1,N):
                            q=(i*7+j*5)%9/9.
                            w=(.48+q*.47)*(1.-.69*(f-1)/(N-1))
                            ob.scale=(w*1.35,w*1.65,w*.85)
                            ob.location=(-.4*j,.23+.84*j+.86*(f-1)/(N-1),-.9-.49*j-q)
                            ob.keyframe_insert('location',frame=f)
                            ob.keyframe_insert('scale',frame=f)
        elif r in ('SOUTH','NORTH'):
            south=r=='SOUTH'
            sign=-1 if south else 1
            rng=random.Random(308+sign)
            m=k.mat('cloud','E6DABE' if south else 'B58772',rough=.98)
            low=k.mat('shadow','BAA786' if south else '865A49',rough=.95)
            # Plain proxy lobes. Preserve the low connection right back to
            # the open trench, a downwind front and clear air over the LUT.
            for i in range(10):
                u=i/9.
                y=abs(MOUTHS[int(not south)])+5.+u*205.
                size=17.+u*40.
                z=(u**.75)*(73 if south else 46)+rng.uniform(-9.,10.)
                for j in range(4):
                    radius=size*rng.uniform(.58,.93)
                    if j==0:
                        xyz=(0,y*sign,GRADE+.12*size)
                        scale=(size*1.35,size*1.33,size*1.31+z*.64)
                    else:
                        xyz=(rng.uniform(-.63,.63)*size,(y+rng.uniform(-9,9))*sign,z+rng.uniform(-.54,.3)*size)
                        scale=(radius*1.35,radius*1.28,radius)
                    ob=k.ball('Roll',xyz,1.,low if j==0 else m,None,n=24)
                    ob.scale=scale
                    ob.keyframe_insert('location',frame=1)
                    ob.location.y+=sign*(5.+u*7.)
                    ob.location.z+=0. if j==0 else 8.
                    ob.keyframe_insert('location',frame=N)
        elif r=='LIFE':
            # A subset of the seeded shower, plus blocking chips within the
            # two closer views. Unparented after release, travelling in SI.
            s.ice_shower(name+'_ice',count=270,seed=SEED,**fx_args())
            if SID in ('S1','S3'):
                deck=SID=='S1'
                rng=random.Random(343 if deck else 41)
                mat=k.mat('rime','E6EFF1',rough=.74)
                if deck:
                    # Deliberately stagger tall visible chips behind the
                    # northwest quadrant of the well at the opening cut.
                    for j,(f,a,w,v,r) in enumerate(((2,121,.49,27,8.1),(6,142,.78,23,9.2),
                              (9,113,.34,24,8.7),(14,151,.58,29,8.4),(22,135,.54,21,8.3))):
                        o=s.frost_plate(name+'_Plate%02d'%j,seed=257+j,
                                        size=(w,w*.63,.018),material=mat)
                        ang=radians(a)
                        for step in (-22,-7,0,5,8,10):
                            h=step/RATE
                            o.location=((r+h)*cos(ang),(r+h)*sin(ang),6.5-v*h-4.905*h*h)
                            o.rotation_euler=(.43+5.*h,-.3+j*.42-6.*h,ang+pi/2+3.*h)
                            for path in ('location','rotation_euler'):o.keyframe_insert(path,frame=f+step)
                        impact=(sqrt(v*v+2*9.81*(6.5-DECK_Z))-v)/9.81
                        o.keyframe_insert('scale',frame=f+impact*RATE-.4)
                        o.scale=(.0001,)*3
                        o.keyframe_insert('scale',frame=f+impact*RATE+.2)
                for i in range(52 if deck else 30):
                    a=radians(rng.uniform(92.,182.) if deck else rng.uniform(67.,131.))
                    r=rng.uniform(5.74,8.7)
                    z0=6. if deck else 41.
                    dt=rng.uniform(-.27,(N-1)/RATE+.22)
                    v=rng.uniform(18.,31.) if deck else rng.uniform(9.,22.)
                    w=rng.uniform(.10,.51) if i%3==0 else rng.uniform(.025,.11)
                    o=k.box('Chip',(0,0,0),(w,w*.48,.012),mat,None)
                    angle=Vector([rng.random()*pi for _ in range(3)])
                    spin=Vector([rng.uniform(-7.,7.) for _ in range(3)])
                    for h in (-.6,-.21,.0,.22,.73):
                        f=1+RATE*(dt+h)
                        z=z0-v*h-4.905*h*h
                        o.location=((r+h)*cos(a),(r+h)*sin(a),z)
                        o.rotation_euler=angle+spin*h
                        o.scale=(.001 if deck and z<DECK_Z else 1.,)*3
                        for path in ('location','rotation_euler','scale'):o.keyframe_insert(path,frame=f)

def build_base():
    _select(_requested())
    sc=bpy.context.scene
    _settings(sc)
    _rig()
    _cameras()
    for r in REGIONS: _proxy(r)
    sc.frame_set(1)
    sc['C_shot']=SID
    sc['C_first']=FIRST
    sc['C_T0']=T0
    sc['C_capture_fps']=RATE

def setup_shot(shot_id):
    sc=bpy.context.scene
    if SID!=shot_id:
        # build.py --preview and farm saves use isolated --shot processes.
        # Also support stepping the blockout cameras in one interactive set.
        _select(shot_id)
        sc.render.motion_blur_shutter=SHUTTER[SID]
        sc.view_settings.exposure=-.2 if SID=='S1' else 1.1
        _key_set()
        for r in ('FIRE','SPRAY','LIFE','SOUTH','NORTH','DOUSE'):
            c=bpy.data.collections.get('PROXY_'+r)
            if c:
                for o in list(c.objects): bpy.data.objects.remove(o,do_unlink=True)
                _proxy(r)
        sc['C_shot']=SID
        sc['C_first']=FIRST
        sc['C_T0']=T0
        sc['C_capture_fps']=RATE
    sc.camera=obj('CAM_'+shot_id)
    sc.frame_start=1
    sc.frame_end=FRAMES[shot_id]
    sc.frame_set(1)
