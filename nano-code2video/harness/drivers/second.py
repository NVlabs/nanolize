# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Render another locked version of one shot in a new scene run. See docs/SECOND.md.

    ~/blender/4.5/python/bin/python3.11 drivers/second.py RUN NAME --version S1b --by NAME [--hold] [--no-auth]

The parent election stays in force everywhere except the named shot of the new run. Copy the
successful authors and locks needed to check that election again. A finish needs its own
pictures of the new selection, so the new run starts just after the fix stage.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # the install root: c2vtree.py and the folders it answers for
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import evidence
import homes
import idle
import lib
import lookfarm
import pilots
import records
import redo
import release
import simlane
import take
import variant
from lib import read_json, write_json


def marker(note):
    return dict(shot=note['shot'], versions=note['versions'], image_name=Path(note['parent']).name,
                decision=lib.fingerprint(note))


def check(run, tag, refused):
    """Check the decision before using any saved stage, even when the farm has closed."""
    note = read_json(run / 'second.json')
    if (not isinstance(tag, dict) or not isinstance(note, dict) or not note.get('by')
            or lib.fingerprint(note) != tag.get('decision') or tag != marker(note)):
        raise refused('missing or changed second version decision')
    for name, expected in note['inputs'].items():
        p = run / name
        if not p.exists() or (release.folder(p) if p.is_dir() else release.file_id(p)) != expected:
            raise refused('changed input of the second version: ' + name)


def choice(tag, sid, winner, eligible, final, refused):
    """Only the operator's choice can take the place of the winner. Keep every eligibility check."""
    if winner not in eligible or final.get('version') != tag['versions'].get(sid):
        raise refused('lost original winner or changed second version for ' + sid)
    return final['version'] if sid == tag['shot'] and not final.get('fixed') else winner


def select(scene, sid, version, election, original):
    """A losing author or a disputed fix. A vote can be overruled here. A failed lock cannot."""
    win = election['winner']
    fixed = version.startswith(sid + 'fix')
    if fixed:
        rnd, base = None, win
        if version == sid + 'fix':
            evidence.require(original.get('fix_votes'), 'no reviewed fix ' + version)
        else:
            row = next((r for r in original.get('closure_rounds', []) if r.get('version') == version), {})
            evidence.require(row.get('votes') and version == sid + 'fix' + str(row['round']), 'no reviewed fix ' + version)
            rnd, base = row['round'], row['base']
            evidence.require(re.fullmatch(sid + r'(?:[a-z]|fix[0-9]*)', base), 'invalid base of ' + version)
    else:
        candidates = [r['name'] for r in election['candidates'] if r['valid'] and not r.get('fallback')]
        evidence.require(version in candidates, 'no admitted candidate ' + version)
    new = scene.locked(version, sid)
    evidence.require(new['valid'], 'unverified lock ' + version)
    chk = new['check']
    f = dict(version=version, fixed=fixed, election=election['receipt'], dir=new['dir'], blend=new['blend'],
             **{k: chk.get(k) for k in ('timing', 'rules_failed', 'visible', 'moving')})
    if new.get('reel'):
        f['reel'] = new['reel']
    if fixed:
        # A later round must pass against its immediate predecessor as well as the elected lock.
        for name in dict.fromkeys((win, base)):
            previous = scene.locked(name, sid)
            evidence.require(previous['valid'], 'lost original lock ' + name)
            before = previous['check']
            added = scene.new_failures(before, chk)
            evidence.require(not added, 'newly failed rules in %s: %s' % (version, added))
            if any((before.get('dof') or {}).get(k) != (chk.get('dof') or {}).get(k) for k in ('use', 'fstop')):
                f['protect'] = ['aperture']
        if original['version'] in (base, version) and original.get('protect'):
            f['protect'] = original['protect']
        n = before['visible']['pieces_ge_64px']
        evidence.require(chk['visible']['pieces_ge_64px'] >= scene.CFG['fix_keep'] * n,
                         'too few visible pieces in ' + version)
        f.update(fix='by operator', fix_proof=new['proof'])
        if rnd:
            f['fix_round'] = rnd
    return f, chk['blend_sha256']


def copy_tree(src, dst, **kw):
    """A snapshot must not refer back to a work folder the parent can later move aside."""
    evidence.require(not src.is_symlink(), 'unexpected link: ' + str(src))
    shutil.copytree(src, dst, symlinks=True, **kw)
    for p in dst.rglob('*'):
        evidence.require(not p.is_symlink(), 'unexpected link: ' + str(p))


def task(scene, tmp, dest, name, sid):
    """Copy the published generation, its question and receipt. Only the task's directory moves."""
    run = scene.RUN
    part = Path('s') / name
    d = run / part
    end = evidence.read(run / 'q/done' / (name + '.json'))
    request = evidence.read(run / 'tasks' / (name + '.json'))
    evidence.require(evidence.admit(d), 'lost task ' + name)
    gen = end['generation']
    for n in ('PROMPT.md', '.made', 'attachments.json'):
        lib.copy_into(d / n, tmp / part / n)
    copy_tree(d / 'inputs', tmp / part / 'inputs')
    out = Path(gen) / 'out'
    if name.startswith('lock_'):
        copy_tree(d / out, tmp / part / out, ignore=shutil.ignore_patterns('*.blend1', 'build.log'))
    else:
        # Authors' own renders, logs and homes are not inputs to the farm.
        for p in scene.shot_modules(name, sid):
            lib.copy_into(p, tmp / part / out / p.name)
    (tmp / part / 'work').symlink_to(gen)
    write_json(tmp / 'tasks' / (name + '.json'), dict(request, dir=str(dest / part)))
    write_json(tmp / 'q/done' / (name + '.json'), end)
    return dict(question=end['question'], generation=gen, proof=end.get('proof_files'))


def snapshot(scene, tmp, dest, version, by):
    run = scene.RUN
    before = evidence.read(run / 'stage/5-fix.json')
    started = time.time()
    inputs = {}
    for n in ('hand', 'set', 'ref'):
        if n != 'ref' or (run / n).is_dir():
            copy_tree(run / n, tmp / n)
            inputs[n] = release.folder(tmp / n)
    files = ['stage/%s.json' % s for s in ('1-lead', '2-build', '3-look', '4-shots')]
    if scene.CFG['research'] or scene.CFG.get('ref'):
        files.append('stage/0-ref.json')
    if scene.CFG['data']:
        files.append('data/choice.json')
    if scene.CFG.get('sound') != 'follow' and (run / 'sound/ambience.wav').is_file():
        files.append('sound/ambience.wav')
    for n in files:
        lib.copy_into(run / n, tmp / n)
        inputs[n] = release.file_id(tmp / n)
    # take.plan reads the contract through C.RUN. Log any refusal on this copy, never on the parent.
    lib.C.RUN, lib.C.CFG, lib.C.T0 = tmp, scene.CFG, started
    contract = evidence.read(tmp / 'hand/contracts.json')
    evidence.require(contract == evidence.read(tmp / 'set/contracts.json'), 'set and hand disagree on the contract')
    shots = contract['shots']
    rows = evidence.read(tmp / 'stage/4-shots.json')['shots']
    match = re.fullmatch(r'([A-Z0-9]{1,4})(?:[a-z]|fix[0-9]*)', version)
    evidence.require(match and match[1] in rows, 'unknown shot version ' + version)
    sid = match[1]
    evidence.require(shots and set(rows) == set(before['shots']) == {s['id'] for s in shots}, 'shot list changed')
    for shot in shots:
        key = shot['id']
        allowed = {key + c for c, _ in scene.CANDS}
        evidence.require(re.fullmatch(r'[A-Z0-9]{1,4}', key) and rows[key].get('receipt') and
                         rows[key]['winner'] in allowed and re.fullmatch(key + r'(?:[a-z]|fix[0-9]*)', before['shots'][key]['version']) and
                         all(c['name'] in allowed for c in rows[key]['candidates']), 'invalid election for ' + key)
    hashes = scene.farm_inputs(shots, before)
    original = before['shots'][sid]
    chosen = dict(before['shots'])
    chosen[sid], hashes[sid] = select(scene, sid, version, rows[sid], original)
    take.check_replay(run, shots, dict(shots=chosen), scene.CFG)
    tasks, looks = {}, {}
    for key, f in chosen.items():
        names = {c['name'] for c in rows[key]['candidates'] if c['valid'] and not c.get('fallback')}
        for name in sorted(names | {f['version']}):
            lock = 'lock_' + name
            for n in (name, lock):
                tasks[n] = task(scene, tmp, dest, n, key)
                for file in ('tasks/%s.json' % n, 'q/done/%s.json' % n):
                    inputs[file] = release.file_id(tmp / file)
            if name == f['version']:
                files = lib.files_of(tmp / 'set') + [(p, 'out/' + p.name) for p in scene.shot_modules(name, key)]
                evidence.require(redo.matches_lock(run, name, files),
                                 'inputs of lock ' + name + ' differ from the current set or author')
        out = Path('s') / ('lock_' + f['version']) / 'work/out'
        evidence.require(release.file_id(tmp / out / Path(f['blend']).name) == hashes[key], 'changed lock ' + key)
        chosen[key] = dict(f, dir=str(dest / out), blend=str(dest / out / Path(f['blend']).name))
        # The finish check compares the elements of this particular version's close look.
        state = pilots.state_file(run, key, f['version'])
        if state.is_file():
            # These are coordinates for new comparisons. No unfinished probe or judge of the parent should run here.
            write_json(tmp / state.relative_to(run), dict(lock=str(dest / out), stage='done',
                                                         elements=evidence.read(state).get('elements', [])))
            inputs[str(state.relative_to(run))] = release.file_id(tmp / state.relative_to(run))
            looks[f['version']] = pilots.load(run)['looks'].get(f['version'], {})
    if looks:
        write_json(tmp / 'pilots.json', dict(looks=looks))
        for key, f in chosen.items():
            if f['version'] in looks:
                pilots.choose(tmp, key, f['version'])
    note = dict(parent=str(run), by=by, shot=sid, version=version, at=time.time(), winner=rows[sid]['winner'],
                versions={key: f['version'] for key, f in chosen.items()},
                prior=original, election=rows[sid]['receipt'], blend_sha256=hashes, tasks=tasks, inputs=inputs)
    if scene.CFG['data']:
        # The simulation itself is done. Proofs and variants that rerun it need its original read-only pack.
        ref = simlane.program_ref(run)
        note['program_ref'] = str(dest / 'ref') if ref == str(run / 'ref') else ref
    evidence.require(idle.ended(run) and before == read_json(run / 'stage/5-fix.json')
                     and inputs['stage/4-shots.json'] == release.file_id(run / 'stage/4-shots.json'), 'parent changed while copying')
    write_json(tmp / 'stage/5-fix.json', dict(shots=chosen, by=by, second=version, _start=started, _end=note['at']))
    for n in ('config.json', 'release.sha256', 'stage/5-fix.json'):
        inputs[n] = release.file_id(tmp / n)
    write_json(tmp / 'second.json', note)
    write_json(tmp / 'sched.json', dict(script='sched.py', second=marker(note)))


def make(a):
    run = a.run.resolve()
    if not variant.NAME.fullmatch(a.name) or not a.by.strip() or not a.by.isprintable():
        raise ValueError('use a fresh name as for a variant, and give the person who decided with --by')
    dest = run.parent / a.name
    if dest.exists() or dest.is_symlink():
        raise ValueError('already exists: ' + str(dest))
    release.verify(run)
    cfg = evidence.read(run / 'config.json')
    driver = evidence.read(run / 'sched.json')
    if (driver['script'] != 'sched.py' or 'second' in driver or (run / 'second.json').exists()
            or cfg.get('mode', 'team') != 'team' or cfg.get('adopt') or not idle.ended(run)):
        raise ValueError('start from a stopped team scene with its own election')
    if cfg.get('owner_rounds'):                    # there the delivered version is the one promoted after the election, which this command does not copy or recheck
        raise ValueError('a scene with owner_rounds has no second version: what it delivers is decided after the election')
    import sched as scene                          # this command takes RUN first, like sched.py
    if scene.RUN != run:
        raise ValueError('give RUN as the first argument')
    # Freeze a path-based look as its values. Relative paths otherwise name files of the new run.
    if lookfarm.on(cfg):
        text, _ = lookfarm._look_text(lookfarm.spec(cfg), run)
        if text is not None:
            cfg['film_look'] = json.loads(text)
    tmp = Path(tempfile.mkdtemp(prefix='.' + a.name + '-', dir=run.parent))
    try:
        cmd = [sys.executable, str(c2vtree.find('mkrun.py')), run.parent, tmp.name, '--hold', '--config', json.dumps(cfg)]
        subprocess.run(cmd + (['--no-auth'] if a.no_auth else []), check=True, stdout=subprocess.DEVNULL)
        if cfg.get('pool') == 'ult':                # use the normal author allowance for the requested pool
            homes.grant(tmp, 'ult', homes.left(tmp, 'hi'))
        version = a.version.removeprefix('lock_')
        snapshot(scene, tmp, dest, version, a.by.strip())
        release.verify(tmp)
        os.rename(tmp, dest)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp)
    records.manual(dest, 'second version %s from %s, see second.json' % (version, run), who=a.by.strip())
    if not a.hold:
        variant.register(run.parent, dest)
    print('%s ready in %s%s' % (version, dest, ' (not registered)' if a.hold else ''))


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument('run', type=Path)
    p.add_argument('name')
    p.add_argument('--version', required=True)
    p.add_argument('--by', required=True)
    p.add_argument('--hold', action='store_true')
    p.add_argument('--no-auth', action='store_true', help='empty homes for stand-in sessions, as for mkrun.py')
    try:
        make(p.parse_args())
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError, subprocess.CalledProcessError) as e:
        p.error(str(e))


if __name__ == '__main__':
    main()
