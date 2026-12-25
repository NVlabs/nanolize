# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Smoke test of the judge call that carries its pictures in the message. Real Claude (Fable) sessions: not one of
the tests, and never run by tests/ck.sh.

    python3 _smoke_judge.py TREE OUT CAL.json ARCHIVE [PLAIN CONTROLS SAME [MINUTES]]

It takes the real path, in one process on a compute node: lib.judge() hands the seats out into a private run under
OUT; the node agent's own claim(), launch() and reap() run them (each session gets a login copy from mkchome.py,
blanked when it ends); lib.judged() reads the ballots with the receipt check. The questions are archived ones of
Claude judges that opened their pictures with a Read tool (CAL.json, the result of _calibrate.py, names them;
ARCHIVE is the folder of the pools it measured), so the old answer to the same question is known.

Calls made: at most PLAIN + 2 * CONTROLS + SAME (default 14 + 2 * 4 + 4 = 26). No seat is asked a second time by
the scheduler side. A session that dies at once is started again by the node, twice at most, as in production;
with MINUTES under 4 (the time a judge gets, default 6) a session has too little time left for that, so the number
of calls is exact.
  PLAIN     ordinary pairs, spread over the films
  CONTROLS  ordinary pairs that also get a control twin (one picture on both sides)
  SAME      pairs the harness would not send (the same picture twice): asked here once, to see what a judge says"""
import json
import os
import re
import sys
import time
from pathlib import Path

for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
tree, out, archive = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[4]).resolve()
cal = json.load(open(sys.argv[3]))
PLAIN, CONTROLS, SAME = [int(x) for x in sys.argv[5:8]] if len(sys.argv) >= 8 else (14, 4, 4)
MINUTES = float(sys.argv[8]) if len(sys.argv) >= 9 else 6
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
SCHEMAS = {p.name: json.loads(p.read_text()) for p in sorted((tree / 'judge').glob('*_schema.json'))}
HEAD = re.compile(re.escape(lib.CLAUDE_READ).replace('%s', '(.*?)'), re.S)


def question(pair):
    """An archived seat of this pair as (prompt, pictures, schema name, the old answer or None, where it is)."""
    pool, prefix = pair['film'].split(':')
    for kind, _, had, name in sorted(pair['seats'], key=lambda s: (s[0] != 'claude', not s[2])):
        for d in sorted((archive / pool).glob('%s*/s/%s' % (prefix, name))) + sorted((archive / pool).glob('%s*/redo-*/s/%s' % (prefix, name))):
            w = d / 'work'
            try:
                prompt = (d / 'PROMPT.md').read_text()
                schema = [n for n, s in SCHEMAS.items() if s == json.loads((w / 'schema.json').read_text())]
                pics = sorted(n for n in os.listdir(w) if n.startswith(('LEFT.', 'RIGHT.')))
                old = json.loads((w / 'answer.json').read_text()) if kind == 'claude' and had else None
            except (OSError, ValueError):
                continue
            m = HEAD.match(prompt)
            if m:
                prompt = prompt[m.end():]
            if len(pics) != 2 or not schema or ask.tie_answer(SCHEMAS[schema[0]], '') is None:
                continue
            got = ask.difference(w / pics[0], w / pics[1])      # a seat of this name in another scene of the film is another pair
            if got is None or abs(got[0] - pair['mean']) > 1e-6 or got[1] != pair['peak']:
                continue
            return prompt, [(w / n, n) for n in pics], schema[0], old, str(d)
    return None


plain = sorted((p for p in cal['pairs'] if p['mean'] > 1.0 and any(s[0] == 'claude' and s[2] for s in p['seats'])),
               key=lambda p: (p['film'], p['seats'][0][3]))
films = sorted({p['film'] for p in plain})
by_film = {f: [p for p in plain if p['film'] == f] for f in films}
picked, i = [], 0
while len(picked) < PLAIN + CONTROLS and any(by_film.values()):      # round the films, the middle pair of each first
    f = films[i % len(films)]
    i += 1
    if by_film[f]:
        picked.append(by_film[f].pop(len(by_film[f]) // 2))
same = sorted((p for p in cal['pairs'] if p['mean'] < ask.SAME_MEAN and p['peak'] <= ask.SAME_PEAK), key=lambda p: (-p['peak'], p['film'], p['seats'][0][3]))
same = same[::max(1, len(same) // max(1, SAME))][:SAME]
rows, meta = [], {}
for group, pairs in (('control', picked[:CONTROLS]), ('plain', picked[CONTROLS:]), ('same', same)):
    for p in pairs:
        q = question(p)
        if q is None:
            print('skipped (its archived seat cannot be read):', p['film'], p['seats'][0][3], flush=True)
            continue
        name = '%s%02d' % (group[0], len(rows))
        lib.C.CFG = dict(control_share=1.0 if group == 'control' else 0, same_pairs=group != 'same')
        if lib.judge(name, q[0], q[1], q[2], minutes=MINUTES, model='claude') is None:
            print('not sent (the same picture twice):', name, p['film'], flush=True)
            continue
        rows.append((name, q[0], q[1], q[2], 'claude'))
        meta[name] = dict(group=group, film=p['film'], mean=round(p['mean'], 3), peak=p['peak'], old=q[3], source=q[4], schema=q[2])
calls = len(rows) + len(lib.C.CTL)
print('seats %d, control twins %d: %d calls' % (len(rows), len(lib.C.CTL), calls), flush=True)
assert calls <= PLAIN + 2 * CONTROLS + SAME, 'more calls than were asked for'

# ---- the node
old_argv = sys.argv
sys.argv = ['agent.py', str(out), '40']
ag = {'__file__': str(c2vtree.find('agent.py', tree)), '__name__': 'agent_head'}
exec(compile(c2vtree.find('agent.py', tree).read_text().split('signal.signal(signal.SIGTERM')[0], str(c2vtree.find('agent.py', tree)), 'exec'), ag)
sys.argv = old_argv
t0 = time.time()
while time.time() - t0 < 1500:
    ag['poll_runs'] = ag['runs']()
    ag['reap']()
    ag['claim']()
    ag['poll_runs'] = None
    if not ag['running'] and not os.listdir(run / 'q/todo'):
        break
    time.sleep(1)
wall = time.time() - t0
twins = dict(lib.C.CTL)
answers = lib.judged(rows, again=False)

# ---- what came back
report = []


def look(name):
    d, rec = run / 's' / name, lib.read_json(run / 'q/done' / (name + '.json')) or {}
    i = 10 * int(rec.get('attempt', 0)) + int(rec.get('tries', 1)) - 1
    suffix = '.%d' % i if i else ''
    tools, dur = None, None
    try:
        for line in open(d / 'log' / ('events%s.jsonl' % suffix)):
            e = json.loads(line)
            if e.get('type') == 'system' and e.get('subtype') == 'init':
                tools = e.get('tools')
            if e.get('type') == 'result':
                dur = e.get('duration_ms')
    except (OSError, ValueError):
        pass
    sent = lib.read_json(d / 'log' / ('sent%s.json' % suffix)) or {}
    cred = d / 'home' / '.credentials.json'
    return dict(name=name, rc=rec.get('rc'), tries=rec.get('tries'), seconds=round(rec.get('end', 0) - rec.get('start', 0), 1) if rec.get('start') else None,
                model_s=round(dur / 1000, 1) if dur else None, cost=(rec.get('usage') or {}).get('cost_usd'), tools=tools,
                pictures=[(p['name'], p['size'], p['sent_bytes'], p['reduced']) for p in sent.get('pictures', [])],
                login_blank=(not cred.exists()) or cred.stat().st_size <= 2)


first = lambda a: next((v for v in (a or {}).values() if v in ('L', 'R', 'tie')), None)
for name, *_ in rows:
    r = dict(look(name), **meta[name], answer=answers.get(name), counted=answers.get(name) is not None)
    r['same_first_choice'] = None if r['old'] is None or not r['counted'] else first(r['old']) == first(r['answer'])
    report.append(r)
ctl = [json.loads(x) for x in open(run / 'reports/controls.jsonl')] if (run / 'reports/controls.jsonl').exists() else []
for c in ctl:
    report.append(dict(look(c['control']), group='twin', seat=c['seat'], answer=c['answer'], counted=c['answer'] is not None))
lib.write_json(out / 'smoke.json', dict(made=time.strftime('%F %T'), wall_s=round(wall), report=report, controls=ask.controls([run])))
for r in report:
    print('%-8s %-7s rc %s tries %s  %5s s (model %4s s)  $%s  tools %s  counted %-5s  %s%s' % (
        r['name'], r['group'], r['rc'], r['tries'], r['seconds'], r['model_s'], '%.3f' % r['cost'] if r['cost'] is not None else '?', r['tools'], r['counted'],
        {k: v for k, v in (r['answer'] or {}).items() if v in ('L', 'R', 'tie')},
        '' if r.get('same_first_choice') is None else '  old first choice %s: %s' % (first(r['old']), 'same' if r['same_first_choice'] else 'DIFFERENT')))
ok = [r for r in report if r['counted']]
cmp_ = [r for r in report if r.get('same_first_choice') is not None and r['group'] != 'same']
sec = sorted(r['model_s'] for r in ok if r['model_s'])
print('calls %d, ballots that count %d, wall %.0f s' % (len(report), len(ok), wall))
print('tools seen by the sessions:', sorted({json.dumps(r['tools']) for r in report}))
print('pictures reduced in %d calls; sizes sent: %s' % (sum(1 for r in report if any(p[3] for p in r['pictures'])),
                                                        sorted({tuple(p[1]) for r in report for p in r['pictures'] if p[1]})))
if sec:
    print('seconds of the model per call: median %.1f, max %.1f; cost per call: mean $%.3f, total $%.2f' % (
        sec[len(sec) // 2], sec[-1], sum(r['cost'] or 0 for r in ok) / len(ok), sum(r['cost'] or 0 for r in report)))
print('same first choice as the archived Claude judge (Read tool) on the same question: %d of %d' % (sum(1 for r in cmp_ if r['same_first_choice']), len(cmp_)))
print('pairs the harness would not send: answers', [first(r['answer']) for r in report if r['group'] == 'same'])
print('control twins (one picture on both sides):', [r['answer'] for r in report if r['group'] == 'twin'], ask.controls([run]))
print('login copies blank after the sessions: %d of %d' % (sum(1 for r in report if r['login_blank']), len(report)))
print('holds opened:', sorted(p.name for p in out.glob('hold.*')), 'alarms:', (out / 'alarm.log').read_text()[-600:] if (out / 'alarm.log').exists() else 'none')
