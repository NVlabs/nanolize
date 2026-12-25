# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Without config `sound`, and with "ambience", a scene is byte for byte the scene it was before the sound that
follows the picture existed; and what that sound cannot do yet is refused with a sentence when the scheduler starts.

    python sound_off.py TREE        exit 0 = pass
The fake scene (_scene.py, the healthy case, every frame rendered) runs once without the key and once with
"sound": "ambience". Compared: every task of the journal (name, kind, GPUs, minutes, command, read-only folders),
every prompt, the bytes of every file a task was given, the keys of every stage record, the film's sound record and
the bytes of the sound. The prompts are also held against a number taken on the tree before this package: the
SHA-256 over name, NUL, prompt, NUL of all 154 tasks in the order of their names
(dev/astra/path_sound/work/out/recipes/ambience.py, run on the unchanged tree). A package that changes a prompt of a
scene that does not use it changes this number.
"""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(tree))
from _sound import end, rd, scene, sha, true  # noqa: E402

root = Path(tempfile.mkdtemp(prefix='sound_off-'))
BEFORE = '1b7ecf49cac11458023e20a3af5f902e241594dbf2a545256e32cefee9cf2037'
VOLATILE = ('deadline', 'hard', 'born', 'question')


def picture(run):
    """Everything the scheduler handed out and decided, with the folder of the run taken out of it."""
    norm = lambda b: b.replace(str(run).encode(), b'{RUN}')
    raw = lambda obj: json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()
    out, prompts = {}, {}
    for j in sorted((run / 'tasks').glob('*.json')):
        name, d = j.stem, run / 's' / j.stem
        prompts[name] = (d / 'PROMPT.md').read_bytes()
        files = {}
        for f in sorted((d / 'inputs').rglob('*')):
            if f.is_file() and not f.is_symlink():
                blob = f.read_bytes()
                if f == d / 'inputs/plan.json':         # the farm's plan carries the time it was made
                    plan = json.loads(blob)
                    plan.pop('created', None)
                    blob = raw(plan)
                files[str(f.relative_to(d / 'inputs'))] = hashlib.sha256(norm(blob)).hexdigest()
        out['inputs ' + name] = files
        out['task ' + name] = json.loads(norm(raw({k: v for k, v in rd(j).items() if k not in VOLATILE})))
        out['prompt ' + name] = hashlib.sha256(prompts[name]).hexdigest()
    out['stages'] = {j.name: sorted(rd(j)) for j in sorted((run / 'stage').glob('*.json'))}
    out['film sound'] = rd(run / 'stage/7-film.json')['sound']
    out['wav'] = sha(run / 'sound/ambience.wav')
    out['sound files'] = sorted(str(f.relative_to(run)) for f in list((run / 'sound').rglob('*')) + list(run.glob('soundlane*')) + list(run.glob('film/stems*')))
    return out, hashlib.sha256(b''.join(k.encode() + b'\0' + v + b'\0' for k, v in prompts.items())).hexdigest(), prompts


print('--- a scene without the key, and one with "ambience"')
pics = {}
for key, cfg in (('absent', {}), ('ambience', dict(sound='ambience'))):
    run = root / key
    res, out = scene(tree, run, cfg, driver=False)
    true('%s: the scene ends well' % key, res['rc'] == 0 and res['stages'][-1] == '7-film', (res, out[-2000:]))
    pics[key] = picture(run)
    print(key, res, pics[key][1], flush=True)
(a, da, pa), (b, db, _) = pics['absent'], pics['ambience']
diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
true('"ambience" hands out the same tasks, prompts and files and decides the same as no key at all (%d things compared)' % len(a), not diff and len(a) > 400, diff[:12])
true('the one sound session of stage 2 is there, and nothing of the late sound', 'task snd' in a and a['task snd']['ngpu'] == 0
     and not [k for k in a if k.startswith('task snd') and k != 'task snd'] and a['sound files'] == ['sound/ambience.wav']
     and 'sound_follow' not in rd(root / 'absent/stage/7-film.json') and a['film sound']['ok'], a['sound files'])
true('no prompt carries a mark or a word of the late sound', not [n for n, v in pa.items() if b'SOUNDLATE' in v or b'SOUNDAMB' in v or b'sound session beside the farm' in v])
true('the prompts are the ones of the tree before this package: %d tasks, %s' % (len(pa), da[:16]), len(pa) == 154 and da == db == BEFORE, (len(pa), da))

print('--- what is not made yet is refused when the scheduler starts')
CASES = [('a word that is no mode', dict(sound='loud'), 'has to be "ambience" or "follow"'),
         ('a scene of a film', dict(sound='follow', shared=[str(root / 'shared.py')]), 'not made for a scene of a film'),
         ('a scene that continues a delivered one', dict(sound='follow', adopt=str(root / 'delivered')), 'continues a delivered one'),
         ('a scene with an optional lane', dict(sound='follow', people=True), 'optional lanes'),
         ('four sessions', dict(sound='follow', sound_cands=4), 'sound_cands has to be 1, 2 or 3'),
         ('a wait that is no time', dict(sound='follow', sound_wait_min=-1), 'sound_wait_min has to be a number of minutes'),
         ('a target that is no number', dict(sound='follow', sound_targets=dict(lufs='loud')), 'sound_targets.lufs has to be a number'),
         ('a target nobody knows', dict(sound='follow', sound_targets=dict(loudness=-16)), 'sound_targets may hold')]
for i, (what, cfg, word) in enumerate(CASES):
    run = root / ('r%d' % i)
    try:
        res, out = scene(tree, run, cfg, driver=False)
    except AssertionError as e:                         # the scheduler did not come as far as a result
        res, out = dict(rc=None), str(e)
    blocked = rd(run / 'blocked.json') or {}
    true('refused: ' + what, res['rc'] == 2 and word in blocked.get('reason', '') and not list((run / 'tasks').glob('*.json')), (res, blocked.get('reason'), out[-800:]))

print('--- the keys are known to mkrun.py')
import configref  # noqa: E402
true('sound, sound_cands, sound_wait_min and sound_targets are settings of this install', {'sound', 'sound_cands', 'sound_wait_min', 'sound_targets'} <= configref.known(tree))
end()
