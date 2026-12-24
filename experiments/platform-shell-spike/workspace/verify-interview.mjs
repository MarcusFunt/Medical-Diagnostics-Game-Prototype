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
const temporary = await mkdtemp(join(tmpdir(), "medical-interview-test-"));
const probe = createServer();
await new Promise(resolve => probe.listen(0, "127.0.0.1", resolve));
const port = probe.address().port;
await new Promise(resolve => probe.close(resolve));
const origin = "http://127.0.0.1:" + port;
const backend = fileURLToPath(new URL("../../playable-slice/", import.meta.url));
const env = { ...process.env, GAME_PORT: String(port), GAME_DB_PATH: join(temporary, "test.sqlite3"),
  LOCALAPPDATA: temporary, PYTHON: python, PYTHONIOENCODING: "utf-8", PYTHONUTF8: "1",
  PYTHONDONTWRITEBYTECODE: "1" };
delete env.GAME_PULSE_INSTALL;
delete env.GAME_PME_DIR;
const server = spawn(process.execPath, ["server.mjs"], { cwd: backend, env,
  stdio: ["ignore", "pipe", "pipe"], windowsHide: true });
let browser, stderr = "";
server.stderr.on("data", data => { stderr += data.toString(); });

// Only this test process substitutes a deterministic Luna double. The production
// server continues to require a real authorized session.
function authorizedCommand(body, outcome = "success") {
  const script = [
    "import json,sys,backend",
    "from luna import LunaStub",
    "body=json.load(sys.stdin)",
    "backend.LunaPipe=lambda: LunaStub(dialogue_outcome=sys.argv[1])",
    "request={**body,'op':'command'}",
    "print(json.dumps(backend.handle(request),ensure_ascii=False))",
  ].join("\n");
  const result = spawnSync(python, ["-c", script, outcome], {
    cwd: backend, env, input: JSON.stringify(body), encoding: "utf8", windowsHide: true, timeout: 30000,
  });
  assert.equal(result.status, 0, result.stderr || String(result.error));
  return JSON.parse(result.stdout);
}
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
  let connected = false, mode = "unavailable", lose = false;
  const commands = [];
  await page.route(/\/api\/bootstrap(?:\?|$)/, async route => {
    const response = await route.fetch();
    const data = await response.json();
    data.auth = { connected, model: connected ? "test-double" : null };
    await route.fulfill({ response, json: data });
  });
  await page.route("**/api/action", async route => {
    const body = route.request().postDataJSON();
    if (body.kind !== "ask_patient") return route.continue();
    commands.push(body);
    if (mode === "unavailable") {
      connected = false;
      return route.fulfill({ response: await route.fetch() });
    }
    const result = authorizedCommand(body, mode === "invalid" ? "invalid_model_output" : "success");
    if (lose) {
      lose = false;
      assert.equal(result.receipt.status, "committed");
      return route.abort("failed");
    }
    return route.fulfill({ status: 200, json: result });
  });
  await page.goto(origin + "/workspace/");
  await openCaseLibrary(page);
  await page.getByRole("button", { name: "New play · Fixture-A" }).click();
  await page.waitForFunction(() => new URL(location.href).searchParams.has("play"));
  const encounterUrl = page.url();
  await page.getByRole("button", { name: "Patient interview", exact: true }).click();
  await page.getByText(/New responses are unavailable while disconnected/).waitFor();
  assert.equal(await page.getByRole("button", { name: "Ask patient" }).isDisabled(), true);
  await page.getByLabel("Question for the patient").fill("Prior episodes?");
  await page.reload();
  await page.getByRole("button", { name: "Patient interview", exact: true }).click();
  assert.equal(await page.getByLabel("Question for the patient").inputValue(), "Prior episodes?");

  await page.route("**/api/auth/start", async route => {
    assert.equal(route.request().postDataJSON().return_to, new URL(encounterUrl).pathname + new URL(encounterUrl).search);
    await route.fulfill({ status: 200, json: { url: "https://auth.openai.com/api/accounts/authorize?state=test" } });
  });
  await page.route("https://auth.openai.com/**", route => route.fulfill({ status: 200, body: "Test consent page" }));
  await page.getByRole("button", { name: "Sign in to interview" }).click();
  await page.waitForURL("https://auth.openai.com/**");
  await page.goto(encounterUrl + "&signin=failed");
  await page.getByText("Sign-in did not complete. You can try again.").waitFor();
  assert.equal(await page.getByLabel("Question for the patient").inputValue(), "Prior episodes?");

  // A stale connected state must still handle the real server's unauthenticated receipt.
  connected = true;
  await page.reload();
  await page.getByRole("button", { name: "Patient interview", exact: true }).click();
  await page.getByRole("button", { name: "Ask patient" }).click();
  await page.getByText(/Sign in again to continue the interview/).waitFor();
  assert.equal(await page.getByLabel("Question for the patient").inputValue(), "Prior episodes?");
  await page.getByText("No patient responses have been recorded.").waitFor();

  connected = true; mode = "invalid";
  await page.reload();
  await page.getByRole("button", { name: "Patient interview", exact: true }).click();
  await page.getByRole("button", { name: "Ask patient" }).click();
  await page.getByText(/response could not be verified/).waitFor();
  await page.getByText("No patient responses have been recorded.").waitFor();

  mode = "success"; lose = true;
  await page.getByRole("button", { name: "Ask patient" }).click();
  await page.getByRole("button", { name: "Retry same request" }).waitFor();
  const original = commands.at(-1);
  await page.reload();
  await page.getByRole("button", { name: "Retry same request" }).click();
  assert.deepEqual(commands.at(-1), original);
  await page.getByRole("button", { name: "Patient interview", exact: true }).click();
  await page.getByText("I remember one prior episode.", { exact: true }).waitFor();
  assert.equal(await page.getByLabel("Question for the patient").inputValue(), "");
  assert.equal(await page.getByText("I remember one prior episode.", { exact: true }).count(), 1);
  await page.reload();
  await page.getByRole("button", { name: "Patient interview", exact: true }).click();
  await page.getByText("I remember one prior episode.", { exact: true }).waitFor();
  assert.equal(await page.getByText("I remember one prior episode.", { exact: true }).count(), 1);
  assert.deepEqual(errors, []);
  console.log("Interview browser verification passed.");
} finally {
  await browser?.close();
  if(server.exitCode===null&&server.signalCode===null){
    const closed=new Promise(resolve=>server.once("close",resolve));
    server.kill(); await closed;
  }
  await rm(temporary, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
