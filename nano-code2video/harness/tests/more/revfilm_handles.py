# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A pedal at the edge of a recital shot. The played cut borrows pictures from both sides."""
from _revfilm import *
import c2vtree  # noqa: E402,F401
import adopt
import revfilm

cut = [part('A.S1', 0, 25), part('B.S1', -1, 26)]
delivered_film(((24,), (24,)), cut=cut, new_form=True)


def spares(src, frames):
    plan = lib.read_json(src / 'farm/plan.json')
    plan['groups'][0]['handle'] = 2
    write(src / 'farm/plan.json', plan)
    for f, data in zip(frames, pics(len(frames))):
        p = src / 'farm/out' / ('%04d.png' % (1000 + f))
        p.write_bytes(data)
        write(p.with_suffix('.json'), dict(frame=1000 + f, f=f, shot='S1', size=SIZE, sha256=hashlib.sha256(data).hexdigest(),
                                          blend_sha256='0' * 64, render_s=2.5))


a, b = OLD / 'dA', OLD / 'dB'
spares(a, [0, 25, -1])                            # the far pair is incomplete
spares(b, [0, 25, -1, 26])
f, _ = revision(names=('rA', 'rB'), plan=dict(scenes=[dict(scene='A', notes={'S1': 'Make the cuff less bright.'})]))
f.REV.adopt()
f.REV.music()
show = f.REV.show()
work = root / 'rA'
cfg, _ = adopt.config_for(a, dict(scene=str(run / 'scenes/1.md')))
write(work / 'config.json', cfg)
rec = adopt.seed(work, cfg)
out = work / 'farm/out'
assert (out / '1000.png').is_file() and (out / '1025.png').is_file(), 'continuing a scene lost the spare frames it played'
assert not (out / '0999.png').exists() and not adopt.check(work)
spares(a, [26])
assert adopt.seed(work, cfg)['shots']['S1']['copied'] == 0 and not (out / '1026.png').exists()

# No candidate was kept. Run the real scheduler's farm stage, then resume the opening without a worker.
s = module('sched', work)
fx = dict(shots={'S1': dict(version=rec['shots']['S1']['version'], adopted=True)})
for _ in range(2):
    farm = s.stage_farm(fx)
    assert farm['chunks'] == 0 and farm['frames'] == 24 and farm['handle'] == {'S1': 1}, farm
    assert not list((work / 'farm/late').iterdir())
write(work / 'stage/6-farm.json', farm)
write(work / 'stage/7-film.json', dict(frames=24))
(work / 'stop.flag').touch()
write(work / 'revise.json', dict(shots={'S1': dict(state='kept as delivered')}, revised=[]))
other = root / 'rB'
write(other / 'config.json', dict(scene=str(run / 'scenes/2.md')))
revfilm.seed_kept(f.REV.old()['scenes'][1], other)
f.REV.check_kept(other, 2, f.ScenesBlocked)
sc = dict(scenes={n: dict(ok=True, state='done') for n in ['rA', 'rB']})
ed = f.REV.edit(show, sc)
assert ed['edl'] == cut and ed['revision']['frames'] == 54, ed
assert pictures_of(f, show, sc, cut) == delivered_pictures(cut)

# A different version goes to the farm. Both edges leave with the body and remain checkable.
s.REVISE.make_room([dict(sid='S1', frames=24)])
assert not list(out.glob('*.png')) and not adopt.check(work)
(work / 'farm/delivered/1025.png').write_bytes(b'changed')
assert adopt.check(work) == ['frames of S1']
print('revfilm_handles ok')
