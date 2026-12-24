import {test} from "node:test";
import assert from "node:assert/strict";
import {groupGenerationRoutes} from "./case-library.mjs";
const r=(id,group)=>({id,group,label:id,description:"Example"});
test("known-family judgment must not appear as mixed practice or become its recommendation",()=>{
 const routes=[r("new-judgment-adrenal","practice"),r("new-judgment-thyroid","practice"),r("new-judgment-nutrition","practice"),r("new-practice-thirteen","practice"),r("new-practice","practice"),r("new-thyroid","focused")];
 const group=groupGenerationRoutes(routes);
 assert.deepEqual(group.mixed.map(r=>r.id),["new-practice-thirteen","new-practice"]);
 assert.equal(group.recommended,"new-practice-thirteen");assert.equal(group.judgment.length,3);assert.equal(group.focused.length,1);
 assert.equal(groupGenerationRoutes(routes,"new-judgment-thyroid").recommended,"new-practice-thirteen");
 assert.equal(groupGenerationRoutes(routes,"new-judgment-thyroid").judgment.length,1);
});
test("unknown focused or practice route stays in the server-declared group",()=>{
 const group=groupGenerationRoutes([r("new-future","practice"),r("new-unknown","focused")]);
 assert.deepEqual(group.mixed.map(r=>r.id),["new-future"]);assert.equal(group.recommended,"new-future");assert.equal(group.judgment.length,0);assert.equal(group.focused.length,1);
});
