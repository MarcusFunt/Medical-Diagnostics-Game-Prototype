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
