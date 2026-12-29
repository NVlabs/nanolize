"""S2 · the air at seventeen kilometres, as a fixed mount on the port wing sees it.

Three movements, all real movement of things in the scene, all keyed into the
file from seeded noise by the kit's tremble function (nothing repeats, no sines):

1. 001 breathes. The whole aircraft, with the camera bolted to it, turns very
   slowly in pitch, less in yaw and by a hair in roll. The wing stays put in the
   frame; the horizon and the land sink and rise behind it.
2. Once, around frame 60, a gust passes: a small fast part on the aircraft
   (far world only), and a smaller one in the bracket of the camera (wing and
   world together). Calm before and after.
3. The port tip answers the same gust: it lifts by a few centimetres, a little
   late, and settles. Added to the wing's own keyed bending, not instead of it.
"""
import math
import sys

import bpy

import tremble

import base

FRAMES = 140
LEAD = 0                 # frames by which the breathing starts before the shot
BREATH = 196             # its seed: the horizon sinks until about frame 42 and has risen again by frame 84
GUST = (60., 23.)        # centre and half width in frames: about two seconds, over before frame 84
LIFT = 1.1               # the tip's answer at its largest, in units of E_Flex (100 mm at full span)

# Variants of the kit's presets under names of their own; the kit's stay as they are.
tremble.PRESETS['s2_breath'] = dict(tremble.PRESETS['mount'], slow=(.25, .16), fast=(0, 0), bump=(0, 0),
                                    roll=(.085, 0, 0), slow_hz=.20)
tremble.PRESETS['s2_gust'] = dict(tremble.PRESETS['mount'], slow=(0, 0), fast=(.044, .033), bump=(.06, .04),
                                  roll=(0, .012, .02), gust_every=1.2, bump_every=2.0)
tremble.PRESETS['s2_bracket'] = dict(tremble.PRESETS['shiver'], slow=(.032, .020), slow_hz=.40)


def _pulse(t, centre, half):
    x = abs(t-centre)/half
    return .5*(1.+math.cos(math.pi*x)) if x < 1. else 0.


def _gust(floor):
    return lambda t: floor + (1.-floor)*_pulse(t, *GUST)


def _tip(gust):
    """The outer wing as a damped spring under the load of the gust."""
    keys = bpy.data.objects['E_Flex'].data.shape_keys
    port = keys.key_blocks['Port']
    path = 'key_blocks["Port"].value'
    curve = next(c for c in keys.animation_data.action.fcurves if c.data_path == path)
    times = gust['samples']['frame']
    pitch = gust['samples']['pitch']
    size = max(abs(v) for v in pitch) or 1.
    dt = 1./(24.*tremble.SUB)
    w, damp = math.tau*2.3, .30
    x = v = 0.
    out = []
    for t, p in zip(times, pitch):
        load = _pulse(t, GUST[0]+1., 19.) + .30*p/size
        v += (w*w*(load-x) - 2.*damp*w*v)*dt
        x += v*dt
        out.append(x)
    gain = LIFT/(max(abs(o) for o in out) or 1.)
    rest = [curve.evaluate(t) for t in times]
    port.slider_max = max(port.slider_max, 3.)
    for t, r, o in zip(times, rest, out):
        port.value = r + gain*o
        port.keyframe_insert('value', frame=t)
    for point in curve.keyframe_points:
        point.interpolation = 'LINEAR'
    return gain*max(out), gain*min(out)


def apply(scene, cam):
    jet = base.jet()
    bpy.context.view_layer.update()
    rest = jet.matrix_world.copy()
    air = bpy.data.objects.new('S2_Air', None)
    scene.collection.objects.link(air)
    jet.parent = air
    # The camera's keys stay as written, in the frame of the level aircraft.
    cam.parent = jet
    cam.matrix_parent_inverse = rest.inverted()
    bpy.context.view_layer.update()
    a = tremble.bake(air, FRAMES+LEAD, BREATH, 's2_breath', camera=cam, first_frame=1-LEAD, samples=True)
    b = tremble.bake(jet, FRAMES, 5, 's2_gust', camera=cam, envelope=_gust(.08), samples=True)
    c = tremble.bake(cam, FRAMES, 11, 's2_bracket', envelope=_gust(.20))
    tip = _tip(b)
    for name, got in (('breath', a), ('gust', b), ('bracket', c)):
        print('S2 AIR', name, got['say'])
    px = lambda v: tremble.pixels(v, cam, 3840)
    s = a['samples']
    at = lambda k, f: px(s[k][(f-1+LEAD)*tremble.SUB]) if k != 'roll' else math.degrees(s[k][(f-1+LEAD)*tremble.SUB])
    for k in ('pitch', 'yaw', 'roll'):
        print('S2 AIR breath', k, ' '.join('%d:%.2f' % (f, at(k, f)) for f in (1, 14, 28, 42, 56, 70, 84, 98, 112, 126, 140)))
    print('S2 AIR tip units up %.2f down %.2f' % tip)
