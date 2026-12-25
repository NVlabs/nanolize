# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Settings and variants inside the scene scheduler, on a CPU with stand-in sessions (_scene.py).

1. A scene whose config has neither `settings` nor `variants`: nothing of them appears. No text about settings in
   any prompt, no `settings` in the contract that is handed on, no note, no RUN/variants.
2. `settings: {...}` and `variants: [...]` in the config: the lead is told, with the list the film asks for; the
   contract in hand/ and set/ has the block as asked although the stand-in lead declared nothing (and the stage
   record says so); every session that writes code for the build is told what the settings are; judges and the
   sound session are not. The scene hands out the same tasks as in (1), and every prompt is the prompt of (1) with
   the paragraph added. After 7-film the folders RUN/variants/NAME are there, pinned, with their plans, and are in
   the pool's runs.txt; the entry that cannot be made is said in the log and left out; the scene ended well and
   nothing was started for the variants by the scene itself.
3. `settings: true` and a lead that declares some: the lead is told without a list; the block is handed on in the
   long form whatever short form the lead used, an entry with an unusable name is left out and named; the later
   sessions are told what the lead declared."""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
import release  # noqa: E402
import variant  # noqa: E402

root = Path(tempfile.mkdtemp(prefix='variant_scene-'))
ASKED = {'weather': {'default': 'rain', 'values': ['rain', 'dry'], 'what': 'rain on everything, or none'}, 'lamps': True}
DECLARE, USE = '## Settings: the same scene, made again with one thing changed', '## This scene has settings'


def scene(run, config=None, plug=None):
    env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(config or {}))
    for k in ('KILL', 'PLUG'):
        env.pop(k, None)
    if plug:
        env['PLUG'] = str(here / plug)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=600)
    assert p.returncode == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists(), p.stdout[-3000:]
    return p.stdout


def read(p):
    return json.loads(Path(p).read_text())


def prompts(run):
    """{task name: (the first word of its role, its prompt with the run's own path taken out)}. A reader of the plan
    is named after the contract it reads (a digest): the name without it."""
    return {re.sub(r'^(plan_read_[a-z]+)_[0-9a-f]{8}$', r'\1', p.parent.name):
            ((p.parent / 'inputs' / 'ROLE').read_text().split()[0], p.read_text().replace(str(run), 'RUN')) for p in run.glob('s/*/PROMPT.md')}


def given(run):
    """{task: {the file it was given: digest}} for the build script and the settings module (attachments.json)."""
    return {p.parent.name: {k: x for k, x in read(p).items() if k in ('out/build.py', 'out/settings.py')} for p in run.glob('s/*/attachments.json')}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ---------------------------------------------------------------- 1. off
off = root / 'off'
out = scene(off)
p_off = prompts(off)
# What a scene without the key hands to its tasks is the kit's build script and nothing of this package: no session
# and no lock gets another file or other bytes than before (the journal records are made of these digests).
g_off = given(off)
import camkind  # noqa: E402
with camkind.build(tree / 'kit', False) as handed:     # (a scene without `camera_kind` is handed the kit's script without the camera's sections: camkind.build)
    plain_build = handed.read_bytes()
assert g_off['lead'] == {'out/build.py': hashlib.sha256(plain_build).hexdigest()}, g_off['lead']
assert b'--set' not in plain_build and b'c2v_settings' not in plain_build and b'import settings' not in plain_build      # the kit's script knows nothing of them
assert not [n for n, g in g_off.items() if 'out/settings.py' in g] and not (tree / 'kit' / 'settings.py').exists()
assert not [n for n, (_, t) in p_off.items() if DECLARE in t or USE in t or 'settings.get' in t]
for d in ('hand', 'set'):
    assert 'settings' not in read(off / d / 'contracts.json')
lead = read(off / 'stage/1-lead.json')
assert 'settings' not in lead['note'] and not (off / 'variants').exists()

# ---------------------------------------------------------------- 2. the film asks for settings and for variants
pool = root / 'pool'
on = pool / 'on'
pool.mkdir()
(pool / 'runs.txt').write_text(str(on) + '\n')
wanted = [['mesh', '--view', 'mesh', '--style', 'solid'], 'dry --set weather=dry --frames 1:12', ['snow', '--set', 'weather=snow'],
          'part --view mesh --shots S2 --res 64 36', ['wipe', '--view', 'mesh', '--beside', 'film', '--layout', 'wipe']]
out = scene(on, dict(settings=ASKED, variants=wanted))
p_on = prompts(on)
block = dict(weather=dict(default='rain', what='rain on everything, or none', data=False, values=['rain', 'dry']), lamps=dict(default=True, what='', data=False))
for d in ('hand', 'set'):
    assert read(on / d / 'contracts.json')['settings'] == block, read(on / d / 'contracts.json').get('settings')
note = read(on / 'stage/1-lead.json')['note']['settings']
assert 'setting weather: the film asks for it and the contract did not declare it: added as asked' in note and 'lamps' in note, note
told_lead = variant.settings_note('LEAD.md', on / 'hand/contracts.json', dict(settings=ASKED))
told = variant.settings_note('BUILDER.md', on / 'hand/contracts.json', dict(settings=ASKED))
assert told_lead.count(DECLARE) == 1 and USE not in told_lead and 'The film asks for these settings' in told_lead
assert '  - `weather`: `rain` (the film), `dry`. rain on everything, or none.\n' in told_lead and '  - `lamps`: `true` (the film) or another value of that kind.\n' in told_lead
assert told.count(USE) == 1 and DECLARE not in told and '`weather`: `rain` (the film), `dry`' in told and '@' not in told + told_lead and '<!--' not in told + told_lead
assert sorted(p_on) == sorted(p_off), sorted(set(p_on) ^ set(p_off))    # the same tasks
g_on = given(on)                                     # the lead gets the build script that knows --set and the module its code imports
assert g_on['lead'] == {'out/build.py': sha(tree / 'kit' / 'sets' / 'build.py'), 'out/settings.py': sha(tree / 'kit' / 'sets' / 'settings.py')}, g_on['lead']
print('with settings: %d tasks were given the build script, %d of them the settings module beside it'
      % (sum('out/build.py' in g for g in g_on.values()), sum(len(g) == 2 for g in g_on.values())), flush=True)
quiet = {'lead', 'judge', 'sound', 'critic'}
seen = set()
for name, (role, text) in p_on.items():
    if role == 'lead':
        assert text.count(told_lead) == 1 and text.replace(told_lead, '') == p_off[name][1], name
    elif USE in text:
        assert role not in quiet and text.count(told) == 1 and text.replace(told, '') == p_off[name][1], (name, role)
        seen.add(role)
    else:
        assert role not in ('builder', 'integrator', 'round2', 'shot', 'fix') and text == p_off[name][1], (name, role)
assert {'builder', 'integrator', 'round2', 'shot', 'fix'} <= seen, seen
assert not [n for n, (role, text) in p_on.items() if role == 'judge' and 'settings' in text]

vs = on / 'variants'
assert sorted(p.name for p in vs.iterdir()) == ['dry', 'mesh', 'part'], sorted(p.name for p in vs.iterdir())
assert "variant ['snow', '--set', 'weather=snow'] LEFT OUT: setting weather has no value 'snow' (it has: rain, dry)" in out, out[-3000:]
# the stand-in scene renders three frames of each shot and cuts no film (farm_frames): nothing to stand beside
assert "variant ['wipe', '--view', 'mesh', '--beside', 'film', '--layout', 'wipe'] LEFT OUT: the run rendered only chosen frames" in out, out[-3000:]
plan = read(on / 'farm/plan.json')
n = sum(g['frames'] for g in plan['groups'])
assert n == 6 and [g['pick'] for g in plan['groups']] == [[1, 6, 12]] * 2
for name, mode, frames in (('mesh', 'view', 6), ('dry', 'set', 6), ('part', 'view', 3)):
    v = vs / name
    p, ask = read(v / 'plan.json'), read(v / 'ask.json')
    assert p['mode'] == mode and p['frames'] == frames and ask['by'] == 'config' and read(v / 'sched.json') == dict(script='variant.py'), (name, p['frames'])
    release.verify(v)                                # pinned to this install with its own scheduler, like every run a node takes
    assert not list((v / 'tasks').iterdir()) and not list((v / 'q' / 'todo').iterdir()) and not (v / 'stop.flag').exists()      # made by the pool, not here
    assert 'variant %s: made (%d frames)' % (name, frames) in out, out[-3000:]
    for row in p['shots']:
        assert Path(row['source_blend']).is_file() and str(on / 's') in row['source_blend']
assert read(vs / 'mesh' / 'ask.json')['beside'] == [] and read(vs / 'part' / 'plan.json')['resolution'] == [64, 36]
assert [r['frames'] for r in read(vs / 'part' / 'plan.json')['shots']] == [[1, 6, 12]] and read(vs / 'part' / 'plan.json')['strip']      # the frames the scene rendered
dry = read(vs / 'dry' / 'plan.json')
assert dry['settings']['given'] == dict(weather='dry') and all('--save --set weather=dry' in r['make'][0]['cmd'] for r in dry['shots'])
assert (pool / 'runs.txt').read_text().split('\n') == [str(on), str(vs / 'mesh'), str(vs / 'dry'), str(vs / 'part'), '']
assert read(on / 'stage/7-film.json') and not (on / 'failed.flag').exists()
plain = lambda run: sorted(re.sub(r'^(plan_read_[a-z]+)_[0-9a-f]{8}', r'\1', p.name) for p in (run / 'tasks').iterdir())
assert plain(on) == plain(off)                       # the scene itself handed out nothing more

# ---------------------------------------------------------------- 3. the lead declares
own = root / 'own'
out = scene(own, dict(settings=True), plug='_variant_plug.py')
got = read(own / 'hand/contracts.json')['settings']
assert got == dict(hour=dict(default='noon', what='', data=False, values=['noon', 'dusk']), crowd=dict(default=True, what='people on the quay', data=True),
                   tide=dict(default=0.4, what='', data=False)), got
assert read(own / 'set/contracts.json')['settings'] == got
note = read(own / 'stage/1-lead.json')['note']['settings']
assert "setting 'no name'" in note and 'left out' in note, note
p_own = prompts(own)
lead_text = variant.settings_note('LEAD.md', own / 'hand/contracts.json', dict(settings=True))
assert DECLARE in lead_text and 'The film asks for' not in lead_text and '@' not in lead_text and '<!--' not in lead_text
assert [t.count(lead_text) for _, (role, t) in p_own.items() if role == 'lead'] == [1]
told = variant.settings_note('SHOT.md', own / 'hand/contracts.json', dict(settings=True))
assert '`hour`: `noon` (the film), `dusk`.' in told and '`crowd`: `true` (the film) or another value of that kind. people on the quay. It changes the scene\'s data' in told, told
assert all(t.count(told) == 1 for _, (role, t) in p_own.items() if role in ('builder', 'shot', 'fix'))
assert not (own / 'variants').exists()
print('ok')
