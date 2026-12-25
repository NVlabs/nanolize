# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""lanes.py: the optional lanes of a film. Every one is off unless the film's own config turns it on.

Two things must both be there before any design work starts: the film permits it, and a scene or a shot
asks for it. Nothing is ever film-wide.

The film's config.json says what the film permits. It is the brief's word, and the brief wins:

  design    "off" (the default, also when the key is absent: the brief forbids it or does not mention it)
            "onpicture"   graphics on the picture are permitted: labels, captions and counters laid over
                          finished frames, placed from the saved shot camera; the plain frames are kept
            "full"        the above, and scenes of the kind "graphic" may be 2D design sequences drawn by a
                          page in a headless browser on CPU
  archive   false (default) | true     outside material (photographs, scans, footage, sound) may enter the film,
                                       and only through a pack whose manifest records each file's licence text
  people    false (default) | true     scenes may place distant and middle-distance figures driven by motion
                                       capture

A scene or a shot asks for it with a trigger, written by the director into the contract (default: none):

  shot row    "info": {"form": "onpicture", "says": "the one thing the viewer must learn", "from": "director"}
  scene row   "kind": "graphic", "info": {"form": "sequence", "says": "...", "from": "director"}
              (film.json; "from" is "director", "coldread" when the cold read of the animatic found that a
              viewer could not tell, or "brief" when the user's brief named it)
  scene row   "people": "who they are, where they go, what they do"   (film.json; the lead of that scene then
              writes the "people" block of its contract: roles, paths or spots, clip tags)
  scene row   "archive": ["id", ...]   (film.json: the items of the film's archive pack this scene may show)

A permitted film whose contracts carry no trigger starts no design session and no extra task. With no key set,
every function here returns its empty value, no role or card of the lanes is read, and the prompts and task
list of a film are exactly those of a tree without the lanes (tests/more/gfx_baseline.py, gfx_off.py).
The scheduler and the film driver call these functions through lanerun.py, which makes the lanes' sessions and
tasks; the lanes' tools live in kit/graphic, kit/onpicture,
kit/archive and kit/people, their role texts in roles/GRAPHIC_ONPIC.md, roles/GRAPHIC_SEQ.md and roles/ARCHIVE.md
(roles/GRAPHIC.md is the older role of a graphic scene built in Blender, unchanged).

    python lanework/lanes.py show CONFIG.json          # what a config turns on, and what the lanes then need on disk
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import figureplan
import runnames

HERE = Path(__file__).resolve().parent.parent
LEVELS = ('off', 'onpicture', 'full')
TAGS = ('ONPIC', 'SEQ2D', 'ARCHIVE', 'PEOPLE', 'CAST')
# where the lanes' outside files lie: under the asset library (ROOT/assets, shown to every session as ~/assets)
BROWSER = 'tools/chrome-headless-shell/chrome-headless-shell'
FONTS = 'fonts'
MOCAP = 'mocap'
PY = runnames.SANDBOX_PY      # the Python of the session sandbox (it has numpy)


def level(cfg):
    """The design level of a config: 'off', 'onpicture' or 'full'. A value that is none of them is an error:
    a misspelt switch must not pass for 'off'."""
    v = (cfg or {}).get('design')
    if v in (None, False, '', 'off'):
        return 'off'
    if v not in LEVELS:
        raise ValueError('config key "design" must be one of %s, not %r' % (', '.join(LEVELS), v))
    return v


def _bool(v, key):
    if v in (None, False, '', 'off', 0):
        return False
    if v is not True:
        raise ValueError('config key "%s" must be true or false, not %r' % (key, v))
    return True


def flag(cfg, key):
    """The switch `archive` or `people` of a config."""
    return state(cfg)[key]


def state(cfg):
    cfg = cfg or {}                                 # the switches are read here by their names (configref.py finds them so)
    return dict(design=level(cfg), archive=_bool(cfg.get('archive'), 'archive'), people=_bool(cfg.get('people'), 'people'))


def any_on(cfg):
    s = state(cfg)
    return s['design'] != 'off' or s['archive'] or s['people']


def _cut(text, tag, keep):
    pat = re.compile(r'<!--%s-->\n?(.*?)<!--/%s-->\n?' % (tag, tag), re.S)
    return pat.sub((lambda m: m.group(1)) if keep else '', text)


def _parts(text, cfg):
    s = state(cfg)
    keep = dict(ONPIC=s['design'] in ('onpicture', 'full'), SEQ2D=s['design'] == 'full', ARCHIVE=s['archive'],
                PEOPLE=s['people'] and not figureplan.on(cfg), CAST=s['people'] and figureplan.on(cfg))
    for tag in TAGS:
        text = _cut(text, tag, keep[tag])
    return text


def _shown(text, cfg):
    """A lane text with its line on the language of shown words (between the marks WORDS): kept, with the language
    filled in, when the config names one (`words_language`), cut with its marks otherwise. The rule is lib.words,
    one for every text of the harness."""
    import lib
    return lib.words(text, cfg)


def scene_tail(cfg, tree=HERE):
    """The text a scene's sessions get after SCENE.md: '' when the scene was passed no lane (see scene_updates),
    else the parts of kit/DESIGN_LANE.md ("## Design lane and people") for the lanes this scene uses, with what
    the director asked of this scene filled in."""
    if not any_on(cfg):
        return ''
    info = '\n'.join('  - %s%s: %s (asked by: %s)' % (t.get('form'), ', shot "%s"' % t['shot'] if t.get('shot') else '', t.get('says'), t.get('source', 'director'))
                     for t in cfg.get('design_info') or []) or (
        '  - (nothing was named for this scene. The lead answers one question for each shot it writes: is there something the '
        'audience must know that the picture cannot say by itself? The answer is no unless you can name it, and the first '
        'remedy is always the picture: another angle, a sign that belongs to the place, an action. Only where that fails does '
        'a shot get a line `"info"`, as below, with `"from": "director"`.)')
    items = ', '.join('`%s`' % i for i in cfg.get('archive_items') or []) or '(none named: use none)'
    text = _shown(_parts((Path(tree) / 'kit' / 'DESIGN_LANE.md').read_text(), cfg), cfg)
    for key, val in (('DESIGN_INFO', info), ('ARCHIVE_ITEMS', items), ('PEOPLE_BRIEF', cfg.get('people_brief') or '(see the scene text)')):
        text = text.replace('@%s@' % key, val)
    return '\n' + text.rstrip() + '\n'


def show_tail(cfg, fonts=None):
    """One paragraph for the showrunner of a film that has a lane on ('' otherwise): how to ask for it.
    fonts: the font families of the asset library, for the planner that writes the scheme of the film's words."""
    s = state(cfg)
    out = []
    if s['design'] != 'off':
        forms = '`onpicture` (text or a tracked label laid over the finished shot)'
        if s['design'] == 'full':
            forms += ' or `sequence` (an inserted designed sequence: a scene of the kind `graphic`, %s)' % seq_made(cfg)
        out.append('For every scene and every shot you write, answer one question: is there something the audience must '
                   'know that the picture cannot say by itself (where, when, how much, which of several things is meant)? '
                   'The answer is no unless you can name it. If it is yes, first try to say it with the picture. Only '
                   'where that fails, write in that scene\'s row of `film.json` `"info": [{"form": ..., "shot": "which shot", '
                   '"says": ..., "from": "director"}]`: the form is %s, and `says` is the one piece of information to carry, in the words and numbers of '
                   '`FACTS.md`. There is no number of graphics to reach: a shot without `info` gets none, and a version '
                   'with graphics is kept only if viewers who compare it blind with the plain version understand more and '
                   'do not find that it fits the film less.' % forms)
        out[-1] = _shown(out[-1] + '<!--WORDS--> What is shown is in @WORDS_LANGUAGE@: write `says` in that language.<!--/WORDS-->', cfg)
        import lib
        if lib.words_style(cfg) is None:             # a film that was given its scheme shows it in the planner's own text (the marks WORDSTYLE)
            where = 'laid on a picture or drawn in a sequence' if s['design'] == 'full' else 'laid on a picture'
            out.append('If this film shows any words (%s), write the one scheme they are all set by into `film.json` as '
                       '`"words_style"`: one paragraph of plain text of at most %d characters, which every team that sets words is given as you wrote it. It '
                       'names the typeface and its weights (a family of `~/assets/fonts/`%s), the sizes as shares of the frame '
                       'height (capitals at least 1.7 %% of it: smaller type is not read on the screen and the layout tool refuses it), where each kind of words stands (a caption, a label at a thing, a line of place and date), how words '
                       'come and go (for example a fade of six frames; nothing that bounces), how long they stay (long enough to be '
                       'read while the picture is looked at too: a longer line stays longer, never every text the same time), and '
                       'that they come and go on a beat of the music wherever a team is given the beats. Without it each team chooses alone, and the words of the film '
                       'do not look like one film\'s. A film that shows no words needs none.'
                       % (where, lib.WORDS_STYLE_MAX, (': ' + ', '.join(str(x) for x in fonts)) if fonts else ''))
    if s['archive']:
        out.append('This film has an archive pack (`~/work/ref/archive/MANIFEST.json`): real photographs, scans or '
                   'recordings whose licence text is recorded. Only files of that pack may appear, and only in a scene '
                   'whose row of `film.json` lists them: `"archive": ["id", ...]`. A scene without that key uses none. A '
                   'designed document is a reconstruction and is recorded as one.')
    if s['people'] and figureplan.on(cfg.get('scene_cfg')):
        out.append('For recorded people, write "people" in the scene row of `film.json` with who, where, action, '
                   'largest standing height in pixels at 2160 lines and visible detail. Silhouettes take 40 to 250 px. '
                   'With assets on, a dressed adult can take up to 600 px, with static hands. Read `~/kit/cards/figure.md`. '
                   'Keep readable faces, finger work and moving cloth outside the action you promise.')
    elif s['people']:
        out.append('A scene may have distant and middle-distance people who walk, stand and work (motion capture). Where a '
                   'scene needs them, write in its row of `film.json` `"people": "who they are, where they go, what they '
                   'do"`; a scene without that key gets none. They are for the distance and the middle distance only: a '
                   'figure may stand up to an eighth of the frame height (250 pixels of 2160). Close hands, faces and bodies '
                   'are outside what this tool makes: frame such shots without people, or from behind and far.')
    return ('\n\n' + '\n\n'.join(out) + '\n') if out else ''


PARTS = dict(onpicture='GRAPHIC_ONPIC.md', sequence='GRAPHIC_SEQ.md', built='GRAPHIC.md')      # the role file of each kind of design work


def role(name, cfg, part=None, tree=HERE):
    """The text of a lane role for this film. Refuses when the film has not turned the lane on, so that no
    caller can read it by accident.
    name "GRAPHIC.md" with a part: "onpicture" (graphics on one finished shot: roles/GRAPHIC_ONPIC.md), "sequence"
    (a 2D design sequence drawn by a page, design "full": roles/GRAPHIC_SEQ.md) or "built" (the same sequence
    built in Blender: roles/GRAPHIC.md, the role as it was before the lanes; the route for a machine without
    the browser, design_route "blender", and what a film with the older key `graphic: true` gets, unchanged).
    ARCHIVE.md is one role."""
    s = state(cfg)
    if name == 'ARCHIVE.md':
        if not s['archive']:
            raise ValueError('ARCHIVE.md is read only when the film turns the archive lane on')
        return (Path(tree) / 'roles' / name).read_text()
    if name != 'GRAPHIC.md' or part not in PARTS:
        raise ValueError('not a lane role: %s %s' % (name, part))
    old = part == 'built' and (cfg or {}).get('solo_role') == 'GRAPHIC.md'      # a scene the film driver itself made a graphic scene
    if not old and (s['design'] == 'off' or (part != 'onpicture' and s['design'] != 'full')):
        raise ValueError('GRAPHIC.md (%s) is read only when the film permits it (design: %s)' % (part, s['design']))
    return _shown((Path(tree) / 'roles' / PARTS[part]).read_text(), cfg)


def seq_made(cfg):
    """How an inserted sequence of this film is made, in the words the planner of a film or of a revision reads
    (by `design_route`): a flat page, or a real object in front of the film's camera."""
    if route(cfg) == 'blender':
        return ('built as a real object in front of the film\'s camera (a sheet on a table under a lamp, a model in section) and '
                'rendered like every other shot, with the film\'s lens, light and grain')
    return 'drawn by a page, not built in 3D'


def route(cfg):
    """How a 2D design sequence is made: "web" (a page painted by the headless browser, the default) or
    "blender" (built and rendered like a scene; needs no browser)."""
    r = (cfg or {}).get('design_route') or 'web'
    if r not in ('web', 'blender'):
        raise ValueError('config key "design_route" must be web or blender, not %r' % r)
    return r


def film_updates(cfg):
    """Changes to a film's own config that follow from the switches: {} with no lane on. design "full" allows
    scenes of the kind graphic (the driver's existing key)."""
    return dict(graphic=True) if level(cfg) == 'full' else {}


def scene_updates(cfg, entry=None):
    """Config keys a film passes to ONE scene run, from that scene's row of film.json: {} with no lane permitted,
    and {} for a scene whose row asks for nothing, so that such a scene runs exactly as it does today."""
    s = state(cfg)
    entry = entry or {}
    out = {}
    asked = triggers(cfg, entry)
    if asked:
        out.update(design=s['design'], design_info=asked)
        if entry.get('kind') == 'graphic' and any(t['form'] == 'sequence' for t in asked):
            web = route(cfg) == 'web'
            out.update(mode='solo', solo_role=PARTS['sequence' if web else 'built'], design_seq=web, design_route=route(cfg))
    if s['archive'] and entry.get('archive'):
        out.update(archive=True, archive_items=list(entry['archive']) if isinstance(entry['archive'], (list, tuple)) else [])
    if s['people'] and entry.get('people'):
        out.update(people=True, people_brief=str(entry['people']) if isinstance(entry['people'], str) else '')
    return out


FORMS = dict(onpicture=('onpicture', 'full'), sequence=('full',))
SOURCES = ('director', 'coldread', 'brief')


def _one(cfg, info):
    if not isinstance(info, dict):
        return None
    form, says = info.get('form'), str(info.get('says') or '').strip()
    if form not in FORMS or level(cfg) not in FORMS[form] or len(says) < 8:
        return None
    who = info.get('from') or info.get('source')
    out = dict(form=form, says=says, source=who if who in SOURCES else 'director')
    if info.get('shot'):
        out['shot'] = str(info['shot'])
    return out


def triggers(cfg, row):
    """The valid triggers of a contract row (a shot, or a scene of film.json): a list, empty when the row asks
    for nothing. A trigger needs a form the film permits and the one piece of information it is to carry.
    "info" is one {"form", "says", "from"} or a list of them (a scene row may name several shots)."""
    info = (row or {}).get('info')
    rows = info if isinstance(info, list) else [info]
    return [t for t in (_one(cfg, i) for i in rows) if t]


def trigger(cfg, row):
    """The first valid trigger of a row, or None."""
    got = triggers(cfg, row)
    return got[0] if got else None


def refused(cfg, rows):
    """Rows that ask for something the film does not permit, or ask without saying what: [(id, reason)], for the log."""
    out = []
    for r in rows or []:
        info = r.get('info')
        for i in (info if isinstance(info, list) else [info]):
            if i in (None, '', {}) or _one(cfg, i):
                continue
            if not isinstance(i, dict) or i.get('form') not in FORMS:
                why = '"info" must be {"form": onpicture | sequence, "says": ...}'
            elif level(cfg) not in FORMS[i['form']]:
                why = 'the film does not permit the form %s (design: %s)' % (i['form'], level(cfg))
            else:
                why = '"says" must name the one piece of information'
            out.append((r.get('id'), why))
    return out


def keep(understands, fits):
    """The keep rule of a version with graphics against the plain version, from a blind comparison.
    understands, fits: (votes for the version with graphics, votes for the plain one) on "the viewer understands
    more" and on "fits the film". It stays only if it wins the first and does not lose the second."""
    return understands[0] > understands[1] and fits[0] >= fits[1]


def needs(cfg, assets):
    """Files of the asset library that the switched-on lanes cannot work without: [(path, why)] of the missing."""
    s = state(cfg)
    assets = Path(assets)
    want = []
    if s['design'] != 'off':
        want.append((assets / BROWSER, 'the headless browser that paints graphics (design: %s)' % s['design']))
        want.append((assets / FONTS, 'font files with their licence texts (design: %s)' % s['design']))
    if s['people']:
        want.append((assets / MOCAP / 'MANIFEST.json', 'the motion-capture library and its licence manifest (people: true)'))
        want.append((assets / MOCAP / 'actions.json', 'the baked actions of the motion-capture library: kit/people/library.py bake (people: true)'))
    return [(str(p), why) for p, why in want if not p.exists()]


def require(cfg, assets):
    """Stop a film before its first session when a lane is on and its files are not there."""
    missing = needs(cfg, assets)
    if missing:
        raise RuntimeError('lanes: ' + '; '.join('%s is missing: %s' % m for m in missing))


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == 'show':
        c = json.loads(Path(sys.argv[2]).read_text())
        print(json.dumps(dict(state=state(c), film=film_updates(c), scene=scene_updates(c),
                              missing=needs(c, HERE.parent.parent / 'assets')), indent=1))
    else:
        print(__doc__)
