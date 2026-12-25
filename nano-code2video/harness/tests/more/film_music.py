# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Music: what the analysis tells a showrunner and an editor, and the cut moved from a planned grid onto the
beats of a real file (beats.conform), on synthetic click tracks faster, slower, late and uneven, and on the
cuts of the archived films."""
from _film import *

work = root / 'mu'
work.mkdir()

# ---- 1. the analysis of a file: tempo, bars, sections with what changes, a level for every bar
true = clicks(work / 'c104.wav', 104.0, 60.0, loud_from=30.0)
b = beatlib.analyse(work / 'c104.wav', ff)
assert b['analysed'] and abs(b['tempo_bpm'] - 104.0) < 1.0, b['tempo_bpm']
first, step, worst = beatlib.even(b)
assert abs(60 / step - 104.0) < 0.15 and worst < 2.5, (60 / step, worst)
assert len(b['bar_levels']) == len(b['bars']) and all(len(v) == 3 for v in b['bar_levels'])
quiet = [v for t, v in zip(b['bars'], b['bar_levels']) if t < 26]
loud = [v for t, v in zip(b['bars'], b['bar_levels']) if t > 34]
assert np.mean([v[0] for v in loud]) - np.mean([v[0] for v in quiet]) > 6 and np.mean([v[1] for v in loud]) - np.mean([v[1] for v in quiet]) > 6
turn = [s for s in b['sections'] if abs(s['start'] - 30.0) < 3.0]
assert turn and 'louder' in turn[0]['change'], b['sections']
text = beatlib.describe(b)
assert '## Bar by bar' in text and 'what changes where it begins' in text and 'louder' in text
plan = beatlib.grid(100.0, 60.0)
text = beatlib.describe(plan)
assert 'a plan' in text and 'Plan in bars and beats' in text and '## Bar by bar' not in text
beatlib.write(b, work / 'out')
assert json.loads((work / 'out' / 'beats.json').read_text())['bar_phase'] == b['bar_phase']


def on_true(parts, times, tol=1.5):
    """How many cuts lie within `tol` frames of a real click."""
    st = beatlib.starts_of(parts)[0][1:]
    return sum(1 for s in st if min(abs(s - t * 24) for t in times) <= tol), len(st)


def planned_cut(tempo, lengths):
    """Parts whose cuts sit on beats of an even grid: lengths in beats; each shot has two frames to spare."""
    beat, parts, k = 24 * 60.0 / tempo, [], 0.0
    for i, n in enumerate(lengths):
        a, e = int(round(k)), int(round(k + n * beat))
        parts.append(dict(clip='X.S%d' % (i + 1), **{'from': 3, 'to': 3 + e - a - 1}))
        k += n * beat
    return parts

cut = planned_cut(100.0, [8, 4, 4, 8, 2, 6, 4, 8, 4, 8, 4, 4, 8, 8])
total = beatlib.starts_of(cut)[1]
assert beatlib.on_beat(beatlib.starts_of(cut)[0][1:], plan)['within_1_frame'] == len(cut) - 1

# ---- 2. the real music is faster than the plan: every cut keeps its beat, parts only get shorter
c = beatlib.conform(cut, plan, b)
assert c['ok'] and c['shift'] == 0, c['why']
assert all(n['from'] == o['from'] and n['to'] <= o['to'] and n['clip'] == o['clip'] for n, o in zip(c['parts'], cut))
assert c['parts'][-1] == cut[-1]                     # the last part stays whole
assert c['before']['within_1_frame'] < len(cut) // 2 and c['after']['within_1_frame'] >= len(cut) - 3, (c['before'], c['after'])
hit, n = on_true(c['parts'], true)
assert hit == n, (hit, n)                            # against the clicks themselves, not only the beats the program found
place = beatlib.mapper(b)[0]
st = beatlib.starts_of(c['parts'])[0]
assert all(abs(place(s / 24.0) - want) < 0.12 for s, want in zip(st[1:], np.cumsum([8, 4, 4, 8, 2, 6, 4, 8, 4, 8, 4, 4, 8])))      # the same beat numbers
assert c['frames_after'] < c['frames_before'] == total

# ---- 3. slower than the plan: parts would have to grow, so the cut stays as it is, and says why
clicks(work / 'c97.wav', 97.0, 60.0)
slow = beatlib.analyse(work / 'c97.wav', ff)
c = beatlib.conform(cut, plan, slow)
assert not c['ok'] and 'grow' in c['why'] and c['parts'] == cut and c['after'] == c['before'], c
# ... unless the shots have frames left and the film allows parts to grow into them
c = beatlib.conform(cut, plan, slow, grow=24, room=[40] * len(cut))
assert c['ok'] and all(n['to'] >= o['to'] for n, o in zip(c['parts'], cut)) and c['after']['within_1_frame'] >= len(cut) - 3, (c['why'], c.get('after'))
assert not beatlib.conform(cut, plan, slow, grow=24, room=[2] * len(cut))['ok']

# ---- 4. the first beat of the file comes late: one beat less for the first part, the rest as planned
true = clicks(work / 'late.wav', 100.0, 60.0, first=0.40)
late = beatlib.analyse(work / 'late.wav', ff)
c = beatlib.conform(cut, plan, late)
hit, n = on_true(c['parts'], true) if c['ok'] else (0, 1)
assert c['ok'] and hit == n, (c['why'], c.get('shift'), hit, n)
assert c['parts'][0]['to'] < cut[0]['to'] and c['shift'] in (0, -1)
forced = beatlib.conform(cut, plan, late, shift=-2)
assert forced['ok'] and forced['shift'] == -2 and forced['parts'][0]['to'] < c['parts'][0]['to']

# ---- 5. music whose tempo is not even: read beat by beat
true = clicks(work / 'ramp.wav', None, 60.0, swing=lambda i: 0.05 + i * 0.52 + 0.0009 * i * i)        # 115 beats a minute, slowing to under 90
ramp = beatlib.analyse(work / 'ramp.wav', ff)
info = beatlib.mapper(ramp)[2]
print('uneven music: steady', info['steady'], 'worst %.1f frames from an even grid' % info['worst_frames'])
assert not info['steady']
c = beatlib.conform(planned_cut(96.0, [8, 4, 4, 8, 4, 4, 8, 4]), beatlib.grid(96.0, 60.0), ramp)      # planned slower than the music ever is
hit, n = on_true(c['parts'], true, tol=2.0) if c['ok'] else (0, 1)
print('uneven music: conformed', c['ok'], c['why'], 'cuts on a click', hit, 'of', n)
assert c['ok'] and hit >= n - 1, (c['why'], hit, n)

# ---- 6. a part that would be left too short stops the conform; nothing is half done
tight = planned_cut(100.0, [8, 1, 8])
tight[1]['to'] = tight[1]['from'] + 11               # twelve frames: a little faster and it is a flash
c = beatlib.conform(tight, plan, beatlib.grid(110.0, 60.0))
assert not c['ok'] and 'left with' in c['why'] and c['parts'] == tight, c['why']

# ---- 7. the cuts of the archived films
for name in ARCHIVED:
    fx = archived(name)
    parts = [p for p in fx['edl']['clips'] if 'clip' in p]
    if not parts or not fx['beats']:
        print(name, 'has no beat grid or no cut list to move')
        continue
    planned, cuts = fx['beats'], len(parts) - 1
    was = beatlib.on_beat(beatlib.starts_of(parts)[0][1:], planned)
    for label, real in [('2 per cent faster', beatlib.grid(planned['tempo_bpm'] * 1.02, planned['seconds']))] + ([('the real file', fx['real_beats'])] if fx.get('real_beats') else []):
        c = beatlib.conform(parts, planned, real)
        assert c['ok'], (name, label, c['why'])
        assert all(n['to'] <= o['to'] and n['from'] == o['from'] for n, o in zip(c['parts'], parts)) and c['parts'][-1]['to'] == parts[-1]['to']
        # a cut that sat on a planned beat sits on a real one; one that the editor left off the beat is no worse for it
        assert c['after']['within_1_frame'] >= was['within_1_frame'] - max(1, cuts // 20), (name, label, was, c['after'])
        if was['within_1_frame'] >= .8 * cuts:       # a film that was cut on its planned beats is on the real ones only after the conform
            assert c['after']['within_1_frame'] > c['before']['within_1_frame'], (name, label, c['before'], c['after'])
        print('%s, %s: %d cuts, on a planned beat %d, laid under the file as planned %d, after the conform %d; %d -> %d frames, shift %d'
              % (name, label, cuts, was['within_1_frame'], c['before']['within_1_frame'], c['after']['within_1_frame'], c['frames_before'], c['frames_after'], c['shift']))
    slower = beatlib.conform(parts, planned, beatlib.grid(planned['tempo_bpm'] * 0.98, planned['seconds']))
    assert not slower['ok'] and slower['parts'] == [dict(p) for p in parts], name
print('ok')
