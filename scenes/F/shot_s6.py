"""One second in Mali. S6, film frames 2629–2740."""
from math import asin, atan2, cos, sin, sqrt, pi, radians

import bpy
from mathutils import Vector

import base
import filmlook
import craft

LENS = 68.
STOP = 11.
PANEL = Vector(base.DIGITS)
SCAN_DELAY = base.SCAN_PERIOD[1] / 8.


def _turnaround():
    """Enter on the slow end of the stroke. Move the wheel and its follower
    together by one eighth turn, keeping the eleven-second motor period."""
    for name in ('LONDON_Carriage', 'LONDON_Eccentric'):
        ob = bpy.data.objects.get(name)
        if ob and ob.animation_data:
            for curve in base.action_curves(ob.animation_data.action):
                for key in curve.keyframe_points:
                    key.co_ui = (key.co.x + SCAN_DELAY, key.co.y)
                curve.update()


def _ease(t):
    t = max(0., min(1., t))
    return t*t*(3.-2.*t)


def _glide(t):
    """A second push that begins and ends with zero acceleration."""
    t = max(0., min(1., t))
    return t**3 * (10. + t*(-15. + 6.*t))


def _pose(eye, x, y):
    """Head angles that put the UT pairs at (x, y), on a level 36 mm gate."""
    direction = (PANEL-eye).normalized()
    h = (x-.5)*36./LENS
    v = (.5-y)*20.25/LENS
    tilt = asin(direction.z*sqrt(1.+h*h/(1.+v*v)))-atan2(v,1.)
    angle = atan2(direction.y,direction.x)+atan2(h,cos(tilt)-v*sin(tilt))
    return (pi/2+tilt, 0., angle-pi/2)


def _camera(scene):
    cam = scene.camera
    d = cam.data
    cam.animation_data_clear()
    cam.constraints.clear()
    d.animation_data_clear()
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width = 36.
    d.lens = LENS
    d.dof.focus_object = None
    filmlook.dof(cam, 'close', fstop=STOP)
    cam.rotation_mode = 'XYZ'
    for f in range(-1,116):
        # Travel mostly across the glass at first. The mount moves into
        # the recess as the lens comes round to face the smaller panel.
        # Already moving on the incoming cut. Follow the mechanical
        # crawl, then settle for the change to 03.
        run = _ease((f+12)/103.)
        pickup = _glide((f-45)/49.)
        push = _glide((f-49)/45.)
        pan = .615*run+.385*_glide((f-50)/44.)
        eye = Vector((32.944 + .163*run + .208*pickup,
                      -1.174 + .036*run + .240*push,
                       .497 - .034*run - .058*pickup))
        cam.location = eye
        # Keep the entire fork below the scale until focus has left it.
        cam.rotation_euler = _pose(eye, .811-.200*pan, .386-.021*run+.020*pickup)
        axis = cam.rotation_euler.to_matrix() @ Vector((0.,0.,-1.))
        # Split the tilted glass between the near and far brass clips.
        # Pull to the UT digits using axial depths and optical power.
        mirror = Vector(base.SCAN)
        phase = base.scan_phase(base.START['S6'] + f - 1 - SCAN_DELAY)
        mirror.x += .5*base.SCAN_STROKE*sin(phase)
        pull = _ease((f-37)/26.)
        a, b = (mirror-eye).dot(axis), (PANEL-eye).dot(axis)
        d.dof.focus_distance = 1./((1.-pull)/a + pull/b)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        d.keyframe_insert('dof.focus_distance', frame=f)
    for obj in (cam,d):
        for curve in base.action_curves(obj.animation_data.action):
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
    craft.sway(cam, "delta_rotation_euler", 0, .00062, 36, 11)
    craft.sway(cam, "delta_rotation_euler", 2, .00080, 32, 19)
    scene.frame_set(scene.frame_current)


def _trim(name, ev, fall=0.):
    lamp = bpy.data.objects.get(name)
    if lamp and lamp.type == 'LIGHT':
        data = lamp.data
        data.exposure += ev
        if fall:
            # The returning strip of light walks off the silver as it
            # crawls into the shade of the upright. Hold the cabin level.
            start = data.exposure
            data.keyframe_insert('exposure', frame=56)
            data.exposure = start - fall
            data.keyframe_insert('exposure', frame=88)


def _reflex(scene, name, pos, target, size, rgb, watts, spread, roll=0.):
    light = bpy.data.lights.new('S6_'+name, 'AREA')
    lamp = bpy.data.objects.new(light.name, light)
    scene.collection.objects.link(lamp)
    light.shape = 'ELLIPSE'
    light.size, light.size_y = size
    light.spread = radians(spread)
    light.energy, light.color = watts, rgb
    light.cycles.max_bounces = 1
    lamp.location = pos
    lamp.rotation_euler = (Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    lamp.rotation_euler.rotate_axis('Z',radians(roll))
    return lamp


def _flag(lamp, surfaces):
    receivers = [ob for ob in surfaces if ob and ob.type == 'MESH']
    if not receivers:
        lamp.data.energy = 0.
        return
    col = bpy.data.collections.new(lamp.name+'_Flag')
    for ob in receivers:
        col.objects.link(ob)
    lamp.light_linking.receiver_collection = col


def _clock():
    # Adjust the amber filter gain, leaving the original stepped
    # keys, including the switch to 03 and the separate H clock, untouched.
    for mat in bpy.data.materials:
        if mat.name.startswith('UT_EMIT_UT_F.lamp'):
            node = next(n for n in mat.node_tree.nodes if n.type == 'EMISSION')
            colour = node.inputs['Color']
            rgb = colour.default_value[:3]
            for f, gain in ((56, 1.20), (89, 1.30)):
                colour.default_value = tuple(v*gain for v in rgb) + (1.,)
                colour.keyframe_insert('default_value', frame=f)


def _window():
    # One return, the size of a slit in the port window. Keep the travel,
    # roll and falloff of the light as it runs into the guard's upright.
    lamp = bpy.data.objects.get('LIFE_LAMP_Guard')
    if not lamp:
        return
    d = lamp.data
    d.size, d.size_y, d.spread = .010, .106, .025
    _trim(lamp.name, -1.82)
    for node in d.node_tree.nodes:
        if node.label == 'Along pupil':
            ramp = node.color_ramp
            for el, value in zip(ramp.elements, (.01,.29,.61,.76,.81,.88,.90,.92,.88,.59,.01)):
                el.color = (value, value, value, 1.)


def _lighting(scene):
    _trim('LOOK_Carriage', -.99, fall=1.9)
    _trim('LOOK_Meter_skirt', -1.48, fall=.72)
    _trim('PANEL_LAMP_Meter', 0., fall=.55)
    _trim('LOOK_Coil_backscatter', -.22, fall=.55)
    _trim('LOOK_Panes_inboard', -1.10)
    _trim('LOOK_Pearl_edge', -.32)
    _trim('LOOK_Aft_window', -1.04)
    _trim('LOOK_Side_bounce', -1.17)
    scene.view_settings.exposure -= .18
    # Narrow piece of the port horizon returned under the rails.
    rail = _reflex(scene, 'Return', (33.013,-.356,.244), (33.105,-.31,.282),
                   (.018,.092), (.61,.79,1.), .016, 84, -16.)
    _trim(rail.name, 0., fall=1.55)
    warm = _reflex(scene, 'Cam', (33.17,-.341,.329), (33.136,-.308,.277),
            (.017,.009), (1.,.51,.26), .007, 68, 12.)
    # The near roller passes behind the fork. Keep the warm return
    # on the flywheel beyond it, clear of the frame line at the cut.
    cam = bpy.data.objects.get('LONDON_Eccentric')
    roller = ('LONDON_Cam_roller','LONDON_Axle_mark','LONDON_Roller',
              'LONDON_Bearing_shoulder','LONDON_Throw','LONDON_Thrust')
    _flag(warm, (o for o in cam.children_recursive if not o.name.startswith(roller))
          if cam else [])
    _trim(warm.name, 0., fall=1.7)
    _window()
    # A little of the port window on the return hose and guide bearings.
    fill = _reflex(scene, 'Bench', (32.990,-.370,.371), (33.050,-.199,.369),
                   (.072,.161), (.56,.79,1.), .022, 102, -9.)
    bench = tuple('LONDON_' + tag for tag in (
        'Sleeve_tab','Wax','Eyelet','Whipping','Cleat','Spine','Rivet',
        'Connector','Vent_elbow','Draw_screw','Hose','Cap','Flange','Braided',
        'Web','Bed','Stanchion','Column','Tensioner','Race','Pillar_cap',
        'Motor','End','Crayon','Dark_return','Limiter','Stop_block','Foot_plate'))
    _flag(fill, (o for o in scene.objects if o.name.startswith(bench)))
    # The narrow slit travels across the tank by parallax in the silver.
    # The second specular bounce picks up the colour of the brass.
    tank = _reflex(scene, 'Brass', (32.928,-.306,.39), (32.822,-.184,.38),
                   (.008,.115), (.57,.82,1.), .0039, 71, 24.)
    tank.data.cycles.max_bounces = 3
    _trim(tank.name, 0., fall=1.3)
    _flag(tank, [bpy.data.objects.get('LONDON_Helium')])
    # Top scraps under the hood fall on the traverse index.
    rule = _reflex(scene, 'Rule', (33.023,-.294,.498), (33.104,-.177,.462),
                   (.034,.012), (.77,.94,1.), .016, 55)
    _flag(rule, (o for o in scene.objects if o.name.startswith(
        ('LONDON_Scale','LONDON_Rule','LONDON_Sight','LONDON_Index',
         'LONDON_Gradu','LONDON_Tick','LONDON_Ruler'))))
    side = _reflex(scene, 'Gauge', (33.164,-.431,.374), (33.297,-.394,.365),
                   (.021,.110), (.55,.74,.98), .026, 58, -14.)
    _flag(side, (o for o in scene.objects if o.name.startswith(('PANEL_', 'UT_F.'))
                 and not o.name.startswith('PANEL_Return')))
    lip = _reflex(scene, 'Lip', (32.976,-.32,.525), (33.082,-.255,.416),
                   (.119,.013), (.56,.81,.98), .034, 25, 14.)
    cell = bpy.data.objects.get('LONDON_Mirror_cell')
    _flag(lip, cell.children_recursive if cell else [])


def _lead(scene):
    """Only the soft shoulder of this slack return enters at lower left."""
    cv = bpy.data.curves.new('S6_ReturnLoop', 'CURVE')
    cv.dimensions = '3D'
    cv.resolution_u = 14
    cv.bevel_depth = .0088
    cv.bevel_resolution = 5
    jacket = base._mat('S6_Sheath', '#312E31', metal=.10, rough=.355)
    craft.vary(jacket, value=.12, rough=.08, scale=19., seed=5.)
    cv.materials.append(jacket)
    path = [
        (32.775,-.351,.721), (32.792,-.475,.696),
        (32.843,-.560,.582), (32.918,-.615,.435),
        (32.964,-.633,.393), (32.986,-.642,.366),
        (33.013,-.657,.310), (33.021,-.656,.194),
        (32.913,-.580,.097), (32.819,-.452,.051),
        (32.814,-.351,.013)]
    wire = cv.splines.new('BEZIER')
    wire.bezier_points.add(len(path)-1)
    for point, p in zip(wire.bezier_points,path):
        point.co = p
        point.handle_left_type = point.handle_right_type = 'AUTO'
    loop = bpy.data.objects.new('S6_ReturnLoop',cv)
    scene.collection.objects.link(loop)
    # The ends stay tied. A fraction of a millimetre at the belly.
    loop.shape_key_add(name='Rest')
    bend = loop.shape_key_add(name='Flex')
    for i, point in enumerate(bend.data):
        delta = Vector((.00094,.00108,-.00019))*sin(pi*i/(len(path)-1))**2
        point.co += delta
        point.handle_left += delta
        point.handle_right += delta
    for f,w in [(-9,.13),(7,.77),(21,.29),(34,.61),(55,.19),(71,.48),(99,.23),(125,.68)]:
        bend.value = w
        bend.keyframe_insert(data_path='value',frame=f)


def apply():
    scene = bpy.context.scene
    samples = scene.cycles.samples
    # Keep the full optical paths through the cover and tint. The softer
    # guard return can tolerate earlier convergence in the quiet areas.
    filmlook.quality(scene,'close', threshold=.034)
    scene.cycles.samples = samples
    filmlook.motion_blur(scene, shutter=1./3.)
    _turnaround()
    _camera(scene)
    _clock()
    _lighting(scene)
    _lead(scene)
    scene.frame_set(scene.frame_current)
