"""Nose to nose. Single instrumented vehicle, SI units. See CONTRACT.md.
The origin is the centre of the LM mating face before ejection. +Z = away
from stage. The camera and the vehicle are inertial neighbours, Earth moves.
All shot-dependent work is keyed at assembly time. No render callbacks.
"""
import bpy, math
from math import radians as rad, pi, cos, sin, exp
from mathutils import Vector as V, Quaternion as Q
import shared as sh

FPS=24
FRAMES=dict(S1=70,S2=105,S3=70,S4=71,S5=185,S6=61)
START=dict(S1=1,S2=71,S3=176,S4=246,S5=317,S6=502)
IDS='JET STAGE MOUNTS PANELS FOIL EAGLE SERVICE ARRAY MIRROR PROBE DROGUE EARTH LIFE'.split()
# Saturn stations in Stack (also SIVB.Datum). To world Z subtract ZERO.
IU=84.783
ADAPTER=85.697
HINGE=87.767
SM=94.232
LM=sh.SV_LM_Z
J2=sh.SV_III_J2_Z
R_STAGE=3.300
R_SM=sh.CSM_DIAMETER/2
R_BELL=sh.SV_J2_EXIT/2
R_BORE=sh.LM_DOCK_BORE/2
DOCK=sh.LM_DOCK_Z
NOSE=sh.CSM_DOCK_Z
ZERO=LM+DOCK
WELL=sh.LM_CAPTURE_Z
STROKE=sh.CSM_PROBE_EXTENSION-(DOCK-WELL)
BELL_Z=J2-ZERO
MOUNT_Z=LM+sh.LM_HINGE[2]
TRUNNION_R=3.179
SHOE_R=3.222
SHOE_Z=MOUNT_Z-.0465
SPRING_TIME=.52
SPRING_STROKE=.0546
PANEL_SPEED=2.5
CONTACT_SPEED=.030
EXTRACT_SPEED=.21
CUTOFF=36   # S1
SEPARATE=12 # S2
RCS_OFF=66  # finite forward impulse, then free flight
THROW=35
CAPTURE=36  # S5
LOCK=CAPTURE+6*FPS # six seconds from capture to lock
EJECT=-743  # S6, release in the keyed pre-roll. Cut 31 s into the drift.
def polar(r,deg,z):
    a=rad(deg)
    return V((r*cos(a),r*sin(a),z))
def unit(deg,el):
    return polar(cos(rad(el)),deg,sin(rad(el)))
def rx(d): return Q((1,0,0),rad(d))
def ry(d): return Q((0,1,0),rad(d))
def rz(d): return Q((0,0,1),rad(d))
def ease(t):
    t=max(0.,min(1.,t))
    return t*t*(3-2*t)
SUN_DIR=tuple(unit(-72,17))
SUN_ENERGY=4.5
SUN_DIAMETER=.525
# Earth direction from stack (angle from X, elevation), sub-spacecraft
# latitude/longitude, local solar azimuth, orbital angular rate (deg/s).
# S1 axis solved for Sun 12 degrees above apparent limb and v 7.37 deg up.
def injection():
    e=-7.37
    half=math.asin(sh.EARTH_R/(sh.EARTH_R+320900))
    c=(cos(half+rad(12))-sin(rad(17))*sin(rad(e)))/(cos(rad(17))*cos(rad(e)))
    return -72-math.degrees(math.acos(c)),e
# Set the angular distance of the centre from antisolar exactly.
def nadir(sep,el):
    a=math.acos((cos(rad(sep))+sin(rad(el))*sin(rad(17)))/(cos(rad(el))*cos(rad(17))))
    return 108+math.degrees(a),el
ORBIT={
 'S1':(*injection(),9,-164,69,.092),
 'S2':(*nadir(19,-11),29,-90,110,.029),
 'S3':(*nadir(16,-13),30,-87,114,.025),
 'S4':(*nadir(12,-15),31,-82,120,.021),
 'S5':(*nadir(12,-15),31,-82,120,.021),
 'S6':(128.5,2.4,27,-55,264,.005)}
DISC=dict(S1=2*math.degrees(math.asin(sh.EARTH_R/(sh.EARTH_R+320900))),S2=54,S3=51,S4=46,S5=46,S6=23)
RANGE={s:sh.EARTH_R/sin(rad(d/2)) for s,d in DISC.items()}

# Camera, aim, end camera, end aim, lens. Angle = direction of projected
# stack +Z measured up from horizontal screen right, except S3 (see view).
CAM={
 'S1': (polar(3.78,92.4,BELL_Z-3.31),V((0,0,BELL_Z+.21)),polar(3.48,89.4,BELL_Z-3.14),V((0,0,BELL_Z+.08)),34,14),
 'S2': (polar(22,-16.5,8.9),V((0,0,.78)),polar(22.8,-15,9.2),V((0,0,1.06)),32,11),
 'S3': (V((5.9,-9.,50.5)),V((0,-1.9,28.5)),V((5.5,-8.15,50.7)),V((0,-1.6,28.2)),45,14),
 'S4': (polar(4.86,-23,.17),V((0,0,.27)),polar(4.7,-25.5,.25),V((0,0,.32)),50,21),
 'S5': (polar(1.44,-41.3,.129),V((.173,-.190,.147)),polar(1.47,-43.4,.078),V((.339,-.311,.019)),48,58),
 'S6': (polar(22.4,-35.6,10.58),V((0,0,6.51)),polar(22.55,-36.15,10.15),V((0,0,6.81)),32,15)}
SUBJECT={'S1':(0,0,BELL_Z),'S2':(0,0,1.9),'S3':(0,-3.8,33.8),'S4':(0,0,.097),'S5':(.216,-.287,.086),'S6':(0,0,6.21)}
def view(p,aim,angle):
    q=(V(aim)-V(p)).to_track_quat('-Z','Y')
    return q @ rz(90-angle)

def part(name):
    """Original shared path without 'SV.', e.g. part('CSM.Root')."""
    return _parts[name]
def collection(rid):
    return bpy.data.collections[rid]
def on_shot(fn):
    """Register fn(sid) to key NEW parts after base motion, before frame_set."""
    _hooks.append(fn)
    return fn
def linear(ob):
    if ob.animation_data and ob.animation_data.action:
        for curve in ob.animation_data.action.fcurves:
            for k in curve.keyframe_points: k.interpolation='LINEAR'
    return ob
def keypose(o,f,loc=None,rot=None):
    if loc is not None:
        o.location=loc
        o.keyframe_insert('location',frame=f)
    if rot is not None:
        o.rotation_mode='QUATERNION'
        if rot.dot(o.rotation_quaternion)<0: rot=-rot
        o.rotation_quaternion=rot
        o.keyframe_insert('rotation_quaternion',frame=f)
def jet(quad,number):
    """SM RCS exit at local Z .254, +Z points downstream. quad A..D."""
    return next(c for c in part('CSM.Quad '+quad).children if c.name.split('Jet ')[-1].split('.')[0]==str(number))
_parts={}
_hooks=[]
def group(o,rid):
    c=collection(rid)
    for other in list(o.users_collection):
        if other!=c: other.objects.unlink(o)
    if c not in o.users_collection[:]: c.objects.link(o)
    return o
def _fleet():
    # Manufacture each assembly just once. Keep the shared shapes as the
    # structural blocks. All detailed packages can build against real seats.
    sh.saturn('SV',location=(0,0,-ZERO),parts=('SIVB','SLA','CSM'),payload=True)
    owners={}
    for ob in bpy.data.objects:
        if ob.name.startswith('SV.'):
            _parts[ob.name[3:]]=ob
            owners[ob]='STAGE'
    for path,rid in [('J2.1','JET'),('SLA','PANELS'),('LM.Eagle','EAGLE'),('LM.Descent','FOIL'),
                     ('CSM.Root','SERVICE'),('CSM.CM','MIRROR'),('CSM.Antenna axis','ARRAY'),('CSM.Probe','PROBE')]:
        root=part(path)
        for ob in [root,*root.children_recursive]: owners[ob]=rid
    for name,ob in _parts.items():
        short=name.split('.')[-1 if not name.split('.')[-1].isdigit() else -2]
        if ob.parent==part('SIVB.Datum') and short in ('Ejection spring','Pin','Clamp','Hinge','Latch','Collar','Dark liner','Longerons'):
            owners[ob]='MOUNTS'
        if ob.parent==part('LM.Ascent') and short in ('Dock rim','Drogue','Capture well','Capture seal','Latch stud','Capture rib','Tunnel seam','Tunnel seal','Ring lip','Inboard seal','Drogue edge','Well rim','Ring fastener','Tunnel tab','Latch'):
            owners[ob]='DROGUE'
        if ob.parent==part('CSM.CM') and short in ('Docking collar','Docking latch','Docking tunnel','Latch pivot','Ring fastener','Tunnel seal','Forward hatch','Recess','Hatch cap'):
            owners[ob]='PROBE'
    # Isolate shared material and mesh users by package. Keep original paths
    # in the registry, so additions never depend on Blender's numeric suffixes.
    meshes={}; mats={}
    for path,ob in _parts.items():
        rid=owners[ob]
        ob.name=rid+'_'+path
        group(ob,rid)
        if not ob.data: continue
        orig=ob.data
        if orig not in meshes: meshes[orig]={}
        use=meshes[orig]
        if rid not in use:
            me=orig.copy() if use else orig
            use[rid]=me
            me.name=ob.name
            for i,m in enumerate(me.materials):
                if not m: continue
                src=m.get('source',m.name)
                if (rid,src) not in mats:
                    mat=m.copy() if 'source' in m else m
                    mat['source']=src
                    mat.name=rid+'_'+src[3:]
                    mats[rid,src]=mat
                me.materials[i]=mats[rid,src]
        ob.data=use[rid]
    for im in bpy.data.images:
        if im.name.startswith('SV.'): im.name='FOIL_'+im.name[3:]
    # Nominal shared fastener heads sit 2.5 mm proud of DOCK. Bury them
    # just under the face, so even an undressed rim can mate at full stroke.
    for ob in collection('DROGUE').objects:
        if ob.name.startswith(('DROGUE_LM.Latch stud','DROGUE_LM.Ring fastener')):
            ob.location.z-=.00260
        elif ob.name.startswith('DROGUE_LM.Inboard seal'):
            ob.location.z-=.00210
    # A small crown allows the probe to rock on its pilot without the
    # flat 48 mm end striking through the receiving plane. Keep datum .680.
    pilot=part('CSM.Pilot')
    me=pilot.data
    n=96
    rings=[(.055,-.020),(.0252,.0176),(.024,.0187),(.0226,.0191)]
    vv=[(r*cos(i*2*pi/n),r*sin(i*2*pi/n),z) for r,z in rings for i in range(n)]
    tip=len(vv)
    vv.append((0,0,.02))
    ff=[(j+i,j+(i+1)%n,j+(i+1)%n+n,j+i+n) for j in range(0,tip-n,n) for i in range(n)]
    ff.extend((tip-n+i,tip-n+(i+1)%n,tip) for i in range(n))
    ff.append(tuple(reversed(range(n))))
    me.clear_geometry()
    me.from_pydata(vv,[],ff)
    me.polygons.foreach_set('use_smooth',[True]*(len(ff)-1)+[False])
    me.update()
    pilot.modifiers.clear()
    # Make attachment datums for the four release plungers. Keep their
    # guideways on the stage. Local +X out, +Z along the spring stroke.
    for i in range(4):
        name='Release'+str(i+1)
        o=bpy.data.objects.new('MOUNTS_'+name,None)
        collection('MOUNTS').objects.link(o)
        o.parent=part('SIVB.Datum')
        o.location=polar(SHOE_R,i*90,SHOE_Z)
        o.rotation_euler.z=i*pi/2
        _parts[name]=o
        _parts['Pin'+str(i+1)]=min((ob for ob in collection('MOUNTS').objects
                                    if ob.name.startswith('MOUNTS_Pin')),
                                   key=lambda pin:(pin.location-o.location).length)
    # Preserve prior extension at tangency. The shared coverless assembly
    # already supplies the fold and the 180-degree initial roll.
    for i in range(4):
        parent=part('Door'+str(i+1))
        _parts['Panel'+str(i+1)]=next(iter(parent.children))
    for n in 'ABCD':
        for i in range(1,5): _parts['Jet'+n+str(i)]=jet(n,i)
def _earth():
    global _initial
    initial=sh.earth('EARTH_Atlas',direction=(0,0,-1),distance_m=RANGE['S2'],lat_deg=29,lon_deg=-90,
                   north=(0,1,0),sun_dir=SUN_DIR,segments=320)
    _initial=initial.children[0].rotation_quaternion.copy()
    _parts['Earth']=initial
    for o in [initial,*initial.children_recursive]: group(o,'EARTH')
    for o in initial.children:
        if o.name.endswith('.Air'): o.data.materials[0].name='EARTH_EMIT_Air'
def earth_pose(sid,f):
    a,e,lat,lon,az,rate=ORBIT[sid]
    t=(f-(1+FRAMES[sid])*.5)/FPS
    u=-unit(a,e)
    S=V(SUN_DIR)
    # Project the Sun onto the local horizon to recover geographic north.
    north=Q(u,rad(az)) @ (S-u*u.dot(S)).normalized()
    east=north.cross(u)
    axis=u.cross(east*cos(rad(10))+north*sin(rad(10))).normalized()
    q=Q(axis,rad(t*rate))
    distance=RANGE[sid]+t*dict(S1=1350,S2=4800,S3=4700,S4=4550,S5=4550,S6=3300)[sid]
    c=-distance*(q@u)
    _,basis,_=sh._planet_basis(c,c,1,1,lat,lon,north)
    # Nearly fixed inertial globe for these short takes, plus sidereal spin.
    return c,Q(basis@V((0,0,1)),rad(t*.004178))@basis@_initial.inverted()
def extract(f):
    # Constant speed after a 55 mm spring stroke. Accelerate then coast.
    t=max((f-EJECT)/FPS,0)
    d=SPRING_TIME
    return EXTRACT_SPEED*(t*t/(2*d) if t<d else t-.5*d)
def retract(f):
    # Ease through the initial shock absorption into a nearly steady pull.
    # No time scaling between first contact and the flange seat.
    return ease((f-CAPTURE)/(LOCK-CAPTURE))
def gap(f):
    return STROKE*(1-retract(f))+max(CAPTURE-f,0)*CONTACT_SPEED/FPS
def align(f):
    # Small damped nutation about the seated pilot. One correction on the
    # approach, compliant and increasingly constrained after capture.
    t=(f-CAPTURE)/FPS
    m=exp(-max(t,0)*1.7)*(1-retract(f))
    return rx(.36*m*sin(5*t+.6))@ry(.33*m*cos(5*t))@rz(.39*m*sin(3.5*t+.55))
DOCK_ROT=rz(60)@ry(180)
def csm_pose(sid,f):
    if sid in ('S1','S2'):
        t=max(0,(f-SEPARATE)/FPS) if sid=='S2' else 0.
        burn=min(t,(RCS_OFF-SEPARATE)/FPS)
        return V((0,0,SM+.061*burn*(t-.5*burn))),rz(180)
    if sid=='S3':
        t=(f-1)/FPS
        # Check the rate briefly around the pulse, then coast at the new rate.
        check=max(0,t-47/FPS)
        pulse=min(check,.25)
        phi=120+1.75*t-1.12*pulse*(check-.5*pulse)
        r=rx(phi)@rz(180-phi/3)
        center=V((0,-.2+.05*t,ZERO+36+.135*t))
        return center-r@V((0,0,3.3)),r
    if sid=='S4':
        t=(f-1)/FPS
        u=min(1.,(f-1)/(FRAMES[sid]-1))
        d=.757-CONTACT_SPEED*t if f<72 else .669
        target=V((.045-.04*ease(u),.016+.033*sin(u*pi)-.022*u,ZERO+d))
        r=rx(.61-.8*ease(u))@ry(.55*sin(u*pi+.33))@rz(1.04-1.0*ease(u))@DOCK_ROT
        return target-r@V((0,0,NOSE)),r
    if sid=='S5':
        r=align(f)@DOCK_ROT
        pilot=V((.003*max(0,1-f/CAPTURE),.007*max(0,1-f/CAPTURE),LM+WELL+max(0,CAPTURE-f)*CONTACT_SPEED/FPS))
        return pilot-r@V((0,0,NOSE+sh.CSM_PROBE_EXTENSION-STROKE*retract(f))),r
    return V((0,0,ZERO+NOSE+extract(f))),DOCK_ROT
def door_pose(sid,i,f):
    # i=0..3, Door1..4. Origin is hinge, then motion about approximate CM.
    a=i*90
    seat=polar(R_STAGE,a,0)
    if sid=='S1': f=0
    if sid not in ('S1','S2'): return polar(1250+i*30,a,-450),rz(a+90)@rx(160+i*23)
    speed=45*FPS/(THROW-SEPARATE)
    h=max(f-SEPARATE,0)
    q=rz(a+90)@rx(min(45,speed*h/FPS))
    if f<=THROW: return seat,q
    t=(f-THROW)/FPS
    rate=(39,45,41,43)[i]
    r=q@rx(rate*t)@ry((1.7,-3.4,2.3,-1.1)[i]*t)@rz((3,-2,-4,1)[i]*t)
    pivot=V((0,.88,2.96))
    v=PANEL_SPEED*unit(a,-20)
    return seat+q@pivot+v*t-r@pivot,r
def _animate(sid):
    cs=part('CSM.Root'); lm=part('LM.Eagle'); probe=part('CSM.Probe')
    hga=part('CSM.HGA'); planet=part('Earth')
    doors=[part('Door'+str(i)) for i in range(1,5)]
    heads=[part('Release'+str(i)) for i in range(1,5)]
    pins=[part('Pin'+str(i)) for i in range(1,5)]
    moving=[cs,lm,probe,hga,planet,*doors,*heads,*pins]
    for o in moving: o.animation_data_clear()
    # Released shells have long since left the field. Cull without
    # changing the visibility of parts deliberately replaced by builders.
    for o in doors: o.scale=(1.,)*3 if sid in ('S1','S2') else (1.e-5,)*3
    for f in (*range(EJECT-1,EJECT+16),0,217):
        stroke=min(SPRING_STROKE,extract(f)) if sid=='S6' else 0.
        pull=.048*ease((f-EJECT+1)/3) if sid=='S6' else 0.
        for i,(head,pin) in enumerate(zip(heads,pins)):
            keypose(head,f,polar(SHOE_R,i*90,SHOE_Z+stroke))
            keypose(pin,f,polar(3.264,i*90,87.656-pull))
    if sid=='S6':
        for f in range(EJECT-1,EJECT+16):
            keypose(cs,f,*csm_pose(sid,f))
            keypose(lm,f,(0,0,LM+extract(f)))
    for f in range(0,218):
        keypose(cs,f,*csm_pose(sid,f))
        if f in (0,217) or sid=='S6':
            keypose(lm,f,(0,0,LM+(extract(f) if sid=='S6' else 0)))
        if f in (0,217) or sid=='S5':
            travel=(retract(f) if sid=='S5' else int(sid=='S6'))*STROKE
            keypose(probe,f,(0,0,NOSE-travel))
        if f in (0,217) or sid=='S2':
            for i,ob in enumerate(doors): keypose(ob,f,*door_pose(sid,i,f))
            hga.rotation_euler.x=-pi*.5*(ease((f-32)/64) if sid=='S2' else int(sid!='S1'))
            hga.keyframe_insert('rotation_euler',index=0,frame=f)
        if f%8==0 or f==217: keypose(planet,f,*earth_pose(sid,f))
    for o in moving: linear(o)
    for fn in _hooks:
        module=fn.__module__.rsplit('.',1)[-1]
        if module.startswith('region_') and 'PROXY_'+module[7:].upper() in bpy.data.collections:
            continue
        fn(sid)
def _cameras():
    for sid,(p,a,p2,a2,lens,ang) in CAM.items():
        data=bpy.data.cameras.new('CAM_'+sid)
        cam=bpy.data.objects.new('CAM_'+sid,data)
        bpy.context.scene.collection.objects.link(cam)
        data.lens=lens; data.sensor_width=36; data.clip_start=.005; data.clip_end=1.e9
        data.dof.use_dof=True
        data.dof.aperture_fstop=11 if sid in ('S1','S4','S5') else 8
        for f,pt,aim in [(1,p,a),(FRAMES[sid],p2,a2)]:
            keypose(cam,f,pt,view(pt,aim,ang))
            data.dof.focus_distance=(pt-aim).length
            data.keyframe_insert('dof.focus_distance',frame=f)
        linear(cam);linear(data)
def _blocks():
    # Only blocks for the additional work. Real factory masses remain in
    # every build. A successful region removes only its disposable proxies.
    k=sh._Kit('BLOCK')
    metal=k.mat('Dural',sh.DURAL,.55,.32)
    dark=k.mat('Carbon',sh.CARBON,.22,.36)
    biscuit=k.mat('Liner','86765E',.38,.46)
    def block(rid,par,xyz,size,m=metal,angle=0):
        k.collection=collection('PROXY_'+rid)
        return k.box(rid,xyz,size,m,part(par),(0,0,angle))
    for i in range(4):
        a=i*pi/2
        block('MOUNTS','Release'+str(i+1),(.009,0,-.05),(.051,.116,.100),metal)
        block('PANELS','Panel'+str(i+1),(0,-2.6,3.33),(.082,.105,.088),biscuit)
        block('SERVICE','CSM.Quad '+'ABCD'[i],(0,-.113,.032),(.321,.121,.35))
        block('EAGLE','LM.Ascent',polar(1.02,90*i+45,5.89),(.22,.29,.1),dark,a)
        block('FOIL','LM.Descent',polar(2.2,90*i,2.535),(.18,.21,.34),biscuit,a)
    block('STAGE','SIVB.Datum',(0,-3.282,76.52),(.35,.082,.63))
    block('MIRROR','CSM.CM',(0,-1.328,5.382),(.295,.043,.056))
    block('ARRAY','CSM.DishHead',(0,0,-.084),(.242,.152,.15))
    block('JET','J2.1',(.32,-.33,2.67),(.32,.19,.56))
    for i in range(3):
        k.collection=collection('PROXY_PROBE')
        k.cyl('PROBE',polar(.278,i*120-90,.244),.037,.067,biscuit,part('CSM.Probe'),(0,pi*.5,rad(i*120)),n=12,bevel=.003)
    for i in range(12):
        block('DROGUE','LM.Ascent',polar(.527,i*30,6.398),(.007,.033,.015),metal,rad(i*30))
    k.collection=collection('PROXY_LIFE')
    _flow_proxy(k)
def _flow_proxy(k):
    # Transparent, soft-edged gas and a few timing witnesses. All of these
    # live only until the LIFE package has been built.
    jet=part('J2.1')
    m=k.mat('LIFE_EMIT_test','ADCFFF')
    m.name='LIFE_EMIT_test'
    n=m.node_tree.nodes; link=m.node_tree.links.new
    tr=n.new('ShaderNodeBsdfTransparent')
    em=n.new('ShaderNodeEmission')
    geom=n.new('ShaderNodeNewGeometry')
    facing=n.new('ShaderNodeVectorMath'); facing.operation='DOT_PRODUCT'
    link(geom.outputs['Incoming'],facing.inputs[0]);link(geom.outputs['Normal'],facing.inputs[1])
    falloff=n.new('ShaderNodeMath'); falloff.operation='ABSOLUTE'
    link(facing.outputs[1],falloff.inputs[0])
    xyz=n.new('ShaderNodeTexCoord')
    sep=n.new('ShaderNodeSeparateXYZ')
    ramp=n.new('ShaderNodeValToRGB')
    cr=ramp.color_ramp
    cr.interpolation='EASE'
    cr.elements[0].color=(0,0,0,1)
    cr.elements[1].color=(.85,.90,1.,1)
    for t,c in [(.38,(.0007,.0015,.003)),(.65,(.012,.025,.054)),(.745,(.035,.071,.136)),(.81,(.12,.18,.31))]:
        cr.elements.new(t).color=(*c,1)
    link(xyz.outputs['Generated'],sep.inputs[0]); link(sep.outputs[2],ramp.inputs[0])
    mod=n.new('ShaderNodeVectorMath'); mod.operation='SCALE'
    link(ramp.outputs[0],mod.inputs[0]); link(falloff.outputs[0],mod.inputs['Scale'])
    link(mod.outputs[0],em.inputs[0])
    add=n.new('ShaderNodeAddShader')
    link(tr.outputs[0],add.inputs[0]);link(em.outputs[0],add.inputs[1])
    link(add.outputs[0],n['Material Output'].inputs[0])
    for i in range(3):
        a=.99-.11*i
        sh._csm_shell(k,'LIFE',[(a*r,z) for r,z in ((3.36,-5.4),(1.45,-1.3),(.965,-.062),(.796,.425),(.46,1.27),(.22,1.72),(.001,1.82))],m,jet,80)
    foil=k.mat('Foil','F4E5CD',.52,.26)
    bits=[k.box('Chip',(0,0,0),(.022*(1+i%3),.011*(1+i%2),.004),foil,None) for i in range(14)]
    # A turned-up corner on the principal fleck catches the Sun briefly.
    chip=bits[0]
    chip.data=chip.data.copy()
    for i in (1,5): chip.data.vertices[i].co.x-=.0051
    for i in (3,7):
        chip.data.vertices[i].co.y+=.0028
        chip.data.vertices[i].co.z+=.009
    chip.data.update()
    glow=k.mat('Puff','D0E3F5')
    glow.name='LIFE_EMIT_Puff'
    pr=glow.node_tree.nodes['Principled BSDF']
    pr.inputs['Emission Color'].default_value=(.73,.79,1.,1.)
    pr.inputs['Emission Strength'].default_value=.32
    pr.inputs['Alpha'].default_value=.22
    bursts={q:k.cyl('trim',(0,0,.505),.064,.54,glow,part('Jet'+q),n=24,r2=.135)
            for q in ['A1','A3','B3','C3','D3']}
    @on_shot
    def fade(sid):
        if 'PROXY_LIFE' not in bpy.data.collections: return
        m.node_tree.animation_data_clear()
        for f,v in [(1,.51),(13,.49),(27,.516),(CUTOFF-1,.49),(CUTOFF+5,.021),(70,.008)]:
            em.inputs[1].default_value=v if sid=='S1' else 0
            em.inputs[1].keyframe_insert('default_value',frame=f)
        for q,o in bursts.items():
            o.animation_data_clear()
            on=(sid=='S2' and q.endswith('3')) or (sid=='S3' and q in ('A1','C3'))
            o.hide_render=not on
            if not on: continue
            start=10 if sid=='S2' else 48
            end=RCS_OFF if sid=='S2' else start+5
            for f,w in [(start-1,0),(start,1),(start+4,.95),(end,.13 if sid=='S2' else 1),(end+1,0)]:
                o.scale=(w,)*3
                o.keyframe_insert('scale',frame=f)
            linear(o)
        for i,o in enumerate(bits):
            o.animation_data_clear()
            o.scale=(1,1,1)
            o.hide_render=(i>=dict(S1=4,S2=14,S3=9,S4=1,S5=0,S6=3)[sid])
            if o.hide_render: continue
            for f in (0,217):
                t=(f-1)/FPS
                if sid=='S1':
                    x=polar(1.37+.3*i+.19*t,41+i*38,BELL_Z+1.44-.73*i-1.5*t)
                elif sid=='S2':
                    x=polar(2.6+(1.28+.22*i)*max(0,t-.5),i*137,1.22+.11*i-.17*t)
                elif sid=='S3':
                    x=polar(3+.42*i+.27*t,37+137*i,2.9*i-1.27*t)
                elif sid=='S4':
                    x=V((1.10,-.458,.069))+V((.21,.48,.031))*(t-.75)
                    o.scale=(.61,.63,.13)
                else:
                    x=polar(3.9+.62*i+.035*t,-77+i*111,-3.9+.72*i-.11*t)
                keypose(o,f,x)
                if sid=='S4':
                    o.rotation_euler=(.98+3.1*(t-.75),.885+.53*(t-.75),.126-1.94*(t-.75))
                else:
                    o.rotation_euler=(i+3*t,2*i+4.1*t,.6*i-t)
                o.keyframe_insert('rotation_euler',frame=f)
            linear(o)
def build_base():
    _parts.clear(); _hooks.clear()
    s=bpy.context.scene
    s.render.engine='CYCLES'; s.cycles.device='GPU'
    s.cycles.samples=128; s.cycles.use_denoising=True
    s.cycles.max_bounces=8; s.cycles.diffuse_bounces=4; s.cycles.glossy_bounces=5
    s.cycles.transparent_max_bounces=10
    s.render.resolution_x=3840; s.render.resolution_y=2160; s.render.resolution_percentage=100
    s.render.fps=FPS; s.render.fps_base=1.
    s.render.compositor_device='CPU'
    s.render.use_motion_blur=True; s.render.motion_blur_shutter=.5
    s.view_settings.view_transform='AgX'; s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure=1.12
    s.world=bpy.data.worlds.new('Vacuum'); s.world.use_nodes=True
    s.world.node_tree.nodes['Background'].inputs[1].default_value=0.
    sun=bpy.data.lights.new('BASE_LAMP_Sun','SUN')
    sun.energy=SUN_ENERGY; sun.angle=rad(SUN_DIAMETER); sun.color=(1,.966,.918)
    o=bpy.data.objects.new(sun.name,sun)
    o.rotation_euler=V(SUN_DIR).to_track_quat('Z','Y').to_euler()
    s.collection.objects.link(o)
    for rid in IDS:
        for prefix in ('','PROXY_'): s.collection.children.link(bpy.data.collections.new(prefix+rid))
    _cameras(); _fleet(); _earth(); _blocks()
    s.camera=bpy.data.objects['CAM_S1']
    s.frame_start=1; s.frame_end=216
    s.frame_set(1)
def setup_shot(shot_id):
    sc=bpy.context.scene
    sc.camera=bpy.data.objects['CAM_'+shot_id]
    sc.frame_start=1; sc.frame_end=FRAMES[shot_id]
    sc['shot_id']=shot_id
    _animate(shot_id)
    sc.frame_set(1)
