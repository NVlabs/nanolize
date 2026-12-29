"""Flight 376 • E • Night comes up from behind
World at the straight white nose at flight height. The Z datum is the tube axis.
Use jet() for airframe details, earth() for geographic features.
All time functions below are evaluated while building and become ordinary keys.
"""
from math import sin, cos, tan, radians, pi, sqrt
import bpy
from mathutils import Vector, Euler
import shared

FPS, RESOLUTION = 24, (3840,2160)
FIRST, CONTACT, TOTAL = 1343, 518, 671
START = dict(S1=1, S2=85, S3=225, S4=351, S5=560)
FRAMES = dict(S1=84, S2=140, S3=126, S4=209, S5=112)
T0 = dict(S1=-150., S2=-108., S3=-46., S4=-167/24, S5=42/24)
IDS = ('RIB','EDGE','SKIN','TIP','NEEDLE','LAND','BANKS','DISTANT','TOWERS','LIFE','RIM')
# 096 track, camera rides with the nose.
LAT_LON, MACH, ALT, ASL = (20.4,-9.), 2.04, 16300., 390.
R = shared.EARTH_RADIUS
TRACK, TRIM, SPEED = 96., 1.5, 567.
SUN_AZ, SUN_EL, AXIS, OVERTAKE = 79., 65., 138000., 124.
SUN_RAY = shared._bearing(SUN_AZ,SUN_EL)
VEL = shared._bearing(TRACK)*SPEED
ROT = (0.,radians(TRIM),radians(-90-TRACK))
M = Euler(ROT).to_matrix()
JET, AIR, SHADOW, SUN, EARTH = 'E_001','E_Air','E_Umbra','E_LAMP_Sun','E_Earth'
BOUNCE = 'E_LAMP_Rim'
BOUNCE_AT, BOUNCE_AIM, BOUNCE_SIZE = (16.,36.,-3.),(20.,0.,-.6),(46.,1.65)
OGIVE, TIP_START = 'E_001.Port.Ogive', 11.72
LE, Z = shared._wing_le, shared._wing_z
SECTION = (1.75,2.065,2.38,2.69,3.,3.32,3.64,3.98,4.35,4.77,5.23,
           5.71,6.21,6.74,7.30,7.88,8.49,9.08,9.68,10.28,10.88,11.41,11.87,12.27,12.60)
HERO = (5.23,5.71,6.21)
STRIP = .575
LID = (23.225,-1.96,Z(23.225,1.96))
LID_RADII = (.147,.124,.015,.007)  # cover, bolt circle, drive, screw head
NAV_S = 12.28
NAV = (LE(NAV_S),-NAV_S,Z(LE(NAV_S),NAV_S))
# s = distance outboard, u = chordwise distance from leading edge
def port(s,u=0,dz=0):
    x=LE(s)+u
    return Vector((x,-s,Z(x,s)+dz))
def world(xyz):
    return M @ Vector(xyz)
def jet(): return bpy.data.objects[JET+'.F-WTSS']
def earth(): return bpy.data.objects[EARTH]
def axis(): return bpy.data.objects[SHADOW+'.Axis']
def rim(): return bpy.data.materials[AIR+'.rim']
def seconds(sid,f): return (round(T0[sid]*FPS)+f-1)/FPS
def scene_frame(sid,f): return START[sid]+f-1
def ground_z(x,y,asl=ASL):
    return asl-ALT-(x*x+y*y)/(2*(R+asl))
def geo(x,y,asl=ASL):
    return Vector((x,y,ground_z(x,y,asl)))
def travel(t):
    return (-VEL.x*t, -VEL.y*t, -(SPEED*t)**2/(2*R))
def tilt(t):
    return (VEL.y*t/R, -VEL.x*t/R, 0.)
def at_time(point,t):
    return Euler(tilt(t)).to_matrix() @ Vector(point) + Vector(travel(t))
def distance(p,t):
    """Signed distance in the plane normal to the solar ray. Positive on the lit side."""
    return (Vector(p)+Vector((AXIS-OVERTAKE*t,0,0))).cross(SUN_RAY).length-AXIS*sqrt(1-SUN_RAY.x**2)
def partial(t):
    # The sky near contact is already deep blue above the surviving warm line.
    x=max(0.,min(1.,-t/150.))
    return x**.78
def lerp(keys,t):
    if t<=keys[0][0]: return keys[0][1]
    for (a,u),(b,v) in zip(keys,keys[1:]):
        if t<=b: return u+(t-a)*(v-u)/(b-a)
    return keys[-1][1]

# Maps in metres east, north of C2, ASL bottom/top, plan radii X,Y. Primary
# weather axes only. Keep gaps. Distant storm fronts are north of the near one.
FAR = ((-79500,48100,4240,8900,5100,4300),
       (-43150,46700,4200,9250,4130,3710))
NEAR = ((-32400,27200,4130,10100,3080,2910),)
BANKS = ( # centre x,y, top ASL, radii, twist degrees CCW
    (-106800,51100,4520,3510,1140,-11),(-86900,23300,4730,3400,1050,10),
    (-77000,29400,4960,5700,1500,-23),(-61500,26800,4730,4800,1650,33),
    (-55200,21100,4580,2600,850,21),(-47800,35000,4370,4110,2150,18),
    (-37900,21500,4580,2900,1160,-11),(-24900,33500,4690,2920,1390,12),
    (-22100,17400,4380,3400,1620,-16),(-14500,38500,4730,7200,2270,-21),
    (-6900,26800,4510,3270,1280,36),(4300,23500,4470,4280,1300,14),
    (14300,38700,4700,6300,1780,-18),(24300,31000,4600,4300,2100,-8),
    (-157500,76600,4860,5360,1620,22),(-68700,72000,4770,5800,2110,18),
    (-9600,55100,4280,3600,1500,-22),(56300,47700,4480,4400,1850,14))
DUST = ((-86000,38500,1700,19000,6700),(-53800,24000,2100,12400,4300),
        (-23200,52500,1600,23000,7500),(1500,31600,1870,15100,4800),
        (24500,65800,1310,19500,6600))
RIM_Y = (100000.,268000.)
# x, y, horizontal half length for the most distant ragged low shelves.
SHELVES = ((-178000,164000,16600),(-86000,194000,44600),(-45000,160000,15000),
           (-2000,208000,28000),(83000,194000,23300),(151000,164000,22700),
           (216000,151000,26500))
LAND_CENTER, LAND_SIZE = (-43000,59000),(562000,462000)

FADE = (85000.,220000.)
SKY_RANGE = (-13000.,32500.)
CROWN_RANGE = (-1800.,6100.)
# Camera stations in aircraft coordinates. Angles are aft from port and down
# from local horizontal. Use world Z as up. S4 is the one free tracking lens.
P1=port(5.71,.215)
P2=at_time(geo(-79500,48100,8400),seconds('S2',70.5))
P3=at_time(geo(-35000,29400,8750),seconds('S3',63.5))
P4=Vector((30,0,0))
P5=port(11.41,.19)
SUBJECT = dict(S1=world(P1), S2=P2, S3=P3, S4=world(P4), S5=world(P5))
# path = (fraction, mount, aft, down). The middle key is the point of attention.
LENS=dict(S1=53.,S2=19.,S3=59.,S4=31.,S5=44.)
MOUNT = (22.413,-1.47,.4)
PATH = {
    'S1':((0,(31.47,-5.229,-.406),49.2,14.2),
          (.55,(31.50,-5.223,-.414),47.0,14.15),
          (1,(31.522,-5.217,-.426),45.4,13.9)),
    'S2':((0,MOUNT,35.7,16.6),(.66,MOUNT,37.4,15.6),(1,MOUNT,37.6,15.48)),
    'S3':((0,(24.012,-1.472,.41),22.4,13.8),
          (.64,(24.012,-1.472,.41),23.6,14.15),
          (1,(24.012,-1.472,.41),23.9,14.21)),
    'S4':((0,(46.91,57.25,9.16),-15.25,7.54),
          (.61,(48.03,57.03,8.78),-16.25,7.28),
          (1,(48.33,57.02,8.66),-16.52,7.20)),
    'S5':((0,(36.4,-6.2,.64),46.7,4.8),
          (.50,(36.4,-6.2,.64),46.55,4.63),
          (1,(36.4,-6.2,.64),46.50,4.59))}
def aim(aft,down):
    a,d=radians(aft),radians(down)
    return world((sin(a),-cos(a),-tan(d))).to_track_quat('-Z','Y').to_euler()
def _cameras():
    c=_collection('E_Cameras')
    for sid,path in PATH.items():
        name='CAM_'+sid
        data=bpy.data.cameras.new(name)
        data.lens=LENS[sid]
        data.sensor_fit='HORIZONTAL'
        data.sensor_width=36.
        data.clip_start=.012
        data.clip_end=1200000.
        cam=_make(c,name,data)
        for u,pos,a,d in path:
            f=1+round(u*(FRAMES[sid]-1))
            cam.location=world(pos)
            cam.rotation_euler=aim(a,d)
            for prop in ('location','rotation_euler'):
                cam.keyframe_insert(data_path=prop,frame=f)
        data.dof.focus_distance=(SUBJECT[sid]-world(path[1][1])).length
        if sid=='S1':
            for u,pos,a,d in path:
                data.dof.focus_distance=(P1-Vector(pos)).length
                data.dof.keyframe_insert(data_path='focus_distance',frame=1+round(u*(FRAMES[sid]-1)))
            data.dof.use_dof=True
            data.dof.aperture_fstop=16.
            data.dof.aperture_blades=8

# Build-time animation registry. Each selected shot gets ordinary local keys.
# Own the same path again to override (e.g. look.py adjusting rim Gain).
_tracks={}
_callbacks=[]
def animate(target,path,fn,step=4):
    """fn(seconds since C2) -> value, vector or RGBA. Registered until setup_shot.
    Never delete the target later. Applies on frames 0..217 each shot.
    For a socket use base.animate(socket,'default_value',lambda t: ...)."""
    _tracks[(target.as_pointer(),path)]=(target,path,fn,step)
def untrack(target,path):
    _tracks.pop((target.as_pointer(),path),None)
def on_shot(fn):
    """For unusual build-time needs. Called with shot id after common animation."""
    _callbacks.append(fn)
def _bake(sid):
    for obj,path,fn,step in _tracks.values():
        try:
            owner=obj.id_data
        except ReferenceError:
            # Object discarded after a failed package, or a replaced world.
            continue
        # Reuse key positions across shots. Include all frames near the contact.
        frames=sorted(set(range(0,218,step)) | {1,216,217} | set(range(154,181)))
        for f in frames:
            setattr(obj,path,fn(seconds(sid,f)))
            obj.keyframe_insert(data_path=path,frame=f)
        action=owner.animation_data.action
        full=obj.path_from_id(path)
        for curve in action.fcurves:
            if curve.data_path==full:
                for p in curve.keyframe_points: p.interpolation='LINEAR'
    for fn in _callbacks: fn(sid)

def _collection(name):
    c=bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c
def _make(c,name,data=None):
    ob=bpy.data.objects.new(name,data)
    c.objects.link(ob)
    return ob
def _collect(root,col):
    for o in [root]+list(root.children_recursive):
        if col not in o.users_collection: col.objects.link(o)
        for c in list(o.users_collection):
            if c!=col: c.objects.unlink(o)

def _settings(sc):
    r=sc.render
    r.resolution_x,r.resolution_y=RESOLUTION
    r.resolution_percentage=100
    r.fps=FPS
    r.engine='CYCLES'
    r.compositor_device='CPU'
    r.image_settings.file_format='PNG'
    r.use_motion_blur=True
    r.motion_blur_shutter=.5
    sc.cycles.samples=128
    sc.cycles.device='GPU'
    sc.cycles.use_auto_tile=False
    sc.cycles.use_denoising=True
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.014
    sc.cycles.adaptive_min_samples=8
    sc.cycles.max_bounces=5
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=3
    sc.cycles.transparent_max_bounces=16
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=0.
    sc.unit_settings.system='METRIC'
    sc.frame_start,sc.frame_end=1,216
    sc.world=bpy.data.worlds.new('E_World')
    sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.042,.055,.087,1.)
    animate(bg.inputs['Strength'],'default_value',lambda t:.43+3.05*partial(t)+.85*min(1.,max(0.,-t/7)))
    sc.frame_set(1)

def _atmosphere():
    c=_collection('E_Sky')
    root=shared.horizon(prefix=AIR,phase='entry',partial=1.,gain=1.,altitude=ALT)
    _collect(root,c)
    n=rim().node_tree.nodes
    animate(n['Partial'].outputs[0],'default_value',partial)
    animate(n['Drift'].outputs[0],'default_value',lambda t:.00108*t)
    root=shared.shadow(prefix=SHADOW,phase='entry')
    _collect(root,c)
    animate(root,'location',lambda t:(OVERTAKE*t,0.,0.),32)
    s=bpy.data.lights.new(SUN,'SUN')
    s.energy=85.
    s.angle=0.
    s.color=(1.,.97,.924)
    ob=_make(c,SUN,s)
    ob.rotation_euler=(-SUN_RAY).to_track_quat('-Z','Y').to_euler()
    ob.location=SUN_RAY*80
    e=_make(c,EARTH)
    animate(e,'location',travel,16)
    animate(e,'rotation_euler',tilt,16)
    _field()

def _field():
    """Shader outputs for dust, ambient skylight over terrain and billow scatter.
    Coordinates follow the very same moving shadow object that filters the SUN.
    No built-in illumination. Keep atmospheric objects invisible to diffuse rays
    if self-lit and disable emission sampling on their materials.
    """
    g=bpy.data.node_groups.new('E_Field','ShaderNodeTree')
    for name in ('Distance','Sky','Partial','Seconds','Range','Fade','Crown'):
        g.interface.new_socket(name=name,in_out='OUTPUT',socket_type='NodeSocketFloat')
    def node(tp,x,y):
        n=g.nodes.new(tp)
        n.location=(x*220,y*220)
        return n
    def bind(a,b):
        if isinstance(a,bpy.types.NodeSocket): g.links.new(a,b)
        else: b.default_value=a
    def math(op,a,b,x,y,vec=False):
        n=node('ShaderNodeVectorMath' if vec else 'ShaderNodeMath',x,y)
        n.operation=op
        bind(a,n.inputs[0])
        if b!=None: bind(b,n.inputs[1])
        return n.outputs[1 if vec and op=='LENGTH' else 0]
    def vector(*p): return math(*p,True)
    tc=node('ShaderNodeTexCoord',0,3)
    tc.object=axis()
    a=vector('ADD',tc.outputs['Object'],(AXIS,0.,0.),1,3)
    a=vector('CROSS_PRODUCT',a,SUN_RAY,2,3)
    d=math('SUBTRACT',vector('LENGTH',a,None,3,3),axis()['radius_m'],4,3)
    h=node('ShaderNodeMapRange',5,2)
    h.interpolation_type='SMOOTHERSTEP'
    bind(d,h.inputs[0])
    h.inputs[1].default_value,h.inputs[2].default_value=SKY_RANGE
    p=node('ShaderNodeValue',4,0)
    animate(p.outputs[0],'default_value',partial)
    t=node('ShaderNodeValue',4,-1)
    animate(t.outputs[0],'default_value',lambda t:t,32)
    pos=node('ShaderNodeNewGeometry',1,-2).outputs['Position']
    r=vector('LENGTH',vector('MULTIPLY',pos,(1.,1.,0.),2,-2),None,3,-2)
    fade=node('ShaderNodeMapRange',5,-2)
    fade.interpolation_type='SMOOTHERSTEP'
    bind(r,fade.inputs[0])
    fade.inputs[1].default_value,fade.inputs[2].default_value=FADE
    top=node('ShaderNodeMapRange',5,4)
    top.interpolation_type='SMOOTHERSTEP'
    bind(d,top.inputs[0])
    top.inputs[1].default_value,top.inputs[2].default_value=CROWN_RANGE
    end=node('NodeGroupOutput',7,1)
    for i,s in enumerate((d,h.outputs[0],p.outputs[0],t.outputs[0],r,fade.outputs[0],top.outputs[0])):
        bind(s,end.inputs[i])
def field(tree):
    n=tree.nodes.new('ShaderNodeGroup')
    n.node_tree=bpy.data.node_groups['E_Field']
    return n

# The shared exterior remains a real anchor in every partial build. Re-tessellate
# the close port surface at the actual LE panel stations so three teams can
# shade it independently without a second almost coincident wing.
def skin(region):
    return bpy.data.materials['E_'+region+'_Enamel']
def clear_marks(region):
    """Remove shared top markings in ONE assigned area, for replacement.
    Call before adding anything to that area's markings, never on a neighbour.
    Keeps the common mesh, mods and material slots. Does not touch the shell.
    """
    if region not in ('RIB','EDGE','SKIN','TIP'):
        raise ValueError(region)
    import bmesh
    for suffix in ('seam','steel','ink','alloy'):
        obj=bpy.data.objects.get(JET+'.Port.Skin.'+suffix)
        if not obj: continue
        mesh=obj.data
        bm=bmesh.new()
        bm.from_mesh(mesh)
        drop=[]
        for face in bm.faces:
            x,y,z=face.calc_center_median()
            s=abs(y)
            mid=.5*(Z(x,s,True)+Z(x,s,False))
            if z<mid: continue
            if s>=TIP_START: r='TIP'
            elif x-LE(s)>.59: r='SKIN'
            elif HERO[0]-.004<=s<=HERO[2]+.004: r='RIB'
            else: r='EDGE'
            if r==region: drop.append(face)
        bmesh.ops.delete(bm,geom=drop,context='FACES')
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

def _fair_seams():
    """Fit the close existing top LE rules to the denser camber grid.
    Preserve shared face assignments and strip width, including end stations.
    """
    import bmesh
    me=bpy.data.objects[JET+'.Port.Skin.seam'].data
    bm=bmesh.new()
    bm.from_mesh(me)
    edges=set()
    for f in bm.faces:
        x,y,z=f.calc_center_median()
        if 5.19<-y<6.25 and x-LE(y)<.595 and z>Z(x,y)-.015:
            edges.update(e for e in f.edges if e.calc_length()>.03)
    bmesh.ops.subdivide_edges(bm,edges=list(edges),cuts=15,use_grid_fill=True)
    for v in bm.verts:
        x,y,z=v.co
        if 5.14<-y<6.31 and 0<x-LE(y)<.60 and z>Z(x,y)-.015:
            v.co.z=Z(x,y)+.00012
    bm.to_mesh(me)
    bm.free()
    me.update()

def _wing():
    ob=bpy.data.objects[OGIVE]
    old=ob.data
    # Include all original stations plus exact LE section breaks and detail
    # samples across the two closest removable panels. Original lower contour.
    stations=sorted({.70+i*(11.711-.70)/188 for i in range(189)} |
                    {TIP_START, HERO[0], HERO[2]} | {s for s in SECTION if s<TIP_START} |
                    {round(5.115+.00625*i,7) for i in range(193)})
    stations=[s for i,s in enumerate(stations) if not i or s-stations[i-1]>.000001]
    points,quads,slots,hard=[],[],[],[]
    # Split at u=.575 at the real join. At the outer edge converge back
    # to the 80-column spacing of the adjoining shared Tip, without cracks.
    NU,NV=40,40
    N=NU+NV
    rowlen=2*N+1
    for i,s in enumerate(stations):
        a=LE(s)
        chord=shared._WING_HINGE-.010-a
        cut=min(STRIP,.96*chord)
        xs=[a+cut*(j/NU)**2 for j in range(NU+1)]
        xs.extend(a+cut+(chord-cut)*(j/NV)**1.28 for j in range(1,NV+1))
        if s>11.66:
            blend=min(1.,(s-11.66)/.06)
            xs=[x*(1.-blend)+(a+chord*(j/80)**2)*blend for j,x in enumerate(xs)]
        for top,run in ((True,xs),(False,xs[:0:-1])):
            points.extend((x,-s,Z(x,s,top)) for x in run)
        if not i: continue
        k=(i-1)*rowlen
        for j in range(rowlen):
            jj=(j+1)%rowlen
            if j==N: hard.append(len(quads))
            quads.append((k+j+rowlen,k+jj+rowlen,k+jj,k+j))
            if j<NU:
                slot=1 if HERO[0]<s<=HERO[2] else 2
            elif j<N: slot=3
            else: slot=0
            slots.append(slot)
    for j in range(N):
        hard.append(len(quads))
        quads.append((j,j+1,rowlen-j-1,rowlen-j) if j else (0,1,rowlen-1))
        slots.append(0)
    me=bpy.data.meshes.new(OGIVE+'.Stationed')
    me.from_pydata(points,[],quads)
    me.update()
    me.materials.append(old.materials[0])
    for label in ('RIB','EDGE','SKIN'):
        mat=old.materials[0].copy()
        mat.name='E_'+label+'_Enamel'
        if label in ('RIB','EDGE'):
            # The forward return has a slightly more burnished lacquer.
            p=mat.node_tree.nodes.get('Principled BSDF')
            p.inputs['Coat Weight'].default_value=.81
            p.inputs['Coat Roughness'].default_value=.036
        me.materials.append(mat)
    me.polygons.foreach_set('use_smooth',[True]*len(quads))
    me.polygons.foreach_set('material_index',slots)
    for i in hard: me.polygons[i].use_smooth=False
    ob.data=me
    _fair_seams()
    # Upper hardware carries an overspray of enamel. Isolate this from
    # any fittings elsewhere on the airframe sharing the initial finishes.
    for label,col,metal in (('seam',(.34,.335,.322),.12),('alloy',(.51,.52,.52),.31),
                            ('steel',(.24,.25,.26),.56)):
        m=bpy.data.objects[JET+'.Port.Skin.'+label].data
        local=m.materials[0].copy()
        local.name='E_Port_'+label
        p=local.node_tree.nodes.get('Principled BSDF')
        p.inputs['Base Color'].default_value=(*col,1.)
        p.inputs['Metallic'].default_value=metal
        m.materials[0]=local
    if not old.users: bpy.data.meshes.remove(old)
    for side in ('Port','Starboard'):
        tip=bpy.data.objects[JET+'.'+side+'.Tip']
        if side=='Port':
            mat=me.materials[0].copy()
            mat.name='E_TIP_Enamel'
        tip.data.materials[0]=mat

def flex(o):
    """Add last to detail meshes on either outer wing. The one flex cage is keyed."""
    if 'E_Bend' not in o.modifiers:
        m=o.modifiers.new('E_Bend','LATTICE')
        m.object=bpy.data.objects['E_Flex']
    return o
def _flex(c):
    data=bpy.data.lattices.new('E_Flex')
    data.points_u,data.points_v,data.points_w=2,29,2
    data.interpolation_type_v='KEY_BSPLINE'
    ob=_make(c,'E_Flex',data)
    ob.parent=jet()
    ob.location=(33,0,-.5)
    sizes=[max(p.co[i] for p in data.points)-min(p.co[i] for p in data.points) for i in range(3)]
    ob.scale=(40/sizes[0],28/sizes[1],5/sizes[2])
    ob.shape_key_add(name='Basis')
    for side,sig in (('Port',-1),('Starboard',1)):
        key=ob.shape_key_add(name=side,from_mix=False)
        key.slider_min=-1.
        for p in key.data:
            y=p.co[1]*ob.scale.y*sig
            p.co[2]+=.10*(max(0.,y-7.25)/5.53)**2/ob.scale.z
        animate(key,'value',lambda t,q=sig:.34*sin(1.93*t+.2*q)+.20*sin(3.86*t+.8*q)+.052*sin(6*pi*t+1.1*q)+.019*sin(10*pi*t),1)
        for o in jet().children_recursive:
            if o.name.startswith(JET+'.'+side+'.') and o.type in ('MESH','CURVE'):
                if any(w in o.name for w in ('Ogive','Elevon','TrimJoint','HingeSeal','Tip','WingReg','Skin.','Nav')):
                    flex(o)

def _rimlight(c):
    # The atmospheric shell is visible in glossy paths but cannot be sampled
    # as a light. A strip light catches the curved RR58 tube.
    receiver=bpy.data.collections.new('E_TubeOnly')
    receiver.objects.link(bpy.data.objects[JET+'.Monocoque'])
    data=bpy.data.lights.new(BOUNCE,'AREA')
    ob=_make(c,BOUNCE,data)
    ob.light_linking.receiver_collection=receiver
    ob.parent=jet()
    ob.location=BOUNCE_AT
    ob.rotation_euler=(Vector(BOUNCE_AIM)-Vector(BOUNCE_AT)).to_track_quat('-Z','Y').to_euler()
    data.shape='RECTANGLE'
    data.size,data.size_y=BOUNCE_SIZE
    data.diffuse_factor=0.
    data.volume_factor=0.
    data.color=(.47,.71,1.)
    data.energy=2600.
    animate(data,'energy',lambda t:lerp(((-150,2950.),(-7,2500.),(-2,1610.),(0,1160.)),t))
def _aircraft():
    c=_collection('E_Concorde')
    ac=shared.concorde(position=(0,0,0),rotation=ROT,prefix=JET,state='cruise',lights=False)
    _collect(ac,c)
    _wing()
    _flex(c)
    _rimlight(c)
    for name,power in (('redlight',8.),('greenlight',7.),('whitelight',5.)):
        m=bpy.data.materials[JET+'.'+name]
        p=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        v=p.inputs['Emission Strength']
        animate(v,'default_value',lambda t,a=power:a*lerp(((1/24,0.),(3/24,.76),(6/24,1.)),t),1)

# Low-cost dimensional mockups in the actual moving frame. Small machined
# accents sit ON the permanent 001. Weather uses the common moving field.
def _material(label,color,metal=0.,rough=.5):
    m=bpy.data.materials.new('BLOCK_'+label)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    return m
def _weather(label,color,low,high,amount=1.,far=False):
    m=_material(label,color,rough=.86)
    t=m.node_tree
    m.cycles.emission_sampling='NONE'
    p=t.nodes.get('Principled BSDF')
    group=field(t)
    n=t.nodes.new('ShaderNodeMixRGB')
    source='Crown' if label in ('TOWERS','DISTANT') else 'Sky'
    t.links.new(group.outputs[source],n.inputs[0])
    n.inputs[1].default_value=(*low,1.)
    n.inputs[2].default_value=(*high,1.)
    # Darken the scattered component as the umbra closes overhead.
    a=t.nodes.new('ShaderNodeMapRange')
    t.links.new(group.outputs['Partial'],a.inputs[0])
    a.inputs[2].default_value=.56
    a.inputs[3].default_value=.15
    t.links.new(n.outputs[0],p.inputs['Emission Color'])
    t.links.new(a.outputs[0],p.inputs['Emission Strength'])
    if label in ('Sand','Dust'):
        v=t.nodes.new('ShaderNodeVectorMath')
        v.operation='SCALE'
        v.inputs[0].default_value=(*color,)
        if label=='Sand':
            # A cooler indirect contribution in the long western shadow.
            albedo=t.nodes.new('ShaderNodeMixRGB')
            albedo.inputs[1].default_value=(.298,.269,.205,1.)
            albedo.inputs[2].default_value=(*color,1.)
            t.links.new(group.outputs['Sky'],albedo.inputs[0])
            t.links.new(albedo.outputs[0],v.inputs[0])
        t.links.new(a.outputs[0],v.inputs[3])
        t.links.new(v.outputs[0],p.inputs['Base Color'])
    # Low-frequency broad shapes to judge speed and atmospheric perspective
    # against the bright rim. The mockups have no independent light source.
    tc=t.nodes.new('ShaderNodeTexCoord')
    tc.object=earth()
    vec=t.nodes.new('ShaderNodeVectorMath')
    vec.operation='MULTIPLY'
    vec.inputs[1].default_value=(.000137,.000255,.0004) if label=='Sand' else (.0005,.00051,.00072)
    t.links.new(tc.outputs['Object'],vec.inputs[0])
    tex=t.nodes.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value=1.
    tex.inputs['Detail'].default_value=3.
    tex.inputs['Roughness'].default_value=.54
    tex.inputs['Distortion'].default_value=1.1 if label=='Sand' else .56
    t.links.new(vec.outputs[0],tex.inputs['Vector'])
    def smooth(socket,lo,hi,x,y):
        mp=t.nodes.new('ShaderNodeMapRange')
        mp.interpolation_type='SMOOTHSTEP'
        t.links.new(socket,mp.inputs[0])
        for i,vv in enumerate((lo,hi,x,y),1): mp.inputs[i].default_value=vv
        return mp.outputs[0]
    def calc(op,x,y):
        math=t.nodes.new('ShaderNodeMath')
        math.operation=op
        for i,val in enumerate((x,y)):
            if isinstance(val,bpy.types.NodeSocket): t.links.new(val,math.inputs[i])
            else: math.inputs[i].default_value=val
        return math.outputs[0]
    mask=None
    if label=='Sand':
        fleck=smooth(tex.outputs[0],.29,.71,.84,1.075)
        # A low residual scatter remains even in deep shadow. The reference
        # is warm brown-black below the cold thread, never digital zero.
        lift=t.nodes.new('ShaderNodeMixRGB')
        lift.inputs[1].default_value=(.0185,.0138,.0125,1.)
        t.links.new(a.outputs[0],lift.inputs[0])
        t.links.new(n.outputs[0],lift.inputs[2])
        t.links.new(lift.outputs[0],p.inputs['Emission Color'])
        t.links.new(fleck,p.inputs['Emission Strength'])
        t.links.new(calc('MULTIPLY',a.outputs[0],fleck),v.inputs[3])
    else:
        # Shadowed sides of the blockout clouds should be readable even near C2.
        dp=t.nodes.new('ShaderNodeVectorMath')
        dp.operation='DOT_PRODUCT'
        dp.inputs[1].default_value=SUN_RAY
        t.links.new(t.nodes.new('ShaderNodeNewGeometry').outputs['Normal'],dp.inputs[0])
        slope=smooth(dp.outputs['Value'],-.55,.92,.27,1.14)
        gain=calc('MULTIPLY',slope,smooth(tex.outputs[0],.23,.73,.62,1.16))
        if label in ('TOWERS','DISTANT'):
            height=t.nodes.new('ShaderNodeSeparateXYZ')
            t.links.new(tc.outputs['Generated'],height.inputs[0])
            gain=calc('MULTIPLY',gain,smooth(height.outputs[2],.05,.94,.1,1.08))
        t.links.new(calc('MULTIPLY',a.outputs[0],gain),p.inputs['Emission Strength'])
        if label in ('Banks','Dust','Sill'):
            # A broken footprint so the eye can follow the moving shadows.
            sub=t.nodes.new('ShaderNodeVectorMath')
            sub.operation='SUBTRACT'
            sub.inputs[1].default_value=(.5,.5,.5)
            t.links.new(tc.outputs['Generated'],sub.inputs[0])
            flat=t.nodes.new('ShaderNodeVectorMath')
            flat.operation='MULTIPLY'
            flat.inputs[1].default_value=(1.,1.,.0 if label=='Dust' else .36)
            t.links.new(sub.outputs[0],flat.inputs[0])
            size=t.nodes.new('ShaderNodeVectorMath')
            size.operation='LENGTH'
            t.links.new(flat.outputs[0],size.inputs[0])
            rimnoise=calc('MULTIPLY',tex.outputs[0],.64)
            h=calc('SUBTRACT',size.outputs[1],rimnoise)
            mask=smooth(h,-.27 if label=='Dust' else -.05,.18,1.-amount,1.)
            if label=='Banks':
                # Tighten only the small projected shadow edges as light fails.
                path=t.nodes.new('ShaderNodeLightPath')
                tight=smooth(h,.02,.07,0.,1.)
                contrast=calc('SUBTRACT',tight,mask)
                strength=calc('MULTIPLY',path.outputs['Is Shadow Ray'],calc('SUBTRACT',1.,group.outputs['Partial']))
                mask=calc('ADD',mask,calc('MULTIPLY',strength,contrast))
                # One broken top, with no second floating layer below it.
                back=t.nodes.new('ShaderNodeNewGeometry').outputs['Backfacing']
                mask=calc('MAXIMUM',mask,back)
    if amount<1 or far:
        mix=t.nodes.new('ShaderNodeMixShader')
        tr=t.nodes.new('ShaderNodeBsdfTransparent')
        t.links.new(p.outputs[0],mix.inputs[1])
        t.links.new(tr.outputs[0],mix.inputs[2])
        if far:
            mask=group.outputs['Fade'] if mask is None else calc('MAXIMUM',group.outputs['Fade'],mask)
        if mask is not None: t.links.new(mask,mix.inputs[0])
        else: mix.inputs[0].default_value=1.-amount
        t.links.new(mix.outputs[0],t.nodes.get('Material Output').inputs[0])
    return m
def _box(region,loc,dims,mat,angle=0.,parent=None,bevel=0,cast=True):
    name='BLOCK_'+region
    c=bpy.data.collections['PROXY_'+region]
    mesh=bpy.data.meshes.new(name)
    x,y,z=(v/2 for v in dims)
    verts=[(i*x,j*y,k*z) for k in (-1,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    mesh.from_pydata(verts,[],[(3,2,1,0),(4,5,6,7)]+[(j,(j+1)%4,(j+1)%4+4,j+4) for j in range(4)])
    mesh.materials.append(mat)
    obj=_make(c,name,mesh)
    obj.parent=earth() if parent is None else parent
    obj.location=loc
    obj.rotation_euler.z=radians(angle)
    if bevel:
        m=obj.modifiers.new(name,'BEVEL')
        m.width=bevel
        m.segments=4
        m.harden_normals=True
    obj.visible_shadow=cast
    if parent==None:
        obj.visible_diffuse=False
    return obj
def _proxies():
    for name in IDS: _collection('PROXY_'+name)
    dull=_material('Brushed',(.50,.53,.55),.68,.33)
    silver=_material('Glint',(.76,.78,.79),.81,.16)
    neutral=_material('Seal',(.41,.39,.37),.24,.38)
    # Thin dimensional pads on the real anchors. Keep them well inside the
    # rolled edge and match the surface on both faces.
    def pad(r,s,u,ds,du,mat):
        o=_box(r,port(s,u),(.01,.01,.001),mat,parent=jet(),cast=False)
        mesh=o.data
        mesh.clear_geometry()
        verts=[]
        faces=[]
        n,k=12,6
        for i in range(n+1):
            for j in range(k+1):
                a=s+ds*(i/n-.5)
                v=u+du*(j/k-.5)
                verts.append(port(a,v,.000095)-o.location)
                if i*j:
                    idx=i*(k+1)+j
                    faces.append((idx-k-2,idx-1,idx,idx-k-1))
        mesh.from_pydata(verts,[],faces)
        mesh.update()
        for f in mesh.polygons: f.use_smooth=True
        if s>7: flex(o)
    pad('RIB',5.635,.224,.030,.027,dull)
    for s in (3.456,6.82,8.53,10.26):
        pad('EDGE',s,.172,.027,.021,dull)
    pad('SKIN',3.93,6,.052,.11,neutral)
    for q in (-1,1):
        flex(_box('TIP',(NAV[0]+.14,12.25*q,NAV[2]+.019),(.097,.031,.011),silver,parent=jet()))
    # Contact witness on the probe, controlled with local keys like the real glint
    m=_material('Catch',(.67,.69,.73),.85,.20)
    m.cycles.emission_sampling='NONE'
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Emission Color'].default_value=(1.,.81,.54,1.)
    animate(p.inputs['Emission Strength'],'default_value',lambda t:lerp(((-150,4.),(-8,12.),(-1,9.),(-1/24,6.),(0,0.)),t),1)
    _box('NEEDLE',(.003,.018,-.895),(.11,.032,.036),m,parent=jet(),bevel=.014)
    for x,y,z,lead in ((56.17,.024,.64,11),(38.,.057,1.447,7),(8.02,.275,1.053,2)):
        accent=m.copy()
        pp=accent.node_tree.nodes.get('Principled BSDF')
        animate(pp.inputs['Emission Strength'],'default_value',
                lambda t,k=lead:lerp(((-8,2.1),(-1,1.8),(-1/24,1.2),(0,0)),t+k/24),1)
        _box('NEEDLE',(x,y,z),(.101,.024,.015),accent,parent=jet(),bevel=.006)

    mat=_weather('Sand',(.453,.305,.165),(.003,.005,.008),(.18,.124,.048),far=True)
    # one broad slab with curved top, here at the same scale as the real land
    obj=_box('LAND',(*LAND_CENTER,ASL-ALT-600),(*LAND_SIZE,1200),mat)
    sub=obj.modifiers.new('BLOCK_Curve','SUBSURF')
    sub.subdivision_type='SIMPLE'
    sub.levels=5
    sub.render_levels=5
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.modifier_apply(modifier=sub.name)
    for v in obj.data.vertices:
        x,y,z=v.co+obj.location
        v.co.z-=(x*x+y*y)/(2*R)
    obj.data.update()
    for p in obj.data.polygons: p.use_smooth=True
    mat=_weather('Banks',(.46,.49,.53),(.002,.003,.005),(.12,.117,.10),far=True)
    for x,y,h,a,b,ang in BANKS:
        _box('BANKS',geo(x,y,(h+3350)*.5),(a*2,b*2,h-3350),mat,ang,bevel=470)
    # Keep the dimensional boxes recognizable as a group even in the long
    # lens. Break the upper contours so edge lighting can be judged.
    noise=bpy.data.textures.new('BLOCK_Air',type='CLOUDS')
    noise.noise_scale=.8
    noise.noise_depth=2
    coords={}
    for r in ('TOWERS','DISTANT'):
        co=_make(bpy.data.collections['PROXY_'+r],'BLOCK_'+r+'_CloudSpace')
        co.parent=earth()
        co.scale=(1040,1040,1040)
        coords[r]=co
    for r,points in [('DISTANT',FAR),('TOWERS',NEAR)]:
        mat=_weather(r,(.49,.52,.555),(.004,.006,.009),(.405,.39,.31))
        for x,y,b,t,w,d in points:
            forms=((-.29,.08,.48,.58),(.06,-.14,.36,1.),(.55,.21,.28,.71),
                   (-.15,-.36,.42,.53),(-.255,-.10,.225,.845),(.32,.06,.21,.90))
            if r=='DISTANT' and x==FAR[0][0]:
                forms=((-.35,.20,.52,.62),(-.23,-.08,.30,1.),(.44,.05,.28,.39),
                       (-.21,-.37,.40,.54),(-.61,-.10,.255,.76),(.05,-.21,.24,.67))
            if r=='DISTANT' and x==FAR[1][0]:
                forms=((-.36,.08,.55,.36),(-.18,-.14,.33,1.),(.56,.21,.29,.82),
                       (-.21,-.4,.47,.59),(.19,.25,.26,.84),(.33,-.07,.32,.61))
            for i,j,sz,h in forms:
                hh=(t-b)*h
                ob=_box(r,geo(x+i*w,y+j*d,b+hh/2),(w*sz*2,d*sz*2,hh),mat,12,bevel=min(hh*.45,sz*d*.88))
                ob.modifiers[0].harden_normals=False
                for poly in ob.data.polygons: poly.use_smooth=True
                m=ob.modifiers.new('BLOCK_Round','SUBSURF')
                m.levels=m.render_levels=3
                m=ob.modifiers.new('BLOCK_Crest','DISPLACE')
                m.texture=noise
                m.strength=670.
                m.texture_coords='OBJECT'
                m.texture_coords_object=coords[r]
    mat=_weather('Dust',(.21,.13,.08),(.001,.0015,.002),(.126,.074,.027),.09)
    for x,y,h,a,b in DUST:
        _box('LIFE',geo(x,y,h),(a*2,b*2,310),mat,21,cast=False)
    mat=_weather('Sill',(.13,.13,.145),(.003,.003,.005),(.02,.013,.009),.37)
    for x,y,a in SHELVES:
        _box('RIM',geo(x,y,4470),(a*2,2700,730),mat,-7,bevel=330,cast=False)

def build_base():
    _tracks.clear()
    _callbacks.clear()
    sc=bpy.context.scene
    _settings(sc)
    _atmosphere()
    _aircraft()
    _cameras()
    _proxies()
    sc.camera=bpy.data.objects['CAM_S1']
    bpy.context.view_layer.objects.active=None
    sc.frame_set(1)

def setup_shot(shot_id):
    sc=bpy.context.scene
    sc.frame_start=1
    sc.frame_end=FRAMES[shot_id]
    sc.camera=bpy.data.objects['CAM_'+shot_id]
    sc['E_shot']=shot_id
    sc['E_start']=START[shot_id]
    sc['E_t0']=T0[shot_id]
    _bake(shot_id)
    sc.frame_set(1)
