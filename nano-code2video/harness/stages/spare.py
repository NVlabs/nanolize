# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A question whose answer cannot change a decision, or a text that is handed on, is not asked.

Three places of a scene use this (config `checks_for`, `election_short`, `judge_waves`; see docs/CONFIG.md):

  the checklist of a candidate that was not elected       its only reader is the review of the elected version;
  the close views of the pair of two candidates that      a candidate that has won both of its pairs is elected
  both lost a three-way election                          whatever the third pair says (sched.tally);
  a second-family judge of a contest that the first       shown here, by trying every answer it could still give.
  family's votes have decided

How "cannot change" is shown here. Nothing in this file knows the rule of any contest. The caller gives the function
that makes the decision, which is the function the scene itself decides with, called on the answers in hand, and
the seats nobody has been asked about yet. `outcomes` calls that function once for every way those seats could
still answer, not answering included, and returns the set of results. One result: no answer can change it, and
the seats are not asked. More than one, or more ways than can be tried (`cap`): they are asked, as before.

Every way. The functions that decide count votes. Seats that go into the same counts are alike: what matters is how
many of them answer and how their answers split on each question, not which seat says what. The caller names the
seats that are alike (a group) and the questions of their form; a seat that is counted on its own is a group of
one. Each answer carries a remark no judge wrote (MARK), so a result that quotes a judge differs between a seat
that answers and one that does not, and such a seat is asked.

A seat whose two pictures are the same picture is not a seat of this file: nobody is asked about it in any case
(lib.judge), its tie is known before the vote and it is among the answers in hand.
"""
import itertools
import json

MARK = '(no judge wrote this: a seat that was not asked)'
CAP = 20000                                           # ways tried for one contest; beyond it everybody is asked


def splits(k):
    """Every way k answers fall on (the first, the second, a tie)."""
    return [(x, y, k - x - y) for x in range(k + 1) for y in range(k + 1 - x)]


def number(groups):
    """How many ways there are. groups: [(flips of the seats of a group, questions of their form), ...]."""
    n = 1
    for flips, questions in groups:
        n *= sum(len(splits(k)) ** len(questions) for k in range(len(flips) + 1))
    return n


def ways(flips, questions):
    """Every way the seats of one group can answer: a list of answers, one per seat (None: no answer). The first k
    seats answer; on each question the answers split in every way between the first candidate, the second and a
    tie. An answer says 'L' or 'R' as its seat would have to (flip: the second candidate is on the left)."""
    n = len(flips)
    for k in range(n + 1):
        for parts in itertools.product(splits(k), repeat=len(questions)):
            row = []
            for i in range(n):
                if i >= k:
                    row.append(None)
                    continue
                a = dict(reason=MARK)
                for q, (x, y, _) in zip(questions, parts):
                    a[q] = ('R' if flips[i] else 'L') if i < x else ('L' if flips[i] else 'R') if i < x + y else 'tie'
                row.append(a)
            yield row


def frozen(result):
    return json.dumps(result, sort_keys=True, default=repr)


def outcomes(decide, groups, cap=CAP, stops=(), most=None):
    """The results `decide` can still give. decide(answers): answers[g] is the list of answers of group g's seats.
    stops: the exceptions that are a result of the contest (a contest without a ballot elects nobody); any other
    exception is an error and is raised. Returns the set of results, each as one string, or None when there are
    more ways than `cap`. most: stop as soon as more than this many different results are known."""
    if number(groups) > cap:
        return None
    seen = set()
    for filled in itertools.product(*[list(ways(f, q)) for f, q in groups]):
        try:
            r = frozen(decide(list(filled)))
        except stops as exc:
            r = frozen(['stopped', type(exc).__name__, str(exc)])
        seen.add(r)
        if most is not None and len(seen) > most:
            break
    return seen


def settled(decide, groups, cap=CAP, stops=()):
    """Is the result the same whatever the seats of `groups` answer? False when it is not, and when that cannot be
    tried (more ways than cap)."""
    got = outcomes(decide, groups, cap, stops, most=1)
    return got is not None and len(got) == 1


def open_parts(pick, parts, cap=5 * CAP):
    """Contests that are decided in two steps: each part alone comes to one of a few results (`parts`: a list of sets
    as outcomes() returns them, None for a part that could not be tried), and `pick` chooses among the parts from
    those results; pick(results) gets one result (the string of outcomes()) per part. Returns one boolean per part:
    can the choice differ between two results of this part, for some results of the others? A part for which it
    cannot is not needed, whatever the others turn out to be, so all such parts can be left out together. Every
    part is needed when that cannot be tried."""
    n = 1
    for q in parts:
        n *= len(q) if q is not None else cap + 1
    if n > cap:
        return [True] * len(parts)
    lists = [sorted(q) for q in parts]
    seen, need = [{} for _ in parts], [False] * len(parts)
    for combo in itertools.product(*lists):
        r = frozen(pick(list(combo)))
        for i in range(len(parts)):
            if not need[i] and len(lists[i]) > 1 and seen[i].setdefault(combo[:i] + combo[i + 1:], r) != r:
                need[i] = True
    return need


def joint(pick, parts, cap=5 * CAP):
    """True when pick gives the same whatever each part turns out to be (no part is needed)."""
    return not any(open_parts(pick, parts, cap))
