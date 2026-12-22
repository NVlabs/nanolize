"""Sounding | metres. +X to bow, +Y to source, +Z ship dorsal."""
import math, sys
from math import radians as rad, sin, cos, pi, sqrt
from mathutils import Vector, Quaternion
import bpy
import lensing

FPS=24
FRAMES={'S1':216,'S2':144,'S3':108,'S4':96,'S5':156}
START={'S1':0,'S2':216,'S3':360,'S4':468,'S5':564} # frames elapsed
def seconds(shot,frame):
    return (START[shot]+frame-1)/FPS

# Angular staging scale only. No physical mass assigned.
HOLE=(0.,480000.,0.)
RS=16000.
NORMAL=(-.135,-.118,1.)
BH_SPEC=dict(location=HOLE,rs_m=RS,normal=NORMAL,disc_inner=3.,disc_outer=11.6,
    temperature=4370.,doppler=.83,strength=2.7,opacity=.96,streaks=.97,
    contrast=4.1,spin_speed=.275,seed=3.71,time_offset=24.,stars='auto',star_strength=.235,
    sample_map=1024)
BH=KEY=None
# Primary chord and transverse station datums. Envelope includes blankets etc.
SPINE_A=-228.
SPINE_B=-12.
Y0=-7.
SPINE_W=5.
SPINE_H=4.5
PITCH=13.5
STATIONS=tuple(SPINE_A+i*PITCH for i in range(17))
HOT_Y=Y0+SPINE_W/2
COLD_Y=Y0-SPINE_W/2
TOP=SPINE_H/2
STERN=-242.
LIFE_ROOT=(-221.,COLD_Y,0.)
RING=(-147.,Y0,0.)
ROOT_R=7.
WING_L=23.3
WING_W=3.4
WINGS=16
ARRAY_FOOT=(-174.,Y0,TOP)
HEAD_A=(-174.,Y0,9.)
HEAD_B=(-174.,Y0,69.)
DISH=(-168.,Y0+1.,13.5)
TANK_X=(-120.,-106.5)
TANK_R=2.4
TANK_OFF=5.1
SHIELD=(-79.5,6.,0.)
SHIELD_R=14.
SHIELD_LIGHT=(-91.,3.,2.)
RELAY_DIAMETER=6.4
SHIELD_FOOT=(-79.5,HOT_Y,0.)
HAB_ROOT=(-12.,Y0,0.)
PORT=(0.,COLD_Y-1.5,0.) # mounting face
REEL_ROOT=(-39.,HOT_Y,0.)
EXIT=(-39.,7.5,0.)
DRUM=(-39.,6.58,.0)
DRUM_R=.20
LINE_D=.012
PROBE_R=.8
PAYOUT=.4
def free_length(f):
    """Metres, shot S3. Other shots never resolve travel. For displays see range_m."""
    return 7.+PAYOUT*(f-1)/FPS
def range_m(shot,f):
    return 1.+PAYOUT*seconds(shot,f)
def probe_center(f):
    return (EXIT[0],EXIT[1]+free_length(f)+PROBE_R,EXIT[2])

# Bow observatory, axis +Y. Radial coords in XZ. Interfaces for independent builders.
CAB_BASE=-1.5
WALL_R=1.27 # clear inside radius of cylindrical skirt
OUT_R=1.43
SILL=0.
CROWN_Y=.72
CLEAR_R=.60
CURVE_R=1.65
PANE_EDGE=(0.,CROWN_Y,0.)
PANE_APEX=(0.,CROWN_Y+CURVE_R-sqrt(CURVE_R**2-CLEAR_R**2),0.)
# hex apothem, at y=0 & .72. Side window four corners from side_point(i,t,q).
HEX_A=1.16
HEX_B=.71
def side_point(i,t,q,offset=0.):
    """Side pane surface. t=0..1 base to crown, q=-1..+1 across one flat.
    Offset metres along outward normal. i=0 right (+X) then counterclockwise toward +Z."""
    a=i*pi/3
    ap=HEX_A+(HEX_B-HEX_A)*t
    h=math.hypot(HEX_A-HEX_B,CROWN_Y)
    r=ap+offset*CROWN_Y/h
    v=q*ap/sqrt(3)
    return (r*cos(a)-v*sin(a),t*CROWN_Y+offset*(HEX_A-HEX_B)/h,r*sin(a)+v*cos(a))
T_LO=.135
T_HI=.855
Q_MAX=.77
# RACK supplies two horizontal rails at y=-.08 between |x|=.43 and .96
RAIL_Y=-.08
RAIL_Z=-.305
GRIP=(.035,.019)
CLIP=(-.449,RAIL_Y,RAIL_Z)
RAIL_SPAN=(.43,.96)
BACK_LCD=(0.,-1.36,.12)
BACK_WH=(.43,.24)
LCD_YAW=26.
PANE_LAP=.006
SHUTTER_POS=(0.,.97,1.4)
REEL_HOOP=(-39.,7.22,0.)
HOOP_R=.83
BEACON=(-221.,-12.6,0.)
ACQUIRE=130
LCD_L=(-.685,.025,.015)
LCD_R=(.678,.075,-.072)
LCD_WH=(.39,.235)
BOOK=(-.212,-.194,-.065)
BOOK_SIZE=(.152,.013,.203)
BULB=(.215,-.12,.055)
# (start, end, first look point, last look point, focal length, roll deg, focus at mid)
PATHS={
 'S1':((1520,-8100,894),(1840,-8070,432),(-670,400000,9280),(-5800,400000,6850),37.,0.,8100),
 'S2':((-255.,86.,39.),(-234.,83.,32.),(-138.,-7.,5.),(-122.,-7.,3.),29.,3.,142),
 'S3':((-35.8,2.72,1.18),(-35.48,3.57,1.35),(-39.,10.94,0.),(-39.,10.85,0.),41.,-6.,12.3),
 'S4':((1.5,4.22,.84),(.025,3.58,.62),(.05,.64,.10),(-.07,.61,.05),53.,-6.,3.22),
 'S5':((.057,-.827,.027),(-.032,-.752,.006),(.008,.72,-.058),(-.004,.72,.01),21.,3.,.68)}

def sync(id_block,origin='S4'):
    """Optional. Call after keying an Object, Key, node tree etc. using 'origin' local frames.
    At shot setup shift just those keys to keep one continuous performance. No farm code."""
    ad=id_block.animation_data
    if ad and ad.action:
        ad.action['base_origin']=origin
        ad.action['base_shift']=0

def _sync_actions(shot):
    for ac in bpy.data.actions:
        if 'base_origin' not in ac or not ac.users: continue
        shift=START[ac['base_origin']]-START[shot]
        delta=shift-ac['base_shift']
        if not delta: continue
        for fc in ac.fcurves:
            for p in fc.keyframe_points:
                left,right=p.handle_left.x,p.handle_right.x
                p.co.x+=delta
                p.handle_left.x=left+delta
                p.handle_right.x=right+delta
            fc.update()
        ac['base_shift']=shift

def setup_shot(shot_id):
    s=bpy.context.scene
    s.camera=bpy.data.objects['CAM_'+shot_id]
    s.frame_start=1
    s.frame_end=FRAMES[shot_id]
    # Only touch the kit's two time keys. Idempotent when build.py previews successive cameras.
    nt=BH['world'].node_tree
    path=BH['time'].outputs[0].path_from_id('default_value')
    for fc in nt.animation_data.action.fcurves:
        if fc.data_path==path:
            for k in fc.keyframe_points:
                k.co.y=BH_SPEC['time_offset']+seconds(shot_id,k.co.x)
                k.interpolation='LINEAR'
            fc.update()
    _sync_actions(shot_id)
    s.frame_set(1)

def cameras(scene):
    for sid,(p,q,u,v,mm,roll,focus) in PATHS.items():
        data=bpy.data.cameras.new('CAM_'+sid)
        ob=bpy.data.objects.new(data.name,data)
        scene.collection.objects.link(ob)
        data.lens=mm
        data.clip_end=1200000
        data.clip_start=.01 if sid in ('S3','S4','S5') else .5
        data.sensor_width=36
        data.sensor_fit='HORIZONTAL'
        data.dof.focus_distance=focus
        data.dof.aperture_fstop=9.
        prev=None
        for f,a,b in [(1,p,u),(FRAMES[sid],q,v)]:
            ob.location=a
            rot=(Vector(b)-Vector(a)).to_track_quat('-Z','Y') @ Quaternion((0,0,1),rad(roll))
            ob.rotation_euler=rot.to_euler() if prev is None else rot.to_euler('XYZ',prev)
            prev=ob.rotation_euler.copy()
            for k in ['location','rotation_euler']: ob.keyframe_insert(k,frame=f)
        for fc in ob.animation_data.action.fcurves:
            for k in fc.keyframe_points: k.interpolation='LINEAR'

def build_base():
    global BH,KEY
    s=bpy.context.scene
    r=s.render
    r.engine='CYCLES'
    r.resolution_x,r.resolution_y,r.resolution_percentage=3840,2160,100
    r.fps=FPS
    r.fps_base=1.
    r.compositor_device='CPU'
    s.cycles.samples=128
    s.cycles.use_denoising=True
    s.cycles.max_bounces=8
    s.cycles.transparent_max_bounces=12
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    BH=lensing.black_hole(s,**BH_SPEC)
    KEY=lensing.key_light(s,BH,strength=6.2,temperature=4950.,world_light=False)
    KEY.data.angle=rad(3.2)
    KEY.visible_glossy=False  # reflected sky comes from BH itself
    KEY.rotation_euler=Vector((-.143,1.,-.028)).to_track_quat('Z','Y').to_euler()
    cameras(s)
    blockout(s)
    setup_shot('S1')

def blockout(s):
    """All stand-ins stay independent. Fast direct mesh creation for repeated set builds."""
    import bmesh
    def group(id):
        nonlocal col
        col=bpy.data.collections.new('PROXY_'+id)
        s.collection.children.link(col)
    col=None
    def mat(n,c,metal=0.,emit=0.,rough=.32):
        m=bpy.data.materials.new('BLOCK_'+n)
        m.use_nodes=True
        b=m.node_tree.nodes.get('Principled BSDF')
        b.inputs['Base Color'].default_value=(*c,1.)
        b.inputs['Metallic'].default_value=metal
        b.inputs['Roughness'].default_value=rough
        if emit:
            b.inputs['Emission Color'].default_value=(*c,1.)
            b.inputs['Emission Strength'].default_value=emit
        return m
    alloy=mat('alloy',(.37,.36,.34),.67)
    grey=mat('grey',(.165,.17,.18),.44)
    dark=mat('dark',(.035,.042,.051),.28)
    bone=mat('ceramic',(.65,.615,.56))
    foil=mat('foil',(.76,.448,.124),.74)
    hot=mat('root',(.89,.042,.009),.12,.84)
    ice=mat('scope',(.009,.042,.058),.1,.47)
    amber=mat('work',(.95,.54,.16),0,5)
    flash=mat('flash',(1,.92,.82),0,120.)
    def obj(m):
        ob=bpy.context.object
        for c in list(ob.users_collection): c.objects.unlink(ob)
        col.objects.link(ob)
        ob.name=col.name+'_block'
        ob.data.materials.append(m)
        return ob
    def lamp(p,q,w,color,angle=None):
        ld=bpy.data.lights.new(col.name+'_lamp','SPOT' if angle else 'POINT')
        ld.energy=w
        ld.color=color
        ld.shadow_soft_size=.08
        if angle: ld.spot_size=rad(angle)
        ob=bpy.data.objects.new(ld.name,ld)
        col.objects.link(ob)
        ob.location=p
        ob.rotation_euler=(Vector(q)-Vector(p)).to_track_quat('-Z','Y').to_euler()
    def primitive(m,p,fn,**kw):
        name=col.name+'_block'
        me=bpy.data.meshes.new(name)
        bm=bmesh.new()
        fn(bm,**kw)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(m)
        ob=bpy.data.objects.new(name,me)
        col.objects.link(ob)
        ob.location=p
        return ob
    def box(p,sz,m,a=(0,0,0)):
        o=primitive(m,p,bmesh.ops.create_cube,size=1.)
        o.scale=sz
        o.rotation_euler=a
        return o
    def rod(p,q,r,m,n=12,r2=None):
        a,b=Vector(p),Vector(q)
        o=primitive(m,(a+b)*.5,bmesh.ops.create_cone,segments=n,radius1=r,
                    radius2=r if r2 is None else r2,depth=(b-a).length,cap_ends=True)
        o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler()
        return o
    def ball(p,r,m):
        o=primitive(m,p,bmesh.ops.create_uvsphere,u_segments=32,v_segments=16,radius=r)
        for t in o.data.polygons:t.use_smooth=True
        return o
    def ring(p,r,w,m):
        bpy.ops.mesh.primitive_torus_add(major_radius=r,minor_radius=w,location=p,rotation=(pi/2,0,0),major_segments=64,minor_segments=10)
        return obj(m)
    group('SPINE')
    for y in (COLD_Y+.24,HOT_Y-.24):
        for z in (-2.,2.): box((-120.,y,z),(216.,.43,.43),alloy)
        for i,x in enumerate(STATIONS[:-1]):
            rod((x,y,2),(x+PITCH,y,-2),.23,bone,6)
            if i in (0,3,6,9,12,15):
                box((x+5.,Y0,0),(10.,4.,3.8),grey if i%2 else bone)
    for x in STATIONS: box((x,Y0,0),(.47,5,4.5),grey)
    rod((STERN+4,Y0,0),(-228,Y0,0),5,grey,10,3.2)
    for a in range(4):
        y=Y0+2.4*cos(pi*a/2)
        z=2.4*sin(pi*a/2)
        rod((STERN,y,z),(STERN+5,y,z),1.65,dark,12,.85)
    group('LIFE')
    box((-221,-11,0),(3,3,3),alloy)
    ball((-221,-12.6,0),.37,flash)
    e=flash.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
    for f in range(130,216,24):
        for d,v in [(-2,0),(0,480),(2,0)]:
            e.default_value=v
            e.keyframe_insert('default_value',frame=f+d)
    sync(flash.node_tree,'S1')
    group('ARRAY')
    rod(ARRAY_FOOT,HEAD_B,.68,bone,4)
    for x,y,z in (HEAD_A,HEAD_B):
        box((x,y,z),(3,2.8,3),foil)
        rod((x,y+1,z),(x,y+2,z),.7,bone,24,2)
    x,y,z=DISH
    rod(HEAD_A,DISH,.46,grey)
    relay=rod(DISH,(x,y+3,z+1),.91,bone,24,RELAY_DIAMETER/2)
    for f,a in [(1,-.22),(129,.07)]:
        ray=Vector((sin(a),cos(a),.32)).normalized()
        relay.rotation_euler=ray.to_track_quat('Z','Y').to_euler()
        relay.location=Vector(DISH)+1.58*ray
        relay.keyframe_insert('rotation_euler',frame=f)
        relay.keyframe_insert('location',frame=f)
    sync(relay,'S2')
    rod((x,y,z-3),(x,y+2,z-4),.4,alloy,20,1.6)
    group('RING')
    x,y,z=RING
    rod((x-3,y,z),(x+3,y,z),5.4,grey,32)
    for i in range(WINGS):
        a=(i+.5)*2*pi/WINGS+(-1)**i*.026
        b=(i+1.5)*2*pi/WINGS+(-1)**(i+1)*.026
        def wing(t,ax=0,u=a):return (x+ax,y+cos(u)*t,sin(u)*t)
        for t in (-2,2):
            rod(wing(7,t),wing(7,t,b),.43,dark)
        rod(wing(5.3,-1.4),wing(7,-1.4),.65,hot)
        rod(wing(7,-1.4),wing(9,(-1)**i*1.45),.64,hot)
        for j in range(4):
            d=11.45+5.35*j
            blade=box(wing(d,(-1)**i*1.45),(.165,5.25,3.35),bone if i%4 else alloy)
            blade.rotation_mode='QUATERNION'
            for f,twist in [(-22+i*3,-.07),(129+i*2,.07)]:
                blade.rotation_quaternion=Quaternion((1,0,0),a) @ Quaternion((0,1,0),(.23+twist)*(-1)**i+.06*(-1)**j)
                blade.keyframe_insert('rotation_quaternion',frame=f)
            sync(blade,'S2')
        rod(wing(7,-1.6),wing(29,(-1)**i*1.45),.17,grey)
    group('TANKS')
    for x in TANK_X:
        for y,z in ((Y0+5.1,0),(Y0-5.1,0),(Y0,5.1),(Y0,-5.1)):
            rod((x-3,y,z),(x+3,y,z),TANK_R,alloy,20)
            for d in (-3,3):ball((x+d,y,z),TANK_R,alloy)
    group('SHIELD')
    rod(SHIELD_FOOT,SHIELD,2.,grey,6,7.)
    rod(SHIELD,(-79.5,6.7,0),14.,bone,24)
    rod((-79.5,6.71,0),(-79.5,6.75,0),11.,grey,24)
    lamp(SHIELD_LIGHT,SHIELD_FOOT,910,(1,.57,.31))
    group('HAB')
    rod(HAB_ROOT,(5,Y0,0),3.9,bone,16)
    rod((0,Y0,0),(0,CAB_BASE,0),2.4,grey,24,1.43)
    rod(PORT,(0,-12.1,0),.8,alloy,24)
    group('REEL')
    rod(REEL_ROOT,DRUM,.36,alloy,4)
    box(DRUM,(.95,.65,.85),foil)
    rod((-38.5,6.58,0),(-38.38,6.58,0),.39,grey,20)
    index=box((-38.37,6.58,0),(.015,.68,.072),bone)
    for f in (1,216):
        index.rotation_euler.x=(f-1)/FPS*PAYOUT/DRUM_R
        index.keyframe_insert('rotation_euler',frame=f)
    for fc in index.animation_data.action.fcurves:
        for kp in fc.keyframe_points:kp.interpolation='LINEAR'
        fc.extrapolation='LINEAR'
    sync(index,'S3')
    ring(REEL_HOOP,HOOP_R,.07,bone)
    rod(DRUM,EXIT,.15,alloy)
    for dx,dz in ((.76,0),(-.76,0),(0,.76),(0,-.76)):
        rod((-39+dx,7.2,dz),(-39,6.,0),.045,alloy)
    lamp((-38.20,7.34,.12),(-39,14.,0),1150,(1,.91,.77),24)
    lamp((-38.3,6.16,.57),DRUM,15,(1,.45,.19))
    group('PROBE')
    c=probe_center(54)
    start=len(col.objects)
    ball(c,.8,bone)
    rod((c[0],c[1]-.86,0),(c[0],c[1]-.73,0),.25,dark)
    braid=rod(EXIT,(c[0],c[1]-.83,0),LINE_D/2,mat("yarn",(.8,.74,.62),0,.36))
    rod((c[0]-1.6,c[1],0),(c[0]+1.1,c[1],0),.045,alloy)
    ball((c[0]+.5,c[1]-.58,0),.04,amber)
    for ob in list(col.objects)[start:]:
        init=ob.location.copy()
        for f in (-359,361):
            dy=free_length(f)-free_length(54)
            ob.location.y=init.y+dy*(.5 if ob==braid else 1.)
            ob.keyframe_insert('location',frame=f)
            if ob==braid:
                ob.scale.z=(free_length(f)-.03)/(free_length(54)-.03)
                ob.keyframe_insert('scale',frame=f)
        for fc in ob.animation_data.action.fcurves:
            for k in fc.keyframe_points: k.interpolation='LINEAR'
        sync(ob,'S3')
    def sheet(verts,faces,m,smooth=False):
        me=bpy.data.meshes.new(col.name+'_surface')
        me.from_pydata(verts,[],faces)
        ob=bpy.data.objects.new(col.name+'_surface',me)
        col.objects.link(ob)
        me.materials.append(m)
        if smooth:
            for poly in me.polygons:poly.use_smooth=True
    group('DOME')
    ring((0,0,0),1.25,.144,bone)
    ring((0,CROWN_Y,0),.658,.066,alloy)
    ring((0,.66,0),.635,.034,dark)
    for i in range(6):
        boundary=[side_point(i,t,q) for t,q in [(0,-1),(1,-1),(1,1),(0,1)]]
        aperture=[side_point(i,t,q) for t,q in [(T_LO,-Q_MAX),(T_HI,-Q_MAX),(T_HI,Q_MAX),(T_LO,Q_MAX)]]
        sheet(boundary+aperture,[(k,(k+1)%4,4+(k+1)%4,4+k) for k in range(4)],alloy)
        for j in range(4):rod(aperture[j],aperture[j-1],.014,dark)
        v=[]
        for k in range(13):
            a=i*pi/3+math.atan((k/6-1)/sqrt(3))
            v.extend([side_point(i,1,k/6-1),(cos(a)*.648,CROWN_Y,sin(a)*.648)])
        sheet(v,[(2*j,2*j+1,2*j+3,2*j+2) for j in range(12)],grey)
        p=side_point(i,0,1)
        q=side_point(i,1,1)
        rod(p,q,.078,bone)
        rod(q,side_point(i,1,-1),.059,grey)
        rod(p,side_point(i,0,-1),.089,alloy)
        a=i*pi/3
        box((1.54*cos(a),.04,1.54*sin(a)),(.6,.1,.76),grey,(0,-a,0))
    for i in range(24):
        a=2*pi*i/24
        box((1.34*cos(a),-.75,1.34*sin(a)),(.14,1.5,.36),alloy,(0,-a,0))
    group('GLASS')
    g=mat('Pane',(.86,.92,.94))
    nt=g.node_tree
    tr=nt.nodes.new('ShaderNodeBsdfTransparent')
    rays=nt.nodes.new('ShaderNodeLightPath')
    fil=nt.nodes.new('ShaderNodeMixRGB')
    nt.links.new(rays.outputs['Is Shadow Ray'],fil.inputs[0])
    fil.inputs[1].default_value=(.73,.8,.82,1)
    fil.inputs[2].default_value=(.12,.125,.13,1)
    nt.links.new(fil.outputs[0],tr.inputs[0])
    refl=nt.nodes.new('ShaderNodeBsdfAnisotropic')
    refl.inputs['Roughness'].default_value=.002
    mix=nt.nodes.new('ShaderNodeMixShader')
    coat=nt.nodes.new('ShaderNodeMath')
    coat.operation='MULTIPLY_ADD'
    nt.links.new(nt.nodes.new('ShaderNodeNewGeometry').outputs['Backfacing'],coat.inputs[0])
    coat.inputs[1].default_value=-.255
    coat.inputs[2].default_value=.29
    nt.links.new(coat.outputs[0],mix.inputs[0])
    nt.links.new(tr.outputs[0],mix.inputs[1])
    nt.links.new(refl.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs['Surface'])
    v=[PANE_APEX]
    f=[]
    for j in range(1,25):
        r=CLEAR_R*j/24
        for i in range(96):
            a=2*pi*i/96
            v.append((r*cos(a),PANE_APEX[1]-CURVE_R+sqrt(CURVE_R**2-r*r),r*sin(a)))
            p=1+(j-1)*96+i
            q=1+(j-1)*96+(i+1)%96
            f.append((0,q,p) if j==1 else (p-96,q-96,q,p))
    sheet(v,f,g,True)
    for i in range(6):
        sheet([side_point(i,t,q) for t,q in [(T_LO-.012,-Q_MAX-.012),(T_HI+.012,-Q_MAX-.012),
                                                    (T_HI+.012,Q_MAX+.012),(T_LO-.012,Q_MAX+.012)]],[(0,1,2,3)],g)
    group('RACK')
    rod((0,-1.6,0),(0,-1.46,0),1.33,dark,32)
    for k in (-1,1):
        box((k*.855,-.71,0),(.35,1.31,1.2),grey)
        for j in range(4):
            box((k*.5,-1.27,-.42+.31*j),(.5,.32,.27),alloy)
        rod((k*.43,RAIL_Y,RAIL_Z),(k*.96,RAIL_Y,RAIL_Z),.02,foil)
        rod((k*.48,-.01,.48),(k*.78,-.01,.48),.02,amber)
    lamp((-.32,-1.14,.58),BOOK,2,(1,.63,.38))
    lamp((-.43,-.465,-.172),BOOK,2.2,(.84,.91,1))
    group('PANEL')
    for x,y,z in (LCD_L,LCD_R):
        a=math.copysign(rad(LCD_YAW),-x)
        box((x,y,z),(.44,.05,.28),dark,(0,0,a))
        box((x+.028*sin(a),y-.028*cos(a),z),(.39,.005,.235),ice,(0,0,a))
        box((x-.028*sin(a),y+.028*cos(a),z),(.34,.005,.16),grey,(0,0,a))
        for i in range(-3,4):
            box((x+.034*sin(a),y-.034*cos(a),z+i*.023),(.335,.003,.002),amber if i==0 else alloy,(0,0,a))
    box(BACK_LCD,(.43,.08,.24),ice)
    for j in (-1,0,1):
        box((0,-1.318,.12+j*.036),(.36,.006,.005),amber if j==0 else alloy)
    group('LOG')
    notebook=box(BOOK,BOOK_SIZE,bone,(-.2,.27,.23))
    for f,dy,rot in [(1,.042,-.15),(96,0,.02),(186,-.058,.35),(252,-.039,.17)]:
        notebook.location.y=BOOK[1]+dy
        notebook.rotation_euler.y=rot
        notebook.keyframe_insert('location',frame=f)
        notebook.keyframe_insert('rotation_euler',frame=f)
    sync(notebook,'S4')
    cord=rod(CLIP,(-.296,-.18,-.14),.0025,alloy)
    for f in [1,96,186,252]:
        # Match the book's keyed corners for the camera fallback.
        dy,rot={1:(.042,-.15),96:(0,.02),186:(-.058,.35),252:(-.039,.17)}[f]
        e=notebook.rotation_euler.copy()
        e.y=rot
        end=Vector(BOOK)+Vector((0,dy,0))+e.to_matrix() @ Vector((-.076,0,-.101))
        vec=end-Vector(CLIP)
        cord.location=(Vector(CLIP)+end)/2
        cord.rotation_euler=vec.to_track_quat('Z','Y').to_euler()
        cord.scale.z=vec.length/(Vector(CLIP)-Vector((-.296,-.18,-.14))).length
        for key in ('location','rotation_euler','scale'):cord.keyframe_insert(key,frame=f)
    sync(cord,'S4')
    coffee=ball(BULB,.056,foil)
    coffee.scale.z=1.4
    straw=rod((.23,-.12,.1),(.248,-.12,.22),.006,bone)
    for o in (coffee,straw):
        initial=o.location.copy()
        for f in (1,252):
            o.location=initial+Vector((.00035,.0001,-.00019))*(f-163)
            o.keyframe_insert('location',frame=f)
        for fc in o.animation_data.action.fcurves:
            for k in fc.keyframe_points:k.interpolation='LINEAR'
        sync(o,'S4')
