"""B – Six bolted film cameras. Head positions in launcher coordinates."""
import bpy
from mathutils import Vector
import base

# Position, sight point, prime (36 mm gate), aperture, plane of focus,
# fraction of vertical convergence taken out with lens rise.
_VIEWS = {
    # Fired grains fall through two successively smaller ellipses.
    "S1": ((6.59,.68,-1.88), (2.74,3.24,.22), 30, 4, (3.57,2.97,.0), 0),
    # Five mouths above the bright gap across the trench.
    "S2": ((8.57,.08,-10.68), (0,.04,-3.29), 14, 4, (0,0,0), 0),
    # One slab between the ball of fire and the light below it.
    "S3": ((177,-62,-19.9), (0,.4,5.56), 135, 4, (0,0,8), 0),
    # Two unequal banks of exhaust measure themselves against one fixed ruler.
    "S4": ((388.8,-224.5,-20.6), (0,-2,54.3), 52.2, 5.6, (0,0,46), 1),
    # A silver edge over the transition from brown to white.
    "S5": ((6.57,-.13,-.9), (1.97,2.75,-1.54), 16, 4, (4.38,1.95,0), 0),
    # The pin slides through the first line of light.
    "S6": ((8.01,-4.12,5.84), (5.81,0,6.21), 54, 4.5, (5.23,-.12,5.81), 0),
}


def apply(shots=None):
    """Set up just the requested shot(s), or all existing B cameras."""
    if shots is None:
        shots = _VIEWS
    elif isinstance(shots, str):
        shots = (shots,)
    for sid in shots:
        if sid not in _VIEWS:
            continue
        cam = bpy.data.objects.get('CAM_' + sid)
        if cam is None or cam.type != 'CAMERA':
            continue
        data = cam.data
        cam.animation_data_clear()
        data.animation_data_clear()
        cam.constraints.clear()
        cam.rotation_mode = 'XYZ'
        cam.delta_rotation_euler = (0,0,0)
        cam.delta_location = (0,0,0)
        origin, sight, mm, stop, plane, rise = _VIEWS[sid]
        axis = Vector(sight) - Vector(origin)
        dz = axis.z * rise
        axis.z -= dz
        data.type = 'PERSP'
        data.sensor_fit = 'HORIZONTAL'
        data.sensor_width = 36
        data.lens = mm
        data.shift_x = 0.
        data.shift_y = dz * mm / (36 * axis.length)
        data.dof.use_dof = True
        data.dof.aperture_blades = 8
        data.dof.focus_object = None
        data.dof.aperture_fstop = stop
        data.dof.focus_distance = (Vector(plane)-Vector(origin)).dot(axis.normalized())
        cam.location = origin
        cam.rotation_euler = axis.to_track_quat('-Z','Y').to_euler()
        first, n, t0, rate = base.CLOCK[sid]
        for f in (1,n):
            cam.keyframe_insert('location',frame=f)
            cam.keyframe_insert('rotation_euler',frame=f)
            data.keyframe_insert('lens',frame=f)
        # Re-bake AFTER the reframe. Angular displacement for a given image
        # displacement depends on this camera's focal length and capture rate.
        site = base.CAMERAS[sid][3]
        base.s.pad_shiver(cam,n,t0,slow=rate/base.FPS,site=site,seed=5060+int(sid[1:])-1)
