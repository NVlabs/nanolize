"""S4 | A trace of air on the 830 mm lens. Real movement in the scene:
the long lens wanders and is brought back (kit tremble, 'chase', keyed as
delta transforms of the camera), and the aircraft has a small slow drift of
its own from another seed, so airframe and Moon never move as one sheet.
Seeded noise, keyed into the file; nothing here runs at render time.
"""
import sys
import bpy
import base
import tremble

CAM_SEED, JET_SEED = 41, 17
CAM_STRENGTH = 1.0
JET_STRENGTH = 1.3          # metres of the aircraft's own drift, x 0.08 / 0.12 / 0.05
# The kit's 'chase' (a long lens that follows from another aircraft), made
# slower and quieter for 830 mm on a steady head: the wander is slower and
# is brought back within a second, the fast part is halved (it softens an
# edge, it does not move it), and there are no single bumps.
tremble.PRESETS['s4_long'] = dict(
    tremble.PRESETS['chase'], slow=(.14, .105), fast=(.012, .010),
    bump=(0, 0), bump_every=0, roll=(.10, .008, 0), slow_hz=.33, recentre=.9)
PRESET = 's4_long'


def _ease(frame):
    """The air settles into the shot over one second."""
    t = min(1., max(0., (frame - 1.) / 26.))
    return t*t*t*(t*(6.*t - 15.) + 10.)


def bake(scene, strength=CAM_STRENGTH, jet_strength=JET_STRENGTH):
    cam = scene.camera
    n = base.FRAMES['S4']
    got = tremble.bake(cam, frames=n, seed=CAM_SEED, preset=PRESET,
                       strength=strength, envelope=_ease)
    print('S4 air:', got['say'])
    print('S4 air: camera metres rms', got['rms_m'])
    jet = base.jet()
    own = tremble.bake(jet, frames=n, seed=JET_SEED, preset=PRESET,
                       strength=jet_strength, rotation=False, location=True,
                       camera=cam, envelope=_ease)
    print('S4 air: aircraft metres rms', own['rms_m'])
    return got, own
