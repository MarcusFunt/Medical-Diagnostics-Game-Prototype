import { createServer, request } from 'node:http';
import { pathToFileURL } from 'node:url';

const MAX_BODY = 256 * 1024;
const RESPONSE_HEADERS = ['content-type', 'cache-control', 'content-security-policy',
  'x-content-type-options', 'referrer-policy', 'location', 'set-cookie', 'content-length'];

function port(value) {
  const n = Number(value);
  if (!Number.isInteger(n) || n < 1024 || n > 65535) throw Error('invalid_port');
  return n;
}

function reply(res, status, error) {
  if (res.headersSent) return res.destroy();
  res.writeHead(status, { 'content-type': 'application/json; charset=utf-8',
    'cache-control': 'no-store', 'x-content-type-options': 'nosniff' });
  res.end(JSON.stringify({ status: 'error', error }));
}

async function readBody(req) {
  const chunks = [];
  let length = 0;
  for await (const chunk of req) {
    length += chunk.length;
    if (length > MAX_BODY) throw Error('body_too_large');
    chunks.push(chunk);
  }
  return Buffer.concat(chunks, length);
}

// Tailscale Serve supplies and sanitizes the identity header. This listener
// stays on loopback and accepts only the configured tailnet user's identity.
export function createTailnetGateway({ origin, login, gatewayPort, targetPort }) {
  const publicUrl = new URL(origin);
  const listenPort = port(gatewayPort);
  const localPort = port(targetPort);
  if (publicUrl.protocol !== 'https:' || !publicUrl.hostname.endsWith('.ts.net') ||
      !publicUrl.port || publicUrl.pathname !== '/' || publicUrl.search || publicUrl.hash ||
      publicUrl.username || publicUrl.password || listenPort === localPort ||
      typeof login !== 'string' || !login.trim() || /[\r\n]/.test(login)) throw Error('invalid_gateway_config');
  const owner = login.trim().toLowerCase();
  const localOrigin = `http://127.0.0.1:${localPort}`;
  const allowedHosts = new Set([publicUrl.host, `127.0.0.1:${listenPort}`]);

  const server = createServer({ maxHeaderSize: 16384 }, async (req, res) => {
    try {
      if (!allowedHosts.has(String(req.headers.host || '').toLowerCase()) ||
          String(req.headers['tailscale-user-login'] || '').toLowerCase() !== owner)
        return reply(res, 403, 'tailnet_identity_required');
      if (req.headers['sec-fetch-site'] === 'cross-site' ||
          (req.headers.origin && req.headers.origin !== publicUrl.origin))
        return reply(res, 403, 'invalid_origin');
      if (!['GET', 'HEAD', 'POST'].includes(req.method) || !req.url?.startsWith('/') || req.url.startsWith('//'))
        return reply(res, 405, 'method_or_path_not_allowed');
      if (req.method === 'POST' && req.headers.origin !== publicUrl.origin)
        return reply(res, 403, 'invalid_origin');
      const path = new URL(req.url, publicUrl).pathname;
      if (path === '/api/auth/start') return reply(res, 200, 'sign_in_on_host_required');
      if (path.startsWith('/auth/')) return reply(res, 403, 'sign_in_on_host_required');
      if (Number(req.headers['content-length'] || 0) > MAX_BODY) return reply(res, 413, 'body_too_large');
      const body = req.method === 'POST' ? await readBody(req) : null;
      const headers = { host: `127.0.0.1:${localPort}` };
      for (const name of ['accept', 'content-type', 'x-local-request', 'cookie'])
        if (req.headers[name]) headers[name] = req.headers[name];
      if (body) {
        headers.origin = localOrigin;
        headers['content-length'] = String(body.length);
      }
      const upstream = request({ host: '127.0.0.1', port: localPort, path: req.url,
        method: req.method, headers, timeout: 180000 }, response => {
        const out = {};
        for (const name of RESPONSE_HEADERS) if (response.headers[name]) out[name] = response.headers[name];
        if (out.location && (!out.location.startsWith('/') || out.location.startsWith('//'))) {
          response.resume();
          return reply(res, 502, 'invalid_upstream_redirect');
        }
        if (out['set-cookie']) out['set-cookie'] = out['set-cookie'].map(c => /;\s*Secure(?:;|$)/i.test(c) ? c : c + '; Secure');
        res.writeHead(response.statusCode || 502, out);
        response.on('error', () => res.destroy());
        response.pipe(res);
      });
      upstream.on('timeout', () => upstream.destroy(Error('upstream_timeout')));
      upstream.on('error', () => reply(res, 502, 'game_unavailable'));
      res.on('close', () => { if (!res.writableEnded) upstream.destroy(); });
      upstream.end(body || undefined);
    } catch (error) {
      reply(res, error.message === 'body_too_large' ? 413 : 400, 'invalid_request');
    }
  });
  server.requestTimeout = 30000;
  return { server, listen: () => server.listen(listenPort, '127.0.0.1') };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const gateway = createTailnetGateway({ origin: process.env.GAME_TAILNET_ORIGIN,
    login: process.env.GAME_TAILNET_LOGIN, gatewayPort: process.env.GAME_TAILNET_GATEWAY_PORT || 18789,
    targetPort: process.env.GAME_PORT || 8787 });
  gateway.server.on('listening', () => console.log('Private game gateway listening on loopback.'));
  gateway.listen();
}
