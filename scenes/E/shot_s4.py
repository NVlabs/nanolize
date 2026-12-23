"""Behind the curve. Bar 35, one bolted mounting across the two epochs."""
import bpy
import bmesh
from mathutils import Vector, Quaternion
from math import exp, log2, radians

import base
import filmlook


# Millimetres relative to the centre of the middle pressure pane.
EYE = (73., -222., -57.)
AIM = (42., 0., -64.5)
STOP = 76.
NEAR = .158
FAR = 21.


def _mount(cam):
    cam.animation_data_clear()
    data = cam.data
    data.animation_data_clear()
    cam.location = Vector(EYE) * .001
    direction = (Vector(AIM) - Vector(EYE)).normalized()
    cam.rotation_mode = 'XYZ'
    cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width, data.lens = base.GATE, base.LENS
    data.clip_start, data.clip_end = .004, 1.e9
    for f in (-8, 79):
        for prop in ('location','rotation_euler'):
            cam.keyframe_insert(prop, frame=f)
        data.keyframe_insert('lens', frame=f)
    dof = data.dof
    # Keep the deep stop used for the cabin. Start just behind the face
    # of the screw for the spring cover. Ease in dioptres to beat two.
    dof.use_dof = True
    dof.focus_object = None
    dof.aperture_blades = 8
    dof.aperture_fstop = STOP
    for f in (-8, *range(-2, 19), 79):
        t = min(1., max(0., (f+2.)/20.))
        t = t*t*t*(10. + t*(-15.+6.*t))
        dof.focus_distance = 1. / ((1.-t)/NEAR + t/FAR)
        dof.keyframe_insert('focus_distance',frame=f)
    base.interp(data, ('dof.focus_distance',))


def _bounce(receivers, name, pos, aim, power, size, color, tilt, spread):
    """Small pools of light reflected by the interior finish."""
    data = bpy.data.lights.new('S4_LAMP_' + name, 'AREA')
    data.energy = power
    data.shape = 'RECTANGLE'
    data.size, data.size_y = size
    data.spread = radians(spread)
    data.color = color
    data.cycles.max_bounces = 1
    ob = bpy.data.objects.new(data.name, data)
    base.group('S4').objects.link(ob)
    ob.location = pos
    ray = Vector(aim) - ob.location
    twist = Quaternion((0., 0., 1.), radians(tilt))
    ob.rotation_euler = (ray.to_track_quat('-Z', 'Y') @ twist).to_euler()
    if receivers:
        ob.light_linking.receiver_collection = receivers
    return ob


def _liner(receivers):
    # A sliver of the lit upper liner seen in the far rolled foil.
    ob = _bounce(receivers, 'Liner return', (-.135, -.296, .132),
                 (.083, .026, -.075), .00137, (.114, .024),
                 (.75, .88, 1.), 38., 17.)
    # Light on the far liner moves with the view outside. Use the same
    # 85 cm throw as the louvre. No disturbance at the distance cut.
    for f in (-8, 35.5, 79):
        dx = .85 * (base.roll(f, 35.5) @ Vector((0., 1., 0.))).x
        ob.location.x = -.135 + dx
        ob.keyframe_insert('location', index=0, frame=f)
    base.interp(ob, ('location',))


def _light(scene):
    # Keep the louvre in place. Carry the grazing amber across the socket.
    receivers = bpy.data.collections.get('FINISH_CabinReceivers')
    for name, trim in (('Spill',1.15), ('Backwall',1.62), ('Couch',1.63),
                       ('Enamel',1.25), ('Liner',1.16)):
        ob = bpy.data.objects.get('LOOK_'+name)
        if ob is None or ob.type != 'LIGHT':
            continue
        if receivers and ob.light_linking.receiver_collection is None:
            ob.light_linking.receiver_collection = receivers
        ob.data.exposure += log2(trim)
    _liner(receivers)
    # Catch the inside of the seats under the left cusp of the Moon.
    _bounce(receivers, 'Enamel return', (.145, -.238, .098),
            (-.071, .026, -.083), .0087, (.132, .043),
            (.67, .79, 1.), 38., 33.)
    scene.view_settings.exposure += .1
    slit = bpy.data.materials.get('ECHO_EMIT_Slit')
    if slit and slit.node_tree:
        for node in slit.node_tree.nodes:
            if node.type == 'EMISSION' and not node.inputs['Strength'].is_linked:
                socket = node.inputs['Strength']
                strength = socket.default_value
                # Under the same passing shade as the right socket.
                for f, value in ((-8,1.06),(15,1.47),(32,1.35),(53,.57),(79,.21)):
                    socket.default_value = strength*value
                    socket.keyframe_insert('default_value',frame=f)


def _louvre():
    """Let the passing slit read as the brightest part of its return,
    with just the thin worked edges of the rolled shade either side."""
    for ob in bpy.data.collections['ECHO'].objects:
        if not ob.name.endswith('.M45'): continue
        k = 3.7 if 'Screened slit' in ob.name else .34
        if 'Retaining spring' in ob.name: k = .23
        for name in ('ECHO_Spill','ECHO_Rake'):
            for datum in ob.data.attributes[name].data:
                datum.vector *= k
        ob['ECHO_phase_mm'] -= .85
    for mat in bpy.data.materials:
        if mat.name.startswith('GLASS_Port.Fused silica'):
            mat.node_tree.nodes['GLASS_Clean polish'].inputs[0].default_value *= .72


def _slit():
    # Short louvre blades in front of the frosted diffuser. Keep the
    # moving illumination on the existing surveyed coordinates of the rail.
    panel=bpy.data.objects['ECHO_Housing.Screened slit.M45'].data
    peak=panel.attributes['ECHO_Rake'].data
    rest=panel.attributes['ECHO_Spill'].data
    for i,v in enumerate(panel.vertices):
        x,_,z=v.co*1000.
        light = exp(-((x-.65)/2.72)**4 - ((z-.9)/28.)**4)
        for h,w in ((-17.,1.04),(-7.7,1.22),(2.4,1.26),(12.,1.),(21.9,1.28)):
            light *= 1. - .995*exp(-((z-h+.04*x)/w)**4)
        warm = Vector((1.,.44,.15))*light
        peak[i].vector = warm*(1.87+.16*peak[i].vector[0])
        rest[i].vector = warm*.061
    for mat in bpy.data.materials:
        if mat.name.startswith('GLASS_Port.Fused silica 1'):
            m = mat.node_tree
            clean = m.nodes['GLASS_Clean polish']
            source = m.nodes['GLASS_Polish']
            damp = m.nodes.new('ShaderNodeMath')
            damp.operation='MULTIPLY'
            damp.inputs[1].default_value=.36
            m.links.new(source.outputs['Fac'],damp.inputs[0])
            polish = m.nodes.get('GLASS_Film matte')
            m.links.new(damp.outputs[0],polish.inputs[2] if polish else clean.inputs[1])


def _earthlight():
    """Very weak return on the Earth-facing side of the 45-degree Moon.
    Use lunar coordinates to keep the daylight and earthlight registered.
    Once round the limb we lose this blue entirely."""
    mat = bpy.data.objects['MOON_M45.Relief'].data.materials[0]
    mat.cycles.emission_sampling = 'NONE'
    tree = mat.node_tree
    n, link = tree.nodes, tree.links.new
    p = next(k for k in n if k.type=='BSDF_PRINCIPLED')
    tex = next(k for k in n if k.type=='TEX_ENVIRONMENT')
    col = n.new('ShaderNodeVectorMath')
    col.operation = 'MULTIPLY'
    col.inputs[1].default_value = (.0079,.0091,.0107)
    link(tex.outputs['Color'],col.inputs[0])
    link(col.outputs[0],p.inputs['Emission Color'])
    radial = n.new('ShaderNodeVectorMath')
    radial.operation = 'NORMALIZE'
    link(next(k for k in n if k.type=='TEX_COORD').outputs['Object'],radial.inputs[0])
    cosine = n.new('ShaderNodeVectorMath')
    cosine.operation = 'DOT_PRODUCT'
    cosine.inputs[1].default_value = (1.,0.,0.)
    link(radial.outputs[0],cosine.inputs[0])
    horizon = n.new('ShaderNodeMath')
    horizon.operation = 'MAXIMUM'
    horizon.inputs[1].default_value = 0.
    link(cosine.outputs[1],horizon.inputs[0])
    link(horizon.outputs[0],p.inputs['Emission Strength'])


def _night():
    """Inside the deep lunar shadow the only light reaching us comes
    from Earth. Exclude whole faces safely beyond the solar terminator
    from the expensive daylight evaluation. Keep the relief and its
    occlusion. The Sun is locked to both meshes over their travels."""
    import numpy as np
    for key in ('M45','M98'):
        body = bpy.data.objects['MOON_'+key+'.Relief']
        mesh = body.data
        rock = mesh.materials[0]
        if key == 'M45':
            shade = rock.copy()
            nodes = shade.node_tree.nodes
            p = next(k for k in nodes if k.type=='BSDF_PRINCIPLED')
            dest = next(k for k in nodes if k.type=='OUTPUT_MATERIAL')
            em = nodes.new('ShaderNodeEmission')
            link = shade.node_tree.links.new
            link(p.inputs['Emission Color'].links[0].from_socket,em.inputs['Color'])
            link(p.inputs['Emission Strength'].links[0].from_socket,em.inputs['Strength'])
            link(em.outputs[0],dest.inputs['Surface'])
            shade.node_tree.animation_data_clear()
            while True:
                drop = [n for n in nodes if n!=dest and not any(s.is_linked for s in n.outputs)]
                if not drop: break
                for n in drop: nodes.remove(n)
        else:
            shade = bpy.data.materials.new('MOON_EMIT_'+key+'.Night')
            shade.use_nodes = True
            nodes = shade.node_tree.nodes
            dest = nodes['Material Output']
            em = nodes.new('ShaderNodeEmission')
            em.inputs[1].default_value = 0.
            shade.node_tree.links.new(em.outputs[0],dest.inputs[0])
        shade.name = 'MOON_EMIT_'+key+'.Night'
        shade.cycles.emission_sampling='NONE'
        mesh.materials.append(shade)
        axis = body.rotation_quaternion.inverted() @ Vector(base.SUN[key])
        xyz = np.empty(len(mesh.vertices)*3,np.float32)
        mesh.vertices.foreach_get('co',xyz)
        cos = (xyz.reshape(-1,3) @ np.array(axis,np.float32))/base.MOON_R
        ids = np.empty(len(mesh.loops),np.int32)
        mesh.loops.foreach_get('vertex_index',ids)
        starts = np.empty(len(mesh.polygons),np.int32)
        mesh.polygons.foreach_get('loop_start',starts)
        night = np.maximum.reduceat(cos[ids],starts)<-.085
        mesh.polygons.foreach_set('material_index',night.astype(np.int32))
        mesh.update()


def _finish():
    # Warmer blacking on the spring shield, cold worn aluminium below.
    # Retain the existing press marks, polish maps and thicknesses.
    for part, rgb in (('Blackened spring shield',(1.16, .97, .83)),
                      ('Worn lip',(.90, 1.04, 1.09)),
                      ('Socket steel',(.93, .99, 1.07))):
        nodes = bpy.data.materials['RIM_Port.'+part].node_tree.nodes
        socket = nodes['Principled BSDF'].inputs['Base Color']
        tint = socket.links[0].from_node.inputs[0]
        tint.default_value = tuple(u*v for u,v in zip(tint.default_value,rgb))


def _clear_field():
    """Factor straight transmission into the exterior in the clear field.

    At this one fixed eye the left/central flats see black on reflection.
    Keep all three pieces of silica in the secondary ray paths. Trace full
    primary paths over the rolled edges, marks and reflected cabin fittings.
    The clear field has no displacement, so the three passes there reduce
    to a tinted filter at the lunar surface. This also avoids a source of
    noise and shimmer where a dark reflection meets a bright crater lip.
    """
    panes = [bpy.data.objects['GLASS_Port.Pane %d' % i] for i in (1,2,3)]
    transmission = Vector((1.,1.,1.))
    for ob in panes:
        nodes = ob.data.materials[0].node_tree.nodes
        ior = next(n for n in nodes if n.type=='FRESNEL').inputs[0].default_value
        tint = next(n for n in nodes if n.type=='BSDF_TRANSPARENT').inputs[0]
        transmission *= 1.-((ior-1.)/(ior+1.))**2
        for i in range(3):
            transmission[i] *= tint.default_value[i]
        # Split only untouched triangles. Keep the original source mesh
        # attributes and seats. The reflected backwall starts at x > 74 mm.
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        for f in bm.faces:
            f.tag = f.material_index == 0 and all(
                v.co.x < .066 and v.co.x**2 + v.co.z**2 < .109**2 for v in f.verts)
        field = ob.copy()
        field.data = ob.data.copy()
        field.name = ob.name + ' clear field'
        field.visible_camera = False
        ob.users_collection[0].objects.link(field)
        for obj, keep in ((field, True),(ob, False)):
            part = bm.copy()
            discard = [f for f in part.faces if f.tag != keep]
            bmesh.ops.delete(part, geom=discard, context='FACES')
            part.to_mesh(obj.data)
            part.free()
            obj.data.update()
        bm.free()

    for key in ('M45','M98'):
        surface = bpy.data.objects['MOON_'+key+'.Relief']
        tree = surface.data.materials[0].node_tree
        p = next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
        base_color = p.inputs['Base Color']
        rock = base_color.links[0].from_socket
        # Normal incidence transmission through the whole stack. At the
        # edge use the mean remaining optical loss for partial crossings.
        path = tree.nodes.new('ShaderNodeLightPath')
        weight = tree.nodes.new('ShaderNodeMapRange')
        weight.inputs[2].default_value = 3.
        weight.inputs[3].default_value = 1.
        weight.inputs[4].default_value = 0.
        tree.links.new(path.outputs['Transparent Depth'],weight.inputs[0])
        filt = tree.nodes.new('ShaderNodeMixRGB')
        filt.label = 'Silica transmission in the clear field'
        filt.blend_type = 'MULTIPLY'
        filt.inputs[2].default_value = (*transmission, 1.)
        tree.links.new(weight.outputs[0],filt.inputs[0])
        tree.links.new(rock,filt.inputs[1])
        tree.links.new(filt.outputs[0],base_color)
    marks = bpy.data.materials['GLASS_Port.Fused silica 1.Handled'].node_tree.nodes
    marks['GLASS_Haze'].inputs[1].default_value = .072
    marks['GLASS_Film matte'].inputs[1].default_value = .022
    marks['GLASS_Transfer'].inputs[1].default_value = .55
    marks['GLASS_Cut'].inputs[1].default_value = .95


def _handles():
    # Let the existing roll continue into both handles. Keep the hard
    # visibility cut intact. The Sun's changing angle is in the shader too.
    bodies = [bpy.data.objects.get('BASE_LAMP_Sun')]
    for ob in bpy.data.objects:
        if ob.name.startswith(('MOON_M45.', 'MOON_M98.', 'MO1_')):
            bodies.append(ob)
    for mat in bpy.data.materials:
        if mat.node_tree and mat.name.startswith(('MOON_M45.', 'MOON_M98.', 'ECHO_EMIT_')):
            bodies.append(mat.node_tree)
    for ob in bodies:
        if not (ob and ob.animation_data and ob.animation_data.action):
            continue
        for curve in ob.animation_data.action.fcurves:
            if curve.data_path in ('location','rotation_quaternion'):
                curve.extrapolation = 'LINEAR'
            elif 'default_value' in curve.data_path and all(
                    pt.interpolation == 'LINEAR' for pt in curve.keyframe_points):
                curve.extrapolation = 'LINEAR'


def _horizons():
    """Reconstruct the two sightlines. Keep the Sun locked to the relief.

    The choice of subobserver point changes how much of the lit ground
    clears the tangent. Do this on the true sphere, keeping the solar
    angles on the slopes and the shadow survey intact. No range tween.
    """
    lamp = bpy.data.objects['BASE_LAMP_Sun']
    for key, elev, az, phase in (
            ('M45',(-1.55, .80),(-.75, .48),(3.5,7.)),
            ('M98',(-3.5,-.55),(3.6,.6),(-2.,.6))):
        root = bpy.data.objects['MOON_'+key+'.Moon']
        surface = bpy.data.objects['MOON_'+key+'.Relief']
        tree = surface.data.materials[0].node_tree
        incidence = next(n.inputs[1] for n in tree.nodes if n.type=='VECT_MATH'
                         and n.operation=='DOT_PRODUCT' and not n.inputs[1].is_linked)
        d, s = Vector(base.DIR[key]), Vector(base.SUN[key])
        right = d.cross(s).normalized()
        # Each return has its own independent geometry. Keep half a shutter
        # of smooth transform either side of the edit on both sets of rock.
        surface.cycles.use_motion_blur = True
        surface.cycles.use_deform_motion = False
        f0, f1 = base.SPAN[key]
        for f in range(f0-9, f1+10):
            t = (f-f0)/(f1-f0)
            def angle(pair):
                return radians(pair[0] + (pair[1]-pair[0])*t)
            pitch = Quaternion((1.,0.,0.),angle(elev))
            yaw = Quaternion((0.,0.,1.),-angle(az))
            att = base.roll(f,base.MID[key]) @ pitch @ yaw
            q = att @ Quaternion(right,angle(phase))
            root.location = att @ d * base.RANGE[key]
            root.rotation_quaternion = q
            root.keyframe_insert('location',frame=f)
            root.keyframe_insert('rotation_quaternion',frame=f)
            if (key == 'M45') == (f < 36):
                lamp.rotation_quaternion = q @ s.to_track_quat('Z','Y')
                lamp.keyframe_insert('rotation_quaternion',frame=f)
            incidence.default_value = q @ s
            incidence.keyframe_insert('default_value',frame=f)
        base.interp(root,('location','rotation_quaternion'))
        base.interp(tree,(incidence.path_from_id('default_value'),))
    base.interp(lamp, ('rotation_quaternion',))
    for curve in lamp.animation_data.action.fcurves:
        for k in curve.keyframe_points:
            if k.co.x == 35: k.interpolation = 'CONSTANT'


def apply():
    scene = bpy.context.scene
    _mount(scene.camera)
    _light(scene)
    _clear_field()
    _louvre()
    _slit()
    _earthlight()
    _night()
    _finish()
    _horizons()
    _handles()
    samples = scene.cycles.samples
    filmlook.quality(scene, 'close', threshold=.019)
    scene.cycles.samples = samples
    # Keep one diffuse cabin return. The other paths resolve the pane ghosts.
    scene.cycles.diffuse_bounces = 1
    filmlook.motion_blur(scene, shutter=.5)
    scene.frame_set(scene.frame_current)
