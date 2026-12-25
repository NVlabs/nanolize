# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""When nothing is left for a node (idle.py): the rule on the files of a pool. One case in which everything holds
and the node may leave, then every single reason to stay, each alone; the grace a pool asks for."""
import os
import sys
for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import time
import gate
import hold
import idle

pool = root / 'pool'
(pool / 'nodes').mkdir(parents=True)
NOW = time.time()


def mk(name, script='sched.py', stages=(), farm=None, forecast=None, ended=False, cfg=None, hb=True):
    """A run of the pool as its scheduler leaves it: stage files, the farm's markers, a forecast `forecast` minutes
    ahead, a scheduler that answers."""
    r = pool / name
    for d in ('q/todo', 'q/run', 'q/done', 'stage', 'lease'):
        (r / d).mkdir(parents=True)
    write(r / 'sched.json', dict(script=script))
    write(r / 'config.json', dict(cfg or {}))
    for s in stages:
        write(r / 'stage' / (s + '.json'), {})
    if farm:
        (r / 'farm').mkdir()
        write(r / 'farm' / 'open', NOW - 600)
        if farm == 'closed':
            (r / 'farm' / 'closed').write_text(str(NOW - 60))
    if forecast is not None:
        write(r / 'farm_forecast.json', dict(gpu_hours=4.0, at=NOW + forecast * 60, measured=True))
    if hb:
        write(r / 'lease' / 'hb', dict(t=NOW, term=1))
    if ended:
        (r / 'stop.flag').write_text('')
    with open(pool / 'runs.txt', 'a') as f:
        f.write(str(r) + '\n')
    return r


def why(frames_only=False, worked=True, stay=12, at=None, **kw):
    hold._cache.clear()
    return idle.keep(idle.view(pool, at or NOW), frames_only=frames_only, stay_s=stay * 60, worked=worked, **kw)


def stays(reason, frames_only=None, **kw):
    """Both kinds of node stay (or the one that is named), and the reason says why."""
    for fo in (False, True) if frames_only is None else (frames_only,):
        got = why(frames_only=fo, **kw)
        assert got and reason in got, (reason, fo, got)


def goes(frames_only=None, **kw):
    for fo in (False, True) if frames_only is None else (frames_only,):
        got = why(frames_only=fo, **kw)
        assert got is None, (fo, got)


# ---------------------------------------------------------------- 0. a pool without a run in work keeps its nodes
write(pool / 'nodes' / 'cpu-1.json', dict(t=NOW, gpus=0, end=NOW + 3000))
stays('no run of the pool is in work')
s1 = mk('s1', stages=['1-lead', '6-farm', '7-film'], farm='closed', ended=True)
stays('no run of the pool is in work')               # every run has ended: the rule that was there lets the nodes go

# ---------------------------------------------------------------- 1. only cutting is left: nothing for a node with GPUs
film = mk('film', script='film.py', stages=['1-show', '2-scenes'])
s2 = mk('s2', stages=['1-lead', '6-farm'], farm='closed')        # a scene that has rendered and puts its film together
goes()
goes(worked=False)
assert idle.grace(idle.view(pool, NOW)) == 45.0

# ---------------------------------------------------------------- 2. each reason to stay, alone
# a GPU task waits: a code task is for both kinds of node, a session only for a node that takes sessions
write(film / 'q' / 'todo' / 'g_lk_S1.json', dict(name='lk_S1', kind='cmd', ngpu=1))
stays('1 GPU tasks of film wait')
write(film / 'q' / 'todo' / 'g_lk_S1.json', dict(name='lk_S1', kind='codex', ngpu=1))
stays('1 GPU tasks of film wait', frames_only=False)
goes(frames_only=True)
(film / 'q' / 'todo' / 'g_lk_S1.json').unlink()
# a CPU task: not for a node with GPUs while a node without takes them; it is when none is alive, or when it has waited
write(film / 'q' / 'todo' / 'c_judge.json', dict(name='judge', kind='claude', ngpu=0))
goes()
os.utime(film / 'q' / 'todo' / 'c_judge.json', (NOW - 40, NOW - 40))
stays('CPU tasks of film wait')
os.utime(film / 'q' / 'todo' / 'c_judge.json', (NOW, NOW))
write(pool / 'nodes' / 'cpu-1.json', dict(t=NOW - 120, gpus=0, end=NOW + 3000))        # the CPU node has stopped answering
stays('CPU tasks of film wait')
write(pool / 'nodes' / 'cpu-1.json', dict(t=NOW, gpus=0, end=NOW + 3000))
(film / 'q' / 'todo' / 'c_judge.json').unlink()
goes()
# a farm is open
s3 = mk('s3', stages=['1-lead'], farm='open')
stays('the farm of s3 is open')
(s3 / 'farm' / 'closed').write_text(str(NOW))
goes()
# the supply still wants GPUs for frames; a view that is old says nothing
write(pool / idle.VIEW, dict(t=NOW - 20, lead=12.0, farm_want=8))
stays('the supply wants 8 GPUs for frames')
write(pool / idle.VIEW, dict(t=NOW - 400, lead=12.0, farm_want=8))
goes()
write(pool / idle.VIEW, dict(t=NOW - 20, lead=12.0, farm_want='?'))
stays('the supply\'s view cannot be read')
(pool / idle.VIEW).unlink()
# a scene that has not opened its farm, forecast far off: sessions and renders are to come for a node that takes
# sessions; nothing for a frames-only node that has worked; one that has not worked was ordered for such a farm
s4 = mk('s4', stages=['1-lead'], forecast=40)
stays('s4 has not opened its farm: sessions and renders are to come', frames_only=False)
goes(frames_only=True)
stays('this node has not worked yet and s4 has not opened its farm', frames_only=True, worked=False)
# ... forecast within the time another node takes; overdue; and the supply's lead counts when it is the longer
write(s4 / 'farm_forecast.json', dict(gpu_hours=4.0, at=NOW + 5 * 60))
stays('the farm of s4 is forecast +5 min from now', frames_only=True)
write(s4 / 'farm_forecast.json', dict(gpu_hours=4.0, at=NOW - 3 * 60))
stays('the farm of s4 is forecast -3 min from now', frames_only=True)
write(s4 / 'farm_forecast.json', dict(gpu_hours=4.0, at=NOW + 15 * 60))
goes(frames_only=True)
stays('forecast +15 min from now (another node takes 20)', frames_only=True, stay=20)
write(pool / idle.VIEW, dict(t=NOW - 20, lead=20.0, farm_want=0))
stays('forecast +15 min from now (another node takes 20)', frames_only=True)
(pool / idle.VIEW).unlink()
# ... the time of a hold since the forecast was written is added, as the supply adds it
write(s4 / 'farm_forecast.json', dict(gpu_hours=4.0, at=NOW + 5 * 60))
os.utime(s4 / 'farm_forecast.json', (NOW - 3600, NOW - 3600))
(pool / 'holds').mkdir()
write(pool / 'holds' / ('codex-%d-%d.json' % (NOW - 3000, NOW - 3000 + 1200)), {})
goes(frames_only=True)                               # 5 + 20 min: beyond the 12 that another node takes
os.rename(pool / 'holds' / ('codex-%d-%d.json' % (NOW - 3000, NOW - 3000 + 1200)), pool / 'kept-hold.json')
# ... a scene that has chosen its shots, the work of one author, and a driver that is not sched.py: the forecast says
# when the farm opens at the latest, and it can open at any moment
write(s4 / 'farm_forecast.json', dict(gpu_hours=4.0, at=NOW + 40 * 60))
write(s4 / 'stage' / '4-shots.json', {})
stays('the farm of s4 can open at any moment (its shots are chosen)', frames_only=True)
os.rename(s4 / 'stage' / '4-shots.json', pool / 'kept-4-shots.json')
write(s4 / 'config.json', dict(mode='solo'))
stays('the farm of s4 can open at any moment (the work of one author)', frames_only=True)
write(s4 / 'config.json', {})
goes(frames_only=True)
# ... what cannot be read is a reason to stay
(s4 / 'farm_forecast.json').write_text('{"at": ')
stays('s4 has no farm forecast that can be read', frames_only=True)
(s4 / 'farm_forecast.json').unlink()
stays('s4 has no farm forecast that can be read', frames_only=True)
write(s4 / 'farm_forecast.json', dict(gpu_hours=4.0, at=NOW + 40 * 60))
os.rename(s4 / 'q' / 'todo', s4 / 'q' / 'gone')
stays('s4 cannot be read')
os.rename(s4 / 'q' / 'gone', s4 / 'q' / 'todo')
(s4 / 'stop.flag').write_text('')
goes()
# a film that may still register scenes
(film / 'stage' / '2-scenes.json').unlink()
stays('the film film may still register scenes', frames_only=False)
goes(frames_only=True)
write(film / 'stage' / '2-scenes.json', {})
# another driver that has not ended; one that opens a farm of its own and says nothing of when
h = mk('hero', script='hero.py', stages=['1-build'])
stays('hero (hero.py) has not ended', frames_only=False)
goes(frames_only=True)
(h / 'stop.flag').write_text('')
rl = mk('relook', script='relook.py')
stays('relook has no farm forecast that can be read')
write(rl / 'farm_forecast.json', dict(gpu_hours=1.0, at=NOW + 40 * 60))
stays('the farm of relook can open at any moment (driver relook.py)')
(rl / 'stop.flag').write_text('')
goes()
# no scheduler answers for a run that has not ended
write(s2 / 'lease' / 'hb', dict(t=NOW - 200, term=1))
stays('no scheduler answers for s2')
(s2 / 'lease' / 'hb').unlink()
stays('no scheduler answers for s2')
write(s2 / 'lease' / 'hb', dict(t=NOW, term=1))
goes()

# ---------------------------------------------------------------- 3. stop and wait: never sooner than before
# a run waits for a person
gate.block(s2, '7-film', 'the sound is missing', ['put it back'])
stays('s2 waits for a person')
# ... and is let go on: its nodes stay for RESUME_KEEP seconds, and for as long as no scheduler has answered since
assert gate.resume(s2) and idle.starting(s2, time.time()) and not idle.starting(film, time.time())
later = time.time() + 3
stays('s2 was let go on', at=later)
stays('s2 was let go on', at=later, resume_keep=0)   # its scheduler last answered before the release
write(s2 / 'lease' / 'hb', dict(t=time.time() + 1, term=2))
stays('s2 was let go on', at=later)
goes(at=later, resume_keep=0)
assert idle.starting(s2, time.time()) and not idle.starting(s2, time.time(), keep=0)
assert not idle.starting(s2, time.time() + idle.RESUME_KEEP + 5), 'ten minutes later, with a scheduler that answers'
# a run that was taken back to a stage (redo.py leaves a folder)
(s2 / 'waited.jsonl').unlink()
goes()
(s2 / 'redo-1220-101500').mkdir()
stays('s2 was let go on')
os.rename(s2 / 'redo-1220-101500', pool / 'kept-redo')
goes()
# an account refuses work: the hold's own rule decides; and what waited starts when the hold ends
assert hold.open_hold(pool, 'codex', 'You hit your spend cap', 'test')
stays('a hold is open on codex sessions')
assert hold.close_hold(pool, 'codex', 'test')
stays('a hold ended', at=time.time() + 3)
goes(at=time.time() + 3, resume_keep=0)
for p in (pool / 'holds').glob('codex-*.json'):
    os.rename(p, pool / ('kept-' + p.name))
goes()

# ---------------------------------------------------------------- 4. the grace a pool asks for
g = lambda: idle.grace(idle.view(pool, NOW))        # noqa: E731
(s3 / 'stop.flag').write_text('')                   # in work now: the film and s2
assert g() == 45.0
write(film / 'config.json', dict(idle_grace_s=20))
assert g() == 45.0, 'the longest that a run in work asks for: s2 says nothing, which is 45'
write(s2 / 'config.json', dict(idle_grace_s=15))
assert g() == 20.0
write(s2 / 'config.json', dict(idle_grace_s=3))
write(film / 'config.json', dict(idle_grace_s=3))
assert g() == 10.0, 'never under ten seconds: the pool is looked at every ten'
for off in ('off', 360, 1500, False, None):
    write(film / 'config.json', dict(idle_grace_s=off))
    assert g() is None, off
write(film / 'config.json', dict(idle_grace_s=30))
write(s1 / 'config.json', dict(idle_grace_s='off'))
assert g() == 30.0, 'a run that has ended has no say'
(film / 'config.json').write_text('{')
assert g() is None, 'a config that cannot be read: the rule that was there'
print('idle_rule ok')
