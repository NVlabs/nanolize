# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

from fixture import *
p=root/'probe.py'
p.write_text(f"""
import bpy,sys,numpy as np
sys.path.insert(0,{str(kit())!r})
import idpass,cuda_setup
sc=bpy.context.scene
cuda_setup.enable_cuda(sc)
sc.render.resolution_x,sc.render.resolution_y=64,64
sc.render.compositor_device='CPU'
idpass.prepare(sc)
# Inject the measured negative camera depth upstream of the packing operation.
nt=sc.view_layers[0].material_override.node_tree
mul=next(n for n in nt.nodes if getattr(n,'operation','')=='MULTIPLY')
nt.links.remove(mul.inputs[0].links[0])
for depth in (-1833.85348,-1.0,0,10,1e8):
    mul.inputs[0].default_value=depth
    result,labels=idpass.count(sc,'{root}/a.exr',['other','CAR'],lambda o:1,64,64)
    assert result['by_package']['CAR']['pieces_ge_64px']==1
    assert set(np.unique(labels))=={{-1,1}}, np.unique(labels)
for bad in (-.0000001,-.83385348,float('nan'),float('inf'),2):
    a=np.ones((64,64,4),dtype=np.float32)
    a[:,:,2]=bad
    idpass.render=lambda *args:a
    try:
        idpass.count(sc,'unused',['other','CAR'],lambda o:1,64,64)
    except ValueError:
        continue
    raise AssertionError('accepted invalid ID '+str(bad))
""")
blend(p)
s=module()
scene(s)
(kit()/'idpass.py').open('a').write("\ndef count(*a): raise RuntimeError('statistics fault')\n")
m=s.SET/'shot_s1.py'
m.write_text('def apply(): pass\n')
d=s.lock('S1a','S1',[m],'wide')
t=run/'tasks/lock_S1a.json'
rec=lib.read_json(t)
write(t,dict(rec,cmd=rec['cmd'].replace('144 wide >>','144 wide 2 >>')))
out=execute(d,False)
assert 'statistics fault' in str(lib.read_json(out/'check/check.json')['errors'])
