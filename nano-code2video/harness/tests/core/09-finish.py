# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

from fixture import *
p=root/'optics.py'
p.write_text(f"""
import bpy,sys,json,runpy
from pathlib import Path
root=Path({str(root)!r})
src=root/'scene_s1.blend'
(root/'contracts.json').write_text(json.dumps(dict(shots=[dict(id='S1',frames=9,subject=[0,0,0])])))
(root/'check').mkdir()
(root/'check/check.json').write_text(json.dumps(dict(proofs={{'crop_c.png':dict(box=[0,0,72,72]),'crop_s.png':dict(box=[20,0,92,72])}})))
ALWAYS=['camera','shutter','focus']
# name: (what the source file has, the spec of the finish, the group that must stop it and at which frame or None, what must be reported)
CASES={{
 'shutter':('shutter',dict(ambient=.35),('shutter',2),None),
 'fstop':('fstop',dict(ambient=.35),('aperture',2),None),
 'fstop_free':('fstop',dict(ambient=.35,protect=ALWAYS),None,dict(optics_changed={{'aperture':2}})),
 'blur':('blur',dict(ambient=.35,lens=True),None,dict(skipped='shutter',optics_changed={{}})),
 'blur_free':('blur',dict(ambient=.35,lens=True,protect=['camera']),None,dict(optics_changed={{'shutter':1}})),
 'shallow':('plain',dict(dof_stops=1.0,protect=ALWAYS),None,dict(optics_changed={{'aperture':1}})),
 'shallow_kept':('plain',dict(dof_stops=1.0,protect=ALWAYS+['aperture']),None,dict(skipped='aperture',optics_changed={{}})),
 'nodof':('nodof',dict(dof_stops=1.0,protect=ALWAYS),None,dict(optics_changed={{'aperture':1}})),
 'path':('plain',dict(exposure=.5,protect=['scene.view_settings.exposure']),('scene.view_settings.exposure',1),None),
 'unknown':('plain',dict(protect=['shuter']),'unknown protected value',None),
 'clean':('plain',dict(ambient=.35),None,dict(optics_changed={{}})),
}}
for case,(kind,spec,stop,told) in CASES.items():
    bpy.ops.wm.read_factory_settings(use_empty=False)
    sc=bpy.context.scene
    sc.frame_end=9
    sc.cycles.samples=1
    sc.render.compositor_device='CPU'
    sc.camera.data.dof.use_dof=kind!='nodof'
    sc.render.use_motion_blur=kind!='blur'
    sun=bpy.data.objects['Light'].data
    sun.type='SUN'
    sun.energy=10
    if kind in ('shutter','fstop'):
        owner,path,expr={{
            'shutter':(sc,'render.motion_blur_shutter','w/20 if frame == 2 else 0.5'),
            'fstop':(sc.camera.data,'dof.aperture_fstop','w if frame == 2 else 10')}}[kind]
        fc=owner.driver_add(path)
        v=fc.driver.variables.new()
        v.type='SINGLE_PROP'
        v.name='w'
        v.targets[0].id_type='LIGHT'
        v.targets[0].id=sun
        v.targets[0].data_path='energy'
        fc.driver.expression=expr
    sc.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(src))
    bpy.ops.wm.open_mainfile(filepath=str(src),use_scripts=False)
    dest=root/case/src.name
    sys.argv=['blender','--',json.dumps(spec),str(dest),'S1','128','72']
    try: runpy.run_path({str(kit()/'lookpass.py')!r})
    except ValueError as e:
        want=stop if isinstance(stop,str) else 'finish changed protected %s at frame %d'%stop if stop else None
        assert want and want in str(e), (case,e)
    else:
        assert stop is None, 'admitted changed '+case
        rep=json.loads(Path(str(dest)+'.json').read_text())
        assert rep['optics_frames']==9 and rep['optics_verified'] is True and not rep['errors'], (case,rep)
        assert rep['protect']==spec.get('protect',['camera','shutter','aperture','focus']), (case,rep['protect'])
        assert rep['optics_changed']==told['optics_changed'], (case,rep['optics_changed'])
        assert ('skipped' in told)==bool(rep['look']['skipped']) and told.get('skipped','') in ' '.join(rep['look']['skipped']), (case,rep['look'])
        if case=='blur':
            assert bpy.context.scene.render.use_motion_blur is False, 'the lens layer switched protected motion blur on'
""")
blend(p)
# Real tally, with equivalent finish trial evidence and controlled votes.
s=module()
scene(s)
out=root/'source'
(out/'check').mkdir(parents=True)
write(out/'check/check.json',dict(proofs={'crop_c.png':dict(box=[0,0,144,144]),'crop_s.png':dict(box=[1,0,145,144])}))
for name in ('mid_small.jpg','crop_c.png','crop_s.png'): (out/'check'/name).touch()
(out/'scene_s1.blend').touch()
def task(name,*args,**kw):
    d=run/'s'/name
    shutil.copytree(out,d/'work/out')
    return d
s.code_task=task
s.locked=lambda *a,**kw:dict(valid=True,dir=str(out),blend=str(out/'scene_s1.blend'))
s.wait=lambda names:{}
s.evidence.admit=lambda *a:dict(mid_frame_s=1)
s.judge=lambda *a,**kw:None
# What is protected in a shot: the scene's list, the contract's, the fix stage's; and which finishes are then worth trying.
shot=dict(id='S1',size='wide')
assert s.protect_of(shot)==['camera','shutter','focus']
assert s.protect_of(dict(shot,protect=['aperture','camera']),dict(protect=['aperture']))==['camera','shutter','focus','aperture']
assert list(s.finish_plan(shot))==['dim','dimmer','shallow'] and s.finish_plan(shot)['shallow']['protect']==['camera','shutter','focus']
assert list(s.finish_plan(shot,dict(protect=['aperture'])))==['dim','dimmer'], 'a finish that protection reduces to an earlier one was planned'
s.CFG['protect']=['scene.view_settings.exposure','no such group']
assert s.protect_of(shot)==['scene.view_settings.exposure']
s.CFG['protect']=None
s.CFG.update(look_variants={'A':{},'B':{}})
fx=dict(shots=dict(S1=dict(version='S1a',dir=str(out),blend=str(out/'scene_s1.blend'))))
s.judged=lambda rows,**kw:{n:dict(better='R' if (int(n[-1])+int(n[-3]))%2==0 else 'L',more_real='tie') for n,*_ in rows}
# Two finishes with the same winning score: the first in the list goes on (the tie rule of the film that was made).
tie=s.stage_finish(fx)
assert tie['look']['S1']['winner']=='A' and tie['shots']['S1']['look']=='A', 'equal finishes: the first in order wins'
# A finish that does not beat the file as it is changes nothing.
s.code_task=lambda name,*a,**kw:run/'s'/name
s.judged=lambda rows,**kw:{n:dict(better='tie',more_real='tie') for n,*_ in rows}
assert s.stage_finish(fx)['shots']==fx['shots'], 'a finish without a majority changed the approved lock'
