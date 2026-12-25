# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A job without a GPU is offered to both CPU queues at once, as the frame kinds are offered to theirs: the CPU node
of a pool (judges, reviewers, sound, schedulers) and the probe that asks an account whether a hold can be lifted.
Both named the short queue alone; on a day when that queue was backed up for hours a probe would not have
started, and the hold would have stayed although the account was answering again. The job scripts that are sent
by hand (tests, the dry start, the music and recut tools) are sent to both as well: tools/job.sh gives them the
site's account and CPU queues (site file: slurm.account, slurm.cpu_partitions), and none names its own."""
import os
import re
import sys
for k in list(os.environ):
    if k.startswith('PILOT_'):
        del os.environ[k]
os.environ['SUPPLY_DRY'] = '1'                      # the supply talks to its stand-in cluster
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / 'tests' / 'core'))
from fixture import *
import siteconf
import supply

supply.nap = lambda s: None
cmds = []
slurm0 = supply.slurm
supply.slurm = lambda cmd, timeout=60: (cmds.append(list(cmd)), slurm0(cmd, timeout))[1]
SITE = siteconf.site()
BOTH = set(SITE.cpu_partitions.split(','))          # the CPU queues of this site (site file: slurm.cpu_partitions)


def queues(cmd):
    return set(cmd[cmd.index('-p') + 1].split(','))


p = root / 'pool'
(p / 'nodes').mkdir(parents=True)
(p / 'log').mkdir()
pool = supply.Pool(p)
assert pool.add('cpu', why='test') and cmds[-1][0] == 'sbatch' and cmds[-1][cmds[-1].index('-J') + 1] == 'c2v-cpu'
assert queues(cmds[-1]) == BOTH, 'the CPU node is asked from %s' % sorted(queues(cmds[-1]))
assert supply.parts('cpu') == BOTH and supply.KINDS['cpu'][2] == 0 and supply.KINDS['cpu'][1] == SITE.kinds['cpu'][1]
n = len(cmds)
pool.probe('codex')
assert len(cmds) == n + 1 and cmds[-1][cmds[-1].index('-J') + 1] == 'c2v-probe' and queues(cmds[-1]) == BOTH, \
    'the probe of a hold is asked from %s' % sorted(queues(cmds[-1]))
# the GPU kinds are what they were: none of them is offered to a CPU queue, and what the queue delivered is still
# read per GPU kind (the CPU kind has no part in it)
assert all(not (supply.parts(k) & BOTH) for k in supply.KINDS if supply.KINDS[k][2])
assert 'cpu' not in supply.delivery([dict(job='1', kind='cpu', gpus=0, t=supply.now() - 600, minutes=SITE.kinds['cpu'][1], seen=supply.now() - 590)], supply.now(),
                                    dict(patience=10, recent=120))
# job scripts sent by hand: none names an account or a partition of its own (those are the site's), and tools/job.sh,
# which sends them, gives each the account and every CPU queue of the site file
import shlex
seen = 0
for f in sorted(tree.rglob('*.sh')):
    text = f.read_text(errors='replace')
    if not re.search(r'^#SBATCH\s', text, re.M):
        continue
    own = re.findall(r'^#SBATCH\s+(?:-p|--partition|-A|--account)\b.*', text, re.M)
    assert not own, '%s names a queue or an account of its own: %s' % (f.relative_to(tree), own)
    said = subprocess.run(['bash', str(tree / 'tools' / 'job.sh'), '--print', str(f), 'x'], capture_output=True, text=True)
    assert said.returncode == 0, '%s: %s' % (f.relative_to(tree), said.stdout + said.stderr)
    words = shlex.split(said.stdout)
    assert words[:3] == ['sbatch', '-A', SITE.account] and set(words[words.index('-p') + 1].split(',')) == BOTH, \
        '%s is sent as: %s' % (f.relative_to(tree), said.stdout.strip())
    seen += 1
assert seen >= 4, seen
print('start_queues ok: %d job scripts' % seen)
