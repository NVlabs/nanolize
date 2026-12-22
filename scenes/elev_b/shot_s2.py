"""The second dawn. The descending boom slides south past the west roof."""
import math

import bpy
from mathutils import Vector, Quaternion

import base
import filmlook


# Positions in the dock frame. Sight lines are slopes per metre of descent.
START = (-17.51, -1.81, 102.48)
END = (-17.965, -4.38, 99.72)
SLOPE = (.152, -.006)
END_SLOPE = (.159, .0025)
ROLL = 8.6
PRIME = 132.


def _camera(cam):
    d = cam.data
    cam.animation_data_clear()
    cam.constraints.clear()
    d.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    d.sensor_fit, d.sensor_width = 'HORIZONTAL', 36.
    d.lens = PRIME
    d.clip_start, d.clip_end = .025, 1e9
    d.dof.focus_object = None
    d.dof.aperture_blades = 6
    d.dof.aperture_rotation = math.radians(17.8)
    filmlook.dof(cam, 'medium', fstop=6.3)

    # Nonzero speed at the trims. Let the car cross the sky while the head
    # takes up a little of its travel. The Sun stays behind the radiator
    # through the coast beat. Only translation exposes it.
    v0, v1 = Vector((*SLOPE, -1.)), Vector((*END_SLOPE, -1.))
    cant = Quaternion((0, 0, 1), math.radians(ROLL))
    count = base.FRAMES['S2']
    for f in range(1, count+1):
        t = (f-1)/(count-1)
        travel = t*(.36+.64*t*(3.-2.*t))
        cam.location = Vector(START).lerp(Vector(END), travel)
        # Feather out the last handspan of the southward move. Keep the
        # early sightline, and the timing of first light past the fairing.
        cam.location.y += .225*t**4
        view = v0.lerp(v1, travel)
        # Less than two pixels of slow deflection in the long mount.
        view.x += .000079*math.sin(6.2*t+.3) + .000021*math.sin(15.3*t)
        view.y += .000092*math.sin(5.3*t-.8) - .000032*math.sin(12.2*t)
        cam.rotation_quaternion = base.camera_rotation((0,0,0), view, (1,0,0)) @ cant

        # Follow the actual printed surface, in axial distance.
        g = f + base.OFFSETS['S2']
        roof = Vector((-1.94, .42, 5.968 + base.car_z(g)))
        d.dof.focus_distance = (roof-cam.location).dot(view.normalized())
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
        d.keyframe_insert('dof.focus_distance', frame=f)

    for ob in (cam, d):
        for curve in ob.animation_data.action.fcurves:
            for k in curve.keyframe_points:
                k.interpolation = 'LINEAR'


def _strip(scene, name, pos, aim, watts, size, color, spread, roll):
    lamp = bpy.data.lights.new('S2_' + name, 'AREA')
    lamp.shape = 'RECTANGLE'
    lamp.size, lamp.size_y = size
    lamp.energy = watts
    lamp.color = color
    lamp.spread = math.radians(spread)
    lamp.cycles.max_bounces = 1
    ob = bpy.data.objects.new(lamp.name, lamp)
    scene.collection.objects.link(ob)
    ob.location = pos
    q = (Vector(aim)-Vector(pos)).to_track_quat('-Z','Y')
    ob.rotation_euler = (q @ Quaternion((0,0,1), math.radians(roll))).to_euler()


def _balance(scene):
    # Meter the crown first. Flag down the repeat of the number on the door.
    scene.view_settings.exposure += .24
    trims = {
        'OPTICS_LAMP_Inspect': .105,
        'OPTICS_LAMP_Flood': .90,
        'OPTICS_LAMP_Graze': .31,
        'LOOK_Flood skirt': .68,
        'LOOK_Along rail': .40,
        'LOOK_West boom': .81,
        'LOOK_South rail': .59,
        'LOOK_Lower plate': 2.5,
    }
    for name, scale in trims.items():
        ob = bpy.data.objects.get(name)
        if ob is None or ob.type != 'LIGHT':
            continue
        lamp = ob.data
        lamp.energy *= scale
        if name == 'OPTICS_LAMP_Flood' and lamp.type == 'SPOT':
            lamp.spot_size = math.radians(60.)
            lamp.spot_blend = .805
            lamp.temperature = 4130.
            lamp.shadow_soft_size = .52
        elif name == 'LOOK_Lower plate':
            lamp.color = (.50, .75, 1.)

    # Narrow returns off the rails pick up the ways and lower receiver.
    _strip(scene, 'Ways', (5.3,-5.9,6.5), (2,-4.92,4.32), 17., (1.9,.16),
           (.66,.84,1.), 74., 11.)
    # The near north pin climbs through a narrow reflection of the keeper.
    _strip(scene, 'Keeper', (-1.55,5.75,6.15), (-2,3.82,3.4), 1.85, (1.06,.121),
           (.68,.845,1.), 47., 4.)
    _strip(scene, 'Crossbeam', (-6.65,1.18,3.0), (0,0.,-56.), 370., (2.1,.19),
           (.54,.78,1.), 16., -5.)
    # A warmer return at the freight rack describes the swinging tether.
    # Spill by the window catches the turning face of the shutter.
    _strip(scene, 'Locker', (-4.1,-14.48,5.17), (-5,-13.,4.64), 3.25, (.66,.08),
           (1.,.63,.33), 95., 39.)
    _strip(scene, 'Coaming', (-3.5,-10.6,4.66), (-1,-10,4), 2.65, (.94,.18),
           (1.,.45,.202), 76., 80.)

    # Keep the metering and grain in look.py. A little less broad scatter
    # here leaves the white and blue bands legible beside the solar image.
    if scene.use_nodes:
        for name, strength in [('LOOK_Iris',.030), ('LOOK_Bead',.22),
                               ('FILM_lens_halation',.078)]:
            n = scene.node_tree.nodes.get(name)
            if n and n.inputs.get('Strength'):
                n.inputs['Strength'].default_value = strength
                if name == 'LOOK_Bead':
                    n.inputs['Size'].default_value = .747

    weather = bpy.data.materials.get('EARTH_EMIT_TradeWinds')
    if weather:
        for node in weather.node_tree.nodes:
            if node.type == 'EMISSION':
                node.inputs['Strength'].default_value *= 2.**.55


def _contacts():
    # The copper shows through the back of the blanket. Its glint is a
    # directional transmission lobe, independent of the silicon BSDF.
    mat = bpy.data.materials.get('SOLAR_EMIT_Silicon and amber film')
    if not mat:
        return
    from region_solar import Graph
    g = Graph(mat)
    def term(op, scale):
        return next((n for n in g.tree.nodes if n.type == 'MATH'
                     and n.operation == op and not n.inputs[1].is_linked
                     and math.isclose(n.inputs[1].default_value, scale, rel_tol=1e-6)), None)
    # Reuse the stable cell ID at the contact, never a time-varying seed.
    scatter = term('MULTIPLY_ADD', .64)
    incidence = term('SUBTRACT', .06116)
    acceptance = term('MULTIPLY_ADD', 1/.00292)
    if scatter and incidence and acceptance and scatter.inputs[0].is_linked:
        cell = scatter.inputs[0].links[0].from_socket
        variation = math.radians(.5)
        normal = g.ma(cell, variation, .06135 - .5*variation)
        normal.node.label = 'S2 / contact tilt'
        normal.node.location = incidence.location + Vector((-235, -186))
        g.connect(normal, incidence.inputs[1])
        acceptance.inputs[1].default_value = 1/.00415
        curl = term('MULTIPLY', .00137)
        if curl:
            curl.inputs[1].default_value = .00375


def _tapes():
    # Bias laps in the burnished lanes. Use the actual metre coordinates
    # and existing wear field so the marks stay still as the car brakes.
    if not bpy.data.materials.get('CAR_Line_Track 1'):
        return
    from region_solar import Graph
    for i, (level, slope, half, wear) in enumerate((
            (20.7, .42, .20, .16), (12.9, -.33, .48, .11),
            (16.3, .87, .34, .21), (14.6, -.18, .135, .145)), 1):
        mat = bpy.data.materials.get('CAR_Line_Track %d' % i)
        if not mat:
            continue
        g = Graph(mat)
        rough = g.p.inputs['Roughness'].links[0].from_socket
        color = g.p.inputs['Base Color'].links[0].from_socket
        grain = next(n.outputs['Fac'] for n in g.tree.nodes if n.type == 'TEX_NOISE')
        x, _, z = g.node('SeparateXYZ',g.node('TexCoord').outputs['Object']).outputs
        distance = g.abs(g.sub(g.ma(x, slope, z), level))
        edge = g.ramp(distance, half+.04, half*.49)
        patch = g.mul(edge, g.ramp(grain,.37,.65))
        # A little more diffuse scatter on the abraded approach to the
        # rollers broadens the black reflection just above the throat.
        base_rough = g.ma(g.ramp(z, 16., 10.), .102, rough)
        g.output('Roughness', g.ma(patch, wear, base_rough))
        g.output('Base Color', g.mix(g.mul(patch,.41), color, (.13,.145,.16,1)))
        g.layout()


def apply():
    scene = bpy.context.scene
    _camera(scene.camera)
    filmlook.motion_blur(scene, .5)
    count = scene.cycles.samples
    filmlook.quality(scene, 'medium', threshold=.035)
    scene.cycles.samples = count
    _balance(scene)
    _contacts()
    _tapes()
    scene.frame_set(scene.frame_current)
