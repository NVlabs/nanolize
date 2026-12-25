# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Planted faults in the stand-in scene. Use the real data checks and render the actual blockouts on CPU."""
import json
import os
import shlex
import subprocess
from pathlib import Path

import _data_scene as data
import lib


def task_done(name, task, w, role):
    data.task_done(name, task, w, role)
    out = w / 'out'
    if role[0] == 'lead':
        # The stand-in lead normally frames a whole set. Here the pendulum IS the subject.
        base = out / 'base.py'
        text = base.read_text().replace('radius=0.12', 'radius=0.18')
        text = text.replace('    sc.camera = bpy.data.objects["CAM_" + sid]', """    sc.camera = bpy.data.objects["CAM_" + sid]
    sc.camera.animation_data_clear()
    sc.camera.location = (0, -4, 2.45)
    sc.camera.data.lens = 52
    sc.camera.rotation_euler = (math.pi / 2, 0, 0)
    m = bpy.data.materials["BASE_bob"].node_tree.nodes["Principled BSDF"]
    m.inputs["Emission Color"].default_value = (1, .28, .03, 1)
    m.inputs["Emission Strength"].default_value = 1.5""")
        base.write_text(text)
    if name == 'sim_a':
        # From the first frame's start, the step at frame 6 goes backwards for one frame.
        p = out / 'simulate.py'
        code = """    i = round((5 / P['fps'] - P['t0']) * P['rate'])
    for v in ch.values():
        v[i] = v[i - round(2 * P['rate'] / P['fps'])]
"""
        p.write_text(p.read_text().replace('    a, events =', code + '    a, events ='))
        data.program(w)
    elif name.startswith(('draft_', 'time_draft_')):
        if name.startswith('time_'):
            (w / 'src').symlink_to(task['ro'][0].split(':')[0])
        # The test runner's CPU adapter, in place of the GPU inside the pool.
        init = "import sys; sys.path.insert(0, %r); import cuda_setup" % str(Path.home() / 'work/harness/kit')
        cmd = task['cmd'].replace('cd ~/work && ', '').replace('~/kit/', str(data.TREE / 'kit') + '/')
        cmd = cmd.replace('~/blender/', str(Path.home() / 'blender') + '/')
        cmd = cmd.replace('-t 8', '-t 2 --python-expr ' + shlex.quote(init))
        p = subprocess.run(['bash', '-c', cmd], cwd=w, timeout=120)
        assert p.returncode == 0, (out / ('time.log' if name.startswith('time_') else 'draft.log')).read_text()[-2300:]
    elif name == 'rank_motion' and os.environ.get('NO_RANK'):
        a = lib.read_json(w / 'answer.json')
        a['decision'] = 'not observed'
        lib.write_json(w / 'answer.json', a)
