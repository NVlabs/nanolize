"""Seven and a half inches · F344–503. All marks below are shot-local."""

from math import cos, pi, sin

import bpy
from mathutils import Vector

import craft
import filmlook


def _world(x, y, z):
    """Millimetres at the recorder station to aircraft coordinates."""
    return Vector((33.0 + x * .001, y * .001, z * .001))


def _camera(cam):
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    cam.rotation_mode = 'XYZ'
    d.sensor_fit, d.sensor_width, d.lens = 'HORIZONTAL', 36, 40
    d.dof.focus_object = None
    d.dof.aperture_blades = 8
    filmlook.dof(cam, 'close', 11.)

    # Enter from forward, low enough to clear the operator. Keep the take-up
    # spindle near the right third while the light moves across to meet it.
    # The small residual velocity carries the move through both cuts.
    previous = None
    for f in range(-1, 163):
        t = (f - 1) / 159.
        ease = .5 - .5 * cos(pi * t)
        u = .22 * t + .78 * ease
        v = .35 * t + .65 * ease
        u *= .58 + .42 * u
        eye = _world(-268 + 349*u, -719 + 125*v, -199 + 9*sin(pi*v) - 10*v)
        aim = _world(-11 + 70*u, -156, -405 - 24*u)
        ray = (aim - eye).normalized()
        cam.location = eye
        q = ray.to_track_quat('-Z', 'Y')
        cam.rotation_euler = q.to_euler('XYZ', previous) if previous else q.to_euler()
        previous = cam.rotation_euler.copy()

        # Follow the front lands of the two reels. Pull to the moving coils
        # on the last two beats, measured along the optical axis.
        focus = _world(-160 + 270*u, -163 - 12*sin(pi*u) - 9*u, -394)
        handover = .5 - .5*cos(pi * max(0., min(1., (f - 121) / 27.)))
        focus = focus.lerp(_world(82, -306, -390), handover)
        d.dof.focus_distance = (focus - eye).dot(ray)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        d.keyframe_insert('dof.focus_distance', frame=f)

    # Two to three pixels of compliance in the mount at 4K. Insert on the
    # existing last key so the noise modifier leaves all framing marks alone.
    craft.sway(cam, 'rotation_euler', 0, amplitude=.00083, frames_per_swing=39, seed=33, frame=162)
    craft.sway(cam, 'rotation_euler', 2, amplitude=.00060, frames_per_swing=47, seed=78, frame=162)


def _dial(name, ev):
    """Trim the visible filament downstream of the animated lamp and paper grain."""
    m = bpy.data.materials.get(name)
    if not m or not m.use_nodes:
        return
    nt = m.node_tree
    for node in list(nt.nodes):
        if node.type != 'BSDF_PRINCIPLED':
            continue
        power = node.inputs['Emission Strength']
        if power.is_linked:
            gain = nt.nodes.new('ShaderNodeMath')
            gain.name = 'S4_Glass'
            gain.operation = 'MULTIPLY'
            gain.location = (node.location.x - 180, node.location.y - 480)
            gain.inputs[1].default_value = 2.**ev
            nt.links.new(power.links[0].from_socket, gain.inputs[0])
            nt.links.new(gain.outputs[0], power)
        else:
            power.default_value *= 2.**ev


def _practicals():
    _dial('TAPE_EMIT_ScaleA', -.93)
    _dial('TAPE_EMIT_ScaleB', -.82)
    # This eye catches the aft window in the top edge of the right crystal.
    # Keep the card readable there. Preserve LIFE's envelope and both pilots.
    for name, ev in (
        ('LOOK_Aft_window', -3.7), ('LOOK_Paper_return', -2.15),
        ('LOOK_Slot_return', -.20), ('LOOK_Slot_bounce', -.62),
        ('TAPE_LAMP_Dial_1', -.34), ('TAPE_LAMP_Dial_2', -.25),
        ('LOOK_VU_bounce', -.29), ('LOOK_Keys', -1.42),
        ('LOOK_Deck_bounce', -1.42), ('LIFE_LAMP_Glint', 2.19),
    ):
        lamp = bpy.data.objects.get(name)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.exposure += ev


def _edge(name, src, target, milliwatts, w, h, colour, spread, parts=()):
    d = bpy.data.lights.new('S4_' + name, 'AREA')
    ob = bpy.data.objects.new(d.name, d)
    scene = bpy.context.scene
    scene.collection.objects.link(ob)
    ob.location = _world(*src)
    ob.rotation_euler = (_world(*target) - ob.location).to_track_quat('-Z', 'Y').to_euler()
    d.shape = 'ELLIPSE'
    d.size, d.size_y = .001*w, .001*h
    d.spread = pi * spread / 180
    d.energy, d.color = .001*milliwatts, colour
    d.cycles.max_bounces = 1
    if parts:
        names = tuple('TAPE_' + tag for tag in parts)
        group = bpy.data.collections.new(d.name + '_receivers')
        for receiver in scene.objects:
            if receiver.name.startswith(names):
                group.objects.link(receiver)
        ob.light_linking.receiver_collection = group
    return ob


def _feather(lamp):
    """Round off the image of the pane in the two bowed meter covers."""
    d = lamp.data
    d.shape = 'RECTANGLE'
    d.use_nodes = True
    nt = d.node_tree
    xy = nt.nodes.new('ShaderNodeTexCoord')
    xy.location = (-800, 0)
    centre = nt.nodes.new('ShaderNodeVectorMath')
    centre.location = (-586, 0)
    centre.operation = 'DISTANCE'
    centre.inputs[1].default_value = (.5, .5, 0)
    nt.links.new(xy.outputs['UV'], centre.inputs[0])
    remap = nt.nodes.new('ShaderNodeMapRange')
    remap.location = (-360, 0)
    remap.interpolation_type = 'SMOOTHERSTEP'
    for j, value in enumerate((.05, .5, 1., 0.)):
        remap.inputs[j + 1].default_value = value
    nt.links.new(centre.outputs['Value'], remap.inputs[0])
    nt.links.new(remap.outputs[0], nt.nodes['Emission'].inputs['Strength'])


def _returns():
    # Cool daylight reflected from the folds at the back of the cassette.
    _edge('Backfold', (-24, 95, -346), (-136, -97, -394),
          2.30, 107, 17, (.62, .867, 1.), 50)
    _edge('Cheek', (249, 94, -310), (133, -99, -394),
          1.52, 84, 12, (.91, .956, .98), 60)
    _edge('Spindle', (-298, -134, -322), (41, -112, -388),
          6., 29, 51, (.53, .74, 1.), 52,
          ('Arbor', 'Spinner', 'Button', 'Three ears', 'Lock', 'Scribe',
           'Wing', 'Hub', 'Shoulder', 'Rolled lip', 'High land'))
    # Meter light rakes the rubbed margins below the head shield.
    _edge('Oxide', (-48, -294, -404), (-104, -264, -400),
          4.2, 69, 5, (1., .6, .31), 75,
          ('Quarter inch', 'Guide', 'Collar', 'Journal', 'Stud', 'Head pin', 'Heel', 'Pinch'))
    # A weaker return from the silver switch plate catches the free span.
    _edge('KeyReflex', (-146, -285, -411), (-146, -264, -400),
          .32, 59, 4, (1., .81, .63), 103,
          ('Quarter inch', 'Guide', 'Collar', 'High polish'))
    pane = _edge('Window', (198, -564, -214), (100, -319, -377),
                 7.2, 203, 39, (.56, .81, 1.), 67,
                 ('Window', 'Step', 'Inlay', 'Lamp ferrule', 'Eyelet', 'Jewel cover'))
    pane.rotation_euler.rotate_axis('Z', .227)
    _feather(pane)


def apply():
    scene = bpy.context.scene
    _camera(scene.camera)
    _practicals()
    _returns()
    scene.view_settings.exposure += .09
    filmlook.quality(scene, 'close')
    filmlook.motion_blur(scene, .289)  # 104 degrees to resolve the leading spoke
    scene.frame_set(scene.frame_current)
