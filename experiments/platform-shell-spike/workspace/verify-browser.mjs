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
const pulseOnly = process.env.WORKSPACE_TEST_PULSE_ONLY === "1";
if (pulseOnly && !native) throw Error("Pulse-only browser checks require WORKSPACE_TEST_NATIVE=1.");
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
  await openCaseLibrary(page);
  await page.getByRole("button", { name: "New play · Fixture-A" }).waitFor();
  await page.keyboard.press("Tab");
  assert.equal(await page.evaluate(() => document.activeElement?.textContent?.trim()), "Skip to workspace");
  if (!pulseOnly) {
  await openCaseLibrary(page);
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
  console.log("Browser stage: Original fixture exact retry");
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
  await page.getByRole("button", { name: "Review submission" }).click();
  await page.getByRole("button", { name: "Confirm submission" }).click();
  await page.getByRole("heading", { name: "Encounter debrief" }).waitFor();
  await page.getByRole("button", { name: "Skip review" }).click();
  await page.getByText("Post-case review:", { exact: false }).waitFor();
  // The provider-backed route uses the same durable command protocol.
  console.log("Browser stage: Provider waveform and interrupted readback");
  const providerStart = page.waitForResponse(response => response.url().endsWith("/api/start") && response.request().method() === "POST");
  await openCaseLibrary(page);
  await page.getByRole("button", { name: "New provider encounter · Fixture-A" }).click();
  assert.equal((await (await providerStart).json()).status, "committed");
  await page.getByRole("heading", { name: "Encounter", exact: true }).waitFor();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  await page.getByRole("button", { name: "Order engineering_waveform" }).click();
  await page.route("**/api/action", async route => {
    const result = await route.fetch();
    assert.equal((await result.json()).receipt.status, "committed");
    await route.abort("failed");
  }, { times: 1 });
  await page.getByRole("button", { name: "Advance 5 s" }).click();
  await page.getByRole("button", { name: "Retry same request" }).waitFor();
  const saved = await page.evaluate(() => sessionStorage.getItem("medical-game.pending.v1"));
  await page.reload();
  await page.route("**/api/action", route => route.fulfill({
    status: 200, contentType: "application/json", body: JSON.stringify({ receipt: { status: "restore_blocked" } }),
  }), { times: 1 });
  await page.getByRole("button", { name: "Retry same request" }).click();
  await page.getByText(/may already have committed/).waitFor();
  assert.equal(await page.locator(".work-badge").innerText(),"Restore blocked");
  assert.equal(await page.locator(".work-clock").count(),0);
  assert.equal(await page.getByRole("heading",{name:"Patient monitor",exact:true}).count(),0);
  assert.equal(await page.evaluate(() => sessionStorage.getItem("medical-game.pending.v1")), saved);
  await page.getByRole("button", { name: "Retry same request" }).click();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  await page.getByRole("button", { name: "Inspect engineering_waveform" }).click();
  await page.getByRole("heading", { name: "Calibrated waveform" }).waitFor();
  await page.getByLabel("Waveform channel").selectOption("1");
  await page.getByLabel("Time window").selectOption("0.5");
  await page.getByRole("img", { name: /wave-b.*mV/i }).waitFor();
  await page.reload();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  await page.getByRole("button", { name: "Inspect engineering_waveform" }).click();
  await page.getByRole("heading", { name: "Calibrated waveform" }).waitFor();
  await page.getByRole("button", { name: "Reasoning", exact: true }).click();
  await page.getByRole("checkbox", { name: /Cite engineering_waveform/ }).check();
  await page.getByLabel("Leading diagnosis").selectOption("DX-A");
  await page.getByRole("button", { name: "Review submission" }).click();
  await page.getByRole("button", { name: "Confirm submission" }).click();
  await page.getByRole("heading", { name: "Encounter debrief" }).waitFor();
  await page.getByText("Released waveform · engineering_waveform", { exact: true }).waitFor();
  await page.reload();
  await page.getByRole("button", { name: "Reasoning", exact: true }).click();
  await page.getByText("Released waveform · engineering_waveform", { exact: true }).waitFor();
  // The adapter configuration uses the generic viewer and the same evidence review.
  console.log("Browser stage: Waveform adapter and generic review");
  await page.route("**/api/start", async route => {
    const result = await route.fetch();
    assert.equal((await result.json()).status, "committed");
    await route.abort("failed");
  }, { times: 1 });
  await openCaseLibrary(page);
  await page.getByRole("button", { name: "New waveform adapter encounter" }).click();
  await page.getByRole("button", { name: "Retry same request" }).waitFor();
  const adapterStart = await page.evaluate(() => JSON.parse(sessionStorage.getItem("medical-game.pending.v1")));
  assert.equal(adapterStart.body.provider_configuration, "waveform-adapters-1");
  await page.reload();
  await page.getByRole("button", { name: "Retry same request" }).click();
  await page.getByRole("heading", { name: "Encounter", exact: true }).waitFor();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  await page.getByRole("button", { name: "Order engineering_generated_leads" }).click();
  await page.getByRole("button", { name: "Advance 10 s" }).click();
  await page.getByRole("button", { name: "Advance 5 s" }).click();
  await page.getByRole("button", { name: "Inspect engineering_generated_leads" }).click();
  await page.getByLabel("Waveform channel").selectOption("11");
  await page.getByRole("img", { name: /V6.*mV/i }).waitFor();
  if (process.env.GAME_WFDB_PYTHON) {
    await page.getByRole("button", { name: "Order engineering_recorded_leads" }).click();
    await page.getByRole("button", { name: "Advance 5 s" }).click();
    await page.getByRole("button", { name: "Inspect engineering_recorded_leads" }).click();
    await page.getByLabel("Waveform channel").selectOption("1");
    await page.getByRole("img", { name: /II.*mV/i }).waitFor();
  }
  await page.reload();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  await page.getByRole("button", { name: "Inspect engineering_generated_leads" }).click();
  await page.getByRole("heading", { name: "Calibrated waveform" }).waitFor();
  await page.getByRole("button", { name: "Reasoning", exact: true }).click();
  await page.getByRole("checkbox", { name: /Cite engineering_generated_leads/ }).check();
  if (process.env.GAME_WFDB_PYTHON)
    await page.getByRole("checkbox", { name: /Cite engineering_recorded_leads/ }).check();
  await page.getByLabel("Leading diagnosis").selectOption("DX-A");
  await page.getByRole("button", { name: "Review submission" }).click();
  await page.getByRole("button", { name: "Confirm submission" }).click();
  await page.getByRole("heading", { name: "Encounter debrief" }).waitFor();
  await page.getByText("Released waveform · engineering_generated_leads", { exact: true }).waitFor();
  if (process.env.GAME_WFDB_PYTHON)
    await page.getByText("Released waveform · engineering_recorded_leads", { exact: true }).waitFor();
  // New modalities share release, recovery and submission evidence.
  console.log("Browser stage: Investigation modalities");
  await openCaseLibrary(page);
  await page.getByRole("button", { name: "New investigation fixture" }).click();
  await page.getByRole("heading", { name: "Encounter", exact: true }).waitFor();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  for (const name of ["engineering_image_stack", "engineering_spirometry", "engineering_eeg", "engineering_emg"])
    await page.getByRole("button", { name: "Order " + name }).click();
  if (native) {
    await page.getByRole("button", { name: "Order Pulse chemistry panel" }).click();
    await page.getByRole("button", { name: "Order Pulse blood gas panel" }).click();
  }
  await page.getByRole("button", { name: "Advance 5 s" }).click();
  await page.getByRole("button", { name: "Advance 5 s" }).click();
  await page.getByRole("button", { name: "Inspect engineering_image_stack" }).click();
  await page.getByRole("heading", { name: "Image stack", exact: true }).waitFor();
  await page.getByRole("slider", { name: "Slice" }).press("ArrowRight");
  await page.getByRole("group", { name: "Point A" }).getByLabel("Row").fill("3");
  await page.getByRole("group", { name: "Point A" }).getByLabel("Column").fill("4");
  await page.getByRole("group", { name: "Point B" }).getByLabel("Row").fill("6");
  await page.getByRole("group", { name: "Point B" }).getByLabel("Column").fill("8");
  await page.getByText("Distance 5.00 mm").waitFor();
  await page.getByRole("button", { name: "Inspect engineering_spirometry" }).click();
  await page.getByRole("heading", { name: "Flow-volume curve" }).waitFor();
  await page.getByRole("button", { name: "Inspect engineering_eeg" }).click();
  await page.getByText(/Fixture event A/).waitFor();
  await page.getByLabel("Waveform channel").selectOption("2");
  await page.getByRole("img", { name: /C3-REF.*uV/ }).waitFor();
  await page.getByRole("button", { name: "Inspect engineering_emg" }).click();
  await page.getByText(/Fixture burst start/).waitFor();
  if (native) {
    await page.getByRole("row", { name: /Sodium.*mmol\/L/ }).waitFor();
    await page.getByRole("row", { name: /Arterial oxygen pressure.*mmHg/ }).waitFor();
  }
  await page.reload();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  await page.getByRole("button", { name: "Inspect engineering_image_stack" }).click();
  await page.getByRole("heading", { name: "Image stack", exact: true }).waitFor();
  await page.getByRole("button", { name: "Reasoning", exact: true }).click();
  for (const name of ["engineering_image_stack", "engineering_spirometry", "engineering_eeg", "engineering_emg"])
    await page.getByRole("checkbox", { name: new RegExp("Cite " + name) }).check();
  await page.getByLabel("Leading diagnosis").selectOption("DX-A");
  await page.getByRole("button", { name: "Review submission" }).click();
  await page.getByRole("button", { name: "Confirm submission" }).click();
  await page.getByRole("heading", { name: "Encounter debrief" }).waitFor();
  await page.getByText("Released volume · engineering_image_stack", { exact: true }).waitFor();
  // Extended fixtures use the same release and submission boundaries.
  console.log("Browser stage: Extended modalities");
  await openCaseLibrary(page);
  await page.getByRole("button", { name: "New extended investigation fixture" }).click();
  await page.getByRole("heading", { name: "Encounter", exact: true }).waitFor();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  const extended = ["engineering_ultrasound_cine", "engineering_doppler", "engineering_capnography", "engineering_evoked_potential"];
  for (const name of extended) await page.getByRole("button", { name: "Order " + name }).click();
  await page.getByRole("button", { name: "Advance 5 s" }).click();
  await page.getByRole("button", { name: "Advance 5 s" }).click();
  await page.getByRole("button", { name: "Inspect engineering_ultrasound_cine" }).click();
  await page.getByRole("heading", { name: "Synthetic ultrasound cine" }).waitFor();
  let playbackActions = 0;
  const trackPlayback = request => { if (request.url().endsWith("/api/action")) playbackActions++; };
  await page.addListener("request", trackPlayback);
  await page.getByRole("button", { name: "Play cine" }).click();
  await page.waitForFunction(() => Number(document.querySelector('[aria-label="Cine frame"]')?.value) > 0);
  await page.getByRole("button", { name: "Pause cine" }).click();
  await page.removeListener("request", trackPlayback);
  assert.equal(playbackActions, 0);
  await page.getByRole("slider", { name: "Cine frame" }).fill("2");
  await page.getByRole("group", { name: "Point A" }).getByLabel("Row").fill("3");
  await page.getByRole("group", { name: "Point A" }).getByLabel("Column").fill("4");
  await page.getByRole("group", { name: "Point B" }).getByLabel("Row").fill("6");
  await page.getByRole("group", { name: "Point B" }).getByLabel("Column").fill("8");
  await page.getByText("Distance 2.50 mm").waitFor();
  await page.getByRole("button", { name: "Inspect engineering_doppler" }).click();
  await page.getByRole("img", { name: /Axial velocity.*cm\/s/ }).waitFor();
  await page.getByRole("button", { name: "Inspect engineering_capnography" }).click();
  await page.getByText(/Fixture breath A/).waitFor();
  await page.getByRole("button", { name: "Inspect engineering_evoked_potential" }).click();
  await page.getByText(/Fixture stimulus 1/).waitFor();
  await page.reload();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  await page.getByRole("button", { name: "Inspect engineering_ultrasound_cine" }).click();
  await page.getByRole("heading", { name: "Synthetic ultrasound cine" }).waitFor();
  await page.getByRole("button", { name: "Reasoning", exact: true }).click();
  for (const name of extended) await page.getByRole("checkbox", { name: new RegExp("Cite " + name) }).check();
  await page.getByLabel("Leading diagnosis").selectOption("DX-A");
  await page.getByRole("button", { name: "Review submission" }).click();
  await page.getByRole("button", { name: "Confirm submission" }).click();
  await page.getByRole("heading", { name: "Encounter debrief" }).waitFor();
  await page.getByText("Released cine · engineering_ultrasound_cine", { exact: true }).waitFor();
  // The reference catalog exposes only bundled simulations for ordering.
  console.log("Browser stage: Synthetic reference fixtures");
  await page.getByRole("button", { name: "Data sources", exact: true }).click();
  await page.getByRole("heading", { name: "Biomedical data sources" }).waitFor();
  await page.getByText("FECGSYNDB", { exact: true }).waitFor();
  await openCaseLibrary(page);
  await page.getByRole("button", { name: "New reference dataset encounter" }).click();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  await page.getByRole("button", { name: "Order reference_fecgsyn" }).click();
  await page.getByRole("button", { name: "Order reference_cirs_ultrasound" }).click();
  await page.getByRole("button", { name: "Advance 5 s" }).click();
  await page.getByRole("button", { name: "Advance 5 s" }).click();
  await page.getByRole("button", { name: "Inspect reference_fecgsyn" }).click();
  await page.getByRole("img", { name: /Abdominal projection 1/ }).waitFor();
  await page.getByText("Measure waveform", { exact: true }).click();
  await page.getByRole("slider", { name: "Cursor B" }).press("ArrowRight");
  await page.getByRole("button", { name: "Place B at maximum" }).click();
  await page.getByText(/Δ time.*Δ value/).waitFor();
  await page.getByRole("button", { name: "Inspect reference_cirs_ultrasound" }).click();
  await page.getByRole("heading", { name: "Image stack", exact: true }).waitFor();
  await page.reload();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  await page.getByRole("button", { name: "Inspect reference_cirs_ultrasound" }).click();
  await page.getByRole("heading", { name: "Image stack", exact: true }).waitFor();
  await page.getByRole("button", { name: "Reasoning", exact: true }).click();
  for (const name of ["reference_fecgsyn", "reference_cirs_ultrasound"])
    await page.getByRole("checkbox", { name: new RegExp("Cite " + name) }).check();
  await page.getByLabel("Leading diagnosis").selectOption("DX-A");
  await page.getByRole("button", { name: "Review submission" }).click();
  await page.getByRole("button", { name: "Confirm submission" }).click();
  await page.getByRole("heading", { name: "Encounter debrief" }).waitFor();
  await page.getByText("Released volume · reference_cirs_ultrasound", { exact: true }).waitFor();
  }
  if (native) {
    // New native presets are available through the same bounded workspace.
    console.log("Browser stage: Native Pulse condition presets");
    for (const condition of ["fibrosis", "renal-stenosis"]) {
      await openCaseLibrary(page);
      await page.getByLabel("Pulse engineering condition").selectOption(condition);
      await openCaseLibrary(page);
      await page.getByRole("button", { name: "New Pulse condition encounter" }).click();
      await page.getByRole("heading", { name: "Encounter", exact: true }).waitFor();
      await page.getByRole("button", { name: "Investigations", exact: true }).click();
      await page.getByRole("button", { name: "Order Pulse arterial pressure waveform" }).click();
      await page.getByRole("button", { name: "Advance 5 s" }).click();
      await page.getByRole("button", { name: "Inspect Pulse waveform" }).click();
      await page.getByRole("heading", { name: "Calibrated waveform" }).waitFor();
      await page.getByText("Measure waveform", { exact: true }).click();
      await page.getByRole("button", { name: "Place B at maximum" }).click();
    }
    // A native condition survives a lost start response, trace release and reload.
    console.log("Browser stage: Native Pulse interrupted start and trace recovery");
    await openCaseLibrary(page);
    await page.getByLabel("Pulse engineering condition").selectOption("copd");
    await page.route("**/api/start", async route => {
      const result = await route.fetch();
      assert.equal((await result.json()).status, "committed");
      await route.abort("failed");
    }, { times: 1 });
    await openCaseLibrary(page);
    await page.getByRole("button", { name: "New Pulse condition encounter" }).click();
    await page.getByRole("button", { name: "Retry same request" }).waitFor();
    assert.equal(await page.evaluate(() => JSON.parse(sessionStorage.getItem("medical-game.pending.v1")).body.pulse_condition), "copd");
    await page.reload();
    await page.getByRole("button", { name: "Retry same request" }).click();
    await page.getByRole("button", { name: "Investigations", exact: true }).click();
    await page.getByRole("button", { name: "Order Pulse arterial pressure waveform" }).click();
    await page.getByRole("button", { name: "Order Pulse capnography waveform" }).click();
    await page.getByRole("button", { name: "Order Pulse Doppler velocity estimate" }).click();
    await page.getByRole("button", { name: "Order Pulse hemodynamics" }).click();
    await page.getByRole("button", { name: "Advance Pulse 5 s" }).click();
    await page.getByRole("listitem").filter({ hasText: "Pulse arterial pressure waveform" })
      .getByRole("button", { name: "Inspect Pulse waveform" }).click();
    await page.getByRole("heading", { name: "Calibrated waveform" }).waitFor();
    await page.getByRole("img", { name: /Arterial pressure.*mm\[Hg\]/ }).waitFor();
    await page.getByRole("row", { name: /Mean arterial pressure.*mmHg/ }).waitFor();
    await page.reload();
    await page.getByRole("button", { name: "Investigations", exact: true }).click();
    await page.getByRole("listitem").filter({ hasText: "Pulse capnography waveform" })
      .getByRole("button", { name: "Inspect Pulse waveform" }).click();
    await page.getByRole("img", { name: /Tracheal CO2 pressure.*mm\[Hg\]/ }).waitFor();
    await page.getByRole("listitem").filter({ hasText: "Pulse Doppler velocity estimate" })
      .getByRole("button", { name: "Inspect Pulse waveform" }).click();
    await page.getByRole("img", { name: /Left-heart outflow velocity estimate.*cm\/s/ }).waitFor();
    await page.getByRole("button", { name: "Reasoning", exact: true }).click();
    await page.getByRole("checkbox", { name: /Cite pulse-arterial-pressure-v1/ }).check();
    await page.getByRole("checkbox", { name: /Cite pulse-capnography-v1/ }).check();
    await page.getByRole("checkbox", { name: /Cite pulse-doppler-velocity-v1/ }).check();
    await page.getByLabel("Leading diagnosis").selectOption("DX-A");
    await page.getByRole("button", { name: "Review submission" }).click();
    await page.getByRole("button", { name: "Confirm submission" }).click();
    await page.getByRole("heading", { name: "Encounter debrief" }).waitFor();
  }
  const notices = await page.request.get(origin + "/workspace/workspace-third-party-notices.txt");
  assert.equal(notices.status(), 200);
  assert.match(await notices.text(), /MIT License/);
  await page.setViewportSize({ width: 320, height: 720 });
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth));
  assert.deepEqual(errors, []);
  // The original player must also retain and retry a possibly committed command.
  console.log("Browser stage: Legacy player retry");
  const legacy = await browser.newPage();
  await legacy.goto(origin + "/");
  await legacy.getByRole("button", { name: "Start a new play of Fixture-A" }).click();
  await legacy.waitForFunction(() => new URL(location.href).searchParams.has("play") &&
    !document.querySelector("#wait-1").disabled);
  await legacy.route("**/api/action", async route => {
    const result = await route.fetch();
    assert.equal((await result.json()).receipt.status, "committed");
    await route.abort("failed");
  }, { times: 1 });
  await legacy.locator("#wait-1").click();
  await legacy.locator("#retry-command").waitFor();
  const legacyPending = await legacy.evaluate(() => sessionStorage.getItem("medical-game.pending.v1"));
  await legacy.reload();
  await legacy.route("**/api/action", route => route.fulfill({ status: 200, contentType: "application/json",
    body: JSON.stringify({ receipt: { status: "restore_blocked" } }) }), { times: 1 });
  await legacy.locator("#retry-command").click();
  await legacy.getByText(/may already have committed/).waitFor();
  assert.equal(await legacy.locator("#retry-command").innerText(), "Retry same request");
  assert.equal(await legacy.evaluate(() => sessionStorage.getItem("medical-game.pending.v1")), legacyPending);
  await legacy.locator("#retry-command").click();
  await legacy.waitForFunction(() => sessionStorage.getItem("medical-game.pending.v1") === null);
  assert.match(await legacy.locator("#clock").innerText(), /1\.0 s/);
  await legacy.close();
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
