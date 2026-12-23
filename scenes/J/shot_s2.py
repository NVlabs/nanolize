"""Before the feet. Panel 1, frame 36 = J247."""
from math import radians, sin, cos, tau, exp
from colorsys import rgb_to_hsv, hsv_to_rgb
import bpy
from mathutils import Vector, Euler, Matrix
import base as B
import filmlook
import shared

PANEL = Matrix.Translation(B.PANEL1[0]) @ Euler(B.PANEL1[1]).to_matrix().to_4x4()
CAP = Vector((B.CONTACT_POS[0][0], -.0115, B.CONTACT_POS[0][2]))
HANDLES = range(-9, 78)
# Offset the 36 mm gate within the lens circle. Less oblique focal plane
# across the engraved letters while looking up from under the instrument.
SHIFT_X, SHIFT_Y = .211, .145


def _linear(block):
    if block.animation_data and block.animation_data.action:
        for curve in block.animation_data.action.fcurves:
            for k in curve.keyframe_points:
                k.interpolation = 'LINEAR'


def _handles():
    # Continue the existing floating origin on both editorial handles.
    datum = B.ob(B.STAGE)
    for f in HANDLES:
        if 0 <= f <= B.FRAMES['S2'] + 1:
            continue
        datum.location = Vector(B.INSERT_ORIGIN) - Vector(B.pose(B.START['S2']+f-1)[0])
        datum.keyframe_insert('location', frame=f)
    _linear(datum)


def _mount(f, az, el, roll, width, cx, cy, lens, bias):
    # Define the shot from the face of the glass. Work in the plate's
    # tilted coordinate frame, with +X to the right and -Y toward the crew.
    a, e = radians(az), radians(el)
    north = Vector((sin(a)*cos(e), -cos(a)*cos(e), sin(e)))
    right = Vector((cos(a), sin(a), 0))
    up = north.cross(right)
    R = Matrix((right, up, north)).transposed() @ Matrix.Rotation(radians(roll), 3, 'Z')
    depth = lens * width / 36
    eye = CAP + R @ Vector(((.5-cx-SHIFT_X)*width, ((cy-.5)*9/16-SHIFT_Y)*width, depth))
    matrix = B.lm_matrix('S2', f) @ PANEL @ Matrix.Translation(eye) @ R.to_4x4()
    return matrix, depth+bias


def _camera(scene, az=-20.2, el=-6.1, roll=-2.1, width=.131, cx=.401, cy=.575,
            lens=76, bias=.005, stop=28):
    cam = scene.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.constraints.clear()
    cam.parent = None
    cam.rotation_mode = 'QUATERNION'
    data.sensor_fit, data.sensor_width = 'HORIZONTAL', 36.
    data.lens, data.clip_start, data.clip_end = lens, .008, 1e9
    data.shift_x, data.shift_y = SHIFT_X, SHIFT_Y
    data.dof.focus_object = None
    filmlook.dof(cam, 'close', fstop=11)
    # At this reproduction ratio stop down for the engraved plate,
    # 9 mm behind the moulded glass.
    data.dof.aperture_fstop = stop
    data.dof.aperture_blades = 9
    prev = None
    for f in HANDLES:
        # A short lean towards the glass. By the end the mount is
        # moving half as fast. The only shake is the running descent stage.
        t = (f-34)/66
        u = t + .31*(.25-t*t)
        x = cx+.015*u + .00036*sin(.73*f) + .00014*cos(1.73*f)
        y = cy-.009*u + .00046*sin(.651*f+.8) + .00021*sin(1.5*f-.4)
        m, focus = _mount(f, az+u*1.3, el+u*1.1, roll, width-.005*u, x, y, lens, bias)
        q = m.to_quaternion()
        if prev is not None and q.dot(prev) < 0:
            q.negate()
        prev = q
        cam.location, cam.rotation_quaternion = m.translation, q
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
        data.dof.focus_distance = focus
        data.dof.keyframe_insert('focus_distance', frame=f)
    _linear(cam)
    _linear(data)


def _instruments():
    # Reconstruct the last trim before the first contact. The blue package
    # bakes bearing play on delta Z at frame intervals. Apply the trim on
    # that same channel, retaining its vibration and final gauge readings.
    def fall(f, start, end):
        t = min(1., max(0., (f-start)/(end-start)))
        return (1-t)**2 * (1+2*t)

    def thrust(f):
        return .0508/100 * (11.8*fall(f,-3,25) - .95*exp(-((f-27)/8)**2))

    def fuel_temp(f):
        return -.0508/60 * 3.1*fall(f,-8,57)

    def trim(obj, change):
        fc = obj.animation_data.action.fcurves.find('delta_location', index=2)
        for key in fc.keyframe_points:
            key.co.y += change(key.co.x)
        fc.update()

    cmd = B.ob('BLUE_P1.Follower THRUST')
    trim(cmd.parent, thrust)
    # Command leads the engine by a tenth of a second. The right hand
    # arrow is parented to the left and therefore needs only the difference.
    trim(cmd, lambda f: thrust(f+2.4)-thrust(f))
    oxid = B.ob('BLUE_P1.Follower TEMP')
    trim(oxid.parent, fuel_temp)
    trim(oxid, lambda f: -fuel_temp(f))


def _finishes():
    # Different batches of enamel on the instrument casting and panel.
    # Retint both ends of the baked-in mottling, under the wear and gloss.
    def paint(name):
        nodes = bpy.data.materials['BLUE_P1.'+name].node_tree.nodes
        return next(n for n in nodes if n.type == 'MIX_RGB' and
                    n.blend_type == 'MIX' and not n.inputs[1].is_linked)

    for s in list(paint('Meter grey').inputs)[1:3]:
        h, sat, v = rgb_to_hsv(*s.default_value[:3])
        s.default_value = (*hsv_to_rgb(h-8/360, sat*.88, v), 1.)
    # The slightly amber tape stock and the ink sit *under* the glass.
    tape = paint('Indicator tapes')
    tape.inputs[1].default_value = shared._rgba('F4F1E6')
    tape.inputs[2].default_value = shared._rgba('D6CEBD')
    for s in list(paint('ND').inputs)[1:3]:
        s.default_value = tuple(c*t for c,t in zip(s.default_value,(1.57,1.38,1.16,1)))

    # Shape transmission through the original fluted die. Preserve its
    # off-axis coil image and let the bowl around it stay distinctly blue.
    # Both caps retain the same 0 / 2.54 stepped electrical circuit.
    glass = bpy.data.materials[B.CONTACT_MAT].node_tree.nodes['Principled BSDF']
    ramp = glass.inputs['Emission Color'].links[0].from_node.color_ramp
    for s, gain in zip(ramp.elements, (1.,.83,.53,.345,.675,.98)):
        s.color = tuple(c*gain for c in s.color[:3])+(1.,)


def _source(scene, name, pos, target, watts, rgb, spread, w, h=0, swivel=0):
    """Light cuts expressed in millimetres relative to the lamp face."""
    data = bpy.data.lights.new('S2_'+name, 'AREA')
    ob = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(ob)
    ob.parent = B.ob('CAB_Core.Panel1')
    ob.location = CAP + Vector(pos)*.001
    ob.rotation_euler = (Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    ob.rotation_euler.rotate_axis('Z', radians(swivel))
    data.color, data.energy = rgb, watts
    data.shape = 'RECTANGLE' if h else 'DISK'
    data.size = w*.001
    if h:
        data.size_y = h*.001
    data.spread = radians(spread)
    data.cycles.max_bounces = 1
    return data


def _light(scene):
    # Subdue the broad wash. Split out three contributions from the cabin
    # practicals, so the surface and its reflection can be metered separately.
    for name, gain in (('PORT_LAMP_Reading',.243), ('CHECK_LAMP_Panel',.975)):
        ob = scene.objects.get(name)
        if ob and ob.type == 'LIGHT':
            ob.data.energy *= gain
            # At this scale we need the practical and its first return.
            ob.data.cycles.max_bounces = 1
    scene.view_settings.exposure = 2.16
    _source(scene, 'Reading louvre', (-75,-50,79), (-6,9,14), .00254,
            (1,.65,.41), 28.5,57,10,-4)
    _source(scene, 'Panel reflection', (115,-93,-63), (48,6,-21), .00043,
            (.724,.894,1), 33,40,11,-15)
    _source(scene, 'Bounced dials', (130,-94,102), (44,8,-11), .00309,
            (1,.663,.396), 40,61,18,9)
    # Light returning off the glass to the ferrule, on the same circuit as
    # the two shared caps. No light at all until first contact, even at f35.
    halo = _source(scene, 'Ferrule return', (3,-22,0), (8,5,1), 0.,
                   (.036,.305,1), 155,24)
    for j, value in ((B.BLUE-1,0.), (B.BLUE,.00156), (B.CUTOFF,0.)):
        halo.energy = value
        halo.keyframe_insert('energy', frame=B.local('S2',j))
    for fc in halo.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'CONSTANT'


def _lead():
    # One flexible loom beside the checklist. The bend continues well
    # beyond both edges of the insert. All parallax is from the mount.
    kit = shared._Kit('S2_Loom')
    mat = kit.mat('Rubberised braid', '5A352C', .04, .39)
    tie = kit.mat('Wax lacing', 'AA9979', .03, .53)
    tape = kit.mat('Chafe guard', '373439', .035, .36)
    panel = B.ob('CAB_Core.Panel1')
    def point(t):
        return Vector((-75.1-4.3*t+2.9*t*t, -94-11.7*t, 65+39*t))*.001
    def skin(t,phi,r):
        tangent = (point(t+.001)-point(t-.001)).normalized()
        u = tangent.cross(Vector((0,1,0))).normalized()
        v = tangent.cross(u)
        radius = (r+.135*sin(5*phi+t*2.4)+.081*cos(3*phi+t*4.1)+.18*sin(4*t+.51))*.001
        return point(t) + radius*(cos(phi)*u+sin(phi)*v)
    kit.tube('Lead', [point(i/40) for i in range(-74,75)], .0057, mat, panel, res=3)
    # Short reinforced sleeve, canted edge where the last wrap ends.
    ring = 36
    verts, faces = [], []
    for j in range(20):
        for i in range(ring):
            a = tau*i/ring
            t = .022*sin(a+.9) + j*.026 - .72
            r = 5.92 + .01*j + .096*sin(tau*j/5)
            verts.append(skin(t,a,r))
            if j:
                k = (j-1)*ring
                l = (i+1)%ring
                faces.append((k+i,k+l,k+l+ring,k+i+ring))
    kit.mesh('Guard',verts,faces,tape,panel,smooth=True)
    for j in range(3):
        loop = [skin(-.32+.0175*j+.021*sin(tau*i/ring+.9),
                     tau*i/ring,6.346) for i in range(ring)]
        kit.tube('Binding', loop, .000359, tie, panel, cyclic=True, res=2)


def apply():
    scene = bpy.context.scene
    _handles()
    _camera(scene)
    _instruments()
    _finishes()
    _light(scene)
    _lead()
    filmlook.quality(scene, 'close')
    filmlook.motion_blur(scene, .5)
    scene.frame_set(1)
