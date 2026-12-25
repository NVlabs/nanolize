# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

from fixture import *
s = module()
shots = scene(s)
d = attempt('set_bad')
write(d/'work/out/preview/build_report.json', dict(base=dict(ok=True),packages=[]))
record(d,9)
assert not s.set_report(d)['rep'], 'rc=9 build admitted'
import evidence
# Test actual child exit aggregation, decoding, sizing and attempt identity.
d = s.set_task('test',strips=True)
out = execute(d)
def good():
    return bool(s.set_report(d,strips=True)['rep'])
assert good(),logs(d)
record(d,3)
assert not good()
record(d)
rec = lib.read_json(run/'q/done/test.json')
write(run/'q/done/test.json',dict(rec,generation='old'))
assert not good()
record(d)
full = out/'views/S1.png'
raw = full.read_bytes()
full.write_bytes(raw[:40]+b'junk'+raw[-12:])
assert not good(), 'corrupt payload'
full.write_bytes((out/'views/BOX_S1_1.png').read_bytes())
assert not good(), 'wrong dimensions'
full.write_bytes(raw)
orphan = out/'views/GHOST_S1_1.png'
orphan.write_bytes(raw)
assert not good()
orphan.unlink()
assert good()
# A worker which writes all outputs but exits nonzero is still a failed task.
p = kit()/'setview.py'
orig = p.read_text()
p.write_text(orig.replace('os._exit(0)','os._exit(7)'))
execute(s.set_task('child'),False)
p.write_text(orig)
# The marker activates another camera only at the middle frame.
base = s.SET/'base.py'
orig = base.read_text()
base.write_text(orig+"""
    for i,f in enumerate((1,5),1):
        m=sc.timeline_markers.new(str(i),frame=f)
        m.camera=bpy.data.objects['CAM_S%d'%i]
""")
execute(s.set_task('marker'),False)
base.write_text(orig)
# Real lock, small CPU resolution, low sample count.
m = deliver(s)
d = capped_lock(s,[m])
out = d/'work/out'
assert s.locked('S1a','S1')['valid'],logs(d)
record(d,124)
assert not s.locked('S1a','S1')['valid']
record(d)
p = out/'scene_s1.blend'
p.write_bytes(p.read_bytes()+b'changed')
assert not s.locked('S1a','S1')['valid']
p.write_bytes(p.read_bytes()[:-7])
(out/'check/crop_c.png').unlink()
assert not s.locked('S1a','S1')['valid']
# Simulate two launches. The retry sees only staged inputs, and a lost claim cannot publish.
a = {'__file__':str(c2vtree.find('agent.py', tree))}
sys.argv=['agent',str(run),'5']
exec(c2vtree.find('agent.py', tree).read_text().split('signal.signal(signal.SIGTERM')[0],a)
a['free']=lambda *args:None
work=a['fresh_work'](d)
assert not (work/'out/check').exists() and (work/'out/build.py').exists()
old=os.readlink(d/'work')
a['finish']('k',dict(run=run,file='missing',work=work),0,{})
assert os.readlink(d/'work')==old
# Post-repair failure may not publish the pre-repair set.
s.wait=lambda names: {}
s.set_task=lambda name,**kw:s.S/name
s.set_report=lambda d: dict(rep=dict(base=dict(ok=True),packages=[],finish=dict(ok=False)) if d.name=='set_none' else {},out=d/'work/out')
try:
    s.stage_look()
except RuntimeError as e:
    assert 'repaired' in str(e)
else:
    raise AssertionError('published a superseded batch')
# Even a failed producer with a compiling module may not feed a fresh set trial.
m = deliver(s,'sf1',role='surface sf1',rc=9)
(m.parent/'surface.py').write_text('def apply(): pass\n')
assert not s.layer_files('sf1','surface')
record(s.S/'sf1',kind='codex')
assert s.layer_files('sf1','surface')
# A local child which fails after producing a new picture or omits its output leaves no image.
stale=root/'stale.png'
stale.write_bytes(raw)
assert not evidence.derive(['true',str(stale)],(256,144)) and not stale.exists()
save=root/'valid.png'
save.write_bytes(raw)
assert not evidence.derive(['bash','-c','cp "$1" "$2"; exit 1','_',str(save),str(stale)],(256,144))
assert not stale.exists()
assert evidence.derive(['cp',str(save),str(stale)],(256,144))
# A farm with the right count of receipts can still be missing the right image.
farm = root/'farm'
farm.mkdir()
frame=farm/'1001.png'
frame.write_bytes(raw)
write(farm/'1001.json',dict(frame=1001,shot='S1',f=1,size=[256,144],sha256=evidence.digest(frame)))
ev=lambda:evidence.farm(farm,[dict(sid='S1',frames=1)],[256,144])
ev()
frame.write_bytes(raw[:-4]+b'junk')
try: ev()
except ValueError: pass
else: raise AssertionError('farm accepted substituted bytes')
