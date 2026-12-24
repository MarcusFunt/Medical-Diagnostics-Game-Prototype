import test from "node:test";
import assert from "node:assert/strict";
import { makeReview, reviewIsCurrent } from "./submission-review.mjs";
import { DraftSession, draftKey } from "./drafts.mjs";
import { restrictModelInput, normalizeLunaResult } from "../../playable-slice/server.mjs";

const db = "a".repeat(32);
const evidence = { id: "evidence-123", kind: "investigation", label: "Full blood count",
  source_ms: 300000, at_ms: 900000, sha256: "b".repeat(64), body: {} };
const projection = () => ({ target_id: "play-1", revision: 3, elapsed_ms: 900000, status: "active",
  data: { clinical: { diagnosis_catalog: [{id:"pneumonia"}, {id:"iron_deficiency_anemia"}],
    evidence: [evidence], orders: [{order_id:"o1", test_id:"ferritin", status:"processing"}] } } });
const draft = { leading:"pneumonia", alternative:"", concurrent:"iron_deficiency_anemia",
  reasoning:"Findings", cited:["evidence-123"] };

test("clinical review binds evidence, concurrent diagnoses, and pending orders", () => {
  const review = makeReview(db, projection(), draft);
  assert.deepEqual(review.payload, { leading_diagnosis:"pneumonia", differential:["pneumonia"],
    concurrent_diagnoses:["iron_deficiency_anemia"], reasoning:"Findings", evidence_ids:["evidence-123"] });
  assert.equal(review.evidence[0].checksum, evidence.sha256);
  assert.equal(review.outstanding[0].id, "o1");
  assert.ok(reviewIsCurrent(review, db, projection(), draft));
  assert.equal(reviewIsCurrent(review, db, projection(), {...draft, concurrent:""}), false);
  assert.throws(() => makeReview(db, projection(), {...draft, cited:["unreleased"]}), /evidence/i);
  assert.throws(() => makeReview(db, projection(), {...draft, concurrent:"pneumonia"}), /diagnos/i);
  const future = projection(); future.data.clinical.evidence = [{...evidence, at_ms:900001}];
  assert.throws(() => makeReview(db, future, draft), /evidence/i);
});

test("clinical model accepts only a bounded topic selection", () => {
  const topics = ["blood_loss","urination","thirst","fluid_intake","diet","sputum","cough","fever","chest_pain","breath",
    "fatigue","medication","smoking","history","exposure","onset","presenting","unknown"];
  assert.deepEqual(restrictModelInput("clinical_dialogue", {question:"Any cough?", topics}),
    {question:"Any cough?", topics});
  assert.throws(() => restrictModelInput("clinical_dialogue", {question:"Any cough?", topics:["cough"]}));
  assert.deepEqual(normalizeLunaResult("clinical_dialogue", '{"topic_id":"cough"}'), {status:"success",topic_id:"cough"});
  assert.equal(normalizeLunaResult("clinical_dialogue", '{"topic_id":"cough","answer":"invented"}').status,
    "unsupported_assertion");
  assert.equal(normalizeLunaResult("clinical_dialogue", '{"topic_id":"diagnosis"}').status, "unsupported_assertion");
});

test("clinical draft fields survive storage and restoration", async () => {
  let record = null;
  const store = {
    subscribe: () => () => {},
    read: async () => ({record, conflicts:[]}),
    save: async (_key, revision, value, writer) => {
      record = {schema:1, revision:revision+1, status:"draft", writer, draft:structuredClone(value)};
      return true;
    },
  };
  const journal = {getItem:()=>null,setItem:()=>{},removeItem:()=>{}};
  const key = draftKey(db, "play-1");
  const session = new DraftSession({store,key,journal,writer:"first",uuid:()=>"conflict"});
  await session.open(); assert.ok(session.edit(draft)); assert.ok(await session.flush()); session.dispose();
  const restored = new DraftSession({store,key,journal,writer:"second",uuid:()=>"other"});
  await restored.open(); assert.deepEqual(restored.getSnapshot().draft, draft); restored.dispose();
});

test("second concurrent condition survives review and makes stale review invalid", () => {
  const view = projection();
  view.data.clinical.diagnosis_catalog.push({id:"hyperglycemia"});
  const mixed = {...draft, concurrent2:"hyperglycemia"};
  const review = makeReview(db, view, mixed);
  assert.deepEqual(review.payload.concurrent_diagnoses, ["iron_deficiency_anemia", "hyperglycemia"]);
  assert.ok(reviewIsCurrent(review, db, view, mixed));
  assert.equal(reviewIsCurrent(review, db, view, {...mixed, concurrent2:""}), false);
  assert.throws(() => makeReview(db, view, {...mixed, concurrent2:"pneumonia"}), /diagnos/i);
  assert.throws(() => makeReview(db, view, {...mixed, alternative:"hyperglycemia"}), /diagnos/i);
  assert.throws(() => makeReview(db, view, {...mixed, concurrent2:"unsupported"}), /diagnos/i);
  assert.throws(() => makeReview(db, view, {...mixed, concurrent:""}), /diagnos/i);
});

test("second concurrent condition is stored and restored in browser draft", async () => {
  let record = null;
  const store = {
    subscribe: () => () => {},
    read: async () => ({record, conflicts:[]}),
    save: async (_key, revision, value, writer) => {
      record = {schema:1, revision:revision+1, status:"draft", writer, draft:structuredClone(value)};
      return true;
    },
  };
  const journal = {getItem:()=>null,setItem:()=>{},removeItem:()=>{}};
  const key = draftKey(db, "play-2");
  const mixed = {...draft, concurrent2:"hyperglycemia"};
  const first = new DraftSession({store,key,journal,writer:"first",uuid:()=>"conflict"});
  await first.open(); assert.ok(first.edit(mixed)); assert.ok(await first.flush()); first.dispose();
  const second = new DraftSession({store,key,journal,writer:"second",uuid:()=>"other"});
  await second.open(); assert.deepEqual(second.getSnapshot().draft, mixed); second.dispose();
});

test("scoped acid-base labels are durable in a draft but checked against the case catalog", async () => {
  let record = null;
  const store = {
    subscribe: () => () => {},
    read: async () => ({record, conflicts:[]}),
    save: async (_key, revision, value, writer) => {
      record = {schema:1, revision:revision+1, status:"draft", writer, draft:structuredClone(value)};
      return true;
    },
  };
  const journal = {getItem:()=>null,setItem:()=>{},removeItem:()=>{}};
  const key = draftKey(db, "acid-base");
  const mixed = {...draft, leading:"ketotic_acidosis", concurrent:"lactate_associated_acidosis"};
  const first = new DraftSession({store,key,journal,writer:"first",uuid:()=>"conflict"});
  await first.open(); assert.ok(first.edit(mixed)); assert.ok(await first.flush()); first.dispose();
  const second = new DraftSession({store,key,journal,writer:"second",uuid:()=>"other"});
  await second.open(); assert.deepEqual(second.getSnapshot().draft, mixed); second.dispose();
  assert.throws(() => makeReview(db,projection(),mixed), /diagnos/i);
  const v9 = projection();
  v9.data.clinical.diagnosis_catalog.push({id:"ketotic_acidosis"},{id:"lactate_associated_acidosis"});
  assert.deepEqual(makeReview(db,v9,mixed).payload.concurrent_diagnoses,["lactate_associated_acidosis"]);
});

test("draft storage accepts bounded identifiers but review is still scoped to the current authority catalog",()=>{
  const view=projection();
  const future={...draft,leading:"renal_dysfunction_unspecified",concurrent:""};
  assert.throws(()=>makeReview(db,view,future),/diagnosis labels/);
  view.data.clinical.diagnosis_catalog.push({id:"renal_dysfunction_unspecified"});
  assert.equal(makeReview(db,view,future).payload.leading_diagnosis,"renal_dysfunction_unspecified");
});
