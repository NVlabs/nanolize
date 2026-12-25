# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

from fixture import *
lib.pace=lambda:None
lib.JUDGE=root/'judge'
shutil.copytree(tree/'judge',lib.JUDGE)
schema='better_schema.json'
sch=lib.JUDGE/schema
raw=sch.read_bytes()
for n in ['x','y','z']:
    (run/'homes/med'/n).mkdir(parents=True)
a,b=root/'A',root/'B'
a.write_bytes(b'one')
b.write_bytes(b'two')
pics=[(a,'LEFT.png'),(b,'RIGHT.png')]
def ask(text='which', files=pics):
    return lib.judge('j',text,files,schema)
def rejects(fn):
    try: fn()
    except RuntimeError as ex:
        assert 'changed' in str(ex) or 'mismatch' in str(ex),str(ex)
        return
    raise AssertionError('cached despite different question')
d=ask()
assert ask()==d
rejects(lambda:ask('other'))
a.write_bytes(b'ONE')
rejects(ask)
a.write_bytes(b'one')
rejects(lambda:ask(files=pics[::-1]))
sch.write_bytes(raw+b' ')
rejects(ask)
sch.write_bytes(raw)
assert ask()==d
j=run/'tasks/j.json'
orig=lib.read_json(j)
write(j,dict(orig,images=['RIGHT.png','LEFT.png']))
rejects(ask)
write(j,orig)
assert ask()==d
write(run/'q/done/j.json',dict(name='j',rc=0,question='different'))
rejects(ask)
record(d,kind='codex')
assert ask()==d
(d/'inputs/LEFT.png').write_bytes(b'bad')
rejects(ask)
# Old command receipts and direct (non-judge) inputs cannot drift.
x=lib.code_task('c',[(a,'a')],'true')
rejects(lambda:lib.code_task('c',[(a,'a')],'false'))
for p in [a,b]:
    p.write_bytes(b'x')
files=[(a,'images/x.png'),(b,'images/y.png')]
lib.new_session('s','prompt','author',files,pool=None,warm=False)
b.write_bytes(b'y')
rejects(lambda:lib.new_session('s','prompt','author',files,pool=None,warm=False))
# A direct task replay has to recheck inputs, including files read via Claude's Read tool.
q=lib.judge('cjudge','look',pics,schema,model='claude')
(q/'inputs/LEFT.png').write_bytes(b'changed')
rejects(lambda:lib.submit('cjudge',q,kind='claude',schema='schema.json',answer='answer.json',tools='Read'))
