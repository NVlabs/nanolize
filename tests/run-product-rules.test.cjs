// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

"use strict";
/* Rules of the run page of a product run that no test held: each could be taken out of run-dashboard.js with
   every other test passing (run-product.test.cjs holds the rest of the page of such a run).

   - How a command's render stands as a mark: one that differs, did not build or failed is marked failed, and one
     that was not compared is a gap (never done). Before, only "different" was tried.
   - The words of a command that was not compared, failed or was not built, in the row of a delivery and in the
     row of a comparison. Before, only "different" and "within tolerance" were read on the page: with one of the
     three words replaced, the row of such a command said "identical".
   - A delivery without a command holds nothing: "Every declared render is the reference's" is not true of an
     empty list.
   - A render within the bounds holds the product in a run that compares visually and in no other, and one within
     tolerance does not hold a visual run. Before, the page knew two ways of comparing and no such render.
   - What a pass within the bounds used of them is an item of the delivery: the version of the bounds, the figure
     that used the largest share of its bound, and a line for each figure, in the words the server gives.
   - Where a visual acceptance was asked and is not used, the contract card, the freeze and the delivery say why,
     in the server's words.

   The views are written by hand in the shapes of run-product.test.cjs (which exports nothing to take them from). */
const assert = require("node:assert/strict"), {test} = require("node:test");
const dashboard = require("../src/nanolize/assets/run-dashboard.js");

// The six stages of a product run as the server's model titles them (run_dashboard.PRODUCT_STAGES).
const STAGES = [["discover", "Find the product", "verifier"], ["scope", "The product contract", "verifier"], ["freeze", "Freeze the print", "verifier"],
  ["rewrite", "Reduce step by step", "implementer"], ["verify", "Check the print", "verifier"], ["deliver", "Deliver", "verifier"]]
  .map(([id, title, role]) => ({id, title, role, does: ""}));
const ENDED = new Set(["succeeded", "completed_with_gaps", "delivered_with_failures", "failed", "cancelled"]);
const command = (id, tier, status, extra = {}) => ({id, tier, status, bytes_equal: status === "identical", seconds: 41.2, ...extra});
// A command the job drew at its freeze, as the server gives its row: the id, the tier and how the render compared.
const hidden = (id, status) => ({id, tier: "hidden", status, bytes_equal: null, seconds: null});
const comparison = (id, tier, outcome, commands = []) => ({id, tier, candidate: "candidate-2", match: "tolerance", status: "ok", outcome, seconds: 83, commands});
const product = (comparisons = []) => ({kind: "video", contract: {commands: [], build_steps: 0, build_network: 0, match: "tolerance", trace: "strace",
    need_files: 3, jitter: null, sealed: true},
  units: [], comparisons, comparisons_total: comparisons.length, last_good: null, held: false, segments: {frozen: 5, checks: 0, outcomes: {}, running: false},
  locates: 0, reverts: 0, reference: {status: "ok", outcome: "done", seconds: 130, candidate: null},
  start: {status: "ok", outcome: "done", seconds: 2, candidate: "candidate-1"}});
const phases = ["queued", "preparing", "product_reference", "product_start", "product_compare"];
const job = (status = "running", extra = {}) => ({job_id: "a".repeat(32), status, phase: phases[phases.length - 1], branch: "codex/nanolize-film",
  events: phases.map((phase, i) => ({phase, message: phase + " message", time: "2026-12-14T10:00:1" + i + "+00:00"})), ...extra});
/* A /api/run view of a product run, with the stage model the server computes for it. */
const view = (extra = {}, states = ["done", "done", "done", "done", "active", "pending"], current = 4) => {
  const shown = {project: "film", stages: {discover: {status: "done"}, scope: {status: "done"}}, events: [],
    review: {review_id: "b".repeat(32), status: "ready", public: false, unattended: true}, job: job(), product: product(),
    progress: {freeze: {worktree: true, checkpoint: {phase: "frozen", attempt: 0}}, limits: {}, counters: {}, attempts: []}, ...extra};
  shown.model = {stages: STAGES, states, current, terminal: Boolean(shown.job && ENDED.has(shown.job.status)), paused: false,
    event_stages: shown.job ? [1, 2, 2, 3, 4] : [], calls: [], loops: {repair: 0, optimize: 0}};
  return shown;
};
const stage = (shown, index) => dashboard.stageFlow(shown, dashboard.model(shown), index);
const item = (result, label) => result.items.find(entry => entry.label === label);
// Stage 05 of a job whose newest comparison is ``row``, and stage 06 of a job that ended with the delivery ``said``.
const compared = row => stage(view({product: product([row])}), 4);
const delivered = (commands, match = "exact") => ({kind: "video", match, commands, original_jitter: null, candidate_difference: null, tolerance: null,
  units: [], size: null, not_held: [], left_out: null});
const ended = (status, said, gaps = []) => view({job: job(status, {phase: "completed", result: {summary: "Exact mode.", mode: "product", product: said,
  publication_status: "not_requested", acceptance: {gaps}}})}, ["done", "done", "done", "done", "gap", "gap"], 5);
const declared = (commands, status = "delivered_with_failures", gap = "product_not_identical") =>
  item(stage(ended(status, delivered(commands), [gap]), 5), "Declared commands");
const inChinese = run => { dashboard.setLocale("zh-CN"); try { return run(); } finally { dashboard.setLocale("en"); } };

// One command of each way a render can fail to be shown the reference's, declared and hidden.
const ROWS = [command("film-small", "probe", "not_compared", {bytes_equal: null}), command("film", "full", "failed"),
  command("film-b", "full", "not_built", {frames: 96, picture: "384x192"}), command("film-c", "full", "different"),
  hidden("hidden-1", "not_compared"), hidden("hidden-2", "failed"), hidden("hidden-3", "not_built")];
const MARKS = {identical: "done", within_tolerance: "done", within_bounds: "done", different: "failed", not_built: "failed", failed: "failed",
  not_compared: "gap"};

test("a render that differs, did not build or failed is marked failed, and one that was not compared is a gap", () => {
  // A comparison by how it ended: the mark of its row in the table and of its item in stage 05.
  for (const [outcome, mark] of Object.entries(MARKS)) {
    assert.equal(dashboard.comparisonRows([comparison("op-9", "full", outcome)])[0].status, mark, outcome);
    for (const [tier, label] of [["probe", "Probe comparison"], ["full", "Full comparison"]])
      assert.equal(item(compared(comparison("op-9", tier, outcome)), label).status, mark, tier + " " + outcome);
  }
  // Each command of a comparison by how its render compared.
  const marks = ["gap", "failed", "failed", "failed", "gap", "failed", "failed"];
  assert.deepEqual(item(compared(comparison("op-9", "full", "not_built", ROWS)), "Full comparison").criteria.map(row => row.status), marks);
  // Each command of a delivery: what failed is failed, and what was not compared is a gap, never done.
  assert.deepEqual(declared(ROWS).criteria.map(row => row.status), marks);
  for (const status of ["different", "not_built", "failed"]) {
    const shown = declared([command("film-small", "probe", "identical"), command("film", "full", status)]);
    assert.deepEqual([shown.status, shown.criteria.map(row => row.status)], ["failed", ["done", "failed"]], status);
  }
  const open = declared([command("film-small", "probe", "identical"), command("film", "full", "not_compared", {bytes_equal: null}), hidden("hidden-1", "not_compared")],
    "completed_with_gaps", "product_not_compared");
  assert.deepEqual([open.status, open.criteria.map(row => row.status)], ["gap", ["done", "gap", "gap"]]);
});

test("the row of a command that was not compared, failed or was not built says so: in a delivery and in a comparison", () => {
  const lines = ["film-small · probe · not compared · 41 s", "film · full · failed · bytes differ · 41 s",
    "film-b · full · not built · bytes differ · 96 frames · 384x192 · 41 s", "film-c · full · different · bytes differ · 41 s",
    "hidden-1 · hidden · not compared", "hidden-2 · hidden · failed", "hidden-3 · hidden · not built"];
  // A delivery's row (stage 06), and the same line of a command of a comparison (stage 05).
  assert.deepEqual(declared(ROWS).criteria.map(row => row.label), lines);
  assert.deepEqual(item(compared(comparison("op-9", "full", "not_built", ROWS)), "Full comparison").criteria.map(row => row.label), lines);
  assert.deepEqual(item(compared(comparison("op-9", "probe", "not_compared", ROWS.slice(0, 1))), "Probe comparison").criteria.map(row => row.label), lines.slice(0, 1));
  // A comparison's row of the stage's table: each command with how its render compared, and the comparison's own word.
  const row = dashboard.comparisonRows([comparison("op-9", "full", "not_built", ROWS)])[0];
  assert.equal(row.commands, "film-small not compared; film failed bytes differ; film-b not built bytes differ; film-c different bytes differ; "
    + "hidden-1 not compared; hidden-2 failed; hidden-3 not built");
  assert.deepEqual(["not_compared", "failed", "not_built"].map(outcome => dashboard.comparisonRows([comparison("op-9", "full", outcome)])[0].outcome),
    ["not compared", "failed", "not built"]);
  // No row of them says the word of a render that is the reference's.
  assert.doesNotMatch(JSON.stringify([declared(ROWS).criteria, row.commands]), /identical|within tolerance/);
  // The same rows in Chinese: the three words are the page's own, and none is the word for "identical".
  inChinese(() => {
    assert.deepEqual(item(stage(ended("delivered_with_failures", delivered(ROWS), ["product_not_identical"]), 5), "声明的命令").criteria.map(entry => entry.label), [
      "film-small · 探测 · 没有比较 · 41 秒", "film · 完整 · 失败 · 字节不同 · 41 秒", "film-b · 完整 · 没有构建成功 · 字节不同 · 96 帧 · 384x192 · 41 秒",
      "film-c · 完整 · 不同 · 字节不同 · 41 秒", "hidden-1 · 隐藏 · 没有比较", "hidden-2 · 隐藏 · 失败", "hidden-3 · 隐藏 · 没有构建成功"]);
    assert.equal(dashboard.comparisonRows([comparison("op-9", "full", "not_built", ROWS)])[0].commands,
      "film-small 没有比较；film 失败 字节不同；film-b 没有构建成功 字节不同；film-c 不同 字节不同；hidden-1 没有比较；hidden-2 失败；hidden-3 没有构建成功");
  });
});

test("a delivery without a command holds nothing: no render of an empty list is the reference's", () => {
  const first = said => dashboard.productCriteria({product: said})[0];
  assert.equal(first(delivered([])).label, "Every declared render is the reference's");
  // Neither mode makes it true, and neither does a list that holds no command's row or a value that is no list.
  for (const commands of [[], [null, "film", ["film"], 7], null, undefined, "all", {film: "identical"}])
    for (const match of ["exact", "tolerance", null]) assert.equal(first(delivered(commands, match)).ok, false, JSON.stringify([commands, match]));
  assert.equal(first({}).ok, false);
  // (One command whose render is the reference's holds it: the criterion is of the commands, and there has to be one.)
  assert.equal(first(delivered([command("film", "full", "identical")])).ok, true);
  // On the page: the criterion of the outcome is not confirmed, and the note of the run's end says so.
  const none = ended("completed_with_gaps", delivered([]), ["product_not_compared"]);
  assert.deepEqual(item(stage(none, 5), "Outcome: Completed with gaps").criteria, [{label: "Every declared render is the reference's", status: "gap"},
    {label: "Code size measured", status: "done"}]);
  assert.equal(dashboard.outcomeCriteria(none, dashboard.model(none))[0].ok, false);
  assert.deepEqual(dashboard.endNote(none), {quiet: false, text: "Acceptance criteria not confirmed: Every declared render is the reference's."});
});

// The way a job that compares visually holds its film, and what a pass within the bounds used of them, as the
// server gives the two (run_dashboard._product_acceptance, _product_visual): each figure with what it is in words.
const SEEN = {asked: "visual", mode: "visual", bounds: 1, at: "pictures", why: null, said: null};
const UNUSED = {asked: "visual", mode: "exact", bounds: null, at: null, why: "no_pictures", said: "the server's words of why it is not used"};
const USED = {bounds: 1, commands: 1, share: 0.4, worst: "mean_block", figures: {
  largest_block: {what: "the server's words of the largest block", reading: 3, bound: 12, share: 0.25},
  mean_block: {what: "the server's words of the mean block", reading: 0.8, bound: 2, share: 0.4},
  far_pixels: {what: "the server's words of the far pixels", reading: 0, bound: 1.5, share: 0}}};
const bounded = (extra = {}) => ({...delivered([command("film-small", "probe", "identical"), command("film", "full", "within_bounds")], "visual"),
  acceptance: SEEN, visual: USED, ...extra});
const last = (said, status = "succeeded", gaps = []) => stage(ended(status, said, gaps), 5);

test("a render within the bounds holds the product in a run that compares visually, and in no other", () => {
  // The rule a delivery is accepted by (product_result.HELD): what holds beside an identical render, by the match.
  const HELD = {exact: ["identical"], tolerance: ["identical", "within_tolerance"], visual: ["identical", "within_bounds"]};
  for (const match of ["exact", "tolerance", "visual", null, undefined, "loose"])
    for (const status of ["identical", "within_tolerance", "within_bounds", "different", "not_built", "failed", "not_compared", "rendered_fine", null])
      assert.equal(dashboard.heldRender(status, match), (HELD[match] || ["identical"]).includes(status), JSON.stringify([status, match]));
  // The words of the mode and of such a render are the page's own, in both languages.
  assert.deepEqual([dashboard.PRODUCT_WORDS.visual, dashboard.PRODUCT_WORDS.within_bounds], ["visual", "within the bounds"]);
  assert.deepEqual([dashboard.ZH.visual, dashboard.ZH["within the bounds"], dashboard.ENUM_WORDS.within_bounds], ["肉眼一致", "在上限之内", "在上限之内"]);
  // On the page of a delivery: the item of the declared commands, its line of the command and the outcome's criterion.
  const rows = status => [command("film-small", "probe", "identical"), command("film", "full", status)];
  const held = item(last(bounded()), "Declared commands");
  assert.deepEqual([held.status, held.value, held.criteria.map(row => [row.label, row.status])],
    ["done", "visual mode · 2 of 2 declared renders are the reference's", [["film-small · probe · identical · bytes equal · 41 s", "done"],
      ["film · full · within the bounds · bytes differ · 41 s", "done"]]]);
  assert.equal(dashboard.productCriteria({product: bounded()})[0].ok, true);
  for (const [status, match, mode] of [["within_bounds", "exact", "exact"], ["within_bounds", "tolerance", "tolerance"], ["within_tolerance", "visual", "visual"]]) {
    const said = delivered(rows(status), match), shown = item(last(said, "delivered_with_failures", ["product_not_identical"]), "Declared commands");
    assert.deepEqual([shown.status, shown.value, shown.criteria.map(row => row.status)],
      ["failed", mode + " mode · 1 of 2 declared renders are the reference's", ["done", "failed"]], status + " under " + match);
    assert.equal(dashboard.productCriteria({product: said})[0].ok, false, status + " under " + match);
  }
  // A comparison that ended within the bounds says so in its row and in its item.
  assert.equal(dashboard.comparisonRows([comparison("op-9", "full", "within_bounds", [command("film", "full", "within_bounds")])])[0].commands, "film within the bounds bytes differ");
  assert.equal(dashboard.comparisonRows([comparison("op-9", "full", "within_bounds")])[0].outcome, "within the bounds");
  // The contract card says the match, and what each of the three is.
  const card = stage(view({product: {...product(), contract: {...product().contract, match: "visual", acceptance: SEEN}}}), 1);
  assert.deepEqual([item(card, "Match").value, item(card, "Match").status], ["visual", "done"]);
  assert.match(item(card, "Match").tells, /Visual: every picture a candidate's encoder reads lies within fixed bounds of the reference's picture/);
  inChinese(() => {
    const shown = item(last(bounded()), "声明的命令");
    assert.deepEqual([shown.value, shown.criteria[1].label], ["肉眼一致模式 · 2 条声明的命令中有 2 条的渲染结果与基准相同", "film · 完整 · 在上限之内 · 字节不同 · 41 秒"]);
    assert.equal(item(stage(view({product: {...product(), contract: {...product().contract, match: "visual"}}}), 1), "比较方式").value, "肉眼一致");
  });
});

test("stage 06 says what a pass within the bounds used of them, one figure a line, and nothing where no bound was used", () => {
  const within = item(last(bounded()), "Within the bounds");
  assert.deepEqual([within.status, within.stays, within.plain, within.key], ["done", true, true, "visual"]);
  // The item says how many commands passed, the version of the bounds and the figure that used the largest share.
  assert.equal(within.value, "1 commands · bounds of version 1 · the server's words of the mean block: reading 0.8 · bound 2 · 40% of the bound");
  // One line a figure, in the record's order, each under the words the server gives for it.
  assert.deepEqual(within.criteria, [
    {label: "the server's words of the largest block: reading 3 · bound 12 · 25% of the bound", status: "done"},
    {label: "the server's words of the mean block: reading 0.8 · bound 2 · 40% of the bound", status: "done"},
    {label: "the server's words of the far pixels: reading 0 · bound 1.5 · 0% of the bound", status: "done"}]);
  // It stands after the declared commands, where a tolerance's figures stand in a run that compares within tolerance.
  assert.deepEqual(last(bounded()).items.map(entry => entry.label).slice(0, 3), ["Outcome: Succeeded", "Declared commands", "Within the bounds"]);
  const said = record => item(last(bounded({visual: record})), "Within the bounds");
  // The figure said first is the one the record names; where it names none, or one it has no line of, the largest share.
  assert.match(said({...USED, worst: "largest_block"}).value, /version 1 · the server's words of the largest block: reading 3 · bound 12 · 25% of the bound$/);
  for (const worst of [null, undefined, "sharpness", 7])
    assert.match(said({...USED, worst}).value, /version 1 · the server's words of the mean block: /, String(worst));
  // A figure that is not three numbers has no line; a name that is no code names none; one without words is said by its name.
  const partly = said({bounds: 2, commands: 3, worst: "mean_block", figures: {largest_block: {what: "a block", reading: 3.14159, bound: 12, share: 0.26179},
    mean_block: {what: "b", reading: 0.8, bound: 2}, mean_pixel: {what: "c", reading: "0.5", bound: 2, share: 0.25}, "/private/x": {what: "d", reading: 1, bound: 2, share: 0.5},
    flicker: {reading: 1, bound: 8, share: 0.125}, far_pixels: {what: "f", reading: -1, bound: 2, share: 0.5}}});
  assert.equal(partly.value, "3 commands · bounds of version 2 · a block: reading 3.14 · bound 12 · 26.2% of the bound");
  assert.deepEqual(partly.criteria.map(row => row.label), ["a block: reading 3.14 · bound 12 · 26.2% of the bound", "flicker: reading 1 · bound 8 · 12.5% of the bound"]);
  // What is not on record is said to be not on record: the version, and the figures.
  for (const bounds of [null, undefined, 0, -1, 1.5, "1", true])
    assert.match(said({...USED, bounds}).value, /^1 commands · the version of the bounds is not on record · the server's words of the mean block: /, String(bounds));
  const empty = said({bounds: 1, commands: 1, figures: {}});
  assert.deepEqual([empty.status, empty.value, empty.criteria], ["done", "1 commands · bounds of version 1 · the figures it was held to are not on record", undefined]);
  for (const none of [null, undefined, "0.4", [0.4]]) {
    const unsaid = said(none);
    assert.deepEqual([unsaid.status, unsaid.value], ["skipped", "the figures it was held to are not on record"], String(none));
  }
  // Only figures are lines, and only numbers are shown: nothing else of the record is.
  assert.deepEqual(dashboard.visualView(bounded({visual: {bounds: "1", commands: "2", digest: "d".repeat(64), reference: "/private/x",
    figures: {mean_block: {what: "the words", reading: 0.8, bound: 2, share: 0.4, path: "/private/frames/7.png", argv: ["--secret"]}}}})),
    {bounds: null, commands: null, rows: [{name: "mean_block", share: 0.4, text: "the words: reading 0.8 · bound 2 · 40% of the bound"}],
     said: [{name: "mean_block", share: 0.4, text: "the words: reading 0.8 · bound 2 · 40% of the bound"}]});
  // No bound was used where no command is within the bounds, and none in another mode: no such item, whatever the record holds.
  const equal = bounded({commands: [command("film-small", "probe", "identical"), command("film", "full", "identical")]});
  assert.equal(item(last(equal), "Within the bounds"), undefined);
  assert.equal(dashboard.visualView(equal), null);
  for (const match of ["exact", "tolerance", null]) {
    assert.equal(dashboard.visualView({...bounded(), match}), null, String(match));
    assert.equal(item(last({...bounded(), match}, "delivered_with_failures", ["product_not_identical"]), "Within the bounds"), undefined, String(match));
  }
  // Nor is a tolerance's item made of a visual run, or a bound's of a run that compares within tolerance.
  assert.equal(item(last(bounded({tolerance: {factor: 1.5, commands: 1, original: {mean: 0.31}, candidate: {mean: 0.44}}})), "Within tolerance"), undefined);
  // In Chinese the page says a figure by its name, in its own words, and one it has no line for in the server's.
  inChinese(() => {
    const shown = item(last(bounded({visual: {...USED, figures: {...USED.figures, sharpness: {what: "the server's words of it", reading: 1, bound: 4, share: 0.25}}}})), "在上限之内通过");
    assert.equal(shown.value, "1 条命令 · 上限第 1 版 · 一张图片里各个 16×16 像素块差异的平均值（以 256 级计）：读数 0.8 · 上限 2 · 用掉上限的 40%");
    assert.deepEqual(shown.criteria.map(row => row.label), ["一张图片里 16×16 像素块的最大平均差异（以 256 级计）：读数 3 · 上限 12 · 用掉上限的 25%",
      "一张图片里各个 16×16 像素块差异的平均值（以 256 级计）：读数 0.8 · 上限 2 · 用掉上限的 40%",
      "一张图片里差异达到 8 级或以上的像素所占的百分比：读数 0 · 上限 1.5 · 用掉上限的 0%", "the server's words of it：读数 1 · 上限 4 · 用掉上限的 25%"]);
    assert.equal(item(last(bounded({visual: null})), "在上限之内通过").value, "没有记录通过时所依据的数字");
    assert.match(item(last(bounded({visual: {...USED, bounds: null}})), "在上限之内通过").value, /^1 条命令 · 没有记录上限的版本 · /);
  });
});

test("where a visual acceptance was asked and is not used, the contract card, the freeze and the delivery say why in the server's words", () => {
  const sealedWith = accepted => view({product: {...product(), contract: {...product().contract, acceptance: accepted}}});
  // On the contract card, right after how renders are compared; it stays in sight, and is no step that failed.
  const card = stage(sealedWith(UNUSED), 1), told = item(card, "Visual acceptance");
  assert.deepEqual([told.kind, told.status, told.stays, told.plain, told.key, told.value],
    ["note", "skipped", true, true, "acceptance", "the server's words of why it is not used"]);
  assert.deepEqual(card.items.map(entry => entry.label).slice(3, 6), ["Match", "Visual acceptance", "Trace"]);
  assert.match(told.tells, /the film is held in exact or tolerance mode instead$/);
  // Where the freeze says how renders are compared, and with the delivery, after its declared commands.
  assert.deepEqual(stage(sealedWith(UNUSED), 2).items.map(entry => entry.label).slice(2, 5), ["Match", "Visual acceptance", "Trace"]);
  const exactly = {...delivered([command("film", "full", "identical")]), acceptance: UNUSED};
  assert.deepEqual(last(exactly).items.map(entry => [entry.label, entry.value || ""]).slice(1, 3),
    [["Declared commands", "exact mode · 1 of 1 declared renders are the reference's"], ["Visual acceptance", "the server's words of why it is not used"]]);
  // The page has no words of its own for a reason: the sentence is the record's.
  const source = require("node:fs").readFileSync(require.resolve("../src/nanolize/assets/run-dashboard.js"), "utf8");
  assert.doesNotMatch(source, /visual acceptance was asked|do not reach the encoder|makes the film from the pictures|same film of the same pictures|were not traced, so|16 by 16 block of a picture|picture's pixels/);
  // No item where the mode is the one that was asked, or the record or its sentence is none.
  for (const accepted of [undefined, null, SEEN, {asked: "exact", mode: "exact", bounds: null, at: null, why: null, said: null},
    {asked: "visual", mode: "exact", why: "no_pictures"}, {...UNUSED, said: ""}, {...UNUSED, said: 7}, {...UNUSED, said: ["words"]}, "words", ["words"]]) {
    assert.deepEqual(dashboard.acceptanceItems(accepted), [], JSON.stringify(accepted));
    assert.equal(item(stage(sealedWith(accepted), 1), "Visual acceptance"), undefined, JSON.stringify(accepted));
    assert.equal(item(stage(sealedWith(accepted), 2), "Visual acceptance"), undefined, JSON.stringify(accepted));
    assert.equal(item(last({...exactly, acceptance: accepted}), "Visual acceptance"), undefined, JSON.stringify(accepted));
  }
  // In Chinese the page says the reason by its code, and one it has no line for in the server's words.
  inChinese(() => {
    const shown = item(stage(sealedWith(UNUSED), 1), "肉眼一致验收");
    assert.equal(shown.value, "要求按肉眼一致验收，但没有采用：画面不是以图片文件的形式交给编码器的");
    assert.equal(item(stage(sealedWith({...UNUSED, why: "another_reason"}), 1), "肉眼一致验收").value, "the server's words of why it is not used");
    assert.equal(item(last(exactly), "肉眼一致验收").value, "要求按肉眼一致验收，但没有采用：画面不是以图片文件的形式交给编码器的");
  });
});
