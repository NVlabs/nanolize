# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Config `film_look_camera` is read at the scheduler's start. A value that the pass after the farm would refuse
(a kind that does not exist, a list, a number) stops the scene there with a sentence, before a session or a frame
is paid for: found only by the pass, it costs the whole farm and the film is then made from the farm's own
pictures, which carry no exposure of the camera. Without `film_look` the key means nothing and stops nothing.
On a CPU with stand-in sessions.

    python cam_lookcfg.py TREE        exit 0 = pass
"""
import json
import os
import subprocess
import sys

from _revise import tree, root

sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import camkind  # noqa: E402

good = [None, False, '', 'off', 'shot', dict(kind='dash'), dict(exposure=dict(tau_dark=2.0)), dict(kind='action', exposure={}, process=dict(noise=0.0), gain=2.0)]
for v in good + list(camkind.KINDS):
    got = camkind.look_camera(dict(film_look='none', film_look_camera=v))
    assert got == (None if v in (None, '') else 'off' if v is False else v), (v, got)
# "off" (or false) with camera shots would deliver them as lit: the two keys do not go together
for v in ('off', False):
    try:
        camkind.look_camera(dict(film_look='none', camera_kind='action', film_look_camera=v))
        raise SystemExit('the config took film_look_camera = %r with camera_kind' % (v,))
    except ValueError as e:
        assert 'camera_kind' in str(e), e
    assert camkind.look_camera(dict(camera_kind='action', film_look_camera=v)) is None      # without film_look nothing is read
assert camkind.look_camera(dict(film_look='none', camera_kind='action', film_look_camera='dash')) == 'dash'
wrong = ['acton', 'Action', 'film', 7, True, ['dash'], dict(kind='acton'), dict(kind='action', exposure='fast'), dict(kind='action', proces=dict(noise=0)),
         dict(kind='action', gain='high')]
for bad in wrong:
    try:
        camkind.look_camera(dict(film_look='none', film_look_camera=bad))
        raise SystemExit('the config took film_look_camera = %r' % (bad,))
    except ValueError as e:
        assert 'film_look_camera' in str(e), e
    for cfg in (dict(film_look_camera=bad), dict(film_look='', film_look_camera=bad), dict(film_look=None, film_look_camera=bad)):
        assert camkind.look_camera(cfg) is None, ('without film_look the key is not read', cfg)
assert camkind.look_camera({}) is None and camkind.look_camera(None) is None
print('values ok')

# ---- the scheduler: a wrong value stops the scene before its first task
base = root('cam_lookcfg')
run = base / 'wrong'
env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(dict(film_look='none', film_look_camera='acton')))
for k in ('KILL', 'PLUG'):
    env.pop(k, None)
p = subprocess.run([sys.executable, '-Bu', str(tree / 'tests/more/_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                   text=True, timeout=800)
assert p.returncode != 0 and 'film_look_camera' in p.stdout and 'acton' in p.stdout, ('the scene started with a camera the pass will refuse', p.returncode, p.stdout[-1500:])
assert not (run / 'stage' / '1-lead.json').exists() and not (run / 'farm' / 'plan.json').exists(), 'a stage ran before the config was refused'
print('scheduler start ok')
print('cam_lookcfg: ok')
