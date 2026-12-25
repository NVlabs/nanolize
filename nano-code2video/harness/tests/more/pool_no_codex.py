# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A run may start no Codex session at all (`no_codex`). Every session that would be one is a Claude session.

1. The rule (lib.codex_off, lib.seat, lib.models_cfg): off unless the run's config says so; a film passes it on.
2. A judge asked as `codex`: a Claude judge with its pictures inside its one message; it takes no prepared home
   (also an advisory seat when no home is left), its ballot counts, and a ballot answered by a Codex session
   does not.
3. A production session asked for the pool `hi`: no home is taken, the task is a Claude task with the effort of
   the config, and the node's command line starts `claude`, not `codex`; a research session keeps the web.
4. The scene driver (sched.session, sched.prod): a session asked as `codex` gets the extra passes of a Claude one.
5. Without the key everything is as before: a Codex judge takes a home and is a Codex task.
6. The supply gives the nodes of such a pool room for Claude sessions (PILOT_MAXCLAUDE), and none to a pool
   with Codex sessions unless it is told a number."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import c2vtree  # noqa: E402,F401
import struct
import zlib
import ask

ask.FF = ff
DATA = tree / 'tests' / 'data' / 'pool'
lib.pace = lambda: None
for i in range(5):
    (run / ('homes/med/%02d' % i)).mkdir(parents=True)
(run / 'homes/hi').mkdir()
left = lambda pool='med': len(os.listdir(run / 'homes' / pool))


def png(path, w, h, pixel):
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in pixel(x, y)) for y in range(h))

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))
    return path


def agent_head(pool):
    """The node agent's functions without its main loop (as tests/core/11-release.py loads it)."""
    old = sys.argv
    sys.argv = ['agent.py', str(pool), '10']
    ns = {'__file__': str(c2vtree.find('agent.py', tree)), '__name__': 'agent_head'}
    exec(compile((c2vtree.find('agent.py', tree)).read_text().split('signal.signal(signal.SIGTERM')[0], str(c2vtree.find('agent.py', tree)), 'exec'), ns)
    sys.argv = old
    return ns


pics = [(png(root / 'A.png', 64, 64, lambda x, y: (x * 3, y * 3, 90)), 'LEFT.png'), (png(root / 'B.png', 64, 64, lambda x, y: (y * 3, x * 3, 90)), 'RIGHT.png')]
valid = dict(better='R', reason='The left frame is flatter.')
ag = agent_head(root)

# ---------------------------------------------------------------- 1. the rule
lib.C.CFG = dict(control_share=0)
assert not lib.codex_off() and lib.seat('codex') == 'codex' and lib.seat('claude') == 'claude' and lib.models_cfg(lib.C.CFG) == {} and lib.models_cfg(None) == {}
assert lib.models_cfg(dict(no_codex=False)) == {} and lib.models_cfg(dict(no_codex=True)) == dict(no_codex=True)
OFF = dict(control_share=0, no_codex=True)
lib.C.CFG = dict(OFF)
assert lib.codex_off() and lib.seat('codex') == 'claude' and lib.seat('claude') == 'claude'
assert 'cfg.update(lib.models_cfg(CFG))' in (c2vtree.find('film.py', tree)).read_text(), 'the film driver passes the setting to each of its scenes'

# ---------------------------------------------------------------- 2. a judge asked as `codex`
d = lib.judge('ja', 'Which?', pics, 'better_schema.json', model='codex')
t = lib.C.SUB['ja']
assert t['kind'] == 'claude' and t['images'] == ['LEFT.png', 'RIGHT.png'] and t['tools'] == '', t
assert (d / 'PROMPT.md').read_text() == 'The pictures are attached to this message, in this order: LEFT.png, RIGHT.png.\n\nWhich?'
assert left() == 5 and not os.listdir(d / 'home'), 'a judge of a run without Codex sessions takes no prepared home'
cmd, wiring = ag['command'](t, d, d / 'work')
assert 'claude' in cmd and 'codex' not in cmd and cmd[cmd.index('--input-format') + 1] == 'stream-json', cmd
for p in list((run / 'homes/med').iterdir()):
    p.rmdir()
assert lib.judge('adv', 'Which?', pics, 'better_schema.json', model='codex', advisory=True), 'an advisory seat needs no home either'


def deliver(name, kind='claude'):
    """What a node leaves of a judge session: its answer, its events and, for a Claude judge, the receipt."""
    d = run / 's' / name
    shutil.copytree(d / 'inputs', d / 'gen')
    (d / 'work').unlink()
    (d / 'work').symlink_to('gen')
    write(d / 'work/answer.json', valid)
    events = [json.loads(x) for x in (DATA / 'claude_inline.jsonl').read_text().replace('@ANSWER@', json.dumps(valid)).splitlines()]
    events[0]['tools'] = ['StructuredOutput']
    (d / 'log/events.jsonl').write_text('\n'.join(map(json.dumps, events)))
    _, rc = ask.first_message((d / 'PROMPT.md').read_text(), d / 'inputs', lib.C.SUB[name]['images'])
    write(d / 'log/sent.json', rc)
    return record(d, kind=kind)


def seat(name, kinds):
    q = (name, 'Which?', pics, 'better_schema.json', 'codex')
    lib.judge(*q[:4], model='codex')
    seen = []

    def wait(names):
        for n in names:
            deliver(n, kind=kinds[len(seen)])
            seen.append(n)
    lib.wait = wait
    return lib.judged([q])[name], seen


assert seat('s1', ['claude']) == (valid, ['s1']), 'the ballot of the Claude session that sat in a seat named codex counts'
assert seat('s2', ['codex', 'claude']) == (valid, ['s2', 's2r']), 'a ballot that a Codex session answered is not the one that was asked: the seat is asked again'

# ---------------------------------------------------------------- 3. a production session, a research session
lib.C.CFG = dict(OFF, claude_effort='xhigh')
d = lib.new_session('p1', 'Build the box.', 'shot S1', pool='hi', warm=False)
assert d.is_dir() and not os.listdir(d / 'home') and left('hi') == 0, 'no prepared home is asked for'
lib.submit('p1', d, minutes=5, topup=1, ro=['/x:ref'])
t = lib.C.SUB['p1']
assert t['kind'] == 'claude' and t['effort'] == 'xhigh' and t['topup'] == 1 and t['ro'] == ['/x:ref'], t
assert lib.read_json(run / 'tasks/p1.json')['kind'] == 'claude', 'the record of the task says which kind of session it is'
cmd, wiring = ag['command'](t, d, d / 'work')
assert wiring == 'session' and 'claude' in cmd and 'codex' not in cmd and cmd[cmd.index('--effort') + 1] == 'xhigh', cmd
assert cmd[cmd.index('--disallowedTools') + 1:] == ['Agent', 'WebFetch', 'WebSearch'], cmd
lib.C.CFG = dict(OFF)
d = lib.new_session('r1', 'Look it up.', 'research facts', pool='hi', warm=False)
lib.submit('r1', d, kind='codex', ngpu=0, minutes=5, web=True, topup=1)
t = lib.C.SUB['r1']
cmd, _ = ag['command'](t, d, d / 'work')
assert t['kind'] == 'claude' and 'effort' not in t and cmd[cmd.index('--disallowedTools') + 1:] == ['Agent'], (t, cmd)
d = lib.new_session('c1', '', 'code', pool=None, warm=False)
lib.submit('c1', d, kind='cmd', ngpu=0, minutes=2, cmd='true')
assert lib.C.SUB['c1']['kind'] == 'cmd', 'a code task is a code task'

# ---------------------------------------------------------------- 4. the scene driver
write(run / 'config.json', dict(res=[256, 144], frames=9, fable=False, view_s=1, no_codex=True))
lib.C.CFG = None
s = module()
assert s.CFG.get('no_codex') or lib.cfg('no_codex'), 'the scene driver reads the key'
d = s.session('p2', 'Build the lamp.', 'shot S2', model='codex', warm=False)
assert not os.listdir(d / 'home')
s.prod('p2', d, 5)
t = lib.C.SUB['p2']
assert t['kind'] == 'claude' and t['topup'] == int(s.CFG.get('claude_topup', 2)), t

# ---------------------------------------------------------------- 5. without the key: as before
write(run / 'config.json', dict(res=[256, 144], frames=9, fable=False, view_s=1))
lib.C.CFG = dict(control_share=0)
for i in range(3):
    (run / ('homes/med/%02d' % i)).mkdir(parents=True)
d = lib.judge('jc', 'Which?', pics, 'better_schema.json', model='codex')
t = lib.C.SUB['jc']
assert t['kind'] == 'codex' and left() == 2 and (d / 'PROMPT.md').read_text() == 'Which?' and 'tools' not in t, t
assert 'codex' in ag['command'](t, d, d / 'work')[0]

# ---------------------------------------------------------------- 6. the supply
import importlib.util
spec = importlib.util.spec_from_file_location('test_supply', c2vtree.find('supply.py', tree))
sup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sup)
pool = root / 'pool'
(pool / 'log').mkdir(parents=True)
runs = {}
for name, cfg in (('plain', dict(fable=True)), ('fableonly', dict(no_codex=True))):
    r = pool / name
    (r / 'q').mkdir(parents=True)
    write(r / 'config.json', cfg)
    runs[name] = r
sent = []


class Done:
    returncode, stdout, stderr = 0, '4242\n', ''


sup.slurm = lambda cmd: sent.append(cmd) or Done()
P = sup.Pool(str(pool))
P.runs = lambda: [runs['plain']]
P.log = lambda *a: None
export = lambda: next(x for x in sent[-1] if x.startswith('--export='))
assert not P.no_codex()
P.add('gpu4', why='test')
assert 'PILOT_MAXCLAUDE' not in export(), export()
P.add('cpu', why='test')
assert 'PILOT_MAXCLAUDE=10' in export(), export()
P.max_claude = 16
P.add('gpu4', why='test')
assert 'PILOT_MAXCLAUDE=16' in export(), export()
P.max_claude = 0
P.runs = lambda: [runs['plain'], runs['fableonly']]
assert P.no_codex()
for kind in ('gpu4', 'cpu'):
    P.add(kind, why='test')
    assert 'PILOT_MAXCLAUDE=%d' % sup.ALL_CLAUDE in export(), (kind, export())
P.add('farmA4', why='test')
assert 'PILOT_MAXCLAUDE' not in export(), 'a frames-only node takes no session'
print('PASS')
