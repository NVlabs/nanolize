"""I634–843. The shadow measures the fall.

Everything outside the window is carried by the common flight transform.
Pin the lens to the pressure cabin, including both editorial handles.
"""
from math import radians
import bpy
from mathutils import Vector
import base
import filmlook
import shared


def _gate(scene):
    cam = scene.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.location = base.RIGHT_EYE
    cam.rotation_mode = 'QUATERNION'
    cam.rotation_quaternion = (Vector(base.RIGHT_AIM) - cam.location).to_track_quat('-Z', 'Y')
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.lens = base.SPLICE_LENS
    data.shift_x = data.shift_y = 0.
    data.dof.focus_object = None
    data.dof.focus_distance = 38.
    data.dof.use_dof = True
    data.dof.aperture_fstop = 21.
    filmlook.motion_blur(scene, .25)
    samples = scene.cycles.samples
    filmlook.quality(scene, 'wide', threshold=.032)
    scene.cycles.samples = samples
    scene.render.compositor_device = 'CPU'


def _handles():
    # The flight in base ends just after the splice. Carry its terminal
    # tangent under the edit. The existing heading is already held here.
    for name, v in [('BASE_SITE', -Vector(base.HANDOFF_V)),
                    ('LIFE_D.Sheet', Vector((*base.HANDOFF_V[:2], 0.)))]:
        ob = bpy.data.objects.get(name)
        if not ob or not ob.animation_data or not ob.animation_data.action:
            continue
        for fc in ob.animation_data.action.fcurves:
            if fc.data_path != 'location' or len(fc.keyframe_points) < 2:
                continue
            # Even before the first grains, the launch point follows the
            # thrust axis. Continue the first tangent under the clear frames.
            start, pos = fc.keyframe_points[0].co
            if start > -9:
                stop, end = fc.keyframe_points[1].co
                if stop > start:
                    step = (end - pos) / (stop - start)
                    fc.keyframe_points.insert(-9, pos + (-9 - start)*step).interpolation = 'LINEAR'
                    fc.update()
            point = fc.keyframe_points[-1]
            t, y = point.co
            tail = base.LENGTHS['S6'] + 10
            if t < tail:
                point.interpolation = 'LINEAR'
                key = fc.keyframe_points.insert(tail, y + (tail-t)*v[fc.array_index]/base.FPS)
                key.interpolation = 'LINEAR'
                fc.update()


class _SolarReturn(shared._Flow):
    """Shape the return from the single existing solar disc.

    At small phase angles the visible and illuminated slopes coincide.
    The Lommel-Seeliger disk function reduces the contrast of the hollows
    there. A narrower opposition peak sits inside the common broad one.
    Use the existing site vectors on both the rock and soil branches.
    The strength and width of this response are estimates from LOOK 25.
    """
    def __init__(self, tree):
        self.k = shared._Kit('S6_Sun')
        self.nodes = tree.nodes
        self.link = tree.links.new
        self.rows = {}

    def node(self, kind, step=0):
        n = super().node(kind, step)
        n.location.y += 3200.
        return n

    def apply(self, rock):
        if self.nodes.get('S6_Sun.Dry'):
            return
        dot = next((n for n in self.nodes if n.type == 'VECT_MATH' and
                    n.operation == 'DOT_PRODUCT' and n.inputs[0].is_linked and
                    (Vector(n.inputs[1].default_value) - Vector(base.LM_SUN)).length < .001), None)
        if dot is None:
            return
        # Find the angular gain by function rather than numeric node suffix.
        phase = dot.outputs[1]
        for op in ('MAXIMUM', 'POWER', 'MULTIPLY', 'ADD'):
            node = next((l.to_node for l in phase.links if l.to_node.type == 'MATH'
                         and l.to_node.operation == op), None)
            if node is None:
                return
            phase = node.outputs[0]
        sinks = [ln.to_socket for ln in phase.links]
        if not sinks:
            return

        m = self.math
        view = dot.inputs[0].links[0].from_socket
        geo = self.node('NewGeometry', -14)
        trans = self.node('VectorTransform', -13)
        trans.vector_type = 'VECTOR'
        trans.convert_from = 'WORLD'
        trans.convert_to = 'OBJECT'
        self.link(geo.outputs['Normal'], trans.inputs[0])
        normal = trans.outputs[0]
        inc = self.v('DOT_PRODUCT', normal, tuple(base.LM_SUN), -12)
        eye = self.v('DOT_PRODUCT', normal, view, -12)
        up = self.v('DOT_PRODUCT', view, (0., 0., 1.), -12)
        # Normalize at grazing incidence on a flat part of the plain.
        # Keep a diffuse contribution especially on open fractures.
        total = m('MAXIMUM', m('ADD', inc, eye, -11), .197, -10)
        plain = m('ADD', .275, m('MULTIPLY', up, .605, -11), -10)
        disk = m('DIVIDE', plain, total, -9)
        disk.node.label = 'Lommel-Seeliger'
        share = .33 if rock else .54
        slopes = m('ADD', 1. - share, m('MULTIPLY', share, disk, -8), -7)

        # Half power at 7.4 and 2.7 degrees from the antisolar ray.
        # No light is added in shadow. Preserve the finite solar penumbra.
        mu = dot.outputs[1]
        skirt = m('MULTIPLY', m('POWER', mu, 83., -11), .28 if rock else .77, -10)
        peak = m('MULTIPLY', m('POWER', mu, 630., -11), .21 if rock else .93, -10)
        gain = m('ADD', .97 if rock else .94, m('ADD', skirt, peak, -9), -8)
        gain.node.label = 'Opposition surge'
        light = m('MULTIPLY', slopes, gain, -6)
        # Cross back into the common response as the continuous layer
        # arrives. Fully shared lighting in the last few frames and beyond.
        dry = self.value('Dry', 1.)
        dry.node.location = (-1180, 2780)
        for f, value in ((-9, 1.), (106, 1.), (153, .81), (184, .42), (207, 0.), (220, 0.)):
            dry.default_value = value
            dry.keyframe_insert('default_value', frame=f)
        factor = m('ADD', 1., m('MULTIPLY', dry, m('SUBTRACT', light, 1., -5), -4), -3)
        result = m('MULTIPLY', phase, factor, -2)
        result.node.label = 'Solar return'
        for socket in sinks:
            self.link(result, socket)


def _light(scene):
    for obj, rock in (('MARE_G.Tranquility', False), ('MARE_G.Split stone', True)):
        ob = bpy.data.objects.get(obj)
        if ob and ob.active_material and ob.active_material.node_tree:
            _SolarReturn(ob.active_material.node_tree).apply(rock)

    # Keep a trace of the liner flood along the bar, below the grey of
    # the plain. Let the cool return on the pane end before the shadow.
    for name, fraction in (('LOOK_LMP', .84), ('LOOK_Shoulder', .92), ('LOOK_CDR', .56)):
        lamp = bpy.data.lights.get(name)
        if lamp:
            lamp.energy *= fraction

    def bounce(name, source, target, size, spread, power, color):
        name = 'S6_' + name
        data = bpy.data.lights.new(name, 'AREA')
        ob = bpy.data.objects.new(name, data)
        scene.collection.objects.link(ob)
        ob.location = source
        ob.rotation_euler = (Vector(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()
        data.shape = 'ELLIPSE'
        data.size, data.size_y = size
        data.spread = radians(spread)
        data.color = color
        data.cycles.max_bounces = 1
        ob.visible_glossy = False
        # Ease the cool returns out as the moving layer takes over
        # the lower pane. Use the unassisted glazing through the splice.
        for f, factor in ((-9, 1.), (106, 1.), (144, .79), (187, .26), (207, 0.), (220, 0.)):
            data.energy = power * factor
            data.keyframe_insert('energy', frame=f)

    bounce('Shoulder', (-.270, -1.535, 5.036), (-.492, -1.860, 4.984),
           (.195, .168), 45., .071, (.58, .697, 1.))
    bounce('Reveal', (-1.013, -1.460, 5.027), (-.815, -1.74, 5.034),
           (.172, .176), 52., .054, (.63, .827, 1.))
    bounce('Pane', (-.755, -1.727, 5.008), (-.755, -1.707, 5.134),
           (.118, .236), 100., .008, (.763, .856, 1.))


def _dust():
    # At the height call only a few high grains reach the field of view.
    # Let thin needles yield to the broader streams as the bell descends.
    ob = bpy.data.objects.get('LIFE_D.Sheet')
    if ob is None or not ob.active_material:
        return
    tree = ob.active_material.node_tree
    if not tree or not tree.animation_data or not tree.animation_data.action:
        return
    for fc in tree.animation_data.action.fcurves:
        if 'LIFE_D.Fine lift' in fc.data_path:
            for k in fc.keyframe_points:
                f, val = k.co
                w = min(1., max(0., (f - 5.)/72.))
                k.co.y = val * (1. - .64*w*w*(3. - 2.*w))
            fc.update()
        elif 'LIFE_D.Density' in fc.data_path:
            # Open the dust enough to resolve the two tips as the slight
            # lateral slide checks. Let the next heavier packet cross them.
            for k in fc.keyframe_points:
                f, val = k.co
                if f <= 105.:
                    k.co.y = val*1.10
                elif f <= 196.:
                    k.co.y = val*(.64 if abs(f-181.) < .01 else .85)
            fc.update()


def _window():
    """Integrate the two plano-parallel filters along the direct ray.

    Keep both whole plates in the light transport calculation. In this
    fixed view their transmitted component has no deviation and constant
    attenuation. Fold this product into the first scattering event, so
    thin dust and fine relief don't compete with two stochastic BSDFs.
    The specular return off the pilot's bubble still lies on pane 2.
    """
    outer, inner = (bpy.data.objects.get('RIGHT_W.Pane' + k) for k in '12')
    if not outer or not inner:
        return
    tint = Vector((1., 1., 1.))
    for plate in (outer, inner):
        nodes = plate.active_material.node_tree.nodes
        transmission = nodes['Transparent BSDF'].inputs[0].default_value
        tint *= Vector(transmission[:3]) * (1. - nodes['Mix Shader'].inputs[0].default_value)
        plate.visible_camera = False
    # Do this once per shared finish. The transparent fraction of a
    # dust layer doesn't scatter, so receives no second application.
    for name in ('MARE_G.Tranquility', 'MARE_G.Split stone', 'LIFE_D.Sheet'):
        ob = bpy.data.objects.get(name)
        if ob is None:
            continue
        nt = ob.active_material.node_tree
        bs = next(n for n in nt.nodes if n.type in ('BSDF_PRINCIPLED', 'BSDF_DIFFUSE'))
        color = bs.inputs[0]
        loss = nt.nodes.new('ShaderNodeMixRGB')
        loss.blend_type = 'MULTIPLY'
        loss.label = 'Two silica filters'
        loss.location = bs.location + Vector((-220, 290))
        loss.inputs[2].default_value = (*tint, 1.)
        path = nt.nodes.new('ShaderNodeLightPath')
        path.location = loss.location + Vector((-210, 170))
        nt.links.new(path.outputs['Is Camera Ray'], loss.inputs[0])
        nt.links.new(color.links[0].from_socket, loss.inputs[1])
        nt.links.new(loss.outputs[0], color)

    # Isolate the portion of the inboard coating that catches the
    # glancing reflection. Trim in cabin space and feather the return
    # to clear before its inner edge. Keep the actual moving eye model.
    mat = inner.active_material
    if not any(n.label == 'Specular return only' for n in mat.node_tree.nodes):
        return
    layer = mat.copy()
    layer.name = 'S6_Starboard return'
    nt = layer.node_tree
    f = _SolarReturn(nt)
    sheen = next(n for n in nt.nodes if n.label == 'Specular return only')
    add = nt.nodes['Material Output'].inputs[0].links[0].from_node
    white = f.node('BsdfTransparent', 0)
    f.link(white.outputs[0], add.inputs[0])
    x = f.v('DOT_PRODUCT', f.node('NewGeometry', -4).outputs['Position'], (-1.,0.,0.), -3)
    soft = f.remap(x,.67,.732,0.,.30,-2)
    soft.node.interpolation_type = 'SMOOTHSTEP'
    gain = sheen.inputs['Strength']
    f.link(f.math('MULTIPLY',soft,gain.links[0].from_socket,-1), gain)
    pts = [p.co.copy() for p in inner.data.vertices]
    edge = []
    for a,b in zip(pts[-1:]+pts[:-1],pts):
        if (a.x < -.669) != (b.x < -.669):
            edge.append(a.lerp(b,(-.669-a.x)/(b.x-a.x)))
        if b.x < -.669:
            edge.append(b)
    if len(edge) > 2:
        ob = shared._Kit('S6').mesh('Inboard coating', edge,
                                   [tuple(range(len(edge)))], layer, inner)
        # A deposited layer on the crew-facing side, separate from
        # the full optical plate used by secondary rays.
        ob.location = (0., .000035, 0.)
        ob.visible_glossy = ob.visible_shadow = ob.visible_diffuse = False
        ob.visible_transmission = ob.visible_volume_scatter = False


def _filaments(tree):
    """Shorter packets at the same two launch speeds.

    The three entrainment fans start at different places on the bed.
    Spread a pulse in azimuth, and let the dense core run past the
    lighter tail. Only modify the approach lobes, which have no weight
    at the I/J splice. Keep the factory phase and velocities continuous.
    """
    import region_life
    lift = region_life._Lift(tree)
    # Each packet uses its own retarded time. Offset only the distribution
    # of grains inside each sheet, never its ballistic trajectory.
    r = next(n.outputs[0] for n in tree.nodes if n.type == 'MATH'
             and n.operation == 'DIVIDE' and n.outputs[0].links and
             n.outputs[0].links[0].to_node == lift.distance.node)
    for old, off, angular, length, lag in zip(
            region_life.FANS, [(-8.9,-.95,0.),(-6.9,1.7,0.),(-5.2,-1.3,0.)],
            (14., 41., 113.), (10.8,7.6,4.8), (-.12,.05,.18)):
        launch, freq, span, _, _ = old
        for n in list(tree.nodes):
            if n.type == 'VECT_MATH' and n.operation == 'ADD' and not n.inputs[0].is_linked:
                if (Vector(n.inputs[0].default_value)-Vector(launch)).length < .001:
                    n.inputs[0].default_value = off
            if n.type == 'VECT_MATH' and n.operation == 'SCALE' and not n.inputs['Scale'].is_linked:
                if abs(n.inputs['Scale'].default_value-freq) < .001:
                    n.inputs['Scale'].default_value = angular
            if n.type == 'MATH' and n.operation == 'MULTIPLY' and n.inputs[0].is_linked:
                if n.inputs[0].links[0].from_socket == lift.distance and abs(n.inputs[1].default_value-1./span)<1.e-5:
                    n.inputs[1].default_value = 1./length
                    delay = lift.math('MULTIPLY', r, lag, -17)
                    lift.link(lift.math('ADD',lift.distance,delay,-16),n.inputs[0])
    # Don't let every fine hair run all the way up the frame. Short
    # groups ride within the long modulations of the dust supply.
    pulse = next(n for n in tree.nodes if n.label == 'Lift along ballistic rays')
    axes = pulse.inputs[0].links[0].from_node
    rate = axes.inputs[1].links[0].from_node.inputs[2].links[0].from_node
    rate.inputs[1].default_value = 1./16.
    for fc in tree.animation_data.action.fcurves:
        if 'LIFE_D.Spread' in fc.data_path or 'LIFE_D.Separation' in fc.data_path:
            for k in fc.keyframe_points:
                if k.co.y > .1:
                    k.co.y=.98
            fc.keyframe_points.insert(186,.96)
            fc.update()


def _weather(mare):
    """Aged soil between Little West and the marker.

    Use the measured neighbours on the irregular site grid. Low slumped
    rims have darker floors, and fresh steep scarps have flecks of broken
    rock and a brighter fringe. Leave the pad patch and all named stones
    at their constructed heights.
    """
    import numpy as np
    from region_mare import _scatter_noise, _fade, TONE
    mesh = mare.data
    xyz = np.empty((len(mesh.vertices), 3), 'f')
    mesh.vertices.foreach_get('co',xyz.ravel())
    nx = np.flatnonzero(xyz[:,1] != xyz[0,1])[0]
    grid = xyz.reshape(-1,nx,3)
    xs,ys = grid[0,:,0],grid[:,0,1]
    x,y,z = xs[None,:],ys[:,None],grid[:,:,2]
    d = np.hypot(x,y)
    apron = _fade(9.,15.,d)*_fade(200.,114.,d)*_fade(58.,32.,x)
    # Avoid extending any of the small-scale work to the kilometre grid.
    i,j = np.searchsorted(xs,(-210.,65.))
    k,l = np.searchsorted(ys,(-210.,210.))
    sl = np.s_[k:l,i:j]
    u,v = x[:,i:j],y[k:l,:]
    area = apron[sl]
    local = z[sl].copy()
    age = _scatter_noise(u,v,5.6,8332)
    iron = _scatter_noise(u,v,1.48,818)
    sy,sx = np.gradient(local,ys[k:l],xs[i:j])
    slip = _fade(.09,.33,np.hypot(sx,sy))
    # A mild, asymmetric settling pass on the oldest rims. Protect
    # the swale, marker, and visible silhouettes at the handoff.
    edge = _fade(-10.,12.,u)
    def neighbours(h, step):
        return .25*sum(np.roll(h,a,b) for a in (-step,step) for b in (0,1))
    avg = neighbours(local,1)
    settle = area*edge*np.clip(.28+.31*age+.19*iron,0.,.65)
    z[sl] += np.clip((avg-local)*settle,-.026,.022)
    age_relief = np.clip((local-neighbours(avg,2))*4.6,-1.,1.)
    fresh = slip*(.86+.31*age) + .71*age_relief
    tone = np.empty(grid.shape[:2],dtype='f')
    attr = mesh.attributes[TONE]
    attr.data.foreach_get('value',tone.ravel())
    tone[sl] += area*(.127*fresh+.083*age+.068*iron)
    attr.data.foreach_set('value',tone.ravel())
    mesh.vertices.foreach_set('co',xyz.ravel())
    mesh.update()
    return xs.copy(), ys.copy(), z.copy(), local, sl


def _fragments(mare, bed):
    """Round local debris by splitting the exposed edges of closed
    islands. Don't touch the split stone, e1-e4 or the large blocks.
    The long dark wedges behind even these little pieces are shadows.
    Bed each in the soil to a different depth. Preserve their centres.
    """
    import numpy as np
    from region_mare import ROCK_AGE, _fade
    ob = bpy.data.objects.get('MARE_G.Rays and fragments')
    if not ob or not ob.data.attributes.get(ROCK_AGE):
        return
    mesh = ob.data
    pts = np.empty((len(mesh.vertices),3),'f')
    mesh.vertices.foreach_get('co',pts.ravel())
    idx = np.empty(len(mesh.loops),'i')
    starts = np.empty(len(mesh.polygons),'i')
    mesh.polygons.foreach_get('loop_start',starts)
    mesh.loops.foreach_get('vertex_index',idx)
    # Islands are generated in consecutive runs. Find their boundaries
    # without creating hundreds of thousands of Python vertex wrappers.
    first = np.minimum.reduceat(idx,starts)
    last = np.maximum.reduceat(idx,starts)
    seq = np.arange(len(pts),dtype='i')
    reach = seq.copy()
    np.maximum.at(reach,first,last)
    end = np.flatnonzero(np.maximum.accumulate(reach)==seq)
    begin = np.r_[0,end[:-1]+1]
    ids = np.repeat(np.arange(len(end),dtype='i'),end-begin+1)
    lo,hi = (fn.reduceat(pts,begin,axis=0) for fn in (np.minimum,np.maximum))
    x,y,z = ((hi+lo)*.5).T
    width = np.max(hi[:,:2]-lo[:,:2],axis=1)
    field = (x>-154.) & (x<47.) & (np.abs(y-5.)<78.) & (width<1.46)
    field &= (np.hypot(x,y)>9.) & (np.hypot(x+17.6,y-3.4)>.76)
    rng = np.random.default_rng(20169)
    xs,ys,h,old,sl = bed
    i = np.clip(np.searchsorted(xs,x),1,len(xs)-1)
    j = np.clip(np.searchsorted(ys,y),1,len(ys)-1)
    u = (x-xs[i-1])/(xs[i]-xs[i-1])
    v = (y-ys[j-1])/(ys[j]-ys[j-1])
    def sample(z):
        return ((1.-u)*((1.-v)*z[j-1,i-1]+v*z[j,i-1]) +
                   u*((1.-v)*z[j-1,i]+v*z[j,i]))
    level = sample(h)
    h[sl]=old
    ground = sample(h)
    depth = rng.uniform(.56,1.0,len(x))
    # Larger stones buried in the projected area of the shadow should
    # change least between I and J. Keep the irregular crowns.
    soften = _fade(.29,.10,width)
    gain = np.minimum(depth, width*.84/np.maximum(hi[:,2]-lo[:,2],.001))
    gain = 1.-(.60+.40*soften)*(1.-gain)
    lower = rng.uniform(.005,.057,len(x))*width
    vv = np.flatnonzero(field[ids])
    stones = ids[vv]
    pts[vv,2] = level[stones]+(pts[vv,2]-ground[stones])*gain[stones]-lower[stones]
    # Limit subdivision to readable fragments near the line of flight.
    # Bridging each edge exactly once also keeps the shadow hull closed.
    visible = field & (x>-85.) & (x<35.) & (np.abs(y-4.)<36.)
    selected = visible & (end-begin < 26) & (width>.084+.0014*np.maximum(-x-26.,0))
    tris = np.empty((len(mesh.loop_triangles),3),'i')
    mesh.loop_triangles.foreach_get('vertices',tris.ravel())
    tri = tris[selected[ids[tris[:,0]]]]
    a,b,c = tri.T
    edges = tri[:,[0,1,1,2,2,0]].reshape(-1,2)
    ab, inverse = np.unique(np.sort(edges,axis=1),axis=0,return_inverse=True)
    u,v = ab.T
    i,j,k = inverse.reshape(-1,3).T + len(pts)
    # One Loop subdivision, weakened at fractures. Each edge midpoint
    # inherits some curvature from its two neighbouring triangles.
    edge_sum = np.zeros((len(ab),3),'f')
    np.add.at(edge_sum,inverse.ravel(),pts[tri[:,[2,0,1]].ravel()])
    mid = (pts[u]+pts[v])*.408 + edge_sum*.092
    length = np.linalg.norm(pts[u]-pts[v],axis=1)
    mid += length[:,None]*rng.uniform(-.041,.041,mid.shape)
    count = np.bincount(ab.ravel(),minlength=len(pts))
    avg = np.zeros_like(pts)
    np.add.at(avg,u,pts[v])
    np.add.at(avg,v,pts[u])
    vs = np.flatnonzero(count)
    pts[vs] += .203*(avg[vs]/count[vs,None]-pts[vs])
    detail = np.vstack([np.column_stack(face) for face in
                        ((a,i,k),(b,j,i),(c,k,j),(i,j,k))]).astype('i')
    crown = np.empty(len(pts),'f')
    mesh.attributes[ROCK_AGE].data.foreach_get('value',crown)
    # Existing breccia finish distinguishes newly broken crowns from
    # dark chips half buried in powder. Vary by island and height.
    age = rng.uniform(.84,1.18,len(x))
    h = np.clip((pts[vv,2]-level[stones])/np.maximum(.007,width[stones]),0.,.46)
    crown[vv] = age[stones]+.65*h
    crown = np.r_[crown,(crown[u]+crown[v])*.5]
    keep = ~selected[ids[first]]
    keep_loop = np.repeat(keep, np.diff(starts,append=len(idx)))
    corners = np.r_[idx[keep_loop],detail.ravel()]
    total = np.cumsum(keep_loop,dtype='i')
    faces = np.r_[total[starts[keep]]-1,total[-1]+3*np.arange(len(detail),dtype='i')]
    verts = np.vstack([pts,mid])
    mesh.clear_geometry()
    mesh.vertices.add(len(verts))
    mesh.vertices.foreach_set('co',verts.ravel())
    mesh.loops.add(len(corners))
    mesh.loops.foreach_set('vertex_index',corners)
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set('loop_start',faces)
    mesh.update(calc_edges=True)
    data = mesh.attributes.get(ROCK_AGE) or mesh.attributes.new(ROCK_AGE,'FLOAT','POINT')
    data.data.foreach_set('value',crown.astype('f'))
    mesh.set_sharp_from_angle(angle=radians(58.))
    mesh.update()
    print('S6 bedded',int(field.sum()),'chipped',int(selected.sum()),'extra faces',len(faces)-len(starts))
    mask = (x>-51.) & (x<15.) & (y>-18.) & (y<25.) & (width>.063)
    return np.column_stack((x[mask],y[mask],width[mask]))


def _pressed(tree, rocks):
    """Small asymmetric rolls of compressed fines at actual rock contacts."""
    import numpy as np
    from region_mare import _sockets, _encode, _slope_sheet
    step = .023
    origin = (-53., -20.)
    x,y = (a+(np.arange(n,dtype='f')+.5)*step
           for a,n in zip(origin,(3072,2048)))
    h = np.zeros((len(y),len(x)),dtype='f')
    tone = np.zeros_like(h)
    rng = np.random.default_rng(394)
    _sockets(x,y,h,tone,rocks,rng)
    _sockets(x,y,h,tone,np.array([base.MARKER[:3]]),rng)
    data = _encode(h,tone,step,1.)
    delta = _slope_sheet(tree,data,step,origin,'S6 contact lips',-3940)
    delta.node.inputs[0].links[0].from_node.image.name = 'S6_Compressed fines'
    return delta


def _fines(mare, rocks):
    """Add short, lumpy microrelief underneath the first ejecta map.
    Sample the existing packed two-component slope map in site space.
    Fine impacts shear off the lips of the larger hollows.
    """
    nt = mare.active_material.node_tree
    field = next((n for n in nt.nodes if n.type == 'TEX_IMAGE'
                  and n.image and 'Shallow spalls' in n.image.name),None)
    if field is None:
        return
    s = _SolarReturn(nt)
    dry = nt.nodes['S6_Sun.Dry'].outputs[0]
    m = s.math
    p = nt.nodes['Texture Coordinate'].outputs['Object']
    # The additional pass resolves 4-6 cm aggregate with 4-5 samples.
    # Suppress in the far field, where it's well below pixel pitch.
    close = s.remap(s.v('LENGTH',p,step=-20), 32.,87.,1.,0.,-19)
    grain = m('MULTIPLY',close,m('SQRT',dry,step=-19),-18)
    patch = next(n for n in nt.nodes if n.type == 'TEX_NOISE'
                 and abs(n.inputs['Scale'].default_value-.27)<.01)
    uv = s.v('SCALE',p,1./23.8,-19)
    uv = s.v('ADD',uv,s.v('SCALE',patch.outputs['Color'],.017,-19),-18)
    img = s.node('TexImage',-17)
    img.image = field.image
    img.label = 'Fine exposed aggregate'
    s.link(uv,img.inputs[0])
    decoded = s.v('SUBTRACT',img.outputs[0], (128./255.,)*3,-16)
    if rocks is not None:
        contact = _pressed(nt,rocks)
        decoded = s.v('ADD',decoded,s.v('SCALE',contact,dry,-17),-16)
    small = s.v('MULTIPLY',decoded,(1.18,1.18,0.),-15)
    local = s.node('VectorTransform',-14)
    local.vector_type = 'VECTOR'
    local.convert_from,local.convert_to='OBJECT','WORLD'
    s.link(small,local.inputs[0])
    bs = nt.nodes['Principled BSDF']
    normal = bs.inputs['Normal']
    n = s.v('ADD',normal.links[0].from_socket,s.v('SCALE',local.outputs[0],grain,-13),-12)
    s.link(s.v('NORMALIZE',n,step=-11),normal)
    # The lighter, less mature fragments are a little cooler than the
    # dark warm glass-rich fines. This follows the same ground coordinates.
    rough = s.v('DOT_PRODUCT',decoded,(0.,0.,1.),-15)
    aged = next(n.outputs['Fac'] for n in nt.nodes if n.type=='ATTRIBUTE'
                and n.attribute_name.endswith('Fresh fines'))
    tone = m('ADD',aged,m('SUBTRACT',patch.outputs[0],.5,-15),-14)
    bias = s.remap(tone,-.26,.29,0.,1.,-13)
    hue = s.mix(bias,(1.081,.99,.884,1.),(.948,1.015,1.135,1.),-12)
    value = m('ADD',1.,m('MULTIPLY',rough,m('MULTIPLY',grain,1.8,-13),-12),-11)
    tint = s.v('SCALE',s.mix(dry,(1.,1.,1.,1.),hue,-11),value,-10)
    color = bs.inputs['Base Color']
    s.link(s.v('MULTIPLY',color.links[0].from_socket,tint,-9),color)
    # A fresher plane on the higher half catches the Sun through
    # alternating packets. No silhouette change at the transfer to J.
    stone = bpy.data.objects['MARE_G.Split stone']
    data = stone.data.attributes.new('S6_Cleft','FLOAT','POINT')
    for vertex,val in zip(stone.data.vertices,data.data):
        south = max(0.,min(1.,(3.43-vertex.co.y)*16.))
        val.value = (.20+.52*south)*max(0.,vertex.normal.x)
    tree = stone.active_material.node_tree
    s = _SolarReturn(tree)
    strength = s.node('Attribute',-18)
    strength.attribute_name = 'S6_Cleft'
    dry = tree.nodes['S6_Sun.Dry'].outputs[0]
    gain = s.math('ADD',1.,s.math('MULTIPLY',strength.outputs['Fac'],dry,-17),-16)
    color = tree.nodes['Principled BSDF'].inputs['Base Color']
    s.link(s.v('SCALE',color.links[0].from_socket,gain,-15),color)


def _return(scene):
    # Diffuse part of the two coatings' cabin return, in scene-linear
    # units ahead of the film response. Drops with the liner bounce.
    nt = scene.node_tree
    target = nt.nodes.get('FILM_lens_in') if nt else None
    if target is None:
        return
    add = nt.nodes.new('CompositorNodeMixRGB')
    add.label = 'Cabin reflection in the two filters'
    add.blend_type = 'ADD'
    add.location = target.location + Vector((-185.,-240.))
    add.inputs[2].default_value = (.00077,.00097,.00135,1.)
    for t,weight in ((-9,1.),(110,1.),(167,.58),(207,.13),(220,.13)):
        add.inputs[0].default_value=weight
        add.inputs[0].keyframe_insert('default_value',frame=t)
    nt.links.new(target.inputs[0].links[0].from_socket,add.inputs[1])
    nt.links.new(add.outputs[0],target.inputs[0])


def apply():
    scene = bpy.context.scene
    _gate(scene)
    _handles()
    _light(scene)
    _dust()
    ob = bpy.data.objects.get('LIFE_D.Sheet')
    if ob:
        _filaments(ob.active_material.node_tree)
    mare = bpy.data.objects.get('MARE_G.Tranquility')
    if mare:
        rocks = _fragments(mare, _weather(mare))
        _fines(mare, rocks)
    _window()
    _return(scene)
    scene.frame_set(scene.frame_current)
