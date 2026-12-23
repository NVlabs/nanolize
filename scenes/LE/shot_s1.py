"""Five become four. Sea station S1 on a level alt-azimuth tracking head."""
import bpy
from mathutils import Vector, Matrix
import base as b
import craft
import filmlook

LENS = 9800.
# Tracking error measured at the F-1 exit plane, x right and y down.
# Pick it up in a climb, small overshoot, settle for the inboard cutoff,
# drift back onto the next long lens's crossing point.
SIGHT = (
    (-293, .465, .531),
    (-20, .413, .595),
    (  1, .443, .565),
    ( 18, .477, .528),
    ( 28, .465, .537),
    ( 51, .494, .490),
    ( 61, .487, .493),
    ( 73, .501, .467),
    ( 87, .508, .454),
    ( 96, .496, .463),
    (107, .507, .452),
    (121, .530, .431),
)


def _pin(frame):
    """C1 through observations, no stops between successive corrections."""
    for i, a in enumerate(SIGHT[:-1]):
        z = SIGHT[i+1]
        if frame <= z[0]:
            l = SIGHT[max(0, i-1)]
            r = SIGHT[min(len(SIGHT)-1, i+2)]
            d = z[0]-a[0]
            t = (frame-a[0])/d
            w = t*t*(3.-2.*t)
            def read(k):
                v0 = (z[k]-l[k])/(z[0]-l[0])
                v1 = (r[k]-a[k])/(r[0]-a[0])
                return a[k]+w*(z[k]-a[k])+d*t*(1.-t)*((1.-t)*v0-t*v1)
            return read(1), read(2)
    return SIGHT[-1][1:]


def _level(ray):
    axis = ray.normalized()
    right = axis.cross(Vector((0., 0., 1.))).normalized()
    return Matrix((right, right.cross(axis), -axis)).transposed()


def _track(cam):
    lens = cam.data
    cam.animation_data_clear()
    lens.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    lens.type = 'PERSP'
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = 36.
    lens.lens = LENS
    lens.shift_x = lens.shift_y = 0.
    lens.clip_start, lens.clip_end = 10., 1.e9
    lens.dof.focus_object = None
    for f in range(SIGHT[0][0], b.N+10):
        cam.location = b.camera_pos('S1', f)
        sight = -cam.location
        x, y = _pin(f)
        field = sight.length*lens.sensor_width/LENS
        # Change the head angle, not the gate. Shutter samples then
        # include even the small lag of the head behind the rocket.
        offset = Vector(((.5-x)*field, (y-.5)*field*9./16., 0.))
        cam.rotation_quaternion = _level(sight+_level(sight)@offset).to_quaternion()
        lens.dof.focus_distance = sight.length
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
        lens.keyframe_insert('dof.focus_distance', frame=f)
    for owner in (cam, lens):
        for fc in craft.curves(owner):
            for key in fc.keyframe_points:
                key.interpolation = 'LINEAR'
    print('S1 focus at tail', filmlook.dof(cam, 'medium', fstop=8.))


def _handles(sc):
    # Continue the small attitude change, expanding exhaust and advected
    # air through the back handle. The base has a long acquisition handle.
    owners = [sc.node_tree, sc.world.node_tree, b.anchor(),
              bpy.data.objects.get('BASE_Carrier'), bpy.data.objects.get('BASE_Origin')]
    for ob in list(b.owned('FAN')) + list(b.owned('CORE')):
        owners.append(ob)
        if ob.active_material:
            owners.append(ob.active_material.node_tree)
    for owner in owners:
        if not owner:
            continue
        for fc in craft.curves(owner):
            pts = fc.keyframe_points
            if len(pts) < 2 or pts[-1].co.x < b.N or pts[-1].co.x > b.N+1:
                continue
            x, y = pts[-1].co
            dx, dy = pts[-2].co
            if y != dy and x > dx:
                pts[-2].interpolation = pts[-1].interpolation = 'LINEAR'
                fc.extrapolation = 'LINEAR'
                fc.update()


def _mult(nt, socket, name, rgb):
    if not socket.is_linked:
        return
    n = nt.nodes.new('ShaderNodeVectorMath')
    n.name = n.label = 'S1_' + name
    n.operation = 'MULTIPLY'
    n.location = (socket.node.location.x-225, socket.node.location.y-210)
    n.inputs[1].default_value = rgb
    nt.links.new(socket.links[0].from_socket, n.inputs[0])
    nt.links.new(n.outputs[0], socket)


def _throat_return(sc):
    """Local reflection of each incandescent core inside its own exit lip.
    The large shared light continues to return the diffuse heat to the fins.
    """
    plume = b.fx('Plume')
    if not plume:
        return
    for i, power in enumerate((1680., 1370., 1540., 1490., 2260.), 1):
        jet = plume.get('Source' + str(i))
        if not jet or not jet.active_material:
            continue
        nt = jet.active_material.node_tree
        gate = nt.nodes.get('Thrust')
        if not gate:
            continue
        channel = gate.inputs[1].path_from_id('default_value')
        thrust = next((c for c in craft.curves(nt) if c.data_path == channel), None)
        if not thrust:
            continue
        name = 'S1_LAMP_Throat' + str(i)
        light = bpy.data.lights.new(name, 'POINT')
        ob = bpy.data.objects.new(name, light)
        sc.collection.objects.link(ob)
        ob.parent = jet
        ob.location = (0., 0., -2.3)
        light.color = ((1., .307, .099) if i in (1, 3) else (1., .39, .157))
        light.shadow_soft_size = 1.44
        light.cycles.max_bounces = 1
        light.use_custom_distance = True
        light.cutoff_distance = 5.6
        light.energy = power
        if i == 5:
            for f in range(71, 86):
                light.energy = power*thrust.evaluate(f)
                light.keyframe_insert('energy', frame=f)
            for fc in craft.curves(light):
                for pt in fc.keyframe_points:
                    pt.interpolation = 'LINEAR'


def _light(sc):
    # Lift the narrow sun-facing edge and keep blue sea return under it.
    sc.view_settings.exposure = 1.62
    for name, ev in [('BASE_LAMP_Sun', 1.17), ('LOOK_Base heat', -.70)]:
        lamp = bpy.data.objects.get(name)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.exposure += ev
    nt = sc.world.node_tree
    bg = nt.nodes.get('Background')
    if bg:
        _mult(nt, bg.inputs[0], 'Earth return', (.45, .50, .58))
    sky = nt.nodes.get('Sightline')
    if sky:
        _mult(nt, sky.inputs[2], 'Marine blue', (1.14, 1.21, 1.02))

    cirrus = nt.nodes.get('LOOK_017')
    if cirrus and cirrus.type == 'COMBXYZ':
        for inlet in cirrus.inputs:
            inlet.default_value *= 1.5
    glass = sc.node_tree.nodes.get('LOOK.Veil') if sc.node_tree else None
    if glass:
        glass.inputs['Strength'].default_value *= 1.10
        glass.inputs['Tint'].default_value = (1., .79, .579, 1.)
    trims = {
        'FAN_EMIT_Wake': (.59, .64, .68),
        'CORE_EMIT_Source5': (1.51, 1.20, .720),
        'CORE_EMIT_Bloom': (1.02, .775, .901)
    }
    for i in range(1, 5):
        trims['CORE_EMIT_Source'+str(i)] = (1.09, .76, .636)
    for name, rgb in trims.items():
        m = bpy.data.materials.get(name)
        if not m or not m.use_nodes:
            continue
        for node in list(m.node_tree.nodes):
            if node.type == 'EMISSION':
                _mult(m.node_tree, node.inputs[0], name, rgb)


def apply():
    sc = bpy.context.scene
    _track(sc.camera)
    _handles(sc)
    _light(sc)
    _throat_return(sc)
    samples = sc.cycles.samples
    filmlook.quality(sc, 'medium', threshold=.016)
    sc.cycles.samples = samples
    filmlook.motion_blur(sc, .5)
    sc.frame_set(1)
