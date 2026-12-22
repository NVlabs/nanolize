"""Cut the production edit from two directories of PNG frames and the synthesized WAV."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--frames', type=Path, required=True, help='parent of lb_a/1001.png … lb_b/3120.png')
p.add_argument('--out', type=Path, required=True, help='film folder containing ambience.wav')
args = p.parse_args()
ff = os.environ.get('FFMPEG', 'ffmpeg')
timeline = json.loads((ROOT/'reference/edit.json').read_text())
sound = args.out/'ambience.wav'
if not sound.is_file():
    raise SystemExit(f'Run the sound step first. Missing {sound}')
expected = {name: h for h,name in (row.split() for row in (ROOT/'reference/masters.sha256').read_text().splitlines())}
with tempfile.TemporaryDirectory(prefix='seq-', dir=args.out) as tmp:
    seq = Path(tmp)
    count = 0
    for c in timeline:
        if c['start'] != count+1:
            raise ValueError('discontinuous edit')
        for frame in range(1,c['frames']+1):
            fid = int(c['shot'][1:])*1000 + frame
            f = args.frames/c['scene']/f'{fid:04d}.png'
            if not f.is_file() or f.stat().st_size == 0:
                raise SystemExit(f'Missing frame {f}')
            count += 1
            (seq/f'{count:06d}.png').symlink_to(f.resolve())
    if count != 720:
        raise SystemExit(f'Expected 720 frames, got {count}')
    fade = 'fade=t=in:st=0:d=0.4,fade=t=out:st=%.3f:d=0.6' % (count/24-.6)
    # Use the actual x264 worker counts from the production streams even on a host with fewer cores.
    for name, prefix, crf, threads in [('film_4k.mp4','',16,67),('film_1080.mp4','scale=1920:-2:flags=lanczos,',20,34)]:
        target = args.out/name
        temp = seq/name
        cmd = [ff,'-y','-loglevel','error','-framerate','24','-i',str(seq/'%06d.png'),'-i',str(sound),
               '-vf',prefix+fade+',format=yuv420p','-c:v','libx264','-preset','medium','-crf',str(crf),
               '-pix_fmt','yuv420p','-threads:v',str(threads),'-c:a','aac','-b:a','192k','-shortest',
               '-movflags','+faststart',str(temp)]
        print('Encoding',target,flush=True)
        subprocess.run(cmd,check=True)
        temp.replace(target)
        h = hashlib.sha256()
        with target.open('rb') as f:
            for chunk in iter(lambda:f.read(2**20),b''):
                h.update(chunk)
        equal = h.hexdigest() == expected['film/'+name]
        print(name, h.hexdigest(), 'matches original' if equal else 'different bitstream',flush=True)
