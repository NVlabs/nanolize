"""S3 • Straight out in front. Units in metres, on the 24 fps shot clock.
The pressure frame is our fixed reference. The sky turns with the LM's roll.
"""
import math

import bpy
from mathutils import Matrix, Quaternion, Vector

import base
import filmlook

UP = Vector((0, 0, 1))
LENS = 50.
BANK = 2.8
G_OFFSET = base.START['S3'] - 1


def _orientation(x, z):
    back = Vector((-x, 1, -z)).normalized()
    right = UP.cross(back).normalized()
    axes = Matrix((right, back.cross(right), back)).transposed()
    return axes.to_quaternion() @ Quaternion(UP, math.radians(BANK))


def _end():
    # Set the head angle once. End on the centre of the caution in S4.
    d = base.earth_dir(G_OFFSET + 70)
    a, b = -.10, -.435
    for _ in range(6):
        x, y, z = _orientation(a, b).inverted() @ d
        a -= (0.5 - .402) * 36 / LENS - x/z
        b -= (0.5 - .302) * 20.25 / LENS + y/z
    return a, b


def _shock(f, frequency, damping):
    # Two brief responses through the camera mount, in phase with the jets.
    v = 0.
    for pulse, sign in ((33, 1.), (38, -.73)):
        t = f - pulse + .68
        if t > 0.:
            v += sign * math.sin(frequency*t) * math.exp(-damping*t)
    return v


def _move(camera):
    c = camera.data
    for ob in (camera, c):
        ob.animation_data_clear()
    camera.rotation_mode = 'QUATERNION'
    c.type = 'PERSP'
    c.sensor_fit = 'HORIZONTAL'
    c.sensor_width, c.lens = 36, LENS
    c.clip_start, c.clip_end = .004, 1e9
    c.dof.focus_object = None
    c.dof.aperture_blades = 8
    c.dof.use_dof = True
    c.dof.aperture_fstop = 40.
    start = Vector((-.539, -1.265, 5.258))
    end = Vector((-.612, -1.194, 5.298))
    head_x, head_z = _end()
    # Ease away from the pane as the line of sight drops below the handrail.
    # Keep the head level in the cabin. Continue sliding through both cuts.
    for quarter in range(-36, 321):
        f = quarter / 4.
        travel = .79 * base.smooth((f+7)/42) + .21 * (f-1)/69
        tilt = base.smooth((f+1)/25)
        settle = 1 - .83*base.smooth((f-22)/50) - .17*(f-22)/48
        a = _shock(f, 1.83, .389)
        b = _shock(f, 1.48, .462)
        camera.location = start.lerp(end, travel) + Vector((.00016*b, 0, -.00034*a))
        camera.rotation_quaternion = _orientation(
            head_x - .013*(1-tilt) + .035*settle*tilt + .00038*b,
            -.211 + (head_z+.211+.037*settle)*tilt + .00082*a)
        camera.keyframe_insert('location', frame=f)
        camera.keyframe_insert('rotation_quaternion', frame=f)
        # From the ferrule to 3.91 m. The infinity blur is under two pixels.
        dioptres = .256 + 1.60 * (1 - base.smooth((f-1)/10))
        c.dof.focus_distance = 1 / dioptres
        c.dof.keyframe_insert('focus_distance', frame=f)
    for ob in (camera, c):
        base._linear(ob)


def _clock(t):
    # Hermite segments. Preserve the first view of the mare and its limb,
    # shortening only the blind part of the turn. The last few degrees take
    # almost half a bar. All rates rejoin the global clock at the endpoints.
    steps = [(1,1,1), (9,12,1.04), (15,15.1,.36), (24,17.95,.38),
             (29,20.5,.71), (33,24.25,1.24), (38,33,2.24), (42,42,1)]
    for (x0,y0,k0),(x1,y1,k1) in zip(steps, steps[1:]):
        if x0 <= t <= x1:
            u = (t-x0)/(x1-x0)
            return (y0 + (y1-y0)*base.smooth(u)
                    + (x1-x0)*u*(1-u)*(k0*(1-u)-k1*u))
    return t


def _roll():
    """Spend a little more of the roll on the limb and the arriving Earth.
    Lamp, lunar scattering, air and the two bodies share the same time map.
    """
    for action in bpy.data.actions:
        if action.get('G_clock') != G_OFFSET:
            continue
        if not action.name.startswith(('BASE_ENU', 'BASE_LAMP_Sun', 'HOME_', 'MARE_',
                                       'LOOK_Pane_LMP', 'LOOK_Pane_CDR')):
            continue
        for fc in action.fcurves:
            track = (action.name.startswith('MARE_') and
                     fc.data_path == 'rotation_euler' and fc.array_index == 1)
            for key in fc.keyframe_points:
                f = key.co.x
                if track:
                    # Replace the two editorial jumps just beyond the cut.
                    if -12 <= f <= 82:
                        key.co.y = (398000 + (f-42)*765/base.FPS) / base.MOON_R
                elif 1 < f < 42:
                    key.co.x = _clock(f)
            if track:
                for f in (-10, 80):
                    angle = (398000 + (f-42)*765/base.FPS) / base.MOON_R
                    k = fc.keyframe_points.insert(f, angle)
                    k.interpolation = 'LINEAR'
            fc.update()


def _glint(tag, pos, target, size, spread, watts, tint, angle):
    """A soft sliver of a practical or a reflection off a nearby surface."""
    name = 'S3_' + tag
    d = bpy.data.lights.new(name, 'AREA')
    d.shape = 'ELLIPSE'
    d.size, d.size_y = size
    d.spread = math.radians(spread)
    d.energy = watts
    d.color = tint
    d.cycles.max_bounces = 1
    ob = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = pos
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = ((Vector(target)-Vector(pos)).to_track_quat('-Z','Y')
                              @ Quaternion(UP, math.radians(angle)))
    return ob


def _bushing():
    # The two opposed jet firings wind up the rubber mount. Superimpose
    # its slower return on the existing fast metallic rattle. Keep the
    # outer bearing fixed and the opposite end in its recessed cup.
    pivot = bpy.data.objects.get('WINDOW_LM.Outboard pivot')
    if pivot is None:
        return
    curve = pivot.animation_data.action.fcurves.find('rotation_euler', index=1)
    for key in curve.keyframe_points:
        f = key.co.x
        if -10 <= f <= 90:
            key.co.y -= .00325 * _shock(f, .644, .145)
    curve.update()


def _air():
    # Use a broader falloff at grazing incidence for the air alone.
    # Neither the Sun nor Earth's size or phase changes.
    m = bpy.data.materials.get('HOME_EMIT_Orb.Rayleigh')
    if not m:
        return
    nodes = m.node_tree.nodes
    light = nodes['HOME_Last light on high cloud']
    day = next(l.to_node for l in light.outputs[0].links if l.to_node.type == 'MAP_RANGE')
    day.inputs['From Min'].default_value = -.20
    light.inputs[2].default_value = .282
    nodes['HOME_Twilight'].inputs['From Max'].default_value = .162


def _coatings():
    """Integrate the soft returns from the lamp pans on parallel glass.

    The low reflectance of the two coatings made a rare bright sample on
    black quite conspicuous. Evaluate the lobes on the mirror ray, in LM
    metres, using the physical positions of the practicals. Keep the
    original optical loss, seal roll-off and glove tracks on each pane.
    """
    from region_window_optics import Graph
    m = bpy.data.materials.get('WINDOW_LMP.Pressure glass')
    outer = bpy.data.materials.get('WINDOW_LMP.Silica')
    if not m or not outer:
        return
    # One combined broad return for the two parallel faces. The outer
    # face still attenuates the transmitted ray through its own coating.
    t = outer.node_tree
    t.links.new(t.nodes['Transparent BSDF'].outputs[0], t.nodes['Mix Shader'].inputs[1])
    m.cycles.emission_sampling = 'NONE'
    g = Graph(m,clear=False)
    nodes = g.nt.nodes
    geom = g.node('NewGeometry',0)
    incident = g.vector(1,'SCALE',geom.outputs['Incoming'],-1.)
    ray = g.vector(2,'REFLECT',incident,geom.outputs['Normal'])
    hit = geom.outputs['Position']

    def source(name, widths, radiance):
        # Resolve the perpendicular miss vector on the source axes.
        # Widths include widening by the coating and the diffuser.
        lamp = bpy.data.objects['S3_' + name]
        q = lamp.rotation_quaternion
        diff = g.node('VectorMath',3)
        diff.operation = 'SUBTRACT'
        diff.inputs[0].default_value = lamp.location
        g.set(diff,1,hit)
        v = diff.outputs[0]
        dist = g.vector(4,'DOT_PRODUCT',ray,v)
        miss = g.vector(6,'SUBTRACT',v,g.vector(5,'SCALE',ray,dist))
        x,y = [g.vector(7,'DOT_PRODUCT',miss,(q @ Vector(axis))/w)
               for axis,w in zip(((1,0,0),(0,1,0)), widths)]
        radius = g.math(9,'MULTIPLY_ADD',x,x,g.math(8,'MULTIPLY',y,y))
        strength = g.math(11,'POWER',g.math(10,'ADD',radius,1.),-2.)
        power = g.node('Math',12,strength,radiance)
        power.operation = 'MULTIPLY'
        if name == 'Mare_return':
            for f in (-10,1,4,7,9,11,13,15,17,19,21,23,25,42,80):
                k = base.smooth((f-7)/15)
                diff.inputs[0].default_value = (-.622+.365*k,-1.317+.065*k,5.44-.017*k)
                diff.inputs[0].keyframe_insert('default_value',frame=f)
                power.inputs[1].default_value = radiance*(1-base.smooth((f-8)/15))
                power.inputs[1].keyframe_insert('default_value',frame=f)
        return g.vector(13,'SCALE',tuple(lamp.data.color),power.outputs[0])

    cool = source('Liner',(.154,.064),.53)
    brow = source('Brow',(.132,.045),.18)
    sweep = source('Mare_return',(.239,.125),.59)
    cloth = source('Quilt',(.287,.092),.39)
    colour = g.vector(15,'ADD',g.vector(14,'ADD',cool,brow),g.vector(14,'ADD',sweep,cloth))
    # Low diffuse return on the seal edge and the wiped
    # part of the pressure pane. The centre stays nearly clear.
    colour = g.vector(16,'ADD',colour,(.020,.027,.035))
    spec = nodes['Glossy BSDF'].inputs['Color'].links[0].from_socket
    # Outer coating has a cooler tint. Allow for both passes through
    # the inner sheet and the rise in reflectance towards the seal.
    scale = g.math(14,'MULTIPLY_ADD',nodes['Map Range'].outputs[0],.0108,.00150)
    other = g.vector(15,'SCALE',(.77,.91,1.),scale)
    spec = g.vector(16,'ADD',spec,other)
    lum = g.vector(17,'MULTIPLY',colour,spec)
    dry = nodes['Diffuse BSDF'].inputs['Color'].links[0].from_socket
    lum = g.vector(18,'ADD',lum,g.vector(17,'SCALE',dry,.162))
    result = g.node('Emission',19,lum,1.)
    g.nt.links.new(result.outputs[0],nodes['Add Shader'].inputs[1])
    g.nt.links.new(nodes['Add Shader'].outputs[0],nodes['Mix Shader'].inputs[1])


def _port(sc):
    import look
    sc.view_settings.exposure += .085
    # Light on the shaft and lip from the right recess and its shield.
    _glint('Recess_edge', (-.859,-1.336,5.374), (-.621,-1.80,5.128),
           (.115,.026), 80, .069, (1.,.67,.45), 5)
    _glint('Brow', (-.615,-1.576,5.392), (-.698,-1.723,5.156),
           (.170,.019), 19, .0048, (1.,.77,.598), 14)
    # White instrument bank and a dim return from the cabin lining.
    _glint('Scales', (-.369,-1.617,4.895), (-.731,-1.754,5.102),
           (.221,.035), 62, .034, (.49,.76,1.), 35)
    _glint('Liner', (-.741,-1.349,5.258), (-.814,-1.616,4.964),
           (.117,.028), 35, .0068, (.48,.76,1.), 27)
    _glint('Quilt', (-.110,-1.334,5.352), (-.561,-1.79,5.06),
           (.38,.059), 70, .042, (.59,.77,1.), -23)

    # Pale light returned by the overhead pad. It travels as the mare
    # vanishes. Use the same path for its reflection on the glass.
    pad = _glint('Mare_return', (-.622,-1.317,5.44), (-.643,-1.766,5.150),
                 (.386,.159), 66, .100, (.658,.797,1.), 2)
    if hasattr(look, '_diffuser'):
        look._diffuser(pad)
    for f in (-10,1,3,5,7,8,10,12,14,16,18,20,22,23,25,40,80):
        k = base.smooth((f-7)/15)
        pad.location = (-.622+.365*k, -1.317+.065*k, 5.44-.017*k)
        pad.keyframe_insert('location', frame=f)
        pad.data.energy = .100 * (1-base.smooth((f-8)/15))
        pad.data.keyframe_insert('energy', frame=f)


def apply():
    sc = bpy.context.scene
    _move(sc.camera)
    _roll()
    _bushing()
    _port(sc)
    _coatings()
    _air()
    filmlook.quality(sc, 'close')
    filmlook.motion_blur(sc, .25)
    sc.frame_set(sc.frame_current)
