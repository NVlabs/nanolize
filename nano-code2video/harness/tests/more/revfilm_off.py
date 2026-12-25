# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A film that is not a revision (no `adopt` in its config) is made exactly as by a tree without the revision.

The same film (two scenes, a showrunner, scenes in a wave, an editor, the cut with its masters and its judges;
stand-in sessions) runs in fresh interpreters on three trees:
  A, B   this tree, twice: what differs between two runs of the same code counts against nobody;
  C      a copy of this tree without the revision: revfilm.py, its role and its two judge questions are taken
         away, and the lines that call it are cut out of film.py by rule (a line that names REV. or revfilm, with
         the lines of its block; `REV.x if REV.on else y` becomes `y`). The number of lines cut is fixed here, and
         what is left of film.py was compared once with the file before the revision: byte for byte the same.
Compared: the film's config as the driver holds it, every session's role, prompt, files (names and bytes) and
settings, every task, every judge's question and pictures, the show, the scene texts, the configs written into
the scene runs and the order they were registered in, the edit, the cut (parts, masters and their check), the
driver's log lines, and the names of all files left in the run."""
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
root = Path(tempfile.mkdtemp(prefix='revfilm_off-'))
GONE = (str(c2vtree.find('revfilm.py').relative_to(tree)), 'roles/REVDIRECTOR.md', 'judge/MADELATER.md', 'judge/madelater_schema.json', 'judge/RECUT.md', 'judge/recut_schema.json')
CUT = 20                                             # the lines the revision added to film.py or changed in it: a new call site changes this number on purpose


def strip(text):
    """film.py without the lines of the revision, and how many lines were cut or changed."""
    n, out, lines, i = 0, [], text.split('\n'), 0
    while i < len(lines):
        line = lines[i]
        new = re.sub(r'\(REV\.\w+ if REV\.on else (\w+)\)', r'\1', line)
        new = re.sub(r'REV\.\w+ if REV\.on else (\w+)', r'\1', new)
        if new != line:
            n, i = n + 1, i + 1
            out.append(new)
            continue
        if 'REV.' in line or 'revfilm' in line:
            n, i = n + 1, i + 1
            if line.rstrip().endswith(':') or re.search(r':\s+#', line):      # the head of a block: its lines go with it
                ind = len(line) - len(line.lstrip())
                while i < len(lines) and lines[i].strip() and len(lines[i]) - len(lines[i].lstrip()) > ind:
                    i, n = i + 1, n + 1
            if line.startswith('REV = '):
                i, n = i + 2, n + 2
            continue
        out.append(line)
        i += 1
    return '\n'.join(out), n


def probe(src, key):
    out = root / (key + '.json')
    p = subprocess.run([sys.executable, '-Bu', str(here / '_revfilm_probe.py'), str(src), str(out)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=800)
    assert p.returncode == 0 and out.is_file(), 'the probe on %s: exit %s\n%s' % (src, p.returncode, p.stdout[-3000:])
    return json.loads(out.read_text())


bare = root / 'bare'
shutil.copytree(tree, bare, ignore=shutil.ignore_patterns('__pycache__', '.git'))
for rel in GONE:
    assert (tree / rel).exists(), 'the tree has no %s' % rel
    (bare / rel).unlink()
text, n = strip((c2vtree.find('film.py', tree)).read_text())
assert n == CUT, 'film.py: %d lines of the revision were found, %d are expected (a new call site? then say so here and in docs/FILM.md)' % (n, CUT)
assert 'REV' not in text and 'revfilm' not in text
compile(text, 'film.py', 'exec')
c2vtree.find('film.py', bare).write_text(text)

got = {key: probe(src, key) for key, src in (('A', tree), ('B', tree), ('C', bare))}
a, b, c = got['A'], got['B'], got['C']
assert len(a['sessions']) == 2 and [s['role'] for s in a['sessions']] == ['showrunner', 'editor'] and a['order'] == ['A', 'B'] and a['cut']['frames'] == 168, (a['order'], a['cut'])
assert len(a['judges']) >= 2 and len(a['tasks']) >= 3 and not a['cut']['encode_failed'] and len(a['left behind']) > 20
assert not [k for k in a['cfg'] if k.startswith('revise') or k == 'adopt'] and not [p for p in a['left behind'] if 'revis' in p or 'adopt' in p], a['left behind']
noise = sorted(k for k in a if a[k] != b.get(k))
assert sorted(a) == sorted(b) and not noise, 'two runs of the same tree differ: %s' % noise
assert sorted(a) == sorted(c)
diff = [k for k in a if a[k] != c[k]]
if diff:
    k = diff[0]
    x, y = (json.dumps(v, sort_keys=True) for v in (a[k], c[k]))
    at = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
    raise AssertionError('a tree without the revision differs from this tree with the revision off in %d things, first %s:\n  here   ...%s\n  there  ...%s'
                         % (len(diff), k, x[max(0, at - 80):at + 160], y[max(0, at - 80):at + 160]))
print('revfilm_off ok: %d sessions, %d tasks, %d judges, %d files, the same on a tree without the revision' % (
    len(a['sessions']), len(a['tasks']), len(a['judges']), len(a['left behind'])))
shutil.rmtree(root, ignore_errors=True)
