import { chromium } from "playwright-core";
import { createServer } from "node:net";
import { spawn, spawnSync } from "node:child_process";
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
const temporary = await mkdtemp(join(tmpdir(), "medical-draft-test-"));
const database = join(temporary, "test.sqlite3");
const probe = createServer();
await new Promise(resolve => probe.listen(0, "127.0.0.1", resolve));
const port = probe.address().port;
await new Promise(resolve => probe.close(resolve));
const origin = "http://127.0.0.1:" + port;
const env = { ...process.env, GAME_PORT: String(port), GAME_DB_PATH: database,
  LOCALAPPDATA: temporary, PYTHON: python, PYTHONDONTWRITEBYTECODE: "1" };
delete env.GAME_PULSE_INSTALL;
delete env.GAME_PME_DIR;
let server, browser;
async function startServer() {
  server = spawn(process.execPath, ["server.mjs"], {
    cwd: fileURLToPath(new URL("../../playable-slice/", import.meta.url)), env,
    stdio: ["ignore", "pipe", "pipe"], windowsHide: true,
  });
  let stderr = "";
  server.stderr.on("data", data => { stderr += data; });
  await new Promise((resolve, reject) => {
    const timeout = setTimeout(() => reject(Error("Server startup timed out: " + stderr)), 20000);
    server.stdout.on("data", data => {
      if (data.toString().includes("preview:")) { clearTimeout(timeout); resolve(); }
    });
    server.once("exit", code => { clearTimeout(timeout); reject(Error("Server exited " + code + ": " + stderr)); });
  });
}
async function stopServer() {
  if (!server || server.exitCode !== null || server.signalCode !== null) return;
  const closed = new Promise(resolve => server.once("close", resolve));
  server.kill();
  await closed;
}
async function reasoning(page) {
  await page.getByRole("button", { name: "Reasoning", exact: true }).click();
  await page.getByLabel("Leading diagnosis").waitFor();
}
async function newPlay(page, provider = false) {
  await page.goto(origin + "/workspace/");
  await openCaseLibrary(page);
  await page.getByRole("button", { name: provider ? "New provider encounter · Fixture-A" : "New play · Fixture-A", exact: true }).click();
  await page.waitForFunction(() => new URL(location.href).searchParams.has("play"));
  await reasoning(page);
  return page.url();
}
async function saved(page) {
  await page.getByText("Draft saved", { exact: true }).waitFor();
}
try {
  await startServer();
  browser = await chromium.launch({ executablePath: chrome, headless: true,
    args: process.platform === "linux" ? ["--no-sandbox"] : [] });
  const context = await browser.newContext();
  const page = await context.newPage();
  const errors = [];
  context.on("page", tab => tab.on("pageerror", error => errors.push(error.message)));
  page.on("pageerror", error => errors.push(error.message));

  // Released evidence and every form field survive a real browser reload.
  await newPlay(page, true);
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  await page.getByRole("button", { name: "Order engineering_waveform" }).click();
  await page.getByRole("button", { name: "Advance 5 s" }).click();
  await page.getByRole("button", { name: "Inspect engineering_waveform" }).waitFor();
  await reasoning(page);
  await page.getByRole("checkbox", { name: /Cite engineering_waveform/ }).check();
  await page.getByLabel("Leading diagnosis").selectOption("DX-A");
  await page.getByLabel("Alternative diagnosis").selectOption("DX-B");
  await page.getByRole("textbox",{name:"Reasoning",exact:true}).fill("A saved engineering draft.");
  await saved(page);
  await page.reload(); await reasoning(page);
  assert.equal(await page.getByLabel("Leading diagnosis").inputValue(), "DX-A");
  assert.equal(await page.getByLabel("Alternative diagnosis").inputValue(), "DX-B");
  assert.equal(await page.getByRole("textbox",{name:"Reasoning",exact:true}).inputValue(), "A saved engineering draft.");
  assert.equal(await page.getByRole("checkbox", { name: /Cite engineering_waveform/ }).isChecked(), true);

  // The committed response is lost. A reload must retry the identical command.
  await page.getByRole("button", { name: "Review submission" }).click();
  await page.getByRole("heading", { name: "Review submission" }).waitFor();
  await page.reload();
  await page.getByRole("heading", { name: "Review submission" }).waitFor();
  let firstRequest, retryRequest;
  await page.route("**/api/action", async route => {
    firstRequest = route.request().postDataJSON();
    assert.equal(firstRequest.kind, "submit_diagnosis");
    const result = await route.fetch();
    assert.equal((await result.json()).receipt.status, "committed");
    await route.abort("failed");
  }, { times: 1 });
  await page.getByRole("button", { name: "Confirm submission" }).click();
  await page.getByText(/Response uncertain/).waitFor();
  await page.reload();
  await page.route("**/api/action", async route => {
    retryRequest = route.request().postDataJSON();
    await route.continue();
  }, { times: 1 });
  await page.getByRole("button", { name: "Retry same request" }).click();
  await page.getByRole("button", { name: "Reasoning", exact: true }).click();
  await page.getByRole("heading", { name: "Encounter debrief" }).waitFor();
  assert.deepEqual(retryRequest, firstRequest);
  assert.equal(firstRequest.payload.evidence_ids.length, 1);
  await page.getByText("Released waveform · engineering_waveform", { exact: true }).waitFor();
  console.log("Reload and idempotent submission retry passed.");

  // Another tab advances the same encounter after the review was prepared.
  const url = await newPlay(page);
  await page.getByLabel("Leading diagnosis").selectOption("DX-A");
  await page.getByRole("textbox",{name:"Reasoning",exact:true}).fill("Review before time advances.");
  await saved(page);
  await page.getByRole("button", { name: "Review submission" }).click();
  await page.getByRole("heading", { name: "Review submission" }).waitFor();
  const other = await context.newPage();
  await other.goto(url);
  await other.getByRole("button", { name: "Investigations", exact: true }).click();
  await other.getByRole("button", { name: "Advance 1 s" }).click();
  await other.getByText(/Change saved/).waitFor();
  const again = page.getByRole("button", { name: "Review again" });
  if (!await again.isVisible()) await page.getByRole("button", { name: "Confirm submission" }).click();
  await again.waitFor();
  await again.click();
  await page.getByRole("heading", { name: "Review submission" }).waitFor();
  const advanced = other.waitForResponse(response => response.url().endsWith("/api/action"));
  await other.getByRole("button", { name: "Advance 1 s" }).click();
  await advanced;
  await page.reload();
  await page.getByText("The saved review changed. Review the current submission again.").waitFor();
  await page.getByRole("button", { name: "Review submission" }).click();
  await page.getByRole("button", { name: "Confirm submission" }).click();
  await page.getByRole("heading", { name: "Encounter debrief" }).waitFor();
  await other.close();
  console.log("A changed encounter requires a new review.");

  // Delay tab notifications so both tabs write against the same base revision.
  const conflictContext = await browser.newContext();
  await conflictContext.addInitScript(() => {
    window.BroadcastChannel = class { postMessage() {} close() {} };
    for (const type of ["storage", "focus"])
      window.addEventListener(type, event => event.stopImmediatePropagation(), true);
  });
  const left = await conflictContext.newPage(), right = await conflictContext.newPage();
  const conflictUrl = await newPlay(left);
  await right.goto(conflictUrl); await reasoning(right);
  await left.getByText("Draft ready", { exact: true }).waitFor();
  await right.getByText("Draft ready", { exact: true }).waitFor();
  await Promise.all([
    left.getByRole("textbox",{name:"Reasoning",exact:true}).fill("Left tab edit"),
    right.getByRole("textbox",{name:"Reasoning",exact:true}).fill("Right tab edit"),
  ]);
  const conflictPage = await Promise.any([left, right].map(async tab => {
    await tab.getByRole("heading", { name: "Draft conflict" }).waitFor();
    return tab;
  }));
  await conflictPage.reload(); await reasoning(conflictPage);
  await conflictPage.getByRole("heading", { name: "Draft conflict" }).waitFor();
  await conflictPage.getByRole("button", { name: "Keep conflicting draft" }).click();
  await saved(conflictPage);
  const retained = await conflictPage.getByRole("textbox",{name:"Reasoning",exact:true}).inputValue();
  assert.ok(["Left tab edit", "Right tab edit"].includes(retained));
  await conflictContext.close();
  console.log("Simultaneous edits and durable conflict recovery passed.");

  // Change only the isolated test database identity, retaining its encounter.
  await newPlay(page);
  await page.getByRole("textbox",{name:"Reasoning",exact:true}).fill("Belongs to the original database.");
  await saved(page);
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  await page.route("**/api/action", async route => {
    await route.fetch();
    await route.abort("failed");
  }, { times: 1 });
  await page.getByRole("button", { name: "Advance 1 s" }).click();
  await page.getByText(/Response uncertain/).waitFor();
  const pending = await page.evaluate(() => sessionStorage.getItem("medical-game.pending.v1"));
  assert.ok(pending);
  await stopServer();
  const changed = spawnSync(python, ["-c",
    "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); c.execute('UPDATE local_database_identity SET instance_id=? WHERE singleton=1', ('b'*32,)); c.commit(); c.close()",
    database], { encoding: "utf8" });
  assert.equal(changed.status, 0, changed.stderr);
  await startServer();
  await page.reload(); await reasoning(page);
  await page.getByRole("button", { name: "Discard saved request after checking" }).waitFor();
  assert.equal(await page.getByRole("button", { name: "Retry same request" }).count(), 0);
  assert.equal(await page.evaluate(() => sessionStorage.getItem("medical-game.pending.v1")), pending);
  await page.getByText("Draft ready", { exact: true }).waitFor();
  assert.equal(await page.getByRole("textbox",{name:"Reasoning",exact:true}).inputValue(), "");
  await page.getByRole("button", { name: "Discard saved request after checking" }).click();
  assert.deepEqual(errors, []);
  await context.close();
  console.log("Database identity isolation passed.");
} finally {
  if (browser) await browser.close();
  await stopServer();
  await rm(temporary, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
