# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A finishing task of a scene that fails: the print of a caption, and the painting of a design sequence.

The fault as it happened: the director asked that a shot carry a caption; the design session wrote the spec; the
task that prints it over the rendered frames ended with exit 1 after a few seconds. The scene kept its plain
frames, as it must (the film has to come out), and went on to "done". Nobody tried again, the reason was in no log
the record pointed to, and neither the scene's result nor the film said that the caption was gone.

Fake scenes (see _gfx_scene.py): the scheduler of the tree runs for real, the lanes' tasks have stand-ins.
  ok        nothing fails: no second try, no record, no line (the scene is as it was before deliver.py)
  once      the print fails once and works when it is tried again: the clip carries the caption, the result notes
            the second try and why the first failed; through a kill and a restart nothing is handed out twice
  twice     it fails both times: plain frames, and the reason, the task and the shot are in the scene's record, in
            its report, in the last line the scene prints, in the film's last line and in the pool's report
  noretry   finish_retry 0: no second try; the loss is still written and said
  seqonce   the painting of a 2D design sequence fails once: the same place tries it again, the sequence is delivered

    python deliver_print.py TREE        exit 0 = pass
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

from _gfx_runs import INFO, SAYS, WHOLE, rd, root, scene, tree, twins

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import deliver

ON = dict(WHOLE, design='onpicture')
VOTES = {'gk_S2_%d_%d' % (v, j) for v in (0, 1) for j in (0, 1)}
LANE = ('gfx_', 'gfxp_', 'gk_', 'need_', 'ppl_', 'arc_', 'design')
ask = dict(cfg=ON, shots=dict(S2=dict(info=INFO)))
LOST = 'shot S2 goes out without the graphics it was asked to carry ("%s")' % SAYS
WORDS = 'the shot has no camera the spec can follow (stand-in)'      # what the stand-in's print says before it ends with exit 1


def lane(s):
    got = {n for n in s.names() if n.startswith(LANE)}
    return got - twins(s.names())


def told(s):
    return rd(s.run / 'film' / 'delivery.json')


def last(s):
    """The last line the scheduler printed (the stand-in adds its RESULT line after it), and the last of its log."""
    lines = [x for x in s.out.splitlines() if x.strip()]
    at = max(i for i, x in enumerate(lines) if x.startswith('RESULT '))
    return lines[at - 1], (s.run / 'sched.log').read_text().splitlines()[-1]


def report(s):
    p = subprocess.run([sys.executable, '-B', str(tree / 'report.py'), str(s.run)], capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stdout[-1500:] + p.stderr[-1500:]
    return p.stdout.splitlines(), rd(s.run / 'report.json')


def farm_of(s, n=24):
    return [os.path.realpath(p) for p in sorted((s.run / 'farm/out').glob('*.png'))][:n]


# ---------------------------------------------------------------- ok: nothing fails
k = scene('ok', ask)
assert lane(k) == {'gfx_S2', 'gfxp_S2'} | VOTES and k.rec()['design']['shots']['S2']['state'] == 'kept', sorted(lane(k))
assert told(k) is None and 'LACKS' not in k.out and 'delivery:' not in k.out and 'print_task' not in k.rec()['design']['shots']['S2']
lines, rep = report(k)
assert 'delivery' not in rep and not [x for x in lines if 'LACKS' in x or 'second try' in x], lines[:4]
print('ok: %d lane tasks, no record, no line' % len(lane(k)), flush=True)

# ---------------------------------------------------------------- once: the second try works
play = {'gfxp_S2': 'fail', 'gfxp_S2r': 'ok'}
k = scene('once', dict(ask, play=play), kill='before_7-film')      # ... and the scheduler dies just before it writes down the clip
assert 'KILL before 7-film.json' in k.out
k = scene('once', dict(ask, play=play))
assert lane(k) == {'gfx_S2', 'gfxp_S2', 'gfxp_S2r'} | VOTES, sorted(lane(k))
assert [b['name'] for b in rd(k.run / 'standin.json') if b['name'].startswith('gfxp_')] == ['gfxp_S2', 'gfxp_S2r'], 'a print was handed out twice'
e = k.rec()['design']['shots']['S2']
assert e['state'] == 'kept' and e['print']['task'] == 'gfxp_S2r' and e['votes']['understands']['graphics'] == 4, e
frames = k.run / 's/gfxp_S2r/work/out/frames'
plain = farm_of(k)
want = plain[:12] + [str((frames / ('%04d.png' % (2000 + f))).resolve()) for f in range(1, 13)]
assert len(plain) == 24 and k.seq() == want, 'the clip does not carry the frames of the second try'
assert (frames / '2005.png').read_bytes() != (k.run / 'farm/out/2005.png').read_bytes(), 'the printed frames carry nothing'
a, b = k.task('gfxp_S2'), k.task('gfxp_S2r')
assert all(a[x] == b[x] for x in ('cmd', 'ro', 'ngpu', 'kind')) and 1 <= b['minutes'] <= a['minutes'] and rd(k.run / 's/gfxp_S2r/attachments.json') == rd(k.run / 's/gfxp_S2/attachments.json')
d = told(k)
row = d['tasks']['gfxp_S2']
assert d['lacks'] == {} and d['retry'] == dict(allowed=1, made=1) and row['state'] == 'repaired' and row['counts'] == 'gfxp_S2r' and row['shot'] == 'S2', d
first = row['tries'][0]
assert first['rc'] == 1 and WORDS in first['said'] and first['log'].startswith('s/gfxp_S2/attempt-') and first['log'].endswith('/out/print.log'), first
assert (k.run / first['log']).is_file() and not (k.run / 's/gfxp_S2/work/out/print.log').exists()      # where the reason is, and where it was looked for before
assert 'LACKS' not in k.out
lines, rep = report(k)
assert lines[0].startswith('repaired by a second try: the print of the graphics of shot S2 (gfxp_S2r; first try: exit 1: ') and WORDS in lines[0], lines[:3]
assert rep['delivery']['tasks']['gfxp_S2']['counts'] == 'gfxp_S2r'
once = k
print('once:', lines[0][:260], flush=True)

# ---------------------------------------------------------------- twice: plain frames, and everybody is told
k = scene('twice', dict(ask, play={'gfxp_S2': 'fail'}))
assert lane(k) == {'gfx_S2', 'gfxp_S2', 'gfxp_S2r'}, sorted(lane(k))
e = k.rec()['design']['shots']['S2']
assert e['state'] == 'plain' and e['print_task'] == 'gfxp_S2r' and e['why'].startswith('the graphics were not printed: exit 1 after '), e
assert WORDS in e['why'] and '; tried again as gfxp_S2r: exit 1 after ' in e['why'] and '(see s/gfxp_S2r/attempt-' in e['why'], e['why']
assert k.seq() == farm_of(k) and rd(k.run / 'lanes/kept.json') == {}
d = told(k)
assert list(d['lacks']) == ['graphics S2'] and d['lacks']['graphics S2'] == dict(what=LOST, why=e['why'][:900], shot='S2', task='gfxp_S2r'), d['lacks']
row = d['tasks']['gfxp_S2']
assert row['state'] == 'failed' and row['counts'] is None and row['shot'] == 'S2' and [t['task'] for t in row['tries']] == ['gfxp_S2', 'gfxp_S2r'], row
assert all(t['rc'] == 1 and WORDS in t['said'] and (k.run / t['log']).is_file() for t in row['tries']) and d['retry'] == dict(allowed=1, made=1), row
line, logged = last(k)
head = 'THIS SCENE LACKS 1 THING IT WAS ASKED TO CARRY: (1) ' + LOST + ' [the graphics were not printed: exit 1 after '
assert head in line and WORDS in line and line.endswith('See %s' % (k.run / 'film' / 'delivery.json')) and logged == line, line
lines, rep = report(k)
assert lines[0] == 'LACKS 1 THING IT WAS ASKED TO CARRY:' and lines[1].startswith('  - ' + LOST + ' [the graphics were not printed: exit 1') and \
    lines[1].endswith('(task gfxp_S2r)'), lines[:3]
assert rep['delivery']['lacks']['graphics S2']['shot'] == 'S2' and rep['delivery']['tasks']['gfxp_S2']['state'] == 'failed'
print('twice:', line[line.index('THIS SCENE'):][:420], flush=True)
# started again: nothing is handed out, the record is the same, and the scene says it again
before, tasks = told(k), k.tasks()
k = scene('twice', dict(ask, play={'gfxp_S2': 'fail'}))
assert k.tasks() == tasks and {x: v for x, v in told(k).items() if x != 'at'} == {x: v for x, v in before.items() if x != 'at'} and head in last(k)[0]
twice = k
# the film that is cut from this scene says it in its own last line, and keeps it in its own record
said = []
film = root / 'film_of_both'
assert deliver.last(0, lambda *x: said.append(' '.join(str(y) for y in x)), where=film, scenes=[once.run, twice.run], what='film') == 0
assert len(said) == 1 and said[0].startswith('THIS FILM LACKS 1 THING IT WAS ASKED TO CARRY: (1) scene twice: ' + LOST), said
assert list(rd(film / 'delivery.json')['scenes']) == ['twice']
# ... and the report of the pool names it, run by run
(root / 'runs.txt').write_text('once\ntwice\n')
p = subprocess.run([sys.executable, '-B', str(tree / 'poolreport.py'), str(root)], capture_output=True, text=True, timeout=300)
named = [x for x in p.stdout.splitlines() if x.startswith('LACKS ')]
assert p.returncode == 0 and named == ['LACKS twice: ' + LOST], (named, p.stderr[-1500:])
runs = {r['run']: r for r in rd(root / 'pool_report.json')['runs']}
assert runs['twice']['lacks'] == [LOST] and 'lacks' not in runs['once'], runs

# ---------------------------------------------------------------- noretry: the bound at 0
k = scene('noretry', dict(ask, cfg=dict(ON, finish_retry=0), play={'gfxp_S2': 'fail'}))
assert lane(k) == {'gfx_S2', 'gfxp_S2'}, sorted(lane(k))
e = k.rec()['design']['shots']['S2']
assert e['state'] == 'plain' and WORDS in e['why'] and e['why'].endswith('; not tried again: finish_retry is 0 (see %s)' % told(k)['tasks']['gfxp_S2']['tries'][0]['log']), e['why']
d = told(k)
assert d['retry'] == dict(allowed=0, made=0) and d['tasks']['gfxp_S2']['second_try'] == 'none: finish_retry is 0' and d['lacks']['graphics S2']['task'] == 'gfxp_S2', d
assert 'THIS SCENE LACKS 1 THING IT WAS ASKED TO CARRY: (1) ' + LOST in last(k)[0]
print('noretry:', e['why'][:300], flush=True)

# ---------------------------------------------------------------- seqonce: another task kind through the same place
SEQ = dict(WHOLE, design='full', design_seq=True, mode='solo', solo_role='GRAPHIC_SEQ.md',
           design_info=[dict(form='sequence', says='how the relay passes the signal on', source='director')])
play = {'design_frames': 'fail', 'design_framesr': 'ok'}
q = scene('seqonce', dict(cfg=SEQ, play=play))
assert q.res['stages'] == ['1-design', '6-farm', '7-film'] and q.tasks() == {'design', 'design_frames', 'design_framesr'}, (q.res, sorted(q.tasks()))
assert len(q.seq()) == 18 and all(Path(x).parent == (q.run / 'farm/out').resolve() for x in q.seq())
d = told(q)
assert rd(q.run / 'stage/7-film.json')['sound']['ok'] and d['retry']['made'] == 1, d
row = d['tasks']['design_frames']
assert d['lacks'] == {} and row['state'] == 'repaired' and row['counts'] == 'design_framesr' and row['what'] == 'the painting of the design sequence', d
assert row['tries'][0]['rc'] == 1 and 'LACKS' not in q.out, row
again = scene('seqonce', dict(cfg=SEQ, play=play))
assert again.tasks() == q.tasks() and again.res['stages'] == q.res['stages'] and told(again)['tasks'] == d['tasks']

shutil.rmtree(root, ignore_errors=True)
print('deliver_print ok: no fault, a print that fails once (through a kill and a restart), twice, without a second try; a painting that fails once')
