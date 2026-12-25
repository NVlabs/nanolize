# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

from fixture import *
import time,hashlib
testsrc=root/'test.png'
subprocess.run([ff,'-v','error','-f','lavfi','-i','testsrc=s=256x144','-frames:v','1',testsrc],check=True)
image_bytes=testsrc.read_bytes()
assert len(image_bytes)>1000
write(run/'config.json',dict(scene_runs=['A','B','unused'],scene_max_min=1))
f=module('film')
show=dict(scenes=[{},{}],titles=['A','B'])
write(run/'stage/1-show.json',show)
(root/'runs.txt').write_text('\n'.join(str(root/n) for n in ['A','B'])+'\n')
for i,n in enumerate(['A','B'],1):
    d=root/n
    write(d/'config.json',dict(scene=str(run/f'scenes/{i}.md')))
    pin(d)
    write(d/'hand/contracts.json',dict(shots=[dict(id='S1',frames=16)],resolution=[256,144]))
    write(d/'stage/6-farm.json',dict(frames=16))
    write(d/'stage/7-film.json',dict(frames=16))
    write(d/'farm/plan.json',dict(groups=[dict(sid='S1',frames=16)]))
    (d/'farm/out').mkdir()
    (d/'farm/closed').touch()
    (d/'stop.flag').touch()
    for k in range(1,17):
        (d/'farm/out'/f'{1000+k}.png').write_bytes(image_bytes)
        write(d/'farm/out'/f'{1000+k}.json',dict(frame=1000+k,shot='S1',f=k,size=[256,144],sha256=hashlib.sha256(image_bytes).hexdigest()))
b=root/'B'
(b/'failed.flag').write_text('bad build')
lib.init=lambda *args:None
cuts=[]
def cut(show,sc,ed):
    clips=f.clips_of(show,sc)
    cuts.append([c['scene'] for c in clips])
    return dict(parts=clips)
real_cut=f.stage_cut
f.stage_cut=cut
assert f.main()==2 and not cuts, 'film proceeded despite failed required scene'
assert lib.read_json(run/'blocked.json')['state']=='WAITING_FOR_SCENES'
assert not any((run/p).exists() for p in ['stop.flag','failed.flag','stage/2-scenes.json','stage/3-cut.json'])
(b/'failed.flag').unlink()
(b/'blocked.json').touch()
sys.argv.append('--resume')
assert f.main()==2 and not cuts
(b/'blocked.json').unlink()
(b/'stop.flag').unlink()
write(run/'scene_clock.json',dict(B=time.time()-1000))
assert f.main()==2 and not cuts
(b/'stop.flag').touch()
assert f.main()==0 and cuts==[['A','B']]
assert not (run/'blocked.json').exists() and (run/'stop.flag').exists()
# Successful cached stages cannot hide a later hold or incomplete source.
sc=lib.read_json(run/'stage/2-scenes.json')
def held():
    try:f.clips_of(show,sc)
    except f.ScenesBlocked:return
    raise AssertionError('cached incomplete source passed')
(b/'hold.flag').touch()
held()
(b/'hold.flag').unlink()
# With a twelve-frame music remainder required, a ten-frame tail cannot include B.
f.music_frames=lambda show:26
try: real_cut(show,sc)
except f.ScenesBlocked as exc: assert 'after trims' in str(exc)
else: raise AssertionError('trim silently lost B')
assert not (run/'film/edl.json').exists()
(b/'farm/out/1001.png').unlink()
held()
assert f.main()==2 and not (run/'stop.flag').exists() and len(cuts)==1
(b/'farm/out/1001.png').write_bytes(image_bytes)
assert f.main()==0 and len(cuts)==1
(b/'farm/out/1001.png').unlink()
f.CFG['allow_partial_film']=True
assert [x['scene'] for x in f.clips_of(show,sc)]==['A']
