"""The second sky. Four seconds outside Tern's pressure crown, local frames 1–96."""
from math import radians

import bpy
from mathutils import Quaternion, Vector

import base
import craft
import filmlook


MM = 69.0
START = Vector((-.315, 3.728, 1.545))
END = Vector((-.729, 2.525, -.863))
BOW = Vector((.107, -.162, .08))
FRAMING = Vector((.595, .502)), Vector((.401, .456))
Z = Vector((0, 0, 1))


def mirror(eye):
    """Locate the shadow's centre on the pressure pane by specular reflection."""
    c = Vector(base.PANE_APEX) - Vector((0, base.CURVE_R, 0))
    p = Vector(base.PANE_APEX)
    hole = Vector(base.HOLE)
    for _ in range(18):
        normal = ((eye - p).normalized() + (hole - p).normalized()).normalized()
        p = c + normal * base.CURVE_R
    return p


def pose(frame):
    # Come in already coasting. Cross the plane of the crown's axis
    # after mid-shot, so the plot clears the top of the ring at 48.
    t = (frame - 1) / 95
    s = t * (.57 + .43 * t * (3 - 2*t))
    bow = 4 * s * (1 - s)
    eye = START.lerp(END, s) + BOW * bow
    p = mirror(eye)

    # Pass the reflection across the gate and let it settle left of the
    # book. Retain the near right lip through the turn under the window.
    x, y = FRAMING[0].lerp(FRAMING[1], s)
    x -= (.049 - .040*s) * bow
    roll = Quaternion(Z, radians(-8 - 4*s))
    aim = (p - eye).to_track_quat('-Z', 'Y') @ roll
    ray = Vector(((x - .5)*36, (.5 - y)*20.25, -MM))
    rot = aim @ ray.rotation_difference(-Z)

    # The virtual sky lies about half a radius behind the first surface.
    # Bias the focus towards the cover and carry a little extra depth
    # while the rear plot and the cover share the frame.
    focus = (p - eye).dot(rot @ -Z) + base.CURVE_R/2 + .086 + .103*bow
    return eye, rot, focus


def camera(cam):
    cam.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    lens = cam.data
    lens.animation_data_clear()
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width, lens.lens = 36, MM
    lens.shift_x = lens.shift_y = 0.
    lens.dof.focus_object = None
    lens.dof.aperture_blades = 9
    filmlook.dof(cam, 'close', fstop=11)

    # Include one overscan frame on either end for a centred shutter.
    prev = None
    for frame in range(98):
        eye, rot, focus = pose(frame)
        cam.location = eye
        prev = rot.to_euler('XYZ', prev) if prev else rot.to_euler('XYZ')
        cam.rotation_euler = prev
        cam.keyframe_insert('location', frame=frame)
        cam.keyframe_insert('rotation_euler', frame=frame)
        lens.dof.focus_distance = focus
        lens.keyframe_insert('dof.focus_distance', frame=frame)
    for axis, strength, period, seed in [(0, .00054, 37., 29), (2, .00042, 49., 19)]:
        craft.sway(cam, 'rotation_euler', axis, strength, period, seed, frame=97)
    for block in (cam, lens):
        for curve in block.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'


def strip(scene, name, xyz, target, size, watts, rgb, spread):
    data = bpy.data.lights.new('S4_' + name, 'AREA')
    lamp = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(lamp)
    lamp.location = xyz
    lamp.rotation_euler = (Vector(target) - lamp.location).to_track_quat('-Z', 'Y').to_euler()
    data.shape = 'RECTANGLE'
    data.size, data.size_y = size
    data.energy = watts
    data.color = rgb
    data.spread = radians(spread)
    data.cycles.max_bounces = 1
    return lamp


def reading_hood(scene):
    # The outboard instrument light has a lip facing the glass. Its light
    # falls across the binding as the log drifts away from the window.
    lamp = strip(scene, 'Reading hood', (-.426, .093, .27), (-.223, -.189, .001),
                 (.082, .021), .070, (1., .767, .483), 36.)
    lamp.data.use_nodes = True
    tree = lamp.data.node_tree
    emit = next((n for n in tree.nodes if n.type == 'EMISSION'), None)
    if emit is None:
        return
    incoming = tree.nodes.new('ShaderNodeNewGeometry')
    split = tree.nodes.new('ShaderNodeSeparateXYZ')
    cosine = tree.nodes.new('ShaderNodeMath')
    cosine.operation = 'ABSOLUTE'
    shade = tree.nodes.new('ShaderNodeMapRange')
    shade.interpolation_type = 'SMOOTHSTEP'
    for i, node in enumerate((shade, cosine, split, incoming), 1):
        node.location = (emit.location.x - i*220, emit.location.y)
    tree.links.new(incoming.outputs['Incoming'], split.inputs[0])
    tree.links.new(split.outputs['Y'], cosine.inputs[0])
    tree.links.new(cosine.outputs[0], shade.inputs[0])
    for i, q in enumerate((.548, .618, 0., 1.), 1):
        shade.inputs[i].default_value = q
    tree.links.new(shade.outputs[0], emit.inputs['Strength'])


def lights(scene):
    scene.view_settings.exposure = .535
    if base.KEY:
        base.KEY.data.energy = 2.67
    base.BH['nodes']['strength'].outputs[0].default_value = 4.37
    for name, stops in (('RACK_LAMP_Recorder', .63), ('LOOK_Correlator', .72)):
        obj = bpy.data.objects.get(name)
        if obj and obj.type == 'LIGHT':
            obj.data.exposure += stops

    # Cabin-side recesses on the crown, then the grip and the scope.
    strip(scene, 'Log strip', (-.532, .432, .26), base.BOOK,
          (.24, .038), .105, (1., .623, .337), 63.)
    strip(scene, 'Scope spill', (.55, .42, .26), base.BULB,
          (.17, .047), .94, (.475, .787, 1.), 50.)
    strip(scene, 'Grip', (-.46, -.07, -.28), base.BOOK,
          (.078, .018), .238, (1., .467, .151), 70.)
    strip(scene, 'Blue spill', (.51, -.26, .008), (.22, -.12, .095),
          (.113, .056), .55, (.319, .673, 1.), 75.)
    # Broad return from the pale shelf under the display. Bring out
    # the inner flange as the reflection climbs off the recorder bank.
    strip(scene, 'Desk bounce', (-.39, -.53, -.145), (.48, -1.28, .021),
          (.61, .28), 2.49, (1., .673, .32), 159.)
    strip(scene, 'Recorder hood', (-.448, -.685, .397), (-.475, -1.29, -.187),
          (.241, .041), 1.08, (1., .44, .16), 76.)
    reading_hood(scene)


def stock_curves(name, path):
    ob = bpy.data.objects.get(name)
    if not ob or not ob.animation_data or not ob.animation_data.action or ob.constraints:
        return []
    curves = ob.animation_data.action.fcurves
    if any(fc.modifiers for fc in curves):
        return []
    return [fc for fc in curves if fc.data_path == path]


def settle():
    # Same eight degrees and gear ratio. Bring the opening forward while
    # the armoured crescent is still visible. Leave revised actions alone.
    lid = stock_curves('DOME_07_armoured_lid', 'rotation_euler')
    index = stock_curves('DOME_07_shutter_index', 'rotation_euler')
    curves = lid + index
    if not lid or (not index and bpy.data.objects.get('DOME_07_shutter_index')):
        return
    if any([k.co.x for k in fc.keyframe_points] != [-9, 1, 27, 54, 73, 81, 89]
           for fc in curves):
        return
    for fc in curves:
        for k in fc.keyframe_points:
            k.co.x = 1 + (k.co.x - 1) * .56
        fc.update()


def coast():
    # Let the loose pouch roll down through the left wing. The last few
    # centimetres bring it back to the cabin take with matching velocity.
    curves = stock_curves('LOG_Squeeze bulb', 'location')
    if len(curves) != 3 or any([k.co.x for k in fc.keyframe_points] != [1, 252]
                               for fc in curves):
        return
    for fc in curves:
        if fc.array_index == 1:
            continue
        a, b = [tuple(k.co) for k in fc.keyframe_points]
        h = (.052, 0., .144)[fc.array_index]
        vel = (b[1] - a[1]) / (b[0] - a[0])
        slope = vel - h/84.
        end = fc.evaluate(96.)
        fc.keyframe_points.insert(96., end)
        fc.keyframe_points.insert(74., end - 22*vel + 11*h/84.)
        fc.keyframe_points[0].co.y = a[1] + h
        for k, m in zip(fc.keyframe_points, (slope, slope, vel, vel)):
            k.interpolation = 'BEZIER'
            k.handle_left_type = k.handle_right_type = 'FREE'
            k.handle_left = (k.co.x - 22/3, k.co.y - m*22/3)
            k.handle_right = (k.co.x + 22/3, k.co.y + m*22/3)
        fc.update()


def roll_bulb():
    # Let the silver shoulder catch the monitor sooner, then match
    # both the angle and the angular velocity at the cut.
    for fc in stock_curves('LOG_Squeeze bulb', 'rotation_euler'):
        if fc.array_index != 0 or len(fc.keyframe_points) != 2:
            continue
        start = fc.evaluate(1.)
        end = fc.evaluate(96.)
        speed = (end-start)/95.
        fc.keyframe_points.insert(96., end)
        for k, shift, slope in zip(fc.keyframe_points, (-.41,0.,0.), (speed+.005,speed,speed)):
            k.co.y += shift
            k.interpolation = 'BEZIER'
            k.handle_left_type = k.handle_right_type = 'FREE'
            k.handle_left = (k.co.x - 22., k.co.y - slope*22.)
            k.handle_right = (k.co.x + 22., k.co.y + slope*22.)
        fc.update()


def solar_filter():
    """Rotate the graduated solar coating to uncover the observation sector.

    One equivalent thin optic as in GLASS. In the clear sector the
    transmission is unity so only the stack edges and surface marks
    need geometry. Feather the density to zero before the cut line.
    """
    import bmesh
    pane = bpy.data.objects['GLASS_07_Pressure crown']
    me = pane.data
    bm = bmesh.new()
    bm.from_mesh(me)
    edge = -.288
    bmesh.ops.bisect_plane(bm, geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
        plane_co=(edge,0,0), plane_no=(1,0,0), clear_inner=True)
    bm.to_mesh(me)
    bm.free()
    me.update()
    density = me.attributes.new('S4_density', 'FLOAT', 'POINT')
    for v in me.vertices:
        u = min(1.,max(0.,(v.co.x-edge)/.109))
        density.data[v.index].value = u*u*(3.-2.*u)
    # The cover of the rotating filter has an aspheric polish. Increase
    # the slope toward its seat, leaving the centre nearly spherical.
    # Evaluate the derivative on the mesh, then correct the analytic
    # normal so the first and second return use the same tangent.
    from math import sin
    slope = me.attributes.new('S4_slope', 'FLOAT_VECTOR', 'POINT')
    r4 = base.CLEAR_R**4
    sag = .0185
    for v in me.vertices:
        x, y, z = v.co
        r2 = x*x + z*z
        h = sag*(1 - r2*r2/r4)
        v.co.y += h
        a = (y-base.PANE_APEX[1]+base.CURVE_R)*4*sag*r2/r4
        slope.data[v.index].vector = (a*x+.00034*sin(71*x+39*z), -h, a*z+.00049*sin(37*x-43*z))
    me.update()
    nt = me.materials[0].node_tree
    dv = nt.nodes.new('ShaderNodeAttribute')
    dv.attribute_name = 'S4_slope'
    dv.location = (-1660,-570)
    add = nt.nodes.new('ShaderNodeVectorMath')
    add.operation = 'ADD'
    nt.links.new(nt.nodes['Centre to surface'].outputs[0], add.inputs[0])
    basis = nt.nodes.new('ShaderNodeVectorTransform')
    basis.location = (-1450,-569)
    add.location = (-1180,-739)
    basis.vector_type = 'VECTOR'
    basis.convert_from, basis.convert_to = 'OBJECT', 'WORLD'
    nt.links.new(dv.outputs['Vector'], basis.inputs[0])
    nt.links.new(basis.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], nt.nodes['Incident hemisphere'].inputs[0])
    attr = nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name = 'S4_density'
    attr.location = (410, 745)
    clear = nt.nodes.new('ShaderNodeBsdfTransparent')
    clear.location = (380,520)
    out = nt.nodes['Plate']
    out.location = (940, 350)
    mix = nt.nodes.new('ShaderNodeMixShader')
    mix.location = (675, 360)
    nt.links.new(attr.outputs['Fac'], mix.inputs[0])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(nt.nodes['Coated optical plate'].outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    # Resolve the colder second return in the outer ply.
    pane['GLASS_wedge_rad'] = radians(.48)
    nt.nodes['Pressure ply wedge'].inputs['Angle'].default_value = pane['GLASS_wedge_rad']
    nt.nodes['Secondary share'].inputs[2].default_value = .365
    nt.nodes['Secondary return'].inputs['Roughness'].default_value = .017
    # Keep the two witness marks apart as the filter runs down.
    datum = bpy.data.objects.get('GLASS_07_Registration 1')
    if datum:
        datum.parent = pane
    for f,a in ((-8,-57),(1,-53),(23,-23),(52,16),(68,18),(100,6)):
        pane.rotation_euler.y = radians(a)
        pane.keyframe_insert('rotation_euler',index=1,frame=f)


def cassettes():
    for code, stock, rgb in (('024','bone',(.70,.57,.339)),('026','reed',(.527,.173,.087)),
                             ('029','linen',(.336,.428,.162)),('034','linen',(.59,.606,.383))):
        ob = bpy.data.objects['RACK_Run_'+code]
        slot = ob.material_slots['RACK_'+stock]
        m = slot.material.copy()
        m.name = 'S4_stock_'+code
        slot.material = m
        dye = next(n for n in m.node_tree.nodes if n.type == 'HUE_SAT')
        dye.inputs['Color'].links[0].from_socket.default_value = (*rgb,1.)
    for m in bpy.data.materials:
        if m.name.startswith('RACK_EMIT_ready'):
            bs = craft.principled(m)
            bs.inputs['Emission Color'].default_value = (.222, 3.25, 1.16, 1.)


def apply():
    scene = bpy.context.scene
    filmlook.quality(scene, 'close')
    filmlook.motion_blur(scene, shutter=.16)
    lights(scene)
    camera(scene.camera)
    solar_filter()
    cassettes()
    settle()
    coast()
    roll_bulb()
    scene.frame_set(scene.frame_start)
