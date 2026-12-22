"""After the Rain • survey in metres. All bounds are min, max, world space.
Import constants freely. Construction only happens in build_base().
"""
import math
import bpy
from mathutils import Vector

# Street runs along X, +Y goes up the lane. Elevations absolute.
ROAD_Z=0.0
CURB_Y=-4.15
WALK_Z=.12
FRONT_Y=0.
ROAD_X=(-26.,26.)
ROAD_Y=(-22.,0.)
LANE_X=(2.4,5.8)
LANE_END=22.
FLOORS=(.18,3.55,6.65,9.60)  # nominal, incl shop threshold
HOUSE_X=(-3.,2.4)
HOUSE_DEPTH=9.
HOUSE_TOP=9.60
# x left, x right, parapet height, rear Y
WEST_ROW=((-24,-18.3,9.3,11),(-18.3,-13,6.7,9),(-13,-8.1,9.95,12),(-8.1,-3,6.90,10))
EAST_ROW=((5.8,10.4,7.12,10),(10.4,16,9.75,11),(16,20,6.65,10),(20,24,9.05,10))
LANE_ROW=((9,13,6.8),(13,18,9.5),(18,22,6.5)) # y0, y1, top. east starts at 10
# The eastern wing starts 1 m deeper and stands 1 m higher.
LANE_EAST_START=10.
LANE_EAST_RISE=1.
LANE_WALLS=(-3.,10.4) # outer X limits of rear wings
STOP_BOX=((-3.,22.,0.),(11.,29.,10.7))
WEST_APRON=((-10.5,-4.13,WALK_Z),(-2.48,-.93,3.))
EAST_APRON=((5.84,-4.13,WALK_Z),(12.,-.93,3.))
POLES=((-5.9,-3.82,8.6),(6.33,-3.74,9.8)) # x, y, top Z
VINE_ROOT=(2.31,-.53,WALK_Z)
VINE_Z=3.36
VINE_BOX=((.35,-3.85,3.32),(2.85,-.94,4.57))
WIRE_Y=-3.8
WIRE_MIN_Z=4.85
POLE_CLEAR=.28
LANE_TRIM=.42
BAY_Y=-.90 # street-side facade limit for WEST and EAST
HOUSE_Y=-.25 # below z=3.30
HOUSE_UP_Y=-.87 # above
MOUTH_X=(3.68,5.8) # keep clear through lane entrance
LINE_ENDS=((2.4,1.28,5.74),(5.8,1.85,6.06))
VINE_BEND=(2.31,-1.05,3.21)
RING_CLEAR=.23
PUDDLES=((.3,-6.58,3.32,1.22),(4.38,-4.82,1.52,.59),(-4.2,-4.64,1.63,.38),(1.87,-8.91,2.08,.85)) # x,y,rx,ry
WATER_Z=.004
RING_SITES=((.53,-6.45),(-.96,-6.84),(3.98,-4.73),(1.38,-8.84))
SWEEP_PATH=((-13.,-10.,.78),(13.,-10.,.78)) # offscreen, light only
# FRAME canopy top slopes linearly front to back. Coordinates of edges and rope.
ROOF_X=(-2.40,2.22)
ROOF_Y=(-3.65,-.28)
ROOF_Z=(2.55,3.12)
HEM_Z=2.28
POST_X=(-2.22,2.04)
POST_Y=(-3.36,-.43)
POST_R=.045
RELIEF=.035 # from counter front, toward -Y
COUNTER=((-2.04,-2.54,WALK_Z),(1.84,-1.66,1.02))
TOP_Z=COUNTER[1][2]
COUNTER_Y=(COUNTER[0][1],COUNTER[1][1])
COUNTER_X=(COUNTER[0][0],COUNTER[1][0])
FIRE_X=(-2.04,-.28)
GOODS_X=(-.28,1.84)
POT=(-.92,-2.085,1.425)  # centre at lip
POT_R=.262
FIRE_TOP=1.80
RACK_X=(-1.94,1.80)
RACK_Y=(-.79,-.34)
SHELF_Z=(.43,.85,1.29,1.72,2.13) # top surfaces
PLANK=.035
CASE_BOX=((.88,-2.27,TOP_Z),(1.73,-1.71,1.66))
GOODS_TOP=1.74
BAR_Z=2.26
TOOLS_BOX=((-1.96,-1.39,1.68),(-.65,-1.07,BAR_Z))
FAN_R=.215
FAN_CENTER=(.89,-1.13,2.05) # GOODS clips a desk fan to its own bracket off shelf
HOOK_A=(-1.96,-1.23,2.26)
HOOK_B=(-.65,-1.23,2.26)
TUBE_LEN=1.10
BULB=(.54,-2.03,2.035) # centre, neutral incandescent
TUBE=(-.85,-.96,2.54) # X axis, 1.1 long
LANTERN_HOOK=(-1.78,-3.37,2.45)
LANTERN=(-1.78,-3.37,1.93)
LANTERN_R=.203
LANTERN_H=.55
LANTERN_CLEAR=((-2.13,-3.73,1.24),(-1.43,-3.01,2.45))
STEAM_BOX=((-1.29,-2.47,POT[2]),(-.36,-1.53,2.51)) # open air only, no equipment over boiler
DRIP_FLOOR=1.64 # secondary drops thin out just above customer props
DRIP_X=(-1.26,-.83,-.05,.72,1.79) # secondary below hem, not hero

SEAT_FRONT=((-2.40,-4.10,WALK_Z),(1.94,-2.60,1.6))
SEAT_SIDE=((2.46,-3.97,ROAD_Z),(3.68,-.7,1.56))
STOOL_WIDTH=.30
STOOL_DEG=9.
BASIN_FOOT_R=.115
STOOL=(1.30,-3.63,.560) # centre of 30 cm square seat at top
BASIN_R=.183
S3_WALK_PATCH=((.48,-3.53,WALK_Z),(1.60,-2.54,WALK_Z)) # ROAD visible around basin
BLOSSOM=(1.24,-3.626,.656)
RIM_Z=.680
POOL_Z=.655
LEAK=(1.343,-3.651,2.535) # fixed notch, hem turns back .08 here
HEM_GAP=(1.27,1.42)
HIT=(LEAK[0],LEAK[1],POOL_Z)
BASIN_BOX=((1.06,-3.87,.56),(1.54,-3.39,2.535))
IMPACTS=(10,34,47,79,106) # frames splash breaks surface
# (lens, camera start, camera end, aim start, aim end)
CAMERA_PATHS={
    'S1':(29,(5.18,-15.72,1.83),(3.73,-15.12,1.91),(.94,-1.16,2.40),(1.12,-1.18,2.35)),
    'S2':(32,(3.40,-7.11,1.72),(2.36,-6.92,1.79),(-.09,-1.94,1.30),(-.16,-1.93,1.295)),
    'S3':(54,(1.437,-4.063,1.08),(1.462,-4.049,1.075),(1.303,-3.635,.662),(1.308,-3.636,.661))
}
CAMERA_ZONES={
    'S1':((2.95,-16.8,1.05),(5.95,-13.8,2.55)),
    'S2':((1.15,-8.15,1.14),(3.85,-5.85,2.14)),
    'S3':((.89,-4.71,.76),(1.89,-3.71,1.76))
}

def setup_shot(shot_id):
    scene=bpy.context.scene
    scene.camera=bpy.data.objects['CAM_'+shot_id]
    scene.frame_start,scene.frame_end=1,120

def _cameras(scene):
    for sid,(f,a,b,u,v) in CAMERA_PATHS.items():
        data=bpy.data.cameras.new('CAM_'+sid)
        data.lens=f
        data.sensor_width=36
        data.sensor_fit='HORIZONTAL'
        data.clip_start=.008 if sid=='S3' else .05
        data.clip_end=200
        data.dof.focus_distance=(Vector(a)-Vector(u)).length
        data.dof.aperture_fstop={'S1':8,'S2':6.3,'S3':11}[sid]
        cam=bpy.data.objects.new(data.name,data)
        scene.collection.objects.link(cam)
        for frame,loc,aim in [(1,a,u),(120,b,v)]:
            cam.location=loc
            cam.rotation_euler=(Vector(aim)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
            cam.keyframe_insert(data_path='location',frame=frame)
            cam.keyframe_insert(data_path='rotation_euler',frame=frame)
        for fc in cam.animation_data.action.fcurves:
            for key in fc.keyframe_points:
                key.interpolation='LINEAR'
    setup_shot('S1')
    scene.frame_set(1)

def _proxy(scene):
    colors={
        'road':(.075,.08,.084),'wet':(.053,.062,.073),'pave':(.22,.205,.184),
        'plaster':(.385,.32,.232),'jade':(.136,.246,.221),'clay':(.33,.147,.096),
        'grey':(.213,.234,.26),'iron':(.065,.069,.065),'wood':(.175,.075,.038),
        'cloth':(.51,.265,.117),'red':(.59,.038,.016),'blue':(.018,.088,.53),
        'leaf':(.075,.167,.046),'tin':(.31,.315,.29),'cream':(.77,.69,.50),
        'pink':(.78,.032,.197),'water':(.185,.298,.244),'rim':(.48,.016,.009),
        'bulb':(1,.44,.17),'tube':(.74,.95,.90),'warm':(1,.42,.126),'cool':(.59,.88,.87),'lantern':(1,.093,.012)}
    mats={}
    def region(k):
        nonlocal col
        col=bpy.data.collections.new('PROXY_'+k)
        scene.collection.children.link(col)
    col=None
    def material(c):
        # Emissive placeholders are local to a package just like the actual practicals.
        if c in ('warm','cool','lantern','bulb','tube'):
            name=col.name[6:]+'_EMIT_proxy_'+c
        else:
            name='PROXY_mat_'+c
        if name not in mats:
            m=bpy.data.materials.new(name)
            m.use_nodes=True
            sh=m.node_tree.nodes.get('Principled BSDF')
            sh.inputs['Base Color'].default_value=(*colors[c],1)
            sh.inputs['Roughness'].default_value={'road':.24,'wet':.055,'water':.09,'tin':.3}.get(c,.58)
            if c in ('warm','cool','lantern','bulb','tube'):
                sh.inputs['Emission Color'].default_value=(*colors[c],1)
                sh.inputs['Emission Strength'].default_value={'warm':.79,'cool':.55,'lantern':1.85,'bulb':8.,'tube':4.}[c]
                m.cycles.emission_sampling='NONE'
            mats[name]=m
        return mats[name]

    def shape(p,d,c,n=0):
        ring=([(math.cos(i*2*math.pi/n),math.sin(i*2*math.pi/n)) for i in range(n)] if n else [(-1,-1),(1,-1),(1,1),(-1,1)])
        n=len(ring)
        vs=[(x*d[0]/2,y*d[1]/2,z*d[2]/2) for z in [-1,1] for x,y in ring]
        fs=[tuple(reversed(range(n))),tuple(range(n,n*2))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        return mesh(p,c,vs,fs)
    def mesh(p,c,vs,fs):
        me=bpy.data.meshes.new(col.name+'_'+c)
        me.from_pydata(vs,[],fs)
        me.materials.append(material(c))
        ob=bpy.data.objects.new(me.name,me)
        ob.location=p
        col.objects.link(ob)
        return ob
    def box(a,b,c):
        return shape((Vector(a)+Vector(b))/2,Vector(b)-Vector(a),c)
    def band(p,profile,c,segments=72):
        # Simple turned profile for the hero stand-in and its reflected highlights.
        vs=[]
        fs=[]
        for rad,height in profile:
            for i in range(segments):
                a=i*2*math.pi/segments
                vs.append((rad*math.cos(a),rad*math.sin(a),height))
        for j in range(0,len(vs)-segments,segments):
            for i in range(segments):
                a=j+i
                b=j+(i+1)%segments
                fs.append((a,b,b+segments,a+segments))
        return mesh(p,c,vs,fs)
    def lamp(p,c,w,r):
        la=bpy.data.lights.new(col.name[6:]+'_LAMP_proxy_'+c,'POINT')
        la.energy=w
        la.color=colors[c]
        la.shadow_soft_size=r
        ob=bpy.data.objects.new(la.name,la)
        col.objects.link(ob)
        ob.location=p
    region('ROAD')
    box((ROAD_X[0],ROAD_Y[0],-.26),(ROAD_X[1],FRONT_Y,ROAD_Z),'road')
    for a,b in [(ROAD_X[0],LANE_X[0]),(LANE_X[1],ROAD_X[1])]:
        box((a,CURB_Y,0),(b,0,WALK_Z),'pave')
    box((LANE_X[0],0,-.2),(LANE_X[1],LANE_END,ROAD_Z),'road')
    for x,y,rx,ry in PUDDLES:
        shape((x,y,WATER_Z/2),(2*rx,2*ry,WATER_Z),'wet',48)
    for rid,row in [('WEST',WEST_ROW),('HOUSE',[(*HOUSE_X,HOUSE_TOP,HOUSE_DEPTH)]),('EAST',EAST_ROW)]:
        region(rid)
        for j,(a,b,h,d) in enumerate(row):
            wall='plaster' if rid=='HOUSE' else ('jade','plaster','grey','clay')[j]
            box((a,0,-.06),(b,d,h),wall)
            box((a+.26,-.04,.165),(b-.24,0,2.72),'iron')
            box((a+.18,-.22,2.8),(b-.18,0,3.39),'clay' if j%2 else 'wood')
            for x in (a+.21,b-.21):
                shape((x,-.103,1.43),(.22,.20,2.68),wall)
            if rid!='HOUSE':
                box((a+.35,-.68,2.52),(b-.28,-.07,2.77),'jade' if j%2 else 'clay')
                for i in range(3):
                    shape((a+.9+i*.82,-.08,1.44),(.67,.05,1.34),'grey' if i==1 else 'wood')
            for z in FLOORS[1:3 if h>8 else 2]:
                box((a,-.58,z-.11),(b,0,z+.07),'grey')
                for i in range(3):
                    x=a+(b-a)*(i+.5)/3
                    shape((x,-.061,z+1.35),(1.09,.12,1.66),('iron','warm','jade','wood','cool')[(i+j+int(z))%5])
                    shape((x,-.141,z+1.35),(.056,.04,1.68),'iron')
                    shape((x,-.141,z+1.7),(1.12,.04,.08),'iron')
                    shape((x,-.51,z+.39),(.07,.06,.71),'grey')
                box((a+.17,-.56,z+.73),(b-.17,-.47,z+.80),'wood')
            box((a,-.27,h-.16),(b,d,h+.015),'iron')
        if rid=='WEST':
            lamp((-5.44,-.46,2.27),'warm',22,.32)
        elif rid=='EAST':
            lamp((7.76,-.46,2.28),'cool',24,.4)
        else:
            lamp((1.19,-.17,1.76),'warm',18,.24)
    region('LANE')
    for a,b,h in LANE_ROW:
        box((LANE_WALLS[0],a,0),(LANE_X[0],b,h),'grey')
        box((LANE_X[1],max(a,LANE_EAST_START),0),(LANE_WALLS[1],b,h+LANE_EAST_RISE),'plaster')
    box(*STOP_BOX,'clay')
    for i in range(3):
        x=2.77+i*1.37
        shape((x,21.89,1.33),(1.16,.21,2.65),'warm' if i==1 else 'wood')
        shape((x,21.89,4.90),(1.05,.21,1.76),'iron' if i!=2 else 'cool')
    shape((4.1,21.69,2.84),(4.05,.61,.22),'jade')
    lamp((5.26,6.2,2.82),'warm',25,.18)
    for y in (1.6,5,8,11,15,19):
        for x in (2.55,5.66):
            shape((x,y,3.1),(.40,2,.15),'jade')
            shape((x,y,1.45),(.32,1.4,2.6),'wood')
            shape((x,y,4.8),(.32,1.5,1.4),'warm' if (int(y)+int(x))%3==1 else 'iron')
    region('WIRE')
    for x,y,z in POLES:
        shape((x,y,(z+WALK_Z)/2),(.18,.18,z-WALK_Z),'wood')
    for i in range(3):
        shape((.21,-3.8,5.2+i*.25),(12.25,.026,.026),'iron')
    a,b=map(Vector,LINE_ENDS)
    shape((a+b)/2,((b-a).length,.023,.023),'wood').rotation_euler=(b-a).to_track_quat('X','Z').to_euler()
    for i in range(4):
        h=.79+i*.10
        shape(a.lerp(b,.18+i*.21)-Vector((0,0,h/2)),(.49,.07,h),('cream','grey','clay','blue')[i])
    shape((2.31,-.53,1.67),(.095,.095,3.1),'wood')
    shape((2.31,-.80,3.21),(.095,.635,.095),'wood')
    shape((2.31,-1.05,3.35),(.095,.095,.28),'wood')
    shape((1.57,-1.85,3.65),(2.42,1.76,.65),'leaf')
    shape((1.73,-3.12,3.51),(1.28,1.21,.36),'leaf')
    for x,y,z in ((.64,-2.68,3.69),(1.33,-3.65,3.37),(2.35,-3.27,3.61)):
        shape((x,y,z),(.37,.25,.21),'pink')
    region('CYCLES')
    for i in range(3):
        x,y=-3.6-1.67*i,-3.55+i*.81
        for off in (-.51,.51):
            ob=shape((x+off,y,.464),(.68,.68,.065),'iron',24)
            ob.rotation_euler.x=math.pi/2
        shape((x,y,.77),(1.21,.20,.16),'jade')
        shape((x+.54,y,1.03),(.055,.055,.59),'iron')
    region('FRUIT')
    box((6.73,-3.15,.58),(9.13,-1.92,1.07),'wood')
    shape((6.79,-3.54,.33),(.52,.43,.42),'cloth')
    shape((7.66,-3.17,.49),(.74,.74,.09),'iron',24).rotation_euler.x=math.pi/2
    shape((8.01,-2.51,2.48),(3.24,2.68,.25),'clay',10)
    shape((8.01,-2.51,1.76),(.08,.08,1.55),'iron')
    for i in range(4):
        shape((7.18+.55*i,-2.57,1.18),(.52,.94,.21),('leaf','cloth','red','leaf')[i])
    region('FRAME')
    box(COUNTER[0],(*COUNTER[1][:2],TOP_Z-.07),'wood')
    box((*COUNTER[0][:2],TOP_Z-.07),COUNTER[1],'tin')
    shape((-.42,-2.554,.66),(1.61,.027,.37),'clay')
    for x in (-1.66,.80,1.43):
        shape((x,-2.55,.61),(.58,.018,.54),'jade')
    for x in POST_X:
        for i,y in enumerate(POST_Y):
            z=ROOF_Z[0]+(y-ROOF_Y[0])*(ROOF_Z[1]-ROOF_Z[0])/(ROOF_Y[1]-ROOF_Y[0])-.03
            shape((x,y,(z+WALK_Z)/2),(2*POST_R,2*POST_R,z-WALK_Z),'wood')
    dy,dz=ROOF_Y[1]-ROOF_Y[0],ROOF_Z[1]-ROOF_Z[0]
    cover=shape((sum(ROOF_X)/2,sum(ROOF_Y)/2,sum(ROOF_Z)/2-.03),
                (ROOF_X[1]-ROOF_X[0],dy,.06),'jade')
    for vertex in cover.data.vertices:
        vertex.co.z+=vertex.co.y*dz/dy
    cover.data.update()
    for a,b in ((ROOF_X[0],HEM_GAP[0]),(HEM_GAP[1],ROOF_X[1])):
        box((a,ROOF_Y[0],HEM_Z),(b,ROOF_Y[0]+.045,ROOF_Z[0]-.015),'jade')
    box((HEM_GAP[0],ROOF_Y[0]+.08,HEM_Z),(HEM_GAP[1],ROOF_Y[0]+.115,ROOF_Z[0]-.017),'jade')
    shape(LEAK,(.037,.026,.018),'tin')
    for z in SHELF_Z:
        box((RACK_X[0],RACK_Y[0],z-PLANK),(RACK_X[1],RACK_Y[1],z),'wood')
    shape((Vector(HOOK_A)+Vector(HOOK_B))/2,(HOOK_B[0]-HOOK_A[0],.023,.023),'tin')
    for x in (RACK_X[0]-.026,RACK_X[1]+.026):
        shape((x,-.56,1.13),(.049,.41,2.02),'wood')
    shape((BULB[0],BULB[1],2.405),(.016,.016,.64),'iron')
    shape(BULB,(.093,.093,.126),'bulb',16)
    lamp((.54,-2.03,1.959),'bulb',48,.067)
    shape(TUBE,(TUBE_LEN,.076,.066),'tube')
    lamp((-.85,-1.08,2.44),'tube',32,.32)
    region('FIRE')
    shape((POT[0],POT[1],(TOP_Z+POT[2])/2),(2*POT_R,2*POT_R,POT[2]-TOP_Z),'tin',32)
    shape((POT[0],POT[1],POT[2]),(.50,.50,.005),'cloth',32)
    for i in range(5):
        shape((-1.645,-2.18,1.075+.116*i),(.505,.505,.11),'cloth',20)
    for i in range(5):
        x=HOOK_A[0]+.14+.25*i
        height=1.80+.081*(i%3)
        shape((x,-1.23,(height+BAR_Z)/2),(.035,.032,BAR_Z-height),'wood')
        shape((x,-1.23,height),(.162,.162,.096),'tin',10)
    region('GOODS')
    box(*CASE_BOX,'jade')
    shape(FAN_CENTER,(FAN_R*2,FAN_R*2,.14),'iron',20).rotation_euler.x=math.pi/2
    for i in range(2):
        shape((1.299,-2.278,1.19+.29*i),(.768,.015,.24),'grey')
    for i in range(6):
        h=.19+.09*(i%3)
        shape((-.14+.148*i,-2.29,TOP_Z+h/2),(.133,.13,h),('cream','red','wood')[i%3],12)
    for z in SHELF_Z:
        for i in range(10):
            shape((-1.73+.37*i,-.59,z+.142),(.25,.26,.28),('cloth','cream','wood','jade')[i%4])
    region('SEATS')
    for x,y,c,angle in [(-1.25,-3.14,'wood',-.35),(-.56,-3.56,'red',.49),(.38,-3.01,'wood',-.24),
                         (2.76,-2.97,'wood',.11),(3.24,-1.44,'jade',-.36)]:
        h=.43 if c!='red' else .405
        shape((x,y,(WALK_Z if x<LANE_X[0] else ROAD_Z)+h/2),(.31,.31,h),c).rotation_euler.z=angle
    shape((2.89,-2.13,.37),(.83,.78,.74),'wood')
    x,y,z=STOOL
    shape((x,y,(z+WALK_Z)/2),(STOOL_WIDTH,STOOL_WIDTH,z-WALK_Z),'blue').rotation_euler.z=math.radians(STOOL_DEG)
    region('BASIN')
    band((x,y,0),[(BASIN_FOOT_R,z),(.177,RIM_Z-.006),(.174,RIM_Z-.006),(.16,POOL_Z-.01)],'cream')
    band((x,y,0),[(.177,RIM_Z-.008),(BASIN_R,RIM_Z-.005),(.18,RIM_Z),(.171,RIM_Z),(.17,RIM_Z-.005),(.175,RIM_Z-.007)],'rim')
    shape((x,y,POOL_Z-.003),(.337,.337,.006),'water',72)
    for rad in (.024,.039,.063,.091):
        band(HIT,[(rad+.003,-.0001),(rad,.0009),(rad-.003,-.0001)],'water')
    for i in range(3):
        angle=i*math.pi*2/3
        shape((BLOSSOM[0]+.013*math.cos(angle),BLOSSOM[1]+.013*math.sin(angle),BLOSSOM[2]+.002),
              (.033,.018,.005),'pink',6).rotation_euler.z=angle
    shape((BLOSSOM[0]-.023,BLOSSOM[1]-.018,BLOSSOM[2]+.001),(.045,.022,.004),'leaf',6).rotation_euler.z=.7
    band((*HIT[:2],.716),[(0,-.008),(.0035,-.005),(.0039,-.002),(.002,.005),(0,.01)],'water',12)
    region('LIFE')
    shape(LANTERN,(LANTERN_R*2,LANTERN_R*2,LANTERN_H),'lantern',16)
    shape((-1.78,-3.37,2.32),(.026,.026,.25),'iron')
    lamp((-1.78,-3.37,1.613),'warm',16,.22)

def build_base():
    scene=bpy.context.scene
    r=scene.render
    r.engine='CYCLES'
    r.resolution_x,r.resolution_y,r.resolution_percentage=3840,2160,100
    r.fps,r.fps_base=24,1
    r.compositor_device='CPU'
    scene.cycles.samples=128
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=6
    scene.cycles.transparent_max_bounces=10
    scene.cycles.transmission_bounces=4
    scene.cycles.volume_bounces=0
    scene.cycles.caustics_reflective=False
    scene.cycles.caustics_refractive=False
    scene.view_settings.view_transform='AgX'
    world=scene.world=bpy.data.worlds.new('BASE_Sky')
    world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.51,.63,.86,1)
    bg.inputs['Strength'].default_value=.54
    import cuda_setup
    cuda_setup.enable_cuda(scene)
    _cameras(scene)
    _proxy(scene)
