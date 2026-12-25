#!/usr/bin/env python3
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The proof run of a scene whose motion comes from data: everything that can be checked without a person, in one
CPU task, written to RUN/proof/.

    python3 drivers/proofrun.py RUN [--out DIR] [--shot S1 ...] [--no-program] [--no-picture] [--no-telemetry] [--burst N]
                        [--minutes M] [--no-box]
    python3 drivers/proofrun.py RUN --collect  copy the report of the task a scene started itself (config `proof`)
    tools/job.sh tools/proofrun_job.sh RUN [...]     the same as a job (do not run it on a login node)

RUN is a finished run (farm frames and a film) or a run whose shots are locked. What is made (kit/proofs.py `all`):
  PROOF.md, proof.json, proof/*.png   which bytes were read and whether they are the ones the run pinned; what the
                                      locks said about the data; the program run twice; the step rates and what
                                      the program declares about itself (PROOF in simulate.py); the ranges the
                                      contract states (`proof.ranges`); the picture of each shot against the data
  telemetry_<SHOT>/telemetry.mp4      the telemetry film of each shot, and beside.mp4: the run's film with the
  telemetry_<SHOT>/beside.mp4         panel under it and the film's sound (where the run has a film)
  track_<SHOT>.json, proof.log        where the data puts the regions of the frame; what the task printed
A shot without rendered frames that follow each other (a locked run) gets a burst of `--burst` frames rendered for
the picture check, small and on the CPU; --burst 0 leaves the picture check out there.

The program of a run was written by a session, so it runs in the sandbox every task runs in (box.sh): the run is
shown read-only. --no-box runs it as it is (tests; a machine without the sandbox).

Inside a scene the same task is an option, off by default (config `proof`): begin() hands it to the nodes when the
farm's frames are admitted, beside the film stage, because nodes take no task of a run that has ended; the task
does its work, waits for the film itself and then puts the telemetry beside it. Nothing waits for it and nothing
fails because of it: collect() copies the report to RUN/proof when the task has published it, and only then: an
answer of another attempt, to another contract or of other data is `invalid` and is set aside. Otherwise
RUN/proof/state.json says `late` (`proofrun.py RUN --collect` reads it later) or `not started` (the scene ended
with the task in the queue: the operator's command makes the report).

Config (the run's config.json):
    proof       false (default) or true. false: no task, no file, and this package's card in no prompt (the list of
                cards and `must_cards` alike), except in a scene led by data, where the card is listed; the optional
                field of the contract is kept as written. true: proof.md is listed where cards are listed, and a
                scene whose contract has the block `data` gets the task.
    proof_min   minutes the task may take in all (default 60); it waits for the film for at most half of them
Contract (optional field `proof`; kept only where it is written):
    {"ranges": [{"channel": "body", "index": 2, "of": "acceleration", "measure": "rms", "between": [1, 6], "unit": "m/s2"}],
     "telemetry": {"channels": ["body[2]", "speed"], "gauges": ["lever"], "events": ["contact"], "window": 8,
                   "title": "...", "place": "under"}}
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import runnames

HERE = Path(__file__).resolve().parent.parent
TASK = 'proof_scene'
KEEP = ('PROOF.md', 'proof.json', 'done.json', 'proof.log')
PY = runnames.SANDBOX_PY
RANGE_KEYS = ('channel', 'index', 'of', 'measure', 'band', 'between', 'min', 'max', 'unit', 'what')
PANEL_KEYS = ('channels', 'gauges', 'events', 'window', 'title', 'place')


def on(cfg):
    return bool((cfg or {}).get('proof', False))


from fileio import read_json_none as _read


def _write(path, obj):
    tmp = Path(str(path) + '.tmp%d' % os.getpid())
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=True) + '\n')
    os.replace(tmp, path)


def _kit(cfg=None):
    return Path((cfg or {}).get('kit') or HERE / 'kit')


def _proofs(cfg=None):
    """kit/proofs.py as a module (numpy only at import): the one place that knows where a shot's files are."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('c2v_kit_proofs', _kit(cfg) / 'proofs.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- the two small hooks of the scheduler's texts
def card_on(name, cfg, led=False, kit=None):
    """Is this card of kit/cards listed to the sessions? Every card is, but proof.md: it is listed in a scene
    that asked for the proof (config `proof`) and in every scene whose motion comes from data (`led`: the data
    lane's own switch, which the scheduler passes), so that every other scene's prompts are what they were. A
    switch decides, not the contract: a prompt must read the same at the first start and at every later one. The
    same rule holds for the list of cards every session must read (config `must_cards`). `kit`: the kit of the run."""
    if name != 'proof.md' or on(cfg) or bool(led):
        return True
    stock = HERE / 'kit' / 'cards' / name                  # a kit of an experiment may hold a card of this name that is not this package's: it stays listed
    other = Path(kit) / 'cards' / name if kit else stock
    try:
        return other.is_file() and stock.is_file() and other.read_bytes() != stock.read_bytes()
    except OSError:
        return False


def contract(raw, con):
    """Keep the optional field `proof` of a contract a lead wrote in the contract the scheduler hands on, in one
    form: the ranges a scene states for its data, and what its telemetry panel shows. Returns con."""
    p = raw.get('proof') if isinstance(raw, dict) else None
    if not isinstance(p, dict):
        return con
    out = {}
    rows = [{k: r[k] for k in RANGE_KEYS if k in r} for r in p.get('ranges') or [] if isinstance(r, dict) and isinstance(r.get('channel'), str)]
    if rows:
        out['ranges'] = rows
    tel = p.get('telemetry')
    if isinstance(tel, dict):
        keep = {k: tel[k] for k in PANEL_KEYS if tel.get(k) not in (None, '', [])}
        for k in ('channels', 'gauges', 'events'):
            if k in keep:
                keep[k] = [str(x) for x in (keep[k] if isinstance(keep[k], list) else [keep[k]])]
        if keep:
            out['telemetry'] = keep
    if out:
        con['proof'] = out
    return con


# ---------------------------------------------------------------- what the task reads
def plan(run, cfg=None, only=None, parts=None, burst=48, wait_s=0):
    """Find what a proof of this run reads. Returns (spec, mounts): the list kit/proofs.py `all` works from, with
    every path counted from the task's work folder, and the folders that are shown there read-only
    ([(folder, name in the work folder)]). parts: {"program": bool, "picture": bool, "telemetry": bool}."""
    run = Path(run).resolve()
    proofs = _proofs(cfg)
    con_path = run / 'hand' / 'contracts.json'
    con = _read(con_path) or {}
    mounts, names = [], {}

    def see(folder, name):
        """The name a folder has in the work folder (the same folder is shown once)."""
        key = str(Path(folder).resolve())
        if key not in names:
            names[key] = name
            mounts.append((key, name))
        return names[key]

    def inside(path, folder, name):
        return '%s/%s' % (see(folder, name), os.path.relpath(str(path), str(folder)))
    spec = dict(run=run.name, contract='contracts.json', fps=float(con.get('fps') or 24), shots=[], burst=int(burst),
                **{k: bool(v) for k, v in (parts or {}).items()})
    first = None
    marked = any(isinstance(s, dict) and s.get('data') for s in con.get('shots') or [])      # no mark anywhere: every shot is led
    for s in con.get('shots') or []:
        sid = str(s.get('id'))
        if only and sid.upper() not in [x.upper() for x in only]:
            continue
        try:
            loc = proofs.locate(run, sid)
        except (ValueError, OSError) as e:
            spec['shots'].append(dict(id=sid, frames=int(s.get('frames') or 0), note=str(e)[:200]))
            continue
        row = dict(id=sid, frames=int(loc['frames'] or s.get('frames') or 0), frames_before=int(loc['frames_before']), film_start=int(loc['film_start']),
                   kind=loc['kind'], note=loc['note'], led=bool(s.get('data')) if marked else True)
        if loc['blend']:
            row['blend'] = inside(loc['blend'], Path(loc['blend']).parent, 'shot_' + sid)
        if loc['lock']:
            row['check'] = inside(Path(loc['lock']) / 'check' / 'check.json', loc['lock'], 'lock_' + sid)
        pics = loc['pictures']
        if pics and loc['kind'] == 'farm':
            row['farm_source'] = loc['farm_source']
            base = (int(Path(next(iter(pics.values()))).stem) // 1000) * 1000
            row['pictures'] = dict(pattern=see(run / 'farm' / 'out', 'frames') + '/%04d.png', offset=base, frames=sorted(pics))
        elif pics:
            row['pictures'] = {str(f): inside(p, Path(p).parents[1], 'pictures_' + sid) for f, p in sorted(pics.items())}
        if first is None and loc['data']:
            first = loc
        spec['shots'].append(row)
    if first:
        folder = Path(first['data']).parent
        spec['data'] = inside(first['data'], folder, 'data_from')
        if first['program']:
            spec['program'] = inside(first['program'], folder, 'data_from')
            import simlane
            pack = simlane.program_ref(run)
            if pack:
                spec['program_ref'] = see(pack, 'ref')
    spec['pinned'] = proofs.pinned(run)
    ref = Path(cfg['ref']) if (cfg or {}).get('ref') else run / 'ref'          # a reference pack with a measured film: its character goes beside the run's
    if (ref / 'clip' / 'measure').is_dir() and list((ref / 'clip' / 'measure').glob('shift_*.npy')):
        spec['reference'] = see(ref / 'clip' / 'measure', 'reference')
    film = next((p for p in (run / 'film' / 'film_1080.mp4', run / 'film' / 'film_4k.mp4') if p.is_file()), None)
    groups = (_read(run / 'farm' / 'plan.json') or {}).get('groups') or []
    if any(isinstance(g, dict) and g.get('pick') for g in groups):
        # a farm that rendered chosen frames only (config farm_frames): its film is those frames, not the shots frame by frame
        spec['film_note'] = 'the farm rendered chosen frames only, so the film is not the shots frame by frame: the telemetry is not put beside it'
    elif film is not None or wait_s:
        spec['film'] = see(run / 'film', 'film') + '/' + (film.name if film is not None else 'film_1080.mp4')
        if wait_s:                                         # the film is being made beside the task: its stage record says when it is whole
            spec.update(film_ready=see(run / 'stage', 'stage') + '/7-film.json', film_wait_s=int(wait_s))
    spec['mounts'] = [list(m) for m in mounts]             # kept with the list: a second start of the scene hands out the same task
    return spec, mounts


def command():
    return 'cd ~/work && mkdir -p out && %s ~/kit/proofs.py all SPEC.json out > out/proof.log 2>&1' % PY


def retire(out):
    """Take away what an earlier proof published in this folder: the names gather() copies and no other file. A
    run of fewer parts must not stand beside the films and plots of an older, wider one."""
    out = Path(out)
    for p in sorted(out.iterdir()) if out.is_dir() else []:
        if p.is_file() and (p.name in KEEP or p.name.startswith('track_')):
            p.unlink()
        elif p.is_dir() and not p.is_symlink() and (p.name == 'proof' or p.name.startswith('telemetry_')):
            for q in sorted(p.iterdir()):
                if q.is_file() and q.suffix in ('.png', '.mp4'):
                    q.unlink()
            try:
                p.rmdir()
            except OSError:
                pass


def gather(src, out):
    """Copy what a proof task left (its folder `out`) to the place an operator reads. Returns the report's summary
    (done.json), or None when the task has not finished."""
    src, out = Path(src), Path(out)
    done = _read(src / 'done.json')
    if not isinstance(done, dict):
        return None
    out.mkdir(parents=True, exist_ok=True)
    retire(out)
    for p in sorted(src.iterdir()):
        if p.is_file() and (p.name in KEEP or p.name.startswith('track_')):
            shutil.copyfile(p, out / p.name)
        elif p.is_dir() and (p.name == 'proof' or p.name.startswith('telemetry_')):
            (out / p.name).mkdir(exist_ok=True)
            for q in sorted(p.iterdir()):
                if q.is_file() and q.suffix in ('.png', '.mp4') and not q.name[:1].isdigit() or p.name == 'proof' and q.suffix == '.png':
                    shutil.copyfile(q, out / p.name / q.name)
    return done


# ---------------------------------------------------------------- inside a scene (config `proof`)
def begin(run, farm, contract, cfg, task=None, log=print):
    """When the farm's frames are admitted: hand out the one CPU task. Returns its name, or None when the proof is
    off, the scene has no data, or the task could not be handed out. Never waits."""
    try:
        if not on(cfg):
            return None
        import lib
        run = Path(run)
        con = _read(contract) or {}
        if not isinstance(con.get('data'), dict):
            log('proof run: the contract has no block `data`: nothing to prove, no task')
            return None
        minutes = float((cfg or {}).get('proof_min', 60))
        (run / 'film').mkdir(exist_ok=True)                # shown to the task before the film stage has made it
        old = _read(run / 'proof' / 'SPEC.json')
        if (run / 'tasks' / (TASK + '.json')).exists() and isinstance(old, dict) and old.get('mounts') is not None:
            spec, mounts = old, [tuple(m) for m in old['mounts']]       # the scene was started again: the same task, not a new list
        else:
            if (run / 'proof').is_dir():                   # a report of frames from before a redo: set aside, RUN/proof speaks of this film
                (run / 'proof').rename(run / time.strftime('proof-before-%m%d-%H%M%S'))
            (run / 'proof').mkdir(exist_ok=True)
            spec, mounts = plan(run, cfg, wait_s=int(minutes * 30))
            _write(run / 'proof' / 'SPEC.json', spec)
        (task or lib.code_task)(TASK, [(run / 'proof' / 'SPEC.json', 'SPEC.json'), (Path(contract), 'contracts.json')], command(), ngpu=0,
                                minutes=minutes, ro=['%s:%s' % m for m in mounts], kit=_kit(cfg) if cfg.get('kit') else None)
        log('proof run: handed out (%d shot(s), %s)' % (len(spec['shots']), 'data found' if spec.get('data') else 'NO data folder found'))
        return TASK
    except Exception as e:
        log('proof run: not started:', repr(e)[:300])
        import deliver
        deliver.lack('proof', 'the proof that was asked for could not start', repr(e), where=Path(run) / 'film')
        return None


def collect(run, cfg, result=None, log=print):
    """Read the report when it is there (never waits). Returns what was noted (also in RUN/proof/state.json), or
    None when there is nothing to note (the proof is off or was never handed out)."""
    import deliver
    try:
        if not on(cfg):
            return None
        import lib
        run = Path(run)
        if result is None and not (run / 'tasks' / (TASK + '.json')).exists():
            return None
        if result is not None:
            return _note(run, Path(result), {}, log)
        return _collect_task(run, log)
    except deliver.RecordError:
        raise
    except Exception as e:
        log('proof run: not read:', repr(e)[:300])
        deliver.lack('proof', 'the proof that was asked for could not be read', repr(e), where=Path(run) / 'film')
        return None


def _collect_task(run, log=print):
    """Admit only the published generation, for the contract that is still in force."""
    import evidence
    import lib
    if getattr(lib.C, 'RUN', None) is None:                # the operator's command has no scheduler behind it: what the library
        lib.C.RUN, lib.C.T0 = Path(run), time.time()       # says of a refused answer goes to the run's own log, and is not an error
    d = run / 's' / TASK
    finished = _read(run / 'q/done' / (TASK + '.json'))
    if finished is None:
        queued = (run / 'q/todo' / ('c_' + TASK + '.json')).exists()
        state = 'not started' if queued and (run / 'stop.flag').exists() else 'late'
        note = dict(task=TASK, state=state, where=str(d / 'work/out'))
        if state == 'not started':                         # the scene ended with the task still in the queue: no worker will take it
            note['how'] = 'python3 drivers/proofrun.py %s    (the operator\'s command, on the finished run)' % run
    else:
        try:
            src = evidence.admit(d, lambda out: out)
            if src is None:
                raise ValueError('no admitted proof generation')
            seed = d / 'inputs/SPEC.json'
            spec = run / 'proof/SPEC.json'
            key, _ = lib.question('', 'code', [(spec if spec.exists() else seed, 'SPEC.json'),
                                               (run / 'hand/contracts.json', 'contracts.json')])
            if key != (d / '.made').read_text():
                raise lib.QuestionChanged('session inputs changed: ' + TASK)
            if not (src / 'PROOF.md').is_file() or not (src / 'proof.json').is_file():
                raise ValueError('incomplete proof report')
            done, report = _read(src / 'done.json'), _read(src / 'proof.json')
            if not isinstance(done, dict) or not isinstance(report, dict) or any(
                    k not in done or done[k] != report.get(k) for k in ('ok', 'tests', 'failed')):
                raise ValueError('proof report and completion summary disagree')
            planned = _read(seed) or {}
            if planned.get('data'):
                # The question names read-only mounts. Their contents may since have changed.
                proofs = _proofs(_read(run / 'config.json'))
                if proofs.pinned(run) != planned.get('pinned'):
                    raise lib.QuestionChanged('the chosen data changed')
                roots = {name: Path(path) for path, name in planned['mounts']}
                def source(key):
                    if not planned.get(key):
                        return None
                    name, rel = planned[key].split('/', 1)
                    return roots[name] / rel
                if proofs.bytes_used(source('data'), source('program'), tuple((planned.get('pinned') or {}).get('map') or ())) != done.get('bytes'):
                    raise lib.QuestionChanged('the data or program changed since the proof ran')
            return _note(run, src, finished, log)
        except (lib.QuestionChanged, ValueError, OSError, KeyError, TypeError) as exc:
            note = dict(task=TASK, state='invalid', ok=False, error=repr(exc)[:300])
            if (run / 'proof/PROOF.md').exists():
                (run / 'proof').rename(run / ('proof-before-%d' % time.time_ns()))
    (run / 'proof').mkdir(exist_ok=True)
    _write(run / 'proof/state.json', note)
    import deliver
    deliver.lack('proof', 'the proof that was asked for is not there', note['state'], where=run / 'film')
    log('proof run:', note['state'], note.get('error', ''))
    return note


def said(done):
    """What the scene's last line says of a proof that was read: (the sentence, its reason), or (None, None) for a
    proof that came out as expected. A test that was owed a verdict and got none (`open`: too few frames in its
    time, no picture to compare) was not observed, and that is no test that passed: the proof is then not taken
    as given, and the line names the tests."""
    if not done.get('ok'):
        return 'the proof that was asked for did not come out as expected', '; '.join(done.get('failed') or [])
    owed = done.get('open') or []
    if owed:
        return 'the proof that was asked for gave no verdict on %d of its %s tests' % (len(owed), done.get('tests')), '; '.join(str(x) for x in owed)
    return None, None


def _note(run, src, finished, log=print):
    done = gather(src, Path(run) / 'proof')
    note = dict(task=TASK, where=str(src))
    if done is not None:
        note.update(state='done', report=str(Path(run) / 'proof' / 'PROOF.md'), ok=done.get('ok'), tests=done.get('tests'), failed=done.get('failed'),
                    open=done.get('open') or [],
                    seconds=done.get('seconds'), bytes=done.get('bytes'))
    elif finished is None:
        note.update(state='late')                          # still running (it waits for the film): `proofrun.py RUN --collect` reads it later
    else:
        note.update(state='no report', rc=(finished or {}).get('rc'))
    (Path(run) / 'proof').mkdir(exist_ok=True)
    _write(Path(run) / 'proof' / 'state.json', note)
    import deliver                                  # the scene's last line says a proof that is not there or did not come out as expected
    what, why = ('the proof that was asked for is not there', note['state']) if note['state'] != 'done' else said(note)
    deliver.told('proof', what, why, where=Path(run) / 'film')
    log('proof run:', note['state'], *((('%s tests, not as expected: %s; no verdict where one was due: %s' % (
        note.get('tests'), '; '.join(note.get('failed') or []) or 'none', '; '.join(note.get('open') or []) or 'none')),)
                                       if note['state'] == 'done' else ()))
    return note


# ---------------------------------------------------------------- the operator's command
def stage_work(work, spec, mounts, contract, link=False):
    """The work folder of a proof task: the list, the contract, and with link=True the read-only folders as links
    (a run without the sandbox)."""
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    (work / 'out').mkdir(exist_ok=True)
    _write(work / 'SPEC.json', spec)
    if Path(contract).is_file():
        shutil.copyfile(contract, work / 'contracts.json')
    for folder, name in mounts if link else []:
        if not (work / name).exists():
            os.symlink(folder, work / name)


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog='proofrun.py', description='The proof run of a finished or locked run whose motion comes from data.')
    ap.add_argument('run')
    ap.add_argument('--out', help='where the report goes (default RUN/proof)')
    ap.add_argument('--shot', action='append', help='only this shot (may be given several times)')
    ap.add_argument('--no-program', action='store_true', help='leave out the runs and the tests of the program')
    ap.add_argument('--no-picture', action='store_true', help='leave out the picture against the data')
    ap.add_argument('--no-telemetry', action='store_true', help='leave out the telemetry film')
    ap.add_argument('--burst', type=int, default=48, help='frames rendered for the picture check of a shot without consecutive frames; 0: none')
    ap.add_argument('--minutes', type=float, default=60.0)
    ap.add_argument('--no-box', action='store_true', help='run outside the sandbox (tests; the program of the run is then trusted)')
    ap.add_argument('--collect', action='store_true', help='copy the report of the task the scene started itself')
    ap.add_argument('--other-release', action='store_true', help='prove the run with this install although it is not the release the run was made with; the report says so')
    o = ap.parse_args(argv)
    run = Path(o.run).resolve()
    if not (run / 'hand' / 'contracts.json').is_file():
        print('%s is not a run: it has no hand/contracts.json' % run)
        return 2
    other = None
    if (run / 'release.sha256').is_file():                 # a run is proven by the release it was made with, or the report says that it was not
        import release
        try:
            release.verify(run)
        except release.Mismatch as exc:
            if not o.other_release:
                print(exc)
                print('this install is not the release the run was made with: use that install, or say --other-release and the report will say so')
                return 2
            other = 'This proof was made by another release of the harness than the one the run was made with (%s).' % str(exc)[-160:]
    if o.collect:
        note = _collect_task(run)
        return 0 if note['state'] == 'done' else 1
    out = Path(o.out).resolve() if o.out else run / 'proof'
    cfg = _read(run / 'config.json') or {}
    spec, mounts = plan(run, cfg, only=o.shot, parts=dict(program_tests=not o.no_program, picture=not o.no_picture, telemetry=not o.no_telemetry),
                        burst=o.burst)
    if cfg.get('medium'):
        mounts.append((str(run / 'medium'), 'medium'))
    if other:
        spec['release_note'] = other
    if not spec.get('data'):
        print('proof run: no data folder was found in %s (no lock has out/data/channels.npz): the report will say so' % run)
    out.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix='.proof-', dir=out))
    work = scratch / 'work'
    stage_work(work, spec, mounts, run / 'hand' / 'contracts.json', link=o.no_box)
    t0, rc = time.time(), None
    try:
        if o.no_box:
            with open(work / 'out' / 'proof.log', 'w') as lf:
                rc = subprocess.run([sys.executable, str(_kit(cfg) / 'proofs.py'), 'all', 'SPEC.json', 'out'], cwd=str(work), timeout=o.minutes * 60,
                                    stdout=lf, stderr=subprocess.STDOUT).returncode
        else:
            for d in ('home', 'cache'):
                (scratch / 'box' / d).mkdir(parents=True, exist_ok=True)
            env = dict(os.environ, BOX_RO=' '.join('%s:%s' % m for m in mounts), CUDA_VISIBLE_DEVICES='-1')
            if cfg.get('kit'):
                env['BOX_KIT'] = str(cfg['kit'])
            rc = subprocess.run([str(c2vtree.find('box.sh')), str(work), str(scratch / 'box' / 'home'), str(scratch / 'box' / 'cache'), 'bash', '-c', command()],
                                env=env, timeout=o.minutes * 60).returncode
    except subprocess.TimeoutExpired:
        rc = 'none: stopped after %g minutes' % o.minutes
    done = gather(work / 'out', out)
    if done is None:
        print('proof run: no report (exit %s); see %s' % (rc, work / 'out' / 'proof.log'))
        return 1
    shutil.rmtree(scratch, ignore_errors=True)
    _write(out / 'state.json', dict(task='operator', state='done', report=str(out / 'PROOF.md'), ok=done.get('ok'), tests=done.get('tests'),
                                    failed=done.get('failed'), open=done.get('open') or [], seconds=round(time.time() - t0, 1), bytes=done.get('bytes')))
    if out == run / 'proof' and on(cfg):
        import deliver
        deliver.told('proof', *said(done), where=run / 'film')
    print('proof run: %s tests, not as expected: %s; no verdict where one was due: %s; %s' % (
        done.get('tests'), '; '.join(done.get('failed') or []) or 'none', '; '.join(done.get('open') or []) or 'none', out / 'PROOF.md'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
