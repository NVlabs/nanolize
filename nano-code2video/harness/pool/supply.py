#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Node supply for a pool: which Slurm jobs to ask for, and when. Runs on the login node as ONE light process
(no threads; a few scheduler requests per minute at most, never two within two seconds, also not from two copies of
this program: the requests of all copies pass one lock). The nodes themselves are all alike (head.sh -> agent.py);
what differs is the shape of the job and what the node is allowed to take.

    supply.py POOL add KIND [N] [--minutes M]     submit N jobs of one kind now
    supply.py POOL auto [options]                 keep the pool supplied until all its runs have ended
    supply.py POOL status                         what was submitted, which nodes are alive (reads files only)
    supply.py POOL cancel                         cancel this pool's jobs that were submitted here

Kinds (KINDS below): where sessions run (few GPUs, many sessions per GPU), where frames are rendered (as many GPUs as
can be had, in whatever shape the cluster has free: whole nodes or parts of nodes, several partitions in one request,
jobs that may be preempted render frames only), and nodes without a GPU for judges, reviewers, sound and schedulers.

How `auto` decides, every 30 s, from files alone (node heartbeats in POOL/nodes, the runs' queues and stage files):
  sessions  every GPU task that waits is put, on paper, on a node that is alive, has room and lives long enough for
            it (a task of its own GPU weighs one GPU, a code task half, a session a quarter), then on the orders that
            should start soon; a node is ordered when a task finds no place, when tasks wait and all of them, with
            those that run, outweigh the session GPUs that have more than FRESH minutes left, or when a run starts
            (tasks that all run have their nodes: they order none). Which kind: the first of
            --sess-kind (a list, each kind with its own limit: gpu8i:2,gpu4L,gpu8:2) that lasts long enough for the
            longest task without a place, is under its limit and has no order that has waited PATIENCE minutes
            in vain; of such a kind one order stays in the queue and the next kind of the list is used;
  cpu       one CPU node as soon as a run exists, up to MAX_CPU when many CPU tasks wait;
  farm      GPU-seconds of frames still to render (once a farm is open: what the run's scheduler has re-priced from
            the frames that are done, RUN/farm_need.json `remaining_gpu_hours`, or without that for each shot the
            frames not yet published x its seconds per frame; before that: the run's forecast, counted from the lead
            before the farm is expected to open) divided by the target farm time, minus the GPUs that render or will.
            Farm jobs are asked for in the order of FARM_SHAPES, never a shape larger than what is missing; an order
            that has not started after PATIENCE minutes is no longer counted on, and is cancelled when it stands in
            the way of the limits.
What the queue delivers. The ledger keeps, for every order, when it was sent and when its node first answered. From
the newest orders of each kind (those of the last RECENT minutes) the supply takes the time within which three of four
were up; an order that waited PATIENCE minutes or more without starting counts as one that would have taken longer,
and when three of four were never up the kind is "not starting". A kind without orders of its own goes by the kinds
with the same request, then by those of the same partitions.
  lead      a farm that is forecast is ordered for that many minutes ahead: the time the kind took lately, plus the
            time until the last order is out (BURST orders a round, and of a queue only so many may wait at once),
            not under LEAD_MIN (which is LEAD unless given: the forecast itself is off by minutes, and the lead that
            was fixed so far is the floor) and not over LEAD_MAX; LEAD_MAX when the queue is not starting the kinds,
            LEAD when there is nothing to go by. The order's line in the log says which it was and why. A forecast
            that is OVERDUE minutes late without a farm is not ordered for.
  kinds     for sessions and for frames alike, the kinds that the limits allow are tried in the order of how soon they
            started lately (in steps of PATIENCE minutes; within a step the order of the list holds).
  leaving   a node counts for frames with the share of the target farm time that it is still there for, counted from
            the moment the farm is expected to open: a session node whose job time runs out as the farm opens counts
            little or nothing, and frames-only jobs are ordered in its place with the same lead.
  need      while a farm runs the need follows the re-priced remainder. Inside a band of BAND (a share of the GPUs
            wanted) nothing is ordered and nothing is taken back; below it orders begin and go on until nothing is
            missing; above it the newest orders that have not started are taken back, as far as the need allows.
            Frames-only nodes that find no chunk leave by themselves after a few minutes.
The limits are hard: --max-sess and --max-farm count every job the cluster may still hold (pending of any age, or
alive), --farm-gpus every GPU of such farm jobs, --max-gpus (if given) every GPU of the pool. What the cluster still
holds is asked once in a while (one request: squeue of the user's jobs): a job that it has forgotten is struck from
the ledger, and a job that carries this pool's mark without being in the ledger is taken in.
A job that is no longer needed ends by itself: a node leaves when every run of the pool has ended, a
frames-only node leaves after a few idle minutes, unless a farm is forecast within the lead it was ordered with,
and any node with GPUs that hosts no scheduler leaves within a minute once nothing in the pool is left for it and
nothing is due before another node could be had (idle.py; every round writes POOL/supply.view.json for that: the
lead of this round and the GPUs still wanted for frames). Orders that have not started are cancelled when they are
not needed, except the session orders of a pool in which a run was released, resumed or taken back to a stage less
than ten minutes ago, or has had no scheduler since: its tasks are not queued yet, so nothing shows the need.

Stop and wait. While an account refuses work (hold.py) no node is ordered for the sessions that wait and none ahead
of a farm, and the same holds for a run that waits for a person, however early its forecast was written. The account is
asked again by a small probe job (at once when the hold was found by counting sessions that ended without work, then
every --probe minutes; not for a hold that a person opened: that one stays until a person lifts it), and GPU nodes
without work leave by themselves. A run that has stopped to wait for a person
(RUN/blocked.json, written by its scheduler) gets no nodes; `auto` stays up while such a run is left, so that the run
goes on as soon as the marker is taken away. The owner is told of both at once: `auto` runs the notifier (notify.py)
in this same process unless --no-notify is given or another notifier holds POOL/notify.lock.

SUPPLY_DRY=1: nothing is sent to Slurm (a stand-in cluster answers; ledger and log go to supply.dry.json/.log)."""
import fcntl
import hashlib
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

V2 = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(V2))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import release  # noqa: E402
import hold  # noqa: E402  (a pool-wide hold while an account refuses work)
import records  # noqa: E402  (what is done by hand is written down)
import farmfit  # noqa: E402  (does a chunk fit the time a node has left: the rule the workers go by)
import fq  # noqa: E402  (the chunks that wait in a farm)
import idle  # noqa: E402  (when capacity may be given up: the rule the nodes leave by, and a run that was just released)
import siteconf  # noqa: E402  (this cluster's account, partitions and paths, read from the site file)
SITE = siteconf.site()
PYNODE = SITE.blender_py   # the python of a compute node
ACCOUNT = SITE.account
CPU_QUEUES = SITE.cpu_partitions      # where a job without a GPU may start: the CPU node of a pool and the probe of a hold
# The kinds of node: name -> (sbatch resources, minutes at most, GPUs, environment). The request (partitions, GPUs, CPUs,
# memory) and the minutes of each kind are this cluster's and come from the site file (`slurm.kinds`, docs/SITE.md);
# how many GPUs a kind stands for and what its nodes may take are the program's.
#   gpu8i gpu8 gpu4 gpu8L gpu4L gpu4i   where sessions run. Short jobs offered to several partitions at once start
#         soonest; a session that works for two hours needs a long node (i: the partition for interactive work,
#         L: the long partitions only).
#   farm8 farm4 farm2    where frames are rendered: any shape, any partition, may be preempted
#   farmL8 farmL4 farmL2 farmL1   frames only, from the long queues alone: for when the short queue is at its limit
#         of nodes per user
#   farmA8 farmA4 farmA2 the same from every queue at once (round 3): the cluster starts the job wherever a place
#         comes up first
#   cpu   judges, reviewers, sound, schedulers. Small and short on purpose: on a full cluster a 32-core, 4-hour CPU
#         job waited for hours while an 8-core, 45-minute one started within a minute; `auto` orders the next one in
#         time. Every CPU queue in one request, as the frame kinds do with theirs. (With one queue alone, a day on
#         which that queue was backed up for hours left a pool without its CPU node, and a hold without the probe
#         that lifts it.)
_GPUS = dict(gpu8i=8, gpu8=8, gpu4=4, gpu8L=8, gpu4L=4, gpu4i=4, farm8=8, farm4=4, farm2=2, farmL8=8, farmA8=8, farmA4=4, farmA2=2,
             farmL4=4, farmL2=2, farmL1=1, cpu=0)
KINDS = {name: SITE.kinds[name] + (_GPUS[name], {'PILOT_FARM_ONLY': '1'} if name.startswith('farm') else
                                   {'PILOT_MAXCPU': '30', 'PILOT_MAXCLAUDE': '10'} if name == 'cpu' else {})
         for name in siteconf.KINDS}
# Orders for frames, in this order and then round again. Whole nodes are rare on a full cluster and parts of nodes are
# not (of 213 idle GPUs, 125 were on nodes that were partly taken), so the shapes are mixed from the first order on,
# and every second order leaves the short queue out, because that one allows few nodes per user.
FARM_SHAPES = ['farmA8', 'farmL8', 'farmA4', 'farmL4', 'farmA8', 'farmL4', 'farmA2', 'farmL2', 'farmL8', 'farmA4', 'farmL2', 'farmL1']
SHORT = ('gpu8', 'gpu4', 'farm8', 'farm4', 'farm2', 'farmA8', 'farmA4', 'farmA2')   # kinds that can land in the short queue (few nodes per user)
LONGER = {'gpu4': 'gpu4L', 'gpu8': 'gpu8L'}   # the same shape, lasting longer
SESS_PER_GPU = 4          # sessions per GPU the supply aims at: the nodes put four together (a node accepts up to 6)
ALL_CLAUDE = 24           # Claude sessions a node takes at once in a pool that starts no Codex session (--max-claude gives another number)
W_OWN, W_CODE = 1.0, 0.5  # GPUs that a task of its own GPU (lock, finish) and a code task (set build, previews) weigh
OVER = ('COMPLETING', 'COMPLETED', 'CANCELLED', 'FAILED', 'TIMEOUT', 'NODE_FAIL', 'BOOT_FAIL', 'DEADLINE', 'OUT_OF_MEMORY')   # job states that are over
RECENT_N = 6              # the newest orders of a kind that say what the queue delivers
NEED_STALE = 300.0        # seconds by which frames may be newer than the re-priced need before it only counts downwards
DRY = bool(os.environ.get('SUPPLY_DRY'))
SIM = None                # the stand-in cluster of a dry run


def now():
    return time.time()


def nap(s):
    time.sleep(s)


from fileio import read_json_p as rj


class Res:
    def __init__(self, returncode, stdout='', stderr=''):
        self.returncode, self.stdout, self.stderr = returncode, stdout, stderr


class Sim:
    """The cluster of a dry run. Orders get ids from 900001 on and stay PENDING until a test starts them; `reject`
    names the kinds whose sbatch fails, `cancel_rc` makes scancel fail."""

    def __init__(self):
        self.jobs, self.next, self.reject, self.cancel_rc, self.calls = {}, 900001, set(), 0, []

    def run(self, cmd):
        self.calls.append((now(), cmd[0]))
        if cmd[0] == 'sbatch':
            name = cmd[cmd.index('-J') + 1]
            if name[4:] in self.reject:
                return Res(1, '', 'sbatch: error: Batch job submission failed (dry run)')
            jid, self.next = str(self.next), self.next + 1
            self.jobs[jid] = dict(state='PENDING', name=name, comment=cmd[cmd.index('--comment') + 1], t=now())
            return Res(0, jid + '\n')
        if cmd[0] == 'squeue':
            return Res(0, ''.join('%s|%s|%s|%s\n' % (i, j['state'], j['name'], j['comment']) for i, j in self.jobs.items()))
        if cmd[0] == 'scancel':
            if self.cancel_rc:
                return Res(self.cancel_rc, '', 'scancel: error (dry run)')
            only = '--state=PENDING' in cmd
            for i in cmd[1:]:
                if i in self.jobs and (not only or self.jobs[i]['state'] == 'PENDING'):
                    del self.jobs[i]
            return Res(0)
        return Res(1, '', 'not a scheduler command')


if DRY:
    SIM = Sim()
# Shared by every copy of this program, of whichever install or pool: requests stay 2.2 s apart. (It was a file inside
# the install; a pool that runs from its own frozen copy of the install would have had a clock of its own.)
STAMP = Path(os.environ.get('SUPPLY_STAMP') or SITE.clock)


def slurm(cmd, timeout=60):
    """One request to the scheduler. Every copy of this program takes the same lock for the whole request, so that
    two requests are never closer than 2.2 s; without the lock no request is made."""
    if SIM is not None:
        return SIM.run(cmd)
    try:
        STAMP.parent.mkdir(parents=True, exist_ok=True)
        f = open(STAMP, 'a')
    except OSError as e:
        return Res(1, '', 'no request made: the shared clock cannot be opened (%r)' % e)
    with f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX)
            wait = os.fstat(f.fileno()).st_mtime + 2.2 - time.time()
            if wait > 0:
                time.sleep(min(wait, 5))
            os.utime(f.fileno())
        except OSError as e:
            return Res(1, '', 'no request made: the shared clock cannot be locked (%r)' % e)
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            p = Res(p.returncode, p.stdout, p.stderr)
        except subprocess.TimeoutExpired:
            p = Res(124, '', 'no answer within %d s' % timeout)
        except OSError as e:
            p = Res(127, '', repr(e))
        try:
            os.utime(f.fileno())
        except OSError:
            pass
    return p


class Pool:
    def __init__(self, path):
        self.dir = Path(path).resolve()
        (self.dir / 'log').mkdir(parents=True, exist_ok=True)
        self.file = self.dir / ('supply.dry.json' if DRY else 'supply.json')
        self.logfile = self.dir / ('supply.dry.log' if DRY else 'supply.log')
        self.jobs = [j for j in (rj(self.file, []) or []) if isinstance(j, dict) and j.get('job')]
        self.tag = 'c2v:%s:%s' % (self.dir.name, hashlib.sha1(str(self.dir).encode()).hexdigest()[:6])   # the mark of this pool's jobs
        self.fail, self.checked = {}, 0.0          # kind: (failed submissions in a row, not again before); last look at the cluster

    def reload(self):
        """Take in what another copy wrote to the ledger meanwhile (an order by hand, a cancel)."""
        disk = rj(self.file, None)
        if not isinstance(disk, list):
            return
        mine = {j['job']: j for j in self.jobs}
        for d in disk:
            if not isinstance(d, dict) or not d.get('job'):
                continue
            j = mine.get(d['job'])
            if j is None:
                self.jobs.append(d)
            else:
                for k in ('seen', 'gone'):
                    if d.get(k) and not j.get(k) and not (k == 'gone' and j.get('back')):
                        j[k] = d[k]

    def save(self):
        self.reload()
        tmp = self.file.with_name('.%s.%d.tmp' % (self.file.name, os.getpid()))
        tmp.write_text(json.dumps([{k: v for k, v in j.items() if k not in ('hb', 'back')} for j in self.jobs], indent=1))
        os.replace(tmp, self.file)

    def view(self, rec):
        """What this round wants, for the nodes to read (idle.py). A dry run writes beside it, like its ledger."""
        try:
            dst = self.dir / ('supply.dry.view.json' if DRY else idle.VIEW)
            tmp = dst.with_name('.%s.%d.tmp' % (dst.name, os.getpid()))
            tmp.write_text(json.dumps(rec))
            os.replace(tmp, dst)
        except OSError:
            pass

    def log(self, *a):
        line = '%s supply %s' % (time.strftime('%H:%M:%S', time.localtime(now())), ' '.join(str(x) for x in a))
        print(line, flush=True)
        with open(self.logfile, 'a') as f:
            f.write(line + '\n')

    max_claude = 0            # --max-claude: Claude sessions a node of this pool takes at once (0: by the kind, or ALL_CLAUDE without Codex)

    def no_codex(self):
        """True when a run of this pool starts no Codex session (its config says `no_codex`, lib.codex_off), or gives
        every seat that writes to a Claude session (`authors`: "claude", lib.seat). The sessions of such a run are
        Claude sessions, so the nodes ordered from then on take as many of those as the
        supply counts on for sessions; otherwise a node keeps Claude sessions to the small number of a second
        family (PILOT_MAXCLAUDE), and the tasks would queue behind it while the supply saw room."""
        cfgs = [rj(run / 'config.json', {}) or {} for run in self.runs()]
        return any(c.get('no_codex') or c.get('authors') == 'claude' for c in cfgs)

    def add(self, kind, minutes=None, why='', env=None):
        res, mx, gpus, env = KINDS[kind][:3] + (dict(KINDS[kind][3], **(env or {})),)
        if not kind.startswith('farm'):
            n = int(self.max_claude or 0) or (ALL_CLAUDE if self.no_codex() else 0)
            if n:
                env['PILOT_MAXCLAUDE'] = str(n)
        try:                                        # the Claude sessions this node will take at once (agent.MAXCLAUDE): fit counts with it
            cap = int(env.get('PILOT_MAXCLAUDE') or os.environ.get('PILOT_MAXCLAUDE') or 8)
        except ValueError:
            cap = None
        f = self.fail.get(kind)
        if f and now() < f[1]:
            return None                             # this kind was refused a moment ago: not again yet
        minutes = int(min(mx, minutes or mx))
        exp = 'ALL,PILOT_HOME=%s' % V2 + ''.join(',%s=%s' % kv for kv in env.items())      # the job runs a copy of head.sh: it must be told the install
        cmd = ['sbatch', '--parsable', '-A', ACCOUNT] + res.split() + ['-t', str(minutes), '-J', 'c2v-' + kind, '--comment', self.tag,
                                                                    '-o', str(self.dir / 'log' / 'node-%j.log'), '--export=' + exp,
                                                                    str(c2vtree.find('head.sh', V2)), str(self.dir), str(minutes)]
        p = slurm(cmd)
        jid = p.stdout.strip().split(';')[0]
        if p.returncode or not jid.isdigit():
            n = (f[0] if f else 0) + 1
            wait = min(900, 30 * 2 ** n)
            self.fail[kind] = (n, now() + wait)
            self.log('sbatch failed for', kind, '(%d in a row; not again for %d s):' % (n, wait), (p.stderr or p.stdout).strip()[-200:])
            if p.returncode == 124:
                self.checked = 0.0                  # it may have been accepted after all: look at the cluster next
            return None
        self.fail.pop(kind, None)
        self.jobs.append(dict(job=jid, kind=kind, gpus=gpus, t=now(), minutes=minutes, why=why, claude=cap))
        self.save()
        self.log('submitted', kind, 'job', jid, '%d min' % minutes, why)
        return jid

    def probe(self, kind):
        """A hold is open on this kind of session (hold.py): a small CPU job asks the account one word; an answer closes the hold."""
        cmd = ['sbatch', '--parsable', '-A', ACCOUNT, '-p', CPU_QUEUES, '-c', '2', '--mem=6G', '-t', '8', '-J', 'c2v-probe', '--comment', 'probe:' + self.dir.name,
               '-o', str(self.dir / 'log' / 'probe-%j.log'), '--wrap', '%s %s %s probe %s' % (PYNODE, c2vtree.find('hold.py', V2), self.dir, kind)]
        p = slurm(cmd)
        self.log('hold on %s sessions: probe job' % kind, p.stdout.strip() or (p.stderr or '').strip()[-160:])

    def runs(self):
        out = idle.listed(self.dir, own=False)
        verified, batch = [], {}
        for run in out:
            try:
                if not ended(run):
                    release.verify(run, batch=batch)
                verified.append(run)
            except release.Mismatch as exc:
                self.log('ALARM', exc)
        return verified

    def nodes(self):
        t, out = now(), {}
        for p in (self.dir / 'nodes').glob('*.json') if (self.dir / 'nodes').is_dir() else []:
            r = rj(p)
            if isinstance(r, dict) and t - r.get('t', 0) < 90:
                r.setdefault('gpus', 0)
                out[p.stem.rsplit('-', 1)[-1]] = r           # by job id
        return out

    def state(self, write=True):
        """(nodes alive, jobs on order: submitted, no heartbeat yet, not known to be gone)."""
        nodes, t, changed = self.nodes(), now(), False
        for j in self.jobs:
            if j['job'] in nodes:
                j['hb'] = t
                if not j.get('seen'):
                    j['seen'], changed = t, True
                    j.pop('cancel', None)
                    if write:
                        self.log('job', j['job'], j['kind'], 'is up after %.1f min' % ((t - j['t']) / 60))
                if j.get('gone'):                   # it was struck too early (the shared disk stalled): it is alive
                    del j['gone']
                    j['back'], changed = t, True
            elif j.get('seen') and not j.get('gone') and t - j['seen'] > j['minutes'] * 60 + 300:
                j['gone'], j['how'], changed = t, 'time limit', True
        if changed and write:
            self.save()
        return nodes, [j for j in self.jobs if not j.get('seen') and not j.get('gone')]

    def reconcile(self):
        """One request: which jobs does the cluster still hold? A job of the ledger that it has forgotten is struck;
        a job that carries this pool's mark and is not in the ledger (a submission whose answer was lost) is taken in."""
        user = os.environ.get('USER') or os.environ.get('LOGNAME') or ''
        if not user:
            return False
        p = slurm(['squeue', '-h', '-u', user, '-o', '%i|%T|%j|%k'])
        self.checked = t = now()
        if p.returncode:
            self.log('could not ask the cluster for its jobs:', (p.stderr or '').strip()[-160:])
            return False
        held = {}
        for line in p.stdout.split('\n'):
            x = line.strip().split('|')
            if len(x) >= 4 and x[0].isdigit() and x[1] not in OVER:
                held[x[0]] = (x[1], x[2], x[3])
        self.reload()
        changed = False
        for j in self.jobs:
            if j.get('gone'):
                continue
            st = held.get(j['job'])
            if st is None:
                if t - j['t'] > 60:                 # ended, cancelled, or it never started
                    j['gone'], changed = t, True
                    j['how'] = 'ended' if j.get('seen') else 'cancelled' if j.get('cancel') else 'left the queue without starting'
                    j.pop('back', None)
                    self.log('job', j['job'], j['kind'], 'is gone:', j['how'])
            elif j.get('cancel'):
                del j['cancel']
                changed = True
                self.log('job', j['job'], j['kind'], 'was to be cancelled and is still there (%s): counted again' % st[0])
        known = {j['job'] for j in self.jobs}
        for jid, (st, name, mark) in held.items():
            if mark == self.tag and jid not in known and name.startswith('c2v-') and name[4:] in KINDS:
                k = KINDS[name[4:]]
                self.jobs.append(dict(job=jid, kind=name[4:], gpus=k[2], t=t, minutes=k[1], why='taken in: it carries this pool\'s mark and was not in the ledger'))
                changed = True
                self.log('job', jid, name[4:], 'carries this pool\'s mark and was not in the ledger: taken in')
        if changed:
            self.save()
        return True


def current(j):
    """A job that is still on order (not started, not known to be gone) or still running."""
    if j.get('gone'):
        return False
    return now() - j['seen'] < j['minutes'] * 60 + 120 if j.get('seen') else True


def take_back(pool, ids, why, pending_only=True):
    """Cancel orders. They stay in the ledger, and count against the limits, until the cluster no longer lists them."""
    p = slurm(['scancel'] + (['--state=PENDING'] if pending_only else []) + list(ids))
    if p.returncode:                                # (also when one of several had ended already: the next look sorts it out)
        pool.log('cancellation not confirmed for', ids, ':', (p.stderr or '').strip()[-200:])
    else:
        for j in pool.jobs:
            if j['job'] in ids and not j.get('gone'):
                j['cancel'] = now()
        pool.save()
        pool.log(why, ids)
    pool.checked = min(pool.checked, now() - 86400)        # look at the cluster at the next round
    return p.returncode == 0


from idle import ended


def blocked(run):
    """A run that has stopped to wait for a person: its scheduler wrote blocked.json and it has not ended."""
    return (run / 'blocked.json').exists() and not (run / 'stop.flag').exists() and not (run / 'failed.flag').exists()


def young(run):
    """A run that has only just been registered: its first GPU sessions are still to come."""
    try:
        return not any(n.endswith('.json') for n in os.listdir(run / 'stage'))
    except OSError:
        return True


def parts(kind):
    """The partitions that a kind is offered to."""
    r = KINDS[kind][0].split()
    return frozenset(r[r.index('-p') + 1].split(',')) if '-p' in r[:-1] else frozenset()


def delivered(jobs, t, patience, recent):
    """What the queue did with the orders of the last `recent` minutes, as the ledger stood at the moment t:
    {kind: [(minutes, started, when ordered), ...]}, the newest first. An order that started gives the minutes from
    the order to the first heartbeat of its node. An order that waited `patience` minutes or more without starting
    (it left the queue, or waits still) gives the minutes it waited: less than it would have taken. An order that was
    taken back sooner says nothing, and neither does a job that was taken into the ledger later."""
    out = {}
    for j in sorted(jobs, key=lambda j: -j.get('t', 0)):
        try:
            t0 = float(j['t'])
            if j['kind'] not in KINDS or t0 > t or t - t0 > recent * 60 or str(j.get('why') or '').startswith('taken in'):
                continue
            seen = float(j.get('seen') or 0)
            if seen and seen <= t:
                x = ((seen - t0) / 60, True, t0)
            else:
                w = (min([float(v) for v in (j.get('cancel'), j.get('gone')) if v] + [t]) - t0) / 60
                if w < patience:
                    continue
                x = (w, False, t0)
        except (KeyError, TypeError, ValueError):
            continue
        out.setdefault(j['kind'], []).append(x)
    return out


def three_of_four(samples):
    """(minutes, reached): the time within which three of four of these orders were up, where an order that waited w
    minutes in vain counts as one that would have taken longer than w (the estimate of Kaplan and Meier for times of
    which some are only known to be longer). When so many did not start that three of four were never up, the answer
    is the longest time seen and `reached` is False: the queue is not starting these."""
    pts = sorted(((x[0], not x[1]) for x in samples))                 # at the same minute a start comes before a wait that ended
    at_risk, waiting = len(pts), 1.0
    for m, in_vain in pts:
        if not in_vain:
            waiting *= 1 - 1.0 / at_risk
            if waiting <= 0.25 + 1e-9:
                return m, True
        at_risk -= 1
    return pts[-1][0], False


def delivery(jobs, t, a):
    """{kind: (minutes, orders, of them started, whose, reached)} for every GPU kind that has something to go by:
    three_of_four() of the newest orders. Whose orders: the kind's own; without any, those of the kinds with the same
    request; without any, those of the kinds that share a partition with it."""
    own, out = delivered(jobs, t, a['patience'], a['recent']), {}
    for k in KINDS:
        if not KINDS[k][2]:
            continue
        for whose, like in (('its own', [k]), ('kinds with the same request', [x for x in own if KINDS[x][0] == KINDS[k][0]]),
                            ('kinds of the same partitions', [x for x in own if KINDS[x][2] and parts(x) & parts(k)])):
            got = sorted((x for y in like for x in own.get(y, [])), key=lambda x: -x[2])[:RECENT_N]
            if got:
                m, reached = three_of_four(got)
                out[k] = (m, len(got), sum(1 for x in got if x[1]), whose, reached)
                break
    return out


def step_of(kind, deliv, a):
    """How many PATIENCE periods the queue took lately to start this kind: 0 within one, or when nothing is known;
    99 when it is not starting."""
    if kind not in deliv:
        return 0
    return int(deliv[kind][0] // max(a['patience'], 0.1)) if deliv[kind][4] else 99


def told(kind, deliv):
    """What the ledger says of a kind, in words for the log."""
    if kind not in deliv:
        return '%s has no order lately' % kind
    m, n, started, whose, reached = deliv[kind]
    of = 'its last %d orders' % n if whose == 'its own' else 'the last %d orders of %s' % (n, whose)
    if not reached:
        return '%s is not starting (%d of %s started; the longest wait %.1f min)' % (kind, started, of, m)
    return '%s took %.1f min lately (three of four; %d of %s started)' % (kind, m, started, of)


def orders_for(gpus, kinds):
    """How many orders it takes to ask for so many GPUs from these kinds: round the list, never a shape larger than
    what is missing, the last order rounded up to the smallest shape."""
    n, small = 0, min(KINDS[k][2] for k in kinds)
    while gpus > 0 and n < 999:
        room = max(gpus, small)
        gpus -= next(KINDS[k][2] for k in (kinds[(n + i) % len(kinds)] for i in range(len(kinds))) if KINDS[k][2] <= room)
        n += 1
    return n


def lead_of(kinds, deliv, gpus, a):
    """(minutes, why): how long before a farm opens the orders must begin so that `gpus` GPUs are up by then, when
    `kinds` are the ones that are tried first (as the list has them, a kind as often as it stands there). The time
    that the slowest of them took lately to start, plus the time until the last order is out: the supply sends BURST
    orders a round, and only so many orders may wait in a queue at once, so that the orders flow no faster than the
    queue starts them. Not under LEAD_MIN, not over LEAD_MAX; LEAD_MAX when the queue is not starting them, and LEAD
    when the ledger says nothing of these kinds."""
    known = [k for k in kinds if k in deliv]
    if not known:
        return a['lead'], 'lead %g min: no order in the last %g min to go by (--lead)' % (a['lead'], a['recent'])
    slowest = max(known, key=lambda k: (not deliv[k][4], deliv[k][0]))
    if not deliv[slowest][4]:
        return a['lead_max'], 'lead %g min (--lead-max): %s' % (a['lead_max'], told(slowest, deliv))
    m, n = deliv[slowest][0], orders_for(gpus, kinds)
    may_wait = (a['max_pending'] if any(k in SHORT for k in kinds) else 0) + (a['max_pending_long'] if any(k not in SHORT for k in kinds) else 0)
    pace = a['burst'] * 60.0 / max(a['poll'], 1.0)                      # orders a minute
    if m > 0:
        pace = min(pace, max(1, may_wait) / m)
    lead = min(a['lead_max'], max(a['lead_min'], m + (n - 1) / pace))
    return lead, 'lead %.0f min: %s, and %d orders take %.1f min to send (bounds %g to %g)' % (
        lead, told(slowest, deliv), n, (n - 1) / pace, a['lead_min'], a['lead_max'])


def stays(n, ref, span):
    """The share of the target farm time that a node is still there for, counted from the moment `ref`."""
    return max(0.0, min(1.0, (n.get('end', 0) - ref) / span))


def demand(pool):
    """(GPU tasks waiting or running, CPU tasks waiting, GPU-seconds of frames of the farms that are open, the farms
    that are forecast). A GPU task is a dict: w (GPUs it weighs), need (seconds a node must still live to take it; 0
    once it runs), node (job id of the node it runs on), code (a code task: a frames-only node may take it too),
    claude (a Claude session: a node takes only so many of those at once, fit). A
    forecast is a dict: run, at (when the farm is expected to open, the time of holds added), gpu_s, late (minutes
    past `at`), stage and source (who wrote it and from what, if the scheduler says). A run that has ended or waits
    for a person has neither tasks nor frames here, and while an account refuses work no forecast counts."""
    t, tasks, nc, farm, ahead = now(), [], 0, 0.0, []
    held = hold.held(pool.dir)                      # kinds of session whose account refuses work: no node is ordered for those
    for run in pool.runs():
        if ended(run):
            continue
        for d in ('todo', 'run'):
            try:
                names = os.listdir(run / 'q' / d)
            except OSError:
                names = []
            for n in names:
                if d == 'todo' and n.startswith('c_'):
                    if held:                        # (a session the hold lets start, hold.lets, counts: a node is ordered for it)
                        cpu = rj(run / 'q' / d / n, {}) or {}
                        if cpu.get('kind') in held and not hold.lets(pool.dir, hold.claim_clock(pool.dir, cpu, run, t), t):
                            continue
                    nc += 1
                    continue
                if not n.startswith('g_'):
                    continue
                rec = rj(run / 'q' / d / n, None)
                if not isinstance(rec, dict):
                    rec = {}                        # taken or finished between the listing and the reading: counted as a session
                if d == 'todo' and rec.get('kind') in hold.KINDS:
                    rec = hold.claim_clock(pool.dir, rec, run, t)      # the clock the node will hold it to: the time of a hold or a wait added
                    if rec.get('kind') in held and not hold.lets(pool.dir, rec, t):
                        continue
                try:
                    ngpu = max(1, int(rec.get('ngpu') or 1))
                    mins, grace = float(rec.get('minutes') or 0), float(rec.get('grace') or 30)
                    hard = float(rec.get('hard') or t)
                except (TypeError, ValueError):
                    ngpu, mins, grace, hard = 1, 0.0, 30.0, t
                code, cl = rec.get('kind') == 'cmd', rec.get('kind') == 'claude'
                w = ngpu * (W_OWN if rec.get('excl') or ngpu > 1 else W_CODE if code else 1.0 / SESS_PER_GPU)
                if d == 'run':
                    tasks.append(dict(w=w, need=0.0, node=n.rsplit('@', 1)[-1].rsplit('-', 1)[-1] if '@' in n else None, code=code, name=n, claude=cl))
                else:                               # a clock that starts at the claim: the node must last the whole task
                    need = mins * 60 + grace + 120 if rec.get('clock') == 'start' and mins else max(0.0, hard - t)
                    tasks.append(dict(w=w, need=need, node=None, code=code, name=n, claude=cl))
        f = run / 'farm'
        if (f / 'open').exists() and not (f / 'closed').exists():
            plan = rj(f / 'plan.json', {}) or {}
            try:
                done = {x for x in os.listdir(f / 'out') if x.endswith('.json') and not x.startswith('.')}
            except OSError:
                done = set()
            left = 0.0
            for gi, g in enumerate(plan.get('groups') or [], 1):     # each shot at its own cost: the dear frames may be the ones left
                try:
                    ids = g.get('pick') or range(1, int(g.get('frames') or 0) + 1)
                    left += float(g.get('expect_s') or 0) * sum(1 for i in ids if '%04d.json' % (gi * 1000 + int(i)) not in done)
                except (TypeError, ValueError, AttributeError):
                    pass
            # what the scheduler has re-priced from the frames that are done counts before the plan's own figure. When
            # frames have come in long after it was written, it can only make the need smaller; and when the plan
            # has no frame left, nothing is needed.
            need = rj(run / 'farm_need.json', {})
            rem = need.get('remaining_gpu_hours') if isinstance(need, dict) else None
            if isinstance(rem, (int, float)) and not isinstance(rem, bool) and rem >= 0 and left > 0:
                try:
                    stale = os.path.getmtime(f / 'out') - os.path.getmtime(run / 'farm_need.json') > NEED_STALE
                except OSError:
                    stale = True
                left = min(left, rem * 3600) if stale else rem * 3600
            farm += left
        elif not (f / 'closed').exists():
            fc = rj(run / 'farm_forecast.json')
            try:                                    # no GPUs are ordered ahead for frames while an account refuses work,
                if fc and not held:                 # and the time a hold took is added to the forecast
                    at = float(fc['at']) + hold.shift(pool.dir, None, os.path.getmtime(run / 'farm_forecast.json'), run=run)   # holds of two kinds at once, and the run's own waits, count once
                    ahead.append(dict(run=run, at=at, gpu_s=max(0.0, float(fc['gpu_hours'])) * 3600, late=(t - at) / 60,
                                      stage=fc.get('stage'), source=fc.get('source')))
            except (TypeError, ValueError, KeyError, OSError, AttributeError):
                pass
    return tasks, nc, farm, ahead


def sess_free(n):
    """GPUs of a session node that sessions can use: those without a frame worker."""
    return max(0, n['gpus'] - len(n.get('workers') or []))


def farm_least(pool):
    """(seconds of the cheapest chunk, seconds of the cheapest frame) that wait in the open farms of the pool; None
    when no chunk waits."""
    out = None
    for run in pool.runs():
        f = run / 'farm'
        if ended(run) or not (f / 'open').exists() or (f / 'closed').exists():
            continue
        q = fq.Queue(f, 'supply')
        x = (q.least(), q.least(frame=True))
        if x[0] is not None and x[1] is not None:
            out = x if out is None else (min(out[0], x[0]), min(out[1], x[1]))
    return out


def render_gpus(n, t, least=None):
    """GPUs of a node that render frames, or would if there were frames: all of a frames-only node; of a session
    node those with a worker, and the empty ones beyond what it keeps back for sessions. least: the cheapest chunk
    and the cheapest frame that wait (farm_least). By the rule the node and its workers go by (farmfit.py), a GPU
    with a worker renders on while one frame fits the time the node has left, and a worker is started on an empty
    GPU only while a whole chunk fits. A GPU that can take nothing more is no capacity: what it left is ordered for."""
    g = n.get('gpus') or 0
    if not g or n.get('end', 0) - t < 180:
        return 0
    work = len(n.get('workers') or [])
    busy = sum(1 for v in (n.get('sessions') or {}).values() if v)
    keep = 0 if n.get('farm_only') else max(0, max(1, 3 * g // 8) - busy) if g >= 4 else 0
    empty = max(0, g - work - (0 if n.get('farm_only') else busy) - keep)
    if least is not None:
        work = work if farmfit.fits(least[1], n.get('end', 0), t) else 0
        empty = empty if farmfit.fits(least[0], n.get('end', 0), t) else 0
    return work + empty


def seats(n, running=0):
    """Claude sessions a node that is alive still takes: its own limit (agent.MAXCLAUDE, in its heartbeat) less the
    ones it runs, by its own count or by the queue's, whichever is more. None where the node does not say its limit.
    (Claude sessions without a GPU, the judges, sit on the same limit; the ones that wait are not placed here.)"""
    try:
        return max(0, int(n['max_claude']) - max(int(n.get('claude') or 0), running))
    except (KeyError, TypeError, ValueError):
        return None


def fit(tasks, nodes, orders, t):
    """Put the waiting GPU tasks, longest first, on the nodes that are alive (room left, and alive long enough: a
    node takes a task only if the task ends before the node does), then on the session orders that are counted on.
    A Claude session also needs one of the Claude sessions the node takes at once (seats; an order's `claude`):
    a node with GPUs to spare and no such seat left is no place for it. Returns the tasks that found no place."""
    slots = []                                      # [GPUs free, seconds left, code tasks only, Claude sessions it still takes (None: not known, no limit)]
    for jid, n in nodes.items():
        if not n['gpus']:
            continue
        used = sum(x['w'] for x in tasks if x['node'] == jid)
        free = (n['gpus'] - len(n.get('workers') or []) - used) if n.get('farm_only') else sess_free(n) - used
        slots.append([free, n.get('end', 0) - t + 60, bool(n.get('farm_only')), seats(n, sum(1 for x in tasks if x['node'] == jid and x.get('claude')))])
    for j in orders:
        slots.append([j['gpus'], j['minutes'] * 60 - 150, False, j.get('claude')])
    left = []
    for x in sorted((x for x in tasks if x['node'] is None), key=lambda x: -x['need']):
        ok = [s for s in slots if s[0] >= x['w'] - 1e-6 and s[1] >= x['need'] and (x['code'] or not s[2]) and (not x.get('claude') or s[3] is None or s[3] >= 1)]
        if ok:
            s = min(ok, key=lambda s: s[1])         # the node that ends soonest and still lasts: long nodes stay for long tasks
            s[0] -= x['w']
            if x.get('claude') and s[3] is not None:
                s[3] -= 1
        else:
            left.append(x)
    return left


def step(pool, a, st):
    """One round of `auto`. False when the pool is done."""
    t = now()
    pool.reload()
    runs = pool.runs()
    nodes, _ = pool.state()
    if st.get('notifier') is not None:              # holds, blocked runs, alarms and finished stages go to the owner
        try:
            st['notifier'].tick()
        except Exception as e:                      # telling must never stop the supply
            if t - st.get('notify-error', 0) > 600:
                st['notify-error'] = t
                pool.log('the notifier failed:', repr(e)[:200])
    if (pool.dir / 'stop.flag').exists() or (runs and all(ended(r) for r in runs)):
        waiting = [] if (pool.dir / 'stop.flag').exists() else [r for r in runs if blocked(r)]
        if waiting:
            # every run that is left waits for a person: nothing is ordered, what was ordered and has not started goes
            # back, the nodes leave by themselves; the supply stays, so that a run goes on when its marker is gone
            st['idle'] = None
            if t - st.setdefault('said', {}).get('blocked', 0) > 1800:
                st['said']['blocked'] = t
                pool.log('%d runs wait for a person (%s): no node is ordered; the supply stays up until they go on or POOL/stop.flag is written' % (
                    len(waiting), ', '.join(r.name for r in waiting)))
            pending = [j['job'] for j in pool.jobs if not j.get('seen') and not j.get('gone') and not j.get('cancel')]
            if pending:
                take_back(pool, pending, 'every run that is left waits for a person: cancelled orders that had not started')
            elif t - pool.checked > a['check'] * 60 and any(not j.get('gone') for j in pool.jobs):
                pool.reconcile()
            nap(a['poll'])
            return True
        if st.get('idle') is None:
            st['idle'] = t
        if t - st['idle'] > 90:
            return False
        nap(10)
        return True
    st['idle'] = None

    def say(key, *text):                            # the same remark at most every ten minutes
        if t - st.setdefault('said', {}).get(key, 0) > 600:
            st['said'][key] = t
            pool.log(*text)
    # entries of the ledger that the files cannot settle: ask the cluster (one request; at once after a cancel or
    # when a node that was alive has stopped answering, otherwise every CHECK minutes)
    doubt = any(not j.get('gone') and (j.get('cancel') or (j.get('seen') and j['job'] not in nodes and t - j.get('hb', j['seen']) > 150))
                for j in pool.jobs)
    if (doubt and t - pool.checked > 120) or t - pool.checked > a['check'] * 60:
        pool.reconcile()
        nodes, _ = pool.state()
    live = [r for r in runs if not ended(r)]
    for k in sorted(hold.held(pool.dir)) if live else []:        # an account refuses work: ask it again every few minutes
        h = hold.active(pool.dir, k) or {}
        if h.get('auto') == 'login' or hold.by_hand(h):
            continue                                # no probe: the login's expiry time says when it is over (hold.login_watch);
                                                    # a hold opened by hand is lifted by hand, whatever the account answers
        start, last = float(h.get('start') or t), st.get('probe-' + k, 0.0)
        # a hold found by counting sessions that ended without work, not by the account's own words: ask at once
        if (h.get('auto') == 'streak' and last < start) or t - max(last, start) > a['probe'] * 60:
            st['probe-' + k] = t
            pool.probe(k)
    if live and not DRY:
        hold.login_watch(pool.dir, 'supply')        # the Claude login: one warning before it ends; its hold ends when it is renewed
    tasks, nc, farm_open, ahead = demand(pool)
    deliv = delivery(pool.jobs, t, a)               # what the queue delivered lately, by kind
    jobs = [j for j in pool.jobs if not j.get('gone')]                 # the limits count all of these
    pend = [j for j in jobs if not j.get('seen')]                      # on order, of any age
    counted = [j for j in pend if not j.get('cancel') and t - j['t'] < a['patience'] * 60]      # ... and expected to start soon
    is_farm = lambda j: j['kind'].startswith('farm')                   # noqa: E731
    is_sess = lambda j: j['gpus'] and not is_farm(j)                   # noqa: E731
    all_gpus = sum(j['gpus'] for j in jobs)
    room_all = a['max_gpus'] - all_gpus if a['max_gpus'] else 10 ** 6
    pend_short = [j for j in pend if j['kind'] in SHORT]

    def short_full():
        """No further order that may land in the short queue: orders wait behind its limit already, or this pool has
        as many such jobs, alive or on order, as --short-cap allows (0: the pool has no limit of its own)."""
        return len(pend_short) >= a['max_pending'] or 0 < a['short_cap'] <= sum(1 for j in pool.jobs if j['kind'] in SHORT and not j.get('gone'))

    # ---- nodes without GPUs
    if a['cpu'] and live:
        cpu_alive = sum(1 for n in nodes.values() if not n['gpus'] and n.get('end', 0) - t > 600)
        cpu_pend = [j for j in pend if j['kind'] == 'cpu']
        cpu_want = min(a['max_cpu'], 1 + (nc > 80) + (nc > 240))
        if cpu_alive + sum(1 for j in cpu_pend if t - j['t'] < 1200) < cpu_want and len(cpu_pend) < 2:
            pool.add('cpu', why='judges, reviewers, sound, schedulers (%d CPU tasks wait, %d CPU nodes alive)' % (nc, cpu_alive))

    # ---- nodes for sessions
    sess_jobs = [j for j in jobs if is_sess(j)]
    sess_pend = [j for j in pend if is_sess(j) and not j.get('cancel')]
    late = [j for j in sess_pend if t - j['t'] > a['patience'] * 60]          # orders that do not start: not counted on
    due = [j for j in sess_pend if j not in late]
    stuck = {j['kind'] for j in late}               # kinds that are not starting now: no more of them for the moment
    longest = max(KINDS[k][1] for k, _ in a['chain'])
    weight = sum(x['w'] for x in tasks)
    fresh_alive = sum(sess_free(n) for n in nodes.values() if n['gpus'] and not n.get('farm_only') and n.get('end', 0) - t > a['fresh'] * 60)
    host = any(not n.get('farm_only') and n.get('end', 0) - t > 600 for n in nodes.values()) or any(not is_farm(j) for j in counted)
    boot = bool(live) and (any(young(r) for r in live) or not host)     # a run is starting, or nothing alive can host a scheduler
    if hold.held(pool.dir) and not tasks and not nc:
        boot = False                                # an account refuses work and nothing else waits: no node idles through the hold

    def pick_kind(minutes):
        """Of the kinds of the list that last long enough, are under their own limit and are not waiting in vain: the
        one that the queue started soonest lately (in steps of PATIENCE minutes), and among equals the first of the list."""
        ok = []
        for i, (k, cap) in enumerate(a['chain']):
            if KINDS[k][1] < minutes or k in stuck or (pool.fail.get(k) and t < pool.fail[k][1]):
                continue
            if cap is not None and sum(1 for j in sess_jobs if j['kind'] == k) >= cap:
                continue
            if k in SHORT and short_full():
                continue
            ok.append((step_of(k, deliv, a), i, k))
        return min(ok)[2] if ok else None
    for _ in range(a['burst']):
        left = fit(tasks, nodes, due, t)
        for x in [x for x in left if x['need'] / 60 + 3 > longest]:
            say('long ' + x['name'], 'task', x['name'], 'needs a node for %d min: no session shape of the list lasts that long' % (x['need'] / 60))
            left.remove(x)
        fresh_cap = fresh_alive + sum(j['gpus'] for j in due)
        minutes, why = 0, None
        if left:
            minutes = max(x['need'] for x in left) / 60 + 3
            why = '%d GPU tasks find no node with room that lives long enough (they weigh %.1f GPUs; the longest needs %d min)' % (
                len(left), sum(x['w'] for x in left), max(x['need'] for x in left) / 60)
        # A node ahead of what comes next, while tasks are still being handed out. When all of them run, nothing is
        # there to start on it: 18 of the 24 orders of this rule in five archived pools were made then; six of those
        # nodes never came, four got no GPU task, and three got their first one 24 to 37 minutes later. (The next
        # task that finds no place orders its node by the rule above.)
        elif math.ceil(weight - 1e-6) > fresh_cap and any(x['node'] is None for x in tasks):
            why = '%d GPU tasks waiting or running weigh %.1f GPUs; %d session GPUs alive with %g min left, %d on order' % (
                len(tasks), weight, fresh_alive, a['fresh'], fresh_cap - fresh_alive)
        elif boot and fresh_cap == 0:
            why = 'a run is starting' if host else 'no node alive that can host a scheduler'
        if not why:
            break
        if late:
            why += '; %s not starting (%d orders wait since %.0f min)' % (', '.join(sorted(stuck)), len(late), (t - min(j['t'] for j in late)) / 60)
        kind = pick_kind(minutes)
        before = [k for k, _ in a['chain'][:[k for k, _ in a['chain']].index(kind)] if step_of(k, deliv, a) > step_of(kind, deliv, a)] if kind else []
        if before:                                  # the list was not followed: say what the queue did
            why += '; %s before %s: %s' % (kind, ', '.join(before), ', '.join(told(k, deliv) for k in [kind] + before))
        if not kind:
            say('no-kind', 'not ordered: every session kind of the list is at its limit, too short or not starting; wanted because', why)
        elif len(sess_jobs) >= a['max_sess']:
            say('max-sess', 'not ordered: %d session jobs alive or on order, the limit (--max-sess); wanted because' % len(sess_jobs), why)
        elif len(due) >= a['max_pending_sess']:
            say('pend-sess', 'not ordered: %d session orders have not started yet (--max-pending-sess); wanted because' % len(due), why)
        elif KINDS[kind][2] > room_all:
            say('max-gpus', 'not ordered: %d GPUs alive or on order of %d allowed (--max-gpus); wanted because' % (all_gpus, a['max_gpus']), why)
        elif pool.add(kind, why=why):
            j = pool.jobs[-1]
            sess_jobs.append(j)
            sess_pend.append(j)
            due.append(j)
            if kind in SHORT:
                pend_short.append(j)
            room_all -= j['gpus']
            continue
        break
    for k in stuck:                                 # of a kind that does not start, one order stays in the queue (and keeps its place)
        extra = [j['job'] for j in sorted((j for j in late if j['kind'] == k), key=lambda j: j['t'])[1:]]
        if extra:
            take_back(pool, extra, 'kind %s is not starting: one order stays in the queue, the others are cancelled' % k)
    # A run that was just released has no scheduler yet, so no task of it waits: an order made for it is not "more
    # than is needed" (it was cancelled two minutes after every resume, and made again when the tasks came).
    let_go = [r.name for r in live if idle.starting(r, t)]
    if let_go and sess_pend:
        say('let-go', '%s was let go on a moment ago: the session orders that have not started stay' % ', '.join(let_go))
    if sess_pend and not let_go and math.ceil(weight - 1e-6) <= fresh_alive and not (boot and not fresh_alive) and not fit(tasks, nodes, [], t):
        old = [j['job'] for j in sess_pend if t - j['t'] > 120 and not j.get('cancel')]       # what is alive is enough: these go back
        if old:
            take_back(pool, old, 'the session nodes alive are enough (%.1f GPUs of tasks, %d GPUs): cancelled session orders that had not started' % (weight, fresh_alive))

    # ---- nodes for frames
    farm_jobs = [j for j in jobs if is_farm(j)]
    farm_pend = [j for j in pend if is_farm(j)]
    farm_hard = sum(j['gpus'] for j in farm_jobs)
    shapes = a['shapes']
    span = a['farm_minutes'] * 60
    for f in ahead:                                 # a farm that does not open: its forecast is not ordered for any more
        if f['late'] > a['overdue']:
            say('late ' + f['run'].name, 'the farm of %s was expected at %s and has not opened %.0f min later: nothing is ordered ahead for it until its forecast is renewed' % (
                f['run'].name, time.strftime('%H:%M', time.localtime(f['at'])), f['late']))
    ahead = [f for f in ahead if f['late'] <= a['overdue']]

    begun = st.setdefault('begun', set())           # forecasts for which orders have gone out: they count from then on
    begun &= {f['run'].name for f in ahead if f['at'] - a['lead_max'] * 60 < t}

    def wanted(lead):
        """(GPUs wanted, GPU-seconds of frames, the moment from which they are wanted, the forecasts that count) when
        the farms that are expected within `lead` minutes count besides those that are open. A forecast that orders
        have gone out for counts whatever the lead has become since: a lead that shrinks because the first node came
        up at once must not send the other orders back."""
        due = [f for f in ahead if f['at'] - lead * 60 < t or f['run'].name in begun]
        secs = farm_open + sum(f['gpu_s'] for f in due)
        ref = t if farm_open > 0 or not due else max(t, min(f['at'] for f in due))
        return (min(a['farm_gpus'], math.ceil(secs / span)) if secs > 0 else 0), secs, ref, due

    least = farm_least(pool) if farm_open > 0 else None

    def rendering(ref):
        """GPUs that render or would: each for the share of the target farm time that its node is there from `ref` on."""
        return sum(render_gpus(n, t, least) * stays(n, ref, span) for n in nodes.values())
    slow = st.setdefault('slow', {})                # (GPUs per job, may use the short queue): when such an order was last seen not starting
    is_slow = lambda k: t - slow.get((KINDS[k][2], k in SHORT), -1e9) < 1200       # noqa: E731

    def tried():
        """(the farm kinds that are tried first, as the list has them; the kinds that the limits on waiting orders
        and on jobs allow now, in the order in which they are tried). The order: first the kinds whose size has not
        been waiting in vain these 20 minutes, then by how soon the queue started the kind lately (in steps of
        PATIENCE minutes), then round the list from where the last order left off."""
        long_wait = [j for j in farm_pend if j['kind'] not in SHORT]
        n_ord = sum(1 for j in pool.jobs if is_farm(j)) + st.get('skip', 0)
        out = []
        for i in range(len(shapes)):
            k = shapes[(n_ord + i) % len(shapes)]
            if k in SHORT and short_full():                           # the short queue is full: the same shape from the
                twin = k.replace('farmA', 'farmL')                    # others, if the list has it
                k = twin if twin in shapes else k
            if k not in out and not (pool.fail.get(k) and t < pool.fail[k][1]):
                out.append(k)
        rank = lambda k: (is_slow(k), step_of(k, deliv, a))                         # noqa: E731
        out.sort(key=rank)                          # (the sort keeps the order of equals)
        room = len(farm_jobs) < a['max_farm']
        return ([k for k in shapes if out and k in out and rank(k) == rank(out[0])],
                [k for k in out if room and not (short_full() if k in SHORT else (len(long_wait) >= a['max_pending_long']))])

    ordering, sent, want, have, lead = st.get('farm-on', False), 0, 0, 0.0, a['lead']
    for _ in range(a['burst']):
        overdue = sorted((j for j in farm_pend if t - j['t'] > a['patience'] * 60 and not j.get('cancel')), key=lambda j: -j['gpus'])
        for j in overdue:
            slow[(j['gpus'], False)] = t            # a size that does not start with the short queue does not start without it
            if j['kind'] in SHORT:
                slow[(j['gpus'], True)] = t
        best, cands = tried()
        # The kinds that are tried first decide how far ahead of a forecast this round looks, for all the GPUs that
        # the farms of the next LEAD_MAX minutes can want. Kinds that start later fill in when those are at a limit;
        # they are not sent out before their time.
        lead, lead_why = lead_of(best or shapes, deliv, max(1, wanted(a['lead_max'])[0]), a)
        want, secs, ref, due = wanted(lead)
        have = rendering(ref) + sum(j['gpus'] for j in counted if is_farm(j)) + sent
        miss = want - have
        if miss <= 1e-6:
            ordering = False
        elif miss >= max(1.0, a['band'] * want) - 1e-6:
            ordering = True
        if not ordering:
            if miss > 1e-6:
                say('farm-band', 'frames want %d GPUs, %.1f render or are due: %.1f are missing, inside the band of %g of the GPUs wanted, nothing is ordered' % (
                    want, have, miss, a['band']))
            break
        # never a shape larger than what is missing (the last order may round up to the smallest shape of the list),
        # and never past the limits
        room = min(max(math.ceil(miss - 1e-6), min(KINDS[k][2] for k in shapes)), a['farm_gpus'] - farm_hard, room_all)
        pick = next((k for k in cands if KINDS[k][2] <= room), None)
        if pick:
            why = '%.1f GPU hours of frames, want %d GPUs, %.4g render or are due, %d of %d allowed alive or on order' % (
                secs / 3600, want, have, farm_hard, a['farm_gpus'])
            if due:                                 # ahead of a farm: when it is expected, who says so, and why this lead
                f0 = min(due, key=lambda f: f['at'])
                why += '; the farm of %s is expected at %s (%+.0f min%s); %s' % (
                    f0['run'].name, time.strftime('%H:%M', time.localtime(f0['at'])), (f0['at'] - t) / 60,
                    ''.join(', %s' % x for x in (f0.get('stage'), f0.get('source')) if x), lead_why)
            jid = pool.add(pick, minutes=a['farm_job_minutes'], why=why,       # (the node is told the lead: it waits that long for a farm)
                           env={'PILOT_FARM_STAY_MIN': '%d' % math.ceil(lead), 'PILOT_FARM_OVERDUE_MIN': '%d' % math.ceil(a['overdue'])})
            if not jid:
                st['skip'] = st.get('skip', 0) + 1                        # refused: the next shape next time
                break
            j = pool.jobs[-1]
            farm_jobs.append(j)
            farm_pend.append(j)
            if j['kind'] in SHORT:
                pend_short.append(j)
            farm_hard, sent, room_all = farm_hard + j['gpus'], sent + j['gpus'], room_all - j['gpus']
            begun.update(f['run'].name for f in due)
        else:
            # The limits (GPUs, jobs, orders waiting) are used up by orders that do not start. One of them goes, and
            # once the cluster has let go of it its GPUs are ordered in another shape -- but only if a shape
            # of the list, not larger, is not waiting just as long: an order that is cancelled and made again goes to the back of the queue.
            swap = [j for j in overdue if any(KINDS[k][2] <= j['gpus'] and k != j['kind'] and not is_slow(k) for k in shapes)]
            if swap and not any(k.startswith('farm') and t < f[1] for k, f in pool.fail.items()):
                take_back(pool, [swap[0]['job']], 'an order of %d GPUs (%s) has not started for %.0f min and holds a place: cancelled, to order another shape' % (
                    swap[0]['gpus'], swap[0]['kind'], (t - swap[0]['t']) / 60))
            elif a['farm_gpus'] - farm_hard <= 0:
                say('farm-gpus', 'frames want %d GPUs, %.4g render or are due; %d GPUs of farm jobs alive or on order, the limit (--farm-gpus)' % (want, have, farm_hard))
            elif len(farm_jobs) >= a['max_farm']:
                say('max-farm', 'frames want %d GPUs, %.4g render or are due; %d farm jobs alive or on order, the limit (--max-farm)' % (want, have, len(farm_jobs)))
            break
    st['farm-on'] = ordering
    # Orders that have not started go back when they are not needed.
    waiting = [j for j in farm_pend if not j.get('cancel')]
    keep, _, ref, _ = wanted(lead)
    alive = rendering(ref)
    # What the nodes go by when they decide whether anything is left for them (idle.py): a node that leaves while
    # frames are still wanted would only be ordered again.
    pool.view(dict(t=t, lead=lead, farm_want=keep, farm_have=alive, tasks=len(tasks), weight=weight, let_go=let_go))
    old = []
    if keep <= alive + 1e-6:                        # what renders is enough (or nothing is left to render)
        old = [j['job'] for j in waiting if t - j['t'] > 45]
        if old:
            take_back(pool, old, 'enough GPUs render (%.4g, want %d): cancelled farm orders that had not started' % (alive, keep))
    else:
        # The need has fallen under what renders and is due by more than the band: the newest of the orders that are
        # counted on go back, as far as the need allows. (Orders that are no longer counted on are not in this sum:
        # they are dealt with above, when they stand in the way.)
        due_jobs = [j for j in counted if is_farm(j) and not j.get('cancel')]
        total = was = alive + sum(j['gpus'] for j in due_jobs) + sent
        if total - keep >= max(1.0, a['band'] * keep) - 1e-6:
            for j in sorted(due_jobs, key=lambda j: -j['t']):
                if t - j['t'] > 45 and total - j['gpus'] >= keep - 1e-6:
                    old.append(j['job'])
                    total -= j['gpus']
            if old:
                take_back(pool, old, 'frames want %d GPUs, %.4g render or are due: cancelled the newest farm orders that had not started, %.4g stay' % (keep, was, total))
    nap(a['poll'])
    return True


def auto(pool, a):
    pool.log('auto%s: farm target %g min, at most %d GPUs for frames in %d jobs, %d session jobs (%s), lead %g to %g min by what the queue delivered in the last %g min (%g without), band %g, fresh %g min%s' % (
        ' (DRY RUN: nothing is submitted)' if DRY else '', a['farm_minutes'], a['farm_gpus'], a['max_farm'], a['max_sess'], a['sess_kind'],
        a['lead_min'], a['lead_max'], a['recent'], a['lead'], a['band'], a['fresh'], ', at most %d GPUs in all' % a['max_gpus'] if a['max_gpus'] else ''))
    st = {}
    pool.max_claude = a['max_claude']
    if a['notify']:
        import notify
        st['notifier'] = notify.Notifier(pool.dir, quiet=a['notify_quiet'], dry=DRY, out=pool.log)
    pool.reconcile()
    while step(pool, a, st):
        pass
    if st.get('notifier') is not None:
        st['notifier'].close()
    pool.reconcile()
    left = [j['job'] for j in pool.jobs if current(j)]
    pool.log('all runs ended; jobs that may still be alive or pending:', left, '(nodes leave by themselves; pending jobs are cancelled)')
    pending = [j['job'] for j in pool.jobs if not j.get('seen') and not j.get('gone')]
    if pending:
        take_back(pool, pending, 'cancelled pending jobs')
        nap(5)
        pool.reconcile()


def options(rest):
    def opt(name, default):
        return type(default)(rest[rest.index(name) + 1]) if name in rest else default
    a = dict(farm_minutes=opt('--farm-minutes', 12.0), max_farm=opt('--max-farm', 24), farm_gpus=opt('--farm-gpus', 64),
             max_pending_long=opt('--max-pending-long', 6), max_sess=opt('--max-sess', 2),
             sess_kind=opt('--sess-kind', 'gpu8'), lead=opt('--lead', 12.0), patience=opt('--patience', 6.0), fresh=opt('--fresh', 40.0),
             short_cap=opt('--short-cap', 0), max_pending=opt('--max-pending', 2), alt_kind=opt('--alt-kind', 'gpu8i'),
             farm_job_minutes=opt('--farm-job-minutes', 60), cpu='--no-cpu' not in rest,
             # round 3
             max_pending_sess=opt('--max-pending-sess', 4), max_cpu=opt('--max-cpu', 3), max_gpus=opt('--max-gpus', 0),
             max_claude=opt('--max-claude', 0),
             check=opt('--check', 5.0), burst=opt('--burst', 2), poll=opt('--poll', 30.0), probe=opt('--probe', 10.0),
             notify='--no-notify' not in rest, notify_quiet=opt('--notify-quiet', 600),
             # what the queue delivers: the bounds of the lead, how far back the ledger is read, the band, a late farm
             lead_min=opt('--lead-min', -1.0), lead_max=opt('--lead-max', 30.0), recent=opt('--recent', 120.0),
             band=opt('--band', 0.2), overdue=opt('--overdue', 20.0),
             shapes=[k for k in opt('--farm-shapes', '').split(',') if k] or FARM_SHAPES)
    if a['lead_min'] < 0:                           # the measured lead is never shorter than the fixed one it replaces
        a['lead_min'] = a['lead']
    a['lead_max'] = max(a['lead_max'], a['lead_min'])
    # --sess-kind KIND[:N][,KIND[:N]...]: kinds for sessions in order of preference, each with its own limit of jobs.
    # The next kind is used when the one before is at its limit or has an order that does not start; a kind lasting
    # longer (LONGER) and --alt-kind (one node) close the list.
    chain = []
    for part in a['sess_kind'].split(','):
        k, _, n = part.partition(':')
        chain.append((k, int(n) if n.isdigit() else None))
    for k, cap in ((LONGER.get(chain[0][0]), None), (a['alt_kind'], 1)):
        if k in KINDS and k not in [c[0] for c in chain]:
            chain.append((k, cap))
    bad = [k for k in a['shapes'] + [c[0] for c in chain] if k not in KINDS]
    if bad or not all(k.startswith('farm') for k in a['shapes']) or any(k.startswith('farm') or not KINDS[k][2] for k, _ in chain):
        sys.exit('unknown or unsuitable kind: %s (kinds: %s)' % (bad or a['shapes'] + [c[0] for c in chain], ' '.join(KINDS)))
    a['chain'], a['sess_kind'] = chain, ','.join('%s%s' % (k, ':%d' % c if c is not None else '') for k, c in chain)
    return a


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    if sys.argv[2] in ('add', 'auto'):
        siteconf.pinned(Path(sys.argv[1]).resolve())     # a pool keeps the site file it was made with: no order from another one
    pool, cmd, rest = Pool(sys.argv[1]), sys.argv[2], sys.argv[3:]

    def opt(name, default):
        return type(default)(rest[rest.index(name) + 1]) if name in rest else default
    if cmd == 'add':
        kind = rest[0] if rest else ''
        if kind not in KINDS:
            sys.exit('unknown kind %r (kinds: %s)' % (kind, ' '.join(KINDS)))
        n = int(rest[1]) if len(rest) > 1 and rest[1].isdigit() else 1
        pool.max_claude = opt('--max-claude', 0)     # a node ordered by hand gets the same limit of Claude sessions as one `auto` orders
        for _ in range(n):
            pool.add(kind, minutes=opt('--minutes', 0) or None, why='by hand')
    elif cmd == 'auto':
        auto(pool, options(rest))
    elif cmd == 'status':
        nodes, order = pool.state(write=False)
        print('nodes alive:')
        for jid, n in sorted(nodes.items()):
            print('  job %s: %d GPUs%s, sessions per GPU %s, CPU tasks %s, farm workers %d, home free %s GB, ends %s' % (
                jid, n['gpus'], ' (frames only)' if n.get('farm_only') else '', [len(v) for v in n.get('sessions', {}).values()], n.get('cpu'),
                len(n.get('workers', [])), None if n.get('home_free_gb') is None else round(n['home_free_gb'], 2), time.strftime('%H:%M', time.localtime(n.get('end', 0)))))
        print('on order (no heartbeat yet):', [(j['job'], j['kind'], '%.0f min ago' % ((time.time() - j['t']) / 60)) for j in order])
        for run in pool.runs():
            st = sorted(p.stem for p in (run / 'stage').glob('*.json')) if (run / 'stage').is_dir() else []
            b = rj(run / 'blocked.json', {}) or {}
            print('run %-14s %s; last stage done: %s' % (run.name, 'WAITS FOR A PERSON (%s: %s)' % (b.get('stage') or b.get('state') or '?', str(b.get('reason'))[:120])
                                                       if blocked(run) else 'ended' if ended(run) else 'running', st[-1] if st else '-'))
        a = options(rest)
        d = delivery(pool.jobs, now(), a)
        print('the queue in the last %g min (kinds without orders go by these):' % a['recent'], '; '.join(told(k, d) for k in sorted(d) if d[k][3] == 'its own') or 'no order to go by')
        _, _, _, ahead = demand(pool)
        for f in sorted(ahead, key=lambda f: f['at']):
            print('farm of %-14s expected at %s (%+.0f min), %.1f GPU hours%s' % (f['run'].name, time.strftime('%H:%M', time.localtime(f['at'])), -f['late'], f['gpu_s'] / 3600,
                                                                               ''.join(', %s' % x for x in (f.get('stage'), f.get('source')) if x)))
        for k in sorted(hold.held(pool.dir)):
            h = hold.active(pool.dir, k) or {}
            print('HOLD on %s sessions since %s (%s): %s' % (k, time.strftime('%m-%d %H:%M', time.localtime(float(h.get('start') or 0))), hold.kind_of(h), h.get('why')))
    elif cmd == 'cancel':
        ids = [j['job'] for j in pool.jobs if current(j)]
        records.pool_event(pool.dir, 'hand', what='supply cancel: %d jobs of the pool cancelled by hand' % len(ids))
        if ids:
            take_back(pool, ids, 'cancelled', pending_only=False)
            nap(5)
            pool.reconcile()
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
