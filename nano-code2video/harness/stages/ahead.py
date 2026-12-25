# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Bring finished frames of the elected files into the final farm before it opens."""
import json
import math
import os
import tempfile
import time
from pathlib import Path

import evidence
import farmprice
import fq
import lib
import lookfarm


def directories(farm):
    for d in ('todo', 'claimed', 'done', 'dups', 'workers', 'slots', 'out', 'records', 'bad', 'logs'):
        (farm / d).mkdir(parents=True, exist_ok=True)
    (farm / 'late').mkdir(exist_ok=True)           # the extra frames of shots that have some (handle_of): behind every other frame


def groups_for(ns, shots, fx, hashes):
    groups, cfg, revise = [], ns['CFG'], ns['REVISE']
    for s in shots:
        f = fx['shots'].get(s['id']) or {}
        if revise.stands(f):                    # a continued scene: the delivered frames of this shot stand, nothing of it is rendered
            groups.append(revise.group(s, f, hashes[s['id']]))
            continue
        b = f.get('blend')
        if not b or not os.path.exists(b) or os.path.getsize(b) < 1000:
            raise ns['Refused']('lost shot ' + s['id'])
        est = float((f.get('timing') or {}).get('est_frame_s') or cfg['budget'][s['size']])
        est = ns['take'].expect(s['id'], f, est)      # a long take: what its lock timed along the shot
        pick = ns['picks'](s)
        groups.append(dict(sid=s['id'], blend=f['blend'], expect_s=est, frames=len(pick) or s['frames'], length=s['frames'],
                           pick=pick or None, version=f['version'], sha256=hashes[s['id']], **({'dark': s['dark']} if s.get('dark') else {})))
    if not groups:
        raise ns['Refused']('no shot has a usable version')
    return groups


def chunks(farm, groups, layout, kept=(), defer=()):
    """Keep the farm's normal numbers and prices. Only missing pictures need a worker."""
    total, ci = 0, 0
    for gi, g in enumerate(groups):
        first, count, per = layout[gi]
        ids = [(gi + 1) * 1000 + f for f in (g.get('pick') or range(1, g['frames'] + 1))]
        total += len(ids)
        for k in range(count):                          # adopted shots have no chunks
            body = [fid for fid in ids[k * per:(k + 1) * per] if fid not in defer]
            if not body:
                continue
            part = [fid for fid in body if fid not in kept]
            name = fq.chunk_name(gi, first + k, g['expect_s'] * len(part or body))
            dst = farm / ('todo' if part else 'done') / name
            dst.write_text(json.dumps(dict(frames=part or body, group=[gi, g['sid']])))
        ci += count
    return total, ci


def current(run):
    """A redo moves the pointer away with the farm. A live worker never follows it to another farm."""
    pointer = lib.read_json(run / 'farm/ahead.json')
    if not isinstance(pointer, dict):
        return
    name = pointer.get('name')
    if isinstance(name, str) and name.startswith('ahead-') and Path(name).name == name and not (run / name).is_symlink():
        return run / name


def start(ns, shots, election, elected):
    """The fix sessions have been submitted. Offer idle devices the elected versions.
    The final farm stays shut until all its usual gates and the final election check."""
    run, dst, cfg = ns['RUN'], ns['FARM'], ns['CFG']
    if (cfg['farm_hold'] or (run / ns['take'].HOLD).exists() or cfg.get('adopt')
            or (dst / 'open').exists() or cfg['mode'] == 'solo'):
        return
    fx = dict(shots={sid: dict(version=info['name'], blend=info['blend'], dir=info['dir'], fixed=False,
                                election=election['shots'][sid]['receipt'], timing=info['check']['timing'],
                                **({'owner': election['owner']} if election.get('owner') else {}))      # as stage_fix records it (owner_rounds)
                     for sid, info in elected.items()})
    ns['take'].check_replay(run, shots, fx, cfg)
    groups = groups_for(ns, shots, fx, ns['farm_inputs'](shots, fx))
    plan = dict(kind='ahead', resolution=[ns['RX'], ns['RY']], groups=groups, look_after=lookfarm.on(cfg))
    old = current(run)
    if old:
        was = lib.read_json(old / 'plan.json') or {}
        if all(was.get(k) == v for k, v in plan.items()) and active(old):
            return old                                  # replay during a fix, keep every claim
        (old / 'closed').touch()
    if plan['look_after']:
        # Every early version might lose. Leave room for the full final farm, including its extra frames.
        replacement = [dict(g) for g in groups]
        farmprice.plan_handles(replacement, [ns['handle_of'](s) for s in shots])
        lookfarm.guard(run, dst, ns['HAND'] / 'contracts.json', plan['resolution'], cfg, ns['Refused'],
                       log=ns['log'], groups=groups + replacement)
    farm = Path(tempfile.mkdtemp(prefix='ahead-', dir=run))
    directories(farm)
    # Only a worker doing body frames takes the late queue. Keep one job for
    # the final farm on each shot which asks for extra frames at its ends.
    defer = {i * 1000 + shot['frames'] for i, shot in enumerate(shots, 1) if ns['handle_of'](shot)}
    _, plan['chunks'] = chunks(farm, groups, ns['farm_layout'](groups), defer=defer)
    lib.write_json(farm / 'plan.json', plan)
    ns['farm_book'](groups, shots, fx, farm=farm)
    lib.write_json(farm / 'open', time.time())
    lib.write_json(dst / 'ahead.json', dict(name=farm.name))
    ns['log']('rendering the elected files during repairs:', farm.name)
    return farm


def join(ns, plan):
    """Before writing the final queue, with its approved versions already verified."""
    run, dst = ns['RUN'], ns['FARM']
    if (dst / 'open').exists() or any(g.get('adopted') for g in plan['groups']):
        return set()
    # If a scheduler died here, start this import again. Never touch a farm that
    # has opened, or a frame copied by an adoption.
    def reset():
        aside = Path(tempfile.mkdtemp(prefix='import-', dir=dst / 'stale'))
        for name in ('out', 'done'):
            if (dst / name).exists():
                (dst / name).rename(aside / name)
            (dst / name).mkdir()
        if (dst / 'exr').exists() or (dst / 'exr').is_symlink():
            (dst / 'exr').rename(aside / 'exr')
        for name in ('records/ahead.jsonl', 'promoted.json'):
            if (dst / name).is_file():
                (dst / name).rename(aside / Path(name).name)
        (dst / 'importing').unlink(missing_ok=True)

    if (dst / 'importing').exists():
        reset()
    src = current(run)
    if not ns['CFG'].get('lock_queue') or src is None or not src.is_dir():
        return set()
    if any((dst / 'out').iterdir()) or any((dst / 'done').iterdir()) or (dst / 'exr').exists() or (dst / 'exr').is_symlink():
        return set()
    try:
        (src / 'closed').touch()
    except OSError as exc:
        ns['log']('early farm unavailable:', exc)
        return set()
    plan['resolution'] = [ns['RX'], ns['RY']]
    (dst / 'importing').touch()
    try:
        return set(promote(src, dst, plan, log=ns['log']))
    except OSError as exc:
        ns['log']('farm: could not finish copying the early records', str(exc))
        reset()
        return set()


def matches(before, after):
    # A finish can keep the version's name and render from another file. The group
    # number also has to stay the same, since it determines the frame numbers.
    return (isinstance(before, dict) and not before.get('adopted') and not after.get('adopted')
            and all(after.get(k) and before.get(k) == after[k] for k in ('sid', 'version', 'blend', 'sha256', 'length', 'frames'))
            and before.get('pick') == after.get('pick'))


def healthy(r):
    # pworker.stats produces a 32 x 18 thumbnail. The film needs it to check for
    # jumps and freezes, and the farm needs the prices of the frames already back.
    return (r['published'] is True and r['finite'] is True and not any(r.get(k) for k in ('handle', 'refused', 'rejected'))
            and type(r['frame']) is int and type(r['f']) is int
            and isinstance(r['wid'], str) and isinstance(r['node'], str) and type(r['samples']) is int
            and all(type(r[k]) in (float, int) and math.isfinite(r[k]) and r[k] > 0
                    for k in ('begin', 'render_s', 'total_s', 'mean', 'std'))
            and r['mean'] >= fq.MIN_MEAN and r['std'] >= fq.MIN_STD
            and len(r['thumb']) == 18 * 32 and all(math.isfinite(v) for v in r['thumb']))


def published(src):
    """Only complete worker records. A worker can die in the middle of its last line."""
    for path in sorted((src / 'records').glob('*.jsonl')):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            with path.open('rb') as stream:
                for line in stream:
                    try:
                        r = json.loads(line)
                        if healthy(r):
                            yield r
                    except (ValueError, TypeError, KeyError, ArithmeticError):
                        continue
        except OSError:
            continue


def linear(src, dst, folder, sid, row):
    """The look pass needs this worker's exact linear render and shot settings.
    Every frame that comes over for one shot must agree on the same settings."""
    view = folder / (sid + '.json')
    exr = folder / ('%04d.exr' % row['frame'])
    pending = []
    for path, key in ((view, 'view_sha256'), (exr, 'exr_sha256')):
        os.link(src / 'exr' / path.name, path, follow_symlinks=False)
        if path.is_symlink() or not path.is_file() or evidence.digest(path) != row[key]:
            return False
        target = dst / 'exr' / path.name
        if target.is_symlink():
            return False
        if target.exists():
            if not target.is_file() or evidence.digest(target) != row[key]:
                return False
        else:
            pending.append((path, target))
    if evidence.read(view)['shot'] != sid or exr.stat().st_size != row['exr_bytes']:
        return False
    for path, target in pending:
        os.link(path, target)
    return True


def promote_frame(src, dst, group, f, size, row, look):
    # The worker publishes by rename. Take links to a particular pair, since even a
    # closed queue can have a late worker. Check those files and publish JSON last.
    fid = row['frame']
    with tempfile.TemporaryDirectory(dir=dst, prefix='.frame-') as folder:
        png = Path(folder) / ('%04d.png' % fid)
        receipt = png.with_suffix('.json')
        for path in (receipt, png):
            os.link(src / 'out' / path.name, path, follow_symlinks=False)
            if path.is_symlink() or not path.is_file():
                return False
        rec = evidence.farm_frame(Path(folder), group, fid, f, size)
        if not {'begin', 'render_s', 'mean', 'std'} <= rec.keys() or any(row[k] != v for k, v in rec.items()):
            return False
        image, done = dst / 'out' / png.name, dst / 'out' / receipt.name
        if image.is_symlink() or done.is_symlink() or (dst / 'open').exists():
            return False
        present, finished = image.exists(), done.exists()
        if present and (not image.is_file() or evidence.digest(image) != rec['sha256']):
            return False
        if finished and (not present or not done.is_file() or lib.read_json(done) != rec):
            return False
        if look != ('exr_bytes' in row) or (look and not linear(src, dst, Path(folder), group['sid'], row)):
            return False
        if not present:
            os.link(png, image)
        if not finished:
            os.link(receipt, done)
        return True


def promote(src, dst, plan, log=print):
    """Return the frame IDs that the final queue can skip. Any missing or doubtful
    frame stays in its ordinary chunk for a worker to render."""
    src, dst = Path(src), Path(dst)
    old = lib.read_json(src / 'plan.json')
    look = plan.get('look_after', False)
    if (not isinstance(old, dict) or old.get('kind') != 'ahead' or not isinstance(old.get('groups'), list)
            or type(look) is not bool or old.get('look_after', False) is not look or not plan.get('resolution')
            or old.get('resolution') != plan['resolution'] or not (src / 'closed').is_file()
            or (dst / 'open').exists() or (src / 'out').is_symlink() or (dst / 'out').is_symlink()):
        return []
    if look:
        if (src / 'exr').is_symlink() or (dst / 'exr').is_symlink():
            return []
        (dst / 'exr').mkdir(exist_ok=True)
    wanted, taken = {}, {}
    for i, (before, group) in enumerate(zip(old['groups'], plan['groups']), 1):
        if matches(before, group):
            for f in group.get('pick') or range(1, group['frames'] + 1):
                wanted[i * 1000 + f] = group, f
    for row in published(src):
        fid = row['frame']
        if fid not in wanted or fid in taken:
            continue
        group, f = wanted[fid]
        try:
            if promote_frame(src, dst, group, f, plan['resolution'], row, look):
                taken[fid] = row
        except (OSError, KeyError, ValueError, TypeError, ArithmeticError):
            continue
    ids = sorted(taken)
    with tempfile.NamedTemporaryFile(mode='w', dir=dst, delete=False) as tmp:
        for fid in ids:
            tmp.write(json.dumps(taken[fid]) + '\n')
    os.replace(tmp.name, dst / 'records/ahead.jsonl')
    lib.write_json(dst / 'promoted.json', dict(source=src.name, frames=ids))
    log('farm: %s supplied %d frames' % (src.name, len(taken)))
    return sorted(taken)


def active(farm):
    run = farm.parent
    cfg = lib.read_json(run / 'config.json') or {}
    plan = lib.read_json(farm / 'plan.json')
    return (isinstance(cfg, dict) and cfg.get('lock_queue') is True and not cfg.get('farm_hold')
            and isinstance(plan, dict) and plan.get('kind') == 'ahead' and plan.get('look_after') is lookfarm.on(cfg)
            and current(run) == farm and (farm / 'open').is_file() and not (farm / 'closed').exists()
            and not any((run / n).exists() for n in ('farm/open', 'stage/5-fix.json', 'farm_hold.json',
                                                       'stop.flag', 'failed.flag', 'blocked.json')))


def pending(run):
    """A GPU session or a code task can use the device. This queue has last place."""
    try:
        return any(n.startswith('g_') and n.endswith('.json') for n in os.listdir(run / 'q/todo'))
    except OSError:
        return False


def ready(run, until):
    farm = current(run)
    if not farm:
        return None
    try:
        q = fq.Queue(farm, 'node')
        if pause(q, until):
            return None
        if not q.body_waiting():
            q.requeue_dead()
        if q.takeable(until):                           # a chunk waits that fits this node, by the rule its worker claims by (farmfit.py)
            return farm
    except (OSError, ValueError, IndexError):
        pass


def pause(q, until):
    import flow
    run = q.farm.parent
    def urgent(r):
        return pending(r) or flow.ready(r, until) is not None

    return not active(q.farm) or urgent(run) or q.waiting_elsewhere(urgent)
