# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Who works in a scene that a revision continues is said by the present order, not by the run the scene came from.

A delivered scene brings its settings along (its render budget, its clocks, its cards), and with them came the crew of
the old run: a scene that was made in a week without Codex sessions was revised without them too, although the film that
ordered the revision said `no_codex` false. Checked here for every pairing of true, false and nothing said, in the old
run and in the present film: a continued scene, a scene that is used as delivered and a new sequence have the crew a new
film with the same config would give them; the same for the authors alone, the second family and the places where a run
stops; what the scene was made and judged under is still taken over; and `adopt.py --config` does the same for one scene."""
from _revfilm import *
import c2vtree  # noqa: E402,F401
import itertools
import adopt

cut = delivered_film(((48,), (48,), (48,)))
plan = dict(scenes=[dict(scene='A', notes={'S1': dict(note='The baker puts the loaf down too fast: let the hands follow it to the board.', kind='motion', stage='motion')})],
            inserts=[dict(file='insert_1.md', title='The recipe', after=1, bars=1, says='the four steps of the recipe')], keep='The framing.')
f, asked = revision(cfg=dict(graphic=True, revise_grow=1), plan=plan, inserts={'insert_1.md': SEQ_TEXT})
f.KIT = root / 'no_kit'
f.REV.adopt()
write(run / 'stage/0-music.json', f.REV.music())
show = f.REV.show()
base = {n: lib.read_json(OLD / n / 'config.json') for n in ('dA', 'dB', 'dC')}


class Written(Exception):
    """The configs of the scenes are on the disk: the driver would now wait for the scenes."""


def configs(old, film, scene_cfg=None):
    """{run name: the config the driver writes for it}: the delivered scenes made under `old`, the present film `film`."""
    for n, c in base.items():
        write(OLD / n / 'config.json', dict(c, **old))
    for n in ('rA', 'rB', 'rC', 'rX'):
        write(root / n / 'config.json', {})
    for k in ('no_codex', 'authors'):
        f.CFG.pop(k, None)
    f.CFG.update(film, scene_cfg=dict(scene_cfg or {}))

    def stop(_):
        raise Written
    real, f.time.sleep = f.time.sleep, stop
    try:
        f.stage_scenes(show)
    except Written:
        pass
    finally:
        f.time.sleep = real
    return {n: lib.read_json(root / n / 'config.json') for n in ('rA', 'rB', 'rC', 'rX')}


def seats(cfg):
    """The kind of session that sits on a judge's seat and on an author's seat of a scene with this config."""
    real, lib.cfg = lib.cfg, lambda key, default=None: cfg.get(key, default)
    try:
        return lib.seat('codex'), lib.seat('codex', author=True)
    finally:
        lib.cfg = real


SAY = ({}, dict(no_codex=True), dict(no_codex=False))
for old, film in itertools.product(SAY, SAY):
    got = configs(old, film)
    want = ('claude', 'claude') if film.get('no_codex') else ('codex', 'codex')
    assert {n: seats(c) for n, c in got.items()} == dict.fromkeys(got, want), 'the old run said %s, the film says %s, and the seats are %s' % (old, film, {n: seats(c) for n, c in got.items()})
    a = got['rA']
    assert a['adopt'] == str(OLD / 'dA') and a['budget'] == dict(wide=80, medium=90) and a['shot_min'] == 24 and a['fix_min'] == 11, a      # what the scene was made under
for old, now in itertools.product((None, 'claude'), (None, 'claude')):
    got = configs(dict(authors=old) if old else {}, {}, dict(authors=now) if now else {})
    assert {n: seats(c) for n, c in got.items()} == dict.fromkeys(got, ('codex', now or 'codex')), (old, now, got)
stops = dict(fable=False, gfx_model='opus', farm_hold=True, min_shot_authors=1, claude_effort='low', pool='ult', inject='die_once')
got = configs(stops, {}, dict(claude_effort='high'))['rA']
assert got['claude_effort'] == 'high' and not set(got) & (set(stops) - {'claude_effort'}), got

# one scene continued by hand
rc = subprocess.run([sys.executable, '-B', str(c2vtree.find('adopt.py', tree)), '--config', str(OLD / 'dA'), json.dumps(dict(fix_cands=2, pool='hi'))], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)
assert rc.returncode == 0, rc.stderr
cfg = json.loads(rc.stdout.strip().splitlines()[-1])
assert cfg['budget'] == dict(wide=80, medium=90) and cfg['fix_cands'] == 2 and cfg['pool'] == 'hi' and not set(cfg) & (set(stops) - {'pool'}), cfg
assert all(k in rc.stderr for k in stops if k != 'pool'), rc.stderr      # and what stayed behind is named
import configref  # noqa: E402
assert set(adopt.CREW) <= set(configref.known()), sorted(set(adopt.CREW) - set(configref.known()))
print('the crew of a revision: OK')
