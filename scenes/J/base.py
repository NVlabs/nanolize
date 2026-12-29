"""J • The long shadow. Shared survey, measured fallback cameras and disposable stand-ins.
Coordinates in the apron notes are (u,v,z), converted by at(). z is height ABOVE PAVING.
Use aircraft() only for parts measured from the 001 tube centreline.
"""
from math import cos, sin, radians, sqrt
import random
import bpy
from mathutils import Vector
import shared

FPS = 24
FRAMES = {'S1':84, 'S2':140}
FILM_IN = {'S1':4251, 'S2':4335}
BEATS = {'S1':(1,15,29,43,57,71), 'S2':(1,15,29,43,57,71,85,99,113,127)}
LAST_BAR = 85                         # S2 local
HEADING = 205.
YAW = radians(65.)                    # -90 - 205 mod 360
ROOT = (0.,0.,5.15)
ROT = (0.,0.,YAW)
GROUND_Z = 0.
U = (cos(YAW), sin(YAW), 0.)        # aft, 025 true
V = (-sin(YAW), cos(YAW), 0.)       # to starboard, 295
def at(u,v,z=0.):
    return (U[0]*u+V[0]*v,U[1]*u+V[1]*v,z)
def uv(x,y,z=0.):
    return (x*U[0]+y*U[1], x*V[0]+y*V[1],z)
def aircraft(x,y,h=0.):
    return at(x,y,h+ROOT[2])
def bounds(u0,u1,v0,v1,z0,z1):
    pts = [at(x,y) for x in (u0,u1) for y in (v0,v1)]
    return ((min(p[0] for p in pts),min(p[1] for p in pts),z0),
            (max(p[0] for p in pts),max(p[1] for p in pts),z1))

# The late light is well after partiality.
UT = '17:16'
SUN_AZ, SUN_EL = 293., 2.
SUN_ANGLE = shared.SUN_DEG
SUN_VEC = (sin(radians(SUN_AZ))*cos(radians(SUN_EL)),cos(radians(SUN_AZ))*cos(radians(SUN_EL)),sin(radians(SUN_EL)))
SHADOW_PER_M = (-SUN_VEC[0]/SUN_VEC[2], -SUN_VEC[1]/SUN_VEC[2],0.)
WIND_FROM, WIND_SPEED = 200.,1.5
WIND = (WIND_SPEED*sin(radians(20)),WIND_SPEED*cos(radians(20)),0.)
WIND_UV = uv(*WIND)   # (1.4943, +0.1307, 0)
LENGTH, SPAN, HEIGHT, DIA = shared.LENGTH, shared.SPAN, shared.HEIGHT, shared.DIAMETER
NOSE_DOWN = 5.
def tip_at(x):
    a=radians(NOSE_DOWN)
    return (5.5+(x-5.5)*cos(a)-.389*sin(a),0.,ROOT[2]-1.3+.389*cos(a)+(x-5.5)*sin(a))
TIP, PROBE_TIP = tip_at(0),tip_at(-shared.PROBE)
CROWN = tuple((x,0,ROOT[2]+DIA/2) for x in shared.CROWN_X)
NOSE_U, MAIN_U = shared.NOSE_X,shared.MAIN_X
NOSE_R, MAIN_R = shared.NOSE_RADIUS,shared.MAIN_RADIUS
NOSE_AXLES = tuple((NOSE_U,s*shared.NOSE_SPACING/2,NOSE_R-shared.NOSE_SQUASH) for s in (-1,1))
MAIN_AXLES = tuple((MAIN_U+t*shared.MAIN_PITCH/2,s*shared.MAIN_TRACK/2+d*shared.MAIN_SPACING/2,MAIN_R-shared.MAIN_SQUASH)
                   for s in (-1,1) for t in (-1,1) for d in (-1,1))
JET_PREFIX = 'JET_001'
def parked(prefix=JET_PREFIX):
    return shared.concorde(position=ROOT,rotation=ROT,prefix=prefix,state='park',
                           lights=False,extended=False,reheat=False)

# Apron. Paving and margin survey in local (u0,u1,v0,v1), metres.
PAD = (-140.,180.,-220.,40.)
PLAIN = (-1450.,1450.,-570.,1050.)
TREES = (-880.,1080.,610.,940.)
TREE_H = (6.,9.)
SLAB = 5.6
SLOT_U, SLOT_V = .083, -26.
SLOT_W = .022
INSET = (SLOT_U-SLAB,SLOT_U+SLAB,SLOT_V-SLAB*.5,SLOT_V+SLAB*.5)
BED_Z = -.045
# Painted guide stripe. t = signed distance along it, d = across it toward the jet.
STRIPE_WIDTH = .100
STRIPE_O = (0.,SLOT_V)
STRIPE_ANGLE = radians(11.)
STRIPE_YAW = YAW+STRIPE_ANGLE
RUN = (-60.,80.)
MACRO_RUN = (-1.6,1.6)
PAINT_Z = .00085
PAD_TINT = '#938C80'             # neutral dry binder, sRGB in white light
LINE_TINT = '#D9D4BB'            # chalk, sRGB in white light
# Nominal u limits of damaged cement at paint level. Use joint_edges for the actual lip.
STRIPE_GAP = (.044,.118)
# signed t along stripe where SPALL owns a flush tar repair crossing underneath
TAR_T = (.234,.329)
# Thickness/motion envelopes on this common plane
CHOCK_SETS = ((17.95,0.,.79,.145),(35.,-4.16,.51,.178))   # u,v,width across v,toe height
CHOCK_AREAS = ((16.55,19.25,-1.65,.63),(32.85,37.25,-5.85,-3.69))

def stripe_uv(t,d=0.,z=0.):
    c,s=cos(STRIPE_ANGLE),sin(STRIPE_ANGLE)
    return (STRIPE_O[0]+c*t-s*d,STRIPE_O[1]+s*t+c*d,z)
def stripe(t,d=0.,z=0.):
    return at(*stripe_uv(t,d,z))
def stripe_td(u,v):
    """Inverse of stripe_uv on the paving. Positive d points towards the aircraft."""
    x,y=u-STRIPE_O[0],v-STRIPE_O[1]
    c,s=cos(STRIPE_ANGLE),sin(STRIPE_ANGLE)
    return (x*c+y*s, -x*s+y*c)

def joint_edges(v):
    """Top edges in u at given v, shared by the slabs and stripe around the break.
    Returns the nominal 22 mm saw cut away from the damaged length.
    """
    q=v-SLOT_V-.015
    k=1.-_ease(.037,.112,abs(q))
    a,b=SLOT_U-SLOT_W/2,SLOT_U+SLOT_W/2
    left=STRIPE_GAP[0]+.005*sin(109*q)+.0021*sin(291*q)+.0011*sin(728*q)
    right=STRIPE_GAP[1]+.004*cos(91*q)+.0032*sin(364*q)-.001*cos(672*q)
    return (a+k*(left-a), b+k*(right-b))

def tar_edges(d):
    """t edges of the flush mend at stripe cross-distance d. Only binding on the stripe."""
    a,b=TAR_T
    return (a+.17*d+.004*cos(218*d)-.0012*sin(510*d),
            b+.13*d+.007*sin(122*d)+.0018*cos(643*d))

FLAKE = stripe_uv(-.036,-.031,.004)
ROOTS = ((SLOT_U,SLOT_V+.055,-.012),(SLOT_U,SLOT_V+.173,-.012),(SLOT_U,SLOT_V-.245,-.012))
# Foreground dust flows screen right, following +u and a little +v (wind TO 020 true).
DUST_HIT = 57
DUST_CLOSE = (-1.6,1.6,-26.35,-25.70,0.,.115)
DUST_WIDE = (3.,19.,-99.,-90.,0.,.46)
BREEZE_PATH = ((8.1,-95.,.08),(11.90,-94.67,.075))
# People. Approximate centre of pelvis projected to paving, by S2 frame.
WALKS = (((1,5.50,-37.36),(43,4.28,-36.03),(74,3.65,-35.24),(140,3.61,-35.21)),
         ((1,6.77,-36.17),(43,7.63,-34.92),(79,8.23,-33.79),(140,8.28,-33.75)))
STATURE = (1.78,1.69)
HEEL_FRAMES = ((7,24,40,62),(15,33,51,72))  # S2 contacts, first person in WALKS closer
TICK_FRAME = 57
# Small distant twin on a far strip, looking nearly towards us. Centre of tube projected to ground.
VISITOR = (-13.,223.,0.)
VISITOR_YAW = YAW+radians(105.)
VISITOR_SIZE = (10.4,13.8,3.55)
TURNOUT = (-37.,4.,202.,253.)

# Cameras. Values are in the same apron frame. Angle is from +v towards +u.
LENS = {'S1':28.,'S2':125.}
LOC1 = (-.125,-26.60,.066)
END1 = (-.082,-26.345,.067)
# From the height of a low airport roof. The shadow of the bowed tip
# lands 107.6 m from the jet and is now in front of the lens.
LOC2 = (5.42,-263.,12.55)
END2 = (5.56,-263.48,12.57)
AIM2 = (24.65,0.,.20)
AIM2_END = (24.65,0.,.08)
SUBJECTS = {'S1':at(*FLAKE),'S2':at(33.,-.55,6.47)}
CAMERA_ZONES = {'S1':bounds(-1.08,.46,-27.50,-26.24,.025,.50),
                'S2':bounds(4.53,6.47,-264.26,-262.22,11.5,13.62)}
FSTOP = {'S1':6.3,'S2':5.6}
def _ease(a,b,x):
    t = min(1.,max(0.,(x-a)/(b-a)))
    return t*t*(3.-2.*t)
def _mix(a,b,x):
    return tuple(u+(v-u)*x for u,v in zip(a,b))

def wide_u(u,v):
    """Where a line of sight from mid S2 meets the aircraft centre plane v=0."""
    x,y,_ = _mix(LOC2,END2,.5)
    return x+(u-x)*(-y)/(v-y)

def camera_pose(sid,f):
    """Return (camera location, point on optical axis, focus distance), world m."""
    if sid=='S1':
        q=_ease(5,54,f)
        p=_mix(LOC1,END1,q)
        r=_ease(7,48,f)
        a=radians(19.55+.05*r)
        e=radians(10.44-15.47*r)
        axis=Vector(at(sin(a)*cos(e),cos(a)*cos(e),sin(e)))
        eye=Vector(at(*p))
        near=axis.dot(Vector(at(*FLAKE))-eye)
        focus_pull=_ease(16,42,f)
        distance=1/((1-focus_pull)/27.+focus_pull/near)
        return tuple(eye),tuple(eye+axis),distance
    q=_ease(4,82,f)
    p=at(*_mix(LOC2,END2,q))
    aim=at(*_mix(AIM2,AIM2_END,q))
    return p,aim,(Vector(aim)-Vector(p)).length

def _camera(sid):
    name = 'CAM_'+sid
    data = bpy.data.cameras.new(name)
    cam = bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(cam)
    data.lens = LENS[sid]
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=36.
    data.clip_start=.012 if sid=='S1' else .10
    data.clip_end=150000.
    data.dof.use_dof=True
    data.dof.aperture_fstop=FSTOP[sid]
    data.dof.aperture_blades=8
    for frame in range(1,FRAMES[sid]+1):
        p,aim,focus=camera_pose(sid,frame)
        cam.location=p
        cam.rotation_euler=(Vector(aim)-Vector(p)).to_track_quat('-Z','Y').to_euler()
        cam.keyframe_insert('location',frame=frame)
        cam.keyframe_insert('rotation_euler',frame=frame)
        data.dof.focus_distance=focus
        data.dof.keyframe_insert('focus_distance',frame=frame)
    return cam

_cloud_targets = []
CLOUD_KEYS = ((1,1.),(26,1.),(43,.91),(57,.62),(73,.41),(84,.39),(140,.39),(216,.39))
def cloud_fade(owner, path='energy', floor=.39):
    """Optional for look.apply(). Register an UNKEYED scalar on a light or node socket.
    setup_shot() bakes a single cloud crossing in S2 only, no scripts on render.
    Example: base.cloud_fade(sun.data, 'energy', .46) on a replacement lamp.
    """
    _cloud_targets.append((owner,path,float(getattr(owner,path)),floor))

def _cloud_keys(sid):
    # Look may have deleted the entire placeholder node tree. Resolve the base
    # targets by name only now, after assembly, without retaining stale sockets.
    s=bpy.context.scene
    targets=[]
    sun=s.objects.get('BASE_SUN')
    if sun and sun.type=='LIGHT' and sun.data.get('J_placeholder',False):
        targets.append((sun.data,'energy',10.,.39))
    w=s.world
    if w and w.use_nodes and w.node_tree:
        gleam=w.node_tree.nodes.get('BASE_Silver')
        if gleam and gleam.type=='MATH':
            targets.append((gleam.inputs[1],'default_value',1.,.012))
    for target,path,high,low in targets+_cloud_targets:
        try:
            for frame,value in CLOUD_KEYS:
                phase = 0. if sid=='S1' else (1.-value)/.61
                setattr(target,path,high*(1.-phase*(1.-low)))
                target.keyframe_insert(data_path=path,frame=frame)
        except ReferenceError:
            continue

def _activate(shot_id):
    s=bpy.context.scene
    s.camera=bpy.data.objects['CAM_'+shot_id]
    s.frame_start=1
    s.frame_end=FRAMES[shot_id]

def setup_shot(shot_id):
    _activate(shot_id)
    _cloud_keys(shot_id)
    bpy.context.scene.frame_set(1)

def _sky(s):
    w=bpy.data.worlds.new('BASE_Afterlight')
    w.use_nodes=True
    s.world=w
    t=w.node_tree
    def add(kind,*pos):
        n=t.nodes.new('ShaderNode'+kind)
        n.location=pos
        return n
    tex=add('TexCoord',-1120,250)
    sep=add('SeparateXYZ',-935,250)
    t.links.new(tex.outputs['Generated'],sep.inputs[0])
    alt=add('Math',-745,250)
    alt.operation='ABSOLUTE'
    t.links.new(sep.outputs['Z'],alt.inputs[0])
    sky=add('ValToRGB',-550,250)
    t.links.new(alt.outputs[0],sky.inputs[0])
    cr=sky.color_ramp
    cr.elements[0].color=(1.25,.685,.378,1.)
    cr.elements[1].color=(.041,.10,.22,1.)
    for p,c in ((.035,(.91,.73,.59)),(.115,(.47,.54,.72)),(.32,(.17,.30,.55))):
        cr.elements.new(p).color=(*c,1.)
    lp=add('LightPath',-580,-120)
    mix=add('MixRGB',190,235)
    t.nodes['Background'].location=(430,200)
    t.nodes['World Output'].location=(675,200)
    t.links.new(lp.outputs['Is Diffuse Ray'],mix.inputs[0])
    mix.inputs[2].default_value=(.045,.102,.205,1.)
    # Sky through the dusty opening. Extend that same bright patch into reflections.
    dot=add('VectorMath',-1000,600)
    dot.operation='DOT_PRODUCT'
    t.links.new(tex.outputs['Generated'],dot.inputs[0])
    dot.inputs[1].default_value=SUN_VEC
    distance=add('Math',-780,625)
    distance.operation='MAXIMUM'
    distance.inputs[1].default_value=0.
    t.links.new(dot.outputs['Value'],distance.inputs[0])
    hot=add('Math',-550,625)
    hot.operation='POWER'
    t.links.new(distance.outputs[0],hot.inputs[0])
    hot.inputs[1].default_value=154.
    extra=add('MixRGB',-235,610)
    extra.blend_type='ADD'
    t.links.new(sky.outputs[0],extra.inputs[1])
    t.links.new(hot.outputs[0],extra.inputs[0])
    extra.inputs[2].default_value=(.72,.54,.32,1)
    # A bright break in high cloud. Keep its full radiance for glossy rays.
    direction=add('VectorMath',-1070,940)
    direction.operation='DOT_PRODUCT'
    t.links.new(tex.outputs['Generated'],direction.inputs[0])
    elevation=radians(24.)
    direction.inputs[1].default_value=(
        sin(radians(SUN_AZ))*cos(elevation),cos(radians(SUN_AZ))*cos(elevation),sin(elevation))
    peak=add('Math',-840,940)
    peak.operation='POWER'
    peak.use_clamp=True
    t.links.new(direction.outputs['Value'],peak.inputs[0])
    peak.inputs[1].default_value=150.1
    gleam=add('Math',-591,940)
    gleam.operation='MULTIPLY'
    t.links.new(peak.outputs['Value'],gleam.inputs[0])
    gleam.inputs[1].default_value=1.
    gleam.name='BASE_Silver'
    bright=add('MixRGB',-348,940)
    bright.blend_type='ADD'
    t.links.new(gleam.outputs[0],bright.inputs[0])
    t.links.new(extra.outputs[0],bright.inputs[1])
    bright.inputs[2].default_value=(13.,12.7,12.2,1.)
    select=add('MixRGB',-98,701)
    t.links.new(lp.outputs['Is Glossy Ray'],select.inputs[0])
    t.links.new(extra.outputs[0],select.inputs[1])
    t.links.new(bright.outputs[0],select.inputs[2])
    t.links.new(select.outputs[0],mix.inputs[1])
    t.links.new(mix.outputs[0],t.nodes['Background'].inputs[0])
    sun=bpy.data.lights.new('BASE_SUN','SUN')
    ob=bpy.data.objects.new('BASE_SUN',sun)
    s.collection.objects.link(ob)
    ob.location=Vector(SUN_VEC)*250
    ob.rotation_euler=Vector(SUN_VEC).to_track_quat('Z','Y').to_euler()
    sun.angle=radians(SUN_ANGLE)
    sun.color=(1.,.59,.33)
    sun.energy=10.
    sun['J_placeholder']=True

REGIONS = ('JET','BLOCKS','APRON','SPALL','PAINT','WEEDS','LIFE','BACKS','VISITOR','PLAIN','GROVE')
def _proxy():
    cols={}
    for key in REGIONS:
        cols[key]=bpy.data.collections.new('PROXY_'+key)
        bpy.context.scene.collection.children.link(cols[key])
    mats={}
    def mat(code):
        if code not in mats:
            m=bpy.data.materials.new('PB_'+code)
            m.diffuse_color=shared._linear('#'+code)
            m.use_nodes=True
            bs=m.node_tree.nodes.get('Principled BSDF')
            bs.inputs['Base Color'].default_value=m.diffuse_color
            bs.inputs['Roughness'].default_value=.76 if code==PAD_TINT[1:] else .69
            mats[code]=m
        return mats[code]
    def box(key,name,p,size,color,angle=0.,lean=0.):
        name='PB_'+key+'_'+name
        me=bpy.data.meshes.new(name)
        a,b,c=[k*.5 for k in size]
        me.from_pydata([(x,y,z) for z in (-c,c) for y in (-b,b) for x in (-a,a)],[],
                       [(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)])
        me.materials.append(mat(color))
        ob=bpy.data.objects.new(name,me)
        cols[key].objects.link(ob)
        ob.location=at(*p)
        ob.rotation_euler=(0.,lean,YAW+angle)
        return ob
    def plate(key,name,r,z,thick,color):
        a,b,c,d=r
        return box(key,name,((a+b)/2,(c+d)/2,z-thick/2),(b-a,d-c,thick),color)
    # The silhouette, stance and real shadow lengths matter even at blockout.
    # Disposable shared proxy, entirely separate from JET_001. Never dress this copy.
    prev=set(bpy.data.objects)
    parked('PB_JET')
    for ob in set(bpy.data.objects)-prev:
        for col in list(ob.users_collection): col.objects.unlink(ob)
        cols['JET'].objects.link(ob)
    for u,v,span,height in CHOCK_SETS:
        radius,z=(NOSE_R,NOSE_AXLES[0][2]) if u==NOSE_U else (MAIN_R,MAIN_AXLES[0][2])
        offset=.097+sqrt(radius**2-(z-height)**2)
        if u==MAIN_U:
            offset+=shared.MAIN_PITCH/2
        for side in (-1.,1.):
            box('BLOCKS','Chock',(u+side*offset,v,height/2),(.2,span,height),'AB823F')
    a,b,c,d=PAD
    l,h,k,m=PLAIN
    for r in ((l,a,k,m),(b,h,k,m),(a,b,k,c),(a,b,d,m)):
        plate('PLAIN','Ground',r,-.047,.55,'AC8866')
    plate('APRON','Bed',PAD,BED_Z,.24,'574F49')
    l,h,k,m=INSET
    for r in ((a,l,c,d),(h,b,c,d),(l,h,c,k),(l,h,m,d)):
        plate('APRON','Slabs',r,0,-BED_Z,PAD_TINT[1:])
    for r in ((l,SLOT_U-SLOT_W/2,k,m),(SLOT_U+SLOT_W/2,h,k,m)):
        plate('SPALL','Concrete',r,0,-BED_Z,PAD_TINT[1:])
    for u in range(-16,18):
        x=SLOT_U+SLAB*u
        # Suppress the reserved SPALL slot, including any joint decal.
        for lo,hi in (((-202.,d),) if u else ((-202.,k),(m,d))):
            box('APRON','Joint',(x,(lo+hi)/2,.0001),(.016,hi-lo,.0002),'635C52')
    for n in range(-32,12):
        box('APRON','Joint',(20.,SLOT_V+SLAB*(n+.5),.0001),(222.,.014,.0002),'635C52')
    for t0,t1 in ((RUN[0],MACRO_RUN[0]),(MACRO_RUN[0],-.079),(-.072,.021),(.028,.040),
                  (.126,TAR_T[0]),(TAR_T[1],MACRO_RUN[1]),(MACRO_RUN[1],RUN[1])):
        key='APRON' if t0<MACRO_RUN[0] or t1>MACRO_RUN[1] else 'PAINT'
        box(key,'Stripe',stripe_uv((t0+t1)/2,0,PAINT_Z/2),(t1-t0,STRIPE_WIDTH,PAINT_Z),LINE_TINT[1:],STRIPE_ANGLE)
    box('SPALL','Old seal',stripe_uv(sum(TAR_T)/2,0,.00003),(.095,.28,.00006),'635852',STRIPE_ANGLE+.11)
    # A wedge of lifted paint. The free edge runs through the focus mark,
    # then drops back to the stripe. Its long shadow anticipates S2.
    lip=box('PAINT','Flake',FLAKE,(.06,.034,.001),'EDE9D5',STRIPE_ANGLE)
    vs,fs=[],[]
    for i in range(25):
        x=(i-12)/12
        w=max(.01,(1.-x*x)**.59)*(1+.22*x+.053*sin(16*x))
        for j in range(6):
            t=j/5
            d=.003-.034*w*(1.-t)+.005*x
            z=.0008+.0032*(1.-x*x)**.65*(1.-t)**2
            vs.append((x*.031,d+.031,z-.004))
            if i and j:
                q=len(vs)-1
                fs.append((q-7,q-1,q,q-6))
    lip.data.clear_geometry()
    lip.data.from_pydata(vs,[],fs)
    lip.modifiers.new('Brittle edge','SOLIDIFY').thickness=.00052
    box('SPALL','Seal',(SLOT_U,SLOT_V,-.024),(SLOT_W,SLAB,.024),'594F40')
    rng=random.Random(376)
    for i,root in enumerate(ROOTS):
        for j in range(9):
            ang=rng.uniform(-.31,1.27)
            height=rng.uniform(.042,.090)*(1 if i==0 else .50)
            y=root[1]+rng.uniform(-.017,.017)
            blade=box('WEEDS','Blade',(root[0],y,0.),(.0018,.0008,height),
                      rng.choice(('92753C','78763A','9C9946','BC9252')),0,ang)
            # Keep the footprint inside the slot. Break the fan silhouette.
            verts,faces=[],[]
            for level in range(9):
                t=level/8
                w=.00095*(1.-.94*t*t)
                bx=height*(.15+.24*sin(j*9+i))*t*t
                by=height*.18*cos(7*j+i)*t*t
                for dx,dy in ((-1,-1),(1,-1),(1,1),(-1,1)):
                    verts.append((bx+dx*w,by+dy*w*.31,height*t))
                if level:
                    for a in range(4):
                        b=(a+1)%4
                        h=4*level
                        faces.append((h-4+a,h-4+b,h+b,h+a))
            blade.data.clear_geometry()
            blade.data.from_pydata(verts,[],faces)
            blade.location=at(root[0],y,-.006)
            for f,delta in ((1,.10),(21,0.),(53,.30),(71,.065),(88,.15),(216,.12)):
                blade.rotation_euler.y=ang+delta
                blade.keyframe_insert('rotation_euler',index=1,frame=f+j%5)
    husk=box('LIFE','Husk',(-.16,-26.11,.001),(.014,.0025,.002),'A18C62')
    for f,x,z,angle in ((1,-.19,.001,.15),(36,-.184,.001,.18),(45,-.137,.009,.41),
                        (52,-.096,.001,.93),(59,-.061,.004,1.28),(65,-.031,.001,1.51),
                        (77,-.015,.001,1.67)):
        husk.location=at(x,-26.113+.087*(x+.19),z)
        husk.rotation_euler.z=YAW+angle
        husk.keyframe_insert('location',frame=f)
        husk.keyframe_insert('rotation_euler',index=2,frame=f)
    # Timed, local stand-in for the wisp so the focus pull and the sun can
    # be judged against it. No card, no light, no full-frame atmosphere.
    def wisp(name,dims,positions,density):
        ob=box('LIFE',name,positions[0][1],dims,'B9A991',.087)
        m=bpy.data.materials.new('PB_LIFE_'+name)
        ob.data.materials[0]=m
        m.use_nodes=True
        tree=m.node_tree
        tree.nodes.clear()
        def node(kind):
            return tree.nodes.new('ShaderNode'+kind)
        link=tree.links.new
        xyz=node('TexCoord').outputs['Generated']
        radius=node('VectorMath')
        radius.operation='DISTANCE'
        link(xyz,radius.inputs[0])
        radius.inputs[1].default_value=(.5,.5,.5)
        edge=node('MapRange')
        link(radius.outputs['Value'],edge.inputs[0])
        edge.inputs[1].default_value=.08
        edge.inputs[2].default_value=.5
        edge.inputs[3].default_value=density
        edge.inputs[4].default_value=0
        edge.interpolation_type='SMOOTHERSTEP'
        noise=node('TexNoise')
        link(xyz,noise.inputs[0])
        noise.inputs['Scale'].default_value=5
        gaps=node('MapRange')
        link(noise.outputs[0],gaps.inputs[0])
        gaps.inputs[1].default_value=.41
        gaps.inputs[2].default_value=.61
        product=node('Math')
        product.operation='MULTIPLY'
        link(gaps.outputs[0],product.inputs[0])
        link(edge.outputs[0],product.inputs[1])
        haze=node('VolumeScatter')
        link(product.outputs[0],haze.inputs['Density'])
        haze.inputs['Color'].default_value=(.86,.72,.52,1)
        haze.inputs['Anisotropy'].default_value=.55
        link(haze.outputs[0],node('OutputMaterial').inputs['Volume'])
        for frame,pos in positions:
            ob.location=at(*pos)
            ob.keyframe_insert('location',frame=frame)
        fade=(((1,.42),(24,.85),(45,1.),(62,.68),(82,0.)) if name=='Breeze'
              else ((1,0.),(35,.15),(49,.92),(57,1.),(68,.78),(81,0.)))
        for frame,amount in fade:
            edge.inputs[3].default_value=density*amount
            edge.inputs[3].keyframe_insert('default_value',frame=frame)
    for i in range(2):
        path=[]
        for frame in (1,33,45,57,69,84):
            dx=(frame-DUST_HIT)*.0133-i*.072
            path.append((frame,(FLAKE[0]+dx,FLAKE[1]+dx*.087-.007+i*.012,.013+i*.009+.0018*sin(frame*.33))))
        wisp('Dust'+str(i),(.26-i*.064,.039,.021),path,12.-i*4)
    wisp('Breeze',(7.6,1.17,.40),[(1,(8.1,-95.,.21)),(43,(10.36,-94.8,.23)),
         (82,(11.90,-94.67,.235))],.22)
    # Blocking silhouettes let camera and lighting see the separation and the cast shapes.
    for i,(path,H) in enumerate(zip(WALKS,STATURE)):
        shirt='D6D6C0' if i==0 else 'C9C3D3'
        cloth='292C34' if i==0 else '414139'
        # Block the heel contacts and the opposing arm swing. Even these
        # simple bars must cast two different rhythms on the paving.
        bearing=.68 if i==0 else -.56
        def point(f):
            for (a,x,y),(b,u,v) in zip(path,path[1:]):
                if f<=b:
                    t=(f-a)/(b-a)
                    return (x+t*(u-x),y+t*(v-y))
            return path[-1][1:]
        def person(label,size,col):
            return box('BACKS',label,(0,0,0),size,col,bearing)
        def place(ob,f,x,y,z,pitch=0.,twist=0.):
            ob.location=at(x,y,z)
            ob.rotation_euler=(pitch,0,YAW+bearing+twist)
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_euler',frame=f)
        torso=person('Shirt',(.421,.246,.58),shirt)
        head=person('Head',(.182,.206,.266),'352728')
        neck=person('Neck',(.125,.134,.116),'6B4A37')
        hem=person('Hem',(.40,.088,.145),shirt) if i else None
        sides=[]
        for sign in (-1,1):
            sides.append((sign,person('Trouser',(.147,.174,.92),cloth),
                          person('Shoe',(.126,.265,.089),'282731'),
                          person('Sleeve',(.112,.21,.27),shirt),
                          person('Elbow',(.09,.114,.34),'6B4A37')))
        last=HEEL_FRAMES[i][-1]+9
        for f in range(1,last+1,2):
            x,y=point(f)
            phase=(f-HEEL_FRAMES[i][0])*.18
            stride=1-_ease(last-20,last,f)
            bob=.022*sin(phase)**2*stride
            place(torso,f,x,y,H-.589+bob,.055,.065*sin(phase)*stride)
            place(neck,f,x,y+.025,H-.271+bob,.06)
            place(head,f,x,y+.038,H-.133+bob,.06)
            if hem:
                lift=_ease(27,37,f)*(1-_ease(38,51,f))
                place(hem,f,x+.042+.055*lift,y-.12,H-.874+bob+.059*lift,.14+.55*lift)
            for sign,leg,foot,arm,elbow in sides:
                contacts=list(HEEL_FRAMES[i])
                contacts=[contacts[0]-17]+contacts+[last,last+17]
                # One foot rests while the other advances to the next mark.
                heel=1 if sign<0 else 0
                left,mid,right=contacts[heel:heel+3]
                if f>=right:
                    left,mid,right=contacts[heel+2:heel+5]
                if f>=right and heel==0:
                    left,mid,right=contacts[4:7]
                t=_ease(mid,right,f)
                fx,fy=_mix(point(left+5),point(min(last,right+5)),t)
                xoff=sign*.096*cos(bearing)
                yoff=sign*.096*sin(bearing)
                dx,dy=fx-x,fy-y
                rise=.075*sin(t*3.14159)
                place(foot,f,fx+xoff,fy+yoff,.042+rise)
                place(leg,f,x+xoff+dx*.5,y+yoff+dy*.5,.478+.5*(rise+bob),
                      (-sin(bearing)*dx+cos(bearing)*dy)*1.12)
                swing=.36*sign*cos(phase)*stride
                for limb,dist in ((arm,.14),(elbow,.41)):
                    place(limb,f,x+sign*.246*cos(bearing)-sin(bearing)*dist*swing,
                          y+sign*.246*sin(bearing)+cos(bearing)*dist*swing,H-.31-dist+bob,swing)
    x,y,z=VISITOR
    plate("PLAIN","Turnout",TURNOUT,0.,.26,"746953")
    box('VISITOR','Cabin',(x,y,1.58),(10.4,1.5,1.57),'A9A398',VISITOR_YAW-YAW)
    box('VISITOR','Tail',(x-1.,y+4.0,2.51),(1.37,.24,2.1),'908C84',VISITOR_YAW-YAW,.32)
    box('VISITOR','Wing',(x,y,1.05),(1.7,13.8,.20),'8F8D80',VISITOR_YAW-YAW)
    for side in (-1,1):
        box('VISITOR','Gear',(x+side*2.12,y,.54),(.2,.26,1.08),'64584F')
        box('VISITOR','Hub',(x+side*2.12,y,.23),(.26,.46,.46),'64584F')
        box('VISITOR','Pod',(x+side*2.12,y,1.34),(1.9,.77,.92),'A9A398',VISITOR_YAW-YAW)
    for i in range(80):
        x,y=rng.uniform(-215,450),rng.uniform(145,315)
        if -10.<wide_u(x,y)<57.: continue
        if TURNOUT[0]-7<x<TURNOUT[1]+7 and TURNOUT[2]-2<y<TURNOUT[3]+2: continue
        box('PLAIN','Scrub',(x,y,.36),(rng.uniform(2,13),3.,rng.uniform(.62,1.18)),'6D674C')
    # The lighting tests need a dry, broken reflection to judge the casting
    # angle by. Keep the same scale and values through the two proxy slabs.
    for code,sc,low,high in ((PAD_TINT[1:],.17,.772,.805),(LINE_TINT[1:],140.,.71,.76),('EDE9D5',340.,.52,.79)):
        nt=mats[code].node_tree
        bs=nt.nodes.get('Principled BSDF')
        grain=nt.nodes.new('ShaderNodeTexNoise')
        nt.links.new(nt.nodes.new('ShaderNodeNewGeometry').outputs['Position'],grain.inputs[0])
        grain.inputs['Scale'].default_value=sc
        grain.inputs['Detail'].default_value=5
        remap=nt.nodes.new('ShaderNodeMapRange')
        nt.links.new(grain.outputs[0],remap.inputs[0])
        remap.inputs[1].default_value=.32
        remap.inputs[2].default_value=.66
        remap.inputs[3].default_value=low
        remap.inputs[4].default_value=high
        nt.links.new(remap.outputs[0],bs.inputs['Roughness'])
    # Thumbnail value separation for distant support shapes.
    for code in ('A9A398','908C84','8F8D80','64584F','6D674C','AC8866','746953'):
        if code not in mats: continue
        bs=mats[code].node_tree.nodes.get('Principled BSDF')
        bs.inputs['Emission Color'].default_value=(.153,.14,.12,1.)
        nt=mats[code].node_tree
        nt.links.new(nt.nodes.new('ShaderNodeLightPath').outputs['Is Camera Ray'],bs.inputs['Emission Strength'])
        bs.inputs['Specular IOR Level'].default_value=.055
    # Place the broken skyline in projection. Leave low air about the neck and two backs.
    # Preview the value of dust-filled air on distant masses only. The actual
    # GROVE material and aerial perspective belong to the later passes.
    for i in range(132):
        v=rng.uniform(TREES[2]+9,TREES[3]-10)
        if i<57:
            x=rng.uniform(*rng.choice([(-14,-9),(-10,-6),(5,9),(12,13),(17,28),(25,32),(39,42),(59,66)]))
            u=LOC2[0]+(x-LOC2[0])*(v-LOC2[1])/(-LOC2[1])
        else:
            u=rng.uniform(-364,1020)
            if -14.<wide_u(u,v)<66.:continue
        height=rng.uniform(*TREE_H)
        hue=rng.choice(('697266','525B52','606858','626A5B','4C584F'))
        def stand(name,p,size,col,angle=0.,lean=0.):
            ob=box('GROVE',name,p,size,col,angle,lean)
            bs=ob.active_material.node_tree.nodes.get('Principled BSDF')
            bs.inputs['Emission Color'].default_value=(.22,.202,.181,1.)
            nt=ob.active_material.node_tree
            if not bs.inputs['Emission Strength'].is_linked:
                nt.links.new(nt.nodes.new('ShaderNodeLightPath').outputs['Is Camera Ray'],bs.inputs['Emission Strength'])
            return ob
        stand('Bole',(u,v,1.95),(.68,.72,4.09),'554835')
        span=rng.uniform(5.,12.)
        for j in range(3):
            a=(j-1)*span*.33
            size=height*rng.uniform(.29,.50)
            top=height if j==1 else height*rng.uniform(.66,.96)
            leaf=stand('Crown',(u+a,v+j,top-size*.5),
                       (span*rng.uniform(.43,.68),5.,size),hue,rng.uniform(-.4,.4),rng.uniform(-.24,.24))
            # A fraction of a metre of apparent displacement at ~1 km.
            if i<57:
                for f in range(1,227,9):
                    leaf.delta_location.z=.134*sin(f*.19+u*.21)+.048*sin(f*.38+v)
                    leaf.keyframe_insert('delta_location',index=2,frame=f)

def build_base():
    s=bpy.context.scene
    r=s.render
    r.engine='CYCLES'
    r.resolution_x,r.resolution_y,r.resolution_percentage=3840,2160,100
    r.fps=24
    r.fps_base=1.
    r.compositor_device='CPU'
    r.motion_blur_shutter=.5
    r.use_motion_blur=True
    s.cycles.samples=128
    s.cycles.use_denoising=True
    s.cycles.max_bounces=6
    s.cycles.diffuse_bounces=2
    s.cycles.glossy_bounces=3
    s.cycles.transmission_bounces=4
    s.cycles.sample_clamp_indirect=5.
    s.cycles.caustics_reflective=False
    s.cycles.caustics_refractive=False
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    _cloud_targets.clear()
    _sky(s)
    _proxy()
    for sid in FRAMES: _camera(sid)
    _activate('S1')
    s.frame_set(1)
