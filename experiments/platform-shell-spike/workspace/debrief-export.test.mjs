import test from "node:test";
import assert from "node:assert/strict";
import * as exporter from "./debrief-export.mjs";
const v={temperature_c:36.7,respiratory_rate:16,spo2_percent:98,heart_rate:80,blood_pressure:"120/80"};
const evidence={id:"ex-1",kind:"investigation",label:"Fictional panel",source_ms:300000,at_ms:900000,sha256:"a".repeat(64),
 body:{measurements:[{name:"Marker",value:10,unit:"u",reference:"illustrative",secret:"PRIVATE"}],notes:["Synthetic only."],artifact:{artifact_id:"wave-1",modality:"ecg",private:"PRIVATE"},hidden:"PRIVATE"},
 acquisition:{acquisition_id:"lab-1",method:"authored/1",source_ms:300000,source_revision:1,private:"PRIVATE"}};
const fixture=()=>({target_id:"fictional-play",revision:5,elapsed_ms:900000,status:"encounter_complete",data:{case_id:"case-one",private_data:"PRIVATE",clinical:{presentation:{age:45,sex:"female",chief_complaint:"Tiredness",setting:"Teaching",initial_vitals:v,model_version:"fictional-v1",private:"PRIVATE"},current_vitals:v,
 diagnosis_catalog:[{id:"a",label:"Reference A"}],investigations:[{id:"panel",label:"Fictional panel"}],orders:[{order_id:"order-1",test_id:"panel",status:"released",ordered_at_ms:0,release_at_ms:900000,captured_at_ms:300000,capture_kind:"laboratory_sample",evidence_id:"ex-1",capture:{SECRET:"PRIVATE"}}],evidence:[structuredClone(evidence)]},
 submission:{leading_diagnosis:"a",differential:["a"],concurrent_diagnoses:[],reasoning:"<script>test</script>\n# My notes [x](javascript:alert(1))",cited_evidence_ids:["ex-1"],submitted_at_ms:900000,evidence_cutoff_ms:900000},
 debrief:{rubric_version:"fictional/1",reference_diagnoses:["a"],reference_explanation:["Compatible fictional observation."],dimensions:{diagnostic_accuracy:{status:"correct"},evidence_binding:{status:"supported",cited_findings:["Compatible marker"],missing_findings:[],private:"PRIVATE"}},key_evidence:[{item_id:"ex-1",observation:"Fictional panel",cited:true,supports:["a"]}],uncertainty:{scope:"Fictional only"},sources:[{title:"Example primary source",url:"https://example.org/research"},{title:"Unsafe",url:"javascript:alert(1)"}]}}});
function make(p){assert.equal(typeof exporter.studyExport,"function");return exporter.studyExport(p);}
test("export uses only completed public evidence and exact submission citations, never hidden body/model state",()=>{
 const p=fixture(),before=structuredClone(p);const result=make(p);assert.deepEqual(p,before);
 assert.equal(result.schema,"fictional-clinical-study-export/1");assert.equal(result.evidence.length,1);assert.equal(result.evidence[0].source_ms,300000);assert.equal(result.evidence[0].at_ms,900000);assert.equal(result.evidence[0].sha256,"a".repeat(64));
 assert.equal(result.evidence[0].cited,true);assert.equal(result.evidence[0].body.measurements[0].value,10);assert.equal(result.evidence[0].body.artifact.artifact_id,"wave-1");assert.equal(result.feedback.sources.length,1);
 assert.ok(!JSON.stringify(result).includes("PRIVATE"));assert.equal(result.submission.reasoning,p.data.submission.reasoning);
});
test("active, malformed, missing citation and future observation cannot be exported",()=>{
 for(const modify of [p=>p.status="active",p=>p.data.submission=null,p=>p.data.submission.evidence_cutoff_ms=100,p=>p.data.submission.cited_evidence_ids=["absent"],p=>p.data.clinical.evidence[0].at_ms=900001]){
  const p=fixture();modify(p);assert.throws(()=>make(p));
 }
});
test("Markdown displays fictional disclaimer, cited observation time, limitations and escaped learner text",()=>{
 const result=make(fixture());assert.equal(typeof exporter.studyMarkdown,"function");const text=exporter.studyMarkdown(result);
 assert.match(text,/Fictional/);assert.match(text,/300000/);assert.match(text,/900000/);assert.match(text,/Cited/);assert.match(text,/Example primary source/);assert.match(text,/Fictional only/);
 assert.ok(!text.includes("<script>"));assert.ok(!text.includes("[x](javascript:"));assert.ok(!text.includes("PRIVATE"));assert.ok(!text.includes("https://example.org/research\n- Unsafe"));
});
test("export refuses invalid captured dates, broken release links and inconsistent debrief citation markers",()=>{
 for(const modify of [p=>p.data.clinical.orders[0].captured_at_ms=900001,p=>p.data.clinical.orders[0].captured_at_ms=0,p=>p.data.clinical.orders[0].status="invented",p=>p.data.clinical.orders[0].evidence_id="missing",p=>p.data.debrief.key_evidence[0].cited=false]){
  const p=fixture();modify(p);assert.throws(()=>make(p));
 }
});
