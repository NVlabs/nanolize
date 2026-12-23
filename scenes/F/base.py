"""One man in Columbia • assembly and camera negative for F, 2460–2810.
All coordinates in metres. Absolute axes are the release tangent frame.
Build the shared flight hardware ONCE. Each package inherits its own meshes.
See CONTRACT.md before modifying them. Only setup_shot changes the epoch.
"""
import bpy, math, re
from math import sin,cos,pi,atan2,radians as rad,degrees,acos,sqrt
from mathutils import Vector as V, Quaternion as Q, Matrix
import shared

FPS=24
FRAMES={'S1':88,'S2':70,'S3':88,'S4':105}
FIRST={'S1':2460,'S2':2548,'S3':2618,'S4':2706}
LENS={'S1':42.,'S2':36.,'S3':41.,'S4':34.}
# FACTS lines 90–131, 143–179. Get 100:12:00 at S1 f19.
RELEASE=19
EPOCH={'S1':(1-RELEASE)/FPS,'S2':99.,'S3':428.,'S4':445.} # seconds after release
MOON_R=shared.MOON_R
ALTITUDE=116500.
ORBIT_R=MOON_R+ALTITUDE
SPEED=1626.
OMEGA=SPEED/ORBIT_R
DIP=degrees(acos(MOON_R/ORBIT_R))
SUN_DIR=(-sin(rad(12)),0.,cos(rad(12)))
SUN_ANGLE=rad(.525)
SUN_W=3.72
KICK=.12
LM_MASS=15279.
JET_N=445.
MATE=(0,0,13.410)
MATE_ROT=(0,pi,pi/3)
LM_SEAT=shared.LM_DOCK_Z
CM_SEAT=shared.CSM_DOCK_Z
RING_R=.518
BORE_R=.406
LM_CG=3.00  # inspection pivot, reconstructed
LM_W=shared.LM_WIDTH
DECK=shared.LM_DECK_Z
LM_FLOOR=1.58
APOTHEM=2.06
GEAR_R=shared.LM_PAD_R
PAD_D=shared.LM_PAD_D
PROBE_LEN=shared.LM_PROBE
BELL_LIP=.48
BELL_D=shared.LM_BELL_D
PORCH=(0.,-2.48,3.415)
HINGE=shared.LM_HINGE
RADAR=(0.,-1.987,shared.LM_RADAR_Z)
SBAND=(-1.882,-.161,6.174)
TARGET=(1.391,.041,5.951)
BEACON=(0.,-2.153,4.974)
CM_RADIUS=shared.CSM_DIAMETER/2
CM_Z=shared.CSM_CM_Z
SM_Z=shared.CSM_SM_Z
LEGS=('Front','Left','Aft','Right')
PADS=((0.,-GEAR_R,.10),(GEAR_R,0.,.10),(0.,GEAR_R,.10),(-GEAR_R,0.,.10))
QUADS=tuple((sx*1.665,sy*1.56,4.95 if sy<0 else 4.785) for sx in (-1,1) for sy in (-1,1))
JET_EXIT=.305
# LIFE gates. ALL FOUR -Z exits act together to check separation.
# Index pairs include both ends. At the rated thrust, 20 open frames remove
# about .097 m/s. The remaining outward component is under 3 cm/s.
CHECK=((16,22),(30,36),(45,50))
FLASH=(19,55)
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
LM='BASE_Eagle'
CSM='BASE_Columbia'
MOON='BASE_Moon'
DISH='ROOF_Rendezvous radar'
STROBE='LIFE_EMIT_Tracking light'
# Fitted angles are reconstructed, not flight measurements.
AXIS_ANGLE=6.
R0=Q(Y,rad(90-AXIS_ANGLE)) @ Q(Z,rad(-89))
A0=R0@Z
INSPECT_AXIS=V((-.038,.773,.634)).normalized()
LOS=V((cos(rad(18)),0.,-sin(rad(18))))
EYE3=V((.549,-.706,.446)).normalized()

def smooth(t):
    u=min(1.,max(0.,t))
    return u*u*(3.-2.*u)

def rz(deg):
    return Q(Z,rad(deg))

def frame_from_z(axis,direction,phi):
    """Quaternion preserving axis and putting direction at local azimuth phi."""
    z=V(axis).normalized()
    y=z.cross(direction).normalized()
    x=y.cross(z)
    return Matrix((x,y,z)).transposed().to_quaternion() @ rz(-phi)

def along(p,q,local):
    return V(p)+q@V(local)

def epoch(sid,f):
    return EPOCH[sid]+(f-1)/FPS

def moon_pos(sid,f):
    a=OMEGA*epoch(sid,f)
    return V((ORBIT_R*sin(a),0.,-ORBIT_R*cos(a)))

def drift(sid,f):
    if sid=='S1':
        return KICK*max(0.,(f-RELEASE)/FPS)
    if sid=='S2':
        # Integrate the three checking impulses. ~0.023 m/s left.
        d=KICK*epoch(sid,f)
        for a,b in CHECK:
            t=max(0.,(f-a)/FPS)
            burn=min(t,(b-a+1)/FPS)
            d-=4*JET_N/LM_MASS*burn*(t-burn*.5)
        return d
    return 16.20+.017*(epoch(sid,f)-428.)

def pose(sid,f):
    """World (Eagle position, Eagle quaternion, Columbia position, Columbia quaternion).
    Parent a detail to obj(LM) or obj(CSM) with identity parent inverse.
    This function is also safe for camera design before setup_shot runs.
    """
    d=drift(sid,f)
    t=(f-1)/(FRAMES[sid]-1)
    if sid in ('S1','S2'):
        # Origin is the mated plane. Shared slight roll and separated centres.
        q=R0 @ rz(-.105*epoch(sid,f))
        r=q @ Q(Z,pi/3) @ Q(Y,pi)
        l=-A0*(.57*d)
        c=A0*(.43*d)
        if sid=='S2':
            # A slice of the initial manoeuvre after the yaw call.
            q=q @ rz(16+4.4*t+.65*smooth(t))
            r=r @ Q(X,rad(1.2+.28*t))
        return l-q@(Z*LM_SEAT),q,c-r@(Z*CM_SEAT),r
    # Two excerpts of the slow right yaw, with a cut across the intervening angle.
    if sid=='S3':
        q=frame_from_z(INSPECT_AXIS,EYE3,-71.0) @ rz(7.25-14.5*t-.5*smooth(t))
    else:
        q=frame_from_z(INSPECT_AXIS,LOS,45.) @ rz(4.1-8.2*t)
    center=V((-9.,0.,0.))-.57*(d-16.20)*LOS
    # CSM keeps its nose on Eagle with a few degrees of lead.
    r=frame_from_z(-LOS,INSPECT_AXIS,90.) @ Q(X,rad(1.4+.7*t)) @ Q(Y,rad(11.5+1.6*t)) @ rz(-3.+1.3*t)
    nose=center+LOS*d
    return center-q@(Z*LM_CG),q,nose-r@(Z*CM_SEAT),r

def camera_path(sid,f):
    """(eye, optical aim, preferred screen up, lens roll degrees, f-number).
    36 mm horizontal gate. Lens lengths in LENS. Cameras are in world space.
    """
    t=(f-1)/(FRAMES[sid]-1)
    u=.44*t+.56*smooth(t)
    l,q,c,r=pose(sid,f)
    if sid=='S1':
        # Above the northern side of the joint. Sky at lower left. The small
        # axial offset lets us see the faces of the seals after they part.
        sight=V((0,cos(rad(DIP+2.70)),sin(rad(DIP+2.70))))
        v=(sight-A0*sight.dot(A0)).normalized()
        eye=v*(2.68+.195*u)+A0*(-.186+.139*u)
        aim=V((.122-.084*u,0.,.299-.073*u))
        return eye,aim,-Z,37.-1.3*u,6.3
    if sid=='S2':
        eye=V((-24.3+4.25*t,25.72+1.25*t,6.24+.52*t))
        return eye,V((-4.72+.73*u,0.,-1.49)),-Z,.1+2.1*t,8.
    if sid=='S3':
        center=along(l,q,(0,0,LM_CG))
        eye=center+EYE3*(23.85+.92*t)+Y*(.54*t-.27)
        return eye,center-INSPECT_AXIS*.36+V((.12,0,.26)),INSPECT_AXIS,-5.-2.6*u,8.
    # Coast aft beneath the bell. Two unbent contact rods float in front of the CM.
    fore=(X+Y).normalized()
    side=fore.cross(Z)
    eye=along(l,q,-fore*(4.92+3.54*u)+side*(-1.55+4.87*t)+Z*(-1.21-.08*u))
    aim=along(c,r,(0,0,5.53))+(q@side)*(-1.05-1.79*u)+(q@Z)*(-.19-.25*u)
    return eye,aim,q@Z,-6.+1.0*u,9.

def orientation(eye,aim,up,roll):
    z=(eye-aim).normalized()
    x=up.cross(z).normalized()
    y=z.cross(x)
    return Matrix((x,y,z)).transposed().to_quaternion() @ rz(roll)

def obj(name):
    return bpy.data.objects[name]

def collection(name):
    col=bpy.data.collections.get(name)
    if col is None:
        col=bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col

def kit(rid):
    k=shared._Kit(rid+'_F')
    k.collection=collection(rid)
    return k

def _linear(o):
    if o.animation_data and o.animation_data.action:
        for fc in o.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation='LINEAR'

def _key(o,loc,rot,f,prev=None):
    if prev is not None and prev.dot(rot)<0:
        rot=-rot
    o.location=loc
    o.rotation_mode='QUATERNION'
    o.rotation_quaternion=rot
    o.keyframe_insert('location',frame=f)
    o.keyframe_insert('rotation_quaternion',frame=f)
    return rot

def _cameras():
    for sid,n in FRAMES.items():
        name='CAM_'+sid
        data=bpy.data.cameras.new(name)
        data.clip_start=.018
        data.clip_end=1.e9
        data.sensor_fit='HORIZONTAL'
        data.sensor_width=36
        data.lens=LENS[sid]
        data.dof.use_dof=True
        cam=bpy.data.objects.new(name,data)
        collection('BASE_Cameras').objects.link(cam)
        prev=None
        for f in sorted({0,1,n,n+1,*range(3,n,3)}):
            p,a,up,roll,stop=camera_path(sid,f)
            prev=_key(cam,p,orientation(p,a,up,roll),f,prev)
            data.dof.focus_distance=(a-p).length
            data.dof.aperture_fstop=stop
            data.dof.keyframe_insert('focus_distance',frame=f)
        _linear(cam)
        _linear(data)

def _owner(ship,parts,o):
    n=parts[0]
    if ship=='CSM':
        if n in ('Docking tunnel','Forward hatch','Recess','Hatch cap','Docking collar','Tunnel seal','Docking latch','Latch pivot','Ring fastener'):
            return 'SEAL'
        if 'CM' in parts:
            return 'CONE'
        if n in ('Aft shield','Aft dome','SPS boot') or set(parts)&{'Antenna axis','Aft fitting','SPS'}:
            return 'STERN'
        return 'SERVICE'
    if ship=='M':
        return 'MOON'
    if n in ('Dock rim','Drogue','Capture well','Capture seal','Latch stud','Capture rib','Tunnel seam','Tunnel seal','Ring lip','Inboard seal','Drogue edge','Well rim','Ring fastener','Tunnel tab','Latch'):
        return 'SEAL'
    if n in ('Tracking light','Beacon pin'):
        return 'LIFE'
    if n=='Low brace' or set(parts)&{'RCS quad','Deflector'}:
        return 'JETS'
    if any(p.endswith('pad joint') for p in parts):
        return 'FEET'
    if any(p.endswith(' gear') for p in parts) or n.startswith(('Porch','Handrail','Corrugation')):
        return 'LEGS'
    if n.startswith(('DPS','Landing radar','Heat skirt','Floor girder')) or 'DPS gimbal' in parts:
        return 'KEEL'
    if n=='Deck' and o.data.vertices[0].co.z<2:
        return 'KEEL'
    if 'Descent' in parts:
        return 'WRAP'
    if n.startswith(('VHF','Omni','Aerial','Radar','S-band','Steerable','Elbow band','Roof','Upper hatch','Glare shield','Overhead','Docking sight')) or set(parts)&{'Rendezvous radar','Steerable S-band','Docking target'}:
        return 'ROOF'
    if n.startswith(('Pressure core','Equipment bay','Aft','Bay seam','Fasteners','Cap studs','Harness','Thermal edge','Lap strip','Bottom strip','Bay edge','Side cover','Cover pins','Seam strip','Underbody','Belly rail','Interstage','Louvers','Tank','Shroud','Shield tie')) or n in ('Seam','Bolt'):
        return 'SHELL'
    return 'FACE'

def _allocate(root,ship,newname):
    # Retain every native pivot, material and local axis. Split shared datablocks
    # at package boundaries so a builder changing a finish affects only their part.
    objs=[root]+list(root.children_recursive)
    old={o:o.name.split('.',1)[-1] for o in objs}
    def info(o):
        a=[]
        while o in old:
            a.append(re.sub(r'\.\d+$','',old[o]))
            o=o.parent
        return a
    ids={o:_owner(ship,info(o),o) for o in objs}
    mats={}; meshes={}; imgs={}
    def separate(block,rid,cache):
        key=(rid,block)
        if key not in cache:
            cp=block.copy()
            cp.name=rid+'_'+block.name.split('.',1)[-1]
            cache[key]=cp
        return cache[key]
    for o in objs:
        rid=ids[o]
        if o==root or (o.parent==root and old[o] in ('Ascent','Descent','CM','SM')):
            rid='BASE'
        col=collection(rid)
        if col not in o.users_collection:
            col.objects.link(o)
        for other in list(o.users_collection):
            if other!=col:
                other.objects.unlink(o)
        o['factory']=ship+'.'+old[o]
        o.name=newname if o==root else rid+'_'+(ship+'_' if rid=='SEAL' else '')+old[o]
        if o.data is None:
            continue
        key=(rid,o.data)
        if key not in meshes:
            data=separate(o.data,rid,meshes)
            for i,m in enumerate(list(data.materials)):
                if m:
                    data.materials[i]=separate(m,rid,mats)
        o.data=meshes[key]
    for (rid,m),mat in mats.items():
        if mat.use_nodes:
            for node in mat.node_tree.nodes:
                if node.type in ('TEX_IMAGE','TEX_ENVIRONMENT') and node.image:
                    # Same physical file, separate image ownership.
                    key=(rid,node.image)
                    if key not in imgs:
                        im=bpy.data.images.load(node.image.filepath,check_existing=False)
                        im.name=rid+'_'+node.image.name.split('.',1)[-1]
                        im.colorspace_settings.name=node.image.colorspace_settings.name
                        imgs[key]=im
                    node.image=imgs[key]
        if mat.name=='LIFE_Tracking light':
            mat.name=STROBE

def _seat_hardware():
    """Fit the shared ferrules for this scene's physical close contact.
    Recess the fastener beds behind the two mating lands. Keep the factory
    objects, bore, axial datums and finish. Sections are in (radius,Z).
    """
    def turn(name,profile,n=256):
        mesh=obj(name).data
        circle=[(cos(2*pi*i/n),sin(2*pi*i/n)) for i in range(n)]
        verts=[(r*x,r*y,z) for r,z in profile for x,y in circle]
        faces=[(j+i,j+(i+1)%n,j+(i+1)%n+n,j+i+n)
               for j in range(0,len(verts)-n,n) for i in range(n)]
        mesh.clear_geometry()
        mesh.from_pydata(verts,[],faces)
        mesh.update()
        mesh.polygons.foreach_set('use_smooth',[True]*len(faces))
        mesh.set_sharp_from_angle(angle=rad(28))
    turn('SEAL_LM_Dock rim',[
        (.53,6.03),(.533,6.16),(.486,6.208),(.486,6.367),(.518,6.383),
        (.518,6.4392),(.5177,6.4398),(.5172,LM_SEAT),(.509,LM_SEAT),
        (.508,6.439),(.508,6.437),(.431,6.437),(.414,6.437),
        (.413,LM_SEAT),(.407,LM_SEAT),(.406,6.439),(.406,6.17)])
    turn('SEAL_CSM_Docking collar',[
        (.48,6.70),(.518,6.825),(.518,6.966),(.515,CM_SEAT),
        (.509,CM_SEAT),(.508,6.9683),(.484,6.9683),(.483,6.967),
        (.428,6.967),(.427,CM_SEAT),(.411,CM_SEAT),(.406,6.958),(.406,6.727)])
    for ob in collection('SEAL').objects:
        if ob.name.startswith(('SEAL_LM_Latch stud','SEAL_LM_Ring fastener')):
            ob.location.z=LM_SEAT-.002
        if ob.name.startswith('SEAL_CSM_Ring fastener'):
            ob.location.z=CM_SEAT-.00125
    obj('SEAL_LM_Inboard seal').location.z=-.002

# Anchored extents for the blockout, always in the parent vehicle frame.
# Some envelopes intersect in empty space, e.g. between pylons. Factory
# allocation above defines the actual surfaces. The wire proxies never shade.
BOXES={
'SEAL':[(LM,(-.55,-.55,6.025),(.55,.55,6.443)),(CSM,(-.52,-.52,6.46),(.52,.52,6.97))],
'CONE':[(CSM,(-1.97,-1.97,4.53),(1.97,1.97,6.875))],
'SERVICE':[(CSM,(-2.34,-2.34,0),(2.34,2.34,5.16))],
'STERN':[(CSM,(-3.35,-1.91,-2.81),(1.91,3.35,.03))],
'SHELL':[(LM,(-2.10,-1.22,3.22),(2.10,2.19,6.05))],
'FACE':[(LM,(-1.56,-2.16,3.4),(1.56,-1.19,5.97))],
'ROOF':[(LM,(-2.22,-2.31,5.35),(1.81,1.51,7.01))],
'JETS':[(LM,(x-.48,y-.48,3.01),(x+.48,y+.48,z+.31)) for x,y,z in QUADS],
'WRAP':[(LM,(-2.12,-2.12,1.58),(2.12,2.12,3.47))],
'KEEL':[(LM,(-2.15,-2.15,.48),(2.15,2.15,1.74))],
'LEGS':[(LM,(-1.21,-4.36,.10),(1.21,-1.90,3.78)),
        (LM,(1.99,-1.21,.10),(4.36,1.21,3.18)),
        (LM,(-1.21,1.99,.10),(1.21,4.36,3.18)),
        (LM,(-4.36,-1.21,.10),(-1.99,1.21,3.18))],
'FEET':[(LM,(x-.476,y-.476,-1.7 if i else 0.),(x+.476,y+.476,.265)) for i,(x,y,z) in enumerate(PADS)],
'LIFE':[(LM,(-.13,-2.19,4.84),(.13,-2.14,5.11))]+[
    (LM,(x-.16,y-.16,z-.76),(x+.16,y+.16,z-.30)) for x,y,z in QUADS],
'MOON':[(MOON,(-MOON_R,)*3,(MOON_R,)*3)]
}

def _blockout():
    for rid,boxes in BOXES.items():
        k=shared._Kit('PROXY_'+rid)
        col=k.collection=collection('PROXY_'+rid)
        col.hide_render=True
        for par,lo,hi in boxes:
            a,b=V(lo),V(hi)
            ob=k.box('Envelope',(a+b)*.5,b-a,None,obj(par))
            ob.display_type='WIRE'
            ob.hide_render=True
            ob.hide_select=True
    _check_proxy()

def _check_proxy():
    """Dim, short exhaust placeholders on the checking exits only.
    PROXY_LIFE and all its objects are deleted when region_life succeeds.
    """
    k=shared._Kit('PROXY_LIFE')
    k.collection=collection('PROXY_LIFE')
    k.collection.hide_render=False
    mat=bpy.data.materials.new('LIFE_EMIT_Check placeholder')
    mat.use_nodes=True
    tree=mat.node_tree
    tree.nodes.clear()
    new,link=tree.nodes.new,tree.links.new
    out=new('ShaderNodeOutputMaterial')
    mix=new('ShaderNodeAddShader')
    link(mix.outputs[0],out.inputs['Surface'])
    link(new('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[0])
    em=new('ShaderNodeEmission')
    em.inputs[0].default_value=(.79,.84,1.,1.)
    link(em.outputs[0],mix.inputs[1])
    sep=new('ShaderNodeSeparateXYZ')
    link(new('ShaderNodeTexCoord').outputs['Generated'],sep.inputs[0])
    fade=new('ShaderNodeMath')
    fade.operation='POWER'
    fade.inputs[1].default_value=3.
    link(sep.outputs[2],fade.inputs[0])
    mult=new('ShaderNodeMath')
    mult.operation='MULTIPLY'
    mult.inputs[1].default_value=.118
    link(fade.outputs[0],mult.inputs[0])
    link(mult.outputs[0],em.inputs[1])
    for x,y,z in QUADS:
        e=k.empty('Check',(x,y,z-JET_EXIT),parent=obj(LM))
        timed_pulse(e,'S2',CHECK)
        gas=k.cyl('Gas',(0,0,-.198),.153,.396,mat,e,r2=.065)
        gas.visible_shadow=gas.visible_diffuse=gas.visible_glossy=False

def _lamps():
    w=bpy.data.worlds.new('BASE_Vacuum')
    bpy.context.scene.world=w
    w.use_nodes=True
    w.node_tree.nodes['Background'].inputs['Strength'].default_value=0.
    data=bpy.data.lights.new('BASE_LAMP_Sun','SUN')
    data.angle=SUN_ANGLE
    data.energy=SUN_W
    data.color=(1,.967,.93)
    sun=bpy.data.objects.new(data.name,data)
    collection('BASE').objects.link(sun)
    sun.rotation_euler=(-V(SUN_DIR)).to_track_quat('-Z','Y').to_euler()

def build_base():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=6
    sc.cycles.diffuse_bounces=3
    sc.cycles.glossy_bounces=4
    sc.cycles.sample_clamp_indirect=8.
    sc.render.resolution_x=3840
    sc.render.resolution_y=2160
    sc.render.resolution_percentage=100
    sc.render.fps=FPS
    sc.render.fps_base=1.
    sc.render.compositor_device='CPU'
    sc.render.film_transparent=False
    sc.render.use_motion_blur=True
    sc.render.motion_blur_shutter=.5
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=1.0
    import cuda_setup
    cuda_setup.enable_cuda(sc)
    _lamps()
    _allocate(shared.eagle('LM',folded=False,landed=False,radar=-70),'LM',LM)
    _allocate(shared.columbia('CSM',probe=False,deployed=True),'CSM',CSM)
    _allocate(shared.moon('M'),'M',MOON)
    _seat_hardware()
    # Discard zero-user originals created only to split the assemblies.
    for group in (bpy.data.meshes,bpy.data.curves,bpy.data.materials,bpy.data.images):
        for d in list(group):
            if d.users==0 and d.name.startswith(('LM.','CSM.','M.')):
                group.remove(d)
    _blockout()
    _cameras()
    setup_shot('S1')

def _time_parts(sid):
    # ROOF and LIFE can dress the native moving parts in their own collections.
    # New short transients may call timed_pulse(), below.
    radar=bpy.data.objects.get(DISH)
    if radar:
        radar.animation_data_clear()
        stops=[(-1,-69),(217,-69)]
        if sid=='S3':
            stops=[(0,-66),(8,-65),(19,-60),(35,-46),(53,-30),(69,-20),(80,-18),(89,-17.5),(217,-15)]
        if sid=='S4':
            stops=[(0,-15),(217,-11)]
        for f,el in stops:
            radar.rotation_euler.x=rad(90-el)
            radar.keyframe_insert('rotation_euler',index=0,frame=f)
        _linear(radar)
    st=bpy.data.materials.get(STROBE)
    if st:
        nd=st.node_tree
        p=nd.nodes.get('Principled BSDF')
        if p:
            nd.animation_data_clear()
            s=p.inputs['Emission Strength']
            ks=[(-1,0),(217,0)]
            if sid=='S3':
                for f in FLASH:
                    ks.extend([(f-1,0),(f,65),(f+1,19),(f+2,0)])
            for f,a in sorted(ks):
                s.default_value=a
                s.keyframe_insert('default_value',frame=f)
            _linear(nd)
    for cname in ('LIFE','PROXY_LIFE'):
        col=bpy.data.collections.get(cname)
        if not col:
            continue
        for ob in col.objects:
            if 'pulse_shot' not in ob: continue
            ob.animation_data_clear()
            scale=V(ob['pulse_scale'])
            ks=[(-2,0.),(218,0.)]
            if sid==ob['pulse_shot']:
                pulses=list(ob['pulse_keys'])
                for a,b in zip(pulses[::2],pulses[1::2]):
                    ks.extend([(a-1,0.),(a,.66),(a+.5,1.),(b,.84),(b+1.,0.)])
            for f,x in sorted(ks):
                ob.scale=scale*max(.00001,x)
                ob.keyframe_insert('scale',frame=f)
            _linear(ob)

def timed_pulse(ob,sid,ranges):
    """For LIFE. Key an empty in LIFE, origin at nozzle. Pass [(first,last), ...]."""
    ob['pulse_shot']=sid
    ob['pulse_scale']=list(ob.scale)
    ob['pulse_keys']=[float(v) for pair in ranges for v in pair]

def setup_shot(shot_id):
    sid=shot_id.upper()
    sc=bpy.context.scene
    sc.camera=obj('CAM_'+sid)
    sc.frame_start=1
    sc.frame_end=FRAMES[sid]
    sc['epoch']=sid
    sc['film_start']=FIRST[sid]
    sc['GET_at_1']=100*3600+12*60+EPOCH[sid]
    l,c,m=obj(LM),obj(CSM),obj(MOON)
    for ob in (l,c,m):
        ob.animation_data_clear()
    q0=r0=None
    for f in sorted({-1,1,FRAMES[sid],FRAMES[sid]+1,217,*range(0,217,4),RELEASE,*[v for pair in CHECK for v in pair]}):
        a,q,b,r=pose(sid,f)
        q0=_key(l,a,q,f,q0)
        r0=_key(c,b,r,f,r0)
        m.location=moon_pos(sid,f)
        m.keyframe_insert('location',frame=f)
    for ob in (l,c,m): _linear(ob)
    _time_parts(sid)
    sc.frame_set(1)
