import test from "node:test";
import assert from "node:assert/strict";
import { restrictModelInput, normalizeLunaResult } from "./server.mjs";

const topics = ["blood_loss","urination","thirst","fluid_intake","diet","sputum","cough","fever","chest_pain","breath",
  "fatigue","medication","smoking","history","exposure","onset","presenting","unknown"];

test("compound classification accepts a bounded question and only the pinned vocabulary", () => {
  const context = {question:"Have you had fever, cough and chest pain?", topics};
  assert.deepEqual(restrictModelInput("clinical_dialogue_multi", context), context);
  assert.throws(() => restrictModelInput("clinical_dialogue_multi", {...context, topics:["fever"]}));
  assert.throws(() => restrictModelInput("clinical_dialogue_multi", {...context, question:"x".repeat(2101)}));
});

test("compound results cannot add text, diagnoses, duplicates or unknown identifiers", () => {
  assert.deepEqual(normalizeLunaResult("clinical_dialogue_multi",
    '{"topic_ids":["fever","chest_pain","unknown"]}'),
    {status:"success",topic_ids:["fever","chest_pain","unknown"]});
  for (const raw of ['{"topic_ids":[]}', '{"topic_ids":["fever","fever"]}',
    '{"topic_ids":["pneumonia"]}', '{"topic_ids":["fever"],"answer":"invented"}',
    '{"topic_ids":"fever"}', 'not json'])
    assert.notEqual(normalizeLunaResult("clinical_dialogue_multi", raw).status, "success");
});

test("hepatobiliary vocabulary is exactly scoped and cannot expose arbitrary private facts",()=>{
  const hepatic=[...topics.slice(0,-1),"nausea","itch","dark_urine","pale_stool","jaundice","abdominal_discomfort","unknown"];
  const ctx={question:"Have you had itching and dark urine?",topics:hepatic,private_fact:"not sent"};
  assert.deepEqual(restrictModelInput("clinical_dialogue_multi",ctx),{question:ctx.question,topics:hepatic});
  for(const bad of [[...hepatic,"hidden_diagnosis"],hepatic.filter(x=>x!=="itch"),[...hepatic].reverse()])
    assert.throws(()=>restrictModelInput("clinical_dialogue_multi",{question:ctx.question,topics:bad}));
  const raw='{"topic_ids":["itch","dark_urine"]}';
  assert.equal(normalizeLunaResult("clinical_dialogue_multi",raw).status,"unsupported_assertion");
  assert.deepEqual(normalizeLunaResult("clinical_dialogue_multi",raw,hepatic),
                   {status:"success",topic_ids:["itch","dark_urine"]});
  assert.equal(normalizeLunaResult("clinical_dialogue_multi",'{"topic_ids":["hidden_diagnosis"]}',hepatic).status,
               "unsupported_assertion");
  assert.equal(normalizeLunaResult("clinical_dialogue",'{"topic_id":"itch"}',hepatic).status,"success");
  assert.equal(normalizeLunaResult("clinical_dialogue",'{"topic_id":"itch"}',["itch","unknown"]).status,
               "unsupported_assertion");
});

test("water-balance vocabulary is distinct from hepatic and legacy scopes",()=>{
  const water=[...topics.slice(0,-1),"nausea","headache","confusion","fluid_loss","unknown"];
  const ctx={question:"Have you had a headache and diarrhoea?",topics:water,private_fact:"not sent"};
  assert.deepEqual(restrictModelInput("clinical_dialogue_multi",ctx),{question:ctx.question,topics:water});
  assert.equal(normalizeLunaResult("clinical_dialogue_multi",'{"topic_ids":["headache","fluid_loss"]}',water).status,"success");
  assert.equal(normalizeLunaResult("clinical_dialogue_multi",'{"topic_ids":["headache"]}').status,"unsupported_assertion");
  assert.equal(normalizeLunaResult("clinical_dialogue_multi",'{"topic_ids":["itch"]}',water).status,"unsupported_assertion");
  assert.throws(()=>restrictModelInput("clinical_dialogue_multi",{...ctx,topics:[...water,"itch"]}));
});
