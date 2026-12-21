"""North Spur 17. Survey in metres. X right across the front, Y into the hut, Z up.
Tuple ranges are inclusive design limits. Front faces look towards -Y.
All placeholder geometry and lights are disposable by package.
"""
from math import pi, sin, cos, radians
import bpy
from mathutils import Vector

FPS=24
FRAMES=(1,120)
RESOLUTION=(3840,2160)
SENSOR=36.0
WIND=(1., .21, -.14)       # travelling toward +X, slightly inland
GUSTS=(26,78,106)          # broad peaks in frames, 78 strongest
SAG=(68,70,74,79)         # supply sag, partial return, smaller dip, recovery
SITE='NORTH SPUR'
SITE_NO='17'
GROUND=0.0
SNOW_RGB=(.73,.768,.805)  # linear clean diffuse reference before lighting
CRUST_RGB=(.465,.50,.536) # old, packed blue-grey
ICE_IOR=1.31
YARD_X=(-12.,12.)
YARD_Y=(-10.,10.)
def grade(x,y):
    """Undisturbed grade on apron and ridge apron seam. Yard edges meet this exactly."""
    return -0.105*max(0.,-y-7.5) - .09*max(0., abs(x)-10.5) - .07*max(0., y-9.)
HUT_X=(-3.5,3.3)
HUT_Y=(0.,5.2)
FRONT=0.
WALL=.22
FLOOR=.17
WALL_TOP=3.04
ROOF_TOP=3.28
OVERHANG=.24
ROOF_SNOW=.17
EAVE=(0.,-.24,3.04)
# SHELL must end icicles at these tips. LIFE places the drops released here.
DRIP_TIPS=((-2.18,-.271,2.68),(-1.55,-.27,2.79),(-.59,-.265,2.692),
           (-.14,-.283,2.61),(.39,-.262,2.78),(1.19,-.256,2.732),(2.064,-.258,2.58))
SODIUM_CLEAR=((-1.34,-.65,2.54),(-.66,0.,3.01))
DOOR_ZONE=(-1.82,.055)
SERVICE=(-3.24,.35,3.98)   # SHELL insulator head, FENCE line endpoint
FLUE=(-2.37,3.31,4.14)   # SHELL stack lip, LIFE plume
DOOR_X=(-1.60,-.40)       # rough hole
DOOR_Z=(FLOOR,2.46)
DOOR_CENTER=-1.
STEP_X=(-1.79,-.21)
STEP_Y=(-.79,0.)
STEP_TOP=.145
LAMP=(-1.,-.42,2.76)      # sodium luminous centre
FEED_L=(-3.46,-1.84)      # FEED wall strips
FEED_R=(2.08,3.26)
SHOVEL=(-2.06,-.49,0.)
ENTRY=(2.7,-.105,2.31)
TRAY_START=(3.26,-.16,2.31)
TRAY_ELBOW=(3.92,-.16,2.31)
TRAY_END=(5.36,2.345,2.31)
TRAY_WIDTH=.34
FEED_COUNT=8
FEED_D=.027
# Ordered centres in the plane normal to each run, for mating across packages.
TRAY_PORTS=tuple((TRAY_START[0],TRAY_START[1]+.036*(i-3.5),TRAY_START[2]) for i in range(FEED_COUNT))
MAST_PORTS=tuple((TRAY_END[0]+.036*(i-3.5),TRAY_END[1],TRAY_END[2]) for i in range(FEED_COUNT))
# The inspection window. Exterior trim and gaskets stop exactly at CLEAR.
WIN_X=(.15,1.97)          # rough hole
WIN_Z=(.94,2.53)
CLEAR_X=(.27,1.85)
CLEAR_Z=(1.06,2.41)
GLASS_Y=-.045             # exposed face
GLASS_T=.005
GLASS_BITE=.004          # edge seated in seal
TRIM_STOP=.070            # positive Y limit for bottom and top crossbars
METER_SIGHT=(.563,GLASS_Y,1.238)
METER_CLEAR=.085          # keep free of heavy frost
# Heat-cleared, optically empty core of the pane. See CONTRACT.md.
OPTICAL_X=(.395,.817)
OPTICAL_Z=(1.131,1.47)
RUNOFF_X=(.45,.77)
FRAME_Y=(-.099,.21)
SILL_Z=1.003
SILL_FRONT=-.175
PANE_TARGET=(.496,GLASS_Y,1.20)
HERO_PANE_X=(.27,.84)     # guaranteed detail
HERO_PANE_Z=(1.06,1.39)
RACK_X=(.300,.914)
RACK_Y=.16                # primary panel face, details may approach y=.085
RACK_Z=(.98,2.365)
RACK_BACK=.88
METER=(.616,.127,1.242)   # dial centre
DIAL_D=.169
LED_FIELD=(.805,.142,1.238)
AUX_X=(.938,1.81)         # FRAME rear racks
AUX_Y=.32
CAB_LIGHT=(1.08,.044,2.377)
METER_LIGHT=(.60,.035,1.475)
# Yard and boundary equipment
TRUCK=(-5.08,-3.26,0.)   # projected body centre on grade, points +local X
TRUCK_SIZE=(5.38,2.06,2.03)
TRUCK_YAW=radians(-17)
def truck_world(x,y,z=0.):
    return (TRUCK[0]+cos(TRUCK_YAW)*x-sin(TRUCK_YAW)*y,
            TRUCK[1]+sin(TRUCK_YAW)*x+cos(TRUCK_YAW)*y, TRUCK[2]+z)
AXLES=(-1.59,1.61)
WHEEL_Y=.868
WHEEL_R=.407
WHEELS=tuple(truck_world(x,y) for x in AXLES for y in (-WHEEL_Y,WHEEL_Y))
BOOT_PATH=((-3.82,-4.95),(-2.,-5.12),(-.67,-4.3),(-.49,-2.6),(-.71,-1.95),(-1.,-1.58),(-.88,-1.242),(-1.085,-.957),(-.907,-.85))
FENCE_X=(-10.7,10.7)
FENCE_Y=(-8.2,9.4)
GATE=(-2.31,5.98)
POLE=(-3.39,-8.18,6.83)   # top
SOCK=(-3.23,-8.16,5.15)  # swivel
FENCE_H=1.94
BANK_H=.78
PLANT_X=(5.16,10.34)
PLANT_Y=(-3.56,1.87)
TANK=(6.88,-1.92,1.13)   # tank cylinder centre, axis +X
TANK_SIZE=(3.02,1.59,1.59)
GENSET=(8.71,.69,.79)
GEN_SIZE=(2.3,1.62,1.58)
EXHAUST=(9.26,1.12,2.47) # PLANT pipe lip, LIFE plume
MAST=(5.65,3.,0.)
MAST_Z=10.36
TIP_Z=11.38
GUY_Z=9.42
GUYS=((3.84,-6.53,.46),(10.12,3.39,.46),(-5.25,8.22,.46))
def mast_half(z):
    """Square lattice, centres of vertical chords at MAST.xy +/- mast_half(z)."""
    return .74-.439*min(1.,max(0.,(z-.32)/(MAST_Z-.32)))
MAST_FOOT=.32
MAST_BAYS=10
def mast_chord(i,z):
    """0 front west, 1 front east, 2 back east, 3 back west."""
    h=mast_half(z)
    return (MAST[0]+(h if i%4 in (1,2) else -h),
            MAST[1]+(h if i%4 in (2,3) else -h),z)
GUY_HEADS=tuple(mast_chord(i,GUY_Z) for i in (1,2,3))
LOOP_TOP=(5.06,2.39,5.28)
LOOP_BOTTOM=(4.42,2.15,3.58)
ROTATOR=(4.16,2.68,7.68)  # RIG pivot of 2.28 m dish, outboard of west face
DISH_D=2.28
DISH_OFFSET=.59           # pivot to aperture centre, metres along normal
DISH_NORMALS=((-0.84,-0.53,.10),(-.48,-.86,.17))
EAST_DISH=(6.58,2.645,4.92)
EAST_D=1.39
BEACONS=((5.65,3.,11.24),(6.40,2.94,5.78))
FLASH=(2,30,58,86,114)     # red peaks, with tails
# Shared intensity envelopes for practical sources, relative to their rated power.
BEACON_KEYS=tuple((peak+df,k) for peak in FLASH for df,k in
                  [(-5,.055),(-2,.16),(0,1.),(4,.96),(10,.20),(16,.055)])
POWER_KEYS=((1,1.),(24,.97),(29,1.),(60,1.),(66,.93),(68,.29),(70,.84),
            (72,.78),(74,.42),(76,.53),(79,.84),(84,1.03),(91,.98),(120,1.))
# Camera path endpoints (camera, look point). Constant velocity through cut, no stops.
LENSES={'S1':27.,'S2':28.5,'S3':39.}
CAM_PATHS={
 'S1':(((5.97,-16.76,1.03),(.18,.0,4.42)),((4.85,-15.70,1.33),(.12,.0,4.48))),
 'S2':(((-1.18,-5.94,1.68),(-.09,0.,1.31)),((-.59,-5.46,1.54),(.05,0.,1.315))),
 'S3':(((.342,-.719,1.226),(.489,GLASS_Y,1.196)),((.375,-.686,1.218),(.503,GLASS_Y,1.204)))}
CAMERA_ZONES={
 'S1':((3.9,-18.5,.35),(6.9,-15.,2.10)),
 'S2':((-1.72,-6.35,.73),(.59,-4.22,2.06)),
 'S3':((-.01,-1.23,.84),(1.06,-.202,1.90))}
SUBJECTS={'S1':(0.,0.,2.43),'S2':(-.68,0.,1.58),'S3':METER}
REGIONS=('RIDGE','YARD','FENCE','TRUCK','PLANT','MAST','RIG','SHELL','FEED','DOOR','FRAME','RACK','GLASS','LIFE')

def setup_shot(shot_id):
    s=bpy.context.scene
    s.camera=bpy.data.objects['CAM_'+shot_id]
    s.frame_start,s.frame_end=FRAMES
    s.frame_set(FRAMES[0])

def _cameras(s):
    for sid,ends in CAM_PATHS.items():
        name='CAM_'+sid
        data=bpy.data.cameras.new(name)
        ob=bpy.data.objects.new(name,data)
        s.collection.objects.link(ob)
        data.sensor_fit='HORIZONTAL'
        data.sensor_width=SENSOR
        data.lens=LENSES[sid]
        data.clip_start=.01 if sid=='S3' else .04
        data.clip_end=2000.
        # All-in-focus for construction. Usable defaults should a shot enable DOF.
        data.dof.use_dof=False
        data.dof.focus_distance={'S1':17.08,'S2':5.53,'S3':.755}[sid]
        data.dof.aperture_fstop={'S1':6.3,'S2':7.1,'S3':32.}[sid]
        for f,(pos,aim) in zip(FRAMES,ends):
            ob.location=pos
            ob.rotation_euler=(Vector(aim)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
            for k in ('location','rotation_euler'):
                ob.keyframe_insert(data_path=k,frame=f)
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points: kp.interpolation='LINEAR'

def _blockout(s):
    # Simple masses, including the clear opening through which camera 3 sees the meter.
    colls={}
    for rid in REGIONS:
        c=bpy.data.collections.new('PROXY_'+rid)
        s.collection.children.link(c)
        colls[rid]=c
    def mat(name,rgb,e=0):
        m=bpy.data.materials.new(name if e else 'BLOCK_'+name)
        m.use_nodes=True
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value=(*rgb,1.)
        if e:
            p.inputs['Emission Color'].default_value=(*rgb,1.)
            p.inputs['Emission Strength'].default_value=e
        return m
    steel=mat('zinc',(.22,.255,.28))
    dark=mat('iron',(.061,.076,.086))
    snow=mat('snow',SNOW_RGB)
    rock=mat('rock',(.14,.17,.23))
    cement=mat('cement',(.39,.37,.32))
    door=mat('olive',(.155,.19,.14))
    truck=mat('truck',(.34,.18,.11))
    blue=mat('shovel',(.027,.23,.63))
    red=mat('RIG_EMIT_PROXY_red',(.95,.016,.007),6)
    hot=mat('DOOR_EMIT_PROXY_sodium',(1.,.42,.1),6)
    led=mat('RACK_EMIT_PROXY_green',(.072,.88,.231),2.1)
    amber=mat('RACK_EMIT_PROXY_amber',(1.,.43,.028),2.2)
    ivory=mat('cream',(.78,.72,.55))
    meterface=mat('RACK_EMIT_PROXY_cream',(.78,.72,.55),.33)
    auxled=mat('FRAME_EMIT_PROXY_green',(.082,.87,.29),2.1)
    auxamber=mat('FRAME_EMIT_PROXY_amber',(.98,.43,.05),2.2)
    tube=mat('FRAME_EMIT_PROXY_tube',(.86,.91,.73),3.5)
    frost=mat('frost',(.68,.84,.925))
    flag=mat('sock',(.89,.17,.037))
    def geom(rid,name,verts,faces,m,center,rot=(0.,0.,0.)):
        key='BLOCK_'+rid+'_'+name
        me=bpy.data.meshes.new(key)
        me.from_pydata(verts,[],faces)
        me.materials.append(m)
        ob=bpy.data.objects.new(key,me)
        colls[rid].objects.link(ob)
        ob.location=center
        ob.rotation_euler=rot
        return ob
    def box(rid,name,center,size,m,rot=(0.,0.,0.)):
        a,b,c=[dim/2 for dim in size]
        vs=[(x,y,z) for z in (-c,c) for x,y in ((-a,-b),(a,-b),(a,b),(-a,b))]
        return geom(rid,name,vs,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m,center,rot)
    def span(rid,name,p,q,w,m):
        d=Vector(q)-Vector(p)
        return box(rid,name,(Vector(p)+Vector(q))/2,(w,w,d.length),m,d.to_track_quat('Z','Y').to_euler())
    def roundel(rid,name,center,diam,length,m,axis=(0,-1,0),n=24):
        vs=[(diam*.5*cos(i*2*pi/n),diam*.5*sin(i*2*pi/n),z) for z in (-length/2,length/2) for i in range(n)]
        fs=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
        return geom(rid,name,vs,fs,m,center,Vector(axis).to_track_quat('Z','Y').to_euler())
    def light(rid,center,rgb,power,radius,target=None):
        key=rid+'_LAMP_PROXY'
        ld=bpy.data.lights.new(key,'AREA' if target else 'POINT')
        ob=bpy.data.objects.new(key,ld)
        colls[rid].objects.link(ob)
        ob.location=center
        ld.color=rgb
        ld.energy=power
        if target:
            ld.size=radius
            ob.rotation_euler=(Vector(target)-Vector(center)).to_track_quat('-Z','Y').to_euler()
        else:
            ld.shadow_soft_size=radius
        return ld
    # Illustrative timing in the disposable proxies for the lighting crew.
    def animate(block,prop,keys,factor=1.):
        for f,k in keys:
            setattr(block,prop,k*factor)
            block.keyframe_insert(data_path=prop,frame=f)
    def emit(material,keys):
        socket=material.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
        animate(socket,'default_value',keys,socket.default_value)
    emit(red,BEACON_KEYS)
    emit(hot,POWER_KEYS)
    emit(meterface,POWER_KEYS)
    emit(auxled,((1,.4),(10,.98),(37,.68),(47,.22),(60,.97),(72,.32),(103,.91),(120,.72)))
    emit(led,((1,.76),(21,1.),(31,.34),(42,1.),(60,.95),(66,.95),(69,.07),(78,.04),(86,.52),(95,1.),(120,.89)))
    emit(amber,((1,.4),(13,.93),(27,.81),(55,1.),(65,.85),(69,1.6),(78,1.45),(88,.15),(102,.72),(120,.29)))
    # Ground and distant skyline. No ice over the apron in the ridge collection.
    def shelf(rid,xs,ys):
        verts=[(x,y,grade(x,y)) for y in ys for x in xs]
        n=len(xs)
        faces=[(j*n+i,j*n+i+1,(j+1)*n+i+1,(j+1)*n+i) for j in range(len(ys)-1) for i in range(n-1)]
        geom(rid,'grade',verts,faces,snow,(0,0,0))
    xs=(YARD_X[0],-10.5,10.5,YARD_X[1])
    ys=(YARD_Y[0],-7.5,9.,YARD_Y[1])
    shelf('YARD',xs,ys)
    shelf('RIDGE',xs,(-34.,YARD_Y[0]))
    shelf('RIDGE',xs,(YARD_Y[1],30.))
    for edge in YARD_X:
        shelf('RIDGE',sorted((edge,edge*3)),(-34.,)+ys+(30.,))
    for x,z in [(-60,15),(-43,21),(-31,13),(-22,8),(-8,5),(6,7),(21,15),(45,18)]:
        box('RIDGE','outcrop',(x,36+.087*x,-4),(21,14,(z+3)*1.72),rock,(0,.50,0))
    for x,y,z in [(-8.4,-6.6,.64),(8.3,-7.7,.82),(-2.92,-.55,.28),(2.6,-.46,.28),(5.1,-1.6,.37)]:
        box('YARD','windrow',(x,y,z/2),(1.14,.69,z),snow)
    for x0,x1 in ((-10.7,GATE[0]-.1),(GATE[1]+.12,10.7)):
        box('YARD','bank',((x0+x1)/2,-8.27,.21),(x1-x0,1.06,.85),snow,(.20,0,0))
    for x,y in BOOT_PATH:
        box('YARD','track',(x,y,.004),(.14,.32,.01),rock)
    # Boundary, overhead drop and marker.
    for a,b in [(FENCE_X[0],GATE[0]),(GATE[1],FENCE_X[1]),FENCE_X]:
        for y in ([FENCE_Y[1]] if (a,b)==FENCE_X else [FENCE_Y[0]]):
            for z in (.54,1.68):
                span('FENCE','rail',(a,y,z),(b,y,z),.055,steel)
            for i in range(5):
                x=a+(b-a)*i/4
                span('FENCE','post',(x,y,-.2),(x,y,1.94),.121,steel)
    for a,b in [(-4.3,GATE[0]),(GATE[1],8.6)]:
        for i in range(10):
            x=a+(b-a-.4)*i/9
            for dx in (.39,-.39):
                span('FENCE','wire',(x+.2-dx*.5,-8.2,.54),(x+.2+dx*.5,-8.2,1.68),.012,steel)
    for x in FENCE_X:
        span('FENCE','side',(x,FENCE_Y[0],1.69),(x,FENCE_Y[1],1.69),.07,steel)
    span('FENCE','pole',(POLE[0],POLE[1],-.2),POLE,.208,dark)
    box('FENCE','crossarm',(POLE[0],POLE[1],6.12),(1.96,.15,.16),steel)
    span('FENCE','drop',(-3.39,-8.18,6.2),SERVICE,.043,dark)
    span('FENCE','incoming',(-3.39,-8.18,6.2),(-14.,-10.,5.75),.04,dark)
    sock=box('FENCE','windsock',SOCK,(1.55,.35,.34),flag)
    for v in sock.data.vertices: v.co.x+=.775
    for f,tilt in ((1,.33),(26,.08),(44,.19),(60,.12),(68,.23),(78,-.04),(95,.26),(106,.06),(120,.22)):
        sock.rotation_euler=(0.,tilt,.1+.1*sin(f*.12))
        sock.keyframe_insert(data_path='rotation_euler',frame=f)
    box('FENCE','sign',(6.84,-8.28,1.16),(.61,.06,.39),ivory,(0,-.045,0))
    # Pickup.
    def car(name,lp,size,m):
        box('TRUCK',name,truck_world(*lp),size,m,(0,0,TRUCK_YAW))
    car('body',(0,0,.923),(5.38,2.06,.818),truck)
    car('glass',(.08,0,1.612),(2.40,1.86,.588),dark)
    car('roof',(.08,0,1.975),(2.53,1.94,.14),snow)
    car('hood',(2,0,1.367),(1.38,2.02,.108),snow)
    car('bed',(-1.99,0,1.38),(1.42,2.,.13),snow)
    car('bumper',(2.704,0,.633),(.125,2.11,.19),steel)
    for x,y,z in WHEELS:
        roundel('TRUCK','tyre',(x,y,WHEEL_R),2*WHEEL_R,.38,dark,(sin(TRUCK_YAW),-cos(TRUCK_YAW),0))
    for yt in (-.67,.67):
        car('lamp',(2.702,yt,1.09),(.045,.445,.201),cement)
    # Plant.
    roundel('PLANT','tank',TANK,TANK_SIZE[1],TANK_SIZE[0],cement,(1,0,0))
    box('PLANT','plinth',(6.88,-1.92,.19),(3.39,1.86,.38),dark)
    box('PLANT','ice',(6.88,-1.92,1.92),(2.96,.83,.14),snow)
    box('PLANT','genset',GENSET,GEN_SIZE,door)
    span('PLANT','stack',(9.26,1.12,1.59),EXHAUST,.11,dark)
    for p,q in zip((TRAY_START,TRAY_ELBOW),(TRAY_ELBOW,TRAY_END)):
        span('PLANT','tray',p,q,.21,steel)
    # Taper and attachments.
    chord=mast_chord
    for i in range(4):
        p=chord(i,MAST_FOOT)
        box('MAST','pad',(*p[:2],.135),(.56,.56,.37),cement)
        span('MAST','post',p,chord(i,MAST_Z),.104,steel)
        for n in range(MAST_BAYS):
            lo=MAST_FOOT+(MAST_Z-MAST_FOOT)*n/MAST_BAYS
            hi=lo+(MAST_Z-MAST_FOOT)/MAST_BAYS
            span('MAST','beam',chord(i,hi),chord(i+1,hi),.063,steel)
            span('MAST','brace',chord(i+n%2,lo),chord(i+1-n%2,hi),.046,steel)
    for top,p in zip(GUY_HEADS,GUYS):
        span('MAST','guy',p,top,.03,steel)
        box('MAST','block',(*p[:2],.21),(.55,.67,.46),cement)
    span('MAST','loop',LOOP_TOP,LOOP_BOTTOM,.069,dark)
    span('MAST','loop',LOOP_BOTTOM,(5.10,2.45,4.45),.069,dark)
    span('RIG','aerial',(*MAST[:2],MAST_Z),(*MAST[:2],TIP_Z),.11,dark)
    span('RIG','yoke',(5.65,2.68,7.68),ROTATOR,.21,dark)
    normal=(Vector(DISH_NORMALS[0])+Vector(DISH_NORMALS[1])).normalized()
    dish=Vector(ROTATOR)+normal*DISH_OFFSET
    az=bpy.data.objects.new('BLOCK_RIG_azimuth',None)
    colls['RIG'].objects.link(az)
    az.location=ROTATOR
    for part in (span('RIG','head',ROTATOR,dish,.35,steel),
                 roundel('RIG','big_dish',dish,DISH_D,.35,ivory,normal),
                 span('RIG','horn',dish,dish+normal*.88,.12,dark)):
        part.parent=az
        part.location-=Vector(ROTATOR)
    for f,angle in ((1,-.246),(60,0.),(120,.246)):
        az.rotation_euler.z=angle
        az.keyframe_insert(data_path='rotation_euler',frame=f)
    roundel('RIG','dish',EAST_DISH,EAST_D,.34,steel,(.65,-.72,.11))
    for x in (4.86,6.44):
        box('RIG','panel',(x,3.,9.55),(.28,.28,1.64),cement)
    for xyz in BEACONS:
        box('RIG','beacon',xyz,(.245,.245,.28),red)
        beacon=light('RIG',(xyz[0],xyz[1]-.16,xyz[2]),(1.,.025,.008),3,.12)
        animate(beacon,'energy',BEACON_KEYS,3.)
    # Openings are real in the proxies so packages can be tested alone.
    for x in (-3.39,3.19):
        box('SHELL','side',(x,2.71,1.39),(.22,4.98,3.30),cement)
    box('SHELL','back',(-.1,5.09,1.39),(6.36,.22,3.30),cement)
    box('SHELL','slab',(-.1,2.6,-.065),(6.8,5.2,.47),cement)
    def wall(x0,x1,z0,z1):
        box('SHELL','front',((x0+x1)/2,WALL/2,(z0+z1)/2),(x1-x0,WALL,z1-z0),cement)
    for a,b in [(HUT_X[0],DOOR_X[0]),(DOOR_X[1],WIN_X[0]),(WIN_X[1],HUT_X[1])]:
        wall(a,b,FLOOR,WALL_TOP)
    wall(*DOOR_X,DOOR_Z[1],WALL_TOP)
    wall(*WIN_X,FLOOR,WIN_Z[0])
    wall(*WIN_X,WIN_Z[1],WALL_TOP)
    box('SHELL','cap',(-.1,2.6,3.16),(7.28,5.68,.24),dark)
    box('SHELL','snow',(-.1,2.6,3.365),(7.32,5.72,.17),snow)
    for p in (SERVICE,FLUE):
        span('SHELL','stack',(p[0],p[1],3.27),p,.196,steel)
    for i in range(21):
        z=.1+.07*(i%5)
        x=-3.3+i*.321
        if not SODIUM_CLEAR[0][0]<x<SODIUM_CLEAR[1][0]:
            box('SHELL','icicle',(x,-.25,3.04-z/2),(.032,.043,z),frost)
    for x,y,z in DRIP_TIPS:
        span('SHELL','thaw',(x,y,z),(x,y,WALL_TOP),.026,frost)
    # Door and apron, wall gear.
    box('DOOR','leaf',(-1,.055,1.315),(1.2,.11,2.29),door)
    for x in (-1.61,-.39):
        box('DOOR','jamb',(x,-.031,1.31),(.096,.096,2.33),dark)
    box('DOOR','head',(-1,-.035,2.461),(1.31,.096,.10),dark)
    box('DOOR','placard',(-1,-.01,1.73),(.59,.033,.32),ivory)
    box('DOOR','handle',(-.58,-.089,1.18),(.22,.12,.046),steel)
    box('DOOR','step',(-1,-.395,.05),(1.58,.79,.19),cement)
    box('DOOR','bracket',(-1,-.201,2.87),(.122,.45,.095),dark)
    box('DOOR','hood',(-1,-.412,2.848),(.56,.378,.098),steel)
    box('DOOR','sodium',LAMP,(.45,.297,.099),hot)
    sodium=light('DOOR',(-1,-.455,2.68),(1.,.35,.075),72,.145)
    animate(sodium,'energy',POWER_KEYS,72.)
    for x,z,w,h in [(-2.698,1.66,.79,1.09),(2.616,1.54,.67,.816),(2.687,2.33,.92,.38)]:
        box('FEED','box',(x,-.122,z),(w,.244,h),steel)
        for xx in (x-.15,x,x+.15):
            span('FEED','pipe',(xx,-.083,.02),(xx,-.083,z),.064,dark)
    box('FEED','scoop',(-2.06,-.49,.215),(.439,.129,.43),blue,(.21,0,0))
    span('FEED','handle',(-2.06,-.49,.28),(-2.18,-.063,1.59),.047,ivory)
    # Inspection casing and equipment.
    for x in (.21,1.91):
        box('FRAME','jamb',(x,.0555,1.735),(.12,.309,1.59),steel)
    for z in (1.,2.47):
        box('FRAME','rail',(1.06,-.0145,z),(1.58,.169,.12),steel)
    box('FRAME','sill',(1.06,-.136,.98),(1.90,.078,.046),steel)
    for x in (.264,1.856):
        box('FRAME','seal',(x,-.066,1.735),(.012,.048,1.35),dark)
    box('FRAME','liner',(.283,.062,1.735),(.026,.18,1.35),steel)
    for x in (1.15,1.598):
        box('FRAME','aux',(x,.564,1.68),(.412,.488,1.39),dark)
        for n in range(11):
            box('FRAME','unit',(x,.309,1.104+.116*n),(.39,.026,.103),steel)
            for j in range(5):
                box('FRAME','lamp',(x-.126+.042*j,.283,1.105+.116*n),(.02,.03,.015),auxled if (n+j)%3 else auxamber)
    box('FRAME','tube',CAB_LIGHT,(1.38,.05,.041),tube)
    light('FRAME',(1.07,.043,2.327),(1.,.82,.58),11,.73,(1.09,.32,1.61))
    # Lower-left dial and lamps. An unobstructed pane in the centre.
    box('RACK','bay',(.607,.53,1.6725),(.614,.72,1.385),dark)
    for z,h in [(1.075,.15),(1.249,.184)]+[(1.418+i*.126,.117) for i in range(8)]:
        box('RACK','panel',(.607,.164,z),(.589,.017,h),steel)
        for i in range(5):
            box('RACK','lamp',(.732+i*.032,.145,z+.006),(.016,.023,.013),amber if i%3==0 else led)
    for x in (.354,.404,.461,.521,.581,.646,.704):
        roundel('RACK','knob',(x,.121,1.109),.033,.073,dark)
    for z in (1.203,1.279):
        box('RACK','bar',(.427,.142,z),(.11,.02,.048),dark)
        for i in range(5):
            box('RACK','light',(.389+i*.019,.13,z),(.012,.008,.021),led if i<4 else amber)
    roundel('RACK','bezel',(.616,.151,1.242),.192,.041,dark)
    roundel('RACK','dial',(.616,.131,1.242),DIAL_D,.009,meterface, n=48)
    for i in range(21):
        a=(i-10)*.136
        box('RACK','division',(.616+.071*sin(a),.125,1.242+.071*cos(a)),(.002,.002,.009 if i%5 else .017),dark,(0,a,0))
    pointer=box('RACK','needle',(.616,.12,1.214),(.0036,.003,.091),dark)
    for v in pointer.data.vertices: v.co.z+=.04
    for f,a in [(1,.515),(27,.55),(49,.484),(65,.51),(70,-.07),(72,.19),(76,-.11),(84,.68),(90,.44),(96,.53),(120,.46)]:
        pointer.rotation_euler.y=a
        pointer.keyframe_insert(data_path='rotation_euler',frame=f)
    roundel('RACK','hub',(.616,.116,1.214),.015,.01,dark)
    meter_lamp=light('RACK',METER_LIGHT,(1.,.8,.54),.88,.27,METER)
    animate(meter_lamp,'energy',POWER_KEYS,.88)
    for i in range(13):
        h=.024+.035*(1+cos(i*1.91))*(1-i/13)
        box('GLASS','bottom_rime',(.292+i*.044,-.0465,1.06+h/2),(.044,.002,h),frost)
    for i in range(10):
        w=.034+.027*(1+sin(i*2))
        box('GLASS','left_rime',(.27+w/2,-.0474,1.14+i*.028),(w,.002,.028),frost)
    for i,x in enumerate(RUNOFF_X):
        bead=roundel('GLASS','bead',(x,-.05,1.33),.009,.006,frost,n=10)
        run=box('GLASS','run',(x,-.047,1.33),(.0015,.001,1.),frost)
        for f,z in ((1,1.395),(35-i*14,1.352),(60-i*14,1.294),(76-i*14,1.172),(118-i*12,1.098)):
            bead.location.z=z
            bead.keyframe_insert(data_path='location',frame=f)
            run.location.z=(1.405+z)*.5
            run.scale.z=1.405-z
            run.keyframe_insert(data_path='location',frame=f)
            run.keyframe_insert(data_path='scale',frame=f)
    for x,z,w,h in [(1.06,2.375,1.58,.07),(1.798,1.7,.104,1.28),(1.357,1.09,.884,.06)]:
        box('GLASS','frost',(x,-.0465-.0005*(x>1.7),z),(w,.002,h),frost)
    # Light snowfall markers in the wide and porch views, no atmosphere in the lens.
    import random
    rng=random.Random(17)
    vs,fs=[],[]
    for i in range(1800):
        p=Vector((rng.uniform(-10,13),rng.uniform(-14,-.55),rng.uniform(.15,10.)))
        if p.y> -1.24 and -4.3<p.x<4.6: continue
        if (p.x-5.4)**2+(p.y+16)**2<6 or (p.x+1)**2+(p.y+5.2)**2<.5: continue
        v=Vector(WIND)*rng.uniform(.028,.085)+Vector((0,0,-.023))
        w=Vector((.002,0,rng.uniform(.003,.008)))
        j=len(vs)
        vs.extend([p-w,p+w,p+w+v,p-w+v])
        fs.append((j,j+1,j+2,j+3))
    wind=geom('LIFE','wind',vs,fs,snow,(0,0,0))
    for f,offset in ((1,(-3.3,0.,1.16)),(60,(0.,0.,0.)),(120,(3.85,0.,-1.45))):
        wind.location=offset
        wind.keyframe_insert(data_path='location',frame=f)

def build_base():
    import cuda_setup
    s=bpy.context.scene
    cuda_setup.enable_cuda(s)
    r=s.render
    r.resolution_x,r.resolution_y=RESOLUTION
    r.resolution_percentage=100
    r.fps=FPS
    r.fps_base=1.
    r.compositor_device='CPU'
    r.use_motion_blur=False
    s.cycles.samples=128
    s.cycles.use_denoising=True
    s.cycles.use_adaptive_sampling=True
    s.cycles.adaptive_threshold=.02
    s.cycles.max_bounces=7
    s.cycles.diffuse_bounces=2
    s.cycles.glossy_bounces=3
    s.cycles.transmission_bounces=6
    s.cycles.transparent_max_bounces=12
    s.cycles.caustics_reflective=False
    s.cycles.caustics_refractive=False
    s.cycles.sample_clamp_indirect=5.
    s.view_settings.view_transform='AgX'
    world=bpy.data.worlds.new('BASE_overcast')
    s.world=world
    world.use_nodes=True
    nt=world.node_tree
    bg=nt.nodes.get('Background')
    # Work light for builders, dimmer when directly seen. Look replaces the world.
    mix=nt.nodes.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value=(.29,.37,.56,1)
    mix.inputs[2].default_value=(.037,.054,.113,1)
    nt.links.new(nt.nodes.new('ShaderNodeLightPath').outputs['Is Camera Ray'],mix.inputs[0])
    nt.links.new(mix.outputs[0],bg.inputs[0])
    _cameras(s)
    _blockout(s)
    setup_shot('S1')
