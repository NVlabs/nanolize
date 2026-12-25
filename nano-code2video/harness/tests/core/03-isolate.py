# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

from fixture import *
s=module()
scene(s,True)
# S1 turns the green world red, S2 does not restore it.
def color(path):
    b=subprocess.check_output([ff,'-v','error','-i',path,'-f','rawvideo','-pix_fmt','rgb24','-'])
    return 'green' if b[1]>b[0]+60 else 'red' if b[0]>b[1]+60 else 'other'
lead=root/'lead/work/out'
shutil.copytree(s.SET,lead)
(lead.parent/'ROLE').write_text('lead\n')
mark=root/'applied'
for d in [lead,s.SET]:
    for k in (1,2):
        (d/f'shot_s{k}.py').write_text(f'def apply(): open("{mark}", "w").close()\n')
blend(lead/'build.py','--preview','--width',256,'--samples',1,cwd=lead.parent)
assert color(lead/'preview/S1_f005.png')=='red'
assert color(lead/'preview/S2_f006.png')=='green', 'interactive S2 inherited S1'
assert (lead/'.good/base.py').read_bytes()==(lead/'base.py').read_bytes()
d=s.set_task('both',strips=True)
out=execute(d)
r=s.set_report(d,strips=True)
assert r['rep'] and set(r['views'])=={'S1','S2'},logs(d)
assert not mark.exists(),'shot module entered set preview'
for sid,mid,want in [('S1',5,'red'),('S2',6,'green')]:
    for p in [out/f'preview/{sid}_f{mid:03d}.png',out/f'views/{sid}.png']+[out/f'strips/{sid}_{n}.png' for n in (1,2,3)]:
        assert color(p)==want, p
assert 'wrong saved setup' in blend(kit()/'setview.py','S1',256,144,1,src=out/'scene_s2.blend',ok=False)
# A failed interactive rerun leaves no apparently current report, and keeps the good backup.
(lead/'base.py').write_text((lead/'base.py').read_text()+"\n    if sid=='S2': raise RuntimeError('fixture')\n")
blend(lead/'build.py','--preview','--width',256,'--samples',1,ok=False,cwd=lead.parent)
assert not (lead/'preview/build_report.json').exists()
assert (lead/'.good/base.py').read_bytes()==(s.SET/'base.py').read_bytes()
