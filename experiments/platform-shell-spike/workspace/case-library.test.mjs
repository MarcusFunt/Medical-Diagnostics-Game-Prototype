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

test("search indexes all saved/published cases before limiting the visible list; preserves exact session identities",async()=>{
 const {indexCaseLibrary,libraryWindow}=await import("./case-library.mjs");
 const cases=Array.from({length:105},(_,i)=>({id:`case-${i}`,label:i===98?"Renal assessment":"Fictional practice",complaint:i===98?"Abdominal discomfort":"Tiredness"}));
 const state={catalog:cases.map(c=>c.id),clinicalCases:cases,sessions:cases.map((c,index)=>({playthrough_id:`play-${index}`,case_id:c.id,status:index%2?"encounter_complete":"active",elapsed_ms:1000+index}))};
 const all=indexCaseLibrary(state);assert.equal(all.sessions.length,105);assert.equal(all.published.length,105);
 assert.equal(libraryWindow(all.sessions,20).shown.length,20);assert.equal(libraryWindow(all.sessions,20).remaining,85);
 assert.equal(libraryWindow(all.sessions,1000).shown.length,105);
 assert.equal(indexCaseLibrary(state,"renal").sessions[0].session.playthrough_id,"play-98");
 assert.equal(indexCaseLibrary(state,"play-104").sessions[0].session.playthrough_id,"play-104");
 assert.equal(indexCaseLibrary(state,"case-98","encounter_complete").sessions.length,0);
 assert.equal(indexCaseLibrary(state,"case-98","active").sessions[0].index,98);
 assert.equal(indexCaseLibrary(state,"renal").published[0].id,"case-98");
 assert.equal(indexCaseLibrary(state,"no match").sessions.length,0);
 assert.equal(libraryWindow([],20).remaining,0);
 assert.equal(libraryWindow(all.sessions,-5).shown.length,20);
 assert.deepEqual(all.sessions.map(x=>x.session.playthrough_id),state.sessions.map(x=>x.playthrough_id));
});

test("index does not fabricate a clinical identity for an engineering or unknown session",async()=>{
 const {indexCaseLibrary}=await import("./case-library.mjs");
 const state={catalog:["Fixture-A","old"],clinicalCases:[{id:"old",label:"Legacy",complaint:"Fictional"}],sessions:[{playthrough_id:"fixture-play",case_id:"Fixture-A",status:"active",elapsed_ms:0}]};
 const result=indexCaseLibrary(state);assert.equal(result.published.length,1);assert.equal(result.sessions[0].clinical,undefined);assert.equal(indexCaseLibrary(state,"fixture-play").sessions.length,1);
});
