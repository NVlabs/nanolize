"""J · The curl. A 20 mm lens descends to the height of the chipped stripe."""
from math import radians, sin, cos

import bpy
from mathutils import Matrix, Vector

import base
import filmlook


# Apron u, v, and height in metres, then pan from +v and tilt up in degrees.
# Nearly constant bearing holds the nose tip over the left end of the curl.
FIRST = (-.100, -26.510, .090, 27.55, 10.25)
LAST = (-.078, -26.152, .041, 29.15, -8.00)


def _ease(start, end, f):
    t = min(1., max(0., (f - start) / (end - start)))
    return t * t * (3. - 2. * t)


def _camera(cam):
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    d.type = 'PERSP'
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width = 36.
    d.lens = 20.
    d.clip_start = .01
    d.dof.focus_object = None
    d.dof.aperture_blades = 8
    # A stop more depth to hold the silhouette through the pull.
    d.dof.use_dof = True
    d.dof.aperture_fstop = 15.6

    curl = Vector(base.at(*base.FLAKE))
    tip = Vector(base.at(*base.TIP))
    for f in range(1, base.FRAMES['S1'] + 1):
        # The head follows the start of the descent. Brake the carriage
        # on the fourth beat and give the gust the rest of the shot.
        slide = _ease(3, 42, f)
        nod = _ease(9, 41, f)
        move = (slide, slide, slide, nod, nod)
        u, v, h, pan, tilt = (a + (b-a)*t for a,b,t in zip(FIRST, LAST, move))
        p, q = radians(pan), radians(tilt)
        forward = Vector(base.at(sin(p)*cos(q), cos(p)*cos(q), sin(q)))
        eye = Vector(base.at(u, v, h))
        cam.location = eye
        cam.rotation_euler = forward.to_track_quat('-Z', 'Y').to_euler('XYZ')
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)

        # Distance along the optical axis. Ease in dioptres between the
        # white point above the apron and the thickness of the split lip.
        far = (tip-eye).dot(forward)
        # The oblique free edge comes ~15 mm closer at its narrow end.
        # Bias 3 mm toward that tongue to hold the two torn layers.
        near = (curl-eye).dot(forward) - .003
        pull = _ease(15, 40, f)
        d.dof.focus_distance = 1. / ((1. - pull)/far + pull/near)
        d.dof.keyframe_insert('focus_distance', frame=f)


def _return(scene, label, receivers, az, el, width, height, watts, tint,
            *, anchor=base.FLAKE, distance=2., reflection=False):
    """Select the part of the broken sky returned by a particular surface."""
    if not receivers:
        return
    name = 'S1_' + label
    bank = bpy.data.collections.new(name + ' surfaces')
    for ob in receivers:
        bank.objects.link(ob)
    d = bpy.data.lights.new(name, 'AREA')
    ob = bpy.data.objects.new(name, d)
    scene.collection.objects.link(ob)
    yaw, alt = radians(az), radians(el)
    ray = Vector(base.at(sin(yaw)*cos(alt), cos(yaw)*cos(alt), sin(alt)))
    ob.location = Vector(base.at(*anchor)) + ray * distance
    ob.rotation_euler = ray.to_track_quat('Z', 'Y').to_euler()
    ob.light_linking.receiver_collection = bank
    ob.visible_volume_scatter = False
    d.shape = 'ELLIPSE' if reflection else 'RECTANGLE'
    d.size, d.size_y = width, height
    d.energy = watts
    d.color = tint
    d.cycles.max_bounces = 0
    if reflection:
        ob.visible_diffuse = ob.visible_transmission = False
        ob.rotation_euler.rotate_axis('Z', radians(20.))


def _last_light(scene):
    scene.view_settings.exposure -= .15
    for name, ev in [('LOOK_Return', -.45), ('LOOK_Opening', .14), ('LOOK_Paving', .13)]:
        light = bpy.data.lights.get(name)
        if light:
            light.exposure += ev
    paving = scene.objects.get('LOOK_Paving')
    if paving:
        paving.location = base.at(20., -5.8, .022)
        paving.data.color = (.63,.81,1.)
        paving.data.size = 52.

    # The same glancing break catches both the rolled coating and the
    # chaff. A low return reaches the torn layers from the camera side.
    def surfaces(*prefixes):
        return [o for o in scene.objects if o.type == 'MESH' and o.name.startswith(prefixes)]

    _return(scene, 'Gap', surfaces('PAINT_Lifted'), -6, 14,
            1.1, .24, 169., (1., .819, .64))
    _return(scene, 'Reed', surfaces('WEEDS_', 'LIFE_Husk', 'LIFE_Grain', 'LIFE_Fines'), -13, 7,
            .69, .18, 142., (1., .715, .43))
    edge = surfaces('PAINT_Lifted', 'PAINT_Separating', 'PAINT_Torn bed',
                    'PAINT_Fines', 'PAINT_Crumbled')
    _return(scene, 'Return', edge, -141, 5, 1.55, .32, 9., (.94, .875, .80))

    # The port sliding light reflects part of the high cloud bank.
    panes = [o for key in ('SlidingLight', 'AftLight')
             if (o := scene.objects.get(base.JET_PREFIX + '.' + key))]
    _return(scene, 'Cloud', panes, 163, 82, 4.35, 1.8, 23., (.53, .78, 1.),
            anchor=(6.95, -1., 5.6), distance=8., reflection=True)


def _dust(scene):
    # Keep the lowest skirt close to the paint but let the finer strands
    # rise into the darker ground behind it. The leading edge is thin.
    wisp = scene.objects.get('LIFE_Crossing')
    if wisp:
        # Gather the silt in a thinner sheet. The same 2 degree west sun
        # that lights the flake now does all the forward scattering too.
        wisp.scale = (1., .823, 1.21)
        gain = wisp.active_material.node_tree.nodes['LIFE_Density'].outputs[0]
        level = gain.default_value
        for frame, k in ((32,1.), (42,1.25), (52,1.69), (57,1.78),
                         (64,1.81), (74,1.32), (81,1.)):
            gain.default_value = level*k
            gain.keyframe_insert('default_value',frame=frame)

    # As the gust crests, raise the little free particles with the wisp.
    # Scale each five-point grain about its sole before raising the
    # airborne poses, preserving the bed height at both ends of the hop.
    fines = scene.objects.get('LIFE_Fines')
    if fines and fines.data.shape_keys:
        import numpy as np
        for i, key in enumerate(fines.data.shape_keys.key_blocks):
            co = np.empty((len(key.data)//5, 5, 3), dtype='f')
            key.data.foreach_get('co', co.ravel())
            foot = co.mean(axis=1, keepdims=True)
            foot[:,0,2] = co[:,:,2].min(axis=1)
            if i == 0:
                # The exposed patch upwind clears the lip more easily
                # than the sheltered silt nestled against the joint.
                loft = .19 + .15*np.clip((-.036-foot[:,0,0])/.033, 0., 1.)
            alt = np.maximum(0., foot[:,0,2] - .001)
            co += (co - foot)*.30
            co[:,:,2] += (loft*alt)[:,None]
            key.data.foreach_set('co', co.ravel())
        fines.data.update()


def _grass(scene):
    # Add compliance at the foot of the culm. Its original curved bow,
    # the delayed awns and the independent flutter of the flag all ride it.
    # Turn about the mouth of the crack so the foot remains planted.
    root = Vector(base.at(*base.ROOTS[0]))
    hinge = Vector((root.x, root.y, 0.))
    axis = Vector((0.,0.,1.)).cross(Vector(base.WIND_UV)).normalized()
    parts = [o for o in scene.objects if o.name.startswith(
             ('WEEDS_Culm','WEEDS_Awn_','WEEDS_Reed'))]
    for ob in parts:
        ob.scale = (1., 1., .735)
        for frame, deg in ((-3,6.),(9,8.),(22,4.),(32,3.),(41,8.),(46,11.),
                           (54,24.),(57,23.),(64,10.),(68,5.),(73,11.),
                           (79,7.),(86,9.)):
            rotation = Matrix.Rotation(radians(deg),3,axis)
            ob.rotation_euler = (Matrix.Rotation(base.YAW,3,'Z') @ rotation).to_euler()
            ob.location = hinge + ob.rotation_euler.to_matrix() @ Vector((0.,0.,root.z*ob.scale.z))
            ob.keyframe_insert('rotation_euler',frame=frame)
            ob.keyframe_insert('location',frame=frame)
    # The dry left leaf is seen against paving, clear of the nose wheel.
    straw = scene.objects.get('WEEDS_Frost')
    if straw:
        straw.scale.z = .75


def _curl(scene):
    # Open the windward split a little further. The loose primer, the
    # cement in it and the topcoat must all describe the very same arc.
    # The central 4 mm crest is the survey point and stays fixed.
    for ob in scene.objects:
        if not ob.name.startswith('PAINT_') or ob.type != 'MESH':
            continue
        keys = ob.data.shape_keys
        if not keys or not keys.key_blocks.get('PAINT_Windward tongue'):
            continue
        tongue = keys.key_blocks['PAINT_Windward tongue']
        tongue.slider_max = 2.1
        curve = keys.animation_data.action.fcurves.find(tongue.path_from_id('value'))
        for p in curve.keyframe_points:
            p.co.y = .76 + 1.27*p.co.y
        curve.update()


def _sky(scene):
    nt = scene.world.node_tree
    silver = nt.nodes.get('LOOK_Silver')
    if not silver:
        return
    import look
    g = look.Field(nt)
    ray = next(n for n in nt.nodes if n.type == 'TEX_COORD').outputs['Generated']
    # The curved radome sees a more southerly part of the same opening
    # than the windscreen does. Keep the original narrow silver at its back.
    front = g.lobe(ray, 282., 43., 22.)
    reflected = g.mix(front, silver.inputs[1].links[0].from_socket,
                      (7.8, 5.71, 4.15), 'ADD', name='S1 west under the gap')
    nt.links.new(reflected, silver.inputs[1])

    # Let the old sun reach the underside of a broken higher layer.
    # Use the same moving ice field and photographed high cloud detail.
    bank = nt.nodes['LOOK_Cool tops']
    target = bank.outputs[0].links[0].to_socket
    z = bank.inputs[0].links[0].from_socket
    ice = nt.nodes['LOOK_Ice'].outputs[0]
    fine = g.node('MapRange',ice,.507,.615,0.,1.).outputs[0]
    high = g.node('MapRange',z,.32,.475,0.,1.).outputs[0]
    warm = g.op('MULTIPLY',g.lobe(ray,309.,30.,8.),g.op('MULTIPLY',fine,high))
    rose = g.mix(warm,bank.outputs[0],(.212,.079,.042),'ADD',name='S1 high shelf')
    nt.links.new(rose,target)


def _finish(scene):
    # Draw on the two existing pours' map of exposed binder.
    for name in ('SPALL_Cement', 'APRON_Cured cement'):
        mat = bpy.data.materials.get(name)
        if mat:
            for n in mat.node_tree.nodes:
                if n.label == 'J / Cement and laterite':
                    n.inputs[2].default_value = (.68,.78,.93,1.)
                if n.label == 'J / Same scuff on bare concrete':
                    n.inputs[2].default_value = (.21,.087,.036,1.)
    # A trace of chlorophyll in the one sheltered new blade.
    green = scene.objects.get('WEEDS_Heart')
    if green:
        for p in green.data.color_attributes['WEEDS_Pigment'].data:
            r,g,b,a = p.color
            p.color = (.52*r,1.15*g,.92*b,a)
    grain = scene.node_tree and scene.node_tree.nodes.get('FILM_lens_grain')
    if grain:
        grain.inputs[0].default_value = .70


def apply():
    scene = bpy.context.scene
    _camera(scene.camera)
    _last_light(scene)
    _sky(scene)
    _dust(scene)
    _grass(scene)
    _curl(scene)
    _finish(scene)
    filmlook.quality(scene, 'close', threshold=.033)
    filmlook.motion_blur(scene, shutter=.33)
    scene.frame_set(scene.frame_start)
