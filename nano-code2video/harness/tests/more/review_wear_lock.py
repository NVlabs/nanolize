# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Small CPU locks through the scheduler: a material that Cycles compiled to black cannot be a valid proof.

  S1a  a deck of glass fibre with ten years on it and three footprints (nine effects) compiles and locks; a line
       about another material's stack that an earlier step left in the build's log does not fail it
  S1b  a pane with a crack of 129 points, built with the module's own asking switched off: if Cycles drops it,
       the lock refuses the shot with a sentence that names the material
  S1c  a flocked panel with twenty effects, built the same way: the lock refuses it
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import module, scene, deliver, execute, lib

s = module()
scene(s)
real = s.code_task


def small(name, files, cmd, **kw):
    return real(name, files, cmd.replace('-t 8', '-t 2').replace('144 wide >>', '144 wide 4 >>'), **kw)


s.code_task = small
region = s.SET / 'region_box.py'
start = region.read_text()
cases = {'S1a': """
    # the build and the check write into one log: a line of the build about some other material is not the check's
    print('Cycles: out of SVM stack space, shader "stale" too big.', flush=True)
    box.data.materials.append(wear.material('glassfibre',name='deck'))
    wear.age(box,10,floor=-.05)
    for j in range(3):
        wear.touch(box,[((-.3+j*.15,-.22,0),.07)],'foot',.65,seed=j)
    assert len(wear.layers(box.active_material)) == 9
""", 'S1b': """
    wear.CHECK = False
    box.scale.z=.006
    path=[(-.4+.8*j/128,.04*math.sin(j),0) for j in range(129)]
    wear.clear(box,'plastic',age=.85,inside=(0,0,5),cracks=[path],name='pane',
               frit=.02,sweeps=[dict(pivot=(0,-.4,0),reach=(.1,.65))])
""", 'S1c': """
    wear.CHECK = False
    box.data.materials.append(wear.material('flock',name='lining'))
    wear.age(box,10)
    wear.swing(box,(0,0,0),.12)
    wear.scribe(box,(0,0,0),(.1,0,0))
    wear.sink(box,[(0,.2,0)])
    wear.heat(box,[((-.1,0,0),(.1,0,0))])
    wear.residue(box,(0,-.2,0),(.08,.05,.01))
    wear.mould_line(box,(0,0,0),(1,0,0))
    for j in range(14):
        wear.touch(box,[((-.3+j*.04,.1,0),.03)],('hand','tool','foot')[j%3],.5,seed=j)
"""}
failed = []
for version, code in cases.items():
    region.write_text(start + """
    import math
    from fitout import wear
    bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,-.025))
    box=bpy.context.object
    box.name='BOX_deck'
    box.scale=(1,1,.05)
    bpy.data.objects['BOX_test'].location.x=1
""" + code)
    task = s.lock(version, 'S1', [deliver(s, version)], 'wide')
    out = task / 'work' / 'out'
    try:
        execute(task)
    except AssertionError:
        # the fixture insists on success; a shot that the check refuses still wrote its check
        if not (out / 'check/check.json').is_file():
            raise
    log = (out / 'build.log').read_text(errors='replace')
    check = lib.read_json(out / 'check/check.json')
    errors = check['errors']
    valid = s.locked(version, 'S1')['valid']
    bad = [line for line in log.splitlines() if 'Cycles: out of SVM stack space, shader ' in line and '"stale"' not in line]
    named = [e for e in errors if 'too big for Cycles' in e and 'out of SVM stack space' in e]
    print(version, 'lines of Cycles', len(bad), 'errors', errors, 'valid', valid, flush=True)
    if version == 'S1a' and (bad or named or not valid):
        failed.append('the deck with three footprints should compile and lock')
    if version == 'S1c' and not named:
        failed.append('a material with twenty effects was not seen to be too big')
    if bad or named:
        if valid or not named:
            failed.append(version + ': a black material passed the lock')
    else:
        assert valid and not errors, check
assert not failed, failed
print('PASS')
