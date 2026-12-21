// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

"use strict";
// What the report page says of a product job (report.product, from report_site._product): one sentence, the
// declared commands (every one decides: probe, full and hidden), in tolerance mode what a pass within tolerance
// was held to, in visual mode what a pass within the bounds used of them, what the job counted of each side's
// differences, the code size with the units (and no size target), and what is not held.
const assert=require("node:assert/strict");
const {test}=require("node:test");
const report=require("../src/nanolize/assets/report.js");
const tree=require("../src/nanolize/assets/function-tree.js");

const make=(tag,text,className)=>({tag,text:text??null,className:className??null,children:[],dataset:{},append(...nodes){this.children.push(...nodes);}});
const command=(id,status,fields={})=>({id,tier:"full",status,bytes_equal:status==="identical",frames:96,audio_units:173,seconds:41.25,picture:"384x192",outputs:1,...fields});
const exact=()=>({summary:{mode:"product",status:"succeeded",commands:2,units:2},product:{kind:"video",match:"exact",
  commands:[command("film","identical"),command("film-small","identical",{tier:"probe",frames:24,audio_units:44,seconds:3,picture:"64x32"})],
  original_jitter:null,candidate_difference:null,tolerance:null,
  units:[{id:"unit-scene-a",original_tokens:1200,tokens:800,state:"reduced",reverted_files:0},{id:"unit-driver",original_tokens:300,tokens:300,state:"unchanged",reverted_files:0}],
  size:{original_tokens:20000,need_tokens:9000,delivered_tokens:6000},
  not_held:["Only the declared commands are held.","Other kinds of node are not held."],left_out:{files:12,by_directory:{tools:5,backend:7}}}});
const tolerance=()=>{
  const made=exact();
  made.product.match="tolerance";
  made.product.commands=[command("film","within_tolerance",{bytes_equal:false}),command("trailer","identical")];
  made.product.original_jitter={renders:3,frames:96,frames_differing:4,largest_block_mean:0.8,largest_pixel_step:3,audio_units_differing:0};
  made.product.candidate_difference={commands:1,frames:96,frames_differing:4,largest_mean:0.6,largest_step:2};
  // What the pass within tolerance was held to: the two figures of each measure (the delivery's ``tolerance``).
  made.product.tolerance={factor:1.5,commands:1,original:{mean:0.31,step:2,rms:0.004,peak:0.02},candidate:{mean:0.44,step:5,rms:0.003,peak:0.02}};
  return made;
};
// A report of visual mode whose first command passed within the bounds (report.product.visual, from
// report_site._visual): each figure comes with what it is in words, and the page has none of its own for one.
const visual=()=>{
  const made=exact();
  made.product.match="visual";
  made.product.acceptance={asked:"visual",mode:"visual",bounds:1,at:"pictures",why:null,said:null};
  made.product.commands=[command("film","within_bounds",{bytes_equal:false}),command("trailer","identical")];
  made.product.visual={bounds:1,commands:1,share:0.4,worst:"mean_block",figures:{
    largest_block:{what:"the words of the largest block",reading:3,bound:12,share:0.25},
    mean_block:{what:"the words of the mean block",reading:0.8,bound:2,share:0.4},
    far_pixels:{what:"the words of the far pixels",reading:0,bound:1.5,share:0}}};
  return made;
};
// A command the job drew at its freeze: its row says how the comparison ended and nothing of what was rendered.
const hidden=(id,status,fields={})=>({id,tier:"hidden",status,bytes_equal:status==="identical",seconds:12.5,frames:null,audio_units:null,picture:null,outputs:null,...fields});
const cells=table=>table.children[1].children.map(row=>row.children.map(cell=>cell.text));
const columns=table=>table.children[0].children[0].children.map(cell=>cell.text);

test("a product report opens with one sentence that says the mode and the status, and counts every declared command",()=>{
  // Every declared command is counted, whatever its tier: the probe as the full one.
  assert.equal(report.productHeadline(exact()),"Exact mode, succeeded: 2 of 2 commands rendered identical to the original's.");
  // The hidden commands are counted with them, and the sentence says how many hidden values the job was held to.
  const drawn=exact();drawn.product.commands.push(hidden("hidden-1","identical"));
  assert.equal(report.productHeadline(drawn),"Exact mode, succeeded: 3 of 3 commands (1 at a hidden value no author saw) rendered identical to the original's.");
  // The number is the one the delivery states (of the sealed contract), and none drawn of a job's space is said too.
  const stated=exact();stated.product.commands.push(hidden("hidden-1","identical"),hidden("hidden-2","identical"));stated.product.hidden_values=2;
  assert.equal(report.productHeadline(stated),"Exact mode, succeeded: 4 of 4 commands (2 at hidden values no author saw) rendered identical to the original's.");
  const none=exact();none.product.hidden_values=0;
  assert.equal(report.productHeadline(none),"Exact mode, succeeded: 2 of 2 commands (held to no hidden value) rendered identical to the original's.");
  // A job without a space says nothing of hidden values; a count that is none is not read, and the rows say it.
  for(const value of [null,undefined,"2",-1,1.5,[2],{n:2}]) {
    const plain=exact();plain.product.hidden_values=value;
    assert.equal(report.productHeadline(plain),"Exact mode, succeeded: 2 of 2 commands rendered identical to the original's.",String(value));
    const rows=exact();rows.product.commands.push(hidden("hidden-1","identical"));rows.product.hidden_values=value;
    assert.equal(report.productHeadline(rows),report.productHeadline(drawn),String(value));
  }
  // What the other commands ended as follows, by result: a probe or a hidden command that differs is said like a full one.
  const failed=exact();
  failed.summary.status="delivered_with_failures";
  failed.product.commands=[command("a","identical"),command("b","different"),command("c","not_built"),command("d","failed"),command("e","not_compared"),
    command("quick","different",{tier:"probe"}),hidden("hidden-1","different"),hidden("hidden-2","not_compared")];
  assert.equal(report.productHeadline(failed),
    "Exact mode, delivered with failures: 1 of 8 commands (2 at hidden values no author saw) rendered identical to the original's; 3 different, 1 not built, 1 failed, 2 not compared.");
  // In exact mode a render within tolerance is no pass: it is counted among the others, and no figure of a tolerance is said.
  const mixed=exact();
  mixed.summary.status="completed_with_gaps";
  mixed.product.commands=[command("a","identical"),command("b","within_tolerance")];
  mixed.product.tolerance=tolerance().product.tolerance;
  assert.equal(report.productHeadline(mixed),"Exact mode, completed with gaps: 1 of 2 commands rendered identical to the original's; 1 within tolerance.");
  // One sentence, whatever it says; a record without a mode or a status says that it has none.
  for(const made of [exact(),drawn,tolerance(),failed,mixed]){const text=report.productHeadline(made);assert.equal(text.indexOf(". "),-1,text);assert.ok(text.endsWith("."),text);}
  assert.equal(report.productHeadline({product:{commands:[]}}),"Mode not recorded, status not recorded: 0 of 0 commands rendered identical to the original's.");
  assert.equal(report.productHeadline({summary:{status:"/srv/private"},product:{match:"/srv/private",commands:[]}}),
    "Mode not recorded, status not recorded: 0 of 0 commands rendered identical to the original's.");
});

test("the first sentence of a pass within tolerance gives both figures of each measure that differs and how many times were allowed",()=>{
  const first="Tolerance mode, succeeded: 2 of 2 commands rendered identical to the original's or within 1.5 times the original's own differences (1 identical, 1 within tolerance): ";
  const picturePair="in the picture the original's own renders differ by at most 0.31, the delivered code's from the original by at most 0.44 (the mean difference of a 16 by 16 block of a frame, in levels of 256)";
  const soundPair="in the sound the original's own renders differ by at most 0.004, the delivered code's from the original by at most 0.003 (the root mean square of the difference over a stretch of sound, of full scale)";
  // The picture and the sound both differ: the pair of each (what the original's own renders differ by at most,
  // and the delivered code's), each said to be the picture's or the sound's.
  assert.equal(report.productHeadline(tolerance()),first+picturePair+"; "+soundPair+".");
  // A film whose frames are the same in every render and whose sound is not (the figures of a real run): the two
  // zeros of the picture say nothing of where the renders differ, so the sentence gives the sound's pair alone.
  const heard=tolerance();heard.product.tolerance={factor:1.5,commands:1,original:{mean:0,step:0,rms:0.17869419730863004,peak:0.7684866014759543},
    candidate:{mean:0,step:0,rms:0.15970709127374552,peak:0.7365032201306716}};
  assert.equal(report.productHeadline(heard),first+"in the sound the original's own renders differ by at most 0.179, the delivered code's from the original by at most 0.16 "
    +"(the root mean square of the difference over a stretch of sound, of full scale).");
  assert.doesNotMatch(report.productHeadline(heard),/at most 0,|picture|of a frame/);
  // The other way round, the picture's pair alone; a measure differs when either side's figure is above zero.
  const seen=tolerance();seen.product.tolerance={factor:1.5,commands:1,original:{mean:0.31,rms:0},candidate:{mean:0.44,rms:0}};
  assert.equal(report.productHeadline(seen),first+picturePair+".");
  const late=tolerance();late.product.tolerance={factor:1.5,commands:1,original:{mean:0,rms:0},candidate:{mean:0,rms:0.003}};
  assert.match(report.productHeadline(late),/: in the sound the original's own renders differ by at most 0, the delivered code's from the original by at most 0\.003 \(the root/);
  // Where no measure differs the first that both sides have is said, as it is on record.
  const still=tolerance();still.product.tolerance={factor:1.5,commands:1,original:{mean:0,rms:0},candidate:{mean:0,rms:0}};
  assert.match(report.productHeadline(still),/: in the picture the original's own renders differ by at most 0, the delivered code's from the original by at most 0 \(the mean[^;]*\.$/);
  // A measure that differs on the one side that has it is said before one whose two figures are zero.
  const partial=tolerance();partial.product.tolerance={factor:1.5,commands:1,original:{mean:0,rms:0.2},candidate:{mean:0}};
  assert.match(report.productHeadline(partial),/: in the sound the original's own renders differ by at most 0\.2, what the delivered code's differ from the original by is not on record \(the root[^;]*\.$/);
  // The factor is the record's, not a number of the page.
  const wider=tolerance();wider.product.tolerance.factor=2;
  assert.match(report.productHeadline(wider),/or within 2 times the original's own differences \(1 identical, 1 within tolerance\): /);
  // A film whose picture was not measured (sound alone): the pair of the sound's measure.
  const sound=tolerance();sound.product.tolerance={factor:1.5,commands:1,original:{rms:0.004,peak:0.02},candidate:{rms:0.003,peak:0.02}};
  assert.equal(report.productHeadline(sound),first+soundPair+".");
  // The two figures are of ONE measure: where only one side has the picture's and both have the sound's, the sound's pair is given.
  const lopsided=tolerance();lopsided.product.tolerance={factor:1.5,commands:1,original:{mean:0.31,rms:0.004},candidate:{rms:0.003,step:5}};
  assert.match(report.productHeadline(lopsided),/differ by at most 0\.004, the delivered code's from the original by at most 0\.003 \(the root mean square/);
  assert.doesNotMatch(report.productHeadline(lopsided),/0\.31|at most 5\b/);
  // A figure that is not on record is said to be not on record, on either side, and never left out.
  const half=tolerance();half.product.tolerance={factor:1.5,commands:1,original:{mean:0.31},candidate:{step:5}};
  assert.equal(report.productHeadline(half),
    first+"in the picture the original's own renders differ by at most 0.31, what the delivered code's differ from the original by is not on record (the mean difference of a 16 by 16 block of a frame, in levels of 256).");
  const other=tolerance();other.product.tolerance={factor:1.5,commands:1,original:{},candidate:{mean:0.44}};
  assert.match(report.productHeadline(other),/: in the picture what the original's own renders differ by is not on record, the delivered code's from the original by at most 0\.44 \(the mean/);
  for(const none of [null,undefined,{},{factor:1.5,commands:1},{factor:1.5,original:{step:2,peak:1},candidate:{step:5}},{factor:1.5,original:{mean:"0.31"},candidate:{mean:null}},"0.31",[0.31,0.44]]) {
    const bare=tolerance();bare.product.tolerance=none;
    assert.match(report.productHeadline(bare),/\(1 identical, 1 within tolerance\): the largest difference among the original's own renders and the delivered code's largest difference from the original are not on record\.$/,JSON.stringify(none));
  }
  // So is the multiple that was allowed.
  for(const factor of [undefined,null,0,-1.5,"1.5",Infinity]) {
    const unsaid=tolerance();unsaid.product.tolerance.factor=factor;
    assert.match(report.productHeadline(unsaid),/or within tolerance, a multiple of the original's own differences that is not on record \(1 identical, 1 within tolerance\): in the picture the original's own renders differ by at most 0\.31, /,String(factor));
  }
  // Tolerance mode where every declared command is identical: every render is identical, and no tolerance was used.
  const equal=tolerance();equal.product.commands=[command("film","identical"),command("trailer","identical",{tier:"probe"}),hidden("hidden-1","identical")];
  assert.equal(report.productHeadline(equal),
    "Tolerance mode, succeeded: 3 of 3 commands (1 at a hidden value no author saw) rendered identical to the original's: every render is identical, and no tolerance was used.");
  // (Whatever a record holds beside such renders: no figure of a tolerance is given where none was used.)
  assert.doesNotMatch(report.productHeadline(equal),/0\.31|0\.44|1\.5 times|within/);
  // An exact pass and a pass in tolerance mode are never worded as each other: of the same commands, three sentences.
  const same=[command("film","identical"),command("trailer","identical")];
  const sentence=(match,commands)=>report.productHeadline({summary:{status:"succeeded"},product:{match,commands,tolerance:tolerance().product.tolerance}});
  const said=[sentence("exact",same),sentence("tolerance",same),sentence("tolerance",[command("film","within_tolerance"),command("trailer","identical")])];
  assert.equal(new Set(said).size,3);
  assert.deepEqual(said.map(text=>[/^Exact mode/.test(text),/no tolerance was used/.test(text),/times the original's own differences/.test(text)]),
    [[true,false,false],[false,true,false],[false,false,true]]);
  // A delivery that did not pass says the figures of the renders that are within tolerance, then what the others ended as.
  const partly=tolerance();partly.summary.status="delivered_with_failures";
  partly.product.commands=[command("film","within_tolerance"),command("quick","different",{tier:"probe"}),hidden("hidden-1","not_compared")];
  assert.equal(report.productHeadline(partly),
    "Tolerance mode, delivered with failures: 1 of 3 commands (1 at a hidden value no author saw) rendered identical to the original's or within 1.5 times the original's own differences (0 identical, 1 within tolerance): "
    +picturePair+"; "+soundPair+"; 1 different, 1 not compared.");
  // In tolerance mode a delivery none of whose renders is within tolerance names no tolerance, and claims no equal product.
  const off=tolerance();off.summary.status="delivered_with_failures";off.product.commands=[command("film","identical"),command("quick","different",{tier:"probe"})];
  assert.equal(report.productHeadline(off),"Tolerance mode, delivered with failures: 1 of 2 commands rendered identical to the original's; 1 different.");
  for(const made of [tolerance(),sound,half,equal,partly,off]){const text=report.productHeadline(made);assert.equal(text.indexOf(". "),-1,text);assert.ok(text.endsWith("."),text);}
});

test("the first sentence of a pass within the bounds says the version of the bounds and the largest share of a bound that was used",()=>{
  // Before: the page knew two modes and no render within the bounds, so a visual report opened with "Mode not recorded".
  assert.deepEqual([report.productModes.visual,report.productResults.within_bounds],["Visual mode","within the bounds"]);
  const first="Visual mode, succeeded: 2 of 2 commands rendered identical to the original's or within the bounds of version 1 (1 identical, 1 within the bounds): ";
  const used="the largest share of a bound that was used is 40% (the words of the mean block: 0.8, at most 2 allowed)";
  assert.equal(report.productHeadline(visual()),first+used+".");
  // The figure is the one the record names; where it names none, or one it does not hold, the one with the largest share.
  const named=visual();named.product.visual.worst="largest_block";
  assert.equal(report.productHeadline(named),first+"the largest share of a bound that was used is 25% (the words of the largest block: 3, at most 12 allowed).");
  for(const worst of [null,undefined,"sharpness",7,["mean_block"]]) {
    const unnamed=visual();unnamed.product.visual.worst=worst;
    assert.equal(report.productHeadline(unnamed),first+used+".",String(worst));
  }
  // What a figure is comes with the data: the page has no words of its own for one, and says one without words by its name.
  const wordless=visual();delete wordless.product.visual.figures.mean_block.what;
  assert.equal(report.productHeadline(wordless),first+"the largest share of a bound that was used is 40% (mean block: 0.8, at most 2 allowed).");
  const source=require("node:fs").readFileSync(require.resolve("../src/nanolize/assets/report.js"),"utf8");
  assert.doesNotMatch(source,/16 by 16 block of a picture|picture's pixels|from one picture to the next/);
  // The version of the bounds is the record's; one that is not on record is said to be not on record.
  const later=visual();later.product.visual.bounds=3;
  assert.match(report.productHeadline(later),/or within the bounds of version 3 \(1 identical, 1 within the bounds\): /);
  for(const bounds of [null,undefined,0,-1,1.5,"1",true]) {
    const unsaid=visual();unsaid.product.visual.bounds=bounds;
    assert.match(report.productHeadline(unsaid),/or within the bounds, of a version that is not on record \(1 identical, 1 within the bounds\): the largest share of a bound that was used is 40% /,String(bounds));
  }
  // A figure is three numbers: where the record holds none, the sentence says that the figures are not on record.
  for(const none of [null,undefined,{},{bounds:1,commands:1},{bounds:1,figures:{}},{bounds:1,figures:{mean_block:{what:"x",reading:0.8,bound:2}}},
    {bounds:1,figures:{mean_block:{what:"x",reading:"0.8",bound:2,share:0.4}}},{bounds:1,figures:[{reading:0.8,bound:2,share:0.4}]},"0.4",[0.4]]) {
    const bare=visual();bare.product.visual=none;
    assert.match(report.productHeadline(bare),/\(1 identical, 1 within the bounds\): the figures of that difference are not on record\.$/,JSON.stringify(none));
  }
  // Visual mode where every declared command is identical: every render is identical, and no bound was used.
  const equal=visual();equal.product.commands=[command("film","identical"),command("trailer","identical",{tier:"probe"}),hidden("hidden-1","identical")];
  assert.equal(report.productHeadline(equal),
    "Visual mode, succeeded: 3 of 3 commands (1 at a hidden value no author saw) rendered identical to the original's: every render is identical, and no bound was used.");
  assert.doesNotMatch(report.productHeadline(equal),/40%|0\.8|version 1|within|tolerance/);
  // The modes are never worded as each other: of the same commands, a sentence of each.
  const same=[command("film","identical"),command("trailer","identical")];
  const sentence=(match,commands)=>report.productHeadline({summary:{status:"succeeded"},product:{match,commands,tolerance:tolerance().product.tolerance,visual:visual().product.visual}});
  const said=[sentence("exact",same),sentence("tolerance",same),sentence("visual",same),sentence("visual",[command("film","within_bounds"),command("trailer","identical")])];
  assert.equal(new Set(said).size,4);
  assert.deepEqual(said.map(text=>[/^Exact mode/.test(text),/no tolerance was used/.test(text),/no bound was used/.test(text),/within the bounds of version 1/.test(text)]),
    [[true,false,false,false],[false,true,false,false],[false,false,true,false],[false,false,false,true]]);
  // A render within the bounds passes in visual mode alone: in another mode it is counted among the others, and no
  // figure of a bound is said, whatever the record holds.
  const exactly=exact();exactly.summary.status="completed_with_gaps";
  exactly.product.commands=[command("a","identical"),command("b","within_bounds")];exactly.product.visual=visual().product.visual;
  assert.equal(report.productHeadline(exactly),"Exact mode, completed with gaps: 1 of 2 commands rendered identical to the original's; 1 within the bounds.");
  const tolerated=tolerance();tolerated.summary.status="completed_with_gaps";
  tolerated.product.commands=[command("film","within_tolerance"),command("b","within_bounds")];tolerated.product.visual=visual().product.visual;
  assert.match(report.productHeadline(tolerated),/^Tolerance mode, completed with gaps: 1 of 2 commands rendered identical to the original's or within 1\.5 times the original's own differences \(0 identical, 1 within tolerance\): .*; 1 within the bounds\.$/);
  assert.doesNotMatch(report.productHeadline(tolerated),/40%|version 1|share of a bound/);
  // And a render within tolerance does not pass in visual mode: it is counted among the others, and no figure of a tolerance is said.
  const mixed=visual();mixed.summary.status="completed_with_gaps";
  mixed.product.commands=[command("film","within_bounds"),command("b","within_tolerance")];mixed.product.tolerance=tolerance().product.tolerance;
  assert.equal(report.productHeadline(mixed),
    "Visual mode, completed with gaps: 1 of 2 commands rendered identical to the original's or within the bounds of version 1 (0 identical, 1 within the bounds): "+used+"; 1 within tolerance.");
  // A delivery that did not pass says what the bounds were used by, then what the others ended as; one none of whose
  // renders is within the bounds names no bound.
  const partly=visual();partly.summary.status="delivered_with_failures";
  partly.product.commands=[command("film","within_bounds"),command("quick","different",{tier:"probe"}),hidden("hidden-1","not_compared")];
  assert.equal(report.productHeadline(partly),
    "Visual mode, delivered with failures: 1 of 3 commands (1 at a hidden value no author saw) rendered identical to the original's or within the bounds of version 1 (0 identical, 1 within the bounds): "
    +used+"; 1 different, 1 not compared.");
  const off=visual();off.summary.status="delivered_with_failures";off.product.commands=[command("film","identical"),command("quick","different",{tier:"probe"})];
  assert.equal(report.productHeadline(off),"Visual mode, delivered with failures: 1 of 2 commands rendered identical to the original's; 1 different.");
  for(const made of [visual(),named,wordless,equal,mixed,partly,off]){const text=report.productHeadline(made);assert.equal(text.indexOf(". "),-1,text);assert.ok(text.endsWith("."),text);}
});

test("the table of commands shows each declared command, and a dash for what the delivery does not hold",()=>{
  const table=report.productCommandsTable(make,tolerance().product);
  assert.deepEqual([table.tag,table.id,table.className],["table","report-product-commands","effort-table product-table"]);
  assert.deepEqual(columns(table),["Command","Tier","Picture","Frames","Audio units","Result","File bytes","Seconds","Output files"]);
  assert.deepEqual(cells(table),[["film","full","384x192","96","173","within tolerance","not equal","41.3","1"],
    ["trailer","full","384x192","96","173","identical","equal","41.3","1"]]);
  assert.deepEqual(table.children[1].children.map(row=>row.dataset.productCommand),["film","trailer"]);
  // Every result has its words.
  for(const [status,words] of [["different","different"],["not_built","not built"],["failed","failed"],["not_compared","not compared"]])
    assert.equal(cells(report.productCommandsTable(make,{commands:[command("a",status)]}))[0][5],words);
  // A null number is a dash, never zero; so is a value that is none of the report's words, and a zero is a zero.
  const empty={id:"film",tier:"full",status:"not_compared",bytes_equal:null,frames:null,audio_units:null,seconds:null,picture:null,outputs:null};
  assert.deepEqual(cells(report.productCommandsTable(make,{commands:[empty]})),[["film","full","—","—","—","not compared","—","—","—"]]);
  assert.deepEqual(cells(report.productCommandsTable(make,{commands:[{id:"film"}]})),[["film","—","—","—","—","—","—","—","—"]]);
  assert.deepEqual(cells(report.productCommandsTable(make,{commands:[{...empty,tier:"/srv/x",status:"<b>",picture:"/srv/out.mp4",frames:"96",seconds:"41",bytes_equal:"yes"}]})),
    [["film","—","—","—","—","—","—","—","—"]]);
  assert.deepEqual(cells(report.productCommandsTable(make,{commands:[{...empty,frames:0,audio_units:0,seconds:0,outputs:0}]}))[0].slice(3),["0","0","not compared","—","0","0"]);
  // A hidden command says its id, its tier, how its comparison ended and whether the bytes were equal; its picture,
  // frames, audio units, seconds and output files are a dash, whatever a row holds (each can give its value away).
  assert.deepEqual(cells(report.productCommandsTable(make,{commands:[hidden("hidden-1","identical"),hidden("hidden-2","different")]})),
    [["hidden-1","hidden","—","—","—","identical","equal","—","—"],["hidden-2","hidden","—","—","—","different","not equal","—","—"]]);
  assert.deepEqual(cells(report.productCommandsTable(make,{commands:[hidden("hidden-1","identical",{frames:96,audio_units:173,picture:"384x192",outputs:2,seconds:41.2})]})),
    [["hidden-1","hidden","—","—","—","identical","equal","—","—"]]);
  // So does a row whose tier the page does not know (it may be a hidden command's): no picture, no count, no seconds.
  for(const tier of [undefined,null,"segment","Hidden",7])
    assert.deepEqual(cells(report.productCommandsTable(make,{commands:[{id:"hidden-1",tier,status:"identical",bytes_equal:true,seconds:12.5,frames:96,audio_units:173,picture:"384x192",outputs:2}]})),
      [["hidden-1","—","—","—","—","identical","equal","—","—"]],String(tier));
  assert.deepEqual(report.productTiers,{full:"full",probe:"probe",hidden:"hidden"});
  // A row that names no command is no row; a record without commands is an empty table.
  assert.deepEqual(cells(report.productCommandsTable(make,{commands:[null,"film",{status:"identical"},{id:""}]})),[]);
  assert.deepEqual(cells(report.productCommandsTable(make,undefined)),[]);
});

test("what a pass within tolerance was held to is a table of both sides' figures, one measure a row",()=>{
  const table=report.productToleranceTable(make,tolerance().product);
  assert.equal(table.id,"report-product-tolerance");
  assert.deepEqual(columns(table),["Measure","Largest among the original's own renders","Largest of the delivered code from its nearest original render"]);
  assert.deepEqual(cells(table),[["The mean difference of a 16 by 16 block of a frame, in levels of 256","0.31","0.44"],
    ["The largest step of one pixel, in levels of 256","2","5"],
    ["The root mean square of the difference over a stretch of sound, of full scale","0.004","0.003"],
    ["The peak of the difference over a stretch of sound, of full scale","0.02","0.02"]]);
  assert.equal(report.productToleranceText(tolerance().product),
    "A render passes within tolerance when it is no farther from the nearest render of the original than 1.5 times what the original's own renders differ by; "
    +"1 command passed within it. Each row is one measure, with both sides' largest figure. A dash is a figure that is not on record.");
  // A measure the comparison did not hold has no row; one that a single side has is a dash on the other, never zero.
  // A small figure is not rounded away, and a long one is said in three digits.
  const within=[command("film","within_tolerance")];
  const partly={match:"tolerance",commands:within,tolerance:{factor:1.5,commands:2,original:{mean:0.3149,rms:0.00004},candidate:{mean:0,step:5}}};
  assert.deepEqual(cells(report.productToleranceTable(make,partly)).map(row=>row.slice(1)),[["0.315","0"],["—","5"],["0.00004","—"]]);
  assert.match(report.productToleranceText(partly),/; 2 commands passed within it\./);
  // Only the four measures are rows, and only numbers are figures: nothing else of the record is shown.
  const odd={match:"tolerance",commands:within,tolerance:{factor:"1.5",commands:"2",digest:"ab".repeat(32),original:{mean:"/srv/private",largest_block_mean:0.8,"/srv/x":1,peak:-1},
    candidate:{mean:{path:"/srv/private"},argv:["PRIVATE_ARGV"],peak:Infinity,step:3},"/srv/private":{mean:1}}};
  assert.deepEqual(cells(report.productToleranceTable(make,odd)),[["The largest step of one pixel, in levels of 256","—","3"]]);
  assert.equal(report.productToleranceText(odd),"A render passes within tolerance when it is no farther from the nearest render of the original than a multiple that is not on record of "
    +"what the original's own renders differ by. Each row is one measure, with both sides' largest figure. A dash is a figure that is not on record.");
  // No record, a record of another shape or one without a figure: no table.
  for(const bare of [{match:"tolerance",commands:within},{match:"tolerance",commands:within,tolerance:null},
    {match:"tolerance",commands:within,tolerance:{factor:1.5,commands:1,original:{},candidate:{}}},
    {match:"tolerance",commands:within,tolerance:[{mean:1}]},{match:"tolerance",commands:within,tolerance:"0.31"},exact().product,undefined])
    assert.equal(report.productToleranceTable(make,bare),null);
  // Nor in exact mode, nor beside renders none of which is within tolerance, whatever the record holds: no tolerance was used.
  const held=tolerance().product.tolerance;
  for(const unused of [{match:"exact",commands:within,tolerance:held},{match:"tolerance",commands:[command("film","identical")],tolerance:held},
    {match:"tolerance",commands:[command("film","different")],tolerance:held},{match:"tolerance",commands:[],tolerance:held},{match:"tolerance",tolerance:held}])
    assert.equal(report.productToleranceTable(make,unused),null);
  assert.notEqual(report.productToleranceTable(make,{match:"tolerance",commands:within,tolerance:held}),null);
});

test("what a pass within the bounds used of them is a table of the figures, one figure a row",()=>{
  const table=report.productVisualTable(make,visual().product);
  assert.equal(table.id,"report-product-visual");
  assert.deepEqual(columns(table),["Figure","Reading","Bound","Share of the bound used"]);
  // The rows are the record's figures in its order, each under the words the record brings for it.
  assert.deepEqual(cells(table),[["The words of the largest block","3","12","25%"],["The words of the mean block","0.8","2","40%"],["The words of the far pixels","0","1.5","0%"]]);
  assert.equal(report.productVisualText(visual().product),
    "A render passes within the bounds when every picture its encoder reads lies within fixed bounds of the original's picture (bounds of version 1); "
    +"1 command passed within them. Each row is one figure of those pictures, with the reading that used the largest share of its bound.");
  // A figure that is not three numbers has no row, and a name that is no field's name names none; a figure without
  // words is said by its name. A long number is said in three digits, and a small one is not rounded away.
  const within=[command("film","within_bounds")];
  const partly={match:"visual",commands:within,visual:{bounds:2,commands:2,figures:{largest_block:{what:"a block",reading:3.14159,bound:12,share:0.26179},
    mean_block:{what:"b",reading:0.8,bound:2},mean_pixel:{what:"c",reading:"0.5",bound:2,share:0.25},"/srv/x":{what:"d",reading:1,bound:2,share:0.5},
    "Far Pixels":{what:"e",reading:1,bound:2,share:0.5},flicker:{reading:0.00004,bound:8,share:0.125},far_pixels:{what:"f",reading:1,bound:-2,share:Infinity}}}};
  assert.deepEqual(cells(report.productVisualTable(make,partly)),[["A block","3.14","12","26.2%"],["Flicker","0.00004","8","12.5%"]]);
  assert.match(report.productVisualText(partly),/\(bounds of version 2\); 2 commands passed within them\./);
  // Only the figures are rows, and only numbers are shown: nothing else of the record is.
  const odd={match:"visual",commands:within,visual:{bounds:"1",commands:"2",digest:"ab".repeat(32),reference:"/srv/private",argv:["PRIVATE_ARGV"],
    figures:{mean_block:{what:"the words",reading:0.8,bound:2,share:0.4,sha256:"ab".repeat(32),path:"/srv/private/frames/7.png",frame:7}}}};
  const shown=report.productVisualTable(make,odd);
  assert.deepEqual(cells(shown),[["The words","0.8","2","40%"]]);
  assert.doesNotMatch(JSON.stringify(shown),/srv|abab|PRIVATE|frames/);
  assert.equal(report.productVisualText(odd),"A render passes within the bounds when every picture its encoder reads lies within fixed bounds of the original's picture "
    +"(the version of the bounds is not on record). Each row is one figure of those pictures, with the reading that used the largest share of its bound.");
  // No record, a record of another shape or one without a figure: no table.
  for(const bare of [{match:"visual",commands:within},{match:"visual",commands:within,visual:null},{match:"visual",commands:within,visual:{bounds:1,commands:1,figures:{}}},
    {match:"visual",commands:within,visual:{bounds:1,commands:1}},{match:"visual",commands:within,visual:[{mean_block:{reading:1,bound:2,share:0.5}}]},
    {match:"visual",commands:within,visual:"0.4"},exact().product,tolerance().product,undefined])
    assert.equal(report.productVisualTable(make,bare),null);
  // Nor in another mode, nor beside renders none of which is within the bounds, whatever the record holds: no bound was used.
  const record=visual().product.visual;
  for(const unused of [{match:"exact",commands:within,visual:record},{match:"tolerance",commands:within,visual:record},
    {match:"visual",commands:[command("film","identical")],visual:record},{match:"visual",commands:[command("film","within_tolerance")],visual:record},
    {match:"visual",commands:[command("film","different")],visual:record},{match:"visual",commands:[],visual:record},{match:"visual",visual:record}])
    assert.equal(report.productVisualTable(make,unused),null);
  assert.notEqual(report.productVisualTable(make,{match:"visual",commands:within,visual:record}),null);
});

test("the block of a visual report says what a pass within the bounds used after the commands, and why a visual acceptance that was asked is not used under the sentence",()=>{
  const block=report.productBlock(make,visual());
  assert.equal(block.dataset.productMatch,"visual");
  assert.deepEqual(block.children.map(node=>node.id ?? node.tag).slice(0,7),["report-product-headline","h3","report-product-commands","h3","p","report-product-visual","h3"]);
  assert.deepEqual(block.children.filter(node=>node.tag==="h3").map(node=>node.text),["Declared commands","Visual mode · what a pass within the bounds used of them","Code size","Not held"]);
  assert.equal(block.children[0].text,report.productHeadline(visual()));
  assert.equal(block.children[4].text,report.productVisualText(visual().product));
  // What the job counted of the delivered code's differences is of the film itself: other measures than the bounds' figures.
  const counted=visual();counted.product.candidate_difference={commands:1,frames:96,frames_differing:4};
  const wide=report.productBlock(make,counted);
  assert.deepEqual(wide.children.map(node=>node.id ?? node.tag).slice(5,10),["report-product-visual","h3","p","report-product-difference","h3"]);
  assert.equal(wide.children[7].text,"Counts and largest values as the job recorded them of the film itself. They are other measures than the figures of the bounds above, "
    +"which are of the pictures the encoder reads.");
  // A pass within the bounds whose figures are not on record says so, and makes no table of them.
  const silent=visual();silent.product.visual=null;
  assert.deepEqual(report.productBlock(make,silent).children.slice(3,6).map(node=>[node.tag,node.text,node.className]),
    [["h3","Visual mode · what a pass within the bounds used of them",null],
     ["p","A render passed within the bounds, and the figures of it are not on record.","report-empty"],["h3","Code size",null]]);
  // Visual mode where no render is within the bounds: no bound was used, and no figure of one is shown.
  const equal=visual();equal.product.commands=[command("film","identical"),command("trailer","identical")];
  const unused=report.productBlock(make,equal);
  assert.deepEqual(unused.children.slice(3,5).map(node=>[node.tag,node.text,node.className]),
    [["h3","Visual mode · what a pass within the bounds used of them",null],["p","No render passed within the bounds: no bound was used.","report-empty"]]);
  assert.match(unused.children[0].text,/every render is identical, and no bound was used\.$/);
  // Another mode has no such heading and no such table, whatever its record holds.
  for(const other of [exact(),tolerance()]) {
    other.product.visual=visual().product.visual;
    const drawn=report.productBlock(make,other);
    assert.doesNotMatch(JSON.stringify(drawn.children.map(node=>[node.id,node.text])),/report-product-visual|within the bounds|Visual mode/);
  }
  // Where a visual acceptance was asked and is not used, one line under the sentence says why, in the words the
  // report's data brings (report_site makes them of the record): the page has none of its own for a reason.
  const asked=exact();asked.product.acceptance={asked:"visual",mode:"exact",bounds:null,at:null,why:"no_pictures",said:"the data's words of why it is not used"};
  const told=report.productBlock(make,asked);
  assert.deepEqual(told.children.slice(0,3).map(node=>[node.tag,node.id ?? node.text,node.className]),
    [["p","report-product-headline","report-product-headline"],["p","report-product-acceptance","report-product-acceptance"],["h3","Declared commands",null]]);
  assert.equal(told.children[1].text,"The data's words of why it is not used.");
  assert.equal(report.productAcceptanceText(asked.product),"The data's words of why it is not used.");
  const source=require("node:fs").readFileSync(require.resolve("../src/nanolize/assets/report.js"),"utf8");
  assert.doesNotMatch(source,/was asked and is not used|no_pictures|no_encoder_command|encoder_not_repeatable|no_trace/);
  // No line where the mode is the one that was asked, or the report has no such record or no such words.
  for(const accepted of [undefined,null,{asked:"exact",mode:"exact",bounds:null,at:null,why:null,said:null},visual().product.acceptance,
    {asked:"visual",mode:"exact",why:"no_pictures"},{said:""},{said:7},{said:["words"]},"words",["words"]]) {
    const plain=exact();plain.product.acceptance=accepted;
    assert.equal(report.productAcceptanceText(plain.product),"",JSON.stringify(accepted));
    assert.deepEqual(report.productBlock(make,plain).children.slice(0,2).map(node=>node.id ?? node.text),["report-product-headline","Declared commands"],JSON.stringify(accepted));
  }
  assert.equal(report.productAcceptanceText(undefined),"");
});

test("what the job counted of each side's differences stands apart: the two are other measures and no pair",()=>{
  // The original's own renders, in tolerance mode: one row for each name the job measured, by name, in the name's own words.
  const own=report.productJitterTable(make,tolerance().product);
  assert.equal(own.id,"report-product-jitter");
  assert.deepEqual(columns(own),["Measure","The original's own renders"]);
  assert.deepEqual(cells(own),[["Audio units differing","0"],["Frames","96"],["Frames differing","4"],["Largest block mean","0.8"],["Largest pixel step","3"],["Renders","3"]]);
  // The delivered code: a table of its own.
  const delivered=report.productDifferenceTable(make,tolerance().product);
  assert.equal(delivered.id,"report-product-difference");
  assert.deepEqual(columns(delivered),["Measure","The delivered code"]);
  assert.deepEqual(cells(delivered),[["Commands","1"],["Frames","96"],["Frames differing","4"],["Largest mean","0.6"],["Largest step","2"]]);
  // No table sets a number of the original's renders beside a number of the delivered code's: each has two columns.
  for(const table of [own,delivered])assert.ok(cells(table).every(row=>row.length===2));
  // The fields are the job's: a name the page has never heard of is a row like any other.
  assert.deepEqual(cells(report.productDifferenceTable(make,{match:"tolerance",candidate_difference:{psnr_floor:39,audio_energy:0}})),[["Audio energy","0"],["Psnr floor","39"]]);
  // A number the job did not record is a dash, and never zero.
  assert.deepEqual(cells(report.productJitterTable(make,{match:"tolerance",original_jitter:{frames_differing:null,renders:"3",frames:0}})),
    [["Frames","0"],["Frames differing","—"],["Renders","—"]]);
  // Only a field's name is a row: a path, a sentence or anything else in the place of one is not shown.
  const odd={match:"tolerance",original_jitter:{"/srv/private/x":1,"Frames":2,"frames differing":3,"":4,ok:5},candidate_difference:["/srv/private"]};
  assert.deepEqual(cells(report.productJitterTable(make,odd)),[["Ok","5"]]);
  assert.equal(report.productDifferenceTable(make,odd),null);
  // A side that names no number has no table.
  for(const bare of [{match:"tolerance",original_jitter:null,candidate_difference:null},{match:"tolerance",original_jitter:{},candidate_difference:{}},
    {match:"tolerance"},exact().product,undefined]) {
    assert.equal(report.productJitterTable(make,bare),null);
    assert.equal(report.productDifferenceTable(make,bare),null);
  }
  // Exact mode: the original's renders are equal, so only the delivered code's side is shown, where a render differs.
  const differing={match:"exact",original_jitter:{renders:3},candidate_difference:{commands:1,frames_differing:4}};
  assert.equal(report.productJitterTable(make,differing),null);
  assert.deepEqual(cells(report.productDifferenceTable(make,differing)),[["Commands","1"],["Frames differing","4"]]);
});

test("the code size is the need set and the delivered code by one ruler, the new files and the whole original, then the units",()=>{
  // The need set (the units' files in the original) against the delivered code (the same files and the new ones):
  // the percent is of these two, and never of the whole original.
  assert.equal(report.productSizeText({original_tokens:20000,need_tokens:9000,delivered_tokens:6000}),
    "Tokens: need set 9,000 → delivered 6,000 (66.7% of the need set) · whole original 20,000.");
  assert.doesNotMatch(report.productSizeText({original_tokens:20000,need_tokens:9000,delivered_tokens:6000}),/30(\.0)?%|of the original/);
  // The files the delivery added, where it counted them, with their tokens where it measured those.
  assert.equal(report.productSizeText({original_tokens:20000,need_tokens:9000,delivered_tokens:6310,new_files:2,new_tokens:310}),
    "Tokens: need set 9,000 → delivered 6,310 (70.1% of the need set) · new files 2 (310 tokens) · whole original 20,000.");
  assert.equal(report.productSizeText({original_tokens:20000,need_tokens:9000,delivered_tokens:6000,new_files:0,new_tokens:null}),
    "Tokens: need set 9,000 → delivered 6,000 (66.7% of the need set) · new files 0 · whole original 20,000.");
  // What was not measured is a dash, and no share is made of it: not of a need set that is not known, nor of one of nothing.
  assert.equal(report.productSizeText({original_tokens:null,need_tokens:9000,delivered_tokens:6000}),"Tokens: need set 9,000 → delivered 6,000 (66.7% of the need set) · whole original —.");
  assert.equal(report.productSizeText({original_tokens:20000,need_tokens:null,delivered_tokens:6000}),"Tokens: need set — → delivered 6,000 · whole original 20,000.");
  assert.equal(report.productSizeText({original_tokens:20000,need_tokens:9000,delivered_tokens:null,new_files:null,new_tokens:310}),"Tokens: need set 9,000 → delivered — · whole original 20,000.");
  assert.equal(report.productSizeText({original_tokens:0,need_tokens:0,delivered_tokens:0}),"Tokens: need set 0 → delivered 0 · whole original 0.");
  assert.equal(report.productSizeText(undefined),"Tokens: need set — → delivered — · whole original —.");
  // A product job has no size target and no split of its size: whatever a record holds, no target, no word of one met
  // or missed, no budget status, no source or configuration figure and no percent of another base is said.
  const loud={original_tokens:20000,need_tokens:9000,delivered_tokens:6000,target_tokens:10000,target_met:true,target_percent:50,budget_status:"met",size_target_policy:"advisory",
    source_tokens:5900,configuration_tokens:123,baseline_tokens:7777,total_tokens:8888,retained_percent:44.4};
  assert.equal(report.productSizeText(loud),"Tokens: need set 9,000 → delivered 6,000 (66.7% of the need set) · whole original 20,000.");
  const table=report.productUnitsTable(make,exact().product);
  assert.equal(table.id,"report-product-units");
  assert.deepEqual(columns(table),["Unit","Original tokens","Tokens","State","Reverted files"]);
  assert.deepEqual(cells(table),[["unit-scene-a","1,200","800","reduced","0"],["unit-driver","300","300","unchanged","0"]]);
  assert.deepEqual(cells(report.productUnitsTable(make,{units:[{id:"u",original_tokens:null,tokens:null,state:"reverted",reverted_files:2},
    {id:"v",original_tokens:7,tokens:null,state:"gone",reverted_files:null}]})),[["u","—","—","reverted","2"],["v","7","—","—","—"]]);
  // A unit whose files changed and that did not become smaller is "changed", not "reduced".
  assert.deepEqual(cells(report.productUnitsTable(make,{units:[{id:"driver",original_tokens:543,tokens:575,state:"changed",reverted_files:0}]})),
    [["driver","543","575","changed","0"]]);
});

test("the files left out are listed by directory, the ones with most files first",()=>{
  assert.deepEqual(report.productLeftOut({files:12,by_directory:{tools:5,backend:7}}),["backend: 7","tools: 5"]);
  assert.deepEqual(report.productLeftOut({files:9,by_directory:{b:3,".":3,a:3}}),["(top of the tree): 3","a: 3","b: 3"]);
  assert.deepEqual(report.productLeftOut({files:2,by_directory:{docs:"2",src:null,lib:2}}),["lib: 2"]);
  for(const nothing of [null,undefined,{},{files:3},{by_directory:null},{by_directory:"tools"}])assert.deepEqual(report.productLeftOut(nothing),[]);
});

test("the product block is the sentence, the commands, the code size with the units and what is not held, in that order",()=>{
  const block=report.productBlock(make,exact());
  assert.deepEqual([block.tag,block.id,block.className,block.dataset],["section","report-product","report-product",{productMatch:"exact",productStatus:"succeeded"}]);
  assert.deepEqual(block.children.map(node=>[node.tag,node.id ?? node.text]),[["p","report-product-headline"],["h3","Declared commands"],["table","report-product-commands"],
    ["h3","Code size"],["p","Tokens: need set 9,000 → delivered 6,000 (66.7% of the need set) · whole original 20,000."],["table","report-product-units"],
    ["h3","Not held"],["div","report-product-not-held"]]);
  assert.equal(block.children[0].text,report.productHeadline(exact()));
  const held=block.children.at(-1);
  assert.deepEqual(held.children.map(node=>node.tag),["ul","p","ul"]);
  assert.deepEqual(held.children[0].children.map(node=>node.text),["Only the declared commands are held.","Other kinds of node are not held."]);
  assert.equal(held.children[1].text,"12 files of the original were left out because no declared render read them, by directory:");
  assert.deepEqual([held.children[2].id,held.children[2].children.map(node=>node.text)],["report-product-left-out",["backend: 7","tools: 5"]]);
  // Where a command is hidden, a sentence under the table says what a hidden command is; a report without one has no such sentence.
  const drawn=exact();drawn.product.commands.push(hidden("hidden-1","identical"));
  assert.deepEqual(report.productBlock(make,drawn).children.slice(2,5).map(node=>[node.tag,node.id ?? node.className ?? node.text]),
    [["table","report-product-commands"],["p","report-product-hidden"],["h3","Code size"]]);
  assert.equal(report.productBlock(make,drawn).children[3].text,"A hidden command renders a value of the parameter space the manifest declares, drawn by the job when it froze the original: "
    +"no author saw it. It decides like any declared command. Only how its comparison ended and whether the file bytes were equal are stated: "
    +"its picture, its counts, its output files and the seconds of its render could give the value away.");
  // Tolerance mode: after the commands, what the pass within tolerance was held to, as a table of both sides' figures;
  // then what the job counted of the original's own renders and of the delivered code, each under a heading of its own.
  const wide=report.productBlock(make,tolerance());
  assert.deepEqual(wide.children.map(node=>node.id ?? node.tag).slice(2,12),["report-product-commands","h3","p","report-product-tolerance","h3","p","report-product-jitter","h3",
    "report-product-difference","h3"]);
  assert.deepEqual(wide.children.filter(node=>node.tag==="h3").map(node=>node.text),["Declared commands","Tolerance · what a pass within tolerance was held to",
    "The original's own renders · what the job counted","The delivered code · what the job counted of its differences","Code size","Not held"]);
  assert.equal(wide.children[4].text,report.productToleranceText(tolerance().product));
  assert.equal(wide.children[7].text,"Counts and largest values as the job recorded them. They are other measures than the figures of the tolerance above, "
    +"and the numbers of the original's own renders and of the delivered code are no pair.");
  assert.equal(wide.dataset.productMatch,"tolerance");
  // A pass within tolerance whose figures are not on record says so, and makes no table of them.
  const silent=tolerance();silent.product.tolerance=null;silent.product.original_jitter=null;silent.product.candidate_difference=null;
  assert.deepEqual(report.productBlock(make,silent).children.slice(3,6).map(node=>[node.tag,node.text,node.className]),
    [["h3","Tolerance · what a pass within tolerance was held to",null],
     ["p","A render passed within tolerance, and the figures it was held to are not on record.","report-empty"],["h3","Code size",null]]);
  // Tolerance mode where no render is within tolerance: no tolerance was used, and no figure of one is shown.
  const equal=tolerance();equal.product.commands=[command("film","identical"),command("trailer","identical")];equal.product.candidate_difference=null;
  const unused=report.productBlock(make,equal);
  assert.deepEqual(unused.children.slice(3,5).map(node=>[node.tag,node.text,node.className]),
    [["h3","Tolerance · what a pass within tolerance was held to",null],["p","No render passed within tolerance: no tolerance was used.","report-empty"]]);
  assert.match(unused.children[0].text,/every render is identical, and no tolerance was used\.$/);
  // Exact mode with a render that differs shows what the delivered code differs by, under a heading of its own, and no tolerance.
  const off=exact();off.summary.status="delivered_with_failures";off.product.commands[0].status="different";
  off.product.candidate_difference={commands:1,frames_differing:4};off.product.tolerance=tolerance().product.tolerance;off.product.original_jitter={renders:3};
  assert.deepEqual(report.productBlock(make,off).children.map(node=>node.id ?? node.text).slice(2,6),
    ["report-product-commands","The delivered code · what the job counted of its differences","report-product-difference","Code size"]);
  // One file is said as one; a count the delivery does not hold is a dash; a delivery that lists no directory ends the sentence.
  const one=exact();one.product.left_out={files:1,by_directory:{tools:1}};
  assert.equal(report.productBlock(make,one).children.at(-1).children[1].text,"1 file of the original was left out because no declared render read it, by directory:");
  const uncounted=exact();uncounted.product.left_out={files:null,by_directory:{}};
  assert.deepEqual(report.productBlock(make,uncounted).children.at(-1).children.map(node=>node.text).slice(1),["— files of the original were left out because no declared render read them."]);
  // A delivery that records neither says so, and one without units says that.
  const bare=exact();bare.product.not_held=[];bare.product.left_out=null;bare.product.units=[];
  const empty=report.productBlock(make,bare);
  assert.deepEqual(empty.children.at(-1).children.map(node=>[node.tag,node.text,node.className]),[["p","Nothing is recorded here.","report-empty"]]);
  assert.deepEqual(empty.children.map(node=>node.text).filter(Boolean).slice(-3),["Tokens: need set 9,000 → delivered 6,000 (66.7% of the need set) · whole original 20,000.","No unit is recorded.","Not held"]);
  // Every text reaches the page as text: the block is built with the page's element factory alone.
  const marked=exact();marked.product.not_held=["<img src=x onerror=alert(1)>"];marked.product.commands[0].id="<b>film</b>";
  const built=report.productBlock(make,marked);
  assert.equal(built.children.at(-1).children[0].children[0].text,"<img src=x onerror=alert(1)>");
  assert.equal(cells(built.children[2])[0][0],"<b>film</b>");
  const source=require("node:fs").readFileSync(require.resolve("../src/nanolize/assets/report.js"),"utf8");
  assert.doesNotMatch(source.slice(source.indexOf("const DASH="),source.indexOf("function mount(payload, view)")),/innerHTML|insertAdjacentHTML|outerHTML/);
});

// Every text of a block, in the order it is drawn.
const texts=node=>[node.text,...(node.children || []).flatMap(texts)].filter(text=>typeof text==="string");

test("a product report says no size target and no other size: no target, nothing met or missed, no budget status, no split, whatever its record holds",()=>{
  // A product job has no size target. A record of an earlier form (or a wrong one) that states one changes nothing a reader sees.
  const loud=made=>{
    made.summary={...made.summary,budget_status:"unmet",size_target_policy:"advisory",code_size:{target_policy:"advisory",target_tokens:10000}};
    made.budget_status="unmet";made.size_target_policy="advisory";
    made.product.budget_status="met";made.product.size_target_policy="advisory";
    made.product.size={...made.product.size,target_tokens:10000,target_met:false,target_percent:50,budget_status:"unmet",
      source_tokens:5900,configuration_tokens:123,baseline_tokens:7777,total_tokens:8888,retained_percent:44.4};
    made.size={metric:"tokens",source_tokens:5900,configuration_tokens:123,baseline_tokens:7777,total_tokens:8888,retained_percent:44.4,target_tokens:10000};
    return made;
  };
  for(const made of [exact,tolerance]) {
    const plain=texts(report.productBlock(make,made())),stated=texts(report.productBlock(make,loud(made())));
    assert.deepEqual(stated,plain);
    assert.doesNotMatch(stated.join("\n"),/target|budget|\bmet\b|unmet|advisory|10,000|50%|5,900|123|7,777|8,888|44\.4|source|configuration/i);
  }
  // Nothing in the product part of the page's script names a target or a budget status as something to draw.
  const source=require("node:fs").readFileSync(require.resolve("../src/nanolize/assets/report.js"),"utf8");
  const own=source.slice(source.indexOf("const DASH="),source.indexOf("function mount(payload, view)"));
  assert.doesNotMatch(own.split("\n").filter(line=>!line.trim().startsWith("//")).join("\n"),
    /target_tokens|target_met|budget_status|size_target_policy|target_percent|size_acceptance|source_tokens|configuration_tokens|baseline_tokens|total_tokens|retained_percent/);
});

// A page that holds what a report page holds, and says which of it a script read and where it put what it made.
function page(known) {
  const classes=[],placed=[],read=[];
  const element=name=>({name,tag:null,id:"",textContent:"",className:"",dataset:{},children:[],
    append(...nodes){this.children.push(...nodes);},after(...nodes){placed.push([this.name || this.id,...nodes.map(node=>node.id || node.className)]);}});
  const found=new Map();
  const find=selector=>{
    read.push(selector);
    if(!known.includes(selector))throw new Error("not a part of this page: "+selector);
    if(!found.has(selector))found.set(selector,element(selector));
    return found.get(selector);
  };
  const document={title:"",body:{classList:{add(...names){classes.push(...names);}}},
    createElement:tag=>{const node=element("");node.tag=tag;return node;},querySelector:find,getElementById:id=>find("#"+id)};
  return {document,classes,placed,read,found};
}
const plan={name:"Film",capabilities:[{id:"product",label:"The product",parent:null}]};
const binding={original_git_head:"a".repeat(40),candidate_git_head:"b".repeat(40),plan_sha256:"c".repeat(64)};

test("the page of a product job shows the product block under its heading and nothing of the capability tree",t=>{
  // Only what a product page needs is on this page: reading anything else of the planner (the tree, the overview,
  // the detail panel) fails the test.
  const made=page([".brand-section",".local-badge",".eyebrow","#snapshot-label",".heading-actions",".page-heading"]);
  globalThis.document=made.document;
  t.after(()=>{delete globalThis.document;});
  const data={...exact(),schema_version:1,operation:"nanolize_report",binding,methodology:["How it was measured."],nodes:[]};
  const controller=report.mount({plan,verification:null,report:data},{});
  assert.deepEqual([controller.ready,controller.product,controller.getState()],[true,true,{product:true,match:"exact",commands:2}]);
  // The class that hides the planner's sections (report.css) is set beside the report's own.
  assert.deepEqual(made.classes,["report-page","report-product-page"]);
  assert.equal(made.document.title,"Film · nanolize report");
  assert.equal(made.found.get(".eyebrow").textContent,"PRODUCT MODE · RENDERS AND CODE SIZE");
  assert.equal(made.found.get("#snapshot-label").textContent,"Original aaaaaaaaaa → candidate bbbbbbbbbb");
  assert.deepEqual(made.found.get(".heading-actions").children[0].children.map(link=>[link.textContent,link.href,link.download]),
    [["Download JSON","data.json","data.json"],["Download CSV","metrics.csv","metrics.csv"]]);
  // The block stands right under the page's heading, and how it was measured right under the block.
  assert.deepEqual(made.placed,[[".page-heading","report-product"],["report-product","report-methodology"]]);
  const styles=require("node:fs").readFileSync(require.resolve("../src/nanolize/assets/report.css"),"utf8");
  const hidden=styles.split("\n").find(line=>line.startsWith(".report-product-page .scope-presets"));
  assert.match(hidden,/^\.report-product-page \.scope-presets,\.report-product-page #kept-original,\.report-product-page \.editor-grid\{display:none!important\}$/);
});

test("the page of a job without a product block is the page it always was",t=>{
  // Such a report goes the way it always went: its first step of its own is the capability tree, which a product
  // page never reads, and the product page's class is not set.
  const made=page([".brand-section",".local-badge",".eyebrow","#understanding-controls>span"]);
  globalThis.document=made.document;globalThis.NanolizeFunctionTree=tree;
  t.after(()=>{delete globalThis.document;delete globalThis.NanolizeFunctionTree;});
  for(const product of [undefined,null,false,0,""]) {
    made.classes.length=0;made.read.length=0;
    const ordinary={schema_version:1,operation:"nanolize_report",binding,summary:{},nodes:[],...(product===undefined?{}:{product})};
    assert.throws(()=>report.mount({plan,verification:null,report:ordinary},{}),/not a part of this page: \.trust-note p/);
    assert.deepEqual(made.classes,["report-page"]);
    assert.deepEqual(made.read,[".brand-section",".local-badge",".eyebrow","#understanding-controls>span",".trust-note p"]);
  }
  // The one place where the two pages part, before anything of the ordinary page is made.
  const source=require("node:fs").readFileSync(require.resolve("../src/nanolize/assets/report.js"),"utf8");
  assert.equal(source.split("if (report.product) return mountProduct(payload);").length,2);
  const ordinary=source.slice(source.indexOf("if (report.product) return mountProduct(payload);"),source.indexOf("  return {replayText,"));
  assert.ok(ordinary.length>10000,"the ordinary page's own part");
  assert.doesNotMatch(ordinary.slice(ordinary.indexOf("\n")),/report\.product|productBlock|report-product/);
});
