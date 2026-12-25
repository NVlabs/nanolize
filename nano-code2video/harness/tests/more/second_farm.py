# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""An operator sends a disputed lock to its own scene farm. The election and first run survive."""
import json
import os
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from types import SimpleNamespace


def task_done(name, task, work, role):
    """Each lock gets different bytes. One technically sound fix loses its vote."""
    import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
    import evidence
    import lib
    import _take_plug
    import _data_scene
    if name == 'lead':
        ref = lib.C.RUN / 'ref'
        ref.mkdir(exist_ok=True)
        (ref / 'FACTS.md').write_text('The pendulum hangs over the boxes.')
    _data_scene.task_done(name, task, work, role)
    _take_plug.task_done(name, task, work, role)
    if name.startswith('lock_'):
        out = work / 'out'
        ck = out / 'check/check.json'
        rec = lib.read_json(ck)
        blend = out / ('scene_%s.blend' % rec['shot'].lower())
        blend.write_bytes(blend.read_bytes() + name.encode())
        lib.write_json(ck, dict(rec, blend_sha256=evidence.digest(blend)))
    if name.startswith('fj_S1_'):
        p = work / 'answer.json'
        lib.write_json(p, dict(lib.read_json(p), better='tie'))


def start(run, rc=0, resume=False):
    p = subprocess.run([sys.executable, here / '_scene.py', tree, run] + (['--resume'] if resume else []),
                       env=dict(os.environ, CASE='healthy', PLUG=str(Path(__file__).resolve()),
                                CONFIG=json.dumps(dict(SMALL, data=True, take_from=12, farm_hold=True, variants=['wire --view mesh']))),
                       capture_output=True, text=True, timeout=600)
    assert p.returncode == rc, p.stdout[-2500:] + p.stderr[-2500:]
    return p.stdout + p.stderr


def ask(version, name='other', who='the editor', held=False, ok=True):
    cmd = [sys.executable, c2vtree.find('second.py', tree), run, name, '--version', version, '--no-auth']
    p = subprocess.run(cmd + (['--hold'] if held else []) + (['--by', who] if who else []), text=True, capture_output=True)
    assert (p.returncode == 0) == ok, p.stdout + p.stderr
    return p.stdout + p.stderr


class Camera(dict):
    use_nodes = False
    display_settings = SimpleNamespace(display_device='sRGB')
    view_settings = SimpleNamespace(view_transform='Standard', look='None', exposure=0.0, gamma=1.0, use_curve_mapping=False)


if __name__ == '__main__':
    from _revise import SMALL, events, here, rj, sha, tree, tree_print
    import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
    import evidence
    import lookfarm
    import homes
    import lib
    import second
    import simlane
    import release

    with tempfile.TemporaryDirectory() as home:
        pool = Path(home)
        run, child = pool / 'piles', pool / 'other'
        listed = pool / 'runs.txt'
        listed.write_text(str(run) + '\n')
        start(run, 2)
        assert rj(run / 'blocked.json')['kind'] == 'FarmHold'
        election = rj(run / 'stage/4-shots.json')['shots']['S1']
        fx = rj(run / 'stage/5-fix.json')['shots']
        assert not fx['S1']['fixed'] and fx['S1']['fix_votes'], fx['S1']
        assert 'second' not in rj(run / 'sched.json') and not (run / 'second.json').exists()
        assert '--by' in ask('S1fix', who=None, ok=False)
        assert 'already exists' in ask('S1fix', run.name, ok=False)
        assert 'unknown shot' in ask('../S1fix', ok=False)
        lock = run / 's/lock_S1fix/work/out'
        for p in (lock / 'scene_s1.blend', lock / 'check/strip.png', lock / 'check/reel.mp4', run / 'set/base.py'):
            old = p.read_bytes()
            p.write_bytes(old + b'X')
            ask('S1fix', ok=False)
            assert not child.exists() and listed.read_text() == str(run) + '\n'
            p.write_bytes(old)
        start(run, resume=True)
        first = rj(run / 'farm/plan.json')
        assert first['groups'][0]['version'] == election['winner']
        before = tree_print(run)
        registered = listed.read_text().splitlines()
        ask('lock_S1fix')
        release.verify(child)
        decision = rj(child / 'second.json')
        assert decision['prior'] == fx['S1'] and decision['winner'] == election['winner']
        assert decision['by'] == events(child, 'hand')[0]['who'] == 'the editor'
        assert listed.read_text().splitlines() == registered + [str(child)]
        assert rj(child / 'stage/4-shots.json') == rj(run / 'stage/4-shots.json')
        assert not (child / 'stage/5b-look.json').exists() and not (child / 'farm_hold.json').exists()
        assert not (child / 'farm').exists() and not (child / 's/lock_S1fix/home').exists()
        for stage in ('4-shots', '5-fix'):
            p = subprocess.run([sys.executable, tree / 'redo.py', child, '--from', stage, '--by', 'the editor'],
                               capture_output=True, text=True)
            assert p.returncode and 'second version' in p.stderr and not list(child.glob('redo-*')), p.stderr
        start(child, 2)
        assert '--from 4-shots' not in str(rj(child / 'blocked.json')['resume'])
        question = rj(child / 'farm_hold.json')
        assert question['for'] != rj(run / 'farm_hold.json')['for']
        assert question['shots'][0]['version'] == 'S1fix' and question['shots'][1]['version'] == fx['S2']['version']
        assert question['shots'][0]['reel'] and (child / 'dailies/reel_S1.mp4').is_file() and not question['go']
        start(child, resume=True)
        plan = rj(child / 'farm/plan.json')
        assert tree_print(run) == before
        assert len(plan['groups']) == 2 and plan['groups'][0]['version'] == 'S1fix'
        assert [g['frames'] for g in plan['groups']] == [12, 12]
        for a, b in zip(first['groups'], plan['groups']):
            assert all(a.get(k) == b.get(k) for k in ('sid', 'length', 'frames', 'pick', 'handle'))
        evidence.farm(child / 'farm/out', plan['groups'], [128, 72])
        assert rj(child / 'stage/7-film.json')['frames'] == 24 and (child / 'film/film_4k.mp4').is_file()
        assert sha(lock / 'scene_s1.blend') == decision['blend_sha256']['S1']
        finish = rj(child / 'stage/5b-look.json')['shots']['S1']
        assert finish['look'] and rj(Path(finish['blend'] + '.json'))['source_sha256'] == decision['blend_sha256']['S1']
        variant = child / 'variants/wire'
        assert rj(variant / 'plan.json')['shots'][0]['source_blend'] == finish['blend']
        prior = zlib.crc32((run.name + '/S1').encode())
        for view in (child, variant):
            assert lookfarm.open_shot(Camera(), view / 'farm', 'S1')['seed'] == prior
        # The same scheduler checks the decision and copied evidence on a cached farm too.
        for p in (child / 'second.json', child / 'config.json', child / 's/lock_S1fix/work/out/check/strip.png'):
            old = p.read_bytes()
            p.write_bytes(old + (b' ' if p.name == 'config.json' else b'X'))
            start(child, 2, resume=True)
            assert rj(child / 'blocked.json')['kind'] == 'Refused', rj(child / 'blocked.json')
            p.write_bytes(old)
        moved = pool / 'away'
        assert simlane.program_ref(run) == str(run / 'ref')
        run.rename(moved)
        assert simlane.program_ref(child) == str(child / 'ref')
        assert (child / 'ref/FACTS.md').read_bytes() == (moved / 'ref/FACTS.md').read_bytes()
        assert simlane.pinmap(child / 'set') == simlane.pinned(child) == simlane.pinned(moved)
        start(child, resume=True)
        moved.rename(run)
        # Also exercise the losing author path. A held child stays private until explicitly registered.
        loser, = [c['name'] for c in election['candidates'] if c['name'] != election['winner']]
        cfg = run / 'config.json'
        lib.write_json(cfg, dict(rj(cfg), pool='ult'))
        ask(loser, 'candidate', held=True)
        other = pool / 'candidate'
        assert str(other) not in listed.read_text().splitlines()
        assert homes.left(other, 'ult') == homes.left(other, 'hi') > 0
        start(other, 2)
        assert rj(other / 'farm_hold.json')['shots'][0]['version'] == loser
        # The second round kept the first fix's aperture. The finish must still leave it alone.
        def version(name, sid):
            dof = dict(use=True, fstop=4 if name == election['winner'] else 8)
            chk = dict(rj(lock / 'check/check.json'), dof=dof)
            return dict(valid=True, check=chk, dir=str(lock), blend='scene_s1.blend', proof='ok')

        test = SimpleNamespace(locked=version, new_failures=lambda a, b: [], CFG=dict(fix_keep=1))
        row = dict(version='S1fix2', base='S1fix', round=2, votes=dict(tie=1))
        final, _ = second.select(test, 'S1', 'S1fix2', election, dict(version='S1fix', closure_rounds=[row]))
        assert final['protect'] == ['aperture']
        print('second_farm ok: rejected fix, fresh finish, reels and go-ahead, 24 verified frames and cut, variant, held losing candidate')
