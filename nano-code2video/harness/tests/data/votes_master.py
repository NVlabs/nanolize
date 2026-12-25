# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Not part of the suite: this tree with the three switches of the votes package off (checks_for: all, election_short:
false, judge_waves: false) against the tree it was cut from, on the plain stand-in scene and on the one with the plan
review and the pilots (facts card, shadows, close looks). Task records, prompts, input files, reviews, stage records
and the order in which the judges were handed out must be the same; what differs between two runs of the old tree
itself is left out and named.

    git archive HEAD | tar -x -C T; git archive OLD | tar -x -C T/tests/data/master
    cp tests/data/votes_master.py T/tests/more/; tools/job.sh tests/ck.sh T NAME votes_master

Earlier baseline comparison: 1511 and 2015 things compared, none different; 82 and 142 judges in the same order."""
import hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path
tree = Path(sys.argv[1]).resolve()
master = tree / 'tests/data/master'
root = Path(tempfile.mkdtemp(prefix='votes_master-'))
VOLATILE = ('deadline', 'hard', 'born', 'question', 'dir')
def scene(src, run, config=None, plug=False):
    env = dict(os.environ, CASE='healthy')
    for k in ('KILL', 'CONFIG', 'PLUG'):
        env.pop(k, None)
    if config:
        env['CONFIG'] = json.dumps(config)
    if plug:
        env['PLUG'] = str(src / 'tests/more/_hooks_scene.py')
    p = subprocess.run([sys.executable, '-Bu', str(src / 'tests/more/_scene.py'), str(src), str(run)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
    assert p.returncode == 0, p.stdout[-3000:]
def norm(data, src, run):
    try:
        return data.decode().replace(str(run), '<RUN>').replace(str(src), '<TREE>').encode()
    except UnicodeDecodeError:
        return data
def picture(src, run):
    out = {}
    for p in sorted((run / 'tasks').glob('*.json')):
        t = {k: v for k, v in json.loads(p.read_text()).items() if k not in VOLATILE}
        out['task ' + p.stem] = norm(json.dumps(t, sort_keys=True).encode(), src, run).decode()
    for d in sorted((run / 's').iterdir()):
        if (d / 'PROMPT.md').is_file():
            out['prompt ' + d.name] = norm((d / 'PROMPT.md').read_bytes(), src, run).decode()
        for q in sorted((d / 'inputs').rglob('*')) if (d / 'inputs').is_dir() else []:
            if q.is_file() and not q.is_symlink():
                out['file %s %s' % (d.name, q.relative_to(d / 'inputs'))] = hashlib.sha256(norm(q.read_bytes(), src, run)).hexdigest()
    def clean(x):
        if isinstance(x, dict):
            return {k: clean(v) for k, v in x.items() if k not in ('_start', '_end', 'receipt', 'election', 'start', 'end', 'born', 'deadline', 'hard', 't', 'question', 'waited', 'node')}
        return [clean(v) for v in x] if isinstance(x, list) else x
    for n in ('3-look', '4-shots', '5-fix', '5b-look', '6-farm'):
        out['stage ' + n] = norm(json.dumps(clean(json.loads((run / 'stage' / (n + '.json')).read_text())), sort_keys=True).encode(), src, run).decode()
    for p in sorted((run / 'reviews').glob('*.md')):
        out['review ' + p.name] = norm(p.read_bytes(), src, run).decode()
    out['plan'] = norm(json.dumps(clean(json.loads((run / 'farm/plan.json').read_text())), sort_keys=True).encode(), src, run).decode()
    return out
def flat(x, pre=''):
    out = {}
    for k, v in (x.items() if isinstance(x, dict) else enumerate(x) if isinstance(x, list) else ()):
        out.update(flat(v, pre + '/' + str(k)))
    return out if isinstance(x, (dict, list)) else {pre: x}
def order(run):
    """The judges that decide and the shadows, in the order they were handed out."""
    born = {p.stem: json.loads(p.read_text())['born'] for p in (run / 'tasks').glob('*.json')}
    return sorted((n for n in born if n.startswith(('ck', 'pj', 'mj'))), key=born.get)
OFF = dict(checks_for='all', election_short=False, judge_waves=False)
for plug in (False, True):
    tag = 'P' if plug else ''
    scene(master, root / ('M' + tag), plug=plug); scene(master, root / ('M2' + tag), plug=plug); scene(tree, root / ('T' + tag), OFF, plug=plug)
    m, m2, t = picture(master, root / ('M' + tag)), picture(master, root / ('M2' + tag)), picture(tree, root / ('T' + tag))
    noise = sorted(k for k in m if m[k] != m2.get(k))
    print('%s scene' % ('with plan review and pilots:' if plug else 'plain:'))
    print('master twice: %d things, %d differ between two runs of master itself: %s' % (len(m), len(noise), noise[:8]))
    only = sorted(set(m) ^ set(t))
    diff = sorted(k for k in m if k in t and m[k] != t[k] and k not in noise)
    print('this tree with the switches off: %d things; only on one side: %d %s; different: %d %s' % (len(t), len(only), only[:10], len(diff), diff[:10]))
    for k in diff[:3]:
        x, y = m[k], t[k]
        at = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
        print(' ', k, '\n   master ...', x[max(0, at - 100):at + 200], '\n   here   ...', y[max(0, at - 100):at + 200])
    kinds = {}
    for k in t:
        kinds[k.split(' ')[0]] = kinds.get(k.split(' ')[0], 0) + 1
    print('compared:', kinds)
    for k in noise:                                 # what two runs of master agree on in these records, this tree must have too
        if k.startswith(('stage', 'plan')):
            a, b, c = flat(json.loads(m[k])), flat(json.loads(m2[k])), flat(json.loads(t[k]))
            loose = {q for q in set(a) | set(b) if a.get(q) != b.get(q)}
            bad = sorted(q for q in set(a) | set(c) if q not in loose and a.get(q) != c.get(q))
            print('  %s: %d values, %d differ between two runs of master (fields %s); of the others %d differ here %s'
                  % (k, len(a), len(loose), sorted({q.rsplit('/', 1)[-1] for q in loose})[:8], len(bad), bad[:5]))
            assert not bad
    om, om2, ot = order(root / ('M' + tag)), order(root / ('M2' + tag)), order(root / ('T' + tag))
    print('order of %d judges and shadows: master twice the same %s, this tree the same as master %s' % (len(om), om == om2, om == ot))
    assert not only and not diff and (om == ot or om != om2)
print('PASS votes_master')
