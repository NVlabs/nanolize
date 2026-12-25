#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A run that continues a delivered scene (config key `adopt`): what it takes over, and the record of it.

    python3 drivers/adopt.py RUN             seed RUN from the delivered scene its config.json names (`adopt`)
    python3 drivers/adopt.py RUN --check     compare what was taken over with the record; exit 1 on a difference
    python3 drivers/adopt.py --config DELIVERED [JSON]   print the config.json for a run that continues DELIVERED: the
                                             delivered scene's own settings as far as this install reads them,
                                             `adopt` set, then the keys of JSON on top (for mkrun.py --config)

A delivered scene is a scene run that reached its film: its farm is closed, every frame of every shot is there, and
its last shot stage (the finish, the fix, a revision or a solo session) names one version per shot. It may be a run
of this install or of an older one. Nothing in it is changed: everything is copied, and the delivered run is read
only. A run that continues it is made the usual way (mkrun.py, with `adopt` in its config) and its scheduler calls
seed() as its first stage, `0-adopt`; calling it by hand before that does the same and no harm.

What seed() takes over, into the run:
  hand/, set/           the contract, the texts and every module of the scene as it was rendered, with this install's
                        build.py in the place of the delivered one. Each shot of contracts.json gets `delivered`
                        (its version, its finish, what the delivered records say about its motion blur) and, in
                        `protect`, what was protected when it was delivered.
  adopt/shots/SID/      the modules of each shot's delivered version (shot_<sid>.py and its helpers)
  sound/                the scene's sound
  farm/out/             every delivered frame, copied, with a receipt in this install's form: the digest of the
                        picture, taken when it was copied, and `adopted_from`, the file it was copied from
  adopt/record.json     the record: per shot the delivered version, the digests of its modules and of its frames
                        (`frames_sha256`, one fingerprint over the shot's pictures), and what the delivered run
                        lacked. The farm's plan carries that fingerprint for a shot that keeps its delivered
                        frames, and evidence.farm() admits those frames only while they match it.
  stage/1-lead.json ... stage/3-look.json    markers that say these stages were adopted, from where

A shot may get another length in the run that continues its scene (a revision note's line `frames`, revise.py): the
run's contract then says the new length and its sound is laid again, the delivered contract and track are kept in
adopt/delivered/, and adopt/lengths.json says which files differ from this record for that reason. --check knows it.
A run that continues such a run takes its contract and its track as they are then: the new lengths are its delivered ones.

What a delivered run of an older install lacks (a release pin, the question of each task, receipts with digests)
is not asked of it: the adoption record stands in its place, for exactly the files it lists. Nothing is taken on
trust after the copy: the copied modules and frames are checked against the record wherever they are used.

seed() is idempotent and safe to interrupt: files are written whole (a temporary name, then renamed), a second call
copies only what is missing, and the record is written last. A frame whose digest no longer matches the record is
never repaired silently: --check and the farm stage say so, and the scene waits.

Complete pairs of spare frames travel with the shot. They have a separate fingerprint so that the farm can
check the body of an adopted shot exactly as before. Not taken over (under `left`): frames with graphics that
a lane printed (the lanes of the new run print again; a shot whose delivered frames stand and that is asked the
same words takes its printed frames from the delivered run instead, lanerun.delivered_print), and a look applied
after the farm (`film_look`: a run that continues a scene must leave it off, because the delivered frames already
carry their look).

Graphics on the picture. The director's wishes reach a scene as config `design_info`; in a scene that is made from
its text the lead places each on a shot (the shot's `info`). A continued scene has no lead: an entry of `design_info`
that names a shot of the scene (`shot`) is written on that shot here, unless the delivered contract already says
something there."""
import hashlib
import json
import os
import shutil
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import runnames

HERE = Path(__file__).resolve().parent.parent
STAGES = runnames.ADOPT_STAGES
FINAL = runnames.FINAL_SHOTS
BUILD_KEYS = ('shutter', 'preview_children')        # what build.py and the lock read from contracts.json besides the shots


class Problem(ValueError):
    """The delivered scene cannot be continued as it is, or what was taken over no longer matches its record."""


import fileio
from fileio import read_json_io_p as rj


def wj(p, obj):
    fileio.write_json(p, obj, indent=1)


from fileio import sha256_file as digest
from fileio import fingerprint


def copy(src, dst):
    """Copy one file whole, under a temporary name first. Returns the digest of what was written."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name('.%s.%d.tmp' % (dst.name, os.getpid()))
    h = hashlib.sha256()
    with open(src, 'rb') as a, open(tmp, 'wb') as b:
        for block in iter(lambda: a.read(1 << 20), b''):
            h.update(block)
            b.write(block)
    os.replace(tmp, dst)
    return h.hexdigest()


def png_size(path):
    with open(path, 'rb') as f:
        head = f.read(24)
    if head[:8] != bytes.fromhex('89504e470d0a1a0a') or head[12:16] != b'IHDR':
        raise Problem('not a PNG picture: %s' % path)
    return list(struct.unpack('>II', head[16:24]))


def shot_files(folder, sid):
    """The module of a shot and its helper modules in a folder (S1 does not take S10's): as sched.shot_files."""
    stem = 'shot_' + sid.lower()
    try:
        return [p for p in sorted(Path(folder).glob(stem + '*.py')) if p.name == stem + '.py' or p.name.startswith(stem + '_')]
    except OSError:
        return []


def frame_ids(gi, n, handle=0):
    import farmprice
    base = (gi + 1) * 1000
    return [base + f for f in range(1, n + 1)] + farmprice.handle_ids(base, n, handle)


def handles(src, groups):
    """Only finished pairs in the range the shot owns. A late pair cannot enlarge a finished copy."""
    if not any(g.get('handle') for g in groups):
        return {}
    import editsafe
    import farmprice
    counts = editsafe.counted(src)
    return {g['sid']: min(counts[g['sid']][0], len(own) // 2) for g, own in zip(groups, farmprice.own_handles(groups))
            if g.get('sid') in counts}


def frames_print(rows):
    """One fingerprint over the pictures of a shot: [(picture number, digest)] in the order of the shot."""
    return fingerprint([[int(f), str(d)] for f, d in rows])


# ---------------------------------------------------------------- reading a delivered scene
def within(src, path):
    """A folder that a delivered run recorded by its full path, where it is now. The records of a run name the
    place where it was made; a run that was moved or copied since still holds the folder, under its own root."""
    p = Path(path)
    if p.exists():
        return p
    parts = p.parts
    for i in range(1, len(parts)):                  # the longest tail of the recorded path that exists inside the run
        q = Path(src).joinpath(*parts[i:])
        if q.exists():
            return q
    return p


def delivered(src):
    """What a delivered scene run holds, checked: dict(contract, plan, final, stage, shots=[rows]). Raises Problem
    with the reason when the run is not a delivered scene."""
    import owner
    src = Path(src)
    if not src.is_dir():
        raise Problem('no such run: %s' % src)
    con = rj(src / 'hand' / 'contracts.json')
    plan = rj(src / 'farm' / 'plan.json')
    if not isinstance(con, dict) or not isinstance(con.get('shots'), list) or not con['shots']:
        raise Problem('%s has no contract (hand/contracts.json)' % src)
    if con.get('data'):
        raise Problem('%s is led by simulation data and cannot be continued or revised in this version' % src)
    if not isinstance(plan, dict) or not isinstance(plan.get('groups'), list):
        raise Problem('%s has no farm plan: it was never rendered' % src)
    if not (src / 'farm' / 'closed').exists() or not (src / 'stage' / '6-farm.json').exists():
        raise Problem('the farm of %s is not closed: the scene is not delivered' % src)
    if plan.get('lost') or any(g.get('pick') for g in plan['groups']):
        raise Problem('%s was rendered in part only (lost shots or chosen frames): it cannot be continued' % src)
    if plan.get('design'):
        raise Problem('%s is a 2D sequence made by the design lane: it is made again there, not continued' % src)
    if not (src / 'set').is_dir():
        raise Problem('%s has no set folder: a scene made by one session cannot be continued yet' % src)
    before = (rj(src / 'adopt' / 'record.json', {}) or {}).get('shots') or {}       # the delivered run continued a scene itself
    final, name = None, None
    for name in FINAL:
        final = rj(src / 'stage' / (name + '.json'))
        if isinstance(final, dict) and isinstance(final.get('shots'), dict):
            break
        final = None
    if final is None:
        raise Problem('%s names no final version of its shots (no stage %s)' % (src, ', '.join(FINAL)))
    ids = [s['id'] for s in con['shots']]
    if [g.get('sid') for g in plan['groups']] != ids:
        raise Problem('the farm plan of %s does not list the shots of its contract in order' % src)
    rows = []
    for gi, (s, g) in enumerate(zip(con['shots'], plan['groups'])):
        f = final['shots'].get(s['id']) or {}
        if int(g.get('frames') or 0) != int(s['frames']) or not f.get('version'):
            raise Problem('shot %s of %s has no delivered version, or its frames differ from its contract' % (s['id'], src))
        kept = bool(f.get('adopted'))               # delivered by a run that itself kept an adopted version
        folder = src / 'adopt' / 'shots' / s['id'] if kept else src / 's' / owner.source(f['version'], s['id']) / 'work' / 'out'
        was = before.get(s['id']) or {} if kept else {}
        lock_dir = within(src, f['dir']) if f.get('dir') else None
        lock = rj(lock_dir / 'check' / 'check.json', {}) if lock_dir else {}
        blur = (lock or {}).get('shutter') or {}
        rows.append(dict(sid=s['id'], gi=gi, frames=int(s['frames']), size=s.get('size'), version=f['version'], modules=str(folder),
                         look=f.get('look'), look_spec=f.get('look_spec'), protect=list(f.get('protect') or was.get('protect') or []),
                         shutter=blur.get('now', was.get('shutter')), shutter_why=blur.get('why'),
                         blend_sha256=g.get('sha256'), lock_dir=str(lock_dir) if lock_dir else None, timing=f.get('timing') or was.get('timing')))
    return dict(src=src, contract=con, plan=plan, final=final, stage=name, shots=rows)


# What a delivered config says about the crew of that run and not about the scene: which kind of session sat where, with
# which effort, from which homes, where the run stopped for a person, and what a test put into it. A run that continues
# the scene is a new run with a crew of its own: it takes these from its own config or from this install's defaults, and
# an old "no Codex session" (or the opposite) binds nobody. What the scene was made and judged under (its render
# budget, its clocks, its votes, its cards) is taken over.
CREW = ('no_codex', 'authors', 'fable', 'gfx_model', 'hero_second', 'closure_seat', 'plan_readers', 'claude_effort', 'review_effort', 'claude_topup', 'topup',
        'claude_cache_5m', 'judge_inline', 'pool', 'home_reserve', 'idle_grace_s', 'min_shot_authors', 'farm_hold',
        'inject', 'test_cam', 'test_layer', 'farm_frames')


def config_for(src, extra=None):
    """The config.json of a run that continues the delivered scene `src`: its own settings as far as this install
    reads them, without the kit of the install that made it and without its crew (CREW), `adopt` set, then `extra`.
    Returns (config, dropped)."""
    import configref
    known = configref.known()
    old = rj(Path(src) / 'config.json', {}) or {}
    cfg = {k: v for k, v in old.items() if k in known and k not in ('kit', 'adopt') + CREW}
    dropped = sorted(k for k in old if k not in cfg)
    cfg['adopt'] = str(Path(src).resolve())
    contract = rj(Path(src) / 'hand' / 'contracts.json', {}) or {}
    if contract.get('data'):
        raise Problem('%s is led by simulation data and cannot be continued or revised in this version' % src)
    size = contract.get('resolution')
    if size:                                        # the scheduler reads the frame size from the config before anything is seeded
        cfg['res'] = [int(x) for x in size]
    cfg.update(extra or {})
    return cfg, dropped


def build_keys(cfg, old):
    """The top-level keys of the contract that build.py and the lock read. A continued scene keeps the delivered
    contract's own (an older install wrote none: its shots stay as they were authored), unless this run's
    config.json sets the key itself."""
    out = {k: old[k] for k in BUILD_KEYS if k in old}
    for k in BUILD_KEYS:
        if k in cfg:
            v = cfg[k]
            if (k == 'shutter' and (isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 2)) or \
               (k == 'preview_children' and (isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 32)):
                raise Problem('config: "%s" has a value the build cannot use: %r' % (k, v))
            if v and not (k == 'preview_children' and v == 4):
                out[k] = v
            else:
                out.pop(k, None)
    return out


def info_rows(cfg, con):
    """Config `design_info` entries that name a shot of this scene, written on that shot as the lead would have
    (`info`). Returns the shots that got one. Whether the film permits the form is the lanes' question, not asked here."""
    ids = {s['id']: s for s in con['shots']}
    got = []
    for t in (cfg or {}).get('design_info') or []:
        if not isinstance(t, dict) or t.get('form') != 'onpicture' or not str(t.get('says') or '').strip() or not t.get('shot'):
            continue
        sid = ''.join(c for c in str(t['shot']).split('.')[-1].upper() if c.isalnum())
        if sid in ids and not ids[sid].get('info'):
            who = t.get('from') or t.get('source') or 'director'
            ids[sid]['info'] = dict(form='onpicture', says=str(t['says']).strip(), **{'from': who})
            got.append(sid)
    return got


def find(run, fid):
    """The picture with this number that the run took over, wherever it lies now: in farm/out, or in farm/delivered
    once a revision of its shot went to the farm. Returns (path, receipt) or (None, None)."""
    for sub in ('out', 'delivered'):
        p = Path(run) / 'farm' / sub / ('%04d.png' % fid)
        was = rj(p.with_suffix('.json')) if p.exists() else None
        if isinstance(was, dict) and was.get('adopted_from') and was.get('sha256'):
            return p, was
    return None, None


# ---------------------------------------------------------------- taking it over
def seed(run, cfg=None, kit=None, log=print):
    """Make `run` the continuation of the delivered scene its config names. Returns the record."""
    run = Path(run).resolve()
    cfg = rj(run / 'config.json', {}) if cfg is None else cfg
    if not (cfg or {}).get('adopt'):
        raise Problem('the config of %s names no delivered scene (`adopt`)' % run)
    if cfg.get('sound') == 'follow':
        raise Problem('sound "follow" is unsupported after adoption. Set sound to "ambience".')
    if (cfg.get('film_look') or 'off') not in ('off', False, None):
        raise Problem('`film_look` is on: the delivered frames already carry their look, a look after the farm would be laid on them twice')
    src = Path(cfg['adopt']).resolve()
    if src == run or run in src.parents or src in run.parents:
        raise Problem('a run cannot continue itself')
    d = delivered(src)
    own = rj(run / 'config.json', {}) or {}
    kit = Path(kit or own.get('kit') or HERE / 'kit')
    rec_path = run / 'adopt' / 'record.json'
    old = rj(rec_path)
    if isinstance(old, dict) and old.get('from') != str(src):
        raise Problem('%s was seeded from %s: it cannot continue another scene' % (run, old.get('from')))
    t0 = time.time()
    res = [int(x) for x in d['contract'].get('resolution') or cfg.get('res') or [3840, 2160]]
    if not cfg.get('res') and res != [3840, 2160]:
        raise Problem('the config of this run names no frame size: set `res` to %s, the size of the delivered frames '
                      '(python3 drivers/adopt.py --config DELIVERED writes it)' % res)
    if [int(x) for x in cfg.get('res') or [3840, 2160]] != res:
        raise Problem('this run is configured for frames of %s (`res`), the delivered scene has %s' % (cfg.get('res'), res))
    # the contract and the texts, the set: every file, and this install's build.py
    con = json.loads(json.dumps(d['contract']))
    if cfg.get('compose'):
        con.setdefault('compose', {})             # a scene made before the composition checks has no declared relations
    for k in BUILD_KEYS:
        con.pop(k, None)
    con.update(build_keys(own, d['contract']))
    import take
    take.resize(con, cfg)
    asked = info_rows(cfg, con)
    by = {r['sid']: r for r in d['shots']}
    for s in con['shots']:
        r = by[s['id']]
        prot = [e for e in list(s.get('protect') or []) + r['protect'] if isinstance(e, str)]
        if prot:
            s['protect'] = sorted(set(prot), key=prot.index)
        s['delivered'] = dict(version=r['version'], look=r['look'], look_spec=r['look_spec'], shutter=r['shutter'], shutter_why=r['shutter_why'])
    files = {}
    import mediumlane
    try:
        bakes = mediumlane.adopt(src, run, cfg, con, files, copy)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        raise Problem('cannot carry over the bakes. %s' % exc) from exc
    for sub in ('hand', 'set'):
        (run / sub).mkdir(exist_ok=True)
        for p in sorted((src / sub).iterdir()):
            if p.is_file() and not p.name.startswith('.') and p.name not in ('build.py', 'contracts.json'):
                files['%s/%s' % (sub, p.name)] = copy(p, run / sub / p.name)
        import camkind
        scoped = any('only_shots' in r for r in rj(run / sub / 'regions.json', []) or [])
        if scoped and '# BEGIN OWNER' not in (Path(kit) / 'build.py').read_text():
            raise Problem('this kit cannot enforce only_shots in the delivered set')
        options = dict(owner=True) if scoped else {}
        if cfg.get('compose'):
            options['compose'] = True
        with camkind.build(kit, camkind.kinds_of(con) or camkind.on(cfg), **options) as src_script, mediumlane.build(src_script, cfg) as script:
            files['%s/build.py' % sub] = copy(script, run / sub / 'build.py')
        wj(run / sub / 'contracts.json', con)
        files['%s/contracts.json' % sub] = digest(run / sub / 'contracts.json')
    if (src / 'sound').is_dir():
        # A follow recipe refers to the old cut and its stems. An ambience-only revision relays just the WAV.
        follow = (rj(src / 'stage/7-film.json', {}) or {}).get('sound_follow') is not None
        for p in sorted((src / 'sound').iterdir()):
            if follow and p.name != 'ambience.wav':
                continue
            if p.is_file() and not p.name.startswith('.'):
                files['sound/' + p.name] = copy(p, run / 'sound' / p.name)
    # per shot: the modules of the delivered version, and its frames
    shots, left = {}, []
    counts = handles(src, d['plan']['groups'])
    for r in d['shots']:
        sid = r['sid']
        mods = {}
        for p in shot_files(r['modules'], sid):
            mods[p.name] = copy(p, run / 'adopt' / 'shots' / sid / p.name)
        if 'shot_%s.py' % sid.lower() not in mods:
            left.append('shot %s: no module of its delivered version in %s (it can be kept, not revised)' % (sid, r['modules']))
        rows, n_new, costs = [], 0, []
        held = ((old or {}).get('shots') or {}).get(sid)
        h = held.get('handle', 0) if held else counts.get(sid, 0)
        for fid in frame_ids(r['gi'], r['frames'], h):
            a = src / 'farm' / 'out' / ('%04d.png' % fid)
            b = run / 'farm' / 'out' / ('%04d.png' % fid)
            there, was = find(run, fid)
            if there is not None and was.get('adopted_from') == str(a):
                rows.append((fid, was['sha256']))   # copied by an earlier call; checked against the record below
                costs.append(was.get('delivered_render_s'))
                continue
            if b.exists() or b.with_suffix('.json').exists():
                if isinstance(old, dict) and (run / 'farm' / 'open').exists():
                    rows = None                     # the farm of this run has rendered this shot again: its record stands
                    break
                raise Problem('%s is there and was not adopted from %s: the farm of this run has frames of its own' % (b, a))
            if not a.is_file() or a.is_symlink():
                raise Problem('the delivered scene lacks frame %s' % a)
            if png_size(a) != res:
                raise Problem('frame %s is %s, the contract says %s' % (a, png_size(a), res))
            was = rj(a.with_suffix('.json'), {}) or {}
            f = fid - (r['gi'] + 1) * 1000
            if not 1 <= f <= r['frames'] and (was.get('frame'), was.get('shot'), was.get('f')) != (fid, sid, f):
                raise Problem('wrong receipt for spare frame %s of %s' % (fid, sid))
            sha = copy(a, b)
            if was.get('sha256') and was['sha256'] != sha:
                raise Problem('delivered frame %s of %s differs from its receipt' % (fid, sid))
            wj(b.with_suffix('.json'), dict(frame=fid, shot=sid, f=fid - (r['gi'] + 1) * 1000, sha256=sha, size=res, blend_sha256=r['blend_sha256'],
                                           adopted_from=str(a), delivered_render_s=was.get('render_s')))
            rows.append((fid, sha))
            costs.append(was.get('render_s'))
            n_new += 1
        if rows is None:
            shots[sid] = dict((old.get('shots') or {}).get(sid) or {}, copied=0)
            if not shots[sid].get('frames_sha256'):
                raise Problem('shot %s has frames of this run and no adoption record' % sid)
            continue
        shots[sid] = dict(version=r['version'], frames=r['frames'], gi=r['gi'], size=r['size'], modules=mods, look=r['look'], look_spec=r['look_spec'],
                          protect=r['protect'], shutter=r['shutter'], blend_sha256=r['blend_sha256'], lock_dir=r['lock_dir'],
                          frames_sha256=frames_print(rows[:r['frames']]), copied=n_new, timing=r['timing'],
                          render_s=(lambda v: round(sum(v) / len(v), 3) if v else None)([float(c) for c in costs if isinstance(c, (int, float)) and c > 0]))
        if h:
            shots[sid].update(handle=h, handles_sha256=frames_print(rows[r['frames']:]))
        log('adopt: shot %s, version %s, %d frames (%d copied now), %d modules' % (sid, r['version'], r['frames'], n_new, len(mods)))
    if isinstance(old, dict):                       # a second call: nothing that the record vouches for may have changed
        for sid, e in shots.items():
            o = (old.get('shots') or {}).get(sid) or {}
            if any(o.get(k) != e.get(k) for k in ('frames_sha256', 'handles_sha256', 'modules')):
                raise Problem('shot %s: what is in the run no longer matches the adoption record' % sid)
    if (src / 'lanes').is_dir():
        left.append('frames with graphics printed by a lane of the delivered run are not taken over here: the lanes of this run print again, '
                    'or take over the print of a shot that keeps its delivered frames and its words')
    if (src / 'farm' / 'plain').is_dir():
        left.append('the delivered frames carry the look that was applied after the farm (farm/out as delivered)')
    for st in STAGES:                               # the stages this run does not make again
        p = run / 'stage' / (st + '.json')
        if not p.exists():
            wj(p, dict(adopted=True, source=str(src), record='adopt/record.json', _start=t0, _end=time.time()))
    rec = {'from': str(src), 'at': old.get('at') if isinstance(old, dict) else t0, 'stage': d['stage'], 'resolution': res, 'files': files,
           'shots': shots, 'info': asked, 'left': left, 'pinned': (src / 'release.sha256').exists()}
    rec.update(bakes)
    wj(rec_path, rec)
    log('adopt: %s continues %s (%d shots, %d frames), %.0f s' % (run.name, src, len(shots), sum(e['frames'] for e in shots.values()), time.time() - t0))
    return rec


def record(run):
    rec = rj(Path(run) / 'adopt' / 'record.json')
    if not isinstance(rec, dict) or not isinstance(rec.get('shots'), dict):
        raise Problem('%s has no adoption record' % run)
    return rec


def modules(run, sid, rec=None):
    """The folder with the delivered modules of a shot, when every one of them is as the record says; else None."""
    rec = rec or record(run)
    want = (rec['shots'].get(sid) or {}).get('modules') or {}
    folder = Path(run) / 'adopt' / 'shots' / sid
    have = {p.name: digest(p) for p in shot_files(folder, sid)}
    return folder if want and have == want and 'shot_%s.py' % sid.lower() in want else None


def frames_ok(run, sid, rec=None, folder=None):
    """Are the adopted frames of a shot in `folder` (farm/out) the pictures the record lists? Reads every picture."""
    rec = rec or record(run)
    e = rec['shots'][sid]
    folder = Path(folder or Path(run) / 'farm' / 'out')
    rows = []
    for fid in frame_ids(e['gi'], e['frames'], e.get('handle', 0)):
        p = folder / ('%04d.png' % fid)
        if not p.is_file() or p.is_symlink():
            return False
        rows.append((fid, digest(p)))
    n = e['frames']
    return frames_print(rows[:n]) == e['frames_sha256'] and (not rows[n:] or frames_print(rows[n:]) == e.get('handles_sha256'))


def check(run, log=print):
    """Everything the record lists against what is on disk. Returns the list of differences."""
    run = Path(run)
    rec, bad = record(run), []
    # A kept revision of another length changes the run's contract and lays its sound again (revise.py, a note's
    # line `frames`): adopt/lengths.json names those files with the digests they have now, and they are checked
    # against that; the delivered ones are kept in adopt/delivered/. (After a second seed these files are the delivered
    # ones again until the scheduler's next start lays the lengths on them once more: that state passes too.)
    moved = (rj(run / 'adopt' / 'lengths.json', {}) or {}).get('files') or {}
    for rel, sha in rec['files'].items():
        if not (run / rel).is_file() or digest(run / rel) not in (sha, moved.get(rel)):
            bad.append(rel)
    for sid in rec['shots']:
        if (rec['shots'][sid]['modules'] and modules(run, sid, rec) is None):
            bad.append('modules of ' + sid)
        if not frames_ok(run, sid, rec) and not frames_ok(run, sid, rec, run / 'farm' / 'delivered'):
            bad.append('frames of ' + sid)
    for b in bad:
        log('adopt: differs from the record:', b)
    return bad


def main(argv):
    if len(argv) >= 2 and argv[0] == '--config':
        cfg, dropped = config_for(argv[1], json.loads(argv[2]) if len(argv) > 2 else None)
        if dropped:
            print('not taken over from the delivered config: %s' % ', '.join(dropped), file=sys.stderr)
        print(json.dumps(cfg))
        return 0
    if not argv or argv[0].startswith('-'):
        print(__doc__)
        return 2
    try:
        if '--check' in argv:
            return 1 if check(argv[0]) else 0
        seed(argv[0])
    except Problem as e:
        print('adopt:', e, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
