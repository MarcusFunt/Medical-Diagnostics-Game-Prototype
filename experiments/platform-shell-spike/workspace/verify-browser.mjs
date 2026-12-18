import { chromium } from "playwright-core";
import { createServer } from "node:net";
import { spawn } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { mkdir, mkdtemp, rm } from "node:fs/promises";
import { createHash } from "node:crypto";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const chrome = [process.env.CHROME_PATH, "/usr/bin/chromium", "/usr/bin/google-chrome",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].filter(Boolean).find(existsSync);
if (!chrome) throw Error("Set CHROME_PATH to an installed Chromium browser.");
const python = process.env.GAME_TEST_PYTHON || process.env.PYTHON ||
  (existsSync("D:/pulse-stage1-20261124/venv-isolated/Scripts/python.exe")
    ? "D:/pulse-stage1-20261124/venv-isolated/Scripts/python.exe" : "python");
const native = process.env.WORKSPACE_TEST_NATIVE === "1";
if (native) {
  const pinned = [
    [process.env.GAME_PULSE_INSTALL, "bin/PyPulse.cp311-win_amd64.pyd", "98d508df18094801477c9cd49bd18cefda2cd791089f62abb4882d6ce92dcc86"],
    [process.env.GAME_PULSE_INSTALL, "bin/states/StandardMale@0s.json", "796bf4253381c249ea8d0a1e15f106024a7a321c76495ecbeda0a6b93949ab91"],
    [process.env.GAME_PME_DIR, "patient-monitor.iife.js", "4899f6454a770362b3db426ab10cfa73e18f5b03a33b315b864d31429af287f4"],
  ];
  for (const [directory, file, hash] of pinned) {
    if (!directory || createHash("sha256").update(readFileSync(join(directory, file))).digest("hex") !== hash)
      throw Error("Missing or incorrect native dependency: " + file);
  }
}
const temporary = await mkdtemp(join(tmpdir(), "medical-workspace-test-"));
const portProbe = createServer();
await new Promise(resolve => portProbe.listen(0, "127.0.0.1", resolve));
const port = portProbe.address().port;
await new Promise(resolve => portProbe.close(resolve));
const origin = "http://127.0.0.1:" + port;
const env = { ...process.env, GAME_PORT: String(port), GAME_DB_PATH: join(temporary, "test.sqlite3"),
  LOCALAPPDATA: temporary, PYTHON: python, PYTHONDONTWRITEBYTECODE: "1" };
if (!native) {
  delete env.GAME_PULSE_INSTALL;
  delete env.GAME_PME_DIR;
}
let evidence;
if (process.env.WORKSPACE_EVIDENCE_DIR) {
  await mkdir(process.env.WORKSPACE_EVIDENCE_DIR, { recursive: true });
  evidence = await mkdtemp(join(process.env.WORKSPACE_EVIDENCE_DIR, "workspace-"));
}
const server = spawn(process.execPath, ["server.mjs"], {
  cwd: fileURLToPath(new URL("../../playable-slice/", import.meta.url)), env,
  stdio: ["ignore", "pipe", "pipe"], windowsHide: true,
});
let browser, stderr = "";
server.stderr.on("data", data => { stderr += data.toString(); });
try {
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(Error("Server startup timed out: " + stderr)), 15000);
    server.stdout.on("data", data => {
      if (data.toString().includes("preview:")) { clearTimeout(timer); resolve(); }
    });
    server.once("exit", code => { clearTimeout(timer); reject(Error("Server exited " + code + ": " + stderr)); });
  });
  browser = await chromium.launch({ executablePath: chrome, headless: true,
    args: process.platform === "linux" ? ["--no-sandbox"] : [] });
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  if (native) page.setDefaultTimeout(90000);
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  const response = await page.goto(origin + "/workspace/");
  assert.equal(response.status(), 200);
  assert.match(response.headers()["content-security-policy"], /script-src 'self'/);
  await page.getByRole("button", { name: "New play · Fixture-A" }).waitFor();
  await page.keyboard.press("Tab");
  assert.equal(await page.evaluate(() => document.activeElement?.textContent?.trim()), "Skip to workspace");
  await page.getByRole("button", { name: "New play · Fixture-A" }).click();
  await page.getByRole("heading", { name: "Patient monitor" }).waitFor();
  if (native) await page.waitForFunction(() =>
    document.querySelector(".work-monitor")?.dataset.monitorState === "ready", null, { timeout: 90000 });
  if (evidence) await page.screenshot({ path: join(evidence, "encounter.png"), fullPage: true });
  await page.evaluate(() => { window.workspaceTestMonitor = document.querySelector(".work-monitor"); });
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  assert.ok(await page.evaluate(() => window.workspaceTestMonitor === document.querySelector(".work-monitor")));
  if (evidence) await page.screenshot({ path: join(evidence, "investigations.png"), fullPage: true });
  await page.getByRole("button", { name: "Order A" }).click();
  await page.getByRole("button", { name: "Order T" }).waitFor();
  // Let the server commit once, then simulate losing the browser response.
  await page.route("**/api/action", async route => {
    const result = await route.fetch();
    assert.equal(result.status(), 200);
    await result.body();
    await route.abort("failed");
  }, { times: 1 });
  await page.getByRole("button", { name: "Order T" }).click();
  await page.getByRole("button", { name: "Retry same request" }).waitFor();
  const pending = await page.evaluate(() => sessionStorage.getItem("medical-game.pending.v1"));
  assert.ok(pending);
  await page.reload();
  await page.getByRole("button", { name: "Retry same request" }).click();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  await page.getByRole("button", { name: "Advance to 9 s" }).click();
  await page.getByRole("button", { name: "Inspect T" }).click();
  await page.getByRole("region", { name: "Released result" }).waitFor();
  await page.getByRole("button", { name: "Reasoning", exact: true }).click();
  await page.getByLabel("Leading diagnosis").selectOption("DX-A");
  await page.getByRole("button", { name: "Submit diagnosis" }).click();
  await page.getByRole("heading", { name: "Encounter debrief" }).waitFor();
  await page.getByRole("button", { name: "Skip review" }).click();
  await page.getByText("Post-case review:", { exact: false }).waitFor();
  const notices = await page.request.get(origin + "/workspace/workspace-third-party-notices.txt");
  assert.equal(notices.status(), 200);
  assert.match(await notices.text(), /MIT License/);
  await page.setViewportSize({ width: 320, height: 720 });
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth));
  assert.deepEqual(errors, []);
  console.log("Workspace browser checks passed: navigation, lost response recovery, results, debrief, notices and 320 px layout.");
  if (evidence) console.log("Screenshots: " + evidence);
} finally {
  if (browser) await browser.close();
  if (server.exitCode === null && server.signalCode === null) {
    const closed = new Promise(resolve => server.once("close", resolve));
    server.kill();
    await closed;
  }
  await rm(temporary, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
