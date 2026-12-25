# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The sound lane without sound_library and with false. FOLEY_BASE may name a git archive of base-int."""
import os
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _sound import rd, scene, sha, tasks

work = tempfile.TemporaryDirectory()
root = Path(work.name)
run = root / 'run'


def check(src, name, **settings):
    cfg = dict(mode='solo', look_pass=False, sound='follow', **settings)
    res, log = scene(src, run, cfg)
    assert res['rc'] == 0, log[-3000:]
    jobs = tasks(run)
    assert {'sndf_a', 'sndgen_a1', 'sndchk_a1'} <= set(jobs)
    prompts = {k: (run / 's' / k / 'PROMPT.md').read_bytes() for k in jobs}
    assert b'No recorded or downloaded' in prompts['sndf_a'] and b'foley' not in prompts['sndf_a'].lower()
    for task, job in jobs.items():
        for stamp in ('deadline', 'hard', 'born'):
            job.pop(stamp, None)
        # A question containing a random generation name or the creation time of the farm plan
        # has a different digest. Compare the mount and inputs themselves in those three cases.
        if task in ('sndchk_a1', 'pilot_motion', 'qc_scene'):
            job.pop('question')
            job['inputs'] = rd(run / 's' / task / 'attachments.json')
            if task == 'sndchk_a1':
                assert job.pop('ro') == [str((run / 's/sndgen_a1/work/out').resolve()) + ':sound']
            else:
                plan = rd(run / 's' / task / 'inputs/plan.json')
                plan.pop('created')
                job['inputs']['plan.json'] = plan
    files = {str(p.relative_to(run)): sha(p) for d in ('soundlane/in', 'sound', 'film/stems')
             for p in (run / d).rglob('*') if p.is_file()}
    lane = rd(run / 'stage/7-film.json')['sound_follow']
    assert lane['state'] == 'published'
    for stamp in ('decided', 'first_close', 'cutoff'):
        lane.pop(stamp)
    for take in lane['attempts']:
        take.pop('ended')
    pin = rd(run / 'soundlane/options.json')
    run.rename(root / name)                     # use the same paths, including read-only mounts, on each run
    print(name, len(jobs), 'tasks and prompts,', len(files), 'frozen and published files')
    return jobs, prompts, files, pin, lane


before = check(tree, 'absent')
assert before == check(tree, 'disabled', sound_library=False)
if os.environ.get('FOLEY_BASE'):
    assert before == check(Path(os.environ['FOLEY_BASE']).resolve(), 'base-int')
print('sound tasks, prompt bytes, files, options and delivery agree')
