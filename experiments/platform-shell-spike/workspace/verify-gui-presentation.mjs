import { chromium } from "playwright-core";
import { createServer } from "node:net";
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdtemp, mkdir, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

// Real workspace, synthetic case, disposable database and browser profile.
const chrome = [process.env.CHROME_PATH, "/usr/bin/chromium", "/usr/bin/google-chrome",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"].filter(Boolean).find(existsSync);
if (!chrome) throw Error("Set CHROME_PATH");
const temp = await mkdtemp(join(tmpdir(), "clinical-interface-"));
const probe = createServer();
await new Promise(resolve => probe.listen(0, "127.0.0.1", resolve));
const port = probe.address().port;
await new Promise(resolve => probe.close(resolve));
const env = { ...process.env, GAME_PORT: String(port), GAME_DB_PATH: join(temp, "game.sqlite3"),
  LOCALAPPDATA: temp, PYTHON: process.env.GAME_TEST_PYTHON || process.env.PYTHON || "python",
  PYTHONDONTWRITEBYTECODE: "1" };
delete env.GAME_PULSE_INSTALL; delete env.GAME_PME_DIR; delete env.GAME_DEVELOPER_DB_PATH;
let browser, server;
const baseline = process.argv.includes("--baseline");
try {
  server = spawn(process.execPath, ["server.mjs"], {
    cwd: fileURLToPath(new URL("../../playable-slice/", import.meta.url)), env, stdio: ["ignore", "pipe", "pipe"]
  });
  let errors = "";
  server.stderr.on("data", data => { errors += data.toString(); });
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(Error("Server startup timed out: " + errors)), 15000);
    server.stdout.on("data", data => { if (data.toString().includes("preview:")) { clearTimeout(timer); resolve(); } });
    server.once("exit", code => { clearTimeout(timer); reject(Error("Server exited " + code + ": " + errors)); });
  });
  browser = await chromium.launch({ executablePath: chrome, headless: true,
    args: process.platform === "linux" ? ["--no-sandbox"] : [] });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.setDefaultTimeout(20000);
  const pageErrors = [], external = [];
  page.on("pageerror", e => pageErrors.push(e.message));
  page.on("request", r => { const url = new URL(r.url()); if (!["data:", "blob:"].includes(url.protocol) && url.origin !== "http://127.0.0.1:" + port) external.push(url.origin); });
  const out = process.env.GUI_SCREENSHOTS;
  if(out) await mkdir(out,{recursive:true});
  async function capture(name) {
    for(const width of [1440,390,320]) {
      await page.setViewportSize({width,height:width===1440?900:844});
      await page.evaluate(()=>window.scrollTo(0,0));
      const size=await page.evaluate(()=>[document.documentElement.clientWidth,document.documentElement.scrollWidth]);
      assert.ok(size[1]<=size[0]+1,name+" overflows at "+width+": "+size);
      if(out) await page.screenshot({path:join(out,name+"-"+width+".png")});
    }
    await page.setViewportSize({width:1440,height:900});
  }
  async function nav(name) {
    await page.getByRole("navigation",{name:"Workspace sections"}).getByRole("button",{name,exact:true}).click();
    await page.getByRole("heading",{level:1,name,exact:true}).waitFor();
  }
  await page.goto("http://127.0.0.1:"+port+"/workspace/");
  await page.getByRole("heading",{name:"Case library",exact:true}).waitFor();
  await page.getByRole("button",{name:"Start thirteen-family shared practice",exact:true}).waitFor();
  await capture("01-library");
  await page.evaluate(()=>{const original=crypto.randomUUID.bind(crypto);crypto.randomUUID=()=>{crypto.randomUUID=original;return "22f5859e-4ab1-4f90-b2bf-00000000000e";};});
  await page.getByRole("button",{name:"Start thirteen-family shared practice",exact:true}).click();
  await page.getByRole("heading",{name:"Presenting patient"}).waitFor();
  await capture("02-encounter");
  await nav("Patient interview");
  if(!baseline) {
    await page.getByRole("region",{name:"Current patient context"}).getByText("Feeling unlike usual self",{exact:true}).waitFor();
    await page.getByRole("region",{name:"Current patient context"}).getByText("0 pending investigations",{exact:true}).waitFor();
  }
  await capture("03-interview");
  await page.getByLabel("Question for the patient").fill("What symptoms have you been experiencing?");
  await page.getByRole("button",{name:"Ask patient",exact:true}).click();
  await page.getByRole("region",{name:"Interview history"}).getByText("What symptoms have you been experiencing?",{exact:true}).waitFor();
  if(!baseline) {
    assert.equal(await page.locator(".work-chat-question").count(),1);
    assert.equal(await page.locator(".work-chat-answer").count(),1);
  }
  await capture("03b-interview-history");
  await nav("Examinations");
  await capture("04-examinations");
  await nav("Investigations");
  if(!baseline){
    const advance=page.getByRole("group",{name:"Advance clinical time"});
    await advance.waitFor();
    assert.ok(await advance.evaluate(el=>el.getBoundingClientRect().top<document.querySelector(".work-investigation-catalog").getBoundingClientRect().top));
  }
  await capture("05-investigations");
  await page.getByLabel("Search investigations").fill("CBC");
  await page.getByRole("heading",{name:"Order investigations"}).locator("..").getByRole("button",{name:"Order",exact:true}).click();
  if(!baseline) {
    const context=page.getByRole("region",{name:"Current patient context"});
    await context.getByText("1 pending investigation",{exact:true}).waitFor();
  }
  await page.getByRole("button",{name:/Advance to next expected report/}).click();
  await page.getByText(/fictional-lab-variation\/1:cbc/).waitFor();
  if(!baseline) await page.getByRole("region",{name:"Current patient context"}).getByText("0 pending investigations",{exact:true}).waitFor();
  await page.getByRole("button",{name:"View released reports",exact:true}).click();
  if(out) await page.screenshot({path:join(out,"06-released-report.png")});
  await nav("Reasoning");
  await capture("07-reasoning");
  await nav("Case library");
  if(!baseline) {
    await page.getByRole("button",{name:"Resume current encounter",exact:true}).click();
    await page.getByRole("heading",{name:"Presenting patient"}).waitFor();
    await nav("Case library");
  }
  await nav("Learning progress");
  await capture("08-progress");
  await nav("Data sources"); await capture("09-data-sources");
  await nav("Developer sandbox"); await capture("10-developer");
  assert.equal(await page.getByRole("region",{name:"Current patient context"}).count(),0);
  assert.deepEqual(pageErrors,[]); assert.deepEqual(external,[]);
  console.log("GUI: actual library, encounter, interview, examination, ordering/release, reasoning, progress and three viewport widths passed.");
} finally {
  await browser?.close();
  if(server && server.exitCode===null && server.signalCode===null) {
    const exited=new Promise(resolve=>server.once("exit",resolve)); server.kill(); await exited;
  }
  await rm(temp,{recursive:true,force:true});
}
