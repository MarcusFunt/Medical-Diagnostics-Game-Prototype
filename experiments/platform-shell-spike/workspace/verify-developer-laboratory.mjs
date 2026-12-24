import { chromium } from "playwright-core";
import { createServer } from "node:net";
import { spawn } from "node:child_process";
import { randomBytes } from "node:crypto";
import { existsSync } from "node:fs";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";
async function openCaseLibrary(page) {
  const title=page.getByRole("heading",{name:"Case library",exact:true});
  if(!await title.isVisible())await page.getByRole("button",{name:"Case library",exact:true}).click();
  await title.waitFor();
}


const chrome = [process.env.CHROME_PATH, "/usr/bin/chromium", "/usr/bin/google-chrome",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].filter(Boolean).find(existsSync);
if (!chrome) throw Error("Set CHROME_PATH to an installed Chromium browser.");
const python = process.env.GAME_TEST_PYTHON || process.env.PYTHON ||
  (existsSync("D:/pulse-stage1-20261124/venv-isolated/Scripts/python.exe")
    ? "D:/pulse-stage1-20261124/venv-isolated/Scripts/python.exe" : "python");
const native = process.env.WORKSPACE_TEST_NATIVE === "1";
if (native && !process.env.GAME_PULSE_INSTALL) throw Error("Set GAME_PULSE_INSTALL for native tests.");
const dir = await mkdtemp(join(tmpdir(), "medical-developer-lab-"));
const probe = createServer();
await new Promise(resolve => probe.listen(0, "127.0.0.1", resolve));
const port = probe.address().port;
await new Promise(resolve => probe.close(resolve));
const origin = "http://127.0.0.1:" + port;
const token = randomBytes(32).toString("hex");
const env = { ...process.env, GAME_PORT: String(port), GAME_DB_PATH: join(dir, "player.sqlite3"),
  GAME_DEVELOPER_DB_PATH: join(dir, "developer.sqlite3"), GAME_DEVELOPER_TOKEN: token,
  LOCALAPPDATA: dir, PYTHON: python, PYTHONDONTWRITEBYTECODE: "1" };
if (!native) { delete env.GAME_PULSE_INSTALL; delete env.GAME_PME_DIR; }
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
  assert.equal((await fetch(origin + "/api/developer/state")).status, 403);
  assert.equal((await fetch(origin + "/api/developer/login", { method: "POST",
    headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token }) })).status, 403);
  browser = await chromium.launch({ executablePath: chrome, headless: true,
    args: process.platform === "linux" ? ["--no-sandbox"] : [] });
  const context = await browser.newContext();
  const page = await context.newPage();
  page.setDefaultTimeout(90000);
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.goto(origin + "/workspace/");
  await openCaseLibrary(page);
  await page.getByRole("button", { name: "New play · Fixture-A" }).click();
  await page.waitForFunction(() => new URL(location.href).searchParams.has("play"));
  await page.getByRole("heading", { name: "Encounter", exact: true }).waitFor();
  const play = new URL(page.url()).searchParams.get("play");
  assert.ok(play);
  const before = await (await fetch(origin + "/api/bootstrap?view=workspace&play=" + play)).json();
  await page.getByRole("button", { name: "Developer sandbox" }).click();
  await page.getByLabel("Developer token").fill("incorrect");
  await page.getByRole("button", { name: "Authorize developer access" }).click();
  await page.getByText("Developer authorization was denied.").waitFor();
  await page.getByLabel("Developer token").fill(token);
  await page.getByRole("button", { name: "Authorize developer access" }).click();
  await page.getByRole("heading", { name: "Developer model controls" }).waitFor();
  await page.getByLabel("Checkpoint label").fill("Baseline");
  await page.getByRole("button", { name: "Create checkpoint" }).click();
  await page.getByText("Baseline", { exact: true }).waitFor();
  await page.getByLabel(/Heart rate/).fill("90");
  await page.getByRole("button", { name: "Apply parameters" }).click();
  await page.getByText(/Revision 2 · 0\.000 s/).waitFor();
  await page.getByRole("button", { name: "Advance 1 s" }).click();
  await page.getByText(/Revision 3 · 1\.000 s/).waitFor();
  await page.getByRole("button", { name: "Restore", exact: true }).click();
  await page.getByText(/Revision 4 · 0\.000 s/).waitFor();
  assert.equal(await page.getByLabel(/Heart rate/).inputValue(), "72");
  await page.route("**/api/developer/command", async route => {
    const response = await route.fetch();
    assert.equal((await response.json()).status, "committed");
    await route.abort("failed");
  }, { times: 1 });
  await page.getByRole("button", { name: "Advance 1 s" }).click();
  await page.getByRole("button", { name: "Retry same developer command" }).waitFor();
  const journal = await page.evaluate(() => sessionStorage.getItem("medical-game.developer.pending.v1"));
  assert.ok(journal && !journal.includes(token));
  await page.reload();
  await page.getByRole("button", { name: "Developer sandbox" }).click();
  await page.getByRole("button", { name: "Retry same developer command" }).click();
  await page.waitForFunction(() => sessionStorage.getItem("medical-game.developer.pending.v1") === null);
  await page.getByText(/Revision 5 · 1\.000 s/).waitFor();
  assert.equal(await page.evaluate(() => sessionStorage.getItem("medical-game.developer.pending.v1")), null);
  const other = await context.newPage();
  await other.goto(origin + "/workspace/");
  await other.getByRole("button", { name: "Developer sandbox" }).click();
  await other.getByText(/Revision 5 · 1\.000 s/).waitFor();
  await page.getByRole("button", { name: "Advance 1 s" }).click();
  await page.getByText(/Revision 6 · 2\.000 s/).waitFor();
  await other.getByRole("button", { name: "Advance 1 s" }).click();
  await other.getByText(/revision_conflict/).waitFor();
  await other.close();
  await page.getByRole("button", { name: "Close developer access" }).click();
  await page.getByRole("heading", { name: "Developer access" }).waitFor();
  assert.equal((await fetch(origin + "/api/developer/state")).status, 403);
  const after = await (await fetch(origin + "/api/bootstrap?view=workspace&play=" + play)).json();
  assert.deepEqual(after.projection, before.projection);
  if (native) {
    await page.getByRole("button", { name: "Investigations", exact: true }).click();
    await page.getByRole("button", { name: "Order Pulse laboratory panel" }).click();
    await page.getByText("Laboratory panel · ordered").waitFor();
    await page.getByRole("button", { name: "Advance 5 s" }).click();
    await page.getByText("Laboratory panel · released").waitFor();
    await page.getByRole("rowheader", { name: "Hemoglobin" }).waitFor();
    await page.reload();
    await page.getByRole("button", { name: "Investigations", exact: true }).click();
    await page.getByRole("rowheader", { name: "Hemoglobin" }).waitFor();
    await page.getByRole("button", { name: "Reasoning", exact: true }).click();
    await page.getByLabel("Leading diagnosis").selectOption("DX-A");
    await page.getByRole("button", { name: "Review submission" }).click();
    await page.getByRole("heading", { name: "Released Pulse laboratory evidence" }).waitFor();
    await page.getByRole("button", { name: "Confirm submission" }).click();
    await page.getByRole("heading", { name: "Encounter debrief" }).waitFor();
  }
  assert.deepEqual(errors, []);
  console.log("Developer authorization, isolated state, checkpoints, restore, retry and cross-tab checks passed" +
    (native ? "; native laboratory release and submission passed." : "."));
} finally {
  if (browser) await browser.close();
  if (server.exitCode === null && server.signalCode === null) {
    const closed = new Promise(resolve => server.once("close", resolve));
    server.kill(); await closed;
  }
  await rm(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
