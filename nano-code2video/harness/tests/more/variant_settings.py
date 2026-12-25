# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The settings of a scene (kit/sets/settings.py and kit/sets/build.py, the scheduler's side in variant.py).

1. The block of a contract: the long form, the two short forms, and what is wrong with a block said and left out;
   a value that is no text, finite number or switch is refused in both ways of giving one.
2. In a process: every setting has its default; --set replaces it, typed like the contract's values; C2V_SET (a JSON
   object) does the same and --set wins over it; a setting or a value the contract does not have is an error; what
   no code asked for is reported, and so is a name asked for that the contract does not declare.
3. A program that is not Blender (as the data program): `import settings` is the given file beside it and finds the
   contract there; --set on its command line and C2V_SET in its environment both reach it.
4. A build with the given build script: the modules read the settings, the report lists the values, the ones given
   and the one nothing read, the saved file carries them; --set changes what is built; a wrong --set stops the build
   before anything is built; the set preview hands --set to the Blender of each shot, and its report says a setting
   was read when the build of one shot read it (only S1 reads `hour`, only S2 asks for a name nobody declared).
5. A scene without settings gets the kit's build script: it does not know --set, the report has no `settings`, the
   saved file no mark; a settings.py of the scene's own is what its modules import, and a module that tries the
   name and finds none is built as it always was (the kit has no module of that name on its path).
6. The scheduler's side: without the config key nothing is said to anybody, the contract is handed on without the
   block whatever the lead wrote, and every session gets the kit's build.py alone; with it the lead (LEAD.md, SOLO.md,
   whatever role the config names for a solo author) is told how to declare them (and which the film asks for), the
   sessions that write code are told what there is, the handed contract has the block as the kit normalises it, with
   the film's settings first when there are more than a contract may have, and the sessions get the two given files."""
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'core'))
from fixture import *  # noqa: E402,F401,F403
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _variant_util import blender, inspect, give_settings  # noqa: E402
import variant  # noqa: E402

S = variant.kit_settings()
BLOCK = {'weather': {'default': 'rain', 'values': ['rain', 'dry'], 'what': 'rain falls, or none'}, 'drops': 200, 'spare': ['a', 'b'],
         'night': {'default': False, 'data': True}}

# 1
block, problems = S.norm(BLOCK)
assert problems == [] and list(block) == ['weather', 'drops', 'spare', 'night'], (block, problems)
assert block['weather'] == dict(default='rain', values=['rain', 'dry'], what='rain falls, or none', data=False)
assert block['drops'] == dict(default=200, what='', data=False) and block['spare'] == dict(default='a', values=['a', 'b'], what='', data=False)
assert block['night'] == dict(default=False, what='', data=True)
assert S.norm(None) == ({}, []) and S.norm([1])[0] == {} and S.norm([1])[1]
bad, problems = S.norm({'2fast': 1, 'ok': 1, 'none': {}, 'odd': {'default': 'x', 'values': ['a', 'b']}, 'deep': {'default': [1]}, 'vals': {'values': []}})
assert list(bad) == ['ok', 'odd'] and bad['odd']['values'] == ['x', 'a', 'b'] and len(problems) == 5, (bad, problems)

# 2
con = dict(shots=[], settings=BLOCK)
S.use(con, [], '')
assert S.values() == dict(weather='rain', drops=200, spare='a', night=False) and S.report()['unread'] == ['drops', 'night', 'spare', 'weather']
assert S.get('weather') == 'rain' and S.get('drops') == 200 and S.get('fog') is None and S.get('fog', 3) == 3
r = S.report()
assert r['given'] == {} and r['unread'] == ['night', 'spare'] and r['undeclared'] == ['fog'], r
S.use(con, ['weather=dry', 'drops=50', 'night=true'], '')
assert (S.get('weather'), S.get('drops'), S.get('night')) == ('dry', 50, True) and type(S.get('drops')) is int
assert S.report()['given'] == dict(weather='dry', drops=50, night=True) and S.changes_data(['night']) and not S.changes_data(['weather', 'drops'])
S.use(con, [], '{"weather": "dry", "drops": 2.5}')
assert S.get('weather') == 'dry' and S.get('drops') == 2.5
S.use(con, ['weather=rain'], '{"weather": "dry", "spare": "b"}')
assert S.get('weather') == 'rain' and S.get('spare') == 'b'
for items, env, word in ((['weather=snow'], '', 'has no value'), (['fog=1'], '', "no setting 'fog'"), (['weather'], '', 'NAME=VALUE'),
                         (['drops=many'], '', 'takes a value like'), ([], '{"weather": 1}', 'has no value'), ([], '[1]', 'not a JSON object'),
                         ([], '{"night": "yes"}', 'takes a value like')):
    try:
        S.use(con, items, env)
        raise AssertionError('accepted %r %r' % (items, env))
    except ValueError as e:
        assert word in str(e), (word, str(e))
for raw, word in (('[2]', 'needs a text'), ('{"a": 1}', 'needs a text'), ('null', 'needs a text')):
    try:
        S.use(con, [], '{"drops": %s}' % raw)
        raise AssertionError('accepted ' + raw)
    except ValueError as e:
        assert word in str(e), str(e)
S.use(con, ['drops=123456789012345678901'], '')
assert S.get('drops') == 123456789012345678901      # a whole number is not passed through a float
for item in ('drops=nan', 'drops=inf'):
    try:
        S.use(con, [item], '')
        raise AssertionError('accepted ' + item)
    except ValueError:
        pass
assert S.arguments(dict(weather='dry', drops=50, night=True)) == ['--set', 'drops=50', '--set', 'night=true', '--set', 'weather=dry']
assert json.loads(S.environment(dict(weather='dry'))) == dict(weather='dry')

# 3
k = kit()
prog = root / 'prog' / 'out'
prog.mkdir(parents=True)
write(prog / 'contracts.json', con)
give_settings(prog, k)                              # as the scheduler gives it to a scene with settings: out/settings.py
(prog / 'simulate.py').write_text('import json\nimport settings\n'
                                  'print(json.dumps([settings.get("weather"), settings.get("drops"), settings.report()]))\n')


def program(*args, env=None):
    e = {a: b for a, b in os.environ.items() if a != 'C2V_SET'}
    if env:
        e['C2V_SET'] = env
    p = subprocess.run([sys.executable, 'out/simulate.py', *args], cwd=root / 'prog', env=e, capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


assert program()[:2] == ['rain', 200] and program()[2]['unread'] == ['night', 'spare']
assert program('--set', 'weather=dry', '--set', 'drops=7')[:2] == ['dry', 7]
assert program(env='{"weather": "dry"}')[:2] == ['dry', 200]
assert program('--set', 'weather=rain', env='{"weather": "dry"}')[0] == 'rain'

# 4
s = module()
scene(s)
SET = s.SET
c = json.loads((SET / 'contracts.json').read_text())
write(SET / 'contracts.json', dict(c, settings=BLOCK))
(SET / 'region_box.py').write_text('''
import bpy
import settings
def build():
    bpy.ops.mesh.primitive_cube_add(size=0.8)
    box = bpy.context.object
    box.name = 'BOX_test'
    box['drops'] = settings.get('drops')
    if settings.get('weather') == 'rain':
        bpy.ops.mesh.primitive_plane_add(size=3, location=(0, 0, 2))
        bpy.context.object.name = 'BOX_rain'
    settings.get('night')
''')


def build(*args, ok=True):
    log = blender('--factory-startup', '-P', SET / 'build.py', '--', *args, ok=ok)
    return log, json.loads((SET / 'preview' / 'build_report.json').read_text()) if ok else None


plain_build = (SET / 'build.py').read_bytes()       # what the fixture put there: the kit's build script
assert plain_build == (k / 'build.py').read_bytes() and b'--set' not in plain_build and b'c2v_settings' not in plain_build and b'import settings' not in plain_build
give_settings(SET, k)
log, rep = build('--shot', 'S1', '--save')
assert rep['settings'] == dict(values=dict(weather='rain', drops=200, spare='a', night=False), given={}, unread=['spare'], undeclared=[]), rep['settings']
assert 'BUILD settings that nothing in this build read: spare' in log and rep['saved'] == 'scene_s1.blend'
film = inspect(SET / 'scene_s1.blend', root)
assert 'BOX_rain' in film['verts'] and json.loads(film['settings']) == rep['settings']['values']
log, rep = build('--shot', 'S1', '--save', '--set', 'weather=dry', '--set', 'drops=50')
assert rep['settings']['given'] == dict(weather='dry', drops=50) and rep['settings']['values']['weather'] == 'dry' and rep['settings']['unread'] == ['spare']
dry = inspect(SET / 'scene_s1.blend', root)
assert 'BOX_rain' not in dry['verts'] and 'BOX_test' in dry['verts'] and json.loads(dry['settings'])['drops'] == 50
assert dry['range'] == film['range'] and dry['camera'] == film['camera']
(SET / 'scene_s1.blend').unlink()
for args, word in ((['--set', 'weather=snow'], 'has no value'), (['--set', 'fog=1'], "no setting 'fog'")):
    log, _ = build('--shot', 'S1', '--save', *args, ok=False)
    assert 'build.py: ' in log and word in log and not (SET / 'scene_s1.blend').exists(), log[-600:]
log, rep = build('--preview', '--width', '64', '--samples', '1', '--set', 'weather=dry')
assert rep.get('per_shot') and rep['settings']['given'] == dict(weather='dry') and 'S1_f005.png' in rep['renders'], (rep.get('settings'), rep.get('renders'))
assert rep['settings']['unread'] == ['spare'] and not list(SET.glob('.settings-reads-*')), rep['settings']
# two shots that read different settings: the report of the set is the sum of what the builds of the shots read
two = dict(c, shots=c['shots'] + [dict(id='S2', frames=12, size='wide', intent='land')], settings=dict(hour=[9, 12], tide=['low', 'high'], calm=[True, False]))
write(SET / 'contracts.json', two)
(SET / 'region_box.py').write_text('''
import bpy
import sys
import settings
def build():
    bpy.ops.mesh.primitive_cube_add(size=0.8)
    bpy.context.object.name = 'BOX_test'
    a = sys.argv[sys.argv.index('--') + 1:]
    shot = a[a.index('--shot') + 1] if '--shot' in a else None
    if shot == 'S1':
        settings.get('hour')
    if shot == 'S2':
        settings.get('tide')
        settings.get('missing')
''')
log, rep = build('--preview', '--width', '64', '--samples', '1', '--children', '1', '--set', 'hour=12')
assert rep['settings']['unread'] == ['calm'] and rep['settings']['undeclared'] == ['missing'] and rep['settings']['given'] == dict(hour=12), rep['settings']
assert 'problems' not in rep['settings'] and set(rep['renders']) == {'S1_f005.png', 'S2_f006.png'}, rep

# 4b. A scene whose build script is not the kit's own (a scene led by data gets the kit's with a tail in the place of
# its last line): it is given beside the script that knows --set, as build_base.py, and that one runs it.
write(SET / 'contracts.json', dict(c, settings=BLOCK))
kit_text = (k / 'build.py').read_text()
assert kit_text.endswith('\n\nmain()\n')
(SET / 'build_base.py').write_text(kit_text[:-len('main()\n')] + "main()\nopen(os.path.join(HERE, 'tail_ran.txt'), 'w').write('yes')\n")
log, rep = build('--shot', 'S1', '--save', '--set', 'drops=50')
assert (SET / 'tail_ran.txt').read_text() == 'yes' and rep['settings']['given'] == dict(drops=50) and rep['saved'] == 'scene_s1.blend', (rep.get('settings'), log[-400:])
(SET / 'build_base.py').unlink()
(SET / 'tail_ran.txt').unlink()
log, rep = build('--shot', 'S1', '--save', '--set', 'drops=50')                  # and without it the kit's, as before
assert not (SET / 'tail_ran.txt').exists() and rep['settings']['given'] == dict(drops=50)

# 5
write(SET / 'contracts.json', c)
(SET / 'build.py').write_bytes(plain_build)
blender('--factory-startup', '-P', SET / 'build.py', '--', '--shot', 'S1', '--set', 'weather=dry', ok=False)      # the option is the other script's
(SET / 'settings.py').write_text('VALUE = 7\n')
(SET / 'region_box.py').write_text('''
import bpy
import settings
def build():
    bpy.ops.mesh.primitive_cube_add(size=0.8)
    bpy.context.object.name = 'BOX_test'
    bpy.context.object['value'] = settings.VALUE
''')
log, rep = build('--shot', 'S1', '--save')
plain = inspect(SET / 'scene_s1.blend', root)
assert 'settings' not in rep and 'BUILD settings' not in log and plain['settings'] is None and rep['packages'][0]['status'] == 'loaded', (rep, log[-400:])
(SET / 'settings.py').unlink()
# a module that tries the name and does without: nothing in the kit answers to it
(SET / 'region_box.py').write_text('''
import bpy
try:
    import settings
    WIDE = settings.BOX_WIDTH
except ModuleNotFoundError:
    WIDE = 0.8
def build():
    bpy.ops.mesh.primitive_cube_add(size=WIDE)
    bpy.context.object.name = 'BOX_test'
''')
log, rep = build('--shot', 'S1')
assert rep['packages'][0]['status'] == 'loaded' and 'settings' not in rep, (rep['packages'], log[-600:])
assert not (k / 'settings.py').exists() and not (k / 'settings').exists()

# 6
hand = s.HAND / 'contracts.json'
plain_contract = json.loads(hand.read_text())
OFF, ON, ASK = dict(mode='team'), dict(settings=True), dict(settings=BLOCK)
write(hand, dict(plain_contract, settings={'weather': ['wet', 'dry']}))          # a lead that wrote the block unasked
for name in ('LEAD.md', 'SOLO.md', 'BUILDER.md', 'SHOT.md', 'CRITIC.md'):
    assert variant.settings_note(name, hand, OFF) == '' and variant.settings_note(name, hand, dict(settings=False)) == '', name
cc, note = dict(plain_contract), {}
variant.settings_contract(hand, cc, note, None)
assert cc == plain_contract and note == {}
assert variant.given(k, OFF) == [(k / 'build.py', 'out/build.py')] == variant.given(k, dict(settings=None))
assert variant.given(k, ON) == [(k / 'sets' / 'build.py', 'out/build.py'), (k / 'sets' / 'settings.py', 'out/settings.py')]
write(hand, plain_contract)
lead = variant.settings_note('LEAD.md', hand, ON)
assert lead.startswith('\n## Settings') and 'settings.get(' in lead and '--set NAME=VALUE' in lead and 'The film asks' not in lead, lead
asked = variant.settings_note('SOLO.md', hand, ASK)
assert 'The film asks for these settings' in asked and '- `weather`: `rain` (the film), `dry`. rain falls, or none.\n' in asked, asked
assert '- `night`: `false` (the film) or another value of that kind. It changes the scene\'s data' in asked, asked
for text in (lead, asked):
    assert '<!--' not in text and '@' not in text, text
# whoever writes the contract alone is told, under whatever role file the config names; nobody else by that name
assert variant.settings_note('GRAPHIC.md', hand, dict(ASK, solo_role='GRAPHIC.md')) == asked
assert 'The film asks' in variant.settings_note('OWN_ROLE.md', hand, dict(ASK, solo_role='OWN_ROLE.md'))
assert variant.settings_note('GRAPHIC.md', hand, ASK) == '' and variant.settings_note('OWN_ROLE.md', hand, ASK) == ''
assert variant.settings_note('BUILDER.md', hand, ASK) == ''                     # nothing in the contract yet: nothing to tell a builder
long = variant.settings_note('LEAD.md', hand, dict(settings=dict(sky=dict(default='a', values=list('abcdefghijklmnopqrst'), what='w ' * 400))))
assert 'and 8 more' in long and 'the whole is in `contracts.json`' in long and len(long) < len(lead) + 900, len(long)
write(hand, dict(plain_contract, settings={'weather': ['wet', 'dry'], 'extra': 1}))
cc, note = dict(plain_contract), {}
variant.settings_contract(hand, cc, note, BLOCK)
assert list(cc['settings']) == ['weather', 'drops', 'spare', 'night', 'extra'] and cc['settings']['weather']['values'] == ['rain', 'dry'], cc['settings']
assert 'weather: declared otherwise' in note['settings'] and 'drops: the film asks for it' in note['settings'], note
cc2, note2 = dict(plain_contract), {}
variant.settings_contract(hand, cc2, note2, True)
assert cc2['settings'] == S.norm({'weather': ['wet', 'dry'], 'extra': 1})[0] and note2 == {}
# twelve of the lead's and one the film asks for: the film's is kept through every later normalisation
write(hand, dict(plain_contract, settings={'own%d' % i: i for i in range(12)}))
cc3, note3 = dict(plain_contract), {}
variant.settings_contract(hand, cc3, note3, dict(asked_for=True))
again, said = S.norm(cc3['settings'])
assert list(again)[0] == 'asked_for' and len(again) == 12 and said == [] and 'own11: left out' in note3['settings'], (list(again), note3)
write(hand, cc)
use = variant.settings_note('BUILDER.md', hand, ON)
assert use.startswith('\n## This scene has settings') and '- `weather`: `rain` (the film), `dry`' in use and '<!--' not in use and '@' not in use, use
assert variant.settings_note('FIX.md', hand, ON) == use and variant.settings_note('CRITIC.md', hand, ON) == '' and variant.settings_note('BUILDER.md', hand, OFF) == ''
print('ok')
