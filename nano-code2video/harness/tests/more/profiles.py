# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Launch defaults, including the boundary between a film and its scenes. No worker or login."""
import json
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401
import configref
import lib
import profiles

tmp = tempfile.TemporaryDirectory()
pool = Path(tmp.name)
(pool / 'install').symlink_to(tree)
brief = pool / 'spool.md'
brief.write_text('A spool unwinds on a workbench.')
plain = dict(scene=str(brief), judge_min=4, pilot_render_min=7, closure_rounds=0, selfcheck=False)


def launch(name, cfg, *args, driver='scene', ok=True):
    settings = pool / (name + '.json')
    settings.write_text(json.dumps(cfg))
    p = subprocess.run(['bash', tree / 'tools/launch.sh', pool, driver, name, settings, '--no-auth', *args],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)
    assert (p.returncode == 0) == ok, p.stdout
    if not ok:
        assert not (pool / name).exists(), name
        return p.stdout
    return json.loads((pool / name / 'config.json').read_text())


def first_task(run):
    # Hand out the lead, stop before any worker would take it. Fix the clock so even the deadlines compare.
    with patch.object(sys, 'argv', [str(tree / 'sched.py'), str(run)]):
        start = runpy.run_path(str(tree / 'sched.py'))['stage_lead']
    lib.WARM = run / 'warm'
    lib.WARM.mkdir()
    lib.C.CFG = None
    with patch.object(lib, '_beat', lambda: None):
        lib.init(run)
    with patch.dict(start.__globals__, wait=sys.exit), patch.object(lib, 'pace', lambda: None), patch('time.time', return_value=1000):
        try:
            start()
        except SystemExit as stop:
            assert stop.code == ['lead'], stop.code
    return [(run / f).read_bytes().replace(str(run).encode(), b'{run}') for f in
            ('tasks/lead.json', 's/lead/PROMPT.md', 's/lead/inputs/AGENTS.md', 's/lead/attachments.json')]


# Nothing is added to the run's settings, driver or pin. These are all the scheduler sees at start.
assert launch('old', plain) == launch('base', plain, '--profile', 'base') == plain
for file in ('config.json', 'sched.json', 'release.sha256'):
    assert (pool / 'base' / file).read_bytes() == (pool / 'old' / file).read_bytes()
assert first_task(pool / 'old') == first_task(pool / 'base')
assert not (pool / 'old/preflight.json').exists()
assert (pool / 'old/config.json').read_text() == json.dumps(plain, indent=1)
assert 'profile' in launch('wrong', dict(profile='bogus'), ok=False)
assert 'profile' in launch('nested', dict(scene_cfg=dict(profile='film')), ok=False)

s = launch('spool', dict(plain, accept_off=['closure_rounds', 'selfcheck', 'qc_act', 'real_check', 'shot_readings']), '--profile', 'film')
assert all(s[k] == v for k, v in plain.items())
assert s['closure'] == 'act' and s['closure_sessions'] == s['closure_drop'] == 2 and s['closure_triage_min'] == 8
assert s['pilot_close_wait_min'] == s['closure_wait_min'] == 18 and s['pilot_close_render'] and s['pilot_optical']
assert s['real_check'] == 'notes' and s['master_peak'] == 'fix' and 'edit_wait_min' not in s
assert s['master_peak_most_db'] == 3 and s['master_peak_tries'] == 2
assert not set(s) - configref.known()
assert 'closure_sessions' in launch('bad', dict(profile='film', closure_sessions=-1), ok=False)
assert 'pilot_render_min' in launch('clock', dict(profile='film', pilot_render_min=float('inf')), ok=False)

assert profiles.scene_settings(dict(judge_min=5.99))['closure_wait_min'] == 28
assert 'pilot_close_wait_min' in launch('invalid', dict(profile='film', pilot_close_wait_min=float('nan')), ok=False)

f = launch('f', dict(profile='film', scene_runs=['a', 'b'], master_peak='report', scene_cfg=dict(closure_wait_min=0),
                     graphic_cfg=dict(master_peak='off'), accept_off=['master_peak', 'qc_act', 'scene_cfg.closure',
                     'scene_cfg.qc_act', 'scene_cfg.real_check', 'timeline_runs']), driver='film')
assert f['edit_wait_min'] == 0 and f['timeline'] and f['master_peak'] == 'report' and 'closure' not in f
assert f['scene_cfg']['closure_wait_min'] == 0 and f['scene_cfg']['pilot_close_wait_min'] == 28
assert f['scene_cfg']['master_peak'] == 'fix' and f['graphic_cfg']['master_peak'] == 'off'
assert not (set(f) | set(f['scene_cfg'])) - configref.known()
assert profiles.expand(dict(mode='solo'), 'sched.py', 'film')[1] == dict(profiles.MASTERS, mode='solo')
rev = profiles.expand(dict(adopt='previous'), 'sched.py', 'film')[1]
assert rev['selfcheck'] and rev['pilot_close_render'] and 'closure' not in rev and 'real_check' not in rev
print('base unchanged, film defaults and explicit overrides, bounds, solo and revision checked')
