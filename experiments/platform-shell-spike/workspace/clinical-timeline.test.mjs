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

test("a committed capture appears once before and after release; pending has no evidence link",()=>{
 const pending={investigations:[{id:"cbc",label:"Full blood count"}],orders:[{order_id:"o",test_id:"cbc",status:"processing",ordered_at_ms:0,release_at_ms:900000,captured_at_ms:300000,capture_kind:"laboratory_sample"}],evidence:[]};
 let rows=timelineEntries(pending,300000);assert.deepEqual(rows.map(x=>x.kind),["collection","order"]);assert.equal(rows[0].atMs,300000);assert.equal(rows[0].evidenceId,undefined);
 pending.orders[0]={...pending.orders[0],status:"released",evidence_id:"e"};pending.evidence=[{id:"e",kind:"investigation",label:"Full blood count",source_ms:300000,at_ms:900000,body:{measurements:[]}}];
 rows=timelineEntries(pending,900000);assert.deepEqual(rows.map(x=>x.kind),["release","collection","order"]);assert.equal(rows[1].evidenceId,"e");
});
test("written imaging and historical chart capture are labeled distinctly and no unverified capture appears",()=>{
 const data={investigations:[{id:"prior",label:"Prior creatinine"},{id:"image",label:"Chest radiograph"}],orders:[
   {order_id:"a",test_id:"prior",status:"processing",ordered_at_ms:0,release_at_ms:900000,captured_at_ms:300000,capture_kind:"historical_chart"},
   {order_id:"b",test_id:"image",status:"closed_at_submission",ordered_at_ms:0,release_at_ms:900000,captured_at_ms:300000,capture_kind:"investigation_capture"}],evidence:[]};
 const rows=timelineEntries(data,300000);assert.equal(rows.filter(r=>r.kind==="chart_review").length,1);assert.equal(rows.filter(r=>r.kind==="capture").length,1);assert.equal(rows.filter(r=>r.kind==="collection").length,0);
 const bad=structuredClone(data);bad.orders[0].captured_at_ms=900001;bad.orders[1].status="cancelled";bad.orders[1].cancelled_at_ms=10;
 assert.equal(timelineEntries(bad,300000).filter(r=>["collection","chart_review","capture"].includes(r.kind)).length,0);
});

test("unrecognized capture mode including inherited object names cannot become a timeline row",()=>{
 const orders=[{order_id:"bad",test_id:"cbc",status:"processing",ordered_at_ms:0,release_at_ms:900000,captured_at_ms:300000,capture_kind:"constructor"}];
 assert.deepEqual(timelineEntries({investigations:[{id:"cbc",label:"Blood count"}],orders,evidence:[]},300000).map(r=>r.kind),["order"]);
});
