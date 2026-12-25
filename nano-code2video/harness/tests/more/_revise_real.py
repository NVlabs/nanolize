# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The revise path on real delivered scenes, on a CPU. Not a test of the suite (its name begins with _): it needs
the delivered scene runs of a film, which _revise_real.sh shows read-only inside the sandbox.

    python _revise_real.py TREE SPEC OUT

SPEC, a JSON file:
    {"film": the folder that holds the delivered scene runs, "size": [w, h], "samples": n, "threads": n,
     "scenes": [{"run": name of a scene run, "notes": {shot: text}, "votes": {candidate or "*": [asked, fits]},
                 "expect": {shot: "revised" | "kept as delivered"}}]}

1. Every scene run under `film` is read as adopt.delivered() reads it; what each lacks is listed (OUT/survey.json).
2. For each scene of the spec: a reduced copy of the delivered run (its records as they are, with the paths of the
   place where it was made; its frames scaled to `size`; only the files a continuation reads), then a run that
   continues the copy with the notes of the spec: the scheduler of TREE with stand-in sessions, judges and farm
   (_scene.py), and every lock and finish carried out for real by Blender on the CPU at `size`
   (_revise_real_plug.py), as the core tests do.
Prints what it finds and one line `REAL {json}`; exit 0 when every scene came out as the spec expects."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

tree, spec_file, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3]).resolve()
here = Path(__file__).resolve().parent
sys.path.insert(0, str(tree))
import c2vtree  # noqa: E402
sys.path.insert(0, str(here))
import adopt  # noqa: E402
from _revise import rj, sha, tree_print  # noqa: E402

spec = json.loads(spec_file.read_text())
film = Path(spec['film'])
W, H = spec.get('size') or [256, 144]
FF = str(Path.home() / 'bin/ffmpeg')
out.mkdir(parents=True, exist_ok=True)
bad = []


def say(*a):
    print(*a, flush=True)


def want(ok, what):
    if not ok:
        bad.append(what)
        say('NOT AS EXPECTED:', what)
    return ok


# ---------------------------------------------------------------- 1. what the delivered runs of the film are like
def survey():
    rows = {}
    for p in sorted(film.iterdir()):
        if not (p / 'hand' / 'contracts.json').is_file() or not (p / 'farm' / 'plan.json').is_file():
            continue
        try:
            d = adopt.delivered(p)
        except adopt.Problem as e:
            rows[p.name] = dict(ok=False, why=str(e))
            continue
        cfg, dropped = adopt.config_for(p)
        first = rj(p / 'farm' / 'out' / '1001.json', {}) or {}
        rows[p.name] = dict(
            ok=True, final_stage=d['stage'], pinned=(p / 'release.sha256').exists(), receipt_keys=sorted(first),
            frame=adopt.png_size(p / 'farm' / 'out' / '1001.png'), plan_has_digests=all(g.get('sha256') for g in d['plan']['groups']),
            contract_keys=sorted(k for k in d['contract'] if k != 'shots'), config_not_taken=dropped,
            config_paths_gone=sorted(k for k in ('scene', 'ref') if cfg.get(k) and not Path(cfg[k]).exists()),
            shots=[dict(sid=r['sid'], version=r['version'], frames=r['frames'], look=r['look'], modules=len(adopt.shot_files(r['modules'], r['sid'])),
                        lock_report=bool(r['lock_dir'] and (Path(r['lock_dir']) / 'check' / 'check.json').is_file()), shutter=r['shutter'],
                        protect=r['protect'], timing=bool(r['timing'])) for r in d['shots']])
    (out / 'survey.json').write_text(json.dumps(rows, indent=1))
    for name, r in rows.items():
        say('survey', name, 'cannot be continued: ' + r['why'] if not r['ok'] else json.dumps(
            dict(shots=[(s['sid'], s['version'], s['frames'], s['look'], s['modules']) for s in r['shots']], pinned=r['pinned'],
                 receipt=r['receipt_keys'], digests=r['plan_has_digests'], final=r['final_stage'])))
    return rows


# ---------------------------------------------------------------- 2. a reduced copy, and the run that continues it
def reduced(src, dst):
    """The delivered run `src` as a small copy: the same records, byte for byte (they name the place where the run
    was made, which is not there in the sandbox: the copy is a delivered run that was moved), frames of W x H."""
    d = adopt.delivered(src)
    made = next((str(r['dir']).split('/s/')[0] for r in d['final']['shots'].values() if '/s/' in str(r.get('dir'))), None)
    was = str(Path(made).parent) if made else None                # the film's folder where it was made

    def moved(v):
        if isinstance(v, str) and was and v.startswith(was + '/'):
            return str(film) + v[len(was):]
        return [moved(x) for x in v] if isinstance(v, list) else v
    cfg = {k: moved(v) for k, v in rj(src / 'config.json').items()}
    for sub in ('hand', 'set', 'sound', 'stage'):
        (dst / sub).mkdir(parents=True)
        for p in sorted((src / sub).iterdir()) if (src / sub).is_dir() else []:
            if p.is_file():
                shutil.copyfile(p, dst / sub / p.name)
    for sub in ('hand', 'set'):                                   # the scene at the small size
        con = rj(dst / sub / 'contracts.json')
        con['resolution'] = [W, H]
        (dst / sub / 'contracts.json').write_text(json.dumps(con, indent=1))
    cfg['res'] = [W, H]
    (dst / 'config.json').write_text(json.dumps(cfg))
    for r in d['shots']:
        to = dst / 's' / r['version'] / 'work' / 'out'
        to.mkdir(parents=True)
        for p in adopt.shot_files(r['modules'], r['sid']):
            shutil.copyfile(p, to / p.name)
        rep = Path(r['lock_dir']) / 'check' / 'check.json' if r['lock_dir'] else None
        if rep and rep.is_file():
            to = dst / 's' / Path(r['lock_dir']).parents[1].name / 'work' / 'out' / 'check'
            to.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(rep, to / 'check.json')
    (dst / 'farm' / 'out').mkdir(parents=True)
    for n in ('plan.json', 'closed', 'open'):
        if (src / 'farm' / n).exists():
            shutil.copyfile(src / 'farm' / n, dst / 'farm' / n)
    t0 = time.time()
    for gi, g in enumerate(d['plan']['groups']):
        first = (gi + 1) * 1000 + 1
        subprocess.run([FF, '-v', 'error', '-nostdin', '-y', '-threads', '8', '-start_number', str(first), '-i', str(src / 'farm' / 'out' / '%04d.png'),
                        '-frames:v', str(g['frames']), '-vf', 'scale=%d:%d:flags=area' % (W, H), '-start_number', str(first),
                        str(dst / 'farm' / 'out' / '%04d.png')], check=True, timeout=1800)
        for f in range(first, first + g['frames']):
            shutil.copyfile(src / 'farm' / 'out' / ('%04d.json' % f), dst / 'farm' / 'out' / ('%04d.json' % f))     # the receipt of the older install, as it is
    say('reduced copy of', src.name, ': %d frames scaled in %.0f s; the run was made in %s' % (sum(g['frames'] for g in d['plan']['groups']), time.time() - t0, made))
    return cfg


def one(sc):
    name = sc['run']
    src, copy, run = film / name, out / (name + '-delivered'), out / (name + '-revised')
    res = dict(scene=name)
    reduced(src, copy)
    before = tree_print(copy)
    cfg, dropped = adopt.config_for(copy, dict(res=[W, H], farm_frames=None, fable=False))
    log = out / (name + '-real.jsonl')
    env = dict(os.environ, CASE='healthy', SIZE='%dx%d' % (W, H), PLUG=str(here / '_revise_real_plug.py'), CONFIG=json.dumps(cfg),
               REVISE_PLUG=json.dumps(dict(notes=sc['notes'], votes=sc.get('votes') or {})),
               REAL=json.dumps(dict(threads=spec.get('threads', 16), samples=spec.get('samples', 16), log=str(log))))
    env.pop('KILL', None)
    t0 = time.time()
    p = subprocess.run([sys.executable, '-Bu', str(here / '_scene.py'), str(tree), str(run)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, timeout=int(spec.get('timeout', 4200)))
    (out / (name + '.log')).write_text(p.stdout)
    res.update(rc=p.returncode, minutes=round((time.time() - t0) / 60, 1), config_not_taken=dropped)
    real = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
    res['real_tasks'] = [(r['task'], r['rc'], r['seconds']) for r in real]
    for r in real:
        if r['rc']:
            say('real task failed:', r['task'], r.get('tail', '')[-1500:])
    want(tree_print(copy) == before, name + ': the delivered copy was changed by the run that continues it')
    blocked = rj(run / 'blocked.json')
    if blocked:
        res['waits'] = dict(stage=blocked.get('stage'), reason=blocked.get('reason'))
    if not want(p.returncode == 0 and (run / 'stage' / '7-film.json').exists(), '%s: the scene did not reach its film (rc %s, %s): %s' % (
            name, p.returncode, res.get('waits'), p.stdout[-2500:])):
        return res
    rec, rev, plan = adopt.record(run), rj(run / 'revise.json'), rj(run / 'farm' / 'plan.json')
    states = {sid: e['state'] for sid, e in rev['shots'].items()}
    res.update(states=states, left=rec['left'], pinned=rec['pinned'],
               shots={sid: dict(why=e.get('why'), holds=e.get('holds'), may_change=e.get('may_change'), hints=e.get('hints'), finish=e.get('finish'),
                                delivered_rules_failed=(e.get('delivered') or {}).get('rules_failed'),
                                candidates=[(c['name'], c.get('result'), c.get('votes'), bool(c.get('close'))) for c in e.get('candidates') or []])
                      for sid, e in rev['shots'].items()})
    for sid, state in (sc.get('expect') or {}).items():
        want(states.get(sid) == state, '%s %s: %s, expected %s (%s)' % (name, sid, states.get(sid), state, rev['shots'].get(sid, {}).get('why')))
    for sid, state in states.items():
        if sid not in sc['notes']:
            want(state == 'kept as delivered', '%s %s has no note and is %s' % (name, sid, state))
    rendered = 0
    for gi, g in enumerate(plan['groups']):
        revised = states[g['sid']] == 'revised'
        want(bool(g.get('adopted')) != revised, '%s: the plan group of %s (adopted: %s) does not fit its state' % (name, g['sid'], bool(g.get('adopted'))))
        for f in adopt.frame_ids(gi, g['frames']):
            r = rj(run / 'farm' / 'out' / ('%04d.json' % f), {}) or {}
            ok = (run / 'farm' / 'out' / ('%04d.png' % f)).is_file() and adopt.png_size(run / 'farm' / 'out' / ('%04d.png' % f)) == [W, H]
            if not ok or bool(r.get('adopted_from')) == revised:
                want(False, '%s: frame %d is not what its shot (%s) calls for' % (name, f, 'revised' if revised else 'kept'))
                break
            if revised:
                rendered += 1
                want((run / 'farm' / 'delivered' / ('%04d.png' % f)).is_file() and sha(run / 'farm' / 'delivered' / ('%04d.png' % f)) == sha(copy / 'farm' / 'out' / ('%04d.png' % f)),
                     '%s: the delivered frame %d was not set aside as it was' % (name, f)) or None
            else:
                want(sha(run / 'farm' / 'out' / ('%04d.png' % f)) == sha(copy / 'farm' / 'out' / ('%04d.png' % f)), '%s: frame %d differs from the delivered one' % (name, f)) or None
    res['frames'] = dict(all=sum(g['frames'] for g in plan['groups']), rendered=rendered)
    want(adopt.check(run, log=lambda *a: say(name, *a)) == [], name + ': what was taken over no longer matches the adoption record')
    films = sorted(q.name for q in (run / 'film').glob('*.mp4')) if (run / 'film').is_dir() else []
    want(bool(films), name + ': no film file')
    res['film'] = films
    res['tasks'] = sorted(q.stem for q in (run / 'tasks').glob('*.json'))
    return res


rows = survey()
done = [one(sc) for sc in spec['scenes']]
say('REAL', json.dumps(dict(survey={k: (v['ok'], v.get('why')) for k, v in rows.items()}, scenes=done, bad=bad)))
(out / 'result.json').write_text(json.dumps(dict(scenes=done, bad=bad), indent=1))
sys.exit(1 if bad else 0)
