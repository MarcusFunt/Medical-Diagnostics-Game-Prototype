import test from "node:test";
import assert from "node:assert/strict";
import { parseClinicalProgress, progressSegments } from "./learning-progress.mjs";

const metrics=()=>({completed:1,diagnostic_accuracy:{correct:1,appropriate_uncertainty:0,partial:0,incorrect:0,not_assessed:0},
  evidence_binding:{supported:0,partial:0,insufficient:1,none_cited:0,not_assessed:0},
  test_selection:{core_released:0,incomplete:1,not_assessed:0}});
const sample=()=>({schema:"clinical-learning-progress/1",counts:{active_clinical:1,restore_blocked:1,engineering:0},
  overall:metrics(),by_family:[{id:"adult-cardiorenal-v13",...metrics()}],by_practice:[{id:"focused",...metrics()}]});

test("valid progress keeps distinct dimensions and no case identity",()=>{
  const data=sample();
  assert.deepEqual(parseClinicalProgress(data),data);
  assert.equal(parseClinicalProgress(data).overall.diagnostic_accuracy.correct,1);
  assert.equal(parseClinicalProgress(data).overall.evidence_binding.supported,0);
});
test("malformed optional summary is never converted to zero performance",()=>{
  for(const edit of [
    x=>x.overall.diagnostic_accuracy.correct=0,
    x=>x.by_family[0].completed=2,
    x=>x.by_practice[0].test_selection.incomplete=-1,
    x=>x.by_family[0].id="personal case text",
    x=>x.by_family[0].case_id="private",
    x=>x.counts.active_clinical=0.5,
    x=>x.overall.evidence_binding.not_assessed=Infinity,
    x=>x.by_practice.push(structuredClone(x.by_practice[0])),
    x=>x.by_family=[],
    x=>x.schema="future"
  ]){
    const data=sample();edit(data);assert.equal(parseClinicalProgress(data),null);
  }
  assert.equal(parseClinicalProgress(undefined),null);
  assert.equal(parseClinicalProgress(null),null);
});

test("focused judgment progress accepts only the version-pinned public format IDs",()=>{
 for(const name of ["adrenal","thyroid","nutrition"]){
  const data=sample();data.by_practice[0].id=`focused-judgment/${name}/1`;
  assert.deepEqual(parseClinicalProgress(data),data);
 }
 for(const id of ["focused-judgment/unknown/1","focused-judgment/thyroid/2","focused-judgment/thyroid/1/secret"]){
  const data=sample();data.by_practice[0].id=id;assert.equal(parseClinicalProgress(data),null);
 }
});

test("progress segment geometry is proportional, bounded and independent of CSS inline styles",()=>{
 const bars=progressSegments({correct:2,appropriate_uncertainty:1,partial:0,incorrect:1,not_assessed:0},4);
 assert.deepEqual(bars,[{key:"correct",start:0,width:50},{key:"appropriate_uncertainty",start:50,width:25},{key:"incorrect",start:75,width:25}]);
 assert.deepEqual(progressSegments({correct:1,incorrect:2},4),[]);
 assert.deepEqual(progressSegments({correct:1,incorrect:-1},0),[]);
 assert.deepEqual(progressSegments({correct:0},0),[]);
 assert.deepEqual(progressSegments({correct:Infinity},1),[]);
});
