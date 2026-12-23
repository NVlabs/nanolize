"""Fit moving SLA and docking hardware to their finished receivers."""
from math import hypot
import bpy
from mathutils import Vector
import shared


def _mesh(name):
    ob = bpy.data.objects.get(name)
    if ob and ob.type == 'MESH' and not ob.hide_render and ob.data:
        return ob


def _relieve_band(band, shield):
    # Inboard hoop, clips and screw tips project through the two new
    # SM returns before separation. Recess only their inner profiles.
    # Allow for the chords of the flat dogs as well as the spun arc.
    if not band or not shield or band.data.shape_keys:
        return
    edge = max((v.co.xy.length for s in shield for v in s.data.vertices), default=0.)
    inside = min((v.co.xy.length for v in band.data.vertices), default=0.)
    if not (1.895 < inside < edge < 1.911):
        return
    shoulder = 1.924
    for vert in band.data.vertices:
        p = vert.co
        r = hypot(p.x, p.y)
        if r < shoulder:
            p.xy *= (shoulder + (r - shoulder) * .5) / r
    band.data.update()


def _relieve_sill(sill):
    # At 45 degrees the middle of the aft compression strip rolls
    # under the shear lip by 2.5 mm. Turn back its outer corner there.
    if not sill or sill.data.shape_keys:
        return
    for v in sill.data.vertices:
        p = v.co
        if abs(p.z - .0001) < .00005 and -3.309 < p.y < -3.300:
            p.z = max(p.z, -p.y - 3.303)
    sill.data.update()


def _seat(k, tongues, cap, idx):
    # The rockers still follow the end plane of the original tapered
    # covers. The thinner formed covers stop 30–38 mm short. Return the
    # central tongue to that same plane, retaining the original stroke.
    roller = bpy.data.objects.get('MOUNTS_SLA.Sliding roller %02d' % (idx+1))
    old = bpy.data.objects.get('PANELS_Spring cap' + ('.%03d' % idx if idx else ''))
    if not (tongues and cap and roller and roller.type == 'EMPTY' and old and old.hide_render
            and old.type == 'MESH' and old.parent and old.parent == cap.parent == tongues.parent
            and len(tongues.data.materials) >= 2 and len(old.data.vertices)):
        return
    if bpy.data.objects.get('PANELS_Fit.Roller seat %02d' % (idx+1)):
        return
    normal = old.rotation_quaternion @ Vector((0, 0, 1))
    foot = old.location - normal * max(v.co.z for v in old.data.vertices)
    if not (3.32 < foot.xy.length < 3.33 and .049 < foot.z < .051 and normal.z > .96):
        return
    along = Vector((-foot.y, foot.x, 0)).normalized()
    out = along.cross(normal)
    # A revised cover may already carry its own bearing pad.
    contact = foot + .055*out
    if any((v.co - contact).length < .024 for part in (cap, tongues) for v in part.data.vertices):
        return
    # Extrude the short bearing face between the two cast cheeks.
    section = ((-.017, 0), (.077, 0), (.081, .004), (.081, .013),
               (.074, .020), (.029, .052), (-.017, .052))
    verts = [foot + along*y + out*r + normal*h
             for y in (-.029, .029) for r,h in section]
    n = len(section)
    faces = [tuple(range(n)), tuple(reversed(range(n, 2*n)))]
    for i in range(n):
        j = (i+1) % n
        faces.append((i, i+n, j+n, j))
    k.mesh('Roller seat %02d' % (idx+1), verts, faces, tongues.data.materials[1],
           cap.parent, bevel=.0015)


def _dock_latches():
    # The factory bore was the target of the active pawls. The dressed
    # receiver has recessed pins 37.1 mm below the land instead. Extend
    # only the tips and their wear faces, keeping all pivot keys intact.
    pins = _mesh('DROGUE_LM.Receiver • trunnions')
    if not pins or len(pins.data.vertices) != 5760:
        return
    if abs(min(v.co.z for v in pins.data.vertices) + .04482) > .0001:
        return
    change = set()
    for i in range(12):
        suffix = ('.%03d' % i) if i else ''
        pawl = _mesh('PROBE_CSM.Docking latch | pawl' + suffix)
        shoe = _mesh('PROBE_CSM.Docking latch | shoe' + suffix)
        if not pawl or not shoe or shoe.parent != pawl.parent:
            return
        for ob, count, end in ((pawl, 16, .068), (shoe, 72, .063)):
            me = ob.data
            if (me.shape_keys or len(me.vertices) != count or
                    abs(max(v.co.z for v in me.vertices) - end) > .00001):
                return
            change.add(me)  # All twelve convex wear faces share one mesh.
    for me in change:
        for v in me.vertices:
            if v.co.z > .050:
                v.co.z += .0256
                if v.co.x > .014:
                    v.co.x += .00126
        me.update()


def _capture_seat():
    # The three extended toggles were suspended 22 mm above the anvil,
    # inside the empty throat. Return its wall over the open jaws. The
    # pilot still bottoms directly on the original central bearing face.
    throat = _mesh('DROGUE_LM.Well rim • throat')
    pad = _mesh('DROGUE_LM.Anvil centre')
    catch = _mesh('PROBE_CSM.Probe head | catch')
    col = bpy.data.collections.get('DROGUE')
    if not (throat and pad and catch and col and throat.parent == pad.parent
            and pad.parent and pad.active_material and len(catch.data.vertices) == 18):
        return
    if (abs(max(v.co.x for v in catch.data.vertices) - .0199) > .0001 or
            abs(pad.location.z - 6.049) > .0001 or
            bpy.data.objects.get('DROGUE_Fit.Capture seat')):
        return
    k = shared._Kit('DROGUE_Fit')
    k.collection = col
    profile = [(.086, .005), (.095, .005), (.095, .041), (.091, .046),
               (.078, .046), (.076, .044), (.076, .040), (.086, .040), (.086, .005)]
    seat = shared._csm_shell(k, 'Capture seat', profile, pad.active_material, pad.parent, 108)
    seat.location.z = pad.location.z + .001
    seat.data.set_sharp_from_angle(angle=.52)


def finish():
    _dock_latches()
    _capture_seat()
    shield = [o for o in (_mesh('SERVICE_Flight.Shield lip'),
                          _mesh('SERVICE_Flight.Sill gasket')) if o]
    lip = _mesh('MOUNTS_SLA.Shear lip')
    panels = bpy.data.collections.get('PANELS')
    if panels is None:
        return
    k = shared._Kit('PANELS_Fit')
    k.collection = panels
    for i in range(4):
        prefix = 'PANELS_Q%d.' % (i+1)
        _relieve_band(_mesh(prefix + 'Locking band'), shield)
        if lip:
            _relieve_sill(_mesh(prefix + 'End sills'))
            for j in (2*i, 2*i+1):
                _seat(k, _mesh(prefix + 'Hinge tongues'), _mesh(prefix + 'Spring caps'), j)
