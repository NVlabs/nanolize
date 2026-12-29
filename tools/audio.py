"""Synthesize the scene ambience and join it on the picture timeline."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import master

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / 'reference'
SOUND = ROOT / 'sound'
EDIT = json.loads((REF / 'edit.json').read_text())
TRACKS = json.loads((REF / 'sound.json').read_text())


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def assemble(paths, dest):
    dest.mkdir(exist_ok=True, parents=True)
    segs = [(c['clip'][0], c['audio_start'], c['frames'] * 2000) for c in EDIT['clips']]
    tracks = {key: master.read_wav(path) for key, path in paths.items()}
    bed, steps = master.ambience(segs, tracks)
    assert len(bed) == EDIT['frames'] * 2000
    master.save_wav(dest / 'ambience.wav', bed)
    print('ambience.wav', digest(dest / 'ambience.wav'))


def synthesize(key, dest):
    work = dest / 'stems' / key
    work.mkdir(exist_ok=True, parents=True)
    script = work / 'sound.py'
    shutil.copyfile(SOUND / (key + '.py'), script)
    (work / 'SOUNDNOTES.md').write_text('# Scene ' + key + '\n')
    with (work / 'synthesis.log').open('w') as log:
        subprocess.run([sys.executable, '-B', script], cwd=work, check=True,
                       stdout=log, stderr=subprocess.STDOUT)
    wav = work / 'ambience.wav'
    if key == 'H':
        # Alternate direction over four 42-frame loops under the eclipse.
        a = master.read_wav(wav)
        assert len(a) == 1230000
        tail = a[-84000:]
        master.save_wav(wav, np.concatenate([a, tail[::-1], tail, tail[::-1], tail]))
    print(key, digest(wav), 'match' if digest(wav) == TRACKS[key]['sha256'] else 'different', flush=True)
    return wav


if __name__ == '__main__':
    target = Path(sys.argv[1]).resolve()
    inputs = {key: synthesize(key, target) for key in TRACKS}
    assemble(inputs, target)
