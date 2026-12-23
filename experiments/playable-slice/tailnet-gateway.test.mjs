import test from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { once } from 'node:events';
import { createTailnetGateway } from './tailnet-gateway.mjs';

const origin = 'https://example.tail123.ts.net:8451';
const owner = 'owner@example.test';
async function unusedPort() {
  const server = createServer().listen(0, '127.0.0.1');
  await once(server, 'listening');
  const port = server.address().port;
  await new Promise(resolve => server.close(resolve));
  return port;
}

test('rejects unsafe configuration', async () => {
  const config = { origin, login: owner, gatewayPort: 18789, targetPort: 8787 };
  for (const change of [{ origin: 'http://example.ts.net:8451' }, { origin: 'https://example.test:8451' },
    { origin: 'https://example.ts.net:8451/path' }, { login: '' }, { gatewayPort: 8787 }])
    assert.throws(() => createTailnetGateway({ ...config, ...change }));
});

test('enforces identity and origin and forwards only local requests', async t => {
  const backend = createServer(async (req, res) => {
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    res.writeHead(200, { 'content-type': 'application/json', 'set-cookie': 'session=abc; HttpOnly; SameSite=Strict' });
    res.end(JSON.stringify({ url: req.url, headers: req.headers, body: Buffer.concat(chunks).toString() }));
  }).listen(0, '127.0.0.1');
  await once(backend, 'listening');
  t.after(() => new Promise(resolve => backend.close(resolve)));
  const gatewayPort = await unusedPort();
  const targetPort = backend.address().port;
  const gateway = createTailnetGateway({ origin, login: owner, gatewayPort, targetPort });
  gateway.listen();
  await once(gateway.server, 'listening');
  t.after(() => new Promise(resolve => gateway.server.close(resolve)));
  const base = `http://127.0.0.1:${gatewayPort}`;
  const headers = { 'Tailscale-User-Login': owner, Origin: origin, 'X-Local-Request': 'csrf' };
  assert.equal((await fetch(base)).status, 403);
  assert.equal((await fetch(base, { headers: { ...headers, 'Tailscale-User-Login': 'other@example.test' } })).status, 403);
  assert.equal((await fetch(base, { method: 'POST', headers: { ...headers, Origin: 'https://evil.test' } })).status, 403);
  assert.equal((await fetch(base, { headers: { ...headers, 'Sec-Fetch-Site': 'cross-site' } })).status, 403);
  const response = await fetch(base + '/api/action?x=1', { method: 'POST',
    headers: { ...headers, 'content-type': 'application/json', 'X-Forwarded-Host': 'evil.test' }, body: '{"x":1}' });
  assert.equal(response.status, 200);
  assert.match(response.headers.get('set-cookie'), /; Secure$/);
  const result = await response.json();
  assert.equal(result.url, '/api/action?x=1');
  assert.equal(result.headers.host, `127.0.0.1:${targetPort}`);
  assert.equal(result.headers.origin, `http://127.0.0.1:${targetPort}`);
  assert.equal(result.headers['tailscale-user-login'], undefined);
  assert.equal(result.headers['x-forwarded-host'], undefined);
  assert.equal(result.body, '{"x":1}');
  const auth = await fetch(base + '/api/auth/start', { method: 'POST', headers, body: '{}' });
  assert.equal((await auth.json()).error, 'sign_in_on_host_required');
  assert.equal((await fetch(base + '/auth/callback?code=x', { headers })).status, 403);
});
