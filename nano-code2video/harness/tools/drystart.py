#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a dry start has left on disk (tools/drystart_job.sh calls this twice).

    python3 tools/drystart.py POOL RUN waiting     the scene has stopped at its gate and waits for a person
    python3 tools/drystart.py POOL RUN farm        it went on after the resume and has opened its farm
    python3 tools/drystart.py POOL RUN sound       ... and the sound made after the picture was decided beside the farm
                                                   (a config with "sound": "follow")

It reads files only: the pool's record of its install, the node's log, the run's pin, marker, stage files, task
records and event file, the supply's dry ledger and log. One line per check; POOL/../report.json holds them all;
exit 1 when a check failed. The programs it imports are those of the pool's own install (POOL/install)."""
import collections
import json
import sys
import time
from pathlib import Path

pool, run, mode = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3]
inst = (pool / 'install').resolve()
sys.path.insert(0, str(inst))
import c2vtree  # noqa: E402  (the modules in the group folders of the install are found from here on)
import records  # noqa: E402
import release  # noqa: E402

checks = []
HOLD = bool((json.loads((run / 'config.json').read_text()) if (run / 'config.json').exists() else {}).get('farm_hold'))
GATE = '6-farm' if HOLD else '4-shots'            # where this scene stops to wait: config farm_hold (a go-ahead before the farm), else too few authors


def rj(p, default=None):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return default


def text(p):
    try:
        return Path(p).read_text(errors='replace')
    except OSError:
        return ''


def say(ok, what, detail=''):
    checks.append(dict(ok=bool(ok), what=what, detail=str(detail)[:300]))
    print('%-4s %s%s' % ('ok' if ok else 'FAIL', what, (' -- ' + str(detail)[:300]) if detail else ''))


# the install the pool runs from, and whether the node ran that one
rec = rj(pool / 'install.json', {})
say(rec.get('programs') == release.programs() and Path(rec.get('install', '')) == inst,
    'the pool runs from the install frozen at init', '%s, commit %s, %s' % (inst, str(rec.get('commit'))[:12], rec.get('mode')))
logs = [text(p) for p in sorted((pool / 'log').glob('node-dry-*.log'))]
nodelog = '\n'.join(logs)
firsts = [(lg.splitlines() or [''])[0] for lg in logs]
say(len(logs) == (1 if mode == 'waiting' else 2) and all(f.endswith('install %s' % inst) for f in firsts),
    'every node, started from a copy of head.sh in another folder, runs that install', ' | '.join(f[-120:] for f in firsts))
say('agent.py' in text(c2vtree.find('head.sh', inst)) and not c2vtree.find('head.sh', inst).samefile(pool.parent / 'spool' / 'slurm_script'),
    'the script the node was started with is a copy outside the install')

# the release pin
try:
    release.verify(run)
    say(True, 'the pin of the run holds for the install (release.verify)', text(run / 'release.sha256').strip()[:16])
except SystemExit as e:
    say(False, 'the pin of the run holds for the install (release.verify)', e)
say('release mismatch' not in text(pool / 'alarm.log') + text(run / 'sched.out'), 'no program reported a release mismatch')

# who hosted the scheduler
terms = [ln for ln in nodelog.splitlines() if 'scheduler of %s started here, term' % run.name in ln]
want = 1 if mode == 'waiting' else 2
say(len(terms) >= want, 'the node hosted the scheduler (%d start%s)' % (want, '' if want == 1 else 's: the second after the resume'),
    '; '.join(t[:60] for t in terms))

# stages
stages = sorted(p.stem for p in (run / 'stage').glob('*.json'))
need = ['1-lead', '2-build', '3-look'] + ([] if mode == 'waiting' and not HOLD else ['4-shots', '5-fix', '5b-look'])
say(all(s in stages for s in need) and (mode != 'waiting' or GATE not in stages), 'stages done: ' + ', '.join(need), 'on disk: ' + ', '.join(stages))

# the gate
marker, prev = rj(run / 'blocked.json'), rj(run / 'previous-block.json')
alarm = text(pool / 'alarm.log')
if mode == 'waiting':
    m = marker or {}
    say(m.get('state') == 'WAITING' and m.get('stage') == GATE and ('farm_hold' if HOLD else 'successful authors') in str(m.get('reason')),
        'RUN/blocked.json says the scene waits at ' + GATE, '%s | %s' % (m.get('state'), m.get('reason')))
    say(bool(m.get('resume')) and str(inst / 'gate.py') in ' '.join(m.get('resume') or []), 'its resume line names the gate of this install',
        (m.get('resume') or ['-'])[0])
    say(' %s BLOCKED %s' % (run.name, GATE) in alarm, 'the alarm file of the pool has the BLOCKED line')
    say(not (run / 'failed.flag').exists() and not (run / 'stop.flag').exists(), 'the run has not failed and was not stopped')
    say('agent dry-1 ends' in nodelog, 'the node left by itself: the only run of the pool waits')
    out = text(pool / 'supply.dry.log')
    say('wait for a person' in out, 'the supply says the run waits for a person and orders nothing',
        next((ln for ln in out.splitlines() if 'wait for a person' in ln), '')[:160])
else:
    say(marker is None and (prev or {}).get('stage') == GATE, 'the marker went to previous-block.json at the resume')
    out = text(pool / 'supply.dry.log')
    again = [ln for ln in out.split('wait for a person')[-1].splitlines() if ' submitted ' in ln] if 'wait for a person' in out else []
    say(bool(again), 'the supply ordered nodes again when the run went on', '; '.join(ln[9:90] for ln in again[:3]))
    plan = rj(run / 'farm' / 'plan.json', {})
    todo = [p for p in (run / 'farm' / 'todo').glob('*')] if (run / 'farm' / 'todo').is_dir() else []
    frames = sum(g.get('frames', 0) for g in plan.get('groups', []))
    say((run / 'farm' / 'open').exists() and frames > 0 and plan.get('chunks'), 'the farm is open with a plan',
        '%d frames in %s chunks, %d shots, %d chunks waiting' % (frames, plan.get('chunks'), len(plan.get('groups', [])), len(todo)))
    need_f = rj(run / 'farm_need.json', {})
    say(need_f.get('frames') == frames, 'farm_need.json tells the supply what the farm needs', '%s GPU hours' % round(need_f.get('gpu_hours', 0), 3))
    say(not (run / 'failed.flag').exists(), 'the run has not failed', text(run / 'failed.flag')[:200])

# config closure ("report" or "act"; trials/dry_closure.json): what the checks found has been settled or handed on by the fix stage
if mode == 'farm' and (rj(run / 'config.json', {}) or {}).get('closure') in ('report', 'act'):
    act = rj(run / 'config.json', {}).get('closure') == 'act'
    items = (rj(run / 'findings.json', {}) or {}).get('items') or []
    fixed = rj(run / 'stage' / '5-fix.json', {}).get('shots') or {}
    pre = {p.parent.name: rj(p, {}) for p in (run / 'closure').glob('*/pre.json')}
    seats = sorted(st.get('answered') or st.get('name', '?') + ': no answer' for st in pre.values() if st.get('name'))
    states = collections.Counter(x.get('state') for x in items)
    say(bool(items) and sorted(pre) == sorted(fixed) and all(st.get('stage') == 'done' for st in pre.values()),
        'closure: the findings of every shot were settled by a rule or put to a triage seat before its fix session',
        '%d findings: %s; seats: %s' % (len(items), ', '.join('%s %d' % kv for kv in sorted(states.items())), ', '.join(seats) or 'none needed'))
    lines = [ln for ln in text(run / 'sched.log').splitlines() if 'closure:' in ln]
    say(lines and not [ln for ln in lines if 'left out' in ln], 'closure: none of its steps was left out',
        next((ln for ln in lines if 'left out' in ln), lines[-1] if lines else 'no line of closure in sched.log')[-200:])
    looked = sorted(p.parent.name + '/' + p.stem for p in (run / 'closure').glob('*/second_*.json'))
    kept = sorted(sid for sid, f in fixed.items() if f.get('fixed'))
    rounds = {sid: [(r.get('version'), r.get('result')) for r in f['closure_rounds']] for sid, f in fixed.items() if f.get('closure_rounds')}
    def checked(sid):
        tag = fixed[sid]['version']
        decision = rj(run / 'closure' / sid / ('second_' + tag + '.json'), {}) or {}
        return decision.get('stage') == 'done' and decision.get('after') == tag and decision.get('worse') == []
    covered = 'every delivered fix has its own decision' if kept else 'no kept fix, second look untested'
    say(not act or all(checked(sid) for sid in kept),
        'closure: ' + (covered if act else 'report mode, no second look'),
        'kept: %s; looked at: %s; rounds: %s' % (', '.join('%s as %s' % (sid, fixed[sid].get('version')) for sid in kept) or 'none', ', '.join(looked) or 'none', rounds or 'none'))
    notes = {sid: text(run / 'closure' / sid / 'notes.md') for sid in pre}
    def handed_on(sid, note):
        if pre[sid].get('session') == 'bound':
            return True
        if not note:
            return 'fault' not in (pre[sid].get('verdicts') or {}).values()
        return (note in text(run / 'reviews' / (sid + '.md')) and
                note in text(run / 's' / (sid + 'fix') / 'inputs' / 'REVIEW.md'))
    say(not act or all(handed_on(sid, n) for sid, n in notes.items()),
        'closure: the notes of the triage seats are in the reviews of the fix sessions', '%d shot(s) with notes' % sum(1 for n in notes.values() if n))

# tasks: every one went through the queue and the node's sandbox
done =[rj(p, {}) for p in sorted((run / 'q' / 'done').glob('*.json'))]
kinds = collections.Counter((d.get('kind'), d.get('rc') == 0) for d in done)
sess_ok = sum(n for (k, ok), n in kinds.items() if k != 'cmd' and ok)
cmd_ok = kinds[('cmd', True)]
bad = [d.get('name') for d in done if d.get('rc') != 0]
say(sess_ok >= 10 and cmd_ok >= 5, 'sessions and code tasks ended with a result', '%d sessions, %d code tasks' % (sess_ok, cmd_ok))
say(not bad, 'no task ended with an error', ', '.join(map(str, bad[:12])))
nodes = {d.get('node') for d in done}
after = {'dry-1'} if HOLD else {'dry-1', 'dry-2'}     # (a scene that waited before its farm has no task left for the second node but the farm)
say(nodes == {'dry-1'} if mode == 'waiting' else after <= nodes <= {'dry-1', 'dry-2'}, 'every task was run by a node of the pool', ', '.join(sorted(map(str, nodes))))
logins = [str(p) for name in ('auth.json', '.credentials.json') for p in run.rglob(name)]
say(not logins, 'no folder of the run holds a login', ', '.join(logins[:3]))

# the sound made after the picture (config sound "follow"): its session, the two runs of its program and the check
if mode == 'sound':
    import hashlib
    dec = rj(run / 'soundlane' / 'decision.json', {}) or {}
    take = dec.get('take') or {}
    names = sorted(str(d.get('name')) for d in done if str(d.get('name')).startswith('snd'))
    cfg = rj(run / 'config.json', {}) or {}
    judges = int(cfg.get('sound_judges') or 0)
    want = []
    for c in 'abc'[:cfg.get('sound_cands', 1)]:          # each configured author and its two code tasks; a repair where one was made
        want += ['sndf_' + c, 'sndgen_' + c + '1', 'sndchk_' + c + '1']
        if 'sndfix_' + c in names:
            want += ['sndfix_' + c, 'sndgen_' + c + '2', 'sndchk_' + c + '2']
    if judges:                                           # a round over the first version, the repair its notes ask for, a round between the two
        want += ['sndj%d_%d' % (r, i) for r in (1, 2) for i in range(judges)]
    say(names == sorted(want) and (not judges or 'sndfix_a' in names),
        'no sound session in stage 2; each one after the picture and its two code tasks' + (', the judges\' two rounds and the one repair' if judges else ''),
        ', '.join(names))
    if judges:
        jd = dec.get('judged') or {}
        seats = {n: v.get('state') for k in ('round1', 'round2') for n, v in ((jd.get(k) or {}).get('seats') or {}).items()}
        say(len(seats) == 2 * judges and set(seats.values()) == {'answered'} and bool((jd.get('round2') or {}).get('pick')),
            'the judges answered in both rounds, and their second round chose between the two versions', '%s; %s' % (jd.get('how'), seats))
        imgs = (rj(run / 'tasks' / 'sndj1_0.json', {}) or {}).get('images') or []
        drawn = take.get('sheets') or {}
        say('mix.png' in drawn and 'tracks_01.png' in drawn and imgs[:2] == ['C1_mix.png', 'C1_tracks_01.png']
            and all((Path(take.get('check', '')).parent / 'sheets' / n).is_file() for n in drawn),
            'the check drew the sound in the sandbox, and a seat got those pictures under numbers', '%s; %s' % (', '.join(sorted(drawn)), ', '.join(imgs)))
    say(bool(take.get('usable')) and not take.get('failures'), 'the late sound was decided: a take that can be used',
        '%s; findings: %s' % (dec.get('why') or dec.get('reason'), take.get('findings')))
    files = take.get('files') or {}
    same = [k for k, v in files.items() if (Path(take.get('gen', '')) / k).is_file() and hashlib.sha256((Path(take['gen']) / k).read_bytes()).hexdigest() == v]
    say('ambience.wav' in files and len(same) == len(files), 'the files the program wrote in the sandbox are the ones the check sealed', ', '.join(sorted(files)))
    chk = rj(take.get('check', ''), {}) or {}
    kinds_ = [k for t in ((chk.get('events') or {}).get('tracks') or {}).values() for k in t.get('kinds', {}).values()]
    pic = rj(run / 'soundlane' / 'in' / 'picture.json', {}) or {}
    summary = ((chk.get('events') or {}).get('kinds') or {}).values()
    covered = (sum(k.get('events', 0) for k in summary) == (pic.get('events') or {}).get('count')
               and all(k.get('tracks') for k in summary))
    say(bool(chk.get('ok')) and (chk.get('sum') or {}).get('ok') and (chk.get('format') or {}).get('samples') == pic.get('pairs')
        and covered and bool(kinds_) and all(k.get('matched') == k.get('events') for k in kinds_),
        'the check, with the files read-only: the length of the picture, the sum is the mix, every event has its onset',
        '%s pairs, %s LUFS, %s tracks, events %s' % ((chk.get('format') or {}).get('samples'), (chk.get('mix') or {}).get('lufs'),
                                                   (chk.get('counts') or {}).get('tracks'), [(k.get('matched'), k.get('events')) for k in kinds_]))

# the event file
evfile = records.film_of(run) / 'events.jsonl'
lines = text(evfile).splitlines()
evs, broken = [], 0
for ln in lines:
    try:
        evs.append(json.loads(ln))
    except ValueError:
        broken += 1
count = collections.Counter(e.get('ev') for e in evs)
say(evfile.exists() and not broken and all(count[k] for k in ('out', 'start', 'end', 'stage')), 'the event file has whole lines of every kind a scene writes',
    '%d lines: %s' % (len(evs), ', '.join('%s %d' % kv for kv in sorted(count.items(), key=lambda kv: str(kv[0])))))
ended = {e.get('task') for e in evs if e.get('ev') == 'end'}
missing = [d.get('name') for d in done if d.get('name') not in ended]
say(not missing, 'every task record has its end event', ', '.join(map(str, missing[:8])))
st = [(e.get('stage'), e.get('what')) for e in evs if e.get('ev') == 'stage']
say(all((s, 'start') in st and (s, 'end') in st for s in need) and (mode != 'waiting' or HOLD or ('4-shots', 'stopped') in st),
    'every stage has its start and its end in the event file' + (', and 4-shots its stop' if mode == 'waiting' and not HOLD else ''), '%d stage events' % len(st))

# one long take with a go-ahead before the farm (config farm_hold; take.py)
if HOLD:
    con = rj(run / 'hand' / 'contracts.json', {}) or {}
    shots = con.get('shots') or []
    long = [s for s in shots if s.get('frames', 0) >= ((con.get('take') or {}).get('from') or 10 ** 9)]
    say(bool(long), 'the handed contract has a long take', '; '.join('%s %s frames' % (s.get('id'), s.get('frames')) for s in shots) + '; take %s' % con.get('take'))
    fx = rj(run / 'stage' / '5b-look.json', {}) or {}
    ask = rj(run / 'farm_hold.json', {}) or {}
    for s in long:
        f = (fx.get('shots') or {}).get(s['id']) or {}
        ck = Path(f.get('dir') or '/nowhere') / 'check'
        chk, reel = rj(ck / 'check.json', {}) or {}, rj(ck / 'reel.json', {}) or {}
        t = chk.get('take') or {}
        say(len(t.get('timed') or []) == 3 and t.get('frames') == s['frames'] and len(t.get('grid') or []) >= 5,
            'the lock of %s proved the take along its length and timed three frames' % s['id'],
            'grid %s, timed %s, mean %s s' % (t.get('grid'), [(x.get('frame'), x.get('seconds')) for x in t.get('timed') or []], t.get('mean_s')))
        say(reel.get('length') == s['frames'] and (reel.get('film') or {}).get('frames') == s['frames'] and (ck / 'reel.mp4').is_file(),
            'the lock of %s has the reel of the whole shot' % s['id'],
            'every %s, %d frames of %s, %s, %s samples, %s s a frame' % (reel.get('every'), len(reel.get('frames') or []), reel.get('length'),
                                                                    reel.get('size'), reel.get('samples'), reel.get('seconds_per_frame')))
        say((run / 'dailies' / ('reel_%s.mp4' % s['id'])).is_file(), 'the reel of %s is in dailies/' % s['id'])
    if mode == 'waiting':
        m = marker or {}
        say(m.get('kind') == 'FarmHold' and bool(m.get('selection')) and len(m.get('resume') or []) == 2 and 'redo.py' in (m.get('resume') or ['', ''])[1],
            'the marker is the go-ahead gate: its kind, the selection it is for, and exactly two ways on', ' | '.join(x[:70] for x in m.get('resume') or []))
        say(ask.get('go') is None and ask.get('for') == m.get('selection'), 'farm_hold.json holds the question, not yet answered', 'gpu_hours %s' % ask.get('gpu_hours'))
        say(not (run / 'farm' / 'open').exists() and not (run / 'farm_forecast.json').exists() and '6-farm' not in stages,
            'no farm is open and no forecast was written while the scene waits for its go-ahead')
    else:
        say(bool(ask.get('go')) and ask.get('for') == (prev or {}).get('selection'), 'the go-ahead was given for the selection that was shown',
            'waited %s s' % ask.get('waited_s'))
        plan = rj(run / 'farm' / 'plan.json', {}) or {}
        say([g.get('frames') for g in plan.get('groups', [])] == [s['frames'] for s in shots], 'the farm plan has every frame of the take',
            '; '.join('%s %s frames, %.2f s expected' % (g.get('sid'), g.get('frames'), g.get('expect_s') or 0) for g in plan.get('groups', [])))

# the supply: a stand-in cluster only
ledger = rj(pool / 'supply.dry.json')
say(isinstance(ledger, list) and not (pool / 'supply.json').exists(), 'the supply kept its dry ledger only: nothing went to Slurm',
    '%d orders to the stand-in' % len(ledger or []))

rep = pool.parent / 'report.json'
allrep = rj(rep, {}) or {}
allrep[mode] = dict(at=time.strftime('%F %T'), passed=sum(c['ok'] for c in checks), failed=[c for c in checks if not c['ok']], checks=checks)
rep.write_text(json.dumps(allrep, indent=1))
print('%s: %d checks, %d failed' % (mode, len(checks), sum(not c['ok'] for c in checks)))
sys.exit(1 if any(not c['ok'] for c in checks) else 0)
