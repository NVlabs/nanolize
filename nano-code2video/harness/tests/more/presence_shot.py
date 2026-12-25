# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""`must_see` over the shot (kit/presence.py), bare: no Blender, the count is a table.

- the middle frame shows every part: nothing more is looked at and there is no report (the lock's record is what
  it was);
- a part the middle frame does not show is looked for at the other frames, the windows the contract names for it
  first; the looking stops when every part has been seen; a frame that hides a part is reported, not failed;
- a part no frame shows fails, and the report says which frames were looked at out of which.

    python presence_shot.py TREE        exit 0 = pass
"""
import importlib.util
import sys
from pathlib import Path

tree = Path(sys.argv[1]).resolve()
spec = importlib.util.spec_from_file_location('presence', tree / 'kit' / 'presence.py')
pr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pr)

# a kiln door (DOOR) that swings across a pot (POT) in the middle of a 90-frame shot; a KILN that is always there
table = {1: dict(POT=.04, DOOR=.0, KILN=.3), 45: dict(POT=.0, DOOR=.2, KILN=.3), 90: dict(POT=.05, DOOR=.0, KILN=.3),
         20: dict(POT=.045, DOOR=.0, KILN=.3), 30: dict(POT=.02, DOOR=.1, KILN=.3), 40: dict(POT=.0, DOOR=.2, KILN=.3)}
asked = []


def look(f):
    asked.append(f)
    return dict(table[f])


lock = (1, 45, 90)
where = lambda shot: (lambda miss: pr.frames(lock, shot, miss, 90))     # noqa: E731

# 1. the middle frame is enough
seen, rep = pr.over_shot(dict(DOOR=.2, KILN=.3), 45, where({}), look)
assert rep is None and seen == dict(DOOR=.2, KILN=.3) and not asked

# 2. hidden at the middle, seen at the first frame: one more look, the hiding is reported
seen, rep = pr.over_shot(dict(POT=.0, KILN=.3), 45, where({}), look)
assert asked == [1] and seen == dict(POT=.04, KILN=.3) and all(v >= pr.FLOOR for v in seen.values()), (asked, seen)
assert rep['frames'] == [45, 1] and rep['of'] == [45, 1, 90] and rep['hidden'] == dict(POT=[45]) and rep['not_seen'] == [] and rep['left'] == []
assert rep['at']['POT'] == [[45, .0], [1, .04]] and rep['floor'] == pr.FLOOR

# 3. the contract names a window for the part: that is where the look goes first (both ends and the middle)
del asked[:]
shot = dict(targets=[dict(part='POT_bowl', window=[20, 40]), dict(part='KILN_wall', window=[60, 70]), dict(part='POT_lid'),
                     dict(part='POT_foot', window=[80, 200])])
assert pr.frames(lock, shot, ['POT'], 90) == [20, 30, 40, 1, 45, 90]
assert pr.frames(lock, shot, ['DOOR'], 90) == [1, 45, 90] and pr.frames(lock, None, ['POT'], 90) == [1, 45, 90]
assert pr.frames(lock, dict(targets=[dict(part='pot', window=7), dict(part='POTTER_hand', window=[2, 4])]), ['POT'], 90) == [7, 1, 45, 90]
seen, rep = pr.over_shot(dict(POT=.0), 45, where(shot), look)
assert asked == [20] and seen == dict(POT=.045) and rep['frames'] == [45, 20] and rep['of'] == [45, 20, 30, 40, 1, 90]

# 4. a part no frame shows: every frame is looked at, the rule fails and says what it saw
del asked[:]
seen, rep = pr.over_shot(dict(POT=.0, VANE=.0), 45, where({}), look)
assert asked == [1, 90] and seen['VANE'] == 0 and seen['POT'] == .05 and rep['not_seen'] == ['VANE']
assert rep['frames'] == [45, 1, 90] and rep['hidden'] == dict(POT=[45], VANE=[45, 1, 90])
assert not all(v >= pr.FLOOR for v in seen.values())

# 5. the bound: a part that is never seen costs MOST looks at most, and the frames left out are named
del asked[:]
many = lambda miss: list(range(1, 91))            # noqa: E731
seen, rep = pr.over_shot(dict(VANE=.0), 45, many, lambda f: asked.append(f) or dict(VANE=.0))
assert len(asked) == pr.MOST and rep['frames'] == [45] + asked and len(rep['left']) == 89 - pr.MOST and rep['not_seen'] == ['VANE']

# 6. what one count says of a part: its own pixels, or a clear pane of its own
res = dict(by_package=dict(POT=dict(pixel_share=.01), PANE=dict(pixel_share=.0, clear_share=.4)))
assert pr.shares(res, ['POT', 'PANE', 'NONE']) == dict(POT=.01, PANE=.4, NONE=.0)
print('presence_shot: ok')
