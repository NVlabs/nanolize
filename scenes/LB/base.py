"""Held at full thrust | B, one physical set per shot.
Use package('ID') to get your collection and its share of the keyed originals.
Nothing in here runs at render time. All frames passed to builders are local.
"""
import bpy, shared as s
import os, sys, random
from math import pi, sin, cos, radians
from mathutils import Vector

FPS = 24
# first B frame, count, T at local 1, real capture fps. No interpolation at edits.
CLOCK = {'S1':(1,70,-8.90,144), 'S2':(71,88,-6.45,35),
         'S3':(159,105,-3.8625,64), 'S4':(264,70,-2.22,40),
         'S5':(334,70,-.46,180), 'S6':(404,88,-.06,50)}
FRAMES = {k:v[1] for k,v in CLOCK.items()}
def _requested():
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    return args[args.index('--shot')+1].strip().upper() if '--shot' in args else 'S1'
SID = _requested()
FIRST, N, T0, RATE = CLOCK[SID]
SLOW = RATE/FPS
def T(f, sid=SID):
    return CLOCK[sid][2]+(f-1)/CLOCK[sid][3]
def frame_at(t, sid=SID):
    return 1+(t-CLOCK[sid][2])*CLOCK[sid][3]
def window(a=1,b=None):
    """The matching **kwargs for launch_gas, ice_shower and igniters."""
    return dict(T=T(a),frames=(a,N if b is None else b),slow=SLOW)
def samples(a=0,b=None):
    for f in range(a,(N+1 if b is None else b)+1):
        yield f,T(f)
# Measured from the exit plane. Positions in metres. Disputed dimensions follow BIBLE.
ORIGIN = s.PAD_STACK
SEA, GRADE, APRON_Z, DECK_Z = s.PAD_SEA,s.PAD_GRADE,s.PAD_BASE,s.PAD_Z
APRON_SIZE, APRON_Y = s.PAD_APRON,14.
TRENCH, MOUTHS, WEDGE = s.PAD_TRENCH,s.PAD_MOUTHS,s.PAD_DEFLECTOR
WEDGE_PROFILE = s.PAD_DEFLECTOR_PROFILE
SPRAY_HEADS = tuple((d*8.27,i*1.85,APRON_Z-.64) for d in (-1,1) for i in range(-8,9))
DECK_SIZE, DECK_Y, WELL, BOTTOM = s.PAD_DECK,s.PAD_Y,s.PAD_WELL,-4.82
RIM = WELL/2
FEET, STAYS, NOZZLES = s.ML_PEDESTALS,s.ML_STIFFENERS,s.ML_NOZZLES
DIES = s.ML_SHOE
CONTACT_Z, TOE_Z = s.ML_DIE_Z,6.193
JAW_PIVOT, HOOD_PIVOT = (6.565,0.,4.85),(7.22,0.,5.23)
HOLD_BASE, HOLD_ANGLES = (8.2,0,DECK_Z),(0,90,180,270)
TAIL_ANGLES, TAIL_AZ, TAIL_RZ = s.ML_TSM_DEG,(25,155,205),s.ML_TSM_RZ
def radial(a,r,z):
    return (r*cos(radians(a)),r*sin(radians(a)),z)
TAIL_CONTACTS = tuple(radial(a,*TAIL_RZ) for a in TAIL_ANGLES)
TAIL_PIVOTS = tuple((x+2.27*cos(radians(b)),y+2.27*sin(radians(b)),6.05)
                    for (x,y,z),b in zip(TAIL_CONTACTS,TAIL_AZ))
LUT_Y, LUT_FACE, LUT_TOP, CRANE, MAST = 24.4,18.3,118.624,124.10,136.25
ARMS, PORTS, RETURN = s.PAD_ARMS,s.SV_PORTS,s.PAD_RELEASE
VEHICLE_D, FIN_SPAN, TIP = s.SV_BASE_DIAMETER,s.SV_FIN_SPAN,s.SV_TIP
SIC_SKIRT, ICE_BELT, SIC_CUT = (5.12,11.95), s.FROST_BELT,42.656
F1_XY, F1_D, F1_SPAN, DARK = s.SV_F1_XY,s.SV_F1_EXIT,12.883,s.F1_DARK_LENGTH
START, GLOW = s.F1_START,s.F1_GLOW  # 1 2 3 4 5
CAP, PUFF, FIRE, PEAK, DRAW, OK = -8.90,-3.60,-3.30,-3.05,-2.6,-1.60
RELEASE, THROW, IU, WATER = .30,.45,.60,2.
MAST_LIFT, MAST_PARK, VISOR_CLOSE = .49,1.05,1.36
PIN_STROKE, TRIP_RISE = .15,.019
BURST_WIDTH, BURST_HEIGHT = 30.,(12.,15.)
CLOUD_TOP = ((-2.,40.),(-1.6,67.),(-.4,120.)) # above pad
SUN_ANGLES, WIND, METRIC = s.PAD_SUN,s.PAD_WIND,s.PAD_CAMERA
# lens location, optical centre, mm on 36 mm gate, attachment, f number.
# All mounts locked. Tremble is on camera delta rotations at 6 samples/frame.
CAMERAS = {
    'S1': ((6.59,.23,-2.18),(2.72,2.92,.12),28.,'deck',3.2),
    'S2': ((8.94, -0.51, -11.13),(0.0, 0.0, -4.61),12.5,'deck',4.),
    'S3': ((METRIC[0]+2.5,METRIC[1]+4.33,-21.57),(0.,1.,5.12),246.,'metric',5.6),
    'S4': (METRIC,(0.,4.,53.5),45.5,'metric',5.6),
    'S5': ((6.57, -0.68, -0.78),(2.52, 3.18, -1.3),17.5,'deck',4.),
    'S6': ((7.28, -3.5, 5.99),(5.62, 0.0, 6.21),49.0,'deck',4.0),
}
SUBJECT = {'S1':(3.27,3.27,0.), 'S2':(0,0,-4.82), 'S3':(0,0,7.8),
           'S4':(0,0,46.), 'S5':(3.27,3.27,-1.4), 'S6':(5.218,-.154,5.81)}
SHUTTER = dict(zip(CLOCK,(.32,.45,.5,.5,.25,.25)))
HARDWARE = ('APRON','DECK','TOWER','STACK','BELLS','HOLD','MASTS')
FX = ('SPARK','LIFE','JETS','BURST','CHANNEL','SOUTH','NORTH')
IDS = HARDWARE + FX

def _coll(name):
    c=bpy.data.collections.get(name)
    if c is None:
        c=bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c

def package(rid):
    """Call first in build(). Returns a linked collection. Master mesh names
    start with ID_, pivot names are stable and live in BASE_RIG. Link new
    objects into the returned collection. This does not change active layer."""
    assert rid in IDS
    c=_coll(rid)
    c.hide_render=c.hide_viewport=False
    return c

def move_to(ob, c):
    if c not in ob.users_collection: c.objects.link(ob)
    for a in list(ob.users_collection):
        if a!=c: a.objects.unlink(ob)
    return ob

def collect(root, rid):
    """For NEW effects made by a shared factory. Call after all keying.
    Does not rename source objects used by set_stack or set_pad."""
    c=package(rid)
    for o in [root]+list(root.children_recursive):
        move_to(o,c)
        if not o.name.startswith(rid+'_'): o.name=rid+'_'+o.name
        if o.data and not o.data.name.startswith(rid+'_'): o.data.name=rid+'_'+o.data.name
    return root

def _assets():
    """One copy of the real launcher, stack and setting. Keep every rig datum
    active, even in isolated VDB bakes. Each package brings its mesh layer
    into the render by calling package(). On failure setup_shot restores boxes.
    Shared material slots split at package seams so local edits stay local.
    """
    global PAD, ML, LUT, GROUND, STACK, CAPE, BELLS, SHOES, ANCHORS, MASTS, DAY, WASH
    objs=bpy.data.objects
    PAD=s.pad39a('TOWER_P',T=T0)
    GROUND,ML,LUT=(objs[PAD[i]] for i in ('ground','launcher','tower'))
    STACK=s.saturn('STACK_SV')
    CAPE=s.cape('APRON_C')
    BELLS={i:objs['STACK_SV.F1.'+str(i)] for i in range(1,6)}
    SHOES={i:objs['STACK_SV.Shoe'+str(i)] for i in range(1,5)}
    ANCHORS={i:objs['TOWER_P.M.Anchor'+str(i)] for i in range(1,5)}
    MASTS={i:objs['TOWER_P.M.Mast'+name] for i,name in enumerate(s.ML_TSM_NAMES,1)}
    DAY=s.morning('BASE_AM')
    WASH=s.flame_light('BASE_Hot',T=T0)
    for o in DAY.children: o.name='BASE_LAMP_Sun'
    for o in WASH.children: o.name='BASE_LAMP_'+o.name.rsplit('.',1)[-1]
    # Source transforms are constant before the first frame in each moving
    # gas preroll. Key the whole physical run and both shutter handles.
    for f,t in samples(-round(RATE*min(1.65,max(0.,T0+4.95))),N+2):
        s.set_stack(STACK,t,f)
        if f>=0:
            s.set_pad(PAD,t,f)
            s.set_cape(CAPE,t,f)
            s.set_flame_light(WASH,t,f)
    if SID=='S6':
        # Trip and mast lift both fall between frames. Without subframe
        # keys the interpolated carrier has already travelled 1 mm at trip.
        for t in (THROW,MAST_LIFT,.53,.535,MAST_PARK):
            at=frame_at(t)
            s.set_stack(STACK,t,at)
            s.set_pad(PAD,t,at)
        for anchor in ANCHORS.values():
            # Mechanical state. Opening travel remains on ML['Clamp#'].
            for f,state in ((frame_at(RELEASE)-.01,False),(frame_at(RELEASE),True)):
                anchor['released']=state
                anchor.keyframe_insert(data_path='["released"]',frame=f)
    rig=_coll('BASE_RIG')
    tables={}
    for rid in HARDWARE:
        tables[rid]=_coll(rid)
        tables[rid].hide_render=True
    owners={}
    def assign(root,rid):
        for ob in [root]+list(root.children_recursive): owners[ob]=rid
    assign(CAPE,'APRON')
    assign(GROUND,'APRON')
    assign(ML,'DECK')
    assign(LUT,'TOWER')
    assign(STACK,'STACK')
    for o in BELLS.values(): assign(o,'BELLS')
    for i in SHOES:
        for o in (ANCHORS[i],SHOES[i]): assign(o,'HOLD' if i==1 else 'MASTS')
    for o in MASTS.values(): assign(o,'MASTS')
    for ob in [PAD,DAY,WASH]+list(DAY.children)+list(WASH.children):
        move_to(ob,rig)
    geo={}; mats={}
    for ob,rid in owners.items():
        if ob.type=='EMPTY':
            move_to(ob,rig)
            continue
        c=tables[rid]
        move_to(ob,c)
        original=ob.name
        ob['shared_name']=original
        def tag(name):
            for prefix in ('TOWER_P.M.','TOWER_P.G.','STACK_SV.'):
                if name.startswith(prefix): return rid+'_'+name[len(prefix):]
            return rid+'_'+name
        if not original.startswith(rid+'_'): ob.name=tag(original)
        if not ob.data: continue
        data=ob.data
        if data in geo and geo[data]!=rid:
            data=ob.data=data.copy()
        if data in geo: continue
        geo[data]=rid
        if not data.name.startswith(rid+'_'): data.name=tag(data.name)
        for j,m in enumerate(data.materials):
            if m is None or m.name.startswith(rid+'_'): continue
            if (rid,m) not in mats:
                cp=m.copy()
                cp.name=tag(m.name)
                mats[rid,m]=cp
            data.materials[j]=mats[rid,m]
    for im in bpy.data.images:
        if im.name.startswith('TOWER_P.M.'): im.name='DECK_'+im.name[10:]
        if im.name.startswith('TOWER_P.G.'): im.name='APRON_'+im.name[10:]
    # One shared set of invisible obstacles. No shot-specific mesh selection.
    global SOLIDS
    sol=s.flow_solids('BASE_Solid',stack=STACK)
    SOLIDS=tuple(sorted(sol.children,key=lambda o:o.name))
    for o in (sol,)+SOLIDS: move_to(o,rig)
    bpy.context.scene.frame_set(1)

def _cameras():
    for i,(sid,(p,q,mm,site,fstop)) in enumerate(CAMERAS.items()):
        data=bpy.data.cameras.new('CAM_'+sid)
        o=bpy.data.objects.new(data.name,data)
        _coll('BASE_CAMERAS').objects.link(o)
        data.sensor_width=36
        data.sensor_fit='HORIZONTAL'
        data.lens=mm
        data.clip_start=.035
        data.clip_end=20000
        delta=Vector(q)-Vector(p)
        o.location=p
        o.rotation_euler=delta.to_track_quat('-Z','Y').to_euler()
        data.dof.use_dof=True
        data.dof.focus_distance=(Vector(SUBJECT[sid])-Vector(p)).dot(delta.normalized())
        data.dof.aperture_fstop=fstop
        data.dof.aperture_blades=8
        first,n,t0,rate=CLOCK[sid]
        for f in (1,n):
            o.keyframe_insert('location',frame=f)
            o.keyframe_insert('rotation_euler',frame=f)
        s.pad_shiver(o,n,t0,slow=rate/FPS,site=site,seed=5060+i)
        o['capture_fps']=rate
        o['T0']=t0
        o['site']=site

def setup_shot(shot_id):
    sc=bpy.context.scene
    sc.camera=bpy.data.objects['CAM_'+shot_id]
    sc.frame_start,sc.frame_end=1,FRAMES[shot_id]
    study = os.environ.get('B_SHARED_STUDY') == '1'
    for rid in HARDWARE:
        # If a region raised during construction, the proxy remains.
        proxy = bpy.data.collections.get('PROXY_'+rid)
        if proxy is not None:
            proxy.hide_render=proxy.hide_viewport=study
        live=_coll(rid)
        live.hide_render=live.hide_viewport=proxy is not None and not study
    sc.frame_set(1)

def build_base():
    sc=bpy.context.scene
    r=sc.render
    r.engine='CYCLES'
    sc.cycles.device='GPU'
    r.resolution_x,r.resolution_y,r.resolution_percentage=3840,2160,100
    r.fps,r.fps_base=FPS,1.
    r.image_settings.file_format='PNG'
    r.compositor_device='CPU'
    r.use_motion_blur=True
    r.motion_blur_shutter=SHUTTER[SID]
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=10
    sc.cycles.volume_bounces=8
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=1.1
    sc['B_shot'],sc['B_first'],sc['T0'],sc['slow']=SID,FIRST,T0,SLOW
    _assets()
    _cameras()
    _blockout()
    setup_shot(SID)

# Composition maquettes only. These live entirely inside disposable PROXY_*
# collections. Box subdivisions describe negative space (well, bores, jaws).
def _blockout():
    kits={rid:s._Kit('BLOCK_'+rid) for rid in IDS}
    for rid,k in kits.items(): k.collection=_coll('PROXY_'+rid)
    paint={}
    def box(rid,n,p,dim,hex,parent=None,rot=(0,0,0),bevel=0.,emit=0.,metal=0.):
        k=kits[rid]
        key=(rid,hex,emit,metal)
        if key not in paint:
            m=k.mat(hex,hex,metal,.35)
            bs=m.node_tree.nodes.get('Principled BSDF')
            if rid in ('BURST','SOUTH','NORTH','JETS','CHANNEL'):
                bs.inputs['Specular IOR Level'].default_value=0.
                bs.inputs['Roughness'].default_value=1.
            if emit:
                bs.inputs['Emission Color'].default_value=s._rgba(hex)
                bs.inputs['Emission Strength'].default_value=emit
                if rid=='BURST':
                    bs.inputs['Base Color'].default_value=(.006,.003,.001,1.)
            paint[key]=m
        return k.box(n,p,dim,paint[key],parent,rot,bevel)
    def beam(rid,n,a,b,w,hx,parent=None):
        A,B=Vector(a),Vector(b)
        return box(rid,n,(A+B)/2,(w,w,(B-A).length),hx,parent,(B-A).to_track_quat('Z','Y'))
    def pose(o,f,p=None,scale=None):
        if p is not None:
            o.location=p
            o.keyframe_insert('location',frame=f)
        if scale is not None:
            o.scale=(scale,)*3 if isinstance(scale,(int,float)) else scale
            o.keyframe_insert('scale',frame=f)
    def glow(o,keys):
        for t,x in keys:
            pose(o,frame_at(t),scale=max(x,.0001))
    white,black,red,metal,graph=s.PORCELAIN,s.CARBON,s.OXIDE,s.DURAL,'51545A'
    # Grade, paired aprons, trench, lanes and the pieces of the Cape horizon.
    def g(*a,**k):return box('APRON',*a,**k)
    g('grade',(0,0,GRADE-.51),(5500,4800,1),'657147')
    g('invert',(0,14,GRADE-.05),(17.7,137,.10),'403738')
    g('ridge',(0,0,APRON_Z-.83),(15.2,1.65,1.65),'24221D',bevel=.36,metal=.32)
    for d in (-1,1):
        g('wall',(29.20*d,14,GRADE+6.4),(40.70,118.9,12.8),'A8A293')
        g('revetment',(d*63.4,14,GRADE+5.84),(31.8,117.,1.28),'ABA69A',rot=(0,d*.411,0))
        g('lip',(d*9.12,14,GRADE+6.4),(.54,137,12.8),'5C493D')
        g('ramp',(d*14.425,-182.5,GRADE+6.1),(11.15,256.33,.6),'AC875E',rot=(.04996,0,0))
        for j in range(16):
            z=(15.5-j)*.8
            g('fill',(d*14.425,-62.5-16*j,GRADE+z*.5-.19),(11.,16.,z),'897565')
        g('lane',(d*14.425,-50.1,APRON_Z-.11),(11.15,9.2,.22),'AC875E')
        g('wedge',(0,d*7.65,GRADE+6.16),(15.2,19.51,.7),'25211F',rot=(-d*.666,0,0))
        g('services',(d*36,25,APRON_Z+2.4),(17,12,4.8),'7A7267')
        g('bunker',(d*38,-21,APRON_Z+1.15),(8,13,2.3),'867C6D')
        g('bulk storage',(d*312.54,312.54,GRADE+12),(21.68,21.68,21.68),white,bevel=8.)
        g('pond',(d*57,215,GRADE),(46,76,.06),'637B81')
    g('MSS',(-990,-1850,GRADE+61),(42,52,122),'878B88')
    g('spare',(0,124,GRADE+6.4),(15.2,31,12.8),'DCA542',bevel=3.2)
    for x,y in s.PAD_POLES:
        g('pole',(x,y,APRON_Z+8.5),(.21,.21,17),'4A4745')
        g('unlit bank',(x,y,APRON_Z+17),(1.68,.58,1.28),'54555A')
    g('target',(327.5*cos(pi/6)-3.9,-163.75-7.8*cos(pi/6),GRADE+13),(.25,.25,26),black)
    # Box has an entirely empty throat. Feet span the air below it.
    def dbox(n,p,size,hx=graph,**k):return box('DECK',n,p,size,hx,**k)
    for x,y in FEET:
        dbox('pedestal',(x,y,-8.17),(2.5,2.5,6.70),'626569')
        dbox('cap',(x,y,-5.22),(3.9,3.5,.80),'484549')
    for x,y in STAYS: dbox('stiffener',(x,y,-8.17),(1.1,1.1,6.70),'494C54')
    for x0,x1,y0,y1 in [(-20.55,-RIM,-14.6,34.2),(RIM,20.55,-14.6,34.2),
                         (-RIM,RIM,-14.6,-RIM),(-RIM,RIM,RIM,34.2)]:
        dbox('housing',((x0+x1)/2,(y0+y1)/2,-1.01),(x1-x0,y1-y0,7.62),metal=.18)
    for i in range(4):
        a=i*pi/2
        dbox('liner',(6.88*cos(a),6.88*sin(a),-1.01),(.09,13.66,7.6),'3B3535',rot=(0,0,a),metal=.32)
        dbox('rim',(6.97*cos(a),6.97*sin(a),2.88),(.32,13.95,.18),'585758',rot=(0,0,a))
    for d in (-1,1):
        for j in range(7):
            dbox('beam',(d*(7.3+2*j),DECK_Y,BOTTOM-.116),(.235,48.62,.226),'3D4046')
        for j in range(14):
            dbox('rib',(d*20.60,-13.85+3.61*j,-1.0),(.28,.23,7.54),'41464A')
    # Splayed core and five connected service lines. A small armature at a distance.
    def tower(*a,**k): return box('TOWER',*a,**k)
    tower('shaft',(0,LUT_Y,60.712),(7,9,115.824),'5C3731')
    for u in (-1,1):
        for v in (-1,1):
            points=[(u*8.75,LUT_Y+v*5.9,DECK_Z),(u*5.28,LUT_Y+v*5.68,33.),(u*5.28,LUT_Y+v*5.68,LUT_TOP)]
            for a,b in zip(points,points[1:]): beam('TOWER','legs',a,b,1.14,red)
    for ft in s.LUT_LEVELS:
        z=DECK_Z+ft*.3048
        tower('platform',(0,24.4,z),(11.75+max(0.,(33.-z)*.212),12.2,.53),red)
    levels=[DECK_Z+ft*.3048 for ft in s.LUT_LEVELS]
    for j,(za,zb) in enumerate(zip(levels,levels[1:])):
        x0,x1=(5.28+max(0.,33.-z)*.115 for z in (za,zb))
        for d in (-1,1):
            y=5.68*(-1)**j
            beam('TOWER','brace',(d*x0,LUT_Y+y,za),(d*x1,LUT_Y-y,zb),.44,red)
            beam('TOWER','brace',(x0,LUT_Y+d*5.68,za),(-x1,LUT_Y+d*5.68,zb),.31,red)
    for i,z in enumerate(ARMS,1):
        if i in PORTS:
            y=PORTS[i][1]
            tower('arm',(1.,(18.6+y)/2,z),(2.4,18.6-y,1.68),red,rot=(0,0,-.125))
        else: tower('parked',(-3.3,15.9,z),(14.1,2.1,1.66),red)
    tower('white room',(-10,15.9,100.336),s.LUT_WHITE_ROOM,white)
    tower('crane',(-7,24.4,121.55),(38,4,3.76),red)
    tower('drive',(9,24.4,121.55),(6.5,5.1,5.1),s.LUT_YELLOW,bevel=1.)
    tower('rod',(0,24.4,129.95),(.19,.19,12.6),black)
    # Stage paint as vertical sectors, not a solid enclosing rectangle.
    def ship(n,p,size,hx,**k):return box('STACK',n,p,size,hx,STACK,**k)
    for z0,z1,w,hx,b in ((5.12,18.77,9.64,black,2.8),(18.77,39.12,10.06,white,3.7),
                           (39.12,49.4,9.64,black,2.9),(49.4,66.91,10.06,white,3.7),
                           (66.91,72.69,8.24,white,3.),(72.69,84.78,6.6,white,2.4),
                           (84.78,85.697,6.6,black,.34),(85.697,94.232,5.36,white,2.),
                           (94.232,98.347,3.912,metal,1.4),(98.347,101.74,2.77,white,.95),
                           (101.74,110.646,.81,white,.21)):
        ship('core',(0,0,(z0+z1)/2),(w*.69,w*.69,z1-z0),hx)
        if z0 not in (5.12,39.12):
            for j in range(16):
                a=pi*j/8
                ship('barrel',(.444*w*cos(a),.444*w*sin(a),(z0+z1)/2),
                     (.112*w,.2*w,z1-z0),hx,rot=(0,0,a))
    for i in range(4):
        a=pi/2*i
        for h0,h1 in ((5.12,18.77),(39.12,49.4)):
            for j in range(6):
                t=a+(j-2.5)*pi/12
                ship('roll',(4.91*cos(t),4.91*sin(t),(h0+h1)/2),(.24,1.33,h1-h0),
                     black if j>=3 else white,rot=(0,0,t))
        t=a+pi/4
        ship('cowl',(5.49*cos(t),5.49*sin(t),6.88),(2.97,3.46,5.5),black,rot=(0,0,t),bevel=.71)
        ship('fin',(7.83*cos(t),7.83*sin(t),6.45),(3.54,.23,3.16),white,rot=(0,0,t))
    ship('plate',(0,0,5.21),(9.12,9.10,.253),'363735')
    for i,(x,y) in enumerate(F1_XY,1):
        def bell(n,p,size,hx,**kw):return box('BELLS',n,p,size,hx,STACK,**kw)
        bell('throat',(x,y,2.8),(2.51,2.51,1.15),'232122',bevel=.44)
        bell('neck',(x,y,4.10),(1.52,1.52,2.17),'8A847B',bevel=.23)
        for j in range(14):
            a=2*pi*j/14
            bell('bore',(x+1.416*cos(a),y+1.416*sin(a),1.299),
                 (.04,.818,2.674),'221E1C',rot=(0,-.265,a))
            for h,rad,w,dh,hx,tilt in [(1.33,1.52,.165,2.56,'908775',-.265),
                                      (.061,1.774,.13,.122,'D6D3C9',0.),
                                      (.39,1.779,.132,.091,'AAA79C',0.)]:
                bell('jacket',(x+rad*cos(a),y+rad*sin(a),h),(w,max(.813,.46*rad),dh),hx,
                     rot=(0,tilt,a),bevel=.012,metal=.49)
    # Local coordinates of real keyed pivots keep contact at a scale of mm.
    for i in range(1,5):
        rid='HOLD' if i==1 else 'MASTS'
        def h(n,p,size,hx,par=ANCHORS[i],**kw):return box(rid,n,p,size,hx,par,**kw)
        h('casting',(8.20,0,.83),(2.70,1.80,1.66),'595651',bevel=.13)
        h('cheek',(6.91,0,1.67),(3.21,.80,1.11),'67625E',rot=(0,.46,0),bevel=.10)
        h('table',(5.48,0,2.637),(.76,.72,.41),'6C6865',bevel=.04)
        h('boss',(6.565,0,2.05),(.64,1.06,.64),'48433F',bevel=.186)
        for d in (-1,1):
            h('die',(5.218,d*.154,2.9265),(.18,.18,.167),'797572',bevel=.025,metal=.69)
            h('collar',(5.218,d*.154,2.867),(.226,.226,.049),metal,bevel=.018,metal=.68)
            h('pin',(5.218,d*.154,5.022),(.066,.066,.156),'BDB7A9',SHOES[i],bevel=.02,metal=.6)
            for xx in (5.093,5.257):
                h('hex',(xx,d*.332,5.282),(.056,.032,.051),metal,SHOES[i],bevel=.01,metal=.51)
        h('shoe',(5.18,0,5.277),(.352,.641,.354),white,SHOES[i],bevel=.016)
        h('face',(5.223,0,5.467),(.21,.428,.032),metal,SHOES[i])
        jaw=ML['Clamp'+str(i)]
        h('hook',(-.638,0,.724),(.32,.497,1.815),'847E6F',jaw,rot=(0,-.575,0),bevel=.054)
        h('toe',(-1.167,0,1.563),(.51,.49,.34),metal,jaw,bevel=.027)
        h('hinge',(-1.305,0,1.55),(.147,.63,.147),'605853',jaw,bevel=.063)
        h('pivot',(-1.305,0,1.55),(.09,.669,.09),metal,jaw,bevel=.035)
        pin=h('unlatch',(-.94,-.265,1.33),(.10,.068,.24),'423E3D',jaw,
              rot=(0,-.575,0),bevel=.02,metal=.54)
        for t,travel in ((RELEASE-.005,0.),(RELEASE,.039),(RELEASE+.021,.119)):
            pose(pin,frame_at(t),(-.94+travel*.54,-.265,1.33-travel*.84))
        h('land',(-1.346,0,1.368),(.168,.382,.05),'514E47',jaw)
        h('cover',(1.34,0,.51),(.61,1.35,1.81),white,ML['Cover'+str(i)],rot=(0,-.41,0),bevel=.18)
    for i,p in MASTS.items():
        box('MASTS','foot',(.34,0,.91),(1.42,1.27,1.82),white,p,bevel=.09)
        for d in (-1,1): box('MASTS','mast',(.2,d*.55,3.15),(.39,.135,3.48),graph,p)
        box('MASTS','visor',(.01,0,5.55),(1.27,1.29,1.45),white,p,bevel=.32)
        box('MASTS','boom',(-1.02,0,.11),(2.18,.54,.26),metal,ML['Tail'+str(i)])
        box('MASTS','carrier',(-2.11,0,.25),(.32,.84,.84),'79746A',ML['Carrier'+str(i)])
    _effects(box,pose,glow)

def _effects(box,pose,glow):
    """Key coloured blocking masses for timing and occlusion, never final FX."""
    rng=random.Random(213)
    if SID in ('S1','S2'):
        for i,(x,y) in enumerate(F1_XY):
            l=bpy.data.lights.new('BLOCK_Pyro','POINT')
            l.shadow_soft_size=.49
            l.color=(1.,.39,.123)
            o=bpy.data.objects.new('BLOCK_Pilot',l)
            _coll('PROXY_SPARK').objects.link(o)
            o.location=(x,y,.24)
            for t,e in [(-8.91,0.),(-8.86,12.),(-8.725,28.),(-8.45,5.),(-8.2,0.),
                        (START[i],0.),(START[i]+.18,6.),(GLOW[i]-.11,36.),(GLOW[i]+.12,255.)]:
                l.energy=e
                l.keyframe_insert('energy',frame=frame_at(t))
            for j in range(63):
                a=pi*(i*.5+.07+j%2)
                p=Vector((x+1.61*cos(a),y+1.61*sin(a),.14))
                t0=CAP+rng.uniform(.006,.23) if SID=='S1' else GLOW[i]+rng.uniform(.01,.72)
                v=Vector((-cos(a)*rng.uniform(2,9),-sin(a)*rng.uniform(2,9),-rng.uniform(6,17)))
                ob=box('SPARK','trail',p,(.012,.012,rng.uniform(.026,.08)),
                       rng.choice(['FFBD5B','FFDC86','FF792D']),rot=v.to_track_quat('Z','Y'),emit=62.)
                for t,w in ((-.01,.0001),(.005,1.),(.19,.76),(.301,.0001)):
                    pose(ob,frame_at(t0+t),p+v*t+Vector((0,0,-4.9*t*t)),w)
    if SID in ('S2','S3','S4'):
        for d in (-1.,1.):
            box('CHANNEL','spray',(0,d*4,-14.7),(15.6,6,.84),'8E928A',rot=(-d*.62,0,0),bevel=.4)
            tube=box('CHANNEL','turn',(0,d*(26 if d<0 else 40),-16.1),
                     (14.1,52 if d<0 else 80,8.3),'FF9927',bevel=2.,emit=19.)
            glow(tube,[(-4.35,0),(-4.10,.25),(-3.58,.68),(-3.05,1.)])
    if SID=='S5':
        for i,(x,y) in enumerate(F1_XY):
            for j in range(22):
                a=j*pi/11
                h=DARK+rng.uniform(-.33,.25)
                q=rng.choice(('270F05','311507','371906','311304'))
                ob=box('JETS','film',(x+1.634*cos(a),y+1.634*sin(a),-h*.5),
                    (.295,.509,h),q,STACK,rot=(0,0,a),emit=.68)
                for f in range(-5,N+9,7):
                    stretch=rng.uniform(.96,1.06)
                    pose(ob,f,(x+1.634*cos(a),y+1.634*sin(a),-h*.5*stretch),(1.,1.,stretch))
                box('JETS','band',(x+1.68*cos(a),y+1.68*sin(a),-h*.5-5.73),
                    (.32,.526,11.52-h),'FFCA62',STACK,rot=(0,0,a),emit=10.)
    elif SID!='S1':
        for i,(x,y) in enumerate(F1_XY):
            low=box('JETS','hot',(x,y,-7.2),(3.48,3.48,8.89),'FFCF6F',STACK,bevel=1.60,emit=9.)
            cuff=box('JETS','film',(x,y,-1.395),(3.5,3.5,2.81),'3C1A0B',STACK,bevel=.91,emit=.52)
            for z,h,obj in ((-2.79,8.89,low),(0.,2.81,cuff)):
                for t,hidden in ((GLOW[i]-.02,True),(GLOW[i],False)):
                    obj.hide_render=hidden
                    obj.keyframe_insert('hide_render',frame=frame_at(t))
                for t,w in ((GLOW[i],.0001),(GLOW[i]+.14,.16),(GLOW[i]+.39,.52),(-3.55,.64),(-2.82,1.)):
                    pose(obj,frame_at(t),(x,y,z-h*w/2),(w**.46,w**.46,w))
    if SID in ('S3','S4'):
        for j in range(8):
            a=(j+.18)*pi/4
            d=Vector((cos(a),sin(a),0.))
            offset=rng.uniform(-.044,.052)
            for soot in (True,False):
                w=rng.uniform(9.75,12.06) if soot else rng.uniform(7.1,10.5)
                ob=box('BURST','crown' if soot else 'coal',d,(w,w*.95,w*.96),
                       '211A19' if soot else 'FF4705',rot=(.1,-.24,a),bevel=w*.419,emit=0 if soot else 1.33)
                for t,r,z,u in ((-3.6,5.4,1.55,.001),(-3.44,6.5,3.,.35),(-3.30,7.,5.05,.61),
                      (-3.05,9.1,9.68,1.),(-2.76,9.3,10.5,.94),(-2.58,8.,7.75,.82),
                      (-2.41,5.15,1.44,.38),(-2.295,4.,-.5,.0001)):
                    p=d*(r+((1.74+sin(a*3)) if not soot else 0))+Vector((0,0,z-((1.5+cos(a*3)) if not soot else 0)+1.1*sin(a*2)))
                    pose(ob,frame_at(t+offset+(0 if soot else .041)),p,u)
        for d,rid,y,hx in ((-1,'SOUTH',MOUTHS[0],'E5D8BC'),(1,'NORTH',MOUTHS[1],'C99272')):
            delay=.4 if d==1 else 0.
            for j in range(8):
                w=rng.uniform(.81,1.)
                x=rng.uniform(-20.,19.)
                ob=box(rid,'overturn',(0,y,-17),(58.,72.,69.),hx,
                       rot=(d*.32,rng.uniform(-.4,.4),rng.uniform(-.31,.31)),bevel=27.)
                foot=box(rid,'soot',(0,y,-17),(61.,82.,46.),'40322C',
                       rot=(d*.13,.04,0),bevel=19.)
                for t,l,h in ((-3.18,0,0),(-2.8,19,8),(-2.40,55.,22),(-2.,81,40),(-1.6,104,67),(-.40,167,120),(.3,201,135)):
                    z=h*w*(1 if d<0 else .74)
                    k=j/7.
                    size=.004+.0124*z
                    f=frame_at(t+delay+.01*j)
                    yy=y+d*l*(.10+.705*k)
                    pose(foot,f,(x*size,yy,-18+z*.061),(size,size,size*(.41+.48*k)))
                    pose(ob,f,(x*size,yy,-17+z*(.135+.438*sin(k*pi*.86))),
                          (size,size*1.06,size*(.47+.63*sin(k*pi*.84))))
    if SID in ('S3','S4','S5','S6'):
        for j in range(138):
            a=rng.random()*2*pi if SID not in ('S5','S6') else rng.uniform(-1.,1.25)
            r=rng.uniform(5.17,7.)
            x,y=r*cos(a),r*sin(a)
            start=max(-3.55,T0-.75)
            t=rng.uniform(start,T(N))
            z=26. if SID in ('S3','S4') else 10. if SID=='S6' else 2.
            if SID in ('S5','S6'): t-=.18
            w=rng.uniform(.028,.18)
            ob=box('LIFE','chip',(x,y,z),(w,w*.56,w*.07),'E5E7E3',rot=(a,1,j*.86))
            for dt,m in ((-.012,.001),(0,1),(.62,1),(.635,.001)):
                pose(ob,frame_at(t+dt),(x,y+dt*.74,z-23*dt-4.9*dt*dt),m)
                ob.rotation_euler.x=a+dt*21
                ob.keyframe_insert('rotation_euler',frame=frame_at(t+dt))
    # Check the two close shutter crossings separately from the broad shower.
    # XYZ is a point on a falling trajectory at that local frame.
    for f,x,y,z,w in ICE_CROSSES.get(SID,()):
        plate=box('LIFE','sheet',(x,y,z),(w,w*.65,.013),
                  '151619' if SID=='S5' else 'E3E5DE')
        for dt in (-.46,-.24,-.09,0.,.11,.3):
            at=f+dt*RATE
            pose(plate,at,(x+dt*.31,y+dt*1.08,z-dt*(20+w*23)-4.905*dt*dt))
            plate.rotation_euler=(.97+dt*12.,.6+dt*3.,.27+dt*5.)
            plate.keyframe_insert('rotation_euler',frame=at)

ICE_CROSSES = {'S5':((35,4.51,1.03,-2.21,.21),(58,4.68,1.10,-2.16,.17)),
               'S6':((82,5.67,-1.36,6.16,.19),(88,6.18,-1.19,6.27,.235))}
