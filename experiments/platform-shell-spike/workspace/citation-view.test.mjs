import test from "node:test";
import assert from "node:assert/strict";
import { citationRows, updateCitations, MAX_CITATIONS, pinnedCitationRows } from "./citation-view.mjs";
const item=(id,kind,label,body={})=>({id,kind,label,body,at_ms:10,source_ms:5,sha256:"x"});
const rows=[item("abc","interview","Patient interview",{question:"Any coughing?",answer:"No cough."}),
 item("def","investigation","Chemistry panel",{measurements:[{name:"Creatinine",value:88,unit:"umol/L"}]}),
 item("ghi","examination","General exam",{findings:["Mucous membranes appear dry."]}),
 item("jkl","investigation","Chemistry panel",{measurements:[{name:"Creatinine",value:92,unit:"umol/L"}]})];
test("search uses explicit visible text and stable original evidence indices",()=>{
 assert.deepEqual(citationRows(rows,[],"all"," creatinine ").map(r=>[r.item.id,r.index]),[["def",1],["jkl",3]]);
 assert.deepEqual(citationRows(rows,[],"all","COUGH").map(r=>r.item.id),["abc"]);
 assert.deepEqual(citationRows(rows,[],"all","mucous").map(r=>r.item.id),["ghi"]);
 assert.deepEqual(citationRows(rows,[],"examination","creatinine"),[]);
 assert.equal(citationRows(rows,[],"investigation","").length,2);
});
test("cited-only view does not change hidden or unavailable selection",()=>{
 const selection=Object.freeze(["def","ghi","missing"]);
 assert.deepEqual(citationRows(rows,selection,"cited","").map(r=>r.item.id),["def","ghi"]);
 assert.deepEqual(citationRows(rows,selection,"cited","chemistry").map(r=>r.item.id),["def"]);
 assert.deepEqual(selection,["def","ghi","missing"]);
 assert.deepEqual(citationRows(rows,selection,"all","").map(r=>r.item.id),["abc","def","ghi","jkl"]);
});
test("private fields, raw identifiers and arbitrary markers are not search terms",()=>{
 const item={...rows[1],_private_case:"hidden prediction",body:{...rows[1].body,private_note:"hidden prediction"}};
 assert.equal(citationRows([item],[],"all","hidden prediction").length,0);
 assert.equal(citationRows([item],[],"all","def").length,0);
 assert.equal(citationRows([item],[],"all","88").length,0);
 assert.equal(citationRows([item],[],"all","Creatinine").length,1);
});

test("sixty-five citations cannot create an invalid persistent draft; removal is always possible",()=>{
 assert.equal(MAX_CITATIONS,64);
 const full=Object.freeze(Array.from({length:64},(_,i)=>`ev-${i}`));
 assert.equal(updateCitations(full,"extra",true),full);
 assert.equal(updateCitations(full,"ev-2",true),full);
 const reduced=updateCitations(full,"ev-2",false);
 assert.equal(reduced.length,63);assert.equal(full.length,64);
 assert.equal(updateCitations(reduced,"extra",true).length,64);
 assert.equal(updateCitations(reduced,"missing",false),reduced);
});

test("pinned tray resolves exact unique currently released IDs in selection order",()=>{
 const selection=Object.freeze(["jkl","abc","missing","def","abc"]);
 assert.deepEqual(pinnedCitationRows(rows,selection).map(r=>r.id),["jkl","abc","def"]);
 assert.deepEqual(selection,["jkl","abc","missing","def","abc"]);
 assert.deepEqual(pinnedCitationRows([...rows,{...rows[1],label:"Duplicate source"}],selection).map(r=>r.id),["jkl","abc"]);
 assert.deepEqual(pinnedCitationRows([...rows,{id:"def",kind:"invalid"}],selection).map(r=>r.id),["jkl","abc"]);
 assert.deepEqual(pinnedCitationRows([],selection),[]);
 assert.deepEqual(pinnedCitationRows(rows,["none"]),[]);
});
