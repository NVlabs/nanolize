# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Proof farms. The lock still owns its clock, its attempt, and every file a judge may see.

One temporary entry in q/proofs per live lock. Its farm is private to this attempt, outside both
the session and the final farm. Only queue/ is writable in the task. The path of the saved file,
the outer clock and the claim come from the node that started it, never from the build.
"""
import json
import os
import tempfile
import time
from pathlib import Path

import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import fq


def task(kit, sid, log):
    """An experiment may substitute its own kit. Never mix two versions of the renderer."""
    source = Path(__file__).resolve().parent.parent / 'kit'
    if kit.resolve() != source:
        for script in ('lockqueue.py', 'reel.py', 'shotcheck.py', 'cuda_setup.py'):
            if not (kit / script).is_file() or (kit / script).read_bytes() != (source / script).read_bytes():
                log('lock_queue:', script, 'differs in the kit of this run, locking', sid, 'locally')
                return {}
    return dict(proof=sid)


def command(box, task):
    """Run the author's build in the usual box, before the checks get their queue.
    Both boxes start in the same attempt. The command strings stay arguments to bash
    inside the sandbox, even for a variant with settings quoted on its command line."""
    check = 'blender -b --disable-autoexec out/scene_%s.blend ' % task['proof'].lower()
    build, sep, rest = task['cmd'].rpartition(' > out/build.log 2>&1 && ' + check)
    if not sep or ' -P ~/kit/shotcheck.py -- ' not in rest:
        raise ValueError('unrecognized proof command')
    script = 'build=$1; check=$2; shift 2; env -u BOX_PROOF "$@" bash -c "$build" && exec "$@" bash -c "$check"'
    return ['bash', '-c', script, 'lock', build + ' > out/build.log 2>&1', check + rest, *box]


def prepare(run, task, work, claim):
    farm = Path(tempfile.mkdtemp(prefix='proof-', dir=run))
    for d in ('logs', 'workers', 'queue/todo', 'queue/claimed', 'queue/done', 'queue/dups', 'queue/out', 'queue/present'):
        (farm / d).mkdir(parents=True)
    plan = dict(kind='proof', task=task['name'], work=str(work), sid=task['proof'], deadline=task['deadline'],
                claim=claim.name, inode=claim.stat().st_ino, question=task['question'])
    if task.get('against'):
        # A restart or a late seat must still leave the movie its own allowance.
        review = dict(question=task['question'], latest=task['deadline'] - 60 * task['review']['reel'],
                      seconds=60 * task['review']['look'] + task['grace'])
        (farm / 'queue/review').write_text(json.dumps(review))
    (farm / 'plan.json').write_text(json.dumps(plan))
    markers = run / 'q/proofs'
    markers.mkdir(exist_ok=True)
    (markers / farm.name).touch()
    return farm


def close(farm):
    if farm is not None:
        try:
            (farm.parent / 'q/proofs' / farm.name).unlink(missing_ok=True)
        except OSError:
            pass                                      # a lost claim is never live, even with its marker


def superseded(r):
    # The check can have closed its queue and still be making the movie. Only
    # the claim or a terminal task record tells us this attempt has lost its job.
    q = r['run'] / 'q'
    try:
        return ((q / 'done' / (r['task']['name'] + '.json')).exists()
                or not os.path.samestat(r['claim_stat'], (q / 'run' / r['file']).stat()))
    except FileNotFoundError:
        return True
    except OSError:
        return False                       # retry at the next poll


def active(farm, plan=None):
    run = farm.parent
    try:
        if plan is None:
            plan = json.loads((farm / 'plan.json').read_text())
        return (time.time() < plan['deadline'] and (run / 'q/proofs' / farm.name).is_file()
                and not (run / 'q/done' / (plan['task'] + '.json')).exists()
                and (run / 'q/run' / plan['claim']).stat().st_ino == plan['inode']
                and not (farm / 'queue/closed').exists()
                and not any((run / f).exists() for f in ('stop.flag', 'failed.flag', 'blocked.json')))
    except (OSError, ValueError, KeyError, TypeError):
        return False


def ready(run, until, usable=lambda farm: True):
    """A queue that actually has pictures and a lock still there to take them."""
    try:
        names = os.listdir(run / 'q/proofs')
    except OSError:
        return None
    choices = []
    for name in names:
        farm = run / name
        body = farm / 'queue'
        try:
            if not (body / 'open').exists():
                continue
            plan = json.loads((farm / 'plan.json').read_text())
            if not active(farm, plan) or not usable(farm):
                continue
            n = slots(farm, until)
            if n:
                choices.append((n / (1 + len(os.listdir(farm / 'workers'))), farm))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return max(choices)[1] if choices else None


def slots(farm, until):
    """Do not launch more copies of Blender for pictures already being opened on other devices."""
    body = farm / 'queue'
    try:
        if (body / 'todo').is_symlink():
            return 0
        jobs = sorted(n for n in os.listdir(body / 'todo') if n.endswith('.json'))
        live = {p.stem for p in (farm / 'workers').glob('*.hb') if time.time() - p.stat().st_mtime < fq.DEAD_AFTER}
        if jobs:
            if not fq.fits(fq.parse(jobs[0])[2], until):
                return 0
            return max(0, len(jobs) - len(live.difference(os.listdir(body / 'present'))))
        warm = body / 'warm'
        if warm.is_file() and not warm.is_symlink():
            return max(0, int(warm.read_text()) - len(live))
    except (OSError, ValueError, IndexError):
        pass
    return 0


def receipts(out, sid, files):
    # A hash of the whole set binds what came back. Check it was also a whole
    # set of receipts, even if a lock lost a row before the node took that hash.
    from evidence import read, require
    from take import reel
    require('lock_receipts.json' in files, 'missing lock receipts')
    ledger = read(out / 'lock_receipts.json')
    ck = read(out / 'check/check.json')
    pin = dict(shot=sid, blend_sha256=ck['blend_sha256'], camera=ck['as_delivered']['camera'])
    require(ledger['pin'] == pin and ledger['calibration']['samples'] == ck['timing']['samples'], 'wrong lock receipts')
    movie = read(out / 'check/reel.json') if 'check/reel.json' in files else {}
    stills = {name for name in ck['proofs'] if name.startswith(('proof_f', 'small_f'))}
    frames = set(movie.get('frames', []))
    long = ck.get('take') or {}
    timed = {x['frame'] for x in long.get('timed', []) if x['by'] == 'frame'}
    if not long and (ck.get('farm_frame') or {}).get('by') == 'frame':
        shot, = [s for s in read(out / 'contracts.json')['shots'] if s['id'] == sid]
        timed.add((1 + shot['frames']) // 2)
    last = walked = 0
    for r in ledger['receipts']:
        job, ticket = r['job'], r['ticket']
        kind, frame = job['kind'], job['frame']
        require(last < ticket <= ledger['issued'] and r['pin'] == pin and r['wid'] and 0 < r['seconds'] < float('inf'),
                'invalid lock receipt')
        last = ticket
        if kind == 'still':
            name = reel.proof_name(frame, job['pct'])
            require(files['check/' + name] == r['sha256'], 'wrong still receipt')
            stills.remove(name)
        elif kind == 'reel':
            name = 'reel/f%04d.jpg' % frame
            require(movie['sha256'][name] == r['sha256'] and job['samples'] == movie['samples'] and job['size'] == movie['size'],
                    'wrong reel receipt')
            frames.remove(frame)
        elif kind == 'timed':
            timed.discard(frame)
        else:
            require(kind == 'walk', 'unknown lock receipt')
            if frame == walked + 1:             # only the continuous prefix counted for the walk
                walked += len(r['paths']['the camera'])
    require((long.get('walk') or {}).get('frames', walked) == walked, 'missing walk receipt')
    require(not (stills or frames or timed), 'missing lock receipt')


def receive(ns, names, ready, repairs=None):
    """Act on each final publication once. Do not use a draft, even on replay."""
    if not ns['CFG'].get('lock_queue'):
        records = ns['wait'](names)
        for name in names:
            ready(name)
        return records

    started = set()

    def progress(done):
        for name in names:
            if name in done and name not in started:
                ready(name)
                started.add(name)
        if repairs:
            repairs.poll(done)

    return ns['wait'](names, progress=progress)


def candidates(ns, shots, names):
    """Only called once the shared set and any layers are final."""
    by = {s['id'] + c: s for s in shots for c, _ in ns['CANDS']}
    started = set()

    def submit(name):
        s = by[name]
        sid = s['id']
        if ns['author'](name, sid):
            mods = ns['shot_modules'](name, sid)
            if any(p.name == 'shot_%s.py' % sid.lower() for p in mods):
                ns['lock'](name, sid, mods, s['size'])
                started.add(name)

    records = receive(ns, names, submit)
    return records, [n for n in names if n in started]


class Repairs:
    """An early look can refuse a long repair. It can never elect it.

    Only the scheduler asks judges. The lock writes its completed check, waits for the
    answer in the workers' read-only directory, then either stops or spends the rest of
    its clock on the reel. Admission and any vote still require a completed task.
    """
    def __init__(self, ns):
        self.ns = ns
        self.run = ns['RUN']
        self.before = {}
        self.looking = {}

    def submit(self, name, sid, mods, size, pre, original=None):
        ns = self.ns
        opts = {}
        if ns['CFG'].get('lock_queue'):
            self.before['lock_' + name] = (pre, original)
            cfg = ns['CFG']
            proofs = {v['name']: v['proof'] for v in (pre, original) if v}
            close = ns['CLOSURE'].mode() == 'act' and cfg.get('closure_wait_min', 10) > 0
            opts['against'] = dict(versions=proofs, keep=cfg['fix_keep'], drop=cfg.get('closure_drop', 2) if close else None)
        ns['lock'](name, sid, mods, size, **opts)

    def wait(self, names):
        if not self.before:
            return self.ns['wait'](names)
        return self.ns['wait'](names, progress=self.poll)

    def poll(self, received):
        import lib
        for marker in (self.run / 'q/proofs').glob('proof-*'):
            farm = self.run / marker.name
            reply = farm / 'workers/review.json'
            if reply.exists() or not (farm / 'queue/waiting').is_file():
                continue
            plan = lib.read_json(farm / 'plan.json') or {}
            name = plan.get('task')
            if name not in self.before or not active(farm, plan):
                continue
            task = lib.C.SUB[name]
            out = Path(plan['work']) / 'out'
            if plan['question'] != task['question'] or out.parents[1] != Path(task['dir']):
                raise lib.QuestionChanged('wrong repair attempt for ' + name)
            sid = task['proof']
            pre, original = self.before[name]
            try:
                if farm not in self.looking:
                    reason = self.check(sid, out, pre, original)
                    if not reason:
                        self.looking[farm] = self.begin(sid, out, farm.name)
                else:
                    reason = None
                if not reason and self.looking[farm]:
                    reason = self.look(sid, pre, self.looking[farm])
                    if reason is None:
                        continue
            except lib.QuestionChanged:
                raise
            except Exception as exc:
                # An unavailable early check cannot refuse a shot. The final gates still apply.
                self.ns['log']('early look at', name, 'unavailable:', str(exc)[:300])
                reason = ''
            if active(farm, plan) and (farm / 'queue/waiting').exists():
                lib.write_json(reply, dict(question=plan['question'], refused=reason or '',
                                           look=farm.name if reason and self.looking.get(farm) else None))
                if reason:
                    self.ns['log'](name, 'stopped before its reel:', reason)

    def check(self, sid, out, pre, original):
        import evidence
        ns = self.ns
        _, chk = evidence.lock(out, sid, ns['nframes'](sid), ns['RX'], ns['RY'], True, movie=False)
        added = ns['new_failures'](pre['check'], chk) or (original and ns['new_failures'](original['check'], chk))
        if added:
            return 'newly failed rules %s' % added
        n0, n1 = [c['visible']['pieces_ge_64px'] for c in (pre['check'], chk)]
        if n0 and n1 < ns['CFG']['fix_keep'] * n0:
            return 'fewer things in the frame (%d visible pieces, before %d)' % (n1, n0)

    def begin(self, sid, out, attempt):
        import lib
        import pilots
        ns, run, cfg = self.ns, self.run, self.ns['CFG']
        if ns['CLOSURE'].mode() != 'act' or cfg.get('closure_wait_min', 10) <= 0 or not pilots.chosen(run, sid):
            return
        if cfg.get('pilot_probe', True) and cfg.get('pilot_probe_gpu', 1) and not spare(run):
            return                                      # on a single device do the look after the vote
        hand = ns['HAND']
        shot = next(s for s in lib.read_json(hand / 'contracts.json')['shots'] if s['id'] == sid)
        return pilots.close_begin(run, sid, out, shot, lib.read_json(hand / 'regions.json') or [], cfg,
                                  task=ns['code_task'], log=ns['log'], chosen_version=False, strict=True, attempt=attempt)

    def look(self, sid, pre, st):
        import closure
        import pilots
        cfg, tag = self.ns['CFG'], st['tag']
        late = time.time() >= st['at'] + 60 * cfg.get('closure_wait_min', 10)
        if late:
            return ''                                    # never settle a look early with a missing answer
        saved = pilots.read(pilots.state_file(self.run, sid, tag)) or {}
        if saved.get('stage') == 'asked' and any(not (self.run / 'q/done' / (j['name'] + '.json')).exists()
                                                for e in saved['elements'] for j in e.get('judges', [])):
            return None
        state = pilots.close_step(self.run, sid, cfg, tag=tag, log=self.ns['log'], strict=True)
        if state == 'done':
            worse = closure.compare_looks(self.run, sid, closure.tag_of(pre['dir']), tag, cfg.get('closure_drop', 2))
            if worse:
                return 'the close look at the fix: ' + '; '.join(worse)
        if state in ('done', 'none', 'closed'):          # closed: nobody is asked about this look any more (pilots.close_step)
            return ''


def spare(run):
    """The exclusive repair cannot run its own probe. Look for a free device at a live node."""
    import lib
    for f in (run / 'q/agents').glob('*.json'):
        row = lib.read_json(f) or {}
        if lib.fresh(f) and any(not tasks and g not in row.get('workers', []) for g, tasks in row.get('sessions', {}).items()):
            return True
    return False


def refusal(run, sid, name):
    import lib
    import pilots
    rec = lib.read_json(run / 'q/done' / ('lock_' + name + '.json')) or {}
    if rec.get('early_look'):
        state = pilots.read(pilots.state_file(run, sid, name)) or {}
        if state.get('attempt') != rec['early_look'] or state.get('stage') != 'done':
            raise lib.QuestionChanged('changed early look: ' + name)
        pilots.check_saved_look(run, state)
    return rec.get('refused')
