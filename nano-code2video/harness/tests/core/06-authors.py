# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

from fixture import *
s=module()
shots=scene(s)
def blocked(fn):
    try: fn()
    except RuntimeError: return
    raise AssertionError('shot with no eligible author passed')
blocked(lambda:s.review(shots,{'S1':[]}))
def c(n):
    return dict(name=n,valid=True)
blocked(lambda:s.require_authors('S1',[c('S1z')]))
blocked(lambda:s.require_authors('S1',[c('S1a'),dict(c('S1z'),fallback=True)]))
# Approved policy: a team scene with two or more authors per shot needs two of them by default; the config decides otherwise.
assert s.CFG['min_shot_authors'] is None and len(s.CANDS)==2 and s.min_authors()==2
blocked(lambda:s.require_authors('S1',[c('S1a')]))
assert len(s.require_authors('S1',[c('S1a'),c('S1b')]))==2
s.CFG['min_shot_authors']=1
assert s.require_authors('S1',[c('S1a')])=={'S1a'}
one=s.CANDS[:]
del s.CANDS[1:]
s.CFG['min_shot_authors']=None
assert s.min_authors()==1 and s.require_authors('S1',[c('S1a')])=={'S1a'}, 'one author per shot: one is enough'
s.CANDS[:]=one
s.CFG['min_shot_authors']=2
blocked(lambda:s.require_authors('S1',[c('S1a')]*2))
assert len(s.require_authors('S1',[c('S1a'),c('S1b')]))==2
s.CFG['mode']='solo'
assert s.require_authors('S1',[c('S1s')])=={'S1s'}
m=deliver(s,'solo',role='solo',rc=0)
m.write_text('broken !')
assert not s.author('S1s','S1')
s.CFG.update(solo_role='GRAPHIC.md')
(m.parent/'base.py').write_text('def build_base(): pass')
assert not s.author('S1s','S1')
m.unlink()
assert s.author('S1s','S1')
s.CFG.pop('solo_role')
assert not s.author('S1s','S1')
s.CFG.update(mode='team',min_shot_authors=1)
m=deliver(s,rc=1)
d=capped_lock(s,[m])
assert not s.locked('S1a','S1')['valid']
record(s.S/'S1a',kind='codex')
v=s.locked('S1a','S1')
assert v['valid'],logs(d)
election={'shots':{'S1':dict(winner='S1a',candidates=[c('S1a')])}}
write(run/'stage/4-shots.json',election)
fx=dict(shots={'S1':dict(version='S1a',dir=v['dir'],blend=v['blend'])})
assert len(s.farm_inputs(shots,fx)['S1'])==64
record(s.S/'S1a',rc=124,kind='codex')
blocked(lambda:s.stage_farm(fx))
record(s.S/'S1a',kind='codex')
fx['shots']['S1']['version']='S1z'
blocked(lambda:s.stage_farm(fx))
assert not (s.FARM/'open').exists()
fx['shots']['S1']['version']='S1a'
m.write_text('def apply(): return 1')
blocked(lambda:s.stage_farm(fx))
