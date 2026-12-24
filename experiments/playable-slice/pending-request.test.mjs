import test from "node:test";
import assert from "node:assert/strict";
import {parsePending,encodePending} from "./pending-request.mjs";
const db="a".repeat(32), command_id="4f28e33d-67ae-4ed8-a3ce-3211b0ea5152";
const body={command_id,playthrough_id:"p",expected_revision:2,kind:"ask_patient",payload:{question:"Prior episode?"}};
test("reload preserves the exact command and database identity",()=>{
  const restored=parsePending(encodePending(db,"/api/action",body));
  assert.deepEqual(restored.body,{...body,database_id:db});assert.equal(restored.databaseId,db);
});
test("legacy pending requests are upgraded without changing command identity",()=>{
  const restored=parsePending(JSON.stringify({version:1,databaseId:db,path:"/api/action",body}));
  assert.equal(restored.version,2);assert.deepEqual(restored.body,{...body,database_id:db});
});
test("only complete, correctly bound mutation envelopes are recoverable",()=>{
  assert.equal(parsePending("bad"),null);
  assert.throws(()=>encodePending(db,"/api/auth/logout",{command_id}));
  assert.throws(()=>encodePending(db,"/api/start",{case_id:"Fixture-A"}));
  assert.throws(()=>encodePending(db,"/api/action",{...body,expected_revision:-1}));
  assert.throws(()=>encodePending(db,"/api/action",{...body,kind:"unknown"}));
  assert.throws(()=>encodePending(db,"/api/action",{...body,payload:[]}));
  const raw=JSON.parse(encodePending(db,"/api/action",body));
  raw.body.database_id="b".repeat(32);
  assert.equal(parsePending(JSON.stringify(raw)),null);
  raw.body.database_id=db;raw.version=99;
  assert.equal(parsePending(JSON.stringify(raw)),null);
  assert.equal(parsePending(JSON.stringify({version:1,databaseId:[db],path:"/api/action",body})),null);
});

test("blocked and failed storage responses remain unresolved at both response levels", async () => {
  const { isUncertainResponse } = await import("./pending-request.mjs");
  for (const status of ["restore_blocked", "storage_failed", "internal_error"])
    for (const response of [{ status }, { receipt: { status } }])
      assert.equal(isUncertainResponse(response), true, JSON.stringify(response));
  assert.equal(isUncertainResponse({ receipt: { status: "revision_conflict" } }), false);
  assert.equal(isUncertainResponse({ receipt: { status: "committed" } }), false);
});

test("waveform adapter starts retain their exact configuration across reload", () => {
  for (const provider_configuration of ["waveform-1", "waveform-adapters-1", "investigations-1", "investigations-2", "reference-data-1", "ptb-xl-1"]) {
    const start = { case_id: "Fixture-A", command_id, provider_configuration };
    const restored = parsePending(encodePending(db, "/api/start", start));
    assert.deepEqual(restored.body, { ...start, database_id: db });
  }
  assert.throws(() => encodePending(db, "/api/start", {
    case_id: "Fixture-A", command_id, provider_configuration: "unregistered"
  }));
});

test("Pulse condition and trace requests retain their identities across reload", () => {
  for (const pulse_condition of ["copd", "pneumonia", "ards", "anemia", "systolic-dysfunction", "dehydration", "fibrosis", "renal-stenosis"]) {
    const body = { case_id: "Fixture-A", command_id, pulse_condition };
    assert.deepEqual(parsePending(encodePending(db, "/api/start", body)).body, { ...body, database_id: db });
  }
  assert.throws(() => encodePending(db, "/api/start", {
    case_id: "Fixture-A", command_id, pulse_condition: "unknown",
  }));
  assert.throws(() => encodePending(db, "/api/start", {
    case_id: "Fixture-A", command_id, pulse_condition: "copd", provider_configuration: "waveform-1",
  }));
  const action = { ...body, kind: "order_pulse_trace", payload: { order_id: "trace-1", trace_id: "pulse-capnography-v1" } };
  assert.deepEqual(parsePending(encodePending(db, "/api/action", action)).body, { ...action, database_id: db });
});


test("clinical cancellation preserves its exact pending command on reload",()=>{
 const action={...body,kind:"cancel_clinical_investigation",payload:{order_id:"clinical-order-0001"}};
 const restored=parsePending(encodePending(db,"/api/action",action));
 assert.deepEqual(restored.body,{...action,database_id:db});
});
