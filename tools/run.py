"""Portable entry points for Concorde Chases the Sun."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import inputs

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'
REF = ROOT / 'reference'
SHOTS = json.loads((REF / 'shots.json').read_text())
BATCHES = json.loads((REF / 'batches.json').read_text())
CAP = json.loads((ROOT / 'captions/index.json').read_text())
STEPS = ['inputs', 'fetch', 'prepare', 'build', 'lock', 'render', 'post']
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('step', choices=STEPS)
p.add_argument('--shot', choices=SHOTS, help='limit a scene step to one shot')
p.add_argument('--out', type=Path, default=ROOT / 'out', help='work directory')
p.add_argument('--from-dir', type=Path, help='offline input folder with assets/ inside')
p.add_argument('--force', action='store_true', help='replace completed renders')
p.add_argument('--threads', type=int, default=12, help='render threads')
args = p.parse_args()
OUT = args.out.resolve()
STEP = args.step
if args.shot and STEP not in ('build', 'lock', 'render', 'post'):
    p.error('Use --shot with a scene step')
if STEP == 'fetch' and not args.from_dir:
    p.error('Provide an offline input directory with --from-dir')
if args.from_dir and STEP != 'fetch':
    p.error('--from-dir requires fetch')
keys = [args.shot] if args.shot else list(SHOTS)
os.environ['C2V_ASSETS'] = str(ROOT / 'assets')


def exe():
    path = shutil.which(os.getenv('BLENDER', 'blender'))
    if not path:
        raise SystemExit('Set BLENDER to the Blender 4.5 executable.')
    return Path(path).resolve()


def python(tool, *params):
    py = os.getenv('C2V_PYTHON') or exe().parent / '4.5/python/bin/python3.11'
    subprocess.run([py, '-B', TOOLS / (tool + '.py'), *params], check=True)


def blender(tool, *params, scene=None, render=False):
    env = os.environ.copy()
    env['C2V_SETUP_ONLY'] = '0' if render else '1'
    cmd = [exe(), '-b', '--factory-startup', '--disable-autoexec']
    if scene:
        cmd.append(scene)
    cmd += ['-t', str(args.threads if render else 8), '--python-exit-code', '1', '-P', TOOLS / (tool + '.py'), '--']
    subprocess.run(cmd + list(params), check=True, env=env)


def prepare():
    inputs.verify()
    python('motion')


def build(k):
    a, s = k.split('.')
    d = OUT / 'build' / k
    d.mkdir(parents=True, exist_ok=True)
    blender('build', a, s, d / 'base.blend')


def lock(k):
    a, s = k.split('.')
    d = OUT / 'build' / k
    blender('lock', a, s, d / 'locked.blend', scene=d / 'base.blend')
    if SHOTS[k]['look']:
        blender('lookpass', a, s, d / 'graded.blend', scene=d / 'locked.blend')


def saved(k):
    return OUT / 'build' / k / ('graded.blend' if SHOTS[k]['look'] else 'locked.blend')


def render(k):
    a, s = k.split('.')
    batches = [b['frames'] for b in BATCHES if b['shot'] == k]
    dest = OUT / 'frames' / a
    for batch in batches:
        def complete(f):
            stem = dest / str(int(s[1:]) * 1000 + f)
            return stem.with_suffix('.png').is_file() and stem.with_suffix('.json').is_file()
        if not args.force and all(complete(f) for f in batch):
            continue
        blender('render', '--scene', a, '--shot', s, '--blend', saved(k),
                '--out', dest, '--frames', ','.join(map(str, batch)), '--force', render=True)


def post(k):
    if k in CAP:
        python('captions', 'print', OUT, k, *CAP[k].keys())


def main():
    if STEP == 'inputs':
        inputs.verify()
    elif STEP == 'fetch':
        inputs.fetch(args.from_dir)
    elif STEP == 'prepare':
        prepare()
    else:
        if STEP == 'build':
            prepare()
        action = {'build': build, 'lock': lock, 'render': render, 'post': post}[STEP]
        for key in keys:
            print(STEP, key, flush=True)
            action(key)


if __name__ == '__main__':
    main()
