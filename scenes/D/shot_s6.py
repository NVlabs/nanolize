"""D, S6. Daylight opens behind the folded feet."""
import bpy
import base
import filmlook
from mathutils import Quaternion, Vector


def _camera(cam, start, end, lens, climb, focus, aperture):
    """Endpoints give the eye, the axial station of the aim and its lateral offset in metres."""
    cam.constraints.clear()
    cam.animation_data_clear()
    data = cam.data
    data.animation_data_clear()
    data.type = 'PERSP'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36
    data.shift_x = data.shift_y = 0
    data.clip_start, data.clip_end = .005, 1.e9
    data.lens = lens
    data.dof.focus_object = None
    data.dof.focus_distance = focus
    data.dof.aperture_blades = 8
    filmlook.dof(cam, 'wide', fstop=aperture)

    # Drifting aft at the cut. Pan just enough to carry the collar at
    # the edge while the two vehicles slip out along the diagonal.
    a, b = Vector(start[:3]), Vector(end[:3])
    for f in range(-9, 72):
        t = (f - 1) / 60
        eye = a.lerp(b, t)
        z = (1 - t) * start[3] + t * end[3]
        side = (1 - t) * start[4] + t * end[4]
        aim = Vector((-eye.y, eye.x, 0)).normalized() * side
        aim.z = z
        angle = (1 - t) * climb[0] + t * climb[1]
        base.keypose(cam, f, eye, base.view(eye, aim, angle))
    base.linear(cam)


def _curves(block, path=None):
    anim = block.animation_data
    if not anim or not anim.action:
        return []
    return sorted((c for c in anim.action.fcurves if path is None or c.data_path == path),
                  key=lambda c: c.array_index)


def _handles():
    # The pair has real pre-roll. Continue the planet's short linear tracks
    # and all five free fragments back through the edit handle as well.
    for ob in bpy.context.scene.objects:
        if not ob.name.startswith(('EARTH_', 'LIFE_Free.Lead curl.', 'MOTION_Foil.Release curl')):
            continue
        for c in _curves(ob):
            if c.data_path in ('location', 'rotation_quaternion'):
                c.extrapolation = 'LINEAR'
    for m in bpy.data.materials:
        if m.name.startswith('EARTH_') and m.use_nodes:
            for c in _curves(m.node_tree):
                if c.data_path.endswith('default_value'):
                    c.extrapolation = 'LINEAR'
    for action in bpy.data.actions:
        if action.name.startswith('MOTION_Thermal foil'):
            for c in action.fcurves:
                c.extrapolation = 'LINEAR'


def _read(curves, f):
    return Vector([c.evaluate(f) for c in curves])


def _release(cam):
    # The smallest torn foil end catches the Sun in the gap on 30.4.
    # Choose an oblique launch from the same pin. Keep the angular motion
    # baked by LIFE and turn its entire spin axis rigidly into the beam.
    chip = bpy.data.objects.get('LIFE_Free.Lead curl.01')
    if not chip or chip.hide_render or chip.parent:
        return
    pos = _curves(chip, 'location')
    rot = _curves(chip, 'rotation_quaternion')
    if len(pos) != 3 or len(rot) != 4 or any(len(c.keyframe_points) != 2 for c in pos):
        return
    initial = _read(pos, 0)
    old_v = _read(pos, base.FPS) - initial
    # Leave any other trajectory supplied by the secondary motion pass alone.
    if (old_v - Vector((.031, .042, .069))).length > .001:
        return
    v = Vector((.021, -.102, .150))
    origin = initial + old_v * (base.EJECT / base.FPS)
    for c in pos:
        for k in c.keyframe_points:
            seconds = (k.co.x - base.EJECT) / base.FPS
            k.co.y = (origin + v * seconds)[c.array_index]
        c.update()
    span = max(p[0] for p in chip.bound_box) - min(p[0] for p in chip.bound_box)
    length = span * chip.scale.x
    if length > .001:
        chip.scale *= max(1., min(2.55, .049 / length))

    cue = 44
    eye = _read(_curves(cam, 'location'), cue)
    half = (Vector(base.SUN_DIR) + (eye - _read(pos, cue)).normalized()).normalized()
    attitude = Quaternion(_read(rot, cue)).normalized()
    normal = attitude @ Vector((0, 0, 1))
    change = normal.rotation_difference(half)
    for keys in zip(*(c.keyframe_points for c in rot)):
        q = change @ Quaternion([k.co.y for k in keys])
        for key, component in zip(keys, q):
            key.co.y = component
    for c in rot:
        c.update()


def _light(scene):
    # Keep the Sun fixed. Open the print at the shadow end, especially
    # on the earthlit side of the quads and inside the empty collar.
    scene.view_settings.exposure = .96
    if scene.use_nodes:
        nodes = scene.node_tree.nodes
        fall = nodes.get('FILM_lens_fall')
        circle = nodes.get('FILM_lens_circle')
        if fall and circle:
            fall.inputs[1].default_value = -.675
            circle.inputs['Scale'].default_value = (.88, .76, 1.)
            circle.inputs['Offset'].default_value = (0., -.15, 0.)
        glow = nodes.get('FILM_lens_halation')
        if glow:
            glow.inputs['Threshold'].default_value = 1.17
            glow.inputs['Strength'].default_value = .31
        # Preserve the planet's blue return on the unlit jet cluster
        # and compress the long specular streak on the service module.
        speed = nodes.get('FILM_stock_Speed')
        toe = nodes.get('FILM_stock_Toe')
        shadow = nodes.get('FILM_stock_Return')
        shoulder = nodes.get('FILM_stock_Shoulder')
        if speed and toe and shadow and shoulder:
            speed.inputs[0].default_value = .028
            toe.inputs[1].default_value = .000008
            shadow.inputs[2].default_value = (.87, 1.022, 1.425, 1.)
            shoulder.inputs[1].default_value = -.41

    # Retain the faint end of the existing Rayleigh falloff. Leave the
    # actual 60 km air column, the disc size and the horizon track alone.
    air = bpy.data.materials.get('EARTH_EMIT_Air')
    if air and air.use_nodes:
        edge = air.node_tree.nodes.get('LOOK_Periphery')
        tint = air.node_tree.nodes.get('LOOK_Emitted colour')
        if edge and tint:
            edge.inputs[2].default_value = .002
            edge.inputs[3].default_value = .58
            tint.inputs[1].default_value = (1.02, 1.145, 1.25)


def _sheets():
    # Follow the existing rolls, axial seams and wipe scan on the service
    # module. The widest glint crosses the coarser sheet beside quad A.
    for mat in bpy.data.materials:
        if not mat.name.startswith('SERVICE_Flight.'):
            continue
        stock = mat.name.split('.', 1)[1]
        if stock.startswith('Cladding '):
            number = int(stock.split()[-1])
            gain = (.96, 1.06, .94, 1.15, 1.08, .95, 1.10, .98, 1.04)[number % 9]
        elif stock.startswith('Clad wafer '):
            gain = (1.14, .96, 1.08, 1.02)[int(stock.split()[-1]) % 4]
        elif stock in ('Tapered overlay', 'Reflective lap'):
            gain = 1.12 if stock == 'Tapered overlay' else .92
        else:
            continue
        for n in mat.node_tree.nodes:
            if n.type == 'MATH' and n.operation == 'MULTIPLY_ADD':
                if n.label == 'Roughness':
                    n.inputs[1].default_value *= gain
                    n.inputs[2].default_value *= gain
                elif n.inputs[0].is_linked and n.inputs[0].links[0].from_node.type == 'TEX_IMAGE':
                    # Keep the mean of the mill scan, increase its relief.
                    n.inputs[1].default_value *= 1.8
                    n.inputs[2].default_value *= 1.8
            # Draw out the broad rolling marks along the drum. The fine
            # circumferential brushing runs across them at the joins.
            if n.type == 'VECT_MATH' and n.operation == 'MULTIPLY':
                if abs(n.inputs[1].default_value[0] - 2.94) < .001:
                    n.inputs[1].default_value = (6.6, 6.6, 2.45)
            if n.type == 'MATH' and n.operation == 'MULTIPLY':
                if abs(n.inputs[1].default_value - .39) < .001:
                    n.inputs[1].default_value = .54
            if n.type == 'BUMP' and n.inputs['Distance'].default_value > .01:
                n.inputs['Strength'].default_value = .65
            if n.label == 'Alloy':
                # Reduce the return of the two coarser sheets at the
                # hot streak. Keep the specular highlights on the hems.
                attenuation = .61 if stock in ('Cladding 03', 'Clad wafer 0') else .87
                n.inputs[1].default_value = tuple(c*attenuation for c in n.inputs[1].default_value)
            if n.type == 'BSDF_PRINCIPLED' and n.inputs['Tangent'].is_linked:
                n.inputs['Anisotropic'].default_value *= 1.06
                if stock == 'Cladding 03':
                    n.inputs['Metallic'].default_value = .67

    # Matte transfer ink over the reflective drum. Preserve the lettering,
    # colour plates and curved stencil ground made by the service builder.
    ink = bpy.data.materials.get('SERVICE_Flight.Screen ink')
    if ink:
        shader = ink.node_tree.nodes['Principled BSDF']
        shader.inputs['Specular IOR Level'].default_value = .055
        shader.inputs['Roughness'].default_value = .75

    # The engine has never fired. Bring out preflight temper colours at
    # the actual girth welds, preserving the cool, unburnt titanium skirt.
    for name in ('Titanium extension', 'Niobium extension'):
        ob = bpy.data.objects.get('SERVICE_CSM.' + name)
        if not ob or 'SERVICE_Anneal' not in ob.data.attributes:
            continue
        for v in ob.data.attributes['SERVICE_Anneal'].data:
            v.color = (*(1 + 2.4*(c-1) for c in v.color[:3]), 1.)
        for i, mat in enumerate(ob.data.materials):
            for n in mat.node_tree.nodes:
                if n.type == 'MAP_RANGE':
                    for j in (3, 4):
                        n.inputs[j].default_value *= (1.02, 1.05, .95)[i]
                if n.type == 'VALTORGB':
                    n.color_ramp.elements[0].position = .50
                    n.color_ramp.elements[1].position = .91

    # Let the outer edge of the rolled return catch light at a grazing angle.
    hoop = bpy.data.objects.get('SERVICE_CSM.SPS hoop.001')
    weld = bpy.data.materials.get('SERVICE_Flight.Titanium weld shoulder')
    if hoop and weld:
        hoop.active_material = weld

    # The three collar enamels already have separate laps, cure and spray
    # patterns. Let them separate on either side of the row of fasteners.
    for name, gain in (('Axial enamel', .89), ('Cream enamel', 1.07), ('Enamel', .97)):
        mat = bpy.data.materials.get('MOUNTS_' + name)
        if not mat:
            continue
        for n in mat.node_tree.nodes:
            if n.type == 'MAP_RANGE' and abs(n.inputs[3].default_value-.815) < .001:
                n.inputs[3].default_value = .683 * gain
                n.inputs[4].default_value = 1.21 * gain


def apply():
    sc = bpy.context.scene
    _camera(sc.camera, (19.92, -11.83, 9.56, 6.60, 1.34),
            (19.38, -12.96, 8.02, 6.25, 1.49), 35, (14.8, 14.1), 20.7, 4.)
    _light(sc)
    _sheets()
    _release(sc.camera)
    _handles()
    cap = sc.cycles.samples
    filmlook.quality(sc, 'wide', threshold=.035)
    sc.cycles.samples = cap
    sc.frame_set(1)
