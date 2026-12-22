"""Check one scene's source images. Fetch missing files only when requested."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
import urllib.request
import zipfile

BUNDLED = Path(__file__).resolve().parents[1] / 'materials'
ROOT = Path(os.environ.get('FILMS_MATERIALS') or BUNDLED).expanduser().resolve()
FILES = json.loads((BUNDLED / 'index.json').read_text())['files']
SCENES = ('show_watchmaker', 'ctl_team', 'show_fishmarket', 'booth', 'bhole', 'elev_a', 'elev_b')


def matches(path, entry):
    if not path.is_file() or path.stat().st_size != entry['size']:
        return False
    digest = hashlib.sha256()
    with path.open('rb') as src:
        for data in iter(lambda: src.read(1 << 20), b''):
            digest.update(data)
    return digest.hexdigest() == entry['sha256']


def download(url, dest):
    request = urllib.request.Request(url, headers={'User-Agent': 'Nanolize-short-films/1.0'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=120) as src, dest.open('wb') as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
            return
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def prepare(missing):
    groups = {}
    for name, entry in missing.items():
        groups.setdefault(entry.get('url'), []).append(name)
    ROOT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        source, staged = Path(tmp) / 'source', Path(tmp) / 'image'
        for url, names in groups.items():
            if url:
                print('Downloading', url, flush=True)
                download(url, source)
            for name in names:
                entry = missing[name]
                if entry.get('bundled'):
                    if ROOT == BUNDLED:
                        raise ValueError(f'Restore {name} from the repository')
                    shutil.copyfile(BUNDLED / name, staged)
                elif 'member' in entry:
                    with zipfile.ZipFile(source) as archive:
                        item = archive.getinfo(entry['member'])
                        if item.file_size != entry['size']:
                            raise ValueError(f'Unexpected size for {item.filename}')
                        with archive.open(item) as src, staged.open('wb') as dst:
                            shutil.copyfileobj(src, dst)
                else:
                    source.replace(staged)
                if not matches(staged, entry):
                    raise ValueError(f'SHA-256 mismatch for {name} from {url}')
                dest = ROOT / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                staged.replace(dest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene', choices=(*SCENES, 'elev', 'all'))
    parser.add_argument('--fetch', action='store_true', help='download missing images')
    args = parser.parse_args()
    scenes = {'all': SCENES, 'elev': ('elev_a', 'elev_b')}.get(args.scene, (args.scene,))
    needed = {name: e for name, e in FILES.items() if not set(scenes).isdisjoint(e['scenes'])}
    missing = {}
    for name, entry in needed.items():
        path = ROOT / name
        if not path.exists():
            missing[name] = entry
        elif not matches(path, entry):
            raise SystemExit(f'Wrong size or SHA-256 for {path}. Move it aside and retry with --fetch.')
    if missing:
        if not args.fetch:
            raise SystemExit(f'{len(missing)} missing in {ROOT}, including {next(iter(missing))}. '
                             f'Run python3 tools/materials.py {args.scene} --fetch')
        prepare(missing)
    label = 'image' if len(needed) == 1 else 'images'
    print(f'{args.scene} — {len(needed)} source {label} verified by SHA-256')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, zipfile.BadZipFile, KeyError) as error:
        raise SystemExit(str(error))
