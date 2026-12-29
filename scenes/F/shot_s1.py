"""Bars 37 and 38. The broken thread of light resolves into three pairs of numerals."""
from math import pi, atan, atan2, asin, hypot, sin, cos

import bpy
import numpy as np
from mathutils import Euler, Vector
import base
import craft
import filmlook
import region_life
import shared


LENS = 24.
IRIS = 10.5
DIGITS = Vector(base.DIGITS)


def _aim(pos, u, v):
    # Level the horizon and put the readout at its mark on a 36 mm gate.
    d = (DIGITS-pos).normalized()
    a, b = (u-.5)*36/LENS, (.5-v)*20.25/LENS
    w = hypot(a, b, 1.)
    pitch = asin(d.z*w / hypot(1., b)) - atan(b)
    yaw = atan2(-d.x, d.y) + asin(a / (w*hypot(d.x,d.y)))
    return Euler((pi/2 + pitch, 0., yaw), 'XYZ')


def _pose(f):
    # Carry the draped instrument and the operator through the downbeat
    # of bar 38, then round the elbow into the space between them and UT.
    t = min(1., (f+4.)/116.)
    a = .5-.5*cos(pi*t)
    bow = sin(pi*a)
    # Lose a little forward speed as the line of windows goes by.
    drift = -.025*sin(2*pi*a)*bow
    pos = Vector((34.021 - .930*a + .115*bow + drift, -.927 + .260*a - .025*bow,
                  .479 - .076*a + .084*bow))
    pan = .5-.5*cos(pi*min(1., max(0., (f-54.)/48.)))
    tilt = .5-.5*cos(pi*min(1., max(0., (f-12.)/43.)))
    # Check the movement of the numbers as the clock takes focus.
    rot = _aim(pos, .876-.158*a-.019*sin(2*pi*a), .382+.164*tilt-.209*pan)
    axis = rot.to_matrix() @ Vector((0, 0, -1))
    # Measure along the lens axis. Start on the first two slits, pick up
    # the clock and let focus run slightly behind it to include the slide.
    depth = (DIGITS-pos).dot(axis)
    focus = depth + .260*(1-min(1.,a/.48))**2 + .013*a + .011*bow
    return pos, rot, focus


def _camera(cam):
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    d.sensor_fit, d.sensor_width = 'HORIZONTAL', 36.
    d.lens, d.shift_x, d.shift_y = LENS, 0., 0.
    d.dof.focus_object = None
    d.dof.aperture_blades = 8
    filmlook.dof(cam, 'wide', IRIS)
    for f in range(-2, 117, 2):
        cam.location, cam.rotation_euler, d.dof.focus_distance = _pose(f)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        d.keyframe_insert('dof.focus_distance', frame=f)
    for owner in (cam, d):
        for fc in base.action_curves(owner.animation_data.action):
            for k in fc.keyframe_points:
                k.interpolation = 'BEZIER'
                k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
            fc.update()
    # A heavy head with a trace of airframe drift.
    craft.sway(cam, 'rotation_euler', 0, .0012, 34, 39, frame=116)
    craft.sway(cam, 'rotation_euler', 2, .0014, 42, 72, frame=116)


def _return(sc, name, origin, dest, color, watts, size, cone, receiver=None, glossy=False):
    # Short throws inside this baffle need just the one bounce.
    label = 'S1_' + name
    d = bpy.data.lights.new(label, 'AREA')
    ob = bpy.data.objects.new(label, d)
    sc.collection.objects.link(ob)
    ob.location = origin
    ob.rotation_euler = (Vector(dest)-Vector(origin)).to_track_quat('-Z','Y').to_euler()
    d.shape = 'ELLIPSE'
    d.size, d.size_y = size
    d.spread = cone*pi/180.
    d.color, d.energy = color, watts
    d.cycles.max_bounces = 1
    ob.visible_glossy = glossy
    if receiver:
        group = bpy.data.collections.get(receiver)
        if group:
            ob.light_linking.receiver_collection = group
    return ob


def _spill(sc):
    # Sky grazing the window reveal and carrying across to the far lining.
    _return(sc, 'Port_32', (33.091,-1.226,.363), (32.92,-1.276,.314),
            (.29,.66,1.), .034, (.075,.126), 102, 'LINER')
    _return(sc, 'Far_ribs', (31.523,-1.186,.356), (31.224,1.107,.647),
            (.625,.788,.899), 2.75, (.33,.144), 69, 'LINER')
    # Cut the elbow from the seat and carry soft side light round the hair & far sleeve.
    _return(sc, 'Striped_sleeve', (32.117,-1.178,.257), (32.59,-.795,-.052),
            (.674,.875,.99), .114, (.130,.115), 42, 'HAND')
    _return(sc, 'Collar', (32.067,-.417,.463), (32.325,-.585,.218),
            (.68,.81,.91), .150, (.28,.16), 56, 'HAND', False)
    # The moving fold is on the side nearest the side glass.
    _return(sc, 'Lower_hem', (30.942,-1.223,.279), (30.585,-.732,-.139),
            (.69,.831,1.), .148, (.083,.142), 52, 'SIDE')
    # A thin return off the inner baffle to define the horizontal spindle.
    _return(sc, 'Guide', (33.012,-.335,.353), (33.123,-.294,.307),
            (.72,.859,.927), .013, (.039,.101), 84, 'LONDON', True)
    # An intercepted sliver of sky on the far stay. The travelling flat
    # picks it up under its own motion, twice a revolution.
    line = _return(sc, 'Splitter', (33.023,-.231,.402), base.SCAN,
                   (.70,.917,1.), .00153, (.016,.120), 116, 'LONDON', True)
    line.rotation_euler.rotate_axis('Z', -.165)
    line.data.cycles.max_bounces = 3
    uv, strength = region_life._pupil(line.data, region_life.SLIVER, region_life.ALONG)
    tree = line.data.node_tree
    tree.links.new(strength, tree.nodes['Emission'].inputs['Strength'])
    region_life._dispersion(line.data, uv['X'])


def _lights(sc):
    _spill(sc)
    # Balance the intercepted sky and the lamps inside the panel.
    for name, stops in (
            ('LOOK_Knuckle', -.59), ('LOOK_Knurl', -.38), ('LOOK_Paper_return', -1.16),
            ('LOOK_Paper', -.65), ('LOOK_Nib', -.47),
            ('LOOK_Cuff', -.48), ('LOOK_Drape_edge', .77), ('LOOK_Return_at_Aberdeen', .33),
            ('LOOK_Cryostat', -.94), ('LOOK_Aft_window', -.70),
            ('PANEL_LAMP_Meter', -.28), ('LOOK_Meter_skirt', -.53), ('LOOK_Carriage', .52),
            ('LIFE_LAMP_Guard', -1.06),
            # Keep the starboard liner behind the clock in the half-light.
            ('LOOK_Vessel_rim', -1.2), ('LOOK_Port_reveal', -1.34),
            ('LOOK_Clover', -.8), ('LOOK_Paris_bounce', -1.3),
            ('LOOK_Cell_rim', -.9), ('LOOK_Cell', -.9), ('LOOK_Vessel', -1.1)):
        ob = bpy.data.objects.get(name)
        if ob and ob.type == 'LIGHT':
            ob.data.exposure += stops

    # Keep LOOK_Cuff diffuse-only to avoid harsh blue temple glare while preserving cool rim
    cuff_l = bpy.data.objects.get('LOOK_Cuff')
    if cuff_l and cuff_l.type == 'LIGHT':
        cuff_l.visible_glossy = False

    # The meter backlight occupies much more screen area than the UT lamps.
    for name, stops in (('PANEL_EMIT_Dial', -.51), ('PANEL_EMIT_Lenses', -.33),
                        ('PANEL_EMIT_Carmine', .19)):
        lamp = bpy.data.materials.get(name)
        if lamp and lamp.use_nodes:
            p = craft.principled(lamp)
            if p and not p.inputs['Emission Strength'].is_linked:
                p.inputs['Emission Strength'].default_value *= 2**stops


def _trim():
    for name, tone, weight in (
            ('PANEL_QM.testlead', '#856353', .37),
            ('LONDON_Shop.testlead', '#865849', .44),
            ('PANEL_Slate', '#DED0A0', .60),
            ('PANEL_OldTape', '#D7C67F', .18),
            ('PANEL_Oxide', '#B9213D', .43)):
        mat = bpy.data.materials.get(name)
        if mat and mat.use_nodes:
            tree = mat.node_tree
            socket = craft.principled(mat).inputs['Base Color']
            src = craft._source(tree, socket)
            tree.links.new(craft._mix_color(tree, weight, src, shared._linear(tone)), socket)


def _setup_reach_groups(sc):
    """Set the right-hand scale (0.785) and heel-shortening on S1_Reach/S1_Grip
    so watch, cuff, and right hand stay 100% continuous with F.S3!
    """
    obs = bpy.data.objects
    def group(name, items):
        parent = bpy.data.objects.new('S1_' + name, None)
        obs['HAND_Station'].users_collection[0].objects.link(parent)
        parent.parent = obs['HAND_Station']
        for ob in items:
            ob.parent = parent
        return parent

    offset = np.array([108.0, 88.0, 0.0])
    size = 0.785
    group('Stance', [obs['HAND_Lean'], obs['HAND_Trousers']]).location = offset * 0.001
    limb = group('Reach', [obs['HAND_Timepiece'], obs['HAND_Elbow']])
    from shot_s3_hand import HEEL
    limb.location = HEEL * 0.001
    limb.scale = (size,) * 3
    grip = group('Grip', [])
    grip.scale = (size,) * 3
    for ob in list(obs['HAND_Station'].children):
        if ob.type != 'MESH' or not ob.data.shape_keys:
            continue
        keys = ob.data.shape_keys.key_blocks
        if 'Roll' not in keys:
            continue
        ob.parent = grip
    sc.frame_set(sc.frame_current)
    return offset * 0.001, size


def _operator(sc):
    obs = bpy.data.objects
    shift, size = _setup_reach_groups(sc)
    for name in ('Collar', 'Striped_sleeve'):
        ob = obs['S1_' + name]
        ob.location = ob.location[:] + shift

    def bounce(sc, name, origin, target, *args):
        return _return(sc, name, origin + shift, target + shift, *args)

    # 1. Sync full 30 deg dial turn, re-solved fixed-length HAND_Bow/Swage, watch & cuff pivot
    #    BEFORE calling shot_s3_hand.pose_grip so right-hand pads auto-lock onto rotating knurls
    import shot_s1_rig
    cuff_piv = shot_s1_rig.sync_dial_cable_and_hand(sc, size)

    # 2. Pose the right hand (same contact model & size as F.S3; auto-locks to 30 deg dial curve)
    import shot_s3_hand
    shot_s3_hand.pose_grip(sc, preload=False, size=size)

    # 3. Build unified 16-bone native Armature (S1_Skeleton) & bake full biomechanical performance
    arm_obj, telemetry = shot_s1_rig.build_and_animate(sc, cuff_piv)

    # 4. Build mature 38yo head, 2K mottled skin, alert globe-conforming lids, dark-brown eyes,
    #    11k real 3D stubble curves, feathered brows/lashes, and structured 1973 curve hair
    import shot_s1_head
    shot_s1_head.fit(sc, bounce, arm_obj, telemetry)

    # 5. Build cut-panel tailored 1973 shirt, relaxed collar (zero nape clip!), belt, wool trousers,
    #    armhole seams, dynamic folds, and left arm and hand braced on LONDON_Pull
    import shot_s1_tailoring
    shot_s1_tailoring.finish(arm_obj, telemetry)

    # Window side: tight cool-neutral rim strictly behind coronal plane -> crown hair sheen with zero forehead spill
    rim = bounce(sc, 'Nape', (32.50, -1.08, .56), (32.34, -.62, .34),
                 (.74, .84, .95), .068, (.16, .11), 36, 'HAND', True)
    rim.visible_camera = False
    # Subtle cabin rack bounce onto chest/far sleeve & left hand (natural shadow integration)
    bounce(sc, 'Rack bounce', (32.78, -.50, .24), (32.42, -.46, .08),
           (1., .78, .60), .008, (.26, .24), 54, 'HAND')


def apply():
    sc = bpy.context.scene
    samples = sc.cycles.samples
    filmlook.quality(sc, 'wide', threshold=.044)
    sc.cycles.adaptive_min_samples = 24
    sc.cycles.samples = samples
    filmlook.motion_blur(sc, shutter=.5)
    _camera(sc.camera)
    _lights(sc)
    _trim()
    _operator(sc)
    sc.frame_set(sc.frame_current)
