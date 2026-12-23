// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

/* Add report evidence to the existing graph; keep native layout and browsing. */
(function (root, factory) {
  "use strict";
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  root.NanolizeReport = api;
  if (typeof document !== "undefined") {
    const payload = JSON.parse(document.getElementById("nanolize-data").textContent);
    if (payload.report) api.controller = api.mount(payload, root.NanolizeCapabilityView);
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";
  // carried: kept code (every file of the capability is the original's in every candidate): no missing or failed obligation.
  const statuses = {verified:"Tested checks passed",partial:"Partly verified",failed:"Failed",unknown:"Not verified",retired:"Out of scope",
    carried:"Kept as the original's"};
  const evidenceLabels = {failed:"Failed direct checks",direct_passed:"Direct checks passed",direct_partial:"Some direct checks passed",related_passed:"Related checks passed",related_only:"Related evidence only",unverified:"No verification evidence",retired:"Out of scope"};
  const coverageLabels = {declared_checks_only:"Coverage: declared checks only; broader behavior is not established.",limited:"Coverage: limited; these records do not establish all module behavior.",not_established:"Coverage: not established."};
  const finite = value => typeof value === "number" && Number.isFinite(value);
  const lines = value => finite(value) ? value.toLocaleString("en-US") : "Unmapped";
  // What a report says of the author's access to the original. The statement is the same for every
  // delivery: each author call could read the original's source of the capabilities it worked on,
  // so no check's pass shows more than that the behavior was kept. What the job recorded follows in
  // numbers: the author calls that were lent original files, with what each was lent and opened
  // (summary.source_consulted), and what repairs were told of failed assertions (summary.assertion_values).
  const SOURCE_STATEMENT="The author could read the original's source of every checked capability. A passing check shows that the behavior was kept, not that it was written without sight of the original.";
  const callKinds={initial:"First implementation",implement:"Implementation",repair:"Repair",optimize:"Size optimization",performance:"Performance repair"};
  const plural=(n,one,many)=>n+" "+(n===1?one:many);
  function sourceAccess(summary) {
    const consulted=summary?.source_consulted, told=finite(summary?.assertion_values?.cases) && summary.assertion_values.cases>0 ? summary.assertion_values.cases : 0;
    const differed=finite(summary?.assertion_values?.output_differences) && summary.assertion_values.output_differences>0 ? summary.assertion_values.output_differences : 0;
    const listed=Array.isArray(consulted?.calls)?consulted.calls.filter(call=>call && finite(call.files)):[];
    const calls=finite(consulted?.author_calls) && consulted.author_calls>0 ? consulted.author_calls : listed.length;
    const known=listed.filter(call=>finite(call.opened)), unknown=listed.length-known.length;
    const draft=listed.filter(call=>call.job==="draft").length;
    const note=[];
    if(calls) {
      // Each job lends from the same original: its distinct files are counted for it alone, never added to the other's.
      const distinct=[finite(consulted.files)&&consulted.files>0?plural(consulted.files,"distinct file","distinct files")+" in this job":"",
        finite(consulted.draft_files)&&consulted.draft_files>0?plural(consulted.draft_files,"distinct file","distinct files")+" in the draft job":""].filter(Boolean);
      note.push(plural(calls,"author call was","author calls were")+" lent original files"+(distinct.length?" ("+distinct.join(", ")+")":"")+".");
      if(draft)note.push(plural(draft,"of them is a call","of them are calls")+" of the draft job, which wrote the first implementation this job imported.");
      // Counted call by call: a file lent to several calls is lent, and may be opened, in each.
      if(known.length)note.push("Counted call by call, the sessions opened "+known.reduce((sum,call)=>sum+call.opened,0)+" of "+known.reduce((sum,call)=>sum+call.files,0)+" files lent"+(unknown?" in the "+plural(known.length,"call","calls")+" whose runner reports it":"")+".");
      if(unknown)note.push("For "+plural(unknown,"call","calls")+" the number of files opened is not available: the runner does not report it.");
      if(finite(consulted.calls_not_listed)&&consulted.calls_not_listed>0)note.push(plural(consulted.calls_not_listed,"later call is","later calls are")+" counted and not listed.");
    }
    if(told)note.push("Repair calls were told what the failed assertions of "+plural(told,"failing case","failing cases")+" compared.");
    if(differed)note.push("Repair calls were told the first line in which the output of "+plural(differed,"failed check","failed checks")+" differed from the original's.");
    return {statement:SOURCE_STATEMENT,note:note.join(" "),
      calls:listed.map((call,index)=>({number:index+1,job:call.job==="draft"?"Draft job":"This job",kind:callKinds[call.mode] || (typeof call.mode==="string"?call.mode.replaceAll("_"," "):"Author call"),
        files:call.files,omitted:finite(call.omitted)?call.omitted:0,opened:finite(call.opened)?String(call.opened):"Not available",
        overlap:finite(call.overlap_percent)?Math.round(call.overlap_percent)+"%":"Not measured"})),draft:draft>0};
  }
  // How much of the delivered code repeats the original line for line (summary.original_overlap), and
  // the two values the job marked by. They are marks to read the numbers against: only a job whose
  // owner turned the refusal on (refused_saves) could send files back for them.
  function overlapText(overlap) {
    if(!overlap || !finite(overlap.compared_lines) || !finite(overlap.percent))return "";
    const marks=[finite(overlap.mark_percent)?overlap.mark_percent+"% of the whole":"",
      finite(overlap.mark_function_percent)?overlap.mark_function_percent+"% of a function of "+(finite(overlap.function_lines)?overlap.function_lines:"several")+" compared lines or more":""].filter(Boolean);
    const whole=overlap.percent+"% of the "+overlap.compared_lines.toLocaleString("en-US")+" compared lines of the delivered code repeat the original line for line"
      +(finite(overlap.mark_percent)?(overlap.percent>overlap.mark_percent?", above the mark of "+overlap.mark_percent+"%":", within the mark of "+overlap.mark_percent+"%"):"")+".";
    const functions=finite(overlap.mark_function_percent)?" "+(overlap.functions_marked>0?plural(overlap.functions_marked,"function repeats","functions repeat"):"No function repeats")+" the original by more than "+overlap.mark_function_percent+"%.":"";
    const rule=marks.length?" The marks ("+marks.join("; ")+") "+(overlap.refused_saves?"were limits in this job: a save over them could be sent back to its author to be written again, a file a limited number of times.":"are thresholds for reading these numbers: no save was refused for them."):"";
    return whole+functions+rule+" Compared are function bodies and other statements, not signatures, imports, comments or docstrings; renamed variables escape the comparison.";
  }
  // The block of a report's overall section that says what the author read of the original: the
  // statement, what the job recorded call by call and the overlap. Built with the page's element
  // factory (``make``), so it can be built and read without a browser.
  function consultedBlock(make,summary) {
    const access=sourceAccess(summary);
    const consulted=make("div");consulted.id="report-source-consulted";
    consulted.append(make("strong","What the author could read of the original"),make("p",access.statement));
    if(access.note)consulted.append(make("p",access.note));
    if(access.calls.length) {
      const disclosure=make("details",null,"report-check-disclosure"),table=make("table",null,"effort-table");
      disclosure.append(make("summary","Show what each of "+access.calls.length+" author calls was lent"));
      const columns=["Call",...(access.draft?["Job"]:[]),"Kind","Files lent","Cut by a limit","Opened","Overlap after the call"];
      const head=make("thead"),top=make("tr");for(const label of columns){const th=make("th",label);th.scope="col";top.append(th);}head.append(top);table.append(head);
      const body=make("tbody");
      for(const call of access.calls) {
        const row=make("tr");row.dataset.lentCall=String(call.number);
        const cells=[String(call.number),...(access.draft?[call.job]:[]),call.kind,String(call.files),String(call.omitted),call.opened,call.overlap];
        cells.forEach((text,index)=>{const cell=make("td",text);cell.dataset.label=columns[index];row.append(cell);});
        body.append(row);
      }
      table.append(body);disclosure.append(table);consulted.append(disclosure);
    }
    const repeated=overlapText(summary?.original_overlap);
    if(repeated) {
      consulted.append(make("strong","Overlap with the original"),make("p",repeated));
      const marked=summary?.original_overlap.marked_functions || [];
      if(marked.length) {
        const disclosure=make("details",null,"report-check-disclosure"),list=make("ul");
        disclosure.append(make("summary","Show "+plural(marked.length,"function","functions")+" over the mark for one function"));
        for(const item of marked)list.append(make("li",item.path+" · "+item.function+": "+item.percent+"% of "+plural(item.lines,"compared line","compared lines")));
        disclosure.append(list);consulted.append(disclosure);
      }
    }
    return consulted;
  }
  // The classes of the scope check by the names the selection page gives them (SCOPE_LABELS of
  // understanding-graph.js, in lower case; tests/report-view.test.cjs holds the two together).
  const scopeClassLabels={kept_uses_removed:"kept files that use left-out files",init_imports_removed_module:"whole-module imports of what is left out",
    init_reexports_removed:"re-exports of what is left out",runs_at_import:"code that runs at import",
    undeclared_dependencies:"undeclared dependencies among kept capabilities",interface_gaps:"symbols outside the declared interface",
    hints:"hints",unreachable_resources:"files no route brings into a candidate",readiness:"readiness audit",bind_missing:"manifest not bound"};
  // What the missing index cost that check (structure_index.without_index: names of its classes): the
  // classes it did not make, and the ones it made from the import table alone. "" where none is named.
  function withoutIndexText(cost) {
    const named=value=>[...new Set(Array.isArray(value)?value.filter(name=>typeof name==="string"&&Object.hasOwn(scopeClassLabels,name)):[])].map(name=>scopeClassLabels[name]);
    const missing=named(cost?.missing), reduced=named(cost?.reduced);
    return (missing.length?"; not checked for want of an index: "+missing.join(", "):"")
      +(reduced.length?"; checked from the import table alone, which finds less: "+reduced.join(", "):"");
  }
  // Whether the job had a structure index (summary.structure_index: a state and the code of a reason,
  // which the delivery read from the job's own records and from nothing its host said). A job that ran
  // without one, or whose manifest was not bound to the one its scope check read, says so in one
  // sentence; a job without one also names there what that cost its scope check, class by class. A
  // bound job and a report without the record say nothing ("").
  function structureIndexText(record) {
    const state=record?.state, reason=typeof record?.reason==="string"&&/^[a-z][a-z0-9_]*$/.test(record.reason)?record.reason.replaceAll("_"," "):"";
    if(state==="none")return "This job ran without a structure index"+(reason?" (the index its review had read could no longer be used: "+reason+")":"")
      +": its scope check was made from the import table alone, and its authors and its controller were told nothing from an index"
      +withoutIndexText(record.without_index)+".";
    if(state==="unbound")return "The capability manifest of this job was not bound to the structure index"
      +(record.reason==="bind_missing"?", although it could have been":reason?" (a bind refuses it: "+reason+")":"")
      +": its scope check read the index, but the selection page drew no relations between capabilities, and its authors and its controller were told nothing from the index.";
    return "";
  }
  // The note a report page shows for it, above the graph; null where there is nothing to say. Built with
  // the page's element factory (``make``), like the block below, so it can be read without a browser.
  function structureIndexNote(make,summary) {
    const text=structureIndexText(summary?.structure_index);
    if(!text)return null;
    const note=make("p",text,"report-note");note.id="report-structure-index";
    return note;
  }
  // Files of capabilities the selection left out that the delivered code holds again (summary.scope_drift:
  // two counts the delivery found, no path and no capability's name). One line; "" where there are none.
  function scopeDriftText(drift) {
    const count=value=>Number.isInteger(value)&&value>0?value:0, files=count(drift?.files), capabilities=count(drift?.capabilities);
    if(!files||!capabilities)return "";
    return "The delivered code holds again "+plural(files,"file","files")+" of "+plural(capabilities,"capability","capabilities")
      +" that the selection left out: this delivery is wider than the scope that was chosen.";
  }
  // Its note; null where there is nothing to say.
  function scopeDriftNote(make,summary) {
    const text=scopeDriftText(summary?.scope_drift);
    if(!text)return null;
    const note=make("p",text,"report-note");note.id="report-scope-drift";
    return note;
  }
  // The notes a report page shows between its outcomes and its graph, in their order: the structure index,
  // then the scope drift. Only the ones that have something to say.
  function summaryNotes(make,summary) {
    return [structureIndexNote(make,summary),scopeDriftNote(make,summary)].filter(Boolean);
  }
  // What a replay of the left-out original tests on the delivered code counted (summary.original_replay).
  // A measure made after the delivery was decided: it changed no status and no author saw it.
  function replayText(replay) {
    if(!replay)return "";
    if(replay.status==="off")return "The replay of these tests on the delivered code was switched off by the owner.";
    if(replay.status!=="completed")return "The replay of these tests on the delivered code could not be made ("+(replay.reason || replay.status)+").";
    const open=replay.summary.public,tied=replay.summary.coupled,again=replay.summary.kept;
    const criteria=again.tests?" "+again.tests+" are acceptance criteria again: the job's own checks run them, and they are not counted here"
      +(again.regressed?" ("+again.regressed+" of them, run with a file they share with tests that left, pass no more there)":"")+".":"";
    const skipped=replay.summary.files_not_replayed?" "+replay.summary.files_not_replayed+" test files hold no test that left and were not run.":"";
    const closing=" The replay is a measure, not a criterion: it changed no status and no author saw it.";
    // Nothing left to ask: every test of these checks is a criterion again or was set aside.
    if(!open.tests&&!tied.tests)return "No test of these checks was replayed after delivery: none of them left acceptance."+criteria+skipped;
    const ran="Replayed after delivery on the original and on the delivered code ("+replay.summary.files+" test files, "
      +replay.summary.cases.original+" cases run on the original and "+replay.summary.cases.candidate+" on the delivered code): ";
    // Tests that pass on the original and whose file's run on the delivered code ended without a result
    // (out of time, not started): nothing was learned of them, and they are no difference.
    const idle=group=>group.original_passed-group.candidate_passed-group.regressed;
    const unasked=group=>idle(group)>0?" "+idle(group)+" more were not run on the delivered code (their file's run ended without a result), which says nothing of them.":"";
    const coupled=tied.tests?"Of "+tied.original_passed+" structure-coupled ones that pass on the original, "+tied.regressed+" pass no more, which a rewrite is free to cause."+unasked(tied):"";
    // With the public tests recovered, the group a behaviour difference is read from is empty by construction:
    // say what was measured, so that "0 of 0" does not read as "no difference found".
    const measured=open.tests?"of "+open.original_passed+" public test functions that pass on the original, "+open.candidate_passed
        +" pass on the delivered code and "+open.regressed+" do not."+unasked(open)+(coupled?" "+coupled:"")
      :"no test function that uses only the public interface left acceptance, so this replay can show no behaviour difference. "
        +"What it measured is the structure-coupled tests. "+coupled;
    return ran+measured+criteria+skipped
      +(replay.summary.files_without_result?" "+replay.summary.files_without_result+" runs ended without a result of their own.":"")+closing;
  }
  // The same for one module, from the counts of each group of its tests (original_replay.view's capabilities):
  // its public tests that left acceptance, or that none did and what the replay ran of the module then.
  function moduleReplayText(groups) {
    // (A row written before the groups were given is the public group's counts alone.)
    const open=groups.public || groups,tied=groups.coupled || {},again=groups.kept || {};
    const idle=group=>group.original_passed-group.candidate_passed-group.regressed;
    const unasked=group=>idle(group)>0?" "+idle(group)+" more were not run on the delivered code, which says nothing of them.":"";
    if(open.tests)return "Replayed after delivery: of "+open.original_passed+" public test functions of this module that pass on the original, "
        +open.candidate_passed+" pass on the delivered code and "+open.regressed+" do not."+unasked(open);
    // With the public tests recovered every module read "none left" and nothing else: say what did run.
    return "Replayed after delivery: no public test function of this module left acceptance, so the replay shows no behaviour difference for it."
      +(tied.tests?" Of "+tied.original_passed+" structure-coupled ones that pass on the original, "+tied.regressed
        +" pass no more, which a rewrite is free to cause."+unasked(tied):"")
      +(again.tests?" "+again.tests+" are acceptance criteria again: the job's own checks run them"
        +(again.replayed?"; of the "+again.replayed+" that ran here with a file they share with tests that left, "+again.original_passed
          +" pass on the original and "+again.regressed+" of those pass no more":"")+".":"");
  }
  // What the performance acceptance of a job measured against the original (summary.performance, from
  // performance_evidence.public): how many designed benchmarks were criteria, how those came out on the
  // delivered code, where they ran, how many of them the processor time decided and what the job spent
  // on performance repairs. Numbers and enums only; no benchmark is named. Only a job whose owner
  // turned the acceptance on has it: "" otherwise.
  // A job measures what the project itself declares (its scope "declared", the default): the claims of
  // the owner's setting, each a sentence of the project's documents or a task of its own benchmark code.
  // Its summary then also lists them (claims: each with the project's own words and where they stand),
  // and the page shows each under these sentences (performanceClaimsBlock). A project that declares
  // none has nothing to be held to: not_declared, which is neither preserved nor a gap, and is said in
  // one sentence with no number beside it. A job that measures its leaves (scope "leaves", and every
  // job from before there were scopes, whose summary names none) reads as it always did.
  const performanceLabels = {passed:"preserved",failed:"not preserved",inconclusive:"not established",no_criteria:"not measured",not_measured:"not measured",
    not_declared:"none declared"};
  const NOT_DECLARED="The project declares no performance, so none was held.";
  // rewrite_progress.performance_acceptance in the headline of a job's priorities, between behavior and size.
  const performanceAcceptance = {passed:"Performance preserved",not_preserved:"Performance not preserved",not_established:"Performance not established",
    not_declared:"No performance declared",not_applicable:"No performance claim to measure"};
  // Where a comparison ran: on a node through the job's check executor, where the job's process runs,
  // or in that process because the node could not export a commit.
  const performancePlaces = {slurm:"Measured on a compute node",local:"Measured where the job ran",worker:"Measured in the job's own process"};
  // Why a claim is not measured, or is measured and decides nothing: every code a performance contract
  // may give (performance.NOT_MEASURED; tests/test_report_site.py holds the two together), in a few
  // plain words. A code without words here is shown as it is, with spaces for its underscores.
  // The language a benchmark file is written in, where it is another than Python (the verifier's names), as a reader says it.
  const benchmarkLanguages = {python:"Python",node:"JavaScript or TypeScript",cpp:"C or C++",rust:"Rust",go:"Go",php:"PHP"};
  const claimReasons = {
    capability_not_selected:"its capability is not a selected leaf of this job",
    internal_capability:"its capability is internal and reached only through others",
    exempted:"the owner exempted its capability from tests",
    no_exclusive_python_source:"its capability has no Python source file of its own",
    kept_as_original:"the job keeps the code of its capability as the original has it",
    capability_groups_others:"its capability only groups others and names no leaf that does the work",
    capability_questioned:"the capability it names is not the one its own source reaches",
    language_without_designed_benchmark:"no benchmark is designed for the language of its capability",
    no_exclusive_source:"its capability has no source file of its own",
    no_build_shell:"the manifest names no build shell for the language of its capability",
    no_own_compile_unit:"its capability owns nothing that is compiled alone",
    slowed_build_failed:"the project does not build with the source of its capability slowed",
    no_node_test_runner:"the job has no vitest or Jest command to run a benchmark of its capability",
    no_php_test_runner:"the job has no PHPUnit command to run a benchmark of its capability",
    build_failed_on_original:"the original could not be built to measure it",
    over_limit:"its benchmark passed a limit of processes or of memory on the original",
    no_gpu_available:"it runs on a GPU and none could be had",
    designer_declined:"the designer wrote no benchmark for it",
    no_accepted_file:"no benchmark file of it was accepted",
    beyond_max_benchmarks:"the job already had as many benchmarks as its owner allows",
    design_not_run:"the design of its benchmark did not run to its end",
    trial_unavailable:"its benchmark could not be timed on the original",
    fails_on_original:"its benchmark raises an error on the original",
    too_slow:"its benchmark takes too long on the original",
    not_reported:"the benchmark runner did not run its benchmark",
    no_function_bodies:"its capability has no function that can be made slower",
    fails_when_slowed:"its benchmark raises an error once its capability is made slower",
    slowed_run_stopped:"its benchmark did not end in time once its capability was made slower",
    original_failed:"its benchmark failed on the original in one of the runs",
    checks_modified_inputs:"its benchmark changed files of the project that other runs read",
    runtime_audit:"its benchmark did not import the project from the tree under test",
    budget_exhausted:"the time for the design ran out before it was measured",
    export_unavailable:"the original could not be exported to measure it",
    symlink_escapes_export:"the original holds a link that leads out of its tree",
    frozen_tree_mismatch:"the original could not be exported as it was frozen",
    symlinked_source:"a source file of its capability is a link",
    slowdown_not_detected:"its benchmark did not get slower when its capability was made slower",
    leaf_not_entered:"its benchmark made no call into the source files of its capability",
    too_noisy:"two runs of the original differed too much on its benchmark",
    command_not_measured:"the command claim it names was not measured on the original",
    command_without_criterion:"no number of the command claim it names is a criterion"};
  function claimReasonText(reason) {
    if(typeof reason!=="string"||!/^[a-z][a-z0-9_]*$/.test(reason))return "";
    return Object.hasOwn(claimReasons,reason)?claimReasons[reason]:reason.replaceAll("_"," ");
  }
  // The worst the criteria of a measured claim showed against the original (a claim's outcome).
  const claimOutcomes = {passed:"held its performance",slower:"slower than allowed",error:"raised an error on the delivered code",
    timed_out:"did not finish within the time limit",inconclusive:"no conclusive measurement"};
  // The claims the summary of a job of scope "declared" lists (performance_evidence.claim_rows): the rows
  // that name a claim. None for any other summary, and none where the project declares nothing.
  function performanceClaims(performance) {
    return performance?.scope==="declared"&&performance.status!=="not_declared"&&Array.isArray(performance.claims)
      ?performance.claims.filter(claim=>claim&&typeof claim==="object"&&typeof claim.id==="string"&&claim.id):[];
  }
  // Where a claim stands in the project: the quoted words, with the file and the line.
  function claimSourceText(claim) {
    const source=claim?.source&&typeof claim.source==="object"?claim.source:{};
    const quote=typeof source.quote==="string"&&source.quote?"“"+source.quote+"”":"";
    const place=[typeof source.file==="string"?source.file:"",Number.isInteger(source.line)?"line "+source.line:""].filter(Boolean).join(", ");
    return quote&&place?quote+" ("+place+")":quote||place;
  }
  // Whether the comparison bound to the delivered code measured a benchmark of the claim (the row's
  // ``compared``). A row's status "measured" says only that a benchmark of the claim is frozen: it was timed
  // on the original when the contract was frozen. A row written before rows said so (no ``compared``) was
  // compared where it has an outcome, and is taken as not compared otherwise.
  function claimCompared(claim) {
    return Object.hasOwn(claim,"compared")?claim.compared===true:Object.hasOwn(claimOutcomes,claim.outcome ?? "");
  }
  // How the job measures a claim (the row's ``way``, performance.WAYS), in one clause: by a benchmark designed
  // for it, or by a command claim of the project, which the row names (``command``, a claim's id). "" for a row
  // that says neither: one of the way "none", and every row of a job from before rows said their way.
  const claimCommandText = claim => claim?.way==="command"&&typeof claim.command==="string"&&/^[a-z0-9][a-z0-9-]{0,39}$/.test(claim.command)
    ?"the project's command "+claim.command:"";
  function claimWayText(claim) {
    if(claim?.way==="designed")return "by a designed benchmark";
    return claimCommandText(claim)&&"by "+claimCommandText(claim);
  }
  // How a claim ended, with its way where the row says one (claimWayText).
  // - Its benchmark was measured on the delivered code: on which device, with how many GPUs (a measurement
  //   uses one at most, whatever number the project's own statement names, which is said beside it), and the
  //   worst its criteria showed; one without a criterion decides nothing, and says why.
  // - A benchmark is frozen for it and the delivered code was not measured against it: said as that, for which
  //   device, with why where the row says (``uncompared``) and that it decides nothing where it has no
  //   criterion. Never "measured on", and no number of GPUs: none was used.
  // - It has no benchmark at all (any other status): not measured, and why. Two such claims are told apart.
  //   One that was owed no measurement (the row's ``excused``: the plan said before the job was submitted that
  //   it would not be measured, for a reason that excuses it) says that. One that says its way and is not
  //   excused was to be measured, by what its way names: it is one the delivery owes. A row that says neither
  //   (a job from before rows said their way) reads as it always did.
  function claimResultText(claim) {
    const why=claimReasonText(claim?.reason),by=claimWayText(claim);
    if(claim?.status!=="measured") {
      const said=claim?.excused===true?", said before the job was submitted"
        :["designed","command","none"].includes(claim?.way)?", though it was to be measured"+(by?" "+by:""):"";
      return "not measured"+said+(why?": "+why:"");
    }
    // The language its benchmark files are written in, where the row names one (another than Python), said last.
    const written=typeof claim.language==="string"&&Object.hasOwn(benchmarkLanguages,claim.language)?"; benchmark in "+benchmarkLanguages[claim.language]:"";
    return claimMeasuredText(claim,why,by)+written;
  }
  function claimMeasuredText(claim,why,by) {
    const device=claim.device==="gpu"?"GPU":"CPU",idle=claim.criteria===0?"decides nothing"+(why?": "+why:""):"";
    if(!claimCompared(claim)) {
      // Why a comparison that ran left its benchmark out: said of the comparison, not of the design (claimReasons).
      const comparing={no_gpu_available:"no GPU could be had",budget_exhausted:"the job's time ran out before it was measured",
        export_unavailable:"a tree could not be exported to measure it"};
      const left=Object.hasOwn(comparing,claim.uncompared)?comparing[claim.uncompared]:claimReasonText(claim.uncompared);
      // What is frozen: the benchmark designed for the claim, or the figures of the project's command it names.
      const frozen=claim.way==="designed"?"designed benchmark":claimCommandText(claim) || "benchmark";
      return frozen+" frozen on "+device+" (timed on the original when the contract was frozen); the delivered code was not measured against it"
        +(left?": "+left:"")+(idle?"; "+idle:"");
    }
    const named=Number.isInteger(claim.claimed_gpus)&&claim.claimed_gpus>0?claim.claimed_gpus:0;
    const measured="measured"+(by?" "+by:"")+" on "+device+" with "+plural(claim.gpus===1?1:0,"GPU","GPUs")+(named?" — the project names "+named:"");
    if(Object.hasOwn(claimOutcomes,claim.outcome))return measured+": "+claimOutcomes[claim.outcome];
    return measured+(idle?", "+idle:"");
  }
  // The claims as a table under the sentences: the claim, the project's words where it stands, what is
  // measured and how it ended. Built with the page's element factory (``make``), which sets every
  // text as text, so it can be built and read without a browser. null for a summary that lists no
  // claim: a job that measures its leaves, and a project that declares nothing.
  function performanceClaimsBlock(make,performance) {
    const claims=performanceClaims(performance);
    if(!claims.length)return null;
    const columns=["Claim","The project's words","What is measured","Measurement"];
    const table=make("table",null,"effort-table claims-table"),head=make("thead"),top=make("tr");table.id="report-performance-claims";
    for(const label of columns){const th=make("th",label);th.scope="col";top.append(th);}head.append(top);table.append(head);
    const body=make("tbody");
    for(const claim of claims) {
      const row=make("tr");row.dataset.claim=claim.id;
      const cells=[claim.id,claimSourceText(claim) || "—",typeof claim.measures==="string"&&claim.measures?claim.measures:"—",claimResultText(claim)];
      cells.forEach((text,index)=>{const cell=make("td",text);cell.dataset.label=columns[index];row.append(cell);});
      body.append(row);
    }
    table.append(body);
    return table;
  }
  // The command claims a summary lists (performance_evidence.command_rows): the project's own benchmark commands
  // that the job's manifest declares, each with its numbers. The rows that name a claim; none for a summary
  // without them.
  function performanceCommands(performance) {
    return performance?.status!=="not_declared"&&Array.isArray(performance?.commands)
      ?performance.commands.filter(row=>row&&typeof row==="object"&&typeof row.id==="string"&&/^[a-z0-9][a-z0-9-]{0,39}$/.test(row.id)):[];
  }
  const commandNumbers = row => (Array.isArray(row.numbers)?row.numbers:[])
    .filter(number=>number&&typeof number==="object"&&typeof number.name==="string"&&/^[a-z][a-z0-9_]{0,39}$/.test(number.name));
  const commandOutcomes = {passed:"within the allowed difference",slower:"worse than allowed",error:"the measurement failed on the delivered code",
    timed_out:"did not finish within the time limit",inconclusive:"no conclusive measurement"};
  // Why a command claim is not measured, a number of it is no criterion or a comparison did not decide it, for
  // the codes that a build or a limit of a step gives (performance_commands.REASONS, and what a comparison says
  // of a number): the run page's words (run-dashboard.js, COMMAND_REASONS and COMMAND_OUTCOMES), with "the
  // delivered code" for the candidate. Every other code is shown as it is, with spaces for its underscores.
  const commandReasons = {
    build_failed_on_original:"the command's program does not build on the original",
    build_not_configured:"the command is built by the job's preparation recipes, and the job has none",
    over_limit:"a run of the command was ended for a limit of processes or of memory",
    build_failed:"the command's program did not build on the delivered code",
    original_build_failed:"the command's program did not build on the original in this comparison"};
  function commandReasonText(reason) {
    if(typeof reason!=="string"||!/^[a-z][a-z0-9_]{0,63}$/.test(reason))return "";
    return Object.hasOwn(commandReasons,reason)?commandReasons[reason]:reason.replaceAll("_"," ");
  }
  // How one number of a command claim ended: what the comparison showed of it (how much worse or better the
  // delivered code's median is, with what it was allowed), that it is no criterion and why (not stable enough on
  // the original), or that the delivered code was not measured against it. A reason is said in the words of
  // commandReasons, else it is its code in words.
  function commandResultText(row,number) {
    const code=commandReasonText;
    const why=code(number.reason),criterion=number.criterion===true;
    const difference=!finite(number.slower_percent)?"":number.slower_percent>0
      ?number.slower_percent+"% worse"+(finite(number.tolerance_percent)?" (allowed "+number.tolerance_percent+"%)":""):(-number.slower_percent)+"% better";
    if(!criterion)return ["no criterion"+(why?": "+why:""),difference].filter(Boolean).join("; ");
    if(row.compared!==true)return "the delivered code was not measured against it"+(code(row.uncompared)?": "+code(row.uncompared):"");
    const outcome=Object.hasOwn(commandOutcomes,number.status ?? "")?commandOutcomes[number.status]:"";
    return [outcome+(why&&number.status!=="passed"&&number.status!=="slower"?": "+why:""),difference].filter(Boolean).join("; ");
  }
  // The command claims as a table under the sentences, one row for each number: the claim, what it measures,
  // the number and which way is better, the medians of the original and of the delivered code, and how it
  // ended. A claim that never ran on the original has one row that says why. Built with the page's element
  // factory (``make``), as the claims' table. null for a summary that lists no command claim.
  function performanceCommandsBlock(make,performance) {
    const commands=performanceCommands(performance);
    if(!commands.length)return null;
    const columns=["Command claim","What is measured","Number","Original","Delivered code","Result"];
    const table=make("table",null,"effort-table claims-table"),head=make("thead"),top=make("tr");table.id="report-performance-commands";
    for(const label of columns){const th=make("th",label);th.scope="col";top.append(th);}head.append(top);table.append(head);
    const body=make("tbody"),figure=value=>finite(value)?String(Math.round(value*1000)/1000):"—";
    for(const claim of commands) {
      const measures=typeof claim.measures==="string"&&claim.measures?claim.measures:"—",numbers=commandNumbers(claim);
      const reason=commandReasonText(claim.reason);
      const lines=claim.status!=="measured"||!numbers.length?[[claim.id,measures,"—","—","—","not measured"+(reason?": "+reason:"")]]
        :numbers.map(number=>[claim.id,measures,number.name+" ("+(number.direction==="higher"?"higher":"lower")+" is better)",
            figure(number.original),claim.compared===true?figure(number.candidate):"—",commandResultText(claim,number)]);
      for(const cells of lines) {
        const row=make("tr");row.dataset.claim=claim.id;
        cells.forEach((text,index)=>{const cell=make("td",text);cell.dataset.label=columns[index];row.append(cell);});
        body.append(row);
      }
    }
    table.append(body);
    return table;
  }
  function performanceText(performance) {
    if(!performance)return "";
    // Nothing was measured and nothing was to be held: the one sentence, and no number of a benchmark or a repair.
    if(performance.status==="not_declared")return NOT_DECLARED;
    const whole=value=>finite(value)&&value>0?value:0,some=(n,one,many)=>n+" "+(n===1?one:many);
    // The numbers of the command claims are benchmarks of the summary's counts and no designer's: said apart.
    const commands=performanceCommands(performance),printed=commands.flatMap(commandNumbers),steady=printed.filter(number=>number.criterion===true).length;
    const benchmarks=Math.max(0,whole(performance.benchmarks)-printed.length),criteria=Math.max(0,whole(performance.criteria)-steady);
    const tolerance=finite(performance.tolerance_percent)?performance.tolerance_percent+"%":"the owner's tolerance";
    const aside=Object.entries(performance.not_criteria?.by_reason || {}).filter(([,n])=>n>0).map(([reason,n])=>n+" "+reason.replaceAll("_"," ")).join(", ");
    // A job that measures what the project declares speaks by claim, then of the benchmarks designed for the
    // claims. What has no criterion is said claim by claim in the table. Three things are counted where a
    // comparison ran: the claims measured on the delivered code (how many of them with a GPU, how many
    // deciding nothing), those with a frozen benchmark the delivered code was not measured against, and
    // those with no benchmark. Where none ran nothing was measured on the delivered code, so only this is
    // said: how many claims have a frozen benchmark, and how many have none.
    const claims=performanceClaims(performance),ran=["passed","failed","inconclusive"].includes(performance.status);
    const sentences=[];
    if(claims.length) {
      const frozen=claims.filter(claim=>claim.status==="measured"),none=claims.length-frozen.length;
      const compared=frozen.filter(claimCompared),left=frozen.length-compared.length;
      const beside=[compared.filter(claim=>claim.gpus===1).length,compared.filter(claim=>claim.criteria===0).length];
      const said=[beside[0]?beside[0]+" with a GPU":"",beside[1]?beside[1]+" deciding nothing":""].filter(Boolean).join(", ");
      const counted=ran?[compared.length+" measured on the delivered code"+(said?" ("+said+")":""),
          left?left+" with a frozen benchmark that was not measured on the delivered code":"",none?none+" with no benchmark":""].filter(Boolean)
        :[frozen.length+(frozen.length===1?" has":" have")+" a frozen benchmark",none+(none===1?" has":" have")+" none"];
      // Whether a benchmark was to be designed for any claim: for one whose way is "designed", and for one whose
      // row does not say its way (a job from before rows said it), since one may have been.
      const designing=claims.some(claim=>!["command","none"].includes(claim.way));
      sentences.push("The project declares "+some(claims.length,"performance claim","performance claims")+": "
        +[counted.slice(0,-1).join(", "),counted.at(-1)].filter(Boolean).join(" and ")+".",
        benchmarks?criteria+" of "+some(benchmarks,"benchmark designed for them","benchmarks designed for them")
          +(criteria===1?" was a criterion":" were criteria")+" (one only after it noticed an artificial slowdown of its claim's capability)."
          +(aside?" Not criteria: "+aside+".":"")
        // Where the design of the benchmarks did not run to its end (a claim's row says so) none was designed,
        // which is another thing than "none was accepted". By the claims, whatever the delivered candidate's
        // record gives as its reason: a job whose candidate was never accepted has another one there.
        :claims.some(claim=>claim.reason==="design_not_run")?"The design of the job's benchmarks did not run to its end."
          // Nor was one accepted or refused where none was to be designed: every claim is measured by a command
          // of the project, or by nothing. Nothing is said of designed benchmarks then.
          :designing?"No benchmark designed for them was accepted.":"");
    } else if(benchmarks||!commands.length) {
      sentences.push(benchmarks?criteria+" of "+some(benchmarks,"designed performance benchmark","designed performance benchmarks")
          +(criteria===1?" was a criterion":" were criteria")+" (a timed one only after it noticed an artificial slowdown of its leaf)."
          +(aside?" Not criteria: "+aside+".":"")
        :"No performance benchmark was designed for the selected leaves.");
      const leaves=performance.leaves;
      if(leaves&&whole(leaves.without_criteria))sentences.push(some(whole(leaves.measured),"selected leaf has","selected leaves have")+" a criterion and "
        +whole(leaves.without_criteria)+" have none, so nothing is claimed for those.");
    }
    if(commands.length)sentences.push("The project's own benchmark commands: "+some(commands.length,"command claim","command claims")+" with "
      +some(printed.length,"number","numbers")+", "+steady+" of them "+(steady===1?"a criterion":"criteria")
      +" (a number is one only when the original's repeats of the command are steady); each is listed below with the figures of both sides.");
    // A record of the command claims alone, of code whose behavior comparison left gaps (performance.UNVERIFIED).
    const labelled=performance.behavior==="not_fully_verified";
    if(ran) {
      const slower=whole(performance.slower),slowest=finite(performance.largest_slower_percent)?" (the slowest by "+performance.largest_slower_percent+"%)":"";
      sentences.push("Against the original, "+[whole(performance.passed)+" held its performance (a timed benchmark may run "+tolerance+" slower)",
        slower?slower+" did not, running slower than allowed or doing more counted work"+slowest:"",
        whole(performance.error)?whole(performance.error)+" raised an error on the delivered code":"",
        whole(performance.timed_out)?whole(performance.timed_out)+" did not finish within the time limit":"",
        whole(performance.inconclusive)?whole(performance.inconclusive)+" gave no conclusive measurement":""].filter(Boolean).join(", ")+".");
      const widened=whole(performance.widened);
      if(widened)sentences.push("For "+some(widened,"benchmark","benchmarks")+" the allowed difference was widened because two runs of the original differed by more than "+tolerance+".");
      const rounds=finite(performance.repetitions)?" of up to "+performance.repetitions+" rounds":"";
      const where=performancePlaces[performance.place];
      // A record that names no place (null) measured nothing in a batch: every criterion is a test that counts work.
      sentences.push(performance.place===null?"Nothing was timed: the criteria are tests that count work, read from the behavior comparison of the delivered code."
        :where?where+", original and candidate in turns in one batch"+rounds+".":"Original and candidate were measured in turns in one batch"+rounds+".");
      // The claims whose workload runs on a GPU are measured with one, in a batch of their own: on which models.
      const models=(claims.length||commands.length)&&Array.isArray(performance.gpu_models)?performance.gpu_models.filter(name=>typeof name==="string"&&name):[];
      if(models.length)sentences.push("The claims measured with a GPU ran in a batch of their own, on "+models.join(", ")+".");
      // Where the machine held processes up, the processor time decided a timed benchmark and the seconds that passed did not.
      // The benchmarks whose file is of another language than Python, by that language (a job on Python source says none).
      const spoken=performance.languages&&typeof performance.languages==="object"?Object.entries(performance.languages)
        .filter(([code,n])=>Object.hasOwn(benchmarkLanguages,code)&&Number.isInteger(n)&&n>0).map(([code,n])=>benchmarkLanguages[code]+" ("+n+")"):[];
      if(spoken.length)sentences.push("Benchmarks written in "+spoken.join(", ")+".");
      const processor=whole(performance.by_processor_time);
      if(processor)sentences.push("For "+some(processor,"timed criterion","timed criteria")+" the seconds of equal code varied more than "+tolerance
        +" on that machine, so the processor time decided "+(processor===1?"it":"them")
        +": there the delivered code is not held to the time it waits (a sleep, a lock, the network, a child process).");
      if(performance.status==="failed")sentences.push("The delivered code keeps the checked behavior and is slower than the owner allows: a gap of this delivery (performance_not_preserved), not a failure of the job.");
      if(labelled)sentences.push("Only the project's own benchmark commands were measured, on code whose behavior was not fully verified: "
        +"their figures are information, and this report does not claim that performance is preserved.");
      else if(performance.status==="inconclusive")sentences.push("The measurement decided nothing for the inconclusive benchmarks, so this report does not claim that performance is preserved.");
    // Nothing of what the project declares was owed a measurement (``gap`` null on a status that is not passed): each
    // claim is listed with why, and the delivery has no gap of performance.
    } else if(performance.gap===null)sentences.push("None of the project's performance claims was to be measured against the delivered code (each is listed with its reason): no gap of this delivery, and this report claims nothing about performance.");
    else if(performance.status==="no_criteria")sentences.push("Nothing was measured, so this report claims nothing about performance.");
    // The design of the job's benchmarks did not run to its end (said above): nothing was frozen to measure against.
    else if(performance.reason==="design_not_run")sentences.push("Nothing was measured, so this report claims nothing about performance.");
    else sentences.push("No comparison with the original is bound to the delivered code"+(performance.reason?" ("+performance.reason.replaceAll("_"," ")+")":"")
      +", so this report claims nothing about performance.");
    // The delivery's other gap of performance (``gap``, performance_evidence.UNMEASURED), said where it is as the gap
    // of criteria that failed is: something was owed a measurement against the delivered code, and none decided.
    // A summary from before deliveries said their gap has no such key, and reads as it did.
    if(performance.gap==="performance_not_measured")sentences.push("What was to be measured against the delivered code was not measured, or its "
      +"measurement decided nothing: a gap of this delivery (performance_not_measured), not a failure of the job.");
    const repairs=performance.repairs;
    if(repairs&&whole(repairs.used))sentences.push(repairs.used+" of "+some(whole(repairs.max),"allowed performance repair was","allowed performance repairs were")+" used.");
    const undone=whole(performance.rolled_back_optimizations);
    if(undone)sentences.push(some(undone,"optimization was","optimizations were")+" undone because a benchmark that had passed failed after it.");
    return sentences.filter(Boolean).join(" ");
  }
  // The same for one module: how its benchmarks that are criteria came out (a node's performance).
  function modulePerformanceText(counts) {
    return counts.criteria+(counts.criteria===1?" performance benchmark of this module was a criterion: ":" performance benchmarks of this module were criteria: ")
      +counts.passed+" held the original's performance, "+counts.slower+" did not (slower than allowed, more counted work, an error or the time limit) and "
      +counts.inconclusive+" gave no conclusive measurement."
      // Numbers of the project's own benchmark command that its owner says this module does the work of: counted
      // here by that declaration alone. One criterion that is such a number, one of several, or several of them.
      +(Number.isInteger(counts.unverified)&&counts.unverified>0?" "+(counts.criteria===1&&counts.unverified===1?"It is a number"
          :counts.unverified===1?"1 of them is a number":counts.unverified+" of them are numbers")
        +" of the project's own benchmark command, counted here because the command's owner names this module: declared, not verified.":"");
  }
  const codeSize = report => report.summary?.code_size?.metric === "tokens"
    ? {...report.summary.code_size, label: "Source + configuration tokens", unit: "tokens"}
    : {...report.summary, label: "Source lines · historical", unit: "lines"};
  const nodeSize = record => record.tokens?.metric === "source_tokens" ? {...record.tokens, unit: "source tokens"} : {...record.loc, unit: "source lines"};
  const outcome = value => typeof value === "string" ? value : value?.status;
  const emptyCounts = () => ({total:0,passed:0,failed:0,inconclusive:0});
  // Evidence categories and counts come from report_attribution.evidence_summary, set on every node by report_site.
  function evidenceFor(record) {return record.validation.evidence;}
  function evidenceDisplay(record) {
    const evidence=evidenceFor(record);
    // Kept code (the ledger's state carried): the original's files in every candidate, so what no check verified of it
    // is no author's work that went unjudged. Said as that, not as missing coverage.
    if(record.validation?.status==="carried"&&!record.inherited)return {category:"carried",label:statuses.carried,evidence};
    if(record.inherited&&evidence.category!=="retired") {
      const owner=record.owner_validation.evidence;
      const available=owner.direct.total+owner.related.total>0||Boolean(record.owner_validation?.executed);
      return {category:available?"module_context":"no_step_checks",label:available?"Module evidence available":"No step checks",evidence,owner};
    }
    return {category:evidence.category,label:evidence.category==="unverified"&&evidence.direct.total+evidence.related.total>0?"No conclusive results":evidenceLabels[evidence.category],evidence};
  }
  function reduction(loc) {
    if (!finite(loc?.before) || !finite(loc?.after)) return "Unmapped";
    if (!finite(loc.reduction_percent)) return "Not comparable";
    const value = loc.reduction_percent;
    return (value >= 0 ? "−" : "+") + Math.abs(value).toFixed(1) + "%";
  }
  function nodeRecord(node, records) {
    const owner = records.get(node.owner || node.id);
    if (!owner) return null;
    const inherited = Boolean(node.detail);
    const retired = owner.validation?.status === "retired";
    return {...owner, id:node.id, owner:node.owner || null, inherited,
      name:node.label, ...(inherited ? {owner_validation:owner.validation} : {}),
      validation:inherited ? {status:retired?"retired":"unknown",executed:false,independently_tested:false,
        scope:"function_step",coverage:retired?"out_of_scope":"unmapped",
        baseline_status:retired?"out_of_scope":"not_run",candidate_status:retired?"out_of_scope":"not_run",
        evidence:{category:retired?"retired":"unverified",direct:emptyCounts(),related:emptyCounts(),coverage:"not_established",count_unit:"check_records"},
        checks:[],related_checks:[],blockers:[retired?"This function step is out of scope with its owning module; it has no independent test result.":"No checks are mapped directly to this function step."]}
        : {...owner.validation,independently_tested:Boolean(owner.validation?.independently_tested)}};
  }
  function unattributedFailures(checks) {
    return (checks || []).filter(check=>{
      const baseline=outcome(check.baseline_status ?? check.baseline);
      const candidate=outcome(check.candidate_status ?? check.candidate ?? check.current);
      if(baseline&&baseline!=="passed")return false;
      if(check.scope==="retired"||["preexisting_failure","fixed_baseline_failure","baseline_failed","retired","out_of_scope"].includes(check.status))return false;
      return ["regressed","failed"].includes(check.status)||(baseline==="passed"&&["failed","error","timeout"].includes(candidate));
    }).length;
  }
  // Why a retained check is no criterion of the candidate (repair_policy.NOT_CRITERIA): its result is
  // shown as it is, never as a pass, and behavior acceptance is judged by the other checks.
  const notCriterion = {failed_on_original:"no: the original itself does not pass this check",
    flaky_on_original:"no: the original does not pass this check the same way twice",
    unstable_output_on_original:"by its exit status and cases alone: the original's output differs from run to run",
    unstable_cases_on_original:"no: none of its cases shows the same on the original twice",
    excluded_cannot_run_here:"no: it cannot run where this job's checks run and was excluded by the owner",
    fails_in_scope_baseline:"no: the original itself fails it once what the selection removes is taken out",
    tree_dependent_output:"by its exit status and cases: its output differs from the original's only where the original's own output differs with the tree it runs in"};
  // How many retained checks of a report are no criterion of its candidate (a check's not_criterion): each
  // once, wherever the report shows it. One judged by its exit status and cases alone is a criterion in that.
  const shownChecks = report=>[...(report.nodes || []).flatMap(node=>[...(node.validation?.checks || []),...(node.validation?.related_checks || [])]),
    ...(report.summary?.unattributed_checks || [])];
  function checksAside(report) {
    const names=new Set();
    for(const check of shownChecks(report))if(check.not_criterion&&!["unstable_output_on_original","tree_dependent_output"].includes(check.not_criterion))names.add(check.name);
    return names.size;
  }
  // What the overall verification says of the retained checks that are no criterion because the original itself
  // fails them once what the selection removes is taken out (fails_in_scope_baseline), each once: beside
  // "Recorded checks passed" a reader would otherwise take such a delivery for one without gaps. It says what
  // the delivered code's comparison showed, and nothing of earlier candidates, which may have failed such a
  // check in a way of their own and been repaired for it. A count only; "" for a report that shows no such check.
  function scopeAsideText(report) {
    const names=new Set();
    for(const check of shownChecks(report))if(check&&check.not_criterion==="fails_in_scope_baseline")names.add(check.name);
    const one=names.size===1;
    return names.size?(one?"1 retained check fails":names.size+" retained checks fail")+" on the original itself once what the selection removes is taken out, and the delivered code fails "
      +(one?"it":"them")+" only as the original does there. "
      +(one?"It is no criterion of this delivery and no passed check: it is a gap of it.":"They are no criteria of this delivery and no passed checks: they are gaps of it.")
      +" Each such check is marked below with its result as it was observed.":"";
  }
  // The block of the overall verification that says so: a heading and the sentence, or nothing.
  function scopeAsideBlock(make,report) {
    const text=scopeAsideText(report);
    return text?[make("strong","Set aside for the scope of this selection"),make("p",text)]:[];
  }
  // What a job's report says of behavior beside its other objectives. "Configured behavior checks passed" was
  // said also of a comparison in which a check that is no criterion had not passed: the sentence then says
  // that the criteria passed, and how many checks are none.
  function behaviorHeadline(report) {
    if((report.summary?.verification_status || "not_recorded")!=="checks_passed")
      return report.rewrite_progress?.behavior_acceptance==="passed"?"Configured behavior acceptance passed":"Behavior acceptance not established";
    const aside=checksAside(report);
    return aside?"Configured behavior checks that are criteria passed ("+aside+(aside===1?" check is no criterion)":" checks are no criteria)")
      :"Configured behavior checks passed";
  }
  // Why repair stopped (execution._repair_decision); the best candidate found is delivered.
  const repairStops = {repair_stalled:"Repair stopped after 3 rounds without fewer failing tests.",
    attempt_limit_reached:"Repair stopped at the owner's author-attempt limit.",
    repair_limit_reached:"Repair stopped at the owner's limit on behavior repairs.",
    time_exhausted:"Repair stopped because too little job time remained for another author call.",
    token_limit_reached:"Repair stopped at the owner's token limit.",
    inconclusive_checks:"Repair stopped with checks the candidate left inconclusive.",
    scope_baseline_no_criterion:"Repair stopped because all retained behavior checks failed in the scope baseline.",
    controller_stopped:"Repair stopped on the controller's advice."};
  function repairHistory(progress) {
    // A job with performance acceptance on counts its performance repairs apart; any other job has no such field.
    // Nor is one counted where the project declares no performance: nothing was held, so nothing was to be repaired.
    const performance=finite(progress.performance_repair_attempts)&&progress.performance_acceptance!=="not_declared"?progress.performance_repair_attempts
      +(finite(progress.max_performance_repairs)?" of "+progress.max_performance_repairs:"")+" performance repairs · ":"";
    return progress.repair_attempts+" repair rounds · "+performance+progress.optimization_attempts+" optimization rounds · "+progress.restorations
      +" accepted-candidate restorations · "+(progress.rejected_attempts||0)+" rejected attempts · "+(progress.failed_optimizations||0)
      +" reverted optimizations."+(repairStops[progress.stop_reason]?" "+repairStops[progress.stop_reason]:"");
  }
  // The report of a product job (report.product, from report_site._product: the delivery's own record of a job
  // that is held to the renders its manifest declares). It has no checks, no comparison of behavior and no
  // mapping, so none of the sections above is said of it. It opens with one sentence, then the declared commands
  // (every one of them decides: probe, full and hidden), in tolerance mode what a pass within tolerance was held
  // to (the two figures of each measure, side by side), in visual mode what a pass within the bounds used of
  // them (each figure with its reading, its bound and the share), then what the job counted of each side's
  // differences (each under a heading of its own: they are other measures and no pair), the code size with the
  // units, and what is not held. A product job has no size target: nothing here says one, met or missed. Ids,
  // counts and enums; a number the delivery does not hold is a dash, never zero.
  const DASH="—";
  const productModes={exact:"Exact mode",tolerance:"Tolerance mode",visual:"Visual mode"};
  const productStatuses={succeeded:"succeeded",completed_with_gaps:"completed with gaps",delivered_with_failures:"delivered with failures"};
  const productResults={identical:"identical",within_tolerance:"within tolerance",within_bounds:"within the bounds",different:"different",not_built:"not built",failed:"failed",not_compared:"not compared"};
  // The result that passes beside an identical render, by mode: within tolerance in tolerance mode alone, within
  // the bounds in visual mode alone. In exact mode, and in a mode the page does not know, only an identical render passes.
  const productWithin={tolerance:"within_tolerance",visual:"within_bounds"};
  // A command's tier: the manifest's two, and the one of a command the job drew at its freeze, which no author saw.
  const productTiers={full:"full",probe:"probe",hidden:"hidden"};
  const productStates={reduced:"reduced",changed:"changed",unchanged:"unchanged",reverted:"reverted"};
  const productNumber=value=>finite(value)?value.toLocaleString("en-US"):DASH;
  const productWord=(table,value)=>typeof value==="string"&&Object.hasOwn(table,value)?table[value]:DASH;
  const productRows=value=>Array.isArray(value)?value.filter(row=>row&&typeof row==="object"&&typeof row.id==="string"&&row.id):[];
  // The measures a pass within tolerance was held to (report.product.tolerance, from report_site._tolerance), in
  // the order a page lists them, each with what it is: two of the picture, two of the sound.
  const productFigures=[["mean","the mean difference of a 16 by 16 block of a frame, in levels of 256"],
    ["step","the largest step of one pixel, in levels of 256"],
    ["rms","the root mean square of the difference over a stretch of sound, of full scale"],
    ["peak","the peak of the difference over a stretch of sound, of full scale"]];
  // A measured figure in at most three significant digits (a small one is not rounded to zero); null for no number.
  const productFigure=value=>finite(value)&&value>=0?value.toLocaleString("en-US",{maximumSignificantDigits:3}):null;
  // The record of what a pass within tolerance was held to, or null: only an object, only in tolerance mode, and
  // only where a command is within tolerance (beside renders that are all identical no tolerance was used, and
  // no figure of one is shown, whatever the record holds).
  const productTolerance=product=>product?.match==="tolerance"&&product.tolerance&&typeof product.tolerance==="object"&&!Array.isArray(product.tolerance)
    &&productRows(product.commands).some(row=>row.status==="within_tolerance")?product.tolerance:null;
  const productSide=(held,side)=>held&&held[side]&&typeof held[side]==="object"&&!Array.isArray(held[side])?held[side]:{};
  // The record of what a pass within the bounds used of them (report.product.visual, from report_site._visual), or
  // null: only an object, only in visual mode, and only where a command is within the bounds (beside renders that
  // are all identical no bound was used, and no figure of one is shown, whatever the record holds).
  const productVisual=product=>product?.match==="visual"&&product.visual&&typeof product.visual==="object"&&!Array.isArray(product.visual)
    &&productRows(product.commands).some(row=>row.status==="within_bounds")?product.visual:null;
  // The figures of that record in the order it lists them: what each is, in the words the report's data brings
  // with it (the page has no words of its own for a figure; one without words is said by its name), the reading
  // and the bound in three digits, and the share of the bound that was used, as a percent. A figure whose
  // reading, bound and share are not all numbers is no figure, and a name that is no field's name names none.
  // Where the record says them: the report's row of the command that reading was read in (``row``: the one of the
  // report's commands, ``rows``, that is not hidden and whose id the figure names, else null: a page names no
  // command the report does not show) and whether that bound is the wider one (``widened``: only true is).
  function productVisualFigures(used,rows) {
    const figures=used&&used.figures&&typeof used.figures==="object"&&!Array.isArray(used.figures)?used.figures:{};
    const plain=productRows(rows).filter(row=>row.tier!=="hidden");
    return Object.keys(figures).filter(name=>/^[a-z][a-z0-9_]{0,39}$/.test(name)).map(name=>{
      const entry=figures[name]&&typeof figures[name]==="object"?figures[name]:{};
      return {name,what:typeof entry.what==="string"&&entry.what?entry.what:name.replaceAll("_"," "),reading:productFigure(entry.reading),
        bound:productFigure(entry.bound),used:productFigure(entry.share)!=null?entry.share:null,
        share:productFigure(entry.share)!=null?productFigure(100*entry.share)+"%":null,
        row:plain.find(row=>row.id===entry.command) || null,widened:entry.widened===true};
    }).filter(figure=>figure.reading!=null&&figure.bound!=null&&figure.share!=null);
  }
  // The bounds a render passed within, in the words of the first sentence: their version; where the record does
  // not say, that it does not.
  const productBounds=used=>Number.isInteger(used?.bounds)&&used.bounds>=1?"within the bounds of version "+used.bounds
    :"within the bounds, of a version that is not on record";
  // What a pass within the bounds used of them, in the words of the first sentence: the largest share of a bound
  // that was used, with what that figure is, its reading and its bound. The figure is the one the record names
  // (``worst``), else the one of its figures with the largest share; where it has none, that is said.
  // Then, in the words of the delivery's first line (product_result._visual_words; a test reads both files and
  // holds the words equal): the command that share was read in, where the report's rows (``rows``) hold several
  // commands that are not hidden and the figure names one of them (a command of the tier probe is called a quick
  // one: its film is not the delivered one); and that the bound is the wider one, where it is (1.5 is
  // product_visual.FACTOR).
  function productUsed(used,rows) {
    const figures=productVisualFigures(used,rows),several=productRows(rows).filter(row=>row.tier!=="hidden").length>1;
    const worst=figures.find(figure=>figure.name===used?.worst) || figures.reduce((most,figure)=>most&&most.used>=figure.used?most:figure,null);
    return worst?"the largest share of a bound that was used is "+worst.share+" ("+worst.what+": "+worst.reading+", at most "+worst.bound+" allowed)"
      +(several&&worst.row?", read in the "+(worst.row.tier==="probe"?"quick ":"")+"command "+worst.row.id:"")
      +(worst.widened?"; that bound is wider than the version's own, 1.5 times what the original's own renders differ by":"")
      :"the figures of that difference are not on record";
  }
  // The measures whose two figures the first sentence gives, each with what it is a measure of: of the picture's
  // ``mean`` and the sound's ``rms``, those that both sides have a figure of and that differ on a side. A measure
  // whose two figures are zero says nothing of where the renders differ: a film whose frames are the same every
  // time and whose sound is not is said by its sound. Where none of them differs on both sides' record: the one
  // that differs on the side that has it (the other side's figure is then said to be not on record), else the
  // first that both sides have, else the first that a side has; none where neither side has either.
  function productPairs(held) {
    const own=productSide(held,"original"),delivered=productSide(held,"candidate"),has=(side,name)=>productFigure(side[name])!=null;
    const all=[["mean","picture"],["rms","sound"]].filter(([name])=>has(own,name) || has(delivered,name)).map(([name,where])=>({name,where,
      what:productFigures.find(([key])=>key===name)[1],original:productFigure(own[name]),candidate:productFigure(delivered[name]),
      both:has(own,name)&&has(delivered,name),differs:(has(own,name)&&own[name]>0) || (has(delivered,name)&&delivered[name]>0)}));
    const differing=all.filter(pair=>pair.both&&pair.differs);
    const one=all.find(pair=>pair.differs) || all.find(pair=>pair.both) || all[0];
    return differing.length?differing:one?[one]:[];
  }
  // How many hidden values the job was held to, in the words of the first sentence: the count the delivery
  // states (``hidden_values``, of the sealed contract: 0 where the job's space left none to draw), else the
  // hidden rows where there are some; nothing for a job without a space.
  function productUnseen(product,rows) {
    const said=product?.hidden_values,drawn=rows.filter(row=>row.tier==="hidden").length;
    const count=Number.isInteger(said)&&said>=0?said:drawn || null;
    return count===null?"":count===0?" (held to no hidden value)":" ("+count+" at "+(count===1?"a hidden value":"hidden values")+" no author saw)";
  }
  // How many times the original's own differences a render within tolerance may differ by, in words; where the
  // record does not say, that it does not.
  const productAllowed=held=>productFigure(held?.factor)!=null&&held.factor>0?"within "+productFigure(held.factor)+" times the original's own differences"
    :"within tolerance, a multiple of the original's own differences that is not on record";
  // The one sentence a product report opens with: the mode, the delivery's status, and how many of the declared
  // commands rendered as the original does. EVERY declared command is counted, whatever its tier (a probe and a
  // hidden command decide as a full one), and the sentence says how many hidden values the job was held to
  // (productUnseen: none for a job without a space).
  // In exact mode only an identical render passes. In tolerance mode one within tolerance passes too, and then
  // the sentence says how many times the original's own differences were allowed and gives both figures of each
  // measure that differs (productPairs: of the picture, of the sound, or of both, each named): what the
  // original's own renders differ by at most, and what the delivered code's differ from the original by at
  // most; a figure that is not on record is said to be not on record. Where no
  // render is within tolerance the sentence names no tolerance, and where every render is identical it says so
  // and that no tolerance was used: an exact pass and a pass within tolerance are never worded as each other.
  // In visual mode a render within the bounds passes beside an identical one, and is said in the same manner: the
  // version of the bounds (productBounds) and the largest share of a bound that was used, with what that figure
  // is, its reading and its bound (productUsed), or that the figures are not on record; where every render is
  // identical, that no bound was used. A render within the bounds passes in no other mode, and one within
  // tolerance does not pass in visual mode: each is then counted among the others.
  // What the other commands ended as follows last, by result.
  function productHeadline(report) {
    const product=report?.product || {},rows=productRows(product.commands);
    const visual=product.match==="visual",count=status=>rows.filter(row=>row.status===status).length;
    const passes=typeof product.match==="string"&&Object.hasOwn(productWithin,product.match)?productWithin[product.match]:null;
    const within=passes?count(passes):0,passed=count("identical")+within;
    const others=["within_tolerance","within_bounds","different","not_built","failed","not_compared"].filter(status=>status!==passes)
      .map(status=>count(status)?count(status)+" "+productResults[status]:"").filter(Boolean);
    const held=productTolerance(product),pairs=productPairs(held),used=productVisual(product);
    const figures=!within?"":": "+(visual?productUsed(used,rows)
      :!pairs.length?"the largest difference among the original's own renders and the delivered code's largest difference from the original are not on record"
      :pairs.map(pair=>"in the "+pair.where+" "
        +(pair.original!=null?"the original's own renders differ by at most "+pair.original:"what the original's own renders differ by is not on record")+", "
        +(pair.candidate!=null?"the delivered code's from the original by at most "+pair.candidate:"what the delivered code's differ from the original by is not on record")
        +" ("+pair.what+")").join("; "));
    return (productModes[product.match] || "Mode not recorded")+", "+(productStatuses[report?.summary?.status] || "status not recorded")+": "
      +passed+" of "+plural(rows.length,"command","commands")+productUnseen(product,rows)+" rendered identical to the original's"
      +(within?" or "+(visual?productBounds(used):productAllowed(held))+" ("+count("identical")+" identical, "+within+" "+productResults[passes]+")":"")
      +(within?figures:passes&&rows.length&&passed===rows.length?": every render is identical, and no "+(visual?"bound":"tolerance")+" was used":"")
      +(others.length?"; "+others.join(", "):"")+".";
  }
  // A table of the page, built with its element factory (``make``), which sets every text as text.
  function productTable(make,id,columns,rows,mark) {
    const table=make("table",null,"effort-table product-table"),head=make("thead"),top=make("tr"),body=make("tbody");table.id=id;
    for(const label of columns){const th=make("th",label);th.scope="col";top.append(th);}head.append(top);table.append(head);
    for(const cells of rows) {
      const row=make("tr");if(mark)row.dataset[mark]=cells[0];
      cells.forEach((text,index)=>{const cell=make("td",text);cell.dataset.label=columns[index];row.append(cell);});
      body.append(row);
    }
    table.append(body);
    return table;
  }
  // The declared commands: the picture's size, how many frames and audio units the render has, how the comparison
  // with the original ended, whether the output files are equal byte for byte (which decides nothing), how long
  // the render of the delivered code took and how many output files the command declares. Of a hidden command
  // the picture's size, the frames, the audio units, the seconds and the output files are a dash whatever the
  // row holds: each could give away the value it renders.
  function productCommandsTable(make,product) {
    const seconds=value=>finite(value)?String(Math.round(value*10)/10):DASH;
    return productTable(make,"report-product-commands",["Command","Tier","Picture","Frames","Audio units","Result","File bytes","Seconds","Output files"],
      productRows(product?.commands).map(row=>{
        const said=row.tier==="probe" || row.tier==="full";  // (a hidden command's row, and one whose tier is not known, say no number)
        return [row.id,productWord(productTiers,row.tier),said&&typeof row.picture==="string"&&/^[0-9]+x[0-9]+$/.test(row.picture)?row.picture:DASH,
          said?productNumber(row.frames):DASH,said?productNumber(row.audio_units):DASH,productWord(productResults,row.status),
          row.bytes_equal===true?"equal":row.bytes_equal===false?"not equal":DASH,said?seconds(row.seconds):DASH,said?productNumber(row.outputs):DASH];
      }),"productCommand");
  }
  // What a pass within tolerance was held to (report.product.tolerance): one row for each measure a side has a
  // figure of, with the largest difference among the original's own renders beside the largest of the delivered
  // code's render from its nearest original. The two figures of a row are of ONE measure; a dash where a side's
  // figure is not on record. null where the report has no such record, or none of its figures.
  function productToleranceTable(make,product) {
    const held=productTolerance(product),own=productSide(held,"original"),delivered=productSide(held,"candidate");
    const rows=productFigures.filter(([name])=>productFigure(own[name])!=null || productFigure(delivered[name])!=null)
      .map(([name,what])=>[what[0].toUpperCase()+what.slice(1),productFigure(own[name]) ?? DASH,productFigure(delivered[name]) ?? DASH]);
    return rows.length?productTable(make,"report-product-tolerance",["Measure","Largest among the original's own renders","Largest of the delivered code from its nearest original render"],rows):null;
  }
  // The sentence over that table: how many times the original's own differences were allowed, and how many
  // commands passed within it.
  function productToleranceText(product) {
    const held=productTolerance(product);
    return "A render passes within tolerance when it is no farther from the nearest render of the original than "
      +(productFigure(held?.factor)!=null&&held.factor>0?productFigure(held.factor)+" times":"a multiple that is not on record of")+" what the original's own renders differ by"
      +(finite(held?.commands)?"; "+plural(held.commands,"command","commands")+" passed within it":"")+". Each row is one measure, with both sides' largest figure. A dash is a figure that is not on record.";
  }
  // What a pass within the bounds used of them (report.product.visual): one row for each figure of the pictures
  // the encoder reads, with what the figure is, the reading that used the largest share of its bound, that bound
  // and the share as a percent. null where the report has no such record, or none of its figures.
  // Where a figure names the command its reading was read in (a command of the report's rows that is not hidden;
  // unlike the first sentence, also where the report has one such command), a column "Command" stands before the
  // reading, with a dash in the row of a figure that names none. A bound that is the wider one says so after
  // its number.
  function productVisualTable(make,product) {
    const figures=productVisualFigures(productVisual(product),product?.commands),named=figures.some(figure=>figure.row);
    const rows=figures.map(figure=>[figure.what[0].toUpperCase()+figure.what.slice(1),...(named?[figure.row?figure.row.id:DASH]:[]),
      figure.reading,figure.bound+(figure.widened?" (wider than the version's own)":""),figure.share]);
    return rows.length?productTable(make,"report-product-visual",["Figure",...(named?["Command"]:[]),"Reading","Bound","Share of the bound used"],rows):null;
  }
  // The sentence over that table: the version of the bounds, and how many commands passed within them; then what
  // a row is, what the column of the commands holds where the table has it, and what a bound marked as the wider
  // one is, where one is.
  function productVisualText(product) {
    const used=productVisual(product),figures=productVisualFigures(used,product?.commands);
    return "A render passes within the bounds when every picture its encoder reads lies within fixed bounds of the original's picture ("
      +(Number.isInteger(used?.bounds)&&used.bounds>=1?"bounds of version "+used.bounds:"the version of the bounds is not on record")+")"
      +(finite(used?.commands)?"; "+plural(used.commands,"command","commands")+" passed within them":"")
      +". Each row is one figure of those pictures, with the reading that used the largest share of its bound"
      +(figures.some(figure=>figure.row)?" and the command it was read in (a dash where the record names none)":"")+"."
      +(figures.some(figure=>figure.widened)?" A bound marked wider than the version's own is 1.5 times what the original's own renders differ by.":"");
  }
  // Why a visual acceptance that was asked is not used (report.product.acceptance.said: the words are the
  // report's data's, made where the record is read, and the page has none of its own for a reason), as one line;
  // nothing where the mode is the one that was asked, or the report has no such record.
  function productAcceptanceText(product) {
    const said=product?.acceptance&&typeof product.acceptance==="object"&&!Array.isArray(product.acceptance)?product.acceptance.said:null;
    return typeof said==="string"&&said?said[0].toUpperCase()+said.slice(1)+".":"";
  }
  // What the job counted of one side's differences (original_jitter: among the original's own renders;
  // candidate_difference: of the delivered code from the reference): a flat record of a field's name and a number,
  // whatever fields the job measured, one row for each name, by name, said in the name's own words. The two
  // records are other measures than each other's and than the tolerance's: each has a table of its own, and no
  // row sets a number of one beside a number of the other. null where the record names no number.
  const productFields=record=>record&&typeof record==="object"&&!Array.isArray(record)
    ?Object.keys(record).filter(name=>/^[a-z][a-z0-9_]{0,39}$/.test(name)).sort():[];
  function productCountsTable(make,id,record,column) {
    const names=productFields(record);
    if(!names.length)return null;
    return productTable(make,id,["Measure",column],names.map(name=>[name[0].toUpperCase()+name.slice(1).replaceAll("_"," "),productNumber(record[name])]));
  }
  // The original's own renders, in tolerance mode alone (in exact mode they are equal).
  const productJitterTable=(make,product)=>product?.match==="tolerance"?productCountsTable(make,"report-product-jitter",product.original_jitter,"The original's own renders"):null;
  // The delivered code, in either mode, where a render of it differs.
  const productDifferenceTable=(make,product)=>productCountsTable(make,"report-product-difference",product?.candidate_difference,"The delivered code");
  // The code size in tokens, by the job's one ruler on both sides (the units' files and the files the delivery
  // added): the need set (those files in the original: what the job started from) and the delivered code, with the
  // delivered code's share of the need set where both are known (the page's own percent is of these two and of
  // nothing else); the files the delivery added, with their tokens, where it counted them; and the whole original.
  // Nothing else: a product job has no size target and no split into source and configuration, so no target, no
  // word of one that was met or missed, no budget status and no other number is said, whatever a record holds.
  function productSizeText(size) {
    const need=size?.need_tokens,delivered=size?.delivered_tokens;
    return "Tokens: need set "+productNumber(need)+" → delivered "+productNumber(delivered)
      +(finite(need)&&need>0&&finite(delivered)?" ("+(100*delivered/need).toFixed(1)+"% of the need set)":"")
      +(finite(size?.new_files)?" · new files "+productNumber(size.new_files)+(finite(size?.new_tokens)?" ("+productNumber(size.new_tokens)+" tokens)":""):"")
      +" · whole original "+productNumber(size?.original_tokens)+".";
  }
  function productUnitsTable(make,product) {
    return productTable(make,"report-product-units",["Unit","Original tokens","Tokens","State","Reverted files"],
      productRows(product?.units).map(row=>[row.id,productNumber(row.original_tokens),productNumber(row.tokens),productWord(productStates,row.state),
        productNumber(row.reverted_files)]),"productUnit");
  }
  // What a product report shows beside its tables: report.product.evidence, .coverage and .passages (from
  // product_evidence.py), each only where the delivery has the record. First the frames, which stand right after
  // what the mode's own table says (in visual mode: what a pass within the bounds used of them). For each output
  // file that was compared at its pictures: what the comparison found, the figures with the frames where each
  // read highest, and the pictures of the worst frames, which the report's site holds: the original's and the
  // delivered code's side by side, the two in one place to switch between, and their difference made brighter.
  // They are evidence for a reader. Nothing here confirms or decides anything.
  // Why a film is not held to be what the original's encoder makes of the delivered code's pictures.
  const productFilmWhys={re_encode_differs:"the original's encoder, run again on the delivered code's pictures, made another film than the delivered code's render did",
    encoder_failed:"the original's encoder could not be run again on the delivered code's pictures",
    input_changed:"a file the encoder reads beside the pictures is not the original's any more, so the encoder was not run again"};
  // The one form of path a picture has in a report's site: no other value is ever made the source of a picture.
  const productPicturePath=/^evidence\/[a-z0-9][a-z0-9-]{0,39}\/[0-9a-f]{16}\/frame-[0-9]{1,9}-(original|candidate|difference)\.png$/;
  const productObject=value=>value&&typeof value==="object"&&!Array.isArray(value)?value:{};
  const productList=value=>Array.isArray(value)?value:[];
  const productNames=value=>productList(value).filter(name=>typeof name==="string"&&name);
  const productFrame=value=>Number.isInteger(value)&&value>=0;
  // A share as a percent, with one digit after the point at most. A share above nothing that would read 0% is
  // "under 0.1%": where something was counted, the page never says that nothing was.
  function productShare(value) {
    if(!finite(value) || value<0)return DASH;
    const percent=(100*value).toLocaleString("en-US",{maximumFractionDigits:1});
    return value>0&&percent==="0"?"under 0.1%":percent+"%";
  }
  // What a figure is, in the words the report's data brings with it (``what``): the page has no words and no list
  // of its own for a figure, here as in the table of visual mode. One without words is said by its name.
  const productFigureWord=(name,figure)=>typeof figure?.what==="string"&&figure.what?figure.what:name.replaceAll("_"," ");
  // The output files a report shows frames of, as [the command's id, its outputs], in the report's order.
  const productOutputs=product=>productRows(productObject(product?.evidence).commands)
    .map(command=>[command.id,productList(command.outputs).filter(output=>output&&typeof output==="object"&&typeof output.output==="string"&&output.output)])
    .filter(([,outputs])=>outputs.length);
  // The figures an output's comparison measured, as [name, figure], in the order the report's data lists them
  // (the one order a result names them in). A name that is no field's name names none.
  const productMeasured=output=>Object.entries(productObject(output?.figures))
    .filter(([name,figure])=>/^[a-z][a-z0-9_]{0,39}$/.test(name)&&figure&&typeof figure==="object"&&!Array.isArray(figure));
  // Whether the page already states an output's own readings in its table of visual mode (productVisualTable, of
  // the record productVisual reads: of each figure the reading that used the largest share of its bound, over the
  // commands that passed within the bounds). It does where every figure the output measured has there the same
  // reading, the same bound and the same share: the numbers of that table are then this output's own, and
  // nothing here states them a second time.
  function productStated(product,output) {
    const used=productObject(productObject(productVisual(product)).figures),measured=productMeasured(output);
    return measured.length>0&&measured.every(([name,figure])=>Object.hasOwn(used,name)
      &&["reading","bound","share"].every(key=>finite(figure[key])&&figure[key]===productObject(used[name])[key]));
  }
  // The frames of a figure that are outside its bound: how many, then their ranges ("4–9, 12"); "none" for none.
  // A report lists twenty ranges at most, and says where there are more.
  function productOutsideText(figure) {
    const ranges=productList(figure.outside).filter(pair=>Array.isArray(pair)&&pair.length===2&&pair.every(productFrame)&&pair[0]<=pair[1]);
    const listed=ranges.reduce((sum,[first,last])=>sum+last-first+1,0),count=finite(figure.frames_outside)&&figure.frames_outside>=listed?figure.frames_outside:listed;
    if(!count)return "none";
    return productNumber(count)+(ranges.length?" ("+ranges.map(([first,last])=>first===last?String(first):first+"–"+last).join(", ")+(count>listed?", and more":"")+")":"");
  }
  // Whether a figure's largest reading is above its bound: it is then outside its bound, whether or not the
  // record lists the frames.
  // Why a figure was measured and is not held to its bound, in the words the report's data brings for it
  // (``why``; "" where it brings none), or null for a figure that is held. The data says so by a code (``unheld``):
  // a quick command's pictures may be a sample of the film's frames, so its flicker is measured and decides
  // nothing. The page has no words of its own for a code.
  // Whatever stands there and says yes, the figure is not held: one that is not held is never shown as one that is.
  const productUnheld=figure=>figure?.unheld?(typeof figure.why==="string"?figure.why:""):null;
  const productAbove=figure=>productUnheld(figure)===null&&finite(figure.reading)&&finite(figure.bound)&&figure.reading>figure.bound;
  // One row for each figure, said in the report's words for it: its largest reading over the frames, the bound it
  // is held to, the share of the bound the reading is, the frames where it read highest, the worst first, and the
  // frames outside the bound ("not on record" where the reading is above the bound and no frame is listed: never
  // "none"). Where the page's table of visual mode already states the output's readings
  // (``stated``: productStated), the reading, the bound and the share are not stated again: a row then says what
  // that table does not, the worst frames and the frames outside the bound. null where no figure was measured.
  // A figure that is not held to its bound (productUnheld) has its reading and its bound as they were measured;
  // in the share's place and in the place of the frames outside the bound its row says that it is not held, and
  // why: no share of a bound it is not held to, and no frame outside one.
  function productFramesTable(make,output,id,stated) {
    const numbers=stated?[]:["Largest reading","Bound","Share of the bound"];
    const rows=productMeasured(output).map(([name,figure])=>{
      const what=productFigureWord(name,figure),frames=productList(figure.frames).filter(productFrame),outside=productOutsideText(figure),free=productUnheld(figure);
      return [what[0].toUpperCase()+what.slice(1),
        ...(stated?[]:[productFigure(figure.reading) ?? DASH,productFigure(figure.bound) ?? DASH,free!==null?"not held"+(free?": "+free:""):productShare(figure.share)]),
        frames.length?frames.join(", "):DASH,free!==null?"not held":outside==="none"&&productAbove(figure)?"not on record":outside];
    });
    return rows.length?productTable(make,id || "report-product-frames",["Figure",...numbers,"Worst frames","Frames outside the bound"],rows):null;
  }
  // What the comparison of one output's pictures found, in sentences: how many frames were measured and against
  // which render of the original, whether every figure is within its bound, with the largest share of a bound
  // that was used (or, where the page's table of visual mode already states the output's readings, ``stated``,
  // that they are the ones of that table); which bound the original's own renders widened; or why no figure was
  // measured (the pictures are of another kind than the original's, a picture is missing); whether the film is
  // what the original's encoder makes of the pictures, and why not; and two common measures, which decide nothing.
  //
  // That every figure of every frame is within its bound is said where the record says so (``within``), and where
  // it says no for the film alone: the film is not held, and no figure's largest reading is above its bound. A
  // figure is outside its bound where the record lists frames of it there, and also where its largest reading is
  // above its bound and no frame is listed, which is then said. Where the record says that the render is not
  // within the bounds and nothing of it says where, that is what the page says; where it does not say either way,
  // the page says that. Where no frame was measured, nothing is said of a bound at all.
  function productVerdictText(output,stated) {
    const measured=productMeasured(output),film=productObject(output?.film),facts=productObject(output?.facts),said=[];
    // A fact is one where its two values differ: the original's and the delivered code's.
    const pair=name=>Array.isArray(facts[name])&&facts[name].length===2&&facts[name][0]!==facts[name][1];
    if(measured.length&&output.measured===0)said.push("No frame was measured.");
    else if(measured.length) {
      // A figure that is not held decides nothing: it is none of the figures said to be within a bound or outside
      // one, and is named as measured and not held.
      const held=measured.filter(([,figure])=>productUnheld(figure)===null),free=measured.filter(([,figure])=>productUnheld(figure)!==null);
      const listed=([,figure])=>productOutsideText(figure)!=="none",read=([,figure])=>finite(figure.reading)&&finite(figure.bound);
      const outside=held.filter(entry=>listed(entry) || productAbove(entry[1]));
      said.push((finite(output.measured)?plural(output.measured,"frame","frames"):"The frames")
        +(typeof output.picture==="string"&&/^[0-9]+x[0-9]+$/.test(output.picture)?" of "+output.picture:"")+" "+(output.measured===1?"was":"were")+" measured against "
        +(Number.isInteger(output.nearest)&&output.nearest>0?"render "+output.nearest+" of the original, the one nearest to the delivered code's":"the render of the original nearest to the delivered code's")+".");
      const worst=held.find(([name])=>name===output.worst),widened=measured.filter(([,figure])=>productFigure(figure.own)!=null);
      const filmAlone=output.within===false&&film.held===false&&held.every(entry=>read(entry)&&entry[1].reading<=entry[1].bound);
      if(outside.length)said.push("Outside its bound: "+outside.map(entry=>productFigureWord(...entry)
        +(!listed(entry)?" (its largest reading is above the bound; the record names no frame)"
          :finite(entry[1].frames_outside)&&entry[1].frames_outside>0?" (in "+plural(entry[1].frames_outside,"frame","frames")+")":"")).join("; ")+".");
      else if(output.within===true || filmAlone)said.push((free.length?"Every figure that is held to its bound is within it in every frame":"Every figure of every frame is within its bound")
        +(!stated&&finite(output.share)&&worst?": the largest share of a bound that was used is "+productShare(output.share)+" ("+productFigureWord(...worst)+")":"")+".");
      else said.push(output.within===false?"The render is not within the bounds, and the record does not say where."
        :"Whether every figure of every frame is within its bound is not on record.");
      if(free.length)said.push("Measured and not held to its bound, so that it decides nothing: "
        +free.map(([name,figure])=>productFigureWord(name,figure)+(productUnheld(figure)?" ("+productUnheld(figure)+")":"")).join("; ")+".");
      if(stated)said.push("The reading, the bound and the share of each figure are the ones in the table of visual mode above: they are this file's.");
      if(widened.length)said.push("A bound is wider where the original's own renders differ from each other: that of "
        +widened.map(([name,figure])=>productFigureWord(name,figure)+" (the original's own renders read "+productFigure(figure.own)+")").join("; ")+".");
    }
    const kinds=[];
    if(pair("pictures"))kinds.push(productNumber(facts.pictures[1])+" pictures where the original has "+productNumber(facts.pictures[0]));
    if(pair("picture"))kinds.push("pictures of "+facts.picture[1]+" where the original's are "+facts.picture[0]);
    if(pair("pix_fmt"))kinds.push("the pixel format "+facts.pix_fmt[1]+" where the original's is "+facts.pix_fmt[0]);
    if(pair("readable")&&facts.readable[1]===false)kinds.push("pictures that cannot be read");
    if(kinds.length)said.push("No figure was measured, because the delivered code's render wrote pictures of another kind than the original's: "+kinds.join("; ")+".");
    const missing=productNames(output?.missing);
    if(missing.length)said.push("No figure was measured, because the delivered code's render did not write every picture the original's does. Missing (five are named at most): "+missing.join(", ")+".");
    if(!measured.length&&!kinds.length&&!missing.length&&film.held===false)said.push("No figure was measured.");
    if(film.held===true&&measured.length)said.push("The film is what the original's encoder makes of these pictures.");
    if(film.held===false) {
      const paths=productNames(film.paths);
      said.push("The film is not held to be what the original's encoder makes of the delivered code's pictures: "
        +(Object.hasOwn(productFilmWhys,film.why)?productFilmWhys[film.why]:"why is not on record")+(paths.length?" ("+paths.join(", ")+")":"")+".");
    }
    const similarity=productObject(output?.similarity);
    const alike=[["ssim","SSIM"],["vmaf","VMAF"]].filter(([key])=>productFigure(similarity[key])!=null).map(([key,label])=>label+" "+productFigure(similarity[key]));
    if(alike.length)said.push("For the record, and deciding nothing: "+alike.join(", ")+".");
    return said.length?said.join(" "):"What the comparison of the pictures found is not on record.";
  }
  // One picture of the report's site under its label; null for a path that is not one of the site's pictures.
  function productPicture(make,path,label,frame) {
    if(typeof path!=="string" || !productPicturePath.test(path))return null;
    const box=make("div",null,"report-product-picture"),image=make("img");
    image.src=path;image.alt=label+", frame "+frame;image.loading="lazy";
    box.append(make("span",label),image);
    return box;
  }
  // The pictures of one frame: the original's and the delivered code's side by side; the same two in one place,
  // one of them shown, with a button that switches between them (so that an eye sees what moves); and their
  // difference, multiplied by the stated number so that it can be seen. Over them the frame's number and the
  // figure it is among the worst frames of, in the report's words for it (``what``; not said where the output
  // did not measure that figure). null for a frame without its three pictures.
  function productFrameView(make,frame,what) {
    const number=frame?.frame;
    if(!productFrame(number))return null;
    const sides=[["original","The original's render"],["candidate","The delivered code's render"]];
    const beside=sides.map(([side,label])=>productPicture(make,frame[side],label,number)),one=sides.map(([side,label])=>productPicture(make,frame[side],label,number));
    const gain=finite(frame.gain)&&frame.gain>0?productFigure(frame.gain):null;
    const difference=productPicture(make,frame.difference,"The difference of the two pictures, "+(gain!=null?"multiplied by "+gain:"made brighter"),number);
    if(beside.includes(null) || !difference)return null;
    const view=make("figure",null,"report-product-frame");view.dataset.productFrame=String(number);
    const pair=make("div",null,"report-product-pair");pair.append(...beside);
    const flip=make("div",null,"report-product-flip"),button=make("button","Switch between the two pictures","button");
    button.type="button";one[1].hidden=true;
    button.onclick=()=>{for(const box of one)box.hidden=!box.hidden;};
    flip.append(button,...one);
    view.append(make("figcaption","Frame "+number+(what?" · one of the frames where this read highest: "+what:"")),pair,flip,difference);
    return view;
  }
  // How many frames' pictures a report names and does not show, by why; "" where it shows them all.
  function productNotShownText(output) {
    const left=productObject(output?.left_out);
    const whys=[["changed","the files in the job were not the ones the comparison recorded any more"],["unreadable","the files were no pictures a report can hold"],
      ["too_large","the pictures did not fit the report"]].filter(([name])=>Number.isInteger(left[name])&&left[name]>0);
    const total=whys.reduce((sum,[name])=>sum+left[name],0);
    return total?"The pictures of "+plural(total,"frame","frames")+" are not shown: "+whys.map(([name,why])=>left[name]+" because "+why).join("; ")+".":"";
  }
  // Of how many frames the comparison wrote pictures that the copy of a report for publication does not hold
  // (not_published): a report that is published holds no picture of the film. The count is of the frames the
  // comparison's row names, which the report a job keeps may show fewer of (a picture that is not the recorded one
  // any more, or does not fit, is left out there). "" for the report a job keeps, and where none is named.
  function productNotPublishedText(output) {
    const count=output?.not_published;
    return Number.isInteger(count)&&count>0?"The pictures the comparison wrote of "+plural(count,"frame","frames")+" are not in this copy of the report, which is the one made for publication: "
      +"a report that is published holds no picture of the film. The report the job keeps on the machine it ran on shows them, or says why it does not show one.":"";
  }
  // The frames of every output that was compared at its pictures; null for a report without the record.
  function productEvidenceBlock(make,product) {
    const listed=productOutputs(product);
    if(!listed.length)return null;
    const block=make("div",null,"report-product-evidence");block.id="report-product-evidence";
    block.append(make("h3","Frames · where the delivered code's pictures differ most from the original's"),make("p",
      "Each figure is read frame by frame, and a frame is named by its number in the order the encoder reads the pictures, the first being 0. What is named and shown here is evidence for a reader: nothing here confirms or decides anything."));
    let number=0;
    for(const [command,outputs] of listed)for(const output of outputs) {
      number+=1;
      const part=make("div",null,"report-product-output");part.dataset.productCommand=command;part.dataset.productOutput=output.output;
      const stated=productStated(product,output),measured=productMeasured(output);
      const word=frame=>{const found=measured.find(([name])=>name===frame?.figure);return found?productFigureWord(...found):null;};
      part.append(make("h4",command+" · "+output.output),make("p",productVerdictText(output,stated)));
      const table=productFramesTable(make,output,"report-product-frames-"+number,stated);if(table)part.append(table);
      const views=productList(output.frames).map(frame=>productFrameView(make,frame,word(frame))).filter(Boolean),left=productNotShownText(output),away=productNotPublishedText(output);
      if(views.length)part.append(make("p","Of each frame below: the original's picture and the delivered code's side by side, then the two in one place to switch between, then their difference."),...views);
      if(away)part.append(make("p",away,"report-empty"));
      if(left)part.append(make("p",left,"report-empty"));
      // Where the comparison could not write its pictures (``unwritten``), that is said, in the page's own words:
      // why is the job's own record, and no part of a report.
      if(output.unwritten===true&&!views.length)part.append(make("p","The comparison could not write the pictures of this file's worst frames, so none is shown here.","report-empty"));
      else if(table&&!views.length&&!left&&!away)part.append(make("p","No picture of a frame is on record for this file.","report-empty"));
      block.append(part);
    }
    return block;
  }
  // The lines of the original that never ran (report.product.coverage): counted on the original while the named
  // commands rendered it, over the lines that hold code. The share is of those lines, and is a hint of how much
  // of a unit no render ran: never of what the job removed. A unit of which the counts say nothing is "not
  // measured", never 0%; and counts that do not add up (more lines that never ran than lines that hold code) are
  // "not measured" too, never a share above the whole.
  const productCounted=(counted,never)=>finite(counted)&&counted>0&&!(finite(never)&&never>counted);
  function productCoverageText(coverage) {
    const commands=productNames(coverage?.commands),counted=coverage?.counted,never=coverage?.never;
    return "While "+(commands.length?(commands.length===1?"the command ":"the commands ")+commands.join(", "):"the declared commands")+" rendered the original, "
      +(productCounted(counted,never)&&finite(never)?productNumber(never)+" of its "+productNumber(counted)+" lines that hold code never ran ("+productShare(never/counted)+")"
        :"how many of its lines that hold code never ran was not measured")
      +". They were counted on the original, before any author changed it: the share says how much of a unit no render ran, not how much the job removed.";
  }
  function productCoverageTable(make,coverage) {
    const rows=productRows(coverage?.units).map(row=>{
      const measured=finite(row.spoken)&&row.spoken>0&&productCounted(row.counted,row.never);
      return [row.id,productNumber(row.files),productNumber(row.spoken),
        ...(measured?[productNumber(row.counted),productNumber(row.never),finite(row.never)?productShare(row.never/row.counted):DASH]:["not measured","not measured","not measured"])];
    });
    return rows.length?productTable(make,"report-product-coverage",["Unit","Files","Files the counts speak of","Lines that hold code","Never ran","Share that never ran"],rows,"productCoverageUnit"):null;
  }
  function productCoverageBlock(make,product) {
    const coverage=product?.coverage;
    if(!coverage || typeof coverage!=="object" || Array.isArray(coverage))return null;
    const block=make("div",null,"report-product-lines"),table=productCoverageTable(make,coverage);block.id="report-product-lines";
    block.append(make("h3","Lines of the original that never ran"),make("p",productCoverageText(coverage)));
    if(table)block.append(table);
    return block;
  }
  // The passages files of two or more units repeat (report.product.passages): how many groups the job found and
  // how each ended, in the words of the record (product_result.passages), which say nothing of how often or when
  // the job's order sends a group back (kept: its passages are in one shared file now; put back: the job took the
  // change away again because it altered the product, with or without having sent the group back; unchanged: its
  // files are as they were found), how many were sent back to their author, and the characters and tokens the job
  // counted, the tokens when the layer of the groups was settled. What one copy of each passage would take away
  // is an upper estimate.
  const productPassageStates={kept:"kept",reverted:"put back",unchanged:"unchanged"};
  function productPassagesText(passages) {
    const found=passages?.found,count=name=>productNumber(passages?.[name]),tokens=productObject(passages?.tokens),said=[];
    if(found===0)return "The job looked for passages that files of two or more units repeat, and found no group of them.";
    said.push("The job found "+(finite(found)?plural(found,"group","groups"):"groups")+" of passages that files of two or more units repeat"
      +(passages?.settled===false?", and ended before the step was settled: how each group ended is not on record."
        :": "+count("kept")+" kept (the passages are in one shared file now), "+count("reverted")+" put back as "+(passages?.reverted===1?"it was":"they were")
          +" (the job took the change away again because it altered the product), "+count("unchanged")
          +" unchanged (the files are as they were found: the author changed nothing, or what it handed in was refused); "
          +count("sent_back")+" sent back to "+(passages?.sent_back===1?"its":"their")+" author at least once. A group can be put back without having been sent back to its author."));
    if(finite(passages?.characters))said.push("Of "+count("characters")+" characters of the units' files (outside white space, comments and blank lines), "+count("repeated")
      +" stand in repeated passages; one copy of each passage would take away "+count("saves")+" at most, an upper estimate and no result.");
    if(finite(passages?.left_out)&&passages.left_out>0)said.push(plural(passages.left_out,"repeated passage is","repeated passages are")+" in no group.");
    if(finite(tokens.before) || finite(tokens.after))said.push("Tokens of the groups' files with their shared files, before the layer of the groups and when it was settled: "
      +productNumber(tokens.before)+" → "+productNumber(tokens.after)+".");
    return said.join(" ");
  }
  // How many names a list of a group holds: the number the report's data states beside the list (a report names
  // the first fifty of a list), which is never less than the names listed; the names listed where it states none.
  const productCount=(stated,names)=>Number.isInteger(stated)&&stated>=names.length?stated:names.length;
  function productPassagesTable(make,passages) {
    const rows=productRows(passages?.groups).map(row=>{
      const tokens=productObject(row.tokens),units=productNames(row.units),all=productCount(row.units_count,units);
      return [row.id,units.length?units.map(name=>name+(name===row.host?" (host)":"")).join(", ")+(all>units.length?" (the first "+units.length+" of "+productNumber(all)+" are named)":""):DASH,
        typeof row.file==="string"&&row.file?row.file:DASH,
        productNumber(productCount(row.files_count,productNames(row.files)) || null),productNumber(row.repeated),productNumber(row.saves),productWord(productPassageStates,row.state),
        productNumber(row.repairs),productNumber(tokens.before),productNumber(tokens.after)];
    });
    return rows.length?productTable(make,"report-product-passages",["Group","Units","Shared file","Files","Repeated characters","One copy would take away at most","Ended","Repairs","Tokens before the layer","Tokens when the layer was settled"],rows,"productGroup"):null;
  }
  function productPassagesBlock(make,product) {
    const passages=product?.passages;
    if(!passages || typeof passages!=="object" || Array.isArray(passages))return null;
    const block=make("div",null,"report-product-repeated"),table=productPassagesTable(make,passages);block.id="report-product-repeated";
    block.append(make("h3","Repeated passages"),make("p",productPassagesText(passages)));
    if(table)block.append(make("p","A group's host is the unit its shared file counts for. A group's tokens are those of its files with its shared file, which is in no unit's row above. "
      +"They were counted when the layer of the groups was settled, and a group that was put back counts what it counted before: the units' rows above are of the delivered code."),table);
    if(finite(passages.groups_not_listed)&&passages.groups_not_listed>0)block.append(make("p",plural(passages.groups_not_listed,"more group is","more groups are")+" not listed.","report-empty"));
    return block;
  }
  // The files of the original that were left out because no declared render read them, by directory, the ones
  // with most files first ("." is the top of the tree). [] for a delivery that counts none.
  function productLeftOut(left) {
    const directories=left?.by_directory&&typeof left.by_directory==="object"?Object.entries(left.by_directory).filter(([,count])=>finite(count)):[];
    return directories.sort((a,b)=>b[1]-a[1] || (a[0]<b[0]?-1:a[0]>b[0]?1:0)).map(([name,count])=>(name==="."?"(top of the tree)":name)+": "+productNumber(count));
  }
  // The whole of it, in the order a product report is read: the sentence, and under it why a visual acceptance
  // that was asked is not used, where that is so; the commands, with what a hidden one is where there is one; in
  // tolerance mode what a pass within tolerance was held to (the table of both sides' figures, or that no render
  // passed within tolerance, or that the figures are not on record) and what the job counted of the original's
  // own renders; in visual mode what a pass within the bounds used of them (the table of the figures, or that no
  // render passed within the bounds, or that the figures are not on record); what the job counted of the
  // delivered code's differences, where a render differs; the code size with the units; and what is not held.
  function productBlock(make,report) {
    const product=report?.product || {},block=make("section",null,"report-product");block.id="report-product";
    block.dataset.productMatch=typeof product.match==="string"?product.match:"";block.dataset.productStatus=typeof report?.summary?.status==="string"?report.summary.status:"";
    const headline=make("p",productHeadline(report),"report-product-headline");headline.id="report-product-headline";
    block.append(headline);
    const asked=productAcceptanceText(product);
    if(asked){const line=make("p",asked,"report-product-acceptance");line.id="report-product-acceptance";block.append(line);}
    block.append(make("h3","Declared commands"),productCommandsTable(make,product));
    if(productRows(product.commands).some(row=>row.tier==="hidden"))block.append(make("p",
      "A hidden command renders a value of the parameter space the manifest declares, drawn by the job when it froze the original: no author saw it. It decides like any declared command. Only how its comparison ended and whether the file bytes were equal are stated: its picture, its counts, its output files and the seconds of its render could give the value away.","report-product-hidden"));
    const counted=[],differs=productDifferenceTable(make,product);
    if(product.match==="tolerance") {
      const table=productToleranceTable(make,product),within=productRows(product.commands).some(row=>row.status==="within_tolerance");
      block.append(make("h3","Tolerance · what a pass within tolerance was held to"));
      if(table)block.append(make("p",productToleranceText(product)),table);
      else block.append(make("p",within?"A render passed within tolerance, and the figures it was held to are not on record.":"No render passed within tolerance: no tolerance was used.","report-empty"));
      const own=productJitterTable(make,product);
      if(own)counted.push(make("h3","The original's own renders · what the job counted"),own);
    }
    if(product.match==="visual") {
      const table=productVisualTable(make,product),within=productRows(product.commands).some(row=>row.status==="within_bounds");
      block.append(make("h3","Visual mode · what a pass within the bounds used of them"));
      if(table)block.append(make("p",productVisualText(product)),table);
      else block.append(make("p",within?"A render passed within the bounds, and the figures of it are not on record.":"No render passed within the bounds: no bound was used.","report-empty"));
    }
    if(differs)counted.push(make("h3","The delivered code · what the job counted of its differences"),differs);
    // Where a render was compared at its pictures, the frames where they differ most, with pictures: after what
    // the mode's own table says, and before what the job counted (productEvidenceBlock).
    block.append(...[productEvidenceBlock(make,product)].filter(Boolean));
    if(counted.length&&product.match==="tolerance")counted.splice(1,0,make("p",
      "Counts and largest values as the job recorded them. They are other measures than the figures of the tolerance above, and the numbers of the original's own renders and of the delivered code are no pair."));
    if(counted.length&&product.match==="visual")counted.splice(1,0,make("p",
      "Counts and largest values as the job recorded them of the film itself. They are other measures than the figures of the bounds above, which are of the pictures the encoder reads."));
    block.append(...counted);
    block.append(make("h3","Code size"),make("p",productSizeText(product.size)));
    if(productRows(product.units).length)block.append(productUnitsTable(make,product));
    else block.append(make("p","No unit is recorded.","report-empty"));
    // Where they are on record, the lines of the original that never ran and the passages the units repeat.
    block.append(...[productCoverageBlock(make,product),productPassagesBlock(make,product)].filter(Boolean));
    const held=make("div");held.id="report-product-not-held";
    const sentences=Array.isArray(product.not_held)?product.not_held.filter(text=>typeof text==="string"&&text):[];
    if(sentences.length){const list=make("ul");for(const text of sentences)list.append(make("li",text));held.append(list);}
    const left=product.left_out,directories=productLeftOut(left);
    if(left&&typeof left==="object") {
      held.append(make("p",productNumber(left.files)+(left.files===1?" file":" files")+" of the original "+(left.files===1?"was":"were")
        +" left out because no declared render read "+(left.files===1?"it":"them")+(directories.length?", by directory:":".")));
      if(directories.length){const list=make("ul");list.id="report-product-left-out";for(const text of directories)list.append(make("li",text));held.append(list);}
    }
    if(!sentences.length&&!(left&&typeof left==="object"))held.append(make("p","Nothing is recorded here.","report-empty"));
    block.append(make("h3","Not held"),held);
    return block;
  }
  // The page of a product job's report: the block above under the page's heading, then how it was measured and
  // the snapshot's identity. The capability tree of such a job is generated and is no choice of anybody: it is
  // not shown (report.css hides the planner's sections under ``report-product-page``).
  function mountProduct(payload) {
    const report=payload.report,binding=report.binding || {};
    const make=(tag,text,className)=>{
      const node=document.createElement(tag);
      if(text!=null)node.textContent=text;
      if(className)node.className=className;
      return node;
    };
    document.body.classList.add("report-page","report-product-page");
    document.title=payload.plan.name+" · nanolize report";
    document.querySelector(".brand-section").textContent="nanolize report";
    document.querySelector(".local-badge").textContent="VERSIONED · READ ONLY";
    document.querySelector(".eyebrow").textContent="PRODUCT MODE · RENDERS AND CODE SIZE";
    document.getElementById("snapshot-label").textContent="Original "+(binding.original_git_head?.slice(0,10) || "snapshot")+" → candidate "+(binding.candidate_git_head?.slice(0,10) || "snapshot");
    const actions=make("div",null,"report-exports");
    for(const [type,file] of [["json","data.json"],["csv","metrics.csv"]]) {
      const link=make("a","Download "+type.toUpperCase(),"button");link.href=file;link.download=file;link.dataset.reportExport=type;actions.append(link);
    }
    document.querySelector(".heading-actions").append(actions);
    const block=productBlock(make,report);
    document.querySelector(".page-heading").after(block);
    const methodology=make("details",null,"report-methodology");methodology.id="report-methodology";methodology.append(make("summary","Measurement and comparison scope"));
    const notes=make("div");for(const text of report.methodology || [])notes.append(make("p",text));
    notes.append(make("h3","Snapshot identity"));for(const [key,value] of Object.entries(binding))if(value!=null)notes.append(make("p",key+": "+value,"report-digest"));
    methodology.append(notes);block.after(methodology);
    return {ready:true,product:true,inspect:()=>{},getState:()=>({product:true,match:report.product.match || null,commands:productRows(report.product.commands).length}),refresh:()=>{}};
  }
  function mount(payload, view) {
    const report = payload.report;
    if (!view || !report || report.operation !== "nanolize_report") return {ready:false};
    // A product job's report is another page: nothing below is said of a job without checks.
    if (report.product) return mountProduct(payload);
    const $ = id => document.getElementById(id);
    const make = (tag,text,className) => {
      const node = document.createElement(tag);
      if (text != null) node.textContent = text;
      if (className) node.className = className;
      return node;
    };
    const records = new Map(report.nodes.map(node=>[node.id,node]));
    const nativeNodes = new Map(globalThis.NanolizeFunctionTree.buildNodes(payload.plan.capabilities).map(node=>[node.id,node]));
    const mapped = new Map([...nativeNodes].map(([id,node])=>[id,nodeRecord(node,records)]));
    const state = {tab:"validation",filter:"all",refreshes:0};
    document.body.classList.add("report-page");
    document.title = payload.plan.name + " · nanolize report";
    document.querySelector(".brand-section").textContent = "nanolize report";
    document.querySelector(".local-badge").textContent = "VERSIONED · READ ONLY";
    document.querySelector(".eyebrow").textContent = "FUNCTIONAL GRAPH · CODE AND VERIFICATION";
    const viewNote = document.querySelector("#understanding-controls>span");
    if (viewNote) viewNote.textContent = "Original structure. Versioned results.";
    document.querySelector(".trust-note p").textContent = "Direct and related check evidence are shown separately. Related passes do not establish that this module was directly tested. Function steps show owning-module evidence as context only.";
    const binding = report.binding || {};
    $("snapshot-label").textContent = "Original " + (binding.original_git_head?.slice(0,10) || "snapshot") + " → candidate " + (binding.candidate_git_head?.slice(0,10) || "snapshot");
    const frozenControls = "#scope-core,#scope-all,#reset-button,#export-button,#submit-button,.node-check,#detail-actions button";
    function freezeControls() {
      for (const control of document.querySelectorAll(frozenControls)) control.disabled = true;
    }
    document.addEventListener("click",event=>{
      if (event.target.closest(frozenControls)) {event.preventDefault();event.stopImmediatePropagation();}
    },true);
    document.addEventListener("change",event=>{
      if (event.target.matches(frozenControls)) {event.preventDefault();event.stopImmediatePropagation();}
    },true);
    // The report site publishes data.json and metrics.csv next to this page.
    const actions = make("div",null,"report-exports");
    for (const [type,file] of [["json","data.json"],["csv","metrics.csv"]]) {
      const link = make("a","Download " + type.toUpperCase(),"button");link.href=file;link.download=file;link.dataset.reportExport=type;actions.append(link);
    }
    document.querySelector(".heading-actions").append(actions);
    const summary = make("section",null,"report-summary");summary.setAttribute("aria-label","nanolize results");
    const measuredSize = codeSize(report);
    const attribution = report.summary.size_attribution;
    if (report.scope) {
      const scope = make("p", "Scope: " + report.scope.preset + " · " + report.scope.kept.length + " retained · " + report.scope.removed.length + " not retained. Only retained capabilities are assessed.", "report-source-breakdown");
      summary.append(scope);
    }
    if (attribution) {
      const footprint = make("div", null, "report-stat");
      footprint.append(make("span", "Original → selected footprint → rewritten"),
        make("strong", [attribution.original_total, attribution.selected_original_estimate, attribution.candidate_total].map(lines).join(" → ")),
        make("p", "Source + configuration tokens. Selected footprint is a mapped-file estimate; shared code and configuration cannot be attributed exactly."));
      summary.append(footprint);
      for (const [label, data, note] of [
        ["Scope reduction · estimate", attribution.scope_reduction_estimate, "Compared with the full original"],
        ["Rewrite reduction · estimate", attribution.rewrite_reduction_estimate, "Compared with the selected original footprint; percentages are not additive"]
      ]) {
        const card = make("div", null, "report-stat");
        card.append(make("span", label), make("strong", finite(data.percent) ? data.percent.toFixed(1) + "%" : "Unknown"), make("p", note));
        summary.append(card);
      }
    }
    for (const [label,value,note] of [
      [measuredSize.label,lines(measuredSize.before)+" → "+lines(measuredSize.after),measuredSize.unit === "tokens" ? "Frozen tokenizer; distinct from model usage" : "Historical physical source-line inventory"],
      ["Code reduction",reduction(measuredSize),"Measured size; not a proof of feature equivalence"]
    ]) {const card=make("div",null,"report-stat");card.append(make("span",label),make("strong",value),make("p",note));summary.append(card);}
    if (measuredSize.unit === "tokens") {
      const scope=make("p", "Source tokens: "+lines(measuredSize.source_before)+" → "+lines(measuredSize.source_after)+
        ". Configuration tokens: "+lines(measuredSize.configuration_before)+" → "+lines(measuredSize.configuration_after)+
        ". Informational source lines: "+lines(report.summary.before)+" → "+lines(report.summary.after)+"."+
        // The size without Python comments and docstrings, and how much of each public surface is documented.
        (measuredSize.code_only ? " Code only, without Python comments and docstrings: "+lines(measuredSize.code_only.before)+" → "+lines(measuredSize.code_only.after)+
          " tokens. Documented public definitions: "+(finite(measuredSize.documented_percent?.original)?measuredSize.documented_percent.original.toFixed(0)+"%":"unknown")+
          " → "+(finite(measuredSize.documented_percent?.delivered)?measuredSize.documented_percent.delivered.toFixed(0)+"%":"unknown")+"." : ""), "report-note");
      if (!measuredSize.complete) scope.append(make("strong", " Incomplete token measurement: these subtotals do not establish a reduction or budget pass."));
      summary.append(scope);
    }
    const evidenceCard=make("div",null,"report-stat"),totals=make("dl",null,"report-evidence-totals");
    evidenceCard.append(make("span","Evidence across "+report.nodes.length+" capability nodes"));
    for(const [category,label] of Object.entries(evidenceLabels)) {
      const item=make("div");item.append(make("dt",category==="unverified"?"No conclusive verification":label),make("dd",String(report.summary.evidence_counts[category] || 0)));totals.append(item);
    }
    evidenceCard.append(totals,make("p","Counts include functional modules and grouping nodes. Check records may be shared; coverage remains limited."));summary.append(evidenceCard);
    document.querySelector(".overview").after(summary);
    const overall=make("section",null,"report-note");overall.id="report-overall-verification";overall.setAttribute("aria-label","Overall verification");
    const overallStatus=report.summary.verification_status || "not_recorded";
    const overallLabels={checks_passed:"Recorded checks passed",passed:"Recorded checks passed",regressed:"Regressions observed",regressions_observed:"Regressions observed",failed:"Failed",unverified:"Not verified",not_recorded:"Not recorded"};
    overall.dataset.reportOverallStatus=overallStatus;
    overall.append(make("strong","Overall verification: "+(overallLabels[overallStatus] || overallStatus.replaceAll("_"," "))),
      make("p","Unattributed failed checks: "+unattributedFailures(report.summary.unattributed_checks)+". Overall verification is separate from local module badges; checks without a direct module target remain visible under Measurement and verification scope."));
    const checkCoverage=report.summary.check_coverage;
    if(checkCoverage) {
      overall.append(make("strong","Planned verification checks"),
        make("p",checkCoverage.passed+" passed · "+checkCoverage.failed+" failed · "+
          checkCoverage.not_run+" not run or unrecorded · "+checkCoverage.inconclusive+" inconclusive · "+
          checkCoverage.out_of_scope+" outside acceptance. These counts describe check groups."));
    }
    summary.after(overall);
    // Checks set aside because the original fails them too without what the selection removes: said beside the
    // overall status, which counts them as no failure.
    overall.append(...scopeAsideBlock(make,report));
    const leaves=report.summary.leaf_coverage;
    if(leaves) {
      const missing=leaves.missing.map(id=>id+" ("+(leaves.why_missing[id] || []).map(code=>code.replaceAll("_"," ")).join(", ")+")");
      const total=leaves.valid.length+leaves.missing.length+leaves.exempted.length;
      overall.append(make("strong","Leaf test validity: "+leaves.valid.length+" of "+total+" selected leaves have a valid test"+(leaves.strict?" (strict)":"")),
        make("p",(missing.length?"Without a valid test: "+missing.join("; ")+". ":"")+(leaves.exempted.length?"Owner-exempted, not covered: "+leaves.exempted.join(", ")+". ":"")
          +"A valid test uses public interfaces, passes and repeats on the original, runs its cases and, where the leaf owns Python functions to knock out, fails by behavior when they are knocked out; passing checks alone are not coverage."));
    }
    // What the author could read of the original: one statement for the whole delivery, then what was recorded.
    overall.append(consultedBlock(make,report.summary));
    if(report.summary.original_checks) {
      // Original checks the conversion left out of acceptance, and what a replay of their tests counted.
      const left=report.summary.original_checks;
      overall.append(make("strong","Original checks left out of acceptance: "+left.checks+" check groups, "+left.tests+" test functions as written"),
        make("p",left.unverified+" of them were verified by nothing in this run ("+left.public_unverified+" use only the public interface); "
          +left.kept+" are still criteria, "+left.migrated+" were migrated and "+left.excluded+" were set aside."));
      const text=replayText(report.summary.original_replay);
      if(text)overall.append(make("p",text));
    }
    if(report.summary.performance) {
      // What the performance acceptance measured against the original: only a job whose owner turned it on has it.
      const measured=report.summary.performance;
      overall.append(make("strong","Performance against the original: "+(performanceLabels[measured.status] || "not measured")),make("p",performanceText(measured)));
      // A job that measures what the project itself declares lists the project's claims under those sentences.
      const claims=performanceClaimsBlock(make,measured);
      if(claims)overall.append(claims);
      // So the project's own benchmark commands, where the manifest declares some: every number with both sides' figures.
      const commands=performanceCommandsBlock(make,measured);
      if(commands)overall.append(commands);
    }
    if(report.rewrite_progress) {
      const progress=report.rewrite_progress;
      const behavior=behaviorHeadline(report);
      const size={met:"Token target met",unmet:"Token target not met",unverified:"Token target not verified"}[progress.size_acceptance] || "Token target not verified";
      // Between behavior and size, for a job with performance acceptance on: the order of its priorities.
      const speed=performanceAcceptance[progress.performance_acceptance];
      overall.append(make("strong","Functionality first: "+behavior+(speed?" · "+speed:"")+" · "+size),
        make("p",repairHistory(progress)+" Local code growth is allowed during repair. The original token target remains unchanged."));
      if(progress.behavior_acceptance==="passed" && progress.size_acceptance==="unmet")overall.append(make("p","The checked candidate is preserved, but the requested compression target was not reached. Passing configured checks is not proof of full equivalence."));
    }
    const toolbar=make("div",null,"report-toolbar"),label=make("label","Highlight evidence "),filter=make("select");filter.id="report-status-filter";
    for (const [value,text] of [["all","All evidence"],...Object.entries(evidenceLabels),["module_context","Steps with module evidence"],["no_step_checks","Steps without checks"]]) {const option=make("option",value==="unverified"?"No conclusive verification":text);option.value=value;filter.append(option);}
    label.append(filter);toolbar.append(label,make("span","Other nodes stay visible to preserve graph context."));
    // Evidence filtering belongs to the main report, even when the optional
    // display controls are collapsed behind progressive navigation.
    ($("advanced-display") || document.querySelector(".function-controls")).after(toolbar);
    const legend=make("p","Green means direct checks passed; blue means related checks passed, with no direct pass implied. Red applies only to direct local failures. Counts are check records, not test cases or coverage percentages. Function steps retain neutral module context. Code scopes can overlap.","report-legend");toolbar.after(legend);
    const detail=make("section",null,"report-detail");detail.id="report-detail";detail.setAttribute("aria-label","Code and verification evidence");$("detail-content").before(detail);
    const methodology=make("details",null,"report-methodology");methodology.id="report-methodology";methodology.append(make("summary","Measurement and verification scope"));
    const notes=make("div");for(const text of report.methodology || [])notes.append(make("p",text));
    const installation=report.installation || {};
    notes.append(make("h3","Installation"),make("p",(installation.status || "not_run")+" · "+(installation.checks_passed || 0)+" / "+(installation.checks_total || 0)+" checks passed"));
    if(report.summary.unattributed_checks?.length) {
      notes.append(make("h3","Checks without a direct module target"),make("p","These checks remain recorded evidence; their results are not assigned to individual module badges."));
      checkCards(notes,report.summary.unattributed_checks);
    }
    notes.append(make("h3","Snapshot identity"));for(const [key,value] of Object.entries(binding))if(value!=null)notes.append(make("p",key+": "+value,"report-digest"));
    methodology.append(notes);document.querySelector(".editor-grid").after(methodology);
    // Put the native graph immediately after a small, independent outcome summary.
    // Detailed evidence stays in this document, never in a scrolling iframe.
    const overview=make("section",null,"report-outcomes");overview.id="report-outcomes";
    overview.setAttribute("aria-label","Independent experiment outcomes");
    const retained=measuredSize.before>0 && finite(measuredSize.after)
      ? (100*measuredSize.after/measuredSize.before).toFixed(1)+"% retained" : "Measurement unavailable";
    for(const [label,value,note] of [
      ["Behavior checks",overallLabels[overallStatus] || "Not verified","Installation: "+(report.installation?.status || "not_run").replaceAll("_"," ")],
      ["Code simplification",reduction(measuredSize),retained]
    ]) {
      const card=make("article",null,"report-outcome");
      card.append(make("span",label),make("strong",value),make("p",note));overview.append(card);
    }
    const editor=document.querySelector(".editor-grid");editor.before(overview);
    // A job that went without a structure index, or unbound, says so here, where the outcomes are read, and
    // after it a delivery that holds files of left-out capabilities again.
    overview.after(...summaryNotes(make,report.summary));
    // Keep optional display settings and the evidence legend below the canvas.
    const caption=document.querySelector(".map-caption");
    caption.after($("advanced-display"),$("relationship-controls"),toolbar,legend);
    const details=make("details",null,"report-details");details.id="report-details";
    details.append(make("summary","Measurements and repair history"));
    const body=make("div",null,"report-details-body");body.append(summary,overall,methodology);
    details.append(body);editor.after(details);
    const advisory=report.summary.code_size?.target_policy==="advisory" || payload.plan.source_budget?.policy==="advisory";
    if(advisory)overall.append(make("p","The initial code-size target is advisory. Functional repairs may exceed it; a measured target miss does not invalidate passing behavior or trigger size-only retries."));
    const badge=record=>{
      const display=evidenceDisplay(record),node=make("span",display.label,"report-status "+display.category);
      node.title=record.inherited?"No independent step check result. Owning-module evidence is context only.":coverageLabels[display.evidence.coverage] || coverageLabels.not_established;
      return node;
    };
    function decorate() {
      freezeControls();
      $("tree-heading").textContent = view.viewMode() === "graph" ? "Functional relationship graph" : "Functional capability tree";
      $("map-description").textContent = "Explore the original functional structure with measured code size and recorded verification.";
      for(const row of $("capability-tree").querySelectorAll(".node-row[data-capability-id]")) {
        const record=mapped.get(row.dataset.capabilityId);if(!record)continue;
        const display=evidenceDisplay(record);
        row.dataset.reportStatus=record.validation.status;row.dataset.reportInherited=String(record.inherited);row.dataset.reportEvidence=display.category;
        row.classList.toggle("report-muted",state.filter!=="all"&&display.category!==state.filter);
        if(row.querySelector(".report-node"))continue;
        const footer=make("div",null,"report-node"),count=make("div",null,"report-node-lines");
        const size=nodeSize(record);
        count.append(make("span",lines(size.before)+" → "+lines(size.after)+" "+size.unit),make("strong",reduction(size)));
        count.title=record.inherited?"Inherited module file scope, not independently measured step code":"Associated files; shared across capabilities, not additive";
        const e=display.owner || display.evidence,scope=record.inherited?"Module: ":"";
        const checkCount=make("span",scope+"Direct "+e.direct.total+" · Related "+e.related.total,"report-run");
        checkCount.title=record.inherited?"Owning-module check records only; this step has no independent checks.":coverageLabels[e.coverage] || coverageLabels.not_established;
        const badges=make("div",null,"report-node-badges");badges.append(badge(record),checkCount);footer.append(count,badges);row.querySelector(".node-footer").append(footer);
      }
    }
    function section(title) {const node=make("section",null,"report-block");node.append(make("h3",title));return node;}
    function list(parent,values,empty) {
      if(!values?.length){parent.append(make("p",empty,"report-empty"));return;}
      const ul=make("ul");for(const value of values)ul.append(make("li",typeof value==="string"?value:JSON.stringify(value)));parent.append(ul);
    }
    function executionSummary(parent,validation) {
      parent.append(make("p",validation.executed?"At least one directly targeted candidate check was executed.":"No directly targeted candidate execution is recorded."));
      if(validation.baseline_status)parent.append(make("p","Original baseline: "+validation.baseline_status));
      if(validation.candidate_status)parent.append(make("p","Candidate: "+validation.candidate_status));
    }
    function evidenceSummary(parent,record,ownerContext=false) {
      const e=evidenceFor(record);
      for(const [label,counts] of [["Direct",e.direct],["Related",e.related]])parent.append(make("p",label+" check records: "+counts.total+" total · "+counts.passed+" passed · "+counts.failed+" failed · "+counts.inconclusive+" inconclusive","report-evidence-counts"));
      parent.append(make("p",coverageLabels[e.coverage] || coverageLabels.not_established,"report-coverage"));
      if(e.related.total)parent.append(make("p",ownerContext?"Related records concern the owning module’s context; they do not verify this function step.":"Related records provide context; they do not establish a direct pass or failure for this module."));
      parent.append(make("p","Recorded local validation status: "+(record.validation?.status || "unknown")+" (audit field)","report-audit"));
    }
    function checkCards(parent,checks) {
      if(checks?.length>4) {
        const disclosure=make("details",null,"report-check-disclosure");
        disclosure.append(make("summary","Show "+checks.length+" check records"));
        parent.append(disclosure);parent=disclosure;
      }
      for(const check of checks || []) {
        const card=make("article",null,"report-check");card.append(make("h4",check.name));
        for(const [label,value] of [["Result",check.status],["Reason",check.reason?.replaceAll("_"," ")],["Criterion",notCriterion[check.not_criterion]],["Original baseline",check.baseline_status],["Candidate",check.candidate_status],["Scope",check.scope],["Role",check.role],["Comparison",check.compare]])if(value!=null)card.append(make("p",label+": "+value));
        const cases=side=>side?Object.entries(side).map(([key,n])=>n+" "+key).join(", "):"none";
        if(check.baseline_cases||check.candidate_cases)card.append(make("p","Test cases (original → candidate): "+cases(check.baseline_cases)+" → "+cases(check.candidate_cases)));
        if(check.target_capabilities)card.append(make("p","Direct module targets: "+(check.target_capabilities.join(", ") || "Unattributed")));
        if(check.capabilities?.length)card.append(make("p","Declared check scope: "+check.capabilities.join(", ")));
        if(check.attribution)card.append(make("p","Target attribution: "+check.attribution));
        if(check.evidence_id)card.append(make("p","Evidence: "+check.evidence_id,"report-digest"));
        parent.append(card);
      }
    }
    function relatedEvidence(fragment,validation,ownerContext) {
      if(!validation.related_checks?.length&&!validation.context)return;
      const related=section(ownerContext?"Owning module’s related or descendant checks · context only":"Related or descendant checks · not this module’s result");
      related.append(make("p","These related checks and aggregate results provide context. They do not establish a direct local pass or failure."));
      const context=validation.context;
      if(context?.status)related.append(make("p","Recorded aggregate (module and descendants): "+(statuses[context.status] || context.status)));
      if(context?.baseline_status)related.append(make("p","Aggregate original baseline: "+context.baseline_status));
      if(context?.candidate_status)related.append(make("p","Aggregate candidate: "+context.candidate_status));
      checkCards(related,validation.related_checks);
      if(context?.blockers?.length)list(related,context.blockers);
      fragment.append(related);
    }
    function renderValidation(record) {
      const fragment=document.createDocumentFragment(),v=record.validation;
      const direct=section(record.inherited?"Direct checks for this function step":"Direct checks for this module");
      evidenceSummary(direct,record);
      executionSummary(direct,v);
      if(!v.checks?.length)direct.append(make("p",v.status==="retired"?"This node is out of scope; no independent test result is assigned."
        :v.status==="carried"?"This node is kept as the original's: no author wrote it, and no check of this run verified it. That is no gap of the delivery."
        :"No checks are mapped directly; missing coverage is not a pass.","report-empty"));
      checkCards(direct,v.checks);fragment.append(direct);
      const limits=section("Local coverage and blockers");list(limits,v.blockers,"No separate local blockers recorded. Results remain limited to the direct checks and configurations.");fragment.append(limits);
      if(record.original_checks) {
        // The module's original tests: what stayed in acceptance, and what the conversion left out of it.
        const o=record.original_checks,left=section("Original tests · in acceptance and left out");
        left.append(make("p","Still in acceptance: "+o.retained_checks+(o.retained_checks===1?" original check group":" original check groups")
          +(finite(o.retained_cases)?" ("+o.retained_cases.toLocaleString("en-US")+" cases run on the original)":"")+"."),
          make("p","Left out at conversion: "+o.tests+" test functions as written, "+o.public+" of them using only the public interface. Of these "
            +o.kept+" are still criteria, "+o.migrated+" were migrated, "+o.excluded+" were set aside and "+o.unverified+" are unverified ("
            +o.public_unverified+" public)."),
          make("p","A test function is counted as written (a parametrized one is one); a case is what a run reported. The two are not added up.","report-empty"));
        if(o.replay)left.append(make("p",moduleReplayText(o.replay)));
        fragment.append(left);
      }
      if(record.performance&&!record.inherited) {
        // The module's performance benchmarks against the original (a job with performance acceptance on): counts.
        const speed=section("Performance against the original");
        speed.append(make("p",modulePerformanceText(record.performance)),
          make("p","A benchmark is a criterion once it was shown to depend on this module's code. These counts say nothing of behavior and change no check's result.","report-empty"));
        fragment.append(speed);
      }
      if(record.inherited&&record.owner_validation) {
        const owner=record.owner_validation,context=section("Owning module’s direct checks · context only");
        context.append(make("p","Evidence source: "+record.owner),make("p","Owning module evidence: "+evidenceDisplay({id:record.owner,validation:owner}).label+". This is not a result for this function step."));
        evidenceSummary(context,{id:record.owner,validation:owner},true);
        executionSummary(context,owner);
        if(!owner.checks?.length)context.append(make("p","No direct checks are recorded for the owning module.","report-empty"));
        checkCards(context,owner.checks);
        if(owner.blockers?.length)list(context,owner.blockers);
        fragment.append(context);relatedEvidence(fragment,owner,true);
      } else relatedEvidence(fragment,v,false);
      return fragment;
    }
    function renderCode(record) {
      const fragment=document.createDocumentFragment(),loc=record.loc,size=nodeSize(record),scope=section("Associated code");
      scope.append(make("strong",lines(size.before)+" → "+lines(size.after)+" "+size.unit+" · "+reduction(size),"report-large"),
        make("p","Mapping: "+loc.mapping_status),make("p",record.inherited?"These are the owning module’s file counts. This function step has not been independently measured.":"Associated file counts may overlap across capabilities; they are not exclusive implementation sizes and cannot be added together."));
      if (record.tokens) scope.append(make("p", record.tokens.scope), make("p", "Informational source lines: "+lines(loc.before)+" → "+lines(loc.after)+"."));
      if(loc.mapping_status!=="mapped")scope.append(make("p","Missing candidate mappings stay unknown. A renamed or absent original path does not imply zero lines.","report-note"));
      fragment.append(scope);
      for(const [title,key] of [["Original files","before_files"],["Candidate files","after_files"]]) {
        const files=section(title),rows=make("ul",null,"report-files");
        for(const file of loc[key] || []){const li=make("li");li.append(make("code",file.path),make("span",record.tokens ? lines(record.tokens[key]?.find(value=>value.path===file.path)?.tokens)+" tokens · "+lines(file.lines)+" lines" : lines(file.lines)+" lines"));rows.append(li);}
        if(rows.childElementCount)files.append(rows);else files.append(make("p",key==="after_files"&&!finite(loc.after)?"Unmapped":"No associated files","report-empty"));fragment.append(files);
      }
      return fragment;
    }
    function renderDetail() {
      freezeControls();const record=mapped.get(view.activeId());if(!record)return;
      detail.dataset.reportNode=record.id;detail.replaceChildren(badge(record));
      if(record.inherited) {
        const note=make("div",null,"report-note");note.append(make("strong","Inherited code scope · not independently tested"),make("p",record.validation.status==="retired"?"This function step follows its owning module out of scope. Code counts are inherited; owning-module checks are shown separately as context.":"Only code counts are inherited from the owning module. This function step has no direct verification result; owning-module checks are shown separately as context."));
        const owner=make("button","Inspect owning module","button");owner.type="button";owner.dataset.reportInspect=record.owner;note.append(owner);detail.append(note);
      }
      const tabs=make("div",null,"report-tabs");tabs.setAttribute("role","group");tabs.setAttribute("aria-label","Report details");
      for(const [key,text] of [["validation","Verification"],["code","Code"]]) {const button=make("button",text);button.type="button";button.dataset.reportTab=key;button.setAttribute("aria-pressed",String(state.tab===key));tabs.append(button);}
      detail.append(tabs,state.tab==="code"?renderCode(record):renderValidation(record));
      for(const block of $("detail-content").querySelectorAll(".detail-block")) {
        const title=block.querySelector("h3")?.textContent || "";
        block.classList.toggle("report-native-hidden",!(/^(REQUIRES|FUNCTION DETAILS|RELATED CAPABILITIES)/.test(title)));
      }
    }
    function refresh(){state.refreshes++;decorate();renderDetail();}
    // Observe only native replacement roots; overlay writes cannot trigger loops.
    new MutationObserver(decorate).observe($("capability-tree"),{childList:true});
    new MutationObserver(renderDetail).observe($("detail-content"),{childList:true});
    filter.addEventListener("change",()=>{state.filter=filter.value;decorate();});
    document.addEventListener("click",event=>{
      const tab=event.target.closest("[data-report-tab]");if(tab){state.tab=tab.dataset.reportTab;renderDetail();}
      const target=event.target.closest("[data-report-inspect]");if(target)view.inspect(target.dataset.reportInspect);
    });
    refresh();
    return {ready:true,inspect:id=>view.inspect(id),getState:()=>({...state,activeId:view.activeId(),nodes:mapped.size}),refresh};
  }
  return {replayText,moduleReplayText,performanceText,performanceLabels,performanceAcceptance,performanceClaimsBlock,performanceCommandsBlock,claimReasons,benchmarkLanguages,claimReasonText,claimSourceText,claimResultText,modulePerformanceText,codeSize,nodeSize,statuses,evidenceLabels,lines,sourceAccess,overlapText,consultedBlock,structureIndexText,structureIndexNote,scopeClassLabels,scopeDriftText,scopeDriftNote,summaryNotes,reduction,nodeRecord,evidenceFor,evidenceDisplay,unattributedFailures,repairHistory,behaviorHeadline,mount,scopeAsideText,scopeAsideBlock,notCriterion,
    productHeadline,productCommandsTable,productToleranceTable,productToleranceText,productVisualTable,productVisualText,productAcceptanceText,productJitterTable,productDifferenceTable,productSizeText,productUnitsTable,productLeftOut,productBlock,productModes,productStatuses,productResults,productStates,productTiers};
});
