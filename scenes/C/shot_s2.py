"""C · One correction. Fin mount looking forward across the port elevons."""

import sys
from math import cos, pi, radians, sin

import bpy
import numpy as np
from mathutils import Matrix, Vector

import base
import filmlook
import look

import tremble


EYE = Vector((3.08, 49.56, -3.76))
LENS = 42.
STOP = 8.
FOCUS = 7.60
AIR_PX = 22.5     # largest shift of the far world from rest, px of 3840
TIP_M = .012      # largest gust bending at the wing tip, metres
SHUTTER = .5


def _ease(f, a, b):
    u = min(1., max(0., (f-a)/(b-a)))
    return u*u*(3.-2.*u)


def _attitude(f):
    # Pan outboard with the light. Hold the vertical through the correction,
    # then lift the sightline to the dust as the load comes off.
    t = (f-1)/83.
    follow = .27*t + .19*_ease(f, 7., 40.) + .54*_ease(f, 36., 80.)
    # Ease off the tilt as the last bank opens. Keep a strip of blue
    # below the inboard corner and leave the end plate clear of the crop.
    rise = .88*(.31*t + .69*_ease(f, 36., 78.)) - .43*_ease(f, 45., 79.)
    # The pan only. The air (slow wander, gusts, the bump) is keyed from
    # seeded noise in _air(); no sines in the head.
    bearing = 123.34 - 1.24*follow
    down = 10.31 - rise
    roll = -1.63 + .20*follow
    a, b = radians(bearing), radians(down)
    ray = Vector((sin(a)*cos(b), cos(a)*cos(b), -sin(b)))
    return base.optic(EYE, EYE+ray, roll)


def _camera(cam):
    lens = cam.data
    cam.animation_data_clear()
    lens.animation_data_clear()
    cam.location = EYE
    cam.rotation_mode = 'XYZ'
    lens.lens = LENS
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = 36.
    lens.shift_x = lens.shift_y = 0.
    lens.dof.focus_object = None
    # Balance blur at the near aft corner and at the turned-down tip.
    lens.dof.focus_distance = FOCUS
    lens.dof.aperture_blades = 8
    filmlook.dof(cam, 'medium', fstop=STOP)
    for f in range(-2, base.FRAMES['S2']+4):
        cam.rotation_euler = _attitude(f).to_euler('XYZ')
        cam.keyframe_insert('rotation_euler', frame=f)
    base.linear(cam)


def _near(f, centre, half):
    return .5*(1.+cos(pi*min(1., abs(f-centre)/half)))


def _passing(f):
    # The bracket is quiet in clear air and is shaken as the near shreds
    # pass: the first veils by the tip, then the long outer pair mid-shot.
    return min(1., .12 + .88*_near(f, 44., 17.) + .20*_near(f, 10., 11.))


def _air(sc, cam):
    """The air, felt. The camera is bolted to the airframe: one carrier at
    the bracket holds the aircraft and the camera and is turned by
    seeded noise (kit tremble, 'mount'), so the wing stays put in the frame
    and the far stacks, the dust seam and the horizon sink, rise, swing and
    roll slowly behind it, with a small quick part in gusts. The bracket adds
    a shiver of its own to the near wing, and the outer wing bends a little
    with every gust. All of it is keyed into the file."""
    frames = base.FRAMES['S2']
    sc.frame_set(1)
    root = base.jet()
    mount = bpy.data.objects.new('S2_Mount', None)
    sc.collection.objects.link(mount)
    mount.empty_display_size = 2.
    # Pivot at the bracket: the camera keeps its delivered place (the
    # contract's camera zone has 4 cm of room below it).
    mount.location = EYE
    bpy.context.view_layer.update()
    for ob in (root, cam):
        ob.parent = mount
        ob.matrix_parent_inverse = mount.matrix_world.inverted()
    bpy.context.view_layer.update()
    # The kit's mount, with a slower wander and a smaller quick part, so
    # that most of the size is slow and the quick part softens an edge.
    # Seed 26: gusts over the first two seconds, the one bump as the outer
    # shreds pass (frame 44), calm in the last second.
    tremble.PRESETS['s2_air'] = dict(
        tremble.PRESETS['mount'], slow_hz=.25, fast=(.009, .0067),
        bump=(.037, .022), roll=(.06, .006, .015), calm=.10)
    got = tremble.bake(mount, frames, seed=26, preset='s2_air', peak_px=AIR_PX,
                       camera=cam, width=3840, samples=True)
    print('S2 air:', got['say'])
    # The bracket on the fin: only the small fast part, another seed.
    own = tremble.bake(cam, frames, seed=12, preset='shiver', strength=1.7,
                       width=3840, envelope=_passing)
    print('S2 bracket:', own['say'])
    _gusts(got['samples'])
    sc.frame_set(1)


def _gusts(samples):
    # The outer wing answers the same gusts a frame late: up to TIP_M at
    # the tip, on the bending line the wing package already keys, so the
    # load change and its decay stay and every part bends as one. Mostly
    # the quick part, so the flex still dies away in the calm last second.
    t = np.array(samples['frame'])
    p = np.array(samples['pitch'])
    k = 2*tremble.SUB*6+1
    slow = np.convolve(np.pad(p, k//2, mode='edge'), np.ones(k)/k, 'valid')
    quick = p-slow
    load = .2*slow/np.abs(slow).max() + .8*quick/np.abs(quick).max()
    load *= TIP_M/.046
    stations = [.5*i for i in range(-4, 2*(base.FRAMES['S2']+3)+1)]
    seen = set()
    for key in bpy.data.shape_keys:
        ad = key.animation_data
        if 'WING_Load' not in key.key_blocks or not ad or not ad.action:
            continue
        for curve in base.action_curves(ad.action, ad.action_slot):
            if (curve.data_path != 'key_blocks["WING_Load"].value'
                    or curve.as_pointer() in seen):
                continue
            seen.add(curve.as_pointer())
            bend = [curve.evaluate(f) + float(np.interp(f-1.25, t, load))
                    for f in stations]
            for f, v in zip(stations, bend):
                point = curve.keyframe_points.insert(f, v, options={'FAST'})
                point.interpolation = 'LINEAR'
            curve.update()
        ad.action.update_tag()


def _patch(sc, name, frame, aim, pos, size, angle, kelvin, colour, power):
    """A bright patch at world point pos on frame, carried on the air rig."""
    lamp = bpy.data.lights.new('S2_'+name, 'AREA')
    obj = bpy.data.objects.new(lamp.name, lamp)
    sc.collection.objects.link(obj)
    obj.parent = base.air()
    pos = Vector(pos)
    obj.location = base.encounter(base.ENTRY['S2']+frame, pos)
    r = (aim-pos).to_track_quat('-Z','Y').to_matrix()
    obj.rotation_euler = (r @ Matrix.Rotation(radians(angle), 3, 'Z')).to_euler()
    lamp.shape = 'ELLIPSE'
    lamp.size, lamp.size_y = size
    lamp.energy = power
    lamp.cycles.max_bounces = 1
    lamp.volume_factor = 0.
    look._colour(lamp, kelvin, colour)
    return obj


def _glint(sc, name, frame, pos, size, angle, kelvin, colour, power, tear, scale):
    """Raking light along the ray reflected off the moving control."""
    obj = _patch(sc, name, frame, base.SUBJECT['S2'], pos, size, angle,
                 kelvin, colour, power)
    obj.visible_diffuse = False
    lamp = obj.data
    lamp.diffuse_factor = 0.
    # Same spectral balance and eroded edges as LOOK_High lip. Make the
    # smaller breaks less continuous than the main return.
    look._edge(lamp)
    nodes = lamp.node_tree.nodes
    rim = nodes['Tears'].inputs
    rim['From Min'].default_value = .15+.40*tear
    rim['From Max'].default_value = .72-.08*tear
    rim['To Min'].default_value = .15*(1.-tear)
    rim['To Max'].default_value = 1.4+tear*2
    nodes['Cloud'].inputs['Scale'].default_value = scale


def _light(sc):
    lip = bpy.data.objects.get('LOOK_High lip')
    if lip is not None:
        lip.data.energy *= .39
    # Cold edge under the first veil. The broken, sunward face lights the
    # raised control at 15 and recrosses the panel joint just after release.
    _glint(sc, 'Early ice', .5, (735,-293,47), (355,58), -5,
           8050, (.95,1.,1.), 151000, .61, 5)
    _glint(sc, 'Opening', 9., (423,-219,62), (202,32), -13,
           4700, (1.,.97,.99), 117000, .68, 5)
    _glint(sc, 'Curl', 40., (390,-173,70), (235,22), -32,
           4650, (1.,.96,.93), 73500, .77, 6)
    _glint(sc, 'Last crest', 79., (875,-348,101), (685,90), -4,
           8500, (.96,1.,1.), 386000, .48, 5)
    # Broad return from the underside of the opening, aft and below.
    # Shows the end plate in the shadow at maximum deflection.
    rail = base.world((46.35, -6.90, -1.))
    _patch(sc, 'Aft bank', 15., rail, rail+Vector((675,875,-425)),
           (1175,675), 0., 8140, (.90,1.,1.), 631250)
    sc.view_settings.exposure -= .19


def _correction():
    # Edit just the pitch channels of the existing pivots. Retain their
    # fractional-frame hydraulic lag, the tip's bending modes and the trim.
    # A slightly longer stroke on the outer pair exposes the end rib.
    for side in ('Port', 'Starboard'):
        for index, travel in (
                (2, {-2: .15, 10: .34, 14: .72, 17: .61, 24: .07, 29: -.60, 36: .13}),
                (3, {-2: 1.14, 10: 1.23, 14: 2., 17: 1.93, 24: .09, 29: -2.25, 36: .54})):
            ob = base.part(side+'.Elevon'+str(index))
            ad = ob.animation_data
            if not ad:
                continue
            for curve in base.action_curves(ad.action, ad.action_slot):
                if curve.data_path != 'rotation_euler' or curve.array_index != 1:
                    continue
                for point in curve.keyframe_points:
                    station = round(point.co.x-(.51 if index == 3 else 0.))
                    if station in travel:
                        point.co.y -= radians(travel[station])
                curve.update()
            ad.action.update_tag()


def _haze():
    # Spread the entrained part of the plume vertically but keep its
    # zero-density extremities in place. Both air strata still drift.
    for layer in ('Marine', 'Coastal'):
        ob = bpy.data.objects.get('DUST_'+layer)
        if ob is None:
            continue
        lo, hi = (fn(v.co.z for v in ob.data.vertices) for fn in (min, max))
        for v in ob.data.vertices:
            dz = v.co.z + 7980.
            radius = (hi+7980.) if dz > 0 else (-7980.-lo)
            v.co.z += .78*dz*(1.-abs(dz)/radius)
        ob.data.update()
        n = ob.active_material.node_tree.nodes
        n['DUST_Daylight'].inputs['Strength'].default_value *= 1.25
        n['DUST_Extinction'].inputs[1].default_value *= 1.22
        if 'LOOK_Radiance.DUST_Daylight' in n:
            dye = n['LOOK_Radiance.DUST_Daylight'].inputs[2].default_value
            dye[0] *= 1.12
            dye[2] *= .86

    # Retain the slate opening below the blade, with a longer transition
    # to the low marine haze ahead.
    if 'SEA_EMIT_Atlantic and lower air' not in bpy.data.materials:
        return
    sea = bpy.data.materials['SEA_EMIT_Atlantic and lower air'].node_tree.nodes
    sea['SEA_Cold return'].inputs[2].default_value = (.697, .824, 1.042, 1.)
    sea['SEA_Low air'].inputs['From Max'].default_value *= .88


def _opacity(ob, gain):
    tree = ob.active_material.node_tree
    fac = next(n for n in tree.nodes if n.type == 'MIX_SHADER').inputs[0]
    weight = tree.nodes.new('ShaderNodeMath')
    weight.operation = 'MULTIPLY'
    weight.inputs[1].default_value = gain
    tree.links.new(fac.links[0].from_socket, weight.inputs[0])
    tree.links.new(weight.outputs[0], fac)


def _veils():
    # Two long shreds carry the main sweep. Their shorter return folds
    # lift off separately, opening sightlines to both the banks and dust.
    # Stretch in climb coordinates to preserve the passage height.
    slope = base.CLIMB_RATE/base.GROUND_SPEED
    for tag, frame, east, u, v, length, height, density in (
            ('Portside_Fold', 1, 121., .51, .45, .185, .46, .78),
            ('Portside', 13, 106., .34, .54, 1., .42, .94),
            ('Outer', 46, 84., .19, .88, 1.39, .456, 1.365),
            ('Outer_Fold', 42, 116., .27, .82, .177, .576, 1.60),
            ('Graze', 84, 112., .17, .78, .39, 3.16, .80)):
        ob = bpy.data.objects['BREAK_S2_'+tag]
        ray = _attitude(frame) @ Vector((36*(u-.5), 20.25*(.5-v), -LENS))
        target = EYE + ray*((east-EYE.x)/ray.x)
        ob.location = base.encounter(base.ENTRY['S2']+frame, target)
        profile = ob.data.attributes['BREAK_profile'].data
        for vert, a in zip(ob.data.vertices, profile):
            p = vert.co
            p.z = height*(p.z+slope*p.y)-slope*length*p.y
            p.y *= length
            a.vector.y *= density
        ob.data.update()


def _banks():
    # Follow the downwind end of the northern bank into the gap, below
    # the distant ridge. All three depth slices move as one formation.
    twist = Matrix.Rotation(radians(-9.), 3, 'Z') @ Matrix.Rotation(radians(4.2), 3, 'X')
    size = Vector((.82, 1.17, .76))
    origin = Vector((4270.,3410.,-325.))
    centre = base.encounter(154, (8740.,-8320.,-1540.))
    for j in range(3):
        ob = bpy.data.objects['BANK_Crest_01_'+str(j)]
        ob.scale = size
        ob.rotation_euler = twist.to_euler()
        ob.location = centre - twist @ (size*origin)
        _opacity(ob, .61)

    # Keep the cold core in the shade but expose the thin sunward lips
    # to more of the eastern light through the inversion.
    for ob in bpy.data.collections['BANK'].objects:
        if ob.name.startswith('BANK_Crest_'):
            if ob.name.startswith('BANK_Crest_03'):
                ob.location.z -= 87.
            n = ob.active_material.node_tree.nodes.get('LOOK_Front')
            if n is None:
                continue
            rim = n.inputs[2].default_value
            rim[0] *= 1.32
            rim[1] *= 1.14
            rim[2] *= 1.03

    # The fine, lower remnants are picked out through the warmer layers.
    bpy.data.objects['BANK_Slip_06'].location.z -= 930.
    bpy.data.objects['BANK_Slip_10'].location.z -= 820.
    bpy.data.objects['BANK_Fray_01'].location = (2750., 490., -718.)
    bpy.data.objects['BANK_Fray_02'].location = (3310., 1530., -551.)

    # Let the crystal fall-off dissolve before it reaches the wing.
    for name, opacity in (('Virga_03', .21), ('Virga_05', .56)):
        _opacity(bpy.data.objects['BANK_'+name], opacity)


def _vanes():
    # Separate extrusions, eight vertices per blade. Change the polish by
    # strip, keeping most of the abrasion on the lips above the throat.
    pod = base.part('Port.OlympusPair')
    mesh = pod.data
    group = pod.vertex_groups['WING_Cascade'].index
    blades = [v for v in mesh.vertices if any(g.group == group for g in v.groups)]
    scour = mesh.attributes.new('S2_polish', 'FLOAT', 'POINT').data
    oxide = mesh.attributes['WING_Temper'].data
    for k, v in enumerate(blades):
        x, y, z = v.co
        i = k//8
        salt = .71*sin(2.57*i+.84)+.29*cos(4.04*i-.18)
        lip = _ease(z+.607+.021*(x-base.ELEVON_X)+.039*(abs(y)-4.20), -.041, -.012)
        scour[v.index].value = .062*salt - lip*(.078-.041*salt)
        oxide[v.index].value = min(.86, oxide[v.index].value*(1.32+.62*salt)*(1.-.83*lip))
    for name in ('WING_Cascade', 'WING_Fences'):
        tree = bpy.data.materials[name].node_tree
        rough = tree.nodes['Principled BSDF'].inputs['Roughness']
        age = tree.nodes.new('ShaderNodeAttribute')
        age.attribute_name = 'S2_polish'
        aged = tree.nodes.new('ShaderNodeMath')
        aged.operation = 'ADD'
        tree.links.new(rough.links[0].from_socket, aged.inputs[0])
        tree.links.new(age.outputs['Fac'], aged.inputs[1])
        tree.links.new(aged.outputs[0], rough)


def apply():
    sc = bpy.context.scene
    _camera(sc.camera)
    _haze()
    if 'WING' in bpy.data.collections:
        _correction()
        _vanes()
    if 'BREAK' in bpy.data.collections:
        _veils()
    if 'BANK' in bpy.data.collections:
        _banks()
    _light(sc)
    _air(sc, sc.camera)
    # Scale the mix of the centred grain with the negative.
    if sc.use_nodes and 'FILM_lens_grain' in sc.node_tree.nodes:
        sc.node_tree.nodes['FILM_lens_grain'].inputs[0].default_value = .68
    count = sc.cycles.samples
    filmlook.quality(sc, 'medium', threshold=.029)
    sc.cycles.samples = count
    filmlook.motion_blur(sc, shutter=SHUTTER)
    sc.frame_set(sc.frame_current)
