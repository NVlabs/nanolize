# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Three authors each for a risk and the hero. Kill the scheduler after the vote and before it writes the stage.
The judges prefer c on both sides. Only the hero's control names a side, so only the hero must keep a."""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path


def task_done(name, task, work, role):
    """PLUG of _scene.py. Make every version distinguishable and fail one after it wrote a valid module."""
    if role[0] == 'round2':
        with (work / 'out' / ('region_%s.py' % role[1].lower())).open('a') as f:
            f.write('\n# made by %s\n' % name)
        if name == 'r2_bb_b':
            return 7
    if name == 'r2selected':
        # The command succeeded but the combined set lost a package. The check must run again.
        path = work / 'out/preview/build_report.json'
        report = json.loads(path.read_text())
        report['packages'][0]['status'] = 'error, stand-ins kept'
        path.write_text(json.dumps(report))
    if name.startswith('hj_'):
        side = 'L' if int(name[-1]) % 2 else 'R'
        if '_control_' in name:
            side = 'R' if name == 'hj_bb_control_1' else 'tie'
        answer = dict(more_real=side, finer_detail='tie', reason='stand-in')
        (work / 'answer.json').write_text(json.dumps(answer))
        if task['kind'] == 'claude':
            # Put the actual attachments through the inline delivery and ballot checks.
            import c2vtree  # noqa: F401
            import ask
            d = Path(task['dir'])
            _, receipt = ask.first_message((d / 'PROMPT.md').read_text(), work, task['images'], task['max_px'])
            (d / 'log').mkdir(exist_ok=True)
            (d / 'log/sent.json').write_text(json.dumps(receipt))
            (d / 'log/events.jsonl').write_text(json.dumps(dict(type='result', structured_output=answer)))


def election(pid, shot, frame, strip, pairs, winner, outcome):
    rows, vote = sh['round2'][pid], sh['versions'][pid]
    assert sorted(rows) == list('abc'), rows
    assert (vote['shot'], vote['frame'], vote.get('strip') or []) == (shot, frame, strip), vote
    assert (vote['winner'], vote['outcome']) == (winner, outcome), vote
    assert sorted(p['a'] + p['b'] for p in vote['pairs']) == pairs, vote
    pictures, lid = {}, pid.lower()
    file = 'region_%s.py' % lid
    for tag, row in rows.items():
        name = 'r2_%s_%s' % (lid, tag)
        assert row['session'] == name and row['model'] == jobs[name]['kind'] == ('claude' if tag == 'b' else 'codex')
        role = (sessions / name / 'PROMPT.md').read_text().split('# Your role: round 2')[-1]
        assert '3 authors work separately' in role and 'food' not in role and 'last film' not in role
        assert ('--shot %s --frame %d --crop' % (shot, frame)) in role, role[-1200:]
        if not row['usable']:
            continue
        assert row['trial'] == 'r2set_%s_%s' % (lid, tag)
        trial = sessions / row['trial']
        own = sessions / name / 'work/out' / file
        # Every author starts from round one. In the trial exactly that author's package has changed.
        for module in (run / 'set_r1').glob('region_*.py'):
            assert (sessions / name / 'inputs/out' / module.name).read_bytes() == module.read_bytes()
            assert (trial / 'inputs/out' / module.name).read_bytes() == (own if module.name == file else module).read_bytes()
        out = trial / 'work/out'
        views = out / ('views/at' if frame != 6 else 'views')
        pictures[tag] = [(views / ('%s_%s_1.png' % (pid, shot))).read_bytes()]
        if strip:
            pictures[tag].append((out / 'strips' / (shot + '.jpg')).read_bytes())
    assert len(set(tuple(v) for v in pictures.values())) == len(pictures)
    assert sh['accepted'][pid] == rows[winner]['session']
    for folder in ('set', 'live2'):
        assert (run / folder / file).read_bytes() == (sessions / rows[winner]['session'] / 'work/out' / file).read_bytes()

    prompts = {'codex': set(), 'claude': set()}

    def shown(item):
        name = item['judge']
        prompts[item['model']].add((sessions / name / 'PROMPT.md').read_bytes())
        names = [side + suffix for side in ('LEFT', 'RIGHT') for suffix in (['_1.png', '_strip.jpg'] if strip else ['_1.png'])]
        assert jobs[name]['images'] == names, jobs[name]
        return [(sessions / name / 'inputs' / f).read_bytes() for f in names]

    for pair in vote['pairs']:
        assert pair['votes']['more_real'] == [0, 4, 0], pair
        for model in prompts:
            assert sorted(x['flip'] for x in pair['items'] if x['model'] == model) == [False, True], pair
        for item in pair['items']:
            a, b = pair['a'], pair['b']
            assert item['answer']['more_real'] == ('L' if item['flip'] else 'R')
            assert shown(item) == (pictures[b] + pictures[a] if item['flip'] else pictures[a] + pictures[b])
    assert [c['model'] for c in vote['controls']] == ['codex', 'claude']
    for control in vote['controls']:
        assert shown(control) in [v + v for v in pictures.values()]
        noisy = control['model'] == 'claude' and outcome == 'noisy_control'
        assert control['answer']['more_real'] == ('R' if noisy else 'tie')
    assert all(len(p) == 1 for p in prompts.values()), 'a different question revealed a side or the control'


if __name__ == '__main__':
    from _revise import tree, rj, events

    cfg = dict(hard_versions=3, fable=True, pilots='off', plan_review='off', shot_cands=1,
               surface=0, motion=0, look_pass=False, qc=False, control_share=0)
    with tempfile.TemporaryDirectory(prefix='versions-scene-') as tmp:
        src = shutil.copytree(tree, Path(tmp) / 'tree', ignore=shutil.ignore_patterns('.git', '__pycache__'))
        run = Path(tmp) / 'run'
        sessions = run / 's'
        env = dict(os.environ, CASE='healthy', CONFIG=json.dumps(cfg), PLUG=str(Path(__file__).resolve()))
        for kill in ('before_4-shots', ''):
            p = subprocess.run([sys.executable, '-Bu', str(src / 'tests/more/_scene.py'), str(src), str(run)],
                               env=dict(env, KILL=kill), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
            if kill:
                assert p.returncode == -signal.SIGKILL and 'KILL before 4-shots.json' in p.stdout, p.stdout[-3000:]
            else:
                assert p.returncode == 0 and (run / 'stop.flag').exists(), p.stdout[-3000:]
        jobs = {p.stem: rj(p) for p in (run / 'tasks').glob('*.json')}
        for ev in ('out', 'end'):
            assert sorted(e['task'] for e in events(run, ev)) == sorted(jobs), 'missing or repeated task: ' + ev
        assert sorted(n for n in jobs if n.startswith('r2_')) == ['r2_aa_a', 'r2_aa_b', 'r2_aa_c', 'r2_bb_a', 'r2_bb_b', 'r2_bb_c', 'r2_cc']
        assert 'r2selected_again' in jobs
        plan = rj(run / 'stage/1-lead.json')['versions']
        assert sorted(plan['packages']) == ['AA', 'BB'] and not plan['unknown']
        assert [plan['cost'][k] for k in ('authors', 'trials_max', 'pairs_max', 'controls_max', 'judges_max')] == [6, 6, 6, 4, 28]
        targets = rj(run / 'hand/contracts.json')['shots'][0]['targets']
        assert any(t.get('part', '').startswith('AA_') and t.get('risk') and t.get('window') == [2, 4] for t in targets)
        sh = rj(run / 'stage/4-shots.json')
        bad = sh['round2']['BB']['b']
        assert bad['rc'] == 7 and not bad['usable'] and bad['why'] and 'r2set_bb_b' not in jobs, bad
        assert sh['hero']['winner'] == 'a' and sh['accepted']['CC'] == 'r2_cc'
        election('AA', 'S1', 3, [], ['ab', 'ac', 'bc'], 'c', 'vote')
        election('BB', 'S2', 6, [5, 6, 7], ['ac'], 'a', 'noisy_control')
        p = subprocess.run([sys.executable, str(src / 'report.py'), str(run)], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, timeout=60)
        assert p.returncode == 0 and rj(run / 'report.json')['versions'] == sh['versions'], p.stdout[-1500:]
        print('AA chose c, BB lost b and kept a on a noisy control. Swapped crops and strips checked. All %d tasks ran once.' % len(jobs))
