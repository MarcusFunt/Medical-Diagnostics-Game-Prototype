import test from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:net";
import { once } from "node:events";
import { randomUUID } from "node:crypto";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

test("local lab compares models and routes a selected fixture into the clinical interview", { timeout: 120000 }, async () => {
  const temporary = await mkdtemp(join(tmpdir(), "medical-model-lab-"));
  const probe = createServer();
  await new Promise(resolve => probe.listen(0, "127.0.0.1", resolve));
  const port = probe.address().port;
  await new Promise(resolve => probe.close(resolve));
  process.env.GAME_PORT = String(port);
  process.env.GAME_DB_PATH = join(temporary, "test.sqlite3");
  process.env.LOCALAPPDATA = temporary;
  process.env.GAME_LLM_PROVIDER = "fixture";
  process.env.GAME_LLM_MODEL = "fixture-echo-v1";
  delete process.env.GAME_PULSE_INSTALL;
  let server;
  try {
    const { launch, workspaceReturnPath } = await import("./server.mjs");
    server = launch();
    await once(server, "listening");
    const origin = "http://127.0.0.1:" + port;
    const get = async path => fetch(origin + path);
    const settings = await (await get("/api/model-lab")).json();
    assert.deepEqual(settings.defaultSelection, { providerId: "siwc", modelId: "gpt-6-luna" });
    assert.equal(settings.selection.providerId, "fixture");
    assert.equal((await get("/models/")).status, 200);
    assert.equal((await get("/model-lab.mjs")).status, 200);
    assert.equal((await get("/model-lab.css")).status, 200);
    assert.equal(workspaceReturnPath("/models/"), "/models/");
    assert.equal(workspaceReturnPath("https://example.com/models/"), null);
    const post = (path, body, valid = true) => fetch(origin + path, { method: "POST",
      headers: { "Content-Type": "application/json", Origin: origin,
        ...(valid ? { "X-Local-Request": settings.csrf } : {}) }, body: JSON.stringify(body) });
    assert.equal((await post("/api/model-lab/select", {}, false)).status, 403);
    const listed = await (await post("/api/model-lab/list", { providerId: "fixture" })).json();
    assert.equal(listed.models.length, 2);
    const targets = listed.models.map(m => ({ providerId: "fixture", modelId: m.id }));
    const run = await (await post("/api/model-lab/run", { targets, input: "hello" })).json();
    assert.deepEqual(run.results.map(r => r.text), ["hello", "HELLO"]);
    const duplicate = await (await post("/api/model-lab/run", { targets: [targets[0], targets[0]], input: "x" })).json();
    assert.equal(duplicate.error, "duplicate_target");
    const selected = await (await post("/api/model-lab/select", { target: targets[1] })).json();
    assert.equal(selected.selection.modelId, "fixture-uppercase-v1");
    const bootstrap = await (await get("/api/bootstrap?view=workspace")).json();
    assert.equal(bootstrap.status, "ok");
    assert.equal(bootstrap.auth.model, "fixture-uppercase-v1");
    const start = await (await post("/api/start", { case_id: "new-clinical",
      command_id: randomUUID(), database_id: bootstrap.database_id })).json();
    assert.equal(start.status, "committed");
    const projection = start.projection;
    const action = await (await post("/api/action", { playthrough_id: projection.target_id,
      expected_revision: projection.revision, database_id: bootstrap.database_id, command_id: randomUUID(),
      kind: "ask_patient", payload: { question: "Do you have a cough?", use_model: true } })).json();
    assert.equal(action.receipt.status, "committed");
    assert.equal(action.projection.data.clinical.evidence[0].body.answer, "I'm not sure about that.");
  } finally {
    if (server) await new Promise(resolve => server.close(resolve));
    await rm(temporary, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
  }
});
