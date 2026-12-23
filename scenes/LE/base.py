"""The empty ring | scene E | 24 fps.

Run through build.py. One fresh build per shot as in --preview. All moving
parts, light, sea and camera keys are in the file before any builder runs.
See CONTRACT.md for the split of shared.saturn and the gas rigs. Do not make
another rocket. Add to collection(ID), on the supplied datums.
"""
import sys, math
from math import sin, cos, radians, pi
import bpy
from mathutils import Vector, Euler
import shared as s

# Range time, on the clock of the launch vehicle. Inclusive frame spans.
FPS=24
SPANS={'S1':(1,106), 'S2':(107,193), 'S3':(194,263), 'S4':(264,422)}
FRAMES={k:b-a+1 for k,(a,b) in SPANS.items()}
# local pin, corresponding range seconds, capture rate
PINS={'S1':(72,135.20,24.), 'S2':(36,162.30,24.),
      'S3':(-51,162.30,24.), 'S4':(19,192.30,40.)}
def _shot():
    a=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if '--shot' in a: return a[a.index('--shot')+1].upper()
    return 'S4' if '--save' in a and '--frame' not in a else 'S1'
SID=_shot()
N=FRAMES[SID]
AFT=SID=='S4'
SLOW=PINS[SID][2]/FPS
def T(f,sid=SID):
    pin,t,rate=PINS[sid]
    return t+(f-pin)/rate
def frame_at(t,sid=SID):
    pin,t0,rate=PINS[sid]
    return pin+(t-t0)*rate
def E(f,sid=SID):
    return SPANS[sid][0]-1+f
T0=T(1)
def samples(sid=SID):
    """Local frame and T, including shutter handles. S1 includes acquisition."""
    start=-293 if sid=='S1' else 0
    for f in range(start,FRAMES[sid]+2):
        yield f,T(f,sid)

# Reference pack, FACTS 37–84, LAUNCH 3.7–9, shared.py reconstruction.
SUN_AZ,SUN_EL=s.HIGH_SUN
HEADING=s.BEARING
TRACK=s.TRACK
EARTH_R=s.EARTH_R
FIRST_ALT,FIRST_RANGE,FIRST_PATH=66700.,95100.,22.1
SKIRT_ALT,SKIRT_RANGE,SKIRT_MASS=91200.,167100.,3982.
CENTRE_OFF,OUTER_OFF,ULLAGE,FIRST_SPLIT=135.20,161.63,162.10,162.30
J2_START,ULLAGE_OUT,MAINSTAGE,RELEASE=163.,166.10,166.20,192.30
TIP,DIA,FIN_SPAN=s.SV_TIP,s.SV_BASE_DIAMETER,s.SV_FIN_SPAN
RADIUS=DIA/2
FACTORY=42.072
CUT,SEAM,TAPER_END,IU_TOP,SM=s.SV_CUTS
TAPER_START,IU_BASE=66.913,84.783
RING_H,RING_MID=s.SV_RING_H,(CUT+SEAM)/2
# Reference radii of s.saturn's actual flutes and channels in section.
SKIN_R,FLUTE_D,FLUTES=5.033,.028,224
LINER_R,STRINGER_R,STRINGERS=4.94,4.892,96
HOOP_Z=(42.656,43.08,44.41,45.77,47.09,47.551)
HOOP_IN,HOOP_OUT,HOOP_H=4.82,4.955,.083
LIPS_Z=(42.705,47.573)
BAND_R,BAND_H,STUDS=5.081,.118,256
MOTOR_A=tuple(i*pi/2 for i in range(4))
MOTOR_R,MOTOR_Z,MOTOR_CANT=5.395,43.92,10.
SOLID_EXIT_R,SOLID_EXIT_Z=5.607,42.717
RETRO_R,RETRO_OFFSET,RETRO_Z=5.586,.32,10.245
F1_XY,F1_D=s.SV_F1_XY,s.SV_F1_EXIT
J2_XY,J2_D,J2_Z=s.SV_II_J2_XY,s.SV_J2_EXIT,s.SV_II_J2_Z
J2_GIMBAL,J2_H,J2_CIRCLE=45.196,3.38,5.33
J2_PROFILE=((0,.98),(.24,.943),(.64,.853),(.95,.759),(1.33,.61),
            (1.63,.464),(1.95,.257),(2.08,.183),(2.18,.165),(2.29,.205),
            (2.42,.244),(2.74,.25))
J2_BANDS=(.06,.19,.37,.57,.78,.98,1.19,1.41,1.62,1.82,1.95)
JET_LENGTH=755.
CLOUD_LOW,CLOUD_Z,CLOUD_HIGH=730.,4270.,4570.
SEA_LATLON=(29.05,-78.95)
# Placement of the two regional trade-cloud samples, EN metres. The globe,
# underlying synoptic cover and actual geography never move with this choice.
TRADE_OFFSET=(145000.,-30000.)
AFT_BRACKET=(-4.25,.07,46.32)
AFT_VIEW=(.089,-.087,-1.)
END_CENTER=(.57,.48)
END_DIAM=.29
IDS=('BOOST','STACK','SHELL','RING','BELLS','FAN','CORE','BURST','HYDRO','OCEAN','LIFE')

# Geographic station ENU relative to LC-39A; height from F-1 plane at rest.
# Reconstructed tracking optics on three stabilised sea mounts.
STATIONS={'S1':(61200.,-43500.,-6.), 'S2':(91800.,-38000.,-6.),
          'S3':(129000.,-25000.,-5.)}
LENSES={'S1':5150.,'S2':4610.,'S3':11900.,'S4':29.0}
# Track this station along the stack in metres. Small, smooth, irregular
# excursions from aim in gate fractions. +x right, +y down, no added roll.
AIM_Z={'S1':0.,'S2':CUT,'S3':CUT}
TRACK_KEYS={
 'S1':[(-294,.595,.428),(1,.563,.442),(16,.588,.42),(30,.576,.43),
       (51,.613,.404),(65,.603,.413),(76,.62,.397),(90,.617,.391),(109,.639,.386)],
 'S2':[(-2,.564,.495),(14,.593,.49),(26,.583,.501),(34,.584,.499),
       (47,.612,.482),(56,.624,.475),(75,.593,.493),(90,.608,.492)],
 'S3':[(-3,.496,.52),(11,.506,.51),(23,.523,.497),(38,.509,.502),
       (57,.546,.477),(73,.561,.464)]}
def attitude(t):
    return Euler(s.attitude(t),'XYZ').to_matrix()
def station(z,t):
    return attitude(t)@Vector((0.,0.,z))
def camera_pos(sid,f):
    if sid=='S4': return attitude(T(f,sid))@Vector(AFT_BRACKET)
    return Vector(STATIONS[sid])-s.flight_position(T(f,sid))
def subject(sid):
    if sid=='S4': return station(RING_MID-s.stage_gaps(T(FRAMES['S4'],'S4'))[1],192.30)
    return station(AIM_Z[sid],T((FRAMES[sid]+1)//2,sid))
def zone(sid):
    a,b=camera_pos(sid,1),camera_pos(sid,FRAMES[sid])
    margin=1.5 if sid!='S4' else .58
    return [[round(fn(x,y)+d,3) for x,y in zip(a,b)] for fn,d in ((min,-margin),(max,margin))]
def screen_pin(sid,f):
    ks=TRACK_KEYS[sid]
    for (a,x,y),(b,u,v) in zip(ks,ks[1:]):
        if f<=b:
            t=s._ease((f-a)/(b-a))
            return (x+(u-x)*t,y+(v-y)*t)
    return ks[-1][1:]

def collection(name):
    c=bpy.data.collections.get(name)
    if c is None:
        c=bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c
def anchor(part='Stack'):
    """Persistent Empty. Stack, SIC, Ring, SII, SIVB etc. use station coordinates."""
    return bpy.data.objects['BASE.'+part+('' if part=='Stack' else '.Datum')]
def fx(name):
    """Named shared rig. Plume, Stage, Sea or Sky. None if out of shot."""
    return bpy.data.objects.get('BASE_'+name)
def owned(name):
    return list(collection(name).objects)
def put(obj,name):
    dst=collection(name)
    if dst not in obj.users_collection: dst.objects.link(obj)
    for c in list(obj.users_collection):
        if c!=dst:c.objects.unlink(obj)
    return obj
def _empty(name,par=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,None)
    o.parent=par
    o.location=loc
    o.empty_display_size=.08
    return put(o,'BASE')
def _linear(obj):
    a=obj.animation_data
    if a and a.action:
        for fc in a.action.fcurves:
            for k in fc.keyframe_points:k.interpolation='LINEAR'
def _key(o,f,*props):
    for p in props:o.keyframe_insert(data_path=p,frame=f)

def _cameras():
    # One physical mount each, expressed in a translating ENU coordinate frame.
    for sid,n in FRAMES.items():
        if sid=='S4':
            seat=_empty('BASE_Seat')
            cam=s.aft_camera('BASE_Aft',stack=seat,lens=LENSES[sid],location=AFT_BRACKET)
            view=Vector(AFT_VIEW).normalized()
            zen=attitude(RELEASE).transposed()@Vector((0,0,1))
            right=view.cross(zen).normalized()
            from mathutils import Matrix
            cam.rotation_quaternion=Matrix((right,right.cross(view),-view)).transposed().to_quaternion()
            # The plate is rigid on S-II during the attitude hold. No servo.
            for f in (0,1,n,n+1):
                seat.rotation_euler=s.attitude(T(f,sid))
                _key(seat,f,'rotation_euler')
                _key(cam,f,'location','rotation_quaternion')
        else:
            lens=bpy.data.cameras.new('CAM_'+sid)
            cam=bpy.data.objects.new('CAM_'+sid,lens)
            cam.rotation_mode='QUATERNION'
            lens.sensor_fit='HORIZONTAL'; lens.sensor_width=36.
            lens.lens=LENSES[sid]; lens.clip_start=10.; lens.clip_end=1e9
            for f,t in samples(sid):
                pos=camera_pos(sid,f)
                p=station(AIM_Z[sid],t)
                cam.location=pos
                cam.rotation_quaternion=(p-pos).to_track_quat('-Z','Y')
                x,y=screen_pin(sid,f)
                lens.shift_x=.5-x
                lens.shift_y=(y-.5)*9./16.
                _key(cam,f,'location','rotation_quaternion')
                _key(lens,f,'shift_x','shift_y')
            _linear(cam); _linear(lens)
        cam.name=cam.data.name='CAM_'+sid
        put(cam,'BASE')
    bpy.context.scene.camera=bpy.data.objects['CAM_'+SID]

def _hardware():
    # One real shared machine is the common armature and first blocking pass.
    # Its exterior dimensions matter even to builders testing just one part.
    v=s.saturn('BASE',parts=s.SV_PARTS[1:] if AFT else s.SV_PARTS,shed=s.frost_loss(T0))
    if not AFT:
        # Change of origin is common to station and stack. Key real translation
        # on the carrier. Subtract the identical displacement in the ENU frame
        # to keep millimetres at the rocket and a fixed contract subject.
        frame=_empty('BASE_Origin')
        car=_empty('BASE_Carrier',frame)
        v.parent=car
    p0=s.flight_position(T0)
    for f,t in samples():
        if not AFT:
            delta=s.flight_position(t)-p0
            car.location=delta
            frame.location=-delta
            _key(car,f,'location');_key(frame,f,'location')
        s.set_stack(v,t,f,flight=True)
    if not AFT:
        _linear(car);_linear(frame)
    # Split on existing mechanism boundaries, including PRIVATE copies of
    # shared paints. Permanent moving datums never live in a PROXY collection.
    paint={}; mesh_ids={}
    def visit(o,owner):
        label=o.name[5:]
        is_base=o==v or label in ('SIC','SII','Ring','SIVB','LES','SIC.Datum','SII.Datum','Ring.Datum','SIVB.Datum','LES.Datum')
        if label=='SIC':owner='BOOST'
        elif label=='Ring':owner='RING'
        elif o.parent and o.parent.name=='BASE.Ring.Datum' and label.startswith(('Split skirt','Saddle','Ullage','Strake','Studs')):
            owner='SHELL'
        elif o.parent and o.parent.name=='BASE.SII.Datum' and label.startswith('J2.'):
            owner='BELLS'
        if is_base:
            put(o,'BASE')
        else:
            put(o,owner)
            o.name=owner+'_'+label
            if o.data is not None:
                if mesh_ids.get(o.data,owner)!=owner:o.data=o.data.copy()
                if o.data not in mesh_ids:
                    mesh_ids[o.data]=owner
                    o.data.name=o.name
                    for i,m in enumerate(o.data.materials):
                        if m is None:continue
                        raw=m.name.split('_',1)[-1] if '_' in m.name and m.name.split('_')[0] in IDS else m.name[5:]
                        if (owner,raw) not in paint:
                            mm=m.copy()
                            mm.name=owner+'_'+raw
                            paint[owner,raw]=mm
                        o.data.materials[i]=paint[owner,raw]
        for c in list(o.children):visit(c,owner)
    visit(v,'STACK')
    return v

# Actual intersection of the two rolled sections at the forward joint.
# shared.saturn supplies the channel and its station. A shallow outside bevel
# is enough to move a solar reflection across it as the free skirt turns.
# Cross section in (radius, distance BELOW the forward plane), in metres.
LIP_PROFILE=((4.82,.083),(4.955,.083),(4.955,.014),
             (4.953,.00965),(4.945,.00815),(4.934,.00630),
             (4.921,.00448),(4.906,.00282),(4.891,.00157),
             (4.882,.001),(4.880,.0001),(4.876,0.),
             (4.824,0.),(4.82,.004))
def _forward_joint():
    # RING owns these, including the treatment. One simple material per cut.
    # Seat the sheet and the stringers inside the channel web. Neither
    # should poke through the face that has just separated.
    for o in owned('RING'):
        if o.name.startswith(('RING_Burn face','RING_Longerons')):
            for v in o.data.vertices:
                v.co.z=min(v.co.z,SEAM-.023)
            o.data.update()
    channels=[o for o in owned('RING') if o.name.startswith('RING_Channel')]
    top=max(channels,key=lambda o:max(v.co.z for v in o.data.vertices))
    other=max((o for o in channels if o!=top),key=lambda o:max(v.co.z for v in o.data.vertices))
    k=s._Kit('RING')
    plain=k.mat('Section','787166',.76,.46)
    edge=k.mat('Bevel','D89A59',.95,.129)
    plain.name='RING_Section';edge.name='RING_Bevel'
    other.data.materials[0]=plain
    verts=[];faces=[];n=384
    for radius,d in LIP_PROFILE:
        for j in range(n):
            a=math.tau*j/n
            verts.append((radius*cos(a),radius*sin(a),SEAM-d))
    for i in range(len(LIP_PROFILE)):
        a=i*n;c=((i+1)%len(LIP_PROFILE))*n
        for j in range(n):
            h=(j+1)%n
            faces.append((a+j,a+h,c+h,c+j))
    mesh=bpy.data.meshes.new('RING_Rolled section')
    mesh.from_pydata(verts,[],faces);mesh.update()
    mesh.materials.append(plain);mesh.materials.append(edge)
    for face in mesh.polygons:
        if 3<=face.index//n<=8:
            face.material_index=1;face.use_smooth=True
    # Give the reflection a continuously changing normal across the shoulder
    # and circumferentially, leaving the two physical edges hard.
    top.data=mesh
    top['forward_return']=True

def _effect(o,owner,label,emit=True):
    put(o,owner)
    o.name=owner+('_LAMP_' if o.type=='LIGHT' else '_')+label
    if o.data is not None:
        o.data.name=o.name
        if o.type=='MESH':
            for m in o.data.materials:
                m.name=owner+('_EMIT_' if emit else '_')+label
def _balance(o,gain):
    # Broad photographic blocking values. Regions may refine the gain.
    nt=o.data.materials[0].node_tree
    socket=next(n for n in nt.nodes if n.type=='EMISSION').inputs['Strength']
    node=nt.nodes.new('ShaderNodeMath')
    node.name='Balance';node.operation='MULTIPLY'
    nt.links.new(socket.links[0].from_socket,node.inputs[0])
    node.inputs[1].default_value=gain
    nt.links.new(node.outputs[0],socket)
    o.visible_shadow=False
    o.visible_diffuse=False
    o.visible_glossy=False
    o.visible_transmission=False

def _constant_visibility(o,hidden):
    # The native Thrust keys already carry the burn and extinction.
    # Keep visibility fixed throughout a take, with no discontinuity at shutter.
    ad=o.animation_data
    if ad and ad.action:
        curves=ad.action.fcurves
        for curve in list(curves):
            if curve.data_path=='hide_render':curves.remove(curve)
    o.hide_render=hidden

def _pin_first_light(rig):
    """A real first exposure on E142. Previous shutter must see only ullage.

    The default ramp starts so gently that the separation plane is still
    dark on frame 36. Integrate the first 10–20 ms of the luminous front
    into that exposure, leaving the reconstructed mechanical gap curve untouched.
    """
    f0=frame_at(FIRST_SPLIT)
    for key in ['Bloom']+['Retro'+str(i) for i in range(8)]:
        o=rig[key]
        bloom=key=='Bloom'
        extent=Vector((88.,88.,68.) if bloom else (1.,1.,1.))
        gain=o.data.materials[0].node_tree.nodes['Thrust'].inputs[1]
        for dt,reach,amplitude in ((-.35,.046,0.),(0.,.197 if bloom else .121,.57),(1.,.262,.79)):
            o.scale=extent*reach
            _key(o,f0+dt,'scale')
            gain.default_value=amplitude
            gain.keyframe_insert('default_value',frame=f0+dt)

def _regional_weather(sea):
    # Aerial perspective on the inland side of the supplied 8K coastline.
    # Keep a little colour separation between Florida and the deep water.
    import sky
    globe=next(o for o in owned('OCEAN') if o.name.startswith('OCEAN_Blue water'))
    tree=globe.data.materials[0].node_tree
    surface=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    inland=surface.inputs['Base Color'].links[0].from_node.inputs[6]
    t=sky._T(tree,'OCEAN_Aerial')
    t.link(t.mix(.72,inland.links[0].from_socket,(.006,.021,.060)),inland)
    # Place a break between cloud streets behind the disc at +195.8.
    # Move the fine samples together, retaining their shared physical scale.
    clouds=sea['clouds'].data.materials[0].node_tree
    for n in clouds.nodes:
        if n.type!='MATH' or n.operation!='MULTIPLY_ADD' or n.inputs[2].is_linked:
            continue
        inp=n.inputs[2]
        for centre,distance in zip((.338,.607,.472,.605),TRADE_OFFSET*2):
            if abs(inp.default_value-centre)<1e-5:
                inp.default_value-=n.inputs[1].default_value*distance/EARTH_R
                break

def _effects(v):
    if SID in ('S1','S2'):
        p=s.thin_plume('BASE_Wake',stack=v,T=T0,slow=SLOW)
        for f,t in samples():s.set_thin_plume(p,t,f)
        p.name='BASE_Plume';put(p,'BASE')
        _effect(p['Wake'],'FAN','Wake')
        _balance(p['Wake'],.82)
        for k in ['Bloom']+['Source'+str(i) for i in range(1,6)]:
            _effect(p[k],'CORE',k)
            _balance(p[k],.60 if k=='Bloom' else (.52 if k=='Source5' else .215))
    if SID!='S1':
        a=s.staging('BASE_Jets',stack=v,T=T0,solids=not AFT)
        for f,t in samples():s.set_staging(a,t,f)
        if SID=='S2':_pin_first_light(a)
        a.name='BASE_Stage';put(a,'BASE')
        for k in list(a.keys()):
            o=a[k]
            if not isinstance(o,bpy.types.Object):continue
            owner='BURST' if k.startswith(('Retro','Ullage','Bloom')) else 'HYDRO'
            _effect(o,owner,k)
            if o.type=='MESH':
                # After first separation the integrated front and retrorockets
                # are gone. From the bracket the long spindle is optically clear.
                absent=(AFT and k=='Spindle') or (SID=='S3' and k.startswith(('Bloom','Retro')))
                _constant_visibility(o,absent)
                gain=(.075 if k.startswith('Ullage') else .31 if k.startswith('Retro')
                      else .62 if k=='Spindle' else .51 if k=='Bloom' else 1.)
                _balance(o,gain)
    if AFT:
        sea=s.atlantic('BASE_Sea',T=T0)
        for f,t in samples():s.set_atlantic(sea,t,f)
        sea.name='BASE_Sea';put(sea,'BASE');put(sea['centre'],'BASE')
        for ob in sea['centre'].children:
            label=ob.name.split('.',1)[1]
            _effect(ob,'LIFE' if ob==sea['clouds'] else 'OCEAN',label,label=='Atmosphere')
        for im in bpy.data.images:
            if im.name.startswith('BASE_Sea.'):
                im.name=('LIFE_' if 'clouds' in im.name else 'OCEAN_')+im.name.split('.',1)[1]
        _regional_weather(sea)

def _sky():
    sun=s.flight_sky('BASE_Day',T=T0,onboard=AFT)
    sun.name='BASE_Sky'; put(sun,'BASE')
    put(sun['sun'],'BASE')
    sun['sun'].name='BASE_LAMP_Sun'
    for f,t in samples():s.set_flight_sky(sun,t,f)

def _bounds():
    # Plain block envelopes for construction. Render the common factory
    # silhouettes inside them so the open bore, sky and translucent flows
    # already read in a check of a single package. An opaque cube across the
    # skirt aperture or in front of a volume would hide the shot.
    def block(owner,label,par,center,dims):
        nm='PROXY_'+owner
        k=s._Kit(nm)
        k.collection=collection(nm)
        o=k.box(label,center,dims,None,par)
        o.display_type='WIRE';o.hide_render=True;o.hide_select=True
    for rid in IDS:
        collection(rid);collection('PROXY_'+rid)
    v=anchor()
    if not AFT:
        block('BOOST','SIC',anchor('SIC'),(0,0,CUT/2),(DIA,DIA,CUT))
        for x,y in F1_XY:block('BOOST','F1',anchor('SIC'),(x,y,2.8),(F1_D,F1_D,5.6))
    for r,a,b in [(RADIUS,SEAM,TAPER_START),(4.165,TAPER_START,TAPER_END),(3.3,TAPER_END,87.767),(2.62,87.767,94.232),(1.956,94.232,101.738),(.5,101.738,TIP)]:
        block('STACK','Upper',v,(0,0,(a+b)*.5),(2*r,2*r,b-a))
    for x,y in J2_XY:block('BELLS','J2',v,(x,y,J2_Z+J2_H/2),(J2_D,J2_D,J2_H))
    for rid,r in [('RING',LINER_R),('SHELL',SKIN_R)]:
        block(rid,'Drum',anchor('Ring'),(0,0,RING_MID),(r*2,r*2,RING_H))
    for a in MOTOR_A:
        block('SHELL','Motor',anchor('Ring'),(MOTOR_R*cos(a),MOTOR_R*sin(a),MOTOR_Z),(.32,.32,2.26))
    if fx('Plume'):
        block('FAN','Lanes',fx('Plume')['Wake'],(0,0,-JET_LENGTH/2),(630,630,JET_LENGTH))
        block('CORE','Ignited gas',v,(0,0,-32),(34,34,130))
    if fx('Stage'):
        if not AFT:block('BURST','Front',fx('Stage')['Bloom'],(0,0,0),(2.,2.,2.))
        block('HYDRO','Hydrogen',v,(0,0,-188),(114,114,460))
    if AFT:
        for rid,h in [('OCEAN',0.),('LIFE',CLOUD_Z)]:
            block(rid,'Terra',fx('Sea')['centre'],(0,0,EARTH_R+h),(520000,480000,1000))

def build_base():
    sc=bpy.context.scene
    r=sc.render
    r.engine='CYCLES'
    sc.cycles.device='GPU'
    r.resolution_x,r.resolution_y,r.resolution_percentage=3840,2160,100
    r.fps=FPS;r.fps_base=1.
    r.compositor_device='CPU'
    r.use_motion_blur=True;r.motion_blur_shutter=.5
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.use_adaptive_sampling=True;sc.cycles.adaptive_threshold=.013
    sc.cycles.volume_bounces=8
    sc.cycles.transparent_max_bounces=16
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=.7 if AFT else .9
    sc['shot']=SID; sc['T0']=T0; sc['capture_fps']=PINS[SID][2]
    sc.frame_start=1;sc.frame_end=N
    _cameras()
    v=_hardware()
    _forward_joint()
    _effects(v)
    _sky()
    _bounds()
    sc.frame_set(1)
def setup_shot(shot_id):
    sid=shot_id.upper()
    sc=bpy.context.scene
    sc.camera=bpy.data.objects['CAM_'+sid]
    sc.frame_start,sc.frame_end=1,FRAMES[sid]
    sc.frame_set(1)
