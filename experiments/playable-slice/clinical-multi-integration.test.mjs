import test from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { randomUUID } from "node:crypto";
import { createModelRuntime } from "./model-runtime.mjs";

test("offline fixture returns a bounded compound classification", async () => {
  const runtime = createModelRuntime({env:{GAME_LLM_PROVIDER:"fixture", GAME_LLM_MODEL:"fixture-echo-v1"}});
  const result = await runtime.runText({input:"question", instructions:"Identify every distinct patient-history topic."});
  assert.deepEqual(JSON.parse(result.text), {topic_ids:["unknown"]});
});

test("one model request retrieves multiple grounded topics through a fresh gateway", {timeout:120000}, async () => {
  const temporary = await mkdtemp(join(tmpdir(), "clinical-multi-"));
  let calls = 0, invalid = false, child, replyTopics = ["cough","fever","chest_pain"];
  let lastContext;
  const provider = createServer(async (req, res) => {
    assert.equal(req.url, "/api/chat");
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const body = JSON.parse(Buffer.concat(chunks).toString());
    assert.equal(body.stream, false);
    assert.equal(body.messages.length, 2);
    assert.ok(!body.messages[1].content.includes("clinical_model"));
    lastContext=JSON.parse(body.messages[1].content);
    assert.deepEqual(Object.keys(lastContext).sort(),["question","topics"]);
    calls++;
    res.writeHead(200, {"content-type":"application/json"});
    res.end(JSON.stringify({done:true, message:{content:JSON.stringify({
      topic_ids:invalid ? ["invented"] : replyTopics
    })}}));
  }).listen(0, "127.0.0.1");
  await once(provider, "listening");
  const probe = createServer().listen(0, "127.0.0.1");
  await once(probe, "listening");
  const port = probe.address().port;
  await new Promise(resolve => probe.close(resolve));
  const origin = "http://127.0.0.1:" + port;
  try {
    const env = {...process.env, GAME_PORT:String(port), GAME_DB_PATH:join(temporary,"game.sqlite3"),
      LOCALAPPDATA:temporary, GAME_LLM_PROVIDER:"ollama", GAME_LLM_MODEL:"mock",
      GAME_OLLAMA_URL:"http://127.0.0.1:" + provider.address().port};
    delete env.GAME_PULSE_INSTALL;
    delete env.GAME_DEVELOPER_DB_PATH;
    child = spawn(process.execPath, [fileURLToPath(new URL("./server.mjs", import.meta.url))],
      {env, stdio:["ignore","pipe","pipe"], windowsHide:true});
    let output = "";
    child.stderr.on("data", data => { output += data; });
    await new Promise((resolve, reject) => {
      child.stdout.on("data", data => { if (data.toString().includes("Synthetic diagnostic game preview")) resolve(); });
      child.once("error", reject);
      child.once("exit", code => reject(Error("Game exited " + code + " " + output)));
    });
    const get = async path => (await fetch(origin + path)).json();
    const initial = await get("/api/bootstrap?view=workspace");
    const headers = {"content-type":"application/json", Origin:origin, "X-Local-Request":initial.csrf};
    const post = async (path, body) => (await fetch(origin + path, {method:"POST", headers, body:JSON.stringify(body)})).json();
    const started = await post("/api/start", {case_id:initial.catalog.data.clinical_cases[0].id,
      command_id:randomUUID(), database_id:initial.database_id});
    assert.equal(started.status, "committed");
    const play = started.playthrough_id;
    const ask = async () => {
      const state = await get("/api/bootstrap?view=workspace&play=" + play);
      return post("/api/action", {playthrough_id:play, expected_revision:state.projection.revision,
        database_id:state.database_id, command_id:randomUUID(), kind:"ask_patient",
        payload:{question:"Have you had cough, fever and chest pain?", use_model:true}});
    };
    const answer = await ask();
    assert.equal(answer.receipt.status, "committed");
    assert.deepEqual(answer.projection.data.dialogue_history.at(-1).fact_refs, ["cough","fever","chest_pain"]);
    assert.equal(calls, 1);
    invalid = true;
    const rejected = await ask();
    assert.equal(rejected.receipt.status, "dialogue_blocked");
    assert.equal(rejected.projection.revision, answer.projection.revision);
    assert.equal(calls, 2);
    invalid = false;
    replyTopics = ["history", "fatigue"];
    const anaemia = await post("/api/start", {case_id:"new-anaemia",
      command_id:randomUUID(), database_id:initial.database_id});
    assert.equal(anaemia.status, "committed");
    const aPlay = anaemia.playthrough_id;
    const aState = await get("/api/bootstrap?view=workspace&play=" + aPlay);
    const aAnswer = await post("/api/action", {playthrough_id:aPlay, expected_revision:aState.projection.revision,
      database_id:aState.database_id, command_id:randomUUID(), kind:"ask_patient",
      payload:{question:"Have you had joint pain or fatigue?", use_model:true}});
    assert.equal(aAnswer.receipt.status, "committed");
    assert.deepEqual(aAnswer.projection.data.dialogue_history.at(-1).fact_refs, ["history","fatigue"]);
    assert.equal(calls, 3);
    // New family vocabulary crosses the actual Node -> Python -> local mock
    // model bridge as a closed topic vocabulary, never a private patient record.
    const hepatic = await post("/api/start", {case_id:"new-hepatic",
      command_id:randomUUID(), database_id:initial.database_id});
    assert.equal(hepatic.status,"committed");
    const hPlay=hepatic.playthrough_id;
    const askH=async (target,question)=>{
      const state=await get("/api/bootstrap?view=workspace&play="+target);
      return post("/api/action",{playthrough_id:target,expected_revision:state.projection.revision,
        database_id:state.database_id,command_id:randomUUID(),kind:"ask_patient",
        payload:{question,use_model:true}});
    };
    replyTopics=["dark_urine","itch","pale_stool"];
    const hepaticAnswer=await askH(hPlay,"Have you had itching and dark urine and pale stools?");
    assert.equal(hepaticAnswer.receipt.status,"committed");
    assert.deepEqual(hepaticAnswer.projection.data.dialogue_history.at(-1).fact_refs,
                     ["itch","dark_urine","pale_stool"]);
    assert.ok(lastContext.topics.includes("itch"));
    assert.ok(lastContext.topics.includes("dark_urine"));
    assert.equal(calls,4);
    // The very same model recommendation is forbidden on an older case.
    const oldRejected=await askH(play,"Have you had itching?");
    assert.equal(oldRejected.receipt.status,"dialogue_blocked");
    assert.equal(oldRejected.projection.revision,answer.projection.revision);
    assert.ok(!lastContext.topics.includes("itch"));
    assert.equal(calls,5);
    const water=await post("/api/start",{case_id:"new-water-balance",
      command_id:randomUUID(),database_id:initial.database_id});
    assert.equal(water.status,"committed");
    replyTopics=["fluid_loss","headache","nausea"];
    const waterAnswer=await askH(water.playthrough_id,"Have you had a headache, nausea and diarrhoea?");
    assert.equal(waterAnswer.receipt.status,"committed");
    assert.deepEqual(waterAnswer.projection.data.dialogue_history.at(-1).fact_refs,
                     ["headache","nausea","fluid_loss"]);
    assert.ok(lastContext.topics.includes("headache"));
    assert.ok(!lastContext.topics.includes("itch"));
    assert.equal(calls,6);
    const hepaticRejected=await askH(hPlay,"Have you had a headache?");
    assert.equal(hepaticRejected.receipt.status,"dialogue_blocked");
    assert.equal(hepaticRejected.projection.revision,hepaticAnswer.projection.revision);
    assert.ok(lastContext.topics.includes("itch"));
    assert.ok(!lastContext.topics.includes("headache"));
    assert.equal(calls,7);
    const adrenal=await post("/api/start",{case_id:"new-adrenal",command_id:randomUUID(),database_id:initial.database_id});
    assert.equal(adrenal.status,"committed");
    replyTopics=["salt_craving","skin_change","weight_change","confusion","nausea"];
    const adrenalAnswer=await askH(adrenal.playthrough_id,"Have you had nausea, confusion, weight loss, skin darkening and salt cravings?");
    assert.equal(adrenalAnswer.receipt.status,"committed");
    assert.deepEqual(adrenalAnswer.projection.data.dialogue_history.at(-1).fact_refs,["nausea","confusion","weight_change","skin_change","salt_craving"]);
    assert.ok(lastContext.topics.includes("salt_craving"));
    assert.ok(!lastContext.topics.includes("itch"));
    assert.equal(calls,8);
    const waterRejected=await askH(water.playthrough_id,"Have you had salt cravings?");
    assert.equal(waterRejected.receipt.status,"dialogue_blocked");
    assert.equal(waterRejected.projection.revision,waterAnswer.projection.revision);
    assert.ok(!lastContext.topics.includes("salt_craving"));
    assert.equal(calls,9);
    const thyroid=await post("/api/start",{case_id:"new-thyroid",command_id:randomUUID(),database_id:initial.database_id});
    assert.equal(thyroid.status,"committed");
    replyTopics=["sleep_change","palpitations"];
    const thyroidAnswer=await askH(thyroid.playthrough_id,"Have you had palpitations and trouble sleeping?");
    assert.equal(thyroidAnswer.receipt.status,"committed");
    assert.deepEqual(thyroidAnswer.projection.data.dialogue_history.at(-1).fact_refs,["palpitations","sleep_change"]);
    assert.ok(lastContext.topics.includes("sleep_change"));assert.ok(!lastContext.topics.includes("salt_craving"));
    assert.equal(calls,10);
    const priorRejected=await askH(adrenal.playthrough_id,"Have you had difficulty sleeping?");
    assert.equal(priorRejected.receipt.status,"dialogue_blocked");
    assert.equal(priorRejected.projection.revision,adrenalAnswer.projection.revision);
    assert.ok(!lastContext.topics.includes("sleep_change"));assert.equal(calls,11);
    const nutrition=await post("/api/start",{case_id:"new-nutrition",command_id:randomUUID(),database_id:initial.database_id});
    assert.equal(nutrition.status,"committed");replyTopics=["imbalance","paresthesia"];
    const nutritionAnswer=await askH(nutrition.playthrough_id,"Have you had tingling and trouble with balance?");
    assert.equal(nutritionAnswer.receipt.status,"committed");assert.deepEqual(nutritionAnswer.projection.data.dialogue_history.at(-1).fact_refs,["paresthesia","imbalance"]);
    assert.ok(lastContext.topics.includes("paresthesia"));assert.ok(!lastContext.topics.includes("tremor"));assert.equal(calls,12);
    const thyroidRejected=await askH(thyroid.playthrough_id,"Have you had tingling and trouble with balance?");
    assert.equal(thyroidRejected.receipt.status,"dialogue_blocked");assert.equal(thyroidRejected.projection.revision,thyroidAnswer.projection.revision);
    assert.ok(!lastContext.topics.includes("paresthesia"));assert.equal(calls,13);
  } finally {
    if (child && child.exitCode === null) { child.kill(); await once(child, "exit"); }
    await new Promise(resolve => provider.close(resolve));
    await rm(temporary, {recursive:true, force:true, maxRetries:8, retryDelay:200});
  }
});
