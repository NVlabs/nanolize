"""The First Weighing • common survey in metres. X right, Y up the quay, Z up.
XY rectangles are (xmin,xmax,ymin,ymax). XYZ tuples are world coordinates.
Use these constants in region modules. Everything beginning with _ is disposable blockout.
"""
import bpy
import math
from mathutils import Vector

FLOOR_Z = 0.0
SEA_Z = -1.08
QUAY_RECT = (-9.0,3.25,-10.,22.)
EDGE_X, END_Y = QUAY_RECT[1], QUAY_RECT[3]
DRAIN = (1.02,-1.48,0.)       # grate centre, .50 x .64
CHANNEL_X = 1.04              # flush slot north of grate, 18cm wide
PUDDLE = (.662,-2.495,.004)    # flat patch inside irregular puddle, for LIFE
PUDDLE_RADII = (.645,.624)
# QUAY builds the sea wall, GEAR everything standing on the coping
GEAR_EDGE = (2.06,3.25,-6.1,21.9)
GEAR_CART = (-1.70,-.14,-4.42,-1.44)
BOLLARDS = tuple((2.91,y,0.) for y in (-4.3,-.2,4.6,9.9,14.5,19.8))
# FLEET endpoints on GEAR bollards. Small lines can cross the edge here.
MOORINGS = tuple((x,y,.26) for x,y,z in BOLLARDS)
# Roof underside along outer eaves, tie beam bottoms, ridge flashing
ROOF_RECT = (-6.94,2.22,-7.48,19.75)
EAVE_Z, TIE_Z, RIDGE_Z, RIDGE_X = 3.25,3.14,4.83,-2.36
POST_X = (-6.56,1.88)
POST_Y = (-7.28,-.7,3.3,7.3,11.3,15.3,19.3)
POSTS = tuple((x,y,0.) for x in POST_X for y in POST_Y)  # max base .30 x .30
BANK_RECT = (-8.98,-1.74,-6.2,21.88) # reserve posts + roof
BANK_WALL_X = -5.72
BANK_CANOPY = (-2.18,-1.83,-1.16,5.52) # BANK's rippling valance, z 2.32..3.10
ROW_RECT = (-1.70,1.68,2.35,19.85) # leave x=.84..1.68 as aisle
ROW_CENTRES = ((-.49,3.73),(-.52,6.15),(-.42,9.7),(-.54,13.0),(-.46,16.68))
# BENCH table and separate dresser behind stall
TABLE = (-1.36,1.22,-.48,.53)
TOP_Z, APRON_Z = .83,.755 # continuous deck, front apron bottom
BACK_RECT = (-1.65,1.33,1.22,2.14)
HOOK_RAIL = (-.09,1.82,1.96) # BENCH pegs, ~2.55 long along X
# Exclusive partition of TOP_Z, front to back. No backsplash or upstands by BENCH.
SPLIT_Y = .105
SHELL_RECT = (-1.36,-.46,-.48,SPLIT_Y) # GOODS
CATCH_RECT = (-.46,.26,-.48,SPLIT_Y)  # CATCH includes own box
FLAT_RECT = (.26,.72,-.48,SPLIT_Y)    # GOODS
KNIFE_RECT = (.72,1.22,-.48,SPLIT_Y)  # TOOLS
TOOLS_RECT = (-1.36,1.22,SPLIT_Y,.53)
TAP_RECT = (1.22,1.70,-.54,.53)        # TOOLS from ground, clear of post
BOARD = (-.912,.30,1.415) # chalk face centre, .71w .91h, face -Y
DIAL = (.855,.15,1.16)    # dial centre, radius .198, face -Y
SCALE_PAN_Z = 1.495
MUG_RIM = (.268,.219,1.046) # tea, radius .051, no steam geometry by TOOLS
TAP_NOSE = (1.442,-.308,1.18)
PAIL_WATER = (1.442,-.308,.244) # flat liquid by TOOLS, r=.145
STOOL = (-.75,-.215,0.)  # BENCH
ICE_Z = .949              # CATCH general bed, vary
EYE = (-.165,-.368,1.001) # S3 near eye
ICE_LIP = (-.018,-.472,.965) # edge of raised ice chip, drop into dark slot
# Runoff under GOODS and CATCH exits on BENCH apron. LIFE owns falls from here.
WEEPS = ((-1.126,-.51,.782),(-.402,-.51,.782),(.574,-.51,.782))
# Roof hooks from RIG crossbars running along Y at TIE_Z, suspended from HALL ties
LAMP_X = (-3.76,-.10,.94)
BULBS = ((-.10,-.25,2.24),(-.10,4.17,2.41),(-.10,8.24,2.31),(-.10,13.4,2.46),
         (-.10,17.77,2.34),(-3.76,-1.86,2.46),(-3.76,6.20,2.43),(-3.76,14.32,2.5),
         (1.39,-2.96,2.47),(.94,10.36,2.57))
TUBES = ((-3.76,2.12,2.83),(.94,1.82,2.93),(-.10,10.91,2.90),(-3.76,17.97,2.85))
FLAKY = TUBES[1]
LOT_SIGNS = ((-1.28,-.70,2.53),(-1.12,7.30,2.43),(-.94,15.30,2.48))
GUTTER_X, GUTTER_Z = 2.27,3.14
GUTTER_LEAKS = ((2.27,-2.18,3.14),(2.27,2.12,3.14),(2.27,6.05,3.14))
# Other animated sockets in clear space. Breeze blows inland, peaks 43 and 97.
WIND = (-1.,.28,0.)
GUSTS = (43,97)
# Sound cues in local frames, 1-based. Extra quieter events can fall in between.
TUBE_DIPS = (31,35,88)               # RIG, power minima of FLAKY
TAP_HITS = (13,27,48,54,76,94,113) # LIFE, distinct impacts on PAIL_WATER
ICE_HITS = (39,91)                  # CATCH, larger beads hit bottom of ice slot
GULL_PATH = ((32.,31.,10.2),(8.4,34.8,9.1)) # LIFE, offset companions by 1..3m, stay above z=8.2
# Basin, opposite shore, ships. BOATS tuples = (centre x,y, overall length, beam, heading
# in degrees CCW from +X to bow). FLEET rocks about SEA_Z. SEA read these for wakes.
BASIN_RECT = (-18.,54.,-15.,48.) # omit quay inland. North wall y=48, east wall x=54
BOATS = ((9.30,9.75,10.48,3.46,154),(5.74,19.45,8.8,3.04,-83),
         (5.22,-3.01,5.21,1.86,95),(14.62,24.8,13.32,4.2,-116),
         (7.26,30.37,11.,3.68,63),(22.,17.,7.1,2.86,138),(27.,36.,12.4,3.86,-170))
TOWN_Y, TOWN_X = BASIN_RECT[3], BASIN_RECT[1]
# Outer quay has three staggered planes. Records = (kind, centre X,Y, width X,
# depth Y, ground Z, eaves Z). TOWN may adjust by ~10% to vary the roofline.
TOWN_BLOCKS = (
    tuple(('loft',-43+8.8*i,55.7+(i%3)*.44,8.1-(i%4)*.52,7.6,.7,
           (5.8,5.1,6.3,4.8,7.3,4.6,5.5,4.9,6.2,4.5,5.7,4.1)[i]) for i in range(12))
    + tuple(('house',-44+5.9*i,65.5+(i%2)*.54,5.65,7,1.6,
             (8.8,6.4,8.2,7.1,9.5,5.6,6.2)[i%7]) for i in range(18))
    + tuple(('house',-36+6.4*i,75.8+(i%3)*.65,6.15,7,4.1,
             (9.3,10.1,8.6,11.4,9.8)[i%5]) for i in range(14))
    + tuple(('store',63.,-9+16*i,10,14,.7,6+i*.75) for i in range(4))
)
TOWN_CRANES = ((-2.,49.9,.7),(42.,50.,.7))
TOWN_STACK = (31.6,60.8,.7)
TOWN_ROAD_Y = 50.82

FLOAT_LINE = ((5.62,2.57),(7.15,3.25)) # SEA floats, sag towards -Y
# (lens mm, first position, last position, first aim, last aim). Sensor width 36.
CAM_PATHS = {
    'S1':(24,(2.58,-6.87,1.76),(2.17,-5.95,1.69),(1.57,1.40,1.33),(1.49,1.40,1.36)),
    'S2':(30,(1.022,-3.366,1.982),(.486,-3.126,1.882),(.088,.018,.898),(.072,-.034,.890)),
    'S3':(52,(-.232,-.937,1.336),(-.212,-.931,1.335),(-.114,-.354,.951),(-.110,-.353,.951))
}

def setup_shot(shot_id):
    s=bpy.context.scene
    s.camera=bpy.data.objects['CAM_'+shot_id]
    s.frame_start,s.frame_end=1,120
    s.frame_set(1)

def _cameras(s):
    for sid,(f,a,b,ta,tb) in CAM_PATHS.items():
        c=bpy.data.cameras.new('CAM_'+sid)
        c.lens=f
        c.sensor_width=36.
        c.sensor_fit='HORIZONTAL'
        c.clip_start=.008
        c.clip_end=450
        ob=bpy.data.objects.new(c.name,c)
        s.collection.objects.link(ob)
        for frame,p,t in ((1,a,ta),(120,b,tb)):
            ob.location=p
            d=Vector(t)-Vector(p)
            ob.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
            ob.keyframe_insert('location',frame=frame)
            ob.keyframe_insert('rotation_euler',frame=frame)
            c.dof.focus_distance=((Vector(EYE)-Vector(p)).length if sid=='S3' else d.length)
            c.dof.keyframe_insert('focus_distance',frame=frame)
        for data in (ob,c):
            for fc in data.animation_data.action.fcurves:
                for pt in fc.keyframe_points:
                    pt.interpolation='LINEAR'

def build_base():
    s=bpy.context.scene
    s.render.engine='CYCLES'
    s.cycles.device='GPU'
    s.cycles.samples=128
    s.cycles.use_denoising=True
    s.render.resolution_x,s.render.resolution_y=3840,2160
    s.render.resolution_percentage=100
    s.render.fps=24
    s.render.fps_base=1.
    s.render.compositor_device='CPU'
    s.view_settings.view_transform='AgX'
    s.unit_settings.system='METRIC'
    s.world=bpy.data.worlds.new('BASE_Overcast')
    s.world.use_nodes=True
    bg=s.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.42,.57,.82,1)
    bg.inputs[1].default_value=.55
    _cameras(s)
    _masses()
    setup_shot('S1')

def _masses():
    import bmesh
    from math import radians as rad
    from random import Random
    rng=Random(476)
    scene=bpy.context.scene
    mats={}
    meshes={}
    def group(k):
        nonlocal col
        col=bpy.data.collections.new('PROXY_'+k)
        scene.collection.children.link(col)
    col=None
    def mat(rgb):
        # Keep placeholder practicals searchable by the same prefix as final ones.
        key=(col.name,rgb)
        if key in mats: return mats[key]
        tag=col.name[6:]+'_EMIT_' if len(rgb)>3 and rgb[3]>1 else col.name+'_'
        m=bpy.data.materials.new(tag+'BLOCK_'+str(len(mats)))
        m.use_nodes=True
        bs=m.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=(*rgb[:3],1)
        if len(rgb)>3:
            if rgb[3]>1:
                bs.inputs['Emission Color'].default_value=(*rgb[:3],1)
                bs.inputs['Emission Strength'].default_value=rgb[3]
            else: bs.inputs['Roughness'].default_value=rgb[3]
        mats[key]=m
        return m
    def shape(p,d,c,ang=0,kind='box',tilt=0):
        key=col.name,kind,c
        if key not in meshes:
            bm=bmesh.new()
            if kind=='box': bmesh.ops.create_cube(bm,size=1)
            if kind=='ball': bmesh.ops.create_icosphere(bm,subdivisions=3,radius=.5)
            if kind=='chip': bmesh.ops.create_icosphere(bm,subdivisions=1,radius=.5)
            if kind=='can': bmesh.ops.create_cone(bm,cap_ends=True,segments=32,radius1=.5,radius2=.5,depth=1)
            me=bpy.data.meshes.new('BLOCK_'+kind)
            bm.to_mesh(me)
            bm.free()
            me.materials.append(mat(c))
            meshes[key]=me
        ob=bpy.data.objects.new(col.name+'_'+kind,meshes[key])
        col.objects.link(ob)
        ob.location=p
        ob.scale=d
        ob.rotation_euler=(0,rad(tilt),rad(ang))
        return ob
    def slab(rect,z0,z1,c):
        l,r,f,b=rect
        return shape(((l+r)/2,(f+b)/2,(z0+z1)/2),(r-l,b-f,z1-z0),c)
    def lamp(p,w,c,label='bulb',area=False):
        ld=bpy.data.lights.new(col.name[6:]+'_LAMP_BLOCK_'+label,'AREA' if area else 'POINT')
        ld.energy=w
        ld.color=c
        if area:
            ld.shape='RECTANGLE'
            ld.size,ld.size_y=1.2,.093
        else:
            ld.shadow_soft_size=.14
        ob=bpy.data.objects.new(ld.name,ld)
        col.objects.link(ob)
        ob.location=p
    iron=(.065,.081,.077)
    slate=(.16,.18,.19)
    pine=(.32,.20,.115)
    red=(.41,.082,.043)
    yellow=(.76,.41,.083)
    bone=(.68,.63,.52)
    silver=(.51,.61,.63,.19)
    ink=(.033,.054,.069)
    frost=(.72,.82,.85,.28)
    glass=(.14,.25,.29,.15)
    hot=(1.,.56,.24,9.)
    group('QUAY')
    slab(QUAY_RECT,-2.8,0,(.16,.163,.15,.23))
    shape(DRAIN,(.5,.64,.004),iron)
    for i in range(9):
        shape((1.02,-1.75+i*.066,.004),(.49,.024,.01),slate)
    shape((CHANNEL_X,10.,0),(.18,21.96,.003),iron)
    shape(PUDDLE,(1.52,1.51,.003),(.06,.081,.093,.058),-18,'can')
    group('GEAR')
    for x,y,z in BOLLARDS:
        shape((x,y,.16),(.32,.31,.32),iron,0,'can')
    for x,y,n in [(-.67,-3.14,2),(-1.3,-2.32,3),(-1.,-3.86,1),(2.55,-3.42,2),(2.48,1.36,1),(2.64,6.,2),(2.71,12.,2)]:
        for j in range(n):
            shape((x,y,.168+j*.34),(.72,.52,.334),rng.choice([pine,pine,slate,red]),rng.uniform(-18,18))
    group('HALL')
    for x,y,z in POSTS:
        shape((x,y,1.64),(.142,.142,3.28),iron)
        shape((x,y,.19),(.272,.272,.38),slate)
    for y in POST_Y:
        shape((RIDGE_X,y,3.24),(8.6,.12,.20),iron)
        for side in (-1,1):
            shape((RIDGE_X+side*3.82,y,2.89),(1.16,.115,.118),iron,tilt=side*38)
    for side in (-1,1):
        shape((RIDGE_X+side*2.286,6.135,4.04),(4.82,27.23,.068),slate,tilt=side*19.02)
        shape((RIDGE_X+side*4.24,6.135,3.31),(.19,27.23,.25),iron)
    shape((GUTTER_X,6.135,GUTTER_Z+.05),(.148,27.23,.10),iron)
    group('BANK')
    slab((-8.98,BANK_WALL_X,-6.2,21.88),0,3.03,slate)
    for i in range(9):
        y=-4.25+2.94*i
        shape((-5.65,y,1.66),(.18,2.24,1.73),glass if i%3 else pine)
        shape((-2.61,y,.472),(1.48,2.33,.944),pine,-3+i%8)
        shape((-2.6,y,.99),(1.42,2.26,.131),frost)
        for j in range(3):
            shape((-3.03,y-.73+j*.72,1.24),(.62,.61,rng.uniform(.34,.75)),rng.choice([pine,iron,bone]))
    for y in (-1.31,4.57):
        shape((-5.51,y,2.263),(.22,.36,.23),hot)
        lamp((-5.26,y,2.17),32,(1.,.662,.39),'hatch')
    slab(BANK_CANOPY,2.32,3.10,red)
    group('ROW')
    for i,(x,y) in enumerate(ROW_CENTRES):
        shape((x,y,.44),(2.23,1.12,.88),pine,5-i*3)
        shape((x,y,.945),(2.18,1.05,.137),frost,5-i*3)
        for j in range(5):
            shape((x+rng.uniform(-.87,.83),y+rng.uniform(.28,.76),1.22),(.52,.48,rng.uniform(.43,1.05)),rng.choice([slate,red,pine,bone]))
    group('BENCH')
    slab(TABLE,APRON_Z,TOP_Z,pine)
    for x in (-1.16,.882):
        for y in (-.365,.385):
            shape((x,y,.384),(.088,.08,.768),pine)
    shape((-.07,0,.201),(2.32,.098,.122),pine)
    for x in (-.17,.45):
        shape((x,-.045,.178),(.55,.62,.356),slate if x<0 else pine,-6)
    shape((STOOL[0],STOOL[1],.20),(.355,.357,.4),(.035,.084,.51),11)
    slab(BACK_RECT,0,.78,pine)
    shape(HOOK_RAIL,(2.55,.072,.072),iron)
    for x in (-1.31,1.13):
        shape((x,1.82,1.),(.072,.071,2.),iron)
    shape((-.22,1.735,1.35),(.58,.087,1.185),(.19,.26,.20),-7)
    for p in WEEPS: shape((p[0],p[1]+.014,p[2]),(.052,.036,.026),iron)
    group('GOODS')
    for rect,c in ((SHELL_RECT,(.345,.112,.062)),(FLAT_RECT,silver)):
        l,r,f,b=rect
        slab(rect,TOP_Z,.909,pine)
        slab((l+.02,r-.02,f+.02,b-.02),.909,.953,frost)
        for i in range(39 if l<0 else 8):
            shape((rng.uniform(l+.096,r-.096),rng.uniform(f+.091,b-.091),rng.uniform(.96,1.009)),(.158,.085,.069),rng.choice([c,c,ink]),rng.uniform(-70,70),'ball')
    group('TOOLS')
    shape(BOARD,(.71,.052,.91),ink,10)
    shape((-.91,.31,1.01),(.062,.072,.36),pine)
    for i in range(4):
        shape((-.91,.27,1.7-i*.16),(.51,.01,.024),bone,10)
    shape((.855,.31,1.059),(.464,.349,.458),bone)
    shape(DIAL,(.409,.409,.058),iron,kind='can').rotation_euler.x=math.pi/2
    shape((.855,.118,1.16),(.377,.377,.012),bone,kind='can').rotation_euler.x=math.pi/2
    shape((.816,.11,1.237),(.013,.015,.20),red,tilt=-28)
    shape((.855,.30,1.39),(.075,.073,.22),iron)
    shape((.855,.30,SCALE_PAN_Z),(.576,.398,.093),silver,kind='ball')
    slab(KNIFE_RECT,.83,.879,pine)
    for i in range(2):
        shape((.974,-.339+.188*i,.891),(.39,.062,.02),silver,-7+i*15)
    shape((.268,.259,.874),(.292,.265,.088),pine,4)
    shape((.268,.219,.980),(.103,.103,.132),bone,kind='can')
    shape((1.442,.14,.61),(.052,.052,1.22),iron,kind='can')
    shape((1.442,-.083,1.201),(.048,.495,.048),silver)
    shape((1.442,-.308,.119),(.344,.344,.238),(.68,.043,.024),kind='can')
    shape((1.442,-.308,.241),(.312,.312,.006),glass,kind='can')
    for i in range(24):
        a=math.tau*i/24
        shape((1.442+.166*math.cos(a),-.308+.166*math.sin(a),.274),(.012,.045,.078),(.68,.043,.024),i*15)
    group('LIFE')
    shape((1.442,-.308,.72),(.006,.006,.94),silver)
    for x,y,z in WEEPS: shape((x,y,z/2),(.004,.004,z),glass)
    for x,y,z in GUTTER_LEAKS: shape((x,y,z/2),(.004,.004,z),silver)
    group('CATCH')
    slab(CATCH_RECT,TOP_Z,.886,pine)
    slab((-.448,.248,-.453,.094),.886,.932,frost)
    for i in range(175):
        x,y=rng.uniform(-.432,.232),rng.uniform(-.45,.076)
        shape((x,y,rng.uniform(.923,.946)),(.041,.032,.035),rng.choice([frost,silver,bone]),rng.random()*180,'chip',rng.random()*60)
    for x,y,ang in ((-.029,-.319,20),(-.185,-.212,167),(-.015,-.123,-7),(-.142,-.014,173)):
        a=rad(ang)
        shape((x,y,.968),(.405,.105,.091),silver,ang,'ball')
        shape((x-.01,y+.009,.987),(.355,.089,.065),(.042,.117,.15,.21),ang,'ball')
        shape((x+.219*math.cos(a),y+.219*math.sin(a),.958),(.088,.118,.017),slate,ang,'chip')
        e=EYE if ang==20 else (x-.144*math.cos(a),y-.144*math.sin(a),1.001)
        shape(e,(.025,.025,.012),yellow,kind='ball')
        shape((e[0],e[1],e[2]+.003),(.016,.016,.015),ink,kind='ball')
    shape((ICE_LIP[0],ICE_LIP[1]+.021,ICE_LIP[2]-.004),(.059,.056,.040),silver,kind='chip')
    shape((-.018,-.472,.928),(.009,.009,.054),glass,kind='ball')
    for i in range(6):
        shape((-.112+i*.023,-.437+.012*math.cos(i),.956),(.047,.016,.015),(.131,.157,.028),24*math.sin(i),'ball')
    group('RIG')
    for x in LAMP_X:
        shape((x,6.01,3.116),(.056,26.58,.048),iron)
    shape((1.165,-2.96,3.116),(.45,.07,.048),iron)
    for x,y,z in BULBS:
        shape((x,y,(z+TIE_Z)/2),(.016,.016,TIE_Z-z),iron)
        shape((x,y,z+.106),(.357,.357,.067),iron,kind='can')
        ball=shape((x,y,z),(.096,.096,.154),hot,kind='ball')
        ball.visible_shadow=False
        if (x,y,z) in BULBS[:3]+BULBS[5:6]+BULBS[8:9]:
            lamp((x,y,z-.04),78,(1.,.618,.326))
    for x,y,z in TUBES:
        shape((x,y,z),(1.30,.161,.115),iron)
        shape((x,y,z-.07),(1.22,.101,.05),(.69,1.,.89,5.))
        if (x,y,z) in TUBES[:3]:
            lamp((x,y,z-.101),55,(.76,1.,.916),'tube',True)
    for x,y,z in LOT_SIGNS:
        shape((x,y,z),(.664,.041,.428),red,8)
        for sign in (-1,1):
            shape((x+sign*.246,y+sign*.034,(z+TIE_Z)/2),(.01,.01,TIE_Z-z),iron)
    group('SEA')
    for area in ((EDGE_X,TOWN_X,-15,END_Y),(-18,TOWN_X,END_Y,TOWN_Y)):
        slab(area,SEA_Z-.22,SEA_Z,(.056,.091,.118,.142))
    for i in range(9):
        f=i/8
        x,y=Vector(FLOAT_LINE[0]).lerp(Vector(FLOAT_LINE[1]),f)
        shape((x,y-.33*math.sin(f*math.pi),SEA_Z),(.152,.128,.146),yellow if i%3 else red,kind='chip')
    group('FLEET')
    for i,(x,y,l,w,a) in enumerate(BOATS):
        def deck(u,v,z,d,c,kind='box'):
            t=rad(a)
            return shape((x+u*math.cos(t)-v*math.sin(t),y+u*math.sin(t)+v*math.cos(t),SEA_Z+z),d,c,a,kind)
        deck(0,0,.172,(l,w,2.63 if i!=2 else 1.11),ink if i%2==0 else red,'ball')
        deck(0,0,1.11 if i!=2 else .5,(l*.87,w*.88,.145),pine)
        if i==2: continue
        deck(-l*.095,0,1.871,(l*.26,w*.74,1.53),yellow if not i else bone)
        deck(-l*.095,0,2.57,(l*.268,w*.754,.633),glass)
        deck(-l*.095,0,2.945,(l*.29,w*.823,.16),bone)
        deck(l*.2,0,3.88,(.111,.111,5.51),iron)
        deck(l*.2,0,5.54,(.12,w*.88,.11),iron)
        deck(l*.2,0,4.48,(.14,.14,.22),hot)
        cabin=deck(-l*.08,w*.39,2.52,(.55,.081,.39),hot)
        if not i:
            lamp(cabin.location+Vector((0,-.19,0)),38,(1.,.56,.28),'cabin')
            lamp((x-2,y-.25,SEA_Z+2.51),24,(1.,.73,.46),'rail')
    group('TOWN')
    slab((-76,100,48,120),-3,.7,slate)
    slab((54,100,-25,48),-3,.7,slate)
    slab((-58,53,61,89),.7,1.6,slate)
    slab((-58,53,71,87),1.6,4.1,slate)
    for kind,x,y,w,d,g,h in TOWN_BLOCKS:
        shape((x,y,(h+g)/2),(w,d,h-g),rng.choice([pine,slate,red,iron]))
        shape((x,y,h+.579),(w+.19,d+.28,1.31),iron)
        for j in range(3):
            shape((x+(j-1)*w*.282,y-d*.5,h-1.41),(.94,.13,1.55),hot if rng.random()<.115 else glass)
    for x,y,z in TOWN_CRANES:
        shape((x,y,z+4.75),(.54,.62,9.50),iron)
        shape((x-1.5,y,z+8.6),(8,.26,.24),iron,tilt=24)
    x,y,z=TOWN_STACK
    shape((x,y,z+6.2),(1.24,1.24,12.4),red,kind='can')
