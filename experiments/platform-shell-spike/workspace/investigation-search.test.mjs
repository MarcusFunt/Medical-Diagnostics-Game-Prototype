import test from "node:test";
import assert from "node:assert/strict";
import { filterInvestigations, investigationGroups } from "./investigation-search.mjs";
const menu=[{id:"cbc",label:"Full blood count"},{id:"chemistry",label:"Chemistry panel"},{id:"abg",label:"Arterial blood gas"},{id:"ferritin",label:"Serum ferritin"},{id:"chest_xray",label:"Chest radiograph report"},{id:"basal_adrenal_markers",label:"Basal cortisol and ACTH"},{id:"custom",label:"Other investigation"}];
test("search aliases find existing menu entries without adding orders or availability",()=>{
 assert.deepEqual(filterInvestigations(menu,"CBC","all"),[menu[0]]);
 assert.deepEqual(filterInvestigations(menu," arterial gas ","all"),[menu[2]]);
 assert.deepEqual(filterInvestigations(menu,"CXR","all"),[menu[4]]);
 assert.deepEqual(filterInvestigations(menu,"acth","all"),[menu[5]]);
 assert.deepEqual(filterInvestigations(menu,"nonexistent MRI","all"),[]);
 assert.deepEqual(filterInvestigations(menu.slice(0,5),"acth","all"),[]);
});
test("group filters preserve original public order and labels",()=>{
 assert.deepEqual(filterInvestigations(menu,"","all"),menu);
 assert.deepEqual(filterInvestigations(menu,"","haematology"),[menu[0],menu[3]]);
 assert.deepEqual(filterInvestigations(menu,"","other"),[menu[6]]);
 assert.deepEqual(filterInvestigations(menu,"CBC","cardiorespiratory"),[]);
 const groups=investigationGroups(menu);assert.equal(groups[0].id,"all");assert.equal(groups[0].count,7);
 assert.equal(groups.find(x=>x.id==="haematology").count,2);
});
test("malformed or duplicate public catalog entries do not generate fake choices",()=>{
 const bad=[...menu,{id:"cbc",label:"Fake alternative"},null,{id:"empty",label:""}];
 assert.ok(!filterInvestigations(bad,"CBC","all").length);
 assert.deepEqual(filterInvestigations(null,"","all"),[]);
 assert.deepEqual(filterInvestigations(menu,"","unknown"),[]);
});

test("thyroid marker aliases remain scoped to an offered endocrine panel",()=>{
 const thyroid={id:"thyroid_function",label:"Thyroid function panel"};
 assert.deepEqual(filterInvestigations([thyroid],"TSH free T4","endocrine"),[thyroid]);
 assert.deepEqual(filterInvestigations(menu,"TSH","endocrine"),[]);
});

test("nutritional panel aliases find only public vitamin and functional marker choices",()=>{
 const vitamins={id:"nutritional_vitamin_markers",label:"Vitamin B12 and folate"},functional={id:"nutritional_functional_markers",label:"Functional vitamin markers and creatinine"};
 assert.deepEqual(filterInvestigations([vitamins,functional],"B12","nutrition"),[vitamins]);
 assert.deepEqual(filterInvestigations([vitamins,functional],"MMA homocysteine","nutrition"),[functional]);
 assert.deepEqual(filterInvestigations(menu,"MMA","nutrition"),[]);
});
