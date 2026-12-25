# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Only healthy pictures of the final versions can pass from the early farm to the final one."""
import json
import sys
import tempfile
import shutil
from unittest.mock import patch
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(tree), str(tree / 'kit/animatic')]
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import ahead
import draw
import evidence
import fq
import lib

tmp = tempfile.TemporaryDirectory()
src, dst = Path(tmp.name) / 'ahead-test', Path(tmp.name) / 'farm'
for d in (src, dst):
    ahead.directories(d)
size = [96, 54]
groups = [dict(sid='S%d' % i, version='S%da' % i, blend='shot%d.blend' % i, sha256=str(i) * 64,
               frames=n, length=n, pick=None) for i, n in enumerate([2, 1, 1, 1, 20], 1)]
lib.write_json(src / 'plan.json', dict(kind='ahead', groups=groups, resolution=size))
plan = dict(resolution=size, groups=[dict(groups[0], handle=1), dict(groups[1], version='S2fix2'),
                                     dict(groups[2], blend='finish.blend'), dict(groups[3], sha256='f' * 64), groups[4]])
lib.write_json(dst / 'plan.json', plan)


def publish(i, f, **changes):
    # A moving checkerboard with the 32 x 18 thumbnail that the film checks for jumps.
    thumb = [float((x + y + f) % 2) for y in range(18) for x in range(32)]
    c = draw.Canvas(*size, bg=(0, 0, 0))
    for j, white in enumerate(thumb):
        x, y = j % 32 * 3, j // 32 * 3
        if white:
            c.rect(x, y, x+3, y+3, (255, 255, 255))
    fid = 1000 * i + f
    p = src / 'out' / ('%04d.png' % fid)
    c.save(p)
    rec = dict(frame=fid, shot='S%d' % i, f=f, size=size, sha256=evidence.digest(p), blend_sha256=groups[i-1]['sha256'],
               begin=10, render_s=1, mean=.5, std=.5)
    rec.update({k: v for k, v in changes.items() if k in rec})
    lib.write_json(p.with_suffix('.json'), rec)
    row = dict(rec, kind='frame', finite=True, published=True, wid='w', node='n', samples=16, thumb=thumb, total_s=2)
    row.update(changes)
    return json.dumps(row) + '\n'


rows = [publish(i, 1) for i in range(1, 5)]
rows += [publish(1, 2), publish(1, 0, handle=True), publish(1, 3, handle=True)]
rows += [publish(5, i, **m) for i, m in enumerate([
    dict(sha256='x'), dict(blend_sha256='y'), dict(mean=.001), dict(std=.001),
    dict(render_s=float('nan')), dict(finite=False), dict(size=[48, 27]), dict(thumb=[]),
    dict(shot='S1'), dict(published=False), dict(handle=True), dict(frame=9001),
], 1)]
rows += [publish(5, f) for f in range(13, 20)]
publish(5, 20)                              # the worker stopped before writing its record
(src / 'out/5013.png').unlink()
(src / 'out/5014.json').unlink()
(src / 'out/5015.png').write_bytes(b'short')
(src / 'out/5016.png').unlink()
(src / 'out/5016.png').symlink_to('5020.png')
(dst / 'out/5017.png').write_bytes(b'another frame')
(dst / 'out/5018.json').write_text('another receipt')
(dst / 'out/1002.png').write_bytes((src / 'out/1002.png').read_bytes())   # interrupted before the receipt
(src / 'records/w.jsonl').write_text('broken\n' + ''.join(rows + rows[:1]) + '{"partial":')

assert not ahead.promote(src, dst, plan)
(src / 'closed').touch()
assert not ahead.promote(src, dst, dict(plan, look_after=True))
assert not ahead.promote(src, dst, dict(plan, resolution=[48, 27]))
for _ in range(2):
    kept = [1001, 1002, 5019]
    assert ahead.promote(src, dst, plan) == kept
    assert lib.read_json(dst / 'promoted.json') == dict(source=src.name, frames=kept)
    assert [json.loads(x)['frame'] for x in (dst / 'records/ahead.jsonl').read_text().splitlines()] == kept
    assert sorted(p.name for p in (dst / 'out').iterdir()) == sorted(
        ['5017.png', '5018.json'] + ['%04d.%s' % (fid, ext) for fid in kept for ext in ('png', 'json')])
    assert (dst / 'out/5017.png').read_bytes() == b'another frame'
    assert (dst / 'out/5018.json').read_text() == 'another receipt'
    evidence.farm(dst / 'out', plan['groups'][:1], size)
    q = fq.Queue(dst, 'later')
    assert all(q.published(fid) for fid in kept)
    assert not any(q.published(fid) for fid in (2001, 3001, 4001, 5001, 5020))

# A handle is rendered only by a worker which has first claimed a body chunk.
# One body frame stays in the final queue for a shot that asks for handles.
early = src.parent / 'ahead-other'
ahead.directories(early)
handle = [dict(groups[0], expect_s=1, handle=1)]
assert ahead.chunks(early, handle, [(0, 1, 2)], defer={1002}) == (2, 1)
assert lib.read_json(next((early / 'todo').glob('*.json')))['frames'] == [1001]
assert ahead.chunks(dst, handle, [(0, 1, 2)], kept={1001}) == (2, 1)
assert lib.read_json(next((dst / 'todo').glob('*.json')))['frames'] == [1002]

# If the source also disappeared, a retry must still put away its partial import.
again = src.parent / 'another'
ahead.directories(again)
(again / 'stale').mkdir()
ns = dict(RUN=src.parent, FARM=again, CFG=dict(lock_queue=True), RX=size[0], RY=size[1], log=print)
with patch.object(ahead, 'current', return_value=src), patch.object(lib, 'write_json', side_effect=OSError('full')):
    assert not ahead.join(ns, plan)
assert not list((again / 'out').iterdir()) and not list((again / 'records').iterdir())
(again / 'importing').touch()
shutil.copyfile(src / 'out/1001.json', again / 'out/1001.json')
assert not ahead.join(ns, plan)
assert not list((again / 'out').iterdir())

(dst / 'open').touch()
assert not ahead.promote(src, dst, plan)
print('flow_frames ok: unchanged frames kept once, changed versions, finishes and bad or partial frames left to workers')
