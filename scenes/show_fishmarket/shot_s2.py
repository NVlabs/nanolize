"""The First Weighing | The vacant stall."""
import math
import bpy
from mathutils import Vector
import filmlook, craft

LENS = 26.
PATH = (
    (1,   (.783, -3.105, 2.227), (-.055,-.040,.916), 3.22),
    (120, (.447, -2.955, 2.209), (.118,-.040,.982), 3.03),
)


def _curves(owner):
    # Blender 4.5 can slot the object and its data in one action.
    ad = owner.animation_data
    if ad and ad.action and ad.action_slot:
        for layer in ad.action.layers:
            for strip in layer.strips:
                bag = strip.channelbag(ad.action_slot)
                if bag:
                    yield from bag.fcurves


def _camera(scene):
    cam = scene.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    data.lens = LENS
    data.dof.focus_object = None
    data.dof.aperture_blades = 7
    # Keep the level horizon. The bearing changes as we slide past the boxes.
    for fr, pos, aim, focus in PATH:
        cam.location = pos
        cam.rotation_euler = (Vector(aim) - Vector(pos)).to_track_quat('-Z','Y').to_euler()
        cam.keyframe_insert('location',frame=fr)
        cam.keyframe_insert('rotation_euler',frame=fr)
        data.dof.focus_distance = focus
        data.dof.keyframe_insert('focus_distance',frame=fr)
    # Offset the head by just a few pixels over the course of the move.
    craft.sway(cam, 'rotation_euler', 0, .00125, 39, 183, frame=120)
    craft.sway(cam, 'rotation_euler', 2, .00102, 49, 54, frame=120)
    for ob in (cam, data):
        ob.animation_data.action.name = 'S2_Dolly and focus'
        for fc in _curves(ob):
            fc.extrapolation = 'LINEAR'
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'
    filmlook.dof(cam, 'medium', fstop=8.0)


def _trim(name, stops):
    obj = bpy.data.objects.get(name)
    if obj and obj.type == 'LIGHT':
        obj.data.exposure += stops
        return obj.data


def _return(scene, name, pos, target, size, colour, watts, spread):
    data = bpy.data.lights.new("S2_" + name, 'AREA')
    data.shape = 'RECTANGLE'
    data.size, data.size_y = size
    data.spread = math.radians(spread)
    data.color, data.energy = colour, watts
    data.cycles.max_bounces = 1
    obj = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(obj)
    obj.location = pos
    obj.rotation_euler = (Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    return obj


def _follow_tube(*reflections):
    """Match the failing starter. Leave the steady part of the skylight."""
    tube = bpy.data.objects.get('RIG_LAMP_Tube_01')
    if not tube or tube.type != 'LIGHT':
        return
    energy = next((c for c in _curves(tube.data) if c.data_path == 'energy'), None)
    if energy is None:
        return
    keys = [tuple(k.co) for k in energy.keyframe_points]
    peak = max((v for _, v in keys), default=0.)
    if peak <= 0.:
        return
    for light, share in reflections:
        ld = light.data
        full = ld.energy
        for frame, value in keys:
            ld.energy = full * (1. - share * (1. - value / peak))
            ld.keyframe_insert('energy', frame=frame)
        ld.animation_data.action.name = light.name + ' starter'
        for curve in _curves(ld):
            for k in curve.keyframe_points:
                k.interpolation = 'LINEAR'


def _light(scene):
    scene.view_settings.exposure += .085
    # Let the board see the bulb, but concentrate more of the shade's
    # return within the width of the three trays. Keep its actual pendulum.
    _trim('RIG_LAMP_Bulb_00', -.12)
    reflector = _trim('LOOK_Enamel return', .91)
    if reflector and reflector.type == 'SPOT':
        reflector.spot_size = math.radians(45.)
        reflector.spot_blend = .90
        reflector.color = (1.,.736,.51)
    _trim('LOOK_Light off the flags', .43)
    # Thin reflections of the fluorescents and the open seaward side.
    silver = _return(scene, "Strip on silver", (-.434,.38,1.345), (-.22,-.26,.892),
                     (.51,.065), (.62,.79,1.), 1.49, 78.)
    _return(scene, "Basin on brass", (2.52,.476,1.415), (1.442,-.31,.69),
            (.154,.77), (.68,.912,1.), 5.8, 60.)
    _return(scene, "Quay bounce", (-1.76,-1.61,.38), (-.58,-.08,.421),
            (1.15,.32), (.47,.635,1.), 1.95, 84.)
    _return(scene, "Wet sill", (.74,-.63,.162), (.252,.008,.236),
            (.49,.185), (.53,.727,1.), .58, 74.)
    tea = _return(scene, "Tube on tea", (.488,-.095,1.42), (.178,.212,1.255),
                  (.21,.287), (.721,.932,1.), .48, 57.)
    _follow_tube((silver, .62), (tea, .84))
    _return(scene, "Hatch on shell", (-1.72,.07,1.34), (-1.02,-.34,.975),
            (.34,.083), (1.,.59,.32), 3.35, 73.)


def _pointer():
    hand = bpy.data.objects.get('TOOLS_Pointer')
    if hand:
        # The spring lags behind the pan and rests a fraction past zero.
        for fc in _curves(hand):
            if fc.data_path == 'rotation_euler' and fc.array_index == 1:
                for k in fc.keyframe_points:
                    t = k.co.x
                    k.co.y += .034 + .026 * math.sin(.687*t - 1.63)
                fc.update()


def apply():
    scene = bpy.context.scene
    budget = scene.cycles.samples
    try:
        filmlook.quality(scene, 'medium')
    finally:
        scene.cycles.samples = budget
    filmlook.motion_blur(scene, shutter=.38)
    scene.cycles.filter_width = 1.14
    _camera(scene)
    _light(scene)
    _pointer()
    scene.frame_set(scene.frame_current)
