"""One more portion. Set survey and camera tracks in metres. No build on import."""
import math
from mathutils import Vector
import bpy
import shared as s
from shared import (OPENING,COUNTER,SILL_POS,HOOD,SIGN_SIZE,SIGN_POS,WEST,EAST,LAMP_D,
    RANGE,RANGE_POS,POT_D,POT_H,POT_POS,SMALL_POS,SMALL_SCALE,STOCK_Z,WATER_Z,
    BENCH_POS,BENCH_SIZE,STEAMER_POS,STEAMER_D,STEAMER_H,TUBE_POS,TUBE_LEN,
    BOARD_POS,BOARD_SIZE,RACK_POS,RACK_SIZE,CUPBOARD_POS,CUPBOARD_SIZE,
    RADIO_POS,RADIO_SIZE,CALENDAR_POS,CALENDAR_SIZE,BOWL_POS,RINSED_POS,BOWL_D,BOWL_H,STACK_RISE)
EAST_AXIS,NORTH_AXIS,UP=(1,0,0),(0,1,0),(0,0,1)
ROAD_Z,FLOOR,CEILING=0.,.12,3.12
HALF_ROOM,WALL,FRONT,BACK=1.80,.18,0.,5.30
FRONT_IN,FRONT_OUT=.09,-.09
OPEN_X,OPEN_LOW,OPEN_HIGH=1.32,.85,2.45
SILL_TOP,HOOD_LIP_Y,HOOD_LIP_Z=.91,-1.20,2.53
BENCH_TOP,RACK_TOP,BOARD_TOP=.94,.87,.976
BENCH_X,BENCH_Y=(1.08,1.80),(1.20,4.20)
RACK_X,RACK_Y=(-1.80,-.80),(1.08,3.70)
BOARD_X,BOARD_Y=(1.16,1.62),(2.30,2.64)
STACKS=((1.26,2.92,6),(1.48,2.99,4))
# Shared borders and exact interfaces
REAR_Y=4.20
DOOR_X=(-.69,.39)
DOOR_H=2.22 # head Z
WASH_POS,WASH_SIZE=(.99,4.95,.55),(1.06,.59,.86)
LARDER_POS,LARDER_SIZE=(-1.216,5.,1.24),(.93,.52,2.24)
AISLE_X=(-.37,1.025)
JAMB_X=(1.21,1.32) # both signs
JAMB_Y=(-.123,.123)
SILL_X,SILL_Y=(-1.55,1.55),(-.52,.20)
RING_CLEAR=.145
POT_RIM=(*POT_POS[:2],POT_POS[2]+POT_H)
SMALL_RIM=(*SMALL_POS[:2],SMALL_POS[2]+POT_H*SMALL_SCALE)
COAL_LIGHT=(-.39,.58,.41)
TUBE_ANCHORS=tuple((TUBE_POS[0],TUBE_POS[1]+dy,CEILING) for dy in (-.49,.49))
HIGH_LINE=2.65
WEST_SPLIT=1.08
PREP_START,PREP_END,DRY_END=2.05,2.685,3.14
DISH_POS=(1.51,2.184,.94)
DISH_D=.177
RINSE_ANGLE=2.35
TOWEL_Y=1.60
ONION_POS=(1.465,1.52,BENCH_TOP)
EAST_TRIM_X=1.64
EAST_TRIM_Z=1.23
LADLE_TIP=(-.68,1.51,1.39)
LADLE_HOOK=(-.68,1.51,1.92)
SEAM=(-.871,1.412,1.140)
CURL=(1.165,-.22,1.438)
# centres of fillings, z .986. Last value is loose tail direction in radians
FOLDS=((1.213,2.333,2.76),(1.247,2.384,1.11),(1.269,2.324,1.46),
       (1.297,2.380,1.93),(1.343,2.324,.13),(1.375,2.371,2.72))
FOLD_SEEDS=(5,6,7,8,9,10)
FOLD_Z=BOARD_TOP+.010
FLOUR_AIR=((1.154,2.272,.989),(1.41,2.423,1.084))
STREET_X=(-12,12)
LANE_X=(2.,4.6)
TEA_TABLE_POS,TEA_TABLE_SIZE=(-1.615,-.86,.26),(.68,.52,.52)
SHOP_HEIGHTS=(7.4,8.1,7.8,9.5,7.45,6.8,8.25)
GUTTER_Y=-1.60
SHOPS_Y=-7.60
BAY_EDGES=(-12,-8.2,-5.1,-2.35,.48,3.98,7.25,12)
# LIFE owns travelling wave crests, STREET owns pools. Horizontal elliptical patches xc,yc,rx,ry.
POOL_Z=.0022
POOLS=((-3.08,-6.70,1.68,.59),(-.74,-5.76,1.39,.67),(1.48,-6.98,1.66,.43),
       (2.67,-5.50,1.28,.70),(-3.08,-4.73,.85,.39),(.23,-4.21,1.69,.54))
EAVE_X=(-.55,1.35)
IDS='ROOM REAR HATCH PASS FIRE BAMBOO ELM CHINA DIAL RINSE FOLDS STREET SHOPS LIFE'.split()
# f, optical centre, aim, focus distance (axial, not slant)
LENSES={'S1':25,'S2':35,'S3':58}
STOPS={'S1':6.3,'S2':5.6,'S3':5.6}
PATHS={
'S1':[(1,(.49,4.12,2.065),(.185,.53,1.302),4.34),
      (60,(.518,3.63,1.995),(.194,.49,1.335),3.99),
      (120,(.54,3.14,1.912),(.231,.42,1.327),3.71)],
'S2':[(1,(.255,-1.39,1.691),(-.344,.40,.855),1.307),
      (22,(.315,-1.402,1.658),(-.325,.40,.884),1.373),
      (49,(.418,-1.429,1.437),(-.136,.42,1.063),2.37),
      (72,(.506,-1.456,1.308),(.369,.43,1.134),3.07),
      (103,(.592,-1.494,1.295),(.675,.44,1.138),4.63),
      (120,(.620,-1.5,1.292),(.718,.44,1.138),4.79)],
'S3':[(1,(.944,2.195,1.156),(1.269,2.313,.988),.337),
      (60,(.951,2.202,1.153),(1.273,2.315,.987),.372),
      (120,(.957,2.208,1.151),(1.277,2.316,.986),.454)]}
ZONES={'S1':((-.10,2.64,1.58),(.98,4.69,2.25)),
       'S2':((-.24,-2.05,1.10),(.99,-.82,1.76)),
       'S3':((.35,1.68,.965),(1.153,2.69,1.57))}
SUBJECTS={'S1':CURL,'S2':BOWL_POS,'S3':(1.269,2.324,FOLD_Z)}

def setup_shot(shot_id):
    sc=bpy.context.scene
    sc.camera=bpy.data.objects['CAM_'+shot_id]
    sc.frame_start=1
    sc.frame_end=120
    sc.frame_set(1)

def cameras(sc):
    for sid,path in PATHS.items():
        name='CAM_'+sid
        d=bpy.data.cameras.new(name)
        d.sensor_width=36
        d.sensor_fit='HORIZONTAL'
        d.lens=LENSES[sid]
        d.clip_start=.009
        d.clip_end=120.
        d.dof.use_dof=True
        d.dof.aperture_fstop=STOPS[sid]
        d.dof.aperture_blades=8
        o=bpy.data.objects.new(name,d)
        sc.collection.objects.link(o)
        prev=None
        for f,pos,aim,dist in path:
            o.location=pos
            q=(Vector(aim)-Vector(pos)).to_track_quat('-Z','Y')
            prev=q.to_euler('XYZ',prev) if prev else q.to_euler('XYZ')
            o.rotation_euler=prev
            d.dof.focus_distance=dist
            if sid=='S3':
                d.dof.aperture_fstop={1:5.6,60:9.,120:11.}[f]
                d.dof.keyframe_insert(data_path='aperture_fstop',frame=f)
            for p in ['location','rotation_euler']:
                o.keyframe_insert(data_path=p,frame=f)
            d.dof.keyframe_insert(data_path='focus_distance',frame=f)
        for block in [o,d]:
            for fc in block.animation_data.action.fcurves:
                for k in fc.keyframe_points:
                    k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
                if sid=='S1':
                    for k in fc.keyframe_points: k.interpolation='LINEAR'

def blockout(sc):
    groups={}
    for id in IDS:
        groups[id]=bpy.data.collections.new('PROXY_'+id)
        sc.collection.children.link(groups[id])
    mats={}
    def box(id,n,c,sz,h,glow=0,rz=0):
        key=(id,h,glow)
        if key not in mats:
            m=bpy.data.materials.new('PROXY_'+id+'_'+h)
            m.use_nodes=True
            m.diffuse_color=(*s.linear(h),1)
            bs=m.node_tree.nodes.get('Principled BSDF')
            bs.inputs['Base Color'].default_value=m.diffuse_color
            if glow:
                bs.inputs['Emission Color'].default_value=m.diffuse_color
                bs.inputs['Emission Strength'].default_value=glow
                m.cycles.emission_sampling='NONE'
            mats[key]=m
        name='PROXY_'+id+'_'+n
        v,f=s._cuboid((0,0,0),sz),s._FACES
        o=s._mesh(name,v,f,mats[key],c,(0,0,rz),col=groups[id])
        if glow: o.visible_shadow=False
        return o
    def lamp(id,n,c,watts,col,r):
        name='PROXY_'+id+'_LAMP_'+n
        d=bpy.data.lights.new(name,'POINT')
        d.energy=watts
        d.color=col
        d.shadow_soft_size=r
        o=bpy.data.objects.new(name,d)
        groups[id].objects.link(o)
        o.location=c
    tea,btl,red,ivory,metal,dark,honey=s.TEA,s.BOTTLE,s.SEAL,s.RICE,'#979797','#413837','#BB8852'
    box('ROOM','cement',(0,2.74,.06),(3.96,5.30,.12),'#65615A')
    box('ROOM','ceiling',(0,2.74,3.20),(3.96,5.30,.16),s.PLASTER)
    for a in [-1,1]:
        box('ROOM','side',(a*1.89,2.695,1.62),(.18,5.21,3),s.PLASTER)
        box('HATCH','pier',(a*1.65,0,1.56),(.66,.18,3.12),s.PLASTER)
        box('HATCH','jamb',(a*1.265,0,1.68),(.11,.22,1.54),btl)
    box('HATCH','spandrel',(0,0,2.785),(2.64,.18,.67),s.PLASTER)
    box('HATCH','head',(0,0,2.397),(2.42,.22,.106),btl)
    box('HATCH','base',(0,0,.425),(2.64,.18,.85),btl)
    box('HATCH','sill',SILL_POS,COUNTER,tea)
    box('HATCH','roof',(0,-.55,2.625),(3.6,1.31,.014),s.SLATE).rotation_euler.x=.145
    box('HATCH','sign',SIGN_POS,SIGN_SIZE,red)
    for i,(x,y,z) in enumerate((WEST,EAST)):
        box('HATCH','shade',(x,y,z+.068),(.32,.32,.06),btl)
        box('HATCH','crown',(x,y,z+.111),(.137,.137,.044),btl)
        box('HATCH','cord',(x,y,z+.27),(.01,.01,.39),dark)
        box('HATCH','bulb',(x,y,z),(.06,.06,.06),'#FFD68A',14)
        lamp('HATCH',str(i),(x,y,z),s.LAMP_WATTS[i],(1,.39+.06*i,.13),.035)
    for a in [-1,1]:
        box('HATCH','wire',(-1.44+a*.105,-.96,2.506),(.006,.006,.172),dark)
    for x0,x1 in [(-HALF_ROOM,DOOR_X[0]),(DOOR_X[1],HALF_ROOM)]:
        for z0,z1,h in [(FLOOR,1.05,'#274E47'),(1.05,CEILING,s.PLASTER)]:
            box('REAR','lime',((x0+x1)/2,5.39,(z0+z1)/2),(x1-x0,.18,z1-z0),h)
    box('REAR','head',(-.15,5.39,2.67),(1.08,.18,.90),s.PLASTER)
    box('REAR','hall floor',(-.15,5.98,.06),(2.8,1.18,.12),'#65615A')
    box('REAR','passage',(-.15,6.45,1.62),(2.8,.12,3.),tea)
    box('REAR','curtain',(-.38,5.25,1.17),(.61,.07,2.10),'#364947')
    box('REAR','curtain',(.245,5.25,1.17),(.29,.07,2.10),'#364947')
    lamp('REAR','passage',(-.16,5.77,1.95),18,(1,.57,.28),.17)
    box('REAR','wash',WASH_POS,WASH_SIZE,btl)
    box('REAR','shelves',LARDER_POS,LARDER_SIZE,tea)
    for i in range(4):
        box('REAR','shelf',(-1.216,4.695,.445+i*.485),(.90,.095,.038),dark)
        for j in range(5):
            h=.17+.039*((j*2+i)%4)
            box('REAR','store',(-1.555+.17*j,4.702,.464+i*.485+h/2),(.14,.11,h),[ivory,honey,btl,dark][(i+j)%4])
    box('FIRE','stove',(-.82,.58,.475),RANGE,'#67463B')
    box('FIRE','grate',(-.425,.58,.40),(.018,.30,.21),'#EB5928',2)
    lamp('FIRE','coal',COAL_LIGHT,5,(1,.14,.015),.10)
    # Several straight boxes around an opening let us check occlusion at a rim.
    def band(id,label,x,y,z,r,t,h,color,n=12):
        rad=r-t*.5
        for j in range(n):
            a=math.tau*j/n
            box(id,label,(x+rad*math.cos(a),y+rad*math.sin(a),z+.00006*(j%2)),
                (t,2*r*math.tan(math.pi/n),h),color,rz=a)
    for id,(x,y,z),scale in [('PASS',SMALL_POS,SMALL_SCALE),('FIRE',POT_POS,1.)]:
        band(id,'pot',x,y,z+.20*scale,.225*scale,.012*scale,.4*scale,metal)
        band(id,'smoke',x,y,z+.04*scale,.227*scale,.01*scale,.08*scale,dark)
        lvl=WATER_Z if id=='PASS' else STOCK_Z
        band(id,'liquid',x,y,lvl-.002,.215*scale,.102*scale,.004,'#CFA15D')
        box(id,'water',(x,y,lvl-.0025),(.244*scale,.244*scale,.004),'#CFA15D')
        for j in [-1,1]:
            box(id,'ear',(x+j*.253*scale,y,z+.31*scale),(.06*scale,.14*scale,.02*scale),dark)
    box('FIRE','flue',(-1.65,.64,1.68),(.196,.196,1.92),dark)
    box('FIRE','scuttle',(-1.43,.76,.34),(.40,.395,.44),dark)
    box('PASS','cloth',(-.45,-.13,.929),(.253,.17,.038),'#B5AF93',rz=.135)
    for x in [-1.16,-1.057]:
        box('PASS','jar',(x,-.239,.979),(.08,.085,.138),dark)
    for i in range(24):
        a=math.tau*i/24
        box('PASS','mark',(.18+.032*math.cos(a),-.29+.032*math.sin(a),.9103),(.005,.008,.0005),dark,rz=a)
    for id,(x,y,z),(w,l,h) in [('BAMBOO',RACK_POS,RACK_SIZE),('ELM',BENCH_POS,BENCH_SIZE)]:
        box(id,'top',(x,y,z+h-.075),(w,l,.15),tea)
        box(id,'shelf',(x,y,z+.17),(.86*w,l,.04),dark)
        for a in [-1,1]:
            for b in [-1,1]:
                box(id,'leg',(x+a*(w/2-.065),y+b*(l/2-.07),z+h/2-.075),(.073,.073,h-.15),dark)
    for i in range(3):
        band('BAMBOO','tier',-1.065,1.43,.915+.09*i,.195,.035,.087,honey)
    band('BAMBOO','lid',-1.065,1.43,1.166,.195,.086,.05,honey)
    box('BAMBOO','centre',(-1.065,1.43,1.165),(.231,.231,.05),honey)
    box('BAMBOO','handle',(-1.065,1.43,1.207),(.029,.10,.034),tea)
    box('BAMBOO','rail',(-1.24,1.51,1.92),(1.12,.024,.027),dark)
    box('BAMBOO','ladle',(-.68,1.51,1.655),(.02,.015,.53),metal)
    box('BAMBOO','cup',(-.68,1.51,1.452),(.128,.063,.124),metal)
    for y in [1.86,2.75]:
        box('BAMBOO','shelf',(-1.663,y,1.54),(.26,.86,.036),tea)
        for i in range(5):
            h=.13+.062*(i%3)
            box('BAMBOO','jar',(-1.644,y-.312+.153*i,1.558+h/2),(.115,.127,h),[btl,dark,ivory][i%3])
    box('ELM','cloth',(1.063,TOWEL_Y,.737),(.028,.305,.40),'#A6A596')
    box('ELM','onion basket',(*ONION_POS[:2],.987),(.298,.25,.10),honey)
    box('ELM','greens',(1.452,1.496,1.051),(.143,.37,.048),s.SHOOT,rz=-.32)
    box('ELM','peg board',(1.78,.865,1.622),(.039,1.39,.119),tea)
    box('ELM','shelf',(1.70,1.02,1.893),(.20,1.49,.044),tea)
    for i in range(6):
        h=.149+.055*(i%3)
        box('ELM','canisters',(1.692,.39+.223*i,1.915+h/2),(.155,.155,h),[ivory,dark,btl][i%3])
    box('ELM','tube',TUBE_POS,(.049,1.20,.05),'#FFFFDF',7)
    lamp('ELM','tube',(1.26,2.47,2.30),76,(1,.90,.64),.38)
    box('DIAL','press',CUPBOARD_POS,CUPBOARD_SIZE,tea)
    box('DIAL','shelf',(1.44,3.277,1.301),(.621,.17,.026),tea)
    box('DIAL','radio',(1.41,3.265,1.401),RADIO_SIZE,'#62312A')
    box('DIAL','tuner',(1.48,3.21,1.43),(.123,.007,.045),'#FFB346',1)
    box('DIAL','page',CALENDAR_POS,CALENDAR_SIZE,ivory)
    box('DIAL','binding',(1.44,3.325,1.941),(.283,.012,.038),red)
    # Red bars and a few grille slots for judging the size of the date and receiver.
    for x in [1.399,1.45,1.52]:
        box('DIAL','date',(x,3.326,1.76),(.014,.003,.135),red)
    for z in [1.693,1.76,1.827]:
        box('DIAL','date',(1.485,3.325,z),(.08,.003,.012),red)
    for j in range(7):
        box('DIAL','grille',(1.329,3.209,1.345+j*.018),(.115,.007,.008),dark)
    for x in [1.451,1.512]:
        box('DIAL','knob',(x,3.202,1.369),(.034,.026,.034),honey)
    def china(id,x,y,z):
        box(id,'foot',(x,y,z+.016),(.10,.10,.032),ivory)
        box(id,'body',(x,y,z+.045),(.16,.16,.034),ivory)
        box(id,'stripe',(x,y,z+.056),(.161,.161,.004),s.INK)
    for x,y,count in STACKS:
        for i in range(count): china('CHINA',x,y,.94+i*STACK_RISE)
    x,y,z=RINSED_POS
    box('RINSE','foot',(x,y,z+.009),(.082,.082,.018),ivory)
    band('RINSE','lower',x,y,z+.022,.063,.028,.022,ivory,16)
    band('RINSE','wall',x,y,z+.04,.073,.014,.023,ivory,16)
    band('RINSE','stripe',x,y,z+.053,.077,.007,.006,s.INK,16)
    band('RINSE','lip',x,y,z+.059,.080,.006,.006,ivory,16)
    box('RINSE','dish',(1.51,2.184,.957),(.177,.177,.034),'#AB7E70')
    box('FOLDS','board',BOARD_POS,BOARD_SIZE,'#B07E50')
    for j,(x,y,a) in enumerate(FOLDS):
        box('FOLDS','pinch',(x,y,FOLD_Z),(.024,.023,.021),'#EDC5A4',rz=a)
        box('FOLDS','tail',(x+.021*math.cos(a),y+.021*math.sin(a),.993+.0005*(j%3)),(.026,.029,.010),ivory,rz=a)
    road=box('STREET','flags',(0,-3.84,-.045),(24,7.68,.09),s.SLATE)
    road.active_material.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.126
    box('STREET','table',TEA_TABLE_POS,TEA_TABLE_SIZE,tea)
    box('STREET','lane',(3.3,2.75,-.045),(2.6,5.5,.09),s.SLATE)
    for i,(a,b) in enumerate(zip(BAY_EDGES,BAY_EDGES[1:])):
        x=(a+b)/2
        h=SHOP_HEIGHTS[i]
        box('SHOPS','house',(x,-9.60,h/2),(b-a,4,h),['#8A7B72','#756D61','#6A7877'][i%3])
        box('SHOPS','bay',(x,-7.57,1.24),(b-a-.38,.06,2.48),dark)
        if i!=4:
            color=['#FDCA83','#B1C7DC','#C1CDD2'][i%3]
            box('SHOPS','lit',(x+.22,-7.516,1.28),((b-a)*.50,.05,1.42),color,.72)
            box('SHOPS','mullion',(x+.11,-7.474,1.28),(.062,.04,1.42),dark)
        if i in [2,3]:
            lamp('SHOPS','arcade',(x,-7.26,2.18),42 if i==3 else 30,(1,.57,.32) if i==3 else (.78,.87,1),.42)
        box('SHOPS','awning',(x,-7.10,2.6),(b-a-.075,1.11,.11),btl if i%2 else dark)
        box('SHOPS','window',(x,-7.559,4.67),((b-a)*.67,.1,1.6),dark)
    # LIFE envelopes deliberately wire-only so builders see through to surfaces.
    for p,r,h in [(POT_RIM,.18,.78),(SMALL_RIM,.09,.55),(SEAM,.04,.32)]:
        z=p[2]
        ob=box('LIFE','steam',(p[0],p[1],z+h/2),(2*r,2*r,h),ivory)
        ob.display_type='WIRE'
        ob.hide_render=True

def build_base():
    sc=bpy.context.scene
    r=sc.render
    r.engine='CYCLES'
    r.resolution_x,r.resolution_y,r.resolution_percentage,r.fps=3840,2160,100,24
    r.compositor_device='CPU'
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.transparent_max_bounces=12
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    world=bpy.data.worlds.new('BASE_overcast')
    sc.world=world
    world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.34,.46,.75,1)
    bg.inputs[1].default_value=.39
    cameras(sc)
    blockout(sc)
    setup_shot('S1')
