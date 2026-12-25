# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The price of the prompt cache: a Claude task that is one short call writes it at the five-minute price, a long
session never does; the mark is not part of the task's question; the sandbox passes the variable on and nothing else."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import ask

VAR = 'FORCE_PROMPT_CACHING_5M'
assert ask.CACHE_5M == VAR

# ---------------------------------------------------------------- 1. which task is one short call: by what it is, not by its name
judge = dict(kind='claude', minutes=6, grace=30, tools='', images=['LEFT.png', 'RIGHT.png'], schema='schema.json')
cases = [
    ('a judge whose pictures are inside its message', judge, True),
    ('a judge that opens its pictures', dict(kind='claude', minutes=6, grace=30, tools='Read', schema='schema.json'), True),
    ('a critic', dict(name='crit_S1', kind='claude', minutes=6, grace=30, tools='Read', schema='schema.json'), True),
    ('a reader with a long limit and tools that only read', dict(kind='claude', minutes=20, grace=30, tools='Read,Glob Grep'), True),
    ('one question of four minutes with every tool', dict(kind='claude', minutes=4, grace=30), True),
    ('five minutes and its grace: more than the cache lives', dict(kind='claude', minutes=5, grace=30), False),
    ('an author', dict(name='S1c', kind='claude', minutes=40, grace=75, topup=2), False),
    ('an author without a deadline', dict(kind='claude', minutes=40, grace=75, nolimit=True, topup=3), False),
    ('an author with no further pass', dict(kind='claude', minutes=30, grace=75), False),
    ('an editor', dict(name='edit', kind='claude', ngpu=0, minutes=14, grace=75), False),
    ('a research session', dict(kind='claude', ngpu=0, minutes=12, grace=75, web=True, topup=1), False),
    ('a short call that gets another pass', dict(kind='claude', minutes=4, grace=30, topup=1), False),
    ('a tool that runs something', dict(kind='claude', minutes=6, grace=30, tools='Read,Bash'), False),
    ('a name that looks like a judge decides nothing', dict(name='cj_S1_01_0_2', kind='claude', minutes=30, grace=75), False),
    ('a Codex judge', dict(kind='codex', minutes=6, grace=30, images=['LEFT.png'], schema='schema.json'), False),
    ('a code task', dict(kind='cmd', minutes=3, grace=30, cmd='true'), False),
    ('no time limit known', dict(kind='claude'), False),
]
for what, task, want in cases:
    assert ask.short_call(task) is want, what

# ---------------------------------------------------------------- 2. the environment of the process that starts the session
for what, task, _ in cases:
    marked = dict(task, cache_5m=True)
    env = ask.cache_env(marked, {VAR: '1', 'OTHER': 'x'})           # the node's own environment may hold the variable
    assert (env.get(VAR) == '1') is ask.short_call(task) and env['OTHER'] == 'x', what
    assert VAR not in ask.cache_env(task, {VAR: '1'}), what + ': not marked when it was handed out'
assert VAR not in ask.cache_env(dict(cases[6][1], cache_5m=True), {}), 'a mark on an author is not obeyed'

# ---------------------------------------------------------------- 3. lib.submit marks the short calls; the config key turns it off
lib.pace = lambda: None
for i in range(8):
    (run / ('homes/med/%02d' % i)).mkdir(parents=True)
    (run / ('homes/hi/%02d' % i)).mkdir(parents=True)
for n in ('LEFT.png', 'RIGHT.png'):
    (root / n).write_bytes(b'\x89PNG\r\n\x1a\n' + n.encode())
pics = [(root / 'LEFT.png', 'LEFT.png'), (root / 'RIGHT.png', 'RIGHT.png')]
lib.C.CFG = dict(control_share=0, same_pairs=False)
lib.judge('ja', 'Which?', pics, 'better_schema.json', model='claude')
lib.C.CFG = dict(control_share=0, same_pairs=False, judge_inline=False)
lib.judge('jb', 'Which?', pics, 'better_schema.json', model='claude')
lib.C.CFG = dict(control_share=0, same_pairs=False, claude_cache_5m=False)
lib.judge('jc', 'Which?', pics, 'better_schema.json', model='claude')
lib.C.CFG = dict(control_share=0, same_pairs=False)
lib.judge('jd', 'Which?', pics, 'better_schema.json', model='codex')
d = lib.new_session('crit_S1', 'Review the shot.', 'reviewer', files=[(tree / 'judge' / 'better_schema.json', 'schema.json')], pool=None, warm=False)
lib.submit('crit_S1', d, kind='claude', ngpu=0, minutes=6, grace=30, schema='schema.json', answer='answer.json', tools='Read')
d = lib.new_session('S1c', 'Write the shot.', 'shot', pool=None, warm=False)
lib.submit('S1c', d, kind='claude', minutes=40, topup=2)
d = lib.new_session('S2c', 'Write the shot.', 'shot', pool=None, warm=False)
lib.submit('S2c', d, kind='claude', minutes=40)
t = lib.C.SUB
assert t['ja'].get('cache_5m') is True and t['ja']['tools'] == '', t['ja']
assert t['jb'].get('cache_5m') is True and t['jb']['tools'] == 'Read', t['jb']
assert 'cache_5m' not in t['jc'], 'claude_cache_5m: false is the behaviour of before'
assert 'cache_5m' not in t['jd'] and 'cache_5m' not in t['S1c'] and 'cache_5m' not in t['S2c']
assert t['crit_S1'].get('cache_5m') is True
for name in ('ja', 'jc', 'crit_S1'):                                # what is in the queue is what the journal says
    assert lib.read_json(run / 'q/todo' / ('c_' + name + '.json')) == lib.read_json(run / 'tasks' / (name + '.json')) == t[name]
# the mark is no part of the question: a run resumed with the key set the other way asks nobody again
dj = run / 's' / 'ja'
assert lib.task_question(dj, 'claude', t['ja']) == lib.task_question(dj, 'claude', {k: v for k, v in t['ja'].items() if k != 'cache_5m'}) == t['ja']['question']
lib.C.CFG = dict(control_share=0, same_pairs=False, claude_cache_5m=False)
lib.C.SUB.pop('ja')
assert lib.judge('ja', 'Which?', pics, 'better_schema.json', model='claude') is not None and lib.C.SUB['ja'].get('cache_5m') is True, \
    'a task that is in the journal keeps what it was handed out with'

# ---------------------------------------------------------------- 4. the node agent starts each session with it or without it
old = sys.argv
sys.argv = ['agent.py', str(root), '10']
ag = {'__file__': str(tree / 'node' / 'agent.py'), '__name__': 'agent_head'}
exec(compile((tree / 'node' / 'agent.py').read_text().split('signal.signal(signal.SIGTERM')[0], str(tree / 'node' / 'agent.py'), 'exec'), ag)
sys.argv = old
ag['FAKE'] = True                                                   # no model and no login: the stand-in command
real, started = ag['subprocess'], []


class Sub:
    def __getattr__(self, k):
        return getattr(real, k)

    def Popen(self, cmd, env=None, **kw):
        started.append((cmd, dict(env)))
        return real.Popen(['true'], stdin=real.DEVNULL, stdout=real.DEVNULL, stderr=real.DEVNULL)


ag['subprocess'] = Sub()
os.environ[VAR] = '1'                                               # as if the node itself had been started with it
try:
    for name in ('ja', 'jc', 'crit_S1', 'S1c', 'jd'):
        fname = 'c_' + name + '.json@test'
        task = dict(lib.C.SUB[name], hard=lib.C.SUB[name]['hard'] + 600)
        write(run / 'q/run' / fname, task)
        ag['launch']((str(run), name), task, fname, [], run)
finally:
    del os.environ[VAR]
got = {Path(cmd[cmd.index(str(tree / 'node' / 'box.sh')) + 1]).parent.name: env.get(VAR) for cmd, env in started}
assert got == dict(ja='1', jc=None, crit_S1='1', S1c=None, jd=None), got
for r in ag['running'].values():
    r['proc'].wait()
    for f in r['fh']:
        f.close()

# ---------------------------------------------------------------- 5. the sandbox passes the variable on, and nothing it does not name
END = 'exec "$SITE_BWRAP" "${args[@]}" "$@"'          # the sandbox is started by the bubblewrap the site file names (tools.bwrap)
text = (tree / 'node' / 'box.sh').read_text()
assert '--clearenv' in text and text.rstrip().endswith(END)
probe = root / 'boxprobe'
(probe / 'kit').mkdir(parents=True)
(probe / 'node').mkdir()
(probe / 'node' / 'box.sh').write_text(text.rstrip()[:-len(END)] + 'printf \'%s\\n\' "${args[@]}"\n')
(probe / 'siteconf.py').write_text((tree / 'siteconf.py').read_text())       # the probe reads the site settings as box.sh does, from the site file in force
SITE_FILE = os.environ.get('C2V_SITE') or str(tree / 'site.json')
for s in ('w', 'h', 'c'):
    (probe / s).mkdir()


def box_env(**env):
    p = subprocess.run(['bash', str(probe / 'node' / 'box.sh'), str(probe / 'w'), str(probe / 'h'), str(probe / 'c'), 'true'],
                       env=dict(PATH=os.environ['PATH'], HOME=str(root), C2V_SITE=SITE_FILE, **env), capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    a = p.stdout.split('\n')
    return {a[i + 1]: a[i + 2] for i, x in enumerate(a) if x == '--setenv'}


plain, with5 = box_env(NOT_NAMED='x'), box_env(NOT_NAMED='x', **{VAR: '1'})
assert VAR not in plain and with5.get(VAR) == '1'
assert 'NOT_NAMED' not in with5 and {k: v for k, v in with5.items() if k != VAR} == plain
for script in ('box.sh', 'box2.sh'):                                # every sandbox that can start a Claude session names it
    s = (tree / 'node' / script).read_text()
    if 'claude' in s and '--clearenv' in s:
        assert VAR in s, script

# ---------------------------------------------------------------- 6. the login probe of a hold is a short call too
import hold
assert hold.askmod is ask and 'askmod.cache_env(dict(kind=kind, tools=\'Read\', minutes=4' in (tree / 'node' / 'hold.py').read_text()
print('bill_cache ok')
