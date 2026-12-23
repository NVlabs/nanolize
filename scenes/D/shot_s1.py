"""One last breath • bar 23. Ride the near edge of the J-2 through cutoff."""
from math import pi, radians, sin

import bpy
import bmesh
import numpy as np
from mathutils import Quaternion, Vector

import base
import filmlook

LIP = Vector(base.SUBJECT['S1'])
START = Vector((.470, 3.539, -27.837))
FINISH = Vector((.880, 1.820, -28.582))
AXIS = Vector((0, 0, -1))


def pose(eye, focal, climb, u, v):
    """Put the centre of the lip on a specific ray of the 36 mm gate."""
    ray = Vector(((u - .5) * 36 / focal, (.5 - v) * 20.25 / focal, -1)).normalized()
    level = (LIP - eye).to_track_quat('-Z', 'Y')
    roll = Quaternion((0, 0, 1), radians(90 - climb))
    attitude = level @ roll @ ray.rotation_difference(AXIS)
    # Place the focal plane through the first courses of the cooling tubes.
    focus = (LIP + Vector((0, 0, .30)) - eye).dot(attitude @ AXIS)
    return attitude, focus


def move(camera):
    camera.animation_data_clear()
    camera.rotation_mode = 'QUATERNION'
    d = camera.data
    d.animation_data_clear()
    d.lens = 32.
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width = 36.
    d.clip_start, d.clip_end = .006, 1.e9
    d.dof.focus_object = None
    for f in range(-8, 80):
        # Straight rail falling aft. Follow the engine as the seam of
        # ocean runs under it. The travel slows once we can see the bore.
        t = (f - 1) / (base.FRAMES['S1'] - 1)
        distance = t + .137 * sin(pi*t) - .042 * sin(2*pi*t)
        eye = START.lerp(FINISH, distance)
        # A fraction of a milliradian of drift in the tracking head.
        u = .610 + .03*t*t + .00051*sin(.118*f + .3)
        v = .526 - .057*t + .00086*sin(.092*f - .6)
        q, focus = pose(eye, d.lens, 11.25 + 11.0*t, u, v)
        camera.location, camera.rotation_quaternion = eye, q
        d.dof.focus_distance = focus
        camera.keyframe_insert('location', frame=f)
        camera.keyframe_insert('rotation_quaternion', frame=f)
        d.keyframe_insert('dof.focus_distance', frame=f)
    filmlook.dof(camera, 'medium', fstop=7.1)
    base.linear(camera)
    base.linear(d)


def source(label, kind, position, colour):
    light = bpy.data.lights.new('S1_' + label, kind)
    ob = bpy.data.objects.new(light.name, light)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = position
    light.color = colour
    light.cycles.max_bounces = 1
    return ob


def lighting():
    # Only returns from the existing beam and hot gas. A long patch of
    # the Pacific, foreshortened, glances off the underside of the rim.
    sea = source('Sea', 'AREA', (-3.36, -.32, -31.65), (.59, .782, 1.))
    sea.rotation_euler = (Vector((0., 0., -23.)) - sea.location).to_track_quat('-Z','Y').to_euler()
    sea.data.shape = 'ELLIPSE'
    sea.data.size, sea.data.size_y = 8.75, 5.35
    sea.data.energy = 147.

    # Sunlit foil just above the plumbing. Restrict this bounce to the
    # engine so it never shines back onto the blanket that produced it.
    if bpy.data.collections.get('JET') is not None:
        foil = source('Skirt', 'AREA', (2.26, .95, -19.82), (1., .77, .53))
        foil.light_linking.receiver_collection = bpy.data.collections['JET']
        to_feed = Vector((0., .32, -22.)) - foil.location
        foil.rotation_euler = to_feed.to_track_quat('-Z','Y').to_euler()
        foil.data.shape = 'RECTANGLE'
        foil.data.size, foil.data.size_y = 1.45, .42
        foil.data.energy = 9.

    # A little more straw in the tightly crimped foil than in the
    # polished steel pipes directly below it. Keep the mapped wrinkles.
    jacket = bpy.data.materials.get('JET_Head.Pump jacket')
    if jacket:
        tree = jacket.node_tree
        src = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
        color = src.inputs['Base Color']
        bronze = tree.nodes.new('ShaderNodeVectorMath')
        bronze.operation = 'MULTIPLY'
        bronze.location = src.location - Vector((215., -470.))
        if color.is_linked:
            tree.links.new(color.links[0].from_socket, bronze.inputs[0])
        else:
            bronze.inputs[0].default_value = color.default_value[:3]
        bronze.inputs[1].default_value = (1.15, .94, .81)
        tree.links.new(bronze.outputs[0], color)

    # LIFE emits into camera and glossy rays. Give the near wall a
    # short blue return from that gas, falling away before the metal heat.
    gas = source('Gas', 'POINT', LIP + Vector((0., 0., .74)), (.682, .823, 1.)).data
    gas.shadow_soft_size = .59
    for f, power in ((-10, 1.), (4, 1.05), (13, 1.), (29, .94), (35, 1.),
                     (36, .90), (37, .51), (38, .24), (39, .09), (40, .026), (42, 0.)):
        gas.energy = 4.55 * power
        gas.keyframe_insert('energy', frame=f)
    base.linear(gas)


def veil():
    """Keep only the luminous region of the two expanding gas contours.

    The original pressure field extends right around this short lens.
    Fade out in the free jet, then trim the cold, transparent mesh away.
    Keep the flow field and all its pressure decay keys in nozzle space.
    """
    for field, reach, gain in (('Shear', 1.56, (1.42, 1.55, 1.76)),
                               ('Hydrogen', 1.94, (1.12, 1.16, 1.24))):
        plume = bpy.data.objects.get('LIFE_Free.J2.' + field)
        if plume is None:
            continue
        mesh = plume.data
        edit = bmesh.new()
        edit.from_mesh(mesh)
        cold = [v for v in edit.verts if v.co.z < -reach]
        bmesh.ops.delete(edit, geom=cold, context='VERTS')
        edit.to_mesh(mesh)
        edit.free()
        xyz = np.empty((len(mesh.vertices), 3), np.float32)
        mesh.vertices.foreach_get('co', xyz.ravel())
        spectrum = mesh.color_attributes['LIFE_Spectrum'].data
        cols = np.empty((len(xyz), 4), np.float32)
        spectrum.foreach_get('color', cols.ravel())
        # Mix the narrow injector lanes, leaving the broad asymmetry of
        # the jet and a little of the original striation at each depth.
        rings, index = np.unique(xyz[:, 2], return_inverse=True)
        for i, z in enumerate(rings):
            row = index == i
            rgb = cols[row, :3]
            fade = base.ease((z - rings[0]) / reach)
            original = .58 - .35*base.ease((.65-z)/.95)
            expansion = 1. + .25*base.ease((.70-z)/1.18)
            cols[row, :3] = (original*rgb + (1.-original)*rgb.mean(axis=0)) * fade * expansion
        spectrum.foreach_set('color', cols.ravel())
        # Let the flicker turn over in space. In the old coordinates a
        # ray along a channel saw nearly the same noise at every depth.
        stream = mesh.attributes['LIFE_Stream'].data
        uvw = np.empty_like(xyz)
        stream.foreach_get('vector', uvw.ravel())
        uvw[:, :2] = .15*uvw[:, :2] + xyz[:, :2]*2.55
        stream.foreach_set('vector', uvw.ravel())
        mesh.update()
        name = 'LIFE_EMIT_J2.' + field
        mat = bpy.data.materials.get(name)
        if mat and mat.use_nodes:
            # The injector feed already advects downstream. Add lateral
            # variations (~2 Hz) as the streams merge and dilute.
            tree = mat.node_tree
            noise = next(n for n in tree.nodes if n.type == 'TEX_NOISE')
            shift = noise.inputs['Vector'].links[0].from_node.inputs[1]
            phase = .51 if field == 'Shear' else 2.31
            for f in range(-9, 46):
                shift.default_value[0] = .21*sin(.50*f + phase) + .17*sin(.31*f)
                shift.default_value[1] = .25*sin(.54*f - phase) - .16*sin(.223*f)
                for axis in (0, 1):
                    shift.keyframe_insert('default_value', frame=f, index=axis)
            base.linear(tree)
            n = mat.node_tree.nodes.get('LOOK_Emitted colour')
            if n is not None:
                col = n.inputs[1]
                col.default_value = tuple(a * b for a, b in zip(col.default_value, gain))


def residual():
    """Leave the most heat at the waist and in the recessed injector.

    Move a soft cooling front along the tube bundle as the film of
    gas departs. The existing map still sets the temperature of each
    individual tube. Reflected light is independent of this front.
    """
    mat = bpy.data.materials.get('JET_EMIT_Thrust chamber')
    if not mat:
        return
    # Across a braze the brightest streaks spread into their neighbours.
    # Preserve individual ribs in reflectance, even where heat has spread.
    for ob in bpy.data.collections['JET'].objects:
        if ob.type != 'MESH' or not ob.name.startswith('JET_Chamber.'):
            continue
        attrs = ob.data.attributes
        if ob.name.startswith('JET_Chamber.Injector') and 'JET_stored' in attrs:
            for s in attrs['JET_stored'].data:
                s.value = min(.95, 2.10*s.value)
        if ob.name == 'JET_Chamber.Liner':
            count = len(ob.data.vertices)
            xyz = np.empty((count, 3), np.float32)
            ob.data.vertices.foreach_get('co', xyz.ravel())
            heat = np.empty(count, np.float32)
            attrs['JET_heat'].data.foreach_get('value', heat)
            for z in np.unique(xyz[:, 2]):
                row = xyz[:, 2] == z
                band = heat[row]
                blur = sum(np.roll(band, k) for k in range(-20, 21)) / 41
                heat[row] = .59*band + .41*blur
            attrs['JET_heat'].data.foreach_set('value', heat)
            stored = np.empty_like(heat)
            attrs['JET_stored'].data.foreach_get('value', stored)
            stored = .71*stored + .29*heat
            attrs['JET_stored'].data.foreach_set('value', stored)
    tree = mat.node_tree
    bs = tree.nodes['Principled BSDF']
    output = bs.inputs['Emission Color']
    feed = output.links[0].from_socket
    coord = tree.nodes.new('ShaderNodeTexCoord')
    coord.object = base.part('J2.1')
    coord.location = (-1290, -1730)
    axis = tree.nodes.new('ShaderNodeSeparateXYZ')
    axis.location = (-1040, -1730)
    tree.links.new(coord.outputs['Object'], axis.inputs[0])
    profile = tree.nodes.new('ShaderNodeMapRange')
    profile.label = 'Axial falloff of residual heat'
    profile.location = (-830, -1730)
    profile.interpolation_type = 'SMOOTHERSTEP'
    tree.links.new(axis.outputs['Z'], profile.inputs[0])
    for frame, cool, hot in ((-9, .55, 1.64), (35, .55, 1.64),
                             (39, .96, 1.83), (44, 1.36, 2.09),
                             (52, 1.51, 2.16), (80, 1.62, 2.24)):
        for socket, value in zip(profile.inputs[1:3], (cool, hot)):
            socket.default_value = value
            socket.keyframe_insert('default_value', frame=frame)
    # Deeper metal is still hot when the last of the gas goes.
    back = tree.nodes.new('ShaderNodeMapRange')
    back.location = (-620, -1780)
    back.interpolation_type = 'SMOOTHSTEP'
    tree.links.new(axis.outputs['Z'], back.inputs[0])
    for socket, value in zip(back.inputs[1:4], (2.12, 2.48, 1.)):
        socket.default_value = value
    for f, value in ((-9, 1.), (36, 1.), (42, 3.8), (52, 4.3), (72, 5.)):
        back.inputs[4].default_value = value
        back.inputs[4].keyframe_insert('default_value', frame=f)
    glow = tree.nodes.new('ShaderNodeMath')
    glow.operation = 'MULTIPLY'
    glow.location = (-405, -1690)
    tree.links.new(profile.outputs[0], glow.inputs[0])
    tree.links.new(back.outputs[0], glow.inputs[1])
    shade = tree.nodes.new('ShaderNodeVectorMath')
    shade.operation = 'SCALE'
    shade.location = (-175, -1170)
    tree.links.new(feed, shade.inputs[0])
    tree.links.new(glow.outputs[0], shade.inputs['Scale'])
    tree.links.new(shade.outputs[0], output)
    # The cooling tail straddles the cut. Gas itself is out by f43.
    energy = bs.inputs['Emission Strength']
    path = energy.path_from_id('default_value')
    keys = tree.animation_data.action.fcurves.find(path)
    if keys:
        for i in reversed(range(len(keys.keyframe_points))):
            key = keys.keyframe_points[i]
            if key.co.x > 36:
                keys.keyframe_points.remove(key, fast=True)
        keys.update()
    for f, e in ((38, .136), (41, .104), (46, .071), (52, .038),
                 (57, .024), (61, .018), (66, .013), (70, .010),
                 (80, .004), (102, 0.)):
        energy.default_value = e
        energy.keyframe_insert('default_value', frame=f)
    base.linear(tree)


def coast():
    """Two ice fragments drift across the ocean at different distances.
    The nearer one overtakes the dark lip on beat four, its baked spin
    undisturbed. Both trajectories miss the bell during mainstage.
    """
    for ob in bpy.context.scene.objects:
        if ob.name.startswith('LIFE_Free.Spall.'):
            ob.scale *= 2.1
        elif ob.name.startswith('LIFE_Rime.') and ob.type == 'MESH':
            ob.scale *= 1.24
    for number, offset, drift in (
        ('08', (.24, 1.40, -.696), (.052, -.26, -1.862)),
        ('02', (-.89, -1.42, -.52), (-.09, -.10, -.728)),
    ):
        chip = bpy.data.objects.get('LIFE_Rime.' + number + '.Flake')
        if chip is None or chip.parent or not chip.animation_data:
            continue
        at = LIP + Vector(offset)
        velocity = Vector(drift)
        for curve in chip.animation_data.action.fcurves:
            if curve.data_path == 'location' and len(curve.keyframe_points) == 2:
                for key in curve.keyframe_points:
                    key.co.y = (at + velocity * ((key.co.x - 35.) / base.FPS))[curve.array_index]
                curve.update()


def handles(sc):
    """Extend the motion in the assembled set through the editor's handles."""
    def curves(block):
        anim = block.animation_data
        return anim.action.fcurves if anim and anim.action else ()

    for ob in sc.objects:
        if ob.name == 'JET_J2.1':
            for fc in curves(ob):
                if fc.data_path in ('delta_location', 'delta_rotation_euler'):
                    fc.extrapolation = 'LINEAR'
        if ob.name.startswith(('EARTH_', 'LIFE_Rime.', 'LIFE_Free.Spall.')):
            for fc in curves(ob):
                if fc.data_path in ('location', 'rotation_quaternion'):
                    fc.extrapolation = 'LINEAR'
        if ob.name.startswith('LIFE_Free.J2'):
            # Early versions of the shot start the gas at 0. Keep its
            # steady feed already open at the head, leaving cutoff alone.
            for fc in curves(ob):
                if fc.data_path == 'hide_render':
                    for key in fc.keyframe_points:
                        if -10 < key.co.x <= 0:
                            key.co.y = 0.
                    fc.update()
    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.name.startswith(('EARTH_', 'LIFE_EMIT_J2.')):
            continue
        for fc in curves(mat.node_tree):
            if len(fc.keyframe_points) == 2 and fc.keyframe_points[0].co.x == 0:
                fc.extrapolation = 'LINEAR'


def apply():
    sc = bpy.context.scene
    move(sc.camera)
    sc.view_settings.exposure += .15
    coast()
    handles(sc)
    lighting()
    veil()
    residual()
    # Avoid giving extremely faint traces of gas the same density
    # on the print as the first few stops of reflected Earth light.
    if sc.use_nodes and 'FILM_stock_Toe' in sc.node_tree.nodes:
        sc.node_tree.nodes['FILM_stock_Toe'].inputs[1].default_value = .00040
        sc.node_tree.nodes['FILM_stock_Speed'].inputs[0].default_value = .0195
    sc.cycles.sample_clamp_indirect = 2.6
    cap = sc.cycles.samples
    filmlook.quality(sc, 'medium', threshold=.030)
    sc.cycles.samples = cap
    filmlook.motion_blur(sc, .30)
    sc.frame_set(1)
