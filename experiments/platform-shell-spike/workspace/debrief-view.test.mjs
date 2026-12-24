import test from "node:test";
import assert from "node:assert/strict";
import { debriefView } from "./debrief-view.mjs";

const completed = () => ({ status: "encounter_complete", data: {
  clinical: {
    investigations: [{ id: "chemistry", label: "Chemistry panel" }],
    diagnosis_catalog: [{ id: "renal_dysfunction_unspecified", label: "Renal dysfunction" }],
    evidence: [{ id: "e1", kind: "investigation", source_ms: 10, at_ms: 20,
      body: { measurements: [{ name: "Creatinine", value: 92, unit: "µmol/L", reference: "illustrative" }] } }],
  },
  debrief: {
    dimensions: {
      diagnostic_accuracy: { status: "appropriate_uncertainty", missed: ["renal_dysfunction_unspecified"] },
      evidence_binding: { status: "partial", cited_findings: ["Renal dysfunction: visible change."],
        missing_findings: ["Volume depletion: compatible history."], interpretation: "Fictional rubric." },
      test_selection: { status: "incomplete", missing_released: ["chemistry", "prior_creatinine"] },
    },
    key_evidence: [{ item_id: "e1", observation: "Chemistry panel", cited: true },
      { item_id: "old", observation: "History", cited: false }],
  },
} });

test("feedback is unavailable before completion or without a clinical debrief", () => {
  const p = completed(); p.status = "active";
  assert.equal(debriefView(p), null);
  assert.equal(debriefView(null), null);
  assert.equal(debriefView({ status: "encounter_complete", data: {} }), null);
});

test("shows released values, citation state, authored findings and named missing tests without mutation", () => {
  const p = completed(), before = structuredClone(p), v = debriefView(p);
  assert.deepEqual(p, before);
  assert.equal(v.rows[0].evidence.body.measurements[0].value, 92);
  assert.equal(v.rows[1].evidence, null);
  assert.deepEqual(v.rows.map(r => r.cited), [true, false]);
  assert.deepEqual(v.missingTests, [{ id: "chemistry", label: "Chemistry panel" },
    { id: "prior_creatinine", label: "prior creatinine" }]);
  assert.deepEqual(v.citedFindings, ["Renal dysfunction: visible change."]);
  assert.deepEqual(v.missingFindings, ["Volume depletion: compatible history."]);
  assert.equal(v.next.length, 3);
  assert.equal(v.summary[0].display, "Appropriate uncertainty");
});

test("older debriefs and malformed optional fields remain readable without inventing evidence", () => {
  const p = completed();
  p.data.debrief.dimensions = { evidence_binding: { status: "toString", cited_findings: [null, "", 42] } };
  p.data.debrief.key_evidence.push({ item_id: "e1", cited: false }, null);
  const v = debriefView(p);
  assert.equal(v.summary[0].display, "toString");
  assert.equal(v.rows.length, 2);
  assert.deepEqual(v.citedFindings, []);
  assert.deepEqual(v.next, []);
});

test("the submitted conclusion stays distinct from the reference and tolerates older saves", () => {
  const p = completed();
  assert.equal(debriefView(p).submitted, null);
  p.data.submission = { leading_diagnosis: "different_label", concurrent_diagnoses: ["renal_dysfunction_unspecified"],
    differential: ["different_label"], reasoning: "My explanation" };
  assert.deepEqual(debriefView(p).submitted, { leading: "different label", concurrent: ["Renal dysfunction"],
    differential: ["different label"], reasoning: "My explanation" });
  p.status = "active";
  assert.equal(debriefView(p), null);
});

test("explicit deferral displays missing cited workup separately from the hidden reference",()=>{
 const p=completed();p.data.debrief.dimensions.diagnostic_accuracy={status:"partial",deferred:true,available_supported_conclusions:["renal_dysfunction_unspecified"],missing_cited_core:["chemistry"],missing_cited_examinations:["General observation"],grounded_history_topics:1,explanation:"Fictional feedback"};
 const d=debriefView(p).deferral;
 assert.deepEqual(d,{status:"partial",explanation:"Fictional feedback",supported:["Renal dysfunction"],missingCore:["Chemistry panel"],missingExams:["General observation"],historyTopics:1});
 p.data.debrief.dimensions.diagnostic_accuracy.deferred=false;assert.equal(debriefView(p).deferral,null);
 p.status="active";assert.equal(debriefView(p),null);
});
