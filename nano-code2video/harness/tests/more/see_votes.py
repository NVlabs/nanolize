# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a contest did not hear is on its record and in the log (sched.same_note, sched.silent). The shot is a hall
before a concert, rows of seats, locked in two versions.

1. Every seat answers: the record of the election has no word about it (nothing is added to it).
2. No judge answers about the last frame, and no Claude judge about anything: the count elects by the answers there
   are, as before, and the record names the view and the family that are not in it; the log says it in one line. A
   seat that was kept back because it could change nothing was not asked: it is not counted as silent.
3. In a run where one model sits in every seat there is one family, so none is missing while somebody answers.
4. Three lightings over several shots, and a contest whose seats carry no view: only the seats are counted.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
from fixture import *

s = module()
heard = []
s.log = lambda *a: heard.append(' '.join(str(x) for x in a))
views = [k for k, _ in s.VIEWS][:3]
cand = lambda n: dict(name=n, check=dict(rules_failed=[]))
a, b = cand('S1a'), cand('S1b')


def seats(tag, keys):
    return [('%s_%s_%d' % (tag, k, j), 'which?', [], 'pair_schema.json', m, j % 2 == 1, k) for k in keys for j, m in enumerate(['codex', 'codex', 'claude'])]


pj, mj = seats('pj', views), seats('mj', ['strip'])
SIDE = {False: 'R', True: 'L'}                        # the second version, wherever it stands


def answers(silent=lambda x: False, kept=lambda x: False):
    """What lib.judged gives back: None for a seat that stayed silent; a seat that was never asked is not in it."""
    full = lambda x: dict(better_frame=SIDE[x[5]], more_things=SIDE[x[5]], finer_detail=SIDE[x[5]], better=SIDE[x[5]], reason='the seats have dust')
    return {x[0]: None if silent(x) else full(x) for x in pj + mj if not kept(x)}


def elect(got):
    win, rec, _ = s.elect([a, b], [(0, 1, pj, mj)], got)
    return win['name'], rec


name, whole = elect(answers())
assert name == 'S1b' and 'silent' not in whole and 'silent' not in whole['pairs'][0], sorted(whole)
name, rec = elect(answers(silent=lambda x: x[6] == views[2] or x[4] == 'claude'))
print('no answer about', views[2], 'and none of a whole family:', name, 'is elected;', 'on the record:', rec.get('silent'), flush=True)
assert name == 'S1b' and rec['votes']['better_frame'] == dict(S1a=0, S1b=4, tie=0), rec['votes']
assert rec.get('silent') == rec['pairs'][0].get('silent') == dict(seats=6, of=12, families=['claude'], views=[views[2]]), 'the record does not say what the count is missing'
s.tell_silent('the election of shot S1', rec)
assert heard[-1] == 'the election of shot S1 : 6 of 12 seats gave no answer when asked twice, and the count is without them; NOT OBSERVED: no answer of claude; NOT OBSERVED: no answer about %s' % views[2], heard
name, rec = elect(answers(kept=lambda x: x[4] == 'claude'))
assert name == 'S1b' and 'silent' not in rec, rec.get('silent')
n = len(heard)
s.tell_silent('x', rec)
assert len(heard) == n

lib.C.CFG = dict(lib.C.CFG or {}, no_codex=True)
_, rec = elect(answers(silent=lambda x: x[4] == 'claude'))
assert rec['silent'] == dict(seats=4, of=12, families=[], views=[]), rec['silent']
lib.C.CFG = dict(lib.C.CFG, no_codex=False)

ask = [('lj_S1_%d' % j, '', [], '', 'codex', False, 'day', 'dusk') for j in range(2)]
_, st = s.standings(['day', 'dusk'], ask, {'lj_S1_0': dict(better='L', reason='x'), 'lj_S1_1': None})
assert st['pairs'][0]['silent'] == dict(seats=1, of=2, families=[], views=[]) and st['pairs'][0]['votes'][:3] == [1, 0, 0], st
assert s.silent({'h_0': None}, [('h_0', '', [], '', 'codex', False)]) == dict(silent=dict(seats=1, of=1, families=['codex'], views=[]))
print('see_votes ok')
