# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Pin the programs and templates a run uses before the first node can claim it."""
import hashlib
import json
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401  (standard library only; finds the driver that sched.json names)


class Mismatch(SystemExit):
    """Stop without marking a run failed or consuming its lease."""


def digest(rows):
    return hashlib.sha256(json.dumps(sorted(rows), separators=(',', ':')).encode()).hexdigest()


def file_id(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def folder(path, ancestors=()):
    here = path.resolve(strict=True)
    if here in ancestors:
        raise ValueError('directory cycle at ' + str(path))
    return digest((p.name, folder(p, ancestors + (here,)) if p.is_dir() else file_id(p))
                  for p in path.iterdir() if p.name != '__pycache__' and p.suffix not in ('.pyc', '.pyo'))


PROOF_TYPES = ('.png', '.jpg', '.json')      # what counts as evidence in a proof folder; any other file there is a sidecar


def proof_files(out):
    return digest(proof_items(out).items())


def proof_items(out):
    # The worker binds the submitted proof set before making the generation visible.
    # Blend digests are already in the corresponding report.
    paths = list(out.glob('*.py')) + [out / 'preview/build_report.json'] + list(out.glob('*.blend.json'))
    paths.append(out / 'lock_receipts.json')       # pictures pulled by this lock and its helpers
    paths.append(out / 'samecam.json')              # a variant's comparison of its shot with the film's (variant.py); no other task has one
    paths.extend(p for p in (out / 'check').glob('*') if p.suffix.lower() in PROOF_TYPES)
    return {str(p.relative_to(out)): file_id(p) for p in paths if p.is_file() and not p.is_symlink()}


def programs():
    whole = ('roles', 'judge', 'kit', 'hero')      # pin all their data and keep their existing folder hashes
    rows = [(name, folder(ROOT / name)) for name in whole]

    def collect(path, ancestors=()):
        here = path.resolve(strict=True)
        if here in ancestors:
            raise ValueError('directory cycle at ' + str(path))
        for p in path.iterdir():
            if p.name in ('.git', '__pycache__') or p.suffix in ('.pyc', '.pyo'):
                continue
            if path == ROOT and p.name in whole + ('tests', 'kit_bare'):
                continue                            # identity() pins the reduced kit only when selected
            mode = p.stat().st_mode
            if stat.S_ISDIR(mode):
                collect(p, ancestors + (here,))
            elif stat.S_ISREG(mode) and (p.suffix in ('.py', '.sh', '.js', '.html') or p == ROOT / 'SCENE.md' or mode & 0o111):
                rows.append((str(p.relative_to(ROOT)), file_id(p)))

    collect(ROOT)
    return digest(rows)


# An old agent cannot take on a new release even if its installation changes underneath it.
LOADED = programs()


def identity(cfg, script, batch=None):
    # One fresh program snapshot per poll of the pool. Never infer content from timestamps.
    if batch is None:
        batch = {}
    if ROOT not in batch:
        batch[ROOT] = programs()
    if LOADED != batch[ROOT]:
        raise Mismatch('release mismatch: running code changed on disk, restart this process')
    rows = [('programs', LOADED), ('driver', script), ('entry', file_id(c2vtree.find(script, ROOT)))]
    for key, sub in [('run', cfg), ('scene', cfg.get('scene_cfg')), ('graphic', cfg.get('graphic_cfg'))]:
        if sub and sub.get('kit'):
            override = folder(Path(sub['kit']))
            if override != folder(ROOT / 'kit'):
                rows.append((key, override))
    if script == 'hero.py' or cfg.get('kit_bare'):
        bare = Path(cfg.get('kit_bare') or ROOT / 'kit_bare')
        if bare.exists() or cfg.get('kit_bare'):
            rows.append(('bare', folder(bare)))
    return digest(rows)


def pin(run, cfg, script='sched.py'):
    value = identity(cfg, script)
    with (run / 'release.sha256').open('x') as f:
        f.write(value + '\n')


def verify(run, cfg=None, *, batch=None):
    try:
        if cfg is None:
            cfg = json.loads((run / 'config.json').read_text())
        script = json.loads((run / 'sched.json').read_text())['script']
        expected = (run / 'release.sha256').read_text().strip()
        actual = identity(cfg, script, batch)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError) as exc:
        raise Mismatch('release mismatch for %s: %s' % (run, exc)) from exc
    if expected != actual:
        raise Mismatch('release mismatch for %s: expected %s, got %s' % (run, expected, actual))


def verify_task(run, task):
    verify(run)
    if task.get('kit'):
        try:
            cfg = json.loads((run / 'config.json').read_text())
            kits = [ROOT / 'kit']
            for sub in (cfg, cfg.get('scene_cfg'), cfg.get('graphic_cfg')):
                if sub and sub.get('kit'):
                    kits.append(Path(sub['kit']))
            if cfg.get('kit_bare'):
                kits.append(Path(cfg['kit_bare']))
            elif json.loads((run / 'sched.json').read_text())['script'] == 'hero.py':
                kits.append(ROOT / 'kit_bare')
            actual = folder(Path(task['kit']))
            if not any(actual == folder(k) for k in kits):
                raise Mismatch('release mismatch for queued kit ' + task['kit'])
        except (OSError, ValueError, RuntimeError) as exc:
            raise Mismatch('release mismatch for queued kit: ' + str(exc)) from exc


if __name__ == '__main__':
    verify(Path(sys.argv[1]))
