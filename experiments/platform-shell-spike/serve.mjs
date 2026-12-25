import { createServer } from "node:http";
import { createHash } from "node:crypto";
import { readFile, stat } from "node:fs/promises";
import { extname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const dist = fileURLToPath(new URL("./dist/", import.meta.url));
const pinnedHash = "4899f6454a770362b3db426ab10cfa73e18f5b03a33b315b864d31429af287f4";
let bundle = null;
if (process.env.PME_BUNDLE) {
  bundle = await readFile(process.env.PME_BUNDLE);
  if (createHash("sha256").update(bundle).digest("hex") !== pinnedHash) throw Error("PME bundle hash mismatch");
}
const mime = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml", ".webp": "image/webp" };
function send(res, status, content, type) {
  res.writeHead(status, { "Content-Type": type, "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" });
  res.end(content);
}
const server = createServer(async (req, res) => {
  if (req.method !== "GET") return send(res, 405, "Method not allowed", "text/plain");
  let path;
  try { path = decodeURIComponent(new URL(req.url, "http://127.0.0.1").pathname); }
  catch { return send(res, 400, "Invalid path", "text/plain"); }
  if (path === "/spike-capabilities") return send(res, 200, JSON.stringify({ pme: !!bundle }), mime[".json"]);
  if (path === "/patient-monitor.iife.js")
    return bundle ? send(res, 200, bundle, mime[".js"]) : send(res, 404, "PME unavailable", "text/plain");
  const file = resolve(dist, "." + (path === "/" ? "/index.html" : path));
  const rel = relative(dist, file);
  if (!rel || rel === ".." || rel.startsWith(".." + sep) || !mime[extname(file)])
    return send(res, 404, "Not found", "text/plain");
  try {
    if (!(await stat(file)).isFile()) throw Error();
    return send(res, 200, await readFile(file), mime[extname(file)]);
  } catch { return send(res, 404, "Not found", "text/plain"); }
});
server.listen(Number(process.env.PORT ?? 4178), "127.0.0.1", () => {
  console.log("Listening http://127.0.0.1:" + server.address().port);
});
