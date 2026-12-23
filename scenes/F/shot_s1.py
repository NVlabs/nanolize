"""F · S1 · The slit. A nickel line turns into two facing ellipses."""
from math import cos, radians, sin

import bpy
from mathutils import Vector

import base
import filmlook


PRIME = 40.0
STOP = 13.0


def _travel(f, v0, v1, start, end):
    """Distance from f1, easing between two coasting speeds."""
    blend = (f-start)/(end-start)
    t = max(0., min(1., blend))
    return v0*(f-1) + (v1-v0)*(end-start)*(t**3*(1.-.5*t)+max(0., blend-1.))


def _path(f):
    """Metres in the release frame, with continuous motion across both cuts."""
    t = (f - 1) / (base.FRAMES['S1'] - 1)
    u = .66 * t + .34 * t * t * (3 - 2 * t)
    axis = base.A0

    # Start high enough to see the limb just left of the joined collars.
    # Come level at release, then let the horizon run into the new space.
    station = .158 - _travel(f, .00915, .00265, 31., 57.)
    # Ease into the downward move from the head handle. Keep the shadow
    # below the limb clear for the date even before the first edit.
    lead = 2.12 * max(0., (7.-f)/14.)**2
    elevation = radians(37.12 - lead - _travel(f, .376, .011, 23., 53.))
    radial = base.Y * cos(elevation) + base.Z * sin(elevation)
    radial = (radial - axis*radial.dot(axis)).normalized()
    eye = radial * (2.407 + _travel(f, -.0062, .0013, 24., 58.)) + axis * station

    # The real gap opens at f19. Blend the onset of the tiny midpoint
    # drift in the camera aim only. Leave the two vehicle keys untouched.
    df = f - base.RELEASE
    elapsed = max(0., df+6.)**2 / 24. if df < 6 else df
    target = -axis * (.07 * base.KICK * elapsed / base.FPS)
    x, y = .629 - .064*u, .429 + .031*u
    ray = Vector((36 * (x-.5), 20.25 * (.5-y), -PRIME)).normalized()
    q = base.orientation(eye, target, -base.Z, 55.1 - 3.2*u)
    rotation = q @ ray.rotation_difference(-base.Z)

    # Start on the outside of the ferrules. Include the far side of
    # Columbia's bore just as it comes into view. Measure along the lens axis.
    offset = .18 + .05*u + .225 * (1. - base.smooth((f+4.)/26.))
    distance = (eye - target - radial * offset).dot(rotation @ base.Z)
    return eye, rotation, distance


def _print(sc):
    """Open the very bottom of the curve where only lunar return reaches."""
    if not sc.use_nodes:
        return
    tree = sc.node_tree
    nodes = tree.nodes
    dark = nodes.get('LOOK_Rim shadow')
    if dark:
        dark.inputs[2].default_value = (8.9, 8.9, 8.9, 1.)

    # The existing distance matte only prints the Moon. Add contrast
    # to the compressed crater walls without boosting their reflected light.
    far, mix = nodes.get('LOOK_Highlands'), nodes.get('LOOK_Print')
    if far and mix and not nodes.get('S1_Scarps'):
        x, y = far.location
        value = nodes['LOOK_Density'].outputs[0]
        rel = filmlook._math(tree, 'S1_Pivot', 'MULTIPLY', value, 10., x=x-180, y=y-360)
        contrast = filmlook._math(tree, 'S1_Relief', 'POWER', rel, .32, x=x+20, y=y-360)
        highlands = filmlook._mix(tree, 'S1_Scarps', 'MULTIPLY', far.outputs[0],
                                  contrast, x=x+280, y=y)
        tree.links.new(highlands, mix.inputs[2])


def _silver():
    # At this range shorten the crease scale in the rolled foil and
    # preserve harder reflected edges between the pressed margins.
    for name in ('CONE_Aluminized tape', 'CONE_Tape lap'):
        mat = bpy.data.materials.get(name)
        if not mat or not mat.use_nodes:
            continue
        for n in mat.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image and 'acg_foil002' in n.image.name:
                mapping = n.inputs['Vector'].links[0].from_node
                mapping.inputs['Scale'].default_value = 1./.376
            if n.type == 'MAP_RANGE' and n.label == 'Silver tape':
                if abs(n.inputs['To Min'].default_value-.645) < .001:
                    n.inputs['To Min'].default_value = .51
                    n.inputs['To Max'].default_value = .80


def _latches():
    # Let the fork and the hardened shoe separate in reflected light.
    # Keep the pressure marks and the differences between plated parts.
    for stock, rgb, metal in (
        ('Anodized recess', (.31, .286, .231), .57),
        ('Hardened seat', (.292, .327, .34), .70),
    ):
        mat = bpy.data.materials.get('SEAL_F.' + stock)
        if not mat or not mat.use_nodes:
            continue
        bs = mat.node_tree.nodes.get('Principled BSDF')
        if not bs:
            continue
        color = bs.inputs['Base Color']
        while color.is_linked:
            step = color.links[0].from_node
            if step.type != 'VECT_MATH' or step.operation != 'SCALE':
                break
            color = step.inputs[0]
        if not color.is_linked:
            color.default_value = rgb if color.type == 'VECTOR' else (*rgb, 1.)
            bs.inputs['Metallic'].default_value = metal


def apply():
    sc = bpy.context.scene
    _print(sc)
    _silver()
    _latches()
    cam = sc.camera
    cam.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'QUATERNION'
    lens = cam.data
    lens.animation_data_clear()
    lens.type = 'PERSP'
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = 36.
    lens.lens = PRIME
    lens.shift_x = lens.shift_y = 0.
    lens.clip_start = .018
    lens.clip_end = 1.e9
    lens.dof.focus_object = None
    lens.dof.aperture_blades = 9
    lens.dof.use_dof = True
    lens.dof.aperture_fstop = STOP
    prev = None
    for f in range(-9, base.FRAMES['S1'] + 11):
        eye, rotation, distance = _path(f)
        prev = base._key(cam, eye, rotation, f, prev)
        lens.dof.focus_distance = distance
        lens.dof.keyframe_insert(data_path='focus_distance', frame=f)
    for o in (cam, lens):
        base._linear(o)

    # The base samples the flight back to -1. Continue through the head handle.
    for name in (base.LM, base.CSM, base.MOON):
        ob = bpy.data.objects.get(name)
        if ob and ob.animation_data and ob.animation_data.action:
            for fc in ob.animation_data.action.fcurves:
                if fc.data_path in ('location', 'rotation_quaternion'):
                    fc.extrapolation = 'LINEAR'
    sc.frame_set(sc.frame_current)
    filmlook.quality(sc, 'close')
    filmlook.motion_blur(sc, shutter=.5)
