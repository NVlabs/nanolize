// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

"use strict";
/* The run page of a product run (a run whose manifest declares a product: what its commands render is the
   contract; run_dashboard._product_view, tested in test_product_page.py). Its six stages have names of their
   own, stage 02 shows the contract card where another run has its selection, stages 04 and 05 show its units, its
   last good candidate and its comparisons, and stage 06 what the delivery says of each declared command. Every
   declared command decides (probe, full and hidden); of a hidden one the page shows its id, its tier and how its
   render compared; and no stage of a product run names a size target. A run without a product is drawn as it
   always was (the other tests of the page). */
const assert = require("node:assert/strict"), {test} = require("node:test");
const dashboard = require("../nanolize/assets/run-dashboard.js");
const flowUI = require("../nanolize/assets/run-flow.js");

const ORDINARY = [["discover", "Discover", "verifier"], ["scope", "Select scope", "verifier"], ["freeze", "Freeze contract", "verifier"],
  ["rewrite", "Rewrite", "implementer"], ["verify", "Verify & repair", "verifier"], ["deliver", "Deliver", "verifier"]].map(([id, title, role]) => ({id, title, role}));
// The server's run_dashboard.PRODUCT_STAGES: the same ids and roles, the product's titles and lines.
const TITLES = ["Find the product", "The product contract", "Freeze the print", "Reduce step by step", "Check the print", "Deliver"];
const DOES = ["The host agent finds what the repository renders and how", "The commands and their output files are the contract",
  "The original's renders are recorded as the reference", "Authors reduce the original in place, unit by unit",
  "The candidate's renders are compared with the reference", "The last candidate that renders the same is handed over"];
const STAGES = ORDINARY.map((stage, n) => ({...stage, title: TITLES[n], does: DOES[n]}));
const ENDED = new Set(["succeeded", "completed_with_gaps", "delivered_with_failures", "failed", "cancelled"]);
const commands = (small = {}, film = {}) => [
  {id: "film-small", tier: "probe", outputs: ["out/film-384.mp4"], cpus: 8, gpus: 0, timeout: 900, frames: null, audio_units: null, picture: null, ...small},
  {id: "film", tier: "full", outputs: ["out/film.mp4", "out/film.wav"], cpus: null, gpus: 1, timeout: 3600, frames: null, audio_units: null, picture: null, ...film}];
const contract = (extra = {}) => ({commands: commands(), build_steps: 2, build_network: 1, match: null, trace: null, need_files: null, jitter: null,
  sealed: false, ...extra});
const sealed = contract({match: "tolerance", trace: "strace", need_files: 37, sealed: true,
  commands: commands({frames: 96, audio_units: 173, picture: "384x192"}, {frames: 2880, audio_units: 5184, picture: "3840x2160"}),
  jitter: {renders: 3, frames: 96, frames_differing: 4, largest_block_mean: 0.8, largest_pixel_step: 3, audio_units_differing: 0}});
const unit = (id, state, extra = {}) => ({id, label: id.slice(5), files: 3, depends_on: [], state, author_calls: state === "pending" ? 0 : 1,
  running: false, reverted_files: 0, ...extra});
const command = (id, tier, status, extra = {}) => ({id, tier, status, bytes_equal: status === "identical", seconds: 41.2, ...extra});
// A command the job drew at its freeze, as the server gives its row: the id, the tier and how the render compared.
const hidden = (id, status, extra = {}) => ({id, tier: "hidden", status, bytes_equal: null, seconds: null, ...extra});
const comparison = (id, tier, candidate, outcome, commands, extra = {}) => ({id, tier, candidate, match: "tolerance", status: "ok", outcome,
  seconds: 83, commands, ...extra});
const product = (extra = {}) => ({kind: "video", contract: sealed, units: [unit("unit-scene-a", "reduced", {author_calls: 2, reverted_files: 1}),
  unit("unit-scene-b", "unchanged"), unit("unit-shared-1", "authored"), unit("unit-driver", "pending", {running: true})],
  comparisons: [comparison("op-6", "probe", "candidate-1", "identical", [command("film-small", "probe", "identical")]),
    comparison("op-12", "probe", "candidate-3", "within_tolerance", [command("film-small", "probe", "within_tolerance")]),
    comparison("op-13", "full", "candidate-3", "different", [command("film", "full", "different")])],
  // (candidate-3's probe held and its full comparison did not: it is not good, and its row names that comparison.)
  comparisons_total: 3, last_good: "candidate-1", differing: {"candidate-3": {tier: "full", outcome: "different"}}, author_calls: 5,
  held: false, segments: {frozen: 5, checks: 2, outcomes: {identical: 1, different: 1}, running: false},
  locates: 1, reverts: 1, reference: {status: "ok", outcome: "done", seconds: 130, candidate: null},
  start: {status: "ok", outcome: "done", seconds: 2, candidate: "candidate-1"}, ...extra});
const phases = ["queued", "preparing", "product_reference", "product_start", "product_compare"];
const job = (status = "running", extra = {}) => ({job_id: "a".repeat(32), status, phase: phases[phases.length - 1], branch: "codex/nanolize-film",
  events: phases.map((phase, i) => ({phase, message: phase + " message", time: "2026-12-14T10:00:1" + i + "+00:00"})), ...extra});
/* A /api/run view of a product run, with the stage model the server computes for it. */
const view = (extra = {}, states = ["done", "done", "done", "done", "active", "pending"], current = 4) => {
  const shown = {project: "film", stages: {discover: {status: "done"}, scope: {status: "done"}}, events: [],
    review: {review_id: "b".repeat(32), status: "ready", public: false, unattended: true}, job: job(), product: product(),
    progress: {freeze: {worktree: true, checkpoint: {phase: "frozen", attempt: 0}}, limits: {max_attempts: 40, runner_timeout: 3600, job_timeout: 86400},
      counters: {author_attempts: 4, author_tokens: 52000}, attempts: []}, ...extra};
  shown.model = {stages: STAGES, states, current, terminal: Boolean(shown.job && ENDED.has(shown.job.status)), paused: false,
    event_stages: shown.job ? [1, 2, 2, 3, 4] : [], calls: [], loops: {repair: 0, optimize: 0}};
  return shown;
};
const stage = (shown, index) => dashboard.stageFlow(shown, dashboard.model(shown), index);
const lines = result => result.items.map(entry => [entry.label, entry.value || "", entry.status]);
const item = (result, label) => result.items.find(entry => entry.label === label);
const inChinese = run => { dashboard.setLocale("zh-CN"); flowUI.setLocale("zh-CN"); try { return run(); } finally { dashboard.setLocale("en"); flowUI.setLocale("en"); } };

test("stage 02 of a product run is the contract card, and has no selection", () => {
  const waiting = view({job: null, product: {kind: null, contract: contract()}}, ["done", "active", "pending", "pending", "pending", "pending"], 1);
  const before = stage(waiting, 1);
  assert.equal(before.now, "The host agent submits the contract: a product run has no selection.");
  assert.equal(before.embed, false, "no selection page is put under the stage");
  assert.deepEqual(lines(before), [["Review service", "local · serving", "done"], ["Commands", "1 probe · 1 full", "done"],
    ["Build steps", "2 · 1 with the network", "done"],
    ["Match", "known once the reference is frozen", "pending"], ["Trace", "known once the reference is frozen", "pending"], ["Job queued", "", "pending"]]);
  // (A command whose manifest names no processors says a dash for them, never a number.)
  assert.deepEqual(item(before, "Commands").criteria.map(row => row.label), [
    "film-small · probe · out/film-384.mp4 · CPUs: 8 · GPUs: 0 · at most 15 min",
    "film · full · out/film.mp4, out/film.wav · CPUs: — · GPUs: 1 · at most 60 min"]);
  // The card stays in sight: none of its items is folded away with what is done.
  assert.ok(before.items.slice(1, 5).every(entry => entry.stays && entry.plain));
  assert.doesNotMatch(JSON.stringify(before), /capabilit|Choose|Excluded|kept/i);
  // Once the reference is frozen the card says how renders are compared and that they were traced, and of each
  // command's reference the picture's size and its frames and audio units.
  const after = stage(view(), 1);
  assert.deepEqual(item(after, "Commands").criteria.map(row => row.label), [
    "film-small · probe · out/film-384.mp4 · CPUs: 8 · GPUs: 0 · at most 15 min · 384x192 · 96 frames · 173 audio units",
    "film · full · out/film.mp4, out/film.wav · CPUs: — · GPUs: 1 · at most 60 min · 3840x2160 · 2880 frames · 5184 audio units"]);
  assert.equal(after.now, "Contract submitted; the job owns the rest of the run.");
  assert.deepEqual(lines(after).slice(3), [["Match", "tolerance", "done"], ["Trace", "traced", "done"], ["Job queued", "job aaaaaaaa", "done"]]);
  assert.equal(after.chips, null, "no size target, no excluded capabilities");
  // A receipt that only says the run is a product run has no card yet.
  assert.deepEqual(lines(stage(view({job: null, product: {kind: null}}, ["done", "active", "pending", "pending", "pending", "pending"], 1), 1))
    .map(row => row[0]), ["Review service", "Job queued"]);
  assert.equal(dashboard.overall(waiting, dashboard.model(waiting)).label, "Submitting the contract");
  inChinese(() => assert.deepEqual(lines(stage(view(), 1)).slice(1, 5), [["命令", "1 条探测命令 · 1 条完整命令", "done"], ["构建步骤", "2 · 其中 1 步保留网络", "done"],
    ["比较方式", "容差", "done"], ["追踪", "已追踪", "done"]]));
  // Once the reference is frozen the card says how many hidden commands the job drew: they decide like the declared ones.
  const drawn = view({product: product({contract: {...sealed, hidden: 2}})});
  assert.equal(item(stage(drawn, 1), "Commands").value, "1 probe · 1 full · 2 hidden");
  assert.equal(item(stage(view({product: product({contract: {...sealed, hidden: 0}})}), 1), "Commands").value, "1 probe · 1 full");
  assert.equal(item(stage(drawn, 1), "Commands").criteria.length, 2, "the card names no hidden command");
  assert.match(item(stage(drawn, 1), "Commands").rule, /Every declared command decides in the end: the probe, every full render, and the hidden commands/);
  assert.doesNotMatch(item(stage(drawn, 1), "Commands").rule, /every full render has to be the same in the end/);
  inChinese(() => assert.equal(item(stage(drawn, 1), "命令").value, "1 条探测命令 · 1 条完整命令 · 2 条隐藏命令"));
});

test("stage 01 of a product run shows the host agent's own names, and its skipped steps as skipped", () => {
  const steps = [{id: "env", label: "Input branch", status: "done"}, {id: "evidence", label: "Render commands", status: "done"},
    {id: "graph", status: "skipped"}, {id: "manifest", label: "Product contract", status: "done"}, {id: "knowledge", status: "skipped"},
    {id: "bind", status: "skipped"}, {id: "plan", label: "Trial render, need set and units", status: "done"}, {id: "audit", status: "skipped"},
    {id: "doctor", label: "Runners and where the commands run", status: "done"}];
  const shown = view({stages: {discover: {status: "done", steps}, scope: {status: "done"}}});
  assert.deepEqual(lines(stage(shown, 0)), [["Input branch", "", "done"], ["Render commands", "", "done"], ["Structure index", "", "skipped"],
    ["Product contract", "", "done"], ["Behavior knowledge", "", "skipped"], ["Bind to the index", "", "skipped"],
    ["Trial render, need set and units", "", "done"], ["Readiness audit", "", "skipped"], ["Runners and where the commands run", "", "done"]]);
  // No step of it is failed, missing or not reported, and a named step carries no rule of the step whose id it borrows.
  assert.ok(stage(shown, 0).items.every(entry => ["done", "skipped"].includes(entry.status)));
  assert.equal(item(stage(shown, 0), "Product contract").rule, undefined);
  // The same rows of a run that is no product run are the fixed steps, with the agent's words beside them.
  const {product: _, ...plain} = shown;
  assert.deepEqual(lines(stage({...plain, model: {...plain.model, stages: ORDINARY}}, 0)).slice(0, 2),
    [["Test environment", "Input branch", "done"], ["Static evidence", "Render commands", "done"]]);
});

test("the product page distinguishes all tracked files from files observed in a render", () => {
  const fallback = view({product: product({contract: {...sealed, trace: "none", need_from: "tracked"}})});
  for (const index of [1, 2]) {
    const trace = item(stage(fallback, index), "Trace");
    assert.equal(trace.status, "skipped");
    assert.equal(trace.value, "All tracked files included (37 files)");
  }
  assert.equal(item(stage(fallback, 2), "Files the renders need"), undefined);
  inChinese(() => assert.equal(item(stage(fallback, 2), "追踪").value, "已纳入 Git 跟踪的全部文件（37 个文件）"));
  const older = view({product: product({contract: {...sealed, trace: "none"}})});
  assert.equal(item(stage(older, 1), "Trace").value, "not traced");
  const empty = view({product: product({contract: {...sealed, trace: "none", need_from: "tracked", need_files: 0}})});
  assert.equal(item(stage(empty, 1), "Trace").value, "All tracked files included (0 files)");
});

test("stage 03 says the reference renders, how they are compared and what the freeze placed", () => {
  const frozen = stage(view(), 2);
  assert.equal(frozen.now, "The original's renders are frozen as the reference.");
  assert.deepEqual(lines(frozen), [["Isolated worktree", "branch codex/nanolize-film", "done"], ["Reference renders", "done · 2 min", "done"],
    ["Match", "tolerance", "done"], ["Trace", "traced", "done"],
    ["The original against itself", "3 renders · 4 of 96 frames differ · largest block mean 0.8 · largest pixel step 3 · 0 audio units differ", "done"],
    ["Segments placed", "5", "done"], ["Files the renders need", "37 files", "done"], ["Frozen seals", "checkpoint frozen", "done"]]);
  // In exact mode the original's renders were the same: the sealed contract has no such numbers, and the stage no such item.
  assert.equal(item(stage(view({product: product({contract: {...sealed, match: "exact", jitter: null}})}), 2), "The original against itself"), undefined);
  // While the reference is rendered: the render runs, and nothing is known of the match yet.
  const live = stage(view({job: job("running", {phase: "product_reference"}), product: product({contract: contract(), reference: {status: "running"},
    segments: {frozen: null, checks: 0, outcomes: {}, running: false}}), progress: {freeze: {worktree: true}, limits: {}, counters: {}}},
    ["done", "done", "active", "pending", "pending", "pending"], 2), 2);
  assert.deepEqual(lines(live), [["Isolated worktree", "branch codex/nanolize-film", "done"], ["Reference renders", "", "active"],
    ["Match", "known once the reference is frozen", "pending"], ["Trace", "known once the reference is frozen", "pending"],
    ["Frozen seals", "", "pending"]]);
  assert.doesNotMatch(JSON.stringify(frozen), /baseline|leaf|Verification bundle|Authoring workspace/i);
});

test("stage 04 says the first candidate and each unit's state", () => {
  const reduced = stage(view({}, ["done", "done", "done", "active", "looped", "pending"], 3), 3);
  assert.equal(reduced.now, "An author is reducing 1 unit.");
  assert.deepEqual(lines(reduced), [["Budgets", "≤ 40 author calls · runner ≤ 60 min · job ≤ 1440 min", "done"],
    ["First candidate", "candidate-1 · the original's own files", "done"],
    ["Units", "1 reduced · 1 unchanged · 1 author call ended · 1 not started", "active"], ["Files put back", "1 times", "gap"]]);
  assert.deepEqual(item(reduced, "Units").criteria, [
    {status: "done", label: "unit-scene-a · reduced · 1 files put back"}, {status: "done", label: "unit-scene-b · unchanged"},
    {status: "done", label: "unit-shared-1 · author call ended"}, {status: "active", label: "unit-driver · not started · an author is working on it"}]);
  // Each author session that ended counts, as the units count them (a group of four authors is four): the page's
  // own count of a product run, not the checkpoint's counter of calls, which counts a group once.
  assert.deepEqual(reduced.chips, [["Completed author calls", "5 · 52,000 tokens"]]);
  assert.deepEqual(stage(view({product: product({author_calls: undefined})}), 3).chips, [["Completed author calls", "4 · 52,000 tokens"]]);
  assert.deepEqual(stage(view({product: product({author_calls: 0})}), 3).chips, [["Completed author calls", "0 · 52,000 tokens"]]);
  // A unit whose files changed and that did not become smaller is "changed", never "reduced".
  assert.deepEqual(dashboard.unitRows([unit("unit-driver", "changed", {original_tokens: 543, tokens: 575})]).map(row => [row.state, row.status, row.tokens]),
    [["changed", "done", "543 → 575 tokens"]]);
  assert.equal(item(stage(view({product: product({units: [unit("unit-a", "reduced"), unit("unit-b", "changed"), unit("unit-c", "changed")]})}), 3), "Units").value,
    "1 reduced · 2 changed");
  inChinese(() => assert.equal(dashboard.unitRows([unit("unit-driver", "changed")])[0].state, "有改动，没有变小"));
  assert.equal(reduced.rounds, null, "no table of attempt rounds: a product job's table is its units");
  assert.deepEqual(dashboard.unitRows(reduced.units).map(row => [row.id, row.files, row.state, row.status, row.calls, row.tokens]), [
    ["unit-scene-a · scene-a", "3", "reduced · 1 files put back", "done", "2", "—"], ["unit-scene-b · scene-b", "3", "unchanged", "done", "1", "—"],
    ["unit-shared-1 · shared-1", "3", "author call ended", "done", "1", "—"],
    ["unit-driver · driver", "3", "not started · an author is working on it", "active", "0", "—"]]);
  // Once the delivery measured them a unit says its tokens; a unit that was put back is marked.
  const measured = dashboard.unitRows([unit("unit-a", "reduced", {original_tokens: 1200, tokens: 800}), unit("unit-b", "reverted", {reverted_files: 3})]);
  assert.deepEqual(measured.map(row => [row.state, row.status, row.tokens]), [["reduced", "done", "1,200 → 800 tokens"], ["put back · 3 files put back", "gap", "—"]]);
  // Its candidates, each with how it was made and its newest comparison: the first is the original's own files, a
  // revert puts files back, and neither is shown by its code.
  const made = (id, by, mode, extra = {}) => ({id, current: false, selected: false, made: {by, mode, restored_from: null, parts: [], workspaces: []}, ...extra});
  const ledgered = view({}, ["done", "done", "done", "active", "looped", "pending"], 3);
  ledgered.progress.ledger = {head: {}, rounds: [], operations: [], questions: [], revisions: [], candidates: [
    made("candidate-1", "original", "product_start"), made("candidate-2", "author", "initial"),
    made("candidate-3", "revert", "product_revert", {current: true})]};
  assert.deepEqual(stage(ledgered, 3).made, [{id: "candidate-1 · Last good candidate", made: "the original's own files", compared: "probe · identical"},
    {id: "candidate-2", made: "author · Initial rewrite", compared: "—"},
    {id: "candidate-3 · current", made: "files put back from the last good candidate", compared: "full · different"}]);
  // A candidate's row says the comparison in which a render of it did not hold, whatever was compared after it: here
  // its full comparison differs and a probe compared later is identical.
  const later = view({product: product({comparisons: [comparison("op-13", "full", "candidate-3", "different", [command("film", "full", "different")]),
    comparison("op-14", "probe", "candidate-3", "identical", [command("film-small", "probe", "identical")])]})}, ["done", "done", "done", "active", "looped", "pending"], 3);
  later.progress.ledger = ledgered.progress.ledger;
  assert.deepEqual(stage(later, 3).made[2], {id: "candidate-3 · current", made: "files put back from the last good candidate", compared: "full · different"});
  // Without such a comparison a row says the candidate's newest one, as before; a record of another shape is not read.
  const held = view({product: product({differing: {"candidate-3": "full"}})}, ["done", "done", "done", "active", "looped", "pending"], 3);
  held.progress.ledger = ledgered.progress.ledger;
  assert.equal(stage(held, 3).made[2].compared, "full · different");
  const plain = view({product: product({differing: undefined, comparisons: [comparison("op-14", "probe", "candidate-3", "identical", [])]})},
    ["done", "done", "done", "active", "looped", "pending"], 3);
  plain.progress.ledger = ledgered.progress.ledger;
  assert.equal(stage(plain, 3).made[2].compared, "probe · identical");
  assert.deepEqual([dashboard.MODES.product_start, dashboard.MODES.product_revert], ["Start from the original", "Put files back"]);
  assert.equal(stage(ledgered, 3).candidates, undefined, "not the table of a job of checks: a product job has no retained checks");
  inChinese(() => assert.deepEqual(stage(ledgered, 3).made.map(row => row.made), ["原版自己的文件", "作者 · 初次重写", "从上一个合格的候选版本改回的文件"]));
  // Before any record of its units the stage says what it waits for, and shows no table.
  const early = stage(view({job: job("running", {events: [], phase: "product_reference"}), product: product({units: [], start: null, reverts: 0})},
    ["done", "done", "active", "pending", "pending", "pending"], 2), 3);
  assert.deepEqual([early.now, early.units, lines(early).map(row => row[0])], ["Waiting for the reference.", undefined, ["Budgets", "First candidate", "Units"]]);
  inChinese(() => assert.equal(item(stage(view(), 3), "单元").value, "1 已精简 · 1 没有改动 · 1 author 调用已结束 · 1 尚未开始"));
});

test("stage 05 says the last good candidate, the segment checks and each comparison", () => {
  const checked = stage(view(), 4);
  assert.deepEqual(lines(checked), [["Last good candidate", "candidate-1", "done"], ["Segment checks", "2 ended · identical: 1 · different: 1", "gap"],
    ["Probe comparison", "candidate-3 · within tolerance · tolerance mode · 83 s", "done"],
    ["Full comparison", "candidate-3 · different · tolerance mode · 83 s", "failed"], ["Differences located", "1 times", "done"]]);
  assert.deepEqual(item(checked, "Full comparison").criteria, [{label: "film · full · different · bytes differ · 41 s", status: "failed"}]);
  assert.deepEqual(item(checked, "Probe comparison").criteria, [{label: "film-small · probe · within tolerance · bytes differ · 41 s", status: "done"}]);
  assert.ok(item(checked, "Last good candidate").stays);
  assert.deepEqual(dashboard.comparisonRows(checked.comparisons).map(row => [row.id, row.tier, row.candidate, row.outcome, row.status, row.commands, row.time]), [
    ["op-6", "probe", "candidate-1", "identical", "done", "film-small identical bytes equal", "83 s"],
    ["op-12", "probe", "candidate-3", "within tolerance", "done", "film-small within tolerance bytes differ", "83 s"],
    ["op-13", "full", "candidate-3", "different", "failed", "film different bytes differ", "83 s"]]);
  // A comparison that runs is the stage's sentence, and its row has no outcome yet.
  const rendering = view({product: product({comparisons: [...product().comparisons, comparison("op-14", "full", "candidate-4", null, [], {status: "running", seconds: null})]})});
  assert.equal(stage(rendering, 4).now, "Rendering candidate-4 and comparing it with the reference (full).");
  assert.deepEqual([item(stage(rendering, 4), "Full comparison").status, dashboard.comparisonRows(rendering.product.comparisons)[3].outcome], ["active", "running"]);
  // Before a comparison and a good candidate: nothing is made up.
  const none = stage(view({product: product({comparisons: [], last_good: null, locates: 0, segments: {frozen: 5, checks: 0, outcomes: {}, running: false}})}), 4);
  // A job that made no segment check has no such item.
  assert.deepEqual(lines(none), [["Last good candidate", "none yet", "pending"], ["Probe comparison", "", "active"], ["Full comparison", "", "pending"]]);
  // One whose manifest declares no probe has no probe comparison either; a segment check that runs is shown.
  const fullOnly = contract({...sealed, commands: sealed.commands.filter(entry => entry.tier === "full")});
  const bare = product({contract: fullOnly, comparisons: [], last_good: null, locates: 0, segments: {frozen: 0, checks: 0, outcomes: {}, running: false}});
  assert.deepEqual(lines(stage(view({product: bare}), 4)).map(row => row[0]), ["Last good candidate", "Full comparison"]);
  assert.deepEqual(lines(stage(view({product: {...bare, segments: {frozen: 3, checks: 0, outcomes: {}, running: true}}}), 4)).map(row => row.slice(0, 3)),
    [["Last good candidate", "none yet", "pending"], ["Segment checks", "", "active"], ["Full comparison", "", "pending"]]);
  // In a stage that failed, the comparison that failed is the item that says so: neither "no good candidate yet" nor
  // an item of a step the job did not take is blamed in its place.
  const stoppedView = view({job: job("failed", {phase: "product_compare"}), product: {...bare,
    comparisons: [comparison("op-9", "full", "candidate-2", "different", [command("film", "full", "different")])], differing: {"candidate-2": {tier: "full", outcome: "different"}}}},
    ["done", "done", "done", "done", "failed", "pending"], 4);
  assert.deepEqual(lines(stage(stoppedView, 4)).map(row => [row[0], row[2]]), [["Last good candidate", "pending"], ["Full comparison", "failed"]]);
  // The sentence of the last good candidate claims nothing of what is delivered: a delivery on its owner's word hands
  // over a candidate that differs.
  assert.equal(item(checked, "Last good candidate").tells, "The newest candidate on which every render that was compared is the reference's: what does not hold is put back to it");
  assert.doesNotMatch(JSON.stringify(checked), /delivers no other/);
  assert.equal(none.comparisons, undefined);
  assert.doesNotMatch(JSON.stringify(checked), /Retained|Installation|Behavior acceptance|Next action|Token target/);
  // A comparison that rendered hidden commands: each by its id, its tier and how its render compared, and nothing else,
  // whatever its row holds. The full comparison is no longer "the one thing a delivery counts".
  const rows = [command("film", "full", "identical"), hidden("hidden-1", "identical"),
    hidden("hidden-2", "different", {bytes_equal: false, seconds: 12.5, frames: 96, audio_units: 173, picture: "384x192", outputs: 2})];
  const drawn = stage(view({product: product({comparisons: [comparison("op-15", "full", "candidate-4", "different", rows)]})}), 4);
  assert.deepEqual(item(drawn, "Full comparison").criteria, [{label: "film · full · identical · bytes equal · 41 s", status: "done"},
    {label: "hidden-1 · hidden · identical", status: "done"}, {label: "hidden-2 · hidden · different", status: "failed"}]);
  assert.equal(dashboard.comparisonRows(drawn.comparisons)[0].commands, "film identical bytes equal; hidden-1 identical; hidden-2 different");
  assert.match(item(drawn, "Full comparison").rule, /A delivery counts every declared command: the probe, every full render and the hidden commands/);
  assert.doesNotMatch(JSON.stringify([drawn.items, dashboard.comparisonRows(drawn.comparisons)]), /the one thing a delivery counts|384x192|173|12\.5|bytes differ/);
  // A row whose tier is none the page knows may be a hidden command's that lost its tier: it says its id and how its
  // render compared, and no number, whatever it holds. Only a probe's or a full command's row shows its numbers.
  const loud = {bytes_equal: false, seconds: 12.5, frames: 96, audio_units: 173, picture: "384x192", outputs: 2};
  const lost = [command("film", "full", "identical"), {id: "hidden-3", status: "different", ...loud}, {id: "hidden-4", tier: "segment", status: "identical", ...loud},
    {id: "hidden-5", tier: null, status: "different", ...loud}];
  const odd = stage(view({product: product({comparisons: [comparison("op-16", "full", "candidate-4", "different", lost)]})}), 4);
  assert.deepEqual(item(odd, "Full comparison").criteria.map(row => row.label), ["film · full · identical · bytes equal · 41 s", "hidden-3 · different",
    "hidden-4 · segment · identical", "hidden-5 · different"]);
  assert.equal(dashboard.comparisonRows(odd.comparisons)[0].commands, "film identical bytes equal; hidden-3 different; hidden-4 identical; hidden-5 different");
  assert.doesNotMatch(JSON.stringify([odd.items, dashboard.comparisonRows(odd.comparisons)]), /384x192|173|12\.5|bytes differ|96 frames/);
  inChinese(() => assert.deepEqual(item(stage(view({product: product({comparisons: [comparison("op-15", "full", "candidate-4", "different", rows)]})}), 4), "完整比较")
    .criteria.map(row => row.label).slice(1), ["hidden-1 · 隐藏 · 完全相同", "hidden-2 · 隐藏 · 不同"]));
});

const delivered = (extra = {}) => ({kind: "video", match: "tolerance",
  commands: [command("film-small", "probe", "within_tolerance", {frames: 96, audio_units: 173, picture: "384x192", outputs: 1}),
    command("film", "full", "identical", {frames: 2880, audio_units: null, picture: "3840x2160", outputs: 2, seconds: 5400})],
  original_jitter: {renders: 3, frames: 96, frames_differing: 4, largest_block_mean: 0.8, largest_pixel_step: 3, audio_units_differing: 0},
  // (Under the names a delivery writes: the frames and the comparison's own largest figures.)
  candidate_difference: {commands: 1, frames: 96, frames_differing: 4, largest_mean: 0.6, largest_step: 2},
  // What the pass within tolerance was held to: both sides' largest figure of each measure.
  tolerance: {factor: 1.5, commands: 1, original: {mean: 0.31, step: 2, rms: 0.004, peak: 0.02}, candidate: {mean: 0.44, step: 5, rms: 0.003, peak: 0.02}},
  units: [{id: "unit-scene-a", original_tokens: 1200, tokens: 800, state: "reduced", reverted_files: 1},
    {id: "unit-scene-b", original_tokens: 500, tokens: 500, state: "unchanged", reverted_files: 0}],
  size: {original_tokens: 20000, need_tokens: 9000, delivered_tokens: null, new_files: null, new_tokens: null},
  not_held: ["Nothing but the declared commands was compared.", "Other node kinds were not rendered on."],
  left_out: {files: 12, by_directory: {tools: 5, "backend/old": 7}}, ...extra});
const ended = (status, said, result = {}) => view({job: job(status, {phase: "completed", result: {summary: "Tolerance mode: every declared render is within the original's own tolerance.",
  mode: "product", product: said, publication_status: "not_requested", report_site: {status: "generated"},
  size: {total_tokens: 6000, baseline_tokens: 20000, retained_percent: 30}, ...result}})},
  status === "succeeded" ? Array(6).fill("done") : ["done", "done", "done", "done", "gap", "gap"], 5);

test("stage 06 says what the delivery says of each declared command, what it does not hold and what it left out", () => {
  const shown = ended("succeeded", delivered()), result = stage(shown, 5);
  assert.equal(result.now, "Tolerance mode: every declared render is within the original's own tolerance.");
  assert.deepEqual(lines(result), [["Outcome: Succeeded", "", "done"],
    ["Declared commands", "tolerance mode · 2 of 2 declared renders are the reference's", "done"],
    ["Within tolerance", "1 commands · at most 1.5 times the original's own differences · mean difference of a 16 by 16 block of a frame, in levels of 256: "
      + "the original's own renders 0.31 · the delivered code 0.44; root mean square of the difference over a stretch of sound, of full scale: "
      + "the original's own renders 0.004 · the delivered code 0.003", "done"],
    ["The original against itself", "3 renders · 4 of 96 frames differ · largest block mean 0.8 · largest pixel step 3 · 0 audio units differ", "done"],
    ["The delivered code against the reference", "1 commands · 4 of 96 frames differ · largest frame mean 0.6 · largest pixel step 2", "done"],
    ["Code size", "needed by the renders 9,000 → delivered — tokens · whole original 20,000", "gap"], ["Units", "1 reduced · 1 unchanged", "done"],
    ["Not held", "2 statements", "skipped"], ["Files left out", "12 files", "skipped"], ["Report site", "generated", "done"],
    ["Source branch publication", "codex/nanolize-film · not requested", "skipped"]]);
  assert.deepEqual(item(result, "Outcome: Succeeded").criteria, [{label: "Every declared render is the reference's", status: "done"},
    {label: "Code size measured", status: "done"}]);
  assert.deepEqual(item(result, "Declared commands").criteria.map(row => row.label), [
    "film-small · probe · within tolerance · bytes differ · 96 frames · 173 audio units · 384x192 · 41 s",
    "film · full · identical · bytes equal · 2880 frames · 3840x2160 · 90 min"]);
  assert.deepEqual(item(result, "Not held").criteria.map(row => row.label), delivered().not_held);
  assert.deepEqual(item(result, "Files left out").criteria.map(row => row.label), ["tools: 5 files", "backend/old: 7 files"]);
  // The files a delivery holds that the original does not have, where it counted them.
  const added = size => item(stage(ended("succeeded", delivered({size: {original_tokens: 20000, need_tokens: 9000, delivered_tokens: 6000, ...size}})), 5), "Code size").value;
  assert.deepEqual([added({new_files: 2, new_tokens: 310}), added({new_files: 0, new_tokens: null}), added({})], [
    "needed by the renders 9,000 → delivered 6,000 tokens · 66.7% of what the renders need · new files: 2 (310 tokens) · whole original 20,000",
    "needed by the renders 9,000 → delivered 6,000 tokens · 66.7% of what the renders need · new files: 0 · whole original 20,000",
    "needed by the renders 9,000 → delivered 6,000 tokens · 66.7% of what the renders need · whole original 20,000"]);
  // A number the delivery's records do not hold is a dash, never a zero; a delivery with nothing to say of a part has no item of it.
  const bare = stage(ended("succeeded", delivered({original_jitter: null, candidate_difference: null, tolerance: null, units: [], size: null, not_held: [], left_out: null,
    commands: [command("film", "full", "identical")]})), 5);
  assert.deepEqual(lines(bare).map(row => row[0]), ["Outcome: Succeeded", "Declared commands", "Report site", "Source branch publication"]);
  // The top of the page: how the renders compared, before the size.
  assert.deepEqual(dashboard.resultFacts(shown).map(fact => [fact.label, fact.value]), [
    ["Renders", "tolerance mode · 2 of 2 declared renders are the reference's"], ["Units", "1 reduced · 1 unchanged"],
    ["Size", "needed by the renders 9,000 → delivered — tokens · whole original 20,000"]]);
  assert.doesNotMatch(JSON.stringify(result), /Behavior checks|Installation|Obligation|baseline/);
  // The stage's sentence is the result's own summary, word for word: its first line is the result's.
  const first = "Tolerance mode: every render of the delivered code is identical to the original's or within 1.5 times the original's own differences "
    + "(2 commands, 1 within tolerance): the original's own renders differ by at most 0.31, the delivered code's from the original by at most 0.44 "
    + "(the mean difference of a 16 by 16 block of a frame, in levels of 256).";
  assert.equal(stage(ended("succeeded", delivered(), {summary: first + " Code size is reported separately."}), 5).now, first + " Code size is reported separately.");
});

test("stage 06 says of each side's differences what the record counted, of the picture and of the sound", () => {
  // The record of a real run whose frames are the same in every render and whose sound is not: the page says the
  // sound's count beside "0 frames differ", for the delivered code as for the original's own renders.
  const heard = delivered({commands: [command("advanced-video", "full", "within_tolerance", {bytes_equal: false})],
    original_jitter: {audio_units: 1292, audio_units_differing: 1292, frames: 900, frames_differing: 0, largest_block_mean: 0, largest_pixel_step: 0,
      largest_sound_peak: 0.7684866014759543, largest_sound_rms: 0.17869419730863004, renders: 3},
    candidate_difference: {audio_units_differing: 1292, commands: 1, frames: 900, frames_differing: 0, largest_mean: 0.0, largest_step: 0}});
  const shown = stage(ended("succeeded", heard), 5);
  assert.equal(item(shown, "The original against itself").value,
    "3 renders · 0 of 900 frames differ · largest block mean 0 · largest pixel step 0 · 1292 of 1292 audio units differ · largest sound rms 0.179 · largest sound peak 0.768");
  assert.equal(item(shown, "The delivered code against the reference").value,
    "1 commands · 0 of 900 frames differ · largest frame mean 0 · largest pixel step 0 · 1292 audio units differ");
  assert.equal(item(shown, "The delivered code against the reference").status, "done");
  // Each number is said where the record holds it and not otherwise; what is no number is not said.
  assert.equal(dashboard.differenceText({commands: 2, audio_units_differing: 7}), "2 commands · 7 audio units differ");
  assert.equal(dashboard.differenceText({frames_differing: 4, largest_block_mean: "0.6", largest_sound_rms: null, frames_outside: 3}), "4 frames differ");
  assert.equal(dashboard.differenceText({}), "");
  inChinese(() => assert.equal(item(stage(ended("succeeded", heard), 5), "交付的代码与基准相比").value,
    "1 条命令 · 900 帧中有 0 帧不同 · 最大帧均值 0 · 最大像素差 0 · 1292 个音频单元不同"));
});

test("stage 06 gives both figures of one measure where the delivery passed within tolerance, and none where no tolerance was used", () => {
  const within = item(stage(ended("succeeded", delivered()), 5), "Within tolerance");
  assert.deepEqual([within.status, within.stays, within.plain, within.key], ["done", true, true, "tolerance"]);
  // One line a measure, with both sides' figure: the pair is never made of two measures.
  assert.deepEqual(within.criteria, [
    {label: "mean difference of a 16 by 16 block of a frame, in levels of 256: the original's own renders 0.31 · the delivered code 0.44", status: "done"},
    {label: "largest step of one pixel, in levels of 256: the original's own renders 2 · the delivered code 5", status: "done"},
    {label: "root mean square of the difference over a stretch of sound, of full scale: the original's own renders 0.004 · the delivered code 0.003", status: "done"},
    {label: "peak of the difference over a stretch of sound, of full scale: the original's own renders 0.02 · the delivered code 0.02", status: "done"}]);
  const said = extra => item(stage(ended("succeeded", delivered(extra)), 5), "Within tolerance");
  // A film whose frames are the same in every render and whose sound is not (the figures of a real run): the item says
  // the sound's pair, which names the sound, and not the picture's two zeros; every measure still has its line.
  const heard = said({tolerance: {factor: 1.5, commands: 1, original: {mean: 0, step: 0, rms: 0.17869419730863004, peak: 0.7684866014759543},
    candidate: {mean: 0, step: 0, rms: 0.15970709127374552, peak: 0.7365032201306716}}});
  assert.equal(heard.value, "1 commands · at most 1.5 times the original's own differences · root mean square of the difference over a stretch of sound, of full scale: "
    + "the original's own renders 0.179 · the delivered code 0.16");
  assert.deepEqual(heard.criteria.map(row => row.label.split(":")[0]), ["mean difference of a 16 by 16 block of a frame, in levels of 256",
    "largest step of one pixel, in levels of 256", "root mean square of the difference over a stretch of sound, of full scale",
    "peak of the difference over a stretch of sound, of full scale"]);
  // The other way round the picture's pair alone; where no measure differs, the first that both sides have.
  assert.match(said({tolerance: {factor: 1.5, commands: 1, original: {mean: 0.31, rms: 0}, candidate: {mean: 0.44, rms: 0}}}).value,
    /differences · mean difference [^;]*0\.31 · the delivered code 0\.44$/);
  assert.match(said({tolerance: {factor: 1.5, commands: 1, original: {mean: 0, rms: 0}, candidate: {mean: 0, rms: 0}}}).value,
    /differences · mean difference [^;]*the original's own renders 0 · the delivered code 0$/);
  // A measure that differs on the one side that has it is said before one whose two figures are zero.
  assert.match(said({tolerance: {factor: 1.5, commands: 1, original: {mean: 0, rms: 0.2}, candidate: {mean: 0}}}).value,
    /differences · root mean square [^;]*the original's own renders 0\.2 · the delivered code —$/);
  // A film whose picture was not measured: the sound's pair is said first. A figure one side lacks is a dash, never zero.
  assert.equal(said({tolerance: {factor: 2, commands: 3, original: {rms: 0.004}, candidate: {rms: 0.003, peak: 0.01}}}).value,
    "3 commands · at most 2 times the original's own differences · root mean square of the difference over a stretch of sound, of full scale: "
    + "the original's own renders 0.004 · the delivered code 0.003");
  assert.deepEqual(said({tolerance: {factor: 2, commands: 3, original: {rms: 0.004}, candidate: {rms: 0.003, peak: 0.01}}}).criteria.map(row => row.label)[1],
    "peak of the difference over a stretch of sound, of full scale: the original's own renders — · the delivered code 0.01");
  // Where only one side has the picture's figure and both have the sound's, the first line is the sound's pair.
  assert.match(said({tolerance: {factor: 1.5, commands: 1, original: {mean: 0.31, rms: 0.004}, candidate: {rms: 0.003}}}).value, /root mean square .*0\.004 · the delivered code 0\.003$/);
  // What is not on record is said to be not on record: the multiple, and the figures.
  assert.equal(said({tolerance: {commands: 1, original: {mean: 0.31}, candidate: {mean: 0.44}}}).value,
    "1 commands · the allowed multiple of the original's own differences is not on record · mean difference of a 16 by 16 block of a frame, in levels of 256: "
    + "the original's own renders 0.31 · the delivered code 0.44");
  const empty = said({tolerance: {factor: 1.5, commands: 1, original: {}, candidate: {}}});
  assert.deepEqual([empty.value, empty.criteria], ["1 commands · at most 1.5 times the original's own differences · the figures it was held to are not on record", undefined]);
  for (const none of [null, undefined, "0.31", [0.31]]) {
    const unsaid = said({tolerance: none});
    assert.deepEqual([unsaid.status, unsaid.value], ["skipped", "the figures it was held to are not on record"], String(none));
  }
  // Only the four measures are lines, and only numbers are figures.
  assert.deepEqual(dashboard.toleranceView(delivered({tolerance: {factor: "1.5", commands: "1", digest: "d".repeat(64),
    original: {mean: "/private/x", largest_block_mean: 0.8, step: 2}, candidate: {mean: {path: "/private"}, step: 5, argv: ["--secret"]}}})),
    {factor: null, commands: null, rows: [{name: "step", both: true, differs: true, text: "largest step of one pixel, in levels of 256: the original's own renders 2 · the delivered code 5"}],
     said: [{name: "step", both: true, differs: true, text: "largest step of one pixel, in levels of 256: the original's own renders 2 · the delivered code 5"}]});
  // No tolerance was used where no command is within tolerance, and none in exact mode: no such item, whatever the record holds.
  const equal = delivered({commands: [command("film-small", "probe", "identical"), command("film", "full", "identical")]});
  assert.equal(item(stage(ended("succeeded", equal), 5), "Within tolerance"), undefined);
  assert.equal(dashboard.toleranceView(equal), null);
  assert.equal(dashboard.toleranceView({...delivered(), match: "exact"}), null);
  assert.equal(item(stage(ended("succeeded", {...equal, match: "exact"}), 5), "Within tolerance"), undefined);
  // The counts of each side's differences are items of their own, and neither rule calls them a pair or the tolerance.
  const whole = stage(ended("succeeded", delivered()), 5);
  assert.equal(item(whole, "The original against itself").rule, "What the job counted among the renders of the unchanged original: the tolerance is made from these renders");
  assert.equal(item(whole, "The delivered code against the reference").rule,
    "What the job counted of the delivered code's renders against the reference: other measures than the original's own, and no pair with them");
  inChinese(() => {
    const shown = item(stage(ended("succeeded", delivered()), 5), "在容差之内通过");
    assert.equal(shown.value, "1 条命令 · 不超过原版自身差异的 1.5 倍 · 一帧里 16×16 像素块的平均差异（以 256 级计）：原版自身的几次渲染 0.31 · 交付的代码 0.44"
      + "；一段声音差异的均方根（相对满刻度）：原版自身的几次渲染 0.004 · 交付的代码 0.003");
    assert.equal(shown.criteria[2].label, "一段声音差异的均方根（相对满刻度）：原版自身的几次渲染 0.004 · 交付的代码 0.003");
  });
});

test("every declared command decides a delivery on the page: a probe and a hidden command as a full one", () => {
  // Before: only commands of the tier full were counted, so a probe that differed left the criterion standing.
  const all = [command("film-small", "probe", "identical", {frames: 96, audio_units: 173, picture: "384x192", outputs: 1}),
    command("film", "full", "identical", {frames: 2880, audio_units: null, picture: "3840x2160", outputs: 2, seconds: 5400}), hidden("hidden-1", "identical"), hidden("hidden-2", "identical")];
  const good = stage(ended("succeeded", delivered({commands: all, tolerance: null})), 5);
  assert.deepEqual(lines(good)[1], ["Declared commands", "tolerance mode · 4 of 4 declared renders are the reference's · 2 of them hidden", "done"]);
  // A hidden command is shown by its id, its tier and how its render compared: no bytes, no time, no picture, no counts.
  assert.deepEqual(item(good, "Declared commands").criteria.map(row => row.label), [
    "film-small · probe · identical · bytes equal · 96 frames · 173 audio units · 384x192 · 41 s",
    "film · full · identical · bytes equal · 2880 frames · 3840x2160 · 90 min", "hidden-1 · hidden · identical", "hidden-2 · hidden · identical"]);
  const loud = hidden("hidden-1", "identical", {bytes_equal: true, seconds: 12.5, frames: 77, audio_units: 55, picture: "640x360", outputs: 3});
  const told = item(stage(ended("succeeded", delivered({commands: [all[1], loud], tolerance: null})), 5), "Declared commands");
  assert.deepEqual(told.criteria.map(row => row.label)[1], "hidden-1 · hidden · identical");
  assert.deepEqual(dashboard.resultFacts(ended("succeeded", delivered({commands: all, tolerance: null})))[0],
    {label: "Renders", value: "tolerance mode · 4 of 4 declared renders are the reference's · 2 of them hidden",
     note: "held for the declared commands, on the node kind the reference was frozen on, and for nothing else"});
  // Each tier decides: with one command of it that differs the criterion does not hold and the item is failed; with one
  // not compared the item is a gap.
  for (const [at, tier] of [[0, "probe"], [1, "full"], [2, "hidden"]]) {
    const differing = all.map((row, n) => n === at ? {...row, status: "different"} : row);
    const shown = ended("delivered_with_failures", delivered({commands: differing, tolerance: null}), {acceptance: {gaps: ["product_not_identical"]}});
    assert.equal(dashboard.productCriteria(shown.job.result)[0].ok, false, tier);
    assert.deepEqual(lines(stage(shown, 5))[1], ["Declared commands", "tolerance mode · 3 of 4 declared renders are the reference's · 2 of them hidden", "failed"], tier);
    assert.equal(item(stage(shown, 5), "Outcome: Delivered with failures").criteria[0].status, "gap", tier);
    const open = ended("completed_with_gaps", delivered({commands: all.map((row, n) => n === at ? {...row, status: "not_compared"} : row), tolerance: null}),
      {acceptance: {gaps: ["product_not_compared"]}});
    assert.deepEqual([dashboard.productCriteria(open.job.result)[0].ok, item(stage(open, 5), "Declared commands").status], [false, "gap"], tier);
  }
  // Under an exact match a render within tolerance does not hold the product: the criterion fails and its line is marked.
  const exact = ended("delivered_with_failures", delivered({match: "exact", tolerance: null, commands: [command("film", "full", "within_tolerance")]}),
    {acceptance: {gaps: ["product_not_identical"]}});
  assert.equal(dashboard.productCriteria(exact.job.result)[0].ok, false);
  assert.deepEqual([item(stage(exact, 5), "Declared commands").status, item(stage(exact, 5), "Declared commands").value, item(stage(exact, 5), "Declared commands").criteria[0].status],
    ["failed", "exact mode · 0 of 1 declared renders are the reference's", "failed"]);
  assert.deepEqual([dashboard.heldRender("within_tolerance", "tolerance"), dashboard.heldRender("within_tolerance", "exact"), dashboard.heldRender("within_tolerance", null),
    dashboard.heldRender("identical", null), dashboard.heldRender("different", "tolerance")], [true, false, false, true, false]);
  inChinese(() => assert.deepEqual(lines(stage(ended("succeeded", delivered({commands: all, tolerance: null})), 5))[1],
    ["声明的命令", "容差模式 · 4 条声明的命令中有 4 条的渲染结果与基准相同 · 其中 2 条是隐藏命令", "done"]));
});

test("the size of a product run is counted by one ruler: what the renders need against what is delivered, and no other number", () => {
  // The need set (the units' files in the original) against the delivered code (the same files and the new ones). The
  // page's own percent is of these two, never of the whole original; a number the delivery does not hold is a dash.
  const size = {original_tokens: 20000, need_tokens: 9000, delivered_tokens: 6310, new_files: 2, new_tokens: 310};
  assert.equal(dashboard.productSizeText(size), "needed by the renders 9,000 → delivered 6,310 tokens · 70.1% of what the renders need · new files: 2 (310 tokens) · whole original 20,000");
  assert.equal(dashboard.productSizeText({original_tokens: null, need_tokens: 9000, delivered_tokens: 6000, new_files: null, new_tokens: 310}),
    "needed by the renders 9,000 → delivered 6,000 tokens · 66.7% of what the renders need · whole original —");
  assert.equal(dashboard.productSizeText({original_tokens: 20000, need_tokens: null, delivered_tokens: 6000}), "needed by the renders — → delivered 6,000 tokens · whole original 20,000");
  assert.equal(dashboard.productSizeText({original_tokens: 20000, need_tokens: 0, delivered_tokens: 0}), "needed by the renders 0 → delivered 0 tokens · whole original 20,000");
  assert.equal(dashboard.productSizeText({}), "needed by the renders — → delivered — tokens · whole original —");
  // The top of a finished run and stage 06 say this line and no other size: whatever the result's own size says (a split
  // into source and configuration, a share of another base, the parts of a job of checks), none of it is drawn.
  const loud = {size: {metric: "tokens", total_tokens: 8888, baseline_tokens: 7777, retained_percent: 44.4, source_tokens: 5900, configuration_tokens: 123, complete: true},
    repository_size: {total_tokens: 4444, baseline_tokens: 5555, retained_percent: 80}, size_parts: {rewritten: {original_tokens: 3333, delivered_tokens: 2222}}};
  const shown = ended("succeeded", delivered({size}), loud);
  assert.deepEqual(dashboard.resultFacts(shown).map(fact => [fact.label, fact.value]), [
    ["Renders", "tolerance mode · 2 of 2 declared renders are the reference's"], ["Units", "1 reduced · 1 unchanged"],
    ["Size", "needed by the renders 9,000 → delivered 6,310 tokens · 70.1% of what the renders need · new files: 2 (310 tokens) · whole original 20,000"]]);
  assert.deepEqual(lines(stage(shown, 5)).find(row => row[0] === "Code size"),
    ["Code size", "needed by the renders 9,000 → delivered 6,310 tokens · 70.1% of what the renders need · new files: 2 (310 tokens) · whole original 20,000", "done"]);
  const all = [0, 1, 2, 3, 4, 5].map(index => JSON.stringify(stage(shown, index).items)).join("\n") + JSON.stringify(dashboard.resultFacts(shown));
  assert.doesNotMatch(all, /8,888|7,777|44\.4|5,900|4,444|5,555|3,333|2,222|Rewritten part|Whole repository|Where the tokens went|Size, part by part|of the original's/);
  // A delivery that says nothing of its size has no line of it, and no size of another kind stands in.
  assert.deepEqual(dashboard.resultFacts(ended("succeeded", delivered({size: null}), loud)).map(fact => fact.label), ["Renders", "Units"]);
  inChinese(() => assert.equal(dashboard.productSizeText(size), "渲染需要的 9,000 → 交付 6,310 token · 为渲染所需的 70.1% · 新增文件：2（310 token） · 整个原版 20,000"));
  // A run without a product says its size as it always did.
  const ordinary = JSON.parse(JSON.stringify(ended("succeeded", delivered(), {size: {total_tokens: 6000, baseline_tokens: 20000, retained_percent: 30}})));
  delete ordinary.job.result.product;
  assert.deepEqual(dashboard.resultFacts(ordinary).map(fact => [fact.label, fact.value]), [["Size", "6,000 tokens · 30% of the original's 20,000"]]);
});

test("no stage of a product run names a size target: no item, no gap and no note of a token target or a budget status", () => {
  // A product job has no size target. A result of an earlier form that states one (met, unmet, advisory) shows none of it.
  const stated = {budget_status: "unmet", size_target_policy: "advisory",
    size: {total_tokens: 6000, baseline_tokens: 20000, retained_percent: 30, source_tokens: 5900, configuration_tokens: 100, target_tokens: 10000, target_percent: 50, target_met: false}};
  // (The one sentence that says so, under the code size, is the only place the words stand.)
  const none = ["A product run has no size target", "产物模式的运行没有规模目标"];
  const all = shown => none.reduce((text, sentence) => text.replaceAll(sentence, ""),
    [0, 1, 2, 3, 4, 5].map(index => JSON.stringify(stage(shown, index))).join("\n") + JSON.stringify(dashboard.resultFacts(shown))
    + JSON.stringify(dashboard.endNote(shown)) + JSON.stringify(dashboard.outcomeCriteria(shown, dashboard.model(shown))));
  for (const [status, result] of [["succeeded", stated], ["completed_with_gaps", {...stated, acceptance: {gaps: ["code_size_not_measured"]}}],
    ["delivered_with_failures", {...stated, acceptance: {gaps: ["product_not_identical"]}}]]) {
    const text = all(ended(status, delivered(), result));
    assert.doesNotMatch(text, /Token target|token target|size target|advisory|budget_status|target_met|\bunmet\b|10,000|target \d/i, status);
    inChinese(() => assert.doesNotMatch(all(ended(status, delivered(), result)), /规模目标|token 目标|仅供参考/, status));
  }
  assert.equal(item(stage(ended("succeeded", delivered({size: {original_tokens: 20000, need_tokens: 9000, delivered_tokens: 6000}})), 5), "Code size").rule,
    "One ruler on both sides: the files of the units, every text file counted, and the files the delivery added. "
    + "The percent is the delivered code's share of what the renders need. A product run has no size target");
  // The item "Token target (advisory)" is a job of checks' (stage 05 of a run without a product). A result that holds a
  // product block never has it, even where the view says nothing else of a product; an ordinary result keeps it exactly.
  const {product: _, ...plain} = ended("completed_with_gaps", delivered(), stated);
  const ordinaryStages = {...plain, model: {...plain.model, stages: ORDINARY}};
  assert.equal(item(stage(ordinaryStages, 4), "Token target (advisory)"), undefined);
  const ordinary = JSON.parse(JSON.stringify(ordinaryStages));
  delete ordinary.job.result.product;
  const target = item(stage(ordinary, 4), "Token target (advisory)");
  assert.deepEqual([target.status, target.value, target.rule], ["gap", "6,000 tokens · 30.0% of original · target 50%", "Reported separately; a miss never drops features or stops repairs"]);
  // Nothing else of that stage differs between the two: the item is the one thing a product block takes away.
  assert.deepEqual(lines(stage(ordinary, 4)).filter(row => row[0] !== "Token target (advisory)"), lines(stage(ordinaryStages, 4)));
  assert.equal(lines(stage(ordinary, 4)).length, lines(stage(ordinaryStages, 4)).length + 1);
});

test("a delivery whose declared render differs, or was not compared, says so in its criteria and its note", () => {
  const differs = ended("delivered_with_failures", delivered({commands: [command("film", "full", "different")]}),
    {acceptance: {gaps: ["product_not_identical"]}});
  const failed = stage(differs, 5);
  assert.deepEqual(item(failed, "Outcome: Delivered with failures").criteria, [{label: "Every declared render is the reference's", status: "gap"},
    {label: "Code size measured", status: "done"}]);
  assert.equal(item(failed, "Declared commands").status, "failed");
  const open = ended("completed_with_gaps", delivered({commands: [command("film", "full", "not_compared", {bytes_equal: null})]}),
    {acceptance: {gaps: ["product_not_compared", "code_size_not_measured", "candidate_not_selected"]}});
  assert.equal(item(stage(open, 5), "Declared commands").status, "gap");
  assert.deepEqual(item(stage(open, 5), "Outcome: Completed with gaps").criteria.map(row => [row.label, row.status]), [
    ["Every declared render is the reference's", "gap"], ["Code size measured", "gap"], ["Candidate not selected", "gap"]]);
  assert.deepEqual(dashboard.endNote(open), {quiet: false,
    text: "Acceptance criteria not confirmed: Every declared render is the reference's, Code size measured. Recorded by the delivery as a gap: Candidate not selected."});
  assert.deepEqual([dashboard.GAPS.product_not_identical, dashboard.GAPS.product_not_compared],
    ["A declared render is not the reference's", "A declared render was not compared on the delivered code"]);
  // A product run whose delivery holds no readable record of its renders is drawn as that: never with the criteria of
  // a job of checks (behavior checks, a baseline, an obligation ledger, an installation), which it has none of.
  for (const lost of [undefined, null, "lost", 7]) {
    const unread = ended("succeeded", delivered());
    unread.job.result.product = lost;
    const criteria = dashboard.outcomeCriteria(unread, dashboard.model(unread));
    assert.deepEqual(criteria.map(criterion => [criterion.label, criterion.ok]), [["The delivery's record of its renders can be read", false]], String(lost));
    assert.deepEqual(item(stage(unread, 5), "Outcome: Succeeded").criteria, [{label: "The delivery's record of its renders can be read", status: "gap"}]);
    assert.doesNotMatch(JSON.stringify(stage(unread, 5).items), /Behavior checks|baseline|Obligation|Installation/);
  }
  // (Known by the run's own card, or by the result's mode where the card is not there.)
  const modeless = ended("succeeded", delivered());
  delete modeless.job.result.product;
  delete modeless.job.result.mode;
  assert.equal(dashboard.outcomeCriteria(modeless, dashboard.model(modeless))[0].label, "The delivery's record of its renders can be read");
  const cardless = ended("succeeded", delivered());
  delete cardless.product;
  delete cardless.job.result.product;
  assert.equal(dashboard.outcomeCriteria(cardless, dashboard.model(cardless))[0].label, "The delivery's record of its renders can be read");
  // The criteria of a run that is no product run are the ones every other run has.
  const ordinary = ended("succeeded", delivered());
  delete ordinary.product;
  delete ordinary.job.result.product;
  delete ordinary.job.result.mode;
  assert.equal(dashboard.outcomeCriteria(ordinary, dashboard.model(ordinary))[0].label, "Behavior checks passed");
});

test("the flow of a product run is drawn under the product's stage names, and any other run's under the catalog's", () => {
  const catalog = {schema_version: 1, stages: ORDINARY.map(entry => ({...entry, does: "what " + entry.id + " is for"})), layers: [], actors: [],
    tools: {compare_product: {stage: "verify", actor: "verifier", moves: true, query: false, title: "Compare the product"}}, host_steps: {env: "Test environment"}};
  const named = dashboard.runCatalog(catalog, view());
  assert.deepEqual(named.stages.map(entry => [entry.id, entry.title, entry.does]), STAGES.map(entry => [entry.id, entry.title, entry.does]));
  assert.equal(catalog.stages[1].title, "Select scope", "the served catalog is left as it is");
  const {product: _, ...plain} = view();
  assert.equal(dashboard.runCatalog(catalog, {...plain, model: {...plain.model, stages: ORDINARY}}), catalog);
  assert.equal(dashboard.runCatalog(null, view()), null);
  // A step of a product job's own tools: the tier tells its comparisons apart, and its facts are counts and enums.
  const step = (tool, detail, extra = {}) => ({kind: "tool", tool, stage: "verify", actor: "verifier", by: "policy", status: "ok", state: "done",
    outcome: "identical", tone: "good", detail, ...extra});
  const names = {tool: id => ({title: named.tools[id] ? named.tools[id].title : id}), hostStep: id => named.host_steps[id] || null};
  assert.equal(flowUI.stepLabel(step("compare_product", {tier: "full"}), names), "Compare the product · full");
  assert.deepEqual(flowUI.factsText(step("compare_product", {tier: "full", match: "tolerance", commands: 2, statuses: {identical: 1, within_tolerance: 1}})),
    ["tolerance mode", "renders: identical 1, within tolerance 1"]);
  assert.deepEqual(flowUI.factsText(step("check_product_segments", {units: 1, segments: 2, different: 1})), ["1 unit", "2 segments", "1 differ"]);
  assert.deepEqual(flowUI.factsText(step("revert_product_changes", {unit: "unit-scene-a", files: 3})), ["unit unit-scene-a", "3 files"]);
  assert.deepEqual(flowUI.factsText(step("locate_product_difference", {segments: 1, steps: 2, files: 1, units: 1})),
    ["1 unit", "1 file", "1 segment", "2 recorded steps"]);
  // The same fields on a step of another tool say nothing: they are a product job's.
  assert.deepEqual(flowUI.factsText(step("compare_behavior", {units: 1, segments: 2, match: "exact"})), []);
  // A step that no agent chose is the product order's, in the flow and in the stage's detail: neither the mainline's nor the fixed order's.
  const policy = step("compare_product", {tier: "probe"});
  assert.deepEqual([flowUI.chosenBy(policy, "product"), flowUI.chosenBy(policy, "controller"), flowUI.chosenBy(policy, "fixed")],
    ["product order", "mainline", "fixed order"]);
  const actors = {...catalog, actors: [{id: "policy", title: "Fixed order", kind: "code", layer: "orchestration", does: ""}]};
  const lane = strategy => flowUI.lanes({strategy, steps: [], lanes: [{actor: "policy", state: "active", steps: 1, last: null}], focus: {}}, actors)[0].title;
  assert.deepEqual([lane("product"), lane("controller"), lane("fixed")], ["Product order", "Mainline", "Fixed order"]);
  const waiting = {...view(), flow: {strategy: "product"}};
  waiting.progress.ledger = {head: {}, candidates: [], rounds: [], questions: [], revisions: [],
    operations: [{id: "op-14", tool: "compare_product", status: "running", caller: "strategy:product", background: false}]};
  assert.equal(stage(waiting, 4).items.pop().value, "running · the product order's step");
  // Its groups of authors are no first implementation by layers.
  const grouped = strategy => flowUI.budgets({strategy, budgets: {layers: {max_agents: 4, groups: 2}}}, null).map(row => [row.label, row.value]);
  assert.deepEqual([grouped("product"), grouped("controller")], [[["Groups of authors", "4 authors at once · 2 groups"]],
    [["First implementation by layers", "4 authors at once · 2 groups"]]]);
  // The host agent's steps under their own names, and the submission of the contract.
  assert.equal(flowUI.stepLabel({kind: "progress", name: "env", label: "Input branch", named: true}, names), "Input branch");
  assert.equal(flowUI.stepLabel({kind: "progress", name: "env", label: "Input branch"}, names), "Test environment");
  assert.equal(flowUI.stepLabel({kind: "owner", name: "submit", state: "done", unattended: true, product: true}, names), "Submitted the contract");
  assert.equal(flowUI.stepLabel({kind: "owner", name: "submit", state: "done", unattended: true}, names), "Submitted the scope for the owner");
  inChinese(() => {
    assert.equal(flowUI.stepLabel(step("compare_product", {tier: "probe"}), names), "Compare the product · 探测");
    assert.deepEqual(flowUI.factsText(step("compare_product", {match: "exact", statuses: {different: 1}})), ["精确模式", "渲染结果：different 1"]);
    assert.equal(dashboard.T("Check the print"), "核对样片");
  });
});

test("the overview's bar follows a product run's units, and its line says the contract is submitted", () => {
  const progress = require("../nanolize/assets/run-progress.js"), overview = require("../nanolize/assets/run-overview.js");
  const milestones = accepted => ["mapped", "submitted", "sealed", "candidate", "accepted", "delivered"]
    .map(id => ({id, reached: id === "accepted" ? accepted : id !== "delivered"}));
  const running = (units, accepted = false) => ({...view({product: product({units})}), flow: {milestones: milestones(accepted)}});
  const half = progress.progress(running([unit("a", "pending"), unit("b", "pending"), unit("c", "reduced"), unit("d", "unchanged")]), null);
  // The first candidate of a product run is the original: the rewrite is not done with it, it is as far as the units are.
  assert.deepEqual([half.parts.freeze, half.parts.rewrite, half.parts.verify], [1, .5, 0]);
  assert.equal(progress.progress(running([unit("a", "reduced")]), null).parts.rewrite, .95, "short of all of it until the renders hold");
  assert.deepEqual(Object.values(progress.progress(running([unit("a", "reduced")], true), null).parts), [1, 1, 1, 1, 1, 0]);
  assert.equal(progress.progress(running([]), null).parts.rewrite, 0);
  // A run without a product that holds a first candidate has its first implementation, as before.
  const {product: _, ...plain} = running([]);
  assert.equal(progress.progress(plain, null).parts.rewrite, 1);
  const line = shown => overview.sceneLine({name: "cloud", unattended: true}, shown, null, {counts: {}, stage: {}}, null, {}).text;
  assert.equal(line({product: {kind: null}}), "The host agent submits the contract: nobody is asked.");
  assert.equal(line({}), "The host agent submits the scope: nobody is asked.");
  overview.setLocale("zh-CN");
  try { assert.equal(line({product: {kind: null}}), "契约由 host agent 提交，不需要任何人操作。"); } finally { overview.setLocale("en"); }
});

/* A minimal document for the browser part (as in run-dashboard-ledger.test.cjs). */
function fakePage(value) {
  const element = () => {
    const node = {dataset: {}, style: {}, attrs: {}, children: [], classList: {toggle() {}}, parentElement: {classList: {toggle() {}}},
      append: (...items) => node.children.push(...items), replaceChildren: (...items) => { node.children = items; },
      setAttribute: (key, v) => { node.attrs[key] = String(v); }, getAttribute: key => Object.hasOwn(node.attrs, key) ? node.attrs[key] : null,
      removeAttribute: key => { delete node.attrs[key]; }, addEventListener() {}};
    return node;
  };
  const elements = {}, page = {elements, view: value};
  const document = {documentElement: {lang: "en"}, getElementById: id => elements[id] ||= element(), querySelectorAll: () => [],
    createElement: element, createElementNS: element, createTextNode: text => ({text})};
  page.win = {document, location: {hash: "", pathname: "/"}, history: {replaceState() {}}, setInterval() {}, clearInterval() {}, clearTimeout() {},
    addEventListener() {}, getComputedStyle: () => ({display: "none"}), setTimeout() {}, fetch: async () => ({ok: true, json: async () => page.view})};
  page.text = node => node.text ?? (node.textContent ?? "") + (node.children || []).map(page.text).join("");
  const rows = (node, found = []) => { if (node.className === "rounds") found.push(node); (node.children || []).forEach(child => rows(child, found)); return found; };
  page.tables = () => rows(elements["detail-main"]).map(table => table.children.map(part => part.children.map(row => row.children.map(page.text))));
  return page;
}
const settle = () => new Promise(resolve => setImmediate(resolve));
const shown = async page => { const handle = dashboard.start(page.win); await settle(); handle.stop(); return page; };

test("the page draws a product run's stage under its own title and line, with its table", async () => {
  const verify = await shown(fakePage(view()));
  const head = verify.text(verify.elements["detail-main"]);
  assert.match(head, /05Check the print/);
  assert.match(verify.text(verify.elements.jobmeta), /Stage 05 · Check the print/);
  // (This page's fetch answers the view where the catalog is asked for: the stage's line is the model's own.)
  assert.match(head, /The candidate's renders are compared with the reference/);
  assert.deepEqual(verify.tables().map(table => table[0][0]), [["Operation", "Tier", "Candidate", "Outcome", "Commands", "Time"]]);
  assert.deepEqual(verify.tables()[0][1].map(row => row[0]), ["op-13", "op-12", "op-6"], "newest first");
  const rewrite = await shown(fakePage(view({}, ["done", "done", "done", "active", "pending", "pending"], 3)));
  assert.match(rewrite.text(rewrite.elements["detail-main"]), /04Reduce step by step/);
  assert.deepEqual(rewrite.tables().map(table => table[0][0]), [["Unit", "Files", "State", "Author calls", "Tokens"]]);
  assert.equal(rewrite.tables()[0][1].length, 4);
  assert.doesNotMatch(rewrite.text(rewrite.elements["detail-main"]), /Rounds|Candidates|Retained checks/);
  // With its ledger, the stage also lists its candidates, newest first, without the columns of a job of checks.
  const kept = view({}, ["done", "done", "done", "active", "pending", "pending"], 3);
  kept.progress.ledger = {head: {}, rounds: [], operations: [], questions: [], revisions: [], candidates: [
    {id: "candidate-1", current: false, made: {by: "original", mode: "product_start"}}, {id: "candidate-3", current: true, made: {by: "revert", mode: "product_revert"}}]};
  const listed = await shown(fakePage(kept));
  assert.deepEqual(listed.tables().map(table => table[0][0]), [["Unit", "Files", "State", "Author calls", "Tokens"], ["Candidate", "Made by", "Newest comparison"]]);
  assert.deepEqual(listed.tables()[1][1], [["candidate-3 · current", "files put back from the last good candidate", "full · different"],
    ["candidate-1 · Last good candidate", "the original's own files", "probe · identical"]]);
});
