# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""CPU snapshots and genuine locks of a box and its lid. No renderer or scanner stand-ins."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests/core'))
from fixture import module, run, write, scene, execute, deliver, capped_lock  # noqa: E402
import c2vtree  # noqa: E402
import closure
import lib

write(run / 'config.json', dict(compose=True, res=[256, 144], frames=9, fable=False, view_s=1))
s = module()
c = s.COMPOSE
shots = scene(s)
sid = 'S1'
rule = dict(id='lid', shot=sid, kind='touch', window=[2, 7], a='TOP_lid', b='BOX_test', move_by=[['TOP', 'shot'], []],
            gap_mm=0, depth_mm=0, source='flush rigid faces')
con = dict(shots=shots, fps=24, resolution=s.CFG['res'],
           compose=dict(relations=[rule], fatal=['lost_contact', 'dropped', 'absent', 'unobserved']))
for folder in (s.HAND, s.SET):
    write(folder / 'contracts.json', con)
    write(folder / 'regions.json', [dict(id='BOX'), dict(id='TOP')])
write(run / 'stage/1-lead.json', dict(session='lead'))
(s.SET / 'region_top.py').write_text("""
import bpy
from compose_warn import warn
def build():
    bpy.ops.mesh.primitive_cube_add(size=.8, location=(0,0,.8))
    lid = bpy.context.object
    lid.name = 'TOP_lid'
    lid.data.materials.append(bpy.data.materials['bright'])
    warn('thin', 'Check the joint closely.', where='TOP_lid', frames=[2,4])
""")


def wait(names):
    for name in names:
        if not (run / 'q/done' / (name + '.json')).is_file():
            assert lib.C.SUB[name]['ngpu'] == 0
            execute(s.S / name)
    return lib.wait(names)


s.wait = wait
builders = c.save('builders', shots)
(s.SET / 'finish.py').write_text("def finish(): pass\n")
selected = c.integration(shots, builders, True, {}, True)['compose']
assert selected[sid]['complete'] and selected[sid]['coverage']['frames'] == [[1, 9]], selected
assert selected[sid]['warnings'] == 1 and not selected[sid]['fatal']
for name in ('S1a', 'S1b', 'S1c', 'S1d'):
    p = deliver(s, name)
    if name == 'S1b':
        (p.parent / 'LIMITS.md').write_text('LIMIT absent S1 2-4 The hinge stays hidden.\n')
    if name == 'S1d':
        p.write_text("from compose_warn import warn\ndef apply(): warn('dropped', 'Latch omitted.')\n")
    if name == 'S1a':
        p.write_text("""
import bpy
def apply():
    lid = bpy.data.objects['TOP_lid']
    for f in range(1, 10):
        lid.location.z = .814 if f == 4 else .8
        lid.keyframe_insert('location', frame=f)
""")
    capped_lock(s, [p], name)
versions = [(sid, v, None) for v in ('S1a', 'S1b', 'S1c', 'S1d')]
c.locks(versions, selected)
a, b, ok, dropped = [s.locked(v, sid) for _, v, _ in versions]
assert ok['valid'] and not a['valid'] and a['compose']['fatal'] == ['lost_contact'], (a.get('why'), ok.get('why'))
assert not b['valid'] and b['compose']['fatal'] == ['absent'], b.get('why')
assert not dropped['valid'] and dropped['compose']['fatal'] == ['dropped']
assert 'dropped' in c.because([a, b, ok, dropped]) and 'S1c' not in c.because([a, b, ok, dropped])
items = closure.items(run)
m, = [i for i in items if i['kind'] == 'lost_contact']
assert m['frames'] == [4, 4] and abs(m['amount'] - 14) < .001 and m['unit'] == 'mm'
assert m['owners'] == ['BOX', 'TOP'] and m['relation'] == 'lid'
assert any(i['source'] == 'kit' and i['owner'] == 'TOP' and i['frames'] == [2, 4] for i in items)
assert any(i['source'] == 'kit' and i['owner'] == 'shot_s1' and i['kind'] == 'dropped' for i in items)
assert any(i['source'] == 'session' and i['kind'] == 'absent' and i['owner'] == sid for i in items)
# Replay the actual questions. No second copy of a finding, no changed proof.
c.locks(versions, selected)
assert closure.items(run) == items and s.locked('S1c', sid)['proof'] == ok['proof']
# A missing proof of a required relation cannot turn into a verified lock.
record = lib.read_json(c.path('lock_S1c', sid))
shard = s.S / record['shards'][0]['name'] / 'work/out/check/compose.json'
raw = shard.read_bytes()
shard.write_bytes(raw + b' ')
assert not s.locked('S1c', sid)['valid']
shard.write_bytes(raw)
assert s.locked('S1c', sid)['valid']
c.path('lock_S1c', sid).unlink()
assert not s.locked('S1c', sid)['valid']
print('A lid losing contact only at frame 4, 14 mm. The measured, session and kit issues each stop only their own lock.')

# A successful worker with missing evidence cannot supply a clean comparison, even after a new lock.
shard.unlink()
c.locks([(sid, 'S1c', None)], selected)
missing = s.locked('S1c', sid)
assert not missing['valid'] and missing['compose']['fatal'] == ['unobserved']
p = deliver(s, 'S1fix', role='fix S1')
capped_lock(s, [p], 'S1fix')
c.locks([(sid, 'S1fix', 'S1c')])
same = s.locked('S1fix', sid)
result = lib.read_json(c.path('lock_S1fix', sid))
assert not same['valid'] and same['compose']['fatal'] == ['unobserved'], same.get('compose')
assert result['missed'] == ['lock_S1c'] and result['coverage']['frames'] == [[1, 9]], result
print('A missing shard stops its lock and remains unobserved through a fully measured later fix.')
