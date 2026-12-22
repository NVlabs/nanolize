"""Assemble the production edit from scene PNGs and a 48 kHz stereo soundtrack."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import wave

REFERENCE = Path(__file__).resolve().parents[1] / 'reference'


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(2**20), b''):
            h.update(chunk)
    return h.hexdigest()


def sequence(edit):
    """Clip bounds and timeline positions are one-based and inclusive."""
    count = 0
    for cut in edit['clips']:
        first, last = cut['from'], cut['to']
        if (first < 1 or last < first or last - first + 1 != cut['frames']
                or cut['start'] != count + 1):
            raise ValueError(f'Invalid edit at frame {count + 1}')
        base = 1000 * int(cut['shot'][1:])
        for number in range(first, last + 1):
            count += 1
            yield Path(cut['scene']) / f'{base + number:04d}.png'
    if count != edit['frames']:
        raise ValueError(f"Expected {edit['frames']} frames, got {count}")


def encode(film, frames, out):
    ref = REFERENCE / film
    edit = json.loads((ref / 'edit.json').read_text())
    sound = out / 'ambience.wav'
    if not sound.is_file():
        raise SystemExit(f'Run the sound step first. Missing {sound}')
    with wave.open(str(sound), 'rb') as track:
        params = (track.getframerate(), track.getnchannels(), track.getsampwidth(), track.getnframes())
        if params != (48000, 2, 2, 2000 * edit['frames']):
            raise SystemExit(f'The audio format or length disagrees with the edit for {film}')
    expected = {name: h for h, name in (row.split() for row in (ref / 'masters.sha256').read_text().splitlines())}
    fade = 'null'
    if edit['fades']:
        fade = 'fade=t=in:st=0:d=0.4,fade=t=out:st=%.3f:d=0.6' % (edit['frames'] / 24 - .6)
    with tempfile.TemporaryDirectory(prefix='seq-', dir=out) as tmp:
        seq = Path(tmp)
        for i, relative in enumerate(sequence(edit), start=1):
            source = frames / relative
            if not source.is_file() or source.stat().st_size == 0:
                raise SystemExit(f'Missing frame {source}')
            (seq / f'{i:06d}.png').symlink_to(source.resolve())
        # Use the x264 thread counts recorded in the original video streams.
        for name, prefix, crf, threads in [('film_4k.mp4', '', 16, 67),
                                            ('film_1080.mp4', 'scale=1920:-2:flags=lanczos,', 20, 34)]:
            target = out / name
            temp = seq / name
            cmd = [os.environ.get('FFMPEG', 'ffmpeg'), '-y', '-loglevel', 'error',
                   '-framerate', '24', '-i', str(seq / '%06d.png'), '-i', str(sound),
                   '-vf', prefix + fade + ',format=yuv420p', '-c:v', 'libx264', '-preset', 'medium',
                   '-crf', str(crf), '-pix_fmt', 'yuv420p', '-threads:v', str(threads),
                   '-af', 'apad', '-c:a', 'aac', '-b:a', f"{edit['aac_kbps']}k", '-shortest',
                   '-movflags', '+faststart', str(temp)]
            print('Encoding', target, flush=True)
            subprocess.run(cmd, check=True)
            temp.replace(target)
            digest = sha256(target)
            print(name, digest, 'matches original' if digest == expected[name] else 'different bitstream', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--film', required=True, choices=sorted(p.parent.name for p in REFERENCE.glob('*/edit.json')))
    parser.add_argument('--frames', type=Path, required=True, help='Parent of the scene directories')
    parser.add_argument('--out', type=Path, required=True, help='Film directory containing ambience.wav')
    args = parser.parse_args()
    encode(args.film, args.frames, args.out)
