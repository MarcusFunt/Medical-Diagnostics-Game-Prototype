import { chromium } from "playwright-core";
import { createServer } from "node:net";
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const chrome = [process.env.CHROME_PATH, "/usr/bin/chromium",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].filter(Boolean).find(existsSync);
if (!chrome) throw Error("Set CHROME_PATH");
const temp = await mkdtemp(join(tmpdir(), "quantitative-browser-"));
const probe = createServer();
await new Promise(resolve => probe.listen(0, "127.0.0.1", resolve));
const port = probe.address().port;
await new Promise(resolve => probe.close(resolve));
const env = { ...process.env, GAME_PORT: String(port), GAME_DB_PATH: join(temp, "game.sqlite3"),
  LOCALAPPDATA: temp, PYTHON: process.env.GAME_TEST_PYTHON || process.env.PYTHON || "python",
  PYTHONDONTWRITEBYTECODE: "1" };
delete env.GAME_PULSE_INSTALL;
delete env.GAME_PME_DIR;
let browser, server;
try {
  server = spawn(process.execPath, ["server.mjs"], {
    cwd: fileURLToPath(new URL("../../playable-slice/", import.meta.url)), env,
    stdio: ["ignore", "pipe", "pipe"] });
  let errors = "";
  server.stderr.on("data", data => { errors += data; });
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(Error("Startup timeout: " + errors)), 30000);
    server.stdout.on("data", data => {
      if (data.toString().includes("preview:")) { clearTimeout(timer); resolve(); }
    });
    server.once("exit", code => { clearTimeout(timer); reject(Error("Server exit " + code + ": " + errors)); });
  });
  browser = await chromium.launch({ executablePath: chrome, headless: true,
    args: process.platform === "linux" ? ["--no-sandbox"] : [] });
  const page = await browser.newPage();
  page.setDefaultTimeout(20000);
  const pageErrors = [];
  page.on("pageerror", e => pageErrors.push(e.message));
  await page.goto("http://127.0.0.1:" + port + "/workspace/");
  await page.getByRole("heading", { name: "Case library", exact: true }).waitFor();
  await page.getByRole("button", { name: "Generate quantitative whole-body assessment", exact: true }).click();
  await page.getByRole("heading", { name: "Presenting patient" }).waitFor();
  const encounter = page.url();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  const card = page.getByRole("heading", { name: "Order investigations" }).locator("..");
  for (const name of [/^Calculated oxygen transport$/, /^Renal mass-balance calculations$/, /^Calculated acid-base assessment$/, /^Calculated reticulocyte indices$/]) {
    await card.getByRole("listitem").filter({ has: page.getByText(name) })
      .getByRole("button", { name: "Order" }).click();
    await page.getByRole("heading", { name: "Investigation orders" }).locator("..").getByText(name).first().waitFor();
  }
  const next = page.getByRole("button", { name: /^Advance to next expected report/ });
  for (let i = 0; i < 5 && await next.count(); i++) {
    const revision = await page.getByText(/Active fictional assessment · revision \d+/).innerText();
    await next.click();
    await page.getByText(revision, { exact: true }).waitFor({ state: "hidden" });
  }
  await page.getByRole("rowheader", { name: "Oxygen delivery (calculated)", exact: true }).waitFor();
  await page.getByRole("rowheader", { name: "Model clearance proxy", exact: true }).waitFor();
  await page.getByRole("rowheader", { name: "Reticulocyte production index", exact: true }).waitFor();
  await page.reload();
  await page.getByRole("button", { name: "Investigations", exact: true }).click();
  await page.getByRole("rowheader", { name: "Oxygen delivery (calculated)", exact: true }).waitFor();
  assert.equal(page.url(), encounter);
  assert.deepEqual(pageErrors, []);
  console.log("Quantitative generation, released panels and reload passed.");
} catch (error) {
  if (browser) {
    const page = browser.contexts()[0]?.pages()[0];
    if (page) console.error("Visible workspace:", (await page.locator("main").innerText()).slice(0, 12000));
  }
  throw error;
} finally {
  if (browser) await browser.close();
  if (server && server.exitCode === null && server.signalCode === null) {
    const closed = new Promise(resolve => server.once("close", resolve));
    server.kill(); await closed;
  }
  await rm(temp, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
