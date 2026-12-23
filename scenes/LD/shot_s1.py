"""D1-71. A tracking mount just southeast of 39A, T+20 s."""
import math

import bpy
from mathutils import Vector

import base as b
import shared as s
import craft
import filmlook

SID = "S1"
LENS = 287.
FSTOP = 5.6
MARK = 54.
# Hermite marks on station 54, in percent of the gate from top left.
# The third column is residual speed in percent per frame.
# Run ahead of the target. Begin braking at 13, reverse the residual
# drift on the second beat, then let the head trail again at 47.
PAN = ((-13, 49.18, .038), (2, 50.24, .072), (15, 51.09, 0.),
       (26, 50.82, 0.), (36, 51.27, .018), (50, 52.11, 0.),
       (62, 51.71, 0.), (83, 53.30, .04))
TILT = ((-13, 34.52, -.04), (1, 35.85, .167), (13, 38.39, .165),
        (18, 38.86, 0.), (30, 37.09, -.157), (36, 36.52, -.072),
        (47, 34.57, 0.), (59, 36.96, 0.), (68, 35.44, -.21),
        (84, 32.83, -.113))


def _pose(frame):
    """Recover the two tracking-head angles with no rotation about the lens."""
    x = s._interp(PAN, frame, True) * .01
    y = s._interp(TILT, frame, True) * .01
    eye = b.camera_at(SID, frame)
    to_mark = b.axis(SID, frame)*MARK - eye
    ray = to_mark.normalized()
    sensor = Vector(((x-.5)*b.GATE, (.5-y)*b.GATE*9/16, 0.)) / LENS
    sensor /= math.sqrt(1. + sensor.length_squared)
    q = ray.to_track_quat('-Z', 'Y')
    for _ in range(4):
        q = (ray - q @ sensor).to_track_quat('-Z', 'Y')
    return eye, q, to_mark.dot(q @ Vector((0., 0., -1.)))


def _track(cam):
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    data.type = 'PERSP'
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = b.GATE
    data.lens = LENS
    data.shift_x = data.shift_y = 0.
    data.dof.focus_object = None
    data.dof.aperture_blades = 9
    prev = None
    for f, _ in b.samples(SID, pre=10, post=10):
        eye, q, focus = _pose(f)
        if prev is not None and prev.dot(q) < 0.:
            q.negate()
        prev = q
        cam.location, cam.rotation_quaternion = eye, q
        data.dof.focus_distance = focus
        for owner, path in ((cam, 'location'), (cam, 'rotation_quaternion'),
                            (data, 'dof.focus_distance')):
            owner.keyframe_insert(path, frame=f)
    for owner in (cam, data):
        for fc in craft.curves(owner):
            for pt in fc.keyframe_points:
                pt.interpolation = 'LINEAR'
    filmlook.dof(cam, 'medium', fstop=FSTOP)


def _day(scene):
    # Give the east-facing barrel and the small hard edges on the aft
    # fairings a little more daylight. Keep the one shared disk and sky.
    sun = bpy.data.objects.get('D_Daylight.Sun')
    if sun and sun.type == 'LIGHT':
        sun.data.exposure += .50
    lamp = bpy.data.objects.get("LOOK_F1")
    if lamp and lamp.type == 'LIGHT':
        lamp.data.exposure += .72
    scene.view_settings.exposure -= .10
    nodes = scene.world.node_tree.nodes
    # Steeper falloff above the horizon for the handover to S2.
    elevation = nodes.get('LOOK_Elevation')
    if elevation:
        elevation.inputs[1].default_value = .125
        elevation.inputs[2].default_value = .263
        elevation.inputs[3].default_value = 1.47
        elevation.inputs[4].default_value = .52
        # Pale maritime light below the high sheet. Use the line of
        # sight, so the haze falls away as the head tilts up.
        nt = scene.world.node_tree
        plate = nodes['LOOK_Density']
        scatter = nodes.new('ShaderNodeMapRange')
        scatter.label = 'Marine layer'
        scatter.location = (-235, -980)
        nt.links.new(elevation.inputs[0].links[0].from_socket, scatter.inputs[0])
        for i,v in enumerate((.128,.233,1.,0.), 1):
            scatter.inputs[i].default_value = v
        mix = nodes.new('ShaderNodeMixRGB')
        mix.label = 'Forward scatter through humid air'
        mix.location = (0, -1010)
        mix.blend_type = 'ADD'
        mix.inputs[2].default_value = (.031,.027,.017,1.)
        nt.links.new(scatter.outputs[0], mix.inputs[0])
        nt.links.new(plate.inputs[0].links[0].from_socket,mix.inputs[1])
        nt.links.new(mix.outputs[0],plate.inputs[0])
        fill = nodes.get('Background')
        if fill and fill.inputs[0].is_linked:
            tint = fill.inputs[0].links[0].from_node
            if tint.type == 'VECT_MATH' and tint.operation == 'MULTIPLY':
                tint.inputs[1].default_value = (.65, .783, .932)
    # These elements carry their own scattered daylight. Leave some
    # extinction on the more distant clouds so enamel stays brightest.
    for mat in bpy.data.materials:
        if not mat.node_tree:
            continue
        if mat.name.startswith('LOW_EMIT_S1'):
            mat.cycles.volume_step_rate *= 1.27
            for node in mat.node_tree.nodes:
                if node.type == 'TEX_NOISE':
                    node.inputs['Detail'].default_value = 2.
                if node.label == 'Solar energy':
                    node.inputs[1].default_value *= 2.**.38
                elif node.label == 'Solar tint':
                    node.inputs[0].default_value = (1., .848, .669)
                elif node.label == 'Sky and ground':
                    fill = node.inputs[0]
                    fill.default_value = tuple(v*.82 for v in fill.default_value)
        elif mat.name.startswith('VEIL_EMIT_S1'):
            src = mat.node_tree.nodes.get('Daylight through ice')
            if src:
                src.inputs['Strength'].default_value *= 1.19
                tree = mat.node_tree
                tree.nodes['Optical depth'].inputs[1].default_value *= (
                    1.86 if mat.name.endswith('_Shear') else 1.46)
                # Keep the fine, sheared ripples. Use scalar samples of
                # the same two coarser fields to offset the crystal paths.
                for i, name in ((0,'Cloud ripples'),(2,'Wind-combed ice')):
                    bank = tree.nodes[name]
                    tree.links.new(bank.outputs['Fac'], tree.nodes['Entrainment'].inputs[i])
                    bank.inputs['Detail'].default_value = 1.75
                # The tiny strands already follow displaced streamlines.
                tree.nodes['Wind-combed ice'].inputs['Distortion'].default_value = 0.
                tree.nodes['Sheared crystals'].inputs['Detail'].default_value = 1.54
    if scene.node_tree:
        seeing = scene.node_tree.nodes.get('LOOK_Refraction')
        if seeing:
            seeing.inputs[1].default_value *= 1.63
        air = scene.node_tree.nodes.get('LOOK_Air')
        if air:
            air.inputs[0].default_value = .185
            air.inputs[2].default_value = (.075, .108, .165, 1.)
        glare = scene.node_tree.nodes.get('LOOK_Print.Veil')
        if glare:
            glare.inputs['Tint'].default_value = (1., .765, .17, 1.)
            glare.inputs['Size'].default_value = .47
            glare.inputs['Strength'].default_value *= 1.49
        # The fine print grain is zero-mean. Re-centre after trimming it.
        nodes = scene.node_tree.nodes
        gain = nodes.get('LOOK_Print.FILM_lens_noise_gain')
        bias = nodes.get('LOOK_Print.FILM_lens_noise_one')
        if gain and bias:
            k = gain.inputs[2].default_value[0] * .77
            gain.inputs[2].default_value = (k, k, k, 1.)
            bias.inputs[2].default_value = (1.-k/2,)*3 + (1.,)


def _weather():
    """Keep the cloud bases, wind and light fixed. Open a slot between
    the two layers of ice and catch the small lee fragment on the right.
    """
    along = -b.camera_at(SID, 36)
    along.z = 0.
    along.normalize()
    across = along.cross(Vector((0., 0., 1.)))
    for name, x, y in (('LOW_S1_Crest', 16., -72.),
                       ('LOW_S1_Shred', -28., 135.),
                       ('VEIL_S1_Bank', -412., 0.),
                       ('VEIL_S1_Fallstreaks', -623., 0.),
                       ('VEIL_S1_Shear', -6890., -1175.)):
        obj = bpy.data.objects.get(name)
        if obj:
            obj.delta_location = x*across + y*along
            if name.endswith('_Shred'):
                obj.scale = (.675, .74, .78)
                # Match incoming light and extinction in the thinner tuft.
                nt = obj.data.materials[0].node_tree
                tr = next(n for n in nt.nodes if n.type == 'VOLUME_COEFFICIENTS')
                wet = tr.inputs['Absorption Coefficients'].links[0].from_node
                wet.inputs[1].links[0].from_node.inputs[1].default_value *= 2.38


def _finish():
    """Resolve the irregular edge of the ice at the intertank. Leave
    the adhesion weights, thickness, flags and shedding clock alone.
    """
    ice = bpy.data.objects.get('SHIP_V.SIC.Ice')
    if not ice:
        return
    import numpy as np
    mesh = ice.data
    n = len(mesh.vertices)
    xyz = np.empty((n,3), dtype='f')
    mesh.vertices.foreach_get('co', xyz.ravel())
    # Powder over a damp compressed bed at the two extremities. The
    # narrow axial streaks are patches scoured by the slipstream.
    a = np.arctan2(xyz[:,1], xyz[:,0]) / math.tau
    z = xyz[:,2]
    lo, hi = b.FROST[0]
    rng = np.random.default_rng(711)
    flutes = np.zeros(n)
    for count, weight in ((26,.53), (83,.29), (171,.18)):
        edge = rng.random(count)
        flutes += weight*np.interp(a, np.arange(count)/count, edge, period=1.)
    edge = np.minimum(z-lo,hi-z)
    bed = np.clip(1.-edge/(.29+1.91*flutes),0.,1.)
    field = mesh.attributes.new('S1_WetEdge','FLOAT','POINT')
    field.data.foreach_set('value', (bed*(.58+.58*flutes)).astype('f'))
    nt = mesh.materials[0].node_tree
    shade = next(node for node in nt.nodes if node.type == 'BSDF_PRINCIPLED')
    basecolor = shade.inputs['Base Color']
    attr = nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name = 'S1_WetEdge'
    attr.location = shade.location + Vector((-470.,-760.))
    film = nt.nodes.new('ShaderNodeMixRGB')
    film.label = 'Compressed wet ice at the lap'
    film.location = shade.location + Vector((-225.,-610.))
    film.inputs[2].default_value = (.542,.558,.547,1.)
    nt.links.new(attr.outputs['Fac'], film.inputs[0])
    nt.links.new(basecolor.links[0].from_socket, film.inputs[1])
    nt.links.new(film.outputs[0],basecolor)
    for mat in bpy.data.materials:
        if not mat.name.startswith('SHIP_') or not mat.node_tree:
            continue
        for node in mat.node_tree.nodes:
            if node.label == 'Enamel by assembly':
                for stop in node.color_ramp.elements:
                    if abs(stop.position*112.-25.23) < .01:
                        stop.position = 23.8/112.
            if node.label == 'Enamel and binder':
                node.inputs[1].default_value = [x*1.57 for x in node.inputs[1].default_value]
            if node.label == 'Spray overlap':
                for link in node.outputs[0].links:
                    mix = link.to_node
                    if mix.type == 'MIX_RGB' and not mix.inputs[1].is_linked:
                        for i,k in ((1,.885),(2,1.085)):
                            v = mix.inputs[i].default_value
                            v[:3] = [a*k for a in v[:3]]


def _variation(nt, gain, flow, width, low, high, label):
    """Transfer a bounded fluctuation to an existing radiant gain."""
    window = nt.nodes.new('ShaderNodeMapRange')
    window.interpolation_type = 'SMOOTHSTEP'
    window.label = label
    window.location = gain.node.location + Vector((-485., -512.))
    nt.links.new(flow, window.inputs[0])
    for i,v in enumerate((*width, low*gain.default_value, high*gain.default_value), 1):
        window.inputs[i].default_value = v
    nt.links.new(window.outputs[0], gain)


def _combustion():
    """Print through the hot annulus, keeping the overloaded centre.
    All mixing and its transverse displacement come from the active VDB
    and JET's two transported shear fields.
    """
    for ob in bpy.context.scene.objects:
        if ob.type == 'VOLUME' and ob.name.startswith('JET_EMIT_S1.VDB_'):
            ob.data.render.step_size = 3.2
    for mat in bpy.data.materials:
        if not mat.name.startswith(('JET_EMIT_S1', 'BAND_EMIT_S1',
                                    'CORE_EMIT_S1_L')):
            continue
        nt = mat.node_tree
        nodes = {n.label:n for n in nt.nodes if n.label}
        if mat.name.startswith('BAND_'):
            # The brown fuel-rich film runs for about three metres.
            gate = nodes['Film depletion']
            gate.inputs[1].default_value = 2.79
            gate.inputs[2].default_value = 4.21
            glow = next(n for n in nt.nodes if n.type == 'EMISSION')
            scale = nt.nodes.new('ShaderNodeMath')
            scale.operation = 'MULTIPLY'
            scale.label = 'Cool turbine return'
            scale.location = glow.location + Vector((-200., -140.))
            scale.inputs[1].default_value = .37
            nt.links.new(glow.inputs[1].links[0].from_socket, scale.inputs[0])
            nt.links.new(scale.outputs[0], glow.inputs[1])
            continue
        gain = next((n.inputs[1] for n in nt.nodes if n.name.startswith('LOOK_Gain')), None)
        spectrum = next((n.inputs[1] for n in nt.nodes if n.name.startswith('LOOK_Spectrum')), None)
        if gain is None or spectrum is None:
            continue
        if mat.name.startswith('JET_'):
            gain.default_value *= .304
            spectrum.default_value = (1., .755, .20)
            # Centre the reaction on the moving interface, with the
            # hottest light where material turns out of the hot stream.
            nodes['Air entrainment'].inputs[1].default_value = -1.87
            nodes['Pressure expansion'].inputs[1].default_value = -34.
            nodes['Entrainment'].inputs[1].default_value = .033
            nodes['Penetration of air'].inputs[3].default_value = 2.7
            nodes['Shear centre'].inputs[1].default_value = 2.52
            nodes['Cross flow'].inputs[1].default_value *= .55
            _variation(nt, gain, nodes['Radial travel (m)'].outputs[0],
                       (-.53,.57), .18, 2.03, 'Outward heat transport')
            nodes['Emerging from turbine gas'].inputs[4].default_value = .021
            nodes['Emerging from turbine gas'].inputs[1].default_value = -16.
            nodes['Quenching'].inputs[1].default_value = .354
            nodes['Quenching'].inputs[2].default_value = .608
            nodes['Reburn'].inputs[1].default_value = 2.69
            nodes['Reburn'].inputs[2].default_value = .267
            nodes['Entrained carbon light'].inputs[1].default_value = .29
            nodes['Particle extinction'].inputs[1].default_value = .177
            absorb = next(n for n in nt.nodes if n.type == 'VOLUME_ABSORPTION')
            absorb.inputs['Color'].default_value = (.89,.835,.002,1.)
        elif mat.name.endswith('_Lance'):
            gain.default_value *= .895
            spectrum.default_value = (1., .962, .858)
            mat.cycles.volume_step_rate *= 2.25
            nodes['Diffuse outside the white region'].inputs[3].default_value = 1.65
            nodes['Confluence of five hot jets'].inputs[2].default_value = 4.94
            _variation(nt, gain, nodes['Transport'].outputs['Alpha'],
                       (.06,.94), .66, 1.27, 'Parcels in the hot core')
            # Let the two existing pressure records steer a little more
            # of the white edge. Offset stays zero at the mouth.
            pressure = nodes['Pressure at confluence']
            change = pressure.outputs[0].links[0].to_node
            change.operation = 'MULTIPLY_ADD'
            change.inputs[1].default_value = (1.56, 1.81, 1.81)
            change.inputs[2].default_value = (-.78, -.905, -.905)
        else:
            i = int(mat.name[-1])-1
            gain.default_value *= (.39, .28, .338, .221, .358)[i]
            spectrum.default_value = (1., .974, .78)
            nodes['First light inside cooling layer'].inputs[1].default_value = -1.87
            nodes['Radial distribution'].inputs[1].default_value = 2.35


def _last_grids(ob, frame, sign):
    """Carry the boundary flow forward or back across an edit handle.

    Beyond the cache the lip stays fixed. Keep the simulated shear
    moving aft by straining it along its axis, matching the existing
    subframe advection speed about 68 m back in the stream.
    """
    edge = frame + sign
    end = frame + sign*10
    curves = craft.curves(ob)
    for fc in curves:
        if fc.data_path in ('hide_render', 'hide_viewport'):
            fc.keyframe_points.insert(edge, 0.).interpolation = 'CONSTANT'
            fc.update()
    for fc in curves:
        if fc.data_path == 'location' and fc.array_index == 2:
            z = fc.evaluate(frame)
            start = fc.evaluate(edge)
            rate = (z - start)/68.
            for f, scale in ((frame-sign, 1.), (edge, 1.), (end, 1.+9.*rate)):
                ob.scale.z = scale
                ob.keyframe_insert('scale', index=2, frame=f)
            # The VDB's local origin is at the distant end of the box.
            # Compensate for it so the added strain is around the lips.
            fc.keyframe_points.insert(end, start + z*9.*rate).interpolation = 'LINEAR'
            fc.update()
            scale_z = next(c for c in craft.curves(ob)
                           if c.data_path == 'scale' and c.array_index == 2)
            for key in scale_z.keyframe_points:
                key.interpolation = 'LINEAR'
            break


def _core_handles(frames):
    """Continue the same two pressure histories outside the cut. At
    +20s the scale of the 365m shaft is unity on both handles.
    """
    mat = bpy.data.materials.get('CORE_EMIT_S1_Lance')
    if not mat:
        return
    import random
    import region_core as core
    rng = random.Random(core.SEED+100)
    streams = [core._sample(rng, core.HISTORY) for _ in range(4)]
    # Advance past the independent cooling films in the builder's order.
    for _ in range(2*len(core.LIPS)):
        core._sample(rng, core.HISTORY)
    detail = [core._sample(rng, core.NEAR_HISTORY) for _ in range(3)]
    nt = mat.node_tree
    curves = {(c.data_path,c.array_index): c for c in craft.curves(nt)}
    for name, sample, field in (('Transport',core._transport,streams),
                                ('Pressure at confluence',core._near_sample,detail)):
        ramps = nt.nodes[name].color_ramp.elements
        values = [(f, list(sample(t,1.,field))) for f,t in frames]
        for i, elem in enumerate(ramps):
            path = elem.path_from_id('color')
            for j in range(4):
                fc = curves.get((path,j))
                if fc is not None:
                    for f, row in values:
                        fc.keyframe_points.insert(f,row[i][j],options={'FAST'})
                    fc.update()


def _handles(scene):
    n = b.N[SID]
    frames = [(f,t) for f,t in b.samples(SID,pre=10,post=10) if f<0 or f>n+1]
    _core_handles(frames)
    sun = b.sky()
    if sun:
        for f,t in frames:
            s.set_flight_sky(sun,t,f)
    # The base keys run far ahead of range zero but only three exposures
    # after the cut. Continue the same flight and its opposite world offset.
    ship = scene.get('D_stack')
    for f in range(n+3, n+11):
        t = b.time_at(SID, f)
        if ship:
            s.set_stack(ship, t, f, flight=True)
        if f > n+3:
            dist = b.travel(SID, f)
            for ob, path, value in ((b.air(SID), 'location', -dist),
                                    (b.flight(SID), 'location', dist),
                                    (b.body(SID), 'rotation_euler', s.attitude(t))):
                setattr(ob, path, value)
                ob.keyframe_insert(path, frame=f)
    for ob in scene.objects:
        if ob.name.startswith(('LOW_S1_', 'VEIL_S1_')):
            for fc in craft.curves(ob):
                if fc.data_path == 'location':
                    fc.extrapolation = 'LINEAR'
            keys = getattr(ob.data, 'shape_keys', None)
            if keys:
                for fc in craft.curves(keys):
                    fc.extrapolation = 'LINEAR'
        if ob.type == 'VOLUME' and ob.name.startswith(('BAND_', 'JET_')):
            vis = next((fc for fc in craft.curves(ob) if fc.data_path=='hide_render'), None)
            if vis:
                for f, sign in ((1,-1), (n,1)):
                    if vis.evaluate(f) < .5 and vis.evaluate(f+sign) > .5:
                        _last_grids(ob, f, sign)
    for mat in bpy.data.materials:
        if mat.name.startswith(('BAND_EMIT_S1', 'VEIL_EMIT_S1')) and mat.node_tree:
            for fc in craft.curves(mat.node_tree):
                if 'DischargeFrame' in fc.data_path or 'Settling through the fold' in fc.data_path:
                    fc.extrapolation = 'LINEAR'
    if scene.node_tree:
        for fc in craft.curves(scene.node_tree):
            if 'LOOK_Seeing' in fc.data_path:
                fc.extrapolation = 'LINEAR'


def apply():
    scene = bpy.context.scene
    _track(scene.camera)
    _handles(scene)
    _day(scene)
    _weather()
    _combustion()
    _finish()
    # Preserve the show sample cap. The time budget belongs to the farm.
    samples = scene.cycles.samples
    filmlook.quality(scene, 'medium', threshold=.018)
    scene.cycles.samples = samples
    filmlook.motion_blur(scene)
    scene.frame_set(1)
