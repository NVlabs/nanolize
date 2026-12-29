"""C | The last white cloud. One stationary aircraft in a translating atmosphere.
Blender 4.5. Cameras, weather and contracts use world ENU. Aircraft fittings are LOCAL.
This file builds the one shared jet.
"""
import math
from math import sin, cos, radians
import bpy
from mathutils import Vector, Euler, Matrix
import shared

# Film f728..1118. Local 1-based frames. ENTRY[sid] + f = C frame.
FPS = 24
FIRST_FILM = 728
FRAMES = dict(S1=112, S2=84, S3=84, S4=111)
ENTRY = dict(S1=0, S2=112, S3=196, S4=280)
BEATS = (1,15,29,43,57,71,85,99,113,127,141,155,169,183,197,211,
         225,239,253,267,281,295,309,323,337,350,364,378)
LOCATION = (26.6, -15.6)
HEADING, PITCH, GROUND_SPEED, CLIMB_RATE = 180., 6., 350., 18.
SUN_AZ, SUN_EL = 86., 52.
SUN_VECTOR = Vector((sin(radians(SUN_AZ))*cos(radians(SUN_EL)),
                     cos(radians(SUN_AZ))*cos(radians(SUN_EL)),sin(radians(SUN_EL))))
ALTITUDE, ICE_TOP, TOP_FRAME = 10400., 10500., 323
EARTH_R = shared.EARTH_RADIUS
HORIZON_M = math.sqrt(ALTITUDE*(2*EARTH_R+ALTITUDE))
DIP_DEG = math.degrees(math.acos(EARTH_R/(EARTH_R+ALTITUDE)))
SEA_Z = -ICE_TOP
FAR_CLIP = 1100000.
DRIFT = Vector((0.,GROUND_SPEED,-CLIMB_RATE)) / FPS
AIR_TILT = -math.atan2(CLIMB_RATE,GROUND_SPEED)  # radians around world X, +Y edge follows relative flow
# Cues on the scene clock. These are centres of events, not hard in/out frames.
CUES = dict(first_shred=29, broken_light=43, red=57, second_shred=85,
            load=127, ease=141, calm=169, gap=183, point=225, last_shade=253,
            milk=281, skim=309, curl=323, blue=337, clear=350)
# Approximate clear cones from the original layouts. Keep general bearings through camera changes.
# (azimuth degrees clockwise from north, half-angle, depression range below level)
GAPS = dict(S1=(120,10,(5,15)), S2=(116,14,(4,13)), S3=(133,10,(34,44)),
            S4=(55,11,(26,36))) # S4 upper right corner in the last bar only
# Atmosphere coordinates at C323. The route passes through Y=0, Z=0 then.
# At ANY frame c, local air point encounter(c, world_point) passes through world_point.
def encounter(c, world_point=(0,0,0)):
    return Vector(world_point) - (c-TOP_FRAME)*DRIFT
def air():
    return bpy.data.objects['BASE_AIR']
def world_at(c, local_air):
    return Vector(local_air)+(c-TOP_FRAME)*DRIFT
def altitude(c):
    return ICE_TOP+(c-TOP_FRAME)*(CLIMB_RATE/FPS)
def sag(x,y):
    return math.sqrt(max(0,EARTH_R**2-x*x-y*y))-EARTH_R

# Shared rig. The box ownership chart is for BASE_AIR local metres or BASE_001 local metres.
AIR_BOX = {
 'SEA': ((-400000,-400000,-38000),(400000,400000,-10495)),
 'DUST': ((20000,-235000,-10200),(235000,235000,-5400)),
 'BANK': ((2200,-76000,-3800),(87000,76000,45)),
 'SHELF': ((150,-5400,-940),(2200,8000,30)),
 'BREAK': ((-145,670,-370),(150,5100,25)),
 'LIFE': ((-145,-650,-115),(150,670,38)),
}
# Pilot positions for crest heights, masks, view cones. +X is port.
NEAR_EDGE, MID_EDGE, LAST_EDGE = 150., 2200., 670.
DUST_START, DUST_TOP = 20000., -5400.
# Shapes in high ice are a reconstruction. Use this common lean to line up the breaks.
def shelf_phase(x,y):
    return y + .31*x + 119*sin(.0017*x+.00056*y)
def air_box_centre(id):
    a,b=AIR_BOX[id]
    return (Vector(a)+Vector(b))*.5

JET_PREFIX = 'BASE_001'
JET_ROT = (0.,radians(PITCH),radians(-90.-HEADING))
JET_POS = (0.,0.,0.)
JET_MATRIX = Euler(JET_ROT).to_matrix()
def world(local):
    return JET_MATRIX @ Vector(local) + Vector(JET_POS)
def aircraft(worldpos):
    return JET_MATRIX.transposed() @ (Vector(worldpos)-Vector(JET_POS))
def part(tag, side=None):
    """base.part('HighLight',1) for starboard, -1 for port. For wing use part('Port.Ogive')."""
    return bpy.data.objects[JET_PREFIX+'.'+tag+('.001' if side==1 else '')]
def jet():
    return part('F-WTSS')
LENGTH, SPAN, DIAMETER = shared.LENGTH,shared.SPAN,shared.DIAMETER
PROBE, NOSE_JOINT = shared.PROBE,shared.NOSE_JOINT
TRACK_BOW, TRANSVERSE = 2.16,5.036
TRACK_BACK = ((5.50,1.14),(6.12,1.151),(6.44,.736),(6.55,.548),(6.25,.13),(6.34,0.))
TAPS = ((4.809,.635),(3.41,1.402))
# Lacquer just inside the aft return and just forward of the transverse split.
# Stations and crown angles for skin(x,t), well inside the close lens throughout.
PIT_CENTRES = ((6.44,.45),(5.01,.37))
HIGH = ((5.134,.118),(6.141,.139),(6.276,.616),(5.175,.674))
SLIDING = ((6.542,.731),(7.132,.748),(7.05,1.126),(6.294,1.141))
AFT = ((7.274,.754),(7.54,.776),(7.93,1.095),(7.184,1.124))
PANE_CORNERS = {'HighLight':HIGH,'SlidingLight':SLIDING,'AftLight':AFT}
PANE_D, SEAL_R, RIM_R = .007,.016,.004
VISOR_X = (5.060,6.370)
VISOR_T = (.047,.765) # each side, except outside chevron
STRAKE_X = (5.89,6.45,7.22,7.92)   # cheek strake
STRAKE_EXT = (0.,.115,.213,.229)
DOOR = (11.5,.234,.95,1.80)
CHEEK_LATCHES = ((7.63,-.82),(9.57,-.94),(10.70,-.863),(11.47,-.972))
HULL_LATCH = (46.7,.46)
STRIPE_RAKE = .33
STRIPE_X, STRIPE_H, WINDOW_Z = (12.22,45.06),shared.STRIPE_H,shared.WINDOW_Z
WINDOW_X, PLUGS, CROWN_X = shared.WINDOW_X,shared.PLUGS,shared.CROWN_X
WINDOW_W, WINDOW_H, WINDOW_R = shared.WINDOW_W, shared.WINDOW_H, shared.WINDOW_R
CROWN_LIDS = (39.13,40.19)
FRAME_PITCH = .533
FIN_BANDS = (3,7,24,7,3)
FIN_TARGET = (51.664,6.553,.646,.644)
TITLE_X = (8.123,10.881)
BLADE_STATIONS = ((16.,1),(23.,1),(23.,-1))
WING_REG = shared._WING_REG
WING_AREA = 358.25
CROWN_D = shared.PORT_D
TAIL_Z = .61
PROBE_Z = -.911
ELEVON_X = shared._WING_HINGE
ELEVON_Y = ((.70,4.182),(7.018,9.59),(9.61,11.703))
PIPES = shared._WING_PIPES
wing_z,wing_le,wing_te = shared._wing_z,shared._wing_le,shared._wing_te
PLANE_BOX = {
 'VISOR': ((5.06,-.80,.28),(6.37,.80,.91)),
 'SLIDER': ((-1.01,-1.16,-1.36),(6.56,1.16,.91)),
 'CHEEK': ((5.88,-1.51,-1.45),(12.22,1.51,1.41)),
 'HULL': ((12.16,-1.51,-1.76),(56.31,1.51,7.06)),
 'WING': ((15.38,-12.86,-2.85),(47.90,12.86,.12)),
}
def skin(x,t,d=0.):
    """Angle in radians from the crown, positive to starboard. Radial offset d in metres."""
    w,k,h=shared._hermite(shared._BODY,x)
    return Vector((x,(w+d)*sin(t),(k+h)*.5+((h-k)*.5+d)*cos(t)))
def side_skin(x,z,s=1,d=0.):
    w,k,h=shared._hermite(shared._BODY,x)
    return Vector((x,s*(d+w*math.sqrt(max(.0,1-((2*z-k-h)/(h-k))**2))),z))
def pane_uv(tag,s,u,v,d=PANE_D,rounded=True):
    """Exact shared.py surface. u fore to aft, v top to bottom, both [0,1]."""
    if rounded and (v<.1 or v>.9):
        k=.060*(1-math.sqrt(max(0,1-((abs(v-.5)-.4)*10)**2)))
        u=k+(1-2*k)*u
    a,c,e,g=PANE_CORNERS[tag]
    x,t=[(1-v)*((1-u)*a[j]+u*c[j])+v*((1-u)*g[j]+u*e[j]) for j in range(2)]
    if tag=='HighLight':
        return skin(x,s*t,d)
    z=.196+.020*(x-6.294)
    top=.545+.072*(x-6.294)
    return side_skin(x,z+(top-z)*(1-v),s,d)
def high(s,u=.5,v=.5,d=PANE_D):
    return pane_uv('HighLight',s,u,v,d)
HERO_POINT = world(high(1))
# One welded monocoque. These separate, initially identical, materials are editable by owner.
SLIDER_END, CHEEK_END = 5.5+22*2.5/52, 12+1/6
def paint(owner):
    return bpy.data.materials['BASE_'+owner+'_white']

# Cameras in world metres, 36 mm gate. Time fraction, eye, aim, roll in degrees.
SUBJECT = {'S1':world(side_skin(26,WINDOW_Z,1,.003)), 'S2':world((44.8,-9.4,wing_z(44.8,9.4))),
           'S3':HERO_POINT, 'S4':HERO_POINT}
CAM_ZONE = {
 'S1': ((-101,61,6.5),(-85,76,17.4)),
 'S2': ((.33,48.4,-2.95),(2.6,51.6,-.25)),
 'S3': ((-18.5,11.3,12.35),(-10.31,17.1,18.5)),
 'S4': ((-2.5,2.6,1.10),(-.25,5.6,3.10)),
}
LENS_MM = dict(S1=51,S2=28,S3=44,S4=40)
FSTOP = dict(S1=6.3,S2=8.,S3=5.6,S4=7.1)
CAM_PATH = {
 'S1': ((0,(-98,73,9.5),(-1.3,26.2,-1.97),0),
        (.55,(-92,68,11.9),(-1.,27.65,-2.55),0),
        (1,(-88,64,14.4),(0,28.3,-2.65),0)),
 'S2': ((0,(.631,49.73,-1.64),(10.17,43.02,-4.69),-.04),
        (.45,(.650,49.70,-1.62),(10.12,43.35,-4.43),-.23),
        (1,(.668,49.66,-1.596),(10.06,44.01,-4.05),-.11)),
 'S3': ((0,(-15.85,14.1,15.16),(-.24,6.40,-.36),1),
        (.52,(-14.2,14.22,15.47),(-.26,6.38,-.45),.5),
        (1,(-12.81,14.29,15.7),(-.28,6.02,-.34),0)),
 'S4': ((0,(-1.78,3.39,2.22),(-.055,5.61,-.172),-6),
        (.57,(-1.51,3.66,2.06),(-.102,5.63,-.12),-4.5),
        (1,(-1.169,3.82,1.99),(-.2312,5.587,-.0317),-3.5)),
}
def _spline(keys,t):
    # Continuous velocity, finite handles beyond the cut.
    i=1
    while i<len(keys)-1 and keys[i][0]<t:i+=1
    a,c=keys[i-1],keys[i]
    p,q=keys[max(0,i-2)],keys[min(len(keys)-1,i+1)]
    dt=c[0]-a[0]
    u=(t-a[0])/dt
    def flatten(k):
        return (*k[1],*k[2],k[3])
    out=[]
    for before,l,r,after in zip(*map(flatten,(p,a,c,q))):
        m=.82*(r-before)*dt/(c[0]-p[0])
        n=.82*(after-l)*dt/(q[0]-a[0])
        out.append(l+(r-l)*u*u*(3-2*u)+u*(u-1)*((m+n)*u-m))
    return Vector(out[:3]),Vector(out[3:6]),out[6]
def camera_sample(sid,frame):
    return _spline(CAM_PATH[sid],(frame-1)/(FRAMES[sid]-1))
def optic(eye,aim,roll):
    return (aim-eye).to_track_quat('-Z','Y').to_matrix() @ Matrix.Rotation(radians(roll),3,'Z')

def sight(sid,f,u=.5,v=.5):
    """Reference camera, LOCAL shot frame f, frame fractions from TOP LEFT. World origin and ray."""
    eye,aim,roll=camera_sample(sid,f)
    offset=Vector((36*(u-.5),20.25*(.5-v),-LENS_MM[sid]))
    return eye,(optic(eye,aim,roll) @ offset).normalized()

def screen_anchor(sid,f,u,v,x):
    """Point in air() space on a sightline, at a given east coordinate x. For baseline layout."""
    eye,ray=sight(sid,f,u,v)
    distance=(x-eye.x)/ray.x
    if distance<=0: raise ValueError('plane is behind this camera')
    return encounter(ENTRY[sid]+f,eye+distance*ray)

def high_reflection(sid,f,s=1,u=.5,v=.5):
    """World point and approximate reflected ray from shared glass, prior to VISOR detailing.
    Stay off the rounded corners. Use encounter(ENTRY[sid]+f,point+range_m*ray) in air().
    """
    def normal(a,b):
        du=high(s,a+.001,b)-high(s,a-.001,b)
        dv=high(s,a,b+.001)-high(s,a,b-.001)
        return JET_MATRIX @ (du.cross(dv)*s).normalized()
    point=world(high(s,u,v))
    n=(normal(.5,.5)+normal(u,v)).normalized()
    eye,aim,roll=camera_sample(sid,f)
    return point,(point-eye).normalized().reflect(n)

def action_curves(action,slot=None):
    """All curves, including shape keys and object tracks sharing a 4.5 Action."""
    if action.is_action_layered:
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    if slot is None or bag.slot==slot:
                        yield from bag.fcurves
    else:
        yield from action.fcurves

def linear(id_block):
    anim=id_block.animation_data
    for fc in action_curves(anim.action,anim.action_slot):
        for k in fc.keyframe_points:
            k.interpolation='LINEAR'
        fc.extrapolation='LINEAR'
def _camera(sc,sid):
    name='CAM_'+sid
    cam=bpy.data.cameras.new(name)
    ob=bpy.data.objects.new(name,cam)
    sc.collection.objects.link(ob)
    cam.lens=LENS_MM[sid]
    cam.sensor_width=36
    cam.sensor_fit='HORIZONTAL'
    cam.clip_start=.035
    cam.clip_end=FAR_CLIP
    cam.dof.use_dof=True
    cam.dof.aperture_fstop=FSTOP[sid]
    cam.dof.aperture_blades=8
    for f in range(1,FRAMES[sid]+1):
        eye,aim,roll=camera_sample(sid,f)
        ob.location=eye
        rotation=optic(eye,aim,roll)
        ob.rotation_euler=rotation.to_euler('XYZ',ob.rotation_euler)
        cam.dof.focus_distance=(SUBJECT[sid]-eye).dot((aim-eye).normalized())
        ob.keyframe_insert('location',frame=f)
        ob.keyframe_insert('rotation_euler',frame=f)
        cam.dof.keyframe_insert('focus_distance',frame=f)
    linear(ob)
    linear(cam)
    return ob

def flight_keys(id_block):
    """Optional. Mark a whole Action keyed in C frames *after* keying it.
    Pass the object, shape-key Key datablock, or shader node_tree. Call during build.
    setup_shot retimes its ordinary keys once at assembly. No code needed by the farm.
    All slots in one Action must share a clock. Do not mark cameras, the
    supplied air rig or actions in shot-local frames.
    """
    action=id_block.animation_data.action
    action['C_offset']=0
    return action

def _retime(offset):
    for action in bpy.data.actions:
        if 'C_offset' not in action: continue
        delta=int(action['C_offset'])-offset
        if delta==0: continue
        for fc in action_curves(action):
            for k in fc.keyframe_points:
                left,co,right=k.handle_left.copy(),k.co.copy(),k.handle_right.copy()
                k.co=(co.x+delta,co.y)
                k.handle_left=(left.x+delta,left.y)
                k.handle_right=(right.x+delta,right.y)
            fc.update()
        action['C_offset']=offset
        action.update_tag()

def _rig(sc):
    phase=bpy.data.objects.new('BASE_CUT',None)
    sc.collection.objects.link(phase)
    drift=bpy.data.objects.new('BASE_AIR',None)
    sc.collection.objects.link(drift)
    drift.parent=phase
    for f in (-1,220):
        drift.location=(f-TOP_FRAME)*DRIFT
        drift.keyframe_insert('location',frame=f)
    linear(drift)
    c=bpy.data.collections.new('BASE_AIRCRAFT')
    sc.collection.children.link(c)
    shared.concorde(position=JET_POS,rotation=JET_ROT,prefix=JET_PREFIX,
                    state='climb',lights=False,reheat=False)
    for ob in list(bpy.data.objects):
        if ob.name.startswith(JET_PREFIX+'.'):
            for col in list(ob.users_collection):
                col.objects.unlink(ob)
            c.objects.link(ob)
    skinmat=part('Monocoque').data
    for owner in ('SLIDER','CHEEK','HULL'):
        mat=skinmat.materials[0].copy()
        mat.name='BASE_'+owner+'_white'
        skinmat.materials.append(mat)
    for f in skinmat.polygons:
        x=f.center.x
        f.material_index=1 if x<SLIDER_END else (2 if x<CHEEK_END else 3)
    # Give the two high panes their own, optically stronger, starting finish.
    # VISOR owns and may replace these slots. No time-dependent code.
    for side in (-1,1):
        m=shared.finish('glass','BASE_High'+('P' if side<0 else 'S'))
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Metallic'].default_value=.29
        p.inputs['IOR'].default_value=1.72
        p.inputs['Specular IOR Level'].default_value=.88
        p.inputs['Roughness'].default_value=.047
        p.inputs['Coat Weight'].default_value=.85
        p.inputs['Coat Roughness'].default_value=.074
        p.inputs['Base Color'].default_value=(.024,.068,.124,1.)
        # Block in the second, bluer return from the laminate. Follow reflected
        # altitude so the change of angle carries it over the glass into the cut.
        t=m.node_tree
        co=t.nodes.new('ShaderNodeTexCoord')
        co.location=(-945,350)
        sep=t.nodes.new('ShaderNodeSeparateXYZ')
        sep.location=(-725,350)
        t.links.new(co.outputs['Reflection'],sep.inputs[0])
        glass=t.nodes.new('ShaderNodeValToRGB')
        glass.location=(-520,350)
        glass.label='High sky through laminate'
        a,b=glass.color_ramp.elements
        a.position=.43
        a.color=(.024,.068,.124,1.)
        b.position=.93
        b.color=(.014,.032,.063,1.)
        glass.color_ramp.elements.new(.705).color=(.118,.26,.435,1.)
        glass.color_ramp.interpolation='EASE'
        t.links.new(sep.outputs['Z'],glass.inputs[0])
        t.links.new(glass.outputs[0],p.inputs['Base Color'])
        part('HighLight',side).data.materials[0]=m
    bpy.context.view_layer.update()

def _settings(sc):
    r=sc.render
    sc.render.engine='CYCLES'
    sc.cycles.device='GPU'
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.012
    sc.cycles.max_bounces=7
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=3
    sc.cycles.volume_bounces=3
    sc.cycles.transparent_max_bounces=24
    r.resolution_x,r.resolution_y,r.resolution_percentage=3840,2160,100
    r.fps,r.fps_base=FPS,1.
    r.compositor_device='CPU'
    r.use_motion_blur=True
    r.motion_blur_shutter=.5
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=.46
    sc.unit_settings.system='METRIC'
    # SKY_SUN is the one temporary key. sky.daylight replaces both the world and this lamp.
    import sky
    sky.daylight(sc,SUN_EL,SUN_AZ,altitude_m=ALTITUDE,sun_scale=.66,
                 sky_scale=2.70,turbidity=1.00,sun_disc=False)

def setup_shot(shot_id):
    sid=shot_id.upper()
    sc=bpy.context.scene
    sc.frame_start,sc.frame_end=1,FRAMES[sid]
    sc.camera=bpy.data.objects['CAM_'+sid]
    bpy.data.objects['BASE_CUT'].location=ENTRY[sid]*DRIFT
    _block_trim()
    _retime(ENTRY[sid])
    sc['C_first']=1+ENTRY[sid]
    sc.frame_set(1)
    bpy.context.view_layer.update()

def build_base():
    sc=bpy.context.scene
    _settings(sc)
    _rig(sc)
    for sid in FRAMES:
        _camera(sc,sid)
    _blockout(sc)
    sc.camera=bpy.data.objects['CAM_S1']
    sc.frame_start=1
    sc.frame_end=FRAMES['S1']
    sc.frame_set(1)
    bpy.context.view_layer.update()

# Below this line: disposable volume guides and stand-ins only.
def _block_trim():
    # Only for the blockout. The WING builder sees pristine pivots. If it loads,
    # build.py removes PROXY_WING before setup_shot and no stand-in keys are made.
    if not bpy.data.collections.get('PROXY_WING'): return
    for side in ('Port.','Starboard.'):
        _block_flex(side)
        for j in range(1,4):
            o=part(side+'Elevon'+str(j))
            if o.animation_data is not None: continue
            for f,a in ((0,-.42),(100,-.58),(114,-.93),(127,-2.1),
                        (141,-.39),(150,-.54),(169,-.36),(392,-.32)):
                o.rotation_euler[1]=radians(a*(.80+.08*j))
                o.keyframe_insert('rotation_euler',index=1,frame=f)
            flight_keys(o)

def _block_flex(side):
    # Guide the cameras through the load change. Only used while PROXY_WING
    # exists. Keep the nacelles fixed and deform the markings with the skin.
    cue=((1,.0),(90,.02),(113,.16),(127,.90),(134,.58),(141,.14),
         (145,-.10),(149,.073),(153,-.046),(157,.027),(161,-.014),
         (165,.006),(169,.0),(392,.0))
    root_inverse=jet().matrix_world.inverted()
    parts=('Ogive','WingReg','Skin.seam','Skin.steel','Skin.alloy',
           'HingeSeal','Elevon2','Elevon3','Tip','Nav','NavSeat')
    def bend(y):
        return .048*max(0.,(abs(y)-7.10)/(12.78-7.10))**2
    for name in parts:
        ob=part(side+name)
        if ob.type!='MESH' or ob.data.shape_keys: continue
        matrix=root_inverse@ob.matrix_world
        up=matrix.to_3x3().inverted()@Vector((0.,0.,1.))
        ob.shape_key_add(name='Basis')
        key=ob.shape_key_add(name='PROXY_WING_flex',from_mix=False)
        key.slider_min=-1.
        for v in key.data:
            y=(matrix@v.co).y
            if abs(y)>7.10:
                v.co+=up*bend(y)
        for c,val in cue:
            key.value=val
            key.keyframe_insert('value',frame=c)
        flight_keys(ob.data.shape_keys)
    for n in (2,3):
        for suffix in ('','.001'):
            ob=part(side+'TrimJoint'+str(n)+suffix)
            if ob.animation_data is not None: continue
            travel=bend(sum(ELEVON_Y[n-1])*.5)
            for c,val in cue:
                ob.location.z=travel*val
                ob.keyframe_insert('location',index=2,frame=c)
            flight_keys(ob)

def _box(c,tag,loc,dims,mat,parent=None,rot=(0,0,0)):
    name=c.name+'_'+tag
    verts=[(i*dims[0]/2,j*dims[1]/2,k*dims[2]/2) for k in (-1,1)
           for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    faces=[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    ob=bpy.data.objects.new(name,mesh)
    c.objects.link(ob)
    ob.location=loc
    ob.parent=parent
    ob.rotation_euler=rot
    mesh.materials.append(mat)
    return ob
def _solid(name,col,rough=.45):
    m=bpy.data.materials.new('PROXY_'+name)
    m.diffuse_color=(*col,1)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough
    return m
class _Guide:
    """Just a few alpha-shaped faces on boxes to preview the lines of sight."""
    def __init__(self,name):
        self.mat=bpy.data.materials.new('PROXY_'+name)
        self.mat.use_nodes=True
        self.t=self.mat.node_tree
        self.t.nodes.clear()
        self.xyz=self.node('TexCoord').outputs['Generated']
        self.x,self.y,self.z=self.node('SeparateXYZ',self.xyz).outputs
    def node(self,kind,*values,**kw):
        n=self.t.nodes.new('ShaderNode'+kind)
        for k,v in kw.items():
            setattr(n,k,v)
        for i,v in enumerate(values):
            if v is None: continue
            if hasattr(v,'node'): self.t.links.new(v,n.inputs[i])
            else: n.inputs[i].default_value=v
        return n
    def math(self,op,*values):
        return self.node('Math',*values,operation=op).outputs[0]
    def ramp(self,x,lo,hi,a,b):
        return self.node('MapRange',x,lo,hi,a,b,interpolation_type='SMOOTHERSTEP').outputs[0]
    def mist(self,col,alpha,bright):
        rgba=(*col,1.)
        ice=self.node('Emission',rgba,bright).outputs[0]
        mix=self.node('MixShader',alpha,self.node('BsdfTransparent').outputs[0],ice)
        self.node('OutputMaterial',mix.outputs[0])
        self.mat.cycles.emission_sampling='NONE'
        return self.mat
def _ice(name,col,opacity,glow=.55,grain=4.,top=False,sand=False):
    b=_Guide(name)
    def centred(x,r=1.):return b.math('MULTIPLY',b.math('SUBTRACT',x,.5),r)
    a,h=(b.x,b.y) if top else (b.y,b.z)
    mask=b.math('LESS_THAN',b.z if top else b.x,.00001)
    # The witness is one face, not six strips. All edges fade before the cut.
    pos=b.node('CombineXYZ',centred(a,2.7),centred(h,.50 if sand else 1.),.75).outputs[0]
    noise=b.node('TexNoise',pos,None,grain,5.,.6).outputs[0]
    dist=b.node('VectorMath',b.node('CombineXYZ',centred(a,1.),centred(h,1.),0.).outputs[0],
                operation='LENGTH').outputs[1]
    falloff=b.ramp(dist,.14,.49,1.,0.)
    shape=b.math('ADD',falloff,centred(noise,.63 if sand else 2.45))
    f=b.math('MULTIPLY',b.ramp(shape,.02,1.,0.,opacity),b.ramp(dist,.38,.49,1.,0.))
    if sand:
        h1=b.math('ADD',centred(h),centred(noise,.30))
        vertical=b.ramp(b.math('ABSOLUTE',h1),.01,.45,opacity,0.)
        ends=b.ramp(b.math('ABSOLUTE',centred(a)),.14,.5,1.,0.)
        f=b.math('MULTIPLY',ends,b.math('MULTIPLY',vertical,b.ramp(noise,.12,.74,.45,1.)))
    f=b.math('MULTIPLY',mask,f)
    gain=b.math('MULTIPLY',b.ramp(noise,.19,.8,.42,1.33),glow)
    if not (top or sand):
        gain=b.math('MULTIPLY',gain,b.ramp(h,.06,.84,.40,1.25))
    return b.mist(col,f,gain)
def _sea():
    b=_Guide('water')
    path=b.node('LightPath').outputs['Ray Length']
    fade=b.ramp(path,28000,150000,0.,1.)
    rough=b.node('TexNoise',b.xyz,None,63.,4.,.6).outputs[0]
    p=b.node('BsdfPrincipled')
    p.inputs['Base Color'].default_value=(.040,.111,.196,1)
    b.t.links.new(b.ramp(rough,.15,.8,.37,.65),p.inputs['Roughness'])
    mix=b.node('MixShader',fade,p.outputs[0],b.node('BsdfTransparent').outputs[0])
    b.node('OutputMaterial',mix.outputs[0])
    return b.mat

def _blockout(sc):
    cols={}
    for key in (*PLANE_BOX,*AIR_BOX):
        cols[key]=bpy.data.collections.new('PROXY_'+key)
        sc.collection.children.link(cols[key])
    # Airframe masses already exist. Reserve the fitting beds just *inside* the
    # finished surfaces so a placeholder won't cast a false shadow on a neighbour.
    steel=_solid('fit',(.22,.25,.29))
    for sign in (-1,1):
        for name,x,t,dx,dy,slope in (
            ('VISOR',5.68,.39,.74,.31,.19),('SLIDER',4.81,.635,.10,.08,.18),
            ('CHEEK',6.77,.92,.43,.22,.17),('HULL',15.36,1.34,.15,.19,.01)):
            _box(cols[name],'seat',skin(x,sign*t,-.056),(dx,dy,.018),
                 steel,jet(),(-sign*t,-slope,0))
        _box(cols['WING'],'seat',(43.,sign*9.,wing_z(43,9)-.04),(.24,.14,.014),steel,jet())
    _box(cols['SEA'],'Atlantic',(0,0,SEA_Z-25),(520000,520000,50),_sea(),air())
    sand=_ice('dust',(.99,.647,.39),.5,.442,1.63,sand=True)
    far=_ice('bank',(.64,.78,.94),.84,.5,4.15)
    mid=_ice('shelf',(.73,.85,1.),.78,.61,4.6)
    near=_ice('shred',(.85,.92,1.),.29,.77,4.2)
    whiff=_ice('gauze',(.85,.94,1.),.26,.81,3.1)
    wisp=_ice('curl',(.83,.93,1.),.14,.77,2.4)
    shade=_ice('shade',(.86,.92,1.),.76,1.02,2.6,top=True)
    def block(id,loc,dims,mat,rot=(0,0,0),shadow=False):
        ob=_box(cols[id],'air',loc,dims,mat,air(),rot)
        ob.visible_shadow=shadow
        ob.visible_diffuse=False
        return ob
    for i,phi in enumerate((12.,-9.,-29.,-47.,-61.)):
        ang=radians(phi)
        block('DUST',(91400*cos(ang),91400*sin(ang),-7840-430*sin(i*2.13)),
              (284,50500,2340+400*cos(i*1.9)),sand,(0,0,ang))
    for x,y,z,dy,dz in ((12800,-14170,-865,17800,1560),(14100,12190,-565,16300,895),
                        (34700,2200,-1300,19800,1900),(7300,9300,-630,6600,895),
                        (6320,-6360,-936,5600,750),(23400,-6300,-1530,17000,1520),
                        (24800,-2200,-1030,11200,680),(8020,-3530,-587,4810,574)):
        block('BANK',(x,y,z),(350,dy,dz),far)
    for x,y,z,dy,dz in ((1390,3040,-740,1520,285),(750,4180,-435,960,216),
                        (740,264,-417,907,191),(460,2430,-276,602,124),
                        (1150,3420,-424,590,138),(571,3210,-290,520,157),
                        (318,971,-532,630,207),(730,1340,-573,1260,210),
                        (1190,2010,-519,850,246),(1560,1280,-203,1720,119)):
        block('SHELF',(x,y,z),(32,dy,dz),mid,(.025,0,0))
    for c,x,y,z,dy,dz,roll in ((29,-30,38,-4,182,15,-.09),(39,-42,34,1.5,191,13,-.045),
                               (57,-32,38,-4.7,150,7,.08),(90,-18,19,.4,284,16,.025),
                               (149,22,48,-7,202,9,.043),(219,-5,12,5.7,167,5.8,-.02),
                               (242,-7,9,5.3,158,4.8,-.025),(268,-9,7,12,160,8,.018)):
        block('BREAK',encounter(c,(x,y,z)),(1.8,dy,dz),near,(roll,0,0))
    for f,x,y,z,w,h,r in ((43,30,22,42,68,302,.23),(143,42,45,36,53,294,-.08),
                          (220,30,17,42,42,169,.12),(249,27,19,36,53,194,-.22)):
        block('BREAK',encounter(f,(x,y,z)),(w,h,2),shade,(0,0,r),shadow=True)
    for c,x,z,dy,dz,tilt,mat in ((295,-1.19,1.56,208,2.05,-.044,whiff),
                                 (317,-1.137,1.43,309,1.83,-.046,whiff),
                                 (325,-1.02,1.26,201,1.14,-.040,wisp)):
        block('LIFE',encounter(c,(x,4.6,z)),(.058,dy,dz),mat,(tilt,0,0))
    # Last high scraps seen in the glass. Their south edge peels back at the top.
    for x,y,z,dx,dy in ((0,586,-19,80,167),(16,463,2,171,411),(32,198,4,210,399),(5,45,11,129,236)):
        ob=block('LIFE',(x,y,z),(dx,dy,1.1),shade,shadow=True)
        ob.visible_camera=False
