"""Synthesize each scene, follow the sound edit and optionally add the supplied score."""
import hashlib
import json
import os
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


FF = os.environ.get('FFMPEG', 'ffmpeg')
SCORE = SOUND / 'music/score.mp3'
RATE, PF = master.RATE, master.PER_FRAME


def music_edit(dest):
    """Repeat bars 17 to 20. Keep overshoots until the final limiter."""
    raw = subprocess.run([FF, '-nostdin', '-v', 'error', '-i', str(SCORE), '-vn',
                          '-f', 'f32le', '-ac', '2', '-ar', str(RATE), '-'],
                         check=True, stdout=subprocess.PIPE)
    a = np.frombuffer(raw.stdout, '<f4').reshape(-1, 2)
    if len(a) != 10_295_297:
        raise ValueError('Unexpected score length. Check MP3 gapless decoding.')
    d, l, h = 561951, 2810352 - 720, 2810352 + 720
    r = np.linspace(0, 1, 1440, dtype=np.float32)[:, None] * np.pi / 2
    cut = np.concatenate([a[:l], a[l:h] * np.cos(r) + a[l-d:h-d] * np.sin(r), a[h-d:]])
    cut.astype('<f4').tofile(dest / 'music_edit.f32le')
    return cut * 32768.0


def repair(a):
    """Extend J.S4 by 70 frames and let J.S6 run for another 36 frames."""
    N_OLD, MORE, JS4_AT, JS4_OLD, GROW = 5001, 36, 4620, 88, 70
    N, rate = N_OLD + MORE, RATE
    pf = rate // 24
    assert rate == 48000 and len(a) == N_OLD * pf, (rate, len(a))
    cut = (JS4_AT + JS4_OLD - 1) * pf                 # the sample after the last frame of the old J.S4
    x = int(0.06 * rate)
    quiet = a[(JS4_AT + 36 - 1) * pf: cut]            # frames 37-88 of the old J.S4: 52 frames of the quiet after the cutoff
    ramp = np.linspace(0, 1, x, dtype=np.float32)[:, None]


    def join(u, v):
        """u then v, with an equal-power crossfade of x samples that costs no length (v gives x samples more)."""
        return np.concatenate([u[:-x], u[-x:] * np.cos(ramp * np.pi / 2) + v[:x] * np.sin(ramp * np.pi / 2), v[x:]])


    ins = quiet
    while len(ins) < GROW * pf + 2 * x:
        ins = join(ins, quiet)
    ins = ins[:GROW * pf + 2 * x]                     # the gap and one crossfade at each of its ends
    rest = a[cut: (N - GROW) * pf]                    # J.S5 and J.S6, the last 70 - MORE frames of J.S6 left off
    out = join(join(a[:cut], ins), rest)              # the first sample of J.S5 lands exactly 70 frames later than it was
    assert len(out) == N * pf, (len(out), N * pf)
    return np.round(out)


def assemble(paths, dest, music=False):
    tracks = {key: master.read_wav(path) for key, path in paths.items()}
    for name in ('launch', 'original'):
        parts = json.loads((REF / ('sound-' + name + '.json')).read_text())
        segs = [(e['clip'].split('.')[0], e['audio_start'], e['frames'] * PF) for e in parts]
        bed = master.ambience(segs, tracks)[0]
        master.save_wav(dest / (name + '-ambience.wav'), bed)
        if name == 'original' and music:
            old = master.mix(bed, master.decode_music(SCORE, FF), -14.0)[0]
            master.save_wav(dest / 'original-mix.wav', old)
    master.save_wav(dest / 'revision-ambience.wav', repair(master.read_wav(dest / 'original-ambience.wav')))
    a = master.read_wav(dest / 'launch-ambience.wav')
    b = master.read_wav(dest / 'revision-ambience.wav')[1546 * PF:]
    k, nt = EDIT['frames'], TRACKS['T']['frames']
    x = int(master.XFADE_MS / 1000 * RATE)
    if len(a) > x and len(b) > x:
        r = np.linspace(0, 1, x, dtype=np.float32)[:, None]
        a[-x:] *= np.cos(r * np.pi / 2)
        b[:x] *= np.sin(r * np.pi / 2)
    parts = [a, b, master.exact(tracks['T'], nt)]
    t = EDIT['tail_fade'] * PF
    b[-t:] *= np.linspace(1, 0, t, dtype=np.float32)[:, None]
    amb = master.exact(np.concatenate(parts), k)
    t = min(len(amb), int(0.6 * RATE))                  # the last ambience ends with the film's last moving picture
    amb[(k - EDIT['hold']) * PF - t:(k - EDIT['hold']) * PF] *= np.linspace(1, 0, t, dtype=np.float32)[:, None]
    master.save_wav(dest / 'ambience.wav', amb)

    if not music:
        return
    score = music_edit(dest)
    want = k * PF
    whole = master.exact(score, k)
    mix = (whole + amb * (10 ** (master.AMBIENCE_DB / 20))) * (10 ** (-1.5 / 20))
    # limiter: ffmpeg's look-ahead limiter on the float mix; only what goes over the ceiling is touched
    ceil = 10 ** (-1.5 / 20)
    lim = subprocess.run([FF, '-nostdin', '-v', 'error', '-f', 'f32le', '-ar', str(RATE), '-ac', '2', '-i', '-',
                          '-af', 'alimiter=limit=%.4f:attack=5:release=60:level=false:asc=true:latency=true' % ceil, '-f', 'f32le', '-'],
                         input=(mix / 32768.0).astype('<f4').tobytes(), capture_output=True, timeout=600)
    if lim.returncode or len(lim.stdout) != want * 8:
        sys.exit('the limiter failed: %d bytes of %d: %s' % (len(lim.stdout), want * 8, lim.stderr.decode(errors='replace')[-300:]))
    out = np.frombuffer(lim.stdout, np.float32).reshape(-1, 2) * 32768.0
    master.save_wav(dest / 'mix.wav', out)


def synthesize(key, dest):
    work = dest / 'stems' / key
    work.mkdir(exist_ok=True, parents=True)
    script = work / 'sound.py'
    shutil.copyfile(SOUND / (key + '.py'), script)
    if key == 'J':
        # The original hinge sound reads J_PROBES as a literal via ast.
        shutil.copyfile(ROOT / 'kit/shared.py', work / 'shared.py')
    (work / 'SOUNDNOTES.md').write_text('# Scene ' + key + '\n')
    with (work / 'synthesis.log').open('w') as log:
        subprocess.run([sys.executable, '-B', script], cwd=work, check=True,
                       stdout=log, stderr=subprocess.STDOUT)
    wav = work / 'ambience.wav'
    print(key, digest(wav), 'match' if digest(wav) == TRACKS[key]['sha256'] else 'different', flush=True)
    return wav


if __name__ == '__main__':
    target = Path(sys.argv[1]).resolve()
    inputs = {key: synthesize(key, target) for key in TRACKS}
    assemble(inputs, target, '--with-music' in sys.argv)
