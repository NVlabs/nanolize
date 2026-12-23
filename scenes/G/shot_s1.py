"""G / Against the motion. Outer camera in the LM frame, 36 mm gate."""
from math import radians, sin
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

import base
import filmlook

SUBJECT = Vector((0., 0., 2.42))
UP = Vector((0., 1., 0.))
LENS = 36.35


def _attitude(eye, bank, x, y, focal):
    """Sight the skirt at (x,y), fractional frame from upper left."""
    back = (eye - SUBJECT).normalized()
    right = UP.cross(back).normalized()
    level = Matrix((right, back.cross(right), back)).transposed().to_quaternion()
    line = Vector(((x-.5)*36, (.5-y)*20.25, -focal))
    return (level @ Quaternion((0,0,1), radians(bank))
            @ line.rotation_difference(Vector((0,0,-1))))


def _move(frame):
    t = (frame - 1.) / 70.
    d = max(0., frame - base.PDI) / 24.
    # Continue on the old orbit as Eagle begins accelerating in +Z.
    # 13 percent of 43.9 kN, approximately 15.15 tonnes at ignition.
    lost = .5 * .13 * 43900. / 15150. * d*d
    # Rise just far enough that the near probe passes below the nozzle.
    eye = Vector((-18.30-1.77*t, 3.215+.32*t, -11.02+2.414*t-lost))
    x = .582-.095*t+.030*lost
    y = .449+.024*t-.015*lost
    return eye, -14.55-3.2*t, x, y


def _camera(sc):
    cam = sc.camera
    lens = cam.data
    cam.animation_data_clear()
    lens.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = 36.
    lens.lens = LENS
    lens.clip_end = 1e9
    lens.dof.focus_object = None
    lens.dof.focus_distance = 23.
    filmlook.dof(cam, 'wide', fstop=9.)
    last = None
    for f in range(-8,81):
        eye, bank, x, y = _move(f)
        q = _attitude(eye, bank, x, y, LENS)
        if last is not None and q.dot(last) < 0:
            q.negate()
        last = q
        cam.location = eye
        cam.rotation_quaternion = q
        cam.keyframe_insert('location',frame=f)
        cam.keyframe_insert('rotation_quaternion',frame=f)
    base._linear(cam)


def _light(sc, name, kind, rgb):
    data = bpy.data.lights.new('S1_' + name, kind)
    ob = bpy.data.objects.new(data.name, data)
    sc.collection.objects.link(ob)
    data.color = rgb
    data.cycles.max_bounces = 0
    return ob


def _return(sc, name, source, target, size, spread, power, rgb):
    """Small, directional reflections. No change to the solar key or sky."""
    ob = _light(sc, name, 'AREA', rgb)
    ob.location = source
    ob.rotation_euler = (Vector(target)-Vector(source)).to_track_quat('-Z','Y').to_euler()
    data = ob.data
    data.shape = 'RECTANGLE'
    data.size, data.size_y = size
    data.spread = radians(spread)
    data.energy = power
    return ob


def _curves(owner):
    # Blender can slot object.location and light.energy into the same
    # action. Work only on the channels belonging to this ID.
    ad = owner.animation_data
    if ad and ad.action and ad.action_slot:
        for layer in ad.action.layers:
            for strip in layer.strips:
                channels = strip.channelbag(ad.action_slot)
                if channels:
                    yield from channels.fcurves


def _limb():
    """Trim the reconstructed initial attitude, preserving local Sun and orbit."""
    # Just above level along the thrust axis. The Sun, Moon and Earth stay
    # rigidly together in the turning ENU frame throughout this take.
    trim = (Quaternion((0,0,1), radians(-4.12)) @
            Quaternion((1,0,0), radians(1.8)))
    base.sky_parent().delta_rotation_quaternion = trim
    moon = bpy.data.objects.get('MARE_Sea.Relief')
    if not moon:
        return
    nt = moon.active_material.node_tree
    for node in nt.nodes:
        if node.label == 'Angle from the 5770 K Sun':
            # Match the shader's phase angle to the new world direction.
            direction = node.inputs[1]
            for f in base.SKY_KEYS:
                direction.default_value = trim @ base.sun_dir(f)
                direction.keyframe_insert('default_value',frame=f)
            base._linear(nt)
        elif node.type == 'BUMP':
            node.inputs['Distance'].default_value *= 1.28
        elif node.type == 'TEX_VORONOI' and node.inputs['Scale'].default_value > 15000:
            # Only tighten the finest generation of overlapping impacts.
            node.inputs['Scale'].default_value *= 1.42
    # Separate young ejecta from old flows. Both attributes were built in
    # lunar coordinates so this relief and colour move with the terrain.
    for field, gain, pivot, low, high in (
            ('MARE_Basalt', 2.35, 0., -.12, .12),
            ('MARE_Fresh', 1.19, 1., .45, 2.25)):
        attr = moon.data.attributes.get(field)
        if attr:
            a = np.empty(len(attr.data), dtype=np.float32)
            attr.data.foreach_get('value',a)
            a = np.clip((a-pivot)*gain+pivot,low,high)
            attr.data.foreach_set('value',a)
    moon.data.update()


def _blankets():
    # Keep the photographed folds and the broader pleats. Break up the
    # highlight between them with finer creasing in the existing normal.
    stock = ('Kapton', 'Copper double turn', 'Five mil cut', 'Straw roll',
             'Nickel blanket', 'Folded shield', 'Top nickel', 'Light gauge foot film')
    for m in bpy.data.materials:
        if not m.use_nodes or not m.name.startswith('SKIRT_LM.'):
            continue
        if not m.name.partition('.')[2].startswith(stock):
            continue
        for node in m.node_tree.nodes:
            if node.type == 'TEX_VORONOI':
                node.inputs['Scale'].default_value = 42.
            elif node.type == 'MAP_RANGE':
                node.inputs[3].default_value -= .012
                node.inputs[4].default_value += .047
            elif node.type == 'BUMP' and node.inputs['Height'].is_linked:
                if node.inputs['Height'].links[0].from_node.type == 'TEX_VORONOI':
                    node.inputs['Distance'].default_value *= .785


def _firing(stem, j):
    """Read the existing valve envelope, including the staggered tails."""
    mat = bpy.data.materials.get('LIFE_EMIT_' + stem + ' ' + str(j+1))
    if not mat or not mat.use_nodes:
        return []
    nt = mat.node_tree
    rad = next((n for n in nt.nodes if n.label == 'Radiance'), None)
    if not rad:
        return []
    path = rad.outputs[0].path_from_id('default_value')
    fc = next((c for c in _curves(nt) if c.data_path == path), None)
    if not fc:
        return []
    return [tuple(p.co) for p in fc.keyframe_points]


def _jets(sc):
    for j,(x,y,z) in enumerate(base.RCS[:2]):
        bursts = _firing('Settle', j)
        trims = _firing('Trim', j)
        if not bursts:
            continue
        # A reflected tap picks out the nozzle band and the black guard.
        # Change outlets in the dark interval between settling and trim.
        lamp = _light(sc,'Quad_' + str(j+1),'POINT',(1.,.63,.358))
        d = lamp.data
        d.shadow_soft_size = .059
        sign = 1 if y > 0 else -1
        lamp.location = (x-.062,y+sign*.032,z-.392)
        lamp.keyframe_insert('location',frame=30)
        lamp.location = (x-.037,y+sign*.39,z-.035)
        lamp.keyframe_insert('location',frame=50)
        for f,p in bursts + [key for key in trims if key[0]>30.]:
            d.energy = p * 7.6
            d.keyframe_insert('energy', frame=f)
        for curve in _curves(d):
            for key in curve.keyframe_points:
                key.interpolation = 'LINEAR'


def _light_balance(sc):
    sc.view_settings.exposure += .08
    # The print toe in the cabin opens shadow detail well beyond the
    # amount the unlit side of the ship should give us outdoors.
    toe = sc.node_tree.nodes.get('LOOK_Return') if sc.node_tree else None
    if toe:
        toe.inputs[0].default_value = .0032
    # The pressure shell is closed. Exclude the interior work lights from
    # the light tree for this exterior, including the two pane returns.
    for ob in sc.objects:
        if ob.name.startswith('LOOK_') and ob.type == 'LIGHT' and ob.data.type == 'AREA':
            ob.hide_render = True
    # Let the first light catch the weld on the far wall of the skirt.
    core = bpy.data.lights.get('LIFE_LAMP_Core')
    if core:
        for fc in _curves(core):
            if fc.data_path == 'energy':
                for key in fc.keyframe_points:
                    key.co.y *= 3.8
                fc.update()
    # The outer ladder rail sees a bright patch of the mare. Keep the
    # reflection narrow enough to run off the rail as the angle changes.
    mare = _return(sc,'Mare',(-10.93,-7.28,8.32),(-.254,-3.738,1.797),
                   (3.68,2.4),68,.77,(.928,.974,1.))
    mare.data.shape = 'ELLIPSE'
    _return(sc,'Nickel',(-.29,1.39,1.417),(-.57,.368,.65),
            (.78,.117),68,.125,(.9,.95,1.))
    clip = _return(sc,'Clip',(-1.34,-1.48,.28),(-.603,-.219,1.31),
                   (.13,.085),30,.17,(1.,.65,.38))
    # Pick up the same transient on the spring and the turned-back foil.
    if core:
        for fc in _curves(core):
            if fc.data_path == 'energy':
                for f, power in (tuple(p.co) for p in fc.keyframe_points):
                    clip.data.energy = .145 + .21*power
                    clip.data.keyframe_insert('energy',frame=f)
        base._linear(clip.data)
    # The sprung rib looks toward the top of the near downlock at maximum
    # deflection. Let it cross this fixed reflection, then fall dark.
    fleck = _return(sc,'Downlock',(-2.88,.967,1.19),(-.638,-.23,1.26),
                    (.194,.067),26,.016,(1.,.902,.805))
    fleck.data.shape = 'ELLIPSE'
    fleck.rotation_euler.rotate_axis('Z', radians(79.))
    _jets(sc)
    # Preserve the gas falloff and the dark side of the throat.
    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.name.startswith('LIFE_EMIT_'):
            continue
        trim = mat.node_tree.nodes.get('LOOK_Trim')
        if not trim:
            continue
        for stem, multiplier in (('Guard',2.15),('Nickel',2.25),
                                 ('Settle',1.55),('DPS throat',5.75),
                                 ('DPS rarefaction',1.42)):
            if mat.name.startswith('LIFE_EMIT_' + stem):
                trim.inputs[1].default_value *= multiplier


def _handles():
    """Continue orbital motion through the edit handles, ahead of the S2 jump."""
    items = [bpy.data.objects.get(n) for n in
             ('BASE_ENU','LOOK_Sun','BASE_LAMP_Sun','MARE_Sea.Moon','HOME_Orb.Earth')]
    items += [m.node_tree for m in bpy.data.materials
              if m.name.startswith('MARE_') and m.use_nodes]
    for obj in items:
        if not obj:
            continue
        for curve in _curves(obj):
            if curve.range()[1] < 72 or curve.range()[0] > 1:
                continue
            # Work from the long baseline for the lunar radius. A metre
            # against a 1,737 km radius has limited precision in float32.
            a, b, c = (curve.evaluate(f) for f in (1,36,71))
            before = a - (b-a)*10/35
            after = c + (c-b)*10/35
            for k in reversed(curve.keyframe_points):
                if k.co.x > 71.001:
                    k.co.x += 10.
            curve.update()
            for f, value in ((-9., before), (81., after)):
                key = curve.keyframe_points.insert(f, value)
                key.interpolation = 'LINEAR'
            curve.update()
    # The secondary pass is a free-running vibration with 216 frames
    # available. Give the probes and loose foil a full lead-in as well.
    for obj in bpy.data.objects:
        ad = obj.animation_data
        if not ad or not ad.action or not ad.action.name.startswith('MO_SKIRT_'):
            continue
        for fc in _curves(obj):
            for k in fc.keyframe_points:
                k.co.x -= 10
            fc.update()
    # Continue the existing small firing fluctuations up to the tail cut.
    owners = [bpy.data.lights.get('LIFE_LAMP_Core')]
    owners += [m.node_tree for m in bpy.data.materials
               if m.name.startswith('LIFE_EMIT_DPS') and m.use_nodes]
    for owner in owners:
        if not owner:
            continue
        for fc in _curves(owner):
            if fc.data_path != 'energy' and 'Radiance' not in fc.data_path:
                continue
            value = sum(fc.evaluate(f) for f in range(53,72))/19
            for f in range(73,82):
                t = f-base.PDI
                fine = .068*sin(2.27*t+.15*sin(.72*t)) + .038*sin(2.92*t+.55)
                k = fc.keyframe_points.insert(f, value*(1+fine))
                k.interpolation = 'LINEAR'
            fc.update()


def apply():
    sc = bpy.context.scene
    _camera(sc)
    _limb()
    _blankets()
    _handles()
    _light_balance(sc)
    samples = sc.cycles.samples
    filmlook.quality(sc, 'wide', threshold=.04)
    # The exterior has only one important diffuse return, from the mare.
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 3
    sc.cycles.samples = samples
    filmlook.motion_blur(sc, .5)
    sc.frame_set(sc.frame_current)
