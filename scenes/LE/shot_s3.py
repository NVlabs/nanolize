"""E194-263. The pale wake through two open pieces of the vehicle.

A level tracking telescope at the fixed S3 sea station, with no zoom.
Only the head turns. The ENU origin is travelling with the upper stage.
"""
from math import asin, atan, atan2, cos, sin, hypot, pi, exp
import bpy
from mathutils import Vector
import base as b
import shared as s
import filmlook
import craft
import sky

MM = 22950.
FSTOP = 8.
TAKE = range(-8, b.N+10)  # eight editor frames and a shutter sample each side
# At each correction, place the rear lip of S-II here on the negative.
# (frame, x, y from top, dx, dy per frame)
PANS = [
    (-9, .458, .546, .0021, -.0025),
    ( 7, .505, .498, .0030, -.0032),
    (20, .532, .458, .0008, -.0021),
    # Catch the skirt at handover. Let the spent stage drift out.
    (29, .539, .445, .0002, -.0012),
    (36, .537, .436, -.0006, -.0015),
    (43, .531, .423, -.0009, -.0019),
    (55, .525, .400, .0001, -.0024),
    (63, .529, .381, .0010, -.0021),
    (80, .559, .334, .0026, -.0032),
]


def _head(f):
    return tuple(s._interp([(k[0], k[i], k[i+2]) for k in PANS],f,True)
                 for i in (1,2))


def _mount(ray, x, y):
    """Level alt-az, solve for both angles with the lip off axis."""
    u, v = (x-.5)*36./MM, (.5-y)*20.25/MM
    tilt = pi*.5 + asin(ray.z/hypot(*ray)*hypot(u,v,1.)/hypot(v,1.)) - atan(v)
    pan = atan2(ray.y,ray.x) - atan2(sin(tilt)+v*cos(tilt),u)
    cp,sp = cos(.5*pan),sin(.5*pan)
    ct,st = cos(.5*tilt),sin(.5*tilt)
    return cp*ct,cp*st,sp*st,sp*ct


def _optics(sc):
    cam = sc.camera
    lens = cam.data
    cam.animation_data_clear()
    lens.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = 36.
    lens.shift_x = lens.shift_y = 0.
    lens.lens = MM
    lens.dof.focus_object = None
    for f in TAKE:
        t = b.T(f)
        site = b.camera_pos('S3', f)
        ray = b.station(b.CUT,t) - site
        cam.location = site
        cam.rotation_quaternion = _mount(ray,*_head(f))
        cam.keyframe_insert('location',frame=f)
        cam.keyframe_insert('rotation_quaternion',frame=f)
        lens.dof.focus_distance = hypot(*ray)
        lens.dof.keyframe_insert('focus_distance',frame=f)
    for block in (cam,lens):
        for curve in craft.curves(block):
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
    sc.frame_set(1)
    print('S3_Lens', MM, filmlook.dof(cam,'medium',fstop=FSTOP))


def _gain(material, multiplier):
    m = bpy.data.materials.get(material)
    if m and m.node_tree:
        balance = m.node_tree.nodes.get('Balance')
        if balance and not balance.inputs[1].is_linked:
            balance.inputs[1].default_value *= multiplier


def _cloud_return(sc):
    # Sunlit Atlantic cloud low on the far side of the track. Compress
    # distance but keep the angular size (~15 degrees) and change in
    # direction to the same patch as the vehicle crosses the sea.
    lamp = bpy.data.lights.new('S3_Cloudbank', 'AREA')
    light = bpy.data.objects.new(lamp.name, lamp)
    sc.collection.objects.link(light)
    direction = b.attitude(b.T(35)) @ Vector((.362,.92,.153)).normalized()
    origin = s.flight_position(b.T(35))
    for f in TAKE:
        shift = origin - s.flight_position(b.T(f))
        light.location = direction * 2000. + shift*(2000./253000.)
        light.keyframe_insert('location',frame=f)
    for curve in craft.curves(light):
        for key in curve.keyframe_points:
            key.interpolation = 'LINEAR'
    light.rotation_euler = (-direction).to_track_quat('-Z','Y').to_euler()
    lamp.shape = 'DISK'
    lamp.size = 530.
    lamp.energy = 4050000.
    lamp.color = (.62, .78, 1.)
    lamp.cycles.max_bounces = 1


def _mainstage(t):
    # shared.set_staging, here always after the initial pilot burn.
    return .13 + .87*s._ease((t-163.51)/2.69)


def _extend_handles(sc):
    """Continue only clocks cut off at the one-frame factory handles.

    The S-IC pivot already carries the separation. Keep the actual
    take and the subframe pins intact. Retain any final trim on the
    pivot or on the individual nozzles.
    """
    first, last = 0, b.N+1
    extra = [f for f in TAKE if f < first or f > last]
    spent = b.anchor('SIC').parent
    for curve in craft.curves(spent):
        if curve.data_path == 'location' and curve.array_index == 2:
            at = {f:curve.evaluate(f) + s.stage_gaps(b.T(f))[0] for f in (first,last)}
            for f in extra:
                z = at[first if f < first else last] - s.stage_gaps(b.T(f))[0]
                curve.keyframe_points.insert(f,z).interpolation = 'LINEAR'
    # The two equal and opposite translations keep the vehicle near
    # zero even though it has flown several kilometres.
    for name, sense in (('BASE_Carrier',1.), ('BASE_Origin',-1.)):
        obj = bpy.data.objects.get(name)
        if obj:
            for curve in craft.curves(obj):
                if curve.data_path == 'location':
                    for f in extra:
                        pos = (s.flight_position(b.T(f))-s.flight_position(b.T0))*sense
                        curve.keyframe_points.insert(f,pos[curve.array_index]).interpolation = 'LINEAR'
    # Recreate the rising power on the head handle. The after handle
    # is already at full thrust. Convection and jet turbulence already
    # have longer clocks.
    for i in range(5):
        lamp = bpy.data.objects.get('HYDRO_LAMP_Return'+str(i))
        mat = bpy.data.materials.get('HYDRO_EMIT_Hydrogen'+str(i))
        for block, path in ((lamp.data if lamp else None,'energy'),
                            (mat.node_tree if mat else None,'nodes["Thrust"].inputs[1].default_value')):
            if not block:
                continue
            for curve in craft.curves(block):
                if curve.data_path == path:
                    peak = curve.evaluate(0)/_mainstage(b.T(0))
                    for f in range(TAKE.start,0):
                        curve.keyframe_points.insert(f,peak*_mainstage(b.T(f)))
    def keep_running(tree, node):
        if tree and tree.nodes.get(node):
            for curve in craft.curves(tree):
                if curve.data_path.startswith(tree.nodes[node].path_from_id()+'.'):
                    curve.extrapolation = 'LINEAR'
    keep_running(sc.node_tree, 'LOOK_AirCells')
    for i in range(4):
        mat = bpy.data.materials.get('BURST_EMIT_Ullage'+str(i))
        if mat:
            keep_running(mat.node_tree,'Seconds from first cut')


def _plume_return(sc):
    # Capture a little of the light of the expanding jets on the inner
    # lining. Gas is excluded from direct sampling in the common rig.
    data = bpy.data.lights.new('S3_Hydrogen return','POINT')
    lamp = bpy.data.objects.new(data.name,data)
    sc.collection.objects.link(lamp)
    lamp.parent = b.anchor('SII')
    lamp.location = (.053,-.23,b.J2_Z-3.92)
    data.shadow_soft_size = 2.67
    data.cutoff_distance = 14.
    data.use_custom_distance = True
    data.color = (.34,.62,1.)
    data.cycles.max_bounces = 1
    for f in [*range(TAKE.start,43),b.frame_at(b.MAINSTAGE),TAKE[-1]]:
        t = b.T(f)
        data.energy = 850. * _mainstage(t)
        data.keyframe_insert('energy',frame=f)


def _motor_return(sc, i, a):
    # Highly local, off the first hot metre of each solid. Let the
    # broad returns in LOOK take care of the scattered plume light.
    lamp = bpy.data.lights.new('S3_Nozzle %d'%i, 'POINT')
    light = bpy.data.objects.new(lamp.name, lamp)
    sc.collection.objects.link(light)
    light.parent = b.anchor('Ring')
    r = b.SOLID_EXIT_R + .13
    light.location = (r*cos(a), r*sin(a), b.SOLID_EXIT_Z-.74)
    lamp.color = (1., .638, .347)
    lamp.shadow_soft_size = .318
    lamp.use_custom_distance = True
    lamp.cutoff_distance = 6.4
    lamp.cycles.max_bounces = 1
    end = b.frame_at(b.ULLAGE_OUT)
    for offset, flame in [(-51,1.),(-6,1.),(-4,.945),(-2,.48),(-1,.13),(0,0.)]:
        lamp.energy = (57.,55.,46.,53.)[i] * flame
        lamp.keyframe_insert('energy',frame=end+offset)


def _light(sc):
    sun = bpy.data.objects.get('BASE_LAMP_Sun')
    if sun:
        sun.data.exposure += 1.28
        # A slight warm print bias in direct daylight alone. Keep the
        # source, the timing, and the blue return off the sea intact.
        for fc in craft.curves(sun.data):
            if fc.data_path == 'color':
                for key in fc.keyframe_points:
                    key.co.y *= (1., .946, .869)[fc.array_index]
    sc.view_settings.exposure = 1.45
    _cloud_return(sc)
    _plume_return(sc)
    for i in range(4):
        motor = bpy.data.objects.get('LOOK_Ullage '+str(i))
        if motor:
            motor.data.exposure += 1.68
            motor.data.color = (1., .73, .49)
        _gain('BURST_EMIT_Ullage'+str(i),(1.84,2.33,1.60,2.20)[i])
        _motor_return(sc,i,b.MOTOR_A[i])
    for i in range(5):
        _gain('HYDRO_EMIT_Hydrogen'+str(i),(2.65,1.52,2.35,2.08,1.40)[i])
    _gain('HYDRO_EMIT_Spindle',.89)


def _wake():
    """Rebalance the existing free expansion, in the motor frame.

    Extend the thermal gradient across the pressure surface, soften its
    sharp centre, and let each of the existing convected fields break it
    on a different scale. Keep Thrust, the interface clock and all five
    independent jets. Nothing here depends on screen coordinates.
    """
    import region_hydro as h
    import region_burst as jets
    obj = b.fx('Stage')['Spindle']
    mat = obj.data.materials[0]
    nt = mat.node_tree
    # Values from the installed HYDRO field. Identify the physical
    # controls by operation and coefficient, independent of node names.
    def trim(op, slot, value, new):
        for n in nt.nodes:
            if n.type != 'MATH' or n.operation != op:
                continue
            p = n.inputs[slot]
            if not p.is_linked and abs(p.default_value-value) < 1.e-5:
                p.default_value = new

    flare = 33.
    divergence = .166
    trim('MULTIPLY', 0, h.FLARE, flare)
    trim('MULTIPLY', 0, .235, divergence)
    # Shorten the long parallel lines. The same parcels still travel
    # aft at 91 m/s, at the same rate as the widening shear lanes.
    for old,new in [(61.,39.),(25.,15.8),(31.,18.6)]:
        trim('DIVIDE', 1, old, new)
    for old,new in [(.216,.39),(.063,.12),(.062,.084),
                    (2.73,4.55),(2.21,1.74),(.096,.043),(.31,.17)]:
        trim('MULTIPLY_ADD',0,old,new)
    trim('MULTIPLY_ADD', 2, .019, .034)
    trim('MULTIPLY',0,.25,.143)
    trim('MULTIPLY',0,.31,.174)
    # Favour the outside shear layers of engines 1 and 3. Their
    # dimensionless transverse coordinate already feeds the two
    # pressure sectors. Let the empty region between them read blue.
    sector = next(n for n in nt.nodes if n.type == 'MAP_RANGE'
                  and abs(n.inputs[1].default_value-.29)<.0001)
    u = sector.inputs[0].links[0].from_socket
    t = sky._T(nt,'S3_Shear')
    density = nt.nodes['Thrust'].inputs[0]
    profile = t.ramp(t.math('ABSOLUTE', u), .10, .98, .28, 1.)
    broad = next(n for n in nt.nodes if n.label=='Compression').outputs['Fac']
    shear = t.ramp(broad, .28, .72, .41, 1.59)
    profile = t.math('MULTIPLY',profile,shear)
    t.link(t.math('MULTIPLY',density.links[0].from_socket,profile),density)
    mix = next(n for n in nt.nodes if n.type == 'MIX')
    mix.inputs['A'].default_value = (.364,.614,.94,1.)
    mix.inputs['B'].default_value = (.739,.906,1.,1.)
    h._arrange(nt)
    # Trace only the enclosing field, including room for all q < 1.33
    # along every interpolated section and between the ring vertices.
    def bound(d):
        w = h.R0 + flare*(1.-exp(-d*h.BEND)) + divergence*d*exp(-.068*d)
        return (d,1.415*w)
    h._bound(obj,[bound(d) for d in
                  (0.,3.,7.,13.,21.,31.,45.,62.,85.,112.,150.,200.,270.,360.,h.REACH)])
    # The broader, lower-contrast boundary tolerates a longer step.
    # Keep the short J-2 cores on their original fine integration.
    mat.cycles.volume_step_rate = 2.85
    for i in range(4):
        o = b.fx('Stage')['Ullage'+str(i)]
        o.data.materials[0].cycles.volume_step_rate = 6.4
        tree = o.data.materials[0].node_tree
        tint = next(n for n in tree.nodes if n.type=='MIX_RGB')
        tint.inputs[1].default_value = (.95,.826,.691,1.)
        tint.inputs[2].default_value = (1.,.698,.376,1.)
        # Reduce the distance marched through the transparent outer
        # shell. The solid streams are already extinguished by q=1.55.
        length,slope,_ = jets.ULLAGE[i]
        jets._trim_fan(o,.275,1.86*slope,length)
        for n in tree.nodes:
            if n.label=='Hot packets':
                n.inputs[3].default_value = .33
                n.inputs[4].default_value = 1.67
            if n.label=='Lanes':
                n.inputs[1].default_value = .37
                n.inputs[2].default_value = .635


def _marine_air(sc):
    """Stray light entering the bottom, sunward side of the telescope.
    Preserve the moving, world-space variations in the tracking sky.
    """
    nt = sc.world.node_tree
    sight = nt.nodes.get('Sightline')
    if sight and sight.inputs[2].is_linked:
        t = sky._T(nt, 'S3_Air')
        source = sight.inputs[2].links[0].from_socket
        coords = next(n for n in nt.nodes if n.type == 'TEX_COORD')
        # Evaluate the direction of the ray in the optics. World
        # position loses precision at the 95 km tracking distance.
        v = t.new('ShaderNodeVectorTransform', vector_type='VECTOR',
                  convert_from='WORLD', convert_to='CAMERA')
        t.link(coords.outputs['Generated'],v.inputs[0])
        x,y,_ = t.sep(v.outputs[0])
        axis = t.math('MULTIPLY_ADD', x, MM*.29/36., t.math('MULTIPLY',y,-MM*.92/20.25))
        air = t.ramp(axis,-.42,.66,0.,1.)
        # Very thin high ice over the telescope. At this magnification
        # it is out of focus. The tracker sweeps across ~46 fields of
        # it during S3. Sample in sky directions so it cannot follow
        # the gate. Resolve only the broad drift of the transmitted light.
        def view(f):
            return (b.station(b.CUT,b.T(f))-b.camera_pos('S3',f)).normalized()
        down = view(1).cross(view(70)).normalized()
        along = down.cross(view(35)).normalized()
        def angle(vec):
            return t.vmath('DOT_PRODUCT',coords.outputs['Generated'],t.vec(vec))
        patch = t.xyz(t.math('MULTIPLY',angle(along),49.),
                      t.math('MULTIPLY',angle(down),2250.),.728)
        # Rescale the existing cirrostratus field for the smaller angle
        # of view. Reuse its sample for neutral and coloured scatter.
        cirrus = next((n for n in nt.nodes if n.type=='TEX_NOISE'
                       and n.name.startswith('LOOK_') and
                       abs(n.inputs['Scale'].default_value-116.)<.01), None)
        if cirrus:
            t.link(patch,cirrus.inputs['Vector'])
            cirrus.inputs['Scale'].default_value = 1.
            cirrus.inputs['Detail'].default_value = 1.33
        else:
            cirrus = t.noise(patch,1.,1.33,.47)
        depth = cirrus.outputs['Fac']
        air = t.math('MULTIPLY',air,t.ramp(depth,.22,.78,.69,1.31))
        veil = t.vmath('SCALE',t.vec((.014,.022,.037)),scale=air)
        blue = t.vmath('MULTIPLY',source,t.vec((.83,.76,.78)))
        t.link(t.vmath('ADD',blue,veil),sight.inputs[2])
    # Use just the one shared stock. Adjust gain and its neutral offset
    # together to avoid an exposure change as the grain comes up.
    ns = sc.node_tree.nodes
    gain = ns.get('LOOK.FILM_lens_noise_gain')
    bias = ns.get('LOOK.FILM_lens_noise_one')
    if gain and bias:
        g = gain.inputs[2].default_value[0]*.040/.027
        gain.inputs[2].default_value = (g,g,g,1.)
        bias.inputs[2].default_value = (1.-g*.5,)*3+(1.,)
        ns['LOOK.FILM_lens_fall'].inputs[1].default_value = -.158
        ns['LOOK_Seeing'].inputs['X Scale'].default_value = 5.3
        ns['LOOK_Seeing'].inputs['Y Scale'].default_value = 5.85


def _chips():
    # MO_Ice locations are already ENU relative to the upper stage.
    # On Origin alone they lose the entire flight speed on frame 2.
    # Use its compensated child. Transport the loose pieces alongside
    # the coasting S-IC once the thrust of S-II starts pulling away.
    ice = bpy.data.collections.get('MO_Ice')
    carrier = bpy.data.objects.get('BASE_Carrier')
    if not ice or not carrier:
        return
    axis = b.station(1.,b.T(1))
    for o in ice.objects:
        o.parent = carrier
        o.matrix_parent_inverse.identity()
        o.scale *= 1.38
        for f in [TAKE.start, b.frame_at(b.MAINSTAGE), *range(43,TAKE.stop)]:
            o.delta_location = -4.*max(0.,b.T(f)-b.MAINSTAGE)**2*axis
            o.keyframe_insert('delta_location',frame=f)
        for fc in craft.curves(o):
            fc.extrapolation = 'LINEAR'
            for pt in fc.keyframe_points:
                pt.interpolation = 'LINEAR'


def _hardware():
    """Resolve the spray passes in the checks and annealing at the
    last blanket folds in grazing light. Use the existing wear masks."""
    for m in bpy.data.materials:
        if not m.users or not m.node_tree:
            continue
        tree = m.node_tree
        ns = tree.nodes
        bsdf = next((n for n in ns if n.type=='BSDF_PRINCIPLED'),None)
        if not bsdf:
            continue
        if m.name.startswith('BOOST_F1 blanket'):
            # A darkened foil hem beside a broad, warmer folded shoulder.
            for n in ns:
                if n.label=='F-1 blankets' and n.type=='MIX_RGB':
                    n.inputs[1].default_value = (.83,.58,.45,1.)
                    n.inputs[2].default_value = (1.36,1.182,1.03,1.)
        elif m.name in ('BOOST_Thrust skirt carbon','BOOST_Forward skirt carbon',
                        'SHELL_Roll on sheet'):
            name = 'Carbon checks' if m.name.startswith('BOOST') else 'Interstage flutes'
            spray = next((n.outputs['Fac'] for n in ns if n.label==name and
                          n.type=='TEX_NOISE'),None)
            if spray is None:
                continue
            t = sky._T(tree,'S3_Paint')
            dry = t.ramp(spray,.34,.67)
            pigment = bsdf.inputs['Base Color']
            mult = t.mix(dry,(.82,.84,.87),(1.72,1.54,1.44))
            t.link(t.vmath('MULTIPLY',pigment.links[0].from_socket,mult),pigment)
            # Break up the long even glints without losing the bright
            # hardware and the glint on the cut itself.
            coat = bsdf.inputs['Coat Roughness']
            rough = t.math('MULTIPLY_ADD',dry,.19,coat.links[0].from_socket)
            t.link(rough,coat)
            bsdf.inputs['Specular IOR Level'].default_value *= .83
    for o in b.owned('BOOST'):
        if 'BOOST_Deposit' in o:
            o['BOOST_Deposit'] = min(.98,1.23*o['BOOST_Deposit'])


def apply():
    sc = bpy.context.scene
    _extend_handles(sc)
    _optics(sc)
    _light(sc)
    _wake()
    _marine_air(sc)
    _chips()
    _hardware()
    samples = sc.cycles.samples
    filmlook.quality(sc,'medium',threshold=.025)
    # Permit early convergence in the empty sky. Keep the sample ceiling
    # unchanged for frost, the metal bands and the mixing layers.
    sc.cycles.adaptive_min_samples = 16
    sc.cycles.samples = samples
    filmlook.motion_blur(sc,shutter=.5)
    sc.frame_set(1)
