# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Shared by all_joined.py, all_joined_solo.py and all_ladder.py: the joined stand-in scene, which no package ran
alone. One long take of 240 frames led by data, with the keys of the packages switched on together, made by the
scheduler of the tree in one process on a CPU with stand-in sessions (_scene.py, _all_plug.py), to its film. Not a
test itself.

The runs are kept: ~/work/joined/NAME/run (after a test job: ROOT/exp/v4ck/<job's folder>/work/joined/NAME/run), so
that every stage's record can be read afterwards; summary() prints the short form of what each package left."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
KEEP = Path.home() / 'work' / 'joined'
FRAMES = 240
TAKE = dict(max_shots=1, min_shots=1, frames_min=FRAMES, frames_max=FRAMES, frames_total=FRAMES, farm_frames=None)
# the keys, in the order the packages were merged: each rung of the ladder adds one line to the rungs before it
RUNGS = [('data', dict(data=True, farm_hold=True)),
         ('sound', dict(sound='follow')),
         ('proof', dict(proof=True)),
         ('closure', dict(closure='act', inject=['tagged'])),
         ('qcact', dict(qc_act='act', qc_wait_min=2, qc_again_min=1)),
         ('all', dict(camera_kind='action', operator_kit=True, variants=['blue --set cloth=blue'], kit_cards='all', master_peak='fix',
                      settings={'cloth': {'default': 'red', 'values': ['red', 'blue'], 'what': 'the colour of the cloth under the boxes'}}))]


def config(upto='all', **more):
    """The config of the rung `upto`: the long take, and the keys of every rung up to it."""
    c = dict(TAKE)
    for name, keys in RUNGS:
        c.update(keys)
        if name == upto:
            return dict(c, **more)
    raise KeyError(upto)


def trial():
    """The keys of trials/dry_all.json that the stand-in scene shares with it (the trial also has the clocks, the size
    and the kit of a dry start)."""
    t = json.loads((tree / 'trials' / 'dry_all.json').read_text())
    mine = config()
    return {k: (t.get(k), v) for k, v in mine.items() if k not in ('farm_frames', 'qc_wait_min', 'qc_again_min') and t.get(k) != v}


def start(run, cfg=None, resume=False):
    env = dict(os.environ, CASE='healthy', PLUG=str(here / '_all_plug.py'))
    for k in ('KILL', 'CONFIG', 'SIZE', 'PLAY', 'DATA_CASE', 'SOUND_PLUG', 'PILOT_FAKE_SOUND', 'QCACT_LATE', 'QCACT_HELD', 'PROOF_DATA', 'PROOF_FIELD'):
        env.pop(k, None)
    if cfg is not None:
        env['CONFIG'] = json.dumps(cfg)
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)] + (['--resume'] if resume else []), env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=780)
    return p.returncode, p.stdout


def make(name, cfg):
    """The scene NAME from nothing to its end: started, let go at the go-ahead before its farm where it asks for one
    (gate.py --resume, the real program), started again. Returns (run, [(exit code, output) of each start])."""
    home = KEEP / name
    if home.exists():
        shutil.rmtree(home)
    home.mkdir(parents=True)
    run, starts = home / 'run', []
    starts.append(start(run, cfg))
    (home / 'start1.out').write_text(starts[-1][1])
    if starts[-1][0] == 2 and (run / 'blocked.json').exists() and rj(run / 'blocked.json').get('kind') == 'FarmHold':
        p = subprocess.run([sys.executable, '-B', str(tree / 'gate.py'), str(run), '--resume'], capture_output=True, text=True, timeout=300)
        (home / 'resume.out').write_text(p.stdout + p.stderr)
        starts.append(start(run))
        (home / 'start2.out').write_text(starts[-1][1])
    return run, starts


def rj(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return default


def short(v, most=160):
    s = json.dumps(v, sort_keys=True, default=str)
    return s if len(s) <= most else s[:most] + ' ...'


def ended(run, starts):
    """Did the scene end well, with its film?"""
    return bool(starts) and starts[-1][0] == 0 and (run / 'stop.flag').exists() and not (run / 'failed.flag').exists() \
        and not (run / 'blocked.json').exists() and (run / 'stage' / '7-film.json').exists()


def summary(run, starts):
    """What the scene left, package by package: [line, ...]. Nothing is asserted here."""
    out = ['starts: %s' % [rc for rc, _ in starts]]
    out.append('stages: %s' % sorted(p.stem for p in (run / 'stage').glob('*.json')))
    for name in ('failed.flag', 'blocked.json'):
        if (run / name).exists():
            out.append('%s: %s' % (name, (run / name).read_text()[:600]))
    if starts and not ended(run, starts):
        out.append('the last start said: ' + starts[-1][1][-2500:])
    con = rj(run / 'hand' / 'contracts.json', {}) or {}
    out.append('contract: shots %s; take %s; data %s; settings %s; proof %s' % (
        [(s.get('id'), s.get('frames'), s.get('camera_kind'), len(s.get('events') or []), len(s.get('targets') or [])) for s in con.get('shots') or []],
        con.get('take'), sorted((con.get('data') or {}).keys()), sorted((con.get('settings') or {}).keys()), short(con.get('proof'), 80)))
    out.append('tasks: %d; sessions by role: %s' % (len(list((run / 'tasks').glob('*.json'))), short(roles(run), 400)))
    for title, path in (('data', 'data/choice.json'), ('data', 'stage/1b-sim.json'), ('take', 'farm_hold.json'), ('sound', 'soundlane/decision.json'),
                        ('sound', 'sound/SOUND.json'), ('proof', 'proof/state.json'), ('closure', 'findings.json'), ('qcact', 'qcact/early.json'),
                        ('qcact', 'stage/6b-qc.json'), ('deliver', 'film/delivery.json'), ('film', 'stage/7-film.json'), ('farm', 'stage/6-farm.json')):
        d = rj(run / path)
        out.append('%s %s: %s' % (title, path, 'none' if d is None else short(d, 700)))
    for title, folder in (('data', 'data'), ('sound', 'sound'), ('stems', 'film/stems'), ('film', 'film'), ('proof', 'proof'), ('variants', 'variants'),
                          ('dailies', 'dailies'), ('qc-before', 'farm/qc-before'), ('qcact', 'qcact'), ('closure', 'closure')):
        p = run / folder
        out.append('%s %s/: %s' % (title, folder, sorted(q.name for q in p.iterdir())[:24] if p.is_dir() else 'none'))
    log = (run / 'sched.log').read_text() if (run / 'sched.log').exists() else ''
    for word in ('left out:', 'FAILED', 'Traceback', 'config error', 'LACKS', 'refused', 'not usable', 'cannot'):
        hits = [ln[:300] for ln in log.splitlines() if word in ln]
        if hits:
            out.append('sched.log, lines with "%s" (%d): %s' % (word, len(hits), ' | '.join(hits[:6])))
    return out


def roles(run):
    n = {}
    for p in run.glob('s/*/inputs/ROLE'):
        k = p.read_text().split()[0]
        n[k] = n.get(k, 0) + 1
    return n


def prompt(run, role):
    """The prompt of the first session of this role ('' when there is none)."""
    for p in sorted(run.glob('s/*/inputs/ROLE')):
        if p.read_text().split()[0] == role and (p.parent.parent / 'PROMPT.md').exists():
            return (p.parent.parent / 'PROMPT.md').read_text()
    return ''


class Checks:
    def __init__(self):
        self.bad = []

    def true(self, name, cond, note=''):
        print('%-96s %s %s' % (name, 'ok' if cond else 'FAIL', '' if cond else str(note)[:900]), flush=True)
        if not cond:
            self.bad.append(name)

    def end(self, what):
        print(('FAILED (%d): %s' % (len(self.bad), '; '.join(self.bad))) if self.bad else what)
        sys.exit(1 if self.bad else 0)


def whole(run, starts, ck, team=True):
    """The checks of the scene with every key on: what each package must have left."""
    r = lambda p, d=None: rj(run / p, d)
    ck.true('the scene ended well, with its film', ended(run, starts), summary(run, starts)[-1])
    con = r('hand/contracts.json', {}) or {}
    shots = con.get('shots') or [{}]
    ck.true('take: one shot of %d frames, a long take' % FRAMES, [(s.get('id'), s.get('frames')) for s in shots] == [('S1', FRAMES)] and con.get('take') == {'from': 240}, short(con.get('take')))
    ck.true('take: the scene stopped once for the go-ahead before its farm and was let go', [rc for rc, _ in starts] == [2, 0] and bool((r('farm_hold.json', {}) or {}).get('go')),
            [rc for rc, _ in starts])
    ck.true('take: the reel of the take is in dailies/', (run / 'dailies' / 'reel_S1.mp4').exists())
    ck.true('data: the contract has the block and the run has the data folder', bool(con.get('data')) and (run / 'data').is_dir(), sorted(con.keys()))
    film = r('stage/7-film.json', {}) or {}
    ck.true('sound: the late sound was decided and is under the film', (film.get('sound_follow') or {}).get('state') == 'published' and (run / 'film' / 'stems').is_dir()
            and bool((film.get('sound') or {}).get('ok')), short(dict(follow=film.get('sound_follow'), sound=film.get('sound')), 600))
    ck.true('proof: the proof task of the scene left its report', (run / 'proof' / 'PROOF.md').exists(), sorted(p.name for p in (run / 'proof').iterdir()) if (run / 'proof').is_dir() else 'no RUN/proof')
    led = r('findings.json')
    items = led.get('items') if isinstance(led, dict) else None
    ck.true('closure: the ledger is there, has items, and nothing in it is open at the end', bool(items) and not [i for i in items if i.get('state') == 'open']
            and isinstance(led.get('scene'), dict), short(led, 600))
    ck.true('closure and qcact: the ledger has findings of the pilots and of the quality check', bool(items) and {'qc'} <= {i.get('source') for i in items}
            and len({i.get('source') for i in items}) >= 2, sorted({str(i.get('source')) for i in items or []}))
    if team:                                        # (a solo scene has no fix session)
        early = r('qcact/early.json', {}) or {}
        ck.true('qcact: the check of the preview of the long take was read before the fix stage, and nothing of it was left',
                'S1' in (early.get('shots') or {}) and not early.get('left'), short(early, 500))
        mot = [i for i in items or [] if i.get('source') == 'review']
        ck.true('data, fix and closure: a problem of the review about the motion that the fix session left is in the ledger, left, with the reason',
                len(mot) == 1 and mot[0].get('state') == 'left' and 'the data is fixed since stage 2' in str(mot[0].get('why'))
                and 'hardly swings' in str(mot[0].get('text')), short(mot, 500))
    qc = r('stage/6b-qc.json')
    ck.true('qcact: stage 6b-qc read the check of the farm\'s frames', isinstance(qc, dict), sorted(p.stem for p in (run / 'stage').glob('*.json')))
    ck.true('qcact: the frame with the flash nobody planned was rendered again and exchanged', (run / 'farm' / 'qc-before').is_dir() and
            any(p.name.startswith('1201') for p in (run / 'farm' / 'qc-before').iterdir()), short(qc, 700))
    files = film.get('files') or {}
    ck.true('deliver: both masters were encoded, and their sound was measured (master_peak)', sorted(files) == ['film_1080.mp4', 'film_4k.mp4'] and
            all(v.get('rc') == 0 and v.get('peak') for v in files.values()), short(files, 700))
    rows = (film.get('sound_follow') or {}).get('in_film') or {}
    ck.true('sound and deliver: the track is the checked mix and every master carries it (in_film), with master_peak "fix"', bool((rows.get('track') or {}).get('same'))
            and len(files) == 2 and all((rows.get(n) or {}).get('ok') for n in files), short(rows, 600))
    ck.true('variant: the contract has the setting and the variant was made beside the film', 'cloth' in (con.get('settings') or {}) and (run / 'variants' / 'blue').is_dir(),
            [sorted((con.get('settings') or {}).keys()), sorted(p.name for p in (run / 'variants').iterdir()) if (run / 'variants').is_dir() else 'no RUN/variants'])
    ck.true('camera: the shot is filmed by the small camera and its aperture is protected', shots[0].get('camera_kind') == 'action' and 'aperture' in (shots[0].get('protect') or []),
            short({k: shots[0].get(k) for k in ('camera_kind', 'protect', 'lens_mm')}))
    first = prompt(run, 'lead' if team else 'solo')
    ck.true('the writer of the contract was told of the small cameras', 'filmed by a small camera' in first)
    ck.true('the writer of the contract was told of the operator kit', '~/kit/operate/README.md' in first)
    ck.true('the writer of the contract was told of the settings', 'cloth' in first and 'Settings' in first)
    ck.true('the writer of the contract was told of the data and of the late sound', 'simulate.py' in first and 'sound of this scene is made after' in first)
    ck.true('kit_cards: the cards of the kits and their libraries are in the scene text', all(('`%s`' % c) in first for c in ('course.md', 'paving.md', 'wet.md', 'nature.md', 'fitout.md'))
            and '`flora/`' in first and '`channels.py`' in first)
    ck.true('no advisory step was left out because it raised', 'left out:' not in ((run / 'sched.log').read_text() if (run / 'sched.log').exists() else ''),
            [x for x in summary(run, starts) if x.startswith('sched.log, lines with "left out:"')])
