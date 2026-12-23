"""I • A place between rocks.  All lengths metres. See CONTRACT.md.
Camera and cockpit coordinates are the co-moving LM frame. The Moon, the
dust and the Sun share one inertial site frame. Pose is LM in site axes.
For accurate submillimetre shots we apply the exact inverse flight to
the site instead of adding kilometres to every camera and switch.
"""
import bpy, math, random
from math import sin, cos, radians, pi, tau, tan
from mathutils import Vector, Euler, Quaternion, Matrix
from contextlib import contextmanager
import shared as sh
from shared import (LM_EYE, RIGHT_EYE, WEST_POS, WEST_ROT, WEST_AIM, RIGHT_AIM,
    LM_WINDOW, LM_BAR, LM_LPD_PANES, LM_SUN, LM_FLOOR_Z, DSKY_POS, DSKY_ROT,
    DSKY_SIZE, ACA_POS, TTCA_POS, LM_ROD_POS, IVA_GRIP, IVA_PRESS, IVA_RING_D,
    WEST, LITTLE_WEST, DOUBLE, EJECTA, MARKER, HANDOFF_POS, HANDOFF_ROT,
    DUST_HANDOFF, DUST_AT_CUT, LM_PAD_R, LM_PAD_D, LM_PROBE, LM_SPAN, LM_HEIGHT)

FPS=24
LENGTHS=dict(S1=123,S2=141,S3=106,S4=88,S5=175,S6=210)
OFFSETS=dict(S1=0,S2=123,S3=264,S4=370,S5=458,S6=633)
def I(sid,frame):
    return OFFSETS[sid]+frame

# FACTS 180–209, 216–335. LM inserts as built in shared.py
PANEL1=(.1815,-1.929,5.116)
PANEL2=(-.1815,-1.929,5.116)
PANEL12_ROT=(-.071,0,pi)
PANEL12_SIZE=(.362,.048,.595)
PANEL3=(0,-1.864,4.724)
PANEL4=(0,-1.805,4.535)
PANEL5=(.555,-1.649,4.506)
TILT345=(.339,.59,.287)
SHIELDS_X=.366
QUANTITY_TILE=(-.094,-.0068,.231)       # Panel 1 face coords
FUEL_DIGITS=(.056,-.0081,.140)
OX_DIGITS=(.056,-.0081,.172)
P1_RANGE=(.053,-.007,-.041)
P1_RATE=(.104,-.007,-.041)
P1_BALL=(-.045,-.015,-.059)
CARD_POS=(.54,-1.7,5.421)
KNEE_POS=(.685,-1.816,4.008)
SWITCH_BOX=(.555,-1.736,4.458)
SWITCH_SIZE=(.295,.072,.225)
GRIP_DROP=.129
GRIP_R=.021
GRIP_RED=(.295,-1.517,4.595)
GRIP_BLUE=(.836,-1.367,4.595)
RATE_TIP=(.706,-1.578,4.648)
KEY_TRAVEL=.0025
KEYS={'VERB':(-.06861,-.01055,-.0454),'5':(0,-.01055,-.05616),
      'NOUN':(-.06861,-.01055,-.06692),'9':(.02287,-.01055,-.03464),
      'ENTR':(.06861,-.01055,-.0454),'RSET':(.06861,-.01055,-.06692)}
P4_ROT=Euler(DSKY_ROT).to_matrix()
# Key contact in panel coordinates, measured on the shared left glove.
QUERY_ROT=P4_ROT@Matrix.Rotation(radians(210),3,'Z')@Matrix.Rotation(radians(-10),3,'X')
QUERY_PAD=(.00474,.00103,-.00261)
def guide_pt(xyz):
    return Vector(DSKY_POS)+P4_ROT@Vector(xyz)
def panel_pt(xyz):
    return Vector(PANEL1)+Euler(PANEL12_ROT).to_matrix()@Vector(xyz)
LPD_WIDTH=.00046
def sight(vert=35,horiz=0,scale=.956):
    a,b,c=map(Vector,LM_WINDOW)
    n=(b-a).cross(c-a)
    eye=Vector(LM_EYE)
    d=Vector((-tan(radians(horiz)),-cos(radians(vert)),-sin(radians(vert))))
    return eye+d*(scale*(a-eye).dot(n)/d.dot(n))

# The nominated rock is ALREADY in shared.tranquility(). Measured using ray_cast.
AIM_HIT=(588.7105,-11.4479,-.5156)
WEST_ZONE=(540.,-105.,231.)              # radial dressing limit
LITTLE_ZONE=(74.,4.,29.)
CLEAR_RADIUS=55.                         # keep exact J geometry here
PAD_Z=0.
WEST_PROFILE=((432,-3),(462,-9),(492,-22),(522,-29),(542,-27),(552,-30),(582,-25),(612,-9),(642,-3))
HANDOFF_V=(-1.,.09,-.20)
SUN_ENERGY=3.72
SUN_ANGLE=radians(.525)
SPLICE_LENS=34.58
SPLICE_EXPOSURE=2.2
# Scene frames inclusive. Instrument cues, reconstructed key travel times.
ALARM=(19,159,230,258)
THROTTLE=54
P64=89
LAND_GO=142
QUERY=((162,'VERB'),(168,'5'),(174,'NOUN'),(181,'9'),(188,'ENTR'))
KEY_PRESSES=((38,'ENTR'),)+QUERY+((241,'ENTR'),)
QUERY_RESULT=189
GO=212
WEST_FRAME=282
SIGHT33=335
ATT_HOLD=388
P66=423
SHADOW=564
DES_QTY=616
FIRST_DUST=638
HUNDRED=669
TWENTY=802
SPLICE=844
# Position of pad datum east, north and up in site metres, XYZ degrees:
# approximate staging from M, T, A and the LROC track in FACTS. Early
# downrange and attitude outside the visible strip are estimates. GET
# is seconds after 102:00:00. The cut elides time between instrument cues.
TRACK=[
# I    x       y     z        pitch   roll    yaw      GET
(1,   42000,  800, 8630,     -67,     .5,   -87,      2340),
(19,  40700,  780, 8540,     -66,     .4,   -87,      2342),
(54,  26900,  531, 6960,     -62,     .2,   -86,      2371),
(89,   8000,  242, 2172.92,  -55,     .8,   -85,      2492),
(99,   7300,  231, 2010,     -45,     .4,   -84,      2497),
(114,  5370,  200, 1454,     -41,     .5,   -83,      2509),
(142,  3870,  163,  914.4,   -33,     .2,   -83,      2528),
(153,  3230,  148,  754,     -31,     .1,   -82,      2537),
(159,  3170,  146,  737,     -30,     .2,   -82,      2538),
(165,  3158,  145,  733,     -29.9,   .3,   -82,      2538.2),
(189,  3110,  145,  719,     -29.4,   .3,   -82,      2539),
(212,  2770,  138,  620,     -27.2,   .4,   -82,      2545),
(221,  2370,  129,  515,     -25,     .2,   -82,      2552),
(230,  1870,  114,  380,     -21,     .2,   -81.5,    2563),
(258,  1340,   97,  250,     -16.5,   .1,   -81.3,    2578),
(282, *WEST_POS,             -15.96,  0,    -81.12,   2581),
(335,  1110,   92,  213.36,  -17.0,  -.19,  -81.93,   2587),
(370,  1010,   90,  182.88,  -19.2,   .0,   -82.6,    2591),
(388,   969,   88,  171.3,   -20.,    .18,  -82.7,    2593),
(423,   781,   76,  131.06,  -18,    -.16,  -81.7,    2602),
(459,   710,   69,  121.92,   -7.1,  -.37,  -80.3,    2606),
(473,   645,   66,  112.5,    -5.4,  -.53,  -79.8,    2610),
(493,   540,   60,  102.7,    -5.7,  -.49,  -79.4,    2616),
(510,   473,   55,   98.6,    -5.8,  -.08,  -78.8,    2620),
(528,   410,   50,   91.44,  -11.6,   .24,  -78.4,    2626),
(542,   346,   45,   87.1,   -16.,    .53,  -77.6,    2630),
(556,   248,   37,   81.9,   -16.2,   .13,  -77.1,    2639),
(564,   201,   31,   79.25,  -16.,    .08,  -77.,     2644),
(571,   180,   28,   76.20,  -14.6,   .42,  -76.9,    2647),
(582,   142,   22,   67.06,   -9.6,   .17,  -76.7,    2656),
(599,   105,   15,   60.96,   -6.,   -.41,  -76.4,    2664),
(616,    78,   11,   48.77,   -5.3,  -.52,  -76.6,    2671),
(638,    66,    8,   41.88,   -4.7,  -.15,  -77.,     2675),
(652,    58,    7,   36.58,   -4.3,   .18,  -77.3,    2680),
(669,    50,    6,   30.48,   -4.,    .28,  -77.1,    2685),
(702,    25,    4,   22.86,   -3.6,   .43,  -76.8,    2694),
(723,    18,    3,   20.1,    -4.4,   .21,  -76.3,    2702),
(755,    11,    2.1, 12.19,   -3.4,  -.16,  -75.8,    2717),
(777,     7.4,  2.25, 9.14,   -2.9,   .12,  -75.4,    2721),
(802,     3.93, 2.74, 6.096,  -3.32,  .34,  -75.13,   2725),
(819,     2.+25/24,3.-.09*25/24,5.7+.20*25/24, -3., .5, -75., 2726.73-25/24),
(832,     2.5,  2.955,5.8,    -3.,    .5,   -75.,     2726.23),
(844, *HANDOFF_POS,            -3.,    .5,   -75.,     2726.73),
(868,     1.,   3.09, 5.50,   -3.,    .5,   -75.,     2727.73)]
def telemetry(frame):
    """Monotone cubic between calls, including straight splice handles."""
    i=next((j for j in range(len(TRACK)-1) if TRACK[j+1][0]>=frame),len(TRACK)-2)
    a,b=TRACK[i:i+2]
    dt=b[0]-a[0]
    u=(frame-a[0])/dt
    def slope(j,k):
        p=TRACK[max(0,j-1)]
        m=TRACK[j]
        q=TRACK[min(len(TRACK)-1,j+1)]
        if j==0 or j==len(TRACK)-1:return (q[k]-p[k])/(q[0]-p[0])
        v=(m[k]-p[k])/(m[0]-p[0])
        w=(q[k]-m[k])/(q[0]-m[0])
        return 2*v*w/(v+w) if v*w>0 else 0.
    return tuple(a[k]+(b[k]-a[k])*u*u*(3-2*u)+dt*u*(1-u)*((1-u)*slope(i,k)-u*slope(i+1,k)) for k in range(1,8))
def pose(frame):
    s=telemetry(frame)
    return s[:3],tuple(map(radians,s[3:6]))
def site_to_lm(frame,pt):
    p,r=pose(frame)
    return Euler(r).to_matrix().transposed()@(Vector(pt)-Vector(p))
def site():
    return bpy.data.objects['BASE_SITE']
def linear(obj):
    for fc in obj.animation_data.action.fcurves:
        for pt in fc.keyframe_points:pt.interpolation='LINEAR'
def clock(*ids):
    """Tag animated datablocks AFTER keying on scene frames I1..I844.
    e.g. clock(obj, mat.node_tree, obj.data.shape_keys). NOT cameras."""
    for obj in ids:
        ad=getattr(obj,'animation_data',None)
        if ad and ad.action: ad.action['scene_I_offset']=0
def _shift(offset):
    for action in bpy.data.actions:
        if 'scene_I_offset' not in action:continue
        d=action['scene_I_offset']-offset
        if not d:continue
        for fc in action.fcurves:
            for key in fc.keyframe_points:
                key.co.x+=d
                key.handle_left.x+=d
                key.handle_right.x+=d
            fc.update()
        action['scene_I_offset']=offset

def _flight(sc):
    k=sh._Kit('BASE')
    mount=k.empty('Attitude')
    world=k.empty('Flight',parent=mount)
    mount.name='BASE_ATTITUDE'
    world.name='BASE_SITE'
    mount.rotation_mode='QUATERNION'
    for f in range(0,846):
        p,r=pose(f)
        world.location=-Vector(p)
        mount.rotation_quaternion=Euler(r).to_quaternion().inverted()
        world.keyframe_insert('location',frame=f)
        mount.keyframe_insert('rotation_quaternion',frame=f)
    for obj in (mount,world):
        linear(obj)
        clock(obj)
    sky=bpy.data.worlds.new('BASE_Vacuum')
    sc.world=sky
    sky.use_nodes=True
    sky.node_tree.nodes['Background'].inputs['Strength'].default_value=0.
    sun=bpy.data.lights.new('BASE_SUN','SUN')
    ob=bpy.data.objects.new('BASE_SUN',sun)
    sc.collection.objects.link(ob)
    ob.parent=world
    sun.angle=SUN_ANGLE
    sun.energy=SUN_ENERGY
    ob.rotation_mode='QUATERNION'
    for f,az,el in [(1,89,12),(89,88.9,10.98),(282,88.8,10.7)]:
        v=Vector((sin(radians(az))*cos(radians(el)),cos(radians(az))*cos(radians(el)),sin(radians(el)))) if f<282 else Vector(LM_SUN)
        ob.rotation_quaternion=v.to_track_quat('Z','Y')
        ob.keyframe_insert('rotation_quaternion',frame=f)
    clock(ob)
    # Weak reconstruction of the warm cabin floods. Replace in look.py.
    for i,x in enumerate((.55,-.55)):
        lamp=bpy.data.lights.new('BASE_FLOOD'+str(i),'AREA')
        lamp.shape='RECTANGLE'
        lamp.size=.26
        lamp.size_y=.12
        lamp.color=(1.,.814,.645)
        lamp.energy=1.18 if x>0 else .53
        obj=bpy.data.objects.new(lamp.name,lamp)
        sc.collection.objects.link(obj)
        obj.location=(x*.69,-1.364,5.445)
        obj.visible_glossy=False
        obj.rotation_euler=(Vector((0,-1.806,4.66))-obj.location).to_track_quat('-Z','Y').to_euler()

# Preserve the global direction in the two shared shaders in the LM frame.
def orient_fines(mat):
    """For unrotated ground/rocks parented to BASE_SITE. Safe to repeat."""
    tree=mat.node_tree
    for nd in list(tree.nodes):
        if nd.type=='VECT_MATH' and nd.operation=='DOT_PRODUCT' and nd.inputs[0].is_linked and (Vector(nd.inputs[1].default_value)-Vector(LM_SUN)).length<.001:
            src=nd.inputs[0].links[0].from_socket
            if src.node.type!='NEW_GEOMETRY':continue
            v=tree.nodes.new('ShaderNodeVectorTransform')
            v.vector_type='VECTOR'
            v.convert_from='WORLD'
            v.convert_to='OBJECT'
            v.location=(-1360,750)
            tree.links.new(src,v.inputs[0])
            tree.links.new(v.outputs[0],nd.inputs[0])
def orient_sheet(sheet):
    """Use the fixed site axes for the low stream's split stone gap."""
    t=sheet.active_material.node_tree
    for n in list(t.nodes):
        if n.type=='NEW_GEOMETRY':
            uv=t.nodes.new('ShaderNodeTexCoord')
            uv.object=site()
            for l in list(n.outputs['Position'].links):t.links.new(uv.outputs['Object'],l.to_socket)
def ground():
    return bpy.data.objects.get('MARE_G.Tranquility') or bpy.data.objects['BLOCK_MARE.Tranquility']
def height(x,y):
    ok,v,_,_=ground().ray_cast((x,y,2000),(0,0,-1))
    return v.z if ok else 0.
@contextmanager
def collection(rid):
    """Create and activate RID for shared constructors, restore on exit."""
    col=bpy.data.collections.get(rid)
    if col is None:
        col=bpy.data.collections.new(rid)
        bpy.context.scene.collection.children.link(col)
    vl=bpy.context.view_layer
    old=vl.active_layer_collection
    vl.active_layer_collection=vl.layer_collection.children[rid]
    try:yield col
    finally:vl.active_layer_collection=old

def section(rid):
    """One disjoint slice of sh.lm_cabin, for use in with collection(rid).
    No dependency on another builder. Prefix RID_C. Root at identity.
    All links to non-owned geometry, materials and meshes are removed.
    """
    assert rid in ('CABIN','PANEL','PILOT','RATE')
    prefix=rid+'_C'
    root=sh.lm_cabin(prefix,alarm=False,rows=('','',''))
    parts={c:[] for c in ('CABIN','PANEL','PILOT','RATE','omit')}
    for o in root.children:
        label=o.name[len(prefix)+1:].split('.')[0]
        x,y,z=o.location
        if label in ('CDR','LMP','DSKY'):owner='omit'
        elif label in ('Panel1','Panel2'):owner='PANEL'
        elif label=='Stand' and x>.60:owner='RATE'
        elif label=='Stand' and x>0:owner='PILOT'
        elif label in ('ROD','Rate support','Throttle support','Switch mount','Nut','Retainer') or (x>.68 and z>4.60 and label in ('Screw','Driver')):owner='RATE'
        else:owner='CABIN'
        parts[owner].extend([o,*o.children_recursive])
    discard=[o for name,items in parts.items() if name!=rid for o in items]
    bpy.data.batch_remove(ids=discard)
    for items in (bpy.data.meshes,bpy.data.curves,bpy.data.materials):
        drop=[m for m in items if not m.users and m.name.startswith(prefix+'.')]
        if drop:bpy.data.batch_remove(ids=drop)
    # The shared freestanding insert has a card over the quantity light
    # and a forward corner through the clear aperture. Tuck both back.
    if rid=='CABIN':
        for o in root.children:
            if '.Knee panel' in o.name and o.location.x>0:o.location=KNEE_POS
            elif '.Cue card' in o.name:o.location=CARD_POS
            elif '.Switch console' in o.name:
                o.location=SWITCH_BOX
                o.scale=(1.,SWITCH_SIZE[1]/.186,SWITCH_SIZE[2]/.238)
    return root

def hull_open(lander):
    # The solid inner filler of the hatch otherwise cuts through both
    # keyboard and switch box and shadows the key legends under their rims.
    for ob in lander.children_recursive:
        if ob.name.endswith('.Cabin wall'):
            ob.hide_render=True
            ob.hide_viewport=True
        if ob.name.endswith('.Pressure core'):
            ob.visible_camera=False
    return lander

# Cameras. Each tuple is local frame, centre of projection, sight point,
# roll in degrees, focus distance and aperture. S3 crosses the inner seal
# with the nearby glass in focus. The plane of focus opens at I282.
def aim(eye,left,down):
    a,b=radians(left),radians(down)
    return Vector(eye)+Vector((sin(a)*cos(b),-cos(a)*cos(b),-sin(b)))
E5=(.555,-1.562,5.19)
E5b=(.58,-1.536,5.206)
E5c=(.562,-1.48,5.2)
E5d=(.607,-1.533,5.193)
CAM_PATHS={
'S1':[(1,(-.305,-1.103,4.915),(.085,-1.792,4.603),-4,.824,5.6),
      (52,(-.263,-1.048,4.881),(.113,-1.79,4.612),-3,.858,5.6),
      (95,(-.195,-.994,4.889),(.153,-1.78,4.646),-2,.891,6.3),
      (123,(-.181,-.979,4.9),(.165,-1.78,4.656),-1.65,.899,6.3)],
'S2':[(1,(.079,-1.472,4.82),(-.009,-1.807,4.56),1.8,.425,8.5),
      (28,(.077,-1.471,4.812),(-.006,-1.805,4.563),1.45,.418,9.5),
      (39,(.068,-1.47,4.802),(.002,-1.789,4.529),1.2,.407,9.5),
      (51,(.056,-1.474,4.792),(.006,-1.788,4.525),1.1,.406,10.5),
      (61,(.047,-1.48,4.782),(-.008,-1.79,4.534),.8,.399,10),
      (72,(.041,-1.486,4.769),(-.013,-1.811,4.569),.42,.38,10),
      (108,(.017,-1.492,4.768),(-.023,-1.815,4.573),.16,.373,10),
      (141,(.012,-1.498,4.763),(-.025,-1.813,4.574),0,.365,10)],
'S3':[(1,(.318,-1.297,5.092),(.489,-1.781,5.00),0,.552,5.6),
      (8,(.392,-1.359,5.132),(.524,-1.78,4.982),-.38,.483,3.5),
      (13,(.49,-1.439,5.157),(.571,-1.786,4.966),-.42,.398,2.2),
      (16,(.547,-1.481,5.176),(.599,-1.79,4.962),-.25,.364,1.35),
      (17,(.556,-1.487,5.179),(.604,-1.79,4.962),-.12,.359,1.14),
      (18,LM_EYE,WEST_AIM,0,2.20,56),
      (20,LM_EYE,WEST_AIM,0,2.4,82),
      (27,LM_EYE,WEST_AIM,0,2.45,84),
      (47,(.561,-1.492,5.182),aim((.561,-1.492,5.182),9.45,36.8),0,2.6,76),
      (71,(.563,-1.493,5.182),aim((.563,-1.493,5.182),11,38),.3,2.75,72),
      (106,(.575,-1.503,5.179),aim((.575,-1.503,5.179),13.5,39.2),.76,3.,66)],
'S4':[(1,(.094,-1.262,5.06),(.371,-1.669,4.591),-3,.67,5.6),
      (25,(.122,-1.235,5.066),(.408,-1.651,4.595),-2.8,.662,5.6),
      (47,(.197,-1.191,5.086),(.608,-1.61,4.61),-1.3,.761,6.3),
      (56,(.2,-1.181,5.089),(.625,-1.604,4.618),-.94,.763,6.3),
      (88,(.118,-1.124,5.041),(.22,-1.721,4.608),-.33,.805,6.3)],
'S5':[
      (1,E5,aim(E5,20.8,38.5),1.,4,55),
      (29,E5b,aim(E5b,22.,37.4),.65,4,55),
      (69,(.574,-1.501,5.202),aim((.574,-1.501,5.202),13.,39.),.1,4.2,55),
      (92,(.594,-1.50,5.198),aim((.594,-1.50,5.198),6.,42.),0,4.,53),
      (111,E5d,aim(E5d,2.,47.),-.25,3.6,50),
      (125,(.599,-1.511,5.204),aim((.599,-1.511,5.204),.5,47.),-.38,3.,42),
      (139,(.525,-1.333,5.196),(.495,-1.816,4.977),-.5,.97,16),
      (158,(.442,-1.234,5.148),(.319,-1.929,5.219),-.65,.71,6.3),
      (175,(.428,-1.22,5.147),(.303,-1.929,5.224),-.68,.728,6.3)],
'S6':[(1,RIGHT_EYE,RIGHT_AIM,0,20,32),(210,RIGHT_EYE,RIGHT_AIM,0,20,32)]
}
LENSES={'S1':35,'S2':54,'S3':54,'S4':40,'S5':32,'S6':SPLICE_LENS}
def _camera(sc,sid):
    data=bpy.data.cameras.new('CAM_'+sid)
    ob=bpy.data.objects.new('CAM_'+sid,data)
    sc.collection.objects.link(ob)
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=36
    data.lens=LENSES[sid]
    data.clip_start=.008
    data.clip_end=1e9
    ob.rotation_mode='QUATERNION'
    data.dof.use_dof=sid!='S6'
    data.dof.aperture_blades=9
    previous=None
    for f,p,t,r,d,a in CAM_PATHS[sid]:
        ob.location=p
        ob.rotation_quaternion=(Vector(t)-Vector(p)).to_track_quat('-Z','Y')@Quaternion((0,0,1),radians(r))
        if previous is not None and ob.rotation_quaternion.dot(previous)<0:ob.rotation_quaternion.negate()
        previous=ob.rotation_quaternion.copy()
        ob.keyframe_insert('location',frame=f)
        ob.keyframe_insert('rotation_quaternion',frame=f)
        if data.dof.use_dof:
            data.dof.focus_distance=d
            data.dof.aperture_fstop=a
            data.dof.keyframe_insert('focus_distance',frame=f)
            data.dof.keyframe_insert('aperture_fstop',frame=f)
    return ob

# Stand-ins. Boxes for the massing, the shared measured apertures and
# DSKY where boxes would obstruct a ray, a coarse cratered height field
# below the pads so camera checks can see timing, scale and actual shadow.
def _proxy(rid):
    col=bpy.data.collections.new('PROXY_'+rid)
    bpy.context.scene.collection.children.link(col)
    k=sh._Kit('BLOCK_'+rid)
    k.collection=col
    return k
def _proxy_mare():
    import numpy as np
    rng=random.Random(50)
    k=_proxy('MARE')
    rock=k.mat('Basalt','514D47',0,.78)
    soil=k.mat('Mare','6B6864',0,.9,noise=1.1,bump=.06)
    bs=soil.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Specular IOR Level'].default_value=.09
    axis=lambda stop:np.unique(np.r_[np.arange(0,49,.43),np.arange(49,177,1.29),np.arange(177,stop,3.46),np.geomspace(stop,65000,65)])
    def both(a,b):return np.r_[-axis(a)[1:][::-1],axis(b)]
    X,Y=both(370,873),both(370,345)
    x,y=np.meshgrid(X,Y)
    z=-.5*(x*x+y*y)/1737400.
    z+=np.minimum(1,(x*x+y*y)*.0005)*(1.2*np.sin(x*.07)*np.cos(y*.041)+.43*np.sin(.197*x+.031*y)*np.cos(y*.112))
    z+=.046*np.sin(1.05*x+.7*y)*np.cos(1.27*y)+.022*np.sin(x*2.3-y*1.1)
    z*=.35+.65*np.clip((x*x+y*y)/15500,0,1)
    def pit(u,v,r,d,h=.102,w=1):
        l,t=np.searchsorted(X,(u-1.7*r,u+1.7*r))
        m,n=np.searchsorted(Y,(v-1.7*r,v+1.7*r))
        sl=(slice(m,n),slice(l,t))
        a,b=x[sl]-u,(y[sl]-v)/w
        q=np.sqrt(a*a+b*b)/r*(1+.028*np.sin(np.arctan2(b,a)*7))
        z[sl]+=d*(h*np.exp(-((q-1.06)/.17)**2)-np.maximum(1.-q*q,0.)**1.29)
    for num,minr,maxr,ext in ((260,19,80,1800),(815,4,17,756),(980,.65,3.1,154),(220,.3,1.1,38)):
        for _ in range(num):
            u,v,r=rng.uniform(-ext,ext),rng.uniform(-ext,ext),rng.uniform(minr,maxr)
            if r>5 and math.hypot(u,v)<116+r*1.6:continue
            if any(math.hypot(u-a,v-b)<c+r for a,b,c in [(540,-105,98),(74,4,21),(0,0,15)]):continue
            pit(u,v,r,r*rng.uniform(.072,.262),w=rng.uniform(.74,1.15))
    pit(540,-105,95,30,.046)
    z-=3.*np.exp(-((np.hypot(x-540,y+105)-104)/16.)**2)
    pit(74,4,20,4,.13,.96)
    pit(-7.36,-1.67,3.49,.47,.064,.90)
    pit(-12.3,-1.76,3.61,.75,.112,.884)
    ny,nx=z.shape
    v=np.stack((x,y,z),axis=-1).reshape(-1,3).astype('f')
    ids=np.arange(ny*nx,dtype='i').reshape(ny,nx)[:-1,:-1].ravel()
    faces=np.stack((ids,ids+1,ids+1+nx,ids+nx),axis=-1)
    me=bpy.data.meshes.new('BLOCK_MARE.grid')
    me.vertices.add(len(v))
    me.vertices.foreach_set('co',v.ravel())
    me.loops.add(4*len(ids))
    me.loops.foreach_set('vertex_index',faces.ravel())
    me.polygons.add(len(ids))
    me.polygons.foreach_set('loop_start',np.arange(0,len(ids)*4,4,dtype='i'))
    me.polygons.foreach_set('use_smooth',np.ones(len(ids),dtype='?'))
    me.materials.append(soil)
    me.update()
    g=k._obj('Tranquility',me,(0,0,0),(0,0,0),site())
    for u,v,w,h in (MARKER,)+EJECTA:
        z0=height(u,v)
        for side in (-1,1):
            k.box('Stone',(u,v+w*side*.223,z0+h*(.272-.14*side)),(w*.77,w*.47,h*(.86-.18*side)),rock,g,(side*.17,.21,-.18),w*.044)
    def rubble(kit,items):
        # Individual block faces, batched.
        verts=[];faces=[]
        mat=kit.mat('Blocks','554F4B',0,.91)
        for u,v,w,h in items:
            z0=height(u,v)
            first=len(verts)
            a=rng.uniform(0,pi)
            for dz in (-.54,.82):
                for i in range(4):
                    dx=rng.uniform(.43,.76)*w
                    verts.append((u+cos(a+i*pi/2)*dx,v+sin(a+i*pi/2)*dx,z0+(dz+rng.uniform(-.34,.27))*h))
            faces.append(tuple(range(first+4,first+8)))
            for i in range(4):
                a,b=first+i,first+(i+1)%4
                faces.append((a,b,b+4,a+4))
        kit.mesh('Mass',verts,faces,mat,site())
    rubble(k,[(rng.uniform(-74,43),rng.uniform(-53,78),.055+rng.random()**3*.36,.06+rng.random()*.137) for _ in range(1460)])
    k=_proxy('WEST')
    x,y,z=AIM_HIT
    k.box('Cleft',(x,y,z-2.0),(2.7,2.9,4.08),k.mat('Crown','7E7771',0,.88),site(),(.09,.04,-.46),.21)
    items=[]
    for i in range(1350):
        a=rng.gauss(1,.47) if i%3==0 else rng.uniform(0,tau)
        d=96+119*rng.random()**2
        w=.55+2.63*rng.random()**2.5
        items.append((540+d*cos(a),-105+d*sin(a),w,w*rng.uniform(.43,.94)))
    rubble(k,items)
    k=_proxy('PASS')
    rubble(k,[(rng.uniform(63,85),rng.uniform(-5,13),1.1,.77) for i in range(124)]+[(rng.uniform(88,300),rng.uniform(-202,190),1.7,.77) for i in range(240)])
    k=_proxy('LIFE')
    with collection('PROXY_LIFE'):
        s=sh.dust_sheet('BLOCK_LIFE',location=DUST_HANDOFF,phase_frame=SPLICE)
        s.parent=site()
        orient_sheet(s)
        node=s.active_material.node_tree
        val=node.nodes['BLOCK_LIFE.Density'].outputs[0]
        for f,d in [(636,0),(669,.09),(777,.34),(802,.5),(844,.62),(868,.65)]:
            val.default_value=d
            val.keyframe_insert('default_value',frame=f)
        for f in range(610,847,3):
            x,y,z=pose(f)[0]
            s.location=(x-.3,y-.1,(-.038 if f>=820 else height(x-.3,y-.1)+.12))
            s.keyframe_insert('location',frame=f)
        linear(s)
        clock(node,s)

def _proxy_hull():
    k=_proxy('HULL')
    m=k.mat('Char','292726')
    a=k.mat('Skin','8D887B')
    # Shadow volumes leave the camera cylinder clear.
    k.box('Aft',(0,.43,4.76),(3.1,2.35,2.5),m,None,bevel=.27)
    k.box('Brow',(0,-1.71,5.738),(1.75,1.,.397),m,None,bevel=.08)
    k.cyl('Stage',(0,0,2.285),2.19,1.9,m,None,n=8,bevel=.04)
    k.cyl('Dish',(0,-1.89,6.62),.306,.12,a,None,(1.6,0,0))
    k.rod('Neck',(0,-1.84,5.9),(0,-1.89,6.62),.091,a,None)
    k.box('Porch',(0,-2.48,3.401),(.81,1.14,.11),a,None)
    for i in range(4):
        u,v=sin(i*pi/2),-cos(i*pi/2)
        r=LM_PAD_R
        k.cyl('Sole',(r*u,r*v,.091),LM_PAD_D/2,.182,a,None)
        k.rod('Strut',(1.65*u,1.65*v,3.18),(r*u,r*v,.12),.12,a,None)
        if i:k.rod('Probe',(r*u,r*v,.1),(r*u,r*v,-1.7),.016,m,None)
        for j in (-1,1):
            k.rod('Brace',(1.95*u+v*j,1.95*v-u*j,1.55),(3.73*u,3.73*v,.81),.045,m,None)
        k.box('Quad',(2.05*(u+v),2.05*(v-u),4.77),(.46,.46,.6),a,None)

def _proxy_cabin():
    k=_proxy('CABIN')
    warm=k.mat('Liner','BBAF97')
    dark=k.mat('Carbon','1D1E20')
    ms=k.mat('Panel','72756F',.27)
    B=k.box
    B('Wall',(0,-2.039,4.786),(.84,.074,1.55),ms,None)
    B('Pressure pan',(0,-1.125,4.024),(2.18,1.56,.77),dark,None)
    B('Floor',(0,-1.324,3.524),(2.182,1.058,.072),dark,None)
    B('Liner',(0,-1.41,5.607),(2.27,1.458,.13),warm,None)
    B('Hatch',(0,-1.835,4.003),(.806,.042,.812),warm,None)
    for loc,tilt,w,h in zip((PANEL3,PANEL4,PANEL5),TILT345,(.777,.333,.291),(.198,.223,.231)):
        p=k.empty('Panel',loc,(-tilt,0,pi))
        B('Console',(0,.025,0),(w,.048,h),ms,p,bevel=.004)
        if loc==PANEL3:
            for j in range(6):
                x=(j-2.5)*.112
                k.cyl('Dial',(x,-.012,.033),.021,.025,ms,p,(pi/2,0,0),n=16)
                B('Lever',(x,-.028,.033),(.042,.012,.009),warm,p,(0,.32*(j%3-1),0),.002)
                for i in (-1,0,1):
                    u=x+i*.029
                    k.rod('Switch',(u,0,-.047),(u,-.029,-.047+(.014 if (i+j+1)%3 else -.014)),.004,warm,p)
            continue
        for x in (-1,1):
            for z in (-.25,0,.25):
                k.rod('Switch',(w*.388*x,0,z*h),(w*.388*x,-.029,z*h+.014),.004,warm,p)
    B('Pad',SWITCH_BOX,SWITCH_SIZE,ms,None,bevel=.018)
    for sign in (-1,1):
        a,b,c=[Vector((sign*x,y-.012,z)) for x,y,z in LM_WINDOW]
        h1=(.369*sign,-2.04,5.547)
        h2=(.399*sign,-1.82,4.388)
        h3=(1.15*sign,-1.619,4.467)
        h4=(1.14*sign,-1.54,5.538)
        for face in ((a,b,h2,h1),(b,c,h3,h2),(c,a,h1,h4),(c,h4,h3)):
            mask=k.mesh('Mask',list(face),[tuple(range(len(face)))],dark,None)
            mask.location.y-=.041
        B('Crown',(.574*sign,-1.83,5.472),(.53,.54,.163),warm,None,(0,sign*.11,0),.051)
        B('Sidewall',(sign*1.094,-1.296,4.616),(.084,.814,1.31),ms,None)
        B('Lining',(sign*.739,-1.71,4.304),(.66,.04,.602),ms,None)
        B('Lower',KNEE_POS if sign>0 else (-.685,-1.926,4.128),(.463,.155,.954),ms,None)
        B('Gusset',(.33*sign,-1.947,4.771),(.28,.043,.708),dark,None)
    for side in ('LEFT','RIGHT'):
        _proxy(side)
        with collection('PROXY_'+side):
            glass=sh.lm_window('BLOCK_'+side,left=(side=='LEFT'))
            for ob in glass.children:
                if '.Etch' in ob.name:
                    ob.scale.x=ob.scale.y=LPD_WIDTH/.00114
    k=_proxy('PANEL')
    B=k.box
    m=k.mat('Slate','747770',.3)
    l=sh._emit(k,'Strip','C0D4BD',.23)
    dark=k.mat('Tape','212524',.1)
    alert=sh._emit(k,'Low','FD230D',0,'574943')
    sock=alert.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
    for f,v in [(615,0.),(616,1.16)]:
        sock.default_value=v
        sock.keyframe_insert('default_value',frame=f)
    for fc in alert.node_tree.animation_data.action.fcurves:
        for key in fc.keyframe_points:key.interpolation='CONSTANT'
    clock(alert.node_tree)
    for sign,pos in ((-1,PANEL1),(1,PANEL2)):
        p=k.empty('Panel',pos,PANEL12_ROT)
        k.box('Mass',(0,.025,0),PANEL12_SIZE,m,p)
        k.box('Fence',(sign*.1845,-.05,0),(.005,.135,.582),dark,p)
        k.cyl('Ball',(.045*sign,-.02,-.059),.067,.046,dark,p,(pi/2,0,0),n=8)
        k.cyl('Card',(.045*sign,-.044,-.059),.05,.003,l,p,(pi/2,0,0))
        B('Horizon',(.045*sign,-.047,-.086),(.103,.002,.056),dark,p)
        B('Index',(.045*sign,-.05,-.059),(.068,.002,.002),l,p)
        for i in range(3):
            x=-sign*(.035+i*.046)
            B('Gauge',(x,-.004,.065),(.031,.012,.067),dark,p)
            B('Level',(x,-.011,.075-i*.009),(.018,.002,.003),l,p)
        for x in (.053,.104):
            k.box('Tape',(-x*sign,-.007,-.041),(.035,.009,.103),dark,p)
            for i in range(-8,9):
                k.box('Graduation',(-x*sign,-.012,-.041+i*.0057),(.011,.001,.0018),l,p)
        if sign==-1:
            for u,w in ((-.108,.111),(-.01,.064),(.125,.064)):
                B('Clock',(u,-.003,.155),(w,.008,.026),dark,p)
            for i in range(4):
                for j in range(5):
                    mat=alert if i==0 and j==3 else dark
                    k.box('Tile',(-.094+i*.052,-.003,.273-j*.014),(.05,.007,.013),mat,p)
                    if mat==alert:k.text('Caution','DES QTY',QUANTITY_TILE,.0041,dark,p)
            for loc in (OX_DIGITS,FUEL_DIGITS):
                k.box('Counter',loc,(.046,.008,.022),dark,p)
                sh._number(k,p,'Quantity',.056,-.0122,loc[2],.0134,'06',l)

def _proxy_inputs():
    k=_proxy('DSKY')
    with collection('PROXY_DSKY'):
        d=sh.dsky('BLOCK_DSKY',DSKY_POS,DSKY_ROT,alarm=False,verb='16',noun='68',rows=('','',''))
    blank=('','','')
    alarm=('01202','00000','00000')
    for f,prog,verb,noun,rows,caution in [
        (1,'63','16','68',('','01 32','-00084'),False),(19,'63','06','63',blank,True),
        (39,'63','05','09',alarm,True),(49,'63','06','63',blank,False),
        # Selected descent-log samples. Values between the calls are staged.
        (54,'63','06','63',('+14811','-00967','+23393'),False),
        (63,'63','06','63',('+12260','-01168','+19680'),False),
        (72,'63','06','63',('+09610','-01369','+15273'),False),
        (81,'63','06','63',('+07372','-01321','+11360'),False),
        (87,'63','06','63',('+05262','-01257','+07380'),False),
        (89,'64','06','64',('   66','-01250','+07129'),False),
        (99,'64','06','64',('   66','-01214','+06636'),False),
        (114,'64','06','64',('   59','-00982','+04772'),False),
        (124,'64','06','64',('   57','-00880','+04085'),False),
        (142,'64','06','64',('   54','-00720','+03000'),False),(153,'64','','',blank,False),
        (159,'64','06','64',blank,True),(162,'64','','64',blank,True),
        (168,'64','05','64',blank,True),(174,'64','05','',blank,True),
        (181,'64','05','09',blank,True),(189,'64','05','09',('01201','00000','00000'),True),
        (222,'64','06','64',('   47','-00380','+01689'),False),(230,'64','06','64',blank,True),
        (242,'64','05','09',alarm,True),(250,'64','06','64',blank,False),
        (258,'64','06','64',blank,True),(274,'64','06','64',blank,False),
        (423,'66','06','60',('+00590','-00118','+00430'),False)]:
        sh.set_dsky(d,f,prog,verb,noun,rows,caution)
    for name,strength in [('Digits',1.08),('EL',.27),('Divider',.61)]:
        bpy.data.materials['BLOCK_DSKY.'+name].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=strength
    for fc in bpy.data.materials['BLOCK_DSKY.PROG'].node_tree.animation_data.action.fcurves:
        for pt in fc.keyframe_points:
            if pt.co.y>0:pt.co.y=1.25
    for o in d.children_recursive:
        clock(o)
        if o.get('tile')=='PROG':clock(o.active_material.node_tree)
        if o.name.startswith('BLOCK_DSKY.Key.'):
            for f,key in KEY_PRESSES:
                if o.name=='BLOCK_DSKY.Key.'+key:
                    for t,dy in [(-2,0),(0,KEY_TRAVEL),(2,0)]:
                        o.location.y=-.00665+dy
                        o.keyframe_insert('location',frame=f+t)
                    clock(o)
    k=_proxy('QUERY')
    rubber=k.mat('Rubber','202025',0,.33)
    tip=k.empty('Touch')
    k.box('Index',(0,.049,0),(.025,.098,.026),rubber,tip,bevel=.011)
    k.box('Fist',(0,.131,-.037),(.079,.116,.103),rubber,tip,bevel=.027)
    k.box('Cuff',(0,.217,-.035),(.111,.1,.112),k.mat('Ivory','D0C7B0'),tip,bevel=.029)
    k.cyl('Band',(0,.262,-.035),.061,.023,k.mat('Blue','204984',.43),tip,(pi/2,0,0))
    k.cyl('Arm',(0,.42,-.035),.064,.30,k.mat('Sleeve','CBBFA7'),tip,(pi/2,0,0))
    tip.rotation_euler=QUERY_ROT.to_euler()
    for f,x,y,z in [(1,.38,-.225,-.241),(28,.30,-.21,-.201),(34,.165,-.106,-.081),(36,.077,-.035,-.046),(38,.06861,-.00805,-.0454),(40,.082,-.04,-.048),(46,.189,-.178,-.166),(55,.33,-.225,-.225),(143,.32,-.225,-.198),(154,.118,-.098,-.073)]+[
        (f+df,KEYS[name][0],KEYS[name][1]+dy,KEYS[name][2]) for f,name in QUERY
        for df,dy in [(-2,-.022),(0,KEY_TRAVEL),(2,-.019)]]+[(200,.19,-.15,-.11),(217,.32,-.225,-.198),(230,.30,-.21,-.175),(237,.165,-.106,-.081),(239,.077,-.035,-.046),(241,.06861,-.00805,-.0454),(243,.082,-.04,-.048),(249,.189,-.178,-.166),(258,.33,-.225,-.225)]:
        tip.location=guide_pt(Vector((x,y,z))-Vector(QUERY_PAD))
        tip.keyframe_insert('location',frame=f)
    clock(tip)
    for rid,ctr,sgn in [('PILOT',ACA_POS,1),('RATE',TTCA_POS,-1)]:
        k=_proxy(rid)
        dark=k.mat('Grip','1C2021',.03,.26)
        light=k.mat('Cream','DECB9F')
        suit=k.mat('Ivory','C9C4AC')
        base=k.empty('Pivot',(ctr[0],ctr[1],ctr[2]-.129))
        k.box('Box',(0,0,-.065),(.149,.152,.101),dark,base,bevel=.01)
        k.cyl('Handle',(0,0,.09),.021,.18,light,base)
        k.box('Head',(0,-.011,.167),(.047,.066,.033),light,base,bevel=.011)
        k.box('Palm',(-.04*sgn,.049,.119),(.064,.09,.102),dark,base,bevel=.026)
        for i in range(4):
            k.box('Digit',(-.034*sgn,-.006,.148-i*.025),(.027,.060,.024),dark,base,bevel=.011)
            k.box('Tip',(0,-.033,.148-i*.025),(.052,.021,.024),dark,base,bevel=.01)
        if sgn>0:
            k.rod('Thumb',(-.016,.079,.149),(.03,.025,.177),.02,dark,base)
        else:
            joint=k.empty('Thumb joint',(-.002,.037,.158),parent=base)
            k.rod('Thumb',(.024,.045,-.016),(0,0,0),.022,dark,joint)
            k.rod('Pad',(0,0,0),(-.072,-.058,.021),.016,dark,joint)
            k.ball('Tip',(-.072,-.058,.021),.015,dark,joint)
            for f,a in [(399,-.51),(413,-.20),(419,-.046),(423,.05),(427,-.028),(447,-.49)]:
                joint.rotation_euler.z=a
                joint.keyframe_insert('rotation_euler',frame=f)
            clock(joint)
        k.cyl('Cuff',(-.042*sgn,.14,.129),.057,.108,suit,base,(pi/2,0,0),bevel=.009)
        k.cyl('Ring',(-.042*sgn,.197,.129),.059,.026,k.mat('Disconnect','A71428' if sgn>0 else '144A89',.42),base,(pi/2,0,0))
        k.cyl('Sleeve',(-.042*sgn,.396,.129),.065,.37,suit,base,(pi/2,0,0))
        if rid=='PILOT':
            for f,x,y in [(0,.01,-.012),(43,.015,-.011),(53,.013,-.014),(59,.002,-.007),(78,.004,-.01),(110,0.,-.003),(365,0,0),(391,.01,.004),(409,.061,-.038),(424,.06,-.012),(449,.003,.001),(520,-.04,.025),(544,.01,.012)]:
                base.rotation_euler=(x,y,0)
                base.keyframe_insert('rotation_euler',frame=f)
            clock(base)
        else:
            rod=k.empty('Rate',LM_ROD_POS)
            k.box('Base',(.713,-1.605,4.553),(.046,.093,.066),dark,None)
            k.cyl('Toggle',(0,0,-.005),.005,.041,light,rod)
            k.cyl('Tip',(0,0,.013),.008,.022,light,rod)
            for f,x in [(418,0),(423,.45),(426,0)]:
                rod.rotation_euler.x=x
                rod.keyframe_insert('rotation_euler',frame=f)
            clock(rod)

def build_base():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.render.resolution_x=3840
    sc.render.resolution_y=2160
    sc.render.resolution_percentage=100
    sc.render.fps=FPS
    sc.render.fps_base=1
    sc.render.compositor_device='CPU'
    sc.render.use_motion_blur=True
    sc.render.motion_blur_shutter=.5
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=6
    sc.cycles.transparent_max_bounces=12
    sc.cycles.diffuse_bounces=3
    sc.cycles.glossy_bounces=3
    sc.cycles.device='GPU'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=SPLICE_EXPOSURE
    sc.unit_settings.system='METRIC'
    _flight(sc)
    for sid in LENGTHS:_camera(sc,sid)
    _proxy_mare()
    _proxy_hull()
    _proxy_cabin()
    _proxy_inputs()
    sc.camera=bpy.data.objects['CAM_S1']
    sc.frame_start=1
    sc.frame_end=LENGTHS['S1']
    sc.frame_set(1)

def setup_shot(shot_id):
    sc=bpy.context.scene
    sid=shot_id.upper()
    sc.camera=bpy.data.objects['CAM_'+sid]
    sc.frame_start=1
    sc.frame_end=LENGTHS[sid]
    _shift(OFFSETS[sid])
    sc['scene_I_offset']=OFFSETS[sid]
    sc.render.motion_blur_shutter=.25 if sid in ('S3','S5','S6') else .5
    sc.frame_set(1)
