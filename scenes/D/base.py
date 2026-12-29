"""Four seconds | flight 376 | metres in shared's FLIGHT-DECK coordinates.
Everything above _blockout is
available to builders. Do not fetch or parent to any PROXY_* object.
"""
import math
from math import sin, cos, radians
import bpy
from mathutils import Vector, Matrix
import shared
import filmlook

FPS = 24
FRAMES = {'S1':70, 'S2':70, 'S3':84}
FIRST_FILM_FRAME = {'S1':1119, 'S2':1189, 'S3':1259}
BEATS = {'S1':(1,15,29,43,57), 'S2':(1,15,29,43,57), 'S3':(1,15,29,43,57,71)}
ALTITUDE, GROUND_SPEED, TRACK, TRIM = 16200., 567., 96., 1.5
SUN_AZ, SUN_EL = 79., 64.        # hidden ahead to port
UT = (10,50,30)
# World ENU -> local. shared.horizon at the origin in this inverse rotation.
SKY_ROT = Matrix.Rotation(radians(-TRIM),3,'Y') @ Matrix.Rotation(radians(90+TRACK),3,'Z')
SUN_DIR = SKY_ROT @ Vector(shared._bearing(SUN_AZ,SUN_EL))
FLOOR, FRONT, AFT = -.72, 6.0, 10.
RAIL_Y = (-.7905,-.2635,.2635,.7905)  # frame tracks on floor at RAIL_PITCH
FRAME_PITCH, RAIL_PITCH = .533,.527
# From shared._loft window control stations. Pairs give x,z (top fwd,
# top aft, bottom aft, bottom fwd), mirrored on the two cheeks.
def sill_z(x):
    return .196+.020*(x-6.294)
def header_z(x):
    return .545+.072*(x-6.294)
SIDE_PANES = tuple(tuple((x, (header_z if i<2 else sill_z)(x)) for i,x in enumerate(xs))
                   for xs in ((6.542,7.132,7.050,6.294),(7.274,7.540,7.930,7.184)))
def hull(x):
    """Exterior half width, keel z, crown z from the straight-nose loft."""
    return shared._hermite(shared._BODY,x)
def wall_y(x,z,inset=.060):
    w,k,h=hull(x)
    return w*math.sqrt(max(0.,1.-((2*z-k-h)/(h-k))**2))-inset
def roof_z(x,y=0.,inset=.060):
    w,k,h=hull(x)
    return (k+h)/2+(h-k)/2*math.sqrt(max(0.,1.-(y/w)**2))-inset
# Interior masks seen against the shield. Small high lights, no view below.
SHIELD_X, SHIELD_Y, SHIELD_W, SHIELD_LO, SHIELD_HI = 6.18,.320,.445,.405,.643
SHIELD_RISE = .060   # lower inner corner higher than outer
OVERHEAD = (6.66,7.95,.34,.735)    # x0,x1,half width, bottom z at front
# Central bay: PANEL owns its substrate, upper instruments, hood and coaming.
PX, HALF, P_BOTTOM, P_TOP = 6.60,.28,-.250,.241
SCOPE_RECT = (-.275,.275,-.245,.060) # left,right,bottom,top, seat x=PX
RADAR = Vector((6.628,-.152,-.047))
MAP = Vector((6.624,.100,-.081))
RADAR_R, MAP_R, SCAN_FRAMES = .069,.124,33.6
RADAR_BLUE = RADAR + Vector((.0002,-.018,.038))
# Outer flight boards from the seam at y=+/-HALF. Plane coords in metres,
# u increases OUTBOARD on each side, z absolute, d toward pilot from enamel.
CANT = radians(13)
P_WING, P_SHOULDER, P_OUTER = .577,.209,.120
def side(s,u,z,d=0.):
    return Vector((PX+sin(CANT)*u+cos(CANT)*d,s*(HALF+cos(CANT)*u-sin(CANT)*d),z))
def side_top(u):
    return P_SHOULDER+(P_OUTER-P_SHOULDER)*u/P_WING
# MACH is the starboard inner instrument, under IAS, left of the attitude ball.
MACH_U, MACH_Z, MACH_D, MACH_BOX, MACH_R = .117,-.065,.019,.108,.045
MACH_N = Vector((cos(CANT),-sin(CANT),0))
MACH_RIGHT = Vector((sin(CANT),cos(CANT),0))
UP = Vector((0,0,1))
MACH = side(1,MACH_U,MACH_Z,MACH_D)  # actual reflective outer glass centre
def dial(u=0.,v=0.,d=0.):
    """Face coords right, up, out from the OUTER GLASS of MACH (+X-ish)."""
    return MACH+u*MACH_RIGHT+v*UP+d*MACH_N
MACH_VALUES = ((1,2.041),(12,2.0414),(22,2.043),(43,2.050),(61,2.059),(72,2.062),(84,2.0626))
def drum_reading(value):
    # One turn of the units-of-.01 drum per .10 Mach. A small detent
    # keeps a centred digit readable before the next advance.
    n=math.floor(value*100)
    w=max(0.,min(1.,(value*100-n-.14)/.72))
    return (n+w*w*(3.-2.*w))/100.

def mach_angle(value):
    """Clockwise radians from twelve, 0.5 at top and 2.05 at seven."""
    return radians((value-.50)*134)
# Dial depths referred to front glass. Avoid a false reading from parallax
# at 25 degrees off normal. Rake the blade towards the ink.
SCALE_D, NEEDLE_D, TIP_D, TIP_R = -.00745,-.0056,-.00738,.04032
def pointer_depth(r):
    return NEEDLE_D+(TIP_D-NEEDLE_D)*(r/TIP_R)
def needle_tip(value,r=TIP_R,d=TIP_D):
    a=mach_angle(value)
    return dial(r*sin(a),r*cos(a),d)
MACH_TIP=needle_tip(2.05)
MACH_RECT = (MACH_U-MACH_BOX/2,MACH_U+MACH_BOX/2,
             MACH_Z-MACH_BOX/2,MACH_Z+MACH_BOX/2)  # u min/max, z min/max
MACH_WINDOW = (-.020,.008,.025,.010)  # recommended u,v,w,h of drum tunnel
# Lower deck. POWER owns the console between y=+/- .232. Grip horns are
# discrete black inverted V pairs on COLUMN, leaving the central view open.
PED_X, PED_Y, PED_Z = (PX,7.990),.232,-.255
GATE_TOP = -.232  # keep stems readable below the thumb
POWER_PIVOT = Vector((7.193,0.,-.303))
LEVER_TOP = Vector((7.160,0.,-.142))  # centre of collective cap row at rest
LEVER_Y = (-.054,-.018,.018,.054)
LEVER_RADIUS, LEVER_WIDTH = .016,.033
POWER_KEYS = ((1,0.),(8,.0003),(18,.0067),(28,.0135),(36,.014),(84,.014))
def power_angle(travel):
    a=LEVER_TOP-POWER_PIVOT
    return math.asin((a.x-travel)/a.length)-math.asin(a.x/a.length)

def power_delta(travel):
    # common rigid translation of cap centres for a given forward travel
    a=(LEVER_TOP-POWER_PIVOT)
    return Vector((-travel,0.,math.sqrt(a.length_squared-(a.x-travel)**2)-a.z))
YOKE_X, PILOT_Y, YOKE_Z = 7.025,.541,-.076
# One yoke in y relative to seat, absolute z, hub to tips either side.
HORN = ((0.,YOKE_Z),(.050,-.053),(.125,.050),(.148,.071),(.250,-.025))
YOKE_R = .019
SEAT = (7.485,PILOT_Y,-.300)  # cushion top
SEAT_W, SEAT_BACK_X = .460,7.647
HEAD = (7.465,PILOT_Y,.435)
SHOULDER = Vector((7.475,-.345,.225))  # red port sleeve root
ELBOW = Vector((7.501,-.197,-.030))
WRIST = Vector((7.287,-.054,-.065))
# Two landmarks for the hand in the glass and camera placement.
HAND = Vector((7.124,.009,-.106))  # lit knuckle on port pilot's right hand
HAND_IMAGE = dial(-.008,-.012,0.)
FINGER_Y = (-.032,-.008,.017,.043)   # suggested finger axes, index to little
PAD_DROP = (.046,.059,.051,.039)    # end of curled finger relative to HAND
def cap_touch(y,angle=0.):
    """Surface point on the resting caps. Angle in radians from top toward nose.
    Add power_delta(travel) during pressure, leave the clearances between caps.
    """
    return LEVER_TOP+Vector((-LEVER_RADIUS*sin(angle),y,LEVER_RADIUS*cos(angle)))
# Suggested knuckle displacements after initial pressure. Leave the pool to
# port with lifted fingers so their reflection clears the lower scale.
HAND_KEYS = tuple((f,tuple(power_delta(t))) for f,t in POWER_KEYS[:4])+(
    (34,(-.014,-.003,.001)),(45,(.002,-.033,.044)),
    (59,(.053,-.162,.085)),(75,(.071,-.201,.076)),(84,(.073,-.204,.074)))
def elbow_at(delta):
    """Elbow at a wrist offset from rest, fixed lengths and a relaxed inside pole."""
    reach=WRIST+Vector(delta)-SHOULDER
    upper2=(ELBOW-SHOULDER).length_squared
    lower2=(ELBOW-WRIST).length_squared
    along=(reach.length_squared+upper2-lower2)/(2*reach.length)
    centre=SHOULDER+along*reach.normalized()
    pole=ELBOW-centre
    return centre+math.sqrt(max(0.,upper2-along**2))*(pole-pole.project(reach)).normalized()

def reflection_camera(dist=.305,hit=HAND_IMAGE,source=HAND):
    """Camera position giving reflection of source at hit in flat MACH glass.
    Aim separately (try dial(-.005,-.009,-.007)); keep focus near MACH_TIP.
    Distances .26 to .34 fit in front of the starboard split grip.
    """
    a=Vector(source)-Vector(hit)
    return Vector(hit)+dist*(2*MACH_N.dot(a)*MACH_N-a).normalized()
def reflection_hit(eye,source=HAND):
    """Return (u,v) of a point's image in the pane, visible if hypot(u,v)<MACH_R."""
    a,b=Vector(eye)-MACH,Vector(source)-MACH
    b=b-2*b.dot(MACH_N)*MACH_N
    p=a.lerp(b,a.dot(MACH_N)/(a-b).dot(MACH_N))
    return p.dot(MACH_RIGHT),p.z
JACK = Vector((7.02,.252,.755))      # underside of overhead
EAR = Vector((7.465,.407,.406))      # starboard pilot's inboard earpiece terminal
EAR_KEYS = ((1,(0,0,0)),(14,(-.010,-.003,-.002)),(34,(-.037,-.008,-.012)),
            (48,(-.040,-.008,-.013)),(70,(-.034,-.007,-.010)))
LEAD_LOW = Vector((7.300,.236,.033))
# Aft engineer faces +Y. The pencil comes from page right, toward the lens.
RACK_Y, RACK_X = .948,(7.995,9.68)
DESK_X, DESK_Y, DESK_Z = (8.115,8.770),(.375,RACK_Y),.015
DESK_LAMP = Vector((8.206,.874,.387))
ENGINEER_ELBOW = Vector((8.680,.275,.068))
ENGINEER_SEAT = (8.470,-.051,-.318)
LOG_C = Vector((8.400,.655,.0162))   # top writing surface at the note
LOG_A = radians(-7.5)
LOG_W,LOG_H = .210,.148
def sheet(u=0.,v=0.,h=0.):
    """Page coordinates, +u along the line of writing, +v towards header."""
    return LOG_C+Vector((u*cos(LOG_A)-v*sin(LOG_A),u*sin(LOG_A)+v*cos(LOG_A),h))
NOTE,NOTE_H = sheet(),.0075
CURL = (-LOG_W/2,LOG_H/2) # far left corner in page coordinates
# tip of the graphite in metres on sheet(u,v,h), already-written note centred at 0,0.
PENCIL_KEYS = ((1,.024,.054,.0028),(9,.023,.044,.0004),(15,.022,.031,.0001),
               (21,.022,.027,.0003),(29,.021,.004,.00015),(34,.020,.000,.00005),
               (43,.020,-.001,.0001),(49,.021,-.001,.00035),
               (57,.027,.002,.010),(65,.038,.007,.021),(70,.041,.008,.022))
# Approximate stations of practical lights. The lighting pass can rebalance.
BROW_LIGHTS = ((6.770,-.415,.144),(6.770,.415,.144),(6.735,0.,.207))
THROTTLE_LIGHT = (6.770,.171,.205)
OVERHEAD_FILL = (7.123,.175,.727)
FOREARM = WRIST.lerp(ELBOW,.53)
WINDOW_LIGHTS = ((6.912,-.839,.411),(6.948,.846,.424))
# Lens in mm. Per key: local frame, eye, aim, focus point. 36 mm horizontal.
LENS = {'S1':28., 'S2':85., 'S3':85.}
FSTOP = {'S1':5.6,'S2':9.5,'S3':18.}
CAM_PATHS = {
    'S1':[(1,(8.302,.131,.446),(6.63,.001,-.047),RADAR),
          (43,(8.125,.081,.412),(6.63,-.017,-.043),RADAR),
          (70,(8.081,.066,.405),(6.63,-.018,-.042),RADAR)],
    'S2':[(1,(8.166,.223,.452),sheet(-.004,.016),sheet(.020,.044)),
          (30,(8.182,.241,.439),sheet(-.004,.005),sheet(.009,.003)),
          (70,(8.195,.248,.430),sheet(-.004,.000),NOTE)],
    'S3':[(1,reflection_camera(.318,dial(-.007,-.011)),dial(-.007,-.012,-.006),dial(-.018,.004,-.009)),
          (43,reflection_camera(.309),dial(-.006,-.013,-.006),dial(-.018,-.025,-.007)),
          (84,reflection_camera(.306),dial(-.006,-.013,-.006),MACH_TIP)]
}
def s3_action(block):
    """Call after keying an ID (object, shape Key, node_tree...) for the
    one-off correction. Hold first pose in S1/S2. Use plain keyframes only.
    setup_shot places the keys, then the .blend needs no runtime code.
    """
    act=block.animation_data.action
    act['D_correction']=True

def setup_shot(shot_id):
    sid=shot_id.upper()
    sc=bpy.context.scene
    sc.camera=bpy.data.objects['CAM_'+sid]
    sc.frame_start,sc.frame_end=1,FRAMES[sid]
    # In the wider view the very same hand rests on the caps. co_ui translates
    # both handles with the key, so this also works switching shots in preview.
    for act in bpy.data.actions:
        if not act.get('D_correction'): continue
        offset=0 if sid=='S3' else 250
        delta=offset-int(act.get('D_offset',0))
        if delta:
            for fc in act.fcurves:
                for k in fc.keyframe_points:
                    k.co_ui=(k.co.x+delta,k.co.y)
                fc.update()
            act['D_offset']=offset
    sc.frame_set(1)

def _camera(sid):
    sc=bpy.context.scene
    data=bpy.data.cameras.new('CAM_'+sid)
    cam=bpy.data.objects.new(data.name,data)
    sc.collection.objects.link(cam)
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=36.
    data.clip_start=.004
    data.clip_end=1.2e6
    data.lens=LENS[sid]
    data.dof.use_dof=True
    data.dof.aperture_fstop=FSTOP[sid]
    data.dof.aperture_blades=8
    data.display_size=.07
    for f,eye,aim,focus in CAM_PATHS[sid]:
        direction=(Vector(aim)-Vector(eye)).normalized()
        cam.location=eye
        cam.rotation_euler=direction.to_track_quat('-Z','Y').to_euler()
        cam.keyframe_insert('location',frame=f)
        cam.keyframe_insert('rotation_euler',frame=f)
        data.dof.focus_distance=(Vector(focus)-Vector(eye)).dot(direction)
        data.keyframe_insert('dof.focus_distance',frame=f)

def _area(col,name,p,target,w,h,watts,rgb):
    l=bpy.data.lights.new(name,'AREA')
    l.shape='RECTANGLE'
    l.size,l.size_y=w,h
    l.energy,l.color=watts,rgb
    l.cycles.max_bounces=1
    ob=bpy.data.objects.new(name,l)
    col.objects.link(ob)
    ob.location=p
    ob.rotation_euler=(Vector(target)-Vector(p)).to_track_quat('-Z','Y').to_euler()
    return ob

def build_base():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.render.resolution_x=3840
    sc.render.resolution_y=2160
    sc.render.resolution_percentage=100
    sc.render.fps,sc.render.fps_base=24,1.
    sc.render.compositor_device='CPU'
    sc.render.film_transparent=False
    sc.unit_settings.system='METRIC'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=0.
    filmlook.motion_blur(sc,.5)
    filmlook.quality(sc,'close')
    c=sc.cycles
    c.device='GPU'
    c.samples=128
    c.use_denoising=True
    c.diffuse_bounces=2
    c.sample_clamp_indirect=5.
    c.sample_clamp_direct=35.
    world=bpy.data.worlds.new('BASE_Blue')
    sc.world=world
    world.use_nodes=True
    world.node_tree.nodes['Background'].inputs['Color'].default_value=(.095,.185,.380,1.)
    # The three bounce lights are adjustable in look.py.
    for pos,tag,energy in zip(WINDOW_LIGHTS,('Port','Starboard'),(5.6,3.1)):
        _area(sc.collection,'BASE_LAMP_'+tag,pos,(7.05,0.,.035),.52,.35,energy,(.41,.63,1.))
    spill=_area(sc.collection,'BASE_LAMP_Upper',OVERHEAD_FILL,FOREARM,.25,.15,.31,(.95,.72,.49))
    spill.data.spread=radians(31)
    for sid in FRAMES: _camera(sid)
    _blockout()
    setup_shot('S1')

def _blockout():
    """Masses plus working optical and contact stand-ins at the three cuts."""
    root=bpy.context.scene.collection
    def part(tag):
        nonlocal col
        col=bpy.data.collections.new('PROXY_'+tag)
        root.children.link(col)
    col=None
    def put(tag,data=None,p=(0,0,0),mat=None):
        name=col.name+'_'+tag
        ob=bpy.data.objects.new(name,data)
        col.objects.link(ob)
        ob.location=p
        if data is not None: data.name=ob.name
        if mat: data.materials.append(mat)
        return ob
    def paint(tag,color,rough=.42,emit=0.,metal=0.):
        m=bpy.data.materials.new('P_'+tag)
        m.use_nodes=True
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value=(*color,1)
        p.inputs['Roughness'].default_value=rough
        p.inputs['Metallic'].default_value=metal
        if emit:
            p.inputs['Emission Color'].default_value=(*color,1)
            p.inputs['Emission Strength'].default_value=emit
            m.cycles.emission_sampling='NONE'
        return m
    grey=paint('paint',(.148,.174,.19))
    slate=paint('liner',(.057,.067,.082))
    dark=paint('rubber',(.013,.014,.018))
    black=paint('glass',(.009,.010,.011),.20)
    lamp=paint('arc',(1.,.415,.062),.4,2.4)
    pearl=paint('pale',(.65,.61,.46),.5,.11)
    paper=paint('chart',(.64,.607,.48),.69)
    ink=paint('ink',(.028,.024,.025),.68)
    red=paint('red',(.366,.012,.032),.64)
    skin=paint('hands',(.46,.222,.113),.47)
    hair=paint('silhouette',(.018,.012,.010),.73)
    silver=paint('trim',(.37,.37,.34),.26,0.,.74)
    blue=paint('attitude',(.075,.265,.33),.26,.075)
    cream=paint('cream',(.442,.419,.37),.63)
    def mesh(tag,verts,faces,p,m,bevel=0):
        me=bpy.data.meshes.new('p')
        me.from_pydata(verts,[],faces)
        me.update()
        ob=put(tag,me,p,m)
        if bevel:
            b=ob.modifiers.new('edge','BEVEL')
            b.width=bevel
            b.segments=3
            b.harden_normals=True
        return ob
    def box(p,size,m,b=0.,yaw=0.):
        x,y,z=(a*.5 for a in size)
        v=[(i*x,j*y,k*z) for k in (-1,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        ob=mesh('mass',v,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],p,m,b)
        ob.rotation_euler.z=yaw
        return ob
    def stick(a,b,r,m):
        a,b=Vector(a),Vector(b)
        o=box((a+b)/2,(r,r,(b-a).length+r*.38),m,r*.36)
        o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler()
        return o
    def disc(p,r,t,m,normal=(1,0,0),n=40):
        v=[(k*t*.5,r*cos(math.tau*i/n),r*sin(math.tau*i/n)) for k in (-1,1) for i in range(n)]
        f=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        f+=[tuple(reversed(range(n))),tuple(range(n,2*n))]
        o=mesh('disc',v,f,p,m)
        o.rotation_euler=Vector((1,0,0)).rotation_difference(Vector(normal)).to_euler()
        return o
    def line(points,r,m):
        c=bpy.data.curves.new('p','CURVE')
        c.dimensions='3D'
        c.bevel_depth=r
        c.bevel_resolution=2
        sp=c.splines.new('POLY')
        sp.points.add(len(points)-1)
        for a,p in zip(sp.points,points): a.co=(*p,1.)
        return put('line',c,mat=m)
    def label(p,body,size,m,face=False):
        c=bpy.data.curves.new('p','FONT')
        c.body=body
        c.size=size
        c.align_x=c.align_y='CENTER'
        o=put('type',c,p,m)
        if face:
            o.rotation_euler=Matrix((MACH_RIGHT,UP,MACH_N)).transposed().to_euler()
        else: o.rotation_euler.z=LOG_A
        return o
    def follow(o,empty):
        o.parent=empty
        o.location-=empty.location
        return o
    def key(o,f,p):
        o.location=p
        o.keyframe_insert('location',frame=f)

    part('SHELL')
    box((8.,0.,FLOOR-.03),(4.,2.46,.06),slate)
    box((9.96,0.,.16),(.08,2.52,1.76),slate)
    box((8.5,0.,1.00),(3.,1.90,.10),cream)
    box((6.61,0.,.799),(1.22,1.46,.08),slate)
    box((7.23,0.,.813),(1.17,.68,.152),dark,.026)
    for s in (-1,1):
        box((8.,s*1.127,-.266),(4.,.12,.946),slate)
        box((8.95,s*1.134,.586),(2.1,.14,.87),slate)
        box((7.02,s*.798,.741),(1.95,.46,.274),slate,.018)
        for x in (6.264,7.150,7.959):
            box((x,s*.948,.406),(.084,.229,.483),dark,.022)
        box((6.184,s*.787,.465),(.06,.514,.707),slate)
    box((6.184,0.,-.168),(.06,2.09,1.146),slate,.009)
    box((6.182,0.,.524),(.07,.195,.242),dark)
    box((6.184,0.,.716),(.06,1.36,.156),slate)
    box((6.51,0.,.484),(.066,.060,.559),dark,.01)
    for s in (-1,1):
        # Angled lower edge of each small sight aperture cut in the shield.
        edge=(SHIELD_X+.021,s*SHIELD_Y,SHIELD_LO+SHIELD_RISE*.5-.050)
        ob=box(edge,(.024,SHIELD_W+.042,.100),slate,.004)
        ob.rotation_euler.x=-s*math.atan2(SHIELD_RISE,SHIELD_W)
        rail=box((edge[0]+.004,edge[1],edge[2]+.048),(.026,SHIELD_W+.037,.017),dark,.003)
        rail.rotation_euler.x=ob.rotation_euler.x
    part('PANEL')
    box((6.446,0.,-.0045),(.308,.56,.491),grey,.005)
    box((6.545,0.,.260),(.388,.58,.051),dark,.015)
    box((6.632,0.,.285),(.092,.527,.079),grey,.006)
    for i in range(8):
        box((6.682,-.228+.065*i,.286),(.012,.049,.022),dark,.003)
        for j in range(2):
            if i in (2,5,6,7): continue
            u=-.234+.067*i
            disc((6.609,u,.108+.076*j),.030,.018,black)
            stick((6.619,u,.108+.076*j),(6.619,u-.017,.123+.076*j),.002,pearl)
    for i in range(10): box((6.612,.077+i*.017,.151),(.024,.012,.113),slate,.002)
    for s in (-1,1):
        hood=box(side(s,.288,side_top(.288)+.020,-.005),(.220,.583,.041),dark,.011,-s*CANT)
        hood.rotation_euler.x=s*math.atan2(P_OUTER-P_SHOULDER,P_WING)
    for i,p in enumerate(BROW_LIGHTS):
        s=(-1,1,0)[i]
        box((p[0]-.017,p[1],p[2]+.014),(.059,.226,.024),dark,.007)
        _area(col,col.name+'_LAMP_'+str(i),p,(6.596,.395*s,-.078),.23,.025,(.21,.29,.19)[i],(1,.394,.127))
    pad=_area(col,col.name+'_LAMP_trim',THROTTLE_LIGHT,HAND,.132,.048,.34,(1,.624,.342))
    pad.data.spread=radians(29)
    part('FLIGHT')
    for s in (-1,1):
        # Keep the space behind MACH clear.
        def board(u0,u1,z0,z1=None):
            t0,t1=(side_top(u0),side_top(u1)) if z1 is None else (z1,z1)
            v=[side(s,u,z,d) for d in (-.114,0) for u,z in
               ((u0,z0),(u1,z0),(u1,t1),(u0,t0))]
            f=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
            if s<0: f=[tuple(reversed(w)) for w in f]
            mesh('plating',v,f,(0,0,0),grey)
        if s<0: board(0.,P_WING,P_BOTTOM)
        else:
            a,b,c,d=MACH_RECT
            board(0.,a,P_BOTTOM)
            board(b,P_WING,P_BOTTOM)
            board(a,b,P_BOTTOM,c)
            board(a,b,d)
        box(side(s,.28,-.485,-.063),(.100,.572,.47),slate,.003,-s*CANT)
        box((PX-.05,s*(PED_Y+HALF)*.5,-.485),(.100,HALF-PED_Y,.470),slate)
        for u,z,r in ((.117,.047,.045),(.117,-.065,.045),(.26,.026,.062),(.26,-.116,.061),
                      (.403,.046,.045),(.403,-.067,.043),(.493,.100,.024),(.500,.022,.031)):
            if s==1 and (u,z)==(.117,-.065): continue
            n=(cos(CANT),-s*sin(CANT),0.)
            disc(side(s,u,z,.009),r+.007,.018,slate,n)
            disc(side(s,u,z,.019),r,.003,blue if u==.26 and z>0 else black,n)
            stick(side(s,u,z,.021),side(s,u+r*.4,z+r*.62,.021),.003,pearl)
        box(side(s,.032,-.009,.008),(.016,.035,.230),dark,.002,-s*CANT)
        for i in range(9):
            box(side(s,.071+.021*(i%3),-.147-(i//3)*.018,.009),(.009,.018,.013),slate,.001,-s*CANT)
    part('SCOPES')
    box((6.607,-.152,-.047),(.014,.204,.195),slate,.005)
    box((6.607,.10,-.081),(.014,.289,.281),slate,.005)
    disc(MAP-Vector((.004,0,0)),.138,.008,dark)
    disc(MAP,.124,.003,paint('map',(.278,.313,.297),.41,.03))
    disc(RADAR-Vector((.006,0,0)),.079,.011,dark)
    disc(RADAR,.069,.002,paint('radar',(.087,.015,.006),.23,.66))
    for r in (.014,.034,.056,.078,.098):
        a=min(1.02,math.asin(min(1.,.061/r)))
        line([RADAR+Vector((.0011,r*sin(a*i/20),r*cos(a*i/20)-.045)) for i in range(-20,21)],.00136,lamp)
    fan=put('fan',p=RADAR+Vector((.0012,0,-.045)))
    follow(stick(fan.location,fan.location+Vector((0,0,.079)),.003,lamp),fan)
    for j in range(8):
        fan.rotation_euler.x=(-1)**j*.81
        fan.keyframe_insert('rotation_euler',frame=1+j*SCAN_FRAMES)
    # Dim echoes behind the moving radial.
    for j in range(1,6):
        echo=paint('echo',(.95,.35,.035),.5,1.04*(1.-j/6)**2+.052)
        tail=put('echo',p=fan.location-Vector((.00013*j,0,0)))
        v=[(0.,0.,0.),(0.,-.0047,.079),(0.,.0047,.079)]
        follow(mesh('sector',v,[(0,1,2)],tail.location,echo),tail)
        for k in range(-1,8):
            tail.rotation_euler.x=(-1)**k*.81
            tail.keyframe_insert('rotation_euler',frame=1+k*SCAN_FRAMES+j*1.5)
    catch=paint('blue',(.107,.443,.94),.38,.8)
    glint=disc(RADAR_BLUE+Vector((.0018,0.,.003)),.025,.0003,catch)
    glint.scale.z=.179
    glint.rotation_euler.x=.108
    key(glint,1,glint.location.copy())
    key(glint,22,glint.location+Vector((0,.018,.006)))
    strength=catch.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
    for f,v in ((1,.95),(8,.87),(22,.19),(50,.16),(70,.13)):
        strength.default_value=v
        strength.keyframe_insert('default_value',frame=f)
    part('MACH')
    box(side(1,MACH_U,MACH_Z,.005),(.010,MACH_BOX,MACH_BOX),grey,.002,-CANT)
    disc(dial(0,0,-.0099),.051,.003,dark,MACH_N,96)
    dial_black=paint('dial',(.006,.007,.008),.75)
    dial_black.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.10
    disc(dial(0,0,-.0084),MACH_R+.0005,.001,dial_black,MACH_N,128)
    for i in range(46):
        val=.25+i*.05
        a=mach_angle(val)
        stick(needle_tip(val,.043,SCALE_D-.000235),needle_tip(val,.038 if i%5==0 else .0405,SCALE_D-.000235),.00047,pearl)
    for val in (.5,1.,1.5,2.):
        label(needle_tip(val,.033,-.00767),('%g'%val) if val!=.5 else '0.5',.007,pearl,True)
    label(dial(-.022,.008,-.00745),'2·0',.012,pearl,True)
    drum=put('wheel',p=dial(-.010,.008,-.023))
    for digit in range(3,8):
        a=(digit-5)*math.tau/10
        o=label(dial(-.010,.008+.017*sin(a),-.023+.017*cos(a)),str(digit),.0117,pearl,True)
        o.rotation_euler=(Matrix.Rotation(-a,3,MACH_RIGHT)@o.rotation_euler.to_matrix()).to_euler()
        follow(o,drum)
    for sign in (-1,1):
        box(dial(-.009,.008+sign*.0074,-.0046),(.0004,.009,.0057),dial_black,0.,-CANT)
    for (f0,v0),(f1,v1) in zip(MACH_VALUES,MACH_VALUES[1:]):
        for f in range(f0,f1):
            val=v0+(v1-v0)*(f-f0)/(f1-f0)
            a=(drum_reading(val)-2.05)*math.tau*10
            drum.rotation_euler=Matrix.Rotation(a,3,MACH_RIGHT).to_euler()
            drum.keyframe_insert('rotation_euler',frame=f)
    s3_action(drum)
    label(dial(.007,-.014,-.0076),'Mach',.006,pearl,True)
    pivot=put('pin',p=dial(0,0,NEEDLE_D))
    needle=paint('pointer',(.92,.91,.783),.36,.51)
    strip=((.00091,0.,NEEDLE_D),(.00043,.029,pointer_depth(.029)),(.00030,.037,pointer_depth(.037)))
    vs=[MACH_RIGHT*(s*w)+UP*r+MACH_N*(d-NEEDLE_D) for w,r,d in strip for s in (-1,1)]
    vs.append(UP*TIP_R+MACH_N*(TIP_D-NEEDLE_D))
    follow(mesh('pointer',vs,[(0,1,3,2),(2,3,5,4),(4,5,6)],pivot.location,needle),pivot)
    for f,v in MACH_VALUES:
        pivot.rotation_euler=Matrix.Rotation(-mach_angle(v),3,MACH_N).to_euler()
        pivot.keyframe_insert('rotation_euler',frame=f)
    s3_action(pivot)
    disc(dial(0,0,-.0041),.004,.002,black,MACH_N)
    for u in (-.046,.046):
        for v in (-.046,.046):
            disc(dial(u,v,-.008),.0035,.0025,silver,MACH_N)
    celadon=paint('celadon',(.262,.474,.433),.38)
    disc(dial(.045,-.040,-.005),.0075,.010,dark,MACH_N)
    disc(dial(.045,-.040,.005),.005,.013,celadon,MACH_N)
    # The pane is a single optically thin sheet. Let the actual hand and controls
    # show in the gloss rays and leave the figures legible through it.
    glass=paint('cover',(.05,.05,.05))
    nt=glass.node_tree
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.102
    tr=nt.nodes.new('ShaderNodeBsdfTransparent')
    gl=nt.nodes.new('ShaderNodeBsdfAnisotropic')
    gl.inputs['Roughness'].default_value=.027
    nt.links.new(tr.outputs[0],mix.inputs[1])
    nt.links.new(gl.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    n=128
    mesh('cover',[tuple(dial(.045*cos(math.tau*i/n),.045*sin(math.tau*i/n))) for i in range(n)],[tuple(range(n))],(0,0,0),glass)
    part('COLUMN')
    for s in (-1,1):
        p=Vector((YOKE_X,s*PILOT_Y,0.))
        box((YOKE_X-.143,s*PILOT_Y,FLOOR+.022),(.153,.142,.044),dark,.012)
        stick((YOKE_X-.143,s*PILOT_Y,FLOOR+.029),p+UP*YOKE_Z,.081,black)
        disc(p+UP*YOKE_Z,.058,.107,dark)
        for sign in (-1,1):
            pts=[p+Vector((0.,sign*y,z)) for y,z in HORN]
            for a,b in zip(pts,pts[1:]): stick(a,b,.038,black)
            box(pts[-2]+Vector((.020,0,0)),(.011,.026,.023),slate,.005)
    part('POWER')
    box((7.295,0.,(FLOOR+PED_Z)/2),(1.39,.464,PED_Z-FLOOR),slate,.017)
    box((PX+.014,0.,PED_Z+.0025),(.028,.464,.005),slate)
    box((7.188,0.,GATE_TOP-.018),(.351,.205,.036),slate,.006)
    for y in LEVER_Y:
        box((7.184,y,GATE_TOP+.001),(.165,.030,.002),grey)
        box((7.179,y,GATE_TOP+.002),(.146,.019,.001),black)
        box((7.179,y+.013,GATE_TOP+.002),(.146,.0018,.002),silver)
    bank=put('lever',p=POWER_PIVOT)
    for y in LEVER_Y:
        p=LEVER_TOP+Vector((0.,y,0.))
        follow(stick(p,POWER_PIVOT+Vector((0.,y,0.)),.017,silver),bank)
        follow(disc(p,.016,.033,black,(0,1,0)),bank)
    for f,t in POWER_KEYS:
        bank.rotation_euler.y=power_angle(t)
        bank.keyframe_insert('rotation_euler',frame=f)
    s3_action(bank)
    for x in (6.75,6.92,7.37,7.48,7.58):
        for y in (-.137,.137):
            box((x,y,-.239),(.076,.117,.038),dark,.006)
    part('CREW')
    for s in (-1,1):
        y=s*PILOT_Y
        box((SEAT_BACK_X,y,.007),(.125,.460,.760),dark,.052)
        box((SEAT[0],y,-.57),(.33,.36,.30),dark,.016)
        box((SEAT[0],y,-.36),(.475,.46,.12),slate,.045)
        body=put('shoulders')
        head=put('head')
        follow(box((7.456,y,.020),(.26,.405,.563),red,.098),body)
        follow(box((7.426,y,.303),(.175,.19,.054),cream,.024),head)
        follow(box((7.465,y,.435),(.218,.185,.259),hair,.086),head)
        for j in (-1,1):
            cup=disc((7.465,y+j*.108,.438),.068,.055,black,(0.,1.,0.))
            follow(cup,head)
            if not (s==-1 and j==1):
                follow(stick((7.47,y+j*.179,.234),(7.423,y+j*.220,-.106),.114,red),body)
                follow(stick((7.423,y+j*.220,-.106),(7.223,y+j*.169,-.116),.102,red),body)
        follow(box((7.496,y,.557),(.038,.218,.028),dark,.013),head)
        if s>0:
            for f,off in EAR_KEYS:
                key(head,f,off)
                key(body,max(1,f-4),off)
        else:
            for f,off in ((1,(0,0,0)),(14,(-.004,.004,-.005)),
                          (27,(-.019,.016,-.029)),(52,(-.017,.013,-.023))):
                key(head,f,off)
    part('REACH')
    upper=stick(SHOULDER,ELBOW,.125,red)
    lower=stick(ELBOW,WRIST,.081,red)
    def fit_bone(ob,start,end,rest,f):
        key(ob,f,(start+end)*.5)
        ob.rotation_euler=(end-start).to_track_quat('Z','Y').to_euler('XYZ',ob.rotation_euler)
        ob.keyframe_insert('rotation_euler',frame=f)
        ob.scale.z=(end-start).length/rest
        ob.keyframe_insert('scale',frame=f)
    for f,delta in HAND_KEYS:
        el=elbow_at(delta)
        fit_bone(upper,SHOULDER,el,(ELBOW-SHOULDER).length,f)
        fit_bone(lower,el,WRIST+Vector(delta),(ELBOW-WRIST).length,f)
    s3_action(upper)
    s3_action(lower)
    palm=put('thrust',p=HAND)
    follow(stick(WRIST,WRIST+Vector((-.042,.011,-.013)),.067,cream),palm)
    follow(box((7.207,-.005,-.102),(.129,.096,.047),skin,.021),palm)
    for i,y in enumerate(FINGER_Y):
        knuckle=HAND+Vector((.002*(i-1)**2,y-HAND.y,.004*sin(i*1.7)))
        joint=knuckle+Vector((.006,0.,-.014))
        tip=cap_touch(y,math.pi/2)
        tip.x-=.009
        tip.z=HAND.z-PAD_DROP[i]
        follow(stick(knuckle,knuckle+Vector((.067,.004,.005)),.022,skin),palm)
        follow(stick(knuckle,joint,.020,skin),palm)
        digit=stick(joint,tip,.0178,skin)
        follow(digit,palm)
        v=tip-joint
        for f,angle in ((1,.0),(26,.005),(37,.062),(45,.43),(58,.91),(80,.73)):
            distal=joint+Matrix.Rotation(angle*(1.-i*.055),3,'Y') @ v
            fit_bone(digit,joint-HAND,distal-HAND,v.length,f)
        s3_action(digit)
    follow(stick((7.218,-.040,-.090),(7.158,-.064,-.114),.026,skin),palm)
    for f,delta in HAND_KEYS:
        key(palm,f,HAND+Vector(delta))
    s3_action(palm)
    part('STATION')
    box((8.8375,1.028,-.103),(1.685,.16,1.19),grey,.015)
    box((8.80,-1.06,-.042),(1.61,.122,1.23),slate,.016)
    box((8.4425,.6615,-.003),(.655,.573,.036),slate,.009)
    box((8.47,-.051,-.573),(.269,.252,.294),slate,.018)
    box((8.47,-.051,-.372),(.436,.442,.108),dark,.029)
    box((8.468,-.262,.010),(.420,.09,.804),dark,.043)
    _area(col,col.name+'_LAMP_log',DESK_LAMP,NOTE,.13,.056,1.6,(1,.61,.32))
    part('LOG')
    # Thin stack on shelf. A folded-back triangle keeps the live corner in view.
    box(sheet(-.012,-.003,-.00105),(.269,.185,.00030),cream,.00012,LOG_A+.068)
    violet=paint('carbon',(.207,.144,.212))
    box(sheet(-.0004,.001,-.00079),(.215,.15,.00018),violet,.00007,LOG_A-.008)
    box(sheet(0,0,-.00054),(LOG_W,LOG_H,.00036),paper,.00013,LOG_A)
    a,b=CURL
    c=.036
    pts=[sheet(a,-b),sheet(-a,-b),sheet(-a,b),sheet(a+c,b),sheet(a,b-c),sheet(a,b)]
    leaf=mesh('fold',pts,[(0,1,2,3,4),(4,3,5)],(0,0,0),paper)
    leaf.shape_key_add(name='Flat')
    lifted=leaf.shape_key_add(name='Lift')
    lifted.data[5].co=sheet(a+.003,b-.003,.016)
    for f,w in ((1,.14),(32,.22),(45,.60),(54,1.),(66,.57),(76,.58)):
        lifted.value=w
        lifted.keyframe_insert('value',frame=f)
    rule=paint('rule',(.212,.276,.279))
    for i in range(-6,5):
        box(sheet(.006,(i+.5)*.012,.00003),(.177,.00022,.000025),rule,0.,LOG_A)
    for u in (-.082,-.058,-.022,.018,.046,.081,.094):
        box(sheet(u,-.006,.000021),(.00026,.120,.000029),rule,0.,LOG_A)
    for i in range(10):
        v=(4-i)*.012
        label(sheet(-.040,v,.000045),'10 %02d'%(46+i),.0053,ink)
        label(sheet(-.067,v,.000045),'096',.005,ink)
    for paths in (((-12,0),(-6,0)),((-9,3),(-9,-3)),((-.3,4),(-4,-1.2),(3,-1)),
                  ((1.2,2.5),(1,-3.9)),((10.8,1),(10.2,1.4),(9.2,1.6),(8.2,1.3),(7.6,.8),(7.6,.28),(8.1,-.1),(9.6,-.65),(10.55,-1.10),(10.8,-1.7),(10.5,-2.4),(9.5,-2.9),(8.7,-3.0),(7.6,-2.8),(7.3,-2.4))):
        line([sheet((x+y*.13)*.001,y*.001,.000095) for x,y in paths],.000277,ink)
    for i in range(1,4):
        line([sheet(u+i*.00019,v+.012*i,.000098) for u,v in
              ((.018,-.0006),(.020,-.0021),(.024+i*.0003,.0023))],.00021,ink)
    part('PENCIL')
    pt=put('tip',p=sheet(*PENCIL_KEYS[0][1:]))
    def local(d): return pt.location+Vector(d)
    end=Vector((.088,-.051,.106))
    follow(stick(local(end*.098),local(end),.0068,paint('pencil',(.101,.156,.121))),pt)
    def nib(lo,hi,r0,r1,m):
        v=[(r*cos(i*math.tau/12),r*sin(i*math.tau/12),h*end.length)
            for r,h in ((r0,lo),(r1,hi)) for i in range(12)]
        f=[(i,(i+1)%12,(i+1)%12+12,i+12) for i in range(12)]
        f.append(tuple(reversed(range(12))))
        ob=mesh('wood',v,f,pt.location,m)
        ob.rotation_euler=end.to_track_quat('Z','Y').to_euler()
        follow(ob,pt)
    nib(.014,.098,.00068,.00338,skin)
    nib(0.,.015,.00019,.00070,ink)
    index=stick(local((.017,-.006,.023)),local((.088,.003,.047)),.021,skin)
    follow(index,pt)
    p0=index.location.copy()
    for f,d in ((1,0.),(12,-.0016),(33,-.0021),(43,-.0019),(55,.0005),(69,.0014)):
        key(index,f,p0+Vector((d,0.,d*.5)))
    follow(stick(local((.019,-.024,.015)),local((.088,-.055,.031)),.026,skin),pt)
    follow(box(local((.098,-.051,.036)),(.095,.073,.057),skin,.027),pt)
    follow(stick(local((.132,-.071,.04)),local((.163,-.114,.045)),.066,cream),pt)
    cuff=Vector((.155,-.114,.047))
    sleeve=stick(local(cuff),ENGINEER_ELBOW,.093,red)
    forearm_length=(local(cuff)-ENGINEER_ELBOW).length
    for f,u,v,h in PENCIL_KEYS: key(pt,f,sheet(u,v,h))
    for f,a in ((1,-.021),(16,-.017),(34,.004),(45,.001),(58,.049),(70,.060)):
        pt.rotation_euler.z=a
        pt.keyframe_insert('rotation_euler',frame=f)
    for f,u,v,h in PENCIL_KEYS:
        a=pt.animation_data.action.fcurves.find('rotation_euler', index=2).evaluate(f)
        wrist=sheet(u,v,h)+Matrix.Rotation(a,3,'Z') @ cuff
        fit_bone(sleeve,wrist,ENGINEER_ELBOW,forearm_length,f)
    part('LIFE')
    path=[EAR,(7.44,.365,.239),(7.373,.298,.071),LEAD_LOW,(7.238,.207,.064),
          (7.161,.197,.212),(7.097,.215,.472),JACK]
    cord=bpy.data.curves.new('lead','CURVE')
    cord.dimensions='3D'
    cord.bevel_depth=.0041
    cord.bevel_resolution=2
    sp=cord.splines.new('BEZIER')
    sp.bezier_points.add(len(path)-1)
    for i,(point,p) in enumerate(zip(sp.bezier_points,path)):
        point.co=p
        point.handle_left_type=point.handle_right_type='AUTO'
    put('lead',cord,mat=dark)
    # Each key poses the complete spline, including the auto tangents.
    for (f,off),sag in zip(EAR_KEYS,(.018,-.010,.004,-.003,0.)):
        for i,(point,p) in enumerate(zip(sp.bezier_points,path)):
            offset=Vector(off)*(1.-i/7)
            offset.y+=sin(i*math.pi/7)*sag
            point.co=Vector(p)+offset
        for point in sp.bezier_points:
            for channel in ('co','handle_left','handle_right'):
                point.keyframe_insert(channel,frame=f)
    part('AIR')
    # Match the film's high-air palette in the glass. The atmospheric box
    # stands in for AIR and is deleted with its proxy, the world is plain.
    sky=shared.horizon(prefix='PROXY_AIR',rotation=SKY_ROT.to_euler(),
                       phase='entry',partial=1.,altitude=ALTITUDE,gain=.64)
    rim=bpy.data.materials['PROXY_AIR.rim'].node_tree
    for f,gain,drift in ((1,.64,0.),(70,.54,.009),(216,.47,.028)):
        for name,strength in (('Gain',gain),('Drift',drift)):
            output=rim.nodes[name].outputs[0]
            output.default_value=strength
            output.keyframe_insert('default_value',frame=f)
    for ob in [sky,*sky.children]:
        for owner in list(ob.users_collection): owner.objects.unlink(ob)
        col.objects.link(ob)
