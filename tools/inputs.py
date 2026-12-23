"""Verify local inputs or retrieve missing files from their authors."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / 'assets/inputs.json').read_text())


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for part in iter(lambda: stream.read(1 << 20), b''):
            h.update(part)
    return h.hexdigest()


def verify_public_4k(path):
    """Compare encoded packets independently of MP4 headers and metadata."""
    expected = (ROOT / 'reference/public-4k.streamhash').read_text().splitlines()
    cmd = [os.environ.get('FFMPEG', 'ffmpeg'), '-nostdin', '-v', 'error', '-i', str(path),
           '-map', '0:v:0', '-map', '0:a:0', '-c', 'copy', '-f', 'streamhash', '-hash', 'sha256', '-']
    actual = subprocess.check_output(cmd, text=True).splitlines()
    if actual != expected:
        raise SystemExit(f'Encoded picture or audio stream differs from the reference in {path}')


def matches(path, row):
    return (path.is_file() and not path.is_symlink() and path.stat().st_size == row['bytes']
            and digest(path) == row['sha256'])


def verify():
    missing = [f for f, row in MANIFEST.items() if not matches(ROOT / f, row)]
    if missing:
        raise SystemExit('Missing or changed inputs\n' + '\n'.join(missing))
    print(len(MANIFEST), 'external inputs verified')


def derive(source, dest, row, name):
    if row['provider'] == 'ambientCG':
        with zipfile.ZipFile(source) as z:
            for info in z.infolist():
                if info.file_size == row['bytes']:
                    data = z.read(info)
                    if hashlib.sha256(data).hexdigest() == row['sha256']:
                        dest.write_bytes(data)
                        return
        raise ValueError('Expected map not found in archive')
    if row['provider'] == 'NASA':
        from PIL import Image
        import numpy as np
        if digest(source) != row['source_sha256']:
            raise ValueError('Unexpected source grid')
        Image.MAX_IMAGE_PIXELS = 21600 * 10800
        with Image.open(source) as img:
            size = (8192, 4096)
            lanczos = Image.Resampling.LANCZOS
            if 'moon_disp' in name:
                heights = np.asarray(img).astype(np.float32)
                small = Image.fromarray(heights).resize((4096, 2048), lanczos)
                pixels = np.clip(np.asarray(small), 0, 65535).astype(np.uint16)
                Image.fromarray(pixels).save(dest, format='TIFF')
            elif 'earth_water' in name:
                depth = np.asarray(img.convert('L'))
                land = int(depth[2700, 12000])
                mask = (np.abs(depth.astype(np.int16) - land) > 2).astype(np.uint8) * 255
                Image.fromarray(mask).resize(size, lanczos).save(dest, format='PNG')
            elif 'earth_topo' in name:
                if img.mode not in ('L', 'I;16'):
                    img = img.convert('L')
                img.resize(size, lanczos).save(dest, format='PNG')
            else:
                mode = 'L' if 'clouds' in name else 'RGB'
                img.convert(mode).resize(size, lanczos).save(dest, format='JPEG', quality=92)
    else:
        shutil.copyfile(source, dest)


def fetch(local=None):
    errors = []
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        cache = {}
        for name, row in MANIFEST.items():
            target = ROOT / name
            if matches(target, row):
                continue
            try:
                if target.exists() or target.is_symlink():
                    raise FileExistsError('Move the incorrect file aside first')
                target.parent.mkdir(exist_ok=True, parents=True)
                work = Path(tmp) / 'next'
                print('Preparing', name, flush=True)
                if local is not None:
                    shutil.copyfile(local / name, work)
                else:
                    url = row['source']
                    if url not in cache:
                        path = Path(tmp) / str(len(cache))
                        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Apollo 11 film reconstruction)'})
                        with urllib.request.urlopen(req, timeout=180) as src, path.open('wb') as out:
                            shutil.copyfileobj(src, out, 1 << 20)
                        cache[url] = path
                    derive(cache[url], work, row, name)
                if not matches(work, row):
                    raise ValueError('SHA-256 or file size differs')
                os.link(work, target)
                work.unlink()
            except Exception as exc:
                errors.append(f'{name}  {exc}')
        if errors:
            raise SystemExit('Could not install some files. See README for offline input installation.\n' + '\n'.join(errors))
    verify()


if __name__ == '__main__':
    if sys.argv[1:] == ['check']:
        verify()
    else:
        fetch(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None)
