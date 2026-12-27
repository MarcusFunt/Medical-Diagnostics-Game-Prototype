import test from "node:test";
import assert from "node:assert/strict";
import { assertWorkspaceProjection } from "./clinical-projection.mjs";

const v={temperature_c:36.8,respiratory_rate:16,spo2_percent:98,heart_rate:80,blood_pressure:"115/74"};
const report={id:"evidence-1",kind:"investigation",label:"Chemistry panel",source_ms:300000,at_ms:900000,
  sha256:"a".repeat(64),body:{measurements:[{name:"Creatinine",value:82,unit:"µmol/L",reference:"illustrative"}]},
  acquisition:{acquisition_id:"lab-1",method:"authored-chemistry/1",source_ms:300000,source_revision:1}};
const clinical=()=>({presentation:{age:50,sex:"female",chief_complaint:"Tiredness",setting:"Assessment",initial_vitals:{...v},model_version:"adult-renal-v10"},
  current_vitals:{...v},exams:[{id:"general",label:"General appearance"}],
  investigations:[{id:"chemistry",label:"Chemistry panel"}],diagnosis_catalog:[{id:"renal_dysfunction_unspecified",label:"Renal dysfunction"}],
  orders:[{order_id:"clinical-order-0001",test_id:"chemistry",status:"released",ordered_at_ms:0,release_at_ms:900000,evidence_id:"evidence-1"}],
  evidence:[structuredClone(report)]});
const state=()=>({catalog:{data:{playable_case_ids:["clinical-1"],clinical_cases:[{id:"clinical-1",label:"Renal assessment",complaint:"Tiredness"}]}},
  sessions:[{playthrough_id:"play-1",case_id:"clinical-1",elapsed_ms:900000,status:"active"}],
  projection:{target_id:"play-1",revision:2,elapsed_ms:900000,status:"active",data:{case_id:"clinical-1",clinical:clinical(),dialogue_history:[]}}});

test("valid clinical projection and blocked encounter retain their existing contract without mutations",()=>{
  const s=state(),before=structuredClone(s);
  assert.doesNotThrow(()=>assertWorkspaceProjection(s));
  assert.deepEqual(s,before);
  s.projection={target_id:"play-1",revision:2,elapsed_ms:900000,status:"restore_blocked",data:{continuation_status:"restore_blocked"}};
  assert.doesNotThrow(()=>assertWorkspaceProjection(s));
  s.projection=null;
  assert.doesNotThrow(()=>assertWorkspaceProjection(s));
});

test("malformed clinical values, timestamps, order links and hidden/missing clinical shape fail closed",()=>{
  const corrupt=[
    s=>{delete s.projection.data.clinical},
    s=>{s.projection.data.clinical=null},
    s=>{s.projection.data.clinical.clinical_model={seed:0}},
    s=>{s.projection.data.clinical.presentation.seed=0},
    s=>{s.projection.data.clinical.presentation.age="50"},
    s=>{s.projection.data.clinical.current_vitals.heart_rate=NaN},
    s=>{s.projection.data.clinical.investigations=null},
    s=>{s.projection.data.clinical.diagnosis_catalog.push(s.projection.data.clinical.diagnosis_catalog[0])},
    s=>{s.projection.data.clinical.evidence[0].sha256="invalid"},
    s=>{s.projection.data.clinical.evidence[0].at_ms=900001},
    s=>{s.projection.data.clinical.evidence[0].body.measurements[0].value=null},
    s=>{s.projection.data.clinical.evidence[0].body.measurements.push(s.projection.data.clinical.evidence[0].body.measurements[0])},
    s=>{s.projection.data.clinical.evidence[0].acquisition.source_ms=300001},
    s=>{s.projection.data.clinical.orders[0].evidence_id="unknown"},
    s=>{s.projection.data.clinical.orders[0].test_id="not_available"},
    s=>{s.projection.data.clinical.evidence.push(s.projection.data.clinical.evidence[0])},
    s=>{s.projection.data.dialogue_history=[null]},
    s=>{s.catalog.data.clinical_cases=[null]},
    s=>{s.sessions=[null]},
    s=>{s.projection.data.case_id="different"}
  ];
  for (const change of corrupt) {
    const s=state();change(s);
    assert.throws(()=>assertWorkspaceProjection(s),/invalid workspace projection/i);
  }
});

test("prior record context supports explicit unavailability but not impossible historical age",()=>{
  const s=state();
  s.projection.data.clinical.evidence[0].body.collection_context={kind:"historical_chart",days_before_encounter:42};
  assert.doesNotThrow(()=>assertWorkspaceProjection(s));
  s.projection.data.clinical.evidence[0].body={collection_context:{kind:"historical_chart",days_before_encounter:null},findings:["No prior result."]};
  assert.doesNotThrow(()=>assertWorkspaceProjection(s));
  s.projection.data.clinical.evidence[0].body.collection_context.days_before_encounter=-1;
  assert.throws(()=>assertWorkspaceProjection(s),/invalid workspace projection/i);
});

test("completed clinical feedback is validated instead of rendering malformed results",()=>{
  const s=state();s.projection.status="encounter_complete";
  assert.throws(()=>assertWorkspaceProjection(s),/invalid workspace projection/i);
  s.projection.data.debrief={rubric_version:"adult-renal-rubric/1",reference_diagnoses:["renal_dysfunction_unspecified"],
    reference_explanation:["Fictional"],dimensions:{evidence_binding:{status:"supported"}},
    key_evidence:[{item_id:"evidence-1",observation:"Chemistry panel",cited:true,supports:[]}],
    uncertainty:{scope:"Fictional"},sources:[{url:"https://example.org",title:"Example"}]};
  assert.doesNotThrow(()=>assertWorkspaceProjection(s));
  s.projection.data.debrief.dimensions.evidence_binding.status=null;
  assert.throws(()=>assertWorkspaceProjection(s),/invalid workspace projection/i);
});


test("cancelled clinical order requires actual pre-collection cancellation time and no attachment",()=>{
 const s=state(),c=s.projection.data.clinical;
 c.evidence=[];c.orders=[{order_id:"clinical-order-0001",test_id:"chemistry",status:"cancelled",ordered_at_ms:0,release_at_ms:900000,cancelled_at_ms:500,cancel_available:false}];
 assert.doesNotThrow(()=>assertWorkspaceProjection(s));
 for(const changed of [{cancelled_at_ms:300000},{cancelled_at_ms:-1},{cancelled_at_ms:900001},{cancel_available:true},{evidence_id:"fake"}]){
  const bad=structuredClone(s);Object.assign(bad.projection.data.clinical.orders[0],changed);
  assert.throws(()=>assertWorkspaceProjection(bad),/invalid workspace projection/i);
 }
 const bad=structuredClone(s);delete bad.projection.data.clinical.orders[0].cancelled_at_ms;
 assert.throws(()=>assertWorkspaceProjection(bad),/invalid workspace projection/i);
});

test("new public capture metadata is optional for legacy projections but cannot claim future or withheld evidence",()=>{
 const s=state(),order=s.projection.data.clinical.orders[0];Object.assign(order,{captured_at_ms:300000,capture_kind:"laboratory_sample"});assert.doesNotThrow(()=>assertWorkspaceProjection(s));
 for(const changed of [{captured_at_ms:900001},{captured_at_ms:0},{capture_kind:"fake"},{status:"ordered"}]){
  const bad=structuredClone(s);Object.assign(bad.projection.data.clinical.orders[0],changed);assert.throws(()=>assertWorkspaceProjection(bad),/invalid workspace projection/i);
 }
 const bad=structuredClone(s);delete bad.projection.data.clinical.orders[0].capture_kind;assert.throws(()=>assertWorkspaceProjection(bad),/invalid workspace projection/i);
});

test("unreleased clinical orders cannot carry released evidence or masquerade as observations",()=>{
 for(const status of ["ordered","processing","closed_at_submission","unavailable"]){
  const s=state(),c=s.projection.data.clinical;
  c.orders[0].status=status;
  assert.throws(()=>assertWorkspaceProjection(s),/invalid workspace projection/i,status);
  delete c.orders[0].evidence_id;c.evidence=[];
  assert.doesNotThrow(()=>assertWorkspaceProjection(s),status);
 }
});
test("released investigations must have one matching order and cannot be duplicated or orphaned",()=>{
 const s=state(),c=s.projection.data.clinical;
 c.orders.push({...c.orders[0],order_id:"clinical-order-0002"});
 assert.throws(()=>assertWorkspaceProjection(s),/invalid workspace projection/i,"duplicate release link");
 c.orders.pop();c.evidence.push({...c.evidence[0],id:"orphan"});
 assert.throws(()=>assertWorkspaceProjection(s),/invalid workspace projection/i,"orphan result");
 c.evidence.pop();c.evidence.push({id:"history-1",kind:"interview",label:"Patient history",source_ms:0,at_ms:0,sha256:"b".repeat(64),body:{question:"How do you feel?",answer:"Tired."}});
 assert.doesNotThrow(()=>assertWorkspaceProjection(s),"history is not a laboratory order");
});
test("known private fields nested in active clinical payload are rejected without inspecting ordinary text",()=>{
 for(const attach of [c=>c.evidence[0].body.truth={diagnosis:"secret"},c=>c.orders[0].capture={seed:7},c=>c.current_vitals.phenotype={private:true}]){
  const s=state();attach(s.projection.data.clinical);
  assert.throws(()=>assertWorkspaceProjection(s),/invalid workspace projection/i);
 }
 const s=state();s.projection.data.clinical.evidence[0].body.notes=["The word truth in ordinary text is not a private field."];
 assert.doesNotThrow(()=>assertWorkspaceProjection(s));
});

test("duplicate playable case identity is rejected before the library renders or starts it",()=>{
 const s=state();s.catalog.data.playable_case_ids.push("clinical-1");
 assert.throws(()=>assertWorkspaceProjection(s),/invalid workspace projection/i);
});


test("retired model projections are explicit and cannot expose clinical data",()=>{
  const s=state();
  s.projection={target_id:"play-1",revision:2,elapsed_ms:900000,status:"unsupported_model_version",data:{continuation_status:"unsupported_model_version"}};
  assert.doesNotThrow(()=>assertWorkspaceProjection(s));
  s.projection.data.continuation_status="restore_blocked";
  assert.throws(()=>assertWorkspaceProjection(s));
  s.projection.data={continuation_status:"unsupported_model_version",clinical:clinical()};
  assert.throws(()=>assertWorkspaceProjection(s));
});
