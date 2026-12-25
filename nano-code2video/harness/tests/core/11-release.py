# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

from fixture import *
private=root/'programs'
shutil.copytree(tree,private,ignore=shutil.ignore_patterns('.git','__pycache__'))
custom=root/'custom'
shutil.copytree(private/'kit',custom)
pool=root/'pool'
d=pool/'scene'
def invoke(*args, ok=True):
    result=subprocess.run([sys.executable,'-B',*args],cwd=private,text=True,capture_output=True,timeout=20)
    assert (result.returncode==0)==ok,(args,result.stderr,result.stdout)
    if not ok:assert 'release mismatch' in result.stderr,(path,result.stderr,result.stdout)

def make(name,cfg,script='sched.py'):
    invoke(str(c2vtree.find('mkrun.py',private)),pool,name,'--config',json.dumps(cfg),'--script',script,'--no-auth','--hi','0','--med','0')
make('scene',dict(kit=str(custom)))
stamp=d/'release.sha256'
assert stamp.exists() and len(stamp.read_text().strip())==64, 'creation registered a run with no release identity'
assert (pool/'runs.txt').read_text()==str(d)+'\n'
orig=stamp.read_bytes()
cmd=['-c','import sys; sys.path.insert(0,"."); import c2vtree, lib; lib.init(sys.argv[1]); assert lib.stage("cached",lambda:1)["value"]==22',d]
write(d/'stage/cached.json',dict(value=22))
for path in ['sched.py','node/agent.py','node/pworker.py','drivers/film.py','common/lib.py','roles/LEAD.md','judge/PAIR.md',
             'tools/proofrun_job.sh','tools/library_fetch.py','roles/SOUND_FOLLOW.md','kit/cards/course.md','kit/sets/settings.py',
             'kit/build.py','kit/cards/food.md',custom/'lensing_G.npy',custom/'AGENTS.md']:
    p=private/path
    old=p.read_bytes()
    st=p.stat()
    ix=old.index(b' ') if p.suffix=='.py' else len(old)-1
    p.write_bytes(old[:ix]+bytes([old[ix]^1])+old[ix+1:])
    os.utime(p,ns=(st.st_atime_ns,st.st_mtime_ns))
    invoke(*cmd,ok=False)
    assert not (d/'lease').exists() and stamp.read_bytes()==orig,str(path)
    p.write_bytes(old)
new=private/'judge/extra.md'
new.write_text('new')
invoke(str(c2vtree.find('release.py',private)),d,ok=False)
new.unlink()
stamp.unlink()
invoke(*cmd,ok=False)
stamp.write_bytes(orig)
write(d/'sched.json',dict(script='film.py'))
invoke(str(c2vtree.find('release.py',private)),d,ok=False)
write(d/'sched.json',dict(script='sched.py'))
(private/'kit/__pycache__').mkdir()
(private/'kit/__pycache__/f.pyc').write_bytes(b'cache')
invoke(*cmd)
# Same agent, different startup and on-disk source, plus a registered run with a different kit.
make('other',{})
invoke('-c',"""
import sys
from pathlib import Path
sys.path.insert(0,'.')
import c2vtree
agent=c2vtree.find('agent.py')                 # of the copy this process runs in: its folder is the install
a={'__file__':str(agent)}
exec(agent.read_text().split('signal.signal(signal.SIGTERM')[0],a)
assert len(a['runs']())==2
kit=Path(sys.argv[3])/'build.py'
kit.write_text('changed')
assert [d.name for d in a['runs']()]==['other']
p=Path('judge/PAIR.md')
p.write_text('changed')
assert not a['runs']()
""",pool,'5',custom)
assert (pool/'alarm.log').read_text().count('release mismatch')>=2
