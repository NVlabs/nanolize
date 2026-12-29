"""S1 · A hole in the white. Carry the red seam up through the ice."""
from math import asin, atan2, atan, cos, hypot, pi, radians, sin
import bpy
from mathutils import Matrix, Vector

import base
import filmlook
import look
import shot_s1_air
import shot_s1_reheat


# A formation pass on the starboard quarter. Coordinates relative to the nose.
LENS = 34.25, 38.65
STOP = 5.6
OPEN = (-72.6, 84.7, 29.2, .454, .563, -.75)
CLOSE = (-71.9, 75.45, 29.16, .506, .563, -1.9)


def _bearing(ray, x, y, roll, lens):
    """Point the camera so the chosen ray meets (x,y) on a 36 mm gate."""
    a, b = (x - .5)*36/lens, (.5 - y)*20.25/lens
    r = radians(roll)
    u, v = a*cos(r) - b*sin(r), a*sin(r) + b*cos(r)
    tilt = asin(ray.normalized().z * hypot(1., u, v)/hypot(1., v)) - atan(v)
    yaw = atan2(-ray.x, ray.y) + atan2(u, cos(tilt) - v*sin(tilt))
    return (Matrix.Rotation(yaw, 3, 'Z') @ Matrix.Rotation(pi/2 + tilt, 3, 'X')
            @ Matrix.Rotation(r, 3, 'Z'))


def _track(cam):
    cam.animation_data_clear()
    data = cam.data
    data.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    data.type = 'PERSP'
    data.lens = LENS[0]
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.shift_x = data.shift_y = 0.
    data.clip_start, data.clip_end = .05, 1.1e6
    data.dof.focus_object = None
    for f in range(0, 114):
        u = (f-1)/111
        # Keep moving through the cuts. A small check in the tracking
        # speed as the wing clears the first shadow at the bar line.
        t = u + .31*sin(2*pi*u)/(2*pi)
        px, py, pz, x, y, roll = (a+(b-a)*t for a,b in zip(OPEN, CLOSE))
        # Focus holds: the keyed distance below is computed from the delivered
        # aim (xd, yd, rd), so the focus keys are the delivered ones exactly.
        xd = x + .00127*sin(.069*f-.78) + .00037*sin(.171*f+.61)
        yd = y + .00210*sin(.085*f+1.19) + .00052*sin(.185*f-1.33)
        rd = roll + .125*sin(.049*f-.42) + .024*sin(.117*f+.09)
        # Camera sway — what it gave the first
        # frame stays, so the launch diagonal is cut on exactly as delivered.
        # The air now comes from seeded noise (shot_s1_air).
        x += .00127*sin(.069-.78) + .00037*sin(.171+.61)
        y += .00210*sin(.085+1.19) + .00052*sin(.185-1.33)
        roll += .125*sin(.049-.42) + .024*sin(.117+.09)
        cam.location = (px, py, pz)
        ray = base.SUBJECT['S1'] - cam.location
        data.lens = LENS[0] + (LENS[1] - LENS[0]) * t
        data.keyframe_insert('lens', frame=f)
        R = _bearing(ray, x, y, roll, data.lens)
        cam.rotation_euler = R.to_euler('XYZ', cam.rotation_euler)
        data.dof.focus_distance = -ray.dot(_bearing(ray, xd, yd, rd, data.lens).col[2])
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        data.dof.keyframe_insert('focus_distance', frame=f)
    base.linear(cam)
    base.linear(data)
    filmlook.dof(cam, 'wide', fstop=STOP)


def _light(scene):
    # North Atlantic daylight. Light returned from the western wall of ice
    # lifts the stripe while the eastern rim of the shelf stays in shadow.
    for name, gain, colour in (
            ('Partial', .795, (1., .986, .97)),
            ('White bank', 1.65, (1., .984, .974)),
            ('Crown', .18, None),
            ('Low ice N', 1.27, None)):
        ob = bpy.data.objects.get('LOOK_' + name)
        if ob and ob.type == 'LIGHT':
            ob.data.energy *= gain
            if colour is not None:
                ob.data.color = tuple(k*v for k,v in zip(colour,ob.data.color))

    scene.view_settings.exposure -= .11
    # These are look.py's lighting controls for pre-integrated scattering.
    # Preserve the densities and self-shadow of the more distant layers.
    def tint(socket, factors):
        if not socket.is_linked:
            col = socket.default_value
            col[:3] = tuple(k*v for k,v in zip(factors,col))
    for m in bpy.data.materials:
        if not m.use_nodes or '_EMIT_' not in m.name:
            continue
        pkg = m.name.partition('_EMIT_')[0]
        for n in m.node_tree.nodes:
            if n.name == 'LOOK_Front' and pkg == 'SHELF':
                tint(n.inputs[1], (.668, .71, .735))
                tint(n.inputs[2], (.847, .769, .716))
            elif n.name == 'LOOK_Front' and pkg == 'BANK':
                tint(n.inputs[1], (.916, .916, .916))
                tint(n.inputs[2], (.944, .944, .944))
            elif n.name == 'LOOK_Eastern light' and pkg == 'SEA':
                tint(n.inputs[1], (1.23, 1.12, .985))
                tint(n.inputs[2], (1.08, 1.075, 1.04))
            elif n.name == 'LOOK_Air scatter' and pkg == 'SEA':
                tint(n.inputs[2], (1.03, 1.095, 1.09))
            elif n.name.startswith('LOOK_Radiance.') and m.name.startswith('BREAK_EMIT_Rimed'):
                tint(n.inputs[2], (1.031, 1.018, .994))


def _ice_return(scene):
    # A bright slot, the cool lee of the shelf and two torn edges.
    # The last edge catches the straight ramp where the probe crosses
    # a pale cloud. These ride the air rig and affect gloss alone.
    for name, frame, centre, aim, size, watts, temp in (
            ('S1_High sky', 57, (48., -242., 495.), (0., 28., -2.), (222., 47.), 3650000., 5780),
            ('S1_West ice', 56, (-341., -7., -146.), (-6., 47., -6.), (280., 65.), 87000., 8730),
            ('S1_Lip', 57, (330., -151.5, 102.), (0., 28., -2.), (127.5, 32.), 584000., 5400),
            ('S1_Far edge', 112, (374., -466., 153.), (0., 2., 0.), (185., 41.), 1120000., 5860)):
        light = bpy.data.lights.new(name, 'AREA')
        ob = bpy.data.objects.new(name, light)
        scene.collection.objects.link(ob)
        ob.parent = base.air()
        ob.location = base.encounter(frame, centre)
        normal = Vector(aim) - Vector(centre)
        ob.rotation_euler = normal.to_track_quat('-Z','Y').to_euler()
        light.shape = 'ELLIPSE'
        light.size, light.size_y = size
        light.energy = watts
        light.use_temperature = True
        light.temperature = temp
        light.diffuse_factor = light.volume_factor = 0.
        ob.visible_diffuse = False
        light.cycles.max_bounces = 1
        look._edge(light)


def apply():
    scene = bpy.context.scene
    _track(scene.camera)
    _light(scene)
    _ice_return(scene)
    shot_s1_reheat.build(scene)
    shot_s1_air.apply(scene, scene.camera)
    cap = scene.cycles.samples
    filmlook.quality(scene, 'wide', threshold=.027)
    scene.cycles.samples = cap
    filmlook.motion_blur(scene, shutter=.5)
    scene.frame_set(scene.frame_current)
