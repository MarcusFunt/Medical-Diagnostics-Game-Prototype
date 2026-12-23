import { chromium } from "playwright-core";
import { createServer } from "node:net";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { existsSync } from "node:fs";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const chrome = [process.env.CHROME_PATH, "/usr/bin/chromium", "/usr/bin/google-chrome",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].filter(Boolean).find(existsSync);
if (!chrome) throw Error("Set CHROME_PATH to an installed Chromium browser.");
const temporary = await mkdtemp(join(tmpdir(), "medical-model-lab-browser-"));
const probe = createServer();
await new Promise(resolve => probe.listen(0, "127.0.0.1", resolve));
const port = probe.address().port;
await new Promise(resolve => probe.close(resolve));
const origin = "http://127.0.0.1:" + port;
const env = { ...process.env, GAME_PORT: String(port), GAME_DB_PATH: join(temporary, "test.sqlite3"),
  LOCALAPPDATA: temporary, PYTHONDONTWRITEBYTECODE: "1" };
for (const key of ["GAME_LLM_PROVIDER", "GAME_LLM_MODEL", "OPENAI_API_KEY", "GAME_PULSE_INSTALL", "GAME_PME_DIR"])
  delete env[key];
const server = spawn(process.execPath, ["server.mjs"], {
  cwd: fileURLToPath(new URL("../../playable-slice/", import.meta.url)), env,
  stdio: ["ignore", "pipe", "pipe"], windowsHide: true,
});
const exited = once(server, "exit");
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
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.route("**/*", route => new URL(route.request().url()).origin === origin
    ? route.continue() : route.abort());
  await page.goto(origin + "/models/");
  await page.getByText("Model lab", { exact: true }).waitFor();
  await page.getByText("siwc/gpt-6-luna", { exact: true }).first().waitFor();
  await page.getByRole("listitem").filter({ hasText: "siwc/gpt-6-luna" }).getByRole("button", { name: "Remove" }).click();
  await page.getByLabel("Provider").selectOption("fixture");
  await page.getByRole("button", { name: "List available models" }).click();
  await page.getByText("2 models available.", { exact: false }).waitFor();
  await page.getByLabel("Model ID").fill("fixture-echo-v1");
  await page.getByRole("button", { name: "Add to comparison" }).click();
  await page.getByLabel("Model ID").fill("fixture-uppercase-v1");
  await page.getByRole("button", { name: "Add to comparison" }).click();
  await page.getByLabel("Prompt", { exact: true }).fill("hello");
  await page.getByRole("button", { name: "Run comparison" }).click();
  await page.getByText("Comparison finished.").waitFor();
  assert.deepEqual(await page.locator(".result pre").allTextContents(), ["hello", "HELLO"]);
  await page.getByRole("listitem").filter({ hasText: "fixture/fixture-uppercase-v1" })
    .getByRole("button", { name: "Use for game" }).click();
  await page.getByText("Game model changed for this server session.").waitFor();
  await page.reload();
  await page.locator("#selection").getByText("fixture/fixture-uppercase-v1").waitFor();
  await page.getByRole("link", { name: "Clinical workspace" }).click();
  await page.getByRole("link", { name: "Open model lab" }).waitFor();
  assert.deepEqual(errors, []);
  console.log("Model lab browser checks passed.");
} finally {
  if (browser) await browser.close();
  if (server.exitCode === null) { server.kill(); await exited; }
  await rm(temporary, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
