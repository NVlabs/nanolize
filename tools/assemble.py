"""Assemble the finished edit, applying the original video fades once."""
import json
import os
from pathlib import Path
import subprocess
import sys
import wave

import master
from inputs import digest

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / 'reference'
EDIT = json.loads((REF / 'edit.json').read_text())
INDEX = json.loads((ROOT / 'captions/index.json').read_text())
MASTERS = json.loads((REF / 'masters.json').read_text())


def conform(out):
    # An isolated directory avoids stale frames after a change of edit.
    seq = out / 'sequence'
    seq.mkdir(parents=True, exist_ok=True)
    i = 0
    for part in EDIT['clips']:
        k = part['clip']
        scene, sid = k.split('.S')
        for f in range(part['from'], part['to'] + 1):
            if str(f) in INDEX.get(k, {}):
                p = out / 'printed' / k / f'{f:04d}.png'
            else:
                p = out / 'frames' / scene / f'{int(sid) * 1000 + f:04d}.png'
            i += 1
            if not p.is_file():
                raise FileNotFoundError(p)
            fade = EDIT['tail_fade']
            j = i - (EDIT['body_frames'] - fade)
            if 1 <= j <= fade:
                dst = out / 'faded' / f'{i:06d}.png'
                dst.parent.mkdir(exist_ok=True)
                scale = 1.0 - j / fade
                subprocess.run([os.environ.get('FFMPEG', 'ffmpeg'), '-nostdin', '-v', 'error', '-y',
                                '-i', p, '-vf', 'lutrgb=r=val*%.5f:g=val*%.5f:b=val*%.5f' % ((scale,) * 3),
                                '-frames:v', '1', '-pix_fmt', 'rgb24', dst], check=True)
                p = dst
            link = seq / f'{i:06d}.png'
            if link.is_symlink():
                link.unlink()
            link.symlink_to(os.path.relpath(p, seq))
    for _ in range(EDIT['hold']):
        i += 1
        link = seq / f'{i:06d}.png'
        if link.is_symlink():
            link.unlink()
        link.symlink_to(os.path.relpath(p, seq))
    assert i == EDIT['frames']
    return seq


def encode(out, seq, variants):
    frames = EDIT['frames']
    for i in range(1, frames + 1):
        if not (seq / f'{i:06d}.png').is_file():
            raise SystemExit(f'Missing frame {i} in {seq}')
    if any((seq / f'{i:06d}.png').exists() for i in (0, frames + 1)):
        raise SystemExit('The sequence must start at 000001 and end at 005578')
    directory = out / 'film'
    directory.mkdir(exist_ok=True, parents=True)
    for name in variants:
        low = not name.startswith('4k')
        wav = 'ambience.wav' if name.endswith('_no_music') else 'mix.wav'
        with wave.open(str(out / 'audio' / wav), 'rb') as data:
            if data.getparams()[:4] != (2, 2, 48000, frames * 2000):
                raise ValueError(f'{wav} must contain {frames * 2000} stereo sample pairs at 48 kHz, PCM16')
        dst = directory / ('film_' + name + '.mp4')
        info = master.encode(os.environ.get('FFMPEG', 'ffmpeg'), seq / '%06d.png',
                             out / 'audio' / wav, dst, frames, 20 if low else 16,
                             master.fades(frames / master.FPS), 1920 if low else None)
        if info['rc']:
            raise SystemExit(info['error'])
        sha = digest(dst)
        ref = MASTERS.get(dst.name)
        if ref is None:
            print(dst, info, sha, 'use verify-film for stream hashes')
        else:
            print(dst, info, sha, 'exact match' if sha == ref['sha256'] else 'different bytes')


if __name__ == '__main__':
    out = Path(sys.argv[1])
    seq = conform(out) if sys.argv[2] == '-' else Path(sys.argv[2])
    encode(out, seq, sys.argv[3:])
