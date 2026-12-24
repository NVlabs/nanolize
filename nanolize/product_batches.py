# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Render batches that are outstanding together (the owner's ``render_batches``).

On a scheduler each command of each render of a product is a batch of its own, and one is sent
when the one before it has answered (product_runs.send, product_trial.run, the renders that count
what ran: job_tools.product_steps). An owner whose ``check_executor`` says ``render_batches`` N
(2 to 64) lets N batches of one sending be outstanding together, in the queue or on a node. What
is concluded from the batches is not changed by that, which rests on four things:

- A batch is sent with what it would have been sent with one after another. Its sender names,
  for each batch, the earlier batches whose answers it is sent with (``Ahead``'s ``plans``), and
  the batch waits for those and for no other. What these are is the sender's to say; the rules
  are in product_runs.send.
- The answers are read in the order of the sending, whatever order they came in, by the code
  that read them one after another (``Ahead.answer``).
- An answer that ends the sending ends it as before: no batch after it is sent, those after it
  that are outstanding are withdrawn, and the batches before it go on, so that the first end in
  the order of the sending is the one its reader sees.
- At most N are outstanding. A batch is outstanding from the moment it is handed to its thread
  until its ``start`` returns, and the executor returns from a render batch only when the
  scheduler shows nothing of it any more (check_executor.SlurmExecutor._gone): after its answer,
  after the cancel that follows its failure, and after the cancel of a batch that was withdrawn.
  The count is of one sending: a job sends its renders one step at a time, a trial is one
  sending, and a tool that its owner calls by hand beside a running job is another process.

A sender that is stopped (its worker's stop, a signal, a cancelled operation) withdraws every
outstanding batch and waits only for their threads, each of which cancels its batch; the
scheduler is not waited for then, and the job's next render batch waits it out
(SlurmExecutor._stale). Nothing is rendered on this machine by a batch's thread: a batch whose
job runs its checks here after all says so (``Here``), and its sender renders it and what
follows in its own thread, one after another, as without the setting.
"""
from __future__ import annotations

import contextvars
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

SLICE = 0.5  # seconds the sender's thread waits for an answer before it looks whether it was stopped


class Here(BaseException):
    """Raised in the thread of a batch whose job's checks run on this machine after all (the
    executor sent nothing): no thread of a batch renders anything here. Its sender reads it
    in the batch's turn (``Ahead.answer``). Not an Exception: no handler of a step's errors
    takes it for the render's failure."""


def here():
    """Called where a batch is about to be rendered on this machine: raises ``Here`` in the thread
    of a batch that is outstanding beside others (``Ahead``'s), and does nothing in any other."""
    from . import check_executor
    if check_executor._WITHDRAW.get() is not None:
        raise Here()


def limit(remote):
    """How many render batches of one sending may be outstanding together through the executor
    ``remote`` (check_executor.remote's; None: the job's checks run here): its owner's
    ``render_batches``, and 1 without the setting, without an executor and for an executor that
    names no settings."""
    return most(getattr(remote, "settings", None))


def most(settings):
    """``limit`` of the owner's check executor setting ``settings`` (validated, or None)."""
    value = settings.get("render_batches", 1) if isinstance(settings, dict) else 1
    return value if type(value) is int and value > 1 else 1


def estimate(seconds, slots):
    """How long batches that take ``seconds`` each (in the order they are sent) take together with
    ``slots`` of them outstanding at once and none waiting for another: each is sent when a slot
    is free, the earliest first. Their sum with one slot. No time in the queue is counted."""
    free = [0.0] * max(1, min(slots, len(seconds)))
    for value in seconds:
        free[free.index(min(free))] += value
    return max(free)


def _stops(error):
    """Whether ``error`` stops the sender's work, and not one batch: anything that is no
    Exception (an interrupt, the end of the process), and a stop of the job's worker."""
    if not isinstance(error, Exception):
        return True
    from . import execution
    return isinstance(error, execution.WORKER_STOPS)


def _cancelled():
    """Raise where the sender is a background operation that was cancelled (job_tools.background):
    such an operation hears of it where it starts or waits for a process, and a sender that
    waits for its batches' threads does neither."""
    from .job_tools import background
    background._check(background._owner())


def each(items, one):
    """``one(item)`` of each of ``items``, each a render of its own that is sent through the
    executor of the job whose tool runs now and concludes nothing from another's, with as many
    outstanding together as the job's owner lets be: their answers in the order of ``items``.
    Only of the first items, and of none without the setting or with one item: the caller calls
    ``one`` for the rest, one after another, as it did. The rest is every item where the job's
    checks run here, and from the first one on whose batch found that they do (``Here``)."""
    from . import check_executor
    slots, found = limit(check_executor.remote()), []
    if slots > 1 and len(items) > 1:
        try:
            with Ahead(slots, [((), lambda answers, item=item: one(item)) for item in items]) as ahead:
                for number in range(len(items)):
                    found.append(ahead.answer(number))
        except Here:
            pass
    return found


class Ahead:
    """The batches of one sending, sent ahead of the answers their sender reads in its order.

    ``plans``: for each batch, in the order of the sending, ``(needs, start)``: the numbers of
    the earlier batches whose answers it is sent with, and ``start(answers)``, which sends it
    (``answers``: {number: answer} of those) and returns its answer when the scheduler holds
    nothing of it any more. ``ends(answer)``: whether an answer ends the sending. ``limit``: how
    many may be outstanding together.

    A context: ``answer(number)`` inside it waits for the answer of a batch and returns it, or
    raises what its ``start`` raised; asked in the order of the sending, it reads as the batches
    read one after another. Leaving it withdraws what is still outstanding (see the module)."""

    def __init__(self, limit, plans, ends=None):
        self.limit, self.plans = max(1, limit), list(plans)
        self.ends = ends or (lambda answer: False)
        self.sent = {}  # number -> (the future of its thread, what withdraws it)
        self.read = {}  # number -> ("answer", its answer) | ("error", what it raised) | ("withdrawn", None)
        self.last = len(self.plans)  # the first batch that ended the sending: none after it is sent
        self.pool = None

    def __enter__(self):
        self.pool = ThreadPoolExecutor(max_workers=self.limit, thread_name_prefix="nanolize-render")
        return self

    def _run(self, number, withdraw, answers):
        from . import check_executor
        check_executor._WITHDRAW.set(withdraw)  # in this batch's own copy of the sender's context
        return self.plans[number][1](answers)

    def _look(self):
        """Read the batches that have answered, withdraw those behind an end, send what can be sent."""
        from . import check_executor
        for number in sorted(self.sent):
            future = self.sent[number][0]
            if number in self.read or not future.done():
                continue
            error = future.exception()
            if isinstance(error, check_executor.Withdrawn):
                self.read[number] = ("withdrawn", None)
                continue
            if error is not None and not isinstance(error, Here) and _stops(error):
                raise error  # the sender's own stop, heard in a batch's thread: at once, in no batch's turn
            self.read[number] = ("answer", future.result()) if error is None else ("error", error)
            if error is not None or self.ends(future.result()):
                self.last = min(self.last, number)
        for number, (future, withdraw) in self.sent.items():
            if number > self.last and not future.done():
                withdraw.set()
        outstanding = sum(1 for number in self.sent if number not in self.read)
        for number, (needs, _) in enumerate(self.plans):
            if outstanding >= self.limit or number > self.last:
                break
            if number in self.sent or any(self.read.get(need, ("",))[0] != "answer" for need in needs):
                continue
            withdraw = check_executor.Withdraw()
            self.sent[number] = (self.pool.submit(contextvars.copy_context().run, self._run, number, withdraw,
                                                  {need: self.read[need][1] for need in needs}), withdraw)
            outstanding += 1

    def answer(self, number):
        """The answer of batch ``number``, waited for; what its ``start`` raised is raised."""
        while True:
            self._look()
            if number in self.read:
                break
            waiting = [future for at, (future, _) in self.sent.items() if at not in self.read]
            if not waiting:  # a sender's mistake: nothing that is outstanding leads to it
                raise LookupError("Batch %d is behind the batch that ended its sending, or needs a batch that is not "
                                  "before it" % number)
            wait(waiting, timeout=SLICE, return_when=FIRST_COMPLETED)
            _cancelled()
        how, value = self.read[number]
        if how == "error":
            raise value
        if how == "withdrawn":
            raise LookupError("Batch %d was withdrawn: it is behind the batch that ended its sending" % number)
        return value

    def _withdraw(self, leaving):
        for future, withdraw in self.sent.values():
            if not future.done():
                withdraw.leaving = withdraw.leaving or leaving
                withdraw.set()

    def _ended(self):
        """Wait for every batch's thread, in slices: the sender's own stop is heard meanwhile."""
        waiting = [future for future, _ in self.sent.values()]
        while waiting:
            waiting = list(wait(waiting, timeout=SLICE).not_done)

    def __exit__(self, kind, error, trace):
        try:
            # A sender that goes on here (Here) or ends on a batch's failure waits for the slots; one that is stopped does not.
            self._withdraw(error is not None and not isinstance(error, Here) and _stops(error))
            self._ended()
        except BaseException:
            # Stopped while the batches' slots were waited for: nobody waits for the scheduler any more.
            self._withdraw(True)
            self._ended()
            raise
        finally:
            self.pool.shutdown(wait=False)
        return False
