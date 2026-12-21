// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

"use strict";
/* The review page of a product manifest (viewer.js: productContract, showProduct), run without a browser
   (tests/viewer_page_harness.cjs).

   A manifest that declares a product has no selection: what its commands render is the contract, its capability
   tree is generated and its job is submitted by the host agent with the code of the review's receipt. Before,
   the address in that receipt opened the page of any plan: the presets, a tree whose units could be unticked and
   a Submit that the service then refused. Now the page shows the contract, read-only: the commands with their
   tiers, the files they write and what they run with, the number of build steps, what the block asks a
   candidate's film to be held to and how renders are compared, each where the plan says it; and nothing a
   selection is made with is in the document. The page of every other plan is what it was. */
const assert = require("node:assert/strict");
const {test} = require("node:test");
const {openPage} = require("./viewer_page_harness.cjs");
const planner = require("../src/nanolize/assets/planner.js");

// The block beside a public plan, as public_view._public_product writes it for the sample film.
const BLOCK = {kind: "video", accept: "visual", build_steps: 2, build_network: 1, commands: [
  {id: "film-small", tier: "probe", outputs: ["out/film-32.mp4"], cpus: 8, gpus: 0, timeout: 90},
  {id: "film", tier: "full", outputs: ["out/film-64.mp4", "out/film-64.wav"], cpus: null, gpus: 1, timeout: 900}]};
/* A plan as a review shows it: the generated tree (one root, one capability for each unit), no check. ``product``
   is the block beside the plan (left out: an ordinary plan); ``extra`` replaces fields of the plan. */
function plan(product, extra = {}) {
  const capabilities = [
    {id: "product", label: "The film", parent: null, depth: 0, required: true, files: [], depends_on: []},
    {id: "unit-scenes", label: "Scenes", parent: "product", depth: 1, files: ["src/common.h", "src/scene_a.c"], depends_on: []},
    {id: "unit-driver", label: "Driver", parent: "product", depth: 1, files: ["render.sh"], depends_on: []}];
  const base = {schema_version: 1, operation: "capability_plan", mode: "rewrite", scope_policy: "explicit", name: "Sample film", goal: "Render the film.",
    capabilities, inventory: Object.fromEntries(capabilities.flatMap(node => node.files).map(file => [file, {lines: 10}])),
    baseline: {source_lines: 30, source_files: 3}, retain_percent: 50, locked: [], excluded: [], protected_files: [], complete: true,
    warnings: [], limitations: ["Time limits: the job 4 h, one author call 1 h.", "Selection changes stay in this browser. Export decisions to apply them with nanolize."],
    manifest_sha256: "a".repeat(64), git_head: "3a19e2af71".padEnd(40, "0"), manifest: {checks: []}, ...extra};
  if (product !== undefined) base.product = product;
  return {...base, ...planner.planCapabilities(base)};
}
// A review on its owner's machine, as the address of a receipt opens it.
const EXECUTION = {mode: "api", submit_url: "/api/jobs", operation_contract_digest: "d".repeat(64), review_id: "0".repeat(32)};
const LOCAL = {hostname: "127.0.0.1", protocol: "http:"};
const review = (shown, options = {}) => openPage({plan: shown, verification: null, execution: EXECUTION}, {location: LOCAL, ...options});

const find = (page, selector) => page.context.document.querySelector(selector);
const all = (page, selector) => page.context.document.querySelectorAll(selector);
// What an element of the page as it stands says (the harness's own text() also finds one that was taken out).
const said = (page, selector) => find(page, selector).textContent;
// Everything a person can read on the page: the text of every element and the value of every attribute, less
// the scripts (the page's data stands in one) and the note for a browser without them.
function shown(page) {
  const parts = [];
  (function walk(node) {
    if (["SCRIPT", "NOSCRIPT"].includes(node.tagName)) return;
    parts.push(node.own, ...Object.values(node.attributes), node.title || "", String(node.value ?? ""));
    node.children.forEach(walk);
  })(page.context.document.body);
  return parts.filter(Boolean).join("\n");
}
// The document as it stands, for two pages to be compared: every element with what a test can ask of it.
function drawn(page) {
  return JSON.stringify((function walk(node) {
    return {tag: node.tagName, attributes: node.attributes, classes: [...node.classNames].sort(), own: node.tagName === "SCRIPT" ? "" : node.own,
      hidden: node.hidden, disabled: node.disabled, checked: node.checked, value: node.value,
      listeners: Object.entries(node.listeners).map(([type, list]) => type + ":" + list.length).sort(), children: node.children.map(walk)};
  })(page.context.document.body));
}
// The card: each command's row, and each fact with its value.
const commands = page => all(page, "#product-contract .product-commands li").map(row => row.children.map(child => child.textContent));
const facts = page => Object.fromEntries(all(page, "#product-contract .product-facts div").map(row => [row.children[0].textContent, row.children[1].textContent]));
// The names of the card's facts, in the order the card has them.
const named = page => all(page, "#product-contract .product-facts div").map(row => row.getAttribute("data-fact"));
// What a selection is made with, and what sends one: none of it may be on the page of a product manifest.
const CHOOSING = ["#scope-core", "#scope-all", ".scope-presets", "#scope-selection-label", "#submit-button", "#export-button", "#reset-button",
  "#execution-panel", "#capability-tree", ".node-check", "#kept-original", "#scope-references", "#detail-actions", ".detail-panel", ".checks-panel",
  ".chat-panel", "#chat-input", "#chat-send", "#advice-switch", "#detail-toggle", ".overview", ".editor-grid", "#limitations-panel", "#tree-search",
  "#function-focus", "#automatic-sizing"];

test("the review page of a product manifest shows the contract read-only, and nothing to choose or to submit", async () => {
  const page = review(plan(BLOCK));
  await page.settle();
  assert.equal(page.element("plan-notice").textContent, "");
  for (const selector of CHOOSING) assert.equal(find(page, selector), null, selector);
  // No control of any kind is left, no element of the page listens to anything, and the page asked its service nothing.
  assert.deepEqual(all(page, "button, input, select, textarea, details"), []);
  const listening = [];
  (function walk(node) { if (Object.keys(node.listeners).length) listening.push(node.tagName); node.elements.forEach(walk); })(page.context.document.body);
  assert.deepEqual(listening, []);
  assert.deepEqual(page.requests, []);
  assert.equal(page.context.NanolizeCapabilityView, undefined);
  // What is left of the page, in its order: the heading, what the page is for, the card, the footer.
  assert.deepEqual(find(page, "main").elements.map(node => node.getAttribute("id") || node.className || node.tagName),
    ["page-heading", "workflow-choice", "product-contract", "FOOTER"]);
  // What the page says it is, in two sentences: no selection, and who submits.
  assert.equal(said(page, "#project-name"), "Sample film");
  assert.equal(said(page, "#project-goal"), "Render the film.");
  assert.equal(said(page, "#workflow-heading"), "Product contract");
  assert.equal(said(page, "#workflow-description"), "This run needs no selection. What these commands render is the contract: the original’s renders "
    + "are frozen as the reference, and a candidate has to render the same.");
  assert.equal(find(page, "#product-submission").textContent, "Nothing is chosen or submitted on this page: the host agent submits the job with the code of the review’s receipt.");
  assert.equal(find(page, ".workflow-badge").textContent, "READ-ONLY · NO SELECTION");
  assert.equal(find(page, ".local-badge").textContent, "REVIEW · PRODUCT CONTRACT");
  assert.equal(said(page, "#snapshot-label"), "Snapshot 3a19e2af71");
  // The card: the commands as the run page's contract card says them (a dash for the processors a command does
  // not name, seconds below two minutes), the build steps, what the block asks a candidate's film to be held
  // to, and how renders are compared.
  assert.equal(said(page, "#product-contract h2"), "Commands");
  assert.equal(find(page, "#product-contract").getAttribute("aria-labelledby"), find(page, "#product-contract h2").getAttribute("id"));
  assert.equal(find(page, "#product-contract .product-count").textContent, "1 probe · 1 full. A probe is the quick whole render the job compares while it works. "
    + "Every declared command decides in the end: the probe, every full render, and the hidden commands the job draws when it freezes the reference, which no author sees.");
  assert.deepEqual(commands(page), [
    ["film-small", "probe", "out/film-32.mp4", "CPUs: 8 · GPUs: 0 · at most 90 s"],
    ["film", "full", "out/film-64.mp4, out/film-64.wav", "CPUs: — · GPUs: 1 · at most 15 min"]]);
  assert.deepEqual(all(page, "#product-contract [data-command]").map(row => [row.dataset.command, row.querySelector(".pill").className]),
    [["film-small", "pill"], ["film", "pill pill-purple"]]);
  assert.deepEqual(facts(page), {"Build steps": "2 · 1 with the network", Acceptance: "visual", Match: "known once the reference is frozen"});
  assert.deepEqual(named(page), ["build-steps", "acceptance", "match"]);
  assert.equal(said(page, '#product-contract [data-fact="build-steps"] .product-says'), "Run once in the tree of each side before its first command.");
  // The words of a selection page are gone with its parts: its notes, its default goal, its badge.
  for (const words of ["Selection changes stay in this browser", "Time limits", "Core features", "All features", "Submit", "Export selection",
    "Choose", "checkbox", "GRAPH → NEW IMPLEMENTATION"]) assert.equal(shown(page).includes(words), false, words);

  // The same plan without the block is the selection page, with all of it: the fixture offers what the product page does not.
  const ordinary = review(plan());
  for (const selector of ["#scope-core", "#scope-all", "#submit-button", "#export-button", "#capability-tree", ".node-check", "#chat-input", "#limitations-panel"])
    assert.notEqual(find(ordinary, selector), null, selector);
  assert.equal(find(ordinary, "#product-contract"), null);
  assert.deepEqual([ordinary.element("submit-button").hidden, ordinary.element("submit-button").textContent], [false, "Submit & start"]);
});

test("the page shows ids, tiers, declared outputs below the tree and counts, and nothing else of the block", () => {
  const SECRET = "SECRET-VALUE", PRIVATE = "/private/owner/film", DIGEST = "f".repeat(64);
  const hostile = {kind: SECRET, env: {TOKEN: SECRET}, digest: DIGEST, reference: {film: DIGEST}, segment: {argv: [SECRET]}, match: SECRET, accept: SECRET,
    build_steps: SECRET, build_network: PRIVATE, build: [{argv: ["make", SECRET], env: {TOKEN: SECRET}, network: true}],
    commands: [
      {id: "film", tier: "full", argv: ["./render.sh", SECRET, PRIVATE], env: {TOKEN: SECRET}, limits: {processes: 4096}, reference: {digest: DIGEST},
        outputs: ["out/film.mp4", PRIVATE + "/film.mp4", "../film.mp4", "a/../../film.mp4", ".git/x", "a/.git/x", "C:\\film.mp4", "c:film.mp4", "a\\b.mp4", "~/film.mp4", "~film.mp4",
          "a//b.mp4", "./b.mp4", "b.mp4/", "out/" + String.fromCharCode(7) + ".mp4", "out/" + String.fromCharCode(127) + ".mp4", "", 7, null, {path: SECRET}, "x".repeat(301)],
        cpus: "8 " + SECRET, gpus: -1, timeout: PRIVATE},
      {id: SECRET, tier: "full", outputs: ["hidden-1.mp4"]}, {id: "No Such Id", tier: "full", outputs: ["hidden-2.mp4"]},
      {id: PRIVATE, outputs: ["hidden-3.mp4"]}, {id: 7, outputs: ["hidden-4.mp4"]}, "film", null, [SECRET],
      {id: "odd", tier: SECRET, outputs: "hidden-5.mp4", cpus: 1.5, gpus: true, timeout: "900"}]};
  const expected = [["film", "full", "out/film.mp4", "CPUs: — · GPUs: —"], ["odd", "—", "", "CPUs: — · GPUs: —"]];
  // The block beside the plan, and the block in the manifest of an owner's own plan (which also lists its build steps).
  for (const page of [review(plan(hostile)), review(plan(undefined, {manifest: {checks: [], product: hostile}}))]) {
    assert.deepEqual(commands(page), expected);
    assert.equal(find(page, "#product-contract .product-count").textContent.startsWith("1 full. "), true);
    assert.equal(facts(page).Match, "known once the reference is frozen");
    // (What the block asks is one of two words: any other is dropped, and the card has no fact of it.)
    assert.deepEqual(named(page), ["build-steps", "match"]);
    // (A count that is no whole number is not shown: the steps the block lists are counted in its place.)
    assert.equal(facts(page)["Build steps"], "1 · 1 with the network");
    const text = shown(page);
    for (const word of [SECRET, PRIVATE, "/private", DIGEST, "TOKEN", "argv", "make", "4096", "hidden-", "No Such Id", "..", ".git", "C:", "c:", "~", "b.mp4", String.fromCharCode(7), String.fromCharCode(127), "xxxx"])
      assert.equal(text.includes(word), false, word);
  }
  // At most the sixteen commands and the eight outputs a manifest may declare.
  const many = {commands: Array.from({length: 20}, (_, at) => ({id: "c" + at, tier: "full", outputs: Array.from({length: 12}, (_, file) => "out/" + file + ".mp4")}))};
  const rows = commands(review(plan(many)));
  assert.deepEqual([rows.length, rows[15][0], rows[0][2]], [16, "c15", "out/0.mp4, out/1.mp4, out/2.mp4, out/3.mp4, out/4.mp4, out/5.mp4, out/6.mp4, out/7.mp4"]);
});

test("what the block asks a candidate's film to be held to is said before how renders are compared, and only where the plan's block says it", () => {
  // Before, nothing on the page said it: the word did not reach the page, and a review could not tell a film that
  // has to look the same as the original's from one that has to be the same frame for frame.
  const {accept, ...older} = BLOCK;
  for (const [word, shown] of [["visual", "visual"], ["exact", "exact"], ["Visual", undefined], ["tolerance", undefined], ["", undefined],
    [["exact"], undefined], [{exact: true}, undefined], [true, undefined], [1, undefined], [null, undefined]]) {
    const page = review(plan({...older, accept: word}));
    assert.equal(facts(page).Acceptance, shown, JSON.stringify(word));
    assert.deepEqual(named(page), shown ? ["build-steps", "acceptance", "match"] : ["build-steps", "match"], JSON.stringify(word));
  }
  // A plan whose block has no such field (one made before a block could say it) gets no such fact: the page
  // guesses nothing, and the rest of the card is what it was.
  const before = review(plan(older));
  assert.deepEqual(facts(before), {"Build steps": "2 · 1 with the network", Match: "known once the reference is frozen"});
  assert.deepEqual(commands(before), commands(review(plan(BLOCK))));
  // One text under the word, for both words; the same whichever the block asks.
  for (const word of ["visual", "exact"])
    assert.equal(find(review(plan({...older, accept: word})), '#product-contract [data-fact="acceptance"] .product-says').textContent,
      "Visual: the delivered film has to look the same as the original’s (every picture its encoder reads lies within fixed bounds of the "
      + "original’s picture) where the freeze finds that the job can hold it so, and to be the original’s frame for frame otherwise. "
      + "Exact: every frame and every audio unit has to be the original’s.");
  // What is asked and how renders are compared are two facts: each is said where the plan says it, whatever the other is.
  assert.deepEqual(facts(review(plan({...older, accept: "exact", match: "tolerance"}))),
    {"Build steps": "2 · 1 with the network", Acceptance: "exact", Match: "tolerance"});
  assert.deepEqual(facts(review(plan({...older, match: "visual"}))), {"Build steps": "2 · 1 with the network", Match: "visual"});
});

test("how renders are compared is said where the plan says it, and what a command runs with as the plan names it", () => {
  // (Before, the page knew two of the three ways renders are compared: a plan that named the third, visual, was
  // shown as one that names none, and the text under it said nothing of it. A way is named by its own word alone.)
  for (const [match, word] of [["exact", "exact"], ["tolerance", "tolerance"], ["visual", "visual"],
    ["sloppy", "known once the reference is frozen"], ["Visual", "known once the reference is frozen"], [["visual"], "known once the reference is frozen"],
    [true, "known once the reference is frozen"], [undefined, "known once the reference is frozen"]])
    assert.equal(facts(review(plan({...BLOCK, match}))).Match, word, String(match));
  assert.equal(find(review(plan(BLOCK)), '#product-contract [data-fact="match"] .product-says').textContent, "Exact: every frame and every audio unit is the reference’s. "
    + "Tolerance: the original’s own renders differ from each other, and a candidate may be no farther from its nearest original render "
    + "than a fixed multiple of what they differ by. "
    + "Visual: every picture a candidate’s encoder reads lies within fixed bounds of the reference’s picture, and its film is what the original’s own "
    + "encoder command turns those pictures into; the film need not be the reference’s frame for frame.");
  const runs = command => commands(review(plan({commands: [{id: "film", tier: "full", outputs: ["out/film.mp4"], ...command}]})))[0][3];
  assert.equal(runs({cpus: 0, gpus: 0, timeout: 0}), "CPUs: 0 · GPUs: 0 · at most 0 s");
  assert.equal(runs({cpus: 64, gpus: 2, timeout: 119}), "CPUs: 64 · GPUs: 2 · at most 119 s");
  assert.equal(runs({cpus: 64, gpus: 2, timeout: 120}), "CPUs: 64 · GPUs: 2 · at most 2 min");
  assert.equal(runs({timeout: 14400}), "CPUs: — · GPUs: — · at most 240 min");
  assert.equal(runs({timeout: 3600.5}), "CPUs: — · GPUs: — · at most 60 min");
  assert.equal(runs({cpus: -1, gpus: 1.5, timeout: -5}), "CPUs: — · GPUs: —");  // no number of a command is one below zero
  assert.equal(runs({cpus: "8", gpus: true, timeout: true}), "CPUs: — · GPUs: —");  // nor a word that reads like one
  // Build steps: none, some, and how many of them keep the network; a plan that says nothing of them gets a dash.
  const steps = block => facts(review(plan({commands: BLOCK.commands, ...block})))["Build steps"];
  assert.equal(steps({build_steps: 0, build_network: 0}), "0");
  assert.equal(steps({build_steps: 3, build_network: 0}), "3");
  assert.equal(steps({build_steps: 3, build_network: 2}), "3 · 2 with the network");
  assert.equal(steps({}), "—");
  assert.equal(steps({build: []}), "0");
  assert.equal(steps({build: "make"}), "—");
  assert.equal(steps({build: [{argv: ["make"]}, {argv: ["fetch"], network: true}, {argv: ["x"], network: "yes"}]}), "3 · 1 with the network");
  // Commands that are no list are none, and the page says so in its count.
  for (const none of ["film", {0: BLOCK.commands[0]}, 7, null]) {
    const empty = review(plan({commands: none}));
    assert.deepEqual([commands(empty), find(empty, "#product-contract .product-count").textContent.startsWith("0 full. ")], [[], true], JSON.stringify(none));
  }
  // A block without a probe counts none; one that names no goal or name gets no word of a selection page for them.
  const bare = review(plan({commands: [BLOCK.commands[1]]}, {name: "", goal: ""}));
  assert.equal(find(bare, "#product-contract .product-count").textContent.startsWith("1 full. "), true);
  assert.deepEqual([said(bare, "#project-name"), said(bare, "#project-goal")], ["Product contract", ""]);
});

test("a page made from the owner's own plan file, and a page nobody can submit from, show the same card", () => {
  // The owner's plan holds the block in its manifest, with the arguments and the build steps themselves.
  const raw = {kind: "video", accept: "visual", build: [{argv: ["make"], timeout: 900, network: true}, {argv: ["true"], timeout: 900}], commands: [
    {id: "film-small", tier: "probe", argv: ["./render.sh", "32"], outputs: ["out/film-32.mp4"], cpus: 8, gpus: 0, timeout: 90},
    {id: "film", tier: "full", argv: ["./render.sh"], outputs: ["out/film-64.mp4", "out/film-64.wav"], gpus: 1, timeout: 900}]};
  const reviewed = review(plan(BLOCK));
  const file = openPage({plan: plan(undefined, {manifest: {checks: [], product: raw}, git_head: undefined}), verification: null});
  assert.deepEqual(commands(file), commands(reviewed));
  assert.deepEqual(facts(file), facts(reviewed));
  for (const selector of CHOOSING) assert.equal(find(file, selector), null, selector);
  assert.deepEqual(all(file, "button, input, select, textarea"), []);
  // A manifest that names no acceptance is shown without that fact: the page reads the word, and holds no default
  // of its own for a block that has none. The rest of the card is the same.
  const {accept, ...unnamed} = raw;
  const silent = openPage({plan: plan(undefined, {manifest: {checks: [], product: unnamed}, git_head: undefined}), verification: null});
  assert.deepEqual([commands(silent), facts(silent)],
    [commands(reviewed), {"Build steps": "2 · 1 with the network", Match: "known once the reference is frozen"}]);
  // A page without a service keeps the badge its markup has, and says of its snapshot what any such page says.
  assert.equal(find(file, ".local-badge").textContent, "LOCAL · OFFLINE");
  assert.equal(said(file, "#snapshot-label"), "Local source snapshot");
  for (const head of ["not a commit", "/private/owner/film", 7]) assert.equal(said(openPage({plan: plan(BLOCK, {git_head: head}), verification: null}), "#snapshot-label"), "Local source snapshot");
  // The block beside the plan is the one that is read where a plan has both.
  const both = openPage({plan: plan({commands: [{id: "beside", tier: "full", outputs: []}]}, {manifest: {checks: [], product: raw}}), verification: null});
  assert.deepEqual(commands(both).map(row => row[0]), ["beside"]);
});

test("the key of the link a review is opened with leaves the address bar of a product manifest's page too", () => {
  const replaced = [], history = {replaceState: (state, title, address) => replaced.push(address)};
  review(plan(BLOCK), {location: {...LOCAL, search: "?key=the-page-key", pathname: "/", hash: ""}, history});
  assert.deepEqual(replaced, ["/"]);
  review(plan(BLOCK), {location: {...LOCAL, search: "", pathname: "/"}, history});
  assert.deepEqual(replaced, ["/"]);  // an address without a key is left as it is
});

test("the page of a plan without the block is the selection page it was, and so is the record of a job", () => {
  const ordinary = review(plan());
  const before = drawn(ordinary);
  // Whatever is no block is none: such a plan's page is drawn exactly as the page of a plan without the key.
  for (const none of [null, "video", 7, true, ["video"], []]) {
    assert.equal(drawn(review(plan(none))), before, JSON.stringify(none));
    assert.equal(drawn(review(plan(undefined, {manifest: {checks: [], product: none}}))), before, JSON.stringify(none));
  }
  // And it chooses: the presets are there and work, a unit can be unticked, the Submit is mounted, the chat is there.
  assert.deepEqual(["scope-core", "scope-all"].map(id => ordinary.element(id).disabled), [false, false]);
  assert.equal(ordinary.text("kept-value"), "3");
  ordinary.check("unit-driver", false);
  assert.equal(ordinary.text("kept-value"), "2");
  assert.equal(ordinary.text("scope-selection-label"), "Custom selection");
  ordinary.element("scope-all").click();
  assert.equal(ordinary.text("kept-value"), "3");
  assert.equal(typeof ordinary.context.NanolizeCapabilityView.selection, "function");
  assert.deepEqual([...ordinary.context.NanolizeCapabilityView.selection().excluded], []);
  assert.notEqual(find(ordinary, "#chat-input"), null);
  assert.equal(ordinary.element("limitations-panel").hidden, false);
  // A page that carries a verification or a report is the record of a job, not a review: it is drawn as it
  // always was, also where its plan declares a product.
  const verification = {capability_results: [], tests: {passed: 0, failed: 0, not_run: 0}};
  const report = {schema_version: 1, operation: "nanolize_report"};
  for (const [payload, without] of [[{plan: plan(BLOCK), verification}, {plan: plan(), verification}],
    [{plan: plan(BLOCK), verification: null, report}, {plan: plan(), verification: null, report}],
    [{plan: plan(undefined, {manifest: {checks: [], product: BLOCK}}), verification}, {plan: plan(), verification}]]) {
    const record = openPage(payload);
    assert.equal(find(record, "#product-contract"), null);
    for (const selector of ["#capability-tree", ".node-check", "#scope-core", "#export-button"]) assert.notEqual(find(record, selector), null, selector);
    assert.equal(typeof record.context.NanolizeCapabilityView.inspect, "function");
    assert.equal(drawn(record), drawn(openPage(without)));  // the block changes nothing of such a page
  }
});
