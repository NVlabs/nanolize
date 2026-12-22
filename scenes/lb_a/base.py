"""Still open | set survey, proxy volumes and dolly tracks. All coordinates in metres.
Import shared for film parts. Rectangles below give xmin,xmax,ymin,ymax in that order.
"""
import math
import sys
from contextlib import contextmanager
import bpy
from mathutils import Vector
import shared as s

ROAD_Z = 0.
ROAD_RECT = (-12.,12.,-7.68,0.)
GUTTER_Y, GUTTER_Z = -1.60,-.012
GRATE_X = 1.40
OPPOSITE_Y = -7.60
LANE_X = (2.,4.60)
LANE_END = 22.
WEST_X = (-12.,-2.)
EAST_X = (4.6,15.)
WEST_BAYS = (-12.,-8.8,-5.36,-2.)
EAST_APRON = (12.,15.,-2.2,0.)
EAST_BAYS = (4.6,7.84,11.6,15.)
SHOP_X = (-2.,2.)
SHOP_Y = (-.09,5.48)
WALL_Y, WALL_T = 0.,.18
ROOM_X = (-1.80,1.80)
ROOM_Y = (.09,5.30)
FLOOR_Z, CEILING_Z = .12,3.12
UPPER_Z = (3.12,3.30,6.25,9.20)
BALCONY_Y = -.96
HATCH_X, HATCH_Z = (-1.32,1.32),(.85,2.45)
SILL_POS, SILL_SIZE = s.SILL_POS,s.COUNTER
SILL_RECT, SILL_Z = (-1.55,1.55,-.52,.20),.91
HOOD_SIZE, LIP_Y, LIP_Z = s.HOOD,-1.20,2.53
DRIP_X = (-.55,1.35)
SIGN_POS, SIGN_SIZE = s.SIGN_POS,s.SIGN_SIZE
WEST_BULB, EAST_BULB, TUBE_POS = s.WEST,s.EAST,s.TUBE_POS
RANGE_POS, RANGE_SIZE, RANGE_Z = s.RANGE_POS,s.RANGE,.83
POT_POS, SMALL_POS = s.POT_POS,s.SMALL_POS
STOCK_Z, WATER_Z = s.STOCK_Z,s.WATER_Z
POT_RIM, SMALL_RIM = (-.82,.58,1.23),(1.10,-.22,1.118)
RACK_POS, RACK_SIZE, RACK_Z = s.RACK_POS,s.RACK_SIZE,.87
STEAMER_POS = s.STEAMER_POS
BENCH_POS, BENCH_SIZE, BENCH_Z = s.BENCH_POS,s.BENCH_SIZE,.94
CUPBOARD_POS, RADIO_POS, CALENDAR_POS = s.CUPBOARD_POS,s.RADIO_POS,s.CALENDAR_POS
STACKS = ((1.26,2.92,6),(1.48,2.99,4))
# Kitchen division for freestanding objects, plus the fixed walls and counter anchors.
FIRE_RECT = (-1.8,-.35,.20,3.78)
PREP_RECT = (.89,1.8,.20,3.78)
REAR_RECT = (-1.80,1.8,3.78,5.3)
FAN_D = .56
FAN_POS = (.34,5.20,1.89)
STRAINER_D = .25
STRAINER_POS = (-.59,-.025,1.60) # centre of basket, wire cup facing street
STRAINER_HOOK = (-.54,-.037,2.35)
# Folded indigo rag on rear edge of pass, behind the steam. Keep edge north of y=.02.
RAG_POS, RAG_SIZE, RAG_YAW = (.015,.111,.926),(.39,.105,.032),.128
BOWL_POS, SOUP_Z = s.BOWL_POS,s.SOUP_Z
BOWL_RECT = (.086,.358,-.417,-.155)  # private tabletop island including spoon
SPOON_HEAD = (.293,-.265,.91)  # contact with sill
SPOON_TIP = (.337,-.166,.945)
SPOON_LENGTH, SPOON_HEADING = .141,1.153
WISP_POS = (.1605,-.274,.965)
WISP_CUT = (.1685,-.270,.995)  # (33%,42%) in CAM_S3 at f120
WISP_BACK = (.141,.019,SILL_Z)  # S3 cut ray continued onto the wood behind the curl
# Large-scale prop anchors. Table centres at their top planes. Bike points east.
TABLE_W = (-.84,-1.84,.70)
TABLE_E = (1.62,-.89,.61)
TABLE_W_SIZE = (.87,.68,.042)
TABLE_E_D = .58
CHOP_CUP = (-.49,-1.94,.70)
SEATS_RECT = (-1.99,1.99,-2.4,-.56)
BIKE_LIMIT_Y = -4.90   # behind even the widest S2 camera zone
FRONT_AXLE, REAR_AXLE = (-1.52,-5.26,.352),(-2.60,-5.44,.352)
BIKE_BASKET = (-1.45,-5.25,.905)
BIKE_BASKET_SIZE = (.35,.35,.31)
WHEEL_R = .352
WASH_LINE = ((-1.93,-1.05,4.67),(.34,-1.05,4.54))
LANE_WIRES = (2.34,4.87,7.54)  # cross-lane y positions
WIRE_ANCHORS = tuple(((2.,y,z),(4.6,y,z+.08)) for y,z in zip(LANE_WIRES,(3.93,4.45,3.98)))
LANE_BULB = (4.16,2.75,2.62)
LANE_POLE = (4.465,2.75,0.)
LANE_PLANT = (4.18,.57,0.)
CART_RECT = (3.72,4.56,3.15,5.18)
LANE_REAR_Y = (5.48,22.)
LANE_STOP_Y = (22.,24.)
LANE_STOP_X = (-2.,15.)
# Wet patches (x,y,half-width,half-depth) with open centres at WATER_SKIN_Z.
WATER_SKIN_Z = .0022
POOLS = ((-.55,-1.22,.35,.245),(1.35,-1.22,.35,.24),
         (-.92,-2.86,.71,.42),(.46,-2.63,.66,.39),
         (-.43,-3.72,1.27,.40),(1.75,-3.45,.72,.47),
         (-.28,-4.69,1.46,.43),(2.84,-1.04,.66,.44))
# 36 mm horizontal gates. Start and end (camera, aim). Distances are to the focus plane.
CAM_PATHS = {
    'S1': (((-1.48,-7.21,.84),(.49,.02,1.52)),((.14,-6.89,.96),(.98,.06,1.61))),
    'S2': (((-1.31,-4.75,1.00),(-.31,.0,1.46)),((-.27,-3.99,1.42),(-.085,0,1.656))),
    'S3': (((.193,-.714,1.133),(.218,-.29,.979)),((.209,-.698,1.121),(.216,-.29,.988)))
}
LENSES = {'S1':22.,'S2':29.,'S3':57.}
F_STOPS = {'S1':5.6,'S2':4.,'S3':5.6}
FOCUS = {'S1':(0,-.45,1.55),'S2':(.10,-.26,1.21),'S3':(.174,-.298,.959)}

@contextmanager
def package(pid):
    """Optional builder convenience: with base.package('PASS') as col: ...
    Hoist every new object to col and enforce prefixes, even inside shared factories.
    Does not change the active collection. Pass collection=col when possible.
    """
    data=bpy.data
    families=(data.objects,data.meshes,data.curves,data.materials,data.lights,
              data.node_groups,data.images,data.collections,data.actions,data.shape_keys,data.textures)
    prior=[set(group) for group in families]
    col=data.collections.new(pid)
    bpy.context.scene.collection.children.link(col)
    yield col
    start=pid+'_'
    for group,seen in zip(families,prior):
        for block in set(group)-seen:
            if block==col: continue
            name=block.name.removeprefix(start)
            if isinstance(block,bpy.types.Object):
                if col not in block.users_collection: col.objects.link(block)
                for c in list(block.users_collection):
                    if c!=col: c.objects.unlink(block)
            if isinstance(block,bpy.types.Light) or (isinstance(block,bpy.types.Object) and block.type=='LIGHT'):
                if not name.startswith('LAMP_'): name='LAMP_'+name
            if isinstance(block,bpy.types.Material) and block.use_nodes:
                def luminous(n):
                    if n.type=='EMISSION': return True
                    if n.type!='BSDF_PRINCIPLED': return False
                    strength=n.inputs['Emission Strength']
                    color=n.inputs['Emission Color']
                    return (strength.is_linked or strength.default_value>0) and (color.is_linked or max(color.default_value[:3])>0)
                if any(luminous(n) for n in block.node_tree.nodes) and not name.startswith('EMIT_'):
                    name='EMIT_'+name
            block.name=start+name

def _camera(sid):
    data=bpy.data.cameras.new('CAM_'+sid)
    data.lens=LENSES[sid]
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=36
    data.clip_start=.01
    data.clip_end=160
    data.dof.aperture_fstop=F_STOPS[sid]
    data.dof.aperture_blades=8
    # Leave aperture preview off for measuring set detail. Shot/look may enable it.
    data.dof.use_dof=False
    cam=bpy.data.objects.new(data.name,data)
    bpy.context.scene.collection.objects.link(cam)
    (a,b),(c,d)=CAM_PATHS[sid]
    for frame in (1,31,60,90,120):
        t=(frame-1)/119.
        # Dolly already rolling on entry. Ease into the last composition.
        u=t+.22*t*(1-t) if sid!='S3' else 1-(1-t)**2
        p=Vector(a).lerp(Vector(c),u)
        aim=Vector(b).lerp(Vector(d),u)
        ray=(aim-p).normalized()
        cam.location=p
        cam.rotation_euler=ray.to_track_quat('-Z','Y').to_euler()
        cam.keyframe_insert('location',frame=frame)
        cam.keyframe_insert('rotation_euler',frame=frame)
        data.dof.focus_distance=ray.dot(Vector(FOCUS[sid])-p)
        data.dof.keyframe_insert('focus_distance',frame=frame)
    for ob in (cam,data):
        for curve in ob.animation_data.action.fcurves:
            for k in curve.keyframe_points:
                k.handle_left_type=k.handle_right_type='AUTO'
            curve.extrapolation='LINEAR'
            curve.update()
    return cam

def setup_shot(shot_id):
    sc=bpy.context.scene
    sc.camera=bpy.data.objects['CAM_'+shot_id]
    sc.frame_start=1
    sc.frame_end=120
    sc.frame_set(1)

def build_base():
    sc=bpy.context.scene
    r=sc.render
    import cuda_setup
    cuda_setup.enable_cuda(sc)
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.transparent_max_bounces=12
    sc.cycles.transmission_bounces=8
    sc.cycles.max_bounces=12
    r.resolution_x,r.resolution_y,r.resolution_percentage=3840,2160,100
    r.pixel_aspect_x=r.pixel_aspect_y=1
    r.fps,r.fps_base=24,1.
    r.compositor_device='CPU'
    r.motion_blur_shutter=.5
    r.use_motion_blur=False
    sc.unit_settings.system='METRIC'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.world=bpy.data.worlds.new('BASE_cloud')
    sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.34,.46,.75,1)
    bg.inputs['Strength'].default_value=.42
    for sid in CAM_PATHS: _camera(sid)
    _blockout()
    setup_shot('S1')

def _blockout():
    """Simple masses. Shared practicals and china stand in at actual scale for highlights."""
    paint={}
    def begin(pid):
        nonlocal root,col,prefix
        prefix='PROXY_'+pid+'_'
        col=bpy.data.collections.new('PROXY_'+pid)
        bpy.context.scene.collection.children.link(col)
        root=s._obj(prefix+'layout',None,s.ZERO,s.ZERO,None,col)
    def mat(h):
        if h not in paint:
            paint[h]=s._mat('BASE_'+h,h,.45)
        return paint[h]
    def box(name,xyz,dims,h,rot=s.ZERO):
        return s._box(prefix+name,root,mat(h),xyz,dims,min(.007,min(dims)*.08),rot)
    def block(name,x0,x1,y0,y1,z0,z1,h):
        return box(name,((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),(x1-x0,y1-y0,z1-z0),h)
    def disc(name,pos,r,height,h,rot=s.ZERO):
        return s._disc(prefix+name,root,mat(h),pos,r,height,rot)
    def line(name,pts,r,h,loop=False):
        return s._wire(prefix+name,root,mat(h),pts,r,loop)
    def ring(name,pos,r,w,h,tilt=0):
        x,y,z=pos
        line(name,[(x+r*math.cos(t)*math.cos(tilt),y+r*math.cos(t)*math.sin(tilt),z+r*math.sin(t))
                  for t in [math.tau*i/64 for i in range(64)]],w,h,True)
    def glow(ob,color,amount):
        ob.data.materials[0]=s._mat(ob.name+'_EMIT_glow',color,emit=(s.linear(color),amount))
    def window(x,y,z,w):
        box('jamb',(x,y,z),(w,.1,1.68),teak)
        pane=box('pane',(x,y-.06,z),(w-.12,.03,1.53),glass)
        if -1.85<x<0 and z<5: glow(pane,'#7394AB',.41)
        if 4.6<x<6 and z<5: glow(pane,'#DA9766',.36)
        if -3.5<x<-2 and z<5: glow(pane,'#C99470',.24)
        box('bar',(x,y-.085,z),(.045,.035,1.55),teak)
    def house(x0,x1,z,h,terrace=True):
        x,w=(x0+x1)*.5,x1-x0
        block('upstairs',x0,x1,-.09,5.48,z,9.2,h)
        for level in (3.21,6.16):
            width=w-.16
            if terrace:
                box('balcony',(x,-.5,level),(width,.92,.18),h)
                box('rail',(x,-.925,level+1.0),(width,.047,.064),iron)
                for i in range(12):
                    box('baluster',(x+width*(i/11-.5),-.925,level+.5),(.035,.035,.96),iron)
            for offset in (-.23,.23): window(x+offset*w,-.13,level+1.45,w*.33)
    root=col=prefix=None
    lime,teak,iron,glass,alum,cream=s.PLASTER,s.TEA,'#343433','#344043','#A6A6A2',s.RICE
    begin('ROAD')
    ground=block('paving',*ROAD_RECT,-.09,0,s.SLATE)
    ground.modifiers.clear()
    ground.data.materials[0]=s.wet_stone(prefix)
    box('gutter',(0,GUTTER_Y,0),(24,.125,.002),iron)
    for x,y,rx,ry in POOLS:
        ob=disc('puddle',(x,y,.001),rx,.0024,'#535559')
        ob.scale.y=ry/rx
        ob.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.095
    begin('WEST')
    for i,(a,b) in enumerate(zip(WEST_BAYS,WEST_BAYS[1:])):
        color=('#AD9D80','#927C66','#928D7A')[i]
        house(a,b,3.12,color)
        block('shop',a,b,-.09,5.48,0,3.12,color)
        for k in range(12):
            x=a+.19+(b-a-.38)*(k+.5)/12
            box('shutter',(x,-.17,1.28),((b-a-.38)/12,.13,2.48),'#51443D' if k%3 else '#614C3C',(0,0,(-1)**k*.26))
        box('hood',((a+b)*.5,-.42,2.65),(b-a-.12,.8,.12),iron)
    begin('EAST')
    block('apron',*EAST_APRON,-.06,ROAD_Z,s.SLATE)
    for i,(a,b) in enumerate(zip(EAST_BAYS,EAST_BAYS[1:])):
        h=('#907567','#AB986D','#AC9D8C')[i]
        house(a,b,3.12,h,i!=1)
        block('shop',a,b,-.09,5.48,0,3.12,h)
        block('shut',a+.34,b-.34,-.18,-.09,.1,2.65,'#3C4A41')
        box('hood',((a+b)*.5,-.5,2.8),(b-a-.16,.95,.09),iron)
    block('side',4.6,15,5.48,22,0,8.45,'#827967')
    for i in range(7):
        y=1.38+2.85*i
        win=box('side window',(4.599,y,1.74),(.009,1.1,1.46),glass)
        if i==1: glow(win,'#E9A367',.76)
        if i==2: glow(win,'#93B1BB',.58)
        box('side sill',(4.59,y,2.52),(.02,1.56,.12),iron)
        box('mullion',(4.591,y,1.74),(.012,.06,1.46),teak)
        box('high window',(4.598,y+.19,4.58),(.014,1.37,1.67),glass)
    begin('LANE')
    lane=block('lane',*LANE_X,0,LANE_END,-.08,0,'#635F56')
    lane.modifiers.clear()
    lane.data.materials[0]=s.wet_stone(prefix,'#52504B')
    disc('pole',(LANE_POLE[0],LANE_POLE[1],1.38),.042,2.76,iron)
    line('arm',[(LANE_POLE[0],LANE_POLE[1],2.74),(LANE_BULB[0],LANE_BULB[1],2.74),LANE_BULB],.018,iron)
    bulb=disc('service',LANE_BULB,.04,.09,cream)
    glow(bulb,'#E6F6FF',4)
    bulb.visible_shadow=False
    ld=bpy.data.lights.new(prefix+'LAMP_alley','POINT')
    ld.energy=12.
    ld.shadow_soft_size=.057
    ld.color=(1.,.91,.818)
    s._obj(ld.name,ld,LANE_BULB,s.ZERO,root,col)
    block('rear row',-2,2,5.48,22,0,7.82,'#978575')
    block('end',-2,15,22,24,0,10,'#77655A')
    for a,b in WIRE_ANCHORS: line('cable',[a,(3.3,a[1],a[2]-.13),b],.012,iron)
    for y in (1.2,2.,3.6,5.7,6.4,8.2):
        box('jar',(2.36,y,.34),(.54,.56,.68),teak)
    box('cart',(4.14,4.16,.57),(.76,1.73,.58),teak,(0,0,.026))
    disc('jar',(LANE_PLANT[0],LANE_PLANT[1],.24),.21,.48,'#925E47')
    for i in range(5):
        x,y,z=LANE_PLANT
        box('foliage',(x-.13+(i-2)*.105,y,.9+.17*math.sin(i)),(.15,.21,1.03),'#4D6744',(0,(i-2)*.22,0))
    begin('UPPER')
    house(*SHOP_X,CEILING_Z,lime)
    line('line',WASH_LINE,.012,iron)
    for i,h in enumerate(('#B7AEA0','#536074','#8E574F','#D9C8A4')):
        box('wash',(-1.65+i*.53,-1.05,4.11-i*.03),(.44,.05,1.04-.09*i),h,(0,.04*(-1)**i,0))
    begin('STALL')
    block('floor',*SHOP_X,*SHOP_Y,-.04,FLOOR_Z,'#65615A')
    block('back',*SHOP_X,ROOM_Y[1],SHOP_Y[1],FLOOR_Z,CEILING_Z,lime)
    block('apron',*SHOP_X,-.09,.09,FLOOR_Z,.85,lime)
    block('head',*SHOP_X,-.09,.09,2.45,CEILING_Z,lime)
    for side in (-1,1):
        box('pier',(side*1.66,0,1.65),(.68,.18,1.6),lime)
        box('side',(side*1.9,2.695,1.62),(.2,5.21,3),lime)
        box('post',(side*1.265,0,1.68),(.11,.22,1.54),s.BOTTLE)
    box('header',(0,0,2.397),(2.42,.218,.106),s.BOTTLE)
    box('face',(0,-.12,.435),(2.86,.06,.83),'#274E47')
    box('sill',SILL_POS,SILL_SIZE,'#66402A')
    box('hood',(0,-.55,2.625),(3.6,1.314,.034),s.SLATE,(.145,0,0))
    s.sign(prefix=prefix+'Menu_',collection=col)
    for east in (False,True): s.lamp(prefix=prefix+('East_' if east else 'West_'),east=east,collection=col)
    begin('FIRE')
    box('range',(-.82,.58,.475),RANGE_SIZE,'#784C3E')
    box('rack',(-1.3,2.39,.495),RACK_SIZE,teak)
    disc('pot',(-.82,.58,1.03),.23,.4,alum)
    disc('bamboo',(-1.065,1.43,1.03),.195,.321,'#C8924C')
    for z in (1.52,1.96): box('shelf',(-1.62,2.11,z),(.36,2.75,.046),teak)
    begin('KITCHEN')
    box('bench',(1.44,2.7,.53),BENCH_SIZE,teak)
    box('cabinet',CUPBOARD_POS,s.CUPBOARD_SIZE,teak)
    box('radio',(1.41,3.265,1.401),s.RADIO_SIZE,'#592922')
    box('calendar',CALENDAR_POS,s.CALENDAR_SIZE,cream)
    for x,y,n in STACKS: disc('bowls',(x,y,1.),.08,.062+.01245*(n-1),cream)
    s.task_light(prefix=prefix,collection=col)
    box('back counter',(0,4.94,.5),(3.3,.65,.76),teak)
    box('vent',FAN_POS,(.68,.15,.68),iron)
    for z in (1.34,2.44): box('shelf',(0,5.11,z),(3.2,.35,.04),teak)
    begin('PASS')
    box('folded cloth',RAG_POS,RAG_SIZE,'#354A60',(0,0,RAG_YAW))
    disc('blanch',(1.10,-.22,1.014),.1196,.208,alum)
    line('handle',[STRAINER_HOOK,STRAINER_POS],.018,teak)
    for radius in (.126,.088,.048): ring('skimmer',STRAINER_POS,radius,.004,alum)
    for i in range(12):
        a=i*math.pi/6
        line('mesh',[STRAINER_POS,(-.59+.126*math.cos(a),-.025,1.6+.126*math.sin(a))],.002,alum)
    for x,y,h,c in [(-1.12,-.33,.25,teak),(-.98,-.28,.095,cream),(-.36,-.05,.14,iron),(.73,-.085,.17,cream),(.85,-.08,.21,teak)]:
        disc('tools',(x,y,SILL_Z+h/2),.056,h,c)
    begin('SEATS')
    box('table',(TABLE_W[0],TABLE_W[1],TABLE_W[2]-TABLE_W_SIZE[2]/2),TABLE_W_SIZE,teak,(0,0,.065))
    disc('table',(TABLE_E[0],TABLE_E[1],TABLE_E[2]-.025),TABLE_E_D/2,.05,teak)
    for x,y,z in (TABLE_W,TABLE_E):
        for j in (-1,1):
            for k in (-1,1): box('leg',(x+j*.17,y+k*.17,z/2),(.05,.05,z),teak)
    disc('used',(CHOP_CUP[0],CHOP_CUP[1],CHOP_CUP[2]+.07),.055,.14,cream)
    for i in range(8): box('stick',(CHOP_CUP[0]+(i-3.5)*.009,CHOP_CUP[1],CHOP_CUP[2]+.178),(.006,.006,.26),teak,(0,.1*(i-4),0))
    for i,(x,y) in enumerate(((-1.56,-1.82),(-.25,-1.8),(-1.03,-1.27),(-.76,-2.29),(1.09,-.85),(1.8,-1.39))):
        box('seat',(x,y,.18),(.28,.25,.36),teak if i!=1 else '#355D82',(0,0,i*.34))
    begin('BIKE')
    for p in (FRONT_AXLE,REAR_AXLE):
        ring('wheel',p,WHEEL_R-.019,.021,iron,.165)
        for i in range(18):
            a=math.tau*i/18
            line('spoke',[p,(p[0]+.319*math.cos(a),p[1]+.053*math.cos(a),p[2]+.324*math.sin(a))],.002,alum)
    line('frame',[REAR_AXLE,(-2.19,-5.37,.83),(-1.7,-5.29,.86),FRONT_AXLE],.024,iron)
    box('basket',BIKE_BASKET,BIKE_BASKET_SIZE,'#5B4535',(0,0,.165))
    begin('BOWL')
    # Low subdivision versions from the common library. Keep actual transmission
    # for lighting, so steam can be judged against the correct value of the soup.
    import craft
    vessel=s.bowl(prefix=prefix,collection=col)
    folds=[]
    for i,(dx,dy,angle) in enumerate([(-.023,-.012,4.12),(.005,-.028,5.74),(.031,-.009,1.57),
                                     (-.037,.015,1.87),(-.014,.026,-.30),(.008,.002,2.99)]):
        z=SOUP_Z-.001*(2,4,6,5,3,5)[i]
        piece=s.wonton((BOWL_POS[0]+dx,BOWL_POS[1]+dy,z),(0,-.21 if i%2==0 else -.09,angle),
                       prefix+str(i)+'_',seed=i+5,collection=col)
        for mod in piece.modifiers:
            if mod.type=='SUBSURF': mod.levels=mod.render_levels=0
        folds.append(piece)
    craft.tuck(folds,vessel)
    craft.liquid(prefix+'soup',vessel,SOUP_Z,s.stock(prefix+'soup_'),touching=folds,
                 segments=128,rings=32,collection=col)
    for x,y in ((.208,-.317),(.163,-.294),(.145,-.263),(.186,-.253),(.226,-.296)):
        disc('onion',(x,y,.958),.003,.003,s.SHOOT)
    spoon=craft.spoon(prefix+'spoon',(SPOON_HEAD[0],SPOON_HEAD[1],SILL_Z+.0022),length=SPOON_LENGTH,heading=SPOON_HEADING,collection=col,material=mat(cream))
    spoon.modifiers[-1].render_levels=1
    begin('LIFE')   # no opaque mass in the air, mark effect origins for viewport use
    for label,xyz in (('last curl',WISP_CUT),('stock plume',POT_RIM),('water plume',SMALL_RIM),
                      ('drip west',(DRIP_X[0],LIP_Y,LIP_Z)),('drip east',(DRIP_X[1],LIP_Y,LIP_Z))):
        guide=s._obj(prefix+label,None,xyz,s.ZERO,root,col)
        guide.empty_display_size=.022
