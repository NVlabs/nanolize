"""Still serving. Drift in from the blue stool towards the steam."""
import bpy
from mathutils import Vector

import base
import craft
import filmlook


# Frame, dolly position, sight line and lens focus in metres. Bias focus
# towards the front row so the water stays sharp through the entire push.
TRACK = (
    (1,   (3.205, -8.13, 2.010), (-.335, -2.17, 1.066), 5.84),
    (120, (2.075, -7.94, 1.965), (-.328, -2.17, .940), 5.92),
)


def _curves(block):
    anim = block.animation_data if block else None
    return anim.action.fcurves if anim and anim.action else ()


def _track(cam):
    cam.animation_data_clear()
    cam.data.lens = 36.
    dof = cam.data.dof
    dof.focus_object = None
    dof.aperture_blades = 8
    for frame, position, aim, focus in TRACK:
        cam.location = position
        cam.rotation_euler = (Vector(aim) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert('location', frame=frame)
        cam.keyframe_insert('rotation_euler', frame=frame)
        dof.focus_distance = focus
        dof.keyframe_insert('focus_distance', frame=frame)
        if frame == 1:
            craft.sway(cam, 'rotation_euler', 0, .00115, 43, 16)
            craft.sway(cam, 'rotation_euler', 2, .00130, 56, 91)
    for block in cam, cam.data:
        for curve in _curves(block):
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'
    filmlook.dof(cam, 'medium', 3.5)


def _soft(scene, label, loc, aim, size, rgb, watts):
    light = bpy.data.lights.new('S2_' + label, 'AREA')
    light.color = rgb
    light.energy = watts
    light.shape = 'RECTANGLE'
    light.size, light.size_y = size
    light.cycles.max_bounces = 1
    obj = bpy.data.objects.new(light.name, light)
    scene.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return obj


def _lighting(scene):
    scene.view_settings.exposure += .045
    # The shaded interior is lit by the practicals. Retain the breaks in
    # the blue sky on the wet pavers, with less flat cloud fill.
    if scene.world and scene.world.use_nodes:
        sky = scene.world.node_tree.nodes.get('Cloud light')
        if sky:
            sky.inputs['Strength'].default_value = .685
    paper = bpy.data.materials.get('LIFE_EMIT_Lantern')
    if paper:
        craft.principled(paper).inputs['Emission Strength'].default_value *= .69
    for name, ev in (('FRAME_LAMP_Pear', .30), ('FRAME_LAMP_Strip', -1.835),
                     ('LIFE_LAMP_Paperglow', -.18)):
        lamp = scene.objects.get(name)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.exposure += ev

    # Rake the steam from behind. Keep the reflection of the opal strip
    # off the front pane of the cabinet by lighting just inside the lip.
    rim = _soft(scene, 'Tube_return', (-1.485, -1.47, 2.155), (-.88, -2.13, 1.705),
                (.425, .155), (.809, 1., .949), 16.)
    rim.data.spread = 2.47
    _soft(scene, 'Case', (1.31, -2.211, 1.597), (1.36, -2.03, 1.20),
          (.63, .05), (1., .52, .225), .78)
    _soft(scene, 'Western_window', (-2.80, -3.85, 1.75), (-.6, -2.21, 1.17),
          (.27, .95), (1., .58, .32), 17.)
    _soft(scene, 'Sky_slit', (2.22, -3.22, 1.84), (1.3, -3.565, .94),
          (.19, 1.34), (.54, .74, 1.), 8.)

    pear = scene.objects.get('FRAME_LAMP_Pear')
    if not pear or not pear.parent:
        return
    # A small specular return from the glazed tiles below the counter.
    # Follow half of the bulb excursion so it breaks on each new wave.
    light = _soft(scene, 'Glaze', (1.127, -3.103, .836), (1.31, -3.63, .655),
                  (.064, .064), (1., .556, .245), .425)
    light.data.shape = 'DISK'
    tracking = light.constraints.new('COPY_LOCATION')
    tracking.target = pear
    tracking.use_y = tracking.use_z = False
    tracking.use_offset = True
    tracking.influence = .42
    light.location.x -= tracking.influence * base.BULB[0]

    # The shade sends a soft moving pool across the cutting board and stove.
    pool = _soft(scene, 'Spun_shade', (.51, -2.085, 2.006), (-.87, -2.205, 1.195),
                 (.29, .155), (1., .682, .385), 24.)
    pool.data.shape = 'ELLIPSE'
    pool.data.spread = 1.09
    pool.parent = pear.parent
    pool.location -= pear.parent.location


def _gain(curve, amount):
    for key in curve.keyframe_points:
        key.co.y *= amount
        key.handle_left.y *= amount
        key.handle_right.y *= amount
    curve.update()


def _gusts():
    # Match the binding and the canvas to the same gust. Preserve the
    # weighted valleys where each bead hangs, and the drain notch.
    for keys in bpy.data.shape_keys:
        if not keys.name.startswith('FRAME_WetHem'):
            continue
        for block in keys.key_blocks:
            if block.name.startswith('Lift_'):
                block.slider_min, block.slider_max = -1.6, 1.6
        for fc in _curves(keys):
            if 'Lift_' in fc.data_path:
                _gain(fc, 1.31)
    for fc in _curves(bpy.data.objects.get('FRAME_PorcelainRose')):
        if fc.data_path == 'rotation_euler' and fc.array_index == 1:
            _gain(fc, 1.42)


def _catch(mat, label, strength):
    """Give the thin moving edge a glint of open sky that survives sampling."""
    if not mat.use_nodes:
        return mat
    out = next((n for n in mat.node_tree.nodes
                if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
    if not out or not out.inputs['Surface'].is_linked:
        return mat
    copy = mat.copy()
    copy.name = 'S2_' + label
    copy.cycles.emission_sampling = 'NONE'
    nt = copy.node_tree
    out = nt.nodes[out.name]
    surface = out.inputs['Surface']
    original = surface.links[0].from_socket

    def node(typ, x, y):
        n = nt.nodes.new('ShaderNode' + typ)
        n.location = (x, y)
        return n

    link = nt.links.new
    geom = node('NewGeometry', 0, -810)
    dot = node('VectorMath', 185, -810)
    dot.operation = 'DOT_PRODUCT'
    dot.inputs[1].default_value = (-.354, -.933, .067)
    link(geom.outputs['Normal'], dot.inputs[0])
    rim = node('MapRange', 375, -810)
    rim.interpolation_type = 'SMOOTHSTEP'
    rim.inputs['From Min'].default_value = .841
    rim.inputs['From Max'].default_value = .996
    rim.inputs['To Max'].default_value = strength
    link(dot.outputs['Value'], rim.inputs['Value'])
    streak = node('Emission', 570, -510)
    streak.inputs[0].default_value = (.77, .927, 1., 1.)
    link(rim.outputs[0], streak.inputs[1])
    add = node('AddShader', 780, -260)
    link(original, add.inputs[0])
    link(streak.outputs[0], add.inputs[1])
    link(add.outputs[0], surface)
    out.location = (985, -260)
    return copy


def _drip(scene):
    mats = {}
    for ob in scene.objects:
        hero = ob.name.startswith('BASIN_Runoff')
        run = ob.name.startswith('LIFE_Hemshed')
        if not (hero or run) or ob.type != 'MESH' or not ob.active_material:
            continue
        if hero not in mats:
            mats[hero] = _catch(ob.active_material, 'Raindrop' if hero else 'Bead',
                                4.85 if hero else 1.4)
        ob.material_slots[ob.active_material_index].link = 'OBJECT'
        ob.active_material = mats[hero]
        # Widen the falling bead only. Timing, vertical stretch and entry
        # height stay in sync with the dimple, crown and sound.
        if hero:
            for fc in _curves(ob):
                if fc.data_path == 'scale' and fc.array_index != 2:
                    _gain(fc, 1.49)


def _steam():
    # Leave windows through the backlit plume for the swinging utensils.
    mat = bpy.data.materials.get('LIFE_Steam')
    if not mat or not mat.use_nodes:
        return
    for n in mat.node_tree.nodes:
        if n.label == 'Steam density' and n.type == 'MATH' and n.operation == 'MULTIPLY':
            for sock in list(n.inputs)[:2]:
                if not sock.is_linked:
                    sock.default_value *= .662


def _finishes():
    # Work upstream of the grime and rain layers so repairs and patina
    # keep their original pigments. Each bolt of cloth has aged differently.
    pigments = {
        'Jade': (.156, .201, .131), 'Fluted': (.129, .175, .157),
        'Red': (.303, .091, .046), 'Canvas': (.137, .179, .078),
        'Duck': (.048, .133, .109), 'Bottle': (.042, .081, .091),
        'Hemp': (.371, .264, .157), 'Salt': (.293, .213, .186),
        'Sail': (.262, .295, .221), 'Glaze2': (.586, .498, .378),
        'Glaze3': (.49, .378, .337), 'Glaze5': (.337, .404, .299),
    }
    # Original mask multipliers for worn boards, tile edges and fabric.
    batches = {'Jade': (.16, .64), 'Fluted': (.16, .87), 'Red': (.16, .69),
               'Canvas': (.61, .59), 'Duck': (.61, .74), 'Hemp': (.61, .89),
               'Salt': (.61, .62), 'Sail': (.61, .56), 'Bottle': (.61, .83)}
    for i, fraction in enumerate((.57, .72, .95, .65, .83, .91, .79, .68)):
        batches['Glaze'+str(i)] = (.216, fraction)
    for name, (weight, fraction) in batches.items():
        mat = bpy.data.materials.get('FRAME_' + name)
        if not mat or not mat.use_nodes:
            continue
        for n in mat.node_tree.nodes:
            if n.type == 'RGB' and name in pigments:
                n.outputs[0].default_value = (*pigments[name], 1.)
            if n.type == 'MATH' and n.operation == 'MULTIPLY':
                for sock in list(n.inputs)[:2]:
                    if not sock.is_linked and abs(sock.default_value - weight) < .00001:
                        sock.default_value *= fraction
            if n.type == 'BUMP':
                n.inputs['Strength'].default_value *= .5 + .5 * fraction


def apply():
    scene = bpy.context.scene
    _track(scene.camera)
    _lighting(scene)
    _gusts()
    _drip(scene)
    _steam()
    _finishes()
    cap = scene.cycles.samples
    filmlook.quality(scene, 'medium')
    scene.cycles.samples = cap
    filmlook.motion_blur(scene, shutter=.24)  # 1/100 s at 24 fps
    scene.cycles.filter_width = 1.045
    scene.frame_set(scene.frame_current)
