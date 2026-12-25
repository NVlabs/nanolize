#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Numbers of one run of harness v2 (a scene, a film driver or an experiment), gathered from what the scheduler,
the agents and the sessions left behind.

    report.py RUN [--turns] [--out FILE.json]  -> RUN/report.json (or FILE.json), and a readable summary on stdout

Codex tokens are counted by the requests of each session (usage.py reads them, the one reader of both tools): from
the session's result, where the node agent keeps them when the session ends, or, for a run made before that, from
the session's own record files. The "turn.completed" lines of the event files, which this report read before, miss
every turn that was cut by a clock or a refusal; what they show is kept beside as `by_turns`, and the summary says
how much the two differ. --turns reads only the event files, as before (each row then says source "turns").
--out writes the report somewhere else and leaves the run's folder as it is (an archived run keeps its own report).

Standard library only. A run whose results carry the requests is light enough for a login node; an older run means
reading its sessions' record files, gigabytes for a whole scene: do that in a job."""
import glob
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import usage  # noqa: E402  (the reader of the sessions' requests)
import closure  # noqa: E402  (the ledger of what the report-only checks found: config closure)

TURNS = '--turns' in sys.argv[2:]
RUN = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[sys.argv.index('--out') + 1]) if '--out' in sys.argv[2:-1] else RUN / 'report.json'


from fileio import read_json_p as rj


def role_of(name):
    if re.match(r'^hj_[a-z0-9]+_(?:[a-f]{2}|control)_', name):
        return 'judge: package'
    for pat, role in ((r'^lead2?$', 'lead'), (r'^w\d+$', 'builder'), (r'^L\d$', 'lighting'), (r'^snd$', 'sound'), (r'^snd(f|fix)_', 'sound'),
                      (r'^integ$', 'integrator'), (r'^r2_', 'round 2'), (r'^crit_', 'reviewer'), (r'^S\d+[abc]$', 'shot'),
                      (r'^S\d+fix\d*$', 'fix'), (r'^solo$', 'solo'), (r'^show2?$', 'showrunner'), (r'^ref_', 'research'),
                      (r'^c\d$', 'camera'), (r'^sf\d$', 'material pass'), (r'^mo\d$', 'motion pass'), (r'^edit2?$', 'editor'),
                      (r'^lj_', 'judge: lighting'), (r'^ckf?_', 'judge: checklist'), (r'^pj\d*_', 'judge: shot pair'),
                      (r'^mj\d*_', 'judge: motion'), (r'^hj_', 'judge: hero'), (r'^fj\d*_', 'judge: fix'), (r'^triage_', 'judge: triage'), (r'^close[af]_', 'judge: finish look'), (r'^cont_', 'judge: continuity'),
                      (r'^cj_', 'judge: camera'), (r'^lv_', 'judge: finish'), (r'^sj_', 'judge: material pass'), (r'^mv_', 'judge: motion pass'),
                      (r'^sndj\d_', 'judge: sound'),
                      (r'^(rj|ph|x|p)_', 'judge: experiment'),
                      (r'^(previs|set2?_|setf|r2set|look_|lock_|sharedtest|cam_|lk_|ly_|sndgen_|sndchk_)', 'code task')):
        if re.search(pat, name):
            return role
    return 'other'


BAD = re.compile(r'(curl|wget)\s+(-\S+\s+)*\S*(https?|ftp)://|pip3?\s+install|git\s+clone|https?://(?!(localhost|127\.0\.0\.1))', re.I)
TYPES = {}
LIMIT = re.compile(r'rate.?limit|429|too many requests|usage limit|overloaded', re.I)


def session(name, kept=None):
    """What the event files of a Codex session show (turns, commands, errors), and its tokens: by its requests
    (kept: what the node agent wrote into the session's result; else read from its record files), or, when there is
    neither, by the turns that ended."""
    d = RUN / 's' / name
    u = dict(input=0, cached=0, output=0, reasoning=0, turns=0, commands=0, messages=0, limit_lines=0, errors=0, net_commands=[])
    logs = sorted(glob.glob(str(d / 'log' / 'events*.jsonl')))          # one file per attempt
    try:
        for line in (ln for f in logs for ln in open(f, errors='replace')):
            try:
                e = json.loads(line)
            except ValueError:
                continue
            t, it = e.get('type'), e.get('item') or {}
            if t == 'item.completed':
                TYPES[it.get('type')] = TYPES.get(it.get('type'), 0) + 1
            if t == 'turn.completed':
                x = e.get('usage') or {}
                u['turns'] += 1
                u['input'] += x.get('input_tokens', 0)
                u['cached'] += x.get('cached_input_tokens', 0)
                u['output'] += x.get('output_tokens', 0)
                u['reasoning'] += x.get('reasoning_output_tokens', 0)
            elif t == 'item.completed' and it.get('type') == 'command_execution':
                u['commands'] += 1
                c = it.get('command') or ''
                if BAD.search(c):
                    u['net_commands'].append(c[:200])
            elif t == 'item.completed' and it.get('type') == 'agent_message':
                u['messages'] += 1
            elif t in ('error', 'turn.failed'):
                u['errors'] += 1
                if LIMIT.search(line):
                    u['limit_lines'] += 1
            elif it.get('type') in ('collab_tool_call', 'spawn_agent'):
                u['net_commands'].append('sub-agent: ' + json.dumps(it)[:150])
    except OSError:
        pass
    try:
        for f in glob.glob(str(d / 'log' / 'stderr*.txt')):
            for line in open(f, errors='replace'):
                if LIMIT.search(line):
                    u['limit_lines'] += 1
    except OSError:
        pass
    u['by_turns'] = {k: u[k] for k in ('input', 'cached', 'output', 'reasoning')}
    u['source'] = 'turns'
    req = None
    if not TURNS:
        req = kept if isinstance(kept, dict) and kept.get('requests') is not None else usage.session_requests(d)
    if req and (req.get('requests') or not u['turns']):
        u.update(input=req.get('input', 0), cached=req.get('cached', 0), output=req.get('output', 0), reasoning=req.get('reasoning', 0),
                 requests=req.get('requests', 0), left_out=req.get('left_out', 0), compactions=req.get('compactions', 0), source='requests')
    return u


def claude_session(r):
    """Usage of a Claude session: the result line of every invocation of this attempt, added up. A session that was
    given a second pass (topped up, or a pass that failed and was run again) has one event file and one result line
    per pass, each with its own cost; the record its node agent kept holds only the last pass, so a session's first
    and longest pass was left out when this report read the record alone. The record is used when no event file of
    the attempt has a result line (an archived run without its logs)."""
    x = r.get('usage') or {}
    n, cost, tok = 0, 0.0, [0] * 4                  # tok in the order of usage.CF: input, cache write, cache read, output
    attempt = int(r.get('attempt', 0) or 0)
    for f in glob.glob(str(RUN / 's' / r['name'] / 'log' / 'events*.jsonl')):
        i = usage.index(os.path.basename(f))
        if i is None or i // 10 != attempt:         # the event files of another attempt belong to that attempt's row
            continue
        res = usage.events(f)[2]
        if res:
            n += 1
            cost += res['cost']
            usage.add(tok, res['tokens'])
    if not n:
        tok = [x.get(k, 0) or 0 for k in usage.CF]
        cost = x.get('cost_usd') or 0.0
    return dict(input=tok[0] + tok[1] + tok[2], cached=tok[2], output=tok[3], reasoning=0, turns=x.get('turns') or 0, commands=0,
                messages=0, limit_lines=r.get('limit_lines', 0) or 0, errors=1 if r.get('is_error') else 0, net_commands=[],
                cost_usd=cost, passes=n, source='results' if n else 'record')


def delivery_lines(d):
    """What the run's delivery record says (deliver.py), for the first lines of the summary: what the scene or film
    was asked to carry and goes without (a master over its ceiling among them), and what a second try repaired."""
    out = []
    d = d if isinstance(d, dict) else {}
    lacks = [(k, v) for k, v in sorted((d.get('lacks') or {}).items()) if isinstance(v, dict)]
    theirs = [(n, x) for n, rows in sorted((d.get('scenes') or {}).items()) for x in rows]
    if lacks or theirs:
        out.append('LACKS %d THING%s IT WAS ASKED TO CARRY:' % (len(lacks) + len(theirs), '' if len(lacks) + len(theirs) == 1 else 'S'))
        out += ['  - %s%s%s' % (v.get('what'), ' [%s]' % v['why'] if v.get('why') else '', ' (task %s)' % v['task'] if v.get('task') else '') for _, v in lacks]
        out += ['  - scene %s: %s' % (n, x) for n, x in theirs]
    if d.get('preflight'):
        import profiles
        out.extend(profiles.lines(d['preflight']))
    for name, t in sorted((d.get('tasks') or {}).items()):
        if isinstance(t, dict) and t.get('state') == 'repaired':
            first = (t.get('tries') or [{}])[0]
            out.append('repaired by a second try: %s%s (%s; first try: exit %s%s)' % (
                t.get('what'), ' of shot %s' % t['shot'] if t.get('shot') else '', t.get('counts') or name, first.get('rc'),
                ': ' + str(first['said'])[-200:] if first.get('said') else ''))
    for name, m in sorted((d.get('masters') or {}).items()):
        if isinstance(m, dict) and not m.get('error'):
            out.append('master %s: true peak %s dBTP (ceiling %s), sample peak %s dBFS, %s LUFS%s' % (
                name, m.get('true_peak_db'), m.get('ceiling_dbtp'), m.get('sample_peak_db'), m.get('lufs'),
                '; its sound was encoded again %d time(s), at %s dB' % (len(m['fixed']), (m.get('track') or {}).get('gain_db')) if m.get('fixed') else ''))
    return out


def main():
    done = {}
    for p in glob.glob(str(RUN / 'q' / 'done' / '*.json')) + glob.glob(str(RUN / 'q' / 'done' / '.old-*.json')):
        r = rj(p)
        if not r or not r.get('start'):
            continue
        key = r['name'] if not os.path.basename(p).startswith('.old-') else r['name'] + ' (earlier attempt)'
        done[key] = r
    rows = []
    for key, r in sorted(done.items(), key=lambda kv: kv[1]['start']):
        e = dict(name=key, role=role_of(r['name']), kind=r.get('kind'), node=r.get('node'), gpus=len(r.get('gpus') or []), rc=r.get('rc'),
                 start=r['start'], end=r['end'], minutes=(r['end'] - r['start']) / 60, tries=r.get('tries', 1), attempt=r.get('attempt', 0))
        if r.get('kind') == 'codex' and 'earlier' not in key:
            e.update(session(r['name'], r.get('requests')))
        elif r.get('kind') == 'claude':
            e.update(claude_session(r))
        rows.append(e)
    # concurrency of model sessions
    ev = sorted([(e['start'], 1) for e in rows if e['kind'] in ('codex', 'claude')] + [(e['end'], -1) for e in rows if e['kind'] in ('codex', 'claude')])
    cur = peak = 0
    for _, d in ev:
        cur += d
        peak = max(peak, cur)
    roles = {}
    for e in rows:
        a = roles.setdefault(e['role'] + (' (Claude)' if e['kind'] == 'claude' else ''),
                             dict(n=0, minutes=0.0, input=0, cached=0, output=0, commands=0, failed=0, limit_lines=0, cost_usd=0.0, restarted=0))
        a['n'] += 1
        a['cost_usd'] += e.get('cost_usd', 0.0)
        a['restarted'] += 1 if (e.get('tries', 1) > 1 or e.get('attempt', 0)) else 0
        a['minutes'] += e['minutes']
        a['failed'] += 1 if e['rc'] not in (0, None) else 0
        for k in ('input', 'cached', 'output', 'commands', 'limit_lines'):
            a[k] += e.get(k, 0)
    stages = {}
    for p in sorted(glob.glob(str(RUN / 'stage' / '*.json'))):
        s = rj(p, {})
        stages[Path(p).stem] = dict(start=s.get('_start'), end=s.get('_end'), minutes=(s['_end'] - s['_start']) / 60 if s.get('_end') else None)
    try:
        t0 = float((RUN / 'T0').read_text())
    except (OSError, ValueError):
        t0 = None
    # calibration: what was asked, what the builders say they built, what is in the file, what the camera sees
    regs = rj(RUN / 'hand' / 'regions.json', [])
    st = (rj(RUN / 'stage' / '2-build.json', {}) or {})
    lk = (rj(RUN / 'stage' / '3-look.json', {}) or {})
    pk = (lk.get('setstats') or {}).get('packages') or {}
    cal = []
    for r in regs:
        inv = rj(RUN / 'inventory' / (r['id'] + '.json'))
        asked = sum(i['count'] for i in r['inventory'])
        built = None
        if isinstance(inv, list):
            try:
                built = sum(int(i.get('built') or 0) for i in inv if isinstance(i, dict))
            except Exception:
                built = None
        cal.append(dict(id=r['id'], title=r['title'], brief_words=len(r['brief'].split()), kinds_asked=len(r['inventory']), asked=asked,
                        reported_built=built, module=(st.get('modules') or {}).get(r['id']), loaded=(lk.get('loaded') or {}).get(r['id']),
                        stats=pk.get(r['id'])))
    fix = rj(RUN / 'stage' / '5-revise.json') or rj(RUN / 'stage' / '5b-look.json') or rj(RUN / 'stage' / '5-fix.json') or (rj(RUN / 'stage' / '1-solo.json', {}) or {}).get('final') or {}
    shots = {}
    for sid, f in (fix.get('shots') or {}).items():
        shots[sid] = dict(version=f.get('version'), fix=f.get('fix'), fix_votes=f.get('fix_votes'), timing=f.get('timing'), finish=f.get('look'),
                          rules_failed=f.get('rules_failed'), visible=f.get('visible'), moving=f.get('moving'))
        if f.get('closure_rounds'):                 # closure "act": the votes of the round whose version is delivered, beside the first round's
            won = next((r for r in f['closure_rounds'] if r.get('version') == f.get('version')), None)
            shots[sid].update(rounds=f['closure_rounds'], **({'fix_votes_delivered': won['votes']} if won and won.get('votes') else {}))
    rep = dict(run=str(RUN.name), t0=t0, stages=stages, sessions=rows, roles=roles, peak_sessions=peak, calibration=cal, shots=shots,
               look=rj(RUN / 'stage' / '3-look.json'), shots_stage=(rj(RUN / 'stage' / '4-shots.json', {}) or {}).get('shots'),
               farm=rj(RUN / 'stage' / '6-farm.json'), film=rj(RUN / 'stage' / '7-film.json'),
               set_totals=lk.get('totals'), set_total_stats=(lk.get('setstats') or {}).get('total'), item_types=TYPES,
               round2=(rj(RUN / 'stage' / '4-shots.json', {}) or {}).get('round2'), hero=(rj(RUN / 'stage' / '4-shots.json', {}) or {}).get('hero'),
               home=rj(RUN / 'home.json'), terms=len(glob.glob(str(RUN / 'lease' / 'term-*'))),
               research=rj(RUN / 'stage' / '0-ref.json'), cameras={k: v.get('winner') for k, v in ((lk.get('cams') or {}).get('shots') or {}).items()},
               layers={k: dict(winner=v.get('winner'), votes=v.get('votes'), sessions=v.get('sessions'))
                       for k, v in ((rj(RUN / 'stage' / '4-shots.json', {}) or {}).get('layers') or {}).items()},
               contract_shots=[dict(id=s.get('id'), frames=s.get('frames'), size=s.get('size'), camera_by=s.get('camera_by'))
                               for s in (rj(RUN / 'hand' / 'contracts.json', {}) or {}).get('shots', [])],
               claude_cost_usd=sum(e.get('cost_usd', 0.0) for e in rows),
               codex_tokens=dict(
                   source=sorted({e['source'] for e in rows if e.get('source')}),
                   **{k: sum(e.get(k, 0) for e in rows if e['kind'] == 'codex') for k in ('input', 'cached', 'output', 'reasoning')},
                   by_turns={k: sum((e.get('by_turns') or {}).get(k, 0) for e in rows if e['kind'] == 'codex') for k in ('input', 'cached', 'output', 'reasoning')},
                   requests=sum(e.get('requests', 0) for e in rows), left_out=sum(e.get('left_out', 0) for e in rows),
                   compactions=sum(e.get('compactions', 0) for e in rows),
                   sessions_by_turns_only=sum(1 for e in rows if e['kind'] == 'codex' and e.get('source') == 'turns')))
    versions = (rj(RUN / 'stage' / '4-shots.json', {}) or {}).get('versions')
    if versions:
        rep['versions'] = versions
    found = closure.report(RUN)                     # None unless the run, or a scene of this film, kept a ledger (config closure)
    if found is not None:
        rep['findings'] = found
    told = rj(RUN / 'film' / 'delivery.json')        # only a run in which a last step failed, was repaired or was measured has one
    if told:
        rep['delivery'] = told
    OUT.write_text(json.dumps(rep, indent=1))
    for line in delivery_lines(told):                # first: a film that lacks something says so before its numbers
        print(line)
    timing = (rep['film'] or {}).get('time') or {}
    for sid, r in timing.get('shots', {}).items():
        c = r['coverage']
        print('farm time', sid, '%d/%d frames' % (c['observed'], c['expected']), c['status'], len(r['findings']), 'signals in', timing['folder'] + '/' + sid)
        for p in r.get('phases', []):
            print('   ', p['id'], 'f%d to f%d' % tuple(p['frames']), p['program'], 'judge', (p.get('judge') or {}).get('verdict', 'not observed'))
    print('stages (minutes):', {k: round(v['minutes'], 1) if v['minutes'] else None for k, v in stages.items()})
    print('peak concurrent model sessions:', peak, '| scheduler terms:', rep['terms'], '| home:', rep['home'], '| Claude cost $%.2f' % rep['claude_cost_usd'])
    print('%-18s %3s %8s %9s %9s %8s %6s %4s %5s' % ('role', 'n', 'minutes', 'input M', 'cached M', 'output k', 'cmds', 'bad', 'limit'))
    tot = dict(n=0, minutes=0, input=0, cached=0, output=0)
    for role, a in sorted(roles.items()):
        print('%-18s %3d %8.1f %9.2f %9.2f %8.1f %6d %4d %5d' % (role, a['n'], a['minutes'], a['input'] / 1e6, a['cached'] / 1e6, a['output'] / 1e3,
                                                                    a['commands'], a['failed'], a['limit_lines']))
        if role != 'code task':
            for k in tot:
                tot[k] += a[k]
    print('%-18s %3d %8.1f %9.2f %9.2f %8.1f' % ('all model sessions', tot['n'], tot['minutes'], tot['input'] / 1e6, tot['cached'] / 1e6, tot['output'] / 1e3))
    ct = rep['codex_tokens']
    if TURNS or ct['sessions_by_turns_only']:
        print('codex tokens of %s sessions are counted by the turns that ended: a turn that was cut is not in them'
              % ('all' if TURNS else '%d' % ct['sessions_by_turns_only']))
    if not TURNS:
        bt = ct['by_turns']['input']
        print('codex input by the requests: %.2f M in %d requests (%d of them not in the token_count lines, %d compactions); '
              'by the turns that ended: %.2f M (%+.1f %%)' % (ct['input'] / 1e6, ct['requests'], ct['left_out'], ct['compactions'], bt / 1e6,
                                                           100.0 * (bt - ct['input']) / ct['input'] if ct['input'] else 0.0))
    for line in closure.report_lines(found) if found is not None else []:
        print(line)
    net = [(e['name'], c) for e in rows for c in e.get('net_commands', [])]
    print('item types in all sessions:', TYPES)
    print('commands that touch the network or start sub-agents:', len(net))
    for n, c in net[:12]:
        print('   ', n, '|', c[:150])
    if cal:
        print('%-8s %-26s %5s %6s %6s %8s %8s %9s %5s %s' % ('package', 'title', 'kinds', 'asked', 'built', 'objects', 'inst', 'triangles', 'mats', 'state'))
        for c in cal:
            s = c['stats'] or {}
            print('%-8s %-26s %5d %6d %6s %8s %8s %9s %5s %s / %s' % (c['id'], c['title'][:26], c['kinds_asked'], c['asked'], c['reported_built'], s.get('objects'),
                                                                     s.get('instances'), s.get('triangles'), s.get('materials'), c['module'], c['loaded']))
    print('cameras chosen:', rep['cameras'], '| passes over the set:', {k: v['winner'] for k, v in rep['layers'].items()})
    for sid, f in shots.items():
        v = f.get('visible') or {}
        print(sid, f['version'], '| finish:', f.get('finish'), '| fix:', f.get('fix'), f.get('fix_votes'), *(['delivered round:', f['fix_votes_delivered']] if f.get('fix_votes_delivered') else []), '| rules failed:', f.get('rules_failed'), '| timing:', f.get('timing'))
        m = f.get('moving') or {}
        print('    visible: pieces>=64px %s (near %s, mid %s, far %s), empty share %s | moving: %s things, %.1f %% of the frame'
              % (v.get('pieces_ge_64px'), v.get('near_lt_3m'), v.get('mid_3_10m'), v.get('far_ge_10m'), v.get('empty_share'), m.get('things'),
                 100 * float(m.get('pixel_share') or 0)))


if __name__ == '__main__':
    main()
