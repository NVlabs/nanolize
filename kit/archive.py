"""Resolve the map, eclipse table, type and motion data by ID."""
import hashlib
import json
from pathlib import Path


def digest(file):
    h = hashlib.sha256()
    with open(file, 'rb') as stream:
        for data in iter(lambda: stream.read(1 << 20), b''):
            h.update(data)
    return h.hexdigest()


def path_of(manifest, key):
    m = Path(manifest)
    row = next(i for i in json.loads(m.read_text())['items'] if i['id'] == key)
    path = m.parent / row['file']
    if digest(path) != row['sha256']:
        raise ValueError(f'Incorrect input for {key}')
    return str(path)


def admitted(manifest):
    rows = json.loads(Path(manifest).read_text())['items']
    return {row['sha256']: row for row in rows if path_of(manifest, row['id'])}
