# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Rendering one side of a product job: the build, the commands, what they wrote.

A product job's contract is the file its render command makes (product_contract). Whoever holds a
side to it renders that side: the freeze the original, twice; a comparison a candidate; the trial
before a job the original. ``render`` is that one render, in a tree its caller made for it (a
fresh export of the side's commit, ``side``), where this process runs. A batch (``product``) gives
EVERY COMMAND an export of its own: a command's film is what that command alone renders after
the block's build steps, on both sides, and never what an earlier command left in the tree (a
render that keeps what is already there would make the full film of the probe's leftovers, the
same way each time, and that film would be sealed as the reference). In one tree:

- the block's **build steps** once, in their order, each a step of the verifier's as a command
  claim's build step is (performance_commands._built: its own time limit, the limits of processes
  and memory, the compiler's places of a step that did not pass). A step has the network only
  where it says ``"network": true``;
- each named **command**, in the manifest's order, as a check of the verifier's that is compared
  by its exit: in the sandbox, without the network, without a GPU device unless the command
  declares one, started on the processors it declares (``cpus``: the first of those this process
  may use, the same ones on every side), under the limits (performance_commands.started, which
  a run of a command claim is started by too; a limit the command does not name is the
  render's). A render may take longer than a check may declare (product_contract.MAX_TIMEOUT).
  The processors are those the process is started on: a program can ask the system for others,
  and the record's ``cpus`` says what it was started with, not what it used. That changes how
  long a render takes and, for an encoder that follows its processors, what it renders; the
  comparison of the outputs is what decides;
- **the sandbox is required** (``sandbox``): where this process has no usable sandbox program
  nothing is rendered (SandboxMissing; a batch answers ``sandbox_missing``). A command run as the
  account reaches the network, the kept reference and the original, and a reference rendered
  confined says nothing of a candidate that was not. Inside the sandbox no build step and no
  command can read what the render keeps (``keep_media``), the render's own files (``scratch``)
  or what the caller names (``hide``: the kept reference, the repository the tree was exported
  from, the trees of other sides), whatever the process's environment names as private;
- each declared **output**: what stands at its path is taken away before the run, whatever put it
  there (the commit, the build, an earlier command), so a file that is there afterwards was made
  by this run. It has to be a regular file below the tree, behind no link, that decodes: its
  fingerprint is what is compared (product_video.fingerprint), and the digest of its bytes is
  kept beside it;
- with ``trace``, the build steps and the run under strace (product_trace): ONE graph of the
  steps they started, what each read and wrote. A block's build steps are traced as the command
  is, one log a step, and the graph is read from the build's logs and the command's in the order
  they ran: what a build step reads is needed as what the command reads is, and a program a
  build step made and the command starts ties its sources to it (a block whose command only
  starts what its build compiled would else need its scripts alone). A build step whose log is
  not there when it ended leaves the render untraced: no graph is made of half a render. The
  tracer runs inside the sandbox, with the command: a sandbox that
  gives its processes numbers of their own (confinement.processes) would show a tracer in front
  of it the numbers the processes have outside, and the births of the log name the numbers
  inside, so that no thread could be told to be its program's. The log's own directory is the
  one place of the render's files that the traced run sees, and writes: a traced command can
  reach its own log. Only the original is ever traced, and no author wrote the original; what
  is read from the log (the need set, the segments) decides no comparison, and a need set that
  is too short is widened by the first candidate's comparison. The log is read once and removed, also after a run that did not pass. The
  trace is tried first on a command that does nothing, started exactly as the render will be;
  where that does not work (no strace, a sandbox that allows none) the render runs untraced and
  says so (``trace``: "none"), so a trace never decides whether a render passes. The tracer
  refuses the build steps and the run the calls a trace cannot follow and a program can do
  without (product_trace.REFUSED: io_uring, which a runtime asks for when it starts). A program
  that cannot do without one fails there: a traced command that ended by itself without its
  film (its own exit, a build step's, or a run that passed and left no film) says what its
  tracer refused (``refused``), and the batch renders it once more, in a fresh export as every
  render, traced without the refusal (``_alone``). What is said of the command is what that
  render says, which is what a render says that was never refused anything; the first render
  stands where the batch's time ends before the second has said anything. A command that ran
  out of its time or passed a limit is not rendered again;
- the **intermediate media files**: those the graph shows a step wrote and another step read,
  and those the caller names (``look``: the paths a traced render of the reference found, for a
  render that is not traced). Video and sound are fingerprinted as an output is, a single picture
  is kept by the digest of its bytes. A file at a ``look`` path is read where it stands, whoever
  put it there (the commit, a build step, the run): the intermediates say WHERE two films differ,
  for whoever repairs; whether they differ is decided by the outputs alone, whose paths are
  cleared before the run;
- what a command wrote is read within a time of its own (FINGERPRINT_SECONDS, which ``budget``
  counts for it) and never past the batch's end: an output that is not read in its time is no
  output of the run (``not_read_in_time``), and one the batch's end cut is the batch's
  (``budget_exhausted``), so no command pays for the reading of another;
- with ``keep_media``, a copy of every output and of every intermediate video or sound file, for
  the job's private directory: what a difference's magnitude is measured against.

A candidate's tree (``original``: what the reference's render recorded of the original's tree)
first loses what a command claim's candidate loses before its build: every compiled file the
original's export did not hold with the same bytes, and whatever it holds at a path the original's
build and renders created (performance_commands._swept, _without). This is a second line, and
no more: a candidate that brings the film, or the programs that draw it, at a new path and in a
form that is no compiled file (a copy under another name, a packed program) passes it. What
keeps such a file out of a candidate is the rule of a product job's save, which refuses every
file that is no text and that the original does not hold with the same bytes at the same path.

**The pictures the encoder reads.** A job in visual mode holds a candidate by the picture files
its encoder reads, and holds its film to those pictures (product_visual: the figures of two sets
of pictures and their bounds; product_encode: the step of a render that encodes the film, and
that step run again). Both are a batch's to do, after a command's render and while its export is
there, and only where a render's entry asks for them:

- a render of the original that is asked for its pictures (``visual``: true for the traced first
  render, whose graph says which step wrote each film and what it read; for a later one the
  plans the first answered) says of each declared output (``_pictures``) the plan of its encoder
  step, the pictures that step read as ONE file they are packed into without loss (kept with
  the render's media, product_visual.kept_name), the digests of every other file of the tree the
  step read or started, of which it keeps a copy beside the pack (product_encode.kept: what the
  step is run with from then on) and says the mode (``modes``: that the copies were kept, and
  what each is held to beside its bytes), how far these pictures lie from those of the earlier renders
  (``visual_packs``: their kept packs), and whether the step, run again here on the same
  pictures ENCODES times, wrote the same film every time (an encoder that writes it most of the
  time would pass one trial with a fair chance, and honest candidates would then be refused at
  random). An output that cannot be held so says why (``why``: a film that
  is not encoded from pictures, an untraced render, pictures that cannot be packed, an encoder
  whose film is not the re-encode of its own pictures);
- a candidate's render that is held against a reference with pictures (``against``'s ``visual``)
  is measured where its film is not the reference's (``_visual``): the kept copies of the files
  the encoder step read beside the pictures must be what the reference recorded of them (what
  the candidate's tree holds at their paths is not asked), every picture of the plan must be there,
  and the candidate's pictures, packed as the original's were, are measured against the kept
  pack of EACH render of the original and held to the bounds against ONE of them for the whole
  film, the nearest (as a tolerance holds a film to one render, product_tolerance). Then the
  ORIGINAL's recorded encoder step is run again on the candidate's pictures, with the original's
  own other files, and the film the candidate's own render wrote must be the film that step
  writes of them (by its fingerprint, as every film of a job is compared: the frames, the sound,
  the structure and the times, not the file's bytes): else a candidate would leave the right
  pictures on disk and encode others, or encode them worse.

A render may take its pictures away again when it ends (a script that removes its scratch
directory), and name that directory by a process's number, so that it has another name each
time. Neither is a fault of the render, and neither changes what is asked of it:

- while the command of the traced first render of an original runs, and of every later render
  whose plan says that the first render's files had to be kept (the plan's ``kept``), every
  file the command writes into the tree is given a second name in the render's own files
  (product_keep.Keeper; ``scratch``/KEPT, which no command sees), so that it is still there
  when every process of the command has ended;
- ONE place says where a file of a plan is read after a render (``_Had``): the regular file
  of the tree behind no link where it stands, as ever; else the file that was kept at that
  path; and, in every render after the first, where a directory of the plan holds not all of
  its files under their own paths, the one other directory at the same place whose path
  differs in exactly one component and that holds every one of them (product_keep.places).
  The first render's plan is read under its own paths alone: its trace recorded them.

A render whose plan does not say ``kept`` (every reference whose original left its pictures in
the tree, and every one that was sealed before there was a keeper) is kept nothing: its tree
alone is searched, so a scratch directory that is named anew at every run and left in place is
found, and files that are all under their own paths are read there as ever, with nothing else
asked. A keeper that was not complete (product_keep) keeps nothing that is read: of an
original's first render the reason is then the one its tree gives, with the keeper's cause
beside it (``said``); of a later render and of a candidate's, a file that is not found is the
machine's (``error``), never the render's.

The encoder step is the last thing done for a tree. It does not run in the tree and changes
nothing of it: it runs beside the export (``ENCODER``), in a directory product_encode.again makes
for it and takes away again, which holds the pictures as the render has them (``_Had``), each
at the plan's own path, copies of the other
files the original's step read as the reference kept them, and nothing else of the tree: a file
the candidate added is not there for the step to find. It is started as the command was and sees nothing a command does not
see: the tree itself, the kept packs, the pictures the comparisons write for the report
(``evidence``: this one's and every earlier one's of the output) and the candidate's own pack,
which lies beside its export and is gone before the step runs, are hidden from it. None of
this decides whether a render passed: what could not be measured is a sentence in the record
(``error``), and nothing is measured or run once the batch's time has ended. A render that is
asked for its pictures, or is held to them, is given more time (``_longer``).

**Where a render runs.** A product command is built and run in ONE batch on ONE machine, where
the job's checks run: on a compute node through the job's check executor, or here. ``send`` is
what a job's tool calls with the renders it wants ({"name", "commit", "commands", "trace",
"keep", "original", "look", "visual"} each); ``product`` is the batch (check_worker.FUNCTIONS): it finds the
verifier's ffmpeg and ffprobe (product_video.tools, from NANOLIZE_FFMPEG and NANOLIZE_FFPROBE or
the PATH of the job's worker, which the batch has), exports the render's commit for each of its
commands into a directory of its own on the machine's own disk (confinement.scratch), builds and
renders the command there and removes the export. The batch asks the scheduler for the most
processors one of its commands declares, for the GPUs they declare, and for the time of its
exports, builds and runs (``budget``). Where a scheduler runs the batches, each command of each
render is a batch of its own (``send``): a request is for one export, one build and one run, so
a block of several long films never asks for more time than a batch may have.

**The kind of node.** The answer of a batch says what its machine is (``here``: architecture,
system, Python, CPU model, GPU models, and a digest of the instruction sets its processor
names, check_executor.cpu_flags). The freeze seals that of the node that rendered the reference,
and every later batch names it (``kind``): the executor leaves out nodes that say they are
another kind (check_executor.same_kind, as for every batch of a job, and here with the
instruction sets too), and a batch that lands on another kind after all, on a node or here,
renders nothing and says so (``other_node_kind``). A film rendered by a program that was built
for other instructions is no evidence about a candidate.

**What a render holds.** A command's run is a step under limits that asks its launcher what
its processes held together (verification.ASKS_PEAK: a render asks, and no other step of any
job). The launcher looks at the step's processes in turns (verification.WATCH_SECONDS apart;
step_launcher), and the record of the run says the most megabytes those processes held
TOGETHER at one look (``memory_peak_mb``, MEMORY_PEAK): every process the command started,
also inside the sandbox, counted at one moment by its own figures of what it holds that is
no page of a file. A job plans by it how many such renders its machine holds at once
(job_tools.product_steps.authors_fit). It is a sample, and it is said only where a look found
processes that held any (a run shorter than the time to the first look has none; a system
without /proc has none). What it does not see: what the processes held between two looks; the
pages of files the system keeps for them; what the run wrote into a memory file system
(/dev/shm, and a temporary directory that is one), which holds memory until it is removed;
memory on a device (a GPU's); and the build steps, which are other steps. Where several
processes of the run share pages, each such page is counted for every one of them, on every
look (step_launcher.memory's first sum: a figure of one kind, which does not change with the
step's allowance): the figure is then larger than what the run held, never smaller for that.

Nothing here knows a job: the answers are data a batch on a node returns, and what the owner
alone reads of a failed step (the tails of its output) is in them for the job's private record.
"""
from __future__ import annotations

import json
import math
import os
import platform
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from . import performance_commands as commands
from . import verification as core

# How a command's render ended.
STATUSES = ("rendered", "build_failed", "failed", "timed_out", "output_missing", "over_limit")
# Why a declared output is no output of the run.
NOT_MADE = ("not_made", "not_a_file", "behind_a_link", "not_decodable", "not_read_in_time")
TRACES = ("strace", "none")   # how a render that was asked for a trace was traced
MAX_INTERMEDIATES = 512       # intermediate files of one command that are looked at
TAIL = commands.TAIL          # characters of each stream a record keeps of a run that did not pass
MEMORY_PEAK = core.MEMORY_PEAK  # in a command's record: the most megabytes its run's processes held together at one look
FINGERPRINT_SECONDS = 600     # what reading what one command wrote may take: counted in ``budget``, and held (_rendered)
TREE = "tree"                 # an export's own name in its directory (``side``): every side's path is as long
EXPORT_SECONDS = 300          # what making the export of one command's render is given in a batch's time
SANDBOX_TRIES = 3             # times a run is started where the sandbox program itself ended the one before
# What an entry of a batch cannot name beside ``coverage``: what makes a render a reference's or a comparison's.
NO_COUNT = ("keep", "against", "original", "kept", "decoder", "trace", "look", "apart", "visual", "visual_packs")
PICTURES = "pictures"         # beside an export: where a pack of pictures lies that is not kept (a candidate's)
ENCODER = "encoder"           # beside an export: where an encoder step is run again (product_encode.again's stage)
KEPT = "kept"                 # in a render's own files: what its commands wrote while they ran, by command (product_keep)
# The reasons of a first render's plan that a keeper's cause is said beside, where the keeper kept not all: the
# step read no picture that is still there (product_encode.plan; the second is the word of a plan that tells the
# pictures a render took away from those it never had).
UNKEPT = ("no_pictures", "pictures_removed")
# An encoder may write the same film of the same pictures most times and another one now and then (frame threads
# under a rate ceiling do, on a film's worth of pictures): one trial would call it repeatable with a fair chance,
# and honest candidates would then be refused at random. So a render of the original runs its step again this often.
ENCODES = 2
FACTS = ("pictures", "picture", "pix_fmt")  # of a pack: what a candidate's must have as the reference's has it
NAMED = 5                     # paths a visual verdict names: of the pictures that are missing, of the inputs that changed
EVIDENCE = 3                  # frames of a differing film that are written as pictures for the report: the worst
# What names the folder of ONE comparison's pictures in an output's evidence directory (``evidence_at``): one path
# component, never a path. A job names it by the commit it compares (job_tools.product).
KEPT_AT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
# What measuring pictures and running an encoder step again may raise: it says nothing of the render, whose
# record stands, and becomes a sentence in it (``_pictures``, ``_visual``).
UNMEASURED = (OSError, ValueError, RuntimeError, LookupError, TypeError, AttributeError, ArithmeticError,
              subprocess.SubprocessError)
# What one more render never confirms away of a tolerance's verdict (product_tolerance.judge): another structure,
# other times, a frame or a packet every render of the original has the same, another stream that is not the same.
FIRM = ("structure", "timing", "exact_frames_differ", "exact_sound_differs", "other_streams_differ")
# Why a batch rendered nothing at all.
REASONS = ("product_tool_missing", "other_node_kind", "sandbox_missing", "decoder_changed")


class SandboxMissing(RuntimeError):
    """This process has no usable sandbox program: no command of a product is run (``sandbox``)."""


def sandbox():
    """How every command of a render is run: in the sandbox (check_sandbox), by the program's name.
    SandboxMissing where this process has no usable one (none on its PATH, one that cannot make a
    sandbox on this machine, or the switch that keeps a process's checks out of it): a product
    command is not run as the account. There it would reach the network, the account's files, the
    kept reference and the original, and a candidate that copies the reference's film would be
    called identical; and a reference rendered confined says nothing of a candidate that was not."""
    from . import check_sandbox
    if check_sandbox.program() is None:
        raise SandboxMissing("No usable sandbox program (" + check_sandbox.SANDBOX + ") is on the PATH of the process that "
                             "renders: a product's commands are run confined or not at all")
    return check_sandbox.SANDBOX


def _environment(product, entry):
    return {**(product.get("env") or {}), **(entry.get("env") or {})}


def _gpus(product):
    return max((command.get("gpus") or 0 for command in product["commands"]), default=0)


def _made(fields, timeout):
    """A check of the verifier's from ``fields``, with ``timeout``: a render, and a build step of
    one, may take longer than a check may declare."""
    made = core._checks([{**fields, "compare": "exit", "timeout": min(timeout, core.MAX_CHECK_TIMEOUT)}])[0]
    made["timeout"] = timeout
    return made


def check(product, command):
    """The verifier's check of one run of ``command`` of the normalized block ``product``: its argv,
    its time limit, the block's environment with its own over it; no network; the GPUs it declares,
    and no device where it declares none (performance.HIDDEN_DEVICES)."""
    from .performance import HIDDEN_DEVICES
    env = {**_environment(product, command), **({} if command.get("gpus") else HIDDEN_DEVICES)}
    return _made({"name": "product-command-" + command["id"], "argv": list(command["argv"]),
                  **({"gpus": command["gpus"]} if command.get("gpus") else {}), **({"env": env} if env else {})},
                 command["timeout"])


def steps(product):
    """The build steps of the normalized block ``product`` as checks of the verifier's, in their
    order ([] for a block without a build). A step has the block's environment with its own over
    it, the devices of the command that declares the most GPUs, and the network where it says so."""
    from .performance import HIDDEN_DEVICES
    gpus, made = _gpus(product), []
    for index, step in enumerate(product.get("build") or (), 1):
        env = {**_environment(product, step), **({} if gpus else HIDDEN_DEVICES)}
        made.append(_made({"name": "product-build-%d" % index, "argv": list(step["argv"]),
                           "network": step.get("network") is True, **({"gpus": gpus} if gpus else {}),
                           **({"env": env} if env else {})}, step["timeout"]))
    return made


def chosen(product, command_ids):
    """The commands of ``product`` that ``command_ids`` name, in the block's order. ValueError for
    an id the block does not have."""
    unknown = sorted(set(command_ids) - {command["id"] for command in product["commands"]})
    if unknown:
        raise ValueError("The product block has no command " + ", ".join(unknown))
    return [command for command in product["commands"] if command["id"] in set(command_ids)]


def budget(product, command_ids, renders=1):
    """The seconds ``renders`` renders of the commands ``command_ids`` may take together. Each
    command has an export of its own (``product``): EXPORT_SECONDS for making it, the time limits
    of the build steps, the command's own, and FINGERPRINT_SECONDS for reading what it wrote. What
    a batch asks the scheduler for; a render that is asked for its pictures, or is held to them,
    is given more for each command (``_longer``, which ``send`` adds)."""
    built = sum(step["timeout"] for step in product.get("build") or ())
    return renders * sum(EXPORT_SECONDS + built + command["timeout"] + FINGERPRINT_SECONDS
                         for command in chosen(product, command_ids))


def outside(verdicts):
    """Whether the tolerance's verdicts ``verdicts`` (product_tolerance.judge's, one of each
    differing output of one command's render) say that the render is outside the tolerance by what
    was MEASURED alone: every one was reached, at least one is not within, and each of those
    names frames or sound that lie too far and nothing firm (FIRM).

    An original whose chance is one draw for a whole render (a gain drawn once) puts an honest
    render outside its own kept renders now and then, whatever the tolerance's rule: of three
    such renders one lies outside the other two about one time in three. So a comparison of a
    job in tolerance mode renders such a command ONCE MORE (``_alone``, an entry that says
    ``confirm``) and says "different" only where both renders are outside (job_tools.product). A
    difference of structure, of timing, of an exact frame or of another stream is no chance and is
    never rendered again."""
    verdicts = list(verdicts)
    # (A verdict that was not reached holds a sentence and no ``within``; no verdict at all is "all within".)
    return (all(isinstance(verdict, dict) and isinstance(verdict.get("within"), bool)
                and not any(verdict.get(key) for key in FIRM)
                and (verdict["within"] or bool(verdict.get("frames_outside") or verdict.get("sound_outside")))
                for verdict in verdicts)
            and not all(verdict["within"] for verdict in verdicts))


def side(directory, root, commit, deadline):
    """A fresh export of ``commit`` of the repository at ``root`` for one render: (the tree, None),
    or (None, why not: ``budget_exhausted``, ``export_unavailable``, or what the export says of
    itself, leaf_test_validity.export) with, where an error kept it, the error's kind and words
    in one bounded line as the third value. The tree is ``directory``/TREE, so the trees of two
    sides made in two directories of the same length are as long as each other, and it is lent
    nothing: its build is what prepares it, where it is rendered. ``deadline`` is monotonic."""
    from . import leaf_test_validity as validity
    tree = Path(directory) / TREE
    try:
        reason = validity.export(Path(root), commit, None, tree, deadline, lend=False)
    except subprocess.TimeoutExpired:
        return None, "budget_exhausted", None
    except (OSError, ValueError, RuntimeError, SyntaxError, RecursionError) as error:
        return None, "export_unavailable", (type(error).__name__ + ": " + " ".join(str(error).split()))[:commands.MAX_EXPORT_ERROR]
    return (None, reason, None) if reason else (tree, None, None)


def _behind_a_link(tree, name):
    """Whether a directory on the way from ``tree`` to the file ``name`` is a link."""
    parts = Path(name).parts
    return any(Path(tree).joinpath(*parts[:depth]).is_symlink() for depth in range(1, len(parts)))


def _inside(name):
    parts = Path(name).parts if isinstance(name, str) else ()
    if not parts or Path(name).is_absolute() or ".." in parts:
        raise ValueError("no path of a file inside the tree: " + repr(name))
    return name


def _cleared(tree, outputs):
    """Take away what stands at the paths ``outputs`` in ``tree`` before a run (a file or a link; a
    directory is left: no run writes a file through it, and the output is then no file). The paths
    that held something."""
    went = []
    for name in outputs:
        target = Path(tree) / _inside(name)
        if _behind_a_link(tree, name):
            continue  # nothing behind a link is touched: the output is refused after the run
        if target.is_symlink() or target.is_file():
            target.unlink()
            went.append(name)
    return went


def _unmade(code, stdout, stderr):
    """Whether the sandbox program itself ended a run before its command, or in its place: the run
    left with a status of its own, wrote nothing, and the first word it said of its failure is the
    sandbox program's name (``bwrap: Can't create file at ...``: a file the sandbox was to cover
    was replaced while the sandbox was made, which an agent's own settings file is, many times an
    hour). The command did not run: such a run says nothing of the tree, and is started again."""
    from . import check_sandbox
    return (code not in (None, 0) and not (stdout or "").strip()
            and (stderr or "").lstrip().startswith(check_sandbox.SANDBOX + ": "))


def _traceable(tree, made, directory, refuse=True):
    """Whether a run that is started as the check ``made`` can be traced where this process runs
    it: a command that does nothing, under the trace (``_traced``), in the same sandbox, leaves a log."""
    from . import product_trace
    try:
        if not product_trace.usable()[0]:
            return False
        nothing = next((path for path in ("/bin/true", "/usr/bin/true", shutil.which("true")) if path and os.path.exists(path)), None)
        if nothing is None:
            return False
        log = Path(directory) / "probe.log"
        probe = _traced({**made, "name": made["name"] + "-trace-probe", "argv": [nothing], "timeout": 60}, log, refuse)
        result = core._run_process(Path(tree), core.limited(probe))
        found = result["status"] == "passed" and log.is_file() and log.stat().st_size > 0
        log.unlink(missing_ok=True)
        return found
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        return False


def _traced(made, log, refuse=True):
    """The check ``made`` with its command under the trace that writes ``log``, whose directory the
    run may write (and nothing else outside its tree): of the render's own files, which are hidden
    from every command, the traced run sees that directory alone (see the module). ``refuse``:
    whether the tracer refuses what a trace cannot follow (product_trace.wrap's)."""
    from . import product_trace
    words = list(product_trace.wrap(list(made["argv"]), str(log), refuse=refuse))
    words[0] = shutil.which(words[0]) or words[0]  # the tracer, wherever the command's own PATH leads
    return {**made, "argv": words, "_writable": [*made.get("_writable", []), str(Path(log).parent)]}


def _refused(logs):
    """{"refused": what the tracers that wrote ``logs`` (a traced render's, as far as they are there)
    refused its build steps and its run, as product_trace.refused says it (["io_uring"])}; {} where
    they refused nothing. What the record of a traced command says that ended by itself without
    its film: such a one may be a program that cannot do without what it was refused."""
    from . import product_trace
    found = sorted({word for log in logs for word in product_trace.refused(str(log))})
    return {"refused": found} if found else {}


def _between(graph, outputs):
    """The files the steps of ``graph`` wrote that another step read, but the declared ``outputs``."""
    written, read = {}, {}
    for step in graph.get("steps") or ():
        for name in step.get("writes") or ():
            written.setdefault(name, set()).add(step.get("id"))
        for name in step.get("reads") or ():
            read.setdefault(name, set()).add(step.get("id"))
    return sorted(name for name in written if name not in outputs and read.get(name, set()) - written[name])


def _fingerprint(target, tools, until, tree):
    """product_video.fingerprint of the file ``target`` of the tree ``tree`` (which the file must
    lie below, behind no link), read by ``until`` (monotonic) at the latest; TimeoutError where
    there is no time left or the reading took all it had."""
    from . import product_video
    left = until - time.monotonic()
    if left <= 0:
        raise TimeoutError("no time left to read " + Path(target).name)
    try:
        return product_video.fingerprint(str(target), tools, timeout=max(1.0, left), root=str(tree))
    except ValueError:
        if time.monotonic() >= until:
            raise TimeoutError("reading " + Path(target).name + " took the time it had") from None
        raise


def _looked(tree, names, tools, deadline, keep=None):
    """What the intermediate files ``names`` of ``tree`` are, after a command: ({path: {"media":
    "video" | "audio" | "image", "digest", "fingerprint" (video and sound)}}, how many were not
    looked at: more than MAX_INTERMEDIATES, or the time ended). Video and sound are fingerprinted
    as an output is; a single picture is kept by the digest of its bytes (its pixels are no frames
    of the film as the film's encoder leaves them). A path that is no regular file of the tree, a
    compiled file and a file that is no media file (product_video.is_media: a list, a text) or
    does not decode is left out. ``keep``: a directory the video and sound files are copied into."""
    from . import product_video
    found, left = {}, 0
    for name in names:
        try:
            target = Path(tree) / _inside(name)
        except ValueError:
            continue
        if _behind_a_link(tree, name) or target.is_symlink() or not target.is_file():
            continue
        if commands._kind_of(str(target), target.name) is not None:
            continue  # a program or an object the render compiled
        if len(found) >= MAX_INTERMEDIATES or time.monotonic() >= deadline:
            left += 1
            continue
        media = product_video.is_media(str(target), tools)  # None: a list, a text, anything that is no media file
        if media == "image":
            found[name] = {"media": media, "digest": commands._digest(str(target))}  # a picture: by its bytes
        elif media is not None:
            try:
                fingerprint = _fingerprint(target, tools, deadline, tree)
            except TimeoutError:
                left += 1  # not looked at in the time there was
                continue
            except (OSError, ValueError, subprocess.SubprocessError):
                continue  # one that does not decode: no segment of anything
            found[name] = {"media": media, "digest": fingerprint["digest"], "fingerprint": fingerprint}
            _kept(target, keep, name)
    return found, left


def _kept(source, keep, name):
    if keep is not None:
        target = Path(keep) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


def _outputs(tree, command, tools, keep, until):
    """The declared outputs of ``command`` after its run in ``tree``: ({path: fingerprint}, {path:
    {"sha256", "bytes"}}, [{"path", "why": one of NOT_MADE, "error": a decoder's sentence}]). They
    are read by ``until`` (monotonic): one that is not read by then is ``not_read_in_time``."""
    prints, files, missing = {}, {}, []
    for name in command["outputs"]:
        target = Path(tree) / _inside(name)
        if _behind_a_link(tree, name):
            missing.append({"path": name, "why": "behind_a_link"})
        elif not target.is_symlink() and not target.exists():
            missing.append({"path": name, "why": "not_made"})
        elif target.is_symlink() or not target.is_file():
            missing.append({"path": name, "why": "not_a_file"})
        else:
            try:
                prints[name] = _fingerprint(target, tools, until, tree)
            except TimeoutError:
                missing.append({"path": name, "why": "not_read_in_time"})
                continue
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                missing.append({"path": name, "why": "not_decodable", "error": " ".join(str(error).split())[:500]})
                continue
            files[name] = {"sha256": commands._digest(str(target)), "bytes": target.stat().st_size}
            _kept(target, keep, name)
    return prints, files, missing


def _unrun(command, status, built, reason=None):
    """The record of a command of which nothing ran (``status``; ``reason`` where one is known)."""
    return {"id": command["id"], "tier": command.get("tier"), "status": status, "seconds": 0.0, "outputs": {},
            "intermediates": {}, "graph": None, "build": built, **({"reason": reason} if reason else {})}


def _given(made, more):
    """The check ``made`` with what one render is given beside the block's own (``render``'s ``more``):
    variables over its environment, and directories outside the tree that its run may write.

    A step of a render that counts what ran (``more["coverage"]``) gets the variables that were
    prepared for it before the render began (``_counting``, by the check's name). Nothing is
    prepared here: a step is made when the steps before it have run, and those may write the
    directory of the counts."""
    if not more:
        return made
    env = dict(made.get("env") or {})
    if more.get("coverage") is not None:
        env.update(more["_envs"][made["name"]])
    env.update(more.get("env") or {})
    return {**made, "env": env, **({"_over": more["_over"]} if more.get("_over") else {}),
            "_writable": [*made.get("_writable", []), *(str(path) for path in more.get("writable") or ())]}


def _kinds(tree, made):
    """Who asks a compiler that the recorded render started what it is (product_coverage.absolute's
    ``kind``): its ``--version``, run in ``tree`` as the check ``made`` is run, in the render's own
    sandbox. The path is the project's to choose (it is a record of what its render started), and
    a file it made where the machine keeps it (a cache's store) would else be started as the
    account, with what the job's process holds. None where it cannot be asked so."""
    from . import product_coverage

    def kind(program):
        try:
            sandbox()  # (never outside one)
            probe = {**made, "name": made["name"] + "-compiler-kind", "argv": [program, "--version"], "timeout": 30}
            result = core._run_process(Path(tree), core.limited(probe))
        except (SandboxMissing, OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            return None
        return product_coverage.kind_said(str(result.get("stdout") or "")) if result.get("status") == "passed" else None
    return kind


def _counting(more, checks, compilers=(), kind=None):
    """Prepare a render that counts what ran, BEFORE any of its steps runs: ``more`` ({"coverage":
    the directory of its counts, "writable": [it]}) with what each of ``checks`` (its build steps
    and its command, as ``steps`` and ``check`` make them) is given, for ``_given``. ``compilers``:
    the compilers the recorded render called by a full path (product_coverage.compilers): each
    step's sandbox is asked to show their wrappers where they stand (product_coverage.absolute,
    check_sandbox._over). ``kind``: who asks such a program what it is (``_kinds``: inside the
    sandbox); without it none of them is wrapped.

    The compilers and the interpreter of EACH step are wrapped as that step would find them: the
    wrappers' PATH and PYTHONPATH are built on the environment the step runs with without the
    counting (runtime_guard.check_environment: what a check inherits, without nanolize's own
    root, with the block's variables and the step's over it), never on this process's as it
    stands: a block that names its compiler by a PATH of its own is built by that compiler,
    counted or not. Steps that run with different PATHs get wrappers of their own.

    All of it is written here and nothing later: the render's steps may write that directory, a
    step could leave a link in it, and this process, which is not confined, would write through
    the link."""
    from . import product_coverage, runtime_guard
    paths, envs = [], {}
    for made in checks:
        own = runtime_guard.check_environment(made)
        base = {"PATH": own.get("PATH") or os.defpath,
                **({"PYTHONPATH": own["PYTHONPATH"]} if own.get("PYTHONPATH") else {})}
        if base["PATH"] not in paths:
            paths.append(base["PATH"])
        index = paths.index(base["PATH"])
        envs[made["name"]] = product_coverage.environment(more["coverage"], env=base,
                                                          wrappers="bin" if not index else "bin-%d" % index)["env"]
    more["_paths"], more["_envs"] = paths, envs
    # (Their wrappers lie beside the directory of the counts, where no step of the render writes.)
    more["_over"] = product_coverage.absolute(more["coverage"], compilers or (), more.get("wrapped"), kind) if kind else []
    # Whether the recorded render started a compiler that has no wrapper where it stands: such a one compiles
    # without counts, and what it built would read as code that never ran.
    more["_plain"] = len({os.path.realpath(program) if os.path.isabs(program) else program
                          for program in compilers or ()}) > len(more["_over"])
    return more


def _reader(more, name="gcov"):
    """The gcov that reads the counts of a counted render (``more`` as ``_counting`` prepared it): the
    one on the PATH its steps ran with, which is the one beside the compiler that wrote the counts. A gcov of
    another release reads them wrongly or not at all, and a wrong reading names a function that ran. Where the
    steps ran with PATHs that name different ones, or theirs names none, the answer is a program that does not
    exist: nothing is then read of the compiled code, and nothing is said of it. ``name``: "llvm-cov" for the
    reader of clang's counts, found the same way and, where a PATH does not name it, beside the clang that
    PATH names (a release keeps the two together, and not every machine has the whole release on its PATH)."""
    found = set()
    for path in more.get("_paths") or ():
        program = shutil.which(name, path=path)
        for compiler in ("clang", "clang++") if program is None and name != "gcov" else ():
            real = shutil.which(compiler, path=path)
            beside = Path(os.path.realpath(real)).parent / name if real else None
            if beside is not None and beside.is_file() and os.access(beside, os.X_OK):
                program = str(beside)
                break
        found.add(program)
    # A compiler the build names by a full path: its reader stands beside it, whatever a PATH names.
    kind = "gnu" if name == "gcov" else "clang"
    beside = {str(Path(entry["real"]).parent / name) for entry in more.get("_over") or () if entry.get("kind") == kind}
    beside = {program for program in beside if os.path.isfile(program) and os.access(program, os.X_OK)}
    if beside and found <= {None}:
        found = beside
    elif beside:
        found |= beside
    return found.pop() if len(found) == 1 and None not in found else str(Path(more["coverage"]) / ("no-" + name))


def _cut(result):
    """{"output_truncated": True} of a run that printed more than is kept of a run's output
    (performance_commands.MAX_OUTPUT_BYTES, of both streams together): what was kept is the
    beginning, so the tail a record keeps of it is not the run's end. {} of every other run."""
    return {"output_truncated": True} if result.get("output_truncated") else {}


def _rendered(tree, product, command, *, trace, keep, scratch, limits, tools, deadline, look, name, built, how, before=None,
              more=None, refuse=True, kept=None):
    """One command's render in ``tree`` (see ``render``): its record. ``how``: how it is run
    (``sandbox``). ``before``, for a render that was asked for a trace: the logs of the traced
    build steps, in their order ([] for a block without one), or None where the render cannot be
    traced (no tracer here, or a build step that left no log). ``refuse``: ``render``'s. ``kept``:
    ``render``'s; the keeper runs from before the command's first start until its last has ended.

    The command's run is held to its own time limit and to what the batch has left, whichever is
    less. A render that counts what ran (``more["coverage"]``) is held to what the batch has left
    alone: the command's limit was declared for a run that counts nothing, a counting run is
    slower, and whoever asks for such a render sets the batch's time by it."""
    from . import check_executor
    record = {**_unrun(command, "failed", built), "sandbox": how}
    counting = bool(more) and more.get("coverage") is not None
    left = deadline - time.monotonic()
    if left <= 0:
        return {**record, "status": "timed_out", "reason": "budget_exhausted"}
    # The run asks what its processes held together (core.ASKS_PEAK): the one step that does.
    made = _given({**check(product, command), core.ASKS_PEAK: True,
                   check_executor.TREE: "candidate" if name == "candidate" else "original"}, more)
    log = None
    if trace:
        if before is not None:
            log = Path(scratch) / ("trace-" + command["id"]) / "strace.log"
            log.parent.mkdir(parents=True, exist_ok=True)
            made = _traced(made, log, refuse)
        record["trace"] = "strace" if log is not None else "none"
    replaced = _cleared(tree, command["outputs"])
    if replaced:
        record["replaced"] = replaced  # what stood at an output's path before the run, and was taken away
    # Each limit the command does not name is the render's.
    bounds = {**(limits or {}), **(command.get("limits") or {})}
    keeper = None
    if kept is not None:
        # What the command writes into the tree gets a second name in the render's own files while it runs: a
        # file the command takes away again is still there when the command has ended (product_keep).
        from . import product_keep
        keeper = product_keep.Keeper(tree, Path(scratch) / KEPT / command["id"]).start()
    try:
        for _ in range(SANDBOX_TRIES):
            left = deadline - time.monotonic()  # what the batch has when this run is started
            given = {**made, "timeout": max(made["timeout"], left)} if counting else made
            result, held = commands.started(tree, {**command, **({"limits": bounds} if bounds else {})}, given, left,
                                            gate="product")
            # A run the sandbox program itself ended is no run of the command: it is started again, and where it
            # ends so every time nothing is said of the tree (``verifier_failed``).
            unmade = result["status"] != "passed" and _unmade(result.get("exit_code"), result.get("stdout"), result.get("stderr"))
            if not unmade or deadline - time.monotonic() <= 0:
                break
    finally:
        if keeper is not None:
            kept[command["id"]] = keeper.stop()  # the run has ended: what the system still holds of it is read first
    took = result.get("duration_seconds")
    record["seconds"] = round(took, 3) if isinstance(took, (int, float)) else 0.0
    record["cpus"] = len(held) if held else commands.cores()
    record["exit_code"] = result.get("exit_code")
    if type(result.get(MEMORY_PEAK)) is int:
        # The most megabytes the run's processes held together at one look of the step's launcher (see the
        # module, "What a render holds"): there where a look found any.
        record[MEMORY_PEAK] = result[MEMORY_PEAK]
    if result["status"] != "passed":
        # Which of the two ended a run that ran out of time: the smaller when it was started, the command's own
        # limit or what the batch had left. (A clock read now is read after the run's own temporary files were
        # removed, which takes as long as the run made files.)
        ended = result["status"] == "timed_out" and (counting or left < command["timeout"])
        # A run that was never started: for its own program (not there, not to be run), which is the tree's;
        # or for anything else (the batch was interrupted, the step's launcher left no record), which is the
        # verifier's and says nothing of the tree.
        own = str(result.get("error") or "").startswith(("FileNotFoundError", "PermissionError", "NotADirectoryError"))
        unstarted = ({"reason": "not_started" if own else "verifier_failed"} if result["status"] == "execution_failed"
                     else {"reason": "verifier_failed"} if unmade else {})
        record.update({"status": {"timed_out": "timed_out", core.OVER_LIMIT: "over_limit"}.get(result["status"], "failed"),
                       **({"reason": "budget_exhausted"} if ended else {}), **unstarted,
                       **commands._ended(result),
                       "output_tail": {"stdout": result.get("stdout", "")[-TAIL:], "stderr": result.get("stderr", "")[-TAIL:]},
                       **_cut(result),
                       **({"error": str(result["error"])[:500]} if result.get("error") else {})})
        if log is not None:
            # Of a run that did not pass only this is read from its log, and it does not stay: what the tracer
            # refused a command that ended by its own exit (one that ran out of time, passed a limit or was
            # never started is said as it is, and is not rendered again).
            if record["status"] == "failed" and "reason" not in record:
                record.update(_refused([*before, log]))
            log.unlink(missing_ok=True)
        return record
    # What the command wrote is read in the time ``budget`` counted for it, and never past the batch's end.
    allowed = time.monotonic() + FINGERPRINT_SECONDS
    record["outputs"], record["files"], missing = _outputs(tree, command, tools, keep, min(allowed, deadline))
    if any(entry["why"] == "not_read_in_time" for entry in missing) and deadline < allowed:
        # The batch's end, not the reading's own time, cut it: nothing is said of the command.
        if log is not None:
            log.unlink(missing_ok=True)
        return {**record, "status": "timed_out", "reason": "budget_exhausted", "outputs": {}, "files": {}}
    if missing:
        record.update({"status": "output_missing", "missing": missing, **_cut(result),
                       "output_tail": {"stdout": result.get("stdout", "")[-TAIL:], "stderr": result.get("stderr", "")[-TAIL:]},
                       **(_refused([*before, log]) if log is not None else {})})
    else:
        record["status"] = "rendered"
    names = list(look or ())
    if log is not None:
        from . import product_trace
        try:
            # One graph of the build steps and the command, from their logs in the order they ran.
            record["graph"] = product_trace.graph([*map(str, before), str(log)] if before else str(log), str(tree))
            names = sorted({*names, *_between(record["graph"], set(command["outputs"]))})
        except (OSError, ValueError, RuntimeError, KeyError, IndexError, TypeError) as error:
            record["trace"] = "none"  # a log nothing can be read from: the render stands, untraced
            if record.get("graph") is None:
                # Why, for whoever asked for the trace: the trace's own sentence where the log is one it does not
                # read (TraceError: larger than it follows, cut off), else the kind of the error alone. Nothing
                # of the log itself is in either.
                record["trace_error"] = (str(error) if isinstance(error, product_trace.TraceError)
                                         else "The trace log could not be read (%s)." % type(error).__name__)[:500]
        finally:
            # The log holds the environment of every program the render started: it is read once and goes.
            log.unlink(missing_ok=True)
    record["intermediates"], skipped = _looked(tree, [path for path in names if path not in set(command["outputs"])],
                                               tools, min(allowed, deadline), keep)
    if skipped:
        record["intermediates_left"] = skipped
    return record


def render(tree, product, command_ids, *, trace=False, keep_media=None, scratch, limits=None, tools=None,
           deadline=None, original=None, look=None, hide=(), more=None, refuse=True, kept=None):
    """Render the commands ``command_ids`` of the normalized block ``product`` in ``tree``, a fresh
    export of one side (``side``), where this process runs (see the module):

        {"build": the build's record (performance_commands._built's, with ``where``: the compiler's
                  places of a step that did not pass; of a candidate also what was taken out of its
                  tree, ``products_removed`` and its fellows),
         "commands": {id: {"id", "tier", "status": one of STATUSES, "seconds", "exit_code", "cpus",
                           "memory_peak_mb" (where the run's processes were looked at: see the module),
                           "outputs": {path: fingerprint}, "files": {path: {"sha256", "bytes"}},
                           "intermediates": {path: {"media", "digest", "fingerprint" (video and sound)}},
                           "graph": product_trace.graph's or None, "trace": one of TRACES (where a
                           trace was asked for), "trace_error": why the log of a traced run could not
                           be read into a graph, as a sentence (the trace then is ``none``),
                           "refused": what the tracer refused the build steps and
                           the run (["io_uring"]), where it refused any and the command ended by itself
                           without its film (``failed`` by its own exit, ``output_missing``, or
                           ``build_failed`` by a step's own exit),
                           "build": {"status", "where"},
                           "replaced": the output paths that held something before the run,
                           "missing": [{"path", "why": one of NOT_MADE}], "reason", "limit",
                           "output_tail", "output_truncated": True (where the run printed more than
                           is kept of a run's output: ``output_tail`` is then the end of what was
                           kept, which is the output's beginning, and not the end of the run)}},
         "seconds": what the build and the runs took together,
         "tree": {"compiled": {path: sha256}, "products": [path]}}   # of an original's render

    A command whose build did not pass is ``build_failed`` and nothing of it runs. One whose run
    did not pass is ``failed`` (its own exit; ``reason``: "not_started" where its own program is
    not there or cannot be run, "verifier_failed" where the run was never started for a reason
    that is none of the tree's: an interrupted batch, a launcher that left no record), ``timed_out``
    or ``over_limit``; one that ran and left a declared output unmade is ``output_missing``.
    A run, or a build step, that the sandbox program itself ended before the command (``_unmade``)
    is started again, SANDBOX_TRIES times in all; where it ends so every time the command is
    ``failed`` with the reason "verifier_failed": nothing is said of the tree.
    ``reason``: "budget_exhausted" says that ``deadline`` (monotonic; ``budget`` from now unless
    given) ended it, not its own limit: the smaller of the two when the run was started decides.
    Every record says how its command was run (``sandbox``). SandboxMissing where this process has
    no usable sandbox program: nothing is run.

    ``scratch``: a directory of this render's own outside the tree (the trace's logs). ``refuse``:
    whether the tracer of a traced render refuses what a trace cannot follow (product_trace.wrap's;
    false for the second render of a command that did not render where it was refused). ``limits``:
    {"processes", "memory_mb"} for the build steps and for a command that names none. ``tools``:
    product_video.tools()'s, found here unless given (product_video.ToolMissing where they are not
    there: nothing is run). ``keep_media``: a directory that gets, below the command's id, a copy
    of every output and of every intermediate video or sound file. ``look``: {id: [path]}, the
    intermediate files to fingerprint where the tree holds them after the command. ``hide``:
    paths no build step and no command of the render may read, beside ``keep_media`` and
    ``scratch``, which are always hidden. ``more``: what this one render is given beside the
    block's own, for every build step and every command: {"env": variables over the block's and
    the step's, "writable": directories outside the tree a run may write, "coverage": the
    directory of a render that counts what ran, prepared by ``_counting`` before this is called:
    each step gets the wrappers made for its own environment (``_alone``'s ``coverage``)}.
    ``kept``: a dictionary, for a render that keeps what its commands write while they run: every
    regular file a command writes into the tree then has a second name below ``scratch``/KEPT/id
    (product_keep.Keeper: a thread of this process, outside the sandbox; nothing of the run is
    changed), and the dictionary gets, by the id of each command that was started, what its
    keeper answered (product_keep.Keeper.stop's). None: nothing is kept.

    ``original`` says that the tree is a candidate's: {"compiled", "products"}, the ``tree`` of the
    reference's render of the original. Before the build every compiled file the original did not
    hold with the same bytes goes, and whatever stands at a path the original's build and renders
    created. Without it the tree is the original's, and the answer's ``tree`` says both."""
    from . import confinement, product_video
    tree, began = Path(tree), time.monotonic()
    named = chosen(product, command_ids)
    how = sandbox()  # SandboxMissing: no command of a product is run as the account
    tools = product_video.tools() if tools is None else tools
    deadline = began + budget(product, command_ids) if deadline is None else deadline
    name = "original" if original is None else "candidate"
    answer = {"build": None, "commands": {}, "seconds": 0.0}
    removals, went = [], []
    try:
        if original is None:
            compiled = commands._held(tree, deadline)
        else:
            named_files = []
            removals.append(commands._swept(tree, original.get("compiled") or {}, deadline, named_files))
            went += [{"path": path, "reason": "compiled_file"} for path in named_files]
            named_files = []
            removals.append(commands._without(tree, original.get("products") or (), named_files))
            went = [{"path": path, "reason": "at_a_path_the_build_creates"} for path in named_files] + went
    except TimeoutError:  # the time ended while the tree was read: nothing was built and nothing ran
        answer["commands"] = {command["id"]: _unrun(command, "timed_out", None, "budget_exhausted") for command in named}
        return answer
    before = commands._listed(tree) if original is None else None
    item = {"build": [_given(step, more) for step in steps(product)], "scripts": [], "files": [],
            **({"limits": limits} if limits else {})}
    # A traced render traces its build steps too, each into a log of its own (``_rendered`` reads them with the
    # command's): asked once, on a command that does nothing, whether a run started as these are can be traced.
    logs = None
    if trace and named:
        from . import check_executor
        asked = Path(scratch) / "trace-probe"
        asked.mkdir(parents=True, exist_ok=True)
        first = {**check(product, named[0]), check_executor.TREE: "original" if original is None else "candidate"}
        if _traceable(tree, first, asked, refuse):
            logs = [Path(scratch) / ("trace-build-%d" % number) / "strace.log" for number in range(1, len(item["build"]) + 1)]
            for log in logs:
                log.parent.mkdir(parents=True, exist_ok=True)
            item["build"] = [_traced(step, log, refuse) for step, log in zip(item["build"], logs)]
    # What no build step and no command of this render may read, whatever the process's environment names as
    # private: the media this render keeps, its own files (the trace's log) and what the caller names (the kept
    # reference, the repository the tree was exported from, the trees of other sides). The sandbox hides them
    # (check_sandbox.confine reads the private paths of the context its checks are started from).
    hidden = [Path(path) for path in (*([keep_media] if keep_media is not None else ()), scratch, *hide)]
    for path in hidden[:2 if keep_media is not None else 1]:
        Path(path).mkdir(parents=True, exist_ok=True)  # a path that is not there yet could not be covered
    with confinement.keeping([str(path) for path in hidden]):
        for _ in range(SANDBOX_TRIES):
            built = commands._built(tree, item, name, None, deadline, {}, gate="product")
            # A build step the sandbox program itself ended was no step of the build: the build is run again
            # (its steps from the first: a step that passed is one that can be run twice), and where a step
            # ends so every time nothing is said of the tree.
            unbuilt = built.get("status") == "failed" and _unmade(
                built.get("exit_code"), (built.get("output_tail") or {}).get("stdout"), (built.get("output_tail") or {}).get("stderr"))
            if not unbuilt or deadline - time.monotonic() <= 0:
                break
        if "reason" in built:
            built = {"status": "timed_out", "seconds": 0.0, "steps": [], "reason": built["reason"]}
        built = {**built, "where": built.get("places") or [], **commands.taken_out(removals, went)}
        answer["build"] = built
        short = {"status": built["status"], "where": built["where"]}
        traced = logs or ()  # the logs of the build's steps, as far as a build that did not pass wrote them
        if logs is not None and not all(log.is_file() and log.stat().st_size > 0 for log in logs):
            logs = None  # a build step that left no log: nothing of this render is read from a trace
        try:
            for command in named:
                if built["status"] != "built" and unbuilt:  # the machine's, not the tree's: nothing was built
                    answer["commands"][command["id"]] = _unrun(command, "failed", short, "verifier_failed")
                    continue
                if built["status"] != "built":
                    answer["commands"][command["id"]] = {**_unrun(command, "build_failed", short, built.get("reason")),
                                                         **(_refused(traced) if built["status"] == "failed" else {})}
                    continue
                answer["commands"][command["id"]] = _rendered(
                    tree, product, command, trace=trace, keep=None if keep_media is None else Path(keep_media) / command["id"],
                    scratch=scratch, limits=limits, tools=tools, deadline=deadline, look=(look or {}).get(command["id"]),
                    name=name, built=short, how=how, before=logs, more=more, refuse=refuse, kept=kept)
        finally:
            # A build step's log holds the environment of every program the build started: it goes with the render.
            for number in range(1, len(item["build"]) + 1):
                (Path(scratch) / ("trace-build-%d" % number) / "strace.log").unlink(missing_ok=True)
    if original is None:
        # What a candidate's tree is cleaned by: the compiled files the original's export held, and the paths
        # its build and its renders created (a render is often its own build: it compiles, then it runs).
        answer["tree"] = {"compiled": compiled, "products": commands._products(tree, before)}
    answer["seconds"] = round(time.monotonic() - began, 3)
    return answer


# One batch of renders, where the job's checks run.

def here():
    """What this machine is, as a batch says it of its node (check_worker) and with the
    instruction sets of its processor: the kind of node a product job's renders are held to."""
    from . import check_executor
    return {"machine": platform.machine(), "system": platform.system(), "python": platform.python_version(),
            "cpu": check_executor.cpu_model(), "gpu": check_executor.gpu_models(),
            check_executor.FLAGS: check_executor.cpu_flags()}


def product(root, block, renders, budget, kind=None, limits=None, cpus=None, checks=None, envelopes=None, hide=None):
    """One batch of renders where this process runs it (``send`` hands it over, on a node through
    check_worker):

        {"node": ``here``'s, "sandbox": how every command ran (``sandbox``), "tools": {"version", "build"} | None,
         "seconds", "reason": None or one of REASONS, "detail": a sentence (of ``product_tool_missing``, of
         ``decoder_changed``, where the batches of one sending were made by two decoders: ``send``,
         and of ``sandbox_missing``),
         "renders": {name: ``render``'s answer, or {"reason", "export_error"} where its export could not be made},
         "envelopes": {key: product_tolerance.envelope's, or {"error": a sentence, "unstable": True where the
                             renders differ in more than a tolerance is measured of}}}   # where asked

    ``block``: the normalized product block. ``renders``: [{"name", "commit", "commands": [id],
    "trace": bool, "keep": a directory for the media or None, "original": the reference's ``tree``
    for a candidate's render or None, "look": {id: [path]}, the name of an earlier render of this
    batch (the intermediate files that one found, command by command) or None, "against": what a
    candidate's files are held against where they are not the reference's (``_judged``) or None,
    "decoder" and "kept": the decoder the reference's fingerprints were made by and the kept files
    of the reference, read again where this batch's decoder is another (``_again``), or None,
    "root": another repository than ``root`` or None, "apart": the commands of it whose exports say
    nothing of the render's ``tree`` (``_alone``) or None, "coverage": the files to say of which functions
    did not run, for a render of the original that counts what ran (its answer then has ``coverage``:
    product_coverage.collect's, where the command rendered and the counts could be read; and no
    output, file, intermediate, graph or tree: a render with other compilers is no film of the job's,
    and an entry that asks for counts names none of NO_COUNT, ValueError), or None,
    "compilers": for such a render, the compilers its build names by a full path, which are wrapped where
    they stand (product_coverage.absolute; read with "coverage" alone),
    "confirm": true for a comparison of a job in tolerance mode: a command whose render is outside
    the tolerance by what was measured alone (``outside``) is rendered once more, in a fresh export
    as every render, and its record holds that render's record as ``second``,
    "visual": for a render of the original of a job that asks for visual mode, true (the traced
    first render) or {id: {path: the plan the first render answered of that output}} (a later one),
    and "visual_packs": {id: {path: [the kept packs of the earlier renders]}} or None: the record of
    a command that rendered then has ``visual`` (``_pictures``). A candidate's render is held to
    the reference's pictures where ``against`` names them for an output (its ``visual``: ``_visual``)}],
    rendered one after another, each COMMAND of
    each in an export of its own that is removed when it was read (``_alone``): a render's answer
    is ``render``'s for all of its commands together (``_united``). ``budget``: the seconds all of
    them have together. ``kind``:
    the kind of node the job's renders are held to (the sealed ``node`` of an earlier batch); where
    this machine is another, nothing is rendered (``other_node_kind``). ``limits``: for every build
    step and for a command that names none. ``cpus`` and ``checks`` are the executor's to read
    (what the batch asks the scheduler for) and are not read here. ``hide``: paths no build step
    and no command of any render may read (``render``'s), beside those the batch hides of its own
    accord: the repositories its trees are exported from, what its renders keep, the kept
    files a render is held against or an envelope is measured of, and the kept packs of pictures
    and the pictures a comparison writes for the report (``_unseen``). A job names its own state and
    the original repository here (job_tools.product), so that they are hidden on every way a
    render is started, also where the process that starts it names nothing as private.

    ``envelopes``: {key: [the kept files of one output or segment, one of each render of the
    original]}, measured after the renders (so a batch may measure what it just kept): how much
    the original's own renders differ, frame by frame (product_tolerance.envelope). It is made
    here, with the decoder every fingerprint of the job is made with."""
    from . import check_executor, product_video
    for entry in renders:
        # A render that counts what ran is no render of a reference and no comparison: asked for both, nothing runs.
        other = [key for key in NO_COUNT if entry.get("coverage") is not None and entry.get(key)]
        if other:
            raise ValueError("A render that counts what ran (coverage) keeps nothing, is compared with nothing and is "
                             "not traced: its entry also names " + ", ".join(other))
    began = time.monotonic()
    deadline = began + budget
    answer = {"node": here(), "tools": None, "seconds": 0.0, "reason": None, "renders": {}}
    if isinstance(kind, dict) and not check_executor.same_kind(kind, answer["node"]):
        answer["reason"] = "other_node_kind"
        return answer
    try:
        answer["sandbox"] = sandbox()
    except SandboxMissing as error:
        answer.update(reason="sandbox_missing", detail=str(error))
        return answer
    try:
        tools = product_video.tools()
    except product_video.ToolMissing as error:
        answer.update(reason="product_tool_missing", detail=str(error))
        return answer
    # The decoder every fingerprint of this batch is made by: its release and what it was built of. Two
    # decoders' fingerprints are not compared (product_video.Incomparable), so a job seals this.
    answer["tools"] = _decoder(tools)
    # What no command of any render of this batch may read (``render``'s ``hide``): the repositories the trees
    # are exported from, what the renders keep, and the kept files a render is held against.
    hide = sorted({str(root), *(str(path) for path in hide or ()), *(str(entry["root"]) for entry in renders if entry.get("root")),
                   *(str(entry["keep"]) for entry in renders if entry.get("keep")),
                   *(str(Path(path).parent) for entry in renders for held in (entry.get("against") or {}).values()
                     for reference in held.values() for path in reference.get("media") or ()),
                   *(str(Path(path).parent) for paths in (envelopes or {}).values() for path in paths), *_unseen(renders)})
    for entry in renders:
        answer["renders"][entry["name"]] = _alone(root, block, {**entry, "look": _found(entry.get("look"), answer["renders"])},
                                                  tools, limits, deadline, hide)
    if envelopes:
        from . import product_tolerance
        answer["envelopes"] = {}
        for key, paths in envelopes.items():
            try:
                answer["envelopes"][key] = product_tolerance.envelope([str(path) for path in paths], tools,
                                                                      timeout=_left(deadline))
            except product_tolerance.Unstable as error:  # the renders differ in more than a tolerance is measured of
                answer["envelopes"][key] = {"error": " ".join(str(error).split())[:500], "unstable": True}
            except (OSError, ValueError, TimeoutError, subprocess.SubprocessError) as error:
                answer["envelopes"][key] = {"error": " ".join(str(error).split())[:500]}
    answer["seconds"] = round(time.monotonic() - began, 3)
    return answer


def _ended(deadline):
    """Whether the batch's time (``deadline``, monotonic) has ended: no further render is started then."""
    return time.monotonic() >= deadline


def _left(deadline):
    """The seconds a run of the verifier's decoder may take: what the batch has left (``deadline``,
    monotonic). TimeoutError where nothing is left: no decoder is started then."""
    left = deadline - time.monotonic()
    if left <= 0:
        raise TimeoutError("the batch's time ended before this was measured")
    return max(1.0, left)


def _found(look, renders):
    """A render's ``look`` as paths: where it names an earlier render (one of ``renders``, the
    answers so far), the intermediate files that one found, command by command."""
    if not isinstance(look, str):
        return look
    earlier = (renders.get(look) or {}).get("commands") or {}
    return {name: sorted(record.get("intermediates") or ()) for name, record in earlier.items()}


def _alone(root, block, entry, tools, limits, deadline, hide):
    """One render of a batch (``product``'s ``entry``, its ``look`` as paths): every command of it
    built and rendered in a fresh export of its own, so that nothing an earlier command left is in
    a command's tree. ``render``'s answer for all of them together (``_united``), or {"reason",
    "export_error"} where an export could not be made: the render is then no render.

    A command the entry names ``apart`` adds nothing to the answer's ``tree``: what its export
    held and created cleans no candidate's tree. A job renders the hidden values of its block's
    space so (product_space): which paths such a command wrote is the draw, and a list that held
    them would take the files at exactly those paths out of every candidate's export, where the
    candidate's own render sees which of its files went and the build's record names them. The
    declared outputs of a command are cleared before its run in any case (``_rendered``).

    A traced command that ended by itself without its film where its tracer refused it something
    (its record's ``refused``) is rendered a second time, in a fresh export, traced without the
    refusal, and that render alone is the answer's (see the module: "with ``trace``"). No time is
    asked for it: where the batch's time ends before the second render has said anything of the
    command, the first one's record stands, with its ``refused``."""
    from . import confinement

    def once(name, refuse=True):
        """The command ``name`` built and rendered in a fresh export of its own, and held against the
        reference while its files are there: (``render``'s answer, None), or (None, why its export
        could not be made). ``refuse``: ``render``'s, of a render that is traced."""
        with tempfile.TemporaryDirectory(prefix="nanolize-product-", dir=confinement.scratch()) as directory:
            tree, reason, error = side(directory, entry.get("root") or root, entry["commit"],
                                       min(deadline, time.monotonic() + EXPORT_SECONDS))
            if reason is not None:
                return None, {"reason": reason, **({"export_error": error} if error else {})}
            counted = None
            if entry.get("coverage") is not None:
                # A render that counts what ran (product_coverage): its compilers and its interpreter are wrapped
                # by a directory beside the tree, which the render reads and whose notes it writes.
                from . import product_coverage
                counted = Path(directory) / "coverage"
            # Every step's wrappers are made now, before a step of the project has run (``_counting``).
            given = None if counted is None else _counting({"coverage": counted, "writable": [counted],
                                                            "wrapped": Path(directory) / "wrapped"},
                                                           [*steps(block), check(block, chosen(block, [name])[0])],
                                                           entry.get("compilers"),
                                                           _kinds(tree, check(block, chosen(block, [name])[0])))
            kept = {} if _keeps(entry, name) else None
            found = render(tree, block, [name], trace=bool(entry.get("trace")), keep_media=entry.get("keep"),
                           scratch=Path(directory) / "scratch", limits=limits, tools=tools, deadline=deadline,
                           original=entry.get("original"), look=entry.get("look"), hide=hide, more=given, refuse=refuse,
                           kept=kept)
            had = _Had(tree, (kept or {}).get(name))  # where a file of a plan is read from now on
            if counted is not None and ((found.get("commands") or {}).get(name) or {}).get("status") == "rendered":
                # While the tree is there: the counts lie beside the objects in it. What cannot be read, or not
                # in the batch's time, is no hint (gcov is held and timed: product_coverage._counts).
                try:
                    found["coverage"] = product_coverage.collect(tree, counted, entry["coverage"], gcov=_reader(given),
                                                                 deadline=deadline, llvm_cov=_reader(given, "llvm-cov"),
                                                                 wrapped=given["_over"], unwrapped=given["_plain"])
                except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
                    found["coverage_error"] = (type(error).__name__ + ": " + " ".join(str(error).split()))[:300]
            if counted is not None:
                # Its compilers and its interpreter were not a render's own: what it wrote is no film of the job's.
                # Its answer says how each command ended and what it printed, and holds nothing that a reference
                # is made of or a candidate is compared with or cleaned by.
                found.pop("tree", None)
                for record in (found.get("commands") or {}).values():
                    record.update(outputs={}, files={}, intermediates={}, graph=None, counted=True)
            if entry.get("visual"):  # while the tree is there: the pictures its encoder read, and its step again
                _pictures(tree, block, name, found, entry, directory, tools, limits, deadline, hide, had)
            if entry.get("against"):  # while the render's files are still there
                _judged(tree, found, entry["against"], tools, deadline)
                # ... and last: the pictures, and the film held to them (the step is run again beside the tree).
                _visual(tree, block, found, entry["against"], directory, tools, limits, deadline, hide, had)
        return found, None

    joined = None
    for name in entry["commands"]:
        found, failed = once(name)
        if failed is None and ((found.get("commands") or {}).get(name) or {}).get("refused") and not _ended(deadline):
            # A traced command that ended by itself without its film, and whose tracer refused it a call a trace
            # cannot follow: it may be a program that cannot do without. It is rendered once more, in a fresh export
            # as every render (what the first run left is not there), traced without the refusal, and what is said
            # of the command is what that render says: of one that fails for a reason of its own, what was said
            # before a tracer refused anything; of one that renders, a graph that names what the trace did not
            # follow. An export that cannot be made a second time, or a batch whose time ends in the second render,
            # leaves the first alone: it is a render of the command, and it failed.
            again, unmade = once(name, refuse=False)
            if unmade is None and ((again.get("commands") or {}).get(name) or {}).get("reason") != "budget_exhausted":
                again["seconds"] = round(again.get("seconds", 0.0) + found.get("seconds", 0.0), 3)  # (both took the batch's time)
                found = again
        if failed is not None:
            return failed
        record = (found.get("commands") or {}).get(name) or {}
        if entry.get("confirm") and record.get("status") == "rendered" and not _ended(deadline) and outside(
                judged.get("tolerance") for judged in (record.get("judged") or {}).values()):
            # Outside the tolerance by what was measured, and by nothing firmer: one draw of the original's own
            # chance may lie that far (``outside``). The command is rendered once more, in a fresh export as every
            # render, and its record holds the second render's beside its own: who compares decides by both. An
            # export that cannot be made a second time, or a batch whose time has ended, leaves the first alone.
            again, _ = once(name)
            if again is not None and name in (again.get("commands") or {}):
                record["second"] = again["commands"][name]
                found["seconds"] = round(found.get("seconds", 0.0) + again.get("seconds", 0.0), 3)
        _again(found, entry.get("kept"), entry.get("decoder"), tools, deadline)
        if name in (entry.get("apart") or ()):
            found.pop("tree", None)
        for record in found.get("commands", {}).values():
            # What this command's export took in all: its build, its run and the reading of what it wrote (a
            # render's ``seconds`` are those of all its commands together).
            record["render_seconds"] = found.get("seconds", 0.0)
        joined = _united(joined, found)
    return joined if joined is not None else {"build": None, "commands": {}, "seconds": 0.0}


def _united(first, second):
    """Two answers of ``render`` for commands of one render, each rendered in an export of its
    own, as one answer (``first`` may be None): the commands of both; ``build``: the record of a
    build that did not pass, else the first one's (the same steps on the same commit); ``tree``
    (of an original): the compiled files of the export and every path a build or a command of
    either created; ``seconds`` together. An answer that is no render ({"reason"}: its export
    could not be made) stands for both."""
    if first is None or "commands" not in second:
        return second
    if "commands" not in first:
        return first
    builds = [found.get("build") for found in (first, second)]
    united = {**first, "build": next((build for build in builds if build and build.get("status") != "built"), None)
              or builds[0] or builds[1],
              "commands": {**first["commands"], **second["commands"]},
              "seconds": round(first.get("seconds", 0.0) + second.get("seconds", 0.0), 3)}
    trees = [found["tree"] for found in (first, second) if "tree" in found]
    if trees:
        united["tree"] = {"compiled": {name: digest for tree in trees for name, digest in tree["compiled"].items()},
                          "products": sorted({name for tree in trees for name in tree["products"]})}
    return united


# Whether two renders of one command are the same film: one rule, for the freeze of a job (job_tools.product) and
# for the trial before a job (product_trial), so that what the trial says of a block is what the freeze finds.

def held(record):
    """The files of a command's render (a record of ``render``) that another render of it is held
    to: {path: fingerprint} of its outputs and of its segments, the intermediate video and sound
    files. A picture among the intermediates is kept by the digest of its bytes and is no segment:
    its pixels are no frames of the film."""
    return {**record["outputs"], **{path: entry["fingerprint"] for path, entry in record["intermediates"].items()
                                    if "fingerprint" in entry}}


def alike(first, second):
    """How two fingerprints of one file of two renders stand to each other: "equal" (one film),
    "tolerable" (they differ only in what was decoded: the same container and streams, as many
    units at the same times), or "apart" (their structure or their times differ, another decoder
    made one of them, or the second render has no such file: ``second`` None)."""
    from . import product_video
    if second is None:
        return "apart"
    if first["digest"] == second["digest"]:
        return "equal"
    try:
        found = product_video.compare(first, second)
    except product_video.Incomparable:
        return "apart"
    return "apart" if found["structure"] or any(entry["timing"] or entry["units"][0] != entry["units"][1]
                                                for entry in found["streams"]) else "tolerable"


def _decoder(tools):
    """The decoder ``tools`` (product_video.tools's) as a batch says it and a job seals it: its
    release and what it was built of."""
    return {"version": tools["version"], **({"build": tools["build"]} if tools.get("build") else {})}


def _again(found, kept, sealed, tools, deadline):
    """Where the decoder of this batch is not the one the reference's fingerprints were made by
    (``sealed``: {"version", "build"}), fingerprint the KEPT files of the reference again, with
    this batch's decoder: two decoders' fingerprints are not compared, and a job whose decoder
    was replaced would else never compare again. ``kept``: {id: {path: {"media": [the kept file
    of each render of the original], "sha256": [the digest of the bytes the reference recorded of
    each], or none (an intermediate: only where a difference lies is read from it)}}}. A
    command's record in ``found`` gains ``reference``: {path: [the fingerprint of each kept
    file, or {"error": a sentence} for one that is not the recorded bytes, does not decode, or
    was not read in the batch's time]}. Nothing where the decoders are the same."""
    if not sealed or not kept or _decoder(tools) == sealed:
        return
    for name, record in (found.get("commands") or {}).items():
        read = {}
        for path, reference in (kept.get(name) or {}).items():
            read[path] = []
            for index, media in enumerate(reference.get("media") or ()):
                try:
                    recorded = (reference.get("sha256") or [])[index:index + 1]
                    if recorded and commands._digest(str(media)) != recorded[0]:
                        raise ValueError("the kept file is not the bytes the reference recorded")
                    read[path].append(_fingerprint(Path(media), tools, deadline, Path(media).parent))
                except TimeoutError:
                    read[path].append({"error": "not read in the time the batch had"})
                except (OSError, ValueError, subprocess.SubprocessError) as error:
                    read[path].append({"error": " ".join(str(error).split())[:500]})
        if read:
            record["reference"] = read


def _judged(tree, found, against, tools, deadline):
    """Hold the files of a candidate's render ``found`` (``render``'s answer, of the tree ``tree``)
    against the reference's, where they are another film: ``against`` is {id: {path: {"digests":
    the digests of the reference's fingerprints of that file, "media": [the kept file of each
    render of the original], "sha256": [the digest of the bytes the reference recorded of each]
    or none, "envelope": the original's own differences or None}}}. A command's
    record gains ``judged``: {path: {"magnitude": {"frames", "frames_differing", "first",
    "largest_mean", "largest_step"} (product_video.magnitude against the first render of the
    original: how many frames differ, the first of them, the largest mean and the largest single
    step of a plane), "tolerance": product_tolerance.judge's (where there is an envelope)}}, each
    {"error": a sentence} where it could not be measured. A file whose fingerprint is the
    reference's is not in it, and nothing is measured once ``deadline`` has passed. This runs
    where the render ran, with the decoder that made every fingerprint of the job, and only here
    is a candidate's film at hand: nothing of it is kept."""
    from . import product_video
    for name, record in (found.get("commands") or {}).items():
        judged = {}
        for path, reference in ((against or {}).get(name) or {}).items():
            fingerprint = record["outputs"].get(path) or (record["intermediates"].get(path) or {}).get("fingerprint")
            if fingerprint is None or fingerprint["digest"] in reference["digests"] or time.monotonic() >= deadline:
                continue
            made, entry = str(Path(tree) / path), {}
            try:
                # The kept film is measured against only where it is the bytes the reference recorded of it.
                if reference.get("sha256") and commands._digest(str(reference["media"][0])) != reference["sha256"][0]:
                    raise ValueError("the kept film is not the bytes the reference recorded: nothing is measured against it")
                frames = product_video.magnitude(str(reference["media"][0]), made, tools, timeout=_left(deadline))
                differing = [index for index, (_, largest) in enumerate(frames) if largest > 0]
                entry["magnitude"] = {"frames": len(frames), "frames_differing": len(differing),
                                      "first": differing[0] if differing else None,
                                      "largest_mean": max((mean for mean, _ in frames), default=0),
                                      "largest_step": max((largest for _, largest in frames), default=0)}
            except (OSError, ValueError, TimeoutError, subprocess.SubprocessError) as error:
                entry["magnitude"] = {"error": " ".join(str(error).split())[:500]}
            if reference.get("envelope") is not None:
                from . import product_tolerance
                try:
                    entry["tolerance"] = product_tolerance.judge(reference["envelope"], [str(item) for item in reference["media"]],
                                                                 made, tools, timeout=_left(deadline))
                except (OSError, ValueError, TimeoutError, subprocess.SubprocessError) as error:
                    entry["tolerance"] = {"error": " ".join(str(error).split())[:500]}
            judged[path] = entry
        if judged:
            record["judged"] = judged


# Visual mode (see the module): the pictures an encoder step read, kept and measured, and that step run again.

def _stands(tree, name):
    """The file at the path ``name`` of ``tree`` where it is a regular file of the tree behind no
    link (what ``_looked`` asks of an intermediate), else None: this process is outside every
    sandbox, and reads nothing of a render that a link leads to. A file in a directory that is
    closed to this process does not stand either: what a render closed is the render's doing and
    never the machine's, so it is a file the render lacks and not an error of the look."""
    try:
        target = Path(tree) / _inside(name)
        plain = not _behind_a_link(tree, name) and not target.is_symlink() and target.is_file()
    except (ValueError, PermissionError):
        return None
    return target if plain else None


def _keeps(entry, name):
    """Whether the render of the command ``name`` that the entry ``entry`` of a batch asks for keeps
    what the command writes while it runs (``render``'s ``kept``): the traced first render of an
    original that is asked for its pictures (``visual`` true: which files its plan names is still
    to be found), and a later render of the original or a candidate's where the plan of one of
    the command's outputs says that the first render's files had to be kept (``kept``:
    ``_packed``). No other render does: one whose reference left its pictures in the tree, or
    was sealed before there was a keeper, runs as it did then, and its tree alone is searched."""
    asked, plans = entry.get("visual"), []
    if asked is True:
        return bool(entry.get("trace"))
    if isinstance(asked, dict) and isinstance(asked.get(name), dict):
        plans += asked[name].values()
    held = (entry.get("against") or {}).get(name)
    for reference in held.values() if isinstance(held, dict) else ():
        visual = reference.get("visual") if isinstance(reference, dict) else None
        plans.append(visual.get("plan") if isinstance(visual, dict) else None)
    return any(isinstance(plan, dict) and plan.get("kept") is True for plan in plans)


def _folders(top, directory):
    """The names of the directories in the directory ``directory`` ("" for the top) of the tree
    ``top``, where that is a directory of it behind no link; a link is none of them. Nothing
    where it is no such directory, or closed to this process."""
    try:
        if directory and _behind_a_link(top, os.path.join(_inside(directory), "any")):
            return []
        with os.scandir(Path(top) / directory) as entries:
            return [entry.name for entry in entries if entry.is_dir(follow_symlinks=False)]
    except (OSError, ValueError):
        return []


class _Had:
    """What a finished render has for whoever reads the files of a plan (``_pictures``,
    ``_visual``): its tree ``tree``, and what its keeper kept of the files its command wrote
    and took away again (``kept``: the keeper's answer, product_keep.Keeper.stop's; None for a
    render that had no keeper). The one place that says where a file of a plan is read.

    ``cause``: why a file that is not found may have been written all the same, else None: the
    keeper's sentence where it was not complete (nothing is read from the store of such a
    keeper: what it has may be short, and "not complete" is never read as "all kept").
    ``at``: {a declared output: {a path of its plan: the file it is read from}}, written by who
    packed that output's pictures (``_packed``, ``_within``) with what ``find`` answered then:
    the very files that were packed and measured, which its encoder step is run on afterwards.
    Each output has its own: two outputs of one command may name the same path, and what a
    later ``find`` answers for one says nothing of what was measured for the other."""

    def __init__(self, tree, kept=None):
        complete = isinstance(kept, dict) and kept.get("complete") is True
        self.tree, self.store, self.at = tree, kept["store"] if complete else None, {}
        self.cause = None if kept is None or complete else str(kept.get("cause") or "its keeper was not complete")

    def file(self, name):
        """The file a finished render has at the path ``name``: the regular file of the tree behind
        no link where it stands (``_stands``: what was asked before there was a keeper, and still
        the first that is asked), else the file that was kept at that path; None where neither is."""
        return _stands(self.tree, name) or (None if self.store is None else _stands(self.store, name))

    def find(self, paths, elsewhere=True):
        """Where the files ``paths`` of a plan are in what the render has: ({path: the file}, [the
        paths of the files that are not there], {a directory of the plan: [the directories that
        each hold all its files, as different files]}), product_keep.places' three. ``elsewhere``:
        whether a directory of the plan that holds not all of its files under their own paths is
        looked for under another name, in the tree and in what was kept (every render but the
        first of an original, whose plan is read under its own paths alone)."""
        from . import product_keep

        def has(name):
            target = self.file(name)
            if target is None:
                return None
            found = os.lstat(target)
            return found.st_dev, found.st_ino  # (two names of one file say the same)

        def folders(directory):
            tops = (self.tree, self.store) if elsewhere else ()
            return {name for top in tops if top is not None for name in _folders(top, directory)}

        places, missing, doubled = product_keep.places(list(paths), has, folders)
        return {path: self.file(place) for path, place in places.items()}, missing, doubled

    def said(self):
        """{"said": the sentence of ``cause``} for the record of a first render, {} where there is none."""
        return {} if self.cause is None else {"said": "the files the render took away before it ended were not all kept: "
                                              + self.cause}

    def unkept(self):
        """RuntimeError where the render's keeper kept not all (``cause``): whether the render wrote a
        file that is not found is then not known, which is the machine's and says nothing of the render."""
        if self.cause is not None:
            raise RuntimeError("what the render wrote and took away again was not all kept (%s): nothing is said of a "
                               "file that is not found" % self.cause)


def _files(had, plan, first):
    """Where a render of the original has the files of ``plan``, its pictures and the other files
    of its step (``_packed``): ({path: the file}, None), or (None, why they are not all there:
    {"why": "pictures_unreadable" where a picture is among them, else "no_encoder_command"}).
    ``first``: the plan is the render's own, read under its own paths (``_Had.find``); its why
    is then what the tree gives, with the keeper's cause beside it where the keeper kept not all
    (``_Had.said``). Of a later render the files that are not there are said where the plan says
    ``kept`` or a directory is there twice (``_lacking``; a plan whose render left its files
    says the bare code, as it always did); RuntimeError where its keeper kept not all
    (``_Had.unkept``): that is the machine's."""
    at, missing, doubled = had.find([*plan["pictures"], *plan["inputs"]], not first)
    if not missing and not doubled:
        return at, None
    why = {"why": "pictures_unreadable" if any(path not in at for path in plan["pictures"]) else "no_encoder_command"}
    if first:
        return None, {**why, **had.said()}
    had.unkept()
    return None, {**why, **({"said": _lacking(missing, doubled)} if doubled or plan.get("kept") is True else {})}


def _lacking(missing, doubled):
    """One sentence of the files of a plan that a render of the original does not have (``_Had.find``'s
    ``missing`` and ``doubled``): the first NAMED of them and how many there are, and the first
    directory that is there under more than one name with different files."""
    said = []
    if missing:
        said.append("%d of the files the encoder step read are not there, under their own paths or together in a "
                    "directory of another name: %s" % (len(missing), ", ".join(missing[:NAMED])))
    for directory in sorted(doubled)[:1]:
        said.append("the files of %s are there in more than one directory, as different files: %s"
                    % (directory or "the tree's top", ", ".join(doubled[directory][:NAMED])))
    return "; ".join(said)


def _unmeasured(error):
    """What a record says where ``error`` kept something from being measured: its kind and words in one bounded line."""
    return {"error": (type(error).__name__ + ": " + " ".join(str(error).split()))[:500]}


def _kind(had, tools, deadline):
    """What product_encode.plan asks of a path of a finished render (``had``: ``_Had``): the kind of
    media the file there is after the render (product_video.is_media), product_encode.OTHER for
    a file that is there and is no media, None for what is no regular file of the tree and was
    not kept either."""
    from . import product_encode, product_video

    def kind(name):
        target = had.file(name)
        return None if target is None else (product_video.is_media(str(target), tools, timeout=min(60.0, _left(deadline)))
                                            or product_encode.OTHER)
    return kind


def _rows(reference, mine, pictures, tools, deadline):
    """product_visual.measure of two packs of ``pictures`` pictures each, the kept one and the
    tree's: a row for every picture. Fewer rows are no measurement (MediaError): a pack that
    ends early would else be held by the pictures it still has."""
    from . import product_video, product_visual
    rows = product_visual.measure(str(reference), str(mine), tools, timeout=_left(deadline))
    if len(rows) < pictures:
        raise product_video.MediaError("%d of %d pictures were measured: that is no measurement" % (len(rows), pictures))
    return rows


def _encoded(tree, block, command, plan, output, name, directory, tools, limits, deadline, hide, inputs=None, at=None):
    """The planned encoder step of the film at ``output`` run again on the pictures of ``tree``
    (product_encode.again, in a stage beside the export, ``directory``/ENCODER, where no command of
    a render writes; the tree is not changed): its answer, with the fingerprint of the film the step
    wrote where it wrote one. ``name``: whose tree it is. ``inputs``: the kept copies of the other
    files the original's step read (product_encode.copies'), which the step is run with; None for a
    reference that kept none (they are then the tree's own). ``at``: {path: the file}, where the
    render has the plan's pictures (``_Had.at``'s of this output: the very files that were packed
    and measured); without it they are the tree's at their own paths. ``render`` keeps its commands from what it
    hides only while it runs, and this step is started after it returned: so the step is told
    here what it may not read (``hide``: what the batch hides from every command, what the render
    kept and the kept packs; and the render's own files beside its export, ``directory``: its
    scratch and the packs that are not kept). RuntimeError where the step's end says nothing of
    the tree: the batch's time ended it, the sandbox program itself did, or what it wrote was not
    read in the time it had."""
    from . import product_encode
    _left(deadline)  # TimeoutError: no step is started once the batch's time has ended
    said = product_encode.again(tree, block, command, plan, output, stage=Path(directory) / ENCODER, limits=limits,
                                deadline=deadline, tools=tools, name=name, inputs=inputs, at=at,
                                hide=[*hide, Path(directory) / "scratch", Path(directory) / PICTURES])
    why = said.get("reason") if said.get("reason") in ("budget_exhausted", "verifier_failed") else \
        "not_read_in_time" if said.get("why") == "not_read_in_time" else None
    if why is not None:
        raise RuntimeError("the encoder step was not run again to its end (%s): nothing is said of the film" % why)
    return said


def _unrepeated(said, own):
    """What an output's record keeps, for the owner, of an encoder step that did not write the
    render's own film again (``said``: product_encode.again's answer; ``own``: the fingerprint of
    the render's film): the answer with the digest of the new film's fingerprint in the place of
    the fingerprint and, where it wrote a film, how that differs from the render's (``compared``:
    product_video.compare's, counts and numbers)."""
    from . import product_video
    told = {key: value for key, value in said.items() if key != "fingerprint"}
    if isinstance(said.get("fingerprint"), dict):
        told["digest"] = said["fingerprint"].get("digest")
        try:
            told["compared"] = product_video.compare(own, said["fingerprint"])
        except ValueError:
            pass  # two fingerprints that are not compared: the digests say that they differ
    return told


def _packed(tree, record, plan, earlier, output, target, tools, deadline, had=None):
    """One declared output's part of ``_pictures`` before the encoder step is run again: its record
    with ``repeatable`` false, or {"why"}. ``plan``: True (it is read from the render's graph), the
    plan a first render answered, or None (it answered none). ``earlier``: the kept packs of the
    earlier renders. ``target``: where the pack is written, which holds nothing yet. ``had``:
    what the render has (``_Had``; the tree alone without it).

    The plan of a first render is read under its own paths, in the tree and in what was kept;
    where a file of it did not stand in the tree when the render ended, the plan says so
    (``kept``: true), and that word, sealed with the plan, is what gives every later render of
    the job a keeper (``_keeps``). A later render's files are looked for under the plan's own
    paths and in the one directory of another name that holds them (``_Had.find``)."""
    from . import product_encode, product_visual
    had = _Had(tree) if had is None else had
    _left(deadline)  # TimeoutError: nothing is measured once the batch's time has ended
    first = plan is True
    if plan is True:  # (a render that was not traced has no graph, and its plan says so: ``no_trace``)
        plan = product_encode.plan(record.get("graph"), output, _kind(had, tools, deadline))
    if not isinstance(plan, dict):
        return {"why": "no_trace"}  # a later render that is given no plan of the first: none was traced for it
    if "why" in plan:
        # (with what the plan says beside its reason: of ``no_trace``, what the trace did not follow; and of a
        # first render whose trace log could not be read, why it could not: ``said``, as of pictures that
        # could not be packed)
        return {**plan, **({"said": record["trace_error"]} if first and not record.get("graph") and record.get("trace_error") else {})}
    at, lacks = _files(had, plan, first)
    if lacks is not None:
        return lacks
    had.at[output] = at  # the files this output is packed from, and its step is run on afterwards (``_pictures``)
    if first and any(_stands(tree, path) is None for path in at):
        plan = {**plan, "kept": True}  # a file of the plan was read from what was kept: every later render is kept too
    pictures = [at[path] for path in plan["pictures"]]
    inputs = product_encode.digests(tree, plan["inputs"], at)
    if None in inputs.values():
        return {"why": "no_encoder_command"}
    try:
        pack = product_visual.pack([str(path) for path in pictures], str(target), tools, timeout=_left(deadline))
    except product_visual.Unreadable as error:
        _left(deadline)  # (TimeoutError: pictures the batch's end kept from being packed are not unreadable ones)
        return {"why": "pictures_unreadable", "said": _unmeasured(error)["error"]}
    own = []
    for other in map(Path, earlier):
        # A kept pack is the verifier's own file: where it is no regular file any more, nothing is measured
        # against it, and how far the original's own renders lie apart is not known.
        if other.is_symlink() or not other.is_file():
            raise ValueError("the kept pictures of an earlier render are no file: the original's own differences are not known")
        if commands._digest(str(other)) != pack["sha256"]:
            own.append(product_visual.own([_rows(other, target, pack["pictures"], tools, deadline)]))
    return {"plan": plan, "pack": pack, "inputs": inputs, "repeatable": False, "own": own}


def _pictures(tree, block, name, found, entry, directory, tools, limits, deadline, hide, had=None):
    """The freeze's side of visual mode: what the render ``found`` (``render``'s answer) of the
    original's command ``name`` says of the pictures its encoder read, where the render's entry
    asks for them (``entry["visual"]``) and the command rendered, while its ``tree`` is there (the
    export in ``directory``). The command's record gains

        "visual": {the path of a declared output:
                   {"plan": product_encode.plan's, "pack": product_visual.pack's answer,
                    "inputs": {path: sha256}, "repeatable": True, "own": [{figure: reading}, ...]}
                   | {"why": a code, "unseen": [kinds] (of ``no_trace``, where a trace did not follow)}
                   | {"error": a sentence}}

    ``plan``: of the traced first render (``visual`` true) what its graph says of the step that
    wrote the film; of a later render the plan the first answered (``visual``: {id: {path: plan}}).
    ``pack``: the pictures of the plan, which have to be regular files of the tree behind no link
    or files the render's keeper kept (``had``: ``_Had``, which says where each file of a plan is
    read; the tree alone without it),
    packed into one file in the render's keep directory (``keep``/id/product_visual.kept_name). A
    render that keeps nothing packs them beside its export, for the pack's facts and its digest
    alone: that file goes with the export. ``inputs``: the digest of every other file of the tree
    the step read or started; a copy of each, bytes and mode, is kept beside the pack
    (``keep``/id/product_encode.kept, product_encode.keep; ``modes``: {path: the copy's permission
    bits}), and the step is run again with those copies, here and at every comparison. ``own``: for each kept pack of an earlier render
    (``visual_packs``) that is not this pack's bytes, the largest reading of each figure between
    the two (product_visual.own): how far the original's own renders lie apart at these pictures;
    a pack of the same bytes adds nothing. ``repeatable``: the encoder step, run again LAST on
    the tree's pictures (beside the tree, which it does not change: ``_encoded``) ENCODES times,
    each in a stage of its own, wrote a film with the fingerprint of the render's own EVERY time.
    One run would pass an encoder that writes the same film most of the time, and a candidate's
    film would then be refused whenever it did not; the first run that writes another film, or
    none, ends it, and no further one is started. Only of a film that was carried to its declared
    place after the step wrote it (the plan's ``film``) is the step run on after it wrote another
    film: where every run writes the same other film, the step repeats and what carried the film
    changed it (``film_changed``).

    ``why``, where the film cannot be held by its pictures: the plan's own (product_encode.WHYS,
    with what the plan says beside it: of ``no_trace``, ``unseen``, the kinds of work a traced render
    did that a trace does not follow; and of a first render whose trace log could not be read,
    ``said``: why it could not, the record's ``trace_error``); ``no_trace`` for a first render that was not traced and
    for a later one that is given no plan; ``pictures_unreadable`` (a picture is no regular file
    of the tree any more and was not kept, or they cannot be packed: ``said``);
    ``no_encoder_command`` (another file the step read is no such file any more); of a plan
    that says ``kept``, ``said`` names the files that are not there (``_files``), and of a first
    render whose keeper kept not all it is the keeper's cause; ``encoder_not_repeatable`` and
    ``film_changed`` (``encoder``: what the first run of the step that did not write the render's
    film said, ``_unrepeated``). ``error``: it could not be found out here (a decoder that did not run, a
    packing that did not do its work and says nothing of the pictures: no room, a signal; a kept
    pack that is no file, a file where the
    pack is to stand, a file the step read that could not be kept as it was recorded, no time
    left, a later render whose keeper was not complete and that lacks a file). None of it
    changes what the render is: the record stands, and the pack of an output
    that is not held by its pictures does not stay, nor the copies beside it."""
    from . import product_encode, product_visual
    record = (found.get("commands") or {}).get(name) or {}
    if record.get("status") != "rendered":
        return
    had = _Had(tree) if had is None else had
    command, asked = chosen(block, [name])[0], entry["visual"]
    keep = Path(entry["keep"]) / name if entry.get("keep") else Path(directory) / PICTURES
    record["visual"] = visual = {}
    for output in command["outputs"]:
        target, beside = keep / product_visual.kept_name(output), keep / product_encode.kept(output)
        if target.is_symlink() or target.exists():
            visual[output] = {"error": "a file stands where the pictures of this output are kept"}
            continue
        if beside.is_symlink() or beside.exists():
            visual[output] = {"error": "a file stands where the other files of this output's encoder step are kept"}
            continue
        plan = True if asked is True else (asked.get(name) or {}).get(output) if isinstance(asked, dict) else None
        try:
            visual[output] = _packed(tree, record, plan, ((entry.get("visual_packs") or {}).get(name) or {}).get(output) or (),
                                     output, target, tools, deadline, had)
            if plan is True and visual[output].get("why") in UNKEPT:
                visual[output].update(had.said())  # (the pictures may be among what the render took away and was not kept)
            if "pack" in visual[output]:  # with the pack, the other files its step read: what every later run is given
                visual[output]["modes"] = product_encode.keep(tree, visual[output]["plan"], visual[output]["inputs"], beside,
                                                              had.at[output])
        except UNMEASURED as error:
            visual[output] = _unmeasured(error)
        if "pack" not in visual[output]:
            _dropped(target, beside)
    for output, answer in list(visual.items()):  # LAST: each step is run again beside the tree, on its pictures
        if "pack" not in answer:
            continue
        beside = keep / product_encode.kept(output)
        try:
            unlike = []  # the runs that did not write the render's film
            for _ in range(ENCODES):  # every one has to write the render's film; the first that does not ends it
                said = _encoded(tree, block, command, answer["plan"], output, "original", directory, tools, limits, deadline,
                                [*hide, *([entry["keep"]] if entry.get("keep") else ()), *_unseen([entry])],
                                inputs=product_encode.copies(beside, answer["plan"]), at=had.at[output])
                if said.get("status") == "encoded" and said["fingerprint"]["digest"] == record["outputs"][output]["digest"]:
                    continue
                unlike.append(said)
                # ... but for a film that was carried into place: whether the step writes that other film again
                if not answer["plan"].get("film") or said.get("status") != "encoded":
                    break
        except UNMEASURED as error:
            visual[output] = _unmeasured(error)
        else:
            if not unlike:
                answer["repeatable"] = True
                continue
            films = [said["fingerprint"]["digest"] for said in unlike if said.get("status") == "encoded"]
            changed = answer["plan"].get("film") and len(films) == ENCODES and len(set(films)) == 1
            visual[output] = {"why": "film_changed" if changed else "encoder_not_repeatable",
                              "encoder": _unrepeated(unlike[0], record["outputs"][output])}
        _dropped(keep / product_visual.kept_name(output), beside)


def _dropped(pack, beside):
    """Take away what a render kept of an output that is not held by its pictures: the pack at
    ``pack`` and the copies of the encoder step's other files in ``beside``, with the directory
    above them where nothing else is kept in it."""
    Path(pack).unlink(missing_ok=True)
    shutil.rmtree(beside, ignore_errors=True)
    try:
        Path(beside).parent.rmdir()
    except OSError:
        pass  # (other outputs' copies are there, or it never was)


def _within(tree, output, reference, mine, tools, deadline, had=None):
    """One output's part of ``_visual`` before the encoder step is run again: its verdict with
    ``film`` None. Of a verdict whose pictures were measured (it has ``figures``) that means the
    step is still to say whether the film is held. Of one that was not (``missing``, ``facts``) it
    is the last word: the pictures already say that the candidate is different, the step is not
    run on them, and nothing is said of the film. ``reference``: what ``against`` holds of the
    output. ``mine``: where the candidate's pictures are packed. ``had``: what the candidate's
    render has (``_Had``; the tree alone without it)."""
    from . import product_encode, product_visual
    had = _Had(tree) if had is None else had
    visual = reference["visual"]
    plan, packs, sums = visual["plan"], [Path(pack) for pack in visual["packs"]], list(visual["sha256"])
    _left(deadline)  # TimeoutError: nothing is measured once the batch's time has ended
    # Every kept pack is measured against only where it is the bytes the contract recorded of it (the digest of a
    # regular file: no link is followed, and what cannot be read has none).
    if not packs or len(packs) != len(sums) or any(commands._digest(str(pack)) != recorded for pack, recorded in zip(packs, sums)):
        raise ValueError("the kept pictures are not the bytes the reference recorded: nothing is measured against them")
    more = {"film": None, "missing": [], "nearest": None, "similarity": None, "evidence": []}
    unmeasured = {"within": False, **more}
    # What the encoder step read or started beside the pictures (a list, a table, the sound, a script) is the
    # ORIGINAL's, kept with its render (``copies``): the step is run with those whatever the candidate's tree holds
    # at their paths, and the candidate's film is held to the film that step writes. So the candidate's own files
    # are not looked at here. Each kept copy is used only where it is what the reference recorded of it (its bytes
    # and its mode), as a pack is: ValueError, and nothing is said of the candidate.
    copies = visual.get("copies")
    if copies is not None:
        product_encode.held(copies, visual["inputs"], visual.get("modes"))
    else:
        # A reference that was frozen before those files were kept: the step can only be run with the candidate's
        # own. Where they are not the original's bytes it would not be the original's step, and nothing is run.
        held = product_encode.digests(tree, sorted(visual["inputs"]))
        changed = sorted(path for path, recorded in visual["inputs"].items() if held.get(path) != recorded)
        if changed:
            return {**unmeasured, "film": {"held": False, "why": "input_changed", "paths": changed[:NAMED]}}
    at, missing, doubled = had.find(plan["pictures"])
    if missing or doubled:  # paired by path: a picture the candidate lacks is measured by nothing
        return {**unmeasured, **_absent(had, plan, at, doubled)}
    had.at[output] = at  # the files that are packed and measured now, and the step is run on afterwards (``_visual``)
    pictures = [at[path] for path in plan["pictures"]]
    try:
        packed = product_visual.pack([str(path) for path in pictures], str(mine), tools, timeout=_left(deadline))
    except product_visual.Unreadable as error:
        # The original's pictures were packed: a candidate's that cannot be are its own difference. (A packing
        # that did not do its work is no Unreadable: nothing is then said of the candidate, ``_visual``.)
        _left(deadline)  # (TimeoutError: pictures the batch's end kept from being packed are not unreadable ones)
        return {**unmeasured, "facts": {"readable": [True, False]}, "unreadable": _unmeasured(error)["error"]}
    facts = {key: [visual[key], packed.get(key)] for key in FACTS if visual[key] != packed.get(key)}
    if facts:  # other pictures than the reference's are: as many, of that size, of that pixel format
        return {**unmeasured, "facts": facts}
    measured = {}
    for pack, recorded in zip(packs, sums):  # (renders of the same bytes are measured once)
        if recorded not in measured:
            measured[recorded] = _rows(pack, mine, len(pictures), tools, deadline)
    # ONE render of the original for the whole film, the nearest, as a tolerance has it (product_tolerance.judge):
    # the nearest one picture by picture would let a film pass that takes each picture from another render's draw.
    column = product_visual.FIGURES.index("mean_block")
    which = min(range(len(packs)), key=lambda index: sum(row[column] for row in measured[sums[index]]))
    answer = {**product_visual.judge(measured[sums[which]], visual["limits"]), **more, "nearest": which + 1}
    kept = reference.get("media") or ()
    try:
        # How alike the two films are, for the record: never what decides, and against the kept film only where
        # that is the bytes the reference recorded of it.
        if kept and (not reference.get("sha256") or commands._digest(str(kept[0])) == reference["sha256"][0]):
            answer["similarity"] = product_visual.similarity(str(kept[0]), str(Path(tree) / output), tools, timeout=_left(deadline))
    except UNMEASURED:
        pass
    where, at = _kept_at(visual)
    frames = (answer["figures"].get(answer.get("worst")) or {}).get("frames", [])[:EVIDENCE] if where else []
    _emptied(where)  # only now that the pictures are measured: a comparison that measures nothing takes none away
    if frames:
        # For the report: the worst frames of the figure that used the most of its bound, as the original's
        # picture, the candidate's and their difference, in this comparison's own folder, which the verdict names
        # (``evidence_at``): a delivery is often decided by an older comparison than the last, and its pictures are
        # still where its row says. Each file is named with the digest of its bytes, and a report shows one only
        # where it is this one.
        try:
            names = [Path(name).name for name in product_visual.evidence(str(packs[which]), str(mine), frames, str(where),
                                                                         tools, timeout=_left(deadline))]
            answer["evidence"] = [{"figure": answer["worst"], "frame": frame, "files": names[3 * index:3 * index + 3],
                                   "sha256": [commands._digest(str(where / name)) for name in names[3 * index:3 * index + 3]],
                                   "gain": product_visual.GAIN} for index, frame in enumerate(frames)]
            if at is not None:
                answer["evidence_at"] = at
        except UNMEASURED as error:
            answer["evidence_error"] = _unmeasured(error)["error"]
    return answer


def _absent(had, plan, at, doubled):
    """Of a verdict, the pictures of ``plan`` that the candidate's render does not have (``at``,
    ``doubled``: ``_Had.find``'s of them): ``missing``, the first NAMED of their paths, and
    ``missed``, how many there are; and where a directory of the plan is there under more than
    one name with different files, so that nothing says which the encoder read, ``doubled``:
    {that directory: [at most NAMED of those that hold its pictures]}, of the first NAMED.
    RuntimeError where the render's keeper was not complete (``_Had.unkept``): the candidate may
    have written the pictures, and nothing is said of it."""
    had.unkept()
    absent = [path for path in plan["pictures"] if path not in at]
    return {"missing": absent[:NAMED], "missed": len(absent),
            **({"doubled": {directory: doubled[directory][:NAMED] for directory in sorted(doubled)[:NAMED]}} if doubled else {})}


def _unleft(tree, reference, mine, tools, deadline, had=None):
    """What the render of an output whose film IS the reference's did not leave of the pictures its
    encoder step is given (``_visual``): None where the render has every picture of the plan
    (``had``: ``_Had``; a regular file of the tree behind no link, or one that was kept of what
    the render wrote and took away, under its own path or in the one directory of another name
    that holds them all) and the FIRST of them, packed alone at ``mine``, is of the reference's
    size and pixel format; else the verdict ``_within`` gives of such pictures, the last word as
    there: ``missing`` (at most NAMED of the paths, with ``missed``), or ``facts`` ({"picture" |
    "pix_fmt": [the reference's, the candidate's]}, or {"readable": [true, false]} with
    ``unreadable`` for a first picture that cannot be packed). Nothing of the reference is read
    but those facts of its record, and no picture is measured: the film is the reference's.

    None also, with nothing looked at, for a reference that kept no copies of its encoder step's
    files (``copies`` None: frozen before this was asked): a job that kept such a candidate then
    and is resumed now would be different at every comparison from then on, whatever is changed.

    The price is one picture's packing whatever the film's length (packing all of them is the
    time and the room of a whole measurement, for every candidate that changed no picture). So a
    LATER picture of another size or format than the first, or one that cannot be read, is not
    seen here, nor pictures of the right kind that the render wrote again with other content
    once the film was made: they are seen when a change of the code makes another film, and the
    pictures are then packed whole and measured (``_within``)."""
    from . import product_visual
    visual = reference["visual"]
    if visual.get("copies") is None:
        return None
    _left(deadline)  # TimeoutError: nothing is said once the batch's time has ended
    unleft = {"within": False, "film": None, "missing": [], "nearest": None, "similarity": None, "evidence": []}
    had = _Had(tree) if had is None else had
    at, missing, doubled = had.find(visual["plan"]["pictures"])
    if missing or doubled:
        return {**unleft, **_absent(had, visual["plan"], at, doubled)}
    try:
        packed = product_visual.pack([str(at[visual["plan"]["pictures"][0]])], str(mine), tools, timeout=_left(deadline))
    except product_visual.Unreadable as error:
        _left(deadline)  # (TimeoutError: a picture the batch's end kept from being packed is not an unreadable one)
        return {**unleft, "facts": {"readable": [True, False]}, "unreadable": _unmeasured(error)["error"]}
    facts = {key: [visual[key], packed.get(key)] for key in FACTS[1:] if visual[key] != packed.get(key)}
    return {**unleft, "facts": facts} if facts else None


def _kept_at(visual):
    """Where a comparison keeps the pictures of an output's worst frames, of what ``against``
    holds of the output's pictures (its ``visual``): (the directory, its name in the verdict).
    ``evidence`` is the output's directory, which holds a folder for each comparison, and
    ``evidence_at`` names this comparison's: the pictures go into that folder, and the verdict
    says its name. A caller that names no folder (no ``evidence_at``, as before each comparison
    had one) has them in the output's directory itself, and the verdict names none. (None, None)
    where no directory is named, and where ``evidence_at`` is no folder's name (KEPT_AT): no
    picture is kept then, for a path is never made of a string that was not held to that."""
    directory, at = visual.get("evidence"), visual.get("evidence_at")
    if not directory:
        return None, None
    if at is None:
        return Path(directory), None
    if not isinstance(at, str) or not KEPT_AT.fullmatch(at):
        return None, None
    return Path(directory) / at, at


def _emptied(directory):
    """Take away what an earlier comparison left in the directory ``directory`` where this
    comparison's pictures go (``_kept_at``'s; None: none is kept), so that the pictures there are
    this comparison's alone: its files and links, and nothing a link leads to. It is the folder
    of the SAME name, of the same code compared before; the folders of other comparisons, which
    lie beside it, are not touched. ``_within`` asks for it when the pictures were measured and
    not before: a comparison that is only asked, one whose measuring ends in an error, and a
    render that was not measured at all take nothing away, so the earlier comparison's pictures
    are still where its row says."""
    if not directory or Path(directory).is_symlink() or not Path(directory).is_dir():
        return
    try:
        for path in Path(directory).iterdir():
            if path.is_symlink() or path.is_file():
                path.unlink()
    except OSError:
        pass  # what stays there is named by no verdict


def _visual(tree, block, found, against, directory, tools, limits, deadline, hide, had=None):
    """The comparison's side of visual mode: hold the candidate's render ``found`` (``render``'s
    answer, of the tree ``tree``, the export in ``directory``) to the reference's pictures, where
    ``against`` (``_judged``'s) names them for an output. An output whose film IS the reference's
    is only asked whether its render left the pictures (``_unleft``, at the end of this text);
    the rest is of an output whose film is not. Of such an output ``against`` holds

        "visual": {"plan": the encoder step's (product_encode.plan's), "inputs": {path: sha256},
                   "copies": {path: the kept copy of that file} | None (a reference that kept none),
                   "modes": {path: the copy's permission bits} | None,
                   "packs": [the kept pack of each render of the original], "sha256": [their digests],
                   "pictures", "picture", "pix_fmt": the packs' facts (product_visual.pack's),
                   "limits": product_visual.limits's, "evidence": a directory or None,
                   "evidence_at": the name of this comparison's folder in it, or None}

    and the command's record gains ``judged[path]["visual"]``, product_visual.judge's verdict of
    the candidate's pictures against the nearest render's, with

        "film": {"held": bool, "why": None | "re_encode_differs" | "encoder_failed" | "input_changed",
                 "status": how the step ended (of ``encoder_failed``),
                 "paths": [...] (of ``input_changed``; of ``re_encode_differs`` where there are any)}
                | None (the step was not run: see below),
        "missing": [pictures of the plan that the render does not have, at most NAMED],
        "missed": how many such pictures there are (only where there are any),
        "doubled": {a directory of the plan: [the directories that each hold its pictures]} (only
                   where two do, as different files: ``_absent``),
        "nearest": which render of the original it was held to (from 1),
        "similarity": product_visual.similarity's of the two films, or None,
        "evidence": [{"figure", "frame", "files": [three names], "sha256": [of each file's bytes],
                      "gain": product_visual.GAIN}, ...],
        "evidence_at": the name of the folder that holds those files (only where there are any)

    in this order: every kept pack has to be the bytes the contract recorded (else nothing is
    measured against any), and every kept copy of a file the encoder step read or started beside
    the pictures has to be what was recorded of it, bytes and mode (``copies``, ``inputs``,
    ``modes``: product_encode.held; else the step is run with none, and nothing is said of the
    candidate). What the candidate's tree holds at those files' paths is not looked at: the step
    is the original's, run with the original's files, and the candidate's film is held to the
    film it writes. Only of a reference that kept no copies (``copies`` None: frozen before they
    were kept) the candidate's own files have to be the original's bytes (``input_changed``, with
    at most NAMED of their paths: the step that would be run again is then not the original's,
    and nothing else is done). Every picture of the
    plan has to be a regular file of the tree behind no link (``missing``), under its own path
    or in the one directory of another name that holds them all; of a plan that says ``kept``
    (the original's render took its pictures away again, and so may the candidate's), a picture
    that was kept of what the candidate's render wrote is one too (``had``: ``_Had``, which the
    step that is run again LAST takes the same files from). The candidate's
    pictures are packed, beside the export where no command sees them, and the pack has to be what
    the reference's is (``facts``: {"pictures" | "picture" | "pix_fmt": [the reference's, the
    candidate's]} of those that differ, or {"readable": [true, false]} with ``unreadable``, the
    decoder's sentence, for pictures that cannot be packed). They are measured against EACH kept
    pack and held to the bounds against ONE of them for the whole film, the one with the smallest
    sum of the frames' ``mean_block``. The two films' similarity is recorded where it can be
    measured. Where ``evidence`` names a directory and the pictures were measured (within the
    bounds or not), the EVIDENCE worst frames of the figure that used the most of its bound are
    written as pictures (product_visual.evidence) into a folder of this comparison's own in that
    directory (``_kept_at``: ``evidence_at`` names it, and the verdict says the name beside the
    files). What an earlier comparison of the same name left in that folder goes at that moment
    (``_emptied``: also where the measured verdict has no frame to write) and not before: a
    comparison that measured nothing (its measuring ended in an ``error``, the render failed, the
    film is the reference's) leaves it, for the earlier row is then still the one that stands.
    (A verdict that becomes an ``error`` only when the encoder step is run again was measured:
    its pictures are written by then, in the place of the earlier ones of the same name.)
    The folders of the other comparisons of the output stay as they are: a delivery is often
    decided by an older comparison than the last, and a report takes a picture from the folder
    the delivered row names, only where its bytes have the digest that row names.
    LAST, for each output whose pictures were measured, the original's encoder step is run again
    on the tree's pictures, with the kept copies, beside the tree (``_encoded``): the film is held where the step wrote
    a film with the fingerprint of the candidate's own (which stays in the tree as the render
    wrote it), and what a step that did not pass printed is the owner's (the record's
    ``encoder_tail``: {path: its streams' tails}). Where the step wrote another film, the files
    of the candidate's tree at the paths of the step's other files that are not the original's
    bytes are named (``paths``, at most NAMED): the candidate's own film was made with them.

    ``within`` is true exactly where no figure is above its bound, no picture is missing, the
    pack's facts are the reference's and the film is held; a verdict that was not measured
    (``input_changed``, ``missing``, ``facts``) has no figures. For such a verdict the step is not
    run: the candidate is different by its pictures already, and a run that the batch's end or
    the sandbox program ended would put an error in the place of the verdict that says so. Its
    ``film`` stays None where the pictures are missing or others than the reference's: the step
    was not run, and nothing is said of the film. {"error": a sentence} where
    nothing can be said of the candidate: a kept pack that is not the recorded bytes, a decoder
    that did not run, a packing that did not do its work and says nothing of the pictures (no
    room, a signal), fewer rows than pictures, an encoder step the batch's end or the sandbox
    program ended, no time left, a picture that is not found where the render's keeper was not
    complete. Numbers, frame numbers and paths of the candidate's own tree:
    nothing of what the reference holds. The candidate's pack goes before the step runs.

    An output whose film is the reference's has no verdict, as ever, where its render left the
    plan's pictures as the original's render did; where it did not, its verdict is ``_unleft``'s
    (``missing`` or ``facts``, as above, with ``film`` None), or {"error"} where that could not
    be found out. Such a candidate renders the right film today, and every later change of its
    code would be different for its pictures alone, unmeasured: so it is not the reference's
    render. (Of a reference that kept no copies nothing is asked of such an output, as before.)"""
    from . import product_encode, product_visual
    scratch = Path(directory) / PICTURES
    had = _Had(tree) if had is None else had
    for name, record in (found.get("commands") or {}).items():
        held = {path: reference for path, reference in ((against or {}).get(name) or {}).items()
                if isinstance(reference.get("visual"), dict)}
        if record.get("status") != "rendered":
            continue
        waiting = []
        for path, reference in held.items():
            fingerprint = record["outputs"].get(path)
            if fingerprint is None:
                continue
            try:
                if fingerprint["digest"] in reference["digests"]:
                    # The reference's own film: nothing is measured, and the render still has to have left the
                    # pictures that a later change of this code is measured by.
                    answer = _unleft(tree, reference, scratch / product_visual.kept_name(path), tools, deadline, had)
                    if answer is None:
                        continue
                else:
                    answer = _within(tree, path, reference, scratch / product_visual.kept_name(path), tools, deadline, had)
            except UNMEASURED as error:
                answer = _unmeasured(error)
            record.setdefault("judged", {}).setdefault(path, {})["visual"] = answer
            if "figures" in answer:  # measured: the step is still to say whether the film is held
                waiting.append(path)
        shutil.rmtree(scratch, ignore_errors=True)  # the candidate's packs: gone before a command runs again
        for path in waiting:  # LAST: each step is run again beside the tree, on its pictures
            answer = record["judged"][path]["visual"]
            try:
                said = _encoded(tree, block, chosen(block, [name])[0], held[path]["visual"]["plan"], path, "candidate",
                                directory, tools, limits, deadline, [*hide, *_unseen([{"against": against}])],
                                inputs=held[path]["visual"].get("copies"), at=had.at[path])
            except UNMEASURED as error:
                record["judged"][path]["visual"] = _unmeasured(error)
                continue
            encoded = said.get("status") == "encoded"
            same = encoded and said["fingerprint"]["digest"] == record["outputs"][path]["digest"]
            answer["film"] = {"held": True, "why": None} if same else {"held": False, "why": "re_encode_differs"} if encoded \
                else {"held": False, "why": "encoder_failed", "status": said.get("status")}
            if encoded and not same:
                # The candidate's own film was made with the candidate's files. Those of them that the original's
                # step reads and that are not the original's bytes are named: one of them may be why the film is
                # another (the candidate's own encoder line may be too, or instead).
                recorded = held[path]["visual"]["inputs"]
                mine = product_encode.digests(tree, sorted(recorded), had.find(sorted(recorded))[0])
                changed = sorted(name for name in recorded if mine.get(name) != recorded[name])
                if changed:
                    answer["film"]["paths"] = changed[:NAMED]
            answer["within"] = answer["within"] and same
            if said.get("output_tail"):
                record.setdefault("encoder_tail", {})[path] = said["output_tail"]


def _unseen(renders):
    """The directories of pictures that the renders of a batch name and no command may read: of
    the kept packs of the original's renders (``visual_packs``; ``against``'s ``visual``), of the
    kept copies of what their encoder steps read (``against``'s ``copies``) and of
    the pictures the comparisons write for the report (its ``evidence``: the WHOLE directory of
    an output, not this comparison's folder alone, for the folders of the earlier comparisons
    beside it hold pictures of the original too)."""
    found = set()
    for entry in renders:
        for outputs in (entry.get("visual_packs") or {}).values():
            found.update(str(Path(pack).parent) for packs in outputs.values() for pack in packs)
        for held in (entry.get("against") or {}).values():
            for visual in (reference.get("visual") or {} for reference in held.values()):
                found.update(str(Path(pack).parent) for pack in visual.get("packs") or ())
                found.update(str(Path(copy).parent) for copy in (visual.get("copies") or {}).values())
                found.update([str(visual["evidence"])] if visual.get("evidence") else [])
    # (The copies lie below the packs' directory: what lies below a hidden directory is hidden with it.)
    return {one for one in found if not any(Path(other) in Path(one).parents for other in found)}


def _longer(block, entry):
    """The seconds a render of a batch is given beside ``budget`` for what visual mode does after
    each of its commands: two FINGERPRINT_SECONDS for packing its pictures and measuring them, and
    the command's own time limit for each time the encoder step is run again: ENCODES times for a
    render of the original that is asked for its pictures (``visual``), once for a candidate's
    that is held against a reference (``against``). All of it once for EACH output that is held:
    the pictures of each are packed and measured, and the step of each is run. Of the first, every
    output of every command; of the second, the outputs that are held by their pictures."""
    times, seconds = ENCODES if entry.get("visual") else 1, 0
    for command in chosen(block, entry["commands"]):
        held = len(command["outputs"]) if entry.get("visual") else sum(
            isinstance(reference.get("visual"), dict) for reference in ((entry.get("against") or {}).get(command["id"]) or {}).values())
        seconds += held * (2 * FINGERPRINT_SECONDS + times * command["timeout"])
    return seconds


def send(root, block, renders, deadline, kind=None, limits=None, envelopes=None, hide=None):
    """The renders ``renders`` (``product``'s) where the checks of the job whose tool runs now
    run: on a node, or here where the job's checks run here. ``product``'s answer.
    ``deadline``: when the job's time ends (time.time). A batch asks for the most processors
    one of its commands declares, for the GPUs they declare, and for the time of its exports,
    builds and runs, never more than the job has left; what the scheduler then gives it is the
    renders' ``budget``. A render that is asked for its pictures (``visual``) or is held to a
    reference's (``against``'s ``visual``) has, for each such command, two FINGERPRINT_SECONDS
    more for packing and measuring the pictures and the command's own time limit for each time
    the encoder step is run again, ENCODES times for a render of the original and once for a
    candidate's (``_longer``). An executor that cannot be used raises as
    for every batch (check_executor.CheckExecutorUnavailable).

    Where a scheduler runs the batches, each command of each render is a batch of its own, sent
    one after another: a request is for one export, one build and one run. The answers are one
    answer (``_joined``). A batch after the first is held to the kind of node of the first where
    the caller names none, so one sending is of one kind of node; the originals' own differences
    (``envelopes``) are measured with the last, when every render is kept; and the sending ends
    with the first batch that rendered nothing (its ``reason``). ``hide``: ``product``'s, every
    batch's.

    An owner whose executor says ``render_batches`` above 1 lets that many batches be outstanding
    together (``_together``, which says what each batch then waits for); the answer is the one
    the batches give one after another."""
    from . import check_executor, product_batches
    remote = check_executor.remote()
    parts = [{**entry, "commands": [name]} for entry in renders for name in entry["commands"]]
    if remote is None or len(parts) < 2:
        return _sent(remote, root, block, renders, deadline, kind, limits, envelopes, hide)
    if product_batches.limit(remote) > 1:
        return _together(remote, root, block, parts, deadline, kind, limits, envelopes, hide)
    joined = None
    for index, part in enumerate(parts):
        part = {**part, "look": _found(part.get("look"), (joined or {}).get("renders") or {})}
        value = _sent(remote, root, block, [part], deadline, kind if joined is None or kind is not None else joined.get("node"),
                      limits, envelopes if index == len(parts) - 1 else None, hide)
        joined = value if joined is None else _joined(joined, value)
        if joined.get("reason"):
            break
    return joined


def _together(remote, root, block, parts, deadline, kind, limits, envelopes, hide):
    """``send``'s batches ``parts`` (two or more) through the executor ``remote``, as many of them
    outstanding together as its owner lets be (``render_batches``, product_batches): the answer
    ``send`` makes of them one after another. A batch is sent with what it would be sent with
    then, so it waits for the batches that say it, and for no other:

    - Where the caller names no kind of node, one batch is sent alone (``_leader``: the one with
      the shortest time limit of those that wait for no other), and every other one when it has
      answered, held to its kind of node: one sending is of one kind of node, and which kind is
      the node's to say that the first batch to be sent got, as one after another. The batch that
      goes alone is then not always the first of the sending, which is held to its kind like the
      others. (A caller that names the kind, as every sending after a job's first one does, has
      all of them sent at once.)
    - A batch whose ``look`` names an earlier render waits for the batch of that render that
      runs its own command, and is told the intermediate files that one found. One after another
      it is also told those of the render's other commands, which no render of its command reads
      (``render`` takes its own command's): they are left out. Where no batch of that render runs
      its command it is told none, as it is told none of its own command one after another.
    - The originals' own differences are measured by the batch that keeps a file of each
      (``_measured``), after its render, as the last batch measures them one after another; where
      two batches keep files of one, all are measured with the last batch, which then waits for
      every other one.

    The answers are joined in the order of ``parts`` (``_joined``), so the first batch's node
    and decoder are the answer's, a batch made by another decoder ends the sending there
    (``decoder_changed``), and so does the first batch, in that order, that rendered nothing: no
    batch after it is sent, those that are outstanding are withdrawn, and their answers are not
    read. One case is not the answer of one after another: the batch that was sent alone, where
    it is not the first of the sending and rendered nothing. No other batch was sent then, and
    its answer is the sending's, without the renders of the batches before it in the order.
    ``envelopes`` is in the answer where it would be: when the last batch got as far as
    measuring. A job whose checks run on this machine after all (the executor sent nothing) has
    that batch and those after it rendered here by this thread, one after another; where the
    batch that was sent alone finds it, no other batch has been sent, and this thread goes on
    from the first batch of the sending, one after another."""
    from . import product_batches
    measured, after_all = _measured(parts, envelopes)

    def one(index, earlier, first):
        """Batch ``index`` as ``send`` sends it after the batches whose renders ``earlier`` holds, held
        to the kind of node of the batch that answered ``first`` (None: it names the kind of the
        sending itself, or the caller names the kind)."""
        part = {**parts[index], "look": _found(parts[index].get("look"), earlier)}
        return _sent(remote, root, block, [part], deadline, kind if first is None or kind is not None else first.get("node"),
                     limits, measured.get(index), hide)

    def told(index):
        """The earlier batch whose intermediate files batch ``index`` is told ([] or one): see above."""
        look = parts[index].get("look")
        return [at for at in range(index) if isinstance(look, str) and parts[at]["name"] == look
                and parts[at]["commands"] == parts[index]["commands"]][-1:]
    # The batch that is sent alone where the caller names no kind (None where it names one), and the order the
    # batches are sent in: that one first, the others as they come. ``turn``: each batch's place in that order.
    lead = None if kind is not None else _leader(block, parts, [index for index in range(len(parts)) if not told(index)
                                                                 and not (after_all and index == len(parts) - 1)])
    order = [*([lead] if lead else []), *(index for index in range(len(parts)) if index != lead or not lead)]
    turn = {index: place for place, index in enumerate(order)}

    def plan(index):
        look, before = parts[index].get("look"), told(index)
        needs = {*before, *([lead] if lead is not None and index != lead else []),
                 *(range(index) if after_all and index == len(parts) - 1 else [])}

        def start(answers):
            found = answers[turn[before[0]]] if before else {}
            earlier = {look: found["renders"][look]} if before and look in (found.get("renders") or {}) else {}
            return one(index, earlier, answers[turn[lead]] if lead is not None and index != lead else None)
        return sorted(turn[need] for need in needs), start
    joined, own, index = None, [], 0
    try:
        with product_batches.Ahead(product_batches.limit(remote), [plan(index) for index in order],
                                   ends=lambda value: bool(value.get("reason"))) as ahead:
            if lead and ahead.answer(0).get("reason"):
                # The batch that was sent alone rendered nothing: no other batch was sent, and its answer is the sending's.
                own.append(ahead.answer(0))
                joined = own[0]
            else:
                for index in range(len(parts)):
                    own.append(ahead.answer(turn[index]))
                    joined = own[-1] if joined is None else _joined(joined, own[-1])
                    if joined.get("reason"):
                        break
    except product_batches.Here:
        # The job's checks run here: this batch and every later one, one after another, as without the setting.
        for index in range(index, len(parts)):
            own.append(one(index, (joined or {}).get("renders") or {}, joined))
            joined = own[-1] if joined is None else _joined(joined, own[-1])
            if joined.get("reason"):
                break
    if envelopes:
        # In the answer where the last batch's answer had them: it was sent and got as far as measuring. In
        # the caller's order, whichever batches measured them.
        found = {key: value for answer in own for key, value in (answer.get("envelopes") or {}).items()}
        joined.pop("envelopes", None)
        if len(own) == len(parts) and not own[-1].get("reason"):
            joined["envelopes"] = {key: found[key] for key in envelopes if key in found}
    return joined


def _leader(block, parts, free):
    """Which batch of ``parts`` is sent alone where its sending names no kind of node and the
    batches are outstanding together (``_together``, product_trial.run): its number in ``parts``.
    Every other batch waits for it and is held to the kind of node it ran on, so it is the one
    that costs the least to wait for: of the batches ``free`` (the numbers of those that wait for
    no other batch of the sending; the first is one), the one whose command has the shortest
    time limit, and the earliest of several.

    Only a batch whose command asks for GPUs where the first batch's does, and for none where
    that asks for none: a node says which GPUs it has only to a batch that was given some
    (check_executor.same_kind), so a batch without any would hold the others to no kind of GPU
    where the first batch, one after another, holds them to its own; and one with GPUs would hold
    them to a kind of GPU where the first holds them to none."""
    commands = {command.get("id"): command for command in block.get("commands") or ()}

    def of(index):
        return commands.get(parts[index]["commands"][0]) or {}
    gpus = bool(of(0).get("gpus"))
    return min((index for index in free if bool(of(index).get("gpus")) == gpus),
               key=lambda index: (of(index).get("timeout", math.inf), index), default=0)


def _measured(parts, envelopes):
    """Which batch of ``parts`` measures each of ``envelopes`` (``product``'s) where the batches
    are outstanding together: ({the batch's number: its envelopes}, whether the last batch waits
    for every other one). An envelope is measured of kept files, one of each render of the
    original, and a batch keeps its files below its render's ``keep`` in the folder of its one
    command. The batch that keeps a file of an envelope measures it, after its render, as the last
    batch does one after another; an envelope none of them keeps a file of is of files that are
    there already, and stays with the last. Where two batches keep files of one envelope, all of
    them stay with the last batch, which then waits for every other one."""
    if not envelopes:
        return {}, False
    last, found = len(parts) - 1, {}
    for key, paths in envelopes.items():
        keeps = {index for index, part in enumerate(parts) if part.get("keep") and any(
            Path(path).is_relative_to(Path(part["keep"]) / part["commands"][0]) for path in paths)}
        if len(keeps) > 1:
            return {last: envelopes}, True
        found.setdefault(min(keeps, default=last), {})[key] = paths
    return found, False


def _sent(remote, root, block, renders, deadline, kind, limits, envelopes, hide):
    """One batch of ``send``: through the executor ``remote``, or here (no executor, or one whose
    node answers nothing: a job whose checks fell back to this machine). Not here in the thread
    of a batch that is outstanding beside others, which renders nothing on this machine and says
    so instead (product_batches.Here): its sender does, in its own thread."""
    named = chosen(block, {name for entry in renders for name in entry["commands"]})
    # A render that is confirmed (``confirm``: a comparison in tolerance mode) may be made twice: its time is two renders'.
    seconds = sum(budget(block, entry["commands"], 2 if entry.get("confirm") else 1) for entry in renders)
    seconds += FINGERPRINT_SECONDS * len(envelopes or ())  # what measuring the originals' own differences is given
    # ... and what reading the kept reference again is given, where the caller knows its decoder is another.
    seconds += FINGERPRINT_SECONDS * sum(len(reference.get("media") or ()) for entry in renders if entry.get("reread")
                                         for name in entry["commands"] for reference in ((entry.get("kept") or {}).get(name) or {}).values())
    seconds += sum(_longer(block, entry) for entry in renders)  # ... and what visual mode does after a command
    seconds = max(0.0, min(seconds, deadline - time.time()))
    most = max((command.get("cpus") or 0 for command in named), default=0)
    arguments = {"block": block, "renders": renders, "kind": kind, "limits": limits, "cpus": most or None,
                 "checks": [check(block, command) for command in named], **({"envelopes": envelopes} if envelopes else {}),
                 **({"hide": [str(path) for path in hide]} if hide else {})}
    value = None
    if remote is not None:
        allowed = max(0.0, min(seconds, remote.batch_seconds(seconds) - 120))
        value = remote.call("product", seconds, root=str(root), budget=allowed, **arguments)
    if value is None:  # the job's checks run here
        from . import product_batches
        product_batches.here()
        value = product(Path(root), budget=seconds, **arguments)
    return value


def _joined(first, more):
    """The answers of two batches of one sending (``send``) as one: the first's, with the renders
    of both (a render's commands together, ``_united``), the seconds of both, the later one's
    ``envelopes``, and the later one's ``reason`` where it rendered nothing. A later batch made by
    another decoder than the first is no part of the same answer (its fingerprints are not
    compared with the first's): ``decoder_changed``, with a sentence that says so."""
    renders = dict(first.get("renders") or {})
    for name, found in (more.get("renders") or {}).items():
        renders[name] = _united(renders.get(name), found)
    joined = {**first, "renders": renders, "seconds": round(first.get("seconds", 0.0) + more.get("seconds", 0.0), 3)}
    if more.get("reason"):
        joined.update(reason=more["reason"], **({"detail": more["detail"]} if more.get("detail") else {}))
    elif more.get("tools") != first.get("tools"):
        joined.update(reason="decoder_changed",
                      detail="A batch of this render was made by another decoder than the batch before it: %s, not %s"
                      % (json.dumps(more.get("tools"), sort_keys=True), json.dumps(first.get("tools"), sort_keys=True)))
    if "envelopes" in more:
        joined["envelopes"] = more["envelopes"]
    return joined
