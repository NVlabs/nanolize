"""Offline structural checks for the source, camera ranges, captions and sound edit."""
from pathlib import Path
import json
import re
import zipfile

from inputs import digest, MANIFEST, ROOT

REF = ROOT / 'reference'


def read(p):
    return json.loads(p.read_text())


def check(ok, name):
    if not ok:
        raise ValueError(name)


def main():
    for base in ('kit', 'tools', 'scenes', 'sound'):
        for p in (ROOT / base).rglob('*.py'):
            compile(p.read_text(), str(p), 'exec')
    shots = read(REF / 'shots.json')
    sound = read(REF / 'sound.json')
    batches = read(REF / 'sessions.json')
    stats = read(REF / 'luminance.json')
    seq = read(REF / 'sequence.json')
    edit = read(REF / 'edit.json')
    cap = read(ROOT / 'captions/index.json')
    masters = read(REF / 'masters.json')
    check(len(shots) == 57 and set(stats) == set(shots), 'shots')
    renders = read(REF / 'render-check.json')
    check(set(renders['shots']) == set(shots), 'render comparison coverage')
    check([r['frame'] for r in renders['title_probes']] == [7, 66, 140], 'title probes')
    for result in [*renders['shots'].values(), *renders['title_probes']]:
        check(all(re.fullmatch('[0-9a-f]{64}', result[key]) for key in ('original_png', 'rebuild_png')),
              'render comparison digests')
        check((result['psnr_db'] is None) == (result['max_abs_error'] == 0), 'render comparison metrics')
    check(len(batches) == 604 and all(b['shot'] in shots for b in batches), 'render sessions')
    check(len(cap) == 7 and len(edit['clips']) == 59 and edit['fps'] == 24, 'edit structure')
    check(len(seq) == edit['frames'] == 5578 and all(re.fullmatch('[0-9a-f]{64}', h) for h in seq), 'sequence')
    for a in set(k.split('.')[0] for k in shots):
        d = ROOT / 'scenes' / a
        check((d / 'base.py').is_file() and (ROOT / 'sound' / (a + '.py')).is_file(), a)
        for part in read(d / 'regions.json'):
            check((d / ('region_' + part['id'].lower() + '.py')).is_file(), part['id'])
    for key, row in shots.items():
        a, s = key.split('.')
        n = row['frames']
        d = ROOT / 'scenes' / a
        contract = next(i for i in read(d / 'contracts.json')['shots'] if i['id'] == s)
        check(n == contract['frames'], key)
        check(renders['shots'][key]['frame'] == (n + 1) // 2, 'midpoint ' + key)
        check(a == 'T' or (d / ('shot_' + s.lower() + '.py')).is_file(), key)
        frames = sorted(f for b in batches if b['shot'] == key for f in b['frames'])
        check(frames == sorted(map(int, stats[key])) and set(range(1, n + 1)).issubset(frames), 'render coverage ' + key)
        blend = read(REF / 'blends' / (key + '.json'))
        check(blend['scene']['frames'] == [1, n], 'scene length ' + key)
        check(blend['lock']['samples'] == 2048 and blend['lock']['time_limit'] > 0, 'sampling ' + key)
    check(sum(s['frames'] for s in shots.values()) == 5635, 'raw frame count')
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
        check(first <= last and all(str(f) in stats[k] for f in range(first, last + 1)), k + ' trim')
        check(c['frames'] == last - first + 1, k + ' length')
        total += c['frames']
        printed += sum(str(i) in cap.get(k, {}) for i in range(first, last + 1))
    check(total == 5458 and printed == 614 and total + edit['hold'] == 5578, 'picture duration')
    check(edit['launch_frames'] == 1827 and edit['body_frames'] == 5318 and edit['tail_fade'] == 14,
          'launch and title joins')
    check(edit['hold'] == 120 and seq[-121:] == [seq[-1]] * 121, 'hold')
    check(all(stats['T.S1'][str(i)][0] == 0 for i in range(66, 71)), 'black frames before credits')
    check(sum(len(r['frames']) for r in batches) == 5657, 'source frames with handles')
    check(sum(bool(r['look']) for r in shots.values()) == 29, 'lighting passes')
    check([b['frames'] for b in batches if b['shot'] == 'J.S4'] ==
          [list(range(i, 159, 8)) for i in range(1, 9)], 'manual render order')
    check(len(sound) == 16 and len(masters) == 10, 'stems and masters')
    for name in ('mix.wav', 'ambience.wav'):
        check(masters[name]['pairs'] == edit['frames'] * 2000, name)
    check(masters['music_edit.f32le']['pairs'] == 10857248, 'edited score')
    for name, info in masters.items():
        if name.endswith('.mp4'):
            check(info['frames'] == edit['frames'] and info['fps'] == 24, name)
    for track in sound:
        check((ROOT / 'sound' / (track + '.py')).is_file(), track)
    for name, count, length in [('original', 48, 5001), ('launch', 24, 1827)]:
        cuts = read(REF / ('sound-' + name + '.json'))
        check(len(cuts) == count and sum(t['frames'] for t in cuts) == length, name)
        for t in cuts:
            sc, sid = t['clip'].split('.')
            check(t['frames'] == t['to'] - t['from'] + 1, t['clip'])
            start = sound[sc]['offsets'][sid] + t['from'] - 1
            check(t['audio_start'] == start * 2000, t['clip'] + ' audio offset')
    check(len(MANIFEST) == 52 and sum(r['bytes'] for r in MANIFEST.values()) == 339653141, 'input manifest')
    for item in read(ROOT / 'assets/mocap/MANIFEST.json')['items']:
        check(MANIFEST['assets/mocap/' + item['file']]['sha256'] == item['sha256'], item['id'])
    for item in read(ROOT / 'assets/index.json')['items']:
        for v in item['files'].values():
            check('assets/' + v in MANIFEST, v)
    for name in MANIFEST:
        check(name.startswith('assets/') and '..' not in Path(name).parts, name)
    cables = ROOT / 'scenes/LB'
    order = read(cables / 'cable-order.json')
    for i in range(1, 7):
        rows = order[f'S{i}']
        check([len(set(row)) for row in rows] == [34, 34, 11], 'cable sag order')
    with zipfile.ZipFile(cables / 'cable-indices.npz') as archive:
        check(set(archive.namelist()) == {f'S{i}_{j}.npy' for i in range(1, 7) for j in range(3)},
              'weld index tables')
    volumes = read(REF / 'volume-files.json')
    threads = read(REF / 'gas-threads.json')
    keys = {k.split('/')[1] for k in volumes if k.endswith('done.json')}
    check(len(volumes) == 3809 and len(keys) == 55 and keys == set(threads), 'volume set')
    check(all(isinstance(t, int) and t > 0 for t in threads.values()), 'bake threads')
    for file, sha in volumes.items():
        check(re.fullmatch(r'simstore/[a-f0-9]{20}/(done[.]json|f_-?[0-9]+[.]vdb)', file) and
              re.fullmatch('[0-9a-f]{64}', sha) and file.split('/')[1] in threads, file)
    print('57 shots, 604 render sessions, 614 caption frames, 16 sound stems, 5578 output frames')


if __name__ == '__main__':
    main()
