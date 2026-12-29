"""S4 · the air between two aircraft.

The camera ship and 001 each ride their own seeded course (kit tremble):
the camera drifts slowly, is brought back by its operator, and shivers once
or twice; 001 changes attitude by a hair about its own centre of gravity.
Everything is keyed on delta transforms in the file. The delivered camera
path, the lens, the focus and the shutter are not touched.
"""
import sys
import bpy
import tremble
from mathutils import Euler, Vector

FRAMES = 209
CAMERA_SEED, CAMERA_STRENGTH = 77, 1.2
CRAFT_SEED, CRAFT_STRENGTH = 977, 1.
# Smooth air at 16 km, flown in close formation at 55 m. Both are the kit's
# series (seeded noise, gusts, an operator who re-centres); only the sizes
# are set for this distance: slower wandering, rarer and smaller shivers.
tremble.PRESETS['s4_ship'] = dict(
    slow=(.085, .065), fast=(.012, .010), bump=(.035, .025), roll=(.07, .008, .02),
    loc_slow=(.035, .05, .02), loc_fast=(0, 0, 0), slow_hz=.32, fast_hz=(2.0, 6.0),
    gust_every=2.6, calm=.12, bump_every=6.0, recentre=1.0)
tremble.PRESETS['s4_001'] = dict(
    slow=(.07, .04), fast=(.004, .003), bump=(0, 0), roll=(.06, .004, 0),
    loc_slow=(0, 0, 0), loc_fast=(0, 0, 0), slow_hz=.25, fast_hz=(2.0, 6.0),
    gust_every=3.0, calm=.2, bump_every=0, recentre=0)
# Aircraft station of the cruise centre of gravity (aft transfer done).
CG = (36.9, 0., -.4)


def _about(obj, pivot):
    """Turn the keyed delta rotation about `pivot` (object space) instead of
    the datum at the nose: one delta location key under every rotation key."""
    curves = [fc for fc in obj.animation_data.action.fcurves
              if fc.data_path == 'delta_rotation_euler']
    if len(curves) != 3:
        return
    curves.sort(key=lambda fc: fc.array_index)
    arm = obj.rotation_euler.to_matrix() @ Vector(pivot)
    for k in curves[0].keyframe_points:
        t = k.co.x
        turn = Euler([fc.evaluate(t) for fc in curves], obj.rotation_mode).to_matrix()
        obj.delta_location = arm - turn @ arm
        obj.keyframe_insert('delta_location', frame=t)
    for fc in obj.animation_data.action.fcurves:
        if fc.data_path == 'delta_location':
            for k in fc.keyframe_points:
                k.interpolation = 'LINEAR'
    obj.delta_location = (0., 0., 0.)


def apply(scene, camera_strength=CAMERA_STRENGTH, craft_strength=CRAFT_STRENGTH,
          camera_seed=CAMERA_SEED, craft_seed=CRAFT_SEED):
    cam = scene.camera
    got = tremble.bake(cam, FRAMES, seed=camera_seed, preset='s4_ship',
                       strength=camera_strength)
    print('S4 air, camera ship:', got['say'])
    craft = bpy.data.objects.get('E_001.F-WTSS')
    if craft is None:
        return got, None
    # Attitude only. The picture's axes are the camera's, so pitch, yaw and
    # roll of the delta each show in the frame by a different amount.
    own = tremble.bake(craft, FRAMES, seed=craft_seed, preset='s4_001',
                       strength=craft_strength, camera=cam, location=False)
    _about(craft, CG)
    print('S4 air, 001:', own['say'])
    return got, own
