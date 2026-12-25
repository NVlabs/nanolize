# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Private runs. The CPU adapter is copied to temporary test kits only."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # the programs are in the folders of the install: this finds them by their flat names
import lib

tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name)
run = root/'run'
ff = str(Path.home()/'bin/ffmpeg')
lib.FF = ff
lib.WARM = root / "warm"
lib.WARM.mkdir()
lib.C.RUN, lib.C.S, lib.C.Q = run, run/'s', run/'q'
for d in ('q/done','q/run','q/todo','s','hand','lease','tasks','stage','set','reports'):
    (run/d).mkdir(parents=True)
write = lib.write_json
write(run/'config.json', dict(res=[256,144], frames=9, fable=False, view_s=1))
def module(name='sched', path=run):
    sys.argv = [name, str(path), '10']
    spec = importlib.util.spec_from_file_location('test_'+name, c2vtree.find(name+'.py', tree))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def kit():
    k = root/'kit'
    if not k.exists():
        shutil.copytree(tree/'kit', k, ignore=shutil.ignore_patterns('*.npy'))
        shutil.copyfile(Path.home()/'work/harness/kit/cuda_setup.py', k/'cuda_setup.py')
        for p in k.glob('*.py'):
            p.write_text(p.read_text().replace('/home/c2v/kit', str(k)))
    return k

def blend(script, *args, ok=True, src=None, cwd=root):
    cmd = ['blender','-b','--disable-autoexec','-t','2','--python-exit-code','1',
           src or '--factory-startup','-P',script,'--',*map(str,args)]
    p = subprocess.run(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=90)
    assert (p.returncode == 0) == ok, p.stdout[-2200:]
    return p.stdout

def record(d, rc=0, **more):
    rec = dict(name=d.name,rc=rc,**more)
    task = lib.read_json(run/'tasks'/(d.name+'.json')) or {}
    if 'kind' in task: rec.setdefault('kind',task['kind'])
    if 'question' in task: rec['question'] = task['question']
    if (d/'work').is_symlink():
        rec['generation'] = os.readlink(d/'work')
    write(run/'q/done'/(d.name+'.json'), rec)
    return rec

def attempt(name):
    d = run/'s'/name
    (d/'gen/out').mkdir(parents=True)
    (d/'work').symlink_to('gen')
    record(d)
    return d

def scene(s, two=False):
    shots = [dict(id='S1',frames=9,size='wide',intent='sky',subject=[0,0,0])]
    if two:
        shots.append(dict(id='S2',frames=12,size='wide',intent='land'))
    for d in [s.HAND,s.SET]:
        write(d/'contracts.json', dict(shots=shots,resolution=[256,144],fps=24))
        write(d/'regions.json',[dict(id='BOX')])
    shutil.copyfile(kit()/'build.py',s.SET/'build.py')
    (s.SET/'base.py').write_text("""
import bpy
def build_base():
    sc = bpy.context.scene
    sc.render.resolution_x,sc.render.resolution_y = 256,144
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 2
    sc.cycles.use_denoising = False
    sc.world = bpy.data.worlds.new('sky')
    sc.world.use_nodes = True
    sc.view_settings.view_transform='Standard'
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (0,1,0,1)
    for name in ['CAM_S1','CAM_S2']:
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        sc.collection.objects.link(cam)
        cam.location.z = 5
def setup_shot(sid):
    sc = bpy.context.scene
    sc.camera = bpy.data.objects['CAM_'+sid]
    sc.frame_start,sc.frame_end = 1, {'S1':9,'S2':12}[sid]
    if sid=='S1':
        sc.world.node_tree.nodes['Background'].inputs[0].default_value = (1,0,0,1)
    sc.frame_set(1)
""")
    (s.SET/'region_box.py').write_text("""
import bpy
def build():
    bpy.ops.mesh.primitive_cube_add(size=0.8)
    bpy.context.object.name='BOX_test'
    mat=bpy.data.materials.new('bright')
    mat.use_nodes=True
    node=mat.node_tree.nodes['Principled BSDF']
    node.inputs['Emission Color'].default_value=(1,1,1,1)
    node.inputs['Emission Strength'].default_value=1
    bpy.context.object.data.materials.append(mat)
""")
    return shots

def execute(d, ok=True):
    j = lib.read_json(run/'tasks'/(d.name+'.json'))
    env = dict(os.environ, HOME=str(d), PATH=str(Path.home()/'bin')+':'+os.environ['PATH'])
    for k in ('kit','blender'):
        (d/k).symlink_to(kit() if k=='kit' else Path.home()/k)
    if (d/'inputs').exists():
        shutil.copytree(d/'inputs',d/'gen')
        (d/'work').unlink()
        (d/'work').symlink_to('gen')
    for ro in j.get('ro',[]):
        path,rel = ro.split(':')
        (d/'work'/rel).symlink_to(path)
    p = subprocess.run(['bash','-c',j['cmd']],env=env,capture_output=True,text=True,timeout=120)
    record(d,p.returncode)
    assert (p.returncode==0) == ok, p.stderr + logs(d)
    return d/'work/out'

def logs(d):
    return '\n'.join(p.name+':'+p.read_text(errors='replace')[-1000:] for p in (d/'work/out').glob('*.log'))

def deliver(s,name='S1a',sid='S1',role='shot S1 a',rc=0):
    lib.pace=lambda:None
    d=lib.new_session(name,'Build',role,pool=None,warm=False)
    lib.submit(name,d)
    if (d/'inputs').is_dir():
        shutil.copytree(d/'inputs',d/'gen')
        (d/'work').unlink()
        (d/'work').symlink_to('gen')
    m=d/'work/out'/('shot_'+sid.lower()+'.py')
    m.write_text('def apply(): pass\n')
    record(d,rc=rc,kind='codex')
    return m

def capped_lock(s,mods,name='S1a'):
    real=s.code_task
    def capped(n,files,cmd,**kw):
        return real(n,files,cmd.replace('144 wide >>','144 wide 64 >>'),**kw)
    s.code_task=capped
    d=s.lock(name,'S1',mods,'wide')
    s.code_task=real
    execute(d)
    return d

def pin(d):
    if hasattr(lib,'release'):
        write(d/'sched.json',dict(script='sched.py'))
        lib.release.pin(d,lib.read_json(d/'config.json'))
pin(run)
