"""On the frame. Metres in world east, north, up.
Only actions tagged with timeline() play in continuous scene time.
"""
import math
from contextlib import contextmanager
import bpy
from mathutils import Vector, Matrix
import shared

FPS=24
FRAMES={'S1':84,'S2':156,'S3':96}
OFFSETS={'S1':0,'S2':84,'S3':240}
STOP=265
CATCH_N=286
CATCH_S=294
PROVED=300
SUN=shared.TO_SUN_GEO
SUN_DIAM=.536
R_EARTH=6378000.
ALTITUDE=35786000.
EARTH_CENTRE=(0,0,-42164000.)
ANCHOR=(0.,-150.)
LIMB_DEG=.069
GEO_ROT=shared.GEO_ROT
LINE=(0,0,0)
LINE_LENGTH=100000.
START=(0,0,-5.84)
PARK=(0,19,0)
CAR_SIZE=(7,8,12) # world
THROAT=(9,10)
FRAME_SIZE=(16,18,3.2)
FRAME_Z=4.4
# world X axis pins. Order SW, SE, NW, NE
PINS=tuple((x,y,FRAME_Z) for y in (-3.82,3.82) for x in (-2.,2.))
SW=PINS[0]
SEAT_D=.36
SEAT_W=.53
# Deployed sled datums. REAR are permanent backing pads on FRAME.
ROOTS=tuple((x,math.copysign(5.35,y),z) for x,y,z in PINS)
STROKE=1.08
REAR=tuple((x,math.copysign(6.49,y),z) for x,y,z in PINS)
SLIDE_START=89
SLIDE_END=213
PROOF=(-2.405,-5.02,4.73)
PROOF_ROT=(0,0,-.88)
GRIP=(-2.41,-4.74,4.18)
SPINE_X=6.65
SPINE_Z=1.55
SPINE_SIZE=(2.4,64,2.5) # top flange z=2.8
TRACK_X=(-5.45,5.45) # fork rails y=9..26
TRACK_Z=4.4
BARREL_D=4.48
BARREL_L=6.706
BARRELS=tuple((-.6,y,3.3) for y in (-14.5,-21.6,-28.7))
HAB_MOUNTS=tuple((5.45,y,1.55) for x,y,z in BARRELS)
CUP_BASE=(-.6,-11.147,3.3)
CUP_AXIS=tuple(Vector((-.32,1,-.36)).normalized())
CUP_D=2.95
CUP_H=1.5
FREIGHT_BASE=(-2.84,-13.65,3.3)
DISH_BASE=(-.6,-25.9,1.06)
DISH_D=1.8
WING_ROOTS=((4.,-15.,-7.5),(4.,17.,-7.5))
WING_SIZE=(34.,12.)
WING_ANGLE=math.atan2(SUN[0],-SUN[2]) # rotation about Y is NEGATIVE
CELL=.08
RAD_ROOTS=((8.,-26.35,1.55),(8.,26.35,1.55))
RAD_SIZE=(23.,3.4)
RAD_PITCH=3.8
MAST=(-6.45,4.25,5.4)
FLOOD=(-6.45,4.25,11.)
INSPECT=(-5.25,-5.35,3.8)
TASK=(-4.86,-5.74,4.93)
TASK_LAND=(TASK[0],TASK[1],4.63)
INSPECT_LAND=(-5.7,-5.6,4.17)
FLOOD_LENS=(-5.9,4,10.82)
TASK_AIM=(-2.28,-3.84,4.32)
LINE_LENS=(-6.06,4.18,11.44)
LINE_AIM=(0,1.3,19.)
FLOOD_AIM=(-1.6,0,4)
SOLAR_LANDS=tuple((SPINE_X,y,.3) for x,y,z in WING_ROOTS)
PAD_SIZE=(2.5,1.9) # west freight rack landing, YZ
HOOK_DX=.72
HOOK_Z=(3.54,5.28)
RIM_DEG=math.degrees(math.asin(R_EARTH/-EARTH_CENTRE[2]))
def inspect_aim(g):
    return (-3,.1,car_z(g)+3.10)

# position A,B, aim A,B, up, lens (36mm horizontal gate)
PATHS={
'S1':((-56.6,0,-28.3),(-55.7,0,-27.8),(0,0,3.6),(0,0,3.97),(0,0,1),32),
'S2':((-17.38,-2.42,100),(-17.55,-4.35,100),(-1.13,-2.47,3.9),(-1.36,-2.65,4.5),(1,0,0),122),
'S3':((-4.12,-5.58,5.16),(-4.03,-5.52,5.09),(-2.20,-4.20,4.38),(-2.20,-4.25,4.4),(0,0,1),37)}
def sun_dir(g):
    return Matrix.Rotation(-math.radians(.058*(g-1)/336),3,'Y') @ Vector(SUN).normalized()
def car_z(g):
    t=(g-1)/FPS
    return -5.84+1.08*t-.05*t*t if t<10 else -.04*max(11-t,0)**2

@contextmanager
def timeline():
    """Wrap creation + keying of new actions in this context. Use global g=1..336."""
    before=set(bpy.data.actions)
    yield
    for act in set(bpy.data.actions)-before:
        act['dock_offset']=0

def setup_shot(shot_id):
    s=bpy.context.scene
    s.camera=bpy.data.objects['CAM_'+shot_id]
    s.frame_start=1
    s.frame_end=FRAMES[shot_id]
    offset=OFFSETS[shot_id]
    for act in bpy.data.actions:
        if 'dock_offset' not in act: continue
        delta=act['dock_offset']-offset
        if delta:
            for fc in act.fcurves:
                for pt in fc.keyframe_points:
                    pt.co.x+=delta
                    pt.handle_left.x+=delta
                    pt.handle_right.x+=delta
                fc.update()
            act['dock_offset']=offset
    s['dock_offset']=offset
    s.frame_set(1)

def collect(root,col):
    """Move a hierarchy made by shared into its owning collection."""
    for o in [root,*root.children_recursive]:
        for old in list(o.users_collection): old.objects.unlink(o)
        col.objects.link(o)
    return root

def incoming(col,prefix):
    """Shared assets and motion, reused for blockout and CAR."""
    r=collect(shared.ribbon(LINE,GEO_ROT,prefix+'Line_',geo=True,length=LINE_LENGTH),col)
    with timeline():
        c=collect(shared.car(START,GEO_ROT,prefix+'07_',geo=True),col)
        for f in range(0,267): shared.key_travel(c,f,car_z(f)-START[2])
    return c,r

def stage_carriage(col,prefix,i):
    """Make a translation-only Empty. Parent the carriage to it in WORLD coordinates.
    i indexes PINS (SW 0, SE 1, NW 2, NE 3). Local coordinates are deployed world
    coordinates. Do not use keep-transform or a parent inverse. Fixed guideways
    and stationary elements do not follow this Empty.
    """
    slide=bpy.data.objects.new(prefix+'Slide'+str(i),None)
    col.objects.link(slide)
    with timeline():
        for g,d in ((SLIDE_START,STROKE),(SLIDE_END,0.)):
            slide.location.y=math.copysign(d,PINS[i][1])
            slide.keyframe_insert('location',index=1,frame=g)
    return slide

def camera_rotation(pos,aim,up):
    v=(Vector(aim)-Vector(pos)).normalized()
    right=v.cross(Vector(up)).normalized()
    return Matrix((right,right.cross(v),-v)).transposed().to_quaternion()

def _cameras(s):
    for sid,(a,b,u,v,up,mm) in PATHS.items():
        name='CAM_'+sid
        d=bpy.data.cameras.new(name)
        d.lens=mm
        d.sensor_width=36
        d.sensor_fit='HORIZONTAL'
        d.clip_start=.025
        d.clip_end=1e9
        d.dof.focus_distance=(Vector(a)-Vector(u)).length
        d.dof.use_dof=True
        d.dof.aperture_fstop=8.0
        cam=bpy.data.objects.new(name,d)
        s.collection.objects.link(cam)
        cam.rotation_mode='QUATERNION'
        moves=[(1,a,u),(FRAMES[sid],b,v)]
        if sid=='S3':
            moves.insert(1,(65,b,v))
            d.dof.use_dof=True
            d.dof.aperture_fstop=7.1
            d.dof.focus_distance=2.64
        for f,p,t in moves:
            cam.location=p
            cam.rotation_quaternion=camera_rotation(p,t,up)
            for path in ('location','rotation_quaternion'): cam.keyframe_insert(path,frame=f)
    s.camera=bpy.data.objects['CAM_S1']

def _proxy(id):
    c=bpy.data.collections.new('PROXY_'+id)
    bpy.context.scene.collection.children.link(c)
    return c

def _lamp(col,name,pos,target,power,color,size=1.,angle=68):
    d=bpy.data.lights.new(name,'SPOT')
    d.energy=power
    d.color=color
    d.shadow_soft_size=size/2
    d.spot_size=math.radians(angle)
    d.spot_blend=.6
    o=bpy.data.objects.new(name,d)
    col.objects.link(o)
    o.location=pos
    o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    return o

def _blockout(s):
    mats={k:shared.material(k,'BLOCK_') for k in ('ivory','graphite','alloy','ink','tile','yellow','copper','rubber')}
    mats['glass']=shared.material('ivory','BLOCK_Glow')
    bs=mats['glass'].node_tree.nodes.get('Principled BSDF')
    bs.inputs['Emission Color'].default_value=(1,.43,.135,1)
    bs.inputs['Emission Strength'].default_value=3
    back=mats['copper'].node_tree.nodes.get('Principled BSDF')
    back.inputs['Emission Color'].default_value=(1,.34,.055,1)
    with timeline():
        for g,power in [(1,.058),(191,.058),(228,.68)]:
            back.inputs['Emission Strength'].default_value=power
            back.inputs['Emission Strength'].keyframe_insert('default_value',frame=g)
    mats['copper'].cycles.emission_sampling='NONE'
    def box(p,d,m='alloy',rot=(0,0,0)):
        name=c.name+'_'+m
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata([(x*d[0]/2,y*d[1]/2,z*d[2]/2) for x,y,z in shared._SIGNS],[],shared._BOX_FACES)
        mesh.update()
        mesh.materials.append(mats[m])
        o=bpy.data.objects.new(name,mesh)
        c.objects.link(o)
        o.location=p
        o.rotation_euler=rot
        return o
    def bar(a,b,w,m='alloy'):
        v=Vector(b)-Vector(a)
        return box((Vector(a)+Vector(b))/2,(w,w,v.length),m,v.to_track_quat('Z','Y').to_euler())
    c=_proxy('CAR')
    incoming(c,'BLOCK_C_')
    c=_proxy('SIDING')
    collect(shared.car(PARK,GEO_ROT,'BLOCK_P_',geo=True,number='12'),c)
    for x in TRACK_X:
        box((x,17.5,TRACK_Z),(.39,17,.43))
        for y in (15.18,22.82):
            box((math.copysign(3.8,x),y,4.4),(3.3,.41,.53),'graphite')
    c=_proxy('SPINE')
    for x in (5.57,7.73):
        for z in (.43,2.67): box((x,0,z),(.24,64,.24))
        for i in range(16):
            bar((x,4*i-32,.43),(x,4*i-28,2.67),.14)
            bar((x,4*i-32,2.67),(x,4*i-28,.43),.14)
    for x,y,z in RAD_ROOTS:
        box((x,y,z),(.36,11,.35))
        for j in (-1,0,1):
            box((19.37,y+RAD_PITCH*j,3.28),(23,.08,3.4),'ivory',(.085,-WING_ANGLE,0))
    c=_proxy('FRAME')
    for side in (-1,1):
        for z in (3.1,5.4):
            box((6.45*side,0,z),(.41,17.55,.33),'graphite')
            box((0,8.64*side,z),(16,.44,.38))
        for y in (-8.5,-5.65,5.65,8.5):
            box((side*6.45,y,4.4),(.61,.6,2.8))
            bar((side*4.75,y,4.4),(side*7.75,y,4.4),.34)
        for x,w in ((-4.13,2.74),(0,2.48),(4.13,2.74)):
            box((x,side*5.6,4.4),(w,.5,.46))
        box((0,side*6.68,4.4),(11,.38,.3),'graphite')
        for x in (-2.76,-1.24,1.24,2.76):
            box((x,side*6.13,4.4),(.075,1.17,.36))
        for k in range(4):
            bar((side*6.45,k*4.25-8.5,3.1),(side*6.45,k*4.25-4.25,5.4),.15)
    c=_proxy('GUIDE')
    for i,(x,y,z) in enumerate(ROOTS):
        if i==0:continue
        side=math.copysign(1.,y)
        slide=stage_carriage(c,'BLOCK_G_',i)
        box((x,side*5.9,z),(.42,1.18,.26),'alloy')
        box((x,side*4.90,z),(.72,1,.88),'graphite').parent=slide
        tab=box((x,y*.796,z+.275),(.31,.54,.19),'yellow')
        tab.parent=slide
        hit=CATCH_N if y>0 else CATCH_S
        with timeline():
            for g,offset in [(hit-18,.5),(hit,0.)]:
                tab.location.y=math.copysign(3.89+offset,y)
                tab.keyframe_insert('location',frame=g)
    c=_proxy('HOOK')
    box((-2,-5.02,4.36),(.80,.66,1.32),'graphite')
    box((-2,-4.56,4.24),(.38,.6,.52))
    for loc,d in [((-2,-4.29,4.53),(.32,.52,.24)),((-2,-3.88,4.65),(.32,.41,.14))]:
        hook=box(loc,d,'yellow')
        with timeline():
            for g,dy in [(CATCH_S-18,-.61),(CATCH_S,0.)]:
                hook.location.y=loc[1]+dy
                hook.keyframe_insert('location',frame=g)
    box(GRIP,(.054,.62,.046),'yellow')
    box(GRIP,(.09,.14,.08),'alloy')
    flag=box((-2.41,-4.87,4.39),(.066,.106,.12),'ivory')
    with timeline():
        for g,z in [(CATCH_N-6,4.32),(CATCH_N,4.45)]:
            flag.location.z=z
            flag.keyframe_insert('location',frame=g)
    with timeline(): collect(shared.proof_light(PROOF,PROOF_ROT,'BLOCK_H_',on_frame=PROVED),c)
    slide=stage_carriage(c,'BLOCK_H_',0)
    for ob in list(c.objects):
        if ob!=slide and ob.parent is None: ob.parent=slide
    box((-2,-5.9,4.4),(.41,1.18,.38))
    c=_proxy('HAB')
    for x,y,z in BARRELS:
        box((x,y,z),(4.48,BARREL_L,4.48),'alloy')
        bar((1.4,y,z),(5.45,y,1.55),1.)
    box((-.6,-25.9,.04),(1.8,1.8,.54),'ivory')
    c=_proxy('WATCH')
    v=Vector(CUP_AXIS)
    rot=v.to_track_quat('Z','Y').to_euler()
    box(Vector(CUP_BASE)+v*.55,(2.9,2.85,1.04),'ivory',rot)
    box(Vector(CUP_BASE)+v*1.09,(2,1.7,.62),'glass',rot)
    lid=box((-2.01,-10.55,3.83),(.14,1.4,1.10),'graphite',(.04,-.14,-.08))
    with timeline():
        for g,a,z in [(24,-1.53,4.43),(173,-.12,3.53)]:
            lid.location.z=z
            lid.rotation_euler.y=a
            lid.keyframe_insert('location',frame=g)
            lid.keyframe_insert('rotation_euler',frame=g)
    c=_proxy('LIFE')
    box((-3.31,-13.65,3.3),(.96,2.46,1.94),'ink')
    bag=box((-4.5,-12.5,4.75),(1.4,1.3,1.2),'ivory',(.2,.32,.22))
    with timeline():
        for g,y in [(1,-13.25),(124,-12.2),(235,-12.51)]:
            bag.location.y=y
            bag.keyframe_insert('location',frame=g)
            bag.rotation_euler.x=.2+.33*(13.25+y)
            bag.keyframe_insert('rotation_euler',frame=g)
    c=_proxy('SOLAR')
    for x,y,z in WING_ROOTS:
        bar((6.65,y,.3),(x,y,z),.7)
        for j in (-1,1):
            pos=Vector((x,y+j*3.22,z))
            v=Vector((math.cos(WING_ANGLE),0,math.sin(WING_ANGLE)))
            box(pos+17*v,(34,5.56,.11),'tile',(0,-WING_ANGLE,0))
            for k in range(18):
                box(pos+k*2*v,(.075,5.55,.15),'copper',(0,-WING_ANGLE,0))
        bar((x,y,z),Vector((x,y,z))+34*v,.45)
    c=_proxy('OPTICS')
    bar(MAST,FLOOD,.34)
    box(FLOOD,(1,1,.72),'ivory')
    _lamp(c,'BLOCK_Flood',FLOOD_LENS,FLOOD_AIM,3700,(1,.87,.72),1.1,73)
    _lamp(c,'BLOCK_Graze',LINE_LENS,LINE_AIM,1650,(1,.87,.72),.23,53)
    bar(TASK_LAND,TASK,.11)
    bar(INSPECT_LAND,INSPECT,.19)
    aim=_lamp(c,'BLOCK_Inspect',INSPECT,inspect_aim(1),5600,(.86,.94,1),.5,74)
    hood=box(INSPECT,(.9,.64,.72),'alloy')
    with timeline():
        for g in (*range(1,265,8),265):
            q=(Vector(inspect_aim(g))-Vector(INSPECT)).normalized()
            hood.location=Vector(INSPECT)-.4*q
            hood.rotation_euler=aim.rotation_euler=q.to_track_quat('-Z','Y').to_euler()
            for o in (hood,aim): o.keyframe_insert('rotation_euler',frame=g)
            hood.keyframe_insert('location',frame=g)
    _lamp(c,'BLOCK_Task',TASK,TASK_AIM,148,(1,.87,.7),.36,55)
    c=_proxy('EARTH')
    _planet(s,c)

def _planet(s,c):
    # Lightweight moonlight mockup for staging. EARTH supplies the final atmosphere.
    import sky
    ob=bpy.data.objects.new('BLOCK_Globe',sky._sphere('BLOCK_Globe',R_EARTH,288,144))
    c.objects.link(ob)
    ob.location=EARTH_CENTRE
    lo=math.radians(ANCHOR[1])
    ob.rotation_euler=Matrix(((-math.sin(lo),math.cos(lo),0),(0,0,1),(math.cos(lo),math.sin(lo),0))).to_euler()
    ob.visible_shadow=False
    ob.visible_diffuse=False
    m=bpy.data.materials.new('BLOCK_Night')
    ob.data.materials.append(m)
    m.use_nodes=True
    m.cycles.emission_sampling='NONE'
    m.node_tree.nodes.clear()
    t=sky._T(m.node_tree,'BLOCK_')
    g=sky._globe_vector(t)
    def env(f,space):
        n=t.new('ShaderNodeTexEnvironment')
        n.image=sky._image(f,space)
        t.link(g,n.inputs[0])
        return n.outputs[0]
    night=env('earth_night_8k.jpg','sRGB')
    clouds=env('earth_clouds_8k.jpg','Non-Color')
    moon=t.mix(clouds,(.004,.008,.016),(.066,.103,.145))
    city=t.vmath('SCALE',t.vec((1,.57,.22)),scale=t.ramp(night,.07,.62,0,2))
    ride=t.new('ShaderNodeValue').outputs[0]
    with timeline():
        for g,amt in [(190,1.),(230,.065)]:
            ride.default_value=amt
            ride.keyframe_insert('default_value',frame=g)
    sea=t.vmath('ADD',moon,t.vmath('SCALE',city,scale=ride))
    geo=t.new('ShaderNodeNewGeometry')
    mu=t.vmath('DOT_PRODUCT',geo.outputs['Incoming'],geo.outputs['Normal'])
    rim=t.mix(t.ramp(mu,.044,.12),(0.11,.47,1.36),(1.6,.24,.06))
    rgb=t.mix(t.ramp(mu,.085,.143),rim,sea)
    em=t.new('ShaderNodeEmission')
    t.link(rgb,em.inputs[0])
    t.link(em.outputs[0],t.new('ShaderNodeOutputMaterial').inputs[0])

def space_key(s, strength=1):
    """One animated SKY_SUN and matching world disc. Optional for look.py."""
    import sky
    lamp=sky.space_light(s,SUN,strength=strength)['sun']
    lamp.data.angle=math.radians(SUN_DIAM)
    v=next(n for n in s.world.node_tree.nodes if n.type=='COMBXYZ' and n.name.startswith('SKY_sky_'))
    with timeline():
        for g in (1,337):
            q=sun_dir(g)
            lamp.rotation_euler=q.to_track_quat('Z','Y').to_euler()
            lamp.keyframe_insert('rotation_euler',frame=g)
            for j,k in enumerate(q):
                v.inputs[j].default_value=k
                v.inputs[j].keyframe_insert('default_value',frame=g)
    for owner in (s.world.node_tree,lamp):
        for fc in owner.animation_data.action.fcurves:
            for k in fc.keyframe_points: k.interpolation='LINEAR'
    return lamp

def build_base():
    import sky,cuda_setup
    s=bpy.context.scene
    s.render.engine='CYCLES'
    cuda_setup.enable_cuda(s)
    s.render.resolution_x=3840
    s.render.resolution_y=2160
    s.render.resolution_percentage=100
    s.unit_settings.system="METRIC"
    s.unit_settings.scale_length=1.0
    s.render.fps=FPS
    s.render.fps_base=1.
    s.frame_start=1
    s.frame_end=216
    s.render.compositor_device='CPU'
    s.cycles.samples=128
    s.cycles.use_denoising=True
    s.cycles.max_bounces=6
    s.cycles.diffuse_bounces=2
    s.cycles.glossy_bounces=3
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    s.render.use_motion_blur=True
    s.render.motion_blur_shutter=.5
    _cameras(s)
    space_key(s)
    t=sky._T(s.world.node_tree,'BLOCK_')
    bg=t.nt.nodes['SKY_bg_sky']
    src=bg.inputs[1].links[0].from_socket
    fill=t.math('MULTIPLY',t.math('SUBTRACT',1.,sky._view_only(t,False)),.07)
    t.link(t.math('ADD',src,fill),bg.inputs[1])
    _blockout(s)
    s.frame_set(1)
