# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A refused launch makes no run, a launch with waivers repeats just those at delivery."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401
import profiles
import deliver

tmp = tempfile.TemporaryDirectory()
pool = Path(tmp.name)
(pool / 'install').symlink_to(tree)
config = pool / 'settings.json'
run = pool / 'reel'


def launch(settings, *args, film=False, ok=False):
    config.write_text(json.dumps(settings))
    p = subprocess.run(['bash', tree / 'tools/launch.sh', pool, 'film' if film else 'scene', run.name, config,
                        '--no-auth', *args], text=True, stderr=subprocess.STDOUT, stdout=subprocess.PIPE, timeout=60)
    assert (p.returncode == 0) == ok, p.stdout
    if not ok or '--check-config' in args:
        assert sorted(p.name for p in pool.iterdir()) == ['install', 'settings.json'], list(pool.iterdir())
    return p.stdout


# A film can waive a check of the final cut without waiving it in the scenes or in the graphic overrides.
f = dict(scene_runs=['one', 'two'], film_text='A spool unwinds.', graphic=True, free=True,
         qc_act='act', qc=False, scene_cfg=dict(qc_act='report'), graphic_cfg=dict(master_peak='off'))
required = ['graphic_cfg.master_peak', 'qc_act', 'scene_cfg.qc_act', 'scene_cfg.real_check', 'timeline_runs']
for missing in ([], ['qc_act'], required + ['*'], required + ['qc_act']):
    answer = launch(dict(f, accept_off=missing), '--profile', 'film', film=True)
    assert json.dumps(required) in answer and 'qc is disabled' in answer, answer

assert 'top level' in launch(dict(scene_runs=['one'], scene_cfg=dict(accept_off=[])), film=True)
assert 'list' in launch(dict(accept_off='all'))
assert 'list' in launch(dict(accept_off=[2]))
base = launch(dict(accept_off=[]))
assert all(k in base for k in ('closure', 'selfcheck', 'shot_readings'))
assert 'Checks off: none' in launch(dict(research=True, qc_act='act', shot_readings=True), '--profile', 'film', '--check-config', ok=True)
assert 'real_check' in launch(dict(ref=str(pool)), '--profile', 'film')
assert 'motion_review' in launch(dict(data=True), '--profile', 'film')
guards = dict(r2_guard='off', fix_keep=0, sound_silent_ok=True, sim_fallback=True, qc_act='act', qc_early_wait_min=0)
team = profiles.scene_off(guards)
assert {'r2_guard', 'fix_keep', 'qc_early_wait_min'} <= set(team)
assert not {'sound_silent_ok', 'sim_fallback'} & set(team)
solo = profiles.scene_off(dict(guards, mode='solo', sound='follow', data=True))
assert {'sound_silent_ok', 'sim_fallback'} <= set(solo)
assert not {'r2_guard', 'fix_keep', 'qc_early_wait_min'} & set(solo)
assert 'r2_guard' in profiles.scene_off(dict(r2_keep=0))
assert 'r2_guard' not in profiles.scene_off(dict(r2_guard='pieces'))
assert 'fix_min' not in profiles.scene_off(dict(fix_min=.25))
assert 'fix_min' in profiles.scene_off(dict(fix_min=0))
for explicit in (dict(closure='report'), dict(fix_min=0), dict(closure_wait_min=0), dict(closure_triage_min=0)):
    assert 'closure' in profiles.scene_off(profiles.scene_settings(explicit))
assert 'pilot_close_render' in profiles.scene_off(profiles.scene_settings(dict(pilot_close='off')))
assert 'pilot_optical' in profiles.scene_off(profiles.scene_settings(dict(pilot_probe=False)))
assert 'qc_again' in profiles.scene_off(profiles.scene_settings(dict(qc_act='act', qc_again=0)))
assert 'scene_cfg.qc_again' in profiles.checks_off(dict(design='onpicture', scene_cfg=dict(qc_act='act')), 'film.py')
assert 'qc_again' not in profiles.scene_off(dict(qc_act='act', qc_again=None))
assert 'master_peak' in profiles.delivery_off(dict(master_peak='fix', master_peak_tries=0))
rev = dict(adopt=str(pool), real_check='notes', closure='act')
assert {'closure', 'real_check', 'revise_close'} <= set(profiles.scene_off(rev))
rev['revise_close'] = 'gate'
assert 'revise_close' not in profiles.scene_off(rev)
assert 'revise_close' in profiles.scene_off(dict(rev, no_codex=True))
assert 'revise_close' in profiles.scene_off(dict(rev, pilot_close_wait_min=0))
assert 'revise_close' in profiles.scene_off(dict(rev, judge_min=0))
assert 'r2_guard' not in profiles.scene_off(dict(rev, r2_guard='off'))
assert 'revise_close' in profiles.scene_off(dict(rev, pilots='off'))

assert 'qc_wait_min' in profiles.scene_off(dict(qc_act='act', qc_wait_min=0))
for k in ('closure_rounds', 'closure_sessions'):
    assert k in profiles.scene_off(dict(closure='act', **{k: 0}))
_, partial = profiles.expand(dict(allow_partial_film=True, nolimit=True, time_scale=.5,
                                  scene_cfg=dict(fix_min=1, time_scale=2)), 'film.py', 'film')
assert {'edit_sources', 'scene_cfg.closure'} <= set(profiles.checks_off(partial, 'film.py'))
# The driver takes old scene settings only where scene_cfg leaves a key out (revfilm.Revision.carried).
_, again = profiles.expand(dict(adopt='prior', scene_cfg=dict(qc_act='act', revise_close='gate')), 'film.py', 'film')
continued = dict(dict(qc=False, pilots='off', pilot_probe=False, finish_retry=0, pilot_close_judges=0, fix_keep=0), **again['scene_cfg'])
assert set(profiles.scene_off(dict(continued, adopt='prior'))) == {'qc_again', 'closure', 'real_check'}
_, again = profiles.expand(dict(adopt='prior', scene_cfg=dict(qc=False, pilots='off')), 'film.py', 'film')
assert again['scene_cfg']['qc'] is False and again['scene_cfg']['pilot_close'] == 'off'

answer = launch(dict(f, accept_off=required[::-1]), '--profile', 'film', film=True, ok=True)
assert (pool / 'runs.txt').read_text() == str(run) + '\n'
for name in f['scene_runs']:
    assert (pool / name / 'config.json').read_text() == '{}' and not (pool / name / 'preflight.json').exists()
record = json.loads((run / 'preflight.json').read_text())
assert record['accept_off'] == required and record['profile'] == 'film'
assert 'accept_off' not in json.loads((run / 'config.json').read_text())
# No second copy on restart and no loss of the earlier delivery record.
where = run / 'film'
deliver.lack('missing', 'a subtitle', where=where)
for _ in range(2):
    said = []
    assert deliver.last(0, lambda *a: said.append(' '.join(map(str, a))), where=where, what='film') == 0
    assert deliver.read(where)['preflight'] == record and 'a subtitle' in said[-1]
out = subprocess.check_output([sys.executable, tree / 'report.py', run], text=True, timeout=60)
assert json.loads((run / 'report.json').read_text())['delivery']['preflight'] == record
for line in profiles.lines(record):
    assert answer.splitlines().count(line) == said.count(line) == out.splitlines().count(line) == 1, (line, answer, said, out)
print('refusal before held scenes, exact waivers, disabled checks, revision and delivery replay verified')
