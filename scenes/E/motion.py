"""Secondary motion inside Columbia. Only the shadow paths of loose webbing.

The same practical and upper liner stay fixed throughout. The two lengths
of tape are outside the FOV. Their shadows come from the real finite
sources in look.py. No extra illumination, plate or modification of a
fitting, camera or existing animation.
"""
from math import atan2, cos, sin, radians, tau
import bpy
from mathutils import Vector, Matrix, Quaternion


# positions in mm in the port frame, then the distance along the light ray,
# slant across the diffuser, width of web, pin offset, free length
_SPILL = ((369, -213, 117), (131, -68, -54), 90., 3., 10.8, 125., 184.)
_LINER = ((-342, -164, 208), (-156, -110, -15), 109., -6., 19., 74., 122.)

# offset on the light plane (mm), amplitude, primary period in frames,
# frame of upward crossing. Different moments within the same movement.
_WARM = {
    'S1': (-1., 20., 181., -57.),
    'S2': (0., 17., 199., 41.),
    'S3': (3., 22., 208., 16.),
    'S4': (8., 9.5, 121., -23.),
}
_COOL = {
    'S1': (9., 20., 155., 26.),
    'S2': (5., 27., 186., -27.),
    'S3': (6., 18., 151., -63.),
    'S4': (19., 18., 161., 28.),
}


def _tape(base, name, lamp, profile, phase):
    takes = {sid: [key for _, key in base.CUTS[sid]]
             for sid in profile if base.CUTS.get(sid)
             and not bpy.data.objects.get(name+'.'+sid)}
    if not takes:
        return 0
    origin, aim, depth, slant, width, arm, length = lamp
    origin = Vector(origin)
    beam = (Vector(aim) - origin).normalized()
    u = beam.cross(Vector((0., 0., 1.))).normalized()
    v = u.cross(beam)
    angle = radians(slant)
    u, v = u*cos(angle) + v*sin(angle), v*cos(angle) - u*sin(angle)
    mount = Matrix((u, v, -beam)).transposed().to_quaternion()
    center = origin + beam*depth
    # A narrow bend and a slight twist left from folding the end over.
    # The origin stays at the anchorage as the free portion turns in air.
    coords, faces = [], []
    for i in range(25):
        s = i / 24.
        bend = 2.7*sin(5.9*s+phase)*s
        twist = .46*sin(4.3*s+phase)*s
        # The tape feeds through the eye folded up. Narrow it there,
        # where the shadow gets close to the door. The turn at the
        # loose end is more edge-on.
        u0 = min(1., max(0., (s-.09)/.45))
        folded = .10+.90*u0*u0*(3.-2.*u0)
        end = min(1., max(0., (s-.69)/.25))
        half = width*.5*folded*(1.-.31*end*end*(3.-2.*end))
        for y in (-half, half):
            coords.append((-.001*length*s, .001*(bend+y*cos(twist)),
                           .001*(3.6*sin(5.*s)*s+y*sin(twist))))
        j = i*2
        if i:
            faces.append((j-2,j-1,j+1,j))

    mesh = bpy.data.meshes.new(name+'.Web')
    mesh.from_pydata(coords, [], faces)
    mesh.update()
    col = base.group('MO1')
    count = 0
    for sid, epochs in takes.items():
        mean, excursion, period, start = profile[sid]
        tape = bpy.data.objects.new(name+'.'+sid, mesh)
        col.objects.link(tape)
        tape.display_type = 'WIRE'
        tape.visible_camera = tape.visible_diffuse = tape.visible_glossy = False
        tape.visible_transmission = tape.visible_volume_scatter = False
        tape.visible_shadow = True
        tape.location = (center + arm*u) * .001
        tape.rotation_mode = 'QUATERNION'
        # One continuous pass right across a registered world cut. Different
        # phases at the four returns so no gesture restarts at a shot head.
        for frame in range(-5, 223, 3):
            t = frame-start
            drift = tau*t/period
            disp = (mean + excursion*sin(drift) + 2.*sin(tau*t/79.+phase)
                    + .57*sin(tau*t/36.7+phase*.7))
            turn = -atan2(disp, arm)
            roll = (.34*sin(drift-.69)+.14*sin(tau*t/58.3+phase)
                    + .046*sin(tau*t/26.6-1.2))
            tape.rotation_quaternion = (mount @ Quaternion((0,0,1),turn)
                                        @ Quaternion((1,0,0),roll))
            tape.keyframe_insert(data_path='rotation_quaternion',frame=frame)
        base.epochs(tape,*epochs)
        count += 1
    return count


def apply():
    """Make the set that is in the scene move."""
    for name, light, waves, phase in (
        ('MO1_Spill', _SPILL, _WARM, .39),
        ('MO1_Liner', _LINER, _COOL, 2.17),
    ):
        count, note = 0, ''
        try:
            import base
            if any(o.type == 'MESH' and o.name.startswith(('RIM_', 'HATCH_', 'TURN_', 'LEAF_'))
                   for o in bpy.context.scene.objects):
                count = _tape(base, name, light, waves, phase)
        except Exception as exc:
            note = ' (skipped %s)' % exc
        print('%s animated %d shadow casters%s' % (name, count, note))
