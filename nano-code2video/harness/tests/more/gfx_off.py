# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""With every lane off, the scene scheduler hands out exactly the tasks and prompts of a tree without the lanes.

The fake scene (_scene.py, the healthy case) runs on four trees or ways, each in a fresh interpreter:
  A, B   this tree, twice: what differs between two runs of the same code is not counted against anybody;
  C      a copy of this tree without the lanes: lanes.py, lanerun.py, the kits, roles, judge texts and notes of the
         lanes are taken away, and the lines that call them are cut out of sched.py and film.py. The cut is by rule
         (a line that names LANES or lanerun, and the two lines that belong to such a line), the number of lines cut
         is fixed here, and what is left of both files was compared once with master's files: byte for byte the same;
  D      this tree again, started through the lanes' own test driver with nothing asked of it.
Compared: the exit and the stages; the journal of tasks (every task's name, kind, GPUs, minutes, command, read-only
folders, pictures); every session's prompt; the names and bytes of every file a task was given; the hand-over's
contract; the picks; the farm's plan and frames. A run with the lanes off leaves no file of the lanes behind.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
here = Path(__file__).resolve().parent
root = Path(tempfile.mkdtemp(prefix='gfx_off-'))
GONE = (str(c2vtree.find('lanes.py').relative_to(tree)), str(c2vtree.find('lanerun.py').relative_to(tree)), 'kit/graphic', 'kit/onpicture', 'kit/archive', 'kit/people', 'kit/DESIGN_LANE.md', 'roles/GRAPHIC_ONPIC.md',
        'roles/GRAPHIC_SEQ.md', 'roles/ARCHIVE.md', 'judge/INFOKEEP.md', 'judge/INFONEED.md', 'judge/infokeep_schema.json',
        'judge/infoneed_schema.json', 'docs/LANES.md')
CUT = {'sched.py': 16, 'film.py': 8}              # the lines the lanes added to each file: a new call site changes this number on purpose
VOLATILE = ('deadline', 'hard', 'born', 'question', 'dir')


def strip(text):
    """The file without the lines of the lanes, and how many were cut."""
    out, n, lines, i = [], 0, text.split('\n'), 0
    while i < len(lines):
        line = lines[i]
        if 'LANES' in line or 'lanerun' in line or 'the optional lanes' in line or line.strip() == 'src = over.get(src.name, src)':
            n += 1
            if line.strip().startswith('if LANES.sequence():'):      # ... and its `return`
                i, n = i + 1, n + 1
            if line.startswith('LANES = '):                           # ... and the two empty lines after the block
                i, n = i + 2, n + 2
            i += 1
            continue
        out.append(line)
        i += 1
    return '\n'.join(out), n


def scene(src, run, driver='_scene.py'):
    env = dict(os.environ, CASE='healthy')
    for k in ('KILL', 'GFX'):
        env.pop(k, None)
    p = subprocess.run([sys.executable, '-Bu', str(here / driver), str(src), str(run)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=600)
    line = [x for x in p.stdout.splitlines() if x.startswith('RESULT ')]
    assert p.returncode == 0 and line, '%s on %s: exit %s\n%s' % (driver, src, p.returncode, p.stdout[-3000:])
    return json.loads(line[-1][7:])


def text_of(data, src, run):
    """Bytes with the two folders that differ between the runs replaced by fixed words (text files only)."""
    try:
        s = data.decode()
    except UnicodeDecodeError:
        return data
    return s.replace(str(run), '<RUN>').replace(str(src), '<TREE>').encode()


def picture(src, run):
    """Everything the scheduler decided and handed out, as {key: value}; paths of the run and the tree are made the same."""
    norm = lambda obj: json.loads(text_of(json.dumps(obj, sort_keys=True).encode(), src, run))
    rd = lambda p: json.loads(Path(p).read_text())
    out = {}
    for p in sorted((run / 'tasks').glob('*.json')):
        t = rd(p)
        out['task ' + p.stem] = norm({k: v for k, v in t.items() if k not in VOLATILE})
    for d in sorted((run / 's').iterdir()):
        if (d / 'PROMPT.md').is_file():
            out['prompt ' + d.name] = text_of((d / 'PROMPT.md').read_bytes(), src, run).decode()
        files = {}
        for p in sorted((d / 'inputs').rglob('*')) if (d / 'inputs').is_dir() else []:
            if p.is_file() and not p.is_symlink():
                files[str(p.relative_to(d / 'inputs'))] = hashlib.sha256(text_of(p.read_bytes(), src, run)).hexdigest()
            elif p.is_symlink():
                files[str(p.relative_to(d / 'inputs'))] = 'link'
        out['inputs ' + d.name] = files
    out['contract'] = norm(rd(run / 'hand/contracts.json'))
    st = lambda n: rd(run / 'stage' / (n + '.json'))
    lk, sh, fx, fin = st('3-look'), st('4-shots'), st('5-fix'), st('5b-look')
    plan = rd(run / 'farm/plan.json')
    out['picks'] = norm(dict(look=lk['winner'], cams=lk.get('cams'), accepted=sh['accepted'], hero=[sh['hero'].get('winner'), sh['hero'].get('outcome')],
                             shots={sid: r['winner'] for sid, r in sh['shots'].items()},
                             fix={sid: [f['version'], f.get('fixed')] for sid, f in fx['shots'].items()},
                             finish={sid: v['winner'] for sid, v in fin['look'].items()},
                             farm=[[g['sid'], g['version'], g['frames'], g.get('pick'), os.path.relpath(g['blend'], run)] for g in plan['groups']]))
    out['frames'] = sorted(p.name for p in (run / 'farm/out').glob('*.png'))
    out['done'] = sorted(p.stem for p in (run / 'q/done').glob('*.json'))
    out['lane files'] = sorted(str(p.relative_to(run)) for p in list(run.glob('lanes/*')) + list(run.glob('hand/LICENCES.md')) + list(run.glob('standin*')))
    return out


bare = root / 'bare'
shutil.copytree(tree, bare, ignore=shutil.ignore_patterns('__pycache__', '.git'))
for rel in GONE:
    assert (tree / rel).exists(), 'the tree has no %s' % rel
    shutil.rmtree(bare / rel) if (bare / rel).is_dir() else (bare / rel).unlink()
for name, want in CUT.items():
    text, n = strip(c2vtree.find(name, tree).read_text())
    assert n == want, '%s: %d lines of the lanes were found, %d are expected (a new call site? then say so here and in docs/LANES.md)' % (name, n, want)
    assert 'LANES' not in text and 'lanerun' not in text
    (bare / c2vtree.find(name, tree).relative_to(tree)).write_text(text)
    compile(text, name, 'exec')

res, pics = {}, {}
for key, src, driver in (('A', tree, '_scene.py'), ('B', tree, '_scene.py'), ('C', bare, '_scene.py'), ('D', tree, '_gfx_scene.py')):
    run = root / ('run' + key)
    res[key] = scene(src, run, driver)
    pics[key] = picture(src, run)
    print(key, res[key], len(pics[key]), 'things compared', flush=True)
a = pics['A']
assert res['A']['rc'] == 0 and len(a) > 150 and len([k for k in a if k.startswith('prompt ')]) > 60, (res['A'], len(a))
assert a['lane files'] == [], a['lane files']
noise = sorted(k for k in a if a[k] != pics['B'].get(k))
assert sorted(a) == sorted(pics['B']) and len(noise) <= 3 and not [k for k in noise if k.startswith(('task ', 'prompt '))], \
    'two runs of the same tree differ too much to compare anything: %s' % noise[:12]
for key, what in (('C', 'a tree without the lanes'), ('D', 'the lanes\' own test driver with nothing asked')):
    b = pics[key]
    assert res[key] == res['A'], (key, res[key], res['A'])
    assert sorted(a) == sorted(b), '%s hands out other tasks: %s' % (what, sorted(set(a) ^ set(b))[:12])
    diff = [k for k in a if a[k] != b[k] and k not in noise]
    if diff:
        k = diff[0]
        x, y = (json.dumps(v, sort_keys=True) if not isinstance(v, str) else v for v in (a[k], b[k]))
        at = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
        raise AssertionError('%s differs from this tree with the lanes off in %d things, first %s:\n  here   ...%s\n  there  ...%s'
                             % (what, len(diff), k, x[max(0, at - 80):at + 160], y[max(0, at - 80):at + 160]))
tasks = len([k for k in a if k.startswith('task ')])
prompts = len([k for k in a if k.startswith('prompt ')])
print('gfx_off ok: %d tasks, %d prompts and %d other things are the same with the lanes off, in a tree without the lanes and through the '
      'lanes\' test driver; %d lines cut from sched.py and %d from film.py; not counted (differs between two runs of one tree): %s'
      % (tasks, prompts, len(a) - tasks - prompts, CUT['sched.py'], CUT['film.py'], noise or 'nothing'))
