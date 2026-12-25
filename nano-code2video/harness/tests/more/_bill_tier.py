# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""At which price a judge's cache write is billed, measured with real Claude (Fable) calls: not one of the tests,
and never run by tests/ck.sh.

    python3 _bill_tier.py TREE OUT [PAIRS [FIRST]]

It takes the real path, in one process on a compute node, as tests/more/_smoke_judge.py does: lib.judge() hands the
seats out into a private run under OUT; the node agent's own claim(), launch() and reap() run them inside box.sh,
each with a login copy from mkchome.py that is blanked when it ends. A pair is one question asked twice at the same
moment, once in a run whose config says claude_cache_5m: false and once with the default; the pairs come one after
the other and each has pictures of its own, so that the second pair shows what a judge reads of an earlier
judge's cache. Calls made: 2 * PAIRS (default 2 pairs, at most 3). The judges get under four minutes, so the node
starts none of them a second time and the number of calls is exact. FIRST (default 0) numbers the first pair: a
later measurement gives another number, so that its pictures are not those of an earlier one.
What it prints, per call: the tier its cache write landed in (usage.cache_creation of the result line), what it
read from the cache, and its cost as the CLI computed it."""
import json
import os
import struct
import sys
import time
import zlib
from pathlib import Path

for k in list(os.environ):
    if k.startswith('PILOT_') or k == 'FORCE_PROMPT_CACHING_5M':
        del os.environ[k]
tree, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
PAIRS = min(3, int(sys.argv[3])) if len(sys.argv) > 3 else 2
FIRST = int(sys.argv[4]) if len(sys.argv) > 4 else 0
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
import ask
import lib
import release

run = out / 'run'
for d in ('q/done', 'q/run', 'q/todo', 's', 'tasks', 'stage', 'reports', 'lease'):
    (run / d).mkdir(parents=True)
lib.C.RUN, lib.C.S, lib.C.Q, lib.C.T0 = run, run / 's', run / 'q', time.time()
lib.write_json(run / 'config.json', dict(res=[1920, 1080], frames=9, fable=True))
lib.write_json(run / 'sched.json', dict(script='sched.py'))
release.pin(run, lib.read_json(run / 'config.json'))
(out / 'runs.txt').write_text(str(run) + '\n')


def png(path, w, h, pixel):
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in pixel(x, y)) for y in range(h))

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))
    return path


PROMPT = ('Two frames of the same shot are attached. LEFT.png and RIGHT.png differ in their colour gradient only.\n'
          'Which frame has the smoother gradient from its top left corner to its bottom right corner? Answer with the schema.')

# ---- the node
old_argv = sys.argv
sys.argv = ['agent.py', str(out), '40']
ag = {'__file__': str(c2vtree.find('agent.py', tree)), '__name__': 'agent_head'}
exec(compile(c2vtree.find('agent.py', tree).read_text().split('signal.signal(signal.SIGTERM')[0], str(c2vtree.find('agent.py', tree)), 'exec'), ag)
sys.argv = old_argv


def serve(limit=420):
    t0 = time.time()
    while time.time() - t0 < limit:
        ag['poll_runs'] = ag['runs']()
        ag['reap']()
        ag['claim']()
        ag['poll_runs'] = None
        if not ag['running'] and not os.listdir(run / 'q/todo'):
            return
        time.sleep(1)


rows = []
for k in range(FIRST, FIRST + PAIRS):
    a = png(out / ('A%d.png' % k), 320, 180, lambda x, y: ((x + 37 * k) % 256, (y * 2 + 91 * k) % 256, (60 + 50 * k) % 256))
    b = png(out / ('B%d.png' % k), 320, 180, lambda x, y: ((y + 53 * k) % 256, (x + 17 * k) % 256, (200 - 40 * k) % 256))
    pics = [(a, 'LEFT.png'), (b, 'RIGHT.png')]
    for mode in ((False, True) if k % 2 == 0 else (True, False)):         # which of the two is handed out first changes from pair to pair
        name = 'p%d_%s' % (k, '5m' if mode else '1h')
        lib.C.CFG = dict(control_share=0, same_pairs=False, claude_cache_5m=mode)
        assert lib.judge(name, PROMPT, pics, 'better_schema.json', minutes=3.5, model='claude') is not None
        rows.append((name, PROMPT, pics, 'better_schema.json', 'claude'))
    serve()
    time.sleep(8)
answers = lib.judged(rows, again=False)

report = []
for name, *_ in rows:
    task = lib.read_json(run / 'tasks' / (name + '.json')) or {}
    rec = lib.read_json(run / 'q/done' / (name + '.json')) or {}
    u = rec.get('usage') or {}
    cred = run / 's' / name / 'home' / '.credentials.json'
    report.append(dict(name=name, marked=bool(task.get('cache_5m')), rc=rec.get('rc'), tries=rec.get('tries'),
                       seconds=round(rec.get('end', 0) - rec.get('start', 0), 1) if rec.get('start') else None,
                       cache_creation=u.get('cache_creation'), written=u.get('cache_creation_input_tokens'), read=u.get('cache_read_input_tokens'),
                       input=u.get('input_tokens'), output=u.get('output_tokens'), cost=u.get('cost_usd'),
                       counted=answers.get(name) is not None, answer=answers.get(name), login_blank=(not cred.exists()) or cred.stat().st_size <= 2))
for sub in ('vw', 'vh', 'vc'):
    (out / sub).mkdir(exist_ok=True)
version = ag['subprocess'].run([str(c2vtree.find('box.sh', tree)), str(out / 'vw'), str(out / 'vh'), str(out / 'vc'), 'claude', '--version'],
                               capture_output=True, text=True).stdout.strip()
lib.write_json(out / 'tier.json', dict(made=time.strftime('%F %T'), claude=version, report=report))
print('claude', version)
for r in report:
    c = r['cache_creation'] or {}
    print('%-6s marked %-5s rc %s tries %s %5s s  written %6s (5 min %6s, 1 h %6s)  read %6s  input %4s  output %4s  $%s  counted %s' % (
        r['name'], r['marked'], r['rc'], r['tries'], r['seconds'], r['written'], c.get('ephemeral_5m_input_tokens'), c.get('ephemeral_1h_input_tokens'),
        r['read'], r['input'], r['output'], '%.4f' % r['cost'] if r['cost'] is not None else '?', r['counted']))
print('calls %d; login copies blank after the sessions: %d of %d' % (len(report), sum(1 for r in report if r['login_blank']), len(report)))
print('holds opened:', sorted(p.name for p in out.glob('hold.*')), 'alarms:', (out / 'alarm.log').read_text()[-400:] if (out / 'alarm.log').exists() else 'none')
