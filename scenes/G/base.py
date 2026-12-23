"""G  •  The yellow square.  See CONTRACT.md for the two clocks and base.package().
The set stays in shared LM metres. The ENU frame turns outside the cabin.
Only setup_shot translates scene G keys to shot keys. No render-time Python.
"""
from contextlib import contextmanager
from math import sin,cos,pi,radians,exp
import bpy
from mathutils import Matrix,Vector,Quaternion,Euler
import shared
from shared import LM_EYE,LM_WINDOW,LM_HATCH,LM_FLOOR_Z,LM_BAR,ACA_POS,TTCA_POS,LM_ROD_POS
from shared import DSKY_POS,DSKY_ROT,DSKY_SIZE,LM_HEIGHT,LM_WIDTH,LM_SPAN,LM_DECK_Z,LM_PAD_R,LM_PAD_D,LM_PROBE,LM_BELL_D

FPS=24
FRAMES={'S1':71,'S2':70,'S3':70,'S4':123,'S5':88}
START={'S1':1,'S2':72,'S3':142,'S4':212,'S5':335}
IDS='ASCENT SKIRT LIFE MARE HOME LINER WINDOW DIALS MOUNT CREW DSKY GLOVE'.split()
# An exterior shell and the interior insert meet at LM_WINDOW. Use only one
# side of that optical join at a time. Below-deck gear stays for all views.
SHOW={'ASCENT':('S1',),'LIFE':('S1',),'CREW':('S2',),'GLOVE':('S4','S5')}
PDI=36
ULLAGE=(7,14,24)
FULL=89
CORRECTIONS=(55,63,91,97,108,124,129,174,179)
MASK_PASS=111
ROLL_START=124
EARTH_BEAT=183
ALARM=231
CLEAR=234
PRESSES=(('VERB',254),('5',271),('NOUN',289),('9',307),('ENTR',324))
RESOLVE=353
# GET minus 102:33:05. Editorial landmarks, NOT interpolation for ground speed.
EPOCHS=((1,-7.25),(7,-7),(36,.2),(72,24),(89,26),(111,177),(116,180),(124,221),
        (175,294),(183,315),(231,317),(353,322.0833333),(422,324.9583333))
PDI_HEIGHT=15050.
PDI_SPEED=1696.
PDI_LATLON=(1.,39.4)
SUN_DEG=(89.,26.5)
EARTH_DEG=(272.,43.)
SUN_POWER=3.72
SUN_DIAM=.525
SUN_K=5770
MOON_R=shared.MOON_R
EARTH_R=shared.EARTH_R
EARTH_RANGE=shared.EARTH_RANGE
# Mechanical anchors in LM metres.
DPS=(0,0,1.58)
BELL=(0,0,.48)
RCS=tuple((sx*1.665,sy*1.56,4.95 if sy<0 else 4.785) for sx in (-1,1) for sy in (-1,1))
JET_LIP=.305
HINGE=shared.LM_HINGE
LEFT_EYE=LM_EYE
RIGHT_EYE=shared.RIGHT_EYE
STATIONS=((.56,-1.386,3.56),(-.56,-1.386,3.56))
CG=(0,0,3.23)
CABIN_D=2.34
CABIN_DEPTH=1.07
FLOOR=3.56
MIDSTEP=(-.80,4.017)
LINER_TOP=5.542
PANE_L=LM_WINDOW
PANE_R=tuple((-x,y,z) for x,y,z in PANE_L)
WINDOW_AREA=.186
DAC=(-.51,-1.923,5.29)
LEAD_ENDS=((-0.47,-1.945,5.372),(-.937,-1.697,5.246))
LEAD_CLIP=(-.093,-1.771,5.457)
HATCH_FACE=(0,-1.814,4.003)
PANEL={1:((.1815,-1.929,5.116),.071,.362,.595),
       2:((-.1815,-1.929,5.116),.071,.362,.595),
       3:((0,-1.864,4.724),.339,.777,.198),
       4:((0,-1.805,4.535),.59,.333,.223),
       5:((.555,-1.649,4.506),.287,.291,.231)}
CARD=(.315,-1.828,5.342)
LMP_GRIP=(-.337,-1.705,4.595)
KEY_XZ={'VERB':(-.06861,-.0454),'5':(0,-.05616),'NOUN':(-.06861,-.06692),
        '9':(.02287,-.03464),'ENTR':(.06861,-.0454)}
KEY_FACE=-.01055
THROW=.00250
TILE=(-.023,-.0084,.0502)
R1=(.0403,-.00738,.0298)
ROW_STEP=.01862
BLANK=('','','')
ANSWER=('01202','00000','00000')
# Passage readings are reconstructed from FACTS, MIT log. Computer altitude
# in feet differs from actual height. The later delta-H borrows the +304 s sample.
PASSAGE=((1,'06','63',('+05565','-00020','+49955'),False),
         (48,'06','63',('+05559','-00022','+49971'),False),
         (72,'06','63',('+05503','-00031','+49902'),False),
         (89,'06','63',('+05495','-00032','+49896'),False),
         (98,'06','63',('+04910','-00180','+49288'),False),
         (106,'06','63',('+04352','-00380','+47940'),False),
         (113,'06','63',('+03891','-00573','+45820'),False),
         (124,'06','63',('+03492','-00733','+43295'),False),
         (132,'06','63',('+03366','-00787','+42426'),False))
CHECK=('+00457','+03 12','-02884')
STATES=(*PASSAGE,(179,'16','68',CHECK,False),
        (ALARM,'16','68',CHECK,True),(CLEAR,'06','63',BLANK,True),
        (254,'','63',BLANK,True),(271,'5 ','63',BLANK,True),
        (289,'5 ','',BLANK,True),(307,'5 ','9 ',BLANK,True),
        (324,'05','09',BLANK,True),(RESOLVE,'05','09',ANSWER,True))

def face(x,y,z):
    """DSKY local (+X screen right, -Y out, +Z up) to LM point."""
    return Vector(DSKY_POS)+Euler(DSKY_ROT).to_matrix() @ Vector((x,y,z))

def key_point(name,travel=0.,lift=0.):
    x,z=KEY_XZ[name]
    return face(x,KEY_FACE+travel-lift,z)

def interp(g,table):
    if g<=table[0][0]: return table[0][1]
    for (a,b),(c,d) in zip(table,table[1:]):
        if g<=c:return b+(d-b)*(g-a)/(c-a)
    return table[-1][1]

def smooth(t):
    t=max(0,min(1,t))
    return t*t*(3-2*t)

def compass(az,el):
    a,e=radians(az),radians(el)
    return Vector((sin(a)*cos(e),cos(a)*cos(e),sin(e)))

def dps_rotation(g):
    # Reconstructed small steering trim about the two gimbal axes.
    u=smooth((g-PDI)/18)
    v=smooth((g-53)/17)
    return Euler((radians(.48*u-.73*v),radians(1.12*u+.53*v),0))

def ground_metres(g):
    # Apparent local motion in a take, advance geography across each cut.
    if g<71.5:return (g-PDI)*PDI_SPEED/FPS
    if g<141.5:return 267000+(g-MASK_PASS)*1150/FPS
    if g<211.5:return 398000+(g-183)*765/FPS
    return 399000+(g-212)*715/FPS

# Guard the open shutter both sides of an editorial jump in distance.
TRACK_KEYS=(0,36,71,71.35,71.65,72,111,141,141.35,141.65,142,183,211,211.35,211.65,212,423)

def track_moon(root):
    """For an ENU globe built at PDI. Centre, altitude and axial rotation."""
    sky_keys(root,'MARE')
    for g in TRACK_KEYS:
        root.rotation_euler.y=ground_metres(g)/MOON_R
        root.keyframe_insert('rotation_euler',frame=g)
    _linear(root)
    return root

def mask_ray():
    # ENU ray from S2 onto the high mare at G111. Intersect actual ground.
    eye=camera_pose('S2',MASK_PASS-START['S2']+1)[0]
    through=Vector((.56,-1.908,5.103))
    return enu(MASK_PASS).transposed() @ (through-eye).normalized()

def height(g):
    return interp(g,[(1,15054),(36,PDI_HEIGHT),(71,15043),(72,15025),(89,15020),(111,14400),(124,13990),(175,11000),(183,10520),(422,10180)])

def drift(g):
    """Degrees travelled west from ignition. Angular changes in Sun and Earth."""
    return interp(g,[(1,-.022),(36,0.),(71.35,.033),(71.65,1.33),(89,1.45),(111,8.81),(124,10.42),(175,12.61),(183,13.13),(422,13.36)])

def pitch(g):
    return interp(g,[(1,-1.8),(36,-1.5),(71.35,-.4),(71.65,.2),(89,.55),(111,8),(124,9.3),(175,14.1),(183,14.65),(422,16.1)])

def roll(g):
    # positive angle of the outside world around LM +Z for a crew-right turn
    return 180*smooth((g-ROLL_START)/(EARTH_BEAT-ROLL_START))

def enu(g):
    """ENU vector to LM world vector. E along thrust at zero pitch, N crew left before roll."""
    t=radians(pitch(g))
    m=Matrix(((0,1,0),(-sin(t),0,cos(t)),(cos(t),0,sin(t))))
    return Matrix.Rotation(radians(roll(g)),3,'Z') @ m

def sun_enu(g):return compass(SUN_DEG[0],SUN_DEG[1]-drift(g))
def earth_enu(g):return compass(EARTH_DEG[0],EARTH_DEG[1]+drift(g))
def sun_dir(g):return enu(g) @ sun_enu(g)
def earth_dir(g):return enu(g) @ earth_enu(g)
def sky_parent():return bpy.data.objects['BASE_ENU']

def _linear(item):
    if item.animation_data and item.animation_data.action:
        for fc in item.animation_data.action.fcurves:
            for pt in fc.keyframe_points:pt.interpolation='LINEAR'

def _rotkey(o,q,f):
    if o.rotation_mode=='QUATERNION' and q.dot(o.rotation_quaternion)<0:q.negate()
    o.rotation_mode='QUATERNION'
    o.rotation_quaternion=q
    o.keyframe_insert('rotation_quaternion',frame=f)

SKY_KEYS=tuple(sorted((*range(1,186),71.35,71.65,212,231,300,353,422)))
def sky_keys(obj,kind):
    """Moon root or terrestrial root created for ENU at EARTH_BEAT. Local axes unchanged.
    MARE supplies its own globe rotation about +Y (or moves its local strip)."""
    obj.parent=sky_parent()
    for g in SKY_KEYS:
        if kind=='HOME':
            obj.location=earth_enu(g)*EARTH_RANGE
            _rotkey(obj,Quaternion((0,1,0),radians(drift(g)-drift(EARTH_BEAT))),g)
        elif kind=='MARE':obj.location=(0,0,-MOON_R-height(g))
        else:raise ValueError(kind)
        obj.keyframe_insert('location',frame=g)
    _linear(obj)
    return obj

def _tag_actions(before):
    for act in set(bpy.data.actions)-before:
        act['G_clock']=0

def _local_time(shift):
    for act in bpy.data.actions:
        if 'G_clock' not in act:continue
        delta=act['G_clock']-shift
        if not delta:continue
        for fc in act.fcurves:
            for pt in fc.keyframe_points:
                l,r=pt.handle_left.x,pt.handle_right.x
                pt.co.x+=delta
                pt.handle_left.x=l+delta
                pt.handle_right.x=r+delta
            fc.update()
        act['G_clock']=shift

def _collection(name):
    col=bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col

def _link(o,c):
    if c not in o.users_collection:c.objects.link(o)
    for old in tuple(o.users_collection):
        if old!=c:old.objects.unlink(o)

@contextmanager
def package(rid):
    """Use once around a region build. Keys inside use G numbers, even for S5.
    Captures shared factories, moves objects to ID, names data and tags G actions.
    A region may instead call mark_global on each of its keyed IDs explicitly.
    """
    assert rid in IDS
    col=_collection(rid)
    data=[bpy.data.objects,bpy.data.meshes,bpy.data.curves,bpy.data.materials,bpy.data.images,
          bpy.data.node_groups,bpy.data.lights,bpy.data.actions,bpy.data.cameras,bpy.data.shape_keys]
    old=[set(d) for d in data]
    yield col
    _tag_actions(old[7])
    for d,prev in zip(data,old):
        for item in set(d)-prev:
            pre=rid+'_'
            if isinstance(item,bpy.types.Object):
                _link(item,col)
                if item.type=='LIGHT': pre+='LAMP_'
            elif isinstance(item,bpy.types.Material) and item.use_nodes:
                for nd in item.node_tree.nodes:
                    if nd.type=='EMISSION' or (nd.type=='BSDF_PRINCIPLED' and (
                            nd.inputs['Emission Strength'].default_value or nd.inputs['Emission Strength'].is_linked or
                            item.node_tree.animation_data or nd.inputs['Emission Color'].is_linked or
                            item.name.rsplit('.',1)[-1] in ('Contact','Quantity','Stop','Tracking light','PROG'))):
                        pre+='EMIT_'
                        break
            if not item.name.startswith(pre):item.name=pre+item.name.removeprefix(rid+'_')

def mark_global(item):
    item.animation_data.action['G_clock']=0

def key_dsky(root):
    """Call exactly once on the Guidance root. Includes the five cap strokes."""
    for g,v,n,rows,a in STATES:shared.set_dsky(root,g,'63',v,n,rows,a)
    for name,g in PRESSES:
        cap=next(o for o in root.children_recursive if o.name.endswith('.Key.'+name))
        for dt,travel in ((-2,0),(-1,.00065),(0,THROW),(1,THROW),(3,0)):
            cap.location.y=-.00665+travel
            cap.keyframe_insert('location',index=1,frame=g+dt)

def _cab_parts(prefix):
    root=shared.lm_cabin(prefix,program='63',verb='06',noun='63',rows=BLANK,alarm=False)
    parts={s:[] for s in ('WINDOW','LINER','DIALS','MOUNT','DSKY')}
    for o in root.children:
        tag=o.name[len(prefix)+1:].split('.')[0]
        if tag in ('CDR','LMP'):part='WINDOW'
        elif tag=='DSKY':part='DSKY'
        elif tag in ('Panel1','Panel2','Panel3','Cue card'):part='DIALS'
        elif tag in ('Panel4','Panel5','Stand','Switch console','Throttle support','Rate support','ROD',
                     'Switch mount','Nut','Retainer','Screw','Driver'):part='MOUNT'
        else:part='LINER'
        parts[part].append(o)
    return root,parts

def seed(rid):
    """Fresh independent cut of shared.py. Returns LM origin (Guidance itself for DSKY).
    Use inside package(). DSKY also needs key_dsky(). No animation applied here.
    """
    pre=rid+'_LM'
    if rid in ('ASCENT','SKIRT'):
        root=shared.eagle(pre,glass=False)
        cut='Descent' if rid=='ASCENT' else 'Ascent'
        remove=[o for o in root.children if o.name==pre+'.'+cut]
    elif rid=='DSKY':
        return shared.dsky(pre,DSKY_POS,DSKY_ROT,program='63',verb='06',noun='63',rows=BLANK,alarm=False)
    else:
        root,parts=_cab_parts(pre)
        remove=[o for s,obs in parts.items() if s!=rid for o in obs]
    kill={p for o in remove for p in [o,*o.children_recursive]}
    data={o.data for o in kill if o.data is not None}
    mats={m for d in data if hasattr(d,'materials') for m in d.materials if m}
    bpy.data.batch_remove(ids=tuple(kill))
    bpy.data.batch_remove(ids=tuple(d for d in data if not d.users))
    bpy.data.batch_remove(ids=tuple(m for m in mats if not m.users))
    return root

def _lamp(name,kind,watts,loc):
    data=bpy.data.lights.new(name,kind)
    o=bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(o)
    o.location=loc
    data.energy=watts
    return o

def _ambient():
    sc=bpy.context.scene
    world=bpy.data.worlds.new('BASE_Vacuum')
    sc.world=world
    world.use_nodes=True
    world.node_tree.nodes['Background'].inputs[1].default_value=0
    rig=bpy.data.objects.new('BASE_ENU',None)
    sc.collection.objects.link(rig)
    sun=_lamp('BASE_LAMP_Sun','SUN',SUN_POWER,(0,0,0))
    sun.data.angle=radians(SUN_DIAM)
    sun.data.color=(1,.945,.884)
    sun.parent=rig
    for g in SKY_KEYS:
        _rotkey(rig,enu(g).to_quaternion(),g)
        _rotkey(sun,(-sun_enu(g)).to_track_quat('-Z','Y'),g)
    _linear(sun)
    _linear(rig)
    # Check light on overhead rail. Look may replace, move, dim or shape these.
    for name,loc,to,power in [('Brow',(.43,-1.264,5.48),(0,-1.81,4.52),1.75),
                              ('Recess',(-.926,-1.36,5.43),(-.036,-1.62,4.60),.78)]:
        fill=_lamp('BASE_LAMP_'+name,'AREA',power,loc)
        fill.data.shape='RECTANGLE'
        fill.data.size=.21
        fill.data.size_y=.055
        fill.data.color=(1,.767,.598)
        fill.rotation_euler=(Vector(to)-Vector(loc)).to_track_quat('-Z','Y').to_euler()

# Camera spec. Locations and targets live in LM space. +Y up in exterior,
# +Z up in cabin. The window view is inside the clear strip, past the crew.
SUBJECT={'S1':(0,0,2.42),'S2':(.12,-1.91,5.037),'S3':(-.565,-1.835,5.055),
         'S4':tuple(face(0,-.008,.006)),'S5':tuple(face(*R1))}
LENS={'S1':34,'S2':24,'S3':39,'S4':50,'S5':65}
ZONE={'S1':((-19.45,3.45,-10.5),(-14.85,6.63,-5.1)),
      'S2':((-.37,-1.14,4.64),(.41,-.25,5.51)),
      'S3':((-.80,-1.669,4.96),(-.457,-1.19,5.30)),
      'S4':((-.07,-1.58,4.65),(.35,-.97,5.22)),
      'S5':((-.20,-1.66,4.60),(.15,-1.14,5.09))}
def camera_pose(sid,f):
    """Return (eye, aim, lens roll in degrees, focus distance, stop)."""
    t=(f-1)/(FRAMES[sid]-1)
    g=START[sid]+f-1
    if sid=='S1':
        pos=Vector((-17.62+.63*t,5.53-.38*t,-9.66+3.07*t))
        at=Vector((0,.03,.67+1.12*t))
        return pos,at,5.7-2.1*t,(at-pos).length,8
    if sid=='S2':
        pos=Vector((-.184-.164*t,-.534-.164*t,5.159+.149*t))
        at=Vector((.089+.075*t,-1.88,4.977+.083*t))
        j=(.00045+.00255*exp(-((g-90)/4)**2)+.0007*exp(-((g-125)/7)**2))
        at+=j*Vector((sin(2.27*g),0,sin(1.865*g+.41)))
        return pos,at,-2.3-2.35*t,(at-pos).length-.09,5.6
    if sid=='S3':
        # The moving limb wipes the pane. Rack to infinity early and hold.
        j=.00023*sin(g*1.69)*exp(-((g-161)/22)**2)
        pos=Vector((-.538-.006*t,-1.355-.025*t,5.235-.006*t))
        at=pos+Vector((-.133+.005*t+j,-1,-.207-.217*smooth((f-2)/28)-.011*t+j))
        return pos,at,3.7+1.2*t,1/(.001+1.78*(1-smooth((f+2)/17))),8
    if sid=='S4':
        u=smooth((f-4)/110)
        pos=face(-.164+.066*u,-.553+.011*u,.136-.051*u)
        at=face(.017-.005*u,-.008,.001-.005*u)
        focus=face(-.023+.049*u,-.009,.05-.103*smooth((g-232)/27))
        return pos,at,4.1-1.9*u,(focus-pos).dot((at-pos).normalized()),10
    if sid=='S5':
        u=smooth((f+6)/25)
        pos=face(.047-.009*u,-.397+.008*u,.046-.008*u)
        at=face(.012+.003*u,-.007,.034)
        return pos,at,-.74+.67*u,(face(*R1)-pos).dot((at-pos).normalized()),9

def _cameras():
    sc=bpy.context.scene
    for sid,count in FRAMES.items():
        name='CAM_'+sid
        data=bpy.data.cameras.new(name)
        o=bpy.data.objects.new(name,data)
        sc.collection.objects.link(o)
        data.lens=LENS[sid]
        data.sensor_fit='HORIZONTAL'
        data.sensor_width=36.
        data.clip_start=.004
        data.clip_end=1e9
        data.dof.use_dof=True
        data.dof.aperture_blades=8
        for f in range(1,count+1):
            pos,at,tilt,d,stop=camera_pose(sid,f)
            up=Vector((0,1,0) if sid=='S1' else (0,0,1))
            back=(pos-at).normalized()
            right=up.cross(back).normalized()
            rot=Matrix((right,back.cross(right),back)).transposed().to_quaternion()
            _rotkey(o,rot @ Quaternion((0,0,1),radians(tilt)),f)
            o.location=pos
            o.keyframe_insert('location',frame=f)
            data.dof.aperture_fstop=stop
            data.dof.focus_distance=d
            data.dof.keyframe_insert('focus_distance',frame=f)
        _linear(o)
        _linear(data)
    sc.camera=bpy.data.objects['CAM_S1']

def _exterior(c):
    # Plain masses. Keep a real opening between the outriggers and short bell.
    a=shared._Kit('BLOCK_Upper')
    a.collection=c['ASCENT']
    alu=a.mat('alloy','C5C7B9',.38)
    ink=a.mat('black','1F2227',.17)
    gun=a.mat('jets','615952',.6)
    A=a.empty('roof')
    a.box('pressure',(0,-.14,4.73),(2.51,2.44,2.73),alu,A,bevel=.21)
    a.box('aft',(0,1.44,4.73),(2.08,1.21,1.51),alu,A,bevel=.12)
    a.box('front',(0,-1.61,4.09),(1.01,.55,1.18),ink,A)
    for s in (-1,1):
        a.box('tank',(1.44*s,.05,4.8),(.96,1.76,1.73),alu if s<0 else ink,A,bevel=.29)
        base=(.85*s,.71,5.84)
        mast=a.empty('Base',base,parent=A)
        a.rod('aerial',(0,0,0),(.66*s,.28,.73),.024,alu,mast)
        for g in range(54,74):
            mast.rotation_euler.x=sum(.025*sin(1.24*(g-t))*exp(-(g-t)*.28)
                                      for t in (55,63) if g>=t)
            mast.keyframe_insert('rotation_euler',index=0,frame=g)
    a.cyl('dock',(0,0,6.21),.53,.46,alu,A)
    a.rod('mast',(-.86,0,5.75),(-1.88,-.16,6.17),.052,alu,A)
    a.cyl('dish',(-1.88,-.16,6.17),.33,.12,ink,A,(1.,-.5,-.8))
    a.rod('yoke',(0,-1.29,5.7),(0,-1.99,6.66),.068,ink,A)
    a.cyl('radar',(0,-1.99,6.66),.305,.09,alu,A,(2.,0,0))
    for x,y,z in RCS:
        a.box('quad',(x,y,z),(.32,.31,.32),gun,A)
        a.rod('boom',(x*.75,y*.82,z),(x,y,z),.135,alu,A)
        for s in (-1,1):a.cyl('jet',(x,y,z+.22*s),.07,.17,ink,A)
    k=shared._Kit('BLOCK_Lower')
    k.collection=c['SKIRT']
    D=k.empty('skirt')
    gold=k.mat('foil',shared.KAPTON,.8,.31)
    film=k.mat('black blanket','332923',.46)
    metal=k.mat('bell','B4B6B5',.48)
    k.cyl('octagon',(0,0,2.36),2.25,1.74,gold,D,(0,0,pi/8),n=8)
    k.cyl('blanket',(0,0,2.58),2.26,.69,film,D,(0,0,pi/8),n=8)
    gimbal=k.empty('Pivot',DPS,parent=D)
    for g in (1,36,45,54,62,70):
        gimbal.rotation_euler=dps_rotation(g)
        gimbal.keyframe_insert('rotation_euler',frame=g)
    n=48
    skirt=[(r*cos(2*pi*i/n),r*sin(2*pi*i/n),z) for r,z in ((.75,-1.10),(.46,0)) for i in range(n)]
    bands=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
    k.mesh('engine',skirt,bands,metal,gimbal,smooth=True)
    k.mesh('interior',[(x*.987,y*.987,z) for x,y,z in skirt],[q[::-1] for q in bands],ink,gimbal,smooth=True)
    k.mesh('lip',skirt[:n]+[(x*.983,y*.983,z) for x,y,z in skirt[:n]],bands,metal,gimbal)
    clamp=k.box('Retainer',(-.595,.092,-.39),(.12,.22,.139),metal,gimbal,bevel=.014)
    for g in range(PDI,PDI+15):
        clamp.rotation_euler.y=.093*exp(-(g-PDI)*.29)*sin(1.95*(g-PDI))
        clamp.keyframe_insert('rotation_euler',index=1,frame=g)
    for j in range(4):
        gear=k.empty('leg',rot=(0,0,pi*j/2),parent=D)
        k.cyl('foot',(0,-LM_PAD_R,.09),.47,.18,gold,gear,r2=.34)
        k.rod('primary',HINGE,(0,-LM_PAD_R,.1),.104,gold,gear)
        if j:k.rod('probe',(0,-3.92,.01),(0,-4,-1.69),.016,metal,gear)
        for s in (-1,1):
            k.rod('brace',(s*.83,-1.99,2.83),HINGE,.055,metal,gear)
            k.rod('spar',(s*.98,-2,1.44),(0,-3.88,.86),.044,gold,gear)
        if not j:
            for s in (-1,1):k.rod('rail',(s*.254,-4.14,.81),(s*.254,-3.32,2.92),.024,metal,gear)
            for i in range(9):k.rod('rung',(-.254,-4.14+i*.088,.81+i*.229),(.254,-4.14+i*.088,.81+i*.229),.019,metal,gear)
    k.collection=c['LIFE']
    m=shared._emit(k,'hot','FFDAC2',0,'170F0C')
    glow=k.empty('Incandescence',DPS)
    for g in (1,36,45,54,62,70):
        glow.rotation_euler=dps_rotation(g)
        glow.keyframe_insert('rotation_euler',frame=g)
    k.cyl('quiet ignition',(0,0,-.02),.45,.005,m,glow)
    e=m.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
    for g,w in ((1,0),(35,0),(37,.135),(44,.045),(89,.079)):
        e.default_value=w
        e.keyframe_insert('default_value',frame=g)
    # Brighten only the exits during ullage. Leave the surrounding vacuum clear.
    jets=shared._emit(k,'Jet rim','FFDDC3',0,'241F1C')
    for x,y,z in RCS:
        k.cyl('Jet pulse',(x,y,z-JET_LIP-.001),.058,.002,jets,None)
    e=jets.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
    for g in ULLAGE:
        for dt,w in ((-1,0),(0,.39),(2,.22),(3,0)):
            e.default_value=w
            e.keyframe_insert('default_value',frame=g+dt)

def sphere_intercept(ray,h=14400.,radius=MOON_R):
    """Terrain point relative to the Moon centre in ENU. Ray starts at altitude h."""
    a=Vector(ray).normalized()
    q=-(radius+h)*a.z
    det=q*q-h*(2*radius+h)
    if q<=0 or det<0:raise ValueError('Misses lunar cap')
    return Vector((0,0,radius+h))+(q-det**.5)*a

def _landmarks(k,root):
    # Low relief proxy rims on the sphere. The global point under the LPD
    # goes through both windows on the blockout camera at the timing cue.
    from random import Random
    rng=Random(19690720)
    soil=k.mat('mare rims','635F59',0,.99)
    v,f=[],[]
    def relief(p,r,n=20):
        base=len(v)
        to=p.normalized().to_track_quat('Z','Y')
        strips=((.015,.008),(.62,.009),(.92,.14),(1,.15),(1.19,.053),(1.68,-.009))
        amp=[rng.uniform(.958,1.04) for _ in range(n)]
        for j,(u,z) in enumerate(strips):
            for i in range(n):
                phi=2*pi*i/n
                a=r*u*amp[i]
                v.append(p+to@Vector((a*cos(phi),a*sin(phi),z*r*amp[(i+3)%n]-a*a/(2*MOON_R))))
                if j:
                    l=base+(j-1)*n+i
                    m=base+(j-1)*n+(i+1)%n
                    f.append((l,l+n,m+n,m))
    for g,n,bounds in ((PDI,132,(-7000,65000,15000,94000)),(MASK_PASS,24,(-8500,9500,5000,16000)),
                       (142,80,(-25000,7000,-44000,-8000))):
        undo=Matrix.Rotation(-ground_metres(g)/MOON_R,3,'Y')
        for j in range(n):
            x,y=(rng.uniform(*s) for s in (bounds[:2],bounds[2:]))
            r=(1010 if g==PDI else 590)*rng.uniform(.28,1)**2.2
            relief(undo @ Vector((x,y,(MOON_R**2-x*x-y*y)**.5)),r,14)
        if g==MASK_PASS:
            relief(undo@sphere_intercept(mask_ray(),height(g)),612,36)
    k.mesh('Timing relief',v,f,soil,root,smooth=True)

def _planets(c):
    k=shared._Kit('BLOCK_Horizon')
    k.collection=c['MARE']
    root=k.empty('Orbit')
    track_moon(root)
    mat=k.mat('Seas','635F59',0,.94)
    nt=mat.node_tree
    co=nt.nodes.new('ShaderNodeTexCoord')
    nm=nt.nodes.new('ShaderNodeTexNoise')
    nm.inputs['Scale'].default_value=680
    nm.inputs['Detail'].default_value=5
    nt.links.new(co.outputs['Generated'],nm.inputs[0])
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color=(.009,.009,.009,1)
    ramp.color_ramp.elements[1].color=(.183,.176,.166,1)
    nt.links.new(nm.outputs['Fac'],ramp.inputs[0])
    nt.links.new(ramp.outputs[0],nt.nodes['Principled BSDF'].inputs[0])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=730
    bump.inputs['Strength'].default_value=.5
    nt.links.new(nm.outputs['Fac'],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],nt.nodes['Principled BSDF'].inputs['Normal'])
    # A curved ground mass at actual range. Closest ten degrees get most faces.
    shared._planet_surface(k,root,'Ground',mat,MOON_R,((1,0,0),(0,1,0),(0,0,1)),192,.19)
    _landmarks(k,root)
    k.collection=c['HOME']
    globe=k.empty('Distant Earth')
    sky_keys(globe,'HOME')
    blue=k.mat('Pacific','3F91DA',.06,.57)
    nt=blue.node_tree
    uv=nt.nodes.new('ShaderNodeTexCoord')
    cloud=nt.nodes.new('ShaderNodeTexNoise')
    cloud.inputs['Scale'].default_value=6.4
    cloud.inputs['Detail'].default_value=5
    cloud.inputs['Distortion'].default_value=.38
    nt.links.new(uv.outputs['Generated'],cloud.inputs[0])
    cloudmap=nt.nodes.new('ShaderNodeValToRGB')
    low,high=cloudmap.color_ramp.elements
    low.position=.44
    low.color=(.019,.089,.27,1)
    high.position=.59
    high.color=(.80,.88,.97,1)
    nt.links.new(cloud.outputs[0],cloudmap.inputs[0])
    nt.links.new(cloudmap.outputs[0],nt.nodes['Principled BSDF'].inputs[0])
    k.ball('Blue',(0,0,0),EARTH_R,blue,globe,n=80)

def _cabin(c):
    # Use actual shared panel boxes, openings and digits as optical gauges.
    root,parts=_cab_parts('BLOCK_Cabin')
    for rid,group in parts.items():
        for p in group:
            p.parent=None
            for o in [p,*p.children_recursive]:_link(o,c[rid])
    bpy.data.objects.remove(root,do_unlink=True)
    key_dsky(parts['DSKY'][0])
    for o in c['WINDOW'].objects:
        if 'Captive nut' in o.name:
            o.data.materials[0]=bpy.data.materials['BLOCK_Cabin.LMP.Wall']
    # Dark printed legend on a saturated yellow tile at cabin exposure.
    caution=next(o.active_material for o in parts['DSKY'][0].children if o.get('tile')=='PROG')
    pr=caution.node_tree.nodes['Principled BSDF']
    pr.inputs['Emission Color'].default_value=(.65,.382,.004,1.)
    for fc in caution.node_tree.animation_data.action.fcurves:
        for pt in fc.keyframe_points:pt.co.y*=.71
    # A small variation in the separate activity legend. Never dim a numeral.
    for o in parts['DSKY'][0].children:
        if o.type=='FONT' and o.data.body=='COMP\nACTY':
            activity=o.active_material.copy()
            activity.name='BLOCK_Cabin.Activity'
            o.active_material=activity
            power=activity.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
            for g,val in ((1,1.72),(231,1.71),(234,1.4),(240,1.84),(324,1.86),
                          (330,1.63),(343,1.79),(366,1.79),(371,1.57),(379,1.78),
                          (405,1.76),(410,1.64),(418,1.78)):
                power.default_value=val
                power.keyframe_insert('default_value',frame=g)
    for o in parts['DIALS']:
        if o.name.endswith('Panel1') or o.name.endswith('Panel2'):
            for sec in o.children:
                if 'Attitude' in sec.name and sec.type=='EMPTY':
                    for g in range(120,185,2):
                        sec.rotation_euler[1]=radians(roll(g))
                        sec.keyframe_insert('rotation_euler',frame=g)
                if 'pointer' in sec.name:
                    axis=0 if 'X pointer' in sec.name else 2
                    x=sec.location[axis]
                    for g,j in ((72,0),(88,.003),(91,-.011),(94,.007),(98,-.004),(103,.002),(141,.006)):
                        sec.location[axis]=x+j*(1 if axis else -.6)
                        sec.keyframe_insert('location',index=axis,frame=g)
                if 'Graduation' in sec.name and sec.location.z<.014:
                    z=sec.location.z
                    for g,j in ((70,-.004),(88,-.0037),(96,-.0017),(117,.002),(143,.004)):
                        sec.location.z=z+j*(1 if abs(sec.location.x)<.074 else -1)
                        sec.keyframe_insert('location',index=2,frame=g)
    k=shared._Kit('BLOCK_Standing')
    k.collection=c['WINDOW']
    cable=k.mat('Red vinyl','A63F28',.04,.38)
    coil=[]
    for j in range(145):
        u=j/144
        pt=Vector(LEAD_CLIP).lerp(Vector(LEAD_ENDS[0]),u)
        a=.011*(sin(pi*u)**.3)
        pt+=Vector((0,a*cos(j*.79)+.061*sin(pi*u),a*sin(j*.79)-.040*sin(pi*u)))
        coil.append(pt)
    lead=k.tube('Red return',coil,.004,cable,None,res=2)
    lead.shape_key_add(name='Basis')
    lag=lead.shape_key_add(name='Lag')
    lag.slider_min=-1
    for j,pt in enumerate(lag.data):
        pt.co.z+=.017*sin(pi*j/144)
    for g,v in ((88,0),(93,-1),(98,.55),(103,-.31),(109,.15),(115,0)):
        lag.value=v
        lag.keyframe_insert('value',frame=g)
    k.rod('Clip',LEAD_CLIP,(-.093,-1.771,5.535),.009,cable,None)
    k.collection=c['LINER']
    blanket=k.mat('liner','B9B2A4')
    k.box('mid step',(0,-.57,3.78),(2.08,.46,.47),blanket,None)
    k.box('back',(0,.35,4.57),(2.26,.06,2.16),blanket,None)
    k.collection=c['CREW']
    milky=k.mat('sleeve',shared.PORCELAIN,0,.67)
    dark=k.mat('cap','262931',0,.43)
    red=k.mat('ring',shared.IVA_COUPLING_RED,.6)
    for i,(x,y,z) in enumerate(STATIONS):
        torso=k.empty('Tethered',(x,y,z+.94))
        k.box('legs',(x,y,z+.46),(.39,.31,.92),milky,None,bevel=.084)
        k.box('torso',(0,0,.28),(.438,.305,.61),milky,torso,bevel=.079)
        k.cyl('neck',(0,-.04,.546),.14,.047,red,torso)
        k.ball('cap',(0,-.074,.682),.144,dark,torso,n=32)
        shell=k.mat('Bubble','BBCADD',.1,.14)
        pr=shell.node_tree.nodes['Principled BSDF']
        pr.inputs['Transmission Weight'].default_value=1
        pr.inputs['IOR'].default_value=1.19
        k.ball('bubble',(0,-.074,.682),.167,shell,torso,n=40)
        k.box('Silver back seam',(0,.155,.28),(.114,.01,.47),k.mat('silver','ACA9A0',.7,.32),torso)
        for s in (-1,1):
            k.rod('sleeve',(s*.215,0,.45),(s*.25,-.104,.07),.084,milky,torso)
            k.rod('line',(x+.21*s,y,.94+z),(x+.22*s,y-.14,z),.005,dark,None)
        for g,rx,ry in ((72,.006,0),(89,.008,0),(95,.044,.024),(109,.037,.027),(135,.063,.041),(142,.069,.042)):
            torso.rotation_euler=(-rx if i else rx*.45,ry if i else ry*.22,0)
            torso.keyframe_insert('rotation_euler',frame=g)
    _hand_study(c['GLOVE'])

def index_target(g):
    """Suggested world pad position at scene frame g. Exact during each stroke.
    Between strokes use separate withdrawal and approach, not a straight scrape.
    """
    for key,t in PRESSES:
        d=g-t
        if -2<=d<=3:
            return key_point(key,interp(d,[(-2,0),(-1,.00065),(0,THROW),(1,THROW),(3,0)]))
    if g<PRESSES[0][1]-2:
        u=smooth((g-233)/19)
        v=1-u
        return face(.153*v-.06861*u,KEY_FACE-.095*v,-.0454*u-.144*v+.007*sin(pi*u))
    if g>PRESSES[-1][1]+3:
        u=smooth((g-327)/18)
        return face(.06861+.176*u,KEY_FACE-.15*u-.025*sin(pi*u),-.0454-.14*u)
    for j,((a,t),(b,w)) in enumerate(zip(PRESSES,PRESSES[1:])):
        if t+3<g<w-2:
            u=(g-t-3)/(w-t-5)
            v=smooth(u)
            x,z=KEY_XZ[a]
            X,Z=KEY_XZ[b]
            lift=(.023,.029,.027,.017)[j]*sin(pi*u)
            return face(x+(X-x)*v,KEY_FACE-lift,z+(Z-z)*v-.006*sin(pi*u))

def _hand_study(col):
    # Use the common articulated silhouette here so the builders and camera
    # sessions see actual occlusion at the keys instead of a pointer.
    h=shared.iva_glove('BLOCK_Hand',right=False,grip=False,surname='')
    for o in [h,*h.children_recursive]:_link(o,col)
    for name in ('Hand bladder','Ribbed rubber'):
        m=bpy.data.materials['BLOCK_Hand.'+name]
        bs=m.node_tree.nodes['Principled BSDF']
        bs.inputs['Specular IOR Level'].default_value=.69
        bs.inputs['Base Color'].default_value=(.034,.036,.039,1)
    key_wrist(h)

def key_wrist(hand):
    """Optional starting keys for an unmodified left shared.iva_glove (grip=False).
    Solve translation from the physical index pad, not the centreline.
    Call before modifying the finger or parenting the wrist to a sleeve.
    """
    import numpy as np
    finger=next(o for o in hand.children if o.name.endswith('.Index'))
    skin=next(o for o in finger.children if o.type=='MESH')
    xyz=np.empty(len(skin.data.vertices)*3,np.float32)
    skin.data.vertices.foreach_get('co',xyz)
    xyz=xyz.reshape((-1,3))+np.array(finger.location)
    pad=xyz[xyz[:,1]<-.233]
    q=Euler(DSKY_ROT).to_quaternion()
    for g in range(211,349):
        aim=index_target(g)
        side=interp(g,[(226,18),(254,25),(271,18),(289,24),(307,18),(324,11),(345,9)])
        r=Euler((radians(-11+1.6*sin(g*.12)),0,radians(180+side))).to_matrix()
        pts=pad@np.array(r).T
        # Sub-millimetre rolling contact. Average over the nearest patch for
        # smooth lateral motion, then pin the support plane to the cap top.
        y=pts[:,1].max()
        centre=np.average(pts,axis=0,weights=np.exp((pts[:,1]-y)/.00025))
        centre[1]=y+.00008
        hand.location=aim-q@Vector(centre)
        hand.keyframe_insert('location',frame=g)
        _rotkey(hand,q@r.to_quaternion(),g)
    _linear(hand)

def build_base():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.render.resolution_x,sc.render.resolution_y=3840,2160
    sc.render.resolution_percentage=100
    sc.render.fps=FPS
    sc.render.fps_base=1.
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.device='GPU'
    sc.cycles.max_bounces=6
    sc.cycles.transparent_max_bounces=10
    sc.render.compositor_device='CPU'
    sc.render.use_motion_blur=True
    sc.render.motion_blur_shutter=.5
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=.68
    sc.unit_settings.system='METRIC'
    _cameras()
    before=set(bpy.data.actions)
    _ambient()
    cols={rid:_collection('PROXY_'+rid) for rid in IDS}
    _exterior(cols)
    _planets(cols)
    _cabin(cols)
    _tag_actions(before)
    setup_shot('S1')

def setup_shot(shot_id):
    sid=shot_id.upper()
    sc=bpy.context.scene
    sc.camera=bpy.data.objects['CAM_'+sid]
    sc.frame_start,sc.frame_end=1,FRAMES[sid]
    _local_time(START[sid]-1)
    for rid,shots in SHOW.items():
        for name in (rid,'PROXY_'+rid):
            c=bpy.data.collections.get(name)
            if c:c.hide_render=c.hide_viewport=sid not in shots
    sc['G_first']=START[sid]
    sc['G_shot']=sid
    sc.frame_set(1)
