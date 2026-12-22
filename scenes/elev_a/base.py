"""Lead layout. Metres ENU. The constants and timing helpers below are the join
between independently built regions. No evaluated Python is needed in the file.
"""
import math, os, json
import bpy
from mathutils import Vector
import shared

FPS = 24
RESOLUTION = (3840,2160)
with open(os.path.join(os.path.dirname(__file__),'contracts.json')) as _f:
    SHOTS = {s['id']:s for s in json.load(_f)['shots']}
FRAMES = {k:v['frames'] for k,v in SHOTS.items()}
# First local frame corresponds to 06:06:00 + OFFSET / FPS. Handles live locally.
OFFSET = dict(S1=0, S2=88, S3=156, S4=1190)
SUN_AZ, SUN_GEOMETRIC = shared.SUN_SEA
SUN_APPARENT, SUN_DIAMETER = -.27,.537
WIND_AZ, WIND_SPEED = 282.,6.4
AIR_C = 26
def bearing(az, r=1.):
    a = math.radians(az)
    return (r*math.sin(a),r*math.cos(a))
WIND_XY = bearing(WIND_AZ,WIND_SPEED)
# mean sea level, Hs in metres, and two offshore trains (Hs, to az, T, wavelength)
SEA_Z, OUTSIDE_HS, BERTH_HS = 0.,1.35,.22
TRAINS = ((1.06,248,6.5,66),(.84,153,12.38,239))
BASIN_R, RING_R, OUTER_R = 400.,460.,600.
WALL_R, WALL_W, WALL_TOP = 591.,18.,8.
# 10 degree sectors on 5 degree centres. Three missing to admit ships west.
WALL_AZ = tuple(a for a in range(5,360,10) if a not in (255,265,275))
# Gaps on the 240 / 60 view axis. Inner entrance around 280 deg.
RING_AZ = (0,20,40,80,100,120,140,160,180,200,226,260,300,320,340)
HULL_SIZE = (112.,120.,30.)  # tangent length, radial span, height incl draft
RING_DECK = 10.
# Local +Y outboard, local X tangent. Rotate local geometry by -az about Z.
def polar(az, r, z, along=0.):
    x,y = bearing(az,r)
    u,v = bearing(az+90,along)
    return (x+u,y+v,z)
BRIDGE_Z, BRIDGE_W = 12.,6.
SPUR = ((100,0,6),(400,0,12)) # to a landing on the east inner rim
BEACON_AZ = (5,55,105,155,195,235,245,285,325)
BEACONS = tuple(polar(a,WALL_R,19) for a in BEACON_AZ)
MORSE_FRAMES = ((1,13),(25,37),(49,85))  # inclusive start, exclusive end, repeat 360f
PAD_AZ, PAD_R, PAD_Z, PAD_D = (229,80),545.,30.,20.
PADS = tuple(polar(a,PAD_R,PAD_Z) for a in PAD_AZ)
PAD_SOCKS = tuple(polar(a,528,PAD_Z+5,10) for a in PAD_AZ)
SPRAY_AZ = (235,245,85,95,115)
SPRAY = tuple(polar(a,600,1) for a in SPRAY_AZ)

DECK_Z = 6.
FLOAT_SIZE, FLOAT_DRAFT = (200.,130.),24.
QUAY_X = -100.
BOLLARDS = tuple((-99.,y,6.65) for y in (-49.,-24.,25.,51.))
CRANES = ((-76.,-31.,6.),(-68.,40.,6.))
BOOM_TIPS = ((-115.,-12.,45.),(-47.,11.,56.))
SHIP, SHIP_SIZE, SHIP_DRAFT = (-110.,4.,0.), (80.,16.2),6.15 # length along +Y
TUG, TUG_SIZE, TUG_DRAFT, TUG_AZ = (-132.,-53.,0.),(27.59,12.93),6.15,55.
HALL_SIZE, ROOF_Z = (60.,48.,28.),34.
BAY_W, BAY_H = 23.,15.2 # west cargo door
# PORT makes the flotation outside the 60 x 48 footprint. HALL floor inside,
# LINE owns pit incl watertight lining below Z6, PORT closes below Z-18.
THROAT = shared.THROAT
PIT_Z = -18.
REEL_RADIUS = 2.1
REEL = (0.,-REEL_RADIUS,-10.) # axis X, north tangent on ribbon
RIBBON = (0.,0.,14990.)
RIBBON_LENGTH = 30000.
BRASS_Y, BRASS_W = 0.,.24
DESK_FRONT, DESK_SIZE = (11.,-2.6,6.),(6.6,4.8,5.) # south centre at foot
BOARD = (11.,-2.69,10.12)
BOARD_SIZE = (6.36,.16,1.13)
BOARD_ROW = '12 MAR   06:06   07   HIGH DOCK'
GLASS = (11.,-2.61,8.28)
GLASS_SIZE = (5.98,.035,2.12)
FAN = (-29.,8.,23.42)
HALL_FLOODS = ((-8.,-8.,21.),(8.,-8.,21.))
HALL_AIM = (0.,0.,13.)
CAR_START, ACCEL = (0.,0.,12.5),.215
PINS = tuple((x,y,z+CAR_START[2]) for x,y,z in shared.PIN_CENTRES)
CRADLE_FEET = tuple((x,y,6.) for x in (-5.88,5.88) for y in (-2.,2.))
PROOF = (-5.23,-3.18,15.62)  # facing south
LEDGE_STOW, LEDGE_OUT = (-6.45,-4.18,12.72),(-5.12,-4.18,12.72)
LEDGE_SIZE = (2.72,1.18,.32)
LEDGE_FRAMES = (15,54) # S2
GRIP_FRAMES = (56,67) # S2
PROOF_ON, KNOCKS, RELEASE = 11,(17,25),25 # S3
# Open leg envelopes (z, |x centre|, width along x, depth along y)
LEG_SECTIONS = ((6,36,10,24),(34,36,10,24),(110,21.7,7,18),
                (177,11.6,5.6,13),(200,9,4.8,11))
CROWN_Z = 200.
GUIDES = ((-5.25,0,199),(5.25,0,199))
# Outriggers from the legs stop at these two seats on the south face.
SEATS = ((-11.6,-10.5,176.),(11.6,-10.5,176.))
GALLERY_Z = 176.54
GALLERY_SIZE = (25.2,3.5)
GALLERY_Y = -12.25
RAIL_Z = 177.78
# Return at the camera's left incl an elbow and permit, open camera port to right.
RAIL_END = (-.41,-11.645,RAIL_Z)
RAIL_BEND = (-1.28,-11.48,RAIL_Z)
TAG = (-.50,-11.628,177.75)
CROWN_SOCK = (9.3,-6.7,201.)
CROWN_FLOODS = ((-6.15,-5.65,200.48),(6.15,-5.65,200.48))
CROWN_AIM = (0.,0.,222.)
# Two lanes for LIFE at right angles to the view, well in front of the tower
TERN_LOW = (-690.,-431.,55.)
TERN_HIGH = (0.,-14.,228.)

# Location and aim in metres. Lens in contracts.json, horizontal fit 36 mm.
CAM_PATHS = {
 'S1': (((-756.6,-488.2,46.5),(24.,-42.,75.)),((-753.,-492.,46.72),(23.,-40.,77.))),
 'S2': (((13.6,-19.75,10.45),(3.54,-1.6,11.9)),((12.85,-19.38,10.54),(3.35,-1.65,12.21))),
 'S3': (((-6.3,-12.45,14.65),(-1.7,-2.8,14.52)),((-5.89,-12.05,14.79),(-1.54,-2.86,14.79))),
 'S4': (((0.,-12.,176.98),(0.,0.,216.)),((0.,-12.,176.98),(0.,0.,225.)))
}
def car_travel(frame, shot='S3'):
    """Cumulative metres for a local shot frame. No change in speed across a cut."""
    t = max(0.,(frame + OFFSET[shot] - OFFSET['S3'] - RELEASE) / FPS)
    return .5 * ACCEL * t*t

def cue(owner, shot):
    """After keying an ID (object, node_tree etc) in local frames of 'shot',
    tag that action once. setup_shot aligns only these actions across the edit.
    Only for story cues. Ambient loops should run in unmodified local time.
    """
    action = owner.animation_data.action
    action['port_offset'] = OFFSET[shot]
    return owner

def animate_car(root):
    """Key the shared drive in S3 time with the skipped interval sampled at 1 Hz.
    Include both sides of shutter and handles. CAR may add the grip on Y.
    """
    for f in [*range(220), *range(220,1032,24), *range(1032,1254)]:
        shared.key_travel(root,f,car_travel(f))
    cue(root,'S3')
    # Leave the rest pose available while the builder adds local fittings.
    root.location=tuple(root['initial_xyz'])
    for ob in root.children:
        if 'roll_sign' in ob:
            cue(ob,'S3')
            ob.rotation_euler.x=0.
    return root

def _retime(sid):
    for a in bpy.data.actions:
        if 'port_offset' not in a or not a.users: continue
        delta = a['port_offset'] - OFFSET[sid]
        if not delta: continue
        for fc in a.fcurves:
            for k in fc.keyframe_points:
                k.co_ui.x += delta
            fc.update()
        a['port_offset'] = OFFSET[sid]

def setup_shot(shot_id):
    sc=bpy.context.scene
    sc.camera=bpy.data.objects['CAM_'+shot_id]
    sc.frame_start=1
    sc.frame_end=FRAMES[shot_id]
    _retime(shot_id)
    sc.frame_set(1)

def collect(root, collection):
    """Relink a shared builder result to the package collection."""
    for ob in [root]+list(root.children_recursive):
        if ob.name not in collection.objects: collection.objects.link(ob)
        for c in list(ob.users_collection):
            if c!=collection: c.objects.unlink(ob)
    return root

def _cameras(sc):
    for sid,poses in CAM_PATHS.items():
        d=bpy.data.cameras.new('CAM_'+sid)
        d.lens=SHOTS[sid]['lens_mm']
        d.sensor_fit='HORIZONTAL'
        d.sensor_width=36.
        d.clip_start=.04
        d.clip_end=1e7
        cam=bpy.data.objects.new(d.name,d)
        sc.collection.objects.link(cam)
        for (pt,aim),f in zip(poses,(1,FRAMES[sid])):
            cam.location=pt
            v=Vector(aim)-Vector(pt)
            cam.rotation_euler=(math.pi/2+math.atan2(v.z,math.hypot(v.x,v.y)),0.,-math.atan2(v.x,v.y))
            cam.keyframe_insert('location',frame=f)
            cam.keyframe_insert('rotation_euler',frame=f)
        d.dof.focus_distance=(Vector(SHOTS[sid]['subject'])-Vector(poses[0][0])).length
        d.dof.aperture_fstop=8.
    sc.camera=bpy.data.objects['CAM_S1']

# ---- disposable maquette, one independently removable collection per trade ----
def _proxy(sc):
    mats={}
    for name,color,metal,rough,power in [
        ('dark','#27323B',.25,.44,0),('sea','#1A3046',.15,.22,0),
        ('steel','#657784',.36,.37,0),('alloy','#A3AAA8',.56,.41,0),
        ('deck','#52616C',.28,.29,0),('white','#D7D5C9',.18,.39,0),
        ('ochre','#D19742',.18,.42,0),('green','#336456',.05,.45,0),
        ('oxide','#924B36',.22,.5,0),('warm','#FFBB74',.04,.38,2.2),
        ('letter','#FFE7B8',.1,.43,.75),('lamp','#ECF2FF',.1,.35,5)]:
        m=bpy.data.materials.new('BLOCK_'+name)
        m.diffuse_color=shared.linear(color)
        m.use_nodes=True
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value=m.diffuse_color
        p.inputs['Roughness'].default_value=rough
        p.inputs['Metallic'].default_value=metal
        if power:
            p.inputs['Emission Color'].default_value=m.diffuse_color
            p.inputs['Emission Strength'].default_value=power
        mats[name]=m
    def group(rid):
        c=bpy.data.collections.new('PROXY_'+rid)
        sc.collection.children.link(c)
        return c
    def box(label,loc,size,mat='steel',angle=0):
        mesh=bpy.data.meshes.new(c.name+'_'+label)
        verts=[tuple(s*t*.5 for s,t in zip(v,size)) for v in shared._SIGNS]
        mesh.from_pydata(verts,[],shared._BOX_FACES)
        mesh.materials.append(mats[mat])
        o=bpy.data.objects.new(mesh.name,mesh)
        c.objects.link(o)
        o.location=loc
        o.rotation_euler.z=math.radians(-angle)
        return o
    def bar(label,a,b,w,mat='steel',depth=None):
        v=Vector(b)-Vector(a)
        o=box(label,(Vector(a)+Vector(b))*.5,(w,depth or w,v.length),mat)
        o.rotation_euler=v.to_track_quat('Z','Y').to_euler()
        return o
    def plate(label,text,loc,size):
        m=bpy.data.curves.new(c.name+label,'FONT')
        m.body=text
        m.align_x='CENTER'
        m.align_y='CENTER'
        m.size=size
        m.materials.append(mats['letter'])
        o=bpy.data.objects.new(m.name,m)
        c.objects.link(o)
        o.location=loc
        o.rotation_euler.x=math.pi/2
    def flood(loc,target,w,power):
        l=bpy.data.lights.new(c.name+'_test','AREA')
        l.energy=power
        l.shape='DISK'
        l.size=w
        l.color=(1.,.82,.64)
        o=bpy.data.objects.new(l.name,l)
        c.objects.link(o)
        o.location=loc
        o.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    def opening(label,z,sx,sy,t,mat):
        for i in (-1,1):
            box(label,(i*(sx+10)/4,0,z),((sx-10)/2,sy,t),mat)
            box(label,(0,i*(sy+9)/4,z),(10,(sy-9)/2,t),mat)
    c=group('SEA')
    # Keep the horizon distinct from the basin in the lighting scouts.
    nt=mats['sea'].node_tree
    p=nt.nodes.get('Principled BSDF')
    p.inputs['IOR'].default_value=1.334
    p.inputs['Roughness'].default_value=.29
    p.inputs['Specular IOR Level'].default_value=.22
    p.inputs['Metallic'].default_value=0
    uv=nt.nodes.new('ShaderNodeNewGeometry')
    mp=nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value=(.46,.2,1.)
    nt.links.new(uv.outputs['Position'],mp.inputs['Vector'])
    v=mp.inputs['Location']
    v.default_value=(0.,0.,0.)
    v.keyframe_insert('default_value',frame=1)
    v.default_value=(9.,-.92,0.)
    v.keyframe_insert('default_value',frame=217)
    for fc in nt.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'
    tex=nt.nodes.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value=1.
    tex.inputs['Detail'].default_value=2.
    nt.links.new(mp.outputs['Vector'],tex.inputs['Vector'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.34
    bump.inputs['Strength'].default_value=.62
    nt.links.new(tex.outputs['Fac'],bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'],p.inputs['Normal'])
    opening('Pacific',-.5,60000,60000,1,'sea')
    c=group('RING')
    for a in WALL_AZ:
        box('wall',polar(a,WALL_R,0),(102,WALL_W,16),'steel',a)
        if a in (235,245):
            for row in (3.,5.15,7.05):
                for i in range(44):
                    width=.7+row*.07
                    box('aperture',polar(a,600.,row,(i-21.5)*2.26), (width,.06,width),'dark',a)
    for a in RING_AZ:
        box('float',polar(a,460,8),(112,120,4),'alloy',a)
        for t in (-34,34): box('hull',polar(a,460,-7,t),(24,100,26),'dark',a)
    for a,b in zip(RING_AZ,RING_AZ[1:]+(360,)):
        if a!=260:
            for z in (10.6,13.15):
                bar('link',polar(a,460,z,56),polar(b,460,z,-56),BRIDGE_W,'steel',.35)
            p1,p2=Vector(polar(a,460,10.6,56)),Vector(polar(b,460,10.6,-56))
            count=round((p1-p2).length/8.)
            for j in range(count):
                bar('brace',p1.lerp(p2,j/count)+Vector((0,0,(j%2)*2.55)),p1.lerp(p2,(j+1)/count)+Vector((0,0,((j+1)%2)*2.55)),.19,'steel')
    bar('spur',*SPUR,BRIDGE_W,'steel',1.4)
    box('elbow',SPUR[1],(16,14,2),'steel')
    for a in (80,100):
        bar('spur',SPUR[1],polar(a,410,BRIDGE_Z),BRIDGE_W,'steel',1.4)
    # Match the Morse timing even with RING absent
    bulb=mats['lamp'].copy()
    bulb.name='BLOCK_Morse'
    m=bulb.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
    for start,end in MORSE_FRAMES:
        for f,val in ((start,45.),(end,0.)):
            m.default_value=val
            m.keyframe_insert('default_value',frame=f)
    m.default_value=45.
    m.keyframe_insert('default_value',frame=361)
    for fc in bulb.node_tree.animation_data.action.fcurves:
        for key in fc.keyframe_points: key.interpolation='CONSTANT'
        fc.modifiers.new('CYCLES')
    mats['morse']=bulb
    for xyz in BEACONS:
        box('beacon',xyz,(.44,.44,.53),'morse')
        box('pole',(xyz[0],xyz[1],13),(.45,.45,10))
    c=group('PLANT')
    for a in RING_AZ:
        if a in (0,20,340):
            for k in range(5 if a==0 else 4):
                h=15+3*(k%3)
                box('tank',polar(a,441+39*(k//3),10+h/2,-32+32*(k%3)),(25,25,h),'white',a)
            continue
        for j,t in enumerate((-31,11,36)):
            h=9+((a+5*j)%13)
            if a in (226,260): h=5+j*1.7
            box('works',polar(a,451+j*4,10+h/2,t),(34-j*6,40+j*5,h),('steel','alloy','dark')[j],a)
        if a in (0,100,140,200):
            box('gantry',polar(a,489,25,-14),(4,4,30),'oxide',a)
            bar('boom',polar(a,489,37,-14),polar(a,469,49,22),1.3,'ochre')
        if a in (40,100): box('canteen',polar(a,429,15,-33),(21,1,1),'warm',a)
    c=group('PAD')
    for a,p,s in zip(PAD_AZ,PADS,PAD_SOCKS):
        box('flight',(p[0],p[1],29.5),(20,20,1),'green',a)
        bar('arm',polar(a,510,10),p,2)
        bar('sock',s,Vector(s)+Vector((-3.7,.8,-.55)),.65,'oxide')
        bar('mast',s,Vector(s)-Vector((0,0,16)),.15,'dark')
        for k in (-1.,1.): box('H',polar(a,PAD_R,PAD_Z+.07,k*1.2),(.75,4,.12),'white',a)
        box('H',polar(a,PAD_R,PAD_Z+.07),(3,.75,.12),'white',a)
    c=group('PORT')
    for i in (-1,1):
        box('hull',(i*65,0,-9),(70,130,30),'deck')
        box('hull',(0,i*44.5,-9),(60,41,30),'deck')
        box('foundation',(17.5*i,0,-6.3),(25,48,23.4),'dark')
        box('foundation',(0,i*14.25,-6.3),(10,19.5,23.4),'dark')
    box('ballast',(0,0,-21),(60,48,6),'dark')
    for p,q in zip(CRANES,BOOM_TIPS):
        bar('post',p,(p[0],p[1],30),5,'ochre')
        bar('boom',(p[0],p[1],29),q,2,'ochre')
        bar('hook',q,(q[0],q[1],15),.18,'dark')
    c=group('FLEET')
    box('supply',(-110,4,.1),(16.2,80,12.5),'oxide')
    box('house',(-110,28,12),(16,23,12),'white')
    box('glass',(-110,29,17),(16.6,12,2),'dark')
    box('tug',(-132,-53,-1),(TUG_SIZE[1],TUG_SIZE[0],9),'dark',TUG_AZ)
    box('bridge',(-132,-53,6),(9,12,6),'ochre',55)
    box('glass',(-132,-53,9),(9,12,1.5),'dark',55)
    box('mast',(-132,-53,12),(.75,.75,6),'white')
    for y in (-18,-7,2): box('load',(-110,y,7.6),(12,7,2.8),'steel')
    for j in range(11):
        box('wash',(-146-j*2,-62+j*j*.26,.06),(3.5,5.5,.09),'white')
    c=group('HALL')
    opening('deck',5.7,60,48,.6,'deck')
    opening('roof',33.7,60,48,.6,'steel')
    for i,loc in zip((-1,1),HALL_FLOODS):
        box('wall',(0,i*23.75,20),(60,.5,28),'alloy')
        box('west',(-29.75,i*17.75,20),(.5,12.5,28),'alloy')
        box('brass',(17.5*i,0,6.011),(25,.24,.02),'letter')
        for z in (11,19,27):
            box('catwalk',((20 if z<21 else 16)*i,12,z),(7,5,.65),'dark')
        box('rib',(i*10,22.9,20),(.8,1.2,28),'dark')
        flood(loc,HALL_AIM,5,2200)
        box('flood',(8*i,-8,21.15),(3,1,.22),'lamp')
    box('east',(29.75,0,20),(.5,48,28),'alloy')
    box('lintel',(-29.75,0,27.6),(.5,23,12.8),'alloy')
    box('fan',FAN,(.3,3.9,3.9),'alloy')
    for angle in (0,math.pi/3,2*math.pi/3):
        o=box('wing',(FAN[0]+.2,FAN[1],FAN[2]),(.1,.34,3.78),'dark')
        o.rotation_euler.x=angle
        o.keyframe_insert('rotation_euler',index=0,frame=0)
        o.rotation_euler.x+=math.tau*4
        o.keyframe_insert('rotation_euler',index=0,frame=216)
        for k in o.animation_data.action.fcurves[0].keyframe_points:k.interpolation='LINEAR'
    box('window',(0,23.45,28),(12,.05,1.35),'alloy')
    c=group('DESK')
    box('office',(11,-.2,8.5),DESK_SIZE,'steel')
    box('glass',GLASS,GLASS_SIZE,'warm')
    box('timetable',BOARD,BOARD_SIZE,'dark')
    plate('route',BOARD_ROW,(11,-2.79,10.23),.42)
    for z,w,h in [(8.,.59,1.3),(8.76,.32,.37),(8.94,.44,.1)]:
        o=box('person',(8.6,-2.65,z),(w,.06,h),'dark')
        o.keyframe_insert('location',frame=5)
        o.location.x=13.5
        o.keyframe_insert('location',frame=65)
        cue(o,'S2')
    c=group('LINE')
    collect(shared.ribbon(RIBBON,shared.SEA_ROT,'BLOCK_Line_',geo=False,length=RIBBON_LENGTH),c)
    box('reel',REEL,(4,2*REEL_RADIUS,2*REEL_RADIUS),'steel')
    c=group('CAR')
    root=collect(shared.car(CAR_START,shared.SEA_ROT,'BLOCK_07_',geo=False),c)
    animate_car(root)
    c=group('CRADLE')
    for p,(x,y,z) in zip(CRADLE_FEET,PINS):
        box('post',(p[0],p[1],11.55),(1.3,2,11.1),'steel')
        box('catch',(p[0],p[1],16.9),(1.75,2.3,1.33),'dark')
        o=box('shoe',(x*1.25,y,z-.3),(2.1,.46,.26),'ochre')
        knock=KNOCKS[x>0]
        o.keyframe_insert('location',frame=knock)
        o.location.x+=math.copysign(1.36,x)
        o.keyframe_insert('location',frame=knock+12)
        cue(o,'S3')
    o=box('ledge',LEDGE_OUT,LEDGE_SIZE,'ochre')
    o.keyframe_insert('location',frame=LEDGE_FRAMES[0])
    o.location=LEDGE_STOW
    o.keyframe_insert('location',frame=LEDGE_FRAMES[1])
    cue(o,'S2')
    box('proof mount',(-5.55,-3.09,15.62),(.94,.18,.56),'dark')
    p=collect(shared.proof_light(PROOF,shared.SEA_ROT,'BLOCK_Sig_',on_frame=PROOF_ON),c)
    cue(bpy.data.materials['BLOCK_Sig_Prismatic glass'].node_tree,'S3')
    c=group('TOWER')
    for i in (-1,1):
        for (z,x,w,d),(z1,x1,w1,d1) in zip(LEG_SECTIONS,LEG_SECTIONS[1:]):
            for j in (-1,1):
                bar('leg',(i*x,j*(d/2-w*.19),z),(i*x1,j*(d1/2-w1*.19),z1),w*.38,'alloy')
            bar('web',(i*x,-d*.3,z),(i*x1,d1*.3,z1),w*.28,'steel')
            box('tie',(i*x,0,z+1),(w,d,2),'dark')
        for end in (-1,1):
            box('split',(i*8.45,end*3.85,198.5),(5.95,2.75,3),'steel')
        box('split spine',(i*9.3,0,198.5),(2.42,8.,3),'steel')
        box('guide',(i*5.65,0,199),(1.3,4,2),'ochre')
        bar('shoe',(i*11.6,-5.,176),(i*11.6,-10.5,176),1.)
    vec=Vector((-3.1,.64,-.48))
    for j in range(5):
        start=Vector(CROWN_SOCK)+vec*(j/5.)
        bar('sock',start,start+vec*.20,.7-.095*j,'white' if j%2 else 'oxide')
    bar('mast',(9.3,-6.7,195),CROWN_SOCK,.1)
    bar('mast bracket',(9.3,-6.7,195),(9.3,-4.,195),.23)
    for loc in CROWN_FLOODS:
        spot=bpy.data.lights.new(c.name+'_inspection','SPOT')
        spot.energy=4600.
        spot.spot_size=math.radians(46)
        spot.spot_blend=.45
        spot.shadow_soft_size=.19
        spot.color=(1,.79,.58)
        o=bpy.data.objects.new(spot.name,spot)
        c.objects.link(o)
        o.location=loc
        o.rotation_euler=(Vector(CROWN_AIM)-o.location).to_track_quat('-Z','Y').to_euler()
    c=group('GALLERY')
    box('floor',(0,GALLERY_Y,GALLERY_Z-.27),(*GALLERY_SIZE,.54),'dark')
    bar('hand',RAIL_END,RAIL_BEND,.063,'ochre')
    bar('repair',Vector(RAIL_END).lerp(Vector(RAIL_BEND),.18),Vector(RAIL_END).lerp(Vector(RAIL_BEND),.33),.075,'white')
    bar('post',RAIL_END,(RAIL_END[0],RAIL_END[1],GALLERY_Z),.06,'ochre')
    bar('run',RAIL_BEND,(-12,-10.6,RAIL_Z),.063,'ochre')
    c=group('LIFE')
    box('tag',(TAG[0],TAG[1],TAG[2]-.06),(.08,.02,.12),'oxide')
    for j in range(5):
        v=Vector(TERN_LOW)+Vector((-3.+j*2.,-.5*j,1.2*(j%2)))
        o=bar('tern',v,v+Vector((.5,-.64,.24)),.105,'dark')
        o.location-=Vector((6,-8,1))
        o.keyframe_insert('location',frame=1)
        o.location+=Vector((10,-23,1.65))
        o.keyframe_insert('location',frame=88)
        for fc in o.animation_data.action.fcurves:
            for k in fc.keyframe_points:k.interpolation='LINEAR'

def build_base():
    sc=bpy.context.scene
    r=sc.render
    r.engine='CYCLES'
    r.resolution_x,r.resolution_y=RESOLUTION
    r.resolution_percentage=100
    r.fps=FPS
    r.fps_base=1.
    r.compositor_device='CPU'
    r.use_motion_blur=True
    r.motion_blur_shutter=.5
    import cuda_setup
    cuda_setup.enable_cuda(sc)
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=7
    sc.cycles.diffuse_bounces=3
    sc.cycles.glossy_bounces=3
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.unit_settings.system='METRIC'
    sc.frame_start=1
    sc.frame_end=216
    _cameras(sc)
    import sky
    sky.dusk(sc,SUN_APPARENT,SUN_AZ,altitude_m=200,level=.42,turbidity=2.2)
    _proxy(sc)
    sc.frame_set(1)
