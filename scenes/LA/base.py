"""Scene A. Physical anchors are always available, even with --only.
See CONTRACT.md. All positions refer to the F-1 exit at rest. PAD_BOXES=1
renders just the gross envelope guides in the undressed set for fit checks.
"""
import math
import os
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import shared as s

FPS = 24
GATE = 36.0
RESOLUTION = (3840, 2160)
FRAMES = {'S1': 109, 'S2': 103}
FIRST = {'S1': 1, 'S2': 110}
# B1 is the NEXT frame at -8.9. Shoot normal speed on both sides of the ellipsis.
T0 = {'S1': -82., 'S2': -8.9 - FRAMES['S2']/FPS}
SLOW = {'S1': 1., 'S2': 1.}
CAPTION = (.0625, .85, .40, .91)
PAD = 'BASE_P.39A'
GROUND = 'BASE_P.G.Hardstand'
ML = 'BASE_P.M.MobileLauncher1'
LUT = 'BASE_P.L.LUT'
VEHICLE = 'BASE_V.Stack'
COAST = 'BASE_C.Cape'
DAYLIGHT = 'BASE_D.Daylight'
SUN = 'BASE_D.Sun'
AXIS = (0., 0., 0.)
SEA, GRADE, APRON, DECK = s.PAD_SEA, s.PAD_GRADE, s.PAD_BASE, s.PAD_Z
WIND, SUN_ANGLES = s.PAD_WIND, s.PAD_SUN
# L01/03/04/08, LAUNCH 1.2. Ramp down from the south lip at 5 percent.
APRON_WH, APRON_X, APRON_Y = s.PAD_APRON, (-49.55,49.55), (-45.45,73.45)
TRENCH, MOUTHS, WEDGE = s.PAD_TRENCH, s.PAD_MOUTHS, s.PAD_DEFLECTOR
RAMP_Y, LANE_ABS_X, RAMP_GRADE = (-310.5,-54.5), (8.85,20.), .05
GAS_BAYS = ((50.6,9.,GRADE),(63.,43.,APRON-3.))
POLES, POLE_H = s.PAD_POLES, 18.3
TANKS, PONDS = s.CAPE_TANKS, s.CAPE_PONDS
MSS_XY, SITE_R = (-805.,-1940.), 457.
CABINS = tuple((x,-191.) for x in (-196.,-178.,-160.,-142.,142.))
ALIGN_CENTRE, ALIGN_DIMS = (0.,-210.,GRADE+7.16), (8.2,12.,4.3)
RP_TANKS = tuple((x,253.,4.69) for x in (330.,342.,354.))
BURN_POND = (233.,290.,34.,31.)
METRIC_DEG, METRIC_RANGE = (-15.,57.,120.,165.,233.,293.), 396.
# base.shore(r,d) follows the shared.cape ESE tidal bank. r grows toward S1.
BANK_R, BANK_D, POOL_R = (513.,563.), (-165.,155.), (559.,936.)
def shore(r,d):
    return .815*r+.58*d, -.58*r+.815*d

ML_DIMS, ML_Y = s.PAD_DECK, s.PAD_Y
UNDER, WELL = DECK-ML_DIMS[2], s.PAD_WELL
ML_XSPAN, ML_YSPAN = (-20.55,20.55), (-14.60,34.20)
PEDESTALS, POSTS = s.ML_PEDESTALS, s.ML_STIFFENERS
DIES, TAILS = s.ML_DIE_Z, s.ML_TSM_DEG
TOWER_XY = s.PAD_TOWER[:2]
TOWER_FEET, TOWER_HALF, FLARE = s.LUT_FEET, 6.10, 30.48
STEEL, CRANE, MAST = s.LUT_STEEL, s.LUT_CRANE, s.LUT_MAST
LEVELS = tuple(DECK+.3048*h for h in s.LUT_LEVELS)
JIB_X = (-26.,11.46)
RADIUS, TIP = s.SV_BASE_DIAMETER/2, s.SV_TIP
FINS, EXITS, BELL_D = s.SV_FIN_SPAN, s.SV_F1_XY, s.SV_F1_EXIT
FROST, VENTS = s.FROST_BELT, s.LOX_PORTS
SIC_SKIRT = (39.13,42.656)
FACTORY_JOINT, SKIRT_FLUTES = 42.072, 224
RING = (42.656,47.634)
TAPER = (66.913,72.691)
IU = (84.783,85.697)
SM_BASE, CM_BASE, CONE_TOP = 94.232,98.347,101.738
ARM_Z, ARM_R = s.PAD_ARMS, s.LUT_REACH
ARM_START, ARM_DURATION = s.LUT_START, s.LUT_DURATION
VENT_FADE, UNLOCK, DEFLECTOR_ON, IGNITION = -72.,-15.,-10.,-8.9
HINGES = tuple((8.49 if i==9 else 2.76 if i<6 else 3.72,
                15.16 if i==1 else 16.04,z) for i,z in enumerate(ARM_Z,1))
RECEIVERS = tuple((0.,r,z) for r,z in zip(ARM_R,ARM_Z))
PLUG_X = (-.31,0.,.31)
PLUG_R, FLANGE_R, BOLT_CIRCLE_R, PULL = .093,.1225,.104,.49
# Fixed, in world metres at rest. Port depth to the contact shoulder is 8 mm.
SEAT_CENTRE, SEAT_DIMS = (0.,5.061,41.1), (1.12,.126,.886)
SEAT_Y, SEAT_R, SEAT_DEPTH = 5.168, .121, .008
# Carrier2 coordinates with the plug axis along -Y.
SHOE_CENTRE, SHOE_DIMS = (0.,.337,.012), (1.123,.262,.768)
FACE_Y, LOOP_Y, BRACKET_Y = -SEAT_DEPTH, (.572,.712), .68
LOOP_RADII = (.053,.025,.04,.046,.085,.05,.039,.028,.06)
def loop_ends(j):
    """Nine pairs of endpoints in Carrier2 and Arm2 local axes, respectively."""
    x=(j-4)*.148
    return ((.72*x,LOOP_Y[int(abs(j-4)<3)],.095 if j%3 else .183),
            (.976*x,-lut('Arm2')['length']+2.30,.10))

# Cameras are fixed to a lagoon platform and an inferred bracket clear
# of the sweep, below the outboard end of parked arm 3. 36 mm horizontal gate.
MOUNTS = {'S1':s.CAPE_WATER, 'S2':(-10.365,16.305,41.69)}
AIMS = {'S1':(0.,0.,40.25),'S2':(-6.25,13.90,41.30)}
SUBJECTS = {'S1':AIMS['S1'],'S2':(-7.78,14.1,41.1)}
LENSES = {'S1':93.,'S2':25.}
SHIFT_X = {'S1':-.072,'S2':-.038}
STOPS = {'S1':8.,'S2':3.5}
ZONES = {'S1':((764.6,-644.2,-23.),(767.5,-641.3,-20.8)),
         'S2':((-11.40,15.30,41.10),(-9.57,17.28,42.96))}
REGIONS = ('LAGOON','SHORE','CAPE','MOUND','LAUNCH','TOWER',
           'STACK','FROST','SPAN','HOSES','COUPLE','LIFE')

def _requested():
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ()
    return args[args.index('--shot')+1].upper() if '--shot' in args else 'S1'

def shot_id():
    """Available to regions, look and cams BEFORE setup_shot as well."""
    return bpy.context.scene.get('A_shot', _requested())

def time_at(f, sid=None):
    sid = sid or shot_id()
    return T0[sid] + (f-1)/(FPS*SLOW[sid])

def frame_at(t, sid=None):
    sid = sid or shot_id()
    return 1.+(t-T0[sid])*FPS*SLOW[sid]

def shot_args(sid=None):
    sid = sid or shot_id()
    return dict(T=T0[sid],frames=(1,FRAMES[sid]),slow=SLOW[sid])

def root(name):
    return bpy.data.objects[name]

def lut(part):
    """lut('Arm2'), lut('Loops2') and lut('Carrier2') are live anchors."""
    return root(root(LUT)['lut_'+part])

def collection(name):
    coll=bpy.data.collections.get(name)
    if coll is None:
        coll=bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(coll)
    return coll

def carrier_pose(t,i=2):
    """World contact centre & yaw for carriers 1 through 8.
    For focus and spacing. Parent geometry to the actual lut('Carrier2').
    """
    def smooth(x):
        u = max(0.,min(1.,x))
        return u*u*(3.-2.*u)
    x,y,z = HINGES[i-1]
    d = y-ARM_R[i-1]
    a = -math.atan2(x,d)
    length = math.hypot(x,d)
    dt = t-ARM_START[i-1]
    u = smooth((dt-.08)/(ARM_DURATION[i-1]-.08))
    u += .36*u*(1.-u)
    b = a*(1.-u) + math.radians(-87.5)*u
    pull = PULL*smooth(dt/.135)
    return (x+length*math.sin(b)-pull*math.sin(b-a),
            y-length*math.cos(b)+pull*math.cos(b-a),z), b-a

def _pose(sid):
    """One set, local frames for this view only. Keys outside the cut are
    handles. Include both lower arm departures in the late view's preroll."""
    sc=bpy.context.scene
    sc['A_shot']=sid
    sc['A_T0']=T0[sid]
    p,c,v=root(PAD),root(COAST),root(VEHICLE)
    # For S2, -440 covers both commands. Constant holds before that are exact.
    for f in range(-440 if sid=='S2' else -72,218):
        t=time_at(f,sid)
        s.set_pad(p,t,f)
        s.set_stack(v,t,f)
        s.set_cape(c,t,f)
    sc.frame_set(1)

def _camera(sid):
    sc=bpy.context.scene
    name='CAM_'+sid
    obj=bpy.data.objects.new(name,bpy.data.cameras.new(name))
    collection('BASE_Optics').objects.link(obj)
    data=obj.data
    data.lens=LENSES[sid]
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=GATE
    data.shift_x=SHIFT_X[sid]
    data.clip_start=.035
    data.clip_end=50000.
    data.dof.use_dof=True
    data.dof.aperture_fstop=STOPS[sid]
    data.dof.aperture_blades=8
    obj.location=MOUNTS[sid]
    for f in (1,FRAMES[sid]):
        aim=Vector(AIMS[sid])
        # A very slight settle across the lagoon. No tracking of the arm.
        if sid=='S1':
            aim.z += .26 if f==1 else -.26
        obj.rotation_euler=(aim-obj.location).to_track_quat('-Z','Y').to_euler()
        obj.keyframe_insert('location',frame=f)
        obj.keyframe_insert('rotation_euler',frame=f)
        data.keyframe_insert('lens',frame=f)
    if sid=='S1':
        data.dof.focus_distance=1002.
    else:
        forward=(Vector(AIMS[sid])-obj.location).normalized()
        for f in range(0,FRAMES[sid]+2):
            nose,yaw=carrier_pose(time_at(f,sid))
            # Use depth along the optical axis on the shifted, wide lens.
            data.dof.focus_distance=forward.dot(Vector(nose)-obj.location)+.078
            data.dof.keyframe_insert('focus_distance',frame=f)
        s.pad_shiver(obj,FRAMES[sid],T0[sid],site='tower')
    return obj

def _guide_boxes(show):
    """Replaceable plain orthogonal mass models. Normally the detailed
    shared anchors take precedence, so there is no doubled skin or shadow.
    The guides can be rendered separately via PAD_BOXES=1."""
    mats={}
    k=s._Kit('PROXY')
    def box(id,desc,loc,size,col='777873',parent=None,rot=(0.,0.,0.)):
        k.collection=collection('PROXY_'+id)
        k.prefix='PROXY_'+id
        m=mats.get(col)
        if m is None:
            m=mats[col]=k.mat(col,col)
        ob=k.box(desc,loc,size,m,parent,rot)
        ob.hide_render=ob.hide_viewport=not show
        return ob
    for rid in REGIONS:
        collection('PROXY_'+rid)
    w,b,r=s.PORCELAIN,s.CARBON,s.OXIDE
    box('LAGOON','Water',(0,0,SEA-.25),(52000,52000,.5),'507583')
    box('CAPE','Site',(0,0,GRADE-.91),(914,914,1.82),'727450')
    # Beyond the octagon a low Atlantic strand is revealed by arm 2.
    box('CAPE','Strand',(990,0,GRADE-1.36),(175,3800,2.57),'958865',rot=(0,0,.269))
    x,y=shore(525,-30)
    box('SHORE','Bank',(x,y,GRADE-1),(50,392,3.4),'3F502E',rot=(0,0,-.619))
    for x,y,rad in TANKS:
        box('CAPE','Tank',(x,y,GRADE+14),(2*rad,2*rad,2*rad),w)
    for x,y,rad in RP_TANKS:
        box('CAPE','Fuel',(x,y,GRADE+4.38),(2*rad,2*rad,8.76),w)
    for x,y,width,length in (*PONDS,BURN_POND):
        box('CAPE','Pond',(x,y,GRADE+.1),(width,length,.22),'547983')
    for x,y in CABINS:
        box('CAPE','Shelter',(x,y,GRADE+2),(8,23,4),w)
    for deg in METRIC_DEG:
        a=math.radians(deg)
        x,y=math.sin(a),math.cos(a)
        box('CAPE','Range head',(METRIC_RANGE*x,METRIC_RANGE*y,GRADE+1.2),
            (22.,1.4,2.4),w,rot=(0,0,-a))
        box('CAPE','Target',(327.5*x+7.8*y,327.5*y-7.8*x,GRADE+13.),(.25,.25,26.),b)
    box('CAPE','MSS',(*MSS_XY,GRADE+61.25),(34,34,122.5))
    box('CAPE','Alignment',ALIGN_CENTRE,ALIGN_DIMS,w)
    box('MOUND','Slot',(0,14,GRADE-.24),(17.7,137,.5),b)
    box('MOUND','Wedge',(0,0,GRADE+6.4),WEDGE,b)
    box('MOUND','Spare',(101,150,GRADE+6.4),(31,15.2,12.8),s.LUT_YELLOW)
    box('MOUND','Median',(0,-215.25,GRADE+4.60),(17.7,190.74,.32),
        '857953',rot=(math.atan(RAMP_GRADE),0,0))
    for d in (-1,1):
        box('MOUND','Shoulder',(d*29.2,14,GRADE+6.4),(40.7,118.9,12.8),'BAAE94')
        for yy in (-49.975,77.975):
            box('MOUND','Return',(d*14.425,yy,GRADE+6.4),(11.15,9.05,12.8),'BAAE94')
        box('MOUND','Lane',(d*14.425,-182.5,APRON-6.57),(11.15,256.32,.4),
            'AA895F',rot=(math.atan(.05),0,0))
        box('MOUND','Service road',(d*25.5,-182.5,APRON-6.57),(7.,256.32,.4),
            '958F80',rot=(math.atan(.05),0,0))
        # Mass the bank down to grade with stepped fills below the road bed.
        for i in range(16):
            h=i*.8
            if h:
                box('MOUND','Fill',(d*18.925,-302.5+16*i,GRADE+h/2),(20.15,16.,h),'BAAE94')
        box('MOUND','Recess',(d*56.,26,APRON-3.35),(14,34,.93),'B8B398')
        for n in range(7):
            box('MOUND','Bay',(d*62.35,9+34*n/6,GRADE+4.9),(.58,.58,9.8),'B8B398')
    for x,y in POLES:
        box('MOUND','Mast',(x,y,APRON+9.15),(.19,.19,18.3))
    for x,y in PEDESTALS+POSTS:
        box('LAUNCH','Leg',(x,y,(UNDER+APRON)/2),(1.65,1.65,UNDER-APRON),'4B4B46')
    for x,y,dx,dy in [(-13.70,ML_Y,13.70,48.80),(13.70,ML_Y,13.70,48.80),
                      (0,-10.725,WELL,7.75),(0,20.525,WELL,27.35)]:
        box('LAUNCH','Deck',(x,y,(UNDER+DECK)/2),(dx,dy,7.62),'41444C')
    for i,ang in enumerate(s.ML_TSM_DEG):
        t=math.radians(ang)
        box('LAUNCH','Tail',(9*math.cos(t),9*math.sin(t),DECK+3.6),(2,1.8,7.2))
    box('TOWER','Elevators',(0,26.02,DECK+51.825),(4.83,3.68,103.65),'343835')
    for x in (-1,1):
        for y in (-1,1):
            a=Vector((17.5*x,24.4+9.1*y,DECK))
            m=Vector((6.1*x,24.4+6.1*y,DECK+FLARE))
            box('TOWER','Foot',(a+m)/2,(.85,.85,(m-a).length),r,
                rot=(m-a).to_track_quat('Z','Y').to_euler())
            box('TOWER','Upright',(m.x,m.y,(m.z+STEEL)/2),(.83,.83,STEEL-m.z),r)
    for h in LEVELS:
        u=max(0,1-(h-DECK)/FLARE)
        box('TOWER','Floor',(0,24.4,h+.14),(12.2+22.8*u,12.2+6*u,.28),r)
    box('TOWER','Crane',(-7.27,24.4,STEEL+1.7),(37.46,4.,2.5),r)
    box('TOWER','Housing',(7.6,24.4,CRANE-2.2),(8,4,4.4),s.LUT_YELLOW)
    box('TOWER','Mast',(0,24.4,(CRANE+MAST)/2),(.31,.31,MAST-CRANE),r)
    for i in range(1,10):
        arm=lut('Arm'+str(i))
        length=arm['length']
        rid='SPAN' if i<3 else 'TOWER'
        box(rid,'Arm'+str(i),(0,-length/2+.55,-.43),(1.9,length-1.1,1.84),r,arm)
        if i==9:
            box(rid,'Room',(0,-length+1.66,.049),s.LUT_WHITE_ROOM,w,arm)
    c=lut('Carrier2')
    box('COUPLE','Shoe',SHOE_CENTRE,SHOE_DIMS,'384146',c)
    for x in PLUG_X:
        box('COUPLE','Plug',(x,.093,0),(.245,.202,.245),s.DURAL,c)
    for j in range(9):
        box('HOSES','Jumper',((j-4)*.132,1.08,.81),(.113,1.18,1.28),b if j%2 else w,c)
    for x,y in EXITS:
        box('STACK','Engine',(x,y,2.8),(3.64,3.64,5.6),'5D5750')
    for a,z,d,col in [(5.12,18.77,10.06,w),(18.77,25.33,10.06,w),
        (25.33,39.13,10.14,s.RIME),(39.13,47.634,10.06,b),
        (47.634,66.913,10.06,w),(66.913,72.691,8.33,w),
        (72.691,84.783,6.60,w),(84.783,85.697,6.60,b),
        (85.697,94.232,5.256,w),(94.232,98.347,3.912,s.DURAL),
        (98.347,101.738,2.31,w),(101.738,TIP,.82,w)]:
        box('FROST' if 25.33<=a<47 else 'STACK','Stage',(0,0,(a+z)/2),(d,d,z-a),col)
    for d in (-1,1):
        box('STACK','Check',(d*5.04,-2.5,12.),(.06,5.,13.54),b)
    box('FROST','Receiver',SEAT_CENTRE,SEAT_DIMS,w)
    for x in PLUG_X:
        box('FROST','Seat',(x,5.144,41.1),(.242,.048,.242),s.DURAL)
    # These dimensions are VDB bounds for fit only. No solid vapour.
    box('LIFE','Vent domain',(1.5,10.5,33.),(47,41,26),w).hide_render=True

def _air_baffles():
    """Closed, static aerodynamic envelopes at T-82, S1 only."""
    k=s._Kit('PROXY_LIFE')
    k.collection=collection('PROXY_LIFE')
    walls=[k.cyl('Tank',(0,0,33.5),RADIUS,27.,None,None,n=48),
           k.box('Core',(0,26.02,33.),(4.83,3.68,27.),None,None)]
    for x in (-6.1,6.1):
        walls.append(k.box('Column',(x,18.30,37.),(.90,.90,15.),None,None))
    h=Vector(HINGES[1])
    q=Vector(RECEIVERS[1])
    walls.append(k.box('Walkway',(q+h)*.5-Vector((0,0,1.)),(1.96,(q-h).length,.82),
                       None,None,rot=(0,0,-math.atan2(h.x,h.y-q.y))))
    for wall in walls:
        wall.hide_render=True
        wall.display_type='WIRE'
        wall.hide_set(True)
    return walls

# Real low-resolution vent caches for camera and light proofs. Use only if
# already present. The region owns the definitive simulations and their names.
_GUIDE_FLOW=(('vent',184,60,'6555bfb41e2b780863b2'),
             ('relief',192,36,'3a1346c653cfac4a92c8'))
def _guide_flow(sid):
    here=Path(__file__).resolve().parent
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ()
    use_life=('--only' not in args or 'LIFE' in
              {x.strip().upper() for x in args[args.index('--only')+1].split(',')})
    if use_life and any((d/'region_life.py').exists() for d in (here,here/'live')):
        return
    if os.environ.get('PAD_BOXES','0')=='1':
        return
    cache=__import__('os').environ['C2V_SIMCACHE']
    def cached(key):
        return any((d/key/'done.json').is_file() for d in (Path(os.environ['C2V_SIMCACHE']),))
    if sid=='S1':
        for kind,res,warm,key in _GUIDE_FLOW:
            if cached(key):
                options=(dict(obstacles=_air_baffles(),swirl=.87) if kind=='vent' else
                         dict(look=dict(s.GAS_LOOKS['relief'],density=15.3)))
                s.launch_gas('PROXY_LIFE_'+kind,kind=kind,**shot_args(sid),warm=warm,res=res,
                             preview=False,cache=cache,collection=collection('PROXY_LIFE'),**options)
        return
    if not cached('930ab3ee6650bdeef53b'):
        return
    import gas
    c=lut('Carrier2')
    g=gas.opening(c,(.25,.25),3.5,(0,-1.,-.42),smoke=.55,heat=-.38,
                  spread=.31,flicker=.48,stop=80,ramp=.13,inherit=.85)
    return gas.simulate('PROXY_LIFE_Bleed',((-11.,6.,37.5),(-2.,19.,43.)),[g],
         warm=17,res=222,preview=False,floor=False,buoyancy=.66,swirl=.74,fade=.96,
         wind=tuple(.29*v for v in WIND),seed=109,frames=(1,103),
         look=dict(look='steam',density=4.3,anisotropy=.23,color=(.96,.975,1.)),
         cache=cache,collection=collection('PROXY_LIFE'))

def build_base():
    sc=bpy.context.scene
    sid=_requested()
    sc.render.engine='CYCLES'
    sc.cycles.device='GPU'
    sc.render.resolution_x,sc.render.resolution_y=RESOLUTION
    sc.render.resolution_percentage=100
    sc.render.pixel_aspect_x=sc.render.pixel_aspect_y=1.
    sc.render.fps,sc.render.fps_base=FPS,1.
    sc.render.compositor_device='CPU'
    sc.render.use_motion_blur=True
    sc.render.motion_blur_shutter=.5
    sc.render.film_transparent=False
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.013
    sc.cycles.volume_bounces=8
    sc.cycles.max_bounces=12
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=1.1
    sc.unit_settings.system='METRIC'
    sc.unit_settings.scale_length=1.
    sc.frame_start,sc.frame_end=1,FRAMES[sid]
    show=os.environ.get('PAD_BOXES','0')=='1'
    vl=bpy.context.view_layer
    for tag in ('Pad','Vehicle','Cape','Day'):
        coll=collection('BASE_'+tag)
        vl.active_layer_collection=vl.layer_collection.children[coll.name]
        if tag=='Pad':
            p=s.pad39a('BASE_P',T=T0[sid])
            assert p.name==PAD and p['tower']==LUT
        elif tag=='Vehicle':
            s.saturn('BASE_V')
        elif tag=='Cape':
            s.cape('BASE_C')
        else:
            s.morning('BASE_D')
        if tag!='Day':
            coll.hide_render=show
    vl.active_layer_collection=vl.layer_collection
    _pose(sid)
    for name in FRAMES:
        _camera(name)
    sc.camera=root('CAM_'+sid)
    _guide_boxes(show)
    _guide_flow(sid)
    sc.frame_set(1)

def setup_shot(shot_id):
    sc=bpy.context.scene
    if sc.get('A_shot')!=shot_id:
        _pose(shot_id)
        proxy=bpy.data.collections.get('PROXY_LIFE')
        if proxy:
            # Direct interactive switches also keep a single clock. Only
            # remove guide volumes and their containers, never production FX.
            for ob in list(proxy.objects):
                if ob.type=='VOLUME':
                    volume=ob.data
                    bpy.data.objects.remove(ob,do_unlink=True)
                    if not volume.users:
                        bpy.data.volumes.remove(volume)
                elif ob.type=='EMPTY' or ob.name.startswith(('PROXY_LIFE.Tank',
                        'PROXY_LIFE.Walkway','PROXY_LIFE.Core','PROXY_LIFE.Column')):
                    bpy.data.objects.remove(ob,do_unlink=True)
            _guide_flow(shot_id)
    sc.frame_start=1
    sc.frame_end=FRAMES[shot_id]
    sc.camera=root('CAM_'+shot_id)
    sc.frame_set(1)
