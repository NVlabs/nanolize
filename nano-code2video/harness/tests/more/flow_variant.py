# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A setting changes a moving tile. The elected shot needs a reel. Its unvoted clip keeps
the full proof grid, target, timings and walk, and compares the camera over the clip."""
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
import fixture
import c2vtree  # noqa: E402
from fixture import deliver, kit, lib, module, pin, record, run, scene, write
from _variant_util import give_settings
import evidence
from _flow import wait
import take
import variant


cfg = dict(lib.read_json(run / 'config.json'), lock_queue=True, frames=24, take_from=24, reel_every=4)
write(run / 'config.json', cfg)
(run / 'release.sha256').unlink()
pin(run)
lib._beat = lambda: None
s = module()
scene(s)
give_settings(s.SET, kit())
con = lib.read_json(s.SET / 'contracts.json')
con.update(take={'from': 24}, settings=variant.kit_settings().norm({'shade': ['white', 'blue']})[0])
con['shots'][0].update(frames=24, targets=[dict(part='BOX_', window=[5, 7])])
for folder in (s.SET, s.HAND):
    write(folder / 'contracts.json', con)
base = s.SET / 'base.py'
base.write_text(base.read_text().replace("'S1':9", "'S1':24"))
m = deliver(s)
m.write_text("""
import bpy, os, settings
def apply():
    assert 'BOX_PROOF' not in os.environ
    ob = bpy.data.objects['BOX_test']
    if settings.get('shade') == 'blue':
        node = ob.active_material.node_tree.nodes['Principled BSDF']
        node.inputs['Emission Color'].default_value = (0, 0, 1, 1)
    for f, x in [(1, -1), (24, 1)]:
        ob.location.x = x
        ob.keyframe_insert('location', frame=f)
""")
record(s.S / 'S1a')
s.code_task = lambda name, files, cmd, **kw: lib.code_task(name, files, cmd.replace('144 wide >>', '144 wide 64 >>'), **kw)
d = s.lock('S1a', 'S1', [m], 'wide')
wait([d.name])
assert s.locked('S1a', 'S1')['valid'] and (d / 'work/out/check/reel.mp4').is_file()
blend = d / 'work/out/scene_s1.blend'
group = dict(sid='S1', frames=24, version='S1a', blend=str(blend), sha256=evidence.digest(blend))
write(run / 'farm/plan.json', dict(groups=[group]))

lib.wait = wait
for name, options in [('clip', []), ('small', ['--res', '128', '72'])]:
    ask, _ = variant.parse(['--set', 'shade=blue', '--frames', '9:11'] + options)
    v, plan, _ = variant.create(run, name, ask)
    step, = plan['shots'][0]['make']
    assert step['proof'] == 'S1' and step['stills_only'] and 'reel.py' not in step['cmd']
    # Compare to the same journal replay with the option absent or false. Even the chosen stride
    # stays in the command when off. A different suffix must never be silently cut away.
    src = variant.source(run)
    def remade():
        return variant.remake(src, src['shots'][0], blend, plan['settings'], plan['resolution'], [9, 11])[0]
    del src['conf']['lock_queue']
    old = remade()
    src['conf']['lock_queue'] = False
    assert old == remade() and 'proof' not in old and 'stills_only' not in old
    tail = take.reel_command('S1', cfg)
    assert old['cmd'].count(tail) == 1
    assert dict(old, cmd=old['cmd'].replace(tail, ''), proof='S1', stills_only=True) == step
    src['conf'].update(lock_queue=True, reel_every=1)
    assert remade() == old
    variant.sources_still(lib, plan)
    lib.init(v)
    with patch.object(fixture, 'run', v):
        made = variant.stage_make(lib, v, plan, lib.KIT)
    row = variant.record(v, plan, ask, made=made)['shots'][0]
    assert row['stills_only'] and row['settings']['given'] == {'shade': 'blue'}
    assert row['camera']['same'] and row['camera']['frames'] == 3
    assert row['camera'].get('resized') == ask.get('res')
    assert variant.farm_groups(plan, made)[0]['pick'] == [9, 10, 11]
    out = Path(row['blend']).parent
    ck = out / 'check'
    ledger = lib.read_json(out / 'lock_receipts.json')
    assert {r['job']['kind'] for r in ledger['receipts']} == {'still', 'timed', 'walk'}
    assert not list(ck.glob('reel*'))
    chk = lib.read_json(ck / 'check.json')
    assert chk['take']['walk']['frames'] == 24 and chk['take']['more'] == [6]
    assert [t['frame'] for t in chk['take']['timed']] == [1, 12, 24]
    assert ledger['pin']['blend_sha256'] == chk['blend_sha256']
    assert (row['sha256'] == chk['blend_sha256']) == (not options)

    def refused(reason, **kw):
        try:
            evidence.lock(out, 'S1', 24, 256, 144, True, hand=s.HAND, **kw)
        except ValueError as exc:
            assert reason in str(exc), exc
        else:
            raise AssertionError('admitted without ' + reason)

    if not options:
        refused('missing files')                  # no voted lock can use this variant
    chk['take']['timed'].pop()
    write(ck / 'check.json', chk)
    refused('three timed frames', movie=False, resized=bool(options))
    (ck / 'proof_f006.png').unlink()
    refused('proof_f006.png', movie=False, resized=bool(options))
    print(name, 'full checks, three frames for the farm and no preview reel', flush=True)
