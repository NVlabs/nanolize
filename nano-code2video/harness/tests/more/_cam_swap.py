# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Stand-in scheduler plugin. Synthesize linear files for its stand-in farm, run lensfilm locally, kill at a specified rename."""
import json,sys,os,signal
from pathlib import Path
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import lookfarm
sys.path.insert(0,str(lookfarm.HERE/'kit/lensfilm'))
import numpy as np
import OpenImageIO as oiio
oiio.attribute('threads',1)
import lensfilm
original=lookfarm.apply
def apply(run,farm,cfg,res,*args,**kw):
    f=Path(farm)
    exr=f/'exr'
    if not exr.exists():
        exr.mkdir()
        for st,rec in lookfarm._receipts(f/'out').items():
            (exr/(rec['shot']+'.json')).write_text(json.dumps(dict(shot=rec['shot'],view=lensfilm.VIEW)))
            a=np.zeros((res[1],res[0],3),np.float32)
            a[:]=.05
            a[:,res[0]//2:]=.13
            buf=oiio.ImageBuf(oiio.ImageSpec(res[0],res[1],3,oiio.HALF))
            buf.set_pixels(oiio.ROI(0,res[0],0,res[1]),a)
            assert buf.write(str(exr/(st+'.exr')))
    return original(run,farm,cfg,res,*args,**kw)
def local(farm,cfg,res,name,ident,text,stems,receipts,task,wait,validate):
    src=farm/name
    lensfilm.run(farm.parent,lensfilm.load_look(text),jobs=1,out=src/'frames',reports=src,only=stems,receipts=receipts)
    print('LOCAL',name,flush=True)
    return name,src,validate(src)                  # as lookfarm._pass: the task, its folder, the report its check returns
lookfarm.apply=apply
lookfarm._pass=local
replace=os.replace
def stop(src,dst,*args,**kwargs):
    rv=replace(src,dst,*args,**kwargs)
    if os.environ.get('KILL_SWAP') and Path(dst).name=='1001.png' and Path(src).parent.name=='frames' and Path(dst).parent.name=='out':
        print('KILL after installing',dst,flush=True)
        os.kill(os.getpid(),signal.SIGKILL)
    return rv
os.replace=stop
