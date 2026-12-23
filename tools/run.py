"""Portable entry points for Apollo 11."""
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
EDIT = json.loads((REF / 'edit.json').read_text())
BATCHES = json.loads((REF / 'sessions.json').read_text())
CAP = json.loads((ROOT / 'captions/index.json').read_text())
ALL = ['4k', '1080']
STEPS = ['check', 'volumes', 'inputs', 'fetch', 'prepare', 'build', 'lock', 'verify', 'preview',
         'render', 'repaint', 'post', 'sound', 'film', 'recut', 'verify-seq', 'verify-sound', 'verify-film', 'all']
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('step', choices=STEPS, nargs='?', default='all')
p.add_argument('--shot', choices=SHOTS, help='limit a scene step to one shot')
p.add_argument('--out', type=Path, default=ROOT / 'out', help='work directory')
p.add_argument('--from-dir', type=Path, help='offline input folder with assets/ inside')
p.add_argument('--sequence', type=Path, help='already captioned PNG sequence for recut or verify-seq')
audio_mode = p.add_mutually_exclusive_group()
audio_mode.add_argument('--no-music', action='store_true', help='use the public effects and ambience mix (default)')
audio_mode.add_argument('--with-music', action='store_true', help='use a separately licensed local production score')
p.add_argument('--variant', choices=ALL + ['1080_no_music'], help='encode a single master')
p.add_argument('--force', action='store_true', help='replace completed renders')
p.add_argument('--threads', type=int, default=12, help='render threads (scene assembly uses the original 8)')
args = p.parse_args()
OUT = args.out.resolve()
STEP = args.step
if args.shot and STEP not in ('build', 'lock', 'verify', 'preview', 'render', 'post', 'repaint'):
    p.error('Use --shot with a scene step')
if args.sequence and STEP not in ('recut', 'verify-seq'):
    p.error('--sequence requires recut or verify-seq')
if args.with_music and args.variant == '1080_no_music':
    p.error('1080_no_music cannot include a score')
if args.with_music and STEP in ('sound', 'all') and not (ROOT / 'sound/music/score.mp3').is_file():
    p.error('The original score is not included. Omit --with-music for the public soundtrack.')
if args.from_dir and STEP != 'fetch':
    p.error('--from-dir requires fetch')
keys = [args.shot] if args.shot else list(SHOTS)
variants = [args.variant] if args.variant else ALL
if not args.with_music:
    variants = [name if name.endswith('_no_music') else name + '_no_music' for name in variants]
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
    # The two manual jobs originally ran with eight threads.
    manual = render and params[1] + '.' + params[3] in ('J.S4', 'T.S1')
    cmd += ['-t', str(args.threads if render and not manual else 8), '--python-exit-code', '1', '-P', TOOLS / (tool + '.py'), '--']
    subprocess.run(cmd + list(params), check=True, env=env)


def check():
    sums = (ROOT / 'SHA256SUMS').read_text().splitlines()
    for line in sums:
        h, f = line.split('  ', 1)
        if inputs.digest(ROOT / f) != h:
            raise SystemExit('Source checksum mismatch for ' + f)
    print(len(sums), 'tracked files verified against SHA256SUMS')
    subprocess.run([sys.executable, '-B', TOOLS / 'validate.py'], check=True)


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


def verify(k):
    path = saved(k)
    report = path.parent / 'rebuilt.json'
    blender('inspect_blend', report, scene=path)
    code = subprocess.run([sys.executable, '-B', TOOLS / 'compare_blend.py',
                           REF / 'blends' / (k + '.json'), report]).returncode
    return code == 0


def render(k, preview=False):
    a, s = k.split('.')
    batches = [b['frames'] for b in BATCHES if b['shot'] == k]
    if preview:
        batches = [[140 if k == 'T.S1' else (SHOTS[k]['frames'] + 1) // 2]]
    dest = OUT / ('preview' if preview else 'frames') / a
    for batch in batches:
        def complete(f):
            stem = dest / str(int(s[1:]) * 1000 + f)
            return stem.with_suffix('.png').is_file() and stem.with_suffix('.json').is_file()
        if not args.force and all(complete(f) for f in batch):
            continue
        blender('render', '--scene', a, '--shot', s, '--blend', saved(k),
                '--out', dest, '--frames=' + ','.join(map(str, batch)), '--force', render=True)


def post(k):
    if k in CAP:
        python('captions', 'print', OUT, k, *CAP[k].keys())


def sound():
    python('audio', OUT / 'audio', *(['--with-music'] if args.with_music else []))


def verify_sound():
    reference = json.loads((REF / 'masters.json').read_text())
    tracks = json.loads((REF / 'sound.json').read_text())
    expected = {'stems/' + k + '/ambience.wav': row for k, row in tracks.items()}
    files = ['launch-ambience.wav', 'original-ambience.wav', 'revision-ambience.wav', 'ambience.wav']
    if args.with_music:
        files += ['original-mix.wav', 'music_edit.f32le', 'mix.wav']
    for f in files:
        expected[f] = reference[f]
    for f, row in expected.items():
        if inputs.digest(OUT / 'audio' / f) != row['sha256']:
            raise SystemExit(f'Audio differs at {f}')
    print(len(expected), 'audio hashes match')


def main():
    if STEP == 'check':
        check()
    elif STEP == 'volumes':
        folder = Path(os.environ.get('C2V_SIMSTORE', ROOT / 'simstore')).resolve()
        expected = json.loads((REF / 'volume-files.json').read_text())
        for name, sha in expected.items():
            src = folder / Path(name).relative_to('simstore')
            if not src.is_file() or inputs.digest(src) != sha:
                raise SystemExit(f'Missing or changed simulation file {name}')
        print(len(expected), 'optional volume files verified')
    elif STEP == 'inputs':
        inputs.verify()
    elif STEP == 'fetch':
        inputs.fetch(args.from_dir)
    elif STEP == 'prepare':
        prepare()
    elif STEP == 'sound':
        sound()
    elif STEP == 'verify-sound':
        verify_sound()
    elif STEP == 'verify-film':
        masters = json.loads((REF / 'masters.json').read_text())
        for name in variants:
            file = OUT / 'film' / ('film_' + name + '.mp4')
            if name == '4k_no_music':
                inputs.verify_public_4k(file)
                print(file.name, 'video and audio streams match')
            else:
                if inputs.digest(file) != masters[file.name]['sha256']:
                    raise SystemExit(f'Encoded file differs from the original master: {file.name}')
                print(file.name, 'exact match')
    elif STEP == 'verify-seq':
        seq = args.sequence or OUT / 'sequence'
        for i, h in enumerate(json.loads((REF / 'sequence.json').read_text()), 1):
            if inputs.digest(seq / f'{i:06d}.png') != h:
                raise SystemExit(f'Original picture differs at frame {i}')
        print(i, 'original picture hashes match')
    elif STEP in ('film', 'recut'):
        if STEP == 'recut' and not args.sequence:
            p.error('Supply --sequence with the original printed pictures')
        python('assemble', OUT, args.sequence.resolve() if args.sequence else '-', *variants)
    elif STEP == 'repaint':
        for k in keys:
            if k in CAP:
                python('captions', 'repaint', OUT / 'repaint', k)
    else:
        if STEP in ('build', 'preview', 'all'):
            prepare()
        differences = []
        for k in keys:
            print(STEP, k, flush=True)
            if STEP in ('build', 'preview', 'all'):
                build(k)
            if STEP in ('lock', 'preview', 'all'):
                lock(k)
            if STEP == 'verify' and not verify(k):
                differences.append(k)
            if STEP in ('render', 'preview', 'all'):
                render(k, STEP == 'preview')
            if STEP in ('post', 'all'):
                post(k)
        if differences:
            raise SystemExit('Scene descriptions differ for ' + ', '.join(differences) + '. See VERIFIED.md.')
        if STEP == 'all':
            sound()
            python('assemble', OUT, '-', *variants)


if __name__ == '__main__':
    main()
