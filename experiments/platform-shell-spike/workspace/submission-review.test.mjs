import test from "node:test";
import assert from "node:assert/strict";
import { makeReview, reviewIsCurrent, rememberReview, forgetReview, recoverReview } from "./submission-review.mjs";

const db = "a".repeat(32);
const draft = { leading: "DX-A", alternative: "DX-B", reasoning: "Compare the signals.", cited: ["wave-1"] };
const projection = () => ({ target_id: "play-1", revision: 4, elapsed_ms: 9000, status: "active",
  data: { platform: {
    orders: [{ order_id: "order-1", investigation_id: "engineering_waveform", status: "released", artifact_ids: ["wave-1"] },
      { order_id: "order-2", investigation_id: "other", status: "processing" }],
    artifacts: [{ artifact_id: "wave-1", modality: "waveform", format: "f32le", acquired_at_ms: 1000, released_at_ms: 3000, sha256: "f".repeat(64) }],
    observations: [],
  } } });

test("review freezes the exact payload, evidence provenance and pending closeout", () => {
  const p = projection(), d = structuredClone(draft);
  const review = makeReview(db, p, d);
  d.reasoning = "Changed"; d.cited.length = 0; p.revision++;
  assert.deepEqual(review.payload, { leading_diagnosis: "DX-A", differential: ["DX-A", "DX-B"],
    reasoning: "Compare the signals.", evidence_ids: ["wave-1"] });
  assert.equal(review.binding.revision, 4);
  assert.deepEqual(review.evidence[0], { id: "wave-1", label: "engineering_waveform",
    acquiredAt: 1000, releasedAt: 3000, checksum: "f".repeat(64) });
  assert.deepEqual(review.outstanding, [{ id: "order-2", label: "other", status: "processing" }]);
  assert.equal(reviewIsCurrent(review, db, p, draft), false);
});

test("review rejects stale or unreleased evidence and duplicate diagnoses", () => {
  assert.throws(() => makeReview(db, projection(), { ...draft, cited: ["unknown"] }), /evidence/i);
  assert.throws(() => makeReview(db, projection(), { ...draft, alternative: "DX-A" }), /diagnos/i);
  const review = makeReview(db, projection(), draft);
  assert.equal(reviewIsCurrent(review, "b".repeat(32), projection(), draft), false);
  assert.equal(reviewIsCurrent(review, db, projection(), { ...draft, reasoning: "Changed" }), false);
  assert.equal(reviewIsCurrent(review, db, projection(), draft), true);
});

test("review binds released laboratory evidence and lists pending panels", () => {
  const p = projection();
  p.data.laboratory = { orders: [
    { order_id: "lab-1", panel_id: "pulse-basic-v1", status: "released", source_revision: 3,
      source_time_ms: 1000, released_at_ms: 3000, sha256: "a".repeat(64) },
    { order_id: "lab-2", panel_id: "pulse-basic-v1", status: "processing" },
  ] };
  const review = makeReview(db, p, draft);
  assert.deepEqual(review.laboratoryEvidence, [{ id: "lab-1", sourceAt: 1000, releasedAt: 3000, checksum: "a".repeat(64) }]);
  assert.ok(review.outstanding.some(item => item.id === "lab-2"));
  p.data.laboratory.orders[0].source_revision = 99;
  assert.throws(() => makeReview(db, p, draft), /Laboratory evidence/);
});

test("review intent is restored only for the same authority revision and draft", () => {
  const values = new Map(), storage = { getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value), removeItem: key => values.delete(key) };
  const p = projection(), review = makeReview(db, p, draft);
  rememberReview(storage, review);
  assert.deepEqual(recoverReview(storage, db, p, draft).review, review);
  p.revision++;
  assert.deepEqual(recoverReview(storage, db, p, draft), { review: null, stale: true });
  assert.deepEqual(recoverReview(storage, db, p, draft), { review: null, stale: false });
  rememberReview(storage, review);
  assert.equal(recoverReview(storage, db, projection(), { ...draft, reasoning: "Changed" }).stale, true);
  rememberReview(storage, review); forgetReview(storage);
  assert.equal(values.size, 0);
});

test("review accepts verified ECG waveforms and rejects invalid metadata", () => {
  const p = projection();
  p.data.platform.artifacts[0].modality = "ecg";
  assert.equal(makeReview(db, p, draft).evidence[0].checksum, "f".repeat(64));
  p.data.platform.artifacts[0].format = "image";
  assert.throws(() => makeReview(db, p, draft), /evidence/i);
  p.data.platform.artifacts[0].format = "f32le";
  p.data.platform.artifacts[0].released_at_ms = p.elapsed_ms + 1;
  assert.throws(() => makeReview(db, p, draft), /evidence/i);
});

test("review binds released volume evidence and additional native panels", () => {
  const p = projection();
  Object.assign(p.data.platform.artifacts[0], { modality: "image", format: "u16le-volume" });
  p.data.laboratory = { orders: [
    { order_id: "chem", panel_id: "pulse-chemistry-v1", status: "released", source_revision: 3,
      source_time_ms: 1000, released_at_ms: 3000, sha256: "a".repeat(64) },
    { order_id: "gas", panel_id: "pulse-gas-v1", status: "processing" },
  ] };
  const review = makeReview(db, p, draft);
  assert.equal(review.evidence[0].checksum, "f".repeat(64));
  assert.equal(review.laboratoryEvidence[0].id, "chem");
  assert.ok(review.outstanding.some(item => item.id === "gas"));
  p.data.platform.artifacts[0].modality = "eeg";
  assert.throws(() => makeReview(db, p, draft), /evidence/i);
});

test("review binds released cine evidence", () => {
  const p = projection();
  Object.assign(p.data.platform.artifacts[0], { modality: "echo", format: "u16le-cine" });
  assert.equal(makeReview(db, p, draft).evidence[0].checksum, "f".repeat(64));
  p.data.platform.artifacts[0].modality = "image";
  assert.throws(() => makeReview(db, p, draft), /evidence/i);
});

test("review binds Pulse traces and hemodynamics and rejects private traces", () => {
  const p = projection();
  delete p.data.platform;
  p.data.pulse_investigations = { orders: [
    { order_id: "trace-1", trace_id: "pulse-capnography-v1", status: "released",
      artifact: { artifact_id: "wave-1", modality: "waveform", format: "f32le",
        acquired_at_ms: 4000, released_at_ms: 5000, sha256: "f".repeat(64) } },
    { order_id: "trace-2", trace_id: "pulse-arterial-pressure-v1", status: "processing" },
  ] };
  p.data.laboratory = { orders: [
    { order_id: "hemo", panel_id: "pulse-hemodynamics-v1", status: "released", source_revision: 3,
      source_time_ms: 1000, released_at_ms: 3000, sha256: "a".repeat(64) },
  ] };
  const review = makeReview(db, p, draft);
  assert.equal(review.evidence[0].label, "pulse-capnography-v1");
  assert.deepEqual(review.payload.evidence_ids, ["wave-1"]);
  assert.equal(review.laboratoryEvidence[0].id, "hemo");
  assert.equal(review.outstanding[0].id, "trace-2");
  p.data.pulse_investigations.orders[0].status = "processing";
  assert.throws(() => makeReview(db, p, draft), /evidence/i);
});

test("clinical review distinguishes historical chart retrieval from sample collection",()=>{
  const p={target_id:"renal-play",revision:4,elapsed_ms:900000,status:"active",data:{clinical:{
    diagnosis_catalog:[{id:"renal_dysfunction_unspecified"}],orders:[],evidence:[
      {id:"prior",kind:"investigation",label:"Prior creatinine record",source_ms:300000,at_ms:900000,
        sha256:"f".repeat(64),body:{collection_context:{kind:"historical_chart",days_before_encounter:42}}}
    ]}}};
  const d={leading:"renal_dysfunction_unspecified",alternative:"",reasoning:"Compare to prior record.",cited:["prior"]};
  let r=makeReview(db,p,d);
  assert.equal(r.evidence[0].historicalDaysBefore,42);
  assert.equal(r.evidence[0].acquiredAt,300000); // source time is chart check, not historical sample time
  assert.deepEqual(r.payload.evidence_ids,["prior"]);
  p.data.clinical.evidence[0].body.collection_context.days_before_encounter=null;
  r=makeReview(db,p,d);
  assert.equal(r.evidence[0].historicalDaysBefore,null);
  p.data.clinical.evidence[0].body.collection_context.days_before_encounter=-1;
  assert.throws(()=>makeReview(db,p,d),/historical/i);
});

test("judgment deferral is available only as a sole explicit conclusion",()=>{
  const p={target_id:"synthetic",revision:0,elapsed_ms:0,status:"active",data:{clinical:{
    presentation:{practice_version:"mixed-practice/6"},diagnosis_catalog:[{id:"unresolved_assessment"},{id:"pneumonia"}],
    evidence:[],orders:[]}}};
  const d={leading:"unresolved_assessment",alternative:"",reasoning:"",cited:[]};
  const review=makeReview(db,p,d);
  assert.deepEqual(review.payload.differential,["unresolved_assessment"]);
  assert.throws(()=>makeReview(db,p,{...d,concurrent:"pneumonia"}),/deferring/i);
  assert.throws(()=>makeReview(db,p,{...d,leading:"pneumonia",alternative:"unresolved_assessment"}),/deferring/i);
  p.data.clinical.presentation.practice_version="mixed-practice/5";
  assert.throws(()=>makeReview(db,p,d),/deferring/i);
});


test("shared-catalog practice supports sole evidence-bound deferral",()=>{
  const p={target_id:"synthetic",revision:0,elapsed_ms:0,status:"active",data:{clinical:{
    presentation:{practice_version:"mixed-practice/7"},diagnosis_catalog:[{id:"unresolved_assessment"},{id:"pneumonia"}],evidence:[],orders:[]}}};
  const d={leading:"unresolved_assessment",alternative:"",reasoning:"",cited:[]};
  assert.deepEqual(makeReview(db,p,d).payload.differential,["unresolved_assessment"]);
  assert.throws(()=>makeReview(db,p,{...d,concurrent:"pneumonia"}),/deferring/i);
});


test("eleven-family practice retains sole diagnostic deferral",()=>{
 const p={target_id:"synthetic",revision:0,elapsed_ms:0,status:"active",data:{clinical:{
   presentation:{practice_version:"mixed-practice/8"},diagnosis_catalog:[{id:"unresolved_assessment"},{id:"adrenal_axis_marker_unspecified"}],evidence:[],orders:[]}}};
 const d={leading:"unresolved_assessment",alternative:"",reasoning:"",cited:[]};
 assert.deepEqual(makeReview(db,p,d).payload.differential,["unresolved_assessment"]);
 assert.throws(()=>makeReview(db,p,{...d,concurrent:"adrenal_axis_marker_unspecified"}),/deferring/i);
});

test("thirteen-family practice accepts sole explicit deferral and no hidden concurrent diagnosis",()=>{
 const p={target_id:"synthetic",revision:0,elapsed_ms:0,status:"active",data:{clinical:{presentation:{practice_version:"mixed-practice/9"},diagnosis_catalog:[{id:"unresolved_assessment"},{id:"nutritional_marker_unspecified"}],evidence:[],orders:[]}}};
 const d={leading:"unresolved_assessment",alternative:"",reasoning:"",cited:[]};
 assert.deepEqual(makeReview(db,p,d).payload.differential,["unresolved_assessment"]);
 assert.throws(()=>makeReview(db,p,{...d,concurrent:"nutritional_marker_unspecified"}),/deferring/i);
});


test("focused judgment allows only explicit sole deferral, not an arbitrary future version",()=>{
 const p={target_id:"synthetic",revision:0,elapsed_ms:0,status:"active",data:{clinical:{presentation:{},diagnosis_catalog:[{id:"unresolved_assessment"},{id:"pneumonia"}],evidence:[],orders:[]}}};
 const d={leading:"unresolved_assessment",alternative:"",reasoning:"",cited:[]};
 for(const name of ["adrenal","thyroid","nutrition"]){
  p.data.clinical.presentation.practice_version=`focused-judgment/${name}/1`;
  assert.deepEqual(makeReview(db,p,d).payload.differential,["unresolved_assessment"]);
  assert.throws(()=>makeReview(db,p,{...d,concurrent:"pneumonia"}),/deferring/i);
 }
 p.data.clinical.presentation.practice_version="focused-judgment/unknown/1";
 assert.throws(()=>makeReview(db,p,d),/deferring/i);
});

test("targeted seven-family practice allows sole deferral only",()=>{
 const p={target_id:"synthetic",revision:0,elapsed_ms:0,status:"active",data:{clinical:{presentation:{practice_version:"mixed-practice/10"},diagnosis_catalog:[{id:"unresolved_assessment"},{id:"nutritional_marker_unspecified"}],evidence:[],orders:[]}}};
 const d={leading:"unresolved_assessment",alternative:"",reasoning:"",cited:[]};
 assert.deepEqual(makeReview(db,p,d).payload.differential,["unresolved_assessment"]);
 assert.throws(()=>makeReview(db,p,{...d,concurrent:"nutritional_marker_unspecified"}),/deferring/i);
 p.data.clinical.presentation.practice_version="mixed-practice/11";
 assert.throws(()=>makeReview(db,p,d),/deferring/i);
});
