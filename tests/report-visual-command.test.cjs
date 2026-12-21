// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

"use strict";
// What the report page says of where a reading of visual mode was read and of a bound that is the wider one
// (report.product.visual.figures[<name>].command and .widened, from report_site._visual): the first sentence
// names the command under the rule of the delivery's first line, and the table of visual mode has a column for it.
const assert=require("node:assert/strict");
const {test}=require("node:test");
const report=require("../src/nanolize/assets/report.js");

const make=(tag,text,className)=>({tag,text:text??null,className:className??null,children:[],dataset:{},append(...nodes){this.children.push(...nodes);}});
const command=(id,status,tier="full")=>({id,tier,status,bytes_equal:status==="identical",frames:96,audio_units:173,seconds:41.25,picture:"384x192",outputs:1});
// A report of visual mode: ``rows`` are its commands, ``more`` is added to the figure with the largest share.
const visual=(rows,more={},others={})=>({summary:{mode:"product",status:"succeeded",commands:rows.length,units:0},product:{kind:"video",match:"visual",
  commands:rows,units:[],size:{},not_held:[],left_out:null,
  visual:{bounds:1,commands:1,share:0.75,worst:"mean_block",figures:{
    largest_block:{what:"the words of the largest block",reading:3,bound:12,share:0.25,...others},
    mean_block:{what:"the words of the mean block",reading:2.7,bound:3.6,share:0.75,...more}}}}});
const cells=table=>table.children[1].children.map(row=>row.children.map(cell=>cell.text));
const columns=table=>table.children[0].children[0].children.map(cell=>cell.text);
const several=()=>[command("film","identical"),command("film-small","within_bounds","probe")];
const USED="the largest share of a bound that was used is 75% (the words of the mean block: 2.7, at most 3.6 allowed)";
const FIRST="Visual mode, succeeded: 2 of 2 commands rendered identical to the original's or within the bounds of version 1 (1 identical, 1 within the bounds): ";
const TEXT="A render passes within the bounds when every picture its encoder reads lies within fixed bounds of the original's picture (bounds of version 1); "
  +"1 command passed within them. Each row is one figure of those pictures, with the reading that used the largest share of its bound";

test("the first sentence names the command the largest share was read in, where the report has several commands",()=>{
  // Before: the sentence gave one reading and one bound and no command, whatever the record said of them.
  const full=visual([command("film","within_bounds"),command("trailer","identical")],{command:"film"});
  assert.equal(report.productHeadline(full),FIRST+USED+", read in the command film.");
  // A command of the tier probe is called a quick one: its film is not the delivered one.
  assert.equal(report.productHeadline(visual(several(),{command:"film-small"})),FIRST+USED+", read in the quick command film-small.");
});

test("the first sentence names no command where the report has one command, where the record names none, and where it is no shown command",()=>{
  const one=visual([command("film","within_bounds")],{command:"film"});
  assert.equal(report.productHeadline(one),"Visual mode, succeeded: 1 of 1 command rendered identical to the original's or within the bounds of version 1 (0 identical, 1 within the bounds): "+USED+".");
  // A hidden command beside one declared command is not a second one: the clause counts the commands that are not hidden.
  const beside=visual([command("film","within_bounds"),command("hidden-1","identical","hidden")],{command:"film"});
  assert.match(report.productHeadline(beside),/at most 3\.6 allowed\)\.$/);
  for(const named of [null,undefined,"","hidden-1","made-up",7,["film"]]) {
    const made=visual([...several(),command("hidden-1","identical","hidden")],{command:named});
    assert.ok(report.productHeadline(made).endsWith(USED+"."),String(named));
  }
});

test("the first sentence says that the bound is the wider one, in the words of the delivery's first line",()=>{
  const wider="; that bound is wider than the version's own, 1.5 times what the original's own renders differ by";
  assert.equal(report.productHeadline(visual(several(),{command:"film-small",widened:true})),FIRST+USED+", read in the quick command film-small"+wider+".");
  assert.equal(report.productHeadline(visual(several(),{widened:true})),FIRST+USED+wider+".");
  // Only true is the wider bound; and the clause is of the figure the sentence names, not of another.
  for(const value of [false,null,1,"true"])assert.equal(report.productHeadline(visual(several(),{widened:value})),FIRST+USED+".",String(value));
  assert.equal(report.productHeadline(visual(several(),{},{widened:true,command:"film"})),FIRST+USED+".");
});

test("the table of visual mode has a column for the command where a figure names one, and marks a wider bound",()=>{
  const made=visual(several(),{command:"film-small",widened:true},{command:"film"}).product;
  const table=report.productVisualTable(make,made);
  assert.deepEqual(columns(table),["Figure","Command","Reading","Bound","Share of the bound used"]);
  assert.deepEqual(cells(table),[["The words of the largest block","film","3","12","25%"],
    ["The words of the mean block","film-small","2.7","3.6 (wider than the version's own)","75%"]]);
  assert.deepEqual(table.children[1].children[1].children.map(cell=>cell.dataset.label),columns(table));
  assert.equal(report.productVisualText(made),TEXT+" and the command it was read in (a dash where the record names none)."
    +" A bound marked wider than the version's own is 1.5 times what the original's own renders differ by.");
  // A figure that names no command, a hidden one or one of no row has a dash; the column stays while a figure names one.
  for(const named of [null,"hidden-1","made-up"]) {
    const partly=visual([...several(),command("hidden-1","identical","hidden")],{command:named},{command:"film"}).product;
    assert.deepEqual(cells(report.productVisualTable(make,partly)),[["The words of the largest block","film","3","12","25%"],["The words of the mean block","—","2.7","3.6","75%"]],String(named));
    assert.equal(report.productVisualText(partly),TEXT+" and the command it was read in (a dash where the record names none).");
  }
  // One declared command: the first sentence does not name it, the table does.
  const one=visual([command("film","within_bounds")],{command:"film"}).product;
  assert.deepEqual(cells(report.productVisualTable(make,one))[1],["The words of the mean block","film","2.7","3.6","75%"]);
  // No figure names a shown command: no column, and the text says nothing of one.
  for(const named of [null,"hidden-1","made-up"]) {
    const none=visual([...several(),command("hidden-1","identical","hidden")],{command:named},{command:null}).product;
    assert.deepEqual(columns(report.productVisualTable(make,none)),["Figure","Reading","Bound","Share of the bound used"],String(named));
    assert.equal(report.productVisualText(none),TEXT+".");
  }
  // A wider bound without a command: the bound's cell and the text say so, and there is no column.
  const wide=visual(several(),{widened:true}).product;
  assert.deepEqual(cells(report.productVisualTable(make,wide)),[["The words of the largest block","3","12","25%"],["The words of the mean block","2.7","3.6 (wider than the version's own)","75%"]]);
  assert.equal(report.productVisualText(wide),TEXT+". A bound marked wider than the version's own is 1.5 times what the original's own renders differ by.");
});

test("a record without the two keys reads as it did before them",()=>{
  // The strings of tests/report-product.test.cjs for its report of visual mode, which has neither key.
  const made=visual([command("film","within_bounds"),command("trailer","identical")]);
  made.product.visual={bounds:1,commands:1,share:0.4,worst:"mean_block",figures:{
    largest_block:{what:"the words of the largest block",reading:3,bound:12,share:0.25},
    mean_block:{what:"the words of the mean block",reading:0.8,bound:2,share:0.4},
    far_pixels:{what:"the words of the far pixels",reading:0,bound:1.5,share:0}}};
  assert.equal(report.productHeadline(made),FIRST+"the largest share of a bound that was used is 40% (the words of the mean block: 0.8, at most 2 allowed).");
  const table=report.productVisualTable(make,made.product);
  assert.deepEqual(columns(table),["Figure","Reading","Bound","Share of the bound used"]);
  assert.deepEqual(cells(table),[["The words of the largest block","3","12","25%"],["The words of the mean block","0.8","2","40%"],["The words of the far pixels","0","1.5","0%"]]);
  assert.equal(report.productVisualText(made.product),
    "A render passes within the bounds when every picture its encoder reads lies within fixed bounds of the original's picture (bounds of version 1); "
    +"1 command passed within them. Each row is one figure of those pictures, with the reading that used the largest share of its bound.");
});
