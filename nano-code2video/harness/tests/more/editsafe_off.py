# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A film without spare frames and without readings, and a scene without `shot_readings`, are made exactly as by a
tree without editsafe.

The same film (a showrunner, two scenes in a wave, an editor, the cut with its masters and its judges; stand-in
sessions; through film.main()) and the same scene-side calls run in fresh interpreters on three trees:
  A, B   this tree, twice: what differs between two runs of the same code counts against nobody;
  C      a copy of this tree without editsafe: editsafe.py and roles/READINGS.md are taken away, and the lines
         that call it are cut out of film.py and sched.py by rule (a line that names editsafe, with the lines of
         its block). The number of lines cut is fixed here, and what is left of the two files was compared once
         with the files before editsafe (0aba9d2): byte for byte the same.
The showrunner of the film writes runs nobody asked for and its scenes' contracts register readings nobody asked
for: none of it may be read. Every probe runs in the same folder (one after the other), so fingerprints that
hold a path are compared too.

Compared: the film's config as the driver holds it, every session's role, prompt, files (names and bytes) and
settings, every task, every judge's question and pictures, the configs written into the scene runs and the order
they were registered in, the scene texts, every stage record (without its two times), the driver's log lines,
how often it slept, the names of all files left in the run and the bytes of each. For the scene: the contract
that is handed on, the hand-over folder, the texts of four roles, the shot's modules and the lock's row.

A disabled film must leave exactly the same files."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
here = Path(__file__).resolve().parent
root = Path(tempfile.mkdtemp(prefix='editsafe_off-'))
GONE = (str(c2vtree.find('editsafe.py').relative_to(tree)), 'roles/READINGS.md')
CUT = {'film.py': 51, 'sched.py': 5}                 # the lines editsafe added: a new call site changes this number on purpose


def strip(text):
    """A driver without the lines of editsafe, and how many lines were cut."""
    n, out, lines, i = 0, [], text.split('\n'), 0
    while i < len(lines):
        line = lines[i]
        if 'editsafe' not in line:
            out.append(line)
            i += 1
            continue
        n, i = n + 1, i + 1
        if re.search(r':\s+#', line) or line.rstrip().endswith(':'):       # the head of a block: its lines go with it
            ind = len(line) - len(line.lstrip())
            while i < len(lines) and lines[i].strip() and len(lines[i]) - len(lines[i].lstrip()) > ind:
                i, n = i + 1, n + 1
        if line.startswith('slate = editsafe.remembering('):    # a statement between two functions, with its two empty lines
            i, n = i + 2, n + 2
    return '\n'.join(out), n


def probe(src, key, what):
    out, work = root / ('%s-%s.json' % (key, what)), root / 'w'
    shutil.rmtree(work, ignore_errors=True)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_editsafe_probe.py'), str(src), str(out), str(work), what],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=260)
    assert p.returncode == 0 and out.is_file(), 'the probe on %s (%s): exit %s\n%s' % (src, what, p.returncode, p.stdout[-3000:])
    return json.loads(out.read_text())


def leaves(x, at=''):
    """Every value of a record under its path."""
    if isinstance(x, dict):
        for k in sorted(x):
            yield from leaves(x[k], '%s/%s' % (at, k))
    elif isinstance(x, list):
        yield at + '/#', len(x)
        for i, v in enumerate(x):
            yield from leaves(v, '%s/%d' % (at, i))
    else:
        yield at, x


WALL = re.compile(r'/files/[^/]+/seconds$')          # how long the encoder took (master.encode), by the wall clock: two runs agree on it only by chance


def compare(a, b, c, skip=()):
    """The paths at which C differs from A, among those at which two runs of A's tree agree. Returns (differing,
    compared, the paths two runs of the same tree differ at)."""
    a, b, c = (dict(kv for kv in leaves(x) if not kv[0].startswith(skip) and not WALL.search(kv[0])) for x in (a, b, c))
    noise = sorted(k for k in set(a) | set(b) if a.get(k, a) != b.get(k, b))
    keys = [k for k in sorted(set(a) | set(c)) if k not in noise]
    return [k for k in keys if a.get(k, a) != c.get(k, c)], len(keys), noise


bare = root / 'bare'
shutil.copytree(tree, bare, ignore=shutil.ignore_patterns('__pycache__', '.git'))
for rel in GONE:
    assert (tree / rel).exists(), 'the tree has no %s' % rel
    (bare / rel).unlink()
for name, want in CUT.items():
    text, n = strip(c2vtree.find(name, tree).read_text())
    assert n == want, '%s: %d lines of editsafe were found, %d are expected (a new call site? then say so here)' % (name, n, want)
    assert 'editsafe' not in text
    compile(text, name, 'exec')
    (bare / c2vtree.find(name, tree).relative_to(tree)).write_text(text)

# ---------------------------------------------------------------- the film
got = {key: probe(src, key, 'film') for key, src in (('A', tree), ('B', tree), ('C', bare))}
a, b, c = got['A'], got['B'], got['C']
assert a['rc'] == 0 and c['rc'] == 0 and [s['role'] for s in a['sessions']] == ['showrunner', 'editor'] and a['order'] == ['A', 'B'], (a['rc'], c['rc'], a['order'])
assert a['stages']['3-cut.json']['frames'] == 168 and a['stages']['3-cut.json']['cut_by'] == 'editor' and len(a['judges']) >= 2 and len(a['tasks']) >= 3
mine = sorted(set(a['left behind']) - set(c['left behind']))
assert a['left behind'] == c['left behind'], mine
assert not [x for x in a['log'] if x.startswith('sources:') or x.startswith('runs:')], a['log']
assert 'editsafe' not in a['sleeps'] and sorted(a['sleeps']) == sorted(c['sleeps']), (a['sleeps'], c['sleeps'])        # nobody waits who did not before
assert 'spare' not in a['stages']['3-cut.json'] and 'runs' not in a['stages']['1-show.json'], (sorted(a['stages']['3-cut.json']), sorted(a['stages']['1-show.json']))
assert not any('eading' in s['text'] for s in a['sessions']) and all('shot_readings' not in v for v in a['scene configs'].values())
diff, n, noise = compare(a, b, c)
assert n > 300, n
if diff:
    k = diff[0]
    va, vc = (dict(leaves(x)).get(k) for x in (a, c))
    raise AssertionError('a tree without editsafe differs from this tree in %d of %d things, first %s:\n  here   %s\n  there  %s\n(all: %s)'
                         % (len(diff), n, k, str(va)[:400], str(vc)[:400], diff[:40]))
print('film: %d sessions, %d tasks, %d judges, %d files; %d values the same on a tree without editsafe; two runs of one tree differ in %d: %s'
      % (len(a['sessions']), len(a['tasks']), len(a['judges']), len(a['left behind']), n, len(noise), sorted({re.sub(r'/\d+', '', k) for k in noise})[:30]))
steady = [p for p in a['files'] if '/files/' + p not in noise and a['files'][p] == c['files'].get(p)]
for must in ('stage/1-show.json', 'edit/CLIPS.md', 'edit/edit.json', 'shared/BIBLE.md', 'scenes/1.md'):
    assert must in a['left behind'], must
assert len(steady) > 20 and 'edit/CLIPS.md' in steady and 'edit/edit.json' in steady, steady
print('film: %d of %d files left in the run have the same bytes in every run and on both trees' % (len(steady), len(a['files'])))

# ---------------------------------------------------------------- the scene
got = {key: probe(src, key, 'scene') for key, src in (('A', tree), ('B', tree), ('C', bare))}
a, b, c = got['A'], got['B'], got['C']
assert a['hand over'] is None and len(a['roles']) == 4 and not a['locked']['valid'] and 'runs' not in a['contract'], a['locked']
assert a['modules'] == ['shot_s1.py', 'shot_s1_readings.py'] and not any('eadings that run' in t or 'reading this shot' in t for t in a['roles'].values())
diff, n, noise = compare(a, b, c)
if diff:
    k = diff[0]
    va, vc = (dict(leaves(x)).get(k) for x in (a, c))
    raise AssertionError('a scene on a tree without editsafe differs in %d of %d things, first %s:\n  here   %s\n  there  %s' % (len(diff), n, k, str(va)[:400], str(vc)[:400]))
print('scene: %d values the same on a tree without editsafe; two runs of one tree differ in %d: %s' % (n, len(noise), sorted({re.sub(r'/\d+', '', k) for k in noise})[:30]))
print('ok')
shutil.rmtree(root, ignore_errors=True)
