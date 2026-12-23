"""Secondary motion for The height of the tower.

All velocities are in pad coordinates and range seconds. The fixed hardware,
sun, camera mounts, jets, arms and flight rig keep their original animation.
"""
import math
import random

import bpy
import numpy as np
from mathutils import Vector

import base as b


def _moving(data):
    return data is not None and getattr(data, 'animation_data', None) is not None


def _linear(data):
    if _moving(data) and data.animation_data.action:
        for fc in data.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'


def _veil():
    """Wind advects the veil. Project the wind at the ray's height above
    the horizon, so the horizon and the vertical colour gradient stay put.
    Use the angular speed of the low cloud layer over the Cape.
    """
    sky = bpy.context.scene.world
    if not sky or not sky.name.startswith('Day.Cirrostratus') or _moving(sky):
        return 0
    nt = sky.node_tree
    if not nt or _moving(nt):
        return 0
    image = next((n for n in nt.nodes if n.type == 'TEX_ENVIRONMENT'
                  and n.image and n.image.name.startswith('Day.High veil')), None)
    if not image or not image.inputs[0].is_linked:
        return 0
    rot = image.inputs[0].links[0].from_node
    if rot.type != 'MAPPING' or not rot.inputs[0].is_linked:
        return 0
    ray = rot.inputs[0].links[0].from_socket
    # Use the morning map as supplied at +1.70. The displacement is a slope,
    # not a rotation of the environment or the solar disc.
    per_sec = Vector(b.WIND) / 730.
    height = next((n for n in nt.nodes if n.type == 'SEPXYZ'
                   and n.inputs[0].is_linked and n.inputs[0].links[0].from_socket == ray), None)
    if not height:
        return 0
    link = nt.links.new
    drift = nt.nodes.new('ShaderNodeVectorMath')
    drift.name = 'MOTION_Northward drift'
    drift.operation = 'SCALE'
    drift.location = (-1090, 510)
    link(height.outputs['Z'], drift.inputs['Scale'])
    v = drift.inputs[0]
    for f in (-1, 218):
        v.default_value = per_sec * (b.time_at(f)-1.7)
        v.keyframe_insert('default_value', frame=f)
    _linear(nt)
    offset = nt.nodes.new('ShaderNodeVectorMath')
    offset.name = 'MOTION_Cloud parallax'
    offset.operation = 'SUBTRACT'
    offset.location = (-885, 525)
    link(ray, offset.inputs[0])
    link(drift.outputs[0], offset.inputs[1])
    link(offset.outputs[0], rot.inputs[0])
    return 1


def _wire():
    """West escape line. Integrate a tensioned string in two transverse
    directions, then store the displacements as absolute curve shapes.
    Both terminals are fixed. The gust hits the tower end first.
    """
    if b.SID not in ('S2', 'S4', 'S5'):
        return 0
    obj = bpy.data.objects.get('Pad.L.Slide wire')
    if (not obj or obj.type != 'CURVE' or obj.data.users != 1
            or _moving(obj) or _moving(obj.data) or obj.data.shape_keys
            or obj.constraints or obj.modifiers or len(obj.data.splines) != 1):
        return 0
    spline = obj.data.splines[0]
    if spline.type != 'POLY' or len(spline.points) < 20:
        return 0
    rest = np.array([p.co[:3] for p in spline.points])
    x = rest[0,0] - rest[:,0]
    if not 640 < x[-1] < 690:
        return 0
    # Small-deflection cable speed from span, measured midspan sag and g.
    wave_speed = math.sqrt(9.81*x[-1]**2 / (8*7.2))
    dx = x[-1]/(len(x)-1)
    dt = min(.0125, .74*dx/wave_speed)
    rate = (wave_speed/dx)**2
    t = -3.
    u = np.zeros((len(x), 2))
    v = u.copy()
    rng = np.random.default_rng(390951)
    wind = rng.normal(size=(500, 2))
    # A train of impulses in the wake, attenuated out across the marsh.
    strength = np.exp(-x[:,None]/143.)
    step = x / 343.
    def sample(t, freq):
        moment = np.clip((t-step+6)*freq, 0., len(wind)-1.001)
        j = moment.astype(int)
        amt = (moment-j)[:,None]
        return wind[j]*(1.-amt) + wind[j+1]*amt
    def state(at):
        nonlocal t
        while t < at - dt/2:
            gust = sample(t, 1.65) + .47*sample(t, 8.6)
            drive = (.20 + .71*strength) * gust
            drive[:,0] += .215 + .53*strength[:,0]
            a = rate*(u[:-2] - 2.*u[1:-1] + u[2:])
            v[1:-1] += dt * (a + drive[1:-1] - .48*v[1:-1])
            u[:] += dt * v
            t += dt
        return u.copy()
    first, last = -1, 219
    times = range(first,last+1,2)
    bends = [state(b.time_at(frame)) for frame in times]
    # A POLY curve has one control point per shape vertex, no handles.
    for i, bend in enumerate(bends):
        key = obj.shape_key_add(name='MOTION_Span %03d'%i, from_mix=False)
        if i == 0:
            keys = obj.data.shape_keys
            keys.name = 'MOTION_West escape line'
            keys.use_relative = False
        key.interpolation = 'KEY_LINEAR'
        for point, p, d in zip(key.data, rest, bend):
            point.co = (p[0], p[1]+d[0], p[2]+d[1])
    for i, f in ((0,first),(-1,last)):
        keys.eval_time = keys.key_blocks[i].frame
        keys.keyframe_insert('eval_time', frame=f)
    _linear(keys)
    return 1


def _water(long_view):
    m = bpy.data.materials.new('MOTION_Dispersed water' if long_view else 'MOTION_Broken drops')
    m.use_nodes = True
    nt = m.node_tree
    new, link = nt.nodes.new, nt.links.new
    bs = nt.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (.88, .944, .96, 1.)
    bs.inputs['IOR'].default_value = 1.333
    bs.inputs['Roughness'].default_value = .22 if long_view else .076
    bs.inputs['Transmission Weight'].default_value = .06 if long_view else .81
    # Light on a filament of small, aerated droplets. Reduce the fill factor
    # across the edges of unresolved groups, which break up in the wind.
    scatter = new('ShaderNodeBsdfTranslucent')
    scatter.inputs[0].default_value = (.89,.935,.958,1.)
    scatter.location = (-80, -500)
    sheen = new('ShaderNodeMixShader')
    sheen.location = (290,235)
    link(bs.outputs[0], sheen.inputs[1])
    link(scatter.outputs[0], sheen.inputs[2])
    sheen.inputs[0].default_value = .27 if long_view else .17
    edge = new('ShaderNodeLayerWeight')
    edge.inputs['Blend'].default_value = .54
    edge.location = (15,-773)
    fill = new('ShaderNodeMapRange')
    fill.location = (268,-312)
    link(edge.outputs['Facing'], fill.inputs[0])
    fill.inputs[3].default_value = .41 if long_view else .88
    fill.inputs[4].default_value = .032 if long_view else .56
    transparent = new('ShaderNodeBsdfTransparent')
    transparent.location = (300,15)
    mix = new('ShaderNodeMixShader')
    mix.location = (524,158)
    link(fill.outputs[0], mix.inputs[0])
    link(transparent.outputs[0],mix.inputs[1])
    link(sheen.outputs[0],mix.inputs[2])
    out = nt.nodes.get('Material Output')
    out.location = (745,158)
    link(mix.outputs[0],out.inputs[0])
    return m


def _fittings():
    """Free handles, keepers and hanging loops on otherwise fixed steel.
    Rotate around the line through the pins, using the two perpendicular
    components as relative shapes. The fixed points never creep, including
    between shutter samples. Ignore replaced or already animated runs.
    """
    import tremble
    # Prefix, expected radius, oscillation band, outward bias and angular
    # range in radians. A bail has a hard stop on the face of its door.
    if b.SID == 'S1':
        kinds = (
            ('DECK_ML.Bail',          .0125, 2.2, -.29,.43),
            ('DECK_ML.Latch ring',    .0055, 3.8, -.31,.45),
            ('DECK_ML.Spring catch',  .0050, 3.2,  .26,.54),
            ('DECK_ML.Wire retainer', .0060, 2.5, -.06,.19),
            ('DECK_ML.Pilot air',     .0255, 6.7,  .00,.19))
    elif b.SID in ('S2','S4','S5'):
        kinds = (
            ('STEEL_Fixed.Strain relief',.036, 1.26, .19,.35),
            ('STEEL_Fixed.Reel leader',  .049, 1.06,-.23,.31))
    else:
        return 0
    count = 0
    for name,radius,hz,neutral,arc in kinds:
        for ob in sorted((o for o in bpy.context.scene.objects if o.name.startswith(name)),
                         key=lambda x:x.name):
            if (ob.type != 'CURVE' or ob.data.users != 1 or ob.constraints or ob.modifiers
                    or ob.data.shape_keys or _moving(ob.data) or len(ob.data.splines) != 1
                    or abs(ob.data.bevel_depth - radius) > .0001):
                continue
            parent = ob
            while parent and not _moving(parent):
                parent = parent.parent
            if parent:
                continue
            path = ob.data.splines[0]
            if path.type != 'POLY' or len(path.points)<5:
                continue
            pts = np.array([p.co[:3] for p in path.points])
            weight = np.ones((len(pts),1))
            if path.use_cyclic_u:
                if not name.endswith(('ring','catch')):
                    continue
                # Suspended from the lug at the very top of a closed ring.
                pivot = pts.mean(0)
                pivot[2] = pts[:,2].max()
                axis = np.array((1.,0.,0.))
            else:
                pivot = pts[0]
                axis = pts[-1]-pivot
                if np.linalg.norm(axis)<.08:
                    continue
                axis /= np.linalg.norm(axis)
                if name.endswith('Pilot air'):
                    # Leave the straight sections inside the swaged ends.
                    t = ((pts-pivot)@axis)/np.linalg.norm(pts[-1]-pivot)
                    d = np.clip((np.minimum(t,1.-t)-.075)/.26,0.,1.)
                    weight = (d*d*(3.-2.*d))[:,None]
            perp = pts-pivot-np.outer((pts-pivot)@axis,axis)
            tangent = np.cross(axis,perp)
            if np.linalg.norm(perp,axis=1).max() > .85:
                continue
            seed = 3691 + sum((i+13)*ord(c) for i,c in enumerate(ob.name))
            # Drive a damped angular spring with fluctuations in air load.
            # Start a second before launch. The same disturbance meets the
            # same line at the same range time in every lens.
            load = tremble.series(frames=21*24, fps=24, seed=seed, substeps=4,
                                  slow=.65, slow_hz=hz*.57, fast=.8,
                                  fast_hz=(.86*hz,1.91*hz), gusts=.81,
                                  bumps=.94, bump_every=.72)
            omega = math.tau*hz
            angle = rate = 0.
            history = []
            for k,force in enumerate(load):
                t = k/96.-1.
                if b.SID == 'S1':
                    envelope = .56+.44*b.s._ease((t-1.94)/.78)
                else:
                    envelope = .37+.63*math.exp(-((b.s.rise(min(14.,t))-pivot[2])/29.)**2)
                rate += (omega**2*(force-angle)-.79*omega*rate)/96.
                angle += rate/96.
                history.append((neutral+arc*math.tanh(.89*angle))*envelope)
            ob.shape_key_add(name='Seated',from_mix=False)
            sweep = ob.shape_key_add(name='Across the hinge',from_mix=False)
            lift = ob.shape_key_add(name='Rise off the stop',from_mix=False)
            sweep.slider_min = -1.
            for key,vec in ((sweep, tangent),(lift, -perp)):
                for v,p in zip(key.data,pts+weight*vec):
                    v.co = p
            keys = ob.data.shape_keys
            keys.name = 'MOTION_'+ob.name
            for i in range(-2,437):
                f = i*.5
                a = (b.time_at(f)+1.)*96
                j = int(a)
                u = history[j]+(history[j+1]-history[j])*(a-j)
                sweep.value,lift.value = math.sin(u),1.-math.cos(u)
                sweep.keyframe_insert('value',frame=f)
                lift.keyframe_insert('value',frame=f)
            _linear(keys)
            count += 1
    return count


class _Drops:
    """One point per flight, one instancer for the whole set. Each packet
    carries its release velocity, airflow and relaxation time. Sample at
    shutter time, including when rendering frames out of sequence.
    """
    def __init__(self):
        self.rows = []
        self.lo, self.hi = b.time_at(-2), b.time_at(218)

    def emit(self, p, v, t, life, tau, wind, r, half, thin, grow=.06):
        if t+life < self.lo or t > self.hi or life <= 0.:
            return
        end = (wind[0], wind[1], wind[2]-9.81*tau)
        delta = (v[0]-end[0], v[1]-end[1], v[2]-end[2])
        self.rows.append((*p, t, life, tau, *end, *delta, r, thin*r, half, 1./grow, 4.4/life))

    def build(self, far):
        if not self.rows:
            return 0
        data = np.asarray(self.rows, dtype=np.float32)
        mesh = bpy.data.meshes.new('MOTION_Splash launches')
        n = len(data)
        mesh.vertices.add(n)
        mesh.vertices.foreach_set('co', data[:,:3].copy().ravel())
        def attr(name,col,kind='FLOAT'):
            a = mesh.attributes.new(name,kind,'POINT')
            a.data.foreach_set('vector' if kind == 'FLOAT_VECTOR' else 'value',
                               np.ascontiguousarray(col).ravel())
        attr('id', np.arange(n,dtype=np.int32), 'INT')
        for j, name in [(3,'start_T'),(4,'lifetime'),(5,'inertia'),(15,'enter'),(16,'leave')]:
            attr(name, data[:,j])
        for j, name in [(6,'settling'),(9,'initial_slip'),(12,'axes')]:
            attr(name, data[:,j:j+3], 'FLOAT_VECTOR')
        mesh.update()
        ng = bpy.data.node_groups.new('MOTION_Broken water', 'GeometryNodeTree')
        ng.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
        ng.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
        new, link = ng.nodes.new, ng.links.new

        def field(tag, vector=False):
            item = new('GeometryNodeInputNamedAttribute')
            item.data_type = 'FLOAT_VECTOR' if vector else 'FLOAT'
            item.inputs['Name'].default_value = tag
            return item.outputs[0]

        def op(operation, *args, clamp=False, vector=False):
            node = new('ShaderNodeVectorMath' if vector else 'ShaderNodeMath')
            node.operation = operation
            if clamp:
                node.use_clamp = True
            for j,x in enumerate(args):
                pin = node.inputs['Scale' if j and operation == 'SCALE' else j]
                if isinstance(x,(int,float)):
                    pin.default_value = x
                else:
                    link(x,pin)
            return node.outputs[0]

        # x = x0 + t*v_terminal + tau*(1-exp(-t/tau))*(v0-v_terminal)
        clk = new('GeometryNodeInputSceneTime').outputs['Frame']
        age = op('SUBTRACT',op('MULTIPLY_ADD',clk,1./b.RATE,b.time_at(0)),field('start_T'))
        life = field('lifetime')
        a = op('MAXIMUM',age,0.)
        tau = field('inertia')
        slip = op('EXPONENT',op('DIVIDE',op('MULTIPLY',a,-1.),tau))
        u = field('settling',True)
        v = field('initial_slip',True)
        advect = op('SCALE',u,a,vector=True)
        dt = op('MULTIPLY',tau,op('SUBTRACT',1.,slip))
        offset = op('ADD',advect,op('SCALE',v,dt,vector=True),vector=True)
        velocity = op('ADD',u,op('SCALE',v,slip,vector=True),vector=True)
        track = new('FunctionNodeAlignRotationToVector')
        track.axis = 'Z'
        link(velocity,track.inputs['Vector'])
        grow = op('MULTIPLY',a,field('enter'),clamp=True)
        end = op('MULTIPLY',op('SUBTRACT',life,age),field('leave'),clamp=True)
        f = op('MULTIPLY',grow,end)
        scale = op('SCALE',field('axes',True),f,vector=True)
        pos = new('GeometryNodeSetPosition')
        link(new('NodeGroupInput').outputs[0],pos.inputs['Geometry'])
        link(offset,pos.inputs['Offset'])
        unit = new('GeometryNodeMeshIcoSphere')
        unit.inputs['Subdivisions'].default_value = 1 if far else 2
        smooth = new('GeometryNodeSetShadeSmooth')
        link(unit.outputs[0],smooth.inputs['Geometry'])
        mat = new('GeometryNodeSetMaterial')
        mat.inputs['Material'].default_value = _water(far)
        link(smooth.outputs[0],mat.inputs['Geometry'])
        inst = new('GeometryNodeInstanceOnPoints')
        link(mat.outputs[0],inst.inputs['Instance'])
        link(pos.outputs[0],inst.inputs['Points'])
        link(op('GREATER_THAN',f,.0001),inst.inputs['Selection'])
        link(track.outputs[0],inst.inputs['Rotation'])
        link(scale,inst.inputs['Scale'])
        link(inst.outputs[0],new('NodeGroupOutput').inputs[0])
        # Leave the field graph legible in the saved shot.
        ranks = {}
        def depth(x):
            if x not in ranks:
                ranks[x] = 1+max((depth(z.from_node) for y in x.inputs for z in y.links),default=-1)
            return ranks[x]
        rows = {}
        for node in ng.nodes:
            i = depth(node)
            node.location = ((i-6)*220, rows.get(i,0))
            rows[i] = node.location.y-332
        obj = bpy.data.objects.new('MOTION_Windblown water',mesh)
        b.collection('MOTION').objects.link(obj)
        obj.modifiers.new('MOTION_Water trajectories','NODES').node_group = ng
        if far:
            obj.visible_shadow = False
        obj.visible_diffuse = False
        obj.visible_volume_scatter = False
        obj['launches'] = n
        return 1


def _pulses(rng, start, end, rate):
    t = start
    while t < end:
        yield t
        t += rng.expovariate(rate)


def _tower_return(drops):
    """Runoff from the *fixed* landings below the fogging lines (L23/26).
    Small transient secondary falls well away from the arm headers, below
    and behind the white room. No water from the dry room or crane.
    """
    if b.SID not in ('S2','S4','S5') or not bpy.data.objects.get('Pad.L.Headframe.Lead oxide'):
        return
    # On the outer edge beam, where water gathers at the low points.
    # Landing index, station along the east face, start, bunches/s, relative
    # thickness. Long lens groups represent many unresolved small drops.
    for j,(level, y, t0, rate, mass) in enumerate((
        (8,  4.72, .43, 21., .95),
        (10, 4.95, .69, 23., 1.19),
        (11, 1.90, .92, 13., .84),
        (13, 5.24, 1.49, 34., 1.18),
        (13, 4.80, 1.76, 14., .63),
        (14,-1.64, 2.26, 14., .86),
        (15, 2.14, 3.49, 17., .97),
        (16, 5.31, 7.17, 41., 1.24),
        (16,-3.03, 8.73, 36., 1.23),
        (14,-4.56, 5.27, 25., 1.04),
    )):
        height = b.LEVELS[level]-.656
        if b.SID == 'S5' and height < 72.:
            continue
        rng = random.Random(391049 + j)
        U, G = rng.uniform, rng.gauss
        outboard = y > 3.
        # Gutter runs full at intervals. A pulse takes time to reach
        # successive landings. Vary quantity and ejection *together*.
        pressure = [U(.03,.98) for _ in range(62)]
        for birth in _pulses(rng,t0, drops.hi, rate*1.42):
            arg = birth * 1.76
            low = int(arg)
            swell = pressure[low] + (pressure[low+1]-pressure[low])*b.s._ease(arg-low)
            surge = math.exp(-((birth-3.84+.023*(height-82.))/.43)**2)
            wake = math.exp(-((birth-10.26+.018*(height-106.))/.55)**2)
            swell += .53*surge + .46*wake
            # Wash arrives at each level as the engine plane approaches.
            h = b.s.rise(min(birth,14.))
            gust = math.exp(-((height-h)/24.)**2)
            impulse = max(0., G(.66,.47)) + gust*U(.26,1.62)
            spray = rng.random() < .42
            count = rng.randint(7,18) if spray else rng.randint(3,10)
            origin = (6.321, b.TOWER_XY[1]+y+G(0,.15),height)
            vx = .68+U(.04,1.05)*impulse
            vy = G(.52,.72) + impulse*1.05 + swell*.64
            if not outboard:
                vy = G(-.23,.41) + impulse*.53
            else:
                vy += 2.52*surge + 2.4*wake
            vz = U(-4.2,-1.65) if not spray else U(-4.7,-.25)
            duration = U(1.29,2.28)
            tau = U(.38,.85) if spray else U(.82,1.65)
            wind = (b.WIND[0]+.45, b.WIND[1]+gust*U(1.,5.5),-gust*1.6)
            radius = U(.016,.041)*mass*(.79 if spray else 1.14)*min(1.46, .64+.83*swell)
            for i in range(count):
                scatter = 1.11 if spray else .211
                t = birth + i*U(.004,.016)
                v = G(vx,scatter*.37),G(vy,scatter),G(vz,scatter*.51)
                r = U(.55,1.36)*radius
                drops.emit(origin, v, t, duration*U(.63,1.29), tau*U(.8,1.2),wind,
                           r, r*U(2.67,7.22), U(.65,1.), .064)


def _spindrift(drops):
    """Deck-level ricochet. After the well opens, scattered water strikes a
    solid foot or the corner plate. The splash travels across the outer
    shadows, leaving the main liquid sheets to SPRAY.
    """
    if b.SID != 'S1' or not bpy.data.objects.get('Pad.M.Mast3-2'):
        return
    rng = random.Random(51829)
    U, G = rng.uniform, rng.gauss
    # Struck surface, rebound axis, travel time from the deck head.
    sites = (
        ((-.84,7.67,.32), (-.74,.77), .221, 33.),
        ((-.66,8.53,.77),(-.92,.41), .285, 32.),
        ((-1.31,7.11,.06),(-.87,.58), .211, 26.),
        ((-7.50,2.58,.46),(-.35,1.), .252, 46.),
        ((-7.10,2.65,.84),(-.12,1.), .313, 38.),
        ((-7.37,6.96,.085),(-.79,.87), .403, 23.),
    )
    for (x,y,z),(ux,uy),delay,rate in sites:
        for t in _pulses(rng,b.WATER_T+delay,drops.hi,rate):
            # Common pressure impulse, with a fast thin crest and a heavy
            # low foot. The leading strings separate into small groups.
            age = t - b.WATER_T - delay
            # The first slug at the feet and a smaller rebound. After the
            # initial impact the feet shed water in much shorter arcs.
            crest = math.exp(-((age-.038)/.081)**2) + .66*math.exp(-((age-.344)/.104)**2)
            lift = U(2.,7.8)*(1.+.38*crest)
            speed = U(1.7,6.1)*(1.+.21*crest)
            sx,sy = ux*speed+G(0,.64),uy*speed+G(0,.76)
            a, c = x+G(0,.057),y+G(0,.081)
            wind = (-.46+ux*5.3,2.5+uy*4.8,U(.3,2.24))
            for i in range(rng.randrange(8,21)):
                lag = i*U(.001,.004)
                r = U(.00105,.0055)*(1.+.46*crest)
                tau = U(.18,.56)+r*46.
                v = (G(sx,.62),G(sy,.44),G(lift,1.03))
                life = min(U(.27,.78),max(.17,(v[2]+math.sqrt(v[2]**2+19.62*z))/9.81))
                p = (a+G(0,.031),c+G(0,.036),b.DECK_Z+z)
                drops.emit(p,v,t+lag,life,tau,wind,r,r*U(1.45,5.87),U(.67,1.),.036)


def _arm_rain(drops):
    """Return splash from the south edge of parked #3 over the port. Fine
    drops launched sideways from the lower flange slow in the upwind air.
    Only the broken fringes reach the field below the truck.
    """
    if b.SID != 'S3' or not bpy.data.objects.get('STEEL_Fixed.Camera port'):
        return
    rng = random.Random(403192)
    U, G = rng.uniform, rng.gauss
    for dist,rate in ((3.68,17.),(4.56,19.),(4.94,7.)):
        pt = b.parked_point(3,(.998,-dist,b.ARM_DZ[2]-1.12))
        for t in _pulses(rng,b.T0-1.64,drops.hi,rate):
            impulse = U(.57,1.03)
            vx = G(.87,.63)
            vy = -U(7.5,10.7)
            vz = -U(2.74,4.75)
            tau = U(.407,.69)
            for n in range(rng.randint(5,15)):
                r = U(.00064,.0043)*impulse
                dt = n * U(.001,.004)
                v = (G(vx,.49),G(vy,1.28),G(vz,.66))
                drag = tau*U(.83,1.18)
                wind = (-.17,U(.92,1.6),U(-.49,.55))
                # Discard any trajectories that hit the fixed cantilever.
                age = .72
                slip = drag*(1-math.exp(-age/drag))
                if pt[1]+v[1]*slip+wind[1]*(age-slip) > 12.08:
                    continue
                drops.emit(pt,v,t+dt,U(1.21,1.82),drag,wind,r,r*U(1.4,5.3),U(.7,1.),.04)


def _rain():
    drops = _Drops()
    _tower_return(drops)
    _spindrift(drops)
    _arm_rain(drops)
    return drops.build(b.SID in ('S2','S4','S5'))


def _port():
    """Small menisci on the sheltered face of the camera return. The water
    follows old rust tracks below washers. At the exposed lower edge a bead
    swells, necks down and falls clear. Dimensions here are millimetres.
    """
    if b.SID != 'S3':
        return 0
    get = bpy.data.objects.get
    port = get('STEEL_Fixed.Camera port')
    if not port or _moving(port):
        return 0
    # Face, x, exposed plane, top of trail, bottom, width radius, slope,
    # mean transit time. Keep the fixing centres and the braided lead dry.
    runs = [('Shoulder lower', 46.,47.,-254.,-345.8,2.83,-.024,.46),
            ('Shoulder lower', 70.,47.,-201.,-345.5,1.57,-.027,.82),
            ('Shoulder upper', 51.,44., 202., 168.2,2.41,-.092,.51),
            ('Backing shim',   26.,23., 109.,  26.,1.64, .014,.73)]
    paths = []
    rng = np.random.default_rng(240396)
    stations, sides = 62, 10
    u = np.linspace(0.,1.,stations)
    for name, x, y, z, foot, r, slope, period in runs:
        obj = get('STEEL_Fixed.'+name)
        if not obj or obj.parent != port or _moving(obj) or _moving(obj.data):
            continue
        if obj.data.shape_keys or not obj.data.vertices:
            continue
        # If a builder has moved or rebuilt the folded plate, leave it dry.
        co = np.array([v.co[:] for v in obj.data.vertices])*1000.
        if abs(max(co[:,1])-y) > .1 or min(co[:,2]) > foot or max(co[:,2]) < z:
            continue
        length = z-foot
        rough = rng.normal(size=18)
        wander = np.interp(u,np.linspace(0,1,len(rough)),rough) * .32
        lateral = x + u*length*slope + wander
        depth = np.maximum(.71, 1.03 + .085*rng.normal(size=stations))
        fronts = []
        start = b.T0 - rng.uniform(.72,1.35)
        while start < b.time_at(218):
            duration = period*rng.uniform(.55,1.56)
            fronts.append((start,duration,rng.uniform(.68,1.24)))
            start += period*rng.uniform(.71,2.24)
        paths.append((lateral, y, z, length, r, depth, fronts))
    if not paths:
        return 0
    angle = np.arange(sides)*math.tau/sides
    cs, sn = np.cos(angle), np.sin(angle)
    def shape(t):
        points = []
        for x,y,z,length,r,depth,fronts in paths:
            # Cross-section of the residual film. The head advances faster
            # after depinning, leaving a thinner broken tail in its wake.
            size = .092*depth
            for start,dt,gain in fronts:
                phase = (t-start)/dt
                if -.5 < phase < 1.8:
                    head = .45*phase + .55*phase*abs(phase)
                    d = (u-head)*length
                    bulk = np.exp(-(d/(1.55*r))**2)
                    tail = np.exp(-np.abs(d)/(r*7.6))*np.clip(-d/r,0.,1.)
                    size = np.maximum(size, gain*(bulk + .43*tail))
            rad = r*size*depth
            xx = x[:,None] + rad[:,None]*cs
            yy = y-.19 + rad[:,None]*sn*.86
            zz = (z-length*u)[:,None] + .064*sn
            points.append(np.stack((xx,yy,zz),axis=-1))
        return (np.asarray(points).reshape(-1,3)*.001).astype('f')
    faces = []
    for i in range(len(paths)):
        off = i*stations*sides
        faces.append(tuple(range(off,off+sides)))
        for step in range(stations-1):
            for j in range(sides):
                a = off+step*sides+j
                c = off+step*sides+(j+1)%sides
                faces.append((a,a+sides,c+sides,c))
        last = off+stations*sides
        faces.append(tuple(reversed(range(last-sides,last))))
    me = bpy.data.meshes.new('MOTION_Rills')
    me.from_pydata(shape(b.time_at(0)),[],faces)
    me.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    me.update()
    m = bpy.data.materials.new('MOTION_Clinging water')
    m.use_nodes = True
    bs = m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value = .077
    bs.inputs['IOR'].default_value = 1.333
    bs.inputs['Transmission Weight'].default_value = .97
    bs.inputs['Base Color'].default_value = (.97,.985,.99,1.)
    me.materials.append(m)
    col = b.collection('MOTION')
    ob = bpy.data.objects.new('MOTION_Rills',me)
    col.objects.link(ob)
    ob.parent = port
    ob.shape_key_add(name='Basis',from_mix=False)
    keys = me.shape_keys
    keys.use_relative = False
    keys.name = 'MOTION_Port runnels'
    keys.key_blocks[0].interpolation = 'KEY_LINEAR'
    for i in range(1,218):
        key = ob.shape_key_add(name='Run %03d'%i,from_mix=False)
        key.interpolation = 'KEY_LINEAR'
        key.data.foreach_set('co',shape(b.time_at(i)).ravel())
    for i in (0,217):
        keys.eval_time = keys.key_blocks[i].frame
        keys.keyframe_insert('eval_time',frame=i)
    _linear(keys)
    # Small drops pinned under the flange. Sample a little way into free
    # flight, until immediately below the port. Native transform keys only.
    kit = b.s._Kit('MOTION_Bead')
    kit.collection = col
    count = 1
    for x,y,z,length,r,depth,fronts in paths:
        if z-length > -340.:
            continue
        for start,dt,gain in fronts:
            spill = start+dt
            if spill < b.T0-.56 or spill > b.time_at(218):
                continue
            R = r*gain*.00105
            anchor = Vector((x[-1],y-.82,z-length+.23))*.001
            bead = kit.ball('Gutter',anchor,1.,m,port,n=12)
            count += 1
            side = rng.uniform(-.14,.12)
            for lag,w,h in [(-.106,.0001,.0001),(-.037,.54,.81),(.026,.87,1.12),
                            (.061,.99,1.56),(.093,.81,2.08),(.103,.92,1.64),
                            (.121,1.,1.01),(.152,.91,1.19),(.19,.97,1.06),
                            (.22,.98,1.04),(.25,.87,.96),(.3,.0001,.0001)]:
                a = max(0.,lag-.093)
                bead.location = anchor + Vector((a*side,.107*a,
                    -R*min(1.85,max(h*.76,a*102.)) - .14*a - 4.905*a*a))
                bead.scale = R*w,R*w,R*h
                f = b.frame_at(spill+lag)
                bead.keyframe_insert('location',frame=f)
                bead.keyframe_insert('scale',frame=f)
    return count


# Herons lifting off the lagoon. The account of the launch morning in
# MEANING.md mentions startled flocks. Keep these three down on the water.
# Phase, shoulder/forearm/hand angles (deg), leading edge twist, and
# shortening at the wrist on the return stroke. The hand lags the shoulder.
_STROKE = np.array([
    (0.,  56.,  52.,  37.,  4., .99),
    (.10, 40.,  49.,  50., 14., 1.),
    (.23,  6.,  18.,  37., 21., 1.),
    (.34,-18., -12.,   9., 16., 1.),
    (.44,-31., -35., -24.,  3., 1.),
    (.53,-22., -42., -51., -9., .96),
    (.64,  9., -16., -51.,-25., .84),
    (.73, 34.,  19., -30.,-38., .79),
    (.83, 52.,  40., -12.,-30., .81),
    (.93, 57.,  50.,  16., -9., .93),
    (1.,  56.,  52.,  37.,  4., .99)])
_GLIDE = np.array([7., 4., -2., 4., 1.])


def _wings(angles):
    """Build a pair of cambered wings. Integrate the span so the bones
    retain their lengths on the downstroke. The leading edge is bowed
    forward at the wrist and the long, separated outer primaries trail it.
    """
    hum,arm,hand,twist = np.radians(angles[:4])
    fold = angles[4]
    X = np.array([1.,0.,0.])
    vertices, faces, slots = [], [], []
    for side in (1,-1):
        span = np.array([0.,.042, .14,.213,.273,.33,.408,.46,.525,.59,.649,.711,.752,.784,.808,.823])
        slope = np.interp(span,[0.,.205,.32,.51,.614,.81],[hum,hum,arm,arm,hand,hand-.052])
        ds = np.diff(span,prepend=0.)
        ys = .063+np.cumsum(ds*np.cos(slope))*fold
        zs = .065+np.cumsum(ds*np.sin(slope))
        # Leading and trailing profiles in the fully extended pose.
        lead = np.interp(span,[0.,.16,.23,.48,.575,.719,.83],[.121,.052,.058,.18,.163,.036,-.19])
        rear = np.interp(span,[0.,.22,.37,.54,.72,.83],[-.234,-.31,-.317,-.278,-.28,-.19])
        sweep = (.15+.81*(span/.83)**2)*(fold-1.)*.68
        def root(j):
            return np.array((sweep[j],side*ys[j],zs[j]))
        def axes(j):
            normal = np.array((0.,-side*math.sin(slope[j]),math.cos(slope[j])))
            pitch = twist*(.08+.92*span[j]/.83)
            tangent = X*math.cos(pitch) + normal*math.sin(pitch)
            return tangent, normal*math.cos(pitch)-X*math.sin(pitch)
        # Thin upper and lower surfaces with rounded leading edge.
        cross = ((0.,0.),(.06,.056),(.26,.083),(.62,.053),(1.,.004),
                 (1.,-.005),(.56,-.011),(.15,-.031))
        n = len(cross)
        for j in range(len(span)):
            c, normal = axes(j)
            chord = lead[j]-rear[j]
            q = len(vertices)
            for a,h in cross:
                vertices.append(root(j) + c*(lead[j]-chord*a) + normal*chord*h)
            if j:
                for a in range(n):
                    u = q+a
                    w = q+(a+1)%n
                    faces.append((u-n,u,w,w-n)[::side])
                    slots.append(1 if a in (3,4,5) or j > 11 else 2 if a == 0 else 0)
            else:
                faces.append(tuple(range(q,q+n))[::-side])
                slots.append(0)
        faces.append(tuple(range(q,q+n))[::side])
        slots.append(1)
        # Discrete quills at the tip. Each blade overlaps the next one at
        # its root, opens as the wing loads up, and ends in a rounded point.
        tangent, normal = axes(10)
        along = np.array((0.,side*math.cos(hand),math.sin(hand)))
        for j in range(7):
            origin = root(10) + tangent*(.077-.052*j)
            length = (.181,.257,.311,.34,.326,.283,.232)[j]
            delta = (.006,-.005,-.028,-.061,-.101,-.116,-.141)[j]
            for row,(t,w) in enumerate(((0.,.033),(.63,.034),(.89,.025),(1.,.007))):
                center = origin+along*(t*length*fold)+tangent*(delta*t**1.6)
                center += normal*(.007-.027*t*t+(.0018*j))
                q = len(vertices)
                vertices.extend((center+tangent*w,center-tangent*w))
                if row:
                    faces.append((q-2,q,q+1,q-1)[::side])
                    slots.append(1)
    return np.array(vertices,dtype='f'),faces,slots


def _heron_body(k, mats):
    """Body, folded neck, bill and paired legs, in metres. +X is forward."""
    verts, faces, slots = [], [], []
    def sweep(cuts, n):
        for j,(x,y,z,r,w,m) in enumerate(cuts):
            q = len(verts)
            for a in np.arange(n)*(math.tau/n):
                verts.append((x, y+math.cos(a)*w, z+math.sin(a)*r))
            if j:
                for a in range(n):
                    i, h = q+a,q+(a+1)%n
                    faces.append((i-n,h-n,h,i))
                    slots.append(m)
            else:
                faces.append(tuple(reversed(range(q,q+n))))
                slots.append(m)
        faces.append(tuple(range(q,q+n)))
        slots.append(m)
    sweep([(-.438,0,.023,.007,.049,1),(-.251,0,.01,.059,.072,0),
           (-.096,0,.0,.104,.108,0),(.043,0,.004,.124,.115,0),
           (.154,0,.009,.107,.087,2),(.23,0,.034,.069,.042,2),
           (.255,0,.055,.018,.018,2)],12)
    sweep([(.116,0,.089,.014,.039,1),(.154,0,.122,.054,.052,2),
           (.235,0,.153,.053,.039,2),(.278,0,.151,.045,.042,2),
           (.332,0,.139,.024,.023,1),(.502,0,.122,.002,.003,3)],9)
    for s in (-1,1):
        sweep([(-.846,.054*s,.018,.005,.004,1),(-.766,.045*s,.005,.013,.012,1),
               (-.481,.034*s,-.009,.011,.012,1),(-.218,.032*s,-.036,.018,.018,1),
               (-.12,.032*s,-.04,.047,.023,0)],6)
    body = k.mesh('Heron',verts,faces,mats[0],None,smooth=True)
    for m in mats[1:]:
        body.data.materials.append(m)
    body.data.polygons.foreach_set('material_index',slots)
    return body


def _flight():
    if b.SID != 'S4' or not bpy.data.objects.get('Cape.Water'):
        return 0
    if any(o.name.lower().startswith(('site_','motion_')) and
           any(tag in o.name.lower() for tag in ('bird','heron','egret','flock','pelican','gull','duck'))
           for o in bpy.context.scene.objects):
        return 0
    k = b.s._Kit('MOTION_Lagoon')
    k.collection = b.collection('MOTION')
    mats = [k.mat(name, color, .0, .83) for name,color in
            (('Back','78848C'),('Flights','38393E'),('Throat','BFBDB0'),('Bill','AD793A'))]
    toward = Vector((b.WATER[0],b.WATER[1],0.)).normalized()
    across = Vector((-toward.y,toward.x,0.))
    shore = Vector((*b.WATER[:2],b.SEA))
    # Initial distance down the lagoon, lateral station, height above tide,
    # scale, forward speed and crosswind speed, stroke frequency and phase.
    group = [(153.,24.9,1.10, 1.,10.3,3.52,2.43,.224),
             (169.,22.9,1.83,.94,10.4,3.06,2.52,.647),
             (181.,18.4,1.05,1.02,10.,3.42,2.29,.347)]
    for j,(dist,station,high,size,run,crab,hz,phase) in enumerate(group):
        body = _heron_body(k,mats)
        body.scale = (size,)*3
        pts,faces,slots = _wings(_GLIDE)
        wings = k.mesh('Pinions', pts,faces,mats[0],body,smooth=True)
        for m in mats[1:3]:
            wings.data.materials.append(m)
        wings.data.polygons.foreach_set('material_index',slots)
        wings.shape_key_add(name='Soar',from_mix=False)
        poses = []
        for angles in _STROKE[:-1,1:]:
            key = wings.shape_key_add(name='Wing stroke',from_mix=False)
            key.data.foreach_set('co',_wings(angles)[0].ravel())
            poses.append(key)
        rng = random.Random(69169+j*131)
        baseline = [rng.uniform(.942,1.071) for _ in range(16)]
        # Alternate strokes and brief glides, with each trailing bird
        # following the turn at its own delay. Roll into the change of course.
        for f in range(-1,219):
            dt = 1./b.RATE
            t = (f-1)*dt
            u = t - (.53*j)
            power = 1.-.83*math.exp(-((u-1.43)/.332)**4)-.72*math.exp(-((u-4.6)/.61)**4)
            turn = math.exp(-((u-1.28)/.86)**2)
            lateral = crab+turn*1.74
            v = run*toward + lateral*across
            dist -= run*dt
            station += lateral*dt
            phase += dt*hz*np.interp(t,np.arange(16)*.71,baseline)*(.81+.19*power)
            moment = phase % 1.
            n = np.searchsorted(_STROKE[:,0],moment,side='right')-1
            start,end = _STROKE[n:n+2,0]
            mix = (moment-start)/(end-start)
            for a,key in enumerate(poses):
                key.value = power*((1.-mix) if a==n else mix if a==(n+1)%len(poses) else 0.)
                key.keyframe_insert('value',frame=f)
            lift = power*np.interp(moment,_STROKE[:,0],_STROKE[:,1])
            h = high + .24*t + .33*turn - .00067*lift
            body.location = shore - dist*toward + station*across + Vector((0,0,h))
            body.rotation_euler = (.36*(u-1.28)*turn,-.038+.00048*lift,math.atan2(v.y,v.x))
            body.keyframe_insert('location',frame=f)
            body.keyframe_insert('rotation_euler',frame=f)
        _linear(wings.data.shape_keys)
    return len(group)


def apply():
    """Make the set that is in the scene move."""
    for kind, fn in (('cloud veil', _veil), ('escape wire', _wire), ('loose fittings', _fittings),
                     ('windblown water', _rain),
                     ('port rivulets', _port),
                     ('low flight', _flight)):
        try:
            count = fn()
            print('MOTION %s | %s' % (kind, count))
        except Exception as exc:
            print('MOTION %s | skipped (%s)' % (kind, exc))
