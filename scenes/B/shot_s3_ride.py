"""S3 · the runway felt through the leg.

The camera is carried on the airframe beside the starboard leg. Four
movements, all seeded noise from the kit's tremble (no sines), all keyed
into the file on delta transforms at quarter frames:

  air    the airframe's slow heave and wander with a little gusty shiver,
         on an empty at the leg that carries the camera: the leg holds
         its place and the far airfield drifts. Fades to a soft float as
         the weight comes off.
  knock  the camera's own jolt at each pavement joint. The joints lie at
         fixed, uneven stations along the strip, so they arrive closer
         together as the speed grows. Scaled by the load on the tyres.
  bogie  the truck beam and its wheels rocking against the leg at the
         same joints, on another seed.
  hose   the flexible lines trailing a little behind the knocks.
"""
import math
import random
import sys

import bpy
import base

import tremble  # noqa: E402

FRAMES = 70
PIVOT = (3.85, 0., 1.55)     # on the starboard leg, track coordinates
SEED = dict(air=3761, knock=1973, bogie=630, hose=2108, joints=4066)
GAIN = dict(air=1.6, knock=1.25, bogie=1.3, hose=1.5)

# Shares of the frame width (rms) for pitch and yaw, degrees for roll,
# metres along the camera's right and up for location. See tremble.PRESETS.
tremble.PRESETS['s3_air'] = dict(
    slow=(.110, .070), fast=(.012, .008), bump=(0, 0), roll=(.050, .008, 0),
    loc_slow=(.0014, .0030, 0), loc_fast=(0, 0, 0),
    slow_hz=.70, fast_hz=(2.0, 5.5), gust_every=1.2, calm=.25, bump_every=0, recentre=0)
tremble.PRESETS['s3_knock'] = dict(
    slow=(0, 0), fast=(.046, .022), bump=(0, 0), roll=(0, .016, 0),
    loc_slow=(0, 0, 0), loc_fast=(.0004, .0012, 0),
    slow_hz=.5, fast_hz=(2.5, 7.0), gust_every=1.1, calm=1., bump_every=0, recentre=0)
tremble.PRESETS['s3_bogie'] = dict(
    slow=(0, 0), fast=(0, 0), bump=(0, 0), roll=(0, .085, 0),
    loc_slow=(0, 0, 0), loc_fast=(.0003, .0009, 0),
    slow_hz=.5, fast_hz=(3.0, 8.0), gust_every=.9, calm=1., bump_every=0, recentre=0)
tremble.PRESETS['s3_hose'] = dict(
    slow=(0, 0), fast=(0, 0), bump=(0, 0), roll=(0, 0, 0),
    loc_slow=(0, 0, 0), loc_fast=(.0007, .0010, 0),
    slow_hz=.5, fast_hz=(2.0, 5.0), gust_every=.9, calm=1., bump_every=0, recentre=0)


def load(f):
    """Share of the weight still on the tyres: 1 on the run, 0 from f57."""
    b = base.beat_frame('S3', f)
    return max(0., min(1., 1. - base.extension(b) / base.STROKE))


def _joint_frames():
    """Local frames at which the truck crosses a joint, with its height."""
    rnd = random.Random(SEED['joints'])
    first, last = (base.station(base.beat_frame('S3', f)) for f in (-3., 60.))
    s, out = first + rnd.uniform(4., 30.), []
    while s < last:
        a, c = -3., 60.
        for _ in range(30):
            m = .5 * (a + c)
            if base.station(base.beat_frame('S3', m)) < s:
                a = m
            else:
                c = m
        out.append((c, rnd.uniform(.55, 1.)))
        s += 31. * rnd.uniform(.80, 1.20)
    return out


JOINTS = _joint_frames()


def knock(f, decay=2.0, late=0.):
    """0 to 1: a quick rise as a joint passes, then it dies within a few frames."""
    best = 0.
    for at, high in JOINTS:
        dt = f - at - late
        if dt < -.5:
            continue
        shape = (dt + .5) / .5 if dt < 0. else math.exp(-dt / decay)
        best = max(best, high * shape)
    return best


def _air(f):
    return .40 + .60 * load(f)


def _knock(f):
    return load(f) * (.20 + .80 * knock(f))


def _bogie(f):
    return load(f) * (.30 + .70 * knock(f, 2.6))


def _hose(f):
    return (.15 + .85 * load(f)) * (.30 + .70 * knock(f, 4.5, .6))


def apply(scene):
    cam = scene.camera
    # The airframe at the leg. The camera keeps its world keys.
    mount = bpy.data.objects.new('S3_Mount', None)
    scene.collection.objects.link(mount)
    mount.empty_display_size = .1
    mount.location = base.world(*PIVOT)
    bpy.context.view_layer.update()
    cam.parent = mount
    cam.matrix_parent_inverse = mount.matrix_world.inverted()
    bpy.context.view_layer.update()

    said = []
    got = tremble.bake(mount, FRAMES, SEED['air'], 's3_air', strength=GAIN['air'],
                       camera=cam, envelope=_air)
    said.append(got['say'])
    got = tremble.bake(cam, FRAMES, SEED['knock'], 's3_knock', strength=GAIN['knock'],
                       envelope=_knock)
    said.append(got['say'])
    truck = base.jet('Truck.S')
    got = tremble.bake(truck, FRAMES, SEED['bogie'], 's3_bogie', strength=GAIN['bogie'],
                       camera=cam, envelope=_bogie)
    said.append(got['say'])
    # The port truck crosses the same joints, on its own course.
    tremble.bake(base.jet('Truck.P'), FRAMES, SEED['bogie'] + 11, 's3_bogie', strength=GAIN['bogie'],
                 camera=cam, envelope=_bogie)
    leg = base.jet('Gear.S')
    hoses = [o for o in leg.children_recursive
             if 'hose' in o.name.lower() and o.type in {'MESH', 'CURVE'}
             and not any(p == truck for p in _parents(o))]
    for i, hose in enumerate(hoses):
        try:
            tremble.bake(hose, FRAMES, SEED['hose'] + 7 * i, 's3_hose', strength=GAIN['hose'],
                         rotation=False, camera=cam, envelope=_hose)
        except ValueError as err:
            print('S3 ride: hose left alone:', hose.name, err)
    print('S3 ride: joints at f', ' '.join('%.1f(%.2f)' % j for j in JOINTS))
    print('S3 ride: hoses', [h.name for h in hoses])
    for line in said:
        print('S3 ride:', line)


def _parents(ob):
    while ob.parent:
        ob = ob.parent
        yield ob
