# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The clock of panels: a read-out shows its channel at every frame of a long take whenever it was built, across a cut
and inside an open shutter; where it has no data it is off and says so. No render, no model, no network.

Every check here holds a fault of the first hand-over (review of 2615b31): B1 a read-out built before the shot was
set up froze at frame 250 of a 960-frame take; B2 frames the data does not cover were filled with a held value;
M1 a needle, a filament, a switch and a liquid crystal started afresh at every cut; M2 the two glyphs of an
exposure were guessed from five moments; M3 a lamp's mean over the shutter missed fast blinking. And of the second
review: a stepped channel read between its steps showed a digit it never held; the shutter's position was not read
and a change in the first frame's open time was lost."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import root, tree, blend

script = root / 'time_checks.py'
script.write_text(r"""
import sys, json, math, bpy
import numpy as np
sys.path.insert(0, sys.argv[-2])
from fitout import panels as p
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
failed = []


def test(f):
    global s
    bpy.ops.wm.read_factory_settings(use_empty=True)    # every check in a file of its own
    s = bpy.context.scene
    s.frame_start, s.frame_end = 1, 250                 # what a region finds: Blender's own range, no motion blur
    s.render.fps, s.render.fps_base, s.render.use_motion_blur = 24, 1.0, False
    try:
        f()
    except Exception as e:
        failed.append('%s: %s: %s' % (f.__name__, type(e).__name__, str(e)[:400]))


def refused(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('accepted')


def pnv(ob, f):
    s.frame_set(int(f))
    return list(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())['pnv'])


# 480 steps a second from 5 frames before the start: the value at frame f of a shot with B frames before it is B + f - 1
COUNT = (np.arange(20000) / 20.0 - 5, 480, -5 / 24)
STEP = np.zeros(1440)
STEP[240:] = 1.0                                        # 0, then 1 from half a second on; three seconds of it


@test
def take_of_960_frames():
    # B1. Built while the scene still says 1 to 250 (a region), read on every frame of the take and its handles.
    d = p.display('matrix', COUNT, fmt='{:d}', refresh_hz=0, cells=5, seen_m=3)
    g = p.display('gauge', COUNT, lo=0, hi=1000, response_hz=None, seen_m=3)
    lamp = p.lamp()
    p.drive(lamp, COUNT, above=499.5)
    s.frame_start, s.frame_end = 1, 960                 # the shot is set up after the region
    got = [int(p.read_back(d, f)) for f in range(-2, 963)]
    wrong = [(f, v) for f, v in zip(range(-2, 963), got) if v != f - 1]
    assert not wrong, 'digits: %d frames wrong, first %s' % (len(wrong), wrong[:3])
    wrong = [f for f in (1, 250, 251, 500, 960, 962) if abs(p.read_back(g, f) - (f - 1)) > 0.01]
    assert not wrong, 'needle wrong at %s: %s' % (wrong, [round(p.read_back(g, f), 2) for f in wrong])
    wrong = [f for f in (250, 500, 501, 960) if (p.read_back(lamp, f) > 0.5) != (f - 1 > 499.5)]
    assert not wrong, 'lamp wrong at %s' % wrong


@test
def thirty_frames_a_second():
    s.render.fps = 30
    d = p.display('matrix', COUNT, fmt='{:.1f}', refresh_hz=0, cells=6, seen_m=3)
    s.frame_start, s.frame_end = 1, 960
    wrong = [f for f in range(1, 961) if abs(float(p.read_back(d, f)) - (f - 1) * 0.8) > 0.051]
    assert not wrong, (len(wrong), wrong[:3])


@test
def earlier_frames_and_another_first_frame():
    # A shot with B frames of earlier shots before it shows frame f at (B + f - 1) / fps; so does a range that
    # does not begin at 1, counted from its own first frame.
    d = p.display('matrix', COUNT, fmt='{:d}', refresh_hz=0, cells=5, frames=(1, 600), frames_before=300, seen_m=3)
    assert [int(p.read_back(d, f)) for f in (1, 2, 300, 600)] == [300, 301, 599, 899]
    d = p.display('matrix', COUNT, fmt='{:d}', refresh_hz=0, cells=5, frames=(101, 400), first_frame=101, frames_before=48, seen_m=3)
    assert [int(p.read_back(d, f)) for f in (101, 102, 400)] == [48, 49, 347]
    g = p.display('gauge', COUNT, lo=0, hi=1000, response_hz=None, frames=(101, 400), first_frame=101, frames_before=48, seen_m=3)
    assert abs(p.read_back(g, 250) - 197) < 0.01


@test
def a_shot_as_the_data_package_gives_it():
    # channels.shot(out, sid) of kit/channels.py: frames, before, fps, handle
    d = p.display('matrix', COUNT, fmt='{:d}', refresh_hz=0, cells=5, seen_m=3, shot=dict(id='S2', frames=600, before=300, fps=24, handle=2, led=True))
    assert [int(p.read_back(d, f)) for f in (-1, 1, 600, 602)] == [298, 300, 899, 901]
    bake = p.note_of(d)['bake']
    assert bake['need'] == [-1, 602] and bake['before'] == 300 and bake['fps'] == 24, bake
    # a shot the data does not reach is refused by name of the frames
    refused(lambda: p.display('matrix', COUNT, fmt='{:d}', cells=5, seen_m=3, shot=dict(frames=900, before=300, fps=24, handle=2)))


@test
def no_frame_without_data():
    # B2. Three steps cover frames 1 to 3. Nothing is shown and nothing is read back outside them.
    d = p.display('seg7', ([4, 7, 9], 24), fmt='{:d}', refresh_hz=0, seen_m=3)
    assert [p.read_back(d, f).strip() for f in (1, 2, 3)] == ['4', '7', '9']
    for f in (0, 4, 100):
        refused(lambda: p.read_back(d, f))
    cell = p._cells(d)[-1]
    assert [pnv(cell, f)[3] for f in (0, 1, 3, 4, 100)] == [0, 1, 1, 0, 0], 'the cells are lit where nothing was baked'
    refused(lambda: p.display('seg7', ([4, 7, 9], 24), fmt='{:d}', frames=(1, 4), seen_m=3))
    refused(lambda: p.display('seg7', ([4, 7, 9], 24, 5.0), fmt='{:d}', frames=(1, 3), seen_m=3))
    g = p.display('gauge', ([4, 7, 9], 24), lo=0, hi=10, response_hz=None, seen_m=3)
    refused(lambda: p.read_back(g, 5))
    lamp = p.lamp()
    p.drive(lamp, ([1, 1, 1], 24))
    assert p.read_back(lamp, 2) == 1
    refused(lambda: p.read_back(lamp, 5))
    assert pnv(p._child(lamp, 'glow'), 5)[3] == 0, 'the lamp is lit where nothing was baked'


@test
def the_first_reading_is_taken_when_the_data_begins():
    # A read-out with its own refresh has no reading from before the data: it takes one at the first step.
    d = p.display('seg7', (np.arange(48.0) + 3, 24, 1 / 24), fmt='{:d}', refresh_hz=5, seen_m=3)
    assert [p.read_back(d, f).strip() for f in (2, 5, 6, 7)] == ['3', '3', '6', '6'], [p.read_back(d, f) for f in (2, 5, 6, 7)]
    line = p.display('seg7', (np.arange(48.0) + 3, 24, 1 / 24), fmt='{:d}', refresh_hz=5, between='line', seen_m=3)
    assert p.read_back(line, 6).strip() == '7', 'between two steps on a straight line: 6.8'
    refused(lambda: p.read_back(d, 1))


@test
def a_cut_keeps_the_response():
    # M1. Frame 13 of one bake and frame 1 of a shot with 12 frames before it are the same moment.
    src = (STEP, 480)

    def gauge(**kw):
        d = p.display('gauge', src, lo=0, hi=1, seen_m=3, **kw)
        return lambda f: p.read_back(d, f)

    def filament(**kw):
        o = p.lamp()
        p.drive(o, src, response_s=(0.03, 0.09), **kw)
        return lambda f: p.read_back(o, f)

    def switch(**kw):
        o = p.toggle()
        p.drive(o, src, above=0.5, **kw)
        part, path, index, _ = p._targets(p.note_of(o), 'up')[0]
        return lambda f: p._value(p._child(o, part), path, index, f)

    def crystal(**kw):
        d = p.display('seg7', src, fmt='{:d}', digits=2, tech='lcd', refresh_hz=0, seen_m=3, **kw)
        return lambda f: pnv(p._cells(d)[-1], f)[2]

    for make in (gauge, filament, switch, crystal):
        whole, cut = make(frames=(1, 40)), make(frames=(1, 28), frames_before=12)
        worst = max(abs(whole(f + 12) - cut(f)) for f in range(1, 29))
        assert worst < 1e-4, '%s: frame 13 and frame 1 after the cut differ by %.4f (%.4f, %.4f)' % (make.__name__, worst, whole(13), cut(1))


def by_hand(src, fps, frames_before, f, shutter, refresh_hz, fmt, cells, n=1200):
    # What the picture of frame f holds, cell by cell, counted over n moments of the open shutter.
    v, rate = np.asarray(src[0], float), src[1]
    tf = (frames_before + f - 1) / fps
    t = tf + ((np.arange(n) + 0.5) / n - 0.5) * shutter / fps
    said = []
    for x in list(t) + [tf]:
        tick = math.floor(x * refresh_hz + 1e-9) / refresh_hz
        said.append(fmt.format(float(np.interp(tick, np.arange(len(v)) / rate, v))).rjust(cells)[-cells:])
    out = []
    for c in range(cells):
        now = said[-1][c]
        share = {}
        for sd in said[:-1]:
            share[sd[c]] = share.get(sd[c], 0) + 1.0 / n
        others = sorted(((w, ch) for ch, w in share.items() if ch != now), reverse=True)
        was, w = (others[0][1], others[0][0]) if others else (now, 0.0)
        if len(others) > 1 and others[0][0] - others[1][0] < 4.0 / n:
            was = None                                  # two others stood equally long: either may be the second glyph
        out.append((now, was, share.get(now, 0) / max(1e-9, share.get(now, 0) + w)))
    return out


@test
def an_exposure_holds_what_was_shown():
    # M2. With a new reading on every frame no frame holds two.
    fast = (np.arange(20000) * 0.5, 480)                 # 240 a second: 10 a frame
    d = p.display('seg7', fast, fmt='{:d}', digits=2, refresh_hz=0, shutter=0.5, frames=(1, 9), seen_m=3)
    for f in range(1, 10):
        for c in p._cells(d):
            now, was, mix, on = pnv(c, f)
            assert mix == 1 and was == now, 'frame %d: a second glyph %s with share %.2f' % (f, was, 1 - mix)
    # With its own refresh every glyph gets the share of the exposure it stood for: 60 times a second against
    # an exposure of 1/48 s there are one or two changes inside it.
    d = p.display('matrix', fast, fmt='{:.0f}', cells=4, refresh_hz=60, shutter=0.5, frames=(2, 30), seen_m=3)
    for f in range(2, 31):
        want = by_hand(fast, 24, 0, f, 0.5, 60, '{:.0f}', 4)
        for c, (now, was, share) in zip(p._cells(d), want):
            g_now, g_was, g_mix, _ = pnv(c, f)
            assert p._matrix_char(int(round(g_now))) == now, (f, 'now', p._matrix_char(int(round(g_now))), now)
            assert abs(g_mix - share) < 0.012, 'frame %d: share %.3f, by hand %.3f' % (f, g_mix, share)
            if share < 0.99 and was is not None:
                assert p._matrix_char(int(round(g_was))) == was, (f, 'other', p._matrix_char(int(round(g_was))), was)
    # the reading of a frame, the other reading in its exposure and the least share of the first
    want = by_hand(fast, 24, 0, 7, 0.5, 60, '{:.0f}', 4)
    text, other, share = p.read_back(d, 7, blend=True)
    assert text == p.read_back(d, 7) == ''.join(w[0] for w in want), (text, want)
    assert abs(share - min(w[2] for w in want)) < 0.012 and other != text, (other, share)


@test
def a_stepped_channel_shows_only_what_it_held():
    # A gear that goes 3 -> 0 between two steps of the data: no frame and no open shutter may show a 1 or a 2.
    v = np.full(4800, 3.0)
    v[198:] = 0.0                                        # 480 steps a second; frame 11 is step 200
    d = p.display('seg7', (v, 480), fmt='{:d}', digits=1, refresh_hz=0, shutter=0.5, frames=(1, 30), seen_m=3)
    lamps = p.display('bar', (v, 480), lo=0, hi=5, segments=5, shutter=0.5, frames=(1, 30), seen_m=3)
    for f in range(1, 31):
        now, was, mix, on = pnv(p._cells(d)[0], f)
        assert {p.SEG_CHARS[int(round(now))], p.SEG_CHARS[int(round(was))]} <= {'3', '0'}, (f, now, was)
        assert p.read_back(lamps, f) in (0, 3), (f, p.read_back(lamps, f))
    # the same at rates that are no multiple of the frame rate, for a digit that changes every 0.4 s
    for rate in (100, 60):
        steps = np.floor(np.arange(rate * 41) / (rate * 0.4)) % 10
        d = p.display('seg7', (steps, rate), fmt='{:d}', digits=1, refresh_hz=0, shutter=0.5, frames=(1, 960), seen_m=3)
        for f in range(1, 961):
            t = (f - 1) / 24.0
            held = steps[int(math.floor(t * rate + 1e-9))]
            assert int(p.read_back(d, f)) == held, (rate, f, p.read_back(d, f), held)


@test
def the_shutter_position_counts():
    # A step 7/480 s after frame 11's own moment: outside a centred shutter of half a frame, inside one that opens at the frame.
    v = np.zeros(4800)
    v[207:] = 5.0
    for position, share in (('CENTER', 1.0), ('START', 0.7), ('END', 1.0)):
        d = p.display('seg7', (v, 480), fmt='{:d}', digits=1, refresh_hz=480, shutter=0.5, position=position, frames=(1, 30), seen_m=3)
        now, was, mix, on = pnv(p._cells(d)[0], 11)
        assert abs(mix - share) < 1e-4, (position, mix, share)
        assert p.note_of(d)['bake']['position'] == position
    # and a change inside the first frame's shutter is not lost
    v = np.zeros(4800)
    v[4:] = 5.0                                          # 4/480 s after frame 1's moment, of an open time of 10/480 s
    d = p.display('seg7', (np.concatenate([np.zeros(24), v]), 480, -24 / 480.0), fmt='{:d}', digits=1, refresh_hz=120, shutter=0.5, frames=(1, 30), seen_m=3)
    now, was, mix, on = pnv(p._cells(d)[0], 1)
    assert abs(mix - 0.9) < 1e-4 and p.SEG_CHARS[int(round(was))] == '5', (now, was, mix)


@test
def a_key_is_turned_like_everything_else():
    # turn_deg is how a thing is mounted, for every maker; the key's own travel is travel_deg.
    k = p.key(state='on', travel_deg=60, turn_deg=30, at=(0.1, 0, 0))
    assert abs(math.degrees(k.matrix_basis.to_euler().z) - 30) < 1e-3, math.degrees(k.matrix_basis.to_euler().z)
    assert abs(math.degrees(p._child(k, 'lock').rotation_euler.z) + 60) < 1e-3


@test
def a_lamp_is_its_mean_over_the_shutter():
    # M3. A filament that is fed in bursts 100 times a second, against the same thing integrated in small steps.
    o = p.lamp()
    p.drive(o, 1, blink_hz=100, response_s=(0.03, 0.09), shutter=0.5, frames=(1, 36))
    dt, y, t, acc = 1.0 / (24 * 4000), 0.0, -1.0, {}
    while t < 1.5:
        x = 1.0 if (math.floor(t * 200 + 1e-9) % 2 == 0) else 0.0
        tau = 0.03 if x > y else 0.09
        y += (x - y) * (1 - math.exp(-dt / tau))
        t += dt
        f = int(round(t * 24)) + 1
        if abs(t * 24 - (f - 1)) <= 0.25:
            acc.setdefault(f, []).append(y)
    worst = max(abs(p.read_back(o, f) - float(np.mean(acc[f]))) for f in range(1, 37))
    assert worst < 4e-3, 'a filament lamp is %.4f off its mean over the shutter' % worst


@test
def the_file_knows_what_it_was_baked_for():
    # B1. Built before the shot and its motion blur were set; the file says so, and one call puts it right.
    d = p.display('seg7', COUNT, fmt='{:d}', digits=4, refresh_hz=4, seen_m=3, name='T_seg', at=(0.3, 0.1, 0))
    lamp = p.lamp()
    p.drive(lamp, 1, blink_hz=3)
    s.frame_end = 960
    assert p.stale(s, handle=2) == [], p.stale(s, handle=2)
    s.render.use_motion_blur, s.render.motion_blur_shutter = True, 0.5
    bad = p.stale(s, handle=2)
    assert len(bad) == 2 and all('shutter' in b for b in bad), bad
    refused(lambda: p.check(s, handle=2))
    assert p.settle(s, handle=2) == [] and p.stale(s, handle=2) == []
    d = bpy.data.objects['T_seg']                       # made again under its name, in its place
    assert abs(d.location.x - 0.3) < 1e-6 and len([o for o in bpy.data.objects if o.name.startswith('T_seg')]) == len(d.children_recursive) + 1
    now, was, mix, on = pnv(p._cells(d)[-1], 7)          # a refresh on the middle of frame 7: half and half
    assert (now, was, round(mix, 4)) == (p.SEG_CHARS.index('6'), p.SEG_CHARS.index('0'), 0.5), (now, was, mix)
    s.render.fps = 30
    assert any('frames a second' in b for b in p.stale(s)), p.stale(s)
    assert p.settle(s) == [] and int(p.read_back(bpy.data.objects['T_seg'], 31)) == 24
    s.frame_end = 1300                                  # beyond the data: nothing can settle that
    left = p.settle(s)
    assert left and p.stale(s) == left and '1300' in left[0], left
    # a file saved now carries the sentence for a later step that has not this module
    path = bpy.app.tempdir + 'pn_stale.blend'
    bpy.ops.wm.save_as_mainfile(filepath=path)
    assert '1300' in s.get('pn_stale', ''), s.get('pn_stale')
    s.frame_end = 960
    bpy.ops.wm.save_as_mainfile(filepath=path)
    assert 'pn_stale' not in s.keys()


@test
def a_slow_crystal_reads_back_as_it_looks():
    # A liquid crystal turns over about a tenth of a second: on the frame of a change the old glyph still has
    # two thirds of the picture, and read_back says the old one; with response_s=0 it is the new one at once.
    v = (np.repeat([3.0, 8.0], 240), 480)                # 3, then 8 from half a second on: frame 13
    slow = p.display('seg7', v, fmt='{:d}', digits=1, tech='lcd', refresh_hz=0, frames=(1, 20), seen_m=3)
    fast = p.display('seg7', v, fmt='{:d}', digits=1, tech='lcd', refresh_hz=0, response_s=0, frames=(1, 20), seen_m=3)
    assert [p.read_back(slow, f) for f in (12, 13, 14, 15)] == ['3', '3', '8', '8'], [p.read_back(slow, f) for f in (12, 13, 14, 15)]
    assert [p.read_back(fast, f) for f in (12, 13, 14)] == ['3', '8', '8']
    text, other, share = p.read_back(slow, 13, blend=True)
    assert (text, other) == ('3', '8') and 0.6 < share < 0.7, (text, other, share)


@test
def the_light_follows_the_exposure():
    # A thing at its default level sits at the same value on film whatever the place is exposed for; one with
    # level= keeps its scene value. The look is decided after the set is made: the save puts it right.
    d = p.display('seg7', 12.5, fmt='{:.1f}', seen_m=3, name='T_auto')
    e = p.display('seg7', 12.5, fmt='{:.1f}', level=0.5, seen_m=3, name='T_fixed', at=(0.2, 0, 0))
    lamp = p.lamp(state='on')
    cell, cell_e, glow = p._cells(d)[0], p._cells(e)[0], p._child(lamp, 'glow')
    assert cell.color[3] == 1.0 and glow.color[3] == 1.0
    tree = cell.data.materials[0].node_tree
    strength = [n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED'][0].inputs['Emission Strength']
    assert strength.is_linked and any(n.type == 'OBJECT_INFO' for n in tree.nodes), 'the light cannot be turned per object'
    s.view_settings.exposure = 2.0
    bpy.ops.wm.save_as_mainfile(filepath=bpy.app.tempdir + 'pn_light.blend')
    assert abs(cell.color[3] - 0.25) < 1e-6 and abs(glow.color[3] - 0.25) < 1e-6, (cell.color[3], glow.color[3])
    assert cell_e.color[3] == 1.0, 'a level given by the author was changed'
    assert p.note_of(d)['light'] == 'film' and p.note_of(e)['light'] == 'scene' and p.note_of(lamp)['light'] == 'film'


@test
def a_check_picture_has_the_light_of_the_saved_file():
    # The build renders its check pictures before it saves, each after a frame change. The lights are turned for
    # the exposure there and at the start of a render too, so those pictures show what the farm will render.
    lamp = p.lamp(state='on', at=(0.4, 0, 0))
    fixed = p.lamp(state='on', level=0.7, at=(0.5, 0, 0))
    glow, glow_fixed = p._child(lamp, 'glow'), p._child(fixed, 'glow')
    s.view_settings.exposure = 1.0
    s.frame_set(2)
    assert abs(glow.color[3] - 0.5) < 1e-6, ('after a frame change', glow.color[3])
    s.view_settings.exposure = 3.0
    ours = [h for h in bpy.app.handlers.render_init if h.__name__ == '_pn_before_render']
    assert len(ours) == 1, 'no handler at the start of a render'
    ours[0](s)
    assert abs(glow.color[3] - 0.125) < 1e-6, ('at the start of a render', glow.color[3])
    s.view_settings.exposure = 0.0
    s.frame_set(1)
    assert glow.color[3] == 1.0 and glow_fixed.color[3] == 1.0, (glow.color[3], glow_fixed.color[3])


with open(sys.argv[-1], 'w') as f:
    json.dump(failed, f)
""")
result = root / 'result.json'
blend(script, tree / 'kit', result)
failures = json.loads(result.read_text())
assert not failures, '\n'.join(failures)
print('checks: a take of 960 frames at 24 and at 30 a second, a shot with earlier frames, a range from frame 101, a cut, an exposure, a lamp, the file\'s own record')
print('PASS')
