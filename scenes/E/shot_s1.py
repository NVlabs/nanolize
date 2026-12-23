"""Bar 31. Let the blue curve fall away above a fixed, pale witness mark."""
import bpy
import bmesh
import numpy as np
from mathutils import Vector
import base
import filmlook


# Millimetres from the centre of the pressure window. The lens is bolted
# to the cabin. Only the focus ring turns, through the second beat.
EYE = (57., -455., -70.)
AIM = (33., 0., -67.)
STOP = 45.
NEAR = .365
HEAD, TAIL = -9, 80


def _mount(cam):
    lens = cam.data
    cam.constraints.clear()
    cam.animation_data_clear()
    lens.animation_data_clear()
    cam.location = Vector(EYE) * .001
    cam.rotation_mode = 'XYZ'
    cam.rotation_euler = (Vector(AIM) - Vector(EYE)).to_track_quat('-Z', 'Y').to_euler()
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = base.GATE
    lens.lens = base.LENS
    lens.clip_start, lens.clip_end = .004, 1.e9
    for f in (HEAD, TAIL):
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        lens.keyframe_insert('lens', frame=f)

    dof = lens.dof
    dof.focus_object = None
    dof.aperture_blades = 8
    dof.focus_distance = NEAR
    filmlook.dof(cam, 'medium')
    # Use a deep stop like the other hatch setups. At the helper's usual
    # f/8 limit the witness and the sockets would dissolve at sky focus.
    dof.aperture_fstop = STOP
    for f in range(HEAD, TAIL + 1):
        t = min(1., max(0., (f - 1) / 18.))
        ease = t*t*(3. - 2.*t)
        # Ease in dioptres. A slight continuing turn keeps the last part
        # of the pull smooth, through both ends of the edit.
        power = (1. - ease) / NEAR + ease / 4.8 - .0007*(f - 18)
        dof.focus_distance = 1. / power
        dof.keyframe_insert('focus_distance', frame=f)
    base.interp(lens, ('dof.focus_distance',))


def _return(name, origin, toward, energy, size, tint, spread, receivers):
    light = base.area('S1_LAMP_' + name, origin, toward, energy, size, tint)
    light.data.spread = spread
    light.data.cycles.max_bounces = 1
    if receivers:
        light.light_linking.receiver_collection = receivers
    return light


def _cabin():
    # The look replaces the two original lamp objects. Reuse the assembly's
    # receiver list to avoid sampling cabin sources on a distant planet.
    receivers = bpy.data.collections.get('FINISH_CabinReceivers')
    for name, scale in [('Spill', 1.01), ('Couch', 1.18), ('Liner', 1.),
                        ('Backwall', 1.1), ('Enamel', 1.47)]:
        lamp = bpy.data.objects.get('LOOK_' + name)
        if lamp is None or lamp.type != 'LIGHT':
            continue
        if receivers and lamp.light_linking.receiver_collection is None:
            lamp.light_linking.receiver_collection = receivers
        lamp.data.energy *= scale

    # A soft patch of Earthlight moves across the lining at the 0.3 deg/s
    # roll rate, about 4 mm per glance. It loses most of the cool light
    # when the illuminated solid angle shrinks on frame 36.
    bounce = _return('LowerLiner', (.170, -.247, -.051), (-.094, .028, -.066),
                     .031, (.049, .035), (.60, .735, 1.), .49, receivers)
    for f, energy in [(HEAD, .031), (35, .031), (36, .010), (TAIL, .010)]:
        motion = base.roll(f, 35.5) @ Vector((0., .64, 0.))
        bounce.delta_location.x = motion.x
        bounce.keyframe_insert('delta_location', frame=f, index=0)
        bounce.data.energy = energy
        bounce.data.keyframe_insert('energy', frame=f)
    base.interp(bounce, ('delta_location',))
    base.interp(bounce.data, ('energy',), 'CONSTANT')

    # A strip of enamel next to the screened lamp returns a trace of
    # tungsten to the shoulder of the handle and the turned collar.
    _return('Latch', (.158, -.307, -.136), (.193, -.062, -.073),
            .0038, (.062, .022), (1., .789, .60), .52, receivers)

    # Trim the source behind the camera. Each pane still forms its own
    # return at the true depth and the screw keeps its separate glint.
    echo = bpy.data.materials.get('ECHO_EMIT_Slit')
    if echo:
        from look import _level, SLIT
        _level(echo, 2.0 * SLIT)

    # Light caught by abraded silica in the last finger-width of glass.
    worn = bpy.data.materials.get('GLASS_Port.Fused silica 1.Handled')
    if worn:
        nodes = worn.node_tree.nodes
        nodes['GLASS_Haze'].inputs[1].default_value = .388
        nodes['GLASS_Cut'].inputs[1].default_value = .96
        nodes['GLASS_Walls of graze'].inputs[0].default_value = .56


def _clear_field():
    """Trace the three specular returns only where there is something to see.

    On the unmarked left side of the glass the reflected field is black.
    Integrate straight-through attenuation there on the first exterior
    surface. Keep the physical panes for all secondary rays, and trace the
    bevels, scatter and the lamp side at their individual depths as before.
    """
    from region_earth import _Field
    panes = [bpy.data.objects.get('GLASS_Port.Pane %d' % i) for i in (1,2,3)]
    air = [bpy.data.objects.get('EARTH_' + k + '.Air') for k in ('E23','E8')]
    if not all(panes + air):
        return

    # Nest the clear fields from cabin to outside. Normal-incidence
    # transmission varies by less than .001 over these sight lines.
    through = [np.ones(3)]
    for i, pane in enumerate(panes):
        nodes = pane.data.materials[0].node_tree.nodes
        eta = next(n for n in nodes if n.type == 'FRESNEL').inputs[0].default_value
        tint = next(n for n in nodes if n.type == 'BSDF_TRANSPARENT').inputs[0]
        through.append(through[-1] * tint.default_value[:3] * (1.-((eta-1)/(eta+1))**2))
        bm = bmesh.new()
        bm.from_mesh(pane.data)
        def clear(v):
            x, y, z = v.co
            return x < .053 - .009*i and x*x + z*z < .112**2
        for face in bm.faces:
            face.tag = face.material_index == 0 and all(clear(v) for v in face.verts)
        secondary = pane.copy()
        secondary.name = pane.name + '.Clear'
        secondary.data = pane.data.copy()
        secondary.visible_camera = False
        for col in pane.users_collection:
            col.objects.link(secondary)
        rest = bm.copy()
        for part, ob, remove in ((bm, pane, True), (rest, secondary, False)):
            bmesh.ops.delete(part, geom=[f for f in part.faces if f.tag == remove],
                             context='FACES')
            part.to_mesh(ob.data)
            part.free()
            ob.data.update()

    for obj in air:
        s = _Field(obj)
        rays = s.node('LightPath')
        depth = rays.outputs['Transparent Depth']
        rgb = (1., 1., 1., 1.)
        for i in range(1,4):
            rgb = s.mix(s.math('LESS_THAN', depth, 3.5-i), rgb, (*through[i],1.))
        gain = s.mix(rays.outputs['Is Camera Ray'], (1.,1.,1.,1.), rgb)
        gain.node.label = 'Transmission through clear silica'
        for n in list(s.nodes):
            if n.type in ('EMISSION','BSDF_TRANSPARENT'):
                s.put(n, 'Color', s.v('MULTIPLY', s.source(n,'Color'), gain))
        s.layout()


def _earthlight():
    # The shared shell already has a tangential optical depth and drops
    # off exponentially outside the solid planet. Bring up that thin line
    # and let less of the high banks disappear into white.
    for code in ('E23','E8'):
        air = bpy.data.objects.get('EARTH_' + code + '.Air')
        cloud = bpy.data.objects.get('EARTH_' + code + '.Weather')
        if not air or not cloud:
            continue
        for n in air.active_material.node_tree.nodes:
            if n.type == 'MATH' and n.operation == 'MULTIPLY':
                if abs(n.inputs[1].default_value + 1/8.4) < .0001:
                    n.inputs[1].default_value = -1/11.2
            if n.type == 'MAP_RANGE' and abs(n.inputs[4].default_value-1.664) < .001:
                n.inputs[4].default_value = 2.30
            if (code == 'E8' and n.type == 'MAP_RANGE'
                    and abs(n.inputs[2].default_value - .14) < .0001):
                n.inputs[1].default_value = -.121
                n.inputs[2].default_value = .195
                n.interpolation_type = 'SMOOTHSTEP'
        for n in cloud.active_material.node_tree.nodes:
            if n.type == 'BUMP':
                n.inputs['Strength'].default_value = .72
            if n.label == 'Directional shelter within cloud banks':
                n.inputs[4].default_value = .40


def _keeper():
    grip = bpy.data.objects.get('TURN_Port.Keeper')
    if not grip:
        return
    # The roll is already 2.94 mm. Keep the crest worn bright but quiet
    # the coarse colour and roughness changes on the undamaged enamel.
    nodes = grip.active_material.node_tree.nodes
    for n in nodes:
        if n.label == 'Baked finish':
            n.inputs['Scale'].default_value = 184.
            for link in n.outputs['Fac'].links:
                remap = link.to_node
                if remap.type == 'MAP_RANGE':
                    if abs(remap.inputs[3].default_value-.345) < .001:
                        remap.inputs[3].default_value = .38
                        remap.inputs[4].default_value = .46
                    elif remap.inputs[3].default_value == 0.:
                        remap.inputs[3].default_value = .36
                        remap.inputs[4].default_value = .7
        elif n.label == 'Bare alloy':
            n.inputs[1].default_value = 1.64
            n.inputs[2].default_value = 1.82


def _webbing():
    """Reintegrate the original fixed-length web with a stronger second bend.
    The tipped-over hem trails the belly. Sample threads and tape in the
    same material frame, with the first 25 mm still fixed in the ferrule.
    """
    if not bpy.data.objects.get('LIFE_End.Out'):
        return
    import region_life as web
    spine = web.Spine()
    _, _, controls = web.TAKES[0]
    tip = (-7, -4, 14, 6, -13, 2, 13, -8, 0)
    wind = [(t, 1.56*x + .38, 1.25*y, 1.77*z, 1.38*r, angle)
            for (t,x,y,z,r), angle in zip(controls, tip)]
    poses = [spine.pose(wind, f) for f in
             range(1-web.BAKE_STEP, web.BAKE_LAST+1+web.BAKE_STEP, web.BAKE_STEP)]
    fabrics = {m.name.split('.')[-1]: m for m in bpy.data.materials
               if m.name.startswith('LIFE_Finish.')}
    tape = web.Cloth(spine.length, fabrics)
    for part in (*tape.webbing(), tape.sewing(), tape.fibres(), tape.bindings()):
        mesh = bpy.data.objects['LIFE_' + part.name + '.Out'].data
        rest = np.array(part.points)
        for j, (key, pose) in enumerate(zip(mesh.shape_keys.key_blocks, poses)):
            local = part.trail(rest, spine.length, pose, poses[j-1]) if j else rest
            xyz = web.coords(pose, spine.length, local).astype(np.float32).ravel()
            key.data.foreach_set('co', xyz)
            if j == 0:
                mesh.vertices.foreach_set('co', xyz)
        mesh.update()


def _extend(block, paths=None):
    ad = block.animation_data
    if not ad or not ad.action:
        return
    for curve in ad.action.fcurves:
        if paths is not None and curve.data_path not in paths:
            continue
        points = curve.keyframe_points
        if len(points) >= 2 and points[0].interpolation == 'LINEAR' and not curve.modifiers:
            if points[0].co.x > HEAD or points[-1].co.x < TAIL:
                curve.extrapolation = 'LINEAR'


def _handles():
    # Preserve the stepped epoch selection. Continue the roll and matching
    # solar illumination at their original rate into the trim frames.
    for obj in bpy.data.objects:
        if obj.name.startswith(('EARTH_E23.', 'EARTH_E8.', 'BASE_LAMP_Sun')):
            _extend(obj, {'location', 'rotation_quaternion'})
        elif obj.name in ('MO1_Spill.S1','MO1_Liner.S1'):
            # The two strips casting shadows are sampled every three
            # frames from -5 onward. Carry the first velocity and
            # curvature back two samples for the editor's head handle.
            for curve in obj.animation_data.action.fcurves:
                if curve.data_path != 'rotation_quaternion':
                    continue
                points = curve.keyframe_points
                if points[0].co.x == -5:
                    a,b,c = (points[i].co.y for i in range(3))
                    points.insert(-8, 3*a-3*b+c)
                    points.insert(-11, 6*a-8*b+3*c)
                    curve.update()
    for mat in bpy.data.materials:
        if mat.name.startswith(('ECHO_EMIT_', 'EARTH_E23.', 'EARTH_E8.',
                                'EARTH_EMIT_E23_', 'EARTH_EMIT_E8_')) and mat.node_tree:
            _extend(mat.node_tree)

    # Advance the existing tape bake five frames together, including
    # stitching. The tip reverses just after beat four. This also leaves a
    # full head handle inside the baked range. Respect any replacement clock.
    for keys in bpy.data.shape_keys:
        if not keys.name.startswith('LIFE_') or '.Out' not in keys.name:
            continue
        ad = keys.animation_data
        if not ad or not ad.action:
            continue
        for curve in ad.action.fcurves:
            points = curve.keyframe_points
            if (curve.data_path == 'eval_time' and not curve.modifiers
                    and len(points) == 2 and points[0].co.x == -5
                    and points[0].interpolation == 'LINEAR'):
                for point in points:
                    point.co.x -= 5.
                curve.update()


def apply():
    scene = bpy.context.scene
    _mount(scene.camera)
    _cabin()
    _clear_field()
    _earthlight()
    _keeper()
    _webbing()
    _handles()
    # Keep the stock, exposure, path depths and farm sample cap of this set.
    samples = scene.cycles.samples
    filmlook.quality(scene, 'medium', threshold=scene.cycles.adaptive_threshold)
    scene.cycles.samples = samples
    filmlook.motion_blur(scene, shutter=.5)
    scene.frame_set(1)
