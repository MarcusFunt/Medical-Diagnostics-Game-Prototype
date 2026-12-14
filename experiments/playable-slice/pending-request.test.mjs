import test from "node:test";
import assert from "node:assert/strict";
import {parsePending,encodePending} from "./pending-request.mjs";
const db="a".repeat(32), command_id="4f28e33d-67ae-4ed8-a3ce-3211b0ea5152";
test("reload preserves the exact command and database identity",()=>{
  const body={command_id,playthrough_id:"p",expected_revision:2,kind:"ask_patient",payload:{question:"Prior episode?"}};
  const restored=parsePending(encodePending(db,"/api/action",body));
  assert.deepEqual(restored.body,body);assert.equal(restored.databaseId,db);
});
test("only known mutation envelopes can be recovered",()=>{
  assert.equal(parsePending("bad"),null);
  assert.throws(()=>encodePending(db,"/api/auth/logout",{command_id}));
  assert.throws(()=>encodePending(db,"/api/start",{case_id:"Fixture-A"}));
  assert.throws(()=>encodePending(db,"/api/action",{command_id,playthrough_id:"p",kind:"wait",expected_revision:-1,payload:{}}));
});
