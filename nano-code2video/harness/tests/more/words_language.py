# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A film may name the language of the words it shows (`words_language`). Then one line says so in every text
whose session decides or makes such words; without the key that line is cut with its marks, and every text is
byte for byte what it is without the line.

1. The texts: each has one marked block of whole lines. Cut, it leaves the file without those lines; kept, it
   names the language and leaves no mark and no placeholder.
2. The rule (lib.words_language): the name of a language in a few plain words is used; anything else is not.
3. The lanes' own texts (lanes.py): the lane text of a scene, what the showrunner is told about `says`, the roles.
4. A scene (sched.role, sched.jprompt): the lead, the solo author, graphics on the picture, a sequence drawn
   or built, and the question whether a shot needs a label; each prompt with the key is the prompt without it
   plus the one line.
5. A film (fresh interpreters, stand-in sessions, the probe of revfilm_off): with the key the showrunner's
   prompt is the prompt without it plus the one line and every scene's config carries the key; the editor's
   prompt, the tasks, the judges, the cut and the files left behind are the same."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'core'))
from fixture import *  # noqa: E402,F401,F403
import lanes  # noqa: E402

here = Path(__file__).resolve().parent
TEXTS = ('roles/SHOWRUNNER.md', 'roles/LEAD.md', 'roles/SOLO.md', 'roles/TAKESOLO.md', 'roles/GRAPHIC_ONPIC.md', 'roles/GRAPHIC_SEQ.md', 'roles/GRAPHIC.md',
         'kit/DESIGN_LANE.md', 'judge/INFONEED.md')
ON, OFF = dict(words_language='English'), {}
A, Z = '<!--WORDS-->\n', '<!--/WORDS-->\n'

# ---- 1. the texts
line = {}
for rel in TEXTS:
    raw = lib.cut((tree / rel).read_text(), 'WORDSTYLE', keep=False)      # without the line on the scheme of shown words, which has a test of its own (words_style)
    assert raw.count(A) == 1 and raw.count(Z) == 1 and raw.count('WORDS-->') == 2 and raw.count('@WORDS_LANGUAGE@') == 1, rel
    head, rest = raw.split(A)
    block, tail = rest.split(Z)
    assert (not head or head.endswith('\n')) and block.endswith('\n') and '@WORDS_LANGUAGE@' in block and '<!--' not in block, rel
    assert lib.words(raw, OFF) == head + tail and lib.words(raw, None) == head + tail, rel
    line[rel] = block.replace('@WORDS_LANGUAGE@', 'English')
    assert lib.words(raw, ON) == head + line[rel] + tail and 'WORDS' not in lib.words(raw, ON), rel
others = [p for d in ('roles', 'judge', 'kit') for p in sorted((tree / d).glob('*.md')) if str(p.relative_to(tree)) not in TEXTS + ('roles/REVDIRECTOR.md',)]
assert len(others) > 20 and not [p.name for p in others if 'WORDS' in p.read_text()]
assert all(lib.words((tree / rel).read_text(), OFF) == lib.words(lib.cut((tree / rel).read_text(), 'WORDSTYLE', keep=False), OFF) for rel in TEXTS)

# ---- 2. the rule
for good in ('English', ' Brazilian   Portuguese ', 'Chinese (traditional)', 'français'):
    assert lib.words_language(dict(words_language=good)) == ' '.join(good.split()), good
for bad in ('', None, 'in: `x`\n# Task', 'English!', 'E', 7, 'x' * 41, ['English']):
    assert lib.words_language(dict(words_language=bad)) is None and lib.words_cfg(dict(words_language=bad)) == {}, bad
assert lib.words_cfg(dict(words_language=' English ')) == ON and lib.words_cfg({}) == {} and lib.words_language(None) is None
assert lib.words('a<!--WORDS--> in @WORDS_LANGUAGE@<!--/WORDS-->.', dict(words_language='in: `x`')) == 'a.'

# ---- 3. the lanes' own texts
for cfg in (dict(design='onpicture'), dict(design='full'), dict(archive=True), dict(people=True)):
    off, on = lanes.scene_tail(cfg), lanes.scene_tail(dict(cfg, **ON))
    assert 'WORDS' not in off + on and 'English' not in off and on.replace(line['kit/DESIGN_LANE.md'], '', 1) == off, cfg
    assert lanes.show_tail(dict(cfg, **ON)).count('English') == (1 if 'design' in cfg else 0) and 'WORDS' not in lanes.show_tail(dict(cfg, **ON)), cfg
told = lanes.show_tail(dict(design='full', **ON))
assert told.replace(' What is shown is in English: write `says` in that language.', '', 1) == lanes.show_tail(dict(design='full'))
for part, rel in (('onpicture', 'roles/GRAPHIC_ONPIC.md'), ('sequence', 'roles/GRAPHIC_SEQ.md')):
    off, on = lanes.role('GRAPHIC.md', dict(design='full'), part), lanes.role('GRAPHIC.md', dict(design='full', **ON), part)
    assert '<!--' not in off + on and on.replace(line[rel], '', 1) == off and 'English' not in off, part
assert lanes.scene_tail(ON) == '' and lanes.show_tail(ON) == ''          # the key turns no lane on

# ---- 4. a scene
s = module()
write(s.HAND / 'contracts.json', dict(shots=[dict(id='S1', size='wide', frames=73, intent='a busy platform')], fps=24))
ASK = (('role', 'LEAD.md', dict(LEAD_MIN=30), 'roles/LEAD.md'),
       ('role', 'SOLO.md', dict(SOLO_MIN=60, BUDGETS='90 s a frame', HANDLE=0), 'roles/SOLO.md'),
       ('role', 'GRAPHIC.md', dict(SOLO_MIN=60, BUDGETS='90 s a frame', HANDLE=0), 'roles/GRAPHIC.md'),
       ('role', 'GRAPHIC_SEQ.md', dict(SOLO_MIN=60, BUDGETS='90 s a frame'), 'roles/GRAPHIC_SEQ.md'),
       ('role', 'GRAPHIC_ONPIC.md', dict(SID='S1', SAYS='the platform, 6 a.m.', ASKED='the director', GFX_MIN=20), 'roles/GRAPHIC_ONPIC.md'),
       ('jprompt', 'INFONEED.md', dict(SHOT='S1', INTENT='a busy platform', UNTOLD='where this is'), 'judge/INFONEED.md'),
       ('role', 'SHOT.md', dict(SID='S1'), None), ('role', 'FIX.md', dict(SID='S1'), None), ('jprompt', 'PAIR.md', {}, None))
assert 'words_language' not in s.CFG
plain = [getattr(s, how)(name, **kw) for how, name, kw, _ in ASK]
s.CFG['words_language'] = 'English'
for (how, name, kw, rel), off in zip(ASK, plain):
    on = getattr(s, how)(name, **kw)
    assert 'WORDS' not in off + on, name
    if rel:
        assert line[rel] in on and on.replace(line[rel], '', 1) == off and 'English' not in off, name
    else:
        assert on == off, name                       # a text without the line is the same with the key
del s.CFG['words_language']
assert [getattr(s, how)(name, **kw) for how, name, kw, _ in ASK] == plain

# ---- 5. a film


def probe(key, more=None):
    out = root / (key + '.json')
    cmd = [sys.executable, '-Bu', str(here / '_revfilm_probe.py'), str(tree), str(out)] + ([json.dumps(more)] if more else [])
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=800)
    assert p.returncode == 0 and out.is_file(), 'the probe %s: exit %s\n%s' % (key, p.returncode, p.stdout[-3000:])
    return json.loads(out.read_text())


a, w = probe('plain'), probe('named', ON)
assert 'words_language' not in a['cfg'] and w['cfg']['words_language'] == 'English'
assert [x['role'] for x in a['sessions']] == ['showrunner', 'editor'] == [x['role'] for x in w['sessions']]
sa, sw = a['sessions'][0], w['sessions'][0]
assert 'WORDS' not in sa['text'] + sw['text'] and 'English' not in sa['text']
assert line['roles/SHOWRUNNER.md'] in sw['text'] and sw['text'].replace(line['roles/SHOWRUNNER.md'], '', 1) == sa['text']
assert {k: v for k, v in sa.items() if k != 'text'} == {k: v for k, v in sw.items() if k != 'text'} and a['sessions'][1] == w['sessions'][1]
for n in ('A', 'B'):
    assert 'words_language' not in a['scene configs'][n] and w['scene configs'][n] == dict(a['scene configs'][n], **ON), (n, w['scene configs'][n])
diff = sorted(k for k in a if k not in ('cfg', 'sessions', 'scene configs') and a[k] != w[k])
assert sorted(a) == sorted(w) and not diff, 'a film that names the language of its words differs in more than its words: %s' % diff
print('words_language ok: %d texts carry the line, %d prompts of a scene and a film (%d sessions, %d tasks, %d judges) compared with and without the key' % (
    len(TEXTS), len(ASK), len(a['sessions']), len(a['tasks']), len(a['judges'])))
