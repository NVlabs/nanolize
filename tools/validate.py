"""Offline structural checks for the source, camera ranges, captions and sound edit."""
from pathlib import Path
import json

from inputs import digest, MANIFEST, ROOT

REF = ROOT / 'reference'


def read(p):
    return json.loads(p.read_text())


def check(ok, name):
    if not ok:
        raise ValueError(name)


def main():
    for base in ('film', 'kit', 'tools', 'scenes', 'sound'):
        for p in (ROOT / base).rglob('*.py'):
            compile(p.read_text(), str(p), 'exec')
    shots = read(REF / 'shots.json')
    sound = read(REF / 'sound.json')
    batches = read(REF / 'batches.json')
    stats = read(REF / 'luminance.json')
    edit = read(REF / 'edit.json')
    cap = read(ROOT / 'captions/index.json')
    check(len(shots) == 43 and set(stats) == set(shots), 'shots')
    check(len(batches) == 737 and all(b['shot'] in shots for b in batches), 'render batches')
    check(len(cap) == 8 and len(edit['clips']) == 44 and edit['fps'] == 24, 'edit structure')
    check(edit['frames'] == 4486, 'sequence')
    for a in 'ABCDEFGHIJKL':
        d = ROOT / 'scenes' / a
        check((d / 'base.py').is_file() and (ROOT / 'sound' / (a + '.py')).is_file(), a)
        for part in read(d / 'regions.json'):
            check((d / ('region_' + part['id'].lower() + '.py')).is_file(), part['id'])
    for key, row in shots.items():
        a, s = key.split('.')
        n = row['frames']
        d = ROOT / 'scenes' / a
        contract = next(i for i in read(d / 'contracts.json')['shots'] if i['id'] == s)
        check(n == contract['frames'] == len(stats[key]), key)
        check(a in 'KL' or (d / ('shot_' + s.lower() + '.py')).is_file(), key)
        frames = sorted(f for b in batches if b['shot'] == key for f in b['frames'])
        check(frames == list(range(1, n + 1)), 'render coverage ' + key)
        check(row['kit'] in ('manual', 'shared', 'detail'), 'shot profile ' + key)
        check(row['lock']['samples'] == 2048 and row['lock']['time_limit'] > 0, 'sampling ' + key)
    check(sum(s['frames'] for s in shots.values()) == 4866, 'raw frame count')
    for k, frames in cap.items():
        layout = read(ROOT / 'captions' / (k + '.json'))
        shown = {f for item in layout['items'] for f, v in item['per'].items() if v['o'] > 0}
        check(shown == set(frames), k + ' caption windows')
        for h in set(frames.values()):
            check(digest(ROOT / 'captions/layers' / (h + '.png')) == h, k + ' graphic')
        for f in layout['fonts']:
            check((ROOT / f['file']).is_file() and (ROOT / f['licence']).is_file(), f['file'])
    total = printed = 0
    check(set(c['clip'] for c in edit['clips']) == set(shots), 'unused or missing shots')
    for c in edit['clips']:
        k = c['clip']
        a, s = k.split('.')
        first, last = c['from'], c['to']
        check(1 <= first <= last <= shots[k]['frames'], k + ' trim')
        check(c['frames'] == last - first + 1, k + ' length')
        check(c['audio_start'] == 2000 * (sound[a]['offsets'][s] + first - 1), k + ' sound offset')
        total += c['frames']
        printed += sum(str(i) in cap.get(k, {}) for i in range(first, last + 1))
    check(total == 4486 and printed == 622, 'picture duration')
    check(total * 2000 == 8972000, 'ambience length')
    for name in ['archive', 'mocap']:
        for i in read(ROOT / 'assets' / name / 'MANIFEST.json')['items']:
            path = 'assets/' + name + '/' + i['file']
            sha = MANIFEST[path]['sha256'] if path in MANIFEST else digest(ROOT / path)
            check(sha == i['sha256'], path)
    for item in read(ROOT / 'assets/index.json')['items']:
        for v in item['files'].values():
            check('assets/' + v in MANIFEST, v)
    check(len(MANIFEST) == 47, 'external manifest')
    print('43 shots, 4,866 source frames, 4,486 scene frames, 622 caption frames')


if __name__ == '__main__':
    main()
