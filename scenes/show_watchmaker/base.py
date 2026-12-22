"""Shared set survey for The watch left running. Metres. XY rectangles = (xmin,xmax,ymin,ymax).
Only the survey and cameras survive assembly. All stand-ins live in PROXY_<ID>.
"""
import math
import bpy
from mathutils import Vector

FPS, FRAMES, RES = 24, 120, (3840,2160)
FLOOR, CEILING = 0., 2.98
LEFT, RIGHT, BACK, FRONT = -2.40, 2.25, 1.04, -3.65
ROOM_XY = (LEFT, RIGHT, FRONT, BACK)
DOOR_Y, DOOR_X, DOOR_TOP = -2.45, (-1.373, .156), 2.29
# Wall zones meet edge to edge. Side storage stops before the returns.
WEST_XY = (LEFT,-1.41,-2.22,BACK)       # CASES
WEST_SHELF_EDGE = -1.82
LONGCASE_XY = (-1.95,-1.43,.59,.99)
EAST_XY = (1.44,RIGHT,-2.22,.54)        # ROOM
CLOCK_XY = (-1.41,.73,.56,BACK)
WINDOW_XY = (.73,RIGHT,.54,1.22)
WINDOW_X, WINDOW_Z, GLASS_Y = (.88,2.12), (.86,2.68), 1.105
MULLION_X, TRANSOM_Z = 1.325,2.32
STREET_Z, HOUSE_Y = -.62, 8.4
STREET_BULB = (2.83,3.15,2.05)
STREET_XY = (-3.0,9.0,1.22,12.0)
HOUSE_FRONTS = ((-3.0,2.1,8.65),(2.1,5.25,HOUSE_Y),(5.25,9.0,8.52)) # xmin,xmax,y
BICYCLE_PATH = ((.87,1.90,1.18),(2.68,2.14,1.13)) # LIFE source outside, no visible geometry
# A single flush work surface. Insets are cosmetic downwards into the top.
TOP, TOP_BOTTOM = .940,.878
ISLAND_XY = (-1.40,1.43,-1.43,.54)
BENCH_XY = (-1.20,1.20,-.43,.51)
MAT_XY = (-.44,.44,-.365,.24)
STOOL = (.55,-.815,.615)                 # centre of seat top
LATHE_XY = (-1.20,-.44,-.43,.51)         # IRON
RACK_XY = (-.44,.44,.24,.51)             # IRON
DOME_XY = (-.44,.12,.005,.24)
DOME = (-.282,.107,TOP)                  # centre at foot
DOME_RADIUS, DOME_HEIGHT = .089,.214
SMALL_DOME = (-.080,.145,TOP)
SMALL_RADIUS, SMALL_HEIGHT = .062,.151
PARTS_XY = (-.44,-.135,-.43,.005)
TOOLS_XY = (-.135,.44,-.43,.005)         # minus HEART_XY
HEART_XY = (-.127,.028,-.208,-.078)
HEART = (-.074,-.144,TOP)                # case centre on mat
CASE_RADIUS, MOVEMENT_Z = .031,.951
BALANCE = (-.084,-.148,.953)
PAPERS_XY = (.44,1.20,-.43,.51)
TEA_XY = (.12,.44,.005,.24)              # PAPERS
TEA = (.248,.100,TOP)
TEA_RIM = (TEA[0],TEA[1],1.022)
TEA_LEVEL = (TEA[0],TEA[1],1.0175)
CUP_RADIUS, SAUCER_RADIUS = .046,.078
HOOK = (-.332,.085,CEILING)
SHADE = (HOOK[0],HOOK[1],1.595)          # open lower rim at rest
BULB = (HOOK[0],HOOK[1],1.628)
SHADE_RADIUS, SHADE_HEIGHT, SWING = .218,.158,.042  # last = max lateral swing, metres
MOTH = (-.180,-.055,1.490)
REGULATOR_PERIOD, REGULATOR_CROSS = 42, 6    # main left bob crosses centre at f6 then every 21
BEAT_ZERO = 1                             # first lever impulse
BEAT_FRAMES = 6                         # HEART half swing / beat, four beats per second
DUST_BOX = ((-.62,-.39,1.055),(.52,.38,1.525))
# Each camera has (lens mm, start position, end position, start aim, end aim).
CAM_PATHS = {
    'S1':(25.5,(-1.025,-3.51,1.615),(-.655,-3.185,1.548),(.015,.02,1.161),(-.020,.05,1.205)),
    'S2':(40,(.335,-.898,1.462),(.215,-.842,1.425),(-.030,-.06,1.012),(-.006,-.073,1.027)),
    'S3':(120,(-.133,-.292,1.174),(-.127,-.289,1.171),(-.073,-.145,.951),(-.074,-.145,.951))
}
SUBJECTS={'S1':(0,.04,1.21),'S2':(*HEART[:2],MOVEMENT_Z),'S3':(*HEART[:2],MOVEMENT_Z)}

def setup_shot(shot_id):
    sc = bpy.context.scene
    sc.camera = bpy.data.objects['CAM_'+shot_id]
    sc.frame_start, sc.frame_end = 1, FRAMES

def _cameras(sc):
    for sid,(lens,p,q,a,b) in CAM_PATHS.items():
        name='CAM_'+sid
        data=bpy.data.cameras.new(name)
        data.lens=lens
        data.sensor_width=36
        data.sensor_fit='HORIZONTAL'
        data.clip_start=.001 if sid=='S3' else .012
        data.clip_end=100
        data.dof.focus_distance=((Vector(p)+Vector(q))*.5-Vector(SUBJECTS[sid])).length
        ob=bpy.data.objects.new(name,data)
        sc.collection.objects.link(ob)
        for f,pos,aim in [(1,p,a),(120,q,b)]:
            ob.location=pos
            ob.rotation_euler=(Vector(aim)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_euler',frame=f)
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation='LINEAR'
    setup_shot('S1')
    sc.frame_set(1)

# Simple proxy geometry. Colours are linear.
def _blockout(sc):
    def group(rid):
        nonlocal col
        col=bpy.data.collections.new('PROXY_'+rid)
        sc.collection.children.link(col)
    col=None
    mats={}
    def paint(n,c,emit=0,alpha=1):
        m=bpy.data.materials.new('PROXY_'+n)
        mats[n]=m
        m.use_nodes=True
        s=m.node_tree.nodes.get('Principled BSDF')
        s.inputs['Base Color'].default_value=(*c,1)
        s.inputs['Roughness'].default_value=.43
        if n in {'brass','silver','gold','steel','ruby','blued'}:
            s.inputs['Metallic'].default_value=.75 if n!='ruby' else .18
            s.inputs['Roughness'].default_value=.30 if n!='ruby' else .15
        s.inputs['Alpha'].default_value=alpha
        if emit:
            s.inputs['Emission Color'].default_value=(*c,1)
            s.inputs['Emission Strength'].default_value=emit
        return n
    oak=paint('oak',(.23,.119,.062))
    mah=paint('mahogany',(.118,.044,.027))
    dark=paint('ebony',(.039,.026,.025))
    steel=paint('steel',(.18,.20,.204))
    cream=paint('ivory',(.77,.684,.49))
    china=paint('china',(.84,.82,.72))
    brass=paint('brass',(.56,.309,.082))
    gold=paint('gold',(.855,.58,.172))
    silver=paint('silver',(.57,.59,.57))
    mat=paint('felt',(.075,.168,.125))
    plaster=paint('plaster',(.45,.385,.298))
    pane=paint('glass',(.68,.84,.93),0,.075)
    blue=paint('cobalt',(.05,.11,.42))
    red=paint('red',(.63,.05,.025))
    ruby=paint('ruby',(.47,.012,.048))
    blued=paint('blued',(.035,.075,.175))
    jade=paint('jade',(.024,.31,.105),.58)
    hot=paint('tungsten',(1,.68,.34),5)
    distant=paint('curtains',(.60,.44,.28),.80)
    sky=paint('slate',(.14,.19,.25),.42)
    mist=paint('vapour',(.8,.78,.72),.34,.14)
    def shape(tag,pt,dim,m,steps=4,rot=(0,0,0),taper=1):
        name=col.name+'_'+tag
        me=bpy.data.meshes.new(name)
        verts=[]
        for z,r in [(-.5,1),(.5,taper)]:
            for i in range(steps):
                t=math.tau*(i+.5)/steps
                u=(.5 if steps!=4 else .5**.5)*r
                verts.append((u*math.cos(t)*dim[0],u*math.sin(t)*dim[1],z*dim[2]))
        faces=[tuple(range(steps-1,-1,-1)),tuple(range(steps,2*steps))]
        faces.extend((i,(i+1)%steps,(i+1)%steps+steps,i+steps) for i in range(steps))
        me.from_pydata(verts,[],faces)
        me.materials.append(mats[m])
        ob=bpy.data.objects.new(name,me)
        col.objects.link(ob)
        ob.location=pt
        ob.rotation_euler=rot
        # Only profile the reflective mockups so the look team can test actual highlights.
        if m in {brass,gold,silver,steel,blued,ruby}:
            bevel=ob.modifiers.new('edge','BEVEL')
            bevel.width=min(min(dim)*.135, .0017)
            bevel.segments=2
            bevel.harden_normals=True
        return ob
    def box(tag,x,y,z,w,d,h,m,r=0):
        return shape(tag,(x,y,z),(w,d,h),m,rot=(0,0,r))
    def slab(tag,xy,z0,z1,m):
        a,b,c,d=xy
        return box(tag,(a+b)/2,(c+d)/2,(z0+z1)/2,b-a,d-c,z1-z0,m)
    def disk(tag,x,y,z,r,h,m,wall=False,taper=1):
        return shape(tag,(x,y,z),(2*r,2*r,h),m,48,(math.pi/2 if wall else 0,0,0),taper)
    def light(tag,pt,energy,color,size,kind='AREA'):
        name=col.name+'_LAMP_'+tag
        l=bpy.data.lights.new(name,kind)
        l.energy,l.color=energy,color
        if kind=='AREA':
            l.shape='DISK'
            l.size=size
        else: l.shadow_soft_size=size
        ob=bpy.data.objects.new(name,l)
        ob.location=pt
        col.objects.link(ob)
    def swing(tag,items,origin,axis,amp,period,phase,step=2):
        # Illustrative pacing for the light and sound passes. Each pivot leaves with its proxy.
        pivot=bpy.data.objects.new(col.name+'_'+tag,None)
        col.objects.link(pivot)
        pivot.location=origin
        for part in items:
            part.parent=pivot
            part.location-=Vector(origin)
        for frame in range(-step,FRAMES+step+1,step):
            pivot.rotation_euler[axis]=amp*math.sin((frame-phase)*math.tau/period)
            pivot.keyframe_insert('rotation_euler',index=axis,frame=frame)
    group('ROOM')
    slab('floor',ROOM_XY,-.12,0,oak)
    slab('ceiling',ROOM_XY,CEILING,CEILING+.12,plaster)
    for x in [LEFT-.065,RIGHT+.065]:
        slab('side',(x-.065,x+.065,FRONT,1.22),FLOOR,CEILING,plaster)
    slab('rear',(LEFT,.73,BACK,1.22),0,CEILING,plaster)
    for a,b in [(LEFT,DOOR_X[0]),(DOOR_X[1],RIGHT)]:
        slab('jamb',(a,b,DOOR_Y-.06,DOOR_Y+.06),0,2.29,mah)
    slab('lintel',(LEFT,RIGHT,DOOR_Y-.06,DOOR_Y+.06),DOOR_TOP,CEILING,mah)
    slab('sideboard', (1.63,RIGHT,-1.17,.49),0,.86,mah)
    box('pinboard',2.209,-.53,1.61,.076,1.87,1.08,oak)
    for i,y in enumerate([-.85,-.53,-.21,.13,.32]):
        box('print',2.16,y,1.57+.23*math.sin(i*3.75),.024,.226,.34,cream)
    for y in [-.93,-.68,-.43,-.15,.15,.35]:
        box('tin',1.95,y,1.005,.21,.18,.29,steel)
    group('CASES')
    slab('cupboard',(LEFT,-2.17,-1.78,.59),0,2.57,mah)
    for j in range(6):
        box('shelf',WEST_SHELF_EDGE-.21,-.56,.50+.33*j,.42,2.33,.05,oak)
        for k in range(8):
            h=.164+.09*(.5+.5*math.sin(5*j+13*k))
            box('carton',-1.99,-1.56+k*.28,.525+.33*j+h/2,.255,.217,h,
                [cream,steel,oak][(k+j)%3],.12*math.cos(5*j+8*k))
    def dial(x,y,z,r,m,angle):
        disk('case',x,y,z,r,.095,m,True)
        disk('face',x,y-.052,z,r*.847,.012,cream,True)
        minute=45+round(7*math.sin(angle*2.4))
        for a,b in [(math.tau*(11+minute/60)/12,.5),(math.tau*minute/60,.74)]:
            shape('hand',(x+b*r*.5*math.sin(a),y-.063,z+b*r*.5*math.cos(a)),(.011,.008,r*b),dark,rot=(0,a,0))
        # Put the second hand's origin at the dial centre.
        second=box('seconds',x,y-.070,z,.019*r,.004,.88*r,red)
        for v in second.data.vertices:
            v.co.z+=.325*r
        for frame in range(-12,149,24):
            second.rotation_euler.y=angle+math.tau*frame/1440
            second.keyframe_insert('rotation_euler',index=1,frame=frame)
        for fc in second.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation='CONSTANT'
    slab('longcase',LONGCASE_XY,0,2.41,mah)
    dial(-1.69,.56,2.03,.216,dark,1.7)
    rod=box('rod',-1.69,.549,1.455,.018,.02,.95,brass)
    bob=disk('weight',-1.69,.53,.98,.148,.04,brass,True)
    swing('pendulum',[rod,bob],(-1.69,.549,1.93),1,.094,47,14)
    group('CLOCKS')
    slab('credenza',(-1.41,.73,.62,1.03),0,1.10,oak)
    for i,(x,w,z,h,c) in enumerate([(-1.14,.455,1.876,1.372,mah),(.464,.44,1.88,1.155,oak),(-.628,.39,1.556,.781,dark)]):
        box('regulator',x,.892,z,w,.29,h,c)
        dial(x,.726,z+h/2-w*.55,w*.452,brass,i+1.26)
        ztop=z+h/2-w*.55
        zlow=z-h*.31
        rod=box('rod',x,.705,(ztop+zlow)/2,.015,.025,ztop-zlow,brass)
        bob=disk('bob',x,.70,zlow,w*.22,.033,gold,True)
        swing('pendulum',[rod,bob],(x,.705,ztop),1,(.10,.13,.16)[i],
              (REGULATOR_PERIOD,40,31)[i],(REGULATOR_CROSS,13,2)[i])
    for i,(x,z,r) in enumerate([(-.467,2.322,.358),(.109,1.502,.103),(.073,2.12,.163),(.162,2.571,.164),(.07,1.26,.128),(-.867,2.712,.124),(-.33,1.236,.108),(.526,2.689,.177)]):
        dial(x,.943,z,r,[mah,oak,dark][i%3],i+.3)
    group('WINDOW')
    for a,b in [(.73,.88),(2.12,RIGHT)]:
        slab('pier',(a,b,BACK,1.22),0,CEILING,plaster)
    for a,b in [(0,.86),(2.68,CEILING)]:
        slab('reveal',(.88,2.12,BACK,1.22),a,b,plaster)
    box('pane',1.5,GLASS_Y,1.77,1.24,.01,1.82,pane)
    for x in [.915,MULLION_X,2.085]:
        box('stile',x,1.059,1.77,.062,.12,1.82,mah)
    for z in [.902,TRANSOM_Z,2.642]:
        box('rail',1.5,1.043,z,1.24,.13,.07,mah)
    box('sill',1.49,.945,.86,1.461,.38,.063,oak)
    box('curtain',1.957,.80,1.84,.307,.116,1.946,cream)
    for i in range(16):
        box('fin',.88+i*.078,.818,.433,.069,.212,.632,steel)
    group('STREET')
    slab('road',STREET_XY,-.82,STREET_Z,steel)
    for i,(a,b,front) in enumerate(HOUSE_FRONTS):
        slab('house',(a,b,front,12),STREET_Z,9.9-i*.43,sky)
        for x in [a+.25*(b-a),a+.74*(b-a)]:
            for z in [.9,3.7,6.5]:
                box('window',x,front-.049,z,.781,.104,1.58,distant if 3<x<5 and z>2 else dark)
    x,y,z=STREET_BULB
    disk('post',x,y,(STREET_Z+z-.218)*.5,.048,z-.218-STREET_Z,dark)
    disk('lantern',x,y,z,.151,.446,hot,taper=1.30).visible_shadow=False
    disk('hat',x,y,z+.318,.249,.19,dark,taper=.23)
    light('Lantern',STREET_BULB,65,(1,.71,.46),.24,'POINT')
    group('BENCH')
    slab('bench',BENCH_XY,TOP_BOTTOM,TOP-.002,oak)
    l,r,f,b=BENCH_XY
    ml,mr,mf,mb=MAT_XY
    for span in ((l,ml,f,b),(mr,r,f,b),(ml,mr,f,mf),(ml,mr,mb,b)):
        slab('top',span,TOP-.002,TOP,oak)
    slab('mat',MAT_XY,TOP-.002,TOP,mat)
    for x in [-.905,.895]:
        box('drawer unit',x,.056,.44,.475,.814,.878,mah)
        for i in range(5):
            box('drawer',x,-.361,.182+.151*i,.428,.054,.137,oak)
            box('pull',x,-.401,.182+.151*i,.13,.03,.026,brass)
    box('apron',0,-.332,.813,1.37,.087,.132,mah)
    x,y,z=STOOL
    disk('seat',x,y,z-.034,.183,.068,blue)
    disk('pedestal',x,y,.275,.038,.550,steel)
    disk('foot',x,y,.03,.23,.06,dark)
    group('LAMP')
    x,y,z=SHADE
    disk('flex',x,y,(z+CEILING)/2,.006,CEILING-z,dark)
    disk('shade',x,y,z+SHADE_HEIGHT/2,SHADE_RADIUS,SHADE_HEIGHT,jade,taper=.37)
    disk('cap',x,y,z+.204,.059,.092,brass)
    disk('diffuser',x,y,z-.004,.204,.009,hot)
    light('Key',(x,y,z-.015),22,(1,.706,.426),.30)
    light('Spill',(x,y-.048,z-.055),9,(1,.762,.49),.148,'POINT')
    swing('Pivot',list(col.objects),HOOK,1,SWING/(CEILING-z),57,60,3)
    group('IRON')
    box('lathe bed',-.858,.141,1.001,.598,.230,.122,steel)
    box('headstock',-1.022,.169,1.153,.184,.21,.199,dark)
    box('tailstock',-.650,.169,1.130,.116,.14,.157,steel)
    box('spindle',-.841,.137,1.178,.466,.052,.054,silver)
    box('stake',-.585,-.175,1.038,.144,.165,.196,mah)
    for i in range(7):
        disk('punch',-.643+.019*i,-.168,1.163,.006,.077,steel)
    slab('rack',(-.44,.44,.314,.485),TOP,1.112,mah)
    for i in range(16):
        h=.066+.030*math.sin(i*1.94)
        box('box',-.40+.053*i,.394,1.112+h/2,.048,.134,h,[cream,oak,brass][i%3],.09*math.cos(i*2.34))
    group('DOME')
    for i,((x,y,z),r,h) in enumerate([(DOME,DOME_RADIUS,DOME_HEIGHT),(SMALL_DOME,SMALL_RADIUS,SMALL_HEIGHT)]):
        disk('plinth',x,y,z+.011,r,.022,mah)
        disk('bell',x,y,z+h*.55,r*.94,h*.88,pane,taper=.83)
        box('engine',x,y,z+.022+h*.325,r*1.06,.032,h*.65,brass)
        disk('balance',x,y-.023,z+h*.596,r*.44,.015,gold,True)
        disk('train',x+.013,y-.023,z+h*.324,r*.28,.015,steel,True)
        disk('knob',x,y,z+h-.005,.012,.01,brass)
        arm=box('arm',x,y-.032,z+h*.596,.71*r,.003,.055*r,dark)
        swing('oscillator',[arm],tuple(arm.location),1,1.3,15-4*i,3+2*i,1)
    group('PARTS')
    box('tray',-.306,-.092,.955,.235,.155,.030,mah,-.056)
    for i in range(4):
        for j in range(3):
            disk('spares',-.385+.053*i,-.137+.046*j,.975,.016,.01,[brass,silver][(i+j)%2])
    for x,y,r in [(-.345,-.262,.037),(-.217,-.238,.025),(-.176,-.065,.022)]:
        disk('movement',x,y,.948,r,.016,silver)
        disk('watch',x,y,.958,.9*r,.004,brass)
    box('strap',-.283,-.327,.945,.196,.025,.01,dark,.37)
    group('TOOLS')
    disk('loupe',.104,-.103,.971,.024,.062,dark,taper=.72)
    disk('lens',.104,-.103,1.002,.014,.004,steel)
    for i in range(4):
        box('driver',.218+i*.022,-.135+i*.009,.947,.012,.192,.014,[red,dark,steel,brass][i],-.503)
    box('tweezers',-.033,-.252,.944,.171,.011,.008,silver,.248)
    box('jig',.046,-.029,.956,.103,.047,.032,steel,-.054)
    box('ticket',.118,-.241,.9404,.095,.061,.0008,cream,-.41)
    for i in range(5):
        disk('oiler',.302+i*.024,-.025,.971,.009,.062,[red,brass][i%2])
    group('PAPERS')
    x,y,z=TEA
    disk('saucer',x,y,z+.006,SAUCER_RADIUS,.012,cream)
    disk('cup',x,y,z+.046,CUP_RADIUS*.72,.071,china,taper=1.39)
    disk('tea',x,y,TEA_RIM[2]+.0001,.041,.001,mah)
    box('handle',x+.052,y,z+.048,.033,.012,.042,china)
    for i in range(4):
        box('envelope',.564+i*.13,-.131+.055*i,.944+i*.006,.217,.122,.008,cream,-.224+.18*i)
    box('books',.939,.251,1.043,.43,.33,.206,mah,-.068)
    group('HEART')
    x,y,z=HEART
    disk('lid',x+.063,y,z+.002,.0305,.004,silver)
    disk('lid inset',x+.063,y,z+.004,.028,.0004,cream)
    disk('case',x,y,z+.005,CASE_RADIUS,.010,silver)
    box('hinge',x+.031,y,z+.003,.004,.015,.004,silver)
    disk('plate',x,y,z+.01025,.0278,.0005,brass)
    disk('bridge',x+.010,y+.002,.951,.0145,.001,gold)
    disk('crown',x,y+.035,.946,.004,.009,brass,True)
    for dx,dy,r in [(.004,.014,.0075),(.014,-.009,.0083),(-.009,.017,.0055)]:
        disk('train',x+dx,y+dy,.9518,r,.0009,steel)
        disk('shaft',x+dx,y+dy,.9511,r*.12,.0014,brass)
        disk('axle',x+dx,y+dy,.9526,r*.24,.0009,blued)
        box('slot',x+dx,y+dy,.95305,r*.39,.00032,.00008,dark,dx*127)
    a,b,c=BALANCE
    disk('pivot',a,b,.9515,.0018,.0021,brass)
    disk('balance',a,b,c,.0119,.001,gold)
    disk('coil',a,b,c+.0006,.0088,.0005,dark)
    arms=[]
    for ang in (0,2.094,4.189):
        arms.append(box('spoke',a+.005*math.cos(ang),b+.005*math.sin(ang),c+.001,.011,.0012,.0004,brass,ang))
    swing('rock',arms,BALANCE,2,1.37,2*BEAT_FRAMES,BEAT_ZERO,1)
    for dx,dy,level in [(-.010,-.004,.95415),(.016,.007,.9515),(-.020,.011,.9505),(.002,-.021,.9505)]:
        disk('mount',x+dx,y+dy,level+.0004,.00225,.0008,gold)
        disk('ruby',x+dx,y+dy,level+.0009,.00136,.0006,ruby)
    group('LIFE')
    x,y,z=TEA_RIM
    for i in range(6):
        disk('steam',x+.009*math.sin(i*1.7),y,z+.018+.036*i,.017+.002*i,.036,mist,taper=.87)
    box('moth',*MOTH,.031,.010,.014,cream,.48)
    sc.frame_set(sc.frame_current)

def build_base():
    sc=bpy.context.scene
    sc.unit_settings.system='METRIC'
    sc.unit_settings.scale_length=1
    r=sc.render
    r.engine='CYCLES'
    sc.cycles.device='GPU'
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    r.resolution_x,r.resolution_y=RES
    r.resolution_percentage=100
    r.fps=FPS
    r.fps_base=1
    r.compositor_device='CPU'
    sc.view_settings.view_transform='AgX'
    world=sc.world=bpy.data.worlds.new('BASE_Sky')
    world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.63,.76,1.,1.)
    bg.inputs['Strength'].default_value=1.25
    _cameras(sc)
    _blockout(sc)
