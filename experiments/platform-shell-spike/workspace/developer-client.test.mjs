import test from "node:test";
import assert from "node:assert/strict";
import { DeveloperClient, parseDeveloperPending } from "./developer-client.mjs";

const database = "a".repeat(32);
const uuid = "11111111-1111-4111-8111-111111111111";
function storage() {
  const values = new Map();
  return { values, getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value),
    removeItem: key => values.delete(key) };
}
function fixture(store, options = {}) {
  const sent = [];
  const backend = options.backend || { revision: 0, receipts: new Map() };
  const fetcher = async (path, init) => {
    const body = init.body ? JSON.parse(init.body) : null;
    sent.push({ path, body });
    let response;
    if (path.endsWith("session")) response = { enabled: true, authorized: true };
    else if (path.endsWith("state")) response = { status: "ok", database_id: database, revision: backend.revision,
      rules: [], configurations: [], checkpoints: [] };
    else if (path.endsWith("command")) {
      if (options.blocked) response = { status: "restore_blocked" };
      else if (backend.receipts.has(body.command_id)) response = { status: "committed", replayed: true };
      else {
        backend.receipts.set(body.command_id, true); backend.revision++;
        if (options.lose) throw Error("lost");
        response = { status: "committed", replayed: false };
      }
    } else response = { status: "authorized" };
    return { ok: true, status: 200, json: async () => response };
  };
  const client = new DeveloperClient({ fetcher, csrf: () => "csrf", storage: store, uuid: () => uuid });
  return { client, sent, backend };
}

test("a lost response is recovered with the same command after reload", async () => {
  const store = storage();
  const first = fixture(store, { lose: true });
  await first.client.initialize();
  assert.equal(await first.client.command("advance", { duration_ms: 1000 }), false);
  assert.equal(first.client.getSnapshot().pending, true);
  const saved = [...store.values.values()][0];
  assert.ok(parseDeveloperPending(saved));
  const second = fixture(store, { backend: first.backend });
  await second.client.initialize();
  assert.equal(await second.client.retry(), true);
  assert.deepEqual(second.sent.find(v => v.path.endsWith("command")).body,
    first.sent.find(v => v.path.endsWith("command")).body);
  assert.equal(store.values.size, 0);
  assert.equal(first.backend.revision, 1);
});

test("a blocked retry preserves the potentially committed command", async () => {
  const store = storage(), first = fixture(store, { lose: true });
  await first.client.initialize();
  await first.client.command("advance", { duration_ms: 1000 });
  const saved = [...store.values.values()][0];
  const second = fixture(store, { backend: first.backend, blocked: true });
  await second.client.initialize();
  assert.equal(await second.client.retry(), false);
  assert.equal(second.client.getSnapshot().pending, true);
  assert.equal([...store.values.values()][0], saved);
});

test("unreadable journals block changes and credentials are never journaled", async () => {
  const store = storage();
  store.setItem("medical-game.developer.pending.v1", "{");
  const { client } = fixture(store);
  await client.initialize();
  assert.equal(client.getSnapshot().unreadable, true);
  assert.equal(await client.command("advance", { duration_ms: 1 }), false);
  client.discard();
  await client.login("secret-token");
  assert.equal(store.values.size, 0);
  assert.equal(parseDeveloperPending(JSON.stringify({ token: "secret-token" })), null);
});
