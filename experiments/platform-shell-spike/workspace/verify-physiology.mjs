import { chromium } from "playwright-core";
import { createServer } from "node:net";
import { spawn } from "node:child_process";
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
const native = process.env.WORKSPACE_TEST_NATIVE === "1";
const syntheticOnly=process.env.WORKSPACE_TEST_SYNTHETIC_ONLY==="1";
if(syntheticOnly&&!native)throw Error("Synthetic-only physiology verification requires the native fixture.");
if (native && (!process.env.GAME_PULSE_INSTALL || !process.env.GAME_PME_DIR))
  throw Error("Native tests require the pinned Pulse and PME paths.");
const python = process.env.GAME_TEST_PYTHON || process.env.PYTHON || "python";
const temp = await mkdtemp(join(tmpdir(), "medical-physiology-test-"));
const probe = createServer();
await new Promise(resolve => probe.listen(0, "127.0.0.1", resolve));
const port = probe.address().port;
await new Promise(resolve => probe.close(resolve));
const env = { ...process.env, GAME_PORT: String(port), GAME_DB_PATH: join(temp, "test.sqlite3"),
  LOCALAPPDATA: temp, PYTHON: python, PYTHONDONTWRITEBYTECODE: "1" };
if (!native) {
  delete env.GAME_PULSE_INSTALL;
  delete env.GAME_PME_DIR;
}
const origin = "http://127.0.0.1:" + port;
const server = spawn(process.execPath, ["server.mjs"], {
  cwd: fileURLToPath(new URL("../../playable-slice/", import.meta.url)), env,
  stdio: ["ignore", "pipe", "pipe"], windowsHide: true,
});
let browser, stderr = "";
server.stderr.on("data", data => { stderr += data.toString(); });
try {
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(Error("Server startup timed out: " + stderr)), 30000);
    server.stdout.on("data", data => {
      if (data.toString().includes("preview:")) { clearTimeout(timer); resolve(); }
    });
    server.once("exit", code => { clearTimeout(timer); reject(Error("Server exited " + code + ": " + stderr)); });
  });
  browser = await chromium.launch({ executablePath: chrome, headless: true,
    args: process.platform === "linux" ? ["--no-sandbox"] : [] });
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  page.setDefaultTimeout(90000);
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.goto(origin + "/workspace/");
  if(!syntheticOnly){
  await openCaseLibrary(page);
  await page.getByRole("button", { name: "New PTB-XL reference encounter" }).click();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  await page.getByRole("button", { name: "Order ptb_xl_00001_lr" }).click();
  await page.getByRole("button", { name: "Advance 10 s" }).click();
  await page.getByRole("button", { name: "Advance 5 s" }).click();
  await page.getByRole("button", { name: "Inspect ptb_xl_00001_lr" }).click();
  await page.getByText("PTB-XL 1.0.3 · independent recorded ECG · CC BY 4.0", { exact: false }).waitFor();
  await page.getByText("Compare synchronized channels").click();
  assert.equal(await page.locator(".work-synchronized figure").count(), 12);
  await page.getByLabel("Waveform channel").selectOption("11");
  const displayedChannels = await page.locator(".work-synchronized").evaluate(element => ({
    open: element.closest("details")?.open,
    labels: [...element.querySelectorAll("svg")].map(svg => svg.getAttribute("aria-label")),
  }));
  assert.equal(displayedChannels.open, true, "Synchronized channels must be expanded");
  assert.ok(displayedChannels.labels.some(label => /V6.*mV/i.test(label || "")), JSON.stringify(displayedChannels));
  await page.locator('.work-synchronized svg[role="img"][aria-label^="Lead V6, mV"]').waitFor();
  assert.equal(await page.getByLabel("Waveform channel").inputValue(), "11");
  await page.reload();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  await page.getByRole("button", { name: "Inspect ptb_xl_00001_lr" }).click();
  await page.getByRole("button", { name: "Reasoning", exact: true }).click();
  await page.getByRole("checkbox", { name: /Cite ptb_xl_00001_lr/ }).check();
  await page.getByLabel("Leading diagnosis").selectOption("DX-A");
  await page.getByRole("button", { name: "Review submission" }).click();
  await page.getByRole("button", { name: "Confirm submission" }).click();
  await page.getByRole("heading", { name: "Encounter debrief" }).waitFor();
  await page.getByText("Released waveform · ptb_xl_00001_lr", { exact: true }).waitFor();

  }
  if (native) {
    await openCaseLibrary(page);
    await page.getByLabel("Pulse engineering condition").selectOption("copd");
    await openCaseLibrary(page);
    await page.getByRole("button", { name: "New Pulse condition encounter" }).click();
    const response = page.waitForResponse(r => r.url().endsWith("/api/monitor-preview"));
    await page.getByRole("button", { name: "Preview native cardiovascular signals" }).click();
    const data = await (await response).json();
    assert.equal(data.status, "available");
    assert.equal(data.manifest.shape.join(","), "200,4");
    await page.locator(".work-synchronized figure").nth(3).waitFor();
    await page.getByRole("button", { name: "Investigations", exact: true }).click();
    await page.getByRole("button", { name: "Order Pulse synchronized cardiovascular recording" }).click();
    await page.getByRole("button", { name: "Advance Pulse 5 s" }).click();
    await page.getByRole("button", { name: "Inspect Pulse waveform" }).click();
    await page.getByRole("heading", { name: "Calibrated waveform" }).waitFor();
    await page.reload();
    await page.getByRole("button", { name: "Reasoning", exact: true }).click();
    await page.getByRole("checkbox", { name: /Cite pulse-cardio-synchronized-v1/ }).check();
    await page.getByLabel("Leading diagnosis").selectOption("DX-A");
    await page.getByRole("button", { name: "Review submission" }).click();
    await page.getByRole("button", { name: "Confirm submission" }).click();
    await page.getByRole("heading", { name: "Encounter debrief" }).waitFor();
    await page.getByText("Released waveform · pulse-cardio-synchronized-v1", { exact: true }).waitFor();
  }
  assert.deepEqual(errors, []);
  console.log(syntheticOnly?"Native synthetic synchronized workflow passed":"PTB-XL browser workflow passed" + (native ? "; native synchronized workflow passed" : ""));
} finally {
  if (browser) await browser.close();
  if(server.exitCode===null&&server.signalCode===null){
    const closed=new Promise(resolve=>server.once("close",resolve));
    server.kill(); await closed;
  }
  await rm(temp, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
