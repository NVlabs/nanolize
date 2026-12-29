"""Verify and install the 47 offline scene inputs."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / 'assets/inputs.json').read_text())


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for part in iter(lambda: stream.read(1 << 20), b''):
            h.update(part)
    return h.hexdigest()


def matches(path, row):
    return (path.is_file() and not path.is_symlink() and path.stat().st_size == row['bytes']
            and digest(path) == row['sha256'])


def verify():
    missing = [f for f, row in MANIFEST.items() if not matches(ROOT / f, row)]
    if missing:
        raise SystemExit('Missing or changed inputs\n' + '\n'.join(missing))
    print(len(MANIFEST), 'external inputs verified')


def fetch(local):
    errors = []
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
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
                shutil.copyfile(local / name, work)
                if not matches(work, row):
                    raise ValueError('SHA-256 or file size differs')
                os.link(work, target)
                work.unlink()
            except Exception as exc:
                errors.append(f'{name}  {exc}')
        if errors:
            raise SystemExit('Could not install some files. See README for offline installation.\n' + '\n'.join(errors))
    verify()
