# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The quality check of a scene: the kit (kit/qc) looks at the farm's frames while the scene's film is made.

Advice only. begin() hands one CPU code task to the nodes and returns at once. collect() reads the report if it is
there, copies it to RUN/qc and notes it under `qc` in the record of stage 7-film (a report left from before a
redo is renamed RUN/qc-before-<time> when the new check is handed out). Neither waits and neither raises: a check that is late, lost or broken leaves one line in the log and the scene exactly as it was. What the
check finds is handed to nobody by this module; RUN/qc/sheet.jpg is for whoever looks at the scene next.

Config (the run's config.json):
    qc       true (default) or false. false: no task, no file, nothing in any record. The film stage reads the
             same key for its own check of the cut (film.py).
    qc_min   minutes the task may take on its node (default 30)
    qc_set   {threshold: value}: thresholds of kit/qc/qc.py for this run (see qc.DEFAULTS)
"""
import json
import os
import shutil
import time
from pathlib import Path

import runnames

TASK = 'qc_scene'
KEEP = ('.json', '.md', '.jpg')


def on(cfg):
    return bool((cfg or {}).get('qc', True))


from fileio import read_json_none as _read
from fileio import write_json_line as _write


def validate(cfg):
    """What mkrun.py and the scheduler's start refuse (ValueError) in the keys of the reading of the check (qcact.py),
    so that a key that is written wrongly neither runs as "off" nor waits for ever: a `qc_act` that is none of off,
    report, act; a bound that is not a finite number of 0 or more; a `qc_early_set` that is no object. A key that
    is absent keeps its default."""
    cfg = cfg or {}
    if cfg.get('qc_act', 'off') not in ('off', 'report', 'act'):
        raise ValueError('qc_act must be off, report or act, not %r' % (cfg.get('qc_act'),))
    for key in ('qc_wait_min', 'qc_early_wait_min', 'qc_margin', 'qc_judge', 'qc_again', 'qc_again_min'):
        v = cfg.get(key)
        if v is None:
            continue
        try:
            fine = not isinstance(v, bool) and isinstance(v, (int, float)) and v >= 0 and float(60 * v) < float('inf')
        except OverflowError:
            fine = False
        if not fine:
            raise ValueError('%s must be a finite number of 0 or more, not %r' % (key, v))
    if cfg.get('qc_early_set') is not None and not isinstance(cfg['qc_early_set'], dict):
        raise ValueError('qc_early_set must be an object {threshold: number}')


def command(cfg):
    """The task's command line, in the task's own folder (~/work: plan.json, contracts.json, frames/)."""
    sets = ''
    for k, v in sorted(((cfg or {}).get('qc_set') or {}).items()):
        if isinstance(v, (int, float)) and not isinstance(v, bool) and str(k).replace('_', '').isalnum():
            sets += ' --set %s=%r' % (k, float(v))
    return ('cd ~/work && mkdir -p out && %s ~/kit/qc/qc.py scene . out/qc --plan plan.json '
            '--frames frames --contracts contracts.json%s > out/qc.log 2>&1' % (runnames.SANDBOX_PY, sets))


def admitted(d, inspect):
    """Check the task, generation and nested report or frame files recorded by the publisher."""
    import evidence
    import lib
    changed = object()

    def checked(out):
        row = _read(d.parents[1] / 'q/done' / (d.name + '.json')) or {}
        if 'qc_files' in row and row['qc_files'] != lib.release.folder(out):
            return changed
        return inspect(out)

    answer = evidence.admit(d, checked)
    if answer is changed:
        raise lib.QuestionChanged('changed QC output: ' + d.name)
    return answer


def covers_farm(report, plan):
    """A short or malformed second scan is no evidence that an exchanged frame is clean."""
    if not isinstance(report, dict) or not isinstance(report.get('findings'), list):
        return False
    expected = sum(len(g.get('pick') or range(int(g['frames']))) for g in plan['groups'])
    rows = report['findings']
    if any(not isinstance(f, dict) or not f.get('kind') for f in rows):
        return False
    missing = {(f.get('measure') or {}).get('file') for f in rows if f['kind'] == 'missing_frame'}
    return (None not in missing and type(report.get('frames')) is int and report['frames'] + len(missing) == expected and
            report.get('review') == sum(f.get('severity') == 'review' for f in rows))


def _frame_manifest(farm, name):
    """Bind the receipts admitted just before begin. On replay the first pass saw the backups."""
    frames = []
    for i, g in enumerate(_read(farm / 'plan.json')['groups'], 1):
        for f in g.get('pick') or range(1, 1 + int(g['frames'])):
            filename = '%04d.json' % (1000 * i + f)
            row = _read(farm / 'out' / filename) or {}
            if name == TASK and row.get('qc_again'):
                row = _read(farm / 'qc-before' / filename) or {}
            frames.append((filename, row.get('sha256')))
    path = farm / (name + '_frames.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    _write(path, frames)
    return path


def begin(run, farm, contract, cfg, task=None, kit=None, log=print, name=TASK):
    """After the farm's frames are admitted: one CPU task reads them all. Returns the task's name, or None when
    the check is off, the kit has no quality check, or the task could not be handed out. name: another name for
    the task, when the frames are read a second time (config qc_act, qcact.py: after frames were rendered again)."""
    import lib
    try:
        if not on(cfg):
            return None
        kit = Path(kit or (cfg or {}).get('kit') or lib.KIT)
        if not (kit / 'qc' / 'qc.py').is_file():
            return None
        farm, run = Path(farm), Path(run)
        if name == TASK and (run / 'qc').is_dir() and not (run / 'tasks' / (TASK + '.json')).exists():
            # a report of frames that were rendered before a redo: set it aside, so that RUN/qc always speaks of farm/out
            (run / 'qc').rename(run / time.strftime('qc-before-%m%d-%H%M%S'))
        files = [(farm / 'plan.json', 'plan.json'), (Path(contract), 'contracts.json')]
        if (cfg or {}).get('qc_act') in ('report', 'act'):
            files.append((_frame_manifest(farm, name), 'frame_manifest.json'))
        (task or lib.code_task)(name, files, command(cfg), ngpu=0,
                                minutes=(cfg or {}).get('qc_min', 30), ro=['%s:frames' % (farm / 'out')])
        return name
    except Exception as e:
        if (cfg or {}).get('qc_act') in ('report', 'act') and isinstance(e, lib.QuestionChanged):
            raise
        log('quality check of the scene: not started:', repr(e)[:300])
        return None


def collect(run, cfg, result=None, log=print, task=TASK, more=None):
    """Read the report when it is there (never waits). Returns what was noted, or None when there is nothing to
    note (the check is off or was never handed out). task: the task whose report is read (the second look of
    qcact.py, when there was one); more: keys added to the note (what was done about the findings)."""
    try:
        if not on(cfg):
            return None
        import lib
        run = Path(run)
        if result is None and not more and not (run / 'tasks' / (TASK + '.json')).exists():
            return None
        src = Path(result) if result is not None else lib.C.S / task / 'work' / 'out' / 'qc'
        if more and result is None:
            rep = admitted(lib.C.S / task, lambda out: _read(out / 'qc' / 'qc.json'))
            if rep is not None and not covers_farm(rep, _read(run / 'farm' / 'plan.json')):
                rep = None
        else:
            rep = _read(src / 'qc.json')
        done = _read(lib.C.Q / 'done' / (task + '.json')) if result is None else {}
        look = _read(run / 'farm' / 'look.json') or {}       # config film_look: farm/out then holds the finished pictures (grain, weave)
        note = dict(task=task, pictures='finished with the film look %s; the farm\'s own are in farm/plain' % look.get('look_id')
                    if look.get('state') == 'applied' else 'the farm\'s own')
        if isinstance(rep, dict):
            out = run / 'qc'
            out.mkdir(exist_ok=True)
            for p in sorted(src.iterdir()):
                if p.is_file() and p.suffix in KEEP:
                    tmp = out / ('.%s.%d' % (p.name, os.getpid()))
                    shutil.copyfile(p, tmp)
                    os.replace(tmp, out / p.name)
            note.update(state='done', report=str(out / 'qc.json'), sheet=str(out / rep['sheet']) if rep.get('sheet') else None,
                        **{k: rep.get(k) for k in ('frames', 'shots', 'review', 'information', 'seconds')},
                        kinds={k: v.get('review', 0) for k, v in sorted((rep.get('counts') or {}).items()) if isinstance(v, dict) and v.get('review')})
        elif more and not (run / 'tasks' / (task + '.json')).exists():
            note.update(state='not started')
        elif done is None:
            note.update(state='late', where=str(src))          # still running or still queued: a later start of the scheduler reads it
        else:
            note.update(state='no report', rc=done.get('rc'), where=str(src))
        if more:
            note.update(more)
        stage = run / 'stage' / '7-film.json'
        rec = _read(stage)
        if isinstance(rec, dict) and rec.get('qc') != note:
            rec['qc'] = note
            _write(stage, rec)
        if note['state'] != 'late':
            (run / 'qc').mkdir(exist_ok=True)
            _write(run / 'qc' / 'scene.json', note)
        log('quality check of the scene:', note['state'], *((('%s to look at, sheet %s' % (note.get('review'), note.get('sheet'))),) if note['state'] == 'done' else ()))
        return note
    except Exception as e:
        if more and isinstance(e, lib.QuestionChanged):
            raise
        log('quality check of the scene: not read:', repr(e)[:300])
        return None
