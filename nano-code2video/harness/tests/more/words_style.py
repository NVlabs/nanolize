# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A film may have one scheme for the words it lays on its pictures and draws in its sequences (`words_style`):
which typeface, how large, where, how words come and go. It is given in the film's config, or written once by
whoever plans the film's words (the showrunner of a film with the design lane on; the director of a revision),
and the film driver passes it to every scene. Then one line shows it in every text whose session sets such
words; without it that line is cut with its marks, and every text is byte for byte what it is without the line.

1. The texts: each has one marked block of whole lines. Cut, it leaves the file without those lines; kept, it
   carries the scheme and leaves no mark and no placeholder. The texts that decide what is said, not how it is
   set (the lead, the solo author of a built scene, the question whether a shot needs a label), have no such line.
2. The rule (lib.words_style): one paragraph of plain text is used; anything else is not. With the scheme, a
   scene that was told where the beats fall in its shots (`words_beats`) shows that in the same line.
3. The lanes' own texts (lanes.py, lanerun.py): the lane text of a scene and the roles carry the line; the
   planner of a film with the design lane on is asked to write the scheme, with the font families of the asset
   library named, unless the film was given one.
4. A scene (sched.role, sched.jprompt): graphics on the picture, a sequence drawn or built; each prompt with the
   key is the prompt without it plus the one line, and the other prompts are the same.
5. A film (fresh interpreters, stand-in sessions, the probe of revfilm_off): a scheme given in the config is
   shown to the showrunner and written into every scene's config; one the showrunner wrote is written into
   every scene's config and into the record of the plan; the config's wins; everything else is the same."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'core'))
from fixture import *  # noqa: E402,F401,F403
import lanes  # noqa: E402
import lanerun  # noqa: E402

here = Path(__file__).resolve().parent
TEXTS = ('roles/SHOWRUNNER.md', 'roles/GRAPHIC_ONPIC.md', 'roles/GRAPHIC_SEQ.md', 'roles/GRAPHIC.md', 'kit/DESIGN_LANE.md')
WHAT = ('roles/LEAD.md', 'roles/SOLO.md', 'judge/INFONEED.md')        # they decide what is said
STYLE = ('Inter Medium, white with a soft dark edge. Captions 3.2 % of the frame height, lower left, inside the inner 90 %. '
         'Labels 2.4 %, beside the thing they name. Words fade in over 6 frames and out over 6, on a beat where the beats are known.')
ON, OFF = dict(words_style=STYLE), {}
A, Z = '<!--WORDSTYLE-->\n', '<!--/WORDSTYLE-->\n'

# ---- 1. the texts
line = {}
for rel in TEXTS:
    raw = (tree / rel).read_text()
    assert raw.count(A) == 1 and raw.count(Z) == 1 and raw.count('WORDSTYLE-->') == 2 and raw.count('@WORDS_STYLE@') == 1, rel
    head, rest = raw.split(A)
    block, tail = rest.split(Z)
    assert head.endswith('\n') and block.endswith('\n') and '@WORDS_STYLE@' in block and '<!--' not in block, rel
    assert lib.words(raw, OFF) == lib.cut(head + tail, 'WORDS', keep=False) and lib.words(raw, None) == lib.words(raw, OFF), rel
    line[rel] = block.replace('@WORDS_STYLE@', STYLE)
    assert lib.words(raw, ON) == lib.cut(head, 'WORDS', keep=False) + line[rel] + lib.cut(tail, 'WORDS', keep=False) and 'WORDS' not in lib.words(raw, ON), rel
    both = lib.words(raw, dict(ON, words_language='English'))           # beside the line on the language, each kept by its own key
    assert line[rel] in both and 'English' in both and 'WORDS' not in both and both.replace(line[rel], '', 1) == lib.words(raw, dict(words_language='English')), rel
others = [p for d in ('roles', 'judge', 'kit') for p in sorted((tree / d).glob('*.md')) if str(p.relative_to(tree)) not in TEXTS + ('roles/REVDIRECTOR.md',)]
assert len(others) > 20 and not [p.name for p in others if 'WORDSTYLE' in p.read_text() or 'WORDS_STYLE' in p.read_text()]
for rel in WHAT:
    assert lib.words((tree / rel).read_text(), ON) == lib.words((tree / rel).read_text(), OFF), rel
rev = (tree / 'roles' / 'REVDIRECTOR.md').read_text()
assert rev.count(A) == 1 and rev.count('<!--WORDSTYLEASK-->') == 1 and rev.count('@WORDS_STYLE@') == 1

# ---- 2. the rule
for good in (STYLE, '  Inter   Medium,\n captions lower left;\tfades of six frames. ', 'x' * 20, 'y' * 2500):
    assert lib.words_style(dict(words_style=good)) == ' '.join(good.split()), good
for bad in ('', None, 'too short', 'z' * 2501, 7, True, [STYLE], dict(a=STYLE), STYLE + ' <!--WORDS-->', STYLE + ' @SID@', 'a scheme with a mark --> in its words',
            'a scheme with a control \x07 character in it'):
    assert lib.words_style(dict(words_style=bad)) is None and lib.words_cfg(dict(words_style=bad)) == {}, bad
# a scheme longer than the limit is used up to its last whole sentence within it (left out, every team would choose alone)
long = ' '.join('Sentence %d of a long scheme says how one kind of words is set.' % k for k in range(60))
got = lib.words_style(dict(words_style=long))
assert len(long) > lib.WORDS_STYLE_MAX and got and long.startswith(got) and got.endswith('.') and lib.WORDS_STYLE_MAX - 80 < len(got) <= lib.WORDS_STYLE_MAX, (len(long), got and len(got))
assert lib.words_style(dict(words_style='Short. ' + 'w' * 2600)) is None
assert lib.words_cfg(dict(words_style=STYLE + '\n')) == ON and lib.words_cfg({}) == {} and lib.words_style(None) is None
assert lib.words_cfg(dict(words_language='English'), dict(words_style=STYLE, title='x')) == dict(words_language='English', words_style=STYLE)     # the planner's
assert lib.words_cfg(dict(words_style=STYLE), dict(words_style='another scheme, long enough to be one')) == ON                                   # the config's wins
assert lib.words_cfg({}, dict(words_style='short')) == {} and lib.words_cfg({}, None) == {} and lib.words_cfg({}, 'x') == {}
T = 'a\n<!--WORDSTYLE-->\nset by: @WORDS_STYLE@\n<!--/WORDSTYLE-->\nb\n'
assert lib.words(T, dict(words_style='in: `x`')) == 'a\nb\n' and lib.words(T, ON) == 'a\nset by: %s\nb\n' % STYLE
beats = dict(S10=dict(beats=[3, 17]), S2=dict(beats=[35, 7, 21], bars=[35, 90]), S3=dict(beats=[]), S4='nothing', **{'no id!': dict(beats=[1])})
told = lib.words(T, dict(ON, words_beats=beats))
assert told == 'a\nset by: %s In this scene the beats of the film\'s music fall on these frames of each shot as it plays in the film (a bar begins on ' \
               'the frames in brackets): S2: 7, 21, [35]; S10: 3, 17.\nb\n' % STYLE, told
assert lib.words(T, dict(words_beats=beats)) == 'a\nb\n' and lib.words_beats({}) == '' and lib.words_beats(dict(words_beats=[1, 2])) == ''      # the beats alone say nothing

# ---- 3. the lanes' own texts
fonts = root / 'assets' / 'fonts'
for name in ('Inter', 'JetBrainsMono', '_old'):
    (fonts / name).mkdir(parents=True)
(fonts / 'LICENCE.md').write_text('x')
lib_cfg = dict(assets_dir=str(root / 'assets'))
assert lanerun.font_families(lib_cfg) == ['Inter', 'JetBrainsMono'] and lanerun.font_families(dict(assets_dir=str(root / 'none'))) == []
for cfg in (dict(design='onpicture'), dict(design='full'), dict(archive=True), dict(people=True)):
    off, on = lanes.scene_tail(cfg), lanes.scene_tail(dict(cfg, **ON))
    assert 'WORDS' not in off + on and STYLE not in off and on.replace(line['kit/DESIGN_LANE.md'], '', 1) == off, cfg
    ask, given = lanerun.show_tail(dict(cfg, **lib_cfg)), lanerun.show_tail(dict(cfg, **lib_cfg, **ON))
    asks = 'design' in cfg                           # the planner is asked for the scheme where the film may lay words on pictures
    assert ('`"words_style"`' in ask) == asks and '"words_style"' not in given and 'WORDS' not in ask + given, cfg
    assert (': Inter, JetBrainsMono)' in ask) == asks and STYLE not in given, cfg          # a given scheme is shown in the planner's own text, not here
    assert ('drawn in a sequence' in ask) == (cfg.get('design') == 'full'), cfg
    if asks:
        para = [x for x in ask.split('\n\n') if '"words_style"' in x]
        assert len(para) == 1 and ask.replace('\n\n' + para[0].rstrip('\n'), '', 1) == given, cfg
assert 'a family of `~/assets/fonts/`)' in lanes.show_tail(dict(design='full'))       # no list of families at hand: the folder is named
for part, rel in (('onpicture', 'roles/GRAPHIC_ONPIC.md'), ('sequence', 'roles/GRAPHIC_SEQ.md')):
    off, on = lanes.role('GRAPHIC.md', dict(design='full'), part), lanes.role('GRAPHIC.md', dict(design='full', **ON), part)
    assert '<!--' not in off + on and on.replace(line[rel], '', 1) == off and STYLE not in off, part
assert lanes.scene_tail(ON) == '' and lanes.show_tail(ON) == '' and lanerun.show_tail(ON) == ''          # the key turns no lane on

# ---- 4. a scene
s = module()
write(s.HAND / 'contracts.json', dict(shots=[dict(id='S1', size='wide', frames=73, intent='a busy platform')], fps=24))
ASK = (('role', 'GRAPHIC.md', dict(SOLO_MIN=60, BUDGETS='90 s a frame', HANDLE=0), 'roles/GRAPHIC.md'),
       ('role', 'GRAPHIC_SEQ.md', dict(SOLO_MIN=60, BUDGETS='90 s a frame'), 'roles/GRAPHIC_SEQ.md'),
       ('role', 'GRAPHIC_ONPIC.md', dict(SID='S1', SAYS='the platform, 6 a.m.', ASKED='the director', GFX_MIN=20), 'roles/GRAPHIC_ONPIC.md'),
       ('role', 'LEAD.md', dict(LEAD_MIN=30), None), ('role', 'SOLO.md', dict(SOLO_MIN=60, BUDGETS='90 s a frame', HANDLE=0), None),
       ('jprompt', 'INFONEED.md', dict(SHOT='S1', INTENT='a busy platform', UNTOLD='where this is'), None),
       ('role', 'SHOT.md', dict(SID='S1'), None), ('role', 'FIX.md', dict(SID='S1'), None), ('jprompt', 'PAIR.md', {}, None))
assert 'words_style' not in s.CFG
plain = [getattr(s, how)(name, **kw) for how, name, kw, _ in ASK]
s.CFG['words_style'] = STYLE
for (how, name, kw, rel), off in zip(ASK, plain):
    on = getattr(s, how)(name, **kw)
    assert 'WORDS' not in off + on, name
    if rel:
        assert line[rel] in on and on.replace(line[rel], '', 1) == off and STYLE not in off, name
    else:
        assert on == off, name                       # a text without the line is the same with the key
s.CFG['words_beats'] = dict(S1=dict(beats=[1, 13, 25], bars=[1]))
timed = s.role('GRAPHIC_ONPIC.md', SID='S1', SAYS='the platform, 6 a.m.', ASKED='the director', GFX_MIN=20)
assert STYLE + ' In this scene the beats of the film\'s music fall on these frames of each shot' in timed and 'S1: [1], 13, 25.' in timed, timed[:1500]
del s.CFG['words_style'], s.CFG['words_beats']
assert [getattr(s, how)(name, **kw) for how, name, kw, _ in ASK] == plain

# ---- 5. a film


def probe(key, more=None):
    out = root / (key + '.json')
    cmd = [sys.executable, '-Bu', str(here / '_revfilm_probe.py'), str(tree), str(out)] + ([json.dumps(more)] if more else [])
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=800)
    assert p.returncode == 0 and out.is_file(), 'the probe %s: exit %s\n%s' % (key, p.returncode, p.stdout[-3000:])
    return json.loads(out.read_text())


OTHER = 'JetBrains Mono for every word, upper right, 2 % of the frame height; cuts in and out, no fade.'
a, w = probe('plain'), probe('given', ON)
by, both = probe('planned', dict(_showrunner=dict(words_style=OTHER))), probe('both', dict(ON, _showrunner=dict(words_style=OTHER)))
unread = probe('unread', dict(_showrunner=dict(words_style='short')))
assert 'words_style' not in a['cfg'] and w['cfg']['words_style'] == STYLE and 'words_style' not in by['cfg']
for x in (a, w, by, both, unread):
    assert [y['role'] for y in x['sessions']] == ['showrunner', 'editor']
sa, sw = a['sessions'][0], w['sessions'][0]
assert 'WORDS' not in sa['text'] + sw['text'] and STYLE not in sa['text'] and 'words_style' not in sa['text']
assert line['roles/SHOWRUNNER.md'] in sw['text'] and sw['text'].replace(line['roles/SHOWRUNNER.md'], '', 1) == sa['text']
assert {k: v for k, v in sa.items() if k != 'text'} == {k: v for k, v in sw.items() if k != 'text'} and a['sessions'][1] == w['sessions'][1]
assert by['sessions'][0]['text'] == sa['text'] and both['sessions'][0]['text'] == sw['text']
for n in ('A', 'B'):
    plain_cfg = a['scene configs'][n]
    assert 'words_style' not in plain_cfg and w['scene configs'][n] == dict(plain_cfg, **ON) == both['scene configs'][n], (n, w['scene configs'][n])
    assert by['scene configs'][n] == dict(plain_cfg, words_style=OTHER) and unread['scene configs'][n] == plain_cfg, (n, by['scene configs'][n])
assert 'words_style' not in a['show'] and 'words_style' not in w['show'] and 'words_style' not in both['show'] and 'words_style' not in unread['show']
assert by['show'] == dict(a['show'], words_style=OTHER)
SAME = ('cfg', 'sessions', 'scene configs', 'show', 'log')
for name, x in (('given', w), ('planned', by), ('both', both), ('unread', unread)):
    diff = sorted(k for k in a if k not in SAME and a[k] != x[k] and not (name == 'unread' and k == 'left behind'))
    assert sorted(a) == sorted(x) and not diff, 'a film with a scheme for its words (%s) differs in more than its words: %s' % (name, diff)
# a scheme that cannot be read is not used, and said once in the run's own log: the one file more that such a film leaves
more = sorted(set(unread['left behind']) - set(a['left behind']))
assert more == ['sched.log'] and not set(a['left behind']) - set(unread['left behind']), (more, sorted(set(a['left behind']) - set(unread['left behind'])))
assert w['log'] == a['log'] and len(by['log']) == len(a['log']) + 1 and any('the scheme of the words this film shows' in x for x in by['log'])
print('words_style ok: %d texts carry the line, %d prompts of a scene compared with and without the key, %d films (%d sessions, %d tasks, %d judges each)' % (
    len(TEXTS), len(ASK), 5, len(a['sessions']), len(a['tasks']), len(a['judges'])))
