# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The start of a pool, as far as it goes without a node: which install a node runs, the frozen copy of the install,
a scene made from a trial config and pinned to that copy, the orders of the supply, hold, resume and stop.

Nothing is sent to Slurm (the supply talks to its stand-in cluster) and no session is started. The live part, a
node that takes tasks through the real queue and sandbox, is tools/drystart_job.sh (a job of its own: this test
runs inside a sandbox that hides the cluster's file system, the node's own sandbox cannot be started in it)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
tmp = tempfile.TemporaryDirectory()
root = Path(tmp.name).resolve()
(root / 'bin').mkdir()
os.symlink(sys.executable, root / 'bin' / 'python3')            # the tools call python3
env = {k: v for k, v in os.environ.items() if not k.startswith('PILOT_')}
env.update(PATH='%s:%s' % (root / 'bin', env.get('PATH', '/usr/bin:/bin')), SUPPLY_DRY='1', PYTHONDONTWRITEBYTECODE='1',
           GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_SYSTEM='/dev/null')


def run(*cmd, ok=True, cwd=None, more=None):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, env=dict(env, **(more or {})), cwd=cwd, timeout=300)
    assert ok is None or (p.returncode == 0) == ok, '%s\nrc %s\n%s\n%s' % (' '.join(map(str, cmd)), p.returncode, p.stdout[-3000:], p.stderr[-3000:])
    return p.stdout + p.stderr


def verdict(said, what):
    """'ok' or 'NOT OK': what `launch.sh POOL check` says about one thing."""
    ln = next((x for x in said.splitlines() if what in x), None)
    assert ln is not None, 'check says nothing about %r\n%s' % (what, said)
    return 'NOT OK' if ln.startswith('NOT OK') else 'ok' if ln.startswith('ok') else ln


def git(*a):
    return run('git', '-C', src, '-c', 'user.name=test', '-c', 'user.email=test@example.invalid', '-c', 'core.fileMode=true', *a)


def verify(install, r, ok=True):
    """release.verify of a run by the programs of one install, in a process of its own."""
    return run(sys.executable, '-c', 'import sys; sys.path.insert(0, sys.argv[1]); import c2vtree; import release; from pathlib import Path; release.verify(Path(sys.argv[2]))',
               install, r, ok=ok)


# ---------------------------------------------------------------- 1. which install a node runs
# Slurm runs a copy of the batch script from its spool folder. The copy must not guess: it runs the install named
# in PILOT_HOME, and without one it leaves (it used to fall back to the install of an older version).
head = (tree / 'node' / 'head.sh').read_text()
assert 'exp/v2' not in head and 'PILOT_HOME' in head
assert 'PY=$SITE_PY' in head, 'head.sh does not take the Python of a node from the site settings'
# The node asks its install for the site settings and runs the Python they name: the stub install has siteconf.py, and
# the site file of these four starts is one of made-up values whose Python is this interpreter.
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402,F401
sys.path.insert(0, str(tree / 'tests' / 'more'))
import siteconf  # noqa: E402
import _site_made  # noqa: E402
site_file, _ = _site_made.write(root / 'site', siteconf.KINDS)
node_py = root / 'site' / 'made-blender' / siteconf.BLENDER_PY
node_py.parent.mkdir(parents=True)
node_py.write_text('#!/bin/bash\nexec %s "$@"\n' % sys.executable)
node_py.chmod(0o755)
made = {siteconf.ENV: str(site_file)}
stub = root / 'stub'                                            # an install whose agent only says who it is
(stub / 'node').mkdir(parents=True)                             # laid out like the install: the node's programs in node/
(stub / 'node' / 'agent.py').write_text('import sys\nprint("stub agent", __file__, *sys.argv[1:])\n')
(root / 'spool').mkdir()
shutil.copyfile(tree / 'siteconf.py', stub / 'siteconf.py')
shutil.copyfile(tree / 'c2vtree.py', stub / 'c2vtree.py')
(root / 'spool' / 'slurm_script').write_text(head)
shutil.copyfile(root / 'spool' / 'slurm_script', stub / 'node' / 'head.sh')
np_ = root / 'nodepool'
said = subprocess.run(['bash', str(root / 'spool' / 'slurm_script'), str(np_), '10'], capture_output=True, text=True, env=dict(env, **made))
assert said.returncode == 78 and 'PILOT_HOME' in said.stdout and not np_.exists(), (said.returncode, said.stdout, said.stderr)
said = run('bash', root / 'spool' / 'slurm_script', np_, '10', more=dict(made, PILOT_HOME=str(stub)))
assert 'install %s\n' % stub in said and 'stub agent %s %s 10' % (stub / 'node' / 'agent.py', np_) in said, said
said = run('bash', stub / 'node' / 'head.sh', np_, '11', more=made)      # started directly: the folder above the script's own
assert 'stub agent %s %s 11' % (stub / 'node' / 'agent.py', np_) in said, said
said = subprocess.run(['bash', str(root / 'spool' / 'slurm_script'), str(np_), '10'], capture_output=True, text=True, env=dict(env, PILOT_HOME=str(root / 'nowhere'), **made))
assert said.returncode == 78, 'a PILOT_HOME without an agent is refused as well'

# ---------------------------------------------------------------- 2. the frozen copy of the install
src = root / 'c2v' / 'exp' / 'inst'                             # the install: a git checkout
shutil.copytree(tree, src, ignore=shutil.ignore_patterns('tests', '__pycache__', '.git'))
# The install has its site file at its root (site.json, not tracked: .gitignore), and that is the one in force from
# here on: `init --live` runs from the install itself and takes no other, and a frozen copy gets a copy of it.
# Its `home` is a folder of this test: the real home of the account is not there where a test runs (the test sandbox
# hides it), and before the site file the check looked at the home of whoever ran it, which was always there.
site_here = json.loads(siteconf.path().read_text())
site_here['home'] = str(root / 'account-home')
(root / 'account-home').mkdir()
(src / 'site.json').write_text(json.dumps(site_here, indent=1))
env[siteconf.ENV] = str(src / 'site.json')
os.chmod(src / 'tools' / 'launch.sh', 0o755)
for name in ('node/box.sh', 'node/head.sh', 'pool/mkrun.py', 'pool/supply.py', 'kit/timeleft'):
    os.chmod(src / name, 0o755)
run('git', 'init', '-q', src)
git('add', '-A')
git('commit', '-q', '-m', 'the install')
commit = git('rev-parse', 'HEAD').strip()
launch = src / 'tools' / 'launch.sh'
runs = root / 'c2v' / 'exp' / 'runs'
pool = runs / 'p1'
said = run(launch, pool, 'status', ok=False)
assert 'init' in said, said
(src / 'left_over.py').write_text('# not committed\n')
said = run(launch, pool, 'init', ok=False)
assert 'uncommitted' in said and not (pool / 'install').exists(), said
os.rename(src / 'left_over.py', root / 'left_over.py.aside')
said = run(launch, pool, 'init')
frozen = root / 'c2v' / 'exp' / 'inst.p1'                       # beside the install, named after the pool
rec = json.loads((pool / 'install.json').read_text())
assert (pool / 'install').resolve() == frozen and rec['commit'] == commit and rec['mode'] == 'frozen' and rec['install'] == str(frozen), rec
assert not (frozen / '.git').exists() and c2vtree.has('agent.py', frozen) and (frozen / 'kit' / 'cards').is_dir()
for name in ('node/box.sh', 'node/head.sh', 'kit/timeleft', 'tools/launch.sh'):
    assert os.access(frozen / name, os.X_OK), name + ' is executable in the copy'
want = run(sys.executable, '-c', 'import sys; sys.path.insert(0, sys.argv[1]); import c2vtree; import release; print(release.programs())', src).strip()
assert rec['programs'] == want, 'the copy holds the programs of the install, byte for byte'
assert 'install already' in run(launch, pool, 'init', ok=False)
live = runs / 'p2'
run(launch, live, 'init', '--live')
assert (live / 'install').resolve() == src and json.loads((live / 'install.json').read_text())['mode'] == 'live'
run(launch, runs / 'p3', 'init', '--at', root / 'elsewhere')
assert ((runs / 'p3') / 'install').resolve() == root / 'elsewhere' and (root / 'elsewhere' / 'sched.py').is_file()
assert 'not a git checkout' in run(frozen / 'tools' / 'launch.sh', runs / 'p4', 'init', ok=False), 'a copy is not the source of another pool'

# ---------------------------------------------------------------- 3. a scene from a trial config, pinned to the copy
said = run(frozen / 'tools' / 'launch.sh', pool, 'scene', 'tide', src / 'trials' / 'short_a.json', '--no-auth', '--hi', '3', '--med', '4')
tide = pool / 'tide'
cfg = json.loads((tide / 'config.json').read_text())
brief = Path(cfg['scene'])
assert brief == frozen / 'trials' / 'scenes' / 'tidepool.md' and brief.is_file(), 'the brief is read from the copy the run is pinned beside'
assert cfg['max_shots'] == cfg['min_shots'] == 3 and cfg['frames_total'] == 120 and cfg['plan_review'] == 'report' and cfg['pilots'] == 'report'
assert 'reuse_set' not in cfg and (pool / 'runs.txt').read_text() == str(tide) + '\n'
assert json.loads((tide / 'sched.json').read_text()) == dict(script='sched.py') and not list(tide.rglob('auth.json'))
b = pool / 'tide_b'
run(launch, pool, 'scene', 'tide_b', src / 'trials' / 'short_b.json', '--no-auth', '--hi', '1', '--med', '1')
cb = json.loads((b / 'config.json').read_text())
assert cb.pop('reuse_set') is True and 0 < cb.pop('handle') <= 48 and 'handle' not in cfg and cb == cfg, \
    'the second trial config is the first one plus what is compared: the set that is reused, and extra frames at the ends of a shot'
bad = root / 'bad.json'
bad.write_text(json.dumps(dict(cfg, plan_reveiw='off')))
assert 'plan_reveiw' in run(launch, pool, 'scene', 'bad', bad, '--no-auth', ok=False) and not (pool / 'bad').exists()
verify(frozen, tide)
# the install goes on changing; the pool does not see it
(c2vtree.find('lib.py', src)).write_text((c2vtree.find('lib.py', src)).read_text() + '\n# a later change of the install\n')
git('commit', '-q', '-am', 'later')
verify(frozen, tide)
assert 'release mismatch' in verify(src, tide, ok=False), 'the same run would be refused by the changed install'
said = run(frozen / 'tools' / 'launch.sh', pool, 'check', ok=None)      # without a login it says so, and does not fall over
assert 'Traceback' not in said and verdict(said, 'install %s is the one frozen at init' % frozen) == 'ok', said
assert verdict(said, 'run tide is pinned to this install') == 'ok' and verdict(said, 'Codex login') in ('ok', 'NOT OK'), said
assert 'access_token' not in said and 'refresh' not in said, 'check prints no part of a login'
# a live pool runs from the install itself: a change of the install under it is found before any node is ordered
said = run(launch, live, 'check', ok=None)
assert verdict(said, 'is the one frozen at init') == 'NOT OK', 'the install changed since the init of the live pool\n' + said
live2 = runs / 'p6'
run(launch, live2, 'init', '--live')
run(launch, live2, 'scene', 'x', src / 'trials' / 'short_a.json', '--no-auth', '--hi', '1', '--med', '1')
said = run(launch, live2, 'check', ok=None)
assert verdict(said, 'is the one frozen at init') == 'ok' and verdict(said, 'run x is pinned') == 'ok', said
(src / 'gate.py').write_text((src / 'gate.py').read_text() + '\n# changed under a live pool\n')
said = run(launch, live2, 'check', ok=False)
assert verdict(said, 'is the one frozen at init') == 'NOT OK' and verdict(said, 'release mismatch') == 'NOT OK', said

# a film: its scene runs are made on hold, the film run is registered
film = root / 'film.json'
film.write_text(json.dumps(dict(film_text='@INSTALL@/trials/scenes/tidepool.md', scene_runs=['fa', 'fb'])))
run(frozen / 'tools' / 'launch.sh', pool, 'film', 'ff', film, '--no-auth', '--hi', '1', '--med', '1')
reg = (pool / 'runs.txt').read_text().split()
assert str(pool / 'ff') in reg and str(pool / 'fa') not in reg and (pool / 'fa' / 'sched.json').exists() and (pool / 'fb' / 'sched.json').exists()
assert json.loads((pool / 'ff' / 'sched.json').read_text()) == dict(script='film.py')
assert json.loads((pool / 'ff' / 'config.json').read_text())['film_text'] == str(frozen / 'trials' / 'scenes' / 'tidepool.md')

# ---------------------------------------------------------------- 4. what the supply orders
probe = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import c2vtree
import supply
cmds = []
real = supply.SIM.run
def spy(cmd):
    cmds.append(list(cmd))
    return real(cmd)
supply.SIM.run = spy
p = supply.Pool(sys.argv[2])
ids = [p.add(kind, why='test') for kind in supply.KINDS]          # every kind of node the supply can order
print('ORDERS ' + json.dumps(dict(ids=ids, kinds=list(supply.KINDS), cmds=[c for c in cmds if c[0] == 'sbatch'], install=str(supply.V2))))
'''
opool = runs / 'p5'                                             # a pool of its own: its ledger is not the one part 5 uses
out = run(sys.executable, '-c', probe, frozen, opool)
orders = json.loads(next(ln for ln in out.splitlines() if ln.startswith('ORDERS '))[7:])
assert orders['install'] == str(frozen) and all(orders['ids']) and len(orders['cmds']) == len(orders['kinds']) >= 3, orders
assert (c2vtree.find('supply.py', tree)).read_text().count("'head.sh'") == 1, \
    'a second place orders nodes: it must name the install too (--export=ALL,PILOT_HOME=...), and this test must cover it'
for cmd in orders['cmds']:
    exp = next(a for a in cmd if a.startswith('--export='))
    assert exp.startswith('--export=ALL,PILOT_HOME=%s' % frozen), exp
    assert cmd[-3:] == [str(c2vtree.find('head.sh', frozen)), str(opool), cmd[cmd.index('-t') + 1]], cmd[-3:]
    assert cmd[cmd.index('-o') + 1] == str(opool / 'log' / 'node-%j.log') and cmd[cmd.index('--comment') + 1].startswith('c2v:p5:')
farm = orders['cmds'][orders['kinds'].index('farm4')]
assert 'PILOT_FARM_ONLY=1' in next(a for a in farm if a.startswith('--export='))
assert not (opool / 'supply.json').exists() and len(json.loads((opool / 'supply.dry.json').read_text())) == len(orders['kinds']), 'a dry supply keeps a ledger of its own'

# ---------------------------------------------------------------- 5. supply, status, hold, resume, stop
fl = frozen / 'tools' / 'launch.sh'
said = run(fl, pool, 'supply', '--no-notify', '--poll', '1', more=dict(PILOT_MAXPG='6'))
assert 'go to every node the supply orders: PILOT_MAXPG=6' in said, 'what the shell would hand to the nodes is said at the start\n' + said
pid = int(said.split('supply started, pid ')[1].split(',')[0])


def alive():
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return 'Z' not in subprocess.run(['ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True).stdout


try:
    time.sleep(4)
    assert alive(), (pool / 'supply.out').read_text()[-1500:]
    assert 'running already' in run(fl, pool, 'supply', '--no-notify', ok=False), 'one supply per pool'
    log = (pool / 'supply.out').read_text()
    assert 'DRY RUN: nothing is submitted' in log and 'Traceback' not in log, log[-1500:]
    said = run(fl, pool, 'status')
    assert 'run tide' in said and 'running' in said and 'on order' in said, said
    run(fl, pool, 'pause', 'codex', 'a test of the hold')
    said = run(fl, pool, 'status')
    assert 'HOLD on codex sessions' in said and 'a test of the hold' in said, said
    run(fl, pool, 'go', 'codex')
    assert 'HOLD on codex' not in run(fl, pool, 'status')
    # a run that waits for a person, and its resume
    sys.path.insert(0, str(frozen))
    import gate
    (tide / 'stage').mkdir(exist_ok=True)
    gate.block(tide, '4-shots', 'shot S2 needs 2 successful authors, got [S2a]', ['python3 %s %s --resume' % (frozen / 'gate.py', tide)])
    said = run(fl, pool, 'status')
    assert 'WAITS FOR A PERSON (4-shots: shot S2 needs 2 successful authors' in said and 'BLOCKED 4-shots' in said, said
    said = run(fl, pool, 'resume', tide)
    assert not (tide / 'blocked.json').exists() and json.loads((tide / 'previous-block.json').read_text())['stage'] == '4-shots', said
    assert 'does not wait' in run(fl, pool, 'resume', tide)
    said = run(fl, pool, 'stop')
    assert (pool / 'stop.flag').exists() and 'pool stopped' in said, said
    t0 = time.time()
    while alive() and time.time() - t0 < 150:                  # the supply ends by itself, about 100 s after the flag
        time.sleep(2)
    assert not alive(), 'the supply did not end after the stop\n' + (pool / 'supply.out').read_text()[-1500:]
finally:
    if alive():
        os.kill(pid, 15)
assert 'Traceback' not in (pool / 'supply.out').read_text()
assert 'is stopped' in run(fl, pool, 'supply', '--no-notify', ok=False), 'a stopped pool gets no supply until the flag is moved aside'
assert not (pool / 'supply.json').exists(), 'nothing was sent to the real scheduler'

# ---------------------------------------------------------------- 6. the trial's one command
# Without --go it stops before the supply; a check that fails stops it before any run is made. (HOME is an empty
# folder here, so that no login can be found whatever machine the test runs on.)
git('commit', '-q', '-am', 'more')
start = src / 'trials' / 'start.sh'
(root / 'nohome').mkdir()
said = run(start, 'cold', 'b', ok=False, more=dict(HOME=str(root / 'nohome')))
cold = root / 'c2v' / 'exp' / 'instruns' / 'cold'
assert 'no run was made and nothing was started' in said and (cold / 'install.json').exists() and not (cold / 'tide_b').exists() and not (cold / 'runs.txt').exists(), said
assert 'exists already' in run(start, 'cold', 'b', ok=False, more=dict(HOME=str(root / 'nohome')))
run(start, 'x', 'c', ok=False)
run(start, 'x', 'b', '--now', ok=False)
# the rehearsal: the same commands with the stand-in cluster and empty homes
said = run(start, 'reh', 'ab', '--dry', more=dict(HOME=str(root / 'nohome')))
reh = root / 'c2v' / 'exp' / 'instruns' / 'reh'
pid = int(said.split('supply started, pid ')[1].split(',')[0])
try:
    assert (reh / 'install').resolve() == root / 'c2v' / 'exp' / 'inst.reh', 'the frozen copy sits beside the install'
    assert (reh / 'runs.txt').read_text().split() == [str(reh / 'tide_a'), str(reh / 'tide_b')], said
    ca, cb = (json.loads((reh / n / 'config.json').read_text()) for n in ('tide_a', 'tide_b'))
    assert cb.get('reuse_set') is True and 'reuse_set' not in ca and ca['scene'] == str(root / 'c2v' / 'exp' / 'inst.reh' / 'trials' / 'scenes' / 'tidepool.md')
    assert not list(reh.rglob('auth.json')), 'a rehearsal copies no login'
    assert 'Codex:' in said and 'Fable:' in said and 'GPU in all:' in said and 'all 2 runs' in said, 'the estimate is shown before anything is ordered\n' + said
    assert 'SUPPLY_DRY=1' in said.split('stop:')[1], said
    time.sleep(4)
    assert alive(), (reh / 'supply.out').read_text()[-1500:]
    log = (reh / 'supply.out').read_text()
    opts = (src / 'trials' / 'supply.opts').read_text().split()
    assert 'DRY RUN: nothing is submitted' in log and 'at most %s GPUs for frames in %s jobs, %s session jobs (%s' % (
        opts[opts.index('--farm-gpus') + 1], opts[opts.index('--max-farm') + 1], opts[opts.index('--max-sess') + 1], opts[opts.index('--sess-kind') + 1]) in log, log[:600]
    assert 'at most %s GPUs in all' % opts[opts.index('--max-gpus') + 1] in log and 'Traceback' not in log, log[:600]
    run(src / 'tools' / 'launch.sh', reh, 'stop')
finally:
    if alive():
        os.kill(pid, 15)
assert not (reh / 'supply.json').exists() and (reh / 'supply.dry.log').exists()
print('launch_start: install of a node, frozen copy, scene from the trial config, orders, hold, resume, stop and the trial start checked')
