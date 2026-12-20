import test from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:net";
import { once } from "node:events";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

test("consent can be restarted and only matching states consume an attempt", async () => {
  const temporary = await mkdtemp(join(tmpdir(), "medical-auth-test-"));
  const probe = createServer();
  await new Promise(resolve => probe.listen(0, "127.0.0.1", resolve));
  const port = probe.address().port;
  await new Promise(resolve => probe.close(resolve));
  process.env.GAME_PORT = String(port);
  process.env.GAME_DB_PATH = join(temporary, "test.sqlite3");
  process.env.LOCALAPPDATA = temporary;
  const localFetch = globalThis.fetch;
  globalThis.fetch = async input => {
    assert.equal(String(input), "https://auth.openai.com/.well-known/openid-configuration");
    return Response.json({ issuer: "https://auth.openai.com",
      authorization_endpoint: "https://auth.openai.com/api/accounts/authorize",
      token_endpoint: "https://auth.openai.com/api/accounts/oauth/token",
      jwks_uri: "https://auth.openai.com/jwks", revocation_endpoint: "https://auth.openai.com/revoke" });
  };
  let server;
  try {
    const { launch } = await import("./server.mjs");
    server = launch();
    await once(server, "listening");
    const origin = "http://127.0.0.1:" + port;
    const bootstrap = await (await localFetch(origin + "/api/bootstrap?view=workspace")).json();
    const start = async returnTo => {
      const response = await localFetch(origin + "/api/auth/start", { method: "POST",
        headers: { Origin: origin, "Content-Type": "application/json", "X-Local-Request": bootstrap.csrf },
        body: JSON.stringify({ return_to: returnTo }) });
      assert.equal(response.status, 200);
      return new URL((await response.json()).url).searchParams.get("state");
    };
    const callback = state => localFetch(origin + "/auth/callback?" +
      new URLSearchParams({ state, error: "access_denied" }), { redirect: "manual" });
    const destination = "/workspace/?play=demo-" + "1".repeat(32);
    const first = await start(destination), second = await start(destination);
    assert.ok(first && second && first !== second);
    const unknown = await callback("unknown");
    assert.equal(unknown.status, 200);
    assert.match(await unknown.text(), /invalid_oauth_state/);
    const deniedFirst = await callback(first);
    assert.equal(deniedFirst.status, 302);
    assert.equal(deniedFirst.headers.get("location"), destination + "&signin=failed");
    const deniedSecond = await callback(second);
    assert.equal(deniedSecond.headers.get("location"), destination + "&signin=failed");
    const replay = await callback(first);
    assert.equal(replay.status, 200);
    assert.match(await replay.text(), /invalid_oauth_state/);
    const legacy = await start("https://example.com/");
    const legacyDenied = await callback(legacy);
    assert.equal(legacyDenied.status, 200);
    assert.match(await legacyDenied.text(), /oauth_denied/);
  } finally {
    globalThis.fetch = localFetch;
    if (server) await new Promise(resolve => server.close(resolve));
    await rm(temporary, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
  }
});
