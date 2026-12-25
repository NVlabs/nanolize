# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""`qc_act` off is the scene as it was: a whole stand-in scene (_scene.py) without the key, with "off", and with
"act" beside `qc: false`.

The three scenes get the same stand-ins (_qcact_plug.py: a contract whose shots list planned moments, a reel in
every lock, a farm whose frames differ), so everything the package could act on is there.

  no key, "off"            the same tasks with the same commands and prompts, the same stage records, the same
                           contract handed on; no task of the package, no stage 6b-qc, no RUN/qcact, no ledger, no
                           word of it in the prompt of any session
  "act" and `qc: false`    there is no quality check, so there is nothing to read: the same again, less the one task
                           `qc_scene` and its note under `qc` in the record of the film stage

(That a tree with the package and no key hands out what the tree before it handed out is compared once, tree
against tree: see the hand-over of the package.)
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401
import lib  # noqa: E402

root = Path(tempfile.mkdtemp(prefix='qcact_off-'))
OWN = ('qc_early', 'qc_again', 'qc_scene2')


# What differs from one run of the same scene to the next: when a stage or a task ran, the name of its attempt, and the
# fingerprint of a session's question, which covers the paths of its read-only mounts (they lie in the run's folder)
# and the bytes of every file the session was given (a few of those texts name the run's folder or a time). What
# that fingerprint is made of is compared piece by piece instead: the command, the mounts and the prompt (tasks),
# and the files given (given()).
VOLATILE = ('_start', '_end', 'start', 'end', 'generation', 'wall_min', 'question')
if c2vtree.has('take.py', tree):                       # a long take's record of its election holds what differs from run to run: its fingerprints
    VOLATILE += ('receipt', 'election')               # are compared through what they are made of, as the tasks' are
TEXT = ('.json', '.jsonl', '.md', '.txt', '.py', '.csv')


def clean(obj, r):
    """A record without what differs from one run of the same scene to the next: times, attempt names, the run's folder."""
    if isinstance(obj, dict):
        return {k: clean(v, r) for k, v in obj.items()
                if k not in VOLATILE and not (k.endswith('_s') and isinstance(v, (int, float)))}       # `build_s`, `render_s`: seconds measured
    if isinstance(obj, list):
        return [clean(v, r) for v in obj]
    if isinstance(obj, float) and obj > 1e9:
        return 'a time'
    return re.sub(r'attempt-[A-Za-z0-9_]{8}', 'attempt-X', obj.replace(str(r), 'RUN')) if isinstance(obj, str) else obj


def text(p, r):
    if p.suffix == '.json':
        try:
            return clean(json.loads(p.read_text()), r)
        except ValueError:
            pass
    return p.read_text(errors='replace').replace(str(r), 'RUN')


def given(ra, rb, less=()):
    """What the sessions of two runs of the same scene were given: the same sessions with files of the same names, and
    every text among them the same text (less times and the run's folder). Returns (sessions, texts, texts that are
    the same only without the times and the run's folder, {suffix: other files that are not the same bytes})."""
    att = lambda r: {d.name: {rel: d / 'inputs' / rel for rel in lib.read_json(d / 'attachments.json')}     # noqa: E731
                     for d in sorted((r / 's').iterdir()) if (d / 'attachments.json').exists() and (r / 'tasks' / (d.name + '.json')).exists()}
    a, b = att(ra), att(rb)
    for n in less:
        a.pop(n, None)
    assert set(a) == set(b), sorted(set(a) ^ set(b))
    other, texts, loose = {}, 0, 0
    for name in sorted(a):
        assert set(a[name]) == set(b[name]), (name, sorted(set(a[name]) ^ set(b[name])))
        for rel, p in sorted(a[name].items()):
            q = b[name][rel]
            same = p.read_bytes() == q.read_bytes()
            if p.suffix in TEXT:
                texts += 1
                loose += not same
                x, y = text(p, ra), text(q, rb)
                assert x == y, (name, rel, differ(x, y) if not isinstance(x, str) else [ln for ln in zip(x.splitlines(), y.splitlines()) if ln[0] != ln[1]][:5])
            elif not same:
                other[p.suffix] = other.get(p.suffix, 0) + 1
    return len(a), texts, loose, other


def leaves(obj, path=''):
    if isinstance(obj, dict):
        for k in sorted(obj):
            yield from leaves(obj[k], path + '/' + str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from leaves(v, path + '/%d' % i)
    else:
        yield path, obj


def differ(a, b):
    """The places where two records differ (the first twelve)."""
    la, lb = dict(leaves(a)), dict(leaves(b))
    return [(k, la.get(k, '(none)'), lb.get(k, '(none)')) for k in sorted(set(la) | set(lb)) if la.get(k, '(none)') != lb.get(k, '(none)')][:12]


def scene(tag, config):
    r = root / tag
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_qcact_plug.py'))
    for k in ('KILL', 'QCACT_LATE', 'SIZE', 'CONFIG'):
        env.pop(k, None)
    if c2vtree.has('take.py', tree):                   # a tree with the long take: the shots are long takes, so that their locks have a reel
        config = dict(config or {}, take_from=12)
    if config:
        env['CONFIG'] = json.dumps(config)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(r)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=700)
    tasks = {}
    for j in sorted((r / 'tasks').glob('*.json')):
        q, d = lib.read_json(j), r / 's' / j.stem
        prompt = (d / 'PROMPT.md').read_bytes() if (d / 'PROMPT.md').exists() else None
        tasks[j.stem] = clean(dict(kind=q.get('kind'), ngpu=q.get('ngpu'), cmd=q.get('cmd'), ro=q.get('ro'), minutes=q.get('minutes'),
                                   prompt=hashlib.sha256(prompt).hexdigest() if prompt is not None else None), r)
        assert prompt is None or (b'Sudden changes that are planned' not in prompt and b'qc_act' not in prompt), 'off: no session reads a word of the package (%s)' % j.stem
    stages = {q.stem: clean(lib.read_json(q), r) for q in sorted((r / 'stage').glob('*.json'))}
    assert p.returncode == 0 and '7-film' in stages, (tag, p.returncode, sorted(stages), p.stdout[-3000:])
    assert '6b-qc' not in stages and not (r / 'qcact').exists() and not (r / 'findings.json').exists() and not (r / 'repair').exists(), (tag, sorted(stages))
    assert not [n for n in tasks if n in OWN or n.startswith('qcj_')] and not list((r / 'farm').glob('qc-before*')), tag
    assert 'act' not in (stages['7-film'].get('qc') or {}), stages['7-film'].get('qc')
    return r, tasks, stages, clean(lib.read_json(r / 'hand' / 'contracts.json'), r), p.stdout


r0, tasks0, stages0, con0, out0 = scene('nokey', None)
assert stages0['7-film']['qc']['state'] == 'done' and stages0['7-film']['qc']['review'] == 4, stages0['7-film']['qc']      # the check is noted, as it always was, and nobody reads it
r1, tasks1, stages1, con1, out1 = scene('off', dict(qc_act='off'))
assert tasks1 == tasks0, differ(tasks1, tasks0)
assert stages1 == stages0, differ(stages1, stages0)
assert con1 == con0
n, texts, loose, other = given(r0, r1)
print('no key and "off": the same %d tasks (kind, GPUs, command, mounts, minutes, prompt) and the same %d stage records' % (len(tasks0), len(stages0)))
print('   %d sessions were given files of the same names, the %d texts among them the same (%d of them only once times and the run\'s folder are '
      'taken out); other files that are not the same bytes from run to run: %s' % (n, texts, loose, ', '.join('%d %s' % (v, k) for k, v in sorted(other.items())) or 'none'))

r2, tasks2, stages2, con2, out2 = scene('noqc', dict(qc_act='act', qc=False))
assert 'qc_scene' not in tasks2 and 'qc' not in stages2['7-film'] and not (r2 / 'qc').exists(), 'no check at all with `qc: false`'
assert tasks2 == {k: v for k, v in tasks0.items() if k != 'qc_scene'}, differ(tasks2, {k: v for k, v in tasks0.items() if k != 'qc_scene'})
less = lambda st: {k: ({x: y for x, y in v.items() if x != 'qc'} if k == '7-film' else v) for k, v in st.items()}     # noqa: E731
assert less(stages2) == less(stages0), differ(less(stages2), less(stages0))
assert con2 == con0
given(r0, r2, less=('qc_scene',))
print('"act" with `qc: false`: no check, nothing read; the same tasks less qc_scene, the same stage records less its note, the same files given')
print('PASS')
