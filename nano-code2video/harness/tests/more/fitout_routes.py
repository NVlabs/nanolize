# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Impossible routes must be reported. Check the actual coil envelope against the floor."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from _fitout_util import blender, rows

out = blender(r'''
bpy.ops.mesh.primitive_cube_add(size=.1, location=(0,0,.2))
cube = bpy.context.object
blocked = parts.cable([(-.2,0,.2),(.2,0,.2)], slack=0, avoid=[cube], name='blocked')
print('ROUND', float(np.abs(np.array(json.loads(blocked['fit_path'])) - (0,0,.2)).max(1).min()))   # 0.05: on the cube's skin
parts.cable([(-.2,0,.5),(.2,0,.5)], slack=0, avoid=[cube], name='clear')
# wholly inside a closed thing the line's skin crosses nothing: its centre line is asked as well
bpy.ops.mesh.primitive_cube_add(size=.1, location=(0,0,1))
parts.cable([(-.02,0,1),(.02,0,1)], slack=0, avoid=[bpy.context.object], name='inside')
a = parts.cable([(0,0,.025),(.5,0,.025)], kind='curly', slack=.1, floor=0)
print('LOW', co(a)[:,2].min())
parts.pipe([(0,0,.007),via('p',(.2,0,0)),(.2,.2,.007)], d=.008, name='corner')
parts.pipe([(0,0,0),(.1,0,0),(.1,.02,0)], d=.008, bend_radius=.024, ends=(None,None), name='tight')
parts.tube_frame([(0,0,0),(0,0,.5),(.6,0,.5),(0,.3,.5)], [(0,1,2),(1,3)], name='unjoined')
parts.tube_frame([(0,0,0),(.5,0,0),(.25,0,0),(.25,.3,0)], [(0,1),(2,3)], name='tee')
parts.tube_frame([(0,0,2),(.6,.4,2),(0,.4,2),(.6,0,2)], [(0,1),(2,3)], name='crossed')
parts.cable([(0,0,0),(.3,0,0),(.1,0,0)], slack=0, name='fold')
parts.cable([(0,0,.006),via('p',(.25,0,0)),(.5,0,.006)], kind='curly', slack=0, name='coil')
panel = parts.plate((.2,.1), holes=[(-.05,0,.0065),(.05,0,.0065)], name='drilled')
parts.fasten(panel, pattern=[(-.05,0),(.05,0)], size='M6', wander_mm=0)
route = [(0,0,.007),(.4,0,.007)]
for opts in (dict(follow=cube),dict(avoid=[cube]),dict(floor=.05)):
    try:
        parts.pipe(route, **opts)
        print('IGNORED', list(opts)[0])
    except ValueError:
        pass
try:
    parts.pipe([route[0],via('tie',(.2,0,0)),route[-1]])
    print('IGNORED tie')
except ValueError:
    pass
c = via('p',(.2,0,0),fastener='M8',material='brass')
good = parts.pipe([route[0],c,route[-1]],name='straight')
clip = good.children[0]
print('HARDWARE', int('FIT_brass' in clip.data.materials), int(clip.children[0].name.startswith('bolt_M8')))
try:
    plain = parts.cable([via('point',(0,0,0)), via('point',(.1,0,0))])
    print('PLAIN', int(np.allclose(np.array(json.loads(plain['fit_path']))[[0,-1]], [(0,0,0),(.1,0,0)])))
except TypeError:
    print('PLAIN', 0)
''')
warnings = {s.split()[2] for s in out.splitlines() if s.startswith('FITOUT WARNING')}
low = float(rows(out, 'LOW ')[0][0])
assert {'inside','corner','tight','unjoined','crossed','fold','coil','drilled'} <= warnings and not {'clear','tee','straight'} & warnings and low >= -1e-6, (warnings, low)
assert float(rows(out, 'ROUND ')[0][0]) >= .05 + .003, 'a cable led straight at a cube must go round it: %s' % rows(out, 'ROUND ')
assert rows(out, 'PLAIN ')[0] == ['1']
assert 'IGNORED' not in out and rows(out,'HARDWARE ')[0] == ['1','1']
print('fitout_routes ok')
