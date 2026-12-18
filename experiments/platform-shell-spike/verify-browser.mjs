import { chromium } from "playwright-core";
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdir, mkdtemp, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import assert from "node:assert/strict";

const candidates = [process.env.CHROME_PATH, "/usr/bin/chromium", "/usr/bin/google-chrome",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].filter(Boolean);
const executablePath = candidates.find(existsSync);
if (!executablePath) throw Error("Set CHROME_PATH to an installed Chromium browser");
const parent = process.env.EVIDENCE_DIR || tmpdir();
await mkdir(parent, { recursive: true });
const evidence = await mkdtemp(join(parent, "shell-"));
const server = spawn(process.execPath, ["serve.mjs"], {
  cwd: new URL(".", import.meta.url), env: { ...process.env, PORT: "0" }, stdio: ["ignore", "pipe", "pipe"],
});
let browser;
try {
  const origin = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(Error("Server startup timed out")), 15000);
    server.stdout.on("data", data => {
      const match = data.toString().match(/Listening (http:\/\/127\.0\.0\.1:\d+)/);
      if (match) { clearTimeout(timer); resolve(match[1]); }
    });
    server.once("exit", code => { clearTimeout(timer); reject(Error("Server exited " + code)); });
  });
  browser = await chromium.launch({ executablePath, headless: true,
    args: process.platform === "linux" ? ["--no-sandbox"] : [] });
  const capabilities = await (await fetch(origin + "/spike-capabilities")).json();
  const report = { schema_version: 1, pme_available: capabilities.pme, browser: browser.version(),
    viewport: "1280x800", frameworks: [] };
  for (const [name, clinical, sandbox] of [["vanilla", "index.html", "sandbox.html"],
    ["react", "react.html", "react-sandbox.html"]]) {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    const timings = [];
    for (let i = 0; i < 3; i++) {
      await page.goto(origin + "/" + clinical, { waitUntil: "load" });
      await page.getByRole("heading", { name: "Patient overview" }).waitFor();
      timings.push(await page.evaluate(() => {
        const nav = performance.getEntriesByType("navigation")[0];
        const scripts = performance.getEntriesByType("resource").filter(e => /\.js(?:\?|$)/.test(e.name));
        return { dom_ms: Math.round(nav.domContentLoadedEventEnd),
          script_bytes: scripts.reduce((n, e) => n + e.decodedBodySize, 0) };
      }));
    }
    await page.screenshot({ path: join(evidence, name + "-overview.png") });
    await page.keyboard.press("Tab");
    assert.equal(await page.evaluate(() => document.activeElement?.textContent?.trim()), "Skip to workspace");
    await page.getByRole("button", { name: "Results", exact: true }).click();
    assert.equal(await page.getByRole("table").count(), 1);
    await page.screenshot({ path: join(evidence, name + "-results.png") });
    await page.getByRole("button", { name: "Patient overview", exact: true }).click();
    await page.getByRole("button", { name: "Show monitor" }).click();
    if (capabilities.pme) {
      await page.waitForFunction(() => document.querySelector("[data-monitor-root]")?.dataset.monitorState === "ready",
        null, { timeout: 45000 });
      assert.equal(await page.locator(".trace:visible").count(), 0);
      await page.getByText("Fixture preview time", { exact: false }).waitFor();
      await page.getByText("fixture target values", { exact: false }).waitFor();
      await page.screenshot({ path: join(evidence, name + "-monitor.png"), fullPage: true });
    } else {
      await page.getByText("PME or the required targets are unavailable for this preview.").waitFor();
    }
    await page.getByRole("button", { name: "Results", exact: true }).click();
    assert.equal(await page.locator(".monitor-host").count(), 0);
    await page.goto(origin + "/" + clinical);
    await page.locator("#profile").selectOption("engineering-respiratory");
    await page.getByRole("button", { name: "Show monitor" }).click();
    await page.getByText("PME or the required targets are unavailable for this preview.").waitFor();
    assert.equal(await page.locator(".monitor-host").count(), 0);
    await page.screenshot({ path: join(evidence, name + "-unavailable.png") });
    await page.goto(origin + "/" + sandbox);
    await page.getByRole("heading", { name: "Developer sandbox" }).waitFor();
    await page.screenshot({ path: join(evidence, name + "-sandbox.png") });
    await page.locator("#param-heart_rate").fill("80");
    await page.locator("form").filter({ has: page.locator("#param-heart_rate") }).getByRole("button", { name: "Apply" }).click();
    await page.getByText("Preview parameter updated.").waitFor();
    await page.getByRole("button", { name: "Step 1 s" }).click();
    await page.getByText("Preview time 1.000 s · revision 2").waitFor();
    await page.getByRole("button", { name: "Run", exact: true }).click();
    await page.getByRole("button", { name: "Pause", exact: true }).click();
    await page.locator("#profile").selectOption("engineering-respiratory");
    assert.equal(await page.locator("#param-heart_rate").count(), 0);
    await page.getByRole("button", { name: "Reset preview" }).click();
    await page.setViewportSize({ width: 320, height: 720 });
    await page.goto(origin + "/" + clinical);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth));
    await page.screenshot({ path: join(evidence, name + "-320px.png") });
    await page.setViewportSize({ width: 640, height: 400 });
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth));
    assert.deepEqual(errors, []);
    report.frameworks.push({ name, timings, keyboard_skip: true, narrow_320: true,
      width_640: true, sandbox_controls: true, monitor_disposed: true, missing_targets: true, page_errors: errors.length });
    await page.close();
  }
  await writeFile(join(evidence, "browser-report.json"), JSON.stringify(report, null, 2) + "\n", { flag: "wx" });
  console.log("Browser evidence: " + evidence);
} finally {
  if (browser) await browser.close();
  server.kill();
}
