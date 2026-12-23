"""Camera proposal c3 (bold) for "Nose to nose".

apply(shots=None) re-poses the existing CAM_<id> objects: position, aim, roll,
lens, focus and a slow linear move over the shot's frames, plus a few pixels of
operator drift (F-curve noise, lives in the file, no Python at render time).
Needs no file but itself; `base` is used only for constants when available.
"""
import math
import bpy
from mathutils import Vector as V, Quaternion as Q

try:
    import base as _base
    _BZ = float(_base.BELL_Z)
    _FRAMES = dict(_base.FRAMES)
except Exception:
    _BZ = -23.94
    _FRAMES = dict(S1=70, S2=105, S3=70, S4=71, S5=185, S6=61)


def _polar(r, deg, z):
    a = math.radians(deg)
    return V((r * math.cos(a), r * math.sin(a), z))


def _view(p, aim, angle):
    """Look from p at aim; the stack's +Z projects `angle` degrees up from screen right."""
    q = (V(aim) - V(p)).to_track_quat('-Z', 'Y')
    return q @ Q((0, 0, 1), math.radians(90 - angle))


# id: (cam start, aim start, cam end, aim end, lens mm, roll angle, f-stop, focus point or None=aim, drift rad)
SETUPS = {
    # The mouth as a ring, seen from aft and a little off axis, standing across the blue limb.
    'S1': (V((0.72, 2.60, _BZ - 4.75)), V((-.20, -.50, _BZ + .40)),
           V((0.80, 2.82, _BZ - 5.30)), V((-.20, -.50, _BZ + .40)), 32, 14, 11, V((0, 0, _BZ)), .0010),
    # From ahead and above: look down into the opening petals at the machine inside.
    'S2': (_polar(17.0, -24, 13.5), V((0, 0, 2.2)),
           _polar(17.6, -27, 16.0), V((0, 0, 2.6)), 28, 16, 8, V((0, 0, 3.0)), .0010),
    # Over Columbia's shoulder, near and wide: big cone right, a coin of a target far left.
    'S3': (V((3.35, -6.25, 42.0)), V((0, -2.2, 27)),
           V((2.25, -5.15, 42.4)), V((0, -2.1, 27)), 28, 14, 8, V((0.5, -3.0, 35.5)), .0012),
    # From the roof: low, near and wide, pure profile. Black between tip and lip, the limb under the port.
    'S4': (_polar(2.9, -25, -.03), V((.074, .186, .238)),
           _polar(2.7, -29, -.05), V((.086, .18, .218)), 32, 25, 11, V((0, 0, .1)), .0008),
    # High three-quarter into the sunlit funnel; sinks with the ring until only the seam is left.
    'S5': (_polar(1.40, -45, .85), V((.10, -.10, .06)),
           _polar(1.45, -42, .25), V((.12, -.12, .0)), 40, 58, 11, V((.216, -.287, .086)), .0008),
    # From ahead of the cold service bell, 32 m off: the travel along the stack slides the bell off the Earth's limb.
    'S6': (_polar(32.0, -47.5, 21.2), V((-1.5, 1.9, 13.8)),
           _polar(32.0, -47.5, 23.8), V((-1.5, 1.9, 14.2)), 30, 9, 8, V((0, 0, 11.0)), .0010),
}


def _drift(cam, amp, seed):
    ad = cam.animation_data
    if not ad or not ad.action or amp <= 0:
        return
    for fc in ad.action.fcurves:
        if fc.data_path != 'rotation_euler':
            continue
        m = fc.modifiers.new('NOISE')
        m.strength = amp * 2.0          # noise spans about +-0.5 of strength
        m.scale = 38.0 + 9.0 * fc.array_index
        m.phase = seed * 7.3 + fc.array_index * 13.1
        m.depth = 1


def _setup(sid):
    cam = bpy.data.objects.get('CAM_' + sid)
    if cam is None or sid not in SETUPS or cam.type != 'CAMERA':
        return False
    p1, a1, p2, a2, lens, ang, fstop, focus, drift = SETUPS[sid]
    n = _FRAMES.get(sid, 70)
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    for c in list(cam.constraints):
        cam.constraints.remove(c)
    cam.parent = None
    d = cam.data
    d.lens = lens
    d.sensor_width = 36
    d.sensor_fit = 'HORIZONTAL'
    d.clip_start = .005
    d.clip_end = 1.e9
    d.dof.use_dof = True
    d.dof.focus_object = None
    d.dof.aperture_fstop = fstop
    cam.rotation_mode = 'XYZ'
    prev = None
    for f, p, a in ((1, p1, a1), (n, p2, a2)):
        e = _view(p, a, ang).to_euler('XYZ') if prev is None else _view(p, a, ang).to_euler('XYZ', prev)
        prev = e
        cam.location = p
        cam.rotation_euler = e
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        d.dof.focus_distance = (V(focus if focus is not None else a) - V(p)).length
        d.keyframe_insert('dof.focus_distance', frame=f)
    for owner in (cam, d):
        ad = owner.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for k in fc.keyframe_points:
                    k.interpolation = 'LINEAR'
                fc.extrapolation = 'LINEAR'
    _drift(cam, drift, int(sid[1:]) if sid[1:].isdigit() else 1)
    return True


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if shots is None:
        shots = list(SETUPS)
    if isinstance(shots, str):
        shots = [shots]
    done = []
    for sid in shots:
        try:
            if _setup(sid):
                done.append(sid)
        except Exception as exc:        # never break the build over one camera
            print('cams c3: skipped', sid, repr(exc))
    return done
