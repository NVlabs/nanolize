#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Scheduler of one scene, version 2 (with the stages of round 3): from the scene text to the finished clip.

    python3 sched.py RUN [--term N]

RUN/config.json chooses the mode and the clocks (see CFG). Modes:
  team   lead -> builders, two lighting proposals, sound -> integrator -> lighting vote -> round 2 (every package
         again, through the cameras, with a reviewer's notes; two versions of the hero package and a vote) at the
         same time as the shot sessions -> lock, review, selection -> fix -> farm -> clip
  solo   one session makes everything alone in the same wall-clock time; the same lock step, farm and encoding

Round 3 adds, each switched on in the configuration (off, the run is the one of round 2):
  research     stage 0: four sessions with access to the web make a reference pack that every later session reads
  max_shots    the lead decides the shot list: how many shots (up to max_shots) and how long each is
  dp           camera sessions propose a camera for every shot while the builders work; a blind vote per shot
  shot_cands   three candidates per shot instead of two, compared pair by pair
  frame_first  the better frame decides between versions; the density gate is off
  look_pass    the chosen shots are finished in a few ways (sky against lamps, exposure, depth of field, lens
               layer) and a blind vote picks the finish that the farm renders
  assets       the library of external CC0 material (~/assets) may be used

The program can be killed and started again at any point (see lib.py). Sessions and code tasks go to RUN/q and
are pulled by node agents (agent.py); frames are pulled by farm workers (pworker.py)."""
import contextlib
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path
from types import MappingProxyType as _Context

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import animatic  # noqa: E402
import carry  # noqa: E402    the folders a solo author's modules read: they go into the set with the modules
import cuts
import evidence
import gate
import flow
import ahead
import lookfarm
import proofrun
import qcheck
import qcact
import qcsort
import runnames
import timejudge
import lib  # noqa: E402
import owner
import pilots  # noqa: E402
import frametiles  # noqa: E402
import photofloor  # noqa: E402
import spare  # noqa: E402
import take  # noqa: E402  (one long unbroken shot: its lock and reel, what its judges see, the go-ahead before the farm)
from lib import (C, KIT, ROLES, JUDGE, FF, log, write_json, read_json, compiles, fill, cut, files_of, copy_into,  # noqa: E402
                 new_session, submit, wait, code_task, judge, answer, judged, stage, daily, votes_for)
import kits  # noqa: E402
import versions as hard  # noqa: E402  (independent versions of a hard package, hard_versions)
import figureplan
import variant  # noqa: E402  (the scene's settings, and other views of the finished film: both off unless asked for)
import deliver  # noqa: E402    the last steps: a second try, why a step failed, what the scene goes without, the masters' true peak
import failure  # noqa: E402    what the record of a failed task says of its end: a lock that failed is not a missing author
import editsafe  # noqa: E402    readings that run (`shot_readings`): every call below is empty without that key
import camkind  # noqa: E402  (a shot filmed by a small camera: config `camera_kind`; nothing without the key)
import second  # noqa: E402    (one locked version chosen for a separate farm)
import lessnote  # noqa: E402    (a note's line `less: ID`: a loss that was asked for; nothing without the line)
import horizon  # noqa: E402  (a login that ends before a session of a stage to come could: said when a stage starts)

RUN = Path(sys.argv[1]).resolve()
SECOND = (read_json(RUN / 'sched.json') or {}).get('second')
TERM = int(sys.argv[sys.argv.index('--term') + 1]) if '--term' in sys.argv else None
NOW = dict(stage=None)                              # the stage that is running: named in the marker of a scene that waits
_stage = stage


def stage(name, fn):
    NOW['stage'] = name
    horizon.stage_starts(RUN, name, CFG, lib.seat('codex', author=True), log)     # nothing is held here: the hold stays at the session's start
    if name == '7-film':
        return deliver.scene_stage(_stage, fn, CFG, RUN)
    return _stage(name, fn)


class Refused(RuntimeError):
    """A gate said no: the scene stops and waits (RUN/blocked.json, see gate.py). It has not failed. `resume` may
    carry ways to go on that belong to this refusal; main() adds the general ones."""

    def __init__(self, reason, resume=()):
        super().__init__(reason)
        self.resume = list(resume)


Q, S, FARM = RUN / 'q', RUN / 's', RUN / 'farm'
HAND, LIVE, LIVE2, SET, NOTES = RUN / 'hand', RUN / 'live', RUN / 'live2', RUN / 'set', RUN / 'notes'
CFG = dict(mode='team', scene=str(HERE / 'scenes' / 'corner.md'), scene_line=None, cards=True, fable=True, pool='hi', kit=None,
           lead_min=17, build_min=28, light_min=34, sound_min=20, integ_min=8, r2_min=16, shot_min=22, fix_min=10,
           solo_min=110, set_min=12, lock_min=16, judge_min=6, critic_min=6, view_s=40,
           frames=120, res=[3840, 2160], budget=dict(wide=80, medium=90, close=150), fstop=dict(wide=2.8, medium=2.0, close=1.8),
           max_packages=14, look_judges=2, pair_judges=2, gate=0.7, r2_keep=0.8, r2_guard='both', fix_keep=0.9, hero_second='claude',
           claude_effort=None, seed=11,
           # round 3
           research=False, ref=None, ref_min=12, max_shots=3, min_shots=3, frames_min=48, frames_max=192, frames_total=None,
           dp=0, dp_min=None, cam_judges=2, shot_cands=2, min_shot_authors=None, motion_judges=2, look_pass=False, look_variants=None,
           frame_first=False, assets=False, topup=0, selfcheck=False,
           surface=0, motion=0, layer_min=None, layer_judges=1, test_cam=None, protect=None, reuse_set=False,
           nolimit=False, time_scale=1.0, review_passes=2,
           # one long unbroken shot (take.py): from how many frames a shot is one, the minutes its reel may take, a go-ahead before the farm
           take_from=240, reel_min=12, reel_every=0, farm_hold=False,
           # questions that cannot change anything are not asked (spare.py)
           checks_for='winner', election_short=True, judge_waves=False,
           # a run that continues a delivered scene and revises it from notes (adopt.py, revise.py)
           adopt=None, fix_cands=1, fix_cands_max=3, revise_min=None, revise_close='report', revise_rounds=1,
           # motion that comes from a simulation the team writes (simlane.py, kit/channels.py)
           data=False, sim_min=40, sim_cands=1, sim_run_min=6, sim_data_mb=512, sim_fallback=False)
if (RUN / 'config.json').exists():
    CFG.update(json.loads((RUN / 'config.json').read_text()))
if float(CFG['time_scale']) != 1.0:                 # a film without a production deadline: every session clock is stretched
    for _k in ('lead_min', 'build_min', 'light_min', 'sound_min', 'integ_min', 'r2_min', 'shot_min', 'fix_min', 'solo_min', 'dp_min',
               'layer_min', 'ref_min', 'revise_min', 'sim_min', 'sim_run_min'):
        if CFG.get(_k):
            CFG[_k] = int(round(CFG[_k] * float(CFG['time_scale'])))
    if type(CFG.get('sound_wait_min')) in (int, float):      # the wait for the late sound bounds its sessions: stretched with them, or the film is cut before they end
        CFG['sound_wait_min'] = CFG['sound_wait_min'] * float(CFG['time_scale'])
if type(CFG.get('lock_queue', False)) is not bool:
    raise ValueError('config: "lock_queue" is true or false')
RX, RY = CFG['res']
KITX = Path(CFG['kit']) if CFG.get('kit') else KIT            # the kit the production sessions see
SCENE_TEXT = Path(CFG['scene']).read_text().strip()
SCENE_LINE = CFG['scene_line'] or re.sub(r'\s+', ' ', re.split(r'(?<=[.!?])\s', SCENE_TEXT.split('\n\n')[0].strip('# \n'))[0])[:240]
SIZES = ('wide', 'medium', 'close')
FREE = bool(CFG.get('free_shots')) or int(CFG['max_shots']) != 3      # the lead decides the shot list
FMAX = int(CFG['frames_max']) if FREE else int(CFG['frames'])
FTOTAL = int(CFG['frames_total'] or int(CFG['max_shots']) * int(CFG['frames']))
# the packages a lead is asked for: "10 to 14" at the default limit of 14, the same share of any other limit
NPACK = '%d to %d' % (max(1, CFG['max_packages'] * 10 // 14), CFG['max_packages']) if CFG['max_packages'] else '10 to 14'
take.check_cfg(CFG, FREE)                           # a wrong long-take key, or a length over 999 frames, stops the scene at its start
LONG = take.long_run(CFG, FREE, FMAX, FTOTAL)       # can a shot of this run be a long take (take_from frames or more)?
take.session_clocks(CFG, LONG)                      # ... then no session clock may be longer than the longest node lasts
REF = Path(CFG['ref']) if CFG.get('ref') else RUN / 'ref'
DPS = ['c%d' % (i + 1) for i in range(int(CFG['dp']))]
SURFS = ['sf%d' % (i + 1) for i in range(int(CFG['surface']))]      # material passes over the whole set
MOTS = ['mo%d' % (i + 1) for i in range(int(CFG['motion']))]        # motion passes over the whole set
LOOKS = [('L1', 'naturalistic. The light is motivated by what is there in the scene: the sky or the windows at that '
                'hour, the practical lamps, their reflections. Lamps differ in colour and age. Nothing looks lit by '
                'a film crew.'),
         ('L2', 'heightened. A film look with a stronger idea: deeper contrast, clear separation between the warm '
                'and the cool sources, a bolder use of reflections and of darkness, a little atmosphere. It must '
                'still read as a real place photographed, not as a stylised render.')]
CANDS = [('a', 'classical. Follow the contract\'s composition and timing closely and perfect them: a steady, '
               'motivated move, a clean reading of the subject, restrained light changes.'),
         ('b', 'interpretive. Within the contract\'s limits, look for the stronger frame: a different height or '
               'angle inside the camera zone, a longer or wider lens within the allowed range, a bolder balance of '
               'light and dark, more of the set in the frame.'),
         ('c', 'reductive. One subject and nothing that competes with it. Decide what the frame is about, then put '
               'everything else below it: lower or switch off the lamps that pull the eye away, let the background '
               'fall a stop or two darker or softer, choose the angle that leaves the fewest unrelated things behind '
               'the subject, and hide small set pieces that clutter this frame (small things only: nothing large, '
               'nothing a neighbouring shot shows). The frame must still read as the same used place.')][:max(1, int(CFG['shot_cands']))]
DP_DIRS = ['classical. Clean geography and a clear subject: establish, then move in. Eye level or a little below, '
           'the subject on a third, lines that lead to it, a slow motivated move or none.',
           'layered. Depth before everything: a strong foreground element at one edge, the subject in the middle '
           'distance, a background that explains the place. Lower or higher than eye level, longer lenses that press '
           'the layers together in the nearer shots, the move along the depth axis.',
           'bold. The unexpected angle that still reads at once: from above, from the floor, through a gap or a '
           'window, a silhouette against the light, a lot of quiet space around a small subject, one move with a '
           'reveal. Not strange for its own sake: the shot must do its job better than the obvious frame.']
LOOKV = dict(dim=dict(ambient=.35, exposure=.5, lens=True), dimmer=dict(ambient=.18, exposure=.9, lens=True),
             shallow=dict(ambient=.35, exposure=.5, lens=True, dof_stops=1.0))
# What an earlier stage decided and a later stage may not change, by name: groups of camera and render controls, or
# data paths (see kit/lookpass.py). Position, lens, shutter and focus are always kept; the aperture is kept where the
# contract or the fix session set it. `protect` in the config replaces the first list for a whole scene.
PROTECT_GROUPS = ('camera', 'shutter', 'aperture', 'focus')
PROTECT_ALWAYS = ('camera', 'shutter', 'focus')
random.seed(CFG['seed'])


def protectable(e):
    return isinstance(e, str) and (e in PROTECT_GROUPS or re.fullmatch(r'(scene|camera|world)\.[\w.\[\]"\']+', e) is not None)


def protect_of(shot, final=None):
    """The protected values of one shot: the scene's list, then what the shot's contract names (`protect`), then what
    the fix stage recorded for its accepted fix."""
    base = CFG.get('protect')
    out = [e for e in (PROTECT_ALWAYS if base is None else base) if protectable(e)]
    for e in list(shot.get('protect') or []) + list((final or {}).get('protect') or []):
        if protectable(e) and e not in out:
            out.append(e)
    return out


def finish_plan(shot, final=None):
    """The finishes worth trying on one shot, {tag: spec as the look pass gets it}. A finish whose only difference
    from an earlier one is a change that the shot's protection forbids is not tried: it would be the same picture."""
    prot = protect_of(shot, final)
    plan, seen = {}, []
    for tag, spec in (CFG.get('look_variants') or LOOKV).items():
        left = {k: v for k, v in spec.items() if v and not (k == 'dof_stops' and 'aperture' in prot)}
        if left != {k: v for k, v in spec.items() if v} and (not left or left in seen):
            continue
        seen.append(left)
        plan[tag] = dict(spec, size=shot['size'], protect=prot)
    return plan


import surfaceview  # noqa: E402  (measurements of a set view for round two)
import assetledger  # noqa: E402  (library receipts of the elected shots)
import materialbank  # noqa: E402  (the builders’ library requests)
import scout  # noqa: E402  (optional library shortlist for each builder)
import courseuse  # noqa: E402  (a route through a ground, kit/course.py: only in a scene whose must_cards names course.md)

# A single live view for the hooks. Several functions, including code_task, are still to be defined.
_context = _Context(globals())

# ---------------------------------------------------------------- the optional lanes: design, archive, people (lanes.py)
import lanerun  # noqa: E402
LANES = lanerun.Lanes(_context)                    # off unless the config turns one on; no call of it below raises or stops a scene


# ---------------------------------------------------------------- a run that continues a delivered scene (adopt.py, revise.py)
import revise  # noqa: E402
REVISE = revise.Revise(_context)                   # off unless the config names a delivered scene (`adopt`)
import soundlane  # noqa: E402
SOUND = soundlane.Sound(_context)                  # off unless the config says sound "follow": the sound made after the picture, beside the farm


# ---------------------------------------------------------------- motion that comes from data (simlane.py)
import simlane  # noqa: E402
SIM = simlane.Sim(_context)                        # off unless the config says `data`: no call of it below changes a scene without
import mediumlane  # noqa: E402
MEDIUM = mediumlane.Medium(globals())


# ---------------------------------------------------------------- what the report-only checks find is acted on or closed (closure.py)
import compose  # noqa: E402
COMPOSE = compose.Scene(globals())
import closure  # noqa: E402
import owner_stage  # noqa: E402
OWNER = owner_stage.Owner(globals())
CLOSURE = closure.Closure(_context)                # off unless the config says `closure`: "report" or "act"; a changed question stops the scene, any other failure is logged
FLOOR = photofloor.Floor(RUN, CFG)


# ---------------------------------------------------------------- what the quality check finds is read and acted on (qcact.py, qcsort.py)
TIME = timejudge.Scene(globals())                   # time_preview_min: every version in motion, and the same check after the farm
QCACT = qcact.Scene(_context)                      # off unless the config says `qc_act`: what the quality check finds is read and acted on


# ---------------------------------------------------------------- the frames against the pack's real photographs (realcheck.py)
import realcheck  # noqa: E402
REAL = realcheck.Real(globals())                    # off unless the config says `real_check`; it never votes, blocks or raises


# ---------------------------------------------------------------- texts
def budgets_text():
    b = CFG['budget']
    return '%d s for the wide shot, %d s for the medium shot, %d s for the close shot' % (b['wide'], b['medium'], b['close'])


def has_ref():
    return ref_first() or (REF.is_dir() and any((REF / f).exists() for f in ('FACTS.md', 'LOOK.md', 'CINEMA.md', 'MEANING.md')))


def ref_first():
    """A pack the run was given (`ref`) that has a README.md: every session that writes is told to open that first
    and to read what it names for its part before the cards (SCENE.md, LEAD.md). No other run's text changes."""
    return bool(CFG.get('ref')) and (REF / 'README.md').is_file()


# ---------------------------------------------------------------- advisory work: the plan review and the pilots
# animatic.py and pilots.py report and decide nothing. Each call into them goes through aside(): whatever goes wrong
# inside is written to the log and the scene goes on as if that step were switched off. Nothing of theirs is waited
# for beyond a stated bound. Their judges are advisory seats of lib.judge: they leave the last prepared Codex homes
# (`home_reserve`) to the judges who decide and get no control twin; one that finds no home is not asked.
PILOTS = ('card', 'motion', 'targets', 'close')


def piloted(*names):
    """Is one of these pilots switched on (without names: any of them)?"""
    return any(pilots.on(CFG, k) for k in names or PILOTS)


def aside(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except Exception as e:
        log('advisory step', getattr(fn, '__name__', '?'), 'left out:', repr(e)[:300])
        return None


def variants(t, team=True, sound_tags=True, long=False):
    """Keep the parts of a text that belong to this run's configuration."""
    ff = bool(CFG['frame_first'])
    film, plan, pil = bool(CFG.get('shared')), team and animatic.mode(CFG) != 'off', piloted()   # `shared`: the files of a film (film.py)
    for tag, keep in (('FILM', film), ('NOFILM', not film), ('ADVISORY', plan or pil), ('PLANREVIEW', plan), ('PILOTS', pil),
                      ('CARDS', bool(CFG['cards'])), ('TEAM', team), ('OWN', not CFG['assets']), ('ASSETS', bool(CFG['assets'])),
                      ('DENSITY', not ff), ('FRAMEFIRST', ff), ('GATE', not ff), ('NOGATE', ff), ('REF', has_ref()),
                      ('FIGPLAN', figureplan.on(CFG)), ('FIGPLAIN', not figureplan.on(CFG)),
                      ('REFFIRST', ref_first()), ('REFALL', not ref_first()),
                      ('RESEARCH', has_ref()), ('OPERATOR', False), ('DP', bool(DPS)), ('LAYERS', bool(SURFS or MOTS)), ('LOOKPASS', bool(CFG['look_pass'])), ('FIXED', not FREE), ('FREE', FREE), ('DATA', SIM.on()),
                      ('OUTCOME', CFG.get('outcome_notes')), ('RECIPE', not CFG.get('outcome_notes')),
                      ('RANK', CFG.get('motion_review', False)), ('NORANK', not CFG.get('motion_review', False)),
                      ('MEDIUM', bool(CFG.get('medium', False))),
                      ('PROOF', SIM.on() and proofrun.on(CFG)),       # the proof's one function, named where the program is written
                      ('NATURE', card_listed('nature.md')),           # where the fields are culled: only where their card is listed
                      ('OWNER', owner.on(CFG)),
                      ('LONGCALL', bool(long) or card_listed('wet.md') or card_listed('nature.md'))):     # kit calls that play a shot through: for a long take and where their cards are listed
        t = cut(t, tag, keep=keep)
    if sound_tags:
        t = cut(cut(t, 'SOUNDAMB', keep=not SOUND.on()), 'SOUNDLATE', keep=SOUND.on())
    return lib.words(hard.words(t, CFG), CFG)        # the line on the language of shown words: only where the film names one


# The cards and the kit libraries that came with the packages. The scene's text lists every card of ~/kit/cards and
# names the libraries that go with them, and that text is in every prompt of every session: one new card changes
# every prompt of a scene that has nothing to do with it. So each card and library that is newer than that list
# is named only where a key of this run asks for it, and a run with none of these keys has the list and the line
# it always had. A package with a switch of its own is listed by that switch (the config alone, never the
# contract: a prompt reads the same at the first start and at every later one); a kit without one is listed by
# config `kit_cards`, a list of card names or "all". A row without a card is a library the package's own note
# points to. The late sound has no row: its library is named to its own sessions only (roles/SOUND_FOLLOW.md);
# nor have the settings: their module is handed to the scene as out/settings.py (build_files).
KIT_NEW = (   # the card of ~/kit/cards, the key that lists it, the libraries of ~/kit that are named with it
    ('compose.md', 'compose', ('compose_warn.py', 'compose_scan.py', 'compose_feasible.py')),
    ('medium.md', 'medium', ('medium/',)),
    ('data.md', 'data', ('channels.py',)),
    ('proof.md', 'proof', ('proofs.py',)),
    ('camlike.md', 'camera_kind', ('camlike.py', 'cammount.py')),
    (None, 'operator_kit', ('operate/',)),
    ('figure.md', 'figure_kit', ('people/',)),
    ('course.md', 'kit_cards', ('course.py',)),
    ('paving.md', 'kit_cards', ('paving.py',)),
    ('wet.md', 'kit_cards', ('wet.py',)),
    ('nature.md', 'kit_cards', ('flora/',)),
    ('fitout.md', 'kit_cards', ('fitout/',)),
)


def kit_cards():
    """Config `kit_cards` as the set of cards it lists: none without the key, with "all" every card of KIT_NEW that
    this key lists, else the cards it names (with or without ".md"). A name that is no such card is an error of
    the config: the scheduler calls this once at its start, so it stops there and not after the lead's session."""
    mine = [c for c, key, _ in KIT_NEW if key == 'kit_cards']
    v = CFG.get('kit_cards')
    if v is None or v is False or v == '' or v == []:
        return set()
    if v == 'all':
        return set(mine)
    names = v if isinstance(v, list) else None
    got = {n if n.endswith('.md') else n + '.md' for n in names} if names and all(isinstance(n, str) for n in names) else None
    if not got or got - set(mine):
        raise ValueError('config: "kit_cards" is "all" or a list of %s; got %r' % (', '.join(mine), v))
    return got


def hidden_card(path):
    if not camkind.hidden(path.name, CFG):
        return False
    own = HERE / 'kit/cards' / path.name
    return own.is_file() and path.read_bytes() == own.read_bytes()


def kit_on(card, key):
    """Is this row of KIT_NEW on in this run?"""
    if key == 'kit_cards':                           # (the course's card is also on where `must_cards` names it: courseuse.py, the shared route)
        return card in kit_cards() or (card == courseuse.CARD and courseuse.on(CFG, KITX))
    if key == 'data':                                # (simlane's own rule for its card)
        return not SIM.hides(card) if card else SIM.on()
    if key == 'proof':
        return proofrun.card_on(card, CFG, led=SIM.on(), kit=KITX)      # also in every scene whose motion comes from data
    if key == 'camera_kind':                         # the camera's card: hidden_card decides where the kit has it
        p = KITX / 'cards' / card
        return not (hidden_card(p) if p.is_file() else camkind.hidden(card, CFG))
    if key in ('operator_kit', 'figure_kit'):                        # read as the kit's own offer reads it: the word "off" is off
        return kits._set(CFG.get(key))
    return bool(CFG.get(key))


def card_listed(name):
    """Is this card of ~/kit/cards named to the sessions of this run? Every card that is not in KIT_NEW is."""
    return all(kit_on(c, key) for c, key, _ in KIT_NEW if c == name)


def kit_libs():
    """The libraries of ~/kit the scene's text names: the six it always named, then those of KIT_NEW that are on."""
    names = [p.name for p in sorted(KITX.glob('*.py')) if p.stem in ('craft', 'filmlook', 'sim', 'sky', 'assets', 'lensing')]
    for card, key, libs in KIT_NEW:
        if kit_on(card, key) and (card is None or (KITX / 'cards' / card).exists()):
            names += [x for x in libs if (KITX / x.rstrip('/')).exists()]
    return ', '.join('`%s`' % n for n in names)


def cards_list():
    lines = []
    for p in sorted((KITX / 'cards').glob('*.md')):
        if not card_listed(p.name):                 # a card of a package or a kit this run did not ask for (KIT_NEW)
            continue
        head = p.read_text().split('\n')[0].lstrip('# ').strip()
        lines.append('  - `%s`: %s' % (p.name, re.sub(r'^(Card:\s*|%s:\s*)' % re.escape(p.name), '', head)))
    return '\n'.join(lines)


def scene(team=True, planning=False):
    # A replay of the lead or solo question must ignore any files left by an interrupted hand-over.
    hand = {} if planning or not team else take.contract(HAND)
    long = bool(hand.get('take')) if hand.get('shots') else LONG
    t = take.cut(variants(cut((HERE / 'SCENE.md').read_text(), 'QCACT', keep=qcact.mode(CFG) != 'off'), team), long)
    t += LANES.scene_tail()                         # '' unless this scene was passed a lane
    must = ''
    if CFG.get('must_cards'):
        must = ('\n  **For this scene every session reads these before it starts, whatever its role: %s.**'
                % ', '.join('`~/kit/cards/%s`' % c for c in CFG['must_cards'] if (KITX / 'cards' / c).exists() and card_listed(c)))
    if SOUND.on():
        n = CFG.get('sound_cands', 1)
        t = t.replace('@SOUND_SEATS@', '%d sound session%s' % (n, '' if n == 1 else 's'))
    return fill(t, **(take.words(CFG) if long else {}), MUST_CARDS=must, SCENE_TEXT=SCENE_TEXT, BY=', by a team of sessions' if team else '', LEAD_MIN=CFG['lead_min'],
                BUILD_MIN=CFG['build_min'], LIGHT_MIN=CFG['light_min'], INTEG_MIN=CFG['integ_min'], R2_MIN=CFG['r2_min'],
                SHOT_MIN=CFG['shot_min'], FIX_MIN=CFG['fix_min'], NSHOTS=take.nshots(CFG, long, 'a few shots' if FREE else 'three shots'),
                CARDS_LIST=cards_list(), KIT_LIBS=kit_libs(), NPACK=NPACK, NDP=len(DPS), NCAND=len(CANDS), NSURF=len(SURFS), NMOT=len(MOTS))


SC_MIN = {'BUILDER.md': 6, 'R2.md': 4, 'SHOT.md': 5, 'FIX.md': 3, 'REVISE.md': 3}


def role(name, **kw):
    kw = dict(dict(FMAX=FMAX, NDP=len(DPS), NSURF=len(SURFS), NMOT=len(MOTS), MIN_SHOTS=CFG['min_shots'], MAX_SHOTS=CFG['max_shots'], FMIN=CFG['frames_min'],
                   FTOTAL=FTOTAL, FTOTAL_S='%g' % (FTOTAL / 24), NPACK=NPACK), **kw)
    kw = dict(SIM.fills(), **kw)                   # what the parts tagged DATA name ({} for a scene without)
    n = int(kw.get('FRAMES') or nframes(kw['SID'])) if kw.get('SID') else None      # a text about one shot: is that shot a long take; any other: can the run have one
    long = take.is_take(n, HAND) if n else LONG
    if long:
        kw = dict(take.words(CFG, n), **kw)
    path = ROLES / name
    # Only the bundled lead and solo roles use the new switches. Preserve custom roles verbatim here.
    tagged = path in tuple(ROLES / r for r in runnames.CONTRACT_ROLES)
    if path in tuple(ROLES / r for r in runnames.SOLO_ROLES):
        kw['SOLO_TRACK'] = '. A separate author makes the sound' if SOUND.on() else ' with your sound'
    t = fill(take.cut(cut(variants(path.read_text(), sound_tags=tagged, long=long), 'HANDLE', keep=int(kw.get('HANDLE') or 0) > 0), long), **kw)     # HANDLE: the shot has extra frames (handle_of)
    if TIME.minutes() and (tagged or name == CFG.get('solo_role')):
        t += (ROLES / 'PROCESS.md').read_text()
    if CFG.get('motion_review') and (tagged or name == 'SIM.md'):
        t += cut((ROLES / 'RANK.md').read_text(), 'PLANNING', keep=tagged)
    t += figureplan.note(name, CFG)
    t += kits.note(name, KITX, HAND / 'contracts.json', kw, CFG)   # a kit for a kind of element the contract tags, else ''
    t += variant.settings_note(name, HAND / 'contracts.json', CFG)    # the scene's settings, only with config `settings`; else ''
    t += editsafe.note(name, HAND / 'contracts.json', kw, CFG, RUN)     # how readings are registered, and what a shot's author must show and state ('' without `shot_readings`)
    t += camkind.note(name, HAND / 'contracts.json', kw, CFG)      # a shot filmed by a small camera (`camera_kind`), else ''
    t += REAL.role_note(name, kw)                   # where the findings of the real check reach this role (`real_check: notes`), else ''
    if '--frame 60' in t and name in ('BUILDER.md','LIGHT.md','INTEG.md','R2.md'):
        shots = read_json(HAND / 'contracts.json')['shots']
        def example(match):
            sample = shots[min(int(match[1]), len(shots))-1]
            return '--shot %s --frame %d' % (sample['id'], (1+sample['frames'])//2)
        t = re.sub(r'--shot S([123]) --frame 60\b', example, t)
    if CFG['selfcheck'] and name in SC_MIN:
        t += fill((ROLES / 'SELFCHECK.md').read_text(), SC_MIN=SC_MIN[name])
    t += COMPOSE.note(name)
    if CFG['nolimit'] and name not in ('SOUND_FOLLOW.md', 'OWNER.md'):
        t += (ROLES / 'NOLIMIT.md').read_text()
    return t


def jprompt(name, **kw):
    return fill(lib.words((JUDGE / name).read_text(), CFG), SCENE_LINE=SCENE_LINE, **kw)


def prod(name, d, minutes, model='codex', bounded=False, **kw):
    """Start a production session (one that writes code)."""
    model = lib.seat(model, author=True)            # a run without Codex sessions, or one whose authors are Claude sessions (`authors`): with its effort and its extra passes
    plain = kw.pop('plain', False)                  # a seat that gets no extra pass of its own (soundlane gives its one repair itself)
    if CFG.get('kit'):
        kw['kit'] = str(KITX)
    if has_ref():                                   # the reference pack, read-only, at ~/work/ref
        kw['ro'] = list(kw.get('ro') or []) + ['%s:ref' % REF]
    kw = materialbank.mount(RUN, CFG, kw)
    kw = LANES.task_kw(kw)                          # the film's archive pack, read-only, where this scene may show such material
    kw = REAL.task_kw(kw)                           # `real_check: notes`: what the real check found, read-only, at ~/work/realcheck
    kw = MEDIUM.mount(kw)
    if CFG['nolimit'] and not bounded:              # the package author always works against the owner clock
        kw.update(nolimit=True, topup=0 if plain else int(CFG['review_passes']))
        return submit(name, d, kind='claude' if model == 'claude' else 'codex', minutes=minutes,
                      **(dict(kw, effort=CFG['claude_effort']) if model == 'claude' and CFG.get('claude_effort') else kw))
    if model == 'claude':
        if CFG.get('claude_effort'):
            kw['effort'] = CFG['claude_effort']
        if CFG.get('claude_topup', 2) and not plain:
            kw['topup'] = int(CFG.get('claude_topup', 2))    # passes added when the session stops well before its deadline
        return submit(name, d, kind='claude', minutes=minutes, **kw)
    if CFG.get('topup') and not plain:
        kw['topup'] = int(CFG['topup'])
    return submit(name, d, minutes=minutes, **kw)


def code_task(name, files, cmd, **kw):
    """A code task on the kit this run was given: what the sessions tried is what the builds and locks run."""
    if CFG.get('kit'):
        kw.setdefault('kit', KITX)
    kw = materialbank.mount(RUN, CFG, kw)
    kw = LANES.task_kw(kw)                          # as for sessions: a build loads what the sessions loaded
    kw = MEDIUM.mount(kw)
    return lib.code_task(name, files, cmd, **kw)


def session(name, prompt, what, files=(), model='codex', warm=True):
    model = lib.seat(model, author=True)
    return new_session(name, prompt, what, files=files, pool=None if model == 'claude' else CFG['pool'], warm=warm, kit=KITX)


def mods_of(folder, lid):
    """The module of a package and its helper modules in a folder."""
    return [p for p in sorted(Path(folder).glob('region_%s*.py' % lid)) if p.name == 'region_%s.py' % lid or p.name.startswith('region_%s_' % lid)]


# ---------------------------------------------------------------- stage 0: the reference pack
def stage_ref():
    if CFG.get('ref'):                              # made once for the whole film by the film driver
        log('reference pack given:', REF, sorted(p.name for p in REF.glob('*.md')) if REF.is_dir() else 'MISSING')
        return dict(given=str(REF), files=sorted(p.name for p in REF.glob('*.md')) if REF.is_dir() else [])
    got = lib.research(SCENE_TEXT, REF, CFG['ref_min'], fable=CFG['fable'], pool=CFG['pool'], kit=KITX)
    return dict(parts=got, pictures=len(list((REF / 'img').glob('*.*'))))


# ---------------------------------------------------------------- stage 1: the lead
def norm_regions(p):
    out, seen = [], set()
    for r in json.loads(Path(p).read_text()):
        rid = re.sub(r'[^A-Z0-9]', '', str(r['id']).upper())[:8]
        if not rid or rid in seen or not str(r.get('brief', '')).strip():
            continue
        seen.add(rid)

        def counted(key):
            res = []
            for i in r.get(key) or []:
                try:
                    res.append(dict(thing=str(i['thing']), count=int(i['count'])))
                except Exception:
                    pass
            return res
        sn = r.get('seen') if isinstance(r.get('seen'), dict) else {}
        out.append(dict(id=rid, title=str(r.get('title', rid)), box=r.get('box'), brief=str(r['brief']).strip(), inventory=counted('inventory'),
                        disorder=counted('disorder'), moving=[str(x) for x in (r.get('moving') or []) if str(x).strip()],
                        seen={str(k).upper(): str(v) for k, v in sn.items()}))
        owner.scope(r, out[-1], CFG)
    return out[:CFG['max_packages']]


def norm_contracts(p):
    c = json.loads(Path(p).read_text())
    if not isinstance(c, dict) or not isinstance(c.get('shots'), list):
        raise ValueError('contracts.json has no list "shots"')

    def texts(v):                                   # a list of texts; one text is a list of one, not of its letters
        v = [v] if isinstance(v, str) else v if isinstance(v, list) else []
        return [str(x) for x in v if str(x).strip()]
    shots, taken = [], []                           # taken: each kept shot as the lead wrote it, under the id it now has
    for s in c['shots']:
        i = len(shots)
        if i >= int(CFG['max_shots']):
            break
        if not isinstance(s, dict):
            continue
        sid = re.sub(r'[^A-Z0-9]', '', str(s.get('id', '')).upper())[:4]
        if not sid or sid in [x['id'] for x in shots]:
            continue
        size = str(s.get('size', '')).lower()
        n = int(CFG['frames'])
        if FREE:                                    # the lead's own length, inside the limits
            try:
                n = int(s.get('frames') or n)
            except (TypeError, ValueError):
                pass
            take.limit(sid, n)                      # over 999 frames: refused by the shot's name, before the clamp makes it another shot
            n = max(int(CFG['frames_min']), min(int(CFG['frames_max']), n))
        e = dict(id=sid, title=str(s.get('title', sid)), frames=n, intent=str(s.get('intent', '')),
                 size=size if size in SIZES else SIZES[min(i, 2)], moves=texts(s.get('moves')),
                 must_see=[re.sub(r'[^A-Z0-9]', '', x.upper()) for x in texts(s.get('must_see'))])

        def xyz(v):
            v = [float(x) for x in v]
            if len(v) != 3 or not all(math.isfinite(x) for x in v):
                raise ValueError(v)
            return v
        try:
            if s.get('subject') is not None:
                e['subject'] = xyz(s['subject'])
        except (TypeError, ValueError):
            pass
        try:
            if s.get('camera_zone') is not None:
                z = [xyz(q) for q in s['camera_zone']]
                if len(z) == 2:
                    e['camera_zone'] = z
        except (TypeError, ValueError):
            pass
        try:
            if s.get('lens_mm') is not None and 6 <= float(s['lens_mm']) <= 1200:
                e['lens_mm'] = float(s['lens_mm'])
        except (TypeError, ValueError):
            pass
        if isinstance(s.get('protect'), list):      # what later stages may not change in this shot (see protect_of)
            e['protect'] = [x for x in s['protect'] if protectable(x)]
        try:
            if s.get('handle') is not None and 0 <= int(s['handle']) <= farmprice.MAX_HANDLE:
                e['handle'] = int(s['handle'])      # extra frames before and after the shot, for the cut (see handle_of)
        except (TypeError, ValueError):
            pass
        if shutter_number(s.get('shutter')) is not None:      # the shot's motion blur, 0 = none; it holds whatever the author sets (kit/shutter.py)
            e['shutter'] = shutter_number(s['shutter'])
        LANES.shot_row(s, e)                        # `info`: the director's answer for this shot, kept only where the scene may have graphics
        e.update(editsafe.shot_row(s, CFG))         # `readings`: what the shot shows of something that only runs one way, kept only where the scene registers them
        camkind.shot_row(s, e, CFG)                 # `camera_kind`: the small camera the shot is filmed by, kept only where the config has the key
        shots.append(e)
        taken.append(dict(s, id=sid))
    if FREE:                                        # the floor first, then what is over it is shortened by the same share
        floor = int(CFG['frames_min'])
        while len(shots) > 1 and floor * len(shots) > FTOTAL:
            shots.pop()
        total, reserved = sum(x['frames'] for x in shots), floor * len(shots)
        if total > FTOTAL:
            spare = max(0, FTOTAL - reserved)
            for x in shots:
                x['frames'] = floor + (x['frames'] - floor) * spare // max(1, total - reserved)
    if len(shots) < (max(1, min(int(CFG['min_shots']), int(CFG['max_shots']))) if FREE else 1):
        raise ValueError('too few distinct shots')
    hero = re.sub(r'[^A-Z0-9]', '', str(c.get('hero') or '').upper())[:8]
    con = dict(title=str(c.get('title', '')), fps=24, resolution=CFG['res'], hero=hero or None, shots=shots)
    aside(proofrun.contract, c, con)                # the optional field `proof` (stated ranges, the telemetry panel): kept where it is written
    con.update(editsafe.contract_runs(c, shots, CFG, log))      # `runs`: what is declared of the runs the readings belong to ({} without `shot_readings`)
    if piloted():                                   # the optional fields the pilots read; `protect` stays as it was checked above
        mine = [(s, s.get('protect')) for s in shots]
        aside(pilots.extend, dict(c, shots=taken), con)
        for s, prot in mine:
            s.pop('protect', None)
            if prot is not None:
                s['protect'] = prot
    elif kits.keeps_targets(KITX, CFG) or hard.on(CFG):   # a kit or package vote needs the targets even without pilots
        aside(pilots.extend, dict(shots=[{k: s[k] for k in ('id', 'targets') if k in s} for s in taken]), con)
    TIME.register(taken, shots)
    SIM.contract(c, taken, con)                     # a data-led scene: the block `data` and the shots it leads; a wrong block refuses the contract
    take.events(taken, shots, CFG)                  # a long take keeps its list of moments (`events`) also where the pilots are off
    SOUND.keep_events(taken, con)                   # config sound "follow": each shot's events stay, also without pilots
    if qcact.mode(CFG) != 'off' or CFG.get('motion_review') or TIME.minutes():    # the planned moments the quality check is read against (qcsort.py); after the lines above, which keep `events`
        aside(qcsort.attach, dict(c, shots=taken), con)
    aside(qcsort.dark_plan, con)                    # `dark` on a shot whose kept events plan a dark passage: its black frames are no failed render (kit/dark.py, pworker.py)
    return con


def ok_json(fn):
    def test(p):
        try:
            return bool(fn(p))
        except take.TooLong:                        # a shot over 999 frames: said by name at the hand-over, not lost as "unusable"
            raise
        except Exception:
            return False
    return test


def picker(out, note):
    def pick(name, test):
        for cand in (out / name, out / '.good' / name):
            if cand.exists() and test(cand):
                if cand.parent.name == '.good':
                    note[name] = 'final version unusable: used the last version that built'
                return cand
        return None
    return pick


def shutter_number(v):
    """A shutter time as a contract or the config may give it: a number from 0 to 2, never a truth value. Else None."""
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 2 else None


def build_keys():
    """What kit/build.py and the lock (kit/shotcheck.py) read from contracts.json besides the shots.
    `shutter` in the config: the motion blur of every shot whose contract names none and whose author switched none
    on, as the share of the frame interval the shutter is open; 0.5 without the key. 0 writes nothing: every shot is
    then left as authored. `preview_children`: how many shots a set preview sets up at a time, each in a Blender of
    its own; 4 without the key, which writes nothing."""
    out = {}
    x = shutter_number(CFG.get('shutter', 0.5))
    n = CFG.get('preview_children', 4)
    if x is None or isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 32:
        raise ValueError('config: "shutter" is a number from 0 to 2 and "preview_children" a whole number from 1 to 32; got %r and %r'
                         % (CFG.get('shutter', 0.5), n))
    if x:
        out['shutter'] = x
    if n != 4:
        out['preview_children'] = n
    out.update(surfaceview.keys(CFG))
    out.update(assetledger.keys(CFG))
    return out


build_keys()                                        # a wrong value stops the scene at its start, not after the lead's session
scout.enabled(CFG)                                  # the library grant before the lead starts
camkind.mode(CFG)                                   # the same for `camera_kind`
kit_cards()                                         # and for `kit_cards`
if CFG.get('film_look_camera') is not None:         # and for the camera of the pass after the farm: a wrong value would cost the farm first
    camkind.look_camera(CFG)


def hand_over(out, note, need_regions=True, cut_packages=True):
    """Check and copy what a lead (or a solo session) left: base.py, regions.json, contracts.json and the texts.
    cut_packages: a list of more packages than `max_packages` is cut; else the plan is refused with their names (cuts.py)."""
    pick = picker(out, note)
    base, con = pick('base.py', compiles), pick('contracts.json', ok_json(norm_contracts))
    regs = pick('regions.json', ok_json(norm_regions) if need_regions else ok_json(lambda p: norm_regions(p) is not None))
    if not (base and con and (regs or not need_regions)):
        return dict(base=bool(base), regions=bool(regs), contracts=bool(con))
    HAND.mkdir(exist_ok=True)
    for p in HAND.glob('*.py'):                     # what a plan that was tried before this one brought along is no part of it
        p.unlink()
    shutil.copyfile(base, HAND / 'base.py')
    try:
        rr = norm_regions(regs) if regs else []
    except Exception:
        rr = []
    cc = norm_contracts(con)
    bad = COMPOSE.plan(con, cc, rr, note)
    if bad:
        return bad
    write_json(HAND / 'regions.json', rr)
    bad = owner.scopes(rr, cc['shots'], KITX / 'build.py')
    if bad:
        return bad
    over, packs, rows = cuts.packages(read_json(regs), rr, CFG['max_packages'], cc) if need_regions else (None, [], [])
    if over and not cut_packages:
        return over
    shots, fields = cuts.contract(read_json(con), cc, int(CFG['max_shots']))
    cuts.tell(RUN, note, over, packs, shots, rows + fields, log)      # what is not taken as the lead wrote it: in the note, the log, the alarm
    LANES.contract(con, cc, note)                   # the contract's `people` block, and LICENCES.md for the sessions (lanes off: nothing)
    bad = figureplan.contract(con, cc, CFG, KITX, handle_of, rr)
    if bad:
        return dict(figures=bad)
    bad = SIM.take(out, cc, note)                   # a data-led scene: its program and first data come along, or the hand-over is refused
    if bad:
        return dict(data=bad)
    variant.settings_contract(con, cc, note, CFG.get('settings'))    # the contract's `settings` block, only with config `settings`
    if cc['hero'] not in [r['id'] for r in rr]:
        close = [s for s in cc['shots'] if s['size'] == 'close'] or cc['shots'][-1:]
        cand = [x for x in close[0]['must_see'] if x in [r['id'] for r in rr]]
        note['hero'] = 'the contract named no valid hero package: %s' % ('used ' + cand[0] if cand else 'none')
        cc['hero'] = cand[0] if cand else None
    cc.update(build_keys())
    cc.update(take.keys(cc, CFG))                   # `take`: the threshold, only where a shot of this contract is a long take
    bad = MEDIUM.prepare(con, cc, rr, note)
    if bad:
        return dict(medium=bad)
    write_json(HAND / 'contracts.json', cc)
    for name, default in (('CONTRACT.md', 'No contract was written. Use metres, Z up; prefix every name with your package id; '
                                          'put your objects in a collection named after your package id.\n'),
                          ('SYNOPSIS.md', 'No synopsis was written. See the scene description.\n')):
        src = pick(name, lambda p: p.stat().st_size > 0)
        if src:
            shutil.copyfile(src, HAND / name)
        else:
            (HAND / name).write_text(default)
            note[name] = 'missing'
    for p in out.glob('*.py'):                     # helper modules
        if p.name not in ('base.py', 'build.py') and not p.name.startswith(('region_', 'shot_', 'look', 'finish')) and compiles(p):
            if need_regions and (p.name in ('surface.py', 'motion.py') or p.name.startswith('cams')):
                note[p.name] = 'a name the later passes own: not taken over from the lead'
                continue                           # these enter the set only by a vote
            shutil.copyfile(p, HAND / p.name)
    bad = courseuse.hand(out, HAND, CFG, KITX, (base, con, regs))      # the lead's route, for every later session (off: nothing)
    if bad:
        return bad
    for extra in CFG.get('shared') or []:          # files every session of the film gets (the showrunner's bible and module)
        if Path(extra).exists():
            shutil.copyfile(extra, HAND / Path(extra).name)
    with build_files() as bf:                       # the build script (with config `settings`: the one that knows --set, its module, and the script it runs)
        for src, rel in bf:
            shutil.copyfile(src, HAND / Path(rel).name)
    return None


@contextlib.contextmanager
def build_files():
    """The files a scene's sessions are given beside their task, as [(file, 'out/NAME')]: the scene's ONE build script
    and what it runs. With time previews the set can retain the file of each shot. Each part of the harness that has a say makes it from the one before: a run without
    `camera_kind` gets the kit's script without the camera's sections (camkind.build), a scene led by data gets that
    script with a tail of its own (SIM.build), a scene with `settings` the script that knows --set, its module, and
    the other as out/build_base.py (variant.given). With none of the three: the kit's build.py as it always was, and
    nothing else. The files are there while the `with` lasts: they are copied inside it."""
    options = dict(versions=True) if hard.on(CFG) else {}
    scoped = dict(owner=True) if owner.on(CFG) else {}
    composed = dict(compose=True) if COMPOSE.on else {}
    extra = dict(keep_blends=True) if TIME.minutes() else {}
    with camkind.build(KITX, camkind.mode(CFG), **options, **scoped, **composed, **extra) as src, mediumlane.build(src, CFG) as script:
        if SIM.on():
            yield variant.given(KITX, CFG, SIM.build(script))
        elif CFG.get('settings') and not CFG.get('medium'):  # the script that knows --set runs the kit's own: the copy without the camera's
            yield variant.given(KITX, CFG)          # sections is not another part's script, and is not handed beside it
        else:
            yield variant.given(KITX, CFG, script)


def shared_files():
    return [(Path(p), 'out/' + Path(p).name) for p in (CFG.get('shared') or []) if Path(p).exists()]


# What the second lead session is told of the first: without it the retry got the same text and no word why the
# first plan was refused, and made the same plan again. Only the retry has it: a first lead's text is as it was.
LEAD_AGAIN = ('\n\n## This is a second try\n\nA lead session before you planned this scene, and the first contract was refused: '
              '**%s**\nNothing of that session is kept. Write the whole plan as this text asks, and see to it first that the same '
              'cannot be said of yours.\n')


def stage_lead():
    res = dict(tries=[])
    missing = long = None
    # A first plan with too many packages is refused, and the second lead is told which; a second one is cut. Where the
    # second lead leaves nothing usable, the first plan is taken after all, cut (the session is not asked again).
    for name, cut_packages in (('lead', False), ('lead2', True), ('lead', True)):
        if name == 'lead' and cut_packages and not long:
            break
        text = scene(planning=True) + role('LEAD.md', LEAD_MIN=CFG['lead_min'])
        if missing and name == 'lead2':
            text += LEAD_AGAIN % ' '.join(str(missing).split())[:1200]
        with build_files() as bf:
            d = session(name, text, 'lead follow' if SOUND.on() else 'lead', files=bf + shared_files())
        if name == 'lead' and 'bad_lead' in (CFG.get('inject') or []):      # fault injection for plumbing tests
            (d / 'work' / 'INJECT').write_text('bad_lead')
        elif 'tagged' in (CFG.get('inject') or []):  # for plumbing tests: the stand-in lead names targets and elements to look at (kit/fake.py)
            (d / 'work' / 'INJECT').write_text('tagged')
        prod(name, d, CFG['lead_min'])
        rec = wait([name])[name]
        note = {}
        check = hand_over if cut_packages else lambda out, note: hand_over(out, note, cut_packages=False)
        missing = take.said(check, d / 'work' / 'out', note) if evidence.admit(d) else 'failed lead task'
        res['tries'].append(dict(name=name, rc=rec.get('rc'), missing=missing, note=note))
        long = long or isinstance(missing, cuts.TooMany)
        if missing is None:
            if animatic.mode(CFG) != 'off':         # advisory: the animatic of the contract and its readers; nothing waits for them
                res['plan'] = aside(animatic.begin, RUN, HAND, CFG, log=log)
            # the blockout, as the previs of the three shots; it also proves that the hand-over builds
            pd = code_task('previs_' + name, files_of(HAND), 'cd ~/work && blender -b --factory-startup -t 8 --python-exit-code 1 -P out/build.py -- --preview --samples 32 > out/build.log 2>&1', minutes=6)
            wait(['previs_' + name])
            if set_report(pd, views=False, width=960)['rep']:
                daily('1-previs', pd / 'work' / 'out' / 'preview')
                regs = read_json(HAND / 'regions.json')
                log('lead: rc', rec.get('rc'), 'packages', [r['id'] for r in regs], 'hero', read_json(HAND / 'contracts.json')['hero'], note)
                if hard.number(CFG):
                    res['versions'] = hard.plan(CFG, read_json(HAND / 'contracts.json'), regs)
                    log('round 2 plan:', res['versions'])
                res.update(lead=rec, note=note, session=name, packages=[r['id'] for r in regs],
                           inventory_asked={r['id']: sum(i['count'] for i in r['inventory']) for r in regs},
                           disorder_asked={r['id']: len(r['disorder']) for r in regs},
                           brief_words={r['id']: len(r['brief'].split()) for r in regs})
                return res
            missing = 'the base does not build or a camera is missing'
            res['tries'][-1]['missing'] = missing
        log('lead session', name, 'left nothing usable:', missing, '(one more try)' if name == 'lead' and not cut_packages else '')
    take.refuse(res['tries'][1]['missing'], Refused)      # the second lead's plan had a shot over 999 frames: the scene waits with that sentence
    raise RuntimeError('two lead sessions left no usable base.py / regions.json / contracts.json: %s' % '; '.join('%s: %s' % (t['name'], t['missing']) for t in res['tries']))


# ---------------------------------------------------------------- stage 2: builders, lighting, sound, integrator
def sync(sessions, dst, only=None):
    """Copy the region modules (and finish.py) that currently compile from these session folders into dst."""
    dst.mkdir(exist_ok=True)
    for d in sessions:
        finished = (Q / 'done' / (d.name + '.json')).exists()
        if finished and not evidence.admit(d):
            continue
        out = d / ('work' if finished else 'draft') / 'out'
        names = only(d) if only is not None else None
        for p in list(out.glob('region_*.py')) + list(out.glob('finish*.py')):
            if names is not None and p.name not in names:
                continue
            try:
                t = dst / p.name
                if (not t.exists() or t.stat().st_mtime < p.stat().st_mtime) and compiles(p):
                    copy_into(p, t)
            except OSError:
                pass


def bullets(items, empty):
    return '\n'.join('- ' + x for x in items) or empty


def builder_fill(r, con):
    cards = []
    ff = bool(CFG['frame_first'])
    if ff:
        cards.append('`~/kit/cards/frame.md`')
    if r['moving'] or r['id'] == 'LIFE':
        cards.append('`~/kit/cards/motion.md`')
    if (KITX / 'cards' / 'sim.md').exists():
        cards.append('`~/kit/cards/sim.md` if your package has anything that hangs, drapes, piles up, steams or drips')
    if r['id'] == con.get('hero'):
        cards.append('`~/kit/cards/food.md` if your package holds food or a liquid')
    return dict(PASS2='finer and more real, nearest to the cameras first' if ff else 'more things and finer things',
                JUDGED_ON=('whether it serves the frames it is in, on how real and fine its things are at 100 %, and on '
                           'whether it\nlooks used rather than arranged. Where the lead\'s brief says an area stays quiet, keep it quiet.') if ff else
                          ('how many distinct, believable things it shows, on how fine they are at 100 %, and on whether it\n'
                           'looks used rather than arranged.'),
                R2_KEEP=CFG['r2_keep'], R2_RULE=r2_rule(), ID=r['id'], LID=r['id'].lower(), TITLE=r['title'], BOX=json.dumps(r['box']), BRIEF=r['brief'],
                SEEN=', '.join('%s: %s' % kv for kv in sorted(r['seen'].items())) or 'not given: assume every camera may come close',
                INVENTORY=bullets(['%s: %d' % (x['thing'], x['count']) for x in r['inventory']], '- (no list was given: make your own, and aim high)'),
                DISORDER=bullets(['%s: %d' % (x['thing'], x['count']) for x in r['disorder']], '- (no list was given: make your own, at least eight kinds)'),
                MOVING=bullets(r['moving'], '- nothing was listed; add a small motion of your own if one fits'),
                EXTRA_CARDS=''.join(', ' + c for c in cards))


def timeline(shots):
    t, lines = 0.0, []
    for s in shots:
        d = s['frames'] / 24
        lines.append('- %s from %g to %g s (%s): %s' % (s['id'], t, t + d, s['size'], s['title']))
        t += d
    return '\n'.join(lines), t


def reset_set(stage):
    # SET is mutable within these stages. Journal the input once, before any overlay.
    # A crash even between the two directory renames can restart from the snapshot.
    import tempfile
    snapshot = RUN / 'stage' / ('.' + stage + '.input')
    with tempfile.TemporaryDirectory(dir=RUN, prefix='.replay-') as root:
        seed = Path(root) / 'seed'
        if not snapshot.exists():
            if stage in runnames.DATA_SNAPSHOTS:
                SIM.hold(stage)                     # never journal an input the next start would refuse
            SET.mkdir(exist_ok=True)
            shutil.copytree(SET, seed)
            lib.guard()
            seed.rename(snapshot)
        else:
            SIM.mend(snapshot, stage)               # a data-led scene: a kept input that lost the chosen data gets it back
            shutil.copytree(snapshot, seed)
            lib.guard()
            if SET.exists():
                SET.rename(Path(root) / 'partial')
            seed.rename(SET)


def stage_build():
    reset_set('2-build')
    aside(animatic.collect, RUN, [HAND, SET], '2-build', CFG, log=log)
    regs, con = read_json(HAND / 'regions.json'), read_json(HAND / 'contracts.json')
    hand = SIM.seed(files_of(HAND))                 # a data-led scene: stage 2 always starts from the lead's first data
    offers = scout.prepare(RUN, regs, CFG)
    orders = materialbank.Requests(RUN, CFG, regs)
    bnames, bdirs = [], {}
    for i, r in enumerate(regs, 1):
        nm = 'w%02d' % i
        files = offers.get(r['id'], [])
        text = scene() + role('BUILDER.md', BUILD_MIN=CFG['build_min'], **builder_fill(r, con))
        text += scout.note(files) + materialbank.note(r['id'], CFG)
        bdirs[nm] = session(nm, text, 'builder ' + r['id'], files=hand + files)
        if i == 1 and 'die_once' in (CFG.get('inject') or []):
            (bdirs[nm] / 'work' / 'INJECT').write_text('die_once')
        prod(nm, bdirs[nm], CFG['build_min'])
        bnames.append(nm)
    LIVE.mkdir(exist_ok=True)
    courseuse.live(HAND, LIVE, CFG, KITX)             # the route beside the builders' modules (off: nothing)
    for tag, direction in LOOKS:
        d = session(tag, scene() + role('LIGHT.md', TAG=tag, DIRECTION=direction, LIGHT_MIN=CFG['light_min'],
                                        GAP_MIN=CFG['light_min'] - CFG['build_min'], BUDGETS=budgets_text()), 'lighting ' + tag, files=hand)
        (d / 'work' / 'out' / 'live').mkdir(exist_ok=True)
        prod(tag, d, CFG['light_min'], ro=['%s:out/live' % LIVE])
    tl, secs = timeline(con['shots'])
    if not SOUND.on():                              # config sound "follow": the sound is made after the picture (soundlane.py), not here
        sd = session('snd', scene() + role('SOUND.md', SOUND_MIN=CFG['sound_min'], SECONDS='%.3f' % secs, TIMELINE=tl), 'sound',
                     files=[(HAND / 'SYNOPSIS.md', 'out/SYNOPSIS.md'), (HAND / 'contracts.json', 'out/contracts.json')] + courseuse.sound_files(shared_files(), HAND, CFG, KITX), warm=False)
        prod('snd', sd, CFG['sound_min'], ngpu=0)
    dp_min = float(CFG.get('dp_min') or CFG['build_min'])
    for k, tag in enumerate(DPS):                   # camera proposals, on the set as it grows
        model = 'claude' if (CFG['fable'] and k % 3 == 2) else 'codex'
        d = session(tag, scene() + role('DP.md', TAG=tag, DIRECTION=DP_DIRS[k % len(DP_DIRS)], DP_MIN='%g' % dp_min,
                                        LATE_MIN=int(dp_min * .7)), 'camera ' + tag, files=hand, model=model)
        (d / 'work' / 'out' / 'live').mkdir(exist_ok=True)
        prod(tag, d, dp_min, model=model, ro=['%s:out/live' % LIVE])
    SIM.start()                                     # a data-led scene: the simulation session(s), beside the builders
    log('builders', len(bnames), 'lighting', [t for t, _ in LOOKS], 'cameras', DPS, 'started' if SOUND.on() else 'and sound started')
    recs = wait(bnames, tick=lambda: (sync(bdirs.values(), LIVE), orders.poll(bdirs)))
    replies = orders.poll(bdirs, final=True)
    sync(bdirs.values(), LIVE)
    SET.mkdir(exist_ok=True)                       # the set as the builders left it
    for p, rel in hand:
        shutil.copyfile(p, SIM.place(SET, rel))
    (RUN / 'reports').mkdir(exist_ok=True)
    (RUN / 'inventory').mkdir(exist_ok=True)
    got = {}
    for nm, r in zip(bnames, regs):
        out, lid = bdirs[nm] / 'work' / 'out', r['id'].lower()
        if not evidence.admit(bdirs[nm]):
            got[r['id']] = 'failed'
            continue
        main = out / ('region_%s.py' % lid)
        got[r['id']] = 'missing' if not main.exists() else ('delivered' if compiles(main) else 'delivered, does not compile')
        for p in mods_of(out, lid):
            if compiles(p):
                shutil.copyfile(p, SET / p.name)
        if (out / 'REPORT.md').exists():
            shutil.copyfile(out / 'REPORT.md', RUN / 'reports' / (r['id'] + '.md'))
        inv = read_json(out / ('inventory_%s.json' % lid))
        if inv is not None:
            write_json(RUN / 'inventory' / (r['id'] + '.json'), inv)
    shutil.copytree(SET, RUN / 'set_builders', dirs_exist_ok=True)
    baselines = COMPOSE.save('builders', con['shots'])       # CPU snapshots during integration
    log('builders ended; modules:', got)
    idir = session('integ', scene() + role('INTEG.md', INTEG_MIN=CFG['integ_min']), 'integrator',
                   files=files_of(SET) + [(p, 'reports/' + p.name) for p in sorted((RUN / 'reports').glob('*.md'))])
    (idir / 'work' / 'reports').mkdir(exist_ok=True)
    (idir / 'work' / 'reports' / 'ASSEMBLY.md').write_text('Modules collected from the builders:\n' + ''.join('- %s: %s\n' % kv for kv in got.items()))
    prod('integ', idir, CFG['integ_min'])
    irec = wait(['integ'], tick=lambda: sync([idir], LIVE), every=20)['integ']
    sync([idir], LIVE)
    iout = idir / 'work' / 'out'
    changed = []
    integrated = evidence.admit(idir)
    for p in list(iout.glob('region_*.py')) + list(iout.glob('finish*.py')):
        if integrated and compiles(p) and (not (SET / p.name).exists() or p.read_bytes() != (SET / p.name).read_bytes()):
            shutil.copyfile(p, SET / p.name)
            changed.append(p.name)
    if integrated and (iout / 'SET.md').exists():
        shutil.copyfile(iout / 'SET.md', SET / 'SET.md')
    elif not (SET / 'SET.md').exists():
        (SET / 'SET.md').write_text('The integrator wrote no notes. Packages: ' + ', '.join('%s (%s)' % kv for kv in got.items()) + '\n')
    log('integrator ended rc', irec.get('rc'), 'changed', changed)
    SIM.choose()                                    # a data-led scene: the simulation that can be made again replaces the lead's first data
    lrec = wait([t for t, _ in LOOKS])
    crec = wait(DPS)
    snd = None
    if not SOUND.on():
        snd = wait(['snd'])['snd']
        src = sd / 'work' / 'out' / 'ambience.wav'
        if evidence.admit(sd) and src.exists():
            copy_into(src, RUN / 'sound' / 'ambience.wav')
    assembled = COMPOSE.integration(con['shots'], baselines, changed or SIM.on(), dict(zip(got, bnames)), integrated)
    return dict(builders=recs, modules=got, integ=irec, integ_changed=changed, lights=lrec, sound=snd, cameras=crec,
                names=dict(zip(bnames, [r['id'] for r in regs])), **SIM.result(), **scout.collect(offers, bdirs, got), **replies, **assembled)


# ---------------------------------------------------------------- the set through the cameras
def set_task(name, extra=(), look=True, views=True, strips=False, version=None):
    # Each view, strip and preview uses a fresh setup of exactly one shot.
    flags = (' --no-look' if not look else '') + (' --views' if views else '') + (' --strips' if strips else '')
    if version:
        flags += ' --version %s %d' % version
    cmd = ('cd ~/work && blender -b --factory-startup -t 8 --python-exit-code 1 -P out/build.py -- '
           '--preview --width %d --samples 128 --seconds %d%s > out/build.log 2>&1'
           % (min(1920,RX), CFG['view_s'], flags + TIME.keep()))
    return code_task(name, files_of(SET) + list(extra), cmd, minutes=CFG['set_min'])


def set_report(d, views=True, strips=False, width=None, version=None):
    shots = read_json(HAND / 'contracts.json')['shots']
    ids = [r['id'] for r in read_json(HAND / 'regions.json')]
    result = evidence.admit(d, lambda out: evidence.previews(out, shots, ids, RX, RY, width or min(1920, RX), views, strips, version)) or dict(
        rep={}, views={}, build_s=0, stats={}, out=d / 'work/out', loaded={})
    COMPOSE.preview(d, result, shots)
    return result


def pieces(views, pid):
    return sum(int((v.get('packages') or {}).get(pid, {}).get('pieces_ge_64px', 0)) for v in views.values())


def seen_less(before, now, pid):
    """Does the id pass say that the cameras see less of a package than before? Returns (refuse, what was read).
    Like is compared with like: only the shots that have a view on both sides count. There are two witnesses, the
    number of pieces of 64 px or more and the package's share of the frames, each against `r2_keep` times its value
    before. One alone proves little: fewer pieces that cover as much of the picture are a package modelled again
    (parts joined, or made larger), not a package emptied. `r2_guard` says who must speak: 'both' (the default),
    'pieces' (the count alone, the rule of the earlier films) or 'off'."""
    common = [s for s in before if s in now]
    def read(views):
        rows = [(views[s].get('packages') or {}).get(pid, {}) for s in common]
        return sum(int(r.get('pieces_ge_64px', 0)) for r in rows), sum(float(r.get('pixel_share', 0)) for r in rows)
    (p0, s0), (p1, s1) = read(before), read(now)
    fell = [name for name, x0, x1 in (('pieces', p0, p1), ('share', s0, s1)) if x0 and x1 < CFG['r2_keep'] * x0]
    mode = CFG.get('r2_guard') or 'both'
    refuse = fell == ['pieces', 'share'] if mode == 'both' else 'pieces' in fell if mode == 'pieces' else False
    return refuse, dict(shots=common, pieces=p1, pieces_before=p0, share=round(s1, 6), share_before=round(s0, 6), fell=fell)


def r2_rule():
    """The same rule in the words a round-2 session is given."""
    mode = CFG.get('r2_guard') or 'both'
    if mode == 'pieces':
        return (' and the cameras do not see clearly fewer pieces of your package than\n  before (below %s times the count in the views)'
                % CFG['r2_keep'])
    if mode == 'both':
        return (' and the cameras do not see clearly less of your package than before:\n  it is dropped when both the number of its '
                'visible pieces and the share of the frames it covers fall below\n  %s times what the views show now' % CFG['r2_keep'])
    return ''


def keep_views(out, dst):
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for p in (out / 'views').glob('*'):
        if p.suffix in ('.json', '.jpg') or (p.suffix == '.png' and '_' in p.stem):
            shutil.copyfile(p, dst / p.name)


# ---------------------------------------------------------------- blind comparisons among several candidates
def tournament(tag, sid, names, pics, prompt, schema, codex=2, later=None, views=None):
    """Start the blind comparisons of every pair among several candidates. pics: {name: [picture, ...]}, the same
    views in the same order for each. Returns every seat: (judge, prompt, pictures, schema, model, flip, a, b).
    later: a list that takes the second family's seats instead of their being handed out (hand)."""
    ask, k = [], 0
    models = ['codex'] * codex + (['claude'] if CFG['fable'] else [])
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            for vi, (pa, pb) in enumerate(zip(pics[a], pics[b])):
                for m, model in enumerate(models):
                    flip = (k + vi + m) % 2 == 1
                    left, right = (pb, pa) if flip else (pa, pb)
                    nm = '%s_%s_%d%d_%d_%d' % (tag, sid, i, j, vi, m)
                    pp = [(left, 'LEFT' + Path(left).suffix), (right, 'RIGHT' + Path(right).suffix)]
                    question = prompt(vi,left,right) if callable(prompt) else prompt
                    question, pp = TIME.early(views[vi][0] if views else sid, pp, question)
                    hand((nm, question, pp, schema, model), later if later is not None and second_family(vi, model) else None)
                    ask.append((nm, question, pp, schema, model, flip, a, b))
            k += 1
    return ask


class NoBallot(Refused):
    """A contest without one valid ballot elects nobody."""


class Count(list):
    """[first, second, ties] of one question in one contest, with the seats behind it: `seats` in all, and `same` of
    them that nobody was asked about because their two pictures are the same picture (lib.judged gives such a seat
    "tie" on every question and marks it identical). The ties include them."""
    seats = same = 0


def count(rows, key):
    """The votes on one question. rows: (answer or None, flip) of every seat of the contest, answered or not."""
    v = Count(votes_for([(a.get(key), f) for a, f in rows if isinstance(a, dict) and a.get(key)]))
    v.seats, v.same = len(rows), sum(1 for a, _ in rows if isinstance(a, dict) and a.get('identical'))
    return v


def empty(v):
    """No valid ballot on this question. A seat nobody was asked about counts as a seat that answered: a contest of
    only such seats is decided (nothing differs, so the first or the holder stays). But it does not stand in for
    a judge: when seats were asked and not one of them answered, the contest has no ballot."""
    same = getattr(v, 'same', 0)
    return not sum(v) or (getattr(v, 'seats', 0) > same and sum(v) <= same)


def compulsory(contest, *counts):
    if any(empty(v) for v in counts):
        raise NoBallot('no valid ballot: ' + contest)


def same_note(got, seats):
    """For the record of a contest: how many of its seats nobody was asked about because their two pictures are the
    same picture (`identical`), and `outcome: 'identical'` when that is every one of them: then nothing was voted
    on; and what its count does not speak for (silent). Empty when there is no such seat, so that the record of
    every other contest is what it was."""
    n = sum(1 for x in seats if (got.get(x[0]) or {}).get('identical'))
    return dict({} if not n else dict(identical=n, outcome='identical') if n == len(seats) else dict(identical=n), **silent(got, seats))


def silent(got, seats):
    """The seats of a contest that were asked, and asked again (lib.judged), and gave no valid answer: {} or {'silent':
    {seats, of, families, views}}. families: the kinds of session (lib.seat) of which nobody answered; views: the
    views (for a lighting: the shots) nobody answered about, the last field of a seat of seven. The count is made of
    the others and decides as before (compulsory refuses only an empty one); what it did not hear is written down."""
    none = [x for x in seats if x[0] in got and not isinstance(got[x[0]], dict)]
    if not none:
        return {}
    lost = lambda of: sorted({of(x) for x in none} - {of(x) for x in seats if isinstance(got.get(x[0]), dict)})
    return dict(silent=dict(seats=len(none), of=len(seats), families=lost(lambda x: lib.seat(x[4])),
                            views=lost(lambda x: x[6]) if all(len(x) == 7 for x in seats) else []))


def tell_silent(what, rec):
    """The log of a contest whose count does not hold every seat it asked."""
    q = rec.get('silent')
    if q:
        log(what, ': %d of %d seats gave no answer when asked twice, and the count is without them%s' % (q['seats'], q['of'], ''.join(
            '; NOT OBSERVED: %s %s' % (k, ', '.join(map(str, q[f]))) for k, f in (('no answer of', 'families'), ('no answer about', 'views')) if q[f])))


def said(ans):
    """What a judge wrote, for a record or a quote. A seat nobody was asked about wrote nothing: the text that
    lib.judged puts in its place is not a judge's remark."""
    return None if not isinstance(ans, dict) or ans.get('identical') else ans.get('reason')


# ---------------------------------------------------------------- a question that cannot change anything is not asked
def hand(seat, later=None):
    """Hand a seat (name, prompt, pictures, schema, model) to its judge now, or, with `later` (a list), keep it
    there until it turns out to be needed (spare.py). A seat whose two pictures are the same picture is never
    kept: nobody is asked about it either way (lib.judge), and its tie is among the answers from the start."""
    nm, prompt, pics, schema, model = seat[:5]
    if later is not None and lib._same(pics, schema) is None:
        later.append(tuple(seat[:5]))
    else:
        judge(nm, prompt, pics, schema, minutes=CFG['judge_min'], model=model)


def second_wave():
    """`judge_waves`: the second family's judges of a contest are asked only when a vote of theirs can still change it."""
    return bool(CFG.get('judge_waves')) and bool(CFG['fable'])


def second_family(key, model):
    return model == 'claude'


def moot(what, got, groups, decide):
    """Can no answer of the seats in `groups` change what `decide` makes of the answers? groups: [(seats that are
    counted alike, the questions of their form)], a seat with its flip at [5]; decide(answers by seat name) is the
    function the contest is decided with. Tried with every answer the seats could give (spare.py). A trial that
    cannot be made is no proof: then they are asked."""
    try:
        def trial(filled):
            return decide(dict(got, **{x[0]: a for (seats, _), row in zip(groups, filled) for x, a in zip(seats, row)}))
        return spare.settled(trial, [([x[5] for x in seats], qs) for seats, qs in groups], stops=(NoBallot,))
    except Exception as exc:
        log('whether the seats kept back in', what, 'can change it could not be tried: they are asked;', repr(exc)[:200])
        return False


def rest_of(got, later, contests):
    """The seats kept back (`later`) after the others have answered (`got`, which is added to). contests: [(what,
    groups, decide)] as moot() takes them. The seats of a contest that no answer of theirs can change are not
    asked; the others are handed out and waited for. Returns {what: seats not asked}."""
    need, spared = [], {}
    held = {x[0]: x for x in later}
    for what, groups, decide in contests:
        seats = [x for g, _ in groups for x in g if x[0] in held]
        if seats and moot(what, got, groups, decide):
            spared[what] = len(seats)
        else:
            need += [held[x[0]] for x in seats]
    for x in need:
        hand(x)
    if need:
        got.update(judged(need, minutes=CFG['judge_min']))
    if spared:
        log('seats spared, no answer of theirs could change the contest:', sum(spared.values()), 'in', sorted(spared),
            '; asked after the first votes:', len(need))
    return spared


def standings(names, ask, got, key='better'):
    """The winner among several candidates: most pairs won, then most votes, then the earlier in the list."""
    wins, votes, pairs = {n: 0.0 for n in names}, {n: 0 for n in names}, []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            mine = [x for x in ask if x[6] == a and x[7] == b]
            v = count([(got.get(x[0]), x[5]) for x in mine], key)
            compulsory('%s vs %s' % (a, b), v)
            votes[a] += v[0]
            votes[b] += v[1]
            wins[a] += 1 if v[0] > v[1] else .5 if v[0] == v[1] else 0
            wins[b] += 1 if v[1] > v[0] else .5 if v[0] == v[1] else 0
            pairs.append(dict(a=a, b=b, votes=v, **same_note(got, mine)))
    return sorted(names, key=lambda n: (-wins[n], -votes[n], names.index(n)))[0], dict(pairs=pairs, wins=wins, votes=votes)


# ---------------------------------------------------------------- the camera of each shot
def cam_tasks(look_tag, prefix='cam_'):
    """One preview of the set through each camera proposal, in the light of the first lighting proposal."""
    out = {}
    look = [(p, 'out/' + p.name) for p in (S / look_tag / 'work' / 'out').glob('look*.py') if compiles(p)] if look_tag else []
    for t in DPS:
        src = S / t / 'work' / 'out' / 'cams.py'
        if not (evidence.admit(S / t) and src.exists() and compiles(src)):
            log('camera proposal', t, 'left no usable cams.py')
            continue
        cmd = ('cd ~/work && blender -b --factory-startup -t 8 --python-exit-code 1 -P out/build.py -- %s--preview --width %d --samples 128%s > out/build.log 2>&1'
               % ('' if look else '--no-look ', min(1920, RX), TIME.keep()))
        out[t] = code_task(prefix + t, files_of(SET) + look + [(src, 'out/cams.py')], cmd, minutes=CFG['set_min'])
    return out


def cam_pick(names, mine, got):
    """The camera of one shot from the answers in hand: (the camera, the standings, why nobody was elected). Only a
    proposal that beat the lead's camera directly can replace it; a contest without a ballot keeps the lead's."""
    if len(names) < 2:
        return 'lead', None, None
    try:
        win, st = standings(names, mine, got)
    except NoBallot as exc:
        return 'lead', None, str(exc)
    over = [q['b'] for q in st['pairs'] if q['a'] == 'lead' and q['votes'][1] > q['votes'][0]]
    return (standings(over, mine, got)[0] if over else 'lead'), st, None


def cam_vote(shots, tasks, lead_out):
    """For each shot: the lead's camera and every proposal that built, compared blind pair by pair on the middle frame."""
    wait([d.name for d in tasks.values()])
    reps = {t: set_report(d, views=False)['rep'] for t, d in tasks.items()}
    TIME.proposals((s, out) for out in [lead_out] + [d / 'work/out' for t, d in tasks.items() if reps[t]] for s in shots)
    res, per, ask = dict(candidates=sorted(tasks), shots={}), {}, []
    later = [] if second_wave() else None
    for s in shots:
        sid = s['id']
        pl = sorted((lead_out / 'preview').glob('%s_f*.png' % sid))
        names, pics = ['lead'], {'lead': pl[:1]}
        for t in sorted(tasks):
            rp = reps[t]
            ok = (rp.get('look') or {}).get('ok', True) and (rp.get('cams') or {}).get('ok') and any(e.get('id') == sid and e.get('ok') for e in rp.get('shots', []))
            pp = sorted((tasks[t] / 'work' / 'out' / 'preview').glob('%s_f*.png' % sid))
            spoil = SIM.spoiled(rp, sid)              # a data-led scene: a proposal on which the lock would refuse this shot is no candidate
            if ok and pp and not spoil:
                names.append(t)
                pics[t] = pp[:1]
            else:
                log('camera proposal', t, 'has no usable frame of', sid, ':', (spoil or (rp.get('cams') or {}).get('error') or 'no picture')[-200:])
        per[sid] = names if pl else ['lead']
        if pl and len(names) > 1:
            ask += tournament('cj', sid, names, pics, jprompt('CAMJ.md', INTENT=s.get('intent', ''), SIZE=s['size']), 'better_schema.json',
                              codex=CFG['cam_judges'], later=later)
            for t in names[1:]:
                daily('3-cam-' + t, tasks[t] / 'work' / 'out' / 'preview', '%s_f*.png' % sid)
    kept = {x[0] for x in later or []}
    got = judged([x[:5] for x in ask if x[0] not in kept], minutes=CFG['judge_min'])
    mine = {s['id']: [x for x in ask if x[0].startswith('cj_%s_' % s['id'])] for s in shots}
    spared = rest_of(got, later, [(sid, [([x], ('better',)) for x in m if x[0] in kept],      # each pair is counted on its own
                                   lambda g, sid=sid, m=m: cam_pick(per[sid], m, g)[0]) for sid, m in mine.items()]) if later else {}
    chosen = {}
    for s in shots:
        sid, names = s['id'], per[s['id']]
        win, st, why = cam_pick(names, mine[sid], got)
        if why:
            log(why, 'retaining lead camera')
            chosen[sid] = 'lead'
            res['shots'][sid] = dict(candidates=names, winner=None, standings=None, why=why)
            continue
        if (CFG.get('test_cam') or {}).get(sid) in names:
            win = CFG['test_cam'][sid]
        chosen[sid] = win
        res['shots'][sid] = dict(candidates=names, winner=win, standings=st,
                                 reasons=[dict(a=x[6], b=x[7], model=x[4], flip=x[5], answer=got.get(x[0])) for x in mine[sid]],
                                 **({'spared': spared[sid]} if sid in spared else {}))
    return res, chosen, reps


def use_cams(chosen, reps):
    """Put the chosen proposals into the set as cams.py, and let the contract follow the chosen cameras."""
    won = sorted({t for t in chosen.values() if t != 'lead'})
    if not won:
        return []
    lines = ['"""The camera of each shot, as chosen by blind comparison among the proposals (written by the scheduler)."""',
             'import importlib', '', '', 'def apply():']
    for t in won:
        shutil.copyfile(S / t / 'work' / 'out' / 'cams.py', SET / ('cams_%s.py' % t))
        lines.append('    importlib.import_module("cams_%s").apply(%r)' % (t, sorted(sid for sid, w in chosen.items() if w == t)))
    (SET / 'cams.py').write_text('\n'.join(lines) + '\n')
    if not (RUN / 'contracts_lead.json').exists():    # the lead's contract is saved once: a restart must not save a changed one over it
        write_json(RUN / 'contracts_lead.json', read_json(HAND / 'contracts.json'))
    con = read_json(RUN / 'contracts_lead.json')
    notes = ['# The cameras', '', 'Each shot\'s camera was chosen by blind comparison among the lead\'s and the camera sessions\' proposals.', '']
    for sh in con['shots']:
        t = chosen.get(sh['id'])
        notes.append('- %s: %s' % (sh['id'], 'the lead\'s camera' if t in (None, 'lead') else 'proposal %s (module `cams_%s.py`)' % (t, t)))
        if t in (None, 'lead'):
            continue
        e = [x for x in reps[t].get('shots', []) if x.get('id') == sh['id']]
        path = (e[0].get('path') or []) if e else []
        if path:
            sh['camera_zone'] = [[round(min(q['location'][i] for q in path) - 1.0, 2) for i in range(3)],
                                 [round(max(q['location'][i] for q in path) + 1.0, 2) for i in range(3)]]
            sh['lens_mm'] = path[len(path) // 2]['lens']
        sh['camera_by'] = t
    for t in won:
        src = S / t / 'work' / 'out' / 'CAMNOTES.md'
        if src.exists():
            notes += ['', '## Notes of proposal %s' % t, '', src.read_text(errors='replace').strip()[:6000]]
    (SET / 'CAMERAS.md').write_text('\n'.join(notes) + '\n')
    write_json(HAND / 'contracts.json', con)
    write_json(SET / 'contracts.json', con)
    return won


def drop_cams(why):
    log('the chosen cameras are dropped:', why)
    for q in list(SET.glob('cams*.py')) + [SET / 'CAMERAS.md']:
        if q.exists():
            os.rename(q, RUN / ('rejected_' + q.name))
    con = read_json(RUN / 'contracts_lead.json')
    if con:
        write_json(HAND / 'contracts.json', con)
        write_json(SET / 'contracts.json', con)


# ---------------------------------------------------------------- stage 3: the set is checked, the lighting chosen
def look_pick(a, b, rows):
    """Which of two lightings goes on, from (answer, flip) of every seat: the second only with more votes."""
    v = count(rows, 'better')
    compulsory('lighting', v)
    return b if v[1] > v[0] else a


def stage_look():
    reset_set('3-look')
    SIM.hold('3-look')
    aside(animatic.collect, RUN, [HAND, SET], '3-look', CFG, log=log)
    shots = read_json(HAND / 'contracts.json')['shots']
    cands = [tag for tag, _ in LOOKS if evidence.admit(S / tag) and compiles(S / tag / 'work' / 'out' / 'look.py')]
    ctasks = cam_tasks(cands[0] if cands else None) if DPS else {}

    def run(prefix):
        dirs = {}
        for tag in cands:
            out = S / tag / 'work' / 'out'
            dirs[tag] = set_task(prefix + tag, extra=[(p, 'out/' + p.name) for p in out.glob('look*.py') if compiles(p)])
        if not cands:
            dirs['none'] = set_task(prefix + 'none', look=False)
        wait([prefix + t for t in dirs])
        return dirs, {t: set_report(d) for t, d in dirs.items()}
    def healthy(reps):                              # the first report whose bare set built: one failed task is no veto
        for t in sorted(reps):
            if reps[t]['rep'] and (reps[t]['rep'].get('look') or {}).get('ok', True):
                return reps[t]
        return None
    dirs, reps = run('set_')
    first = healthy(reps)
    if first is None and cands:                     # no report at all with a lighting: does the set build without one?
        bd = set_task('set_bare', look=False)
        wait(['set_bare'])
        bare = set_report(bd)
        if bare['rep'].get('base', {}).get('ok'):
            first = bare
            log('no lighting candidate gave a set report: the bare set builds, going on without their previews')
    if first is None:
        raise RuntimeError('the set does not build: see %s' % failure.build_log(reps[sorted(reps)[0]]['out']))      # the log of the attempt that failed
    redo = False
    for e in first['rep'].get('packages', []):
        if e.get('status') != 'loaded':
            lid = e['id'].lower()
            for p in mods_of(RUN / 'set_builders', lid):
                if not (SET / p.name).exists() or p.read_bytes() != (SET / p.name).read_bytes():
                    shutil.copyfile(p, SET / p.name)
                    redo = True
            log('package', e['id'], 'does not load:', 'back to the builder\'s version' if redo else 'it stays a stand-in')
    if first['rep'].get('finish') and not first['rep']['finish'].get('ok'):
        for p in SET.glob('finish*.py'):
            os.rename(p, RUN / ('rejected_' + p.name))
        redo = True
        log('finish.py fails: dropped')
    if redo:
        dirs, reps = run('set2_')
        first = healthy(reps)
        if not first or not (first['rep'].get('finish') or {}).get('ok', True):
            raise RuntimeError('no complete repaired set')
        if ctasks:
            ctasks = cam_tasks(cands[0] if cands else None, 'cam2_')
    valid = []
    for tag in cands:
        r = reps[tag]
        pics = sorted((r['out'] / 'preview').glob('*_f*.png'))
        if r['rep'].get('look') and r['rep']['look'].get('ok') and len(pics) >= len(shots):
            valid.append(tag)
            daily('3-look-' + tag, r['out'] / 'preview')
        else:
            log('lighting', tag, 'is not usable:', (r['rep'].get('look') or {}).get('error', 'no pictures')[-300:])
    res = dict(candidates=cands, valid=valid, votes=None, items=[])
    if len(valid) == 2:
        a, b = valid
        TIME.proposals((s, reps[t]['out']) for t in valid for s in shots)
        prompt, ask = jprompt('LOOK.md'), []
        models = ['codex'] * CFG['look_judges'] + (['claude'] if CFG['fable'] else [])
        later = [] if second_wave() else None
        for si, s in enumerate(shots):
            pa = sorted((reps[a]['out'] / 'preview').glob('%s_f*.png' % s['id']))
            pb = sorted((reps[b]['out'] / 'preview').glob('%s_f*.png' % s['id']))
            if not pa or not pb:
                continue
            for j, model in enumerate(models):
                flip = (si + j) % 2 == 1
                left, right = (pb[0], pa[0]) if flip else (pa[0], pb[0])
                nm = 'lj_%s_%d' % (s['id'], j)
                pics = [(left, 'LEFT.png'), (right, 'RIGHT.png')]
                question, pics = TIME.early(s['id'], pics, prompt)
                hand((nm, question, pics, 'better_schema.json', model), later if later is not None and second_family(None, model) else None)
                ask.append((nm, question, pics, 'better_schema.json', model, flip, s['id']))
        kept = {x[0] for x in later or []}
        got = judged([x[:5] for x in ask if x[0] not in kept], minutes=CFG['judge_min'])
        spared = rest_of(got, later, [('lighting', [([x for x in ask if x[0] in kept], ('better',))],      # one count over all shots
                                       lambda g: look_pick(a, b, [(g.get(x[0]), x[5]) for x in ask]))]) if later else {}
        items = []
        for nm, _, _, _, model, flip, sid in ask:
            ans = got.get(nm) or {}
            items.append((ans.get('better'), flip))
            res['items'].append(dict(judge=nm, model=model, shot=sid, flip=flip, answer=ans))
        v = count([(got.get(x[0]), x[5]) for x in ask], 'better')
        res['votes'] = {a: v[0], b: v[1], 'tie': v[2], 'no_answer': sum(1 for i in items if not i[0]) - sum(spared.values())}
        res.update(same_note(got, ask))             # the two lightings gave the same pictures: the first stays
        tell_silent('lighting', res)
        res.update({'spared': spared['lighting']} if spared else {})
        winner = look_pick(a, b, [(got.get(x[0]), x[5]) for x in ask])
    else:
        winner = valid[0] if valid else None
    res['winner'] = winner
    if winner:
        out = S / winner / 'work' / 'out'
        for p in out.glob('look*.py'):
            if compiles(p):
                shutil.copyfile(p, SET / p.name)
        if (out / 'LOOK.md').exists():
            shutil.copyfile(out / 'LOOK.md', SET / 'LOOK.md')
        else:
            (SET / 'LOOK.md').write_text('The lighting session wrote no notes.\n')
    else:
        (SET / 'LOOK.md').write_text('No lighting proposal was usable: the scene has only the placeholder light. Light the shot yourself.\n')
    use = reps[winner] if winner else first
    if ctasks and (not cands or cands[0] in valid):  # the camera of each shot, then the set once more through the chosen cameras
        res['cams'], chosen, creps = cam_vote(shots, ctasks, reps[cands[0]]['out'] if cands else first['out'])
        won = use_cams(chosen, creps)
        log('cameras:', chosen)
        if won:
            fd = set_task('setf')
            wait(['setf'])
            fr = set_report(fd)
            bad = [e.get('id') for e in fr['rep'].get('shots', []) if not e.get('ok')]
            seen = {e.get('id') for e in fr['rep'].get('shots', []) if isinstance(e, dict) and e.get('ok')}
            bad += [x['id'] for x in shots if x['id'] not in seen or not isinstance((fr['views'] or {}).get(x['id']), dict)]
            spoil = SIM.spoiled(fr['rep'])            # a data-led scene: cameras with which the lock would refuse a shot do not stay
            if all((fr['rep'].get(k) or {}).get('ok', True) for k in ('look','finish')) and fr['rep'].get('base', {}).get('ok') and (fr['rep'].get('cams') or {}).get('ok') and not bad and fr['views'] and not spoil:
                use = fr
            else:
                drop_cams((spoil or (fr['rep'].get('cams') or {}).get('error') or 'shots without a camera: %s' % bad)[-300:])
                res['cams']['dropped'] = True
    COMPOSE.look(shots, res, reps[winner] if winner else first, use)
    keep_views(use['out'], RUN / 'views1')
    daily('2-set', use['out'] / 'views', '*_small.jpg')
    shutil.copytree(SET, RUN / 'set_r1', dirs_exist_ok=True)
    log('set:', use['loaded'], 'totals', use['rep'].get('totals'), '; lighting: valid', valid, 'votes', res['votes'], 'winner', winner)
    res.update(view_task=use['out'].parents[1].name, loaded=use['loaded'], totals=use['rep'].get('totals'), setstats=use['stats'], build_s=use['build_s'],
               pieces={pid: pieces(use['views'], pid) for pid in use['loaded']})
    res.update(REAL.look(use))                      # the set views beside real photographs: begun here, waited for nowhere ({} when off)
    return res


# ---------------------------------------------------------------- material and motion passes over the whole set
LAYER_KEY = dict(surface='more_real', motion='more_alive')


def layer_files(tag, kind):
    if not evidence.admit(S / tag):
        return []
    out = S / tag / 'work' / 'out'
    return [(p, 'out/' + p.name) for p in sorted(out.glob(kind + '*.py')) if compiles(p)]


def layer_tasks(layers, r2files):
    """The round-2 set once more with each pass on top: views for a material pass, strips of three frames for a
    motion pass, and strips of the set without any pass when there is a motion pass to compare with."""
    out = {}
    for tag, (kind, _) in sorted(layers.items()):
        lf = layer_files(tag, kind)
        if not any(rel == 'out/%s.py' % kind for _, rel in lf):
            log('layer session', tag, 'left no usable %s.py' % kind)
            continue
        out[tag] = set_task('ly_' + tag, extra=list(r2files) + lf, views=kind == 'surface', strips=kind == 'motion')
    if any(layers[t][0] == 'motion' for t in out):
        out['none'] = set_task('ly_none', extra=list(r2files), views=False, strips=True)
    return out


def layer_vote(shots, layers, ltasks, base, lrecs):
    """Each pass against the set without it (and against the other passes), blind, pair by pair. A pass is used
    only if it wins its own question against the set without it and does not lose on "better"."""
    res, ask, per = {}, [], {}
    for kind in ('surface', 'motion'):
        tags = [t for t in sorted(ltasks) if t != 'none' and layers[t][0] == kind]
        if not [t for t in layers if layers[t][0] == kind]:
            continue
        names, pics, info = ['none'], {'none': []}, {}
        reps = {t: set_report(ltasks[t], views=kind == 'surface', strips=kind == 'motion') for t in tags}
        for t in tags:
            lr = reps[t]['rep'].get(kind) or {}
            info[t] = dict(model=layers[t][1], rc=(lrecs.get(t) or {}).get('rc'), ok=bool(lr.get('ok')), seconds=lr.get('seconds'),
                           added=lr.get('added'), error=(lr.get('error') or '')[-600:] or None)
            if info[t]['ok'] and SIM.on():
                fault = SIM.spoiled(reps[t]['rep'])
                if fault:
                    info[t].update(ok=False, error=fault, why=fault)
        if kind == 'surface':
            want = []                                 # (shot, file) : the whole frame and the crops of its two largest packages
            for s in shots:
                v = base['views'].get(s['id']) or {}
                pk = sorted(((e.get('pixel_share', 0), pid) for pid, e in (v.get('packages') or {}).items() if e.get('crops')), reverse=True)
                want += [(s['id'], s['id'] + '_small.jpg')] + [(s['id'], e['crops'][0]['file']) for _, pid in pk[:2]
                                                               for e in [v['packages'][pid]]]
            whole = all((base['out'] / 'views' / (s['id'] + '_small.jpg')).is_file() for s in shots)
            want = [(sid, f) for sid, f in want if (base['out'] / 'views' / f).is_file()] if whole else []
            if not whole:                           # no complete picture of the set without a pass: nothing to compare with
                log('surface pass: the views of the set without a pass are not complete; no pass is used')
            ok = [t for t in tags if want and info[t]['ok'] and all((reps[t]['out'] / 'views' / f).is_file() for _, f in want)]
            for t in tags:
                if t not in ok and not info[t].get('why'):
                    info[t]['why'] = 'the pass failed on the round-2 set' if not info[t]['ok'] else 'its pictures are not complete'
            names += ok
            pics = {t: [reps[t]['out'] / 'views' / f for _, f in want] for t in ok}
            pics['none'] = [base['out'] / 'views' / f for _, f in want]
            if ok and want:
                TIME.proposals((s, pics[t][0].parent.parent) for t in names for s in shots)
                def surface_prompt(i,left,right):
                    return jprompt('SURFJ.md', VIEW=set_view(want[i][0],left,right))
                mine = tournament('sj', 'set', names, pics, surface_prompt, 'lookv_schema.json', codex=CFG['layer_judges'], views=want)
                ask += mine
                per[kind] = (names, mine, info)
                for t in ok:
                    daily('4-surface-' + t, reps[t]['out'] / 'views', '*_small.jpg')
            else:
                per[kind] = (['none'], [], info)
        else:
            nd = ltasks.get('none')
            if nd and not set_report(nd, views=False, strips=True)['rep']:
                nd = None
            mine, ok = [], []
            for t in tags:
                sd = ltasks[t] / 'work' / 'out' / 'strips'
                js = [read_json(sd / (s['id'] + '.json'), {}) for s in shots]
                checked = all(isinstance(j, dict) and isinstance(j.get('python_drivers'), int) for j in js)
                js = [j if isinstance(j, dict) else {} for j in js]
                info[t].update(python_drivers=sum(int(j.get('python_drivers') or 0) for j in js),
                               change=[j.get('change_share') for j in js], animated=max([j.get('animated_objects', 0) for j in js] or [0]))
                if not info[t]['ok']:
                    info[t].setdefault('why', 'the pass failed on the round-2 set')
                elif info[t]['python_drivers']:
                    info[t]['why'] = 'it needs Python at render time'
                elif not checked:
                    info[t]['why'] = 'the check of its strips did not complete'
                elif not nd or not all((sd / (s['id'] + '.jpg')).exists() and (nd / 'work' / 'out' / 'strips' / (s['id'] + '.jpg')).exists() for s in shots):
                    info[t]['why'] = 'its strips are not complete'
                else:
                    ok.append(t)
            names += ok
            if ok:
                TIME.proposals((s, ltasks[t] / 'work/out') for t in names for s in shots)
                info['none'] = dict(change=[read_json(nd / 'work' / 'out' / 'strips' / (s['id'] + '.json'), {}).get('change_share') for s in shots])
                for s in shots:
                    pp = {t: [(nd if t == 'none' else ltasks[t]) / 'work' / 'out' / 'strips' / (s['id'] + '.jpg')] for t in names}
                    mine += tournament('mv', s['id'], names, pp, jprompt('MOTIONL.md', INTENT=s.get('intent', ''), SIZE=s['size'],
                                       DURATION=duration(s['frames']), SAMPLES=sample_text([1,(1+s['frames'])//2,s['frames']])),
                                       'motionl_schema.json', codex=CFG['layer_judges'])
                for t in names:
                    daily('4-motion-' + t, (nd if t == 'none' else ltasks[t]) / 'work' / 'out' / 'strips', '*.jpg')
            ask += mine
            per[kind] = (names, mine, info)
    got = judged([x[:5] for x in ask], minutes=CFG['judge_min']) if ask else {}
    for kind, (names, mine, info) in per.items():
        key, best, table = LAYER_KEY[kind], None, {}
        for t in names[1:]:
            own = [x for x in mine if x[6] == 'none' and x[7] == t      # only answers that give both questions count
                   and all((got.get(x[0]) or {}).get(q) in ('L', 'R', 'tie') for q in ('better', key))]
            vb = votes_for([((got.get(x[0]) or {}).get('better'), x[5]) for x in own if (got.get(x[0]) or {}).get('better')])
            vk = votes_for([((got.get(x[0]) or {}).get(key), x[5]) for x in own if (got.get(x[0]) or {}).get(key)])
            score = (vk[1] - vk[0]) + (vb[1] - vb[0])
            table[t] = dict(better=dict(without=vb[0], with_pass=vb[1], tie=vb[2]), **{key: dict(without=vk[0], with_pass=vk[1], tie=vk[2])},
                            passes=vk[1] > vk[0] and vb[1] >= vb[0], score=score, **same_note(got, own))
        good = [t for t in names[1:] if table[t]['passes']]
        if len(good) > 1:                           # several beat the set without a pass: the direct comparison decides
            try:
                best, st = standings(good, [x for x in mine if x[6] in good and x[7] in good], got)
            except NoBallot as exc:
                log(exc, 'retaining set')
        elif good:
            best = good[0]
        forced = (CFG.get('test_layer') or {}).get(kind)
        if best and forced in table and sum(table[forced]['better'].values()):
            best = forced
        res[kind] = dict(candidates=names[1:], sessions=info, votes=table, winner=best,
                         reasons=[dict(a=x[6], b=x[7], model=x[4], flip=x[5], answer=got.get(x[0])) for x in mine][:120])
        for t in info:
            for nm in ('SURFNOTES.md', 'MOTIONNOTES.md'):
                src = S / t / 'work' / 'out' / nm
                if t != 'none' and src.exists():
                    shutil.copyfile(src, RUN / 'reports' / ('%s_%s' % (t, nm)))
        if best:
            for q, _ in layer_files(best, kind):
                shutil.copyfile(q, SET / q.name)
                copy_into(q, LIVE2 / q.name)
            note = RUN / 'reports' / ('%s_%s' % (best, 'SURFNOTES.md' if kind == 'surface' else 'MOTIONNOTES.md'))
            with open(SET / 'LAYERS.md', 'a') as f:
                f.write('# The %s pass over the whole set (`%s.py`, session %s)\n\nIt was chosen by blind comparison against the set without '
                        'it. `build.py` applies it after the packages; `--no-%s` switches it off.\n\n%s\n\n'
                        % ('material' if kind == 'surface' else 'motion', kind, best, kind,
                           note.read_text(errors='replace').strip()[:5000] if note.exists() else '(the session left no notes)'))
        log('%s pass:' % kind, {t: (v['passes'], v['better'], v[key]) for t, v in table.items()}, 'used:', best,
            '; not compared:', {t: i.get('why') for t, i in info.items() if i.get('why')})
    return res


def drop_layers(table, why):
    """Take the passes that won out of the set again: the set with them could not be verified."""
    for kind, r in table.items():
        if not r.get('winner'):
            continue
        for folder in (SET, LIVE2):
            for q in sorted(folder.glob(kind + '*.py')):
                os.replace(q, RUN / ('rejected_layer_%s%s' % ('' if folder == SET else 'live_', q.name)))
        log('the %s pass %s is left out:' % (kind, r['winner']), why)
        r.update(winner=None, dropped=r['winner'], why_dropped=why)
    if (SET / 'LAYERS.md').exists():
        os.replace(SET / 'LAYERS.md', RUN / 'rejected_LAYERS.md')


# ---------------------------------------------------------------- stage 4: round 2 and the shots
def lock_files(sid, modules, folder=None):
    files = files_of(folder or SET) + [(p, 'out/' + p.name) for p in modules]
    if owner.on(CFG) or REVISE.on():
        files = owner.project(files, read_json((folder or SET) / 'regions.json') or [], sid)
    return files


def lock(name, sid, modules, size, against=None, folder=None, **kw):
    """Build the shot with these shot modules, save it, time it alone on a GPU, render the proofs and check the contract."""
    files = lock_files(sid, modules, folder)
    if REVISE.on():
        files = REVISE.files_for(name, files)       # a revision that gives its shot another length is built with the contract that says so
    cmd = ('cd ~/work && blender -b --factory-startup -t 8 --python-exit-code 1 -P out/build.py -- --shot %s --save > out/build.log 2>&1 && '
           'blender -b --disable-autoexec out/scene_%s.blend -t 8 --python-exit-code 1 -P ~/kit/shotcheck.py -- %s %s %d %d %s >> out/build.log 2>&1'
           % (sid, sid.lower(), sid, CFG['budget'][size], RX, RY, size + (' --owner' if owner.on(CFG) else '')))
    # timing renders, one full frame at the budget, four reduced proofs, the build and the id passes
    minutes = max(CFG['lock_min'], (3 * CFG['budget'][size] + 480) / 60.0)
    cmd, minutes = take.lock(cmd, minutes, sid, nframes(sid, name), CFG['budget'][size], CFG, HAND)      # a long take: then its reel, and the time for it
    opts = flow.task(KITX, sid, log) if CFG.get('lock_queue') else {}
    if opts and against and cmd.endswith(take.reel_command(sid, CFG)):
        opts.update(against=against, review=dict(reel=CFG['reel_min'], look=CFG.get('closure_wait_min', 10) if CLOSURE.mode() == 'act' else 0))
    return code_task('lock_' + name, files, cmd, minutes=minutes, excl=True, **opts, **kw)


def author(name, sid):
    session = S / ('solo' if CFG['mode'] == 'solo' else name)
    main = 'shot_%s.py' % sid.lower()
    def delivered(out):
        if CFG['mode'] == 'solo' and CFG.get('solo_role') == 'GRAPHIC.md' and not (out / main).exists():
            return compiles(out / 'base.py')
        return compiles(out / main)
    return evidence.admit(session, delivered)


def proof_id(out):
    return lib.fingerprint({p.name: evidence.digest(p) for p in (Path(out) / 'check').iterdir()
                            if p.is_file() and p.suffix.lower() in lib.release.PROOF_TYPES})      # a sidecar is no proof


def locked(name, sid, source=None):
    """The lock of one version of a shot, as evidence. source: a folder with the shot's modules that stands in for an
    author's session: the delivered version of a scene that this run continues, which revise.py passes only while
    the modules are the ones the adoption record lists (adopt.modules)."""
    out = S / ('lock_' + name) / 'work' / 'out'
    pair = None
    writer = owner.source(name, sid)
    if source is not None or author(writer, sid):
        src = Path(source) if source is not None else S / ('solo' if CFG['mode'] == 'solo' else writer) / 'work/out'
        modules = {p.name:p.read_bytes() for p in shot_files(src, sid) if compiles(p)}
        staged = {p.name:p.read_bytes() for p in shot_files(out, sid)}
        need_module = 'shot_%s.py' % sid.lower() in modules
        if staged == modules and (need_module or (src / 'base.py').read_bytes() == (out / 'base.py').read_bytes()):
            pair = evidence.admit(out.parents[1], lambda folder: evidence.lock(folder, sid, nframes(sid, name), RX, RY, need_module))
    rep, chk = pair or ({}, None)
    cam = (chk or {}).get('camera_kind') or {}
    if cam and not cam.get('layer') and (not lookfarm.on(CFG) or CFG.get('film_look_camera') == 'off'):
        log('no exposure layer or post-farm camera for', name)
        pair = None
    blend = out / ('scene_%s.blend' % sid.lower())
    e = dict(name=name, valid=bool(pair), blend=str(blend), check=chk, dir=str(out), frames=nframes(sid, name))
    if pair:
        e['proof'] = proof_id(out)
        take.note(e, out)                           # a long take: its admitted reel in short, for the judges' texts
    if not pair:
        e['why'] = 'lock task or proof verification failed'
        if CFG.get('lock_queue'):
            e['why'] = flow.refusal(RUN, sid, name) or e['why']
    COMPOSE.eligible(e, sid)
    SIM.eligible(e, chk)                            # a data-led scene: a lock whose data rules failed is no candidate
    MEDIUM.eligible(e, sid)
    e['layers'] = {k: bool(rep[k].get('ok')) for k in ('surface', 'motion') if isinstance(rep.get(k), dict)}
    for k, ok in e['layers'].items():
        if not ok:
            log('in', name, 'the %s pass failed:' % k, str(rep[k].get('error') or '')[-300:])
    e.update(editsafe.lock_row(e, sid, HAND / 'contracts.json', CFG, RUN, checked=source is None))     # a version that states other readings than its contract is no candidate ({} without `shot_readings`)
    return e


def shot_files(folder, sid):
    """The module of a shot and its helper modules in a folder (S1 does not take S10's)."""
    stem = 'shot_' + sid.lower()
    return [p for p in sorted(Path(folder).glob(stem + '*.py')) if p.name == stem + '.py' or p.name.startswith(stem + '_')]


def shot_modules(name, sid):
    out = S / owner.source(name, sid) / 'work' / 'out'
    return [p for p in shot_files(out, sid) if compiles(p)]


VIEWS = [('f1', 'frame'), ('f2', 'frame'), ('f3', 'frame'), ('cc', 'crop'), ('cs', 'crop'), ('cl', 'crop'), ('cr', 'crop'), ('cb', 'crop')]


def nframes(sid, name=None):
    """The length of a shot in frames, as its contract says. name: a version of the shot; in a scene that is
    continued a revision may have a length of its own (a note's line `frames`), and the delivered version keeps the
    delivered one whatever the contract says by then (revise.py)."""
    if name is not None and REVISE.on():
        n = REVISE.length(name, sid)
        if n:
            return n
    for sh in read_json(HAND / 'contracts.json', {}).get('shots', []):
        if sh['id'] == sid:
            return int(sh['frames'])
    return int(CFG['frames'])


def view_file(out, key, n=None):
    n = n or CFG['frames']
    if key in take.VIEW:                             # a long take: the sheet of its reel, alone or under its middle still
        return Path(out) / 'check' / take.VIEW[key]
    if key == 'motion':                              # the motion view of a burst (kit/burst.py), asked for by revise.py only
        return Path(out) / 'check' / 'motion.png'
    if re.fullmatch(r'q\d+', key):                   # one of the lock's two small frames between the stills, as a still of its own (revise.py)
        return Path(out) / 'check' / ('small_f%03d.png' % int(key[1:]))
    name = {'f1': 'proof_f001.png', 'f2': 'mid_small.jpg', 'f3': 'proof_f%03d.png' % n, 'strip': 'strip.png'}.get(key) or 'crop_%s.png' % key[1]
    return Path(out) / 'check' / name


def duration(n):
    return '%d frames at 24 fps (%g seconds)' % (n, n / 24)


def sample_text(frames):
    return ', '.join(map(str, frames))


def frame_text(n, key):
    frame, w, h = {'f1': (1,RX//2,RY//2), 'f2': ((1+n)//2,RX,RY), 'f3': (n,RX//2,RY//2)}[key]
    return 'frame %d rendered at %d x %d and supplied %d pixels wide' % (frame,w,h,min(1600,w) if key=='f2' else w)


def strip_text(n, frames):
    return 'The shot runs for %s. The strip shows frames %s in row order.' % (duration(n),sample_text(frames))


def crop_text(n, left, right):
    return ('Each picture is a %d x %d crop at 1:1 from frame %d of a %d x %d render. '
            'The top left corners in pixels are LEFT (%d, %d) and RIGHT (%d, %d).'
            % (left[2]-left[0],left[3]-left[1],(1+n)//2,RX,RY,*left[:2],*right[:2]))


def set_view(sid, left, right):
    n = nframes(sid)
    if left.suffix == '.jpg':
        return 'Both show ' + frame_text(n,'f2') + '.'
    def box(p):
        v = read_json(p.parent / (sid + '.json'))
        return next(c['box'] for pkg in v['packages'].values() for c in pkg['crops'] if c['file'] == p.name)
    return crop_text(n,box(left),box(right))


def stills_sharp(check):
    """Does this lock say that its stills were rendered without the motion blur its file carries?"""
    return ((check or {}).get('shutter') or {}).get('proofs') == 'off'


def blur_note(left, right):
    """What a judge of the lock's stills is told about motion blur, from the records of the two locks: the stills
    have none (they are judged for detail), the film has it. Nothing where no file carries any."""
    a, b = stills_sharp(left.get('check')), stills_sharp(right.get('check'))
    if a and b:
        return ' The pictures are rendered without motion blur; the film will have it.'
    if a or b:
        return ' The pictures are rendered without motion blur; in the film %s will have it and %s will not.' % (('LEFT', 'RIGHT') if a else ('RIGHT', 'LEFT'))
    return ''


def lock_view(n, key, left, right):
    nl, nr = int(left.get('frames') or n), int(right.get('frames') or n)
    if key in take.VIEW:
        return take.view_text(key, left, right, RX, RY)
    if key == 'motion':
        return revise.motion_text(n, left['motion'], right['motion'], RX, RY)
    if nl != nr and key in ('f1', 'f2', 'f3', 'strip'):      # two versions of different length (a revision that changes the length of its shot)
        if key == 'strip':
            if left.get('reel') or right.get('reel'):
                return ('Read each strip in row order. LEFT runs for %s and shows frames %s. RIGHT runs for %s and shows frames %s.' %
                        (duration(nl), sample_text(left['check']['proofs']['strip.png']['frames']),
                         duration(nr), sample_text(right['check']['proofs']['strip.png']['frames']))) + blur_note(left, right)
            return ('The two versions of the shot differ in length: LEFT runs for %s, RIGHT for %s. Each strip shows four frames spread evenly over its '
                    'own version, in row order: LEFT frames %s, RIGHT frames %s.' % (
                        duration(nl), duration(nr), sample_text(left['check']['proofs']['strip.png']['frames']),
                        sample_text(right['check']['proofs']['strip.png']['frames']))) + blur_note(left, right)
        at = lambda m: {'f1': 1, 'f2': (1 + m) // 2, 'f3': m}[key]
        w, h = (RX, RY) if key == 'f2' else (RX // 2, RY // 2)
        return ('The two versions of the shot differ in length: LEFT is %d frames long, RIGHT %d. Each picture is the %s of its own version (LEFT frame %d, '
                'RIGHT frame %d), rendered at %d x %d and supplied %d pixels wide.' % (
                    nl, nr, {'f1': 'first frame', 'f2': 'middle frame', 'f3': 'last frame'}[key], at(nl), at(nr), w, h,
                    min(1600, w) if key == 'f2' else w)) + blur_note(left, right)
    if re.fullmatch(r'q\d+', key):
        return 'Both show frame %d of the %d of the shot, rendered at %d x %d.' % (int(key[1:]), n, RX // 4, RY // 4) + blur_note(left, right)
    if key in ('f1','f2','f3'):
        return 'Both show ' + frame_text(n,key) + '.' + blur_note(left, right)
    if key == 'strip':
        return strip_text(n, left['check']['proofs']['strip.png']['frames']) + blur_note(left, right)
    name = 'crop_%s.png' % key[1]
    return crop_text(n, left['check']['proofs'][name]['box'], right['check']['proofs'][name]['box']) + blur_note(left, right)


def compare(tag, sid, first, second, keys, template, schema, codex=2, later=None, hold=None, **text):
    """Blind comparison of two locked versions on the given views. Each view goes to `codex` Codex judges with the
    sides swapped between them and, when Claude takes part, to one Claude judge. Returns every seat: (judge,
    prompt, pictures, schema, model, flip, view). later, hold: the seats for which hold(view, model) is true are
    put into the list `later` instead of being handed out (hand). text: more names the template is filled with."""
    TIME.ready([(sid, first), (sid, second)])
    ask, n = [], nframes(sid)
    models = ['codex'] * codex + (['claude'] if CFG['fable'] else [])
    for vi, key in enumerate(keys):
        vk = take.view_key(tag, key, first, second)     # two long takes: the sheet of the reel for the strip; the pair judges get it under the middle still
        pa, pb = view_file(first['dir'], vk, first.get('frames') or n), view_file(second['dir'], vk, second.get('frames') or n)
        if not (pa.exists() and pb.exists()):
            raise Refused('lost comparison evidence ' + sid + ' ' + key)
        for j, model in enumerate(models):
            flip = (vi + j) % 2 == 1
            left, right = (pb, pa) if flip else (pa, pb)
            prompt = jprompt(take.template(template, vk), VIEW=lock_view(n,vk,second if flip else first,first if flip else second), **text)
            nm = '%s_%s_%s_%d' % (tag, sid, key, j)
            pics = [(left, 'LEFT' + left.suffix), (right, 'RIGHT' + right.suffix)]
            prompt, pics = TIME.pair(prompt, pics, first, second, flip)
            hand((nm, prompt, pics, schema, model), later if later is not None and hold(key, model) else None)
            ask.append((nm, prompt, pics, schema, model, flip, key))
    return ask


def views_text(pid, shots, vj):
    lines, visible = [], False
    for s in shots:
        e = ((vj.get(s['id']) or {}).get('packages') or {}).get(pid)
        if not (e or {}).get('crops') and (e or {}).get('clear_share', 0) >= .001:     # seen from the share that must_see asks for
            visible = True
            lines.append('- %s (%s shot): the camera looks through your clear things over %.1f %% of the frame (the count of surfaces '
                         'passes through them, so there are no crops of them). Whole frame: `views/%s_small.jpg`.'
                         % (s['id'], s['size'], 100 * e['clear_share'], s['id']))
            continue
        if not e or not e.get('crops'):
            lines.append('- %s (%s shot): not visible, or too small to matter (%.2f %% of the frame). Whole frame: `views/%s_small.jpg`.'
                         % (s['id'], s['size'], 100 * (e or {}).get('pixel_share', 0), s['id']))
            continue
        visible = True
        lines.append('- %s (%s shot): your package covers %.1f %% of the frame, with %d visible pieces of 64 px or more. Whole frame: '
                     '`views/%s_small.jpg`; crops at 1:1: %s.' % (s['id'], s['size'], 100 * e['pixel_share'], e['pieces_ge_64px'], s['id'],
                                                                 ', '.join('`views/%s`' % c['file'] for c in e['crops'])))
    lines.extend(surfaceview.notes(pid, vj, CFG))
    return '\n'.join(lines), visible


def write_notes(shots):
    """Turn the answers of the critics that have arrived into notes/<ID>.md, once per critic."""
    NOTES.mkdir(exist_ok=True)
    for s in shots:
        nm = 'crit_' + s['id']
        mark = NOTES / ('.done_' + s['id'])
        if mark.exists() or not (Q / 'done' / (nm + '.json')).exists():
            continue
        mark.write_text(str(time.time()))
        ans = answer(nm)
        if not isinstance(ans, dict) or not ans:
            continue
        notes = [n for n in (ans.get('notes') if isinstance(ans.get('notes'), list) else []) if isinstance(n, dict)]
        for n in notes:
            n['problems'] = n.get('problems') if isinstance(n.get('problems'), list) else []
            n['do'] = n.get('do') if isinstance(n.get('do'), list) else []
            pid = re.sub(r'[^A-Z0-9]', '', str(n.get('package', '')).upper())
            if not pid:
                continue
            heading = 'What the viewer needs to see, in the same order' if CFG.get('outcome_notes') else 'Do, in this order:'
            text = ('## From a reviewer who looked at shot %s (%s) at full size\n\nFirst impression of the frame: %s. %s\n\nProblems in your package:\n%s\n\n'
                    '%s\n%s\n\n' % (s['id'], s['size'], ans.get('first_impression', '?'), ans.get('why', ''),
                                                  bullets([str(x) for x in n.get('problems') or []], '- none named'), heading,
                                                  '\n'.join('%d. %s' % (i + 1, x) for i, x in enumerate(n.get('do') or [])) or '- nothing named'))
            p = NOTES / (pid + '.md')
            tmp = NOTES / ('.%s.tmp' % pid)
            tmp.write_text((p.read_text() if p.exists() else '') + text)
            os.replace(tmp, p)
        log('reviewer of', s['id'], ': first impression', ans.get('first_impression'), '; notes for', [n.get('package') for n in notes])


def decide(a, b, its, motion, motion_seats=None):
    """Which of two versions of a shot goes on. its: (answer, flip, key, kind) of every seat. The density gate first:
    a version that wins both 'more things' and 'finer detail' with the gate's share of all votes is chosen; otherwise
    the better frame (whole frames first), then the livelier strip, then the fewer failed rule checks. motion: the
    (answer, flip) of the strip judges that answered; motion_seats: (seats, of them not asked: the same strip twice)."""
    v = {}
    for q in ('better_frame', 'more_things', 'finer_detail'):
        v[q] = count([(x, f) for x, f, _, _ in its], q)
        v[q + '_frames'] = count([(x, f) for x, f, _, kind in its if kind == 'frame'], q)
    v['more_alive'] = Count(votes_for(motion))
    v['more_alive'].seats, v['more_alive'].same = motion_seats or (len(motion), 0)
    compulsory('shot comparison', v['better_frame_frames'], v['more_things'], v['finer_detail'])
    if CFG['motion_judges'] or CFG['fable']:
        compulsory('shot motion', v['more_alive'])

    win = TIME.prefer(a, b)
    if win:
        return win, 'all phases passed against a measured failure confirmed by the judge', v

    def share(q, i):
        return v[q][i] / max(1, sum(v[q]))
    for i in (0, 1):
        if CFG['frame_first']:
            break                                   # round 3: the frame decides, density does not override it
        if share('more_things', i) >= CFG['gate'] and share('finer_detail', i) >= CFG['gate'] and sum(v['more_things']) >= 4:
            return (a, b)[i], 'density gate: more things and finer detail', v
    order = [('better_frame_frames', 'better frame (whole frames)'), ('better_frame', 'better frame (all views)')]
    order += [('finer_detail', 'finer detail')] if CFG['frame_first'] else []
    for q, why in order + [('more_alive', 'more alive')]:
        if v[q][0] != v[q][1]:
            return (b if v[q][1] > v[q][0] else a), why, v
    fa, fb = len(a['check']['rules_failed']), len(b['check']['rules_failed'])
    return (b if fb < fa else a), 'fewer failed rule checks' if fa != fb else 'no difference found: the first', v


def stage_shots(lk):
    reset_set('4-shots')
    SIM.hold('4-shots')
    aside(animatic.collect, RUN, [HAND, SET], '4-shots', CFG, log=log)
    regs, con = read_json(HAND / 'regions.json'), read_json(HAND / 'contracts.json')
    shots, hero = con['shots'], con.get('hero')
    plan = hard.plan(CFG, con, regs)
    marked = plan.get('packages', {})
    close = ([s for s in shots if s['size'] == 'close'] or shots[-1:])[0]
    prior = set_report(S / lk['view_task'])
    if not prior['rep']:
        raise Refused('lost round-one previews')
    keep_views(prior['out'], RUN / 'views1')
    vj = prior['views']
    res = dict(round2={}, shots={}, hero=dict(package=hero))
    # ---- round 2: one session per package the cameras see (two for the hero), reviewers' notes, and the shot sessions
    NOTES.mkdir(exist_ok=True)
    LIVE2.mkdir(exist_ok=True)
    courseuse.live(HAND, LIVE2, CFG, KITX)
    for p in SET.glob('region_*.py'):
        if not (LIVE2 / p.name).exists():
            shutil.copyfile(p, LIVE2 / p.name)
    r2 = {}                                        # session name -> (package, candidate tag)
    for r in regs:
        pid, lid = r['id'], r['id'].lower()
        vt, visible = views_text(pid, shots, vj)
        if pid not in marked and (not (visible or pid == hero or r['moving']) or lk['loaded'].get(pid) != 'loaded'):
            res['round2'][pid] = dict(status='no session: not seen by a camera' if lk['loaded'].get(pid) == 'loaded' else 'no session: the package did not load')
            continue
        vfiles = [(p, 'views/' + p.name) for p in sorted((RUN / 'views1').glob('*')) if p.suffix in ('.json', '.jpg') or p.name.startswith(pid + '_')]
        rep1 = [(RUN / 'reports' / (pid + '.md'), 'REPORT1.md')]
        cards = ', `~/kit/cards/food.md` if your package holds food or a liquid' if pid == hero and not marked else ''
        text = scene() + role('R2.md', R2_MIN=CFG['r2_min'], VIEWS=vt, SMALL=min(1600,RX),
                              RES='%d x %d' % (RX,RY), CROP='%d x %d' % ((min(960,RX,RY),)*2), BUILD_S=int(lk.get('build_s') or 90),
                              **dict(builder_fill(r, con), EXTRA_CARDS=cards, **lessnote.r2_fill(NOTES / (pid + '.md'), pid)))
        versions = [('', 'codex')]
        if pid in marked:
            versions = list(plan['authors'].items())
            text += hard.brief(pid, marked[pid], len(versions))
        elif pid == hero:
            text += role('HERO.md', ID=pid, SID=close['id'], CAND='@CAND@', MIDF=(1+close['frames'])//2,
                         DURATION=duration(close['frames']), RES='%d x %d' % (RX,RY), CROP='%d x %d' % ((min(960,RX,RY),)*2))
            versions = [('a', 'codex'), ('b', CFG['hero_second'] if (CFG['fable'] or CFG['hero_second'] == 'codex') else 'codex')]
        for tag, model in versions:
            nm = 'r2_' + lid + ('_' + tag if tag else '')    # CAR version a is not package CARA
            d = session(nm, text.replace('@CAND@', tag), 'round2 %s %s' % (pid, tag or '-'), files=files_of(SET) + vfiles + rep1, model=model)
            opts = dict(round2_version=True) if pid in marked else {}
            prod(nm, d, CFG['r2_min'], model=model, ro=['%s:out/notes' % NOTES], **opts)
            r2[nm] = (pid, tag, model)
    set_no_regions = [(p, rel) for p, rel in files_of(SET) if not (rel.startswith('out/region_') and rel.endswith('.py'))]
    layers, lmin = {}, CFG['layer_min'] or CFG['r2_min']             # session -> (kind, model)
    for kind, tags, rolefile in (('surface', SURFS, 'SURFACE.md'), ('motion', MOTS, 'MOTION.md')):
        vfiles = [(p, 'views/' + p.name) for p in sorted((RUN / 'views1').glob('*'))
                  if p.suffix in ('.json', '.jpg') or (kind == 'surface' and p.suffix == '.png' and '_' in p.stem)]
        for i, tag in enumerate(tags):
            model = 'claude' if (i % 2 == 1 and CFG['fable']) else 'codex'
            text = scene() + role(rolefile, TAG=tag, LAYER_MIN=lmin, LATE_MIN=max(1, int(lmin * .6)),
                                  ASSET_CARD=' and `~/kit/cards/assets.md`' if CFG['assets'] and (KITX / 'cards' / 'assets.md').exists() else '',
                                  ASSET_RULE=(' Photographed CC0 texture sets and HDRIs lie in `~/assets` (see the card); use one where a '
                                              'photographed surface beats a procedural one at the size it has in the frame, and check the '
                                              'scale against a known size.') if CFG['assets'] else '',
                                  SIM_CARD=' and `~/kit/cards/sim.md`' if (KITX / 'cards' / 'sim.md').exists() else '')
            d = session(tag, text, '%s %s' % (kind, tag), files=set_no_regions + vfiles, model=model)
            (d / 'work' / 'out' / 'live').mkdir(exist_ok=True)
            prod(tag, d, lmin, model=model, ro=['%s:out/live' % LIVE2])
            layers[tag] = (kind, model)
    if CFG['fable']:
        for s in shots:
            pk = sorted(((e.get('pixel_share', 0), pid, e) for pid, e in ((vj.get(s['id']) or {}).get('packages') or {}).items() if e.get('crops')), reverse=True)
            pics, lines = [(RUN / 'views1' / (s['id'] + '_small.jpg'), 'frame.jpg')], []
            for share, pid, e in pk:
                names = []
                for k, c in enumerate(e['crops'][:2 if len(pics) < 9 else 1], 1):
                    if len(pics) >= 13:
                        break
                    pics.append((RUN / 'views1' / c['file'], '%s_%d.png' % (pid, k)))
                    names.append('%s_%d.png' % (pid, k))
                title = [r['title'] for r in regs if r['id'] == pid]
                lines.append('- %s: %s; %.1f %% of the frame; crops: %s' % (pid, title[0] if title else pid, 100 * share, ', '.join(names) or 'none'))
            if len(pics) < 2 or not pics[0][0].exists():
                continue
            text = fill(variants((ROLES / 'CRITIC.md').read_text()), SID=s['id'], SIZE=s['size'], INTENT=s.get('intent', ''), PACKAGES='\n'.join(lines), SCENE_LINE=SCENE_LINE,
                        FRAME=frame_text(s['frames'],'f2'), RES='%d x %d' % (RX,RY), DURATION=duration(s['frames']), CROP='%d x %d' % ((min(960,RX,RY),)*2))
            d = new_session('crit_' + s['id'], text, 'critic', files=pics + [(JUDGE / 'critic_schema.json', 'schema.json')], pool=None, warm=False, agents=False)
            submit('crit_' + s['id'], d, kind='claude', ngpu=0, minutes=CFG['critic_min'], grace=30, schema='schema.json', answer='answer.json', tools='Read')
    snames = []
    for s in shots:
        for cand, direction in CANDS:
            nm = s['id'] + cand
            d = session(nm, scene() + role('SHOT.md', SID=s['id'], LSID=s['id'].lower(), CAND=cand, DIRECTION=direction, BUDGET=CFG['budget'][s['size']],
                                           NCAND_WORD={1: 'One', 2: 'Two', 3: 'Three'}.get(len(CANDS), str(len(CANDS))), FRAMES=s['frames'],
                                           MIDF=(1 + s['frames']) // 2, HANDLE=handle_of(s),
                                           SHOT_MIN=CFG['shot_min'], R2_MIN=CFG['r2_min'], SIZE=s['size'], FSTOP=CFG['fstop'][s['size']],
                                           MOVES=bullets(s['moves'], '- (the contract lists nothing: find at least three things that move)')),
                        'shot %s %s' % (s['id'], cand), files=set_no_regions)
            (d / 'work' / 'out' / 'live').mkdir(exist_ok=True)
            prod(nm, d, CFG['shot_min'], ro=['%s:out/live' % LIVE2])
            snames.append(nm)
    log('round 2:', sorted(r2), '; reviewers:', CFG['fable'], '; shot sessions:', snames, '; layer sessions:', sorted(layers))
    def own(d):
        return {p.name for folder in ('draft', 'work') for p in mods_of(d / folder / 'out', r2[d.name][0].lower())}
    def tick():
        live = [S / nm for nm, (pid, tag, _) in r2.items() if not tag or (tag == 'a' and not marked)]
        sync(live, LIVE2, only=own if marked else None)
        write_notes(shots)
        REAL.poll()                                 # what the real check has found so far goes to the same notes
    r2recs = wait(sorted(r2), tick=tick, every=20)
    tick()
    if marked:
        trials = hard.start(globals(), marked, r2, r2recs, res['round2'])
    lrecs = wait(sorted(layers)) if layers else {}
    # ---- which round-2 versions are used: they must load, and the cameras must not see clearly less of the package
    def overlay(tags):
        files = []
        for nm, (pid, tag, _) in r2.items():
            if tag in tags and evidence.admit(S / nm):
                files += [(p, 'out/' + p.name) for p in mods_of(S / nm / 'work' / 'out', pid.lower()) if compiles(p)]
        return files
    if marked:
        tasks = dict(r2set=set_task('r2set', extra=overlay(('',)))) if any(not tag for _, tag, _ in r2.values()) else {}
    else:
        tasks = dict(r2set=set_task('r2set', extra=overlay(('', 'a'))))
    if not marked and any(tag == 'b' for _, tag, _ in r2.values()):
        tasks['r2setb'] = set_task('r2setb', extra=overlay(('', 'b')))
    wait(list(tasks))
    reps = {k: set_report(d) for k, d in tasks.items()}
    # A trial set without a complete report (it does not build, or the view of one shot is missing) is a candidate
    # that failed: the versions that only it shows are not used and round one stays for them. The scene goes on.
    lost = sorted(k for k, r in reps.items() if not r['rep'])
    for k in lost:
        log('trial set', k, 'gave no complete report: the round-2 versions only it shows are not used; see', failure.build_log(reps[k]['out']))
    if lost:
        res['trials_lost'] = lost
    before = lk.get('pieces') or {}

    def usable(rep, pid):
        if rep['loaded'].get(pid) != 'loaded':
            return False, 'does not load', None
        refuse, ev = lessnote.round2(NOTES / (pid + '.md'), pid, *seen_less(vj, rep['views'], pid))
        if refuse:
            return False, ('the cameras see less of it: %d pieces, before %d; %.3f %% of the frames, before %.3f %%'
                           % (ev['pieces'], ev['pieces_before'], 100 * ev['share'], 100 * ev['share_before'])), ev
        return True, 'pieces seen %d, before %s' % (ev['pieces'], ev['pieces_before']), ev
    accept = {}                                    # package -> session whose modules are used
    for nm, (pid, tag, model) in sorted(r2.items()):
        if pid in marked:
            continue
        rep = reps['r2setb'] if tag == 'b' else reps['r2set']
        if tag == '' and not rep['rep'] and (reps.get('r2setb') or {}).get('rep'):
            rep = reps['r2setb']                   # a version both trials carry is judged on the trial that reported
        ok, why, ev = usable(rep, pid) if rep['rep'].get('base', {}).get('ok') else (
            False, 'the set did not build' if rep['rep'] else 'its trial set gave no complete report', None)
        if ok and not (evidence.admit(S / nm) and compiles(S / nm / 'work' / 'out' / ('region_%s.py' % pid.lower()))):
            ok, why = False, 'no round-2 module that compiles: round 1 stays'
        res['round2'].setdefault(pid, {})[tag or 'only'] = dict(session=nm, model=model, rc=r2recs[nm].get('rc'), usable=ok, why=why,
                                                               pieces=pieces(rep['views'], pid), pieces_before=before.get(pid), seen=ev)
        if ok and tag in ('', 'a'):
            accept[pid] = nm
        if ok and (S / nm / 'work' / 'out' / 'R2NOTES.md').exists():
            shutil.copyfile(S / nm / 'work' / 'out' / 'R2NOTES.md', RUN / 'reports' / ('%s_r2%s.md' % (pid, tag)))
    hb = [nm for nm, (pid, tag, _) in r2.items() if tag == 'b']
    if marked:
        accept.update(hard.choose(globals(), marked, trials, res, usable, lk))
    elif hb and res['round2'][hero]['b']['usable']:
        if hero not in accept:
            accept[hero] = hb[0]
            res['hero'].update(winner='b', outcome='only_version', why='version a was not usable')
        else:                                      # both usable: a blind vote on 1:1 crops of the close shot
            ca = [c['file'] for c in ((reps['r2set']['views'].get(close['id']) or {}).get('packages') or {}).get(hero, {}).get('crops', [])]
            cb = [c['file'] for c in ((reps['r2setb']['views'].get(close['id']) or {}).get('packages') or {}).get(hero, {}).get('crops', [])]
            title = [r['title'] for r in regs if r['id'] == hero][0]
            ask = []
            models = ['codex'] * 2 + (['claude'] if CFG['fable'] else [])
            for k, (fa, fb) in enumerate(zip(ca, cb)):
                for j, model in enumerate(models):
                    flip = (k + j) % 2 == 1
                    pa, pb = reps['r2set']['out'] / 'views' / fa, reps['r2setb']['out'] / 'views' / fb
                    left, right = (pb, pa) if flip else (pa, pb)
                    pics = [(left, 'LEFT.png'), (right, 'RIGHT.png')]
                    prompt = jprompt('REAL.md', SUBJECT=title.rstrip('.') + '.', VIEW=set_view(close['id'],left,right))
                    nm = 'hj_%d_%d' % (k, j)
                    judge(nm, prompt, pics, 'real_schema.json', minutes=CFG['judge_min'], model=model)
                    ask.append((nm, prompt, pics, 'real_schema.json', model, flip))
            if not ask:
                # Nothing to compare: the close shot shows no crop of the hero in one or both versions. That is not a
                # vote and not a failure. Version a, which the other sessions have been working on, stays.
                res['hero'].update(winner='a', outcome='no_comparison', votes=None, items=[], crops=dict(a=len(ca), b=len(cb)),
                                   why='no pair of crops of the hero in shot %s (a %d, b %d): version a stays' % (close['id'], len(ca), len(cb)))
                log('hero', hero, 'not compared:', res['hero']['why'])
            else:
                got = judged([x[:5] for x in ask], minutes=CFG['judge_min'])
                items = [(got.get(x[0]) or {}, x[5], x[4]) for x in ask]
                vr = count([(a, f) for a, f, _ in items], 'more_real')
                vf = count([(a, f) for a, f, _ in items], 'finer_detail')
                compulsory('hero ' + hero, vr, vf)
                win = 'b' if (vr[1], vf[1]) > (vr[0], vf[0]) else 'a'
                note = same_note(got, ask)          # every crop the same picture in both versions: no judge was asked, version a stays
                res['hero'].update(winner=win, outcome='vote',
                                   votes=dict(more_real=dict(a=vr[0], b=vr[1], tie=vr[2]), finer_detail=dict(a=vf[0], b=vf[1], tie=vf[2])),
                                   items=[dict(model=m, flip=f, answer=a) for a, f, m in items], why='blind vote on %d crops' % len(list(zip(ca, cb))))
                res['hero'].update(note)
                tell_silent('hero ' + hero, note)
                if note.get('outcome') == 'identical':
                    res['hero']['why'] = 'the hero\'s crops in shot %s are the same pictures in both versions (%d compared): version a stays' % (
                        close['id'], len(list(zip(ca, cb))))
                    log('hero', hero, 'not voted on:', res['hero']['why'])
                if win == 'b':
                    accept[hero] = hb[0]
                for tag, rep in (('a', reps['r2set']), ('b', reps['r2setb'])):
                    daily('4-hero-' + tag, rep['out'] / 'views', '%s_%s_*.png' % (hero, close['id']))
    elif hero:
        res['hero'].update(winner='a' if hero in accept else None, outcome='only_version' if hero in accept else 'no_version',
                           why='only one usable version' if hero in accept else 'no usable round-2 version')
    for pid, nm in accept.items():
        for p in mods_of(S / nm / 'work' / 'out', pid.lower()):
            if compiles(p):
                shutil.copyfile(p, SET / p.name)
                copy_into(p, LIVE2 / p.name)
    for r in regs:                                  # what was not accepted goes back to round 1 for the shot sessions
        if r['id'] not in accept:
            for p in mods_of(RUN / 'set_r1', r['id'].lower()):
                copy_into(p, LIVE2 / p.name)
    final = reps['r2setb'] if not marked and accept.get(hero) in hb and hb else reps.get('r2set', prior)
    if not final['rep']:                           # that trial was lost: the other one says whether finish.py still works
        final = next((r for r in reps.values() if r['rep']), final)
    if final['rep'].get('finish') and not final['rep']['finish'].get('ok'):
        for p in SET.glob('finish*.py'):
            os.rename(p, RUN / ('rejected_r2_' + p.name))
        log('finish.py fails on the round-2 set: dropped')
    # The selected set can be a mixture of both trials and round one.
    def selected(name):
        result = None
        if CFG.get('reuse_set'):
            # The selected set is often, file for file, the set a trial of this stage has built and shown already (every
            # round-2 version accepted, version a of the hero). Then that trial's admitted report is the report.
            want = lib.question('', 'code', files_of(SET))[1]
            for trial, rep in reps.items():
                if rep['rep'] and read_json(S / trial / 'attachments.json') == want:
                    result = rep
                    res.setdefault('set_reused', {})[name] = trial
                    log(name, 'is the set that', trial, 'built: its views are used, nothing is built again')
                    break
        def bad(r):
            if marked and r['rep'] and (lost := hard.missing(r, lk, accept)):
                log(name, 'lost packages on the assembled set:', lost)
                return True
            return not r['rep'] or any((SET / (k + '.py')).exists() and not (r['rep'].get(k) or {}).get('ok')
                                       for k in ('look','finish','surface','motion','cams'))
        if result is not None and bad(result):
            result = None
        # Every later step depends on this set. A set task can fail for a reason that is not the set's (a node that
        # goes away, a crowded GPU), so it is built once more before the scene stops; then the scene waits, since
        # making the stage again can still recover it.
        for attempt in (name, name + '_again') if result is None else ():
            d = set_task(attempt)
            wait([attempt])
            result = set_report(d)
            if not bad(result):
                break
            log('the selected set', attempt, 'could not be verified: see', failure.build_log(d / 'work/out'))
        if bad(result):
            raise Refused('could not verify the selected set %s (built twice)' % name,
                          ['see why the set does not build in %s; both builds are kept and --resume builds nothing again, so '
                           'make the stage again: python3 %s %s --from 4-shots'
                           % (failure.build_log(S / (name + '_again') / 'work/out'), HERE / 'redo.py', RUN)])
        return result
    final = selected('r2selected')
    if COMPOSE.on:
        res['compose'] = COMPOSE.selected('round2', 'round2', shots, final['out'], lk['compose'], accept)
    if layers:
        ltasks = layer_tasks(layers, [])
        wait(['ly_' + k for k in ltasks])
        res['layers'] = layer_vote(shots, layers, ltasks, final, lrecs)
        if any(r.get('winner') for r in res['layers'].values()):
            try:
                layered = selected('r2layered')
                # Two individually safe passes may spoil the common rig together.
                if SIM.on() and not SIM.spoiled(final['rep']):
                    fault = SIM.spoiled(layered['rep'])
                    if fault:
                        raise Refused(fault)
                final = layered
            except Refused as exc:                  # the set without the passes is verified (final): the passes are left out
                drop_layers(res['layers'], str(exc))
        COMPOSE.layers(shots, res, ltasks, final)
    keep_views(final['out'], RUN / 'views2')
    daily('4-set-r2', final['out'] / 'views', '*_small.jpg')
    res['accepted'] = accept
    res['setstats_r2'], res['totals_r2'] = final['stats'], final['rep'].get('totals')
    res['pieces_r1'], res['pieces_r2'] = before, {pid: pieces(final['views'], pid) for pid in final['loaded']}
    log('round 2: accepted', sorted(accept), 'of', sorted({v[0] for v in r2.values()}), '; hero', res['hero'].get('winner'), res['hero'].get('votes'))
    # ---- the shot sessions end; every candidate is locked on the final set
    recs, todo = flow.candidates(globals(), shots, snames)
    log('shot sessions ended:', {n: recs[n].get('rc') for n in snames})
    res['sessions'] = recs
    wait(['lock_' + n for n in todo])
    COMPOSE.locks([(s['id'], s['id'] + c, None) for s in shots for c, _ in CANDS if s['id'] + c in todo], res.get('compose'))
    cands = {}
    for s in shots:
        cs = [locked(s['id'] + c, s['id']) for c, _ in CANDS if s['id'] + c in todo]
        for e in cs:
            if not e['valid']:
                log('candidate', e['name'], 'is not usable:', str(e.get('why')) + failure.locks(RUN, [e])[0])      # a lock task that failed: with its step and last words
        cands[s['id']] = cs
    res['shots'], res['locked'] = review(shots, cands)
    res.update(REAL.record('lock'))                 # the real check of the locked versions as it stands ({} when off)
    return res


def min_authors():
    """How many distinct successful authors a shot needs before it may go on. `min_shot_authors` in the config decides;
    without it a scene that asks two or more authors per shot needs two (one author alone is no election), and a
    scene with one author per shot, or a solo scene, needs one."""
    if CFG['mode'] == 'solo':
        return 1
    n = CFG.get('min_shot_authors')
    return (2 if len(CANDS) >= 2 else 1) if n is None else n


def require_authors(sid, candidates):
    solo = CFG['mode'] == 'solo'
    required = min_authors()
    allowed = {sid + 's'} if solo else {sid + suffix for suffix, _ in CANDS}
    valid = [c for c in candidates if c['valid']]
    if any(c.get('fallback') for c in valid):
        raise Refused('stand-in in election for ' + sid)
    ok = {c['name'] for c in valid}
    if type(required) is not int or required < 1 or not ok <= allowed or len(ok) < required:
        take.clock_refusal(sid, candidates, CFG, Refused, HERE, RUN)      # a long take whose lock ran out of a machine clock: the sentence names the clock
        failed, ways = failure.locks(RUN, candidates)      # versions whose author delivered and whose lock task failed: said, with the lock's last words
        raise Refused('shot %s needs %s successful authors, got %s%s%s%s' % (sid, required, sorted(ok), SIM.because(candidates), COMPOSE.because(candidates), failed),      # a data-led scene: with what the lock said
                      ways + ['to go on with the authors there are: set "min_shot_authors" in %s (it is %s now), then python3 %s %s --resume'
                              % (RUN / 'config.json', required, HERE / 'gate.py', RUN)])
    return ok


def check_seats(s, e):
    """The checklist seats of one usable candidate: one for Codex, and one for Claude when it takes part."""
    sk = take.view_key('ck', 'strip', e, e)         # a long take: the sheet of its reel in place of the strip
    pics = [(view_file(e['dir'], k, s['frames']), n) for k, n in (('f1', 'frame1.png'), ('f2', 'frame2.jpg'), ('f3', 'frame3.png'), (sk, take.pic_name(sk, 'strip.png')))
            if view_file(e['dir'], k, s['frames']).exists()]
    template, schema = take.template('CHECK.md', sk), 'check_schema.json'
    intent = s.get('intent', '')
    if CFG.get('outcome_notes'):
        template, schema = 'OUTCOME.md', 'outcome_schema.json'
        intent += ''.join('\n' + str(x) for x in (s.get('moves') or []) + (s.get('events') or []))
    prompt = jprompt(template, INTENT=intent,
                     FRAMES=', '.join(frame_text(s['frames'], k) for k in ('f1','f2','f3')),
                     VIEW=lock_view(s['frames'],sk,e,e))
    prompt = TIME.checklist(e, prompt, pics)
    return [('ck%s_%s' % ('' if model == 'codex' else 'f', e['name']), prompt, pics, schema, model)
            for model in ['codex'] + (['claude'] if CFG['fable'] else [])]


def pair_result(a, b, pj, mj, got):
    """One pair of candidates from the answers in hand: (the one that goes on, by which rule, the votes, the rows of
    the record). A seat without an answer, asked or not, is a seat that gave none."""
    kinds, its, mv, rows = dict(VIEWS), [], [], []
    for nm, _, _, _, model, flip, key in pj:
        ans = got.get(nm) or {}
        its.append((ans, flip, key, kinds[key]))
        rows.append(dict(judge=nm, model=model, view=key, kind=kinds[key], flip=flip, a=a['name'], b=b['name'], answer=ans))
    for nm, _, _, _, model, flip, key in mj:
        ans = got.get(nm) or {}
        if ans.get('better'):
            mv.append((ans['better'], flip))
        rows.append(dict(judge=nm, model=model, view='strip', kind='motion', flip=flip, a=a['name'], b=b['name'], answer=ans))
    w, why, v = decide(a, b, its, mv, (len(mj), same_note(got, mj).get('identical', 0)))
    return w, why, v, rows


def tally(names, wins, tot):
    """The elected among several candidates, from the pairs each has won and the votes each got. A candidate that has
    won every pair it is in is elected: each of the others has lost a pair, to it, so none has won as many, whatever
    the pairs among the others say. Otherwise most pairs won, then most votes for the better whole frame, then
    most for the better frame on all views, then the earlier candidate."""
    for n in names:
        if wins[n] == len(names) - 1:
            return n
    return sorted(names, key=lambda n: (-wins[n], -tot['better_frame_frames'][n], -tot['better_frame'][n], names.index(n)))[0]


def elect(ok, prs, got):
    """The election of one shot among its usable candidates (two or more) from the answers in hand. prs: (i, j, the
    seats of the views, the seats of the strip) of every pair. Returns (the elected candidate, the fields of the
    record, the pairs each has won). NoBallot: a pair without a valid ballot elects nobody."""
    names = [e['name'] for e in ok]
    wins, tot, ties, rows, items = {n: 0.0 for n in names}, {}, {}, [], []
    for i, j, pj, mj in prs:
        a, b = ok[i], ok[j]
        w, why, v, its = pair_result(a, b, pj, mj, got)
        items += its
        wins[w['name']] += 1
        for q, x in v.items():
            tot.setdefault(q, {n: 0 for n in names})
            tot[q][a['name']] += x[0]
            tot[q][b['name']] += x[1]
            ties[q] = ties.get(q, 0) + x[2]
        rows.append(dict(a=a['name'], b=b['name'], winner=w['name'], rule=why, votes={q: list(x) for q, x in v.items()},
                         **same_note(got, pj + mj)))
    best = tally(names, wins, tot)
    rec = dict(items=items, votes={q: dict(tot[q], tie=ties[q]) for q in tot}, pairs=rows)
    rec.update(same_note(got, [x for _, _, pj, mj in prs for x in pj + mj]))      # every view the same picture: nothing was voted on
    rec['rule'] = rows[0]['rule'] if len(ok) == 2 else 'most pairs won (%s); the deciding pair: %s' % (
        ', '.join('%s %g' % (n, wins[n]) for n in names), [x['rule'] for x in rows if x['winner'] == best][:1])
    return [e for e in ok if e['name'] == best][0], rec, wins


def close_views(key, model):
    return dict(VIEWS)[key] == 'crop'


def review_rest(shots, cands, pairs, checks, later, asked, got, beside=None):
    """What the first votes leave to ask, until nothing is left. Two kinds of seats may have been kept back:
    the close views of every pair of a three-way election (`election_short`), and the checklists of every candidate
    of an election (`checks_for: winner`). A candidate that has won both its pairs on the answers in hand is the
    leader: the close views of its two pairs and its checklists are asked. When it still has both pairs after
    that, it is elected, and the close views of the third pair are never asked: no answer on them can change who is
    elected (tally), and the review of the elected version quotes only judges of its own pairs. With no such leader,
    or when a pair has no valid ballot, every close view kept back is asked, and then the checklists of whoever is
    elected. beside(seats): called when the seats of a round have been handed out, before they are waited for.
    Returns the seats that were never asked, by shot."""
    kept = {x[0]: x for x in later}
    while True:
        more = []
        for s in shots:
            sid = s['id']
            ok = [e for e in cands[sid] if e['valid']]
            if len(ok) < 2:
                continue
            rest = [kept[x[0]] for _, _, pj, _ in pairs[sid] for x in pj if x[0] in kept]
            try:
                win, _, wins = elect(ok, pairs[sid], got)
            except NoBallot:
                if not rest:
                    raise
                more += rest                        # nobody is refused before the views kept back have been asked
                continue
            lead = win['name']
            sure = wins[lead] == len(ok) - 1
            own = [kept[x[0]] for i, j, pj, _ in pairs[sid] for x in pj if x[0] in kept and lead in (ok[i]['name'], ok[j]['name'])]
            more += own if sure else rest
            if lead not in asked and (sure or not rest):
                more += checks[lead]
                asked.add(lead)
        if not more:
            break
        for x in more:
            kept.pop(x[0], None)
            hand(x)
        if beside:
            beside(more)
        got.update(judged(more, minutes=CFG['judge_min']))
    left = {}
    for s in shots:
        n = [x[0] for _, _, pj, _ in pairs.get(s['id'], []) for x in pj if x[0] in kept]
        if n:
            left[s['id']] = n
    return left


def review(shots, cands):
    """The blind comparison of every pair among the usable candidates of each shot, and the checklists (Codex, and
    Claude when it takes part): of the elected version (`checks_for: winner`), or of every usable candidate (`all`).
    With more than two candidates the one that wins most pairs goes on."""
    for s in shots:
        require_authors(s['id'], cands[s['id']])
    TIME.ready([(sid, e) for sid, rows in cands.items() for e in rows if e['valid']])
    every = (CFG.get('checks_for') or 'winner') != 'winner'
    now, later, pairs, checks, asked = [], [], {}, {}, set()
    shadow = []                                    # (shot, name of the record, the pair judges that decide)
    for s in shots:
        ok = [e for e in cands[s['id']] if e['valid']]
        for e in ok:
            checks[e['name']] = check_seats(s, e)
            if every or len(ok) == 1:               # one usable version: it is the one that goes on
                for x in checks[e['name']]:
                    hand(x)
                now += checks[e['name']]
                asked.add(e['name'])
        keys = [k for k, _ in VIEWS] if len(ok) <= 2 else ['f1', 'f2', 'f3', 'cc', 'cs']
        short = bool(CFG.get('election_short')) and len(ok) == 3 and bool(CFG['frame_first'])
        pairs[s['id']] = []
        for i in range(len(ok)):
            for j in range(i + 1, len(ok)):
                tg = '' if len(ok) == 2 else '%d%d' % (i, j)
                pj = compare('pj' + tg, s['id'], ok[i], ok[j], keys, 'PAIR.md', 'pair_schema.json', codex=CFG['pair_judges'],
                             later=later if short else None, hold=close_views)
                mj = compare('mj' + tg, s['id'], ok[i], ok[j], ['strip'], 'MOTION.md', 'better_schema.json', codex=CFG['motion_judges'])
                pairs[s['id']].append((i, j, pj, mj))
                now += [x[:5] for x in pj + mj]
                shadow.append((s['id'], s['id'] + ('_' + tg if tg else ''), pj))
    held = {x[0] for x in later}
    now = [x for x in now if x[0] not in held]
    # Advisory, and only now that every judge who decides in this round has been handed out. The close look at each
    # candidate starts here and is moved on while the vote is waited for; the shadows of the pair judges get the facts
    # card, those of a later round when that round has been handed out (beside).
    # None of it is waited for: what is not in when the vote is, is taken in later (stage_fix, pilots_end).
    regs, contract = read_json(HAND / 'regions.json') or [], read_json(HAND / 'contracts.json') or {}
    looking = [e['name'] for s in shots for e in cands[s['id']] if e['valid'] and
               aside(pilots.close_begin, RUN, s['id'], e['dir'], s, regs, CFG, task=code_task, log=log, chosen_version=False)]
    REAL.locks(shots, cands)                        # every valid version beside real photographs: begun now that the deciding seats are out
    def beside(seats, first=False):
        """The same for the seats of each round: a shadow for every pair judge handed out so far (one that has its
        shadow is not asked again), and the close looks moved on while the round is waited for."""
        new = {x[0] for x in seats if x[0] in C.SUB}
        for sid, key, pj in shadow:
            if any(x[0] in new for x in pj):
                aside(pilots.card_shadow, RUN, sid, [x for x in pj if x[0] in C.SUB], contract, CFG, log=log, name=key)
        if looking:
            if first:
                log('close look at the candidates', looking, 'while they are compared')
            wait(sorted(new), tick=lambda: pilots.close_poll(RUN, CFG, log=log), every=10)
        REAL.beside(seats)                          # the real check moves on beside the vote

    beside(now, first=True)
    got = judged(now, minutes=CFG['judge_min'])
    TIME.settle()
    left = review_rest(shots, cands, pairs, checks, later, asked, got, beside)
    for sid, key, pj in shadow:
        if any(x[0] in C.SUB for x in pj):
            aside(pilots.card_collect, RUN, key, {x[0]: got.get(x[0]) for x in pj}, CFG, log=log)
    out, lk = {}, {}
    for s in shots:
        sid = s['id']
        ok = [e for e in cands[sid] if e['valid']]
        r = dict(candidates=[dict(name=e['name'], valid=e['valid'], why=e.get('why'), fallback=e.get('fallback', False), proof=e.get('proof'),
                                  rules_failed=(e['check'] or {}).get('rules_failed'), timing=(e['check'] or {}).get('timing'),
                                  moving=(e['check'] or {}).get('moving'), visible=(e['check'] or {}).get('visible'),
                                  checklist=got.get('ck_' + e['name']) if e['valid'] else None,
                                  checklist_claude=got.get('ckf_' + e['name']) if e['valid'] else None,
                                  **(dict(compose=e['compose']) if 'compose' in e else {}),
                                  **(dict(dir=e['dir'], reel=e['reel']) if e.get('reel') else {})) for e in cands[sid]],
                 items=[], votes=None, winner=None, rule=None)
        if len(ok) >= 2:
            win, rec, wins = elect(ok, pairs[sid], got)
            r.update(rec)
            tell_silent('the election of shot ' + sid, rec)
            if left.get(sid):                       # close views nobody was asked about: only of a pair the elected one is not in
                for q, (i, j, pj, _) in zip(r['pairs'], pairs[sid]):
                    n = sum(1 for x in pj if x[0] in left[sid])
                    if n and (wins[win['name']] != len(ok) - 1 or win['name'] in (q['a'], q['b'])):
                        raise RuntimeError('views of %s were kept back that its election needs' % sid)
                    if n:
                        q['spared'] = n
                r['spared'] = len(left[sid])
            if not every:
                r['checks_for'] = 'winner'
        else:
            win = ok[0] if ok else None
            r['rule'] = 'only one usable version' if ok else 'no usable version'
        if win:
            r['winner'] = win['name']
            # from here the look at this version is the shot's; the looks at the others stay on record
            aside(pilots.close_begin, RUN, sid, win['dir'], s, regs, CFG, task=code_task, log=log)
            daily('5-shot-' + sid, Path(win['dir']) / 'check')
            take.daily(RUN, sid, win['dir'])        # a long take: dailies/reel_<shot>.mp4
            for e in ok:
                if e is not win:
                    daily('5-lost-' + e['name'], Path(e['dir']) / 'check')
        TIME.records(r, ok)
        r['receipt'] = lib.fingerprint(r)
        out[sid] = r
        lk[sid] = {e['name']: dict(blend=e['blend'], dir=e['dir'], valid=e['valid'],
                                   **({'reel': e['reel']} if e.get('reel') else {})) for e in cands[sid]}
        log('shot', sid, 'votes', r['votes'], 'winner', r['winner'], 'by', r['rule'])
    if left:
        log('close views spared, of pairs that cannot change the election:', {k: len(v) for k, v in left.items()})
    if looking:
        aside(pilots.close_poll, RUN, CFG, log=log)
    return out, lk


# ---------------------------------------------------------------- stage 5: one repair round
QUESTIONS = ['subject_found_at_once', 'framing_balanced', 'exposure_right', 'subject_separated', 'light_has_idea',
             'looks_photographic', 'no_large_empty_area', 'surfaces_varied', 'not_tidy', 'colours_varied', 'holds_at_close_range',
             'clean_of_noise', 'nothing_broken', 'something_moves']


def preferred(r, win):
    """The judges of the elected version who preferred the other one."""
    names = [x['name'] for x in r['candidates']]
    for it in r['items']:
        ans = it['answer'] or {}
        b = ans.get('better_frame') or ans.get('better')
        if b not in ('L', 'R') or len(names) < 2:
            continue
        pa, pb = it.get('a') or names[0], it.get('b') or names[1]
        if win not in (pa, pb):
            continue
        chosen = (pb if it['flip'] else pa) if b == 'L' else (pa if it['flip'] else pb)
        if chosen != win and ans.get('reason'):
            yield it


def review_text(sid, r, win):
    c = [x for x in r['candidates'] if x['name'] == win][0]
    cks = [k for k in (c.get('checklist'), c.get('checklist_claude')) if isinstance(k, dict) and k]
    lines = ['# Review of %s (version %s)\n' % (sid, win), '## Rule checks that failed\n']
    lines += ['- ' + k for k in (c.get('rules_failed') or [])] or ['- none']
    t, m, v = c.get('timing') or {}, c.get('moving') or {}, c.get('visible') or {}
    outcomes = CFG.get('outcome_notes')
    aim = '' if outcomes else ' (aim for 10 % or more)'
    lines += ['', 'Measured on the saved file: about %s s per 4K frame at %s samples; %s things move and %.1f %% of the frame belongs to them%s; '
                  '%s visible pieces of 64 px or more.'
              % (t.get('est_frame_s'), t.get('samples'), m.get('things'), 100 * float(m.get('pixel_share') or 0), aim, v.get('pieces_ge_64px')), '',
              '## Reviewers\' checklists: questions answered "no"\n']
    if outcomes:
        fields = read_json(JUDGE / 'outcome_schema.json')['properties']
        no = [q for q, spec in fields.items() if 'no' in spec.get('enum', []) and any(ck.get(q) == 'no' for ck in cks)]
    else:
        no = sorted({q for ck in cks for q in QUESTIONS if ck.get(q) == 'no'}, key=QUESTIONS.index)
    lines += ['- ' + q for q in no] or ['- none']
    for ck in cks:
        lines += ['', 'First impression of the middle frame: %s. %s' % (ck.get('photo_or_render', '?'), ck.get('why', ''))]
    lines += ['', '## Problems the reviewers listed, most serious first\n']
    issues = [x for ck in cks for x in (ck.get('issues') if isinstance(ck.get('issues'), list) else []) if isinstance(x, dict)]
    if outcomes:
        lines += ['%d. %s\n   The viewer needs to see %s' % (i + 1, x['issue'], x['outcome']) for i, x in enumerate(issues)] or ['- none']
    else:
        lines += ['%d. %s\n   Suggested change: %s' % (i + 1, x.get('issue', ''), x.get('fix', '')) for i, x in enumerate(issues)] or ['- none']
    lines += ['', '## What the judges preferred in the version that lost\n']
    lost = ['- (%s) %s' % (it['view'], it['answer']['reason']) for it in preferred(r, win)]
    lines += lost or ['- nothing: no judge preferred the other version']
    return '\n'.join(lines) + '\n', bool(c.get('rules_failed') or no or issues or lost)


def fix_verdict(rows):
    """What the vote makes of a fix, from (answer, flip) of every seat: (is it taken, the words of the record, the count)."""
    v = count(rows, 'better')
    if empty(v):
        return False, 'no valid ballots: kept original', v
    if v.same == v.seats:                           # the fix changed nothing a viewer can see: nobody was asked
        return False, 'the same pictures as before the fix: kept the version before the fix', v
    if v[1] > v[0]:
        return True, 'accepted', v
    return False, 'not better: kept the version before the fix', v


def new_failures(before, after):
    def failed(check):
        return (set(check['rules_failed']) | {k for k, v in check['rules'].items() if v is not True}
                | {'must_see:' + pid for pid, share in check.get('must_see', {}).items() if not share >= .001}
                | {'check:' + error.split(':', 1)[0] for error in check.get('errors', [])})
    missing = before['rules'].keys() - after['rules'].keys()
    missing.update('must_see:' + k for k in before.get('must_see', {}) if k not in after.get('must_see', {}))
    return sorted((failed(after) | missing) - failed(before))


def fix_refusal(before, after):
    added = new_failures(before['check'], after['check'])
    if added:
        return 'newly failed rules %s' % added
    n0, n1 = [((e['check'] or {}).get('visible') or {}).get('pieces_ge_64px') or 0 for e in (before, after)]
    if n0 and n1 < CFG['fix_keep'] * n0:
        return 'fewer things in the frame (%d visible pieces, before %d)' % (n1, n0)


MOTION_LEFT = 'the data is fixed since stage 2'


def motion_left(sid):
    """A data-led scene: the problems of the review that the fix session left because they ask for another motion
    of what the data moves (the lines `DATA FIXED: ...` of its FIXNOTES.md, roles/FIX.md). The data cannot change
    after stage 2, so no later session acts on them: they are written down, where they were lost in a session's
    notes. Returns their words."""
    try:
        text = (S / (sid + 'fix') / 'work' / 'out' / 'FIXNOTES.md').read_text(errors='replace')
    except OSError:
        return []
    out = []
    for ln in text.splitlines()[:400]:
        head, _, rest = ln.strip().lstrip('-*> ').partition(':')
        if head.strip().upper() == 'DATA FIXED' and rest.strip():
            out.append(' '.join(rest.split())[:300])
    return out[:12]


def motion_noted(sid, left, version):
    """They enter the ledger of a run that keeps one, as left, with the reason: the scene's last line then names them."""
    for k, text in enumerate(left, 1):
        it = closure.add(RUN, 'review', sid, 'motion%d' % k, text, level='report', version=version)
        closure.settle(RUN, it['id'], 'left', 'sched', MOTION_LEFT + ': no later session may move what the data moves')


def motion_told():
    """Without a ledger the film's own record says it (deliver.py): one row for the scene, taken back where there is none."""
    shots = (read_json(RUN / 'stage' / '5-fix.json').get('shots') or {}) if SIM.on() and CLOSURE.mode() == 'off' and (RUN / 'stage' / '5-fix.json').is_file() else {}
    left = {sid: f['motion_left'] for sid, f in sorted(shots.items()) if isinstance(f, dict) and f.get('motion_left')}
    deliver.told('motion', left and '%d problem(s) of the review ask for another motion of what the data moves, and were left (%s)'
                 % (sum(len(v) for v in left.values()), ', '.join(left)),
                 left and MOTION_LEFT + ': ' + '; '.join('%s: %s' % (sid, x) for sid, v in left.items() for x in v))


def stage_fix(sh):
    SIM.hold('5-fix')
    aside(animatic.collect, RUN, [HAND, SET], '5-fix', CFG, log=log)
    shots = read_json(HAND / 'contracts.json')['shots']
    res = dict(shots={})
    names = []
    elected = {}
    for s in shots:                                 # every elected version must still be there before anything is started
        win = sh['shots'][s['id']]['winner']
        if win:
            elected[s['id']] = locked(win, s['id'])
            if not elected[s['id']]['valid']:
                raise Refused('lost elected evidence: ' + s['id'])
    looks = {}
    if CFG['fix_min'] > 0:
        TIME.ready(elected.items())
        QCACT.early(shots, elected)                 # config qc_act: the preview of a long take is checked now, while its findings can still be fixed
        # Advisory: the close look at each elected version began when its lock was admitted (review). What has come
        # is taken; the rest is waited for only until pilot_close_wait_min minutes have passed since that lock.
        looks = aside(pilots.close_look, RUN, [(s, elected[s['id']]['dir']) for s in shots if s['id'] in elected],
                      read_json(HAND / 'regions.json') or [], CFG, task=code_task, log=log) or {}
    FLOOR.check(shots, elected)                    # a blind reading of each winner, after the controls
    tiles = frametiles.check(RUN, CFG, shots, elected)
    REAL.elected(sh)                                # `real_check: notes`: what gave each elected version away is frozen here, and is in the ledger of findings before its triage
    CLOSURE.triage(shots, elected)                  # config closure: every flag of a shot is settled by a rule or put to one judge seat
    for s in shots:
        sid = s['id']
        r = sh['shots'][sid]
        win = r['winner']
        final = dict(version=win, fixed=False, election=r.get('receipt'))
        if sh.get('owner'):
            final['owner'] = sh['owner']
        res['shots'][sid] = final
        if not win:
            continue
        info = elected[sid]
        final.update(blend=info['blend'], dir=info['dir'])
        if CFG['fix_min'] <= 0:
            continue
        text, any_finding = OWNER.review(sid, *review_text(sid, r, win))
        text += tiles.get(sid, '')
        if sid in looks and not OWNER.covered(sid, 'close'):
            look, must = CLOSURE.look(sid, looks[sid], bool(aside(pilots.must_address, RUN, sid)))      # closure "act": judged outside its frames, an element is a remark
            text, any_finding = text + look, any_finding or must
        text, any_finding, time_files = TIME.notes(sid, r, win, text, any_finding)
        text, any_finding = QCACT.fix_notes(sid, text, any_finding)     # config qc_act "act": what the check of the preview found and no plan explains
        text, any_finding = CLOSURE.review(sid, text, any_finding)      # closure "act": what the seat took for a fault joins the review
        photo_version = None if OWNER.covered(sid, 'real') else win
        text, any_finding = REAL.review(sid, photo_version, text, any_finding)    # photographs of this version can add a finding
        (RUN / 'reviews').mkdir(exist_ok=True)
        (RUN / 'reviews' / (sid + '.md')).write_text(text)
        if not any_finding:
            log('shot', sid, 'has no findings: no fix session')
            continue
        d = session(sid + 'fix', scene() + role('FIX.md', SID=sid, LSID=sid.lower(), FIX_MIN=CFG['fix_min'], MIDF=(1 + s['frames']) // 2, HANDLE=handle_of(s),
                                                FIX_KEEP=CFG['fix_keep']), 'fix ' + sid,
                    files=lock_files(sid, shot_modules(win, sid)) + [(RUN / 'reviews' / (sid + '.md'), 'REVIEW.md')] +
                    [(p, 'proof/' + p.name) for p in sorted((Path(info['dir']) / 'check').glob('*')) if p.suffix in ('.png', '.jpg') and not p.name.startswith('small_')] +
                    take.proof_files(info['dir']) + time_files)  # a long take: the sheets of the reel that was reviewed
        prod(sid + 'fix', d, CFG['fix_min'])
        names.append((sid, win, s['size']))
    if names and CFG.get('lock_queue'):
        aside(ahead.start, globals(), shots, sh, elected)
    repairs = flow.Repairs(globals())
    authors = {sid + 'fix': (sid, win, size) for sid, win, size in names}
    changed = set()

    def handed_in(name):
        sid, win, size = authors[name]
        left = (aside(motion_left, sid) or []) if SIM.on() else []      # a data-led scene: what of the review asks for another motion
        if left:
            res['shots'][sid]['motion_left'] = left
            log('shot', sid, ': %d problem(s) of the review ask for another motion of what the data moves and are left: %s' % (len(left), MOTION_LEFT))
            if CLOSURE.mode() != 'off':
                aside(motion_noted, sid, left, win)
        mods = shot_modules(sid + 'fix', sid)
        before = {p.name: p.read_bytes() for p in shot_modules(win, sid)}
        if author(sid + 'fix', sid) and mods and any(before.get(p.name) != p.read_bytes() for p in mods):
            repairs.submit(sid + 'fix', sid, mods, size, elected[sid])
            changed.add(sid)
        else:
            res['shots'][sid]['fix'] = 'no change delivered'

    recs = flow.receive(globals(), list(authors), handed_in, repairs)
    todo = [(sid, win) for sid, win, _ in names if sid in changed]
    repairs.wait(['lock_%sfix' % sid for sid, _ in todo])
    COMPOSE.locks([(sid, sid + 'fix', win) for sid, win in todo])
    cmp_, pre, post, later = {}, {}, {}, [] if second_wave() else None
    for sid, win in todo:
        post[sid], pre[sid] = locked(sid + 'fix', sid), locked(win, sid)
        f = res['shots'][sid]
        if not pre[sid]['valid']:
            raise Refused('lost original lock: ' + sid)
        if not post[sid]['valid']:
            f['fix'] = 'rejected: ' + post[sid].get('why', '?')
            continue
        refused = fix_refusal(pre[sid], post[sid])
        if refused:
            f['fix'] = 'rejected: ' + refused
            continue
        cmp_[sid] = None
    TIME.ready([(sid, post[sid]) for sid in cmp_])
    for sid in cmp_:
        TIME.records(res['shots'][sid], [pre[sid], post[sid]])
        cmp_[sid] = compare('fj', sid, pre[sid], post[sid], ['f1', 'f2', 'f3'] + take.more_keys(pre[sid], post[sid]), 'FIXJ.md', 'better_schema.json', later=later, hold=second_family)
    kept = {x[0] for x in later or []}
    got = judged([x[:5] for v in cmp_.values() for x in v if x[0] not in kept], minutes=CFG['judge_min'])
    spared = rest_of(got, later, [(sid, [([x for x in items if x[0] in kept], ('better',))],          # one count over the three frames
                                   lambda g, items=items: fix_verdict([(g.get(x[0]), x[5]) for x in items])[:2])
                                  for sid, items in cmp_.items()]) if later else {}
    # closure "act": the fixes that won their vote get the close look the elected versions got; {} when it is off
    worse = CLOSURE.second([(sid, pre[sid], post[sid]) for sid, items in cmp_.items() if fix_verdict([(got.get(x[0]), x[5]) for x in items])[0]])
    for sid, items in cmp_.items():
        taken, words, v = fix_verdict([(got.get(x[0]), x[5]) for x in items])
        if TIME.prefer(pre[sid], post[sid]) is pre[sid]:
            taken, words = False, 'rejected: lost a phase of the process'
        if taken and sid in worse:                  # an element passes fewer judges than before the fix: the fix is not kept
            taken, words = False, worse[sid]
        f = res['shots'][sid]
        f['fix_votes'] = dict(before=v[0], after=v[1], tie=v[2], **({'identical': v.same} if v.same else {}),
                              **({'spared': spared[sid]} if sid in spared else {}), **silent(got, items))
        tell_silent('the fix of shot ' + sid, f['fix_votes'])
        f['fix_reasons'] = [said(got.get(x[0])) for x in items]
        if not taken:
            f['fix'] = words
        else:
            f.update(version=sid + 'fix', fixed=True, fix_proof=post[sid]['proof'], blend=post[sid]['blend'], dir=post[sid]['dir'], fix='accepted')
            d0, d1 = (pre[sid]['check'] or {}).get('dof') or {}, (post[sid]['check'] or {}).get('dof') or {}
            if (d0.get('use'), d0.get('fstop')) != (d1.get('use'), d1.get('fstop')):
                f['protect'] = ['aperture']         # the accepted fix set the depth of field: the finish leaves it alone
            daily('6-fix-' + sid, Path(post[sid]['dir']) / 'check')
            take.daily(RUN, sid, post[sid]['dir'])
    recs.update(CLOSURE.rounds(res, shots, elected))    # closure "act": one more round for what every family still rejects; {} when it is off
    FLOOR.check(shots, res['shots'])               # recheck the version that goes on
    for sid, f in res['shots'].items():
        chk = read_json(Path(f['dir']) / 'check' / 'check.json', {}) if f.get('dir') else {}
        f.update(timing=chk.get('timing'), rules_failed=chk.get('rules_failed'), visible=chk.get('visible'), moving=chk.get('moving'))
        if chk.get('take'):
            f['reel'] = take.summary(f['dir'])
        log('shot', sid, 'final version', f['version'], 'fix:', f.get('fix'), f.get('fix_votes'))
    res['sessions'] = recs
    res.update(REAL.fixed(res))                     # an accepted fix beside real photographs ({} when off)
    return res


# ---------------------------------------------------------------- stage 5b: the finish of each shot
def finish_score(rows):
    """One finish against the file as it is, from (answer, flip) of every seat: None without a ballot, else (has the
    finish more 'better' votes than the file as it is, its score, the two counts)."""
    vb, vr = count(rows, 'better'), count(rows, 'more_real')
    if empty(vb) or empty(vr):
        return None
    return vb[1] > vb[0], (vb[1] - vb[0]) + .5 * (vr[1] - vr[0]), vb, vr


def finish_best(scores):
    """The finish that goes to the farm, or None: the file stays as it is. scores: [(finish, (ahead, score) or None)]
    in the order of the list of finishes. Ahead of the file as it is and the highest score; equal scores: the
    earlier finish in the list keeps the place."""
    best, top = None, 0.0
    for v, sc in scores:
        if sc and sc[0] and sc[1] > top:
            best, top = v, sc[1]
    return best


def finish_open(sid, got, by_finish, kept):
    """The finishes of a shot whose seats kept back can still change which finish goes on; the seats of the others
    are not asked. Each finish alone can still come to one of a few (ahead, score); the choice among the finishes
    is tried with every combination of those (spare.open_parts). All of them when that cannot be tried."""
    try:
        parts = []
        for v, items in by_finish:
            open_ = [x for x in items if x[0] in kept]
            def trial(filled, items=items, open_=open_):
                g = dict(got, **{x[0]: a for x, a in zip(open_, filled[0])})
                sc = finish_score([(g.get(x[0]), x[5]) for x in items])
                return sc and sc[:2]
            parts.append(spare.outcomes(trial, [([x[5] for x in open_], ('better', 'more_real'))], stops=(NoBallot,)))
        need = spare.open_parts(lambda results: finish_best([(v, json.loads(r)) for (v, _), r in zip(by_finish, results)]), parts)
        return {v for (v, _), yes in zip(by_finish, need) if yes}
    except Exception as exc:
        log('whether the seats kept back in the finishes of', sid, 'can change the choice could not be tried: they are asked;', repr(exc)[:200])
        return {v for v, _ in by_finish}


def stage_finish(fx):
    """The look pass. Each chosen shot file is saved again in a few finishes (the light of the sky against the lamps
    of the place, exposure, depth of field, the lens layer with motion blur), its middle frame is rendered the way
    the farm will render it, and each finish is compared blind with the file as it is. The finish that the judges
    find the better frame goes to the farm; when none is, the file stays as it is.
    The picture of the file as it is: the lock's stills, or, where the lock rendered those without the motion blur
    the file carries, the middle frame of the file rendered here like a finish (task lk_<shot>_asis, an empty
    finish). So both sides of the comparison are frames as the farm renders them."""
    shots = read_json(HAND / 'contracts.json')['shots']
    import shlex
    var = CFG.get('look_variants') or LOOKV
    res = dict(shots={k: dict(v) for k, v in fx['shots'].items()}, look={}, sessions=fx.get('sessions'))
    tasks, plans, asis = {}, {}, {}
    for s in shots:
        f = fx['shots'][s['id']]
        if not f.get('blend'):
            continue
        plans[s['id']] = finish_plan(s, f)
        original = locked(f['version'], s['id'])
        if not original['valid'] or original['blend'] != f['blend'] or original['dir'] != f['dir']:
            raise Refused('unverified finish source: ' + s['id'])
        b = Path(f['blend'])
        todo = dict(plans[s['id']])
        if todo and stills_sharp(original.get('check')):
            # The lock's stills are without the motion blur the file carries, and a finish is rendered with it. Like is
            # compared with like: the file as it is gets its middle frame the way the finishes get theirs.
            asis[s['id']] = todo['asis'] = dict(size=s['size'], protect=protect_of(s, f))
        for v, spec in todo.items():
            cmd = ("cd ~/work && mkdir -p out && blender -b --disable-autoexec src/%s -t 8 --python-exit-code 1 -P ~/kit/lookpass.py -- %s out/%s %s %d %d > out/log.txt 2>&1"
                   % (b.name, shlex.quote(json.dumps(spec)), b.name, s['id'], RX, RY))
            tasks[(s['id'], v)] = code_task('lk_%s_%s' % (s['id'], v), [], cmd, minutes=max(10.0, (CFG['budget'][s['size']] + 420) / 60.0),
                                            excl=True, ro=['%s:src' % b.parent], kit=KITX if CFG.get('kit') else None)
    lrecs = wait(['lk_%s_%s' % k for k in tasks]) or {}
    ask, side, later = [], {}, [] if second_wave() else None
    models = ['codex'] * 2 + (['claude'] if CFG['fable'] else [])
    for sid, spec in asis.items():
        side[(sid, 'asis')] = evidence.admit(tasks[(sid, 'asis')], lambda out: evidence.finish(out, Path(fx['shots'][sid]['blend']), spec, RX, RY))
        if not side[(sid, 'asis')]:
            log('shot', sid, ': no frame of the file as it is, rendered like the finishes: no finish is compared, the file stays as it is')

    def admitted(sid, v):
        if (sid, v) not in side:
            source = Path(fx['shots'][sid]['blend'])
            side[sid, v] = evidence.admit(tasks[sid, v], lambda out: evidence.finish(out, source, plans[sid][v], RX, RY))
        return side[sid, v]

    previews = TIME.finishes(fx, tasks, admitted, res)
    for (sid, v), d in tasks.items():
        if v == 'asis' and sid in asis:
            continue
        lockck = Path(fx['shots'][sid]['dir']) / 'check'
        ck, base = d / 'work' / 'out' / 'check', tasks[(sid, 'asis')] / 'work' / 'out' / 'check' if sid in asis else lockck
        if sid in asis and not side[(sid, 'asis')]:
            continue
        if not admitted(sid, v):
            continue
        for vi, name in enumerate(('mid_small.jpg', 'crop_c.png', 'crop_s.png')):
            pa, pb = base / name, ck / name
            if not (pa.exists() and pb.exists()):
                continue
            if vi:
                box = read_json(lockck / 'check.json')['proofs'][name]['box']
                view = crop_text(nframes(sid),box,box)
            else:
                view = 'Both show ' + frame_text(nframes(sid),'f2') + '.'
            prompt = jprompt('LOOKV.md', VIEW=view)
            for m, model in enumerate(models):
                flip = (vi + m) % 2 == 1
                left, right = (pb, pa) if flip else (pa, pb)
                nm = 'lv_%s_%s_%d_%d' % (sid, v, vi, m)
                pics = [(left, 'LEFT' + left.suffix), (right, 'RIGHT' + right.suffix)]
                question = prompt
                if previews:
                    question, pics = TIME.pair(prompt, pics, previews[sid, 'asis'], previews[sid, v], flip)
                hand((nm, question, pics, 'lookv_schema.json', model), later if later is not None and second_family(vi, model) else None)
                ask.append((nm, question, pics, 'lookv_schema.json', model, flip, sid, v))
    kept = {x[0]: x for x in later or []}
    got = judged([x[:5] for x in ask if x[0] not in kept], minutes=CFG['judge_min'])
    TIME.settle()
    lost = {(sid, v) for (sid, v), e in previews.items() if v != 'asis' and TIME.prefer(previews[sid, 'asis'], e) is previews[sid, 'asis']}
    spared = {}
    if kept:                                        # the second family's seats of a finish: asked where an answer of theirs can change the shot's finish
        need = []
        for s in shots:
            mine = [x for x in ask if x[6] == s['id']]
            by = [(v, [x for x in mine if x[7] == v]) for v in var if any(x[7] == v for x in mine)]
            if not any(x[0] in kept for x in mine):
                continue
            wanted = finish_open(s['id'], got, [(v, items) for v, items in by if (s['id'], v) not in lost], kept)
            now = [kept[x[0]] for v, items in by if v in wanted for x in items if x[0] in kept]
            left = sum(1 for x in mine if x[0] in kept) - len(now)
            if left:
                spared[s['id']] = left
            need += now
        for x in need:
            hand(x)
        if need:
            got.update(judged(need, minutes=CFG['judge_min']))
        log('finishes: seats spared, no answer of theirs could change the choice:', sum(spared.values()), '; asked after the first votes:', len(need))
    for s in shots:
        sid, rec, scores = s['id'], {}, []
        for v in var:
            items = [x for x in ask if x[6] == sid and x[7] == v]
            if (sid, v) in lost:
                rec[v] = dict(usable=False, why='lost a phase of the process')
                continue
            if sid in plans and v not in plans[sid]:
                rec[v] = dict(usable=False, why='not tried: with what is protected in this shot it equals an earlier finish')
                continue
            if not items:
                rec[v] = dict(usable=False, **({'why': 'no frame of the file as it is to compare with'} if sid in asis and not side[(sid, 'asis')] else {}))
                continue
            sc = finish_score([(got.get(x[0]), x[5]) for x in items])
            scores.append((v, sc and sc[:2]))
            if sc is None:
                rec[v] = dict(usable=False, why='no ballot')
                continue
            _, score, vb, vr = sc
            rec[v] = dict(usable=True, better=dict(asis=vb[0], finish=vb[1], tie=vb[2]), more_real=dict(asis=vr[0], finish=vr[1], tie=vr[2]),
                          score=score, reasons=[said(got.get(x[0])) for x in items], **same_note(got, items))
            tell_silent('the finish %s of shot %s' % (v, sid), rec[v])
        best = finish_best(scores)
        res['look'][sid] = dict(finishes=rec, winner=best or 'asis', protect=protect_of(s, fx['shots'][sid]),
                                **({'spared': spared[sid]} if sid in spared else {}))
        if sid in asis:                             # which frame stood for the file as it is, and what it cost
            res['look'][sid]['asis'] = dict(task='lk_%s_asis' % sid, ok=bool(side[(sid, 'asis')]),
                                            mid_frame_s=(side[(sid, 'asis')] or {}).get('mid_frame_s'))
        if best:
            d = tasks[(sid, best)]
            res['shots'][sid].update(blend=str(d / 'work' / 'out' / Path(fx['shots'][sid]['blend']).name), look=best, look_spec=var[best],
                                      finish_proof=proof_id(d / 'work/out'))
            tm = dict(res['shots'][sid].get('timing') or {})      # the farm plans with the time of the frame as it now renders
            new = float((side.get((sid, best)) or {}).get('mid_frame_s') or 0)
            if new > float(tm.get('est_frame_s') or 0):
                tm.update(est_frame_s=new, before_finish=tm.get('est_frame_s'))
                res['shots'][sid]['timing'] = tm
            if CLOSURE.mode() != 'act':
                daily('6-look-' + sid, d / 'work' / 'out' / 'check', 'mid_small.jpg')
        log('shot', sid, 'finish:', best or 'as it is', {v: (e.get('better'), e.get('more_real')) for v, e in rec.items()})
    COMPOSE.finishes(fx, res)
    take.finish_reels(shots, res, CFG, code_task, wait, Refused)
    res.update(REAL.finished(res))                  # the finish that goes to the farm beside real photographs ({} when off)
    return res


# ---------------------------------------------------------------- solo mode
def stage_solo():
    res = {}
    text = scene(team=False) + role(take.solo_role(CFG.get('solo_role') or 'SOLO.md', LONG), SOLO_MIN=CFG['solo_min'], BUDGETS=budgets_text(), HANDLE=handle_of(dict(frames=FMAX)))
    with build_files() as bf:
        d = session('solo', text, 'solo follow' if SOUND.on() else 'solo', files=bf + shared_files())
    prod('solo', d, CFG['solo_min'])
    rec = wait(['solo'])['solo']
    out, note = d / 'work' / 'out', {}
    missing = take.said(hand_over, out, note, need_regions=False) if evidence.admit(d) else 'failed solo task'
    take.refuse(missing, Refused)                   # a shot over 999 frames: the scene waits with that sentence
    if missing is not None:
        raise RuntimeError('the solo session left no usable base.py / contracts.json: %s' % missing)
    SET.mkdir(exist_ok=True)
    for p, rel in files_of(HAND):
        shutil.copyfile(p, SIM.place(SET, rel))
    with build_files() as bf:
        protected = {Path(rel).name for _, rel in bf} | {Path(p).name for p in CFG.get('shared') or []}
    for p in out.glob('*.py'):
        if p.name not in protected and compiles(p):
            shutil.copyfile(p, SET / p.name)
    got = carry.collect(out, SET, ('data',) if SIM.on() else (), CFG['sim_data_mb'], log)      # the folders the author's modules read travel with them
    if got['files'] or got['left']:
        note['carried'] = dict(files=sorted(got['files']), left=got['left'])
    if (out / 'ambience.wav').exists() and not SOUND.on():
        copy_into(out / 'ambience.wav', RUN / 'sound' / 'ambience.wav')
    res.update(SIM.solo())                          # a data-led scene: the author's program is run again and that run's data is used
    con = read_json(HAND / 'contracts.json')
    log('solo: rc', rec.get('rc'), 'modules', sorted(p.name for p in SET.glob('*.py')), note)
    res.update(solo=rec, note=note, modules=sorted(p.name for p in SET.glob('*.py')))
    # Solo still needs a delivered, working module for each contracted shot.
    baselines = COMPOSE.save('solo', con['shots'])
    cands = {}
    for s in con['shots']:
        if not author(s['id'] + 's', s['id']):
            raise Refused('no successful solo author for ' + s['id'])
        lock(s['id'] + 's', s['id'], shot_files(SET, s['id']), s['size'])
    wait(['lock_%ss' % s['id'] for s in con['shots']])
    COMPOSE.locks([(s['id'], s['id'] + 's', None) for s in con['shots']], baselines=baselines)
    for s in con['shots']:
        cands[s['id']] = [locked(s['id'] + 's', s['id'])]
    res['shots'], res['locked'] = review(con['shots'], cands)
    fx = dict(shots={})
    for s in con['shots']:
        win = res['shots'][s['id']]['winner']
        f = dict(version=win, fixed=False, election=res['shots'][s['id']]['receipt'])
        if win:
            info = res['locked'][s['id']][win]
            if info.get('reel'):
                f['reel'] = info['reel']
            chk = read_json(Path(info['dir']) / 'check' / 'check.json', {})
            f.update(blend=info['blend'], dir=info['dir'], timing=chk.get('timing'), rules_failed=chk.get('rules_failed'),
                     visible=chk.get('visible'), moving=chk.get('moving'))
        fx['shots'][s['id']] = f
    res['final'] = fx
    return res


# ---------------------------------------------------------------- the farm
import farmprice  # noqa: E402  (what frames cost, before the farm and while it runs)


def farm_inputs(shots, fx):
    # Recheck successful authors and the actual elected bytes, even on stage replay.
    SIM.gate(shots, fx)                             # a data-led scene: set/, every chosen lock and finish still hold the chosen data
    COMPOSE.gate(fx)
    MEDIUM.gate(shots, fx)
    if REVISE.on():                                 # a continued scene: the adoption record and the revisions' locks (revise.py)
        TIME.gate(fx)
        return REVISE.farm_inputs(shots, fx)
    solo = CFG['mode'] == 'solo'
    election = read_json(RUN / 'stage' / ('1-solo.json' if solo else '4-shots.json'), {})
    TIME.gate(election, fx)
    hashes = {}
    for shot in shots:
        sid = shot['id']
        f = fx['shots'].get(sid) or {}
        r = election.get('shots', {}).get(sid) or {}
        winner = r.get('winner')
        names = [c['name'] for c in r.get('candidates', []) if c.get('valid') and not c.get('fallback')]
        candidates = {n: locked(n, sid) for n in names}
        eligible = require_authors(sid, candidates.values())
        if 'receipt' in r or 'election' in f:
            expected = lib.fingerprint({k: v for k, v in r.items() if k != 'receipt'})
            if r.get('receipt') != expected or f.get('election') != expected:
                raise Refused('changed shot election for ' + sid)
            for row in r['candidates']:
                if row['name'] in eligible and candidates[row['name']]['proof'] != row['proof']:
                    raise Refused('changed candidate evidence for ' + row['name'])
        if SECOND:
            winner = second.choice(SECOND, sid, winner, eligible, f, Refused)
        base = OWNER.baseline(sid, f, r, candidates.get(winner))
        version = sid + 'fix' + str(f.get('fix_round') or '') if f.get('fixed') and not solo else (base or {}).get('name')     # fix_round: a later round of fixing (closure.py)
        if winner not in eligible or version != f.get('version'):
            raise Refused('no elected author for ' + sid)
        final = base if version == base['name'] else locked(version, sid)
        if not final['valid'] or f.get('dir') != final['dir']:
            raise Refused('lost elected lock for ' + sid)
        if f.get('fixed') and (final['proof'] != f.get('fix_proof')
                               or new_failures(base['check'], final['check'])):
            raise Refused('changed fix evidence for ' + sid)
        if f.get('fixed'):
            OWNER.final(sid, final)
        source = Path(final['blend'])
        approved = source
        report = final['check']
        if f.get('look'):
            tag = f['look']
            spec = finish_plan(shot, f).get(tag)
            if not spec:
                raise Refused('finish %s is not one of the finishes of %s' % (tag, sid))
            d = S / ('lk_%s_%s' % (sid,tag))
            report = evidence.admit(d, lambda out: evidence.finish(out, source, spec, RX, RY))
            approved = d / 'work/out' / source.name
            if report and f.get('finish_proof') != proof_id(approved.parent):
                raise Refused('changed finish evidence for ' + sid)
        if not report or f.get('blend') != str(approved):
            raise Refused('unverified farm file for ' + sid)
        hashes[sid] = report['blend_sha256']
    return hashes


def check_plan(plan, shots, hashes, fx):
    groups = plan['groups']
    if plan.get('lost') or [(g['sid'], g['blend'], g.get('version'), g.get('sha256')) for g in groups] != [
            (sid, fx['shots'][sid].get('blend'), fx['shots'][sid]['version'], h) for sid, h in hashes.items()]:
        raise Refused('farm plan changed')
    if REVISE.on():
        REVISE.check_plan(groups, fx)
    for group, shot in zip(groups, shots):
        if group.get('adopted'):                    # the delivered frames of the whole shot, whatever farm_frames says
            continue
        pick = picks(shot)
        if (group.get('pick') != (pick or None) or group.get('length') != shot['frames']
                or group['frames'] != (len(pick) or shot['frames'])):
            raise Refused('farm frame list changed')
    return groups


def picks(shot):
    return take.picks(CFG, shot)


def handle_of(shot):
    """Extra frames to render before the first and after the last frame of a shot, so that a cut can lengthen it:
    `handle` of the shot's contract, else of the config (0: none). Chosen frames (farm_frames) have none."""
    if picks(shot):
        return 0
    try:
        h = shot.get('handle')
        return max(0, min(farmprice.MAX_HANDLE, int(CFG.get('handle') or 0 if h is None else h)))
    except (TypeError, ValueError):
        return 0


def price_of(shot, f, asis=None):
    """(seconds, source) of one frame of a shot on the farm, from what is on disk for its chosen version `f` (an entry
    of a stage's `shots`, or dict(dir=...) of a lock): the render time of the middle frame as the farm renders it, of
    the finish when a finish won, else `asis` (the frame of the file as it is that the finish stage rendered like a
    finish), else of the lock check. A lock that rendered its stills without the motion blur of its file timed the
    frame once more with it (source 'timed'); where it could not, the still gives a floor (source 'still'). Without
    any of these, the check's estimate; then the budget."""
    if f.get('dir') and (read_json(Path(f['dir']) / 'check' / 'check.json', {}) or {}).get('take'):
        long = take.price(shot['id'], f)            # a long take: the mean of the three frames its lock timed, not one middle frame
        if long:
            return farmprice.opening(timed=long)
    mid = still = timed = None
    if f.get('look') and f.get('blend'):
        mid = (read_json(str(f['blend']) + '.json', {}) or {}).get('mid_frame_s')
    if farmprice.good(mid) is None:
        mid = asis
    if farmprice.good(mid) is None and f.get('dir'):
        ck = read_json(Path(f['dir']) / 'check' / 'check.json', {}) or {}
        mid, still = (None, ck.get('mid_frame_s')) if stills_sharp(ck) else (ck.get('mid_frame_s'), None)
        if still is not None and (ck.get('farm_frame') or {}).get('by') == 'frame':
            timed = ck['farm_frame'].get('seconds')
    return farmprice.opening(mid, (f.get('timing') or {}).get('est_frame_s'), CFG['budget'].get(shot.get('size'), CFG['budget']['medium']), still, timed)


def asis_s(fx, sid):
    """Seconds of the middle frame of a shot's file as it is, rendered like a finish at the finish stage; else None."""
    return ((((fx or {}).get('look') or {}).get(sid) or {}).get('asis') or {}).get('mid_frame_s')


def priced(versions, fx=None):
    """[(shot id, frames, seconds per frame, source, extra frames each side)] for the forecast. versions: {sid: f};
    fx: the result of the finish stage, when there is one."""
    rows = []
    for s in read_json(HAND / 'contracts.json', {}).get('shots', []):
        f = versions.get(s['id'])
        if f and (f.get('dir') or f.get('blend')) and not REVISE.stands(f):   # a shot without a version is not rendered, nor one whose delivered frames stand
            secs, source = price_of(s, f, asis_s(fx, s['id']))
            rows.append((s['id'], len(picks(s)) or s['frames'], secs, source, handle_of(s)))
    return rows


def farm_layout(groups):
    """[(first chunk, chunks, frames per chunk)] per group, as stage_farm lays the chunks out."""
    out, ci = [], 0
    for g in groups:
        per = farmprice.chunk_frames(g['expect_s'])
        n = 0 if g.get('adopted') else -(-(len(g.get('pick') or ()) or g['frames']) // per)      # adopted: its frames are there, it has no chunk
        out.append((ci, n, per))
        ci += n
    return out


def farm_book(groups, shots, fx, farm=None):
    """The prices of an opening farm (farm/price.json): what the workers and the node supply go by."""
    farm = farm or FARM
    by = {s['id']: s for s in shots}
    try:
        opened = [(0.0, 'adopted') if g.get('adopted') else price_of(by[g['sid']], fx['shots'][g['sid']], asis_s(fx, g['sid'])) for g in groups]
    except Exception as e:                          # a price is not worth a farm: go by the plan
        log('farm: no measured price, the plan\'s is used:', repr(e))
        opened = [(float(g['expect_s']), 'estimate') for g in groups]
    book = farmprice.Book(farm, groups, opened, farm_layout(groups), order='name' if CFG.get('farm_order') == 'name' else 'spread')
    try:
        write_json(farm / 'price.json', book.look())
    except Exception as e:                          # without the file the queue serves chunks by name, at the plan's seconds
        log('farm: price.json not written:', repr(e))
    return book


def farm_evidence(groups):
    """evidence.farm on this run's frames. In a continued scene (config adopt) a frame that is not as the adoption
    record lists it does not fail the scene: it waits, and the delivered scene is still there to copy the frame from."""
    if (FARM / 'look.json').is_file():
        lookfarm.resume_swap(FARM, CFG, groups)
    try:
        return evidence.farm(FARM / 'out', groups, [RX, RY])
    except (ValueError, OSError, KeyError, TypeError) as e:        # a frame that is not as recorded; a receipt that is gone or cannot be read
        if not REVISE.on():
            raise
        raise Refused('%s' % (e if isinstance(e, ValueError) else 'bad farm evidence: %r' % e), resume=['if a delivered frame was changed: move the picture and its receipt out of %s, then python3 %s %s '
                                        'copies it again from the delivered scene' % (FARM / 'out', c2vtree.find('adopt.py'), RUN)]) from e


def farm_event(ev, **kw):
    """One line in the film's event file (records.py). A record never stops the work it records."""
    try:
        lib.records.event(RUN, ev, **kw)
    except Exception:
        pass


def farm_need(book):
    """Look at what has come back, price again, and write it down: farm/price.json and RUN/farm_need.json. A price
    is not worth a farm: when it cannot be made, the need is the plan's, as it was before prices were kept."""
    opened = lib.read_stamp(FARM / 'open') if (FARM / 'open').exists() else None
    try:
        rec = book.look()
        write_json(FARM / 'price.json', rec)
        need = farmprice.need(rec, book.groups, opened)
    except Exception as e:
        log('farm: no price, the plan\'s is used:', repr(e))
        n = sum(g['frames'] for g in book.groups)
        h = sum(g['expect_s'] * g['frames'] for g in book.groups) / 3600
        need = dict(frames=n, gpu_hours=h, opened=opened, plan_gpu_hours=h, now_gpu_hours=h, remaining_gpu_hours=h, remaining_frames=n,
                    handle_frames=0, handle_gpu_hours=0.0, handle_remaining_gpu_hours=0.0, source=dict(estimate=n), ratio=None,
                    updated=time.time())
    write_json(RUN / 'farm_need.json', need)
    return need


def stage_farm(fx):
    from fq import chunk_name, Queue
    ahead.directories(FARM)
    shots = read_json(HAND / 'contracts.json')['shots']
    hashes = farm_inputs(shots, fx)
    old = read_json(FARM / 'plan.json') if (FARM / 'open').exists() else None
    if old:                                        # the scheduler was restarted while the farm was running
        groups, total, ci = old['groups'], sum(g['frames'] for g in old['groups']), old.get('chunks', 0)
        lost = old.get('lost') or []
        check_plan(old, shots, hashes, fx)
        book = farm_book(groups, shots, fx)
        log('farm: picking up the queue that is already open')
    else:
        groups, lost = ahead.groups_for(globals(), shots, fx, hashes), []
        by = {s['id']: s for s in shots}
        for sid, a, h in farmprice.plan_handles(groups, [REVISE.handle(g['sid']) if g.get('adopted') else handle_of(by[g['sid']]) for g in groups]):
            log('farm: shot %s gets %d extra frames each side, not %d: its pictures would meet those of the shot beside it' % (sid, h, a))
        if REVISE.on():
            REVISE.make_room(groups)                # the delivered frames of the shots that are rendered again go to farm/delivered
        write_json(FARM / 'plan.json', dict(groups=groups, created=time.time(), lost=lost))
        (FARM / 'stale').mkdir(exist_ok=True)
        for name in os.listdir(FARM / 'todo'):      # chunks of a start that did not get as far as opening the farm
            os.rename(FARM / 'todo' / name, FARM / 'stale' / ('%d-%s' % (int(time.time()), name)))
        plan = dict(groups=groups, created=None, chunks=0, lost=lost)
        if TIME.minutes():
            plan['time'] = True
        if lookfarm.on(CFG):
            plan['look_after'] = True       # the farm omits a layer that only the later pass supplies
        kept = ahead.join(globals(), plan) if CFG.get('lock_queue') or (FARM / 'importing').exists() else set()
        total, ci = ahead.chunks(FARM, groups, farm_layout(groups), kept)
        plan.update(created=time.time(), chunks=ci)
        write_json(FARM / 'plan.json', plan)
        forecast_from(fx['shots'], time.time(), '6-farm', fx=fx)                  # the last word before farm_need.json takes over
        book = farm_book(groups, shots, fx)        # the prices are there before the first worker looks
        for name in os.listdir(FARM / 'late'):
            os.rename(FARM / 'late' / name, FARM / 'stale' / ('%d-%s' % (int(time.time()), name)))
        for gi, g in enumerate(groups):            # extra frames: one chunk per shot, never in todo/
            if g.get('handle') and not g.get('adopted'):
                ids = farmprice.handle_ids((gi + 1) * 1000, g['frames'], g['handle'])
                (FARM / 'late' / chunk_name(gi, ci + gi, book.opened[gi][0] * len(ids), late=True)).write_text(
                    json.dumps(dict(frames=ids, group=[gi, g['sid']], handle=g['handle'])))
        write_json(FARM / 'open', time.time())
        (FARM / 'importing').unlink(missing_ok=True)
    need = farm_need(book)
    extra = {x for gi, g in enumerate(groups) for x in farmprice.handle_ids((gi + 1) * 1000, g['frames'], int(g.get('handle') or 0))}
    farm_event('price', what='resumed' if old else 'open', frames=total, gpu_hours=need['gpu_hours'], plan_gpu_hours=need['plan_gpu_hours'], source=need['source'],
               handle_gpu_hours=need['handle_gpu_hours'])
    log('farm: %d frames in %d chunks, expected %.1f GPU hours (%.1f at the plan\'s price); price from %s%s' % (
        total, ci, need['gpu_hours'], need['plan_gpu_hours'], need['source'],
        '; %d extra frames, %.1f GPU hours, when nothing else waits' % (len(extra), need['handle_gpu_hours']) if extra else ''))
    t0, last, last_n, stall = lib.read_stamp(FARM / 'open'), 0.0, -1, time.time()
    # A scheduler can live less than four hours. Only another receipt (or a new
    # farm) restarts this outer clock, even when workers come and go.
    progress = FARM / 'progress.json'
    seen = read_json(progress, {}) or {}
    SOUND.begin(fx)                                # config sound "follow": the sound sessions start beside the farm
    while True:
        SOUND.step()                               # and are moved on a little at every look at the farm; nothing is waited for
        n = sum(1 for x in os.listdir(FARM / 'out') if x.endswith('.json') and not x.startswith('.')
                and not (extra and x[:-5].isdigit() and int(x[:-5]) in extra))
        now = time.time()
        alive = sum(1 for p in (FARM / 'workers').glob('*.hb') if lib.fresh(p, now))
        if n != last_n or not alive:
            # Without a worker the farm is not stuck, it waits its turn: the GPUs of a pool render the farms of its
            # runs one after the other. (A run that waited 30 minutes behind two others was once failed for it.)
            stall, last_n = now, n
        if seen.get('open') != t0 or seen.get('frames') != n:
            seen = dict(open=t0, frames=n, since=t0 if not n else now)
            write_json(progress, seen)
        if now - last > 60 or n >= total:
            last = now
            log('farm: %d/%d frames, %d workers, %d GPUs rejected' % (n, total, alive, len(os.listdir(FARM / 'bad'))))
            try:                                    # the price of what is left, from the frames that came back
                was, need = need, farm_need(book)
                if abs(need['now_gpu_hours'] - was['now_gpu_hours']) > .05 * was['now_gpu_hours']:
                    log('farm: priced again, %.2f GPU hours in all (opening %.2f), %.2f left; from %s' % (
                        need['now_gpu_hours'], need['gpu_hours'], need['remaining_gpu_hours'], need['source']))
                    farm_event('price', what='again', frames=total, back=n, gpu_hours=need['gpu_hours'], now_gpu_hours=need['now_gpu_hours'],
                               remaining_gpu_hours=need['remaining_gpu_hours'], source=need['source'], ratio=need['ratio'])
            except Exception as e:                  # the farm goes on at the last price
                log('farm: could not price again:', repr(e))
            if not alive and n < total:
                # Workers return the chunks of dead workers when they claim one. When the last workers died together
                # (their node was killed) and the queue is empty, nobody is left to do it and no node sees work.
                try:
                    back = Queue(FARM, 'sched').requeue_dead()
                    if back:
                        log('farm: chunks of dead workers back in the queue:', back)
                except OSError as e:
                    log('farm: could not look for chunks of dead workers:', repr(e))
        if n >= total:
            break
        if now - stall > 1800:
            raise RuntimeError('the farm made no progress for 30 minutes with workers on it (%d/%d frames)' % (n, total))
        if now - seen['since'] > 4 * 3600:
            write_json(progress, dict(seen, since=now))     # a start after this error (somebody looked) waits four hours anew
            raise RuntimeError('no GPU returned a frame of this farm for four hours (%d/%d frames)' % (n, total))
        time.sleep(5)
    farm_evidence(groups)
    (FARM / 'closed').write_text(str(time.time()))
    SOUND.closed()                                 # the first close is kept: the film waits for the sound from then, not from a later start
    recs = []
    for p in (FARM / 'records').glob('*.jsonl'):
        for line in open(p):
            try:
                recs.append(json.loads(line))
            except ValueError:
                pass
    pub = [x for x in recs if x.get('published') and not x.get('handle')]
    real = {g['sid']: [x['render_s'] for x in pub if x['shot'] == g['sid']] for g in groups}
    price = dict(plan_gpu_h=need['plan_gpu_hours'], open_gpu_h=need['gpu_hours'], real_gpu_h=sum(map(sum, real.values())) / 3600,
                 by_shot={g['sid']: dict(plan_s=g['expect_s'], open_s=book.opened[gi][0], source=book.opened[gi][1], frames=len(real[g['sid']]),
                                         real_s=float(np.mean(real[g['sid']])) if real[g['sid']] else None) for gi, g in enumerate(groups)})
    rows = [(v['frames'], v['open_s'], v['real_s']) for v in price['by_shot'].values() if v['real_s']]
    price.update(open_error=farmprice.error(rows), plan_error=farmprice.error([(v['frames'], v['plan_s'], v['real_s'])
                                                                              for v in price['by_shot'].values() if v['real_s']]),
                 priced_low=sorted(sid for sid, v in price['by_shot'].items() if v['real_s'] and v['open_s'] < v['real_s']))
    more = dict(price=price)
    if extra:                                      # asked for; what comes is in farm/handles and in the film stage's record
        more['handle'] = {g['sid']: g['handle'] for g in groups if g.get('handle')}
    short = {g['sid']: dict(asked=g['handle_asked'], planned=int(g.get('handle') or 0)) for g in groups if g.get('handle_asked')}
    if short:                                      # shots that could not have what was asked: the picture numbers of a neighbour
        more['handle_short'] = short
    return dict(more, frames=total, chunks=ci, lost_shots=lost, wall_min=(time.time() - t0) / 60, render_gpu_h=sum(x['render_s'] for x in pub) / 3600,
                frame_gpu_h=sum(x['total_s'] for x in pub) / 3600, workers=len({x['wid'] for x in pub}), nodes=len({x['node'] for x in pub}),
                rejected=[dict(frame=x['frame'], reason=x['rejected'], wid=x['wid']) for x in recs if x.get('rejected')],
                duplicates=sum(1 for x in recs if x.get('published') is False),
                render_s_by_shot={g['sid']: float(np.mean([x['render_s'] for x in pub if x['shot'] == g['sid']] or [0])) for g in groups},
                samples_by_shot={g['sid']: int(max([x['samples'] for x in pub if x['shot'] == g['sid']] or [0])) for g in groups})


# ---------------------------------------------------------------- the clip
def sound_ok(path, want, follow=False):
    try:
        with wave.open(str(path)) as w:
            rate, ch, width, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
            a = np.frombuffer(w.readframes(n), np.int16).astype(np.float32) / 32768 if width == 2 else None
            if a is not None and len(a) != n * ch:
                raise EOFError('short ambience: %d of %d sample frames' % (len(a) // ch, n))
        info = dict(rate=rate, channels=ch, bits=width * 8, seconds=n / rate)
        if a is not None and len(a):
            info.update(peak_dbfs=float(20 * np.log10(max(np.abs(a).max(), 1e-9))), rms_dbfs=float(20 * np.log10(max(np.sqrt((a ** 2).mean()), 1e-9))))
        if follow:
            # The sealed take has passed the sound check. A brief event can have arbitrarily low whole-clip RMS.
            info['ok'] = bool(rate == 48000 and ch == 2 and width == 2 and n == round(want * rate)
                              and len(a) == 2 * n and a.any())
        else:
            info['ok'] = bool(a is not None and abs(info['seconds'] - want) < .25 and info.get('rms_dbfs', -99) > -60 and info.get('peak_dbfs', 0) <= 0)
        return info
    except Exception as e:
        return dict(ok=False, error=repr(e))


def jumps_of(steps):
    """Frames where the picture changes far more than in the frames around it. steps: [(frame id, mean change of
    the frame's thumbnail from the frame before)] inside shots. A step counts when it is six times the usual step
    of its own shot and of its four neighbours, and at least 1 % of full scale: a fast shot, where every step is
    large, has no jumps; one frame that pops has one (two, when the picture pops back)."""
    by_shot, out = {}, []
    for b, d in steps:
        by_shot.setdefault(b // 1000, []).append((b, d))
    for ss in by_shot.values():
        ds = [d for _, d in ss]
        m = float(np.median(ds))
        for i, (b, d) in enumerate(ss):
            near = [ds[j] for j in (i - 2, i - 1, i + 1, i + 2) if 0 <= j < len(ds)]
            ref = max(m, float(np.median(near)) if near else 0.0)
            if d > 0.01 and d > 6 * ref:
                out.append(b)
    return out


def stage_film(farm):
    film = RUN / 'film'
    seq = film / 'seq'
    seq.mkdir(parents=True, exist_ok=True)
    plan = read_json(FARM / 'plan.json')
    over = LANES.printed(plan)                      # frames with graphics that won their blind comparison, by file name ({}: none)
    if any(g.get('pick') for g in plan['groups']):  # only chosen frames were rendered (an arm that is judged, not shown)
        (RUN / 'dailies' / '7-final').mkdir(parents=True, exist_ok=True)
        n = 0
        for gi, g in enumerate(plan['groups']):
            for f in g['pick'] or range(1, g['length'] + 1):     # (a shot shorter than every chosen frame was rendered whole)
                src = FARM / 'out' / ('%04d.png' % ((gi + 1) * 1000 + f))
                if src.exists():
                    n += 1
                    if f in (1, (1 + g['length']) // 2, g['length']):
                        shutil.copyfile(src, RUN / 'dailies' / '7-final' / ('%s_f%03d.png' % (g['sid'], f)))
        log('only chosen frames were rendered (farm_frames): no clip is cut;', n, 'frames present')
        return dict(frames=n, partial=True, files={}, sound=dict(ok=False, error='no clip'), final_check=dict(frames_present=n))
    k, order, missing = 0, [], []
    for gi, g in enumerate(plan['groups']):
        for f in range(1, g['frames'] + 1):
            k += 1
            link = seq / ('%06d.png' % k)
            if link.is_symlink() or link.exists():
                link.unlink()
            src = FARM / 'out' / ('%04d.png' % ((gi + 1) * 1000 + f))
            src = over.get(src.name, src)
            if not src.is_file() or src.is_symlink() or not src.stat().st_size:
                missing.append('%s f%d' % (g['sid'], f))
            os.symlink(src, link)
            order.append((gi + 1) * 1000 + f)
    if missing:
        raise RuntimeError('%d frames are missing or empty after the farm closed: %s' % (len(missing), ', '.join(missing[:12])))
    import master                                   # the encode and its check are the film driver's too (master.py)
    dur = k / 24
    late = SOUND.settle(film, k)                    # config sound "follow": the late sound is decided here, within its wait; None otherwise
    snd = RUN / 'sound' / 'ambience.wav'
    published = late is not None and late['state'] == 'published'
    sinfo = deliver.scene_sound(CFG, snd, dur, lambda p, s: sound_ok(p, s, follow=published))
    if published and not sinfo['ok']:
        raise lib.QuestionChanged('the published follow mix is no longer usable')
    fade = master.fades(dur) if CFG.get('fades', True) else None
    res = dict(frames=k, seconds=dur, sound=sinfo, files={})
    if late is not None:
        res['sound_follow'] = late
    # the sound under the picture has the picture's length to the sample: the scene's track cut or filled to it, or
    # silence when the scene has no usable track (said in `sound`, as before), so that every master has a sound stream
    track, peak = film / 'sound.wav', None
    if sinfo['ok']:
        sinfo['fit'] = deliver.audio(CFG, film, 'fit ambience', 'the scene track could not be fitted', lambda: master.exact_wav(snd, track, k, FF))
        peak = sinfo['fit']['peak']
    else:
        master.save_wav(track, np.zeros((k * master.PER_FRAME, 2), np.float32))
    width, height = read_json(HAND / 'contracts.json').get('resolution', CFG['res'])
    for name, wide, crf in (('film_4k.mp4', None, 16), ('film_1080.mp4', 1920, 20)):
        def one():                                   # one try: the encode, and the check that reads it back
            rec = master.encode(FF, seq / '%06d.png', track, film / name, k, crf, fade=fade, width=wide, audio_rate='192k')
            if rec['rc'] == 0:                       # read it back: the pictures, the sound to the sample, the colour tags
                chk = master.check(FF, film / name, k, sound=True, size=[width, height] if wide is None else list(evidence.thumbnail(width, height, wide)),
                                   source_peak=peak)
                rec['check'] = {a: chk.get(a) for a in ('frames', 'pairs', 'colour', 'size', 'peak_db')}
                if not chk['ok']:
                    rec.update(rc=1, error='the file is not the master that was meant: ' + '; '.join(chk['problems']))
            return rec
        # a try that fails is made once more (config finish_retry); config master_peak: the sound of the encoded file is
        # measured, and with "fix" encoded again from a quieter track while it is over the ceiling (deliver.py)
        res['files'][name] = deliver.master(film / name, one, track, k, '192k', CFG, log=log)
        log('encode', name, res['files'][name])
    if published:
        SOUND.in_film(res, snd, track, film, FF)    # config sound "follow": the film carries the mix the check passed (the WAV sample for sample, each master decoded and compared), or the scene stops
    # final check from the farm's own per-frame records: frozen or jumping frames inside a shot
    thumbs = {}
    for p in (FARM / 'records').glob('*.jsonl'):
        for line in open(p):
            try:
                x = json.loads(line)
            except ValueError:
                continue
            if x.get('published'):
                thumbs[x['frame']] = np.array(x['thumb'], np.float32)
    steps = [(b, float(np.abs(thumbs[a] - thumbs[b]).mean())) for a, b in zip(order, order[1:]) if a // 1000 == b // 1000 and a in thumbs and b in thumbs]
    med = float(np.median([d for _, d in steps])) if steps else 0.0
    res['final_check'] = dict(frames_present=sum(1 for f in order if (FARM / 'out' / ('%04d.json' % f)).exists()),
                              frozen_frames=[b for b, d in steps if d < 1e-5], median_step=med, jumps=jumps_of(steps))
    for gi, g in enumerate(plan['groups']):          # three frames of each shot for the dailies
        (RUN / 'dailies' / '7-final').mkdir(parents=True, exist_ok=True)
        for f in (1, (1 + g['frames']) // 2, g['frames']):
            src = FARM / 'out' / ('%04d.png' % ((gi + 1) * 1000 + f))
            if src.exists():
                shutil.copyfile(src, RUN / 'dailies' / '7-final' / ('%s_f%03d.png' % (g['sid'], f)))
    res['lost_shots'] = plan.get('lost') or []
    if any(g.get('handle') or g.get('handle_asked') for g in plan['groups']):  # the extra frames there are now (more may come: farm/handles/)
        from fq import handles
        res['handles'] = handles(FARM, plan)
    bad = [n for n, v in res['files'].items() if v['rc'] != 0 or not (film / n).exists() or (film / n).stat().st_size < 2000]
    if bad:                                          # the frames are all there (a film driver can still cut them), the clip is not
        write_json(RUN / 'film' / 'encode_failed.json', res)
        raise RuntimeError('encoding failed for %s: %s' % (bad, (res['files'][bad[0]].get('error') or 'empty file')[-300:]))
    return res


def forecast(at, shots=None, timing=None, rows=None, stage='start', how='limits', frm=None):
    """Tell the node supply how many GPU hours of frames this run will ask for, and about when: first from the time
    budgets, then, from the moment the shots are locked, from the render time measured on the chosen files (rows,
    see priced), again after the fix, after the finish and with the plan. `stage` says which of them wrote it and
    `source` what its price is made of (docs/FARM.md)."""
    if (FARM / 'open').exists() or rows == []:      # (no chosen file to price: the forecast before stays)
        return
    if take.held(RUN, CFG):                         # config farm_hold: no node is ordered for a farm that nobody has said go to
        return
    nf = len(CFG.get('farm_frames') or []) or CFG['frames']
    more = dict(stage=stage, written=time.time())
    if rows is not None:
        secs = sum(n * t for _, n, t, _, _ in rows)
        sources = {}
        for _, n, _, source, _ in rows:
            sources[source] = sources.get(source, 0) + n
        more.update(source=sources, frames=sum(n for _, n, _, _, _ in rows),
                    handle_gpu_hours=sum(2 * h * t for _, _, t, _, h in rows) / 3600,
                    by_shot={sid: dict(frames=n, frame_s=round(t, 3), source=source) for sid, n, t, source, _ in rows})
        measured = any(k != 'budget' for k in sources)   # as before: from the chosen versions, not from the time budgets
    elif timing is None:
        secs = sum(nf * CFG['budget'][s] for s in (SIZES if shots is None else [x['size'] for x in shots]))
        more['frames'] = nf * len(SIZES if shots is None else shots)
        if FREE and shots is None:
            secs, more['frames'] = FTOTAL * CFG['budget']['medium'], FTOTAL
        more['source'] = dict(budget=more['frames'])
        measured = False
    else:
        secs = sum((len(CFG.get('farm_frames') or []) or n) * float(t) for n, t in timing)
        measured = True
    more['source'] = dict(more.get('source') or {}, at=how)        # how the opening time was made: limits, measured, now
    if frm:
        more['at_from'] = frm
    write_json(RUN / 'farm_forecast.json', dict(more, gpu_hours=secs / 3600, at=at, measured=measured))
    farm_event('forecast', stage=stage, gpu_hours=secs / 3600, at=at, frames=more.get('frames'), source=more.get('source'), measured=measured)


def forecast_from(versions, at, stage, how='now', frm=None, fx=None):
    """The forecast from the files chosen so far ({shot id: version}). A forecast is not worth a scene."""
    try:
        forecast(at, rows=priced(versions, fx), stage=stage, how=how, frm=frm)
    except Exception as e:
        log('forecast at', stage, 'not written:', repr(e))


def lock_record(sh):
    """What this run measured of its own lock checks and shot authors: ([seconds a lock check took from the moment it
    was handed out], [the share of its time limit an author's session used]). The fix stage ends with the slowest
    lock check of the fixed shots and the finish with renders of the same kind, so these say when the farm will
    open better than the stages' time limits do (farmprice.opens_in)."""
    locks, shares = [], []
    try:
        names = [c['name'] for r in sh['shots'].values() for c in r.get('candidates', [])] + [sid + 'fix' for sid in sh['shots']]
        for n in names:
            d, t = read_json(RUN / 'q' / 'done' / ('lock_%s.json' % n), {}) or {}, read_json(RUN / 'tasks' / ('lock_%s.json' % n), {}) or {}
            if d.get('end') and (t.get('born') or d.get('start')):
                locks.append(float(d['end']) - float(t.get('born') or d['start']))
            d, t = read_json(RUN / 'q' / 'done' / (n + '.json'), {}) or {}, read_json(RUN / 'tasks' / (n + '.json'), {}) or {}
            if d.get('start') and d.get('end') and t.get('minutes'):
                shares.append((float(d['end']) - float(d['start'])) / (60 * float(t['minutes'])))
    except Exception as e:                          # then the forecast goes by the limits
        log('no measured lock checks for the forecast:', repr(e))
    return locks, shares


def pilots_end():
    """After the film: what the pilots found, as far as it has come. The motion measure started before the edit; it
    is waited for at most pilot_motion_wait_min minutes from here. What comes later stays in its task's folder and
    is taken in by `python3 checks/pilots.py RUN`."""
    if not piloted():
        return
    limit = time.time() + 60 * float(CFG.get('pilot_motion_wait_min', 2))
    if (RUN / 'tasks' / 'pilot_motion.json').exists():
        while not (Q / 'done' / 'pilot_motion.json').exists() and time.time() < limit:
            time.sleep(2)
    log('pilots:', pilots.finish(RUN, CFG, log=log))


def ways_on(exc):
    """How a scene that waits goes on, the likeliest way first."""
    if getattr(exc, 'only', False):                 # a refusal that names every way on itself (take.py)
        return list(exc.resume)
    st = NOW['stage'] or 'the first stage'
    ways = list(getattr(exc, 'resume', ()))
    if isinstance(exc, NoBallot):
        ways.append('the judges of this contest gave no valid answer and --resume asks nobody again: see sched.log for the '
                    'reason (an account, pictures that did not arrive), then make the stage again')
    elif isinstance(exc, lib.NoHome):
        ways.append('the run has used up its prepared session homes: python3 %s %s --hi N --med N --resume adds homes and lets '
                    'the run go on (without a number it says how many each pool has left)' % (c2vtree.find('morehomes.py'), RUN))
    elif isinstance(exc, lib.QuestionChanged):
        ways.append('the inputs of a task that was already answered have changed: put them back as they were, then '
                    'python3 %s %s --resume; or make the stage again' % (HERE / 'gate.py', RUN))
    else:
        ways.append('when the cause is repaired: python3 %s %s --resume (a node of the pool starts the scheduler; stage %s starts '
                    'again and keeps what is still valid)' % (HERE / 'gate.py', RUN, st))
    back = '4-shots' if st in runnames.SHOT_STAGES else '6-farm' if st in runnames.FARM_STAGES else '5-revise' if st == '5-revise' else None
    if SECOND and back == '4-shots':
        return ways + ['to change this selection, use second.py on the original scene with a new name']
    if back and CFG['mode'] != 'solo' or back == '6-farm':
        ways.append('to make the work again from stage %s: python3 %s %s --from %s (it takes this marker away, and a node of the '
                    'pool starts the scheduler)' % (back, HERE / 'redo.py', RUN, back))
    return ways


def main():
    marker = RUN / gate.MARKER
    if marker.exists() and '--resume' not in sys.argv:
        print('scene waits, see %s (go on with --resume)' % marker)
        return gate.EXIT
    try:
        lib.init(RUN, TERM)
    except lib.release.Mismatch as exc:             # other code than the run was pinned to: nothing is written into the run
        print(exc, file=sys.stderr, flush=True)
        return 78
    was = gate.resume(RUN)
    if was is not None:
        log('resumed; the scene waited at stage', was.get('stage'), 'because:', was.get('reason'))
    log('scheduler starts; config', CFG)
    try:
        if SECOND is not None or (RUN / 'second.json').exists():
            second.check(RUN, SECOND, Refused)
        SIM.startup()                               # report a terminal config error through failed.flag
        try:
            hard.number(CFG)
            COMPOSE.startup()
            TIME.validate()
            MEDIUM.startup()
            closure.validate(CFG)
            owner.validate(CFG)
            qcact.validate(CFG)                     # config qc_act and its bounds: a value written wrongly stops the scene here
        except (ValueError, OverflowError) as exc:
            raise Refused('invalid config: %s' % exc) from exc
        SOUND.start()                               # config sound: refuses what it cannot be (Refused); nothing with "ambience"
        if LANES.sequence():                        # a scene that is a 2D design sequence is made and cut there (lanes.py); else the usual way
            return lib.finish(0, before_stop=lambda: deliver.last(0, log))
        research = bool(CFG['research'] or CFG.get('ref'))
        pre = CFG['ref_min'] + 3 if CFG['research'] and not CFG.get('ref') else 0
        if REVISE.on():                             # config adopt: the scene continues a delivered one and is revised from notes
            fx = REVISE.stages()
        elif CFG['mode'] == 'solo':
            # a run that starts again far from its first start (redo.py, a long hold): what is still to come counts from now
            todo = 0 if (RUN / 'stage' / '1-solo.json').exists() else CFG['solo_min'] + 8
            forecast(max(C.T0 + 60 * (pre + CFG['solo_min'] + 8), time.time() + 60 * todo))
            if research:
                stage('0-ref', stage_ref)
            REAL.index()                            # which reference pictures are photographs of what: asked once, beside the stages
            so = stage('1-solo', stage_solo)
            fx = so['final']
        else:
            late = 8 if CFG['look_pass'] else 0
            parts = [('1-lead', pre + CFG['lead_min']), ('3-look', CFG['light_min'] + CFG['integ_min'] + 8), ('4-shots', CFG['shot_min'] + 10),
                     ('5-fix', CFG['fix_min'] + 8 + late)]
            if owner.on(CFG):
                parts.append(('4-owner', owner.minutes(CFG)))
            # a run that starts again far from its first start (redo.py, a long hold): the stages still to come count from now
            todo = sum(m for st, m in parts if not (RUN / 'stage' / (st + '.json')).exists())
            forecast(max(C.T0 + 60 * sum(m for _, m in parts), time.time() + 60 * todo))
            if research:
                stage('0-ref', stage_ref)
            REAL.index()                            # which reference pictures are photographs of what: asked once, beside the stages
            stage('1-lead', stage_lead)
            stage('2-build', stage_build)
            lk = stage('3-look', stage_look)
            sh = stage('4-shots', lambda: stage_shots(lk))
            LANES.ask(sh)                           # graphics permitted: the cold read's untold list is the occasion for the director's question
            sh = OWNER.after(sh)
            won = {sid: dict(dir=str(S / ('lock_' + c['name']) / 'work' / 'out'), timing=c.get('timing')) for sid, r in sh['shots'].items()
                   for c in r['candidates'] if c['name'] == r['winner']}
            locks, shares = lock_record(sh)             # when the farm opens: from what this run measured, not from the limits
            secs, how = farmprice.opens_in(60 * CFG['fix_min'], bool(late), locks, shares)
            forecast_from(won, sh['_end'] + secs, '4-shots', how, dict(fix_min=CFG['fix_min'], finish=bool(late), seconds=round(secs),
                                                                     locks=len(locks), lock_max_s=round(max(locks or [0])), sessions=len(shares)))
            fx = stage('5-fix', lambda: stage_fix(sh))
            if fx.get('second') and not SECOND:
                raise Refused('missing second version decision')
            secs, how = farmprice.finish_in(bool(late), lock_record(sh)[0])
            forecast_from(fx['shots'], time.time() + secs, '5-fix', how, dict(finish=bool(late), seconds=round(secs)))
            if CFG['look_pass']:
                fx = stage('5b-look', lambda: FLOOR.finished(CLOSURE.finish(fx, stage_finish(fx))))     # closure "act": a finish that made an element worse is not kept
                forecast_from(fx['shots'], time.time(), '5b-look', fx=fx)
        cached = (RUN / 'stage/6-farm.json').exists()
        # the reels of the long takes that go on, into dailies/; config farm_hold: the scene stops once here until somebody says go
        take.hold(RUN, read_json(HAND / 'contracts.json')['shots'], fx, CFG, Refused, NOW,
                  lambda: farm_inputs(read_json(HAND / 'contracts.json')['shots'], fx), lambda: priced(fx['shots'], fx), log, HERE)
        lookfarm.guard(RUN, FARM, HAND / 'contracts.json', [RX, RY], CFG, Refused, NOW, log=log)      # config film_look: room for the EXR frames, or wait
        CLOSURE.before_farm()
        LANES.begin(fx)                             # design sessions and checks of the lanes start beside the farm; nothing is waited for
        farm = stage('6-farm', lambda: stage_farm(fx))
        shots = read_json(HAND / 'contracts.json')['shots']
        plan = read_json(FARM / 'plan.json')
        if not (FARM / 'closed').is_file() or farm.get('lost_shots'):
            raise Refused('incomplete farm')
        if cached:
            check_plan(plan, shots, farm_inputs(shots, fx), fx)
            if lookfarm.on(CFG) or (FARM / 'camera.inputs.json').is_file():
                lookfarm.resume_swap(FARM, CFG, plan['groups'])       # an exchange a stop interrupted: its checks first (the look and its receipts) ...
                lookfarm.recover_swap(FARM)                         # ... then it is finished, before anyone compares pictures and receipts
        QCACT.recover()                             # config qc_act: an exchange of re-rendered frames that a stop interrupted is finished first
        farm_evidence(plan['groups'])
        if assetledger.keys(CFG):
            assetledger.publish(FARM, plan['groups'], fx)
        SOUND.begin(fx)                             # also when the farm's record was already there (a restart)
        if REVISE.on():
            REVISE.write_record(fx, plan)           # RUN/revise.json: what was rendered, and the frames of a before/after pair
        # config film_look: lens and film on the EXR frames; a failure keeps the farm's pictures, or the scene waits (camera shots). The farm has closed and the
        # pass is waited for: the late sound is moved on meanwhile, as beside the farm (SOUND.step does nothing without it)
        lookfarm.apply(RUN, FARM, CFG, [RX, RY], task=code_task, wait=(lambda names: wait(names, tick=SOUND.step, every=5)) if SOUND.on() else wait, log=log, refuse=Refused)
        aside(pilots.motion_begin, RUN, FARM / 'out', FARM / 'plan.json', HAND / 'contracts.json', CFG, task=code_task, log=log)
        qcheck.begin(RUN, FARM, HAND / 'contracts.json', CFG, task=code_task, log=log)      # advice only, never waited for (config qc)
        read = QCACT.farm()                         # config qc_act: stage 6b-qc waits for the check (bounded) and reads it; {} without the key
        # (after 6b-qc: a frame that stage exchanges is in the farm's folder before the proof task reads the frames)
        proofrun.begin(RUN, FARM, HAND / 'contracts.json', CFG, task=code_task, log=log)    # config proof (default off): evidence for motion from data
        stage('7-film', lambda: TIME.film(stage_film, farm))
        if assetledger.keys(CFG):
            assetledger.include(RUN)                # after the other lanes have written their licence record
        read = QCACT.late(read)                     # a check that came after its bound is still read here; {} stays {}
        qcheck.collect(RUN, CFG, log=log, **read)
        act = ((read or {}).get('more') or {}).get('act') or {}        # the scene's last line says a check that was left unfinished (deliver.py)
        left = act.get('left') or []                # ... and what a reading that did end left undone (a frame it could not render again)
        deliver.told('qc', (act.get('state') == 'left' and 'the check of the frames was left unfinished: ' + '; '.join(str(x.get('what')) for x in left))
                     or (left and 'the check of the frames left work undone: ' + '; '.join(str(x.get('what')) for x in left)),
                     '; '.join(str(x.get('why')) for x in left))
        proofrun.collect(RUN, CFG, log=log)
        lookfarm.more(RUN, FARM, CFG, [RX, RY], task=code_task, wait=wait, log=log)         # config film_look: extra frames (handle) that came since get the same look
        lookfarm.note(RUN, FARM, CFG, log=log)
        aside(pilots_end)
        REAL.end()                                  # the table of the real check as it stands (RUN/reports/real.json)
        SOUND.must()                                # config sound "follow": a film cut without its sound is no finished scene (Refused: it waits, and says why)
        # config `variants`: other views of this film, made beside it by the pool (off without the key). After the sound's
        # gate: a film that waits for its sound starts no views of itself that a repair of the sound would take away again.
        aside(variant.after_film, RUN, CFG.get('variants'), log=log)
        aside(motion_told)                          # a data-led scene without a ledger: the review's problems about the motion that were left
        COMPOSE.delivery(fx)
        closed = CLOSURE.end(fx)                    # config closure: nothing a check found is open when the scene ends
        closed = COMPOSE.notice(closed)
        deliver.told('closure', closed and closed.get('left') and '%d findings of the checks stay open at the end of the scene' % len(closed['left']),
                     closed and '; '.join('%s: %s' % (x.get('id'), x.get('why')) for x in closed.get('left') or []))       # and its last line says what stays open
        log('scene finished in %.1f min' % ((time.time() - C.T0) / 60))
        rc = 0
    except (Refused, lib.QuestionChanged, lib.NoHome) as e:     # a gate refused, or no session home is left: stop and wait, this is not a failure
        import traceback
        traceback.print_exc()
        lib.guard()
        (RUN / 'stop.flag').unlink(missing_ok=True)
        log('WAITING at stage', NOW['stage'], ':', e)
        return gate.block(RUN, NOW['stage'], e, ways_on(e), kind=type(e).__name__, **getattr(e, 'marker', {}))
    except Exception as e:
        import traceback
        traceback.print_exc()
        log('FAILED:', repr(e))
        (RUN / 'stop.flag').unlink(missing_ok=True)
        (RUN / 'failed.flag').write_text(repr(e))
        rc = 1
    return lib.finish(rc, before_stop=lambda: deliver.last(rc, log))


if __name__ == '__main__':
    sys.exit(main())
