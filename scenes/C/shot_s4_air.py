"""Afterimage | C, bars 19 and 20.  The last of the rough air.

The camera rides on an arm off the nose and the aircraft is still in the
top of the ice for the first two bars. Three movements, each keyed into
the file by the kit's tremble function from its own seed (no handlers,
no drivers, nothing that repeats):

  CAM_S4            the arm: a slow wander of the whole picture, a small
                    fast part in gusts, a little roll, two millimetres
                    of travel (near shifts more than far).
  BASE_001.F-WTSS   the airframe in the air: it turns a few thousandths
                    of a degree about its nose, so the panes shift in
                    the frame while the sea and the far ice do not, and
                    the sky in the glass swings by twice the angle.
  S4_Gust           one bump on the bar line at frame 57, as the last
                    curl lets go of the far pane. It dies in two swings.

All three ride one envelope: full while the ice is on the glass, easing
out as the panes turn, and exactly zero from frame 84. The last
second and more is the delivered picture: the blue stays on its mark.
"""
import sys

import bpy

import tremble  # noqa: E402

FRAMES = 111
BUMP_FRAME = 57           # the first beat of bar 20
EASE = (58., 84.)         # the air lets go between these frames

# Sizes: pitch and yaw in % of the frame width as a far point shifts,
# roll in degrees, travel in metres along the picture's right, up, view.
ARM = dict(slow=(.085, .062), fast=(.019, .015), bump=(0, 0),
           roll=(.060, .028, 0), loc_slow=(.0018, .0024, .0008),
           loc_fast=(.00024, .00032, 0), slow_hz=.50, fast_hz=(2.0, 6.0),
           gust_every=1.35, calm=.18, bump_every=0, recentre=0)
AIR = dict(slow=(.056, .046), fast=(.0115, .0090), bump=(0, 0),
           roll=(.018, .0050, 0), loc_slow=(0, 0, 0), loc_fast=(0, 0, 0),
           slow_hz=.60, fast_hz=(2.0, 5.5), gust_every=1.2, calm=.2,
           bump_every=0, recentre=0)
# Seed 12911 of this preset has its only bump at frame 57.0: found by
# running the kit's series over seeds, not by writing the bump.
GUST = dict(slow=(0, 0), fast=(0, 0), bump=(.40, 0), roll=(0, 0, 0),
            loc_slow=(0, 0, 0), loc_fast=(0, 0, 0), slow_hz=.45,
            fast_hz=(2.0, 6.0), gust_every=1.6, calm=.25, bump_every=10.,
            recentre=0)
SEEDS = dict(arm=7, air=5, gust=12911)


def envelope(frame):
    a, b = EASE
    if frame <= a:
        return 1.
    if frame >= b:
        return 0.
    u = (frame - a)/(b - a)
    return 1. - u*u*u*(u*(6.*u - 15.) + 10.)


def apply(sc, strength=1., seeds=None, log=print, parts=('arm', 'air', 'gust')):
    seeds = dict(SEEDS, **(seeds or {}))
    cam = sc.camera
    jet = bpy.data.objects.get('BASE_001.F-WTSS')
    tremble.PRESETS.update({'s4 arm': ARM, 's4 air': AIR, 's4 gust': GUST})
    was = sc.frame_current
    sc.frame_set(BUMP_FRAME)
    bpy.context.view_layer.update()
    got = {}
    if jet is not None:
        gust = bpy.data.objects.get('S4_Gust')
        if gust is None:
            gust = bpy.data.objects.new('S4_Gust', None)
            sc.collection.objects.link(gust)
        gust.rotation_mode = 'XYZ'
        if jet.parent is None:
            jet.parent = gust
        bpy.context.view_layer.update()
        got['air'] = tremble.bake(jet, FRAMES, seed=seeds['air'],
                                  preset='s4 air',
                                  strength=strength*('air' in parts),
                                  camera=cam, envelope=envelope)
        got['gust'] = tremble.bake(gust, FRAMES, seed=seeds['gust'],
                                   preset='s4 gust',
                                   strength=strength*('gust' in parts),
                                   camera=cam, location=False,
                                   envelope=envelope)
    got['arm'] = tremble.bake(cam, FRAMES, seed=seeds['arm'],
                              preset='s4 arm',
                              strength=strength*('arm' in parts),
                              envelope=envelope)
    for key in ('arm', 'air', 'gust'):
        if key in got:
            log('S4 AIR', key, got[key]['say'])
    sc.frame_set(was)
    return got
