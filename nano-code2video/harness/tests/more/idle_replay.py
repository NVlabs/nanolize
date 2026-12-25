# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The rule by which a node leaves early, on the pools that were recorded (tests/data/idle_replay.json, written by
`_replay_idle.py TREE collect` from eleven archived pools: 95 nodes, 79 runs). The replay asks idle.keep(), the
function the node agent calls, at every moment at which a node ran nothing. What must hold: no node is let go that
was given work afterwards, the supply ordered nothing within ten minutes of a release, and the two cases that the
first versions of the rule got wrong stay kept."""
import json
import sys
from pathlib import Path
tree = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(tree))
sys.path.insert(0, str(tree / 'tests' / 'more'))
import c2vtree  # noqa: E402,F401  (the modules in the group folders of the install are found from here on)
import idle
import _replay_idle as R

data = json.loads((tree / 'tests' / 'data' / 'idle_replay.json').read_text())
assert [p['name'] for p in data] == ['pool%03d' % i for i in range(1, 12)]
nodes = [n for p in data for n in p['nodes']]
assert len(nodes) == len({n['job'] for n in nodes}) == 95 and len({n['host'] for n in nodes}) == 75
assert sum(len(p['runs']) for p in data) == 79
assert R.public_pools(data) == data, 'the fixture still contains unnormalized labels, fields or times'


def tell(rows):
    clean = [r for r in rows if not r['next']]
    return (clean, [r for r in rows if r['next'] and r['next_in'] <= 600], [r for r in rows if r['next'] and r['next_in'] > 600],
            sum(r['hours'] for r in clean))


rows = R.replay(data, idle)
clean, false, later, hours = tell(rows)
assert not false, [(r['node'], r['next'], r['next_in']) for r in false]
assert not later, [(r['node'], r['next'], r['next_in']) for r in later]
assert not any(r['orders'] for r in clean), 'the supply ordered GPUs within ten minutes of a release'
sess = [r for r in clean if not r['farm_only']]
frames = [r for r in clean if r['farm_only']]
assert len(sess) == 2 and all(r['gpus'] == 8 and r['film'] == 'run004' for r in sess) and 2.6 < sum(r['hours'] for r in sess) < 2.9, sess
assert len(frames) == 23 and 4.8 < sum(r['hours'] for r in frames) < 5.2 and all(r['worked'] for r in frames), (len(frames), sum(r['hours'] for r in frames))
assert 7.6 < hours < 7.9 and {r['pool'] for r in clean} == {'pool001'}, hours
# every release comes after the node's last work by the grace at least, and before its real end
assert all(r['release'] - r['idle_from'] > 45 and r['release'] < r['end'] for r in clean)

# the two cases that were wrong at first
first, second = data[:2]
# 1. A frames-only node without work, and the next farm forecast 16 minutes off. It opened 3
#    minutes later: the scene had chosen its shots, and from then on a forecast says when at the latest.
why = idle.keep(R.view_at(first, R.REPLAY_START + 18_717, idle), frames_only=True, stay_s=720, worked=True)
assert why and 'can open at any moment (its shots are chosen)' in why, why
# 2. the first node of a pool is up before the first run is registered
why = idle.keep(R.view_at(second, R.REPLAY_START + 77, idle), frames_only=False, stay_s=720, worked=False)
assert why and 'no run of the pool is in work' in why, why
# and the moment the rule is for: the film is being cut, every scene has ended
v = R.view_at(first, R.REPLAY_START + 49_932, idle)
assert [r['name'] for r in v['runs'] if r['state'] == 'live'] == ['run004'] and idle.keep(v) is None and idle.keep(v, frames_only=True) is None

# frames-only nodes held to the rule of the session nodes (a scene that is still to come keeps them): fewer leave
c2, f2, l2, h2 = tell(R.replay(data, idle, strict=True))
assert not f2 and not l2 and len(c2) == 4 and 3.2 < h2 < 3.6, (len(c2), h2)
# a longer grace returns less, and never lets a node go that a shorter one keeps
c3, f3, l3, h3 = tell(R.replay(data, idle, grace=180.0))
assert not f3 and not l3 and h3 < hours and {r['node'] for r in c3} <= {r['node'] for r in clean}, h3
print('idle_replay ok: %.2f GPU hours returned earlier by %d nodes (%d that take sessions, %d frames-only), no false release' % (hours, len(clean), len(sess), len(frames)))
