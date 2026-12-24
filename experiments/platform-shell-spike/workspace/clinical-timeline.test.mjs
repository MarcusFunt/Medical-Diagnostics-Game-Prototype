import test from "node:test";
import assert from "node:assert/strict";
import { timelineEntries, timelineFilter } from "./clinical-timeline.mjs";

const clinical={investigations:[{id:"cbc",label:"Full blood count"},{id:"prior",label:"Prior creatinine"}],orders:[
  {order_id:"o1",test_id:"cbc",status:"released",ordered_at_ms:0,release_at_ms:900000,evidence_id:"e2"},
  {order_id:"o2",test_id:"prior",status:"processing",ordered_at_ms:300000,release_at_ms:1200000}],evidence:[
  {id:"e1",kind:"interview",label:"Patient report",at_ms:0,source_ms:0,body:{question:"How do you feel?",answer:"Tired."}},
  {id:"e2",kind:"investigation",label:"Full blood count",at_ms:900000,source_ms:300000,body:{measurements:[]}},
  {id:"e3",kind:"examination",label:"General appearance",at_ms:300000,source_ms:300000,body:{findings:[]}}]};

test("timeline distinguishes recorded orders, source observations and released reports",()=>{
 const rows=timelineEntries(clinical,900000);
 assert.deepEqual(rows.map(x=>x.kind),["release","collection","order","examination","order","interview"]);
 assert.equal(rows[0].atMs,900000);assert.equal(rows[1].atMs,300000);
 assert.equal(rows[1].evidenceId,"e2");assert.equal(rows[2].status,"processing");assert.equal(rows[2].expectedAtMs,1200000);
 assert.ok(rows.every(x=>x.atMs<=900000));
 assert.ok(!rows.some(x=>x.kind==="collection"&&x.evidenceId==="o2"));
 assert.equal(rows.find(r=>r.kind==="interview").preview,"How do you feel?");
});
test("historical record chart-check time is not misrepresented as sample collection",()=>{
 const rows=timelineEntries({investigations:[],orders:[],evidence:[{id:"prior",kind:"investigation",label:"Prior creatinine",source_ms:300000,at_ms:900000,body:{collection_context:{kind:"historical_chart",days_before_encounter:20}}}]},900000);
 assert.deepEqual(rows.map(x=>x.kind),["release","chart_review"]);
 assert.ok(!rows.some(x=>x.kind==="collection"));assert.equal(rows[1].historicalDaysBefore,20);
});
test("malformed or future claims, duplicate IDs and missing reports never manufacture observations",()=>{
 const bad={investigations:[],orders:[{order_id:"bad",test_id:"x",status:"released",ordered_at_ms:999999,release_at_ms:1000000}],evidence:[
   {id:"future",kind:"investigation",label:"F",source_ms:1,at_ms:1000000},
   {id:"invalid",kind:"investigation",label:"M",source_ms:20,at_ms:10},
   {id:"dup",kind:"examination",label:"X",source_ms:0,at_ms:0},
   {id:"dup",kind:"examination",label:"Y",source_ms:0,at_ms:0}]};
 const rows=timelineEntries(bad,900000);assert.deepEqual(rows,[]);
 assert.deepEqual(timelineEntries(clinical,-1),[]);
});
test("timeline filters never mutate records or display results not yet released",()=>{
 const rows=timelineEntries(clinical,900000),copy=structuredClone(rows);
 assert.equal(timelineFilter(rows,"investigation").length,4);assert.equal(timelineFilter(rows,"interview").length,1);
 assert.deepEqual(timelineFilter(rows,"all"),rows);assert.deepEqual(rows,copy);
 assert.deepEqual(timelineFilter(rows,"unknown"),[]);
});


test("cancelled investigation has a real cancellation event but no fabricated collection",()=>{
 const menu={investigations:[{id:"cbc",label:"Full blood count"}],orders:[{order_id:"o",test_id:"cbc",status:"cancelled",ordered_at_ms:0,release_at_ms:900000,cancelled_at_ms:1000}],evidence:[]};
 const rows=timelineEntries(menu,900000);assert.deepEqual(rows.map(x=>x.kind),["cancellation","order"]);
 assert.equal(rows[0].atMs,1000);assert.equal(rows[1].status,"cancelled");assert.equal(rows[1].expectedAtMs,undefined);
 assert.equal(timelineFilter(rows,"investigation").length,2);
});
