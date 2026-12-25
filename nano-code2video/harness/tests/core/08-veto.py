# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

from fixture import *
s=module()
scene(s)
w='S1a'
old=dict(rules=dict(lens_ok=False,motion_ok=True),rules_failed=['lens_ok'])
new=dict(rules=dict(lens_ok=True,motion_ok=False),rules_failed=['motion_ok'])
# Drive the veto itself. A post-veto call would send this regression to a judge.
check=root/'check'
check.mkdir()
write(check/'check.json',old)
def lock(n,sid,**kw):
    return dict(name=n,dir=str(root),blend='foo',valid=True,check=old if n==w else new)
s.locked=lock
s.review_text=lambda *args:('fix it',True)
s.session=lambda *a,**kw:root
s.prod=lambda *a,**kw:None
s.wait=lambda names:{n:dict(rc=0) for n in names}
s.judged=lambda *args,**kw:{}
s.author=lambda *a:True
s.lock=lambda *a:None
s.compare=lambda *a,**kw: (_ for _ in ()).throw(AssertionError('new failure reached vote'))
m=s.S/'S1fix/work/out/shot_s1.py'
m.parent.mkdir(parents=True)
m.write_text('def apply(): pass')
sh=dict(shots=dict(S1=dict(winner=w)),locked=dict(S1={w:lock(w,'S1')}))
assert 'motion_ok' in s.stage_fix(sh)['shots']['S1']['fix']
assert not s.new_failures(old,old)
assert not s.new_failures(old,dict(rules=dict(lens_ok=True,motion_ok=True),rules_failed=[]))
assert s.new_failures(old,dict(rules=dict(lens_ok=True),rules_failed=[]))==['motion_ok']
assert s.new_failures(old,dict(old,errors=['rules: raised']))==['check:rules']
# Force an exception in the real lock checker before the motion rule is assigned.
s=module()
m=deliver(s)
with (kit()/'idpass.py').open('a') as f: f.write("\ndef moving(*a): raise ValueError('test fault')\n")
d=s.lock('S1a','S1',[m],'wide')
t=run/'tasks/lock_S1a.json'
rec=lib.read_json(t)
write(t,dict(rec,cmd=rec['cmd'].replace('144 wide >>','144 wide 2 >>')))
out=execute(d,False)
bad=lib.read_json(out/'check/check.json')
assert 'check:rules' in bad['rules_failed'] and 'something_moves_ok' in bad['rules_failed']
assert s.new_failures(dict(old,must_see=dict(PORT=.02,LIFE=0)),dict(old,must_see=dict(PORT=0,LIFE=.01)))==['must_see:PORT']
