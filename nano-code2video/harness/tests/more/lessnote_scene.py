# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The round-2 guard in a whole stand-in scene, with and without the line that asks for less (lessnote.py).

Two scenes run to the end of the shot stage. In both, the trial sets of round 2 show much less of the package CC
than round one did (2 pieces for 14, 1 % of the frame for 20 %).
  off     no line in the notes: the guard refuses CC's round-2 version, as it always did, and its session was told
          the guard's rule.
  asked   `RUN/notes/CC.md` begins with `less: CC`: the version is used, the stage file says what the guard read,
          that less was asked and that the guard would have refused; the session was told that the rule does not
          apply to its package, and nothing else of its text differs. The other packages are told the rule as ever.

    python lessnote_scene.py TREE        exit 0 = pass
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = tree / 'tests' / 'more'
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lessnote  # noqa: E402

base = Path(tempfile.mkdtemp(prefix='lessnote_scene-'))
SMALL = dict(farm_frames=None, shot_cands=2, surface=0, motion=0)


def scene(name, note=None):
    run = base / name
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(SMALL), PLUG=str(here / '_lessnote_plug.py'),
               LESSNOTE_PLUG=json.dumps(dict(note=note)), KILL='before_5-fix')
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=700)
    assert (run / 'stage/4-shots.json').exists(), p.stdout[-3000:]
    st = json.loads((run / 'stage/4-shots.json').read_text())
    return st['round2'], {k: (run / 's' / ('r2_' + k) / 'PROMPT.md').read_text() for k in ('cc', 'aa')}


r2, told = scene('off')
cc = r2['CC']['only']
assert cc['usable'] is False and cc['why'].startswith('the cameras see less of it: 4 pieces, before 28'), cc
assert cc['seen']['fell'] == ['pieces', 'share'] and 'asked' not in cc['seen'] and r2['AA']['only']['usable'] is True, r2
print('off: a package the cameras see much less of is refused in round 2, as before', flush=True)

r2b, toldb = scene('asked', note='less: CC\n\nHalf as many things in the corner: it must read as cleared.\n')
cc = r2b['CC']['only']
assert cc['usable'] is True and cc['seen'] == dict(r2['CC']['only']['seen'], asked='less', guard_would_refuse=True), cc
assert r2b['AA'] == r2['AA'], 'another package was decided differently'
words = lessnote.r2_fill(base / 'asked/notes/CC.md', 'CC')['R2_RULE']
assert words in toldb['cc'] and words not in told['cc'] and 'both the number of its' in told['cc'] and 'both the number of its' not in toldb['cc']
assert toldb['aa'] == told['aa'] and 'both the number of its' in toldb['aa'], 'the text of another package changed'
RULE = (' and the cameras do not see clearly less of your package than before:\n  it is dropped when both the number of its '
        'visible pieces and the share of the frames it covers fall below\n  0.8 times what the views show now')
assert told['cc'].count(RULE) == 1 and told['cc'].replace(RULE, words) == toldb['cc'], 'more than the sentence about the guard differs'
print('asked: with the line `less: CC` at the top of its notes the version is used, and the record and the session say why', flush=True)
print('PASS')
