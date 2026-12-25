# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Helpers of the revise tests: a delivered stand-in scene, a run that continues it, and what to compare.

The delivered scene is a whole stand-in scene (_scene.py) with a full farm and a film. A run that continues it is
the same driver with `adopt` in its config and _revise_plug.py as its plug: the plug writes the notes before the
scheduler starts and makes the judges of a revision answer as the test says."""
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
sys.path.insert(0, str(tree))
SMALL = dict(farm_frames=None, shot_cands=2, surface=0, motion=0)         # a quick scene with every frame rendered and a film


def root(name):
    return Path(tempfile.mkdtemp(prefix=name + '-'))


def scene(run, config=None, notes=None, votes=None, kill=None, more=None, resume=False, timeout=700, by=None):
    """One start of the stand-in scheduler on `run`. notes: {shot: note text}; votes: {candidate or '*': [asked, fits]}
    with 'after', 'before' or 'tie'; more: other settings of the plug; by: another tree whose scheduler, driver and
    plug make the run (default: this tree). Returns (exit code, output)."""
    t, d = (Path(by), Path(by) / 'tests' / 'more') if by else (tree, here)
    env = dict(os.environ, CASE='healthy', PLUG=str(d / '_revise_plug.py'),
               REVISE_PLUG=json.dumps(dict(notes=notes or {}, votes=votes or {}, **(more or {}))))
    for k in ('KILL', 'CONFIG'):
        env.pop(k, None)
    if kill:
        env['KILL'] = kill
    if config is not None:
        env['CONFIG'] = json.dumps(config)
    p = subprocess.run([sys.executable, '-Bu', str(d / '_scene.py'), str(t), str(run)] + (['--resume'] if resume else []), env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout)
    return p.returncode, p.stdout


def delivered(base, name='delivered', config=None):
    """A delivered scene: two shots of 12 frames, elected, fixed, finished, rendered whole, with its film."""
    run = base / name
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(dict(SMALL, **(config or {}))))
    for k in ('KILL', 'PLUG'):
        env.pop(k, None)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=700)
    assert p.returncode == 0 and (run / 'stop.flag').exists() and (run / 'stage/7-film.json').exists(), p.stdout[-3000:]
    assert (run / 'farm/closed').exists() and len(list((run / 'farm/out').glob('*.png'))) == 24, 'the delivered scene has no whole farm'
    # The stand-in farm writes the same picture for every frame. Each delivered frame gets a mark of its own (a text
    # chunk: the same picture, other bytes) and a receipt that says so, as if each had been rendered: so a test can
    # tell a delivered frame from any other frame, and one delivered frame from the next.
    for f in sorted((run / 'farm/out').glob('*.png')):
        data = b'Comment\x00delivered frame ' + f.stem.encode()
        raw = f.read_bytes()
        assert raw[-12:] == bytes.fromhex('0000000049454e44ae426082')
        f.write_bytes(raw[:-12] + struct.pack('>I', len(data)) + b'tEXt' + data + struct.pack('>I', zlib.crc32(b'tEXt' + data)) + raw[-12:])
        rec = json.loads(f.with_suffix('.json').read_text())
        rec['sha256'] = sha(f)
        f.with_suffix('.json').write_text(json.dumps(rec))
    import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
    import evidence
    plan = json.loads((run / 'farm/plan.json').read_text())
    evidence.farm(run / 'farm/out', plan['groups'], json.loads((run / 'hand/contracts.json').read_text())['resolution'])
    return run


def continued(run, src, **more):
    return dict(SMALL, adopt=str(src), **more)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def tree_print(folder):
    """Every file of a folder with its size, its digest and its time of change; links by where they point."""
    out = {}
    for d, subs, files in os.walk(folder):
        subs.sort()
        for n in sorted(files):
            p = Path(d) / n
            rel = str(p.relative_to(folder))
            out[rel] = ['link', os.readlink(p)] if p.is_symlink() else [p.stat().st_size, sha(p), p.stat().st_mtime_ns]
        for n in subs:
            if (Path(d) / n).is_symlink():
                out[str((Path(d) / n).relative_to(folder)) + '/'] = ['link', os.readlink(Path(d) / n)]
    return out


def rj(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return default


def frames(run, sub='out'):
    return {p.name: sha(p) for p in sorted((Path(run) / 'farm' / sub).glob('*.png'))}


def tasks(run):
    return sorted(p.stem for p in (Path(run) / 'tasks').glob('*.json'))


def events(run, ev):
    """The lines of one kind in the event file this run writes to."""
    import records
    p = records.film_of(Path(run)) / 'events.jsonl'
    out = []
    for line in p.read_text().splitlines() if p.exists() else []:
        try:
            x = json.loads(line)
        except ValueError:
            continue
        if x.get('ev') == ev and x.get('run') == Path(run).name:
            out.append(x)
    return out


# ---------------------------------------------------------------- two runs compared value for value (revise_off, revise_people)
def text(s, run, t):
    return s.replace(str(run), 'RUN').replace(str(t), 'TREE')


def snapshot(run, t):
    """Everything of a run that is compared, as one tree of plain values with the run's and the tree's own paths taken out."""
    plain = lambda p: json.loads(text(p.read_text(), run, t))
    out = dict(tasks={}, prompts={}, stage={}, files={})
    for p in sorted((run / 'tasks').glob('*.json')):
        out['tasks'][p.stem] = plain(p)
        d = run / 's' / p.stem
        if (d / 'PROMPT.md').exists():
            out['prompts'][p.stem] = text((d / 'PROMPT.md').read_text(), run, t)
        for f in sorted(d.glob('inputs/**/*')) if (d / 'inputs').is_dir() else []:
            if f.is_file():
                out['files']['%s/%s' % (p.stem, f.relative_to(d))] = sha(f)
    for p in sorted((run / 'stage').glob('*.json')):
        out['stage'][p.stem] = plain(p)
    for name in ('farm/plan.json', 'farm/price.json', 'farm_need.json', 'farm_forecast.json', 'pilots.json', 'report.json', 'hand/contracts.json', 'set/contracts.json',
                 'revise.json'):
        if (run / name).exists():
            out['files'][name] = plain(run / name)
    out['files']['frames'] = {p.name: sha(p) for p in sorted((run / 'farm/out').glob('*.png'))}
    out['files']['modules'] = {p.name: sha(p) for p in sorted((run / 'set').glob('*.py'))}
    out['files']['config'] = plain(run / 'config.json')
    return out


def leaves(v, path=()):
    if isinstance(v, dict):
        for k in sorted(v):
            yield from leaves(v[k], path + (str(k),))
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from leaves(x, path + (i,))
    else:
        yield path, v


def differ(a, b):
    """The places where two snapshots differ, a place that only one of them has included."""
    x, y = dict(leaves(a)), dict(leaves(b))
    return {k for k in set(x) | set(y) if k not in x or k not in y or x[k] != y[k]}


CLOCK = re.compile(r'_start|_end|at|created|since|seconds|.*_seconds|elapsed|wall|.*_s')      # the names of readings of a clock ...
PRICES = {'expect_s', 'plan_s', 'open_s', 'est_frame_s', 'time_limit_s', 'left_gpu_s', 'budget_s', 'view_s'}      # ... and of seconds that are decided, not measured


def beyond(x, y, noise):
    """The places where snapshot y differs from x, without the places where two runs of one tree differ and without
    the readings of a clock (a number under a name of a time: two runs agree on one only by chance)."""
    fx, fy = dict(leaves(x)), dict(leaves(y))
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    return sorted(k for k in differ(x, y) - noise if not (CLOCK.fullmatch(str(k[-1])) and str(k[-1]) not in PRICES and num(fx.get(k, 0)) and num(fy.get(k, 0))))
