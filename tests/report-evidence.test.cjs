// Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

"use strict";
// What the report page of a product job shows beside its tables (report.product.evidence, .coverage, .passages;
// from product_evidence.py): the worst frames of a render that was compared at its pictures, with the pictures of
// the report's site side by side, in one place to switch between, and their difference; the lines of the original
// that never ran; the passages the units repeat. And nothing of them where the report has no such record.
//
// Everything is read from the block the page shows (productBlock), as a reader gets it.
const assert=require("node:assert/strict");
const {test}=require("node:test");
const report=require("../src/nanolize/assets/report.js");

const make=(tag,text,className)=>({tag,text:text??null,className:className??null,children:[],dataset:{},append(...nodes){this.children.push(...nodes);}});
const cells=table=>table.children[1].children.map(row=>row.children.map(cell=>cell.text));
const columns=table=>table.children[0].children[0].children.map(cell=>cell.text);
const all=(node,found=[])=>{found.push(node);for(const child of node.children || [])all(child,found);return found;};
const texts=node=>all(node).map(item=>item.text).filter(Boolean);
const byId=(node,id)=>all(node).find(item=>item.id===id) ?? null;
const FOLDER="evidence/film/0123456789abcdef/";
// What each figure is, in the words a result has for it (product_result.VISUAL), which the report's data brings.
const WHAT={largest_block:"the largest mean difference of a 16 by 16 block of a picture, in levels of 256",
  mean_block:"the mean of the differences of a picture's 16 by 16 blocks, in levels of 256",
  mean_pixel:"the mean difference of a picture's pixels, in levels of 256",
  far_pixels:"the percent of a picture's pixels that differ by 8 levels or more",
  flicker:"the largest 16 by 16 block of what the difference changes by from one picture to the next, in levels of 256"};
const said=name=>WHAT[name][0].toUpperCase()+WHAT[name].slice(1);
const figure=(reading,bound,frames=[],outside=[],more={})=>({reading,bound,share:reading/bound,frames,outside,
  frames_outside:outside.reduce((sum,[first,last])=>sum+last-first+1,0),own:null,...more});
// The figures of an output as the report's data holds them: each of a known name with its words.
const worded=figures=>figures&&typeof figures==="object"&&!Array.isArray(figures)
  ?Object.fromEntries(Object.entries(figures).map(([name,value])=>[name,value&&typeof value==="object"&&!Array.isArray(value)&&Object.hasOwn(WHAT,name)?{what:WHAT[name],...value}:value])):figures;
const shown=(frame,more={})=>({figure:"largest_block",frame,gain:32,original:FOLDER+"frame-"+frame+"-original.png",candidate:FOLDER+"frame-"+frame+"-candidate.png",
  difference:FOLDER+"frame-"+frame+"-difference.png",...more});
// One output whose pictures were measured, as report.product.evidence holds it (product_evidence._reduced).
const measured=(more={})=>{
  const value={output:"out/film.mp4",picture:"1920x1080",pictures:192,within:true,measured:192,share:0.61,worst:"largest_block",
    figures:{largest_block:figure(1.22,2,[17,18,3]),mean_block:figure(0.1,0.5,[17,3,18,40,41]),mean_pixel:figure(0.25,1,[17]),far_pixels:figure(0,0.5),
      flicker:figure(0.9,3,[18,17],[],{own:2})},
    film:{held:true,why:null,paths:[]},missing:[],facts:{},nearest:2,similarity:{ssim:0.9991,vmaf:null},frames:[shown(17),shown(18),shown(3)],
    left_out:{changed:0,unreadable:0,too_large:0},...more};
  return {...value,figures:worded(value.figures)};
};
const unmeasured=(more={})=>({output:"out/film.mp4",picture:"1920x1080",pictures:192,within:false,measured:null,share:null,worst:null,figures:{},
  film:{held:null,why:null,paths:[]},missing:[],facts:{},nearest:null,similarity:null,frames:[],left_out:{changed:0,unreadable:0,too_large:0},...more});
const product=(outputs=[measured()],more={})=>({kind:"video",match:"exact",commands:[{id:"film",tier:"full",status:"different",bytes_equal:false,frames:192,audio_units:0,seconds:41.2,picture:"1920x1080",outputs:1}],
  original_jitter:null,candidate_difference:null,tolerance:null,units:[{id:"unit-scene-a",original_tokens:1200,tokens:800,state:"reduced",reverted_files:0}],
  size:{original_tokens:20000,need_tokens:1200,delivered_tokens:800},not_held:["Only the declared commands are held."],left_out:null,
  ...(outputs?{evidence:{commands:[{id:"film",outputs}]}}:{}),...more});
const made=value=>({summary:{mode:"product",status:"delivered_with_failures",commands:1,units:1},product:value});
const block=value=>report.productBlock(make,made(value));
// What the page shows of the frames: the whole section, and of a report with one output that output's part: its
// heading, its sentences, its table where a figure was measured, its frames, what is not shown.
const frames=value=>byId(block(value),"report-product-evidence");
const part=(output,more={})=>frames(product([output],more)).children[2];
const sentences=(output,more)=>part(output,more).children[1].text;
const table=(output,more)=>part(output,more).children.find(node=>node.tag==="table") ?? null;
const views=(output,more)=>part(output,more).children.filter(node=>node.tag==="figure");
const view=frame=>views(measured({frames:[frame]}))[0] ?? null;
const notShown=output=>part(output).children.filter(node=>node.tag==="p"&&node.text.startsWith("The pictures of")).map(node=>node.text).join("");
const COVERAGE={commands:["film"],counted:5120,never:840,units:[{id:"unit-scene-a",files:4,spoken:3,counted:900,never:200},{id:"unit-driver",files:2,spoken:0,counted:0,never:0}]};
const lines=value=>byId(block(product(null,{coverage:value})),"report-product-lines");
const group=(number,more={})=>({id:"passages-"+number,units:["unit-a","unit-b"],host:"unit-a",file:"src/shared_"+number+".h",files:["src/a.c","src/b.c"],
  repeated:5123,saves:2400,state:"kept",repairs:0,tokens:{before:4100,after:3300},...more});
const PASSAGES={found:3,kept:2,reverted:1,unchanged:0,sent_back:1,settled:true,characters:812345,repeated:143210,saves:70123,left_out:4,
  tokens:{before:120345,after:113210},groups:[group(1),group(2,{state:"reverted",repairs:2,tokens:null}),group(3,{repairs:1})]};
const repeated=value=>byId(block(product(null,{passages:value})),"report-product-repeated");
const SIX=["Figure","Largest reading","Bound","Share of the bound","Worst frames","Frames outside the bound"];

test("each figure of a measured output has a row with its largest reading, its bound, its share and its worst frames",()=>{
  const first=table(measured());
  assert.equal(first.id,"report-product-frames-1");
  assert.deepEqual(columns(first),SIX);
  // Each figure is said in the words the report's data brings for it, in the order the data lists them.
  assert.deepEqual(cells(first),[
    [said("largest_block"),"1.22","2","61%","17, 18, 3","none"],
    [said("mean_block"),"0.1","0.5","20%","17, 3, 18, 40, 41","none"],
    [said("mean_pixel"),"0.25","1","25%","17","none"],
    // A figure that read nothing names no frame.
    [said("far_pixels"),"0","0.5","0%","—","none"],
    [said("flicker"),"0.9","3","30%","18, 17","none"]]);
  const turned=measured({figures:{flicker:figure(0.9,3,[18]),largest_block:figure(1.22,2,[17])}});
  assert.deepEqual(cells(table(turned)).map(row=>row[0]),[said("flicker"),said("largest_block")]);
  // The page has no words of its own for a figure: one the data brings no words for is said by its name, whatever
  // its name is, and a name that is no field's name names none.
  const bare=measured({figures:{mean_pixel:{...figure(0.25,1,[17]),what:null},psnr:figure(1,2,[4]),"Mean Pixel":figure(1,2),"/srv/private":figure(1,2),__proto__:figure(1,2)}});
  assert.deepEqual(cells(table(bare)),[["Mean pixel","0.25","1","25%","17","none"],["Psnr","1","2","50%","4","none"]]);
  // Frames outside a bound: how many, and which, as ranges; where the report lists not all ranges it says so.
  const outside=measured({within:false,figures:{largest_block:figure(2.8,2,[9,4],[[4,9],[12,12]]),flicker:{...figure(5,2,[1],[[0,1]]),frames_outside:60}}});
  assert.deepEqual(cells(table(outside)),[
    [said("largest_block"),"2.8","2","140%","9, 4","7 (4–9, 12)"],[said("flicker"),"5","2","250%","1","60 (0–1, and more)"]]);
  // A figure whose largest reading is above its bound, of which the record lists no frame: its frames outside the
  // bound are not on record, never "none". A reading at its bound is within it.
  const above=measured({within:false,figures:{largest_block:figure(2.8,2,[9,4]),mean_pixel:figure(1,1,[17]),flicker:figure(5,2,[1],[[0,0]])}});
  assert.deepEqual(cells(table(above)).map(row=>row.at(-1)),["not on record","none","1 (0)"]);
  // A share above nothing never reads 0%: where something was measured, the page does not say that nothing was.
  assert.deepEqual(cells(table(measured({figures:{mean_pixel:figure(0.0004,1,[17]),far_pixels:figure(0,0.5),flicker:figure(0.003,3)}}))).map(row=>row[3]),["under 0.1%","0%","0.1%"]);
  // A value that is no figure has no row; a number that is none is a dash, never zero.
  const partial=measured({figures:{mean_pixel:{reading:null,bound:"1",share:null,frames:["17",-1,2.5,7],outside:[[3],[9,4],"4-9"],frames_outside:null,own:null},far_pixels:"0",flicker:[1,2],mean_block:null}});
  assert.deepEqual(cells(table(partial)),[[said("mean_pixel"),"—","—","—","7","none"]]);
  // No figure was measured: no table.
  for(const none of [unmeasured(),measured({figures:null}),measured({figures:[]}),measured({figures:"all"}),{output:"out/film.mp4"}])assert.equal(table(none),null);
});

test("an output's readings are not stated a second time where the table of visual mode already states them",()=>{
  // report.product.visual, as a report passes what a result says a pass within the bounds used of them: of each
  // figure the reading that used the largest share of its bound, over the commands that passed within the bounds.
  const used=figures=>({bounds:1,commands:1,share:0.61,worst:"largest_block",
    figures:Object.fromEntries(Object.entries(figures).map(([name,value])=>[name,{what:WHAT[name],reading:value.reading,bound:value.bound,share:value.share}]))});
  const output=measured(),passed=[{id:"film",tier:"full",status:"within_bounds",bytes_equal:false,frames:192,audio_units:0,seconds:41.2,picture:"1920x1080",outputs:1}];
  const visual={match:"visual",commands:passed,visual:used(output.figures)};
  // The numbers of that table are this output's own: its rows say what the table does not, and its sentences say
  // where the numbers are.
  const stated=table(output,visual);
  assert.deepEqual(columns(stated),["Figure","Worst frames","Frames outside the bound"]);
  assert.deepEqual(cells(stated),[[said("largest_block"),"17, 18, 3","none"],[said("mean_block"),"17, 3, 18, 40, 41","none"],[said("mean_pixel"),"17","none"],
    [said("far_pixels"),"—","none"],[said("flicker"),"18, 17","none"]]);
  assert.equal(sentences(output,visual),
    "192 frames of 1920x1080 were measured against render 2 of the original, the one nearest to the delivered code's. Every figure of every frame is within its bound. "
    +"The reading, the bound and the share of each figure are the ones in the table of visual mode above: they are this file's. "
    +"A bound is wider where the original's own renders differ from each other: that of "+WHAT.flicker+" (the original's own renders read 2). "
    +"The film is what the original's encoder makes of these pictures. For the record, and deciding nothing: SSIM 0.999.");
  // One number of one figure that is not the table's, a figure the table does not hold, a record that is none, a
  // mode or a result under which the page shows no such table: the output states its own readings.
  const other=(name,key,value)=>({...visual,visual:used({...output.figures,[name]:{...output.figures[name],[key]:value}})});
  const {mean_pixel,...fewer}=output.figures;
  for(const [name,differs] of [["another reading",other("flicker","reading",0.8)],["another bound",other("mean_block","bound",0.6)],["another share",other("far_pixels","share",0.1)],
    ["a figure the table does not hold",{...visual,visual:used(fewer)}],["a figure that is no record",{...visual,visual:{...used(output.figures),figures:{...used(output.figures).figures,flicker:null}}}],
    ["no record",{...visual,visual:null}],["a record of another shape",{...visual,visual:"all"}],["figures of another shape",{...visual,visual:{figures:[output.figures]}}],
    ["another mode",{...visual,match:"exact"}],["a mode the page does not know",{...visual,match:null}],
    ["no command within the bounds",{...visual,commands:[{...passed[0],status:"different"}]}],["no commands",{...visual,commands:null}]]) {
    assert.deepEqual(columns(table(output,differs)),SIX,name);
    assert.ok(sentences(output,differs).includes("Every figure of every frame is within its bound: the largest share of a bound that was used is 61% ("+WHAT.largest_block+"). A bound is wider"),name);
  }
  // A number that is none is never the table's, whatever the record holds in its place.
  const none=measured({figures:{mean_pixel:{...figure(0.25,1,[17]),reading:null}}});
  assert.deepEqual(columns(table(none,{...visual,visual:{figures:{mean_pixel:{reading:null,bound:1,share:0.25}}}})),SIX);
  // Of two outputs the one whose readings the table states does not state them again, and the other states its own.
  const second=measured({output:"out/trailer.mp4",share:0.3,figures:{largest_block:figure(0.6,2,[2]),flicker:figure(0.3,3,[5])},frames:[]});
  const both=frames(product([output,second],visual)).children.slice(2).map(found=>columns(found.children.find(node=>node.tag==="table")));
  assert.deepEqual(both,[["Figure","Worst frames","Frames outside the bound"],SIX]);
});

test("in visual mode the readings of a pass within the bounds stand once, in the table of the mode, and the frames stand right after it",()=>{
  const output=measured(),passed=[{id:"film",tier:"full",status:"within_bounds",bytes_equal:false,frames:192,audio_units:0,seconds:41.2,picture:"1920x1080",outputs:1}];
  const used={bounds:1,commands:1,share:0.61,worst:"largest_block",
    figures:Object.fromEntries(Object.entries(output.figures).map(([name,value])=>[name,{what:value.what,reading:value.reading,bound:value.bound,share:value.share}]))};
  const whole=report.productBlock(make,{summary:{mode:"product",status:"succeeded",commands:1,units:1},
    product:product([output],{match:"visual",commands:passed,visual:used,acceptance:{asked:"visual",mode:"visual",bounds:1,at:"pictures",why:null,said:null}})});
  const index=whole.children.findIndex(node=>node.id==="report-product-evidence");
  // The table of the mode states each figure's reading, bound and share, in the words the data brings for it.
  const mode=whole.children[index-1];
  assert.equal(mode.id,"report-product-visual");
  assert.deepEqual(columns(mode),["Figure","Reading","Bound","Share of the bound used"]);
  assert.deepEqual(cells(mode),[[said("largest_block"),"1.22","2","61%"],[said("mean_block"),"0.1","0.5","20%"],[said("mean_pixel"),"0.25","1","25%"],
    [said("far_pixels"),"0","0.5","0%"],[said("flicker"),"0.9","3","30%"]]);
  // The frames of the same render stand right after it, each figure under the same words, and say what the table
  // of the mode does not: no reading, bound or share a second time.
  const frames=byId(whole,"report-product-frames-1");
  assert.deepEqual(columns(frames),["Figure","Worst frames","Frames outside the bound"]);
  assert.deepEqual(cells(frames).map(row=>row[0]),cells(mode).map(row=>row[0]));
  for(const number of ["1.22","0.25","61%","20%","25%","30%"])
    assert.equal(texts(whole).filter(text=>text===number).length,1,number);
  assert.ok(whole.children[index].children[2].children[1].text.includes("are the ones in the table of visual mode above"));
  // A render outside the bounds: the page shows no table of the mode (no bound was used by a pass), and the
  // output states its own readings.
  const failed=report.productBlock(make,{summary:{mode:"product",status:"delivered_with_failures",commands:1,units:1},
    product:product([output],{match:"visual",commands:[{...passed[0],status:"different"}],visual:null})});
  assert.equal(byId(failed,"report-product-visual"),null);
  assert.deepEqual(columns(byId(failed,"report-product-frames-1")),SIX);
  const after=failed.children.findIndex(node=>node.id==="report-product-evidence");
  assert.deepEqual(failed.children.slice(after-2,after).map(node=>node.text),["Visual mode · what a pass within the bounds used of them","No render passed within the bounds: no bound was used."]);
});

test("what the comparison of an output's pictures found is said in sentences, and why no figure was measured",()=>{
  assert.equal(sentences(measured()),
    "192 frames of 1920x1080 were measured against render 2 of the original, the one nearest to the delivered code's. "
    +"Every figure of every frame is within its bound: the largest share of a bound that was used is 61% ("+WHAT.largest_block+"). "
    +"A bound is wider where the original's own renders differ from each other: that of "+WHAT.flicker+" (the original's own renders read 2). "
    +"The film is what the original's encoder makes of these pictures. For the record, and deciding nothing: SSIM 0.999.");
  const outside=measured({within:false,share:1.4,nearest:null,similarity:{ssim:0.91,vmaf:71.25},measured:1,picture:null,
    figures:{largest_block:figure(2.8,2,[9,4],[[4,9],[12,12]]),flicker:figure(5,2,[1],[[0,0]]),mean_pixel:figure(0.25,1,[17])}});
  assert.equal(sentences(outside),
    "1 frame was measured against the render of the original nearest to the delivered code's. Outside its bound: "+WHAT.largest_block+" (in 7 frames); "+WHAT.flicker+" (in 1 frame). "
    +"The film is what the original's encoder makes of these pictures. For the record, and deciding nothing: SSIM 0.91, VMAF 71.3.");
  // The figure that used the most of its bound is named only where the output measured it; two widened bounds.
  assert.ok(sentences(measured({worst:"psnr"})).includes("Every figure of every frame is within its bound. A bound is wider"));
  assert.ok(sentences(measured({share:null})).includes("Every figure of every frame is within its bound. A bound is wider"));
  assert.ok(sentences(measured({figures:{largest_block:figure(1.22,2,[17],[],{own:1.5}),flicker:figure(0.9,3,[18],[],{own:2})}})).includes(
    "A bound is wider where the original's own renders differ from each other: that of "+WHAT.largest_block+" (the original's own renders read 1.5); "+WHAT.flicker+" (the original's own renders read 2). The film"));
  assert.ok(!sentences(measured({figures:{largest_block:figure(1.22,2,[17])}})).includes("wider"));
  // The film is not what the original's encoder makes of the pictures, although every picture is within its bounds.
  assert.ok(sentences(measured({within:false,film:{held:false,why:"re_encode_differs",paths:[]}})).endsWith(
    "(the original's own renders read 2). The film is not held to be what the original's encoder makes of the "
    +"delivered code's pictures: the original's encoder, run again on the delivered code's pictures, made another film than the delivered code's render did. "
    +"For the record, and deciding nothing: SSIM 0.999."));
  // That every figure of every frame is within its bound is said where the record says so, never because no range
  // is listed. Where the record says that the render is not within the bounds and nothing of it says where, that
  // is said; where it does not say either way, that is.
  const first="192 frames of 1920x1080 were measured against render 2 of the original, the one nearest to the delivered code's. ";
  assert.ok(sentences(measured({within:false})).startsWith(first+"The render is not within the bounds, and the record does not say where. A bound is wider"));
  for(const none of [null,undefined,"true",1,0])
    assert.ok(sentences(measured({within:none})).startsWith(first+"Whether every figure of every frame is within its bound is not on record. A bound is wider"),String(none));
  // The film alone explains a render that is not within the bounds only where it is not held and no figure's
  // largest reading is above its bound: not where the record does not say whether the film is held, and not where
  // a figure's reading is no number.
  for(const [name,more] of [["the film is held",{}],["nothing is said of the film",{film:{held:null,why:null,paths:[]}}],
    ["a reading that is none",{film:{held:false,why:"re_encode_differs",paths:[]},figures:{largest_block:{...figure(1.22,2,[17]),reading:null}}}],
    ["a bound that is none",{film:{held:false,why:"re_encode_differs",paths:[]},figures:{largest_block:{...figure(1.22,2,[17]),bound:null}}}]])
    assert.ok(sentences(measured({within:false,...more})).startsWith(first+"The render is not within the bounds, and the record does not say where."),name);
  // A figure whose largest reading is above its bound is outside it, whether or not the record lists the frames
  // and whatever it says of the whole; where it lists none, that is said. A reading at its bound is within it.
  const above={largest_block:figure(2.8,2,[9,4]),mean_pixel:figure(1,1,[17]),flicker:figure(5,2,[1],[[0,0]])};
  for(const within of [false,true,null])
    assert.ok(sentences(measured({within,share:1.4,figures:above})).startsWith(first+"Outside its bound: "+WHAT.largest_block
      +" (its largest reading is above the bound; the record names no frame); "+WHAT.flicker+" (in 1 frame). The film"),String(within));
  assert.ok(sentences(measured({worst:"mean_pixel",share:1,figures:{mean_pixel:figure(1,1,[17])}})).startsWith(
    first+"Every figure of every frame is within its bound: the largest share of a bound that was used is 100% ("+WHAT.mean_pixel+")."));
  // A share above nothing never reads 0%.
  assert.ok(sentences(measured({share:0.0004,worst:"mean_pixel"})).includes("the largest share of a bound that was used is under 0.1% ("+WHAT.mean_pixel+")"));
  // A figure that was measured and is not held to its bound (a quick command's flicker) decides nothing: it is
  // never said to be outside its bound, however far above it reads and whatever ranges stand beside it; the
  // sentence is of the figures that are held, and names the one that is not, with the words the data brings.
  const WHY="a quick command's pictures may be a sample of the film's frames, and what changes between two frames that are not neighbours is no flicker";
  const quick=more=>measured({figures:{largest_block:figure(1.22,2,[17,18,3]),flicker:{...figure(7.5,3,[18,17]),unheld:"probe",why:WHY,...more}}});
  for(const more of [{},{outside:[[4,9]],frames_outside:6}])
    assert.ok(sentences(quick(more)).startsWith(first+"Every figure that is held to its bound is within it in every frame: the largest share of a bound that was used is 61% ("
      +WHAT.largest_block+"). Measured and not held to its bound, so that it decides nothing: "+WHAT.flicker+" ("+WHY+"). The film is what"),JSON.stringify(more));
  assert.ok(!sentences(quick()).includes("Outside its bound")&&!sentences(quick()).includes("Every figure of every frame"));
  assert.deepEqual(cells(table(quick({outside:[[4,9]],frames_outside:6}))),[[said("largest_block"),"1.22","2","61%","17, 18, 3","none"],
    [said("flicker"),"7.5","3","not held: "+WHY,"18, 17","not held"]]);
  // A code the data brings no words for: not held, and nothing more; a held figure beside it is outside its bound as ever.
  assert.deepEqual(cells(table(quick({unheld:"other",why:null}))).at(-1).slice(3),["not held","18, 17","not held"]);
  assert.ok(sentences(quick({unheld:"other",why:null})).includes("Measured and not held to its bound, so that it decides nothing: "+WHAT.flicker+". The film"));
  const both=measured({within:false,figures:{largest_block:figure(2.8,2,[9,4],[[4,9]]),flicker:{...figure(7.5,3,[18]),unheld:"probe",why:WHY}}});
  assert.ok(sentences(both).startsWith(first+"Outside its bound: "+WHAT.largest_block+" (in 6 frames). Measured and not held to its bound, so that it decides nothing: "+WHAT.flicker));
  // The figure the largest share is said of is one that is held; and what says nothing leaves a figure held.
  assert.ok(!sentences(measured({worst:"flicker",figures:{flicker:{...figure(7.5,3,[18]),unheld:"probe",why:WHY}}})).includes("the largest share"));
  for(const none of [null,undefined,"",0,false])
    assert.ok(sentences(measured({figures:{flicker:{...figure(7.5,3,[18]),unheld:none,why:WHY}}})).startsWith(first+"Outside its bound: "+WHAT.flicker+" (its largest reading"),String(none));
  // Whatever else stands there says that the figure is not held: one that is not held is never shown as one that is.
  for(const other of [true,7,["probe"],{code:"probe"},"nightly"])
    assert.ok(sentences(measured({figures:{flicker:{...figure(7.5,3,[18]),unheld:other}}})).includes("Measured and not held to its bound, so that it decides nothing: "+WHAT.flicker+". The film"),String(other));
  // No frame was measured: nothing is said to be within a bound, or outside one.
  assert.equal(sentences(measured({measured:0})),"No frame was measured. The film is what the original's encoder makes of these pictures. For the record, and deciding nothing: SSIM 0.999.");
  assert.equal(sentences(measured({measured:0,within:false,figures:above})),sentences(measured({measured:0})));
  // Pictures of another kind than the original's: each fact, the delivered code's first.
  assert.equal(sentences(unmeasured({facts:{pictures:[192,190],picture:["1920x1080","1280x720"],pix_fmt:["rgb48be","rgb24"]},film:{held:true,why:null,paths:[]}})),
    "No figure was measured, because the delivered code's render wrote pictures of another kind than the original's: 190 pictures where the original has 192; "
    +"pictures of 1280x720 where the original's are 1920x1080; the pixel format rgb24 where the original's is rgb48be.");
  assert.equal(sentences(unmeasured({facts:{readable:[true,false]},film:{held:false,why:"encoder_failed",paths:[]}})),
    "No figure was measured, because the delivered code's render wrote pictures of another kind than the original's: pictures that cannot be read. "
    +"The film is not held to be what the original's encoder makes of the delivered code's pictures: the original's encoder could not be run again on the delivered code's pictures.");
  // A fact is one only where its two values differ: a pair of two equal values names no difference.
  assert.equal(sentences(unmeasured({facts:{pictures:[192,192],picture:["1920x1080","1280x720"],pix_fmt:["rgb24","rgb24"],readable:[false,false]}})),
    "No figure was measured, because the delivered code's render wrote pictures of another kind than the original's: pictures of 1280x720 where the original's are 1920x1080.");
  assert.equal(sentences(unmeasured({facts:{pictures:[192,192],pix_fmt:["rgb24","rgb24"]}})),"What the comparison of the pictures found is not on record.");
  // A picture is missing; an input of the encoder changed.
  assert.equal(sentences(unmeasured({missing:["frames/0001.png","frames/0002.png"]})),
    "No figure was measured, because the delivered code's render did not write every picture the original's does. Missing (five are named at most): frames/0001.png, frames/0002.png.");
  assert.equal(sentences(unmeasured({film:{held:false,why:"input_changed",paths:["frames.txt","score.wav"]}})),
    "No figure was measured. The film is not held to be what the original's encoder makes of the delivered code's pictures: a file the encoder reads beside the pictures "
    +"is not the original's any more, so the encoder was not run again (frames.txt, score.wav).");
  // A why the page has no words for is said to be not on record, never shown as it stands; and a record that says nothing says so.
  assert.ok(sentences(unmeasured({film:{held:false,why:"/srv/private",paths:[7,null]}})).endsWith("pictures: why is not on record."));
  assert.ok(sentences(unmeasured({film:{held:false,why:"constructor",paths:[]}})).endsWith("pictures: why is not on record."));
  for(const none of [unmeasured(),{output:"out/film.mp4"},{output:"out/film.mp4",figures:"none",film:"held",facts:[1,2],missing:"all",similarity:7}])
    assert.equal(sentences(none),"What the comparison of the pictures found is not on record.");
});

test("a frame is shown with the original's picture and the delivered code's side by side, in one place to switch between, and their difference",()=>{
  const found=view(shown(17));
  assert.deepEqual([found.tag,found.dataset.productFrame],["figure","17"]);
  const [caption,pair,flip,difference]=found.children;
  assert.equal(caption.text,"Frame 17 · one of the frames where this read highest: "+WHAT.largest_block);
  // Side by side: the original's first.
  assert.deepEqual(pair.children.map(box=>[box.children[0].text,box.children[1].tag,box.children[1].src,box.children[1].alt]),[
    ["The original's render","img",FOLDER+"frame-17-original.png","The original's render, frame 17"],
    ["The delivered code's render","img",FOLDER+"frame-17-candidate.png","The delivered code's render, frame 17"]]);
  // In one place: the original's is shown, and the button switches to the delivered code's and back.
  const [button,first,second]=flip.children;
  assert.deepEqual([button.tag,button.type,button.text],["button","button","Switch between the two pictures"]);
  assert.deepEqual([first.children[1].src,second.children[1].src],[FOLDER+"frame-17-original.png",FOLDER+"frame-17-candidate.png"]);
  assert.deepEqual([Boolean(first.hidden),Boolean(second.hidden)],[false,true]);
  button.onclick();
  assert.deepEqual([first.hidden,second.hidden],[true,false]);
  button.onclick();
  assert.deepEqual([first.hidden,second.hidden],[false,true]);
  // The difference says by how much it was multiplied.
  assert.deepEqual([difference.children[0].text,difference.children[1].src],["The difference of the two pictures, multiplied by 32",FOLDER+"frame-17-difference.png"]);
  for(const gain of [null,0,-8,"32",undefined])
    assert.equal(view(shown(17,{gain})).children[3].children[0].text,"The difference of the two pictures, made brighter",String(gain));
  // The figure a frame is among the worst of is said in the output's words for it, and not at all where the output
  // did not measure it.
  assert.equal(view(shown(17,{figure:"flicker"})).children[0].text,"Frame 17 · one of the frames where this read highest: "+WHAT.flicker);
  for(const name of ["psnr","/srv/private",null,7])assert.equal(view(shown(17,{figure:name})).children[0].text,"Frame 17",String(name));
  // Every picture is one of the report's own site, by the one form of path a report gives a picture: a frame one of
  // whose paths is anything else is not shown at all, and no other value is ever the source of a picture.
  for(const path of ["https://elsewhere.example/frame-17-original.png","//elsewhere.example/x.png","/srv/private/frame-17-original.png","data:image/png;base64,AAAA",
    "javascript:alert(1)","evidence/film/0123456789abcdef/../../../private.png","evidence/film/0123456789abcdef/frame-17-original.png?x=1",
    "evidence/Film/0123456789abcdef/frame-17-original.png","evidence/film/0123456789abcde/frame-17-original.png","evidence/film/0123456789abcdef/frame-17-other.png",
    "evidence/film/0123456789abcdef/frame-17-original.jpg","../evidence/film/0123456789abcdef/frame-17-original.png",null,7,["x"]])
    for(const side of ["original","candidate","difference"]) {
      assert.equal(view(shown(17,{[side]:path})),null,side+" "+String(path));
      assert.ok(!all(part(measured({frames:[shown(17,{[side]:path})]}))).some(node=>node.tag==="img"),side+" "+String(path));
    }
  for(const frame of [null,"17",-1,1.5,undefined])assert.equal(view(shown(17,{frame})),null,String(frame));
  assert.equal(view(null),null);
});

test("the frames whose pictures a report names and does not show are counted, by why",()=>{
  assert.equal(notShown(measured()),"");
  assert.equal(notShown(measured({left_out:{changed:1,unreadable:0,too_large:0}})),
    "The pictures of 1 frame are not shown: 1 because the files in the job were not the ones the comparison recorded any more.");
  assert.equal(notShown(measured({left_out:{changed:1,unreadable:2,too_large:1}})),
    "The pictures of 4 frames are not shown: 1 because the files in the job were not the ones the comparison recorded any more; "
    +"2 because the files were no pictures a report can hold; 1 because the pictures did not fit the report.");
  for(const none of [undefined,null,{},{changed:"1",unreadable:-1,too_large:0.5,private:3}])assert.equal(notShown(measured({left_out:none})),"",JSON.stringify(none));
});

test("the copy of a report that is made for publication shows no picture and says in the frames' place where the pictures are",()=>{
  // (The count is of the frames the comparison wrote pictures of: the report the job keeps may show fewer.)
  const away=count=>"The pictures the comparison wrote of "+count+" are not in this copy of the report, which is the one made for publication: a report that is published holds no picture of the film. "
    +"The report the job keeps on the machine it ran on shows them, or says why it does not show one.";
  const copy=part(measured({frames:[],not_published:2}));
  assert.deepEqual(copy.children.map(node=>node.tag),["h4","p","table","p"]);
  assert.equal(copy.children[3].text,away("2 frames"));
  assert.equal(part(measured({frames:[],not_published:1})).children[3].text,away("1 frame"));
  assert.ok(!all(copy).some(node=>["img","figure","button"].includes(node.tag)));
  // The frames are named by their numbers as in the report the job keeps: the sentences and the table are the same.
  assert.equal(copy.children[1].text,sentences(measured()));
  assert.deepEqual(cells(copy.children[2]),cells(table(measured())));
  // What its rows name in another way is counted beside it, as in the report the job keeps.
  const both=part(measured({frames:[],not_published:1,left_out:{changed:0,unreadable:2,too_large:0}}));
  assert.deepEqual(both.children.slice(3).map(node=>node.text),[away("1 frame"),"The pictures of 2 frames are not shown: 2 because the files were no pictures a report can hold."]);
  // A copy that left none out, and a report that is no such copy, say nothing of it.
  for(const none of [0,undefined,null,-1,1.5,"2",true])
    assert.equal(part(measured({frames:[],not_published:none})).children.at(-1).text,"No picture of a frame is on record for this file.",String(none));
  assert.ok(!texts(part(measured())).some(text=>text.includes("made for publication")));
});

test("the frames stand after what the mode's own table says and before what the job counted, output by output, and a report without the record shows none",()=>{
  const second=measured({output:"out/trailer.mp4",frames:[],left_out:{changed:2,unreadable:0,too_large:0}});
  const outputs=[measured(),second,unmeasured({output:"out/other.mp4",missing:["frames/1.png"]})];
  const whole=block(product(outputs,{candidate_difference:{frames_differing:5}}));
  const index=whole.children.findIndex(node=>node.id==="report-product-evidence");
  // After the declared commands, before what the job counted of the film itself and before the code size.
  assert.equal(whole.children[index-1].id,"report-product-commands");
  assert.deepEqual(whole.children.slice(index+1,index+4).map(node=>node.text ?? node.id),
    ["The delivered code · what the job counted of its differences","report-product-difference","Code size"]);
  assert.equal(block(product(outputs)).children[index+1].text,"Code size");
  // Where the mode has a table of its own, the frames stand after what it says.
  const within=block(product(outputs,{match:"tolerance",candidate_difference:{frames_differing:5}}));
  const after=within.children.findIndex(node=>node.id==="report-product-evidence");
  assert.deepEqual(within.children.slice(after-2,after).map(node=>node.text),["Tolerance · what a pass within tolerance was held to","No render passed within tolerance: no tolerance was used."]);
  assert.equal(within.children[after+1].text,"The delivered code · what the job counted of its differences");
  const evidence=whole.children[index];
  assert.equal(evidence.children[0].text,"Frames · where the delivered code's pictures differ most from the original's");
  assert.ok(evidence.children[1].text.includes("the first being 0")&&evidence.children[1].text.endsWith("nothing here confirms or decides anything."));
  const parts=evidence.children.slice(2);
  assert.deepEqual(parts.map(found=>[found.dataset.productCommand,found.dataset.productOutput,found.children[0].text]),[
    ["film","out/film.mp4","film · out/film.mp4"],["film","out/trailer.mp4","film · out/trailer.mp4"],["film","out/other.mp4","film · out/other.mp4"]]);
  // A measured output: its sentences, its table, a line on what follows, its frames.
  assert.deepEqual(parts[0].children.map(node=>node.tag),["h4","p","table","p","figure","figure","figure"]);
  assert.equal(parts[0].children[1].text,sentences(measured()));
  assert.deepEqual([parts[0].children[2].id,parts[1].children[2].id],["report-product-frames-1","report-product-frames-2"]);
  assert.equal(parts[0].children[3].text,"Of each frame below: the original's picture and the delivered code's side by side, then the two in one place to switch between, then their difference.");
  assert.deepEqual(parts[0].children.slice(4).map(found=>found.dataset.productFrame),["17","18","3"]);
  // One whose pictures were left out says how many and why; one that was not measured has its sentences alone.
  assert.deepEqual(parts[1].children.map(node=>node.tag),["h4","p","table","p"]);
  assert.equal(parts[1].children[3].text,"The pictures of 2 frames are not shown: 2 because the files in the job were not the ones the comparison recorded any more.");
  assert.deepEqual(parts[2].children.map(node=>node.tag),["h4","p"]);
  // A measured output of which no picture is on record says so.
  assert.equal(part(measured({frames:[]})).children.at(-1).text,"No picture of a frame is on record for this file.");
  // A comparison that could not write its pictures: that is said in the frames' place, in the page's own words,
  // and only where the report's data says so by a plain yes.
  assert.equal(part(measured({frames:[],unwritten:true})).children.at(-1).text,"The comparison could not write the pictures of this file's worst frames, so none is shown here.");
  for(const none of [false,null,"/srv/private/evidence: No space left on device",1,{}])
    assert.equal(part(measured({frames:[],unwritten:none})).children.at(-1).text,"No picture of a frame is on record for this file.",String(none));
  assert.ok(!texts(part(measured({unwritten:true}))).some(text=>text.startsWith("The comparison could not write")));
  // Every source of a picture in the block is a picture of the report's own site.
  const sources=all(whole).filter(node=>node.tag==="img").map(node=>node.src);
  assert.equal(sources.length,3*5);
  for(const source of sources)assert.match(source,/^evidence\/film\/0123456789abcdef\/frame-(17|18|3)-(original|candidate|difference)\.png$/);
  // No record, an empty one, one of another shape: the block is the one a report always had.
  const plain=block(product(null));
  for(const none of [null,undefined,{},{commands:[]},{commands:[{id:"film",outputs:[]}]},{commands:[{id:"film",outputs:[null,"out/film.mp4",{output:7}]}]},"evidence",[measured()]]) {
    assert.deepEqual(texts(block(product(null,{evidence:none}))),texts(plain),JSON.stringify(none));
    assert.equal(frames(product(null,{evidence:none})),null);
  }
  assert.ok(!all(plain).some(node=>node.tag==="img" || node.id==="report-product-evidence" || node.id==="report-product-lines" || node.id==="report-product-repeated"));
});

test("the lines of the original that never ran are said over all units and unit by unit, and a unit that was not counted is not measured",()=>{
  const text=value=>lines(value).children[1].text,units=value=>lines(value).children.find(node=>node.tag==="table") ?? null;
  assert.equal(text(COVERAGE),
    "While the command film rendered the original, 840 of its 5,120 lines that hold code never ran (16.4%). They were counted on the original, before any author "
    +"changed it: the share says how much of a unit no render ran, not how much the job removed.");
  assert.ok(text({...COVERAGE,commands:["film","trailer"]}).startsWith("While the commands film, trailer rendered the original, 840 of"));
  for(const none of [{commands:[],counted:null,never:null,units:[]},{counted:0,never:0},{counted:5120,never:null},{}])
    assert.ok(text(none).startsWith("While the declared commands rendered the original, how many of its lines that hold code never ran was not measured."),JSON.stringify(none));
  assert.deepEqual(columns(units(COVERAGE)),["Unit","Files","Files the counts speak of","Lines that hold code","Never ran","Share that never ran"]);
  assert.deepEqual(cells(units(COVERAGE)),[["unit-scene-a","4","3","900","200","22.2%"],["unit-driver","2","0","not measured","not measured","not measured"]]);
  // Never 0% for a unit the counts say nothing of, whatever its other numbers are; a count that is none is a dash.
  assert.deepEqual(cells(units({units:[{id:"a",files:1,spoken:null,counted:10,never:0},{id:"b",files:1,spoken:1,counted:0,never:0},
    {id:"c",files:1,spoken:1,counted:10,never:null},{id:"d",files:null,spoken:2,counted:10,never:0}]})),
    [["a","1","—","not measured","not measured","not measured"],["b","1","1","not measured","not measured","not measured"],["c","1","1","10","—","—"],["d","—","2","10","0","0%"]]);
  assert.equal(units({units:[]}),null);
  // Counts that do not add up (more lines that never ran than lines that hold code) are not measured, never a share
  // above the whole; and where a line never ran, the share never reads 0%.
  assert.deepEqual(cells(units({units:[{id:"a",files:1,spoken:1,counted:10,never:25},{id:"b",files:1,spoken:1,counted:10,never:10},{id:"c",files:3,spoken:3,counted:40000,never:1}]})),
    [["a","1","1","not measured","not measured","not measured"],["b","1","1","10","10","100%"],["c","3","3","40,000","1","under 0.1%"]]);
  assert.ok(text({counted:10,never:25}).startsWith("While the declared commands rendered the original, how many of its lines that hold code never ran was not measured."));
  assert.ok(text({counted:40000,never:1}).includes("1 of its 40,000 lines that hold code never ran (under 0.1%)."));
  assert.ok(text({counted:40000,never:0}).includes("0 of its 40,000 lines that hold code never ran (0%)."));
  assert.ok(text({counted:1000,never:1}).includes("1 of its 1,000 lines that hold code never ran (0.1%)."));
  // The section stands after the units, and only where the delivery has the record.
  const whole=block(product(null,{coverage:COVERAGE}));
  const index=whole.children.findIndex(node=>node.id==="report-product-lines");
  assert.equal(whole.children[index-1].id,"report-product-units");
  assert.deepEqual(whole.children[index].children.map(node=>[node.tag,node.id ?? null]),[["h3",null],["p",null],["table","report-product-coverage"]]);
  assert.equal(whole.children[index].children[0].text,"Lines of the original that never ran");
  assert.equal(whole.children[index+1].text,"Not held");
  for(const none of [null,undefined,"not measured",0,[COVERAGE]])assert.equal(lines(none),null,String(none));
});

test("the repeated passages are said group by group with how each ended",()=>{
  const text=value=>repeated(value).children[1].text,groups=value=>repeated(value).children.find(node=>node.tag==="table") ?? null;
  assert.equal(text(PASSAGES),
    "The job found 3 groups of passages that files of two or more units repeat: 2 kept (the passages are in one shared file now), 1 put back as it was (the job took "
    +"the change away again because it altered the product), 0 unchanged (the files are as they were found: the author changed nothing, or what it handed in was refused); "
    +"1 sent back to its author at least once. A group can be put back without having been sent back to its author. Of 812,345 characters of the units' files (outside white "
    +"space, comments and blank lines), 143,210 stand in repeated passages; one copy of each passage would take away 70,123 at most, an upper estimate and no result. "
    +"4 repeated passages are in no group. Tokens of the groups' files with their shared files, before the layer of the groups and when it was settled: 120,345 → 113,210.");
  // The words are the record's (product_result.passages): they say nothing of how often or when a group is sent
  // back, and never that a group that was put back had been sent back or repaired.
  for(const never of ["no repair helped","twice","left unchanged by"])assert.ok(!text(PASSAGES).includes(never),never);
  assert.ok(text({...PASSAGES,reverted:2,sent_back:0}).includes("2 put back as they were (the job took the change away again because it altered the product), 0 unchanged"));
  assert.ok(text({...PASSAGES,reverted:2,sent_back:0}).includes("0 sent back to their author at least once. A group can be put back without having been sent back to its author."));
  // A job that looked and found none; one that ended inside the step; one without a tokenizer.
  assert.equal(text({...PASSAGES,found:0,groups:[]}),"The job looked for passages that files of two or more units repeat, and found no group of them.");
  assert.ok(text({...PASSAGES,settled:false,tokens:null}).startsWith(
    "The job found 3 groups of passages that files of two or more units repeat, and ended before the step was settled: how each group ended is not on record. Of 812,345"));
  assert.ok(!text({...PASSAGES,tokens:null,left_out:0}).includes("Tokens")&&!text({...PASSAGES,tokens:null,left_out:0}).includes("in no group"));
  // A group's tokens are of the moment the layer of the groups was settled, not of the delivery: the columns and
  // the line over the table name that moment.
  assert.deepEqual(columns(groups(PASSAGES)),["Group","Units","Shared file","Files","Repeated characters","One copy would take away at most","Ended","Repairs",
    "Tokens before the layer","Tokens when the layer was settled"]);
  assert.ok(repeated(PASSAGES).children[2].text.endsWith("They were counted when the layer of the groups was settled, and a group that was put back counts what it counted before: "
    +"the units' rows above are of the delivered code."));
  assert.deepEqual(cells(groups(PASSAGES)),[
    ["passages-1","unit-a (host), unit-b","src/shared_1.h","2","5,123","2,400","kept","0","4,100","3,300"],
    ["passages-2","unit-a (host), unit-b","src/shared_2.h","2","5,123","2,400","put back","2","—","—"],
    ["passages-3","unit-a (host), unit-b","src/shared_3.h","2","5,123","2,400","kept","1","4,100","3,300"]]);
  // A group that has no state yet, or one the page has no word for, has a dash: no value is shown as it stands.
  assert.deepEqual(cells(groups({groups:[group(1,{state:null,units:[],host:null,file:null,files:[],repeated:null,saves:null,repairs:null,tokens:null}),
    group(2,{state:"/srv/private"})]})).map(row=>[row[1],row[2],row[3],row[6]]),[["—","—","—","—"],["unit-a (host), unit-b","src/shared_2.h","2","—"]]);
  assert.equal(groups({groups:[]}),null);
  // A report names the first fifty units and files of a group and states beside each list how many the group has:
  // the page says that number, never the length of the list, and says that the units named are the first.
  const fifty=Array.from({length:50},(_,number)=>"unit-"+number),many=Array.from({length:50},(_,number)=>"src/"+number+".c");
  const large=cells(groups({groups:[group(1,{units:fifty,units_count:1200,host:"unit-0",files:many,files_count:120})]}))[0];
  assert.equal(large[1],"unit-0 (host), "+fifty.slice(1).join(", ")+" (the first 50 of 1,200 are named)");
  assert.equal(large[3],"120");
  // A list that was not cut says nothing more; a number that is none, or less than the names listed, is not said.
  for(const [name,more] of [["as many",{units_count:2,files_count:2}],["none",{}],["no number",{units_count:"1200",files_count:null}],["a part",{units_count:2.5,files_count:1.5}],
    ["less than listed",{units_count:1,files_count:1}],["below nothing",{units_count:-1,files_count:-1}]])
    assert.deepEqual(cells(groups({groups:[group(1,more)]}))[0].slice(1,4),["unit-a (host), unit-b","src/shared_1.h","2"],name);
  assert.deepEqual(cells(groups({groups:[group(1,{units:[],units_count:7,files:[],files_count:7})]}))[0].slice(1,4),["—","src/shared_1.h","7"]);
  // The section stands after the lines that never ran and before what is not held; groups a report does not list are counted.
  const whole=block(product(null,{coverage:COVERAGE,passages:{...PASSAGES,groups_not_listed:3}}));
  const index=whole.children.findIndex(node=>node.id==="report-product-repeated");
  assert.equal(whole.children[index-1].id,"report-product-lines");
  assert.equal(whole.children[index+1].text,"Not held");
  assert.deepEqual(whole.children[index].children.map(node=>node.tag),["h3","p","p","table","p"]);
  assert.equal(whole.children[index].children[0].text,"Repeated passages");
  assert.equal(whole.children[index].children.at(-1).text,"3 more groups are not listed.");
  // A job that found none has its sentence and no table; one that never took the step has no section.
  assert.deepEqual(repeated({...PASSAGES,found:0,groups:[]}).children.map(node=>node.tag),["h3","p"]);
  for(const none of [null,undefined,"none",0,[PASSAGES]])assert.equal(repeated(none),null,String(none));
});
