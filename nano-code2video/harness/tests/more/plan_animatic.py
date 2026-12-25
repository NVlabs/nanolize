# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The animatic: built from contract data alone, on CPU, the same bytes each time, for several films."""
import copy
import json
import struct
import sys
import tempfile
import time
import zlib
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree / 'kit' / 'animatic'))
import build      # noqa: E402
import measure    # noqa: E402

data, tmp = tree / 'tests' / 'data' / 'plan', Path(tempfile.mkdtemp())
films = sorted(p.stem for p in data.glob('*.json') if p.stem != 'film_show')
assert len(films) >= 9, films


def png(path):
    b = Path(path).read_bytes()
    assert b[:8] == b'\x89PNG\r\n\x1a\n', path
    w, h = struct.unpack('>II', b[16:24])
    raw, i = b'', 8
    while i < len(b):
        n, kind = struct.unpack('>I', b[i:i + 4])[0], b[i + 4:i + 8]
        if kind == b'IDAT':
            raw += b[i + 8:i + 8 + n]
        i += 12 + n
    assert len(zlib.decompress(raw)) == h * (1 + 3 * w), 'broken picture ' + str(path)
    return w, h


def load(name):
    d = json.loads((data / (name + '.json')).read_text())
    return d['contract'], d['regions']


# every archived film in the fixtures (three earlier shorts, three later ones, three scenes of the long film)
total = 0
for name in films:
    c, r = load(name)
    res = build.build(build.scene_piece(c, r, name), str(tmp / name), reel=False)
    m = json.loads(Path(res['files']['measures']).read_text())
    assert res['shots'] == len(c['shots']) and len(m['cuts']) == res['shots'] - 1, name
    assert res['files']['strips'] and all(png(f)[0] > 1000 for f in res['files']['strips']), name
    assert all(png(f) for f in res['files']['cuts'])
    table = Path(res['files']['table']).read_text()
    assert all('### %s "' % s['id'] in table for s in c['shots']), name
    assert all(set(f) >= {'kind', 'where', 'text'} for f in m['flags'])
    assert m['thresholds']['alike_angle'] == 30.0, 'thresholds are reported with the numbers'
    total += res['shots']
# the same contract gives the same bytes (a restart must ask the reader the same question)
c, r = load('booth')
a = build.build(build.scene_piece(c, r), str(tmp / 'a'), reel=False)
b = build.build(build.scene_piece(c, r), str(tmp / 'b'), reel=False)
for x, y in zip(a['files']['strips'] + a['files']['cuts'] + [a['files']['table']], b['files']['strips'] + b['files']['cuts'] + [b['files']['table']]):
    assert Path(x).read_bytes() == Path(y).read_bytes(), 'not deterministic: ' + x
# a contract with holes still builds: the shot is a block and is listed as having no camera data
bad = copy.deepcopy(c)
bad['shots'][0].update(subject='left', camera_zone=None)
bad['shots'][1].pop('lens_mm')
bad['shots'][2]['frames'] = 0
res = build.build(build.scene_piece(bad, 'not a list'), str(tmp / 'bad'), reel=False)
m = json.loads(Path(res['files']['measures']).read_text())
assert set(m['piece']['without_geometry']) >= {bad['shots'][0]['id'], bad['shots'][1]['id']}, m['piece']


def shot(i, subject, zone, lens=50, frames=48, moves=('x', 'y'), **kw):
    return dict(id='S%d' % i, title='t', frames=frames, intent='i', size='medium', moves=list(moves), must_see=[], subject=subject,
                camera_zone=zone, lens_mm=lens, **kw)


def flags(shots, regions=(), hero=None, **thr):
    piece = dict(title='x', fps=24, sections=[dict(id='A', contract=dict(title='x', hero=hero, resolution=[3840, 2160], shots=shots),
                                                   regions=list(regions))])
    return [f['kind'] for f in measure.measure(piece, thr or None)['flags']]


# what the numbers are meant to notice, on made-up plans (no film's content)
z = [[0, -5, 1], [0.2, -5, 1.2]]
assert 'alike' in flags([shot(1, [0, 0, 1], z), shot(2, [0.3, 0, 1], z)]), 'two close framings in a row'
assert 'alike' not in flags([shot(1, [0, 0, 1], z), shot(2, [0, 0, 1], z, lens=150)]), 'a clear change of size is a cut'
assert 'alike' not in flags([shot(1, [0, 0, 1], z), shot(2, [0, 0, 1], [[5, 0, 1], [5, 0.2, 1.2]])]), 'a clear change of angle is a cut'
assert 'alike' in flags([shot(1, [0, 0, 1], z), shot(2, [0, 0, 1], z, lens=150)], alike_scale=10), 'thresholds are configurable'
long_hero = [dict(id='H', box=[[-20, -1, 0], [20, 1, 2]])]
assert 'axis' in flags([shot(1, [0, 0, 1], [[-3, -6, 1], [-3, -6, 1]]), shot(2, [0, 0, 1], [[3, 6, 1], [3, 6, 1]])], long_hero, 'H')
assert 'axis' not in flags([shot(1, [0, 0, 1], [[-3, -6, 1], [-3, -6, 1]]), shot(2, [0, 0, 1], [[3, -6, 1], [3, -6, 1]])], long_hero, 'H')
still = shot(1, [0, 0, 1], [[0, -5, 1], [0, -5, 1]], frames=240, moves=())
assert 'static' in flags([still]) and 'static' not in flags([dict(still, hold=True)]), 'a marked hold is not a still'
assert 'same_size_run' in flags([shot(i, [i * 30, 0, 1], [[i * 30, -5, 1], [i * 30, -5, 1]]) for i in range(1, 4)])
# a film: scenes in order, some with contracts and some only planned; cuts across scenes are measured too
show = json.loads((data / 'film_show.json').read_text())
secs = []
for i, (sc, run) in enumerate(zip(show['scenes'], show['runs'])):
    c2, r2 = load(run) if (data / (run + '.json')).exists() else (None, None)
    secs.append(dict(id=chr(65 + i), title=sc['title'], seconds=sc['seconds'], contract=c2, regions=r2))
res = build.build(dict(title=show['title'], fps=24, sections=secs), str(tmp / 'film'), reel=False)
m = json.loads(Path(res['files']['measures']).read_text())
assert sum(1 for s in m['shots'] if s.get('planned_only')) == 7 and res['shots'] == 7 + sum(len(s['contract']['shots']) for s in secs if s['contract'])
across = [c2 for c2 in m['cuts'] if not c2['same_section'] and c2['angle'] is not None]
assert across and all(c2['basis'].startswith('across scenes') for c2 in across)
assert any(c2['alike'] for c2 in across), 'the close framings across one scene boundary of the archive are found'
# the reel, and the time for a film of about forty shots
ff = Path.home() / 'bin' / 'ffmpeg'
secs = []
while sum(len(s['contract']['shots']) for s in secs) < 40:
    c2, r2 = load(films[len(secs) % len(films)])
    secs.append(dict(id='%c' % (65 + len(secs)), title=c2.get('title', ''), contract=c2, regions=r2))
t0 = time.time()
res = build.build(dict(title='forty', fps=24, sections=secs), str(tmp / 'forty'), reel=ff.is_file(), ff=str(ff))
if ff.is_file():
    assert res['reel_error'] is None and Path(res['files']['reel']).stat().st_size > 20000, res
print('TIMING %d shots, %.0f s of film: stills %.1f s, with reel %.1f s (reel %s); %d fixture shots in %d films' %
      (res['shots'], res['seconds'], res['stills_s'], res['build_s'], 'built' if res['files']['reel'] else 'not built', total, len(films)))
