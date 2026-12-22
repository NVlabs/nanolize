"""Build a 48 kHz stereo WAV from the scene synthesizers and picture edit."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import wave

import numpy as np

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent / 'reference'
RATE = 48000
SAMPLES_PER_FRAME = RATE // 24


def edit(name):
    return json.loads((REFERENCE / name / 'edit.json').read_text())


def check(name, path):
    n = edit(name)['frames'] * SAMPLES_PER_FRAME
    with wave.open(str(path), 'rb') as w:
        if w.getparams()[:4] != (2, 2, RATE, n):
            raise ValueError(f'{name} has unexpected WAV parameters {w.getparams()}')
        pcm = np.frombuffer(w.readframes(n), '<i2').reshape(n, 2)
    if not pcm.any(axis=0).all() or pcm.max() == 32767 or pcm.min() == -32768:
        raise ValueError(f'{name} has a silent channel or full-scale samples')
    hashes = (REFERENCE / name / 'masters.sha256').read_text().splitlines()
    expected = next(line.split()[0] for line in hashes if line.split()[1] == 'ambience.wav')
    exact = hashlib.sha256(path.read_bytes()).hexdigest() == expected
    status = 'matches the original SHA-256' if exact else 'differs from the original SHA-256 (check NumPy version)'
    print(f'{name} • {n} stereo samples • {status}', flush=True)
    return pcm


def synthesize(scene, out):
    # Each generator prints measurements and writes next to its own script.
    folder = out / 'sound' / scene
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / 'sound.py'
    shutil.copyfile(HERE / scene / 'sound.py', script)
    (folder / 'SOUNDNOTES.md').write_text(f'# {scene}\n')
    with (folder / 'synthesis.log').open('w') as log:
        subprocess.run([sys.executable, '-B', script], cwd=folder, check=True, stdout=log,
                       env=dict(os.environ, OPENBLAS_NUM_THREADS='1'))
    return check(scene, folder / 'ambience.wav')


def cut_elevator(out):
    scenes = {name: synthesize(name, out) for name in ('elev_a', 'elev_b')}
    # Each clip has a 15 ms fade at both ends. Offsets count from the
    # start of a scene. Frame numbers within each shot start at one.
    ramp = np.linspace(0, 1, 720, dtype=np.float32)[:, None]
    pieces = []
    for clip in edit('elev')['clips']:
        start = (clip['offset'] + clip['from'] - 1) * SAMPLES_PER_FRAME
        stop = start + clip['frames'] * SAMPLES_PER_FRAME
        piece = scenes[clip['scene']][start:stop].astype(np.float32)
        piece[:720] *= ramp
        piece[-720:] *= ramp[::-1]
        pieces.append(piece)
    return np.concatenate(pieces).astype('<i2')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    scenes = sorted(p.parent.name for p in HERE.glob('*/sound.py'))
    parser.add_argument('name', choices=[*scenes, 'elev'])
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    tmp = out / 'ambience.wav.tmp'
    if args.name == 'elev':
        pcm = cut_elevator(out)
        with wave.open(str(tmp), 'wb') as w:
            w.setparams((2, 2, RATE, len(pcm), 'NONE', 'not compressed'))
            w.writeframes(pcm.tobytes())
        check('elev', tmp)
    else:
        synthesize(args.name, out)
        shutil.copyfile(out / 'sound' / args.name / 'ambience.wav', tmp)
    tmp.replace(out / 'ambience.wav')


if __name__ == '__main__':
    main()
