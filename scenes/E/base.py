"""E | The size of home. All distances in metres, all dates July 1969.
One window at the origin in cabin coordinates. The hull is the camera
mount. A return means a new spacecraft attitude, never a zoom. See CONTRACT.md.
"""
import math
from math import sin, cos, radians, pi
import bpy
from mathutils import Quaternion, Vector
import shared

# Shared insert, as seen from cabin. Y positive out through glass.
PORT=(0.,0.,0.)
CLEAR_D=shared.CSM_HATCH_WINDOW
CLEAR_R=CLEAR_D/2
PANE_Y=(-.031,0.,.039)
PANE_R=.118
# Effective reflectance of the coated interfaces in the shared straight
# transmission model. Starting values for glass and reflected source tests.
PANE_FRESNEL=(1.33,1.245,1.135)
PANE_ROUGH=(.024,.029,.040)
DOOR_Y=-.026
DOOR_WH=(.92,.94)
REVEAL_R=.171
FLANGE_R=.181
BOLT_R=.142
BOLT_Y=-.068
BOLT_D=.0098
BOLT_ANGLES=tuple(7.5+15*i for i in range(24))
HEEL_R=.171
RIB_X=.235
RIB_Y=-.068
RIB_BOLTS=tuple(i*.095-.29 for i in range(7))
CLAMP_X=.129
CLAMP_Z=.145
CLAMP_TIP_Y=-.0845
TURN_POS=(.150,-.038,-.135)
TURN_ROT=(0.,-.28,0.)
TURN_SIZE=(.079,.018,.021)
TURN_CENTER=(.15,-.084,-.135)
# Secondary fittings are reconstructed around these insert datums.
PAGE_PIN=(-.234,-.0725,.090)
PAGE_CENTER=(-.216,-.094,.018)
PAGE_SIZE=(.136,.004,.183)
PAGE_ROT=(.082,.081,-.128)
LINE_PIN=(CLAMP_X,CLAMP_TIP_Y,CLAMP_Z)
LINE_PATH=(LINE_PIN,(.136,-.098,.128),(.139,-.110,.101),(.115,-.117,.069),
           (.079,-.117,.044),(.064,-.114,.016),(.058,-.109,-.014))
LINE_WIDTH=.0052
# Reflection in the lower right of the bore. Back wall faces +Y.
RETURN_SCREW=(.116,-.684,-.038)
GLINT_D=.0056
RETURN_SLOT=(.156,-.688,-.020)
RETURN_SIZE=(.010,.002,.078)
RETURN_ANGLE=-.32
LEAK_POS=(.355,-.225,.104)
LEAK_AIM=(.105,-.055,-.072)
LEAK_SIZE=(.175,.046)
LEAK_W=.306
BOUNCE_POS=(-.375,-.39,.298)
BOUNCE_W=.167
BOUNCE_SIZE=.245

FPS=24
GATE=36.
LENS=38.
TAKES={'S1':70,'S2':141,'S3':70,'S4':70}
FIRST={'S1':2109,'S2':2179,'S3':2320,'S4':2390}
# Fixed mounting holes, from eye to aim. Focus is separate from framing.
# .53 puts the lens .499 back from the inside pane.
PATHS={
    'S1':((.062,-.376,-.070),(.062,0.,-.070)),
    'S2':((-.038,-.530,-.008),(-.049,0.,-.009)),
    'S3':((.006,-.356,.011),(-.016,0.,.006)),
    'S4':((.065,-.234,-.058),(.054,0.,-.055))}
SUBJECT={'S1':(-.028,0.,-.041),'S2':(.008,0.,.006),
         'S3':(.003,0.,.011),'S4':(.029,0.,-.046)}
ZONES={'S1':((.027,-.399,-.085),(.082,-.34,-.044)),
       'S2':((-.085,-.625,-.036),(.003,-.47,.022)),
       'S3':((-.019,-.399,-.021),(.064,-.323,.046)),
       'S4':((.026,-.263,-.080),(.093,-.218,-.028))}
# Registered returns on beat three. No live interpolation between epochs.
CUTS={'S1':((1,'E23'),(36,'E8')), 'S2':((1,'E24'),),
      'S3':((1,'M88'),(36,'M13')), 'S4':((1,'M45'),(36,'M98'))}
ARCS={'E23':23.,'E8':8.,'E24':2.4,'M88':8.8,'M13':13.,'M45':45.,'M98':98.}
GET={'E23':'004:17','E8':'intermediate coast','E24':'048:33',
     'M88':'071:34','M13':'073:06','M45':'075:15','M98':'075:41'}
EARTH_R=shared.EARTH_R
MOON_R=shared.MOON_R
PTC_DEG_S=.3
AXIS=(0.,sin(shared.CSM_HATCH_ANGLE),cos(shared.CSM_HATCH_ANGLE))
CORONA_RANGE=350000000.
SUN_D=.525
SUN_W=3.72
# Sun normal and observer-facing cartographic centre. Geographic north
# projected to the left in AS11-36-5376. Intermediate attitudes inferred.
GEO={'E23':(21.,-88.,(-.36,0.,.93)), 'E8':(15.,-147.,(-.83,0.,.56)),
     'E24':(9.,18.,(-1.,0.,0.)), 'M88':(4.,37.,(0.,0.,1.)),
     'M13':(4.,41.,(0.,0.,1.)), 'M45':(3.,66.,(.93,0.,.36)),
     'M98':(2.,98.,(.93,0.,.36))}
def unit(xyz):
    return tuple(Vector(xyz).normalized())

def limb(ray,normal,diam,offset):
    """Sight a tangent point, knowing apparent diameter and Sun-centre separation."""
    t=Vector(ray).normalized()
    n=(Vector(normal)-t*t.dot(Vector(normal))).normalized()
    a=radians(diam*.5)
    b=radians(offset)-a
    return tuple(t*cos(a)-n*sin(a)),tuple(t*cos(b)+n*sin(b))

# Direction at mid-sample in each interval. Earth is bright below in E24.
DIR={'E23':unit((-.215,1.,-.061)), 'E8':unit((-.122,1.,.096)),
     'E24':unit((.086,1.,.026)), 'M88':unit((-.0595,1.,-.034)),
     'M13':unit((-.075,1.,-.032))}
SUN={'E23':unit((.205,-.88,.39)), 'E8':unit((-.64,-.76,.098)),
     'E24':unit((-.24,-.53,-.82)), 'M88':(0.,1.,0.),
     'M13':unit((-.159,1.,-.082))}
DIR['M45'],SUN['M45']=limb((-.172,1.,.025),(.27,0.,.966),45.,40.)
DIR['M98'],SUN['M98']=limb((-.10,1.,.067),(.36,0.,.933),98.,73.)
RANGE={key:(EARTH_R if key[0]=='E' else MOON_R)/sin(radians(arc*.5))
       for key,arc in ARCS.items()}
SPAN={key:(a,seq[j+1][0]-1 if j+1<len(seq) else TAKES[sid])
      for sid,seq in CUTS.items() for j,(a,key) in enumerate(seq)}
MID={key:(a+b)*.5 for key,(a,b) in SPAN.items()}

def roll(frame,zero=1.):
    return Quaternion(AXIS,-radians(PTC_DEG_S)*(frame-zero)/FPS)

def direction(key,frame):
    return roll(frame,MID[key]) @ Vector(DIR[key])

def center(key,frame):
    return direction(key,frame)*RANGE[key]

def sun_direction(key,frame):
    return roll(frame,MID[key]) @ Vector(SUN[key])

def _roll_shader(tree,key):
    # The air and lunar grazing correction evaluate solar incidence
    # explicitly in world space. Carry their Sun vectors with the lamp.
    for n in tree.nodes:
        if n.type!='VECT_MATH' or n.operation!='DOT_PRODUCT': continue
        sock=n.inputs[1]
        if sock.is_linked or (Vector(sock.default_value)-Vector(SUN[key])).length>.00001:
            continue
        for frame in (SPAN[key][0],MID[key],SPAN[key][1]):
            sock.default_value=sun_direction(key,frame)
            sock.keyframe_insert('default_value',frame=frame)
        interp(tree,(sock.path_from_id('default_value'),))

def interp(obj,paths,kind='LINEAR'):
    ad=obj.animation_data
    if ad and ad.action:
        for c in ad.action.fcurves:
            if c.data_path in paths:
                for k in c.keyframe_points: k.interpolation=kind

def epochs(root,*keys):
    """Call after parenting. setup_shot bakes render visibility on these objects."""
    for key in keys:
        if key not in ARCS: raise ValueError(key)
    for o in [root,*root.children_recursive]:
        o['coast_epochs']=' '.join(keys)
        o.cycles.use_motion_blur=False
    return root

def track(root,key,distance=None):
    """Absolute globe path, or a concentric optical layer at a specified range.
    Also tags the assembly for cuts. Additional surface animation goes on children.
    """
    for f in sorted({1,216,*SPAN[key],MID[key]}):
        root.location=direction(key,f)*(distance if distance is not None else RANGE[key])
        root.rotation_mode='QUATERNION'
        root.rotation_quaternion=roll(f,MID[key])
        for prop in ('location','rotation_quaternion'): root.keyframe_insert(prop,frame=f)
    interp(root,('location','rotation_quaternion'))
    return epochs(root,key)

def group(name):
    col=bpy.data.collections.get(name)
    if not col:
        col=bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col

def _move(o,col):
    if col not in o.users_collection: col.objects.link(o)
    for old in list(o.users_collection):
        if old!=col: old.objects.unlink(o)

# Split an unmodified shared insert at its mechanical interfaces. Each call
# produces an independent subset. None of its data is borrowed from proxies.
PARTS={
 'HATCH':('Door','Stiffener','Rib','Fastener','Clamp','Clamp boss','Head'),
 'RIM':('Deep reveal','Extrusion','Finger rub','Pressure seal','Retainer',
        'Bare lip','Inner baffle','Rubber land','Trace','Recess','Bolt',
        'Socket','Burnish','Heel'),
 'TURN':('Thumb turn','Pivot','Keeper','Witness','Fine wear'),
 'GLASS':('Pane 1','Pane 2','Pane 3')}
def insert(part,collection=None,proxy=False):
    """Return the requested portion of shared.columbia_window as a new root."""
    col=collection or group(part)
    prefix=('P_' if proxy else '')+part+'_Port'
    root=shared.columbia_window(prefix=prefix,location=PORT)
    children=list(root.children_recursive)
    _move(root,col)
    for ob in children:
        label=ob.name[len(prefix)+1:].split('.')[0]
        if label in PARTS[part]:
            _move(ob,col)
        else:
            bpy.data.objects.remove(ob,do_unlink=True)
    for db in (bpy.data.meshes,bpy.data.curves,bpy.data.materials):
        for data in list(db):
            if not data.users and data.name.startswith(prefix+'.'): db.remove(data)
    return root

def globe(key,collection=None,segments=256,relief=False,air_strength=1.,proxy=False):
    """A complete shared globe. Caller can refine the returned assembly.
    Share repeated maps within the same package, even across separate epochs.
    """
    isearth=key.startswith('E')
    name=('P_' if proxy else '')+('EARTH_' if isearth else 'MOON_')
    col=collection or group(name[:-1])
    p=name+key
    lat,lon,north=GEO[key]
    kw=dict(prefix=p,direction=DIR[key],distance_m=RANGE[key],north=north,
            lat_deg=lat,lon_deg=lon,segments=segments)
    if isearth:
        root=shared.earth(**kw,sun_dir=SUN[key],air_strength=air_strength)
    else:
        root=shared.moon(**kw,relief=relief)
    if not isearth and key in ('M45','M98'):
        lunar_response(root,key)
    elif not isearth and proxy:
        # Just detectable mottling on the upper part of the dark disc.
        m=root.children[0].data.materials[0]
        m.name=name+'EMIT_'+key+'_Earthlight'
        m.cycles.emission_sampling='NONE'
        nt=m.node_tree
        pb=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
        nt.links.new(pb.inputs['Base Color'].links[0].from_socket,pb.inputs['Emission Color'])
        v=nt.nodes.new('ShaderNodeVectorMath')
        v.operation='DOT_PRODUCT'
        v.inputs[1].default_value=(-.54,-.31,.783)
        nt.links.new(nt.nodes.new('ShaderNodeNewGeometry').outputs['Normal'],v.inputs[0])
        ramp=nt.nodes.new('ShaderNodeMapRange')
        ramp.inputs[1].default_value=.21
        ramp.inputs[2].default_value=.99
        ramp.inputs[4].default_value=.053
        nt.links.new(v.outputs[1],ramp.inputs[0])
        nt.links.new(ramp.outputs[0],pb.inputs['Emission Strength'])
    for o in (root,*root.children_recursive):
        _move(o,col)
        if o.type=='MESH' and o.name.startswith(p+'.Air'):
            o.data.materials[0].name=name+'EMIT_'+key+'_Atmosphere'
            _roll_shader(o.data.materials[0].node_tree,key)
    for im in list(bpy.data.images):
        if im.name.startswith(p+'.'):
            label=name+im.name[len(p)+1:]
            old=bpy.data.images.get(label)
            if old and old!=im:
                im.user_remap(old)
                bpy.data.images.remove(im)
            else: im.name=label
    return track(root,key)

def lunar_response(root,key):
    # Lommel-Seeliger disc correction on the shared diffuse rock shader.
    # Brightens the grazing edge, keeps a hard occluded terminator.
    m=next(o for o in root.children if o.type=='MESH').data.materials[0]
    nt=m.node_tree
    pb=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    def calc(op,left,right,x,y):
        n=nt.nodes.new('ShaderNodeVectorMath' if op in ('DOT_PRODUCT','SCALE') else 'ShaderNodeMath')
        n.operation=op
        n.location=(x,y)
        for slot,val in [(0,left),(3 if op=='SCALE' else 1,right)]:
            if isinstance(val,bpy.types.NodeSocket): nt.links.new(val,n.inputs[slot])
            else: n.inputs[slot].default_value=val
        return n.outputs[1 if op=='DOT_PRODUCT' else 0]
    geom=nt.nodes.new('ShaderNodeNewGeometry')
    geom.location=(-900,930)
    N=geom.outputs['Normal']
    i=calc('DOT_PRODUCT',N,SUN[key],-650,930)
    e=calc('DOT_PRODUCT',N,geom.outputs['Incoming'],-650,690)
    den=calc('ADD',i,e,-430,920)
    w=calc('DIVIDE',2.,calc('MAXIMUM',.20,den,-240,920),-50,920)
    link=pb.inputs['Base Color'].links[0].from_socket
    nt.links.new(calc('SCALE',link,w,170,680),pb.inputs['Base Color'])
    _roll_shader(nt,key)

def _select(scene,sid):
    # Each setup overwrites every cut, even on the long unbroken hold.
    edits=sorted(set(f for s in CUTS.values() for f,key in s))
    seq=[(f,next(k for i,k in reversed(CUTS[sid]) if i<=f)) for f in edits]
    for ob in bpy.data.objects:
        if 'coast_epochs' not in ob: continue
        mask=ob['coast_epochs'].split()
        for f,key in seq:
            hide=key not in mask
            for attr in ('hide_render','hide_viewport'):
                setattr(ob,attr,hide)
                ob.keyframe_insert(attr,frame=f)
        interp(ob,('hide_render','hide_viewport'),'CONSTANT')
    sun=bpy.data.objects.get('BASE_LAMP_Sun')
    if sun:
        pkg='EARTH' if seq[0][1].startswith('E') else 'MOON'
        sun.light_linking.receiver_collection=(bpy.data.collections.get(pkg) or
                                               bpy.data.collections.get('PROXY_'+pkg))
        sun.rotation_mode='QUATERNION'
        sun.cycles.use_motion_blur=False
        # Use the same evaluation times on every install so a later call
        # cannot inherit keys from another take. No interpolation across cuts.
        knots=sorted({t for code in ARCS for t in (*SPAN[code],MID[code])})
        for f in knots:
            key=next(k for i,k in reversed(seq) if i<=f)
            # Rotate a single orientation per epoch to keep the quaternion
            # on the same branch through the centred eclipse.
            sun.rotation_quaternion=roll(f,MID[key]) @ Vector(SUN[key]).to_track_quat('Z','Y')
            sun.keyframe_insert('rotation_quaternion',frame=f)
        holds={i-1 for i,k in CUTS[sid][1:]}
        for curve in sun.animation_data.action.fcurves:
            if curve.data_path=='rotation_quaternion':
                for p in curve.keyframe_points:
                    p.interpolation='CONSTANT' if p.co.x in holds else 'LINEAR'

def _discard_unused():
    # When a real package has replaced its proxy, discard the orphaned proxy
    # data before the farm packs the file (particularly duplicate 8K maps).
    for pool in (bpy.data.meshes,bpy.data.curves,bpy.data.materials,
                 bpy.data.images,bpy.data.actions):
        for block in list(pool):
            if not block.users and block.name.startswith('P_'):
                pool.remove(block)

def setup_shot(shot_id):
    scene=bpy.context.scene
    scene.frame_start=1
    scene.frame_end=TAKES[shot_id]
    scene.camera=bpy.data.objects['CAM_'+shot_id]
    scene['coast_shot']=shot_id
    _discard_unused()
    _select(scene,shot_id)
    scene.frame_set(1)

def _camera(sid):
    data=bpy.data.cameras.new('CAM_'+sid)
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=GATE
    data.lens=LENS
    data.clip_start=.004
    data.clip_end=1.e9
    cam=bpy.data.objects.new('CAM_'+sid,data)
    group('BASE_Cameras').objects.link(cam)
    loc,aim=PATHS[sid]
    cam.location=loc
    cam.rotation_euler=(Vector(aim)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    # Pins in the cabin. Lock position and aim, even as PTC rolls the view.
    for f in (1,TAKES[sid]):
        for prop in ('location','rotation_euler'): cam.keyframe_insert(prop,frame=f)
    data.dof.use_dof=True
    data.dof.aperture_fstop={'S1':38.,'S2':32.,'S3':38.,'S4':42.}[sid]
    data.dof.aperture_blades=8
    # A small focus correction carries the eye from nearby hardware to infinity.
    # No camera drift. Keep the rim and the thumb turn registered exactly.
    focus={'S1':((1,.317),(9,.465),(19,1.6),(31,10.),(70,10.)),
           'S2':((1,12.),(141,12.)), 'S3':((1,10.),(70,10.)),
           'S4':((1,.166),(6,.179),(13,.39),(22,3.6),(31,12.),(70,12.))}
    for f,z in focus[sid]:
        data.dof.focus_distance=z
        data.dof.keyframe_insert('focus_distance',frame=f)
    return cam

def area(name,pos,aim,w,size,color):
    lamp=bpy.data.lights.new(name,'AREA')
    lamp.energy=w
    lamp.color=color
    if isinstance(size,tuple):
        lamp.shape='RECTANGLE'
        lamp.size,lamp.size_y=size
    else:
        lamp.shape='DISK'
        lamp.size=size
    obj=bpy.data.objects.new(name,lamp)
    group('BASE_Lights').objects.link(obj)
    obj.location=pos
    obj.rotation_euler=(Vector(aim)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    return obj

def _lights(scene):
    scene.world=bpy.data.worlds.new('BASE_Vacuum')
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(0,0,0,1)
    bg.inputs['Strength'].default_value=0.
    sun=bpy.data.lights.new('BASE_LAMP_Sun','SUN')
    sun.energy=SUN_W
    sun.angle=radians(SUN_D)
    sun.color=(1.,.958,.90)
    ob=bpy.data.objects.new(sun.name,sun)
    group('BASE_Lights').objects.link(ob)
    ob.location=(0.,-2.,3.)
    area('BASE_LAMP_Spill',LEAK_POS,LEAK_AIM,LEAK_W,LEAK_SIZE,(1.,.54,.25))
    area('BASE_LAMP_Liner',BOUNCE_POS,PORT,BOUNCE_W,BOUNCE_SIZE,(.73,.84,1.))

def _emitter(mat,rgb,strength):
    p=mat.node_tree.nodes.get('Principled BSDF')
    p.inputs['Emission Color'].default_value=(*rgb,1.)
    p.inputs['Emission Strength'].default_value=strength
    mat.cycles.emission_sampling='NONE'

def _proxies():
    for part in ('HATCH','RIM','TURN','GLASS'):
        root=insert(part,group('PROXY_'+part),proxy=True)
        if part=='GLASS':
            panes=sorted(root.children,key=lambda ob:ob.name)
            for i,ob in enumerate(panes):
                if i:
                    ob.data.materials[0]=ob.data.materials[0].copy()
                nodes=ob.data.materials[0].node_tree.nodes
                nodes['Principled BSDF'].inputs['Roughness'].default_value=PANE_ROUGH[i]
                next(n for n in nodes if n.type=='FRESNEL').inputs[0].default_value=PANE_FRESNEL[i]
    k=shared._Kit('P_LEAF')
    k.collection=group('PROXY_LEAF')
    m=k.mat('Card','A49E89')
    page=k.box('Checklist',PAGE_CENTER,PAGE_SIZE,m,None,PAGE_ROT,.0015)
    k.box('Index',(.068,0,.014),(.013,.003,.017),k.mat('Tab','9F4634'),page,bevel=.001)
    ink=k.mat('Ink','373A37')
    k.box('Elastic',(0,-.004,.054),(.14,.002,.012),k.mat('Webbing','383838'),page)
    clip=k.mat('Clip','606362',.6,.3)
    k.box('Clip',(-.019,-.006,.075),(.034,.009,.030),clip,page,bevel=.002)
    k.box('Clamp',(-.232,-.090,.092),(.016,.036,.014),clip,None,bevel=.0015)
    k.text('Heading','COAST',(.032,-.0024,.071),.008,ink,page)
    for j,word in enumerate(('ATTITUDE','ROLL','WINDOW','LIGHTS')):
        k.text('Heading',word,(.017,-.0024,.028-.019*j),.0045,ink,page)
        k.box('Rule',(0,-.00225,.021-.019*j),(.116,.0001,.00045),ink,page)
    for f,v in ((1,.082),(36,.139),(62,.065),(116,.14),(145,.084),(216,.113)):
        page.rotation_euler.x=v
        page.rotation_euler.y=v-.015
        page.keyframe_insert('rotation_euler',frame=f)
    k=shared._Kit('P_LIFE')
    k.collection=group('PROXY_LIFE')
    root=k.empty('Pin',LINE_PIN)
    # Round off the control polygon without changing either attachment or tip.
    pts=[Vector(pt)-Vector(LINE_PIN) for pt in LINE_PATH]
    for i in range(3):
        pts=[pts[0]]+[a.lerp(b,t) for a,b in zip(pts,pts[1:]) for t in (.25,.75)]+[pts[-1]]
    k.tube('Cord',pts,.45*LINE_WIDTH,k.mat('Web','8F8274'),root,res=2)
    k.box('End',pts[-1],(.0056,.0039,.011),k.mat('End','59554F'),root,(0,-.078,.52),.0012)
    for f,v in ((1,-.018),(42,.043),(91,-.060),(162,.028),(216,-.039)):
        root.rotation_euler.y=v
        root.keyframe_insert('rotation_euler',frame=f)
    k=shared._Kit('P_ECHO')
    k.collection=group('PROXY_ECHO')
    m=k.mat('EMIT_filament','111111')
    _emitter(m,(1.,.45,.177),1.04)
    slot=k.box('Return',RETURN_SLOT,RETURN_SIZE,m,None,(0,RETURN_ANGLE,0),.0006)
    for f in (1,216):
        slot.location=Vector(RETURN_SLOT)+Vector((.85*math.sin(radians(PTC_DEG_S)*(f-70)/FPS),0,0))
        slot.keyframe_insert('location',frame=f)
    interp(slot,('location',))
    m=k.mat('EMIT_Screw','666666')
    _emitter(m,(1.,.75,.47),1.)
    k.cyl('Screw',RETURN_SCREW,GLINT_D*.5,.001,m,None,(pi/2,0,0))
    glint=m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
    for f,value in ((1,.21),(46,.55),(76,.8),(89,3.8),(104,.45),(124,.12),(216,.3)):
        glint.default_value=value
        glint.keyframe_insert('default_value',frame=f)
    for part,keys in (('EARTH',('E23','E8','E24')),('MOON',('M88','M13','M45','M98'))):
        col=group('PROXY_'+part)
        for key in keys:
            near=key in ('M45','M98')
            globe(key,col,segments=448 if near else 224,relief=near,proxy=True)
    _fan_proxy()

def _fan_proxy():
    # Smooth short wedge of radiance behind each occulting sphere.
    k=shared._Kit('P_CORONA')
    k.collection=group('PROXY_CORONA')
    for key in ('M88','M13'):
        c=Vector(DIR[key])
        u=Vector(SUN[key])-c*c.dot(Vector(SUN[key]))
        u.normalize()
        v=c.cross(u)
        d=CORONA_RANGE
        r=d*math.tan(radians(ARCS[key]/2))
        root=k.empty(key)
        n,rings=128,40
        pts=[]; faces=[]; radiance=[]
        for i in range(rings+1):
            dr=i*.016-.028
            for j in range(n+1):
                a=(j/n-.5)*3.8
                pts.append(r*(1+dr)*(u*cos(a)+v*sin(a)))
                if i*j:
                    t=len(pts)-1
                    faces.append((t-n-2,t-n-1,t,t-1))
                wing=1+.22*a+.075*math.sin(6*a)
                radiance.append(math.exp(-max(0,dr)*10./wing-2.5*a*a))
        m=k.mat('EMIT_Fan'+key,'000000')
        m.cycles.emission_sampling='NONE'
        nt=m.node_tree
        attr=nt.nodes.new('ShaderNodeAttribute')
        attr.attribute_name='Radiance'
        light=nt.nodes.new('ShaderNodeEmission')
        nt.links.new(attr.outputs['Fac'],light.inputs['Color'])
        for f,w in zip(SPAN[key],(.42,.25) if key=='M88' else (.21,.34)):
            light.inputs[1].default_value=w
            light.inputs[1].keyframe_insert('default_value',frame=f)
        nt.links.new(light.outputs[0],nt.nodes.get('Material Output').inputs[0])
        obj=k.mesh(key+' fan',pts,faces,m,root)
        obj.data.attributes.new('Radiance','FLOAT','POINT').data.foreach_set('value',radiance)
        obj.visible_shadow=False
        obj.visible_diffuse=False
        track(root,key,d)

def build_base():
    import cuda_setup
    sc=bpy.context.scene
    r=sc.render
    r.engine='CYCLES'
    cuda_setup.enable_cuda(sc)
    r.fps=FPS
    r.fps_base=1.
    r.resolution_x,r.resolution_y=3840,2160
    r.resolution_percentage=100
    r.compositor_device='CPU'
    r.use_motion_blur=True
    r.motion_blur_shutter=.5
    r.film_transparent=False
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=6
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=4
    sc.cycles.transparent_max_bounces=14
    sc.cycles.transmission_bounces=6
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.012
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=.8
    _lights(sc)
    for sid in TAKES: _camera(sid)
    _proxies()
    setup_shot('S1')
