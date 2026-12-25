# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What of a lead's plan is not taken as it was written is said (cuts.py). No session, no Blender: the scheduler is
loaded, and its own hand-over reads plans of a kitchen that are written here.

1. More packages than `max_packages`: the first lead's plan is refused with the names that would be lost and what the
   contract wants of them, and the second lead's text carries that sentence; a second plan that is too long is cut, with
   the names in the stage's record, the log and the pool's alarm. When the second lead leaves nothing usable the first plan is
   taken, cut, and its session is not asked again. A plan inside the limits goes through without a word.
2. The other limits of a plan: a shot that is left out, a length that is changed and the moment that is then behind the end, an
   id that is lost by cutting it to its first letters, a field that cannot be used.
3. The number of packages the lead is asked for follows the limit; at the default the texts are as they were."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from fixture import *  # noqa: E402,F401,F403

write(run / 'config.json', dict(res=[256, 144], max_shots=2, min_shots=1, frames_min=24, frames_max=240, frames_total=400, max_packages=5, take_from=200, view_s=1, plan_review='off'))
s = module()
said = []
s.log = lambda *a: said.append(' '.join(map(str, a)))
NAMES = ('STOVE', 'SINK', 'TABLE', 'WINDOW', 'FLOOR', 'LAMP', 'HERBS')


def plan(folder, names, shots=None, base='def build_base(): pass\n', **con):
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'base.py').write_text(base)
    for name in ('CONTRACT.md', 'SYNOPSIS.md'):
        (out / name).write_text('A kitchen before breakfast.')
    write(out / 'regions.json', [dict(id=n, brief='a part of a kitchen') for n in names])
    write(out / 'contracts.json', dict(dict(hero='LAMP', shots=shots or [dict(id='S1', frames=120, size='wide', must_see=['STOVE', 'HERBS']),
                                                                          dict(id='S2', frames=48, size='close', must_see=['LAMP'])]), **con))
    return out


def stage(resumed=None, **plans):
    """The lead's stage with these plans of `lead` and `lead2`: (what it returned or raised, the text each session got,
    the sessions). Each plan brings a module of its own along. resumed: the questions of the previs tasks of the start before
    this one, whose hand-over is still there: a task that is asked another question stops the run (QuestionChanged)."""
    texts, asked = {}, []
    if resumed is None:
        shutil.rmtree(run / 'hand')
        (run / 'hand').mkdir()
    previs.clear()

    def code_task(name, files, *a, **k):
        previs[name] = {rel: Path(p).read_bytes() for p, rel in files}
        assert resumed is None or resumed[name] == previs[name], 'a resumed run asks %s another question' % name
        return run / 's' / name

    def session(name, text, role, files=(), **kw):
        assert texts.setdefault(name, text) == text, 'the session of %s would be asked another question' % name
        return run / 's' / name
    s.session, s.prod, s.wait = session, lambda name, *a, **k: asked.append(name), lambda names: {n: dict(rc=0) for n in names}
    s.evidence.admit = lambda d, inspect=None: True
    s.code_task = code_task
    s.set_report = lambda d, *a, **k: dict(rep=None if d.name in unbuilt else dict(base=1))
    s.daily = lambda *a, **k: None
    for name, (names, kw) in plans.items():
        shutil.rmtree(run / 's' / name, ignore_errors=True)
        plan(run / 's' / name / 'work/out', names, **kw)
        (run / 's' / name / 'work/out' / ('shapes_%s.py' % name)).write_text('WIDE = 1\n')
    said.clear()
    (run / 'alarm.log').unlink(missing_ok=True)
    try:
        return s.stage_lead(), texts, asked
    except (RuntimeError, s.Refused) as e:
        return e, texts, asked


def alarm():
    return (run / 'alarm.log').read_text() if (run / 'alarm.log').exists() else ''


kept = lambda: [r['id'] for r in lib.read_json(run / 'hand/regions.json')]
modules = lambda: sorted(p.name for p in (run / 'hand').glob('shapes_*.py'))
previs, unbuilt = {}, set()
# ---------------------------------------------------------------- 1. packages
res, texts, asked = stage(lead=(NAMES, {}), lead2=(NAMES[:4] + ('LAMP',), {}))
first = res['tries'][0]['missing']
assert first and 'has 7 packages and this run builds 5 at most' in first and 'LAMP, HERBS would be left out' in first, res
assert 'LAMP is the hero' in first and 'LAMP must be seen in S2' in first and 'HERBS must be seen in S1' in first, first
assert sorted(texts) == ['lead', 'lead2'] and first in texts['lead2'] and texts['lead2'].startswith(texts['lead']) and 'second try' in texts['lead2'], texts['lead2'][-900:]
assert res['session'] == 'lead2' and res['note'] == {} and kept() == ['STOVE', 'SINK', 'TABLE', 'WINDOW', 'LAMP'] and not alarm(), (res, alarm())
print('the second lead is told:', first, flush=True)
res, texts, asked = stage(lead=(NAMES, {}), lead2=(NAMES[:6], {}))      # the second list is too long as well: cut, and said
assert res['session'] == 'lead2' and kept() == list(NAMES[:5]) and 'LAMP are left out' in res['note']['cut'][0], res['note']
assert ' run CUT run: regions.json has 6 packages' in alarm() and any('not taken as it was written' in x and 'LAMP' in x for x in said), (alarm(), said)
res, texts, asked = stage(lead=(NAMES, {}), lead2=(NAMES[:5], dict(base='def build_base(:\n')))      # the second lead left nothing usable
assert res['session'] == 'lead' and kept() == list(NAMES[:5]) and 'LAMP, HERBS are left out' in res['note']['cut'][0] and 'CUT' in alarm(), res
assert sorted(texts) == ['lead', 'lead2'] and [t['name'] for t in res['tries']] == ['lead', 'lead2', 'lead'], (sorted(texts), res['tries'])
unbuilt.add('previs_lead2')                         # the second lead's set does not build: the first plan is taken, with its own modules alone
res, texts, asked = stage(lead=(NAMES, {}), lead2=(NAMES[:5], {}))
assert res['session'] == 'lead' and sorted(previs) == ['previs_lead', 'previs_lead2'] and modules() == ['shapes_lead.py'], (res, modules())
again = stage(dict(previs), lead=(NAMES, {}), lead2=(NAMES[:5], {}))[0]      # ... and a restart at that point asks nothing else
assert again['session'] == 'lead' and modules() == ['shapes_lead.py'], (again, modules())
unbuilt.add('previs_lead')                          # nothing builds, and the second lead asked for a shot no farm can name: the scene waits with that
end, texts, asked = stage(lead=(NAMES, {}), lead2=(NAMES[:5], dict(shots=[dict(id='S1', frames=1200, size='wide')])))
assert isinstance(end, s.Refused) and '1200' in str(end), repr(end)
unbuilt.clear()
res, texts, asked = stage(lead=(NAMES[:5], dict(hero='STOVE')), lead2=(NAMES, {}))
assert res['session'] == 'lead' and res['note'] == {} and asked == ['lead'] and not alarm() and not any('written' in x for x in said), (res, said)
end, texts, asked = stage(lead=(NAMES[:5], dict(base='(')), lead2=(NAMES[:5], dict(base='(')))
assert isinstance(end, RuntimeError) and asked == ['lead', 'lead2'] and "lead2: {'base': False" in str(end), end

# ---------------------------------------------------------------- 2. the other limits
shots = [dict(id='S1', frames=300, size='wide', lens_mm=5000, protect=['camera.lens', 'the light'], events=[dict(frame=100, what='the milk boils'), dict(frame=280, what='the lid falls')]),
         dict(id='S2', frames=120, size='extreme close', camera_zone=[[0, 0, 0]]), dict(id='S3', frames=60, size='close'), dict(id='SHOT-1', frames=60), dict(id='SHOT-1b', frames=60)]
note, many = {}, plan(root / 'many', NAMES[:4] + ('LAMPSHADE1', 'LAMPSHADE2'), shots)
rows = lib.read_json(many / 'regions.json')
rows[1]['inventory'] = [dict(thing='cup', count=6), dict(thing='spoon', count='a few'), 'a plate']
write(many / 'regions.json', rows)
assert s.hand_over(many, note) is None, note
con = lib.read_json(run / 'hand/contracts.json')
assert [(x['id'], x['frames']) for x in con['shots']] == [('S1', 240), ('S2', 120)], con['shots']
text = '; '.join(note['cut'])
for want in ("S3 (more than \"max_shots\", 2)", "SHOT (more than", "'SHOT-1b' (its id is that of another shot", 'S1 asked for 300 frames and has 240', 'S1: "lens_mm" 5000 cannot be used',
             'S1: "protect" the light cannot be used', 'S1: 1 of the 2 rows of its "events" left out: a row has a "what" and a "frame" from 1 to 240',
             'S2: "size" \'extreme close\' is not wide, medium or close: taken as medium', 'S2: "camera_zone"',
             "packages left out: 'LAMPSHADE2' (its id is that of 'LAMPSHADE1' once both are cut to 8 letters)", 'package SINK: 2 of the 3 rows of its "inventory" left out'):
    assert want in text, (want, note['cut'])
assert 'shots left out: S3' in alarm() and "packages left out: 'LAMPSHADE2'" in alarm() and 'lens_mm' not in alarm(), alarm()
import notify  # noqa: E402
assert notify.alarm_groups(alarm())[0][0].startswith('CUT run: '), 'the message about it does not name the run'
print('the other limits:', text, flush=True)

# ---------------------------------------------------------------- 3. the lead is asked for what the run can build
assert '`regions.json`: 3 to 5 work packages' in texts['lead'] and '| 3 to 5 builders at the same time' in texts['lead'], texts['lead'][:300]
write(run / 'config.json', dict(res=[256, 144], view_s=1))
s = module()
text = s.scene(planning=True) + s.role('LEAD.md', LEAD_MIN=40)
assert '4. `regions.json`: 10 to 14 work packages, as' in text and '| 2 | 10 to 14 builders at the same time, ' in text and '@NPACK@' not in text
print('plan_cuts ok')
