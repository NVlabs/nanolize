# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The extra files of a simulation and its notes: written, compared, pinned, carried (kit/channels.py, simlane.py).
No Blender, no model: numpy and the fixture of tests/core.

1. channels.extra writes a file and its about with the same bytes for the same content (.npz, .npy, .json, .jsonl);
   channels.about describes a file a package wrote itself; channels.extras reads them and refuses a file without
   its about, an about without its file, an about that is not the file's, two files of one stem; a file of another
   name in the folder is named by the check of a hand-over (nothing is dropped silently).
2. The program runner (the scheduler's own run and the author's check): the extra files are part of what the two
   runs are compared on; a program whose extra file differs between the runs is not usable and the file is named;
   a file of another name, and a folder above the limit, are not usable either.
3. The scheduler: the hand-over takes the extra files into hand/ and into the recorded version; they are among the
   files of a folder (files_of), and stage 2 gets them from the kept first version; the chosen version carries them
   and the notes of its author into hand/ and set/; the gates hold every one of them; a file the lead fixed may not
   change in a candidate; a file more in a lock's folder does not make it another version, a changed one does.
Every failure is listed; the test fails when there is one."""
import json
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
import fixture as f  # noqa: E402
from fixture import lib, run, write  # noqa: E402
import simlane  # noqa: E402

bad = []


def check(ok, what):
    print(('ok    ' if ok else 'FAILED') + ' ' + what, flush=True)
    if not ok:
        bad.append(what)


def rejects(fn, error=ValueError, text=''):
    try:
        fn()
    except error as e:
        return text in str(e)
    return False


write(run / 'config.json', dict(lib.read_json(run / 'config.json'), data=True))
lib.C.CFG = None
(run / 'release.sha256').unlink(missing_ok=True)
f.pin(run)
s = f.module()
c = simlane.channels()
shots = [dict(id='S1', frames=9, data=True)]
block = dict(rate=120, channels=[dict(name='a', kind='free')])
con = dict(fps=24, shots=shots, data=block)
core = lambda pin: {k: v for k, v in pin.items() if k != 'data/NOTES.md'}


def fill(d, length=120.0, provisional=True):
    """A data folder with one file of each kind beside the channels."""
    c.save(d, 120, dict(a=np.zeros(56)), frames=9, t0=-1 / 24, provisional=provisional)
    c.extra(d, 'wet_window.npz', dict(drops=np.arange(12, dtype=np.float32).reshape(4, 3)), 'drops on a pane', clock=dict(column='t'),
            columns=dict(drops=['t', 'u', 'v']), units=dict(drops=['s', '1', '1']))
    c.extra(d, 'course_ground.json', dict(paving=dict(kind='setts', size=0.1), length=length), 'the ground a thing runs on', units=dict(length='m'), fixed=True)
    c.extra(d, 'sound_hits.jsonl', [dict(t=0.1, kind='hit'), dict(t=0.2, kind='hit')], 'hits', clock=dict(column='t'), units=dict(t='s'))
    c.extra(d, 'demo_ramp.npy', np.linspace(0, 1, 56), 'a ramp', clock=dict(rate=120, t0=-1 / 24), columns=['value'], units=['1'])


# ---------------------------------------------------------------- 1. the files
A, B = f.root / 'x/a/data', f.root / 'x/b/data'
fill(A)
fill(B)
pa, pb = c.pinmap(A.parent), c.pinmap(B.parent)
check(pa == pb and len(pa) == 11 and 'data/wet_window.npz' in pa and 'data/wet_window.about.json' in pa, '1. the same content gives the same bytes, and every file and about is in the version: %s' % sorted(pa))
check(simlane.pinmap(A.parent) == pa and ['data/' + n for n in simlane.names(A)][:3] == list(simlane.PINNED[:3]) and sorted(simlane.names(A)) == c.names(A),
      '1. the scheduler and the kit list and hash the folder alike')
ex = c.extras(A)
check(sorted(ex) == ['course_ground.json', 'demo_ramp.npy', 'sound_hits.jsonl', 'wet_window.npz'] and ex['course_ground.json']['fixed'] is True
      and ex['wet_window.npz']['clock'] == dict(column='t') and ex['demo_ramp.npy']['clock']['rate'] == 120 and ex['course_ground.json']['clock'] is None
      and ex['wet_window.npz']['columns'] == dict(drops=['t', 'u', 'v']) and ex['wet_window.npz']['units'] == dict(drops=['s', '1', '1']),
      '1. every about names what the file is, its clock, columns and units')
about = json.loads((A / 'wet_window.about.json').read_text())
check(about['sha256'] == c.digest(str(A / 'wet_window.npz')) and about['bytes'] == (A / 'wet_window.npz').stat().st_size and about['file'] == 'wet_window.npz',
      '1. the about carries the digest and the size of its file')
z = np.load(A / 'wet_window.npz')
check(z['drops'].dtype == np.float32 and z['drops'].shape == (4, 3) and json.loads((A / 'course_ground.json').read_text())['paving']['kind'] == 'setts'
      and np.load(A / 'demo_ramp.npy').shape == (56,), '1. numpy and json alone read them, with the type they were written in')
D = c.load(A)
check(not c.verify(D, block, shots, 24) and sorted(D.extras()) == sorted(ex), '1. a folder with extra files passes the check of a hand-over')
for name in ('Wet_window.npz', 'window.npz', 'wet_window.txt', 'w_x.npz', 'wet_win.dow.npz'):
    check(rejects(lambda: c.extra(A, name, dict(x=np.zeros(2)), 'x', columns=dict(x=['x']), units=dict(x=['1'])), text='<owner>_<what>'), '1. the name %s is refused' % name)
check(rejects(lambda: c.extra(A, 'wet_more.npz', dict(x=np.zeros(2)), 'x'), text='"columns"'), '1. an .npz without the names of its columns is refused')
check(rejects(lambda: c.extra(A, 'wet_more.npz', dict(x=np.zeros(2)), 'x', clock=dict(rate=0, t0=0), columns=dict(x=['x']), units=dict(x=['1'])), text='"clock"'),
      '1. a clock that is none of the three forms is refused')
(A / 'wet_more.npz').unlink(missing_ok=True)
(A / 'stray.txt').write_text('x')
check(rejects(lambda: c.names(A, strict=True), text='stray.txt') and any('stray.txt' in x for x in c.verify(c.load(A), block, shots, 24)),
      '1. a file of another name in the folder is named, not dropped')
(A / 'stray.txt').unlink()
np.save(A / 'own_table.npy', np.zeros(3))
check(rejects(lambda: c.extras(A), text='own_table.npy has no own_table.about.json'), '1. a file a package wrote itself needs its about')
c.about(A, 'own_table.npy', 'a table of a package', None, ['x'], ['m'])
check('own_table.npy' in c.extras(A), '1. channels.about describes it')
np.save(A / 'own_table.npy', np.ones(3))
check(rejects(lambda: c.extras(A), text='are not those of own_table.npy'), '1. an about that is not the file\'s any more is refused')
(A / 'own_table.npy').unlink()
check(rejects(lambda: c.extras(A), text='own_table.about.json describes no file'), '1. an about without its file is refused')
(A / 'own_table.about.json').unlink()
c.extra(A, 'wet_window.json', dict(n=1), 'a second file of one stem')
check(rejects(lambda: c.extras(A), text='one extra file per stem'), '1. two files of one stem are refused')

# ---------------------------------------------------------------- 2. the two runs
out = f.root / 'out'
write(out / 'contracts.json', con)
PROG = '''import os, time
import numpy as np
import channels
HERE = os.path.dirname(os.path.abspath(__file__))
channels.save(HERE + '/data', 120, dict(a=np.zeros(56)), frames=9, t0=-1 / 24, provisional=PROV)
channels.extra(HERE + '/data', 'course_ground.json', dict(paving=dict(kind='setts', size=0.1), length=LENGTH), 'the ground a thing runs on', units=dict(length='m'), fixed=True)
channels.extra(HERE + '/data', 'wet_window.npz', dict(drops=np.arange(12, dtype=np.float32).reshape(4, 3) * SCALE), 'drops on a pane', clock=dict(column='t'),
               columns=dict(drops=['t', 'u', 'v']), units=dict(drops=['s', '1', '1']))
'''


def program(folder, more='', prov=True, length=120.0, scale=1.0):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'simulate.py').write_text(PROG.replace('PROV', str(prov)).replace('LENGTH', str(length)).replace('SCALE', str(scale)) + more)
    return str(folder / 'simulate.py')


res = c.run_program(program(out))
check(res['ok'] and res['deterministic'] and 'data/wet_window.npz' in res['pin'] and 'data/course_ground.about.json' in res['pin'] and res['bytes'] > 0
      and res['pin'] == c.pinmap(out), '2. a program with extra files: both runs agree on every file, and the version names them: %s' % res['problems'])
keep = c.pinmap(out)
res = c.run_program(program(out, "channels.extra(HERE + '/data', 'demo_clock.json', dict(now=time.time_ns()), 'the time of day')\n"))
check(not res['ok'] and res['deterministic'] is False and any('data/demo_clock.json' in x for x in res['problems']) and core(c.pinmap(out)) == {**keep, 'simulate.py': c.pinmap(out)['simulate.py']},
      '2. an extra file that differs between the two runs: not usable, the file is named, the data from before is back: %s' % res['problems'])
res = c.run_program(program(out, "open(HERE + '/data/notes.txt', 'w').write('x')\n"))
check(not res['ok'] and any('notes.txt' in x for x in res['problems']), '2. a file of another name left in the folder: not usable, named: %s' % res['problems'])
res = c.run_program(program(out), mb=1e-5)
check(not res['ok'] and any('sim_data_mb' in x for x in res['problems']), '2. a folder above the limit: not usable: %s' % res['problems'])
res = c.run_program(program(out))
assert res['ok'], res

# ---------------------------------------------------------------- 3. the scheduler
note = {}
got = s.SIM.take(out, con, note)
pin = (note.get('data') or {}).get('pin') or {}
check(got is None and not (run / 'data/first_notes.md').exists() and simlane.whole(pin) and len(pin) == 8 and pin == simlane.pinmap(s.HAND) == c.pinmap(s.HAND) == res['pin'],
      '3. the hand-over takes the extra files into hand/ and into the recorded version: %s %s' % (got, sorted(pin)))
(out / 'data/junk.bin').write_bytes(b'x')
check('junk.bin' in str(s.SIM.take(out, con, {})), '3. a first version with a file of another name is refused with its name')
(out / 'data/junk.bin').unlink()
s.CFG['sim_data_mb'] = 1e-5
check('sim_data_mb' in str(s.SIM.take(out, con, {})), '3. a first version above the limit is refused')
s.CFG['sim_data_mb'] = 512
(out / 'SIM_NOTES.md').write_text('The lead: a plain ramp.\n')
note = {}
assert s.SIM.take(out, con, note) is None and note['data']['pin'] == pin and (run / 'data/first_notes.md').read_text() == 'The lead: a plain ramp.\n'
for dst in (s.HAND, s.SET):
    write(dst / 'contracts.json', con)
shutil.copytree(s.HAND, s.SET, dirs_exist_ok=True)
rels = sorted(rel for _, rel in s.files_of(s.HAND) if rel.startswith('out/data/'))
check(rels == sorted('out/' + k for k in pin if k != 'simulate.py'), '3. the extra files are among the files of a folder: %s' % rels)
write(run / 'stage/1-lead.json', dict(note=note))
hand = s.SIM.seed(s.files_of(s.HAND))
check(simlane.pinmap(run / 'data/seed') == pin and all(str(p).startswith(str(run / 'data/seed')) for p, rel in hand if rel.startswith('out/data/') or rel == 'out/simulate.py')
      and sorted(rel for _, rel in hand if rel.startswith('out/data/')) == rels and not [rel for _, rel in s.SIM.plain() if 'data/' in rel or rel.endswith('simulate.py')],
      '3. stage 2 gets the whole first version from the copy that is kept of it; a program is run without any of it')

cand, other = f.root / 'cand', f.root / 'other'
for d in (cand, other):
    write(d / 'contracts.json', con)
assert c.run_program(program(cand, prov=False, scale=2.0))['ok'] and c.run_program(program(other, prov=False, length=121.0))['ok']
want = simlane.pinmap(cand)
(cand / 'SIM_NOTES.md').write_text('A weight on a string; the hit is at second 0.2 (frame 6 of S1).\n')
check(simlane.whole(want) and want['data/wet_window.npz'] != pin['data/wet_window.npz'] and want['data/course_ground.json'] == pin['data/course_ground.json']
      and s.SIM.fixed(want) is None, '3. a candidate that keeps the file the lead fixed is not held against it')
check(str(s.SIM.fixed(simlane.pinmap(other))).startswith('data/course_ground.'), '3. a candidate that changes the file the lead fixed is named: %s' % s.SIM.fixed(simlane.pinmap(other)))
choice = s.SIM.keep(cand, want, dict(chosen='sim_a', provisional=False, candidates=[], lead=dict(reproduced=True, why=None)), cand / 'SIM_NOTES.md')
check(core(choice['pin']) == want and choice['pin'].get('data/NOTES.md') == simlane.sha(cand / 'SIM_NOTES.md') and choice == lib.read_json(run / 'data/choice.json'),
      '3. the chosen version is the candidate\'s files and the notes of its author: %s' % sorted(choice['pin']))
s.SIM.install(choice)
write(run / 'stage/2-build.json', dict(data=choice))
check(simlane.pinmap(s.HAND) == choice['pin'] == simlane.pinmap(s.SET) == simlane.pinned(run) and (s.SET / 'data/NOTES.md').read_text().startswith('A weight on a string')
      and s.SIM.hold('3-look') is None, '3. hand/ and set/ hold the chosen version with its extra files and notes')
rels = sorted(rel for _, rel in s.files_of(s.SET) if rel.startswith('out/data/'))
check('out/data/NOTES.md' in rels and 'out/data/wet_window.npz' in rels and 'out/data/course_ground.about.json' in rels and len(rels) == 8,
      '3. a shot gets the notes and the extra files with the data: %s' % rels)
raw = (s.SET / 'data/wet_window.npz').read_bytes()
(s.SET / 'data/wet_window.npz').write_bytes(raw + b'x')
check(rejects(lambda: s.SIM.hold('4-shots'), s.Refused, 'the data of this scene changed after it was chosen'), '3. a changed extra file in set/ stops the scene')
(s.SET / 'data/wet_window.npz').write_bytes(raw)
(s.SET / 'data/NOTES.md').write_text('other notes\n')
check(rejects(lambda: s.SIM.gate([], {}), s.Refused), '3. changed notes stop the farm')
s.SIM.install(choice)
check(s.SIM.hold('4-shots') is None and s.SIM.gate([], {}) is None, '3. put back, the scene goes on')

# a kept input of a stage that lost the chosen data (journalled damaged before the hold came first, or damaged since)
snap = run / 'stage/.4-shots.input'
shutil.copytree(s.SET, snap)
(snap / 'data/events.jsonl').write_bytes(b'damaged\n')
(snap / 'data/wet_window.npz').write_bytes(b'damaged')
s.reset_set('4-shots')
check(simlane.pinmap(s.SET) == choice['pin'] == simlane.pinmap(snap) and s.SIM.hold('4-shots') is None
      and (run / 'data/damaged-4-shots/data/events.jsonl').read_bytes() == b'damaged\n' and 'did not hold the chosen data' in (run / 'sched.log').read_text(),
      '3. a kept stage input that lost the chosen data gets it back from the chosen copy, and the scene goes on')

lock = f.root / 'lock'
shutil.copytree(s.SET, lock)


def eligible():
    e = dict(valid=True, name='lock_S1a', dir=str(lock))
    s.SIM.eligible(e, dict(rules=dict.fromkeys(simlane.RULES, True), data=dict(pin=simlane.pinmap(lock), why=[])))
    return e


check(eligible()['valid'] is True, '3. a lock built from the chosen version is a candidate')
(lock / 'data/wet_window_s1.jsonl').write_text('{}\n')
check(eligible()['valid'] is True, '3. a file more in a lock\'s data folder does not make it another version')
(lock / 'data/wet_window.npz').write_bytes(raw + b'x')
e = eligible()
check(e['valid'] is False and 'another version of the data' in e.get('why', ''), '3. a lock whose extra file changed is no candidate: %s' % e.get('why'))

if bad:
    print('%d FAILED:' % len(bad), *bad, sep='\n  ')
    sys.exit(1)
print('extra files and notes: written with the same bytes, compared between the runs, pinned, carried and held at every gate')
