# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A whole stand-in scene with `real_check: "notes"`: what is asked, what is counted, and where the findings arrive.

The scene of _scene.py (two shots, three candidates each, a fix, a look pass) is made on a CPU with the small pack of
tests/data/real as its reference pack and the stand-ins of _real_scene.py: the judges of the check answer as that
file says (two of three pick out ours, the third takes all four for photographs; in a control the first picks one;
three judges name three things), the measure is the real kit/photostats.py on the stand-in frames. Shown:
  the index      asked once, in four questions, before the lead; twenty-four photographs among twenty-six
                 pictures; the photographs measured once (REFERENCE.json)
  the checks     the set view of each shot, every version at its lock, an accepted fix, the finish; every seat was
                 sent exactly the pictures that were drawn for it, a line-up holds exactly one of ours at the letter
                 written down and a control none, all pictures of a question have one size
  the counts     the rate (2 of 3) and the controls (1 of 3) of every check and of the table, the judge calls
  the findings   reach the notes of each package (RUN/notes/<package>.md, read by round 2), the shot authors
                 (~/work/realcheck/<shot>.md), REVIEW.md of the fix session; the roles are told, their sessions see
                 the folder; the stage records and RUN/reports/real.json hold them; the record of an election gains
                 no key; the items have the shape of the run's ledger; `python3 realcheck.py RUN` asks nobody
  by the ledger  the same scene once more with a stand-in for a ledger of findings that acts (closure.py with
                 `closure: "act"`): what gave each elected version away is in the ledger, open, before its fix
                 session is written; REVIEW.md gains no section and the fix role is not told of one; what the set
                 views showed went to the builders and authors as before and is not in the ledger
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence  # noqa: E402
import realcheck  # noqa: E402
import _real as R  # noqa: E402

base = Path(tempfile.mkdtemp(prefix='real_scene-'))
run = base / 'notes'
rc, out = R.scene(tree, run, dict(real_check='notes'))
R.ended(run, rc, out)
journal, log = R.tasks(run), (run / 'sched.log').read_text()
said = [x.split('] ', 1)[1] for x in log.splitlines() if '] real check:' in x]
print('\n'.join(said), flush=True)
assert not [x for x in said if 'left out' in x], 'something of the check failed and was left out'
assert not list((run / 's').glob('*.old*')), 'a session was made twice'

# ---------------------------------------------------------------- the index and the photographs' numbers
index = R.read(run / 'real' / 'index.json')
IX = ['zr_ix_00', 'zr_ix_01', 'zr_ix_02', 'zr_ix_03']
assert sorted(n for n in journal if n.startswith('zr_ix_')) == IX and (index['source'], index['asked'], index['answered']) == ('judges', 4, 4), index
assert len(index['pictures']) == 26 and sorted(n for n, e in index['pictures'].items() if e['photo']) == R.PHOTOS
assert R.read(run / 'real' / 'pub' / 'REAL.json') == index and sum('index of the reference pictures (judges): 24 photographs among 26 pictures' in x for x in said) == 1
lead = min(t['born'] for n, t in journal.items() if not n.startswith('zr_') and R.read(run / 'stage' / '0-ref.json')['_end'] <= t['born'])
assert max(journal[n]['born'] for n in IX) <= lead, 'the index was asked after the lead had begun'
ref = R.read(run / 'real' / 'pub' / 'REFERENCE.json')
assert ref['n'] == 24 and ref['names'] == R.PHOTOS and not ref['left_out'] and R.read(run / 'q' / 'done' / 'zr_ref.json')['rc'] == 0, (ref['n'], ref['left_out'])

# ---------------------------------------------------------------- the checks: which, and what every seat was sent
checks = R.checks(run)
sh, fx, fin = R.stage(run, '4-shots'), R.stage(run, '5-fix'), R.stage(run, '5b-look')
winners = {sid: r['winner'] for sid, r in sh['shots'].items()}
fixed = sorted(sid for sid, f in fx['shots'].items() if f.get('fixed'))
by = {s: sorted(k for k in checks if k.startswith(s + '_')) for s in ('look', 'lock', 'fix', 'finish')}
assert by['look'] == ['look_S1', 'look_S2'] and by['finish'] == ['finish_S1', 'finish_S2'] and by['fix'] == ['fix_' + s for s in fixed] and fixed, by
assert len(by['lock']) == 6 and all('lock_' + w in by['lock'] for w in winners.values()) and sum(len(v) for v in by.values()) == len(checks), by
ABCD, seats = ['A.jpg', 'B.jpg', 'C.jpg', 'D.jpg'], len(IX)
for key, (plan, drawn) in sorted(checks.items()):
    stage, cuts = key.split('_')[0], len(plan['crops'])
    assert (run / 'real' / ('set' if stage == 'look' else 'shots') / key / 'plan.json').is_file() and plan['tells'] == (stage != 'fix'), (key, plan['tells'])
    assert cuts == dict(look=3, lock=1, fix=1).get(stage, cuts) and 1 <= cuts <= 4, (key, [c['k'] for c in plan['crops']])
    groups = {g['crop']: g for g in drawn['groups']}
    assert len(groups) == cuts and all(len(g.get('refs') or []) == 4 and set(r['name'] for r in g['refs']) <= set(R.PHOTOS) for g in groups.values()), (key, drawn['groups'])
    assert len([g for g in groups.values() if g.get('control')]) == 1
    kinds = {k: sorted(t['name'] for t in drawn['tasks'] if t['kind'] == k) for k in ('lineup', 'tells', 'control')}
    assert [len(kinds[k]) for k in ('lineup', 'tells', 'control')] == [3 * cuts, 3 * cuts if plan['tells'] else 0, 3], (key, kinds)
    sort = R.read(run / 'real' / ('set' if stage == 'look' else 'shots') / key / 'sort.json')
    seats += 1 + len(drawn['tasks'])
    for t in [sort] + drawn['tasks']:
        d, names = run / 's' / t['name'], [n for _, n in t['pictures']]
        assert t['name'] in journal and R.read(run / 'q' / 'done' / (t['name'] + '.json'))['rc'] == 0, t['name']
        sent = R.read(d / 'attachments.json')
        assert list(sent) == names + ['schema.json'] and all(sent[n] == evidence.digest(Path(src)) for src, n in t['pictures']), 'a seat was sent other pictures than were drawn: ' + t['name']
        assert (d / 'PROMPT.md').read_text() == t['prompt'] and '@' not in t['prompt'] and journal[t['name']].get('images') == names, t['name']
        sizes = {realcheck.picture_size(d / 'inputs' / n) for n in names}
        if t is sort:
            assert names == ['P%d.jpg' % (i + 1) for i in range(cuts)]
            continue
        g, files = groups[t['crop']], [Path(p).name for p, _ in t['pictures']]
        ours = t['crop'] + '_ours.jpg'
        assert sizes == {(g['side'], g['side'])}, 'the pictures of one question differ in size: %s %s' % (t['name'], sizes)
        if t['kind'] == 'lineup':
            assert names == ABCD and files.count(ours) == 1 and files.index(ours) == 'ABCD'.index(g['ours']), 'not exactly one of ours at its letter: %s %s' % (t['name'], files)
        elif t['kind'] == 'control':
            assert names == ABCD and ours not in files and len(set(files)) == 4, 'a control with a picture of ours: %s %s' % (t['name'], files)
        else:
            assert names == ['OURS.jpg', 'REF1.jpg', 'REF2.jpg', 'REF3.jpg'] and files[0] == ours and ours not in files[1:]
            assert ('quick preview' in t['prompt']) == (stage == 'look')
assert sorted(R.judges(journal)) == sorted(IX + [t['name'] for k, (p, dr) in checks.items() for t in dr['tasks']] + ['zr_%s_s' % k for k in checks])
assert seats == len(R.judges(journal))

# ---------------------------------------------------------------- what was counted
table = R.read(run / 'reports' / 'real.json')
tot = table['totals']
assert table['mode'] == 'notes' and sorted(table['checks']) == sorted(checks) and table['index'] == dict(source='judges', pictures=26, photographs=24, asked=4, answered=4)
for key, o in sorted(table['checks'].items()):
    plan = checks[key][0]
    cuts = len(plan['crops'])
    assert o == R.read(run / 'real' / ('set' if o['stage'] == 'look' else 'shots') / key / 'out.json') and o['complete'], key
    assert o['lineup'] == dict(asked=3 * cuts, answered=3 * cuts, found=2 * cuts, wrong=0, none=cuts) and o['rate'] == .667 and o['control'] == dict(asked=3, answered=3, picked=1, none=2), (key, o['lineup'])
    assert o['first_glance'] == dict(shown=cuts, photograph=cuts - 1) and o['seats']['void'] == o['seats']['unasked'] == 0, (key, o['first_glance'], o['seats'])
    if plan['tells']:
        assert [(t['kind'], t['seats']) for t in o['tells']] == [('surface', 2 * cuts), ('light', 2 * cuts), ('geometry', cuts)] and o['tells_asked'] == 3 * cuts, (key, o['tells'])
        assert all(t['file'] in R.PHOTOS for t in o['tells'][:2]) and o['tells'][2]['file'] is None and o['passes'] == dict(yes=0, almost=cuts, no=2 * cuts)
    else:
        assert o['tells'] == [] and o['tells_asked'] == 0
    m = o['measure']
    assert m and m['photographs'] == 24 and all(s.endswith('.') and 'photographs' in s for s in m['sentences'] + m['together']), (key, m)
assert tot['rate'] == .667 and tot['control_rate'] == .333 and tot['index_questions'] == 4 and tot['judge_calls'] == seats == tot['seats']['answered'] + 4 + len(checks), tot
measured = sorted(n for n in journal if n.startswith('zr_m_'))
assert measured == sorted(['zr_m_look'] + ['zr_m_' + k for k in checks if not k.startswith('look_')]), measured

# ---------------------------------------------------------------- where the findings arrive
look = {sid: table['checks']['look_' + sid] for sid in ('S1', 'S2')}
for pid in ('AA', 'BB', 'CC'):
    note = (run / 'notes' / (pid + '.md')).read_text()
    for sid in ('S1', 'S2'):
        text = realcheck.check_text(look[sid], package=pid)
        assert text.startswith('## Against real photographs: shot %s, frame ' % sid) and note.count(text) == 1 and note.count('## Against real photographs: shot %s,' % sid) == 1, (pid, sid)
        assert '[surface; 2 of 3 judges; cut "%s1"' % pid in text and 'cut "%s1"' % next(p for p in ('AA', 'BB', 'CC') if p != pid) not in text, text
        assert 'The photograph `ref/img/photo_' in text and 'that shows package %s among three real photographs' % pid in text and 'REF' not in text, text
for sid in ('S1', 'S2'):
    whole = (run / 'real' / 'pub' / (sid + '.md')).read_text()
    assert whole == realcheck.check_text(look[sid]) and '6 of 9 judges picked out the render; shown four photographs, 1 of 3 still picked one.' in whole, whole
roles = R.roles(run)
told = {n: r for n, (r, p) in roles.items() if 'hecked against real photographs.**' in p or '**Against real photographs.**' in p}
kinds = {}
for n, r in told.items():
    kinds.setdefault(r, []).append(n)
    assert any(x.endswith(':realcheck') and x.startswith(str(run / 'real' / 'pub')) for x in journal[n].get('ro') or []), 'a session that is told of the folder does not see it: ' + n
print('roles told of the check:', {r: len(v) for r, v in sorted(kinds.items())}, flush=True)
r2 = [n for n, (r, p) in roles.items() if 'is added to\n`~/work/out/notes/' in p]
shot = [n for n, (r, p) in roles.items() if 'is written to `~/work/realcheck/S' in p]
fixs = [n for n, (r, p) in roles.items() if '**Against real photographs.** `~/work/REVIEW.md` may end with a section of that name' in p]
build = [n for n, (r, p) in roles.items() if 'open two or three photographs of the kind of thing you build before you build it' in p]
assert r2 and len(shot) >= 6 and fixs and build and not set(r2) & set(shot) and all('@' not in roles[n][1].split('real photographs.**')[1][:1500] for n in told), (r2, shot, fixs, build)
for n in r2:
    assert any(str(x).endswith('out/notes') for x in journal[n].get('ro') or []), 'round 2 does not see the notes: ' + n
for n in shot:
    sid = roles[n][1].split('is written to `~/work/realcheck/')[1].split('.md')[0]
    assert sid in ('S1', 'S2') and (run / 'real' / 'pub' / (sid + '.md')).is_file(), n
# REVIEW.md of the fix session: the section of the elected version, as it was frozen
for sid, win in sorted(winners.items()):
    section = (run / 'real' / 'shots' / ('lock_' + win) / 'review.md').read_text()
    assert section == realcheck.check_text(table['checks']['lock_' + win]) or section.startswith('## Against real photographs: shot %s (version %s), frame ' % (sid, win)), section[:200]
    review = (run / 'reviews' / (sid + '.md')).read_text()
    assert review.endswith(section) and (run / 's' / (sid + 'fix') / 'inputs' / 'REVIEW.md').read_text() == review and (sid + 'fix') in fixs, (sid, review[-400:])
    assert '[surface; 2 of 3 judges; cut "' in section and 'Measured on the whole frame against the 24 photographs of the pack' in section, section
    assert R.read(run / 'real' / 'shots' / ('lock_' + win) / 'review.json')['strong'] is True

# ---------------------------------------------------------------- the records
lk = R.stage(run, '3-look')
assert sorted(lk['real']['checks']) == by['look'] and lk['real']['mode'] == 'notes' and sorted(sh['real']['checks']) == by['lock'] and sh['real']['checks']['lock_' + winners['S1']]['rate'] == .667
assert sorted(fx['real']['checks']) == sorted(by['lock'] + by['fix']) and sorted(fin['real']['checks']) == sorted(by['lock'] + by['fix'] + by['finish']), (sorted(fx['real']['checks']), sorted(fin['real']['checks']))


def keys(v):
    if isinstance(v, dict):
        for k, x in v.items():
            yield k
            yield from keys(x)
    elif isinstance(v, list):
        for x in v:
            yield from keys(x)


for name, rec in (('3-look', lk), ('4-shots', sh), ('5-fix', fx), ('5b-look', fin)):
    assert 'real' not in set(keys({k: v for k, v in rec.items() if k != 'real'})), 'a record inside stage %s gained a key of the check' % name
real = realcheck.Real(dict(CFG=R.read(run / 'config.json'), RUN=run, REF=R.PACK, NOTES=run / 'notes', ROLES=tree / 'roles', log=print, COLLECT=True))
items = real.notes()
assert len(items) >= 3 * len(winners) + 6 and len({i['id'] for i in items}) == len(items), len(items)
assert all(set(i) == {'id', 'source', 'shot', 'frames', 'text', 'level', 'state', 'by', 'why', 'version', 'at', 'pictures', 'fact'} and i['source'] == 'real' and i['state'] == 'note'
           and i['level'] in ('report', 'address') and i['by'] in ('real_check', 'photostats') and i['shot'] in ('S1', 'S2') for i in items), items[:2]
assert sorted(table['notes']) == sorted(['look_%s:notes:%s' % (s, p) for s in ('S1', 'S2') for p in ('AA', 'BB', 'CC')] + ['look_S1:shot', 'look_S2:shot']
                                        + ['lock_%s:review' % w for w in winners.values()]), table['notes']

# ---------------------------------------------------------------- the collector: asks nobody, changes nothing that is complete
before = (run / 'reports' / 'real.json').read_bytes()
p = subprocess.run([sys.executable, '-B', str(c2vtree.find('realcheck.py', tree)), str(run)], capture_output=True, text=True, timeout=300)
assert p.returncode == 0 and json.loads(p.stdout[p.stdout.index('{'):]) == tot, (p.returncode, p.stdout[-600:], p.stderr[-600:])
assert (run / 'reports' / 'real.json').read_bytes() == before and R.tasks(run).keys() == journal.keys(), 'the collector changed a complete table or asked somebody'
# ---------------------------------------------------------------- the same scene in a harness whose ledger of findings acts
led = base / 'ledger'
rc, out = R.scene(tree, led, dict(real_check='notes'), ledger='act')
R.ended(led, rc, out)
rows, j2, roles2 = R.read(led / 'ledger_standin.json'), R.tasks(led), R.roles(led)
winners2 = {sid: r['winner'] for sid, r in R.stage(led, '4-shots')['shots'].items()}
log2 = [x.split('] ', 1)[1] for x in (led / 'sched.log').read_text().splitlines() if '] real check:' in x]
assert winners2 == winners and R.picks(led) == R.picks(run), 'the scene chose otherwise'
assert sum('is in the ledger of findings (closure "act")' in x for x in log2) == 1 and not [x for x in log2 if 'left out' in x], log2
for sid, win in sorted(winners2.items()):
    mine = {k: v for k, v in rows.items() if v['shot'] == sid and v['version'] == win}
    fix = j2[sid + 'fix']
    assert len(mine) >= 3 and all(v['state'] == 'open' and v['by'] is None and k.startswith('real:%s:lock_%s:' % (sid, win)) for k, v in mine.items()), (sid, mine)
    assert max(v['first'] for v in mine.values()) < fix['born'], 'the findings of %s came into the ledger after its fix session was written' % win
    assert all(Path(f).is_file() for v in mine.values() for f in v.get('pictures') or []) and sum(1 for v in mine.values() if len(v.get('pictures') or []) == 2) >= 2
    review = (led / 'reviews' / (sid + '.md')).read_text()
    d = led / 'real' / 'shots' / ('lock_' + win)
    assert 'Against real photographs' not in review and (led / 's' / (sid + 'fix') / 'inputs' / 'REVIEW.md').read_text() == review, 'by the ledger and into REVIEW.md as well'
    assert R.read(d / 'review.json')['route'] == 'ledger' and (d / 'review.md').read_text().startswith('## Against real photographs: shot %s (version %s)' % (sid, win))
    assert 'Against real photographs.**' not in roles2[sid + 'fix'][1] and any(x.endswith(':realcheck') for x in fix.get('ro') or []), sid
# what the set views showed: handed to the builders and the authors as in any run, and not put into the ledger
looked = {k: v for k, v in rows.items() if ':look_' in k}
assert not looked and all(v['version'] in winners2.values() and v['state'] == 'open' for v in rows.values()), sorted(rows)
for pid in ('AA', 'BB', 'CC'):
    assert (led / 'notes' / (pid + '.md')).read_text().count('## Against real photographs: shot S1,') == 1
print('real_scene ok: %d judge seats (4 for the index, %d checks: %s), rate %.3f, controls %.3f, %d notes delivered, %d findings in the shape of the ledger, roles told: %s; '
      'by a ledger that acts: %d findings of the elected versions open before the fix sessions, %d of the set views, no section in REVIEW.md'
      % (seats, len(checks), {k: len(v) for k, v in by.items()}, tot['rate'], tot['control_rate'], len(table['notes']), len(items), {r: len(v) for r, v in sorted(kinds.items())},
         len(rows) - len(looked), len(looked)))
