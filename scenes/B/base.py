"""B • The trade wind.  World ENU, floating origin under the main truck pivots.
FIELD coordinates (t,s,z): t starboard, s metres from 03.
TRACK coordinates (t,d,z): d forward of the mains.
b = frame in B (1..280), f = frame in a shot. No change of frame rate.
"""
import math
from math import radians as rad, sin, cos, pi
import bpy
from mathutils import Vector, Euler
import shared

FPS = 24
LENGTHS = {'S1':70,'S2':70,'S3':70,'S4':70}
FIRST = {'S1':1,'S2':71,'S3':141,'S4':211}
FILM_START = 448
BEATS = tuple(1+round(FPS*round(60*n/103,3))-(FILM_START-1) for n in range(32,52))
def beat_frame(sid,f):
    return FIRST[sid]+f-1

# Bearings are true. Station elevation over the Atlantic.
HEADING, SUN_AZ, SUN_EL, SUN_SCALE = 21.,86.5,50.,2**(-.7)
WIND_FROM, WIND_TO, WIND_SPEED, GUST = 30.,210.,10.2,15.4
TEMP_C, ALTITUDE, SEA_Z = 28.,25.,-25.
YAW = -rad(HEADING)
JET_YAW = YAW-pi/2
RUNWAY_L, RUNWAY_W, EDGE, GRADE = 3100.,45.,22.5,0.
BARS_T = tuple(s*(2.55+3.4*k) for s in (-1,1) for k in range(6))
BAR_W, BAR_L, BAR_S, NUMBER_S = 1.8,30.,6.,56.
LINE_W, DASH_LEN, DASH_STEP, DASH_S = .45,30.,60.,100.
LINE_T = 20.9
DASHES = tuple(DASH_S+i*DASH_STEP for i in range(49))
# Station at centre and bars per side. Repeat mirrored at 21.
TOUCHDOWN = ((150,3),(300,3),(450,2),(600,2),(750,1),(900,1))
SHOULDER_Z, TAXI_Z, PAD_Z, INLAND_Z = -.021,-.012,-.014,-.035
LAMP_T, LAMP_H = 23.55,.39
LAMP_S = tuple(range(20,3100,60))
END_LAMPS = tuple((t,s) for s in (0.,3100.) for t in (-20.,-12.,-4.,4.,12.,20.))
# Field survey reconstructed from facts_gando_03_airfield and Lesurf's runway views.
# All civil structures below in (t,s,width along t,length along s,height).
INLAND, APRON_EDGE, LITTORAL = -465.,-110.,165.
FIELD_START, FIELD_END = -280.,3260.
TAXI_T, TAXI_W = -154.,24.
SPURS = (965.,1285.,2015.,2345.)  # pad connections, station at centre
LINKS = ((40.,40.),(1000.,895.),(1930.,2050.),(2730.,2840.),(3054.,3054.))
LINK_W = 24.
PADS = ((-266.,1140.,182.,490.),(-289.,2180.,225.,590.))
TERMINAL = ((-366,1137,36,66,9),(-361,1072,28,64,6.5),(-367,1210,35,80,7),
            (-379,1270,17,40,5),(-356,1333,36,43,8),(-424,1075,36,93,6))
TOWER = (-388.,1165.,9.,10.,20.)
SHEDS = ((-377,1755,47,81,11),(-395,1835,33,42,8),(-430,2042,50,73,10),
         (-431,2120,46,66,12),(-423,2247,30,78,7),(-331,2540,32,41,7),
         (-280,2607,24,32,5),(-230,233,29,60,6))
HANGARS = ((337,2197,50,52,13),(374,2255,41,54,10),(354,2313,35,48,8),
           (300,2391,21,36,5),(332,2460,25,64,6))
EAST_PAD = (314.,2311.,164.,362.)
PARKED = ((-259,2090),(-247,2158),(-302,2302),(273,2228))  # last on EAST_PAD
CAB = (*TOWER[:2],12.,14.,3.5)
MASTS = tuple((-375.,2090.+k*52.,17.5) for k in range(5))
# The coastline changes direction at the basalt shoulder. Heights taper down to water.
SHORE = ((-280,550),(740,375),(1250,320),(1450,300),(1760,461),(2080,502),
         (2490,572),(3020,395),(3260,165))
# (t,s,mouth z). First on sightline of S2 in the first half, second across S4.
SOCKS = ((79.,1368.,8.25),(-72.,1996.,5.4))
SOCK_LENGTH, SOCK_D = 3.65,.88
VASIS = ((-48.,269.),(-48.,568.),(48.,2532.),(48.,2831.))
# Clusters of workers' housing in the bare folds. Blocks distributed from these anchors.
HAMLETS = ((-615,1495,5),(-725,1690,8),(-835,2140,4),(-595,2495,7),(-918,3075,6))
RIDGES = ((-980,40),(-1720,86),(-3370,135),(-6400,281))

# Shared moving anchors. The whole shared prototype is permanent in BASE_AIR.
PREFIX = 'BASE_001'
JET = PREFIX+'.F-WTSS'
FIELD = 'BASE_FIELD'
SPAN, LENGTH, HEIGHT, BODY_D = shared.SPAN, shared.LENGTH, shared.HEIGHT, shared.DIAMETER
MAIN_X, TRACK, NOSE_X = shared.MAIN_X,shared.MAIN_TRACK,shared.NOSE_X
RADIUS, PITCH, SPACING = shared.MAIN_RADIUS,shared.MAIN_PITCH,shared.MAIN_SPACING
STROKE = shared.OLEO_TRAVEL
TRUCK_Z, MAIN_DROP = .86,4.29
WING_HINGE = shared._WING_HINGE

def fin_point(x,z,sign=-1,offset=0.):
    """Aircraft-local surface of shared._fin. Port first, offset outboard."""
    a,c,t=shared._hermite(shared._FIN,z)
    u=(x-a)/(c-a)
    skin=t*(.051+1.16*math.sqrt(max(0.,4*u*(1-u)))*(1.24-.70*u))
    return (x,sign*(skin+offset),z)

FIN_REG = fin_point(50.015,2.114,-1,.0035)
FIN_BANDS = tuple(2.598+.057*i for i in (0,3,10,34,41,44))
LIP_X, LIP_R, FLOW_X = 47.623,.634,45.786
PETALS, HEAD_R, HEAD_PCD, HEAD_X = 20,.0061,1.246,47.624
PIPES = tuple((LIP_X,y,-1.494-.032*(abs(y)-4.90)) for y in (-6.3,-4.9,4.9,6.3))
HERO = PIPES[-1]
CATCH = (FLOW_X,6.664,-1.445)  # hot sector at the in-cut, top-left normalized (.62,.44)
GAS_X = 49.15  # RIM's internal heat / LIFE's open air boundary, along jet
ROTATE, RELEASE, LIFT_S = 113.,197.,1680.
KNOT = 1852./3600
HEADWIND = WIND_SPEED*cos(rad(WIND_FROM-HEADING))
ACCEL = (190-170)*KNOT*FPS/(RELEASE-ROTATE)
V_RELEASE = 190*KNOT-HEADWIND

def field():
    return bpy.data.objects[FIELD]

def jet(suffix='F-WTSS'):
    return bpy.data.objects[PREFIX+'.'+suffix]

def world(t,d,z):
    """Track to world. Keep camera and subject coordinates in world."""
    return Vector((t*cos(YAW)-d*sin(YAW),t*sin(YAW)+d*cos(YAW),z))

def speed(b):
    return V_RELEASE + ACCEL*(b-RELEASE)/FPS

def station(b):
    dt = (b-RELEASE)/FPS
    return LIFT_S+(V_RELEASE+.5*ACCEL*dt)*dt

def release_view(t,s):
    """Port-side field seen under the starboard wheels at S3 f63–70."""
    return t < -EDGE and 1693+.57*(8-t) < s < 1735+1.37*(8-t)

def ground_point(b,t,s,z=0):
    return world(t,s-station(b),z)

def smooth(a,c,b):
    v=max(0.,min(1.,(b-a)/(c-a)))
    return v*v*(3.-2.*v)

def pitch(b):
    """Radians. Ease onto a near-linear pull, limit until the tail is free."""
    u=max(0.,min(1.,(b-ROTATE)/(RELEASE-ROTATE)))
    return rad(10.05*(2.18*u*u-1.18*u**3)+
               3.65*(1-math.exp(-max(0.,b-RELEASE)/37.)))

def clearance(b):
    # z gained after lift. Accelerate smoothly into a sustained climb.
    dt=max(0.,(b-RELEASE)/FPS)
    return 1.65*dt*dt-.066*dt**3

def extension(b):
    return STROKE*(.20*smooth(131,184,b)+.80*smooth(169,RELEASE,b))

def nose_extension(b):
    p=pitch(b)
    return min(STROKE,extension(b)+shared.WHEELBASE*math.tan(p)+
               (TRUCK_Z-shared.NOSE_RADIUS)*(1/cos(p)-1))

def attitude(b):
    p=pitch(b)
    r=Euler((0.,p,JET_YAW),'XYZ')
    root=Vector((0,0,TRUCK_Z+clearance(b)))-r.to_matrix() @ Vector((MAIN_X,0,-MAIN_DROP-extension(b)))
    return root,r

def aircraft_point(b,x,y,z):
    pos,r=attitude(b)
    return pos+r.to_matrix() @ Vector((x,y,z))

def _nose_free():
    a,c=ROTATE,RELEASE
    for i in range(24):
        b=.5*(a+c)
        if nose_extension(b)<STROKE: a=b
        else: c=b
    return c

NOSE_FREE=_nose_free()

def wake_point(b,sign,d):
    """Guide for LIFE. World point d metres back from a pair of pipes.
    Use -1 port, +1 starboard. Sample the aircraft's earlier height so that
    smoke lingers over the strip while the jet climbs away. Staged drift.
    """
    def start(t):
        return aircraft_point(t,GAS_X,sign*5.6,.5*(HERO[2]+PIPES[2][2]))
    lag=d/(speed(b)+HEADWIND)
    q=start(b)
    cross=-WIND_SPEED*sin(rad(WIND_FROM-HEADING))*lag+sign*.014*d
    old=start(b-FPS*lag)
    height=old.z-.38*(1-math.exp(-d/12))+.009*d
    # Shear between the two streams as the ground falls away.
    height-=sign*.94*(1.-math.exp(-d/10))*smooth(205,247,b)
    height=max(.85,height)
    return q+world(cross,-d,height-q.z)

def roll_distance(b,nose=False):
    # Freewheeling after contact, slight loss from drag. No gear retraction in B.
    last=NOSE_FREE if nose else RELEASE
    if b<=last:
        return station(b)-station(1)
    t=(b-last)/FPS
    return station(last)-station(1)+speed(last)*(t-.012*t*t)

def master(datablock, linear=False):
    """Tag AFTER inserting keys on the B timeline (1..280) during build().
    E.g. base.master(obj), base.master(mat.node_tree), base.master(key_data).
    setup_shot slides tagged keys into local time, including repeated switches.
    For an unphased loop just key local 1..216 and skip this function.
    """
    a=datablock.animation_data.action
    a['B_timeline']=0
    if linear:
        for curve in a.fcurves:
            for k in curve.keyframe_points:
                k.interpolation='LINEAR'
            curve.extrapolation='LINEAR'
    return datablock

def _slide(offset):
    for a in bpy.data.actions:
        if 'B_timeline' not in a:
            continue
        diff=a['B_timeline']-offset
        if not diff:
            continue
        for curve in a.fcurves:
            for k in curve.keyframe_points:
                k.co_ui.x+=diff
            curve.update()
        a['B_timeline']=offset

def _collection(name):
    c=bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c

def _object(c,name,data=None,parent=None):
    ob=bpy.data.objects.new(name,data)
    c.objects.link(ob)
    ob.parent=parent
    return ob

def _motion():
    static=_collection('BASE_TRACK')
    land=_object(static,FIELD)
    land.rotation_euler.z=YAW
    air=_collection('BASE_AIR')
    plane=shared.concorde(prefix=PREFIX,state='takeoff')
    for ob in list(bpy.data.objects):
        if ob.name.startswith(PREFIX+'.'):
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            air.objects.link(ob)
    # Reserve these slot names for lighting and the builders.
    for m in list(bpy.data.materials):
        if not m.name.startswith(PREFIX+'.'):
            continue
        if 'Reheat' in m.name:
            master(m.node_tree)
            m.name='BASE_EMIT_'+m.name
        elif m.name.endswith('.hot'):
            m.name='BASE_EMIT_'+m.name
    wheels=[o for o in air.objects if 'rolling_radius_m' in o]
    moving=[land,plane]+wheels
    legs=[jet('Oleo.'+q) for q in 'NPS']
    trucks=[jet('Truck.'+q) for q in 'PS']
    ctrls=[(jet(s+'.Elevon'+str(i)),i) for s in ('Port','Starboard') for i in (1,2,3)]
    moving+=legs+trucks+[o for o,_ in ctrls]
    for b in range(-2,284):
        land.location=world(0,-station(b),0)
        land.keyframe_insert('location',frame=b)
        plane.location,plane.rotation_euler=attitude(b)
        plane.keyframe_insert('location',frame=b)
        plane.keyframe_insert('rotation_euler',index=1,frame=b)
        for i,leg in enumerate(legs):
            leg.location.z=-3.82-nose_extension(b) if i==0 else -3.35-extension(b)
            leg.keyframe_insert('location',index=2,frame=b)
        for ob in trucks:
            ob.rotation_euler.y=-pitch(b)+rad(4.8*smooth(202,240,b))
            ob.keyframe_insert('rotation_euler',index=1,frame=b)
        for ob in wheels:
            ob.rotation_euler.y=-roll_distance(b,'.Wheel.N.' in ob.name)/ob['rolling_radius_m']
            ob.keyframe_insert('rotation_euler',index=1,frame=b)
        for ob,i in ctrls:
            cmd=.6+7.3*smooth(95,126,b)-3.3*smooth(167,215,b)+.57*smooth(224,262,b)
            ob.rotation_euler.y=-rad(cmd*(1.05-.055*i))
            ob.keyframe_insert('rotation_euler',index=1,frame=b)
    for ob in moving:
        master(ob,linear=True)

# Cameras are unparented, keyed in world. Return (location, aim, focal length,
# focus distance, f-stop) at any local f. S2 and S4 are stationary in the field.
LENSES={'S1':43.,'S2':275.,'S3':50.,'S4':123.}
SHUTTERS={'S1':.5,'S2':.29,'S3':.17,'S4':.5}
FIN_POST=(-208.,1155.,11.7)
CLIMB_POST=(260.,1828.,4.8)
def camera_pose(sid,f):
    u=(f-1.)/(LENGTHS[sid]-1)
    b=beat_frame(sid,f)
    lens=LENSES[sid]
    if sid=='S1':
        def at(x,y,z): return aircraft_point(b,x,y,z)
        eye=at(49.67+1.53*u,6.84-.92*u,-1.33-.28*u)
        aim=at(LIP_X,6.54-.93*u,-1.45-.08*u)
        focus=(eye-aim).length+1.88*(1-smooth(12,49,f))+.019
        stop=7.1
    elif sid=='S2':
        eye=ground_point(b,*FIN_POST)
        aim=aircraft_point(b,45.5-18.6*smooth(18.,72.,f),0,1.07-.86*u)
        focus=(eye-aircraft_point(b,*FIN_REG)).length
        stop=5.6
    elif sid=='S3':
        eye=world(8.98-1.13*u,-3.70+.12*u,.93-.69*u)
        aim=world(3.84,.06-.11*u,.696+.46*clearance(b))
        focus=(eye-world(4.16,-.48,.62+clearance(b))).length
        stop=6.3
    else:
        eye=ground_point(b,*CLIMB_POST)
        aim=world(0.,8.4+1.1*u-14.5*smooth(26,90,f),5.88+clearance(b)*.875-.65*u-2.65*smooth(31,87,f))
        focus=(eye-world(0,4,5.+clearance(b))).length
        stop=6.3
    return eye,aim,lens,focus,stop

def _cameras():
    c=_collection('BASE_CAMERAS')
    for sid,n in LENGTHS.items():
        name='CAM_'+sid
        lens=bpy.data.cameras.new(name)
        ob=_object(c,name,lens)
        lens.sensor_fit='HORIZONTAL'
        lens.sensor_width=36.
        lens.clip_start=.025 if sid=='S1' else .1
        lens.clip_end=65000.
        lens.dof.use_dof=True
        lens.dof.aperture_blades=8
        for f in range(0,n+2):
            eye,aim,lens.lens,lens.dof.focus_distance,lens.dof.aperture_fstop=camera_pose(sid,f)
            ob.location=eye
            ob.rotation_euler=(aim-eye).to_track_quat('-Z','Y').to_euler('XYZ',ob.rotation_euler)
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_euler',frame=f)
            lens.dof.keyframe_insert('focus_distance',frame=f)
        for obj in (ob,lens):
            for fc in obj.animation_data.action.fcurves:
                for k in fc.keyframe_points: k.interpolation='LINEAR'

def setup_shot(shot_id):
    sc=bpy.context.scene
    sid=shot_id.upper()
    _slide(FIRST[sid]-1)
    sc['B_first']=FIRST[sid]
    sc['shot_id']=sid
    sc.camera=bpy.data.objects['CAM_'+sid]
    sc.frame_start,sc.frame_end=1,LENGTHS[sid]
    sc.render.motion_blur_shutter=SHUTTERS[sid]
    sc.frame_set(1)

# Blockout. The actual moving shared exterior stays present under each detail layer.
REGIONS=('RIM','DELTA','GEAR','STRIP','SIGNS','VERGE','APRON','RIDGE','COAST','LIFE')
_CORNERS=[(i*.5,j*.5,k*.5) for k in (-1,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
_FACES=[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]

def _proxies():
    cols={i:_collection('PROXY_'+i) for i in REGIONS}
    g=field()
    j=jet()
    def mat(name,colour,rough=.75,metal=0,emission=0):
        m=bpy.data.materials.new(('BLOCK_EMIT_' if emission else 'BLOCK_')+name)
        m.use_nodes=True
        p=m.node_tree.nodes.get('Principled BSDF')
        m.diffuse_color=shared._linear(colour)
        p.inputs['Base Color'].default_value=m.diffuse_color
        p.inputs['Roughness'].default_value=rough
        p.inputs['Metallic'].default_value=metal
        if emission:
            p.inputs['Emission Color'].default_value=m.diffuse_color
            p.inputs['Emission Strength'].default_value=emission
        return m
    asphalt=mat('macadam','#595657')
    stripe=mat('stripe','#CCC7B9')
    bluff=mat('sand','#BB926B')
    khaki=mat('buff','#A3815E')
    cement=mat('cement','#B4A894')
    sage=mat('brush','#795E40')
    cream=mat('chalk','#D9C9A9')
    sea=mat('Atlantic','#859FC4',.74,0,.155)
    steel=mat('steel','#999AA0',.32,.73)
    dark=mat('rubber','#383236')
    rust=mat('sock','#DF521C')
    bulb=mat('lamp','#FFF1CA',.4,0,1.9)
    glass=mat('inset','#536068')
    def shape(reg,label,v,faces,m,parent=g):
        name='P_'+reg+'_'+label
        me=bpy.data.meshes.new(name)
        me.from_pydata(v,[],faces)
        me.update()
        me.materials.append(m)
        return _object(cols[reg],name,me,parent)
    def box(reg,label,pos,size,m,parent=g):
        v=[(x*size[0],y*size[1],z*size[2]) for x,y,z in _CORNERS]
        ob=shape(reg,label,v,_FACES,m,parent)
        ob.location=pos
        return ob
    def slab(reg,a,c,start,end,top,m):
        return box(reg,'grade',((a+c)/2,(start+end)/2,top-.16),(c-a,end-start,.32),m)
    # Optical sizes of the fine layers. Avoid occluding the existing shared surfaces.
    for s in (-1,1):
        for x,z in ((51.96,1.77),(51.96,2.43),(52.2,5.86)):
            box('DELTA','service',fin_point(x,z,s,.002),(.063,.012,.053),steel,j)
        box('GEAR','line',(.20,s*.055,-1.86),(.035,.029,2.01),dark,jet('Gear.'+('S' if s>0 else 'P')))
    for i in range(20):
        a=i*pi/10
        ob=box('RIM','tab',(LIP_X+.001,HERO[1]+.621*cos(a),HERO[2]+.621*sin(a)),
               (.002,.010,.021),steel,j)
        ob.rotation_euler.x=a
    slab('STRIP',-EDGE,EDGE,0,RUNWAY_L,GRADE,asphalt)
    for t in (-LINE_T,LINE_T):
        slab('STRIP',t-.24,t+.24,6,3094,.0008,stripe)
    for s in DASHES:
        slab('STRIP',-.5*LINE_W,.5*LINE_W,s,s+DASH_LEN,.0008,stripe)
    for t in BARS_T:
        for s in (BAR_S,RUNWAY_L-BAR_S-BAR_L):
            slab('STRIP',t-.5*BAR_W,t+.5*BAR_W,s,s+BAR_L,.0008,stripe)
    for d,count in TOUCHDOWN:
        for s in (d,RUNWAY_L-d):
            for sign in (-1,1):
                for i in range(count):
                    t=sign*(7.3+2.8*i)
                    slab('STRIP',t-.9,t+.9,s-11,s+11,.0008,stripe)
    # Block the numeral paint on the same anchors at both ends.
    for far,number in enumerate(('03','21')):
        for i,digit in enumerate(number):
            for k in {'0':'ABCDEF','3':'ABCDG','2':'ABDEG','1':'BC'}[digit]:
                ox,oy,w,h={'A':(0,6,6,1.2),'B':(2.4,3,1.2,4.8),'C':(2.4,-3,1.2,4.8),
                           'D':(0,-6,6,1.2),'E':(-2.4,-3,1.2,4.8),'F':(-2.4,3,1.2,4.8),
                           'G':(0,0,6,1.2)}[k]
                t=ox+4.35*(2*i-1)
                s=NUMBER_S+oy
                if far: t,s=-t,RUNWAY_L-s
                slab('STRIP',t-w/2,t+w/2,s-h/2,s+h/2,.0008,stripe)
    # Vary the lanes and repairs so ground travel reads at wheel level.
    t=asphalt.node_tree
    n=t.nodes.new
    tc=n('ShaderNodeTexCoord')
    vec=n('ShaderNodeVectorMath')
    vec.operation='MULTIPLY'
    vec.inputs[1].default_value=(.60,.073,1.)
    t.links.new(tc.outputs['Object'],vec.inputs[0])
    noise=n('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=1.3
    noise.inputs['Detail'].default_value=3.
    t.links.new(vec.outputs[0],noise.inputs[0])
    ramp=n('ShaderNodeValToRGB')
    a,c=ramp.color_ramp.elements
    a.position=.28
    c.position=.72
    a.color=shared._linear('#47454A')
    c.color=shared._linear('#72706B')
    t.links.new(noise.outputs[0],ramp.inputs[0])
    t.links.new(ramp.outputs[0],t.nodes['Principled BSDF'].inputs[0])
    for t in (-LAMP_T,LAMP_T):
        for s in LAMP_S:
            box('SIGNS','foot',(t,s,.145),(.11,.11,.35),khaki)
            box('SIGNS','eye',(t,s,LAMP_H),(.18,.18,.14),bulb)
    for t,s in END_LAMPS:
        box('SIGNS','end',(t,s,.014),(.23,.22,.033),glass)
    for t,s,h in SOCKS:
        box('SIGNS','pole',(t,s,h/2),(.12,.12,h),cream)
        # Project the striped sleeve at its real size along the trade wind.
        v=[]
        for k in range(6):
            r=.5*SOCK_D-.052*k
            v.extend((r*cos(i*pi/8),-.2*k*SOCK_LENGTH,r*sin(i*pi/8)-.067*k)
                     for i in range(16))
        fs=[(i,i//16*16+(i+1)%16,i//16*16+(i+1)%16+16,i+16) for i in range(80)]
        ob=shape('SIGNS','cloth',v,fs,rust)
        ob.location=(t,s,h)
        ob.data.materials.append(cream)
        for i,p in enumerate(ob.data.polygons):
            p.material_index=(i//16)%2
            p.use_smooth=True
        for f in range(-2,285,2):
            ob.rotation_euler=(rad(2*sin(.32*f+t)),0.,rad(HEADING-WIND_FROM+4.5*cos(.17*f+s)))
            ob.keyframe_insert('rotation_euler',frame=f)
        master(ob)
    for t,s in VASIS:
        for i in (-2,0,2):
            box('SIGNS','approach',(t+i,s,.34),(1.5,.52,.68),stripe)
    slab('VERGE',APRON_EDGE,-EDGE,FIELD_START,FIELD_END,SHOULDER_Z,bluff)
    slab('VERGE',EDGE,LITTORAL,FIELD_START,FIELD_END,SHOULDER_Z,bluff)
    for s,e in ((FIELD_START,0),(RUNWAY_L,FIELD_END)):
        slab('VERGE',-EDGE,EDGE,s,e,SHOULDER_Z,bluff)
    for t,s in LINKS:
        ob=box('APRON','exit',(TAXI_T/2-11.25,(t+s)/2,-.096),(math.hypot(TAXI_T+22.5,s-t),24,.18),cement)
        ob.rotation_euler.z=math.atan2(s-t,TAXI_T+22.5)
    slab('APRON',INLAND,APRON_EDGE,FIELD_START,FIELD_END,INLAND_Z,khaki)
    slab('APRON',TAXI_T-12,TAXI_T+12,0,3100,TAXI_Z,cement)
    for t,s,w,l in PADS:
        slab('APRON',t-w/2,t+w/2,s-l/2,s+l/2,PAD_Z,cement)
    for s in SPURS:
        slab('APRON',-185,TAXI_T-11.98,s-LINK_W/2,s+LINK_W/2,-.011,cement)
    t,s,w,l=EAST_PAD
    slab('COAST',t-w/2,t+w/2,s-l/2,s+l/2,PAD_Z,cement)
    for r,blocks in (('APRON',TERMINAL+(TOWER,)+SHEDS),('COAST',HANGARS)):
        for t,s,w,l,h in blocks:
            box(r,'mass',(t,s,h/2-.1),(w,l,h+.2),cream)
            if not release_view(t,s):
                z,dh=(.24,.33) if (t,s)==SHEDS[0][:2] else (.47,.48)
                box(r,'open',(t+w*.501*(1 if r=='APRON' else -1),s,h*z),(.2,l*.62,h*dh),glass)
    box('APRON','cab',(*CAB[:2],TOWER[-1]+.5*CAB[-1]),CAB[2:],glass)
    box('APRON','cap',(*TOWER[:2],23.7),(13,15,.4),cream)
    slab('RIDGE',-7800,INLAND,-5000,7800,-.06,khaki)
    slab('RIDGE',INLAND,LITTORAL,-5000,FIELD_START,-.06,khaki)
    slab('RIDGE',INLAND,LITTORAL,FIELD_END,3390,-.06,bluff)
    # Period transports and pole scale on either side of the run.
    for t,s in PARKED:
        region='APRON' if t<0 else 'COAST'
        box(region,'twin.prop',(t,s,2.4),(19.6,2.4,2.4),cement)
        box(region,'span',(t+1,s,1.9),(3.7,28.5,.46),stripe)
        box(region,'tail',(t-8,s,4.3),(3.45,.46,4.16),stripe)
    for t,s,h in MASTS:
        box('APRON','mast',(t,s,h/2),(.34,.34,h),glass)
    for t,s,count in HAMLETS:
        for i in range(count):
            box('RIDGE','house',(t-13*sin(i*2),s+i*27,4),(13.,18.,8+i%3),cream)
    for k,(t,h) in enumerate(RIDGES):
        hill=mat('stone%d'%k,('#9D8E80','#A3968E','#AD9F93','#B9B2AB')[k],.9,0,.055*k)
        v=[]
        for i in range(181):
            s=-7200+100*i
            top=h*(.74+.19*cos(s*.0026+1.2*k)+.075*sin(s*.006-3*k)+.04*cos(i*7))
            # Clear the last view of the gear against sky.
            az=(s-CLIMB_POST[1])/(CLIMB_POST[0]-t)
            top*=1.-.22*smooth(.24,.55,az)
            v.extend([(t+(abs(t)-465)*.72,s,-1),(t,s,top),(t-390,s,-1)])
        shape('RIDGE','hills',v,[(i,i+3,i+4,i+1) for i in range(len(v)-3) if i%3!=2],hill)
    v=[]
    for s,t in SHORE:
        v.extend([(LITTORAL,s,-.05),(t-100 if t>265 else t,s,-.05),(t,s,SEA_Z-1)])
    shape('COAST','headland',v,[(i,i+1,i+4,i+3) for i in range(len(v)-3) if i%3!=2],bluff)
    # A rough ocean arc. The coast package supplies the final sea and haze.
    v=[]
    for k in range(61):
        s=1000*(k-30)
        for i in range(61):
            t=1000*(i-30)
            v.append((t,s,SEA_Z-(t*t+s*s)/(2*shared.EARTH_RADIUS)))
    shape('COAST','swell',v,[(i,i+1,i+62,i+61) for i in range(60*61) if i%61!=60],sea,None)
    # Wind-row silhouettes, inset below horizon.
    import random
    rng=random.Random(376)
    for side in (-1,1):
        for i in range(125):
            s=rng.uniform(1050,2500)
            t=side*rng.uniform(30,105)
            if any(min(a,b)-25<s<max(a,b)+25 for a,b in LINKS) and t<0: continue
            h=rng.uniform(.2,.68)
            if release_view(t,s): h*=.105
            box('VERGE','tuft',(t,s,h*.33),(rng.uniform(.33,1.72),rng.uniform(.6,1.8),h),sage)
    _air_blocks(shape)
    _heat_blocks(shape)

def _heat_blocks(shape):
    """Lightweight optical placeholders while RIM and LIFE are absent."""
    for index,(x,y,z) in enumerate(PIPES):
        # Mildly refractive air immediately aft of a working nozzle. Keep
        # animated material local to the volume of the jet, never on the lens.
        close=index>=2
        m=bpy.data.materials.new('BLOCK_air%02d'%index)
        m.use_nodes=True
        nt=m.node_tree
        n=nt.nodes.new
        link=nt.links.new
        co=n('ShaderNodeTexCoord')
        noise=n('ShaderNodeTexNoise')
        noise.noise_dimensions='4D'
        noise.inputs['Scale'].default_value=18.
        noise.inputs['Detail'].default_value=1.5
        noise.inputs['Roughness'].default_value=.49
        link(co.outputs['Object'],noise.inputs[0])
        for f in (0,281):
            noise.inputs['W'].default_value=1.457*index+f*.23
            noise.inputs['W'].keyframe_insert('default_value',frame=f)
        master(nt,True)
        bend=n('ShaderNodeBump')
        bend.inputs['Strength'].default_value=.52
        bend.inputs['Distance'].default_value=.053
        link(noise.outputs[0],bend.inputs['Height'])
        length=n('ShaderNodeVectorMath')
        length.operation='LENGTH'
        link(co.outputs['Object'],length.inputs[0])
        strength=n('ShaderNodeMapRange')
        link(length.outputs['Value'],strength.inputs[0])
        strength.inputs[1].default_value=.38
        strength.inputs[2].default_value=.60
        strength.inputs[3].default_value=1.016
        strength.inputs[4].default_value=1.
        gas=n('ShaderNodeBsdfRefraction')
        gas.inputs['Color'].default_value=(1,1,1,1)
        gas.inputs['Roughness'].default_value=0
        link(bend.outputs['Normal'],gas.inputs['Normal'])
        link(strength.outputs[0],gas.inputs['IOR'])
        falloff=n('ShaderNodeMapRange')
        link(length.outputs['Value'],falloff.inputs[0])
        falloff.inputs[1].default_value=.475
        falloff.inputs[2].default_value=.60
        falloff.inputs[3].default_value=1.
        falloff.inputs[4].default_value=0.
        fade=n('ShaderNodeMixShader')
        link(falloff.outputs[0],fade.inputs[0])
        link(n('ShaderNodeBsdfTransparent').outputs[0],fade.inputs[1])
        link(gas.outputs[0],fade.inputs[2])
        link(fade.outputs[0],nt.nodes.get('Material Output').inputs['Surface'])
        verts=[(0,.695*cos(i*pi/32),.695*sin(i*pi/32)) for i in range(64)]
        ob=shape('RIM' if close else 'LIFE','hot.air',verts,[tuple(range(64))],m,jet())
        ob.location=x+.45,y,z
        ob.visible_shadow=ob.visible_diffuse=ob.visible_glossy=False


def _air_blocks(shape):
    """Tapered bounds for LIFE. Air should read even in a layout preview."""
    def mist(name,color,amount,white):
        m=bpy.data.materials.new(('BLOCK_EMIT_' if white else 'BLOCK_')+name)
        m.use_nodes=True
        nt=m.node_tree
        n=nt.nodes.new
        trans=n('ShaderNodeBsdfTransparent')
        if white:
            d=n('ShaderNodeEmission')
            d.inputs[0].default_value=shared._linear(color)
            d.inputs[1].default_value=1.22
        else:
            d=n('ShaderNodeBsdfDiffuse')
            d.inputs[0].default_value=shared._linear(color)
        mix=n('ShaderNodeMixShader')
        def link(a,b):
            nt.links.new(a,b)
        def mul(a,b):
            q=n('ShaderNodeMath')
            q.operation='MULTIPLY'
            link(a,q.inputs[0])
            link(b,q.inputs[1])
            return q.outputs[0]
        val=n('ShaderNodeValue').outputs[0]
        val.default_value=amount
        tex=n('ShaderNodeTexNoise')
        tex.noise_dimensions='4D'
        tex.inputs['Scale'].default_value=1.5 if white else .68
        tex.inputs['Detail'].default_value=2
        co=n('ShaderNodeTexCoord')
        offset=n('ShaderNodeVectorMath')
        offset.operation='ADD'
        link(co.outputs['Object'],offset.inputs[0])
        link(offset.outputs[0],tex.inputs[0])
        for f in (1,281):
            offset.inputs[1].default_value=((-.28*(f-225),0.,0.) if white else tuple(world(0.,.32*(f-225),0.)))
            offset.inputs[1].keyframe_insert('default_value',frame=f)
            tex.inputs['W'].default_value=f*.093
            tex.inputs['W'].keyframe_insert('default_value',frame=f)
        r=n('ShaderNodeMapRange')
        link(tex.outputs['Fac'],r.inputs[0])
        r.inputs[1].default_value=.32 if white else .15
        r.inputs[2].default_value=.68 if white else .85
        facing=n('ShaderNodeLayerWeight').outputs['Facing']
        invert=n('ShaderNodeMath')
        invert.operation='SUBTRACT'
        invert.inputs[0].default_value=1
        link(facing,invert.inputs[1])
        w=mul(mul(invert.outputs[0],r.outputs[0]),val)
        if white:
            axis=n('ShaderNodeSeparateXYZ')
            link(co.outputs['Object'],axis.inputs[0])
            for x0,x1 in ((35.,42.),(60.,53.)):
                fade=n('ShaderNodeMapRange')
                fade.interpolation_type='SMOOTHSTEP'
                link(axis.outputs[0],fade.inputs[0])
                fade.inputs[1].default_value=x0
                fade.inputs[2].default_value=x1
                w=mul(w,fade.outputs[0])
        link(w,mix.inputs[0])
        link(trans.outputs[0],mix.inputs[1])
        link(d.outputs[0],mix.inputs[2])
        link(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
        m.cycles.emission_sampling='NONE'
        return val,m
    dark,smoke=mist('wake','#3D302C',.54,False)
    val,cloud=mist('fold','#F9FAFF',0.,True)
    for f,a in ((1,0),(172,0),(198,.15),(225,.84),(249,.40),(276,.018),(280,0)):
        val.default_value=a
        val.keyframe_insert('default_value',frame=f)
    for f,a in ((1,.07),(70,.07),(71,.48),(158,.52),(240,.64),(280,.49)):
        dark.default_value=a
        dark.keyframe_insert('default_value',frame=f)
    master(cloud.node_tree,True)
    master(smoke.node_tree,True)
    for sign in (1,-1):
        for white in (True,False):
            faces=[]
            def geometry(b):
                v=[]
                if white:
                    profile=((35,4,.02,.2,.02),(42,3,.81,2.7,.44),(48,2.1,1.36,2,.65),
                             (52,1.88,1.59,1.81,.71),(57,1.65,1.91,1.54,.53),(60,1.97,1.82,.7,.45))
                    for x,y,z,ry,rz in profile:
                        wave=.42*sin(.19*(b-225)-.48*x+.5*sign)
                        for i in range(16):
                            a=i*pi/8
                            v.append((x,sign*y+ry*cos(a)+.55*wave,
                                      z+rz*sin(a)+wave+.17*cos(3*a+.2*x)))
                else:
                    for d in (0,3,7,12,18,25,32,40,50,65,85,110,140,185):
                        p=wake_point(b,sign,d)
                        for i in range(16):
                            a=i*pi/8
                            ry=.89+min(3.,.049*d)
                            rz=min(.36+.017*d,p.z*.76)
                            v.append(tuple(p+world(ry*cos(a),0,rz*sin(a))))
                return v
            verts=geometry(1)
            for i in range(len(verts)-16):
                k=i//16*16+(i+1)%16
                faces.append((i,k,k+16,i+16))
            ob=shape('LIFE','fold' if white else 'trail',verts,faces,cloud if white else smoke,jet() if white else None)
            ob.data.polygons.foreach_set('use_smooth',[True]*len(faces))
            ob.visible_shadow=False
            ob.visible_glossy=ob.visible_diffuse=False
            ob.shape_key_add(name='Before pull')
            step=6 if white else 10
            for f in range(175 if white else 121,291,step):
                key=ob.shape_key_add(name='B%03d'%f,from_mix=False)
                for pt,p in zip(key.data,geometry(f)):
                    pt.co=p
                for t,w in ((f-step,0.),(f,1.),(f+step,0.)):
                    key.value=w
                    key.keyframe_insert('value',frame=t)
            master(ob.data.shape_keys,True)

def _day(sc):
    import sky
    sky.daylight(sc,SUN_EL,SUN_AZ,altitude_m=ALTITUDE,turbidity=2.3,sun_disc=False,sun_scale=SUN_SCALE)
    # Low marine haze, view only. Lighting can replace the world with sky.daylight().
    t=sc.world.node_tree
    n=t.nodes.new
    def link(src,dst):
        t.links.new(src,dst)
    bg=next(q for q in t.nodes if q.type=='BACKGROUND' and q.name.startswith('SKY_'))
    col=bg.inputs[0].links[0].from_socket
    tc=n('ShaderNodeTexCoord')
    z=n('ShaderNodeSeparateXYZ')
    link(tc.outputs['Generated'],z.inputs[0])
    ramp=n('ShaderNodeMapRange')
    ramp.inputs[1].default_value=0.
    ramp.inputs[2].default_value=.36
    ramp.inputs[3].default_value=1.
    ramp.inputs[4].default_value=0.
    link(z.outputs[2],ramp.inputs[0])
    weight=n('ShaderNodeMath')
    weight.operation='MULTIPLY'
    path=n('ShaderNodeLightPath')
    rays=n('ShaderNodeMath')
    rays.operation='MAXIMUM'
    for i,k in enumerate(('Is Camera Ray','Is Transmission Ray')):
        link(path.outputs[k],rays.inputs[i])
    link(rays.outputs[0],weight.inputs[0])
    link(ramp.outputs[0],weight.inputs[1])
    mix=n('ShaderNodeMixRGB')
    link(weight.outputs[0],mix.inputs[0])
    link(col,mix.inputs[1])
    mix.inputs[2].default_value=(19.,21.4,24.5,1.)
    link(mix.outputs[0],bg.inputs[0])

def build_base():
    sc=bpy.context.scene
    r=sc.render
    r.engine='CYCLES'
    r.resolution_x,r.resolution_y,r.resolution_percentage=3840,2160,100
    r.pixel_aspect_x=r.pixel_aspect_y=1.
    r.fps,r.fps_base=FPS,1.
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=6
    sc.cycles.transparent_max_bounces=16
    sc.cycles.transmission_bounces=6
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.022
    sc.cycles.device='GPU'
    r.use_motion_blur=True
    r.compositor_device='CPU'
    sc.unit_settings.system='METRIC'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=.91
    sc.frame_start,sc.frame_end=1,280
    _day(sc)
    _motion()
    _cameras()
    _proxies()
    sc.camera=bpy.data.objects['CAM_S1']
    sc.frame_set(1)
    bpy.context.view_layer.update()
