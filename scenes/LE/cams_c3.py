"""Camera proposal c3 (bold) for scene E, "The empty ring".

apply(shots=None) re-keys CAM_S1..CAM_S4. Needs only base.py (constants and
the reconstructed station paths). S1-S3 stay on the lead's stabilised sea
stations (the only place a camera can stand): what changes is the glass and
where the tracker holds the vehicle in the gate. S4 stays bolted to the S-II
seat, moved inside its zone so that the two near J-2 jackets become a real
foreground gap.
"""
import bpy
from mathutils import Vector
import base as b

# ---- S1..S3: tracking telescopes -------------------------------------------
# lens  : focal length in mm on the 36 mm gate (base.LENSES is the lead's)
# aim_z : station on the vehicle axis that the tracker holds
# off   : (dx, dy) added to the lead's irregular lag-and-recover keys
#         (gate fractions, x right, y down), so the mount keeps its small
#         organic wander
# drift : extra (dx, dy) reached linearly over the shot (a tracker that
#         slowly lets the vehicle run ahead, or recovers it)
TRACK = {
    'S1': dict(lens=7600., aim_z=0., off=(-.085, .105), drift=(.0, .0)),
    'S2': dict(lens=3000., aim_z=b.CUT, off=(.16, .0), drift=(.0, .0),
               zoom=(50, 87, 5200., (-.08, .0))),
    'S3': dict(lens=26000., aim_z=b.CUT, off=(.18, -.14), drift=(-.01, .03)),
}
# ---- S4: bolted S-II seat ---------------------------------------------------
# dloc  : offset from base.AFT_BRACKET in station metres (inside the zone):
#         0.50 m round the thrust structure, so the lens sits over the gap
#         BETWEEN the two near J-2s and both jackets stand in the corners
# lens  : mm; 30 gives the ring .29 H at the last frame
# shift : fixed gate offset that puts the ring centre on (.57, .48) at f159
AFT = dict(dloc=(.0, .32, .0), lens=30.0, shift=(-0.0035, -0.0059))


def _clear(o):
    for c in list(o.constraints):
        o.constraints.remove(c)
    o.animation_data_clear()
    if o.data:
        o.data.animation_data_clear()


def _linear(idb):
    a = idb.animation_data
    if a and a.action:
        for fc in a.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'


def _tracker(sid):
    cam = bpy.data.objects.get('CAM_' + sid)
    if cam is None:
        return
    p = TRACK[sid]
    _clear(cam)
    cam.parent = None
    lens = cam.data
    cam.rotation_mode = 'QUATERNION'
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = 36.
    lens.lens = p['lens']
    lens.clip_start = 10.
    lens.clip_end = 1e9
    lens.dof.use_dof = False
    n = b.FRAMES[sid]
    for f, t in b.samples(sid):
        pos = b.camera_pos(sid, f)
        aim = b.station(p['aim_z'], t)
        cam.location = pos
        # vertical held, no roll: the mount is a levelled alt-az tracker
        cam.rotation_quaternion = (aim - pos).to_track_quat('-Z', 'Y')
        x, y = b.screen_pin(sid, f)
        u = min(1., max(0., (f - 1) / (n - 1.)))
        x += p['off'][0] + p['drift'][0] * u
        y += p['off'][1] + p['drift'][1] * u
        z = p.get('zoom')
        if z:
            # one slow, eased tightening after the event (f0, f1, lens, (dx, dy))
            w = min(1., max(0., (f - z[0]) / float(z[1] - z[0])))
            w = w * w * w * (w * (6. * w - 15.) + 10.)
            lens.lens = p['lens'] + (z[2] - p['lens']) * w
            x += z[3][0] * w
            y += z[3][1] * w
            lens.keyframe_insert('lens', frame=f)
        lens.shift_x = .5 - x
        lens.shift_y = (y - .5) * 9. / 16.
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
        lens.keyframe_insert('shift_x', frame=f)
        lens.keyframe_insert('shift_y', frame=f)
    _linear(cam)
    _linear(lens)


def _aft():
    cam = bpy.data.objects.get('CAM_S4')
    if cam is None:
        return
    par = cam.parent                      # BASE_Seat, keyed with the attitude
    q = cam.rotation_quaternion.copy() if cam.rotation_mode == 'QUATERNION' \
        else cam.rotation_euler.to_quaternion()
    _clear(cam)
    cam.parent = par
    cam.rotation_mode = 'QUATERNION'
    cam.location = Vector(b.AFT_BRACKET) + Vector(AFT['dloc'])
    cam.rotation_quaternion = q           # same sighting axis: rigid, no pan
    lens = cam.data
    lens.sensor_fit = 'HORIZONTAL'
    lens.sensor_width = 36.
    lens.lens = AFT['lens']
    lens.shift_x, lens.shift_y = AFT['shift']
    lens.clip_end = 1e9
    n = b.FRAMES['S4']
    for f in (0, 1, n, n + 1):
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if shots is None:
        shots = list(b.FRAMES)
    if isinstance(shots, str):
        shots = [shots]
    for sid in shots:
        sid = str(sid).upper()
        if sid in TRACK:
            _tracker(sid)
        elif sid == 'S4':
            _aft()
