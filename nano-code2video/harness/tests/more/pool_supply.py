# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The supply and the queue: what the ledger says the queue delivered lately, the lead of a farm that is forecast,
the kinds in the order of what starts, nodes that leave as a farm opens, the need as the scheduler re-prices it, and
runs that wait. All on the stand-in cluster, with a clock that the test moves."""
import os
import sys
for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
os.environ['SUPPLY_DRY'] = '1'                      # the supply talks to its stand-in cluster
os.environ['PILOT_NODE_NAME'] = 'nodeS-77'
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import c2vtree  # noqa: E402,F401
import time
import hold
import supply

supply.nap = lambda s: None
clock = [time.time()]
supply.now = lambda: clock[0]
cmds = []
slurm0 = supply.slurm
supply.slurm = lambda cmd, timeout=60: (cmds.append(list(cmd)), slurm0(cmd, timeout))[1]
OPTS = ['--no-cpu', '--no-notify', '--poll', '30']
T = clock[0]


def mkpool(name, history=()):
    """A pool with one CPU node alive (so that the schedulers have a host and no session node is ordered for them)."""
    p = root / name
    (p / 'nodes').mkdir(parents=True)
    if history:
        write(p / 'supply.dry.json', list(history))
    pool = supply.Pool(p)
    pool.alive = {}
    node(pool, '11', 0, 600)
    return pool


def mkrun(pool, name):
    r = pool.dir / name
    for d in ('q/todo', 'q/run', 'q/done', 'stage'):
        (r / d).mkdir(parents=True)
    write(r / 'stage' / '1-lead.json', {})          # not a run that is just starting
    write(r / 'config.json', dict(res=[256, 144], frames=9, fable=False, view_s=1))
    write(r / 'sched.json', dict(script='sched.py'))
    lib.release.pin(r, lib.read_json(r / 'config.json'))
    with open(pool.dir / 'runs.txt', 'a') as f:
        f.write(str(r) + '\n')
    return r


def node(pool, jid, gpus, minutes, farm_only=False, workers=(), sessions=None):
    """A node that answers: its heartbeat file, kept fresh by tick()."""
    pool.alive[jid] = dict(gpus=gpus, end=clock[0] + minutes * 60, farm_only=farm_only, workers=list(workers), sessions=sessions or {})
    write(pool.dir / 'nodes' / ('h-%s.json' % jid), dict(pool.alive[jid], t=clock[0]))


def tick(pool, seconds):
    clock[0] += seconds
    for jid, n in pool.alive.items():
        write(pool.dir / 'nodes' / ('h-%s.json' % jid), dict(n, t=clock[0]))


def start(pool, jid, minutes=60):
    """An order starts: the cluster runs it and its node answers."""
    j = [j for j in pool.jobs if j['job'] == jid][0]
    supply.SIM.jobs[jid]['state'] = 'RUNNING'
    node(pool, jid, j['gpus'], minutes, farm_only=j['kind'].startswith('farm'))


def forecast(r, hours, minutes, **more):
    write(r / 'farm_forecast.json', dict(gpu_hours=hours, at=clock[0] + minutes * 60, measured=False, **more))


def past(kind, ago, up=None, waited=None, **more):
    """An order of the ledger that is over: sent `ago` minutes ago, up after `up` minutes or gone after `waited`."""
    j = dict(job='5%05d' % len(HIST), kind=kind, gpus=supply.KINDS[kind][2], t=T - ago * 60, minutes=60, why='history')
    if up is not None:
        j.update(seen=j['t'] + up * 60, gone=j['t'] + up * 60 + 1800, how='ended')
    else:
        j.update(cancel=j['t'] + waited * 60, gone=j['t'] + waited * 60 + 30, how='cancelled')
    j.update(more)
    HIST.append(j)
    return j


pending = lambda pool: [j for j in pool.jobs if not j.get('seen') and not j.get('gone') and not j.get('cancel')]     # noqa: E731
sent = lambda: sum(1 for c in cmds if c[0] == 'sbatch')                                                               # noqa: E731
farm_sent = lambda: sum(1 for c in cmds if c[0] == 'sbatch' and c[c.index('-J') + 1].startswith('c2v-farm'))          # noqa: E731
cancelled = lambda: sum(1 for c in cmds if c[0] == 'scancel')                                                         # noqa: E731
logtext = lambda pool: (pool.dir / 'supply.dry.log').read_text() if (pool.dir / 'supply.dry.log').exists() else ''   # noqa: E731
a = supply.options(OPTS)
assert (a['lead'], a['lead_min'], a['lead_max'], a['recent'], a['band'], a['overdue'], a['patience']) == (12.0, 12.0, 30.0, 120.0, 0.2, 20.0, 6.0)
assert supply.options(OPTS + ['--lead', '15'])['lead_min'] == 15.0 and supply.options(OPTS + ['--lead-min', '8'])['lead_min'] == 8.0, 'the floor of the lead is the fixed lead unless given'
a = supply.options(OPTS + ['--lead-min', '8'])

# ---------------------------------------------------------------- 1. what the queue delivered, from the ledger
HIST = []
past('farmL4', 10, up=2)
past('farmL4', 9, up=4)
past('farmL4', 7, waited=2)                         # taken back after 2 min: says nothing
past('farmA8', 15, waited=8)                        # waited longer than PATIENCE and left: at least 8 min
HIST.append(dict(job='590001', kind='farmA8', gpus=8, t=T - 300, minutes=60))        # waits since 5 min: says nothing yet
past('gpu8i', 4, up=0.5)
past('farmL2', 200, up=1)                           # too long ago
past('farmL4', 3, up=1, why='taken in: it carries this pool\'s mark and was not in the ledger')
past('cpu', 3, up=1)
d = supply.delivered(HIST, T, 6, 120)
assert d['farmL4'] == [(4.0, True, T - 540), (2.0, True, T - 600)], d['farmL4']
assert d['farmA8'] == [(8.0, False, T - 900)] and 'farmL2' not in d and d['gpu8i'] == [(0.5, True, T - 240)], d
assert supply.delivered(HIST, T - 400, 6, 120)['farmL4'] == [(2.0, True, T - 600)], 'as the ledger stood then: the second order was not up yet'
# three of four: all started; one of six waited in vain; half of them did; none started
s = lambda *v: [(abs(x), x > 0, 0) for x in v]      # noqa: E731  (minutes; negative: waited that long in vain)
assert supply.three_of_four(s(2, 4)) == (4, True) and supply.three_of_four(s(1.5, 1.5, 2, 2, 2.5, 2.5)) == (2.5, True)
assert supply.three_of_four(s(1, 2, 3, 4, 5, -9)) == (5, True), 'the wait in vain is longer than all: four of six are not three of four, five are'
assert supply.three_of_four(s(1, 2, 3, 4, 5, -1.2)) == (4, True) and supply.three_of_four(s(1, -1.2, 3)) == (3, True), 'a wait that ended early leaves the later ones to say more'
assert supply.three_of_four(s(1.5, -4, -4, -4, -4, -12.6)) == (12.6, False) and supply.three_of_four(s(-8)) == (8, False)
assert supply.three_of_four(s(2, 4, -8)) == (8, False), 'two of three within 4 minutes, and the third nobody knows'
q = supply.delivery(HIST, T, a)
assert q['farmL4'] == (4.0, 2, 2, 'its own', True) and q['farmA8'] == (8.0, 1, 0, 'its own', False)
assert q['gpu8'] == (8.0, 1, 0, 'kinds with the same request', False), 'the same partitions and GPUs, another time limit'
assert q['farmL2'] == (8.0, 3, 2, 'kinds of the same partitions', False) and q['gpu4i'] == (0.5, 1, 1, 'kinds of the same partitions', True), (q['farmL2'], q['gpu4i'])
assert 'cpu' not in q and supply.delivery([], T, a) == {}
assert [supply.step_of(k, q, a) for k in ('farmL4', 'farmA8', 'gpu8i')] == [0, 99, 0] and supply.step_of('farmL4', {}, a) == 0
assert supply.step_of('x', dict(x=(13.0, 4, 4, 'its own', True)), a) == 2
# the lead: the time the kind took, plus the time until the last order is out, inside the bounds
assert supply.orders_for(64, supply.FARM_SHAPES) == 14 and supply.orders_for(64, ['farmL4']) == 16 and supply.orders_for(3, ['farmL4', 'farmL2']) == 2
lead, why = supply.lead_of(['farmL4', 'farmL4'], q, 64, a)      # 16 orders; 2 a round of 30 s, but only 6 may wait: 6 in 4 min
assert abs(lead - 14.0) < 1e-6 and why == 'lead 14 min: farmL4 took 4.0 min lately (three of four; 2 of its last 2 orders started), and 16 orders take 10.0 min to send (bounds 8 to 30)', why
assert supply.told('farmA8', q) == 'farmA8 is not starting (0 of its last 1 orders started; the longest wait 8.0 min)'
assert supply.told('farmL2', q) == 'farmL2 is not starting (2 of the last 3 orders of kinds of the same partitions started; the longest wait 8.0 min)'
assert supply.lead_of(['farmL4'], q, 8, a)[0] == 8.0, 'not under --lead-min'
assert supply.lead_of(['farmA8'], q, 64, a) == (30.0, 'lead 30 min (--lead-max): farmA8 is not starting (0 of its last 1 orders started; the longest wait 8.0 min)')
q2 = dict(q, farmA8=(8.0, 4, 4, 'its own', True))
lead, why = supply.lead_of(['farmL4', 'farmA8'], q2, 64, a)     # the slowest of the kinds that are tried first counts: 11 orders, one a minute
assert lead == 18.0 and 'farmA8 took 8.0 min lately' in why and '11 orders take 10.0 min to send' in why, why
assert supply.lead_of(['farmL4', 'farmA8'], dict(q2, farmA8=(40.0, 4, 4, 'its own', True)), 64, a)[0] == 30.0, 'not over --lead-max'
assert supply.lead_of(['farmL4'], {}, 64, a) == (12.0, 'lead 12 min: no order in the last 120 min to go by (--lead)')
assert supply.stays(dict(end=T + 120), T, 720) == 120 / 720 and supply.stays(dict(end=T + 9000), T, 720) == 1.0 and supply.stays(dict(end=T - 5), T, 720) == 0.0

# ---------------------------------------------------------------- 2. a farm that is forecast: ordered by the lead of what starts
HIST = [past('farmL4', 10, up=2), past('farmL4', 9, up=4), past('farmA8', 15, waited=8)]
pool = mkpool('p2', HIST)
r = mkrun(pool, 'scene')
forecast(r, 12.8, 40, stage='5-fix', source='time budgets')          # 12.8 GPU hours in 12 min: 64 GPUs
at, st = clock[0] + 2400, {}
assert supply.step(pool, a, st) and sent() == 0, '40 min ahead: nothing yet'
tick(pool, 25 * 60)
assert supply.step(pool, a, st) and sent() == 0, '15 min ahead, and farmL4 needs 14'
tick(pool, 90)
assert supply.step(pool, a, st) and sent() == 2, 'inside the lead: two orders a round'
assert [j['kind'] for j in pending(pool)] == ['farmL4', 'farmL4'], 'the kind that started within PATIENCE lately goes first'
line = [x for x in logtext(pool).split('\n') if 'submitted farmL4' in x][0]
assert 'the farm of scene is expected at %s (+14 min, 5-fix, time budgets); lead 14 min: farmL4 took 4.0 min lately (three of four; 2 of its last 2 orders started), and 16 orders take' % time.strftime(
    '%H:%M', time.localtime(at)) in line, line
assert any(x.startswith('--export=') and 'PILOT_FARM_ONLY=1' in x and 'PILOT_FARM_STAY_MIN=14' in x and 'PILOT_FARM_OVERDUE_MIN=20' in x for x in cmds[-1]), cmds[-1]
for _ in range(4):
    tick(pool, 30)
    assert supply.step(pool, a, st)
kinds = [j['kind'] for j in pending(pool)]
assert kinds[:6] == ['farmL4'] * 6 and len(kinds) == 8 and all(k in supply.SHORT for k in kinds[6:]), kinds     # the limits on waiting orders hold
assert sent() == 8 and cancelled() == 0
for j in pending(pool)[:6]:                         # the six start at once: the measure of farmL4 falls, and so does its lead
    start(pool, j['job'])
tick(pool, 30)
assert supply.step(pool, a, st)
now_lead = int([x for x in logtext(pool).split('\n') if 'submitted farm' in x][-1].split('; lead ')[1].split(' min')[0])
assert 8 <= now_lead < 14 and now_lead + 1 < (at - clock[0]) / 60, 'the lead is now shorter than the time to the farm'
assert sent() == 10 and cancelled() == 0, 'orders that have gone out for a forecast are not sent back, and the rest follows'
assert 'farmL4 is up after' in logtext(pool)

# ---------------------------------------------------------------- 3. nothing to go by: --lead and the order of the list
pool = mkpool('p3')
r = mkrun(pool, 'scene')
forecast(r, 12.8, 13)
n, st = sent(), {}
assert supply.step(pool, a, st) and sent() == n
tick(pool, 90)
assert supply.step(pool, a, st) and sent() == n + 2
assert [j['kind'] for j in pending(pool)] == supply.FARM_SHAPES[:2], 'no measure: the list as it stands'
assert 'lead 12 min: no order in the last 120 min to go by (--lead)' in logtext(pool)

# ---------------------------------------------------------------- 4. a session node whose time runs out as the farm opens
for name, minutes, more in (('p4a', 12, True), ('p4b', 70, False)):
    pool = mkpool(name)
    r = mkrun(pool, 'scene')
    forecast(r, 2.0, 10)                            # 10 GPUs
    node(pool, '21', 8, minutes)                    # 8 GPUs for sessions, none busy: 5 would render
    node(pool, '22', 8, 70)
    n = sent()
    assert supply.step(pool, a, {})
    got = sum(j['gpus'] for j in pending(pool))
    assert (4 <= got <= 8 and sent() > n) if more else (got == 0 and sent() == n), (name, got)
assert 'want 10 GPUs, 5.833 render or are due' in [x for x in logtext(supply.Pool(root / 'p4a')).split('\n') if 'submitted farm' in x][0], 'the node that ends two minutes into the farm counts a sixth'

# ---------------------------------------------------------------- 5. the need as the scheduler re-prices it
pool = mkpool('p5')
r = mkrun(pool, 'scene')
for d in ('farm/out', 'farm/todo'):
    (r / d).mkdir(parents=True)
write(r / 'farm' / 'plan.json', dict(groups=[dict(sid='S1', frames=100, expect_s=360.0)]))     # the plan: 10 GPU hours, 50 GPUs
write(r / 'farm' / 'open', clock[0])
write(r / 'farm_need.json', dict(frames=100, gpu_hours=10.0, opened=clock[0]))
assert supply.demand(pool)[2] == 36000.0, 'no re-priced remainder: the plan, as before'
node(pool, '31', 8, 50, farm_only=True)
node(pool, '32', 8, 50, farm_only=True)
st = {}
for _ in range(4):
    assert supply.step(pool, a, st)
    tick(pool, 30)
on_order = sum(j['gpus'] for j in pending(pool))
assert 16 + on_order == 50 and cancelled() == 0, (len(pending(pool)), on_order)
tick(pool, 30)
write(r / 'farm_need.json', dict(frames=100, gpu_hours=10.0, opened=clock[0], remaining_gpu_hours=4.0))      # 20 GPUs
assert supply.demand(pool)[2] == 14400.0
n = sent()
assert supply.step(pool, a, st) and sent() == n and cancelled() == 1, 'the need fell under what renders and is due: orders go back'
left = 16 + sum(j['gpus'] for j in pending(pool))
assert 20 <= left < 28 and 'cancelled the newest farm orders that had not started' in logtext(pool), left
assert min(j['t'] for j in pending(pool)) == min(j['t'] for j in pool.jobs), 'the oldest orders stay: they are nearest to starting'
tick(pool, 30)
write(r / 'farm_need.json', dict(frames=100, gpu_hours=10.0, opened=clock[0], remaining_gpu_hours=(left + 2.5) * 0.2))     # 3 GPUs more than there are
for _ in range(3):
    assert supply.step(pool, a, st) and sent() == n and cancelled() == 1, 'inside the band: nothing is ordered, nothing goes back'
    tick(pool, 30)
assert logtext(pool).count('inside the band of 0.2 of the GPUs wanted, nothing is ordered') == 1, 'and it is said once in ten minutes'
write(r / 'farm_need.json', dict(frames=100, gpu_hours=10.0, opened=clock[0], remaining_gpu_hours=(left - 2.5) * 0.2))            # 2 GPUs fewer
assert supply.step(pool, a, st) and sent() == n and cancelled() == 1, 'a little under what there is: nothing goes back either'
write(r / 'farm_need.json', dict(frames=100, gpu_hours=10.0, opened=clock[0], remaining_gpu_hours=8.0))      # 40 GPUs: it rose
assert supply.step(pool, a, st) and sent() == n + 2, 'the need rose over the band: orders again'
# a re-priced figure that frames have overtaken can only make the need smaller; with no frame left nothing is needed
write(r / 'farm_need.json', dict(frames=100, gpu_hours=10.0, remaining_gpu_hours=100.0))
assert supply.demand(pool)[2] == 360000.0
os.utime(r / 'farm_need.json', (time.time() - 900, time.time() - 900))
assert supply.demand(pool)[2] == 36000.0, 'written long before the last frame came in: not above the plan'
write(r / 'farm_need.json', dict(frames=100, gpu_hours=10.0, remaining_gpu_hours='much'))
assert supply.demand(pool)[2] == 36000.0, 'not a number: the plan'
for i in range(1, 101):
    write(r / 'farm' / 'out' / ('%04d.json' % (1000 + i)), {})
write(r / 'farm_need.json', dict(frames=100, gpu_hours=10.0, remaining_gpu_hours=3.0))
assert supply.demand(pool)[2] == 0.0, 'every frame of the plan is there'

# ---------------------------------------------------------------- 6. nothing ahead for a run that waits, or during a hold
pool = mkpool('p6')
r = mkrun(pool, 'scene')
other = mkrun(pool, 'other')
forecast(r, 12.8, 5, stage='5-fix')
n, st = farm_sent(), {}
write(r / 'blocked.json', dict(state='WAITING', stage='5-fix', reason='two shots have no usable version', at=time.time(), resume=['fix them']))
assert supply.demand(pool)[3] == [] and supply.step(pool, a, st) and farm_sent() == n, 'the run waits for a person: no GPU ahead of its farm'
(r / 'blocked.json').unlink()
assert len(supply.demand(pool)[3]) == 1
assert hold.open_hold(pool.dir, 'codex', 'You hit your spend cap', 'nodeS-77')
assert supply.demand(pool)[3] == [] and supply.step(pool, a, st) and farm_sent() == n and not pending(pool), 'an account refuses work: no GPU ahead of a farm'
assert hold.close_hold(pool.dir, 'codex', 'by-hand')
assert supply.step(pool, a, st) and farm_sent() == n + 2 and len(pending(pool)) == 2, 'the hold is over: the farm is ordered for'

# ---------------------------------------------------------------- 7. a farm that does not open
pool = mkpool('p7')
r = mkrun(pool, 'scene')
forecast(r, 12.8, -10)
n, st = sent(), {}
assert supply.step(pool, a, st) and sent() == n + 2, 'ten minutes late: still ordered for'
tick(pool, 11 * 60)
assert supply.step(pool, a, st) and sent() == n + 2 and not pending(pool), '21 minutes late: no more, and what had not started goes back'
assert 'has not opened 21 min later: nothing is ordered ahead for it until its forecast is renewed' in logtext(pool)
forecast(r, 12.8, 9)
assert supply.step(pool, a, st) and sent() == n + 4, 'the forecast is renewed'

# ---------------------------------------------------------------- 8. sessions: the kind that starts, and a kind that is stuck
HIST = [past('gpu4L', 20, waited=14), past('gpu8', 12, up=1.5)]
b = supply.options(OPTS + ['--sess-kind', 'gpu4L,gpu8', '--max-sess', '6'])
for name, hist, kind in (('p8a', HIST, 'gpu8'), ('p8b', [], 'gpu4L')):
    pool = mkpool(name, hist)
    r = mkrun(pool, 'scene')
    write(r / 'q' / 'todo' / 'g_shot1.json', dict(kind='codex', minutes=30, hard=clock[0] + 1800))
    st = {}
    assert supply.step(pool, b, st) and [j['kind'] for j in pending(pool)] == [kind], (name, pending(pool))
assert 'gpu8 before gpu4L: gpu8 took 1.5 min lately (three of four; 1 of its last 1 orders started), gpu4L is not starting (0 of its last 1 orders started; the longest wait 14.0 min)' in logtext(supply.Pool(root / 'p8a'))
assert ' before ' not in logtext(pool)
for i in range(2, 6):                               # more work than one node holds: a second order of the kind
    write(r / 'q' / 'todo' / ('g_shot%d.json' % i), dict(kind='codex', minutes=30, hard=clock[0] + 1800, excl=True))
assert supply.step(pool, b, st) and [j['kind'] for j in pending(pool)] == ['gpu4L', 'gpu4L']
tick(pool, 7 * 60)
for i in range(1, 6):
    write(r / 'q' / 'todo' / ('g_shot%d.json' % i), dict(kind='codex', minutes=30, hard=clock[0] + 1800, excl=i > 1))
assert supply.step(pool, b, st)
left = [j['kind'] for j in pending(pool)]
assert left.count('gpu4L') == 1 and 'kind gpu4L is not starting: one order stays in the queue, the others are cancelled' in logtext(pool), left
assert left == ['gpu4L', 'gpu8i'], 'gpu8 shares a partition with the kind that does not start; the interactive kind has no such news and goes first'

# ---------------------------------------------------------------- 9. a frames-only node waits for a farm that is forecast
pool = mkpool('p9')
r = mkrun(pool, 'scene')
old = sys.argv
sys.argv = ['agent.py', str(pool.dir), '10']
ag = {'__file__': str(c2vtree.find('agent.py', tree)), '__name__': 'agent_head'}
exec(compile((c2vtree.find('agent.py', tree)).read_text().split('signal.signal(signal.SIGTERM')[0], str(c2vtree.find('agent.py', tree)), 'exec'), ag)
sys.argv = old
assert (ag['FARM_STAY'], ag['FARM_OVERDUE']) == (12.0, 20.0)


def due(minutes=None):
    if minutes is not None:
        write(r / 'farm_forecast.json', dict(gpu_hours=5.0, at=time.time() + minutes * 60, measured=True))
    ag['_due'][0] = 0.0
    return ag['farm_due'](time.time())


assert not due() and due(10) and not due(20) and due(-15) and not due(-25)
ag['FARM_STAY'] = 30.0                              # the supply gives the lead with which it ordered the node
assert due(20)
write(r / 'blocked.json', dict(state='WAITING', reason='x', at=time.time()))
assert not due(), 'the run waits for a person'
(r / 'blocked.json').unlink()
assert hold.open_hold(pool.dir, 'codex', 'You hit your spend cap', 'nodeS-77') and not due(), 'an account refuses work'
assert hold.close_hold(pool.dir, 'codex', 'by-hand') and due()
(r / 'farm').mkdir()
write(r / 'farm' / 'open', time.time())
assert not due(), 'the farm is open: the node has chunks to take or leaves by the rule for idle nodes'

# ---------------------------------------------------------------- 10. status says what the queue did and which farms are forecast
pool = supply.Pool(root / 'p2')
p = subprocess.run([sys.executable, str(c2vtree.find('supply.py', tree)), str(pool.dir), 'status'], capture_output=True, text=True, timeout=120,
                   env=dict(os.environ, SUPPLY_DRY='1'))
assert p.returncode == 0 and 'the queue in the last 120 min (kinds without orders go by these): farmA8 is not starting (0 of its last 1 orders started; the longest wait 8.0 min); farmL4 took 4.0 min lately' in p.stdout, p.stdout + p.stderr
assert 'farm of scene' in p.stdout and '12.8 GPU hours, 5-fix, time budgets' in p.stdout, p.stdout
print('pool_supply ok')
