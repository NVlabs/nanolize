# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A run that was given a reference pack with a README.md tells every session that writes to open that file first
and to read what it names for its part before the cards (sched.py `ref_first`, SCENE.md, roles/LEAD.md). No
session, no Blender: the scheduler is loaded and its texts are read.

1. With `ref` naming a pack that has a README.md: the sentence stands once in the scene's text for a team and for
   a solo session (the text every writing session's prompt begins with), before the list of cards and before the
   line of `must_cards`; the lead's role says the same in place of "all of its files" and asks the lead to name,
   in each package's brief, the files and pictures of the pack its builder should open.
2. Without `ref`, with a pack that has no README.md, and with a pack the research sessions of the run made
   themselves (`RUN/ref`, no key): no text has the sentence, and the lead's role reads as it always did.
3. Every program that starts a writing session of a scene begins its prompt with the scene's text.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
SENT = ('This run has a reference pack at `~/work/ref/`. Open its `README.md` first: it says which of its files and '
        'pictures matter for your part. Read those before the cards and before you write; look at the pictures it names.')
OLD = '**Read the reference pack `~/work/ref/` before anything else** (all of its files; open the photographs).'
PROBE = '''
import json, os, runpy, sys
from pathlib import Path
src, run = Path(sys.argv[1]), Path(sys.argv[2])
os.environ.update(PILOT_FAKE='1', PILOT_FAKE_SLEEP='0', PILOT_NODE_NAME='n1')
sys.path.insert(0, str(src))
sys.argv = [str(src / 'sched.py'), str(run)]
ns = runpy.run_path(str(src / 'sched.py'))
print('PROBE ' + json.dumps(dict(team=ns['scene'](), solo=ns['scene'](False), lead=ns['role']('LEAD.md', LEAD_MIN=ns['CFG']['lead_min']),
                                 first=ns['ref_first'](), mounted=ns['has_ref']())))
'''
tmp = Path(tempfile.mkdtemp(prefix='ref_first-'))
(tmp / 'probe.py').write_text(PROBE)
count = [0]


def pack(name, readme):
    d = tmp / name
    d.mkdir()
    (d / 'FACTS.md').write_text('# facts\n\nThe box is 0.4 m wide.\n')
    if readme:
        (d / 'README.md').write_text('# what is here\n\nFACTS.md: the sizes. Open it before you build.\n')
    return d


def texts(config, own=None):
    count[0] += 1
    run = tmp / ('run%d' % count[0])
    run.mkdir()
    if own:                                         # a pack the run's own research made: RUN/ref
        (run / 'ref').mkdir()
        for p in own.iterdir():
            (run / 'ref' / p.name).write_text(p.read_text())
    (run / 'config.json').write_text(json.dumps(config))
    p = subprocess.run([sys.executable, '-Bu', str(tmp / 'probe.py'), str(tree), str(run)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=300, env=dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1'))
    line = [ln for ln in p.stdout.splitlines() if ln.startswith('PROBE ')]
    assert p.returncode == 0 and len(line) == 1, (config, p.stdout[-3000:])
    return json.loads(line[0][6:])


def flat(t):
    return re.sub(r'\s+', ' ', t)


with_readme, without = pack('with', True), pack('without', False)

# ---- 1. a given pack with a README.md
on = texts(dict(ref=str(with_readme), must_cards=['light.md']))
assert on['first'] is True
for k in ('team', 'solo'):
    t = flat(on[k])
    assert t.count(SENT) == 1, 'the scene text (%s) says it %d times' % (k, t.count(SENT))
    at, cards, must = t.index(SENT), t.index('holds short craft cards'), t.index('For this scene every session reads these before it starts')
    assert at < cards < must, 'the sentence stands after the cards (%s): %d, %d, %d' % (k, at, cards, must)
t = flat(on['lead'])
assert '**%s**' % SENT in t and OLD not in t, 'the lead is not told to open the README.md first'
assert "name in each package's brief the files and the pictures of the pack its builder should open" in t
assert '<!--' not in on['lead'] and '<!--REF' not in on['team'] + on['solo']

# A supplied pack can have an index and its own filenames, with no stage-0 research files.
indexed = tmp / 'indexed'
indexed.mkdir()
(indexed / 'README.md').write_text('Read NOTES.md first.\n')
(indexed / 'NOTES.md').write_text('Measurements.\n')
given = texts(dict(ref=str(indexed)))
assert given['first'] and given['mounted'] and SENT in flat(given['team'])
assert not texts({}, own=indexed)['mounted']

# ---- 2. no key; a pack without a README.md; a pack of the run's own research
plain = texts(dict(must_cards=['light.md']))
bare = texts(dict(ref=str(without), must_cards=['light.md']))
own = texts(dict(must_cards=['light.md']), own=with_readme)
for name, d in (('no pack', plain), ('a pack without README.md', bare), ("the run's own pack", own)):
    assert d['first'] is False, name
    for k in ('team', 'solo', 'lead'):
        assert 'Open its `README.md` first' not in flat(d[k]) and '<!--REF' not in d[k], '%s: the %s text has the sentence' % (name, k)
assert OLD in bare['lead'] and OLD in own['lead'] and OLD not in plain['lead']
assert bare['team'] == own['team'] and bare['lead'] == own['lead'], 'a pack without a README.md changes a text'
assert on['lead'].replace('\n', ' ').count('The story, the shot list, every size and every inventory should come from it') == 1

# ---- 3. every writing session of a scene begins with the scene's text
LATER = ("text += role('HERO.md'",                  # added to a text that begins with it
         "text = ns['role']('REVISE.md'")           # revise.py starts the session with ns['scene']() + text
calls = 0
for p in sorted((p for d in c2vtree.folders() for p in d.glob('*.py')), key=lambda p: p.name):
    for ln in p.read_text().splitlines():
        if not re.search(r"(\bns\['role'\]|(?<![.\w])role)\((take\.solo_role\(|lanes\.PARTS\[|rolefile|'[A-Z0-9_]+\.md')", ln) or ln.lstrip().startswith(('#', 'def ')):
            continue
        if re.search(r"scene('\])?\([^)]*\) \+ (ns\['role'\]|role)\(", ln):
            calls += 1
        else:
            assert any(x in ln for x in LATER), '%s starts a session whose prompt does not begin with the scene text: %s' % (p.name, ln.strip()[:160])
assert "ns['scene']() + text" in c2vtree.find('revise.py').read_text()
assert calls >= 15, calls
print('ref_first: the sentence is in the scene text of a team and of a solo session and in the lead\'s role with a given pack '
      'that has a README.md, and in none without; %d places begin a prompt with the scene text' % calls)
