# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The scene's side of readings that run (config `shot_readings`). Real Blender on a CPU for the lock (the fixture
of tests/core), no model, no GPU.

1. The contract. With the key, sched.norm_contracts keeps what each shot registers under `readings` and what the
   lead declares under `runs`, says what it dropped, and says where a reading runs back in the order of the plan.
   Without the key the same contract is handed on exactly as a contract that has neither.
2. What sessions are told. The lead's text ends with how readings are registered (and with the runs the film
   declares, when the key holds them); the one session of a solo scene gets the same under any role file; the
   author of a shot is told the values of its contract and the literal to state. Without the key: no word of it.
3. The plan review. A plan whose readings run back inside the scene is flagged, both shots named, and
   PLANREVIEW.md gets a section; a plan whose readings are in order, or free, gets none.
4. The lock. A version that states the readings of its contract is a candidate and its row carries them; one
   that states other values, or none, is no candidate, with a sentence that names both values. The same version
   under a scene without the key is a candidate as before.
5. A reading that follows a channel of the scene's data: its values come from the data on the scene's clock, and
   a time the data does not cover is an error."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403

s = module()
es = s.editsafe
logged = []
s.log = lambda *a: logged.append(' '.join(str(x) for x in a))
rd = lambda name, a, b, **kw: dict(dict(run=name, **{'from': float(a), 'to': float(b)}), **kw)
strip = lambda con: dict({k: v for k, v in con.items() if k != 'runs'}, shots=[{k: v for k, v in x.items() if k != 'readings'} for x in con['shots']])

# ---------------------------------------------------------------- 1. the contract
lead = root / 'lead'
lead.mkdir()
raw = dict(shots=[dict(id='S1', size='wide', readings=[dict(run='Oven  Timer', **{'from': 300, 'to': 298}, shows='5:00'), dict(run='door', **{'from': 'ajar'})]),
                  dict(id='S2', size='medium', readings=[dict(run='oven timer', **{'from': 290, 'to': 288})]),
                  dict(id='S3', size='close')],
           runs=[dict(name='oven timer', order='down', unit='s', what='the timer on the oven door'), dict(name='steam', order='sideways')])
write(lead / 'contracts.json', raw)
write(lead / 'plain.json', strip(raw))
off = s.norm_contracts(lead / 'contracts.json')
assert 'runs' not in off and not any('readings' in x for x in off['shots']) and off == s.norm_contracts(lead / 'plain.json'), off
assert not logged, logged
s.CFG['shot_readings'] = True
on = s.norm_contracts(lead / 'contracts.json')
timer = dict(name='oven timer', order='down', unit='s', what='the timer on the oven door', slack=0.0)
assert on['runs'] == [timer] and strip(on) == off, on
assert [x.get('readings') for x in on['shots']] == [[rd('oven timer', 300, 298, shows='5:00')], [rd('oven timer', 290, 288)], None], on['shots']
notes = [x for x in logged if x.startswith('readings:')]
assert len(notes) == 2 and 'dropped a run that cannot be read' in notes[0] and 'steam' in notes[0] and 'dropped a reading that cannot be read' in notes[1] and 'ajar' in notes[1], notes
assert s.norm_contracts(lead / 'plain.json') == off                             # a scene that registers readings and whose lead wrote none: as before
# a plan in which the timer goes back up from the second shot to the third: said, and the contract is still taken
write(lead / 'back.json', dict(raw, shots=raw['shots'][:2] + [dict(id='S3', size='close', readings=[dict(run='oven timer', **{'from': 295, 'to': 293})])]))
del logged[:]
back = s.norm_contracts(lead / 'back.json')
assert logged[-1] == ('readings: in the order of the plan "oven timer" runs back: `S3` reads 295 s at its frame 1 and plays after `S2`, which had '
                      'reached 288 s at its frame 9'), logged
# the film's declaration (the key holds the runs): it comes first, and what the lead says of the same run does not replace it
s.CFG['shot_readings'] = [dict(timer, what='the film says so', slack=1.0)]
both = s.norm_contracts(lead / 'contracts.json')
assert both['runs'] == [dict(timer, what='the film says so', slack=1.0)], both['runs']

# ---------------------------------------------------------------- 2. what sessions are told
s.CFG.pop('shot_readings')
plain = s.role('LEAD.md', LEAD_MIN=5)
fix_kw = dict(SID='S1', LSID='s1', FIX_MIN=3, MIDF=5, HANDLE=0, FIX_KEEP=2)
write(s.HAND / 'contracts.json', on)
plain_fix = s.role('FIX.md', **fix_kw)
assert 'eadings that run' not in plain and 'The reading this shot shows' not in plain_fix
for name, kw in (('LEAD.md', {}), ('SOLO.md', {}), ('SHOT.md', dict(SID='S1')), ('FIX.md', dict(SID='S1')), ('REVISE.md', dict(SID='S1'))):
    assert es.note(name, s.HAND / 'contracts.json', kw, s.CFG, run) == '', name
s.CFG['shot_readings'] = True
told = s.role('LEAD.md', LEAD_MIN=5)
how = es.section('LEAD', DECLARED='')
assert how in told and told.replace(how, '') == plain and how.startswith('\n## Readings that run\n') and '"readings": [{"run": "wall clock"' in how and '@' not in how, how[:200]
assert es.note('SOLO.md', s.HAND / 'contracts.json', {}, s.CFG, run) == how + es.section('SOLO') and 'shot_s2_readings.py' in es.section('SOLO')
assert es.note('TAKE.md', s.HAND / 'contracts.json', dict(SOLO_MIN=110), s.CFG, run) == how + es.section('SOLO')      # a solo scene under another role file (sched.py fills it with SOLO_MIN)
assert es.note('TAKE.md', s.HAND / 'contracts.json', {}, s.CFG, run) == ''
for name in ('BUILDER.md', 'LIGHT.md', 'INTEG.md', 'R2.md', 'SOUND.md'):
    assert es.note(name, s.HAND / 'contracts.json', dict(SID='S1'), s.CFG, run) == '', name
fix = s.role('FIX.md', **fix_kw)
shot = es.note('SHOT.md', s.HAND / 'contracts.json', dict(SID='S1'), s.CFG, run)
assert shot and shot in fix and fix.replace(shot, '') == plain_fix and shot == es.note('REVISE.md', s.HAND / 'contracts.json', dict(SID='S1'), s.CFG, run)
assert '## The reading this shot shows' in shot and '- `oven timer`: 300 s at the first frame, 298 s at the last (a viewer reads "5:00" at the first frame)' in shot, shot
assert '\n    READINGS = [{"run": "oven timer", "from": 300.0, "to": 298.0}]\n' in shot and '`~/work/out/shot_s1_readings.py`' in shot and '@' not in shot
assert es.note('SHOT.md', s.HAND / 'contracts.json', dict(SID='S3'), s.CFG, run) == ''        # a shot that shows no reading: nothing
s.CFG['shot_readings'] = [timer]
film = s.role('LEAD.md', LEAD_MIN=5)
more = es.note('LEAD.md', s.HAND / 'contracts.json', {}, s.CFG, run)
assert more in film and film.replace(more, '') == plain and 'The film declares these runs' in more and '@' not in more
assert '\n- `oven timer`: it only goes down, counted in s: the timer on the oven door' in more, more[-400:]
s.CFG['shot_readings'] = True

# ---------------------------------------------------------------- 3. the plan review
sys.path.insert(0, str(tree / 'kit' / 'animatic'))
import measure  # noqa: E402
import animatic  # noqa: E402

sec = lambda con: [dict(id='A', title='', seconds=0, contract=con, regions=[])]
assert measure.reading_flags(sec(off)) == [] and measure.reading_flags(sec(on)) == [] and measure.reading_flags(sec(None)) == []
flags = measure.reading_flags(sec(back))
assert len(flags) == 1 and flags[0]['kind'] == 'reading_back' and flags[0]['where'] == ['S2', 'S3'] and flags[0]['run'] == 'oven timer', flags
assert flags[0]['text'] == '"oven timer" runs back: it reads 288 at the end of S2 and 295 at the start of S3 (it only goes down)', flags[0]['text']
assert measure.reading_flags(sec(back), multi=True)[0]['where'] == ['A.S2', 'A.S3']
assert measure.reading_flags(sec(dict(back, runs=[dict(timer, order='any')]))) == []         # free: nothing is compared
assert measure.reading_flags(sec(dict(back, runs=[dict(timer, resets=['S3'])]))) == []       # the run may start again at S3
assert measure.reading_flags(sec(dict(back, runs=[dict(timer, slack=7.0)]))) == [] and measure.reading_flags(sec(dict(back, runs=[dict(timer, slack=6.5)])))
# no declaration: the way the values go inside the shots says which way the run goes
own = dict(shots=[dict(id='S1', frames=9, readings=[rd('tally', 3, 5)]), dict(id='S2', frames=9, readings=[rd('tally', 4, 6)])])
assert [f['where'] for f in measure.reading_flags(sec(own))] == [['S1', 'S2']]
booth = json.loads((tree / 'tests' / 'data' / 'plan' / 'booth.json').read_text())
lib.FF = str(Path.home() / 'bin' / 'ffmpeg')


def review(name, values, enabled=True):
    """PLANREVIEW.md and the flags of a scene whose shots register these readings of a counter (None: no readings)."""
    con = json.loads(json.dumps(booth['contract']))
    for x, v in zip(con['shots'], values or []):
        x['readings'] = [rd('reel counter', *v)]
    d = root / name
    (d / 'hand').mkdir(parents=True)
    write(d / 'hand' / 'contracts.json', con)
    write(d / 'hand' / 'regions.json', booth['regions'])
    r = animatic.begin(d, d / 'hand', dict(fable=True, plan_reel=False, shot_readings=enabled), log=lambda *a: None, ask=lambda *a, **k: None)
    assert r.get('built'), r
    assert animatic.collect(d, d / 'hand', '2-build', dict(fable=True, plan_reel=False), log=lambda *a: None, answer={}.get)
    return (d / 'hand' / 'PLANREVIEW.md').read_text(), lib.read_json(d / 'plan' / 'animatic' / 'measures.json')['flags']


text, flags = review('pr_back', [(0, 150), (150, 260), (100, 182), (342, 516), (516, 608), (608, 720)])
hit = [f for f in flags if f['kind'] == 'reading_back']
assert [f['where'] for f in hit] == [['S2', 'S3']], hit
assert '## Readings that run back' in text and '- "reel counter" runs back: it reads 260 at the end of S2 and 100 at the start of S3 (it only goes up)' in text, text[:1500]
assert text.index('## Readings that run back') < text.index('## Shot by shot')
text_in, flags_in = review('pr_in', [(0, 150), (150, 260), (260, 342), (342, 516), (516, 608), (608, 720)])
text_no, flags_no = review('pr_no', None)
assert review('pr_disabled', [(0, 150), (150, 260), (100, 182)], enabled=False) == (text_no, flags_no)
assert 'Readings that run back' not in text_in + text_no and not [f for f in flags_in + flags_no if f['kind'] == 'reading_back']
assert flags_in == flags_no and text_in == text_no, 'readings in order change the review of the plan'

# ---------------------------------------------------------------- 4. the lock
row = lambda sid='S1', **kw: dict(dict(name='x', valid=True, dir=str(folder)), **kw)
folder = root / 'stated'
folder.mkdir()
con = dict(shots=[dict(id='S1', frames=9, readings=[rd('oven timer', 300, 298, shows='5:00')]), dict(id='S2', frames=9)], runs=[timer])
name = folder / 'shot_s1_readings.py'
assert es.lock_row(row(), 'S2', con, s.CFG) == {}                               # a shot without readings
got = es.lock_row(row(), 'S1', con, s.CFG)
assert got == dict(valid=False, why='the contract of S1 registers a reading (oven timer 300 to 298) and the hand-in states none (no `READINGS = [...]` in '
                                    'shot_s1_readings.py): not a candidate'), got
name.write_text('READINGS = [{"run": "oven timer", "from": 300.0, "to": 298.0}]\n')
assert es.lock_row(row(), 'S1', con, s.CFG) == dict(readings=[rd('oven timer', 300, 298)])
assert es.stated(folder, 'S1') == [rd('oven timer', 300, 298)] and es.stated(folder, 'S2') is None
name.write_text('"""What this shot shows."""\nREADINGS = [{"run": "Oven timer", "from": 300, "to": 297.5}]\n')
got = es.lock_row(row(), 'S1', con, s.CFG)
assert got == dict(valid=False, why='the contract of S1 registers the reading "oven timer" as 300 to 298 and shot_s1_readings.py states 300 to 297.5: a version '
                                    'that shows another reading than its contract is not a candidate'), got
name.write_text('READINGS = [{"run": "kettle", "from": 1, "to": 2}]\n')
assert 'does not state it' in es.lock_row(row(), 'S1', con, s.CFG)['why']
name.write_text('import os\nREADINGS = [{"run": "oven timer", "from": float(os.environ.get("X", 300)), "to": 298}]\n')       # not a literal: never run, so not a statement
assert 'states none' in es.lock_row(row(), 'S1', con, s.CFG)['why']
name.write_text('READINGS = [{"run": "oven timer", "from": 300.0, "to": 297.5}]\n')
assert es.lock_row(row(valid=False, why='lock task or proof verification failed'), 'S1', con, s.CFG) == {}      # no candidate anyway: its reason stays
assert es.lock_row(row(), 'S1', con, s.CFG, checked=False) == {}               # the delivered version of a scene this run continues
assert es.lock_row(row(), 'S1', con, dict(s.CFG, shot_readings=False)) == {} and es.lock_row(row(), 'S1', con, {}) == {}

# a real lock: the version that states the contract's reading, and the one that states another
shots = scene(s)
con = dict(shots=[dict(shots[0], readings=[rd('oven timer', 300, 298, shows='5:00')])], resolution=[256, 144], fps=24, runs=[timer])
for d in (s.HAND, s.SET):
    write(d / 'contracts.json', con)
versions = {}
for name, stated in (('S1a', '[{"run": "oven timer", "from": 300.0, "to": 298.0}]'), ('S1b', '[{"run": "oven timer", "from": 300.0, "to": 290.0}]')):
    m = deliver(s, name, role='shot S1 ' + name[-1])
    r = m.with_name('shot_s1_readings.py')
    r.write_text('READINGS = %s\n' % stated)
    record(s.S / name, kind='codex')
    assert [p.name for p in s.shot_modules(name, 'S1')] == ['shot_s1.py', 'shot_s1_readings.py']       # the statement travels with the shot's modules
    d = capped_lock(s, s.shot_modules(name, 'S1'), name)
    versions[name] = s.locked(name, 'S1')
    assert (d / 'work' / 'out' / 'shot_s1_readings.py').read_text() == r.read_text(), 'the lock did not get the statement'
a, b = versions['S1a'], versions['S1b']
assert a['valid'] and a['readings'] == [rd('oven timer', 300, 298)], (a, logs(s.S / 'lock_S1a'))
assert not b['valid'] and b['why'] == ('the contract of S1 registers the reading "oven timer" as 300 to 298 and shot_s1_readings.py states 300 to 290: a version '
                                       'that shows another reading than its contract is not a candidate'), b
s.CFG.pop('shot_readings')
c = s.locked('S1b', 'S1')
assert c['valid'] and 'readings' not in c and 'why' not in c, c                 # a scene without the key: the same version is a candidate, as before
assert {k: v for k, v in a.items() if k != 'readings'} == s.locked('S1a', 'S1')
s.CFG['shot_readings'] = True

# ---------------------------------------------------------------- 5. a reading that follows the scene's data
import numpy as np  # noqa: E402

data = run / 'set' / 'data'
data.mkdir(parents=True, exist_ok=True)
np.savez(data / 'channels.npz', rate=np.float64(2.0), t0=np.float64(0.0), c_level=np.arange(9, dtype=np.float64) * 10, c_pair=np.zeros((9, 2)))
first, last = es.from_data(data, 'level', 0, 9)                                 # frame 1 at 0 s, frame 9 at 8/24 s; two samples a second, ten a sample
assert first == 0.0 and abs(last - 10 * 2 * 8 / 24.0) < 1e-9, (first, last)
x, y = es.from_data(data, 'level', 9, 12)
assert abs(x - 7.5) < 1e-9 and abs(y - 10 * 2 * 20 / 24.0) < 1e-9, (x, y)
for bad in (lambda: es.from_data(data, 'level', 200, 9), lambda: es.from_data(data, 'nothing', 0, 9), lambda: es.from_data(data, 'pair', 0, 9),
            lambda: es.from_data(root / 'nowhere', 'level', 0, 9)):
    try:
        bad()
    except Exception:
        pass
    else:
        raise AssertionError('a value was made up')
bound = dict(shots=[dict(id='S1', frames=9, readings=[dict(run='water level', channel='level')]), dict(id='S2', frames=12, readings=[dict(run='water level', channel='level')])])
clips = es.scene_clips(bound, run)
assert clips[1]['readings'] == [dict(run='water level', channel='level', **{'from': x, 'to': y})], clips
assert es.scene_clips(bound, root / 'nowhere')[1]['readings'] == [dict(run='water level', channel='level')]       # no data: no values, nothing made up
shot = es.note('SHOT.md', bound, dict(SID='S2'), s.CFG, run)
assert '- `water level`: 7.5 at the first frame, 16.66666667 at the last: what channel `level` of the scene\'s data reads there' in shot, shot
assert '    READINGS = [{"run": "water level", "from": %s, "to": %s}]' % (json.dumps(x), json.dumps(y)) in shot
(folder / 'shot_s2_readings.py').write_text('READINGS = [{"run": "water level", "from": %r, "to": %r}]\n' % (x, y))
assert es.lock_row(row(), 'S2', bound, s.CFG, run) == dict(readings=[rd('water level', x, y)])
(folder / 'shot_s2_readings.py').write_text('READINGS = [{"run": "water level", "from": 7.5, "to": 12.0}]\n')
why = es.lock_row(row(), 'S2', bound, s.CFG, run)['why']
assert 'as 7.5 to 16.66666667 (from channel `level` of the data) and shot_s2_readings.py states 7.5 to 12' in why, why
print('ok')
