import test from "node:test";
import assert from "node:assert/strict";
import { measurementHistory, scatterGeometry } from "./measurement-history.mjs";

const measurement=(name,value,unit="µmol/L")=>({name,value,unit,reference:"illustrative"});
const item=(id,source,recorded,measurements,extra={})=>({
  id, kind:"investigation", label:"Chemistry panel", source_ms:source, at_ms:recorded,
  acquisition:{method:"authored-chemistry/1",acquisition_id:id,source_ms:source,source_revision:1},
  body:{measurements}, ...extra
});
const historical=(id,source,recorded,value,days=42)=>item(id,source,recorded,
  [],{label:"Prior creatinine record",acquisition:undefined,
    body:{collection_context:{kind:"historical_chart",days_before_encounter:days},
      measurements:[measurement("Prior serum creatinine",value)]}});

test("groups actual released readings by analyte and exact unit, sorted by collection time",()=>{
  const early=item("early",300000,900000,[measurement("Creatinine",82)]);
  const late=item("late",600000,700000,[measurement("Creatinine",90)]);
  const other=item("other",400000,800000,[measurement("Creatinine",1.01,"mg/dL")]);
  const future=item("future",900000,1200000,[measurement("Creatinine",99)]);
  const all=[late,early,other,future];
  const before=structuredClone(all);
  const groups=measurementHistory(all,1000000);
  assert.deepEqual(all,before);
  assert.equal(groups.length,1);
  assert.equal(groups[0].name,"Creatinine");assert.equal(groups[0].unit,"µmol/L");
  assert.deepEqual(groups[0].current.map(x=>[x.evidenceId,x.sourceMs,x.value]),[["early",300000,82],["late",600000,90]]);
  assert.equal(groups[0].mixedMethods,false);
});

test("historical record stays separate from the encounter clock and repeated retrieval is deduplicated",()=>{
  const chart1=historical("chart1",300000,900000,75,42);
  const chart2=historical("chart2",900000,1800000,75,42);
  const current=item("current",300000,900000,[measurement("Creatinine",102)]);
  const missing=item("missing",1000000,1900000,[],{body:{collection_context:{kind:"historical_chart",days_before_encounter:null},findings:["No prior result"]}});
  const [g]=measurementHistory([chart2,missing,current,chart1],2000000);
  assert.equal(g.name,"Creatinine");
  assert.equal(g.current.length,1);
  assert.equal(g.historical.length,1);
  assert.equal(g.historical[0].daysBefore,42);
  assert.equal(g.historical[0].value,75);
  assert.deepEqual(g.historical[0].evidenceIds,["chart1","chart2"]);
  assert.equal(scatterGeometry(g.current),null);
  assert.deepEqual(measurementHistory([chart1,chart2],2000000),[]);
  assert.deepEqual(measurementHistory([current,historical("bad",300000,900000,75,-1)],2000000),[]);
  const wrongUnit=historical("wrong",300000,900000,0.8,42);
  wrongUnit.body.measurements[0].unit="mg/dL";
  assert.deepEqual(measurementHistory([current,wrongUnit],2000000),[]);
});

test("ignores invalid, future, conflicting duplicates, unmodeled contexts and noninvestigation data",()=>{
  const valid=item("valid",1,2,[measurement("Sodium",140,"mmol/L")]);
  const second=item("second",2,3,[measurement("Sodium",142,"mmol/L")]);
  const bad=[
    item("dup",2,3,[measurement("Sodium",143,"mmol/L")]),
    item("dup",4,5,[measurement("Sodium",148,"mmol/L")]),
    item("future",5,11,[measurement("Sodium",145,"mmol/L")]),
    item("backward",5,4,[measurement("Sodium",145,"mmol/L")]),
    item("bool",3,4,[measurement("Sodium",true,"mmol/L")]),
    item("null",3,4,[measurement("Sodium",null,"mmol/L")]),
    item("nan",3,4,[measurement("Sodium",NaN,"mmol/L")]),
    item("ambiguous",3,4,[measurement("Sodium",140,"mmol/L"),measurement("Sodium",142,"mmol/L")]),
    item("interview",3,4,[measurement("Sodium",140,"mmol/L")],{kind:"interview"}),
    item("context",3,4,[],{body:{collection_context:{kind:"unknown"},measurements:[measurement("Sodium",140,"mmol/L")]}}),
    historical("badprior",3,4,99,-2),
    null
  ];
  const [g]=measurementHistory([valid,...bad,second],10);
  assert.deepEqual(g.current.map(x=>x.evidenceId),["valid","second"]);
  assert.deepEqual(measurementHistory([valid],10),[]);
  assert.deepEqual(measurementHistory([valid,second],NaN),[]);
});

test("keeps legitimate negative and zero values and identifies varied methods and same-time samples",()=>{
  const a=item("first",100,900,[measurement("Anion gap",-1,"mmol/L")]);
  const b=item("second",100,900,[measurement("Anion gap",0,"mmol/L")],
       {acquisition:{method:"fictional-lab-variation/1:chemistry"}});
  const c=item("third",200,900,[measurement("Anion gap",2,"mmol/L")]);
  const [g]=measurementHistory([a,b,c],900);
  assert.deepEqual(g.current.map(x=>x.value),[-1,0,2]);
  assert.equal(g.mixedMethods,true);
  assert.equal(g.distinctTimes,2);
  assert.equal(scatterGeometry(g.current.slice(0,2)),null);
  const geo=scatterGeometry(g.current);
  assert.equal(geo.points.length,3);
  assert.equal(geo.points[0].x,geo.points[1].x);
  assert.ok(geo.points[0].y>geo.points[1].y && geo.points[1].y>geo.points[2].y);
  assert.ok(geo.points[2].x>geo.points[0].x);
});

test("constant-value scatter keeps finite coordinates and contains all current samples",()=>{
  const [g]=measurementHistory([
    item("a",0,10,[measurement("MCV",88,"fL")]),
    item("b",10,10,[measurement("MCV",88,"fL")])
  ],10);
  const geo=scatterGeometry(g.current);
  assert.ok(geo.minimum<88 && geo.maximum>88);
  assert.ok(geo.points.every(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)));
  assert.equal(geo.points[0].y,geo.points[1].y);
  assert.equal(geo.startMs,0);assert.equal(geo.endMs,10);
});

test("selected comparison binds exact released acquisition identities and actual collection time",async()=>{
 const model=await import("./measurement-history.mjs");
 assert.equal(typeof model.measurementChange,"function");
 const [g]=measurementHistory([
  item("first",100,900,[measurement("Creatinine",80)]),
  item("second",200,300,[measurement("Creatinine",100)])
 ],900);
 assert.deepEqual(model.defaultMeasurementPair(g),{baselineId:"first",followupId:"second"});
 const delta=model.measurementChange(g,"first","second");
 assert.equal(delta.status,"comparable");
 assert.equal(delta.absoluteDelta,20);assert.equal(delta.percentDelta,25);assert.equal(delta.elapsedMs,100);
 assert.equal(delta.baseline.evidenceId,"first");assert.equal(delta.followup.evidenceId,"second");
 assert.equal(model.measurementChange(g,"second","first").reason,"followup_not_later");
 assert.equal(model.measurementChange(g,"first","first").reason,"same_sample");
 assert.equal(model.measurementChange(g,"missing","second").reason,"select_two_samples");
});

test("rejects unknown, duplicate acquisition IDs, mixed methods and same collection-time pairs",async()=>{
 const model=await import("./measurement-history.mjs");
 const [group]=measurementHistory([
  item("a",100,900,[measurement("Creatinine",80)]),
  item("b",100,900,[measurement("Creatinine",81)]),
  item("c",200,900,[measurement("Creatinine",90)],{acquisition:{method:"different-method",acquisition_id:"c",source_ms:200}}),
  item("d",300,900,[measurement("Creatinine",95)],{acquisition:{method:"authored-chemistry/1",acquisition_id:"a",source_ms:300}}),
  item("e",400,900,[measurement("Creatinine",96)],{acquisition:undefined}),
  item("f",500,900,[measurement("Creatinine",97)],{acquisition:{method:"authored-chemistry/1",acquisition_id:"f",source_ms:501}})
 ],900);
 assert.deepEqual(model.defaultMeasurementPair(group),{baselineId:"",followupId:""});
 assert.equal(model.measurementChange(group,"a","b").reason,"followup_not_later");
 assert.equal(model.measurementChange(group,"a","c").reason,"different_method_or_panel");
 assert.equal(model.measurementChange(group,"a","d").reason,"same_acquisition");
 assert.equal(model.measurementChange(group,"a","e").reason,"identity_or_method_unknown");
 assert.equal(model.measurementChange(group,"a","f").reason,"identity_or_method_unknown");
 const [history]=measurementHistory([historical("chart",100,150,80),item("current",200,300,[measurement("Creatinine",90)])],900);
 assert.deepEqual(model.defaultMeasurementPair(history),{baselineId:"",followupId:""});
 assert.equal(model.measurementChange(history,"chart","current").reason,"select_two_samples");
});

test("zero and negative baseline do not manufacture a percent change",async()=>{
 const model=await import("./measurement-history.mjs");
 const [g]=measurementHistory([
  item("first",100,900,[measurement("Anion gap",0,"mmol/L")]),
  item("second",200,900,[measurement("Anion gap",-1,"mmol/L")]),
  item("third",300,900,[measurement("Anion gap",2,"mmol/L")])
 ],900);
 assert.equal(model.measurementChange(g,"first","third").percentDelta,null);
 assert.equal(model.measurementChange(g,"second","third").absoluteDelta,3);
 assert.equal(model.measurementChange(g,"second","third").percentDelta,null);
});
