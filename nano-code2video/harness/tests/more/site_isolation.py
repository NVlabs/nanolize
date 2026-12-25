# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the harness builds comes from the site file in force and from nowhere else.

The test writes a site file of made-up values into a temporary folder (tests/more/_site_made.py), names it in
C2V_SITE, and reads what the programs build, each in a process of its own. Every piece must carry the made-up value,
and none may carry a value of the site file that was in force when the test started (the one of this cluster, beside
the tree or named by C2V_SITE; without one, only the made-up values are looked for, and the last line says so).

1. siteconf.py sh: the assignments the shell programs eval.
2. the sandbox: box.sh, box2.sh and tests/box3.sh end by calling the site's bubblewrap; the stand-in prints the
   command line it was given: Blender, the Codex package, ffmpeg, the Claude binary, the hidden file systems and the
   real home of the site file. `box.aliases`: the session's home appears under each earlier name the site file
   lists (one --symlink each, after /home was emptied), and a site file without the key, or with an empty list,
   gives no such argument.
3. a job sent by hand: tools/job.sh --print gives the account, the CPU partitions and the folder of the job logs.
4. the supply: the orders for two kinds of node (a CPU node and a four-GPU node) and the probe of a hold, as
   supply.Pool builds them (the scheduler is a stand-in that records the command): account, partitions, resources,
   minutes, and the nodes' Python.
5. the values the programs keep: the scheduler's clock, ffmpeg, the GPU cache, the Claude login, the models.
6. the logins: mkchome.py copies the Claude login the site file names, homes.login() reads the Codex login it names.

No scheduler is asked, no session is started, nothing is rendered."""
import base64
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
sys.path.insert(0, str(tree / 'tests' / 'more'))
import siteconf  # noqa: E402
import _site_made  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix='site_isolation-')).resolve()
HOMES = '/home/'                                                    # (in two parts: no other home path is written out in the tree, site_clean.py)
ALIASES = [HOMES + 'made-earlier', HOMES + 'made-older/name']      # box.aliases: earlier names of the session's home
made_path, made = _site_made.write(tmp / 'made', siteconf.KINDS, ALIASES)
M = tmp / 'made'
plain_path = tmp / 'plain.json'                                     # the same site without the optional key, and with an empty list
plain_path.write_text(json.dumps(_site_made.made(M, siteconf.KINDS)))
empty_path = tmp / 'empty.json'
empty_path.write_text(json.dumps(_site_made.made(M, siteconf.KINDS, [])))
# the values that must not come through: every string of the site file in force before the test
other, before = set(), siteconf.path()
if before.is_file():
    try:
        here = _site_made.strings(json.loads(before.read_text()))
    except ValueError:
        here = set()
    here |= {os.path.expanduser(s) for s in here}
    for s in list(here):                                    # a request to Slurm is looked for word by word as well
        if s.startswith('-p '):
            here |= {w for w in s.split()[1].split(',')}
    other = {s for s in here - _site_made.strings(made) if len(s) >= 6}
    other -= {siteconf.HOME, os.path.expanduser('~')}      # a site whose home is `~`: inside the sandbox that is the sandbox home, which every box names
ENV = dict(os.environ, PATH='%s:%s' % (M / 'bin', os.environ.get('PATH', '/usr/bin:/bin')))        # `python3` of the shell programs: this interpreter
ENV[siteconf.ENV] = str(made_path)
B = siteconf.HOME


def run(cmd, cwd=None, ok=True, **env):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, env=dict(ENV, **env), cwd=str(cwd or tmp), timeout=300)
    assert (p.returncode == 0) == ok, '%s: rc %d\n%s' % (' '.join(str(c) for c in cmd)[:200], p.returncode, (p.stdout + p.stderr)[-1500:])
    return p.stdout


def clean(what, text):
    """None of the other site's values is in `text` (the places of the tree and of this test are not values)."""
    seen = text.replace(str(tree), '<TREE>').replace(str(tmp), '<TMP>')
    found = sorted(s for s in other if s in seen)
    assert not found, '%s carries a value of the site file %s, not of the one in force: %s' % (what, before, found)
    return text


def has(what, args, *run_of):
    """The words run_of follow each other in the list args."""
    n = len(run_of)
    assert any(tuple(args[i:i + n]) == tuple(str(x) for x in run_of) for i in range(len(args))), \
        '%s: no %s in %s' % (what, ' '.join(str(x) for x in run_of), ' '.join(args)[:3000])


# ---------------------------------------------------------------- 1. the assignments for the shell
names = dict(SITE_FILE=made_path, SITE_ACCOUNT='made-account', SITE_CPU_PARTITIONS='madeq-a,madeq-b', SITE_JOB_LOGS=M / 'made-joblogs',
             SITE_BLENDER=M / 'made-blender', SITE_PY=M / 'made-blender' / siteconf.BLENDER_PY, SITE_GPU_CACHE=M / 'made-gpu-cache',
             SITE_FFMPEG=M / 'made-tools' / 'ffmpeg', SITE_CODEX_PKG=M / 'made-codex', SITE_BWRAP=M / 'made-tools' / 'bwrap',
             SITE_CLAUDE=M / 'made-tools' / 'claude', SITE_HOME=M / 'made-home')
show = 'SITE=$(python3 "$1/siteconf.py" sh) || exit 78; eval "$SITE"; ' + ' '.join('echo "%s=$%s";' % (n, n) for n in names) + ' echo "SITE_HIDE=${SITE_HIDE[*]}"; echo "SITE_ALIASES=${SITE_ALIASES[*]}"'
out = clean('siteconf.py sh', run(['bash', '-c', show, 'bash', tree]))
got = dict(l.split('=', 1) for l in out.strip().split('\n'))
for n, v in names.items():
    assert got.get(n) == str(v), 'siteconf.py sh: %s is %r, the site file says %r' % (n, got.get(n), str(v))
assert got['SITE_HIDE'] == str(M / 'made-shared'), got['SITE_HIDE']
assert got['SITE_ALIASES'] == ' '.join(ALIASES), got['SITE_ALIASES']
for p in (plain_path, empty_path):
    out = run(['bash', '-c', 'SITE=$(python3 "$1/siteconf.py" sh) || exit 78; eval "$SITE"; echo "${#SITE_ALIASES[@]}"', 'bash', tree], **{siteconf.ENV: str(p)})
    assert out.strip() == '0', 'a site file without box.aliases gives the shell %s aliases' % out.strip()

# ---------------------------------------------------------------- 2. the sandbox
for name in ('node/box.sh', 'node/box2.sh', 'tests/box3.sh'):
    w = tmp / ('box-' + name.replace('/', '-'))
    for d in ('work', 'home', 'cache'):
        (w / d).mkdir(parents=True)
    out = clean(name, run(['bash', tree / name, w / 'work', w / 'home', w / 'cache', 'made-command', 'made-argument'], cwd=w))
    args = out.rstrip('\n').split('\n')
    has(name, args, '--ro-bind', M / 'made-blender', B + '/blender')
    has(name, args, '--ro-bind', M / 'made-codex', B + '/codex')
    has(name, args, '--ro-bind', M / 'made-tools' / 'ffmpeg', B + '/bin/ffmpeg')
    has(name, args, '--tmpfs', M / 'made-shared')
    has(name, args, '--setenv', 'HOME', B)
    has(name, args, '--setenv', 'USER', siteconf.USER)
    if name != 'tests/box3.sh':
        has(name, args, '--ro-bind', M / 'made-tools' / 'claude', B + '/bin/claude')
    assert args[-2:] == ['made-command', 'made-argument'], args[-4:]
    hidden = [args[i + 1] for i, a in enumerate(args) if a == '--tmpfs']
    assert '/home' in hidden and B in hidden, '%s: the real homes are not hidden: %s' % (name, hidden)
    assert str(M / 'made-home') in hidden, '%s: the real home of the site file (not under /home) is not hidden: %s' % (name, hidden)
    # box.aliases: the session's home is shown under each earlier name, after /home was emptied, and under no other
    links = [(args[i + 1], args[i + 2]) for i, a in enumerate(args) if a == '--symlink']
    assert links == [(B, a) for a in ALIASES], '%s: the aliases of the site file are %s, the sandbox makes %s' % (name, ALIASES, links)
    assert args.index('--symlink') > max(i for i, a in enumerate(args[:-2]) if a == '--tmpfs' and args[i + 1] in ('/home', B)), \
        '%s makes an alias before /home is emptied: it would be hidden' % name
    for p in (plain_path, empty_path):                              # ... and without the key, or with none, there is no such argument
        none = run(['bash', tree / name, w / 'work', w / 'home', w / 'cache', 'made-command'], cwd=w, **{siteconf.ENV: str(p)}).rstrip('\n').split('\n')
        assert '--symlink' not in none, '%s makes a link without an alias in the site file: %s' % (name, none)
        rest, k = [], 0
        while k < len(args) - 2:                                    # the same command line but for the links
            if args[k] == '--symlink':
                k += 3
            else:
                rest.append(args[k])
                k += 1
        assert none[:-1] == rest, '%s: an alias changes more of the command line than its link' % name
    inside = [args[i + 1] for i, a in enumerate(args) if a in ('--ro-bind', '--bind') and i + 2 < len(args) and args[i + 2].startswith(B + '/')]
    stray = [s for s in inside if not (s.startswith(str(tmp)) or s.startswith(str(tree)) or s.startswith(str(tree.parent.parent)))]
    assert not stray, '%s shows the session something that is neither of the site file nor of the install: %s' % (name, stray)

# ---------------------------------------------------------------- 3. a job sent by hand
line = clean('tools/job.sh --print', run(['bash', tree / 'tools' / 'job.sh', '--print', tree / 'tests' / 'ck.sh', tree, 'made']))
words = shlex.split(line)            # the line is printed quoted for a shell
has('tools/job.sh', words, 'sbatch', '-A', 'made-account', '-p', 'madeq-a,madeq-b')
has('tools/job.sh', words, '-o', str(M / 'made-joblogs') + '/ck-%j.out')

# ---------------------------------------------------------------- 4. to 6., inside the programs
login = M / 'made-logins'
body = base64.urlsafe_b64encode(json.dumps(dict(exp=time.time() + 200 * 3600, mark='made')).encode()).decode().rstrip('=')
(login / 'codex' / 'auth.json').write_text(json.dumps(dict(tokens=dict(access_token='h.%s.s' % body, refresh_token='MADE-REFRESH'))))
(login / 'claude' / '.credentials.json').write_text(json.dumps(dict(claudeAiOauth=dict(
    accessToken='made-access', refreshToken='MADE-REFRESH', expiresAt=(time.time() + 5 * 3600) * 1000))))
inner = tmp / 'inner.py'
inner.write_text('''import json, sys
from pathlib import Path
tree, pool = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(tree))
import c2vtree
import lib, ask, hold, notify, supply, homes
cmds = []
supply.nap = lambda s: None
supply.slurm = lambda cmd, timeout=60: (cmds.append([str(c) for c in cmd]), supply.Res(0, '%d\\n' % (4100 + len(cmds)), ''))[1]
(pool / 'nodes').mkdir(parents=True)
p = supply.Pool(pool)
jobs = [p.add('cpu', why='test'), p.add('gpu4', why='test')]
p.probe('codex')
print(json.dumps(dict(cmds=cmds, jobs=jobs, kinds={k: [v[0], v[1], v[2]] for k, v in supply.KINDS.items()},
                      keep=dict(stamp=str(supply.STAMP), pynode=str(supply.PYNODE), account=supply.ACCOUNT, queues=supply.CPU_QUEUES,
                                lib_ff=str(lib.FF), ask_ff=str(ask.FF), warm=str(lib.WARM), claude_login=str(hold.CLAUDE_LOGIN), say=str(notify.SAY)),
                      login=homes.login())))
''')
env = {k: '' for k in ('SUPPLY_DRY', 'SUPPLY_STAMP', 'PILOT_CLAUDE_LOGIN')}
out = run([sys.executable, inner, tree, tmp / 'pool'], **env)
d = json.loads(clean('the supply and the values the programs keep', out).strip().split('\n')[-1])
assert all(j and j.isdigit() for j in d['jobs']) and len(d['cmds']) == 3, d['cmds']
py = str(M / 'made-blender' / siteconf.BLENDER_PY)
for kind, cmd in zip(('cpu', 'gpu4'), d['cmds']):
    request, minutes = made['slurm']['kinds'][kind]['request'], made['slurm']['kinds'][kind]['minutes']
    has('the order for %s' % kind, cmd, 'sbatch', '--parsable', '-A', 'made-account', *request.split())
    has('the order for %s' % kind, cmd, '-t', minutes)
    has('the order for %s' % kind, cmd, '-J', 'c2v-' + kind)
    assert cmd[-3:] == [str(c2vtree.find('head.sh', tree)), str(tmp / 'pool'), str(minutes)], cmd[-3:]
probe = d['cmds'][2]
has('the probe of a hold', probe, 'sbatch', '--parsable', '-A', 'made-account', '-p', 'madeq-a,madeq-b')
assert probe[probe.index('--wrap') + 1].startswith(py + ' '), 'the probe does not run the Python of the site file: %s' % probe[-1]
for k in siteconf.KINDS:
    assert d['kinds'][k][:2] == [made['slurm']['kinds'][k]['request'], made['slurm']['kinds'][k]['minutes']], (k, d['kinds'][k])
keep = d['keep']
want = dict(stamp=made['slurm']['clock'], pynode=py, account='made-account', queues='madeq-a,madeq-b', lib_ff=made['tools']['ffmpeg'],
            ask_ff=made['tools']['ffmpeg'], warm=str(M / 'made-gpu-cache' / 'ComputeCache'), claude_login=made['logins']['claude'], say='')
assert keep == want, 'the programs keep other values than the site file gives: %s' % {k: (keep.get(k), v) for k, v in want.items() if keep.get(k) != v}
assert d['login']['tokens'] == dict(access_token='h.%s.s' % body, refresh_token=''), 'homes.login() did not read the Codex login the site file names'
home = tmp / 'chome'
clean('mkchome.py', run([sys.executable, c2vtree.find('mkchome.py', tree), home]))
cred = json.loads((home / '.credentials.json').read_text())['claudeAiOauth']
assert cred['accessToken'] == 'made-access' and cred['refreshToken'] == '', 'mkchome.py did not copy the Claude login the site file names'
out = clean('mkrun.py --help', run([sys.executable, c2vtree.find('mkrun.py', tree), '--help']))
shutil.rmtree(tmp, ignore_errors=True)
print('site_isolation ok: the shell assignments, 3 sandboxes, a job by hand, 2 orders and a probe, %d kinds, %d kept values and 2 logins carry the made-up '
      'site file; %s' % (len(siteconf.KINDS), len(want), '%d values of %s looked for, none found' % (len(other), before.name) if other
                         else 'no other site file was in force, so only the made-up values were looked for'))
