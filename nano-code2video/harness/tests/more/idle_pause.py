# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A person's pause holds until a person lifts it (hold.py). A hold that was opened by hand (tools/launch.sh POOL
pause) was lifted by the supply's next probe, ten minutes later, as if the account's recovery had ended it. Now:
a probe that finds the account working lifts an automatic hold and leaves a person's; the supply sends no probe for
a person's hold; a renewed login does not lift it; opening by hand a hold that is open already makes it the
person's; `go` lifts either; the status lines and the note to the owner say which it is."""
import os
import sys
for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
os.environ['SUPPLY_DRY'] = '1'                      # the supply talks to its stand-in cluster
os.environ['PILOT_NODE_NAME'] = 'nodeP-55'
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import subprocess
import time
import hold
import notify
import supply

(root / 'bin').mkdir()
os.symlink(sys.executable, root / 'bin' / 'python3')            # the launcher calls python3
env = dict(os.environ, PATH='%s:%s' % (root / 'bin', os.environ.get('PATH', '/usr/bin:/bin')), PYTHONDONTWRITEBYTECODE='1')


def mkpool(name):
    p = root / name
    (p / 'nodes').mkdir(parents=True)
    (p / 'fake').write_text('')                     # a test pool: the probe answers without a model ("ok" unless fake_refuse is there)
    os.symlink(tree, p / 'install')                 # the launcher runs the programs of the pool's install
    return p


def launch(pool, *args):
    p = subprocess.run(['bash', str(tree / 'tools' / 'launch.sh'), str(pool)] + [str(x) for x in args], capture_output=True, text=True, env=env, timeout=120)
    assert p.returncode == 0, p.stdout + p.stderr
    hold._cache.clear()                             # another process wrote: read the files again
    return p.stdout + p.stderr


def over(pool, kind='codex'):
    return [json.loads(p.read_text()) for p in sorted((pool / 'holds').glob(kind + '-*.json'))] if (pool / 'holds').is_dir() else []


# ---------------------------------------------------------------- 1. the probe finds the account working
pa = mkpool('pa')
launch(pa, 'pause', 'codex', 'the owner reads the bills')
assert hold.held(pa) == {'codex'}
res = hold.probe(pa, 'codex')                       # what the supply's probe job runs
assert res.startswith('ok'), res
assert hold.active(pa, 'codex', fresh=True) and not over(pa), 'a probe that found the account working lifted a hold that a person had opened'
h = hold.active(pa, 'codex', fresh=True)
assert h['by'] == 'by-hand' and hold.by_hand(h) and 'auto' not in h and h['why'] == 'the owner reads the bills', h
assert 'the hold stays: it was opened by hand' in res and 'hold.py POOL close codex' in res, res
assert 'by-hand HOLD codex: held by hand (the owner reads the bills)' in (pa / 'alarm.log').read_text()
assert (pa / 'holds' / 'probes.log').read_text().count(' codex ok, and the hold stays') == 1
pb = mkpool('pb')                                   # the same answer for a hold that a node opened: it is over
assert hold.open_hold(pb, 'codex', 'You hit your spend cap', 'nodeP-55') and not hold.by_hand(hold.active(pb, 'codex', fresh=True))
assert hold.probe(pb, 'codex') == 'ok' and not hold.active(pb, 'codex', fresh=True)
assert [(o['by'], o['closed_by']) for o in over(pb)] == [('nodeP-55', 'probe')], over(pb)
assert hold.open_hold(pb, 'codex', '6 codex sessions in a row ended without a step of work', 'nodeP-55', auto='streak')
assert hold.probe(pb, 'codex') == 'ok' and not hold.active(pb, 'codex', fresh=True), 'found by counting: over as well'
(pa / 'fake_refuse').write_text('')                 # an account that refuses: both kinds stay, as before
assert hold.probe(pa, 'codex') == 'refused: stand-in' and hold.active(pa, 'codex', fresh=True)
(pa / 'fake_refuse').unlink()

# ---------------------------------------------------------------- 2. the status says which, and `go` lifts it
said = launch(pa, 'status')
assert 'HOLD on codex sessions since' in said and '(by hand: it stays until it is lifted by hand): the owner reads the bills' in said, said
assert 'OPEN' in said and '(by hand: it stays until it is lifted by hand) why: the owner reads the bills' in said, said
assert hold.open_hold(pb, 'codex', 'You hit your spend cap', 'nodeP-55')
said = launch(pb, 'status')
assert '(automatic, refused: lifted by a probe when the account answers)' in said and 'by hand' not in said.split('HOLD on')[1].split('\n')[0], said
note = notify.Notifier(pa, say=lambda text: True)
assert '暂停（手动）' in note.hold_text('codex', hold.active(pa, 'codex')) and '需要手动解除' in note.hold_text('codex', hold.active(pa, 'codex'))
assert '暂停（自动）' in note.hold_text('codex', hold.active(pb, 'codex', fresh=True))
note.close()
assert 'closed' in launch(pa, 'go', 'codex') and not hold.active(pa, 'codex', fresh=True)
assert [(o['by'], o['closed_by']) for o in over(pa)] == [('by-hand', 'by-hand')], over(pa)
assert 'HOLD on' not in launch(pa, 'status')

# ---------------------------------------------------------------- 3. a hold that is open already becomes the person's
pc = mkpool('pc')
assert hold.open_hold(pc, 'codex', '6 codex sessions in a row ended without a step of work', 'n1', auto='streak')
was = hold.active(pc, 'codex', fresh=True)
said = launch(pc, 'pause', 'codex', 'maintenance until noon')
assert 'held by hand now' in said, said
h = hold.active(pc, 'codex', fresh=True)
assert hold.by_hand(h) and h['start'] == was['start'] and 'auto' not in h and h['why'] == 'maintenance until noon', h
assert h['was'] == dict(by='n1', auto='streak', why=was['why']) and not over(pc), h
assert hold.probe(pc, 'codex').startswith('ok, and the hold stays') and hold.active(pc, 'codex', fresh=True)
assert 'open already, by hand' in launch(pc, 'pause', 'codex', 'again') and hold.active(pc, 'codex', fresh=True)['why'] == 'maintenance until noon'
assert 'closed' in launch(pc, 'go', 'codex') and not hold.held(pc)
time.sleep(1.1)                                     # (a hold that is over is filed under its two whole seconds)
assert hold.open_hold(pc, 'codex', 'You hit your spend cap', 'n1')
assert 'closed' in launch(pc, 'go', 'codex') and not hold.held(pc), '`go` lifts a hold that was found automatically too'
assert [o['closed_by'] for o in over(pc)] == ['by-hand', 'by-hand']

# ---------------------------------------------------------------- 4. the login: renewed, and the person's hold stays
cred = root / 'cred.json'


def login(minutes):
    write(cred, dict(claudeAiOauth=dict(expiresAt=int((time.time() + minutes * 60) * 1000))))
    hold.CLAUDE_LOGIN, hold._login[0] = cred, 0


pd = mkpool('pd')
now = time.time()
short = dict(kind='claude', name='judge', hard=now + 6 * 60)
login(30)
assert hold.open_hold(pd, 'claude', 'the login lasts 30 more minutes', 'n1', auto='login') and hold.lets(pd, short)
assert hold.hold_by_hand(pd, 'claude', 'no Claude session until the owner is back') == 'taken over'
assert not hold.lets(pd, short), 'a person\'s hold is a whole hold: also for the sessions the login would cover'
login(300)
assert hold.login_watch(pd, 'n1', live=False) is None and hold.by_hand(hold.active(pd, 'claude', fresh=True)), 'a renewed login lifted a person\'s hold'
assert hold.close_hold(pd, 'claude', 'by-hand')
login(30)
assert hold.open_hold(pd, 'claude', 'the login lasts 30 more minutes', 'n1', auto='login')
login(300)
assert hold.login_watch(pd, 'n1', live=False) == 'renewed' and not hold.active(pd, 'claude', fresh=True), 'the login\'s own hold ends with the renewal, as before'
hold.CLAUDE_LOGIN, hold._login[0] = root / 'no-login.json', 0

# ---------------------------------------------------------------- 5. the supply sends no probe for a person's hold
supply.nap = lambda s: None
clock = [time.time()]
supply.now = lambda: clock[0]
cmds = []
slurm0 = supply.slurm
supply.slurm = lambda cmd, timeout=60: (cmds.append(list(cmd)), slurm0(cmd, timeout))[1]
probes = lambda: sum(1 for c in cmds if c[0] == 'sbatch' and c[c.index('-J') + 1] == 'c2v-probe')      # noqa: E731
a = supply.options(['--no-notify', '--no-cpu', '--poll', '30'])
pe = mkpool('pe')
r = pe / 'scene'
for d in ('q/todo', 'q/run', 'q/done', 'stage', 'lease'):
    (r / d).mkdir(parents=True)
write(r / 'stage' / '1-lead.json', {})
write(r / 'config.json', dict(res=[256, 144], frames=9, fable=False, view_s=1))
write(r / 'sched.json', dict(script='sched.py'))
lib.release.pin(r, lib.read_json(r / 'config.json'))
(pe / 'runs.txt').write_text(str(r) + '\n')
pool, st = supply.Pool(pe), {}


def rounds(n):
    for _ in range(n):
        clock[0] += 30
        assert supply.step(pool, a, st)


assert hold.hold_by_hand(pe, 'codex', 'the owner reads the bills') == 'opened'
rounds(50)                                          # 25 minutes: more than two probe intervals
assert probes() == 0 and hold.by_hand(hold.active(pe, 'codex', fresh=True)), 'the supply asked the account about a hold that a person opened'
assert hold.close_hold(pe, 'codex', 'by-hand')
assert hold.open_hold(pe, 'codex', 'You hit your spend cap', 'nodeP-55')
rounds(22)                                          # 11 minutes
asked = probes()
assert asked >= 1, 'an automatic hold is asked about every --probe minutes, as before'
assert hold.hold_by_hand(pe, 'codex', 'and now by hand') == 'taken over'
rounds(50)
assert probes() == asked, 'taken over by hand: no further probe'
print('idle_pause ok')
