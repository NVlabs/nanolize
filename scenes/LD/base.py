"""Through the sound barrier | scene D. See CONTRACT.md for builder examples.

Camera, air and launch trajectory in one translating ENU chart. At each
instant the centre exit plane is (0,0,0). There is no rotation of the world.
"""
from contextlib import contextmanager
import math, sys
from mathutils import Vector, Euler
import bpy
import shared as s

FPS = 24
GATE = 36.0
N = {'S1':71, 'S2':70, 'S3':70, 'S4':70, 'S5':70}
SHOTS = tuple(N)
D_FIRST = dict(zip(SHOTS, (1,72,142,212,282)))
T0 = {'S1':20., 'S2':31.1-35/FPS, 'S3':66.3-35/FPS,
      'S4':90.-35/FPS, 'S5':110.-69/FPS}
SLOW = 1.
ROLL_END, MACH, MAX_Q = 31.1, 66.3, 83.
TELEMETRY = s.TRACK  # range s, altitude MSL, vertical m/s, run m, horizontal m/s
BEARING, SEA, WIND = s.BEARING, s.PAD_SEA, s.PAD_WIND
HEIGHT, DIAM, FIN_SPAN = s.SV_TIP, s.SV_BASE_DIAMETER, s.SV_FIN_SPAN
F1_XY, LIP_D, DARK = s.SV_F1_XY, s.SV_F1_EXIT, s.F1_DARK_LENGTH
FROST = ((25.33,39.12),(49.18,51.68),(74.73,76.50))
JOINT, CUT, RING_END, TAPER, SHOULDER = 42.072, 42.656, 47.634, 66.913, 72.691
III_D, IU, SLA, SM, COVER = s.SV_III_DIAMETER, 84.783, 85.697, 94.232, 98.347
MIST_Z, MIST_R, MIST_TIMES = 73.1, (4.17,4.63), (65.69,66.30,66.82,67.22)
MIST_BOX = ((-24.,-24.,22.),(24.,24.,83.))
LANCE_LENGTH, LANCE_D, TRAIL_Z = 390., 17.4, -374.
BAND_BOX = ((-8.,-8.,-6.4),(8.,8.,1.))
JET_BOX = {'S1':((-36,-36,-208),(36,36,6)),'S3':((-31,-31,-102),(31,31,5))}
RIM_BOX = ((-61,-61,-656),(61,61,9))
FAN_LENGTH, FAN_ANGLES, BLEND = 755., ((85.,3.),(90.,5.),(105.,14.),(120.,22.5)), (85.,97.)
LOW_MSL, MID_MSL, VEIL_MSL = 730.,4570.,10500.  # high layer elevation estimated
MID_WIND, HIGH_WIND = (4.,9.,0.), (12.,6.,0.)  # winds aloft reconstructed
ALOTS_MSL, AIRSPEED = 12000., 212.
# Ground lenses fixed in ENU relative to the pad. S5 position at exposure 1.
STATIONS = {'S1':(1460,-2900,SEA+11), 'S2':(450,-4400,SEA+9),
            'S3':(3000,-9450,SEA+14), 'S4':(5580,-19200,SEA+17),
            'S5':(12000,-11500,SEA+ALOTS_MSL)}
ALOTS_V = (AIRSPEED*math.sin(math.radians(BEARING)), AIRSPEED*math.cos(math.radians(BEARING)), 0.)
LENS = dict(zip(SHOTS,(285.,142.,2280.,2350.,800.)))
FSTOPS = dict(zip(SHOTS,(8.,8.,11.,11.,8.)))
# Stations along the local axis for the operator's marks. Position in frame
# from TOP left, in percent. Drifts and corrections are deliberate pans.
MARK = dict(zip(SHOTS, (54.,-144.,51.,-62.,0.)))
PAN = {
 'S1': [(-6,46.1,40.5),(1,46.6,39.),(13,47.1,35.4),(24,47.,37.6),
        (37,47.7,36.2),(47,48.6,33.5),(57,48.,36.8),(66,47.8,35.8),(78,48.9,33.8)],
 'S2': [(-5,46.,50.8),(1,46.5,49.7),(16,47.8,46.1),(27,47.4,48.2),
        (36,48.3,47.8),(50,49.1,45.5),(61,48.7,47.9),(76,49.6,46.2)],
 'S3': [(-4,46.3,52.),(1,47.,50.7),(14,49.,46.8),(23,48.2,48.6),
        (36,49.4,46.9),(44,50.1,46.2),(57,48.4,49.1),(63,48.6,48.9),(76,50.9,45.)],
 'S4': [(-4,46.8,53.4),(1,47.5,52.1),(15,49.3,48.7),(26,48.4,50.9),
        (38,50.3,48.7),(46,51.5,47.5),(59,50.7,49.2),(76,53.9,46.7)],
 'S5': [(-5,45.,54.3),(1,47.,52.8),(15,52.1,47.6),(23,52.5,48.),
        (37,56.7,43.3),(49,58.2,42.1),(62,63.5,36.2),(74,65.4,34.)]
}
IDS = ('SHIP','BAND','CORE','JET','RIM','WAKE','COLLAR','FAN','LOW','LIFE','VEIL')
# build.py requests a fresh shot in every proof and farm process. Bare
# multi-view assemblies build all the cuts and select one at setup instead.
def _requested():
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if '--shot' in args:
        return args[args.index('--shot')+1].strip().upper()
    return None
REQUEST = _requested()

def views(*ids):
    return tuple(v for v in (ids or SHOTS) if REQUEST is None or v==REQUEST)

def time_at(sid,f):
    return T0[sid]+(f-1)/(FPS*SLOW)

def clock(sid):
    return dict(T=T0[sid], frames=(1,N[sid]), slow=SLOW)

def samples(sid,pre=1,post=1):
    for f in range(1-pre,N[sid]+post+1):
        yield f,time_at(sid,f)

def axis(sid,f):
    return Euler(s.attitude(time_at(sid,f))).to_matrix().col[2].copy()

def origin(sid):
    return s.flight_position(T0[sid])

def travel(sid,f):
    return s.flight_position(time_at(sid,f))-origin(sid)

def station(sid,f):
    v=Vector(STATIONS[sid])
    if sid=='S5': v+=Vector(ALOTS_V)*((f-1)/FPS)
    return v

def camera_at(sid,f):
    return station(sid,f)-s.flight_position(time_at(sid,f))

def zone(sid,margin=2.5):
    pts=[camera_at(sid,f) for f in range(1,N[sid]+1)]
    return [[round(fn(v[i] for v in pts)+m,3) for i in range(3)]
            for fn,m in ((min,-margin),(max,margin))]

def mark_uv(sid,f):
    knots=PAN[sid]
    for i,(a,b) in enumerate(zip(knots,knots[1:])):
        if f<=b[0]:
            p,q=knots[max(0,i-1)],knots[min(len(knots)-1,i+2)]
            dt=b[0]-a[0]
            u=max(0.,(f-a[0])/dt)
            return tuple(.01*((1-u*u*(3-2*u))*a[j]+u*u*(3-2*u)*b[j]+
                          u*(1-u)*dt*((1-u)*(b[j]-p[j])/(b[0]-p[0])-
                             u*(q[j]-a[j])/(q[0]-a[0]))) for j in (1,2))
    return tuple(x*.01 for x in knots[-1][1:])

def pose(sid,f):
    """Reconstructed mount, no roll. Returns floating ENU eye and orientation."""
    eye=camera_at(sid,f)
    x,y=mark_uv(sid,f)
    dx,dy=(x-.5)*GATE/LENS[sid],(.5-y)*GATE*9/16/LENS[sid]
    ray=(axis(sid,f)*MARK[sid]-eye).normalized()
    q=ray.to_track_quat('-Z','Y')
    for _ in range(3):
        q=(ray-(q @ Vector((dx,dy,0)))/math.sqrt(1+dx*dx+dy*dy)).to_track_quat('-Z','Y')
    return eye,q

def sightline(sid,f,u,v,msl):
    """Point at height msl seen at (u,v) from top left. Local to air(sid)
    at frame f. To locate a drifting parent at f=1, subtract wind*(f-1)/24.
    """
    eye,q=pose(sid,f)
    d=q @ Vector(((u-.5)*GATE/LENS[sid],(.5-v)*GATE*9/16/LENS[sid],-1))
    p=station(sid,f)
    return p+d*((SEA+msl-p.z)/d.z)-origin(sid)

def body(sid): return bpy.data.objects['D_Body_'+sid]
def flight(sid): return bpy.data.objects['D_Flight_'+sid]
def air(sid): return bpy.data.objects['D_Air_'+sid]
def sky(): return bpy.context.scene.get('D_sky')
def _collection(name,parent=None,sid=None):
    c=bpy.data.collections.get(name)
    if c is None:
        c=bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    if sid: c['D_view']=sid
    return c

@contextmanager
def package(code,sid=None):
    """Catch factories which link to the scene, regroup under ID[/ID_sid].
    Use a unique ID_ prefix from the start for shared lookup by name.
    """
    c=_collection(code)
    if sid: c=_collection(code+'_'+sid,c,sid)
    pools=(bpy.data.objects,bpy.data.meshes,bpy.data.materials,bpy.data.curves,
           bpy.data.volumes,bpy.data.node_groups,bpy.data.images,bpy.data.lights,
           bpy.data.textures,bpy.data.actions,bpy.data.shape_keys)
    seen=[set(pool) for pool in pools]
    try:
        yield c
    finally:
        prefix=code+'_'
        for pool,old in zip(pools,seen):
            for item in set(pool)-old:
                if not item.name.startswith(prefix): item.name=prefix+item.name
                if isinstance(item,bpy.types.Object):
                    if item.name not in c.objects: c.objects.link(item)
                    for other in list(item.users_collection):
                        if other!=c: other.objects.unlink(item)

def bind_stack(v,sid=None):
    """One physical assembly, keyed in the same inertial chart as the smoke."""
    sc=bpy.context.scene
    sid=sid or sc['D_shot']
    sc['D_stack']=v
    v.parent=flight(sid)
    for f,t in samples(sid,pre=96,post=2): s.set_stack(v,t,f,flight=True)
    return v

def pressure_rim(root, width=1.90, length=.65, gain=.7):
    """Optional S4 starting grade for the full shared 'rim' grid ONLY.

    Emission from the actual advecting flame and temperature grids. Soot
    scattering is negligible at this height. Avoid spending secondary rays
    on it inside the much larger, optically thin expanding wake. Apply once
    after launch_gas, before custom edits. Keep the cooling lookup local
    when changing the scale of the gas as ambient pressure falls.
    """
    vdb=next((o for o in root.children if o.type=='VOLUME'),None)
    if vdb is None: raise ValueError('RIM has no populated frames')
    nt=vdb.data.materials[0].node_tree
    pv=next(n for n in nt.nodes if n.type=='PRINCIPLED_VOLUME')
    output=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
    for n in nt.nodes:
        if n.type=='TEX_COORD' and n.object==body('S4'): n.object=root
    e=nt.nodes.new('ShaderNodeEmission')
    m=nt.nodes.new('ShaderNodeMath')
    m.name='Rim gain'
    m.operation='MULTIPLY'
    m.inputs[1].default_value=gain
    nt.links.new(pv.inputs['Emission Strength'].links[0].from_socket,m.inputs[0])
    nt.links.new(pv.inputs['Emission Color'].links[0].from_socket,e.inputs[0])
    nt.links.new(m.outputs[0],e.inputs[1])
    nt.links.new(e.outputs[0],output.inputs['Volume'])
    for f,t in samples('S4'):
        r=width*s._interp(((83.,.825),(90.,1.),(97.,1.19)),t)
        root.scale=(r,r,length)
        root.keyframe_insert(data_path='scale',frame=f)
    return root

def _empty(c,name,parent=None):
    o=bpy.data.objects.new(name,None)
    c.objects.link(o)
    o.parent=parent
    o.empty_display_size=.25
    return o

def _rig(c,sid):
    # Rebase the moving ENU origin without changing rotation, scale or parallax.
    a=_empty(c,'D_Air_'+sid)
    p=_empty(c,'D_Flight_'+sid,a)
    b=_empty(c,'D_Body_'+sid,p)
    for f,t in samples(sid,pre=120,post=3):
        dist=s.flight_position(t)-origin(sid)
        a.location=-dist
        p.location=dist
        b.rotation_euler=s.attitude(t)
        for obj,prop in ((a,'location'),(p,'location'),(b,'rotation_euler')):
            obj.keyframe_insert(data_path=prop,frame=f)
    data=bpy.data.cameras.new('CAM_'+sid)
    cam=bpy.data.objects.new(data.name,data)
    c.objects.link(cam)
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=GATE
    data.lens=LENS[sid]
    data.clip_start=1.
    data.clip_end=1.e9
    data.dof.use_dof=True
    data.dof.aperture_fstop=FSTOPS[sid]
    data.dof.aperture_blades=9
    cam.rotation_mode='QUATERNION'
    for f,t in samples(sid):
        cam.location,cam.rotation_quaternion=pose(sid,f)
        data.dof.focus_distance=(cam.location-axis(sid,f)*51).length
        data.keyframe_insert(data_path='dof.focus_distance',frame=f)
        cam.keyframe_insert(data_path='location',frame=f)
        cam.keyframe_insert(data_path='rotation_quaternion',frame=f)
    return cam

def _sky_keys(sid):
    sun=sky()
    if sun and sun.get('world')==bpy.context.scene.world and sun.get('sun'):
        for f,t in samples(sid): s.set_flight_sky(sun,t,f)

def setup_shot(shot_id):
    sid=shot_id.upper()
    sc=bpy.context.scene
    if sc.get('D_shot')!=sid:
        sc['D_shot']=sid
        _sky_keys(sid)
        if sc.get('D_stack'): bind_stack(sc['D_stack'],sid)
    for col in bpy.data.collections:
        if 'D_view' in col:
            col.hide_render=col.hide_viewport=(col['D_view']!=sid)
    sc.camera=bpy.data.objects['CAM_'+sid]
    sc.frame_start=1
    sc.frame_end=N[sid]
    sc.frame_set(1)

def build_base():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.device='GPU'
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.012
    sc.cycles.max_bounces=12
    sc.cycles.volume_bounces=8
    sc.render.resolution_x=3840
    sc.render.resolution_y=2160
    sc.render.resolution_percentage=100
    sc.render.fps=FPS
    sc.render.fps_base=1
    sc.render.use_motion_blur=True
    sc.render.motion_blur_shutter=.5
    sc.render.compositor_device='CPU'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=.9
    first=REQUEST or 'S1'
    if first=='S4':
        sc.cycles.volume_step_rate=2.
        sc.cycles.volume_max_steps=192
    c=_collection('D_Mounts')
    for sid in SHOTS: _rig(c,sid)
    sc['D_shot']=first
    sc['D_sky']=s.flight_sky('D_Daylight',T=T0[first],onboard=False)
    _sky_keys(first)
    _proxies()
    setup_shot(first)

# Layout models only. Every box is replaced by its department.
_CORNERS=[(x,y,z) for z in (-.5,.5) for y in (-.5,.5) for x in (-.5,.5)]
_FACES=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]

def _swatch(name,rgb,strength=0.,alpha=1.):
    k='D_layout_'+name
    if bpy.data.materials.get(k): return bpy.data.materials[k]
    m=bpy.data.materials.new(k)
    m.diffuse_color=(*rgb,alpha)
    m.use_nodes=True
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*rgb,1.)
    p.inputs['Roughness'].default_value=.47
    p.inputs['Alpha'].default_value=alpha
    if strength:
        p.inputs['Emission Color'].default_value=(*rgb,1.)
        p.inputs['Emission Strength'].default_value=strength
    return m

def _box(c,parent,label,loc,size,mat,angle=0.):
    key=c.name+'_'+label
    mesh=bpy.data.meshes.new(key)
    mesh.from_pydata([tuple(x*d for x,d in zip(pt,size)) for pt in _CORNERS],[],_FACES)
    mesh.materials.append(mat)
    obj=bpy.data.objects.new(key,mesh)
    c.objects.link(obj)
    obj.parent=parent
    obj.location=loc
    obj.rotation_euler.z=angle
    obj.visible_shadow=False
    obj.visible_diffuse=False
    obj.visible_glossy=False
    return obj

def _vehicle(c,b):
    paint=_swatch('paint',(.808,.776,.698))
    black=_swatch('check',(.012,.013,.017))
    tin=_swatch('blanket',(.25,.244,.22))
    rime=_swatch('rime',(.91,.912,.93))
    def piece(label,z1,z2,w,m):
        _box(c,b,label,(0,0,(z1+z2)*.5),(w,w,z2-z1),m)
    for z1,z2,w,mat in [(5.3,25.33,DIAM,paint),(25.33,39.12,DIAM,rime),
                          (39.12,48.57,DIAM,paint),(48.57,49.12,DIAM,black),
                          (49.12,TAPER,DIAM,paint),(TAPER,69.9,9.,black),
                          (69.9,SHOULDER,7.62,paint),(SHOULDER,83.41,III_D,paint),
                          (83.41,SLA,III_D,black),(SLA,90.,6.,paint),
                          (90.,SM,4.76,paint),(SM,COVER,3.91,tin),
                          (COVER,100.9,3.,paint),(100.9,103.6,1.1,tin),
                          (103.6,109.8,.91,paint),(109.8,HEIGHT,.28,black)]:
        piece('stage',z1,z2,w,mat)
    for x,y in F1_XY:
        _box(c,b,'F1',(x,y,2.74),(3.61,3.61,5.48),tin)
    for i in range(4):
        a=math.pi*i*.5
        for z,h in [(12.9,15.18),(44.03,9.05)]:
            _box(c,b,'roll',(2.51*math.cos(a)+5.04*math.sin(a),
                              2.51*math.sin(a)-5.04*math.cos(a),z),(5.02,.052,h),black,a)
        a+=math.pi/4
        _box(c,b,'boattail',(5*math.cos(a),5*math.sin(a),5.7),(4.,3.9,7.4),paint,a)
        _box(c,b,'fin',(8*math.cos(a),8*math.sin(a),6.2),(3.2,.3,4.2),black,a)

def _fire(cc,b,sid):
    white=_swatch('white',(1.,.9,.63),40)
    hot=_swatch('hot',(1.,.63,.077),7)
    gold=_swatch('gold',(1.,.34,.009),3)
    amber=_swatch('amber',(1.,.152,.008),1.68)
    dark=_swatch('fuel',(.096,.031,.013),.45)
    if sid!='S5':
        mix=cc['RIM' if sid in ('S2','S4') else 'JET']
        scale={'S1':1.,'S2':1.,'S3':1.29,'S4':2.}[sid]
        for x,y in F1_XY:
            _box(cc['BAND'],b,'exits',(x,y,-DARK/2),(3.55,3.55,DARK),dark)
            _box(cc['CORE'],b,'hearts',(x,y,-4.6),(3.8,3.8,3.7),white)
        length={'S1':135.,'S2':LANCE_LENGTH,'S3':59.,'S4':277.}[sid]
        # White third, narrowing incandescent spine, fringe and mixing tail.
        prev=6.4
        for j,(a,w,mat) in enumerate([(45,13.,white),(121,16.,white),(163,16.8,hot),
                              (196,15.7,hot),(243,14.,hot),(285,11.6,gold),
                              (320,9.8,gold),(349,8.,amber),(375,6.5,amber),(390,4.,amber)]):
            d=min(a,length)
            ob=_box(cc['CORE'] if j<7 else mix,b,'lance',(0,0,-(prev+d)/2),
                    (w*scale,w*scale,d-prev),mat)
            for side in (-1,1):
                m=(hot if j<2 else gold if j<5 else amber)
                _box(mix,b,'edge',(side*(w*.5+.9+side*.43)*scale,0,-(prev+d)/2),
                     ((2.25+.49*(j%3))*scale,w*.8*scale,d-prev+(j%3)*3),m)
            prev=d
            if d>=length: break
    if sid=='S2':
        # Each successive parcel stays in the air where it was released.
        soot=_swatch('soot',(.073,.061,.053),0,.51)
        for k in range(-11,16):
            f=k*5
            q=travel(sid,f)+axis(sid,f)*TRAIL_Z
            q.z-=14.
            q.x+=(k*29%11)-5
            w=36.+k*13%9
            o=_box(cc['WAKE'],air(sid),'parcel',q,(w,w,34),soot,k*.29)
            for ff,sc in [(f-4,.001),(f,.45),(f+19,1.),(f+65,1.48)]:
                o.scale=(sc,sc,min(1.,2.3*sc))
                o.location=q+Vector(WIND)*((ff-f)/24.)
                o.keyframe_insert(data_path='scale',frame=ff)
                o.keyframe_insert(data_path='location',frame=ff)
    if sid=='S3':
        vap=_swatch('flash',(.9,.95,1.),.58,.53)
        o=_empty(cc['COLLAR'],'D_layout_Mach',b)
        o.location.z=MIST_Z
        for r,z,h in ((6.2,-1.4,2.7),(9.4,-4,2.5),(11.4,-6.5,2.6)):
            _box(cc['COLLAR'],o,'mist',(0,0,z),(2*r,1.86*r,h),vap)
        for f,w,z in [(1,.001,0),(21,.001,0),(27,.52,0),(36,1.,0),
                      (43,.91,-3),(50,.72,-12),(57,.001,-24),(70,.001,-36)]:
            o.scale=(w,w,w)
            o.location.z=MIST_Z+z
            o.keyframe_insert(data_path='scale',frame=f)
            o.keyframe_insert(data_path='location',frame=f)
    if sid in ('S4','S5'):
        t=time_at(sid,36)
        root=cc['FAN']
        lens=math.tan(math.radians(s._interp(FAN_ANGLES,t)))
        start=66 if sid=='S4' else 4
        if sid=='S5':
            _box(root,b,'throat',(0,0,-18),(20,20,41),hot)
            _box(root,b,'glow',(0,0,3.),(20,20,12),_swatch('glow',(1.,.29,.156),2.,.55))
        for j in range(18):
            z=start+(j+.5)*39
            half=6.65+z*lens
            m=_swatch('fan'+str(j),(.39,.62,.91),.99,.48*(1.-j/18)**1.25)
            for x,w in ((-.74,.4),(-.1,.64),(.71,.35)):
                ob=_box(root,b,'lane',(x*half,0,-z),(w*half,.24*half,42.0),m)
                for f in (0,71):
                    fact=math.tan(math.radians(s._interp(FAN_ANGLES,time_at(sid,f))))/lens
                    ob.scale.x=ob.scale.y=fact
                    ob.location.x=x*half*fact
                    ob.keyframe_insert(data_path='location',frame=f)
                    ob.keyframe_insert(data_path='scale',frame=f)

# Representative contact points of the *edges* of the cloud fragments.
# (reference frame, x, y, height MSL). Positions in the lens, never cards.
CLOUD_MARKS = {
 'LOW': {'S1':[(28,.32,.48,823.),(51,.96,.12,766.)],
         'S2':[(26,.05,.68,837.),(50,.72,.41,786.)]},
 'LIFE':{'S2':[(35,.23,.16,4680.)],
         'S3':[(9,.69,.46,4610.),(62,.25,.62,4650.)]},
 'VEIL':{'S1':[(17,.73,.14,VEIL_MSL)],'S2':[(39,.25,.57,VEIL_MSL)],
         'S3':[(25,.77,.21,VEIL_MSL)],'S4':[(23,.13,.34,VEIL_MSL)]}
}
def _weather(cc,sid):
    for dept,wind,opacity in [('LOW',WIND,.35),('LIFE',MID_WIND,.126),('VEIL',HIGH_WIND,.052)]:
        for f,u,v,alt in CLOUD_MARKS[dept].get(sid,()):
            p=sightline(sid,f,u,v,alt)
            d=p+origin(sid)-station(sid,f)
            h=d.length*20.25/LENS[sid]
            right=Vector((d.y,-d.x,0.)).normalized()
            side=1 if u>.5 else -1
            angle=math.atan2(right.y,right.x)
            for n,(w,dep,ht) in enumerate(((1.09,.22,.107),(.88,.25,.16),(.71,.23,.12))):
                m=_swatch(dept+str(n),(.55,.647,.735),.28,opacity*(1.-n*.13))
                x=p+right*((w*.5+.081*n)*side*h)+Vector((0,0,-n*h*.105))
                o=_box(cc[dept],air(sid),'bank',x,(w*h,dep*h,ht*h),m,angle)
                for t in (0,N[sid]+1):
                    o.location=x+Vector(wind)*((t-f)/FPS)
                    o.keyframe_insert(data_path='location',frame=t)

def _proxies():
    roots={key:_collection('PROXY_'+key) for key in IDS}
    for sid in views():
        cc={k:_collection(c.name+'_'+sid,c,sid) for k,c in roots.items()}
        b=body(sid)
        _vehicle(cc['SHIP'],b)
        _fire(cc,b,sid)
        _weather(cc,sid)
