"""Rebuild both soundscapes and reproduce the original two-scene edit at 48 kHz."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import wave
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]).resolve()
expected = {p: h for h, p in (line.split() for line in (ROOT/'reference/masters.sha256').read_text().splitlines())}


def check_audio(p):
    label = p.relative_to(OUT).as_posix()
    equal = hashlib.sha256(p.read_bytes()).hexdigest() == expected[label]
    print(label, 'exact SHA-256 match' if equal else 'differs from production, check NumPy and Python versions', flush=True)


def make_track(scene):
    # Both original scripts write next to themselves, including their analysis notes.
    d = OUT/'sound'/scene
    d.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT/'sound'/scene/'sound.py', d/'sound.py')
    shutil.copyfile(ROOT/'docs'/scene/'SOUNDNOTES.md', d/'SOUNDNOTES.md')
    with (d/'synthesis.log').open('w') as log:
        subprocess.run([sys.executable, '-B', d/'sound.py'], cwd=d, stdout=log, check=True)
    p = d/'ambience.wav'
    check_audio(p)
    with wave.open(str(p),'rb') as w:
        if (w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getnframes()) != (48000,2,2,720000):
            raise ValueError('unexpected track format or length: ' + str(p))
        return np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32).reshape(-1,2)


a,b = [make_track(s) for s in ('lb_a','lb_b')]
# The original cut overlaps the two tracks by 250 ms, then pads the tail to 30 s.
x = int(.25 * 48000)
ramp = np.linspace(0, 1, x, dtype=np.float32)[:,None]
samples = np.concatenate([a[:-x], a[-x:] * (1 - ramp) + b[:x] * ramp, b[x:], np.zeros((x,2), np.float32)])
target = OUT/'film/ambience.wav'
target.parent.mkdir(parents=True, exist_ok=True)
with wave.open(str(target.with_suffix('.tmp')), 'wb') as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(48000)
    w.writeframes(np.clip(samples,-32768,32767).astype(np.int16).tobytes())
target.with_suffix('.tmp').replace(target)
check_audio(target)
