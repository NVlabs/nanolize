# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The run page of a product job (a job whose manifest declares a product: what its commands render is
its contract): the phases and tools it adds to the page's tables, the names of its six stages, the
contract card that stands where another run has its selection, its units, its comparisons with the
reference and its last good candidate, and that nothing of this reaches the page of any other job.
Every declared command decides such a job (the manifest's commands of the tier probe as of the tier
full, and the hidden ones the job drew at its freeze); of a hidden command a page is given its id, its
tier and how its render compared; and no view of a product job carries a size target.

The records are written by hand, in the shapes the job's own tools write them: a configuration that
holds the manifest's ``product`` block, a journal of its calls, and the files under the job's
``product`` directory. The tools themselves, and the two answers of job_tools that make a product job
keep a controller job's records, are other modules' (job_tools.product, job_tools.product_steps,
job_tools.ledger.enabled, job_tools.layering): where this tree does not have them yet, ``product_job``
stands in for them, and it steps aside once they are there."""
import contextlib
import importlib.util
import json
from pathlib import Path
import re
import tempfile
import time
import unittest
from unittest import mock

from nanolize import job_tools, product_contract, product_result, run_dashboard as rd, run_flow, run_watch, trajectory
from nanolize.job_tools import JOURNAL, ledger
from test_run_flow import CONTROLLER, FIXED, job, op, session, start, view as flow_view

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "nanolize" / "assets"
# What no page may show: a reference's digest, a command's arguments, an environment value, a path outside the tree.
DIGEST = "d1c0ffee" * 8
SECRET_ARG, SECRET_ENV, OUTSIDE = "--secret-render-flag", "s3cr3t-env-value", "/private/home/owner/out/film.mp4"
PRIVATE = (DIGEST, SECRET_ARG, SECRET_ENV, OUTSIDE, "/private", "SECRET_NAME")
PRODUCT = {
    "kind": "video",
    "build": [{"argv": ["make", SECRET_ARG], "timeout": 900, "env": {"SECRET_NAME": SECRET_ENV}, "network": True}],
    "env": {"SECRET_NAME": SECRET_ENV},
    "commands": [
        {"id": "film-small", "tier": "probe", "argv": ["./render.sh", "384", SECRET_ARG], "outputs": ["out/film-384.mp4"],
         "cpus": 8, "gpus": 0, "timeout": 900, "env": {"SECRET_NAME": SECRET_ENV}, "limits": {"processes": 64}},
        {"id": "film", "tier": "full", "argv": ["./render.sh", SECRET_ARG], "gpus": 1, "timeout": 3600,
         "outputs": ["out/film.mp4", OUTSIDE, "../escape.mp4", "out/../../escape.mp4", ".git/objects/x"]},
    ],
}
CONFIG = {"strategy": {"name": "product"}, "product": PRODUCT, "mode": "rewrite",
          "manifest": {"capabilities": [{"id": "product", "label": "Product"}, {"id": "unit-scene-a", "label": "Scene A"}]}}
UNITS = [
    {"id": "unit-scene-a", "label": "Scene A", "files": ["scene_a/main.c", "scene_a/util.c"], "depends_on": ["unit-shared-1"],
     "replay": [1], "programs": ["scene_a"]},
    {"id": "unit-scene-b", "label": "Scene B", "files": ["scene_b/main.c"], "depends_on": ["unit-shared-1"]},
    {"id": "unit-shared-1", "label": "Shared", "files": ["common/draw.h"], "depends_on": []},
    {"id": "unit-driver", "label": "Driver", "files": ["render.sh", OUTSIDE], "depends_on": []},
]
# The sealed contract as the freeze writes it (job_tools/product.py: each command is {"tier", "reference"}, and the
# reference holds its frames, audio units and picture size beside the outputs' digests, which are never shown); what
# the original's own renders differ by, under the names a result writes; the files the renders need.
SEALED = {"match": "tolerance", "trace": "strace", "need": ["scene_a/main.c", "scene_a/util.c", "render.sh"], "product": PRODUCT,
          "commands": {"film": {"tier": "full", "reference": {"renders": 2, "frames": 2880, "audio_units": 5184, "picture": "3840x2160",
                                                              "outputs": {"out/film.mp4": {"digest": DIGEST}}, "path": OUTSIDE}},
                       # (What stands beside a reference, where an earlier reading looked for it, is not read.)
                       "film-small": {"tier": "probe", "audio_units": 44, "picture": "64x32",
                                      "reference": {"frames": 96, "audio_units": None, "picture": OUTSIDE, "digest": DIGEST}},
                       "No Such Command": {"reference": {"frames": 1}}, "other": DIGEST},
          "jitter": {"renders": 3, "frames": 96, "frames_differing": 4, "audio_units": 173, "audio_units_differing": 0,
                     "largest_block_mean": 0.8, "largest_pixel_step": 3, "largest_sound_rms": 0.0, "largest_sound_peak": 0,
                     "frames_outside": 2, "worst": {"frame": 7}, "reference": DIGEST, "Bad Name": 1, "negative": -1},
          "node": {"cpu_flags_sha256": DIGEST}, "tools": {"ffmpeg": "4.4.2"}}
# What a film is held to, as a freeze seals it under ``acceptance`` of the contract and a delivery says it again
# (product_contract.seal_acceptance): exact that was asked, a visual acceptance that is used, and one that is not.
ASKED_EXACT = {"asked": "exact", "mode": "exact", "bounds": None, "at": None, "why": None}
SEEN = {"asked": "visual", "mode": "visual", "bounds": 1, "at": "pictures", "why": None}
UNUSED = {"asked": "visual", "mode": "exact", "bounds": None, "at": None, "why": "no_trace"}
# What a pass within the bounds used of them, as a delivery writes it (of each figure the reading that used the
# largest share of its bound, that bound and the share), and as a page is given it: each figure with what it is.
USED = {"bounds": 1, "commands": 1, "share": 0.4, "worst": "mean_block",
        "figures": {"largest_block": {"reading": 3, "bound": 12, "share": 0.25}, "mean_block": {"reading": 0.8, "bound": 2, "share": 0.4},
                    "mean_pixel": {"reading": 0.5, "bound": 2, "share": 0.25}, "far_pixels": {"reading": 0, "bound": 1.5, "share": 0},
                    "flicker": {"reading": 1, "bound": 8, "share": 0.125}}}
STATED = {**USED, "figures": {name: {"what": what, **USED["figures"][name]} for name, what in product_result.VISUAL}}
# The stage each of a product job's own tools is registered with (DESIGN section 5), and the actor its effects give it.
TOOL_STAGES = {"capture_product_reference": "freeze", "start_from_original": "rewrite", "check_product_segments": "verify",
               "compare_product": "verify", "locate_product_difference": "verify", "revert_product_changes": "rewrite",
               "collect_product_coverage": "rewrite", "merge_identical_files": "rewrite",
               "find_repeated_passages": "rewrite", "settle_repeated_passages": "rewrite"}
PRODUCT_TITLES = ["Find the product", "The product contract", "Freeze the print", "Reduce step by step", "Check the print", "Deliver"]
ORDINARY_TITLES = ["Discover", "Select scope", "Freeze contract", "Rewrite", "Verify & repair", "Deliver"]


@contextlib.contextmanager
def product_job():
    """What other modules bring to a product job, where this tree does not have it yet: its six tools in the
    registry (a stand-in for each one that is missing, with the stage the design names), and the answers of
    job_tools.ledger.enabled and job_tools.layering for the strategy ``product``. Nothing is replaced that is
    there, and everything is put back."""
    job_tools.tools()  # every tool module is registered
    missing = [name for name in TOOL_STAGES if name not in job_tools.TOOLS]
    for name in missing:
        job_tools.tool(name, TOOL_STAGES[name], "A stand-in for a product job's tool.",
                       effects="execute_checks" if name in ("capture_product_reference", "compare_product", "check_product_segments") else (),
                       neutral=name == "locate_product_difference")(lambda ctx, **params: {})
    named = lambda config: job_tools.strategy_of(config or {}) in ("controller", "product")
    with contextlib.ExitStack() as stack:
        if not ledger.enabled(CONFIG):
            stack.enter_context(mock.patch.object(ledger, "enabled", named))
        if job_tools.layering(CONFIG) is None:
            real = job_tools.layering
            stack.enter_context(mock.patch.object(job_tools, "layering", lambda config: (
                job_tools.parallel_mode(config) or dict(job_tools.LAYERS)) if job_tools.strategy_of(config or {}) == "product" else real(config)))
        run_flow._CATALOG = None
        try:
            yield
        finally:
            for name in missing:
                job_tools.TOOLS.pop(name, None)
            run_flow._CATALOG = None


def call(seq, tool, outcome="done", **extra):
    """A call of the product strategy's as the journal keeps it once it ended."""
    return op(seq, tool, outcome, caller="strategy:product", **extra)


def compared(tier, candidate, outcome, commands, match="tolerance"):
    """What compare_product returns, with what a result must never bring to a page beside it."""
    return {"kind": "product", "tier": tier, "candidate": candidate, "match": match, "outcome": outcome, "digest": DIGEST,
            "commands": [{"id": name, "tier": tier, "status": status, "bytes_equal": equal, "seconds": 3.5, "fingerprint": DIGEST,
                          "argv": ["./render.sh", SECRET_ARG], "env": {"SECRET_NAME": SECRET_ENV}, "output": OUTSIDE,
                          "difference": {"segments": ["seg-1"], "reference": DIGEST}} for name, status, equal in commands]}


def hidden_row(number, status, **extra):
    """The row of a hidden command (a value the job drew at its freeze) as a comparison or a delivery writes it."""
    return {"id": "hidden-%d" % number, "tier": "hidden", "status": status, "bytes_equal": status == "identical", "seconds": 12.5, **extra}


def saved(identifier):
    return [{"id": identifier, "kind": "candidate", "sha256": "0" * 64}]


# (An author that reduces a unit is called with the tools' role ``implement``: a product job has no role of its own.)
# A product job that froze its reference, started from the original, reduced three units in one group, found a
# segment that differs, repaired and put a file back, compared again, and is rendering the full comparison a second time.
LINES = [
    session(1),
    call(2, "create_workspace", "created"),
    call(3, "capture_product_reference", result={"match": "tolerance", "renders": 3, "digest": DIGEST, "references": {"film": [DIGEST]}}),
    call(4, "seal_contract"),
    call(5, "start_from_original", result={"files": 12, "candidate_id": "candidate-1"}, artifacts=saved("candidate-1")),
    call(6, "compare_product", "identical", candidate="candidate-1", params={"tier": "probe"},
         result=compared("probe", "candidate-1", "identical", [("film-small", "identical", True)])),
    call(7, "run_parallel_agents", params={"group": "split", "requests": [
        {"role": "implement", "scope": "unit-scene-a", "instructions": SECRET_ARG}, {"role": "implement", "capabilities": ["unit-scene-b"]},
        {"role": "implement", "unit": "unit-shared-1"}]},
         result={"group": "split", "role": "implement", "candidate_id": "candidate-2", "requests": [
             {"request": 1, "status": "completed", "changes": {"added": 0, "modified": 2, "removed": 1}},
             {"request": 2, "status": "completed", "changes": {"added": 0, "modified": 0, "removed": 0}},
             {"request": 3, "status": "completed"}]}),
    call(8, "check_product_segments", "different", candidate="candidate-2", params={"units": ["unit-scene-a"]},
         result={"segments": ["seg-0", "seg-1"], "different": ["seg-1"], "digest": DIGEST}),
    call(9, "locate_product_difference", candidate="candidate-2",
         result={"segments": ["seg-1"], "steps": [4], "files": ["scene_a/main.c"], "units": ["unit-scene-a"]}),
    call(10, "run_agent", "completed", params={"role": "repair", "unit": "unit-scene-a"}, result={"changes": {"modified": 1}}),
    call(11, "revert_product_changes", candidate="candidate-2", params={"files": ["scene_a/main.c"]},
         result={"candidate_id": "candidate-3"}, artifacts=saved("candidate-3")),
    call(12, "compare_product", "within_tolerance", candidate="candidate-3", params={"tier": "probe"},
         result=compared("probe", "candidate-3", "within_tolerance", [("film-small", "within_tolerance", False)])),
    call(13, "compare_product", "different", candidate="candidate-3", params={"tier": "full", "commands": ["film"]},
         result=compared("full", "candidate-3", "different", [("film", "different", False)])),
    start(14, "compare_product", caller="strategy:product", tier="full"),
]
# What the delivery of such a job says (job_tools.deliver: INTERFACE), with what it must never bring beside it.
DELIVERED = {
    "kind": "video", "match": "tolerance", "digest": DIGEST,
    "commands": [{"id": "film-small", "tier": "probe", "status": "within_tolerance", "bytes_equal": False, "frames": 96, "audio_units": 173,
                  "seconds": 3.5, "picture": "384x192", "outputs": 1, "argv": [SECRET_ARG], "reference": DIGEST},
                 {"id": "film", "tier": "full", "status": "identical", "bytes_equal": True, "frames": 96, "audio_units": None,
                  "seconds": 41.2, "picture": OUTSIDE, "outputs": 1}],
    "original_jitter": {"renders": 3, "frames": 96, "frames_differing": 4, "largest_block_mean": 0.8, "largest_pixel_step": 3,
                        "audio_units_differing": 0, "digest": DIGEST},
    "candidate_difference": None,
    # What the pass within tolerance was held to: both sides' largest figure of each measure, and what a record must
    # never bring beside them.
    "tolerance": {"factor": 1.5, "commands": 1, "digest": DIGEST, "reference": OUTSIDE,
                  "original": {"mean": 0.31, "step": 2, "rms": 0.004, "peak": 0.02, "sha256": DIGEST, "path": OUTSIDE},
                  "candidate": {"mean": 0.44, "step": 5, "rms": 0.003, "peak": 0.02, "argv": [SECRET_ARG], "media": OUTSIDE}},
    "units": [{"id": "unit-scene-a", "original_tokens": 1200, "tokens": 800, "state": "reduced", "reverted_files": 1, "files": [OUTSIDE]},
              {"id": "unit-scene-b", "original_tokens": 500, "tokens": 500, "state": "unchanged", "reverted_files": 0},
              {"id": "unit-driver", "original_tokens": None, "tokens": None, "state": "made up", "reverted_files": None}],
    "size": {"original_tokens": 20000, "need_tokens": 9000, "delivered_tokens": None, "new_files": 2, "new_tokens": 310, "path": OUTSIDE},
    "not_held": ["Nothing but the declared commands was compared.", "The reference is " + DIGEST + ".",
                 "The media is kept at " + OUTSIDE + ".", "x" * 900],
    "left_out": {"files": 12, "by_directory": {"tools": 5, "backend/old": 7, OUTSIDE: 3, "../up": 1}},
}


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value if isinstance(value, str) else json.dumps(value))


def job_directory(base, config=CONFIG, lines=LINES, units=UNITS, sealed=SEALED, segments=("seg-0", "seg-1", "seg-2")):
    """A job directory as a product job leaves it: its configuration, its journal and the records of its product."""
    directory = Path(base) / "job"
    write(directory / "config.json", config)
    write(directory / JOURNAL, "".join(json.dumps(line) + "\n" for line in lines))
    if units is not None:
        write(directory / "product" / "units.json", units)
    if sealed is not None:
        write(directory / "product" / "contract.json", sealed)
    if segments is not None:
        write(directory / "product" / "segments.json", [{"id": name, "digest": DIGEST, "path": "out/" + name + ".mp4"} for name in segments])
    write(directory / "product" / "reference" / "film" / "1" / "fingerprint.json", {"digest": DIGEST})
    return directory


def product_view(directory, config=CONFIG, result=None):
    return rd._product_view(directory, config, job_tools.read_journal(directory), result)


class TableTests(unittest.TestCase):
    """What a product job adds to the tables every run's page is drawn from."""

    def test_each_phase_of_a_product_job_has_its_stage(self):
        self.assertEqual({phase: rd.PHASE_STAGE.get(phase) for phase in (
            "product_reference", "product_start", "product_segments", "product_compare", "product_locate")},
            {"product_reference": "freeze", "product_start": "rewrite", "product_segments": "verify", "product_compare": "verify",
             "product_locate": "verify"})
        # A product job journals each call as it starts (it keeps a controller job's records): no phase of it
        # stands for a tool that runs, which only a fixed job's phases do.
        self.assertFalse({phase for phase in run_flow.PHASE_TOOLS if phase.startswith("product_")})
        # Once the modules that register its tools are part of the package, every phase they announce is known.
        for module in sorted(set(run_flow.PRODUCT_TOOLS.values())):
            path = ROOT / "nanolize" / "job_tools" / (module + ".py")
            for phase in set(re.findall(r'_event\([^,]+, "([a-z_]+)"', path.read_text())) if path.is_file() else ():
                self.assertIn(phase, rd.PHASE_STAGE, module)

    def test_each_tool_of_a_product_job_has_a_title_no_other_tool_has(self):
        self.assertEqual(set(run_flow.PRODUCT_TOOLS), set(TOOL_STAGES))
        titles = [run_flow.TOOL_TITLES[name] for name in TOOL_STAGES]
        self.assertEqual(len(set(run_flow.TOOL_TITLES.values())), len(run_flow.TOOL_TITLES), "two tools the page could not tell apart")
        for title in titles:
            self.assertRegex(title, r"^[A-Z][A-Za-z' ]{3,39}$")
        for script in ("run-flow.js", "trajectory.js"):  # each page that names a tool says it in Chinese too
            text = (ASSETS / script).read_text(encoding="utf-8")
            for title in titles:
                self.assertIn(json.dumps(title) + ": ", text, script)
        # A tool that is registered is placed where its registration says, which is where the design puts it.
        with product_job():
            catalog = run_flow.catalog(rd.STAGES)
            self.assertEqual({name: catalog["tools"][name]["stage"] for name in TOOL_STAGES}, TOOL_STAGES)
            self.assertEqual({name: catalog["tools"][name]["title"] for name in TOOL_STAGES},
                             {name: run_flow.TOOL_TITLES[name] for name in TOOL_STAGES})
        for outcome, tone in (("identical", "good"), ("within_tolerance", "good"), ("within_bounds", "good"), ("different", "bad"),
                              ("not_built", "bad")):
            self.assertEqual(run_flow.tone(outcome), tone)

    def test_a_product_run_has_the_same_six_stages_under_its_own_names(self):
        # The stages of every other run are what they were, to the character.
        self.assertEqual([stage["title"] for stage in rd.STAGES], ORDINARY_TITLES)
        self.assertEqual([sorted(stage) for stage in rd.STAGES], [["id", "role", "title"]] * 6)
        self.assertEqual(run_flow.STAGE_DOES["scope"], "The owner chooses what the rewrite keeps")
        # A product run's: the same ids, order and roles; its own titles and its own line of what each is for.
        self.assertEqual([(stage["id"], stage["role"]) for stage in rd.PRODUCT_STAGES], [(stage["id"], stage["role"]) for stage in rd.STAGES])
        self.assertEqual([stage["title"] for stage in rd.PRODUCT_STAGES], PRODUCT_TITLES)
        self.assertEqual(set(run_flow.PRODUCT_STAGE_DOES), set(rd.STAGE_IDS))
        self.assertEqual([stage["does"] for stage in rd.PRODUCT_STAGES], [run_flow.PRODUCT_STAGE_DOES[name] for name in rd.STAGE_IDS])
        self.assertTrue(all(0 < len(line) <= 60 for line in run_flow.PRODUCT_STAGE_DOES.values()))
        self.assertNotIn("select", " ".join(run_flow.PRODUCT_STAGE_DOES.values()).lower())
        # The delivery's line claims nothing of the candidate: on its owner's word a job hands over one that differs.
        self.assertEqual(run_flow.PRODUCT_STAGE_DOES["deliver"], "The candidate is handed over with how its renders compared")
        # The page keeps their translations: the titles in the run page's table, the lines in the flow's.
        page, flow = ((ASSETS / name).read_text(encoding="utf-8") for name in ("run-dashboard.js", "run-flow.js"))
        for stage in rd.PRODUCT_STAGES:
            self.assertIn(json.dumps(stage["title"]) + ": ", page)
            self.assertIn(json.dumps(stage["does"]) + ": ", flow)

    def test_the_stage_model_titles_a_product_run_and_no_other(self):
        view = {"stages": {"discover": {"status": "done"}, "scope": {"status": "done"}}, "review": None, "job": None}
        self.assertIs(rd.stage_model(view)["stages"], rd.STAGES)
        self.assertIs(rd.stage_model({**view, "product": None})["stages"], rd.STAGES)
        model = rd.stage_model({**view, "product": {"kind": "video"}})
        self.assertEqual([stage["title"] for stage in model["stages"]], PRODUCT_TITLES)
        self.assertEqual(model["states"], rd.stage_model(view)["states"])
        # The terminal's bar prints the model's titles.
        bar = run_watch.stage_bar(model["states"], run_watch.Style(False), model["stages"])
        self.assertIn("01 Find the product ✓", bar)
        self.assertIn("02 The product contract", bar)
        self.assertIn("02 Select scope", run_watch.stage_bar(model["states"], run_watch.Style(False)))


class FlowTests(unittest.TestCase):
    """The flow of a product job: its calls in their stages, chosen by its own order, with no controller."""

    def flow(self, lines=LINES, config=CONFIG, record=None, **options):
        record = record or job("running", ("queued", "preparing", "product_reference", "product_start", "product_compare"))
        shown = flow_view(record, **options)
        shown["product"] = {"kind": "video", "held": False}
        shown["model"] = rd.stage_model(shown)
        return run_flow.build(shown, lines, config)

    def test_the_calls_of_a_product_job_stand_in_their_stages_and_its_order_chose_them(self):
        with product_job():
            flow = self.flow()
        steps = [step for step in flow["steps"] if step["kind"] == "tool"]
        self.assertEqual(flow["strategy"], "product")
        self.assertEqual([(step["tool"], step["stage"]) for step in steps][:5], [
            ("create_workspace", "freeze"), ("capture_product_reference", "freeze"), ("seal_contract", "freeze"),
            ("start_from_original", "rewrite"), ("compare_product", "verify")])
        self.assertEqual({step["by"] for step in steps}, {"policy"})
        self.assertFalse([step for step in flow["steps"] if step["kind"] == "round"], "a product job has no controller round")
        # The comparison that still runs is the step the job is at; nothing is read from the phase.
        running = steps[-1]
        self.assertEqual((running["tool"], running["state"], running.get("inferred"), flow["focus"]["what"], flow["focus"]["stage"]),
                         ("compare_product", "active", None, "compare_product", "verify"))
        # What each of its own calls was about, as counts, ids and enums.
        detail = {step["id"]: step["detail"] for step in steps if step.get("id")}
        self.assertEqual(detail["op-6"], {"tier": "probe", "match": "tolerance", "commands": 1, "statuses": {"identical": 1}})
        self.assertEqual((detail["op-13"]["tier"], detail["op-13"]["statuses"]), ("full", {"different": 1}))
        self.assertEqual({key: detail["op-8"][key] for key in ("units", "segments", "different")}, {"units": 1, "segments": 2, "different": 1})
        self.assertEqual({key: detail["op-9"][key] for key in ("segments", "steps", "files", "units")},
                         {"segments": 1, "steps": 1, "files": 1, "units": 1})
        self.assertEqual(detail["op-11"]["files"], 1)
        # The group of reducing authors says what a controller job's group says (its sessions), though no agent chose it.
        self.assertEqual(detail["op-7"]["sessions"], {"started": 3, "completed": 3, "failed": {}})
        self.assertEqual([step["tone"] for step in steps if step["tool"] == "compare_product"], ["good", "good", "bad", "neutral"])
        # The lanes: no controller in this run; its own order decides and waits while the comparison runs.
        lanes = {lane["actor"]: lane["state"] for lane in flow["lanes"]}
        self.assertEqual((lanes["controller"], lanes["policy"], lanes["verifier"]), ("off", "waiting", "active"))
        for word in PRIVATE:
            self.assertNotIn(word, json.dumps(flow))

    def test_a_phase_of_a_product_job_stands_for_no_tool(self):
        # A fixed job's phase says what runs, since its journal names a tool only once it ended. A product job's
        # journal has a line for every call as it starts: between two calls nothing runs, whatever its phase says.
        # (Its author calls announce the phase of every job's author call, which in a fixed job stands for one that runs.)
        ended = [line for line in LINES if line["kind"] != "start"]
        with product_job():
            flow = self.flow(ended, record=job("running", ("queued", "refactoring")))
            self.assertFalse([step for step in flow["steps"] if step.get("inferred")])
            self.assertEqual((flow["focus"]["actor"], flow["focus"]["what"]), ("worker", "refactoring"))
            fixed = run_flow.build(flow_view(job("running", ("queued", "refactoring"))), [session(1)], FIXED)
        self.assertEqual([(step["tool"], step.get("inferred")) for step in fixed["steps"] if step["kind"] == "tool"],
                         [("run_agent", True)])

    def test_its_milestones_are_the_products_and_its_budgets_say_its_groups(self):
        with product_job():
            flow = self.flow()
            self.assertEqual([(item["id"], item["title"]) for item in flow["milestones"]], [
                ("mapped", "Product found"), ("submitted", "Contract submitted"), ("sealed", "Reference frozen"),
                ("candidate", "First candidate"), ("accepted", "Renders the same"), ("delivered", "Delivered")])
            self.assertFalse(flow["milestones"][4]["reached"])
            shown = flow_view(job("succeeded", ("queued", "completed")))
            shown["product"] = {"held": True}
            held = run_flow.build(shown, LINES[:-1], CONFIG)
            self.assertEqual([item["reached"] for item in held["milestones"]][4:], [True, True])
            # A controller's context says what is left of its budgets; a product job has none, and its page says
            # of its groups of authors what a controller job's says (four at a time, eight with the parallel mode).
            self.assertNotIn("left", flow["budgets"]["author_calls"])
            self.assertNotIn("optimizations", flow["budgets"])
            self.assertEqual(flow["budgets"]["layers"], {"max_agents": 4, "groups": 1})
            parallel = {**CONFIG, "strategy": {"name": "product", "parallel": {"enabled": True, "max_agents": 8, "speculation": 0, "widen": False}}}
            self.assertEqual({key: self.flow(config=parallel)["budgets"]["parallel"][key] for key in ("max_agents", "groups")},
                             {"max_agents": 8, "groups": 1})
        # An ordinary run's milestones are what they were.
        ordinary = run_flow.build(flow_view(job()), [session(1)], CONTROLLER)
        self.assertEqual([item["title"] for item in ordinary["milestones"]], [
            "Repository mapped", "Scope submitted", "Contract sealed", "First candidate", "Behavior accepted", "Delivered"])

    def test_the_catalog_keeps_the_names_of_an_ordinary_run_whatever_run_is_shown_first(self):
        # The catalog is made once for a process, from the first stage list it is given: a product run shown
        # first must not leave its titles there for the run shown next.
        with product_job():
            run_flow._CATALOG = None
            shown = flow_view(None)
            shown["product"] = {"kind": "video"}
            shown["model"] = rd.stage_model(shown)
            self.assertEqual([stage["title"] for stage in shown["model"]["stages"]], PRODUCT_TITLES)
            run_flow.build(shown, [], {})
            self.assertEqual([stage["title"] for stage in run_flow.catalog()["stages"]][:6], ORDINARY_TITLES)
            self.assertEqual(run_flow.catalog()["stages"][1]["does"], run_flow.STAGE_DOES["scope"])

    def test_the_host_agents_steps_of_a_product_run_keep_their_own_names_and_skipped_ones_fail_nothing(self):
        # The product skill reports stage 01 under five of the nine fixed ids, each with a label of its own, and
        # the other four as skipped (the entry package's interface).
        rows = [{"id": "env", "label": "Input branch", "status": "done"}, {"id": "evidence", "label": "Render commands", "status": "done"},
                {"id": "graph", "status": "skipped"}, {"id": "manifest", "label": "Product contract", "status": "done"},
                {"id": "knowledge", "status": "skipped"}, {"id": "bind", "status": "skipped"},
                {"id": "plan", "label": "Trial render, need set and units", "status": "done"}, {"id": "audit", "status": "skipped"},
                {"id": "doctor", "label": "Runners and where the commands run", "status": "done"}]
        shown = flow_view(None, steps=rows, review=False)
        shown["product"] = {"kind": "video"}
        shown["model"] = rd.stage_model(shown)
        flow = run_flow.build(shown, [], {})
        steps = flow["steps"]
        self.assertEqual([(step["name"], step["state"], step["tone"]) for step in steps if step["state"] == "skipped"],
                         [(name, "skipped", "neutral") for name in ("graph", "knowledge", "bind", "audit")])
        self.assertEqual([step["label"] for step in steps if step.get("named")], [
            "Input branch", "Render commands", "Product contract", "Trial render, need set and units", "Runners and where the commands run"])
        self.assertFalse([step for step in steps if step["tone"] == "bad" or step["state"] == "failed"])
        self.assertEqual((flow["visits"][0]["stage"], flow["visits"][0]["state"]), ("discover", "done"))
        self.assertEqual(shown["model"]["states"][0], "done")
        # Without the product the same rows are an ordinary run's, named by the fixed steps.
        plain = run_flow.build(flow_view(None, steps=rows, review=False), [], {})
        self.assertFalse([step for step in plain["steps"] if "named" in step or "product" in step])
        # The submission of a product run is of its contract.
        with_review = flow_view(None)
        with_review["product"] = {"kind": "video"}
        self.assertTrue(next(step for step in run_flow.host_steps(with_review, [], {}) if step.get("name") == "submit")["product"])
        self.assertNotIn("product", next(step for step in run_flow.host_steps(flow_view(None), [], {}) if step.get("name") == "submit"))


class ProductViewTests(unittest.TestCase):
    """What the page is given of a product job beside its flow (run_dashboard._product_view)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        rd._CACHE.clear()

    def test_the_card_reports_where_the_file_count_came_from(self):
        for origin in ("tracked", "trace", DIGEST, None):
            seal = {**SEALED, "need_from": origin}
            card = product_view(job_directory(self.base / str(origin), sealed=seal))["contract"]
            self.assertEqual(card["need_from"], origin if origin in ("tracked", "trace") else None)

    def test_the_contract_card_names_the_commands_and_what_the_seal_decided(self):
        card = product_view(job_directory(self.base))["contract"]
        declared = [
            {"id": "film-small", "tier": "probe", "outputs": ["out/film-384.mp4"], "cpus": 8, "gpus": 0, "timeout": 900},
            # Only what lies below the tree is an output a page shows; a command that names no processors has none.
            {"id": "film", "tier": "full", "outputs": ["out/film.mp4"], "cpus": None, "gpus": 1, "timeout": 3600}]
        # Of each command's reference the sealed contract gives the frames, the audio units and the picture's size.
        self.assertEqual(card["commands"], [{**declared[0], "frames": 96, "audio_units": None, "picture": None},
                                            {**declared[1], "frames": 2880, "audio_units": 5184, "picture": "3840x2160"}])
        self.assertEqual({key: card[key] for key in ("build_steps", "build_network", "match", "trace", "need_files", "sealed")},
                         {"build_steps": 1, "build_network": 1, "match": "tolerance", "trace": "strace", "need_files": 3, "sealed": True})
        # What the original's own renders differ by: the numbers of the sealed contract under the names a result
        # writes (the picture's and the sound's), and nothing under another name.
        self.assertEqual(card["jitter"], {"renders": 3, "frames": 96, "frames_differing": 4, "audio_units": 173,
                                          "audio_units_differing": 0, "largest_block_mean": 0.8, "largest_pixel_step": 3,
                                          "largest_sound_rms": 0.0, "largest_sound_peak": 0})
        # The three numbers of a reference are read where the freeze writes them, in the command's reference: a
        # contract that holds them beside it (a shape nothing writes) shows none.
        flat = {**SEALED, "commands": {"film": {"reference": [DIGEST, DIGEST], "frames": 2880, "audio_units": 5184, "picture": "3840x2160"},
                                       "film-small": {"frames": 96}}}
        self.assertEqual([[command[key] for key in ("frames", "audio_units", "picture")]
                          for command in product_view(job_directory(self.base / "flat", sealed=flat))["contract"]["commands"]],
                         [[None, None, None], [None, None, None]])
        rd._CACHE.clear()
        # How many hidden commands the job drew, once it is sealed: a count, and nothing of a hidden command.
        self.assertEqual(card["hidden"], 0)
        drawn = {**SEALED, "hidden": {"samples": 2, "commitment": DIGEST, "secret": SECRET_ENV, "commands": {
            "hidden-2": {"reference": [DIGEST], "argv": ["./render.sh", SECRET_ARG, "640"], "outputs": [OUTSIDE], "picture": "640x360"},
            "hidden-1": {"reference": [DIGEST]}, "Not An Id": {}, "../up": {}}}}
        with_hidden = product_view(job_directory(self.base / "drawn", sealed=drawn))["contract"]
        self.assertEqual((with_hidden["hidden"], len(with_hidden["commands"])), (2, 2))
        for word in (*PRIVATE, "640"):
            self.assertNotIn(word, json.dumps(with_hidden), word)
        self.assertEqual(rd._product_sealed(self.base / "drawn" / "job" / "product" / "contract.json")["hidden"], ["hidden-1", "hidden-2"])
        # (A contract that lists them is read the same; one that says something else of them has none.)
        for listed, count in ((["hidden-1", "hidden-2", "hidden-1"], 2), ("hidden-1", 0), ({"Not An Id": 3}, 0), (None, 0)):
            rd._CACHE.clear()
            odd = job_directory(self.base / ("listed-%s" % count) / str(type(listed).__name__), sealed={**SEALED, "hidden": {"commands": listed}})
            self.assertEqual(product_view(odd)["contract"]["hidden"], count, listed)
        # Before the reference is frozen the card says the commands, and neither how renders are compared nor a trace.
        early = product_view(job_directory(self.base / "early", sealed=None))["contract"]
        unknown = {"frames": None, "audio_units": None, "picture": None}
        self.assertEqual((early["commands"], early["match"], early["trace"], early["jitter"], early["sealed"]),
                         ([{**command, **unknown} for command in declared], None, None, None, False))
        self.assertIsNone(early["hidden"], "how many were drawn is known once the reference is frozen")
        # A value of the sealed contract that is none of its own is not shown as one.
        odd = product_view(job_directory(self.base / "odd", sealed={"match": DIGEST, "trace": "ptrace", "need": 7, "commands": [DIGEST],
                                                                    "jitter": [1, 2]}))["contract"]
        self.assertEqual((odd["match"], odd["trace"], odd["need_files"], odd["jitter"], odd["commands"][0]["frames"]), (None, None, None, None, None))

    def test_the_card_is_made_of_the_block_as_the_manifest_normalizes_it(self):
        from nanolize import product_contract
        block = product_contract.normalize({
            "kind": "video", "env": {"MODE": SECRET_ENV}, "build": [{"argv": ["make", SECRET_ARG], "network": True}, {"argv": ["true"]}],
            "commands": [{"id": "film-small", "tier": "probe", "argv": ["./render.sh", SECRET_ARG], "outputs": ["out/film-384.mp4"], "cpus": 8},
                         {"id": "film", "argv": ["./render.sh"], "outputs": ["out/film.mp4"], "gpus": 1, "timeout": 3600}]})
        config = {"strategy": product_contract.strategy(), product_contract.FIELD: block}
        # A product job is told by its configuration, as the contract's own module tells it.
        self.assertEqual([run_flow.product(value) for value in (config, {"strategy": {"name": "controller"}}, {"product": "video"}, None)],
                         [True, False, False, False])
        card = product_view(job_directory(self.base, config, sealed=None), config)["contract"]
        unknown = {"frames": None, "audio_units": None, "picture": None}
        # A command keeps its processors only where the manifest names them: the card has none to show for the other.
        self.assertEqual(card["commands"], [
            {"id": "film-small", "tier": "probe", "outputs": ["out/film-384.mp4"], "cpus": 8, "gpus": 0, "timeout": 600, **unknown},
            {"id": "film", "tier": "full", "outputs": ["out/film.mp4"], "cpus": None, "gpus": 1, "timeout": 3600, **unknown}])
        self.assertEqual((card["build_steps"], card["build_network"]), (2, 1))
        for word in PRIVATE:
            self.assertNotIn(word, json.dumps(card), word)

    def test_each_unit_is_in_the_state_the_journal_tells(self):
        view = product_view(job_directory(self.base))
        units = {unit["id"]: unit for unit in view["units"]}
        self.assertEqual([unit["id"] for unit in view["units"]], [unit["id"] for unit in UNITS])
        self.assertEqual({key: units["unit-scene-a"][key] for key in ("label", "files", "depends_on", "state", "author_calls", "reverted_files")},
                         {"label": "Scene A", "files": 2, "depends_on": ["unit-shared-1"], "state": "reduced", "author_calls": 2,
                          "reverted_files": 1})
        # An author that changed no file left its unit unchanged; one whose call does not say is not said to have reduced it.
        self.assertEqual([units[name]["state"] for name in ("unit-scene-b", "unit-shared-1", "unit-driver")],
                         ["unchanged", "authored", "pending"])
        self.assertEqual({unit["running"] for unit in view["units"]}, {False})
        self.assertEqual(set(units["unit-driver"]), {"id", "label", "files", "depends_on", "state", "author_calls", "running", "reverted_files"})
        # A call that runs for a unit, a revert of a whole unit, and one that put back every file a unit holds.
        # (What was put back is what the call's result names, where it names it: asked for one file, it put back two.)
        more = [*LINES[:-1], call(14, "revert_product_changes", params={"unit": "unit-scene-b"}),
                call(15, "revert_product_changes", params={"files": ["scene_a/util.c"]}, result={"files": ["scene_a/util.c", "common/draw.h"]}),
                start(16, "run_agent", caller="strategy:product", role="implement", unit="unit-driver")]
        units = {unit["id"]: unit for unit in product_view(job_directory(self.base / "more", lines=more))["units"]}
        self.assertEqual({name: (unit["state"], unit["reverted_files"], unit["running"]) for name, unit in units.items()}, {
            "unit-scene-a": ("reverted", 2, False), "unit-scene-b": ("reverted", 1, False), "unit-shared-1": ("reverted", 1, False),
            "unit-driver": ("pending", 0, True)})
        # A call that was refused or never ran changes nothing, and neither does an author that failed.
        refused = [*LINES[:5], call(6, "run_agent", "failed", params={"role": "implement", "unit": "unit-scene-a"}),
                   call(7, "run_agent", "completed", status="blocked", params={"role": "implement", "unit": "unit-scene-b"}),
                   call(8, "revert_product_changes", status="blocked", params={"unit": "unit-shared-1"})]
        self.assertEqual({unit["state"] for unit in product_view(job_directory(self.base / "refused", lines=refused))["units"]}, {"pending"})
        # A call for a group of repeated passages is for files of several units and is no unit's own: it counts for
        # none of them, alone and as a request of a parallel group, while it runs and once it ended.
        changed = {"status": "completed", "changes": {"added": 1, "modified": 2, "removed": 0}}
        group = {"role": "implement", "passages": "passages-1", "capabilities": ["unit-scene-a", "unit-scene-b"]}
        shared = [*LINES[:5], call(6, "run_agent", "completed", params=group, result=changed),
                  call(7, "run_parallel_agents", params={"group": "split", "requests": [
                      {**group, "passages": "passages-2"}, {**group, "passages": "passages-3"}]},
                       result={"requests": [{"request": 1, **changed}, {"request": 2, **changed}]}),
                  start(8, "run_agent", caller="strategy:product", **group)]
        units = product_view(job_directory(self.base / "shared", lines=shared))["units"]
        self.assertEqual({(unit["state"], unit["author_calls"], unit["running"]) for unit in units}, {("pending", 0, False)})
        # And a group's change that is laid alone or put back is no unit's change put back: its files are several units'.
        back = [*shared[:-1], call(8, "revert_product_changes", params={"unit": "passages-1", "files": ["scene_a/main.c", "scene_a/util.c"]},
                                   result={"unit": "passages-1", "files": ["scene_a/main.c", "scene_a/util.c"]})]
        units = product_view(job_directory(self.base / "back", lines=back))["units"]
        self.assertEqual({(unit["state"], unit["reverted_files"]) for unit in units}, {("pending", 0)})
        # Once the job delivered, a unit's state and tokens are the delivery's.
        said = rd._product_result(DELIVERED)
        units = {unit["id"]: unit for unit in product_view(job_directory(self.base / "ended"), result=said)["units"]}
        self.assertEqual((units["unit-scene-a"]["original_tokens"], units["unit-scene-a"]["tokens"], units["unit-scene-a"]["state"]),
                         (1200, 800, "reduced"))
        self.assertEqual((units["unit-driver"]["state"], units["unit-driver"]["tokens"]), ("pending", None),
                         "a state the delivery does not have is not taken from it")
        self.assertNotIn("tokens", units["unit-shared-1"])

    def test_the_comparisons_the_last_good_candidate_and_the_segment_checks(self):
        view = product_view(job_directory(self.base))
        rows = view["comparisons"]
        self.assertEqual([(row["id"], row["tier"], row["candidate"], row["status"], row["outcome"]) for row in rows], [
            ("op-6", "probe", "candidate-1", "ok", "identical"), ("op-12", "probe", "candidate-3", "ok", "within_tolerance"),
            ("op-13", "full", "candidate-3", "ok", "different"), ("op-14", "full", None, "running", None)])
        self.assertEqual(rows[2]["commands"], [{"id": "film", "tier": "full", "status": "different", "bytes_equal": False, "seconds": 3.5}])
        self.assertEqual((rows[0]["match"], rows[0]["seconds"], view["comparisons_total"]), ("tolerance", 1.5, 4))
        # A candidate is good only where the newest row of every command compared on it held: candidate-3's probe is
        # within tolerance and its full comparison differs, so it is not good, and the last good one is candidate-1.
        self.assertEqual((view["last_good"], view["held"]), ("candidate-1", False))
        self.assertEqual(view["differing"], {"candidate-3": {"tier": "full", "outcome": "different"}})
        # Whatever the order of the comparisons: a probe that is identical AFTER a full comparison that differs does
        # not make the candidate good either, and its row still names the comparison that did not hold.
        late = [*LINES[:-1], call(14, "compare_product", "identical", candidate="candidate-3", params={"tier": "probe"},
                                  result=compared("probe", "candidate-3", "identical", [("film-small", "identical", True)]))]
        after = product_view(job_directory(self.base / "late", lines=late))
        self.assertEqual((after["last_good"], after["differing"]), ("candidate-1", {"candidate-3": {"tier": "full", "outcome": "different"}}))
        # (Of two comparisons of a candidate that did not hold, its row names the newer.)
        twice = [*LINES[:-1], call(14, "compare_product", "different", candidate="candidate-3", params={"tier": "probe"},
                                   result=compared("probe", "candidate-3", "different", [("film-small", "different", False)]))]
        self.assertEqual(product_view(job_directory(self.base / "twice", lines=twice))["differing"],
                         {"candidate-3": {"tier": "probe", "outcome": "different"}})
        # The same command compared again and held: its newest row counts, and the candidate is good.
        again = [*late, call(15, "compare_product", "identical", candidate="candidate-3", params={"tier": "full"},
                             result=compared("full", "candidate-3", "identical", [("film", "identical", True)]))]
        mended = product_view(job_directory(self.base / "again", lines=again))
        self.assertEqual((mended["last_good"], mended["differing"], mended["held"]), ("candidate-3", {}, True))
        # A row that says not_compared compared nothing and leaves the earlier row standing; a comparison that names
        # no command is read by its outcome; one that did not end is no word on a candidate.
        skipped = [*again, call(16, "compare_product", "identical", candidate="candidate-3", params={"tier": "full"},
                                result=compared("full", "candidate-3", "identical", [("film", "not_compared", None)]))]
        self.assertEqual(product_view(job_directory(self.base / "skipped", lines=skipped))["last_good"], "candidate-3")
        bare = [*LINES[:6], call(7, "compare_product", "different", candidate="candidate-2", params={"tier": "full"},
                                 result={"kind": "product", "tier": "full", "candidate": "candidate-2", "match": "tolerance",
                                         "outcome": "different", "commands": []})]
        unnamed = product_view(job_directory(self.base / "bare", lines=bare))
        self.assertEqual((unnamed["last_good"], unnamed["differing"]), ("candidate-1", {"candidate-2": {"tier": "full", "outcome": "different"}}))
        stopped = [*LINES[:6], {**call(7, "compare_product", "identical", candidate="candidate-9", params={"tier": "full"},
                                       result=compared("full", "candidate-9", "identical", [("film", "identical", True)])), "status": "error"}]
        self.assertEqual(product_view(job_directory(self.base / "stopped", lines=stopped))["last_good"], "candidate-1")
        # Only a comparison that ended says something: one that stopped has no outcome on the page, whatever its
        # result holds, and its rows hold nothing of the product; one that never started is no row at all.
        errored = lambda seq, tier, name: {**call(seq, "compare_product", "identical", candidate="candidate-7", params={"tier": tier},
                                                 result=compared(tier, "candidate-7", "identical", [(name, "identical", True)])), "status": "error"}
        broken = product_view(job_directory(self.base / "broken", lines=[*LINES[:6], errored(7, "probe", "film-small"), errored(8, "full", "film"),
                                                                        {**errored(9, "full", "film"), "status": "blocked"}]))
        self.assertEqual([(row["candidate"], row["status"], row["outcome"]) for row in broken["comparisons"]],
                         [("candidate-1", "ok", "identical"), ("candidate-7", "error", None), ("candidate-7", "error", None)])
        self.assertEqual((broken["comparisons_total"], broken["held"], broken["last_good"]), (3, False, "candidate-1"))
        # Each author session that ended is one: the group of three and the repair are four.
        self.assertEqual(view["author_calls"], 4)
        unfinished = [*LINES[:6], call(7, "run_parallel_agents", params={"group": "g", "requests": [{"unit": "unit-scene-a"}] * 4},
                                       result={"requests": [{"request": 1, "status": "completed"}, {"request": 2, "status": "failed"},
                                                            {"request": 3, "status": "completed"}, "x"]}),
                      call(8, "run_agent", "failed", params={"unit": "unit-scene-a"}),
                      {**call(9, "run_agent", "completed", params={"unit": "unit-scene-a"}), "status": "error"}]
        self.assertEqual(product_view(job_directory(self.base / "unfinished", lines=unfinished))["author_calls"], 2)
        self.assertEqual(view["segments"], {"frozen": 3, "checks": 1, "outcomes": {"different": 1}, "running": False})
        self.assertEqual((view["locates"], view["reverts"]), (1, 1))
        self.assertEqual((view["reference"]["status"], view["start"]["candidate"]), ("ok", "candidate-1"))
        # A full comparison that is the reference's makes its candidate the last good one. It does not hold the
        # product by itself: every declared command decides, and the probe was not rendered on that candidate.
        good = [*LINES[:-1], call(14, "compare_product", "identical", candidate="candidate-4", params={"tier": "full"},
                                  result=compared("full", "candidate-4", "identical", [("film", "identical", True)]))]
        held = product_view(job_directory(self.base / "good", lines=good))
        self.assertEqual((held["last_good"], held["held"]), ("candidate-4", False))
        both = [*good, call(15, "compare_product", "identical", candidate="candidate-4", params={"tier": "probe"},
                            result=compared("probe", "candidate-4", "identical", [("film-small", "identical", True)]))]
        self.assertEqual(product_view(job_directory(self.base / "both", lines=both))["held"], True)
        # A comparison that ended within tolerance makes its candidate a good one only in a job that compares within
        # tolerance: under an exact match, or where the comparison names no match, it does not.
        for name, match in (("exact", "exact"), ("unnamed", None)):
            said = compared("probe", "candidate-2", "within_tolerance", [("film-small", "within_tolerance", False)], match)
            lines = [*LINES[:6], call(7, "compare_product", "within_tolerance", candidate="candidate-2", params={"tier": "probe"}, result=said)]
            self.assertEqual(product_view(job_directory(self.base / name, lines=lines))["last_good"], "candidate-1", name)
        # A delivery's own word stands once there is one.
        self.assertTrue(product_view(job_directory(self.base / "said"), result=rd._product_result(DELIVERED))["held"])
        failing = {**DELIVERED, "commands": [{**DELIVERED["commands"][1], "status": "different"}]}
        self.assertFalse(product_view(job_directory(self.base / "failing", lines=both), result=rd._product_result(failing))["held"])
        # A comparison whose result the journal does not hold is read from the observation it saved.
        observed = compared("full", "candidate-5", "identical", [("film", "identical", True)])
        directory = job_directory(self.base / "saved", lines=[*LINES[:5], call(
            6, "compare_product", "identical", candidate="candidate-5", result={"stored": "product-1"},
            artifacts=[{"id": "product-1", "kind": "product", "sha256": "0" * 64}])])
        write(directory / "artifacts" / "product-1.json", observed)
        row = product_view(directory)["comparisons"][0]
        self.assertEqual((row["tier"], row["outcome"], row["candidate"], [command["status"] for command in row["commands"]]),
                         ("full", "identical", "candidate-5", ["identical"]))

    def held(self, name, *comparisons, sealed=SEALED, result=None):
        """Whether the page says the product holds, for a job whose journal ends with ``comparisons``:
        (tier, candidate, [(command, status), ...]) or (tier, candidate, rows, match)."""
        lines = [*LINES[:5]]
        for number, (tier, candidate, rows, *match) in enumerate(comparisons, 6):
            outcome = next((status for status in ("not_built", "different", "not_compared", "within_tolerance", "identical")
                            if status in {status for _, status in rows}), "not_compared")
            said = compared(tier, candidate, outcome, [(command, status, status == "identical") for command, status in rows], *match)
            for row in said["commands"]:  # (a comparison's row has its command's own tier)
                row["tier"] = "hidden" if row["id"].startswith("hidden-") else "probe" if row["id"] == "film-small" else "full"
            lines.append(call(number, "compare_product", outcome, candidate=candidate, params={"tier": tier}, result=said))
        rd._CACHE.clear()
        return product_view(job_directory(self.base / name, lines=lines, sealed=sealed), result=result)["held"]

    def test_every_declared_command_decides_whether_the_product_holds(self):
        # Before: the newest full comparison alone said whether the renders held, so a probe that differed on the
        # same candidate left the milestone standing. Every declared command decides: probe, full and hidden.
        full, probe = ("full", "candidate-4", [("film", "identical")]), ("probe", "candidate-4", [("film-small", "identical")])
        self.assertFalse(self.held("full-alone", full))
        self.assertFalse(self.held("probe-alone", probe))
        self.assertTrue(self.held("both", probe, full))
        self.assertTrue(self.held("both-other-order", full, probe))
        # Each tier decides: a command of it that differs, was not built, failed or was never rendered holds nothing.
        for status in ("different", "not_built", "failed", "not_compared"):
            self.assertFalse(self.held("probe-" + status, ("probe", "candidate-4", [("film-small", status)]), full), status)
            self.assertFalse(self.held("full-" + status, probe, ("full", "candidate-4", [("film", status)])), status)
        # The hidden commands the sealed contract names decide with them: not rendered on that candidate, or different, no.
        drawn = {**SEALED, "hidden": {"commands": {"hidden-1": {"reference": [DIGEST]}, "hidden-2": {"reference": [DIGEST]}}}}
        self.assertFalse(self.held("hidden-missing", probe, full, sealed=drawn))
        self.assertFalse(self.held("hidden-one", probe, ("full", "candidate-4", [("film", "identical"), ("hidden-1", "identical")]), sealed=drawn))
        every = ("full", "candidate-4", [("film", "identical"), ("hidden-1", "identical"), ("hidden-2", "identical")])
        self.assertTrue(self.held("hidden-all", probe, every, sealed=drawn))
        for status in ("different", "not_built", "failed", "not_compared"):
            other = ("full", "candidate-4", [("film", "identical"), ("hidden-1", "identical"), ("hidden-2", status)])
            self.assertFalse(self.held("hidden-" + status, probe, other, sealed=drawn), status)
        # The comparisons of the candidate compared last are read, and of no other: a pass of an earlier candidate
        # does not stand in for a command the last one was not rendered with.
        self.assertFalse(self.held("other-candidate", ("probe", "candidate-3", [("film-small", "identical")]), full))
        self.assertFalse(self.held("later-candidate", probe, full, ("probe", "candidate-5", [("film-small", "identical")])))
        # The newest row of a command decides: a later difference takes an earlier pass back, a later pass an earlier difference.
        self.assertFalse(self.held("regressed", probe, full, ("probe", "candidate-4", [("film-small", "different")])))
        self.assertTrue(self.held("repaired", ("probe", "candidate-4", [("film-small", "different")]), full, probe))
        # A row that says not_compared compared nothing (never the candidate's doing): an earlier row stands. A status
        # the page does not know is the newest word on the command, and holds nothing.
        self.assertTrue(self.held("not-compared-later", probe, full, ("probe", "candidate-4", [("film-small", "not_compared")])))
        self.assertFalse(self.held("unknown-later", probe, full, ("probe", "candidate-4", [("film-small", "rendered_fine")])))
        # Within tolerance holds only in a job that compares within tolerance.
        within = ("probe", "candidate-4", [("film-small", "within_tolerance")])
        self.assertTrue(self.held("within", within, full))
        self.assertFalse(self.held("within-exact", (*within, "exact"), ("full", "candidate-4", [("film", "identical")], "exact")))
        self.assertEqual([rd._same_render(status, match) for status, match in (
            ("identical", "exact"), ("identical", None), ("within_tolerance", "tolerance"), ("within_tolerance", "exact"),
            ("within_tolerance", None), ("different", "tolerance"), (None, "tolerance"))], [True, True, True, False, False, False, False])
        # Within the bounds holds only in a job that compares visually, and within tolerance does not hold there.
        bounds, same = ("probe", "candidate-4", [("film-small", "within_bounds")]), [("film", "identical")]
        self.assertTrue(self.held("bounds", (*bounds, "visual"), ("full", "candidate-4", same, "visual")))
        self.assertFalse(self.held("bounds-tolerance", bounds, full))
        self.assertFalse(self.held("bounds-exact", (*bounds, "exact"), ("full", "candidate-4", same, "exact")))
        self.assertFalse(self.held("tolerance-visual", (*within, "visual"), ("full", "candidate-4", same, "visual")))
        # The page's rule is the one a delivery is accepted by (product_result.HELD), for every status under every match.
        self.assertEqual((rd.PRODUCT_MATCH, rd.PRODUCT_STATUSES), (product_result.MATCHES, product_result.STATUSES))
        for match in (*product_result.MATCHES, None, "loose", ["visual"]):
            for status in (*product_result.STATUSES, "rendered_fine", None, ["identical"]):
                held = isinstance(status, str) and status in (product_result.HELD[match] if isinstance(match, str) and match in product_result.HELD
                                                              else ("identical",))
                self.assertEqual(rd._same_render(status, match), held, (status, match))
        # A job without a declared command holds nothing.
        bare = {"strategy": {"name": "product"}, "product": {"kind": "video", "commands": []}}
        self.assertFalse(rd._product_view(job_directory(self.base / "bare", config=bare, lines=[session(1)]), bare, [session(1)])["held"])

    def test_a_delivery_holds_the_product_only_when_each_of_its_commands_does(self):
        rows = [{"id": "film-small", "tier": "probe", "status": "identical"}, {"id": "film", "tier": "full", "status": "identical"},
                hidden_row(1, "identical")]
        said = lambda commands, match="exact": rd._product_result({"kind": "video", "match": match, "commands": commands})
        directory = job_directory(self.base)
        self.assertTrue(product_view(directory, result=said(rows))["held"])
        for at in range(3):
            for status in ("different", "not_built", "failed", "not_compared", "within_tolerance", "within_bounds", "rendered_fine"):
                changed = [{**row, "status": status} if number == at else row for number, row in enumerate(rows)]
                self.assertFalse(product_view(directory, result=said(changed))["held"], (rows[at]["tier"], status))
            within = [{**row, "status": "within_tolerance"} if number == at else row for number, row in enumerate(rows)]
            self.assertTrue(product_view(directory, result=said(within, "tolerance"))["held"], rows[at]["tier"])
            # Within the bounds holds a delivery that compares visually, and no other; within tolerance does not hold that one.
            bounded = [{**row, "status": "within_bounds"} if number == at else row for number, row in enumerate(rows)]
            self.assertTrue(product_view(directory, result=said(bounded, "visual"))["held"], rows[at]["tier"])
            self.assertFalse(product_view(directory, result=said(bounded, "tolerance"))["held"], rows[at]["tier"])
            self.assertFalse(product_view(directory, result=said(within, "visual"))["held"], rows[at]["tier"])
        # The delivery's word stands whatever the journal's comparisons say.
        self.assertTrue(self.held("delivered-over-journal", ("full", "candidate-4", [("film", "different")]), result=said(rows)))

    def test_of_a_hidden_command_a_page_is_given_its_id_its_tier_and_how_it_compared(self):
        # A hidden command renders a value the job drew at its freeze. How long it took, its picture size and its
        # counts can give the value away: a row of it says none of them, in a comparison or in a delivery.
        loud = hidden_row(2, "different", frames=4321, audio_units=8765, picture="640x360", outputs=3, argv=[SECRET_ARG, "640"],
                          value=640, reason=OUTSIDE, difference={"reference": DIGEST})
        nothing = {"bytes_equal": None, "seconds": None}
        self.assertEqual(rd._product_commands([hidden_row(1, "identical"), loud]), [
            {"id": "hidden-1", "tier": "hidden", "status": "identical", **nothing}, {"id": "hidden-2", "tier": "hidden", "status": "different", **nothing}])
        unsaid = {**nothing, "frames": None, "audio_units": None, "picture": None, "outputs": None}
        self.assertEqual(rd._product_commands([loud], delivered=True), [{"id": "hidden-2", "tier": "hidden", "status": "different", **unsaid}])
        # The same numbers of a command the manifest declares are the manifest's own, and are shown.
        declared = {**loud, "id": "film", "tier": "full"}
        self.assertEqual(rd._product_commands([declared], delivered=True)[0],
                         {"id": "film", "tier": "full", "status": "different", "bytes_equal": False, "seconds": 12.5, "frames": 4321,
                          "audio_units": 8765, "picture": "640x360", "outputs": 3})
        self.assertEqual((rd.ROW_TIERS, rd.PRODUCT_TIERS), (("probe", "full", "hidden"), ("probe", "full")))
        # A comparison of the journal and the delivery's block, through the whole view.
        said = compared("full", "candidate-4", "different", [("film", "identical", True)])
        said["commands"] += [hidden_row(1, "identical"), loud]
        lines = [*LINES[:5], call(6, "compare_product", "different", candidate="candidate-4", params={"tier": "full"}, result=said)]
        view = product_view(job_directory(self.base, lines=lines),
                            result=rd._product_result({**DELIVERED, "commands": [*DELIVERED["commands"], hidden_row(1, "identical"), loud]}))
        self.assertEqual([(row["id"], row["tier"], row["status"]) for row in view["comparisons"][0]["commands"]],
                         [("film", "full", "identical"), ("hidden-1", "hidden", "identical"), ("hidden-2", "hidden", "different")])
        for word in (*PRIVATE, "4321", "8765", "640", "12.5"):
            self.assertNotIn(word, json.dumps(view), word)
        # Sixteen declared commands and four hidden ones are as many as a job can have: no row is cut off.
        many = [{"id": "c%d" % number, "tier": "full", "status": "identical"} for number in range(16)] + [hidden_row(n, "different") for n in range(1, 5)]
        self.assertEqual(len(rd._product_commands(many)), 20)
        self.assertFalse(product_view(job_directory(self.base / "many"), result=rd._product_result({"match": "exact", "commands": many}))["held"])

    def test_what_a_pass_within_tolerance_was_held_to_is_given_by_name_and_type(self):
        held = {"factor": 1.5, "commands": 1, "original": {"mean": 0.31, "step": 2, "rms": 0.004, "peak": 0.02},
                "candidate": {"mean": 0.44, "step": 5, "rms": 0.003, "peak": 0.02}}
        self.assertEqual(rd.PRODUCT_FIGURES, ("mean", "step", "rms", "peak"))
        # DELIVERED plants a digest, a path and an argv in the record and in both of its sides: none passes.
        self.assertEqual(rd._product_result(DELIVERED)["tolerance"], held)
        said = lambda tolerance, **extra: rd._product_result({**DELIVERED, **extra, "tolerance": tolerance})["tolerance"]
        # A measure the comparison did not hold is absent on the side that lacks it; a value that is no number is no figure.
        self.assertEqual(said({"factor": 2, "commands": 3, "original": {"mean": 0.31, "rms": 0}, "candidate": {"step": 5, "peak": "0.02"}}),
                         {"factor": 2, "commands": 3, "original": {"mean": 0.31, "rms": 0}, "candidate": {"step": 5}})
        self.assertEqual(said({"factor": OUTSIDE, "commands": DIGEST, "original": {"mean": SECRET_ARG, "step": [2], "rms": float("nan"), "peak": -1},
                               "candidate": {"mean": {"path": OUTSIDE}, "step": True, "rms": float("inf"), "largest_block_mean": 0.8}}),
                         {"factor": None, "commands": None, "original": {}, "candidate": {}})
        for factor in (0, -1.5, True, "1.5", None, float("inf")):
            self.assertIsNone(said({**held, "factor": factor})["factor"], factor)
        for side in (OUTSIDE, [0.31], None, 7):
            self.assertEqual(said({**held, "candidate": side})["candidate"], {})
        for record in (None, OUTSIDE, [held], 1.5, True):
            self.assertIsNone(said(record), record)
        # No tolerance was used where no command is within tolerance, and none in exact mode: no figure of one is given.
        identical = [{**row, "status": "identical"} for row in DELIVERED["commands"]]
        self.assertIsNone(said(held, commands=identical))
        self.assertIsNone(said(held, match="exact"))
        self.assertIsNone(said(held, match=None))
        # The other numbers of the block stay what they were: other measures, each under its own name.
        self.assertEqual(rd._product_result(DELIVERED)["original_jitter"]["largest_block_mean"], 0.8)
        # A public trajectory keeps of the record what the page is given.
        kept = trajectory._public_result({"summary": "Tolerance mode.", "product": DELIVERED}, {})
        self.assertEqual(kept["product"]["tolerance"], held)
        for word in PRIVATE:
            self.assertNotIn(word, json.dumps(kept), word)

    def test_what_a_pass_within_the_bounds_used_of_them_is_given_by_name_and_type(self):
        # Before: the page knew the matches exact and tolerance, and gave nothing of a delivery that held its film visually.
        self.assertEqual((rd.PRODUCT_MATCH, rd.PRODUCT_STATUSES), (("exact", "tolerance", "visual"), product_result.STATUSES))
        self.assertEqual(rd.PRODUCT_OUTCOMES, ("identical", "within_tolerance", "within_bounds", "different", "not_built"))
        self.assertEqual(rd.PRODUCT_VISUAL_NUMBERS, ("reading", "bound", "share"))
        block = {**DELIVERED, "match": "visual", "tolerance": None, "acceptance": dict(SEEN), "visual": USED,
                 "commands": [{**DELIVERED["commands"][0], "status": "within_bounds"}, DELIVERED["commands"][1]]}
        shown = rd._product_result(block)
        self.assertEqual((shown["match"], shown["commands"][0]["status"], shown["visual"]), ("visual", "within_bounds", STATED))
        # The figures stand in the order the result names them, each with what it is in the result's words.
        self.assertEqual([(name, entry["what"]) for name, entry in shown["visual"]["figures"].items()], list(product_result.VISUAL))
        said = lambda visual, **extra: rd._product_result({**block, **extra, "visual": visual})["visual"]
        self.assertEqual(list(said({**USED, "figures": dict(reversed(list(USED["figures"].items())))})["figures"]), list(STATED["figures"]))
        # A digest, a path or an argv planted in the record or in a figure does not pass.
        loud = {**USED, "digest": DIGEST, "reference": OUTSIDE, "argv": [SECRET_ARG],
                "figures": {**{name: {**entry, "sha256": DIGEST, "path": OUTSIDE, "what": SECRET_ARG} for name, entry in USED["figures"].items()},
                            DIGEST: {"reading": 1, "bound": 2, "share": 0.5}, OUTSIDE: {"reading": 1, "bound": 2, "share": 0.5}}}
        self.assertEqual(said(loud), STATED)
        # A figure of another name, and one that is not three numbers, is absent; the figure that used the most is
        # named only where the record keeps it.
        self.assertEqual(said({"bounds": 2, "commands": 3, "share": 0.4, "worst": "mean_block", "figures": {
            "largest_block": {"reading": 3, "bound": 12, "share": 0.25}, "mean_block": {"reading": 0.8, "bound": 2},
            "mean_pixel": {"reading": "0.5", "bound": 2, "share": 0.25}, "far_pixels": [0, 1.5, 0], "sharpness": {"reading": 1, "bound": 2, "share": 0.5}}}),
            {"bounds": 2, "commands": 3, "share": 0.4, "worst": None,
             "figures": {"largest_block": {"what": product_result.VISUAL[0][1], "reading": 3, "bound": 12, "share": 0.25}}})
        # A value in the place of a number is no number: the figure is absent, the version, the count and the share are None.
        self.assertEqual(said({"bounds": OUTSIDE, "commands": DIGEST, "share": SECRET_ARG, "worst": OUTSIDE, "figures": {
            "largest_block": {"reading": SECRET_ARG, "bound": [12], "share": float("nan")}, "mean_block": {"reading": -0.8, "bound": 2, "share": 0.4},
            "mean_pixel": {"reading": 0.5, "bound": True, "share": 0.25}, "far_pixels": {"reading": 0, "bound": 1.5, "share": float("inf")}}}),
            {"bounds": None, "commands": None, "share": None, "worst": None, "figures": {}})
        for version in (0, -1, True, "1", None, 1.5, [1]):
            self.assertIsNone(said({**USED, "bounds": version})["bounds"], version)
        for worst in ("sharpness", OUTSIDE, ["mean_block"], 7, None):
            self.assertIsNone(said({**USED, "worst": worst})["worst"], worst)
        for figures in (OUTSIDE, [USED["figures"]], None, 7):
            self.assertEqual(said({**USED, "figures": figures})["figures"], {})
        for record in (None, OUTSIDE, [USED], 0.4, True):
            self.assertIsNone(said(record), record)
        # No bound was used where no command is within the bounds, and none under another match: no figure of one is given.
        identical = [{**row, "status": "identical"} for row in DELIVERED["commands"]]
        self.assertIsNone(said(USED, commands=identical))
        for match in ("exact", "tolerance", None, OUTSIDE):
            self.assertIsNone(said(USED, match=match, acceptance=None), match)
        # Nor is a tolerance's record given of a delivery that compares visually.
        self.assertIsNone(rd._product_result({**block, "tolerance": DELIVERED["tolerance"]})["tolerance"])
        # A public trajectory keeps of the record what the page is given.
        kept = trajectory._public_result({"summary": "Visual mode.", "product": {**block, "visual": loud}}, {})
        self.assertEqual((kept["product"]["visual"], kept["product"]["acceptance"]), (STATED, {**SEEN, "said": None}))
        for word in PRIVATE:
            self.assertNotIn(word, json.dumps(kept), word)

    def test_what_the_film_is_held_to_is_read_as_the_freeze_seals_it_and_why_is_said_in_the_contracts_words(self):
        # Before: the card said how renders are compared, and nothing of what the owner asked the film to be held to.
        self.assertEqual(rd.PRODUCT_ACCEPTANCE, product_contract._ACCEPTANCE)
        made = iter(range(1000))

        def card(sealed):
            rd._CACHE.clear()
            return product_view(job_directory(self.base / ("sealed-%d" % next(made)), sealed=sealed))["contract"]["acceptance"]

        # A contract sealed before a job could be asked for anything but equal frames has no record: exact, asked and held.
        self.assertEqual(card(SEALED), {**ASKED_EXACT, "said": None})
        self.assertEqual(card({**SEALED, "acceptance": ASKED_EXACT}), {**ASKED_EXACT, "said": None})
        self.assertEqual(card({**SEALED, "match": "visual", "acceptance": SEEN}), {**SEEN, "said": None})
        # Where a visual acceptance was asked and is not used, the card gives why in the words the contract's own
        # module makes of the record, whichever way the renders are then compared.
        self.assertIn("no_trace", product_contract.WHYS)
        for why, words in product_contract.WHYS.items():
            for match in ("exact", "tolerance"):
                record = {**UNUSED, "why": why}
                shown = card({**SEALED, "match": match, "acceptance": record})
                self.assertEqual(shown, {**record, "said": "visual acceptance was asked and is not used: " + words}, (why, match))
                self.assertEqual(shown["said"], product_contract.acceptance_words(record))
        # Before the seal there is none.
        self.assertIsNone(card(None))
        # A record that says two things, has another shape or does not go with the match is none, and never an error:
        # the card then names no mode but the match.
        odd = (("tolerance", SEEN), ("exact", SEEN), ("visual", ASKED_EXACT), ("visual", UNUSED), ("tolerance", {**UNUSED, "why": None}),
               ("tolerance", {**UNUSED, "why": OUTSIDE}), ("tolerance", {**UNUSED, "why": ["no_trace"]}),
               ("tolerance", {**UNUSED, "why": {"code": "no_trace"}}), ("tolerance", {**ASKED_EXACT, "why": "no_trace"}),
               ("tolerance", {**UNUSED, "bounds": 1}), ("tolerance", {**ASKED_EXACT, "asked": "loose"}), ("tolerance", {**ASKED_EXACT, "mode": ["exact"]}),
               ("tolerance", {"asked": "exact", "mode": "exact"}), ("visual", {**SEEN, "bounds": True}), ("visual", {**SEEN, "bounds": 0}),
               ("visual", {**SEEN, "bounds": "1"}), ("visual", {**SEEN, "at": OUTSIDE}), ("visual", {**SEEN, "why": "no_trace"}),
               ("tolerance", "exact"), ("tolerance", [ASKED_EXACT]), ("tolerance", None), ("tolerance", 7), ("tolerance", True))
        for match, record in odd:
            shown = product_view(job_directory(self.base / ("odd-%d" % next(made)), sealed={**SEALED, "match": match, "acceptance": record}))["contract"]
            rd._CACHE.clear()
            self.assertEqual((shown["match"], shown["acceptance"]), (match, None), (match, record))
        self.assertIsNone(card({**SEALED, "match": "visual"}), "a contract without the record holds its film exactly, which no visual match goes with")
        self.assertIsNone(card({**SEALED, "acceptance": {**ASKED_EXACT, "digest": DIGEST}}), "a sealed record has its five keys and no other")
        # A delivery says the record again: the page is given its five keys by name, checked with the delivery's match,
        # and the same words. What is planted beside them does not pass.
        said = lambda accepted, match="tolerance": rd._product_result({**DELIVERED, "match": match, "acceptance": accepted})["acceptance"]
        stated = {**UNUSED, "said": "visual acceptance was asked and is not used: " + product_contract.WHYS["no_trace"]}
        self.assertEqual(said({**UNUSED, "digest": DIGEST, "path": OUTSIDE, "said": SECRET_ARG, "argv": [SECRET_ARG]}), stated)
        self.assertEqual((said(UNUSED, "exact"), said(ASKED_EXACT, "exact"), said(SEEN, "visual")),
                         (stated, {**ASKED_EXACT, "said": None}, {**SEEN, "said": None}))
        for match, record in odd:
            self.assertIsNone(said(record, match), (match, record))
        # (A delivery whose match is none the page knows names no mode of its own either way: its record is read as it is sealed.)
        self.assertEqual(said(ASKED_EXACT, OUTSIDE), {**ASKED_EXACT, "said": None})
        # A block written before a delivery said it has no such key.
        self.assertIsNone(rd._product_result(DELIVERED)["acceptance"])
        for word in PRIVATE:
            self.assertNotIn(word, json.dumps([said({**UNUSED, "digest": DIGEST, "path": OUTSIDE, "said": SECRET_ARG}), card({**SEALED, "acceptance": UNUSED})]), word)
        # The words are made where the record is read: the page's script holds none of the reasons and none of a
        # figure's words. Its Chinese says each by its code, and has a line for every code a record can name.
        page = (ASSETS / "run-dashboard.js").read_text(encoding="utf-8")
        for words in (*product_contract.WHYS.values(), *(what for _, what in product_result.VISUAL), "visual acceptance was asked"):
            self.assertNotIn(words, page)
        table = page[page.index("const PRODUCT_SAID_ZH = {"):]
        self.assertEqual(sorted(re.findall(r'^ +([a-z_]+): "', table[:table.index("};")], re.M)),
                         sorted([*product_contract.WHYS, *(name for name, _ in product_result.VISUAL)]))

    def test_the_layers_of_a_first_implementation_are_not_a_product_jobs(self):
        # A product job's authors reduce units in place: no call of it implements a scope, so the layers a controller
        # job's page shows of its first implementation would stand as "not written" for good.
        directory = job_directory(self.base)
        write(directory / "plan.json", {})
        cut = lambda path: {"scopes": ["unit-scene-a", "unit-scene-b"], "layers": [["unit-scene-a"], ["unit-scene-b"]],
                            "members": {"unit-scene-a": ["unit-scene-a"], "unit-scene-b": ["unit-scene-b"]}}
        history = job_tools._operations(job_tools.read_journal(directory), 1)
        with product_job(), mock.patch.object(rd, "_partition", cut):
            self.assertIsNotNone(job_tools.layering(CONFIG), "a product job runs its authors in groups, as a controller job does")
            self.assertIsNone(rd._layers(directory, CONFIG, history))
            layers = rd._layers(directory, {"strategy": {"name": "controller"}}, history)
            self.assertEqual([(layer["number"], layer["scopes"], layer["state"]) for layer in layers],
                             [(1, ["unit-scene-a"], "pending"), (2, ["unit-scene-b"], "pending")])
            # The plan's scopes still tell which units an author call for a scope is for.
            units = {unit["id"]: unit["state"] for unit in product_view(directory)["units"]}
            self.assertEqual(units["unit-scene-a"], "reduced")

    def test_a_record_that_is_missing_or_of_another_shape_shows_less_and_breaks_nothing(self):
        bare = product_view(job_directory(self.base, lines=[session(1)], units=None, sealed=None, segments=None))
        self.assertEqual((bare["units"], bare["comparisons"], bare["last_good"], bare["held"], bare["reference"], bare["start"]),
                         ([], [], None, False, None, None))
        self.assertEqual(bare["segments"], {"frozen": None, "checks": 0, "outcomes": {}, "running": False})
        self.assertEqual(len(bare["contract"]["commands"]), 2)
        # Files that are no JSON, hold another type, or name things in other shapes.
        directory = job_directory(self.base / "odd", units=None, sealed=None, segments=None, lines=[
            session(1), call(2, "compare_product", "odd", params="full", result=["no", "object"]),
            call(3, "compare_product", "identical", candidate=DIGEST[:40], result={"commands": "film", "tier": 7, "candidate": DIGEST[:40]}),
            call(4, "run_parallel_agents", params={"requests": "all"}, result={"requests": [1, None]}),
            call(5, "revert_product_changes", params={"files": "everything", "unit": ["unit-scene-a"]}),
            call(6, "check_product_segments", ["different"], result="?")])
        write(directory / "product" / "units.json", "{not json")
        write(directory / "product" / "contract.json", ["a", "list"])
        write(directory / "product" / "segments.json", {"segments": 4})
        odd = product_view(directory)
        self.assertEqual((odd["units"], odd["contract"]["sealed"], odd["segments"]["frozen"], len(odd["comparisons"])), ([], False, None, 2))
        self.assertEqual([(row["tier"], row["outcome"], row["candidate"], row["commands"]) for row in odd["comparisons"]],
                         [(None, None, None, []), (None, "identical", None, [])])
        self.assertIsNone(odd["last_good"], "a candidate is named by the ledger's id, never by another word a record holds")
        # Units as an object that holds the list, with entries that are no unit; a configuration whose block is odd.
        write(directory / "product" / "units.json", {"units": [UNITS[0], "unit", {"id": None}, {"id": "unit-x", "files": "all"}, UNITS[0]]})
        rd._CACHE.clear()
        self.assertEqual([(unit["id"], unit["files"]) for unit in product_view(directory)["units"]], [("unit-scene-a", 2), ("unit-x", 0)])
        strange = {"strategy": {"name": "product"}, "product": {"commands": [None, {"id": "UPPER"}, {"id": "ok", "outputs": "out.mp4", "cpus": True,
                                                                                               "timeout": float("inf")}], "build": "make"}}
        self.assertEqual(product_view(directory, strange)["contract"]["commands"],
                         [{"id": "ok", "tier": None, "outputs": [], "cpus": None, "gpus": None, "timeout": None,
                           "frames": None, "audio_units": None, "picture": None}])


class RunViewTests(unittest.TestCase):
    """The whole view of a run (run_dashboard.run_view) for a product job, and for a job that is none."""

    RUN, REVIEW, JOB = "1" * 32, "a" * 32, "b" * 32

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = (Path(tmp.name) / "state").resolve()
        rd._CACHE.clear()
        write(self.state / "runs" / self.RUN / "run.json", {
            "schema_version": 1, "run_id": self.RUN, "project": "film", "created_at": "2026-12-14T10:00:00+00:00", "review_id": self.REVIEW,
            "linked_epoch": None, "language": "en", "events": [],
            "stages": {"discover": {"status": "done"}, "scope": {"status": "active"}}})
        self.review = self.state / "reviews" / self.REVIEW
        self.receipt({"status": "ready", "url": "http://127.0.0.1:9", "public": False, "unattended": True})
        write(self.review / "owner.json", {"owner_profile": "owner", "execution_state_root": str(self.state / "jobs")})

    def receipt(self, value):
        write(self.review / "receipt.json", value)

    def job(self, config, lines=LINES, **records):
        directory = job_directory(self.state / "scratch", {"owner_profile": "owner", "created_epoch": time.time() + 5, **config}, lines, **records)
        target = self.state / "jobs" / "jobs" / self.JOB
        target.parent.mkdir(parents=True, exist_ok=True)
        directory.rename(target)
        return target

    def view(self, public):
        return rd.run_view(self.state, self.RUN, job_status=lambda *_: {"job_id": self.JOB, **public})

    def running(self):
        return job("running", ("queued", "preparing", "product_reference", "product_start", "product_compare"))

    def test_a_product_jobs_view_has_its_card_and_its_stages_and_no_selection(self):
        self.job(CONFIG)
        with product_job():
            view = self.view(self.running())
            plan = rd.run_plan(self.state, self.RUN, serving=True)
        self.assertNotIn("selection", view)
        self.assertEqual(sorted(view["product"]), ["author_calls", "comparisons", "comparisons_total", "contract", "differing", "held", "kind",
                                                   "last_good", "locates", "reference", "reverts", "segments", "start", "units"])
        self.assertEqual((view["product"]["kind"], view["product"]["last_good"], len(view["product"]["contract"]["commands"])),
                         ("video", "candidate-1", 2))
        model = view["model"]
        self.assertEqual([stage["title"] for stage in model["stages"]], PRODUCT_TITLES)
        self.assertEqual([stage["id"] for stage in model["stages"]], rd.STAGE_IDS)
        # Each of its phases is an event of its stage: freeze, rewrite, verify.
        self.assertEqual((model["event_stages"], model["current"], model["states"][2:5]), ([1, 2, 2, 3, 4], 4, ["done", "done", "active"]))
        self.assertEqual((view["flow"]["strategy"], view["flow"]["focus"]["stage"], view["flow"]["focus"]["what"]),
                         ("product", "verify", "compare_product"))
        self.assertEqual((view["progress"]["strategy"], view["progress"]["ledger"]["head"]["candidate"]), ({"name": "product"}, None))
        # Its plan is offered to nobody as a choice.
        self.assertEqual((plan["product"], plan["submit_url"], plan["phase"]), (True, None, "job"))
        for word in PRIVATE:
            self.assertNotIn(word, json.dumps(view), word)
            self.assertNotIn(word, json.dumps(plan), word)

    def test_the_review_of_a_product_manifest_titles_the_run_before_it_has_a_job(self):
        self.receipt({"status": "ready", "url": "http://127.0.0.1:9", "public": False, "unattended": True, "product": PRODUCT})
        view = rd.run_view(self.state, self.RUN)
        self.assertIsNone(view["job"])
        self.assertEqual([stage["title"] for stage in view["model"]["stages"]], PRODUCT_TITLES)
        self.assertEqual([command["id"] for command in view["product"]["contract"]["commands"]], ["film-small", "film"])
        self.assertEqual((view["product"]["contract"]["match"], view["product"]["contract"]["sealed"]), (None, False))
        self.assertTrue(next(step for step in view["flow"]["steps"] if step.get("name") == "submit")["product"])
        for word in PRIVATE:
            self.assertNotIn(word, json.dumps(view), word)
        # A receipt that only says that it is one titles the run and has no card yet: no card of no commands is made up.
        for said in (True, {"kind": "video", "commands": 2}, {"commands": []}):
            self.receipt({"status": "ready", "url": "http://127.0.0.1:9", "product": said})
            self.assertEqual(rd.run_view(self.state, self.RUN)["product"], {"kind": None}, said)
        write(self.review / "review-plan.json", {})  # (a review without a plan to show answers that it has none)
        self.assertEqual(rd.run_plan(self.state, self.RUN, serving=True), {"schema_version": 1, "available": False})

    def test_a_job_without_a_product_is_shown_as_it_always_was(self):
        manifest = {"capabilities": [{"id": "core", "label": "Core"}, {"id": "extra", "label": "Extra"}]}
        ordinary = {"strategy": {"name": "controller"}, "manifest": manifest, "selection": {"excluded": ["extra"], "retain_percent": 50}}
        self.receipt({"status": "ready", "url": "http://127.0.0.1:9", "public": False})
        lines = [session(1), op(2, "create_workspace", "created"), op(3, "compare_behavior", "checks_passed", result={"scope": "full"})]
        self.job(ordinary, lines, units=None, sealed=None, segments=None)
        view = self.view(job("running", ("queued", "preparing", "verifying")))
        self.assertNotIn("product", view)
        self.assertIs(view["model"]["stages"], rd.STAGES)
        self.assertEqual(view["selection"]["excluded"], [{"id": "extra", "label": "Extra"}])
        self.assertFalse([step for step in view["flow"]["steps"] if "named" in step or "product" in step])
        self.assertEqual([item["title"] for item in view["flow"]["milestones"]][4], "Behavior accepted")
        self.assertNotIn("product", json.dumps(view))
        # A result that has no product block is passed on as the job wrote it.
        result = {"summary": "Done.", "size": {"total_tokens": 10}, "verification_status": "checks_passed"}
        self.assertEqual(self.view({**job("succeeded", ("queued", "completed")), "result": result})["job"]["result"], result)

    def test_a_delivery_is_given_to_the_page_by_name_and_type_and_its_gap_is_where_it_was_found(self):
        self.job(CONFIG, LINES[:-1])
        ended = lambda status, product: {**job(status, ("queued", "product_compare", "completed")),
                                         "result": {"summary": "Tolerance mode: one render differs.", "mode": "product", "product": product}}
        with product_job():
            view = self.view(ended("completed_with_gaps", {**DELIVERED, "commands": [
                DELIVERED["commands"][0], {**DELIVERED["commands"][1], "status": "not_compared"}]}))
            said = view["job"]["result"]["product"]
            self.assertEqual(view["model"]["states"][4:], ["gap", "gap"], "a declared render that was not compared is a gap of the verification")
            sized = self.view(ended("completed_with_gaps", DELIVERED))
            self.assertEqual(sized["model"]["states"][4:], ["done", "gap"], "every declared render held: the gap is the delivery's")
            failed = self.view(ended("delivered_with_failures", {**DELIVERED, "commands": [{**DELIVERED["commands"][1], "status": "different"}]}))
            self.assertEqual(failed["model"]["states"][4:], ["failed", "gap"])
            # Every declared command decides where the gap is: a probe or a hidden command that was not shown to be the
            # reference's on the delivered code is a gap of the verification, as a full one is.
            for name, rows in (("probe", [{**DELIVERED["commands"][0], "status": "not_compared"}, DELIVERED["commands"][1]]),
                               ("hidden", [*DELIVERED["commands"], hidden_row(1, "not_compared")]),
                               ("exact", [{**DELIVERED["commands"][0], "status": "within_tolerance"}, DELIVERED["commands"][1]]),
                               # (Nor is a render within the bounds the reference's in a job that compares within tolerance,
                               # or one within tolerance in a job that compares visually.)
                               ("tolerance", [{**DELIVERED["commands"][0], "status": "within_bounds"}, DELIVERED["commands"][1]]),
                               ("visual", DELIVERED["commands"])):
                block = {**DELIVERED, "commands": rows, **({"match": name} if name in ("exact", "visual") else {})}
                self.assertEqual(self.view(ended("completed_with_gaps", block))["model"]["states"][4:], ["gap", "gap"], name)
            # In a job that compares visually a render within the bounds is the reference's: the gap is the delivery's.
            bounded = {**DELIVERED, "match": "visual", "acceptance": SEEN, "visual": USED,
                       "commands": [{**DELIVERED["commands"][0], "status": "within_bounds"}, DELIVERED["commands"][1]]}
            visual = self.view(ended("completed_with_gaps", bounded))
            self.assertEqual(visual["model"]["states"][4:], ["done", "gap"])
            self.assertEqual((visual["job"]["result"]["product"]["visual"], visual["job"]["result"]["product"]["acceptance"], visual["product"]["held"]),
                             (STATED, {**SEEN, "said": None}, True))
            self.assertEqual(self.view(ended("completed_with_gaps", {**DELIVERED, "commands": [*DELIVERED["commands"], hidden_row(1, "identical")]}))
                             ["model"]["states"][4:], ["done", "gap"])
        self.assertEqual(said["commands"][0], {"id": "film-small", "tier": "probe", "status": "within_tolerance", "bytes_equal": False,
                                               "seconds": 3.5, "frames": 96, "audio_units": 173, "picture": "384x192", "outputs": 1})
        self.assertEqual((said["commands"][1]["picture"], said["commands"][1]["audio_units"]), (None, None))
        # How renders were compared and what kind of product it is are read by their lists: another word is none.
        self.assertEqual([rd._product_result({**DELIVERED, "match": match, "kind": kind})[key] for match, kind in ((OUTSIDE, SECRET_ARG), ("exact", "video"))
                          for key in ("match", "kind")], [None, None, "exact", "video"])
        # The run's view hands the delivery's block to the product's card: the card's word on the renders is the
        # delivery's (the journal's last comparison of this job differs), and a unit says the tokens and the state
        # the delivery measured, whatever the journal says of it.
        with product_job():
            whole = self.view(ended("succeeded", {**DELIVERED, "units": [DELIVERED["units"][0], {**DELIVERED["units"][1], "state": "reduced", "tokens": 400}]}))
            before = self.view({**job("running", ("queued", "product_compare")), "result": None})
        self.assertEqual((whole["product"]["held"], before["product"]["held"]), (True, False))
        self.assertEqual([[unit[key] for key in ("id", "state", "original_tokens", "tokens")] for unit in whole["product"]["units"][:2]],
                         [["unit-scene-a", "reduced", 1200, 800], ["unit-scene-b", "reduced", 500, 400]])
        self.assertEqual([unit["state"] for unit in before["product"]["units"][:2]], ["reduced", "unchanged"])
        self.assertEqual(said["original_jitter"], {"renders": 3, "frames": 96, "frames_differing": 4, "largest_block_mean": 0.8,
                                                   "largest_pixel_step": 3, "audio_units_differing": 0})
        self.assertIsNone(said["candidate_difference"])
        # What a delivery counted of each side's differences reaches the page under the result's own names, of the
        # picture and of the sound alike (the figures of a real run whose frames are the same and whose sound is not):
        # one list of names, the result's, and nothing under another name.
        from nanolize import product_result
        self.assertEqual(rd._measures(), ("commands", *product_result.MEASURES))
        heard = {"audio_units_differing": 1292, "commands": 1, "frames": 900, "frames_differing": 0, "largest_mean": 0.0, "largest_step": 0}
        own = {"audio_units": 1292, "audio_units_differing": 1292, "frames": 900, "frames_differing": 0, "largest_block_mean": 0,
               "largest_pixel_step": 0, "largest_sound_peak": 0.7684866014759543, "largest_sound_rms": 0.17869419730863004, "renders": 3}
        block = rd._product_result({**DELIVERED, "candidate_difference": {**heard, "frames_outside": 0, "digest": DIGEST, "path": OUTSIDE,
                                                                          "largest_block_mean": "0.6", "renders": -1},
                                    "original_jitter": {**own, "first": 12, "reference": DIGEST}})
        self.assertEqual((block["candidate_difference"], block["original_jitter"]), (heard, own))
        # Every name the result can write of a difference is one the page reads.
        rows = {"film": {"status": "different", "difference": {
            "magnitude": {"frames": 900, "frames_differing": 3, "first": 7, "largest_mean": 0.4, "largest_step": 9},
            "streams": [{"type": "video", "units": [900, 900], "equal": 897}, {"type": "audio", "units": [1292, 1292], "equal": 0}]}}}
        written = product_result.candidate_difference(rows)
        self.assertTrue(written and set(written) <= set(rd._measures()), written)
        self.assertEqual(rd._product_result({**DELIVERED, "candidate_difference": written})["candidate_difference"], written)
        self.assertEqual(said["tolerance"], {"factor": 1.5, "commands": 1, "original": {"mean": 0.31, "step": 2, "rms": 0.004, "peak": 0.02},
                                             "candidate": {"mean": 0.44, "step": 5, "rms": 0.003, "peak": 0.02}})
        # (With the files the delivery holds that the original does not have, where it counted them.)
        self.assertEqual(said["size"], {"original_tokens": 20000, "need_tokens": 9000, "delivered_tokens": None,
                                        "new_files": 2, "new_tokens": 310})
        self.assertEqual([unit["state"] for unit in said["units"]], ["reduced", "unchanged", None])
        # A sentence of the delivery stays as it is, bounded; one that holds a digest or a path outside the tree does not.
        self.assertEqual(said["not_held"], ["Nothing but the declared commands was compared.", "x" * 400])
        self.assertEqual(said["left_out"], {"files": 12, "by_directory": {"tools": 5, "backend/old": 7}})
        self.assertEqual((said["kind"], said["match"]), ("video", "tolerance"))
        for word in PRIVATE:
            self.assertNotIn(word, json.dumps(view), word)
        # A value there that is no object is no block: nothing of it reaches the page.
        with product_job():
            self.assertIsNone(self.view(ended("succeeded", "the reference is " + DIGEST))["job"]["result"]["product"])
        # A result's product block of another shape gives an empty one, never an error.
        self.assertEqual(rd._product_result("identical")["commands"], [])
        self.assertEqual(rd._product_result({"commands": [1, {"id": "ok", "status": "fine", "bytes_equal": "yes"}], "left_out": {"files": -1}}),
                         {"kind": None, "match": None, "acceptance": None,
                          "commands": [{"id": "ok", "tier": None, "status": None, "bytes_equal": None,
                                        "seconds": None, "frames": None, "audio_units": None, "picture": None,
                                        "outputs": None}],
                          "tolerance": None, "visual": None, "original_jitter": None, "candidate_difference": None, "units": [], "size": None, "not_held": [],
                          "left_out": {"files": None, "by_directory": {}}})

    def test_no_view_of_a_product_job_carries_a_size_target(self):
        # A product job has no size target. A result written before that was so states one (advisory, met or unmet):
        # the page and the public trajectory are given none of it, and every other key as it is.
        self.job(CONFIG, LINES[:-1])
        # (And its size is counted by one ruler: the result's size is six fields, with no split into source and
        # configuration and no size of another kind beside it.)
        size = {"metric": "tokens", "tokenizer": "o200k_base", "total_tokens": 6000, "baseline_tokens": 9000, "retained_percent": 66.7,
                "complete": True, "target_tokens": 10000, "target_percent": 50, "target_met": True, "source_tokens": 5900,
                "configuration_tokens": 123, "measurement_sha256": DIGEST}
        result = {"summary": "Exact mode.", "mode": "product", "product": DELIVERED, "budget_status": "met", "size_target_policy": "advisory",
                  "size": size, "candidate": "candidate-3", "publication_status": "not_requested",
                  "repository_size": {"total_tokens": 4444, "baseline_tokens": 5555, "retained_percent": 80.0},
                  "size_parts": {"rewritten": {"original_tokens": 3333, "delivered_tokens": 2222}}}
        kept = {"metric": "tokens", "tokenizer": "o200k_base", "baseline_tokens": 9000, "total_tokens": 6000, "retained_percent": 66.7,
                "complete": True}
        self.assertEqual(rd.PRODUCT_RESULT_SIZE, ("metric", "tokenizer", "baseline_tokens", "total_tokens", "retained_percent", "complete"))
        with product_job():
            view = self.view({**job("succeeded", ("queued", "product_compare", "completed")), "result": result})
        shown = view["job"]["result"]
        self.assertEqual(sorted(shown), ["candidate", "mode", "product", "publication_status", "size", "summary"])
        self.assertEqual((shown["size"], shown["summary"], shown["candidate"]), (kept, "Exact mode.", "candidate-3"))
        for word in ("budget_status", "size_target_policy", "target_tokens", "target_percent", "target_met", "advisory", "source_tokens",
                     "configuration_tokens", "repository_size", "size_parts", "5900", "4444", "3333", DIGEST):
            self.assertNotIn(word, json.dumps(view), word)
        public = trajectory._public_result(result, {})
        self.assertEqual(sorted(public), sorted(shown))
        self.assertEqual((public["size"], public["product"]), (kept, rd._product_result(DELIVERED)))
        self.assertEqual(result["size"], size, "the job's own record is not changed")
        # A result of the form a product delivery has now (the six fields, no target at all) passes as it is; a field the
        # count could not fill stays None, and a size that is no record stays what it is.
        plain = {"summary": "Exact mode.", "mode": "product", "product": DELIVERED, "size_target_policy": "none", "size": kept}
        self.assertEqual(rd._product_sized(plain), {"summary": "Exact mode.", "mode": "product", "product": DELIVERED, "size": kept})
        partly = {**kept, "total_tokens": None, "retained_percent": None, "complete": False}
        self.assertEqual(rd._product_sized({"size": partly})["size"], partly)
        self.assertEqual(rd._product_sized({"summary": "Done.", "size": {}}), {"summary": "Done.", "size": {}})
        self.assertEqual(rd._product_sized({"summary": "Done.", "size": "unmeasured"}), {"summary": "Done.", "size": "unmeasured"})
        # A job without a product keeps what its result says of its size and its target, to the key: on the page and in a
        # public trajectory.
        ordinary = {"summary": "Done.", "budget_status": "unmet", "size_target_policy": "advisory", "size": size, "verification_status": "checks_passed",
                    "repository_size": result["repository_size"], "size_parts": result["size_parts"]}
        self.assertEqual(trajectory._public_result(ordinary, {}), ordinary)
        self.assertEqual(rd._job_view({"job_id": self.JOB, "status": "succeeded", "result": ordinary, "events": []})["result"], ordinary)

    def test_a_trajectory_says_of_a_product_jobs_calls_what_the_flow_says(self):
        directory = self.job(CONFIG)
        with product_job():
            steps = {step["id"]: step for step in trajectory._steps(directory, CONFIG, job_tools.read_journal(directory), "running", "public")
                     if step.get("kind") == "call"}
        self.assertEqual((steps["op-6"]["stage"], steps["op-6"]["by"], steps["op-6"]["detail"]),
                         ("verify", "policy", {"tier": "probe", "match": "tolerance", "commands": 1, "statuses": {"identical": 1}}))
        self.assertEqual(steps["op-7"]["detail"]["sessions"], {"started": 3, "completed": 3, "failed": {}})
        for word in PRIVATE:
            self.assertNotIn(word, json.dumps(steps), word)

    def test_the_terminal_prints_the_bar_of_a_product_run_under_its_titles(self):
        import io
        self.job(CONFIG)
        with product_job():
            view = self.view(self.running())
        out = io.StringIO()
        with mock.patch.object(run_watch, "read_view", lambda *_: view), tempfile.TemporaryDirectory() as home:
            run_watch.Watcher(self.state, self.RUN, codex_home=home, color=False, out=out).poll()
        self.assertIn(" │ ".join(["01 Find the product ✓", "02 The product contract ✓", "03 Freeze the print ✓", "04 Reduce step by step ✓",
                                  "05 Check the print ▶", "06 Deliver ·"]), out.getvalue())

    def test_a_public_trajectory_keeps_of_a_delivery_what_the_page_is_given(self):
        sources = {}
        kept = trajectory._public_result({"summary": "Exact mode.", "product": DELIVERED}, sources)
        self.assertEqual(kept["product"], rd._product_result(DELIVERED))
        for word in PRIVATE:
            self.assertNotIn(word, json.dumps(kept), word)
        self.assertEqual(trajectory._public_result({"summary": "Done."}, sources), {"summary": "Done."})


if __name__ == "__main__":
    unittest.main()
