"""Gando, 05:35 UT. All staging numbers here use apron (s,t,h) in metres.
s = station aft of the raised nose datum, t = starboard, h = above pavement.
W converts to true east,north,up.
"""
import math
from math import sin, cos, sqrt, pi, radians, hypot
import bpy
from mathutils import Vector, Matrix
import shared

HEADING = 21.
YAW = radians(-90.-HEADING)
ROT = (0.,0.,YAW)
ORIGIN = (0.,0.,0.)
AXIS_H = -shared.GROUND
JET_POS = (0.,0.,AXIS_H)
PREFIX = 'JET_A'
LENGTH, SPAN, HEIGHT = shared.LENGTH, shared.SPAN, shared.HEIGHT
RADIUS = shared.DIAMETER/2
SUN_AZ, SUN_EL = 59., -7.
WIND_FROM, WIND_SPEED = 20.,10.
WIND = (cos(radians(HEADING-WIND_FROM)),sin(radians(HEADING-WIND_FROM)),0.) # unit in apron coordinates
BAY, GRID = 5., (.64,-2.16)
APRON = (-129.36,170.64,-87.16,62.84) # s_min,s_max,t_min,t_max
STRIPE_T, STRIPE_W = -1.22,.115
EDGE_T = -24.55
LANE_T = 48.
TAXI_T, TAXI_W = 91.,23.
RUNWAY_T, RUNWAY_W, RUNWAY_L = 259.,45.,3100.
THRESHOLDS = (1530.,-1570.) # 03, 21
COAST_T = 740.
SEA_H = -25.
HANGAR = (424.,463.,7.) # centres and full sizes of staged distant landmarks
HANGAR_SIZE = (62.,48.,14.)
SHED = (479.,470.,3.2)
SHED_SIZE = (29.,32.,6.4)
TERMINAL = (-60.,-173.,4.5)
TERMINAL_SIZE = (144.,36.,9.)
TOWER = (-48.,-162.,11.)
TOWER_SIZE = (9.,9.,22.)
TRANSPORTS = ((353.,419.,.47),(380.,404.,.62)) # s,t,yaw
BLUE_T = (TAXI_T-TAXI_W/2-1.,TAXI_T+TAXI_W/2+1.)
SERVICE_POOLS = ((14.,57.,3.8),(31.,57.,3.8))
PASS = (9.,5.3) # s at local f1, m/s along s
NOSE_DUST = ((-.30,-2.25,3.07),(7.85,-.74,3.77))
LOW_DUST = ((27.,-10.,.02),(42.,-7.4,.82))
RAKE_DUST = ((30.,-16.,4.8),(43.,-1.5,7.45))
MAST = (46.2,-20.5,7.)
MAST_TARGET = (16.,0.,6.2)
WORK_W = 21000.
WORK_CONE = 83.
WORK_RADIUS = .50
WORK_SPECULAR = .46
WORK_RGB = (1.,.44,.16)
STAIR = (18.88,-6.15,0.)
STAIR_SIZE = (2.02,6.22,3.13)
STAIR_YAW = radians(-8.)
LANDING_H = 2.16
DOOR = (11.50,-1.33,5.384)
NAME = (9.50,-1.15,5.69)
CART = (12.74,-2.85,0.)
CART_SIZE = (3.68,1.72,1.86)
CART_YAW = radians(7.)
NOSE_X, MAIN_X = shared.NOSE_X, shared.MAIN_X
NOSE_R, MAIN_R = shared.NOSE_RADIUS, shared.MAIN_RADIUS
NOSE_Y, MAIN_Y = shared.NOSE_SPACING/2, shared.MAIN_TRACK/2
MAINS = [(MAIN_X+i*shared.MAIN_PITCH/2,k*MAIN_Y+j*shared.MAIN_SPACING/2,MAIN_R-shared.MAIN_SQUASH)
         for i in (-1,1) for k in (-1,1) for j in (-1,1)]
NOSE_WHEELS = [(NOSE_X,k*NOSE_Y,NOSE_R-shared.NOSE_SQUASH) for k in (-1,1)]
PLUG = (NOSE_X,-.144,1.92)
HOSE_D = .128
HOSE_SOCKET = (1.77,-.63,1.31) # in cart coordinates
HOSE_WAY = ((14.79,-3.37,1.188),(14.93,-3.23,.78),(14.87,-3.01,.325),
            (14.92,-2.78,.116),(15.11,-2.53,.064),(15.96,-2.23,.064),
            (16.71,-1.69,.064),(17.06,-1.10,.074),(17.26,-.84,.265),
            (17.47,-.65,.874),(17.66,-.49,1.552),PLUG)
INLET_Y = (-6.30,-4.90,4.90,6.30)
INLET_W = 1.36
INLET_RETURN_T = 7.017 # outer fence reaches 7.0015
INLET_TOP, INLET_BOTTOM = (35.032,4.07),(36.53,2.91)  # s,h of raked intake lip
AUX = ((38.40,2.614),(39.476,2.817))
CROWN_X = shared.CROWN_X
PORT_D = shared.PORT_D
CROWN_H = AXIS_H+RADIUS
CLOVER_X = CROWN_X[1]
CLOVER = (CLOVER_X,0.,CROWN_H)
DXY = shared.CLOVER_OFFSET
PANES = ((DXY,0.),(0.,DXY),(-DXY,0.),(0.,-DXY),(0.,0.))
CATCH = (35.589,-.0509,CROWN_H+.00305) # polished outer edge of aft lens
MATCH = (.62,.44) # screen, from top left
WORKER = (34.80,.127)
OTHER = (39.32,.13)
BRACE = (35.14,-.27)
CUFF_RADII = (.049,.063) # inside, outside
CUFF_WIDTH = .030
CUFF_OVERLAP = .035
STATIONS = tuple((s,0.,CROWN_H+.0036) for s in CROWN_X)
FPS = 24
FRAMES = dict(S1=98,S2=126,S3=84,S4=139)
FIRST = dict(S1=1,S2=99,S3=225,S4=309)
BEATS = {k:tuple(1+round(24*round(60*n/103,3))-f+1 for n in range(32)
              if f <= 1+round(24*round(60*n/103,3)) < f+FRAMES[k]) for k,f in FIRST.items()}

def W(*p):
    """Apron point or direction to world. W(s,t,h) or W(vector)."""
    s,t,h = p[0] if len(p)==1 else p
    return Vector((cos(YAW)*s-sin(YAW)*t,sin(YAW)*s+cos(YAW)*t,h))

def local(*p):
    x,y,z = p[0] if len(p)==1 else p
    return Vector((cos(YAW)*x+sin(YAW)*y,-sin(YAW)*x+cos(YAW)*y,z))

def aircraft(p):
    """shared.py aircraft point (z relative to tube) to world."""
    return W(p)+Vector(JET_POS)

def package(rid):
    """Optional. Everything parented directly to root uses apron coordinates."""
    c=bpy.data.collections.new(rid)
    bpy.context.scene.collection.children.link(c)
    root=bpy.data.objects.new(rid+'_Apron',None)
    c.objects.link(root)
    root.rotation_euler=ROT
    return c,root

def skin(x,theta,d=0.,nose=None):
    """Parked Monocoque in APRON coordinates. theta radians from crown towards starboard.
    Ideal smooth profile. Actual 160-sided mesh may be up to .28 mm below it.
    """
    w,k,h=shared._hermite(shared._LOW,x)
    p=Vector((x,(w+d)*sin(theta),(h+k)/2+((h-k)/2+d)*cos(theta)))
    if nose or (nose is None and x<=shared.NOSE_JOINT):
        p=drooped(p)
    return p+Vector(JET_POS)

def drooped(p):
    pivot=Vector((shared.NOSE_JOINT,0.,-1.3))
    return pivot+Matrix.Rotation(radians(-5),3,'Y')@(Vector(p)-pivot)

def probe(x):
    return drooped((x,0.,-.911))+Vector(JET_POS)

RIBBONS = (probe(-.84),skin(3.41,-2.19,.004),skin(4.63,-2.52,.004),skin(6.25,-2.93,.004))
TAG_L = (.86,.49,.62,.47)

def roof(t):
    return AXIS_H+sqrt(max(0.,RADIUS**2-t*t))

def bare_roof(t):
    """Contact height on the actual 160-sided midbody around the instruments.
    For a dust grain or paint fleck. Use roof(t) for the ideal smooth surface.
    """
    step=math.tau/160.
    a=(math.floor(math.asin(t/RADIUS)/step)+.5)*step
    return AXIS_H+(RADIUS*cos(step*.5)-t*sin(a))/cos(a)

def pane_surface(i,x,y):
    """Actual tangent top height over the clover glass at absolute apron s,t."""
    u,v=PANES[i]
    z=roof(v)-AXIS_H
    return AXIS_H+(RADIUS*(RADIUS+.0036)-v*y)/z

def polish_h(x,y):
    """Drape envelope at clover. Smooths the shoulder over ~5 mm for a soft rag."""
    h=roof(y)
    for i,(u,v) in enumerate(PANES):
        r=.016 if i==4 else .050
        d=hypot(x-CLOVER_X-u,y-v)-r
        a=max(0.,min(1.,1.-max(d,0.)/(.005 if i==4 else .011)))
        h=max(h,roof(y)+(pane_surface(i,x,y)-roof(y))*a)
    return h

# Blocking: (frame, apron offsets from station two in cm, lift in cm,
# pressure 0..1, heading of fingers in degrees from aft towards starboard).
# Carry a stroke across the cut from S3 84 to S4 1. Let the last edge peel.
STROKE = (
    (-12,-9,6,0,.35,-34), (1,-6.5,-.5,0,.6,-37),
    (15,-1,-8.2,0,.87,-43), (26,5.8,-6.4,0,1,-36),
    (36,7.2,.5,0,.72,-31), (47,2.,6.7,0,.55,-32),
    (58,-4.5,7.,0,.65,-35), (70,-9.,4.,0,.44,-38),
    (84,-6.85,.05,0,.58,-37), (94,1.,-3.3,0,.88,-41),
    (100,6.6,-2.6,0,1.,-35), (105,7.55,-1.,.06,.67,-35),
    (112,4.,3.,1.5,.05,-36), (120,-4.,9.,6.,0.,-41),
    (128,-11.8,13.5,10.5,0.,-47), (144,-16.,15.,12.8,0.,-49),
    (163,-17.,17.,11.,0.,-50), (185,-15.,15.,9.,0.,-48),
    (201,-13.,10.,5.,0.,-41), (216,-7.,5.,.2,.13,-35),(227,-6.,0.,0.,.51,-36))

def _spline(rows,f):
    j=next((i for i in range(1,len(rows)) if f<=rows[i][0]),len(rows)-1)
    a,b,c,d=(rows[max(0,min(k,len(rows)-1))] for k in range(j-2,j+2))
    step=c[0]-b[0]
    t=max(0.,min(1.,(f-b[0])/step))
    return tuple(b[i]+(c[i]-b[i])*t*t*(3-2*t)+step*t*(1-t)*(
        (1-t)*(c[i]-a[i])/(c[0]-a[0])-t*(d[i]-b[i])/(d[0]-b[0])) for i in range(1,len(b)))

def polish(f):
    """Build-time contact rig. Returns APRON vectors. Key or bake, never a handler.
    pad = sole of compressed cloth. yaw in radians. Left thumb on -t side.
    """
    x,y,lift,press,yaw=_spline(STROKE,f)
    x,y=x*.01+CLOVER_X,y*.01
    lift=max(0.,lift*.01)
    press=max(0.,min(1.,press))
    pad=Vector((x,y,polish_h(x,y)+lift))
    yaw=radians(yaw)
    reach=Vector((cos(yaw),sin(yaw),0.))
    wrist=pad-.110*reach+Vector((0.,0.,.059-.012*press-.017*min(lift/.08,1.)))
    shoulder=Vector((35.096+.38*(x-CLOVER_X),.315+y*.24,7.001+lift*.47-.032*press))
    # Anatomical two-link arm with elbow falling outwards.
    arm=wrist-shoulder
    al=arm.length
    unit=arm.normalized()
    bias=Vector((-.13,1.,-.6))
    pole=(bias-unit*unit.dot(bias)).normalized()
    along=(.321**2-.266**2+al**2)/(2.*al)
    elbow=shoulder+unit*along+pole*sqrt(max(0.,.321**2-along**2))
    cuff=elbow.lerp(wrist,.33)
    return dict(pad=pad,yaw=yaw,pressure=press,lift=lift,wrist=wrist,
                elbow=elbow,cuff=cuff,shoulder=shoulder)

# (lens, aperture, subject, staging zone in apron coordinates, camera keyframes)
# camera row = frame, station,t,height, target s,t,h, focus s,t,h
CAMERAS = {
 'S1':(40.,3.8,(6.78,-1.,5.54),((6.7,-14.1,.63),(13.4,-8.6,3.6)),[
    (1,8.35,-10.92,1.19,2.70,-.23,4.67,1.30,-.26,3.95),
    (29,9.49,-12.07,1.36,4.02,-.19,5.10,3.25,-.59,4.37),
    (49,10.30,-12.39,1.56,5.87,-.23,5.51,7.24,-1.,5.47),
    (77,11.39,-11.07,1.99,8.01,-.53,5.48,*NAME),
    (98,11.78,-10.11,2.03,8.44,-.60,5.40,*NAME)]),
 'S2':(31.,4.8,(34.87,.127,6.928),((-8.2,-45.65,.22),(-2.6,-41.3,3.1)),[
    (1,-6.37,-43.84,.78,21.69,0.,6.80,19.,-1.2,5.12),
    (58,-5.53,-43.58,1.02,22.27,0.,6.83,24.,-1.1,5.50),
    (126,-4.32,-43.20,1.39,23.06,0.,6.88,32.,-.67,6.34)]),
 'S3':(38.,6.3,STATIONS[1],((30.95,-7.1,12.8),(35.15,-3.04,18.)),[
    (1,32.81,-5.32,15.92,36.96,.11,6.64,36.,.05,6.68),
    (43,33.05,-5.09,15.60,36.80,.08,6.66,35.7,.04,6.68),
    (84,33.34,-4.87,15.31,36.58,.045,6.68,35.5,0.,6.67)]),
 'S4':(70.,10.,STATIONS[1],((34.40,-1.23,6.88),(35.94,-.17,8.20)),[
    (1,35.008,-.576,7.49,35.448,.009,6.604,35.45,-.04,6.627),
    (48,35.022,-.581,7.469,35.463,.003,6.602,35.495,-.03,6.608),
    (98,35.049,-.581,7.429,35.497,-.009,6.599,35.55,-.047,6.601),
    (126,35.057,-.58,7.421,35.516,-.026,6.596,*CATCH),
    (139,35.059,-.5795,7.42,35.517,-.027,6.596,*CATCH)])}

def bounds(box):
    """Conservative world AABB of an apron box."""
    import itertools
    p=[W(*v) for v in itertools.product(*zip(*box))]
    return [[round(fn(v)-m,5) for v in zip(*p)] for fn,m in ((min,.0001),(max,-.0001))]

def setup_shot(shot_id):
    sc=bpy.context.scene
    sc.camera=bpy.data.objects['CAM_'+shot_id]
    sc.frame_start,sc.frame_end=1,FRAMES[shot_id]
    sc.frame_set(1)

def _camera(sid):
    mm,ap,subject,zone,keys=CAMERAS[sid]
    data=bpy.data.cameras.new('CAM_'+sid)
    cam=bpy.data.objects.new(data.name,data)
    bpy.context.scene.collection.objects.link(cam)
    data.lens=mm
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=36.
    data.clip_start=.018 if sid=='S4' else .08
    data.clip_end=40000
    data.dof.use_dof=True
    data.dof.aperture_fstop=ap
    data.dof.aperture_blades=8
    for row in keys:
        pos,aim,focus=(W(row[i:i+3]) for i in (1,4,7))
        cam.location=pos
        cam.rotation_euler=(aim-pos).to_track_quat('-Z','Y').to_euler()
        data.dof.focus_distance=(focus-pos).dot((aim-pos).normalized())
        for path in ('location','rotation_euler'):
            cam.keyframe_insert(data_path=path,frame=row[0])
        data.keyframe_insert(data_path='dof.focus_distance',frame=row[0])

def build_base():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.device='GPU'
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.012
    sc.cycles.max_bounces=6
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=3
    sc.cycles.transmission_bounces=5
    sc.cycles.caustics_reflective=False
    sc.cycles.caustics_refractive=False
    sc.cycles.sample_clamp_indirect=5.
    r=sc.render
    r.resolution_x,r.resolution_y,r.resolution_percentage=3840,2160,100
    r.fps,r.fps_base=FPS,1.
    r.compositor_device='CPU'
    r.use_motion_blur=True
    r.motion_blur_shutter=.50
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.unit_settings.system='METRIC'
    _dawn(sc)
    for sid in FRAMES:
        _camera(sid)
    # Real shared structure is also the contact template for the regions.
    structure=bpy.data.collections.new('JET')
    sc.collection.children.link(structure)
    jet=shared.concorde(JET_POS,ROT,prefix=PREFIX,state='park',lights=False)
    # The semi-gloss crown was recently worked on. Broaden the small tungsten
    # image on enamel to leave the sharp return for the optical edge alone.
    shell=bpy.data.objects[PREFIX+'.Monocoque']
    lacquer=shell.data.materials[0].copy()
    lacquer.name=PREFIX+'.apron_white'
    shell.data.materials[0]=lacquer
    for node in lacquer.node_tree.nodes:
        if node.type=='BSDF_PRINCIPLED':
            node.inputs['Coat Roughness'].default_value=.195
            node.inputs['Coat Weight'].default_value=.315
        elif node.type=='MAP_RANGE':
            node.inputs['To Min'].default_value=.290
            node.inputs['To Max'].default_value=.314
    # At this scale the shared 7 mm decal clearance throws a second, displaced
    # word down the cheek. Seat the ink closer to the skin with no cast shadow.
    for label in (PREFIX+'.Concorde',PREFIX+'.Concorde.001'):
        decal=bpy.data.objects[label]
        clearance=math.copysign(.0048,decal.data.vertices[0].co.y)
        decal.data.transform(Matrix.Translation((0.,-clearance,0.)))
        decal.visible_shadow=False
    # On this Blender version to_track_quat with a sub-millimetre axial
    # vector can flip the crossfall on +t. Seat all three starboard layers
    # on their retainer. This prevents a chord of shell from cutting the optic.
    collar=bpy.data.objects[PREFIX+'.IR.Retainer.001']
    for part in ('Packing','Backing','Pane'):
        layer=bpy.data.objects[PREFIX+'.IR.'+part+'.001']
        layer.rotation_euler=collar.rotation_euler
    for o in [jet]+list(jet.children_recursive):
        structure.objects.link(o)
        for c in list(o.users_collection):
            if c!=structure: c.objects.unlink(o)
    _proxies()
    # Builders sample the full action range before a specific shot is set up.
    sc.camera=bpy.data.objects['CAM_S1']
    sc.frame_start,sc.frame_end=1,216
    sc.frame_set(1)

def _dawn(sc):
    # Cheap ambient dome for builder tests, sun still 7 deg below ENE.
    w=bpy.data.worlds.new('BASE_twilight')
    sc.world=w
    w.use_nodes=True
    tree=w.node_tree
    def n(kind,*ins,**props):
        node=tree.nodes.new('ShaderNode'+kind)
        for k,v in props.items(): setattr(node,k,v)
        for idx,arg in enumerate(ins):
            if isinstance(arg,bpy.types.NodeSocket): tree.links.new(arg,node.inputs[idx])
            else: node.inputs[idx].default_value=arg
        return node
    co=n('TexCoord').outputs['Generated']
    z=n('SeparateXYZ',co).outputs[2]
    ramp=n('ValToRGB',z)
    cr=ramp.color_ramp
    cr.elements[0].color=(.302,.39,.54,1.)
    cr.elements[1].color=(.034,.079,.196,1.)
    for u,c in ((.045,(.245,.361,.55)),(.16,(.124,.214,.40)),(.4,(.053,.110,.267))):
        cr.elements.new(u).color=(*c,1.)
    cr.interpolation='EASE'
    east=(sin(radians(SUN_AZ)),cos(radians(SUN_AZ)),0.)
    ray=n('VectorMath',co,east,operation='DOT_PRODUCT').outputs['Value']
    sun=n('Math',ray,0.,operation='MAXIMUM').outputs[0]
    sun=n('Math',sun,3.,operation='POWER').outputs[0]
    fall=n('Math',z,-8.,operation='MULTIPLY').outputs[0]
    fac=n('Math',sun,n('Math',fall,operation='EXPONENT').outputs[0],operation='MULTIPLY',use_clamp=True).outputs[0]
    col=n('MixRGB',fac,ramp.outputs[0],(1.36,.74,.427,1.)).outputs[0]
    bg=next(q for q in tree.nodes if q.type=='BACKGROUND')
    tree.links.new(col,bg.inputs[0])
    bg.inputs[1].default_value=.88

# Stand-ins are disposable per layer. No real package should depend on these.
IDS = 'APRON FIELD RAMP CART NOSE FLAGS GEAR BACK GLASS CREW TOUCH LIFE'.split()

def _proxies():
    c={}
    roots={}
    mats={}
    sc=bpy.context.scene
    for rid in IDS:
        col,root=package('PROXY_'+rid)
        c[rid],roots[rid]=col,root

    def mat(rgb,emit=0):
        if (rgb,emit) not in mats:
            m=bpy.data.materials.new('BLOCK_'+rgb)
            m.diffuse_color=shared._linear('#'+rgb)
            m.use_nodes=True
            p=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
            p.inputs['Base Color'].default_value=m.diffuse_color
            p.inputs['Roughness'].default_value=.51
            if emit:
                p.inputs['Emission Color'].default_value=m.diffuse_color
                p.inputs['Emission Strength'].default_value=emit
                m.cycles.emission_sampling='NONE'
            mats[rgb,emit]=m
        return mats[rgb,emit]

    def mesh(rid,label,verts,faces,rgb,pos,emit=0):
        name='PROXY_'+rid+'_'+label
        me=bpy.data.meshes.new(name)
        me.from_pydata(verts,[],faces)
        me.materials.append(mat(rgb,emit))
        ob=bpy.data.objects.new(name,me)
        c[rid].objects.link(ob)
        ob.parent=roots[rid]
        ob.location=pos
        return ob

    def box(rid,pos,dims,rgb,az=0.,label='mass',emit=0.,bevel=0.):
        v=[(i*dims[0]/2,j*dims[1]/2,k*dims[2]/2) for k in (-1,1)
           for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        f=[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
        ob=mesh(rid,label,v,f,rgb,pos,emit)
        ob.rotation_euler.z=az
        if bevel:
            mod=ob.modifiers.new('Round','BEVEL')
            mod.width=bevel
            mod.segments=3
            mod.harden_normals=True
        return ob

    def segment(rid,a,b,w,rgb,h=None,rounding=0):
        d=Vector(b)-Vector(a)
        o=box(rid,(Vector(a)+Vector(b))/2,(w,h or w,d.length),rgb,bevel=rounding)
        o.rotation_euler=d.to_track_quat('Z','Y').to_euler()
        return o

    def lamp(rid,name,p,aim,energy,rgb,angle,size):
        nm='PROXY_'+rid+'_LAMP_'+name
        ld=bpy.data.lights.new(nm,'SPOT')
        ld.color,ld.energy=rgb,energy
        ld.spot_size,ld.spot_blend=radians(angle),.64
        ld.shadow_soft_size=size
        o=bpy.data.objects.new(nm,ld)
        c[rid].objects.link(o)
        o.parent=roots[rid]
        o.location=p
        o.rotation_euler=(Vector(aim)-Vector(p)).to_track_quat('-Z','Y').to_euler()
        return o

    sand,asphalt,tar,white,ink,red='9F8972','666263','363338','E5E1D9','1E1B1F','AE2036'
    a,b,l,r=APRON
    box('APRON',((a+b)/2,(l+r)/2,-.15),(b-a,r-l,.30),'88817E')
    for i in range(-5,20):
        box('APRON',(GRID[0]+5*i,0,.0008),(.027,100.,.002),tar)
    for i in range(-10,12):
        box('APRON',(32.,GRID[1]+5*i,.0006),(151.,.024,.002),tar)
    box('APRON',(5.,STRIPE_T,.0025),(100.,STRIPE_W,.0018),'CDC8B8')
    box('APRON',(0.,EDGE_T,.0025),(155.,STRIPE_W,.0018),'B8B1A4')
    box('FIELD',(0.,(r+COAST_T)*.5,-.55),(3850.,COAST_T-r,1.),sand)
    for y,w in ((TAXI_T,TAXI_W),(RUNWAY_T,RUNWAY_W)):
        box('FIELD',(-20.,y,-.048),(RUNWAY_L,w,.07),asphalt)
    box('FIELD',(0.,1200.,SEA_H-2.),(30000.,24000.,4.),'456481')
    for pos,dims in ((HANGAR,HANGAR_SIZE),(SHED,SHED_SIZE),(TOWER,TOWER_SIZE),(TERMINAL,TERMINAL_SIZE)):
        box('FIELD',pos,dims,'827878')
    for x,y,yaw in TRANSPORTS:
        box('FIELD',(x,y,2.4),(19.6,2.25,2.46),'988D81',yaw)
        box('FIELD',(x,y,1.7),(3.,28.,.60),'857976',yaw)
    for j,y in enumerate(BLUE_T):
        for i in range(-6,14):
            box('FIELD',(12.+i*29.+j*7,y,.42),(.125,.125,.2),'267AFF',emit=11.)
    for p in SERVICE_POOLS:
        x,y,h=p
        box('FIELD',(x,y,h*.5),(.095,.095,h),asphalt)
        box('FIELD',p,(.42,.26,.19),'FFAF61',emit=5.)
        lamp('FIELD','pool',p,(x,LANE_T,0.),280.,(1.,.265,.046),90.,.12)

    # Port side service train. No projection through the cockpit.
    def on(centre,ang,delta):
        return Vector(centre)+Matrix.Rotation(ang,3,'Z')@Vector(delta)
    for h,t,depth,thick in ((.43,0.,5.96,.24),(LANDING_H-.08,2.4,1.25,.16)):
        box('RAMP',on(STAIR,STAIR_YAW,(0,t,h)),(2.,depth,thick),'BAB7AC',STAIR_YAW)
    for s in (-.94,.94):
        for y in (-2.14,2.24):
            box('RAMP',on(STAIR,STAIR_YAW,(.90*s,y,.232)),(.178,.463,.464),ink,STAIR_YAW,bevel=.082)
        segment('RAMP',on(STAIR,STAIR_YAW,(s,2.8,.42)),on(STAIR,STAIR_YAW,(s,2.8,2.08)),.073,'A39D94')
        for z,th in ((0.,.37),(.89,.055)):
            segment('RAMP',on(STAIR,STAIR_YAW,(s,-2.77,.52+z)),on(STAIR,STAIR_YAW,(s,1.98,2.14+z)),.08,'C2BCAF',th)
        for t in (-2.42,-.65,1.52,2.91):
            h=min(2.13,.6+.34*(t+2.55))
            box('RAMP',on(STAIR,STAIR_YAW,(s,t,h+.40)),(.044,.044,.95),'B1A9A1',STAIR_YAW)
        box('RAMP',on(STAIR,STAIR_YAW,(s,2.38,3.035)),(.045,1.25,.07),'C2BCAF',STAIR_YAW)
    for i in range(13):
        box('RAMP',on(STAIR,STAIR_YAW,(0,-2.77+.35*i,.56+.129*i)),(1.84,.35,.075),'858182',STAIR_YAW)
    box('RAMP',(*MAST[:2],3.47),(.11,.11,6.94),tar)
    box('RAMP',(*MAST[:2],.59),(1.6,1.15,1.14),asphalt)
    axis=(Vector(MAST_TARGET)-Vector(MAST)).normalized()
    hood=box('RAMP',Vector(MAST)-axis*.30,(.65,.48,.45),ink)
    hood.rotation_euler=axis.to_track_quat('Z','Y').to_euler()
    glass=box('RAMP',Vector(MAST)-axis*.068,(.57,.38,.015),'FFC588',emit=65.)
    glass.rotation_euler=hood.rotation_euler
    lamp('RAMP','Crown',MAST,MAST_TARGET,WORK_W,WORK_RGB,WORK_CONE,WORK_RADIUS).data.specular_factor=WORK_SPECULAR

    for p,sz,m in (((0.,0.,.69),(3.6,1.66,.8),'CFC7A9'),((.56,0,1.27),(2.35,1.67,.81),'DBD4C2'),
            ((-1.16,0,1.32),(1.14,1.54,.95),'D9D1B6'),((-1.18,0,1.49),(1.16,1.56,.46),'242D36'),
            ((-1.765,0,.42),(.16,1.72,.26),'B5852D'),((-.28,-.87,1.13),(.21,.16,.58),red)):
        box('CART',on(CART,CART_YAW,p),sz,m,CART_YAW,bevel=.045)
    for i in range(5):
        o=box('CART',on(CART,CART_YAW,(-1.85,-.671+i*.335,.42)),(.015,.172,.244),ink)
        o.rotation_euler=(.42,0.,CART_YAW)
    for s in (-1.10,1.16):
        for y in (-.72,.72):
            box('CART',on(CART,CART_YAW,(s,y,.306)),(.62,.27,.616),ink,CART_YAW,bevel=.134)
    pp=[on(CART,CART_YAW,HOSE_SOCKET),*HOSE_WAY]
    for a,b in zip(pp,pp[1:]):
        segment('CART',a,b,HOSE_D,ink)

    for k in (-1,1):
        box('GEAR',(NOSE_X+k*.437,0.,.09),(.23,.712,.18),'D7953A')
        for t in (-MAIN_Y,MAIN_Y):
            box('GEAR',(MAIN_X+k*1.36,t,.132),(.28,1.035,.264),'D7953A')
    for y in INLET_Y:
        v=[(s-.021,y+a,h) for s,h in (INLET_BOTTOM,INLET_TOP) for a in (-INLET_W*.5,INLET_W*.5)]
        mesh('GEAR','Blank',v,[(0,1,3,2)],'921626',ORIGIN)
        box('GEAR',(36.57,y,2.819),(1.12,1.27,.234),'861126')
    for side in (-1,1):
        y=side*INLET_RETURN_T
        mesh('GEAR','Wrap',[(35.,y,4.07),(35.48,y,4.07),(37.1,y,2.835),
                            (36.43,y,2.835)],[(3,2,1,0)],'A32132',ORIGIN)
        flap=box('GEAR',(36.32,side*6.42,2.817),(.62,1.07,.02),'BA2A37')
        flap.data.transform(Matrix.Translation((.30,0,0)))
        for f in range(0,221,5):
            flap.rotation_euler.y=.33+.18*sin(.22*f+side)+.105*cos(.38*f)
            flap.keyframe_insert(data_path='rotation_euler',frame=f)
    for s in (-1,1):
        segment('NOSE',skin(5.81,s*.72,.029),skin(6.29,s*.61,.029),.015,'2F2B2B')
    for i,p in enumerate(RIBBONS):
        length=TAG_L[i]
        ribbon=segment('FLAGS',p,p+Vector((length*.81,-.17*length,-length*.61)),.071,red,.012)
        ribbon.data.transform(Matrix.Translation((0,0,length*.5)))
        ribbon.location=p
        for f in range(-2,222,4):
            a=.61+.26*sin(.27*f+i*3)+.11*sin(.56*f+3*i)
            d=Vector((cos(a),-.23+.14*cos(.41*f-i),-sin(a)))
            ribbon.rotation_euler=d.to_track_quat('Z','Y').to_euler()
            ribbon.keyframe_insert(data_path='rotation_euler',frame=f)
    for s in (-1,1):
        for j in range(16):
            t=s*2.26
            x=32.4+j*.6
            h=AXIS_H+shared._wing_z(x,abs(t))
            box('BACK',(x,t,h+.006),(.285,.035,.008),'655C5C')
    for i,(u,v) in enumerate(PANES[:4]):
        for j in range(7):
            th=(i*.47+j*.087)*pi
            x,y=CLOVER_X+u+.060*cos(th),v+.060*sin(th)
            box('GLASS',(x,y,roof(y)+.00025),(.0015,.0015,.0008),'856853')
    # Optical edge study for the light and lens departments. Disposable with GLASS.
    # A shallow flat pane cannot return the low lamp to a high camera.
    n=384
    prof=[(.04976,.00365),(.04996,.00365)]
    for i in range(1,15):
        a=pi*.5*i/14
        prof.append((.04996+.00117*sin(a),.00365-.00117*(1.-cos(a))))
    verts=[(r*cos(i*math.tau/n),r*sin(i*math.tau/n),h) for r,h in prof for i in range(n)]
    faces=[]
    for j in range(len(prof)-1):
        for i in range(n):
            a,b=j*n+i,j*n+(i+1)%n
            faces.append((a,a+n,b+n,b))
    edge=mesh('GLASS','Optical_turn',verts,faces,'23272A',(CLOVER_X+DXY,0.,CROWN_H))
    edge.data.polygons.foreach_set('use_smooth',[True]*len(faces))
    bs=next(q for q in edge.data.materials[0].node_tree.nodes if q.type=='BSDF_PRINCIPLED')
    bs.inputs['IOR'].default_value=2.33
    bs.inputs['Roughness'].default_value=.125
    _worker_blocks(box,segment)
    x,v=PASS
    for dx,y,h,dims,m,E in ((0.,0.,.60,(3.4,1.69,.69),'938777',0),
                   (.25,0.,1.18,(1.7,1.61,.72),'373334',0),
                   (1.68,-.56,.67,(.17,.18,.15),'FFB975',9.),(.25,0.,1.59,(.18,.18,.17),'FF8022',8.)):
        box('LIFE',(x+dx,LANE_T+y,h),dims,m,emit=E)
    for dx in (-1.09,1.09):
        for dy in (-.73,.73):
            box('LIFE',(x+dx,LANE_T+dy,.29),(.58,.21,.58),ink,bevel=.10)
    lamp('LIFE','Road',(x+1.79,LANE_T,.70),(x+7.,LANE_T,0.),90.,(1.,.49,.225),36.,.09)
    truck=roots['LIFE']
    for f in (0,217):
        truck.location=W((f-1)*v/FPS,0.,0.)
        truck.keyframe_insert(data_path='location',frame=f)
    for fc in truck.animation_data.action.fcurves:
        for pt in fc.keyframe_points: pt.interpolation='LINEAR'

def _worker_blocks(box,segment):
    # Rough articulated volumes give the camera crew the real working clearance.
    pants,hair,skinmat,rag='33303B','322822','AD7255','EDE1C9'
    shirt,shirt2='E3D8B9','9FAE86'

    def pose(o,a,b,f,length=None):
        a,b=Vector(a),Vector(b)
        z=Vector((0.,0.,1.))
        if o.rotation_mode!='QUATERNION':
            o.rotation_mode='QUATERNION'
            o.rotation_quaternion=z.rotation_difference(b-a)
        else:
            # Transport the axes with the arm, including through vertical.
            q=o.rotation_quaternion.copy()
            o.rotation_quaternion=(q@z).rotation_difference(b-a)@q
        o.location=(a+b)*.5
        if length:
            o.scale.z=(b-a).length/length
            o.keyframe_insert(data_path='scale',frame=f)
        for field in ('location','rotation_quaternion'):
            o.keyframe_insert(data_path=field,frame=f)

    for j,(s,t) in enumerate((WORKER,OTHER)):
        col=shirt2 if j else shirt
        box('CREW',(s-.115,t,6.888),(.32,.39,.32),pants,bevel=.113)
        for a in (-1,1):
            y=t+a*.211
            segment('CREW',(s-.115,t+a*.106,6.89),(s+.07,y,roof(y)+.079),.164,pants,.18,.067)
            segment('CREW',(s+.07,y,roof(y)+.082),(s-.42,y*1.22,roof(y*1.22)+.079),.135,pants,.14,.053)
            box('CREW',(s-.493,y*1.22,roof(y*1.22)+.139),(.171,.119,.267),hair,bevel=.045)
        torso=box('CREW',ORIGIN,(.405,.297,.528),col,bevel=.119)
        head=box('CREW',(s+.422,t,7.04),(.21,.18,.223),hair,bevel=.082)
        head.rotation_euler.y=.57
        along,across=BRACE if not j else (s+.39,t-.327)
        hand=Vector((along,across,roof(across)+.021))
        up=box('CREW',ORIGIN,(.129,.136,.342),col,bevel=.053)
        down=box('CREW',ORIGIN,(.081,.083,.285),skinmat,bevel=.034)
        box('CREW',hand,(.14,.087,.043),skinmat,bevel=.020)
        if j:
            left=box('CREW',ORIGIN,(.136,.141,.33),col,bevel=.056)
            limb=box('CREW',ORIGIN,(.084,.089,.303),skinmat,bevel=.038)
            spare=box('CREW',ORIGIN,(.223,.108,.047),rag,bevel=.021)
        for f in range(0,221,5):
            k=.219*math.exp(-((f-73)/15.)**2) if j else polish(f)['shoulder'].z-6.974
            shoulder=Vector((s+.291-k*.55,t,6.974+k))
            pose(torso,(s-.149,t,6.891),shoulder+Vector((.06,0.,.023)),f)
            head.location=shoulder+Vector((.135,0.,.067+k*.16))
            head.keyframe_insert(data_path='location',frame=f)
            # Arm facing the camera leans onto a planted hand.
            elbow=Vector((s+.117-.063*j+k*.66,t-.355,6.741+k*.62))
            pose(up,shoulder-Vector((0.,.157,0.)),elbow,f,.342)
            pose(down,elbow,hand-Vector((.040,0.,0.)),f,.285)
            if j:
                elbow=Vector((s+.414-.50*k,t+.345,6.746+k))
                spare.location=(s+.585-.49*k,t+.121,6.605+.80*k)
                spare.rotation_euler.y=.14*sin(.46*f)-k
                spare.keyframe_insert(data_path='location',frame=f)
                spare.keyframe_insert(data_path='rotation_euler',frame=f)
                pose(left,shoulder+Vector((0.,.15,0.)),elbow,f,.33)
                pose(limb,elbow,spare.location,f,.303)

    sleeve=box('CREW',ORIGIN,(.139,.143,.365),shirt,bevel=.05)
    rolled=box('CREW',ORIGIN,(.128,.131,.152),shirt,bevel=.035)
    hem=box('CREW',ORIGIN,(.128,.127,CUFF_WIDTH),'C5B995',bevel=.008)
    arm=box('TOUCH',ORIGIN,(.084,.074,.254),skinmat,bevel=.036)
    wristband=box('TOUCH',ORIGIN,(.069,.066,.046),skinmat,bevel=.022)
    palm=box('TOUCH',ORIGIN,(.120,.087,.052),skinmat,bevel=.024)
    thenar=box('TOUCH',ORIGIN,(.063,.039,.034),skinmat,bevel=.016)
    thumb=box('TOUCH',ORIGIN,(.064,.028,.025),skinmat,bevel=.012)
    cloth=box('TOUCH',ORIGIN,(.158,.113,.024),rag,bevel=.011)
    lengths=(.078,.087,.077,.06)
    fingers=[box('TOUCH',ORIGIN,(d,.020,.023),skinmat,bevel=.009) for d in lengths]
    for f in range(0,218,2):
        p=polish(f)
        wrist,elbow,cuff,shoulder,pad=[p[k] for k in ('wrist','elbow','cuff','shoulder','pad')]
        v=(wrist-elbow).normalized()
        pose(arm,cuff-v*CUFF_OVERLAP,wrist+v*.015,f)
        pose(sleeve,shoulder,elbow,f)
        pose(rolled,elbow-v*.052,cuff,f)
        pose(hem,cuff-v*.015,cuff+v*.015,f)
        yaw=p['yaw']
        thick=.030-.012*p['pressure']
        cloth.scale.z=thick/.024
        cloth.keyframe_insert(data_path='scale',frame=f)
        t=Matrix.Rotation(yaw,3,'Z')
        wristband.location=wrist+t@Vector((.008,0.,0.))
        wristband.rotation_euler=(0.,0.,yaw)
        for o,offset,ang in [(palm,(-.049,.006,thick+.024),0.),(thenar,(-.052,-.033,thick+.017),-.44),
                             (thumb,(-.004,-.047,thick+.010),.18),(cloth,(.008,0.,thick*.50),-.15)]+[
                             (q,(lengths[i]/2-.016,i*.020-.017,thick+.011),.033*i) for i,q in enumerate(fingers)]:
            o.location=pad+t@Vector(offset)
            o.rotation_euler=(0.,0.,yaw+ang)
        for o in [wristband,palm,thenar,thumb,cloth]+fingers:
            o.keyframe_insert(data_path='location',frame=f)
            o.keyframe_insert(data_path='rotation_euler',frame=f)
