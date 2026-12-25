# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Pull the pictures of one lock. The controller runs inside shotcheck and then reel.
Each may do all the work itself. A helper runs inside pworker on one other free device.

Paths under the queue are relative to it. The two sandboxes see the same files under
different names. Never take a source file, program or destination path from a chunk.
"""
import json
import math
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

if os.environ.get('BOX_PROOF'):                         # the node gives the lock just the modules of the queue (box.sh)
    sys.path.insert(0, os.environ['BOX_PROOF'])
import fq
import reel


def read(path):
    return json.loads(path.read_text())


def before(out, sc, report, take):
    """Cheap, unconditional refusals of evidence.lock, before even the timing renders."""
    sid = report['shot']
    rep = read(out / 'preview/build_report.json')
    setup, = rep['shots']
    if rep['base']['ok'] is not True or setup['id'] != sid or setup['ok'] is not True:
        raise ValueError('shot setup failed')
    expected = rep.get('shot') if (out / ('shot_%s.py' % sid.lower())).exists() else setup
    if not expected or expected.get('ok') is not True:
        raise ValueError('shot module missing or failed')
    if not sc.camera or expected['camera'] != report['as_delivered']['camera']:
        raise ValueError('wrong lock camera')
    if take:
        if report['as_delivered']['frames'] != [1, take['n']]:
            raise ValueError('the file was authored for another frame range')
        cut = reel.camera_cut(sc, sc.camera, take['n'])
        if cut:
            raise ValueError(cut)


def after(report, data):
    """Rules that by themselves make a shot ineligible. Others still go to the vote."""
    hard = ['not_black', 'camera_kind_ok']
    if data:
        import channels
        hard.extend(channels.RULES)
    failed = [k for k in hard if report['rules'].get(k, True) is not True]
    if failed:
        report['errors'].append('lock refused before the reel: ' + ', '.join(failed))


class Queue(fq.Queue):
    def __init__(self, farm, wid):
        super().__init__(farm / 'queue', wid)
        self.workers = farm / 'workers'                 # read-only to the task

    def _alive(self, owner, now):
        # If the lock itself dies this entire queue is abandoned with its claim.
        return owner == 'lock' or super()._alive(owner, now)

    def requeue_dead(self):
        # A single lock can have many helpers waiting for more tickets. Only
        # the controller needs to scan the whole set of heartbeats for losses.
        return super().requeue_dead() if self.wid == 'lock' else []

    def note(self, what, base, **kw):
        if self.wid != 'lock' and fq.records is not None:
            fq.records.event(self.farm.parent.parent, 'chunk', what=what, chunk=base[:-5], by=self.wid,
                             proof=self.farm.parent.name, **kw)


def picture(job):
    return {'still': 'picture.png', 'reel': 'picture.jpg'}.get(job['kind'])


class Renderer:
    def __init__(self, sc, cam, pin):
        self.sc, self.cam, self.pin = sc, cam, pin
        self.reel = False

    def run(self, job, folder):
        sc, cam, kind = self.sc, self.cam, job['kind']
        if kind == 'walk':
            start = time.time()
            paths = reel.walk_range(sc, job['names'], job['frame'], job['last'], job['stop'])
            return dict(seconds=time.time() - start, paths=paths)
        if kind == 'reel':
            if not self.reel:
                reel.setup_reel(sc, sc.frame_end, sc.render.fps, *job['size'])
                reel.fresh(sc, job['samples'])
                sc.cycles.time_limit = job['limit']
                self.reel = True
            elapsed = reel.render(sc, cam, job['frame'], folder / picture(job))
        elif kind == 'timed':
            elapsed = reel.timed_frame(sc, cam, job['frame'])
        elif kind == 'still':
            # No check render can leave another one with its shutter off or its time limit reduced.
            r, c = sc.render, sc.cycles
            blur, limit = r.use_motion_blur, c.time_limit
            try:
                r.use_motion_blur = False
                elapsed = reel.still(sc, cam, job['frame'], job['pct'], folder / picture(job), limit)
            finally:
                r.use_motion_blur, r.resolution_percentage, c.time_limit = blur, 100, limit
                sc.update_tag()
        else:
            raise ValueError('unknown proof picture')
        return dict(seconds=elapsed)

    def publish(self, q, chunk):
        """One ticket even for a walk range. A late copy cannot replace a completed directory."""
        elapsed = None
        ticket, = chunk.frames
        dst = q.out / ('%04d' % ticket)
        if not dst.exists():
            path = q.claimed / (chunk.base + '@' + (chunk.owner or q.wid))
            try:
                spec = read(path)
            except FileNotFoundError:
                if chunk.dup:
                    return                              # finished or requeued during the claim
                raise
            if time.time() >= spec['stop']:
                q.finish(chunk)
                return
            job = spec['job']
            if spec['pin'] != self.pin or spec['frames'] != [ticket]:
                raise ValueError('proof chunk from another lock')
            tmp = Path(tempfile.mkdtemp(dir=q.farm))
            try:
                result = self.run(job, tmp)
                elapsed = result['seconds']
                if picture(job):
                    result['sha256'] = reel.digest(tmp / picture(job))
                rec = dict(ticket=ticket, job=job, wid=q.wid, pin=self.pin, **result)
                (tmp / 'receipt.json').write_text(json.dumps(rec, allow_nan=False))
                try:
                    tmp.rename(dst)
                except OSError:
                    if not dst.is_dir():
                        raise
            finally:
                if tmp.exists():
                    shutil.rmtree(tmp)
        q.finish(chunk)
        return elapsed


def receipt(q, ticket, job, pin, dest=None):
    folder = q.out / ('%04d' % ticket)
    r = read(folder / 'receipt.json')
    if (folder.is_symlink() or r['ticket'] != ticket or r['job'] != job or r['pin'] != pin or not r['wid']
            or not math.isfinite(r['seconds']) or r['seconds'] <= 0):
        raise ValueError('wrong proof receipt for ticket %s' % ticket)
    if dest is not None:
        src = folder / picture(job)
        if src.is_symlink() or not src.is_file():
            raise ValueError('missing proof picture for ticket %s' % ticket)
        shutil.copyfile(src, dest)
        if reel.digest(dest) != r['sha256']:
            raise ValueError('changed proof picture for ticket %s' % ticket)
        src.unlink()                                     # there is only one copy to keep
    return r


class Controller:
    def __init__(self, out, sid, check=None):
        import bpy
        self.out = Path(out)
        self.q = Queue(Path(os.environ['BOX_PROOF']), 'lock')
        d = self.q.farm
        self.ledger = self.out / 'lock_receipts.json'
        self.end = float((self.out.parent / 'DEADLINE').read_text())
        sc = bpy.context.scene
        if check is not None:
            self.pin = dict(shot=sid, blend_sha256=check['blend_sha256'], camera=sc.camera.name)
            (d / 'scene.json').write_text(json.dumps(self.pin))
            self.rows = []
            self.calibration = dict(check['timing'])
            self.number = 0
            (d / 'open').touch()
        else:
            state = read(self.ledger)
            self.pin, self.rows, self.calibration = state['pin'], state['receipts'], state['calibration']
            self.number = state['issued']
            if self.pin['shot'] != sid or self.pin['blend_sha256'] != reel.digest(bpy.data.filepath):
                raise ValueError('the lock changed before its reel')
        self.renderer = Renderer(sc, sc.camera, self.pin)
        self.timed = {}
        self.spent = []

    def devices(self, until=0):
        # A helper leaving soon can take a ticket, but the plan cannot count
        # on that device for every wave of the reel.
        now = time.time()
        cost = self.calibration.get('reel_next_s', reel.WALK_S)
        total = 1
        for marker in (self.q.farm / 'present').iterdir():
            try:
                end = float(marker.read_text())
                if end >= until and self.q._alive(marker.name, now) and fq.fits(cost, end):
                    total += 1
            except (OSError, ValueError):
                pass
        return total

    def warm(self, count):
        # The two probes are serial. Other devices can open the file during them.
        (self.q.farm / 'warm').write_text(str(count - 1))

    def probes(self, cold, warm):
        self.calibration.update(reel_first_s=cold, reel_next_s=warm)
        (self.q.farm / 'warm').unlink(missing_ok=True)

    def save(self):
        self.ledger.write_text(json.dumps(dict(pin=self.pin, issued=self.number, calibration=self.calibration, receipts=self.rows), indent=1))

    def review(self):
        """Before the reel, the scheduler may already know why a repair cannot win."""
        request = self.q.farm / 'review'
        if not request.exists():
            return
        req = read(request)
        until = min(self.end, req['latest'], time.time() + req['seconds'])
        waiting = self.q.farm / 'waiting'
        waiting.touch()
        answer = self.q.workers / 'review.json'
        while time.time() < until:
            if answer.exists():
                result = read(answer)
                if result['question'] != req['question']:
                    raise ValueError('the early look was at another repair')
                if result['refused']:
                    raise ValueError('repair refused before reel: ' + result['refused'])
                return
            time.sleep(.5)
        waiting.unlink(missing_ok=True)
        print('LOCK no early answer in time, proceeding to the full proof', flush=True)

    def close(self):
        (self.q.farm / 'closed').touch()
        self.save()

    def batch(self, jobs, cost, stop, dest=None):
        """Post a wave and work alongside any helpers. The controller alone copies evidence.
        Keep a complete pass when a finer one runs out of time. A walk can use a prefix."""
        if not jobs:
            return []
        q = self.q
        kind = jobs[0]['kind']
        # Leave the same margin for the last render as the local reel.
        latest = stop - 1.05 * cost if kind == 'reel' else stop
        start = self.number + 1
        for job in jobs:
            self.number += 1
            tmp = q.farm / '.chunk'
            tmp.write_text(json.dumps(dict(frames=[self.number], pin=self.pin, job=job, stop=latest)))
            os.replace(tmp, q.todo / fq.chunk_name(0, self.number, cost))
        todo = set(range(start, self.number + 1))
        while True:
            local = latest
            if kind == 'reel':
                # A helper can be stopped. The controller still has to make
                # the movie from the last complete pass before the task ends.
                estimate = reel.next_cost(self.spent, cost, self.calibration.get('reel_first_s', 0), jobs[0]['samples'])
                local = min(local, stop - 1.05 * estimate)
            if time.time() < local:
                chunk = q.claim(prefer_group=0)
                if chunk is not None:
                    elapsed = self.renderer.publish(q, chunk)
                    if kind == 'reel' and elapsed:
                        self.spent.append(elapsed)
                    continue
            todo.difference_update(int(n) for n in os.listdir(q.out) if n.isdigit())
            if not todo:
                break
            now = time.time()
            if now >= stop or (now >= local and q.body_waiting() and (now >= latest or self.devices() == 1)):
                if kind != 'walk':
                    return None
                jobs = jobs[:min(todo) - start]
                break
            time.sleep(.1)
        rows = [receipt(q, i, job, self.pin, dest(job) if dest else None)
                for i, job in enumerate(jobs, start)]
        self.rows.extend(rows)
        print('LOCK joined %d chunks, %d on other devices' % (len(rows), sum(r['wid'] != 'lock' for r in rows)), flush=True)
        return rows

    def check(self, places, take, mid, blur):
        # A sharp middle still doubles as the farm measurement when the file has no motion blur.
        jobs = [dict(kind='still', frame=f, pct=pct) for f, pct in dict.fromkeys(places)]
        if take:
            jobs.extend(dict(kind='timed', frame=f) for f in take['timed'] if f != mid or blur)

        def dest(job):
            if job['kind'] == 'still':
                return self.out / 'check' / reel.proof_name(job['frame'], job['pct'])
        rows = self.batch(jobs, self.calibration['est_frame_s'], self.end, dest)
        if rows is None:
            raise RuntimeError('lock clock ended before the last proof picture')
        self.timed = {r['job']['frame']: r['seconds'] for r in rows if r['job']['kind'] == 'timed'}
        stills = {(r['job']['frame'], r['job']['pct']): r['seconds'] for r in rows if r['job']['kind'] == 'still'}
        if take and not blur and not round(stills[mid, 100], 1):     # too fast to price from the rounded measurement
            self.timed[mid] = self.timing(mid)
        return stills

    def timing(self, frame):
        rows = self.batch([dict(kind='timed', frame=frame)], self.calibration['est_frame_s'], self.end)
        return rows[0]['seconds']

    def paths(self, names, n, stop):
        width = math.ceil(n / self.devices())
        jobs = [dict(kind='walk', frame=f, last=min(n, f + width - 1), names=names, stop=stop)
                for f in range(1, n + 1, width)]
        rows = self.batch(jobs, reel.WALK_S, stop)
        paths = {name: [] for name in ['the camera', "the camera's aim"] + names}
        for r in rows or []:
            part, job = r['paths'], r['job']
            count = len(part['the camera'])
            if count > job['last'] - job['frame'] + 1 or set(part) != set(paths) or any(len(v) != count for v in part.values()):
                raise ValueError('incomplete paths in the walk')
            for name, path in paths.items():
                path.extend(part[name])
            if count < job['last'] - job['frame'] + 1:
                break                                     # never measure a step across a gap
        return paths

    def pictures(self, frames, folder, sc, stop, cost):
        jobs = [dict(kind='reel', frame=f, samples=sc.cycles.samples, size=[sc.render.resolution_x, sc.render.resolution_y],
                     limit=sc.cycles.time_limit) for f in frames]
        self.renderer.reel = True                          # this process has already rendered its pilot pictures
        rows = self.batch(jobs, cost, stop, lambda j: folder / ('f%04d.jpg' % j['frame']))
        if rows is None:
            return None
        return {r['job']['frame']: r['seconds'] for r in rows}


def worker(args, plan):
    import bpy
    import cuda_setup
    import flow
    import release
    farm, wid = args.farm, args.wid
    if not flow.active(farm, plan):
        return
    q = Queue(farm, wid)
    q.requeue_own()
    pin = read(q.farm / 'scene.json')
    path = Path(plan['work']) / 'out' / ('scene_%s.blend' % plan['sid'].lower())
    if (pin['shot'] != plan['sid'] or path.resolve() != path or reel.digest(path) != pin['blend_sha256']):
        raise ValueError('changed proof source')
    if not flow.active(farm, plan):
        return
    bpy.ops.wm.open_mainfile(filepath=str(path), use_scripts=False)
    sc = bpy.context.scene
    if not sc.camera or sc.camera.name != pin['camera']:
        raise ValueError('wrong proof camera')
    cuda_setup.enable_cuda(sc)
    renderer = Renderer(sc, sc.camera, pin)
    marker = q.farm / 'present' / wid
    marker.write_text(str(args.deadline))
    try:
        last = time.time()
        while time.time() < args.deadline and flow.active(farm, plan):
            chunk = q.claim(prefer_group=0, only_group=True)
            if chunk is None:
                if (q.farm / 'warm').exists():
                    last = time.time()
                elif time.time() - last > args.idle:
                    return
                time.sleep(.2)
                continue
            try:
                if not fq.fits(chunk.expect_s, args.deadline):
                    q.release(chunk)
                    return
                release.verify(farm.parent)
                renderer.publish(q, chunk)
                last = time.time()
            except Exception:
                q.release(chunk)
                raise
    finally:
        marker.unlink(missing_ok=True)
