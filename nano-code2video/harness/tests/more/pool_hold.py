# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""An account that does not work: found by its words, by sessions that end without a step of work, by the end of
the login. The hold, the probe, the nodes, the notes to the owner, and a run that waits for a person."""
import os
import sys
for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
os.environ['SUPPLY_DRY'] = '1'                      # the supply talks to its stand-in cluster
os.environ['PILOT_NODE_NAME'] = 'nodeA-101'
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import c2vtree  # noqa: E402,F401
import time
import hold
import notify
import records
import supply

DATA = tree / 'tests' / 'data' / 'pool'
lib.pace = lambda: None


def agent_head(pool):
    """The node agent's functions without its main loop (as tests/core/11-release.py loads it)."""
    old = sys.argv
    sys.argv = ['agent.py', str(pool), '10']
    ns = {'__file__': str(c2vtree.find('agent.py', tree)), '__name__': 'agent_head'}
    exec(compile((c2vtree.find('agent.py', tree)).read_text().split('signal.signal(signal.SIGTERM')[0], str(c2vtree.find('agent.py', tree)), 'exec'), ns)
    sys.argv = old
    return ns


# ---------------------------------------------------------------- 1. did the model do anything?
assert not hold.worked('codex', DATA / 'codex_refused.jsonl') and not hold.worked('codex', DATA / 'codex_hung.jsonl')
assert hold.worked('codex', DATA / 'codex_ok.jsonl') and hold.worked('claude', DATA / 'claude_inline.jsonl')
assert not hold.worked('claude', DATA / 'claude_refused.jsonl'), 'a message the client wrote itself is not work'
(root / 'empty.jsonl').write_text('')
(root / 'long.jsonl').write_text('{"type":"thread.started"}\n' * 4000)
assert not hold.worked('codex', root / 'none.jsonl') and not hold.worked('codex', root / 'empty.jsonl') and not hold.worked('claude', root / 'empty.jsonl')
assert hold.worked('codex', root / 'long.jsonl'), 'more than a refusal ever writes'
assert hold.refused_in_events(DATA / 'codex_refused.jsonl').startswith('You hit your spend cap') and hold.refused_in_events(DATA / 'codex_hung.jsonl') is None

# ---------------------------------------------------------------- 2. sessions in a row that end without work
assert (hold.STREAK, hold.STREAK_MIN) == (6, 10.0)
pa = root / 'pa'
pa.mkdir()
t0 = time.time() - 60
assert all(hold.ended(pa, 'codex', False, 'n1', 'run/t%d' % i, now=t0 + i) is None for i in range(5))
assert hold.ended(pa, 'codex', False, 'n2', 'run/t0', now=t0 + 5) is None, 'the same task again is not one more task'
said = hold.ended(pa, 'codex', False, 'n2', 'film/t5', now=t0 + 6)
assert said == '6 codex sessions in a row ended without a step of work within 10 min (the last: film/t5)', said
assert hold.ended(pa, 'codex', True, 'n1', 'run/w', now=t0 + 7) is None
assert all(hold.ended(pa, 'codex', False, 'n1', 'run/u%d' % i, now=t0 + 8 + i) is None for i in range(5)), 'a session that worked breaks the row'
assert hold.ended(pa, 'codex', True, 'n1', 'run/w2', now=t0 + 20) is None
size = (pa / 'holds/ends.codex.log').stat().st_size
assert hold.ended(pa, 'codex', True, 'n1', 'run/w3', now=t0 + 21) is None and (pa / 'holds/ends.codex.log').stat().st_size == size, \
    'the log grows by the endings without work and by the one that breaks a row, not by every session'
assert all(hold.ended(pa, 'claude', False, 'n1', 'run/c%d' % i, now=t0 + i) is None for i in range(5)), 'each kind has its own count'
assert hold.ended(pa, 'claude', False, 'n1', 'run/c5', now=t0 + 5 + hold.STREAK_MIN * 60) is None, 'endings far apart are not a row'

# ---------------------------------------------------------------- 3. the hold says how it was found; the probe
(pa / 'fake').write_text('')                        # a test pool: the probe answers without a model
assert hold.open_hold(pa, 'codex', said, 'n2', auto='streak') and not hold.open_hold(pa, 'codex', 'again', 'n3')
h = hold.active(pa, 'codex', fresh=True)
assert h['auto'] == 'streak' and h['by'] == 'n2' and hold.held(pa) == {'codex'} and hold.refusing(pa) == {'codex'}
text = (pa / 'alarm.log').read_text()
assert 'n2 HOLD codex: sessions end without a step of work (6 codex sessions' in text and 'a probe asks the account now' in text
time.sleep(1.1)
assert hold.shift(pa, 'codex', t0) > 1.0 and hold.shift(pa, 'claude', t0) == 0, 'the clocks of that kind stand still'
assert hold.probe(pa, 'codex') == 'ok' and not hold.held(pa)
over = [lib.read_json(p) for p in (pa / 'holds').glob('codex-*.json')]
assert len(over) == 1 and over[0]['auto'] == 'streak' and over[0]['closed_by'] == 'probe' and over[0]['end'] > over[0]['start']
time.sleep(1.1)
assert hold.open_hold(pa, 'codex', 'six in a row again', 'n1', auto='streak') and hold.repeated(pa, 'codex')
res = hold.probe(pa, 'codex')
assert res.startswith('ok, but sessions keep ending') and hold.held(pa) == {'codex'}, 'the account answers and sessions still end: the hold stays'
last = (pa / 'alarm.log').read_text().strip().split('\n')[-1]
assert 'probe: the codex account answers' in last and ' HOLD ' not in last, last
assert hold.close_hold(pa, 'codex', 'by-hand') and not hold.held(pa)
time.sleep(1.1)
assert hold.open_hold(pa, 'codex', 'You hit your spend cap', 'n1') and not hold.repeated(pa, 'codex')
(pa / 'fake_refuse').write_text('')
assert hold.probe(pa, 'codex') == 'refused: stand-in' and hold.held(pa) == {'codex'}
(pa / 'fake_refuse').unlink()
assert hold.probe(pa, 'codex') == 'ok' and not hold.held(pa)
ev = [json.loads(x) for x in (pa / 'events.jsonl').read_text().splitlines()]
assert [e['what'] for e in ev if e['ev'] == 'hold'] == ['open', 'close'] * 3 and ev[0]['auto'] == 'streak' and ev[1]['by'] == 'probe', ev
p = subprocess.run([sys.executable, str(c2vtree.find('hold.py', tree)), str(pa), 'status'], capture_output=True, text=True)
assert p.returncode == 0 and p.stdout.count('codex') == 3 and 'claude login:' in p.stdout, p.stdout + p.stderr

# ---------------------------------------------------------------- 4. the Claude login ends before a session would
cred = root / 'login.json'


def login(minutes):
    write(cred, dict(claudeAiOauth=dict(expiresAt=int((time.time() + minutes * 60) * 1000))))
    hold.CLAUDE_LOGIN, hold._login[0] = cred, 0


login(30)
now = time.time()
short, long = dict(kind='claude', name='judge', hard=now + 6 * 60), dict(kind='claude', name='lead', hard=now + 3 * 3600)
# a session asks for all the time it has left and two minutes (take: the cap of 45 minutes is gone, so that a session
# of three hours does not start on a login of one hour and get cut off after it)
assert 29.5 < hold.claude_left() <= 30 and hold.claude_need(short, now) == 8 and hold.claude_need(long, now) == 182 and hold.claude_need({}, now) == 5
assert hold.claude_need(dict(hard=now + 110 * 60 + 75), now) == 113.25 and hold.claude_need(dict(hard=now + 44 * 60 + 75), now) == 47.25
ag = agent_head(root)
assert ag['HPOOL'] == root and ag['ME'] == 'nodeA-101' and not ag['FAKE']
assert ag['login_covers'](short, now) and not hold.held(root)
assert not ag['login_covers'](long, now)
h = hold.active(root, 'claude', fresh=True)
assert h['auto'] == 'login' and h['why'] == 'the login lasts 30 more minutes; session lead needs 182' and h['need'] == 182, h
assert hold.held(root) == {'claude'} and not hold.refusing(root), 'a login that ends soon is not an account that refuses work'
assert hold.lets(root, short) and not hold.lets(root, long) and hold.lets(root, dict(kind='codex')), 'sessions the login covers go on'
assert hold.probe(root, 'claude') == 'refused: the login lasts 30 more minutes' and hold.held(root) == {'claude'}
assert not list((root / 'holds').glob('probe-*')), 'nothing is asked: the expiry time says it'
assert hold.login_watch(root, 'n1', live=False) is None
assert hold.login_watch(root, 'n1') == 'warned' and hold.login_watch(root, 'n2') is None, 'one warning for one expiry time'
assert 'n1 claude login: it ends at' in (root / 'alarm.log').read_text()
# a login that lasts eighty minutes again is long enough for an ordinary session (50 minutes), not for the one that waits:
# the hold stays (lifted, it would open again at once), the short session still passes, the long one still waits
login(80)
assert hold.login_watch(root, 'n3') is None and hold.held(root) == {'claude'}, 'the hold keeps what the waiting session needs'
assert hold.probe(root, 'claude') == 'refused: the login lasts 80 more minutes' and hold.lets(root, short) and not hold.lets(root, long)
assert hold.login_enough(dict(need=182), 181.9) is False and hold.login_enough(dict(need=182), 182) and hold.login_enough({}, 50) \
    and not hold.login_enough({}, 49.9) and not hold.login_enough(dict(need='x'), None)
login(8 * 60)
assert hold.login_watch(root, 'n3') == 'renewed' and not hold.held(root) and ag['login_covers'](long, time.time())
# a second pass, a new try: the login is asked again with what is left of the clock (agent.reap)
login(30)
done, sent, real = [], [], {k: ag[k] for k in ('finish', 'send_back', 'launch')}
ag['finish'] = lambda key, r, rc, extra=None: (done.append((key, rc, extra)), ag['running'].pop(key, None))
ag['send_back'] = lambda key, r, now, why: (sent.append((key, why)), ag['running'].pop(key, None))
ag['launch'] = lambda *a, **kw: (_ for _ in ()).throw(AssertionError('a session was started on a login that does not cover it'))
entry = lambda task, **kw: dict(task=task, proc=None, retry_at=0, tries=0, file='g_x.json@n1', gpus=[], run=root, **kw)
ag['running'].update({('r', 'pass2'): entry(dict(long, name='pass2'), topup_next=True, topups=1), ('r', 'again'): entry(dict(long, name='again'))})
ag['reap']()
assert done == [(('r', 'pass2'), 0, dict(topup_skipped='sessions of this kind are held'))] and sent == [(('r', 'again'), 'its account is held')], (done, sent)
assert 181 < hold.active(root, 'claude', fresh=True)['need'] <= 182, 'the session that could not go on opened the login hold'
ag.update(real)
login(8 * 60)
assert hold.login_watch(root, 'n3') == 'renewed' and not hold.held(root)
# a login whose expiry time cannot be read covers nothing: the session waits, with a sentence, instead of starting on it
hold.CLAUDE_LOGIN, hold._login[0] = root / 'no-login.json', 0
assert hold.claude_left() is None and not ag['login_covers'](long, time.time()) and hold.login_watch(root, 'n1') is None and hold.held(root) == {'claude'}
h = hold.active(root, 'claude', fresh=True)
assert h['auto'] == 'login' and h['why'].startswith('the expiry time of the login cannot be read; session lead needs 18'), h
assert not hold.lets(root, short) and hold.probe(root, 'claude') == 'refused: the login lasts ? more minutes'
login(8 * 60)
assert hold.login_watch(root, 'n1') == 'renewed' and not hold.held(root)
hold.CLAUDE_LOGIN, hold._login[0] = root / 'no-login.json', 0

# ---------------------------------------------------------------- 5. a node: six sessions end at once, without a word
(root / 'runs.txt').write_text(str(run) + '\n')


class Ended:
    pid = 0

    def __init__(self, rc):
        self.rc = rc

    def poll(self):
        return self.rc


def claimed(name, events, rc, age=5.0):
    """A Codex session of this node that has just ended with these events."""
    d = lib.new_session(name, 'Build it', 'author', pool=None, warm=False, agents=False)
    lib.submit(name, d, kind='codex', ngpu=0, minutes=30)
    fn = 'c_%s.json' % name
    dst = run / 'q/run' / ('%s@%s' % (fn, ag['ME']))
    os.rename(run / 'q/todo' / fn, dst)
    shutil.copyfile(DATA / events, d / 'log/events.jsonl')
    t = time.time()
    key = (str(run), name)
    ag['running'][key] = dict(proc=Ended(rc), task=json.loads(dst.read_text()), gpus=[], start=t - age, first=t - age, file=dst.name, fh=[],
                              claim_stat=dst.stat(), run=run, work=d / 'inputs', previous=None, tries=0, retry_at=None, suffix='', topups=0, passes=[])
    return key


todo = lambda: sorted(os.listdir(run / 'q/todo'))
for i in range(6):
    claimed('h%d' % i, 'codex_hung.jsonl', 124)
ag['reap']()
h = hold.active(root, 'codex', fresh=True)
assert h and h['auto'] == 'streak' and h['why'].startswith('6 codex sessions in a row ended without a step of work'), h
assert todo() == ['c_h5.json'] and len(ag['running']) == 5 and all(r['proc'] is None for r in ag['running'].values()), 'five wait for their next try'
ag['reap']()
assert todo() == ['c_h%d.json' % i for i in range(6)] and not ag['running'] and not os.listdir(run / 'q/run'), 'all six are back in the queue'
assert not os.listdir(run / 'q/done'), 'nothing is written off'
back = lib.read_json(run / 'q/todo/c_h0.json')
assert back['attempt'] == 0 and back['hard'] >= lib.read_json(run / 'tasks/h0.json')['hard'], 'a first start again, with all of its time'
ag['claim']()
assert todo() == ['c_h%d.json' % i for i in range(6)] and not ag['running'], 'no node starts a session of a held kind'
evs = [e for e in records.read(run) if str(e.get('task', '')).startswith('h')]
count = lambda ev: sum(1 for e in evs if e['ev'] == ev)
assert (count('out'), count('retry'), count('refused'), count('requeue'), count('end')) == (6, 5, 1, 6, 0), [e['ev'] for e in evs]
assert [e for e in records.read(run) if e['ev'] == 'hold'][-1]['auto'] == 'streak', 'the hold is in the film\'s own record'

# a GPU node without work gives its GPUs back during the hold
now = time.time()
assert not ag['gives_back'](now, now - 601), 'a node without GPUs has nothing to give back'
ag['GPUS'] = [0, 1]
assert ag['gives_back'](now, now - 601) and not ag['gives_back'](now, now - 599)
ag['scheds']['run'] = None                           # it hosts a scheduler: it leaves only when a node without GPUs can take that over
assert not ag['gives_back'](now, now - 601)
(root / 'nodes').mkdir()
write(root / 'nodes/cpuB-55.json', dict(t=now, gpus=0, end=now + 3600))
assert ag['other_host'](now) and ag['gives_back'](now, now - 601)
(root / 'nodes/cpuB-55.json').unlink()
ag['scheds'].clear()
ag['HOLD_IDLE'] = 0
assert not ag['gives_back'](now, now - 6000), 'switched off'
ag['HOLD_IDLE'] = 10.0
assert hold.close_hold(root, 'codex', 'by-hand') and not ag['gives_back'](now, now - 6000), 'no hold: it stays'
login(30)
assert hold.open_hold(root, 'claude', 'the login lasts 30 more minutes', 'n1', auto='login') and not ag['gives_back'](now, now - 6000), \
    'a login that ends soon sends no GPU away'
assert hold.close_hold(root, 'claude', 'by-hand')
hold.CLAUDE_LOGIN, hold._login[0] = root / 'no-login.json', 0
ag['GPUS'] = []

# ---------------------------------------------------------------- 6. the account says no (the line of 2026-12-19)
time.sleep(1.1)
claimed('w0', 'codex_refused.jsonl', 1)
ag['reap']()
h = hold.active(root, 'codex', fresh=True)
assert h and not h.get('auto') and h['why'].startswith('You hit your spend cap'), h
assert 'c_w0.json' in todo() and not (run / 'q/done/w0.json').exists() and not ag['running']
# ... to a later pass of a session that has handed in: what it handed in stands
key = claimed('w1', 'codex_refused.jsonl', 1, age=900.0)
d = run / 's/w1'
shutil.copytree(d / 'inputs', d / 'attempt-a')
(d / 'attempt-a/out/notes.md').write_text('what the first pass handed in')
shutil.copytree(d / 'attempt-a', d / 'attempt-b')
ag['running'][key].update(work=d / 'attempt-b', previous=d / 'attempt-a', topups=1, passes=[dict(seconds=600, usage=None)])
ag['reap']()
rec = lib.read_json(run / 'q/done/w1.json')
assert rec['rc'] == 0 and rec['topup_rc'] == 1 and rec['generation'] == 'attempt-a' and os.readlink(d / 'work') == 'attempt-a', rec
assert 'c_w1.json' not in todo() and len(rec['passes']) == 2 and rec['refused'].startswith('You hit your spend cap')
assert hold.close_hold(root, 'codex', 'by-hand')

# ---------------------------------------------------------------- 7. the owner is told
pn, notes = root / 'pn', []
r1 = pn / 'r1'
(r1 / 'stage').mkdir(parents=True)
(pn / 'runs.txt').write_text(str(r1) + '\n')
up = [True]
n1 = notify.Notifier(pn, quiet=600, say=lambda text: notes.append(text) or True)
n2 = notify.Notifier(pn, quiet=600, say=lambda text: up[0] and (notes.append('second: ' + text) or True))
assert n1.tick() and len(notes) == 1 and '自动播报已开启' in notes[0] and '当前暂停' not in notes[0]
assert n2.tick() and len(notes) == 1, 'one notifier posts for a pool'
assert hold.open_hold(pn, 'codex', 'You hit your spend cap set by the owner of your workspace.', 'n1')
assert n1.tick() and len(notes) == 2, notes
assert '暂停（自动）：Codex 账号不工作（账号明确拒绝工作）' in notes[1] and 'spend cap' in notes[1] and 'hold.py %s close codex' % pn.resolve() in notes[1], notes[1]
assert '告警' not in notes[1], 'the alarm line of a hold is not told twice'
assert '连续多个会话一步没做就结束' in n1.hold_text('codex', dict(auto='streak', why='6 codex sessions in a row'))
assert '登录即将到期' in n1.hold_text('claude', dict(auto='login', why='the login lasts 30 more minutes')) and 'Fable' in n1.hold_text('claude', dict(auto='login'))
with open(pn / 'alarm.log', 'a') as f:
    for i in range(3):
        f.write('2026-12-20 10:00:0%d node-%d codex session j%d: 2 lines that look like a usage limit\n' % (i, i, i))
    f.write('2026-12-20 10:00:05 node-1 home has only 0.80 GB free\n')
assert n1.tick() and len(notes) == 3, notes
assert '告警：codex session j0: 2 lines that look like a usage limit（共 3 条同类）' in notes[2] and '告警：home has only 0.80 GB free' in notes[2]
assert notes[2].count('告警') == 2, 'every new alarm is told, the same thing from many nodes once'
write(r1 / 'blocked.json', dict(stage='2-scenes', reason='two scenes have failed twice', since=1000, resume='python3 film.py RUN --resume'))
assert n1.tick() and len(notes) == 4, notes
assert 'r1 停下等人：阶段 各场制作；原因：two scenes have failed twice；恢复办法：python3 film.py RUN --resume' in notes[3], notes[3]
assert n1.tick() and len(notes) == 4, 'told once'
write(r1 / 'blocked.json', dict(state='WAITING_FOR_SCENES', reason='a scene needs a decision', at=2000))      # the film driver's form
assert n1.tick() and len(notes) == 5 and '阶段 WAITING_FOR_SCENES' in notes[4] and '移走该 run 的 blocked.json' in notes[4], notes[4]
write(r1 / 'blocked.json', dict(state='WAITING', stage='4-shots', reason='shot S2 needs 2 successful authors', at=3000, since=2500, kind='Refused',
                                resume=['set min_shot_authors, then gate.py RUN --resume', 'redo.py RUN --from 4-shots', 'a third way']))
with open(pn / 'alarm.log', 'a') as f:              # the gate's own alarm line: told from the marker, not twice
    f.write('2026-12-20 12:00:00 r1 BLOCKED 4-shots: shot S2 needs 2 successful authors | resume: ...\n')
    f.write('2026-12-20 12:00:01 elsewhere BLOCKED 4-shots: a run this notifier does not follow\n')
assert n1.tick() and len(notes) == 6, notes
assert '阶段 镜头候选与评选；原因：shot S2 needs 2 successful authors；恢复办法：set min_shot_authors, then gate.py RUN --resume；或者 redo.py RUN --from 4-shots。' in notes[5], notes[5]
assert notes[5].count('BLOCKED') == 1 and '告警：BLOCKED 4-shots: a run this notifier does not follow' in notes[5] and 'third' not in notes[5]
notes.pop()
(r1 / 'blocked.json').unlink()
assert n1.tick() and len(notes) == 6 and '已恢复，继续制作' in notes[5]
time.sleep(1.1)
assert hold.close_hold(pn, 'codex', 'probe')
assert n1.tick() and len(notes) == 7 and '暂停结束：Codex 会话恢复' in notes[6], notes
write(r1 / 'stage/2-build.json', dict(_start=0, _end=600))
assert n1.tick() and len(notes) == 7, 'a finished stage waits for the quiet time'
assert n1.tick(now=time.time() + 601) and len(notes) == 8 and '搭景完成：r1（10 分）' in notes[7], notes
n1.close()
assert n2.tick() and len(notes) == 8, 'the second takes over and repeats nothing'
up[0] = False
(r1 / 'failed.flag').write_text('the scheduler was started 12 times')
assert n2.tick() and len(notes) == 8, 'a note that could not be posted is kept'
up[0] = True
assert not n2.tick() and len(notes) == 9 and notes[8].startswith('second: ') and '失败：the scheduler was started 12 times' in notes[8], notes
n2.close()

# ---------------------------------------------------------------- 8. the supply: probes, and a run that waits for a person
supply.nap = lambda s: None
pool = supply.Pool(root)
a = supply.options(['--no-cpu', '--no-notify', '--poll', '0', '--max-sess', '9'])
st = dict(notifier=notify.Notifier(root, say=lambda text: notes.append(text) or True))
jobs = lambda name: sum(1 for j in supply.SIM.jobs.values() if j['name'] == name)
sent = lambda: sum(1 for _, c in supply.SIM.calls if c == 'sbatch')
orders = lambda: [j for j in pool.jobs if not j.get('seen') and not j.get('gone') and not j.get('cancel')]
real = supply.now
assert supply.step(pool, a, st) and jobs('c2v-gpu8') == 1 and len(orders()) == 1, 'a run is starting: one node for sessions'
assert supply.step(pool, a, st) and sent() == 1 and jobs('c2v-probe') == 0
time.sleep(1.1)
assert hold.open_hold(root, 'codex', '6 codex sessions in a row ended without a step of work', 'nodeA-101', auto='streak')
assert supply.step(pool, a, st) and jobs('c2v-probe') == 1, 'found by counting: the account is asked at once'
assert supply.step(pool, a, st) and jobs('c2v-probe') == 1
supply.now = lambda: time.time() + 601
assert supply.step(pool, a, st) and jobs('c2v-probe') == 2, 'and again every --probe minutes'
assert jobs('c2v-gpu8') == 0 and not orders(), 'during a hold with nothing else to do the GPU order goes back'
supply.now = real
assert hold.close_hold(root, 'codex', 'by-hand')
time.sleep(1.1)
assert hold.open_hold(root, 'codex', 'You hit your spend cap', 'nodeA-101')
st2 = dict(st)
st2.pop('probe-codex')
assert supply.step(pool, a, st2) and jobs('c2v-probe') == 2, 'refused in words: the first probe after --probe minutes'
supply.now = lambda: time.time() + 601
assert supply.step(pool, a, st2) and jobs('c2v-probe') == 3
supply.now = real
assert hold.close_hold(root, 'codex', 'by-hand')
login(30)
assert hold.open_hold(root, 'claude', 'the login lasts 30 more minutes', 'nodeA-101', auto='login')
supply.now = lambda: time.time() + 601
assert supply.step(pool, a, dict(st)) and jobs('c2v-probe') == 3, 'a login hold is not probed'
supply.now = real
assert hold.close_hold(root, 'claude', 'by-hand')
hold.CLAUDE_LOGIN, hold._login[0] = root / 'no-login.json', 0

st = dict(notifier=st['notifier'])
assert supply.step(pool, a, st) and len(orders()) >= 1, 'no hold: nodes are ordered again'
before, told = sent(), len(notes)
write(run / 'blocked.json', dict(stage='2-scenes', reason='two scenes have failed twice', since=time.time(), resume='python3 film.py RUN --resume'))
assert supply.blocked(run) and supply.step(pool, a, st) and not orders() and jobs('c2v-gpu8') == 0, 'what was ordered and has not started goes back'
assert supply.step(pool, a, st) and sent() == before and st['idle'] is None, 'the supply stays up and orders nothing'
assert 'wait for a person' in (root / 'supply.dry.log').read_text()
assert len(notes) == told + 1 and '停下等人：阶段 各场制作' in notes[-1] and 'python3 film.py RUN --resume' in notes[-1], notes[told:]
ag['claim']()
assert not ag['running'], 'no node takes work of a run that waits'
(run / 'blocked.json').unlink()
assert supply.step(pool, a, st) and sent() == before + 1 and '已恢复，继续制作' in notes[-1], 'the marker is gone: it goes on by itself'
write(run / 'blocked.json', dict(stage='2-scenes', reason='x', since=1))
(run / 'stop.flag').write_text('')
assert not supply.blocked(run) and supply.step(pool, a, st) and st['idle'] is not None
st['idle'] -= 100
assert not supply.step(pool, a, st), 'every run has ended: the supply ends'
st['notifier'].close()
print('pool_hold ok')
