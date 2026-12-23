"""Extract the README stills from the final 24 fps master."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

COVER = 2943
SHOTS = [55, 248, 919, 1459, 1748, 2354, 2706, 3127, 3549, 4137, 4813, 5224]
FF = os.environ.get('FFMPEG', 'ffmpeg')


def frame(movie, n, dst, width):
    cmd = [FF, '-v', 'error', '-nostdin', '-y', '-threads', '3', '-ss', f'{(n - 1) / 24:.8f}',
           '-i', movie, '-map', '0:v:0', '-frames:v', '1', '-map_metadata', '-1',
           '-vf', f'scale={width}:-2:flags=lanczos:in_color_matrix=bt709:out_color_matrix=bt601',
           '-threads:v', '2', '-fflags', '+bitexact', '-flags:v', '+bitexact']
    if dst.suffix == '.jpg':
        cmd += ['-q:v', '2', '-pix_fmt', 'yuvj444p']
    subprocess.run(cmd + [dst], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('movie', type=Path)
    parser.add_argument('target', type=Path)
    args = parser.parse_args()
    args.target.mkdir(exist_ok=True, parents=True)
    frame(args.movie, COVER, args.target / 'cover.jpg', 1600)
    with tempfile.TemporaryDirectory() as tmp:
        for i, n in enumerate(SHOTS, 1):
            frame(args.movie, n, Path(tmp) / f'{i:02d}.png', 480)
        subprocess.run([FF, '-v', 'error', '-nostdin', '-y', '-start_number', '1',
                        '-i', Path(tmp) / '%02d.png', '-map_metadata', '-1', '-frames:v', '1',
                        '-vf', 'tile=4x3:padding=4:color=black', '-q:v', '2', '-pix_fmt', 'yuvj444p',
                        '-fflags', '+bitexact', '-flags:v', '+bitexact', args.target / 'shots.jpg'], check=True)


if __name__ == '__main__':
    main()
