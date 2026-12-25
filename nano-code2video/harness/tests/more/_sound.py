# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the tests of the sound made after the picture share: the fake scene (_scene.py) with the plug that carries
out the sound's two code tasks for real (_sound_plug.py), and small readers."""
import hashlib
import json
import os
import subprocess
import sys
import wave
from pathlib import Path

here = Path(__file__).resolve().parent
bad = []


def true(name, cond, note=''):
    print('%-86s %s %s' % (name, 'ok' if cond else 'FAIL', '' if cond else str(note)[:1500]), flush=True)
    if not cond:
        bad.append(name)


def end():
    print('FAILED: %s' % bad if bad else 'all ok')
    sys.exit(1 if bad else 0)


def scene(tree, run, config=None, fake=None, plug=None, kill=None, driver=True):
    """Run the fake scene on `run`, or start it again there. config: keys of a new run (the farm then renders every
    frame). fake: a fault of the stand-in sound session (PILOT_FAKE_SOUND). plug: SOUND_PLUG. kill: a kill point of
    _scene.py. Returns (the RESULT line as a dict, or None when the process was killed; all it printed)."""
    env = dict(os.environ, CASE='healthy')
    for k in ('KILL', 'GFX', 'SIZE', 'CONFIG', 'PILOT_FAKE_SOUND', 'SOUND_PLUG', 'PLUG'):
        env.pop(k, None)
    if driver:
        env['PLUG'] = str(here / '_sound_plug.py')
    if config is not None:
        env['CONFIG'] = json.dumps(dict(dict(farm_frames=None), **config))
    if fake:
        env['PILOT_FAKE_SOUND'] = fake
    if plug:
        env['SOUND_PLUG'] = json.dumps(plug)
    if kill:
        env['KILL'] = kill
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=800)
    line = [x for x in p.stdout.splitlines() if x.startswith('RESULT ')]
    if kill:
        assert p.returncode == -9 and 'KILL' in p.stdout, 'the scene was to be killed at %s: exit %s\n%s' % (kill, p.returncode, p.stdout[-3000:])
        return None, p.stdout
    assert line, 'the scene left no result: exit %s\n%s' % (p.returncode, p.stdout[-4000:])
    return json.loads(line[-1][7:]), p.stdout


def rd(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return default


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pairs(p):
    with wave.open(str(p)) as w:
        return w.getnframes()


def peak(p):
    """The largest step of a 16 bit file."""
    import numpy as np
    with wave.open(str(p)) as w:
        raw = w.readframes(w.getnframes())
    return int(np.abs(np.frombuffer(raw, '<i2').astype(int)).max()) if raw else 0


def flip(path):
    """One sample of a 16 bit file, changed by four steps."""
    with wave.open(str(path), 'rb') as f:
        par, raw = f.getparams(), bytearray(f.readframes(f.getnframes()))
    raw[2000] ^= 4
    with wave.open(str(path), 'wb') as f:
        f.setparams(par)
        f.writeframes(bytes(raw))


def tasks(run):
    return {p.stem: rd(p) for p in sorted((Path(run) / 'tasks').glob('*.json'))}


def prompt(run, name):
    return (Path(run) / 's' / name / 'PROMPT.md').read_text()


def lines(text, word='late sound:'):
    return [x for x in text.splitlines() if word in x]
