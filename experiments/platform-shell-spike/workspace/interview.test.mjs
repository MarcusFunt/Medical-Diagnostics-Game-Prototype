import test from "node:test";
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { WorkspaceClient } from "./client.mjs";
import { PENDING_KEY } from "../../playable-slice/pending-request.mjs";
import * as serverModule from "../../playable-slice/server.mjs";

const db = "a".repeat(32);
const play = "demo-" + "1".repeat(32);
function storage() {
  const values = new Map();
  return { getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value),
    removeItem: key => values.delete(key) };
}
function fixture() {
  let connected = true, cause = null, lose = false, authUrl = "https://auth.openai.com/api/accounts/authorize?state=test";
  let projection = { target_id: play, revision: 0, elapsed_ms: 0, status: "active",
    data: { case_id: "Fixture-A", dialogue_history: [] } };
  const requests = [], receipts = new Map();
  async function fetcher(path, options) {
    let data;
    if (path.startsWith("/api/bootstrap")) {
      const selected = new URL(path, "http://local").searchParams.get("play");
      data = { status: "ok", database_id: db, csrf: "local", auth: { connected, model: connected ? "luna" : null },
        catalog: { data: { playable_case_ids: ["Fixture-A"] } },
        sessions: [{ playthrough_id: play, case_id: "Fixture-A", status: "active", elapsed_ms: 0 }],
        projection: selected === play ? projection : null };
    } else {
      const body = JSON.parse(options.body);
      requests.push({ path, body });
      if (path === "/api/auth/start") data = { url: authUrl };
      else if (path === "/api/auth/logout") { connected = false; data = { connected: false }; }
      else if (path === "/api/action") {
        if (receipts.has(body.command_id)) data = receipts.get(body.command_id);
        else if (cause) data = { receipt: { status: "dialogue_blocked", data: { cause } }, projection };
        else {
          const utterance = { question: body.payload.question, answer: "I remember one prior episode.",
            fact_refs: ["subjective-prior-episodes"], subjective_report: true, at_ms: 0 };
          projection = { ...projection, revision: projection.revision + 1,
            data: { ...projection.data, dialogue_history: [...projection.data.dialogue_history, utterance] } };
          data = { receipt: { status: "committed", data: { utterance } }, projection };
          receipts.set(body.command_id, data);
        }
        if (lose) { lose = false; throw Error("lost"); }
      } else throw Error("unexpected " + path);
    }
    return { ok: true, json: async () => structuredClone(data) };
  }
  return { fetcher, requests, block: value => { cause = value; }, loseNext: () => { lose = true; },
    setConnected: value => { connected = value; }, setAuthUrl: value => { authUrl = value; },
    history: () => projection.data.dialogue_history };
}
const clientFor = (server, store) => new WorkspaceClient({ fetcher: server.fetcher, storage: store, uuid: randomUUID });

test("interview draft survives reload and clears only after a committed response", async () => {
  const server = fixture(), store = storage(), client = clientFor(server, store);
  await client.initialize(play);
  client.setInterviewQuestion("  Prior episodes?  ");
  const restored = clientFor(server, store);
  await restored.initialize(play);
  assert.equal(restored.getSnapshot().interviewQuestion, "  Prior episodes?  ");
  assert.equal(await restored.askPatient(), true);
  assert.equal(restored.getSnapshot().interviewQuestion, "");
  assert.equal(restored.getSnapshot().projection.data.dialogue_history.length, 1);
  assert.equal(server.requests.at(-1).body.payload.question, "Prior episodes?");
  const again = clientFor(server, store);
  await again.initialize(play);
  assert.equal(again.getSnapshot().interviewQuestion, "");
});

test("blocked responses retain the draft and expose a safe explanation", async () => {
  const server = fixture(), store = storage(), client = clientFor(server, store);
  await client.initialize(play);
  client.setInterviewQuestion("Prior episodes?");
  server.block("luna_auth_required");
  assert.equal(await client.askPatient(), false);
  assert.equal(client.getSnapshot().interviewQuestion, "Prior episodes?");
  assert.match(client.getSnapshot().interviewIssue, /sign.in/i);
  assert.equal(client.getSnapshot().pending, false);
  assert.equal(store.getItem(PENDING_KEY), null);
  assert.equal(server.history().length, 0);
  server.block(null);
  assert.equal(await client.askPatient(), true);
  assert.equal(client.getSnapshot().interviewIssue, null);
});

test("a lost committed interview retries the same command after reload without duplicating history", async () => {
  const server = fixture(), store = storage(), client = clientFor(server, store);
  await client.initialize(play);
  client.setInterviewQuestion("Prior history?");
  server.loseNext();
  assert.equal(await client.askPatient(), false);
  const pending = store.getItem(PENDING_KEY);
  assert.ok(pending);
  const restored = clientFor(server, store);
  await restored.initialize();
  assert.equal(restored.getSnapshot().interviewQuestion, "Prior history?");
  assert.equal(await restored.retry(), true);
  assert.deepEqual(server.requests[0], server.requests[1]);
  assert.equal(server.history().length, 1);
  assert.equal(restored.getSnapshot().interviewQuestion, "");
  assert.equal(store.getItem(PENDING_KEY), null);
});

test("unavailable authentication and invalid questions cannot send interview commands", async () => {
  const server = fixture(), store = storage(), client = clientFor(server, store);
  server.setConnected(false);
  await client.initialize(play);
  client.setInterviewQuestion("Prior episodes?");
  assert.equal(await client.askPatient(), false);
  server.setConnected(true);
  await client.refresh();
  client.setInterviewQuestion("   ");
  assert.equal(await client.askPatient(), false);
  client.setInterviewQuestion("x".repeat(501));
  assert.equal(await client.askPatient(), false);
  assert.equal(server.requests.length, 0);
});

test("sign-in returns only a trusted authorization URL and requests the selected workspace", async () => {
  const server = fixture(), store = storage(), client = clientFor(server, store);
  server.setConnected(false);
  await client.initialize(play);
  const url = await client.beginSignIn();
  assert.match(url, /^https:\/\/auth\.openai\.com\//);
  assert.equal(server.requests[0].body.return_to, "/workspace/?play=" + play);
  server.setAuthUrl("https://example.com/authorize");
  assert.equal(await client.beginSignIn(), false);
  assert.equal(await client.signOut(), true);
  assert.equal(client.getSnapshot().auth.connected, false);
});

test("OAuth return paths are limited to the workspace and canonical encounter IDs", () => {
  assert.equal(serverModule.workspaceReturnPath("/workspace/?play=" + play), "/workspace/?play=" + play);
  assert.equal(serverModule.workspaceReturnPath("/workspace/"), "/workspace/");
  for (const path of ["https://example.com/", "//example.com", "/workspace/../", "/workspace/?play=x&next=evil", "/"])
    assert.equal(serverModule.workspaceReturnPath(path), null);
});

test("failed draft storage blocks sending until the draft can be saved", async () => {
  const server = fixture(), store = storage();
  let fail = true;
  const flaky = { ...store, setItem(key, value) {
    if (fail && key.startsWith("medical-game.interview-draft.")) throw Error("quota");
    store.setItem(key, value);
  } };
  const client = clientFor(server, flaky);
  await client.initialize(play);
  assert.equal(client.setInterviewQuestion("Prior history?"), false);
  assert.equal(client.getSnapshot().interviewDraftError, true);
  assert.equal(await client.askPatient(), false);
  assert.equal(server.requests.length, 0);
  fail = false;
  assert.equal(client.setInterviewQuestion(client.getSnapshot().interviewQuestion), true);
  assert.equal(await client.askPatient(), true);
});

test("a failed refresh after commit keeps the request for idempotent recovery", async () => {
  const server = fixture(), store = storage();
  let fail = false;
  const fetcher = async (path, options) => {
    if (path.startsWith("/api/bootstrap") && fail) { fail = false; throw Error("offline"); }
    const response = await server.fetcher(path, options);
    if (path === "/api/action") fail = true;
    return response;
  };
  const client = new WorkspaceClient({ fetcher, storage: store, uuid: randomUUID });
  await client.initialize(play);
  client.setInterviewQuestion("Prior history?");
  assert.equal(await client.askPatient(), false);
  assert.ok(store.getItem(PENDING_KEY));
  const recovered = clientFor(server, store);
  await recovered.initialize();
  assert.equal(await recovered.retry(), true);
  assert.deepEqual(server.requests[0], server.requests[1]);
  assert.equal(server.history().length, 1);
  assert.equal(recovered.getSnapshot().interviewQuestion, "");
});
