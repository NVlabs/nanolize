"""Taking the weight. Stay with the gouge as it clears the proof light."""
import math

import bpy
from mathutils import Vector

import base
import craft
import filmlook
import shared


def _head(scene):
    """South inspection aisle. A little compliance in the geared head."""
    cam = scene.camera
    cam.animation_data_clear()
    d = cam.data
    d.animation_data_clear()
    d.lens = 28.6
    d.sensor_width = 36.
    d.sensor_fit = 'HORIZONTAL'
    d.dof.focus_object = None
    d.dof.aperture_blades = 9
    d.dof.focus_distance = 10.45
    d.dof.use_dof = True
    d.dof.aperture_fstop = 2.35

    # Already moving at the cut. Keep the beam on the lower part of the
    # zero. Wait for the weight to transfer before starting the tilt.
    for frame in range(0, 90):
        t = (frame - 1.) / 87.
        cam.location = (-5.14 + .103*t, -13.05 + .108*t, 13.35)
        az = 19.32 - .33*t
        tilt = 6.43 + 2.79 * max(0., (frame-31.)/57.)**2
        kick = 0.
        for hit, gain in zip(base.KNOCKS, (1., .68)):
            u = max(0., frame-hit+.2)
            kick += gain * .00021 * math.exp(-.52*u) * math.sin(2.15*u)
        cam.rotation_euler = (math.radians(90+tilt) + kick, 0., -math.radians(az))
        cam.keyframe_insert('location', frame=frame)
        cam.keyframe_insert('rotation_euler', frame=frame)
    cam.animation_data.action.name = 'S3_Inspection aisle'
    for fc in cam.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = 'LINEAR'
    # These functions key the current value on the supplied frame.
    craft.sway(cam, 'rotation_euler', 0, .00078, 32, 701, frame=89)
    craft.sway(cam, 'rotation_euler', 2, .00061, 51, 717, frame=89)


def _strip(scene, name, loc, aim, size, rgb, watts, spread):
    data = bpy.data.lights.new('S3_LAMP_'+name, 'AREA')
    lamp = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(lamp)
    lamp.location = loc
    lamp.rotation_euler = (Vector(aim)-Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    data.shape = 'RECTANGLE'
    data.size, data.size_y = size
    data.color = rgb
    data.energy = watts
    data.spread = math.radians(spread)
    data.cycles.max_bounces = 1
    return lamp


def _light(scene):
    scene.view_settings.exposure += .25
    # The shutter already built into the inspection bank cuts across the
    # enamel. Leave that shape intact while taking down the broad returns.
    for name, stops in {
        'HALL_LAMP_Inspect_West': .74,
        'LOOK_Inspection reflection': -1.36,
        'HALL_LAMP_Inspect_East': -.97,
        'LOOK_Open west bay': -1.70,
        'LOOK_Return from wet apron': -1.75,
        'LOOK_Apron scatter': -1.75,
        'LOOK_Roof opening': -1.24,
        'LOOK_Shaft reflection': -.36,
        'LOOK_Lower platform': -.64,
        'LOOK_Upper return': -1.20,
        'CRADLE_LAMP_Jaw': .31,
    }.items():
        ob = scene.objects.get(name)
        if ob and ob.type == 'LIGHT':
            ob.data.exposure += stops

    # Blue from the bay and a warmer return off the car side pick up
    # opposite edges of the hoses. Both stay still as the lines recoil.
    _strip(scene, 'Bay reveal', (-8.21,-3.58,14.67), (-5.77,-2.96,15.13),
           (.11,1.28), (.627,.80,1.), 16., 69)
    _strip(scene, 'Jaw bounce', (-4.54,-3.60,14.44), (-6.30,-2.9,14.89),
           (.08,1.13), (1.,.59,.35), 2.7, 78)
    # Raking daylight on the travelling pressure fittings keeps the two
    # yellow forgings distinct in the few frames before the gap opens.
    _strip(scene, 'Side of cradle', (-5.94,-4.85,16.87), (-4.17,-2.27,16.46),
           (.27,.88), (.55,.78,1.), 2.55, 47)
    # A little light off the eastern frame keeps the far line visible
    # through the second stroke without lifting the wall behind it.
    _strip(scene, 'East gallery return', (7.95,-3.42,15.1), (5.08,-2.95,15.13),
           (.12,1.46), (1.,.67,.43), 4.6, 67)
    glint = _strip(scene, 'Transom reflection', (.25,-9.04,15.42), (-1.77,-3.17,14.68),
                   (.89,.135), (.80,.92,1.), 1.15, 26)
    glint.visible_diffuse = False
    # A strip of eastern sky reflected by the wet apron. The panes of
    # the stowed receiver cross its reflection as the car leaves.
    glass_edge = _strip(scene, 'Apron streak', (3.70,-13.35,9.94), (-.73,-3.32,11.64),
                        (.44,3.46), (.46,.72,1.), 5.5, 88)
    glass_edge.visible_diffuse = False
    glass_edge.data.cycles.max_bounces = 0

    # Short throw of the proof lenses onto the inside of their visor.
    if scene.objects.get('CRADLE_Proof indicator'):
        glass = bpy.data.materials.get('CRADLE_EMIT_Proof')
        if glass:
            source = glass.node_tree.nodes['Principled BSDF'].inputs['Emission Color']
            source.default_value = tuple(.678*x for x in shared.linear(shared.SEA_MINT)[:3]) + (1.,)
        p = Vector(base.PROOF)
        spill = _strip(scene, 'Proof return', p+Vector((-.048,-.305,.02)), p,
                       (.26,.11), shared.linear(shared.SEA_MINT)[:3], .0, 174)
        lamp = spill.data
        lamp.cycles.max_bounces = 0
        lamp.keyframe_insert('energy', frame=base.PROOF_ON-1)
        lamp.energy = 1.02
        lamp.keyframe_insert('energy', frame=base.PROOF_ON)
        base.cue(lamp, 'S3')
        for fcurve in lamp.animation_data.action.fcurves:
            for k in fcurve.keyframe_points:
                k.interpolation = 'CONSTANT'


def _scar():
    # Open up the ragged edge on the same sloping strike. Transform each
    # of the flaked layers in the same local frame as the rolled metal.
    for ob in bpy.data.objects:
        if not ob.name.startswith(('CAR_Handling scar', 'CAR_Handling strike and burr',
                                   'CAR_Sheared edge')):
            continue
        for vert in ob.data.vertices:
            p = vert.co
            a = p.x + 2.03
            h = p.z - 1.953 - .345*a
            u = .26 + 1.46*(a-.26)
            p.x = -2.03 + u
            p.z = 1.953 + .345*u + 1.88*h
            if ob.name.startswith('CAR_Sheared edge'):
                p.y = -3.17536 + 1.62*(p.y+3.17536)
        ob.data.update()
        if ob.name.startswith('CAR_Handling scar'):
            ob.data.materials[0] = shared._surface('S3_Exposed aluminium', '#E1E2DC', .62, .268)

    # Bring up the existing partial paint loss along the stencil edges.
    ink = bpy.data.materials.get('CAR_South ink')
    if ink:
        tree = ink.node_tree
        cut = next((n for n in tree.nodes if n.label.startswith('Pressed skin /')), None)
        if cut:
            chip = cut.outputs[2]
            targets = [link.to_socket for link in chip.links]
            lift = tree.nodes.new('ShaderNodeMath')
            lift.operation = 'MULTIPLY'
            lift.use_clamp = True
            lift.location = (-520,-2130)
            tree.links.new(chip, lift.inputs[0])
            lift.inputs[1].default_value = 1.83
            for socket in targets:
                tree.links.new(lift.outputs[0], socket)


def _fasteners():
    # Each pressed or turned piece is a disconnected mesh island. Retain
    # the existing wear underneath a different degree of polish per part.
    finishes = {}
    for ob in bpy.data.objects:
        if not ob.name.startswith(('CAR_Retained studs and knuckles',
                                   'CAR_Breaker retainers','CAR_Small fittings')):
            continue
        for slot in ob.material_slots:
            source = slot.material
            if source.name not in ('CAR_zinc','CAR_turned','CAR_blackoxide','CAR_ink',
                                   'CAR_Titanium forgings','CAR_cadmium','CAR_alloy'):
                continue
            if source not in finishes:
                mat = finishes[source] = source.copy()
                mat.name = 'S3_Polish ' + source.name
                tree = mat.node_tree
                p = tree.nodes['Principled BSDF']
                rough = p.inputs['Roughness']
                parts = tree.nodes.new('ShaderNodeNewGeometry')
                parts.location = p.location + Vector((-640,620))
                fac = tree.nodes.new('ShaderNodeMath')
                fac.location = p.location + Vector((-435,620))
                fac.operation = 'MULTIPLY_ADD'
                tree.links.new(parts.outputs['Random Per Island'],fac.inputs[0])
                fac.inputs[1].default_value = .4
                fac.inputs[2].default_value = .8
                gain = tree.nodes.new('ShaderNodeMath')
                gain.location = p.location + Vector((-205,535))
                gain.operation = 'MULTIPLY'
                tree.links.new(fac.outputs[0],gain.inputs[0])
                if rough.is_linked:
                    tree.links.new(rough.links[0].from_socket,gain.inputs[1])
                else:
                    gain.inputs[1].default_value = rough.default_value
                tree.links.new(gain.outputs[0],rough)
            slot.material = finishes[source]


def _recoil():
    """Give the two nearest hose pairs a slower swing after the stop.

    Bend their existing poses between the crimps. Restore the original
    length by solving for the drop of the bend, then return the stripes
    and sleeves to their distances down the hose.
    """
    import numpy as np
    import region_cradle as cradle

    def distances(path):
        return np.r_[0., np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]

    count = cradle.HOSE_SEGMENTS + 1
    sides = cradle.HOSE_SIDES
    for o in bpy.data.objects:
        if not o.name.startswith('CRADLE_Pressure return ') or not o.data.shape_keys:
            continue
        station, line = map(int, o.name.split()[-1].split('.'))
        if station not in (1,3):
            continue
        for key in o.data.shape_keys.key_blocks:
            if not key.name.startswith('Return '):
                continue
            t = int(key.name.split()[-1]) - 4
            if t <= 0:
                continue
            pts = np.empty(len(key.data)*3, dtype='f')
            key.data.foreach_get('co',pts)
            rings = pts.reshape(-1,sides,3)
            centres = rings.mean(axis=1).astype(float)
            orig = centres[:count]
            d = distances(orig)
            span = (d-.25)/(d[-1]-.50)
            bell = np.sin(np.pi*np.clip(span,0.,1.))**2
            # The bight lags the moving jaw, then runs past its rest
            # position. The shorter line turns back just a little sooner.
            period = 31.5 - 1.05*line + .24*station
            phase = math.tau*(t-9.)/period
            swing = .415*min(t/5.,1.)**2*math.exp(-.034*t)
            path = orig.copy()
            path[:,0] += bell*swing*math.sin(phase)
            path[:,1] += bell*swing*.37*math.sin(phase-.87)
            lo,hi = -.32,.32
            for _ in range(12):
                rise = (lo+hi)*.5
                path[:,2] = orig[:,2] + bell*rise
                if distances(path)[-1] > d[-1]:
                    lo = rise
                else:
                    hi = rise
            new_d = distances(path)
            # Transport both the hose and the separate crimp sleeve.
            for start,end in ((0,count),(count,len(centres))):
                if start == end:
                    continue
                section = centres[start:end]
                along = d if not start else distances(section) + .476 + .156*(line-1) + .035*(station-1)
                spine = np.stack([np.interp(along,new_d,col) for col in path.T],axis=1)
                if not start:
                    spine[0],spine[-1] = orig[0],orig[-1]
                radius = np.linalg.norm(rings[start:end,0] - section,axis=1)
                vertices,_ = cradle.tube_geom(spine.tolist(),radius.tolist(),sides)
                rings[start:end] = np.asarray(vertices).reshape(-1,sides,3)
            key.data.foreach_set('co',pts)


def _handrail():
    # Return of the stair rail just below the head. A single sleeved
    # joint, its underside still in shadow.
    b = shared._Build('S3_', 'Access stair', (-5.22,-11.53,13.085), (0,math.radians(33),0))
    enamel = shared._finish(b.mat('Rubbed rail','#263541',.27,.40),
                            (1.,3.,4.),.64,'#675343',.627)
    collar = shared._finish(b.mat('Oxidised sleeve','#3A4147',.46,.48),
                            (.7,2.,2.5),.47,'#6F6859',.597)
    seat = shared._finish(b.mat('Bolt seats','#575451',.67,.46),
                          (1.,2.,1.),.53,'#888578',.59)
    b.cyl('Rail',(.05,0,0),.032,2.44,enamel,'X',.002,48)
    b.cyl('Splice',(0,0,0),.038,.128,collar,'X',.003,48)
    for s in (-1,1):
        b.cyl('Welt',(s*.06,0,0),.039,.007,seat,'X',.001,48)
        b.cyl('Washer',(s*.036,-.037,0),.014,.004,seat,'Y',.001,24)
        ob = b.cyl('Lock screw',(s*.036,-.043,0),.009,.011,collar,'Y',.001,6)
        ob.rotation_euler.y = s*.32


def apply():
    scene = bpy.context.scene
    _head(scene)
    _light(scene)
    _handrail()
    _scar()
    _fasteners()
    _recoil()
    filmlook.motion_blur(scene, .5)
    filmlook.quality(scene, 'close', threshold=.034)
    scene.cycles.max_bounces = 6
    scene.cycles.glossy_bounces = 3
    # Increase separation at the hall wall with the existing air pass.
    if scene.view_layers[0].use_pass_mist:
        scene.world.mist_settings.start = 8.35
        scene.world.mist_settings.depth = 2400.
    scene.frame_set(scene.frame_current)
