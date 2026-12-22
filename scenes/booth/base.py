"""THE LAST REEL. All dimensions in metres."""
import math, random
from math import sin, cos, pi, atan2, sqrt
import sys
import bpy
from mathutils import Vector, Matrix

FPS=24
FRAMES={'S1':150,'S2':110,'S3':82,'S4':174,'S5':92,'S6':112}
OFFSETS={k:sum(list(FRAMES.values())[:i]) for i,k in enumerate(FRAMES)}
TOTAL=sum(FRAMES.values())
# Global, one-based, first frame in each new state
CUE1,CUE2=257,429  # 4 frames apiece
PICTURE_END,END_FLASH,WHITE=457,464,481
RELEASE,READER,TAKEUP=450,501,529
SLAP_FRAMES=(547,580,608,633,659,683,708)   # g, nearest following sample
FILM_TITLE="RAIN AT DYER'S SIDING"
START_TIME=(22,47,0)
# one set and one light path
W,D,H=5.49,3.66,3.05
FLOOR=0.; CEILING=H; BACK=-D; LEFT=-W/2; RIGHT=W/2; FRONT=0.; WALL=.19
DADO=1.055
INDIRECT=(0,-2.48,2.95)
BLANKET=(LEFT+.105,-2.24,1.50)
WALL_SPLAY=.055
DOOR_Y=-1.43; DOOR_W=.92; DOOR_H=2.12
DOOR=(LEFT,DOOR_Y,0); STAIR_LIGHT=(-3.59,-1.74,2.28)
BENCH_MIN=-1.48; BENCH_MAX=1.11; BENCH_FRONT=-3.05; BENCH_Z=.89; BREAK_X=.26
WINDERS=((-1.16,-3.43,1.135),(-.31,-3.43,1.135))
CUE_LAMP=(.65,-3.39,1.56); STOOL=(.70,-2.67,0)
RACK_X=-2.105; POWER_X=1.535; CLOCK=(.372,-.05,1.93)
SCREEN=(0,23.64,-.48); SCREEN_W=6.60; SCREEN_H=3.57
HALL_HALF=6.25; HALL_FLOOR=-3.80; HALL_CEIL=3.45
LENS=((-0.762,-.30,1.19),(.762,-.30,1.19))
THROW=(Vector(SCREEN)-Vector(LENS[0])).length
AXIS=tuple((Vector(SCREEN)-Vector(l)).normalized() for l in LENS)
PUPIL=.040; PROJ_FOCAL=.0762; BARREL_D=.0706
PORT_W=.305; PORT_H=.305; VIEW=(0,0,1.499); VIEW_H=.381
def ray(i,y):
    """World beam centre for a given WORLD y."""
    return Vector(LENS[i])+AXIS[i]*((y-LENS[i][1])/AXIS[i].y)
PORTS=tuple(tuple(ray(i,0)) for i in (0,1))
GLASS_Y=.042
def beam_size(y):
    t=(y+.30)/(SCREEN[1]+.30)
    return (PUPIL+(SCREEN_W-PUPIL)*t,PUPIL+(SCREEN_H-PUPIL)*t)
def basis(i):
    f=AXIS[i]
    r=f.cross(Vector((0,0,1))).normalized()
    return Matrix((r,f,r.cross(f))).transposed()
MUZZLE=.22
MATS=tuple(Matrix.Translation(Vector(l)-AXIS[i]*MUZZLE) @ basis(i).to_4x4() for i,l in enumerate(LENS))
def M(i,x=0.,y=0.,z=0.):
    """Machine i=0 I (live), 1 II. Local XYZ from aperture, +x operator, +y lens."""
    return MATS[i] @ Vector((x,y,z))
GATES=tuple(tuple(M(i)) for i in (0,1))
# machine bounds in TILTED coordinates, surfaces shared at exactly these datums
PLINTH_Y=-.69; PLINTH_W=.60; PLINTH_D=.80
TABLE_Z=-.255; TABLE_Y=(-1.09,-.302); TABLE_W=.424
ARC_Y=(-1.06,-.30); ARC_Z=(-.20,.34); ARC_W=.46
MIRROR_Y=-.864; NOSE_Y=-.192; STACK_Y=-.836; FLUE_D=.152
STACKS=tuple(tuple(M(i,0,STACK_Y,.34)) for i in (0,1))
HEADER_Z=2.68
FLUE_OUTLET=(0,STACKS[0][1],H)
ARC_TERMINALS=((-0.14,-.94,TABLE_Z),(.14,-.94,TABLE_Z))
AMPERES=(64,0); VOLTS=(38,0)
PEDAL=(.41,-.69)  # x,y in the machine plane, project down to floor
HEAD_Y=(-.192,.12); HEAD_Z=(-.16,.20); HEAD_X=(-.208,-.045)
SOUND_Y=(-.302,.168); SOUND_Z=(-.455,-.16)
BELT_SOCKET=(-.128,-.016,SOUND_Z[0])
CHAMBER_Y=(-.077,.145)
CHAMBER_X=(HEAD_X[1],.070)
LENS_START=.060
# GATE owns the film space on the positive X side of that backplate
FX=.0012625 # strip centre, sound towards +x
FILM_W=.034975; FILM_T=.000155; PERF_W=.002794; PERF_H=.001981
PERF_R=.00051; PERF_EDGE=.00201; PITCH=.00475; FRAME_PITCH=.019; SPEED=.456
APERTURE=(.02096,.01133); TRACK=(.00488,.00782)
FEED=(FX,.058,.088); LOOP=(FX,.0,.098)
ENTRY=(FX,.07614,.20); EXIT=(FX,.094,-.455)
UPPER=(FX,.084,.454); LOWER=(FX,-.016,-.716)
MAG_DOOR_X=.25; MAG_HINGE=.21
MAG_R=.211; MAG_ID=.4064; REEL_R=.1905; HUB_R=.0635; FULL_R=.1834
def pack_radius(g,upper=True):
    if upper: return sqrt(HUB_R**2+max(0,RELEASE-g)*FRAME_PITCH*FILM_T/pi)
    return sqrt(FULL_R**2-max(0,TAKEUP-g)*FRAME_PITCH*FILM_T/pi)
def takeup_turns(g):
    """Lower CW turns since first free tip. Sound and reel agree. Slap at n+0.38."""
    if g<TAKEUP: return (pack_radius(g,False)-FULL_R)/FILM_T
    t=(g-TAKEUP)/FPS
    a=SPEED/(2*pi*FULL_R)
    return a*t+(.99-a)*(t-1.65*(1-math.exp(-t/1.65)))
# Build-time sync points. The gate builder can measure progress in metres.
PASS_ENTRY,PASS_EXIT=463,518
GATE_SPLICE=308
def supply_turns(g):
    """CCW turns relative to release, with free spin decaying under drag."""
    if g<RELEASE: return (HUB_R-pack_radius(g,True))/FILM_T
    return 1.6*SPEED/(2*pi*HUB_R)*(1-math.exp(-(g-RELEASE)/(1.6*FPS)))
def light_level(g):
    """Projected average flux relative to bare gate. Keep tiny highlights on the picture."""
    if g>=WHITE: return 1.
    if g>=PICTURE_END:
        return .58 if int(g)==END_FLASH else (.015 if g<467 else .28+.115*sin(g*2.3))
    return .127+.043*sin(g*.156)+.028*sin(g*.061+.4)+.016*sin(g*.383)
def projected_level(owner,prop,white_value,exponent=1.0):
    """Optional shortcut for emission or lamp power. E.g. projected_level(sock,'default_value',12)."""
    for g in range(1,WHITE+2):
        setattr(owner,prop,white_value*light_level(g)**exponent)
        owner.keyframe_insert(data_path=prop,frame=g)
    story(owner)
def is_cue(g):
    return CUE1<=g<CUE1+4 or CUE2<=g<CUE2+4
# Register only story actions. They shift into shot time ONCE at build time.
# No drivers, no runtime callbacks. Native keys are in the saved shot.
def story(*owners):
    """After keying 1..720, pass objects, data, shape_keys, node trees or actions here."""
    for owner in owners:
        if isinstance(owner,bpy.types.Action): act=owner
        else:
            ad=getattr(owner,'id_data',owner).animation_data
            act=ad.action if ad else None
        if act: act['base_story_offset']=0
def _localize(sid):
    for act in bpy.data.actions:
        if 'base_story_offset' not in act or not act.users: continue
        delta=act['base_story_offset']-OFFSETS[sid]
        if delta:
            for fc in act.fcurves:
                for k in fc.keyframe_points:
                    k.co.x+=delta
                    k.handle_left.x+=delta
                    k.handle_right.x+=delta
                fc.update()
            act['base_story_offset']=OFFSETS[sid]
def setup_shot(shot_id):
    sc=bpy.context.scene
    sc.camera=bpy.data.objects['CAM_'+shot_id]
    sc.frame_start=1
    sc.frame_end=FRAMES[shot_id]
    _localize(shot_id)
    sc.frame_set(1)

# location at cut in/out, aim in/out, lens, f-number, optional fixed focus
MACRO=tuple(M(0,*LOOP))
# Track-side perforation centre in the straight leg, ahead of the far edge.
MACRO_FOCUS=tuple(M(0,FX+FILM_W/2-PERF_EDGE-PERF_W/2,LOOP[1],LOOP[2]))
CAMERAS={
'S1':((2.39,-3.57,1.73),(2.10,-3.40,1.62),(-.42,-1.25,1.16),(-.54,-1.09,1.23),20,4.,None),
'S2':((.49,-1.05,1.034),(.488,-.812,1.088),M(0,0,-.235,-.091),M(0,0,-.174,-.071),16.5,4.,None),
'S3':(M(0,.190,-.191,.191),M(0,.169,-.186,.176),M(0,.0,.011,.10),M(0,.0,.008,.099),85,14.,None),
'S4':((.007,-.635,1.537),(.023,-.418,1.507),(-.057,0,1.477),(-.021,0,1.46),27,8.,18.),
'S5':(M(0,.844,-.257,-.451),M(0,.816,-.176,-.535),M(0,.012,.042,-.624),M(0,.012,.027,-.674),38,6.3,None),
'S6':((2.05,4.32,-.135),(1.86,4.14,-.060),(-.83,1.45,1.035),(-.85,1.57,1.075),39,4.,None)}
SUBJECTS=[M(0,0,-.35,.06),M(0,0,.014,.025),MACRO,SCREEN,M(0,.022,.085,-.572),ray(0,.61)]
ZONES=[
((.45,-3.62,1.05),(2.70,-2.10,2.25)),
((-.12,-2.06,.58),(.62,-.20,1.78)),
((-.74,-.88,1.17),(-.22,-.19,1.69)),
((-.43,-1.47,1.19),(.43,-.075,1.87)),
((-.44,-1.49,.17),(.45,-.13,1.03)),
((.64,2.32,-1.25),(3.75,5.91,.95))]

IDS='ROOM PORT POWER BENCH BREAK STAND ARC HEAD GATE REELS HALL PRINT LIFE'.split()
def build_base():
    import cuda_setup
    sc=bpy.context.scene
    cuda_setup.enable_cuda(sc)
    r=sc.render
    r.resolution_x=3840
    r.resolution_y=2160
    r.resolution_percentage=100
    r.fps=FPS
    r.fps_base=1.
    r.compositor_device='CPU'
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.max_bounces=7
    sc.cycles.diffuse_bounces=3
    sc.cycles.glossy_bounces=3
    sc.cycles.transparent_max_bounces=12
    sc.cycles.volume_bounces=0
    sc.view_settings.view_transform='AgX'
    sc.world=bpy.data.worlds.new('BASE_night')
    sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.12,.16,.21,1)
    bg.inputs[1].default_value=.15
    for sid,(a,b,c,d,lens,fstop,focus) in CAMERAS.items():
        name='CAM_'+sid
        data=bpy.data.cameras.new(name)
        ob=bpy.data.objects.new(name,data)
        sc.collection.objects.link(ob)
        data.lens=lens
        data.sensor_width=36
        data.clip_start=.003
        data.clip_end=80
        data.dof.use_dof=True
        data.dof.aperture_fstop=fstop
        for f,pos,aim in ((1,a,c),(FRAMES[sid],b,d)):
            ob.location=pos
            v=Vector(aim)-Vector(pos)
            ob.rotation_euler=v.to_track_quat('-Z','Y').to_euler('XYZ',ob.rotation_euler)
            for prop in ('location','rotation_euler'): ob.keyframe_insert(prop,frame=f)
            data.dof.focus_distance=focus or ((Vector(MACRO_FOCUS)-Vector(pos)).dot(v.normalized()) if sid=="S3" else v.length)
            data.dof.keyframe_insert('focus_distance',frame=f)
    _blockout(sc)
    setup_shot('S1')

def _blockout(sc):
    """Stand-ins only. Every proxy lamp goes away with the package that replaces it."""
    cols={}
    for ident in IDS:
        col=bpy.data.collections.new('PROXY_'+ident)
        sc.collection.children.link(col)
        cols[ident]=col
    def mat(name,c,metal=0.,emit=0.):
        m=bpy.data.materials.new('PROXY_'+name)
        m.diffuse_color=(*c,1)
        m.use_nodes=True
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value=(*c,1)
        p.inputs['Metallic'].default_value=metal
        p.inputs['Roughness'].default_value=.32 if metal else .55
        if emit:
            p.inputs['Emission Color'].default_value=(*c,1)
            p.inputs['Emission Strength'].default_value=emit
        return m
    paint=mat('block',(.34,.29,.21))
    green=mat('dado',(.078,.125,.105))
    lino=mat('linoleum',(.095,.077,.051))
    wall=mat('portwall',(.069,.076,.064))
    black=mat('iron',(.028,.033,.032),.38)
    metal=mat('gunmetal',(.12,.137,.145),.48)
    enamel=mat('olive',(.142,.152,.11),.22)
    cream=mat('cream',(.55,.46,.31))
    silver=mat('nickel',(.46,.48,.46),.72)
    gold=mat('brass',(.57,.32,.09),.7)
    red=mat('red',(.34,.026,.016))
    arc=mat('arc',(.94,.77,.56),0,8)
    work=mat('work',(.95,.38,.09),0,4)
    cold=mat('pupil',(.72,.84,1.),0,14)
    tin=mat('can',(.29,.30,.26),.38)
    leader=mat('film',(.25,.076,.026),.19)
    track=mat('track',(.65,.36,.16),.4)
    velvet=mat('curtain',(.075,.012,.009))
    dark=mat('mask',(.018,.013,.013))
    def obj(rid,name,dat,loc,rot=None):
        ob=bpy.data.objects.new('PROXY_'+rid+'_'+name,dat)
        cols[rid].objects.link(ob)
        ob.location=loc
        if rot is not None: ob.rotation_euler=rot.to_euler() if isinstance(rot,Matrix) else rot
        return ob
    def mesh(rid,name,verts,faces,m,loc=(0,0,0),rot=None,bev=0):
        me=bpy.data.meshes.new('PROXY_'+rid+'_'+name)
        me.from_pydata(verts,[],faces)
        me.materials.append(m)
        ob=obj(rid,name,me,loc,rot)
        if bev:
            mod=ob.modifiers.new('edge','BEVEL')
            mod.width=bev
            mod.segments=2
        return ob
    def box(rid,loc,dims,m,rot=None,bev=0):
        v=[(x*dims[0]*.5,y*dims[1]*.5,z*dims[2]*.5) for z in (-1,1) for y in (-1,1) for x in (-1,1)]
        f=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]
        return mesh(rid,'box',v,f,m,loc,rot,bev)
    def cyl(rid,loc,rad,depth,m,rot=None,bev=.0015,inner=0):
        n=48
        v=[(r*cos(j*2*pi/n),r*sin(j*2*pi/n),z) for r in (rad,inner) for z in (-depth/2,depth/2) for j in range(n)]
        f=[]
        for j in range(n):
            k=(j+1)%n
            f.append((j,k,k+n,j+n))
            if inner:
                f.extend([(j+2*n,j+3*n,k+3*n,k+2*n),(j+n,k+n,k+3*n,j+3*n),(j,j+2*n,k+2*n,k)])
        if not inner:
            v=v[:2*n]
            f.extend([tuple(reversed(range(n))),tuple(range(n,2*n))])
        return mesh(rid,'cyl',v,f,m,loc,rot,bev)
    def lamp(rid,pos,color,power,size,aim=None):
        ld=bpy.data.lights.new('PROXY_'+rid+'_light','AREA' if aim else 'POINT')
        ld.color=color
        ld.energy=power
        if aim: ld.shape='DISK'; ld.size=size
        else: ld.shadow_soft_size=size
        ob=obj(rid,'LAMP',ld,pos)
        if aim: ob.rotation_euler=(Vector(aim)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
        return ob
    def region(rid,x0,x1,y0,y1,z0,z1,m):
        return box(rid,((x0+x1)*.5,(y0+y1)*.5,(z0+z1)*.5),(x1-x0,y1-y0,z1-z0),m)
    def rot(a,axis): return Matrix.Rotation(a,3,axis)
    rx=rot(pi/2,'X')
    ry=rot(pi/2,'Y')
    region('ROOM',LEFT,RIGHT,BACK,0,-.11,0,lino)
    region('ROOM',LEFT,RIGHT,BACK,0,H,H+.1,paint)
    for z0,z1,m in [(0,DADO,green),(DADO,H,paint)]:
        region('ROOM',RIGHT,RIGHT+.1,BACK,0,z0,z1,m)
        region('ROOM',LEFT,RIGHT,BACK-.1,BACK,z0,z1,m)
        for y0,y1 in ((BACK,DOOR_Y-DOOR_W/2),(DOOR_Y+DOOR_W/2,0)):
            region('ROOM',LEFT-.1,LEFT,y0,y1,z0,z1,m)
    region('ROOM',LEFT-.1,LEFT,-1.89,-.97,DOOR_H,H,paint)
    box('ROOM',(-3.064,-1.596,1.05),(.055,.9,2.10),green,(0,0,.80))
    box('ROOM',(-3.61,-1.42,-.05),(1.74,2,.1),lino)
    box('ROOM',(-4.48,-1.42,1.36),(.1,2.5,2.82),paint)
    lamp('ROOM',STAIR_LIGHT,(.58,.90,.82),110,.36)
    lamp('ROOM',INDIRECT,(1,.76,.49),63,1.9,(0,-1,1))
    # Full wall with punched clear apertures
    xx=LEFT
    for (x,y,z),h in [(PORTS[0],PORT_H),(VIEW,VIEW_H),(PORTS[1],PORT_H)]:
        x0=x-PORT_W/2; x1=x+PORT_W/2
        region('PORT',xx,x0,0,WALL,0,H,wall)
        region('PORT',x0,x1,0,WALL,0,z-h/2,wall)
        region('PORT',x0,x1,0,WALL,z+h/2,H,wall)
        xx=x1
        for sign in (-1,1):
            box('PORT',(x+sign*.17,-.027,z+h/2),(.034,.054,2*h+.10),metal,bev=.003)
            box('PORT',(x,-.032,z+sign*(h/2+.019)),(.39,.064,.038),black,bev=.005)
        box('PORT',(x,-.032,z+h+.04),(.305,.022,h),black)
    region('PORT',xx,RIGHT,0,WALL,0,H,wall)
    cyl('PORT',CLOCK,.111,.07,cream,rx)
    box('POWER',(POWER_X,-3.392,.448),(.483,.508,.896),metal)
    for x in (1.425,1.65):
        box('POWER',(x,-3.125,.76),(.131,.027,.091),work)
        box('POWER',(x,-3.58,1.60),(.194,.14,.42),green)
    for i in range(5):
        box('POWER',(RACK_X,-3.394,.236+i*.404),(1.05,.481,.029),metal)
        for j in range(2):
            for k in range(2+(j+i*3)%5):
                cyl('POWER',(RACK_X+.236*(2*j-1),-3.375,.277+i*.404+.049*k),.19,.045,tin)
    box('POWER',BLANKET,(.23,.41,.27),red)
    box('BENCH',(-.185,-3.355,BENCH_Z/2),(2.59,.61,BENCH_Z),green,bev=.012)
    for x,y,z in WINDERS:
        box('BENCH',(x,y+.06,z-.12),(.10,.10,.24),metal)
        cyl('BENCH',(x,y,z),.191,.05,tin,rx)
    box('BENCH',(-.73,-3.19,.934),(.25,.21,.09),metal)
    cyl('BREAK',(.66,-3.32,1.014),.056,.25,red)
    box('BREAK',(.45,-3.18,.921),(.19,.15,.065),cream,(0,0,.15))
    box('BREAK',(.67,-3.625,1.25),(.226,.028,.30),cream)
    cyl('BREAK',CUE_LAMP,.13,.08,gold)
    lamp('BREAK',(.65,-3.39,1.51),(1,.55,.21),43,.18,(.61,-3.28,.89))
    cyl('BREAK',(.70,-2.67,.37),.043,.74,black)
    cyl('BREAK',(.70,-2.67,.734),.225,.05,lino)
    box('BREAK',(.70,-2.45,.884),(.406,.10,.53),green,(0,0,.18),.04)
    # These deliberately plain stand-ins retain the live path for eyeline tests.
    def key(obj,prop,frames,value):
        for g in frames:
            setattr(obj,prop,value(g))
            obj.keyframe_insert(prop,frame=g)
        story(obj)
    def modifier_brightness(m,power):
        p=m.node_tree.nodes.get('Principled BSDF')
        sock=p.inputs['Emission Strength']
        key(sock,'default_value',list(range(1,456,4))+list(range(456,483)),lambda g: power*light_level(g))
    modifier_brightness(cold,40)
    # two identical handed installations
    for i in (0,1):
        def B(id,p,d,m,bevel=0,R=None):
            return box(id,M(i,*p),d,m,basis(i) if R is None else basis(i)@R,bevel)
        def C(id,p,r,h,m,R=ry,bev=.001,inner=0):
            return cyl(id,M(i,*p),r,h,m,basis(i)@R,bev,inner)
        pc=M(i,0,PLINTH_Y,0)
        yaw=atan2(-AXIS[i].x,AXIS[i].y)
        box('STAND',(pc.x,pc.y,.05),(.60,.80,.1),black,(0,0,yaw),.03)
        box('STAND',(pc.x,pc.y,.505),(.37,.526,.885),enamel,(0,0,yaw),.03)
        B('STAND',(0,-.696,-.301),(.424,.788,.092),metal,.009)
        B('STAND',(0,-.69,-.228),(.245,.45,.056),black,.007)
        B('ARC',(0,-.68,.07),(.46,.76,.54),enamel,.092)
        C('ARC',(0,-1.060,.023),.188,.08,metal,rx)
        C('ARC',(0,-1.104,.023),.115,.016,black,rx)
        C('ARC',(0,-.248,0),.11,.112,metal,rx)
        B('ARC',(.23,-.635,.057),(.024,.151,.095),work if not i else black,.012)
        for a in (-.12,.196):
            B('ARC',(.231,-.688,a),(.006,.598,.005),arc if not i else black)
        C('ARC',(0,-1.052,.228),.054,.052,work if not i else black,rx)
        sx,sy,sz=STACKS[i]
        cyl('ARC',(sx,sy,(sz+HEADER_Z)/2),.076,HEADER_Z-sz,metal)
        if not i:
            lamp('ARC',M(i,.28,-.655,.088),(1,.6,.22),4,.08)
            lamp('ARC',M(i,0,-1.127,.227),(1,.71,.42),4,.04)
        B('HEAD',(-.1265,-.036,.02),(.163,.312,.36),black,.017)
        B('HEAD',(-.1265,-.067,-.3075),(.163,.47,.295),metal,.02)
        B('HEAD',(.005,-.138,0),(.10,.108,.287),enamel,.015)
        C('HEAD',(0,.14,0),.043,.16,gold,rx)
        C('HEAD',(0,.218,0),.049,.008,metal,rx)
        C('HEAD',(0,.222,0),.022,.002,cold if not i else black,rx)
        C('HEAD',(-.072,.236,-.315),.096,.198,black,rx)
        if not i: lamp('HEAD',M(i,0,.247,0),(.67,.78,1),1.6,.038)
        B('GATE',(-.042,.012,-.077),(.006,.188,.542),cream,.001)
        B('GATE',(0,.0,-.003),(.065,.027,.103),metal,.004)
        for z,y,rad in ((.088,.058,.01814),(-.067,.013,.0121),(-.116,.058,.01814),(-.242,.011,.046),(-.36,.112,.018)):
            C('GATE',(.002,y,z),rad,.082,metal)
            C('GATE',(.044,y,z),rad*.55,.012,gold)
        # Narrow ladder curving over the upper loop. One mesh with true gaps.
        def path(u):
            if u<.059: return 0,.045+u
            u-=.059
            if u<.020*pi: return .020-.020*cos(u/.020),.104+.020*sin(u/.020)
            u-=.020*pi
            if u<.016: return .040,.104-u
            u-=.016
            if u<.01814*pi: return .058-.01814*cos(u/.01814),.088-.01814*sin(u/.01814)
            return .07614,.088+u-.01814*pi
        verts=[]; faces=[]; indices=[]
        for j in range(64):
            for k in range(8):
                s0=(j+k/8)*PITCH
                s1=s0+PITCH/8
                if path(s1)[1]>.20: break
                y0,z0=path(s0); y1,z1=path(s1)
                edges=[-.0174875,-.015478,-.012684,-.0102,.00965,.0113,.012684,.015478,.0174875]
                for a,(l,h) in enumerate(zip(edges,edges[1:])):
                    if a in (1,6) and k in (2,3,4,5): continue
                    n=len(verts)
                    verts.extend([(FX+l,y0,z0),(FX+h,y0,z0),(FX+h,y1,z1),(FX+l,y1,z1)])
                    faces.append((n,n+1,n+2,n+3))
                    idx=0 if a==3 else (1 if a in (0,7,2,5) else 2)
                    if a==3 and j%4==0 and k==0: idx=2
                    if a==4 and k%3: idx=3
                    indices.append(idx)
        pos=mesh('GATE','loop',verts,faces,leader,M(i),basis(i))
        for m in (track,black,cream): pos.data.materials.append(m)
        pos.data.polygons.foreach_set('material_index',indices)
        if not i:
            pos.shape_key_add(name='Basis')
            slack=pos.shape_key_add(name='arch')
            for vert in slack.data:
                x0,y0,z0=vert.co
                if 0<=y0<.041 and z0>.079:
                    vert.co.z+=.0022*min(1,(z0-.079)/.042)
            for g in range(1,217,2):
                slack.value=.47+.27*sin(.87*g)+.20*sin(.37*g+.7)
                slack.keyframe_insert(data_path='value',frame=g)
        B('GATE',(FX,.094,-.412),(.035,.0005,.086),leader)
        if not i:
            lamp('GATE',M(i,.001,.025,.156),(1,.51,.22),.29,.026)
        for u,(x,y,z) in enumerate((UPPER,LOWER)):
            C('REELS',(-.043,y,z),MAG_R,.024,enamel)
            C('REELS',(-.028,y,z),.202,.008,cream)
            C('REELS',(.005,y,z),MAG_R,.075,black,ry,.002,.203)
            C('REELS',(x,y,z),FULL_R if i!=u else .065,.035,leader if i==u else black)
            C('REELS',(.023,y,z),REEL_R,.006,silver,ry,.001,.179)
            C('REELS',(.027,y,z),.059,.012,silver)
            C('REELS',(.041,y,z),.021,.021,black)
            drive=obj('REELS','turn',None,M(i,x,y,z),basis(i))
            spin=obj('REELS','spin',None,(0,0,0))
            spin.parent=drive
            for k in range(5):
                a=k*2*pi/5+.12
                spoke=box('REELS',(.023,.116*cos(a),.116*sin(a)),(.006,.142,.024 if k else .032),silver,(a,0,0),.002)
                spoke.parent=spin
            if not i:
                if u:
                    # loose tab at S5, still constrained inside the shell
                    tab=box('REELS',(.009,.089,.172),(.025,.077,.005),cream,(-.46,0,0),.001)
                    tab.parent=spin
                    key(tab,'scale',[528,529,534],lambda g:(1,max(.001,min(1,(g-528)/6)),1))
                    key(spin,'rotation_euler',range(1,722,2),lambda g:(-2*pi*takeup_turns(g),0,0))
                else:
                    key(spin,'rotation_euler',range(1,722,2),lambda g:(2*pi*supply_turns(g),0,0))
            B('REELS',(0,.075 if not u else .095,.223 if not u else -.491),(.072,.061,.084),metal,.004)
            if i: C('REELS',(.045,y,z),MAG_R,.012,enamel)
            else:
                C('REELS',(.25,y+.21,z),.211,.013,enamel,rx)
                if not u: lamp('REELS',M(i,.085,y-.064,z+.174),(1,.59,.27),1.25,.041)
                else:
                    strip=B('REELS',(FX,.125,-.53),(.035,.001,.121),track,0,rot(.51,'X'))
                    key(strip,'scale',[518,528,529],lambda g:(1,1,max(.001,(529-g)/11)))
                    lamp('REELS',M(i,.175,.048,-.484),(1,.68,.4),1.13,.061)
    cyl('ARC',(0,STACKS[0][1],HEADER_Z),.102,1.87,metal,ry)
    cyl('ARC',(0,STACKS[0][1],2.86),.127,.4,metal)
    _hall(sc,box,region,mesh,lamp,mat,dark,velvet,black,wall,key,modifier_brightness)

def _hall(sc,box,region,mesh,lamp,mat,dark,velvet,black,wall,key,modifier_brightness):
    for x0,x1 in ((-HALL_HALF,LEFT),(RIGHT,HALL_HALF)):
        region('HALL',x0,x1,0,WALL,HALL_FLOOR,HALL_CEIL,wall)
    region('HALL',LEFT,RIGHT,0,WALL,HALL_FLOOR,0,wall)
    region('HALL',LEFT,RIGHT,0,WALL,H,HALL_CEIL,wall)
    for x in (-HALL_HALF,HALL_HALF):
        box('HALL',(x,12,0),(.1,24,8),velvet)
    box('HALL',(0,12,HALL_CEIL+.09),(12.5,24,.18),dark)
    box('HALL',(0,12,HALL_FLOOR-.09),(12.5,24,.18),dark)
    box('HALL',(0,23.78,-.48),(12.5,.2,7),dark)
    for x in (-4,4): box('HALL',(x,23.34,-.48),(1.38,.4,4.8),velvet)
    for y in range(1,20):
        box('HALL',(0,y,-.78-.12*y),(10,.11,.59),velvet)
    lamp('HALL',(0,6,.5),(.69,.74,1.),72,3,(0,0,1))
    picture=mat('screen',(.71,.78,.84),0,1.6)
    modifier_brightness(picture,6)
    box('PRINT',SCREEN,(SCREEN_W,.012,SCREEN_H),picture)
    sheen=mat('water',(.81,.67,.4),0,2.3)
    for n in range(10):
        ob=box('PRINT',(.13+.09*sin(n),23.627,-.12-.093*n),(2.9-.19*n,.004,.044),sheen)
        key(ob,'location',[1,455,456,457],lambda g:(.13+.09*sin(n)+(g-406)*.016,23.627 if g<457 else 23.70,-.12-.093*n))
    for x,w in [(-1.4,.31),(-1,.09),(2.37,.4)]:
        ob=box('PRINT',(x,23.61,-.48),(w,.009,3.57),black)
        key(ob,'location',[1,455,456,457],lambda g:(x+.51*sin((g-420)*.013),23.61 if g<457 else 23.72,-.48))
    # The inherited four-frame cue. A real size check through the high opening.
    verts=[]; faces=[]
    for j in range(48):
        a=2*pi*j/48
        for r in (.302,.375):
            verts.append((cos(a)*r,0,sin(a)*r))
        n=2*j
        faces.append((n,n+1,(n+3)%96,(n+2)%96))
    ring=mesh('PRINT','ring',verts,faces,black)
    key(ring,'location',[256,257,260,261,428,429,432,433],
        lambda g:(2.867,23.56 if is_cue(g) else 23.70,.715))
    # Transparent shaft for staging. Angular spread is shared with LIFE.
    beam=mat('beam',(.45,.60,.85))
    t=beam.node_tree
    mix=t.nodes.new('ShaderNodeAddShader')
    tr=t.nodes.new('ShaderNodeBsdfTransparent')
    em=t.nodes.new('ShaderNodeEmission')
    attr=t.nodes.new('ShaderNodeAttribute')
    attr.attribute_name='falloff'
    t.links.new(attr.outputs[0],em.inputs[0])
    key(em.inputs[1],'default_value',list(range(1,456,4))+list(range(456,483)),lambda g: 1.08*sqrt(light_level(g)))
    t.links.new(tr.outputs[0],mix.inputs[0])
    t.links.new(em.outputs[0],mix.inputs[1])
    t.links.new(mix.outputs[0],t.nodes.get('Material Output').inputs[0])
    v=[]; f=[]; colors=[]
    for a,b in [(-.299,.039),(.045,23.63)]:
        for j in range(65):
            y=a+(b-a)*(j/64)**2
            w,h=beam_size(y)
            strength=.013+2.9/(1+max(0,y)*2.3)**1.9
            for l,k in [(-1,-1),(1,-1),(1,1),(-1,1)]:
                v.append(tuple(ray(0,y)+Vector((w*l/2,0,h*k/2))))
                colors.append((.58*strength,.73*strength,strength,1))
            if j:
                n=len(v)-8
                for k in range(4):
                    i=n+k; m=n+(k+1)%4
                    f.append((i,m,m+4,i+4))
    ob=mesh('LIFE','shaft',v,f,beam)
    ca=ob.data.color_attributes.new(name='falloff',type='FLOAT_COLOR',domain='POINT')
    ca.data.foreach_set('color',[a for col in colors for a in col])
    ob.visible_diffuse=False
    ob.visible_glossy=False
    ob.visible_shadow=False
    p=mat('specks',(.77,.86,1),0,2.0)
    v=[]; f=[]
    rng=random.Random(229)
    for j in range(170):
        y=rng.uniform(.09,6)
        w,h=beam_size(y)
        centre=ray(0,y)+Vector((w*rng.uniform(-.5,.5),0,h*rng.uniform(-.5,.5)))
        r=rng.uniform(.001,.005)
        idx=len(v)
        v.extend([tuple(centre+Vector(d)*r) for d in [(1,1,0),(-1,1,0),(0,-1,1),(0,-1,-1)]])
        f.extend([tuple(idx+k for k in face) for face in [(0,1,2),(0,3,1),(0,2,3),(1,3,2)]])
    dust=mesh('LIFE','motes',v,f,p)
    dust.shape_key_add(name='Basis')
    fl=dust.shape_key_add(name='draught')
    for j in range(170):
        step=Vector((rng.uniform(-.10,.04),rng.uniform(-.08,.08),rng.uniform(-.12,.14)))
        for k in range(4): fl.data[4*j+k].co+=step
    fl.slider_min=-1
    for frame,value in [(1,-.61),(73,.24),(141,.67),(216,-.42)]:
        fl.value=value
        fl.keyframe_insert(data_path='value',frame=frame)
    lamp('LIFE',ray(0,.263),(.57,.74,1.),4,.08)
