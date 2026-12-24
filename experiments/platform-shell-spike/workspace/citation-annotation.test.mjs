import test from "node:test";
import assert from "node:assert/strict";
import * as citations from "./citation-view.mjs";
const draft=Object.freeze({leading:"example",alternative:"",reasoning:"My own notes",cited:Object.freeze(["exam"])});
const view={target_id:"case-one",status:"active",data:{clinical:{evidence:[{id:"exam",kind:"examination"},{id:"lab",kind:"investigation"},{id:"other-lab",kind:"investigation"}],orders:[{order_id:"pending",status:"processing"}]}}};
function update(...args){assert.equal(typeof citations.updateReleasedCitation,"function","Released evidence annotation is not implemented");return citations.updateReleasedCitation(...args);}
test("adding/removing an exact released observation retains the rest of the draft",()=>{
 const next=update(draft,view,"case-one","lab",true);assert.deepEqual(next,{...draft,cited:["exam","lab"]});assert.deepEqual(draft.cited,["exam"]);
 assert.equal(update(next,view,"case-one","lab",true),next);
 assert.deepEqual(update(next,view,"case-one","exam",false),{...draft,cited:["lab"]});
});
test("a stale target, completed encounter, blocked continuation, pending order or unknown observation cannot mutate a draft",()=>{
 for(const [projection,target,id] of [[view,"case-two","lab"],[{...view,status:"encounter_complete"},"case-one","lab"],
 [{...view,data:{...view.data,continuation_status:"restore_blocked"}},"case-one","lab"],[view,"case-one","pending"],[view,"case-one","missing"]]){
  assert.equal(update(draft,projection,target,id,true),draft);
 }
 assert.equal(update(draft,null,"case-one","lab",true),draft);
});
test("full selection permits removal but never exceeds the existing 64-evidence limit",()=>{
 const full={...draft,cited:["exam",...Array.from({length:63},(_,i)=>`old-${i}`)]};
 assert.equal(update(full,view,"case-one","lab",true),full);
 const reduced=update(full,view,"case-one","exam",false);assert.equal(reduced.cited.length,63);
 assert.equal(update(reduced,view,"case-one","lab",true).cited.length,64);
});
