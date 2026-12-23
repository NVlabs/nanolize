"""C / c2. Fixed engineering mounts and one rising tracking head."""
from math import hypot
import bpy
from mathutils import Vector
import base as b


# Mount, target, lens (36 mm gate), focal plane along the optical axis, stop.
_FIXED = {
    # Northwest jacket coming through the hole, mast hoods close on the right.
    'S1': ((-12.36, 14.86, 4.85), (-0.52, 0.12, 5.78), 34.5, 13., 4.),
    # The ladder of widening gaps below the escaping point.
    'S2': ((545., -76., -20.4), (0., 14., 91.9), 119.5, 564., 5.6),
    # A blade just clear of the port cheek, islands of the Cape beyond.
    'S3': ((-1.548, 14.049, 41.315), (-2.83, 5.28, 40.5), 28., 9.6, 6.3),
    # The whole ship between the two clouds. Cut the base with dark water.
    'S4': ((905., -421., -19.05), (0., -12., 82.5), 73., 1000., 8.),
}

# Keep the metric mount's faint ground vibration. The distant water view
# holds still, and no pad vibration reaches the moving tracking head.
_VIBRATION = {'S1': ('deck', 506), 'S2': ('metric', 507), 'S3': ('tower', 508)}

# Shot frames, metres measured parallel to the ridge-to-stack baseline, Z.
# The head watches the crossing, then gathers speed as steel falls away.
_HEAD = (
    (1, 12.7, 120.0), (13, 13.46, 121.33), (25, 12.92, 123.58),
    (36, 12.16, 125.1), (46, 12.24, 128.), (56, 11.8, 132.64),
    (66, 9.04, 140.9), (78, 4.89, 156.12), (92, 2.16, 175.72),
    (99, 1.94, 185.4), (105, 2.23, 193.75),
)


def _tracker():
    # Place the 135 mm head on the east service perimeter. On f36 its
    # horizontal sightline is perpendicular to the comparison baseline.
    x, y, _ = b.RIDGE
    length = hypot(x, y)
    right = Vector((x / length, y / length, 0.))
    mount = 431. * Vector((right.y, -right.x, 0.)) + 12.16 * right
    mount.z = -20.4
    return (mount, [(f, u * right + Vector((0., 0., z))) for f, u, z in _HEAD],
            135., 457., 5.6)


def _camera(cam, sid):
    if sid == 'S5':
        mount, aims, lens, focus, stop = _tracker()
    else:
        mount, target, lens, focus, stop = _FIXED[sid]
        aims = [(1, target), (b.FRAMES[sid], target)]

    cam.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode = 'XYZ'
    cam.delta_location = (0., 0., 0.)
    cam.delta_rotation_euler = (0., 0., 0.)
    d = cam.data
    d.animation_data_clear()
    d.type = 'PERSP'
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width = 36.
    d.shift_x = d.shift_y = 0.
    d.lens = lens
    d.dof.use_dof = True
    d.dof.focus_object = None
    d.dof.focus_distance = focus
    d.dof.aperture_fstop = stop
    d.dof.aperture_blades = 8

    for f, target in aims:
        cam.location = mount
        cam.rotation_euler = (Vector(target) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
    if sid in _VIBRATION:
        site, seed = _VIBRATION[sid]
        b.s.pad_shiver(cam, b.FRAMES[sid], b.time_at(1, sid),
                       slow=b.CLOCK[sid][3]/b.FPS, site=site, seed=seed)
    if sid == 'S5':
        # Tighten gently, then hold the glass through the measuring beat.
        for f, mm in ((1, 119.), (33, lens), (105, lens)):
            d.lens = mm
            d.keyframe_insert('lens', frame=f)
        for fc in cam.animation_data.action.fcurves:
            if fc.data_path == 'rotation_euler' and fc.array_index == 0:
                fc.keyframe_points[-1].handle_left_type = 'VECTOR'
                fc.extrapolation = 'LINEAR'
                fc.update()


def apply(shots=None):
    """Set up my camera for each shot id in shots (all the shots when shots is None)."""
    if isinstance(shots, str):
        shots = (shots,)
    selected = b.FRAMES if shots is None else shots
    for sid in selected:
        if sid in _FIXED or sid == 'S5':
            cam = bpy.data.objects.get('CAM_' + sid)
            if cam is not None:
                _camera(cam, sid)
