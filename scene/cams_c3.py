"""Mount the onboard camera on the simulated support."""
import importlib.util
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

# ---- the seat of the camera, in the car frame, mount at rest ---------------------------------------------------
# (x, y, z) of the lens, yaw (degrees, + = to the car's left), pitch (degrees, - = down), roll (degrees)
SEATS = {
    "S1": dict(pos=(-0.436, -0.178, 1.128), yaw=16.40, pitch=-10.30, roll=0.00, lens=20.50),
}
MOUNT_REST = (-0.44, -0.19, 1.03)       # world.CAM_POS, the rest place of RIG_mount in the car frame


CAMERA = {
    "S1": dict(kind="action",
               exposure=dict(target=0.11, burn=0.02, guard=1.5, tau_dark=0.45),
               process=dict(contrast=1.0, saturation=1.0, sharpen=0.2, noise=0.004, floor=0.0003)),
}
KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kit")


def _mount_rest():
    try:
        import world as W
        return tuple(float(v) for v in W.CAM_POS)
    except Exception:
        return MOUNT_REST


def _local(seat):

    rot = (Matrix.Rotation(-math.pi / 2 + math.radians(seat["yaw"]), 4, 'Z')
           @ Matrix.Rotation(math.pi / 2 + math.radians(seat["pitch"]), 4, 'X')
           @ Matrix.Rotation(math.radians(seat.get("roll", 0.0)), 4, 'Z'))
    return Matrix.Translation(Vector(seat["pos"]) - Vector(_mount_rest())) @ rot


def _still(ob):
    """Nothing of its own may move a camera that rides the data: drop keys, drivers and constraints it may carry."""
    if ob.animation_data is not None:
        ob.animation_data_clear()
    for c in list(ob.constraints):
        ob.constraints.remove(c)
    if ob.data is not None and getattr(ob.data, "animation_data", None) is not None:
        ob.data.animation_data_clear()


def _shot_build():
    """Is this the build of a shot with its files (build.py --shot SID without --no-shot)? Only that build makes
    the contract's small camera (camlike.from_contract); a view of the set gets the kind's lens and no layer."""
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    return '--shot' in a and '--no-shot' not in a


def _small_camera(cam, sid, seat):
    """Make CAM a camera of the film's kind with the film's own exposure and processing (kit/camlike.py apply).
    Returns the record, or None where this build makes no such camera or the call failed: then the build makes the
    contract's kind with the kind's general values, as it did before this file knew of them."""
    own = CAMERA.get(sid)
    if not own or not _shot_build():
        return None
    try:
        spec = importlib.util.spec_from_file_location('kit_camlike', os.path.join(KIT, 'camlike.py'))   # by its path, as build.py takes it
        camlike = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(camlike)
        rec = camlike.apply(bpy.context.scene, cam, kind=own["kind"], lens_mm=float(seat["lens"]),
                            exposure=dict(own["exposure"]), process=dict(own["process"]))
        print("CAMS c3: %s is the film's %s camera: exposure %s, process %s (the rest is the kind's)"
              % (cam.name, own["kind"], own["exposure"], own["process"]))
        return rec
    except Exception as e:                                  # the shot goes on as the contract's plain kind
        print("CAMS c3: the film's own camera values could NOT be set (%r); the build makes the contract's kind" % (e,))
        try:
            if "c2v_camlike" in bpy.context.scene:
                del bpy.context.scene["c2v_camlike"]
        except Exception:
            pass
        return None


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    ids = list(SEATS) if shots is None else [str(s).upper() for s in ([shots] if isinstance(shots, str) else shots)]
    done = []
    for sid in ids:
        seat = SEATS.get(sid)
        cam = bpy.data.objects.get("CAM_" + sid)
        if seat is None or cam is None or cam.type != 'CAMERA':
            continue                                    # an unknown shot: skipped
        mount = bpy.data.objects.get("RIG_mount")
        if cam.parent is None or mount is None or cam.parent != mount:

            print("CAMS c3: %s does not hang on RIG_mount; keeping its initial transform" % cam.name)
            continue
        _still(cam)
        m = _local(seat)
        cam.matrix_parent_inverse = Matrix.Identity(4)
        cam.rotation_mode = 'XYZ'
        cam.location = m.translation
        cam.rotation_euler = m.to_euler('XYZ')
        cam.scale = (1.0, 1.0, 1.0)
        cam.delta_location = (0.0, 0.0, 0.0)
        cam.delta_rotation_euler = (0.0, 0.0, 0.0)
        cd = cam.data
        cd.sensor_fit = 'HORIZONTAL'
        cd.sensor_width = 36.0
        cd.lens = float(seat["lens"])                  # the contract's 20.5 mm; the build makes it the action camera's bent lens
        cd.shift_x = cd.shift_y = 0.0
        cd.clip_start, cd.clip_end = 0.02, 4000.0
        done.append(sid)
        print("CAMS c3: %s sits at (%.3f, %.3f, %.3f) in the car frame, yaw %.1f, pitch %.1f, roll %.1f deg, %.0f mm; "
              "it rides RIG_mount, no keys" % ((cam.name,) + tuple(seat["pos"]) + (seat["yaw"], seat["pitch"], seat.get("roll", 0.0), seat["lens"])))
        _small_camera(cam, sid, seat)
    return done
