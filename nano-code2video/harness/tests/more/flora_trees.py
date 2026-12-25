# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""kit/flora/trees.py and wind.py without a render: every kind builds its three levels under their triangle
budgets and with the measures it reports, every mesh has its materials, the same arguments give the same tree
(in another process too) and another seed another tree, copies share one mesh, a spruce at an edge is green
to the ground on its open side only, toward() faces a line, a placed tree leans; a file saved with wind in it
moves by the rule the shot check uses, with no driver, no script and no module of the kit."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'core'))
from fixture import *  # noqa: E402,F401,F403

script = Path(__file__).resolve().parent / '_flora_trees.py'
k = kit()
GROUPS = (('spruce', 'spruce_sapling', 'spruce_dead'), ('pine', 'larch'), ('birch', 'birch_sapling', 'birch_dying'), ('oak',), ('alder',))


def hashes(out):
    return sorted(line for line in out.splitlines() if line.startswith('HASH '))


first = {}
for group in GROUPS:
    out = blend(script, 'build', k, *group)
    assert 'OK build' in out, out[-1500:]
    first[group] = hashes(out)
    assert len(first[group]) == 3 * len(group), out[-1500:]
    print('\n'.join(line for line in out.splitlines() if line.startswith(('TREE ', 'EDGE ', 'STAND '))))

# the same call in a new process gives the same meshes, vertex for vertex
for group in (GROUPS[0], GROUPS[2]):
    again = hashes(blend(script, 'build', k, *group))
    assert again == first[group], (again, first[group])

saved = root / 'trees_wind.blend'
out = blend(script, 'save', k, saved)
assert 'OK save' in out and saved.exists(), out[-1500:]
out = blend(script, 'open', k, src=str(saved))
assert 'OK open' in out, out[-1500:]
print('\n'.join(line for line in out.splitlines() if line.startswith('MOVES ')))
print('flora_trees ok')
