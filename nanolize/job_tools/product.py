# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A product job's own steps of the freeze and of the verification: the reference and the comparison.

A product job (its manifest declares a product, product_contract) holds its candidates to the files
its render commands make. Its freeze has three steps (freeze.PRODUCT_ORDER): create_workspace,
capture_product_reference, seal_contract. No baseline is captured and no test is designed: the
tools of a job of checks answer blocked in such a job (product_contract.tool_refusal).

**The reference** (capture_product_reference). Every command of the block is rendered on the
original twice, each time in a fresh export of its own at a path of its own, where the job's
checks run (product_runs.send): a command's reference is what that command alone renders after
the block's build steps, never what an earlier command left in its tree, and a comparison
renders a candidate's command the same way. Each render is sent by itself, and where a
scheduler runs the batches each command of it is a batch of its own, so a batch asks for one
export, one build and one run; the second render is held to the kind of node of the first. The
first render is traced, its build steps as well as its command: the need set is what either read. Two renders with the same fingerprints of every
output and of every segment answer two questions at once: the original renders the same film
again, and the film does not depend on where the tree lies. The job then compares exactly
(``match``: "exact"). Where they differ only in what was decoded (the same streams, the same
number of frames at the same times), the original itself does not render one film: it is
rendered a third time, the three renders' own differences are measured frame by frame
(product_tolerance.envelope) and the job compares within that (``match``: "tolerance"). A
difference in the structure, the number of frames or their times, or in a stream no tolerance is
measured of (product_tolerance.Unstable), cannot be held within a tolerance, and a command that
does not render on the original has no reference: the record says so and the seal is refused.

**Compared by the pictures** (the block's ``accept``: "visual" unless it says "exact";
product_visual, product_encode). A film that is encoded from picture files its render wrote is
held at those pictures, where a difference is a number of levels, and not at the encoded film,
where one level of one pixel changes every frame after it. Each render of the original is asked
for them (``_asking``): of each output the step that wrote it (the encoder step), the pictures
that step read, packed without loss into one file that is kept with the render, the digest of
every other file it read, and whether that step, run again on the original's own pictures,
writes the original's film. Where every output of every command has all of that in every
render, the same in each, and the renders' films differ, if at all, in the frames of the first
video stream alone, the job compares visually (``_acceptance``; ``match``: "visual"): a
candidate's pictures are held to fixed bounds (product_visual.BOUNDS; a bound is wider where the
original's own pictures differ by more, the tolerance's rule at the pictures) and its film to
what the original's encoder step writes of the candidate's own pictures. Otherwise the job
compares as said above, and its contract says why it does not compare by the pictures
(``acceptance``'s ``why``; NOT_VISUAL has the words). A block with a space is never compared so.

What the step leaves in the job's directory (DIRECTORY), all of it private to the job:

- ``contract.json`` (CONTRACT), which the seal seals: the block, what the job holds its film to
  (``acceptance``: what the block asks and the mode the job holds it in, product_contract.acceptance; where one
  output of one command is why a job that asked for the pictures is not compared by them, which it was
  (``acceptance_from``: {"command", "output", "render"}, which the freeze's events and the capture's answer
  name) and what the renders' records said of it, for the owner, as at most five sentences, that output's
  first (``acceptance_said``)), ``match``, for each command its
  ``reference`` (how many renders, how long the first took on how many processors, the most memory a
  render's processes held together at one look (``memory_peak_mb``, where it was measured: what the job
  plans its authors' renders by, product_steps.authors_fit; it holds no candidate to anything), each
  output's digest or digests, its frames, sound units and
  picture, and in a job that compares visually what its pictures are held to, ``visual``: how
  many pictures of which size, the digest of each render's pack, each figure's bound; empty
  where the command has none), the kind of node the reference was rendered on with
  the instruction sets of its processor (``node``: every later render of the job is held to it),
  the decoder's version (``tools``), whether the renders were traced (``trace``), the files of the
  original the renders used (``need``: the narrow set, what they read, started or checked for;
  ``need_wide``: also the tracked entries of the directories they listed; both every tracked
  file where nothing was traced, ``need_from``), and in tolerance mode how much the original's
  own renders differ (``jitter``: numbers; a job that compares visually seals no such figures
  and no envelope: what its original's own pictures differ by is in each figure's bound,
  ``visual``'s ``limits``);
- ``graph.json`` and ``segments.json`` (GRAPH, SEGMENTS): the steps of the probe command's
  traced render and the segments of its film, for the quick checks of the job's authors' units;
  ``units.json`` (UNITS): the units of the code by that graph;
- ``reference/<command>/<n>/`` (REFERENCE): of the n-th render of a command its fingerprints
  (FINGERPRINTS) and the media itself, which a difference's magnitude is measured against, with
  the packed pictures of a job that compares visually and, beside the FIRST render's pack, a
  copy of every other file the output's encoder step read or started (product_encode.kept: what
  that step is run with at every comparison; the later renders' copies, which are the same
  bytes, go at the sealing; a job that compares exactly keeps neither: the packs are not
  small). Beside them the graph and the segments of each command, the encoder step of each of
  its outputs with the digests and the modes of what that step read (VISUAL, where the job
  compares visually), the envelopes, and what a candidate's tree is cleaned by (TREE). Never lent to an
  author, never in a bundle.

**The seal** (``seal``: seal_contract of a product job) refuses a contract without a usable
reference, makes the authoring workspace as every job's seal does (the files the job keeps as the
original's are the manifest's carried ones: no baseline names any), exports the bundle
(verification_bundle.export_product_bundle: the contract's digests and environment, never the
media) and writes the first checkpoint, which binds the contract and every record of the
reference.

A checkpoint of a product job is validated by what the seal froze (``validate``): the contract and
the records of the reference are the bytes the checkpoint bound. No baseline of checks is read.

**The comparison** (compare_product). The contract and every record of the reference are first
held to the checkpoint (``validate``): a record that is not the bound one ends the call. Then
each command of the tier is rendered on the job's current candidate, in a fresh export of its
commit of its own, on the kind of node the reference was rendered on, after the files a build
would take for its own work are taken out of its tree (product_runs.render). Each command
is one row of the observation the tool saves (the artifact kind ``product``, bound to the
candidate as every observation is): ``identical`` where every output has the reference's
fingerprint; in tolerance mode ``within_tolerance`` where each differing output has the
reference's structure and is within the original's own differences (product_tolerance.judge);
``different`` otherwise, with where (product_video.compare's report: counts and frame numbers),
how far (the magnitude against the kept reference film) and which segments of the film differ;
``not_built`` where the candidate's build did not pass, with the compiler's places; ``failed``
where its render failed, ran out of its own time, passed a limit or left an output unmade. A
command of which nothing can be said is ``not_compared`` and never the candidate's failure: the
batch's time ended, no node of the reference's kind took the batch, the decoder is not the one
the reference was decoded with. Nothing of the reference reaches the tool's result but counts,
frame numbers and segment ids.

In tolerance mode a render that is outside the tolerance by what was measured alone (frames or
sound too far; no difference of structure, of timing, of an exact frame or of another stream) is
rendered ONCE MORE in the same comparison, in a fresh export, and the command is ``different``
only where both renders are outside: an original whose chance is one draw for a whole render
puts an honest render outside its kept ones now and then, whatever the tolerance's rule. Where
the second render is within, the row says ``within_tolerance`` and ``renders: 2`` (``_row``). The
batch's time holds both renders; where it does not, the first verdict stands. The price: a
candidate that is outside by chance half of the time passes three times in four.

In a job that compares visually a render whose film is not one of the reference's is held by
its pictures (``_bounded``): the batch packs the pictures the candidate's encoder step read,
measures them against the kept packs of the original and runs the original's encoder step again
on them, with the kept copies of that step's other files (product_runs; told what to hold them
against, and where the copies are, by ``_pictured_against``). The command is ``within_bounds`` where the film
differs from the reference's in the frames of the first video stream alone, no picture is
missing, every figure of every frame is within its bound and the film is the re-encode of the
candidate's own pictures; ``different`` where one of these fails; ``not_compared``
(``visual_unavailable``) where an output could not be measured and nothing else failed it. A
render whose film IS the reference's is asked one thing more before its command is
``identical``: that it left the pictures its encoder step is given, every one of the plan as a
file and the first of the reference's size and pixel format (product_runs._unleft; the batch
gives such an output a verdict only where it did not, and only of a reference that kept the
copies of its encoder step's files: a job frozen before is held as it was). A candidate whose render deletes its
pictures, or writes them in another format, renders the right film and would make every later
change of its code different, unmeasured: its command is ``different`` by that verdict
(``missing`` or ``facts``; none of the difference's ``outputs``, for no film differs). A
row that is within the bounds or different keeps each output's verdict (``difference``'s
``visual``: every figure's reading, bound and worst frames), and the tool's caller reads of them
the largest share of a bound that was used, which figure it is of and how many frames lie above
a bound. A row that is not compared for this keeps, for the owner, why each such output could
not be measured (``unmeasured``: {output: the sentence}; the comparison's event says the
first), and the tool's caller reads nothing of it. The pictures of a comparison's worst frames
are kept for the report in a folder of that comparison's own, named by the commit it compared,
and the verdict names the folder (``evidence_at``): the next comparison of other code writes
beside it, so the pictures of the comparison a delivery is decided by are still there when it is
not the last one. What an encoder step that did not pass printed is the owner's, with the tails
of the runs that failed (the observation's ``tails``) and how such a run ended where its record
says more than its row (``ended``: ``_end``). Such a render is not rendered a second
time: one more render is the tolerance's way.

**The hidden values** (product_space). Where the block declares a ``space``, the capture draws
a few of its values from a secret of the job's own and renders them on the original beside the
declared commands, as commands of the block they are no part of (``hidden-<n>``); their reads
join the need set. The contract keeps them apart from its commands, under ``hidden``: a
commitment to the draw and each one's reference by the order of its outputs, never a value, a
command line or a path, so that nothing that reads the contract's commands (the bundle, a page,
a result) holds them. Nor does any other record a candidate meets: what a hidden command's
export created is no part of what a candidate's tree is cleaned by (TREE), the figures of the
original's own differences are of the declared commands, and a capture that gave no reference
names the value the original did not render to its owner and forgets the job's secret, so that
its next capture draws anew. A comparison of the tier
full renders them on the candidate too, unless it is asked for the declared commands alone,
and compares them like a command; a hidden row is saved in numbers alone (product_space.row),
it makes the comparison ``different`` like any row, and an author is told one number of them
(product_space.differing). Where the job's secret is gone or no longer opens the commitment
they are ``not_compared`` (``space_changed``): no failure of the candidate, and nothing a later
comparison of this job can mend (no secret is made after the freeze).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import uuid
from pathlib import Path

from .. import execution as ex
from .. import product_contract, product_result, product_space, records
from .. import product_runs as runs
from . import Refused, freeze, tool

DIRECTORY, CONTRACT = product_contract.DIRECTORY, product_contract.CONTRACT  # in the job's directory: the sealed contract
GRAPH, SEGMENTS, UNITS = "graph.json", "segments.json", "units.json"  # beside it: what the authors' quick checks read
REFERENCE = "reference"          # in DIRECTORY: the renders of the original, by command and number
FINGERPRINTS = "fingerprints.json"  # in a render's directory: {"outputs", "intermediates", "files"}
VISUAL = "visual.json"           # beside a command's GRAPH: {output: {"plan", "inputs", "modes"}}, where the job compares visually
TREE = "tree.json"               # in REFERENCE: what a candidate's tree is cleaned by (product_runs.render's ``tree``)
ENVELOPES = "envelopes.json"     # in REFERENCE: {"<command>:<path>": the envelope of that file}, in tolerance mode
# In DIRECTORY: the worst frames of the visual comparisons, by command, by output and by the commit that was compared
# (``_named``): each comparison's pictures in a folder of their own, which its row names (``evidence_at``).
EVIDENCE = "evidence"
PHASE = "product_reference"      # the phase of the freeze's events (run_dashboard.PHASE_STAGE: freeze)
COMPARE_PHASE = "product_compare"  # the phase of a comparison's events (run_dashboard.PHASE_STAGE: verify)
KIND = "product"                 # the ledger's kind of a comparison's observation, which acceptance reads
TIERS = ("probe", "full")        # what compare_product can be asked for
# How one command of a comparison ended, and what the comparison as a whole says: the first of these that one of
# its rows has (a row that failed counts as different).
STATUSES = product_result.STATUSES  # what a row can say: the one list acceptance reads rows by
OUTCOMES = ("not_built", "different", "not_compared", "within_tolerance", "within_bounds", "identical")
# Why a command was not compared, as its row's ``reason`` says it.
NOT_COMPARED = ("budget_exhausted", "other_node_kind", "product_tool_missing", "sandbox_missing", "decoder_changed",
                "export_unavailable", "tolerance_unavailable", "verifier_failed", "space_changed", "visual_unavailable")
RENDERS = 2                      # renders of the original a reference is made of; one more where they differ
MATCHES = product_contract.MATCHES
# Why a product job has no usable reference, as its contract's ``problems`` name them.
# Why a capture gave no reference. Of the original: its build or a render did not pass, it does not render one film,
# its own differences cannot be measured, or its film is one the fingerprint does not hold. And of the machine
# (MACHINE): nothing is said of the original, and the capture is to be asked again.
PROBLEMS = ("product_tool_missing", "sandbox_missing", "render_failed", "product_not_reproducible", "envelope_unavailable",
            "product_not_decodable", "other_node_kind", "budget_exhausted", "decoder_changed", "export_unavailable",
            "verifier_failed")
MACHINE = ("product_tool_missing", "sandbox_missing", "other_node_kind", "budget_exhausted", "decoder_changed",
           "export_unavailable", "verifier_failed")
OUTPUT_KEPT = 1500               # characters of each stream of a step that did not pass, in the owner's record
SENTENCE = 500                   # characters of one sentence of the decoder's that a record keeps
EVENT_SENTENCE = 300             # ... and of the one an event says of a command that could not be measured
MAX_TOLD = 5                     # commands a refusal or an event names
# Why a job that asked to be compared by the pictures its encoder reads is not (product_contract.WHYS), in the
# words the freeze's events and the capture's answer say it with: the reason and, where the project can do
# something about it, what a render does that is compared by its pictures.
NOT_VISUAL = {
    "no_pictures": "the film is not encoded from picture files that its render wrote; a render that writes its frames "
                   "as picture files inside the project and encodes the film from those is compared by them",
    "pictures_removed": "the files the film was encoded from were removed before the render ended; a render that leaves "
                        "its frames where the encoder read them until it has ended is compared by them",
    "pictures_outside": "the step that wrote the film read no picture inside the project, and read files the render wrote "
                        "outside it; where those are its frames, a render that writes them inside the project is "
                        "compared by them",
    "film_joined": "the step that wrote the film read no picture, and made the film from what earlier steps made of the "
                   "pictures (sound that a second command joins, clips that are joined); a render whose one command "
                   "encodes the pictures, with the sound, into the declared film is compared by them",
    "film_changed": "the film at its declared place is not the film the step that read the pictures wrote: a later step "
                    "of the render encoded it again, added to it or wrote it into another container; a render that "
                    "only moves or copies the encoder's film into place is compared by its pictures",
    "input_from_pictures": "the step that wrote the film also read a file that the render made from the pictures (the "
                           "statistics of a first pass), and a candidate's pictures would be encoded with the original's "
                           "copy of it; a render that encodes in one pass is compared by its pictures",
    "no_encoder_command": "the step that wrote the film cannot be run again by itself",
    "encoder_not_repeatable": "the step that wrote the film, run again on what the original's own render gave it, does "
                              "not write the original's film, was not given the same files in every render, or wrote "
                              "another film of the same pictures",
    "no_trace": "the render was not traced, or did what a trace does not follow, so the step that wrote the film is not "
                "known; a browser's own sandbox is such a thing, and can be turned off inside the job's sandbox",
    "pictures_unreadable": "the pictures the encoder reads cannot be packed and measured, or are not the same number, "
                           "size and format in every render",
    "sound_not_repeatable": "the original's own renders differ in more than the frames of the picture",
    "hidden_values": "the block declares a space, and its hidden values are not compared by pictures",
    "not_measured": "whether the film can be held by its pictures could not be found out where the original was rendered"}


def home(job_dir):
    return Path(job_dir) / DIRECTORY


def contract(job_dir):
    """The job's product contract as the freeze wrote it, or None where there is none yet."""
    path = home(job_dir) / CONTRACT
    return ex._read(path) if path.is_file() else None


def render_directory(job_dir, command, number):
    """Where the ``number``-th render (from 1) of the original's ``command`` is kept."""
    return home(job_dir) / REFERENCE / command / str(number)


def _loaded(path):
    """A record of the reference as it was written (a list, or an object of any size: the
    fingerprints of a long film are larger than a job's other records may be)."""
    return json.loads(Path(path).read_bytes())


def fingerprints(job_dir, command, number=1):
    """The fingerprints of the ``number``-th reference render of ``command``: {"outputs": {path:
    fingerprint}, "intermediates": {path: fingerprint}, "files": {path: {"sha256", "bytes"}}}."""
    return _loaded(render_directory(job_dir, command, number) / FINGERPRINTS)


def usable(sealed):
    """Why the product contract ``sealed`` (``contract``'s) is none a candidate can be held to, or
    None: it names how renders are compared and every command of the tier ``full`` has a reference."""
    if not isinstance(sealed, dict):
        return "the product was not rendered on the original yet"
    lacking = [name for name, entry in (sealed.get("commands") or {}).items()
               if entry.get("tier") == "full" and not entry.get("reference")]
    if sealed.get("match") not in MATCHES or lacking or not sealed.get("commands"):
        said = ", ".join(sealed.get("problems") or ()) or "no reference"
        return ("the original's own renders give no reference" + (" for " + ", ".join(lacking[:MAX_TOLD]) if lacking else "")
                + " (" + said + ")")
    return None


def _capturable(state):
    if not product_contract.enabled(state.config):
        return "Only a product job renders a product reference"
    return freeze._in_order("capture_product_reference", again=True)(state)


def _units_of(fingerprint, kind):
    return sum(stream.get("units") or 0 for stream in fingerprint["streams"] if stream.get("type") == kind)


def _picture(fingerprint):
    stream = next((stream for stream in fingerprint["streams"] if stream.get("type") == "video"), None)
    return "%sx%s" % (stream.get("width"), stream.get("height")) if stream else None


def _differing(prints, kind):
    """How many units of the streams of ``kind`` are not the same content in every one of the
    fingerprints ``prints`` (of one file's renders, which have the same streams and counts)."""
    count = 0
    for stream in prints[0]["streams"]:
        if stream.get("type") != kind:
            continue
        rows = [found["units"].get(str(stream["index"]), []) for found in prints]
        count += sum(1 for units in zip(*rows) if len({unit[2] for unit in units}) > 1)
    return count


def _tolerable(first, second):
    """Whether the fingerprints ``first`` and ``second`` of two renders of one file are one film or
    differ only in what was decoded (product_runs.alike, the rule the trial says a block by too).
    Two fingerprints of two decoders are not compared, and so are not that."""
    return runs.alike(first, second) != "apart"


def _tails(tail):
    """Of what a step that did not pass printed (``output_tail``), the end of each stream that has one."""
    return {stream: text[-OUTPUT_KEPT:] for stream, text in (tail or {}).items() if isinstance(text, str) and text}


def _problem(entry):
    """The problem (one of PROBLEMS) that an entry of what a capture found is: the batch's own
    reason or the reason a render's export gave; what ended a run that is none of the original's
    (the batch's time, a run the verifier could not start); a film that was rendered and that the
    fingerprint does not hold; a film that could not be read in the time it had; else a render
    of the original that did not pass."""
    if entry.get("reason") in ("budget_exhausted", "verifier_failed"):
        return entry["reason"]
    if entry.get("status") in PROBLEMS:
        return entry["status"]
    missing = set(entry.get("missing") or ())
    if entry.get("status") == "output_missing" and missing == {"not_decodable"}:
        return "product_not_decodable"
    if entry.get("status") == "output_missing" and missing == {"not_read_in_time"}:
        return "verifier_failed"
    return "render_failed"


def _rendered(answer, names, ids, quiet=()):
    """Why the batch ``answer`` gave no render of every command ``ids`` in each render ``names``:
    [{"render", "command", "status", ...}], empty where all are rendered. ``quiet``: the ids of
    the commands of which no word is kept (the hidden commands of a block's space: what such a
    run printed and what the decoder said of its file hold the drawn value, in a command line
    or a path, and the same draw is a second capture's)."""
    problems = []
    for name in names:
        found = answer["renders"].get(name) or {"reason": "not_rendered"}
        if "commands" not in found:
            problems.append({"render": name, "status": found.get("reason") or "not_rendered"})
            continue
        for command in ids:
            record = found["commands"].get(command) or {}
            if record.get("status") != "rendered":
                said = [] if command in quiet else [" ".join(str(entry["error"]).split())[:SENTENCE]
                                                    for entry in record.get("missing") or () if entry.get("error")]
                build = found.get("build") or {}
                problems.append({"render": name, "command": command, "status": record.get("status") or "not_rendered",
                                 **({"reason": record["reason"]} if record.get("reason") else {}),
                                 **({"missing": [entry["why"] for entry in record["missing"]]} if record.get("missing") else {}),
                                 # What its tracer refused it (product_runs: said of a render that was not rendered
                                 # once more without the refusal; such a program may need what it was refused).
                                 **({"refused": list(record["refused"])} if record.get("refused") else {}),
                                 # The owner's: what the decoder said of a file it does not hold, and the last lines
                                 # of a run or a build step that did not pass.
                                 **({"said": said} if said else {}),
                                 **({"output": _tails(record["output_tail"])}
                                    if command not in quiet and _tails(record.get("output_tail")) else {}),
                                 **({"build": {**{key: build[key] for key in ("status", "step", "exit_code", "limit") if key in build},
                                               **({"output": _tails(build["output_tail"])} if _tails(build.get("output_tail")) else {})}}
                                    if record.get("status") == "build_failed" and build else {}),
                                 **({"where": record["build"]["where"]} if (record.get("build") or {}).get("where") else {})})
    return problems


def _files(answer, names, command):
    """{path: [the fingerprint of each render ``names``]} of a command's outputs and of the segments
    its first render found: every file of the command that is compared."""
    rendered = [runs.held(answer["renders"][name]["commands"][command]) for name in names]
    return {path: [found.get(path) for found in rendered] for path in rendered[0]}  # the first render's files


def _segments(graph, record):
    """The segments of a command's film by its traced render ``record`` (product_segments.table:
    the media files one step wrote and another read, each placed in the output it feeds by the
    hashes of its frames)."""
    from .. import product_segments
    return product_segments.table(graph, sorted(record["outputs"]), lambda path: record["outputs"].get(path) or (
        record["intermediates"].get(path) or {}).get("fingerprint"))


def _units(graph, narrow, wide, root, plan):
    """The units of the code by the probe command's graph (product_manifest.units): the wide need
    set cut into units, each file in exactly one, and each unit naming those of its files that a
    candidate of the narrow set does not hold (``wide``). So a first candidate that is tried
    again with the wide set needs no new units, and a reader knows which files of a unit a narrow
    candidate never had (product_result.units).

    A unit that is over what one author's scope holds (scopes.MAX_TOKENS) is split into parts, as
    the generated manifest of the job's review splits it (product_manifest.survey): by the same
    count of a file, which is the plan's measure (``plan``'s inventory; a file it does not hold
    counts nothing there), so that the parts here are the manifest's capabilities.

    A unit's size is by the one ruler a product job's size is said by (product_result.counted, of
    the original's tree ``root``): every text file by the pinned tokenizer, whatever kind of file
    it is, so that what is said of a unit before a delivery is what the result says of the same
    files (the plan's measure leaves launchers, examples and documents out). ``tokens`` is over
    all of the unit's files and ``wide_tokens`` over those the narrow set lacks: a job that
    started from the narrow set counts the unit as their difference. Each is None where a file
    of it was not counted: its size is then not known, and is not said as less."""
    from .. import product_manifest, product_result, scopes
    from ..iteration import ITERATION_MARKER, is_valid_marker_file
    if is_valid_marker_file(Path(root) / ITERATION_MARKER):
        wide = [name for name in wide if name != ITERATION_MARKER]
        narrow = [name for name in narrow if name != ITERATION_MARKER]
    measured = {name: entry["tokens"] for name, entry in ((plan.get("size_measurement") or {}).get("inventory") or {}).items()
                if isinstance(entry, dict) and type(entry.get("tokens")) is int}
    units = product_manifest.units(graph, wide, measured, narrow=set(narrow), limit=scopes.MAX_TOKENS, root=root)
    counted = product_result.counted(root, sorted(wide))
    for unit in units:
        for key, files in (("tokens", unit["files"]), ("wide_tokens", unit["wide"])):
            unit[key] = None if any(counted.get(name) is None for name in files) else sum(counted[name] for name in files)
    return units


def _private(config):
    """What no build step and no command of a render of the job ``config`` may read, by the
    paths' real names: the job's state with every job beside it (the kept reference, the
    candidates, the original's copy), the original repository, and where the job's checks make
    their trees. It is what a job's worker names as private for every check of the job
    (codex_boundary.private_paths); a render is told it by the tool itself, so the same is hidden
    where a tool is called by hand, in a process that names nothing: a candidate whose render
    copies the job's kept film finds an empty directory there on every way it is started."""
    from .. import codex_boundary
    return [str(path) for path in codex_boundary.private_paths(config)]


def _tracked(root):
    from ..iteration import ITERATION_MARKER, is_valid_marker_file
    names = sorted(filter(None, ex._git(root, "ls-files", "-z").stdout.decode("utf-8", "surrogateescape").split("\0")))
    return [name for name in names if not (name == ITERATION_MARKER and is_valid_marker_file(Path(root) / name))]


def _need(graphs, root):
    """(the narrow need set, the wide one, "trace" | "tracked"): the files of the original the
    renders of every command used, by their traces (product_trace.need). The narrow set is what
    was read, started or checked for; the wide set holds also every tracked entry of a directory
    a step listed (a program that lists the directory of a script it runs can depend on its
    neighbours). A job's first candidate is tried with the narrow set and, where that does not
    render the same, with the wide one, then with every tracked file. Where a command was not
    traced both sets are every tracked file."""
    tracked = _tracked(root)
    if not graphs or any(graph is None for graph in graphs):
        return tracked, tracked, "tracked"
    from .. import product_trace
    wide = sorted({name for graph in graphs for name in product_trace.need(graph, tracked)})
    return sorted({name for graph in graphs for name in product_trace.need(graph, tracked, listings=False)}), wide, "trace"


# Comparing by the pictures the encoder reads (see the module): what the renders of the original are asked for it,
# whether the job compares so, and what it then keeps.

PACKED = ("pictures", "picture", "pix_fmt")  # of a pack (product_visual.pack's): what every render's pictures have the same
UNHELD_AT = {"probe": {"flicker": "probe"}}  # by a command's tier: the figures its pictures are measured by and not held to, and why


def _frames_alone(report):
    """Whether the fingerprints a report compares (``_report``'s of a command's outputs, or
    product_video.compare's of one file) differ in the content of frames of the first video stream
    alone: the same structure, as many units of every stream at the same times, and every other
    stream (the sound, a second picture) the same content. Only that much of a film is made of the
    pictures its encoder reads, so only that much can be held by them."""
    first = {}
    for entry in report["streams"]:
        if entry.get("type") == "video":
            first.setdefault(entry.get("output"), entry["stream"])
    return not report["structure"] and not any(
        entry["timing"] or entry["units"][0] != entry["units"][1]
        or entry["differs"] and entry["stream"] != first.get(entry.get("output"))
        for entry in report["streams"])


def _why(found):
    """Why one render's record of one output's pictures (``record["visual"][output]`` of
    product_runs, or nothing) holds no visual comparison, as one of product_contract.WHYS; None
    where it does: it has the encoder step, the packed pictures and the digests of what else the
    step read, and the step is repeatable. A record that names a reason says it. One of what could
    not be found out where the render ran (``error``: a decoder that did not run, no time left)
    is ``not_measured``: that is nothing of the original's. Any other is read by what it lacks."""
    found = found if isinstance(found, dict) else {}
    plan = found["plan"] if isinstance(found.get("plan"), dict) else {}
    named = found.get("why") or plan.get("why")
    if named in product_contract.WHYS:
        return named
    if "error" in found:
        return "not_measured"
    if not plan or named:
        return "no_trace"  # nothing says how the film was written (or says it in a word this does not know)
    if not isinstance(found.get("pack"), dict) or not isinstance(found.get("inputs"), dict):
        return "pictures_unreadable"
    return None if found.get("repeatable") is True else "encoder_not_repeatable"


def _spoken(found):
    """What one render's record of one output's pictures says beyond a reason's code, as one short
    sentence for the owner; None where it says no more. The sentence of what could not be found
    out (``error``) or of the pictures that could not be packed, or of the trace log that could
    not be read (``said``); of a render that did
    what a trace does not follow, what that was where the record names it (``unseen``; a record
    that does not is said in the reason's own words); of an encoder step that did not write the
    render's film again (``encoder``: product_runs._unrepeated's), how it ended and the last line
    it printed (of one that wrote one other film every time, ``film_changed``, that)."""
    found = found if isinstance(found, dict) else {}
    for key in ("error", "said"):
        if isinstance(found.get(key), str) and found[key].strip():
            return " ".join(found[key].split())[:SENTENCE]
    unseen = [str(kind) for kind in found["unseen"]] if isinstance(found.get("unseen"), (list, tuple)) else []
    if unseen:  # of a traced render: which of the things a trace does not follow it did (product_trace.graph's words)
        words = {"io_uring": "it used io_uring", "mount": "it mounted a file system", "chroot": "it changed its root directory",
                 "orphans": "it had processes whose start the trace does not show"}
        browser = " (a browser's own sandbox does this, and it can be turned off inside the job's sandbox)"
        return ("the render did what a trace does not follow: " + ", ".join(words.get(kind, kind) for kind in unseen)
                + (browser if {"mount", "chroot"} & set(unseen) else ""))[:SENTENCE]
    encoder = found.get("encoder")
    if not isinstance(encoder, dict):
        return None
    step = "the step that wrote the film"
    if found.get("why") == "film_changed":  # (a film that was carried into place: the step is not the one that wrote it there)
        step, ended = "the step that read the pictures", "wrote the same film each time, which is not the film at the declared place"
    elif encoder.get("status") == "encoded":
        ended = "wrote another film than the render's"
    else:
        more = ", ".join("%s %s" % (key.replace("_", " "), encoder[key]) for key in ("exit_code", "why", "reason", "limit")
                         if encoder.get(key) is not None)
        ended = "ended as %s" % encoder.get("status") + (" (" + more + ")" if more else "")
    tail = encoder.get("output_tail") if isinstance(encoder.get("output_tail"), dict) else {}
    last = next((line for stream in ("stderr", "stdout") for line in reversed(str(tail.get(stream) or "").splitlines())
                 if line.strip()), "")
    return " ".join((step + ", run again, " + ended + (": " + last if last else "")).split())[:SENTENCE]


def _asking(block, incoming, renders=None):
    """What a render of the original is asked of the pictures its encoder reads, as fields of its
    entry of a batch (product_runs.product): nothing where the block does not ask to be compared
    by them, or declares a space (its hidden values are not compared so). The first render
    (``renders`` None; the traced one) is asked to find them: ``visual`` True. A later one is told
    what the first found (``renders``: the renders so far, by number): of each output of each
    command how its film was written (``visual``: the ``plan`` of the first render's record, or
    {"why"} where that record holds no comparison: nothing is looked for a second time), and
    where the renders before it kept their packed pictures (``visual_packs``; only a pack that a
    record says was made), which its own pictures are measured against. ``incoming``: where the
    renders keep what they wrote, by number and command."""
    if product_contract.asked(block) != "visual" or block.get("space"):
        return {}
    if renders is None:
        return {"visual": True}
    from .. import product_visual
    plans, packs = {}, {}
    for command in block["commands"]:
        name = command["id"]
        found = {number: renders[number]["commands"][name].get("visual") or {} for number in sorted(renders, key=int)}
        plans[name] = {path: found["1"][path]["plan"] if _why(found["1"].get(path)) is None else {"why": _why(found["1"].get(path))}
                       for path in command["outputs"]}
        packs[name] = {path: [str(incoming / number / name / product_visual.kept_name(path)) for number, record in found.items()
                              if isinstance((record.get(path) or {}).get("pack"), dict)] for path in command["outputs"]}
    return {"visual": plans, "visual_packs": packs}


def _not_visual(block, renders, names, files, match, problems=()):
    """Why a job whose block asks to be compared by the pictures its encoder reads is not, what
    its renders' records said of it and which output gave the reason (``_acceptance``'s
    arguments): (one of product_contract.WHYS, or None where the job is compared by them; the
    owner's sentences, at most MAX_TOLD, each with the command, the output and the render it is
    of; {"command", "output", "render"}, or None).

    The mode is one for the whole job, so one output of one command (the quick command's as any
    other's) makes every command exact. Where the reason is one output's, that output is named:
    the first sentence is its own ("<command> <output>, render <n> (<why>): ..." with what the
    record said, or with the reason's words (NOT_VISUAL) where the record is the bare code), and
    the third value says the same as the block's own words, which an event may name; the
    sentences may hold what a render printed and stay the owner's (a trial's answer gives them
    to its caller as what its renders' records said, ``acceptance.said``: data). A reason of the whole job (a
    space; renders that gave no reference) names no output and has no sentence.

    A block with a space is never compared so. Else the record of every declared output is read,
    command by command, output by output, render by render (``names``): one that holds no
    comparison says why (``_why``; a record that says nothing of pictures: the render was not
    traced, or not asked), and a render whose pictures are not as many, of the size and of the
    format of the first render's, or whose encoder step was not given the same other files, is no
    render of the same pictures (a candidate is held to the first render's, which the original
    itself then does not repeat). The reason is the first of these that is the original's own;
    ``not_measured``, which is the machine's, only where there is none of the original's. Where
    the records speak against nothing: renders whose films differ in more than the frames of the
    first video stream (the sound, another stream) or in their structure
    (``sound_not_repeatable``); renders whose films differ in those frames although their
    pictures are packs of the same bytes (the step that wrote the film made two films of the same
    pictures: ``encoder_not_repeatable``, also where each render's own step, run again, happened
    to write its film: an encoder that repeats most of the time would else be sealed, and honest
    candidates refused by chance); and a capture that gave no reference for another reason
    (``problems``; nothing was found out: ``not_measured``)."""
    if block.get("space"):
        return "hidden_values", [], None
    found_out = []  # of each record that holds no comparison: (why, its sentence, which output of which render)
    for command in block["commands"]:
        records = [((renders.get(number) or {}).get("commands") or {}).get(command["id"]) for number in names]
        for path in command["outputs"]:
            first = None
            for number, record in zip(names, records):
                if not isinstance(record, dict) or record.get("status") != "rendered":
                    continue  # no render of the command: the capture gave no reference, and says why itself
                found = record["visual"].get(path) if isinstance(record.get("visual"), dict) else None
                why, more = _why(found), _spoken(found)
                if why is None and first is None:
                    first = found
                elif why is None:
                    facts = ["%s %s and %s" % (key, first["pack"].get(key), found["pack"].get(key)) for key in PACKED
                             if found["pack"].get(key) != first["pack"].get(key)]
                    other = sorted(name for name in {*first["inputs"], *found["inputs"]}
                                   if first["inputs"].get(name) != found["inputs"].get(name))
                    if facts:
                        why, more = "pictures_unreadable", "its pictures are not what an earlier render's are: " + ", ".join(facts)
                    elif other:
                        why, more = "encoder_not_repeatable", ("the step that wrote the film was not given the files an earlier "
                                                               "render gave it: " + ", ".join(other[:MAX_TOLD]))
                if why is not None:
                    found_out.append((why, _sentence(command, path, number, why, more),
                                      {"command": command["id"], "output": path, "render": number}))
    # The reason, and the output it is of, first; then what the other records said, in their order.
    chosen = next((entry for entry in found_out if entry[0] != "not_measured"), found_out[0] if found_out else None)
    why, cause = (chosen[0], chosen[2]) if chosen else (None, None)
    said = [entry[1] for entry in ([chosen] if chosen else []) + [entry for entry in found_out if entry is not chosen]]
    if why is None and match == "tolerance":
        from .. import product_video
        for command, path in ((command, path) for command in block["commands"] for path in command["outputs"]):
            prints = files[command["id"]][path]  # one output's fingerprints, of each render
            # (a render that has none is no render of the film)
            reports = None if None in prints else [product_video.compare(prints[0], other) for other in prints[1:]]
            if reports is None or not all(_frames_alone(report) for report in reports):
                # ... of the first render that has no such film, or whose film differs from the first's in more (named
                # by its place where the records are of fewer renders than the films: a trial's forecast)
                place = prints.index(None) if reports is None else next(
                    place for place, report in enumerate(reports, 1) if not _frames_alone(report))
                number = names[place] if place < len(names) else str(place + 1)
                why, cause = "sound_not_repeatable", {"command": command["id"], "output": path, "render": number}
                said.append(_sentence(command, path, number, why))
                break
            packs = [renders[number]["commands"][command["id"]]["visual"][path]["pack"].get("sha256") for number in names]

            def two_films(earlier, later):
                """Whether two renders that gave the encoder the same pictures have two films. (Two that both have
                the first render's pictures are held to the first, and so to each other.)"""
                if packs[later] is None or packs[later] != packs[earlier] or (earlier and packs[earlier] == packs[0]):
                    return False
                found = reports[later - 1] if earlier == 0 else product_video.compare(prints[earlier], prints[later])
                return not found["equal"]

            # EVERY pair of renders, not each against the first alone: where the first render has other pictures
            # and two later ones made two films of the same pictures, the step does not repeat either.
            again = next(((earlier, later) for later in range(1, len(names)) for earlier in range(later)
                          if two_films(earlier, later)), None)
            if again:  # the same pictures, the same other files, and another film
                number = names[again[1]]
                why, cause = "encoder_not_repeatable", {"command": command["id"], "output": path, "render": number}
                said.append(_sentence(command, path, number, why, "its pictures are %s's, byte for byte, and its film is another: "
                                      "the step that wrote the film does not repeat"
                                      % ("render %s" % names[again[0]] if again[0] else "the first render")))
                break
    if why is None and match is None:
        why = "sound_not_repeatable" if any(_problem(problem) == "product_not_reproducible" for problem in problems) \
            else "not_measured"
    return why, said[:MAX_TOLD], cause


def _sentence(command, path, number, why, more=None):
    """One of the owner's sentences of ``_not_visual``: which output of which command, in which
    render, and why (the code), then what the record said beyond the code (``more``) or, of a
    bare code, the reason's own words (NOT_VISUAL)."""
    return ("%s %s, render %s (%s): %s" % (command["id"], path, number, why, more or NOT_VISUAL[why]))[:SENTENCE]


def _because(sealed):
    """Why the job of the contract ``sealed`` asked for the pictures and is not compared by them,
    in the words the capture's answer (``because``) and the freeze's events say: the reason's
    words (NOT_VISUAL) and, where one output of one command gave it (``acceptance_from``), that
    command and that output, by the block's own names. Nothing a render printed is in it: that is
    the owner's (``acceptance_said``). None where the job asked for nothing it is not given."""
    why = product_contract.acceptance(sealed)["why"]
    if not why:
        return None
    cause = sealed.get("acceptance_from")
    return NOT_VISUAL.get(why, why) + (" (command %s, output %s)" % (cause["command"], cause["output"]) if cause else "")


def _acceptance(block, renders, names, files, match, problems=()):
    """What the job asked to be compared by and what it is, as its contract seals it
    (product_contract.seal_acceptance): a block that asks for "exact" is compared as the renders'
    films say (``match``: "exact", "tolerance" or None, as the capture found it) and gives no
    reason; one that asks for "visual" is compared by the pictures its encoder reads, at the
    bounds of product_visual.VERSION, exactly where the renders gave a reference and nothing
    speaks against it (``_not_visual``), and is else compared as the films say, with that reason.
    ``renders``: the batches' renders by number; ``names``: the numbers of those the reference is
    made of; ``files``: ``_files`` of each command; ``problems``: why the capture gave no
    reference, where it gave none."""
    asked = product_contract.asked(block)
    if asked != "visual":
        return product_contract.seal_acceptance(asked, "exact")
    why = _not_visual(block, renders, names, files, match, problems)[0]
    if why is not None:
        return product_contract.seal_acceptance(asked, "exact", why=why)
    from .. import product_visual
    return product_contract.seal_acceptance(asked, "visual", bounds=product_visual.VERSION, at="pictures")


def _pictured(renders, names, command):
    """What a job that compares visually keeps of the pictures of ``command`` (see the module), from
    its renders' records: (the ``visual`` of its reference in the contract, the content of its
    VISUAL record), each by output. The contract's: how many pictures of which size and format,
    the size of the first render's pack and the digest of every render's (a kept pack is measured
    against only where it is those bytes), how many other files the encoder step read, and each
    figure's bound (product_visual.limits: the fixed one, or 1.5 times the largest reading among
    the original's own renders where that is wider; ``own`` None where no render measured a
    difference: the packs are the same bytes). A quick command (tier ``probe``) is not held to
    ``flicker`` (UNHELD_AT): its pictures may be a sample of the film's frames, and what changes
    between two frames that are not neighbours is no flicker. Its limit says so (``unheld``), the
    reading is measured and recorded all the same, and every delivered command is held to it. The
    record's: the first render's encoder step, and the digest and the mode of each of those other
    files (``inputs``, ``modes``), which the render's kept copies are held to at every comparison.
    ``modes`` is there where the render kept copies: a record without it is of a reference that
    was frozen before they were kept."""
    from .. import product_visual
    stated, planned = {}, {}
    for path in command["outputs"]:
        found = [renders[number]["commands"][command["id"]]["visual"][path] for number in names]
        readings = [reading for entry in found for reading in entry.get("own") or () if reading]
        own = {figure: max(reading.get(figure, 0) for reading in readings) for figure in product_visual.FIGURES} if readings else None
        stated[path] = {**{key: found[0]["pack"][key] for key in (*PACKED, "bytes")},
                        "sha256": [entry["pack"]["sha256"] for entry in found],
                        "limits": product_visual.limits(product_visual.VERSION, own, UNHELD_AT.get(command.get("tier"))),
                        "inputs": len(found[0]["inputs"])}
        planned[path] = {"plan": found[0]["plan"], "inputs": found[0]["inputs"],
                         **({"modes": found[0]["modes"]} if isinstance(found[0].get("modes"), dict) else {})}
    return stated, planned


def _unpacked(directory, command):
    """Take the packed pictures of ``command`` out of the render's directory ``directory``, and the
    copies of what its encoder step read beside them: a job that compares exactly reads none of
    them, and the packs are not small."""
    from .. import product_encode, product_visual
    for path in command["outputs"]:
        pack = Path(directory) / product_visual.kept_name(path)
        if pack.is_file():
            pack.unlink()
            if not any(pack.parent.iterdir()):
                pack.parent.rmdir()
        runs._dropped(pack, Path(directory) / product_encode.kept(path))


def _how(sealed):
    """How the candidates of the contract ``sealed`` are compared, in the words a freeze's event
    says after "compared": exactly, within the original's own differences, or by the pictures;
    and where the job asked for the pictures and is not compared by them, why, with the command
    and the output it is of where it is one output's (``_because``)."""
    accepted = product_contract.acceptance(sealed)
    if sealed["match"] == "visual":
        limits = [limit for found in sealed["commands"].values() for entry in (found["reference"].get("visual") or {}).values()
                  for limit in entry["limits"].values()]
        return ("by the pictures the encoder reads, within fixed bounds (version %s)" % accepted["bounds"]
                + (", or 1.5 times the original's own differences where that is more"
                   if any(limit["bound"] > limit["fixed"] for limit in limits if not limit.get("unheld")) else ""))
    return (("exactly" if sealed["match"] == "exact" else "within the original's own differences")
            + (", not by the pictures the encoder reads as it asked: " + _because(sealed) if accepted["why"] else ""))


@tool("capture_product_reference", "freeze", "Render every command of the product on the original, twice, in two fresh "
      "exports where the job's checks run, the first render traced, and keep the fingerprints of what they wrote as the "
      "job's reference. Two renders that are the same film make the job compare exactly; where the original's own renders "
      "differ in content alone it is rendered a third time and the job compares within the differences of the three; "
      "a job that asks for it (accept visual) and whose film is encoded from picture files its render wrote compares by "
      "those pictures, within fixed bounds, and the result says why where it asked and cannot. "
      "The result says which, how many commands have a reference and how many files of the original the renders read; "
      "a command without a reference is named with the reason, and the seal is then refused.",
      requires=_capturable, effects="execute_checks write_evidence", available=product_contract.enabled)
def capture_reference(ctx):
    config, job_dir = ctx.config, ctx.job_dir
    block = config[product_contract.FIELD]
    # The hidden values of the block's space, drawn from the job's own secret: rendered beside the declared
    # commands, by the block that holds them after its own (product_space).
    key = product_space.secret(job_dir) if block.get("space") else None
    drawn = product_space.draw(block, key) if key else []
    whole = product_space.extended(block, drawn)
    ids = [command["id"] for command in whole["commands"]]
    root, commit = freeze.original_root(job_dir, ctx.state.progress), config["base_commit"]
    kept = home(job_dir) / REFERENCE
    incoming = kept / (".incoming-" + uuid.uuid4().hex)
    ex._event(job_dir, PHASE, f"Rendering the product on the original: {len(ids)} "
              + ("commands" if len(ids) != 1 else "command") + f", {RENDERS} renders each, in fresh exports.")

    # What a hidden command's export created is no part of what a candidate's tree is cleaned by (TREE): that
    # list is the same for every draw, so nothing a candidate finds gone and nothing a build's record names of
    # it tells a drawn value.
    apart = product_space.ids(whole)

    def entry(number, **more):
        return {"name": str(number), "commit": commit, "commands": ids, "keep": str(incoming / str(number)),
                **({"apart": apart} if apart else {}), **more}

    def failed(batch, names):
        """Why the batch gave no render of every command (``problems``' entries), or []."""
        if batch.get("reason"):
            return [{"status": batch["reason"], **({"detail": batch["detail"]} if batch.get("detail") else {})}]
        return _rendered(batch, names, ids, quiet=set(product_space.ids(whole)))

    def other_decoder(batch, name):
        """The renders of one reference are of one decoder: a later batch made by another is no render of it."""
        if batch.get("tools") == answer.get("tools"):
            return []
        return [{"render": name, "status": "decoder_changed",
                 "detail": "this render was fingerprinted by %s, the first by %s" % (
                     json.dumps(batch.get("tools"), sort_keys=True), json.dumps(answer.get("tools"), sort_keys=True))}]

    with freeze._telling(ctx, "capture_product_reference", stage="renders", renders=RENDERS):
        # Each render of the original is a batch of its own: it asks the scheduler for one export, one build and
        # one run of every command, and no more. The first is traced; the second is told which intermediate files
        # the first found, and is held to the first's kind of node.
        hide = _private(config)
        # A job that asks to be compared by the pictures its encoder reads asks each render for them (``_asking``).
        answer = runs.send(root, whole, [entry(1, trace=True, **_asking(block, incoming))], ex._deadline(config), hide=hide)
        names, match, envelopes = ["1", "2"], None, {}
        problems = failed(answer, ["1"])
        if not problems:
            found = {command: sorted(answer["renders"]["1"]["commands"][command]["intermediates"]) for command in ids}
            second = runs.send(root, whole, [entry(2, look=found, **_asking(block, incoming, answer["renders"]))],
                               ex._deadline(config), kind=answer["node"], hide=hide)
            problems = failed(second, ["2"]) or other_decoder(second, "2")
            if not problems:
                answer["renders"]["2"] = second["renders"]["2"]
        files = {} if problems else {command: _files(answer, names, command) for command in ids}
        if not problems:
            differing = sorted((command, path) for command, found in files.items() for path, prints in found.items()
                               if None in prints or len({item["digest"] for item in prints}) > 1)
            if not differing:
                match = "exact"
            elif any(None in files[command][path] or not _tolerable(*files[command][path]) for command, path in differing):
                problems = [{"command": command, "status": "product_not_reproducible", "path": path}
                            for command, path in differing
                            if None in files[command][path] or not _tolerable(*files[command][path])]
            else:
                # The original does not render one film: a third render, and how much the three differ.
                wanted = {command + ":" + path: [str(incoming / number / command / path) for number in ("1", "2", "3")]
                          for command, found in files.items() for path in found}
                third = runs.send(root, whole, [entry(3, look=found, **_asking(block, incoming, answer["renders"]))],
                                  ex._deadline(config), kind=answer["node"], envelopes=wanted, hide=hide)
                problems = failed(third, ["3"]) or other_decoder(third, "3")
                if not problems:
                    answer["renders"]["3"] = third["renders"]["3"]
                    names.append("3")
                    files = {command: _files(answer, names, command) for command in ids}
                    envelopes = third.get("envelopes") or {}
                    # A job that is compared by the pictures its encoder reads keeps no envelope (``_recorded``):
                    # one that could not be measured is nothing its reference lacks.
                    pictured = product_contract.asked(block) == "visual" and _not_visual(
                        block, answer["renders"], names, files, "tolerance")[0] is None
                    broken = [] if pictured else sorted(
                        key for key in wanted if not isinstance(envelopes.get(key), dict) or "error" in envelopes[key])
                    uneven = sorted({*((command, path) for command, found in files.items() for path, prints in found.items()
                                       if None in prints or not all(_tolerable(prints[0], other) for other in prints[1:])),
                                     # ... and what the measurement itself found no tolerance for (a stream it does not measure)
                                     *(tuple(key.partition(":")[::2]) for key in broken if (envelopes.get(key) or {}).get("unstable"))})
                    if uneven:
                        problems = [{"command": command, "status": "product_not_reproducible", "path": path}
                                    for command, path in uneven]
                    elif broken:
                        problems = [{"command": key.partition(":")[0], "status": "envelope_unavailable",
                                     "path": key.partition(":")[2]} for key in broken]
                    else:
                        match = "tolerance"
    sealed = _recorded(ctx, answer, names, files, match, problems, envelopes, incoming, root, commit, (whole, drawn, key))
    # What the contract seals: "visual" where the job compares by the pictures (``_acceptance``), else what the films said.
    match, accepted = sealed["match"], sealed["acceptance"]
    ctx.save("product_reference", {
        **{key: sealed[key] for key in ("match", "acceptance", "node", "tools", "trace", "need_from", "problems") if key in sealed},
        "commands": {name: {"tier": found["tier"], "renders": (found["reference"] or {}).get("renders", 0)}
                     for name, found in sealed["commands"].items()}, "need": len(sealed["need"])})
    freeze._seal(ctx)
    referenced = [name for name, found in sealed["commands"].items() if found["reference"]]
    if match is None:
        lacking = [name for name in sealed["commands"] if name not in referenced]
        ex._event(job_dir, PHASE, "The original's own renders give no reference for "
                  + (", ".join(lacking[:MAX_TOLD]) + (" and others" if len(lacking) > MAX_TOLD else "") if lacking else "the product")
                  + ": " + ", ".join(sealed["problems"]) + ".", event_codes=["product_reference_unusable"])
        # What the decoder said of a film it does not hold, or the batch of why it rendered nothing: the caller
        # reads why the product cannot be held as it is (the last lines of failed steps stay the owner's).
        said = [sentence for problem in sealed.get("found") or () for sentence in (problem.get("said") or [problem.get("detail")])
                if sentence]
        return {"outcome": "failed", "problems": sealed["problems"], "commands": len(sealed["commands"]),
                "referenced": len(referenced), **({"said": list(dict.fromkeys(said))[:3]} if said else {}),
                # Whether asking again can help: every problem is the machine's, none the original's.
                "again": all(problem in MACHINE for problem in sealed["problems"]),
                "artifact": ctx.saved[-1]["id"]}
    ex._event(job_dir, PHASE, f"The product's reference is kept: {len(referenced)} "
              + ("commands" if len(referenced) != 1 else "command") + f", {len(names)} renders of the original, "
              + ("the same film each time" if len(names) == RENDERS else "which differ in content")
              + ": candidates are compared " + _how(sealed) + "."
              + f" The renders read {len(sealed['need'])} files of the original"
              + ("." if sealed["need_from"] == "trace" else " (nothing was traced: every tracked file)."),
              event_codes=["product_reference_kept", "product_match_" + match])
    return {"outcome": "captured", "match": match, "commands": len(sealed["commands"]), "renders": len(names),
            # What the job asked to be compared by; where that is the pictures and it is not compared by them, why,
            # and which output of which command it was where it is one output's.
            "asked": accepted["asked"],
            **({"why": accepted["why"], "because": _because(sealed)} if accepted["why"] else {}),
            **({"from": sealed["acceptance_from"]} if "acceptance_from" in sealed else {}),
            "trace": sealed["trace"], "need": len(sealed["need"]), "need_from": sealed["need_from"],
            "segments": sum((found["reference"] or {}).get("segments", 0) for found in sealed["commands"].values()),
            # How many values of the block's space the job holds its candidates to beside its commands.
            **({"hidden": sum(1 for found in sealed["hidden"]["commands"].values() if found["reference"])}
               if "hidden" in sealed else {}),
            "artifact": ctx.saved[-1]["id"]}


def _held_most(renders, names, command):
    """{"memory_peak_mb": the most megabytes a render of the original by ``command`` held at one look} over the
    renders ``names`` (product_runs: the sum over the run's processes at one moment, a sample), or {} where no
    render of it says one: a short run, a system whose processes cannot be read. The largest of the renders:
    the figure plans how many renders a machine holds at once (product_steps.authors_fit), and a render that
    happened to be looked at before its largest moment must not make it smaller."""
    seen = [renders[number]["commands"][command].get(runs.MEMORY_PEAK) for number in names]
    seen = [found for found in seen if type(found) is int and found > 0]
    return {runs.MEMORY_PEAK: max(seen)} if seen else {}


def _recorded(ctx, answer, names, files, match, problems, envelopes, incoming, root, commit, space):
    """Write what a capture leaves (see the module) from the batch's ``answer`` and return the
    contract. The media the batches kept under ``incoming`` goes to its place, or goes away with
    a capture that gave no reference. ``space``: the block with the hidden commands after its
    own, the values that were drawn, and the job's secret (None for a block without a space).
    ``match``: what the renders' films said of each other; the contract's own is "visual" where
    the job is compared by the pictures its encoder reads (``_acceptance``)."""
    from .. import product_encode
    config, job_dir = ctx.config, ctx.job_dir
    block, kept = config[product_contract.FIELD], home(job_dir) / REFERENCE
    whole, drawn, key = space
    # What an earlier capture of this job left goes before this one writes: its renders (a third one, where
    # this capture has two), its records and its graph would else stand beside a contract that says another thing.
    for path in sorted(kept.iterdir()) if kept.is_dir() else ():
        if path != incoming:
            shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink()
    for name in (GRAPH, SEGMENTS, UNITS):
        (home(job_dir) / name).unlink(missing_ok=True)
    renders = answer.get("renders") or {}
    first = (renders.get("1") or {}).get("commands") or {}
    sealed = {"schema_version": 1, "kind": "product_contract", "block": block, "block_sha256": records.digest(block),
              "original": {"commit": commit}, "match": match, "commands": {}, "node": answer.get("node"),
              "tools": answer.get("tools"),
              "trace": "strace" if first and all(record.get("trace") == "strace" for record in first.values()) else "none"}
    sealed["acceptance"] = _acceptance(block, renders, names, files, match, problems)
    # A job that is compared by the pictures says so as its match; ``match`` stays what the renders' films said
    # of each other (whether a third render was made: an output's ``digests``), and nothing of a tolerance is kept.
    visual = sealed["acceptance"]["mode"] == "visual"
    if visual:
        sealed["match"] = "visual"
    if sealed["acceptance"]["why"]:
        _, said, cause = _not_visual(block, renders, names, files, match, problems)
        if cause:
            # Which output of which command, in which render, gave the reason: the block's own words, which the
            # freeze's events and the capture's answer name (``_because``) ...
            sealed["acceptance_from"] = cause
            sealed["acceptance_said"] = said  # ... and the owner's: what the renders' records said of it, that output's first
    graphs = {}
    for command in whole["commands"]:
        name = command["id"]
        record = first.get(name) or {}
        reference = {}
        if match is not None:
            found = files[name]
            outputs = {path: {"digest": found[path][0]["digest"],
                              **({"digests": [item["digest"] for item in found[path]]} if match == "tolerance" else {}),
                              "frames": _units_of(found[path][0], "video"), "audio_units": _units_of(found[path][0], "audio"),
                              "picture": _picture(found[path][0]), "bytes": record["files"][path]["bytes"],
                              # The bytes of each render's file: what a kept film is held to, and what a
                              # candidate's bytes are compared with (a row reads them here, not in the records).
                              "sha256": [renders[number]["commands"][name]["files"][path]["sha256"] for number in names],
                              "bytes_equal": len({renders[number]["commands"][name]["files"][path]["sha256"]
                                                  for number in names}) == 1}
                       for path in record["outputs"]}
            graphs[name] = record.get("graph")
            segments = _segments(graphs[name], record) if graphs[name] is not None else []
            reference = {"renders": len(names), "seconds": record.get("seconds"), "cpus": record.get("cpus"),
                         **_held_most(renders, names, name),
                         "outputs": outputs, "frames": sum(entry["frames"] for entry in outputs.values()),
                         "audio_units": sum(entry["audio_units"] for entry in outputs.values()),
                         "picture": next((entry["picture"] for entry in outputs.values() if entry["picture"]), None),
                         "intermediates": {path: entry["digest"] for path, entry in record["intermediates"].items()
                                           if "fingerprint" in entry},
                         "segments": len(segments)}
            for number in names:
                source, target = incoming / number / name, kept / name / number
                rendered = renders[number]["commands"][name]
                target.parent.mkdir(parents=True, exist_ok=True)
                if source.is_dir():
                    source.rename(target)
                else:
                    target.mkdir()
                if not visual:
                    _unpacked(target, command)  # the pictures a render packed for a comparison this job does not make
                elif number != "1":
                    for path in command["outputs"]:  # the first render's copies are the ones every comparison is given
                        shutil.rmtree(target / product_encode.kept(path), ignore_errors=True)
                ex._save(target / FINGERPRINTS, {
                    "outputs": rendered["outputs"], "files": rendered["files"],
                    "intermediates": {path: entry["fingerprint"] for path, entry in rendered["intermediates"].items()
                                      if "fingerprint" in entry}})
            ex._save(kept / name / GRAPH, graphs[name] if graphs[name] is not None else {})
            ex._save(kept / name / SEGMENTS, segments)
            if visual:
                reference["visual"], planned = _pictured(renders, names, command)
                ex._save(kept / name / VISUAL, planned)
        sealed["commands"][name] = {"tier": command["tier"], "reference": reference}
    shutil.rmtree(incoming, ignore_errors=True)
    if match is not None:
        sealed["need"], sealed["need_wide"], sealed["need_from"] = _need(list(graphs.values()), root)
    else:
        sealed["need"] = sealed["need_wide"] = _tracked(root)
        sealed["need_from"] = "tracked"
    if match is None:
        sealed["problems"] = sorted({_problem(problem) for problem in problems}) or ["render_failed"]
        sealed["found"] = problems[:50]  # the owner's: which render of which command, and how it ended
    else:
        probe = product_contract.probe(block)["id"]
        tree = (renders.get("1") or {}).get("tree") or {}
        ex._save(kept / TREE, tree)
        if graphs.get(probe) is not None:
            ex._save(home(job_dir) / GRAPH, {**graphs[probe], "command": probe})
            ex._save(home(job_dir) / SEGMENTS, _loaded(kept / probe / SEGMENTS))
            # The units are cut from the graphs of every DECLARED command together, as the need set is of all of
            # them (product_trace.combine; the graph and the segments on record stay the probe's own: a replay is
            # a command's): a block of several films has the units of all of them, not of the one that is compared
            # while the job works. A hidden command's graph is no part of it.
            declared = [graphs.get(command["id"]) for command in block["commands"]]
            if len(declared) > 1 and all(graph is not None for graph in declared):
                from .. import product_trace
                together = product_trace.combine(declared)
            else:
                together = graphs[probe]
            ex._save(home(job_dir) / UNITS, _units(together, sealed["need"], sealed["need_wide"], root, ctx.read("plan.json")))
        if match == "tolerance" and not visual:
            ex._save(kept / ENVELOPES, envelopes)
            # What the contract, the bundle and a result state of the original's own differences is of the declared
            # commands alone: a count that held the hidden renders would say how many frames a drawn value has.
            apart = set(product_space.ids(whole))
            sealed["jitter"] = _jitter({name: found for name, found in files.items() if name not in apart},
                                       {name: found for name, found in envelopes.items() if name.partition(":")[0] not in apart},
                                       len(names))
            for name, found in sealed["commands"].items():
                for path, entry in found["reference"]["outputs"].items():
                    entry["envelope_sha256"] = records.digest(envelopes[name + ":" + path])
    if key is not None:
        # The hidden commands are no commands of the contract: what reads those (the bundle, a page, a result)
        # must hold no path of theirs. Kept apart, by the order of their outputs, with the commitment to the draw.
        built = {command["id"]: command for command in whole["commands"]}
        hidden = {name: sealed["commands"].pop(name) for name in product_space.ids(whole)}
        sealed["hidden"] = {"space": product_space.sealed(block, drawn, key),
                            "commands": {name: {"reference": product_space.kept(found["reference"], built[name])}
                                         for name, found in hidden.items()}}
        if match is None:
            # The owner is told which value of the space it was that the original did not render: the space's
            # declaration is wrong there, and nobody can mend it without the value. A capture may be taken again,
            # so the job forgets its secret with it: the next capture draws anew, and a value that was named is
            # no more likely to be among its values than any other.
            values = dict(zip(hidden, drawn))
            for problem in sealed["found"]:
                if problem.get("command") in values:
                    problem["value"] = values[problem["command"]]
            product_space.forget(job_dir)
    ex._save(home(job_dir) / CONTRACT, sealed)
    return sealed


# The largest figures of the originals' own differences, by the names a result gives them and an envelope's own
# (product_tolerance.envelope's ``largest``): a block's mean and a pixel's step of the picture, the sound's.
JITTER = {"largest_block_mean": "mean", "largest_pixel_step": "step", "largest_sound_rms": "rms", "largest_sound_peak": "peak"}


def _jitter(files, envelopes, renders):
    """How much the original's own renders differ, as numbers: how many renders, of the outputs'
    and segments' frames and sound units how many are not the same in all of them, and the largest
    figures of the envelopes (JITTER)."""
    prints = [found for per in files.values() for found in per.values()]
    jitter = {"renders": renders,
              "frames": sum(_units_of(found[0], "video") for found in prints),
              "frames_differing": sum(_differing(found, "video") for found in prints),
              "audio_units": sum(_units_of(found[0], "audio") for found in prints),
              "audio_units_differing": sum(_differing(found, "audio") for found in prints)}
    for envelope in envelopes.values():
        largest = envelope.get("largest") if isinstance(envelope.get("largest"), dict) else {}
        for name, key in JITTER.items():
            value = largest.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
                jitter[name] = max(jitter.get(name, 0), value)
    return jitter


def sealed_files(job_dir):
    """The files of the job's directory that its first checkpoint binds beside the plan: the product
    contract and every record of the reference. Never the media itself: the contract holds the
    digest of the bytes of each kept output, and a kept file is measured against or read again
    only where it is those bytes (product_runs._judged, _again)."""
    base = home(job_dir)
    found = [base / name for name in (CONTRACT, GRAPH, SEGMENTS, UNITS) if (base / name).is_file()]
    reference = base / REFERENCE
    found += sorted(path for path in reference.rglob("*.json")
                    if path.is_file() and (path.name in (TREE, ENVELOPES) and path.parent == reference
                                           or path.name in (GRAPH, SEGMENTS, VISUAL) and path.parent.parent == reference
                                           or path.name == FINGERPRINTS and path.parent.parent.parent == reference))
    return found


def validate(job_dir, record):
    """Hold the job's product contract and the records of its reference to the checkpoint ``record``:
    what a checkpoint of a product job is validated by in the place of a baseline of checks, before a
    resume and before a delivery (execution._validate_candidate). The checkpoint binds the contract
    by its digest, and the contract and every record of the reference are still the bytes it bound.
    A comparison asks the same before it reads one of them (``compare``).
    execution.CheckpointInvalid otherwise: a candidate compared with another reference than the sealed
    one was not compared with anything."""
    bound = {name: digest for name, digest in record["frozen_hashes"].items()
             if home(job_dir) in Path(name).parents}
    if str(home(job_dir) / CONTRACT) not in bound:
        raise ex.CheckpointInvalid("The checkpoint of this product job does not bind its product contract")
    missing = [path for path in sealed_files(job_dir) if str(path) not in bound]
    if missing:
        raise ex.CheckpointInvalid("A record of the product's reference is not the one the checkpoint sealed: "
                                   + missing[0].relative_to(job_dir).as_posix())
    ex._frozen_unchanged(bound)


def seal(ctx):
    """seal_contract of a product job (see the module): the outcome of the tool."""
    from .. import rewrite
    from .. import rewrite_stages as stages
    from ..author_selfcheck import install as install_selfcheck
    from ..capabilities import carried_paths
    from ..verification_bundle import export_product_bundle
    from . import contract as contracts
    config, job_dir, worktree = ctx.config, ctx.job_dir, ctx.worktree
    sealed = contract(job_dir)
    problem = usable(sealed)
    if problem is None and (sealed.get("block_sha256") != records.digest(config[product_contract.FIELD])
                            or (sealed.get("original") or {}).get("commit") != config["base_commit"]):
        problem = "the reference on record is of another block or of another commit than this job's"
    if problem:
        # Refused, before anything is written: no candidate can be held to it, and nothing is resumable yet.
        raise Refused("The product has no reference a candidate can be held to: " + problem
                      + "; capture_product_reference again before the seal")
    freeze.original_root(job_dir, ctx.state.progress)  # the original is still the tree the reference was rendered from
    plan, paths = ctx.read("plan.json"), ctx.paths()
    frozen_files = [Path(paths["plan_path"]), job_dir / "execution-readiness.json", *sealed_files(job_dir)]
    initial = contracts.plan_path(job_dir, contracts.INITIAL)
    records.write_bytes(initial, (job_dir / "plan.json").read_bytes())
    frozen_files.append(initial)
    # What every candidate holds as the original's: the manifest's carried files (what the renders read that is
    # no text). No baseline names a test or a check's input here: there is none.
    preserved = sorted(set(carried_paths(plan)))
    boundary = rewrite.make_workspace(job_dir / "authoring", plan)
    install_selfcheck(job_dir / "authoring", None, plan)
    counted = freeze.verifier_tokens(worktree, preserved, plan)
    notice = rewrite.verifier_notice(rewrite.verifier_paths(preserved, {}), (), counted, False, ())
    (job_dir / "authoring" / rewrite.CONTROL / rewrite.VERIFIER_FILES).write_text(
        json.dumps(notice, indent=1, ensure_ascii=False) + "\n")
    ex._save(job_dir / "rewrite-state.json", {**boundary, "protected_files": preserved,
                                              **({"verifier_tokens": counted} if counted else {})})
    frozen_files.append(job_dir / "rewrite-state.json")
    frozen_files.extend(job_dir / "authoring" / name for name in rewrite.control_snapshot(job_dir / "authoring"))
    bundle_path = job_dir / "verification-bundle.json"
    try:
        receipt = export_product_bundle(plan, sealed, bundle_path)
    except ValueError as error:
        receipt = {"schema_version": 1, "status": "unavailable", "reason": str(error)}
    ex._save(job_dir / "bundle-receipt.json", receipt)
    frozen_files.append(job_dir / "bundle-receipt.json")
    if receipt.get("status") != "unavailable":
        frozen_files.append(bundle_path)
    progress = ex._progress(config)
    ex._checkpoint(config, "frozen", ex._file_hashes(frozen_files), 0, progress=progress)
    bundle = receipt.get("status", "exported")
    referenced = sum(1 for found in sealed["commands"].values() if found["reference"])
    ex._event(job_dir, PHASE, f"The contract is sealed: {referenced} " + ("commands" if referenced != 1 else "command")
              + " with a reference, compared " + _how(sealed)
              + f"; {len(preserved)} files kept as the original's; the verification bundle is "
              + ("unavailable, which is no pass: the comparison with the reference stays the evidence."
                 if bundle == "unavailable" else str(bundle) + "."), event_codes=["contract_sealed"])
    return {"outcome": "done", "protected_files": len(preserved), "bundle": bundle, "match": sealed["match"],
            "commands": referenced, "need": len(sealed["need"])}


# The comparison of a candidate's renders with the reference.

def _comparable(state):
    if not product_contract.enabled(state.config):
        return "Only a product job compares a product"
    if not state.checkpoint:
        return "A product is compared with the sealed reference (seal_contract first)"
    return None


def _report(reference, candidate):
    """Where the candidate's fingerprints differ from the reference's, output by output, as one
    report: product_video.compare's of each output, the findings of all of them with the output's
    path, and whether all are equal. product_video.Incomparable where another decoder made them."""
    from .. import product_video
    reports = {path: product_video.compare(reference[path], candidate[path]) for path in reference}
    return {"equal": all(found["equal"] for found in reports.values()),
            "structure": [{"output": path, **entry} for path, found in reports.items() for entry in found["structure"]],
            "streams": [{"output": path, **entry} for path, found in reports.items() for entry in found["streams"]]}


def _magnitude(parts):
    """How far a command's differing outputs are from the reference, as one flat set of numbers
    (each part: product_runs._judged's ``magnitude`` of one output, or one that could not be
    measured): the frames compared and those that differ, the first frame that does, and the
    largest mean and the largest single step. {} where nothing was measured."""
    measured = [part for part in parts if isinstance(part, dict) and "error" not in part]
    if not measured:
        return {}
    firsts = [part["first"] for part in measured if part.get("first") is not None]
    return {"frames": sum(part["frames"] for part in measured),
            "frames_differing": sum(part["frames_differing"] for part in measured),
            "first": min(firsts) if firsts else None,
            "largest_mean": max(part["largest_mean"] for part in measured),
            "largest_step": max(part["largest_step"] for part in measured)}


def _sums(job_dir, name, entry):
    """[{path: the digest of the bytes of each output}, one for each render of the reference] of
    the command ``name``, whose reference in the contract is ``entry``: as the contract holds
    them, or, for a contract that was sealed without them, as the renders' records do."""
    numbers = range(entry["renders"])
    if all(isinstance(found.get("sha256"), list) and len(found["sha256"]) == entry["renders"] for found in entry["outputs"].values()):
        return [{path: found["sha256"][number] for path, found in entry["outputs"].items()} for number in numbers]
    return [{path: found["sha256"] for path, found in fingerprints(job_dir, name, number + 1)["files"].items()} for number in numbers]


def _held(job_dir, sealed, name, record, other):
    """What a candidate's render of the command ``name`` is held against: ({path: the first
    reference render's fingerprint of each output}, {path: the digests that are the reference's},
    {path: the digest of each intermediate of the first reference render}), or None where they
    cannot be said. ``other``: the batch's decoder is not the one the reference was fingerprinted
    by. Then they are what the batch read of the kept reference again (``record["reference"]``,
    product_runs._again): every kept file of every output has to have been read, and in a job
    that compares exactly they all have to be one film for this decoder too; else None. An
    intermediate that was not read again is left out of the third (where the difference lies is
    then not said)."""
    entry = sealed["commands"][name]["reference"]
    if not other:
        first = fingerprints(job_dir, name, 1)
        segments = _loaded(home(job_dir) / REFERENCE / name / SEGMENTS)
        return (first["outputs"], {path: found.get("digests") or [found["digest"]] for path, found in entry["outputs"].items()},
                {segment["path"]: segment["digest"] for segment in segments})
    read = record.get("reference") or {}
    if any(not read.get(path) or len(read[path]) != entry["renders"] or any("error" in found for found in read[path])
           for path in entry["outputs"]):
        return None
    digests = {path: [found["digest"] for found in read[path]] for path in entry["outputs"]}
    if sealed["match"] == "exact" and any(len(set(found)) != 1 for found in digests.values()):
        return None  # the renders of the original are not one film for this decoder
    return ({path: read[path][0] for path in entry["outputs"]}, digests,
            {path: found[0]["digest"] for path, found in read.items()
             if path not in entry["outputs"] and found and "error" not in found[0]})


def _named(head):
    """The name of the folder a comparison of the commit ``head`` keeps its pictures in: the first
    16 hex digits of the commit's id, so that the same code compared again writes where it wrote
    before and other code writes beside it. None where ``head`` is no commit's id (40 or 64 hex
    digits): such a comparison keeps no pictures, for a folder is never named by a string that
    was not held to what a name is (product_runs.KEPT_AT)."""
    if not isinstance(head, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", head):
        return None
    return head[:16] if runs.KEPT_AT.fullmatch(head[:16]) else None


def _pictured_against(job_dir, sealed, against, head):
    """Add to ``against`` (what a comparison's batch holds a candidate's files against, by command
    and output: product_runs._judged) what a job that compares visually holds each output's
    pictures and film to, as its ``visual``: the original's encoder step and the digests of the
    other files that step read (``plan``, ``inputs``: the command's VISUAL record, which the
    checkpoint binds), where the first render keeps its copy of each of those files and the mode
    of each (``copies``, ``modes``: the step is run with the copies, each held to its digest and
    its mode; both None for a reference whose record has no ``modes``: one that was frozen before
    the copies were kept, whose step is run with the candidate's own files where they are the
    original's bytes. A record that has them names the copies whether they are there or not:
    copies that were lost are an error of the comparison, never the older rule), the kept pack of
    each render of the original with the digest the contract
    holds of it (``packs``, ``sha256``: a pack that is not those bytes is not measured against),
    what a candidate's pack has to be to be measured at all (PACKED), each figure's bound
    (``limits``), and where the pictures of the worst frames go: ``evidence``, the output's
    directory in the job's private state, which every render is kept from, and ``evidence_at``,
    the name of this comparison's own folder in it (``_named`` of ``head``, the commit that is
    compared), which the output's verdict in the row then says. Nothing is taken away here, where
    the comparison is only asked: what an earlier comparison of the SAME commit left in that
    folder goes when the batch has measured the pictures it writes there (product_runs._within),
    so a comparison whose batch measures nothing (it failed, or its measuring ended in an error)
    leaves the pictures where the earlier row says they are. The folders of the other comparisons
    always stay, because a delivery is often decided by an older comparison than the last one
    (the last attempt was put back) and its report shows the pictures its row names. Nothing is
    pruned. Both are None where ``head`` names no folder: that comparison keeps no pictures."""
    from .. import product_encode, product_visual
    at = _named(head)
    for name, held in against.items():
        entry = sealed["commands"][name]["reference"]
        recorded = _loaded(home(job_dir) / REFERENCE / name / VISUAL)
        for path, found in entry["visual"].items():
            evidence = home(job_dir) / EVIDENCE / name / hashlib.sha256(path.encode("utf-8")).hexdigest()[:16]
            beside = render_directory(job_dir, name, 1) / product_encode.kept(path)
            modes = recorded[path].get("modes") if isinstance(recorded[path].get("modes"), dict) else None
            held[path]["visual"] = {
                "plan": recorded[path]["plan"], "inputs": recorded[path]["inputs"],
                "copies": None if modes is None else product_encode.copies(beside, recorded[path]["plan"]), "modes": modes,
                "packs": [str(render_directory(job_dir, name, number) / product_visual.kept_name(path))
                          for number in range(1, entry["renders"] + 1)],
                "sha256": found["sha256"], "limits": found["limits"], **{key: found[key] for key in PACKED},
                "evidence": str(evidence) if at is not None else None, "evidence_at": at}


def _bounded(row, difference, report, verdicts):
    """The row of a render whose film is not one of the reference's, or whose film is and whose
    pictures are not what the original's render left (``_once``: such an output is none of the
    difference's ``outputs``, and its verdict names a missing picture or other ``facts``), in a
    job that compares visually (see the module): ``row`` with its status. ``report``: where the
    fingerprints differ (``_report``); ``verdicts``: of each such output what the batch found of its pictures and
    its film (``judged[output]["visual"]`` of product_runs: product_visual.judge's figures, with
    ``missing``, the pictures the candidate lacks, and ``film``, whether its film is the re-encode
    of its own pictures; {"error"} where it could not be measured; None where the batch said
    nothing). ``different``, with ``difference``: the fingerprints differ in more than the
    frames of the first video stream, or a verdict names a missing picture, a film that is not
    held, or is not within the bounds (other pictures than the reference's too: its ``facts``).
    ``not_compared`` (``visual_unavailable``) where nothing failed and an output has no verdict:
    nothing is said of the candidate then, and the row keeps none. It keeps why, for the owner
    who is told to resume: the sentence of each output whose verdict is an error (``unmeasured``:
    {output: one line of at most SENTENCE characters}, the name a row of a job that compares
    exactly has for such sentences in its ``difference``). It is a key of the row's own, and no
    ``difference``: nothing was compared, no reader of a row's difference is given one to read,
    and the tool's caller, who reads of a row what ``compare`` names, is told nothing of the
    sentence, which may name a place of the verifier's. Else ``within_bounds``. A row that is
    different or within the bounds keeps the verdicts (``difference``'s ``visual``), each as the
    batch made it: one that names the pictures of its worst frames (``evidence``) names the
    folder that holds them too (``evidence_at``, in the output's directory under EVIDENCE)."""
    reached = {path: verdict for path, verdict in verdicts.items() if isinstance(verdict, dict)}
    measured = [verdict for verdict in reached.values() if "error" not in verdict]
    if reached:
        difference = {**difference, "visual": reached}
    if not _frames_alone(report) or any(verdict.get("missing") or (verdict.get("film") or {}).get("held") is not True
                                       or verdict.get("within") is not True for verdict in measured):
        return {**row, "status": "different", "difference": difference}
    if len(measured) < len(verdicts):
        unmeasured = {path: " ".join(str(verdict["error"]).split())[:SENTENCE] for path, verdict in reached.items()
                      if "error" in verdict}
        return {**row, "reason": "visual_unavailable", **({"unmeasured": unmeasured} if unmeasured else {})}
    return {**row, "status": "within_bounds", "difference": difference}


def _not_left(verdict):
    """Whether the batch's verdict of an output whose film is the reference's says that its render
    did not leave the pictures its encoder step is given (``missing``, ``facts``), or that this
    could not be found out (``error``). Any other verdict of such an output says nothing against
    it: a batch whose decoder is not the sealed one cannot know the reference's film by its digest
    and measures every film, and pictures that were measured were left."""
    return isinstance(verdict, dict) and bool("error" in verdict or verdict.get("missing") or verdict.get("facts"))


def _unsaid(rows):
    """What a comparison's event says of why nothing could be said of a command, in a job that
    compares visually: of the first of ``rows`` that is not compared for it (``visual_unavailable``)
    and keeps why (``unmeasured``), (its id, the sentence of the first of its outputs in one line
    of at most EVENT_SENTENCE characters). None where no row is such. An event is of the job's
    public record, which a page shows: for a sentence that may name a place (it holds a ``/``:
    what a decoder or the system said of a file) the second is None, and the event says where
    the sentence is kept."""
    for row in rows:
        kept = row.get("unmeasured") if row.get("reason") == "visual_unavailable" else None
        if isinstance(kept, dict) and kept:
            sentence = " ".join(str(kept[min(kept)]).split())[:EVENT_SENTENCE]
            return str(row.get("id")), sentence if sentence and "/" not in sentence else None
    return None


def _share(verdicts):
    """What the tool's caller reads of a row's verdicts in a job that compares visually ({output:
    product_visual.judge's}), of the output that used the largest share of a bound: that share,
    which figure it is of, and how many of that output's frames lie above a bound of any figure.
    {} where no output was measured. Numbers and a figure's name: no path, nothing of the reference."""
    measured = [verdict for verdict in verdicts.values()
                if isinstance(verdict.get("share"), (int, float)) and not isinstance(verdict["share"], bool)]
    if not measured:
        return {}
    worst = max(measured, key=lambda verdict: verdict["share"])
    count, counted = 0, -1  # the frames of the ranges of every figure, each frame once
    for first, last in sorted(tuple(span) for figure in (worst.get("figures") or {}).values() for span in figure.get("outside") or ()):
        count += max(0, last - max(first, counted + 1) + 1)
        counted = max(counted, last)
    return {"share": worst["share"], "worst": worst.get("worst"), "outside": count}


def _row(job_dir, sealed, command, record, node_reason, other=False):
    """One command's row of a comparison's observation (see the module) from its render's record.
    ``other``: the batch's decoder is not the sealed one (``_held``).

    In tolerance mode a render that is outside the tolerance by what was measured alone
    (product_runs.outside: frames or sound too far, and no difference of structure, of timing, of
    an exact frame or of another stream) was rendered once more by the batch (the record's
    ``second``), and the command is ``different`` only where BOTH renders are: an original whose
    chance is one draw a render puts an honest render outside its kept ones now and then. Where the
    second render is the reference's or within the tolerance, the row is that render's, says
    ``within_tolerance`` and ``renders: 2``, and keeps what the first one differed by (``first``);
    else it is the first render's, with ``renders: 2`` and how the second ended (``second``). A
    render that is different for anything firmer is never looked at twice, and a job that compares
    exactly renders once."""
    first = _once(job_dir, sealed, command, record, node_reason, other)
    second = (record or {}).get("second")
    # Only a row that was held to the tolerance has its verdicts (``_once``): one that is different by its
    # structure or its times, or of a job that compares exactly, has none, and stands as it is.
    if not isinstance(second, dict) or not runs.outside(((first.get("difference") or {}).get("tolerance") or {}).values()):
        return first
    again = _once(job_dir, sealed, command, second, None, other)
    if again["status"] in ("identical", "within_tolerance"):
        return {**again, "status": "within_tolerance", "renders": 2, "first": first["difference"]}
    return {**first, "renders": 2, "second": {key: again[key] for key in ("status", "reason", "difference") if key in again}}


def _end(record):
    """Of the record of a render that did not pass, what says how it ended beside what its row says:
    ``reason`` where its own program could not be started (not_started) with the ``error``, the
    ``limit`` it passed, the declared outputs that are none (``missing``: [{"path", "why"}]), and
    that it printed more than is kept (``output_truncated``). The owner's, in the observation's
    ``ended``; and what a repair of a declared command is told how it ended from
    (product_steps.failed). {} of a record that says none of it."""
    if not isinstance(record, dict) or record.get("status") in ("rendered", "build_failed"):
        return {}
    return {**({"reason": "not_started", **({"error": record["error"]} if record.get("error") else {})}
               if record.get("reason") == "not_started" else {}),
            **({"limit": record["limit"]} if record.get("limit") else {}),
            **({"missing": [{key: entry[key] for key in ("path", "why") if key in entry} for entry in record["missing"]]}
               if record.get("missing") else {}),
            **({"output_truncated": True} if record.get("output_truncated") else {})}


def _once(job_dir, sealed, command, record, node_reason, other=False):
    """The row of ONE render of a command (``_row``), from that render's record."""
    from .. import product_video
    name, entry = command["id"], sealed["commands"][command["id"]]["reference"]
    row = {"id": name, "tier": command["tier"], "status": "not_compared", "bytes_equal": None,
           "seconds": (record or {}).get("seconds"),
           **{key: entry.get(key) for key in ("frames", "audio_units", "picture")}}
    if node_reason is not None:
        # Nothing can be said of the candidate (NOT_COMPARED), or its tree could not be exported for what it holds
        # (a link that leaves the tree): that one is its own failure.
        return {**row, "reason": node_reason} if node_reason in NOT_COMPARED else {**row, "status": "failed", "reason": node_reason}
    if record is None:
        return {**row, "reason": "export_unavailable"}
    status = record["status"]
    if record.get("reason") == "budget_exhausted":
        return {**row, "reason": "budget_exhausted"}
    if status == "build_failed":
        return {**row, "status": "not_built", "difference": {"build": {"status": record["build"]["status"],
                                                                        "where": record["build"]["where"]}}}
    if record.get("reason") == "verifier_failed":
        return {**row, "reason": "verifier_failed"}  # the run was never started, for a reason that is none of the tree's
    if status != "rendered":
        whys = [found["why"] for found in record.get("missing") or ()]
        if status == "output_missing" and whys and set(whys) == {"not_read_in_time"}:
            # The film was made, and the verifier's decoder did not read it in the time it had: nothing is said of it.
            return {**row, "reason": "verifier_failed", "missing": whys}
        return {**row, "status": "failed", "reason": status, **({"missing": whys} if whys else {})}
    held = _held(job_dir, sealed, name, record, other)
    if held is None:
        return {**row, "reason": "decoder_changed"}  # the kept reference could not be read again by this decoder
    outputs, digests, parts = held
    try:
        report = _report(outputs, record["outputs"])
    except product_video.Incomparable:
        return {**row, "reason": "decoder_changed"}
    sums = _sums(job_dir, name, entry)[:1 if sealed["match"] == "exact" else None]
    mine = {path: found["sha256"] for path, found in record["files"].items()}
    row["bytes_equal"] = mine in sums
    differing = sorted(path for path in entry["outputs"] if record["outputs"][path]["digest"] not in digests[path])
    judged = record.get("judged") or {}
    # In a job that compares visually an output whose film is the reference's has a verdict all the same where its
    # render did not leave the pictures its encoder step is given (product_runs._unleft), or where that could not
    # be found out: a command with such an output is not identical, and ``_bounded`` says what it is.
    unleft = [path for path in sorted(entry["outputs"]) if path not in differing
              and _not_left((judged.get(path) or {}).get("visual"))] if sealed["match"] == "visual" else []
    if not differing and not unleft:
        return {**row, "status": "identical"}
    segments = _loaded(home(job_dir) / REFERENCE / name / SEGMENTS)
    apart = [segment["id"] for segment in segments if segment["path"] in parts
             and (record["intermediates"].get(segment["path"]) or {}).get("digest") != parts[segment["path"]]]
    difference = {**report, "outputs": differing, "segments": apart,
                  "magnitude": _magnitude([(judged.get(path) or {}).get("magnitude") for path in differing])}
    # An output whose distance from the reference could not be measured, and why (the kept film is not the bytes
    # the reference recorded, the decoder did not run): the row is decided by the fingerprints all the same.
    unmeasured = {path: (judged[path]["magnitude"]["error"]) for path in differing
                  if isinstance((judged.get(path) or {}).get("magnitude"), dict) and "error" in judged[path]["magnitude"]}
    if unmeasured:
        difference["unmeasured"] = unmeasured
    if sealed["match"] == "visual":  # held by the pictures the encoder read, and the film by its re-encode
        return _bounded(row, difference, report, {path: (judged.get(path) or {}).get("visual") for path in [*differing, *unleft]})
    tolerable = sealed["match"] == "tolerance" and not report["structure"] and not any(
        found["timing"] or found["units"][0] != found["units"][1] for found in report["streams"])
    if not tolerable:
        return {**row, "status": "different", "difference": difference}
    # Within the original's own differences, or not: what the batch measured of each differing output
    # (product_tolerance.judge: numbers and frame ranges). One that could not be measured says nothing of the
    # candidate (the kept reference is not what the envelope was made of, the measurement did not run).
    verdicts = {path: (judged.get(path) or {}).get("tolerance") for path in differing}
    if any(not isinstance(verdict, dict) or "error" in verdict for verdict in verdicts.values()):
        return {**row, "reason": "tolerance_unavailable"}
    difference["tolerance"] = verdicts
    within = all(verdict.get("within") is True for verdict in verdicts.values())
    return {**row, "status": "within_tolerance" if within else "different", "difference": difference}


@tool("compare_product", "verify", "Render the product's commands on the current candidate, in a fresh export of its commit "
      "where the reference was rendered, and compare what they wrote with the reference: tier probe renders the one quick "
      "command the job compares while it works, tier full every command that is delivered. Each command is identical, "
      "within_tolerance (a job whose original's own renders differ), within_bounds (a job that compares by the pictures "
      "its encoder reads: with the largest share of a bound that was used), different (with the frames, how far and which "
      "segments), not_built, failed, or not_compared (never the candidate's failure). Saves the observation acceptance reads.",
      params={"tier": {"type": "string", "enum": list(TIERS), "default": "probe",
                       "description": "probe: the quick whole render; full: every command of the tier full."},
              "commands": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": product_contract.MAX_COMMANDS,
                           "description": "The ids of the commands to render in place of the tier's."},
              "hidden": {"type": "boolean", "default": True,
                         "description": "false: the declared commands alone, for a comparison while the work goes on. "
                                        "The comparison a delivery is decided by is of the tier full with the hidden "
                                        "values of the block's space, which is what true asks for."}},
      requires=_comparable, effects="execute_checks write_evidence", available=product_contract.enabled)
def compare(ctx, tier="probe", commands=None, hidden=True):
    from . import ledger, verify
    config, job_dir = ctx.config, ctx.job_dir
    # What a candidate is held to is what the job sealed: the contract and every record of the reference are
    # held to the checkpoint before one of them is read. A record that is not the bound one ends the call: an
    # answer made of it would stay evidence after the file was put back.
    try:
        validate(job_dir, ctx.checkpoint)
    except ex.CheckpointInvalid as error:
        raise Refused("The product's reference is not the one this job sealed, so nothing is compared with it: "
                      + " ".join(str(error).split())[:300]) from None
    block, sealed = config[product_contract.FIELD], contract(job_dir)
    problem = usable(sealed)
    if problem:
        raise Refused("The product has no reference to compare with: " + problem)
    known = {command["id"]: command for command in block["commands"]}
    if commands is not None:
        unknown = sorted(set(commands) - set(known))
        if unknown:
            raise Refused("The product has no command " + ", ".join(unknown[:MAX_TOLD]))
        chosen = [known[name] for name in known if name in set(commands)]
    else:
        chosen = [product_contract.probe(block)] if tier == "probe" else product_contract.commands(block, "full")
    chosen = [command for command in chosen if sealed["commands"][command["id"]]["reference"]]
    if not chosen:
        raise Refused("None of these commands has a reference")
    # The hidden values of the block's space are compared with every command that is delivered: drawn again from
    # the job's secret, which has to open the commitment the contract holds (product_space). Where it does not
    # (the secret is gone, the block is another), nothing is said of the candidate at them. A comparison that
    # is asked for the declared commands alone (``hidden`` false: the order's, between the layers of its work)
    # renders none of them: a candidate that is rendered at a drawn value before its authors are called again
    # could tell them the value by what it renders there. It is then no evidence of a delivery (acceptance asks
    # for a row of every hidden command).
    with_hidden, whole, hidden, unopened = hidden is not False, block, set(), []
    held = (sealed.get("hidden") or {}).get("commands") or {}
    if tier == "full" and commands is None and with_hidden and held:
        try:
            key = product_space.secret(job_dir, make=False)  # the job's own, from its freeze: none is made here
        except ValueError:
            key = None  # what stands there is no secret: it opens nothing
        if product_space.opens(sealed["hidden"]["space"], block, key):
            whole = product_space.extended(block, product_space.draw(block, key))
            extra = [command for command in whole["commands"]
                     if command["id"] in held and product_space.read(held[command["id"]]["reference"], command)]
            sealed = {**sealed, "commands": {**sealed["commands"], **{
                command["id"]: {"tier": product_space.TIER,
                                "reference": product_space.read(held[command["id"]]["reference"], command)}
                for command in extra}}}
            chosen, hidden = [*chosen, *extra], {command["id"] for command in extra}
        else:
            unopened = sorted(held)
    ids = [command["id"] for command in chosen]
    envelopes = _loaded(home(job_dir) / REFERENCE / ENVELOPES) if sealed["match"] == "tolerance" else {}
    against, look, kept = {}, {}, {}
    for name in ids:
        entry = sealed["commands"][name]["reference"]
        numbers = range(1, entry["renders"] + 1)
        sums = _sums(job_dir, name, entry)
        # ``sha256``: the bytes the reference recorded of each kept file: one that is not those bytes is not
        # measured against (product_runs._judged).
        against[name] = {path: {"digests": found.get("digests") or [found["digest"]],
                                "media": [str(render_directory(job_dir, name, number) / path) for number in numbers],
                                "sha256": [found_[path] for found_ in sums],
                                "envelope": envelopes.get(name + ":" + path)} for path, found in entry["outputs"].items()}
        look[name] = sorted(entry["intermediates"])
        # The kept files of the reference, for a batch whose decoder is not the sealed one: it reads them again
        # (product_runs._again). An output's is held to the bytes the reference recorded of it; an intermediate's
        # says only where a difference lies.
        kept[name] = {**{path: {"media": against[name][path]["media"], "sha256": against[name][path]["sha256"]}
                         for path in entry["outputs"]},
                      **{path: {"media": [str(render_directory(job_dir, name, 1) / path)]} for path in entry["intermediates"]}}
    if sealed["match"] == "visual":
        # ... and what each output's pictures and film are held to, with the folder this comparison's pictures go to
        _pictured_against(job_dir, sealed, against, (ctx.checkpoint.get("candidate_tree") or {}).get("head"))
    try:
        from .. import product_video
        mine = runs._decoder(product_video.tools())
    except (OSError, ValueError):
        mine = None  # the batch says what it lacks
    ex._event(job_dir, COMPARE_PHASE, f"Rendering {len(ids)} " + ("commands" if len(ids) != 1 else "command")
              + " of the product on the candidate, in a fresh export, to compare with the reference.",
              attempt=verify._number(ctx.state))

    def look_at():
        tree = ctx.checkpoint["candidate_tree"]
        with freeze._telling(ctx, "compare_product", stage="renders", renders=1):
            answer = runs.send(ctx.worktree, whole, [{
                "name": "candidate", "commit": tree["head"], "commands": ids, "look": look, "against": against,
                "decoder": sealed.get("tools"), "kept": kept, "reread": mine is not None and mine != sealed.get("tools"),
                # In tolerance mode a render that is outside by what was measured alone is rendered once more (``_row``).
                "confirm": sealed["match"] == "tolerance",
                "original": _loaded(home(job_dir) / REFERENCE / TREE)}], ex._deadline(config), kind=sealed["node"],
                hide=_private(config))
        found = answer["renders"].get("candidate") or {}
        reason = answer.get("reason") or found.get("reason")  # of the batch as a whole, or of this render's export
        # Another release of the decoder, or another build of it, than the reference was fingerprinted by: the
        # rows are then made of the kept reference as this batch's decoder read it again.
        other = answer.get("tools") != sealed.get("tools")
        rows = [product_space.row(_row(job_dir, sealed, command, (found.get("commands") or {}).get(command["id"]), reason, other))
                for command in chosen]
        rows += [{"id": name, "tier": product_space.TIER, "status": "not_compared", "reason": "space_changed"}
                 for name in unopened]
        ended = {name: said for name, said in ((name, _end(record)) for name, record in (found.get("commands") or {}).items()
                                               if name not in hidden) if said}
        statuses = {row["status"] for row in rows}
        outcome = next((status for status in OUTCOMES
                        if status in statuses or status == "different" and "failed" in statuses), "not_compared")
        return {"kind": KIND, "tier": tier, "candidate": ledger.candidate(ctx.state), "match": sealed["match"], "commands": rows,
                "outcome": outcome, "node": answer.get("node"), "tools": answer.get("tools"),
                # The decoder that compared is ``tools``; where it is not the one the reference was sealed with,
                # that one is named too: the reference was read again by ``tools``.
                **({"reference_tools": sealed.get("tools")} if other else {}),
                # The owner's: what the candidate's build and failed runs printed, and what was taken out of its tree.
                "build": found.get("build"),
                # (``encoder``: of a job that compares visually, what the original's encoder step printed where it
                # did not pass on the candidate's pictures, by output.)
                "tails": {name: {**(record.get("output_tail") or {}),
                                 **({"encoder": record["encoder_tail"]} if record.get("encoder_tail") else {})}
                          for name, record in (found.get("commands") or {}).items()
                          if (record.get("output_tail") or record.get("encoder_tail"))
                          and name not in hidden},  # a hidden run prints its command line
                # ... how a run that did not pass ended, where its record says more than its row (``_end``):
                # there only where a record says any of it, and never of a hidden run.
                **({"ended": ended} if ended else {}),
                # ... and what the decoder said of a file it does not hold as a film.
                "said": {name: [" ".join(str(entry["error"]).split())[:SENTENCE] for entry in record["missing"] if entry.get("error")]
                         for name, record in (found.get("commands") or {}).items()
                         if name not in hidden and any(entry.get("error") for entry in record.get("missing") or ())}}

    record, artifact = verify._observe(ctx, "product comparison", KIND, look_at)
    ex._save(verify._records(ctx) / "product.json", record)
    counted = {status: sum(1 for row in record["commands"] if row["status"] == status) for status in STATUSES}
    twice = sum(1 for row in record["commands"] if row.get("renders") == 2)
    unsaid = _unsaid(record["commands"])  # why nothing could be said of a command whose pictures were not measured
    ex._event(job_dir, COMPARE_PHASE, "The candidate's renders against the reference: "
              + ", ".join(f"{count} {status.replace('_', ' ')}" for status, count in counted.items() if count)
              + (f" ({twice} rendered twice)" if twice else "") + "."
              + ("" if unsaid is None else " Nothing could be said of " + unsaid[0] + ": "
                 + (unsaid[1] or "why is kept in the comparison's record (the row's unmeasured).")),
              attempt=verify._number(ctx.state), event_codes=["product_" + record["outcome"]])
    def told(row):
        """Of a row what the tool's caller reads: enums, counts, frame numbers and segment ids; in a job that
        compares visually also how much of a bound its worst output used (``_share``). Never a sentence: why
        an output could not be measured (the row's ``unmeasured``) is the owner's, in the record."""
        short = {key: row[key] for key in ("id", "tier", "status", "bytes_equal", "seconds", "reason", "renders") if key in row}
        difference = row.get("difference") or {}
        if "magnitude" in difference:
            short.update(first=difference["magnitude"].get("first"), segments=difference["segments"],
                         frames_differing=difference["magnitude"].get("frames_differing"))
        if isinstance(difference.get("visual"), dict):  # a job that compares visually: how near the bounds
            short.update(_share(difference["visual"]))
        return short
    return {"outcome": record["outcome"], "tier": tier, "match": record["match"], "artifact": artifact,
            "commands": [told(row) for row in record["commands"]]}
