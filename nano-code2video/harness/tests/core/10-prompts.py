# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

from fixture import *
s=module()
s.RX,s.RY=3840,2160
shot=dict(id='A',size='wide',frames=73,intent='busy platform')
write(s.HAND/'contracts.json',dict(shots=[shot],fps=24))
def version(name,x):
    d=root/name
    (d/'check').mkdir(parents=True)
    for k,_ in s.VIEWS+[('strip','motion')]: s.view_file(d,k,73).touch()
    proofs={'strip.png':dict(frames=[1,25,49,73])}
    for k in 'clrsb':proofs['crop_'+k+'.png']=dict(box=[x,200,x+960,1160])
    return dict(valid=True,name=name,dir=str(d),blend='file',check=dict(proofs=proofs,rules_failed=[]))
a,b=version('Aa',150),version('Ab',300)
sent={}
s.judge=lambda nm,p,*args,**kw:sent.update({nm:p})
s.judged=lambda rows,**kw:{n:dict(better_frame='L',more_things='tie',finer_detail='tie',better='L') for n,*_ in rows}
s.review([shot],{'A':[a,b]})
motion=sent['mj_A_strip_0']
assert 'five-second' not in motion and '73 frames' in motion and '3.04167' in motion and '1, 25, 49, 73' in motion, motion[:240]
assert 'frame 37' in sent['pj_A_f2_0'] and '1600 pixels wide' in sent['pj_A_f2_0']
assert '1920 pixels wide' in sent['pj_A_f1_0'] and 'frame 73' in sent['pj_A_f3_0']
assert 'LEFT (150, 200) and RIGHT (300, 200)' in sent['pj_A_cs_0']
assert 'LEFT (300, 200) and RIGHT (150, 200)' in sent['pj_A_cs_1']
assert 'frame 37' in sent['ck_Aa'] and '1, 25, 49, 73' in sent['ck_Aa']
assert all('@' not in p for p in sent.values())
s.RX,s.RY=320,180
assert '320 pixels wide' in s.frame_text(48,'f2')
assert '180 x 180' in s.crop_text(48,[1,0,181,180],[2,0,182,180])
assert '--frame 37' in s.role('HERO.md',ID='BOX',SID='A',CAND='a',MIDF=37,RES='320 x 180',CROP='180 x 180',DURATION=s.duration(73))
c=module('compare')
c.CFG.update(shots=[['A','wide']],pairs=[('x','y')],photo=False,codex=1)
c.judge=s.judge
c.judged=lambda *a,**kw:{}
c.stage_judge(dict(ok={k:{'A':True} for k in 'xy'},lengths={k:{'A':73} for k in 'xy'},middle=37,samples=[1,25,49,73]))
assert '1, 25, 49, 73' in list(sent.values())[-1]
