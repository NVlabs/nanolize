"""G, bar 50. The first view past the starboard blade, in formation."""
from math import pi, radians, sin

import bpy
from mathutils import Matrix, Vector

import base
import filmlook
import shot_s1_flame


LENS_MM = 283.
FOCUS_M = 1310.


def _track(f):
    """Slip across the solar ray in metres. Keep the starboard cut point."""
    t = (f - 1.) / 195.
    # The mount is already gaining at the shutter, and still moving at the cut.
    h = t - .061 * sin(2 * pi * t)
    x = -.135 + .875 * h + .085 * sin(pi * t)
    y = -1.577 + 1.877 * h - .11 * sin(pi * t)
    # Carry a little of the lift on the lens. Corrections are in gate pixels.
    u = .334 + .0038 * t + (3.2 * sin(.2 + .056 * f) + 1.23 * sin(.092 * f)) / 3840.
    v = .201 - .018 * h + (2.8 * sin(.6 + .042 * f) + .92 * sin(.135 * f)) / 2160.
    roll = -68.86 - .89 * t + .038 * sin(2. * pi * t)
    return base.chase_pose(x, y, u, v, roll, LENS_MM)


def _camera(cam):
    # Keep CAM_S1 itself. The solar rig takes only this object's translation.
    cam.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    d = cam.data
    d.lens = LENS_MM
    d.sensor_width, d.sensor_fit = 36., 'HORIZONTAL'
    d.dof.focus_object = None
    d.dof.focus_distance = FOCUS_M
    filmlook.dof(cam, 'wide', fstop=8.)
    for f in range(-2, 203, 3):
        eye, orient = _track(f)
        cam.location = eye
        cam.rotation_euler = orient.to_euler('XYZ', cam.rotation_euler)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
    a = cam.animation_data.action
    a.name = 'S1_Formation'
    for fc in a.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'


def _return(name, src, aim, dimensions, watts, rgb, receivers, diffuse=0., angle=0.):
    """A soft patch within the horizon or dust, clipped to its near receivers."""
    if not receivers:
        return None
    label = 'S1_LAMP_' + name
    lamp = bpy.data.lights.new(label, 'AREA')
    lamp.shape = 'RECTANGLE'
    lamp.size, lamp.size_y = dimensions
    lamp.color = rgb
    lamp.energy = watts
    lamp.diffuse_factor = diffuse
    lamp.volume_factor = 0.
    lamp.cycles.max_bounces = 1
    obj = bpy.data.objects.new(label, lamp)
    base.collection('S1_Reflections').objects.link(obj)
    rc = base.collection('S1_Link_' + name)
    for part in receivers:
        rc.objects.link(part)
    obj.light_linking.receiver_collection = rc
    obj.location = base.world(src)
    toward = base.world(aim) - obj.location
    orient = toward.to_track_quat('-Z','Y').to_matrix()
    obj.rotation_euler = (orient @ Matrix.Rotation(radians(angle), 3, 'Z')).to_euler()

    # Feather the ends so no rectangular source resolves in the lacquer.
    lamp.use_nodes = True
    tree = lamp.node_tree
    uv = tree.nodes.new('ShaderNodeTexCoord')
    uv.location = (-920,0)
    dist = tree.nodes.new('ShaderNodeVectorMath')
    dist.operation = 'DISTANCE'
    dist.inputs[1].default_value = (.5, .5, 0.)
    dist.location = (-700,0)
    tree.links.new(uv.outputs['UV'], dist.inputs[0])
    profile = tree.nodes.new('ShaderNodeValToRGB')
    profile.location = (-460,0)
    tree.links.new(dist.outputs['Value'], profile.inputs[0])
    ramp = profile.color_ramp
    ramp.interpolation = 'EASE'
    ramp.elements[0].position = .035
    ramp.elements[0].color = (1.,1.,1.,1.)
    ramp.elements[1].position = .506
    ramp.elements[1].color = (0.,0.,0.,1.)
    e = tree.nodes['Emission']
    tree.links.new(profile.outputs[0], e.inputs['Color'])
    e.inputs['Strength'].default_value = 3.5
    return obj


def _move_patch(obj, local_step):
    """Displacement of a reflected patch per frame in trim coordinates."""
    if obj is None:
        return
    centre = obj.location.copy()
    for f in (-20, 216):
        obj.location = centre + base.world(local_step) * (f - 98)
        obj.keyframe_insert('location', frame=f)
    obj.animation_data.action.name = obj.name + '_Sweep'
    for fc in obj.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'


def _reflections(sc):
    surf = [o for o in sc.objects if o.type in ('MESH', 'CURVE')]
    wings = [o for o in surf if o.name.startswith(('G_001.Port.', 'G_001.Starboard.', 'TRIM_', 'BLADE_'))
             and 'Olympus' not in o.name and 'Nav' not in o.name]
    pods = [o for o in surf if 'OlympusPair' in o.name or o.name.startswith('PODS_')]
    # The northern band just clears the engine housings. Farther round the
    # same horizon, a narrow opening in the dust picks up the port curve.
    _return('North', (41., -33., -6.4), (43.,-5.,-1.5), (26., 3.55), 310.,
            (1.,.746,.55), pods+wings, diffuse=.034)
    copper = _return('Copper', (20.,-24.,-4.), (37.,-9.,-1.6), (15.,2.6), 485.,
                     (1.,.69,.49), pods+wings)
    _move_patch(copper, Vector((-15.,-17.,0.)).normalized() * .06)

    # At 26 m this image of the weak scattered return follows 4.6 km of ground.
    dust = _return('Dust', (39.4,-7.81,-27.), (41.8,-9.,-1.), (23., 9.), 68.,
                   (.424,.67,1.), wings, diffuse=.055, angle=-16.)
    speed = base.SPEED * 26. / (base.FPS * (base.ALT - base.ROCK_MSL))
    _move_patch(dust, (speed,0.,0.))

    # As the bright sector clears the intakes, the fainter strip behind it
    # stays on the nozzle petals and just reaches the grille at the cut.
    receiver = bpy.data.collections.get('PODS_Receivers')
    aft = _return('Aft', (55.4,30.5,-5.16), (46.7,0.,-1.85), (18.5,2.6),
                  756., (.53,.755,1.), list(receiver.objects) if receiver else pods)
    _move_patch(aft, (-.115,0.,0.))


def _glare():
    """Give the existing veil a little more range on the wide negative.

    The fixed streamer field, exposure at each end of the cut, and timing
    of the flare all stay put. Scale inside and outside the limb together.
    """
    root = base.solar_root()
    if not root:
        return
    prefix = root.name.rsplit('.', 1)[0]
    for suffix in ('.corona', '.moon'):
        material = bpy.data.materials.get(prefix + suffix)
        if not material or not material.use_nodes:
            continue
        tree = material.node_tree
        if suffix == '.corona':
            for node in tree.nodes:
                if node.type == 'EMISSION' and not node.inputs['Strength'].is_linked:
                    node.inputs['Strength'].default_value *= 1.095
        glare = tree.nodes.get('Root glare')
        action = tree.animation_data and tree.animation_data.action
        if not glare or not action:
            continue
        path = glare.outputs[0].path_from_id('default_value')
        for curve in action.fcurves:
            if curve.data_path != path:
                continue
            shoulder = max(curve.evaluate(1.), curve.evaluate(196.))
            for key in curve.keyframe_points:
                if 1 < key.co.x < 196 and key.co.y > shoulder:
                    key.co.y = shoulder + 1.68 * (key.co.y - shoulder)
            curve.update()


def _light(sc):
    sc.view_settings.exposure = .15
    for key, gain in (
        ('G_LAMP_Cool', 1.90),
        ('G_LAMP_Warm', 1.98),
        ('PODS_LAMP_SouthernRim', 1.80),
        ('BLADE_LAMP_Southern band', 2.14),
    ):
        lamp = bpy.data.objects.get(key)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.energy *= gain
            if key == 'G_LAMP_Warm' and lamp.data.type == 'AREA':
                lamp.data.size *= 1.25

    _glare()
    if sc.use_nodes:
        nodes = sc.node_tree.nodes
        if 'FILM_lens_fall' in nodes:
            nodes['FILM_lens_fall'].inputs[1].default_value = -.395
        if 'FILM_lens_halation' in nodes:
            nodes['FILM_lens_halation'].inputs['Strength'].default_value = .104


def apply():
    sc = bpy.context.scene
    _camera(sc.camera)
    _light(sc)
    _reflections(sc)
    # Cruise exhaust at the four exits: volumes and their small lamps.
    shot_s1_flame.build(sc)
    # Preserve the production sample budget and the common lens layer.
    budget = sc.cycles.samples
    filmlook.quality(sc, 'wide', threshold=.026)
    sc.cycles.samples = budget
    filmlook.motion_blur(sc)
    sc.frame_set(sc.frame_current)
