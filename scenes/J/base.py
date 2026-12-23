"""Tranquility Base. One site, one flight, six exposures.
All the moving foundations below are keyed in J time. See on_J and setup_shot.
Coordinates in metres. Euler angles in radians except the flight table.
"""
import os
from math import sin, cos, pi, radians as rad
import bpy
from mathutils import Vector, Euler, Matrix
import shared as lib
from shared import (LM_SUN, EARTH_SKY, EARTH_RANGE, EARTH_R, SITE_LATLON,
    HANDOFF_POS, HANDOFF_ROT, RIGHT_EYE, RIGHT_AIM, LM_EYE, LM_BAR, LM_WINDOW,
    ACA_POS, TTCA_POS, LM_ROD_POS, IVA_GRIP, CONTACT_POS, CONTACT_SIZE,
    DSKY_POS, DSKY_ROT, J_SETTLE, J_PROBES, REST_POS, REST_ROT, LM_HINGE,
    LM_PAD_R, MARKER, DOUBLE, EJECTA, LITTLE_WEST, WEST, GRAVITY_MOON,
    DUST_HANDOFF, DUST_FINAL, DUST_ELEVATION, DUST_VELOCITY)

FPS=24
START={'S1':1,'S2':212,'S3':279,'S4':340,'S5':432,'S6':648}
FRAMES={'S1':211,'S2':67,'S3':61,'S4':92,'S5':216,'S6':216}
BLUE=247
PADS=317
FRONT=319
CUTOFF=353
DETENT=439
NUDGE=((438,0.,0.),(445,-3.6,-2.65),(450,-3.8,-2.85),(461,.24,.12),(469,0.,0.))
ELISION=82                      # omitted within the checklist, after the nudge
SPEECH=(670,776)
SUN_ANGLE=.525
SUN_POWER=3.72
EARTH_SIZE=1.88
SUN_AZ_EL=(88.8,10.7)
EARTH_AZ_EL=(272.2,59.2)
HANDOFF_V=(-1.,.09,-.20)
FLIGHT='LM_Core.Eagle'
CABIN='CAB_Core.Cabin'
GROUND='SITE_Core.Tranquility'
ROCK='SITE_Core.Split stone'
TALUS='SITE_Core.Talus'
LAND_ROCKS='SITE_Core.Landing spalls'
LAND_GRIT='SITE_Core.Landing grit'
FIELD_ROCKS='SITE_Core.Rays and fragments'
FIELD_GRIT='SITE_Core.Chips'
DUST='FLOW_Core.Sheet'
PLANET='ORB_Core.Earth'
STAGE='BASE_Datum'
ASCENT='LM_Core.Ascent'
DESCENT='LM_Core.Descent'
ACA='CAB_Core.ACA'
RIGHT_JOINT='LM_Core.Right pad joint'
CONTACT_MAT='CAB_Core.Contact'
STOP_MAT='CAB_Core.Stop'
PANE='CAB_Core.LMP.Right'
DENSITY='FLOW_Core.Density'
# LM-local insert anchors, in unrotated coordinates at the centre of the pad plane.
CAB_FLOOR=3.56
EYE_HEIGHT=5.18
PANEL1=((.1815,-1.929,5.116),(-.071,0,pi),(.362,.048,.595))
PANEL3=((0,-1.864,4.724),(-.339,0,pi),(.777,.048,.198))
PANEL5=((.555,-1.649,4.506),(-.287,0,pi),(.291,.048,.231))
LAMP1=(.1865,-1.924474,5.190509)
LAMP3=(-.339,-1.875377,4.78573)
ACA_BASE=(.337,-1.705,4.466)
GRIP_ON_PIVOT=(0.,0.,.104)
WRIST=tuple(Vector(GRIP_ON_PIVOT)-Vector(IVA_GRIP))
CHECK_LIGHT=(-.25,-1.496,5.29)
CHECK_WATTS=.435
CHECK_SPREAD=rad(83.)
CHECK_CARD=(.404,-1.76,4.663)
CHECK_ROT=(0.,rad(3),rad(55.))
READ_LIGHT=(.385,-1.37,5.524)
READ_TARGET=(.215,-1.922,4.989)
# Hinge-local support geometry. Gear rotates 0,90,180,270 degrees in LM.
LEGS=('Front','Left','Aft','Right')
JOINT=(0,-LM_PAD_R,.1)
LEG_TOP=(0,-3.061,2.874)
KNEE=(1.1195,-2.996,1.19)
PAD_DIAM=.94
PAD_DEPTH=.178
PROBE_HINGE=(0,.335,-.086)
PROBE_LENGTH=1.70
PROBE_OD=.032
PORCH=(0,-2.48,3.415)
BELL_R=.75
BELL_Z=.48
DECK_Z=3.23
BODY_DIAM=4.29
LM_HEIGHT=6.985
AFT_FACE_Y=2.05
AFT_SPAN=2.10
AFT_Z=(3.97,5.59)
# Site-space masks for extra detail. Everything rests on the *same* shared mesh.
STONE_XY=MARKER[:2]
STONE_CENTRE=(-17.615,3.376,.123)
STONE_FOCUS=(-17.565,3.345,.134)
STONE_RAD=.36
TALUS_RAD=2.55
LAND_RAD=7.2
RIGHT_LOAD=(-1.197,4.391,.064)
FRONT_LOAD=(-4.149,-.866,.341)
PAD_CENTRES={k:tuple(Vector(REST_POS)+Euler(REST_ROT).to_matrix() @
    Vector((LM_PAD_R*sin(i*pi/2),-LM_PAD_R*cos(i*pi/2),0))) for i,k in enumerate(LEGS)}
DUST_PASS=((1,DUST_HANDOFF,.62),(54,(.13,3.05,-.020),.68),
    (102,(-.52,3.07,.008),.73),(164,(-.68,2.996,.016),.805),
    (208,(-.50,2.69,.022),.845),(247,(-.39,2.02,.028),.861),
    (305,(-.316,.595,.096),.895),(317,(-.238,.29,.109),.90),
    (333,DUST_FINAL,.90),(353,DUST_FINAL,.90))
# Positions and tangents (m/s) are a reconstruction between fixed I/J and contact poses.
# Arrest forward motion, bleed away right drift, roll left, match the first
# segment of shared.key_touchdown() in both position and velocity.
APPROACH=(
    (1, HANDOFF_POS, HANDOFF_V, (-3.,.5,-75.)),
    (54,(.385,3.154,5.082),(-.472,.045,-.338),(-3.82,.17,-75.17)),
    (102,(-.288,3.171,4.414),(-.209,-.020,-.36),(-4.34,-.74,-74.97)),
    (164,(-.49,3.05,3.409),(.018,-.114,-.399),(-3.65,-1.26,-74.52)),
    (208,(-.323,2.764,2.65),(.087,-.263,-.487),(-3.97,-1.36,-74.76)),
    (247,J_SETTLE[0][1],tuple((b-a)*24/58 for a,b in zip(J_SETTLE[0][1],J_SETTLE[1][1])),J_SETTLE[0][2]))
# S2 uses an origin translating with Eagle, odometer frozen at J247.
# This keeps a single world point inside the 14 cm insert for the whole shot.
INSERT_ORIGIN=J_SETTLE[0][1]
def pose(j):
    """Position, XYZ Euler (both tuples), in unshifted site axes at J frame j."""
    if j<247:
        for (f,a,da,ra),(g,b,db,rb) in zip(APPROACH,APPROACH[1:]):
            if j<=g:
                t=(j-f)/(g-f)
                w=t*t*(3-2*t)
                p=tuple((1-w)*x+w*y+((1-t)*u-t*v)*t*(1-t)*(g-f)/FPS
                        for x,y,u,v in zip(a,b,da,db))
                rot=[(1-w)*x+w*y for x,y in zip(ra,rb)]
                if g==247:
                    for n in range(3):
                        rot[n]-=t*t*(1-t)*(g-f)*(J_SETTLE[1][2][n]-rb[n])/58
                return p,tuple(map(rad,rot))
    for (f,a,ra),(g,b,rb) in zip(J_SETTLE,J_SETTLE[1:]):
        if j<=g:
            t=(j-f)/(g-f)
            return tuple((1-t)*x+t*y for x,y in zip(a,b)),tuple(rad((1-t)*x+t*y) for x,y in zip(ra,rb))
    return REST_POS,REST_ROT

def lm_matrix(sid,f):
    """LM to rendered world space at local shot frame f. Cameras have no parents."""
    p,r=pose(START[sid]+f-1)
    return Matrix.Translation(INSERT_ORIGIN if sid=='S2' else p) @ Euler(r).to_matrix().to_4x4()

def world(sid,f,xyz):
    return lm_matrix(sid,f) @ Vector(xyz)

def local(sid,j):
    return j-START[sid]+1

def probe_tip(side,j):
    """Position of nominal sensor tip before any extra sleeve detail."""
    i=LEGS.index(side)
    if not i:raise ValueError('No ladder probe')
    a=J_PROBES[0][i]
    for prev,nxt in zip(J_PROBES,J_PROBES[1:]):
        t=max(0,min(1,(j-prev[0])/(nxt[0]-prev[0])))
        a=prev[i]*(1-t)+nxt[i]*t
        if j<=nxt[0]:break
    p,r=pose(j)
    end=Vector(JOINT)+Vector(PROBE_HINGE)+Vector((0,PROBE_LENGTH*sin(rad(a)),-PROBE_LENGTH*cos(rad(a))))
    return Vector(p)+Euler(r).to_matrix() @ Matrix.Rotation(i*pi/2,3,'Z') @ end

def ob(name):return bpy.data.objects[name]
def height(x,y):
    hit,v,normal,i=ob(GROUND).ray_cast((x,y,150.),(0,0,-1))
    if not hit:raise ValueError((x,y))
    return v.z

def on_J(*ids):
    """Register after keying. Pass animated object(s), ShapeKey datablock,
    material.node_tree, or Action. setup_shot offsets only these actions."""
    for o in ids:
        a=o if isinstance(o,bpy.types.Action) else o.animation_data.action
        if 'j_offset' not in a:a['j_offset']=0
def _offset_actions(offset):
    for a in bpy.data.actions:
        if 'j_offset' not in a: continue
        delta=a['j_offset']-offset
        if not delta:continue
        for fc in a.fcurves:
            for pt in fc.keyframe_points:
                pt.co.x+=delta
                pt.handle_left.x+=delta
                pt.handle_right.x+=delta
            fc.update()
        a['j_offset']=offset
def _linear(o):
    for fc in o.animation_data.action.fcurves:
        for pt in fc.keyframe_points:pt.interpolation='LINEAR'
def _collection(n):
    c=bpy.data.collections.new(n)
    bpy.context.scene.collection.children.link(c)
    return c

def _sort_fragments(source, landing, marker=None):
    """Separate existing contiguous stone islands by centre, before dressing.
    No changes to site coordinates, face order within any stone or shader.
    This gives each ground crew an independent editable mesh.
    """
    import numpy as np
    obj=ob(source)
    old=obj.data
    def read(seq,prop,dtype=np.int32,n=1):
        arr=np.empty(len(seq)*n,dtype)
        seq.foreach_get(prop,arr)
        return arr if n==1 else arr.reshape(-1,n)
    xyz=read(old.vertices,'co',np.float32,3)
    edges=read(old.edges,'vertices',n=2)
    vi=read(old.loops,'vertex_index')
    start=read(old.polygons,'loop_start')
    size=read(old.polygons,'loop_total')
    # An island ends at every vertex not spanned by an edge to a higher index.
    ids=np.arange(len(xyz),dtype=np.int32)
    reach=ids.copy()
    np.maximum.at(reach,edges.min(axis=1),edges.max(axis=1))
    ends=np.flatnonzero(np.maximum.accumulate(reach)==ids)+1
    begins=np.r_[0,ends[:-1]]
    cnt=ends-begins
    centers=np.add.reduceat(xyz[:,:2].astype(np.float64),begins,axis=0)/cnt[:,None]
    part=(np.linalg.norm(centers,axis=1)<=LAND_RAD).astype(np.int32)
    if marker:
        part[np.linalg.norm(centers-STONE_XY,axis=1)<=TALUS_RAD]=2
    group=np.repeat(part,cnt)
    loopgroup=group[vi]
    facegroup=loopgroup[start]
    assert np.array_equal(np.repeat(facegroup,size),loopgroup)
    for i,name in enumerate((source,landing,marker)):
        if not name:continue
        keep=group==i
        lookup=np.cumsum(keep,dtype=np.int32)-1
        verts=xyz[keep]
        indices=lookup[vi[loopgroup==i]]
        sizes=size[facegroup==i]
        starts=np.cumsum(sizes,dtype=np.int32)-sizes
        dst=bpy.data.meshes.new(name+'_Mesh')
        dst.vertices.add(len(verts))
        dst.vertices.foreach_set('co',verts.ravel())
        dst.loops.add(len(indices))
        dst.loops.foreach_set('vertex_index',indices)
        dst.polygons.add(len(starts))
        dst.polygons.foreach_set('loop_start',starts)
        dst.polygons.foreach_set('use_smooth',np.zeros(len(starts),np.bool_))
        dst.materials.append(old.materials[0])
        dst.update(calc_edges=True)
        if i:
            piece=bpy.data.objects.new(name,dst)
            piece.parent=obj.parent
            obj.users_collection[0].objects.link(piece)
        else:
            obj.data=dst
    if not old.users:bpy.data.meshes.remove(old)

def _foundation():
    # Use the real continuity chassis under the grey boxes. Sharing it lets
    # each builder test their own layer against real sockets and cast shadows.
    master=_collection('BASE_Shared')
    k=lib._Kit('BASE');k.collection=master
    stage=k.empty('Datum');stage.name=STAGE
    before=set(bpy.data.objects)
    lm=lib.eagle('LM_Core',glass=False)
    lm.parent=stage
    cab=lib.lm_cabin('CAB_Core',program='66',verb='06',noun='60',rows=('','',''),alarm=False,quantity=True)
    cab.parent=lm
    # The shared exterior has solid sections behind the insert, including
    # a temporary cap at y=-1.21. Remove only the internal blocking faces.
    for n in ('LM_Core.Pressure core','LM_Core.Cabin wall'):
        m=ob(n).data
        import bmesh
        bm=bmesh.new();bm.from_mesh(m)
        y=min(v.co.y for v in bm.verts)
        keep=[f for f in bm.faces if all(abs(v.co.y-y)<.0001 for v in f.verts)]
        if n.endswith('Cabin wall'):
            keep=[f for f in bm.faces if not all(abs(v.co.y-y)<.0001 for v in f.verts)]
        bmesh.ops.delete(bm,geom=keep,context='FACES')
        bm.to_mesh(m);bm.free()
    for j in range(0,247):
        lm.location,lm.rotation_euler=pose(j)
        lm.keyframe_insert('location',frame=j)
        lm.keyframe_insert('rotation_euler',frame=j)
    lib.key_touchdown(lm,317,cabin=cab)
    _linear(lm)
    for j,a,b in NUDGE:
        ob(ACA).rotation_euler=(rad(a),rad(b),0.)
        ob(ACA).keyframe_insert('rotation_euler',frame=j)
    # Panel 1. A small reconstructed P66 trim, not telemetry. Keep the
    # larger, backlit movement for the contact signal alone.
    tapes=sorted((o for o in ob('CAB_Core.Panel1').children
                  if o.name.startswith('CAB_Core.Cursor') and o.location.z>0),
                 key=lambda o:o.location.x)
    for ptr,keys in zip(tapes,(
        [(190,.0526),(215,.0521),(233,.0503),(243,.0506),(262,.0525),(284,.0519)],
        [(170,.0684),(219,.0692),(253,.0699),(295,.0713)],
        [(187,.0754),(231,.0751),(253,.0746),(278,.0752)])):
        for j,v in keys:
            ptr.location.z=v
            ptr.keyframe_insert('location',index=2,frame=j)
    ground=lib.tranquility('SITE_Core',contact_frame=317)
    ground.parent=stage
    _sort_fragments(FIELD_ROCKS,LAND_ROCKS,TALUS)
    _sort_fragments(FIELD_GRIT,LAND_GRIT)
    dust=lib.dust_sheet('FLOW_Core',location=DUST_HANDOFF,cutoff=353)
    dust.parent=stage
    nt=dust.data.materials[0].node_tree
    sock=nt.nodes[DENSITY].outputs[0]
    for f,pos,d in DUST_PASS:
        dust.location=pos
        dust.keyframe_insert('location',frame=f)
        sock.default_value=d
        sock.keyframe_insert('default_value',frame=f)
    for fc in nt.animation_data.action.fcurves:
        if DENSITY in fc.data_path:fc.extrapolation='CONSTANT'
    # Fully outside the continuing particle front. Do not keep transparent
    # camera intersections costing time in the two final shots.
    for f,b in ((394,False),(395,True)):
        dust.hide_render=b
        dust.keyframe_insert('hide_render',frame=f)
    earth=lib.earth('ORB_Core',segments=160)
    earth.parent=stage
    for o in set(bpy.data.objects)-before:
        for c in list(o.users_collection):c.objects.unlink(o)
        master.objects.link(o)
    for a in bpy.data.actions:on_J(a)
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()

# Camera recipes. For LM views, eye and aim are LOCAL to the vehicle.
# S6 uses a world bearing instead of pointing down at the subject.
S2_EYE=(.377,-1.648,5.183)
S2_AIM=(.182,-1.923,5.193)
S3_EYE=(-1.70,8.67,.302)
S3_AIM=(-1.704,4.34,.461)
S4_EYE=(-16.29,1.85,1.28)
S4_AIM=(-17.685,3.307,.106)
S5_EYE=(-.151,-1.503,4.744)
S5_AIM=(.33,-1.626,4.57)
S6_EYE=(7.25,-9.29,1.82)
S6_AZ=298.6
S6_EL=23.7
def direction(az,el):
    a,b=rad(az),rad(el)
    return Vector((sin(a)*cos(b),cos(a)*cos(b),sin(b)))
LENS={'S1':34.58,'S2':76.,'S3':46.5,'S4':69.5,'S5':48.,'S6':10.3}
CAMERA={
'S1':(RIGHT_EYE,RIGHT_AIM,None,0.),
'S2':(S2_EYE,S2_AIM,LAMP1,9.),
'S3':(S3_EYE,S3_AIM,RIGHT_LOAD,13.),
'S4':(S4_EYE,S4_AIM,STONE_FOCUS,8.5),
'S5':(S5_EYE,S5_AIM,ACA_POS,10.),
'S6':(S6_EYE,Vector(S6_EYE)+direction(S6_AZ,S6_EL),None,0.)}
def camera_matrix(sid,f):
    eye,aim,focus,ap=CAMERA[sid]
    if sid=='S5':
        # A few centimetres to see past the cuff while the wrist relaxes.
        t=max(0,min(1,(f-20)/133))
        u=t*t*(3-2*t)
        eye=Vector(eye)+Vector((-.048,.055,.123))*u
        aim=Vector(aim)+Vector((.012,.007,.029))*u
    M=Matrix.Translation(eye) @ (Vector(aim)-Vector(eye)).to_track_quat('-Z','Y').to_matrix().to_4x4()
    if sid=='S2':M=M @ Matrix.Rotation(rad(-4.),4,'Z')
    if sid in ('S1','S2','S5'):M=lm_matrix(sid,f) @ M
    return M
def _cameras():
    c=_collection('BASE_Cameras')
    for sid,(eye,aim,focus,ap) in CAMERA.items():
        cd=bpy.data.cameras.new('CAM_'+sid)
        o=bpy.data.objects.new(cd.name,cd)
        c.objects.link(o)
        cd.sensor_width=36.;cd.sensor_fit='HORIZONTAL';cd.lens=LENS[sid]
        cd.clip_start=.009;cd.clip_end=1.e9
        cd.dof.use_dof=bool(ap)
        o.rotation_mode='QUATERNION'
        if ap:cd.dof.aperture_fstop=ap;cd.dof.aperture_blades=9
        frames=range(FRAMES[sid]+2) if sid in ('S1','S2','S5') else [1,FRAMES[sid]]
        for f in frames:
            M=camera_matrix(sid,f)
            o.location=M.translation;o.rotation_quaternion=M.to_quaternion()
            for path in ('location','rotation_quaternion'):o.keyframe_insert(path,frame=f)
            if ap:
                point=world(sid,f,focus) if sid in ('S2','S5') else Vector(focus)
                cd.dof.focus_distance=-(M.inverted() @ point).z
                if sid=='S5':cd.dof.keyframe_insert('focus_distance',frame=f)
        _linear(o)
    bpy.context.scene.camera=ob('CAM_S1')

def _light():
    sc=bpy.context.scene
    sc.world=bpy.data.worlds.new('BASE_Vacuum')
    sc.world.use_nodes=True
    sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0.
    l=bpy.data.lights.new('BASE_Sun','SUN')
    l.energy=SUN_POWER;l.angle=rad(SUN_ANGLE);l.color=(1.,.965,.918)
    o=bpy.data.objects.new(l.name,l)
    bpy.context.scene.collection.objects.link(o)
    o.rotation_euler=(-Vector(LM_SUN)).to_track_quat('-Z','Y').to_euler()
    o.location=(10,0,10)
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=2.2

def _blockout():
    from json import load
    with open(os.path.join(os.path.dirname(__file__),'regions.json')) as file:
        regions=load(file)
    for reg in regions:
        code=reg['id']
        k=lib._Kit('PROXY_'+code);k.collection=_collection('PROXY_'+code)
        grey=k.mat('Neutral','77716A')
        # Wire envelopes mark the major masses whose shared geometry already
        # renders. Only the approximate added dressing goes into the negative.
        def box(name,ctr,dims,parent=None,material=None,angle=(0,0,0),wire=False):
            o=k.box(name,ctr,dims,material or grey,parent,angle)
            if wire:o.hide_render=True;o.display_type='WIRE'
            return o
        def mark(n,p,d,parent=None):return box(n,p,d,parent,wire=True)
        lm=ob(FLIGHT);site=ob(GROUND);cab=ob(CABIN)
        if code=='RANGE':
            mark('Plain',(0,0,-.57),(240,240,1),site)
            mark('West shoulder',(-47,26,.15),(16,38,1.65),site)
            mark('World',(0,0,0),(2*EARTH_R,)*3,ob(PLANET))
        if code=='PRESS':
            mark('Toe',RIGHT_LOAD,(1.03,1.03,.08),site)
            mark('Plateau',(0,0,-.16),(12,12,.28),site)
        if code=='STONE':mark('Split',STONE_CENTRE,(.56,.43,.33),site)
        if code=='GRIT':
            mark('Rise',(-17.6,3.4,-.16),(2.6,2.1,.31),site)
            for x,y,t in ((-17.45,3.715,.029),(-17.23,3.309,.04),(-17.715,3.82,.024),(-17.957,3.23,.035)):
                box('Chip',(x,y,height(x,y)-.004),(t*.75,t*.58,t*.48),site,k.mat('Chip','383332',0,.91),(.12,.32,t*77))
        if code=='FOOT':mark('Dish',(0,0,-.01),(.94,.94,.178),ob(RIGHT_JOINT))
        if code=='GEAR':
            for leg in LEGS:mark(leg,(0,-3.476,1.48),(.22,1.34,2.845),ob('LM_Core.'+leg+' gear'))
        if code=='DESCENT':mark('Octagon',(0,0,2.405),(4.29,4.29,1.65),lm)
        if code=='ASCENT':
            mark('Module',(0,0,5.09),(4.29,4.,3.76),lm)
            mark('Equipment',(0,1.505,4.78),(2.1,1,1.62),lm)
        if code=='PORT':
            mark('Glass',(-.66,-1.794,5.056),(.54,.34,.54),cab)
            l=bpy.data.lights.new('PROXY_PORT_Warm','AREA')
            l.shape='DISK';l.size=.19;l.energy=.78;l.color=(1.,.545,.235)
            k._obj('Lamp',l,READ_LIGHT,(Vector(READ_TARGET)-Vector(READ_LIGHT)).to_track_quat('-Z','Y'),cab)
        if code=='BLUE':
            mark('Panel',PANEL1[0],PANEL1[2],cab)
            mark('Cap',LAMP1,(.025,.005,.025),cab)
        if code=='CHECK':
            mark('Switches',PANEL5[0],PANEL5[2],cab)
            l=bpy.data.lights.new('PROXY_CHECK_Panel','AREA')
            l.energy=CHECK_WATTS;l.spread=CHECK_SPREAD;l.shape='RECTANGLE';l.size=.24;l.size_y=.07;l.color=(.91,.96,1.)
            k._obj('Lamp',l,CHECK_LIGHT,(Vector(ACA_POS)-Vector(CHECK_LIGHT)).to_track_quat('-Z','Y'),cab)
            card=box('Card',CHECK_CARD,(.113,.003,.126),cab,k.mat('Card','8E8572'),CHECK_ROT)
            box('Rail',(0,-.005,0),(.121,.007,.136),card,k.mat('Rail','464447'))
            box('Clip',(0,.004,.055),(.062,.006,.014),card,k.mat('Clip','797A77',.84,.38))
            for i in range(9):
                box('Rule',(0,.00155,.0435-i*.011),(.092,.0001,.0008),card,k.mat('Ink','413C34'))
        if code=='HAND':
            p=ob(ACA)
            mark('Stick',GRIP_ON_PIVOT,(.04,.04,.131),p)
            # A shared hand is a more useful grip check than a mitten box.
            g=lib.iva_glove('PROXY_HAND.Gauntlet',location=WRIST,right=True,grip=True)
            g.parent=p
            for o in [g]+list(g.children_recursive):
                for c in list(o.users_collection):c.objects.unlink(o)
                k.collection.objects.link(o)
            box('Sleeve',(-.039,.283,.104),(.12,.14,.113),p,k.mat('Cuff','ABA595'))

        if code=='LIFE':
            mark('Skim',(0,0,.021),(56,56,.21),ob(DUST))

def build_base():
    s=bpy.context.scene;r=s.render
    r.engine='CYCLES';r.resolution_x=3840;r.resolution_y=2160
    r.resolution_percentage=100;r.fps=FPS;r.fps_base=1
    r.compositor_device='CPU'
    s.cycles.samples=128;s.cycles.use_denoising=True
    s.cycles.device='GPU'
    s.cycles.max_bounces=6;s.cycles.diffuse_bounces=3;s.cycles.glossy_bounces=3
    s.cycles.transparent_max_bounces=10
    r.use_motion_blur=False
    s.unit_settings.system='METRIC'
    s.frame_start=1;s.frame_end=216
    _light();_foundation();_cameras();_blockout()
    s.frame_set(1)

def setup_shot(shot_id):
    s=bpy.context.scene
    s.camera=ob('CAM_'+shot_id)
    s.frame_start=1;s.frame_end=FRAMES[shot_id]
    offset=START[shot_id]-1
    _offset_actions(offset)
    # Moving coordinate origin for the instrument macro ONLY. Same distances,
    # surfaces, airborne machine, relative movement and incident light.
    dat=ob(STAGE);dat.animation_data_clear();dat.location=(0,0,0)
    if shot_id=='S2':
        for f in range(0,FRAMES[shot_id]+2):
            dat.location=Vector(INSERT_ORIGIN)-Vector(pose(offset+f)[0])
            dat.keyframe_insert('location',frame=f)
        _linear(dat)
    s['J_start']=offset+1
    s.frame_set(1)
    bpy.context.view_layer.update()
