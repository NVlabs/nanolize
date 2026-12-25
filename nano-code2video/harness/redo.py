# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Take a scene run back to the start of a stage, so that this stage and everything after it are made again.

    python3 redo.py RUN --from 4-shots|6-farm [--film FILMRUN] [--dry]
    ~/blender/4.5/python/bin/python3.11 redo.py RUN --from 5-fix --by NAME [--film FILMRUN] [--dry]
    python3 redo.py RUN --from 5-revise|6-farm [--film FILMRUN] [--dry]     a run that continues a delivered scene (config adopt)
    python3 redo.py RUN --from 7-film [--new-sound] [--dry]                 the film is cut again from the frames that are there

Why: on 2026-12-19 an account refused work while five scenes were in their shot stage; the stages went on without
their sessions and the scenes were rendered without shot work. The sets, the lighting and the cameras of the earlier
stages were sound, so only the later stages are made again.

Nothing is deleted. What the stages from `--from` on have left is moved into RUN/redo-<time>/: their stage files,
the journal, reports and folders of their sessions, the folders they wrote (round-2 modules, views, notes, reviews,
the pilots' looks at the shots, frames, film) and the flags that say the run has ended. The running records of the
run stay (the film's events.jsonl, RUN/reports/identical.json and controls.jsonl). `--from 4-shots` also puts the set
back as the look stage left it (RUN/set_r1). Afterwards the run looks like one whose scheduler stopped after the stage before: the nodes
of the pool start its scheduler again by themselves.

`--from 5-fix` keeps the election and the elected locks of a stopped team scene. It checks their receipts
and their inputs before taking anything back. The normal fix stage runs again, including its vote and any
further rounds. A shot with no findings still gets no fix. The later stages, including the farm hold, start
afresh. The person who asked for this and the locks checked are recorded in redo-*/decision.json.

`--from 7-film` renders nothing: the frames, reels and farm record stay. The proof task goes with the film
folder, the film's record and the end flags so that a new beside movie uses this cut. In a run whose sound is made after the picture (config sound "follow")
the sound's decision and the farm's first close are moved too and RUN/soundlane/again is left: the scheduler then
goes on with the sound's sessions where they are (one that handed in after the film had stopped waiting is measured
now, one that never ended is waited for), decides again and cuts the film with what it has. From that start the film
waits `sound_wait_min`, but never less than the sound's sessions and tasks may take by their own limits (soundlane.py,
wait_min). `--new-sound` moves the sound's sessions, tasks and state as well: new sessions make it from nothing.

--film FILMRUN   the film this scene belongs to: the scene's clock in the film starts again
--dry            say what would be moved, move nothing
A solo run (one session makes the whole scene) can be taken back to `--from 6-farm` only. A go-ahead that was given
before the farm (config farm_hold) goes away with the rest, and with `--from 4-shots` the reels that were shown:
the scene asks again before its next farm.
The run must have ended, failed or stopped to wait (RUN/blocked.json, see gate.py; the marker is moved with the
other end flags), or its scheduler must be gone (no heartbeat for a minute).
"""
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import release  # noqa: E402
import runnames  # noqa: E402
import records  # noqa: E402  (a redo is written into the film's record, which it never moves)
import gate  # noqa: E402  (a film that stopped to wait for this scene goes on with it)
import idle  # noqa: E402  (has the run ended: stopped, failed or waiting for a person)
import variant  # noqa: E402  (other views of the film are made from its farm and its film: they go where those go)

ORDER = list(runnames.STAGE_ORDER)
# pilots: what the advisory looks at each shot's locked version found (pilots.py keeps it under the name of the lock
# session, which the shot's new version gets again: left in place, the notes on the old pictures would go into the
# review of the new ones and the new version would not be looked at)
# closure, findings.json: what became of the findings of those looks (closure.py); the scene's last step is made again with the farm
# qcact: what the reading of the quality check kept (config qc_act): of the previews in qcact/, of the farm's frames in qcact/farm/
FOLDERS = {'4-shots': ['owner', 'live2', 'views2', 'notes', 'reviews', 'farm', 'film', 'pilots', 'closure', 'findings.json', 'qcact'],
           '5-fix': ['reviews', 'farm', 'film', 'closure', 'findings.json', 'qcact', 'qc'],
           '6-farm': ['farm', 'film', 'closure/end', 'qcact/farm'],
           # a run that continues a delivered scene (config adopt): its notes are its input and stay; the delivered frames
           # go away with the farm and are copied again from the delivered scene when the farm stage starts (revise.py)
           '5-revise': ['revise', 'revise.json', 'farm', 'film', 'pilots', 'qcact'],
           # the film alone: cut again from the frames that are there; with config sound "follow" its sound is decided again
           '7-film': ['film']}
FOLDERS['4-shots'].append('real/shots')             # realcheck.py: what the versions of the shots showed beside real photographs (the index and the set views' checks stay)
FOLDERS['4-shots'].append('photofloor')
FOLDERS['4-shots'].append('tiles')
FOLDERS['5-fix'] += ['photofloor', 'tiles']        # both read the fix too: a repeated fix is read again
# farm_hold.json: the go-ahead before the farm (config farm_hold, take.py) belongs to what was shown; after a redo it is asked again
FILES = ['farm_forecast.json', 'farm_need.json', 'stop.flag', 'failed.flag', 'blocked.json', 'report.json', 'farm_hold.json']
FARM_FILES = ('farm_forecast.json', 'farm_need.json', 'farm_hold.json')        # the farm's own (and its go-ahead): they stay when only the film is made again
SOUND_TASK = r'snd(f|fix|gen|chk|j\d)_'                      # the seats and code tasks of the late sound (soundlane.py)
# Running records of the whole run, kept in RUN/reports: which judge seats were not asked because their two pictures
# are the same picture, and what the control twins answered. They are not the product of a stage and stay where they
# are, like the film's events.jsonl; lib.judged takes a seat out of identical.json when it is asked after all.
RECORDS = ('identical.json', 'controls.jsonl')


from fileio import read_json_p as rj


def later(p, t):
    """Was this file written after the time t? A file system that keeps whole seconds cuts the time of a file, so
    there a file counts from the second of t on; the earlier margin of a full second before t took the last tasks
    and reports of a quick stage away with the stages that are made again."""
    try:
        m = p.stat().st_mtime
    except OSError:
        return False
    return m > t or (m == int(m) and m >= int(t))


def matches_lock(run, name, files):
    """Every input of this lock. A late reading of the plan can change just its notes at stage 5."""
    import lib
    attached = rj(run / 's' / ('lock_' + name) / 'attachments.json')
    actual = lib.question('', 'code', files)[1]
    if actual == attached:
        return True
    plan = run / 'plan'
    stages = (rj(plan / 'state.json') or {}).get('stages', {})
    key = 'out/PLANREVIEW.md'
    for row, stage in ((actual, '5-fix'), (attached, '4-shots')):
        v = (stages.get(stage) or {}).get('version')
        path = plan / ('PLANREVIEW.%s.md' % v)
        if not row or not v or not path.is_file() or row.pop(key, None) != release.file_id(path):
            return False
    return actual == attached


def check_election(run, who, sh):
    """Read the election as the farm would, before giving up even one later result."""
    import lib
    if not who.strip() or who.startswith('-'):
        sys.exit('--from 5-fix needs --by NAME')
    import sched as scene                       # this command too has RUN as its first argument
    if rj(run / 'hand/contracts.json') != rj(run / 'set/contracts.json'):
        sys.exit('the contract of the set changed')
    if scene.CFG['fix_min'] <= 0:
        sys.exit('fix_min leaves no time for a fix')
    lib.C.RUN, lib.C.CFG = run, scene.CFG
    shots = rj(run / 'hand/contracts.json')['shots']
    if not shots or set(sh['shots']) != {s['id'] for s in shots}:
        sys.exit('the election is for other shots')
    elected = {}
    for shot in shots:
        sid = shot['id']
        row = sh['shots'][sid]
        win = row['winner']
        if not re.fullmatch(r'[A-Z0-9]{1,4}', sid) or win not in {sid + c for c, _ in scene.CANDS} or not row.get('receipt'):
            sys.exit('no recorded election for ' + sid)
        # The fix author reads the set on disk. It must still be the set the winner locked.
        files = lib.files_of(run / 'set') + [(p, 'out/' + p.name) for p in scene.shot_modules(win, sid)]
        if not matches_lock(run, win, files):
            sys.exit('inputs of the elected lock changed for ' + sid)
        elected[sid] = dict(sh['locked'][sid][win], version=win, election=row['receipt'])
    hashes = scene.farm_inputs(shots, dict(shots=elected))
    return dict(stage='5-fix', by=who, at=time.time(), shots=elected, blend_sha256=hashes)


def fix_files(run, folders, restore, sh):
    """Keep the pilots' looks at the original candidates. Never reuse a look at last time's fix."""
    import pilots
    d = pilots.load(run)
    d['motion'] = {}
    d['flagged'] = [f for f in d['flagged'] if f['pilot'] != 'motion']
    for sid, row in sh['shots'].items():
        for p in (run / 'pilots' / sid).glob(sid + 'fix*'):
            folders.append(p.relative_to(run))
            d['looks'].pop(p.name, None)
        if pilots.chosen(run, sid):
            key = 'pilots/%s/chosen.json' % sid
            folders.append(key)
            restore[key] = dict(tag=row['winner'], at=sh['_end'])
            pilots.publish(d, sid, row['winner'])
    if (run / 'pilots.json').exists():
        folders.append('pilots.json')
        restore['pilots.json'] = dict(d, tally=pilots.tally_of(d), close_election=pilots.election_of(d))
    for pattern in ('dailies/6-*', 'real/shots/fix_*', 'real/shots/finish_*', 'reports/real.json'):
        folders.extend(p.relative_to(run) for p in run.glob(pattern))


def main():
    a = sys.argv[1:]
    if len(a) < 3 or '--from' not in a or a[a.index('--from') + 1] not in FOLDERS:
        sys.exit(__doc__)
    run, frm, dry = Path(a[0]).resolve(), a[a.index('--from') + 1], '--dry' in a
    only_film, new_sound = frm == '7-film', '--new-sound' in a
    film = Path(a[a.index('--film') + 1]).resolve() if '--film' in a else None
    if not (run / 'stage').is_dir() or not (run / 'q').is_dir():
        sys.exit('%s is not a run folder' % run)
    release.verify(run)
    if film:
        release.verify(film)
    cfg = rj(run / 'config.json', {}) or {}
    follow = cfg.get('sound', 'ambience') == 'follow' and not cfg.get('adopt')
    if new_sound and not (only_film and follow):
        sys.exit('--new-sound goes with --from 7-film in a run whose sound is made after the picture (config sound "follow")')
    if only_film and not (run / 'stage' / '6-farm.json').exists():
        sys.exit('stage 6-farm is not done: there are no frames to cut a film from (make the farm again with --from 6-farm)')
    if frm not in runnames.COMMON_RESTARTS and ('second' in (rj(run / 'sched.json') or {}) or (run / 'second.json').exists()):
        sys.exit('a second version can restart only its farm or cut')
    if cfg.get('mode') == 'solo' and frm not in runnames.COMMON_RESTARTS and not cfg.get('adopt'):
        sys.exit('a solo run has no stage %s' % frm)
    if bool(cfg.get('adopt')) != (frm == '5-revise') and frm not in runnames.COMMON_RESTARTS:
        sys.exit('a run that continues a delivered scene is made again from 5-revise or 6-farm; any other run has no stage 5-revise')
    hb = rj(run / 'lease' / 'hb', {}) or {}
    ended = idle.ended(run)
    if not ended and time.time() - float(hb.get('t') or 0) < 60:
        sys.exit('the scheduler of this run is alive (heartbeat %.0f s ago): stop the run first' % (time.time() - float(hb.get('t') or 0)))
    keep = [s for s in ORDER[:ORDER.index(frm)] if (run / 'stage' / (s + '.json')).exists()]
    if not keep:
        sys.exit('no stage before %s is done: nothing to go back to' % frm)
    last = rj(run / 'stage' / (keep[-1] + '.json'), {}) or {}
    t = float(last.get('_end') or 0)
    if not t:
        sys.exit('stage %s has no end time' % keep[-1])
    if frm == '4-shots' and not (run / 'set_r1').is_dir():
        sys.exit('no set_r1 folder: the set as the look stage left it is not there')
    if frm == '5-fix':
        if cfg.get('compose'):      # findings.json holds what compose measured on the set and the shots, with no copy from before the fix to go back to
            sys.exit('--from 5-fix is not for a scene with compose: its measurements share findings.json with the fix stage')
        if not ended or keep[-1] != '4-shots' or next((run / 'q/run').iterdir(), None):
            sys.exit('--from 5-fix needs a stopped run with a completed election and no running tasks')
        who = (a + [''])[a.index('--by') + 1] if '--by' in a else ''
        decision = check_election(run, who, last)
    stem = 'redo-' + time.strftime('%m%d-%H%M%S')
    dst, k = run / stem, 1
    while dst.exists():                              # a second redo within the same second: its own folder, listed after the first
        k += 1
        dst = run / ('%s-%d' % (stem, k))
    moves = []
    for s in ORDER[ORDER.index(frm):]:
        # reset_set replays the saved input on a restart. It belongs to the pass we are taking back.
        for n in (s + '.json', '.%s.start' % s, '.%s.input' % s):
            if (run / 'stage' / n).exists():
                moves.append((run / 'stage' / n, dst / 'stage' / n))
    names = []
    for p in sorted((run / 'tasks').glob('*.json')):          # the journal: one file per task, written when it was handed out
        born = (rj(p, {}) or {}).get('born')                  # the scheduler's own clock, like the end of the stage
        if only_film:  # proof_scene may have put this film and its sound beside the telemetry
            if p.stem == 'proof_scene' or (new_sound and re.match(SOUND_TASK, p.stem)):
                names.append(p.stem)
        elif born > t if isinstance(born, (int, float)) else later(p, t):
            names.append(p.stem)
    for n in names:
        moves.append((run / 'tasks' / (n + '.json'), dst / 'tasks' / (n + '.json')))
        if (run / 'q' / 'done' / (n + '.json')).exists():
            moves.append((run / 'q' / 'done' / (n + '.json'), dst / 'done' / (n + '.json')))
        if (run / 's' / n).is_dir():
            moves.append((run / 's' / n, dst / 's' / n))
    want = {pre + n + '.json' for n in names for pre in ('g_', 'c_')}
    for sub in ('todo', 'run'):
        try:
            for fn in os.listdir(run / 'q' / sub):
                if fn.partition('@')[0] in want:
                    moves.append((run / 'q' / sub / fn, dst / 'q' / sub / fn))
        except OSError:
            pass
    # the proof run's report (proofrun.py) speaks of this farm and this film: it goes away with them, and is not left standing while the next farm renders
    proof = rj(run / 'proof/state.json') or {}
    if (run / 'proof').is_dir() and ('proof_scene' in names or proof.get('task') in ('operator', 'proof_scene')):
        moves.append((run / 'proof', dst / 'proof'))
    import closure
    active = closure.mode(cfg) != 'off'
    folders = list(FOLDERS[frm])
    restore = {}
    if frm == '5-fix':
        fix_files(run, folders, restore, last)
    if cfg.get('compose') and frm == '4-shots':
        folders.append('compose/shots')
        snapshot = rj(run / 'compose/sets/before_shots.json')
        if snapshot:
            restore['findings.json'] = snapshot
    if cfg.get('compose') and frm == '5-revise':
        folders.extend(['compose/shots', 'findings.json'])
    if active and frm == '4-shots':
        folders.append('pilots.json')
        # Lead contract warnings predate the shot checks.
        notes = (rj(run / 'pilots.json') or {}).get('contract_notes')
        if notes:
            restore['pilots.json'] = dict(version=1, contract_notes=notes)
    if active and frm == '6-farm':
        snap = run / 'closure' / 'before_farm.json'
        if snap.exists():
            restore['findings.json'] = json.loads(snap.read_text())
            folders.append('findings.json')
        if (run / 'pilots.json').is_file():
            import pilots
            d = pilots.load(run)
            d['motion'] = {}
            d['flagged'] = [x for x in d['flagged'] if x['pilot'] != 'motion']
            d['tally'] = pilots.tally_of(d)
            restore['pilots.json'] = d
            folders.append('pilots.json')
    for n in folders:
        if (run / n).exists():
            moves.append((run / n, dst / n))
    if follow and only_film and not new_sound:
        # the picture stays and so do the sound's sessions and what they made: only the decision goes, and the close
        # of the farm that the film's wait was counted from (soundlane.py counts again from the scheduler's next start)
        for n in ('decision.json', 'closed'):
            if (run / 'soundlane' / n).exists():
                moves.append((run / 'soundlane' / n, dst / 'soundlane' / n))
        for p in sorted((run / 'soundlane').glob('panel*.json')):     # what judges said of the old decision goes with it; their seats stay
            moves.append((p, dst / 'soundlane' / p.name))
    elif follow:
        # the sound made after the picture (soundlane.py) goes with the picture it was made for: its state, what it
        # published, and a seat of it that was made but not yet handed out (it is in no journal)
        for n in ('soundlane', 'sound'):
            if (run / n).exists():
                moves.append((run / n, dst / n))
        for p in sorted((run / 's').glob('snd*_*')):
            if p.name not in names and re.match(SOUND_TASK, p.name):
                moves.append((p, dst / 's' / p.name))
    moves += variant.taken_back(run, dst)           # other views made from this farm and film (variant.py) go with them
    # A print or a check that moves with its task cannot remain a decision of the new farm.
    # Keep the director's earlier answers and people already checked during a retained revision.
    for n in ('record.json', 'kept.json', 'LICENCES.json'):
        if (run / 'lanes' / n).exists():
            moves.append((run / 'lanes' / n, dst / 'lanes' / n))
    if frm == '4-shots':
        # The owner clock can expire after a session was made but before it was queued.
        for p in sorted((run / 's').glob('*')):
            if p.name not in names and re.fullmatch(r'owner.*|(?:ckf?|lock)_S[0-9]+[abc]owner[0-9]+', p.name):
                moves.append((p, dst / 's' / p.name))
    if frm in ('4-shots', '5-fix'):
        # A stop between new_session and submit leaves immutable inputs but no task in the journal.
        moved = {src for src, _ in moves}
        for marker in sorted((run / 's').glob('*/.made')):
            d = marker.parent
            if d not in moved and not (run / 'tasks' / (d.name + '.json')).exists() and later(marker, t):
                moves.append((d, dst / 's' / d.name))
    if frm == '4-shots':
        moves.append((run / 'set', dst / 'set'))
        try:
            for p in sorted((run / 'reports').iterdir()):       # round-2 notes and layer notes of the stage that is made again
                if later(p, t) and p.name not in RECORDS:
                    moves.append((p, dst / 'reports' / p.name))
        except OSError:
            pass
    if not only_film and frm != '6-farm':            # the reels of long takes in dailies/ show versions that are made again (take.py)
        moves += [(p, dst / 'dailies' / p.name) for p in sorted((run / 'dailies').glob('reel_*.mp4'))]
    for n in FILES:
        if (run / n).exists() and not (only_film and n in FARM_FILES):
            moves.append((run / n, dst / n))
    print('%s: back to the end of stage %s (%s); %d tasks of later stages, %d things to move into %s%s' % (
        run.name, keep[-1], time.strftime('%H:%M:%S', time.localtime(t)), len(names), len(moves), dst.name, ' (dry run)' if dry else ''))
    kinds = {}
    for src, _ in moves:
        k = src.parent.name if src.parent != run else src.name
        kinds[k] = kinds.get(k, 0) + 1
    print('   ', ', '.join('%s %d' % kv for kv in sorted(kinds.items())))
    if dry:
        return
    if frm == '5-fix':
        from lib import write_json
        write_json(dst / 'decision.json', decision)
        records.manual(run, 'repeat the fix on the elected versions, see %s/decision.json' % dst.name, who=who)
    if gate.waiting(run):                            # the wait ends here: the marker goes with the other flags
        gate.wait_over(run, gate.waiting(run), by='redo')
    for src, d in moves:
        d.parent.mkdir(parents=True, exist_ok=True)
        if src != run / 'set' or src.exists():      # reset_set can stop between its two renames
            os.rename(src, d)
        if src == run / 'set':                      # a node may journal this set as soon as the end flags move
            shutil.copytree(run / 'set_r1', run / 'set')
            print('    set: put back from set_r1 (%d files)' % sum(1 for _ in (run / 'set').rglob('*')))
        if src.parent == run and src.name in restore:
            closure.write(src, restore[src.name])
        elif frm == '5-fix' and str(src.relative_to(run)) in restore:
            closure.write(src, restore[str(src.relative_to(run))])
    lanes = rj(dst / 'lanes/record.json') or {}
    if lanes and frm == '6-farm':
        asked = {s: a for s, a in lanes.get('design', {}).get('asked', {}).items() if a.get('name') not in names}
        checked = {s: a for s, a in lanes.get('people', {}).get('shots', {}).items() if a.get('revision')}
        if asked or checked:
            from lib import write_json
            write_json(run / 'lanes/record.json', dict(design=dict(asked=asked), people=dict(shots=checked)))
    was = rj(dst / 'blocked.json')
    if isinstance(was, dict):                       # the run waited: this redo is what lets it go on
        records.event(run, 'resume', stage=was.get('stage'), kind=was.get('kind'), by='redo')
    if only_film and follow:
        (run / 'soundlane').mkdir(exist_ok=True)
        (run / 'soundlane' / 'again').write_text(repr(time.time()))
        print('    sound: %s; the film waits for it from the scheduler\'s next start' % (
            'new sessions make it from nothing' if new_sound else 'its sessions and what they made stay, it is decided again'))
    if film:
        p = film / 'scene_clock.json'
        clock = rj(p, {}) or {}
        if run.name in clock:
            clock[run.name] = time.time()
            tmp = p.with_name('.scene_clock.redo')
            tmp.write_text(json.dumps(clock))
            os.replace(tmp, p)
            print('    film %s: the clock of %s starts again' % (film.name, run.name))
    for name in gate.release_waiters(run):
        print('    film %s had stopped to wait for this scene: its marker is moved too, a node of the pool starts its driver' % name)
    records.manual(run, 'redo from %s: %d tasks of later stages, %d things moved into %s%s' % (
        frm, len(names), len(moves), dst.name, '; the scene\'s clock in film %s starts again' % film.name if film else ''))
    print('    done: the run has no end flag now; a node of the pool starts its scheduler')


if __name__ == '__main__':
    main()
