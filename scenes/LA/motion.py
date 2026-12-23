"""39A, scene A. Passes of wind through the shot.
Native animation only. No edits to the camera, rig, ignition, or package actions.
"""
import math
from math import sin, cos, radians, exp, tau
import random

import bpy
from mathutils import Vector
import base


def _material(name, rgb, rough=.67, metal=0.):
    m = bpy.data.materials.new('MOTION_' + name)
    m.diffuse_color = (*rgb, 1.)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*rgb, 1.)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    return m


def _mesh(name, vertices, faces, palette, indices, smooth=True):
    data = bpy.data.meshes.new('MOTION_' + name)
    data.from_pydata(vertices, [], faces)
    for m in palette:
        data.materials.append(m)
    for f, mat in zip(data.polygons, indices):
        f.material_index = mat
        f.use_smooth = smooth
    data.update()
    obj = bpy.data.objects.new(data.name, data)
    base.collection('MOTION').objects.link(obj)
    return obj


def _linear(thing):
    if thing.animation_data and thing.animation_data.action:
        for fc in thing.animation_data.action.fcurves:
            for p in fc.keyframe_points:
                p.interpolation = 'LINEAR'
            fc.update()


# Brown pelicans in low, travelling flight, seen from astern. Arm, hand,
# outer primaries (absolute elevations), wrist sweep, body recoil.
_GLIDE = (8., -10., 7., 0., 0.)
_BEAT = (
    (19.,  -7., -14., .053, -.034),
    (37.,   6., -14., .083, -.067),
    (48.,  27.,  11., .071, -.081),
    (41.,  47.,  44., .027, -.062),
    (26.,  41.,  51., .009, -.033),
    ( 7.,  21.,  41., .000,  .018),
    (-12., -4.,  13., .002,  .057),
    (-25.,-25., -15., .004,  .084),
    (-19.,-36., -42., .029,  .066),
    ( -4.,-32., -46., .074,  .024),
    (  9.,-20., -34., .087, -.007),
)

def _fowl(form):
    up, outer, fingers, rake, _ = form
    v, f, ids = [], [], []
    def skin(sections, hue, axis=0, side=1, steps=12):
        # Revolution about the local centreline, X for body and Y for span
        prev = None
        for sec,(x,y,z,r,h) in enumerate(sections):
            row = []
            for i in range(steps):
                a = tau*i/steps
                row.append(len(v))
                u,w = cos(a)*r,sin(a)*h
                v.append((x,y+u,z+w) if axis==0 else (x+u,side*y,z+w))
            if prev:
                for i in range(steps):
                    face = (prev[i-1],prev[i],row[i],row[i-1])
                    f.append(face[::-1] if axis and side==1 else face)
                    ids.append(hue(sec,i))
            prev = row
    # Stern, broad breast and the neck folded down onto the shoulders.
    skin([(-.51,0,.035,.002,.002),(-.48,0,.032,.103,.018),
          (-.33,0,.009,.089,.04),(-.16,0,-.022,.12,.092),
          (.024,0,-.024,.127,.132),(.166,0,-.042,.115,.121),
          (.252,0,-.024,.079,.083),(.281,0,.007,.04,.04),
          (.29,0,.016,0.,0.)],lambda j,i: 1 if i<6 and j>2 else 0)
    skin([(-.065,0,.054,0.,0.),(.036,0,.094,.079,.058),
          (.138,0,.128,.068,.065),(.245,0,.14,.066,.074),
          (.315,0,.125,.055,.046),(.337,0,.116,0.,0.)],
         lambda j,i: 2 if j>2 or (j>1 and i<5) else 1)
    # Taper and shallow hook of bill.
    skin([(.26,0,.107,.048,.042),(.33,0,.099,.049,.039),
          (.51,0,.083,.035,.027),(.615,0,.079,.016,.014),
          (.632,0,.064,0.,0.)],lambda j,i: 3)
    for side in (-1,1):
        def point(s,x,h):
            y,z = .065, .004+h
            for start,length,slope in ((.065,.46,up),(.525,.298,outer),(.823,1.,fingers)):
                r = max(0.,min(s-start,length))
                a = radians(slope)
                y += r*cos(a)
                z += r*sin(a)
            x -= rake*min(1.,max(0.,(s-.18)/.61))
            return x,y,z
        wing = []
        for s,x,r,d,h in ((.065,0.,.144,.048,.007),(.187,-.027,.171,.046,.033),
                          (.29,-.041,.176,.038,.029),(.407,-.022,.168,.031,.009),
                          (.525,.016,.155,.022,.0),(.617,.022,.147,.021,.007),
                          (.73,.014,.131,.016,.005),(.82,.002,.109,.011,.002),
                          (.92,-.034,.058,.008,.0),(.96,-.051,.0,.0,.0)):
            wing.append((*point(s,x,h),r,d))
        skin(wing, lambda j,i: 1 if j<7 and i<4 else 0,1,side)
        # Slotted fan. Its outer fingers lag the hand through both reversals.
        for k,end in enumerate((1.032,1.072,1.061,1.032,.979,.927)):
            finger = []
            for t,w in ((0.,.037),(.5,.029),(.88,.018),(1.,.001)):
                s = .737+t*(end-.737)
                x = .081-.036*k - (.027+.0198*k)*t*t
                finger.append((*point(s,x,t*t*(.024-.004*k)),w,.005-.004*t))
            skin(finger,lambda j,i: 0,1,side,6)
    return v,f,ids


def _interp(anchors,u):
    for (x,y),(a,b) in zip(anchors,anchors[1:]):
        if u <= a:
            w = min(1.,max(0.,(u-x)/(a-x)))
            return y+(b-y)*w*w*(3.-2.*w)
    return anchors[-1][1]


def _wing_cycle(t,groups):
    # t is local frame. Ease over three frames into or out of the glide.
    for start, lengths in groups:
        if start-3. <= t < start:
            return [(0,(t-start+3)/3)]
        for d in lengths:
            if start <= t < start+d:
                q = len(_BEAT)*(t-start)/d
                i = int(q)
                following = (i+1)%len(_BEAT)
                return [(i,1.-(q-i)),(following,q-i)]
            start += d
        if start <= t <= start+3:
            return [(0,1.-(t-start)/3)]
    return []


def _flight():
    if base.shot_id()!='S1' or not bpy.data.objects.get(base.COAST):
        return 0
    palette = [_material('Soot primaries',(.034,.029,.025)),
               _material('Mantle',(.118,.114,.102)),
               _material('Straw crown',(.52,.477,.343)),
               _material('Bill',(.209,.167,.133))]
    v,f,ids = _fowl(_GLIDE)
    poses = [_fowl(state)[0] for state in _BEAT]
    # Flight over the tidal flats, in real metres. Each bird picks up lift
    # in turn. Offset starts and banks, with several long unpowered glides.
    line = (
        ((580.6,-524.5,10.42),1.,142.8,11.7,
         ((-15,(11.,11.9,11.2)),(54,(11.5,11.3)),(134,(12.,11.2,11.,12.))),
         ((-10,-7),(21,-3),(49,6),(72,3),(99,-8),(145,6),(218,-6))),
        ((578.7,-531.2,8.31),.98,145.,11.45,
         ((-23,(10.9,11.4)),(19,(10.7,11.6,11.1)),(79,(11.9,12.3,11.7)),(166,(12.,11.,11.4))),
         ((-10,-2),(25,-9),(54,9),(80,5),(116,-4),(157,3),(218,-7))),
        ((582.2,-537.5,9.99),1.025,147.8,11.55,
         ((-31,(11.7,12.6,11.9,11.1)),(36,(12.1,12.1,11.6)),(89,(11.8,11.9)),(151,(12.6,12.4))),
         ((-10,4),(31,-6),(66,2),(99,5),(119,-4),(165,-4),(218,7))),
    )
    for index,(xyz,scale,heading,speed,groups,banks) in enumerate(line):
        o = _mesh('Coastal flight %d'%(index+1),v,f,palette,ids)
        o.scale = (scale,)*3
        o.shape_key_add(name='Extended')
        keys = []
        for i,pose in enumerate(poses):
            k = o.shape_key_add(name='Stroke %d'%i,from_mix=False)
            k.data.foreach_set('co',[a for pt in pose for a in pt])
            keys.append(k)
        sk = o.data.shape_keys
        sk.name = o.name+' wing'
        origin = Vector(xyz)
        origin.z += base.SEA
        az = radians(heading)
        last = set()
        w = Vector(base.WIND)*.78
        lift = .28 if index!=1 else -.06
        dt = 1./base.FPS
        # Bend the course according to bank. Small loss of height between
        # the strings of strokes. Preserve shutter handles at either end.
        for frame in range(-3,220):
            roll = radians(_interp(banks,frame))
            state = dict(_wing_cycle(frame,groups))
            for idx in set(state)|last:
                k = keys[idx]
                if idx not in last:
                    k.value = 0.
                    k.keyframe_insert('value',frame=frame-1)
                k.value = state.get(idx,0.)
                k.keyframe_insert('value',frame=frame)
            last = set(state)
            bob = sum(_BEAT[i][-1]*amp for i,amp in state.items())
            o.rotation_euler = (roll, -.028-.035*lift+.26*bob, az)
            o.location = origin + Vector((0.,0.,bob))
            o.keyframe_insert('location',frame=frame)
            o.keyframe_insert('rotation_euler',frame=frame)
            lift += dt*((1.08 if state else -.89)-1.24*lift)
            az -= dt*9.81*math.tan(roll)/speed
            origin += dt*(Vector((speed*cos(az),speed*sin(az),lift))+w)
        _linear(o)
        _linear(sk)
    return len(line)


def _shade():
    """Project the optical depth of a broken patch of low cloud onto the
    ground. It's far up-sun and above both fields of view. Only its shadow
    matters. No volume sampling, animation of lights or material edits.
    Time is the pad clock, so the leading scallop is 225 m farther north
    when the opening between service plate and stage reveals the grass.
    """
    import numpy as np
    if not bpy.data.objects.get(base.SUN) or not bpy.data.objects.get(base.COAST):
        return 0
    az,el = (radians(k) for k in base.SUN_ANGLES)
    height = base.SEA + 730.
    reach = (height-base.GRADE)/math.tan(el)
    # Local coords in the footprint at A1. Cell is much smaller than the
    # penumbra of the .525 degree solar disc at this height.
    x,y = np.meshgrid(np.arange(-116.,432.,2.),np.arange(-424.,-86.,2.))
    rng = np.random.default_rng(390711)
    def turbulence():
        # Random Fourier modes in octave bands, in metres.
        r = np.zeros_like(x)
        for band in (96.,47.,24.,13.,6.,3.8):
            for j in range(7):
                a = rng.uniform(0,tau)
                freq = tau/(band*rng.uniform(.78,1.25))
                r += (band/96.)**.61*np.cos(freq*(x*cos(a)+y*sin(a))+rng.uniform(0,tau))
        return r
    xx = x+3.3*turbulence()
    yy = y+2.0*turbulence()
    # Several small decaying heads on the western flank, denser and
    # more continuous above the coastal track.
    od = np.zeros_like(x)
    for cx,cy,rx,ry,slope,d in (
            (-23,-297,55,20,-.14,.70),(45,-308,39,23,.29,1.25),
            (83,-291,23,12,.106,.91),(99,-369,37,11,.17,.48),
            (195,-313,69,26,.08,1.6),(264,-306,73,34,-.26,1.58),
            (221,-248,56,17,-.21,1.52),(189,-264,34,20,.05,.94),
            (215,-355,42,17,.33,.80),(331,-279,39,16,-.12,1.3),
            (385,-294,29,12,.23,.74)):
        r = ((xx-cx)/rx)**2+((yy-cy-(xx-cx)*slope)/ry)**2
        od += d*np.maximum(0.,1.3-r*.77)
    # Break up the shade. Keep the margins fully clear, in particular
    # around both the vehicle and the launch structures.
    od = np.maximum(0.,od*(1.+.115*turbulence())-.072)
    od *= np.clip((-y-208.-np.clip((175.-x)*.89,0.,62.))/20.,0.,1.)
    # A small detached edge crosses the south ramp. By S2 it has passed
    # to the north of the launcher. Keep the rocket in sunlight.
    edge = ((xx-19.)/61.)**2+((yy+167.+(xx-19.)*.26)/24.)**2
    od += (1.7*np.maximum(0.,1.24-edge)*np.clip((y+207.)/16.,0.,1.)
           * np.clip((-y-110.)/16.,0.,1.))
    od *= np.clip((x+116.)/22.,0.,1.)*np.clip((430.-x)/20.,0.,1.)
    transmit = .125+.875*np.exp(-od)
    # Compact the shadow mesh to occupied cells.
    cols = transmit.shape[1]
    mask = (transmit < .999)
    j,i = np.nonzero(mask[:-1,:-1]|mask[:-1,1:]|mask[1:,1:]|mask[1:,:-1])
    faces = j[:,None]*cols+i[:,None]+np.array((0,1,cols+1,cols))[None,:]
    ids,inv = np.unique(faces,return_inverse=True)
    points = np.column_stack((x.ravel()[ids],y.ravel()[ids],np.zeros(len(ids))))
    m = bpy.data.materials.new('MOTION_Passing shade')
    m.use_nodes = True
    tree = m.node_tree
    tree.nodes.clear()
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    tr = tree.nodes.new('ShaderNodeBsdfTransparent')
    depth = tree.nodes.new('ShaderNodeAttribute')
    depth.attribute_name = 'transmittance'
    depth.location = (-520,0)
    tr.location = (-250,0)
    tree.links.new(depth.outputs['Fac'],tr.inputs['Color'])
    tree.links.new(tr.outputs[0],out.inputs[0])
    o = _mesh('Low cloud attenuation',points.tolist(),inv.reshape((-1,4)).tolist(),[m],[],False)
    att = o.data.attributes.new('transmittance','FLOAT','POINT')
    att.data.foreach_set('value',transmit.ravel()[ids].astype('f'))
    o.visible_camera = o.visible_diffuse = o.visible_glossy = False
    o.visible_transmission = o.visible_volume_scatter = False
    o.display_type = 'WIRE'
    origin = Vector((reach*sin(az),reach*cos(az),height))
    for frame in (-6,222):
        o.location = origin+Vector(base.WIND)*(base.time_at(frame)-base.T0['S1'])
        o.keyframe_insert('location',frame=frame)
    _linear(o)
    return 1


def _bond_motion():
    """Respond to a variable crosswind. The angular swing and the twist
    have different inertia. Let both settle in the air before frame one."""
    rnd = random.Random(1867)
    wind = [(x,rnd.uniform(.16,1.4)) for x in range(-108,249,13)]
    wind.extend([(4,1.29),(20,.48),(51,1.12),(73,.18),(94,1.4)])
    wind.sort()
    a = b = da = db = flutter = 0.
    dt = 1./(base.FPS*5.)
    for frame in range(-89,220):
        for sub in range(5):
            pressure = _interp(wind,frame+sub*.2)
            flutter = flutter*.82+rnd.uniform(-.13,.13)
            target = -.177*(pressure+.51*flutter)
            da += ((target-a)*16.9-2.08*da)*dt
            a += da*dt
            db += ((.47*(pressure-.79+flutter)-b)*77.-3.26*db+da*9.)*dt
            b += db*dt
        if frame>=-3:
            yield frame, a, b


def _bond():
    """Flexible grounding braid across the parked kingpin on No.3."""
    import sim
    import shared
    from mathutils import Matrix
    hinge = bpy.data.objects.get('TOWER_No 3 saddle cheeks')
    rail = bpy.data.objects.get('TOWER_No 3 bearing retainer')
    if any(not ob or ob.type != 'MESH' or ob.hide_render for ob in (rail,hinge)):
        return 0
    # Two flat landings on the bottom of the saddle and wear strip.
    # Use the steel as built. Avoid a floating eye if the shop changes.
    def foot(ob,local,rad):
        p = Vector(local)
        verts = ob.data.vertices
        if not any((v.co-p).length<rad for v in verts):
            return None
        return ob.matrix_world @ p
    bpy.context.view_layer.update()
    # Beside the fixed switch box, on the first 96 mm of the saddle.
    seat = Vector(base.HINGES[2])+Vector((-.35,.496,-1.356))
    a = foot(hinge,seat,.11)
    b = foot(rail,(.928,-1.823,-1.2495),.175)
    if a is None or b is None or not 1.65<(b-a).length<2.6:
        return 0
    up = Vector((0.,0.,1.))
    x = (b-a).normalized()
    y = up.cross(x).normalized()
    z = x.cross(y).normalized()
    mat = Matrix((x,y,z)).transposed()
    origin = a-.079*up
    length = (b-a).length
    wire = _material('Weathered braid',(.12,.091,.062),.43,.74)
    tin = _material('Tinned edge',(.27,.257,.228),.35,.81)
    rubber = _material('Vulcanised sleeves',(.019,.018,.017),.54)
    dark = _material('Cold pressed lugs',(.071,.068,.061),.34,.55)
    kit = shared._Kit('MOTION_Bond')
    kit.collection = base.collection('MOTION')
    # The clevis pins share the pivot axis of the complete catenary.
    for p in (a,b):
        h = p-up*.079
        kit.cyl('Landing',p-up*.009,.046,.021,dark,None,n=16,bevel=.002)
        for sign in (-1,1):
            kit.box('Cheek',h+up*.021+x*(sign*.033),(.012,.067,.088),
                    dark,None,rot=mat.to_quaternion(),bevel=.004)
        kit.rod('Pivot',h-.054*x,h+.054*x,.015,tin,None,n=10)
        kit.rod('Socket',h-.028*x,h+.028*x,.032,dark,None,n=16)
        kit.rod('Nut',h-.056*x,h-.038*x,.021,tin,None,n=6)
    # Sweep a narrow, flat cross section in the resting plane. Arc
    # distance drives the wrappings at each end of the flexible strap.
    d = (b-a).xy.length
    local = mat.transposed()
    along = x.xy.to_3d().normalized()
    line = [local @ (along*u + up*w) for u,w in sim._catenary(d,b.z-a.z,length*1.31,172)]
    # Bends left from packing and a stiffer section at the old splice.
    # Out-of-plane set is most pronounced near the crimped end.
    for i,point in enumerate(line):
        u=i/(len(line)-1)
        point.y += ( .051*exp(-((u-.159)/.078)**2)
                    -.046*exp(-((u-.701)/.187)**2))
        point.z += (.019*exp(-((u-.342)/.094)**2)
                   -.014*exp(-((u-.821)/.042)**2))
    line[0] = Vector((0.,0.,0.))
    line[-1] = Vector((length,0.,0.))
    arc = [0.]
    for p,q in zip(line,line[1:]):
        arc.append(arc[-1]+(p-q).length)
    shape = ((-.86,-1.),(.86,-1.),(1.,-.6),(1.,.6),(.86,1.),(-.86,1.),(-1.,.6),(-1.,-.6))
    faces,slots = [],[]
    def tape(twist,topology=False):
        points=[]
        for i,p in enumerate(line):
            u = arc[i]/arc[-1]
            s = min(arc[i],arc[-1]-arc[i])
            tangent = (line[min(i+1,len(line)-1)]-line[max(i-1,0)]).normalized()
            # A slight rolled set from the crimp. The broad facet flashes
            # as the free centre twists and relaxes. Both eyes stay pinned.
            theta = .16+.91*u+.34*sin(tau*u-.5)+twist*4*u*(1-u)
            theta += .38*exp(-((u-.30)/.082)**2) - .31*exp(-((u-.69)/.108)**2)
            normal = tangent.cross(Vector((0.,1.,0.))).normalized()
            lateral = normal.cross(tangent)
            wide = lateral*sin(theta)+normal*cos(theta)
            thick = tangent.cross(wide)
            repair = .684 < u < .75
            ferrule = .685 < u < .694 or .735 < u < .746
            r,h = (.026,.012) if repair else (.023,.006) if s>.21 else (.025,.009) if s>.09 else (.026,.014)
            idx = len(points)
            for j,(g,k) in enumerate(shape):
                points.append(p+g*r*wide+k*h*thick)
                if topology and i:
                    l = (j+1)%8
                    faces.append((idx-8+j,idx-8+l,idx+l,idx+j))
                    slot = ((1 if j in (1,5) else 0) if s>.21 else
                            2 if s>.09 else 1 if s>.045 else 3)
                    slots.append((1 if ferrule else 2) if repair else slot)
        return points
    strap = _mesh('Loose bond',tape(0.,True),faces,[wire,tin,rubber,dark],slots,False)
    strap.location = origin
    strap.rotation_mode = 'QUATERNION'
    strap.rotation_quaternion = mat.to_quaternion()
    strap.shape_key_add(name='Still')
    twists = (-.9,-.6,-.3,0.,.3,.6,.9)
    states = {}
    for t in twists:
        if t==0.:
            continue
        k = strap.shape_key_add(name='Twist %+.1f'%t,from_mix=False)
        k.data.foreach_set('co',[v for pt in tape(t) for v in pt])
        states[t] = k
    keys = strap.data.shape_keys
    keys.name = 'MOTION_Braid'
    for f,angle,twist in _bond_motion():
        strap.delta_rotation_quaternion = (cos(angle*.5),*(x*sin(angle*.5)))
        strap.keyframe_insert('delta_rotation_quaternion',frame=f)
        twist = min(.9,max(-.9,twist))
        for pos,k in states.items():
            k.value = max(0.,1.-abs(twist-pos)/.3)
            k.keyframe_insert('value',frame=f)
    _linear(keys)
    _linear(strap)
    return 1


def apply():
    """Make the set that is in the scene move."""
    for kind,fn in (('estuary flight',_flight),
                    ('passing shade',_shade),
                    ('braid under 3',_bond)):
        try:
            count = fn()
            print('MOTION %s: %d objects'%(kind,count))
        except Exception as exc:
            print('MOTION %s: skipped (%s)'%(kind,exc))
